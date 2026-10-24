# SPDX-License-Identifier: Apache-2.0
"""렌더(docs/tools/pdf2md.md §3.5) — 병합한 쪽(merge.PageOut)들 → md_docs 레코드의 본문·쪽 지도·위치 칸.

본문 꼴(공용 정의, types.toml md_docs): 남은 쪽 k 마다 `<!-- page: k -->`(label 이 있으면 `<!-- page: k label="…" -->`)
+ 줄바꿈 하나, 그 쪽 본문 블록을 빈 줄로 이음. 다음 남은 쪽 첫 블록이 continues_prev 이고 두 쪽이 이웃하면 빈 줄 없이
표식을 붙임. md 끝에 줄바꿈 없음. 표 = `<table>…</table>` 한 줄, 그림 = `<!-- figure: n -->`.

**렌더가 넣는 글자의 닫힌 목록**(§3.5.1 — `unrender()` 와 postcheck `pdf2md.text_layer_only` 가 같은 표를 씀):
  ① 쪽 표식과 그 뒤 줄바꿈 ② 그림 자리 표시 ③ 표 태그(`<table> <tr> <td …> <th …>` 와 닫는 태그)
  ④ 원천 `<!--` → `&lt;!--` ⑤ 블록 머리 `#` → `\\#`, ```` ``` ```` → ```` \\``` ```` ⑥ 표 칸 `& < > "` → 엔티티 ⑦ 제목 `#`×깊이 + 공백
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

from .merge import OutBlock, PageOut, Table

MARKER = re.compile(r'<!-- page: (\d+)(?: label=("(?:[^"\\]|\\.)*"))? -->\n')
FIGURE = re.compile(r"<!-- figure: \d+ -->")
TABLE = re.compile(r"<table>.*?</table>", re.DOTALL)
_TAG = re.compile(r"</?(?:table|tr|td|th)(?:\s[^>]*)?>")
_HEADING = re.compile(r"^#{1,3} ", re.MULTILINE)
CELL_ENTITIES = (("&", "&amp;"), ("<", "&lt;"), (">", "&gt;"), ('"', "&quot;"))
COMMENT_OPEN = "<!--"
COMMENT_ESC = "&lt;!--"


def marker(page: int, label: str | None) -> str:
    if label is None:
        return f"<!-- page: {page} -->\n"
    return f"<!-- page: {page} label={json.dumps(label, ensure_ascii=False)} -->\n"


def escape_text(text: str, *, head: bool = True) -> tuple[str, list[int], int]:
    """본문 블록 글 이스케이프(④, head 이면 ⑤도). (결과, 원문 위치 → 결과 위치 표(len+1), `<!--` 바꾼 수)."""
    out: list[str] = []
    pos: list[int] = []
    k = n = 0
    if head and (text.startswith("#") or text.startswith("```")):
        out.append("\\")
        k = 1
    for i, c in enumerate(text):
        pos.append(k)
        if c == "<" and text.startswith(COMMENT_OPEN, i):
            out.append("&lt;")
            k += 4
            n += 1
        else:
            out.append(c)
            k += 1
    pos.append(k)
    return "".join(out), pos, n


def escape_cell(text: str) -> str:
    for a, b in CELL_ENTITIES:
        text = text.replace(a, b)
    return text


def render_table(t: Table) -> str:
    return render_table_ends(t)[0]


def render_table_ends(t: Table) -> tuple[str, list[int]]:
    """표 HTML 한 줄과 칸 안 줄끝의 위치(표 글 시작 기준 — 칸 글자의 엔티티 이스케이프를 따라 옮김)."""
    parts = ["<table>"]
    n = len(parts[0])
    ends: list[int] = []
    for row in t.rows:
        parts.append("<tr>")
        n += 4
        for c in row:
            attrs = ""
            if c.rowspan > 1:
                attrs += f' rowspan="{c.rowspan}"'
            if c.colspan > 1:
                attrs += f' colspan="{c.colspan}"'
            head = f"<{c.tag}{attrs}>"
            pos, k = [], 0
            for ch in c.text:
                pos.append(k)
                k += len(escape_cell(ch))
            pos.append(k)
            ends += [n + len(head) + pos[o] for o in c.line_ends]
            cell = f"{head}{escape_cell(c.text)}</{c.tag}>"
            parts.append(cell)
            n += len(cell)
        parts.append("</tr>")
        n += 5
    parts.append("</table>")
    return "".join(parts), ends


def render_doc(pages: Sequence[PageOut], labels: Mapping[int, str | None]) -> dict[str, Any]:
    """남은 쪽(오름차순)의 PageOut → {md, page_map, blocks, line_ends, tables, figures, page_parts, comment_escaped}."""
    md: list[str] = []
    length = 0
    page_map: list[dict[str, Any]] = []
    blocks: list[dict[str, Any]] = []
    line_ends: list[int] = []
    tables: list[dict[str, Any]] = []
    figures: list[dict[str, Any]] = []
    parts: list[dict[str, Any]] = []
    n_comment = 0
    prev_page: int | None = None

    def put(s: str) -> None:
        nonlocal length
        md.append(s)
        length += len(s)

    for po in sorted(pages, key=lambda x: x.page):
        first = po.blocks[0] if po.blocks else None
        joined = (
            first is not None
            and first.continues_prev
            and prev_page is not None
            and po.page == prev_page + 1
            and blocks
            and blocks[-1]["page"] == prev_page
        )
        if md:
            if joined:
                if blocks[-1]["kind"] not in ("table", "figure"):
                    line_ends.append(length)
            else:
                put("\n\n")
        if page_map:
            page_map[-1]["end_char"] = length
        put(marker(po.page, labels.get(po.page)))
        entry: dict[str, Any] = {
            "page": po.page,
            "label": labels.get(po.page),
            "start_char": length,
            "end_char": length,
            "flags": sorted(set(po.flags)),
        }  # flags 는 언제나(빈 목록 가능, D2-0178)
        page_map.append(entry)
        for k, b in enumerate(po.blocks):
            if k:
                put("\n\n")
            start = length
            n_comment += _put_block(b, put, lambda: length, line_ends, tables, figures, po.page)
            blocks.append(
                {
                    "page": po.page,
                    "start_char": start,
                    "end_char": length,
                    "kind": b.kind,
                    "source_bbox": [round(float(x), 6) for x in b.bbox],
                    "continues_prev": bool(b.continues_prev),
                }
            )
        parts.extend({"page": p["page"], "role": p["role"], "text": p["text"]} for p in po.parts)
        prev_page = po.page
    if page_map:
        page_map[-1]["end_char"] = length
    return {
        "md": "".join(md),
        "page_map": page_map,
        "blocks": blocks,
        "line_ends": sorted(line_ends),
        "tables": tables,
        "figures": figures,
        "page_parts": parts,
        "comment_escaped": n_comment,
    }


def _put_block(
    b: OutBlock,
    put: Any,
    now: Any,
    line_ends: list[int],
    tables: list[dict[str, Any]],
    figures: list[dict[str, Any]],
    page: int,
) -> int:
    start = now()
    if b.kind == "table" and b.table is not None:
        html, tends = render_table_ends(b.table)
        put(html)
        line_ends.extend(start + x for x in tends)
        tables.append(
            {
                "n": len(tables) + 1,
                "page": page,
                "start_char": start,
                "end_char": now(),
                **b.table.shape(),
            }
        )
        return 0
    if b.kind == "figure":
        put(f"<!-- figure: {len(figures) + 1} -->")
        figures.append(
            {"n": len(figures) + 1, "page": page, "start_char": start, "end_char": now()}
        )
        return 0
    prefix = "#" * (b.level or 2) + " " if b.kind == "heading" else ""
    esc, pos, n = escape_text(b.text, head=not prefix)
    put(prefix + esc)
    base = start + len(prefix)
    line_ends.extend(base + pos[o] for o in b.line_ends)
    return n


# ───────────────────────────── 되돌림(검사용) ─────────────────────────────


def strip_markers(md: str) -> str:
    return MARKER.sub("", md)


def body_chars(md: str) -> int:
    """quality.body_chars(공용): md 에서 쪽 표식·그림 자리 표시·HTML 표 태그를 뺀 공백 아닌 글자 수."""
    s = _TAG.sub("", FIGURE.sub("", strip_markers(md)))
    return sum(1 for c in s if not c.isspace())


def unrender(s: str) -> str:
    """렌더가 넣은 글자를 닫힌 목록(①~⑦)대로 되돌린 글 — text_layer_only 가 공백 아닌 글자를 센다."""
    s = FIGURE.sub("", strip_markers(s))

    def _table(seg: str) -> str:
        t = _TAG.sub(" ", seg)
        for a, b in reversed(CELL_ENTITIES):
            t = t.replace(b, a)
        return t

    out: list[str] = []
    for seg_text, is_table in _split_tables(s):
        if is_table:
            out.append(_table(seg_text))
            continue
        lines = []
        for ln in seg_text.split("\n"):
            if ln.startswith("\\#") or ln.startswith("\\```"):
                ln = ln[1:]
            else:
                ln = _HEADING.sub("", ln, count=1)
            lines.append(ln.replace(COMMENT_ESC, COMMENT_OPEN))
        out.append("\n".join(lines))
    return "".join(out)


def strip_structure(s: str) -> tuple[str, list[tuple[str, str]]]:
    """구조만 뗀 글(①쪽 표식 ②그림 자리 ③표 태그와 ⑥표 칸 엔티티 — 언제나 렌더가 넣은 것 ⑦제목 `#`)과
    본문 이스케이프(④ `&lt;!--` ⑤ 줄머리 `\\`) 자리 목록 [(넣은 꼴, 원래 글자)].
    text_layer_only 는 이스케이프를 **그 글자가 텍스트층에 없을 때만** 되돌린다(원천에 처음부터 `&lt;!--`·줄머리 `\\#` 가
    있었으면 그대로 셈 — D2-0183 ㉑). 그래서 되돌림을 여기서 하지 않고 자리만 돌려준다."""
    s = FIGURE.sub("", strip_markers(s))
    out: list[str] = []
    esc: list[tuple[str, str]] = []
    for seg, is_table in _split_tables(s):
        if is_table:  # 표 칸의 엔티티는 언제나 렌더가 넣은 것(칸 글자의 & < > " 를 모두 바꿈) — 언제나 되돌림(PD41)
            t = _TAG.sub(" ", seg)
            for a, b in reversed(CELL_ENTITIES):
                t = t.replace(b, a)
            out.append(t)
            continue
        lines = []
        for ln in seg.split("\n"):
            if ln.startswith("\\#") or ln.startswith("\\```"):
                esc.append(("\\", ""))
            else:
                ln = _HEADING.sub("", ln, count=1)
            esc += [(COMMENT_ESC[:4], "<")] * ln.count(COMMENT_ESC)
            lines.append(ln)
        out.append("\n".join(lines))
    return "".join(out), esc


def _split_tables(s: str) -> list[tuple[str, bool]]:
    out: list[tuple[str, bool]] = []
    k = 0
    for m in TABLE.finditer(s):
        if m.start() > k:
            out.append((s[k : m.start()], False))
        out.append((m.group(0), True))
        k = m.end()
    if k < len(s):
        out.append((s[k:], False))
    return out
