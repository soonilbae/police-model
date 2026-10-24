# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818, N806 — 모듈 한 글자 별칭(M·E·H·B·D·P)·계약 예외 이름(Fail·MapFail …)·검사 모음 변수(P·L)
"""rhwp 대체 경로 B(docs/tools/hwp2md.md §4.3) — DocLang 이 받지 않는 형식(배포용·HWP 3.x·HML)만. `export-markdown` 쪽 파일 + `export-tables` 격자.

① 쪽 파일을 쪽 순서로 블록(글 줄 묶음·GFM 표·그림 링크·하위 표 제목)으로 가름 ② 쪽을 넘는 표: 앞 쪽 마지막 블록이 표이고 다음 쪽 첫 블록이
같은 표면 다음 쪽 것을 지움(엔진이 쪽마다 표 전체를 다시 찍음) ③ 엔진이 넣은 글(`**하위 표 …**` 와 그 표, 그림 링크)은 지우고 그림은 자리 표시로
④ 최상위 GFM 표를 export-tables 의 최상위 표와 차례로 바꿈(병합·중첩 보존). 표 수가 다르면 LayoutMismatch(그 문서의 conversion_error —
code layout_mismatch). 엔진이 격자를 주지 않으면(export-tables 실패) GFM 을 HTML 로 옮기고 merged_cells = null ⑤ 글 줄의 조판 줄바꿈은
남김(flag layout_line_breaks — 이음은 prep).
"""

from __future__ import annotations

import re
from typing import Any

from . import htmltable as H
from .body import Fig, Para, Tbl

_IMG = re.compile(r"^!\[image \d+\]\([^)]*\)\s*$")
_SUB = re.compile(r"^\*\*하위 표 \d+(?:-\d+)* — .*\*\*\s*$")
_SEP = re.compile(r"^\|\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|\s*$")


class LayoutMismatch(Exception):
    pass


def page_blocks(md: str) -> list[tuple[str, Any]]:
    """한 쪽 Markdown → [("text", 줄들) | ("table", 줄들) | ("image", None) | ("subcap", 줄)]."""
    out: list[tuple[str, Any]] = []
    cur: list[str] = []
    kind = None

    def flush() -> None:
        nonlocal cur, kind
        if cur:
            out.append((kind or "text", cur))
        cur, kind = [], None

    for ln in md.split("\n"):
        s = ln.rstrip("\r")
        if not s.strip():
            flush()
            continue
        if _IMG.match(s.strip()):
            flush()
            out.append(("image", None))
            continue
        if _SUB.match(s.strip()):
            flush()
            out.append(("subcap", s.strip()))
            continue
        k = "table" if s.lstrip().startswith("|") else "text"
        if kind is not None and k != kind:
            flush()
        kind = k
        cur.append(s)
    flush()
    return out


def _gfm_cells(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    cells, buf, i = [], [], 0
    while i < len(s):
        if s[i] == "\\" and i + 1 < len(s) and s[i + 1] == "|":
            buf.append("|")
            i += 2
            continue
        if s[i] == "|":
            cells.append("".join(buf).strip())
            buf = []
        else:
            buf.append(s[i])
        i += 1
    cells.append("".join(buf).strip())
    return cells


def gfm_to_grid(lines: list[str]) -> H.Grid:
    rows = [_gfm_cells(ln) for ln in lines if not _SEP.match(ln.strip())]
    ncols = max((len(r) for r in rows), default=0)
    cells = [
        H.Cell(r, c, items=[t.replace("<br>", "\n").replace(" <br> ", "\n")] if t else [])
        for r, row in enumerate(rows)
        for c, t in enumerate(row)
    ]
    return H.Grid(len(rows), ncols, cells, merged_known=False)


def tables_grid(t: dict[str, Any]) -> H.Grid:
    cells = []
    for c in t.get("cells", []):
        items: list[Any] = []
        if c.get("text"):
            items.append(c["text"])
        for n in c.get("nested", []) or []:
            items.append(tables_grid(n))
        cells.append(
            H.Cell(
                int(c["row"]),
                int(c["col"]),
                int(c.get("rowSpan", 1)),
                int(c.get("colSpan", 1)),
                bool(c.get("isHeader")),
                items,
            )
        )
    return H.Grid(
        int(t.get("rows", 0)), int(t.get("cols", 0)), sorted(cells, key=lambda x: (x.row, x.col))
    )


def build_blocks(
    pages_md: list[str], tables_json: dict[str, Any] | None
) -> tuple[list[Any], int, int, int]:
    """(블록, 지운 쪽 반복 표 수, 그림 수, 여러 쪽에 걸친 표 수). 표 수가 엔진 격자와 다르면 LayoutMismatch."""
    per_page = [page_blocks(m) for m in pages_md]
    dropped = 0
    prev_last: tuple[str, Any] | None = (
        None  # 앞 쪽의 (지우기 전) 마지막 블록 — 통째로 지워진 쪽은 건너 이어 받음
    )
    prev_last_copy = False  # 그 블록이 이미 지운 반복본인가(같은 표가 여러 쪽에 걸침 — 한 표로 셈)
    multi = 0
    for k, pb in enumerate(per_page):
        orig_last = next((b for b in reversed(pb) if b[0] != "image"), None)
        copy = (
            bool(pb)
            and prev_last is not None
            and pb[0][0] == "table"
            and prev_last[0] == "table"
            and pb[0][1] == prev_last[1]
        )
        if copy:
            per_page[k] = pb[1:]
            dropped += 1
            if not prev_last_copy:
                multi += 1
        if orig_last is not None:
            prev_last_copy = copy and orig_last is pb[0]
            prev_last = orig_last
    blocks: list[Any] = []
    gfm: list[Tbl] = []
    figs = 0
    for k, pb in enumerate(per_page, 1):
        skip_next_table = False
        for kind, val in pb:
            if kind == "subcap":
                skip_next_table = True
                continue
            if kind == "table":
                if skip_next_table:
                    skip_next_table = False
                    continue
                t = Tbl(gfm_to_grid(val), page=k)
                gfm.append(t)
                blocks.append(t)
            elif kind == "image":
                figs += 1
                blocks.append(Fig(page=k))
            else:
                skip_next_table = False
                blocks.append(Para("\n".join(x.strip() for x in val), page=k))
    if tables_json is not None:
        eng = [t for t in tables_json.get("tables", [])]
        if len(eng) != len(gfm):
            raise LayoutMismatch(
                f"쪽별 Markdown 의 표 {len(gfm)}개 ≠ export-tables 표 {len(eng)}개"
            )
        for t, e in zip(gfm, eng, strict=True):
            t.grid = tables_grid(e)
    return blocks, dropped, figs, multi
