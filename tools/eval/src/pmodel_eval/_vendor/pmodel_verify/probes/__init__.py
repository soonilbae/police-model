# vendored from: packages/pmodel-verify/src/pmodel_verify/probes/__init__.py
# sha256: 1b05291071ac9e41ff4d24e9ed8cd76dff7f8d1d6dc23875203788a6b7241289
# SPDX-License-Identifier: Apache-2.0
"""보상 함수 사전 검증 셋(trainset 계약 §6.4 〔GE146〕) — 검증기마다 `probes/<이름의 - 를 _ 로>.py` 의 `PROBES`.

항목 = {kind ∈ KINDS, output, expected, args, want{match, score_min?, score_max?}, note}. 검증기마다 갈래별 최소 `MIN_PER_KIND` 개.
`run(ref)` = {n, by_kind{<갈래>: {n, pass}}, failed[항목 번호…]} — 쓰는 곳: 단위 시험 · trainset `verifiers` 명령(묶음 probes 칸) · build postcheck.
셋이 `src` 아래 `.py` 라 도구 안 사본·판 지문에 저절로 든다(셋을 고치면 vf 판 올림이 강제됨).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from . import exact_1, format_1, issue_1, mcq_1, mrc_1, qa_roundtrip_1, qa_roundtrip_2, set_f1_1

KINDS = ("correct", "wrong", "boundary", "adversarial")
MIN_PER_KIND = 10

#: 검증기 이름 → 사전 검증 셋
BY_REF: Mapping[str, tuple[dict[str, Any], ...]] = {
    "qa-roundtrip-1": qa_roundtrip_1.PROBES,
    "qa-roundtrip-2": qa_roundtrip_2.PROBES,
    "exact-1": exact_1.PROBES,
    "set-f1-1": set_f1_1.PROBES,
    "issue-1": issue_1.PROBES,
    "mrc-1": mrc_1.PROBES,
    "mcq-1": mcq_1.PROBES,
    "format-1": format_1.PROBES,
}


def passes(item: Mapping[str, Any], match: bool, score: float) -> bool:
    want = item["want"]
    if bool(want["match"]) != bool(match):
        return False
    if "score_min" in want and score < float(want["score_min"]) - 1e-9:
        return False
    return not ("score_max" in want and score > float(want["score_max"]) + 1e-9)


def run(ref: str, registry: Mapping[str, Any]) -> dict[str, Any]:
    """`registry[ref].fn` 로 셋 전부를 돌림 — 예외도 실패로 셈(이유를 `failed` 에)."""
    fn = registry[ref].fn
    by_kind = {k: {"n": 0, "pass": 0} for k in KINDS}
    failed: list[dict[str, Any]] = []
    items = BY_REF.get(ref, ())
    for i, it in enumerate(items):
        kind = it.get("kind")
        if kind not in by_kind:
            failed.append({"index": i, "why": f"모르는 갈래 {kind!r}"})
            continue
        by_kind[kind]["n"] += 1
        try:
            r = fn(it["output"], it["expected"], it.get("args") or {})
            ok = passes(it, r.match, r.score)
            why = "" if ok else f"match={r.match} score={r.score:.3f} want={it['want']}"
        except Exception as e:  # noqa: BLE001 — 검증기 예외는 그 항목의 실패로 셈
            ok, why = False, f"{type(e).__name__}: {e}"
        if ok:
            by_kind[kind]["pass"] += 1
        else:
            failed.append({"index": i, "why": why, "note": it.get("note", "")})
    return {"n": len(items), "by_kind": by_kind, "failed": failed}


def shortfall(result: Mapping[str, Any]) -> list[str]:
    """갈래별 최소 개수·통과율 1 을 못 채운 이유 목록(비면 통과)."""
    out = []
    for k in KINDS:
        c = result["by_kind"].get(k, {"n": 0, "pass": 0})
        if c["n"] < MIN_PER_KIND:
            out.append(f"{k}: {c['n']} 개 < 최소 {MIN_PER_KIND}")
        if c["pass"] != c["n"]:
            out.append(f"{k}: 통과 {c['pass']}/{c['n']}")
    return out
