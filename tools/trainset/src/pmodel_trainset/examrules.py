# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, RUF001 — 모듈 한 글자 별칭(CF·CD·D·NH) · 한글 문장부호(「·」 가운뎃점 등)를 규칙 글에 그대로 씀
"""기출꼴 문항 `exam` 의 규칙 — 참 문장 자르기(`ex-true-1`) · 거짓 문장 한 자리 변형(`ex-edit-1`) · 겉 단서 셈(docs/tools/trainset.md §22.4·§22.5·§22.7).

순수 함수만 — 같은 글·같은 씨앗이면 같은 결과. 문항 짓기·장부·레코드는 `exam.py`, 입출력·검사는 `examcmd.py`.
표(`EX_*`)는 계약 상수다(설정에 두지 않음 — D2-0049). 고치면 규칙 판을 올린다(검수 판정 파일이 판을 대조 — `inputs.review_matches`).
"""

from __future__ import annotations

import hashlib
import math
import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from . import cptdocs as CD
from . import cptforms as CF
from . import doctasks as D
from . import nearhash as NH

# ───────────────────────────── 판 · 상수 ─────────────────────────────

TRUE_VERSION = "ex-true-1"
EDIT_VERSION = "ex-edit-1"
ITEM_VERSION = "ex-item-1"
RESP_VERSION = "ex-resp-1"
RULES = {"true": TRUE_VERSION, "edit": EDIT_VERSION, "item": ITEM_VERSION, "resp": RESP_VERSION}
TASK_NAME = "exam_statement_choice"
SHARE_TAG = "exam_style"

#: 참 문장 길이 창(글자 — 코드포인트). 자르거나 줄이지 않음(원문 그대로가 참의 근거)
EX_LEN_V1 = (40, 160)
#: 첫 낱말이 이것이면 앞 문장 없이는 뜻이 비는 문장(not_self_contained). 「제N항」은 정규식으로
EX_ANAPHORA_V1: tuple[str, ...] = (
    "이", "그", "위", "이러한", "그러한", "위와 같은", "이와 같은", "그와 같은", "따라서", "그러므로", "한편", "또한",
    "다만", "그런데", "나아가", "이 경우", "이때", "전항", "같은 항", "동조", "동항",
    "그리고", "단", "그러나", "이와 같이", "위와 같이", "그와 같이", "이처럼", "그처럼", "물론", "같은 조", "같은 법",
    # ★ 위 줄 = 실데이터 표본(설계 범위 안 — 계약 목록의 같은 뜻 낱말)
)  # fmt: skip
#: 사건 고유 지시(case_ref — D2-0464 사건 고유의 날짜·이름은 묻지 않음)
EX_CASE_REF_V1: tuple[str, ...] = ("원심", "이 사건", "상고", "소론", "위 법리", "앞서 본")
#: ★ 앞 문장·다른 조를 가리키는 끝맺음(「…도 또한 같다」·「…을 준용한다」·「그러하지 아니하다」) — 혼자 읽히지 않음(실데이터 법령 시트 표본)
REFERS_BACK_END = re.compile(
    r"(?:같다|준용한다|그러하지\s*아니하다)\.$|다음과\s*같|다음의|다음\s*이외"
    r"|(?<![가-힣])(?:전조|전항|전\s*\d+\s*(?:조|항)|동조|동항)"
)
#: 목록 없이는 뜻이 비는 법령 머리 문장(list_header)
EX_LIST_HEADER_V1: tuple[str, ...] = (
    "다음 각 호",
    "각 호의 어느 하나",
    "다음 각 목",
    "각 목의 어느 하나",
)
#: 변형 꼴 차례(계약 표 `EX_EDITS_V1`) · 원천 갈래(norm = 법령, case = 판례)마다 받는 꼴
EX_EDITS_V1: tuple[str, ...] = (
    "value", "modal", "conj", "agent", "antonym", "neg_drop", "penalty_swap", "charge",
)  # fmt: skip
EDITS_OF: Mapping[str, tuple[str, ...]] = {
    "norm": ("value", "modal", "conj", "agent", "antonym", "neg_drop", "penalty_swap"),
    "case": ("modal", "agent", "antonym", "neg_drop", "charge"),
}
#: 변형 꼴마다 그 꼴만의 버림 이름(공통 조건의 버림 이름 EDIT_COMMON_DROPS 는 꼴과 무관)
EDIT_DROPS: Mapping[str, tuple[str, ...]] = {
    "value": ("no_value_site", "split_number"),
    "modal": ("no_modal_site", "modal_proviso"),
    "conj": ("no_conj_site",),
    "agent": ("no_agent_site", "agent_joint"),
    "antonym": ("no_polarity_site", "polarity_ambiguous"),
    "neg_drop": ("no_polarity_site", "polarity_ambiguous"),
    "penalty_swap": ("no_penalty_site", "penalty_shared"),
    "charge": ("no_charge_site", "multi_charge", "negated", "too_few_options"),
}
EDIT_COMMON_DROPS: tuple[str, ...] = ("neg_added", "edit_true_elsewhere")
#: 참 문장 버림 이름(판정 차례)
TRUE_DROPS: tuple[str, ...] = (
    "not_sentence", "length_out", "not_self_contained", "case_ref", "list_header", "old_law", "duplicate_sentence",
)  # fmt: skip

#: 부정 표지(EX_NEG_RE_V1) — 「않·아니·없·못」, 셈 밖 = 「뿐(만) 아니라」·「아니라」 대조 구문 · 「면할 수 없」(§19.15 charge_choice 의 negated 예외와 같음)
EX_NEG_RE_V1 = re.compile(r"않|아니|없|못")
EX_NEG_OK_V1 = re.compile(r"뿐\s*(?:만)?\s*(?:이)?\s*아니라|아니라|면할\s*수\s*없")

#: 재량↔기속(문장 끝 술어). 「해야 한다」는 「하여야 한다」와 같은 뜻 — 바꾸면 「할 수 있다」
EX_MODAL_V1: tuple[tuple[str, str], ...] = (
    ("할 수 있다", "하여야 한다"),
    ("하여야 한다", "할 수 있다"),
    ("해야 한다", "할 수 있다"),
)
#: 주체·기관 무리(같은 무리 안에서만 바꿈). 「행정안전부장관」은 두 무리에 있음(계약 표 그대로)
EX_AGENTS_V1: Mapping[str, tuple[str, ...]] = {
    "police": ("경찰청장", "시·도경찰청장", "경찰서장", "국가경찰위원회", "시·도자치경찰위원회", "행정안전부장관"),
    "justice": ("검사", "사법경찰관", "사법경찰리", "검찰총장", "법원", "판사", "지방법원판사"),
    "admin": ("대통령", "국무총리", "행정안전부장관", "관계 중앙행정기관의 장"),
}  # fmt: skip
#: ★ 법원 쪽 이름끼리는 바꾸지 않음(「법원이 … 판단」↔「판사가 … 판단」은 거짓이 확정되지 않음 — 실데이터 판례 표본, 설계 범위 안)
COURT_SIDE = frozenset({"법원", "판사", "지방법원판사"})
#: ★ 한쪽이 다른 쪽을 품는 이름 짝(「관계 중앙행정기관의 장」⊃ 행정안전부장관) — 바꿔도 거짓이 확정되지 않음(실데이터 법령 시트 표본)
AGENT_SUPERSET = frozenset({frozenset(("관계 중앙행정기관의 장", "행정안전부장관"))})
#: ★ 판례 양태 바꾸기에서 빼는 술어 — 판단 방법을 말하는 술어(「…를 종합하여 판단하여야 한다」→「판단할 수 있다」는 거짓이 확정되지 않음)
#: ★ 「…라고 말할 수 있다」·「…라 할 수 있다」는 법적 양태가 아니라 말하기 꼴 — 바꾸면 말이 안 됨(실데이터 판례 표본)
MODAL_DISCOURSE = re.compile(r"(?:말|라|라고|다고|이라|이라고)\s*할 수 있다\.$")
MODAL_CASE_SKIP = re.compile(
    r"(?:판단|고려|참작|심리|해석|평가|검토|결정|종합|고찰|논정|심사|논단)\s*(?:할 수 있다|하여야 한다|해야 한다)\.$"
)
#: ★ 판례 「…가 성립하려면 …하여야 한다」 꼴(필요조건 틀) — 양태를 바꾸면 말이 안 되거나 거짓이 확정되지 않음(실데이터 판례 표본)
MODAL_CASE_FRAME = re.compile(r"려면|위하여는|위해서는|위하여서는")
#: 「검사」는 「검사(檢査)」와 글자가 같음 — 문장에 형사 절차 낱말이 있을 때만 주체로 봄(★ 설계 범위 안 — 실데이터 법령 표본의 검사·점검 뜻)
PROSECUTOR_CONTEXT = re.compile(r"수사|공소|피의자|피고인|기소|구속|영장|체포|압수|형사|사법경찰")
#: 결론 뒤집기 반의어 짝(두 쪽 다 부정 표지 없음)
EX_ANTONYMS_V1: tuple[tuple[str, str], ...] = (
    ("적법", "위법"), ("유효", "무효"), ("기속", "재량"), ("고의", "과실"), ("직접", "간접"), ("허용", "금지"), ("포함", "제외"),
)  # fmt: skip
#: 반의어 낱말 바로 뒤에 올 수 있는 글자(「위법성」「적법절차」「유효기간」 같은 다른 낱말을 막음). 낱말별 덧붙임
ANTONYM_NEXT = frozenset("하한함할해이인임으의에을를은는도과와로가,.) ")
ANTONYM_NEXT_EXTRA: Mapping[str, frozenset[str]] = {
    "기속": frozenset("행"), "재량": frozenset("행"), "고의": frozenset("범"), "과실": frozenset("범"),
    "직접": frozenset("적"), "간접": frozenset("적"), "허용": frozenset("되"), "금지": frozenset("되"),
    "포함": frozenset("되"), "제외": frozenset("되"),
}  # fmt: skip
#: 부정 걷어내기(마지막 절 술어 — 문장 끝). (정규식, 바꾼 글) — 정규식의 `site` 무리를 바꿈
EX_NEG_DROP_V1: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?P<site>하지\s*(?:아니한다|않는다))\.$"), "한다"),
    (re.compile(r"(?P<site>되지\s*(?:아니한다|않는다))\.$"), "된다"),
    (re.compile(r"(?P<site>하지\s*아니하다)\.$"), "하다"),
    (re.compile(r"[가-힣]\s수\s(?P<site>없다)\.$"), "있다"),
)
#: 벌칙 구 — 「… 에 처한다.」 앞의 형 글(이 글자들로만 됨). 첫 글자는 형의 머리(사형·무기·N년·N원·N일)
PENALTY_END = "에 처한다."
PENALTY_HEAD = re.compile(
    r"(?<![\d,])(?:사형|무기|\d+년|\d[\d,]*(?:억|천만|백만|십만|만|천)?\s?원|\d+일)"
)
PENALTY_CHARS = frozenset(
    "0123456789,년월일이하상의징역금고벌금또는원만천억백십과료구류병과사형무기및 ·ㆍ"
)
PENALTY_WORD = re.compile(r"징역|금고|벌금|구류|과료|사형|무기")
#: 요건 「및」↔「또는」 — 조건 절(문장 머리 ~ 첫 「경우」·「때」) 안의 이음말
CONJ = re.compile(r"(?<=\s)(?P<w>및|또는)(?=\s)")
CONJ_END = re.compile(r"경우|때")
CONJ_SWAP = {"및": "또는", "또는": "및"}
CONJ_LIST = re.compile(r"[,，ㆍ·]\s*[^\s,，ㆍ·]*\s*$")
CONJ_REF_BEFORE = re.compile(r"(?:조|항|호|목|까지)(?:의\d+)?\s*$")
CONJ_REF_AFTER = re.compile(r"\s*제\s*\d")

#: 문항 짓기(§22.6)
EX_STEM_V1: Mapping[str, tuple[str, ...]] = {
    "neg": ("가장 적절하지 않은 것은?", "옳지 않은 것은?", "가장 옳지 않은 것은?"),
    "pos": ("가장 적절한 것은?", "옳은 것은?", "가장 옳은 것은?"),
}
PREC_STEM_TAIL = " (다툼이 있는 경우 판례에 의함)"
EX_USE_MAX_V1 = 2
#: 원천 단위(법령 = 조, 판례 = 문서)가 내는 문항 상한 — §19 의 단위당 상한과 같은 뜻
EX_PER_DOC_V1 = 3
LETTERS = "ABCD"

#: 산출 단위 지름길 문턱(§22.7 표 — 계약 상수)
EX_CUE_V1: Mapping[str, Any] = {
    "min_records": 400,
    "key_share": (0.20, 0.30),
    "neg_parity_max": 0.05,
    "num_parity_max": 0.05,
    "key_longest": (0.15, 0.35),
    "key_shortest": (0.15, 0.35),
    "token_dev_max": 0.10,
    "token_min_options": 200,
    "surface_max": 0.30,
}
#: 낱말 단서(EX_CUE_TOKENS_V1) — 「만」은 낱말 끝 조사(「경우에만」)만 셈(「3천만 원」의 「만」 빼기)
EX_CUE_TOKENS_V1: tuple[str, ...] = (
    "하여야",
    "할 수 있",
    "및",
    "또는",
    "반드시",
    "모든",
    "항상",
    "언제나",
    "만",
)
_TOKEN_RE: Mapping[str, re.Pattern[str]] = {
    t: (
        re.compile(r"(?<=[가-힣])(?<![\d천백십억])만(?=[\s,.)]|$)")
        if t == "만"
        else re.compile(r"(?<![가-힣])" + re.escape(t) + r"(?![가-힣])")
        if t in ("및", "또는", "모든")
        else re.compile(re.escape(t))
    )
    for t in EX_CUE_TOKENS_V1
}
#: 문항 안 단서(§22.7 ①·④)
ITEM_LEN_GAP = 0.20
ITEM_JACCARD_MAX = 0.5
ITEM_NGRAM = 5


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def nz(s: str) -> str:
    """대조 정규화 — NFKC · 공백 제거(§22.5 ①)."""
    return "".join(unicodedata.normalize("NFKC", s).split())


def neg_count(s: str) -> int:
    """부정 표지 셈 — 대조 구문(「아니라」)·「면할 수 없」은 셈 밖."""
    return len(EX_NEG_RE_V1.findall(EX_NEG_OK_V1.sub(" ", s)))


def has_digit(s: str) -> bool:
    return any("0" <= ch <= "9" for ch in s)


def has_batchim(ch: str) -> bool:
    if "가" <= ch <= "힣":
        return (ord(ch) - 0xAC00) % 28 != 0
    return ch in "013678"  # 숫자(읽는 소리 — 영·일·삼·육·칠·팔)


def jong_rieul(ch: str) -> bool:
    return "가" <= ch <= "힣" and (ord(ch) - 0xAC00) % 28 == 8


# ───────────────────────────── 참 문장 ─────────────────────────────


@dataclass(frozen=True)
class Origin:
    """참 문장 하나 — 정제 문서 학습 뷰 글의 [start, end)(코드포인트, NFC)."""

    doc_id: str
    unit_key: str | None  # 법령 = 조 열쇠(article-1), 판례 = None(문서 단위)
    start: int
    end: int
    para: int | None = None  # 법령 항(①… → 1…)

    @property
    def key(self) -> str:
        return f"{self.doc_id}#{self.start}-{self.end}"

    @property
    def unit(self) -> tuple[str, str | None]:
        return (self.doc_id, self.unit_key)


@dataclass(frozen=True)
class Edit:
    kind: str
    at: tuple[int, int]  # 문서 좌표
    frm: str
    to: str

    def apply(self, text: str, o: Origin) -> str:
        return text[o.start : self.at[0]] + self.to + text[self.at[1] : o.end]

    def as_json(self) -> dict[str, Any]:
        return {"kind": self.kind, "at": [self.at[0], self.at[1]], "from": self.frm, "to": self.to}


@dataclass
class Sent:
    """문항 재료 문장 — 규칙을 다 지난 참 문장 + 가능한 변형(꼴 차례는 해시 순)."""

    origin: Origin
    text: str
    family: str  # norm | case
    topic_key: str
    topic_text: str
    law: str  # 근거 표기의 법령 이름(판례는 "")
    loc: str  # 근거 표기 「제N조 제M항」(판례는 "")
    edits: list[Edit] = field(default_factory=list)
    edit_drops: dict[str, str] = field(default_factory=dict)  # 꼴 → 그 꼴이 버려진 이름

    @property
    def neg(self) -> bool:
        return neg_count(self.text) > 0


def true_reason(st: str, family: str) -> str | None:
    """§22.4 ②③ + ★ — 참 문장 버림 이름(차례대로) 또는 None."""
    if not st.endswith("다."):
        return "not_sentence"
    if not EX_LEN_V1[0] <= len(st) <= EX_LEN_V1[1]:
        return "length_out"
    head = st.lstrip("\"'“‘「『(（[ ")
    for w in EX_ANAPHORA_V1:
        # 한 글자 낱말(이·그·위·단)은 뒤가 한글이 아니어야(「이익」「위원회」「단체」를 막음), 두 글자 이상은 조사가 붙어도(「전항의」)
        if head.startswith(w) and (
            len(w) > 1 or len(head) == len(w) or not ("가" <= head[len(w)] <= "힣")
        ):
            return "not_self_contained"
    if REFERS_BACK_END.search(st):
        return "not_self_contained"
    if re.match(r"제\s*\d+\s*항", head):
        return "not_self_contained"
    if any(w in st for w in EX_CASE_REF_V1):
        return "case_ref"
    if family == "norm" and any(nz(w) in nz(st) for w in EX_LIST_HEADER_V1):
        return "list_header"
    # ★ 「구 ○○법」(개정 전 법령) — 지금 법으로는 틀릴 수 있는 참 문장(검수 결함 (가) 예방, 설계 범위 안)
    if CD.OLD_LAW.search(st):
        return "old_law"
    return None


def law_sentences(text: str, art: CF.Art) -> list[CF.Sent]:
    """조 본문 → 문장(cptforms.sentences — 항·호·목 머리표 뗌, 괄호 안 마침표는 끝이 아님)."""
    return CF.sentences(text, art.body)


HOLDING_ITEM = re.compile(r"\[\d+\]")
SUB_MARK = re.compile(rf"(?:[{D.MARKS}]|\d{{1,2}})\.\s+")  # 「가.」 · 「2.」 항목 표지
SENT_END = re.compile(r"다\.(?=\s|$)")


def holding_sentences(text: str) -> list[tuple[int, int]]:
    """`## 판결요지` → `[n]` 항목 → 「다.」 + 공백 문장(문서 좌표, 앞뒤 공백 뺌)."""
    sec = CD.section_span(text, "판결요지")
    if sec is None:
        return []
    s0, e0 = sec
    seg = text[s0:e0]
    cuts = [0] + [m.start() for m in HOLDING_ITEM.finditer(seg)] + [len(seg)]
    out: list[tuple[int, int]] = []
    for a, b in zip(cuts, cuts[1:], strict=False):
        item = seg[a:b]
        m = HOLDING_ITEM.match(item)
        i = m.end() if m else 0
        pos = i
        for em in SENT_END.finditer(item, i):
            out.append((s0 + a + pos, s0 + a + em.end()))
            pos = em.end()
        if item[pos:].strip():
            out.append((s0 + a + pos, s0 + a + len(item)))
    res = []
    for s, e in out:
        while s < e and text[s].isspace():
            s += 1
        m = SUB_MARK.match(text, s, e)
        if (
            m is not None
        ):  # 항목 안 「가.」「나.」 표지(doctasks.SEGMENT 의 한글 표지)는 문장 글이 아님
            s = m.end()
        while e > s and text[e - 1].isspace():
            e -= 1
        if e > s:
            res.append((s, e))
    return res


# ───────────────────────────── 주제 · 장 ─────────────────────────────

CHAPTER = re.compile(r"^제(\d+)장(?:의(\d+))?\s+(.+?)\s*$")
PART = re.compile(r"^제(\d+)편(?:의(\d+))?(?:\s+.*)?$")


@dataclass
class LawDoc:
    """법령 문서 하나(학습 뷰) — 조 구조 · 장 · 문장 · 벌칙 구."""

    doc: Mapping[str, Any]
    law_id: str
    name: str
    arts: list[CF.Art]
    chapter_of: dict[str, tuple[str, str] | None]  # 조 열쇠 → (장 열쇠, 장 제목)
    title_of: dict[str, str | None]

    @property
    def id(self) -> str:
        return str(self.doc["id"])

    @property
    def text(self) -> str:
        return str(self.doc.get("text") or "")

    @classmethod
    def of(cls, doc: Mapping[str, Any]) -> LawDoc | None:
        meta = doc.get("metadata") or {}
        if meta.get("doc_kind") != "law_main":
            return None
        text = str(doc.get("text") or "")
        lid = str((meta.get("src") or {}).get("법령ID") or "")
        try:
            arts = CF.parse_articles(text)
        except ValueError:
            return None
        # 장 머리 줄(「제39장 사기와 공갈의 죄」)은 `## ` 밖의 줄 — 조 헤딩 앞 가장 가까운 장. 편(제N편)이 바뀌면 장 번호가 다시 시작하므로 편 번호를 열쇠에 넣음
        heads: list[tuple[int, str, str]] = []
        part = ""
        pos = 0
        for ln in text.split("\n"):
            st = ln.strip()
            pm = PART.match(st)
            if pm and not ln.startswith("#"):
                part = f"제{pm.group(1)}편" + (f"의{pm.group(2)}" if pm.group(2) else "")
            cm = CHAPTER.match(st)
            if cm and not ln.startswith("#"):
                ck = part + f"제{cm.group(1)}장" + (f"의{cm.group(2)}" if cm.group(2) else "")
                heads.append((pos, ck, unicodedata.normalize("NFC", cm.group(3))))
            pos += len(ln) + 1
        chap: dict[str, tuple[str, str] | None] = {}
        titles: dict[str, str | None] = {}
        for a in arts:
            prev = [h for h in heads if h[0] < a.head[0]]
            if a.key not in chap:
                chap[a.key] = (prev[-1][1], prev[-1][2]) if prev else None
                titles[a.key] = a.title
        return cls(doc, lid, CF.doc_name(doc), arts, chap, titles)

    def art(self, key: str) -> CF.Art | None:
        for a in self.arts:
            if a.key == key:
                return a
        return None


def compact(name: str) -> str:
    s = "".join(unicodedata.normalize("NFC", name).split())
    return s[1:] if s.startswith("구") and len(s) > 2 else s


def precedent_topic(
    doc: Mapping[str, Any], laws_by_name: Mapping[str, LawDoc], listed: frozenset[str]
) -> tuple[str, str, LawDoc, str] | None | str:
    """판례 → (topic_key, 주제 글, 그 법령 문서, 첫 조 열쇠) · 목록 법령이 참조조문에 없으면 None · 있으나 조를 못 찾으면 "no_topic".
    주제 = 참조조문에서 읽은 **목록 안 첫 조**의 (법령, 장) — 장이 없는 법령은 (법령, 조)."""
    text = str(doc.get("text") or "")
    sec = CD.section_span(text, "참조조문")
    if sec is None:
        return None
    hit = False
    for _s, _e, name, art in CD.ref_mentions(text, *sec):
        ld = laws_by_name.get(compact(name))
        if ld is None or ld.law_id not in listed:
            continue
        hit = True
        if ld.art(art) is None:
            continue
        ch = ld.chapter_of.get(art)
        if ch is not None:
            return f"{ld.law_id}:{ch[0]}", ch[1], ld, art
        t = ld.title_of.get(art)
        return f"{ld.law_id}:{art}", t or f"{ld.name} {art}", ld, art
    return "no_topic" if hit else None


# ───────────────────────────── 변형 ─────────────────────────────


@dataclass
class EditCtx:
    """변형 대조 재료 — 원천 문서 글 · 같은 조(판례는 같은 문서) 글 · 대조 풀(정규화 문장 집합·이은 글) · 수치·벌칙·죄명 풀."""

    text: str
    scope: str  # 같은 조(법령) · 같은 문서 글(판례)
    pool_set: frozenset[str]
    pool_blob: str
    law_vals: Sequence[CF.Val] = ()
    penalties: Sequence[tuple[str, str]] = ()  # (조 열쇠, 벌칙 구) — 같은 법령의 다른 조
    art_key: str | None = None
    other_arts_blob: str = ""  # 같은 법령의 다른 조 본문(정규화 — 구성요건 대조)
    charges: Any = None  # cptdocs.ChargePool(판례 원천 전체)
    topic_charges: frozenset[str] = frozenset()
    doc_text: str = ""


def last_clause_start(st: str) -> int:
    i = max(st.rfind(","), st.rfind("，"))
    return i + 1 if i >= 0 else 0


def clause_of(st: str, a: int, b: int) -> tuple[int, int]:
    """[a, b) 를 담은 절 — 앞뒤 가장 가까운 「,」·문장 끝 사이(§22.5 ②)."""
    left = max(st.rfind(",", 0, a), st.rfind("，", 0, a))
    rs = [x for x in (st.find(",", b), st.find("，", b)) if x >= 0]
    return (left + 1 if left >= 0 else 0), (min(rs) if rs else len(st))


#: ★ 수치 바꾸기 — 원 값과 크기 비가 이 안인 값을 먼저(「10년 이하」→「50년 이하」 같은 법정형 밖 값은 법을 몰라도 찍힘 — 실데이터 법령 시트 표본)
VALUE_RATIO_MAX = 4.0


def edit_value(o: Origin, text: str, ec: EditCtx, seed: int) -> Edit | str:
    vals = CF.values_in(text, o.start, o.end)
    if not vals:
        return "no_value_site"
    split = False
    flat = "".join(ec.scope.split())
    for v in sorted(vals, key=lambda v: sha(f"exvs:{seed}:{o.key}:{v.start}")):
        before = text[max(0, v.start - 3) : v.start].rstrip()
        if before and before[-1] in CF.SPLIT_NUMBER_BEFORE:
            split = True
            continue
        me = CF._num_value(v)  # noqa: SLF001 — 4지 수치 꼴과 같은 값 열쇠
        pool: dict[str, CF.Val] = {}
        for w in ec.law_vals:
            if w.unit == v.unit and w.mult == v.mult and w.sp == v.sp and CF._num_value(w) != me:  # noqa: SLF001
                if len(w.num) > 1 and w.num.startswith("0"):
                    continue
                pool.setdefault(w.text, w)
        base = me[0]

        def near(t: str, pool: dict[str, CF.Val] = pool, base: float = base) -> int:
            x = CF._num_value(pool[t])[0]  # noqa: SLF001
            r = max(x, base) / max(min(x, base), 1e-9)
            return 0 if r <= VALUE_RATIO_MAX else 1

        for t in sorted(pool, key=lambda t: (near(t), sha(f"exv:{seed}:{o.key}:{v.start}:{t}"))):
            if "".join(t.split()) in flat:
                continue
            return Edit("value", (v.start, v.end), v.text, t)
    return "split_number" if split else "no_value_site"


def edit_modal(o: Origin, text: str, ec: EditCtx, seed: int) -> Edit | str:
    st = text[o.start : o.end]
    if o.unit_key is None and (MODAL_CASE_SKIP.search(st) or MODAL_CASE_FRAME.search(st)):
        return "no_modal_site"
    if MODAL_DISCOURSE.search(st):
        return "no_modal_site"
    for a, b in EX_MODAL_V1:
        if st.endswith(a + "."):
            at0 = o.end - 1 - len(a)
            if "다만" in st[last_clause_start(st) :]:
                return "modal_proviso"
            return Edit("modal", (at0, o.end - 1), a, b)
    return "no_modal_site"


def edit_conj(o: Origin, text: str, ec: EditCtx, seed: int) -> Edit | str:
    st = text[o.start : o.end]
    m = CONJ_END.search(st)
    if m is None:
        return "no_conj_site"
    hits = list(CONJ.finditer(st, 0, m.start()))
    if len(hits) != 1:
        return "no_conj_site"
    h = hits[0]
    w = h.group("w")
    # ★ 조건 절의 「또는」→「및」은 조건을 좁혀 여전히 참(「A 또는 B 이면 X」 ⟹ 「A 및 B 이면 X」) — 「및」→「또는」(조건을 넓힘 → 거짓)만(실데이터 법령 시트 표본 20 중 18 이 참)
    if w != "및":
        return "no_conj_site"
    pre = st[: h.start()]
    if (
        pre.count("(") > pre.count(")")
        or pre.count("（") > pre.count("）")
        or pre.count("「") > pre.count("」")
    ):
        return "no_conj_site"  # 괄호 안(「(… 및 …을 포함한다)」)
    # ★ 나열(「A, B 또는 C」「Aㆍ B 및 C」)·조문 참조(「제1항 및 제3항」)의 이음말은 참거짓이 갈리지 않음(실데이터 법령 시트 표본)
    before = st[max(0, h.start() - 25) : h.start()]
    after = st[h.end() : h.end() + 6]
    if CONJ_LIST.search(before) or CONJ_REF_BEFORE.search(before) or CONJ_REF_AFTER.match(after):
        return "no_conj_site"
    return Edit("conj", (o.start + h.start(), o.start + h.end()), w, CONJ_SWAP[w])


_AGENT_NAMES = sorted({n for g in EX_AGENTS_V1.values() for n in g}, key=lambda n: (-len(n), n))
AGENT_RE = re.compile(
    r"(?<![가-힣·ㆍ])(?P<name>"
    + "|".join(re.escape(n) for n in _AGENT_NAMES)
    + r")(?P<p>은|는|이|가)(?![가-힣])"
)
JOINT_BEFORE = re.compile(r"(?:또는|및|과|와|ㆍ|·|,)\s*$")


def _particle(name: str, p: str) -> str:
    b = has_batchim(name[-1])
    return ("은" if b else "는") if p in ("은", "는") else ("이" if b else "가")


def edit_agent(o: Origin, text: str, ec: EditCtx, seed: int) -> Edit | str:
    st = text[o.start : o.end]
    sites = []
    joint = False
    for m in AGENT_RE.finditer(st):
        name = m.group("name")
        if name == "검사" and not PROSECUTOR_CONTEXT.search(st):
            continue
        if JOINT_BEFORE.search(st[: m.start()]):
            joint = True
            continue
        sites.append(m)
    if not sites:
        return "agent_joint" if joint else "no_agent_site"
    scope_subj = {mm.group("name") for mm in AGENT_RE.finditer(ec.scope)}
    for m in sorted(sites, key=lambda m: sha(f"exas:{seed}:{o.key}:{m.start()}")):
        name = m.group("name")
        alts = [
            n
            for g in EX_AGENTS_V1.values()
            if name in g
            for n in g
            if n != name
            and not (name in COURT_SIDE and n in COURT_SIDE)
            and frozenset((name, n)) not in AGENT_SUPERSET
        ]
        for n in sorted(
            dict.fromkeys(alts), key=lambda n: sha(f"exa:{seed}:{o.key}:{m.start()}:{n}")
        ):
            if n in scope_subj:
                continue
            a0, a1 = o.start + m.start(), o.start + m.end()
            return Edit("agent", (a0, a1), m.group(0), n + _particle(n, m.group("p")))
    return "edit_true_elsewhere"


_ANT = {a: b for x, y in EX_ANTONYMS_V1 for a, b in ((x, y), (y, x))}
ANT_RE = re.compile(
    r"(?<![가-힣])(?P<w>" + "|".join(sorted(_ANT, key=lambda w: (-len(w), w))) + r")"
)


ANT_IDIOM_AFTER = re.compile(r"하고는|\s*(?:또는|및|이나|나)\s|[ㆍ·]")
ANT_COORD_BEFORE = re.compile(r"(?:또는|및|이나|ㆍ|·)\s*$")


FAULT_CONTEXT = re.compile(r"죄|벌|형|책임|배상|손해|범")
#: 받침에 따라 갈리는 조사 — (받침 없을 때, 있을 때). 「이」 뒤가 「다·라·고·며·므·나」(서술격)면 조사가 아님
PARTICLE_AFTER = re.compile(r"(?P<p>으로|은|는|을|를|과|와|로|이|가)(?![다라고며므나])")
PARTICLE_SWAP = {
    "은": ("는", "은"), "는": ("는", "은"), "을": ("를", "을"), "를": ("를", "을"), "과": ("와", "과"), "와": ("와", "과"),
    "이": ("가", "이"), "가": ("가", "이"), "으로": ("로", "으로"), "로": ("로", "으로"),
}  # fmt: skip


def edit_antonym(o: Origin, text: str, ec: EditCtx, seed: int) -> Edit | str:
    st = text[o.start : o.end]
    lc = last_clause_start(st)
    hits = []
    for m in ANT_RE.finditer(st, lc):
        w = m.group("w")
        nxt = st[m.end() : m.end() + 1]
        if nxt and nxt not in ANTONYM_NEXT and nxt not in ANTONYM_NEXT_EXTRA.get(w, frozenset()):
            continue
        # ★ 「…을 제외하고는」 관용 꼴 · 다른 낱말과 묶인 짝(「무효 또는 취소」「위법 또는 부당」)은 바꾸면 말이 안 됨(실데이터 법령 시트 표본)
        if ANT_IDIOM_AFTER.match(st, m.end()) or ANT_COORD_BEFORE.search(st[: m.start()]):
            continue
        hits.append(m)
    if not hits:
        return "no_polarity_site"
    if len(hits) > 1:
        return "polarity_ambiguous"
    m = hits[0]
    w = m.group("w")
    to = _ANT[w]
    # ★ 짝의 다른 쪽이 이미 문장에 있음(「고의 또는 중대한 과실」→「고의 또는 중대한 고의」) · 고의↔과실은 죄·벌·책임 맥락에서만(果實 오인) — 실데이터 법령 시트 표본
    if to in st:
        return "polarity_ambiguous"
    if w in ("고의", "과실") and not FAULT_CONTEXT.search(st):
        return "no_polarity_site"
    end = o.start + m.end()
    # ★ 받침이 다른 짝(고의↔과실 · 허용↔금지 · 포함↔제외)은 뒤 조사도 맞춰 바꿈(「고의과」 같은 틀린 말이 겉 단서가 되지 않게) — 바꾼 자리는 낱말 + 조사 한 구간
    pm = PARTICLE_AFTER.match(st, m.end())
    if pm is not None and has_batchim(w[-1]) != has_batchim(to[-1]):
        p = pm.group("p")
        end = o.start + pm.end("p")
        np_ = PARTICLE_SWAP[p][has_batchim(to[-1])]
        if p in ("으로", "로") and jong_rieul(to[-1]):
            np_ = "로"  # ㄹ 받침 뒤는 「로」(과실로)
        return Edit("antonym", (o.start + m.start(), end), w + p, to + np_)
    return Edit("antonym", (o.start + m.start(), end), w, to)


def edit_neg_drop(o: Origin, text: str, ec: EditCtx, seed: int) -> Edit | str:
    st = text[o.start : o.end]
    for rx, to in EX_NEG_DROP_V1:
        m = rx.search(st)
        if m is None:
            continue
        if rx.pattern.startswith("[가-힣]") and not jong_rieul(st[m.start()]):
            continue
        if neg_count(st[last_clause_start(st) :]) != 1:
            return "polarity_ambiguous"
        return Edit(
            "neg_drop", (o.start + m.start("site"), o.start + m.end("site")), m.group("site"), to
        )
    return "no_polarity_site"


def penalty_of(st: str) -> tuple[int, str] | None:
    """문장 → (벌칙 구 시작(문장 안), 벌칙 구) — 「…자는 N년 이하의 징역 또는 …에 처한다.」 꼴만."""
    if not st.endswith(PENALTY_END):
        return None
    body = st[: -len(PENALTY_END)]
    for m in PENALTY_HEAD.finditer(body):
        if m.start() > 0 and not body[m.start() - 1].isspace():
            continue
        pen = body[m.start() :]
        if all(ch in PENALTY_CHARS for ch in pen) and PENALTY_WORD.search(pen):
            return m.start(), pen
        break
    return None


def edit_penalty(o: Origin, text: str, ec: EditCtx, seed: int) -> Edit | str:
    st = text[o.start : o.end]
    got = penalty_of(st)
    if got is None:
        return "no_penalty_site"
    i, pen = got
    cons = nz(st[:i])
    if len(cons) >= 4 and cons in ec.other_arts_blob:
        return "penalty_shared"
    own = {nz(p) for k, p in ec.penalties if k == ec.art_key}
    own.add(nz(pen))
    alts = sorted(
        {p for k, p in ec.penalties if k != ec.art_key and nz(p) not in own},
        key=lambda p: sha(f"exp:{seed}:{o.key}:{p}"),
    )
    if not alts:
        return "no_penalty_site"
    return Edit("penalty_swap", (o.start + i, o.start + i + len(pen)), pen, alts[0])


def edit_charge(o: Origin, text: str, ec: EditCtx, seed: int) -> Edit | str:
    cp = ec.charges
    st = text[o.start : o.end]
    if cp is None or cp.pattern is None:
        return "no_charge_site"
    ms = list(cp.pattern.finditer(st))
    if not ms:
        return "no_charge_site"
    names = {m.group("name") for m in ms}
    others = [
        w
        for w in CD.CRIME_WORD.findall(cp.pattern.sub(" ", st))
        if not w.endswith(CD.CRIME_GENERIC_TAIL)
    ]
    if len(ms) > 1 or len(names) > 1 or others:
        return "multi_charge"
    m = ms[0]
    tail = re.split(r"[,，]", st[m.end() :], maxsplit=1)[0]
    if CD.NEGATION.search(CD.NEGATION_OK.sub("", tail)) is not None:
        return "negated"
    ans = m.group("name")
    ok = [
        n
        for n in cp.names
        if n in ec.topic_charges
        and n != ans
        and n not in ans
        and ans not in n
        and n not in ec.doc_text
    ]
    if not ok:
        return "too_few_options"
    fa = math.log(cp.freq.get(ans, CD.CHARGE_MIN_FREQ))
    best = sorted(
        ok, key=lambda n: (abs(math.log(cp.freq[n]) - fa), sha(f"exc:{seed}:{o.key}:{n}"))
    )[0]
    return Edit("charge", (o.start + m.start("name"), o.start + m.end("name")), ans, best)


EDIT_FNS = {
    "value": edit_value,
    "modal": edit_modal,
    "conj": edit_conj,
    "agent": edit_agent,
    "antonym": edit_antonym,
    "neg_drop": edit_neg_drop,
    "penalty_swap": edit_penalty,
    "charge": edit_charge,
}


def common_reason(e: Edit, o: Origin, text: str, ec: EditCtx) -> str | None:
    """공통 조건(§22.5) — 한 자리 · 부정 표지를 더하지 않음 · 다른 곳이 같은 말을 하지 않음(① 문장 ② 절)."""
    orig = text[o.start : o.end]
    new = e.apply(text, o)
    if new == orig or e.frm == e.to:
        return "edit_true_elsewhere"
    if neg_count(new) > neg_count(orig):
        return "neg_added"
    if nz(new) in ec.pool_set:
        return "edit_true_elsewhere"
    a = e.at[0] - o.start
    c0, c1 = clause_of(new, a, a + len(e.to))
    clause = nz(new[c0:c1])
    if clause and clause in ec.pool_blob:
        return "edit_true_elsewhere"
    return None


def sentence_edits(
    o: Origin, text: str, family: str, ec: EditCtx, seed: int
) -> tuple[list[Edit], dict[str, str]]:
    """문장 하나 → (가능한 변형 — 꼴 해시 순, 꼴 → 버림 이름)."""
    ok: list[Edit] = []
    why: dict[str, str] = {}
    for kind in EDITS_OF[family]:
        got = EDIT_FNS[kind](o, text, ec, seed)
        if isinstance(got, str):
            why[kind] = got
            continue
        r = common_reason(got, o, text, ec)
        if r is not None:
            why[kind] = r
            continue
        ok.append(got)
    ok.sort(key=lambda e: sha(f"exedit:{seed}:{o.key}:{e.kind}"))
    return ok, why


# ───────────────────────────── 겉 단서 ─────────────────────────────


def ngrams(s: str, n: int = ITEM_NGRAM) -> set[str]:
    t = nz(s)
    return {t[i : i + n] for i in range(max(0, len(t) - n + 1))} or {t}


def jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if (a or b) else 0.0


def item_cue_reason(texts: Sequence[str], key: int) -> str | None:
    """§22.7 문항 단위 ①~④ — 어기면 이름(장부에는 cue_reject 로 셈)."""
    lens = [len(t) for t in texts]
    k = lens[key]
    others = sorted(lens[:key] + lens[key + 1 :])
    if k > others[-1] and (k - others[-1]) > ITEM_LEN_GAP * others[-1]:
        return "length"
    if k < others[0] and (others[0] - k) > ITEM_LEN_GAP * others[0]:
        return "length"
    negs = [neg_count(t) > 0 for t in texts]
    if sum(negs) in (1, 3) and negs.count(negs[key]) == 1:
        return "negation"
    digs = [has_digit(t) for t in texts]
    if sum(digs) in (1, 3) and digs.count(digs[key]) == 1:
        return "digits"
    gs = [ngrams(t) for t in texts]
    for i in range(4):
        for j in range(i + 1, 4):
            if jaccard(gs[i], gs[j]) > ITEM_JACCARD_MAX:
                return "near_options"
    return None


def tokens_in(s: str) -> list[str]:
    return [t for t, rx in _TOKEN_RE.items() if rx.search(s)]


def surface_features(texts: Sequence[str]) -> list[tuple[str, ...]]:
    """보기마다 겉 특징 — 문항 안 길이 순위(1=가장 긺, 같으면 같은 순위) · 부정 표지 · 숫자 · 단서 낱말 유무."""
    lens = [len(t) for t in texts]
    out = []
    for t, n in zip(texts, lens, strict=True):
        rank = 1 + sum(1 for m in lens if m > n)
        f = [f"len{rank}", f"neg{int(neg_count(t) > 0)}", f"num{int(has_digit(t))}"]
        f += [f"tok:{w}" for w in tokens_in(t)]
        out.append(tuple(f))
    return out


def surface_baseline(items: Sequence[tuple[str, Sequence[tuple[str, ...]], int]]) -> float | None:
    """겉모양 기준선(§22.7 — 보기만 보고 풀기의 결정적 대리): 나이브 베이즈(라플라스 1)로 보기 점수, 문항 안 최고점을 고름.
    items = (문항 id, 보기 넷의 특징, 정답 자리). 문항 id sha256 짝·홀 2-겹 교차 정확도(같은 최고점이 여럿이면 1/동점 수)."""
    if not items:
        return None
    folds: list[list[tuple[str, Sequence[tuple[str, ...]], int]]] = [[], []]
    for it in items:
        folds[int(sha(it[0]), 16) % 2].append(it)
    right, total = 0.0, 0
    for k in (0, 1):
        train, test = folds[1 - k], folds[k]
        if not train or not test:
            continue
        pos: dict[str, int] = {}
        neg: dict[str, int] = {}
        npos = nneg = 0
        for _i, feats, key in train:
            for j, fs in enumerate(feats):
                d = pos if j == key else neg
                if j == key:
                    npos += 1
                else:
                    nneg += 1
                for f in fs:
                    d[f] = d.get(f, 0) + 1
        vocab = set(pos) | set(neg)

        def score(
            fs: Iterable[str], vocab: set[str] = vocab, pos=pos, neg=neg, npos=npos, nneg=nneg
        ) -> float:  # noqa: ANN001
            s = 0.0
            have = set(fs)
            for f in vocab:
                p1 = (pos.get(f, 0) + 1) / (npos + 2)
                p0 = (neg.get(f, 0) + 1) / (nneg + 2)
                s += math.log(p1 / p0) if f in have else math.log((1 - p1) / (1 - p0))
            return s

        for _i, feats, key in test:
            sc = [round(score(fs), 9) for fs in feats]
            best = max(sc)
            tops = [j for j, x in enumerate(sc) if x == best]
            right += (1.0 / len(tops)) if key in tops else 0.0
            total += 1
    return round(right / total, 6) if total else None


def wilson_upper(defects: int, n: int, z: float = 1.959964) -> float:
    """결함률 95% 상한(Wilson — 사람 결정 D2-0694 의 판정 식, 결함 0/80 → 0.0458)."""
    if n <= 0:
        return 1.0
    p = defects / n
    den = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c + r) / den


__all__ = [
    "EX_EDITS_V1",
    "EDITS_OF",
    "Edit",
    "EditCtx",
    "LawDoc",
    "NH",
    "Origin",
    "Sent",
]
