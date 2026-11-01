# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001 — 제품 모듈은 늦게 import(수집이 구현 도중 상태에 깨지지 않게), 한글 문장
"""ingest 계약 판 9(ingest.md §14) 독립 시험 공통(test-engineer).

- 실행: 합성 corpus(fixtures/v9_te/make_v9.py)를 `register --params`(정식 진입)로 소켓 차단 subprocess 에 실행(ingest_qa_te_lib.run_qa).
  세션 하나에 (원천, 변형) 마다 한 번만 돌리고 결과를 둔다(시험 파일들이 같은 산출물을 읽음).
- 기대값: 이 파일의 오라클 함수(`rel_of`·`qgroup`·`doc_id_with_suffix`…)가 **계약 문안(§14.2)에서 따로** 계산한다 — 제품 코드를 가져다 쓰지 않는다.
- 독립 검사: pmodel_testing.qa_oracle(타입·모양)·artifacts.check_text_jsonl·origin_rules.ledger_problems.
"""

from __future__ import annotations

import atexit
import copy
import hashlib
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import unicodedata
from pathlib import Path
from typing import Any, NamedTuple

import ingest_golden_lib as G
import ingest_qa_te_lib as L
from pmodel_testing import artifacts as A

HERE = Path(__file__).resolve().parent
# 음성 대조(fixtures/v9_te/mutation_check.py): env PMODEL_TE_SRC_BASE 가 망가뜨린 제품 소스 사본을 가리키면 in-process 검사(precheck·postcheck)도
# 그 사본을 쓴다 — subprocess 쪽은 run() 이 같은 사본을 PYTHONPATH 로 준다. 평소(env 없음)에는 아무 일도 하지 않는다.
if os.environ.get("PMODEL_TE_SRC_BASE"):
    sys.path.insert(0, os.environ["PMODEL_TE_SRC_BASE"])
TYPES = G.ROOT / "packages/pmodel-core/src/pmodel_core/spec/types.toml"


def _load(name: str, path: Path):
    import sys

    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


MK = _load("make_v9", HERE / "fixtures" / "v9_te" / "make_v9.py")


# ═══════════════════ 계약 문안 오라클(§14.2) ═══════════════════
def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def _glob_dir(g: str) -> str:
    """glob 의 첫 와일드카드 앞 디렉터리. 와일드카드가 없으면 그 파일의 디렉터리(§14.2 ②)."""
    parts = g.split("/")
    out: list[str] = []
    for p in parts[:-1]:
        if any(c in p for c in "*?["):
            break
        out.append(p)
    else:
        # 마지막 요소만 와일드카드이거나 파일: 디렉터리 부분은 parts[:-1]
        return "/".join(parts[:-1])
    return "/".join(out)


def common_prefix(globs: list[str]) -> str:
    dirs = [_glob_dir(g).split("/") for g in globs]
    pre = dirs[0]
    for d in dirs[1:]:
        n = 0
        while n < min(len(pre), len(d)) and pre[n] == d[n]:
            n += 1
        pre = pre[:n]
    return "/".join(pre)


def rel_of(path: str, globs: list[str]) -> str:
    pre = common_prefix(globs)
    assert path.startswith(pre + "/"), (path, pre)
    return path[len(pre) + 1 :]


def qgroup(source: str, question: str, context: str = "") -> str:
    """§14.2 ⑪ 묶음 키 — <source>:q:<sha256(NFC(질문) + "\\n" + NFC(지문 또는 빈 문자열)) 앞 16자>."""
    h = hashlib.sha256((nfc(question) + "\n" + nfc(context or "")).encode("utf-8")).hexdigest()
    return f"{source}:q:{h[:16]}"


def with_suffixes(keys: list[str]) -> list[str]:
    """원천 순서대로 같은 키의 둘째부터 `:2`·`:3`… 를 붙인다(§14.2 ②)."""
    seen: dict[str, int] = {}
    out = []
    for k in keys:
        seen[k] = seen.get(k, 0) + 1
        out.append(k if seen[k] == 1 else f"{k}:{seen[k]}")
    return out


def strict_loads(line: bytes | str) -> Any:
    """JSON 표준 밖 수(NaN·±Infinity)를 거부하는 파서 — jsonl.parse_utf8 의 뜻."""

    def bad(c):
        raise ValueError(f"표준 JSON 밖의 수 {c}")

    return json.loads(line, parse_constant=bad)


def strict_records(art: Path, sub: str) -> list[dict]:
    """산출물 샤드를 표준 JSON 으로만 읽는다(NaN 이 있으면 ValueError)."""
    out = []
    for f in sorted((art / sub).glob("*.jsonl.zst")):
        for ln in A.read_zst_lines(f):
            if ln.strip():
                out.append(strict_loads(ln))
    return out


# ═══════════════════ 실행 ═══════════════════
class Run(NamedTuple):
    key: str
    proc: Any
    out: Path
    corpus: Path
    arts: dict[str, Path]
    files: list[str]


_SESSION: Path | None = None
_CACHE: dict[tuple, Run] = {}


def session() -> Path:
    global _SESSION
    if _SESSION is None:
        _SESSION = Path(tempfile.mkdtemp(prefix="v9te_"))
        atexit.register(shutil.rmtree, _SESSION, True)
    return _SESSION


def fresh_dir(name: str) -> Path:
    d = Path(tempfile.mkdtemp(prefix=f"{name}_", dir=session()))
    return d


_CORPORA: dict[str, tuple[Path, list[str]]] = {}


def corpus(key: str) -> tuple[Path, list[str]]:
    """원천 하나의 합성 corpus(세션 공유 — 읽기만)."""
    if key not in _CORPORA:
        c = fresh_dir(f"corpus_{key}") / "corpus"
        files = MK.build(c, key)
        _CORPORA[key] = (c, files)
    return _CORPORA[key]


def _arts(out: Path, key: str, sample: dict | None = None) -> dict[str, Path]:
    """산출물 이름마다 완성본 하나. 판 11 잠금 때문에 같은 out 에 표본 실행 산출물(승인 근거)이 함께 있으면 표본 아닌 쪽을 고른다."""
    import ingest_v3_lib as V3

    a = G.find_artifacts(out)
    stem = key.replace("_", "-")
    res: dict[str, Path] = {}
    for k in ("raw", "text", "qa"):
        name = f"{stem}-{k}"
        if name not in a:
            continue
        lst = a[name]
        if len(lst) > 1:
            lst = [
                d
                for d in lst
                if ((V3.read_resolved(d)[1].get("params") or {}).get("sample") or None)
                == (sample or None)
            ]
        res[k] = G.one({name: lst}, name)
    return res


def run(
    key: str,
    *,
    sample: dict | None = None,
    over: dict | None = None,
    corp: Path | None = None,
    tag: str = "",
    force_approve: bool = False,
) -> Run:
    """(원천, 표본, 파라미터 덮어쓰기, corpus)마다 한 번만 실행."""
    over = over or {}
    ck = (
        key,
        json.dumps(sample, sort_keys=True),
        json.dumps(over, sort_keys=True, default=str),
        str(corp),
        tag,
        force_approve,
    )
    if ck in _CACHE:
        return _CACHE[ck]
    c, files = (corp, []) if corp is not None else corpus(key)
    p = MK.params(key, sample=sample, **over) if sample is not None else MK.params(key, **over)
    out = fresh_dir(f"out_{key}") / "out"
    proc = L.run_qa(
        key, c, out, params=p, src=L.src_base(), force_approve=force_approve
    )  # 음성 대조 때 env PMODEL_TE_SRC_BASE 로 망가뜨린 사본
    r = Run(key, proc, out, c, _arts(out, key, sample) if proc.returncode == 0 else {}, files)
    _CACHE[ck] = r
    return r


def ok(r: Run, what: str = "") -> Run:
    assert r.proc.returncode == 0, (
        f"{what or r.key} 종료코드 {r.proc.returncode}\n{r.proc.stdout[-2500:]}\n{r.proc.stderr[-1800:]}"
    )
    return r


def status(r: Run, name: str = "status.json") -> dict | None:
    p = r.out / "_runs" / "register" / r.key / name
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None


def error_names(st: dict | None) -> set[str]:
    if not st:
        return set()
    if st.get("error_type") == "precheck":
        return {f.get("error") for f in st.get("failures", [])}
    return {st.get("error_type")}


# ── 읽기 ──
def docs(r: Run) -> list[dict]:
    return A.read_documents(r.arts["text"])


def recs(r: Run) -> list[dict]:
    return A.read_records(r.arts["qa"])


def raw_rows(r: Run) -> list[dict]:
    return A.read_index(r.arts["raw"])


def measures(r: Run, kind: str) -> dict:
    return G.measures(r.arts[kind])


def by_id(rows: list[dict]) -> dict[str, dict]:
    d = {x["id"]: x for x in rows}
    assert len(d) == len(rows), "id 중복"
    return d


def resolved(art: Path) -> dict:
    import ingest_v3_lib as V

    return V.read_resolved(art)[1]


# ── 독립 검사(오라클) ──
def oracle_problems(r: Run, *, qa_id_fields: list | None = None) -> dict[str, list[str]]:
    """pmodel_testing 의 독립 오라클로 text·qa 산출물의 타입 계약 문제를 모은다(빈 목록 = 통과)."""
    from pmodel_testing import origin_rules as R
    from pmodel_testing import qa_oracle as Q

    out: dict[str, list[str]] = {}
    p = MK.params(r.key)["params"]
    if "text" in r.arts:
        rep = A.check_text_jsonl(r.arts["text"], TYPES, id_fields=p.get("id_fields") or None)
        out.update({f"text:{k}": v for k, v in rep.items() if v})
    if "qa" in r.arts:
        rep = Q.check_qa_jsonl(
            r.arts["qa"],
            TYPES,
            text_art=r.arts.get("text"),
            qa_id_fields=qa_id_fields if qa_id_fields is not None else p.get("qa_id_fields"),
            source=r.key,
        )
        out.update({f"qa:{k}": v for k, v in rep.items() if v})
    for k, art in r.arts.items():
        led = G.measures(art).get("ingest.ledger")
        probs = R.ledger_problems(led)
        if probs:
            out[f"ledger:{k}"] = probs
    return out


# ── 제품 검사 호출(제품 정식 함수 — 판정 기대값은 위 오라클) ──
def postcheck(kind: str, art: Path, run_: Run, arts: dict[str, Path] | None = None) -> list[str]:
    from pmodel_ingest import checks, qachecks
    from pmodel_ingest.params import RegisterParams

    arts = arts or run_.arts
    rp = RegisterParams.model_validate(resolved(art)["params"])
    ph = G.manifest(art).get("params_hash")
    if kind == "qa":
        return list(
            qachecks.postcheck_qa(
                art,
                params=rp,
                corpus=run_.corpus,
                raw_dir=arts["raw"],
                text_dir=arts.get("text"),
                expected_params_hash=ph,
            )
        )
    if kind == "text":
        return list(
            checks.postcheck_text(
                art, params=rp, corpus=run_.corpus, raw_dir=arts["raw"], expected_params_hash=ph
            )
        )
    return list(checks.postcheck_raw(art, params=rp, corpus=run_.corpus, expected_params_hash=ph))


def precheck(raw_params: dict, corpus_dir: Path, out: Path, *, lock: bool = False) -> list:
    """제품 precheck(in-process) — 실패 목록(`.error`·`.item`·`.message`).

    판 11 잠금(`full_run_not_approved`)은 기본으로 목록에서 뺀다: 이 도우미를 쓰는 판 9·10 시험은 다른 검사(열·파라미터)를 보며, 표본 없는 전체 실행 params 를
    넘기므로 잠금이 늘 따라붙는다. 잠금 자체는 test_v11_lock 이 소켓 차단 subprocess 로 본다(lock=True 로 남길 수 있음)."""
    from pmodel_ingest import checks

    _p, fail, _i = checks.precheck(
        raw_params,
        corpus_dir,
        out,
        create_output=False,
        source_review={
            "source": raw_params["source"],
            "pending_human_decision": False,
            "basis": None,
        },
    )
    return [f for f in fail if lock or f.error != "full_run_not_approved"]


def errors_of(fail: list) -> set[str]:
    return {f.error for f in fail}


def scratch(r: Run, base: Path) -> dict[str, Path]:
    """산출물 사본(변조용) — 원본 산출물을 건드리지 않는다."""
    out = {}
    for k, d in r.arts.items():
        out[k] = base / k
        shutil.copytree(d, out[k])
    return out


def rewrite_shards(art: Path, sub: str, fn) -> None:
    rows = A.read_records(art) if sub == "records" else A.read_documents(art)
    fn(rows)
    d = art / sub
    for f in d.iterdir():
        f.unlink()
    G.write_zst_lines(d / "shard_000000.jsonl.zst", rows)


def set_measure(art: Path, key: str, fn) -> None:
    m = G.manifest(art)
    p = art / (m.get("measures") or "measures.json")
    d = json.loads(p.read_text(encoding="utf-8"))
    d[key] = fn(copy.deepcopy(d[key]))
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")


# ═══════════════════ 행 나열·표본 기대값(독립) ═══════════════════
def ordered_rows(files: dict[str, list[dict]], prefix: str) -> list[tuple[str, int, dict]]:
    """[(corpus 기준 경로, 위치(1 부터), 행)] — 파일은 NFC 경로 오름차순, 파일 안은 원천 순서(§14.2 ①)."""
    out = []
    for name in sorted(files, key=lambda n: nfc(f"{prefix}/{n}")):
        for i, row in enumerate(files[name], 1):
            out.append((f"{prefix}/{name}", i, row))
    return out


def sample_rows(
    files: dict[str, list[dict]], prefix: str, sample: dict
) -> tuple[list[tuple[str, int, dict]], int, list[str]]:
    """표본(§12.4 고르기 + §14.4 앞 M 레코드)의 (읽는 행, 고른 파일의 전체 행 수, 고른 파일 경로).
    파일 고르기는 독립 오라클 origin_rules.sample_pick(NFC 경로 sha256 순)."""
    from pmodel_testing import origin_rules as R

    paths = [f"{prefix}/{n}" for n in files]
    chosen = (
        R.sample_pick(paths, sample)
        if ("files" in sample or "fraction" in sample)
        else sorted(paths, key=nfc)
    )
    m = sample.get("rows_per_file")
    read, total = [], 0
    for path in sorted(chosen, key=nfc):
        rows = files[path[len(prefix) + 1 :]]
        total += len(rows)
        for i, row in enumerate(rows[:m] if m is not None else rows, 1):
            read.append((path, i, row))
    return read, total, sorted(chosen, key=nfc)


def file_sha(corpus_dir: Path, rel: str) -> tuple[str, int]:
    b = (corpus_dir / rel).read_bytes()
    return hashlib.sha256(b).hexdigest(), len(b)
