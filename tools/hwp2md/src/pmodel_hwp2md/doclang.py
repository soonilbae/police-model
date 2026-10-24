# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818, N806 — 모듈 한 글자 별칭(M·E·H·B·D·P)·계약 예외 이름(Fail·MapFail …)·검사 모음 변수(P·L)
"""rhwp 주 경로 A(docs/tools/hwp2md.md §4.3) — `export-doclang` XML → 블록 흐름, `dump-pages` 의 쪽별 문단 배치로 쪽을 나눔.

DocLang(rhwp v0.8.7 `src/doclang/writer`)의 꼴: 최상위 `<text>`·`<heading level>`·`<list>`(`<ldiv/>` 뒤 블록들)·`<table>`(OTSL 칸
`ched·fcel·ecel·lcel·ucel·xcel·nl`, 칸 내용은 칸 표지 뒤 블록)·`<picture><src/></picture>`·`<formula>`·`<footnote>`·`<page_header>`·
`<page_footer>`·`<page_break/>`·`<group>`(흐름 표지). 문단 글자의 강제 줄바꿈은 `\\n`, 탭은 공백(엔진이 바꿈). 각주 참조는 본문에 글자를
남기지 않음 → 참조 자리 = 그 각주 바로 앞 문단의 끝(엔진이 문단 글자 뒤에 개체를 붙임 — impl-notes).

쪽 맞추기: dump-pages 항목(문단 = (구역, 문단 번호) · 미리보기 40자, 표 = (구역, 문단, 개체))을 문서 순서로 놓고, DocLang 문단을
미리보기(공백 뺀 앞부분)로 차례로 맞춤. 문단이 쪽을 넘으면(partialParagraph) 넘어간 쪽의 export-text 첫 본문 줄로 글자 자리를 찾음.
맞추지 못하면 MapFail → 호출자가 page_basis none + flag pages_unmapped 로 다시 지음(본문은 온전).
"""

from __future__ import annotations

import difflib
import json
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from . import htmltable as H
from .body import Fig, Para, Part, Tbl, nonspace

TEXTLIKE = ("text", "heading")
TOKENS = ("ched", "fcel", "ecel", "lcel", "ucel", "xcel", "nl")
KEY_N = 12  # 문단 맞춤 열쇠 = 공백 뺀 앞 글자 수(dump-pages 미리보기는 원문 앞 40자)
PREVIEW_N = 20  # 넘어간 쪽 첫 줄 찾기 길이(공백 뺀 글자)


class MapFail(Exception):
    pass


@dataclass
class Parsed:
    blocks: list[Any]
    dropped: Counter = field(default_factory=Counter)
    pictures: int = 0  # 본문(표 칸 포함) 그림 — 자리 표시가 됨
    part_pictures: int = (
        0  # 머리말·꼬리말·각주 안 그림 — 본문 밖이라 자리 표시가 없음(parts_dropped 에 셈)
    )
    tables_top: int = 0


def _text(el: ET.Element) -> str:
    return "".join(el.itertext())


def parse(xml: bytes) -> Parsed:
    root = ET.fromstring(xml)  # noqa: S314 — 엔진(rhwp)이 쓴 XML. 엔티티 확장은 표준 expat 의 방어 안
    if root.tag != "doclang":
        raise ValueError(f"DocLang 뿌리 요소가 아님: {root.tag}")
    p = Parsed([])
    _blocks(list(root), p.blocks, p, top=True)
    p.tables_top = sum(1 for b in p.blocks if isinstance(b, Tbl))
    return p


def _blocks(els: list[ET.Element], out: list[Any], p: Parsed, *, top: bool) -> None:
    for el in els:
        tag = el.tag
        if tag in TEXTLIKE:
            out.append(
                Para(_text(el), heading=int(el.get("level", "1")) if tag == "heading" else None)
            )
        elif tag == "list":
            _blocks([c for c in el if c.tag != "ldiv"], out, p, top=top)
        elif tag == "table":
            out.append(Tbl(_table(el, p)))
        elif tag == "picture":
            p.pictures += 1
            out.append(Fig())
        elif tag == "formula":
            p.dropped["equation"] += 1
        elif tag in ("footnote", "page_header", "page_footer"):
            role = {"footnote": "footnote", "page_header": "header", "page_footer": "footer"}[tag]
            sub: list[Any] = []
            inner = Parsed(sub)
            _blocks(list(el), sub, inner, top=False)
            p.dropped.update(inner.dropped)
            p.part_pictures += inner.pictures + inner.part_pictures
            txt = "\n".join(_flat(b) for b in sub if _flat(b))
            out.append(Part(role, txt, anchored=role == "footnote"))
        elif tag in ("page_break", "group", "location", "custom"):
            continue
        else:
            p.dropped[f"other:{tag}"] += 1


def _flat(b: Any) -> str:
    if isinstance(b, Para):
        return b.text
    if isinstance(b, Tbl):
        return "\n".join(t for c in b.grid.cells for t in (_flat_item(i) for i in c.items) if t)
    return ""


def _flat_item(i: Any) -> str:
    if isinstance(i, str):
        return i
    if isinstance(i, H.Grid):
        return _flat(Tbl(i))
    return ""


def _table(el: ET.Element, p: Parsed) -> H.Grid:
    rows: list[list[tuple[str, list[Any]]]] = [[]]
    caption = None
    for c in el:
        if c.tag == "caption":
            caption = _text(c)
        elif c.tag == "location":
            continue
        elif c.tag == "nl":
            rows.append([])
        elif c.tag in TOKENS:
            rows[-1].append((c.tag, []))
        else:  # 칸 내용
            if not rows[-1]:
                raise ValueError("OTSL: 칸 표지 앞에 내용")
            sub: list[Any] = []
            _blocks([c], sub, p, top=False)
            items = rows[-1][-1][1]
            for b in sub:
                if isinstance(b, Para):
                    items.append(b.text)
                elif isinstance(b, Tbl):
                    items.append(b.grid)
                elif isinstance(b, Fig):
                    items.append(H.Figure())
                elif (
                    isinstance(b, Part) and b.text
                ):  # 칸 안 각주 등 — 글자는 칸에 둠(본문 밖으로 빼지 않음)
                    items.append(b.text)
    if rows and not rows[-1]:
        rows.pop()
    nrows = len(rows)
    ncols = max((len(r) for r in rows), default=0)
    tok = [[r[c][0] if c < len(r) else "ecel" for c in range(ncols)] for r in rows]
    cells: list[H.Cell] = []
    for r, row in enumerate(rows):
        for c, (t, items) in enumerate(row):
            if t not in ("ched", "fcel", "ecel"):
                continue
            cs = 1
            while c + cs < ncols and tok[r][c + cs] == "lcel":
                cs += 1
            rs = 1
            while r + rs < nrows and tok[r + rs][c] in ("ucel", "xcel"):
                rs += 1
            cells.append(H.Cell(r, c, rs, cs, t == "ched", items))
    return H.Grid(nrows, ncols, cells, caption=caption)


# ── 쪽 맞추기 ────────────────────────────────────────────────────────────
@dataclass
class Layout:
    pages: int
    paras: list[dict[str, Any]]  # 문서 순서: {key, preview, parts: [(page, startLine)]}
    tables: list[dict[str, Any]]  # 문서 순서: {key, page}


def multi_page_tables(lay: Layout) -> int:
    """엔진 조판에서 둘 이상의 쪽에 걸친 최상위 표 수(partialTable 이 여러 쪽에 나옴 — measure hwp2md.tables.multi_page_tables)."""
    return sum(1 for t in lay.tables if len(t["pages"]) > 1)


def layout_of(dump: dict[str, Any]) -> Layout:
    paras: dict[tuple[int, int], dict[str, Any]] = {}
    tables: dict[tuple[int, int, int], dict[str, Any]] = {}
    for pg in dump.get("pages", []):
        page = int(pg["pageIndex"]) + 1
        sec = int(pg.get("section", 0))
        for col in pg.get("columns", []):
            for it in col.get("items", []):
                if it.get("isEndnote"):
                    continue
                k = it.get("kind")
                pi = int(it.get("paraIndex", -1))
                if k in ("fullParagraph", "partialParagraph"):
                    e = paras.setdefault((sec, pi), {"key": (sec, pi), "preview": "", "parts": []})
                    if k == "fullParagraph":
                        e["preview"] = it.get("textPreview") or ""
                    e["parts"].append((page, int(it.get("startLine", 0))))
                elif k in ("table", "partialTable"):
                    tables.setdefault(
                        (sec, pi, int(it.get("controlIndex", 0))),
                        {"key": (sec, pi), "page": page, "pages": set()},
                    )["pages"].add(page)
        for ex in pg.get("extras", []) or []:
            pi = int(ex.get("paraIndex", -1))
            e = paras.setdefault((sec, pi), {"key": (sec, pi), "preview": "", "parts": []})
            e["preview"] = e["preview"] or ex.get("textPreview") or ""
            e["parts"].append((page, 0))
    return Layout(
        int(dump.get("pageCount", 0)),
        [paras[k] for k in sorted(paras)],
        [tables[k] for k in sorted(tables)],
    )


def assign_pages(blocks: list[Any], lay: Layout, page_texts: list[str] | None) -> bool:
    """블록에 쪽을 매김(제자리). 문단 안 쪽 바뀜이 있는데 page_texts(export-text 쪽 글자)가 없으면 False(호출자가 받아 다시 부름).

    1차: DocLang 문단 ↔ 엔진 문단 — 공백 뺀 앞 KEY_N 글자를 열쇠로 한 차례 맞춤(difflib, 건너뛴 자리는 맞추지 않음). 맞춘 문단은 엔진 주소를 가짐.
    2차: 표 — 맞춘 문단 주소 k1 다음·k2 앞(엔진이 문단 글자 뒤에 그 문단의 개체를 붙임)의 엔진 표와 차례로. 남는 DocLang 표(글상자 안 표 등)는
    앞 블록의 쪽. 그 밖 블록(그림·각주·맞추지 못한 글)은 앞 블록의 쪽. 쪽이 거꾸로 가거나 엔진 문단·표가 남으면 MapFail.
    """
    # 맞출 엔진 문단: 미리보기가 있는 것 + 쪽을 넘어 미리보기가 없는 것(dump-pages 는 partialParagraph 에 미리보기를 주지 않음 —
    # 앞뒤 맞춘 문단 사이의 빈자리에 하나씩 남을 때만 짝지음, 넘어간 쪽 글자로 확인 — _split_at 이 못 찾으면 MapFail)
    cands = [
        e for e in lay.paras if nonspace(e["preview"]) or len({pg for pg, _ in e["parts"]}) > 1
    ]
    paras = [b for b in blocks if isinstance(b, Para)]
    dk = [nonspace(b.text)[:KEY_N] or "\x00empty" for b in paras]
    ck = [nonspace(e["preview"])[:KEY_N] or f"\x00wild{i}" for i, e in enumerate(cands)]
    pairs: list[tuple[int, int]] = []
    sm = difflib.SequenceMatcher(None, dk, ck, autojunk=False)
    prev_d = prev_c = 0
    for m in sm.get_matching_blocks():
        gap_d, gap_c = list(range(prev_d, m.a)), list(range(prev_c, m.b))
        wild = [j for j in gap_c if not nonspace(cands[j]["preview"])]
        if len(wild) == 1 and len(gap_c) == 1 and gap_d:
            real = [i for i in gap_d if nonspace(paras[i].text)]
            if len(real) == 1:
                pairs.append((real[0], wild[0]))
        pairs += [(m.a + k, m.b + k) for k in range(m.size)]
        prev_d, prev_c = m.a + m.size, m.b + m.size
    matched = len(pairs)
    need_text = False
    for i, j in pairs:
        b, e = paras[i], cands[j]
        b.key = e["key"]
        pages = sorted({pg for pg, _ in e["parts"]})
        b.page = pages[0]
        if len(pages) > 1:
            if page_texts is None:
                need_text = True
            else:
                b.splits = [(_split_at(b.text, page_texts[pg - 1]), pg) for pg in pages[1:]]
    if matched != len(cands):
        raise MapFail(f"엔진 문단 {len(cands)}개 중 {matched}개만 맞춤")
    last_page = {cands[j]["key"]: max(pg for pg, _ in cands[j]["parts"]) for _, j in pairs}
    keys = [b.key for b in blocks if isinstance(b, Para) and b.key is not None]
    ti = used = seen = 0
    lo: tuple[int, int] = (-1, -1)
    cur = 1
    for b in blocks:
        if isinstance(b, Para) and b.key is not None:
            if b.page < cur:
                raise MapFail("문단의 쪽이 거꾸로")
            seen += 1
            lo = b.key
            cur = last_page[b.key]
            continue
        if isinstance(b, Tbl):
            hi = keys[seen] if seen < len(keys) else (1 << 30, 0)
            if ti < len(lay.tables) and lay.tables[ti]["key"] < lo:
                raise MapFail("엔진 표를 차례대로 맞추지 못함")
            if ti < len(lay.tables) and lo <= lay.tables[ti]["key"] < hi:
                pg = lay.tables[ti]["page"]
                if pg < cur:
                    raise MapFail("표의 쪽이 거꾸로")
                b.page = cur = pg
                ti += 1
                used += 1
                continue
        if isinstance(b, Part) and b.role in ("header", "footer"):
            b.page = None  # DocLang 은 머리말·꼬리말을 구역 첫머리에 한 번만 줌 — 걸린 쪽을 모름(§4.3: page = null)
        else:
            b.page = cur
    if used != len(lay.tables):
        raise MapFail(f"엔진 표 {len(lay.tables)}개 중 {used}개만 맞춤")
    return not need_text


def _split_at(text: str, page_text: str) -> int:
    """넘어간 쪽 글자의 첫 본문 줄이 문단 안 어디서 시작하는지(원문 글자 위치). 찾지 못하면 MapFail."""
    ns_idx = [i for i, c in enumerate(text) if not c.isspace()]
    ns = "".join(text[i] for i in ns_idx)
    for line in page_text.split("\n"):
        ln = nonspace(line)
        if not ln:
            continue
        k = ns.find(ln[:PREVIEW_N], 1)
        if k > 0:
            return ns_idx[k]
    raise MapFail("넘어간 쪽에서 문단의 이어진 글자를 찾지 못함")


def page_texts_of(export_text: dict[str, Any]) -> list[str]:
    return [
        p.get("text", "")
        for p in sorted(export_text.get("pages", []), key=lambda p: p.get("page", 0))
    ]


def loads(b: bytes) -> dict[str, Any]:
    return json.loads(b.decode("utf-8"))
