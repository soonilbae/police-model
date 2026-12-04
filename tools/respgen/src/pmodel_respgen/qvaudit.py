# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N803, N806 — 계약 문안의 기호(N·n·k·D)
"""감사 표본 뽑기 `qa-audit-1`(respgen.md §35.16) · 검증 방식 대조 네 칸(§35.17 ③) — 구현 회차 R-qg2.

- 표본은 **문항 id 단위 같은 확률 비복원**: 순서 열쇠 `sha256("audit:<seed>:<id>")` 앞 n(청크·원천 상한 없음 — 091750Z ①).
  층 A(자연 채택분 — 판정 재료) · B(`blind_split` 꼬리표 채택분 덧표집 — A 밖, 진단만) · C(자연 탈락분 — 검증 단계 사유 먼저, 진단만).
  층 D(심은 결함)는 감사자가 work/ 에서 사본으로 만듦 — 이 도구 산출이 아님.
- 판정 셈(`QA_AUDIT_EST_V3`): 초기하 단측 95% 상한(N, n, k) — k 는 감사 뒤에만 생기므로 산출에는 **칸(N·n·표본 id)과 셈 함수**만 둠.
- 방식 대조: 두 방식 처분의 네 칸 c 마다 N_c(모집단) · n_c(감사 수 — 표본 크기) · k_c(오류 수) · g_c(탈락 칸의 「결함 없음」 수) 자리.
  가중 산식 = Σ N_c × (k_c ÷ n_c) ÷ Σ N_c(채택 칸) · Σ N_c × (g_c ÷ n_c) ÷ Σ N_c(탈락 칸) — n_c = 0 이면 「미측정」으로 적고 합에서 뺀 값과 함께.
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

AUDIT_RULE = "qa-audit-1"
AUDIT_EST = "QA_AUDIT_EST_V3"
COMPARE_RULE = "qa-mc-1"
B_MAX = 50
C_MAX = 50
CELL_DISAGREE_MAX = 100
CELL_AGREE_N = 50
CELLS = ("both_accept", "blind_only", "vote_only", "both_drop")
ACCEPT_CELLS = {
    "blind2": ("both_accept", "blind_only"),
    "teacher_vote": ("both_accept", "vote_only"),
}
DROP_CELLS = {"blind2": ("vote_only", "both_drop"), "teacher_vote": ("blind_only", "both_drop")}


def order_key(seed: int, rid: str) -> str:
    return hashlib.sha256(f"audit:{seed}:{rid}".encode()).hexdigest()


def ordered(ids: Iterable[str], seed: int) -> list[str]:
    return sorted(set(ids), key=lambda i: (order_key(seed, i), i))


def ids_sha256(ids: Iterable[str]) -> str:
    return hashlib.sha256("\n".join(sorted(ids)).encode("utf-8")).hexdigest()


def draw(*, accepted: Sequence[str], split_tagged: Sequence[str], dropped: Sequence[tuple[str, str]], verify_reasons: Iterable[str],
         seed: int, n: int) -> dict[str, Any]:  # fmt: skip
    """층 A·B·C 표본(결정적). dropped = [(id, 사유)] — C 는 검증 단계 사유(verify_reasons)를 먼저, 각자 순서 열쇠 순."""
    a = ordered(accepted, seed)[: min(n, len(accepted))]
    in_a = set(a)
    b = [i for i in ordered(split_tagged, seed) if i not in in_a][:B_MAX]
    vr = set(verify_reasons)
    reason = dict(dropped)
    first = [i for i in ordered([i for i, r in dropped if r in vr], seed)]
    rest = [i for i in ordered([i for i, r in dropped if r not in vr], seed)]
    c = (first + rest)[:C_MAX]
    by_reason: dict[str, int] = {}
    for i in c:
        by_reason[reason[i]] = by_reason.get(reason[i], 0) + 1
    return {
        "rule": AUDIT_RULE,
        "estimator": AUDIT_EST,
        "seed": seed,
        "order": "sha256(audit:<seed>:<id>) 오름차순 — 문항 id 단위 같은 확률 비복원",
        "population": {"N": len(accepted), "ids_sha256": ids_sha256(accepted), "content_id": None},
        "layers": {
            "A": {"n": len(a), "ids": a, "judging": True},
            "B": {
                "n": len(b),
                "ids": b,
                "judging": False,
                "from": "blind_split 꼬리표 채택분 — A 밖",
            },
            "C": {
                "n": len(c),
                "ids": c,
                "judging": False,
                "by_reason": dict(sorted(by_reason.items())),
            },
        },
        "k": None,
        "k_meaning": "오류 건수 — 두 감사자 판정 뒤에만 생김(산출에는 null). 상한 = hypergeom_upper(N, n, k)",
    }


def _log_comb(a: int, b: int) -> float:
    if b < 0 or b > a:
        return -math.inf
    return math.lgamma(a + 1) - math.lgamma(b + 1) - math.lgamma(a - b + 1)


def hypergeom_cdf(k: int, N: int, D: int, n: int) -> float:
    """P(X ≤ k) — 모집단 N 에 결함 D, 비복원 n 개 추출."""
    denom = _log_comb(N, n)
    tot = 0.0
    for x in range(0, min(k, n, D) + 1):
        lp = _log_comb(D, x) + _log_comb(N - D, n - x) - denom
        if lp > -math.inf:
            tot += math.exp(lp)
    return min(1.0, tot)


def hypergeom_upper(N: int, n: int, k: int, alpha: float = 0.05) -> dict[str, Any]:
    """초기하 단측 (1 − alpha) 상한 — P(X ≤ k | D) > alpha 인 가장 큰 결함 수 D(정확 셈). n = N(전수)이면 D = k."""
    if not (0 <= k <= n <= N) or N <= 0:
        raise ValueError(f"0 ≤ k ≤ n ≤ N 이어야 함: N={N} n={n} k={k}")
    if n == N:
        return {"D_upper": k, "share": k / N, "N": N, "n": n, "k": k, "alpha": alpha}
    lo, hi = k, N - (n - k)
    while lo < hi:  # cdf 는 D 에 대해 줄어듦 — 조건을 만족하는 가장 큰 D
        mid = (lo + hi + 1) // 2
        if hypergeom_cdf(k, N, mid, n) > alpha:
            lo = mid
        else:
            hi = mid - 1
    return {"D_upper": lo, "share": lo / N, "N": N, "n": n, "k": k, "alpha": alpha}


# ───────────────────────────── 검증 방식 대조 ─────────────────────────────


def compare_cells(
    blind_ok: Mapping[str, bool], vote_ok: Mapping[str, bool], seed: int
) -> dict[str, Any]:
    """두 방식 처분(같은 후보 id 집합 — 결측 뺀 것) → 네 칸 {N, sample{n, ids}, k, g}."""
    ids = sorted(set(blind_ok) & set(vote_ok))
    cell_ids: dict[str, list[str]] = {c: [] for c in CELLS}
    for i in ids:
        b, v = bool(blind_ok[i]), bool(vote_ok[i])
        cell_ids[
            "both_accept" if b and v else "blind_only" if b else "vote_only" if v else "both_drop"
        ].append(i)
    cells: dict[str, Any] = {}
    for c in CELLS:
        cap = CELL_DISAGREE_MAX if c in ("blind_only", "vote_only") else CELL_AGREE_N
        s = ordered(cell_ids[c], seed)[:cap]
        cells[c] = {
            "N": len(cell_ids[c]),
            "ids_sha256": ids_sha256(cell_ids[c]),
            "n": len(s),
            "sample": s,
            "k": None,
            "g": None,
        }
    return {
        "rule": COMPARE_RULE,
        "methods": ["blind2", "teacher_vote"],
        "cells": cells,
        "excluded_missing": sorted(set(blind_ok) ^ set(vote_ok)),
        "k_meaning": "칸 c 의 감사 오류 수(채택 칸) — 감사 뒤 채움",
        "g_meaning": "탈락 칸 c 의 감사 「결함 없음」 수 — 감사 뒤 채움",
        "formula": "잔존 오류율(방식) = Σ_{채택 칸} N_c × k_c/n_c ÷ Σ_{채택 칸} N_c · 잘못 버린 비율(방식) = Σ_{탈락 칸} N_c × g_c/n_c ÷ Σ_{탈락 칸} N_c",
    }


def _weighted(
    cells: Mapping[str, Mapping[str, Any]], names: Sequence[str], num: str
) -> dict[str, Any]:
    tot = sum(int(cells[c]["N"]) for c in names)
    measured = [
        c for c in names if int(cells[c].get("n") or 0) > 0 and cells[c].get(num) is not None
    ]
    unmeasured = [c for c in names if c not in measured]
    part = sum(int(cells[c]["N"]) for c in measured)
    acc = sum(int(cells[c]["N"]) * (float(cells[c][num]) / float(cells[c]["n"])) for c in measured)
    return {
        "value": (acc / tot) if tot and not unmeasured else None,
        "value_measured_only": (acc / part) if part else None,
        "unmeasured": unmeasured,
        "N": tot,
    }


def method_rates(cells: Mapping[str, Mapping[str, Any]], method: str) -> dict[str, Any]:
    """방식별 잔존 오류율·잘못 버린 비율(§35.17 ③ 가중 산식) — 칸을 다른 비율로 뽑았으므로 원래 칸 크기 N_c 로 가중."""
    return {
        "residual_error": _weighted(cells, ACCEPT_CELLS[method], "k"),
        "false_reject": _weighted(cells, DROP_CELLS[method], "g"),
    }
