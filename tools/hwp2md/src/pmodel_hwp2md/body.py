# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818, N806 — 모듈 한 글자 별칭(M·E·H·B·D·P)·계약 예외 이름(Fail·MapFail …)·검사 모음 변수(P·L)
"""본문 짓기(docs/tools/hwp2md.md §3.2·§3.4) — 형식별 판독기가 낸 블록 흐름 → md 문자열 + 글자 위치 칸.

규칙: 블록 사이 `\\n\\n`, 쪽 k 내용 앞 `<!-- page: k -->\\n`(표식과 그 뒤 줄바꿈 하나를 지우면 쪽 없는 본문), 문단 안 쪽 바뀜은 그 글자 자리에
표식. 글자: NFC → 제어문자 지움(\\n·\\t 밖 C0·C1·U+FFFE·U+FFFF·짝 없는 서로게이트, 수를 셈) → 본문의 `<!--` 는 `&lt;!--`.
표·그림 자리 표시·쪽 표식 밖은 글자 그대로(Markdown 이스케이프 없음). 글자 위치는 코드포인트.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any

from . import htmltable as H

PAGE_MARK = re.compile(r'<!-- page: (\d+)(?: label=("(?:[^"\\]|\\.)*"))? -->\n')
FIG_MARK = re.compile(r"<!-- figure: (\d+) -->")
_TABLE_OPEN = re.compile(r"<table", re.IGNORECASE)


class TableMismatch(ValueError):
    """엔진 격자에서 채운 표 칸 값과 그린 HTML 을 다시 읽은 값이 다름 — 그 문서의 layout_mismatch."""


PART_ROLES = (
    "header",
    "footer",
    "page_number",
    "footnote",
    "endnote",
    "margin_note",
    "figure_text",
    "formula_text",
    "unplaced",
)


def _bad(c: str) -> bool:
    o = ord(c)
    if c in "\n\t":
        return False
    return o < 0x20 or 0x7F <= o <= 0x9F or o in (0xFFFE, 0xFFFF) or 0xD800 <= o <= 0xDFFF


@dataclass
class Counts:
    control_removed: int = 0
    source_comment_escaped: int = 0
    source_table_tag_escaped: int = 0
    nfc_changed: bool = False
    pua: int = 0
    replacement: int = 0
    empty_paragraphs: int = 0


def clean(s: str, n: Counts, *, body: bool) -> str:
    t = unicodedata.normalize("NFC", s)
    if t != s:
        n.nfc_changed = True
    if any(_bad(c) for c in t):
        k = sum(1 for c in t if _bad(c))
        n.control_removed += k
        t = "".join(c for c in t if not _bad(c))
    if body and "<!--" in t:
        n.source_comment_escaped += t.count("<!--")
        t = t.replace("<!--", "&lt;!--")
    if body and _TABLE_OPEN.search(
        t
    ):  # 표 밖 원천 글자 `<table`(대소문자 무관) → `&lt;table`(D2-0187 ②)
        n.source_table_tag_escaped += len(_TABLE_OPEN.findall(t))
        t = _TABLE_OPEN.sub(lambda m: "&lt;" + m.group(0)[1:], t)
    return t


def nonspace(s: str) -> str:
    return "".join(c for c in s if not c.isspace())


def page_marker(page: int, label: str | None) -> str:
    if label is None:
        return f"<!-- page: {page} -->\n"
    lab = json.dumps(label, ensure_ascii=False).replace(">", "\\u003e")
    return f"<!-- page: {page} label={lab} -->\n"


@dataclass
class Para:
    text: str
    page: int | None = None
    splits: list[tuple[int, int]] = field(
        default_factory=list
    )  # (원문 글자 위치, 새 쪽) — 문단 안 쪽 바뀜
    key: Any = None  # 엔진 문단 주소(쪽 맞추기용)
    heading: int | None = None


@dataclass
class Tbl:
    grid: H.Grid
    page: int | None = None


@dataclass
class Fig:
    page: int | None = None


@dataclass
class Part:
    role: str
    text: str
    page: int | None = None
    anchored: bool = False  # 각주·미주: 참조 자리를 가짐
    anchor_offset: int | None = (
        None  # 직전 문단 원문 안 참조 자리(DOCX — 정확한 자리). None = 그 문단의 끝(경로 A)
    )


@dataclass
class Built:
    md: str
    page_map: list[dict[str, Any]]
    tables: list[dict[str, Any]]
    figures: list[dict[str, Any]]
    page_parts: list[dict[str, Any]]
    para_starts: list[int]
    counts: Counts
    body_chars: int


def build(
    blocks: list[Any],
    *,
    pages_total: int | None,
    labels: list[str | None] | None = None,
    counts: Counts | None = None,
) -> Built:
    """blocks 의 page 는 단조 증가여야 함(아니면 ValueError — 호출자가 쪽 없음으로 다시 지음). pages_total = None 이면 쪽 표식 0."""
    n = counts or Counts()
    out: list[str] = []
    length = 0
    page_map: list[dict[str, Any]] = []
    tables: list[dict[str, Any]] = []
    para_starts: list[int] = []
    parts: list[dict[str, Any]] = []
    fig_no = 0
    cur = 0  # 마지막으로 표식을 둔 쪽
    last_para_end = 0
    last_para_start = 0
    last_para_raw = ""
    first_block = True

    def emit(s: str) -> None:
        nonlocal length
        out.append(s)
        length += len(s)

    def open_pages(upto: int) -> None:
        nonlocal cur
        if pages_total is None:
            return
        while cur < upto:
            cur += 1
            if page_map:
                page_map[-1]["end_char"] = length
            emit(page_marker(cur, labels[cur - 1] if labels else None))
            page_map.append(
                {
                    "page": cur,
                    "label": labels[cur - 1] if labels else None,
                    "start_char": length,
                    "end_char": length,
                }
            )

    def fig_mark() -> str:
        nonlocal fig_no
        fig_no += 1
        return f"<!-- figure: {fig_no} -->"

    def cell_text(s: str) -> str:
        return clean(s, n, body=False)

    open_pages(1)
    for b in blocks:
        if isinstance(b, Part):
            parts.append(
                {
                    "page": b.page if pages_total is not None else None,
                    "role": b.role,
                    "text": clean(b.text, n, body=False),
                    **(
                        {"anchor_char": _anchor(b, last_para_start, last_para_end, last_para_raw)}
                        if b.anchored
                        else {}
                    ),
                }
            )
            continue
        page = getattr(b, "page", None)
        if pages_total is not None and page is not None and page < cur:
            raise ValueError(f"쪽이 거꾸로 감({page} < {cur})")
        if isinstance(b, Para):
            segs: list[tuple[str, int | None]] = []
            prev = 0
            for off, pg in sorted(b.splits):
                segs.append((b.text[prev:off], pg))
                prev = off
            segs.append((b.text[prev:], None))
            texts = [clean(s, n, body=True) for s, _ in segs]
            if not nonspace("".join(texts)):
                n.empty_paragraphs += 1
                continue
            if not first_block:
                emit("\n\n")
            if page is not None:
                open_pages(page)
            first_block = False
            para_starts.append(length)
            for (_s, nxt), t in zip(segs, texts, strict=True):
                emit(t)
                if nxt is not None:
                    open_pages(nxt)
            last_para_end = length
            last_para_start, last_para_raw = para_starts[-1], b.text
        elif isinstance(b, Tbl):
            if not first_block:
                emit("\n\n")
            if page is not None:
                open_pages(page)
            first_block = False
            start = length
            emit(H.render(b.grid, cell_text, fig_mark))
            g = b.grid  # 칸 값 = 엔진 격자(경로 A DocLang OTSL · 경로 B export-tables · DOCX/XLSX 판독기), 그린 HTML 과 대조
            vals = {
                "rows": g.rows,
                "cols": g.cols,
                "cells": len(g.cells),
                "merged_cells": g.merged(),
                "nested": g.depth(),
            }
            sh = H.shape_of(out[-1])
            diff = [k for k in ("rows", "cols", "cells", "nested") if sh[k] != vals[k]]
            if vals["merged_cells"] is not None and sh["merged_cells"] != vals["merged_cells"]:
                diff.append("merged_cells")
            if diff:
                raise TableMismatch(
                    f"표 {len(tables) + 1}: 엔진 격자와 그린 HTML 이 다름({', '.join(diff)})"
                )
            tables.append(
                {
                    "n": len(tables) + 1,
                    "page": cur if pages_total is not None else None,
                    "start_char": start,
                    "end_char": length,
                    **vals,
                }
            )
        elif isinstance(b, Fig):
            if not first_block:
                emit("\n\n")
            if page is not None:
                open_pages(page)
            first_block = False
            emit(fig_mark())
    if pages_total is not None:
        open_pages(pages_total)
        if page_map:
            page_map[-1]["end_char"] = length
    md = "".join(out)
    figures = []
    for m in FIG_MARK.finditer(md):
        figures.append(
            {
                "n": int(m.group(1)),
                "page": _page_at(page_map, m.start()),
                "start_char": m.start(),
                "end_char": m.end(),
            }
        )
    for p in parts:
        if (
            p["role"] in ("footnote", "endnote")
            and p.get("page") is None
            and pages_total is not None
        ):
            p["page"] = _page_at(page_map, p.get("anchor_char", 0))
    return Built(md, page_map, tables, figures, parts, para_starts, n, body_chars(md, tables))


def _anchor(b: Part, start: int, end: int, raw: str) -> int:
    """참조 자리: anchor_offset 이 있으면 직전 문단 시작 + 그 앞 원문을 같은 규칙으로 정리한 길이(DOCX), 없으면 문단 끝(경로 A)."""
    if b.anchor_offset is None:
        return end
    return min(end, start + len(clean(raw[: b.anchor_offset], Counts(), body=True)))


def _page_at(page_map: list[dict[str, Any]], pos: int) -> int | None:
    pg = None
    for e in page_map:
        if e["start_char"] <= pos:
            pg = e["page"]
    return pg


def body_chars(md: str, tables: list[dict[str, Any]]) -> int:
    """md 에서 쪽 표식·그림 자리 표시·(표 범위 안의) HTML 표 태그를 뺀 공백 아닌 코드포인트 수(types.toml md_docs)."""
    drop = [(m.start(), m.end()) for m in PAGE_MARK.finditer(md)]
    drop += [(m.start(), m.end()) for m in FIG_MARK.finditer(md)]
    for t in tables:
        s, e = t["start_char"], t["end_char"]
        drop += [(s + a, s + b) for a, b in H.table_tags_spans(md[s:e])]
    drop.sort()
    total = 0
    pos = 0
    for a, b in drop:
        if a > pos:
            total += sum(1 for c in md[pos:a] if not c.isspace())
        pos = max(pos, b)
    total += sum(1 for c in md[pos:] if not c.isspace())
    return total


def char_stats(md: str) -> tuple[int, int]:
    pua = sum(1 for c in md if 0xE000 <= ord(c) <= 0xF8FF or 0xF0000 <= ord(c) <= 0x10FFFD)
    return pua, md.count("�")
