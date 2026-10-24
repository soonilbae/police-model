# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818, N806 — 모듈 한 글자 별칭(M·E·H·B·D·P)·계약 예외 이름(Fail·MapFail …)·검사 모음 변수(P·L)
"""DOCX·XLSX 판독기 — 표준 zipfile + expat(docs/tools/hwp2md.md §3.3·§4.2, D2-0173 ⑪). 외부 엔티티를 풀지 않음(표준 expat 기본).

DOCX: `word/document.xml` 본문 순서대로 문단(`w:p`)·표(`w:tbl` — gridSpan → colspan, vMerge → rowspan). `w:del` 안 글자는 옮기지 않고
`w:ins` 안은 옮김(변경 추적 반영본). 그림(`w:drawing`·`w:pict`)은 문단 뒤 자리 표시, 수식(`m:oMath`)·OLE(`w:object`)는 parts_dropped.
머리말·꼬리말(`word/header*.xml`·`footer*.xml`)·각주·미주(`footnotes.xml`·`endnotes.xml`)는 page_parts(page = null) — 각주 참조 자리는
그 참조가 든 문단의 끝(본문 builder 규칙과 같음).
XLSX: 통합 문서의 시트 순서 하나 = 쪽 하나(label = 시트 이름). 칸 값 = 저장된 값(`<v>`·인라인 문자열), 저장값 없는 수식 = 빈 칸 + 셈,
날짜 서식 칸만 ISO 8601. 쓰인 범위(값이 있는 칸과 병합의 경계 상자)를 표 하나로, 병합 = rowspan·colspan. 선언된 범위(dimension)는 믿지 않음(v1 G1).
"""

from __future__ import annotations

import datetime as dt
import io
import posixpath
import re
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from . import htmltable as H
from .body import Fig, Para, Part, Tbl

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
M_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PR = "{http://schemas.openxmlformats.org/package/2006/relationships}"
MAX_MEMBER_BYTES = 1 << 30  # zip 멤버 하나의 풀린 크기 상한(압축 폭탄 방어 — 도구 상수)


@dataclass
class Read:
    blocks: list[Any]
    dropped: Counter = field(default_factory=Counter)
    figures: int = 0
    tables_top: int = 0
    pages: int | None = None
    labels: list[str | None] | None = None
    quality: dict[str, Any] = field(default_factory=dict)


def _read(z: zipfile.ZipFile, name: str) -> bytes:
    info = z.getinfo(name)
    if info.file_size > MAX_MEMBER_BYTES:
        raise ValueError(f"zip 멤버 {name} 의 풀린 크기 {info.file_size} 가 상한을 넘음")
    return z.read(name)


def _xml(z: zipfile.ZipFile, name: str) -> ET.Element:
    return ET.fromstring(_read(z, name))  # noqa: S314 — expat: 외부 엔티티 풀지 않음, 증폭 방어(파이썬 3.12+)


# ── DOCX ─────────────────────────────────────────────────────────────────
class _Docx:
    def __init__(self, z: zipfile.ZipFile) -> None:
        self.z = z
        self.r = Read([])
        self.notes: dict[tuple[str, str], str] = {}
        for kind in ("footnote", "endnote"):
            name = f"word/{kind}s.xml"
            if name in z.namelist():
                root = _xml(z, name)
                for n in root.findall(W + kind):
                    if n.get(W + "type") in (
                        "separator",
                        "continuationSeparator",
                        "continuationNotice",
                    ):
                        continue
                    txt = "\n".join(
                        t for t in (self._ptext(p)[0] for p in n.iter(W + "p")) if t.strip()
                    )
                    self.notes[(kind, n.get(W + "id", ""))] = txt

    def _ptext(self, p: ET.Element) -> tuple[str, list[tuple[str, str, int]], int]:
        """(문단 글자, 참조한 각주·미주 [(종류, id, 자리)], 그림 수)."""
        out: list[str] = []
        refs: list[tuple[str, str, int]] = []  # (종류, id, 문단 원문 안 참조 자리)
        figs = 0

        def walk(el: ET.Element, deleted: bool) -> None:
            nonlocal figs
            for c in el:
                t = c.tag
                if t == W + "del":
                    walk(c, True)
                elif t == W + "t" and not deleted:
                    out.append(c.text or "")
                elif t == W + "tab" and not deleted:
                    out.append("\t")
                elif t in (W + "br", W + "cr") and not deleted:
                    out.append("\n")
                elif t == W + "footnoteReference":
                    refs.append(("footnote", c.get(W + "id", ""), len("".join(out))))
                elif t == W + "endnoteReference":
                    refs.append(("endnote", c.get(W + "id", ""), len("".join(out))))
                elif t in (W + "drawing", W + "pict"):
                    figs += 1
                elif t == W + "object":
                    self.r.dropped["ole"] += 1
                elif t in (M_NS + "oMath", M_NS + "oMathPara"):
                    self.r.dropped["equation"] += 1
                elif t == W + "delText":
                    continue
                else:
                    walk(c, deleted)

        walk(p, False)
        return "".join(out), refs, figs

    def body(self, els: list[ET.Element], out: list[Any]) -> None:
        for el in els:
            if el.tag == W + "p":
                txt, refs, figs = self._ptext(el)
                out.append(Para(txt))
                for _ in range(figs):
                    out.append(Fig())
                    self.r.figures += 1
                for k, i, off in refs:
                    if (k, i) in self.notes:
                        out.append(Part(k, self.notes[(k, i)], anchored=True, anchor_offset=off))
            elif el.tag == W + "tbl":
                out.append(Tbl(self.table(el)))
            elif el.tag == W + "sdt":
                c = el.find(W + "sdtContent")
                if c is not None:
                    self.body(list(c), out)
            elif el.tag in (W + "customXml", W + "ins"):
                self.body(list(el), out)

    def table(self, tbl: ET.Element) -> H.Grid:
        cells: list[H.Cell] = []
        open_v: dict[int, H.Cell] = {}
        rows = tbl.findall(W + "tr")
        ncols = 0
        for r, tr in enumerate(rows):
            col = 0
            for tc in tr.findall(W + "tc"):
                pr = tc.find(W + "tcPr")
                span = 1
                vm = None
                if pr is not None:
                    gs = pr.find(W + "gridSpan")
                    if gs is not None and (gs.get(W + "val") or "1").isdigit():
                        span = max(1, int(gs.get(W + "val") or "1"))
                    v = pr.find(W + "vMerge")
                    if v is not None:
                        vm = v.get(W + "val") or "continue"
                if vm == "continue" and col in open_v:
                    open_v[col].rowspan += 1
                else:
                    items: list[Any] = []
                    sub: list[Any] = []
                    self.body(list(tc), sub)
                    for b in sub:
                        if isinstance(b, Para):
                            items.append(b.text)
                        elif isinstance(b, Tbl):
                            items.append(b.grid)
                        elif isinstance(b, Fig):
                            items.append(H.Figure())
                        elif isinstance(b, Part) and b.text:
                            items.append(b.text)
                    cell = H.Cell(r, col, 1, span, False, items)
                    cells.append(cell)
                    for c in range(col, col + span):
                        open_v.pop(c, None)
                    if vm == "restart":
                        open_v[col] = cell
                col += span
            ncols = max(ncols, col)
        return H.Grid(len(rows), ncols, cells)


def read_docx(path: str) -> Read:
    with zipfile.ZipFile(path) as z:
        d = _Docx(z)
        root = _xml(z, "word/document.xml")
        body = root.find(W + "body")
        if body is None:
            raise ValueError("word/document.xml 에 w:body 가 없음")
        d.body(list(body), d.r.blocks)
        for name in sorted(
            n for n in z.namelist() if re.match(r"word/(header|footer)\d*\.xml$", n)
        ):
            role = "header" if "/header" in name else "footer"
            txt = "\n".join(
                t for t in (d._ptext(p)[0] for p in _xml(z, name).iter(W + "p")) if t.strip()
            )
            if txt:
                d.r.blocks.append(Part(role, txt))
        d.r.tables_top = sum(1 for b in d.r.blocks if isinstance(b, Tbl))
        return d.r


# ── XLSX ─────────────────────────────────────────────────────────────────
_BUILTIN_DATE = set(range(14, 23)) | {45, 46, 47}
_CELL = re.compile(r"^([A-Z]+)(\d+)$")


def _col(s: str) -> int:
    n = 0
    for ch in s:
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def _ref(r: str) -> tuple[int, int]:
    m = _CELL.match(r.replace("$", ""))
    if not m:
        raise ValueError(f"칸 주소를 읽지 못함: {r!r}")
    return int(m.group(2)) - 1, _col(m.group(1))


def _is_date_fmt(code: str) -> bool:
    s = re.sub(r'"[^"]*"|\\.|\[[^\]]*\]', "", code).lower()
    return "y" in s or "d" in s


def _serial_iso(v: str, date1904: bool) -> str:
    x = float(v)
    base = (
        dt.datetime(1904, 1, 1)
        if date1904
        else (dt.datetime(1899, 12, 31) if x < 60 else dt.datetime(1899, 12, 30))
    )
    t = base + dt.timedelta(days=x)
    if x < 1 and not date1904:
        return t.strftime("%H:%M:%S")
    return t.strftime("%Y-%m-%d") if x == int(x) else t.strftime("%Y-%m-%dT%H:%M:%S")


def _rels(z: zipfile.ZipFile, name: str) -> dict[str, str]:
    d, b = posixpath.split(name)
    rp = posixpath.join(d, "_rels", b + ".rels")
    if rp not in z.namelist():
        return {}
    out = {}
    for r in _xml(z, rp).findall(PR + "Relationship"):
        tgt = r.get("Target", "")
        out[r.get("Id", "")] = posixpath.normpath(
            tgt.lstrip("/") if tgt.startswith("/") else posixpath.join(d, tgt)
        )
    return out


def _sst(z: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in z.namelist():
        return []
    out = []
    for si in _xml(z, "xl/sharedStrings.xml").findall(S + "si"):
        out.append("".join(t.text or "" for t in si.iter(S + "t") if not _under_rph(si, t)))
    return out


def _under_rph(si: ET.Element, t: ET.Element) -> bool:
    return any(any(x is t for x in rph.iter(S + "t")) for rph in si.iter(S + "rPh"))


def _date_styles(z: zipfile.ZipFile) -> set[int]:
    if "xl/styles.xml" not in z.namelist():
        return set()
    root = _xml(z, "xl/styles.xml")
    custom = {
        int(n.get("numFmtId", "-1")): n.get("formatCode", "") for n in root.iter(S + "numFmt")
    }
    xfs = root.find(S + "cellXfs")
    out = set()
    for i, xf in enumerate(xfs.findall(S + "xf") if xfs is not None else []):
        fid = int(xf.get("numFmtId", "0"))
        if fid in _BUILTIN_DATE or (fid in custom and _is_date_fmt(custom[fid])):
            out.add(i)
    return out


def read_xlsx(path: str) -> Read:
    r = Read([])
    with zipfile.ZipFile(path) as z:
        wb = _xml(z, "xl/workbook.xml")
        pr = wb.find(S + "workbookPr")
        date1904 = pr is not None and pr.get("date1904") in ("1", "true")
        rels = _rels(z, "xl/workbook.xml")
        sst = _sst(z)
        dates = _date_styles(z)
        sheets = wb.find(S + "sheets")
        labels: list[str | None] = []
        q = Counter({"xlsx_empty_rows_dropped": 0, "xlsx_empty_cols_dropped": 0})
        for k, sh in enumerate(sheets.findall(S + "sheet") if sheets is not None else [], 1):
            labels.append(sh.get("name", ""))
            if sh.get("state", "visible") != "visible":
                q["hidden_sheets"] += 1
            target = rels.get(sh.get(R_NS + "id", ""))
            if target is None or target not in z.namelist():
                q["sheets_unreadable"] += 1
                r.blocks.append(_Page(k))
                continue
            grid = _sheet(z, target, sst, dates, date1904, q)
            r.blocks.append(_Page(k))
            if grid is not None:
                r.blocks.append(Tbl(grid, page=k))
        r.pages = len(labels)
        r.labels = labels
        r.tables_top = sum(1 for b in r.blocks if isinstance(b, Tbl))
        r.blocks = [b for b in r.blocks if not isinstance(b, _Page)]
        r.quality = dict(q)
    return r


@dataclass
class _Page:
    page: int


def _sheet(
    z: zipfile.ZipFile, name: str, sst: list[str], dates: set[int], date1904: bool, q: Counter
) -> H.Grid | None:
    vals: dict[tuple[int, int], str] = {}
    merges: list[tuple[int, int, int, int]] = []
    data = _read(z, name)
    for _ev, el in ET.iterparse(io.BytesIO(data)):  # noqa: S314
        tag = el.tag
        if tag == S + "c":
            ref = el.get("r")
            if ref is None:
                continue
            t = el.get("t", "n")
            v = el.find(S + "v")
            f = el.find(S + "f")
            val: str | None = None
            if t == "inlineStr":
                is_ = el.find(S + "is")
                val = "".join(x.text or "" for x in is_.iter(S + "t")) if is_ is not None else ""
            elif v is not None and v.text is not None:
                if t == "s":
                    i = int(v.text)
                    val = sst[i] if 0 <= i < len(sst) else ""
                elif t == "b":
                    val = "TRUE" if v.text.strip() == "1" else "FALSE"
                elif t in ("e", "str", "d"):
                    val = v.text
                else:
                    s = int(el.get("s", "0"))
                    try:
                        val = _serial_iso(v.text, date1904) if s in dates else v.text
                    except (ValueError, OverflowError):
                        val = v.text
            elif f is not None:
                q["formula_without_value"] += 1
            if val:
                vals[_ref(ref)] = val
            el.clear()
        elif tag == S + "row":
            if el.get("hidden") in ("1", "true"):
                q["hidden_rows"] += 1
            el.clear()
        elif tag == S + "col":
            if el.get("hidden") in ("1", "true"):
                q["hidden_cols"] += 1 + int(el.get("max", "1")) - int(el.get("min", "1"))
        elif tag == S + "mergeCell":
            a, _, b = (el.get("ref") or "").partition(":")
            if a and b:
                (r0, c0), (r1, c1) = _ref(a), _ref(b)
                merges.append((min(r0, r1), min(c0, c1), max(r0, r1), max(c0, c1)))
    if not vals:
        return None
    rs = [p[0] for p in vals] + [m[0] for m in merges] + [m[2] for m in merges]
    cs = [p[1] for p in vals] + [m[1] for m in merges] + [m[3] for m in merges]
    # 병합은 값이 있는 범위와 겹칠 때만 범위에 넣음(서식만 남은 먼 병합이 표를 키우지 않게)
    r0, c0 = min(p[0] for p in vals), min(p[1] for p in vals)
    r1, c1 = max(p[0] for p in vals), max(p[1] for p in vals)
    merges = [m for m in merges if not (m[2] < r0 or m[0] > r1 or m[3] < c0 or m[1] > c1)]
    if merges:
        r0, c0 = min([r0] + [m[0] for m in merges]), min([c0] + [m[1] for m in merges])
        r1, c1 = max([r1] + [m[2] for m in merges]), max([c1] + [m[3] for m in merges])
    del rs, cs
    covered: set[tuple[int, int]] = set()
    anchor: dict[tuple[int, int], tuple[int, int]] = {}
    for a, b, c, d in merges:
        anchor[(a, b)] = (c - a + 1, d - b + 1)
        for i in range(a, c + 1):
            for j in range(b, d + 1):
                if (i, j) != (a, b):
                    covered.add((i, j))
    # 격자 = 값 또는 병합 칸이 하나라도 있는 행·열만(빈 행·빈 열은 뺌 — 값은 하나도 버리지 않음, D2-0201 ②)
    used_rows = {p[0] for p in vals}
    used_cols = {p[1] for p in vals}
    for a, b, c, d in merges:
        used_rows.update(range(a, c + 1))
        used_cols.update(range(b, d + 1))
    rows_k, cols_k = sorted(used_rows), sorted(used_cols)
    nrows, ncols = len(rows_k), len(cols_k)
    if nrows * ncols > 5_000_000:
        raise ValueError(f"시트 쓰인 범위가 너무 큼({nrows}×{ncols})")
    q["xlsx_empty_rows_dropped"] += (r1 - r0 + 1) - nrows
    q["xlsx_empty_cols_dropped"] += (c1 - c0 + 1) - ncols
    ri = {r: k for k, r in enumerate(rows_k)}
    ci = {c: k for k, c in enumerate(cols_k)}
    cells = []
    for i in rows_k:
        for j in cols_k:
            if (i, j) in covered:
                continue
            rs_, cs_ = anchor.get((i, j), (1, 1))
            v = vals.get((i, j))
            cells.append(H.Cell(ri[i], ci[j], rs_, cs_, False, [v] if v else []))
    q["cells_with_value"] += len(vals)
    return H.Grid(nrows, ncols, cells)
