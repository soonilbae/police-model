# SPDX-License-Identifier: Apache-2.0
"""채택 4지 보기 균형 경보 `qv-bal-2`(respgen.md §35.15 `respgen.qverify.balance` · §35.19 `qv.balance`) — R-qg2 보강.

- 경보(보고)이지 투입 기준이 아님: 경보가 나도 산출은 냄(머리 `balance`·measure 칸 `alarm` 에 적음). 묶음 투입 기준은 사람 값 Q2-274.
- 셈은 **정확 이항**(정수 산술 — 부동소수 경계 흔들림 없음): X ~ 이항(n, 1/4), α = 0.01 ÷ 4(글자 넷 본페로니).
  위치 — 글자마다 개수가 [lo, hi] 안: lo = P(X < lo) ≤ α/2 인 가장 큰 값 · hi = P(X > hi) ≤ α/2 인 가장 작은 값.
  최장 — m = 유일 최장 보기가 있는 채택 문항 수 · c = 그중 정답이 최장인 수 · m > 0 이면 P(X ≥ c | 이항(m, 1/4)) ≤ α 일 때 경보.
  n = 0(위치) · m = 0(최장) 은 「판정 대상 없음」.
- 사후 검사 `qv.balance` 는 이 함수로 다시 센 값이 머리·measure 와 **어긋날 때만** 실패한다.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from fractions import Fraction
from math import comb
from typing import Any

RULE = "qv-bal-2"
LETTERS = ("A", "B", "C", "D")
P_NUM, P_DEN = 1, 4  # 우연 위치 확률 1/4
ALPHA = Fraction(1, 100) / 4  # 0.01 ÷ 4(본페로니)
NO_SUBJECT = "no_subject"  # 판정 대상 없음


def _weights(n: int) -> list[int]:
    """P(X = i) × 4ⁿ = C(n, i) · 3^(n−i) — 정수(합 = 4ⁿ)."""
    return [comb(n, i) * (P_DEN - P_NUM) ** (n - i) * P_NUM**i for i in range(n + 1)]


def bounds(n: int, alpha: Fraction = ALPHA) -> tuple[int, int]:
    """글자별 허용 폭 [lo, hi](정확 이항 · 양쪽 α/2). n = 0 이면 (0, 0)."""
    if n < 0:
        raise ValueError(f"n ≥ 0 이어야 함: {n}")
    w = _weights(n)
    tot = P_DEN**n
    half = alpha / 2
    lo, below = 0, 0  # below = P(X < lo) × 4ⁿ
    for k in range(n + 1):
        if Fraction(below + w[k], tot) <= half:  # P(X < k + 1) ≤ α/2 → lo = k + 1 도 됨
            below += w[k]
            lo = k + 1
        else:
            break
    hi, above = n, 0  # above = P(X > hi) × 4ⁿ
    for k in range(n, -1, -1):
        if Fraction(above + w[k], tot) <= half:  # P(X > k − 1) ≤ α/2 → hi = k − 1 도 됨
            above += w[k]
            hi = k - 1
        else:
            break
    return lo, hi


def upper_tail(m: int, c: int) -> Fraction:
    """P(X ≥ c), X ~ 이항(m, 1/4) — 정확 분수."""
    if c <= 0:
        return Fraction(1)
    if c > m:
        return Fraction(0)
    w = _weights(m)
    return Fraction(sum(w[c:]), P_DEN**m)


def unique_longest(lens: Sequence[int], answer_index: int) -> tuple[bool, bool]:
    """(유일 최장 보기가 있는가, 그 보기가 정답인가)."""
    mx = max(lens)
    uniq = lens.count(mx) == 1
    return uniq, uniq and lens[answer_index] == mx


def tally(items: Iterable[tuple[str, Sequence[int]]]) -> dict[str, Any]:
    """채택 4지 (정답 글자, 보기 길이 넷) → by_letter · unique_longest · unique_longest_is_answer."""
    by = dict.fromkeys(LETTERS, 0)
    m = c = 0
    for lt, lens in items:
        by[lt] += 1
        u, a = unique_longest(lens, LETTERS.index(lt))
        m += int(u)
        c += int(a)
    return {"by_letter": by, "unique_longest": m, "unique_longest_is_answer": c}


def alarm(by_letter: Mapping[str, int], m: int, c: int) -> dict[str, Any]:
    """경보 판정(기록만) — position · longest 각각 {state ∈ alarm | ok | no_subject, …}."""
    n = sum(int(by_letter[lt]) for lt in LETTERS)
    if n == 0:
        pos: dict[str, Any] = {"state": NO_SUBJECT, "n": 0, "bounds": None, "out": []}
    else:
        lo, hi = bounds(n)
        out = [lt for lt in LETTERS if not lo <= int(by_letter[lt]) <= hi]
        pos = {"state": "alarm" if out else "ok", "n": n, "bounds": [lo, hi], "out": out}
    if m == 0:
        lg: dict[str, Any] = {"state": NO_SUBJECT, "m": 0, "c": c, "p_tail": None}
    else:
        pt = upper_tail(m, c)
        lg = {
            "state": "alarm" if pt <= ALPHA else "ok",
            "m": m,
            "c": c,
            "p_tail": round(float(pt), 12),
        }
    return {"rule": RULE, "alpha": "0.01/4", "position": pos, "longest": lg}
