# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N803, N806 — 계약 문안의 기호(N·n·k·D)
"""감사 표본 뽑기 `qa-audit-1`(respgen.md §35.16) · 검증 방식 대조 네 칸(§35.17 ③) — 구현 회차 R-qg2.

- 표본은 **문항 id 단위 같은 확률 비복원**(청크·원천 상한 없음 — 091750Z ①), 추출 순서 A → B → C(21판 — 층마다 해시 접두가 다름):
  층 A(자연 채택분 — 판정 재료 · `audit:`) · B(A 밖 `blind_split` 꼬리표 채택분 덧표집 — 진단만 · `audit-b:`) · C(자연 탈락분 사유별 비례 — 진단만 · `audit-c:`).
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


def order_key(seed: int, rid: str, prefix: str = "audit") -> str:
    """층별 해시 접두(21판 §35.14 「감사 층 재구성 검사」): A = audit · B = audit-b · C = audit-c."""
    return hashlib.sha256(f"{prefix}:{seed}:{rid}".encode()).hexdigest()


def ordered(ids: Iterable[str], seed: int, prefix: str = "audit") -> list[str]:
    return sorted(set(ids), key=lambda i: (order_key(seed, i, prefix), i))


def ids_sha256(ids: Iterable[str]) -> str:
    return hashlib.sha256("\n".join(sorted(ids)).encode("utf-8")).hexdigest()


def c_quota(by_reason: Mapping[str, int], n_c: int) -> dict[str, int]:
    """층 C 의 사유별 몫(21판 §35.14 · 〔리뷰 132619Z ①〕) — n_C 를 사유별 탈락 수에 비례 배분(내림) 한 뒤 끝수는 **큰 사유(탈락 수가 많은 사유)부터,
    동률이면 사유 이름 순**으로 하나씩(그 사유에 남은 탈락이 있을 때만 — 예외 규칙 없음). 탈락이 n_C 보다 적으면 전수."""
    tot = sum(by_reason.values())
    n_c = min(n_c, tot)
    if tot == 0:
        return {}
    q = {r: (n_c * k) // tot for r, k in sorted(by_reason.items())}
    left = n_c - sum(q.values())
    order = sorted(q, key=lambda r: (-by_reason[r], r))
    while left > 0:
        for r in order:
            if left == 0:
                break
            if q[r] < by_reason[r]:
                q[r] += 1
                left -= 1
    return q


def c_layer(ids: list[str], pop: Mapping[str, int], quota: Mapping[str, int]) -> dict[str, Any]:
    """층 C 칸(〔리뷰 132817Z〕) — 실제 표본 수 = min(n_C, 전체 탈락 수) · 탈락 0 이면 빈 목록 + status not_computable ·
    사유별 {population, n, wrong_drop: null, out_of_scope}(n = 0 사유는 out_of_scope: true · wrong_drop 은 사람 감사가 채움) · 오탈락률 칸은 표본 있는 사유의 가중 합과 그 범위(모집단 몫)만."""
    tot = sum(pop.values())
    by = {
        r: {
            "population": int(pop[r]),
            "n": int(quota.get(r, 0)),
            "wrong_drop": None,
            "out_of_scope": not quota.get(r),
        }
        for r in sorted(pop)
    }  # wrong_drop = 사람 감사가 채우는 자리(사유 r 표본 가운데 잘못 버린 수 — 명령은 null) 〔리뷰 132944Z〕
    scope = [r for r in sorted(pop) if quota.get(r)]
    in_pop = sum(int(pop[r]) for r in scope)
    return {
        "n": len(ids), "ids": ids, "judging": False, "status": "computed" if tot else "not_computable", "by_reason": by,
        "false_drop": None,  # 명령 보고에서는 늘 null(미판정) — 「오탈락 0」 과 구별 · 값은 감사 결과 머리의 사유별 wrong_drop 으로 c_false_drop 이 셈 〔리뷰 133053Z〕
        "false_drop_scope": {"reasons": scope, "population_in_scope": in_pop, "scope_share": round(in_pop / tot, 6) if tot else None,
                             "formula": "오탈락률 = Σ_{표본 있는 사유 s} (wrong_drop_s ÷ n_s × population_s) ÷ Σ_{표본 있는 사유} population_s — 범위 = scope_share(out_of_scope 사유는 셈 밖)",
                             "source": "감사 결과 머리의 사유별 wrong_drop(by_reason.<s>.wrong_drop — 명령은 null)"},
    }  # fmt: skip


def c_false_drop(by_reason: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """층 C 오탈락률 = Σ(wrong_drop_s ÷ n_s × population_s) ÷ Σ population_s — 표본 있는 사유(n > 0 · wrong_drop 이 채워진 것)만 · 범위(전체 탈락 대비 몫)와 함께."""
    tot = sum(int(v["population"]) for v in by_reason.values())
    used = {
        r: v
        for r, v in by_reason.items()
        if int(v.get("n") or 0) > 0 and v.get("wrong_drop") is not None
    }
    part = sum(int(v["population"]) for v in used.values())
    val = sum(
        int(v["population"]) * (float(v["wrong_drop"]) / float(v["n"])) for v in used.values()
    )
    return {
        "value": (val / part) if part else None,
        "scope_share": (part / tot) if tot else None,
        "reasons": sorted(used),
    }


def draw(*, accepted: Sequence[str], split_tagged: Sequence[str], dropped: Sequence[tuple[str, str]], seed: int, n: int) -> dict[str, Any]:  # fmt: skip
    """층 A → B → C 표본(결정적 — 21판 §35.14 「감사 층 재구성 검사」 · §35.16 ④). 재구성 입력 = 채택 id · 처분 장부(꼬리표·탈락 사유) · seed · 층별 n.
    A = 채택 id 전체에서 sha256("audit:<seed>:<id>") 순 앞 n_A(= min(n, N)) · B = A 를 뺀 blind_split 채택 id 에서 sha256("audit-b:…") 순 앞 n_B(≤ B_MAX) ·
    C = 탈락 id 를 사유별로 나눠 사유마다 sha256("audit-c:…") 순 앞 몫(n_C ≤ C_MAX 를 사유별 탈락 수에 비례 — c_quota). 승인 오류율의 분모는 A 만."""
    a = ordered(accepted, seed)[: min(n, len(accepted))]
    in_a = set(a)
    b = ordered([i for i in split_tagged if i not in in_a], seed, "audit-b")[:B_MAX]
    groups: dict[str, list[str]] = {}
    for i, r in dropped:
        groups.setdefault(str(r), []).append(str(i))
    quota = c_quota({r: len(set(v)) for r, v in groups.items()}, C_MAX)
    c: list[str] = []
    for r in sorted(quota):
        c += ordered(groups[r], seed, "audit-c")[: quota[r]]
    return {
        "rule": AUDIT_RULE,
        "estimator": AUDIT_EST,
        "seed": seed,
        "order": "A → B → C · A = sha256(audit:<seed>:<id>) 순 앞 n_A(채택 전체) · B = A 를 뺀 blind_split 채택에서 sha256(audit-b:…) 순 앞 n_B · "
        "C = 사유별 탈락에서 sha256(audit-c:…) 순 앞 몫(n_C 비례 배분 · 끝수 큰 사유부터, 동률 이름 순) — 승인 오류율 분모는 A 만",
        "population": {"N": len(accepted), "ids_sha256": ids_sha256(accepted), "content_id": None},
        "layers": {
            "A": {"n": len(a), "ids": a, "judging": True},
            "B": {
                "n": len(b),
                "ids": b,
                "judging": False,
                "from": "blind_split 꼬리표 채택분 — A 밖",
            },
            "C": c_layer(c, {r: len(set(v)) for r, v in groups.items()}, quota),
        },
        "k": None,
        "k_meaning": "오류 건수 — 두 감사자 판정 뒤에만 생김(산출에는 null). 상한 = hypergeom_upper(N, n, k) — 층 A 만",
    }


def by_route(
    ids: Iterable[str],
    route: Mapping[str, str],
    routes: Sequence[str] = ("teacher_correct", "rewritten_with_answer"),
) -> dict[str, Any]:
    """층 A 표본을 실제 경로로 나눔(qanswer — §35.14 `layers.A.by_route{경로: {ids_sha256, n}}`) — 경로마다 따로 승인 판정에 씀."""
    xs = list(ids)
    out: dict[str, Any] = {}
    for r in routes:
        part = [i for i in xs if route.get(i) == r]
        out[r] = {"ids_sha256": ids_sha256(part), "n": len(part)}
    return out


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
