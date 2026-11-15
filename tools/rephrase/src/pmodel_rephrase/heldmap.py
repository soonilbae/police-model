# SPDX-License-Identifier: Apache-2.0
"""보존 대조 — sftgen `heldmap.py`(D2-0494)의 복사(이 머리 글과 끝의 도우미만 다름 — 판정 규칙은 글자 그대로)에 조각 줄 → 판정 꼴 도우미(`RowChunk`·`chunk_of`)만 덧붙임(다르게쓰기 조항 단위 보존 — 사람 결정 D2-0498 ②).

sftgen 원문 머리 글: 보존 대조(§11 B1 — 사람 결정 D2-0494): 문서째 보존은 문서째, 조항 단위 보존은 **그 조항에 걸치는 조각만** 뺀다.

조각 ↔ 조항 대응은 조각의 결정적 메타데이터만 쓴다 — 조각 글의 `## ` 머리 줄(원천 렌더 구조 `## 제N조(…)` — 보존 목록 생산자
pbench `articles.parse` 와 같은 줄 규칙: `## ` 로 시작하는 줄이 조를 열거나 닫음)과 조각 `metadata.chunk.{doc_id, start, end}`(코드포인트).

- 조각이 걸치는 조 = 조각 안 `## 제N조…` 머리 줄의 조 열쇠 전부 + (조각 첫 `## ` 줄 앞에 글이 있고 조각이 문서 처음(start = 0)이 아니면)
  앞에서 이어지는 조. 이어지는 조는 입력에서 바로 앞에 붙은 조각(같은 문서, 앞 조각 end = 이 조각 start)을 거슬러 그 마지막 `## ` 줄로 정한다.
  바로 앞 조각이 입력에 없거나 위치 메타가 없으면 **대응 불확실** — 그 문서에 보존 조항이 있으면 보수적으로 뺀다(`unsure`).
- 열쇠 = 머리 줄의 「제N조」·「제N조의M」(공백 지움 — 보존 목록 `item_key` 문법). 꼴이 조금 다른 머리(제목 괄호 밖 글 따위)도 열쇠만 읽어
  조로 친다(보수 쪽 — 생산자가 조로 치지 않은 줄을 조로 쳐도 더 빼기만 함).
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

#: `## 제N조` / `## 제N조의M` 머리 줄의 조 열쇠(느슨한 앞머리 — pbench HEADING 의 상위 집합)
ARTICLE_LINE = re.compile(r"^## 제\s*(\d+)\s*조(?:\s*의\s*(\d+))?")

#: 판정 값 — None = 남김 · doc = 문서째 보존 · item = 보존 조항에 걸침 · unsure = 보존 조항이 있는 문서인데 조 대응 불확실
HELD_KINDS = ("doc", "item", "unsure")


def article_key(line: str) -> str | None:
    m = ARTICLE_LINE.match(line)
    if not m:
        return None
    return f"제{m.group(1)}조" + (f"의{m.group(2)}" if m.group(2) else "")


@dataclass(frozen=True)
class Scan:
    keys: frozenset[str]  # 조각 안 머리 줄의 조 열쇠
    lead_text: bool  # 첫 `## ` 줄 앞(머리 줄이 없으면 전부)에 빈칸 아닌 글이 있음
    has_head: bool  # `## ` 줄이 하나라도 있음
    tail: str | None  # 마지막 `## ` 줄이 연 조(조가 아닌 `## ` 줄이면 None)


def scan(text: str) -> Scan:
    keys: set[str] = set()
    lead = False
    has_head = False
    tail: str | None = None
    for ln in text.split("\n"):
        if ln.startswith("## "):
            has_head = True
            tail = article_key(ln)
            if tail is not None:
                keys.add(tail)
        elif not has_head and ln.strip():
            lead = True
    return Scan(frozenset(keys), lead, has_head, tail)


def _pos(row: Mapping[str, Any]) -> tuple[int, int] | None:
    c = (row.get("metadata") or {}).get("chunk") or {}
    s, e = c.get("start"), c.get("end")
    if isinstance(s, int) and isinstance(e, int) and not isinstance(s, bool):
        return s, e
    return None


@dataclass
class HeldView:
    """보존 목록을 조각 판정 꼴로 — 문서째 문서 id·문서별 보존 조항 열쇠·입력 조각의 (문서, 끝) 색인."""

    whole: frozenset[str]
    items: Mapping[str, frozenset[str]]
    by_end: dict[tuple[str, int], Any]  # (문서 id, end) → 조각(sgtypes.Chunk)

    def spans(self, ch: Any) -> tuple[frozenset[str], bool]:
        """조각이 걸치는 조 열쇠와 확실한가. 앞에서 이어지는 조를 못 정하면 (머리 줄 열쇠, False)."""
        sc = scan(ch.text)
        pos = _pos(ch.row)
        if pos is None:
            return sc.keys, False
        if not sc.lead_text or pos[0] == 0:
            return sc.keys, True
        cur, start = ch, pos[0]
        for _ in range(len(self.by_end) + 1):
            prev = self.by_end.get((cur.doc_id, start))
            if prev is None:
                return sc.keys, False
            ps = scan(prev.text)
            ppos = _pos(prev.row)
            if ps.has_head:
                return (sc.keys | {ps.tail}) if ps.tail else sc.keys, True
            if ppos is None:
                return sc.keys, False
            if ppos[0] == 0:  # 문서 머리(제목·장 줄) — 조 밖
                return sc.keys, True
            cur, start = prev, ppos[0]
        return sc.keys, False

    def verdict(self, ch: Any) -> tuple[str | None, frozenset[str]]:
        """(판정, 걸친 보존 조항 열쇠) — 판정은 None·doc·item·unsure."""
        if ch.doc_id in self.whole:
            return "doc", frozenset()
        held = self.items.get(ch.doc_id)
        if not held:
            return None, frozenset()
        keys, sure = self.spans(ch)
        hit = keys & held
        if hit:
            return "item", frozenset(hit)
        if not sure:
            return "unsure", frozenset()
        return None, frozenset()


def held_view(held: Any, chunks: Sequence[Any]) -> HeldView:
    """엔진이 넘긴 보존 자리(gc-10 `HeldUnits` — `whole_docs`·`items`) 또는 옛 문서 id 집합(전부 문서째)을 판정 꼴로."""
    if isinstance(held, HeldView):
        return held
    if hasattr(held, "whole_docs") and hasattr(held, "items"):
        whole = frozenset(held.whole_docs)
        items = dict(held.items)
    else:
        whole = frozenset(held or ())
        items = {}
    by_end: dict[tuple[str, int], Any] = {}
    for ch in chunks:
        pos = _pos(ch.row)
        if pos is not None:
            by_end[(ch.doc_id, pos[1])] = ch
    return HeldView(whole, items, by_end)


def view_from_units(units: Sequence[Mapping[str, Any]], chunks: Sequence[Any]) -> HeldView:
    """보존 목록 단위 줄에서 바로(postcheck — 엔진 `HeldUnits` 와 같은 규칙: item_key 가 null 이면 문서째)."""
    whole = frozenset(str(u["doc_id"]) for u in units if u.get("item_key") is None)
    items: dict[str, set[str]] = {}
    for u in units:
        if u.get("item_key") is not None:
            items.setdefault(str(u["doc_id"]), set()).add(str(u["item_key"]))
    hv = held_view(set(), chunks)
    return HeldView(whole, {k: frozenset(v) for k, v in items.items()}, hv.by_end)


@dataclass(frozen=True)
class RowChunk:
    """조각 레코드 한 줄을 판정 꼴(`text`·`doc_id`·`row`)로 — sftgen `sgtypes.Chunk` 의 판정에 쓰는 칸만(다르게쓰기 덧붙임)."""

    id: str
    text: str
    doc_id: str
    row: Mapping[str, Any]


def chunk_of(row: Mapping[str, Any]) -> RowChunk:
    return RowChunk(str(row["id"]), str(row["text"]), str(row["metadata"]["chunk"]["doc_id"]), row)
