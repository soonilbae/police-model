# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭·필요한 자리의 늦은 import·사람용 출력
"""표를 GFM 하나로(위생 1, docs/tools/prep.md §17.5.2) — HTML 표(md·text 입력)와 괘선 표(text 의 ```text 블록).

HTML 표: 표 구간은 짝이 맞는 `<table>…</table>`(깊이를 세어 최상위만 찾음). 첫 행 = 머리, 병합 칸 = 값 되풀이, 칸 안 줄바꿈(`<br>`·원천 줄바꿈)
= `multiline_cell_separator`, `|` = `\\|`, 칸 안 엔터티는 칸 글을 읽을 때(HTMLParser `convert_charrefs`) 풂. 한 칸 표는 칸 글을 문단으로,
중첩 표는 안쪽 표를 칸 글 순서대로 바깥 칸 글로(깊이 3 이상이면 `table_excluded`), 서식표(칸 수 ≥ `form_table_min_cells` 이고 빈 칸 비율
> `form_table_empty_share`)는 GFM 으로 바꾸되 `form_table`.
괘선 표: v1 판정(`textrules.judge_block`)을 그대로 쓰되 여러 줄 칸은 구분 기호로 이어 GFM, 조건에 안 맞는 표는 괘선 글자를 지우고 칸 글을 줄로 펴서
코드 울타리를 벗김(`box_flattened`). `box_tables = keep` 이면 판정만 하고 그대로(`box_kept`).
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from html.parser import HTMLParser

from . import textrules as T
from .buf import Buf, Edit, overlaps

OUTCOMES = (
    "html_gfm",
    "single_cell_unwrapped",
    "nested_flattened",
    "nested_excluded",
    "form_table",
    "box_gfm",
    "box_flattened",
    "box_kept",
)
_OPEN = re.compile(r"<table(?=[\s/>])[^>]*>", re.I)
_CLOSE = re.compile(r"</table\s*>", re.I)
_BR = object()


@dataclass
class Cell:
    parts: list[object] = field(default_factory=list)  # str · _BR · Table
    rowspan: int = 1
    colspan: int = 1


@dataclass
class Table:
    depth: int
    rows: list[list[Cell]] = field(default_factory=list)

    def max_depth(self) -> int:
        d = self.depth
        for r in self.rows:
            for c in r:
                for p in c.parts:
                    if isinstance(p, Table):
                        d = max(d, p.max_depth())
        return d

    def has_nested(self) -> bool:
        return any(isinstance(p, Table) for r in self.rows for c in r for p in c.parts)


class _Parser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[Table] = []
        self.cell: list[Cell | None] = []  # 표마다 열린 칸
        self.top: Table | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table":
            t = Table(depth=len(self.stack) + 1)
            self.stack.append(t)
            self.cell.append(None)
            if self.top is None:
                self.top = t
        elif not self.stack:
            return
        elif tag == "tr":
            self.stack[-1].rows.append([])
            self.cell[-1] = None
        elif tag in ("td", "th"):
            t = self.stack[-1]
            if not t.rows:
                t.rows.append([])
            d = dict(attrs)
            c = Cell(rowspan=_span(d.get("rowspan")), colspan=_span(d.get("colspan")))
            t.rows[-1].append(c)
            self.cell[-1] = c
        elif tag == "br" and self.cell[-1] is not None:
            self.cell[-1].parts.append(_BR)  # type: ignore[union-attr]

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "br":
            self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if not self.stack:
            return
        if tag == "table":
            t = self.stack.pop()
            self.cell.pop()
            if self.stack and self.cell[-1] is not None:
                self.cell[-1].parts.append(t)  # type: ignore[union-attr]
        elif tag in ("td", "th") or tag == "tr":
            self.cell[-1] = None

    def handle_data(self, data: str) -> None:
        if self.stack and self.cell[-1] is not None:
            self.cell[-1].parts.append(data)  # type: ignore[union-attr]


def _span(v: str | None) -> int:
    try:
        n = int(str(v).strip())
    except (TypeError, ValueError):
        return 1
    return min(max(n, 1), 1000)


def _norm(s: str) -> str:
    return " ".join(s.split())


def cell_text(c: Cell, sep: str) -> str:
    """칸 글 — 줄바꿈(`<br>`·원천 줄바꿈)마다 나눠 비지 않은 조각을 `sep` 으로 이음. 안쪽 표는 칸 글 순서대로 공백으로 펴 넣음."""
    lines: list[str] = [""]
    for p in c.parts:
        if p is _BR:
            lines.append("")
        elif isinstance(p, str):
            chunks = p.split("\n")
            lines[-1] += chunks[0]
            for ch in chunks[1:]:
                lines.append(ch)
        elif isinstance(p, Table):
            lines[-1] += " " + _flat_table(p, sep) + " "
    return sep.join(x for x in (_norm(ln) for ln in lines) if x)


def _flat_table(t: Table, sep: str) -> str:
    return " ".join(x for r in t.rows for c in r if (x := cell_text(c, sep)))


def grid(t: Table, sep: str) -> list[list[str]]:
    """행·칸 격자 — 병합 칸은 값 되풀이(repeat_value)."""
    occ: dict[tuple[int, int], str] = {}
    ncols = 0
    for ri, row in enumerate(t.rows):
        ci = 0
        for c in row:
            while (ri, ci) in occ:
                ci += 1
            txt = cell_text(c, sep)
            for dr in range(c.rowspan):
                for dc in range(c.colspan):
                    occ[(ri + dr, ci + dc)] = txt
            ci += c.colspan
            ncols = max(ncols, ci)
    nrows = max([r for r, _c in occ] + [len(t.rows) - 1]) + 1 if occ else len(t.rows)
    return [[occ.get((r, c), "") for c in range(ncols)] for r in range(nrows)]


def gfm(rows: list[list[str]]) -> str:
    ncols = max((len(r) for r in rows), default=1) or 1
    rows = [[*r, *([""] * (ncols - len(r)))] for r in rows]

    def line(cells: list[str]) -> str:
        return "| " + " | ".join(c.replace("|", "\\|") for c in cells) + " |"

    out = [line(rows[0]), "| " + " | ".join(["---"] * ncols) + " |"]
    out += [line(r) for r in rows[1:]]
    return "\n".join(out)


def top_tables(text: str, fence: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """울타리 밖의 최상위 `<table>…</table>` 구간 — 열고 닫는 태그의 깊이를 세어 짝이 맞는 것만."""
    toks = sorted(
        [(m.start(), m.end(), 1) for m in _OPEN.finditer(text)]
        + [(m.start(), m.end(), -1) for m in _CLOSE.finditer(text)]
    )
    zst = [z[0] for z in fence]
    out: list[tuple[int, int]] = []
    depth, start = 0, -1
    for s, e, d in toks:
        if fence and overlaps(fence, zst, s, e):
            continue
        if d == 1:
            if depth == 0:
                start = s
            depth += 1
        elif depth > 0:
            depth -= 1
            if depth == 0:
                out.append((start, e))
    return out


def convert_html_tables(
    buf: Buf,
    fence: list[tuple[int, int]],
    *,
    sep: str,
    min_cells: int,
    empty_share: float,
    st: Counter[str],
    cpt_by_outcome: dict[str, str] | None = None,
) -> list[tuple[str, int, int]]:
    """본문의 HTML 표를 GFM 으로 바꾸고 표 구간 속성 [(속성, 시작, 끝)](바꾼 뒤 좌표)을 돌려줌."""
    edits: list[Edit] = []
    spans: list[tuple[str, int, int]] = []
    cum = 0
    for a, b in top_tables(buf.text, fence):
        p = _Parser()
        p.feed(buf.text[a:b])
        p.close()
        t = p.top
        if t is None:
            continue
        g = grid(t, sep)
        ncells = sum(len(r) for r in g)
        empty = sum(1 for r in g for c in r if not c)
        attrs: list[str] = []
        if t.max_depth() >= 3:
            attrs.append("table_excluded")
        if ncells >= min_cells and ncells and empty / ncells > empty_share:
            attrs.append("form_table")
        if not g or (
            len(g) == 1 and len(g[0]) == 1
        ):  # 행이 없는 표(`<table></table>`)는 빈 한 칸 표와 같이 다룸
            st["tables_outcome.single_cell_unwrapped"] += 1
            cell = g[0][0] if g else ""
            repl = "\n\n" + cell + "\n\n" if cell else "\n\n"
            if cpt_by_outcome and cpt_by_outcome["single_cell_unwrapped"] == "exclude":
                spans.append(("table_cpt_excluded", a + cum + 2, a + cum + len(repl) - 2))
            edits.append((a, b, repl))
            cum += len(repl) - (b - a)
            continue
        if "table_excluded" in attrs:
            outcome = "nested_excluded"
            st["tables_outcome.nested_excluded"] += 1
        elif t.has_nested():
            outcome = "nested_flattened"
            st["tables_outcome.nested_flattened"] += 1
        elif "form_table" in attrs:
            outcome = "form_table"
            st["tables_outcome.form_table"] += 1
        else:
            outcome = "html_gfm"
            st["tables_outcome.html_gfm"] += 1
        body = gfm(g)
        repl = "\n\n" + body + "\n\n"
        ns = a + cum + 2
        spans.append(("_table", ns, ns + len(body)))
        if cpt_by_outcome and cpt_by_outcome[outcome] == "exclude":
            spans.append(("table_cpt_excluded", ns, ns + len(body)))
        for at in attrs:
            spans.append((at, ns, ns + len(body)))
        edits.append((a, b, repl))
        cum += len(repl) - (b - a)
    buf.apply(edits)
    return spans


# ───────────────────────────── 괘선 표 ─────────────────────────────

_GLYPH = re.compile("[─-╿]")


def _flatten_lines(inner: list[str]) -> list[str]:
    out = []
    for ln in inner:
        t = " ".join(_GLYPH.sub(" ", ln).split())
        if t:
            out.append(t)
    return out


def convert_box_tables(
    buf: Buf,
    *,
    convert: bool,
    sep: str,
    st: Counter[str],
    cpt_by_outcome: dict[str, str] | None = None,
) -> None:
    """`text` 울타리 안의 괘선 표(`textrules.box_blocks`)를 판정해 GFM·줄로 펴기·그대로 둠 중 하나로."""
    text = buf.text
    blocks = T.box_blocks(text)
    if not blocks:
        return
    lines = text.split("\n")
    offs = [0]
    for ln in lines:
        offs.append(offs[-1] + len(ln) + 1)
    edits: list[Edit] = []
    for o, c, ind in blocks:
        s, e = offs[o], offs[c + 1] - 1  # 여는 줄 시작 ~ 닫는 줄 끝(줄바꿈 제외)
        if not convert:
            st["tables_outcome.box_kept"] += 1
            if cpt_by_outcome and cpt_by_outcome["box_kept"] == "exclude":
                buf.add_span("table_cpt_excluded", s, e)
            continue
        inner = T._dedent(lines[o + 1 : c], ind)
        rows, _why = T.judge_block(inner, multiline_sep=sep)
        pad = " " * ind
        if rows is not None:
            outcome = "box_gfm"
            st["tables_outcome.box_gfm"] += 1
            body = "\n".join(pad + ln for ln in T.gfm_lines(rows))
        else:
            outcome = "box_flattened"
            st["tables_outcome.box_flattened"] += 1
            body = "\n".join(pad + ln for ln in _flatten_lines(inner))
        if cpt_by_outcome and cpt_by_outcome[outcome] == "exclude":
            buf.add_span("table_cpt_excluded", s, e)
        edits.append((s, e, "\n" + body + "\n" if body else "\n"))
    buf.apply(edits)
