# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한 글자 별칭(M·K·P·R·C …), 진행 줄 출력
"""digits 명령(계약 판 3, docs/tools/prep.md §17.21·§17.16 (c)) — 변환 산출(md_docs)과 그 raw 부모(원 PDF)를 견주어
쪽마다 숫자 재현율만 재는 CPU 명령. 변환(convert)의 산출·규칙은 건드리지 않고, 엔진·GPU 를 쓰지 않는다. **판정은 하지 않는다**(변환 원칙 C3) —
기준값을 적용해 표시를 다는 일은 소비자(정제 prep)의 몫이다.

흐름: precheck(md·raw 입력·같은 PDF 대조·표본 고르기 — 전수) → md 문서를 id 순 청크(CHUNK_FILES 개)로 나눠 청크마다 부분 산출물에 원자적으로 기록
(죽었다 다시 돌려도 끝난 청크는 건너뜀 — convert 와 같은 규칙) → 샤드·resolved_config·measures → postcheck(전수) 통과해야 manifest.

쪽 하나의 계산(이식 함수 `digit_recall_pages` — work/research/2026-11-01_cleaning/rules_candidates.py):
  layer = 원 PDF 의 그 쪽 텍스트층에서 **보이는** 글자(변환이 쓰는 「텍스트층」의 정의 — 보이지 않는 OCR 층은 변환 규칙상 출력에 들지 않음)
  out   = md 쪽 범위에서 렌더가 넣은 구조(쪽 표식·그림 자리·표 태그·표 칸 엔티티·제목 #)를 되돌린 글 + 그 쪽 page_parts 글
  이웃 쪽(쪽 번호가 이어지는)의 layer 가 글자까지 같으면(비지 않은) 한 묶음 — out 을 합쳐 한 번만 잼(같은 값을 묶음의 모든 쪽에 적음).
  recall = Σ_숫자 min(layer 개수, out 개) / layer 숫자 수. layer 숫자가 min_digits 미만이면 recall = null.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
import unicodedata
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import zstandard

from . import TOOL, TOOL_VERSION
from . import checks as C
from . import render as R
from . import run as RUN
from ._vendor import keyindex as K
from ._vendor import manifest as M
from ._vendor import partial as P
from .meaning import subset
from .params import CACHE_IGNORE, CONTRACT_VERSION, DigitsParams

COMMAND = "digits"
ROLE = "digits"
TYPE = "page_digits_jsonl"
MD_TYPE = "md_docs"
CHUNK_DOCS = 32  # 청크 = 고른 md 문서 id 순 32개(convert 의 CHUNK_FILES 와 같음 — 재개 단위)
SHARD_RECORDS = RUN.SHARD_RECORDS
ENGINE_NAME = "pdfium"  # 글자층을 읽는 라이브러리 — manifest producer.engine(엔진 프로세스가 아님)
MEASURE_NAME = "pdf2md.digits"
#: types.toml page_digits_jsonl.record 의 사본(`toolspec --check` 가 대조)
RECORD_SHAPE = "{id, md_content_id, pages[{page, group, layer_digits, out_digits, recall}]}"
#: 한 문서의 처리 결과 갈래(레코드 pages 는 ok 만 비지 않음 — 나머지는 pages = [] 이고 이 갈래가 measure·logs 에 남음)
DOC_STATUS = ("ok", "no_page_map", "layer_unreadable", "source_changed")
#: measure 의 재현율 분포 칸(고정 구간 — 판정이 아니라 분포)
HIST_BINS = (
    ("lt_0.50", 0.0, 0.5),
    ("0.50_0.85", 0.5, 0.85),
    ("0.85_0.95", 0.85, 0.95),
    ("0.95_0.99", 0.95, 0.99),
    ("ge_0.99", 0.99, 1.0000001),
)
_D = re.compile(r"\d")
_HIT_EPS = 1e-9


# ───────────────────────────── 순수 함수(이식) ─────────────────────────────


def _recall(layer: str, out: str) -> tuple[float | None, int, int]:
    """(재현율 | None, layer 숫자 수, out 숫자 수). layer 에 숫자가 없으면 None."""
    a = Counter(_D.findall(layer))
    b = Counter(_D.findall(out))
    n = sum(a.values())
    if n == 0:
        return None, 0, sum(b.values())
    return sum(min(v, b[k]) for k, v in a.items()) / n, n, sum(b.values())


def digit_groups(
    layers: Sequence[str],
    outs: Sequence[str],
    min_digits: int = 15,
    pages: Sequence[int] | None = None,
) -> list[dict[str, Any]]:
    """쪽마다 {group, layer_digits, out_digits, recall} — 이웃 쪽(`pages` 가 있으면 쪽 번호가 이어지는 쪽)과 layer 가 글자까지 같으면
    한 묶음(비지 않은 layer 만): out 을 이어 한 번만 재고 묶음의 모든 쪽에 같은 값을 적는다. `group` 은 1부터 문서 안 순서대로 매긴 묶음 번호
    (묶음이 아닌 쪽도 자기 번호 하나). layer_digits = 묶음이 같이 쓰는 layer 의 숫자 수(한 번), out_digits = 묶음 쪽들의 out 숫자 수 합.
    recall 은 layer 숫자 수가 min_digits 미만이면 None(판단 안 함 — 0 이 아님)."""
    if len(layers) != len(outs) or (pages is not None and len(pages) != len(layers)):
        raise ValueError("layers·outs·pages 길이가 다름")
    res: list[dict[str, Any]] = [{} for _ in layers]
    i = g = 0
    while i < len(layers):
        j = i
        while (
            j + 1 < len(layers)
            and layers[j + 1] == layers[i]
            and layers[i].strip()
            and (pages is None or pages[j + 1] == pages[j] + 1)
        ):
            j += 1
        r, n, m = _recall(layers[i], " ".join(outs[i : j + 1]))
        g += 1
        for k in range(i, j + 1):
            res[k] = {
                "group": g,
                "layer_digits": n,
                "out_digits": m,
                "recall": r if (r is not None and n >= min_digits) else None,
            }
        i = j + 1
    return res


def digit_recall_pages(
    layers: Sequence[str], outs: Sequence[str], min_digits: int = 15
) -> list[float | None]:
    """쪽별 재현율 — 조사 회차의 같은 이름 함수(rules_candidates.py)와 같은 값. layers[i] == layers[i-1] 인(비어 있지 않은) 쪽은 앞 쪽과 한 묶음으로
    보고 outs 를 합쳐 한 번만 잰다. 숫자가 min_digits 미만인 쪽은 None. 반환 길이 = 쪽 수."""
    return [x["recall"] for x in digit_groups(layers, outs, min_digits)]


def page_out_text(rec: Mapping[str, Any], page: int, parts: Mapping[int, list[str]]) -> str:
    """md 레코드의 쪽 하나의 「출력 글」 — 본문 범위에서 렌더가 넣은 구조를 되돌린 글 + 그 쪽 page_parts 글(이스케이프 되돌림 없이 — 숫자에 영향 없음)."""
    md = rec.get("md") or ""
    pm = next(p for p in rec["page_map"] if p["page"] == page)
    body, _escs = R.strip_structure(md[pm["start_char"] : pm["end_char"]])
    return body + " " + " ".join(parts.get(page, []))


def doc_pages(
    rec: Mapping[str, Any], layers: Mapping[int, str], min_digits: int
) -> list[dict[str, Any]]:
    """문서 하나의 pages[] — layers[쪽] = 그 쪽 원 PDF 글자층 문자열(page_map 의 모든 쪽에 있어야 함)."""
    parts: dict[int, list[str]] = {}
    for pp in rec.get("page_parts") or []:
        if pp.get("page") is not None:
            parts.setdefault(pp["page"], []).append(pp["text"])
    nums = [p["page"] for p in rec["page_map"]]
    ls = [layers[n] for n in nums]
    os_ = [page_out_text(rec, n, parts) for n in nums]
    got = digit_groups(ls, os_, min_digits, nums)
    return [{"page": n, **g} for n, g in zip(nums, got, strict=True)]


# ───────────────────────────── 문서 하나(프로세스 풀 일꾼) ─────────────────────────────


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def _empty_stat(status: str) -> dict[str, Any]:
    return {
        "status": status,
        "pages": 0,
        "measured": 0,
        "null": 0,
        "page_errors": 0,
        "groups": 0,
        "merged_groups": 0,
        "merged_pages": 0,
        "hist": {},
    }


def doc_job(job: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """(레코드, 통계) — 모듈 최상위(피클 가능). job = {rec(md 레코드 일부), path, sha256, md_content_id, min_digits}.
    PDF 를 못 읽거나 sha256 이 raw 행과 다르면 pages = [] 로 격리하고 갈래를 통계에 남긴다(파이프라인을 세우지 않음 — 산출 0 은 run 이 실패로 올림)."""
    rec = job["rec"]
    out = {"id": rec["id"], "md_content_id": job["md_content_id"], "pages": []}
    if not rec.get("page_map"):
        return out, _empty_stat("no_page_map")
    from . import textlayer as tl  # noqa: PLC0415 — pypdfium2 는 쓸 때만 읽음(못 읽으면 격리가 아니라 결함 — try 밖)

    path = Path(job["path"])
    try:
        if job.get("sha256") and _file_sha256(path) != job["sha256"]:
            return out, _empty_stat("source_changed")
        read = {
            x.page: x
            for x in tl.read_pages(path, [p["page"] for p in rec["page_map"]], chars=False)
        }
    except Exception:  # noqa: BLE001 — 다시 읽지 못함은 그 문서만 격리해 센다
        return out, _empty_stat("layer_unreadable")
    layers = {n: unicodedata.normalize("NFC", x.visible_text()) for n, x in read.items()}
    pages = doc_pages(rec, layers, job["min_digits"])
    out["pages"] = pages
    st = _empty_stat("ok")
    st["pages"] = len(pages)
    st["page_errors"] = sum(1 for x in read.values() if x.error)
    sizes = Counter(p["group"] for p in pages)
    st["groups"] = len(sizes)
    st["merged_groups"] = sum(1 for n in sizes.values() if n > 1)
    st["merged_pages"] = sum(n for n in sizes.values() if n > 1)
    hist: Counter = Counter()
    for p in pages:
        if p["recall"] is None:
            st["null"] += 1
            continue
        st["measured"] += 1
        hist[next(k for k, lo, hi in HIST_BINS if lo <= p["recall"] < hi)] += 1
    st["hist"] = dict(hist)
    return out, st


# ───────────────────────────── 입력(precheck) ─────────────────────────────


class Inputs:
    """precheck 가 읽은 것 — md 산출물·raw 행·고른 문서."""

    def __init__(self) -> None:
        self.problems: list[dict[str, str]] = []
        self.md_dir: Path | None = None
        self.md_manifest: dict[str, Any] | None = None
        self.raw: C.InputSet | None = None
        self.docs: list[dict[str, Any]] = []  # md 문서 전부의 {id, source_id} — id 순
        self.chosen: list[dict[str, Any]] = []  # 고른 문서의 {id, source_id, path, sha256, size}
        self.sampled_out = 0
        self.limited_out = 0
        self.pdfium_version: str | None = None


def md_shards(md_dir: Path) -> list[Path]:
    paths, _probs = C.shard_paths(md_dir / C.SHARD_DIR)
    return paths


def iter_md(md_dir: Path) -> Iterator[dict[str, Any]]:
    """md 산출물의 문서 레코드를 샤드 순서(= id 순)로 하나씩."""
    for p in md_shards(md_dir):
        yield from C.read_jsonl_zst(p)


def _problem(item: str, err: str, msg: str) -> dict[str, str]:
    return C.problem(item, err, msg)


def load_inputs(params: DigitsParams, ctx: C.Ctx) -> Inputs:
    """inputs.* 항목 전수 — 문제는 모두 `problems` 에 모은다(하나에서 멈추지 않음)."""
    s = Inputs()
    md_dir = C._resolve_art_path(params.md_in.path, ctx.output_dir)
    s.md_dir = md_dir
    try:
        man = M.read_manifest(md_dir)
    except M.ManifestError as e:
        s.problems.append(
            _problem(
                "inputs.md_manifest", "artifact_check_failed", f"md 입력 manifest 를 읽지 못함: {e}"
            )
        )
        return s
    if man is None:
        s.problems.append(
            _problem(
                "inputs.md_manifest",
                "input_missing",
                f"md 입력 산출물이 없음: <output>/{'/'.join(md_dir.parts[-3:])}",
            )
        )
        return s
    s.md_manifest = man
    bad = M.validate_manifest(man, md_dir)
    if man.get("type") != MD_TYPE:
        bad.append(f"type = {man.get('type')!r} ({MD_TYPE} 여야 함)")
    if (man.get("producer") or {}).get("tool") != TOOL:
        bad.append(f"만든 도구 = {(man.get('producer') or {}).get('tool')!r} ({TOOL} 여야 함)")
    if man.get("content_id") != params.md_in.content_id:
        bad.append("content_id 가 참조와 다름")
    if bad:
        s.problems.append(
            _problem(
                "inputs.md_manifest",
                "artifact_check_failed",
                "md 입력 manifest: " + "; ".join(bad[:5]),
            )
        )
        return s
    # ① md 의 raw 부모 = 받은 raw (같은 PDF 의 글자층과 견주려면 같은 원본이어야 함)
    raws = [p.get("content_id") for p in man.get("parents") or [] if p.get("role") == "raw"]
    if not raws:
        s.problems.append(
            _problem(
                "inputs.md_raw_parent",
                "input_invalid",
                "md 입력에 raw 부모가 없음(파일럿 방식 산출물 — 원 PDF 를 다시 열 길이 없음)",
            )
        )
    elif params.raw.content_id not in raws:
        s.problems.append(
            _problem(
                "inputs.md_raw_parent",
                "input_invalid",
                f"raw 입력 {params.raw.content_id[:23]}… 가 md 산출물의 raw 부모({raws[0][:23]}…)와 다름 — 같은 원본 파일 목록이어야 함",
            )
        )
    # ② md 표본 여부·철회
    why = M.sample_input_problem(man, md_dir, consumer_is_sample=params.is_sample)
    if why:
        s.problems.append(_problem("inputs.not_sample", "input_is_sample", why))
    revoked = C._revoked(ctx.output_dir)
    if (
        "_retired" in md_dir.parts
        or man["content_id"] in revoked
        or any(p.get("content_id") in revoked for p in man.get("parents") or [])
    ):
        s.problems.append(
            _problem(
                "upstream.revoked",
                "upstream_revoked",
                "md 입력 산출물(또는 그 parent)이 철회·은퇴됨",
            )
        )
    # ③ raw 원본 파일 목록(convert 와 같은 소비자 검사 — 파일 존재·크기 포함)
    duck = SimpleNamespace(raw=params.raw, is_sample=params.is_sample)
    raw = C._load_normal(duck, ctx)  # type: ignore[arg-type]
    s.raw = raw
    s.problems += raw.problems
    # ④ md 문서 → raw 행
    by_id = {r["id"]: r for r in raw.rows}
    ids: list[str] = []
    try:
        for rec in iter_md(md_dir):
            s.docs.append({"id": rec.get("id"), "source_id": rec.get("source_id")})
            ids.append(str(rec.get("id")))
    except (ValueError, UnicodeDecodeError, zstandard.ZstdError, OSError) as e:
        s.problems.append(
            _problem("inputs.md_manifest", "artifact_check_failed", f"md 샤드를 읽지 못함: {e}")
        )
        return s
    if len(set(ids)) != len(ids) or ids != sorted(ids):
        s.problems.append(
            _problem(
                "inputs.md_manifest", "artifact_check_failed", "md 문서 id 가 겹치거나 id 순이 아님"
            )
        )
    missing = [d["id"] for d in s.docs if d["source_id"] not in by_id]
    if missing:
        s.problems.append(
            _problem(
                "inputs.docs_in_raw",
                "input_invalid",
                f"md 문서 {len(missing)}개의 source_id 가 raw 원본 파일 목록(convert ∧ route = pdf2md 행)에 없음: {missing[:3]}",
            )
        )
    if not s.docs:
        s.problems.append(
            _problem("inputs.docs_selected", "no_rows_selected", "md 산출물에 문서가 없음")
        )
        return s
    rows = [
        {"id": d["id"], "path": by_id[d["source_id"]]["path"], "_raw": by_id[d["source_id"]]}
        for d in s.docs
        if d["source_id"] in by_id
    ]
    chosen, s.sampled_out, s.limited_out = C.choose(rows, params.sample, params.limit)
    s.chosen = [
        {
            "id": r["id"],
            "path": r["_raw"].get("path_on_disk") or r["_raw"]["path"],
            "sha256": r["_raw"].get("sha256"),
            "size": r["_raw"].get("size"),
        }
        for r in chosen
    ]
    if not s.chosen and not missing:
        s.problems.append(_problem("inputs.docs_selected", "no_rows_selected", "고른 문서 0"))
    return s


def env_problems(ctx: C.Ctx, s: Inputs) -> list[dict[str, str]]:
    from . import envcheck  # noqa: PLC0415

    out = [_problem(p.item, p.error, p.message) for p in envcheck.check_python_deps(ctx.repo_root)]
    for item, d in (("output.dir_writable", ctx.output_dir), ("work.cache_writable", ctx.work_dir)):
        try:
            d.mkdir(parents=True, exist_ok=True)
            t = d / f"{M.TMP_DIR_PREFIX}digits{os.getpid()}"
            t.mkdir()
            t.rmdir()
        except OSError as e:
            where = "output" if "output" in item else "work"
            out.append(
                _problem(item, "output_not_writable", f"<{where}> 에 쓸 수 없음: {e.strerror}")
            )
    if not out:
        from importlib import metadata  # noqa: PLC0415

        s.pdfium_version = metadata.version("pypdfium2")
    return out


def identity(params: DigitsParams, s: Inputs):
    md_cid = s.md_manifest["content_id"]
    pd = params.model_dump(mode="json")
    body_params = {k: v for k, v in pd.items() if k not in CACHE_IGNORE}
    body: dict[str, Any] = {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": ROLE,
        "command": COMMAND,
        "contract_version": CONTRACT_VERSION,
        "params": body_params,
        "params_hash_excludes": list(CACHE_IGNORE),
        "parents_in_run": {},
    }
    parents = [
        {"role": "md", "content_id": md_cid},
        {"role": "raw", "content_id": params.raw.content_id},
    ]
    versions = {"pypdfium2": s.pdfium_version or ""}
    key = M.derivation_key(
        parents=parents,
        params_hash=M.params_hash(body_params),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=TOOL,
        tool_version=TOOL_VERSION,
        engine=ENGINE_NAME,
        engine_versions=versions,
        contract_version=CONTRACT_VERSION,
        source_digest=M.tree_digest([RUN.SRC_DIR], RUN.REPO_ROOT),
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=None,
    )
    return body, parents, versions, key


def approval_problems(params: DigitsParams, ctx: C.Ctx, inputs: Inputs):
    """승인 토큰은 현행 코드로 만든 같은 입력·문턱의 완성 표본만 가리킬 수 있다."""
    value = params.full_run_approval or ""
    wanted = {
        k: v
        for k, v in params.model_dump(mode="json").items()
        if k not in (*CACHE_IGNORE, "sample", "limit")
    }
    for token in value.split(","):
        match = re.fullmatch(r"D2-[0-9]{4}@([0-9a-f]{12})", token.strip())
        if not match:
            continue
        for directory in ctx.output_dir.glob(f"pdf2md/*/{match[1]}"):
            try:
                manifest = M.read_manifest(directory)
                if not isinstance(manifest, dict):
                    continue
                body = M.read_resolved_config(directory / M.RESOLVED_CONFIG_NAME)["body"]
                sample = DigitsParams.model_validate(body["params"])
                got = {
                    k: v
                    for k, v in sample.model_dump(mode="json").items()
                    if k not in (*CACHE_IGNORE, "sample", "limit")
                }
                if (
                    body.get("command") != COMMAND
                    or manifest.get("type") != TYPE
                    or not sample.is_sample
                    or got != wanted
                ):
                    continue
                if manifest["derivation_key"] == identity(sample, inputs)[3] and not M.verify_dir(
                    directory
                ):
                    return []
            except (OSError, ValueError, KeyError, M.ManifestError):
                continue
    return [
        _problem(
            "output.full_run_approval",
            "full_run_not_approved",
            "쪽 숫자 전체 실행은 같은 코드·입력·숫자 기준으로 만든 표본 승인이 필요합니다. convert.digits_full_run_approval_by_source의 원천별 승인 값을 확인합니다.",
        )
    ]


def precheck(params: DigitsParams, ctx: C.Ctx) -> tuple[list[dict[str, str]], Inputs]:
    """시작 전 검사 전수 — (실패 목록, 입력). 전체 실행은 같은 코드·입력·숫자 기준의 표본 승인도 확인한다(H20 A8)."""
    s = load_inputs(params, ctx)
    probs = list(s.problems)
    if ctx.corpus_dir is None or not ctx.corpus_dir.is_dir():
        probs.append(
            _problem(
                "inputs.manifest", "paths_unknown", "corpus_dir 를 모름(원 PDF 를 다시 열어야 함)"
            )
        )
    probs += env_problems(ctx, s)
    if not probs and not params.is_sample:
        probs += approval_problems(params, ctx, s)
    return probs, s


# ───────────────────────────── 산출 ─────────────────────────────


def _dump(o: Any) -> str:
    return json.dumps(o, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _chunks(items: list[Any], n: int) -> Iterator[list[Any]]:
    for k in range(0, len(items), n):
        yield items[k : k + n]


def _iter_selected(md_dir: Path, ids: set[str]) -> Iterator[dict[str, Any]]:
    for rec in iter_md(md_dir):
        if rec.get("id") in ids:
            yield rec


def build_measure(stats: Sequence[Mapping[str, Any]], s: Inputs, p: DigitsParams) -> dict[str, Any]:
    st = Counter(x["status"] for x in stats)
    hist: Counter = Counter()
    for x in stats:
        hist.update(x["hist"])
    pages = sum(x["pages"] for x in stats)
    return {
        "min_digits": p.min_digits,
        "docs": {
            "in_md": len(s.docs),
            "selected": len(s.chosen),
            "written": len(stats),
            **{k: st.get(k, 0) for k in DOC_STATUS},
        },
        "pages": {
            "total": pages,
            "recall_measured": sum(x["measured"] for x in stats),
            "recall_null_below_min_digits": sum(x["null"] for x in stats),
            "layer_read_errors": sum(x["page_errors"] for x in stats),
        },
        "groups": {
            "count": sum(x["groups"] for x in stats),
            "merged_groups": sum(x["merged_groups"] for x in stats),
            "merged_pages": sum(x["merged_pages"] for x in stats),
        },
        "recall_hist": {k: hist.get(k, 0) for k, _lo, _hi in HIST_BINS},
        "meaning": {
            "docs.in_md": "입력 md 산출물의 문서 수(표본이면 그 가운데 selected 만 처리)",
            "docs.no_page_map": "쪽 지도가 없는 문서(변환 실패·OCR 전용 등) — 레코드는 있고 pages = [] (재현율을 모름 — 0 이 아님)",
            "docs.layer_unreadable": "원 PDF 를 다시 열지 못한 문서 — pages = [] 로 격리(logs/digits_isolated.json 에 id)",
            "docs.source_changed": "원 PDF 의 sha256 이 원본 파일 목록의 값과 다른 문서 — pages = [] 로 격리",
            "pages.total": "처리한 문서의 page_map 쪽 수(제외된 쪽은 셈 밖)",
            "pages.recall_null_below_min_digits": "글자층 숫자가 min_digits 미만이라 재현율을 판단하지 않은 쪽(recall = null)",
            "groups.merged_pages": "이웃 쪽과 글자층이 글자까지 같아 한 묶음으로 합쳐 잰 쪽 수",
            "recall_hist": "재현율이 잰 쪽의 분포(고정 구간 — 판정이 아님)",
        },
    }


def _write_shards(d: Path, recs: list[dict[str, Any]]) -> None:
    if not recs:
        return
    (d / C.SHARD_DIR).mkdir()
    cz = zstandard.ZstdCompressor(level=RUN.ZSTD_LEVEL)
    for k in range(0, len(recs), SHARD_RECORDS):
        data = "".join(_dump(r) + "\n" for r in recs[k : k + SHARD_RECORDS]).encode("utf-8")
        (d / C.SHARD_DIR / f"shard_{k // SHARD_RECORDS:06d}.jsonl.zst").write_bytes(
            cz.compress(data)
        )


def run(
    params: DigitsParams,
    ctx: C.Ctx,
    bundle: dict[str, Any],
    *,
    argv: list[str],
    t0: float,
    precheck_only: bool,
) -> dict[str, Any]:
    """digits 하나 — 성공이면 status 의 산출 칸 {digits: <도구>/<이름>/<id12>, cached}. 분류된 실패는 RUN.Fail."""
    fails, s = precheck(params, ctx)
    if precheck_only:
        print(json.dumps({"precheck": fails}, ensure_ascii=False))
        raise SystemExit(2 if fails else 0)
    if fails:
        raise RUN.Fail(fails[0]["error"], fails[0]["message"], fails, precheck=True)
    assert s.md_dir is not None and s.md_manifest is not None and s.raw is not None
    assert ctx.corpus_dir is not None
    out = ctx.output_dir
    md_cid = s.md_manifest["content_id"]
    pd = params.model_dump(mode="json")
    body, parents, versions, key = identity(params, s)
    body_params = body["params"]
    name = (bundle.get("outputs") or {}).get(ROLE)
    if not name:
        raise RUN.Fail("param_invalid", "params 꾸러미에 outputs.digits(산출물 이름)가 없음")
    hit, _why = K.lookup(out, key, tool=TOOL, name=name)
    if hit is not None:
        bad = M.verify_dir(hit)
        if bad:
            raise RUN.Fail(
                "artifact_check_failed", f"재사용하려던 완성본이 manifest 와 다름: {bad[0]}"
            )
        return {ROLE: hit.relative_to(out).as_posix(), "cached": {ROLE: True}}
    part = P.Partial(out, key, COMMAND)
    crash_after = int(os.environ.get("PMODEL_PDF2MD_CRASH_AFTER") or 0)
    n_workers = RUN._n_workers()
    by_id = {c["id"]: c for c in s.chosen}
    ids = [c["id"] for c in s.chosen]  # id 순(choose 가 정렬)
    stream = _iter_selected(s.md_dir, set(ids))
    recs: list[dict[str, Any]] = []
    stats: list[dict[str, Any]] = []
    isolated: dict[str, list[str]] = {}
    fresh = 0
    for k, chunk_ids in enumerate(_chunks(ids, CHUNK_DOCS)):
        cname = f"chunk-{k:05d}.jsonl"
        sig = (
            M.KEY_PREFIX
            + hashlib.sha256(
                _dump(
                    [md_cid, params.min_digits, [[i, by_id[i]["sha256"]] for i in chunk_ids]]
                ).encode()
            ).hexdigest()
        )
        docs = [
            next(stream) for _ in chunk_ids
        ]  # 같은 md 순서 — 끝난 청크도 읽어 넘김(PDF 는 열지 않음)
        if part.done(cname, sig) is not None:
            for line in (part.dir / cname).read_text(encoding="utf-8").splitlines():
                o = json.loads(line)
                recs.append(o["record"])
                stats.append(o["stat"])
            continue
        part.claim(cname, sig)
        jobs = [
            {
                "rec": {
                    "id": d["id"],
                    "md": d.get("md") or "",
                    "page_map": d.get("page_map") or [],
                    "page_parts": d.get("page_parts") or [],
                },
                "path": str(ctx.corpus_dir / by_id[d["id"]]["path"]),
                "sha256": by_id[d["id"]]["sha256"],
                "md_content_id": md_cid,
                "min_digits": params.min_digits,
            }
            for d in docs
        ]
        results = C._map_docs(doc_job, jobs, n_workers)
        lines = []
        for rec, st in results:
            recs.append(rec)
            stats.append(st)
            lines.append(_dump({"record": rec, "stat": st}))
        part.write_file(cname, ("\n".join(lines) + "\n").encode("utf-8"))
        part.complete(cname, sig, {"records": len(chunk_ids)}, [cname])
        fresh += 1
        print(
            f"{TOOL}: digits 청크 {k + 1}/{-(-len(ids) // CHUNK_DOCS)} 끝({len(recs)}/{len(ids)} 문서)",
            flush=True,
        )
        if crash_after and fresh >= crash_after:
            sys.stdout.flush()
            os._exit(RUN.CRASH_EXIT)
    for r, st in zip(recs, stats, strict=True):
        if st["status"] in ("layer_unreadable", "source_changed"):
            isolated.setdefault(st["status"], []).append(r["id"])
    # 산출 0 은 실패(「디렉터리는 있고 내용이 없는」 모양으로 조용히 끝나지 않게): 쪽이 있어야 할 문서가 하나라도 있는데 쪽이 하나도 안 나오면 멈춤
    expect_pages = sum(1 for st in stats if st["status"] != "no_page_map")
    got_pages = sum(st["pages"] for st in stats)
    if expect_pages and got_pages == 0:
        raise RUN.Fail(
            "input_missing",
            f"쪽 숫자를 하나도 못 쟀음 — 쪽 지도가 있는 문서 {expect_pages}개가 모두 원 PDF 를 못 열었거나 sha256 이 다름"
            f"(corpus_dir 가 맞는지, 원천 파일이 바뀌지 않았는지 확인). 갈래: { {k: len(v) for k, v in isolated.items()} }",
        )
    order = sorted(range(len(recs)), key=lambda i: recs[i]["id"])
    recs = [recs[i] for i in order]
    stats = [stats[i] for i in order]
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    _write_shards(w.path, recs)
    M.write_resolved_config(w.path, body=body)
    wall = round(time.monotonic() - t0, 3)
    rss = RUN.peak_rss_mb()
    meas: dict[str, Any] = {MEASURE_NAME: build_measure(stats, s, params)}
    meas["pdf2md.sample"] = sample_measure(params, s)
    meas["pdf2md.extrapolated_full"] = extrapolate(meas["pdf2md.sample"], wall, rss)
    meas["pdf2md.wall_seconds"] = wall
    meas["pdf2md.peak_rss_mb"] = rss
    (w.path / M.MEASURES_NAME).write_text(
        json.dumps(meas, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    logs = w.path / M.LOGS_DIR
    logs.mkdir(exist_ok=True)
    (logs / "measures_meaning.json").write_text(
        json.dumps(subset(keep=set(meas)), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (logs / "digits_isolated.json").write_text(
        json.dumps(
            {k: sorted(v) for k, v in sorted(isolated.items())},
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    paths = {
        "output_dir": {"path": str(out), "origin": "인자"},
        "work_dir": {"path": str(ctx.work_dir), "origin": "인자"},
        "corpus_dir": {"path": str(ctx.corpus_dir), "origin": "인자"},
    }
    M.write_run_context(
        w.path,
        argv=argv,
        recipe=bundle.get("recipe"),
        origin=bundle.get("origin") or {},
        paths=paths,
        re_run=f"pmodel tool {TOOL} {COMMAND} -c {M.RESOLVED_CONFIG_NAME}",
        params_ignored={
            **{k: pd[k] for k in CACHE_IGNORE if k in pd},
            "document_pool_workers": n_workers,
        },
        dotlist=None,
    )
    post = postcheck(
        w.path,
        PostInputs(
            md_dir=s.md_dir,
            expect_ids=ids,
            md_content_id=md_cid,
            min_digits=params.min_digits,
            abs_paths=C.os_paths(ctx),
        ),
    )
    bad = C.failed(post)
    if bad:
        w.abort()
        raise RUN.Fail("postcheck_failed", f"{bad[0]['item']}: {bad[0]['message']}", bad)
    rights = (s.md_manifest or {}).get("rights")
    final = w.commit(
        {
            "contract_version": CONTRACT_VERSION,
            "resumed_from": P.resumed_from(part),
            "derivation_key": key,
            "name": name,
            "type": TYPE,
            "provenance_class": "derived",
            "parents": parents,
            "producer": {
                "tool": TOOL,
                "tool_version": TOOL_VERSION,
                "engine": ENGINE_NAME,
                "engine_versions": versions,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash(body_params),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": {a: (rights or {}).get(a, "deny") for a in M.RIGHT_ACTIONS},
            "measures": M.MEASURES_NAME,
        }
    )
    K.record(out, key, final)
    if not P.cleanup(out, key):
        print(
            f"{TOOL}: 경고 — 부분 산출물 _partial/{key.split(':')[-1]}/ 를 지우지 못함(산출물은 완성)",
            file=sys.stderr,
        )
    print(
        f"chunks_processed={fresh} chunks_skipped={len(part.resumed)} docs={len(ids)}",
        flush=True,
    )
    return {ROLE: final.relative_to(out).as_posix(), "cached": {ROLE: False}}


def sample_measure(p: DigitsParams, s: Inputs) -> dict[str, Any] | None:
    """pdf2md.sample(ingest 판 7 꼴) — 표본 실행이 아니면 null."""
    if not p.is_sample:
        return None
    rows = s.raw.rows if s.raw is not None else []
    sizes = {r["id"]: int(r.get("size") or 0) for r in rows}
    src = {d["id"]: d["source_id"] for d in s.docs}
    bl = sum(sizes.get(src.get(d["id"], ""), 0) for d in s.docs)
    bs = sum(int(c.get("size") or 0) for c in s.chosen)
    mode, value = (
        ("files", p.sample["files"])
        if p.sample and "files" in p.sample
        else ("fraction", p.sample["fraction"])
        if p.sample
        else ("limit", p.limit)
    )
    return {
        "mode": mode,
        "value": value,
        "limit": p.limit,
        "files_located": len(s.docs),
        "bytes_located": bl,
        "files_sampled": len(s.chosen),
        "bytes_sampled": bs,
        "byte_ratio": (bs / bl) if bl else 1.0,
    }


def extrapolate(sm: Mapping[str, Any] | None, wall: float, rss: float) -> dict[str, Any] | None:
    """pdf2md.extrapolated_full — 표본 실행에서만(바이트 비례, gpu 0). 메모리는 늘리지 않음(워커 수가 상한)."""
    if not sm:
        return None
    ratio = sm.get("byte_ratio") or 1.0
    return {
        "basis": "bytes_linear",
        "wall_seconds": round(wall / ratio, 3) if ratio else wall,
        "peak_rss_mb": rss,
        "gpu_seconds": 0.0,
    }


# ───────────────────────────── postcheck ─────────────────────────────


class PostInputs:
    """digits postcheck 가 산출물 밖에서 받는 것."""

    def __init__(
        self,
        *,
        md_dir: Path | None,
        expect_ids: Sequence[str] | None,
        md_content_id: str | None,
        min_digits: int,
        abs_paths: tuple[str, ...] = (),
    ) -> None:
        self.md_dir, self.expect_ids = md_dir, expect_ids
        self.md_content_id, self.min_digits, self.abs_paths = md_content_id, min_digits, abs_paths


def _page_problems(
    rec: Mapping[str, Any], pages_in_map: set[int] | None, min_digits: int
) -> list[str]:
    out: list[str] = []
    rid = rec.get("id")
    pages = rec.get("pages")
    if not isinstance(pages, list):
        return [f"{rid}: pages 가 목록이 아님"]
    last = 0
    by_group: dict[int, list[Mapping[str, Any]]] = {}
    for x in pages:
        if not isinstance(x, dict) or set(x) != {
            "page",
            "group",
            "layer_digits",
            "out_digits",
            "recall",
        }:
            out.append(f"{rid}: pages 항목의 키가 계약과 다름: {x!r}")
            continue
        pg, g, n, m, r = x["page"], x["group"], x["layer_digits"], x["out_digits"], x["recall"]
        for k, v, lo in (
            ("page", pg, 1),
            ("group", g, 1),
            ("layer_digits", n, 0),
            ("out_digits", m, 0),
        ):
            if type(v) is not int or v < lo:
                out.append(f"{rid}: 쪽 {pg!r} {k} = {v!r} (정수 ≥ {lo} 여야 함)")
        if type(pg) is int and pg <= last:
            out.append(f"{rid}: 쪽 번호가 오름차순이 아님({last} → {pg})")
        if type(pg) is int:
            last = pg
        if pages_in_map is not None and pg not in pages_in_map:
            out.append(f"{rid}: 쪽 {pg} 이 md 문서 page_map 에 없음")
        if r is not None:
            if type(r) not in (int, float) or isinstance(r, bool) or not 0.0 <= r <= 1.0:
                out.append(f"{rid}: 쪽 {pg} recall = {r!r} (0~1 의 수 | null)")
            elif type(n) is int and type(m) is int:
                hit = r * n
                if n < min_digits:
                    out.append(
                        f"{rid}: 쪽 {pg} 글자층 숫자 {n} < 문턱 {min_digits} 인데 recall 이 null 이 아님"
                    )
                if abs(hit - round(hit)) > _HIT_EPS * max(1, n) or round(hit) > min(n, m):
                    out.append(
                        f"{rid}: 쪽 {pg} recall×layer_digits = {hit:.6f} 가 일치 숫자 수(정수 ≤ min(layer, out))가 아님"
                    )
        elif type(n) is int and n >= min_digits:
            out.append(f"{rid}: 쪽 {pg} 글자층 숫자 {n} ≥ 문턱 {min_digits} 인데 recall = null")
        if type(g) is int:
            by_group.setdefault(g, []).append(x)
    gs = sorted(by_group)
    if gs and gs != list(range(1, len(gs) + 1)):
        out.append(f"{rid}: 묶음 번호가 1 부터 연속이 아님 {gs[:5]}")
    for g, xs in by_group.items():
        if len({(y["layer_digits"], y["out_digits"], y["recall"]) for y in xs}) > 1:
            out.append(f"{rid}: 묶음 {g} 의 쪽들이 서로 다른 값을 가짐")
        nums = [y["page"] for y in xs if type(y.get("page")) is int]
        if nums and nums != list(range(nums[0], nums[0] + len(nums))):
            out.append(f"{rid}: 묶음 {g} 의 쪽 번호가 이어지지 않음 {nums[:5]}")
    # 묶음은 쪽 번호 순으로 이어서 매겨짐 — 번호가 줄어들면 안 됨
    gl = [x["group"] for x in pages if isinstance(x, dict) and type(x.get("group")) is int]
    if gl != sorted(gl):
        out.append(f"{rid}: 묶음 번호가 쪽 순서와 어긋남")
    return out


def postcheck(artifact_dir: Path, post: PostInputs) -> dict[str, list[str]]:
    """[[produces]] digits 의 postcheck 전수 — {검사 이름: 문제 목록}(빈 목록 = 통과). manifest 를 쓰기 전에 부른다."""
    d = Path(artifact_dir)
    res: dict[str, list[str]] = {}
    top = {p.name for p in d.iterdir()} - {M.MANIFEST_NAME, M.MEASURES_NAME, M.LOGS_DIR}
    paths, sp = C.shard_paths(d / C.SHARD_DIR)
    res["layout.documents_shards"] = sp + [
        f"산출물 맨 위에 모르는 것: {sorted(top - C.OK_TOP)}"
    ] * bool(top - C.OK_TOP)
    recs: list[dict[str, Any]] = []
    parse: list[str] = []
    for p in paths:
        try:
            recs.extend(C.read_jsonl_zst(p))
        except (ValueError, UnicodeDecodeError, zstandard.ZstdError) as e:
            parse.append(f"{p.name}: {e}")
    res["jsonl.parse_utf8"] = parse
    req: list[str] = []
    for r in recs:
        if set(r) != {"id", "md_content_id", "pages"}:
            req.append(f"{r.get('id')!r}: 키가 계약과 다름 {sorted(r)}")
        for k in ("id", "md_content_id"):
            if not isinstance(r.get(k), str) or not r.get(k):
                req.append(f"{r.get('id')!r}: {k} 가 비지 않은 문자열이 아님")
    res["record.required_fields"] = req[:50]
    ids = [r.get("id") for r in recs]
    res["record.id_unique"] = [] if len(set(ids)) == len(ids) else ["id 가 겹침"]
    res["record.order_by_id"] = (
        [] if ids == sorted(ids, key=str) else ["문서 순서가 id 오름차순이 아님"]
    )
    # digits.pages_in_map — 쪽 ⊆ 그 md 문서 page_map 의 쪽 + 묶음·재현율 일관(위 _page_problems)
    pim: list[str] = []
    maps: dict[str, set[int]] | None = None
    if post.md_dir is not None:
        maps = {}
        try:
            for rec in iter_md(post.md_dir):
                maps[str(rec.get("id"))] = {p["page"] for p in rec.get("page_map") or []}
        except (ValueError, UnicodeDecodeError, zstandard.ZstdError, OSError) as e:
            pim.append(f"md 샤드를 읽지 못함: {e}")
            maps = None
    for r in recs:
        if maps is not None and str(r.get("id")) not in maps:
            pim.append(f"{r.get('id')}: md 산출물에 없는 문서")
            continue
        pim += _page_problems(
            r, maps[str(r["id"])] if maps is not None and "id" in r else None, post.min_digits
        )
    res["digits.pages_in_map"] = pim[:50]
    # pdf2md.digits_docs_closed — 레코드 = 고른 문서(표본·limit 반영)와 정확히 같음
    if post.expect_ids is None:
        res["pdf2md.digits_docs_closed"] = ["고른 문서 목록을 모름"]
    else:
        want, got = set(post.expect_ids), set(map(str, ids))
        res["pdf2md.digits_docs_closed"] = (
            []
            if want == got
            else [
                f"레코드 id ≠ 고른 문서: 없음 {sorted(want - got)[:3]}, 남음 {sorted(got - want)[:3]}"
            ]
        )
    res["digits.md_matches"] = (
        []
        if post.md_content_id is None
        else [
            f"{r.get('id')}: md_content_id = {r.get('md_content_id')!r}"
            for r in recs
            if r.get("md_content_id") != post.md_content_id
        ][:5]
    )
    try:
        measures = json.loads((d / M.MEASURES_NAME).read_text(encoding="utf-8"))
        names = {
            MEASURE_NAME,
            "pdf2md.sample",
            "pdf2md.extrapolated_full",
            "pdf2md.wall_seconds",
            "pdf2md.peak_rss_mb",
        }
        res["artifact.measures_present"] = (
            []
            if set(measures) == names
            else [
                f"measures 이름 차이: 없음 {sorted(names - set(measures))}, 남음 {sorted(set(measures) - names)}"
            ]
        )
        lg = measures.get(MEASURE_NAME) or {}
        pages_n = sum(len(r.get("pages") or []) for r in recs)
        res["pdf2md.digits_ledger_closure"] = (
            []
            if (lg.get("pages") or {}).get("total") == pages_n
            and (lg.get("docs") or {}).get("written") == len(recs)
            else [
                f"measure 장부(쪽 {(lg.get('pages') or {}).get('total')}·문서 {(lg.get('docs') or {}).get('written')}) ≠ 레코드(쪽 {pages_n}·문서 {len(recs)})"
            ]
        )
    except (OSError, ValueError) as e:
        res["artifact.measures_present"] = [f"measures.json 을 읽지 못함: {e}"]
        res["pdf2md.digits_ledger_closure"] = []
    try:
        body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
        res["artifact.resolved_config"] = M.check_resolved_body(body)
    except (OSError, M.ManifestError, ValueError) as e:
        res["artifact.resolved_config"] = [f"resolved_config 를 읽지 못함: {e}"]
    listed = {rel for rel, _ in M.content_files(d)}
    want_files = {f"{C.SHARD_DIR}/{p.name}" for p in paths} | {M.RESOLVED_CONFIG_NAME}
    res["artifact.files_listed"] = (
        [f"내용 파일 차이: {sorted(listed ^ want_files)[:10]}"] if listed != want_files else []
    )
    res["pdf2md.no_absolute_paths"] = C.absolute_path_hits(d, post.abs_paths)
    return res
