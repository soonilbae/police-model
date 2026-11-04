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
from pathlib import Path
from typing import Any

from .buf import Buf
from .hygiene import PAGE_NUMBER_LINE
from .pagejoin import load_dictionary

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
    rec: dict[str, Any],
    *,
    book: bool,
    near_empty: int,
    roles_mark: list[str],
    figure_policy: Any = None,
    page_join: Any = None,
    dictionary: Any = None,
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
    if figure_policy is not None:
        for a, b, kind in figure_spans(rec, figure_policy):
            buf.add_span("figure_excluded", a, b)
            info.counters[f"figures_marked.{kind}"] += 1
    for k, pm in enumerate(pm_list):
        buf.marks.append([int(pm["start_char"]), "page", k, 0])
    blocks = rec.get("blocks") or []
    for i, b in enumerate(blocks):
        if (
            b.get("continues_prev")
            and b.get("kind") not in ("table", "figure", "caption")
            and (i == 0 or blocks[i - 1].get("kind") not in ("table", "figure"))
        ):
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
        separator = " "
        if _hangul(text[g - 1]) and _hangul(text[p]):
            info.counters["joins.hangul_hangul"] += 1
            if page_join is not None:
                if dictionary is None:
                    dictionary = load_dictionary(
                        page_join.dictionary, Path(__file__).resolve().parents[4]
                    )
                left = re.search(r"[가-힣]+$", text[:g])
                right = re.match(r"[가-힣]+", text[p:])
                if (
                    left
                    and right
                    and dictionary.should_join(left.group(), right.group(), page_join)
                ):
                    separator = ""
                    info.counters["joins.dictionary_join"] += 1
                else:
                    info.counters["joins.dictionary_space"] += 1
        if text[g:p] != separator:
            edits.append((g, p, separator))
    buf.apply(edits)
    return buf, info


def figure_spans(rec: dict[str, Any], policy: Any) -> list[tuple[int, int, str]]:
    """변환 그림/블록과 명시적 이름표만. 표 캡션과 본문의 그림 참조는 남긴다."""
    text = rec["md"]
    blocks = rec.get("blocks") or []
    out = set()
    figures = [b for b in blocks if b.get("kind") == "figure"] + list(rec.get("figures") or [])
    for b in figures:
        a, e = int(b["start_char"]), int(b["end_char"])
        if 0 <= a < e <= len(text):
            out.add((a, e, "figure"))
    if not figures:
        return sorted(out)
    pattern = re.compile(policy.caption_pattern)
    for i, b in enumerate(blocks):
        if b.get("kind") != "caption":
            continue
        a, e = int(b["start_char"]), int(b["end_char"])
        seg = text[a:e].strip()
        if re.match(r"^[\s#<〈\[]*표\s*\d", seg):
            continue
        neighbours = [blocks[j] for j in (i - 1, i + 1) if 0 <= j < len(blocks)]
        adjacent = any(
            n.get("kind") == "figure" and n.get("page") == b.get("page") for n in neighbours
        )
        if pattern.match(seg) or adjacent:
            out.add((a, e, "caption"))
    # blocks 없는 한글 변환도 figures 좌표와 같은 쪽에 있는 명시적 그림 이름표는 표시한다.
    pos = 0
    for line in text.splitlines(keepends=True):
        a, e = pos, pos + len(line.rstrip("\r\n"))
        pos += len(line)
        if not (0 < e - a <= policy.max_caption_chars and pattern.match(line.strip())):
            continue
        page = next(
            (
                p.get("page")
                for p in rec.get("page_map") or []
                if p["start_char"] <= a < p["end_char"]
            ),
            None,
        )
        if any(f.get("page") == page for f in figures):
            out.add((a, e, "caption_line"))
    return sorted(out)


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
