# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001 — 제품 모듈은 늦게 import, 한글 문장
"""ingest 계약 판 11(ingest.md §16) 독립 시험 공통(test-engineer).

판 9 의 v9_lib·판 10 의 v10_lib 위에, 판 11 에서만 필요한 것을 더한다.
- 잠금 시험 도우미: 표본 실행 → 승인 값 → 전체 실행을 **명시적으로** 돌린다(run_qa 의 자동 승인 `approve=False` 로 끔).
- 기대값은 §16 문안에서 이 파일·시험 파일이 따로 계산한다(제품 함수는 판정에 쓰지 않는다).
"""

from __future__ import annotations

import itertools
import json
from pathlib import Path
from typing import Any

import ingest_golden_lib as G
import ingest_qa_te_lib as L
import v9_lib as V

MK = V.MK
# 판 9 어댑터 여섯 → 합성 원천 하나씩(어댑터 이름은 sources.toml 의 같은 키 행과 같음 — test_v9_declare 가 대조)
LOCKED_SOURCES = {
    "replay": "hf_fineweb2_kor",
    "oasst2": "hf_oasst2",
    "hf_sft_pairs": "hf_dolly15k",
    "hf_sft_chat": "hf_smoltalk2_qwen3",
    "square": "hf_square",
    "nemotron_safety": "hf_nemotron_safety_ko",
}
SAMPLE_OF = {
    "hf_oasst2": {"files": 1}
}  # 그 밖은 행 단위 표본을 줘도 됨 — 단 oasst2 는 rows_per_file 이 없다(§14.4)
DECISION = "D2-0254"
_N = itertools.count(1)


def sample_for(key: str, rows: int | None = 2) -> dict:
    s: dict[str, Any] = {"files": 1}
    if rows is not None and MK.SOURCES[key]["adapter"] != "oasst2":
        s["rows_per_file"] = rows
    return s


def mkparams(
    key: str, *, sample: dict | None = None, approval: str | None = None, **over: Any
) -> dict:
    kw = dict(over)
    if sample is not None:
        kw["sample"] = sample
    if approval is not None:
        kw["full_run_approval"] = approval
    return MK.params(key, **kw)


def go(
    key: str,
    corp: Path,
    out: Path,
    params: dict,
    *,
    extra: tuple[str, ...] = (),
    src: Path | None = None,
):
    """`register --params`(정식 진입, 소켓 차단) 한 번 — run_qa 의 자동 승인을 끄고 그대로 돌린다."""
    return L._exec(
        key,
        corp,
        out,
        params=params,
        extra=extra,
        src=src or L.src_base(),
        timeout=300,
        name=f"p{next(_N)}.json",
    )


def sample_run(
    key: str,
    corp: Path,
    out: Path,
    *,
    sample: dict | None = None,
    src: Path | None = None,
    **over: Any,
):
    p = mkparams(key, sample=sample or sample_for(key), **over)
    r = go(key, corp, out, p, src=src)
    assert r.returncode == 0, (
        f"표본 실행 {key} 실패 {r.returncode}\n{r.stdout[-1800:]}\n{r.stderr[-1200:]}"
    )
    rid = L.sample_raw_id(out, key)
    assert rid, f"{key}: 표본 raw 산출물이 없음"
    return rid


def approval_of(rid: str, decision: str = DECISION) -> str:
    return f"{decision}@{rid}"


def status_of(out: Path, key: str, name: str = "status.json") -> dict | None:
    p = out / "_runs" / "register" / key / name
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None


def latest_status(out: Path, key: str) -> dict | None:
    """status.json(전체) 과 status.sample.json(표본) 중 나중에 쓴 것 — 실패한 표본 실행의 기록은 sample 쪽에 있다."""
    d = out / "_runs" / "register" / key
    cands = [p for p in (d / "status.json", d / "status.sample.json") if p.is_file()]
    if not cands:
        return None
    return json.loads(max(cands, key=lambda p: p.stat().st_mtime_ns).read_text(encoding="utf-8"))


def failures(out: Path, key: str) -> list[dict]:
    st = latest_status(out, key) or {}
    return list(st.get("failures") or [])


def failure_errors(out: Path, key: str) -> set[str]:
    return {f.get("error") for f in failures(out, key)}


def artifact_dirs(out: Path, key: str, kind: str = "raw") -> list[Path]:
    return G.find_artifacts(out).get(key.replace("_", "-") + "-" + kind, [])


def full_raw_id(out: Path, key: str) -> str | None:
    """표본이 아닌(전체 실행) raw 산출물의 id 12자."""
    import ingest_v3_lib as V3

    for d in artifact_dirs(out, key):
        if not (V3.read_resolved(d)[1].get("params") or {}).get("sample"):
            return d.name
    return None


def fresh(name: str) -> Path:
    return V.fresh_dir(name) / "out"


def full(key: str, corp: Path, out: Path, **over: Any):
    """전체 실행(표본 아님) — run_qa 가 부분 표본(파일 하나·행 1)을 먼저 돌려 승인 값을 채운다. 표본에 안 걸리는 결함(예: 둘째 행부터의 id 충돌)을 보는 시험용."""
    return L.run_qa(key, corp, out, params=mkparams(key, **over), src=L.src_base())
