# SPDX-License-Identifier: Apache-2.0
"""쪽 정보 — 분류에만 쓰고 지운다(위생 0, docs/tools/prep.md §17.5.1). 판정자는 변환이 적은 쪽 정보뿐(`page_map`·`blocks`·`page_parts`).

쪽 역할(규칙 판 `roles-1`, 위에서부터 처음 맞는 것): blank → toc → references(블록 수 절반) → cover(책 원천만) → body.
400·절반은 이 규칙 판의 상수(설정에 두지 않는 세부 구현값 — D2-0049). 표시할 역할(`page_roles_mark`) 밖은 `body` 로 적는다.
걷기: ① 쪽·그림 표식(+ 뒤 줄바꿈 하나) ② `page_parts` 의 header·footer·page_number 글과 같은 본문 줄 ③ 쪽 경계의 쪽 번호 줄(쪽 안쪽 숫자 줄은 둠)
④ `continues_prev` 블록을 앞 블록과 공백 1칸으로 이음(표 블록은 이음 대상이 아님). 부속(`page_parts`)은 학습 글에 넣지 않고 글자 수만 셈.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from .buf import Buf
from .hygiene import PAGE_NUMBER_LINE

ROLES_RULE = "roles-1"
COVER_MAX_CHARS = 400
PAGE_MARKER = re.compile(r'<!-- page: (\d+)(?: label="(?:[^"\\]|\\.)*")? -->\n?')
FIGURE_MARKER = re.compile(r"<!-- figure: \d+ -->\n?")
_TAGS = re.compile(r"</?(?:table|thead|tbody|tfoot|tr|td|th|caption|colgroup|col|br)\b[^>]*>", re.I)
PART_LINE_ROLES = ("header", "footer", "page_number")


@dataclass
class PageRow:
    page: int
    label: str | None
    flags: list[str]
    role: str


@dataclass
class MdInfo:
    pages: list[PageRow] = field(default_factory=list)
    part_lines: frozenset[str] = frozenset()
    page_basis: str = "none"
    counters: Counter[str] = field(default_factory=Counter)


def _hangul(c: str) -> bool:
    return "가" <= c <= "힣"


def classify_pages(rec: dict[str, Any], *, book: bool, near_empty: int) -> list[str]:
    """쪽마다 계산한 역할(표시 여부를 거르기 전) — 쪽 지도 순서."""
    md: str = rec["md"]
    blocks: list[dict[str, Any]] = rec.get("blocks") or []
    by_page: dict[int, list[str]] = {}
    for b in blocks:
        by_page.setdefault(int(b.get("page") or 0), []).append(str(b.get("kind")))
    out = []
    for pm in rec.get("page_map") or []:
        seg = md[pm["start_char"] : pm["end_char"]]
        seg = _TAGS.sub("", FIGURE_MARKER.sub("", seg))
        chars = len("".join(seg.split()))
        kinds = by_page.get(int(pm["page"]), [])
        n_ref = sum(1 for k in kinds if k == "reference")
        if chars < near_empty:
            role = "blank"
        elif "toc" in kinds:
            role = "toc"
        elif n_ref >= 1 and n_ref * 2 >= len(kinds):
            role = "references"
        elif book and int(pm["page"]) == 1 and pm.get("label") is None and chars < COVER_MAX_CHARS:
            role = "cover"
        else:
            role = "body"
        out.append(role)
    return out


def build(
    rec: dict[str, Any], *, book: bool, near_empty: int, roles_mark: list[str]
) -> tuple[Buf, MdInfo]:
    """md 레코드 → 쪽 표식·부속·쪽 번호 줄을 걷고 이은 본문(`Buf` — 쪽 시작 닻 `page`)과 쪽 정보."""
    md: str = rec["md"]
    info = MdInfo(page_basis=str(rec.get("page_basis") or "none"))
    pm_list: list[dict[str, Any]] = rec.get("page_map") or []
    roles = classify_pages(rec, book=book, near_empty=near_empty) if pm_list else []
    for pm, role in zip(pm_list, roles, strict=True):
        final = role if role in roles_mark else "body"
        info.pages.append(
            PageRow(int(pm["page"]), pm.get("label"), list(pm.get("flags") or []), final)
        )
        info.counters[f"page_roles.{final}"] += 1
    buf = Buf(md)
    for k, pm in enumerate(pm_list):
        buf.marks.append([int(pm["start_char"]), "page", k, 0])
    for b in rec.get("blocks") or []:
        if b.get("continues_prev"):
            buf.marks.append([int(b["start_char"]), "cont", None, 0])
    # ① 쪽·그림 표식
    edits = []
    for rx, key in ((PAGE_MARKER, "page_markers"), (FIGURE_MARKER, "figure_markers")):
        for m in rx.finditer(md):
            edits.append((m.start(), m.end(), ""))
            info.counters[f"removed_lines.{key}"] += 1
            info.counters[f"removed_chars.{key}"] += m.end() - m.start()
    edits.sort()
    buf.apply(edits)
    # ② 부속과 같은 본문 줄
    part_lines: set[str] = set()
    for p in rec.get("page_parts") or []:
        txt = str(p.get("text") or "")
        role = str(p.get("role"))
        info.counters[f"parts_unused.{role}"] += len("".join(txt.split()))
        if role in PART_LINE_ROLES:
            whole = " ".join(txt.split())
            if whole:
                part_lines.add(whole)
            for ln in txt.split("\n"):
                one = " ".join(ln.split())
                if one:
                    part_lines.add(one)
    info.part_lines = frozenset(part_lines)
    if part_lines:
        edits = []
        pos = 0
        for ln in buf.text.split("\n"):
            end = pos + len(ln)
            if " ".join(ln.split()) in part_lines:
                edits.append((pos, min(end + 1, len(buf.text)), ""))
                info.counters["removed_lines.page_parts_lines"] += 1
                info.counters["removed_chars.page_parts_lines"] += len(ln)
            pos = end + 1
        buf.apply(edits)
    # ③ 쪽 경계의 쪽 번호 줄
    pts = [m[0] for m in buf.marks if m[1] == "page"]
    if pts:
        order = sorted(range(len(pts)), key=lambda i: pts[i])
        bounds = [pts[i] for i in order] + [len(buf.text)]
        text = buf.text
        edits = []
        taken: set[int] = set()
        for a, b in zip(bounds, bounds[1:], strict=False):
            if b <= a:
                continue
            lines = _lines(text, a, b)
            nz = [x for x in lines if x[2].strip()]
            for s, e, ln in (nz[0], nz[-1]) if nz else ():
                if s in taken or not PAGE_NUMBER_LINE.match(ln.strip()):
                    continue
                taken.add(s)
                edits.append((s, min(e + 1, b), ""))
                info.counters["removed_lines.edge_page_number_lines"] += 1
                info.counters["removed_chars.edge_page_number_lines"] += len(ln)
        edits.sort()
        buf.apply(edits)
    # ④ 쪽 경계 이음
    text = buf.text
    conts = sorted({m[0] for m in buf.marks if m[1] == "cont"})
    edits = []
    for p in conts:
        g = p
        while g > 0 and text[g - 1].isspace():
            g -= 1
        if g == 0 or p >= len(text):
            continue
        if text[p : p + 6].lower() == "<table" or text[:g].endswith("</table>"):
            continue
        info.counters["joins.continues_prev"] += 1
        if _hangul(text[g - 1]) and _hangul(text[p]):
            info.counters["joins.hangul_hangul"] += 1
        if text[g:p] != " ":
            edits.append((g, p, " "))
    buf.apply(edits)
    return buf, info


def _lines(text: str, a: int, b: int) -> list[tuple[int, int, str]]:
    out = []
    pos = a
    for ln in text[a:b].split("\n"):
        out.append((pos, pos + len(ln), ln))
        pos += len(ln) + 1
    return out


def page_spans(buf: Buf, info: MdInfo) -> list[dict[str, Any]]:
    """쪽마다 {page, label, start, end, page_role} — 정제 뒤 본문 좌표(코드포인트)."""
    pts = {m[2]: m[0] for m in buf.marks if m[1] == "page"}
    n = len(buf.text)
    out = []
    starts = [min(pts.get(k, 0), n) for k in range(len(info.pages))]
    for k, row in enumerate(info.pages):
        s = starts[k]
        e = starts[k + 1] if k + 1 < len(starts) else n
        out.append(
            {
                "page": row.page,
                "label": row.label,
                "start": s,
                "end": max(s, e),
                "page_role": row.role,
            }
        )
    return out
