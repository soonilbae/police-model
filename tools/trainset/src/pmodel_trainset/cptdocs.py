# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, SLF001 — 모듈 한 글자 별칭(CF·D·QT·VN) · 같은 도구·기계 사본의 내부 함수
"""CPT 규칙 문답의 꼴 규칙 — 판례 꼴(§19.4 둘째 표)·구조 필드가 적은 원천 꼴(§19.4 셋째 표). 규칙 판 `cpt-rule-1`(구현 회차 8).

`cptforms` 와 같은 약속: 문서 하나 → 꼴 후보(규칙 판정 사유 포함). 좌표는 정제 문서 학습 쪽 보기 글의 코드포인트. 모델 호출 0.
정답은 원천 칸(사건명)·구간(참조조문·판결요지)·원문 문자열에서만, 거짓 진술은 코드가 한 곳만 바꿈.

**T7 과 같은 코드**: `holding_polarity` 는 `doctasks` 의 판시사항 나눔(`HOLDING_SECTION`·`SEGMENT`)·판정(`judge_polarity`)·질문 틀을 그대로 부른다(§19.11).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator, Mapping, Sequence
from typing import TYPE_CHECKING, Any

from . import cptforms as CF
from . import doctasks as D
from ._vendor.pmodel_verify import norms as VN

if TYPE_CHECKING:
    from .qatasks import StatuteIndex

# ───────────────────────────── 질문 틀(cpt-tmpl-1 의 회차 8 몫) ─────────────────────────────

Q_CITE = "다음 판시사항의 참조조문은 무엇입니까?\n{issue}"
Q_CITE_TF = "다음 판시사항 사건의 참조조문은 「{refs}」입니다. 맞습니까?\n{issue}"
Q_CASE = "다음 판시사항이 다룬 사건의 사건명은 무엇입니까?\n{issue}"
Q_PREC_PROVISO = (
    "다음 판시사항에 관한 판결요지에서 단서(「다만,」)가 정한 예외는 무엇입니까?\n{issue}"
)
Q_PREC_DEF = "다음 판시사항에 관한 판결요지에서 「{term}」의 뜻은 무엇입니까?\n{issue}"
Q_DOC_CLOZE = "「{name}」의 다음 문장에서 빈칸에 들어갈 값은 무엇입니까?\n{masked}"
Q_DOC_TF = "「{name}」에 따르면 다음 진술이 맞습니까?\n{statement}"
Q_DOC_PROVISO = "「{name}」의 다음 내용에 붙은 단서(「다만,」)가 정한 예외는 무엇입니까?\n{context}"
Q_DOC_LIST = "「{name}」에서 다음 문장에 이어지는 항목을 모두 쓰십시오.\n{head}"
Q_GLOSS = "「{name}」에서 「{term}」의 영문 약어는 무엇입니까?"

# ───────────────────────────── 규칙 상수 ─────────────────────────────

#: 참조조문의 조 수 — 「제N조」 셈(§19.4 둘째 표, 1~3 개일 때만)
REF_ART = re.compile(r"제\d+조")
REF_MIN, REF_MAX = 1, 3
#: 「구 …법」 표기(개정 전 법령) — 참거짓을 짓지 않음(TS-28)
OLD_LAW = re.compile(r"(?<![가-힣])구\s+[가-힣]")
#: 판시사항 극성 표지(질문에서 뗌 — 「극성 표지 뗌」)
ANY_MARKER = re.compile(r"\s*\((?:적극|소극)\)")
#: 정의 문장 끝 — 문장이 이 동사로 끝나야 함(「…을 말한다고 볼 수 있다」 같은 단정 아닌 문장은 뺌)
_DEF_END = r"\s*(?:을|를)?\s*(?:말한다|의미한다|뜻한다|일컫는다)\.?\s*$"
_DEF_PART = r"(?P<cop>이)?(?:란|라\s*함은|라고\s*함은)\s+(?P<phrase>.+?)"
#: 따옴표 안 용어(「“”‘’「」"'」) — 문장 어디서나
DEF_QUOTED = re.compile(r"[「“\"‘'](?P<term>[^」”\"’'\n]{1,30})[」”\"’']\s*" + _DEF_PART + _DEF_END)
#: 따옴표 없는 용어 — 문장 머리부터 조사 앞까지(명사구 ≤ 15자·띄어쓰기 ≤ 2)
DEF_PLAIN = re.compile(r"^(?P<term>\S.{0,40}?)" + _DEF_PART + _DEF_END)
TERM_MAX, TERM_SPACES = 15, 2
#: 용어 자리에 붙어 온 앞말(첫 낱말) — 이것으로 시작하면 용어를 못 뽑은 것(no_term)
TERM_STOP = frozenset(
    [
        "이",
        "그",
        "저",
        "본",
        "이러한",
        "그러한",
        "이와",
        "여기서",
        "여기에서",
        "이때",
        "이에",
        "즉",
        "또한",
        "그리고",
        "그러나",
        "따라서",
        "결국",
        "일반적으로",
        "흔히",
        "통상",
        "보통",
        "우선",
        "먼저",
        "특히",
        "다시",
        "한편",
        "다만",
        "위",
        "아래",
        "앞서",
        "이상의",
        "이하의",
        "여기서의",
        "이때의",
        "본건",
    ]
)
#: 용어 안 낱말(마지막 낱말 말고)이 이 조사로 끝나면 문장 조각이지 명사구가 아님
TERM_WORD_TAIL = re.compile(r"(?:은|는|을|를|이|가|에서|에게|으로|로|하면|하자면|에|도|만|와|과)$")
#: 수치 꼴의 규범 문장 규칙(§19.4 셋째 표 — 통계·조사 결과 문장을 뺌)
NORMATIVE = re.compile(r"하여야|할 수 있|하여서는|아니 된다|한다\.")
#: 문장 끝 표지 — 줄이 이것으로 끝나면 잘린 줄이 아님
SENT_END = re.compile(r"(?:[.?!:]|다|요)[\"'”’」』)\]>]*\s*$")
#: 줄 머리 표지(목록·글머리) — 이것으로 시작하는 줄은 새 단락(앞 줄이 잘려 이어지는 자리가 아님)
LINE_HEAD_MARK = re.compile(
    r"^[ \t]*(?:#|\||- |[•○◦▶▷□■※◎●·∙]|\d+[.)]|[①-⑳]|[가나다라마바사아자차카타파하][.)]|\(\d+\)|\([가-하]\))"
)
#: 「다만」 앞 글이 표지 조각뿐인가(「2)」·「다)」·「(나)」·「- 」)
LEAD_ONLY_MARK = re.compile(r"[\s\-•○◦▶□■※]*(?:\(?[0-9a-zA-Z가-힣]{1,2}[.)]\s*)*")
#: 잘린 줄 뒤 줄이 이 문장부호로 시작해도 이어지는 글(「…판시 성」 ⏎ 「, 2 ,」 — 019 실데이터)
WRAP_CONT_PUNCT = frozenset(",.)」』”’·:;%~")
#: 쪽 줄바꿈으로 잘린 줄의 길이 하한 — PDF 한 줄(판결문 40~60 자)보다 짧은 줄은 제목·글머리로 봄
WRAP_MIN_CHARS = 20


def complete(st: str) -> bool:
    return SENT_END.search(st) is not None


def wrapped_lines(text: str) -> set[int]:
    """쪽 줄바꿈에서 잘린 줄의 시작 자리 — 끝 표지 없이 한글·숫자·쉼표로 끝나는 20 자 이상의 본문 줄이고, 다음 빈 줄 아닌 줄이 표지 없이 한글로 시작함
    (AI Hub 019 판결문은 PDF 한 줄이 한 문단 — 「…임대차기간이 만」 ⏎ 「료한 후 …」). 머리줄·표 칸·목록 줄은 잘린 줄로 보지 않음."""
    lines: list[tuple[int, str]] = []
    pos = 0
    for ln in text.split("\n"):
        if ln.strip():
            lines.append((pos, ln))
        pos += len(ln) + 1
    out: set[int] = set()
    for (p0, a), (_p1, b) in zip(lines, lines[1:], strict=False):
        sa, sb = a.strip(), b.lstrip()
        last = sa[-1]
        if (
            len(sa) >= WRAP_MIN_CHARS
            and not complete(sa)
            and not a.lstrip().startswith(
                ("#", "|")
            )  # 목록 줄 자체는 잘릴 수 있음(「1. … 불합」 ⏎ 「리하다고 …」) — 머리줄·표 칸만 뺌
            and ("가" <= last <= "힣" or last.isdigit() or last == ",")
            and ("가" <= sb[0] <= "힣" or sb[0] in WRAP_CONT_PUNCT)
            and LINE_HEAD_MARK.match(b) is None
        ):
            out.add(p0)
    return out


def _line_start(text: str, pos: int) -> int:
    return text.rfind("\n", 0, pos) + 1


def _prev_line_start(text: str, ls: int) -> int | None:
    """ls 줄 앞의 빈 줄 아닌 줄의 시작 자리(없으면 None)."""
    pos = ls - 1
    while pos > 0:
        ps = text.rfind("\n", 0, pos) + 1
        if text[ps:pos].strip():
            return ps
        pos = ps - 1
    return None


def sentence_whole(text: str, s: CF.Sent, wrapped: set[int]) -> tuple[bool, bool]:
    """(끝이 온전함, 시작이 온전함) — 끝: 문장이 잘린 줄의 끝에서 끝나지 않음 · 시작: 줄 머리(표지 뒤)에서 시작하면 앞 줄이 잘린 줄이 아님."""
    ls = _line_start(text, s.start)
    le = text.find("\n", s.end)
    le = len(text) if le < 0 else le
    end_ok = not (ls in wrapped and not text[s.end : le].strip())
    pre = text[ls : s.start]
    at_head = not pre.strip() or CF.LINE_MARK.fullmatch(pre) is not None
    prev = _prev_line_start(text, ls) if at_head else None
    start_ok = prev is None or prev not in wrapped
    return end_ok, start_ok


#: 목록 머리 문장(§19.4 셋째 표) — 또는 「:」 로 끝남
DOC_LIST_HEAD = re.compile(r"다음과 같다|다음 각 호|다음 각 목|다음 사항")
DOC_LIST_ITEM_MAX = 80
#: 목록 줄 — (들여쓰기)(「- 」)?(번호 표지)? 본문. 표지 갈래: 「-」·숫자·원문자·한글·괄호 숫자
DOC_ITEM = re.compile(
    r"^(?P<ind>[ \t]*)(?P<dash>- )?(?P<mk>\d+\.|[①-⑳]|[가나다라마바사아자차카타파하]\.|\(\d+\))?\s*(?P<body>.*)$"
)
#: 영문 약어 — 한글 용어 2~15자(앞이 한글이 아님) + 괄호 안 로마자 약어 2~10자(대문자로 시작 · ★ 소문자 없음·대문자 둘 이상 — 「경찰(Police)」·「포토샵(PhotoShop)」
#: 같은 풀이말·상표 표기를 약어로 세지 않음, 실데이터 매뉴얼 표본에서 봄)
GLOSS = re.compile(r"(?<![가-힣])(?P<term>[가-힣]{2,15})\((?P<abbr>[A-Z][A-Z0-9&.\-]{1,9})\)")
GLOSS_MIN_UPPER = 2
#: ★ 용어가 명사구의 머리여야 함(실데이터 매뉴얼 표본 30 에서 약어 짝의 절반이 틀림 — 「평가 척도(VTS)」·「국제전기전자 학회(IEEE)」처럼 긴 이름의
#: 끝 낱말만 잡힘): 용어 바로 앞이 띄어쓰기면 그 앞 낱말이 조사·문장부호로 끝나야 함(「미국의 연방수사국(FBI)」 받음 · 「평가 척도(VTS)」 버림)
GLOSS_PREV_JOSA = re.compile(
    r"(?:[^가-힣\s]|의|은|는|이|가|을|를|에|에서|와|과|및|로|으로|도|란|며|고|서)\s+$"
)


def gloss_head(pre: str) -> bool:
    """약어 용어 앞 글(같은 문장) — 비었거나(문장 머리) 한글·띄어쓰기 아닌 글자로 끝나거나(괄호·따옴표 뒤) 조사·문장부호 + 띄어쓰기로 끝나면 명사구의 머리."""
    if not pre.strip():
        return True
    if not pre[-1].isspace():
        return True  # GLOSS 의 뒤돌아보기가 앞 글자가 한글이 아님을 이미 보장
    return GLOSS_PREV_JOSA.search(pre) is not None


#: ★ 이름의 머리말로만 쓰이는 일반 낱말 — 혼자서는 약어의 풀이가 아님(「시스템(FDS16)」·「코드(OPCODE)」·「척도(VTS)」)
GLOSS_GENERIC = frozenset(
    (
        "시스템", "코드", "척도", "학회", "감지", "정보", "장치", "기술", "방식", "모델", "프로그램", "서비스", "단계", "센터",
        "기관", "위원회", "협회", "연구소", "제도", "사업", "계획", "기구", "단체", "조직", "부서", "프로토콜", "기법", "검사",
        "평가", "지수", "인증", "번호", "표준", "규격", "장비", "기록", "자료", "체계", "방법", "절차", "회의", "협약", "조약",
    )
)  # fmt: skip
#: 참조조문의 열거 표지(「[1]」·「가.」) — 같은 길이의 나눔표로 바꿔 법령 이름에 섞이지 않게(좌표 보존)
_ENUM = D.REF_ENUM


def _final(ch: str) -> bool:
    """한글 끝 글자에 받침이 있나."""
    return "가" <= ch <= "힣" and (ord(ch) - 0xAC00) % 28 != 0


def _term_of(m: re.Match[str], quoted: bool) -> str | None:
    """정의 정규식의 용어 — 따옴표 없는 용어는 명사구 규칙(≤ 15자·띄어쓰기 ≤ 2·앞말 없음)에 맞을 때만. 「이」 가 용어의 끝 글자인지(「아이란」) 받침으로 가름."""
    term = D.LEADING_MARK.sub(
        "", m.group("term").strip()
    ).strip()  # 판결요지 「[1] 사전선거운동」 의 항목 표지(검증 WARN)
    if m.group("cop") and term and "가" <= term[-1] <= "힣" and not _final(term[-1]):
        term += "이"  # 받침 없는 한글 뒤 「이란」 의 「이」 는 용어의 글자(「아이」+「란」) — 괄호·따옴표 뒤의 「이」 는 조사
    words = term.split()
    if quoted:
        return (
            term if term and words[0] not in TERM_STOP else None
        )  # 따옴표 안이 「그 …」 로 시작 — 앞 글을 가리키는 구절(검증 WARN)
    if (
        not term
        or len(term) > TERM_MAX
        or len(words) - 1 > TERM_SPACES
        or words[0] in TERM_STOP
        or any(TERM_WORD_TAIL.search(w) for w in words[:-1])
        or re.search(
            r"[,.;:!?·「」“”\"‘’'<>『』]", term
        )  # 따옴표 짝이 어긋난 용어(「‛…’이란」)·문장부호
        or not re.search(r"[가-힣A-Za-z]", term)
    ):
        return None
    return term


def definition_match(st: str) -> tuple[re.Match[str], str | None] | None:
    """한 문장 → (정의 정규식 맞음, 용어 | None(못 뽑음)). 따옴표 용어를 먼저 봄."""
    m = DEF_QUOTED.search(st)
    if m is not None:
        return m, _term_of(m, True)
    m = DEF_PLAIN.match(st)
    if m is not None:
        return m, _term_of(m, False)
    return None


#: 정의 구절 안에 다른 정의(「…을 말하고, ‘비용’이란 …」)가 이어짐 — 한 문장에 정의 둘, 구절을 하나로 자를 수 없음(no_term — 판례 표본에서 봄)
DEF_INNER = re.compile(r"말하[고며]|의미하[고며]|뜻하[고며]|일컬|(?:이)?란\s|라\s*함은")


def _def_reason(
    term: str | None, phrase: str, question: str, answer: str, table: bool
) -> str | None:
    return (
        "table_line"
        if table
        else "no_term"
        if term is None
        or not CF._balanced(term)
        or not CF._balanced(phrase)
        or "라 한다" in term
        or DEF_INNER.search(phrase) is not None
        else "delegated_term"
        if CF.DELEGATED.search(term)
        else "refers_elsewhere"
        if CF.REFERS.search(phrase)
        else "too_long"
        if len(phrase) > CF.ANSWER_MAX
        else "answer_in_prompt"
        if CF.in_question(answer, question)
        else None
    )


def _proviso_answer(st: str, m: re.Match[str]) -> str:
    ans = st[m.end() :].rstrip()
    return ans[:-1] if ans.endswith(".") else ans


def _proviso_reason(ans: str, question: str, table: bool) -> str | None:
    return (
        "table_line"
        if table
        else "no_context"
        if not _quotes_ok(ans)
        else "too_long"
        if len(ans) > CF.PROVISO_MAX
        else "too_short"
        if len(ans) < CF.PROVISO_MIN
        else "answer_in_prompt"
        if CF.in_question(ans, question)
        else None
    )


def _quotes_ok(s: str) -> bool:
    """괄호·낫표·따옴표 짝이 맞나 — 단서 답이 인용된 조문 속 「다만」 이라 닫는 따옴표·「…고 규정하고 있으므로,」 가 붙거나 괄호 속에서 시작하면 거짓
    (판례 단서 약 30%·논문 단서 22% 가 그 꼴 — 검증 WARN)."""
    if not CF._balanced(s):
        return False
    return s.count("“") == s.count("”") and s.count("‘") == s.count("’") and s.count('"') % 2 == 0


# ───────────────────────────── 판례 ─────────────────────────────


def section_span(text: str, name: str) -> tuple[int, int] | None:
    """`## 판시사항`·`## 판결요지`·`## 참조조문` 구간 → 앞뒤 공백 뺀 [start, end)(없거나 비면 None) — doctasks.section 과 같은 정규식."""
    m = D.SECTION[name].search(text)
    if m is None:
        return None
    s, e = m.span(1)
    seg = text[s:e]
    if not seg.strip():
        return None
    return s + len(seg) - len(seg.lstrip()), e - (len(seg) - len(seg.rstrip()))


def _items(sec_text: str, base: int) -> list[tuple[int, int]]:
    """구간 글 → 항목(「[k]」·「가.」 표지로 나눔 — doctasks.segments 와 같은 자름)의 문서 좌표."""
    cuts = [0] + [m.start() for m in D.SEGMENT.finditer(sec_text)] + [len(sec_text)]
    out = []
    for a, b in zip(cuts, cuts[1:], strict=False):
        seg = sec_text[a:b]
        st = seg.strip()
        if st:
            s = base + a + len(seg) - len(seg.lstrip())
            out.append((s, s + len(st)))
    return out


def holding_items(text: str) -> list[tuple[int, int]]:
    """판시사항 항목의 문서 좌표 — build T7(`doctasks.precedent_cands`)과 같은 구간·같은 자름(차례 = 판시사항#k)."""
    out: list[tuple[int, int]] = []
    for m in D.HOLDING_SECTION.finditer(text):
        out += _items(m.group(1), m.start(1))
    return out


def issue_of(seg: str) -> str:
    """판시사항 항목 → 질문에 줄 쟁점 글(앞 표지·극성 표지를 뗌)."""
    return ANY_MARKER.sub("", D.LEADING_MARK.sub("", seg)).strip()


def ref_mentions(text: str, s: int, e: int) -> list[tuple[int, int, str, str]]:
    """참조조문 구간 → 조 언급 (시작, 끝, 법령 이름, 조 열쇠) — 검증기 `article-1`(norms.article_keys)과 같은 이름 잇기(앞 언급의 이름·「같은 법」), 좌표는 문서."""
    seg_text = _ENUM.sub(lambda m: "/" + " " * (len(m.group(0)) - 1), text[s:e])
    out = []
    prev, pos = "", 0
    for m in VN._ART.finditer(seg_text):
        before = seg_text[pos : m.start()]
        pos = m.end()
        if VN._ANNEX.search(before[-6:] if len(before) > 6 else before):
            continue
        name = VN._law_name(before)
        sm = VN._SAME_LAW.match(name)
        if sm:
            name = prev + (sm.group(1) or "")
        elif not name:
            name = prev
        art = f"제{int(m.group(1))}조" + (f"의{int(m.group(2))}" if m.group(2) else "")
        out.append((s + m.start(), s + m.end(), name, art))
        prev = name
    return out


def prec_doc_cands(
    doc: Mapping[str, Any], forms: set[str], seed: int, statute: StatuteIndex | None
) -> Iterator[CF.Cand]:
    """판례 문서 하나 → 꼴 후보(§19.4 둘째 표). 질문 = 판시사항 글(사건 이름이 아니라 쟁점으로 부름)."""
    did, src, text = str(doc["id"]), str(doc.get("source")), str(doc.get("text") or "")
    meta = (doc.get("metadata") or {}).get("src") or {}
    items = holding_items(text)
    issue1 = issue_of(text[items[0][0] : items[0][1]]) if items else ""
    no_issue = len(issue1) < D.MIN_ISSUE_CHARS
    cands: list[CF.Cand] = []
    if "holding_polarity" in forms:
        for k, (s, e) in enumerate(items, 1):
            c = CF.Cand("holding_polarity", did, src, f"판시사항#{k}", (s, e))
            why, ans, issue = D.judge_polarity(text[s:e])
            c.reason = why
            if why is None:
                opts = list(D.POLARITY_OPTIONS)
                c.question = D.POLARITY_TMPL.format(issue=issue)
                c.answer = str(ans)
                c.options = opts
                c.key = D.LETTERS[opts.index(str(ans))]
                c.near_opts = opts
            cands.append(c)
    ref = section_span(text, "참조조문")
    if forms & {"cited_article", "cited_article_truefalse"}:
        ev = ref or (0, 0)
        reftext = text[ev[0] : ev[1]]
        n = len(REF_ART.findall(reftext))
        base = (
            "no_title"
            if no_issue
            else "section_missing"
            if ref is None
            else "ref_count"
            if not REF_MIN <= n <= REF_MAX
            else "too_long"
            if len(reftext) > CF.ANSWER_MAX
            else None
        )
        if "cited_article" in forms:
            c = CF.Cand("cited_article", did, src, None, ev)
            c.question, c.answer = Q_CITE.format(issue=issue1), reftext
            c.reason = base or ("answer_in_prompt" if CF.in_question(reftext, c.question) else None)
            cands.append(c)
        if "cited_article_truefalse" in forms:
            cands.append(_cited_tf(text, did, src, ev, reftext, issue1, base, seed, statute))
    if "case_name" in forms:
        name = meta.get("사건명")
        name = unicodedata.normalize("NFC", name) if isinstance(name, str) else ""
        ok = bool(name.strip()) and text.startswith("# ") and text[2 : 2 + len(name)] == name
        ev = (2, 2 + len(name)) if ok else (0, 0)
        c = CF.Cand("case_name", did, src, None, ev)
        c.question, c.answer = Q_CASE.format(issue=issue1), name
        c.reason = (
            "no_title"
            if no_issue
            else "section_missing"
            if not ok
            else "too_long"
            if len(name) > CF.ANSWER_MAX
            else "answer_in_prompt"
            if CF.in_question(name, c.question)
            else None
        )
        cands.append(c)
    summ = section_span(text, "판결요지")
    if summ is not None and forms & {"proviso", "definition"}:
        cands += list(_summary_cands(text, did, src, summ, items, forms))
    CF._definition_ambiguity(cands)
    CF._same_question(cands)
    yield from cands


def _cited_tf(
    text: str, did: str, src: str, ev: tuple[int, int], reftext: str, issue: str, base: str | None,
    seed: int, statute: StatuteIndex | None,
) -> CF.Cand:  # fmt: skip
    """참조조문 참거짓 — 같은 법령 이름의 **다른 조**로 한 곳만 바꿈, 그 조가 statute 의 같은 이름 법령 문서(하나)에 실제로 있을 때만.
    거짓을 지을 수 없는 참조조문(「구 …법」·이름을 못 읽음·statute 없음·대상 없음·충돌)은 참 진술도 내지 않음(참:거짓 1:1 — ★ 설계 범위)."""
    c = CF.Cand("cited_article_truefalse", did, src, None, ev)
    c.answer = CF.TRUE
    if base is not None:
        c.reason = base
        return c
    got: tuple[tuple[int, int], str] | None = None
    collided = False
    if (
        OLD_LAW.search(reftext) is None
        and D.reference_keys(reftext)[1] is None
        and statute is not None
    ):
        ms = ref_mentions(text, ev[0], ev[1])
        have = {(nm, art) for _a, _b, nm, art in ms}
        compact_ref = "".join(reftext.split())
        # 바꿀 언급 = 해시 순으로 처음 바꿀 수 있는 것(진술 판과 무관하게 같은 자리 — 참·거짓이 같은 target)
        for a, b, nm, art in sorted(
            ms, key=lambda x: CF.sha(f"tfp:{seed}:{ev[0]}-{ev[1]}:{x[0]}-{x[1]}")
        ):
            sts = statute.by_name.get(nm) or []
            if len(sts) != 1:
                continue  # statute 에 그 이름의 법령 문서가 없거나 둘 이상 — 「같은 법령 문서」가 하나로 안 정해짐
            slot = f"{ev[0]}-{ev[1]}:{a}-{b}"
            alts = sorted(
                (
                    k
                    for k, a0 in sts[0].arts.items()
                    if k != art and (nm, k) not in have and not a0.body.strip().startswith("삭제")
                ),
                key=lambda k: CF.sha(f"tfv:{seed}:{slot}:{k}"),
            )
            news = [
                k for k in alts if k not in compact_ref
            ]  # 바꾼 조 글이 참조조문에 이미 있으면 참일 수 있음(tf_collision)
            if news:
                got = ((a, b), news[0])
                break
            collided = collided or bool(alts)
    if got is None:
        c.reason = "tf_collision" if collided else "tf_no_target"
        return c
    (a, b), new = got
    c.target = (a, b)
    slot = f"{ev[0]}-{ev[1]}:{a}-{b}"
    c.truth = "t" if int(CF.sha(f"tf:{seed}:{slot}")[-1], 16) % 2 == 0 else "f"
    stmt = reftext if c.truth == "t" else text[ev[0] : a] + new + text[b : ev[1]]
    c.question = Q_CITE_TF.format(refs=stmt, issue=issue)
    c.answer = CF.TRUE if c.truth == "t" else CF.FALSE
    return c


def _summary_cands(
    text: str, did: str, src: str, summ: tuple[int, int], items: list[tuple[int, int]], forms: set[str]
) -> Iterator[CF.Cand]:  # fmt: skip
    """판결요지의 「다만,」 문장·정의 문장(근거 = 판결요지 안의 한 문장). 질문의 쟁점 = 판결요지 항목 k 와 짝인 판시사항 항목 k(항목 수가 같을 때) ·
    판시사항이 한 항목이면 그 항목 · 그 밖은 판시사항 전체(극성 표지 뗌)."""
    sitems = _items(text[summ[0] : summ[1]], summ[0])
    whole = " ".join(issue_of(text[s:e]) for s, e in items)

    def issue_at(pos: int) -> str:
        k = next((i for i, (s, e) in enumerate(sitems) if s <= pos < e), None)
        if k is not None and len(sitems) == len(items):
            return issue_of(text[items[k][0] : items[k][1]])
        if len(items) == 1:
            return issue_of(text[items[0][0] : items[0][1]])
        return whole

    for s in _strip_enum(CF.sentences(text, summ), text):
        st = text[s.start : s.end]
        table = "|" in s.line
        issue = issue_at(s.start)
        no_issue = len(issue) < D.MIN_ISSUE_CHARS
        if "proviso" in forms:
            m = CF.PROVISO.search(st)
            if m is not None:
                c = CF.Cand("proviso", did, src, None, (s.start, s.end))
                ans = _proviso_answer(st, m)
                c.question, c.answer = Q_PREC_PROVISO.format(issue=issue), ans
                c.reason = "no_title" if no_issue else _proviso_reason(ans, c.question, table)
                yield c
        if "definition" in forms:
            got = definition_match(st)
            if got is not None:
                m, term = got
                phrase = m.group("phrase").strip()
                c = CF.Cand(
                    "definition",
                    did,
                    src,
                    None,
                    (s.start + m.start(), s.start + m.end()),
                    defn=(term or "", phrase),
                )
                c.question = Q_PREC_DEF.format(term=term or "", issue=issue)
                c.answer = phrase
                c.reason = (
                    "no_title" if no_issue else _def_reason(term, phrase, c.question, phrase, table)
                )
                yield c


def _strip_enum(sents: Sequence[CF.Sent], text: str) -> list[CF.Sent]:
    """문장 머리의 항목 표지(「[1]」·「가.」)를 뗌 — 판결요지는 한 줄에 「[1] … [2] …」 로 이어 씀."""
    out = []
    for s in sents:
        m = D.LEADING_MARK.match(text, s.start, s.end)
        st = s.start + (m.end() - m.start() if m else 0)
        if st < s.end:
            out.append(CF.Sent(st, s.end, s.line, s.para))
    return out


# ───────────────────────────── 구조 필드가 적은 원천 ─────────────────────────────


#: 이름으로 쓰는 머리줄 길이 상한(★ 설계 범위) — 매뉴얼 정제 글의 첫 `# ` 줄이 본문이 머리줄로 렌더된 긴 줄(「C. 범인의 이동동선 - 5. 22. 05:00 …」 수백 자)·깨진 영문
#: 머리글인 문서가 있어(실데이터 표본) 그런 줄은 이름이 아님 — 다음 차례(가장 가까운 앞 머리줄)로 넘어감
NAME_MAX = 50


def headings(text: str) -> tuple[str, list[tuple[int, str]]]:
    """문서 첫 `# ` 머리줄의 글 · 모든 머리줄(`#`~`######`)의 (자리, 글) — 질문 머리의 이름(§19.4 공통). NAME_MAX 자 넘는 머리줄은 이름으로 쓰지 않음."""
    first = ""
    seen_h1 = False
    heads: list[tuple[int, str]] = []
    pos = 0
    for ln in text.split("\n"):
        m = re.match(r"^(#{1,6})\s+(.*\S)\s*$", ln)
        if m:
            t = unicodedata.normalize("NFC", m.group(2).strip().strip("#").split("#")[0].strip())
            ok = bool(t) and len(t) <= NAME_MAX
            if ok:
                heads.append((pos, t))
            if not seen_h1 and m.group(1) == "#":
                seen_h1 = True  # 첫 `# ` 줄만 문서 이름 — 이름으로 못 쓰면 뒤의 `# ` 줄로 바꾸지 않고 가까운 앞 머리줄로
                first = t if ok else ""
        pos += len(ln) + 1
    return first, heads


# ── AI Hub 판결류의 이름(사람 결정 D2-0536 ② — 회차 9) ──
#: 문서 첫 `# ` 머리줄은 이 원천들에서 「판례 316312」·「법령 009374」·「[사건번호]」 같은 번호라 이름이 아님 → 문서 안 사건명 칸만 씀. 칸이 없으면 이름 없음(no_title)
#: 019 판결문 머리: 「<사건명> (판례, <사건번호>)」 줄(긴 이름은 「...」 로 잘림)
_J019_SHORT = re.compile(r'^"?(?P<name>.+?)"?\s*\(판례,\s*(?P<no>.+?)\)\s*$')
_J_DATE = re.compile(r"\d{4}\.\s*\d{1,2}\.\s*\d{1,2}\.")
#: 헌법재판소 결정례 「## 전문」 머리: 「<사건명> ⏎ (전원재판부 …」 또는 「사 건 <헌재 사건번호>[, …] <사건명>」
_JDEC_PANEL = re.compile(r"^\(\s*(?:전원재판부|지정재판부|제\s*\d\s*지정재판부)")
_JDEC_NO = r"\d{2,4}\s*헌\s*[가-힣]{1,2}\s*\d+"
#: 사건번호 열(「2019헌바47, 386, 2019헌바81(병합)」 — 같은 앞자리를 줄인 번호·병합 표지 포함) 뒤가 사건명
_JDEC_CASE = re.compile(
    rf"^사\s*건\s+{_JDEC_NO}(?:\s*[,·]\s*(?:\d{{2,4}}\s*헌\s*[가-힣]{{1,2}}\s*)?\d+)*(?:\s*\(병합\))?\s*[,·]?\s*(?P<name>[^\s,·].*)$"
)
#: 결정례 사건명 뒤 같은 줄에 붙은 당사자 칸(「… 위헌확인 청 구 인 이 ○ 자」 — data-engineer 회차 9 검증)
_JDEC_PARTY = re.compile(r"\s*(?:피\s*)?청\s*구\s*인\b.*$|\s*제\s*청\s*법\s*원.*$")
#: 019 판결문 머리의 다른 꼴 — 「사 건 [⏎] <사건번호> <사건명>」 · 「<사건명>, 미간행|각공…|공…」(법원 공보 표기 앞)
_J019_CASE = re.compile(r"^사\s*건\s*(?P<rest>.*)$")
_J019_PUB = re.compile(r"^(?P<name>.+?)\s*,\s*(?:미간행|각공|공\d)")
_HANGUL = re.compile(r"[가-힣]")


def _nz(s: str) -> str:
    return re.sub(r"\s", "", s)


def _first_lines(text: str, start: int, k: int) -> list[str]:
    out: list[str] = []
    for ln in text[start:].split("\n"):
        if ln.strip():
            out.append(ln.strip())
            if len(out) >= k:
                break
    return out


def _text_name(s: str) -> str:
    """본문에서 뽑은 사건명 후보 → 이름(따옴표 뗌 · 한글이 있고 NAME_MAX 자 이하 · 머리 칸 글자가 섞이지 않음). 못 쓰면 빈 글."""
    nm = unicodedata.normalize("NFC", s.strip().strip('"“”').strip().rstrip(",·").strip())
    return nm if nm and _HANGUL.search(nm) and len(nm) <= NAME_MAX and "(판례," not in nm else ""


def _name_019(text: str, stem: str) -> str:
    """019 판결문(PDF 렌더) 머리의 사건명 칸: 법원 줄(법원·선고일·사건번호 — 사건번호 = 원천 칸 file_stem) 바로 앞 줄이 사건명 칸의 시작이면 그 줄
    (앞앞 줄이 문서 머리·「법제처 …」 줄·「(판례, 사건번호)」 줄 — 아니면 여러 줄로 감긴 이름이라 줄 하나로 못 씀), 아니면 「<사건명> (판례, <사건번호>)」 줄의 이름
    (「...」 로 잘렸으면 없음)."""
    ls = _first_lines(text, 0, 9)
    ls = ls[1:] if ls and ls[0].startswith("#") else ls
    no = _nz(stem)
    if not no:
        return ""
    court = next(
        (
            i
            for i, x in enumerate(ls)
            if no in _nz(x).rstrip("]") and _J_DATE.search(x) and "," in x
        ),
        None,
    )
    short = next(
        (i for i, x in enumerate(ls) if (m := _J019_SHORT.match(x)) and _nz(m.group("no")) == no),
        None,
    )
    if court is not None and court >= 1:
        prev2 = ls[court - 2] if court >= 2 else None
        if prev2 is None or prev2.startswith("법제처") or short == court - 2:
            got = _text_name(ls[court - 1])
            if got:
                return got
    if short is not None:
        m = _J019_SHORT.match(ls[short])
        s = m.group("name").strip() if m else ""
        got = "" if s.endswith("...") else _text_name(s)
        if got:
            return got
    # 「사 건 <사건번호> <사건명>」(같은 줄 또는 「사 건」 다음 줄) — 사건번호 조각이 원천 칸 file_stem 의 앞부분일 때만
    for i, x in enumerate(ls):
        m = _J019_CASE.match(x)
        if m is None:
            continue
        rest = m.group("rest").strip() or (ls[i + 1] if i + 1 < len(ls) else "")
        mm = re.match(r"^(\S*\d\S*)\s+(.+)$", rest)
        if mm and _nz(mm.group(1)) and no.startswith(_nz(mm.group(1)).rstrip(",")):
            got = _text_name(mm.group(2))
            if got:
                return got
    # 「<사건명>, 미간행」·「<사건명>, 각공2009상,612」(법원 공보 표기 앞 글)
    for x in ls:
        m = _J019_PUB.match(x)
        if m and not _J_DATE.search(m.group("name")) and no not in _nz(m.group("name")):
            got = _text_name(m.group("name"))
            if got:
                return got
    return ""


def _name_decision(text: str) -> str:
    """헌법재판소 결정례(형사·행정 lawqa_decision) 「## 전문」 머리의 사건명 칸."""
    i = text.find("\n## 전문\n")
    if i < 0:
        return ""
    ls = _first_lines(text, i + len("\n## 전문\n"), 6)
    if len(ls) >= 2 and _JDEC_PANEL.match(ls[1]) and not ls[0].startswith(("【", "(", "#")):
        return _text_name(ls[0])
    for x in ls:
        m = _JDEC_CASE.match(x)
        if m:
            return _text_name(_JDEC_PARTY.sub("", m.group("name")))
    return ""


def judgment_name(doc: Mapping[str, Any]) -> str:
    """AI Hub 판결류 문서 → 질문 머리의 이름(§19.4 공통 — D2-0536 ②). 115 = 원천 칸 `metadata.src.사건명`(그대로 — 길이 상한 없음) ·
    019 = 판결문 머리의 사건명 칸 · 형사·행정 결정례 = 「## 전문」 머리의 사건명 칸 · 형사·행정의 판례·법령·해석례 = 문서 안에 사건명·법령명 칸이 없음 → 빈 글(no_title)."""
    md = doc.get("metadata") or {}
    src = md.get("src") or {}
    text = str(doc.get("text") or "")
    if "사건명" in src:
        v = src.get("사건명")
        s = unicodedata.normalize("NFC", str(v).strip()) if v is not None else ""
        return "" if s in ("", "None") else s
    kind = md.get("doc_kind")
    if kind == "p019_judgment":
        return _name_019(text, str(src.get("file_stem") or ""))
    if kind == "lawqa_decision":
        return _name_decision(text)
    return ""


#: 마침표 바로 뒤에 붙은 항 표지(「…결정한다.② 결정은 …」) — AI Hub 판결류가 인용 조문을 한 줄로 이어 씀(실데이터 표본: 단서 답에 다음 항이 섞임)
_CIRCLED_JOIN = re.compile(r"\.(?=[①-⑳])")


def _resplit(sents: list[CF.Sent], text: str) -> list[CF.Sent]:
    """구조 적은 원천의 문장을 「.①」 자리에서 한 번 더 나눔(법령 꼴의 문장 나눔은 그대로 — 회차 7 규칙 불변)."""
    out: list[CF.Sent] = []
    for s in sents:
        cuts = [m.end() for m in _CIRCLED_JOIN.finditer(text, s.start, s.end)]
        a = s.start
        for b in [*cuts, s.end]:
            seg = CF._sent(text, a, b, s.line, s.para)
            if seg.start < seg.end:
                out.append(seg)
            a = b
    return out


def doc_doc_cands(
    doc: Mapping[str, Any], forms: set[str], seed: int, *, judgment: bool
) -> Iterator[CF.Cand]:
    """구조 필드가 적은 원천의 문서 하나 → 꼴 후보(§19.4 셋째 표). 단위 = 근거 문장(unit_key 없음 — 단위당 상한은 문장마다).
    judgment(AI Hub 판결류)면 수치 꼴을 내지 않음(사건 고유 날짜·금액 — D2-0464 ②)."""
    did, src, text = str(doc["id"]), str(doc.get("source")), str(doc.get("text") or "")
    first, heads = headings(text)
    hpos = [p for p, _t in heads]
    jname = judgment_name(doc) if judgment else ""

    def name_at(pos: int) -> str:
        if judgment:  # 머리줄은 번호·절 이름(「판례내용」·「이유」)이라 쓰지 않음 — 문서 안 사건명 칸만(D2-0536 ②)
            return jname
        if first:
            return first
        i = next((k for k in range(len(hpos) - 1, -1, -1) if hpos[k] < pos), None)
        return heads[i][1] if i is not None else ""

    sents = _resplit(
        [s for s in CF.sentences(text, (0, len(text))) if not s.line.lstrip().startswith("#")], text
    )
    value_forms = forms & {"value_cloze", "value_truefalse"} if not judgment else set()
    svals = [CF.values_in(text, s.start, s.end) for s in sents] if value_forms else []
    doc_vals = [v for vs in svals for v in vs]
    cands: list[CF.Cand] = []
    wrapped = wrapped_lines(text)
    ends_starts = [sentence_whole(text, s, wrapped) for s in sents]
    whole = [e for e, _s in ends_starts]
    starts = [st0 for _e, st0 in ends_starts]
    for i, s in enumerate(sents):
        st = text[s.start : s.end]
        table = "|" in s.line
        name = name_at(s.start)
        unit = f"s{s.start}"
        # 이 문장이 온전한가 — 잘린 줄의 끝에서 끝나지 않고 잘린 줄 바로 뒤 줄 머리에서 시작하지 않음(쪽 줄바꿈 조각이 아님)
        clean = whole[i] and starts[i]
        mine: list[CF.Cand] = []
        if forms & {"definition", "definition_reverse"}:
            got = definition_match(st)
            if got is not None:
                m, term = got
                phrase = m.group("phrase").strip()
                ev = (s.start + m.start(), s.start + m.end())
                for form in ("definition", "definition_reverse"):
                    if form not in forms:
                        continue
                    c = CF.Cand(form, did, src, None, ev, defn=(term or "", phrase))
                    if form == "definition":
                        c.question, c.answer = CF.Q_DEF.format(name=name, term=term or ""), phrase
                    else:
                        c.question, c.answer = (
                            CF.Q_DEF_REV.format(name=name, phrase=phrase),
                            term or "",
                        )
                    c.reason = (
                        "line_wrapped"
                        if not table and not clean
                        else _def_reason(term, phrase, c.question, c.answer, table)
                    )
                    mine.append(c)
        if value_forms:
            normative = NORMATIVE.search(st) is not None
            for v in svals[i]:
                if "value_cloze" in forms:
                    c = CF.Cand(
                        "value_cloze", did, src, None, (s.start, s.end), target=(v.start, v.end)
                    )
                    masked = text[s.start : v.start] + CF.BLANK + text[v.end : s.end]
                    c.question, c.answer = Q_DOC_CLOZE.format(name=name, masked=masked), v.text
                    c.reason = (
                        "table_line"
                        if table
                        else "line_wrapped"
                        if not clean
                        else "not_normative"
                        if not normative
                        else "answer_in_prompt"
                        if CF.in_question(c.answer, c.question)
                        else None
                    )
                    mine.append(c)
                if "value_truefalse" in forms:
                    tf = _doc_truefalse(
                        text, did, src, name, s, v, seed, doc_vals, table, normative
                    )
                    if not table and not clean:
                        tf.reason = "line_wrapped"
                    mine.append(tf)
        if "proviso" in forms:
            m = CF.PROVISO.search(st)
            if m is not None:
                ans = _proviso_answer(st, m)
                lead = st[: m.start()].strip()
                prev = sents[i - 1] if i > 0 else None
                ev = (s.start, s.end)
                ok = clean
                if lead and (LEAD_ONLY_MARK.fullmatch(lead) or lead.endswith(("(", "（"))):
                    context = ""  # 바탕이 표지 조각뿐(「2)」·「(나)」)이거나 괄호 안 「(다만, …)」 — 바탕 규정이 없음
                elif lead:
                    context = lead
                elif prev is not None and "\n" not in text[prev.end : s.start]:
                    context = text[prev.start : prev.end]
                    ev = (prev.start, s.end)
                    ok = whole[i] and whole[i - 1] and starts[i - 1]
                else:
                    context = ""
                c = CF.Cand("proviso", did, src, None, ev)
                c.question, c.answer = Q_DOC_PROVISO.format(name=name, context=context), ans
                c.reason = (
                    "no_context"
                    if not context
                    else "line_wrapped"
                    if not table and not ok
                    else _proviso_reason(ans, c.question, table)
                )
                mine.append(c)
        if "list_items" in forms and not table:
            hm = DOC_LIST_HEAD.search(st)
            head_ok = hm is not None or st.rstrip().endswith(":")
            eol = text.find("\n", s.end)
            eol = len(text) if eol < 0 else eol
            if head_ok and not text[s.end : eol].strip():
                c = _doc_list(text, did, src, name, s, eol)
                if hm is not None and INLINE_FIRST.search(st, hm.end()):
                    c.reason = "list_inline"  # 첫 항목이 머리 문장 뒤에 붙어 렌더됨(「…한다.1.「형법」…」) — 줄 목록은 2 번부터라 답이 모자람
                elif not clean:
                    c.reason = "line_wrapped"
                mine.append(c)
        if "gloss" in forms:
            for m in GLOSS.finditer(st):
                abbr = m.group("abbr")
                if sum(ch.isupper() for ch in abbr) < GLOSS_MIN_UPPER:
                    continue
                c = CF.Cand("gloss", did, src, None, (s.start + m.start(), s.start + m.end()))
                term = m.group("term")
                c.question, c.answer = Q_GLOSS.format(name=name, term=term), abbr
                head = gloss_head(st[: m.start()])
                c.reason = (
                    "table_line"
                    if table
                    else "no_term"
                    if not head or term in GLOSS_GENERIC
                    else "line_wrapped"
                    if not starts[i] and not st[: m.start()].strip()
                    else None
                )
                mine.append(c)
        for c in mine:
            c.cap_unit = unit
            if not name:
                c.reason = c.reason or "no_title"
        cands += mine
    CF._definition_ambiguity(cands)
    CF._same_question(cands)
    yield from cands


def _doc_truefalse(
    text: str, did: str, src: str, name: str, s: CF.Sent, v: CF.Val, seed: int, doc_vals: list[CF.Val],
    table: bool, normative: bool,
) -> CF.Cand:  # fmt: skip
    """수치 참거짓 — 법령 꼴과 같은 규칙(해시 짝홀 판·한 곳만 바꿈·경계어 짝·수치 바꿈 표), 충돌 대조 글 = 근거 문장(단위가 문장)."""
    slot = f"{s.start}-{s.end}:{v.start}-{v.end}"
    truth = "t" if int(CF.sha(f"tf:{seed}:{slot}")[-1], 16) % 2 == 0 else "f"
    c = CF.Cand(
        "value_truefalse", did, src, None, (s.start, s.end), truth=truth, target=(v.start, v.end)
    )
    body = text[s.start : s.end]
    stmt = body
    if table:
        c.reason = "table_line"
    elif not normative:
        c.reason = "not_normative"
    elif truth == "f":
        nums = [((v.start, v.end), t) for t in CF.swapped_values(v, doc_vals, seed, slot)]
        nxt = text[v.bw_end : v.bw_end + 1]
        bws = (
            [((v.bw_start, v.bw_end), CF.BOUND_SWAP[v.bw])]
            if v.bw in CF.BOUND_SWAP and nxt not in CF.BOUND_SWAP_BAD_NEXT
            else []
        )
        tries = bws + nums if int(CF.sha(f"tfm:{seed}:{slot}")[-1], 16) % 2 == 0 else nums + bws
        got = None
        for (ts, te), new in tries:
            phrase = (
                f"{v.text}{text[v.end : v.bw_start]}{new}"
                if (ts, te) == (v.bw_start, v.bw_end)
                else new
            )
            if "".join(phrase.split()) in "".join(body.split()):
                continue
            got = ((ts, te), new)
            break
        if got is None:
            c.reason = "tf_collision"
        else:
            (ts, te), new = got
            c.target = (ts, te)
            stmt = text[s.start : ts] + new + text[te : s.end]
    c.question = Q_DOC_TF.format(name=name, statement=stmt)
    c.answer = CF.TRUE if truth == "t" else CF.FALSE
    return c


#: 머리말 뒤 같은 문장에 붙은 첫 항목 표지(「.1.」·「.가.」·「:①」) — AI Hub 판결류가 법령 조문을 줄바꿈 없이 인용함(실데이터 표본)
INLINE_FIRST = re.compile(
    r"[.:]\s*(?:\d{1,2}\.|[가나다라마바사아자차카타파하]\.|[①-⑳]|\(\d{1,2}\))"
)
#: 표지 갈래별 첫 번호와 차례(항목은 1·가·①·(1) 부터 하나씩 — 끊기면 목록 끝)
_KOR = "가나다라마바사아자차카타파하"


def _ordinal(kind: str, mk: str) -> int | None:
    if kind == "num":
        return int(mk[:-1])
    if kind == "circ":
        return ord(mk) - ord("①") + 1
    if kind == "kor":
        return _KOR.index(mk[0]) + 1
    if kind == "paren":
        return int(mk[1:-1])
    return None


def _doc_list(text: str, did: str, src: str, name: str, s: CF.Sent, eol: int) -> CF.Cand:
    """머리 문장 바로 뒤 줄들의 목록(같은 표지 갈래·같은 들여쓰기 2~8 개, 항목 ≤ 80자). 근거 = 머리 문장 시작 ~ 마지막 항목 끝."""
    c = CF.Cand("list_items", did, src, None, (s.start, s.end))
    items: list[tuple[str, int]] = []  # (줄 글 — 표지 포함, 줄 끝)
    bodies: list[str] = []
    fam: tuple[str, str] | None = None
    nested = False
    first_off = False
    pos = eol + 1
    blank = 0
    while pos < len(text):
        nl = text.find("\n", pos)
        le = len(text) if nl < 0 else nl
        ln = text[pos:le]
        pos = le + 1
        if not ln.strip():
            blank += 1
            if blank >= 2:
                break  # 빈 줄 둘 = 문단이 바뀜(목록 끝) — 빈 줄 하나는 렌더의 항목 사이
            continue
        blank = 0
        m = DOC_ITEM.match(ln)
        if m is None or not (m.group("dash") or m.group("mk")):
            break
        mk = m.group("mk") or ""
        kind = (
            "num"
            if re.fullmatch(r"\d+\.", mk)
            else "circ"
            if re.fullmatch(r"[①-⑳]", mk)
            else "kor"
            if re.fullmatch(r"[가나다라마바사아자차카타파하]\.", mk)
            else "paren"
            if mk
            else "dash"
        )
        here = (m.group("ind"), kind)
        k = _ordinal(kind, mk)
        if k is not None and k != len(items) + 1 and (fam is None or here == fam):
            # 번호가 1 부터 하나씩 늘지 않음 — 첫 항목이 머리 문장에 붙었거나(2 부터) 다른 목록이 이어짐(「3.판단」) — 앞까지만
            first_off = fam is None
            break
        if fam is None:
            fam = here
        elif here != fam:
            nested = len(m.group("ind")) >= len(
                fam[0]
            )  # 더 들여쓰거나 다른 표지 갈래 = 아래 목록 — 덜 들여쓰면 목록 끝
            break
        items.append((ln.strip(), le))
        bodies.append(m.group("body").strip())
    c.question = Q_DOC_LIST.format(name=name, head=text[s.start : s.end])
    c.answer = "\n".join(t for t, _e in items)
    if items:
        c.ev = (s.start, items[-1][1])
    c.reason = (
        "list_inline"
        if first_off
        else "list_nested"
        if nested and items
        else "list_size"
        if not CF.LIST_MIN <= len(items) <= CF.LIST_MAX
        else "deleted"
        if any(re.sub(r"^[~.\d\s]+", "", b).startswith(("삭제", "생략")) for b in bodies)
        else "too_long"
        if any(len(b) > DOC_LIST_ITEM_MAX for b in bodies)
        or sum(len(b) for b in bodies) > CF.ANSWER_MAX
        else "answer_in_prompt"
        if CF.in_question(c.answer, c.question)
        else None
    )
    return c
