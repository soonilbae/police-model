# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(FC)
"""qakit — 문답 생성 공용 코드의 정본(생성 공통 §G1 ③): 원문 구간·문장 경계, 답 후보 추출, 오답·거짓 값 만들기, 숫자 표기 맞춤, BM25 역검색, 덮음 대조.

**모델이 아니라 코드가 정답을 고른다**(D2-0437 ⑥): 답 구간은 언제나 조각 글의 코드포인트 구간이고, 오답 보기·거짓 진술의 바꾼 값도 코드가 만든다.
이 모듈은 순수 함수만(langchain·네트워크 없음) — 메인 환경에서도 돈다. 정본 자리 = tools/qagen/src/pmodel_qagen/qakit.py, derive 의 사본은 다음 판.

한계(숨기지 않음): 후보 추출은 정규식이라 한국어 문장 구조를 완전히 알지 못한다(주체 구는 「…은/는 … 한다」 꼴의 맨 앞 구, 정의 용어는 「…이란 … 말한다」 꼴만).
틀린 후보의 일부는 판정 에이전트와 사람 감사가 잡는 몫이고, 이 모듈은 「구간이 원문 그대로」와 「오답 값이 근거에 없음」만 보증한다.
"""

from __future__ import annotations

import hashlib
import math
import re
import unicodedata
from array import array
from bisect import bisect_left
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any

from ._vendor.pmodel_gen import factcheck as FC
from ._vendor.pmodel_verify.qa_roundtrip import roundtrip_match as _roundtrip_match

QAKIT_VERSION = "qk-10"  # qk-10: 규칙 정리(D2-0469 — 판 3.3 응용 변경(식별형·「또는」 갈래) 되돌림·사건 수치 바꿈 막음·질문-답 종류·일반 역할어 정답은 기록만·익명/사건 금액/결론 사건 한정 삭제·거름 이유 통합(문서 번호·사건 사실 12→4·숫자 11→4·날짜 6→4·조각 이름 한 이유)·서지 질문 「결정일부터」「발행하는」 오탐 고침·문맥 귀속 + 풀리지 않은 지시어 한 호출) — 판 3.4. qk-9: 거짓 이름은 온전한 명사구만(문장 머리 부사 거름)·판례 사건 수치 거짓 바꿈 금지·질문-정답 종류 불일치·「또는」 갈래 응용은 예만·식별형 응용(주체/조치가 정답)·주제 이름 검사 재료(판 3.3). qk-8: 응용 = 상황 값과 규칙 값의 비교 판단(코드가 상황 값·예/아니오 정답을 정함 — 규칙 회상 응용 폐지)·질문 한국어 검사·거짓 이름은 같은 조각에서만·다른 법령 개정 조문·형제 호 참조 문장 거름(판 3.2). qk-7: 응용 한 문장 상황절 허용(판 3.1)·질문 속 법령 이름 알려진 이름에 조각 자신의 이름·접미 꼴 포함. qk-6: CPT 문답 기준(D2-0464 — 지식 열쇠 지명 key_named·같은 사실 여러 꼴 묶음(역방향·참거짓·응용)·응용 꼴·모호한 값은 거르지 않고 기록만). qk-5: 개별 사건 사실 거르기(판례는 법리 구간·법리 문장만, 사례·연구 참여자·연습문제·연월일 값·조각 정답·답이 둘로 갈리는 값 거름)·거짓 값 타당성(범위 뒤집힘·비율 쌍·나눈 개수·경계 한 점 차이·사건 시작 이전 연도) — 판 2.8. qk-4: 문항 대상 고르기(사건 처리 결과·공문 번호·쪽수·라이선스·그림표 연도·일반 역할어 거름, 값 바꿈 개연성, 법령 이름 없는 조항 번호, 잘린 진술 — 판 2.6). qk-3: 배울 가치 낮은 정답 거르기(사건 절차 날짜·익명 인물·역할어·잘린 숫자 — 판 2.5). qk-2: 후보 거름 강화(주체 조각·정의 용어 이상·서지·각주·인용 연도 숫자 — 판 2.3)
#: 답 구절 길이 상한(계약 상수 — qagen.md §1). 목록 꼴의 답(호 목록 전부)만 따로 넉넉히.
ANSWER_MAX_CHARS = 30
LIST_ANSWER_MAX_CHARS = 240
LIST_MAX_ITEMS = 8
SENT_MIN, SENT_MAX = 12, 320
CIRCLED = "①②③④"

FORMS = (
    "span_question",
    "truefalse",
    "mcq4",
    "value_question",
    "list_question",
    "reverse_question",
    "application",
)
#: 옛 다섯 꼴 — 사실(정답 구간) 하나를 **고르는** 꼴(첫 문항). 새 꼴 둘(역방향·응용)은 같은 사실의 묶음 동반 꼴(D2-0464) — 허용 꼴에 옛 꼴이 하나도 없을 때만 첫 문항도 됨
PRIMARY_FORMS = ("span_question", "truefalse", "mcq4", "value_question", "list_question")
#: 정방향 질문 꼴 — 한 사실에 정방향 질문은 하나만(같은 정답 구간에 값 질문과 구절 질문을 겹쳐 내지 않음)
FORWARD_FORMS = ("span_question", "value_question", "mcq4", "list_question")
CAND_KINDS = (
    "number",
    "boundary_pair",
    "value_set",
    "subject",
    "definition",
    "list",
    "conclusion",
)
#: 역방향 문항의 답 구간 종류(후보 종류가 아님 — 정방향 후보(정의 용어·주체)의 반대편: 정의 본문·주체가 해야 하는 일). 상한은 `REVERSE_ANSWER_MAX_CHARS`
REVERSE_KINDS = ("definition_body", "duty")
REVERSE_ANSWER_MAX_CHARS = 60
REVERSE_ANSWER_MIN_CHARS = 6
#: 꼴 → 그 꼴이 받는 후보 종류(qagen.md §4.1 — 수치·기간·주체는 value_question, 구절이 답이면 span_question)
FORM_KINDS: dict[str, tuple[str, ...]] = {
    "span_question": ("definition", "conclusion", "subject"),
    "value_question": ("number", "boundary_pair", "value_set", "subject"),
    "truefalse": ("number", "boundary_pair"),
    "mcq4": ("number", "boundary_pair", "subject", "definition"),
    "list_question": ("list",),
    # D2-0464 — 묶음 동반 꼴: 역방향은 정의↔용어·주체↔할 일, 응용은 규칙·정의·요건 문장의 정답 구간을 짧은 상황에 적용
    "reverse_question": ("definition", "subject"),
    # 판 3.2 — 응용은 「상황 값이 규칙의 기준을 충족하나」 판단이라 값(기한·횟수·나이·수량)과 경계어가 있는 규칙 문장만. 주체·정의·결론·값 묶음을 상황 속에서 그대로 묻는
    # 응용은 규칙 회상(감사 판 9: 응용 12 중 10 이 두 감사자 일치 「상황만 씌운 조문 회상」)이라 더 만들지 않음
    "application": ("number", "boundary_pair"),
}
#: 묶음 동반으로만 허용되는 참거짓의 후보 종류 확장(주체·정의 용어는 같은 문서 같은 종류 값으로 거짓 진술을 만듦 — 오답 보기와 같은 재료)
TRUEFALSE_POOL_KINDS = ("subject", "definition")
#: 질문 틀 — 꼴마다 3~5 개, sha256("tmpl:<seed>:<slot id>") 로 결정적 순환(qagen.md §4.2). 모델에게 「이 틀로」가 아니라 「이런 틀 하나」로 줌.
TEMPLATES_V1: dict[str, tuple[str, ...]] = {
    "span_question": (
        "…은(는) 무엇입니까?",
        "…에 해당하는 것은 무엇입니까?",
        "…을(를) 무엇이라고 합니까?",
        "…에서 규정한 것은 무엇입니까?",
    ),
    "truefalse": (
        "진술 한 문장(참)",
        "~한다 꼴의 평서문 한 문장(참)",
        "~할 수 있다·~하여야 한다 꼴을 살린 평서문 한 문장(참)",
    ),
    "mcq4": (
        "다음 중 …은(는) 무엇입니까?",
        "…에 해당하는 것은 어느 것입니까?",
        "…으로 옳은 것은 무엇입니까?",
        "…을(를) 고르십시오.",
    ),
    "value_question": (
        "…은(는) 얼마입니까?",
        "…의 기간은 어떻게 됩니까?",
        "…은(는) 몇 …입니까?",
        "…을(를) 하는 주체는 누구입니까?",
        "…의 한도는 어떻게 됩니까?",
    ),
    "list_question": (
        "…에 해당하는 것을 모두 쓰십시오.",
        "…의 요건을 빠짐없이 나열하십시오.",
        "…에 해당하는 항목은 무엇입니까?",
    ),
    "reverse_question": (
        "…이란 무엇입니까?",
        "…에 대해 정한 내용은 무엇입니까?",
        "…은(는) 어떤 일을 하여야(할 수) 합니까?",
    ),
    "application": (
        "짧은 상황 두세 문장(코드가 준 상황 값 포함) + 「이 경우 …의 기준을 충족합니까?」",
        "짧은 상황 두세 문장(코드가 준 상황 값 포함) + 「이때 …을(를) 지킨 것에 해당합니까?」",
        "짧은 상황 두세 문장(코드가 준 상황 값 포함) + 「이 경우 규칙이 정한 …에 해당합니까?」",
    ),
}
#: 문맥 귀속 표현 금지 목록(계약 상수 — qagen.md §5 `qg.no_context_attribution`, 판 1 그대로). 질문·진술이 「주어진 글」을 가리키면 혼자 서지 못한다.
CONTEXT_PHRASES_V1 = (
    "이 글에 따르면",
    "이 글에서",
    "이 글의",
    "위 글",
    "윗글",
    "위의 글",
    "아래 글",
    "다음 글",
    "주어진 글",
    "제시된 글",
    "제시문",
    "본문에 따르면",
    "본문에서",
    "본문의",
    "위 문서",
    "이 문서",
    "해당 문서",
    "위 조문",
    "아래 조문",
    "이 조문에",
    "해당 조문에 따르면",
    "위 판결",
    "이 판결문",
    "본 판결",
    "위 판시",
    "이 사건에서",
    "본 사건에서",
    "해당 사건에서",
    "이 자료",
    "위 자료",
    "주어진 자료",
    "위 내용",
    "위 문장",
    "주어진 문장",
    "아래 내용",
    "다음 내용에 따르면",
    "자료에 따르면",
    "문서에 따르면",
    "지문",
)
#: 메타데이터(서지) 질문 금지(계약 상수 — qagen.md §5 `qg.no_metadata_question`, config qa_rules.forbid_metadata_questions)
METADATA_PATTERNS_V1 = (
    r"시행일|시행\s?날짜|공포일|공포\s?날짜|공포\s?번호|개정일|개정\s?날짜|제정일|신설\s?(?:일|날짜)",
    r"사건\s?번호|사건\s?명|선고\s?일|선고\s?날짜|판결\s?일|결정\s?일|판결\s?번호",
    r"법령\s?번호|법령\s?ID|법령\s?이름이|법령명이|몇\s?번째\s?조|제?\s?몇\s?조",
    r"소관\s?부처|담당\s?(?:부서|재판부)|재판부|담당\s?판사|법원\s?이름",
    r"저자|집필|출판|발행|논문\s?제목|논문명|학술지|DOI|초록|참고문헌",
    r"죄명이\s?무엇|어떤\s?죄명",
)
#: 후보로 삼지 않는 문장(서지·부칙·개정 이력)
_META_SENT = re.compile(
    r"부칙|이 법은 .{0,30}시행한다|공포한 날|<개정|<신설|<삭제|\[본조신설|\[전문개정|시행일|시행 \d{4}"
)
_LIST_HEAD = re.compile(
    r"^[ \t]*(?:[-*+]\s+|\d{1,3}[.)]\s+|[①-⑳㉑-㉟]\s*|[가-하][.)]\s+|\(\d{1,2}\)\s+)"
)
_ITEM_HEAD = re.compile(r"^[ \t]*(?:[-*+]\s+|\d{1,3}[.)]\s+|[가-하][.)]\s+|\(\d{1,2}\)\s+)")
_TERM = re.compile(r"(?<=[가-힣\)\]」』”’\"'])[.!?](?=\s|$)")
_BOUNDARY_AFTER = re.compile(r"^\s?(이상|이하|초과|미만|이내)")
_NUM_PARTS = re.compile(r"^(?P<pre>\D*?)(?P<num>\d[\d,]*(?:\.\d+)?)(?P<rest>.*)$", re.S)
_SUBJECT = re.compile(r"^(?P<subj>[가-힣·][가-힣·\s]{1,19}?)(?P<p>은|는)\s")
_SUBJ_PRED = re.compile(
    r"(?:할 수 있다|하여야 한다|하여야 하며|하여서는 아니 된다|해야 한다|아니 된다|수 없다|한다|된다|있다|없다)\s*[.]?\s*$"
)
#: 주체가 아닌 부사어·관형 꼴의 끝(「…때에는」「…경우에는」「…로는」「…이란」) — 「은/는」 앞이 조사로 끝나면 주체가 아님
_ADVERBIAL_END = (
    "이란",
    "란",
    "에",
    "에서",
    "로",
    "으로",
    "에게",
    "와",
    "과",
    "도",
    "만",
    "까지",
    "부터",
    "보다",
    "때",
    "경우",
    "한",
    "하는",
    "된",
    "인",
)
_DEICTIC_HEAD = re.compile(r"^(?:이|그|저|해당|위|아래|다음|본|동)\s")
#: 판 2.3 — 주체 구의 첫 낱말이 접속·지시 부사면 주체가 아님(「한편 이러한 규정들」「또한 차량 뒷유리」「이것」「우리」). 한 글자 첫 낱말은 목록 부호가 샌 것(「가 경찰관」)
_SUBJ_BAD_FIRST_WORDS = (
    "또한 또 그러나 그러므로 그런데 그렇다면 그렇지만 그리고 그래서 그러한 그러면 따라서 한편 먼저 오히려 다만 이에 이를 이는 이와 이것 그것 저것 "
    "이들 그들 이러한 이런 이렇듯 이렇게 위에 위와 위의 최근 우리 여기서 각 대부분 일단 특히 즉 만약 만일 아울러 나아가 예컨대 반면 물론 결국 비록 "
    "그 이 본 동 해당 전항의 "
    # 판 3.3 — 문장 머리의 접속·시간·방법 부사(감사 판 11 Q021: 「우선 헌법상의 한계」 가 바꿔 넣는 이름이 됨)
    "우선 이제 이처럼 이같이 이상과 아직 아직까지 반면 반면에 통상 각각의 이미 현재 앞서 이때 당시 종래 지금 별도 보통 가령 요컨대 결과적으로 일반적으로 원칙적으로 실제로 대체로 흔히 때로는"
)
_SUBJ_BAD_FIRST = frozenset(_SUBJ_BAD_FIRST_WORDS.split())
#: 주체 구의 끝 낱말이 서술어·부사어 꼴이면 조각난 구(「회피하려」「정당하지 않」「넘어서」「관해서」). 명사 끝(「…센터」「…서」)은 건드리지 않음
_SUBJ_VERBISH_END = re.compile(
    r"(?:하|되|있|없|않|많|같|려|넘어서|해서|하여|이라고|라고|께서|으로서|로서|으로써|로써|이므로|므로|이어서|여서)$"
)
#: 구 안에 목적어·부사어 조사나 관형절이 들어 있으면 절(clause)이지 명사구가 아님 — 정답 구절로 부적합(관형 꼴은 끝 낱말 앞의 낱말만 — 「북한」 같은 명사 끝을 살리려고)
_SUBJ_CLAUSE_ANY = re.compile(r"(?:[을를]|에서|으로|에게|는|은)$")
_SUBJ_CLAUSE_PRE = re.compile(r"(?:한|된|할|될|하는|되는|있는|없는|않은|인|한다는|하다는)$")


def subject_phrase_ok(subj: str) -> str | None:
    """주체 구(「…은/는」 앞부분)가 정답 구절로 쓸 만한 명사구인가 — 아니면 이유(거절 사유), 맞으면 None.
    v1 기준 수집분(파일럿 492 자리)에서 주체 구의 절반 이상이 조각난 글(「회피하려」「이는 최근 많」「또한 차량 뒷유리」)이었고 두 모델 모두에서
    정답이 질문에 새거나(answer_not_in_question) 왕복 불일치의 큰 몫을 차지했다."""
    words = subj.split()
    if not words:
        return "empty"
    if words[0] in _SUBJ_BAD_FIRST or len(words[0]) == 1 and len(words) > 1:
        return "connective_or_deictic_head"
    if words[-1] in ("또", "및", "내지", "혹은", "또는"):
        return "dangling_conjunction"
    if _SUBJ_VERBISH_END.search(words[-1]):
        return "verbish_end"
    if any(_SUBJ_CLAUSE_ANY.search(w) for w in words) or any(
        _SUBJ_CLAUSE_PRE.search(w) for w in words[:-1]
    ):
        return "clause_inside"
    if len(words) == 1 and words[0] in ("것", "점", "바", "때", "경우", "등", "수", "자", "분"):
        return "empty_noun"
    return name_phrase_problem(subj)


#: 부사어 조사로 끝나는 낱말(「대통령령으로」「이상과 같이」「초기부터」) — 이름(명사구)의 머리나 가운데에 오면 절의 일부
_NAME_ADV_PARTICLE = re.compile(r"(?:에서|으로|부터|까지|처럼|같이|에게|마다)$")


def name_phrase_problem(name: str) -> str | None:
    """이름(주체·정의 용어, 거짓 진술에 바꿔 넣는 이름)이 **온전한 명사구**가 아니면 이유, 맞으면 None(판 3.3, 감사 판 11 Q021).
    ① 첫 낱말이 접속·시간·방법 부사(「우선」「이제」「이처럼」「이상과 같이」「반면에」「아직까지」) 또는 부사형(세 글자 이상 「…에」「…히」)
    ② 어느 낱말이든 부사어 조사(…에서·…으로·…부터·…까지·…처럼·…같이·…에게·…마다)로 끝남.
    문장 머리 조각(「우선 헌법상의 한계」)이 이름 자리에 끼면 비문이 되므로, 바꿔 넣을 이름 후보와 주체·정의 용어 후보가 같은 규칙을 지난다."""
    words = name.split()
    if not words:
        return "empty"
    if words[0] in _SUBJ_BAD_FIRST:
        return "connective_or_adverb_head"
    if len(words) > 1 and len(words[0]) >= 3 and re.search(r"(?:에|히)$", words[0]):
        return "adverbial_head"
    for w in words:
        if len(w) >= 3 and _NAME_ADV_PARTICLE.search(w):
            return "adverbial_particle"
    return None


#: 정의 용어 — 따옴표로 싼 용어(t1) 또는 문장 맨 앞의 한두 낱말(t2, 「…이란/…라 함은」 바로 앞). 판 2.3: t2 가 탐욕적이라 「이」가 용어에 딸려 오던(「불심검문이」) 것을 최소 일치로 고침.
_DEFINITION = re.compile(
    r"(?:[“\"「'‘](?P<t1>[^”\"」’'\n]{2,20})[”\"」’']|(?P<t2>[가-힣A-Za-z·]{2,16}?))\s*(?:이란|이라 함은|라 함은|란)\s+(?P<d>.{4,}?)(?:말한다|뜻한다|의미한다|이르는 말이다)"
)
_DEF_VAGUE = frozenset(
    ("경우", "것", "때", "바", "점", "등", "자", "곳", "사항", "내용", "방법", "기준", "요건")
)


def definition_term_span(sent_text: str) -> tuple[int, int] | None:
    """정의 문장에서 정의되는 용어의 (시작, 끝) — 문장 안 위치. 따옴표 용어는 그대로, 따옴표가 없으면 **문장 맨 앞**의 한두 낱말만(그 앞에 절이 있으면
    용어가 아니라 말의 일부라 거절 — 「여기서 말하는 정부란」「…있는 경우라 함은」). 「…이란」 앞이 막연한 낱말(경우·것·사항)이면 거절."""
    d = _DEFINITION.search(sent_text)
    if not d:
        return None
    if d.group("t1"):
        return d.start("t1"), d.end("t1")
    s, e = d.start("t2"), d.end("t2")
    if sent_text[s:e] in _DEF_VAGUE:
        return None
    head = sent_text[:s]
    if not head.strip():
        return s, e
    m = re.fullmatch(
        r"([가-힣·]{2,12})\s", head
    )  # 낱말 하나가 앞에 더 있는 두 낱말 용어(「참여적 개발이란」)
    if m and m.group(1) not in _SUBJ_BAD_FIRST and not _SUBJ_VERBISH_END.search(m.group(1)):
        return 0, e
    return None


_CONCLUSION = re.compile(
    r"상고를 기각한다|상고[를을] 기각|원심판결을 파기하고[^.]{0,20}환송한다|원심판결을 파기한다|이유 없다|이유가 없다|정당하다|위법하다|타당하다|인정되지 아니한다|인정할 수 없다|무죄를 선고한다"
)
_LEAD = re.compile(r"(?:다음|아래|각 호|와 같(?:다|은)|경우)[^\n]{0,40}[:：]?\s*$|[:：]\s*$")


# ───────────────────────────── 기본 ─────────────────────────────


def sha_hex(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def norm1(s: str) -> str:
    """비교용 — NFC·소문자·공백·문장부호 제거(pbench·mix 의 norm-1 과 같은 규칙)."""
    s = unicodedata.normalize("NFC", s).casefold()
    return "".join(c for c in s if not c.isspace() and not unicodedata.category(c).startswith("P"))


def find_norm(text: str, needle: str, min_len: int = 2) -> list[tuple[int, int]]:
    """`norm1` 일치로 needle 이 text 안에 나오는 모든 자리를 원문 코드포인트 반열린 구간으로(덮음 대조 — qagen.md §4.1 ②)."""
    n = norm1(needle)
    if len(n) < min_len:
        return []
    kept: list[str] = []
    idx: list[int] = []
    for i, c in enumerate(unicodedata.normalize("NFC", text)):
        c2 = c.casefold()
        if c.isspace() or unicodedata.category(c).startswith("P"):
            continue
        for ch in c2:
            kept.append(ch)
            idx.append(i)
    flat = "".join(kept)
    out: list[tuple[int, int]] = []
    i = flat.find(n)
    while i >= 0:
        out.append((idx[i], idx[i + len(n) - 1] + 1))
        i = flat.find(n, i + 1)
    return out


def overlaps(a: tuple[int, int], b: tuple[int, int]) -> bool:
    return a[0] < b[1] and b[0] < a[1]


# ───────────────────────────── 문장 경계 ─────────────────────────────


def sentence_spans(text: str) -> list[tuple[int, int]]:
    """문장 구간(코드포인트 반열린 구간). 제목(`#`)·표(`|`)·코드 울타리·인용(`>`) 줄은 문장이 아님. 줄머리 목록 번호는 문장 밖.
    「다만,」·「단,」으로 시작하는 문장은 앞 문장에 붙임(단서는 조건의 일부 — 길이 상한 안에서)."""
    spans: list[tuple[int, int]] = []
    pos = 0
    in_fence = False
    for line in text.split("\n"):
        ls, le = pos, pos + len(line)
        pos = le + 1
        st = line.strip()
        if st.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or not st or st.startswith(("#", "|", ">")):
            continue
        m = _LIST_HEAD.match(line)
        cur = ls + (m.end() if m else len(line) - len(line.lstrip()))
        end_line = ls + len(line.rstrip())
        for t in _TERM.finditer(line):
            e = ls + t.end()
            if e <= cur:
                continue
            spans.append((cur, e))
            cur = e
            while cur < end_line and text[cur].isspace():
                cur += 1
        if cur < end_line:
            spans.append((cur, end_line))
    merged: list[tuple[int, int]] = []
    for s, e in spans:
        if (
            merged
            and re.match(r"^(?:다만|단,|단\s)", text[s:e])
            and e - merged[-1][0] <= SENT_MAX
            and text[merged[-1][1] : s].count("\n") == 0
        ):
            merged[-1] = (merged[-1][0], e)
        else:
            merged.append((s, e))
    return merged


def sentence_of(spans: Sequence[tuple[int, int]], start: int, end: int) -> tuple[int, int] | None:
    for s, e in spans:
        if s <= start and end <= e:
            return s, e
    return None


# ───────────────────────────── 후보 ─────────────────────────────


@dataclass(frozen=True)
class Cand:
    kind: str  # CAND_KINDS
    start: int
    end: int
    sent_start: int
    sent_end: int

    def span(self, text: str) -> str:
        return text[self.start : self.end]

    def sentence(self, text: str) -> str:
        return text[self.sent_start : self.sent_end]


def _shape(span: str) -> str:
    """같은 꼴 값끼리 묶는 모양 — 숫자를 뗀 나머지(「6시간」→「시간」, 「3년 이상」→「년 이상」)."""
    m = _NUM_PARTS.match(span)
    return (m.group("pre") + "#" + m.group("rest")).strip() if m else span.strip()


def _unit_shape(span: str) -> str:
    """경계어까지 뗀 단위 모양(「3년 이상」→「년」) — 객관식 보기 풀의 같은 꼴 판정."""
    s = _shape(span)
    return re.sub(r"\s?(?:이상|이하|초과|미만|이내)$", "", s)


_CIRCLED_RE = re.compile("[①-⑳㉑-㉟]")


def _merge_values(vals: list[FC.Value], t: str, raw: str) -> list[FC.Value]:
    """띄어 이어진 기간·금액(「1년 6개월」)은 한 값으로 — 둘로 쪼개면 「1년」이 정답이 되어 뜻이 부정확해짐. 날짜·분수는 합치지 않음.
    원문의 동그라미 숫자(「③」 — 항 번호)가 numnorm-1 에서 값 「3」이 되므로 후보에서 뺌."""
    out: list[FC.Value] = []
    for v in vals:
        if _CIRCLED_RE.search(raw[v.start : v.end]):
            continue
        if (
            out
            and not v.token.startswith(("D:", "F:"))
            and not out[-1].token.startswith(("D:", "F:"))
            and re.fullmatch(r"\s?", t[out[-1].end : v.start])
            and v.end - out[-1].start <= ANSWER_MAX_CHARS
        ):
            out[-1] = FC.Value(out[-1].token + "+" + v.token, out[-1].start, v.end)
        else:
            out.append(v)
    return out


# ───────────────────────────── 숫자 거르기(판 2.3) ─────────────────────────────

#: 사건번호(「2008도763」「78나103」「2016구합10508」) — 숫자 3~4 덩어리가 아니라 서지
_CASE_NO = re.compile(
    r"(?<![\d가-힣])\d{2,4}\s?(?:구합|구단|가합|가단|가소|고단|고합|고정|고약|재나|재다|재누|재두|헌바|헌가|헌마|[가나다라마바사아자차카타파하거너더러머버서어저처커터퍼허고노도로모보소오조초코토포호구누두루무부수우주추쿠투푸후그느드르므브스으즈츠크트프흐])\s?\d{1,6}(?:\s?,\s?\d{1,6})*"
)
#: 판례 인용 한 덩어리(법원 이름 + 날짜 + 선고/자 + 사건번호 + 판결) — 안의 숫자는 지식이 아니라 서지
_CITE_BLOCK = re.compile(
    r"(?:대법원|대판|헌법재판소|헌재|[가-힣]{2,8}(?:지방법원|고등법원|지법|고법|법원|지원))\s*\d{4}\s*[.\-]\s*\d{1,2}\s*[.\-]\s*\d{1,2}\.?"
    r"(?:\s*(?:자|선고))?(?:\s*\d{2,4}\s?[가-힣]{1,3}\s?\d{1,6}(?:\s?,\s?\d{1,6})*)?(?:\s*(?:판결|결정|전원합의체))?(?:\s*\([^)\n]{0,40}\))?"
)


def _citation_spans(text: str) -> list[tuple[int, int]]:
    return [(m.start(), m.end()) for m in _CASE_NO.finditer(text)] + [
        (m.start(), m.end()) for m in _CITE_BLOCK.finditer(text)
    ]


def number_noise(text: str, s: int, e: int, cites: Sequence[tuple[int, int]] = ()) -> str | None:
    """숫자 후보가 값(지식)이 아니라 잡음이면 이유, 아니면 None. 잡음 = 서지·각주·인용 연도·전화번호·부호 번호.
    v1 파일럿 수치 자리의 상당수가 이런 숫자였고 참거짓 진술에 「그대로 한 번」 넣을 수도 없어 form_parse·fact_preserve 탈락을 만들었다."""
    span = text[s:e].strip(" ,")
    pre, post = text[max(0, s - 28) : s], text[e : e + 20]
    if any(cs < e and s < ce for cs, ce in cites):
        return "citation"  # 판 3.4 — 인용 덩어리·쪽수·인용 연도·판례집 인용은 한 이유 `citation`
    if (
        re.fullmatch(r"\d{1,4}", span)
        and post.startswith(")")
        and pre
        and not pre[-1].isspace()
        and not pre.endswith(("[", "<", "제"))
    ):
        return "code"  # 판 3.4 — 각주 표지·부호 번호·줄임 연도·전화번호·0 채움은 한 이유 `code`: 「…다.137)」「”139)」 각주, 「버스전용차선(504)」 부호 번호
    if re.match(r"\d{2}(?!\d)", span) and re.search(r"[’'‘]$", pre):
        return "code"  # 판 2.8 — 「’21년」 의 「21년」 — 줄임 연도라 객관식 보기와 꼴이 안 맞음
    if re.search(r"\d-$", pre) or re.match(r"-\d", post):
        return "code"  # 「02-3150-1505」 전화번호·아이디
    if re.search(r"[가-힣]\s?[-–]\s?$", pre):
        return "doc_number"  # 「수사기획과-666」「사센터-47525」 내부 공문 번호(판 2.6)
    if (
        re.search(r"(?:19|20)\d{2}[a-z]?\s*[:：]\s*$", pre)
        or re.search(r"(?:\bpp?\.|쪽|페이지)\s*$", pre)
        or re.match(r"\s*(?:쪽|페이지|\bp\b)", post)
        or span.endswith(("쪽", "페이지"))
    ):
        return "citation"  # 「(김의환, 1999: 163)」 인용 쪽수·「30쪽」 쪽 번호(판 2.6)
    core = span.replace(" ", "")
    if core == "만일":
        return "conditional_word"  # 「만일 …하는 경우」의 「만일」 — 수(만·일)가 아님
    if core.isdigit() and len(core) > 1 and core.startswith("0"):
        return "code"
    if re.search(r"\d,\s\d", span) or re.search(r",\d{1,2}(?!\d)", span):
        return "number_list"
    if (
        re.fullmatch(r"(?:19|20)\d{2}[a-z]?", span)
        and re.search(r"(?:[A-Za-z가-힣.&)]\s*,\s*|\(\s*|&\s*)$", pre)
        and re.match(r"[a-z]?\s*[;:),]", post)
    ):
        return "citation"  # 「(홍길동, 2010)」「…, 2016; …」「2006a: 355」
    if re.fullmatch(r"(?:19|20)\d{2}", span) and re.match(r"[상하]\s?,", post):
        return "citation"  # 「판결(공1994상, 2912)」
    if re.search(r"공\s?$", pre) and span.isdigit():
        return "citation"
    return None


# ───────────────────────────── 배울 가치 낮은 정답 거르기(판 2.5) ─────────────────────────────
# 독립 감사(qagen 통과분의 47~87% 가 결함) 가운데 「배울 가치가 낮음」 열한 건: 변론종결일·판독일·심사일자 같은 사건 절차 날짜, 익명 인물(○○○·甲)의 근무·가입·진료
# 시점, 정답이 「피의자」「전문가들」「본법」 같은 역할·지시어, 「2015. 7.경까지」 의 「2015」·「112타격대」 의 「112」 처럼 잘린 숫자. 후보를 뽑는 자리에서 막는다(모델이 쓴 뒤에는 늦음).

#: 날짜 값 — 「2018. 4. 19」「2014. 07. 24」「2002년 3월」(연도 + 월)
_DATE_SPAN = re.compile(r"(?<!\d)(?:19|20)\d{2}\s*(?:[.\-]\s*\d{1,2}|년\s*\d{1,2}\s*월)")
_YEAR_ONLY = re.compile(r"(?:19|20)\d{2}\s*년?")
#: 사건·서류 절차의 날짜 문장 — 판례 밖 갈래(논문·매뉴얼·교재)에서 날짜 정답을 막는 문장 표지
_PROCEDURAL_DATE = re.compile(
    r"변론\s?종결|심리\s?종결|판독|심사\s?일|심사일자|선고\s?일|결정\s?일|접수\s?일|제출\s?일|청구\s?일|신청\s?일|송달|확정\s?일|발급\s?일|공판\s?기일|소장|취득(?:하였|했|일)|가입(?:한|하였|했)|근무(?:를\s?)?시작"
)
#: 익명 처리 표지 — 이름·번호가 지워진 사례(○○○·甲·乙·「가명」·「생략」)의 값은 지식이 아님
_ANON = re.compile(r"[○◯●]{2,}|(?<![가-힣])[甲乙丙丁](?![가-힣])|\(가명\)|\(\s?[^)]{0,8}생략\s?\)")
#: 정답으로 삼지 않을 역할·지시어 주체(조사를 뗀 낱말)
_ROLE_ANSWERS = frozenset(
    {
        "피의자",
        "피고인",
        "원고",
        "피고",
        "피해자",
        "신청인",
        "청구인",
        "고소인",
        "피고소인",
        "증인",
        "전문가들",
        "학자들",
        "연구자들",
        "사람들",
        "누구",
        "본법",
        "동법",
        "본규칙",
        "본령",
        "우리",
        "필자",
        "저자",
    }
)


def low_value_reason(
    kind: str, span: str, sentence: str, stratum: str = "", after: str = ""
) -> str | None:
    """후보(정답 구절)가 배울 가치가 낮거나 조각난 값이면 이유, 아니면 None. `after` = 구절 바로 뒤 글(잘린 숫자 판별).
    ① 조각 정답·온전한 명사구가 아닌 이름(`answer_phrase`) · ② 판례의 날짜·연도·절차 날짜 문장의 날짜(`case_date`) · ③ 역할·지시어 주체 · ④ 날짜의 일부(연도만 — 뒤에 `. 7.` 이 이어짐).
    (판 3.4: 익명 표지 날짜·익명 주체·사건 금액 거름은 문장째 거르는 `case_fact` 가 먼저 걸러 0발동이라 삭제, 일반 역할어 정답은 `generic_role_recorded` 로 기록만.) (「112타격대」 의 「112」 처럼 숫자만인 값에 한글이 붙은 조각은 거르지 않음 — 「110점」·「128비트」·「100여 명」 같은 진짜 값과 가를 수 없어 시험에서 오탐이 컸다.)"""
    sp = span.strip()
    is_value = kind in ("number", "boundary_pair")
    if kind == "definition" and _LIST_REF.search(sentence):
        return "definition_by_list"  # 판 2.8 — 「…란 다음 각 목의 …을 말한다」: 정의의 내용이 아래 목록에 있어 질문만으로는 풀 수 없음
    if kind in ("subject", "definition", "conclusion"):
        ap = answer_phrase_problem(
            sp, kind
        )  # 판 2.8·3.3 — 「신뢰관계자라 함」「소매치기라」「아직 전동킥보드」「대통령령으로 정하는 사람」 같은 조각 정답·온전한 명사구가 아닌 이름(한 이유)
        if ap:
            return f"answer_phrase:{ap}"
    if is_value and stratum not in _LEGAL_STRATA:
        if _STUDY_SPECIFIC.search(sentence) and stratum in ("kci", "textbook", "manual"):
            return "study_specific_value"  # 한 연구의 표본·결과·기간 수치
        if _WORKED_EXAMPLE.search(sentence):
            return "worked_example_value"  # 교재의 연습문제·예제 수치
        i0 = sentence.find(sp)
        if i0 >= 0 and _ENUM_AROUND.search(sentence[max(0, i0 - 6) : i0 + len(sp) + 6]):
            return "number_enumeration"  # 「15년·18년·20년」 처럼 가운뎃점으로 나열된 값
    if is_value:
        if _DATE_SPAN.search(sp) or (stratum == "precedent" and _YEAR_ONLY.fullmatch(sp)):
            if stratum == "precedent" or _PROCEDURAL_DATE.search(sentence):
                return (
                    "case_date"  # 판 3.4 — 판례의 날짜·사건 절차 날짜(옛 procedural_date)는 한 이유
                )
            if (
                stratum not in _LEGAL_STRATA
                and _FULL_DATE.search(sp)
                and (
                    _EVENT_DOC_MARK.search(sentence)
                    or (len(sentence) <= 100 and not _STATEMENT_END.search(sentence.rstrip()))
                )
            ):
                return "event_date"  # 판 2.8 — 선고일·보도자료·회신·발표 날짜와 제목·인용 줄의 날짜는 사건·문서의 날짜지 지식이 아님(「경찰청은 2018. 8. 23. 추진단을 설치하였다」 같은 서술 문장의 역사 날짜는 둠)
        if re.fullmatch(r"(?:19|20)\d{2}", sp) and re.match(r"\s*\.\s*\d{1,2}\s*\.", after):
            return "event_date"  # 판 3.4 — 날짜의 일부(연도만)는 사건·문서 날짜와 한 이유(옛 partial_date)
        if (
            _YEAR_SPAN.fullmatch(sp) and stratum not in ("law", "admrule")
        ):  # 판 2.6 — 그림·표·연구 기간의 연도(해 이름이 지식이 아님). 법령의 특례 기간 연도는 규정 내용이라 둠
            if len(set(_YEAR_IN_TEXT.findall(sentence))) >= 3:
                return "year_list"
            if _YEAR_RANGE.search(sentence) or _YEAR_DURATION.search(sentence):
                return "year_range"
    if kind == "subject":
        core = re.sub(r"\s+", "", sp)
        if core in _ROLE_ANSWERS:
            return "role_or_deictic_answer"
    return None


def generic_role_recorded(kind: str, span: str, stratum: str = "") -> bool:
    """정답이 일반 역할어(「경찰관」「공무원」)인 후보인가 — 판 3.4 부터 **거르지 않고 기록만**(판 2.6 의 `generic_role_answer` 거름 폐지, D2-0469: 판 3.0 기준에서 주체도 지식이고
    감사 판 4 의 원 라벨 근거도 새 기준(audit6)에서 정상으로 바뀜). 법령 갈래는 순위만 낮추는 것(`cand_penalty`)이 그대로. 법령 갈래에서는 센 값이 아니라 순위 벌점이 이미 있어 센 뒤 같은 후보를 이중으로 세지 않도록 법령 밖만 셈."""
    if kind != "subject" or stratum in _LEGAL_STRATA:
        return False
    return re.sub(r"\s+", "", span.strip()) in GENERIC_ROLES


_EVENT_DOC_MARK = re.compile(
    r"보도\s?(?:자료|하였|했)|회신|공문|선고|판결|결정(?:일|문)|발표|통보|통지|접수|발송|게재|공고|大判|大決|호증|사건\s?번호"
)
_STATEMENT_END = re.compile(
    r"[다함음임됨]\s*[.]?\s*(?:\d{1,3}\))?[)\"”’']*$"
)  # 끝의 각주 번호(「…선언하였다.85)」)는 허용
_LIST_REF = re.compile(r"다음\s?각\s?(?:호|목)|각\s?호의\s?어느\s?하나|아래\s?각\s?(?:호|목)")
_FULL_DATE = re.compile(
    r"(?<!\d)(?:19|20)\d{2}\s*[.\-]\s*\d{1,2}\s*[.\-]\s*\d{1,2}|(?:19|20)\d{2}\s*년\s*\d{1,2}\s*월\s*\d{1,2}\s*일|[’'‘]\d{2}\s*[.\-]\s*\d{1,2}\s*[.\-]\s*\d{1,2}"
)
_ENUM_AROUND = re.compile(r"\d[가-힣%]{0,2}\s?[·ㆍ]\s?\d")

#: 조각 정답 — 서술·연결 어미로 끝나거나(「…라 함」「…라는」「…하는」) 부사·지시어로 시작(「아직 …」「다음의 각 …」). 모델이 아니라 코드가 고르는 답이라 후보 단계에서 막음(판 2.8)
_FRAG_TAIL = re.compile(
    r"(?:이?라\s?함|이?라고|이?라는|이?라\s?하는|이?라\s?한다|하는|하여|하고|하며|하면|하게|되어|되고|되는|있는|없는|않는|이며|이고|이나|또는|및|그리고)$|(?<=[가-힣]{2})라$"
)
_FRAG_HEAD_WORDS = "아직 이미 다시 매우 가장 더 오직 단지 비록 아주 훨씬 바로 곧 이제 또한 그러나 다만 특히 즉 단 다음의 다음 각 위 아래 상기 같은 이러한 그러한 저러한 이와 그와 여기 거기"
_FRAG_HEAD = frozenset(_FRAG_HEAD_WORDS.split())


def answer_fragment(span: str, kind: str = "") -> str | None:
    """정답 구절이 조각이면 이유(`tail`·`head`), 온전한 명사구·절이면 None — 판 2.8. 결론(`conclusion`)은 「…할 수 없다」 꼴이 온전한 절이라 끝말 검사를 하지 않음."""
    sp = unicodedata.normalize("NFC", span).strip()
    if kind != "conclusion" and _FRAG_TAIL.search(sp):
        return "tail"
    w = sp.split()
    if len(w) >= 2 and w[0] in _FRAG_HEAD:
        return "head"
    return None


def answer_phrase_problem(span: str, kind: str = "") -> str | None:
    """정답 구절·바꿔 넣는 이름이 **온전한 명사구·절**이 아니면 이유, 맞으면 None — 판 3.4 에서 한 이유로 통합(옛 `fragment_answer:head·tail`·정의 용어 `name_phrase_problem`). 주체·정의 용어는 이름 검사
    (`name_phrase_problem`: 문장 머리 부사·부사어 조사 낱말)를 먼저, 그다음 조각 정답(`answer_fragment`: 서술·연결 어미 끝·부사·지시어 머리)을 봄. 결론은 후자만."""
    sp = unicodedata.normalize("NFC", span).strip()
    if kind in ("subject", "definition"):
        nm = name_phrase_problem(sp)
        if nm:
            return nm
    if kind in ("subject", "definition", "conclusion"):
        return answer_fragment(sp, kind)
    return None


#: 연도 값(「2007」「2007년」「2007년도」) · 한 문장 안의 연도들 · 연도 범위(「2000년부터 2004년까지」) · 기간(「5년간」) — 판 2.6
_YEAR_SPAN = re.compile(r"(?:19|20)\d{2}\s*(?:년도|년)?")
_YEAR_IN_TEXT = re.compile(r"(?<!\d)((?:19|20)\d{2})(?=\s*(?:년|[,，.~\-–)]|$|\s))")
_YEAR_RANGE = re.compile(r"(?<!\d)(?:19|20)\d{2}\s*년?\s*(?:부터|에서|~|-|–)\s*(?:19|20)\d{2}")
_YEAR_DURATION = re.compile(r"\d+\s*년\s*(?:간|동안)")
#: 일반 역할어 정답 — 질문이 「~하여야 하는 사람은 누구입니까?」 이면 답이 맥락상 자명(독립 감사 판 3: 「경찰관」 세 건). 법령 갈래는 역할 구분이 내용이라 거르지 않고 순위만 낮춤.
GENERIC_ROLES = frozenset({"경찰관", "경찰", "경찰공무원", "경찰관들", "공무원", "사람", "대상자"})
#: 역할 구분이 내용일 수 있는 직위(「검사」 vs 「사법경찰관」, 「판사」 vs 「검사」) — 후보에서 빼지 않고 순위만 낮춤(모든 갈래)
DEMOTED_ROLES = frozenset({"검사", "판사", "법원", "수사관", "사법경찰관", "사법경찰관리"})


# ───────────────────────────── 문장 단위로 거르기(판 2.6) ─────────────────────────────
# 독립 감사 판 3(합의 34/38, 통과분의 약 70% 결함) — 배울 가치가 낮은 대상이 후보 단계에서 이미 섞임: 판결 주문·상고 기각·소송비용 같은 사건 처리 결과, 내부 공문 번호,
# 이용허락(라이선스) 버전, 그림·표 이름. 문장 하나를 통째로 후보에서 뺌(그 문장의 수치·주체·정의 모두 같은 결함 — 문장 안 한 값만 빼면 다른 값이 대신 뽑힘).

#: 사건 처리 결과 — 상고·항소·청구의 기각·각하, 원심 파기·환송, 소송·상고 비용 부담, 주문, 패소자, 선고된 형량, 사건 금액. 법령 규정(「~에 처한다」·「무죄를 선고하여야 한다」)은 거르지 않음.
_CASE_OUTCOME = re.compile(
    r"상고(?:를|은|가|는|이)?\s?(?:기각|각하)|상고(?:는|가)?\s?이유\s?없|상고(?:소송)?비용|항소(?:를|은)?\s?(?:기각|인용|각하)|항고(?:를|은)?\s?(?:기각|인용|각하)|재항고(?:를|는)?\s?기각|"
    r"(?:원심|원판결|제1심|원심판결|환송\s?판결)[^.\n]{0,12}(?:파기|취소)|파기\s?(?:환송|자판)|사건을\s[^.\n]{0,20}법원에\s?(?:환송|이송)한다|"
    r"소송\s?비용|주문과\s?같이|(?:^|\s)주문(?:\s|$)|청구(?:를)?\s?(?:기각|인용|각하)|(?:기각|각하)한다|패소자|승소자|"
    r"(?:집행유예|선고유예)를?\s?(?:선고하였|선고한다|한다|하였)|(?:징역|금고|벌금|추징)\s?[\d,]+\s?(?:년|개월|월|만?\s?원)[^.\n]{0,30}선고(?:하였|받|한다|하고)|"
    r"(?:원고|피고)[^.\n]{0,80}\d[\d,]*\s?원[^.\n]{0,30}(?:지급|배상|반환|상환)|\d[\d,]*\s?원[^.\n]{0,20}청구(?:를|는)\s?배척"
)
#: 내부 공문 번호 — 「수사기획과-666(’19. 1. 10.)」「사센터-47525 2011. 7. 15」·「공문 번호」
_DOC_NUMBER = re.compile(
    r"[가-힣]{2,}\s?[-–]\s?\d{2,}\s*(?:\(|호|(?:19|20)\d{2}|[’'‘]\s?\d{2}|,\s?(?:19|20)\d{2})|(?:공문|문서|접수|시행|협조|지시)\s?번호|지시공문|시행공문"
)
#: 이용허락·저작권 표기(「저작자표시-비영리-변경금지 2.0」) — 「IP 버전 4」 같은 기술 판본은 지식이라 거르지 않음
_LICENSE = re.compile(
    r"저작자\s?표시|이용\s?허락|Creative\s?Commons|\bCC[\s-]?BY|라이선스|라이센스|저작권자|무단\s?(?:전재|복제|배포)|All\s?rights|[©ⓒ]|(?:CC|라이선스|이용허락)[^.\n]{0,20}(?:버전|[Vv]er(?:sion)?\.?\s?\d)|(?:버전|[Vv]er(?:sion)?\.?\s?\d)[^.\n]{0,20}(?:CC|라이선스|이용허락)"
)
#: 그림·표 이름 줄(「<표 2-1> 선의 종류」「그림 3. ○○」「자료: 통계청」) · 그래프 설명
_CAPTION = re.compile(
    r"^\s*[<〈\[(]?\s*(?:그림|표|도표|Figure|Fig\.?|Table)\s*\d+(?:[-.]\d+)*\s*[>〉\])]?|[<〈]\s*(?:그림|표|도표)\s*[\d-]+\s*[>〉]|^\s*(?:자료|출처)\s?[:：]|그래프(?:\(|이다|로 나타|를 보여)"
)


def sentence_low_value(sentence: str, stratum: str = "") -> str | None:
    """문장 전체가 문항 대상으로 부적합하면 이유(`case_outcome`·`doc_number`·`license_or_version`·`caption`), 아니면 None — 판 2.6.
    ① 사건 처리 결과(주문·기각·파기·소송비용·사건 금액) ② 내부 공문 번호 ③ 이용허락·판본 문자열 ④ 그림·표 이름·통계 출처 줄."""
    t = unicodedata.normalize("NFC", sentence)
    if stratum not in ("law", "admrule") and _CASE_OUTCOME.search(
        t
    ):  # 법령 갈래의 「기각한다」는 규정이지 사건 결과가 아님
        return "case_outcome"
    if _DOC_NUMBER.search(t):
        return "doc_number"
    if _LICENSE.search(t):
        return "license_or_version"
    if _CAPTION.search(t):
        return "caption"
    if _BIBLIO.search(t):
        return "bibliographic"
    return None


# ───────────────────────────── 개별 사건 사실 거르기(판 2.8) ─────────────────────────────
# 독립 감사 판 5(감사자 둘, 판정 통과 문답의 60~69% 결함) — 결함의 가장 큰 갈래는 「개별 사건의 사실」을 지식인 것처럼 묻는 문항이었다: 피고인·망인·원고·「소외 1」·피해자,
# 한 사건의 경위(날짜·금액·횟수), 한 연구의 참여자·표본·결과, 교재 속 사례·연습문제 수치. 이런 글은 원문 없이 읽으면 혼자 서지 못하고 배울 일반 지식도 아님.
# 원칙: **판례는 법리를 서술한 부분(판시사항·판결요지·법리 문장)에서만** 후보를 뽑고, 사실관계·원심의 사실 인정·당사자 주장·「이 사건」 문장은 문장째 뺀다.
# 판례 밖 갈래(교재·논문·매뉴얼)의 사례 문단·연구 참여자 진술도 같은 문장 특징으로 뺀다. 법령·행정규칙은 해당 없음(「피고인은 …할 수 있다」가 규정이라서).
_LEGAL_STRATA = ("law", "admrule")

#: 서지 — 학술지 인용 꼴(「Cogent Education, 6(1), 1628409」「Vol. 3」「doi:」). 번호·권호는 지식이 아님(판 2.8)
_BIBLIO = re.compile(
    r"\b\d{1,3}\s?\(\d{1,3}\)\s?[,:]\s?\d{2,}|\b[Vv]ol\.?\s?\d|\bpp\.\s?\d|\bdoi\b|\bDOI\b|https?://|ISSN|ISBN|\bJ\.\s?[A-Z][a-z]+\b.{0,20}\d{4}"
)

#: 머리글 → 판례 본문 구간 종류. 법리(`principle`) · 사실·주장·원심·주문(`fact`) · 그 밖의 이유 본문(`reason` — 법리와 사실 적용이 섞여 문장 단위로 가림)
_SEC_MD = re.compile(r"^\s*#{1,6}\s*(?P<t>.+?)\s*$")
_SEC_NUM = re.compile(
    r"^\s*(?:제?\s?\d{1,2}\s?[.)]|[가-하]\s?[.)]|\(\d{1,2}\)|[①-⑩]|【[^】]{1,20}】)\s*(?P<t>[^.。]{1,40}?)\s*[.:,]?\s*$"
)
_SEC_PRINCIPLE = re.compile(
    r"판시\s?사항|판결\s?요지|결정\s?요지|재판\s?요지|^요지$|참조\s?조문|참조\s?법령|관련\s?법리|^법리|일반\s?론|관련\s?규정|관계\s?법령"
)
_SEC_FACT = re.compile(
    r"원고|피고|청구인|피청구인|신청인|상고인|피상고인|항소인|원심|제1심|항소심|주문|청구\s?취지|항소\s?취지|상고\s?취지|사건의?\s?개요|사실\s?관계|기초\s?사실|인정\s?사실|"
    r"처분(?:의)?\s?경위|경위|당사자|대리인|참조\s?판례|주장|사건\s?경과|사실\s?인정|사안의?\s?개요|심판대상"
)
_SEC_REASON = re.compile(r"이유|판단|결론|검토|전문")


def _section_kind(title: str) -> str:
    t = title.strip()
    if _SEC_PRINCIPLE.search(t):
        return "principle"
    if re.search(r"원심|제1심|항소심", t):
        return "fact"
    if _SEC_REASON.search(t):
        return "reason"
    if _SEC_FACT.search(t):
        return "fact"
    return "reason"


def precedent_sections(text: str) -> list[tuple[int, int, str]]:
    """판례 조각 글을 줄 단위로 훑어 (시작, 끝, 종류) 구간으로 — 종류는 `principle`(판시사항·판결요지·참조조문·법리) · `fact`(원고·피고·원심·주문·사실관계·주장) · `reason`(그 밖의 이유 본문).
    마크다운 머리글(`## 판시사항`)과 짧은 번호 줄(「1. 사실관계」「가. 원심의 판단」)이 구간을 바꿈. 머리글 없이 시작하는 조각(이유 중간)은 `reason`."""
    out: list[tuple[int, int, str]] = []
    kind = "reason"
    seg_s = 0
    pos = 0
    for ln in text.split("\n"):
        ls, le = pos, pos + len(ln)
        pos = le + 1
        m = _SEC_MD.match(ln)
        if not m:
            mn = _SEC_NUM.match(ln) if len(ln.strip()) <= 44 else None
            if mn and not re.search(r"[다요]\s*[.,]?\s*$", ln.strip()):
                m = mn  # 번호 줄이 머리글 구실을 하는 것은 서술어로 안 끝나는 짧은 줄뿐
        if m:
            nk = _section_kind(unicodedata.normalize("NFC", m.group("t")))
            if nk != kind or ls > seg_s:
                if ls > seg_s:
                    out.append((seg_s, ls, kind))
                seg_s = ls
            kind = nk
    out.append((seg_s, len(text), kind))
    return out


def section_at(sections: Sequence[tuple[int, int, str]] | None, pos: int) -> str | None:
    if not sections:
        return None
    for s, e, k in sections:
        if s <= pos < e:
            return k
    return sections[-1][2]


#: 사건 당사자·익명 인물 — 어느 갈래에서든 개별 사건의 표지(원고·피고는 판례 밖 갈래에서 절차 일반론에도 나오므로 따로 `_ROLE_TOKENS` 쪽)
_CASE_PARTY_A = re.compile(
    r"(?<![가-힣])(?:소외\s?\d*|망인|망\s?[\(（]?亡[\)）]?\s?[가-힣○0]{2,4}|망\s?000|채권자\s?[갑을병]|채무자\s?[갑을병])|"
    r"(?:^|(?<=[\s,(·]))(?:갑(?!을병)(?=[이가은는을를의에과와도께]|\s|,|$)|을(?=[은는이가의]|,))|(?<=[가-힣])○(?=[가-힣])|[가-힣]{1,2}00(?![\d가-힣])|OOO"
)
#: 이 사건·원심·상고이유 — 한 사건의 절차·경위를 말하는 표지. 「제1심·상고심·환송」은 판례 밖 갈래에서 절차 일반론에 나오므로 판례(`_CASE_REF_PREC`)에서만
_CASE_REF = re.compile(
    r"(?<![가-힣])(?:이\s?사건(?!관계|본인|번호|현장|발생|처리|수사|접수|종결|명)|본건|위\s?사건)|원심|(?<![가-힣])위\s?(?:처분|계약|토지|건물|판결|사고|채권|부동산|차량|금원|사실|거래|약정)"
)
_CASE_REF_PREC = re.compile(
    r"당해\s?사건|제1심|제2심|원판결|항소심|상고심|환송\s?(?:후|판결)|당심|이\s?법원|상고이유|항소이유|논지|소론"
)
#: 당사자 역할어 — 법리 문장에도 쓰이므로 서술이 과거 사건(과거형·날짜·금액)일 때만 사건 표지로 봄
_ROLE_TOKENS = re.compile(
    r"(?<![가-힣])(?:원고|피고인?|피해자|피의자|고소인|피고소인|가해자|피해아동|용의자|청구인|피청구인|신청인|상고인|피상고인|항소인|피항소인|참가인)(?:들)?(?![가-힣]{2})"
)
_CIVIL_PARTY = re.compile(
    r"(?<![가-힣])(?:원고|피고(?!인)|청구인|피청구인|신청인|상고인|피상고인|항소인|피항소인|참가인)(?:들)?(?![가-힣]{2})"
)
#: 과거 서술(문장 끝이 과거형이거나 과거 연결어미) — 법리·규정은 현재형
_NARRATIVE = re.compile(
    r"[았었였했]다\s*[.\"”’')\]]*\s*$|[았었였했](?:으며|으나|는데|지만|다가|고)[,\s]"
)
_EVENT_DATE = re.compile(
    r"(?<!\d)(?:19|20)\d{2}\s*[.\-]\s*\d{1,2}\s*[.\-]\s*\d{1,2}|(?<!\d)(?:19|20)\d{2}\s*년\s*\d{1,2}\s*월|[’'‘]\d{2}\s*[.\-]\s*\d{1,2}|\d{1,2}\s*월\s*\d{1,2}\s*일|\d{1,2}:\d{2}"
)
_EVENT_YEAR = re.compile(r"(?<!\d)(?:19|20)\d{2}\s*(?:년|[.\-]\s*\d)")
_SENT_END = re.compile(r"다\s*[.\"”’')\]]*\s*$")
_AMOUNT = re.compile(r"\d[\d,]*\s?(?:[만억천]\s?)*원")
#: 사실 인정·증거·경위 서술(이유 본문에서 사실관계를 확정하는 문장)
_FACT_FINDING = re.compile(
    r"증거(?:에|를|로|가)|기록에\s?의하|살피건대|살펴보|살펴본|사실(?:을|이)\s?알\s?수|알\s?수\s?있다|엿볼\s?수|사실\s?인정|채증|인정되는\s?사실|확정하였|확정한\s|사안에서|기소된|기소하였|공소사실|소견|감정(?:서|의|결과|인)|진단서|의무기록|진료(?:기록|비)|사료(?:된|되)|병력|기술되어\s?있|기재되어\s?있|기재가\s?있|"
    r"주장(?:한다|하였|하는|하고|하며|함|이다)|항변|다투"
)
#: 판결요지·판시사항 안에서도 사건에 대한 판단을 말하는 문장(법리가 아님)
_DISPOSITION = re.compile(
    r"수긍(?:이|할|된)|본\s?(?:것|원심)은|(?:한|인정한|보지 아니한)\s?것은\s?(?:정당|옳|타당|위법)|위법(?:이)?\s?없|이유\s?없|기각|파기|환송|상고|사례\s*[.)]?\s*$"
)
#: 연구 참여자·응답자·면담 — 한 연구의 사람들에 관한 진술은 개별 사례
_PARTICIPANT = re.compile(
    r"연구\s?참여자|연구\s?대상자|연구\s?참가자|면담\s?(?:대상|참여자)|인터뷰\s?(?:대상|참여자)|사례\s?\d+\s?[는은이가]"
)
#: 한 연구의 방법·표본·결과(숫자가 든 문장의 수치는 그 연구만의 값)
_STUDY_SPECIFIC = re.compile(
    r"본\s?연구|이\s?연구|본\s?조사|본\s?논문|본\s?실험|응답자|피험자|연구\s?결과|분석\s?결과|조사\s?결과|실험\s?결과|분석한\s?결과|조사한\s?결과|표본|분석\s?대상|조사\s?대상|연구\s?대상|"
    r"연구\s?기간|조사\s?기간|조사\s?시점|\b[Nn]\s?=\s?\d|설문(?:조사)?(?:에|를|\s?결과|\s?대상)|생명표|회귀\s?분석|유의(?:하|미)"
)
#: 연습문제·예제·가정 수치
_WORKED_EXAMPLE = re.compile(
    r"구하(?:시오|라|여라|는\s?문제|는\s?것이다)|예제|연습\s?문제|풀이|가정(?:하자|하면|할\s?때|해\s?보자|하고)|예를\s?들어|예컨대|가령|예를\s?들면|문제이다|(?<![가-힣A-Za-z])[A-Za-zα-ωΑ-Ω]\s?[는은=]\s?\d"
)


#: 판례 인용(「대법원 2008. 11. 20. 선고 2007도… 판결 참조」)과 법령 개정 표시(「(2001. 2. 3. 법률 제6411호로 개정되기 전의 것)」) — 사건 날짜가 아니라 근거 표시라 날짜 검사에서 뺌
_CITE_STRIP = re.compile(
    r"\([^()]{0,160}?(?:선고|판결|결정|참조)[^()]{0,60}\)|(?:대법원|헌법재판소|[가-힣]{2,5}(?:고등|지방|가정|행정)법원)[^,;。]{0,60}?선고\s?[0-9가-힣,\s]{0,24}(?:전원합의체\s?)?(?:판결|결정)|"
    r"\([^()]{0,40}(?:법률|대통령령|총리령|부령)\s?제\s?\d+호[^()]{0,40}\)"
)


def case_fact_reason(sentence: str, stratum: str = "", section: str | None = None) -> str | None:
    """문장이 **개별 사건·사례·연구 참여자의 사실**을 서술하면 이유, 법리·일반 지식이면 None — 판 2.8. 법령·행정규칙은 해당 없음.
    판 3.4 — 이유 이름은 네 묶음: `case_party`(당사자·익명 인물·연구 참여자·원고 같은 역할어가 법리 문장에 나옴) · `case_reference`(사실 구간·「이 사건」·원심·사실 인정·사건 판단) ·
    `case_event`(사건 날짜·과거 경위 서술) · `not_a_statement`(서술어로 안 끝남·닫히지 않은 인용).
    ① `section == "fact"`(판례의 사실·주장·원심·주문 구간) ② 사건 당사자·익명 인물(소외 N·망인·갑/을·「이재○」·○○·甲) ③ 「이 사건」·원심·상고이유·「위 처분」
    ④ 당사자 역할어(원고·피고인·피해자…) + 과거 서술·날짜·금액 ⑤ 판례 이유 본문의 사실 인정·증거 문장 ⑥ 판결요지 안의 사건 판단(수긍·본 것은) ⑦ 연구 참여자·응답자·면담 진술.
    판례 이유 본문(`reason`)은 위에 하나도 안 걸리고 과거 서술도 아닌 문장(법리 서술)만 남김."""
    if stratum in _LEGAL_STRATA:
        return None
    t = unicodedata.normalize("NFC", sentence)
    if section == "fact":
        return "case_reference"
    if _CASE_PARTY_A.search(t) or _ANON.search(t):
        return "case_party"
    if _CASE_REF.search(t) or (stratum == "precedent" and _CASE_REF_PREC.search(t)):
        return "case_reference"
    if t.count('"') % 2 == 1 or t.count("“") > t.count("”"):
        return "not_a_statement"  # 인용이 닫히지 않은 조각 — 다른 사람 말의 일부
    roles = _ROLE_TOKENS.search(t)
    tc = _CITE_STRIP.sub(" ", t)  # 인용·개정 표시를 뺀 글 — 날짜·연도 검사용
    te = re.sub(r"(?<=[다.])\d{1,3}\)\s*$", "", t)  # 끝의 각주 번호(「…하였다.85)」)
    te = re.sub(
        r"\s*[(（][^()（）]{0,160}[)）]\s*[.]?\s*$", "", te
    )  # 끝의 괄호 인용(「…(대법원 … 판결 참조).」)을 뺀 글 — 문장 끝말 검사용
    event_date = _EVENT_DATE.search(tc)
    narrative = _NARRATIVE.search(te)
    if roles and (narrative or event_date or _AMOUNT.search(t)):
        return "case_party"
    if _PARTICIPANT.search(t):
        return "case_party"  # 연구 참여자·응답자·면담 대상 — 한 연구의 사람들(판 3.4: 당사자 표지와 한 이유)
    if stratum == "precedent":
        if event_date or _EVENT_YEAR.search(tc):
            return "case_event"
        if section == "principle":
            if _DISPOSITION.search(t):
                return "case_reference"
            return None
        if _FACT_FINDING.search(t):
            return "case_reference"
        if narrative:
            return "case_event"
        if _CIVIL_PARTY.search(t):
            return "case_party"  # 원고·피고·청구인… 이 법리 문장에 나오는 일은 드묾(피고인·피해자 같은 역할어는 법리에도 쓰여 따로 둠)
        if not _SENT_END.search(te):
            return "not_a_statement"  # 서술어로 안 끝나는 줄(「통상 근무일수·시간: 1주당 5일」「1161_…jpg 2)」)은 법리 서술이 아님
    return None


_CASE_PARTY_Q = re.compile(
    r"(?<![가-힣])(?:원고|피고(?!인)|청구인|피청구인|상고인|피상고인|항소인)(?:들)?(?![가-힣]{2})"
)


def list_reference(text: str) -> str | None:
    """질문·진술이 **글에 없는 목록**(「다음 각 목의 법률」「다음 각 호의 어느 하나」)을 가리키면 그 표현, 아니면 None — 판 2.8(법령·행정규칙은 호출하지 않음 — 법령 조문의 「각 호」는 조건 자체라 따로 둠)."""
    m = _LIST_REF.search(unicodedata.normalize("NFC", text))
    return m.group(0) if m else None


def individual_case_reference(text: str) -> str | None:
    """질문·진술이 **개별 사건의 인물·경위**를 가리키면 그 표현, 아니면 None — 판 2.8(`qg.self_contained`, 법령·행정규칙 갈래는 호출하지 않음).
    소외 N·망인·갑/을·익명(○○·「이재○」·甲)·원고·피고·청구인 같은 당사자 표지 또는 「이 사건」 — 원문 없이 읽으면 누구 이야기인지 모름."""
    t = unicodedata.normalize("NFC", text)
    for rx in (_CASE_PARTY_A, _ANON, _CASE_PARTY_Q):
        m = rx.search(t)
        if m:
            return m.group(0).strip()
    return None


# ───────────────────────────── 원문 글 품질 문(추출 깨짐) · 값 묶음 완전성(D2-0464 추가 범위) ─────────────────────────────
# 독립 감사 판 6(두 감사자 일치 118/120)에서 해로운 결함의 큰 몫은 ① 원문 추출이 깨진 문장(숫자·부호가 흩어짐, 「490,5000원」, 잘린 문장)을 정답·진술 재료로 쓴 것
# ② 원문이 값 둘(「500,000원·200,000원」)·범위(「15~20명」)를 말하는데 한쪽만 정답으로 고른 것이었다.

_G_PUNCT_RUN = re.compile(r"(?:^|\s)[.,·](?:\s?[.,·])+(?=\s|[가-힣]|$)")
_G_DIGIT_RUN = re.compile(r"(?<![\w.,~\-–/:])\d{1,4} \d{1,4}(?![\w.,~\-–/:%])")
_G_EMPTY_REF = re.compile(r"제\s+(?:조|항|호)(?=[의에\s,]|$)")
_G_THOUSANDS = re.compile(
    r"(?<![\d,])\d{1,3}(?:,\d{3})*,\d{4,}(?![\d,])|(?<![\d,])\d{1,3}(?:,\d{3})*,\d{1,2}(?=\s?원)"
)
_G_SPACED_THOUSANDS = re.compile(r"(?<![\w.,])\d{1,3}\s\d{3}(?![\d,])\s?(?:원|명|건|개)")
_G_JAMO = re.compile(r"[ㄱ-ㅎㅏ-ㅣ]{2,}")
_G_PUA = re.compile("[-�]")
_G_UNIT_ORPHAN = re.compile(
    r"(?<![\w])(?:약|총|각)\s(?:센티미터|밀리미터|킬로그램|킬로미터|미터|그램|리터|퍼센트)(?![가-힣])"
)
_G_ONE_CHAR_RUN = re.compile(r"(?<!\w)(?:[가-힣] ){2,}[가-힣](?!\w)")
_G_ORDINALS = frozenset("갑을병정무기경신임계가나다라마바사아자차카타파하")
_G_DANGLING = re.compile(r"(?:^|\s)(?:및|또는|그리고|통해|위해|대해|관한|따른|따라|있는|하는)\s*$")
_G_REVISION_TAG = re.compile(r"^\s*\[(?:제목|전문|일부)?개정|^\s*\[(?:종전|신설|삭제)")


def garbled_reason(text: str) -> str | None:
    """원문 문장이 **추출 과정에서 깨졌으면** 이유 이름, 아니면 None — 숫자·부호가 흩어짐(「106 14 “지」·「, , ,」)·빈 조문 번호(「제 조의」)·깨진 천 단위(「490,5000원」)·
    숫자 없는 단위(「약 센티미터」)·한 글자 낱말 줄(「가 마 를」)·떠돌이 자모·사설 영역 글자·여는 괄호만 있는 잘린 문장·접속어로 끝난 문장·개정 이력 꼬리표. 이런 문장은
    무엇이 정답인지 원문이 말해 주지 않으므로 정답·진술 재료로 쓰지 않는다(D2-0464 추가 — 감사 판 6 의 `broken_text` 13건 중 후보 단계에서 잡을 수 있는 몫)."""
    t = unicodedata.normalize("NFC", text)
    if _G_REVISION_TAG.search(t):
        return "revision_tag"
    if _G_PUNCT_RUN.search(t):
        return "punct_run"
    if _G_DIGIT_RUN.search(t):
        return "scattered_digits"
    if _G_EMPTY_REF.search(t):
        return "empty_article_ref"
    if _G_THOUSANDS.search(t) or _G_SPACED_THOUSANDS.search(t):
        return "broken_thousands"
    if _G_UNIT_ORPHAN.search(t):
        return "orphan_unit"
    if _G_PUA.search(t) or _G_JAMO.search(t):
        return "stray_glyph"
    for m in _G_ONE_CHAR_RUN.finditer(t):
        if any(w not in _G_ORDINALS for w in m.group(0).split()):
            return "one_char_run"
    for o, c in (("(", ")"), ("「", "」"), ("“", "”"), ("[", "]")):
        if t.count(o) > t.count(c):
            return "unclosed_bracket"
    if _G_DANGLING.search(t):
        return "dangling_end"
    return None


def statement_source_ok(sentence: str) -> bool:
    """참거짓 진술의 재료가 되는 원문 문장이 **끝맺은 글**인가 — 서술문(~다·~함·~음 …)이나 마침표로 끝났거나, 한글이 주인인 개조식 조각(진술의 끝맺음은 C1 `format_problem` 이 따로 봄).
    마침표 없이 잘린 **영문**·통계 표기 문장(한글이 글자의 30% 미만)은 진술의 근거가 못 됨 — 감사 판 6 의 「The infamous … saw the then Prime Minister」 꼴."""
    t = re.sub(
        r"\s*\([^()]{0,80}(?:19|20)\d{2}[a-z]?\)\s*(?=[.]?$)", "", sentence.strip()
    )  # 끝의 인용 괄호(「(Benotsch et al., 2013)」)는 걷고 봄
    if len(t) < 12 or re.search(r"[?？]", t):
        return False
    if _STATEMENT_END.search(t) or re.search(r"[.!。][\"”’')\]]*$", t):
        return True
    letters = re.findall(r"[A-Za-z가-힣]", t)
    return bool(letters) and len(re.findall(r"[가-힣]", t)) / len(letters) >= 0.3


_ENUM_GAP = re.compile(
    r"[\s·ㆍ,]{0,3}|\s*(?:및|또는|혹은|이나|과|와|이며)\s*"
)  # 나열 이음(「/」는 사건·결정 번호 꼴이라 뺌)
_RANGE_L = re.compile(r"(?<![\d.,])\d[\d,]*(?:\.\d+)?[가-힣%]{0,3}\s*(?:~|∼|–|—|내지)\s*$")
_RANGE_R = re.compile(r"^\s*(?:~|∼|–|—|내지)\s*\d[\d,]*(?:\.\d+)?[가-힣%]{0,3}")
_RANGE_JOIN = re.compile(r"\s*(?:~|∼|–|—|내지)\s*|-(?=\d)")


def merge_value_sets(text: str, nums: Sequence[Cand], drop: Any = None) -> list[Cand]:
    """한 문장 안에서 **범위·나열로 이어진 수치 후보를 한 정답으로**(`value_set`) — 「15~20명」의 「20명」만, 「500,000원·200,000원」의 한쪽만 정답으로 고르면 원문이 말하는
    값 전부가 아니라 일부라 틀린 정답이 된다(D2-0464 추가 — 감사 판 6 의 `wrong_answer`·`fact_distorted`). 이어짐 = 범위 연결(~·내지·「3년 이상 5년 이하」) 또는 같은 꼴 값의
    나열(「·」「,」「및」「또는」). 묶은 길이가 `ANSWER_MAX_CHARS` 를 넘으면 구성원 전부를 후보에서 뺌(전부를 정답으로 낼 수 없고 일부만 내면 틀림 — `drop("multi_value:too_long")`)."""
    by_sent: dict[tuple[int, int], list[Cand]] = defaultdict(list)
    for c in nums:
        by_sent[(c.sent_start, c.sent_end)].append(c)
    out: list[Cand] = []
    for cs in by_sent.values():
        cs = sorted(cs, key=lambda c: (c.start, c.end))
        i = 0
        while i < len(cs):
            grp = [cs[i]]
            j = i + 1
            while j < len(cs):
                prev, nxt = grp[-1], cs[j]
                gap = text[prev.end : nxt.start]
                rng = bool(_RANGE_JOIN.fullmatch(gap)) or (
                    prev.kind == "boundary_pair"
                    and nxt.kind == "boundary_pair"
                    and re.fullmatch(r"\s?(?:이고|이며|또는|및|,)?\s?", gap) is not None
                )
                enum = _unit_shape(prev.span(text)) == _unit_shape(nxt.span(text)) and bool(
                    _ENUM_GAP.fullmatch(gap)
                )
                if not (rng or enum):
                    break
                grp.append(nxt)
                j += 1
            s0, e0 = grp[0].start, grp[-1].end
            # 범위의 반대쪽 끝이 후보가 아니어서(한두 자리 맨숫자는 목록 번호로 오인해 뺌 — 「15~20명」의 「15」) 묶음에 못 든 경우도 글에서 직접 붙임
            ml = _RANGE_L.search(text[max(s0 - 24, grp[0].sent_start) : s0])
            mr = _RANGE_R.match(text[e0 : min(e0 + 24, grp[-1].sent_end)])
            ext = bool(ml or mr)
            if ml:
                s0 -= len(text[max(s0 - 24, grp[0].sent_start) : s0]) - ml.start()
            if mr:
                e0 += mr.end()
            if len(grp) == 1 and not ext:
                out.append(grp[0])
            elif e0 - s0 > ANSWER_MAX_CHARS:
                if drop is not None:
                    for _ in grp:
                        drop("multi_value:too_long")
            else:
                if drop is not None:
                    drop("multi_value:merged")
                out.append(Cand("value_set", s0, e0, grp[0].sent_start, grp[0].sent_end))
            i = j
    return out


# ───────────────────────────── 지식 열쇠 · 응용 상황 검사(D2-0464) ─────────────────────────────

#: 법령 조각의 조문 제목 줄(`## 제10조의4(무기의 사용)`) — 사실이 든 조문의 번호(「제10조의4」)를 지식 열쇠로 씀
_ART_HEADING = re.compile(
    r"^[ \t]*#{1,6}[ \t]*(제[ \t]?\d+[ \t]?조(?:[ \t]?의[ \t]?\d+)?)(?=[\s(（]|$)", re.M
)
_APP_PERSON = re.compile(r"[가-힣]{2,4}\s?씨(?:는|가|를|의|도|만|와|과|에게|께서)?(?![가-힣])")
_APP_CASE_ROLE = re.compile(r"원고|피고인?|원심|상고|망인|소외\s?\d*|이 사건|위 사건")
_SENT_SPLIT = re.compile(r"(?<=[.?!？。])\s+")


def article_key(text: str, pos: int) -> str | None:
    """조각 글의 `pos` 위치 앞에서 가장 가까운 조문 제목 줄의 번호(공백을 걷은 「제10조의4」). 제목 줄이 앞에 없으면(조문 중간에서 시작한 조각·별표·부칙) None —
    그때는 조문 번호를 요구하지 않고 법령 이름만 요구."""
    last = None
    for m in _ART_HEADING.finditer(text):
        if m.start() > pos:
            break
        last = m
    return re.sub(r"\s+", "", last.group(1)) if last else None


def article_named(text: str, key: str) -> bool:
    """질문·진술이 조문 번호 `key`(「제10조」)를 밝혔나 — 공백을 걷고 찾되 「제10조」가 「제10조의2」의 앞부분이면 아님."""
    flat = re.sub(r"\s+", "", unicodedata.normalize("NFC", text))
    rx = re.escape(key) + ("" if "의" in key else r"(?!의\d)")
    return re.search(rx, flat) is not None


#: 상황절의 끝 — 「…한 경우」「…했을 때」「…하려 할 때」「…하였다면」「…하는데」 (바로 뒤에 쉼표)
_APP_COND_END = (
    r"(?:(?:한|된|는|인|할|던|은)\s*(?:경우|때|상황|사안)"
    r"|[았었였했]을\s*(?:경우|때)|[았었였했]다면|(?:하|되|이)?라면|[한는]다면|[았었였했는]는데|하는데)"
)
_APP_SITUATION = re.compile(rf"^(?P<sit>.{{8,}}?{_APP_COND_END})\s*[,，]\s*(?P<ask>.+)$", re.S)
#: 앞머리의 법령 인용 — 「○○규칙 제8조에 따를 때,」 「도로교통법에 따라」 : 규칙을 부르는 말이지 상황이 아님
_APP_CITE_HEAD = re.compile(
    r"^[^,，]*?(?:제\s?\d+\s?조(?:의\s?\d+)?|법|령|규칙|규정|훈령|예규|지침)(?:\s?제\s?\d+\s?항)?(?:\s?제\s?\d+\s?호)?"
    r"\s*(?:에\s*따(?:라|르면|를\s*때|른다면)|에\s*의(?:하면|하여|할\s*때)|상|에서(?:는)?)\s*[,，]?\s*"
)
#: 구체적 상황의 징표 — 철자 한 글자로 부른 일반 인물(「경찰관 A」「운전자 B 가」). 「A 는 …」처럼 글머리 이름만 있어도 됨
_APP_ACTOR = re.compile(
    r"(?:^|(?<=[가-힣\s]))[A-Z](?=\s?(?:가|는|이|은|를|을|의|에게|와|과|도|만)(?![가-힣])|\s|$)"
)
_APP_ASK = re.compile(
    r"[?？]\s*$|(?:입니까|인가요?|습니까|합니까|됩니까|나요|인지요|는가)\s*[?？]?\s*$"
)


def one_sentence_situation(q: str) -> bool:
    """한 문장 응용 문항이 **구체적 상황절 + 질문**인가(판 3.1) — 「(법령 인용,) 경찰관 A 가 …한 경우, …은 무엇입니까?」.
    상황절은 조건 어미(…한 경우·…했을 때·…하려 할 때·…하였다면)로 끝나 쉼표가 뒤따르고, 법령 인용 머리를 뗀 나머지에 일반 인물(철자 한 글자 A·B)이 나와야 함 —
    규칙을 되풀이한 「…하는 경우」(인물 없음)는 상황이 아님. 질문은 의문형으로 끝남."""
    t = " ".join(q.split())
    head = _APP_CITE_HEAD.match(t)
    if head and not _APP_ACTOR.search(head.group(0)):  # 인용 머리에 인물이 이미 있으면 떼지 않음
        t = t[head.end() :]
    m = _APP_SITUATION.match(t)
    if not m:
        return False
    sit = m.group("sit")
    if len(sit) < 12 or not _APP_ACTOR.search(sit):
        return False
    return bool(_APP_ASK.search(m.group("ask")))


def own_title_names(title: str | None, abbrs: Iterable[str] = ()) -> tuple[str, ...]:
    """조각 자신의 법령·행정규칙 이름과 그 약칭·접미 꼴 — `qg.no_new_entities` 가 새 법령 이름으로 세지 않을 이름들(판 3.1).
    조각 글에는 이름 줄이 없고 질문에 꼭 넣으라고 한 이름은 `출처:` 로만 주므로, 정식 이름을 그대로 쓰거나(「경찰 물리력 행사의 기준과 방법에 관한 규칙」) 끝 낱말만 쓴 약칭
    (「운영규칙」「처리규칙」)이 새 이름으로 잡혔음(저장 파일럿 86건 중 법령 이름 오탐 85건). 이름의 **연속 낱말 부분열**(띄어쓴 꼴·붙인 꼴)만 허용하고 접미를 바꾼 꼴
    (「…규칙」→「…법」)은 허용하지 않음 — 진짜 새 법령 이름은 계속 잡힘."""
    out: set[str] = set()
    for t in (title, *abbrs):
        if not t:
            continue
        words = unicodedata.normalize("NFC", t).split()
        for i in range(len(words)):
            for j in range(i + 1, len(words) + 1):
                out.add(" ".join(words[i:j]))
                out.add("".join(words[i:j]))
    return tuple(sorted(out))


def application_problem(question: str, sentence: str) -> str | None:
    """응용 문항(`application`)의 결정적 점검 — 이유 글 또는 None. 짧은 상황 + 질문 꼴(두 문장 이상, 너무 길지 않음)이고, 상황에 **사건 고유 값**(근거 문장에 없는
    날짜·금액)이나 **사람 이름**(「홍길동 씨」·갑/을·○○·원고/피고)이 없어야 한다. 숫자 자체는 `qg.fact_preserve`(근거 문장에 없는 수 금지)가 이미 막음 —
    여기서는 날짜·금액을 따로 이름 붙여 이유를 알려 주는 몫. 상황이 규칙을 뒤집거나 보태는지(규칙에서 정답이 나오는지)는 왕복 답과 판정이 봄."""
    q = unicodedata.normalize("NFC", question).strip()
    parts = [x for x in _SENT_SPLIT.split(q) if x.strip()]
    # 판 3.1 — 상황절 + 질문이 한 문장에 든 꼴도 허용
    one_ok = len(parts) >= 2 or one_sentence_situation(q)
    if not one_ok:
        return "짧은 상황(두세 문장) 뒤에 질문이 이어지는 꼴이 아님(문장이 하나뿐이고 「…한 경우, …은 무엇입니까?」 꼴의 구체적 상황절도 없음)"
    if len(parts) > 6 or len(q) > 420:
        return "상황이 너무 김(상황 두세 문장 + 질문 한 문장)"
    sn = norm1(sentence)
    for rx, what in ((_FULL_DATE, "날짜"), (_AMOUNT, "금액")):
        for m in rx.finditer(q):
            if norm1(m.group(0)) not in sn:
                return f"상황에 사건 고유 {what} {m.group(0).strip()!r}"
    m2 = _APP_PERSON.search(q)
    if m2:
        return f"상황에 사람 이름 표현 {m2.group(0).strip()!r}"
    ic = individual_case_reference(q) or (m3.group(0) if (m3 := _APP_CASE_ROLE.search(q)) else None)
    if ic:
        return f"상황에 개별 사건의 인물·표현 {ic!r}"
    return None


# ───────────────────────────── 응용 판단(판 3.2) ─────────────────────────────
#
# 감사 판 9(독립 감사 둘)에서 응용 12 중 10 이 두 감사자 일치 「상황만 씌운 조문 회상」이었다 — 규칙의 값을 상황 속에서 그대로 묻기만 했고, 상황 문장을 빼도 질문이 성립했다.
# 진짜 응용은 **상황의 사실이 규칙의 조건·기한·요건에 맞는지 판단**하는 것이다. 정답을 코드가 원문 규칙 문장에서 확인할 수 있게, 판단을 값의 비교로 좁힌다:
# 규칙 문장에 값 N(+단위)과 경계어(이내·이상·이하·미만·초과·까지·전까지)가 있으면 코드가 **상황 값 x** 를 정하고(규칙 문장에 없는 값), 정답은 코드가
# x 와 N 을 비교해 정한 「예」(기준 충족)/「아니오」다. 모델은 x 가 든 짧은 상황과 충족 여부를 묻는 질문만 쓰고, 규칙의 값 N 은 질문에 쓰지 않는다(그 지식을 꺼내야 판단이 선다).
# 상황 값을 빼면 질문이 답을 잃으므로 회상으로 성립할 수 없다.

#: 비교할 수 있는 값의 단위 — 숫자 바로 뒤. 긴 것부터(개월 ≻ 개)
_CMP_NUM = re.compile(
    r"^(?P<n>\d{1,3}(?:,\d{3})+|\d+)\s*"
    r"(?P<u>개월|시간|퍼센트|킬로미터|미터|주|일|분|초|년|세|명|회|건|개|배|%|원|km|kg|cm|m)"
)
_CMP_WORD = re.compile(r"^\s*(?:의\s*)?(이내|이하|이상|미만|초과|전까지|전에|까지|안에|내에)")
_CMP_ANY = re.compile(
    r"\d[\d,]*\s*(?:개월|시간|퍼센트|킬로미터|미터|주|일|분|초|년|세|명|회|건|개|배|%|원|km|kg|cm|m)"
    r"\s*(?:의\s*)?(?:이내|이하|이상|미만|초과|전까지|전에|까지|안에|내에)"
)
#: 경계어 → 비교 방식. le: 상황 값 ≤ N 이 충족, lt: < N, ge: ≥ N, gt: > N, ge_before: 「N일 전까지」 — 기준 시점 x 일 전이 N 일 전 이상(x ≥ N)이면 충족
_CMP_OPS = {
    "이내": "le",
    "이하": "le",
    "안에": "le",
    "내에": "le",
    "까지": "le",
    "이상": "ge",
    "미만": "lt",
    "초과": "gt",
    "전까지": "ge_before",
    "전에": "ge_before",
}


#: 규범 문장의 징표(의무·허용·금지·「…로 한다」) — 「3분 이내에 사라지기도 한다」 같은 현상 서술은 충족 여부를 따질 규칙이 아님
_NORMATIVE = re.compile(
    r"야\s?(?:한다|하|함)|할 수 (?:있|없)|[하해]여서는|[하해]서는|아니\s?(?:된다|한다|하)|하도록|(?:으|)로 한다|의무|금지|허용|되어서는|지 못한다"
)


def compare_holds(op: str, x: int, n: int) -> bool:
    """상황 값 `x` 가 규칙의 기준(`op`, 값 `n`)을 충족하나 — 정답 「예/아니오」 를 정하는 유일한 함수(postcheck·시험이 같은 함수)."""
    return {
        "le": x <= n,
        "lt": x < n,
        "ge": x >= n,
        "gt": x > n,
        "ge_before": x >= n,
    }[op]


def compare_spec(sentence: str, s: int, e: int, *, legal: bool = False) -> dict[str, Any] | None:
    """규칙 문장 `sentence` 의 정답 구간 `[s, e)`(문장 안 좌표)가 비교 가능한 기준(정수 + 단위 + 경계어)이면 {n, n_text, unit, op, word, rule}, 아니면 None.
    버리는 경우(방향·값이 모호해 정답을 코드가 못 정함): 날짜(「3월 5일」·네 자리 연도) · 경계어 없는 값(「임기는 2년」) · 「전 N일 이내」 · 같은 문장에 경계 값이 둘 이상 ·
    단서(「다만」)가 있는 문장 · 규범 문장이 아닌 것(`legal` 은 법령·행정규칙 문장이라 모두 규범으로 봄)."""
    span = sentence[s:e]
    m = _CMP_NUM.match(span)
    if not m or not (legal or _NORMATIVE.search(sentence)):
        return None
    n_txt, unit = m.group("n"), m.group("u")
    n = int(n_txt.replace(",", ""))
    pre = sentence[max(0, s - 8) : s]
    if (
        not 1 <= n <= 100000
        or (unit == "년" and n >= 100)
        or (unit == "일" and re.search(r"월\s*$", pre))
        or re.search(r"[\d.,]$", pre)
        or "다만" in sentence
        or len(_CMP_ANY.findall(sentence)) > 1
    ):
        return None
    w = _CMP_WORD.match(span[m.end() :] + sentence[e : e + 8])
    if not w:
        return None
    word = w.group(1)
    before_ref = bool(re.search(r"전\s*$", pre))  # 「예정일 전 15일까지」
    if before_ref and word == "까지":
        word = "전까지"
    elif before_ref:
        return None
    return {
        "n": n,
        "n_text": n_txt,
        "unit": unit,
        "op": _CMP_OPS[word],
        "word": word,
        "rule": f"{n_txt}{unit} {word}",
    }


def _uniq_ints(vals: Iterable[int]) -> list[int]:
    seen: list[int] = []
    for v in vals:
        if v not in seen:
            seen.append(v)
    return seen


def pick_situation(spec: Mapping[str, Any], sentence: str, key: str) -> dict[str, Any] | None:
    """규칙 기준 `spec` 에 맞서는 **상황 값 x** 를 코드가 정함(결정적: `sha256(key)`) — 충족(예)과 위반(아니오)을 절반씩, N 과 같은 값·규칙 문장에 이미 있는 수는 쓰지 않음.
    반환 = `spec` + {x, x_text, fits, label(예|아니오)}. 고를 값이 없으면 None."""
    n, op = int(spec["n"]), str(spec["op"])
    below = _uniq_ints(v for v in (n - 1, n - 2, n // 2, n - 3, n // 3) if 1 <= v < n)
    above = _uniq_ints(v for v in (n + 1, n + 2, n * 2, n + max(1, n // 2), n + 3) if v > n)
    taken = {
        int(t.replace(",", ""))
        for t in re.findall(r"\d[\d,]*", sentence)
        if t.replace(",", "").isdigit()
    }
    sat, vio = (below, above) if op in ("le", "lt") else (above, below)
    sat = [v for v in sat if v not in taken]
    vio = [v for v in vio if v not in taken]
    want_yes = int(sha_hex(f"{key}:yn")[:8], 16) % 2 == 0
    pool = (sat or vio) if want_yes else (vio or sat)
    if not pool:
        return None
    x = pool[int(sha_hex(f"{key}:x")[:8], 16) % len(pool)]
    fits = compare_holds(op, x, n)
    x_text = (f"{x:,}" if "," in str(spec["n_text"]) else str(x)) + str(spec["unit"])
    return {**spec, "x": x, "x_text": x_text, "fits": fits, "label": "예" if fits else "아니오"}


def application_explanation(app: Mapping[str, Any]) -> str:
    """응용 문항의 정답 글 — 라벨 + 코드가 쓴 한 줄 근거(규칙의 기준과 상황 값). CPT 글에서 규칙의 값을 꺼내 쓰는 연습이 되도록 라벨만 두지 않음."""
    verb = "충족합니다" if app["fits"] else "충족하지 못합니다"
    return f"{app['label']}. 규칙이 정한 기준은 「{app['rule']}」인데 상황의 값은 {app['x_text']}이므로 이 기준을 {verb}."


_APP_WH = re.compile(r"얼마|몇|무엇|무슨|언제|누구|어느|어떤|어디|어떻게|어떠한")
_APP_YN_END = re.compile(r"(?:니까|가요|나요)\s*[?？]?\s*$")
#: 규칙 충족 여부를 묻는 낱말 / 방향을 뒤집는 낱말 — 코드 정답 「예」는 「기준 충족」이라 질문이 위반 여부를 물으면 정답이 거꾸로 됨
_APP_POS = re.compile(r"지킨|지켰|지키|충족|해당|부합|맞는|맞게|준수|적합|만족")
_APP_NEG = re.compile(
    r"위반|위배|어긋|벗어|못한|못했|미달|넘[었은]|지\s?않|지\s?못|아닌|않습니까|부적합|불충족|안\s?됩"
)


def application_judgment_problem(question: str, app: Mapping[str, Any] | None) -> str | None:
    """응용 문항의 **적용 판단** 점검(`qg.application_ok`) — 이유 글 또는 None. 상황 문장을 빼도 성립하는 규칙 회상 응용을 결정적으로 거른다:
    ① 판단이 없는 응용(`app` 없음 — 규칙의 값·주체·용어를 상황 속에서 그대로 묻는 옛 꼴) ② 코드가 정한 상황 값 x 가 질문에 없음 ③ 규칙의 값 N 이 질문에 있음(꺼내 쓸 지식이 노출)
    ④ 값·무엇·누구를 묻는 질문(정답이 「예/아니오」 인 판단 질문이 아님) ⑤ 규칙 충족 여부를 묻는 낱말이 없거나 방향이 뒤집힘."""
    if not app:
        return (
            "적용 판단이 없는 응용 — 규칙의 값·주체·용어를 상황 속에서 그대로 묻는 것은 상황 문장을 빼도 성립하는 규칙 회상입니다. "
            "상황의 값이 규칙의 기준을 충족하는지 판단하게 하는 질문이어야 합니다"
        )
    q = unicodedata.normalize("NFC", question).strip()
    q2 = re.sub(r"(?<=\d),(?=\d{3})", "", q)
    ux = re.escape(str(app["unit"]))
    if not re.search(rf"(?<![\d.]){int(app['x'])}\s*{ux}", q2):
        return f"상황에 코드가 정한 상황 값 「{app['x_text']}」 이 없음 — 이 값이 규칙의 기준과 비교되는 상황이어야 함"
    if re.search(rf"(?<![\d.]){int(app['n'])}\s*{ux}", q2):
        return f"질문에 규칙의 값 「{app['n_text']}{app['unit']}」 이 있음 — 규칙의 값은 꺼내 써야 할 지식이라 질문에 쓰지 않음"
    parts = [x for x in _SENT_SPLIT.split(q) if x.strip()]
    ask = parts[-1] if parts else q
    if len(parts) == 1 and re.search(r"[,，]", ask):
        ask = re.split(r"[,，]", ask)[-1]
    if _APP_WH.search(ask) or not _APP_YN_END.search(q):
        return "예/아니오로 답하는 판단 질문이 아님(값·무엇·누구·언제를 묻거나 의문형으로 끝나지 않음) — 「…의 기준을 충족합니까?」 꼴이어야 함"
    if _APP_NEG.search(ask) or not _APP_POS.search(ask):
        return (
            "질문이 규칙의 기준을 충족하는지 묻는 꼴이 아님 — 「충족합니까·지킨 것에 해당합니까·부합합니까」 처럼 충족 여부를 묻고 "
            "위반·미달·「~하지 않은」 같은 반대 방향의 말로 묻지 않음(정답 「예」 = 기준 충족)"
        )
    return None


# ───────────────────────────── 판 3.3 — 사건 고유 값·질문 답 종류·주제 이름 (판 3.4: 앞 둘은 알아보기만, 기록만) ─────
#
# 독립 감사 판 11(두 감사자, `work/p3-baseline/audit11`)이 낸 결함을 알아보는 순수 함수들. 판 3.4(D2-0469)에서 ①②는 **탈락·자리 막기에 쓰지 않고 기록에만** 쓰고
# (`case_value_swap`·`answer_kind`), 판 3.3 의 「또는」 갈래·식별형 응용은 되돌려 지움.

# ① 판례 요지를 옮긴 문장(바로 뒤에 사건 인용이 따름)과 판례 갈래의 문장은 값이 사건 고유 사실인 경우가 많다. 사건의 나이·금액·날짜를 바꿔도 법리가 그대로라
#    바꾼 진술이 거짓이 아니다(감사 판 11 Q017: 「9세」→「10세」 인데 「어린이이므로 구호 필요」 법리는 그대로). 경계어가 있는 규범 값(「N년 이하」)만 거짓 바꿈을 허용
_CASE_CITE_AFTER = re.compile(
    r"^[\s)\]」』]*(?:(?:[大憲]判|大決|憲決|대판|대결|헌재)\s?\d"
    r"|(?:대법원|헌법재판소|[가-힣]{2,6}(?:고등법원|지방법원|고법|지법))\s?\(?\d{4})"
)
_CASE_CITE_INSIDE = re.compile(r"[大憲]判|大決|憲決|대판\s?\d|대결\s?\d")


def case_holding_context(text: str, sent_start: int, sent_end: int, stratum: str = "") -> bool:
    """이 문장이 판례의 사건 사실·결론을 말하는 자리인가 — 판례 갈래이거나, 문장 안·바로 뒤에 사건 인용(「大判 2001…」·「대판 2001…」·「대법원 2001. 8. 21.」)이 있음."""
    if stratum == "precedent":
        return True
    return bool(
        _CASE_CITE_AFTER.match(text[sent_end : sent_end + 40])
        or _CASE_CITE_INSIDE.search(text[sent_start:sent_end])
    )


def case_value_swap_blocked(
    kind: str, text: str, sent_start: int, sent_end: int, stratum: str = ""
) -> str | None:
    """참거짓의 거짓 값 바꿈을 막는 이유(판 3.3) 또는 None — 판례 사건 문장의 **경계어 없는 수치**(`number`)는 바꿔도 법리가 그대로 참일 수 있음.
    경계어가 붙은 규범 값(`boundary_pair`)과 주체·정의 용어는 이 규칙 밖."""
    if kind == "number" and case_holding_context(text, sent_start, sent_end, stratum):
        return "case_fact_value"
    return None


# ② 질문이 묻는 것과 정답의 종류가 어긋남(Q031: 「…돌아가게 해야 하는 것은 무엇입니까?」 의 정답이 「측정회수」). 값싼 판별: 정답이 측정값의 이름(횟수·시간·거리…)인데
#    질문에 그 값을 묻는 말(몇·얼마·횟수·시간·측정…)이 하나도 없음
_MEASURE_HEAD = re.compile(
    r"(?:회수|횟수|시간|거리|점수|개수|금액|기간|속도|길이|높이|무게|비율|인원|수량)$"
)
_MEASURE_ASK = re.compile(
    r"몇|얼마|언제|기간|횟수|회수|시간|거리|점수|개수|금액|속도|길이|높이|무게|비율|인원|수량|측정|기록|어느\s?정도"
)


def answer_kind_problem(question: str, span: str, kind: str, form: str) -> str | None:
    """구절·값 질문의 정답 종류가 질문이 묻는 것과 어긋나면 이유, 아니면 None(판 3.3). 정답(주체 꼴)이 측정값의 이름(「측정회수」「소요시간」)인데 질문이 수량·시간·횟수를
    묻는 말(몇·얼마·언제·횟수·시간·거리·점수·측정·기록…)이 없이 행위·자세·절차만 묻는 경우 — 질문·정답의 뜻이 성립하지 않음."""
    if form not in ("span_question", "value_question") or kind != "subject":
        return None
    core = re.sub(r"\s+", "", span)
    if _MEASURE_HEAD.search(core) and not _MEASURE_ASK.search(question):
        return (
            f"정답 「{span}」 은 측정값의 이름인데 질문이 그 값(몇·얼마·횟수·시간·거리…)을 묻는 꼴이 아님 — "
            "질문이 묻는 것(행위·자세·절차)과 정답 종류가 어긋남"
        )
    return None


# ⑤ 주제 이름(감사 판 11 key_not_named 13건) — 교재·논문·매뉴얼·별표 질문이 법령 이름·주제 이름 없이 내용만 묻는 경우가 많다. 조각 안의 머리글·앞 조각의 마지막 머리글·문서 제목에서
#    주제 이름을 프롬프트에 주고, 질문에 그 이름의 핵심어가 하나라도 있는지 본다.
_HEAD_LINE = re.compile(r"^[ \t]*(#{1,6})[ \t]+(.+?)[ \t]*$", re.M)
_HEAD_NUMBER = re.compile(
    r"^(?:제\s?\d+\s?[장절편관항]|\(?\d{1,2}[.)]|\(\d{1,2}\)|[가-하][.)]|[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]+[.)]?|\d+(?:\.\d+)+)\s*"
)
_HEAD_BRACKET = re.compile(r"\s*[\[［][^\]］]{0,60}[\]］]\s*")
_TOPIC_STOP = frozenset(
    [
        "개요",
        "서론",
        "결론",
        "머리말",
        "들어가며",
        "목적",
        "참고",
        "요약",
        "초록",
        "서문",
        "일반",
        "기본",
        "이해",
        "연구",
        "사항",
        "내용",
        "방법",
        "절차",
        "유의",
        "개념",
        "정의",
        "의의",
        "필요성",
        "현황",
        "문제",
        "대한",
        "관한",
        "관련",
        "중요",
        "주요",
        "제정",
    ]
)
_TOPIC_JOSA = re.compile(
    r"(?:에서의|으로의|에서|으로|에게|에는|에도|이란|이라|란|의|에|을|를|은|는|이|가|과|와|도|만|로)$"
)


def heading_lines(text: str) -> list[tuple[int, str]]:
    """조각 글의 머리글 줄 (위치, 머리글 글) — `#` 으로 시작하는 줄. 정리 전 원문 글."""
    return [(m.start(), m.group(2)) for m in _HEAD_LINE.finditer(text)]


def clean_heading(title: str) -> str:
    """머리글의 번호(「제2절」·「(1)」·「2.」)·개정 표지(「[제정 2011. 5. 23, 경찰청훈령 제632호]」)·끝의 쌍점을 걷은 글."""
    t = unicodedata.normalize("NFC", title).strip()
    t = _HEAD_BRACKET.sub(" ", t).strip()
    for _ in range(2):
        t = _HEAD_NUMBER.sub("", t, count=1).strip()
    return t.strip(" :：·-").strip()


def topic_keywords(name: str) -> list[str]:
    """주제 이름의 핵심어(한글 두 글자 이상 낱말에서 끝 조사를 걷고, 일반어·두 글자 미만을 뺀 것) — 질문에 이 중 하나가 있으면 주제를 이름으로 불렀다고 봄."""
    out: list[str] = []
    for w in re.findall(r"[가-힣]{2,}", unicodedata.normalize("NFC", name)):
        for _ in range(2):
            w2 = _TOPIC_JOSA.sub("", w)
            if len(w2) >= 2:
                w = w2
        if len(w) >= 2 and w not in _TOPIC_STOP and w not in out:
            out.append(w)
    return out


def topic_named(question: str, names: Iterable[str]) -> bool | None:
    """질문에 주제 이름들의 핵심어가 하나라도 있나 — 핵심어가 하나도 없으면(이름이 영문·일반어뿐) None(판단 불가 → 검사 skip)."""
    flat = norm1(question)
    kws = [k for n in names for k in topic_keywords(n)]
    if not kws:
        return None
    return any(norm1(k) in flat for k in kws)


def hangul_ratio(text: str) -> tuple[float | None, int]:
    """글자(문자) 중 한글의 몫과 글자 수 — 숫자·부호·공백은 세지 않음. 글자가 없으면 (None, 0)."""
    letters = [c for c in unicodedata.normalize("NFC", text) if c.isalpha()]
    if not letters:
        return None, 0
    return sum("가" <= c <= "힣" for c in letters) / len(letters), len(letters)


#: 질문·진술이 한국어라고 보는 한글 글자 몫의 하한 — 한국어 문장 속 영문 약어·외국어 고유명사(DNA·Habermas)는 이보다 훨씬 적다
KOREAN_MIN_RATIO = 0.5


def korean_problem(text: str, *, span: str | None = None, min_letters: int = 6) -> str | None:
    """질문·진술이 한국어가 아니면 이유 글(감사 판 9 Q022 — 독일어 원문 조각에서 질문 전체가 독일어). 참거짓 진술은 정답 구절(원문 글 그대로)을 뺀 나머지로 본다.
    글자 수가 적으면(숫자·약어뿐) 판단하지 않음."""
    t = text.replace(span, " ") if span else text
    r, n = hangul_ratio(t)
    if r is None or n < min_letters or r >= KOREAN_MIN_RATIO:
        return None
    return f"질문(진술)이 한국어가 아님(글자 {n} 개 중 한글 {r:.0%}) — 원문이 외국어여도 질문·진술은 한국어로 씀"


# ───────────────────────────── 거를 문장(판 3.2) ─────────────────────────────

#: 「제2조(다른 규칙의 개정)」 — 이 조문의 본문은 **다른 법령의 글**을 고치는 말이라 이 법령의 규칙이 아님(감사 판 9 Q008: 체력관리 규칙 부칙이 고친 직장훈련 시행규칙 별표의 내용을 체력관리 규칙의 규정으로 제시)
_AMEND_HEAD = re.compile(r"제\s?\d+\s?조(?:의\s?\d+)?\s*[\(（]([^()（）\n]{1,40})[\)）]")
_AMEND_OTHER = re.compile(r"다른[^()（）\n]{0,20}(?:개정|폐지)|타\s?법령")
#: 「2. 제1호에 따른 시험을 제외한 시험: …」 — 형제 호(같은 목록의 다른 항목)를 가리키는 항목은 그 항목을 같이 읽어야 뜻이 서서, 질문에서 한정이 빠지기 쉬움(감사 판 9 Q030)
_SIBLING_ITEM_REF = re.compile(
    r"(?<![조항목\d·ㆍ,、])(?<!호와 )(?<!호 및 )(?<!호 또는 )제\s?\d+\s?호(?:의\s?\d+)?\s?(?:에\s?따른|에\s?해당|의|와|과|및|또는|외의)"
)


def amends_other_law(text: str, pos: int) -> bool:
    """`pos` 앞에서 가장 가까운 조문 제목이 「다른 … 개정」이면 True — 그 아래 글은 다른 법령의 개정 문안."""
    last = None
    for m in _AMEND_HEAD.finditer(text):
        if m.start() > pos:
            break
        last = m
    return bool(last and _AMEND_OTHER.search(last.group(1)))


def sibling_item_reference(text: str, pos: int) -> bool:
    """`pos` 가 든 줄이 목록 항목이고 같은 목록의 다른 호(「제1호에 따른 …」)를 가리키면 True."""
    ls = text.rfind("\n", 0, pos) + 1
    le = text.find("\n", pos)
    line = text[ls : le if le != -1 else len(text)]
    return bool(_ITEM_HEAD.match(line) and _SIBLING_ITEM_REF.search(line))


#: 후보 뽑기 기억(`candidate_memo` 안에서만 켜짐) — (글, 경계어, 갈래) → (후보들, 거른 이유 수, 기록만 규칙 수)
_MemoKey = tuple[str, tuple[str, ...], str]
_MemoVal = tuple[tuple[Cand, ...], dict[str, int], dict[str, int]]
_CAND_MEMO: dict[_MemoKey, _MemoVal] | None = None


@contextmanager
def candidate_memo() -> Iterator[None]:
    """이 안에서는 같은 (글, 경계어, 갈래)의 `extract_candidates` 를 한 번만 셈 — 계획 단계가 같은 조각의 후보를 문서 풀 짓기(`build_doc_pool`)와
    자리 배정(`assign_slots`)에서 두 번 뽑던 것(논문 전체 조각 약 36만 — 계획 시간의 절반). 후보 뽑기는 글·인수만의 결정적 함수이고 `Cand` 는 바뀌지 않는 값이라
    결과가 같다(거른 이유·기록만 규칙 수도 처음 셀 때 따로 모아 두었다가 부른 쪽 사전에 같은 순서로 더함). 벗어나면 기억을 버림(메모리)."""
    global _CAND_MEMO
    prev = _CAND_MEMO
    if prev is None:
        _CAND_MEMO = {}
    try:
        yield
    finally:
        _CAND_MEMO = prev


def extract_candidates(
    text: str,
    *,
    boundary_terms: Iterable[str] = FC.DEFAULT_BOUNDARY_TERMS,
    stratum: str = "",
    drops: dict[str, int] | None = None,
    recorded: dict[str, int] | None = None,
) -> list[Cand]:
    """`_extract_candidates` 그대로(설명은 그쪽) — `candidate_memo` 안이면 같은 인수의 결과를 다시 씀."""
    memo = _CAND_MEMO
    if memo is None:
        return _extract_candidates(
            text, boundary_terms=boundary_terms, stratum=stratum, drops=drops, recorded=recorded
        )
    terms = tuple(boundary_terms)
    key = (text, terms, stratum)
    hit = memo.get(key)
    if hit is None:
        d: dict[str, int] = {}
        r: dict[str, int] = {}
        cands = _extract_candidates(
            text, boundary_terms=terms, stratum=stratum, drops=d, recorded=r
        )
        hit = memo[key] = (tuple(cands), d, r)
    for src, dst in ((hit[1], drops), (hit[2], recorded)):
        if dst is not None:
            for k, v in src.items():
                dst[k] = dst.get(k, 0) + v
    return list(hit[0])


def _extract_candidates(
    text: str,
    *,
    boundary_terms: Iterable[str] = FC.DEFAULT_BOUNDARY_TERMS,
    stratum: str = "",
    drops: dict[str, int] | None = None,
    recorded: dict[str, int] | None = None,
) -> list[Cand]:
    """한 조각 글에서 답 후보를 결정적으로(문서 안 위치 순) 뽑음. 답 ≤ ANSWER_MAX_CHARS(목록만 LIST_ANSWER_MAX_CHARS).

    ① 수치·기간·금액(+단위), 뒤에 경계어가 붙으면 「수치 + 경계어」 짝 하나로만(경계어를 떼면 답이 부정확) ② 주체(「…은/는 … 한다」의 맨 앞 구)
    ③ 정의 용어(「…이란 … 말한다」) ④ 호 목록(조각 안에서 닫힐 때만) ⑤ 판례 결론 구절(판례 갈래만, 사건 당사자·절차를 말하는 문장은 제외).
    `drops` 를 주면 거른 이유별 개수를 거기에 더함(측정용 — 반환값은 같음). `recorded` 를 주면 **거르지 않고 기록만 하는** 규칙의 발동 수를 더함(판 3.4 — `generic_role_answer`)."""
    spans = sentence_spans(text)
    out: list[Cand] = []
    terms = {t for t in boundary_terms if t != "내지"}
    ok_len = len(FC.prep(text)) == len(text)

    def drop(reason: str) -> None:
        if drops is not None:
            drops[reason] = drops.get(reason, 0) + 1

    skip_sent: set[tuple[int, int]] = set()
    sections = (
        precedent_sections(text) if stratum == "precedent" else None
    )  # 판 2.8 — 판례는 구간(법리·사실·이유)별로 가림
    for s, e in spans:
        st = text[s:e]
        if _META_SENT.search(st) or not SENT_MIN <= e - s <= SENT_MAX:
            skip_sent.add((s, e))
            continue
        gr = garbled_reason(st)
        if gr:  # D2-0464 추가 — 추출이 깨진 문장은 정답·진술 재료가 못 됨
            skip_sent.add((s, e))
            drop(f"garbled:{gr}")
            continue
        why = sentence_low_value(st, stratum)
        if why:  # 판 2.6 — 사건 처리 결과·공문 번호·이용허락·그림표 이름 문장은 통째로
            skip_sent.add((s, e))
            drop(why if why == "doc_number" else f"sentence:{why}")  # 판 3.4 — 문서 번호는 한 이유
            continue
        why = case_fact_reason(st, stratum, section_at(sections, s))
        if why:  # 판 2.8 — 개별 사건·사례·연구 참여자 사실 문장은 통째로(판례는 법리 구간·법리 문장만 남음)
            skip_sent.add((s, e))
            drop(f"sentence:case_fact:{why}")
            continue
        # 판 3.2 — 다른 법령을 고치는 개정 조문의 문안(이 법령의 규칙이 아님)·형제 호를 가리키는 목록 항목(한정이 빠지기 쉬움)
        if stratum in _LEGAL_STRATA and amends_other_law(text, s):
            skip_sent.add((s, e))
            drop("sentence:amends_other_law")
        elif sibling_item_reference(text, s):
            skip_sent.add((s, e))
            drop("sentence:sibling_item_reference")

    def add(kind: str, s: int, e: int, sent: tuple[int, int]) -> None:
        if (
            e - s < 1
            or "\n" in text[s:e]
            and kind != "list"
            or (kind != "list" and e - s > ANSWER_MAX_CHARS)
        ):
            return
        why = low_value_reason(kind, text[s:e], text[sent[0] : sent[1]], stratum, text[e : e + 8])
        if why:
            drop(why)
            return  # 판 2.5 — 배울 가치 낮은 정답(절차 날짜·역할어·잘린 숫자)은 후보로 안 뽑음
        if recorded is not None and generic_role_recorded(kind, text[s:e], stratum):
            recorded["generic_role_answer"] = recorded.get("generic_role_answer", 0) + 1
        out.append(Cand(kind, s, e, sent[0], sent[1]))

    # ① 수치 — numnorm-1 값(FC.values)과 같은 자리. 판 2.3: 끝의 공백·쉼표 걷기 + 값이 아닌 숫자(각주·인용 연도·사건번호·전화번호·부호 번호) 거르기
    if ok_len:
        t = FC.prep(text)
        cites = _citation_spans(text)
        for v in _merge_values(FC.values(text), t, text):
            vs, ve = v.start, v.end
            while ve > vs and text[ve - 1] in " ,\t":
                ve -= 1
            if ve <= vs:
                continue
            sent = sentence_of(spans, vs, ve)
            if sent is None or sent in skip_sent:
                continue
            span = text[vs:ve]
            if (vs > 0 and text[vs - 1] == "제") or re.search(r"[항호조]$", span):
                continue  # 「제3항」·「3호」 는 값이 아니라 조문 번호
            if re.fullmatch(r"\d{1,2}[.)]?", span.strip()):
                continue
            nn = number_noise(text, vs, ve, cites)
            if nn:
                drop(nn if nn == "doc_number" else f"number:{nn}")
                continue
            m = _BOUNDARY_AFTER.match(t[ve : ve + 4]) if terms else None
            if m and m.group(1) in terms:
                add("boundary_pair", vs, ve + m.end(), sent)
            else:
                add("number", vs, ve, sent)
    nums = [c for c in out if c.kind in ("number", "boundary_pair")]
    if nums:  # D2-0464 추가 — 범위·나열로 이어진 수치는 한 정답(`value_set`)으로, 너무 길면 구성원 전부를 뺌
        out[:] = [c for c in out if c not in nums] + merge_value_sets(text, nums, drop)
    for s, e in spans:
        if (s, e) in skip_sent:
            continue
        sent_text = text[s:e]
        # ② 주체
        m = _SUBJECT.match(sent_text)
        if (
            m
            and len(sent_text) >= 20
            and _SUBJ_PRED.search(sent_text)
            and not _DEICTIC_HEAD.match(m.group("subj") + " ")
            and not re.search(r"\d", m.group("subj"))
            and m.group("subj").count(" ") <= 2
            and not m.group("subj").rstrip().endswith(_ADVERBIAL_END)
            and subject_phrase_ok(m.group("subj").rstrip()) is None
        ):
            add("subject", s, s + len(m.group("subj").rstrip()), (s, e))
        # ③ 정의 용어 — 따옴표 용어 또는 문장 맨 앞 용어(판 2.3: 앞에 절이 붙은 것·막연한 낱말 거절)
        dt = definition_term_span(sent_text)
        if dt:  # 판 3.4 — 온전한 명사구가 아닌 정의 용어(「대통령령으로 정하는 사람」)는 `add` 의 `answer_phrase` 한 이유로 거름
            add("definition", s + dt[0], s + dt[1], (s, e))
        # ⑤ 판례 결론 — 당사자·원심·상고를 말하는 결론은 문장째 거르는 `case_fact` 가 먼저 걸러 옴(판 3.4: 옛 `conclusion:case_specific` 삭제)
        if stratum == "precedent":
            c = _CONCLUSION.search(sent_text)
            if c and len(sent_text) >= 20:
                add("conclusion", s + c.start(), s + c.end(), (s, e))
    # ④ 호 목록 — 줄 단위. 도입 줄은 항 번호(①)로 시작해도 되고, 항목은 「1.」「가.」「-」 꼴(동그라미 번호는 항이라 항목이 아님)
    lines: list[tuple[int, int, str]] = []
    pos = 0
    for ln in text.split("\n"):
        lines.append((pos, pos + len(ln), ln))
        pos += len(ln) + 1
    i = 0
    while i < len(lines):
        ls, le, ln = lines[i]
        if (
            ln.strip()
            and not _ITEM_HEAD.match(ln)
            and not ln.lstrip().startswith(("#", "|", ">"))
            and _LEAD.search(ln.strip())
        ):
            j = i + 1
            while j < len(lines) and lines[j][2].strip() and _ITEM_HEAD.match(lines[j][2]):
                j += 1
            n_items = j - (i + 1)
            closed = j < len(
                lines
            )  # 목록 다음 줄(빈 줄이든 다른 글이든)이 조각 안에 있어야 닫힌 것
            if 2 <= n_items <= LIST_MAX_ITEMS and closed:
                bs, be = lines[i + 1][0], lines[j - 1][1]
                hm = _LIST_HEAD.match(ln)
                lead_s = ls + (hm.end() if hm else len(ln) - len(ln.lstrip()))
                lead_e = ls + len(ln.rstrip())
                # 정답 문장 = 도입 줄부터 마지막 항목 끝까지(구절을 품어야 함 — QG-08)
                if be - bs <= LIST_ANSWER_MAX_CHARS and SENT_MIN <= lead_e - lead_s <= SENT_MAX:
                    why = (
                        (f"garbled:{g}" if (g := garbled_reason(text[lead_s:be])) else None)
                        or sentence_low_value(text[lead_s:be], stratum)
                        or (
                            f"case_fact:{cf}"
                            if (
                                cf := case_fact_reason(
                                    text[lead_s:be], stratum, section_at(sections, lead_s)
                                )
                            )
                            else None
                        )
                    )
                    if why:
                        drop(why if why == "doc_number" else f"sentence:{why}")
                    else:
                        out.append(Cand("list", bs, be, lead_s, be))
            i = max(j, i + 1)
        else:
            i += 1
    out.sort(key=lambda c: (c.start, c.end, c.kind))
    return out


_COORD_GAP = re.compile(r"[\s·ㆍ,/]{0,3}|\s*(?:및|또는|혹은|이나|과|와|이며)\s*")


def ambiguous_values(text: str, cands: Sequence[Cand]) -> set[tuple[int, int]]:
    """질문으로 물으면 **답이 둘로 갈리는 값 후보**의 (시작, 끝) 집합 — 판 2.8(감사 판 5 「분기별 500,000원·200,000원」「112 … 119」: 원문에 값이 둘이라 어느 쪽도 답).
    ① 같은 문장에서 같은 단위 꼴의 값이 「·」「,」「및」「또는」 로 나란히 나열된 것 ② 0 으로 시작하지 않는 2~4 자리 맨숫자(「112」「119」)가 200자 안에 같은 자릿수로 둘 이상 있는 것.
    참거짓의 값 바꾸기에는 영향이 없음(한 값만 바꾸어도 나머지가 남아 거짓이 서므로) — 구절·값 질문 꼴만 이 집합을 피함."""
    vals = [c for c in cands if c.kind in ("number", "boundary_pair")]
    out: set[tuple[int, int]] = set()
    by_sent: dict[tuple[int, int], list[Cand]] = defaultdict(list)
    for c in vals:
        by_sent[(c.sent_start, c.sent_end)].append(c)
    for cs in by_sent.values():
        cs.sort(key=lambda c: c.start)
        for a, b in zip(cs, cs[1:], strict=False):
            if _unit_shape(a.span(text)) == _unit_shape(b.span(text)) and _COORD_GAP.fullmatch(
                text[a.end : b.start]
            ):
                out.add((a.start, a.end))
                out.add((b.start, b.end))
    bare = [
        c
        for c in vals
        if re.fullmatch(r"[1-9]\d{1,3}", c.span(text).strip())
        and not 1900 <= int(c.span(text).strip()) <= 2100
    ]
    for a in bare:
        sa = a.span(text).strip()
        for b in bare:
            sb = b.span(text).strip()
            if a is not b and len(sa) == len(sb) and sa != sb and abs(a.start - b.start) <= 200:
                out.add((a.start, a.end))
                out.add((b.start, b.end))
    return out


# ───────────────────────────── 값 바꾸기 ─────────────────────────────

_BOUND_SWAP = {
    "이상": ("초과", "미만", "이하"),
    "이하": ("미만", "초과", "이상"),
    "초과": ("이상", "이하", "미만"),
    "미만": ("이하", "이상", "초과"),
    "이내": (
        "초과",
        "이상",
    ),  # 판 2.8 — 「이내 → 미만」은 경계 한 점 차이라 일상 글에서는 같은 뜻(감사 판 5: 「1개월 이내 → 1개월 미만」)이라 뺌
}
#: 판 2.8 — 경계 한 점(이상↔초과, 이하↔미만)만 다른 바꿈은 법령 갈래에서만(규정이 바로 그 경계). 그 밖의 갈래는 방향이 반대인 바꿈만
_BOUND_SWAP_OPPOSITE = {
    "이상": ("미만", "이하"),
    "이하": ("초과", "이상"),
    "초과": ("이하", "미만"),
    "미만": ("이상", "초과"),
    "이내": ("초과", "이상"),
}


def normalize_number_format(original: str, candidate: str) -> str:
    """숫자 표기를 원문 표기로 맞춤(config qa_rules.normalize_number_format — v1 「1.35e+06원」「1980년년대」 사고): 원문이 천 단위 쉼표를 쓰면 쓰고 아니면 걷음."""
    m0 = _NUM_PARTS.match(original)
    m1 = _NUM_PARTS.match(candidate)
    if not m0 or not m1:
        return candidate
    digits = m1.group("num").replace(",", "")
    if "." in digits:
        return candidate
    num = f"{int(digits):,}" if "," in m0.group("num") else digits
    return m1.group("pre") + num + m1.group("rest")


#: 값 바꾸기의 개연성 검사용 — 달별 일수(2월은 윤년 여부를 따로), 세는 단위(연도로 보지 않음)
_DIM = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
_DIM_ANY_YEAR = (
    31,
    29,
    31,
    30,
    31,
    30,
    31,
    31,
    30,
    31,
    30,
    31,
)  # 해를 모를 때 — 2월은 29 까지 허용
_COUNT_UNIT = re.compile(
    r"^\s?(?:만|억|천|원|명|건|개|%|퍼센트|시간|일|분|초|세|조|항|호|배|회|자|점|위|등|대|톤|kg|km|m)"
)
_MONTH_REST = re.compile(r"^\s?월(?!간)(?:\s*(\d{1,2})\s*일)?")
_DATE_REST = re.compile(r"^\s*(?:년)?\s*[.\-]?\s*(\d{1,2})\s*(?:월|[.\-])\s*(\d{1,2})")
_PERCENT_REST = re.compile(r"^\s?(?:%|퍼센트|프로)")
_HOUR_REST = re.compile(r"^\s?시(?:\s|에|부터|까지|경|\)|$|[.,])")
_AGE_REST = re.compile(r"^\s?세(?:\s|$|이상|이하|미만|에|를|부터|까지|[.,)])")
YEAR_NOW = 2026


def _is_leap(y: int) -> bool:
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)


def _is_year_value(num: str, n: int, rest: str) -> bool:
    """4자리 1900~2100 이고 세는 단위(만원·명…)가 안 붙으면 연도."""
    return len(num) == 4 and 1900 <= n <= 2100 and not _COUNT_UNIT.match(rest)


#: 알려진 사건·정부의 시작 연도(하한) — 문장에 이 낱말이 있으면 그보다 이른 연도로 바꾼 값은 한눈에 거짓(「코로나19 유행(2010년)」). 널리 알려진 사실만, 정확한 연도가 아니라 **더 이르면 불가능**한 하한
_EVENT_YEAR_FLOOR: tuple[tuple[re.Pattern[str], int], ...] = tuple(
    (re.compile(p), y)
    for p, y in (
        (r"코로나\s?19|COVID|사회적\s?거리\s?두기", 2019),
        (r"메르스|MERS", 2015),
        (r"세월호", 2014),
        (r"천안함|연평도\s?포격", 2010),
        (r"이태원\s?참사|챗\s?GPT|ChatGPT", 2022),
        (r"스마트폰", 2007),
        (r"4차\s?산업\s?혁명", 2016),
        (r"문재인\s?정부", 2017),
        (r"박근혜\s?정부", 2013),
        (r"이명박\s?정부", 2008),
        (r"노무현\s?정부", 2003),
        (r"김대중\s?정부", 1998),
        (r"윤석열\s?정부", 2022),
        (r"외환\s?위기|IMF", 1997),
        (r"삼풍\s?백화점", 1995),
        (r"대구\s?지하철", 2003),
    )
)
#: 개수를 나누어 말하는 표현(「그 중 하나는 …, 나머지 하나는 …」) — 개수를 바꾸면 같은 문장 안에서 어긋남
_PARTITION = re.compile(
    r"나머지\s?(?:하나|한|둘|두|\d)|(?:그\s?중|이\s?중|이중)\s?(?:하나|한|두|둘|일부)|각각\s?(?:하나|한|두|둘)|둘\s?중|하나는"
)
_COUNT_NOUN = re.compile(r"^\s?(?:개|명|건|부|매|장|통|회|종|가지|대|곳|쌍|채|벌|권)")
_RANGE_PRE = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*[가-힣%]{0,3}\s*(?:~|∼|-|–|—|에서|부터|내지)\s*$")
_RANGE_POST = re.compile(r"^\s*[가-힣%]{0,3}\s*(?:~|∼|-|–|—|에서|부터|내지)\s*(\d[\d,]*(?:\.\d+)?)")
_BOUND_TOKEN = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s?[가-힣%]{0,3}\s?(이상|초과|이하|미만|이내)")
_OUT_OF = re.compile(r"(\d[\d,]*)\s?[가-힣%]{0,3}\s?(?:중|가운데)\s?(?:[가-힣\s]{0,8})(\d[\d,]*)")


def _num(x: str) -> float:
    return float(x.replace(",", ""))


def slot_swap_blocked(span: str, sentence: str, at: int | None = None) -> str | None:
    """이 자리의 수는 어떤 값으로 바꿔도 같은 문장 안의 다른 서술과 어긋나므로 바꾸지 않는다 — 이유, 바꿀 수 있으면 None (판 2.8).
    ① 비율·혈압의 「A/B」(수축기 > 이완기 처럼 둘의 관계가 뜻) ② 개수를 나누어 말하는 문장(「그 중 하나는 …, 나머지 하나는 …」)."""
    m0 = _NUM_PARTS.match(span)
    if not m0:
        return None
    rest = m0.group("rest")
    pre = sentence[:at] if at is not None else ""
    post = sentence[at + len(span) :] if at is not None else ""
    if (
        re.match(r"\s?/\s?\d", rest)
        or re.match(r"\s?/\s?\d", post)
        or re.search(r"\d\s?/\s?$", pre)
    ):
        return "ratio_pair"
    if _COUNT_NOUN.match(rest) and _PARTITION.search(sentence):
        return "partition_count"
    return None


def alt_inconsistent(span: str, alt: str, sentence: str, at: int | None = None) -> str | None:
    """바꾼 값이 **같은 문장의 다른 수·낱말과 어긋나면** 이유, 아니면 None — 판 2.8.
    ① 범위가 뒤집힘(「60~70%」의 70 → 35 로 「60~35%」, 「N 이상 … M 미만」의 순서) ② 「A 중 B」 의 크기 순서 ③ 문장의 다른 수와 같아져 구분이 사라짐(「3명 중 2명」의 3 → 2)
    ④ 알려진 사건·정부의 시작보다 이른 연도(「코로나19 유행 시점(2010년)」). `at` = 구절의 문장 안 위치(모르면 앞뒤 문맥 검사는 구절 자신의 뒷부분만)."""
    m0, m1 = _NUM_PARTS.match(span), _NUM_PARTS.match(alt)
    if not m0 or not m1 or "." in m0.group("num") or "." in m1.group("num"):
        return None
    n1 = _num(m1.group("num"))
    rest = m0.group("rest")
    pre = sentence[:at] if at is not None else ""
    post = sentence[at + len(span) :] if at is not None else ""
    own = _RANGE_POST.match(rest)  # 구절 자신이 「60~70%」 꼴
    if own and not n1 < _num(own.group(1)):
        return f"range_reversed({alt})"
    if own is None:
        mp = _RANGE_PRE.search(pre)
        if mp and not n1 > _num(mp.group(1)):
            return f"range_reversed({alt})"
        mq = _RANGE_POST.match(post)
        if mq and not n1 < _num(mq.group(1)):
            return f"range_reversed({alt})"
    if at is not None:
        for tok in _BOUND_TOKEN.finditer(
            sentence
        ):  # 「N 이상 … M 미만」 두 경계가 가까이 있을 때 순서
            if tok.start(1) >= at + len(span) or tok.end() <= at:
                continue
            lo = tok.group(2) in ("이상", "초과")
            for other in _BOUND_TOKEN.finditer(sentence):
                if other.start() == tok.start() or abs(other.start() - tok.start()) > 30:
                    continue
                o_lo = other.group(2) in ("이상", "초과")
                if lo == o_lo:
                    continue
                ov = _num(other.group(1))
                if (lo and other.start() > tok.start() and not n1 <= ov) or (
                    not lo and other.start() < tok.start() and not n1 >= ov
                ):
                    return f"bounds_reversed({alt})"
        for om in _OUT_OF.finditer(sentence):  # 「A 중 B」 — 전체가 부분보다 작을 수 없음
            if om.start(1) <= at < om.end(1) and not n1 >= _num(om.group(2)):
                return f"whole_smaller_than_part({alt})"
            if om.start(2) <= at < om.end(2) and not n1 <= _num(om.group(1)):
                return f"part_larger_than_whole({alt})"
    unit = rest.strip()[:1]
    for tok in re.finditer(r"(\d[\d,]*)\s?([가-힣%]?)", sentence):
        if at is not None and tok.start() <= at < tok.end():
            continue
        if at is None and tok.group(0).strip() == span.strip():
            continue
        if _num(tok.group(1)) == n1 and tok.group(2) == unit:
            return f"equals_other_value({alt})"
    if _is_year_value(m1.group("num"), int(n1), m1.group("rest")):
        for rx, floor in _EVENT_YEAR_FLOOR:
            if rx.search(sentence) and n1 < floor:
                return f"year_before_event({alt})"
    return None


def alt_plausible(span: str, alt: str, sentence: str = "") -> str | None:
    """거짓 진술에 쓸 바꾼 값이 **그럴듯한가** — 아니면 이유, 맞으면 None(판 2.6). 「12월 → 36월」「11월 → 21월」「1년 → 11년」처럼 존재할 수 없거나 한눈에 거짓인 값은
    값을 외워 틀림을 찾는 것이 아니라 원문 없이도 거짓이 보이는 문항이라 배울 것이 없음(독립 감사 판 3 에서 열 건 안팎).
    ① 월 1~12, 달의 일수 범위(윤년 포함) ② 퍼센트 ≤ 100 ③ 시 ≤ 24 · 나이 ≤ 120 ④ 연도는 원래 값 ±10 안·1900 이상·원래 값이 과거면 올해 이하 ⑤ 그 밖의 수는 같은 자릿수 대(1 이상 max(3n, n+3) 이하).
    문장 안에 다른 연도나 「N년간」이 함께 있는 연도는 따로 `year_sentence_guard` 가 막음."""
    m0, m1 = _NUM_PARTS.match(span), _NUM_PARTS.match(alt)
    if not m0 or not m1 or "." in m0.group("num") or "." in m1.group("num"):
        return None  # 바꿀 수 없는 값(소수·숫자 없음)은 이 검사 밖 — alt_numbers 가 이미 거름
    n0, n1 = int(m0.group("num").replace(",", "")), int(m1.group("num").replace(",", ""))
    rest = m0.group("rest")
    mm = _MONTH_REST.match(rest)
    if mm:
        if not 1 <= n1 <= 12:
            return f"month_out_of_range({n1})"
        day = mm.group(1)
        if day and int(day) > _DIM_ANY_YEAR[n1 - 1]:
            return f"day_exceeds_month({n1}월 {day}일)"
        return None
    if _is_year_value(m0.group("num"), n0, rest):
        if not (abs(n1 - n0) <= 10 and n1 >= 1900 and (n0 > YEAR_NOW or n1 <= YEAR_NOW)):
            return f"year_far_or_future({n1})"
        dm = _DATE_REST.match(rest)
        if dm:
            mon, day = int(dm.group(1)), int(dm.group(2))
            if 1 <= mon <= 12 and day > (29 if mon == 2 and _is_leap(n1) else _DIM[mon - 1]):
                return f"day_exceeds_month({n1}년 {mon}월 {day}일)"
        return None
    if _PERCENT_REST.match(rest):
        return None if n1 <= (100 if n0 <= 100 else n0 * 3) else f"percent_over_100({n1})"
    if _HOUR_REST.match(rest):
        return None if 0 <= n1 <= 24 else f"hour_out_of_range({n1})"
    if _AGE_REST.match(rest):
        return None if 0 <= n1 <= 120 else f"age_out_of_range({n1})"
    dm2 = (
        re.search(rf"(\d{{1,2}})\s*월\s*{n0}\s*일", sentence)
        if re.match(r"^\s?일(?!간)", rest)
        else None
    )
    if dm2 and 1 <= int(dm2.group(1)) <= 12 and n1 > _DIM[int(dm2.group(1)) - 1]:
        return f"day_exceeds_month({dm2.group(1)}월 {n1}일)"
    hi = 3 if n0 == 0 else max(3 * n0, n0 + 3)
    if not 1 <= n1 <= hi:
        return f"count_out_of_order({n0}->{n1})"
    return None


def year_sentence_guard(span: str, sentence: str) -> str | None:
    """연도 값을 바꾸면 문장 안의 다른 연도·기간(「2000년부터 2004년까지 5년간」)과 어긋나 한눈에 거짓이 됨 — 그런 문장이면 이유, 아니면 None(판 2.6)."""
    m = _NUM_PARTS.match(span)
    if not m or not _is_year_value(
        m.group("num"), int(m.group("num").replace(",", "") or 0), m.group("rest")
    ):
        return None
    years = set(_YEAR_IN_TEXT.findall(sentence))
    if len(years - {m.group("num")}) >= 1:
        return "other_year_in_sentence"
    if re.search(r"[’'‘]\d{2}(?!\d)", sentence):
        return "short_year_in_sentence"  # 판 2.8 — 「’20.12월」 같은 줄임 연도도 다른 연도
    if _YEAR_DURATION.search(sentence) or _YEAR_RANGE.search(sentence):
        return "year_range_or_duration_in_sentence"
    return None


def alt_numbers(
    span: str, *, normalize: bool = True, sentence: str = "", at: int | None = None
) -> list[str]:
    """숫자 하나를 바꾼 대체 값(결정적 순서) — 바꿀 수 있는 정수가 없으면 빈 목록. 표기는 원문 표기(쉼표·단위·띄어쓰기)를 그대로.
    판 2.6: 그럴듯하지 않은 값(`alt_plausible`)은 만들지 않음 — 달 1~12·퍼센트 ≤ 100·연도 ±10·같은 자릿수 대."""
    m = _NUM_PARTS.match(span)
    if not m or "." in m.group("num"):
        return []
    if sentence and slot_swap_blocked(span, sentence, at):
        return []  # 판 2.8 — 비율·혈압 쌍·나눈 개수 문장은 바꿀 수 없음
    n = int(m.group("num").replace(",", ""))
    if _is_year_value(m.group("num"), n, m.group("rest")):  # 연도 — 배로 늘리지 않고 이웃 해로
        if year_sentence_guard(span, sentence):
            return []
        cands: list[int | None] = [
            n + 1,
            n - 1,
            n + 2,
            n - 2,
            n + 3,
            n - 3,
            n + 5,
            n - 5,
            n + 10,
            n - 10,
        ]
    else:
        cands = [n * 2, n + 1, n - 1, n + 10, n // 2 if n % 2 == 0 and n >= 2 else None, n * 3]
    out: list[str] = []
    for x in cands:
        if x is None or x < 0 or x == n:
            continue
        alt = f"{m.group('pre')}{x}{m.group('rest')}"
        if normalize:
            alt = normalize_number_format(span, alt)
        elif "," in m.group("num"):
            alt = f"{m.group('pre')}{x:,}{m.group('rest')}"
        if (
            alt != span
            and alt not in out
            and alt_plausible(span, alt, sentence) is None
            and not (sentence and alt_inconsistent(span, alt, sentence, at))
        ):
            out.append(alt)
    return out


def sibling_boundary(span: str, sentence: str, at: int | None) -> bool:
    """문장에 같은 수의 다른 경계 표현이 있거나(「19세 이상 … 19세 미만」) 가까이 다른 경계 표현이 있으면(「10일 이상 30일 미만」) 경계어를 바꾸면 범주가 겹치거나 비어 어긋남 — 판 2.8."""
    m = _BOUND_TOKEN.search(span)
    if not m:
        return False
    for tok in _BOUND_TOKEN.finditer(sentence):
        if at is not None and tok.start() <= at + len(span) and at < tok.end():
            continue
        if at is None and tok.group(0) == m.group(0):
            continue
        if tok.group(1) == m.group(1):
            return True
        if at is not None and abs(tok.start() - at) <= 30:
            return True
    return False


def alt_values(
    span: str,
    kind: str,
    *,
    normalize: bool = True,
    sentence: str = "",
    at: int | None = None,
    legal: bool = True,
) -> list[str]:
    """거짓 진술·오답에 쓸 대체 값 — 수치는 숫자 바꿈, 「수치 + 경계어」는 경계어 바꿈(뜻이 달라지는 짝)을 앞세움.
    판 2.8: 경계어 바꿈은 같은 문장에 다른 경계 표현이 가까이 있으면 안 하고, 법령 밖 갈래(`legal=False`)는 방향이 반대인 바꿈만(경계 한 점 차이는 뜻이 같게 읽힘)."""
    out: list[str] = []
    if kind == "boundary_pair":
        m = re.search(r"(이상|이하|초과|미만|이내)$", span)
        if m and not (sentence and sibling_boundary(span, sentence, at)):
            table = _BOUND_SWAP if legal else _BOUND_SWAP_OPPOSITE
            out += [span[: m.start()] + b for b in table[m.group(1)]]
    out += alt_numbers(span, normalize=normalize, sentence=sentence, at=at)
    return [a for i, a in enumerate(out) if a != span and a not in out[:i]]


def pick_alt(
    span: str,
    kind: str,
    key: str,
    *,
    chunk_text: str,
    reject_in_evidence: bool = True,
    normalize: bool = True,
    sentence: str = "",
    at: int | None = None,
    legal: bool = True,
) -> str | None:
    """대체 값 하나를 `sha256(key:값)` 순으로 고름 — 근거(조각 글)에 이미 있는 값은 버림(config qa_rules.reject_swap_value_in_evidence, v1 개정일 사고).
    `sentence`(정답 문장)를 주면 그 안의 다른 연도·기간·달 문맥으로 개연성도 봄(판 2.6)."""
    cands = alt_values(span, kind, normalize=normalize, sentence=sentence, at=at, legal=legal)
    cn = norm1(chunk_text)
    ok = [a for a in cands if not (reject_in_evidence and norm1(a) in cn)]
    if not ok:
        return None
    return sorted(ok, key=lambda a: (sha_hex(f"{key}:{a}"), a))[0]


#: 받침 유무로 갈리는 조사 짝 — (받침 뒤, 받침 없는 뒤). 긴 것부터(「으로서」 가 「으로」 보다 먼저)
_JOSA_PAIRS = (
    ("으로서", "로서"),
    ("으로써", "로써"),
    ("으로", "로"),
    ("은", "는"),
    ("이", "가"),
    ("을", "를"),
    ("과", "와"),
)
_JOSA_AFTER = re.compile(
    "^("
    + "|".join(sorted({j for pr in _JOSA_PAIRS for j in pr}, key=len, reverse=True))
    + ")(?![가-힣])"
)


def fix_josa_after(text: str, pos: int, word: str) -> str:
    """`text[pos:]` 가 조사(은/는·이/가·을/를·과/와·으로/로)로 시작하면 `word`(바로 앞에 놓인 한글 낱말)의 받침에 맞춤 — 주체·용어를 갈아 끼운 거짓 진술의 「방법론는」「위원회은」 같은
    비문을 막음(판 3.1). 조사 뒤에 한글이 바로 이어지면(「이내」「가능」) 조사가 아니라 낱말이라 그대로 둠. `word` 가 한글로 끝나지 않으면 읽는 법을 알 수 없어 그대로 둠."""
    if not word or not ("가" <= word[-1] <= "힣"):
        return text
    m = _JOSA_AFTER.match(text[pos:])
    if not m:
        return text
    code = (ord(word[-1]) - 0xAC00) % 28
    has, rieul = code != 0, code == 8
    for with_b, without_b in _JOSA_PAIRS:
        if m.group(1) in (with_b, without_b):
            if with_b.startswith(
                "으로"
            ):  # 「으로」 는 받침이 있되 ㄹ 이 아닐 때만(서울로·방법으로)
                use = with_b if has and not rieul else without_b
            else:
                use = with_b if has else without_b
            return text[:pos] + use + text[pos + len(m.group(1)) :]
    return text


def swap_in_statement(statement: str, span: str, alt: str, *, fix_josa: bool = False) -> str | None:
    """진술 안의 정답 구절을 대체 값으로 바꿈 — 진술에 구절이 정확히 한 번 있어야 함(두 번이면 한쪽만 바뀌어 모순). `fix_josa`(주체·용어 바꿈) 이면 뒤따르는 조사를 새 낱말 받침에 맞춤."""
    if statement.count(span) != 1:
        return None
    out = statement.replace(span, alt, 1)
    if fix_josa:
        out = fix_josa_after(out, statement.index(span) + len(alt), alt)
    return out


def unswap_candidates(final: str, span: str, alt: str, *, fix_josa: bool = False) -> list[str]:
    """`swap_in_statement` 의 역상(逆像) 전부 — 거짓 진술 `final` 에서 모델이 쓴 참 진술 후보를 다시 지음(사후 재검사 `qg.recheck`).

    대체 값이 진술에 두 번 이상 있으면(「지구대장 등 직인 관리규칙 … 지구대장 등은」 처럼 법령 이름에도 들어 있으면) 단순 역치환은 어느 쪽을
    되돌릴지 몰라 실패하므로, 대체 값의 **각 자리**를 정답 구절로 되돌리고(조사는 그대로·정답 구절 받침에 맞춤·짝의 다른 쪽 셋 다) 정방향
    `swap_in_statement` 가 `final` 을 그대로 다시 내는 것만 남긴다. 어느 후보가 실제 생성 글인지는 호출자가 단위 장부의 글 sha 로 고른다."""
    if not alt:
        return []
    found: set[str] = set()
    i = final.find(alt)
    while i >= 0:
        base = final[:i] + span + final[i + len(alt) :]
        pos = i + len(span)
        variants = {base}
        if fix_josa:
            variants.add(fix_josa_after(base, pos, span))
            m = _JOSA_AFTER.match(base[pos:])
            if m:
                for pr in _JOSA_PAIRS:
                    if m.group(1) in pr:
                        for j in pr:
                            variants.add(base[:pos] + j + base[pos + len(m.group(1)) :])
        for v in variants:
            if swap_in_statement(v, span, alt, fix_josa=fix_josa) == final:
                found.add(v)
        i = final.find(alt, i + 1)
    return sorted(found)


# ───────────────────────────── 슬롯(문항 자리) ─────────────────────────────


@dataclass
class Slot:
    chunk_id: str
    doc_id: str
    form: str
    kind: str
    start: int
    end: int
    sent_start: int
    sent_end: int
    template: int
    covered_overlap: bool = False
    truth: bool | None = None  # truefalse
    swap_to: str | None = None  # truefalse 거짓
    options: list[dict[str, str]] = field(
        default_factory=list
    )  # mcq4: [{text, key}] — 보기 순서대로
    extra: dict[str, Any] = field(default_factory=dict)
    #: 사실 id(D2-0464) — 같은 사실(정방향 정답 구간)의 문항 묶음이 공유하는 `<조각 id>@<시작>-<끝>`. 빈 글이면 slot id 와 같음(옛 한 문항 한 사실)
    fact: str = ""
    bundle: int = 0  # 묶음 안 순번(0 = 사실을 고른 첫 문항, 1~ = 같은 사실의 동반 꼴)
    bundle_size: int = 1

    @property
    def id(self) -> str:
        base = f"{self.chunk_id}@{self.start}-{self.end}"
        # 첫 문항의 id 는 옛 규칙 그대로. 동반 문항은 같은 구간을 다른 꼴로 또 묻기도 하므로 꼴 이름을 붙여 서로 구별
        return base if self.bundle == 0 else f"{base}~{self.form}"

    @property
    def fact_id(self) -> str:
        return self.fact or f"{self.chunk_id}@{self.start}-{self.end}"


@dataclass
class DocPool:
    """같은 문서 안 같은 꼴 값(객관식 보기 풀) — 문서 id → 종류 → 모양 → {값: 등장 조각들}."""

    by_doc: dict[str, dict[str, dict[str, set[str]]]] = field(default_factory=dict)

    def add(self, doc_id: str, kind: str, shape: str, value: str) -> None:
        self.by_doc.setdefault(doc_id, {}).setdefault(kind, {}).setdefault(shape, set()).add(value)

    def values(self, doc_id: str, kind: str, shape: str) -> list[str]:
        return sorted(self.by_doc.get(doc_id, {}).get(kind, {}).get(shape, set()))


def pool_shape(kind: str, span: str) -> str:
    return _unit_shape(span) if kind in ("number", "boundary_pair") else kind


def build_doc_pool(
    rows: Iterable[tuple[str, str, str, str]],
    *,
    boundary_terms: Iterable[str] = FC.DEFAULT_BOUNDARY_TERMS,
) -> DocPool:
    """rows = (doc_id, text, stratum, ...) — 문서마다 후보를 뽑아 풀에 모음."""
    pool = DocPool()
    for r in rows:
        doc_id, text, stratum = r[0], r[1], r[2]
        for c in extract_candidates(text, boundary_terms=boundary_terms, stratum=stratum):
            if c.kind == "list":
                continue
            v = c.span(text)
            kind = "number" if c.kind in ("number", "boundary_pair") else c.kind
            pool.add(doc_id, kind, pool_shape(c.kind, v), v)
    return pool


def _digits_len(v: str) -> int | None:
    m = _NUM_PARTS.match(v)
    return len(m.group("num").replace(",", "")) if m else None


def distractors(
    cand: Cand,
    text: str,
    doc_id: str,
    pool: DocPool,
    *,
    key: str,
    n: int = 3,
    within: str | None = None,
) -> list[str] | None:
    """객관식 오답 n 개 — 같은 문서·같은 꼴 값에서 `sha256` 순(코드). 풀이 모자라거나, 값이 정답 문장에 이미 있으면 그 값은 빼고, n 개를 못 채우면 None.
    `within` 을 주면(판 3.2 — 거짓 진술의 바꾼 이름) 그 글(이 조각)에 낱말로 있는 값만 씀: 이웃 조각의 이름을 끌어오면 이 조각 맥락에서 성립 불가인 진술이 된다(감사 판 9 Q024)."""
    kind = "number" if cand.kind in ("number", "boundary_pair") else cand.kind
    ans = cand.span(text)
    sent_n = norm1(cand.sentence(text))
    ans_n = norm1(ans)
    ndig = (
        _digits_len(ans) if kind == "number" else None
    )  # 판 2.8 — 「2030년·2019년·21년·23년」 처럼 자릿수 다른 보기를 섞지 않음
    ok = [
        v
        for v in pool.values(doc_id, kind, pool_shape(cand.kind, ans))
        if norm1(v) != ans_n
        and norm1(v) not in sent_n
        and ans_n not in norm1(v)
        and (ndig is None or _digits_len(v) == ndig)
    ]
    if within is not None:
        ok = [v for v in ok if answer_in_question(v, within)]
    ok = sorted(ok, key=lambda v: (sha_hex(f"{key}:{v}"), v))
    if n <= 0:  # 0 = 해시 순으로 전부(없으면 None)
        return ok or None
    return ok[:n] if len(ok) >= n else None


def name_swap_supported(text: str, cand: Cand, alt: str) -> bool:
    """같은 조각의 다른 문장이 바꿔 넣을 이름 `alt` 에 **같은 내용**을 말하면 True(그러면 바꾼 진술이 거짓이 아님). 정답 문장에서 정답 구절을 뺀 나머지와 글자 2-그램이 절반 이상
    겹치는 다른 문장에 `alt` 가 낱말로 있으면 지지되는 것으로 봄."""
    sent = cand.sentence(text)
    rest = _bigrams(sent.replace(cand.span(text), " "))
    if not rest:
        return False
    for s, e in sentence_spans(text):
        if (s, e) == (cand.sent_start, cand.sent_end) or not answer_in_question(alt, text[s:e]):
            continue
        ob = _bigrams(text[s:e])
        if len(rest & ob) / len(rest) >= 0.5:
            return True
    return False


def cand_penalty(text: str, c: Cand, stratum: str = "") -> int:
    """후보의 순위 벌점(판 2.6 — 거르지는 않고 뒤로 미룸, 0 이 보통): 정답 문장에 풀리지 않은 지시어(「동법」「이로부터」「본건」…)가 있거나, 법령 밖 갈래에서
    법령 이름 없는 조항 번호(「제8조의2 제1항」)가 있거나, 법령 갈래에서 정답이 일반 역할어(「경찰관」)이면 1. 모델이 이 문장을 질문으로 옮길 때 혼자 서기 어려운 자리."""
    sent = c.sentence(text)
    if unresolved_deixis(sent) or _LIST_REF.search(sent):
        return 1
    legal = stratum in ("law", "admrule")
    if not legal and article_without_law(sent):
        return 1
    if c.kind == "subject":
        core = re.sub(r"\s+", "", c.span(text))
        if core in DEMOTED_ROLES or (legal and core in GENERIC_ROLES):
            return 1
    return 0


def reverse_target(text: str, c: Cand) -> tuple[int, int, str] | None:
    """역방향 문항의 답 구간 (시작, 끝, 종류) — 정방향 후보의 반대편을 코드가 원문에서 자름(D2-0464 ②).
    정의 용어(`definition`)면 **정의 본문**(「…이란 [본문] 말한다」의 본문 — 「…을 무엇이라 하는가」의 반대인 「…이란 무엇인가」), 주체(`subject`)면 **주체가 하는 일**
    (「…은/는 [할 일] 한다」의 뒷부분 — 「누가 …하는가」의 반대인 「…은 무엇을 하는가」). 길이는 `REVERSE_ANSWER_MIN/MAX_CHARS`, 줄바꿈·풀리지 않은 지시어·
    「다음 각 호」가 든 구간은 거절. 구간을 못 자르면 None."""
    sent = c.sentence(text)
    if c.kind == "definition":
        d = _DEFINITION.search(sent)
        if not d:
            return None
        body = d.group("d")
        s0 = d.start("d") + (len(body) - len(body.lstrip()))
        e0 = s0 + len(body.strip())
        if re.search(r"(?:것|바)[을를]$", sent[s0:e0]):
            e0 -= 1  # 「…질문하는 것을 말한다」 → 「…질문하는 것」
        kind = "definition_body"
    elif c.kind == "subject":
        m = _SUBJECT.match(sent)
        if not m:
            return None
        s0 = m.end()
        tail = re.search(r"\.?\s*(?:\d{1,3}\))?[\"”’')\]]*\s*$", sent)
        e0 = tail.start() if tail else len(sent.rstrip())
        kind = "duty"
    else:
        return None
    span = sent[s0:e0]
    if (
        "\n" in span
        or not REVERSE_ANSWER_MIN_CHARS <= len(span) <= REVERSE_ANSWER_MAX_CHARS
        or unresolved_deixis(span)
        or _LIST_REF.search(span)
    ):
        return None
    return c.sent_start + s0, c.sent_start + e0, kind


def rule_sentence_ok(sentence: str) -> bool:
    """응용 문항의 근거가 되는 **규칙·정의·요건 문장**인가 — 서술문으로 끝나고(`~다.`) 질문·목록 참조가 아니며 길이가 있음. 풀리지 않은 지시어·「다음 각 호」 문장은 응용의 근거가 못 됨."""
    t = sentence.strip()
    return (
        len(t) >= 20
        and bool(_STATEMENT_END.search(t))
        and not re.search(r"[?？]", t)
        and not _LIST_REF.search(t)
        and unresolved_deixis(t) is None
    )


def assign_slots(
    chunk_id: str,
    doc_id: str,
    text: str,
    *,
    stratum: str,
    forms: Sequence[str],
    seed: int,
    max_items: int,
    pool: DocPool,
    covered: Sequence[tuple[int, int]] = (),
    boundary_terms: Iterable[str] = FC.DEFAULT_BOUNDARY_TERMS,
    reject_in_evidence: bool = True,
    normalize: bool = True,
    forms_per_span: int = 1,
) -> tuple[list[Slot], dict[str, Any]]:
    """조각 하나의 문항 자리(qagen.md §4.1 ②③) — 모델과 무관한 결정적 배정.

    덮음 빼기: `covered`(derive 가 이미 낸 답이 이 글에서 나오는 구간)와 **같은 구간**인 후보는 내지 않고(교차 중복), **겹치는** 후보는 뒤로 미룸(자리가 남을 때만).
    꼴 순환: 꼴을 sha256("slot:<seed>:<chunk id>:<꼴>") 순으로 늘어놓고 한 바퀴씩 돌며 후보를 하나씩 채움(서로 다른 문장에서). 이렇게 고른 것이 **사실**(정답 구간)이고
    `max_items` 는 한 조각의 사실 수 상한이다.
    사실마다 묶음(D2-0464 ②): `forms_per_span`(1 이면 옛 동작 — 묶음 없음)만큼 문항을 낸다. 첫 문항 = 고른 꼴, 나머지 = 같은 사실의 동반 꼴(역방향 · 참거짓 · 응용 ·
    참거짓이 첫 문항이면 정방향 질문) 가운데 그 사실에 맞는 것을 `sha256("comp:<seed>:<사실 id>:<꼴>")` 순으로. 모든 문항이 사실 id(`Slot.fact_id`)를 공유.
    반환 (자리 목록, 센 것{candidates, identical_covered, overlap_covered, eligible, ambiguous, facts, items})."""
    drops: dict[str, int] = {}
    recorded: dict[str, int] = {}
    cands = extract_candidates(
        text, boundary_terms=boundary_terms, stratum=stratum, drops=drops, recorded=recorded
    )
    stats: dict[str, Any] = {
        "drops": drops,
        "recorded": recorded,  # 판 3.4 — 거르지 않고 기록만 하는 규칙의 발동 수(후보 단계 `generic_role_answer`, 자리 단계 `case_value_swap`)
        "candidates": len(cands),
        "identical_covered": 0,
        "overlap_covered": 0,
        "eligible": 0,
        "ambiguous": 0,
        "facts": 0,
        "items": 0,
    }
    live: list[tuple[Cand, bool]] = []
    for c in cands:
        iv = (c.start, c.end)
        if any(iv == cv for cv in covered):
            stats["identical_covered"] += 1
            continue
        ov = any(overlaps(iv, cv) for cv in covered)
        stats["overlap_covered"] += ov
        live.append((c, ov))
    primary_forms = [f for f in forms if f in PRIMARY_FORMS] or [
        f for f in forms if f == "application"
    ]
    order = sorted(
        primary_forms, key=lambda f: (sha_hex(f"slot:{seed}:{chunk_id}:{f}"), f)
    )  # 꼴 순환 순서
    chosen: list[Slot] = []
    used_sent: set[tuple[int, int]] = set()
    elig_total: set[tuple[int, int, str]] = set()

    # qk-6 — 답이 둘로 갈리는 값은 더 이상 거르지 않고 기록만(D2-0464: 모호함은 정답이 맞고 근거가 있으면 결함이 아님). 왕복 답·판정이 정답 정확성을 지킴
    amb = ambiguous_values(text, cands)
    stats["ambiguous"] = len(amb)

    def eligible(c: Cand, form: str, sid: str, *, companion: bool = False) -> dict[str, Any] | None:
        if c.kind not in FORM_KINDS[form] and not (
            companion and form == "truefalse" and c.kind in TRUEFALSE_POOL_KINDS
        ):
            return None
        span = c.span(text)
        sent = text[c.sent_start : c.sent_end]
        if form == "truefalse":
            if not statement_source_ok(
                sent
            ):  # 개조식 조각·잘린 문장은 진술의 근거가 못 됨(D2-0464 추가)
                return None
            if c.kind in TRUEFALSE_POOL_KINDS:
                # 주체·정의 용어 — 판 3.2: 바꿔 넣는 이름은 **이 조각 안**의 같은 종류 낱말만(이웃 조각의 이름은 이 맥락에서 성립 불가 — 감사 판 9 Q024).
                # 다른 문장이 같은 내용을 그 이름에 대해 말하면(지지되면) 거짓이 아니므로 다음 후보로
                ds = distractors(c, text, doc_id, pool, key=f"alt:{seed}:{sid}", n=0, within=text)
                for v in ds or ():
                    # 판 3.3 — 바꿔 넣는 이름은 온전한 명사구만(문장 머리 조각 「우선 헌법상의 한계」 금지 — 감사 판 11 Q021)
                    if name_phrase_problem(v) is None and not name_swap_supported(text, c, v):
                        return {"alt": v}
                return None
            alt = pick_alt(
                span,
                c.kind,
                f"alt:{seed}:{sid}",
                chunk_text=text,
                reject_in_evidence=reject_in_evidence,
                normalize=normalize,
                sentence=sent,
                at=c.start - c.sent_start,
                legal=stratum in _LEGAL_STRATA,
            )
            if alt is None:
                return None
            # 판 3.4 — 판례 사건 문장의 경계어 없는 수치를 바꾼 거짓은 막지 않고 기록만(판 3.3 의 `case_value_swap_blocked` 는 감사 표본 하나·일치 적중 0 — D2-0469)
            if case_value_swap_blocked(c.kind, text, c.sent_start, c.sent_end, stratum):
                return {"alt": alt, "recorded": "case_value_swap"}
            return {"alt": alt}
        if form == "mcq4":
            d = distractors(c, text, doc_id, pool, key=f"opt:{seed}:{sid}")
            return None if d is None else {"distractors": d}
        if form == "reverse_question":
            r = reverse_target(text, c)
            return None if r is None else {"reverse": r}
        if form == "application":
            if not rule_sentence_ok(sent):
                return None
            # 판 3.2 — 응용은 상황 값과 규칙 값의 비교 판단뿐(주체의 할 일·정의 용어 응용은 규칙 회상이라 폐지). 상황 값·예/아니오 정답은 코드가 정함
            spec = compare_spec(
                sent, c.start - c.sent_start, c.end - c.sent_start, legal=stratum in _LEGAL_STRATA
            )
            app = pick_situation(spec, sent, f"app:{seed}:{sid}") if spec else None
            return None if app is None else {"app": app}
        return {}

    ranked = sorted(
        live,
        key=lambda x: (
            x[1],
            cand_penalty(text, x[0], stratum),
            sha_hex(f"cand:{seed}:{chunk_id}:{x[0].start}-{x[0].end}"),
            x[0].start,
        ),
    )
    picked: dict[str, tuple[Cand, bool]] = {}
    for _round in range(max_items):
        progressed = False
        for form in order:
            if len(chosen) >= max_items:
                break
            for c, ov in ranked:
                sid = f"{chunk_id}@{c.start}-{c.end}"
                if (c.sent_start, c.sent_end) in used_sent or any(
                    overlaps((c.start, c.end), (s.start, s.end)) for s in chosen
                ):
                    continue
                info = eligible(c, form, sid)
                if info is None:
                    continue
                tpl = int(sha_hex(f"tmpl:{seed}:{sid}")[:8], 16) % len(TEMPLATES_V1[form])
                slot = Slot(
                    chunk_id,
                    doc_id,
                    form,
                    c.kind,
                    c.start,
                    c.end,
                    c.sent_start,
                    c.sent_end,
                    tpl,
                    covered_overlap=ov,
                )
                if form == "truefalse":
                    slot.swap_to = info["alt"]
                if info.get("recorded"):
                    slot.extra["recorded"] = [info["recorded"]]
                if "app" in info:
                    slot.extra["app"] = info["app"]
                if form == "mcq4":
                    opts = [c.span(text), *info["distractors"]]
                    opts.sort(key=lambda v: (sha_hex(f"ord:{seed}:{sid}:{v}"), v))
                    slot.options = [{"text": v, "key": CIRCLED[i]} for i, v in enumerate(opts)]
                if (c.start, c.end) in amb and form != "truefalse":
                    slot.extra["ambiguous_value"] = (
                        True  # 기록만(거르지 않음) — measure qagen.ambiguous_recorded
                    )
                slot.fact = slot.id
                chosen.append(slot)
                picked[slot.id] = (c, ov)
                used_sent.add((c.sent_start, c.sent_end))
                progressed = True
                break
        if not progressed or len(chosen) >= max_items:
            break
    stats["facts"] = len(chosen)

    # 같은 사실의 묶음 — 동반 꼴(D2-0464 ②)
    companions: list[Slot] = []
    if forms_per_span > 1:
        for p in list(chosen):
            c, ov = picked[p.id]
            pool_forms = [
                f
                for f in forms
                if f != p.form
                and (
                    f in ("reverse_question", "application")
                    or (f == "truefalse" and p.form != "truefalse")
                    or (f in ("span_question", "value_question") and p.form == "truefalse")
                )
            ]
            # 판 3.2 — 적용 판단 응용은 값 규칙 문장에서만 서는 드문 꼴이라, 설 수 있으면 동반 꼴 가운데 먼저 고름(나머지는 해시 순 그대로)
            pool_forms.sort(
                key=lambda f: (f != "application", sha_hex(f"comp:{seed}:{p.fact}:{f}"), f)
            )
            made: list[Slot] = []
            for f in pool_forms:
                if len(made) >= forms_per_span - 1:
                    break
                sid = f"{chunk_id}@{c.start}-{c.end}~{f}"
                info = eligible(c, f, sid, companion=True)
                if info is None:
                    continue
                start, end, kind = c.start, c.end, c.kind
                extra: dict[str, Any] = {}
                if "reverse" in info:
                    start, end, kind = info["reverse"]
                    if any((start, end) == cv for cv in covered):
                        continue
                    extra["anchor"] = {"start": c.start, "end": c.end, "kind": c.kind}
                if "app" in info:
                    extra["app"] = info["app"]
                tpl = int(sha_hex(f"tmpl:{seed}:{sid}")[:8], 16) % len(TEMPLATES_V1[f])
                slot = Slot(
                    chunk_id,
                    doc_id,
                    f,
                    kind,
                    start,
                    end,
                    c.sent_start,
                    c.sent_end,
                    tpl,
                    covered_overlap=ov,
                    extra=extra,
                    fact=p.fact,
                    bundle=len(made) + 1,
                )
                if f == "truefalse":
                    slot.swap_to = info["alt"]
                    if info.get("recorded"):
                        slot.extra["recorded"] = [info["recorded"]]
                if (c.start, c.end) in amb and f in ("span_question", "value_question"):
                    slot.extra["ambiguous_value"] = True
                made.append(slot)
            size = 1 + len(made)
            p.bundle_size = size
            for m in made:
                m.bundle_size = size
            companions += made
    chosen += companions
    stats["items"] = len(chosen)
    for sl in chosen:
        for tag in sl.extra.get("recorded") or ():
            recorded[tag] = recorded.get(tag, 0) + 1
    for c, _ov in live:
        for form in forms:
            info = eligible(
                c, form, f"{chunk_id}@{c.start}-{c.end}", companion=form not in PRIMARY_FORMS
            )
            if info is not None:
                elig_total.add((c.start, c.end, form))
    stats["eligible"] = len(elig_total)
    chosen.sort(key=lambda s: (s.start, s.end, s.bundle, s.form))
    return chosen, stats


def balance_truth(slots: list[Slot], seed: int) -> None:
    """참거짓 균형(QG-04): 한 실행의 참거짓 자리를 sha256("truth:<seed>:<id>") 순으로 늘어놓고 참·거짓을 번갈아 정함(차이 ≤ 1). 거짓의 대체 값이 없으면 참으로."""
    tf = sorted(
        [s for s in slots if s.form == "truefalse"],
        key=lambda s: (sha_hex(f"truth:{seed}:{s.id}"), s.id),
    )
    for i, s in enumerate(tf):
        s.truth = i % 2 == 0
        if s.truth:
            s.swap_to = None


# ───────────────────────────── 질문·정답 검사(순수) ─────────────────────────────


def has_context_phrase(q: str, phrases: Iterable[str] = CONTEXT_PHRASES_V1) -> str | None:
    qn = unicodedata.normalize("NFC", q)
    return next((p for p in phrases if p in qn), None)


#: 풀리지 않은 지시어(판 2.5) — 질문·진술 안에 가리키는 대상이 적혀 있지 않으면 원문 없이 뜻이 서지 않음. (이름, 패턴)
_DEIXIS_HEAD = 20  # 「이러한 …」「이와 같은 …」「이와 관련하여」 는 글머리(앞 20자)에 있을 때만 — 글 안에 대상이 적힌 뒤의 되풀이(「누드사진…이러한 사진」)는 풀린 것
_DEIXIS_V2 = (
    ("동법", re.compile(r"(?<![가-힣])동\s?(?:법|령|규칙|조례|시행령|시행규칙)(?![가-힣]{2})")),
    ("이러한", re.compile(r"(?<![가-힣])이러한\s")),
    ("이와 같은", re.compile(r"(?<![가-힣])이와\s?같은")),
    ("이와 관련하여", re.compile(r"(?<![가-힣])이와\s?관련")),
    ("다음과 같은", re.compile(r"다음과\s?같은")),
    ("위 ~", re.compile(r"(?<![가-힣\d])위\s+(?:[①-⑳]|[가-힣]+)")),
    (
        "해당 사건·판결·논문",
        re.compile(r"(?<![가-힣])해당\s?(?:사건|판결|논문|조항|법령|규칙|문서)"),
    ),
    ("이 사건", re.compile(r"(?<![가-힣])(?:이|본|당해)\s?사건")),
    ("본 발명·논문·연구", re.compile(r"(?<![가-힣])본\s?(?:발명|논문|연구|판결|조항)")),
    ("이 논문·연구·판결", re.compile(r"(?<![가-힣])이\s(?:논문|연구|판결|조항)")),
    ("본법", re.compile(r"(?<![가-힣])본\s?(?:법|규칙|령)(?![가-힣])")),
    ("이점을 이용", re.compile(r"이점을\s?이용")),
    # 판 2.8 — 감사 판 5: 「다음 각 목의 법률」「이 중에서」 — 가리키는 목록·앞 문맥이 글에 없음
    ("이 중에서·이 가운데", re.compile(r"(?<![가-힣])이\s?(?:중에서|중에|가운데)(?![가-힣]{3})")),
    ("문두 해당", re.compile(r"^\s*해당\s")),
    # 판 2.6 — 독립 감사 판 3: 「이로부터 4년 후」「본건」「동인」「본 계획」「이를」 — 글 안에 대상이 없는 지시어·약어
    ("이로부터", re.compile(r"이로(?:부터|써|\s?인(?:하|해))")),
    ("본건", re.compile(r"(?<![가-힣])본건(?![가-힣]{3})")),
    ("동인", re.compile(r"(?<![가-힣])동인(?![가-힣]{3})")),
    (
        "본 계획·보고서·지침",
        re.compile(
            r"(?<![가-힣])본\s?(?:계획|보고서|지침|매뉴얼|방안|훈령|예규|고시|제도|과제|조사|논의|절|장|표|그림)(?![가-힣]{3})"
        ),
    ),
    (
        "동 계획·조항·판결",
        re.compile(
            r"(?<![가-힣])동\s(?:조항|조|항|호|계획|지침|사건|판결|연구|논문|자료|문서|규정)(?![가-힣]{3})"
        ),
    ),
    (
        "위·아래·다음 표·그림",
        re.compile(
            r"(?:위|아래|다음|상기|하기)\s?(?:표|그림|도표|사진|그래프)(?=[와과의에을를은는이가도,.\s]|$)"
        ),
    ),
    (
        "상기·전술",
        re.compile(
            r"(?<![가-힣])(?:상기|전술한|상술한|후술하는|전항|위와\s?같이|위에서\s?(?:본|말한|언급))"
        ),
    ),
)
#: 법령 이름 꼴 낱말 — 조항으로 시작하는 질문에 이것이 하나도 없으면 어느 법령의 조항인지 알 수 없음
_LAW_WORD = re.compile(
    r"[가-힣]{2,}(?:법|령|규칙|규정|훈령|예규|고시|지침|조례)(?![가-힣]{3})"
)  # 뒤에 조사(1~2자)는 허용 — 「국가보안법은」「직무집행법에서」
_ARTICLE_HEAD = re.compile(r"^\s*제\s?\d+\s?(?:조|항|호)")


def unresolved_deixis(text: str) -> str | None:
    """질문·진술에 가리키는 대상이 풀리지 않은 지시어(동법·이러한·위 ~·이 사건·본 발명·다음과 같은 …)가 있으면 그 표현, 아니면 None. 법령 이름 없이 조항(제3항에 따라…)으로
    시작하는 글도 같음. 판 2.5 — 독립 감사에서 문답 결함의 가장 큰 갈래(「동법」「이러한 의무」「위 페이스북 계정」「제3항에 따라」)."""
    t = unicodedata.normalize("NFC", text)
    for name, rx in _DEIXIS_V2:
        for m in rx.finditer(t):
            if name in ("이러한", "이와 같은", "이와 관련하여") and m.start() > _DEIXIS_HEAD:
                continue
            before = t[: m.start()]
            if name == "동법" and _LAW_WORD.search(before):
                continue  # 글 안에 법령 이름이 앞서 적힘 — 풀린 지시어
            if name == "위 ~":
                noun = m.group(0).split()[-1]
                if noun[:1] not in "①②③④⑤⑥⑦⑧⑨⑩" and noun[:2] in before:
                    continue  # 「주 사법대학 … 위 대학」 처럼 가리키는 말이 글 안에 앞서 있음
            return f"{name}({m.group(0).strip()!r})"
    m = re.search(r"(?<![가-힣])이를\s", t)
    if (
        m
        and m.start() <= _DEIXIS_HEAD + 4
        and not re.search(r"[가-힣][은는이가을를]\s", t[: m.start()])
    ):
        return "이를('이를')"  # 글머리의 「이를」 — 앞에 가리킬 주어·목적어(…은/는/이/가/을/를)가 없음(판 2.6: 「부칙에서 이를 폐지하는 법」)
    if _ARTICLE_HEAD.match(t) and not _LAW_WORD.search(t):
        return "법령 이름 없이 조항으로 시작(" + _ARTICLE_HEAD.match(t).group(0).strip() + ")"  # type: ignore[union-attr]
    return None


def unresolved_references(
    text: str, phrases: Iterable[str] = CONTEXT_PHRASES_V1
) -> list[tuple[str, str]]:
    """질문·진술이 **글 밖을 가리키는 표현**을 쓰는지 한 번에 — 판 3.4 에서 두 호출(문맥 귀속 `has_context_phrase` + 풀리지 않은 지시어 `unresolved_deixis`)을 한 규칙으로 통합.
    반환 = [("context", 「이 글에 따르면」류 표현), ("deixis", 「동법」·「이러한」류 표현)] 가운데 걸린 것(둘 다 걸리면 둘, 없으면 빈 목록). 걸린 검사 id 는 부르는 쪽이 정함(선언된 `qg.no_context_attribution`·
    `qg.self_contained` 는 그대로 — 선언을 줄이는 것은 계약 몫)."""
    out: list[tuple[str, str]] = []
    cp = has_context_phrase(text, phrases)
    if cp:
        out.append(("context", cp))
    dx = unresolved_deixis(text)
    if dx:
        out.append(("deixis", dx))
    return out


# ───────────────────────────── 법령 이름 없는 조항 번호(판 2.6) ─────────────────────────────

#: 조·항·호·목 번호 한 토큰(「제8조의2」「제1항」「제3호」). 「제2호증」(증거 번호)은 아님
_ART_TOKEN = re.compile(r"제\s?\d+\s?(?:조(?:의\s?\d+)?|항|호(?!증)|목)")
#: 이어진 조항 번호 사이의 연결(「제8조의2 제1항」「제1호ㆍ제3호」「제1호 내지 제11호」)
_ART_GAP = re.compile(r"^[\s,，ㆍ·]*(?:및|또는|내지|과|와|의)?\s*$")
#: 법령 이름 꼴 낱말 끝 — 「…법」「…령」「…규칙」「…규정」「…조례」「…훈령」「…예규」「…고시」「…지침」
_NAME_END = re.compile(r"(?:법|법률|령|규칙|규정|조례|훈령|예규|고시|지침|준칙|협약|조약)$")
#: 이 낱말 하나만으로는 법령 이름이 못 됨(앞 낱말이 이름이어야 함) — 「이 법」「같은 법」「동 조례」「해당 규칙」
_GENERIC_NAME = frozenset(
    {
        "법",
        "령",
        "규칙",
        "규정",
        "조례",
        "훈령",
        "예규",
        "고시",
        "지침",
        "시행령",
        "시행규칙",
        "법령",
    }
)
_SHORT_LAWS = frozenset(
    {"형법", "민법", "상법", "헌법"}
)  # 두 글자 법령 이름(그 밖의 두 글자 「…법」은 「방법」「위법」처럼 낱말)
_DEICTIC_WORDS = frozenset(
    {
        "이",
        "그",
        "동",
        "본",
        "해당",
        "위",
        "같은",
        "당해",
        "관련",
        "상기",
        "다른",
        "각",
        "전",
        "구",
        "현행",
        "관계",
        "관련된",
        "해당하는",
        "위의",
        "이러한",
        "그러한",
    }
)
#: 법률 번호(「법률 제6565호」「대통령령 제1234호」)는 조항 번호가 아님
_STATUTE_ID_BEFORE = re.compile(
    r"(?:법률|대통령령|총리령|부령|국회규칙|대법원규칙|훈령|예규|고시|조례|지침)\s?$"
)


def _law_name_before(prefix: str) -> bool:
    """조항 번호 바로 앞(prefix)이 법령 이름으로 끝나나."""
    p = prefix.rstrip()
    p = re.sub(r"\s*\([^()]{0,24}\)\s*$", "", p).rstrip()  # 「(경찰청 훈령)」 같은 꼬리 괄호
    p = p.rstrip("」』”’\"')]〕〉》 ")
    p = re.sub(
        r"\s?(?:부칙|별표\s?\d*|별지(?:\s?제\s?\d+호)?(?:서식)?)$", "", p
    ).rstrip()  # 「도로교통법 부칙 제6조」
    p = re.sub(r"\s?(?:시행령|시행규칙|시행세칙)$", "", p).rstrip("」』”’\"')] ")
    m = re.search(r"([가-힣A-Za-z0-9·ㆍ]+)$", p)
    if not m:
        return False
    w = m.group(1)
    if not _NAME_END.search(w) or w in ("방법",):
        return False
    if w in _GENERIC_NAME:  # 「조례」「규칙」 하나뿐 — 바로 앞 낱말이 이름이어야
        pm = re.search(r"([가-힣A-Za-z0-9·ㆍ]+)\s+$", p[: m.start()])
        prev = pm.group(1) if pm else ""
        return bool(prev) and prev not in _DEICTIC_WORDS and prev not in _GENERIC_NAME and w != "법"
    if len(w) == 2 and w.endswith("법"):
        return w in _SHORT_LAWS
    return not (w.startswith(("동", "본")) and len(w) <= 4)  # 「동규칙」「본시행령」 은 지시어


def article_without_law(text: str, titles: Iterable[str] = ()) -> str | None:
    """글(질문·진술) 안에 **법령 이름 없이** 쓰인 조·항·호 번호가 있으면 그 표기, 아니면 None — 판 2.6(독립 감사 판 3: 「조례 제29조 제2항」「제8조의2 제1항」「법 제78조」「제88조」).
    조항 번호 바로 앞이 법령 이름(「도로교통법 제78조」·「「범죄수사규칙」(경찰청 훈령) 제14조」)이면 풀린 것. 이 조각의 법령 이름(`titles`)이 글에 그대로 있으면 글 전체가 풀린 것.
    「법」·「조례」 하나뿐이거나 「이 법」·「같은 법」·「동법」이면 풀리지 않음. 「법률 제6565호」 같은 법률 번호는 조항이 아님."""
    t = unicodedata.normalize("NFC", text)
    tn = norm1(t)
    if any(norm1(n) and norm1(n) in tn for n in titles):
        return None
    last_end = -1
    for m in _ART_TOKEN.finditer(t):
        if last_end >= 0 and _ART_GAP.match(t[last_end : m.start()]):
            last_end = m.end()
            continue  # 앞 조항 번호와 이어진 묶음 — 맨 앞 것만 봄
        last_end = m.end()
        prefix = t[: m.start()]
        tok = m.group(0)
        if tok.endswith("호") and _STATUTE_ID_BEFORE.search(prefix):
            continue
        if re.fullmatch(r"제\s?(\d{3,})\s?호", tok):
            continue  # 세 자리 이상 호는 법률·공문 번호
        if _law_name_before(prefix):
            continue
        return re.sub(r"\s+", "", tok)
    return None


_LAW_NAME_IN_TEXT = re.compile(
    r"「([^」\n]{2,30}(?:법|령|규칙|규정|조례|훈령|예규|고시|지침))」"
    r"|(?<![가-힣])([가-힣]{1,20}(?:법|령|규칙|조례))(?=\s?(?:시행령|시행규칙)?\s?제\s?\d+\s?조)"
    r"|(?<![가-힣])([가-힣]{2,20}(?:법|조례|규칙))(?=에\s?(?:따라|따른|의하여|의한|의해|서))"
)
_NOT_LAW = frozenset(
    {"방법", "불법", "합법", "적법", "위법", "수법", "용법", "입법", "사법", "문법", "설법", "작법"}
)


def law_names_in(text: str, limit: int = 5) -> list[str]:
    """조각 글에 나온 법령 이름(「…법」 따옴표 이름, 「…법 제N조」 꼴) — 처음 나온 순서, 중복 없이 `limit` 개. 생성 안내용(판 2.6)."""
    out: list[str] = []
    for m in _LAW_NAME_IN_TEXT.finditer(unicodedata.normalize("NFC", text)):
        n = (m.group(1) or m.group(2) or m.group(3)).strip()
        if (
            n not in out
            and n not in _GENERIC_NAME
            and n not in _NOT_LAW
            and not n.startswith(("동", "본"))
            and (len(n) >= 3 or n in _SHORT_LAWS)
        ):
            out.append(n)
        if len(out) >= limit:
            break
    return out


_LAW_NAME_LOOSE = re.compile(
    r"(?<![가-힣])([가-힣]{2,14}(?:법|시행령|시행규칙|조례|규칙))"
    r"(?:상의|상|에서는|에서|으로|에|의|은|는|이|가|을|를|과|와|도)?(?![가-힣])"
)
_NOT_LAW_SUFFIX = (
    "방법",
    "수법",
    "불법",
    "합법",
    "적법",
    "위법",
    "용법",
    "입법",
    "사법",
    "문법",
    "기법",
    "화법",
    "논법",
    "주법",
)


#: 앞 글을 가리키는 법령 이름(「관련법」·「해당법」·「동법」·「본법」·「이 법」)은 이름을 부른 것이 아님
_DEICTIC_LAW_HEAD = ("관련", "해당", "동", "본", "이", "그", "같은", "위", "상기", "타")


def law_named(text: str) -> bool:
    """질문·진술이 법령·규칙 이름을 불렀나(판 3.3, `qg.key_named` 의 주제 이름 점검에서 이름을 부른 것으로 침) — `law_names_in` 의 인용·조문 꼴 외에 조사가 붙은
    「…특례법에」「…국가보안법상」 꼴도 받음. 「방법」·「불법」 같은 말은 법령 이름이 아님."""
    t = unicodedata.normalize("NFC", text)
    if law_names_in(t, limit=1):
        return True
    for m in _LAW_NAME_LOOSE.finditer(t):
        n = m.group(1)
        if (
            n in _GENERIC_NAME
            or n in _NOT_LAW
            or n.endswith(_NOT_LAW_SUFFIX)
            or n.startswith(_DEICTIC_LAW_HEAD)
            or len(n) < 3
        ):
            continue
        return True
    return False


#: 원문의 각주 번호가 글에 샌 꼴(「…다.17)」「피의자13)」) · 원문 동그라미 번호 · 빈칸 표시 「2016. ?」
_FOOTNOTE_LEAK = re.compile(r"(?:(?<=[가-힣」’”])|(?<=[가-힣」’”]\.))\d{1,3}\)(?=\s|$|[가-힣])")
_BLANK_LEAK = re.compile(r"\d\.\s?\?(?=\s*(?:까지|부터|에|경|[가-힣]))")
_DANGLING_END = re.compile(r"(?:[,，·]|(?:고|며|으며|면서|지만|는데|으나|이나|하고)\s*[,，]?)\s*$")
_BARE_WH_TOPIC = re.compile(r"^\s*(?:무엇|누구|어느\s?것|어떤\s?것|어디|언제)(?:은|는)\s")


def format_problem(
    text: str, *, truefalse: bool = False, multi_sentence: bool = False
) -> str | None:
    """글(질문·진술) 형식이 깨졌으면 이유, 아니면 None — 원문 각주 번호 누출 · 빈칸 표시 · 글자 그대로의 \\n · 꼬리표 · (진술) 연결 어미·쉼표로 끝난 잘린 문장 ·
    (질문) 「무엇은 …」 처럼 의문사가 주제어인 비문. 판 2.5(독립 감사 `format_broken` 열 건)."""
    t = unicodedata.normalize("NFC", text)
    if _FOOTNOTE_LEAK.search(t):
        return f"원문 각주 번호가 글에 남음({_FOOTNOTE_LEAK.search(t).group(0)!r})"  # type: ignore[union-attr]
    if _BLANK_LEAK.search(t):
        return "원문의 빈칸 표시(?)가 글에 남음"
    art = FC.check_format_artifacts("", t)
    if art.failed:
        return art.detail
    if truefalse:
        if _DANGLING_END.search(t):
            return "진술이 끝맺지 못함(연결 어미·쉼표로 끝남)"
    elif _BARE_WH_TOPIC.match(t):
        return "의문사가 주제어인 비문(「무엇은 …」)"
    # 판 2.6 — 잘린 글·개조식 조각·두 문장 이상(독립 감사 판 3: 「(미승인시 임시사건」「…적용(25년)」「…하여야 한다. 이때 …은 누구입니까?」)
    if t.count("(") != t.count(")") or t.count("「") != t.count("」"):
        return "괄호가 닫히지 않은 잘린 글"
    if not multi_sentence and _TWO_SENTENCES.search(
        t
    ):  # 응용 문항은 상황 + 질문이라 여러 문장이 정상(D2-0464)
        return "한 문장이 아니라 두 문장 이상(원문 문장이 그대로 붙음)"
    if _HANGUL.search(t):
        tail = _tail_for_ending(t)
        if truefalse and not tail.endswith("다"):
            return "진술이 서술어(…다)로 끝맺지 못함(개조식 조각)"
        if (
            not truefalse
            and not t.rstrip().endswith(("?", "？"))
            and not re.search(r"[까가오요나니지냐]$", tail)
        ):
            return "질문이 의문·요구 꼴(…입니까/…하십시오)로 끝맺지 못함"
    return None


_HANGUL = re.compile(r"[가-힣]")
_TWO_SENTENCES = re.compile(
    r"[가-힣]다\.\s+(?!다만|단,|단\s)[가-힣“\"‘']"
)  # 「다만,」 단서는 앞 문장의 조건이라 한 문장으로 봄


def _tail_for_ending(t: str) -> str:
    """끝맺음 검사용 — 끝의 마침표·따옴표·공백과 끝 괄호 묶음(「…적용(25년)」의 「(25년)」)을 걷은 글."""
    x = t.rstrip()
    while True:
        y = x.rstrip(".。 ?？!”’\"'」』")
        y = (
            re.sub(r"\s*[\(\[][^()\[\]]{0,30}[\)\]]$", "", y).rstrip()
            if y.endswith((")", "]"))
            else y
        )
        if y == x:
            return x
        x = y


#: 서지 패턴 가운데 조건·기한 문맥에서는 서지가 아닌 낱말(판 3.4, D2-0469) — 「지급결정일부터 14일」「심의회부 결정일로부터」의 `결정일`, 「미군이 발행하는」「발행하여」의 `발행`.
#: 진짜 서지 질문(「결정일은 언제입니까」「발행 연도」「발행처」「발행한 출판사」)은 계속 걸림
_META_CONDITIONAL = (
    re.compile(r"결정\s?일(?:부터|로부터|까지|로부터는|이후|전에|후에|에는)"),
    re.compile(r"발행(?:하는|하여|하고|하며|하면|되는|되어|하도록)"),
)


def metadata_question(q: str) -> str | None:
    for p in METADATA_PATTERNS_V1:
        for m in re.finditer(p, q):
            if any(c.match(q, m.start()) for c in _META_CONDITIONAL):
                continue
            return m.group(0)
    return None


#: 조사 — 정답 구절 바로 뒤에 이것이 붙으면 같은 낱말(「경찰관은」), 다른 글자가 붙으면 더 긴 낱말(「경찰관서」)로 본다
_PARTICLES = (
    "에서",
    "에게",
    "으로",
    "이라고",
    "이라",
    "이란",
    "이며",
    "이다",
    "입니다",
    "까지",
    "부터",
    "보다",
    "라고",
    "이나",
    "은",
    "는",
    "이",
    "가",
    "을",
    "를",
    "의",
    "에",
    "로",
    "와",
    "과",
    "도",
    "만",
    "란",
    "라",
    "며",
    "나",
    "인",
)
_WORDCH = re.compile(r"[가-힣A-Za-z0-9]")
_PARTICLE_RE = re.compile("^(?:" + "|".join(_PARTICLES) + ")(?![가-힣])")


def answer_in_question(span: str, q: str, *, min_len: int = 2) -> bool:
    """정답 구절이 질문에 드러나 있나(`qg.answer_not_in_question`) — 공백·부호를 무시하고 찾되, 더 긴 낱말의 일부(「경찰관서」 속 「경찰관」, 「16시간」 속 「6시간」)는 드러난 것으로 보지 않음.
    뒤에 조사가 붙은 것(「경찰관은」)은 드러난 것. 한 글자 정답은 우연 일치가 많아 보지 않음."""
    a = norm1(span)
    if len(a) < min_len:
        return False
    qn = unicodedata.normalize("NFC", q)
    kept: list[str] = []
    idx: list[int] = []
    for i, c in enumerate(qn):
        if c.isspace() or unicodedata.category(c).startswith("P"):
            continue
        for ch in c.casefold():
            kept.append(ch)
            idx.append(i)
    flat = "".join(kept)
    i = flat.find(a)
    while i >= 0:
        s0, e0 = idx[i], idx[i + len(a) - 1] + 1
        prev_ok = s0 == 0 or not _WORDCH.match(qn[s0 - 1]) or qn[s0 - 1].isspace()
        nxt = qn[e0:]
        next_ok = not nxt or not _WORDCH.match(nxt[0]) or bool(_PARTICLE_RE.match(nxt))
        if prev_ok and next_ok:
            return True
        i = flat.find(a, i + 1)
    return False


def _bigrams(s: str) -> set[str]:
    n = norm1(s)
    return {n[i : i + 2] for i in range(len(n) - 1)} or ({n} if n else set())


def overlap_with_evidence(question: str, sentence: str) -> float | None:
    """질문의 글자 2-그램 가운데 근거 문장에 있는 몫(measure — 판 1 그대로, 버리지 않음). 질문이 비면 None."""
    qb = _bigrams(question)
    if not qb:
        return None
    return round(len(qb & _bigrams(sentence)) / len(qb), 4)


def question_fact_problems(
    question: str,
    sentence: str,
    *,
    boundary_terms: Iterable[str] = FC.DEFAULT_BOUNDARY_TERMS,
    enabled: Iterable[str] = ("numbers", "polarity", "boundary_pairs"),
) -> list[tuple[str, str]]:
    """질문이 근거 문장의 조건을 바꾸지 않음(`qg.fact_preserve` — numnorm-1 값 다중집합 사용). 질문은 정답 자리를 비우므로 「같음」이 아니라 「더하지 않음」을 본다:
    ① 질문의 수치가 근거 문장에 모두 있음 ② 질문의 「수치 + 경계어」 짝이 근거 문장에 있음 ③ 부정 표지 수가 근거 문장보다 늘지 않음.
    반환 = [(검사 이름, 이유)]."""
    on = set(enabled)
    out: list[tuple[str, str]] = []
    if "numbers" in on:
        qa, sa = FC.value_counter(question), FC.value_counter(sentence)
        extra = FC.counter_diff(qa, sa)
        if extra:
            out.append(("numbers", f"질문에만 있는 값 {extra}"))
    if "boundary_pairs" in on:
        qb = FC.boundary_pairs(question, boundary_terms)
        sb = FC.boundary_pairs(sentence, boundary_terms)
        extra_b = {f"{k[0]}+{k[1]}": n - sb.get(k, 0) for k, n in qb.items() if n > sb.get(k, 0)}
        if extra_b:
            out.append(("boundary_pairs", f"질문에만 있는 짝 {extra_b}"))
    if "polarity" in on and FC.negation_count(question) > FC.negation_count(sentence):
        out.append(("polarity", "질문에 근거 문장에 없는 부정이 더해짐"))
    return out


def statement_fact_problems(
    statement: str,
    sentence: str,
    *,
    boundary_terms: Iterable[str] = FC.DEFAULT_BOUNDARY_TERMS,
    enabled: Iterable[str] = ("numbers", "polarity", "boundary_pairs", "modality", "proviso"),
) -> list[tuple[str, str]]:
    """참 진술은 근거 문장의 뜻을 옮긴 글 — 질문 검사에 더해 ① 양태(의무·허용·금지)가 근거 문장에 있는 것뿐 ② 근거 문장에 없는 단서(「다만」)를 만들지 않음.
    근거 문장의 일부만 옮겨도 되므로(정답 구절만 한 번 들어가면 됨) 「같음」이 아니라 「더하지 않음」을 본다. 뜻의 완전 일치는 판정 에이전트와 사람 감사의 몫."""
    out = question_fact_problems(
        statement, sentence, boundary_terms=boundary_terms, enabled=enabled
    )
    on = set(enabled)
    if "modality" in on and not FC.modality_classes(statement) <= FC.modality_classes(sentence):
        out.append(("modality", "진술에 근거 문장에 없는 양태(의무·허용·금지)가 있음"))
    if (
        "proviso" in on
        and re.search(r"다만|단서", statement)
        and not re.search(r"다만|단서", sentence)
    ):
        out.append(("proviso", "근거 문장에 없는 단서가 생김"))
    return out


_SIMPLIFIED = "几条对会个们这么没还说给让从过来样儿门国学实发权证关应长时间问题当于无见东车马鸟鱼龙书画爱经济导师"
_SIMP = re.compile("[" + _SIMPLIFIED + "]")
_BYEONGGI = re.compile(r"[가-힣]\s*\(\s*[一-鿿]+\s*\)")


def language_purity(text: str) -> str | None:
    """v1 사고(간체자 0.6% — 「제几条」): 간체자나 U+FFFD 가 섞였으면 이유 글. 한글(漢字) 병기는 정상이라 뺌(qaval.language_purity 와 같은 규칙)."""
    if "�" in text:
        return "글자가 깨짐(U+FFFD)"
    m = _SIMP.search(_BYEONGGI.sub("", text))
    return f"간체자 '{m.group(0)}' 가 섞임" if m else None


def eval_hit(text: str, keys: set[str], *, min_len: int = 12) -> str | None:
    """출력 쪽 「같음」(생성 공통 §G7.3) — 글·줄·문장 하나가 차단목록 파생 층 열쇠(norm-1)와 같으면 그 열쇠. pbench·mix 의 norm-1 사본 규칙."""
    if not keys:
        return None
    pieces = [text, *text.split("\n")]
    for ln in list(pieces):
        pieces += [x for x in re.split(r"(?<=[.!?。])\s+", ln) if x]
    for x in pieces:
        n = norm1(x)
        if len(n) >= min_len:
            h = "sha256:" + hashlib.sha256(n.encode()).hexdigest()
            if h in keys:
                return h
    return None


def shingles(s: str, n: int = 8) -> set[str]:
    f = norm1(s)
    return {f[i : i + n] for i in range(max(0, len(f) - n + 1))} or ({f} if f else set())


def jaccard(a: set[str], b: set[str]) -> float:
    u = len(a | b)
    return 0.0 if u == 0 else len(a & b) / u


#: 근접 중복 문턱(v1 qaval.near_duplicates 와 같은 8-그램 자카드 0.8 — 계약 상수)
DEDUP_JACCARD = 0.8
# ───────────────────────────── 왕복 답 대조 ─────────────────────────────
# 왕복 일치 규칙의 정본은 검증기 패키지(`pmodel_verify` 의 `qa-roundtrip-1` — 엔진 설계 §E6)다. 이 도구는 그 기계 사본을 부르는 얇은 함수만 둔다 — 같은 규칙 정본 두 곳 금지.
# (qakit 은 등록표를 import 하지 않는다 — 엔진 없는 도구에도 사본이 갈 수 있게. 플러그인 등록은 plugins 가 감쌈.)


def roundtrip_match(
    form: str, got: str, expected: str, *, options: Sequence[Mapping[str, str]] = ()
) -> bool:
    """왕복 답이 코드 정답과 맞는지 — 규칙·설명은 `pmodel_verify.qa_roundtrip`(정본)."""
    return _roundtrip_match(form, got, expected, options=options)


# ───────────────────────────── BM25 역검색 ─────────────────────────────


def _tokens(s: str) -> list[str]:
    n = norm1(s)
    toks = [n[i : i + 2] for i in range(len(n) - 1)]
    return toks or ([n] if n else [])


class Bm25:
    """문장 단위 Okapi BM25(k1 = 1.5, b = 0.75, 글자 2-그램 — 한국어 형태소 없이). 순위 = 점수 내림차순·색인 번호 오름차순의 1 부터.

    큰 원천(논문 약 490 만 문장)에서 질의마다 모든 문장 점수를 매기던 것(질의당 약 10 초·한 코어)을 순위가 같게 줄임 —
    색인은 낱말별 (문장 번호, 낱말 수) 배열(문장별 Counter 를 두지 않음), 순위는 MaxScore 가지치기: 정답 문장 점수보다
    확실히 낮은 문장(위 한계 합이 모자람)은 셈에서 빼고, 남은 후보만 **원래와 같은 식·같은 더하기 순서**로 점수를 다시 매겨
    비교하므로 순위(같은 점수의 색인 번호 순까지)가 옛 전수 계산과 같다."""

    #: 가지치기 여유 — 위 한계 합이 정답 점수보다 이만큼(상대) 작을 때만 뺌(부동소수 반올림 몇 ulp 보다 훨씬 큼)
    _MARGIN = 1e-9

    def __init__(self, docs: Sequence[tuple[Any, str]], k1: float = 1.5, b: float = 0.75) -> None:
        self.keys = [k for k, _ in docs]
        self._pos = {k: i for i, k in enumerate(self.keys)}
        self.k1, self.b = k1, b
        self.len = array("i")
        # 낱말 → [문장 번호 배열(오름차순), 낱말 수 배열, 최대 낱말 수, 가장 짧은 문장 길이]
        self.inv: dict[str, list[Any]] = {}
        inv = self.inv
        for i, (_, t) in enumerate(docs):
            toks = _tokens(t)
            n_tok = len(toks)
            self.len.append(n_tok)
            for tok, f in Counter(toks).items():
                ent = inv.get(tok)
                if ent is None:
                    inv[tok] = [array("i", (i,)), array("i", (f,)), f, n_tok]
                else:
                    ent[0].append(i)
                    ent[1].append(f)
                    if f > ent[2]:
                        ent[2] = f
                    if n_tok < ent[3]:
                        ent[3] = n_tok
        total = sum(self.len)
        self.avg = (total / len(self.len)) if self.len else 0.0
        self.n = len(docs)
        self._k: Any = None

    def _norm(self) -> Any:
        """문장별 길이 항 `k1 · (1 − b + b · 길이 / 평균)` — 옛 식의 그 부분을 그대로 미리 셈(분모 = 낱말 수 + 이 값, 반올림 같음)."""
        if self._k is None:
            a = self.avg or 1.0
            self._k = array("d", (self.k1 * (1 - self.b + self.b * n / a) for n in self.len))
        return self._k

    def _contrib(self, idf: float, f: int, i: int) -> float:
        """낱말 하나가 문장 i 점수에 보태는 몫 — 옛 `scores` 의 `idf * f * (k1 + 1) / (f + k1 * (…))` 와 같은 연산 순서(반올림이 같아야 동점 판정이 같음)."""
        return idf * f * (self.k1 + 1) / (f + self._norm()[i])

    def _terms(self, query: str) -> list[tuple[float, Any, Any, float]]:
        """질의 낱말(옛 코드와 같은 `set` 순회 순서) → (idf, 문장 번호 배열, 낱말 수 배열, 몫의 위 한계)."""
        out = []
        for t in set(_tokens(query)):
            ent = self.inv.get(t)
            if not ent:
                continue
            ids, fs, fmax, minlen = ent
            idf = math.log(1 + (self.n - len(ids) + 0.5) / (len(ids) + 0.5))
            # 몫은 낱말 수에 늘고 문장 길이에 주는 함수라 (최대 낱말 수, 가장 짧은 길이)로 잰 값이 위 한계
            den = fmax + self.k1 * (1 - self.b + self.b * minlen / (self.avg or 1.0))
            out.append((idf, ids, fs, idf * fmax * (self.k1 + 1) / den))
        return out

    def _score(self, terms: Sequence[tuple[float, Any, Any, float]], i: int) -> float:
        """문장 i 의 점수 — 옛 `scores` 가 그 문장에 더하던 순서(질의 낱말 순회 순) 그대로."""
        sc = 0.0
        for idf, ids, fs, _ub in terms:
            j = bisect_left(ids, i)
            if j < len(ids) and ids[j] == i:
                sc += self._contrib(idf, fs[j], i)
        return sc

    def scores(self, query: str) -> dict[int, float]:
        """모든 문장 점수(전수 — 시험·대조용). 질의 순위는 `rank_of` 가 가지치기로 같은 값을 냄."""
        out: dict[int, float] = defaultdict(float)
        for idf, ids, fs, _ub in self._terms(query):
            for i, f in zip(ids, fs, strict=True):
                out[i] += self._contrib(idf, f, i)
        return out

    def rank_of(self, query: str, key: Any) -> int | None:
        """key 문장의 순위(1 부터). 색인에 없으면 None. 점수 0(질문과 겹침 없음)이면 점수 있는 문장 수 + 1."""
        idx = self._pos.get(key)
        if idx is None:
            return None
        terms = self._terms(query)
        mine = self._score(terms, idx)
        if mine <= 0:
            seen: set[int] = set()
            for _idf, ids, _fs, _ub in terms:
                seen.update(ids)
            return len(seen) + 1
        lim = mine * (1 - self._MARGIN)
        # 위 한계가 작은 낱말부터 모아, 그 낱말들만 가진 문장은 정답 점수에 못 미치는 만큼(비필수)을 떼어 냄
        order = sorted(range(len(terms)), key=lambda k: terms[k][3])
        rest, cut = 0.0, 0
        for k in order:
            if rest + terms[k][3] >= lim:
                break
            rest += terms[k][3]
            cut += 1
        need = sorted(
            order[cut:]
        )  # 필수 낱말(질의 순회 순) — 정답보다 앞설 수 있는 문장은 이 중 하나를 반드시 가짐
        kn, k1p = self._norm(), self.k1 + 1
        part: dict[int, float] = defaultdict(float)
        for k in need:
            idf, ids, fs, _ub = terms[k]
            for i, f in zip(ids, fs, strict=True):
                part[i] += idf * f * k1p / (f + kn[i])
        # 뗀 낱말은 위 한계가 큰 것부터 실제로 가졌는지 보며 한계를 좁힘 — 정답 점수 아래로 내려가면 그 문장은 앞설 수 없음
        drop = [terms[k] for k in reversed(order[:cut])]
        ahead = 0
        for i, ps in part.items():
            if i == idx:
                continue
            ub = ps + rest
            if ub < lim:
                continue
            for idf, ids, fs, u in drop:
                j = bisect_left(ids, i)
                if j < len(ids) and ids[j] == i:
                    f = fs[j]
                    ub += idf * f * k1p / (f + kn[i]) - u
                else:
                    ub -= u
                if ub < lim:
                    break
            else:
                # 끝까지 남은 후보만 — 뗀 낱말이 없으면 ps 가 곧 옛 점수(같은 순서로 더함), 있으면 옛 순서 그대로 다시 셈
                v = ps if cut == 0 else self._score(terms, i)
                if v > mine or (v == mine and i < idx):
                    ahead += 1
        return ahead + 1


def build_bm25(chunks: Iterable[tuple[str, str]]) -> Bm25:
    """chunks = (조각 id, 글) — 모든 조각의 문장을 한 색인에(키 = (조각 id, 문장 시작, 문장 끝))."""
    docs: list[tuple[Any, str]] = []
    for cid, text in chunks:
        for s, e in sentence_spans(text):
            if e - s >= 8:
                docs.append(((cid, s, e), text[s:e]))
    docs.sort(key=lambda x: x[0])
    return Bm25(docs)


# ───────────────────────────── 정답·문항 검증 ─────────────────────────────


def verify_answer(
    text: str,
    start: int,
    end: int,
    span: str,
    sent_start: int,
    sent_end: int,
    sentence: str,
    *,
    kind: str | None = None,
) -> list[str]:
    """`qg.span_recompute` 의 알맹이 — 정답 구절·문장이 조각 글 좌표에 그대로이고 문장이 구절을 품음. 문제 글 목록."""
    probs: list[str] = []
    if not (0 <= start < end <= len(text)) or text[start:end] != span:
        probs.append("정답 구절이 조각 글의 그 좌표에 그대로 있지 않음")
    if not (0 <= sent_start < sent_end <= len(text)) or text[sent_start:sent_end] != sentence:
        probs.append("정답 문장이 조각 글의 그 좌표에 그대로 있지 않음")
    if not (sent_start <= start and end <= sent_end):
        probs.append("정답 문장이 정답 구절을 품지 않음")
    lim = (
        LIST_ANSWER_MAX_CHARS
        if kind == "list"
        else REVERSE_ANSWER_MAX_CHARS
        if kind in REVERSE_KINDS
        else ANSWER_MAX_CHARS
    )
    if len(span) > lim:
        probs.append(f"정답 구절이 {lim} 자를 넘음({len(span)})")
    return probs


def verify_options(
    options: Sequence[Mapping[str, str]], span: str, chunk_text: str, sentence: str
) -> list[str]:
    """객관식 보기 — 4 개·서로 다름·정답 하나·오답이 정답 문장에 없음·번호표 ①~④ 순서."""
    probs: list[str] = []
    if len(options) != 4:
        return [f"보기가 {len(options)} 개(4 개여야 함)"]
    texts = [norm1(o["text"]) for o in options]
    if len(set(texts)) != 4:
        probs.append("보기에 같은 글이 있음")
    if [o["key"] for o in options] != list(CIRCLED):
        probs.append("번호표가 ①②③④ 순서가 아님")
    if sum(1 for t in texts if t == norm1(span)) != 1:
        probs.append("정답 보기가 정확히 하나가 아님")
    sn = norm1(sentence)
    for o in options:
        if norm1(o["text"]) != norm1(span) and norm1(o["text"]) in sn:
            probs.append(f"오답 보기 {o['text']!r} 가 정답 문장에 있음")
    return probs


def verify_item(
    text: str,
    *,
    start: int,
    end: int,
    span: str,
    sent_start: int,
    sent_end: int,
    sentence: str,
    form: str,
    kind: str | None = None,
    options: Sequence[Mapping[str, str]] = (),
    truth: bool | None = None,
    swap: Mapping[str, str] | None = None,
    statement: str | None = None,
    reject_in_evidence: bool = True,
) -> list[str]:
    """한 문항의 코드 몫 전부를 처음부터 다시 검증(`qg.span_recompute` — 생성 공통 §G1 `verify_item`)."""
    probs = verify_answer(text, start, end, span, sent_start, sent_end, sentence, kind=kind)
    if form == "mcq4":
        probs += verify_options(options, span, text, sentence)
    if form == "truefalse":
        if truth is None:
            probs.append("참거짓 문항에 truth 가 없음")
        elif truth and swap:
            probs.append("참 진술에 값 바꿈 기록이 있음")
        elif truth is False:
            if not swap or swap.get("from") != span or not swap.get("to"):
                probs.append("거짓 진술의 swap.from 이 정답 구절이 아니거나 swap.to 가 없음")
            else:
                if swap["to"] == span:
                    probs.append("바꾼 값이 원래 값과 같음")
                if kind in TRUEFALSE_POOL_KINDS and (nm := name_phrase_problem(swap["to"])):
                    probs.append(f"바꾼 이름 {swap['to']!r} 이 온전한 명사구가 아님({nm})")
                if kind in TRUEFALSE_POOL_KINDS:
                    # 판 3.2 — 주체·정의 용어를 바꾼 거짓 진술의 이름은 **이 조각 안**의 낱말이어야 함(이웃 조각의 이름이면 이 맥락에서 성립 불가 — 감사 판 9 Q024)
                    if not answer_in_question(swap["to"], text):
                        probs.append(
                            f"바꾼 이름 {swap['to']!r} 이 이 조각에 없음(거짓 진술의 바꾼 이름은 같은 조각 안에서만)"
                        )
                elif reject_in_evidence and norm1(swap["to"]) in norm1(text):
                    probs.append("바꾼 값이 근거(조각 글)에 이미 있음")
                if statement is not None and span not in statement:
                    probs.append("참 진술에 정답 구절이 없음")
    return probs
