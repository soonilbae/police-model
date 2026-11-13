# SPDX-License-Identifier: Apache-2.0
"""MinHash·LSH·Jaccard·연결 성분 원시 함수 — prep `dedup.py` 의 **소스 같은 사본**(pbench.md §18.11 ① 마지막 행·PB-72, 도구 사이 import 금지).

아래 다섯(`oph_signature`·`band_keys`·`jaccard`·`candidate_prob`·`UnionFind`)은 정본과 소스 한 글자도 다르지 않아야 한다 — 계약 시험이 함수 소스를 대조한다.
조각 만들기(`shingle_set64` 는 prep 의 문서 단위 `SHINGLE_N = 20` 에 묶여 있음)는 쓰지 않고 `near.py` 가 글자 5-그램 상수로 따로 둔다(§18.11 「셈 단위·n 은 pbench 상수」).
"""

from __future__ import annotations

import hashlib
from collections import defaultdict
from typing import Any

_FULL = (1 << 32) - 1


def oph_signature(hs: set[int], slots: int) -> list[int] | None:
    """한 번 훑기 MinHash — `slots` 칸(= 설정 `near_dup.bands × near_dup.rows`, 코드 상수가 아님). 빈 칸은 다음 칸(원형) 값에 칸 거리를 더해 채움(회전 densification)."""
    if not hs or slots < 1:
        return None
    sig = [_FULL + 1] * slots
    for h in hs:
        b = h % slots
        v = h // slots
        if v < sig[b]:
            sig[b] = v
    if min(sig) > _FULL:
        return None
    for b in range(slots):
        if sig[b] > _FULL:
            k = 1
            while sig[(b + k) % slots] > _FULL:
                k += 1
            sig[b] = sig[(b + k) % slots] + k * 0x9E3779B1
    return sig


def band_keys(sig: list[int], bands: int, rows: int) -> list[int]:
    """밴드마다 `rows` 개 값을 묶은 64비트 키(밴드 번호를 섞어 서로 다른 밴드 키가 겹치지 않게)."""
    out = []
    for b in range(bands):
        h = hashlib.blake2b(digest_size=8)
        h.update(b.to_bytes(2, "big"))
        for v in sig[b * rows : (b + 1) * rows]:
            h.update(int(v).to_bytes(8, "big"))
        out.append(int.from_bytes(h.digest(), "big"))
    return out


def jaccard(a: frozenset[Any], b: frozenset[Any]) -> float:
    if not a and not b:
        return 1.0
    k = len(a & b)
    return k / (len(a) + len(b) - k)


def candidate_prob(j: float, bands: int, rows: int) -> float:
    """Jaccard j 인 쌍이 LSH 후보가 될 확률 1 − (1 − j^rows)^bands."""
    return 1 - (1 - j**rows) ** bands


class UnionFind:
    def __init__(self) -> None:
        self.p: dict[int, int] = {}

    def find(self, x: int) -> int:
        p = self.p
        p.setdefault(x, x)
        r = x
        while p[r] != r:
            r = p[r]
        while p[x] != r:
            p[x], x = r, p[x]
        return r

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[max(ra, rb)] = min(ra, rb)

    def groups(self) -> dict[int, list[int]]:
        g: dict[int, list[int]] = defaultdict(list)
        for x in list(self.p):
            g[self.find(x)].append(x)
        return g
