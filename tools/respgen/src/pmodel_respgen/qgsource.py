# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, C901, PLR0911, PLR0912 — 모듈 한 글자 별칭(G·P·QK), 원천 행마다 갈래가 많은 한 함수(계약 표를 한눈에)
"""판 3 출처 특정 `qg-gen-3`(respgen.md §35.32) — 원천별 출처 표지 재료 `source_mark_of`(src-mark-1) · 인용 판례 찾기 `cite-scope-1` ·
정답이 속한 조 `art-of-span-1` · 코드 검사 `qg.source_specific`(청크 메타 값 결정론 대조).

판 1·판 2 run 은 이 모듈을 부르지 않는다(§35.29 — 판 1·판 2 산출 바이트 보존). 결과 꼴:
- `Material` — 그 자리(사실 × 꼴)의 원천 행·재료(지시문 출처 표지와 검사가 같은 재료를 씀)
- `source_specific(material, main)` → (pass | fail | skip, 경로 | None, 건너뜀 까닭 | None)
  · 경로(설계 리뷰 063622Z ① — 시범 보고에서 경로별로 셈): case_no(판례 사건번호 직접 일치) · date_only(사건번호 없이 선고일만 일치) ·
    name_article(법령·규칙 이름 + 정답이 속한 조) · name_only(조 재료 없음 — 이름만) · annex(이름 + 별표 번호·제목) ·
    paper_title(논문 제목) · paper_main_title(부제 앞 주제목) · cite_sentence(근거 문장 안 인용 판례) · cite_inherited(앞쪽 가장 가까운 인용 승계)
  · 건너뜀 까닭: no_material(요구는 있으나 재료 없음 — 판례 사건번호·선고일 둘 다 없음 · KCI 제목·인용 둘 다 없음 · 법령·규칙 이름 없음) ·
    not_required(그 원천에 요구 없음 — 인용 판례가 없는 매뉴얼·교재 등)
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from . import qgforms as G
from . import qgkey as QK
from . import qgplan as P

CHECK_ID = "qg.source_specific"
PATHS = (
    "case_no",
    "date_only",
    "name_article",
    "name_only",
    "annex",
    "paper_title",
    "paper_main_title",
    "cite_sentence",
    "cite_inherited",
)
SKIPS = ("no_material", "not_required")

#: 대조 정규화에서 지우는 글자(§35.32 ④ — 공백·`·`·`ㆍ`)
_DROP = re.compile(r"[\s·ㆍ]")
#: 사건번호 꼴(§35.32 ③ ⓑ — `\d{2,4}` + 사건 부호 닫힌 목록 + `\d{1,7}` · 긴 부호부터)
_CODES = "|".join(sorted(G.QG_CASE_CODES_V1, key=lambda c: (-len(c), c)))
CASE_RE = re.compile(rf"(?<!\d)(\d{{2,4}})\s?({_CODES})\s?(\d{{1,7}})(?!\d)")
#: 인용 앞의 법원 이름(같은 줄 · 사건번호 앞 40자 안)
COURT_RE = re.compile(
    r"(대법원|헌법재판소|[가-힣]{2,}(?:고등|지방|가정|행정|특허|회생)법원(?:\s?[가-힣]{1,6}지원)?)"
)
#: 인용 승계를 끊는 제목 줄(§35.32 ③ ⓑ — `#`·`##` 제목 줄)
_HEAD12 = re.compile(r"(?m)^#{1,2}\s")
#: 조 머리 줄(md 렌더 — 「## 제N조(…)」 「## 제N조의M」) · 조 표기
_ART_HEAD = re.compile(r"(?m)^#{1,6}\s*제\s?(\d+)\s?조(?:\s?의\s?(\d+))?")
_ART_ANY = re.compile(r"제\s?(\d+)\s?조(?:\s?의\s?(\d+))?")
#: 행정규칙명 앞 괄호 부기 「(경찰청) 」
_PAREN_HEAD = re.compile(r"^\([^)]*\)\s*")
#: 논문 부제 나눔(§35.32 ④ — `-`·`:`·`―` 앞 6자 이상)
_SUBTITLE = re.compile(r"[-:―]")


def norm(s: Any) -> str:
    """대조 정규화(§35.32 ④) — str() · NFC · 공백·`·`·`ㆍ` 지움."""
    return _DROP.sub("", unicodedata.normalize("NFC", str(s)))


def _val(m: Mapping[str, Any], *keys: str) -> str | None:
    """메타 값 — str() 뒤 정규화 전 글. 문자열 "None"·빈 값은 없음."""
    for k in keys:
        v = m.get(k)
        if v is None:
            continue
        s = unicodedata.normalize("NFC", str(v)).strip()
        if s and s != "None":
            return s
    return None


@dataclass(frozen=True)
class Cite:
    """인용 판례 하나(cite-scope-1)."""

    case_no: str  # 공백 없는 사건번호(예 2006도1234)
    court: str | None
    inherited: bool  # 근거 문장 밖(앞쪽 가장 가까운 인용 승계)


@dataclass(frozen=True)
class Material:
    """자리 하나의 출처 표지 재료(src-mark-1). row = QG_SOURCE_MARKS_V1 의 행."""

    row: str
    court: str | None = None
    case_no: str | None = None
    date: tuple[int, int, int] | None = None
    verdict_kind: str | None = None
    names: tuple[str, ...] = ()
    article: str | None = None  # 조 토큰(공백 없음 — 제3조 · 제3조의2) · 법령·규칙 행만
    article_found: bool = False
    annex_no: int | None = None
    annex_title: str | None = None
    title: str | None = None
    main_title: str | None = None
    authors: tuple[str, ...] = ()
    cite: Cite | None = None
    extra: dict[str, Any] = field(default_factory=dict)


def _meta(ch: P.Chunk) -> Mapping[str, Any]:
    return ch.row.get("metadata") or {}


def _src(ch: P.Chunk) -> Mapping[str, Any]:
    s = _meta(ch).get("src")
    return s if isinstance(s, Mapping) else {}


def row_of(ch: P.Chunk) -> str:
    """원천 행 — doc_kind(precedent · law_main · admrul_main · *_annex) → KCI(source kci · 문서 id 경로 /kci/) → 그 밖은 인용 판례 행."""
    kind = str(_meta(ch).get("doc_kind") or "")
    if kind == "precedent":
        return "precedent"
    if kind.endswith("_annex"):
        return "annex"
    if kind == "law_main":
        return "law"
    if kind == "admrul_main":
        return "admrule"
    if ch.source == "kci" or "/kci/" in ch.doc_id:
        return "kci"
    return "cited_case"


def parse_date(v: Any) -> tuple[int, int, int] | None:
    """선고일자(8자리 — 숫자형·문자열 섞임 · "None" 은 없음) → (년, 월, 일)."""
    if v is None:
        return None
    s = str(v).strip()
    if not re.fullmatch(r"\d{8}", s):
        return None
    y, m, d = int(s[:4]), int(s[4:6]), int(s[6:])
    if not (1 <= m <= 12 and 1 <= d <= 31):
        return None
    return (y, m, d)


def date_text(d: tuple[int, int, int]) -> str:
    """선고일 표기(§35.32 ③ ⓐ — `YYYY. M. D.` 한 꼴)."""
    return f"{d[0]}. {d[1]}. {d[2]}."


def date_in(q: str, d: tuple[int, int, int]) -> bool:
    """질문(정규화 뒤)에 `YYYY[.년]0?M[.월]0?D` 꼴(§35.32 ④)."""
    return bool(re.search(rf"{d[0]}[.년]0?{d[1]}[.월]0?{d[2]}(?!\d)", q))


def article_token(m: re.Match[str]) -> str:
    return f"제{m.group(1)}조" + (f"의{m.group(2)}" if m.group(2) else "")


def article_tokens(q: str) -> set[str]:
    """질문의 조 토큰 집합(정규화 뒤 — 제3조제1항 → 제3조)."""
    return {article_token(m) for m in _ART_ANY.finditer(q)}


def art_of_span(text: str, pos: int) -> str | None:
    """art-of-span-1(§35.32 ③ ⓒ) — 정답 시작 앞쪽으로 가장 가까운 조 머리 줄 · 없으면 조각 안 조 표기가 하나뿐일 때 그것 · 그 밖은 없음."""
    heads = [m for m in _ART_HEAD.finditer(text) if m.start() < pos]
    if heads:
        return article_token(heads[-1])
    toks = {article_token(m) for m in _ART_ANY.finditer(text)}
    return next(iter(toks)) if len(toks) == 1 else None


def _court_before(text: str, at: int) -> str | None:
    line0 = text.rfind("\n", 0, at) + 1
    win = text[max(line0, at - 40) : at]
    ms = list(COURT_RE.finditer(win))
    return _DROP.sub("", ms[-1].group(1)) if ms else None


def _cite(text: str, m: re.Match[str], inherited: bool) -> Cite:
    return Cite(f"{m.group(1)}{m.group(2)}{m.group(3)}", _court_before(text, m.start()), inherited)


def cite_scope(text: str, sent: tuple[int, int], pos: int) -> Cite | None:
    """cite-scope-1(§35.32 ③ ⓑ) — 근거 문장 안의 사건번호(정답 앞쪽 가장 가까운 것, 없으면 문장 안 첫 것) → 없으면 같은 조각에서
    근거 문장 앞쪽으로 가장 가까운 인용(그 사이에 `#`·`##` 제목 줄이 끼면 무효)."""
    s0, s1 = sent
    inside = [m for m in CASE_RE.finditer(text, s0, s1) if m.end() <= s1]
    if inside:
        before = [m for m in inside if m.start() < pos]
        return _cite(text, (before[-1] if before else inside[0]), False)
    prev = [m for m in CASE_RE.finditer(text, 0, s0) if m.end() <= s0]
    if not prev:
        return None
    m = prev[-1]
    if _HEAD12.search(text, m.end(), s0):
        return None
    return _cite(text, m, True)


def doc_head_of(ch: P.Chunk) -> Mapping[str, Any] | None:
    dh = _meta(ch).get("doc_head")
    return dh if isinstance(dh, Mapping) and dh.get("rule") == G.DOCHEAD_RULE else None


def main_title_of(title: str) -> str | None:
    """부제 앞 주제목 — `-`·`:`·`―` 앞이 6자 이상일 때만."""
    m = _SUBTITLE.search(title)
    if m is None:
        return None
    head = title[: m.start()].strip()
    return head if len(head) >= 6 else None


def material_of(sl: QK.Slot) -> Material:
    """src-mark-1 — 자리의 원천 행과 재료(사실 종류와 무관 · §35.32 ③)."""
    ch = sl.chunk
    row = row_of(ch)
    src = _src(ch)
    text = ch.text
    pos = sl.answer[0] if sl.answer is not None else sl.sentence[0]
    if row == "precedent":
        return Material(row, court=_val(src, "법원명"), case_no=_val(src, "사건번호"), date=parse_date(_val(src, "선고일자")),
                        verdict_kind=_val(src, "판결유형"), extra={"case_name": _val(src, "사건명")})  # fmt: skip
    if row in ("law", "admrule"):
        names: list[str] = []
        if row == "law":
            names += [
                x
                for x in (
                    _val(src, "법령명_한글", "법령명한글"),
                    _val(src, "법령명약칭", "법령약칭명"),
                )
                if x
            ]
        else:
            n = _val(src, "행정규칙명")
            if n:
                names.append(n)
                bare = _PAREN_HEAD.sub("", n).strip()
                if bare and bare != n:
                    names.append(bare)
        art = art_of_span(text, pos)
        return Material(row, names=tuple(names), article=art, article_found=art is not None)
    if row == "annex":
        names = []
        for k in ("행정규칙명", "법령명_한글", "법령명한글"):
            n = _val(src, k)
            if n and n not in names:
                names.append(n)
                bare = _PAREN_HEAD.sub("", n).strip()
                if bare and bare != n:
                    names.append(bare)
        no = _val(src, "별표번호")
        num = int(no) if no is not None and no.isdigit() and int(no) > 0 else None
        return Material(row, names=tuple(names), annex_no=num, annex_title=_val(src, "별표제목"))
    cite = cite_scope(text, sl.sentence, pos)
    if row == "kci":
        dh = doc_head_of(ch) or {}
        t = dh.get("title")
        title = unicodedata.normalize("NFC", t) if isinstance(t, str) and t.strip() else None
        au = tuple(str(a) for a in dh.get("authors") or [] if isinstance(a, str) and a)
        return Material(
            row,
            title=title,
            main_title=main_title_of(title) if title else None,
            authors=au,
            cite=cite,
        )
    return Material(row, cite=cite)


def _cite_text(c: Cite) -> str:
    m = CASE_RE.fullmatch(c.case_no)
    kind = "결정" if m is not None and m.group(2).startswith("헌") else "판결"
    return (f"{c.court} {c.case_no}" if c.court else c.case_no) + f" {kind}"


def mark_text(m: Material) -> str:
    """지시문 「출처 표지(그대로 넣을 것)」 칸 — 재료가 없으면 빈 글(→ 「(없음)」)."""
    if m.row == "precedent":
        if m.case_no is None and m.date is None:
            return ""
        parts = [
            x for x in (m.court, f"{date_text(m.date)} 선고" if m.date else None, m.case_no) if x
        ]
        return " ".join(parts) + f" {m.verdict_kind or '판결'}"
    if m.row in ("law", "admrule", "annex"):
        # 이름은 메타 원래 꼴(행정규칙 「(경찰청) …」 부기 포함 — qg.key_named 가 조각 제목 그대로를 요구) · 법령은 약칭을 덧붙임
        name = m.names[0] if m.names else ""
        if m.row == "law" and len(m.names) > 1:
            name += f"(약칭 {m.names[1]})"
        if m.row == "annex":
            an = " ".join(
                x for x in (f"별표 {m.annex_no}" if m.annex_no else None, m.annex_title) if x
            )
            return " ".join(x for x in (name, an) if x)
        if not name:
            return ""
        return f"{name} {m.article}" if m.article else name
    if m.row == "kci":
        if m.title:
            # 「<저자>의 「제목」 논문」 — 「…논문은 …라고 본다」 꼴(판 2 qg.source_attributed 의 QG_ATTRIB_V1)로 이어 쓰기 좋게 ·
            # 「저자」 낱말은 쓰지 않음(qg.no_metadata_question 의 서지 질문 표지와 겹침)
            who = f"{'·'.join(m.authors)}의 " if m.authors else ""
            return f"{who}「{m.title}」 논문"
        return _cite_text(m.cite) if m.cite else ""
    return _cite_text(m.cite) if m.cite else ""


def _cite_ok(q: str, c: Cite) -> bool:
    return norm(c.case_no) in q and (c.court is None or norm(c.court) in q)


def source_specific(m: Material, main: str) -> tuple[str, str | None, str | None]:
    """qg.source_specific(§35.32 ④) — 질문 본문 main 과 재료의 결정론 대조 → (pass | fail | skip, 경로, 건너뜀 까닭)."""
    q = norm(main)
    if m.row == "precedent":
        if m.case_no is None and m.date is None:
            return "skip", None, "no_material"
        court_ok = m.court is None or norm(m.court) in q
        if court_ok and m.case_no is not None and norm(m.case_no) in q:
            return "pass", "case_no", None
        if court_ok and m.date is not None and date_in(q, m.date):
            return "pass", "date_only", None
        return "fail", None, None
    if m.row in ("law", "admrule"):
        if not m.names:
            return "skip", None, "no_material"
        name_ok = any(norm(n) in q for n in m.names)
        if m.article is None:
            return ("pass", "name_only", None) if name_ok else ("fail", None, None)
        ok = name_ok and m.article in article_tokens(q)
        return ("pass", "name_article", None) if ok else ("fail", None, None)
    if m.row == "annex":
        has_annex = m.annex_no is not None or m.annex_title is not None
        if not m.names and not has_annex:
            return "skip", None, "no_material"
        name_ok = not m.names or any(norm(n) in q for n in m.names)
        annex_ok = (
            m.annex_no is not None and re.search(rf"별표(?:제)?0*{m.annex_no}(?!\d)", q) is not None
        ) or (m.annex_title is not None and norm(m.annex_title) in q)
        if name_ok and (annex_ok or not has_annex):
            return "pass", ("annex" if has_annex else "name_only"), None
        return "fail", None, None
    if m.row == "kci":
        if m.title is None and m.cite is None:
            return "skip", None, "no_material"
        if m.title is not None and norm(m.title) in q:
            return "pass", "paper_title", None
        if m.main_title is not None and norm(m.main_title) in q:
            return "pass", "paper_main_title", None
        if m.cite is not None and _cite_ok(q, m.cite):
            return "pass", ("cite_inherited" if m.cite.inherited else "cite_sentence"), None
        return "fail", None, None
    if m.cite is None:
        return "skip", None, "not_required"
    if _cite_ok(q, m.cite):
        return "pass", ("cite_inherited" if m.cite.inherited else "cite_sentence"), None
    return "fail", None, None


def record(m: Material, result: str | None, path: str | None, skip: str | None) -> dict[str, Any]:
    """후보 기록 source_mark 칸(판 3 run 만) — {rule, row, mark, result, path, skip}. result null = 검사를 하지 않음(형식 실패 등)."""
    return {
        "rule": G.SRC_MARK_RULE,
        "row": m.row,
        "mark": mark_text(m),
        "result": result,
        "path": path,
        "skip": skip,
    }


def material_counts(mats: Sequence[Material]) -> dict[str, Any]:
    """respgen.qgen.counts.funnel.source_material(§35.32 ⑥ — 자리 단위)."""
    by_row = {r: sum(1 for m in mats if m.row == r) for r in G.SOURCE_MARK_ROWS}
    lawish = [m for m in mats if m.row in ("law", "admrule")]
    return {
        "slots": by_row,
        "kci_title": sum(1 for m in mats if m.row == "kci" and m.title is not None),
        "kci_authors": sum(1 for m in mats if m.row == "kci" and m.authors),
        "cited_case": sum(1 for m in mats if m.cite is not None),
        "article_of_span": {"found": sum(1 for m in lawish if m.article_found), "none": sum(1 for m in lawish if not m.article_found)},
        "precedent_date_none": sum(1 for m in mats if m.row == "precedent" and m.date is None),
    }  # fmt: skip
