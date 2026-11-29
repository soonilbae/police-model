# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, RUF001 — 모듈 한 글자 별칭(B·BL·E·X) · 한글 문장부호
"""`exam_pool` 의 몸 — 원천 하나 → 기출꼴 보기의 참 후보 문장 풀(`exam_pool_jsonl`, docs/tools/trainset.md §22.22.1 · 계약 판 4).

법령·판례는 `exam` 의 참 문장 함수(`exam.law_material`·`exam.prec_material` — 규칙 판 `ex-true-5`)를 그대로 부르고,
교재·매뉴얼은 새 자르기 규칙 `ex-true-tb-1`(아래 `tb_*`). 문장마다 주제·과목·앞뒤 문장·같은 범위 이웃 8(글자 3-그램 자카드)을 붙인다.
순수 함수 `build(...)` — 같은 입력이면 같은 결과(사후 검사 `trainset.exam_pool_rederive` 가 다시 부름). `exam_gen` 도 같은 재료 함수를 부른다(규칙 한 벌).
"""

from __future__ import annotations

import bisect
import hashlib
import heapq
import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from . import boundary as B
from . import build as BL
from . import exam as E
from . import examrules as X
from . import poolcur as PC

# ───────────────────────────── 판 · 상수(계약 상수 — 고치면 판 올림) ─────────────────────────────

TB_VERSION = "ex-true-tb-2"  # tb-2(EG2b): 경찰 밖 문서 제외 표 EX_DOC_OUT_V1(버림 이름 domain_out — D2-0703 ②) · 주제 글 끝 각주 번호 뗌
#: 풀 규칙 판 — ex-pool-2(EG-fix — examgen.md §20.12 ④ 차례 2·3): 풀 전용 거름(poolcur — 법령 조 단위 시행 · 판례 개정표 대조 · 교재·매뉴얼 낡은 조직명 ·
#: 지시어·사건 사실 문장). 참 문장 함수(ex-true-5 · ex-true-tb-2)와 규칙판 경로는 그대로
POOL_VERSION = PC.POOL_RULE
#: 원천 → 풀 갈래(norm = 조 단위 · case = 사건 단위 · text = 교재·매뉴얼 문단 단위). 수사 교재(사건기록 2편)는 밖(examgen.md §3 — 가명 사건 하나의 사실)
POOL_SOURCES: Mapping[str, str] = {
    "law": "norm",
    "precedent": "case",
    "police_textbook": "text",
    "police_manual": "text",
}
#: 경찰 밖 문서(교재·매뉴얼 원천 — 문서째 참 후보에서 뺌, 버림 이름 `domain_out`). 판정 기준(D2-0703 ② 조율자 처분 「기업회계기준 등 경찰 밖 매뉴얼 문서 제외」 +
#: ① 「지금 한국 경찰·법 제도에 대한 사실 진술」): 문서 전체의 주제가 ⓐ 경찰 업무·경찰이 집행·적용하는 법령이 아닌 다른 분야의 일반 지식·다른 기관(기업 포함) 업무 해설이거나
#: ⓑ 외국 경찰·외국 법제 문서(번역 훈령 — 한국 제도로 읽히는 문장이 됨)이거나 ⓒ 장비 기술 규격서·제품 사용설명서인 것(data-engineer EG2b 검증이 ⓑⓒ 를 더 찾음). 경찰 내부 회계(경무 — manual1349 회계실무)·
#: 경찰관용 민사 지식(manual80·1158 등 — 수사 민원 상담)·과학수사 기법은 남김. 근거 = EG2b 매뉴얼 1,283 문서 전수 훑기(경찰 낱말 밀도 낮은 차례 60 + 풀 기여 상위 90
#: 머리 글·풀 문장 표본 3 눈 확인 — docs/tools/trainset.md §22.28). 열쇠 = 정제 문서 id(파일 이름까지 — 같은 이름이 다른 폴더에 생겨도 섞이지 않게)
_MN = "md:policecorpus/manual/경찰매뉴얼/"
EX_DOC_OUT_V1: Mapping[str, str] = {
    _MN + "manual780.pdf": "기업회계기준 전문(한국회계기준원) — 회계 기준",
    _MN + "manual1346.pdf": "회계 원리·감사·세무 교재 — 회계 일반",
    _MN + "manual1347.pdf": "manual1346 과 같은 바이트 — 회계 일반",
    _MN + "manual708.pdf": "손익계산서 강의 — 회계 원리",
    _MN + "manual709.pdf": "회계의 순환과정 강의 — 회계 원리",
    _MN + "manual710.pdf": "거래의 식별 강의 — 회계 원리",
    _MN + "manual711.pdf": "분개·계정기입 강의 — 회계 원리",
    _MN + "manual1345.pdf": "대차대조표·자산 개념 설명 글 — 회계 원리",
    _MN + "manual742.pdf": "정부 의전 편람(행사 좌석·국기 의례) — 일반 행정 의전",
    _MN + "manual745.pdf": "교통신호기용 무정전전원장치 표준규격서 — 전기 설비 기술 규격",
    _MN + "manual392.pdf": "장사(葬事) 업무 안내(보건복지부) — 장사 행정",
    _MN + "manual798.pdf": "무연고자 사망 시 상속재산 처리절차 안내서 — 구청·상속 실무",
    _MN + "manual777.pdf": "금융실명거래 업무해설(은행연합회 — 금융회사 종사자용) — 금융 업무",
    _MN + "manual698.pdf": "생활법령정보 신용카드 — 소비자 생활법령",
    _MN + "manual373.pdf": "구글 수사기관 요청 연락처 안내(영문) — 외국 기업 절차",
    _MN + "manual587.pdf": "트위터 법집행 기관 가이드라인 — 기업 절차",
    _MN + "manual1197.pdf": "영국 비밀수사기법 법적기반 개관 — 외국 법제",
    **{
        _MN + f"manual{n}.pdf": "미국 워싱턴 메트로폴리탄 경찰청(MPD) 훈령 번역 — 외국 경찰"
        for n in (1204, 1205, 1206, 1207, 1209, 1210, 1211, 1212, 1213)
    },
    _MN + "manual1220.pdf": "음주측정기(부러-Ⅱ) 사용설명서 — 제품 설명서",
    _MN + "manual1221.PDF": "음주측정기(Lion alcolmeter) 사용설명서 — 제품 설명서",
    _MN + "manual1222.PDF": "음주측정기 작동법 — 제품 설명서",
    _MN + "manual677.pdf": "LED 교통신호등 표준지침 — 장비 기술 규격(manual745 와 같은 처분)",
}
#: 추출이 깨진 문장(낱 점·쉼표가 어절 사이에 낌 · 조사 「가」로 시작 — 「상황을 . 종결시킬 . ,」) → `broken_text`(EG2b — data-engineer 검증: 교재 「경찰 삼단봉 교범」 112 중 71 등)
TB_BROKEN = re.compile(r"\s[.,]\s|^가 ")
NEIGHBORS = 8
NGRAM = 3
#: 과목 닫힌 목록(계약 상수 EG_SUBJECTS_V1 — §22.22.1 ③)
EG_SUBJECTS_V1: tuple[str, ...] = (
    "헌법", "경찰학", "형사법", "형법", "형사소송법", "경찰행정학", "경찰실무", "범죄학", "그 밖",
)  # fmt: skip
#: 법령 ID → 과목(자기 이름 과목)
EG_LAW_SUBJECT_V1: Mapping[str, str] = {"001692": "형법", "001671": "형사소송법", "001444": "헌법"}
#: 행정 일반법 → 경찰학(경찰 조직·작용 법령 = 출제 법령 목록 칸 「소관경찰청」 = 1 도 경찰학)
EG_ADMIN_GENERAL_V1: Mapping[str, str] = {
    "001218": "행정소송법",
    "001242": "국가배상법",
    "001357": "공공기관의 정보공개에 관한 법률",
    "001362": "행정절차법",
    "001363": "행정심판법",
    "010592": "질서위반행위규제법",
    "011357": "개인정보 보호법",
    "014041": "행정기본법",
}
#: 교재(책 이름 = 정제 문서 id 의 파일 이름) → 과목 — 초안(EG1). 확정은 규칙표 검수 선례(D2-0520 ① — 두 에이전트 행마다 대조)
EG_BOOK_SUBJECT_V1: Mapping[str, str] = {
    "경찰학개론": "경찰학",
    "경찰경무론": "경찰행정학",
    "강력범죄수사론": "경찰실무",
    "지능범죄수사론": "경찰실무",
    "수사학개론": "경찰실무",
    "교통사고수사론": "경찰실무",
    "안보수사론": "경찰실무",
    "온라인플랫폼과 통신데이터 수사": "경찰실무",
    "온라인플랫폼과 경제범죄": "경찰실무",
    "경찰경비론": "경찰실무",
    "경찰 삼단봉 교범": "경찰실무",
    "재난과경찰": "경찰실무",
    "경찰교통론": "경찰실무",
    "교통 형사판례 연구": "경찰실무",
    "생활안전과 경찰활동": "경찰실무",
    "외사경찰활동": "경찰실무",
    "국제경찰론": "경찰실무",
    "국제치안협력론": "경찰실무",
    "국가정보와 경찰활동": "경찰실무",
    "북한학": "경찰실무",
    "국가보안법 조문별해설": "경찰실무",
    "범죄자 프로파일링에 대한 이해": "범죄학",
    "데이터와 법": "그 밖",
    "국제개발협력의 이해": "그 밖",
}
MANUAL_SUBJECT = "경찰실무"
MANUAL_TOPIC = "경찰 업무"
TOPIC_MAX = 30

# ── 교재·매뉴얼 자르기 ex-true-tb-1(§22.22.1 ②) ──
#: 표 줄 · 그림·표 제목 줄(「<그림 N>」·「[표 N]」·「그림 N」 머리)
TB_CAPTION = re.compile(r"^\s*[<\[〈【(]?\s*(?:그림|표)\s*[\dⅠ-Ⅹ][\d\-.]*")
#: 목록 머리표(①·1.·1)·가.·(1)·-·•·○·□·ㅇ) — 떼고 뒤 글을 문장으로
TB_MARK = re.compile(
    r"^\s*(?:[①-⑳⑴-⒇](?:\s*)|(?:\d+(?:\.\d+)+\.?|\d{1,2}\.(?!\d)|\d{1,2}\)|[가-하]\.|[가-하]\)|[A-Z]\.|\(\d{1,2}\)|\([가-하]\)|\([a-z]\)|[-•○□ㅇ])\s+)"
)
#: 같은 머리표 — 조각 머리(문서 좌표 pos 부터) 대조용(「^」 없음)
TB_MARK_AT = re.compile(TB_MARK.pattern[1:])
#: 교재 덧붙임 지시어·이음말(문장 머리) — EX_ANAPHORA_TB_V1
EX_ANAPHORA_TB_V1: tuple[str, ...] = (
    "예컨대", "예를 들어", "즉", "그러나", "하지만", "반면", "특히", "이를", "이것", "그것", "첫째", "둘째", "셋째",
    # ★ EG1 눈 확인(교재 30 — 「이는 …」·「그리하여 …」·「왜냐하면 …」 머리) — 계약 목록과 같은 뜻 낱말(설계 범위 안)
    "이는", "이와", "이로", "이들", "그는", "그들", "그리하여", "왜냐하면", "그래서", "이렇게", "이같이", "아울러", "그 결과",
    "이후", "마찬가지로", "다시 말해", "다시 말하면", "그런", "이런", "이처럼", "그렇기 때문에",
)  # fmt: skip
#: ★ EG1 문장 안 「이 법·이 영·이 규칙」(어디서든) — 책 문장의 「이 법」은 어느 법인지 모름 → not_self_contained(법령 run 의 머리 예외와 다름)
TB_THIS_LAW = re.compile(r"(?<![가-힣])이\s*(?:법률|법|영|규칙)(?=[은는이가을를의에과와도로만]|\s)")
#: ★ EG1 사건 고유 인물(「김 씨는」·甲·乙·「피신청인은」) → case_ref(D2-0464 사건 고유의 이름은 묻지 않음 — 교재의 사례·기사 서술)
TB_CASE = re.compile(
    r"(?<![가-힣])[가-힣]\s?씨(?:는|가|의|에게|와|도|를|로부터)|[甲乙丙丁戊]|(?<![가-힣])피?신청인(?:은|이|의|에게)"
    r"|(?<![A-Za-z0-9])[A-Z]\s?(?:씨|병원|회사|은행|업체|학교|아파트|빌라|모텔|군|양)(?![A-Za-z])"  # 「A병원」·「B씨」 가명(매뉴얼 눈 확인)
    r"|(?<![A-Za-z0-9])[A-Z](?=[가-힣]{1,4}(?:은|는|이|가|의|에게|를|을)(?![가-힣]))"  # 「B교수는」 가명
)
#: ★ EG1 주제어 없음(「…하는 작용이다.」·「…를 마련한다.」 꼴 — 무엇에 관한 말인지 앞 문장·머리줄에 기댐) — 마지막 어절(술어) 앞에 주제 표지(은·는·이란·란)가
#: 붙은 어절이 없으면 not_self_contained. 동사·형용사 관형형(「…하는」·「같은」)과 「…에는·…에서는·경우에는」(주어 생략 틀)은 주제 표지로 세지 않음
TOPIC_NUN_NOT = frozenset("하되있없않지주내르키히추두드다라오리시쓰세")
#: 「…이는」 동사 관형형(「어린이는·차이는」 같은 이름씨는 주제로 셈)
TOPIC_I_NUN_NOT = (
    "보이는",
    "쓰이는",
    "놓이는",
    "높이는",
    "줄이는",
    "붙이는",
    "쌓이는",
    "모이는",
    "섞이는",
    "속이는",
    "먹이는",
    "죽이는",
)
TOPIC_EUN_NOT = frozenset(
    ("같은", "많은", "높은", "낮은", "좋은", "적은", "작은", "넓은", "깊은", "짧은", "받은", "얻은", "찾은", "읽은", "맡은", "입은",
     "남은", "늦은", "젊은", "옳은", "밝은", "맑은", "검은", "앉은", "믿은", "들은", "놓은", "넣은", "잃은", "묶은", "얇은", "굵은")
)  # fmt: skip
TOPIC_FRAME_NOT = ("에는", "에게는", "로는", "때는", "경우는")
#: 주제 표지처럼 끝나지만 이음말인 어절
TOPIC_WORD_NOT = frozenset(("또는", "혹은", "그러나는", "다만은"))


def has_topic(st: str) -> bool:
    """마지막 어절 앞에 주제 표지 어절(명사 + 은·는 · …이란·란 · 「…라 함은」)이 있나."""
    if re.search(r"(?:이라|라)\s*함은", st) or re.search(r"[가-힣]\s+(?:역시|또한)\s", st):
        return True
    for w in st.split()[:-1]:
        w = w.strip(",·:;\"'“”‘’()[]「」『』<>")
        if len(w) < 2:
            continue
        if w.endswith(("이란", "란")) and len(w) > 2:
            return True
        if w.endswith(TOPIC_FRAME_NOT) or w in TOPIC_WORD_NOT:
            continue
        if w.endswith("는") and w[-2] not in TOPIC_NUN_NOT and not w.endswith(TOPIC_I_NUN_NOT):
            return True
        if w.endswith("은") and w not in TOPIC_EUN_NOT:
            return True
    return False


_PART = r"(?:[은는이가을를의에과와도로만서들]|(?![가-힣]))"
#: 책 안 지시(문장 어디든) → doc_ref. 「후술·전술」은 뒤 글자를 보지 않음(「후술한다」)
TB_DOC_REF = re.compile(
    r"(?<![가-힣])(?:"
    r"(?:앞서|위에서|위의|아래|필자|저자|그림|표|사례|본\s*장|이\s*장|이\s*절|이\s*책|본\s*교재)" + _PART
    + r"|다음과\s*같이|후술|전술)"
)  # fmt: skip
#: 저자 의견 꼬리 → opinion
TB_OPINION = re.compile(
    r"(?:생각된다|바람직하다|필요가\s*있다|할\s*것이다|여겨진다|보인다|흥미롭다"
    r"|만하다|기대된다|주목된다|전망이다|예상된다|보여진다|판단된다|문제된다|문제가\s*된다)\.$"  # ★ EG1 눈 확인 — 같은 뜻 꼬리(설계 범위 안)
)
#: 시점 매인 문장(4 자리 연도 + 년(도) · 현재·최근·올해·작년) → time_bound
TB_TIME = re.compile(
    r"\d{4}\s*년|(?<![가-힣])(?:현재|최근|올해|작년|향후)|[’']\d{2}(?=\s*[.~년월])|\d{4}\s*\.\s*\d{1,2}\s*(?:\.|월)"
)  # ★ EG1 「’12. 5. 23.」·「’14~’21년」 줄인 연도 · 「2022. 10월」·「2019. 3. 1.」 날짜 · 「향후」
#: ★ EG1 지난 일 서술(「…였다.·…했다.·…됐다.」 끝맺음) → past_event — 사건·연혁·사례 서술은 법·실무 지식의 참 보기가 아님(눈 확인 교재 30 중 4)
TB_PAST = re.compile(r"(?:었|았|였|했|됐|겠)(?:다|습니다)\.$")


def past_tense(st: str) -> bool:
    """끝 「…다.」·「…습니다.」 앞 글자의 받침이 ㅆ(「나타났다」·「보고받지 못했다」·「하였습니다」) — 지난 일 서술."""
    for tail in ("습니다.", "다."):
        if st.endswith(tail) and len(st) > len(tail):
            ch = st[-len(tail) - 1]
            return (
                "가" <= ch <= "힣" and (ord(ch) - 0xAC00) % 28 == 20 and ch != "있"
            )  # 「있다」는 지금
    return False


#: ★ EG1 통계·현황(숫자 넷 이상 — 「…218.4(597건 /273,364명×100,000)로 전국 평균 124.1…」) → time_bound(통계·현황은 바뀜 — 조사 문서 §3.3)
TB_NUMS = re.compile(r"\d+(?:[.,]\d+)*")
TB_STATS_MIN = 4
#: ★ EG1 책 문맥이 숨은 주어인 책 — 문장에 그 문맥 낱말이 없으면 not_self_contained(「북한학」의 북한 법·규약 서술은 문맥 없이 읽으면 우리 법처럼 읽힘)
EG_BOOK_CONTEXT_V1: Mapping[str, re.Pattern[str]] = {
    "북한학": re.compile(r"북한|북측|조선|김일성|김정일|김정은|로동당|노동당|인민|평양"),
}
#: ★ EG1 인용 선전 글(「미제의 남조선강점은 … 기본장애입니다」 — 북한 문헌의 말을 그대로 옮긴 문장은 사실 진술이 아님) → not_self_contained
TB_QUOTED_PROPAGANDA = re.compile(r"남조선|미제|원쑤|수령님|어버이|우리 조국|우리 공화국|령도")
#: ★ EG1 앞 문장에 기댄 끝맺음(「…때문이다.」 — 앞 문장의 까닭) · 법령 조·호 지시(「본 호·본 조·동 조·동 법」)
TB_BACK_END = re.compile(
    r"때문이다\.$|(?<![가-힣])(?:본|동|같은)\s*(?:호|조|항|법)(?=[은는이가을를의에과와도로만]|\s)"
)
#: 조문 번호 든 문장 → statute_ref_tb
TB_ARTICLE = re.compile(r"제\s*\d+\s*조")
#: 교재 문장 버림 이름(판정 차례) — 경계·변경 판례 이름은 exam.SENT_DROPS 앞머리와 같음
TB_DROPS: tuple[str, ...] = (
    "domain_out", "not_body", "not_sentence", "length_out", "broken_text", "not_self_contained", "doc_ref", "opinion", "time_bound", "past_event",
    "statute_ref_tb", "case_ref", "list_header", "old_law", "duplicate_sentence",
)  # fmt: skip
#: 풀 장부 이름(고정 차례) — 경계 → 참 문장 규칙(법령·판례 ∪ 교재) → 표시 겹 → 주제 작음 → 과목 몫
POOL_DROPS: tuple[str, ...] = tuple(
    dict.fromkeys(
        [
            *E.SENT_DROPS[: E.SENT_DROPS.index(X.TRUE_DROPS[0])],
            *X.TRUE_DROPS,
            *TB_DROPS,
            "marked",
            *PC.POOL2_DROPS,
            "group_too_small",
            "subject_quota",
        ]
    )
)
#: 주제 머리줄 — 2 단계 이하(편·장·절·로마 숫자 머리, 또는 md 1 단계 「# 」 머리) — 정제 md 에는 「## 」가 없고 나머지 머리가 모두 「### 」라 번호 꼴로 단계를 읽음
TOPIC_HEAD = re.compile(r"^(?:제\s*\d+(?:\s*-\s*\d+)*\s*[편장절]|[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]+\s*\.|[IVX]+\s*\.)")
HEAD_NUM = re.compile(
    r"^(?:제\s*\d+(?:\s*-\s*\d+)*\s*[편장절관]\.?|[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]+\s*\.?|[IVX]+\s*\.|\d+(?:-\d+)*\s*\.|\d+\)|\(\d+\)|[가-하]\.|[①-⑳])\s*"
)
SENT_END = X.SENT_END
#: 머리 끝 각주 번호(글자 바로 뒤 1~3 자리 숫자 + 「)」) — 「제1장)」 같은 번호 머리는 HEAD_NUM 이 앞에서 뗌
TOPIC_FOOTNOTE = re.compile(r"(?<=[가-힣A-Za-z」』])\d{1,3}\)$")


def book_name(doc: Mapping[str, Any]) -> str:
    """교재 이름 = 정제 문서 id 의 파일 이름(확장자 뺌, NFC)."""
    base = str(doc["id"]).rsplit("/", 1)[-1]
    base = base[:-4] if base.lower().endswith(".pdf") else base
    return unicodedata.normalize("NFC", base)


def subject_of_law(law_id: str, police_jur: frozenset[str]) -> str:
    if law_id in EG_LAW_SUBJECT_V1:
        return EG_LAW_SUBJECT_V1[law_id]
    if law_id in police_jur or law_id in EG_ADMIN_GENERAL_V1:
        return "경찰학"
    return "그 밖"


def tb_reason(st: str, context: re.Pattern[str] | None = None) -> str | None:
    """ex-true-tb-1 ②~④ — 교재·매뉴얼 문장 버림 이름(차례대로) 또는 None. 법령의 「이 법」 머리 예외는 두지 않음(책 문장의 「이 법」은 어느 법인지 모름)."""
    if not st.endswith("다."):
        return "not_sentence"
    if not X.EX_LEN_V1[0] <= len(st) <= X.EX_LEN_V1[1]:
        return "length_out"
    if TB_BROKEN.search(st):
        return "broken_text"
    head = st.lstrip("\"'“‘「『(（[ ")
    if X.ARGUMENT_MARK.match(head) or X.ARGUMENT_MARK.match(st):
        return "not_self_contained"
    for w in (*X.EX_ANAPHORA_V1, *EX_ANAPHORA_TB_V1):
        if head.startswith(w) and (
            len(w) > 1 or len(head) == len(w) or not ("가" <= head[len(w)] <= "힣")
        ):
            return "not_self_contained"
    if X.REFERS_BACK_END.search(st):
        return "not_self_contained"
    if re.match(r"제\s*\d+\s*항", head) or X.refers_same_article(st):
        return "not_self_contained"
    if (
        TB_THIS_LAW.search(st)
        or not has_topic(st)
        or (context is not None and not context.search(st))
        or TB_BACK_END.search(st)
        or TB_QUOTED_PROPAGANDA.search(st)
    ):
        return "not_self_contained"
    if TB_DOC_REF.search(st):
        return "doc_ref"
    if TB_OPINION.search(st):
        return "opinion"
    if TB_TIME.search(st) or len(TB_NUMS.findall(st)) >= TB_STATS_MIN:
        return "time_bound"
    if TB_PAST.search(st) or past_tense(st):
        return "past_event"
    if TB_ARTICLE.search(st):
        return "statute_ref_tb"
    if any(w in st for w in X.EX_CASE_REF_V1) or TB_CASE.search(st):
        return "case_ref"
    if any(X.nz(w) in X.nz(st) for w in X.EX_LIST_HEADER_V1):
        return "list_header"
    if X.CD.OLD_LAW.search(st):
        return "old_law"
    return None


@dataclass(frozen=True)
class Piece:
    """교재·매뉴얼 문장 조각 — 문서 좌표 [start, end) · 문단 번호 · 본문 줄인가 · 주제(머리줄 위치 · 글)."""

    start: int
    end: int
    para: int
    body: bool
    topic_at: int  # 주제 머리줄의 문서 좌표(-1 = 머리줄 없음)
    topic: str


def topic_text(head: str) -> str:
    h = unicodedata.normalize("NFC", head).strip()
    # ★ EG1 머리줄 안에 붙은 다음 머리(「현장성 범죄 수사### 1. 초동수사」 — 추출 흔적) · 머리의 표 칸 금(「| 교통안전표지」)
    h = h.split("#", 1)[0].strip().lstrip("|·-•*: ").strip()
    h = HEAD_NUM.sub("", h, count=1).strip()
    # ★ EG2b 머리 끝에 붙은 각주 번호(「마약범죄 수사123)」 — 교재 풀 문장 672 의 주제 글, 발문에 그대로 나옴)
    h = TOPIC_FOOTNOTE.sub("", h).strip()
    return " ".join(h.split())


def tb_pieces(text: str, fallback: str) -> list[Piece]:
    """문서 글 → 문장 조각(본문 줄은 목록 머리표를 뗀 뒤 「다.」 + 공백으로 나눔 · 남은 글도 조각). 빈 줄이 문단을 가름."""
    out: list[Piece] = []
    para = 0
    gap = True
    pos = 0
    t_at, t_txt = -1, fallback
    for ln in text.split("\n"):
        ls, le = pos, pos + len(ln)
        pos = le + 1
        if not ln.strip():
            gap = True
            continue
        if gap:
            para += 1
            gap = False
        hm = re.match(r"^(#+)\s+(.*)$", ln)
        if hm:
            h = hm.group(2).strip()
            if len(hm.group(1)) == 1 or TOPIC_HEAD.match(h):
                tt = topic_text(h)
                t_at = ls
                t_txt = (
                    tt if tt and len(tt) <= TOPIC_MAX and re.search(r"[가-힣]", tt) else fallback
                )
            body = False
            s = ls + hm.start(2)
        elif "|" in ln or TB_CAPTION.match(ln):
            body = False
            s = ls
        else:
            body = True
            m = TB_MARK.match(ln)
            s = ls + (m.end() if m else 0)
        i = s
        for em in SENT_END.finditer(text, s, le):
            out.append(_piece(text, i, em.end(), para, body, t_at, t_txt))
            i = em.end()
        if text[i:le].strip():
            out.append(_piece(text, i, le, para, body, t_at, t_txt))
    return [p for p in out if p.end > p.start]


def _piece(text: str, s: int, e: int, para: int, body: bool, t_at: int, t_txt: str) -> Piece:
    while s < e and text[s].isspace():
        s += 1
    if body:  # ★ EG1 줄 가운데의 목록 머리표(「… 수행한다. ② 군관할지역 : …」) — 조각 머리에서도 뗌
        m = TB_MARK_AT.match(text, s, e)
        if m is not None:
            s = m.end()
    while e > s and text[e - 1].isspace():
        e -= 1
    return Piece(s, e, para, body, t_at, t_txt)


# ───────────────────────────── 재료 ─────────────────────────────


@dataclass
class PoolCand:
    """풀 후보 문장 — exam 의 참 문장 후보(_Cand) + 갈래·과목·범위·앞뒤 문장."""

    origin: X.Origin
    text: str
    family: str
    topic_key: str
    topic_text: str
    law: str  # 근거 표기 이름(법령 이름 · 교재 이름 · 판례·매뉴얼 "")
    loc: str
    subject: str
    scope: str  # 이웃·대조 범위 열쇠
    ec_key: str
    prev: str = ""
    next: str = ""


@dataclass
class Material:
    """원천 하나의 재료 — 후보(경계·참 문장 규칙을 지난 것) · 범위 → 문장(열쇠, 글) · 대조 재료(EditCtx) · 장부."""

    family: str
    cands: list[PoolCand]
    scopes: dict[str, list[tuple[str, str]]]
    ecs: dict[str, X.EditCtx]
    o: E.ExamBuilt
    sample: dict[str, Any] | None = None


def _key(doc_id: str, s: int, e: int) -> str:
    return f"{doc_id}#{s}-{e}"


def _same_para(text: str, a: tuple[int, int], b: tuple[int, int]) -> bool:
    gap = text[a[1] : b[0]]
    return "\n" not in gap and X.HOLDING_ITEM.search(gap) is None


def _prev_next(text: str, spans: Sequence[tuple[int, int]], i: int) -> tuple[str, str]:
    p = (
        text[spans[i - 1][0] : spans[i - 1][1]]
        if i > 0 and _same_para(text, spans[i - 1], spans[i])
        else ""
    )
    n = (
        text[spans[i + 1][0] : spans[i + 1][1]]
        if i + 1 < len(spans) and _same_para(text, spans[i], spans[i + 1])
        else ""
    )
    return p, n


def material(
    ein: E.ExamIn,
    bd: B.Boundary,
    *,
    seed: int,
    limit: int | None,
    input_is_sample: bool,
    in_force_on: str | None,
) -> Material:
    """원천 하나 → 풀 재료. 법령·판례 = exam 의 재료 함수 그대로(같은 버림 장부), 교재·매뉴얼 = ex-true-tb-1."""
    o = E.ExamBuilt()
    src = E.source_of(ein.docs)
    fam = POOL_SOURCES.get(src or "")
    if fam is None:
        return Material("", [], {}, {}, o)
    docs = sorted(ein.docs, key=lambda d: str(d["id"]))
    took, sample = BL.sample_docs(docs, limit, input_is_sample)
    take = {str(d["id"]) for d in took} if limit is not None else None
    if fam == "norm":
        m = _law(ein, bd, o, take, seed, in_force_on)
    elif fam == "case":
        m = _prec(ein, bd, o, take, seed)
    else:
        m = _text(ein, bd, o, take, src or "")
    m.sample = sample
    return m


def _law(
    ein: E.ExamIn,
    bd: B.Boundary,
    o: E.ExamBuilt,
    take: set[str] | None,
    seed: int,
    in_force_on: str | None,
) -> Material:
    cands, ecs, _per_art = E.law_material(ein, bd, o, take, seed, in_force_on)
    lds = {str(d["id"]): X.LawDoc.of(d) for d in ein.docs if str(d["id"]) in ecs}
    scopes: dict[str, list[tuple[str, str]]] = {}
    pn: dict[str, tuple[str, str]] = {}
    for did, ld in lds.items():
        assert ld is not None
        ss = E._law_sents(ld)  # noqa: SLF001 — 같은 도구의 문장 함수(규칙 한 벌)
        scopes[did] = [(_key(did, s.start, s.end), ld.text[s.start : s.end]) for _a, s in ss]
        for i, (a, s) in enumerate(ss):
            p = (
                ld.text[ss[i - 1][1].start : ss[i - 1][1].end]
                if i > 0 and ss[i - 1][0].key == a.key and ss[i - 1][1].para == s.para
                else ""
            )
            n = (
                ld.text[ss[i + 1][1].start : ss[i + 1][1].end]
                if i + 1 < len(ss) and ss[i + 1][0].key == a.key and ss[i + 1][1].para == s.para
                else ""
            )
            pn[_key(did, s.start, s.end)] = (p, n)
    out = []
    for c in cands:
        k = c.origin.key
        p, n = pn.get(k, ("", ""))
        out.append(
            PoolCand(c.origin, c.text, "norm", c.topic_key, c.topic_text, c.law, c.loc,
                     subject_of_law(c.topic_key, ein.police_jur), c.ec_key, c.ec_key, p, n)
        )  # fmt: skip
    return Material("norm", out, scopes, ecs, o)


def prec_rows(ein: E.ExamIn) -> dict[str, tuple[str, X.LawDoc]]:
    """판례 문서 → (주제 열쇠, 주제 법령 문서) — exam.prec_material 의 범위 판정과 같은 함수(형사·일반행정 · 참조조문 목록 안 첫 조)."""
    laws = E._law_index(ein.statute_docs, ein.listed)  # noqa: SLF001
    out: dict[str, tuple[str, X.LawDoc]] = {}
    for d in sorted(ein.docs, key=lambda x: str(x["id"])):
        meta = d.get("metadata") or {}
        if (
            meta.get("doc_kind") != "precedent"
            or (meta.get("src") or {}).get("사건종류명") not in E.PREC_KINDS
        ):
            continue
        t = X.precedent_topic(d, laws, ein.listed)
        if isinstance(t, tuple):
            out[str(d["id"])] = (t[0], t[2])
    return out


def _prec(
    ein: E.ExamIn, bd: B.Boundary, o: E.ExamBuilt, take: set[str] | None, seed: int
) -> Material:
    cands, ecs, _x = E.prec_material(ein, bd, o, take, seed)
    rows = prec_rows(ein)
    texts = {str(d["id"]): str(d.get("text") or "") for d in ein.docs if str(d["id"]) in rows}
    scopes: dict[str, list[tuple[str, str]]] = defaultdict(list)
    pn: dict[str, tuple[str, str]] = {}
    law_done: dict[str, list[tuple[str, str]]] = {}
    topic_law: dict[str, X.LawDoc] = {}
    for did in sorted(rows):
        tk, ld = rows[did]
        topic_law.setdefault(tk, ld)
        t = texts[did]
        spans = X.holding_sentences(t)
        for i, (s, e) in enumerate(spans):
            scopes[tk].append((_key(did, s, e), t[s:e]))
            pn[_key(did, s, e)] = _prev_next(t, spans, i)
    for tk in sorted(scopes):
        ld = topic_law[tk]
        if ld.id not in law_done:
            law_done[ld.id] = [
                (_key(ld.id, s.start, s.end), ld.text[s.start : s.end])
                for _a, s in E._law_sents(ld)
            ]  # noqa: SLF001
        scopes[tk] += law_done[ld.id]
    out = []
    for c in cands:
        p, n = pn.get(c.origin.key, ("", ""))
        law_id = c.topic_key.split(":", 1)[0]
        # ★ EX1e: 주제(topic_key) = 문장 단위 조(ex-item-4) · 이웃·대조 범위(scope) = 문서 단위 장(pool_key — ex-item-3 까지의 주제 그대로)
        out.append(
            PoolCand(c.origin, c.text, "case", c.topic_key, c.topic_text, "", "",
                     subject_of_law(law_id, ein.police_jur), c.pool_key, c.ec_key, p, n)
        )  # fmt: skip
    return Material("case", out, dict(scopes), ecs, o)


def _text(
    ein: E.ExamIn, bd: B.Boundary, o: E.ExamBuilt, take: set[str] | None, src: str
) -> Material:
    manual = src == "police_manual"
    out: list[PoolCand] = []
    scopes: dict[str, list[tuple[str, str]]] = {}
    ecs: dict[str, X.EditCtx] = {}
    for d in sorted(ein.docs, key=lambda x: str(x["id"])):
        did, text = str(d["id"]), str(d.get("text") or "")
        name = "" if manual else book_name(d)
        fallback = MANUAL_TOPIC if manual else name
        subject = MANUAL_SUBJECT if manual else EG_BOOK_SUBJECT_V1.get(name, "그 밖")
        pieces = tb_pieces(text, fallback)
        sents = [p for p in pieces if p.body and text[p.start : p.end].endswith("다.")]
        scopes[did] = [(_key(did, p.start, p.end), text[p.start : p.end]) for p in sents]
        norm_all = [X.nz(text[p.start : p.end]) for p in sents]
        ecs[did] = X.EditCtx(
            text=text,
            scope=text,
            pool_set=frozenset(norm_all),
            pool_blob="\n".join(norm_all),
            doc_text=text,
        )
        if take is not None and did not in take:
            continue
        o.docs["in_scope"] += 1
        out_of_view = (d.get("labels") or {}).get("exclude_reason") is not None
        domain_out = did in EX_DOC_OUT_V1
        by_para: dict[int, list[Piece]] = defaultdict(list)
        for p in pieces:
            by_para[p.para].append(p)
        seen: set[str] = set()
        for p in pieces:
            st = text[p.start : p.end]
            uk = f"p{p.para}"
            org = X.Origin(did, uk, p.start, p.end)
            o.sent_found += 1
            w = E._boundary(org, ein, bd, set(), out_of_view)  # noqa: SLF001
            w = w or ("domain_out" if domain_out else None)
            w = w or (None if p.body else "not_body") or tb_reason(st, EG_BOOK_CONTEXT_V1.get(name))
            w = w or E._marked(org, ein, out_of_view, o)  # noqa: SLF001
            if w is None and X.nz(st) in seen:
                w = "duplicate_sentence"
            if w is not None:
                o.sent_dropped[w] += 1
                continue
            seen.add(X.nz(st))
            sib = [q for q in by_para[p.para] if q.body]
            j = sib.index(p)
            prev = text[sib[j - 1].start : sib[j - 1].end] if j > 0 else ""
            nxt = text[sib[j + 1].start : sib[j + 1].end] if j + 1 < len(sib) else ""
            tk = f"{did}@{p.topic_at}"
            out.append(
                PoolCand(org, st, "text", tk, p.topic, name, "", subject, did, did, prev, nxt)
            )
    return Material("text", out, scopes, ecs, o)


# ───────────────────────────── 이웃 8 ─────────────────────────────


def grams(s: str) -> frozenset[str]:
    return frozenset(X.ngrams(s, NGRAM))


def neighbors(
    cands: Sequence[PoolCand], scopes: Mapping[str, Sequence[tuple[str, str]]], k: int = NEIGHBORS
) -> dict[str, list[tuple[str, str, float]]]:
    """닻마다 같은 범위 안 글자 3-그램 자카드 높은 차례 k(자기·같은 글 뺌, 같은 점수는 열쇠 sha256 순) — 정확한 상위 k
    (크기 비가 k 번째 점수보다 작은 후보는 자카드를 재지 않음 — 자카드 ≤ 작은 집합 / 큰 집합)."""
    out: dict[str, list[tuple[str, str, float]]] = {}
    prep: dict[str, tuple[list[int], list[tuple[int, str, str, frozenset[str], str]]]] = {}
    for sc in sorted({c.scope for c in cands}):
        rows = []
        for key, t in scopes.get(sc, []):
            g = grams(t)
            rows.append((len(g), key, t, g, X.nz(t)))
        rows.sort(key=lambda r: (r[0], r[1]))
        prep[sc] = ([r[0] for r in rows], rows)
    for c in cands:
        sizes, rows = prep[c.scope]
        ga = grams(c.text)
        na = len(ga)
        me = X.nz(c.text)
        key0 = c.origin.key
        heap: list[tuple[float, str, str, str]] = []  # (점수, -sha 대용 — 아래에서 정렬, 열쇠, 글)
        best: list[tuple[float, str, str, str]] = []
        lo = bisect.bisect_left(sizes, na)
        hi = lo
        left, right = lo - 1, hi

        while left >= 0 or right < len(rows):
            # 크기가 na 에 가까운 쪽부터
            pick_left = right >= len(rows) or (left >= 0 and na - sizes[left] <= sizes[right] - na)
            i = left if pick_left else right
            nb = sizes[i]
            bound = (min(na, nb) / max(na, nb)) if max(na, nb) else 0.0
            if bound < (heap[0][0] if len(heap) >= k else -1.0):
                if pick_left:
                    left = -1
                else:
                    right = len(rows)
                continue
            if pick_left:
                left -= 1
            else:
                right += 1
            _n, key, t, g, nt = rows[i]
            if key == key0 or nt == me:
                continue
            inter = len(ga & g)
            j = inter / (na + nb - inter) if (na + nb - inter) else 0.0
            if len(heap) < k:
                heapq.heappush(heap, (j, X.sha(key), key, t))
            elif j >= heap[0][0]:
                heapq.heappush(heap, (j, X.sha(key), key, t))
                best.append(heapq.heappop(heap))
        # 같은 점수(j)가 k 번째 자리 경계에 걸리면 sha 순으로 — 남은 것 + 경계 점수의 버린 것을 모아 다시 정렬
        cut = heap[0][0] if heap else 0.0
        allc = heap + [x for x in best if x[0] == cut]
        allc.sort(key=lambda x: (-x[0], x[1]))
        out[key0] = [(x[2], x[3], x[0]) for x in allc[:k]]
    return out


# ───────────────────────────── build ─────────────────────────────


@dataclass
class PoolBuilt:
    records: list[dict[str, Any]] = field(default_factory=list)
    mat: Material | None = None
    dropped: Counter[str] = field(default_factory=Counter)
    family: str = ""
    source: str = ""
    #: ex-pool-2 풀 전용 거름 결과(measure trainset.exam_pool.filter)
    filt: PC.PoolFilter | None = None


def subject_cap(cands: list[PoolCand], subj: E.Subjects, dropped: Counter[str]) -> list[PoolCand]:
    """민사·상사 법령 문장 몫 상한(§22.20 ⑯ 의 과목 몫 파라미터 그대로 — 문장 열쇠 sha256 순으로 자름)."""
    civil = sorted(
        (c for c in cands if c.topic_key.split(":", 1)[0] in subj.civil),
        key=lambda c: X.sha(c.origin.key),
    )
    if not civil or subj.civil_share_max >= 1.0:
        return cands
    rest = len(cands) - len(civil)
    sh = subj.civil_share_max
    cap = int(sh * rest / (1.0 - sh) + 1e-9)
    drop = {c.origin.key for c in civil[cap:]}
    dropped["subject_quota"] += len(drop)
    return [c for c in cands if c.origin.key not in drop]


def build(
    ein: E.ExamIn,
    bd: B.Boundary,
    *,
    seed: int,
    limit: int | None,
    input_is_sample: bool,
    subjects: E.Subjects | None,
    in_force_on: str | None,
) -> PoolBuilt:
    src = E.source_of(ein.docs) or ""
    m = material(
        ein, bd, seed=seed, limit=limit, input_is_sample=input_is_sample, in_force_on=in_force_on
    )
    pb = PoolBuilt(mat=m, family=m.family, source=src)
    if not m.family:
        return pb
    pb.dropped.update(m.o.sent_dropped)
    # ★ ex-pool-2(EG-fix — examgen.md §20.12 ④ 차례 2·3): 풀 전용 거름 — 재료 함수(material) 뒤에서만 걸러 exam_gen 의 재료 대조(pool ⊆ material)·규칙판 경로 불변
    pf = PC.apply(m.family, m.cands, ein, m.ecs, in_force_on)
    pb.filt = pf
    pb.dropped.update(pf.dropped)
    # 주제 안 서로 다른 단위가 넷 미만이면 문항을 지을 수 없음 — 풀에 넣지 않음(생성 호출 낭비 막기)
    units: dict[str, set[tuple[str, str | None]]] = defaultdict(set)
    for c in pf.keep:
        units[c.topic_key].add(c.origin.unit)
    small = {tk for tk, u in units.items() if len(u) < 4}
    keep = [c for c in pf.keep if c.topic_key not in small]
    pb.dropped["group_too_small"] += len(pf.keep) - len(keep)
    keep = subject_cap(keep, subjects or E.Subjects(), pb.dropped)
    nb = neighbors(keep, m.scopes)
    true_v = TB_VERSION if m.family == "text" else X.TRUE_VERSION
    # ★ EG1 조율자(examgen.md §16.2 ②): 문서 학습 뷰 글 sha256 — examgen 이 gen.chunk_sha256 에 옮김(문서 단위 계보)
    dsha: dict[str, str] = {}
    recs = []
    for c in keep:
        o = c.origin
        recs.append(
            {
                "id": o.key,
                "meta": {
                    "source": src,
                    "source_doc_id": o.doc_id,
                    "unit_key": o.unit_key,
                    "topic_key": c.topic_key,
                    "topic_label": topic_label(c),
                    "doc_sha256": dsha.setdefault(
                        c.ec_key, hashlib.sha256(m.ecs[c.ec_key].text.encode("utf-8")).hexdigest()
                    ),
                    "subject": c.subject,
                    "family": c.family,
                    "split": "train",
                    "exposure_key": f"{o.doc_id}#{o.unit_key or ''}",
                },
                "anchor": {"doc_id": o.doc_id, "start": o.start, "end": o.end, "text": c.text},
                "context": {"prev": c.prev, "next": c.next},
                "neighbors": [{"key": k, "text": t} for k, t, _j in nb[o.key]],
                "rules": {"true": true_v, "pool": POOL_VERSION},
            }
        )
    pb.records = sorted(recs, key=lambda r: r["id"])
    pb._nb = nb  # type: ignore[attr-defined]
    return pb


def topic_label(c: PoolCand) -> str:
    """★ EG1 조율자(examgen.md §16.2 ④) — 원천 머리 글(examgen 프롬프트 머리 재료): 법령 「<법령 이름> <조·항>」 ·
    판례 「<주제 장 제목>」(머리는 examgen 이 「판례(판결요지)」로 고정) · 교재 「「<책 이름>」 <절 제목>」(절 제목이 책 이름이면 「「<책 이름>」」) ·
    매뉴얼 「<절 제목>」(없으면 「경찰 업무」). 문항 발문 주제 글은 exam_gen 이 같은 재료 함수로 다시 지으므로 이 칸과 무관."""
    if c.family == "norm":
        return f"{c.law} {c.loc}".strip()
    if c.family == "text" and c.law:
        return f"「{c.law}」" if c.topic_text == c.law else f"「{c.law}」 {c.topic_text}"
    return c.topic_text


def measures(pb: PoolBuilt) -> dict[str, Any]:
    recs = pb.records
    m = pb.mat
    nb = getattr(pb, "_nb", {})
    scores = sorted(j for v in nb.values() for _k, _t, j in v)
    top1 = sorted(v[0][2] for v in nb.values() if v)
    o = m.o if m is not None else E.ExamBuilt()
    dropped = {n: int(pb.dropped.get(n, 0)) for n in POOL_DROPS}
    return {
        "trainset.exam_pool.counts": {
            "records": len(recs),
            "source": dict(sorted(Counter(r["meta"]["source"] for r in recs).items())),
            "subject": {
                s: sum(1 for r in recs if r["meta"]["subject"] == s) for s in EG_SUBJECTS_V1
            },
            "family": dict(sorted(Counter(r["meta"]["family"] for r in recs).items())),
            "topics": len({r["meta"]["topic_key"] for r in recs}),
        },
        "trainset.exam_pool.ledger": {
            "docs": dict(sorted(o.docs.items())),
            "sentences": {"in": o.sent_found, "out": len(recs), "dropped": dropped},
            "marked_why": dict(sorted(o.marked_why.items())),
            "overruled": o.overruled.summary() if o.overruled is not None else None,
        },
        "trainset.exam_pool.neighbors": {
            "p50_jaccard": scores[len(scores) // 2] if scores else None,
            "p50_top1": top1[len(top1) // 2] if top1 else None,
            "anchors_lt8": sum(1 for v in nb.values() if len(v) < NEIGHBORS),
        },
        "trainset.exam_pool.filter": pb.filt.measure() if pb.filt is not None else None,
        "trainset.rule_version": {
            "true": TB_VERSION if pb.family == "text" else X.TRUE_VERSION,
            "pool": POOL_VERSION,
        },
        "trainset.ledger": {
            "unit": "문장 조각(원천 문서의 문장 후보 — 경계·참 문장 규칙·표시 겹·주제 작음·과목 몫으로 빠진 것 포함)",
            "in": o.sent_found,
            "out": len(recs),
            "dropped": dropped,
        },
    }
