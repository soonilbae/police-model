#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""평가 문항 ↔ 학습 자료 겹침 대조 — 운영 스크립트(ingest.md §19.5·§22.5, 사람 결정 D2-0284 ①). 순수 로직·결정적·표준 라이브러리 + zstandard(프로젝트 venv 에 이미 있음 — numpy 없음).

이식 원본(work/ingest-n/de2/overlap_full.py · de3/o_full.py · v_verify2.py · s13_overlap_rule.py)에서 바꾼 것:
 - 하한(겹친 가장 긴 연속 글자 수 미만이면 질문 틀로 보고 멈추지 않음)을 config `holdout.eval_overlap_min_chars` 에서 읽음(`--recipe` 필수, `--min-chars` 로 덮음, 설정에 없으면 끝 코드 2 — 코드에 값 사본 없음)
 - (나) 쪽 산출물 자리를 옛 실행 로그(work/…/*.log)가 아니라 `<output>/_runs/register/<원천>/status.json` 에서 찾음
 - 메모리 상한(`--max-mem-gb`, RLIMIT_AS — 일꾼이 물려받음) · 샤드 단위 스트리밍(글 전체를 한꺼번에 올리지 않음) · 결과 순서 결정적(샤드 순서 고정, 목록 정렬)
 - 최종 보존 후보 적중의 최장 공통 글자 수를 이 스크립트 안에서 다시 잼(적중 샤드만 다시 읽음)
 - **출력에 평가 문항 글·학습 글을 싣지 않음** — 평가 id · 줄기 해시 앞 12자 · (나) id · 길이 · 방법 · 최장 공통 글자 수만. 승인된 목록(registry)의 단위 안 문항만 읽음.
사용: uv run --offline python -I scripts/ops/eval_overlap/overlap.py --registry <id-registry 산출물> --params <꾸러미 json> --output-root <output> --recipe <레시피 디렉터리> --out <결과 디렉터리>
      [--sources a,b] [--final-source polqa_v1_heldout] [--min-chars N] [--workers N] [--max-mem-gb G] [--limit-shards K]
끝 코드: 0 = 멈춤 없음, 3 = 최종 보존 후보에 하한 이상 겹침(멈춤 — 사람 확인), 2 = 입력 오류.
"""

from __future__ import annotations

import argparse
import collections
import difflib
import glob
import hashlib
import io
import json
import multiprocessing as mp
import os
import re
import resource
import sys
import time
import unicodedata
from pathlib import Path
from typing import Any

import zstandard

# ── 상수(원본과 같음) ─────────────────────────────────────────────────────────
W = 36  # 창 길이(바이트)
FRAC = 0.5  # 평가 줄기의 표집 창 중 이 비율 이상이 글에 있어야 적중
MINWIN = 4  # 표집 창이 이보다 적은 줄기는 창 방식 불가 → 짧은 줄기 방식
SHORT = 100  # 정규화 줄기가 이 바이트 미만이면 짧은 줄기(공백 제거 NFC 부분문자열 / QA 정확일치)
P12 = 12  # 짧은 줄기의 문서 부분문자열 후보 = 앞 12자 롤링 해시
COPY_RATIO = 0.9  # 최장 공통이 줄기의 이만큼 이상이면 통째 복제(보고용 분류)
CONFIG_KEY = ("holdout", "eval_overlap_min_chars")
G: dict[str, Any] = {}  # 자식 프로세스가 물려받는 색인(fork)


# ── 설정 ──────────────────────────────────────────────────────────────────────
def read_config_value(recipe_dir: Path, keys: tuple[str, ...]) -> Any:
    """설정 값 하나 — `config.yaml` ⊕ `config/*.yaml`(spine 의 `pmodel_core.recipe.read_base_config`: 같은 키가 두 파일이면 거부) 위에 `config.local.yaml` 이 덮음. 없으면 None."""
    try:
        from pmodel_core.recipe import read_base_config  # noqa: PLC0415 — 프로젝트 venv 밖이면 입력 오류로 알리려고 늦게 불러옴
    except ImportError as e:  # 프로젝트 venv 밖에서 돌림
        raise InputError(
            "pmodel_core 를 불러오지 못함 — 프로젝트 venv(`uv run --offline python -I …`)로 돌린다"
        ) from e
    try:
        cfg: Any = read_base_config(recipe_dir)
    except Exception as e:  # noqa: BLE001 — 설정 읽기·같은 키 중복(ConfigError)은 입력 오류
        raise InputError(f"설정을 읽지 못함({recipe_dir}): {type(e).__name__}: {e}") from e
    layers = [cfg]
    local = recipe_dir / "config.local.yaml"
    if local.is_file():
        import yaml  # noqa: PLC0415

        layers.append(yaml.safe_load(local.read_text(encoding="utf-8")) or {})
    val: Any = None
    for layer in layers:
        cur: Any = layer
        for k in keys:
            cur = cur.get(k) if isinstance(cur, dict) else None
        if cur is not None:
            val = cur
    return val


def min_chars_from(recipe_dir: Path, override: int | None) -> int:
    """하한 — `--min-chars` 가 있으면 그것, 아니면 설정 `holdout.eval_overlap_min_chars`(값은 설정 파일 한 곳 — 코드에 기본값 사본 없음). 설정에 없으면 입력 오류(끝 코드 2)."""
    if override is not None:
        return override
    v = read_config_value(recipe_dir, CONFIG_KEY)
    if isinstance(v, bool) or not isinstance(v, int) or v < 1:
        raise InputError(
            f"설정 키 {'.'.join(CONFIG_KEY)} 가 없거나 1 이상의 정수가 아님(값 {v!r}) — {recipe_dir} 의 config 에 둔다"
        )
    return v


# ── 판정 규칙(순수 함수) ────────────────────────────────────────────────────────
def classify_overlap(lcs_chars: int, stem_chars: int, min_chars: int) -> str:
    """'template'(하한 미만 — 질문 틀·법령 이름 수준, 보고만) | 'long_quote'(하한 이상, 줄기의 일부) | 'verbatim'(하한 이상이고 줄기 대부분)"""
    if lcs_chars < min_chars:
        return "template"
    return "verbatim" if lcs_chars >= COPY_RATIO * max(1, stem_chars) else "long_quote"


def stop_for_human(final_hits: list[tuple[int, int]], min_chars: int) -> bool:
    """최종 보존 후보 적중 (최장 공통 글자 수, 줄기 글자 수) 중 template 이 아닌 것이 하나라도 있으면 멈춤"""
    return any(classify_overlap(lcs, stem, min_chars) != "template" for lcs, stem in final_hits)


# ── 정규화·해시(표준 라이브러리만 — 정수 롤링 해시, numpy 판과 같은 64비트 식) ───────────────────────
M64 = (1 << 64) - 1
_B = 0x100000001B3 | 1
_MIX = 0x9E3779B97F4A7C15
_BINV = pow(_B, -1, 1 << 64)
# H_j = MIX · Σ_k b[j+k]·B^k (mod 2^64) — 한 칸 밀기: H_{j+1} = H_j·B⁻¹ − b[j]·MIX·B⁻¹ + b[j+W]·MIX·B^(W-1)  (표로 곱셈을 줄임)
_U = [(x * _MIX * _BINV) & M64 for x in range(256)]
_T = [(x * _MIX * pow(_B, W - 1, 1 << 64)) & M64 for x in range(256)]


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def norm_win(s: str) -> str:
    return re.sub(r"[\W_]+", "", nfc(s).lower())


def norm_short(s: str) -> str:
    return re.sub(r"\s+", "", nfc(s))


def h12(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()[:12]


def window_hashes(b: bytes) -> list[int]:
    """모든 길이 W 창의 해시(앞에서부터) — 창이 없으면 빈 목록."""
    n = len(b)
    if n < W:
        return []
    h = 0
    for k in range(W):
        h = (h + b[k] * pow(_B, k, 1 << 64)) & M64
    h = (h * _MIX) & M64
    out = [h]
    binv, u, t = _BINV, _U, _T
    for x, y in zip(b, memoryview(b)[W:], strict=False):
        h = (h * binv - u[x] + t[y]) & M64
        out.append(h)
    return out


def sampled_window_hashes(b: bytes) -> set[int]:
    """창 해시 중 상위 3비트가 0 인 것(1/8 표집)의 집합."""
    n = len(b)
    if n < W:
        return set()
    first = window_hashes(b[:W])[0]
    out: set[int] = set()
    if first >> 61 == 0:
        out.add(first)
    h = first
    binv, u, t = _BINV, _U, _T
    for x, y in zip(b, memoryview(b)[W:], strict=False):
        h = (h * binv - u[x] + t[y]) & M64
        if h >> 61 == 0:
            out.add(h)
    return out


def zrecs(path: str):
    with open(path, "rb") as fh:
        for line in io.TextIOWrapper(
            zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"
        ):
            if line.strip():
                yield json.loads(line)


# ── 평가 문항(승인된 목록만) ──────────────────────────────────────────────────────
def load_eval(
    registry: str, params_path: str, output_root: str
) -> tuple[dict[str, Any], list[tuple[str, str, str]]]:
    """registry 의 inputs(qa 역할) 산출물에서 units(승인된 id)에 든 기록만 — (기록 id, 평가 원천, 줄기 글). 목록 밖 문항은 읽지 않음."""
    reg = json.loads(Path(registry, "registry.json").read_text(encoding="utf-8"))
    params = json.loads(Path(params_path).read_text(encoding="utf-8"))["params"]["qa"]
    bycid = {
        p["content_id"]: p["path"].replace("<output>/", output_root.rstrip("/") + "/")
        for p in params
    }
    paths = [bycid[i["content_id"]] for i in reg["inputs"] if i["role"] == "qa"]
    units: set[str] = set()
    for f in sorted(glob.glob(registry + "/units/*.zst")):
        for u in zrecs(f):
            units.add(u["doc_id"])
    items: list[tuple[str, str, str]] = []
    for p in paths:
        for f in sorted(glob.glob(p + "/records/*.zst")):
            for r in zrecs(f):
                if r["id"] not in units:
                    continue
                pr = r["prompt"]
                items.append(
                    (r["id"], r["source"], pr.get("question") or pr.get("instruction") or "")
                )
    return reg, items


def build_index(items: list[tuple[str, str, str]]):
    """평가 줄기 색인 — 긴 줄기(정규화 SHORT 바이트 이상)는 표집 창 해시 → 평가 index 목록, 짧은 줄기는 공백 제거 글 → index 목록."""
    hmap: dict[int, list[int]] = collections.defaultdict(list)
    ns: dict[int, int] = {}
    short: dict[str, list[int]] = collections.defaultdict(list)
    nostem = 0
    unscan: list[int] = []
    for k, (_rid, _src, stem) in enumerate(items):
        if not stem.strip():
            nostem += 1
            continue
        nb = norm_win(stem).encode()
        if len(nb) < SHORT:
            s_ = norm_short(stem)
            if s_:
                short[s_].append(k)
            continue
        hs = sampled_window_hashes(nb)
        if len(hs) < MINWIN:  # 규칙상 적중이 불가능한 줄기 — 표집 창이 4 미만
            unscan.append(k)
            short[norm_short(stem)].append(k)
            continue
        for h in hs:
            hmap[h].append(k)
        ns[k] = len(hs)
    return hmap, ns, short, nostem, unscan


# ── 샤드 하나 읽기(스트리밍) ──────────────────────────────────────────────────────
def shard_texts(kind: str, path: str):
    if kind == "doc":
        for r in zrecs(path):
            t = r.get("text")
            if isinstance(t, str) and t.strip():
                yield "doc", r["id"], t
    else:
        for r in zrecs(path):
            pr, an = r["prompt"], r["answer"]
            for fld in (
                pr.get("question"),
                pr.get("instruction"),
                an.get("text"),
                an.get("label") if isinstance(an.get("label"), str) else None,
            ):
                if isinstance(fld, str) and fld.strip():
                    yield "qa", r["id"], fld
            for m in (r.get("dialogue") or {}).get("messages", []):
                if m.get("text"):
                    yield "qa", r["id"], m["text"]


def add_short(out: dict[str, Any], e: int, kind: str, method: str, nid: str) -> None:
    """짧은 줄기 적중은 (평가 index, 글 종류, 방법)별로 건수와 앞 5개 id 만 모음 — 흔한 짧은 줄기가 글 수백만에 걸려도 메모리가 늘지 않음."""
    q = out["short"].setdefault((e, kind, method), [0, []])
    q[0] += 1
    if len(q[1]) < 5:
        q[1].append(nid)


def process_text(kind: str, nid: str, text: str, out: dict[str, Any]) -> None:
    """글 하나 — 창 방식(긴 줄기)과 짧은 줄기 방식. 글마다 따로 셈(창이 글 경계를 넘지 않음)."""
    hmap, ns, short, pref = G["hmap"], G["ns"], G["short"], G["pref"]
    nb = norm_win(text).encode()
    if len(nb) >= W and hmap:
        per: dict[int, set[int]] = {}
        for h in sampled_window_hashes(nb):
            es = hmap.get(h)
            if es:
                for e in es:
                    per.setdefault(e, set()).add(h)
        for e in sorted(per):
            cc = len(per[e])
            fr = cc / ns[e]
            if fr >= FRAC and cc >= MINWIN:
                out["hits"].append((e, kind, nid, "window", round(fr, 2), cc))
    sh = norm_short(text)
    if kind == "qa" and sh in short:  # QA 정확일치(전 길이) — 문서 글은 건너뜀
        for e in short[sh]:
            add_short(out, e, "qa", "exact", nid)
    if kind == "doc" and len(sh) >= P12 and pref["set"]:
        pset, pmap = pref["set"], pref["map"]
        seen: set[str] = set()
        for p in range(len(sh) - P12 + 1):
            if sh[p : p + P12] in pset:
                for key in pmap[sh[p : p + P12]]:
                    if key not in seen and sh.startswith(key, p):
                        seen.add(key)
                        for e in short[key]:
                            add_short(out, e, "doc", "substr", nid)


def work(task: tuple[str, str, str]) -> dict[str, Any]:
    src, kind, path = task
    out: dict[str, Any] = {
        "src": src,
        "kind": kind,
        "shard": path,
        "hits": [],
        "short": {},
        "ntext": 0,
        "nchars": 0,
        "oversize": 0,
    }
    try:
        for kk, i, t in shard_texts(kind, path):
            out["ntext"] += 1
            out["nchars"] += len(t)
            process_text(kk, i, t, out)
    except Exception as ex:  # noqa: BLE001 — 샤드 하나의 읽기 실패는 보고에 적고 계속
        out["error"] = repr(ex)[:300]
    return out


# ── 최장 공통 글자(적중 쌍 다시 읽기) ─────────────────────────────────────────────
def pair_lcs(stem_norm: str, text_norm: str) -> int:
    sm = difflib.SequenceMatcher(None, stem_norm, text_norm, autojunk=False)
    return sm.find_longest_match(0, len(stem_norm), 0, len(text_norm)).size


def verify_shard(task: tuple[str, str, dict[str, list[int]]]) -> list[tuple[int, str, int, int]]:
    """샤드 하나에서 want({na_id: [평가 index]}) 의 글을 다시 읽어 (평가 index, na_id, 최장 공통 글자, 줄기 글자) 를 냄."""
    kind, path, want = task
    items = G["items"]
    res: list[tuple[int, str, int, int]] = []
    for r in zrecs(path):
        if r["id"] not in want:
            continue
        if kind == "doc":
            text = r.get("text") or ""
        else:
            parts = [
                r["prompt"].get("question"),
                r["prompt"].get("instruction"),
                r["answer"].get("text"),
            ] + [m.get("text") for m in (r.get("dialogue") or {}).get("messages", [])]
            text = " ".join(x for x in parts if isinstance(x, str))
        tn = norm_win(text)[:200000]
        for e in want[r["id"]]:
            sn = norm_win(items[e][2])
            res.append((e, r["id"], pair_lcs(sn, tn), len(sn)))
    return res


# ── 실행 ──────────────────────────────────────────────────────────────────────
class InputError(Exception):
    """입력(평가 목록·qa 산출물·(나) 산출물·설정)이 없거나 읽히지 않음 — 한 줄 안내와 끝 코드 2."""


def artifact_dirs(output_root: Path, src: str) -> dict[str, str]:
    """(나) 원천의 text·qa 산출물 자리 — <output>/_runs/register/<원천>/status.json (끝 세 조각 <도구>/<이름>/<id 12자> 로만 읽음)."""
    sp = output_root / "_runs" / "register" / src / "status.json"
    if not sp.is_file():
        raise InputError(f"{src} 의 전체 실행 기록이 없음({sp}) — 전체 실행이 끝난 원천만 대조한다")
    st = json.loads(sp.read_text(encoding="utf-8"))
    if st.get("state") != "completed":
        raise InputError(f"{src} 의 전체 실행이 끝나지 않음(state = {st.get('state')})")
    out = {}
    for role in ("text", "qa"):
        v = st.get(role)
        if v:
            out[role] = str(output_root / "/".join(Path(v).parts[-3:]))
    return out


def main(argv: list[str] | None = None) -> int:
    try:
        return _run(argv)
    except (
        InputError,
        OSError,
        KeyError,
        ValueError,
    ) as e:  # 입력 읽기 실패 — 트레이스백 대신 한 줄(끝 코드 2)
        print(f"입력 오류: {type(e).__name__}: {e}", file=sys.stderr)
        return 2


def _run(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument(
        "--registry",
        required=True,
        help="승인된 평가 목록(id-registry 산출물 디렉터리 — registry.json·units/)",
    )
    ap.add_argument(
        "--params",
        required=True,
        help="그 목록의 입력 꾸러미 json({params:{qa:[{content_id, path}]}})",
    )
    ap.add_argument(
        "--output-root", required=True, help="output 루트(<output>/ 치환·(나) 산출물 자리)"
    )
    ap.add_argument(
        "--out", required=True, help="결과 디렉터리(overlap_report.json·REPORT.md·hits.jsonl)"
    )
    ap.add_argument("--sources", help="(나) 원천 키(쉼표) — 기본: 지금 AI Hub 열다섯")
    ap.add_argument(
        "--recipe",
        required=True,
        help="레시피 디렉터리 — 하한을 holdout.eval_overlap_min_chars 에서 읽음(없으면 끝 코드 2)",
    )
    ap.add_argument("--min-chars", type=int, default=None, help="하한 덮어쓰기(설정보다 앞)")
    ap.add_argument(
        "--final-source",
        default="polqa_v1_heldout",
        help="최종 보존 후보 평가 원천(적중하면 하한 이상일 때 멈춤)",
    )
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument(
        "--max-mem-gb", type=float, default=96.0, help="주소 공간 상한(RLIMIT_AS, 일꾼이 물려받음)"
    )
    ap.add_argument("--limit-shards", type=int, default=None)
    ap.add_argument(
        "--max-hit-rows",
        type=int,
        default=200_000,
        help="hits.jsonl 에 쓰는 줄 상한(정렬 순서 앞에서 — 최종 보존 후보 적중은 항상 앞쪽, 셈은 보고서에 전부)",
    )
    a = ap.parse_args(argv)
    default_src = [
        "aihub_121_corpus",
        "aihub_pes2o",
        "aihub_gutenberg",
        "aihub_books",
        "aihub_mrc151",
        "aihub_rag",
        "aihub_knowledge_dialog",
        "aihub_empathy_dialog",
        "aihub_national_archives",
        "aihub_tech_multisession",
        "aihub_assembly",
        "aihub_summary_report",
        "aihub_civil_complaint",
        "aihub_public_complaint",
        "aihub_civil",
    ]
    sources = a.sources.split(",") if a.sources else default_src
    floor = min_chars_from(Path(a.recipe), a.min_chars)
    lim = int(a.max_mem_gb * (1 << 30))
    resource.setrlimit(resource.RLIMIT_AS, (lim, lim))
    out_root = Path(a.output_root)
    os.makedirs(a.out, exist_ok=True)
    reg, items = load_eval(a.registry, a.params, a.output_root)
    hmap, ns, short, nostem, unscan = build_index(items)
    pmap: dict[str, list[str]] = {}
    for k in short:
        if len(k) >= P12:
            pmap.setdefault(k[:P12], []).append(k)
    pref: dict[str, Any] = {"set": set(pmap), "map": pmap}
    G.update(items=items, hmap=hmap, ns=ns, short=short, pref=pref)
    tasks: list[tuple[str, str, str]] = []
    inv: dict[str, dict[str, int]] = {}
    for src in sources:
        dirs = artifact_dirs(out_root, src)
        for role, kind, sub in (("text", "doc", "documents"), ("qa", "qa", "records")):
            if role in dirs:
                fs = sorted(glob.glob(f"{dirs[role]}/{sub}/*.zst"))
                inv.setdefault(src, {})[kind] = len(fs)
                tasks += [(src, kind, f) for f in (fs[: a.limit_shards] if a.limit_shards else fs)]
    t0 = time.time()
    results: list[dict[str, Any]] = []
    ctx = mp.get_context("fork")
    with ctx.Pool(a.workers, maxtasksperchild=40) as pool:
        for n, r in enumerate(
            pool.imap(work, tasks, chunksize=1)
        ):  # 순서 있는 imap — 결과 순서가 입력 순서(결정적)
            results.append(r)
            if n % 50 == 0:
                print(
                    f"{n}/{len(tasks)} shards {time.time() - t0:.0f}s", file=sys.stderr, flush=True
                )
    # ── 집계(문항 글 없음) ──
    cell: dict[tuple[str, str, str, str], dict[str, Any]] = collections.defaultdict(
        lambda: {"items": set(), "docs": set(), "pairs": 0}
    )
    per: dict[tuple[str, str], dict[str, Any]] = collections.defaultdict(
        lambda: {"shards": 0, "ntext": 0, "nchars": 0, "oversize": 0, "errors": 0}
    )
    hit_rows: list[dict[str, Any]] = []
    final_pairs: dict[str, dict[str, set[int]]] = collections.defaultdict(
        lambda: collections.defaultdict(set)
    )  # 샤드 → na_id → 평가 index
    final_kind: dict[str, str] = {}
    short_final: dict[
        int, int
    ] = {}  # 평가 index → 짧은 줄기 글자(짧은 방식 적중은 줄기 전체가 겹침)
    for r in results:
        q = per[(r["src"], r["kind"])]
        q["shards"] += 1
        q["ntext"] += r["ntext"]
        q["nchars"] += r["nchars"]
        q["oversize"] += r["oversize"]
        q["errors"] += 1 if "error" in r else 0
        for e, kind, nid, method, fr, n in r["hits"]:
            es = items[e][1]
            c = cell[(es, r["src"], kind, method)]
            c["items"].add(e)
            c["docs"].add(nid)
            c["pairs"] += 1
            hit_rows.append(
                {
                    "eval_id": items[e][0],
                    "eval_src": es,
                    "stem12": h12(norm_win(items[e][2])),
                    "na_src": r["src"],
                    "na_kind": kind,
                    "na_id": nid,
                    "method": method,
                    "frac": fr,
                    "n": n,
                }
            )
            if es == a.final_source:
                final_pairs[r["shard"]][nid].add(e)
                final_kind[r["shard"]] = r["kind"]
        for (e, kind, method), (cnt, ids5) in sorted(r["short"].items()):
            es = items[e][1]
            c = cell[(es, r["src"], kind, method)]
            c["items"].add(e)
            c["pairs"] += cnt
            for nid in ids5:
                hit_rows.append(
                    {
                        "eval_id": items[e][0],
                        "eval_src": es,
                        "stem12": h12(norm_win(items[e][2])),
                        "na_src": r["src"],
                        "na_kind": kind,
                        "na_id": nid,
                        "method": method,
                        "frac": 1.0,
                        "n": cnt,
                    }
                )
            if es == a.final_source:
                short_final[e] = len(norm_win(items[e][2]))
    hit_rows.sort(
        key=lambda h: (
            h["eval_src"] != a.final_source,
            h["eval_src"],
            h["na_src"],
            h["na_id"],
            h["eval_id"],
            h["method"],
        )
    )
    # 최종 보존 후보의 창 적중 — 적중 샤드만 다시 읽어 최장 공통 글자를 잼
    vtasks = [
        (final_kind[p], p, {nid: sorted(es) for nid, es in sorted(d.items())})
        for p, d in sorted(final_pairs.items())
    ]
    final_rows: list[tuple[int, str, int, int]] = []
    if vtasks:
        with ctx.Pool(min(a.workers, len(vtasks)), maxtasksperchild=20) as pool:
            for res in pool.imap(verify_shard, vtasks, chunksize=1):
                final_rows += res
    best: dict[int, tuple[int, int]] = {}  # 평가 index → (최장 공통, 줄기 글자) 최댓값
    for e, _nid, lcs, sc in final_rows:
        if e not in best or lcs > best[e][0]:
            best[e] = (lcs, sc)
    for e, sc in short_final.items():  # 짧은 줄기 = 줄기 전체가 겹침
        if e not in best or sc > best[e][0]:
            best[e] = (sc, sc)
    final_list = sorted((items[e][0], lcs, sc) for e, (lcs, sc) in best.items())
    stop = stop_for_human([(lcs, sc) for _id, lcs, sc in final_list], floor)
    classes = collections.Counter(classify_overlap(lcs, sc, floor) for _id, lcs, sc in final_list)
    report = {
        "min_chars": floor,
        "min_chars_source": (
            "--min-chars" if a.min_chars is not None else "config holdout.eval_overlap_min_chars"
        ),
        "registry": a.registry.rstrip("/").split("/")[-2:],
        "purpose": reg.get("purpose"),
        "eval_items": len(items),
        "eval_by_source": dict(collections.Counter(s for _, s, _ in items)),
        "index": {
            "long_stems": len(ns),
            "short_stems": len(short),
            "short_stems_scan_unavailable": len(unscan),
            "no_stem": nostem,
        },
        "constants": {
            "window_bytes": W,
            "sample": "1/8",
            "frac": FRAC,
            "min_windows": MINWIN,
            "short_bytes": SHORT,
            "prefix_chars": P12,
        },
        "sources": {s: inv.get(s, {}) for s in sources},
        "read": {f"{k[0]}|{k[1]}": v for k, v in sorted(per.items())},
        "hits": {
            "|".join(k): {"items": len(v["items"]), "docs": len(v["docs"]), "pairs": v["pairs"]}
            for k, v in sorted(cell.items())
        },
        "final_source": a.final_source,
        "final_hit_items": len(final_list),
        "final_classes": dict(classes),
        "final_max_lcs": max((lcs for _i, lcs, _s in final_list), default=0),
        "stop": stop,
        "hit_rows_total": len(hit_rows),
        "hit_rows_written": min(len(hit_rows), a.max_hit_rows),
        "final": [
            {
                "eval_id": i,
                "lcs_chars": lcs,
                "stem_chars": sc,
                "class": classify_overlap(lcs, sc, floor),
            }
            for i, lcs, sc in final_list
        ],
    }
    Path(a.out, "overlap_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    with open(Path(a.out, "hits.jsonl"), "w", encoding="utf-8") as fh:
        for h in hit_rows[: a.max_hit_rows]:
            fh.write(json.dumps(h, ensure_ascii=False, sort_keys=True) + "\n")
    lines = [
        f"# 겹침 대조 — 하한 {floor}자({report['min_chars_source']})",
        f"- 평가 문항 {len(items)} · 최종 보존 후보({a.final_source}) 적중 문항 {len(final_list)} · 최장 공통 최대 {report['final_max_lcs']}자 · 분류 {dict(classes)}",
        "- 결과: "
        + (
            "**멈춤 — 사람 확인(하한 이상 겹침)**"
            if stop
            else "멈춤 없음(모두 하한 미만 — 질문 틀 수준, 셈만)"
        ),
    ]
    Path(a.out, "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 3 if stop else 0


if __name__ == "__main__":
    sys.exit(main())
