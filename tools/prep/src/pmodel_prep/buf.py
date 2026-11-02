# SPDX-License-Identifier: Apache-2.0
"""닻이 달린 본문 — 위생 규칙이 글을 바꿔도 쪽 경계·표 구간·가상 값 자리가 출력 좌표로 따라오게 하는 틀(prep.md §17.5·§17.13.3).

`Buf.text` 를 바꾸는 모든 규칙은 `apply(edits)`(시작·끝·바꿀 글의 정렬된 겹치지 않는 목록) 하나를 거친다. 닻(`marks`)은 `[위치, 종류]` 이고
종류가 `>` 로 끝나면 구간의 끝(닫는 닻), 아니면 시작(여는 닻·쪽 시작)이다. 바뀐 구간 한가운데 있던 닻은 여는 닻이면 바뀐 글의 앞으로,
닫는 닻이면 바뀐 글의 뒤로 간다(구간이 줄어들 뿐 뒤집히지 않음).

울타리·수식 구간 같은 보호 구간은 `zones`(위치 구간 목록)로 주고, 정규식은 **전체 글**에 돌려 보호 구간과 겹치는 적중만 버린다
(`finditer(text, pos, endpos)` 로 자르면 `$`·`\\Z` 가 구간 끝에서 거짓으로 맞음).
"""

from __future__ import annotations

import bisect
import re
from collections.abc import Callable, Iterable, Sequence
from typing import Any

Edit = tuple[int, int, str]
Zone = tuple[int, int]


class Buf:
    __slots__ = ("_uid", "marks", "text")

    def __init__(self, text: str, marks: list[list[Any]] | None = None) -> None:
        self.text = text
        self.marks: list[list[Any]] = marks if marks is not None else []
        self._uid = max((m[3] for m in self.marks if len(m) > 3), default=0)

    # ── 닻 ──
    def add_span(self, kind: str, start: int, end: int, payload: Any = None) -> None:
        self._uid += 1
        self.marks.append([start, kind + "<", payload, self._uid])
        self.marks.append([end, kind + ">", payload, self._uid])

    def spans(self, kind: str) -> list[tuple[int, int, Any]]:
        """같은 종류의 구간(여는 닻 위치 순서) — (시작, 끝, payload). 끝이 시작보다 앞서면 시작으로 맞춤."""
        closes = {m[3]: m[0] for m in self.marks if m[1] == kind + ">"}
        out = [
            (m[0], max(m[0], closes[m[3]]), m[2])
            for m in self.marks
            if m[1] == kind + "<" and m[3] in closes
        ]
        out.sort(key=lambda x: (x[0], x[1]))
        return out

    def points(self, kind: str) -> list[int]:
        return [m[0] for m in self.marks if m[1] == kind]

    # ── 바꾸기 ──
    def apply(self, edits: Sequence[Edit]) -> int:
        """edits = [(시작, 끝, 바꿀 글)] 정렬·겹침 없음. 바뀐 횟수를 돌려줌."""
        if not edits:
            return 0
        text = self.text
        starts = [e[0] for e in edits]
        shifts = [0]  # shifts[i] = i 번째 edit 앞까지의 누적 길이 변화
        for s, e, r in edits:
            shifts.append(shifts[-1] + len(r) - (e - s))
        parts: list[str] = []
        cur = 0
        for s, e, r in edits:
            if s < cur:
                raise ValueError(f"edit 가 겹침/정렬 아님: {s} < {cur}")
            parts.append(text[cur:s])
            parts.append(r)
            cur = e
        parts.append(text[cur:])
        for m in self.marks:
            p = m[0]
            i = bisect.bisect_right(starts, p) - 1
            if i < 0:
                continue
            s, e, r = edits[i]
            if p >= e:
                m[0] = p + shifts[i + 1]
            elif p == s:
                m[0] = s + shifts[i]
            else:  # 바뀐 구간 안쪽
                new_s = s + shifts[i]
                m[0] = new_s + len(r) if m[1].endswith(">") else new_s
        self.text = "".join(parts)
        return len(edits)

    def sub(
        self,
        rx: re.Pattern[str],
        repl: str | Callable[[re.Match[str]], str | None],
        zones: Sequence[Zone] = (),
        *,
        counter: Callable[[re.Match[str], str], None] | None = None,
    ) -> int:
        """정규식 적중을 바꾼다(보호 구간과 겹치면 건너뜀). 바꾼 수를 돌려줌."""
        zs = merge_zones(zones)
        zst = [z[0] for z in zs]
        edits: list[Edit] = []
        for m in rx.finditer(self.text):
            a, b = m.span()
            if zs and overlaps(zs, zst, a, b):
                continue
            r = repl(m) if callable(repl) else m.expand(repl)
            if r is None or r == m.group():
                continue
            if counter is not None:
                counter(m, r)
            edits.append((a, b, r))
        return self.apply(edits)


def merge_zones(zones: Iterable[Zone]) -> list[Zone]:
    out: list[list[int]] = []
    for s, e in sorted(zones):
        if e <= s:
            continue
        if out and s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return [(a, b) for a, b in out]


def overlaps(zones: Sequence[Zone], starts: Sequence[int], a: int, b: int) -> bool:
    """[a, b) 가 어느 보호 구간과 겹치나(빈 적중은 구간 안쪽 `시작 ≤ a < 끝` 일 때만)."""
    i = bisect.bisect_right(starts, a) - 1
    if i >= 0 and zones[i][1] > a:
        return True
    j = i + 1
    return j < len(zones) and zones[j][0] < b


def in_zone(zones: Sequence[Zone], starts: Sequence[int], p: int) -> bool:
    i = bisect.bisect_right(starts, p) - 1
    return i >= 0 and zones[i][0] <= p < zones[i][1]
