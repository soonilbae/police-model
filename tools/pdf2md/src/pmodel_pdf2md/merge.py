# SPDX-License-Identifier: Apache-2.0
"""병합(docs/tools/pdf2md.md §3.4) — 엔진이 준 쪽 구성(블록·순서·역할)에 텍스트층 글자만 남긴다.

입력은 묶음 A 의 자료형뿐(`model.PageLayer`·`model.EnginePage`) — PDF 를 직접 열지 않는다.
한 쪽의 흐름:
  ① 텍스트층 정규화(§3.4.2 ①②) — 보이지 않는 글자·pdfium 이 만든 글자를 빼고, 닫힌 표(U+0000 지움, U+0001~0003·U+FFFE
     공백, 그 밖 C0·C1 지움)로, NFC.
  ② 글자 배정(§3.4.2 ③) — 글자 상자 중심이 든 블록(여유 BBOX_MARGIN, 여럿이면 가장 작은 블록), 없으면 쪽 부속 unplaced.
  ③ 걷어냄(§3.4.3) — 블록마다 엔진 문자열의 공백 아닌 글자열을 배정된 텍스트층 글자열과 최장 공통 부분열로 맞추고
     맞지 않는 엔진 글자는 버림(비교 동치 = NFKC 하나). 엔진의 순서·공백은 그대로(§3.4.6 — 다시 정렬하지 않음).
  ④ 줄끝(§3.4.4) — 맞춘 글자가 가리키는 텍스트층 줄이 바뀌는 자리를 기록하고 그 자리의 엔진 공백을 지움
     (텍스트층에 공백 글자가 있던 줄끝만 공백 하나를 남김).
  ⑤ 띄어쓰기 기하 재추출(§3.4.4) — 소실 쪽만, 「공백만 다름」일 때만 바꿈.
결과는 렌더 전의 쪽 하나(`PageOut`) — 이스케이프·쪽 표식·오프셋은 render.py.
"""

from __future__ import annotations

import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Any

from .model import (
    ENGINE_BLOCK_KIND,
    ENGINE_FORMULA_TYPES,
    ENGINE_PART_ROLE,
    EngineBlock,
    EnginePage,
    PageLayer,
)
from .triage import SPACE_GLYPH_CHARS

# ── 도구 상수(결과에 영향 — 바꾸면 contract_version 을 올림, pdf2md.md §3 표) ──────────────────────────
GAP_RATIO = 0.15  # 같은 줄 이웃 글자 간격 > GAP_RATIO × 글자 크기 → 공백(D2-0024 ①)
BBOX_MARGIN = 0.005  # 글자 배정의 블록 여유(쪽 크기 대비, §3.4.2 ③)
LCS_MAX_CELLS = 400_000_000  # 정확한 최장 공통 부분열의 비트 행렬 상한(엔진 단위 × 층 단위). 넘으면 difflib 근사(로그·measure)

# MinerU type → 본문 kind(§3.4.1). 쪽 부속 역할은 PART_ROLE. 그림·수식은 따로.
#: MinerU type → 본문 kind·쪽 부속 역할·수식 — 정본은 model 의 한 벌(엔진 펼침과 공용, §3.4.1·PD49)
BODY_KIND = ENGINE_BLOCK_KIND
PART_ROLE = ENGINE_PART_ROLE
FORMULA_TYPES = ENGINE_FORMULA_TYPES
FIGURE_KINDS = frozenset({"figure"})
TEXT_KINDS = frozenset({"heading", "text", "list", "reference", "toc", "caption", "other"})
PUA_RANGES = ((0xE000, 0xF8FF), (0xF0000, 0xFFFFD), (0x100000, 0x10FFFD))


def is_pua(c: str) -> bool:
    o = ord(c)
    return any(a <= o <= b for a, b in PUA_RANGES)


# ───────────────────────────── ① 텍스트층 정규화 ─────────────────────────────


@dataclass
class LChar:
    """정규화 뒤 텍스트층 글자 하나(공백 아님). 좌표 = 쪽 대비 0~1, 원점 왼쪽 위(model 규약)."""

    idx: int  # 쪽 안 텍스트층 순서(정규화 뒤 공백 아닌 글자만 센 번호)
    ch: str  # 글자(NFC 묶음 하나 — 대개 코드포인트 하나)
    box: tuple[float, float, float, float]
    size: float  # 글꼴 크기 pt
    line: int
    space_after: bool = (
        False  # 텍스트층에서 이 글자 바로 뒤(다음 공백 아닌 글자 전)에 원문 공백 글자가 있었음
    )


@dataclass
class LayerView:
    page: int
    width_pt: float
    height_pt: float
    chars: list[LChar]
    counts: Counter = field(
        default_factory=Counter
    )  # invisible·nul_removed·space_glyph_to_space·other_removed·pua


#: 공백 글리프 표 — 정본은 쪽 판정과 한 곳(triage.SPACE_GLYPH_CHARS: U+0001~0003·U+FFFE·U+FFFF, D2-0185 ⑧)
_SPACE_GLYPH = frozenset(SPACE_GLYPH_CHARS)


def _is_space(c: str) -> bool:
    return c.isspace() or c in _SPACE_GLYPH


def _joins_prev(c: str) -> bool:
    """NFC 묶음에서 앞 글자에 붙는 글자(결합 문자, 한글 중성·종성 낱자)."""
    o = ord(c)
    return unicodedata.combining(c) != 0 or 0x1160 <= o <= 0x11FF or 0xD7B0 <= o <= 0xD7FF


def normalize_layer(layer: PageLayer) -> LayerView:
    """§3.4.2 ①② — 보이는 원문 글자만, 닫힌 정규화 표, NFC. 공백 글자는 앞 글자의 space_after 로 접는다."""
    cnt: Counter = Counter()
    raw: list[tuple[str, tuple[float, float, float, float], float, int]] = []
    n = len(layer.text)
    for i in range(n):
        c = layer.text[i]
        if layer.generated[i]:
            continue
        if not layer.visible[i]:
            if not c.isspace():
                cnt["invisible"] += 1
            continue
        o = ord(c)
        if o == 0:
            cnt["nul_removed"] += 1
            continue
        if c in _SPACE_GLYPH:
            cnt["fffe_to_space" if c in "\ufffe\uffff" else "space_glyph_to_space"] += 1
            c = " "
        elif (o < 0x20 and c not in "\t\n\r") or 0x80 <= o <= 0x9F:
            cnt["other_removed"] += 1
            continue
        raw.append((c, tuple(layer.boxes[i]), float(layer.sizes[i]), int(layer.lines[i])))
    chars: list[LChar] = []
    clusters: list[list[Any]] = []  # [글자열, 상자, 크기, 줄, 뒤에 공백]
    for c, box, size, line in raw:
        if c.isspace():
            # 공백은 (줄이 같든 다르든) 바로 앞 공백 아닌 글자 뒤에 붙임 — 앞 줄 끝의 공백이든 다음 줄 머리의 공백이든
            # 줄 경계의 「그 사이」 공백이다(D2-0196 ① — 「공범이⏎ 있게」·「다.⏎ -비오는」의 머리 공백을 지우면 낱말이 붙음)
            if c not in "\r\n" and clusters:
                clusters[-1][4] = True
            continue
        if clusters and _joins_prev(c) and clusters[-1][3] == line and not clusters[-1][4]:
            clusters[-1][0] += c
            continue
        clusters.append([c, box, size, line, False])
    for s, box, size, line, sp in clusters:
        for ch in unicodedata.normalize("NFC", s):
            if ch.isspace():
                continue
            if is_pua(ch):
                cnt["pua"] += 1
            chars.append(LChar(len(chars), ch, box, size, line))
        if chars and sp:
            chars[-1].space_after = True
    return LayerView(layer.page, float(layer.width_pt), float(layer.height_pt), chars, cnt)


def layer_text(chars: list[LChar]) -> str:
    """텍스트층 순서 글 — 원문 공백과 줄 바뀜을 공백 하나로(어절 길이·쪽 부속 글자열에 씀)."""
    out: list[str] = []
    for k, c in enumerate(chars):
        if (
            k
            and (chars[k - 1].space_after or chars[k - 1].line != c.line)
            and out
            and out[-1] != " "
        ):
            out.append(" ")
        out.append(c.ch)
    return "".join(out)


# ───────────────────────────── ② 글자 배정 ─────────────────────────────


def _center(b: tuple[float, float, float, float]) -> tuple[float, float]:
    return (b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0


def assign_chars(chars: list[LChar], bboxes: list[tuple[float, float, float, float]]) -> list[int]:
    """글자마다 블록 번호(없으면 -1). 상자 중심이 블록 bbox(여유 BBOX_MARGIN) 안 — 여럿이면 면적이 가장 작은 것, 같으면 앞 블록."""
    m = BBOX_MARGIN
    boxes = [
        (b[0] - m, b[1] - m, b[2] + m, b[3] + m, max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1]), k)
        for k, b in enumerate(bboxes)
    ]
    order = sorted(boxes, key=lambda t: (t[4], t[5]))
    out = []
    for c in chars:
        cx, cy = _center(c.box)
        hit = -1
        for x0, y0, x1, y1, _a, k in order:
            if x0 <= cx <= x1 and y0 <= cy <= y1:
                hit = k
                break
        out.append(hit)
    return out


# ───────────────────────────── ③ 최장 공통 부분열 ─────────────────────────────


def lcs_pairs(a: list[str], b: list[str]) -> list[tuple[int, int]]:
    """정확한 최장 공통 부분열의 짝 (i, j) 오름차순 — 비트 병렬(Hyyrö) + 역추적. 결정적(같은 입력 = 같은 짝)."""
    n, m = len(a), len(b)
    if not n or not m:
        return []
    if n * m > LCS_MAX_CELLS:
        import difflib  # noqa: PLC0415 — 아주 큰 블록에서만(근사)

        sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
        return [(i + k, j + k) for i, j, size in sm.get_matching_blocks() for k in range(size)]
    masks: dict[str, int] = {}
    for j, c in enumerate(b):
        masks[c] = masks.get(c, 0) | (1 << j)
    full = (1 << m) - 1
    v = full
    rows = [v]
    for c in a:
        u = v & masks.get(c, 0)
        v = ((v + u) | (v - u)) & full
        rows.append(v)

    def length(i: int, j: int) -> int:
        return (~rows[i] & ((1 << j) - 1)).bit_count()

    pairs: list[tuple[int, int]] = []
    i, j = n, m
    cur = length(i, j)
    while i > 0 and j > 0 and cur > 0:
        if length(i - 1, j) == cur:
            i -= 1
            continue
        if length(i, j - 1) == cur:
            j -= 1
            continue
        pairs.append((i - 1, j - 1))
        i, j, cur = i - 1, j - 1, cur - 1
    pairs.reverse()
    return pairs


def _units(s: str) -> list[str]:
    """NFKC 동치 단위(공백 아닌 코드포인트)."""
    return [u for u in unicodedata.normalize("NFKC", s) if not u.isspace()]


@dataclass
class Aligned:
    """엔진 문자열 하나를 텍스트층에 맞춘 결과."""

    text: str  # 남긴 엔진 글자 + 엔진 공백(접음), 줄끝 공백 처리 뒤
    line_ends: list[int]  # text 안 줄끝 오프셋(마지막 줄 끝은 넣지 않음)
    stripped: int  # 버린 엔진 공백 아닌 글자 수
    engine_chars: int  # 엔진 공백 아닌 글자 수
    engine_spaces_removed: int  # 줄끝에서 지운 엔진 공백 수
    lines: list[int]  # 남긴 글자마다 텍스트층 줄
    last_space_after: bool  # 마지막 남긴 글자가 텍스트층에서 공백을 뒤에 가짐


def align(engine_text: str, chars: list[LChar]) -> Aligned:
    """§3.4.3·§3.4.4 줄끝 — 엔진 글자 중 텍스트층(배정된 글자)에 맞는 것만, 엔진 순서·공백 그대로."""
    eng = list(
        unicodedata.normalize("NFC", engine_text)
    )  # 엔진 글을 먼저 NFC 로(정준 동치 — 출력은 NFC 여야 함)
    a_units: list[str] = []
    a_owner: list[int] = []
    for k, c in enumerate(eng):
        if _is_space(c):
            continue
        for u in _units(c):
            a_units.append(u)
            a_owner.append(k)
    b_units: list[str] = []
    b_owner: list[int] = []
    for t, lc in enumerate(chars):
        for u in _units(lc.ch):
            b_units.append(u)
            b_owner.append(t)
    matched: dict[int, list[int]] = {}
    for i, j in lcs_pairs(a_units, b_units):
        matched.setdefault(a_owner[i], []).append(b_owner[j])
    need = Counter(a_owner)
    out: list[str] = []
    lines: list[int] = []
    owners: list[int] = []  # 남긴 글자마다 텍스트층 글자 번호
    pend_space = 0
    stripped = 0
    nonspace = 0
    for k, c in enumerate(eng):
        if _is_space(c):
            if out:
                pend_space += 1
            continue
        nonspace += 1
        got = matched.get(k)
        if not got or len(got) != need[k]:
            stripped += 1
            continue
        if pend_space and out:
            out.append(" ")
            lines.append(-1)
            owners.append(-1)
        pend_space = 0
        out.append(c)
        lines.append(chars[got[0]].line)
        owners.append(got[0])
    text, line_ends, removed, prev_k = _compose(out, lines, owners, chars)
    kept_lines = [ln for ln in lines if ln >= 0]
    last_sp = prev_k >= 0 and chars[owners[prev_k]].space_after
    return Aligned(text, line_ends, stripped, nonspace, removed, kept_lines, last_sp)


def _compose(
    out: list[str], lines: list[int], owners: list[int], chars: list[LChar]
) -> tuple[str, list[int], int, int]:
    """남긴 글자열(공백은 " " 한 칸, 그 자리의 lines·owners = -1) → (글, 줄끝 위치, 지운 엔진 공백 수, 마지막 글자 자리).
    텍스트층 줄이 바뀌는 자리를 줄끝으로 기록하고, 그 자리의 엔진 공백은 텍스트층 공백이 있던 경우만 하나 남김(§3.4.4)."""
    text: list[str] = []
    line_ends: list[int] = []
    removed = 0
    prev_k = -1
    for k, c in enumerate(out):
        if c == " ":
            continue
        if prev_k >= 0:
            gap_spaces = k - prev_k - 1
            if lines[k] != lines[prev_k]:
                line_ends.append(len(text))
                if chars[owners[prev_k]].space_after:
                    text.append(" ")
                    removed += max(0, gap_spaces - 1)
                else:
                    removed += gap_spaces
            elif gap_spaces:
                text.append(" ")
        text.append(c)
        prev_k = k
    return "".join(text), line_ends, removed, prev_k


# ───────────────────────────── ⑤ 기하 재추출 ─────────────────────────────


def respaced_text(chars: list[LChar], width_pt: float) -> tuple[str, list[int]]:
    """배정된 텍스트층 글자(텍스트층 순서)를 이어, 같은 줄 간격 > GAP_RATIO × 글자 크기면 공백(있던 공백은 그대로).
    줄이 바뀌면 원문에 공백이 있었을 때만 공백, 그 자리를 줄끝으로 기록."""
    out: list[str] = []
    ends: list[int] = []
    for k, c in enumerate(chars):
        if k:
            p = chars[k - 1]
            if p.line != c.line:
                ends.append(len(out))
                if p.space_after:
                    out.append(" ")
            elif p.space_after or (c.box[0] - p.box[2]) * width_pt > GAP_RATIO * max(p.size, 0.0):
                out.append(" ")
        out.append(c.ch)
    return "".join(out), ends


def nonspace_units(s: str) -> list[str]:
    return _units(s)


# ───────────────────────────── 표 HTML ─────────────────────────────


@dataclass
class Cell:
    tag: str  # td | th
    rowspan: int
    colspan: int
    text: str
    line_ends: list[int] = field(
        default_factory=list
    )  # 칸 글 안 텍스트층 줄끝(렌더가 md 위치로 옮김)


@dataclass
class Table:
    rows: list[list[Cell]]
    nested: int = 0  # 표 안 표의 깊이(엔진 HTML 에서 — 안쪽 표 글자는 바깥 칸 글로 펼침)

    def shape(self) -> dict[str, int]:
        occupied: set[tuple[int, int]] = set()
        cols = 0
        for r, row in enumerate(self.rows):
            c = 0
            for cell in row:
                while (r, c) in occupied:
                    c += 1
                for dr in range(max(1, cell.rowspan)):
                    for dc in range(max(1, cell.colspan)):
                        occupied.add((r + dr, c + dc))
                c += max(1, cell.colspan)
            cols = max(cols, c, *(cc + 1 for rr, cc in occupied if rr == r))
        cells = sum(len(row) for row in self.rows)
        merged = sum(1 for row in self.rows for x in row if x.rowspan > 1 or x.colspan > 1)
        return {
            "rows": len(self.rows),
            "cols": cols,
            "cells": cells,
            "merged_cells": merged,
            "nested": self.nested,
        }


class _TableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.max_depth = 0
        self.rows: list[list[Cell]] = []
        self.cell: Cell | None = None
        self.buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k: (v or "") for k, v in attrs}
        if tag == "table":
            self.depth += 1
            self.max_depth = max(self.max_depth, self.depth)
        elif self.depth == 1 and tag == "tr":
            self.rows.append([])
        elif self.depth == 1 and tag in ("td", "th"):
            if not self.rows:
                self.rows.append([])
            self.cell = Cell(tag, _int(a.get("rowspan")), _int(a.get("colspan")), "")
            self.buf = []
        elif tag == "br" and self.cell is not None:
            self.buf.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag == "table":
            self.depth -= 1
        elif self.depth == 1 and tag in ("td", "th") and self.cell is not None:
            self.cell.text = "".join(self.buf)
            self.rows[-1].append(self.cell)
            self.cell = None
        elif tag in ("td", "th", "tr", "p", "div") and self.cell is not None:
            self.buf.append(" ")

    def handle_data(self, data: str) -> None:
        if self.cell is not None:
            self.buf.append(data)


def _int(v: str | None) -> int:
    try:
        return max(1, int(v or 1))
    except ValueError:
        return 1


def parse_table(html: str) -> Table:
    p = _TableParser()
    p.feed(html or "")
    p.close()
    if p.cell is not None:  # 닫히지 않은 칸
        p.cell.text = "".join(p.buf)
        p.rows[-1].append(p.cell)
    return Table(p.rows, max(0, p.max_depth - 1))


# ───────────────────────────── 쪽 하나 ─────────────────────────────


@dataclass
class OutBlock:
    kind: str
    text: str  # 렌더 전 글(표는 "" — table 에)
    bbox: tuple[float, float, float, float]
    level: int | None = None
    continues_prev: bool = False
    line_ends: list[int] = field(default_factory=list)
    table: Table | None = None
    n_lines: int = 0  # 배정된 텍스트층 줄 수(여러 줄 블록 판정)
    last_space_after: bool = False


@dataclass
class PageOut:
    page: int
    blocks: list[OutBlock]
    parts: list[dict[str, Any]]
    flags: list[str] = field(default_factory=list)
    stats: Counter = field(default_factory=Counter)
    stripped_by_kind: Counter = field(default_factory=Counter)
    eojeol_after: float | None = None
    spacing_lost: bool = (
        False  # 쪽 텍스트층이 띄어쓰기 소실 기준에 걸림(한글 어절 ≥ min_words, 평균 > detect)
    )
    column_switches: int | None = None


def heading_depth(t: str, level: int | None) -> int:
    """§3.5.2 — doc_title → 1, paragraph_title 의 level L → min(L + 1, 3), level 이 없으면 2(방언 v1 깊이 3 상한)."""
    if t == "doc_title":
        return 1
    return 2 if level is None else max(1, min(level + 1, 3))


def _kind(t: str) -> str:
    return BODY_KIND.get(t, "other")


def merge_page(
    layer: PageLayer,
    epage: EnginePage | None,
    *,
    respace: str,
    detect_len: float,
    min_words: int,
    eojeol_fn: Any,
    layer_words: tuple[float | None, int] | None = None,
    unknown: Counter | None = None,
) -> PageOut:
    """쪽 하나 병합. epage = None 이면 엔진이 그 쪽 블록을 주지 않은 것(빈 쪽 등) — 글자는 모두 unplaced.
    eojeol_fn(text) → (평균 길이, 어절 수) — quality.eojeol_len(띄어쓰기 탐지·처리 뒤 검사).
    layer_words = 쪽 판정이 잰 보이는 텍스트층 어절 (평균, 수)(triage page_stats — 있으면 탐지에 그것을 씀, 한 자로 재게)."""
    view = normalize_layer(layer)
    blocks: list[EngineBlock] = list(epage.blocks) if epage is not None else []
    owner = assign_chars(view.chars, [tuple(b.bbox) for b in blocks])
    per_block: list[list[LChar]] = [[] for _ in blocks]
    unplaced: list[LChar] = []
    for c, k in zip(view.chars, owner, strict=True):
        (per_block[k] if k >= 0 else unplaced).append(c)
    out = PageOut(view.page, [], [])
    st = out.stats
    st.update({k: v for k, v in view.counts.items()})
    mean, nwords = layer_words if layer_words is not None else eojeol_fn(layer_text(view.chars))
    # 소실 쪽 판정(쪽 텍스트층 — 등급과 무관) · 재추출 대상(respace 값에 따라)
    out.spacing_lost = nwords >= min_words and mean is not None and mean > detect_len
    lost = respace == "always" or (respace == "auto" and out.spacing_lost)
    if out.spacing_lost:
        st["respace_detected"] += 1
    elif mean is not None and mean > detect_len:
        st["respace_below_min_tokens"] += 1  # 어절 수 하한 때문에 판정하지 않은 쪽(D2-0183 ⑬)
    respaced_any = False
    for blk, assigned in zip(blocks, per_block, strict=True):
        t = blk.type
        if t in PART_ROLE or t in FORMULA_TYPES or t in ("image", "chart"):
            role = PART_ROLE.get(t) or ("formula_text" if t in FORMULA_TYPES else "figure_text")
            if t in FORMULA_TYPES:
                st["formula_blocks"] += 1
            if role in ("formula_text", "figure_text"):
                # 엔진이 수식·그림 블록에 낸 글(LaTeX·그림 서술)은 본문에 쓰지 않음 — 「모델 글자 비율」 분모에만(판 1.6 ⑤)
                st["engine_chars_unused"] += sum(1 for c in (blk.content or "") if not _is_space(c))
                text = layer_text(assigned)
                if t in ("image", "chart"):
                    out.blocks.append(OutBlock("figure", "", tuple(blk.bbox), n_lines=0))
            else:
                al = align(blk.content or "", assigned)
                text = al.text
                st["engine_chars"] += al.engine_chars
                st["chars_stripped"] += al.stripped
                if al.stripped:
                    out.stripped_by_kind[role] += al.stripped
            if text:  # measure parts = 레코드 page_parts 항목 수(빈 글은 항목도 수도 없음 — ⑤)
                out.parts.append({"page": view.page, "role": role, "text": text})
                st[f"part_{role}"] += 1
            continue
        kind = _kind(t)
        if kind == "other" and unknown is not None:
            unknown[t] += 1
        if kind == "table" and not blk.html:
            # 표 블록에 HTML 이 없음(엔진이 표 구조를 주지 않음) — 구조 없는 표를 본문에 지어내지 않고, 배정된 텍스트층
            # 글자를 쪽 부속 unplaced 로 보내 잃지 않게 함(PD43). 수는 table_no_html·chars_unplaced 로
            st["table_no_html"] += 1
            if assigned:
                unplaced.extend(assigned)
            continue
        if kind == "table":
            tbl = parse_table(blk.html or "")
            _strip_table(tbl, assigned, st, out.stripped_by_kind)
            out.blocks.append(
                OutBlock(
                    "table",
                    "",
                    tuple(blk.bbox),
                    table=tbl,
                    continues_prev=bool(blk.continues_prev),
                    n_lines=len({c.line for c in assigned}),
                )
            )
            continue
        al = align(blk.content or "", assigned)
        st["engine_chars"] += al.engine_chars
        st["chars_stripped"] += al.stripped
        st["engine_spaces_removed"] += al.engine_spaces_removed
        if al.stripped:
            out.stripped_by_kind[kind] += al.stripped
        text, ends, last_sp = al.text, al.line_ends, al.last_space_after
        if lost and assigned:
            rs, rends = respaced_text(assigned, view.width_pt)
            if nonspace_units(rs) == nonspace_units(text):
                if rs != text:
                    respaced_any = True
                text, ends, last_sp = rs, rends, assigned[-1].space_after
            else:
                st["blocks_mismatch_kept"] += 1
        if not text and kind != "figure":
            st["empty_blocks_dropped"] += 1
            continue
        out.blocks.append(
            OutBlock(
                kind,
                text,
                tuple(blk.bbox),
                level=heading_depth(t, blk.level) if kind == "heading" else None,
                continues_prev=bool(blk.continues_prev),
                line_ends=ends,
                n_lines=len({c.line for c in assigned}),
                last_space_after=last_sp,
            )
        )
    if unplaced:
        unplaced.sort(
            key=lambda c: c.idx
        )  # 텍스트층 순서로(표 html 이 없어 옮긴 글자가 섞일 수 있음)
        out.parts.append({"page": view.page, "role": "unplaced", "text": layer_text(unplaced)})
        st["chars_unplaced"] += len(unplaced)
        st["part_unplaced"] += 1
    if respaced_any:
        out.flags.append("respaced")
    if out.spacing_lost or respace == "always":
        body = " ".join(b.text for b in out.blocks if b.kind in TEXT_KINDS)
        m2, n2 = eojeol_fn(body)
        out.eojeol_after = m2 if n2 else None  # 처리 뒤 출력 블록 글자열의 어절 평균(D2-0180 ③)
    return out


def _strip_table(tbl: Table, assigned: list[LChar], st: Counter, by_kind: Counter) -> None:
    """표 칸 글을 행 우선으로 이어 텍스트층에 맞추고, 칸 구조는 그대로 둔 채 맞지 않는 글자만 버림(§3.4.3).
    칸 안에서도 텍스트층 줄이 바뀌는 자리를 줄끝으로 기록하고 엔진 공백은 본문 블록과 같은 규칙으로(§3.4.4)."""
    cells = [c for row in tbl.rows for c in row]
    joined: list[str] = []
    owner: list[int] = []
    for n, c in enumerate(cells):
        for ch in unicodedata.normalize("NFC", c.text):
            joined.append(ch)
            owner.append(n)
        joined.append(" ")
        owner.append(n)
    al_units: list[str] = []
    al_owner: list[int] = []
    for k, ch in enumerate(joined):
        if _is_space(ch):
            continue
        for u in _units(ch):
            al_units.append(u)
            al_owner.append(k)
    b_units: list[str] = []
    b_owner: list[int] = []
    for t, lc in enumerate(assigned):
        for u in _units(lc.ch):
            b_units.append(u)
            b_owner.append(t)
    matched: dict[int, list[int]] = {}
    for i, j in lcs_pairs(al_units, b_units):
        matched.setdefault(al_owner[i], []).append(b_owner[j])
    need = Counter(al_owner)
    outs: list[tuple[list[str], list[int], list[int]]] = [([], [], []) for _ in cells]
    stripped = 0
    for k, ch in enumerate(joined):
        o, ln, ow = outs[owner[k]]
        if _is_space(ch):
            if o and o[-1] != " ":
                o.append(" ")
                ln.append(-1)
                ow.append(-1)
            continue
        st["engine_chars"] += 1
        got = matched.get(k)
        if got and len(got) == need[k]:
            o.append(ch)
            ln.append(assigned[got[0]].line)
            ow.append(got[0])
        else:
            stripped += 1
    for c, (o, ln, ow) in zip(cells, outs, strict=True):
        text, ends, removed, _ = _compose(o, ln, ow, assigned)
        c.text, c.line_ends = text, ends
        st["engine_spaces_removed"] += removed
    st["chars_stripped"] += stripped
    st["table_cells"] += len(cells)
    st["table_empty_cells"] += sum(1 for c in cells if not c.text)
    st["tables"] += 1
    if stripped:
        by_kind["table"] += stripped
