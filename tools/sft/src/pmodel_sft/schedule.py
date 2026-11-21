# SPDX-License-Identifier: Apache-2.0
"""학습률 일정(docs/tools/sft.md §6.1 — 구현 회차 S1): 예열(전체 걸음 비 · 최소 걸음 계약 상수) 선형 상승 → 정점 lr → linear | cosine 감쇠로
끝 걸음에 floor_share × lr. 사후 검사 sft.schedule_recompute 가 같은 함수로 trace 의 걸음별 lr 을 다시 셈. torch 없음."""

from __future__ import annotations

import math
from typing import Any

#: 예열 최소 걸음(계약 상수 — sft.md §6.1). warmup_share = 0 이면 예열 없음
WARMUP_MIN_STEPS_V1 = 10


def warmup_steps(total: int, share: float) -> int:
    """예열 걸음 W = 0(share = 0) 또는 min(T, max(최소 걸음, ⌈share × T⌉))."""
    if share <= 0 or total <= 0:
        return 0
    return min(total, max(WARMUP_MIN_STEPS_V1, math.ceil(share * total)))


def lr_at(s: int, total: int, lr: float, sched: dict[str, Any]) -> float:
    """걸음 s(1…T)의 학습률."""
    w = warmup_steps(total, float(sched["warmup_share"]))
    if s <= w:
        return lr * s / w
    floor = float(sched["floor_share"]) * lr
    span = total - w
    prog = (s - w) / span if span > 0 else 1.0
    if sched["decay"] == "linear":
        return lr - (lr - floor) * prog
    return floor + (lr - floor) * 0.5 * (1.0 + math.cos(math.pi * prog))


def lrs(total: int, lr: float, sched: dict[str, Any]) -> list[float]:
    return [lr_at(s, total, lr, sched) for s in range(1, total + 1)]
