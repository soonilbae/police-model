# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(D·NH)
"""CPT 규칙 문답의 꼴 규칙 — 법령·행정규칙 꼴(docs/tools/trainset.md §19.4 첫 표, 규칙 판 `cpt-rule-1`).

정답은 원천 칸(법령 이름)·조 구조(헤딩·본문)·원문 문자열에서만, 거짓 진술은 코드가 한 곳만 바꿈, 모델 호출 0.
좌표는 모두 **정제 문서 학습 쪽 보기 글**(prepview train=True)의 코드포인트 — 조각 산출(chunk split)과 같은 글이다.
이 모듈은 문서 하나 → 꼴 후보(규칙 판정 사유 포함)만 낸다. 경계 B1~B7·조각 잇기·단위당 상한은 `cpt.py` 가 가른다.
사후 검사 `trainset.cpt_rederive` 가 같은 함수로 다시 지어 대조한다(꼴 규칙 사본을 소비자에 두지 않음 — GE190).

**T9 와 같은 코드**: `article_number` 는 `doctasks.law_cands`(build 의 T9 — derive 대조 시험 TS-01 이 묶음)를 그대로 부르고 꼴만 CPT 레코드로 옮긴다(§19.11).
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any

from . import articles
from . import doctasks as D
from . import nearhash as NH

RULE_VERSION = "cpt-rule-1"
#: 4지 새 꼴(사람 결정 D2-0679 ① — 판 2 안 더함, §19.15)의 규칙 판. 옛 꼴 레코드는 cpt-rule-1 그대로(끝난 산출과 바이트 같게 — [compat])
CHOICE_RULE_VERSION = "cpt-rule-2"

#: 꼴 표(계약 상수 `CPT_FORMS_V1` — §19.2·§19.4). 꼴 → (판정 과제 꼴, 구조 2-hop). 표지는 꼴마다 고정(레코드 flags 가 이 표 그대로 — TS-22)
CPT_FORMS_V1: Mapping[str, tuple[bool, bool]] = {
    "article_title": (False, False),
    "definition": (False, False),
    "definition_reverse": (False, False),
    "value_cloze": (False, False),
    "value_truefalse": (False, False),
    "proviso": (False, False),
    "list_items": (False, False),
    "cross_ref": (False, False),
    "cross_ref_title": (False, True),
    "article_number": (True, False),
    "cited_article": (False, False),
    "cited_article_truefalse": (False, False),
    "case_name": (False, False),
    "holding_polarity": (True, False),
    "gloss": (False, False),
    # ── 4지 새 꼴(D2-0679 ① — 보기 중에서 고르는 꼴이라 판정 과제 꼴 (가), §19.15) ──
    "value_choice": (True, False),
    "cited_article_choice": (True, False),
    "charge_choice": (True, False),
}
#: 4지 새 꼴(D2-0679 ①) — 정답은 원천 그대로, 오답 셋은 코드가 같은 법령(문서)·같은 종류에서 결정적으로. 조 제목 → 조 번호 4지는 기존 `article_number`
CHOICE_FORMS: tuple[str, ...] = ("value_choice", "cited_article_choice", "charge_choice")
#: 4지 새 꼴의 원천 칸 — 수치 4지는 수치 빈칸을 내는 원천(법령·행정규칙·구조 적은 원천 — 판결류 밖), 참조조문·죄명 4지는 판례
VALUE_CHOICE_FORMS: tuple[str, ...] = ("value_choice",)
PREC_CHOICE_FORMS: tuple[str, ...] = ("cited_article_choice", "charge_choice")
#: 법령·행정규칙(조 구조) 꼴 — §19.4 첫 표
LAW_FORMS: tuple[str, ...] = (
    "article_title",
    "definition",
    "definition_reverse",
    "value_cloze",
    "value_truefalse",
    "proviso",
    "list_items",
    "cross_ref",
    "cross_ref_title",
    "article_number",
)
#: 판례 꼴 — §19.4 둘째 표(구현 회차 8)
PREC_FORMS: tuple[str, ...] = (
    "cited_article",
    "cited_article_truefalse",
    "case_name",
    "proviso",
    "definition",
    "holding_polarity",
)
#: 구조 필드가 적은 원천 꼴 — §19.4 셋째 표(구현 회차 8)
DOC_FORMS: tuple[str, ...] = (
    "definition",
    "definition_reverse",
    "value_cloze",
    "value_truefalse",
    "proviso",
    "list_items",
    "gloss",
)
#: AI Hub 판결류 — 수치 꼴(빈칸·참거짓)을 내지 않음(사건 고유 날짜·금액 — D2-0464 ②, §19.4 셋째 표)
JUDGMENT_FORMS: tuple[str, ...] = tuple(f for f in DOC_FORMS if not f.startswith("value_"))
#: 구조 필드가 적은 원천(원천 이름 = 정제 문서의 source 칸 ㉠ 2026-11-18 승인 정제 산출)
DOC_SOURCES: tuple[str, ...] = (
    "police_manual",
    "police_textbook",
    "police_investigation_textbook",
    "police_journal",
    "police_offense_directive",
    "kci",
)
JUDGMENT_SOURCES: tuple[str, ...] = ("aihub_criminal", "aihub_admin", "aihub_019", "aihub_115")
#: 원천 → 그 원천의 꼴 칸(§19.4 의 원천 칸 — `forms` 파라미터가 이 안이어야 함, 밖이면 param_invalid).
#: 행정규칙(admrul)은 본문(조 구조 — 첫 표)과 첨부(hwp — 원천 이름이 같은 admrul, 문서 종류 없음 — 셋째 표)가 한 갈래라 두 표의 꼴을 합침(GE192)
SOURCE_FORMS: Mapping[str, tuple[str, ...]] = {
    "law": (*LAW_FORMS, *VALUE_CHOICE_FORMS),
    "admrul": (*LAW_FORMS, "gloss", *VALUE_CHOICE_FORMS),
    "precedent": (*PREC_FORMS, *PREC_CHOICE_FORMS),
    **dict.fromkeys(DOC_SOURCES, (*DOC_FORMS, *VALUE_CHOICE_FORMS)),
    **dict.fromkeys(JUDGMENT_SOURCES, JUDGMENT_FORMS),
}
#: 원천 칸은 정해졌으나 꼴 규칙이 아직 없는 원천(param_value_not_implemented) — 구현 회차 8 로 비었음
SOURCES_NEXT: Mapping[str, tuple[str, ...]] = {}
#: 문서 종류 → 단위 이름 칸(질문 머리의 「이름」 — §19.4 공통)
NAME_FIELD = {"law_main": "법령명_한글", "admrul_main": "행정규칙명"}
#: 진술 판이 있는 꼴(사실 열쇠 = 근거 글 · 정답은 판정 낱말이라 「정답이 질문에 있나」 대조 밖)
STATEMENT_FORMS = frozenset({"value_truefalse", "cited_article_truefalse"})
#: 단위당 상한(계약 상수 — 한 조·한 문서·한 문장에서 같은 꼴 2 개까지, 자리 열쇠 해시 순 앞). 바꾸면 계약 판 올림(§19.5)
PER_UNIT_MAX = 2
#: 길이 문턱(계약 상수 §19.4·§19.5)
ANSWER_MAX = 300
PROVISO_MIN, PROVISO_MAX = 10, 300
LIST_MIN, LIST_MAX, LIST_ITEM_MAX = 2, 8, 60
#: 규칙 판정 사유(장부 dropped 의 이름 — §19.5 + 조 적격 사유(derive ①~⑥) + 구현 회차 7 이 더한 셋 ★)
RULE_DROPS: tuple[str, ...] = (
    "no_title",
    "deleted",
    "duplicate_key",
    "duplicate_title",
    "generic_title",
    "too_few_articles",
    "no_term",
    "ambiguous",
    "answer_in_prompt",
    "list_open",
    "tf_collision",
    "tf_no_target",
    "table_line",
    "no_chunk",
    "too_long",
    "too_short",  # ★ 단서 < 10자(§19.4 「10~300자」의 아래쪽 — 이름은 판 1 의 같은 뜻 이름)
    "list_size",  # ★ 각 호 목록이 2~8 개 밖
    "list_nested",  # ★ 호 아래 목이 있는 목록(답이 호 글만으로 닫히지 않음)
    "refers_elsewhere",  # ★ 정의 구절이 「다음 각 호·목」·별표를 가리켜 혼자 서지 않음
    "other_law_target",  # ★ 준용 대상이 다른 법령(「…법」 제N조 · 같은 법 — 이 판 밖)
    "duplicate_qa",  # ★ 같은 문서 안 같은 질문·같은 정답(근거 자리만 다름) — 앞 하나만
    "list_inline",  # ★ 호가 줄 머리가 아니라 머리 문장 뒤에 붙어 렌더됨(행정규칙) — 붙은 호를 목록으로 읽지 않음(번호·본문 숫자가 섞일 위험)
    "delegated_term",  # ★ 정의 용어가 위임 문구(「대통령령으로 정하는 …」) — 자리표시 풀이
    # ── 구현 회차 8(판례·구조 적은 원천) ──
    "section_missing",  # 판례 구간·칸이 없음(참조조문 구간·사건명 칸 — 판 1 의 같은 뜻 이름)
    "no_marker",  # 판시사항 극성 표지 없음(판 1 T7 이름 그대로 — holding_polarity)
    "multi_marker",  # 판시사항 한 항목에 극성 표지 둘 이상(판 1 T7)
    "ref_count",  # ★ 참조조문의 조 수(「제N조」 셈)가 1~3 밖(§19.4 둘째 표)
    "not_normative",  # ★ 구조 적은 원천의 수치 문장에 규범어(하여야·할 수 있·하여서는·아니 된다·한다.)가 없음 — 통계·연혁 문장(§19.4 셋째 표)
    "no_context",  # ★ 구조 적은 원천의 「다만,」 문장 앞에 같은 줄의 본문 문장이 없음 — 질문에 줄 예외의 바탕 규정이 없음
    "line_wrapped",  # ★ 구조 적은 원천의 문장이 쪽 줄바꿈에서 잘림(문장 끝 표지 없이 끝나거나 앞 문장이 그렇게 끝남 — PDF 줄이 문단으로 렌더된 판결문)
    "per_unit_cap",
)
#: 4지 새 꼴의 규칙 판정 사유 ★(§19.15) — 장부에는 4지 새 꼴을 낼 때만 더함(옛 꼴만 내는 run 의 measures 바이트 그대로)
CHOICE_DROPS: tuple[str, ...] = (
    "too_few_options",  # 오답 보기 셋을 못 지음(같은 법령·문서의 같은 단위 다른 값 · 같은 법령 다른 조 · 죄명 풀이 모자람)
    "multi_charge",  # 죄명 4지 — 문장에 죄명(「…죄」)이 둘 이상(빈칸이 어느 죄인지 하나로 안 정해짐)
    "negated",  # 죄명 4지 — 죄명 뒤 술어의 부정 표지 · 「원심」 과 「파기·취소·무죄·면소」 가 함께(판단을 뒤집는 문장) — 정답이 하나로 안 정해짐
    "split_number",  # 수치 4지 — 값이 복합 숫자의 뒷조각(「1천( )」)
)

TEMPLATE = "cpt-tmpl-1"
#: 4지 새 꼴을 낼 때의 틀 판(cpt-tmpl-1 + 죄명 4지 물음 Q_CHARGE — 수치·참조조문 4지는 빈칸·단답 물음 그대로 + 보기)
CHOICE_TEMPLATE = "cpt-tmpl-2"
Q_TITLE = "「{name}」 {key}의 제목은 무엇입니까?"
Q_DEF = "「{name}」에서 「{term}」의 뜻은 무엇입니까?"
Q_DEF_REV = "「{name}」에서 「{phrase}」을(를) 무엇이라고 합니까?"
Q_CLOZE = "「{name}」 {loc}의 다음 문장에서 빈칸에 들어갈 값은 무엇입니까?\n{masked}"
Q_TF = "「{name}」 {loc}에 따르면 다음 진술이 맞습니까?\n{statement}"
Q_PROVISO = "「{name}」 {loc}의 단서가 정한 예외는 무엇입니까?"
Q_LIST = "「{name}」 {loc}에서 다음 문장이 가리키는 각 호를 모두 쓰십시오.\n{head}"
Q_XREF = "「{name}」 {loc}{ga} 준용하는 조는 무엇입니까?"
Q_XREF_TITLE = "「{name}」 {loc}{ga} 준용하는 조의 제목은 무엇입니까?"
BLANK = "( )"
#: 4지 보기 글자 · 정답 자리 = sha256("pos:<seed>:<레코드 id>") 의 4 나머지(A~D 고르게 — 씨앗 규칙, 레코드마다 독립)
CHOICE_LETTERS = "ABCD"
TRUE, FALSE = "참", "거짓"

#: 수치 — `<숫자>[ ]<단위>`(단위 닫힌 목록, §19.4 공통). 숫자 뒤 우리말 자릿수(만·억·천만…)는 원 앞에서만 받음(★ v1 `_NUM_UNIT` 의 만원·억원 — 벌금 「3천만원」)
UNITS = ("개월", "시간", "퍼센트", "km", "kg", "㎡", "일", "년", "분", "주", "명", "회", "배", "세", "원", "톤", "m", "%")  # fmt: skip
BOUND_WORDS = ("이내", "이상", "이하", "초과", "미만", "까지")
VALUE = re.compile(
    r"(?<![\d.,])(?P<num>\d{1,3}(?:,\d{3})+|\d+)(?P<dec>\.\d+)?(?P<mult>억|천만|백만|십만|만|천)?(?P<sp>\s?)"
    r"(?P<unit>" + "|".join(re.escape(u) for u in UNITS) + r")(?P<sp2>\s?)(?P<bw>" + "|".join(BOUND_WORDS) + r")"
)  # fmt: skip
#: 경계어 짝(거짓 진술 — 한 곳만 바꿈, §19.4). 「까지」는 짝이 없어 수치만 바꿈
BOUND_SWAP = {"이내": "이상", "이상": "미만", "이하": "초과", "초과": "이하", "미만": "이상"}
#: 경계어 바로 뒤가 이 글자면 경계어를 바꾸지 않음(조사가 바뀐 말과 안 맞음 — 「이내에」·「이내로」)
BOUND_SWAP_BAD_NEXT = frozenset({"에", "로"})
DATE_BEFORE = re.compile(r"\d\s*월\s*$")
#: 정의 — `"X"란 …(을|를) 말한다`(따옴표 「"」·「“”」, §19.4 법령 행) + 옛 행정규칙의 `"X"이라 함은`(★ 같은 구조의 다른 표기)
DEFINITION = re.compile(
    r"[\"“](?P<term>[^\"“”\n]{1,30})[\"”]\s*(?:이)?(?:란|라\s*함은)\s+(?P<phrase>[^\n]+?)\s*(?:을|를)\s*말한다"
)
REFERS = re.compile(r"다음 각|별표|아래의")
#: 위임 문구 용어(「대통령령으로 정하는 …」) — 자리표시 풀이라 정답이 하나로 서지 않음(data-engineer 검증 WARN 2)
DELEGATED = re.compile(
    r"(?:대통령령|총리령|부령|령|규칙|조례|고시|훈령|예규)(?:으로|이|가)?\s*정하는"
)
PROVISO = re.compile(r"다만\s*,\s*")
LIST_HEAD = re.compile(r"다음 각 호")
XREF = re.compile(
    r"(?P<ref>제\d+조(?:의\d+)?(?:제\d+항)?(?:제\d+호)?)(?:의\s*규정)?\s*(?:을|를)\s*준용한다"
)
XREF_MULTI = re.compile(r"(?:및|와|과|또는|부터|내지|ㆍ|·|,)\s*$")
XREF_OTHER = re.compile(r"(?:」|법|률|령|영|규칙|규정|조례|훈령|고시|예규|지침)\s*$")
ART_KEY = re.compile(r"^제\d+조(?:의\d+)?")
#: 줄 머리 목록 표지(근거 문장 시작에서 뗌) · 항 표지(①…⑳ → 제N항)
LINE_MARK = re.compile(r"^\s*(?:- )?(?:[①-⑳]|\d+\.|[가-하]\.|\(\d+\))?\s*")
PARA = re.compile(r"^\s*(?:- )?([①-⑳])")
ITEM = re.compile(r"^\s*(?:- )?(\d+)\.\s*(.*)$")
SUBITEM = re.compile(r"^\s*(?:- )?[가-하]\.\s")


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


@dataclass
class Art:
    """조 하나 — 좌표는 문서 글 기준."""

    key: str
    title: str | None
    head: tuple[int, int]  # 헤딩의 「제N조(제목)」 구간(「## 」 뒤)
    body: tuple[int, int]  # 본문(앞뒤 공백 뺀) 구간
    reason: str | None  # derive 적격 ①~⑥ 사유(None = 적격)


@dataclass
class Sent:
    """한 문장 — 줄 머리 표지를 뗀 [start, end) 와 그 줄(표 칸 판정·항 위치)."""

    start: int
    end: int
    line: str
    para: int | None


@dataclass
class Cand:
    """꼴 후보 하나 — reason 이 None 이면 규칙을 다 지남(경계·조각·상한은 cpt.py)."""

    form: str
    doc_id: str
    source: str
    unit_key: str | None
    ev: tuple[int, int]
    question: str = ""
    answer: str = ""
    title: str | None = None
    target: tuple[int, int] | None = None
    truth: str | None = None  # 진술 꼴: "t" | "f"
    options: list[str] | None = None
    key: str | None = None
    reason: str | None = None
    #: 경계 대조에 더 볼 조 열쇠(준용 대상 조 — B1 ② 2-hop)
    also_units: tuple[str, ...] = ()
    #: 근접 대조 보기(조문 번호 4지)
    near_opts: list[str] = field(default_factory=list)
    #: 정의 꼴의 (용어, 정의 구절) — 문서 안 모호성 판정
    defn: tuple[str, str] | None = None
    #: 단위당 상한의 단위(None = unit_key — 법령 조·판례 문서). 구조 적은 원천은 근거 문장(§19.5 「한 문장」 — 구현 회차 8)
    cap_unit: str | None = None

    @property
    def place(self) -> str:
        p = f"{self.ev[0]}-{self.ev[1]}"
        if self.target is not None:
            p += f":{self.target[0]}-{self.target[1]}"
        if self.truth is not None:
            p += f":{self.truth}"
        return p

    @property
    def rid(self) -> str:
        return f"cpt:{self.form}:{self.doc_id}:{self.unit_key or ''}:{self.place}"


def doc_name(doc: Mapping[str, Any]) -> str:
    meta = doc.get("metadata") or {}
    f = NAME_FIELD.get(str(meta.get("doc_kind")))
    v = (meta.get("src") or {}).get(f) if f else None
    return unicodedata.normalize("NFC", str(v).strip()) if isinstance(v, str) else ""


def parse_articles(text: str) -> list[Art]:
    """조 헤딩·본문을 문서 좌표로 — `articles.parse` 와 같은 나눔(헤딩 정규식 같음) + 적격 판정은 `articles.judge` 그대로."""
    out: list[tuple[str, str | None, tuple[int, int], int, int]] = []
    cur: list[Any] | None = None
    pos = 0
    for ln in text.split("\n"):
        start, end = pos, pos + len(ln)
        pos = end + 1
        if ln.startswith("## "):
            if cur is not None:
                out.append((cur[0], cur[1], cur[2], cur[3], start))
                cur = None
            m = articles.HEADING.match(ln)
            if m:
                key = re.sub(r"\s+", "", m.group(1))
                t = m.group(4)
                title = (
                    unicodedata.normalize("NFC", t.strip()) if t is not None and t.strip() else None
                )
                cur = [key, title, (start + 3, start + len(ln.rstrip())), end + 1]
            continue
    if cur is not None:
        out.append((cur[0], cur[1], cur[2], cur[3], len(text)))
    judged = articles.judge(text)
    if [a.key for a in judged] != [k for k, *_ in out]:
        raise ValueError("조 나눔이 articles.parse 와 다릅니다")
    arts = []
    for (key, title, head, b0, b1), a in zip(out, judged, strict=True):
        b0 = min(b0, b1)
        seg = text[b0:b1]
        lead = len(seg) - len(seg.lstrip())
        trail = len(seg) - len(seg.rstrip())
        arts.append(Art(key, title, head, (b0 + lead, b1 - trail), a.reason))
    return arts


#: 문장에 붙은 호 표지 — 한글·닫는 괄호·마침표 바로 뒤의 「N. 」(N ≤ 99). 행정규칙 렌더가 호를 줄 머리가 아니라 문장 뒤에 붙임(data-engineer 검증 FAIL 1)
INLINE_ITEM = re.compile(r"(?<=[가-힣)」.])\d{1,2}\.\s")
#: 문장 나눔에서 「.」 를 끝으로 보지 않는 괄호·낫표 안(「(…을 말한다. 이하 같다)」)
OPEN, CLOSE = "(（[「『", ")）]」』"


def sentences(text: str, body: tuple[int, int]) -> list[Sent]:
    """조 본문 → 문장(줄바꿈·「.」 + 공백/줄끝 — 앞이 숫자인 「.」(목록 번호·날짜)·괄호·낫표 안의 「.」 은 끝이 아님). 줄 머리 표지는 뗌."""
    out: list[Sent] = []
    pos = body[0]
    para: int | None = None
    for ln in text[body[0] : body[1]].split("\n"):
        ls, le = pos, pos + len(ln)
        pos = le + 1
        pm = PARA.match(ln)
        if pm:
            para = ord(pm.group(1)) - ord("①") + 1
        m = LINE_MARK.match(ln)
        s = ls + (m.end() if m else 0)
        i = s
        depth = 0
        while i < le:
            ch = text[i]
            if ch in OPEN:
                depth += 1
            elif ch in CLOSE:
                depth = max(0, depth - 1)
            elif (
                depth == 0
                and i > s
                and "0" <= ch <= "9"
                and (im := INLINE_ITEM.match(text, i, le)) is not None
            ):
                # 문장에 붙은 호 표지(「…한다.1. 제목2. 관련…」 — 행정규칙 렌더): 호 앞에서 문장을 끊고 표지는 뗌
                if text[s:i].strip():
                    out.append(_sent(text, s, i, ln, para))
                s = i = im.end()
                continue
            elif (
                ch == "."
                and depth == 0
                and (i + 1 == le or text[i + 1].isspace())
                and not text[i - 1].isdigit()
            ):
                if text[s:i].strip():
                    out.append(_sent(text, s, i + 1, ln, para))
                s = i + 1
                while s < le and text[s].isspace():
                    s += 1
                i = s
                continue
            i += 1
        if s < le and text[s:le].strip():
            out.append(_sent(text, s, le, ln, para))
    return out


def _sent(text: str, s: int, e: int, line: str, para: int | None) -> Sent:
    while s < e and text[s].isspace():
        s += 1
    while e > s and text[e - 1].isspace():
        e -= 1
    return Sent(s, e, line, para)


#: 숫자로 끝나는 말의 받침(읽는 소리 — 영·일·삼·육·칠·팔은 받침 있음)
_DIGIT_FINAL = {"0": True, "1": True, "2": False, "3": True, "4": False, "5": False, "6": True, "7": True, "8": True, "9": False}  # fmt: skip


def _balanced(s: str) -> bool:
    """괄호·낫표가 짝이 맞나 — 정의 구절이 괄호 안의 「말한다」에서 끊겼거나 용어가 「이라 한다)」 따위면 거짓(WARN 3)."""
    d = 0
    for ch in s:
        if ch in OPEN:
            d += 1
        elif ch in CLOSE:
            d -= 1
            if d < 0:
                return False
    return d == 0


def subj(word: str) -> str:
    """주격 조사 이/가 — 끝 글자의 받침(숫자는 읽는 소리)."""
    ch = word[-1:] if word else ""
    if ch in _DIGIT_FINAL:
        return "이" if _DIGIT_FINAL[ch] else "가"
    if "가" <= ch <= "힣":
        return "이" if (ord(ch) - 0xAC00) % 28 else "가"
    return "이(가)"


def loc_of(key: str, para: int | None) -> str:
    return key if para is None else f"{key}제{para}항"


def in_question(answer: str, question: str) -> bool:
    a = NH.norm(answer)
    return bool(a) and a in NH.norm(question)


# ───────────────────────────── 수치 ─────────────────────────────


@dataclass(frozen=True)
class Val:
    start: int  # 수치+단위 자리(문서 좌표)
    end: int
    num: str  # 숫자 글(쉼표 포함)
    dec: str
    mult: str
    sp: str
    unit: str
    bw: str
    bw_start: int
    bw_end: int

    @property
    def text(self) -> str:
        return f"{self.num}{self.dec}{self.mult}{self.sp}{self.unit}"


def values_in(text: str, s: int, e: int) -> list[Val]:
    """문장 [s, e) 안 경계어가 붙은 수치. 조문 번호(앞 「제」)·네 자리 연도·날짜(「M월 D일」·「YYYY. M. D.」)는 뺌."""
    out: list[Val] = []
    seg = text[s:e]
    if not any(bw in seg for bw in BOUND_WORDS):
        return out  # 경계어가 없는 문장 — 정규식을 돌리지 않음(같은 결과, 속도)
    for m in VALUE.finditer(seg):
        a = s + m.start()
        before = text[max(0, a - 6) : a]
        if before.endswith("제"):
            continue
        if m.group("unit") == "년" and len(m.group("num")) == 4 and not m.group("dec"):
            continue
        if m.group("unit") == "일" and DATE_BEFORE.search(before):
            continue
        if m.group("unit") == "분" and text[s + m.end("unit") : s + m.end("unit") + 1] == "의":
            continue
        out.append(
            Val(
                a,
                s + m.end("unit"),
                m.group("num"),
                m.group("dec") or "",
                m.group("mult") or "",
                m.group("sp"),
                m.group("unit"),
                m.group("bw"),
                s + m.start("bw"),
                s + m.end("bw"),
            )
        )
    return out


def _fmt_num(x: float, like: str) -> str:
    if x != int(x):
        return f"{x:g}"
    n = int(x)
    return f"{n:,}" if "," in like else str(n)


def swapped_values(v: Val, doc_vals: list[Val], seed: int, slot: str) -> list[str]:
    """수치 바꿈 후보(순서대로 시도) — 같은 문서의 같은 단위·자릿수 다른 수치(해시 순) → ×2 → ÷2(반올림, 0 제외)."""
    me = v.text
    others = sorted(
        {
            w.text
            for w in doc_vals
            if w.unit == v.unit and w.mult == v.mult and w.sp == v.sp and w.text != me
        },
        key=lambda t: sha(f"tfv:{seed}:{slot}:{t}"),
    )
    base = float((v.num + v.dec).replace(",", ""))
    out = list(others)
    for x in (base * 2, round(base / 2)):
        if x > 0 and x != base:
            out.append(f"{_fmt_num(x, v.num)}{v.mult}{v.sp}{v.unit}")
    return out


# ───────────────────────────── 4지 새 꼴 공통(D2-0679 ① — §19.15) ─────────────────────────────


def choice_options(answer: str, wrong: list[str], seed: int, rid: str) -> tuple[list[str], str]:
    """정답 + 오답 셋 → (보기 넷, 정답 글자). 정답 자리 = sha256("pos:<seed>:<레코드 id>") 의 4 나머지 — 자리가 A~D 고르게,
    오답 차례는 넘겨받은 차례 그대로(오답 고르기의 해시 순)."""
    k = int(sha(f"pos:{seed}:{rid}"), 16) % len(CHOICE_LETTERS)
    opts = [*wrong[:k], answer, *wrong[k:]]
    return opts, CHOICE_LETTERS[k]


def _num_value(v: Val) -> tuple[float, str, str]:
    """수치의 값 열쇠 — 쉼표·띄어쓰기와 무관(「1,000원」 = 「1000원」 — 같은 값을 다른 보기로 내지 않음)."""
    return (float((v.num + v.dec).replace(",", "")), v.mult, v.unit)


def value_wrongs(v: Val, doc_vals: list[Val], seed: int, slot: str, scope: str) -> list[str]:
    """수치 4지의 오답 셋 — **같은 문서(법령) 안**의 같은 단위·자릿수·띄어쓰기 다른 수치(해시 순, ×2·÷2 같은 지어낸 값 없음 — D2-0679 「같은 법령 안 다른 숫자」).
    빼는 것(사실상 정답일 수 있음): 정답과 값이 같은 수치 · 근거 범위 글(법령 = 그 조 본문, 그 밖 = 그 문장)에 이미 있는 수치(참거짓 꼴의 tf_collision 과 같은 대조).
    셋을 못 채우면 빈 목록(too_few_options)."""
    me = _num_value(v)
    flat = "".join(scope.split())
    pool: dict[str, Val] = {}
    for w in doc_vals:
        if w.unit == v.unit and w.mult == v.mult and w.sp == v.sp and _num_value(w) != me:
            if len(w.num) > 1 and w.num.startswith("0"):
                continue  # 「07년」·「00년」 — 달력 연도 조각(data-engineer 검증 — 매뉴얼 14건)
            pool.setdefault(w.text, w)
    out: list[str] = []
    seen = {me}
    for t in sorted(pool, key=lambda t: sha(f"mcv:{seed}:{slot}:{t}")):
        key = _num_value(pool[t])
        if key in seen or "".join(t.split()) in flat:
            continue
        seen.add(key)
        out.append(t)
        if len(out) == 3:
            return out
    return []


#: 수치 4지 — 값 바로 앞(공백 건너)이 이 글자면 복합 숫자의 뒷조각(「1천500만원」 의 「500만원」 — 빈칸이 숫자 가운데에 놓임). 공유 추출 `values_in` 은
#: 옛 꼴(value_cloze·value_truefalse)과 같이 쓰므로 고치지 않고 4지 꼴에서만 버림(끝난 산출 바이트 그대로 — data-engineer 검증: 법령 38·매뉴얼 33건)
SPLIT_NUMBER_BEFORE = frozenset("0123456789억만천백")


def value_choice_cand(
    c: Cand, v: Val, doc_vals: list[Val], seed: int, scope: str, text: str
) -> Cand:
    """수치 빈칸 후보(질문·정답·근거·target 이 채워진 value_cloze 꼴) → 수치 4지. 규칙 사유가 이미 있으면 그대로."""
    before = text[max(0, v.start - 3) : v.start].rstrip()
    if c.reason is None and before and before[-1] in SPLIT_NUMBER_BEFORE:
        c.reason = "split_number"
    if c.reason is None:
        wrong = value_wrongs(v, doc_vals, seed, f"{c.ev[0]}-{c.ev[1]}:{v.start}-{v.end}", scope)
        if not wrong:
            c.reason = "too_few_options"
        else:
            c.options, c.key = choice_options(c.answer, wrong, seed, c.rid)
            c.near_opts = list(c.options)
    return c


# ───────────────────────────── 문서 → 후보 ─────────────────────────────


def law_doc_cands(
    doc: Mapping[str, Any], forms: set[str], seed: int, doc_vals: list[Val] | None = None
) -> Iterator[Cand]:
    """법령·행정규칙 문서 하나 → 꼴 후보(규칙 판정 사유 포함). 문서 안 「같은 질문 다른 답」은 ambiguous, 같은 질문·같은 답은 앞 하나만(duplicate_qa)."""
    did, src, text = str(doc["id"]), str(doc.get("source")), str(doc.get("text") or "")
    name = doc_name(doc)
    arts = parse_articles(text)
    by_key: dict[str, list[Art]] = defaultdict(list)
    for a in arts:
        by_key[a.key].append(a)
    # 같은 조 열쇠가 둘 이상인 조는 조 단위 대조(보존 항목 열쇠 = 조 열쇠)가 모호해 문장 꼴을 짓지 않음 — 제목·번호 꼴만 duplicate_key 로 셈
    sents = {a.key: sentences(text, a.body) for a in arts if len(by_key[a.key]) == 1}
    if doc_vals is None:
        doc_vals = [v for ss in sents.values() for s in ss for v in values_in(text, s.start, s.end)]
    cands: list[Cand] = []
    for a in arts:
        ss = sents.get(a.key, []) if len(by_key[a.key]) == 1 else []
        cands += list(_article_cands(text, did, src, name, a, ss, forms, seed, doc_vals, by_key))
    if "article_number" in forms:
        cands += list(_article_number(doc, did, src, name, arts, seed))
    if not name:
        for c in cands:
            c.reason = c.reason or "no_title"
    _definition_ambiguity(cands)
    _same_question(cands)
    yield from cands


def _article_cands(
    text: str, did: str, src: str, name: str, a: Art, ss: list[Sent], forms: set[str], seed: int,
    doc_vals: list[Val], by_key: Mapping[str, list[Art]],
) -> Iterator[Cand]:  # fmt: skip
    body = text[a.body[0] : a.body[1]]
    if "article_title" in forms:
        c = Cand("article_title", did, src, a.key, a.head, title=a.title)
        if a.reason is not None and a.reason != "too_few_articles":
            c.reason = a.reason
        else:
            c.question = Q_TITLE.format(name=name, key=a.key)
            c.answer = str(a.title)
            if in_question(c.answer, c.question):
                c.reason = "answer_in_prompt"
        yield c
    for s in ss:
        st = text[s.start : s.end]
        table = "|" in s.line
        loc = loc_of(a.key, s.para)
        if forms & {"definition", "definition_reverse"}:
            for m in DEFINITION.finditer(st):
                ev = (s.start + m.start(), s.start + m.end())
                term, phrase = m.group("term").strip(), m.group("phrase").strip()
                for form in ("definition", "definition_reverse"):
                    if form not in forms:
                        continue
                    c = Cand(form, did, src, a.key, ev, title=a.title, defn=(term, phrase))
                    if form == "definition":
                        c.question, c.answer = Q_DEF.format(name=name, term=term), phrase
                    else:
                        c.question, c.answer = Q_DEF_REV.format(name=name, phrase=phrase), term
                    c.reason = (
                        "table_line"
                        if table
                        else "no_term"
                        if not _balanced(term) or not _balanced(phrase) or "라 한다" in term
                        else "delegated_term"
                        if DELEGATED.search(term)
                        else "refers_elsewhere"
                        if REFERS.search(phrase)
                        else "too_long"
                        if len(phrase) > ANSWER_MAX
                        else "answer_in_prompt"
                        if in_question(c.answer, c.question)
                        else None
                    )
                    yield c
        if forms & {"value_cloze", "value_truefalse", "value_choice"}:
            for v in values_in(text, s.start, s.end):
                if "value_choice" in forms:
                    c = Cand("value_choice", did, src, a.key, (s.start, s.end), title=a.title)
                    c.target = (v.start, v.end)
                    masked = text[s.start : v.start] + BLANK + text[v.end : s.end]
                    c.question = Q_CLOZE.format(name=name, loc=loc, masked=masked)
                    c.answer = v.text
                    c.reason = (
                        "table_line"
                        if table
                        else "answer_in_prompt"
                        if in_question(c.answer, c.question)
                        else None
                    )
                    yield value_choice_cand(c, v, doc_vals, seed, body, text)
                if "value_cloze" in forms:
                    c = Cand("value_cloze", did, src, a.key, (s.start, s.end), title=a.title)
                    c.target = (v.start, v.end)
                    masked = text[s.start : v.start] + BLANK + text[v.end : s.end]
                    c.question = Q_CLOZE.format(name=name, loc=loc, masked=masked)
                    c.answer = v.text
                    c.reason = (
                        "table_line"
                        if table
                        else "answer_in_prompt"
                        if in_question(c.answer, c.question)
                        else None
                    )
                    yield c
                if "value_truefalse" in forms:
                    yield _truefalse(
                        text, did, src, name, a, s, v, loc, body, seed, doc_vals, table
                    )
        if "proviso" in forms:
            for m in PROVISO.finditer(st):
                c = Cand("proviso", did, src, a.key, (s.start, s.end), title=a.title)
                ans = st[m.end() :].rstrip()
                ans = ans[:-1] if ans.endswith(".") else ans
                c.question = Q_PROVISO.format(name=name, loc=loc)
                c.answer = ans
                c.reason = (
                    "table_line"
                    if table
                    else "too_long"
                    if len(ans) > PROVISO_MAX
                    else "too_short"
                    if len(ans) < PROVISO_MIN
                    else "answer_in_prompt"
                    if in_question(c.answer, c.question)
                    else None
                )
                yield c
                break  # 한 문장에 단서 하나(둘째 「다만」은 첫 단서 글 안)
        if "list_items" in forms and LIST_HEAD.search(st):
            yield _list_items(text, did, src, name, a, s, loc, table)
        if forms & {"cross_ref", "cross_ref_title"}:
            for m in XREF.finditer(st):
                yield from _cross_ref(text, did, src, name, a, s, m, loc, forms, table, by_key)


def _truefalse(
    text: str, did: str, src: str, name: str, a: Art, s: Sent, v: Val, loc: str, body: str,
    seed: int, doc_vals: list[Val], table: bool,
) -> Cand:  # fmt: skip
    slot = f"{s.start}-{s.end}:{v.start}-{v.end}"
    truth = "t" if int(sha(f"tf:{seed}:{slot}")[-1], 16) % 2 == 0 else "f"
    c = Cand("value_truefalse", did, src, a.key, (s.start, s.end), title=a.title, truth=truth)
    c.target = (v.start, v.end)
    stmt = text[s.start : s.end]
    if table:
        c.reason = "table_line"
    elif truth == "f":
        tries: list[tuple[tuple[int, int], str]] = []
        nums = [((v.start, v.end), t) for t in swapped_values(v, doc_vals, seed, slot)]
        nxt = text[v.bw_end : v.bw_end + 1]
        # 경계어 바꿈은 뒤 조사가 그대로 맞을 때만(「90일 이내에」 → 「이상에」 는 말이 어색해 거짓의 단서가 됨 — 그때는 수치만 바꿈)
        bws = (
            [((v.bw_start, v.bw_end), BOUND_SWAP[v.bw])]
            if v.bw in BOUND_SWAP and nxt not in BOUND_SWAP_BAD_NEXT
            else []
        )
        tries = bws + nums if int(sha(f"tfm:{seed}:{slot}")[-1], 16) % 2 == 0 else nums + bws
        got = None
        for (ts, te), new in tries:
            phrase = (
                f"{v.text}{text[v.end : v.bw_start]}{new}"
                if (ts, te) == (v.bw_start, v.bw_end)
                else new
            )
            if "".join(phrase.split()) in "".join(body.split()):
                continue  # 바꾼 값이 같은 조 본문에 이미 있음 — 참일 수 있음(tf_collision)
            got = ((ts, te), new)
            break
        if got is None:
            c.reason = "tf_collision"
        else:
            (ts, te), new = got
            c.target = (ts, te)
            stmt = text[s.start : ts] + new + text[te : s.end]
    c.question = Q_TF.format(name=name, loc=loc, statement=stmt)
    c.answer = TRUE if truth == "t" else FALSE
    return c


def _list_items(
    text: str, did: str, src: str, name: str, a: Art, s: Sent, loc: str, table: bool
) -> Cand:
    """「다음 각 호」 머리 문장 뒤 호 목록 — 근거 = 머리 문장 시작 ~ 마지막 호 끝."""
    c = Cand("list_items", did, src, a.key, (s.start, s.end), title=a.title)
    items: list[tuple[int, str, int, int]] = []
    pos = text.find("\n", s.end)
    pos = a.body[1] if pos < 0 or pos >= a.body[1] else pos + 1
    nested = False
    while pos < a.body[1]:
        nl = text.find("\n", pos)
        le = a.body[1] if nl < 0 or nl > a.body[1] else nl
        ln = text[pos:le]
        if not ln.strip():
            pos = le + 1
            continue
        m = ITEM.match(ln)
        if m is None:
            nested = bool(SUBITEM.match(ln)) and bool(items)
            break
        body_s = pos + m.start(2)
        items.append((int(m.group(1)), m.group(2).strip(), body_s, le))
        pos = le + 1
    eol = text.find("\n", s.end)
    eol = a.body[1] if eol < 0 or eol > a.body[1] else eol
    inline = re.match(r"\s*\d{1,2}\.\s", text[s.end : eol]) is not None
    head = text[s.start : s.end]
    c.question = Q_LIST.format(name=name, loc=loc, head=head)
    c.answer = "\n".join(f"{n}. {t}" for n, t, _a, _b in items)
    if items:
        c.ev = (s.start, items[-1][3])
    c.reason = (
        "table_line"
        if table
        else "list_inline"
        if inline
        else "list_nested"
        if nested
        else "list_size"
        if not LIST_MIN <= len(items) <= LIST_MAX
        else "deleted"
        if any(t.startswith("삭제") for _n, t, _a, _b in items)
        else "too_long"
        if any(len(t) > LIST_ITEM_MAX for _n, t, _a, _b in items)
        or sum(len(t) for _n, t, _a, _b in items) > ANSWER_MAX
        else "answer_in_prompt"
        if in_question(c.answer, c.question)
        else None
    )
    return c


def _cross_ref(
    text: str, did: str, src: str, name: str, a: Art, s: Sent, m: re.Match[str], loc: str,
    forms: set[str], table: bool, by_key: Mapping[str, list[Art]],
) -> Iterator[Cand]:  # fmt: skip
    st = text[s.start : s.end]
    ref = m.group("ref")
    before = st[: m.start()]
    ev = (s.start, s.end)
    tkey = ART_KEY.match(ref)
    target_key = tkey.group(0) if tkey else ref
    why = (
        "table_line"
        if table
        else "ambiguous"
        if XREF_MULTI.search(before)
        else "other_law_target"
        if XREF_OTHER.search(before) or target_key not in by_key
        else None
    )
    if "cross_ref" in forms:
        c = Cand(
            "cross_ref",
            did,
            src,
            a.key,
            ev,
            title=a.title,
            target=(s.start + m.start("ref"), s.start + m.end("ref")),
        )
        c.question, c.answer = Q_XREF.format(name=name, loc=loc, ga=subj(loc)), ref
        c.reason = why or ("answer_in_prompt" if in_question(c.answer, c.question) else None)
        c.also_units = (target_key,)
        yield c
    if "cross_ref_title" in forms:
        c = Cand(
            "cross_ref_title",
            did,
            src,
            a.key,
            ev,
            title=a.title,
            target=(s.start + m.start("ref"), s.start + m.end("ref")),
        )
        c.question = Q_XREF_TITLE.format(name=name, loc=loc, ga=subj(loc))
        c.also_units = (target_key,)
        tg = by_key.get(target_key) or []
        if why is None and (len(tg) != 1 or tg[0].title is None):
            why = "ambiguous" if len(tg) > 1 else "no_title"  # 대상이 문서 안에 없거나 둘·제목 없음
        if why is None and target_key == a.key:
            why = "ambiguous"  # 자기 조 준용(다른 항) — 2-hop 이 아님
        c.answer = f"{tg[0].title}({target_key})" if len(tg) == 1 and tg[0].title else ""
        c.reason = why or (
            "answer_in_prompt" if in_question(str(tg[0].title), c.question) else None
        )
        yield c


def _article_number(
    doc: Mapping[str, Any], did: str, src: str, name: str, arts: list[Art], seed: int
) -> Iterator[Cand]:
    """조문 번호 4지 — build T9 와 같은 코드(doctasks.law_cands). 행정규칙은 이름 칸만 T9 의 법령 이름 자리로 옮겨 부름."""
    meta = dict(doc.get("metadata") or {})
    src_f = dict(meta.get("src") or {})
    src_f["법령명_한글"] = name
    view = {**doc, "metadata": {**meta, "src": src_f}}
    # law_cands 는 조마다 후보 하나를 원천 순서로 냄 — 근거(헤딩) 자리는 같은 차례의 조(같은 조 열쇠가 둘이어도 자리가 갈림)
    for a, t in zip(arts, D.law_cands(view, {"article_number"}, seed), strict=True):
        c = Cand("article_number", did, src, t.unit_key, a.head, title=t.title)
        c.reason = t.reason
        if t.reason is None:
            c.question = t.question
            c.answer = t.answer
            c.options = list(t.options)
            c.key = t.letter
            c.near_opts = list(t.options)
        yield c


def _definition_ambiguity(cands: list[Cand]) -> None:
    """정의: 같은 문서에 같은 용어 정의가 둘 이상이면 정·역방향 모두 버림 · 역방향은 그 정의 구절이 문서 안에 하나일 때만(§19.4)."""
    pairs = {c.ev: c.defn for c in cands if c.defn is not None}
    terms = Counter(t for t, _p in pairs.values())
    phrases = Counter(p for _t, p in pairs.values())
    for c in cands:
        if c.defn is None:
            continue
        t, p = c.defn
        if terms[t] > 1 or (c.form == "definition_reverse" and phrases[p] > 1):
            c.reason = c.reason or "ambiguous"


def _same_question(cands: list[Cand]) -> None:
    """같은 문서·같은 꼴·같은 질문이 둘 이상: 정답이 갈리면 모두 ambiguous, 같으면 자리 열쇠 해시 순 앞 하나만(나머지 duplicate_qa)."""
    groups: dict[tuple[str, str], list[Cand]] = defaultdict(list)
    for c in cands:
        if c.reason is None:
            groups[(c.form, c.question)].append(c)
    for cs in groups.values():
        if len(cs) < 2:
            continue
        if len({c.answer for c in cs}) > 1:
            for c in cs:
                c.reason = "ambiguous"
            continue
        for c in sorted(cs, key=lambda c: sha(f"dup:{c.place}"))[1:]:
            c.reason = "duplicate_qa"
