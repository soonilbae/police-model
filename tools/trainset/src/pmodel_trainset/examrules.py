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
from functools import cached_property
from typing import Any

from . import cptdocs as CD
from . import cptforms as CF
from . import doctasks as D
from . import nearhash as NH
from .params import EXAM_PREC_MIN_YEAR

# ───────────────────────────── 판 · 상수 ─────────────────────────────

# EX1b(조율자 처분 D2-0689 범위): true = 같은 조 「제N항·제N호」 가리킴 뺌 · edit = conj 끔·「과실→고의」·「직접↔간접」 뺌·판례 양태·반의어 꼴 보강 ·
# item = 거짓 보기 재사용 0·긍정 발문 거짓 꼴 서로 다름·겉 특징 맞추기·과목 몫
# EX1c(조율자 처분 — §22.19 ①②⑤⑦): true = 길이 창 200 · 「이 법·이 영」 머리 둠(계약 §22.4 ③ 글자 그대로 — 판 2 까지 「이」 한 글자 규칙에 걸림) ·
# edit = 주체 바꿀 이름은 참 문장 주어 빈도에 비례(참에 안 나오는 이름 금지) · 죄명은 후보 여럿(문항 안 다른 보기의 죄명에서 고름) ·
# item = 어휘 관문(바꾼 낱말의 거짓 몫) · 죄명 고립 균형 · 긍정 발문 「같은 꼴 거짓 ≤ 1」은 양태만
# EX1d(사람 결정 D2-0700 ③): edit = 죄명 바꾸기에서 법리가 같은 죄 짝 뺌(EX_CHARGE_FAMILY_V1 · EX_CHARGE_CONTEXT_V1)
# EG1(D2-0700 · EX1d 「참 보기 쪽 위험」): true = 뒤 판결(전원합의체 등)로 변경된 판례는 참 문장으로 쓰지 않음(overruled_cases — 판례 원천 안 변경 문장 · 참조판례 칸 「(변경)」 표지)
# EX1e(첫 실검수 두 판정자 — 규칙판 모든 꼴 5% 탈락, 판정자 A 결론 = 결함 대부분이 문항 짜기·참 보기 선별): true = 다수의견 밖 의견 구간 ·
# 선고가 오래된 판례(prec_min_year — config 키 기본 1990) · 효력 잃은 조문(EX_VOID_V1) · 호·목 조각 · 맥락 머리말·지시어 더함 · 깨진 글(법령·판례) · 옛 법 서술 더함 ·
# edit = 죄명 바꾸기가 인용 조의 현행 죄명(조 제목)이면 뺌(current_name) · item = 판례 주제를 판결요지 항목 [n] 의 참조조문 조(같은 조)로 좁힘 · 발문 꼬리표 = 그 조 제목
# EX2(사람 결정 D2-0723 ② · 계약 §22.32.2): edit = 법령 규칙판 다섯 꼴(value·penalty_swap·agent·antonym·neg_drop)의 「한 문장 안 모순」 보기 버림(EX_COHERE_V1 —
# 걸리면 다음 후보, 버림 이름 edit_incoherent) · 주체 무리 넷(수사·재판 나눔) · item = 긍정 발문 거짓 셋 같은 바꿈(I1 — 조합 포기)
# EX3(계약 §22.32.9 ⑤ — 장부 D2-0777): edit = 양태 바꿈 틀 셋 M1·M2·M3(EX_COHERE_V1 에 더함 — 걸리면 보기 포기, 버림 이름 edit_incoherent) ·
# item = 규칙판 문항 짓기의 참 문장 고르기 R1(가리키는 말 EX_ANAPHORA_EX3 — not_self_contained)·R2(시행 전 조문 — article_not_in_force).
# R1·R2 는 exam.build 에서만(exam.law_material 은 exam_pool 이 함께 부르므로 그대로 — 풀 바이트 불변 · 참 문장 판 ex-true-5 그대로)
# EX4(계약 §22.32.10 ⑦ — 장부 D2-0785): item(ex-item-7) = R1′ 「다음 + 이름」(목록 없는 목록 가리킴 — not_self_contained) · R2 확장(㉮ 꼬리표 =
# 조문참고자료·본문 안 꼬리표의 본조신설·전문개정·개정·신설 모든 날짜 중 가장 늦은 날 · ㉯ 부칙 호 목록 단서 읽기 · ㉰ 기준일 = in_force_on) ·
# edit(ex-edit-8) = R3 M2′(M2 허용 조건 틀을 「…만」 일반으로 — 「에만·로만·으로만·중에만·때에만」)
# EX5(계약 §22.32.11 ③④⑥ — 장부 D2-0791): item(ex-item-8) = R2′ 본문 꼬리표 anchor 가 항·호(「제34조 ②」)여도 그 조의 시행일 재료(조 단위 — D2-0786 ① (b)) ·
# edit 판 ex-edit-8 그대로(바꿈 규칙 불변)
TRUE_VERSION = "ex-true-5"
EDIT_VERSION = "ex-edit-8"
ITEM_VERSION = "ex-item-8"
#: ★ EX3: 생성판(exam_gen·exam_gen_item 시트)은 R1·R2(exam.build 의 고르기)를 지나지 않아 문항 규칙이 그대로 — 판도 그대로(끝난 생성판 시트의 판정 대조 유지)
GEN_ITEM_VERSION = "ex-item-5"
RESP_VERSION = "ex-resp-1"
RULES = {"true": TRUE_VERSION, "edit": EDIT_VERSION, "item": ITEM_VERSION, "resp": RESP_VERSION}
TASK_NAME = "exam_statement_choice"
SHARE_TAG = "exam_style"

#: ★ EX2 결함 코드 → 종류(계약 §22.32.1 ① `EX_DEFECT_CLASS_V1` — 규칙판·생성판 공통 계약 상수, examgen calibrate 에 사본).
#: (사) 낡은 참 보기 = 정답 결함(사람 결정 D2-0737 ④)
CLASS_ANSWER = "정답결함"
CLASS_EASY = "쉬움결함"
EX_DEFECT_CLASS_V1: Mapping[str, str] = {
    "가": CLASS_ANSWER, "나": CLASS_ANSWER, "다": CLASS_ANSWER, "라": CLASS_ANSWER,
    "마": CLASS_EASY, "바": CLASS_EASY, "사": CLASS_ANSWER,
}  # fmt: skip
CLASS_TABLE = "EX_DEFECT_CLASS_V1"
#: 판정 파일 선택 키 defect_class 의 값(닫힘 — 코드로 유도한 종류와 같아야 함)
DEFECT_CLASS_VALUES: tuple[str, ...] = (
    "",
    CLASS_ANSWER,
    CLASS_EASY,
    f"{CLASS_ANSWER}+{CLASS_EASY}",
)


def defect_class_of(codes: Iterable[str]) -> str:
    """코드 → 종류 글(「」·「정답결함」·「쉬움결함」·「정답결함+쉬움결함」 — examgen calib.defect_class_of 와 같은 판정)."""
    kinds = {EX_DEFECT_CLASS_V1[c] for c in codes if c in EX_DEFECT_CLASS_V1}
    return "+".join(k for k in (CLASS_ANSWER, CLASS_EASY) if k in kinds)


#: 참 문장 길이 창(글자 — 코드포인트). 자르거나 줄이지 않음(원문 그대로가 참의 근거)
#: ★ EX1c: 160 → 200(조율자 처분 §22.19 ① (a) — 판례 양, 계약 §22.4 ② 「표본 건조 실행 뒤 설계 범위에서 정함」)
EX_LEN_V1 = (40, 200)
#: 첫 낱말이 이것이면 앞 문장 없이는 뜻이 비는 문장(not_self_contained). 「제N항」은 정규식으로
EX_ANAPHORA_V1: tuple[str, ...] = (
    "이", "그", "위", "이러한", "그러한", "위와 같은", "이와 같은", "그와 같은", "따라서", "그러므로", "한편", "또한",
    "다만", "그런데", "나아가", "이 경우", "이때", "전항", "같은 항", "동조", "동항",
    "그리고", "단", "그러나", "이와 같이", "위와 같이", "그와 같이", "이처럼", "그처럼", "물론", "같은 조", "같은 법",
    # ★ 위 줄 = 실데이터 표본(설계 범위 안 — 계약 목록의 같은 뜻 낱말)
    "요컨대", "결국", "그렇다면", "여기서", "여기에서", "이와 달리", "그와 달리", "만약 그", "만약 이", "그럼에도",
    "첫째", "둘째", "셋째", "넷째", "다섯째", "이에 따라", "이에",  # ★ EX1c data-engineer 검증(「넷째」「첫째」「이에」 머리 5/952)
    # ★ EX1c 판례 눈 확인(「(다) 요컨대, …」·「여기서의 ‘소비자’에 …」·「이와 달리 …」·「만약 그러한 조치를 …」)
)  # fmt: skip
#: ★ EX1e 첫 실검수(판정자 A 결함 (나) — 「즉,」「그때부터」「왜냐하면,」「반면에」「하지만 이 경우」「다시 말하여」「본조의 규정은」「이를 해태한 때에는」) ·
#: 눈 확인(「이는 설령 …」「그중 혐의사실과의 …」「만약, 그 사무가 …」「이상에서 살펴본 …」). 법령·판례 참 문장(true_reason)만 — 교재·매뉴얼 규칙(ex-true-tb-2)이
#: 함께 쓰는 EX_ANAPHORA_V1 은 그대로 둠(교재 풀 바이트 불변)
EX_ANAPHORA_EX1E: tuple[str, ...] = (
    "즉", "그때", "왜냐하면", "반면", "하지만", "다시 말하여", "다시 말해", "다시 말하면", "이를", "이들", "이것", "그것", "이로써",
    "그 후", "그 결과", "이후", "앞의", "본조", "본건", "본항", "본호", "본 조", "본 건", "본 항", "위 법조",
    "만약,", "만일,", "위에서", "앞에서", "앞서", "이상에서", "이상과 같", "이상의", "이는", "이와", "이로", "그는", "그를", "그에", "그와",
    "그로", "그중", "그 중", "특히", "그뿐", "뿐만 아니라", "아울러", "만일 그", "만일 이", "유추적용을",
)  # fmt: skip
#: ★ EX1c: 지시어 「이」 규칙의 예외 — 「이 법(률)·이 영·이 규칙」 + 조사·띄어쓰기(「이 영업」은 아님)
ARGUMENT_MARK = re.compile(r"\s*[(（][가-하][)）]")
THIS_LAW_HEAD = re.compile(r"이\s*(?:법률|법|영|규칙)(?=[은는이가을를의에과와도로만]|\s)")
#: 사건 고유 지시(case_ref — D2-0464 사건 고유의 날짜·이름은 묻지 않음)
#: ★ EX1b 「…한 사례」(사건 요약 문장)·의견 표지(「[다수의견] (가) …」 — 판례 눈 확인)를 더함
EX_CASE_REF_V1: tuple[str, ...] = (
    "원심", "이 사건", "상고", "소론", "위 법리", "앞서 본", "한 사례", "다수의견", "반대의견", "별개의견", "보충의견",
)  # fmt: skip
#: ★ EX1e 판례 문장만 — 사건 요약 「…적법하다고 본 사례. 다.」(판정자 A u025 — 「한 사례」 밖 꼴) · 「… 한 사안이다」·가명 甲乙(눈 확인) · 소수의견 표지
CASE_REF_CASE_ONLY: tuple[str, ...] = ("사례", "사안", "甲", "乙", "丙", "丁", "소수의견")
#: ★ EX1e: 문장 안 어디서든 가리킬 대상이 없는 자기 지시(「본조 소정의」「본조의 기수범」「위 법조」 — 판정자 A u128·u165) — 두 갈래 공통
SELF_REF = re.compile(
    r"(?<![가-힣])(?:본\s?조|본\s?항|본\s?호|본\s?건|본\s?사건"
    r"|위\s+(?:각\s+)?(?:법조|조항|규정|호|법률조항|법규정|법조항|법규|조문|법리|판결|결정|사안|사건|법\s+규정|법\s+조항))"
    r"(?=[은는이가을를의에과와도로만]|\s|[,.)」’”]|$)"
    r"|[‘'\"“][가-하][’'\"”]\s*항|\[\d+\]\s*항"
    r"|(?<![가-힣])이와\s+(?:같은|상당한|관련된|관련하여|달리)"  # 문장 안 「… 고의는 이와 상당한 관련성이 …」  # 「'가'항의 범의로써」·「[3]항의 법리는」 — 다른 항목을 가리킴
)
#: 이유만 말하는 끝맺음(「…때문이다.」 — 앞 문장의 근거라 혼자 읽히지 않음 · EX1e 눈 확인 판례 2/20)
REASON_END = re.compile(r"때문이다\.$")
#: ★ EX1e: 판례 문장만 — 「본법·동법·동조·동항·동호」(판례 문항 발문은 법령 이름을 대지 않음. 법령 문항의 「본법」은 「이 법」과 같아 둠)
CASE_SELF_REF = re.compile(
    r"(?<![가-힣])(?:본\s?법|동\s?법|동\s?조|동\s?항|동\s?호)(?=[은는이가을를의에과와도로만]|\s|[,.)」’”]|$)"
)
#: ★ EX1e: 조각 머리(앞 문장에서 잘린 「…제2항의」 꼬리 — 「항의 농어촌진흥공사 직원이 …」 판정자 A u123) · 판결요지 안 열거 표지(「② 후단 경합범에 관한 …」)
FRAGMENT_HEAD = re.compile(r"^(?:항|호|조|목)(?:의|에|은|는|이|가)\s|^[①-⑳]")
#: ★ EX1e 깨진 글(법령·판례 — 정제 원문의 기호 깨짐 「"null"표」 공직선거법 제159조 · 대체 문자 · 짝이 안 맞는 따옴표·괄호)
BROKEN_TOKEN = re.compile(r"(?<![A-Za-z])null(?![A-Za-z])|\ufffd")
BROKEN_PAIRS: tuple[tuple[str, str], ...] = (
    ("“", "”"),
    ("‘", "’"),
    ("「", "」"),
    ("『", "』"),
    ("(", ")"),
    ("[", "]"),
)


def broken_text(st: str) -> bool:
    if BROKEN_TOKEN.search(st):
        return True
    if st.count('"') % 2:
        return True
    return any(st.count(a) != st.count(b) for a, b in BROKEN_PAIRS)


#: ★ EX1e 옛 법 서술(「구민법」·「구법」·「개정되기 전」·「폐지되기 전」 — 「구 ○○법」 은 CD.OLD_LAW 가 이미 잡음 · 판정자 A u126 「구민법 매도인」)
OLD_LAW_MORE = re.compile(
    r"(?<![가-힣])구(?:민법|형법|상법|헌법|법|민사소송법|형사소송법|행정소송법)(?=[을를이가은는의에도과와로\s(,.]|$)|개정되기\s*전|개정\s*전의|폐지되기\s*전|폐지\s*전의"
    r"|(?:종전|종래)\s*(?:의\s*)?(?:판례|대법원|견해)"  # 「종전 판례는 …」 — 바뀐 옛 판례를 서술
)
#: ★ 앞 문장·다른 조를 가리키는 끝맺음(「…도 또한 같다」·「…을 준용한다」·「그러하지 아니하다」) — 혼자 읽히지 않음(실데이터 법령 시트 표본)
REFERS_BACK_END = re.compile(
    r"(?:같다|준용한다|그러하지\s*아니하다)\.$|다음과\s*같|다음의|다음\s*이외"
    r"|(?<![가-힣])(?:전조|전항|전\s*\d+\s*(?:조|항)|동조|동항)"
)
#: ★ EX1b: 같은 조의 항·호를 가리킴(앞에 「제N조」 없는 「제M항」·앞에 조·항 없는 「제K호」) — 그 조 본문 없이는 혼자 읽히지 않음
#: (data-engineer 독립 검증: 참 보기의 18.6% · 조율자 처분 → 자족성 규칙에 넣어 뺌). 「같은 조 제N항」 꼴은 지시어 목록이 먼저 잡음
SAME_ART_REF = re.compile(r"제\s*\d+\s*(?:항|호)")
SAME_ART_REF_JOIN = re.compile(r"\s*(?:및|또는|과|와|,|，|ㆍ|·|부터|내지|까지)?\s*")
SAME_ART_REF_HEAD = re.compile(r"제\s*\d+\s*조(?:\s*의\s*\d+)?\s*(?:제\s*\d+\s*항\s*)?$")


def refers_same_article(st: str) -> bool:
    """「제M항」·「제K호」 가운데 바로 앞에 「제N조」(호는 「제N조 제M항」도)가 없는 것이 하나라도 있나."""
    # 바로 앞의 「조에 묶인」 항·호 참조 끝(「제5조제1항제2호 및 제3호」의 제3호는 이어진 참조)
    prev_end = -1
    for m in SAME_ART_REF.finditer(st):
        head = st[max(0, m.start() - 24) : m.start()]
        anchored = SAME_ART_REF_HEAD.search(head) is not None or (
            prev_end >= 0 and SAME_ART_REF_JOIN.fullmatch(st[prev_end : m.start()]) is not None
        )
        if not anchored:
            return True
        prev_end = m.end()
    return False


#: ★ EX1b: 뒤 판결로 폐기된 판결요지(「(74.11.26. 74도1114 전원합의체판결로 본판결 폐기)」) — 지금 판례가 아님(old_law 로 셈, 판례 눈 확인)
OVERRULED = re.compile(r"본\s*판결\s*폐기|판결로\s*폐기|폐기\s*\)")
#: ★ EG1 판례 변경 — 대법원 판결 전문의 변경 문장(「…판결은 이 판결의 견해에 배치되는 범위에서 이를 변경하기로 한다」)과
#: 참조판례 칸의 「(변경)」 표지(원천 칸 — 판정자 먼저)에서 변경된 판례의 사건번호를 모음. 사건번호 = 「선고·자 <연도><부호><번호>」(쉼표로 이은 번호 포함)
OVERRULE_SENT = re.compile(
    r"(?:변경|폐기)하기로\s*한다|폐기한다|이를\s*변경한다"
)  # ★ data-engineer 검증 — 「폐기하기로 한다·폐기한다·이를 변경한다」 꼴도
#: 변경 문장의 앞 경계(앞 문장 끝 「다.」·「).」 + 공백 · 줄바꿈) — 날짜의 「.」는 경계가 아님
OVERRULE_BOUND = re.compile(r"(?:다|\))\.(?=\s)|\n")
OVERRULE_LOOKBACK = 3000
#: 「(… 참조)」 괄호 — 뒷받침 인용이라 변경 대상이 아님
CITE_SUPPORT = re.compile(r"\([^()]*참조[^()]*\)")
CASE_NO = re.compile(
    r"(\d{2,4})\s*([가-힣]{1,3})\s*(\d+)((?:\s*,\s*(?:\d{2,4}\s*[가-힣]{1,3}\s*)?\d+)*)"
)
CASE_CITE = re.compile(r"(?:선고|자)\s+(?=\d)")
#: 참조판례 칸 한 항목 — 「선고·자 <번호> (전원합의체) 판결·결정」 + 뒤 괄호들(「(공1997상, 1005)(변경)」)
REF_ITEM = re.compile(
    r"(?:선고|자)\s+(?P<no>\d{2,4}\s*[가-힣]{1,3}\s*\d+(?:\s*,\s*(?:\d{2,4}\s*[가-힣]{1,3}\s*)?\d+)*)"
    r"\s*(?:전원합의체\s*)?(?:판결|결정)(?P<tail>(?:\s*\([^()]*\))*)"
)
SUPREME = "대법원"
REF_SECTION = re.compile(r"(?:^|\n)## 참조판례\n(.*?)(?=\n## |\Z)", re.S)


def case_numbers(s: str) -> list[str]:
    """글 → 사건번호(공백 뺀 「연도+부호+번호」) — 「2011다113455, 113462」 → 둘 · 「2009도2682, 2009전도7」 → 둘."""
    out: list[str] = []
    for m in CASE_NO.finditer(s):
        y, k, n, more = m.groups()
        out.append(f"{y}{k}{n}")
        for part in (more or "").split(","):
            part = "".join(part.split())
            if not part:
                continue
            pm = re.fullmatch(r"(\d{2,4})([가-힣]{1,3})(\d+)", part)
            out.append(f"{pm.group(1)}{pm.group(2)}{pm.group(3)}" if pm else f"{y}{k}{part}")
    return out


def _cited_numbers(seg: str) -> list[str]:
    """변경 문장 → 「선고·자」 뒤 사건번호(뒷받침 「(… 참조)」 괄호 안은 뺌)."""
    seg = CITE_SUPPORT.sub(lambda m: " " * len(m.group(0)), seg)
    # 문장 경계가 「(… 참조)」 괄호 안에서 잡힌 경우 — 여는 괄호 없이 닫는 괄호까지의 앞머리에 「참조」가 있으면 그 앞머리도 뒷받침 인용
    j = seg.find(")")
    if j >= 0 and "(" not in seg[:j] and "참조" in seg[:j]:
        seg = " " * (j + 1) + seg[j + 1 :]
    out: list[str] = []
    for m in CASE_CITE.finditer(seg):
        nm = CASE_NO.match(seg, m.end())
        if nm is not None:
            out += case_numbers(nm.group(0))
    return out


@dataclass(frozen=True)
class Overruled:
    """변경된 판례 — cases = 사건번호 → {by: 변경한 문서 id[], signal: sentence·ref_mark[], docs: 이 원천의 그 사건 문서 id[]} ·
    docs = 원천 안 변경된 판례 문서 id(참 문장에서 뺌) · sentences = 변경 문장 수 · unresolved = 사건번호를 못 읽은 변경 문장 수."""

    cases: Mapping[str, Mapping[str, list[str]]]
    docs: frozenset[str]
    sentences: int
    unresolved: int

    def summary(self) -> dict[str, Any]:
        sig = [tuple(v["signal"]) for v in self.cases.values()]
        return {
            "cases": len(self.cases),
            "cases_in_source": sum(1 for v in self.cases.values() if v["docs"]),
            "docs": len(self.docs),
            "by_signal": {
                "sentence_only": sum(1 for s in sig if s == ("sentence",)),
                "ref_mark_only": sum(1 for s in sig if s == ("ref_mark",)),
                "both": sum(1 for s in sig if len(s) == 2),
            },
            "sentences": self.sentences,
            "unresolved_sentences": self.unresolved,
        }

    def log_rows(self) -> list[dict[str, Any]]:
        return [
            {"case_no": k, **{x: list(v[x]) for x in ("by", "signal", "docs")}}
            for k, v in sorted(self.cases.items())
        ]


def overruled_cases(docs: Iterable[Mapping[str, Any]]) -> Overruled:
    """판례 원천 문서 → 변경된 판례(결정적 — 문서 id 순). 대법원 문서만 변경 주체·대상으로 봄(하급심의 「공소사실을 변경하기로 한다」 같은 글은 밖)."""
    found: dict[str, dict[str, set[str]]] = {}
    index: dict[str, set[str]] = {}
    n_sent = unresolved = 0
    for d in sorted(docs, key=lambda x: str(x["id"])):
        src = (d.get("metadata") or {}).get("src") or {}
        if src.get("법원명") != SUPREME:
            continue
        did = str(d["id"])
        own = set(case_numbers(str(src.get("사건번호") or "")))
        for x in own:
            index.setdefault(x, set()).add(did)

        def add(no: str, sig: str, did: str = did, own: set[str] = own) -> None:
            if no in own:
                return
            v = found.setdefault(no, {"by": set(), "signal": set()})
            v["by"].add(did)
            v["signal"].add(sig)

        text = str(d.get("text") or "")
        for m in OVERRULE_SENT.finditer(text):
            lo = max(0, m.start() - OVERRULE_LOOKBACK)
            b = [x.end() for x in OVERRULE_BOUND.finditer(text, lo, m.start())]
            nums = _cited_numbers(text[b[-1] if b else lo : m.end()])
            n_sent += 1
            unresolved += not [x for x in nums if x not in own]
            for x in nums:
                add(x, "sentence")
        ref = src.get("참조판례")
        if not isinstance(ref, str):  # 원천 칸이 없으면 본문의 「## 참조판례」 절(같은 글)
            sm = REF_SECTION.search(text)
            ref = sm.group(1) if sm else ""
        for m in REF_ITEM.finditer(ref):
            if "변경" in (m.group("tail") or ""):
                for x in case_numbers(m.group("no")):
                    add(x, "ref_mark")
    cases = {
        k: {
            "by": sorted(v["by"]),
            "signal": sorted(v["signal"]),
            "docs": sorted(index.get(k, set())),
        }
        for k, v in sorted(found.items())
    }
    hit = frozenset(x for v in cases.values() for x in v["docs"])
    return Overruled(cases, hit, n_sent, unresolved)


#: 목록 없이는 뜻이 비는 법령 머리 문장(list_header)
EX_LIST_HEADER_V1: tuple[str, ...] = (
    "다음 각 호",
    "각 호의 어느 하나",
    "다음 각 목",
    "각 목의 어느 하나",
)
#: ★ EX1e 「신주인수권증서에는 다음 사항과 번호를 기재하고 …」(판정자 A 법령 u126) — 법령·판례 참 문장만(교재 규칙 바이트 불변)
LIST_HEADER_EX1E: tuple[str, ...] = ("다음 사항",)
#: 변형 꼴 차례(계약 표 `EX_EDITS_V1`) · 원천 갈래(norm = 법령, case = 판례)마다 받는 꼴
#: ★ EX1b: `conj`(요건 「및」↔「또는」)는 판 ex-edit-2 에서 뺌 — 눈 확인 19/20 이 거짓이 확정되지 않음(조건 절 판정 불가, 조율자 처분)
EX_EDITS_V1: tuple[str, ...] = (
    "value", "modal", "agent", "antonym", "neg_drop", "penalty_swap", "charge",
)  # fmt: skip
EDITS_OF: Mapping[str, tuple[str, ...]] = {
    "norm": ("value", "modal", "agent", "antonym", "neg_drop", "penalty_swap"),
    # ★ EX1b: 판례에서 modal·agent 를 뺌(ex-edit-2) — 품질 규칙(양태 한 방향·가능 술어 뺌 · 부정 진술 주체 뺌) 뒤 공급이 검수 표본 80 행에 못 미쳐
    # (건조 실행 시트 modal 12 · agent 39 행) 관문이 꼴째 떨어뜨리고, 그 꼴을 쓴 긍정 발문 문항까지 함께 빠짐. 눈 확인 결함도 가장 많던 꼴(modal 10/20 · agent 4/20)
    "case": ("antonym", "neg_drop", "charge"),
}
#: 변형 꼴마다 그 꼴만의 버림 이름(공통 조건의 버림 이름 EDIT_COMMON_DROPS 는 꼴과 무관)
EDIT_DROPS: Mapping[str, tuple[str, ...]] = {
    # ★ EX2: edit_incoherent = 한 문장 안 모순 금지(EX_COHERE_V1)로 후보가 모두 걸림 — 다섯 꼴만(modal·charge 장부 칸은 그대로)
    "value": ("no_value_site", "split_number", "edit_incoherent"),
    # ★ EX3: modal 도 edit_incoherent(양태 바꿈 틀 M1~M3 — 자리가 하나라 걸리면 보기 포기)
    "modal": ("no_modal_site", "modal_proviso", "edit_incoherent"),
    "agent": ("no_agent_site", "agent_joint", "negated", "rare_target", "edit_incoherent"),
    "antonym": ("no_polarity_site", "polarity_ambiguous", "edit_incoherent"),
    "neg_drop": ("no_polarity_site", "polarity_ambiguous", "edit_incoherent"),
    "penalty_swap": ("no_penalty_site", "penalty_shared", "edit_incoherent"),
    "charge": (
        "no_charge_site",
        "multi_charge",
        "negated",
        "too_few_options",
        "same_doctrine",
        "current_name",
    ),
}
EDIT_COMMON_DROPS: tuple[str, ...] = ("neg_added", "edit_true_elsewhere")
#: 참 문장 버림 이름(판정 차례)
#: ★ EX1e: broken_text(깨진 글 — 법령·판례에도) · item_fragment(호·목 조각) 더함
TRUE_DROPS: tuple[str, ...] = (
    "not_sentence", "length_out", "broken_text", "not_self_contained", "case_ref", "list_header", "item_fragment", "old_law",
    "duplicate_sentence",
)  # fmt: skip
#: ★ EX1e: 문서·구간 문맥으로 정하는 참 문장 버림(true_reason 앞 — exam.SENT_DROPS 의 overruled 다음):
#: minority_opinion(판결요지의 다수의견 밖 의견 구간) · old_case(선고 연도 < prec_min_year) · void_article(효력 잃은 조문 · 그 조를 인용·주제로 한 판례 문장) ·
#: no_topic(판결요지 항목의 참조조문에서 출제 법령 조를 못 찾음 — 판례 문장 단위 주제)
#: stale_citation(판례 문장이 인용한 조·항·호가 지금 법령에 없음)
#: lower_court(★ EX1e 둘째 — 하급심 판결요지) · topic_unmatched(주제 조를 정했으나 문장에 그 조 번호도 조 제목 낱말도 없음 — 발문 주제와 보기가 어긋날 문장, 판정자 A 결함 (다))
CONTEXT_DROPS: tuple[str, ...] = (
    "minority_opinion",
    "old_case",
    "lower_court",
    "void_article",
    "stale_citation",
    "no_topic",
    "topic_unmatched",
)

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
#: ★ EX2(계약 §22.32.2 A1 — 표 판 올림, 무리 넷): 옛 「수사·재판」 무리를 수사(investigation)·재판(court)으로 나눔
EX_AGENTS_V1: Mapping[str, tuple[str, ...]] = {
    "police": ("경찰청장", "시·도경찰청장", "경찰서장", "국가경찰위원회", "시·도자치경찰위원회", "행정안전부장관"),
    "investigation": ("검사", "사법경찰관", "사법경찰리", "검찰총장"),
    "court": ("법원", "판사", "지방법원판사"),
    "admin": ("대통령", "국무총리", "행정안전부장관", "관계 중앙행정기관의 장"),
}  # fmt: skip
#: 바꿀 이름을 찾는 범위(무리 묶음) — 수사·재판은 한 범위로 찾고 교차는 A1 이 「다음 후보」로 거름(걸린 수가 measure 에 남게 ·
#: 표를 비우면 ex-edit-5 와 같은 후보 — TS-EX2-7). 이름 차례는 가중 해시라 무리 차례와 무관
AGENT_SCOPES: tuple[tuple[str, ...], ...] = (("police",), ("investigation", "court"), ("admin",))
#: ★ 법원 쪽 이름끼리는 바꾸지 않음(「법원이 … 판단」↔「판사가 … 판단」은 거짓이 확정되지 않음 — 실데이터 판례 표본, 설계 범위 안)
COURT_SIDE = frozenset({"법원", "판사", "지방법원판사"})
#: ★ 한쪽이 다른 쪽을 품는 이름 짝(「관계 중앙행정기관의 장」⊃ 행정안전부장관) — 바꿔도 거짓이 확정되지 않음(실데이터 법령 시트 표본)
AGENT_SUPERSET = frozenset({frozenset(("관계 중앙행정기관의 장", "행정안전부장관"))})
#: ★ 판례 양태 바꾸기에서 빼는 술어 — 판단 방법을 말하는 술어(「…를 종합하여 판단하여야 한다」→「판단할 수 있다」는 거짓이 확정되지 않음)
#: ★ 「…라고 말할 수 있다」·「…라 할 수 있다」는 법적 양태가 아니라 말하기 꼴 — 바꾸면 말이 안 됨(실데이터 판례 표본)
#: ★ EX1b: 노력 의무(「…하도록 노력하여야 한다」→「노력할 수 있다」는 말이 어색하고 거짓이 약함 — 법령 눈 확인)
MODAL_EFFORT = re.compile(r"(?:노력|힘)\s*(?:하여야|해야|써야)\s*한다\.$|노력할 수 있다\.$")
MODAL_DISCOURSE = re.compile(r"(?:말|라|라고|다고|이라|이라고)\s*할 수 있다\.$")
MODAL_CASE_SKIP = re.compile(
    r"(?:판단|고려|참작|심리|해석|평가|검토|결정|종합|고찰|논정|심사|논단)\s*(?:할 수 있다|하여야 한다|해야 한다)\.$"
)
#: ★ EX1b 판례 양태: 「할 수 있다 → 하여야 한다」 한 방향만(「입증하여야 한다→할 수 있다」·「진행하여야 한다→할 수 있다」는 약해져도 참에 가까움 — 판례 눈 확인 20 중 10 결함),
#: 그리고 가능·해당을 말하는 술어(「해당할 수 있다」·「성립할 수 있다」·「동일시할 수 있다」 → 「…하여야 한다」는 말이 안 됨)는 뺌
MODAL_CASE_POSSIBLE = re.compile(
    r"(?:해당|성립|동일시|인정|적용|포함|추정|간주|양립|병존|존재|발생|귀속|상당|원용|예상|비교|신중|구성|이해|기대|가능|"
    r"충족|일치|유지|참작|평가|판단|고려)\s*할 수 있다\.$"
)
#: ★ 판례 「…가 성립하려면 …하여야 한다」 꼴(필요조건 틀) — 양태를 바꾸면 말이 안 되거나 거짓이 확정되지 않음(실데이터 판례 표본)
MODAL_CASE_FRAME = re.compile(r"려면|위하여는|위해서는|위하여서는")
#: 「검사」는 「검사(檢査)」와 글자가 같음 — 문장에 형사 절차 낱말이 있을 때만 주체로 봄(★ 설계 범위 안 — 실데이터 법령 표본의 검사·점검 뜻)
PROSECUTOR_CONTEXT = re.compile(r"수사|공소|피의자|피고인|기소|구속|영장|체포|압수|형사|사법경찰")
#: 결론 뒤집기 반의어 짝(두 쪽 다 부정 표지 없음)
EX_ANTONYMS_V1: tuple[tuple[str, str], ...] = (
    ("적법", "위법"), ("유효", "무효"), ("기속", "재량"), ("허용", "금지"), ("포함", "제외"),
)  # fmt: skip
# ★ EX1b: 「직접↔간접」 짝을 뺌(ex-edit-2) — 「간접 대면하여」·「간접 가담하지 않았다 하더라도」처럼 말이 어색하거나 부정 안에서 참거짓이 갈리지 않음(판례 눈 확인)
# ★ EX1b: 「고의↔과실」 짝을 뺌(ex-edit-2) — 「과실→고의」(더 강한 쪽 — 조율자 처분)만이 아니라 「고의로 … 사망하게 한 경우 다른 수익자에 대한 책임을
#   면하지 못한다」→「과실로」(여전히 참)·「고의 여부는 … 기준으로 판단」→「과실 여부는」(말이 꼬임)처럼 고의→과실도 참거짓이 서지 않는 꼴이 남음(법령·판례 눈 확인)
#: 반의어 낱말 바로 뒤에 올 수 있는 글자(「위법성」「적법절차」「유효기간」 같은 다른 낱말을 막음). 낱말별 덧붙임
ANTONYM_NEXT = frozenset("하한함할해이인임으의에을를은는도과와로가,.) ")
ANTONYM_NEXT_EXTRA: Mapping[str, frozenset[str]] = {
    "기속": frozenset("행"), "재량": frozenset("행"),
    "허용": frozenset("되"), "금지": frozenset("되"),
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
    #: ★ EX1b: 발문 꼴(neg·pos)별 겉모양 기준선도 각 surface_max 이하(조율자 처분) — 그 꼴 문항이 이만큼 이상일 때 판정
    "surface_stem_min": 200,
    #: ★ EX1c: 어휘 학습 자(lexical_ruler) 정확도 — 발문 꼴마다 이 이하(조율자 잠정 값 0.35, 사람 보고 — 우연 0.25). 그 꼴 문항이 surface_stem_min 이상일 때 판정
    "lexical_max": 0.35,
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
#: ★ EX1e 둘째: 판례 문항(같은 조 묶음)은 같은 판시를 고쳐 쓴 판결 둘이 한 문항에 들기 쉬움(5-gram ≥ 0.25 가 61 중 18% — data-engineer) → 판례만 낮춤
ITEM_JACCARD_MAX_CASE = 0.25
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

    @cached_property
    def nkey(self) -> str:
        """쓰임 셈 열쇠 — 정규화 글(다른 문서의 같은 글은 같은 문장)."""
        return nz(self.text)


def true_reason(st: str, family: str) -> str | None:
    """§22.4 ②③ + ★ — 참 문장 버림 이름(차례대로) 또는 None. 호·목 조각(item_fragment)은 줄 문맥이 필요해 exam.law_material 이 판정."""
    if not st.endswith("다."):
        return "not_sentence"
    if not EX_LEN_V1[0] <= len(st) <= EX_LEN_V1[1]:
        return "length_out"
    if broken_text(st):
        return "broken_text"
    head = st.lstrip("\"'“‘「『(（[ ")
    # ★ EX1c: 「이 법」·「이 영」(·「이 규칙」)은 둠 — 계약 §22.4 ③ 글자 그대로(발문이 법령 이름을 댐). 판 2 까지는 「이」 한 글자 규칙이 먼저 걸려 빠졌음
    # ★ EX1c: 판결요지 안 「(가)」「(나)」 논증 표지로 시작하는 문장 — 앞 논증의 한 갈래라 혼자 읽히지 않음(판례 눈 확인 「(나) 동산매매의 경우에도 …」)
    if ARGUMENT_MARK.match(head) or ARGUMENT_MARK.match(st):
        return "not_self_contained"
    this_law = THIS_LAW_HEAD.match(head) is not None
    for w in () if this_law else (*EX_ANAPHORA_V1, *EX_ANAPHORA_EX1E):
        # 한 글자 낱말(이·그·위·단)은 뒤가 한글이 아니어야(「이익」「위원회」「단체」를 막음), 두 글자 이상은 조사가 붙어도(「전항의」)
        if head.startswith(w) and (
            len(w) > 1 or len(head) == len(w) or not ("가" <= head[len(w)] <= "힣")
        ):
            return "not_self_contained"
    if REFERS_BACK_END.search(st):
        return "not_self_contained"
    if re.match(r"제\s*\d+\s*항", head) or refers_same_article(st):
        return "not_self_contained"
    # ★ EX1e: 문장 안 자기 지시(본조·위 법조 — 두 갈래) · 판례만 본법·동법·동조 · 조각 머리
    if SELF_REF.search(st) or FRAGMENT_HEAD.match(head) or REASON_END.search(st):
        return "not_self_contained"
    if family == "case" and CASE_SELF_REF.search(st):
        return "not_self_contained"
    if any(w in st for w in EX_CASE_REF_V1) or (
        family == "case" and any(w in st for w in CASE_REF_CASE_ONLY)
    ):
        return "case_ref"
    # ★ EX1b: 판례도 — 판결요지가 인용한 법조문의 목록 머리(「다음 각호의 어느 하나에 해당하는 …」)는 목록 없이 뜻이 빔(독립 자 판례 2 보기)
    if any(nz(w) in nz(st) for w in (*EX_LIST_HEADER_V1, *LIST_HEADER_EX1E)):
        return "list_header"
    # ★ 「구 ○○법」(개정 전 법령) — 지금 법으로는 틀릴 수 있는 참 문장(검수 결함 (가) 예방, 설계 범위 안) · ★ EX1e 「구민법·개정되기 전」 더함
    # ★ EX1e 둘째: 「구민법·구법·종전 판례」는 판례 문장만(법령 형법 제1조 ② 「구법보다 가벼워진 경우」는 현행 조문)
    if (
        CD.OLD_LAW.search(st)
        or OVERRULED.search(st)
        or (family == "case" and OLD_LAW_MORE.search(st))
    ):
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
    return [(s, e) for s, e, _n in holding_items(text)]


def holding_items(text: str) -> list[tuple[int, int, int]]:
    """holding_sentences + 문장이 든 판결요지 항목 번호(★ EX1e — `[n]` 표지의 n, 표지 없는 앞머리는 0)."""
    sec = CD.section_span(text, "판결요지")
    if sec is None:
        return []
    s0, e0 = sec
    seg = text[s0:e0]
    cuts = [0] + [m.start() for m in HOLDING_ITEM.finditer(seg)] + [len(seg)]
    out: list[tuple[int, int, int]] = []
    for a, b in zip(cuts, cuts[1:], strict=False):
        item = seg[a:b]
        m = HOLDING_ITEM.match(item)
        i = m.end() if m else 0
        n = int(item[1 : m.end() - 1]) if m else 0
        pos = i
        for em in SENT_END.finditer(item, i):
            out.append((s0 + a + pos, s0 + a + em.end(), n))
            pos = em.end()
        if item[pos:].strip():
            out.append((s0 + a + pos, s0 + a + len(item), n))
    res = []
    for s, e, n in out:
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
            res.append((s, e, n))
    return res


# ───────────────────────────── ★ EX1e 문맥 판정(참 문장) ─────────────────────────────

#: 판결요지 의견 표지 — 「[다수의견]」·「(반대의견)」·「[대법관 김재형의 별개의견]」·「[다수의견에 대한 보충의견]」·「[반대의견 1]」
OPINION_MARK = re.compile(
    r"[\[(（]\s*(?:대법관[^\[\]()（）]{0,160}?의\s*)?(?P<pre>(?:다수|반대|별개|소수)의견에\s*대한\s*)?"
    r"(?P<kind>다수의견|반대의견|별개의견|소수의견|(?:(?:다수|반대|별개)\s*)?보충의견)(?:\s*\d+)?\s*[\])）]"
)


def minority_spans(text: str) -> list[tuple[int, int]]:
    """판결요지 안 다수의견이 아닌 의견 구간(문서 좌표) — 표지부터 다음 「다수의견」 표지(보충의견 아닌) 또는 판결요지 끝까지.
    항목 표지 `[n]` 가 의견 표지보다 먼저 나오는 꼴(「[1] [다수의견] … [반대의견] … [2] …」 — 의견이 항목 안)이면 다음 항목 표지에서도 끊음.
    의견 표지가 먼저인 꼴(「[다수의견] [1] … [2] … [반대의견] [1] …」)은 항목 표지가 끊지 않음."""
    sec = CD.section_span(text, "판결요지")
    if sec is None:
        return []
    s0, e0 = sec
    ops = list(OPINION_MARK.finditer(text, s0, e0))
    if not ops:
        return []
    items = [m.start() for m in HOLDING_ITEM.finditer(text, s0, e0)]
    nested = bool(items) and items[0] < ops[0].start()
    ev: list[tuple[int, str]] = [
        (m.start(), "maj" if m.group("kind") == "다수의견" and not m.group("pre") else "min")
        for m in ops
    ]
    if nested:
        ev += [(p, "item") for p in items]
    out: list[tuple[int, int]] = []
    cur: int | None = None
    for p, k in sorted(ev):
        if k == "min":
            if cur is None:
                cur = p
        elif cur is not None:
            out.append((cur, p))
            cur = None
    if cur is not None:
        out.append((cur, e0))
    return out


#: 판례 참 문장의 선고 연도 하한 기본값(config trainset.exam.prec_min_year — ★ EX1e 조율자 지시 「예: 1990 이전 제외」).
#: 까닭: 변경 판례 거름(overruled_cases)이 놓치는 변경 — 변경한 판결이 「…판결 등」·「같은 취지의 대법원판결들」로만 적어 사건번호가 없음
#: (82도2112 ← 85도1493 · 82도2119 ← 2019도9756) · 법 개정으로 틀어진 옛 판시(64누51 ← 민사소송법 제40조 · 78누92 ← 질서위반행위규제법 제7조)
PREC_MIN_YEAR_DEFAULT = EXAM_PREC_MIN_YEAR
_DANGI = (4200, 4400)  # 단기 연도(4289 = 1956)


def case_year(src: Mapping[str, Any]) -> int | None:
    """판례 원천 칸 → 선고 연도(선고일자 8 자리 · 단기는 서기로 · 없으면 사건번호의 연도 — 두 자리 = 19xx). 못 읽으면 None."""

    def norm(y: int) -> int | None:
        if _DANGI[0] <= y <= _DANGI[1]:
            y -= 2333
        return y if 1945 <= y <= 2100 else None

    v = "".join(str(src.get("선고일자") or "").split())
    if len(v) == 8 and v.isdigit():
        y = norm(int(v[:4]))
        if y is not None:
            return y
    nos = case_numbers(str(src.get("사건번호") or ""))
    if nos:
        m = re.match(r"\d+", nos[0])
        if m is not None:
            y = int(m.group(0))
            return norm(y + 1900 if y < 100 else y)
    return None


#: 효력 잃은 조문(닫힌 표 — 법령 ID, 조 열쇠, 항(None = 조 전체), 근거). 정제 법령 글에 헌재 결정 주석이 없어(학습 뷰 본문 0 건 ㉠ EX1e)
#: 원천 칸 판정자가 없음 → 도구 안 정적 표(규칙 판과 함께 움직임). 판례 문장도 이 조를 인용하거나 주제로 하면 뺌
EX_VOID_V1: tuple[tuple[str, str, int | None, str, str], ...] = (
    ("001692", "제269조", 1, "형법",
     "헌재 2019. 4. 11. 2017헌바127 헌법불합치(자기낙태) — 개선입법 시한 2020. 12. 31. 지나 2021. 1. 1. 효력 상실"),
    ("001692", "제270조", 1, "형법", "같은 결정 — 제1항 중 「의사」 부분(의사 낙태)"),
    ("000981", "제10조", None, "집회 및 시위에 관한 법률",
     "헌재 2009. 9. 24. 2008헌가25 헌법불합치(해 진 후 옥외집회 — 시한 2010. 6. 30. 지나 효력 상실) · 2014. 3. 27. 2010헌가2 한정위헌(해 진 후 24시까지의 시위)"),
)  # fmt: skip
VOID_KEYS: frozenset[tuple[str, str]] = frozenset((x[0], x[1]) for x in EX_VOID_V1)
#: ★ EX1e 둘째(data-engineer 검증): 조문은 고쳐져 지금 글은 맞으나 그 전 판시가 틀린 경우 — (법령 ID, 조 열쇠, 이날 전 선고 판례 문장 제외, 근거).
#: 형법 제57조 ① 「또는 일부」 — 헌재 2009. 6. 25. 2007헌바25 위헌 → 지금 「그 전부를 산입한다」(「일부 불산입은 법원 재량」 판시 1991~2007 이 참 보기로 남음)
EX_VOID_CASE_BEFORE_V1: tuple[tuple[str, str, int, str], ...] = (
    ("001692", "제57조", 20090625, "헌재 2009. 6. 25. 2007헌바25 위헌(판결선고전 구금일수 일부 산입) — 2014. 12. 30. 개정"),
)  # fmt: skip
#: 법령 본문의 헌재 결정 주석(「[… 헌법재판소 … 위헌·헌법불합치 …]」 — 「개정함·삭제함」 주석은 이미 고쳐진 것이라 밖)
VOID_NOTE = re.compile(
    r"\[[^\[\]\n]{0,300}헌법재판소[^\[\]\n]{0,300}(?:위헌|헌법불합치)[^\[\]\n]{0,300}\]"
)
VOID_NOTE_FIXED = re.compile(r"개정함|삭제함|개정하였|삭제하였")


def _void_cite_re(name: str, art: str) -> re.Pattern[str]:
    law = r"\s*".join(map(re.escape, "".join(name.split())))
    num = re.fullmatch(r"제(\d+)조(?:의(\d+))?", art)
    assert num is not None
    a = rf"제\s*{num.group(1)}\s*조" + (
        rf"\s*의\s*{num.group(2)}" if num.group(2) else r"(?!\s*의\s*\d)"
    )
    return re.compile(rf"(?<![가-힣]){law}\s*(?:\([^()]*\)\s*)?{a}")


VOID_CITE: tuple[re.Pattern[str], ...] = tuple(_void_cite_re(x[3], x[1]) for x in EX_VOID_V1)


def void_law_sentence(law_id: str, art_key: str, para: int | None, body: str) -> bool:
    """법령 문장 — 효력 잃은 조문 표(EX_VOID_V1)의 조·항 · 또는 조 본문에 헌재 결정 주석(고친 주석 밖)."""
    for lid, key, p, _n, _w in EX_VOID_V1:
        if lid == law_id and key == art_key and (p is None or p == para):
            return True
    m = VOID_NOTE.search(body)
    return m is not None and VOID_NOTE_FIXED.search(m.group(0)) is None


def void_case_sentence(st: str, topic: tuple[str, str] | None, decided: int | None = None) -> bool:
    """판례 문장 — 효력 잃은 조문을 인용(「형법 제269조」)하거나 그 조가 문장의 주제 · ★ 조문이 고쳐지기 전 선고된 그 조 주제·인용 판시(decided = 선고일 YYYYMMDD)."""
    if (topic is not None and topic in VOID_KEYS) or any(rx.search(st) for rx in VOID_CITE):
        return True
    for lid, key, before, _w in EX_VOID_CASE_BEFORE_V1:
        if (decided is None or decided < before) and (
            topic == (lid, key) or _VOID_BEFORE_CITE[(lid, key)].search(st)
        ):
            return True
    return False


_VOID_BEFORE_CITE = {(x[0], x[1]): _void_cite_re("형법", x[1]) for x in EX_VOID_CASE_BEFORE_V1}


def case_date(src: Mapping[str, Any]) -> int | None:
    """선고일자 8 자리(단기는 서기로) — 못 읽으면 None."""
    v = "".join(str(src.get("선고일자") or "").split())
    if len(v) == 8 and v.isdigit():
        y = int(v[:4])
        if _DANGI[0] <= y <= _DANGI[1]:
            return int(v) - 23330000
        return int(v) if 1945 <= y <= 2100 else None
    return None


#: ★ EX1e 판례 문장이 인용한 조·항·호가 지금 법령에 없음(삭제·번호 바뀜 — 옛 법 서술. 「형사소송법 제482조 제1항 제1호」 — 2015 개정으로 호가 없어짐, 판정자 A u001)
CITE_FULL = re.compile(
    r"(?P<law>[가-힣]{1,30}(?:법|법률))\s*(?:\([^()]*\)\s*)?제\s*(?P<n>\d+)\s*조(?:\s*의\s*(?P<m>\d+))?"
    r"(?:\s*제\s*(?P<p>\d+)\s*항)?(?:\s*제\s*(?P<h>\d+)\s*호)?"
)
PARA_LINE = re.compile(r"^\s*(?:-\s+)?([①-⑳])\s*(.*)$", re.M)
HO_LINE = re.compile(r"^\s*(?:-\s+)?(\d{1,3})\.\s*(.*)$", re.M)


def stale_citation(st: str, laws_by_name: Mapping[str, LawDoc]) -> str | None:
    """인용(법령 이름이 붙은 「제N조(의M) 제P항 제H호」)이 statute 의 지금 조문에 없으면 그 인용 글(조 없음·삭제·항 번호 > 항 수·호 없음). 법령을 못 찾으면 판정 밖."""
    for m in CITE_FULL.finditer(st):
        ld = laws_by_name.get(compact(m.group("law")))
        if ld is None:
            continue
        key = f"제{int(m.group('n'))}조" + (f"의{int(m.group('m'))}" if m.group("m") else "")
        a = ld.art(key)
        if a is None:
            return m.group(0)
        body = ld.text[a.body[0] : a.body[1]]
        if body.lstrip("- ").startswith("삭제"):
            return m.group(0)
        if m.group("p"):
            paras = {ord(x) - ord("①") + 1: rest for x, rest in PARA_LINE.findall(body)}
            p = int(m.group("p"))
            if (not paras and p > 1) or (
                paras and (p not in paras or paras[p].strip().startswith("삭제"))
            ):
                return m.group(0)
        if m.group("h"):
            hos = {int(x): rest for x, rest in HO_LINE.findall(body)}
            h = int(m.group("h"))
            if h not in hos or hos[h].strip().startswith("삭제"):
                return m.group(0)
    return None


#: 호·목 줄(정제 법령 렌더 「  - 1. …」·「    - 가. …」·「1의2.」)
ITEM_LINE = re.compile(r"^\s*(?:-\s+)?(?:\d{1,3}(?:의\d{1,2})?\.|[가-하]\.)\s")
#: 줄 안에 붙은 호 표지 바로 뒤 문장(「…한다.1. 제목」 렌더 — cptforms.INLINE_ITEM 이 떼고 자름)
INLINE_ITEM_BEFORE = re.compile(
    r"(?<=[가-힣)」.])\d{1,2}\.\s*$"
)  # cptforms.INLINE_ITEM 과 같은 앞 글자
#: 호 안 조건 절(「신청이 이유 없는 것으로 인정할 때: …」 — 첫 어절 「…이」가 조건 절의 주어)
ITEM_COND = re.compile(r"(?:때|경우)(?:에는|:)|:")
ITEM_PENALTY_END = re.compile(r"(?:처한다|부과한다|병과한다|가중처벌한다)\.$")
#: 호 단위여도 혼자 읽히는 정의 문장(「"경찰관"이란 …을 말한다.」)
ITEM_DEFINITION = re.compile(
    r"^[\"“'‘「][^\"”'’」]{1,40}[\"”'’」]\s*(?:이)?(?:란|라\s*함은|라고\s*함은)\s"
)


def item_fragment(text: str, s: CF.Sent) -> bool:
    """★ EX1e 법령 문장이 호·목 조각인가 — 본문(어떤 죄·요건)이 항 머리에 있어 혼자 읽히지 않음(「…인 경우에는 …에 처한다」 ·
    재범 조건이 빠진 도로교통법 제148조의2 ① 3호 — 판정자 A). 계약 §22.4 ① 「자르거나 줄이지 않는다」라 본문을 붙이지 않고 뺌. 정의 문장은 둠."""
    st = text[s.start : s.end]
    if ITEM_DEFINITION.match(st):
        return False
    in_item = ITEM_LINE.match(s.line) is not None or (
        INLINE_ITEM_BEFORE.search(text[max(0, s.start - 6) : s.start]) is not None
    )
    if not in_item:
        return False
    # 벌칙 호(「…한 경우에는 …에 처한다」·「…한 자는 사형 …에 처한다」)는 죄·주체가 항 머리에 있어 언제나 조각.
    # 그 밖의 호는 주제어(명사 + 은·는 — 「근신은 …」「비용은 …」)가 있으면 혼자 읽힘(A 통과 행 눈 확인 — 군인사법 제57조 등)
    if ITEM_PENALTY_END.search(st):
        return True
    # 늦은 가져오기 — exampool 이 이 모듈을 가져옴(주제어 판정 has_topic 한 벌)
    from . import exampool as EP  # noqa: PLC0415

    # ★ EX1e 둘째: 첫 어절이 주어(명사 + 은·는·이·가 — 「청원주는」「경찰공무원이」)면 혼자 읽힘(has_topic 은 「…주는·…세는」을 동사로 봄)
    first = st.split()[0] if st.split() else ""
    if (
        len(first) >= 3
        and (first[-1] in "은는" or (first[-1] in "이가" and not ITEM_COND.search(st)))
        and not first.endswith(("에는", "에서는", "때에는", "경우에는", "로는"))
    ):
        return False
    return not EP.has_topic(st)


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


#: ★ EX1e 판례 문장 단위 주제(ex-item-4) — 판결요지 항목 [n] 의 참조조문 [n] 조 가운데 출제 법령 조(같은 조 = 한 주제)
REF_ITEM_MARK = re.compile(r"\[(\d+)\]")
#: 발문 꼬리표로 뜻이 없는 조 제목(이때 꼬리표 = 「<법령> 제N조」)
GENERIC_TITLES: frozenset[str] = frozenset(
    nz(t) for t in ("정의", "목적", "벌칙", "과태료", "양벌규정", "준용", "적용범위", "다른 법률과의 관계", "권한의 위임", "위임",
                    "공무원 의제", "벌칙 적용에서 공무원 의제", "시행령", "세칙")
)  # fmt: skip
ART_IN_SENT = re.compile(r"제\s*(\d+)\s*조(?:\s*의\s*(\d+))?")
TITLE_SPLIT = re.compile(r"[,，ㆍ·()\s]+")


def title_words(title: str) -> list[str]:
    """조 제목 → 대조 낱말(두 글자 이상 · 끝 「과·와·의」 뗌 — 「업무상의 횡령과 배임」 → 업무상·횡령·배임)."""
    out = []
    for w in TITLE_SPLIT.split(title):
        if len(w) > 2 and w[-1] in "과와의":
            w = w[:-1]
        if len(w) >= 2:
            out.append(w)
    return out


#: 조 제목 낱말 가운데 주제 증거로 치지 않는 흔한 낱말(「범죄의 성립과 처벌」 — 형법 제1조를 죄형법정주의 일반 문장이 다 맞추지 않게)
TITLE_GENERIC: frozenset[str] = frozenset(
    ("범죄", "성립", "처벌", "효력", "경우", "관한", "대한", "특례", "적용", "기간", "절차", "방법", "사항", "대상", "제한", "금지",
     "의무", "기타", "일반", "원칙", "요건", "신청", "처분", "결정", "재판", "변경", "청구", "권리", "책임", "행위", "기준", "범위",
     "등", "등의")
)  # fmt: skip


def topic_score(st: str, ld: LawDoc, art: str) -> int:
    """문장이 그 조를 다루는 정도 — 조 번호를 직접 인용 2 + 조 제목 낱말(흔한 낱말 밖)이 문장에 1.
    ★ EX1e 둘째(data-engineer 검증 — 낱말 하나·앞 두 글자 맞음으로 주제 밖 판시가 통과, 점수 1 보기의 약 7%): 앞 두 글자 맞음 폐기 ·
    쉼표·가운뎃점으로 나열한 제목(「횡령, 배임」·「압수, 수색, 검증」)은 낱말 하나, 그 밖 제목(「해고사유 등의 서면통지」·「재량처분의 취소」)은 흔하지 않은 낱말 모두."""
    sc = 0
    for m in ART_IN_SENT.finditer(st):
        if f"제{int(m.group(1))}조" + (f"의{int(m.group(2))}" if m.group(2) else "") == art:
            sc += 2
            break
    t = ld.title_of.get(art) or ""
    n_st = nz(st)
    ws = [nz(w) for w in title_words(t) if nz(w) not in TITLE_GENERIC]
    if ws:
        listed = bool(re.search(r"[,，ㆍ·]", t))
        hit = [w in n_st for w in ws]
        if any(hit) if listed else all(hit):
            sc += 1
    return sc


def sentence_topics(
    doc: Mapping[str, Any], laws_by_name: Mapping[str, LawDoc], listed: frozenset[str]
) -> dict[tuple[int, int], tuple[str, str, LawDoc, str, int] | None]:
    """판례 → 판결요지 문장 [s, e) 마다 (topic_key = 「법령ID:제N조」, 발문 꼬리표, 법령 문서, 조 열쇠, 맞음 점수) · 못 찾으면 None.
    문장의 항목 n 이 참조조문에도 [n] 으로 있으면 그 항목의 조만, 참조조문에 항목 표지가 없거나 판결요지 항목이 0 이면 모든 조.
    후보 조가 여럿이면 topic_score 가 큰 조(같으면 참조조문 차례 앞)."""
    text = str(doc.get("text") or "")
    sec = CD.section_span(text, "참조조문")
    if sec is None:
        return {}
    marks = [(m.start(), int(m.group(1))) for m in REF_ITEM_MARK.finditer(text, *sec)]
    ments: list[tuple[int, LawDoc, str]] = []
    for ms, _me, name, art in CD.ref_mentions(text, *sec):
        ld = laws_by_name.get(compact(name))
        a_ = ld.art(art) if ld is not None and ld.law_id in listed else None
        if a_ is None or ld.text[a_.body[0] : a_.body[1]].lstrip("- ").startswith("삭제"):
            continue  # ★ EX1e 둘째: 삭제된 조(간통 제241조 등)는 주제가 아님
        item = 0
        for p, n in marks:
            if p <= ms:
                item = n
        ments.append((item, ld, art))
    out: dict[tuple[int, int], tuple[str, str, LawDoc, str, int] | None] = {}
    for s, e, n in holding_items(text):
        pool = [(ld, a) for it, ld, a in ments if not marks or n == 0 or it == n]
        seen: set[tuple[str, str]] = set()
        cands = []
        for ld, a in pool:
            if (ld.law_id, a) not in seen:
                seen.add((ld.law_id, a))
                cands.append((ld, a))
        if not cands:
            out[(s, e)] = None
            continue
        st = text[s:e]
        scores = [topic_score(st, ld, a) for ld, a in cands]
        i = max(range(len(cands)), key=lambda j: (scores[j], -j))
        ld, a = cands[i]
        t = ld.title_of.get(a)
        tt = t if t and nz(t) not in GENERIC_TITLES else f"{ld.name} {a}"
        out[(s, e)] = (f"{ld.law_id}:{a}", tt, ld, a, scores[i])
    return out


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
    #: ★ EX1c: 원천 run 의 참 문장 후보에서 주어 자리로 나온 기관 이름 셈(바꿀 이름을 이 빈도에 비례해 고름 — 참에 안 나오는 이름 금지)
    agent_freq: Mapping[str, int] = field(default_factory=dict)
    #: ★ EX1e: 법령 이름(공백 뺌) → 조 열쇠 → 현행 조 제목(판례 run 의 statute) · 문장에 법령 이름 없이 「제N조」만 있을 때 쓸 법령(문서 주제 법령)
    art_titles: Mapping[str, Mapping[str, str | None]] = field(default_factory=dict)
    default_law: str = ""
    #: ★ EX2 C3: 같은 문서 원문의 호·목 줄과 항 단위 글(정규화 — 바꾼 문장 전체가 이와 같으면 버림, 법령만)
    unit_pool: frozenset[str] = frozenset()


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


def edit_value(o: Origin, text: str, ec: EditCtx, seed: int, hits: Any = None) -> Edit | str:
    vals = CF.values_in(text, o.start, o.end)
    if not vals:
        return "no_value_site"
    split = False
    incoherent = False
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
            e = Edit("value", (v.start, v.end), v.text, t)
            rid = cohere_rule(e, o, text, ec)
            if rid is not None:  # ★ EX2 한 문장 안 모순 — 다음 후보
                _hit(hits, rid)
                incoherent = True
                continue
            return e
    if incoherent:
        return COHERE_DROP
    return "split_number" if split else "no_value_site"


def edit_modal(o: Origin, text: str, ec: EditCtx, seed: int, hits: Any = None) -> Edit | str:
    st = text[o.start : o.end]
    if o.unit_key is None and (MODAL_CASE_SKIP.search(st) or MODAL_CASE_FRAME.search(st)):
        return "no_modal_site"
    if o.unit_key is None and (not st.endswith("할 수 있다.") or MODAL_CASE_POSSIBLE.search(st)):
        return "no_modal_site"
    if MODAL_DISCOURSE.search(st) or MODAL_EFFORT.search(st):
        return "no_modal_site"
    for a, b in EX_MODAL_V1:
        if st.endswith(a + "."):
            at0 = o.end - 1 - len(a)
            if "다만" in st[last_clause_start(st) :]:
                return "modal_proviso"
            e = Edit("modal", (at0, o.end - 1), a, b)
            # ★ EX3 양태 바꿈 틀(M1~M3 — 법령 문장만): 바꿀 자리가 문장 끝 술어 하나라 걸리면 보기 포기
            rid = cohere_rule(e, o, text, ec)
            if rid is not None:
                _hit(hits, rid)
                return COHERE_DROP
            return e
    return "no_modal_site"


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


def subject_names(st: str) -> list[str]:
    """★ EX1c 문장에 주어 자리로 나온 기관 이름(edit_agent 가 바꿀 수 있는 자리와 같은 판정 — 「검사」 맥락 · 공동 권한 빼기)."""
    out = []
    for m in AGENT_RE.finditer(st):
        name = m.group("name")
        if name == "검사" and not PROSECUTOR_CONTEXT.search(st):
            continue
        if JOINT_BEFORE.search(st[: m.start()]):
            continue
        out.append(name)
    return out


def edit_agent(o: Origin, text: str, ec: EditCtx, seed: int, hits: Any = None) -> Edit | str:
    st = text[o.start : o.end]
    # ★ EX1b: 부정 진술(「법원이 … 판단을 할 수 없다」·「위법은 없다」·「기속되는 것은 아니다」)의 주체를 바꾸면 다른 주체도 그렇지 않아 참이 남음(판례 눈 확인 20 중 4)
    if neg_count(st) > 0:
        return "negated"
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
    rare = False
    incoherent = False
    for m in sorted(sites, key=lambda m: sha(f"exas:{seed}:{o.key}:{m.start()}")):
        name = m.group("name")
        a0, a1 = o.start + m.start(), o.start + m.end()
        # ★ EX2 A4 합성 직명 — 그 자리 포기(다른 자리는 그대로 봄)
        rid = cohere_rule(Edit("agent", (a0, a1), m.group(0), m.group(0)), o, text, ec, "site")
        if rid is not None:
            _hit(hits, rid)
            incoherent = True
            continue
        scope_names = [[n for g in sc for n in EX_AGENTS_V1[g]] for sc in AGENT_SCOPES]
        alts = [
            n
            for g in scope_names
            if name in g
            for n in g
            if n != name
            and not (name in COURT_SIDE and n in COURT_SIDE)
            and frozenset((name, n)) not in AGENT_SUPERSET
        ]
        # ★ EX1c: 바꿀 이름 = 참 문장 후보의 주어 빈도에 비례(가중 해시 — 결정적). 참 문장에 주어로 안 나오는 이름은 거짓 보기에만 나와
        # 그 낱말 하나로 정답이 드러남(data-engineer 어휘 자: 사법경찰리 49/49 · 검찰총장 53/56 거짓) — 쓰지 않음(rare_target)
        cand = [n for n in dict.fromkeys(alts) if ec.agent_freq.get(n, 0) >= AGENT_MIN_TRUE]
        rare = rare or len(cand) < len(set(alts))
        for n in sorted(
            cand,
            key=lambda n: _weighted_key(f"exa:{seed}:{o.key}:{m.start()}:{n}", ec.agent_freq[n]),
        ):
            if n in scope_subj:
                continue
            e = Edit("agent", (a0, a1), m.group(0), n + _particle(n, m.group("p")))
            rid = cohere_rule(e, o, text, ec)
            if rid is not None:  # ★ EX2 한 문장 안 모순 — 다음 후보
                _hit(hits, rid)
                incoherent = True
                continue
            return e
    if incoherent:
        return COHERE_DROP
    return "rare_target" if rare else "edit_true_elsewhere"


#: ★ EX1c: 바꿀 이름이 참 문장 후보에 주어로 이만큼 이상 나와야 함
AGENT_MIN_TRUE = 1


def _weighted_key(s: str, w: int) -> float:
    """가중 해시 순(Efraimidis–Spirakis): −ln(u)/w — 작은 쪽이 앞. 같은 글·같은 무게면 같은 값(결정적)."""
    u = (int(sha(s)[:13], 16) + 1) / float(16**13 + 1)
    return -math.log(u) / w


_ANT = {a: b for x, y in EX_ANTONYMS_V1 for a, b in ((x, y), (y, x))}
ANT_RE = re.compile(
    r"(?<![가-힣])(?P<w>" + "|".join(sorted(_ANT, key=lambda w: (-len(w), w))) + r")"
)


#: ★ EX1b 반의어 낱말 꼴 조건(판례 눈 확인 — 말이 안 되는 바꿈이 겉 단서이자 결함): 기속·재량은 「…행위」 앞에서만(「법원을 기속하는」→「재량하는」),
#: 적법·위법은 서술 꼴(「…하다·하여·하므로·하지·함·해」)만(「위법이 있다」→「적법이 있다」·꾸밈 꼴 「적법한 권한」→「위법한 권한」은 말이 꼬임),
#: 유효·무효는 꼴 짝 표로만(「유효한」↔「무효인」), 허용·금지는 꾸밈 꼴(「허용되는 요건」·「금지하는 기간」)과 굳은 말(「허용되는 범위」)을 둠
ANT_NEXT_ONLY: Mapping[str, str] = {
    # ★ 포함·제외·허용·금지는 바로 뒤가 풀이말 꼴·조사일 때만(「재병역판정검사 제외 대상」·「수수 금지 금품등」 같은 이름씨 묶음은 바꾸면 말이 안 됨 — 법령 눈 확인)
    "포함": "하한할함해되시을이의",
    "제외": "하한할함해되시를가의",
    "허용": "하한할함해되을이의",
    "금지": "하한할함해되를가의",
    "기속": "행",
    "재량": "행",
    "적법": "하함해",
    "위법": "하함해",
}
ANT_FORMS: Mapping[str, tuple[tuple[str, str], ...]] = {
    "유효": (
        ("하므로", "이므로"),
        ("하다", "이다"),
        ("하고", "이고"),
        ("하며", "이며"),
        ("한", "인"),
        ("함", "임"),
    ),
    "무효": (
        ("이므로", "하므로"),
        ("이다", "하다"),
        ("이고", "하고"),
        ("이며", "하며"),
        ("인", "한"),
        ("임", "함"),
    ),
}
ANT_FIXED_AFTER: Mapping[str, re.Pattern[str]] = {
    "허용": re.compile(
        r"\s*(?:(?:되는|된|될|하는|한)?\s*(?:범위|한도|한계)|(?:되는|하는|된|한)\s)"
    ),
    "금지": re.compile(r"(?:되는|하는|된|한)\s"),
    # ★ 이유·주장을 말하는 딸린 절(「위법하다는 이유로 취소를 구하는 것은 …」)은 바꿔도 결론이 그대로라 참거짓이 갈리지 않음(판례 눈 확인)
    # ★ 어찌 꼴(「위법하게 위배하였다」→「적법하게 위배」)도 말이 꼬임
    "적법": re.compile(r"하다는\s*(?:이유|점|취지|사유|주장)|하게"),
    "위법": re.compile(r"하다는\s*(?:이유|점|취지|사유|주장)|하게"),
    # ★ 부정된 포함·제외(「항소이유서에 포함되어 있지 아니한 경우에도」→「제외되어 있지 아니한」)는 양보 맥락에서 참이 남음(법령 눈 확인)
    "포함": re.compile(r"(?:되|하|시)[^.,]{0,8}(?:아니|않|없)"),
    "제외": re.compile(r"(?:되|하|시)[^.,]{0,8}(?:아니|않|없)"),
}
ANT_CASE_TAIL_MAX = 14
#: ★ EX1c 「…도 (이를) 포함」·「모두 포함」 · 「…뿐(만) 아니라」 문장
INCLUSIVE_BEFORE = re.compile(r"(?:[가-힣]도|모두)\s+(?:이를\s+)?$")
ALSO_NOT_ONLY = re.compile(r"뿐\s*(?:만)?\s*(?:이)?\s*아니라")
ANT_IDIOM_AFTER = re.compile(r"하고는|\s*(?:또는|및|이나|나)\s|[ㆍ·]")
ANT_COORD_BEFORE = re.compile(r"(?:또는|및|이나|ㆍ|·)\s*$")


#: 받침에 따라 갈리는 조사 — (받침 없을 때, 있을 때). 「이」 뒤가 「다·라·고·며·므·나」(서술격)면 조사가 아님
PARTICLE_AFTER = re.compile(r"(?P<p>으로|은|는|을|를|과|와|로|이|가)(?![다라고며므나])")
PARTICLE_SWAP = {
    "은": ("는", "은"), "는": ("는", "은"), "을": ("를", "을"), "를": ("를", "을"), "과": ("와", "과"), "와": ("와", "과"),
    "이": ("가", "이"), "가": ("가", "이"), "으로": ("로", "으로"), "로": ("로", "으로"),
}  # fmt: skip


def edit_antonym(o: Origin, text: str, ec: EditCtx, seed: int, hits: Any = None) -> Edit | str:
    e = _edit_antonym(o, text, ec, seed)
    if isinstance(e, Edit):
        rid = cohere_rule(e, o, text, ec)
        if rid is not None:  # ★ EX2 한 문장 안 모순 — 후보가 하나뿐인 꼴: 보기 포기
            _hit(hits, rid)
            return COHERE_DROP
    return e


def _edit_antonym(o: Origin, text: str, ec: EditCtx, seed: int) -> Edit | str:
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
        if w in ANT_NEXT_ONLY and (not nxt or nxt not in ANT_NEXT_ONLY[w]):
            continue
        if w in ANT_FORMS and not any(st.startswith(a, m.end()) for a, _b in ANT_FORMS[w]):
            continue
        if w in ANT_FIXED_AFTER and ANT_FIXED_AFTER[w].match(st, m.end()):
            continue
        hits.append(m)
    if not hits:
        return "no_polarity_site"
    if len(hits) > 1:
        return "polarity_ambiguous"
    m = hits[0]
    w = m.group("w")
    to = _ANT[w]
    # ★ EX1b 판례: 바꾼 낱말이 문장 끝 술어 안에 있을 때만(바꾼 자리 뒤 글 ≤ ANT_CASE_TAIL_MAX) — 가정·이중 부정·딸린 절 안의 반의어
    # (「…주식수를 제외하면 의결정족수에 미달하여 … 주장은」·「허용되지 않는 선거운동이어야만 하는 것은 아니다」)는 바꿔도 결론이 그대로(판례 눈 확인 20 중 3~4)
    if o.unit_key is None:
        tail = len(st) - (
            m.end()
            + next((len(a) for a, _b in ANT_FORMS.get(w, ()) if st.startswith(a, m.end())), 0)
        )
        if tail > ANT_CASE_TAIL_MAX:
            return "no_polarity_site"
    # ★ 짝의 다른 쪽이 이미 문장에 있음(「무효 또는 … 유효」 꼴) — 실데이터 법령 시트 표본
    if to in st:
        return "polarity_ambiguous"
    # ★ EX1c 판례 눈 확인: 「…뿐만 아니라 …도 포함한다」·「…경우도 포함한다」·「모두 포함한다」를 「제외」로 바꾸면 말이 꼬여(「…도 제외한다」)
    # 법이 아니라 문장 모양으로 거짓이 드러남(20 중 4) — 포함·제외는 그런 꼴이면 바꾸지 않음
    if w in ("포함", "제외") and (
        INCLUSIVE_BEFORE.search(st[max(0, m.start() - 12) : m.start()]) or ALSO_NOT_ONLY.search(st)
    ):
        return "polarity_ambiguous"
    end = o.start + m.end()
    if w in ANT_FORMS:  # 꼴 짝 표 — 낱말 + 꼴 한 구간
        a, b = next((a, b) for a, b in ANT_FORMS[w] if st.startswith(a, m.end()))
        return Edit("antonym", (o.start + m.start(), end + len(a)), w + a, to + b)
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


def edit_neg_drop(o: Origin, text: str, ec: EditCtx, seed: int, hits: Any = None) -> Edit | str:
    st = text[o.start : o.end]
    for rx, to in EX_NEG_DROP_V1:
        m = rx.search(st)
        if m is None:
            continue
        if rx.pattern.startswith("[가-힣]") and not jong_rieul(st[m.start()]):
            continue
        if neg_count(st[last_clause_start(st) :]) != 1:
            return "polarity_ambiguous"
        e = Edit(
            "neg_drop", (o.start + m.start("site"), o.start + m.end("site")), m.group("site"), to
        )
        rid = cohere_rule(e, o, text, ec)
        if rid is not None:  # ★ EX2 한 문장 안 모순 — 부정 자리가 하나뿐: 보기 포기
            _hit(hits, rid)
            return COHERE_DROP
        return e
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


def edit_penalty(o: Origin, text: str, ec: EditCtx, seed: int, hits: Any = None) -> Edit | str:
    st = text[o.start : o.end]
    got = penalty_of(st)
    if got is None:
        return "no_penalty_site"
    i, pen = got
    # ★ EX2 P0 벌칙 구 잘림(「6개월 이하의 징역 또는 [1년 이상 …의 징역]」) — 형 나열 전체로 다시 잡을 수 있으면 다시 잡고, 아니면 그 문장 벌칙 자리 포기
    if o.unit_key is not None and "P0" in EX_COHERE_V1 and penalty_cut(st, i):
        j = penalty_full(st, i)
        if j is None:
            _hit(hits, "P0")
            return COHERE_DROP
        i, pen = j, st[j : -len(PENALTY_END)]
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
    for p in alts:
        e = Edit("penalty_swap", (o.start + i, o.start + i + len(pen)), pen, p)
        rid = cohere_rule(e, o, text, ec)
        if rid is None:
            return e
        _hit(hits, rid)  # ★ EX2 한 문장 안 모순 — 다음 후보
    return COHERE_DROP


#: ★ EX1c: 죄명 바꾸기 후보 수(빈도가 가까운 차례) — 문항을 지을 때 「문항 안 다른 보기에 나오는 죄명」인 것만 씀(exam._Assembler)
CHARGE_ALTS = 40

#: ★ EX1d(사람 결정 D2-0700 ③): 법리가 같은 죄 짝 막는 표 `EX_CHARGE_FAMILY_V1` — 무리 이름 → (근거, 죄명들).
#: 원래 죄명과 바꿀 죄명이 한 무리라도 함께 들면 그 짝은 쓰지 않음(바꾼 문장이 사실상 참으로 남음 — EX1c 눈 확인 2/20:
#: 「사기 → 업무상횡령(특경법 이득액)」·「주거침입 → 건조물침입」). 무리 = 같은 조(같은 구성요건의 객체·행위 갈래) ·
#: 기본죄와 그 가중·감경·결과적 가중 유형 · 결합범과 그 구성 죄 · 같은 정의 낱말(「위계」·「공연성」)을 나누는 죄.
#: 미수·교사·방조·예비·음모 꼬리는 떼고 봄(`charge_core`). 법이 나누는 다른 구성요건(횡령↔배임 · 위조↔변조 ·
#: 폭행↔상해 · 강간↔강제추행 · 사기↔공갈 · 뇌물수수↔뇌물공여)은 시험이 묻는 구별이라 막지 않음.
#: 「등」으로 끝나는 사건명 조각·「동행사」(「사문서위조, 동행사」의 「같은 문서 행사」 — 죄명이 아님)는 바꿀 죄명으로 쓰지 않음.
EX_CHARGE_FAMILY_V1: Mapping[str, tuple[str, tuple[str, ...]]] = {
    "침입": ("형법 제36장 주거침입의 죄 제319~322조 — 주거·건조물·방실은 제319조 한 구성요건의 객체 갈래",
             ("주거침입", "건조물침입", "방실침입", "퇴거불응", "특수주거침입", "야간주거침입", "주거수색", "신체수색",
              "야간주거침입절도", "야간건조물침입절도", "상습야간주거침입절도")),
    "절도": ("형법 제38장 제329~332조·제342조 — 절도와 그 가중(특수·상습·야간주거침입), 군형법 제75조 군용물절도",
             ("절도", "특수절도", "상습절도", "상습특수절도", "야간주거침입절도", "야간건조물침입절도", "상습야간주거침입절도",
              "군용물절도", "자동차등불법사용", "준강도")),
    "강도": ("형법 제38장 제333~342조 — 강도와 그 가중·결합범(준강도는 절도가 주체 — 제335조)",
             ("강도", "특수강도", "준강도", "인질강도", "강도상해", "강도치상", "강도살인", "강도치사", "강도강간",
              "해상강도", "상습강도")),
    "횡령": ("형법 제355조 제1항·제356조 — 횡령과 업무상 가중, 군형법 제75조 군용물횡령",
             ("횡령", "업무상횡령", "업무횡령", "군용물횡령")),
    "배임": ("형법 제355조 제2항·제356조 — 배임과 업무상 가중", ("배임", "업무상배임")),
    "배임수증재": ("형법 제357조 — 같은 조의 수재·증재", ("배임수재", "배임증재")),
    "사기": ("형법 제39장 제347~348조의2·제351조 — 사기와 그 변형·상습", ("사기", "컴퓨터등사용사기", "준사기", "상습사기", "편의시설부정이용")),
    "공갈": ("형법 제350조·제350조의2", ("공갈", "특수공갈")),
    "장물": ("형법 제41장 제362·364조 — 취득·양도·운반·보관·알선은 한 구성요건의 행위 갈래",
             ("장물취득", "장물양도", "장물운반", "장물보관", "장물알선", "업무상과실장물취득")),
    "손괴": ("형법 제42장 제366·369조 — 재물·문서 손괴·은닉은 한 구성요건", ("재물손괴", "문서손괴", "특수재물손괴", "재물은닉")),
    "명예": ("형법 제33장 명예에 관한 죄 제307~312조, 군형법 제64조 — 공연성·특정성 법리를 나눔",
             ("명예훼손", "출판물에의한명예훼손", "사자명예훼손", "모욕", "상관모욕", "상관명예훼손")),
    "위계방해": ("형법 제34장 제313~315조·제137조 — 「위계·위력」 정의를 나눔",
                 ("신용훼손", "업무방해", "컴퓨터등장애업무방해", "경매방해", "입찰방해", "위계공무집행방해")),
    "공무집행방해": ("형법 제8장 제136·137·144조 — 공무집행방해와 그 가중·결과적 가중",
                     ("공무집행방해", "특수공무집행방해", "특수공무집행방해치상", "특수공무집행방해치사", "위계공무집행방해")),
    "공무상표시": ("형법 제140조 — 같은 죄의 두 이름", ("공무상표시무효", "공무상비밀표시무효")),
    "공용물": ("형법 제141조 — 공용서류·물건의 손상·은닉·무효", ("공용서류손상", "공용서류은닉", "공용서류무효", "공용물건손상", "특수공용물건손상")),
    "수뢰": ("형법 제7장 제129~132조 — 수뢰와 그 변형·가중(수뢰 = 뇌물수수)",
             ("수뢰", "뇌물수수", "뇌물요구", "뇌물약속", "사전수뢰", "제3자뇌물제공", "수뢰후부정처사", "부정처사후수뢰",
              "가중뇌물수수", "알선수뢰", "알선뇌물수수")),
    "증뢰": ("형법 제133조 — 뇌물공여·약속·공여의사표시", ("뇌물공여", "뇌물공여의사표시", "뇌물공여약속", "알선뇌물공여")),
    "직권남용": ("형법 제123조 — 같은 죄의 두 이름", ("직권남용", "직권남용권리행사방해")),
    "공문서부정행사": ("형법 제230조 — 같은 죄의 두 이름", ("공문서부정행사", "공문서부정사용")),
    "불실기재": ("형법 제228조 — 공정증서원본·전자기록·여권의 불실기재와 그 행사(「부실」·「불실」 같은 말)",
                 ("공정증서원본불실기재", "공정증서원본부실기재", "공전자기록등불실기재", "불실기재공정증서원본행사",
                  "부실기재공정증서원본행사", "불실기재공전자기록등행사", "불실기재여권행사")),
    "위증": ("형법 제16장 제152~154조 — 위증·모해위증·허위감정(위증 준용)", ("위증", "모해위증", "허위감정")),
    "증거인멸": ("형법 제155조 — 증거의 인멸·은닉·위조·변조는 한 구성요건의 행위 갈래", ("증거인멸", "증거은닉", "증거위조", "증거변조")),
    "범인은닉": ("형법 제151조 — 은닉·도피는 한 구성요건", ("범인은닉", "범인도피")),
    "살인": ("형법 제24장 제250~256조, 군형법 제53조 — 살인과 그 가중·감경 유형 · 결합범 강도살인",
             ("살인", "존속살해", "존속살인", "영아살해", "촉탁살인", "승낙살인", "위계살인", "상관살해", "강도살인", "강간살인")),
    "상해": ("형법 제25장 제257~259조 — 상해와 그 가중·결과적 가중 · 고의 결합범 강도상해·강간상해",
             ("상해", "존속상해", "중상해", "특수상해", "상해치사", "강도상해", "강간상해")),
    "폭행": ("형법 제25장 제260~262조 — 폭행과 그 가중·결과적 가중",
             ("폭행", "존속폭행", "특수폭행", "상습폭행", "폭행치상", "폭행치사", "특수폭행치상")),
    "과실치사상": ("형법 제26장 제266~268조 — 주의의무 법리가 같고 결과(사망·상해)만 다름",
                   ("과실치사", "과실치상", "업무상과실치사", "업무상과실치상", "업무상과실치사상", "중과실치사", "중과실치상")),
    "유기": ("형법 제28장 제271~275조", ("유기", "존속유기", "중유기", "유기치사", "유기치상")),
    "체포감금": ("형법 제29장 제276~281조", ("체포", "감금", "체포감금", "중감금", "특수감금", "감금치상", "감금치사")),
    "협박": ("형법 제30장 제283~286조, 군형법 제49조", ("협박", "존속협박", "특수협박", "상습협박", "상관협박")),
    "약취유인": ("형법 제31장 제287~296조", ("미성년자약취", "미성년자유인", "간음유인", "영리약취", "영리유인")),
    "강간": ("형법 제32장 제297·299~301조·제305조 — 강간과 그 변형·결과적 가중·의제 · 결합범 강도강간",
             ("강간", "유사강간", "준강간", "강간상해", "강간치상", "강간치사", "강간살인", "특수강간", "준강간치상",
              "미성년자의제강간", "미성년자의제유사강간", "미성년자의제강간치상", "강도강간")),
    "강제추행": ("형법 제32장 제298~301조·제305조, 군형법 제92조의3·제92조의6 — 강제추행과 그 변형·결과적 가중·의제",
                 ("강제추행", "준강제추행", "강제추행치상", "강제추행치사", "미성년자의제강제추행", "미성년자의제강제추행치상",
                  "군인등강제추행", "추행")),
    "도박": ("형법 제23장 제246·247조", ("도박", "상습도박", "도박개장", "도박공간개설")),
    "방화": ("형법 제13장 제164~169조", ("방화", "현주건조물방화", "공용건조물방화", "일반건조물방화", "일반물건방화")),
    "실화": ("형법 제170·171조", ("실화", "업무상실화", "중실화")),
    "교통방해": ("형법 제15장 제185~189조", ("일반교통방해", "업무상과실일반교통방해", "기차등교통방해")),
    "사체": ("형법 제161조 — 사체 등의 손괴·유기·은닉·영득은 한 구성요건", ("사체유기", "사체은닉", "사체손괴", "사체영득")),
    "범죄단체": ("형법 제114조 — 조직·가입·활동", ("범죄단체조직", "범죄단체가입", "범죄단체활동")),
}  # fmt: skip
#: ★ EX1d: 문장 글에 따라 묶는 무리 — 정규식이 그 문장에 맞으면 그 죄명들 사이 바꾸기도 막음(죄명 목록 None = 그 문장에선 모든 짝)
#: (특경법 제3조는 사기·공갈·횡령·배임의 이득액으로 같이 가중 — 이득액 법리 문장에서는 서로 바꿔도 참)
EX_CHARGE_CONTEXT_V1: tuple[tuple[str, re.Pattern[str], tuple[str, ...] | None], ...] = (
    (
        "특정경제범죄 가중처벌 등에 관한 법률 제3조 — 형법 제347·347조의2·350·350조의2·351·355·356조의 이득액 가중",
        re.compile(r"이득액|특정경제범죄|특경법"),
        ("사기", "컴퓨터등사용사기", "상습사기", "공갈", "특수공갈", "횡령", "업무상횡령", "업무횡령", "배임", "업무상배임"),
    ),
    (
        "「위계·위력」 문장 — 형법 제136·137·314·315조가 정의를 나눔",
        re.compile(r"위계|위력"),
        ("공무집행방해", "특수공무집행방해", "위계공무집행방해", "업무방해", "입찰방해", "경매방해"),
    ),
    (
        "「행사할 목적」 문장 — 형법 제19~21장 위조·변조·허위작성 죄는 모두 같은 목적범(행사할 목적) 법리",
        re.compile(r"행사(?:의|할|하려는|하기\s*위한)\s*목적"),
        ("공문서위조", "공문서변조", "허위공문서작성", "공전자기록등위작", "사문서위조", "사문서변조", "자격모용사문서작성",
         "사전자기록등위작", "허위진단서작성", "유가증권위조", "유가증권변조", "허위유가증권작성", "공기호위조", "인장위조",
         "사인위조", "사서명위조", "공정증서원본불실기재", "공정증서원본부실기재", "공전자기록등불실기재"),
    ),
    (
        "「적법(성)」 문장 — 형법 제8장 공무방해에 관한 죄는 공무의 적법성 법리를 나눔",
        re.compile(r"적법"),
        ("공무집행방해", "특수공무집행방해", "특수공무집행방해치상", "특수공무집행방해치사", "위계공무집행방해",
         "공무상표시무효", "공무상비밀표시무효", "공용서류손상", "공용서류은닉", "공용서류무효", "공용물건손상", "특수공용물건손상"),
    ),
    (
        "「보호법익」 문장 — 재산죄·개인적 법익 죄 여럿이 같은 보호법익(소유권·재산·명예 …)을 나누어 죄명만 바꾼 진술이 참일 수 있음 → 모든 짝",
        re.compile(r"보호법익"),
        None,
    ),
    # ★ EX1d(data-engineer 전수 검증 — 표 밖 사실상 참 6/276 이 모두 짝 종류가 아니라 문장 유형에서 나옴)
    (
        "총론 법리 문장 — 부작위범·공범·미수·죄수·경합 법리는 죄명과 무관하게 같음 → 모든 짝",
        re.compile(r"부작위|공동정범|공모|공범|교사범|방조범|미수범|죄수|포괄일죄|경합"),
        None,
    ),
    (
        "영득의사·객체 문장 — 불법영득의사·「…죄의 객체」(재물·문서) 정의는 여러 죄가 나눔 → 모든 짝",
        re.compile(r"영득|객체"),
        None,
    ),
    (
        "상해 정의 문장 — 「건강상태·생리적 기능」은 상해·치상 죄 모두의 정의 → 모든 짝",
        re.compile(r"건강상태|생리적\s*기능"),
        None,
    ),
    (
        "판시 서술 문장 — 「대법원은 … 판시하여 왔다」는 죄명을 바꿔도 사실 서술로 참일 수 있음 → 모든 짝",
        re.compile(r"대법원은|판시"),
        None,
    ),
)  # fmt: skip
#: 미수·교사·방조·예비·음모 꼬리(무리 대조 전에 뗌)
CHARGE_TAILS = ("미수", "교사", "방조", "예비", "음모")
_CHARGE_FAM: dict[str, frozenset[str]] = {}
for _fk, (_why, _ns) in EX_CHARGE_FAMILY_V1.items():
    for _n in _ns:
        _CHARGE_FAM[_n] = _CHARGE_FAM.get(_n, frozenset()) | {_fk}


def charge_core(n: str) -> str:
    """미수·교사·방조·예비·음모 꼬리를 뗀 죄명(여러 겹이면 모두 — 「강도살인미수」 → 「강도살인」)."""
    while True:
        for t in CHARGE_TAILS:
            if n.endswith(t) and len(n) - len(t) >= 2:
                n = n[: -len(t)]
                break
        else:
            return n


def charge_not_name(n: str) -> bool:
    """바꿀 죄명으로 쓰지 않는 사건명 조각 — 「…등」(「절도등」·「공문서위조등」)·「동행사」."""
    return n == "동행사" or n.endswith("등")


def charge_same_doctrine(a: str, b: str, sentence: str) -> bool:
    """★ EX1d 원래 죄명 a 와 바꿀 죄명 b 가 법리가 같은 짝인가(`EX_CHARGE_FAMILY_V1` 한 무리 · 문장에 맞는 `EX_CHARGE_CONTEXT_V1` 무리)."""
    ca, cb = charge_core(a), charge_core(b)
    if ca == cb or _CHARGE_FAM.get(ca, frozenset()) & _CHARGE_FAM.get(cb, frozenset()):
        return True
    return any(
        (ns is None or (ca in ns and cb in ns)) and rx.search(sentence) is not None
        for _w, rx, ns in EX_CHARGE_CONTEXT_V1
    )


#: 문장 안 조 인용(「형법 제324조」·「형법 324조」·「제324조」 — 법령 이름 없으면 EditCtx.default_law)
ART_CITE = re.compile(
    r"(?:(?P<law>[가-힣]{1,30}(?:법|법률))\s*(?:제\s*)?|(?<![가-힣\d])제\s*)(?P<n>\d+)\s*조(?:\s*의\s*(?P<m>\d+))?"
)


def cited_titles(st: str, ec: EditCtx) -> list[str]:
    """문장이 인용한 조들의 현행 제목(statute 에 있는 것만)."""
    out = []
    for m in ART_CITE.finditer(st):
        law = compact(m.group("law")) if m.group("law") else ec.default_law
        key = f"제{int(m.group('n'))}조" + (f"의{int(m.group('m'))}" if m.group("m") else "")
        t = (ec.art_titles.get(law) or {}).get(key)
        if t:
            out.append(t)
    return out


def charge_is_current(name: str, titles: Sequence[str]) -> bool:
    """바꿀 죄명이 인용 조의 현행 제목 낱말을 담거나 그 안에 듦(「강요」 ↔ 제324조(강요) · 「특수강요」 ↔ 강요)."""
    c = nz(charge_core(name))
    for t in titles:
        for w in title_words(t):
            w = nz(w)
            if w in c or c in w:
                return True
    return False


def edit_charge(o: Origin, text: str, ec: EditCtx, seed: int) -> list[Edit] | str:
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
    if charge_not_name(ans):
        return "no_charge_site"
    ok = [
        n
        for n in cp.names
        if n in ec.topic_charges
        and n != ans
        and n not in ans
        and ans not in n
        and n not in ec.doc_text
        and not charge_not_name(n)
    ]
    if not ok:
        return "too_few_options"
    # ★ EX1d(D2-0700 ③): 법리가 같은 짝은 뺌 — 남는 후보가 없으면 same_doctrine
    ok = [n for n in ok if not charge_same_doctrine(ans, n, st)]
    if not ok:
        return "same_doctrine"
    # ★ EX1e: 바꿀 죄명이 문장이 인용한 조의 현행 죄명(조 제목)이면 뺌 — 원문이 옛 죄명을 쓴 「형법 제324조의 … 권리행사방해죄」 → 「강요죄」는 지금 법으로 참(판정자 A u143)
    titles = cited_titles(st, ec)
    ok = [n for n in ok if not charge_is_current(n, titles)]
    if not ok:
        return "current_name"
    # ★ EX1e 둘째: 바꾼 뒤 앞 낱말과 겹침(「업무상 횡령죄」 → 「업무상 업무상횡령죄」 — data-engineer 검증)
    prev = st[: m.start("name")].split()[-1:] if st[: m.start("name")].strip() else []
    ok = [n for n in ok if not (prev and n.startswith(prev[0]))]
    if not ok:
        return "no_charge_site"
    fa = math.log(cp.freq.get(ans, CD.CHARGE_MIN_FREQ))
    best = sorted(
        ok, key=lambda n: (abs(math.log(cp.freq[n]) - fa), sha(f"exc:{seed}:{o.key}:{n}"))
    )[:CHARGE_ALTS]
    at = (o.start + m.start("name"), o.start + m.end("name"))
    return [Edit("charge", at, ans, n) for n in best]


EDIT_FNS = {
    "value": edit_value,
    "modal": edit_modal,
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
    o: Origin,
    text: str,
    family: str,
    ec: EditCtx,
    seed: int,
    cohere: dict[str, dict[str, int]] | None = None,
) -> tuple[list[Edit], dict[str, str]]:
    """문장 하나 → (가능한 변형 — 꼴 해시 순, 꼴 → 버림 이름). ★ EX2: cohere 를 주면 꼴 → {규칙: 걸린 후보 수} 를 더해 셈."""
    ok: list[Edit] = []
    why: dict[str, str] = {}
    for kind in EDITS_OF[family]:
        if kind in COHERE_KINDS:
            hits = None if cohere is None else cohere.setdefault(kind, {})
            got = EDIT_FNS[kind](o, text, ec, seed, hits)
        else:
            got = EDIT_FNS[kind](o, text, ec, seed)
        if isinstance(got, str):
            why[kind] = got
            continue
        # ★ EX1c: 죄명은 후보 여럿(list) — 공통 조건을 지난 것만, 차례 그대로
        fine = []
        for e in got if isinstance(got, list) else [got]:
            r = common_reason(e, o, text, ec)
            if r is not None:
                why.setdefault(kind, r)
                continue
            fine.append(e)
        if fine:
            why.pop(kind, None)
            ok += fine
    ok.sort(key=lambda e: sha(f"exedit:{seed}:{o.key}:{e.kind}"))
    return ok, why


# ───────────────────────────── 한 문장 안 모순 금지(EX2 — 계약 §22.32.2, 규칙 판 ex-edit-6 · ex-item-5) ─────────────────────────────
# 바꾼 뒤 문장 하나 안에서만 본다(대조 풀·이웃을 보는 「다른 곳이 같은 말」 §22.5 는 common_reason 그대로). 대상 = 법령 규칙판(Origin.unit_key 가 있는 문장)의
# 다섯 꼴 value·penalty_swap·agent·antonym·neg_drop — modal·conj·charge 와 판례 문장은 이 판에서 바꾸지 않음(ex-edit-5 바이트 그대로).
# ★ EX3(ex-edit-7): modal 에 양태 바꿈 틀 셋 M1·M2·M3 만 더함(C·V·P·A·T·N 은 modal 을 보지 않음 — C3 의 꼴은 EX2 다섯 그대로). ★ EX4(ex-edit-8): M2 를 「…만」 일반으로.
# 표 `EX_COHERE_V1` = 규칙 번호 → (꼴, 판정 함수, 단계). 단계 cand = 후보마다(걸리면 「다음 후보」 — 후보가 하나뿐인 꼴은 곧 「보기 포기」) ·
# site = 바꿀 자리마다(A4 그 자리 포기 · P0 그 문장 벌칙 자리 포기) · item = 문항 조합마다(I1 — 조합 포기, 셈은 cue_reject 쪽).
# 표를 비우면(시험 주입) 규칙이 모두 꺼져 ex-edit-5 와 같은 후보를 고른다(계약 §22.32.4 ③ TS-EX2-7).

COHERE_DROP = "edit_incoherent"
#: EX2 다섯 꼴(C3 의 꼴) · ★ EX3 규칙을 보는 꼴 = 다섯 + modal(M1~M3)
COHERE_KINDS_EX2: tuple[str, ...] = ("value", "penalty_swap", "agent", "antonym", "neg_drop")
COHERE_KINDS: tuple[str, ...] = (*COHERE_KINDS_EX2, "modal")
#: 끝 조사(C1·C2 — examgen `EG_REPEAT_PARTICLES_V1` 와 같은 목록) · 남은 글 최소 글자
EX_END_PARTICLES_V1: tuple[str, ...] = ("은", "는", "이", "가", "을", "를")
EX_REPEAT_MIN_CHARS_V1 = 2
#: V4 값 배율 상한 · P3 자유형 상한 배율 상한(계약 상수)
EX_VALUE_RATIO_V1 = 4.0
EX_PENALTY_RATIO_V1 = 4.0
#: P3 — 하한만 있는 자유형(「5년 이상의 유기징역」)의 상한으로 볼 개월
PENALTY_OPEN_MONTHS = 360
#: V1 차원 표(examgen `EG_DIMENSIONS_V1` 와 같은 차원 — 기간은 일로 환산 · 사람 수 · 원 · 회 · 세 · 퍼센트). 단위 → (차원, 배수) · 우리말 자릿수 배수
EX_DIMENSIONS_V1: Mapping[str, tuple[str, float]] = {
    "년": ("period", 365.0), "개월": ("period", 30.0), "주": ("period", 7.0), "일": ("period", 1.0),
    "명": ("people", 1.0), "인": ("people", 1.0), "원": ("won", 1.0), "회": ("times", 1.0), "세": ("age", 1.0),
    "퍼센트": ("percent", 1.0), "%": ("percent", 1.0),
}  # fmt: skip
EX_DIM_MULT_V1: Mapping[str, float] = {
    "": 1.0, "십": 1e1, "백": 1e2, "천": 1e3, "만": 1e4, "십만": 1e5, "백만": 1e6, "천만": 1e7, "억": 1e8,
}  # fmt: skip
_DIM_NUM = re.compile(
    r"(?<![\d.,제])(?P<num>\d[\d,]*(?:\.\d+)?)(?P<mult>천만|백만|십만|억|만|천|백|십)?\s?(?P<unit>개월|퍼센트|년|주|일|명|인|원|회|세|%)"
)
#: 형 이름(P0·P1) · 형량 등급(P2~P4 — 5 사형 · 4 무기 · 3 하한 있는 유기 징역·금고 · 2 상한만 · 1 벌금·구류·과료·자격정지만)
EX_PENALTY_NAMES_V1 = re.compile(r"징역|금고|벌금|구류|과료")
PENALTY_FREEDOM = re.compile(r"징역|금고")
PENALTY_LOWER = re.compile(r"\d+\s*(?:년|개월)\s*이상")
PENALTY_UPPER = re.compile(r"(\d+)\s*(년|개월)\s*이하")
#: P0 — 벌칙 구 바로 앞 이음말 · 그 앞에서 형 이름을 찾는 창(글자)
PENALTY_JOIN_BEFORE = re.compile(r"(?:또는|이나|,)$")
PENALTY_CUT_WINDOW = 40
#: P0 다시 잡기 — 「N개월」 머리와 「이나」의 「나」까지 받는 형 글자(형 나열 전체가 이 글자로만 되면 그 구를 바꿀 자리로)
PENALTY_HEAD_FULL = re.compile(
    r"(?<![\d,])(?:사형|무기|\d+년|\d+개월|\d[\d,]*(?:억|천만|백만|십만|만|천)?\s?원|\d+일)"
)
PENALTY_CHARS_FULL = PENALTY_CHARS | frozenset("개나")
#: P1 창(바꾼 자리 앞 · 뒤 글자)
PENALTY_NEAR = (60, 40)
#: 기관 위계 표 `EX_AGENT_RANK_V1`(A2) — 사슬마다 위 → 아래, 같은 칸 = 같은 급
EX_AGENT_RANK_V1: tuple[tuple[tuple[str, ...], ...], ...] = (
    (("대통령",), ("국무총리",), ("행정안전부장관", "관계 중앙행정기관의 장"), ("경찰청장",), ("시·도경찰청장",), ("경찰서장",)),
    (("검찰총장",), ("검사",), ("사법경찰관",), ("사법경찰리",)),
)  # fmt: skip
_RANK: Mapping[str, tuple[int, int]] = {
    n: (ci, li)
    for ci, chain in enumerate(EX_AGENT_RANK_V1)
    for li, row in enumerate(chain)
    for n in row
}
#: A3 소속 맥락 — 새 이름 → 같은 문장에 있으면 어긋나는 낱말
EX_AGENT_HOME_V1: tuple[tuple[frozenset[str], re.Pattern[str]], ...] = (
    (frozenset({"검사", "검찰총장"}), re.compile(r"경찰관서|경찰서|경찰청")),
    (frozenset({"사법경찰관", "사법경찰리"}), re.compile(r"검찰청")),
)
#: A4 합성 직명 — 바꾼 자리 앞 어절의 끝(기관·부서 명사). 이음말·조사 끝(「따라서」·「법정에서」·「일부」)은 명사가 아님(설계 범위 안 — 계약 §22.32.2 다듬기)
EX_AGENT_ORG_END_V1: tuple[str, ...] = ("법원", "부", "청", "서", "처", "위원회")
AGENT_ORG_NOT: tuple[str, ...] = (
    "에서", "어서", "아서", "여서", "라서", "로서", "해서", "서서", "하여서", "으로서", "일부", "전부", "여부", "부부",
)  # fmt: skip
#: T1 반의어 조사·결합 틀(`EX_ANT_FRAME_V1`) — 새 낱말 → 판정(앞 글 · 바꾼 글부터 끝까지)
EX_ANT_FRAME_V1: Mapping[str, tuple[str, ...]] = {
    "포함": ("앞 두 어절 안이 「…에서」(「…에서」 어절 뒤 어절 ≤ 2)",),
    "제외": ("바로 앞 어절이 「…에」(에서·에게 아님)", "같은 문장 앞쪽에 문서 명사 + 「에는」(…서·…부·…록·…표 에는)"),
    "금지": ("뒤가 「하여 주」",),
    "허용": ("뒤가 「…을 명하」",),
}  # fmt: skip
ANT_DOC_NOUN_EUNEUN = re.compile(r"[가-힣](?:서|부|록|표)에는")
ANT_GIVE_AFTER = re.compile(r"\s*하여\s*주")
ANT_ORDER_AFTER = re.compile(r"허용\S*\s*명하")
#: N2 금지·예외·한도 틀(`EX_PROHIBIT_FRAME_V1` — 네 묶음, 바꾼 자리 앞 글에서 찾음)
EX_PROHIBIT_FRAME_V1: Mapping[str, re.Pattern[str]] = {
    "universal": re.compile(
        r"어떠한\s*(?:경우|형태|명목|방법)\s*(?:에|로|으로)?\s*도|여하를\s*불문하고|불문하고|직접적이든\s*간접적이든"
    ),
    "exception": re.compile(r"제외하고|외에는|(?:이|가)?\s*아니면|기\s*전에는|하기\s*전에"),
    "limit": re.compile(r"초과하는|초과하여|넘을|미만인|지나면|경과하면"),
    "conduct": re.compile(
        r"남용하여|불법|부당하게|허위|정당한\s*사유\s*없이|규정되지|방법\s*외의|이탈"
    ),
}


def strip_end_particle(w: str) -> str:
    """끝 조사 하나 떼기(은·는·이·가·을·를 — examgen `_strip_end_particle` 과 같은 판정). 앞뒤 공백도 걷음."""
    w = w.strip()
    for p in EX_END_PARTICLES_V1:
        if len(w) > len(p) and w.endswith(p):
            return w[: -len(p)].strip()
    return w


def _outside(e: Edit, o: Origin, text: str) -> tuple[str, str]:
    """바꾼 자리 밖 같은 문장 글(앞 · 뒤 — 둘을 잇지 않음). 바꾼 뒤 문장에서도 같은 글."""
    return text[o.start : e.at[0]], text[e.at[1] : o.end]


def _repeat(w: str, e: Edit, o: Origin, text: str) -> bool:
    x = strip_end_particle(w)
    return len(x) >= EX_REPEAT_MIN_CHARS_V1 and any(x in s for s in _outside(e, o, text))


def coh_c1(e: Edit, o: Origin, text: str, ec: EditCtx) -> bool:
    """C1 원형 잔존 — 바꾼 자리 밖 같은 문장에 원래 글(끝 조사 뗀, 두 글자 이상)이 남음."""
    return _repeat(e.frm, e, o, text)


def coh_c2(e: Edit, o: Origin, text: str, ec: EditCtx) -> bool:
    """C2 새 낱말 기존재 — 새 글(끝 조사 뗀)이 바꾼 자리 밖 같은 문장에 이미 있음(자기에게 청구·보고)."""
    return _repeat(e.to, e, o, text)


#: C3 호·항 줄 머리 표지(항 ①… · 호 「1.」「1의2.」 · 목 「가.」) — 뗀 글을 대조 풀에
UNIT_LINE_HEAD = re.compile(r"^\s*(?:-\s+)?(?:[①-⑳]|\d{1,3}(?:의\d{1,2})?\.|[가-하]\.)\s*")


def unit_lines(body: str) -> list[str]:
    """C3 대조 풀 재료 — 조 본문의 호·목 줄과 항 단위 글(줄 머리 표지 뗀 정규화 글)."""
    out = []
    for ln in body.splitlines():
        t = nz(UNIT_LINE_HEAD.sub("", ln))
        if t:
            out.append(t)
    return out


def coh_c3(e: Edit, o: Origin, text: str, ec: EditCtx) -> bool:
    """C3 다른 호·항과 같아짐 — 바꾼 문장 전체가 원문의 호·목 줄·항 단위 글과 같음."""
    return bool(ec.unit_pool) and nz(e.apply(text, o)) in ec.unit_pool


def _dims(s: str, skip: tuple[int, int] | None = None) -> list[tuple[str, float]]:
    """글 안 (차원, 기본 단위 값) — 차원 표 밖·네 자리 연도·「M월 D일」은 뺌. skip 구간과 겹치는 수도 뺌(바꾼 자리)."""
    out: list[tuple[str, float]] = []
    for m in _DIM_NUM.finditer(s):
        if skip is not None and m.start() < skip[1] and skip[0] < m.end():
            continue
        unit, num = m.group("unit"), m.group("num")
        if unit == "년" and len(num) == 4 and not m.group("mult"):
            continue
        if unit == "일" and CF.DATE_BEFORE.search(s[max(0, m.start() - 6) : m.start()]):
            continue
        dim, f = EX_DIMENSIONS_V1[unit]
        try:
            v = float(num.replace(",", "")) * EX_DIM_MULT_V1[m.group("mult") or ""] * f
        except ValueError:
            continue
        out.append((dim, v))
    return out


def coh_v1(e: Edit, o: Origin, text: str, ec: EditCtx) -> bool:
    """V1 같은 단위 수 순서 보존 — 같은 문장 바꾼 자리 밖 같은 차원의 다른 수 r 마다 sign(원 값 − r) = sign(새 값 − r)."""
    frm, to = _dims(e.frm), _dims(e.to)
    if not frm or not to:
        return False
    st = text[o.start : o.end]
    others = _dims(st, (e.at[0] - o.start, e.at[1] - o.start))

    def sign(v: float) -> int:
        return (v > 0) - (v < 0)

    for (dx, x), (dy, y) in zip(frm, to, strict=False):
        if dx != dy or x == y:
            continue
        if any(dr == dx and sign(x - r) != sign(y - r) for dr, r in others):
            return True
    return False


_PLAIN_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def coh_v4(e: Edit, o: Origin, text: str, ec: EditCtx) -> bool:
    """V4 값 배율 상한 — max(새/원, 원/새) > EX_VALUE_RATIO_V1(같은 단위·자릿수 값끼리 바꾸므로 숫자 비)."""
    a, b = _PLAIN_NUM.search(e.frm), _PLAIN_NUM.search(e.to)
    if a is None or b is None:
        return False
    x, y = float(a.group().replace(",", "")), float(b.group().replace(",", ""))
    if x <= 0 or y <= 0:
        return False
    return max(x / y, y / x) > EX_VALUE_RATIO_V1


def penalty_cut(st: str, i: int) -> bool:
    """P0 벌칙 구 잘림 — 구 바로 앞이 「또는·이나·,」이고 그 앞 PENALTY_CUT_WINDOW 자 안에 형 이름."""
    b = st[:i].rstrip()
    m = PENALTY_JOIN_BEFORE.search(b)
    return (
        m is not None
        and EX_PENALTY_NAMES_V1.search(b[max(0, m.start() - PENALTY_CUT_WINDOW) : m.start()])
        is not None
    )


def penalty_full(st: str, i: int) -> int | None:
    """P0 다시 잡기 — 「…에 처한다.」 앞 형 나열 전체의 시작(i 보다 앞, 「N개월」 머리·「이나」 포함). 못 잡으면 None."""
    body = st[: -len(PENALTY_END)]
    for m in PENALTY_HEAD_FULL.finditer(body, 0, i):
        if m.start() > 0 and not body[m.start() - 1].isspace():
            continue
        pen = body[m.start() :]
        if all(ch in PENALTY_CHARS_FULL for ch in pen) and not penalty_cut(st, m.start()):
            return m.start()
    return None


def coh_p0(e: Edit, o: Origin, text: str, ec: EditCtx) -> bool:
    """P0(자리 단계) — 바꿀 벌칙 구가 형 나열 전체가 아님(edit_penalty 가 다시 잡지 못한 경우만 여기 닿음)."""
    return penalty_cut(text[o.start : o.end], e.at[0] - o.start)


def coh_p1(e: Edit, o: Origin, text: str, ec: EditCtx) -> bool:
    """P1 형 겹침 — 새 구의 형 이름 ∩ 바꾼 자리 앞 60 자·뒤 40 자 안 형 이름 ≠ ∅."""
    pre, post = _outside(e, o, text)
    near = set(EX_PENALTY_NAMES_V1.findall(pre[-PENALTY_NEAR[0] :] + " " + post[: PENALTY_NEAR[1]]))
    return bool(set(EX_PENALTY_NAMES_V1.findall(e.to)) & near)


def penalty_grade(p: str) -> int:
    """형량 등급(구 안 가장 무거운 형) — 5 사형 · 4 무기 · 3 하한 있는 유기 징역·금고 · 2 상한만 · 1 벌금·구류·과료·자격정지만."""
    if "사형" in p:
        return 5
    if "무기" in p:
        return 4
    if PENALTY_FREEDOM.search(p):
        return 3 if PENALTY_LOWER.search(p) else 2
    return 1


def penalty_upper_months(p: str) -> int:
    """자유형 상한(개월) — 「N년/N개월 이하」 가운데 큰 것, 하한만 있으면 PENALTY_OPEN_MONTHS."""
    ms = [int(n) * (12 if u == "년" else 1) for n, u in PENALTY_UPPER.findall(p)]
    return max(ms) if ms else PENALTY_OPEN_MONTHS


def coh_p2(e: Edit, o: Origin, text: str, ec: EditCtx) -> bool:
    """P2 형량 등급 거리 ≥ 2(상식 밖 중형·경형)."""
    return abs(penalty_grade(e.frm) - penalty_grade(e.to)) >= 2


def coh_p3(e: Edit, o: Origin, text: str, ec: EditCtx) -> bool:
    """P3 자유형 상한 배율 — 두 구 모두 등급 2·3 이면 상한(개월) 배율 > EX_PENALTY_RATIO_V1."""
    if {penalty_grade(e.frm), penalty_grade(e.to)} - {2, 3}:
        return False
    a, b = penalty_upper_months(e.frm), penalty_upper_months(e.to)
    return max(a / b, b / a) > EX_PENALTY_RATIO_V1


def coh_p4(e: Edit, o: Origin, text: str, ec: EditCtx) -> bool:
    """P4 벌금형만 ↔ 자유형(등급 1 ↔ 2·3)."""
    g = {penalty_grade(e.frm), penalty_grade(e.to)}
    return 1 in g and bool(g & {2, 3})


def _agent_name(w: str) -> str:
    return strip_end_particle(w)


#: A1 계열 — 「수사·재판」 무리를 둘로 나눈 표(EX_AGENTS_V1 의 investigation · court)
def _agent_group(n: str) -> str | None:
    for g in ("investigation", "court"):
        if n in EX_AGENTS_V1[g]:
            return g
    return None


def coh_a1(e: Edit, o: Origin, text: str, ec: EditCtx) -> bool:
    """A1 수사 ↔ 재판 계열 교차 — 수사(검사·검찰총장·사법경찰관·사법경찰리) ↔ 재판(법원·판사·지방법원판사)으로 바꿈."""
    a, b = _agent_group(_agent_name(e.frm)), _agent_group(_agent_name(e.to))
    return a is not None and b is not None and a != b


_AGENT_ANY = re.compile(
    r"(?<![가-힣·ㆍ])(?:"
    + "|".join(re.escape(n) for n in sorted(_RANK, key=lambda n: (-len(n), n)))
    + r")"
)


_DOT = str.maketrans("ㆍ", "·")


def coh_a2(e: Edit, o: Origin, text: str, ec: EditCtx) -> bool:
    """A2 위계 보존 — 같은 문장에 위계 표의 다른 기관 X 가 있으면 X 대비 순서·같음이 바뀌지 않아야 함."""
    a = _RANK.get(_agent_name(e.frm).translate(_DOT))
    b = _RANK.get(_agent_name(e.to).translate(_DOT))
    if a is None or b is None or a[0] != b[0]:
        return False
    st = text[o.start : o.end]
    pre, post = _outside(e, o, text)
    for part in (pre, post):
        # 원문은 가운뎃점 두 꼴(「시·도」·「시ㆍ도」)을 섞어 씀 — 위계 표 이름 꼴(·)로 맞춰 찾음
        for m in _AGENT_ANY.finditer(part.translate(_DOT)):
            x = m.group()
            if x == "검사" and not PROSECUTOR_CONTEXT.search(st):
                continue
            r = _RANK[x]
            if r[0] != a[0]:
                continue
            if (a[1] > r[1]) - (a[1] < r[1]) != (b[1] > r[1]) - (b[1] < r[1]):
                return True
    return False


def coh_a3(e: Edit, o: Origin, text: str, ec: EditCtx) -> bool:
    """A3 소속 맥락 — 새 이름이 검사·검찰총장인데 문장에 「경찰관서·경찰서·경찰청」 · 사법경찰관(리)인데 「검찰청」."""
    b = _agent_name(e.to)
    rest = "\n".join(_outside(e, o, text))
    return any(b in names and rx.search(rest) for names, rx in EX_AGENT_HOME_V1)


def coh_a4(e: Edit, o: Origin, text: str, ec: EditCtx) -> bool:
    """A4(자리 단계) 합성 직명 — 바꾼 자리 앞 어절이 기관·부서 명사로 끝남(「관할 지방법원 판사」·「소년부 판사」)."""
    pre = text[o.start : e.at[0]]
    if not pre or not pre[-1].isspace():
        return False
    ws = pre.split()
    if not ws:
        return False
    w = ws[-1]
    return w.endswith(EX_AGENT_ORG_END_V1) and not w.endswith(AGENT_ORG_NOT)


def coh_t1(e: Edit, o: Origin, text: str, ec: EditCtx) -> bool:
    """T1 반의어 조사·결합 틀(EX_ANT_FRAME_V1) — 새 낱말이 앞뒤 틀과 맞지 않음."""
    pre, post = _outside(e, o, text)
    new = e.to
    ws = pre.split()
    if new.startswith("포함"):
        # 「앞 두 어절 안」 = 「…에서」 어절 뒤로 어절 ≤ 2 개(「명부에서 그 사람을 [포함]」 — 계약 §22.32.3 어림의 판정과 같은 창)
        return pre[-1:].isspace() and any(w.endswith("에서") for w in ws[-3:])
    if new.startswith("제외"):
        if pre[-1:].isspace() and ws and ws[-1].endswith("에"):
            return True
        return ANT_DOC_NOUN_EUNEUN.search(pre) is not None
    if new.startswith("금지"):
        return ANT_GIVE_AFTER.match(post) is not None
    if new.startswith("허용"):
        return ANT_ORDER_AFTER.match(new + post) is not None
    return False


def coh_n1(e: Edit, o: Origin, text: str, ec: EditCtx) -> bool:
    """N1 짝 절 부정 남음 — 걷은 뒤 바꾼 자리 밖 같은 문장에 부정 표지(EX_NEG_RE_V1 — 대조 구문 예외 그대로)."""
    return any(neg_count(s) > 0 for s in _outside(e, o, text))


def coh_n2(e: Edit, o: Origin, text: str, ec: EditCtx) -> bool:
    """N2 금지·예외·한도 틀 — 바꾼 자리 앞에 금지문에서만 말이 되는 틀(EX_PROHIBIT_FRAME_V1) + 허용."""
    pre = text[o.start : e.at[0]]
    return any(rx.search(pre) for rx in EX_PROHIBIT_FRAME_V1.values())


#: ★ EX3 R3 양태 바꿈 틀(계약 §22.32.9 ⑤ — 문장 글 틀). M1 = 허가·승인·동의·승낙을 받아/얻어(「허가가 있어야 한다」로도 읽혀 답이 둘) ·
#: M2 = 허용 조건 틀(「경우에만·경우에 한하여·에 한하여·원할 경우」 — ★ EX4 「…만」 일반 + 의무 = 문장 안 모순) · M3 = 곳·상대를 정한 규정(「이의신청은 … 세관장에게 하여야 한다」
#: → 할 수 있다 — 본래 할 수 있는 행위라 사실상 참). 「~의」(주는 쪽)는 틀의 자리 표시라 요구하지 않음 · 「받아야·얻어야」(요건 진술)는 틀이 아님(설계 범위 안)
EX_MODAL_PERMIT_V1 = re.compile(r"(?:허가|승인|동의|승낙)\s*(?:을|를)?\s*(?:받아|얻어)(?!야)")
#: ★ EX4 M2′(ex-edit-8 — 계약 §22.32.10 ④·⑦ 3): 「경우에만」을 「…만」 일반으로 — 「에만·로만·으로만·중에만·때에만」(「경우에만」 포함).
#: 앞은 한글(낱말에 붙은 조사)이어야 · 뒤는 「만료·만원·만큼·만약」 같은 낱말 머리가 아니어야(설계 범위 안)
EX_MODAL_ONLY_IF_V1 = re.compile(r"(?<=[가-힣])(?:에|로)만(?![료원큼약])|에\s*한하여|원할\s*경우")
EX_MODAL_PLACE_SUBJ_V1 = re.compile(r"(?:신청|청구|제출|신고)(?:은|는)\s")
EX_MODAL_PLACE_END_V1 = re.compile(r"에게\s*$")


def coh_m1(e: Edit, o: Origin, text: str, ec: EditCtx) -> bool:
    """M1 — 「…의 허가·승인·동의·승낙을 받아/얻어 … 할 수 있다」 → 하여야 한다."""
    return e.frm == "할 수 있다" and EX_MODAL_PERMIT_V1.search(text[o.start : e.at[0]]) is not None


def coh_m2(e: Edit, o: Origin, text: str, ec: EditCtx) -> bool:
    """M2(★ EX4 M2′) — 「…에만·…로만(경우에만·중에만·때에만·으로만)·에 한하여·원할 경우 … 할 수 있다」 → 하여야 한다."""
    return e.frm == "할 수 있다" and EX_MODAL_ONLY_IF_V1.search(text[o.start : e.at[0]]) is not None


def coh_m3(e: Edit, o: Origin, text: str, ec: EditCtx) -> bool:
    """M3 — 「(신청·청구·제출·신고)은 … 에게 하여야 한다」 → 할 수 있다."""
    pre = text[o.start : e.at[0]]
    return (
        e.to == "할 수 있다"
        and EX_MODAL_PLACE_SUBJ_V1.search(pre) is not None
        and EX_MODAL_PLACE_END_V1.search(pre) is not None
    )


@dataclass(frozen=True)
class CohereRule:
    kinds: tuple[str, ...]
    check: Any  # (Edit, Origin, 글, EditCtx) → bool · I1 은 (발문 꼴, 보기 변형 목록) → bool
    stage: str  # cand · site · item
    name: str


def item_i1(stem: str, edits: Sequence[Edit | None]) -> bool:
    """I1 거짓 셋 같은 바꿈 — 긍정 발문에서 거짓 셋이 같은 꼴이고 바꾼 글(끝 조사 뗀)이 모두 같음(정답 노출)."""
    fs = [x for x in edits if x is not None]
    return (
        stem == "pos"
        and len(fs) == 3
        and len({x.kind for x in fs}) == 1
        and len({strip_end_particle(x.to) for x in fs}) == 1
    )


#: 계약 표 차례(첫 걸린 규칙을 셈). 꼴 = 그 규칙을 보는 변형 꼴
EX_COHERE_V1: dict[str, CohereRule] = {
    "C1": CohereRule(("value", "penalty_swap", "agent", "antonym"), coh_c1, "cand", "원형 잔존"),
    "C2": CohereRule(("agent", "antonym"), coh_c2, "cand", "새 낱말 기존재"),
    "C3": CohereRule(COHERE_KINDS_EX2, coh_c3, "cand", "다른 호·항과 같아짐"),
    "V1": CohereRule(("value",), coh_v1, "cand", "같은 단위 수 순서 보존"),
    "V4": CohereRule(("value",), coh_v4, "cand", "값 배율 상한"),
    "P0": CohereRule(("penalty_swap",), coh_p0, "site", "벌칙 구 잘림"),
    "P1": CohereRule(("penalty_swap",), coh_p1, "cand", "형 겹침"),
    "P2": CohereRule(("penalty_swap",), coh_p2, "cand", "형량 등급 거리"),
    "P3": CohereRule(("penalty_swap",), coh_p3, "cand", "자유형 상한 배율"),
    "P4": CohereRule(("penalty_swap",), coh_p4, "cand", "벌금형만 ↔ 자유형"),
    "A1": CohereRule(("agent",), coh_a1, "cand", "수사 ↔ 재판 계열 교차"),
    "A2": CohereRule(("agent",), coh_a2, "cand", "위계 보존"),
    "A3": CohereRule(("agent",), coh_a3, "cand", "소속 맥락"),
    "A4": CohereRule(("agent",), coh_a4, "site", "합성 직명"),
    "T1": CohereRule(("antonym",), coh_t1, "cand", "반의어 조사·결합 틀"),
    "N1": CohereRule(("neg_drop",), coh_n1, "cand", "짝 절 부정 남음"),
    "N2": CohereRule(("neg_drop",), coh_n2, "cand", "금지·예외·한도 틀"),
    # ★ EX3(§22.32.9 ⑤ R3) 양태 바꿈 틀 셋 — 처분 「보기 포기」(modal 은 자리가 하나)
    "M1": CohereRule(("modal",), coh_m1, "cand", "허가·승인·동의·승낙을 받아 + 할 수 있다→하여야"),
    "M2": CohereRule(("modal",), coh_m2, "cand", "허용 조건 틀(…만·에 한하여) + 할 수 있다→하여야"),
    "M3": CohereRule(("modal",), coh_m3, "cand", "신청·청구·제출·신고는 …에게 하여야→할 수 있다"),
    "I1": CohereRule(("item",), item_i1, "item", "거짓 셋 같은 바꿈"),
}


def cohere_rule(e: Edit, o: Origin, text: str, ec: EditCtx, stage: str = "cand") -> str | None:
    """변형 하나 → 처음 걸린 규칙 번호(표 차례) 또는 None. 법령 규칙판 문장(unit_key 있음)의 다섯 꼴 + ★ EX3 modal 만 봄."""
    if o.unit_key is None or e.kind not in COHERE_KINDS:
        return None
    for rid, r in EX_COHERE_V1.items():
        if r.stage == stage and e.kind in r.kinds and r.check(e, o, text, ec):
            return rid
    return None


def item_cohere_reason(stem: str, edits: Sequence[Edit | None]) -> str | None:
    """문항 단위(§22.7 ⑥) — I1 에 걸리면 "I1"(조합 포기 — cue_reject 쪽 셈)."""
    r = EX_COHERE_V1.get("I1")
    return "I1" if r is not None and r.check(stem, edits) else None


def _hit(hits: Any, rid: str) -> None:
    if hits is not None:
        hits[rid] = hits.get(rid, 0) + 1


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


# ───────────────────────────── 어휘 단서(★ EX1c) ─────────────────────────────

#: 어휘 낱말(한글 덩이 · 숫자 덩이) — data-engineer 어휘 학습 자와 같은 낱말 자르기
LEX_WORD = re.compile(r"[가-힣]+|\d+")
#: 죄명 덩이(죄명 고립 단서 — data-engineer cue_rules.charge_isolation_picks 와 같은 정규식)
CHARGE_ISO = re.compile(r"[가-힣]{2,}죄")


def lex_words(t: str) -> frozenset[str]:
    return frozenset(LEX_WORD.findall(t))


def edit_words(orig: str, new: str) -> frozenset[str]:
    """변형이 넣거나 뺀 낱말(두 글의 낱말 집합 대칭차) — 어휘 관문이 거짓 몫을 지키는 낱말."""
    a, b = lex_words(orig), lex_words(new)
    return (a - b) | (b - a)


def charge_set(t: str) -> frozenset[str]:
    return frozenset(CHARGE_ISO.findall(t))


def charge_isolated(texts: Sequence[str]) -> list[bool]:
    """보기마다 「죄명이 있는데 다른 보기와 하나도 나누지 않음」 — 죄명 든 보기가 둘 이상일 때만(아니면 모두 False)."""
    cs = [charge_set(t) for t in texts]
    if sum(1 for c in cs if c) < 2:
        return [False] * len(texts)
    return [
        bool(cs[j]) and all(not (cs[j] & cs[m]) for m in range(len(texts)) if m != j)
        for j in range(len(texts))
    ]


#: 어휘 학습 자의 겉 깃발(보기 하나) — 「문항 안에서 혼자 있음/혼자 없음」 짝도 특징으로 씀
_LEX_FLAGS: tuple[tuple[str, Any], ...] = (
    ("neg", lambda t: neg_count(t) > 0),
    ("digit", has_digit),
    ("hayeoya", lambda t: "하여야" in t),
    ("suitda", lambda t: "할 수 있" in t),
    ("end_su", lambda t: t.endswith(("할 수 있다.", "수 있다."))),
    ("end_ya", lambda t: t.endswith(("하여야 한다.", "해야 한다."))),
    (
        "end_neg",
        lambda t: re.search(r"(?:아니한다|않는다|없다|아니하다|아니다|않다)\.$", t) is not None,
    ),
    ("paren", lambda t: "(" in t),
    ("quote", lambda t: any(q in t for q in '「"‘“')),
    ("crime", lambda t: "죄" in t),
    ("penal", lambda t: PENALTY_WORD.search(t) is not None),
    ("jo", lambda t: re.search(r"제\s*\d+\s*조", t) is not None),
    ("mit", lambda t: re.search(r"(?<![가-힣])(?:및|또는)(?![가-힣])", t) is not None),
    ("long", lambda t: len(t) >= 100),
)


def lexical_features(texts: Sequence[str], df: Mapping[str, int]) -> list[set[str]]:
    """보기 넷 → 보기마다 특징 집합: 낱말(df ≥ LEX_MIN_DF) · 이웃 낱말쌍(df ≥ LEX_MIN_DF2) · 겉 깃발 · 혼자 있음/없음 · 길이 순위 · 죄명 고립."""
    toks = [LEX_WORD.findall(t) for t in texts]
    flags = [[bool(fn(t)) for _n, fn in _LEX_FLAGS] for t in texts]
    iso = charge_isolated(texts)
    lens = [len(t) for t in texts]
    out: list[set[str]] = []
    for j, t in enumerate(texts):
        f = {f"w:{w}" for w in set(toks[j]) if df.get(f"w:{w}", 0) >= LEX_MIN_DF}
        f |= {
            f"b:{a}_{b}"
            for a, b in zip(toks[j], toks[j][1:], strict=False)
            if df.get(f"b:{a}_{b}", 0) >= LEX_MIN_DF2
        }
        for i, (name, _fn) in enumerate(_LEX_FLAGS):
            col = sum(fl[i] for fl in flags)
            if flags[j][i]:
                f.add(f"s:{name}")
                if col == 1:
                    f.add(f"u+:{name}")
            elif col == len(texts) - 1:
                f.add(f"u-:{name}")
        f.add(f"len{1 + sum(1 for m in lens if m > len(t))}")
        if iso[j]:
            f.add("iso")
        out.append(f)
    return out


LEX_MIN_DF = 10
LEX_MIN_DF2 = 15
LEX_FOLDS = 5


def lexical_ruler(
    items: Sequence[tuple[Sequence[str], int, str, str, str]],
) -> dict[str, Any]:
    """★ EX1c 어휘 학습 자(data-engineer 자 이식 — 결정적 · 묶음 교차 검증): items = (보기 넷, 정답 자리, 발문 꼴 neg|pos, 묶음 열쇠(주제), 꼴 이름).
    보기 점수 = 특징 로그 승산(거짓 쪽, 라플라스 1) 합 — 나이브 베이즈. 발문 꼴 neg 는 최고점, pos 는 최저점을 고름(동점은 1/동점 수).
    묶음 열쇠 sha256 mod 5 로 5-겹 교차(같은 주제 문장이 학습·시험 양쪽에 걸리지 않게). 모형 둘(두 발문 꼴 함께 · 발문 꼴만)을 재어
    발문 꼴마다 더 높은 쪽(도구에 불리한 쪽)을 적음. 정수 셈 · 고정 차례 합이라 같은 산출이면 같은 값."""
    if not items:
        return {"neg": {"n": 0, "accuracy": None}, "pos": {"n": 0, "accuracy": None}, "by_kind": {}}
    df: dict[str, int] = {}
    for texts, *_r in items:
        for t in texts:
            ws = LEX_WORD.findall(t)
            for k in {f"w:{w}" for w in ws} | {
                f"b:{a}_{b}" for a, b in zip(ws, ws[1:], strict=False)
            }:
                df[k] = df.get(k, 0) + 1
    feats = [lexical_features(it[0], df) for it in items]
    fold = [int(sha(f"exlex:{it[3]}"), 16) % LEX_FOLDS for it in items]

    def run(sel: Sequence[int]) -> dict[int, float]:
        got: dict[int, float] = {}
        for f in range(LEX_FOLDS):
            fc: dict[str, int] = {}
            tc: dict[str, int] = {}
            nf = nt = 0
            for i in sel:
                if fold[i] == f:
                    continue
                key, stem = items[i][1], items[i][2]
                for j, fs in enumerate(feats[i]):
                    false = (j == key) if stem == "neg" else (j != key)
                    d = fc if false else tc
                    if false:
                        nf += 1
                    else:
                        nt += 1
                    for x in fs:
                        d[x] = d.get(x, 0) + 1
            if nf == 0 or nt == 0:
                continue
            lf, lt = math.log(nf + 2), math.log(nt + 2)
            for i in sel:
                if fold[i] != f:
                    continue
                key, stem = items[i][1], items[i][2]
                sc = [
                    round(
                        sum(
                            math.log(fc.get(x, 0) + 1) - lf - math.log(tc.get(x, 0) + 1) + lt
                            for x in sorted(fs)
                        ),
                        9,
                    )
                    for fs in feats[i]
                ]
                best = max(sc) if stem == "neg" else min(sc)
                tops = [j for j, x in enumerate(sc) if x == best]
                got[i] = (1.0 / len(tops)) if key in tops else 0.0
        return got

    joint = run(range(len(items)))
    out: dict[str, Any] = {}
    for stem in ("neg", "pos"):
        idx = [i for i, it in enumerate(items) if it[2] == stem]
        if not idx:
            out[stem] = {"n": 0, "accuracy": None}
            continue
        own = run(idx)
        accs = [
            sum(m[i] for i in idx if i in m) / len([i for i in idx if i in m])
            for m in (joint, own)
            if any(i in m for i in idx)
        ]
        out[stem] = {"n": len(idx), "accuracy": round(max(accs), 6) if accs else None}
    by: dict[str, list[float]] = {}
    for i, it in enumerate(items):
        if i in joint:
            by.setdefault(f"{it[2]}:{it[4]}", []).append(joint[i])
    out["by_kind"] = {
        k: {"n": len(v), "accuracy": round(sum(v) / len(v), 6)} for k, v in sorted(by.items())
    }
    return out


# ───────────────────────────── EX3 규칙판 참 문장 고르기 R1·R2(계약 §22.32.9 ⑤ — 규칙 판 ex-item-6) ─────────────────────────────
# exam.build 가 법령 run 의 참 문장 후보(exam.law_material 산출)에서 거름 — law_material 은 exam_pool 이 함께 부르므로 그대로 둔다(풀 바이트 불변).
# 걸린 문장은 참 보기로도 거짓 보기의 바탕으로도 쓰지 않는다(문장째 뺌).

#: R1 가리키는 말(문장 안 어디서든 — 목록·장·절·조를 가리키는데 그 대상이 보기·발문 안에 없음, §22.32.9 ③ ㉲ (나)).
#: 계약 낱말(본장·본절·본관·이 장·이 절·같은 장·가목·나목·다목·각 목) — 「…목」은 목 표지 열넷(가·나·다 … 하) 모두(같은 뜻) + 같은 뜻 낱말 「이 조」·「전항」
#: (설계 범위 안 — 지시서). 띄어 쓴 낱말은 띄어 쓴 꼴만(「이장」·「각목」은 다른 낱말). 앞은 한글이 아니어야(「과목」·「수목」·「평가목표」는 아님) ·
#: 뒤는 조사·문장부호·띄어쓰기만(「이 조례」·「이 장소」·「다목적」·「전항목」은 아님)
ITEM_LETTERS = "가나다라마바사아자차카타파하"
EX_ANAPHORA_EX3: tuple[str, ...] = (
    "본장", "본절", "본관", "이 장", "이 절", "같은 장", f"[{ITEM_LETTERS}]목", "각 목", "이 조", "전항",
)  # fmt: skip
_EX3_NEXT = r"(?=[은는이가을를의에과와도로만및,，·ㆍ」’”)\s]|부터|까지|$)"
EX3_ANAPHORA_RE = re.compile(
    r"(?<![가-힣])(?:"
    + "|".join(w.replace(" ", r"\s+") for w in EX_ANAPHORA_EX3)
    + r")"
    + _EX3_NEXT
)
#: 정의 범위 표지(「(이하 이 조에서 같다)」·「(이하 이 장에서 "…"이라 한다)」)는 가리키는 말이 아님 — 대조 전에 지움
EX3_SCOPE_MARK = re.compile(r"이하\s*(?:이\s+|같은\s+|본)(?:장|절|관|조)(?:에서|에|의)?")
#: 호에 매인 목(「제2조제4호가목부터 다목까지」·「같은 호 다목」·「제6조제2호 각 목」)은 어느 목인지 문장 안에서 정해짐 — 대조 전에 지움(「제N조에 따른」과 같은 인용)
_ITEM = rf"[{ITEM_LETTERS}]목(?:\s*(?:본문|단서|전단|후단))?"
EX3_ITEM_CHAIN = re.compile(
    rf"(?:제\s*\d+\s*호(?:\s*의\s*\d+)?|같은\s+호)\s*(?:각\s+목|{_ITEM}"
    rf"(?:\s*(?:부터|및|또는|내지|과|와|ㆍ|·|,|，)\s*(?:같은\s+호\s*)?{_ITEM})*(?:\s*까지)?)"
)


def ex3_anaphora(st: str) -> str | None:
    """R1 — 걸린 가리키는 말(첫째) 또는 None."""
    m = EX3_ANAPHORA_RE.search(EX3_ITEM_CHAIN.sub(" ", EX3_SCOPE_MARK.sub(" ", st)))
    return None if m is None else m.group(0)


#: ★ EX4 R1′(ex-item-7 — 계약 §22.32.10 ④·⑦ 2): 「다음 + 이름」(「다음 서류등」·「다음 각 기간」·「다음 사항」) — 목록을 가리키는데 그 목록이 보기 안에 없음.
#: 「다음 날·해·달·연도」(때를 뜻함)는 뺌 — 그 낱말 뒤가 한글이 아니거나 조사일 때만 때로 봄(「다음 해당 …」·「다음 날짜」는 이름).
#: 붙여 쓴 「다음과·다음의·다음 이외」는 자족성 거름(REFERS_BACK_END)이, 목록 머리 「다음 각 호·각 목」은 list_header 가 앞에서 이미 봄
EX4_NEXT_TIME: tuple[str, ...] = ("날", "해", "달", "연도")
_EX4_TIME_END = r"(?:[^가-힣]|$|부터|까지|으로|에|의|로|은|는|이|가|을|를|도|와|과|만)"
EX4_NEXT_NAME_RE = re.compile(
    r"(?<![가-힣])다음\s+(?:각\s+)?(?!(?:"
    + "|".join(EX4_NEXT_TIME)
    + r")"
    + _EX4_TIME_END
    + r")[가-힣]+"
)


def ex4_next_name(st: str) -> str | None:
    """R1′ — 걸린 「다음 + 이름」(첫째) 또는 None."""
    m = EX4_NEXT_NAME_RE.search(st)
    return None if m is None else m.group(0)


#: R2 시행 전 조문(판정자 = 원천 칸 · 기준일 = ★ EX4 ㉰ in_force_on(없으면 문서 시행일자) — 실행 시각을 쓰지 않아 결정적).
#: ① ★ EX4 ㉮ 꼬리표 = 조문참고자료(metadata.amend_tags 의 reference_field)와 본문 안 꼬리표(inline_tag)의
#:    「[본조신설 …]」·「[전문개정 …]」·「<개정 …>」·「<신설 …>」·「[개정 …]」·「[신설 …]」 모든 날짜 중 가장 늦은 날짜
#:    (「[제목개정 …]」은 조 제목만 · 「이동」은 번호만 바뀐 것이라 조 본문의 시행과 무관 · 「<삭제 …>」는 남은 글이 아님 — 설계 범위 안) ·
#:    「조문시행일자」 칸은 문서 시행일자 사본이라 쓰지 않음
#: ② 같은 공포일의 부칙(law_addenda 문서의 「## 부칙 <제N호,YYYY.M.D>」 덩이) 시행일 문장 — 단서(「다만, 제N조의 개정규정은 …부터」)가 그 조를 대면 그 날
#:    (여러 번 대면 가장 늦은 날), 아니면 본문 날. ★ EX4 ㉯ 호 목록 단서(「다만, 다음 각 호의 개정규정은 해당 각 호의 구분에 따른 날부터 시행한다」 +
#:    「N. <조 목록>의 개정규정: <날>」)도 읽음. 다른 법률의 부칙(「## 부칙(정부조직법) <…>」)은 단서의 조 번호가 그 법률의 조라 본문 날만 쓰고 단서가 있으면 센다
#: ③ 그 날 > 기준일 → 뺌. 같은 날 덩이가 여럿이면 덩이마다 날을 구해 모두 같은 쪽(시행 전/시행)일 때만 정함.
#:    읽지 못한 꼴(부칙 문서 없음·같은 날 덩이 없음·날짜 글 못 읽음·같은 날 덩이끼리 갈림)은 빼지 않고 센다(계약 「읽지 못한 부칙 꼴은 measure」)
#: EX3 판(ex-item-6)의 꼬리표 — 조문참고자료의 「[본조신설]·[전문개정]」만(EX4 에서 TAG_AMEND 로 넓힘 · 시험·대조용으로 남김)
REF_WHOLE = re.compile(r"\[(?:본조신설|전문개정)\s*(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})\.?\s*\]")
TAG_AMEND = re.compile(r"[\[<](?:본조신설|전문개정|개정|신설)\s*([^\]>]*)[\]>]")
TAG_DATE = re.compile(r"(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})")
TAG_KINDS: tuple[str, ...] = ("reference_field", "inline_tag")
ADDENDA_HEAD = re.compile(
    r"^##\s*부칙(\s*\([^)\n]*\))?\s*<[^<>\n]*?(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})\.?\s*>\s*$", re.M
)
EFF_SENT = re.compile(
    r"(?:이|본)\s*(?:법률|법|영|규칙|령)\s*은\s*([^.\n]*?)(?:부터|로부터)\s*시행한다\."
)
EFF_PUB = re.compile(r"^공포한\s*날$|^공포일$")
EFF_AFTER = re.compile(
    r"^공포\s*후\s*(?:(\d+)\s*년\s*)?(?:(\d+)\s*(?:개월|월)\s*)?(?:(\d+)\s*일\s*)?(?:이|을)\s*경과한\s*날$"
)
EFF_YMD = re.compile(r"^(\d{4})\s*년\s*(\d{1,2})\s*월\s*(\d{1,2})\s*일$")
EFF_SPLIT = re.compile(r"시행하(?:고|며)\s*,?\s*|시행한다\.?")
EFF_PART = re.compile(r"^(?P<subj>.*)(?:은|는)\s+(?P<when>[^,]*?)\s*(?:부터|로부터)\s*$", re.S)
ART_REF = re.compile(r"(부칙\s*)?제\s*(\d+)\s*조(?:\s*의\s*(\d+))?")
ART_KEY = re.compile(r"^제(\d+)조(?:의(\d+))?$")
PROVISO_OMITTED = "<단서 생략>"
#: 조 상태(닫힘 — measure 칸 차례). other_law_proviso 는 상태가 아니라 덧셈(다른 법률 부칙의 단서가 있는데 본문 날로 정한 조)
IN_FORCE_STATES: tuple[str, ...] = (
    "in_force", "not_in_force", "undated", "no_addenda", "no_block", "unparsed", "ambiguous",
)  # fmt: skip


def _ymd(y: int, m: int, d: int) -> str:
    return f"{y:04d}{m:02d}{d:02d}"


def _add_period(pub: str, years: int, months: int, days: int) -> str | None:
    """「공포 후 N년 M개월 D일이 경과한 날」 — 공포일 다음 날부터 세어 기간이 끝난 다음 날(공포일 + 기간 + 1일 · 달 끝은 그 달 마지막 날)."""
    import calendar  # noqa: PLC0415
    import datetime as dt  # noqa: PLC0415

    try:
        d0 = dt.date(int(pub[:4]), int(pub[4:6]), int(pub[6:]))
        y, m = divmod(d0.month - 1 + years * 12 + months, 12)
        y, m = d0.year + y, m + 1
        d1 = dt.date(y, m, min(d0.day, calendar.monthrange(y, m)[1])) + dt.timedelta(days=days)
        return (d1 + dt.timedelta(days=1)).strftime("%Y%m%d")
    except ValueError:
        return None


def eff_date(when: str, pub: str) -> str | None:
    """시행일 글(「공포한 날」·「공포 후 1년이 경과한 날」·「2027년 1월 1일」) → YYYYMMDD 또는 None(읽지 못함)."""
    w = when.strip()
    if EFF_PUB.match(w):
        return pub
    m = EFF_AFTER.match(w)
    if m and any(m.groups()):
        return _add_period(pub, *(int(x or 0) for x in m.groups()))
    m = EFF_YMD.match(w)
    if m:
        return _ymd(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return None


def art_tuple(key: str) -> tuple[int, int] | None:
    m = ART_KEY.match(key.replace(" ", ""))
    return None if m is None else (int(m.group(1)), int(m.group(2) or 0))


def named_articles(subj: str) -> list[tuple[tuple[int, int], tuple[int, int]]]:
    """단서 주어(「제364조, 제368조, 제542조의14 및 제542조의15의 개정규정」·「제34조의2부터 제34조의9까지의 개정규정」) → 조 범위 목록. 부칙 조는 뺌."""
    refs = list(ART_REF.finditer(subj))
    out: list[tuple[tuple[int, int], tuple[int, int]]] = []
    for i, m in enumerate(refs):
        if m.group(1):
            continue
        a = (int(m.group(2)), int(m.group(3) or 0))
        prev = refs[i - 1] if i > 0 else None
        if (
            prev is not None
            and not prev.group(1)
            and out
            and re.search(r"부터\s*$", subj[prev.end() : m.start()])
        ):
            out[-1] = (out[-1][0], a)
        else:
            out.append((a, a))
    return out


@dataclass(frozen=True)
class AddendaBlock:
    """부칙 덩이 하나 — 공포일 · 본문 시행일(None = 읽지 못함) · 단서 [(조 범위, 시행일)] · 다른 법률 부칙이고 단서가 있음(생략 포함)."""

    pub: str
    main: str | None
    named: tuple[tuple[tuple[int, int], tuple[int, int], str | None], ...]
    other_proviso: bool = False

    def date_of(self, art: tuple[int, int]) -> tuple[str | None, bool]:
        """그 조의 시행일 · 단서가 그 조를 댔나(여러 번 대면 가장 늦은 날 — 읽지 못한 날이 있으면 None)."""
        ds = [d for lo, hi, d in self.named if lo <= art <= hi]
        if not ds:
            return self.main, False
        return (None if any(d is None for d in ds) else max(str(d) for d in ds)), True


#: ★ EX4 ㉯ 호 목록 단서(계약 §22.32.10 ③): 머리 「다만, 다음 각 호의 (구분에 따른) 개정규정(규정·사항)은 <때>부터 시행한다」 + 다음 줄들 「N. <조 목록>의 개정규정: <날>」.
#: <때> 가 「(해당·다음) (각) 호의 구분에 따른 날」·「해당 호에서 정하는(정한) 날」·「해당 호에 규정된 날」·「그 구분에 따른 날」이면 항목마다 날(콜론 뒤) ·
#: 아니면 <때> 하나(「공포한 날」·「2024년 1월 1일」)를 모든 항목에(항목에 콜론 날이 있으면 그 날). 항목 날을 못 읽으면(「다음 각 목의 구분에 따른 날」·
#: 「대통령령으로 정하는 날」) 그 항목의 조는 None(읽지 못함 — 빼지 않고 셈). 항목 주어의 「…에 따라 개정되는」 뒤는 다른 법률(조 번호가 그 법률의 것)이라 지움.
#: 항목 줄 = 시행 문장 줄 다음의 「N. …」 줄(사이 「가. …」 목 줄·빈 줄은 건넘) — 다른 줄(「제2조(…)」 등)이 나오면 끝
LIST_PROVISO = re.compile(
    r"^다만\s*,?\s*다음\s*각\s*호의\s*(?:구분에\s*따른\s*)?(?:개정\s*규정|규정|사항)은\s*(?:각각\s*)?"
    r"(?P<when>.+?)\s*(?:부터|로부터)\s*(?:각각\s*)?시행한다\.?$"
)
LIST_EACH = re.compile(
    r"^(?:(?:해당|다음)\s*)?(?:각\s*)?호(?:의\s*구분에\s*(?:따른|의한)|에서\s*(?:정하는|정한)|에\s*규정된)\s*날$"
    r"|^그\s*구분에\s*(?:따른|의한)\s*날$"
)
LIST_ITEM = re.compile(r"^(\d{1,3})\.\s*(?P<body>.*\S)$")
LIST_SUB = re.compile(r"^[가-하]\.\s")
LIST_COLON = re.compile(r"\s*[:：]\s*")
OTHER_LAW_AMEND = re.compile(r"따라\s*개정되는")


def list_proviso(
    rest: str, after: str, pub: str
) -> list[tuple[tuple[int, int], tuple[int, int], str | None]] | None:
    """㉯ — 시행 문장 뒤 글(rest)이 호 목록 단서 머리면 항목 줄(after = 시행 문장 줄 다음 글)의 [(조 범위, 날)] · 머리가 아니면 None."""
    hm = LIST_PROVISO.match(rest)
    if hm is None:
        return None
    when = hm.group("when").strip()
    each = LIST_EACH.match(when) is not None
    head_date = None if each else eff_date(when, pub)
    out: list[tuple[tuple[int, int], tuple[int, int], str | None]] = []
    for line in after.split("\n"):
        ln = line.strip()
        if not ln or LIST_SUB.match(ln):
            continue
        im = LIST_ITEM.match(ln)
        if im is None:
            break
        parts = LIST_COLON.split(im.group("body"))
        subj = parts[0] if len(parts) == 1 else "".join(parts[:-1])
        item_when = None if len(parts) == 1 else parts[-1].rstrip(". ")
        d = eff_date(item_when, pub) if item_when is not None else head_date
        subj = OTHER_LAW_AMEND.split(subj, maxsplit=1)[0]
        out += [(lo, hi, d) for lo, hi in named_articles(subj)]
    return out


def addenda_blocks(text: str) -> list[AddendaBlock]:
    heads = list(ADDENDA_HEAD.finditer(text))
    out: list[AddendaBlock] = []
    for i, h in enumerate(heads):
        body = text[h.end() : heads[i + 1].start() if i + 1 < len(heads) else len(text)]
        pub = _ymd(int(h.group(2)), int(h.group(3)), int(h.group(4)))
        other = h.group(1) is not None
        m = EFF_SENT.search(body)
        if m is None:
            out.append(AddendaBlock(pub, None, ()))
            continue
        main = eff_date(m.group(1), pub)
        line_end = body.find("\n", m.end())
        rest = body[m.end() : line_end if line_end >= 0 else len(body)].strip()
        has_proviso = rest.startswith(("다만", PROVISO_OMITTED))
        named: list[tuple[tuple[int, int], tuple[int, int], str | None]] = []
        listed = (
            list_proviso(rest, body[line_end:] if line_end >= 0 else "", pub)
            if rest.startswith("다만") and not other
            else None
        )
        if listed is not None:
            named = listed
        elif rest.startswith("다만") and not other:
            for seg in EFF_SPLIT.split(rest[2:].lstrip(" ,")):
                pm = EFF_PART.match(seg.strip())
                if pm is None:
                    continue
                d = eff_date(pm.group("when"), pub)
                named += [(lo, hi, d) for lo, hi in named_articles(pm.group("subj"))]
        out.append(AddendaBlock(pub, main, tuple(named), other and has_proviso))
    return out


def tag_dates(tags: str | None) -> list[str]:
    """㉮ — 꼬리표 글(조문참고자료·본문 안 꼬리표를 이은 것) → 본조신설·전문개정·개정·신설 꼬리표의 모든 날짜(YYYYMMDD)."""
    out: list[str] = []
    for m in TAG_AMEND.finditer(tags or ""):
        out += [_ymd(int(a), int(b), int(c)) for a, b, c in TAG_DATE.findall(m.group(1))]
    return out


def article_in_force(
    key: str, tags: str | None, blocks: Sequence[AddendaBlock] | None, base: str
) -> tuple[str, str | None, bool]:
    """조 하나 → (상태 ∈ IN_FORCE_STATES, 그 조의 시행일(같은 날 덩이가 여럿이면 가장 늦은 날), 다른 법률 부칙 단서를 두고 본문 날로 정했나).
    tags = 그 조의 꼬리표 글 · base = 기준일 YYYYMMDD(★ EX4 ㉰ in_force_on — 없으면 문서 시행일자)."""
    dates = tag_dates(tags)
    art = art_tuple(key)
    if not dates or art is None:
        return "undated", None, False
    if blocks is None:
        return "no_addenda", None, False
    pub = max(dates)
    same = [b for b in blocks if b.pub == pub]
    if not same:
        return "no_block", None, False
    got = [b.date_of(art) for b in same]
    named = [d for d, nm in got if nm]
    ds = named if named else [d for d, _nm in got]
    if any(d is None for d in ds):
        return "unparsed", None, False
    sides = {str(d) > base for d in ds}
    if len(sides) > 1:
        return "ambiguous", None, False
    d = max(str(x) for x in ds)
    other = not named and any(b.other_proviso for b in same)
    return ("not_in_force" if sides == {True} else "in_force"), d, other


#: ★ EX5 R2′(ex-item-8 — 계약 §22.32.11 ③④): anchor 의 머리 조 열쇠 — 「제13조 ④」·「제34조 ② 3.」·「제62조 1.」(조 바로 아래 호)·「제7조 <16>」·
#: 「제10조 ① 6. 다.」 → 그 조. 조 열쇠와 그 아래 자리는 원천 anchor 에서 띄어 씀 — 띄어쓰기를 지우기 **전에** 가름(「제270조의2 3.」을 지운 뒤
#: 「제270조의23.」으로 읽으면 다른 조). 「제N조의M」은 다른 조(「의」 까지 한 열쇠) · 장·절 머리(「제1장 총칙」)는 조 머리가 아니라 그대로
TAG_ANCHOR_ART = re.compile(r"^\s*(제\s*\d+\s*조(?:\s*의\s*\d+)?)(?=\s|$)")


def anchor_article(anchor: str) -> str:
    """꼬리표 anchor → 그 조 열쇠(띄어쓰기 뺌). 조 머리 꼴이 아니면 anchor 의 띄어쓰기만 뺀 것(어느 조 열쇠와도 안 맞음 — 옛 동작)."""
    m = TAG_ANCHOR_ART.match(anchor)
    return (m.group(1) if m is not None else anchor).replace(" ", "")


def article_tags(meta: Mapping[str, Any]) -> dict[str, str]:
    """㉮ — 조 열쇠(띄어쓰기 뺌) → 그 조의 꼬리표 글(metadata.amend_tags 의 reference_field·inline_tag 를 원천 차례로 이음).
    ★ EX5 R2′(ex-item-8 — §22.32.11 ③④ · D2-0786 ① (b) 조 단위): 본문 안 꼬리표의 anchor 가 항·호(「제13조 ④」·「제34조 ② 3.」)여도
    그 조의 것으로 봄 — 어느 항이든 시행 전이면 그 조째 뺌(옛 ex-item-7 = anchor 가 조 열쇠 그대로인 것만)."""
    refs: dict[str, str] = {}
    for t in meta.get("amend_tags") or []:
        if t.get("kind") in TAG_KINDS:
            k = anchor_article(str(t.get("anchor") or ""))
            refs[k] = refs.get(k, "") + str(t.get("tag") or "")
    return refs


def law_in_force(
    doc: Mapping[str, Any],
    addenda: Mapping[str, Any] | None,
    arts: Sequence[CF.Art],
    in_force_on: str | None = None,
) -> dict[str, tuple[str, str | None, bool]]:
    """법령 문서 하나의 조 열쇠 → article_in_force 결과. 기준일 = in_force_on(YYYY-MM-DD — ★ EX4 ㉰) · 없으면 문서 src.시행일자."""
    meta = doc.get("metadata") or {}
    eff = str((meta.get("src") or {}).get("시행일자") or "")
    base = in_force_on.replace("-", "") if in_force_on else eff
    refs = article_tags(meta)
    blocks = addenda_blocks(str(addenda.get("text") or "")) if addenda is not None else None
    return {
        a.key: article_in_force(a.key, refs.get(a.key.replace(" ", "")), blocks, base) for a in arts
    }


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
