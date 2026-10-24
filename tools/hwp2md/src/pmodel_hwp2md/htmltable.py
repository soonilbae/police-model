# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818, N806 — 모듈 한 글자 별칭(M·E·H·B·D·P)·계약 예외 이름(Fail·MapFail …)·검사 모음 변수(P·L)
"""표 = 언제나 HTML `<table>` 하나(docs/tools/hwp2md.md §3.3) — 격자 모형, 그리기, 다시 읽기(postcheck `hwp2md.tables_shape`).

꼴(이 도구가 쓰는 것만): `<table>[<caption>…</caption>]<tr><td rowspan="2" colspan="3">…</td>…</tr>…</table>`, 머리 칸 `<th>`,
칸 안 문단·강제 줄바꿈 사이 `<br>`, 칸 글자는 `&`·`<`·`>` 를 HTML 이스케이프, 표 안 표는 칸 안에 그대로. 한 줄(줄바꿈 없음).
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Cell:
    row: int
    col: int
    rowspan: int = 1
    colspan: int = 1
    header: bool = False
    items: list[Any] = field(default_factory=list)  # str(문단 글자) | Grid | Figure


@dataclass
class Figure:
    pass


@dataclass
class Grid:
    rows: int
    cols: int
    cells: list[Cell]
    caption: str | None = None
    merged_known: bool = (
        True  # 엔진이 병합 정보를 주지 않은 표(GFM 에서 옮김) = False → merged_cells null
    )

    def depth(self) -> int:
        d = 0
        for c in self.cells:
            for it in c.items:
                if isinstance(it, Grid):
                    d = max(d, 1 + it.depth())
        return d

    def merged(self) -> int | None:
        if not self.merged_known:
            return None
        return sum(1 for c in self.cells if c.rowspan > 1 or c.colspan > 1)


def esc(s: str) -> str:
    return html.escape(s, quote=False)


def grid_from_spans(rows: int, cols: int, anchors: list[Cell]) -> Grid:
    """(행, 열, 병합 폭)이 있는 칸 목록 → 격자. 칸 순서 = 행 우선."""
    anchors = sorted(anchors, key=lambda c: (c.row, c.col))
    return Grid(rows, cols, anchors)


_OPEN = re.compile(r"<(table|tr|td|th|caption|br)(\s[^>]*)?>")
_TAG = re.compile(r"</?(?:table|tr|td|th|caption)(?:\s[^>]*)?>|<br>")
_SPAN = re.compile(r'(rowspan|colspan)="(\d+)"')


def table_tags_spans(s: str) -> list[tuple[int, int]]:
    """표 범위 안의 태그 자리(body_chars 에서 뺄 것)."""
    return [(m.start(), m.end()) for m in _TAG.finditer(s)]


def shape_of(s: str) -> dict[str, Any]:
    """HTML 표 하나(이 도구의 꼴)를 다시 읽어 {rows, cols, cells, merged, nested} — 꼴이 틀리면 ValueError."""
    if not s.startswith("<table>") or not s.endswith("</table>"):
        raise ValueError("범위가 <table> 로 시작해 </table> 로 끝나지 않음")
    depth = 0
    max_depth = 0
    top_rows = 0
    top_cells = 0
    merged = 0
    occupied: set[tuple[int, int]] = set()
    cursor = 0
    row = -1
    col_max = 0
    stack_closed_at_end = False
    for m in re.finditer(r"<(/?)(table|tr|td|th)((?:\s[^>]*)?)>", s):
        closing, tag, attrs = m.group(1) == "/", m.group(2), m.group(3)
        if tag == "table":
            if closing:
                depth -= 1
                if depth == 0:
                    stack_closed_at_end = m.end() == len(s)
                    if not stack_closed_at_end:
                        raise ValueError("최상위 </table> 뒤에 글자가 남음")
            else:
                if depth == 0 and m.start() != 0:
                    raise ValueError("최상위 표가 둘 이상")
                depth += 1
                max_depth = max(max_depth, depth - 1)
            continue
        if depth != 1:
            continue
        if tag == "tr" and not closing:
            row += 1
            top_rows += 1
            cursor = 0  # 이 행에서 다음 칸을 찾기 시작할 열(앞으로만 감 — 넓은 행에서 제곱 시간이 되지 않게)
        elif tag in ("td", "th") and not closing:
            spans = dict((k, int(v)) for k, v in _SPAN.findall(attrs))
            rs, cs = spans.get("rowspan", 1), spans.get("colspan", 1)
            c = cursor
            while (row, c) in occupied:
                c += 1
            for r in range(
                row + 1, row + rs
            ):  # 아래 행을 덮는 자리만 기억(같은 행은 cursor 가 맡음)
                for cc in range(c, c + cs):
                    occupied.add((r, cc))
            cursor = c + cs
            col_max = max(col_max, c + cs)
            top_cells += 1
            if rs > 1 or cs > 1:
                merged += 1
    if depth != 0 or not stack_closed_at_end:
        raise ValueError("<table> 짝이 맞지 않음")
    return {
        "rows": top_rows,
        "cols": col_max,
        "cells": top_cells,
        "merged_cells": merged,
        "nested": max_depth,
    }


def render(grid: Grid, cell_text: Any, figure_mark: Any) -> str:
    """cell_text(str) → 정리·이스케이프된 칸 글자, figure_mark() → 자리 표시 문자열(그림 번호를 매김)."""
    out = ["<table>"]
    if grid.caption:
        out.append("<caption>" + esc(cell_text(grid.caption)) + "</caption>")
    by_row: dict[int, list[Cell]] = {}
    for c in grid.cells:
        by_row.setdefault(c.row, []).append(c)
    for r in range(grid.rows):
        out.append("<tr>")
        for c in sorted(by_row.get(r, []), key=lambda x: x.col):
            tag = "th" if c.header else "td"
            attrs = (f' rowspan="{c.rowspan}"' if c.rowspan > 1 else "") + (
                f' colspan="{c.colspan}"' if c.colspan > 1 else ""
            )
            parts: list[str] = []
            for it in c.items:
                if isinstance(it, Grid):
                    parts.append(render(it, cell_text, figure_mark))
                elif isinstance(it, Figure):
                    parts.append(figure_mark())
                else:
                    t = esc(cell_text(it)).replace("\n", "<br>")
                    if t.strip():
                        parts.append(t)
            out.append(f"<{tag}{attrs}>" + "<br>".join(parts) + f"</{tag}>")
        out.append("</tr>")
    out.append("</table>")
    return "".join(out)
