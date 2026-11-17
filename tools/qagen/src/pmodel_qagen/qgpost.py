# SPDX-License-Identifier: Apache-2.0
"""문답 **사후 정답 검사** `qg.answer_shape`(판 3.7 — D2-0513 「(가)」) — 생성·판정이 다 끝난 뒤 채택된 문항만 다시 보고 내린다.

왜 사후인가: 문항의 정답은 모델이 아니라 자리 고르기(코드)가 원문에서 떼어 낸 구간이다. 이 검사를 C1(생성 중)에 두면 C1 탈락이 고쳐 쓰기 요청을 부르고,
자기 점검 도구(`check_question`)·판정 도구(`get_c1_results`)가 돌려주는 C1 표가 바뀌어 **생성·판정 요청 바이트가 달라진다**. 사후 검사는 요청을 하나도 바꾸지 않으므로
이미 만든 대량 산출을 장부 재생(원격 호출 0)으로 다시 지어 걸린 문항만 뺄 수 있다(재거름).

규칙은 모두 결정적이고, 원문 조각 글·정답 구간 좌표·질문 글만 본다(모델 출력의 뜻을 추정하지 않음). 규칙마다 감사 일치 결함(audit25·audit21)의 잡힘과
감사 ok 문항의 잡음을 재어 남긴 것만 둔다(docs/tools/qagen.md 「판 3.7」).

이 모듈은 검사 쪽(`qgchk`)만 import 한다 — 요청 쪽 import 닫힘 지문(request_digest)을 바꾸지 않는다.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence

CHECK_ID = "qg.answer_shape"

#: 규칙 이름(측정·탈락 상세의 열쇠) — 이 순서로 보고 처음 걸린 것 하나를 탈락 이유로 적는다(나머지도 상세에 남김)
RULES = (
    "generic_answer",
    "one_count_answer",
    "answer_repeats_question",
    "glued_number",
    "period_dropped",
    "example_value",
    "cut_before_predicate",
)

#: 정답 구간을 원문에서 떼어 낸 꼴 — 정답 = 원문 구간(응용은 정답이 「예/아니오」 문장이라 보지 않음)
SPAN_FORMS = frozenset({"span_question", "value_question", "reverse_question", "mcq4"})


def _nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def _flat(s: str) -> str:
    """비교용 — NFC·소문자·공백·문장부호 제거."""
    s = _nfc(s).casefold()
    return "".join(c for c in s if not c.isspace() and not unicodedata.category(c).startswith("P"))


# ① 지식이 없는 일반명사 정답(audit25 M061 「관련 자료」) — 정답 어절이 모두 아래 낱말이면 무엇을 묻든 지식이 아니다.
#    역할어(「경찰관」「사람」)는 판 3.4 결정(D2-0469 — 주체도 지식)대로 넣지 않는다.
_GENERIC_WORDS = frozenset(
    {
        "관련",
        "관련된",
        "해당",
        "기타",
        "자료",
        "자료들",
        "방식",
        "방법",
        "내용",
        "사항",
        "경우",
        "것",
        "부분",
        "결과",
        "문제",
        "이것",
        "그것",
        "이",
        "그",
        "저",
        "위",
        "아래",
        "다음",
        "일부",
        "전부",
        "모두",
        "등",
    }
)

# ② 「한」·「하나」 + 단위(audit25 M045 「또 한 가지 잘못된 생각」·M118 「한번 생각해 볼게」) — 말버릇의 「한」을 개수 질문으로 바꾼 꼴.
#    법령·행정규칙은 「한 차례만 연임」「한 명의 대상자에게 동시에」처럼 「한」이 진짜 규정이라 보지 않는다. 「한 차례만」「한번만」처럼 뒤에 「만」·「에 한하여」가
#    붙으면 한정 규정(지식)이라 살린다. 「차례」는 거의 늘 규정 꼴이라 넣지 않는다.
_ONE_COUNT = re.compile(r"^(?:한|하나)\s*(?:가지|번|명|사람|개|곳|건|쪽|편|마디|번째)?$")
_ONE_LIMIT_AFTER = re.compile(r"^\s*(?:만|에\s*한하여|에\s*한해|에\s*한한다|씩)")


def generic_answer(span: str) -> str | None:
    words = [w for w in re.split(r"\s+", _nfc(span).strip()) if w]
    core = [re.sub(r"[^\w]", "", w) for w in words]
    core = [w for w in core if w]
    if core and all(w in _GENERIC_WORDS for w in core):
        return f"정답 「{span}」 이 일반명사뿐이라 지식이 없음"
    return None


def one_count_answer(span: str, after: str = "", *, legal: bool = False) -> str | None:
    if legal or _ONE_LIMIT_AFTER.match(after):
        return None
    if _ONE_COUNT.match(_nfc(span).strip()):
        return f"정답 「{span}」 은 말버릇의 「한·하나」를 개수로 바꾼 것 — 지식이 없음"
    return None


# ③ 정답이 질문을 되풀이(audit25 M089) — 공백·부호를 뺀 정답(6글자 이상)이 질문에 통째로 있으면 질문이 이미 답을 말한 것.
#    (2-그램 몫 90% 는 「항공기정비업을 등록한 업체」 ↔ 「항공기정비업체」 같은 정상 정의 질문을 잡아 버림 — 통째 포함만.)
#    기존 C1 `qg.answer_not_in_question` 은 뒤에 조사가 아닌 어미(「구별된다고」)가 붙으면 드러난 것으로 보지 않아 이 꼴을 놓친다.
_REPEAT_MIN_CHARS = 6


def answer_repeats_question(question: str, span: str) -> str | None:
    a = _flat(span)
    if len(a) < _REPEAT_MIN_CHARS:
        return None
    if a in _flat(question):
        return f"정답 「{span[:30]}」 이 질문에 통째로 있음 — 질문이 답을 되풀이"
    return None


# ④ 숫자만인 정답이 앞 한글에 붙은 깨진 조각(audit25 M015 「카메라380 사람의」) 이거나, 정답이 원문에서 뒤 영문자와 붙은 이름의 일부인데
#    질문이 그 이름을 통째로 담음(M068 「1.2IND」 의 「1.2」).
_BARE_NUMBER = re.compile(r"^[0-9][0-9.,]*$")
#: 띄어 쓴 뒤 오는 단위(「그래서5,280 피트」 처럼 앞만 붙은 진짜 값을 살림)
_UNIT_AFTER = re.compile(
    r"^\s*(?:피트|미터|센티|킬로|마일|인치|원|만원|억|명|개|회|번|년|개월|월|일|시간|분|초|세|건|대|배|층|호|조|항|점|퍼센트|%|nm|mm|cm|km|m|kg|g)"
    r"(?:을|를|이|가|은|는|의|에|로|으로|와|과|도|만|씩|까지|부터|이상|이하|미만|초과|$|(?![가-힣]))"
)
_HANGUL = re.compile(r"[가-힣]")
_LATIN = re.compile(r"[A-Za-z]")


def glued_number(question: str, chunk: str, start: int, end: int, span: str) -> str | None:
    if not _BARE_NUMBER.match(span.strip()):
        return None
    prev = chunk[start - 1] if start > 0 else ""
    nxt = chunk[end] if end < len(chunk) else ""
    if (
        prev
        and _HANGUL.match(prev)
        and not (_HANGUL.match(nxt or " ") or _LATIN.match(nxt or " "))
        and not _UNIT_AFTER.match(chunk[end:])
    ):
        return f"숫자만인 정답 「{span}」 이 앞 낱말에 붙고 단위가 없음(원문 「{chunk[max(0, start - 4) : end + 2]}」) — 깨진 조각"
    if nxt and _LATIN.match(nxt):
        m = re.match(r"[A-Za-z]+", chunk[end:])
        token = span + (m.group(0) if m else "")
        if _flat(token) in _flat(question):
            return (
                f"정답 「{span}」 은 원문 「{token}」 이름의 일부이고 질문에 그 이름이 그대로 있음"
            )
    return None


# ⑤ 주기 낱말이 빠진 횟수(audit25 M023 「(월 2회 이상)」 → 정답 「2회 이상」·질문에 「월」 없음).
_PERIOD_WORDS = (
    "매월",
    "매달",
    "매주",
    "매년",
    "매일",
    "분기",
    "반기",
    "연간",
    "월간",
    "주간",
    "월",
    "주",
    "연",
    "년",
    "일",
)
_PERIOD_IN_Q = {
    "매월": ("매월", "매달", "월", "한 달", "달마다"),
    "매달": ("매월", "매달", "월", "한 달", "달마다"),
    "월": ("매월", "매달", "월", "한 달", "달마다", "월간"),
    "월간": ("매월", "매달", "월", "한 달", "월간"),
    "매주": ("매주", "주", "일주일", "한 주"),
    "주": ("매주", "주", "일주일", "한 주", "주간"),
    "주간": ("매주", "주", "일주일", "주간"),
    "매년": ("매년", "연", "년", "해마다", "한 해", "연간"),
    "연": ("매년", "연", "년", "해마다", "한 해", "연간"),
    "년": ("매년", "연", "년", "해마다", "한 해", "연간"),
    "연간": ("매년", "연", "년", "해마다", "연간"),
    "매일": ("매일", "일", "하루", "날마다"),
    "일": ("매일", "일", "하루", "날마다"),
    "분기": ("분기",),
    "반기": ("반기",),
}
_COUNT_SPAN = re.compile(r"^[0-9]+\s*(?:회|번|차례)")


def period_dropped(question: str, chunk: str, start: int, span: str) -> str | None:
    if not _COUNT_SPAN.match(span.strip()):
        return None
    before = chunk[max(0, start - 6) : start]
    m = re.search(r"(?:^|[\s(（\[·,])(" + "|".join(_PERIOD_WORDS) + r")\s*$", before)
    if not m:
        return None
    w = m.group(1)
    if any(x in question for x in _PERIOD_IN_Q[w]):
        return None
    return f"원문은 「{w} {span}」 인데 질문에 주기 「{w}」 가 없음 — 정답이 주기 없는 횟수로 잘림"


# ⑥ 괄호 예시 안 값·자리표시 값(audit21 M113 「(ex. 사회봉사 0시간, 출석정지 0일 등)」·「총원 00명」).
#    머리글이 「예시」인 절 안의 값(audit25 M056 「일일근무지정 기준 수립 예시」)은 잡지 않는다 — 매뉴얼 전체에서 머리글 「…예시」 아래 값의 다수가
#    진짜 규정(「기타소득세 계산 방법 예시」의 60% 공제·「고소장의 작성 예시」)이라 잡음이 컸다(판 3.7 회차 메모).
#    0 하나(「오단속률 0%」「연도말 0원」)는 진짜 값이라 자리표시로 보지 않고, 두 자리 이상 0(「00명」)만 본다.
_EXAMPLE_PAREN = re.compile(r"[(（]\s*(?:예|예시|ex|e\.g)\s*[.:)）]", re.I)
_PLACEHOLDER = re.compile(r"○|◯|△|□|×{2,}|[OＯ]{2,}|[XＸ]{2,}|^0{2,}\s*[가-힣%]")


def example_value(chunk: str, start: int, end: int, span: str) -> str | None:
    s = span.strip()
    if _PLACEHOLDER.search(s):
        return f"정답 「{span}」 이 자리표시 값(○·0 같은 빈 값)"
    # 괄호 안 예시 — 정답 앞 같은 괄호가 「(예」「(ex.」 로 열림
    before = chunk[max(0, start - 80) : start]
    op = max(before.rfind("("), before.rfind("（"))
    cl = max(before.rfind(")"), before.rfind("）"))
    if op > cl and _EXAMPLE_PAREN.match(before[op:]):
        return f"정답이 원문의 괄호 예시 안 값(「{before[op:].strip()[:20]}…」)"
    return None


# ⑦ 술어 앞에서 잘린 정의 답(audit25 M080 「…표기하는 행위를」 + 원문 「말한다」).
_PRED_AFTER = re.compile(
    r"^\s*(?:말한다|말함|말하며|말하고|말하는|의미한다|의미함|뜻한다|뜻함|이른다|일컫는다|가리킨다|칭한다)"
)


def cut_before_predicate(chunk: str, end: int, span: str) -> str | None:
    s = span.rstrip()
    if not re.search(r"[을를]$", s):
        return None
    if _PRED_AFTER.match(chunk[end:]):
        return (
            f"정답이 「…{s[-8:]}」 에서 끝나 술어(「{chunk[end : end + 6].strip()}」) 앞에서 잘림"
        )
    return None


def answer_shape(
    *, form: str, question: str, span: str, chunk: str, start: int, end: int, legal: bool = False
) -> list[tuple[str, str]]:
    """문항 하나 — 걸린 규칙 [(규칙 이름, 쉬운 말)] (RULES 순서). 정답이 원문 구간이 아닌 꼴(응용·참거짓)은 빈 목록."""
    if form not in SPAN_FORMS:
        return []
    out: list[tuple[str, str]] = []

    def add(rule: str, detail: str | None) -> None:
        if detail:
            out.append((rule, detail))

    add("generic_answer", generic_answer(span))
    add("one_count_answer", one_count_answer(span, chunk[end : end + 8], legal=legal))
    # 구절·값 질문의 정답 노출은 C1 `qg.answer_not_in_question` 몫(더 긴 낱말 속 일부는 노출로 안 봄)
    if form == "reverse_question":
        add("answer_repeats_question", answer_repeats_question(question, span))
    add("glued_number", glued_number(question, chunk, start, end, span))
    add("period_dropped", period_dropped(question, chunk, start, span))
    add("example_value", example_value(chunk, start, end, span))
    if form == "reverse_question":
        add("cut_before_predicate", cut_before_predicate(chunk, end, span))
    return out


def rule_names(found: Sequence[tuple[str, str]]) -> list[str]:
    return [r for r, _d in found]
