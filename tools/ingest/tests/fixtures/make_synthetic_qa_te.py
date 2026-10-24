# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장부호
"""QA 어댑터(p115·mrc016) 독립 골든 fixture(test-engineer) — 지어낸 문장 + 계약(ingest.md §2.2·§3·§4.5·§4.6·§5.2·§11.7)에서
손으로 도출한 기대값. tool-builder 의 make_synthetic_qa.py 와 따로 지었다(구현자 가정을 들이지 않으려고 — 같은 경우를 다른 모양으로).

실제 원천 발췌는 쓰지 않는다(D2-0059 ③, 커밋 대상). 필드 이름만 원천 표본(work/research/2026-10-16_qa_inventory/samples/)과 같다.

    python make_synthetic_qa_te.py <out_dir> [main|collide]

- main    : 골든(어댑터 대응표 전 칸)
- collide : 원천 문항 id 겹침(§3 「겹치면 원천 순서로 둘째부터 :2」) — 제품 결함이 있으면 main 을 함께 막지 않게 따로 둔다
- collide2: 결함 ①(016 오프셋 재계산이 겹친 id 를 엉뚱한 원천 문항과 짝지음) 재발 방지 — 같은 문단 안 11번 겹침(순번이
            두 자리라 문자열 정렬이면 :10·:11 이 :2 앞에 옴)과 다른 파일(TL·VL)의 같은 (doc_id, context_id, 문항 id)
"""

from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path

SOURCE_115, SOURCE_016 = "aihub_115", "aihub_mrc016"
P115_DIR = "lawcorpus/가상115_시험"
M016_DIR = "policecorpus/가상016_시험"


def nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


# ═════════════════════════════════════ 115 ═════════════════════════════════════
EV1 = (
    "가상 피고인은 시험 차량을 몰았다."  # 짝 문서에 두 번 → 근거는 첫 출현(§4.5 ③ 원천 오프셋 없음)
)
EV2 = "가상 법원은 시험 규정을 적용하였다."  # 짝 문서에 한 번
EV3 = "짝 문서 어디에도 없는 가상 발췌."  # 못 찾음 → 오프셋 null + evidence_unlocated
EV4 = "가상 위원회는 청구를 기각하였다."  # 재결례 짝 문서에 있음
SBL_PREC_11 = {
    "판례일련번호": 800011,
    "사건명": "가상 운전 사건",
    "사건번호": "2098가11",
    "선고일자": "2098-01-01",
    "법원명": "가상법원",
    "법원종류코드": 400201,
    "사건종류명": "형사",
    "사건종류코드": 400102,
    "판결유형": "판결",
    "선고": "선고",
    "판례상세링크": "/가상/11",
    "판시사항": "가상 판시 문장.",
    "판결요지": None,
    "참조조문": "가상법 제3조",
    "참조판례": None,
    "판례내용": f"【이 유】\n{EV1}\n{EV2}\n다시 적는다. {EV1}",
}
SBL_ADJ_22 = {
    "행정심판재결례일련번호": 800022,
    "사건명": "가상 처분 취소청구",
    "사건번호": "2098누22",
    "의결일자": "2098-02-02",
    "처분일자": "2098-01-15",
    "처분청": "가상청",
    "재결청": "가상위원회",
    "재결구분명": "기각",
    "재결구분코드": 429036,
    "행정심판례상세링크": "/가상/22",
    "재결요지": "가상 재결요지.",
    "주문": EV4,
    "청구취지": None,
    "이유": "가상 이유.",
}
SBL_BAD_33 = {
    "판례일련번호": 1,
    "행정심판재결례일련번호": 2,
    "사건번호": "2098노33",
}  # 둘 다 있음 → parse_error → 짝 없음
SBL_PREC_99 = {  # QA 파일 없는 SbL — 그래도 문서(corpus)
    "판례일련번호": 800099,
    "사건명": "가상 홀로 사건",
    "사건번호": "2098가99",
    "선고일자": "2098-03-03",
    "법원명": "가상법원",
    "법원종류코드": None,
    "사건종류명": "민사",
    "사건종류코드": None,
    "판결유형": "판결",
    "선고": "선고",
    "판례상세링크": None,
    "판시사항": None,
    "판결요지": "가상 요지.",
    "참조조문": None,
    "참조판례": None,
    "판례내용": "가상 홀로 본문.",
}


def _issue(
    case_no: str,
    items: list[tuple[str, str]],
    summary: list[dict],
    *,
    rules: str | None = "가상법 제3조",
) -> dict:
    return {
        "info": {
            "id": 7000,
            "dataType": "판결문",
            "caseNm": "가상 사건",
            "caseTitle": f"가상법원 선고 {case_no} 판결",
            "courtType": "판례(대법원)",
            "courtNm": "가상법원",
            "judmnAdjuDe": "2098-01-01",
            "caseNoID": case_no,
            "caseNo": case_no,
        },
        "jdgmn": "가상 판시 요약",
        "jdgmnInfo": [{"question": q, "answer": a} for q, a in items],
        "Summary": summary,
        "keyword_tagg": [{"id": 1, "keyword": "가상어"}, {"id": 2, "keyword": "시험어"}],
        "Reference_info": {"reference_rules": rules, "reference_court_case": "가상 99도1"},
        "Class_info": {"class_name": "형사", "instance_name": "가상하위"},
    }


ISSUE_11 = _issue(
    "2098가11",
    [
        ("가상 질문 하나인가?", "긍정"),
        ("가상 질문 둘인가?", "부정"),
        ("가상 질문 셋인가?", "불명"),
        ("가상 질문 넷인가?", "판단 불가"),
    ],
    [{"summ_contxt": EV1, "summ_pass": EV2}, {"summ_contxt": "", "summ_pass": EV3}],
)
ISSUE_22 = _issue(
    "2098누22",
    [("가상 재결 질문인가?", "긍정")],
    [{"summ_contxt": EV4, "summ_pass": ""}],
    rules=None,
)
ISSUE_33 = _issue(
    "2098노33", [("짝이 깨진 가상 질문인가?", "부정")], [{"summ_contxt": EV1, "summ_pass": ""}]
)
ISSUE_44 = _issue(
    "2098도44", [("짝 파일 없는 가상 질문인가?", "긍정")], [{"summ_contxt": EV2, "summ_pass": ""}]
)
OTHER_01 = {
    "id": "QA_88001",
    "title": "가상 질의 제목",
    "question": "가상 질의회신 질문입니까?",
    "answer": "가상 회신 답입니다.",
    "commentary": "가상 해설 문장.",
    "keyword": "가상어",
    "reference_rules": "가상법 제9조",
    "reference_court_case": None,
    "reference_general": "가상 해설집",
}
OTHER_02 = {**OTHER_01, "id": "QA_88002", "question": "답이 빈 가상 질의입니까?", "answer": ""}

P115_FILES = {
    "2098가11.json": ISSUE_11,
    "SbL_2098가11.json": SBL_PREC_11,
    "2098누22.json": ISSUE_22,
    "SbL_2098누22.json": SBL_ADJ_22,
    "2098노33.json": ISSUE_33,
    "SbL_2098노33.json": SBL_BAD_33,
    "2098도44.json": ISSUE_44,
    "Other_QA_88001.json": OTHER_01,
    "Other_QA_88002.json": OTHER_02,
    "SbL_2098가99.json": SBL_PREC_99,
}
P115_COLLIDE = {  # 두 파일이 같은 원천 문항 id → 원천 순서(파일 정렬)로 둘째가 :2
    "Other_QA_88001.json": OTHER_01,
    "Other_QA_88009.json": {**OTHER_01, "question": "같은 id 의 둘째 가상 질의입니까?"},
}

# ═════════════════════════════════════ 016 ═════════════════════════════════════
C_E1 = "가상 시청은 가상 축제를 연다. 가상 축제는 봄에 열린다."
I1 = C_E1.index("가상 축제")
I2 = C_E1.index("가상 축제", I1 + 1)
C_E2 = nfd(
    "가상 자모 문단이다. 답은 한마당이다. 끝."
)  # 원천 문단이 NFD — 렌더 text 는 NFC 라 오프셋이 밀림
C_E3 = "제목 없는 가상 문단."
C_E4 = "검증 전용 가상 문단."
C_T = (
    "가상 표 설명<table><tr><th>구분</th><th>금액</th></tr><tr><td>가상 사업</td><td>3억 원</td></tr>"
    "<tr><td>R&D사업</td><td><ABC 가상 꺾쇠></td></tr></table>표 아래 문장."
)
# 렌더 판 3 의 세 결함을 이 문단이 함께 지남: 표 뒤 빈 줄(블록 앞뒤 빈 줄), `&D` 에 `;` 를 더하지 않음, 허용 목록 밖 꺾쇠는 칸 글자
TABLE_ROWS = ["| 구분 | 금액 |", "| 가상 사업 | 3억 원 |", "| R&D사업 | <ABC 가상 꺾쇠> |"]
C_E52 = "다른 문맥의 가상 문단."
C_E7 = "가상 보기 문단. 정답은 감이다."
C_E6 = "가상 함의 문단."
C_E6_VL = "가상 함의 문단 변형."  # 같은 (doc_id, context_id) 다른 문자열 → 문서 id :2
C_E8 = "가상 답 없음 문단. 회장은 가상 이사다."
C_E9 = "가상 방법 문단. 신청은 온라인으로 한다."


def _q(
    qid: str,
    qtype: int,
    question: str,
    text,
    start,
    *,
    imp: bool = False,
    clue=None,
    clue_start=None,
    options=None,
):
    return {
        "qa_type": qtype,
        "question_id": qid,
        "question": question,
        "is_impossible": imp,
        "answers": {
            "text": text,
            "answer_start": start,
            "clue_start": clue_start,
            "clue_text": clue,
            "options": options,
        },
    }


def _r(doc_id: str, paras: list[tuple[str, str, list]], title: str = "공고 문서") -> dict:
    return {
        "doc_id": doc_id,
        "doc_title": title,
        "doc_source": "가상시청",
        "doc_published": 20980101,
        "doc_class": {"class": "가상 분류체계", "code": "가상행정"},
        "created": "20980101000000",
        "paragraphs": [{"context": c, "context_id": cid, "qas": qs} for cid, c, qs in paras],
    }


M016_FILES = {
    "TL_span_extraction.json": [
        _r(
            "E1",
            [
                (
                    "P1",
                    C_E1,
                    [
                        _q("Q101", 1, "가상 시청이 여는 것은?", "가상 축제", I1),
                        _q(
                            "Q102", 1, "봄에 열리는 것은?", "가상 축제", I2
                        ),  # 둘째 출현 — 첫 출현으로 가면 틀림
                        _q(
                            "Q103", 1, "가상 축제의 장소는?", "봄", C_E1.index("봄"), imp=True
                        ),  # span 파일이지만 is_impossible → unanswerable
                        _q(
                            "Q104", 1, "어긋난 오프셋의 답은?", "가상 축제", I2 + 2
                        ),  # ① 실패 → ③ 원천 위치가 가까운 둘째 출현
                    ],
                ),
                ("P2", "문항 없는 둘째 가상 문단.", []),
            ],
            title="공고 문서",
        ),
        _r(
            "E2",
            [
                (
                    "P21",
                    C_E2,
                    [
                        _q(
                            "Q201", 1, "답은?", nfd("한마당"), C_E2.index(nfd("한마당"))
                        ),  # NFD 답 @ NFD 오프셋 → mapped
                        _q(
                            "Q202", 1, "없는 답은?", "없는 말", 0
                        ),  # 출현 없음 → span_relocate_failed
                        _q(
                            "Q203", 1, "NFC 답은?", "한마당", C_E2.index(nfd("한마당"))
                        ),  # NFC 답 ≠ NFD 원천 → ① 실패 → searched
                    ],
                )
            ],
            title="자모 문서",
        ),
        _r(
            "E3",
            [("P31", C_E3, [_q("Q301", 1, "무엇인가?", "가상 문단", C_E3.index("가상 문단"))])],
            title="",
        ),
    ],
    "VL_span_extraction.json": [
        _r(
            "E1", [("P1", C_E1, [_q("Q105", 1, "가상 시청이 여는 것은?", "가상 축제", I1)])]
        ),  # 같은 문단 Val — 한 벌, Q101 과 정확 중복
        _r("E4", [("P41", C_E4, [_q("Q401", 1, "어떤 문단인가?", "전용", C_E4.index("전용"))])]),
        _r(
            "E5", [("P52", C_E52, [_q("Q551", 1, "무엇의 문단인가?", "다른 문맥", 0)])]
        ),  # E5 는 Train(표 문단)에도
    ],
    "TL_tableqa.json": [
        _r(
            "E5",
            [
                (
                    "P51",
                    C_T,
                    [
                        _q("Q501", 3, "가상 사업의 금액은?", "3억 원", C_T.index("3억 원")),
                        _q(
                            "Q503", 3, "칸을 넘는 답은?", "사업 3억", C_T.index("사업")
                        ),  # 렌더에서 칸 경계 `|` → 못 찾음
                    ],
                )
            ],
        ),
    ],
    "TL_multiple_choice.json": [
        _r(
            "E7",
            [
                (
                    "P71",
                    C_E7,
                    [
                        _q(
                            "Q701",
                            6,
                            "정답 과일은?",
                            "감",
                            None,
                            options=["사과", "배", "감", "귤"],
                            clue="정답은 감이다.",
                            clue_start=C_E7.index("정답은"),
                        ),
                        _q(
                            "Q702",
                            6,
                            "첫 보기가 정답인가?",
                            "감",
                            None,
                            options=["감", "배"],
                            clue="없는 근거 문장",
                            clue_start=0,
                        ),
                        _q("Q703", 6, "보기에 없는 답은?", "포도", None, options=["사과", "배"]),
                        _q(
                            "Q704",
                            6,
                            "NFD 보기의 정답은?",
                            "한글",
                            None,
                            options=[nfd("한글"), "배"],
                        ),
                    ],
                )
            ],
        ),
    ],
    "TL_text_entailment.json": [
        _r(
            "E6",
            [
                (
                    "P61",
                    C_E6,
                    [
                        _q("Q601", 5, "가상 함의 문단이다.", "Yes", None),
                        _q("Q602", 5, "가상 반대 문단이다.", "No", None),
                        _q("Q603", 5, "가상 모름 문단이다.", "Unknown", None),
                        _q("Q604", 5, "답이 빈 진술이다.", "", None),
                    ],
                )
            ],
        ),
    ],
    "VL_text_entailment.json": [
        _r("E6", [("P61", C_E6_VL, [_q("Q605", 5, "가상 변형 문단이다.", "Yes", None)])]),
    ],
    "TL_unanswerable.json": [
        _r(
            "E8",
            [
                (
                    "P81",
                    C_E8,
                    [
                        _q(
                            "Q801",
                            7,
                            "가상 간사는?",
                            "가상 이사",
                            C_E8.index("가상 이사"),
                            imp=True,
                        ),
                        _q(
                            "Q802", 7, "가상 총무는?", "없는 사람", 3, imp=True
                        ),  # 그럴듯한 오답 못 찾음 → flag 만
                        _q("Q803", 7, "가상 감사는?", "가상 이사", None, imp=True),
                    ],
                )
            ],
        ),
        _r("E10", [("P101", "문항 없는 가상 문단.", [])]),  # 아무것도 내지 않은 레코드
    ],
    "TL_span_extraction_how.json": [
        _r(
            "E9",
            [
                (
                    "P91",
                    C_E9,
                    [_q("Q901", 2, "어떻게 신청하나?", "온라인으로", C_E9.index("온라인으로"))],
                )
            ],
        ),
    ],
}
M016_COLLIDE = {
    "TL_span_extraction_how.json": [
        _r(
            "E9",
            [
                (
                    "P91",
                    C_E9,
                    [
                        _q("Q901", 2, "어떻게 신청하나?", "온라인으로", C_E9.index("온라인으로")),
                        _q("Q901", 2, "무엇을 하나?", "신청", C_E9.index("신청")),
                    ],
                )
            ],
        ),  # 같은 question_id 둘
    ],
    "VL_span_extraction.json": [  # 다른 파일의 같은 question_id — 원천 순서(TL_… < VL_…)로 셋째
        _r("E4", [("P41", C_E4, [_q("Q901", 1, "어떤 문단인가?", "전용", C_E4.index("전용"))])]),
    ],
}

# collide2 — 같은 문단 안 같은 question_id 11개(답이 모두 다른 낱말·다른 자리), 다른 파일의 같은 열쇠(답 자리가 다름)
K_WORDS = ["가람", "나래", "다솜", "라온", "마루", "바다", "사랑", "아라", "자람", "차오", "카라"]
C_K = "열한 낱말 가상 문단: " + " ".join(K_WORDS) + "."
C_X = "두 파일 가상 문단. 앞쪽 답은 소나무, 뒤쪽 답은 잣나무다."
M016_COLLIDE2 = {
    "TL_span_extraction.json": [
        _r(
            "EK",
            [
                (
                    "PK",
                    C_K,
                    [
                        _q("QK", 1, f"{i + 1}번째 낱말은?", w, C_K.index(w))
                        for i, w in enumerate(K_WORDS)
                    ],
                )
            ],
        ),
        _r("EX", [("PX", C_X, [_q("QX", 1, "앞쪽 답은?", "소나무", C_X.index("소나무"))])]),
    ],
    "VL_span_extraction.json": [  # 같은 (doc_id, context_id, 문단 문자열, question_id) — 문서는 한 벌, 기록은 :2, 원천 문항은 이 파일의 것
        _r("EX", [("PX", C_X, [_q("QX", 1, "뒤쪽 답은?", "잣나무", C_X.index("잣나무"))])]),
    ],
}

# ═════════════════════════════════ 손으로 도출한 기대값 ═════════════════════════════════
Q = "qa:aihub_mrc016:"
EXPECT = {
    "p115": {
        "records_read": 10,
        "records_parse_error": 1,
        "qa_records": 9,
        "documents": 3,
        "doc_ids": {
            f"{SOURCE_115}:prec:800011",
            f"{SOURCE_115}:adjud:800022",
            f"{SOURCE_115}:prec:800099",
        },
        "qa_by_kind": {"boolean": 7, "free": 2},
        "qa_by_subset": {"issue_qa": 7, "other_qa": 2},
        "qa_by_context_mode": {"embedded": 0, "ref": 7, "none": 2},
        "qa_by_src_split": {"train": 0, "val": 0, "test": 0, "none": 2, "unknown": 7},
        "doc_ref_resolved": 5,
        "doc_ref_unresolved": 2,
        "evidence_located": 9,
        "evidence_unlocated": 6,
        "flag_counts": {"answer_missing": 1, "doc_ref_unresolved": 2, "evidence_unlocated": 6},
        "exclude_counts": {"answer_missing": 1},
        "label_cardinality_answer": {"n_unique": 4, "top_ratio": round(3 / 7, 4)},
        "polarity": {
            "2098가11:1": ("긍정", "yes"),
            "2098가11:2": ("부정", "no"),
            "2098가11:3": ("불명", "unknown"),
            "2098가11:4": ("판단 불가", "unknown"),
        },
        "pair": {
            "2098가11:1": f"{SOURCE_115}:prec:800011",
            "2098누22:1": f"{SOURCE_115}:adjud:800022",
            "2098노33:1": None,
            "2098도44:1": None,
        },
        "without_output": 0,
        "embedded_without_items": 0,
    },
    "mrc016": {
        "records_read": 13,
        "records_parse_error": 0,
        "qa_records": 26,
        "documents": 11,
        "embedded": 12,
        "embedded_without_items": 2,  # 계약 판 6: 문항 없는 문단(E1·P2, E10·P101) — 지문 문서를 내지 않은 지문 단위
        "doc_id_collisions": 1,
        "without_output": 1,
        "doc_ids": {
            f"{SOURCE_016}:{d}"
            for d in (
                "E1:P1",
                "E2:P21",
                "E3:P31",
                "E4:P41",
                "E5:P51",
                "E5:P52",
                "E6:P61",
                "E6:P61:2",
                "E7:P71",
                "E8:P81",
                "E9:P91",
            )
        },
        "qa_by_kind": {"boolean": 5, "choice": 4, "span": 13, "unanswerable": 4},
        "qa_by_src_split": {"train": 22, "val": 4, "test": 0, "none": 0, "unknown": 0},
        "split_conflict_docs": 3,
        "split_conflict_ids": sorted(
            Q + x
            for x in (
                "Q101",
                "Q102",
                "Q103",
                "Q104",
                "Q105",
                "Q501",
                "Q503",
                "Q551",
                "Q601",
                "Q602",
                "Q603",
                "Q604",
                "Q605",
            )
        ),
        "exclude": {
            Q + "Q202": "span_relocate_failed",
            Q + "Q503": "span_relocate_failed",
            Q + "Q703": "answer_not_in_options",
            Q + "Q604": "answer_missing",
        },
        "verifiable": {
            "boolean": 4,
            "choice": 3,
            "span": 11,
            "unanswerable": 4,
            "label": 0,
            "relation": 0,
            "graded": 0,
        },
        "position_hist": {"choice": {"0": 2, "2": 1}},
        "label_cardinality_answer": {"n_unique": 3, "top_ratio": 0.5},
        "source_offset_invalid": 6,  # Q104·Q202·Q203·Q503·Q802 의 답 + Q702 의 clue
        "span_verified": 13,  # 답 스팬 11 + 그럴듯한 오답 스팬 2(Q103·Q801)
        "evidence": {"located": 1, "unlocated": 1},
        "dup_pair": (Q + "Q101", Q + "Q105"),
        "kinds": {
            Q + "Q103": "unanswerable",
            Q + "Q901": "span",
            Q + "Q501": "span",
            Q + "Q701": "choice",
            Q + "Q601": "boolean",
        },
        "choice_index": {Q + "Q701": 2, Q + "Q702": 0, Q + "Q704": 0, Q + "Q703": None},
        "polarity": {
            Q + "Q601": ("Yes", "yes"),
            Q + "Q602": ("No", "no"),
            Q + "Q603": ("Unknown", "unknown"),
        },
        "doc_of": {
            Q + "Q605": f"{SOURCE_016}:E6:P61:2",
            Q + "Q601": f"{SOURCE_016}:E6:P61",
            Q + "Q105": f"{SOURCE_016}:E1:P1",
        },
    },
}
# collide2 기대값(손 도출): 원천 순서 = 파일 이름 정렬(TL_ < VL_) → 레코드 → 문단 → 문항. 첫 출현은 접미사 없음, 둘째부터 :N
QK, QX = Q + "QK", Q + "QX"
EXPECT_COLLIDE2 = {
    "answers": {
        (QK if i == 0 else f"{QK}:{i + 1}"): (w, C_K.index(w)) for i, w in enumerate(K_WORDS)
    }
    | {QX: ("소나무", C_X.index("소나무")), f"{QX}:2": ("잣나무", C_X.index("잣나무"))},
    "src_split": {QX: "train", f"{QX}:2": "val"},
    "doc_of": {QX: f"{SOURCE_016}:EX:PX", f"{QX}:2": f"{SOURCE_016}:EX:PX"},
    "collisions": 11,  # QK 10 + QX 1
    "documents": 2,  # EK:PK, EX:PX(TL·VL 같은 문자열 = 한 벌)
}
# qa_per_doc: 문서별 기록 수 E1:P1 5·E2 3·E3 1·E4 1·E5:P51 2·E5:P52 1·E6 4·E6:2 1·E7 4·E8 3·E9 1
#   → 정렬 [1,1,1,1,1,2,3,3,4,4,5], nearest-rank p50 = 6번째 = 2, p90 = ceil(9.9) = 10번째 = 4, max 5
EXPECT["mrc016"]["qa_per_doc"] = {"p50": 2, "p90": 4, "max": 5}


def build(out: Path, variant: str = "main") -> Path:
    p115, m016 = {
        "main": (P115_FILES, M016_FILES),
        "collide": (P115_COLLIDE, M016_COLLIDE),
        "collide2": (P115_COLLIDE, M016_COLLIDE2),
    }[variant]
    for name, obj in p115.items():
        p = out / P115_DIR / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    for name, data in m016.items():
        p = out / M016_DIR / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(
            json.dumps({"Dataset": {"name": "가상"}, "data": data}, ensure_ascii=False),
            encoding="utf-8",
        )
    return out


RIGHTS = {
    "store": "allow",
    "train": "allow",
    "evaluate": "allow",
    "rag_index": "allow",
    "serve_output": "allow",
    "distribute": "deny",
}


def params(adapter: str) -> dict:
    """`register --params` 꾸러미 — recipes/police/sources.toml aihub_115·aihub_mrc016 항목의 모양 그대로(값은 가상 위치)."""
    if adapter == "p115":
        p = {
            "source": SOURCE_115,
            "adapter": "p115",
            "inputs": [f"{P115_DIR}/*.json"],
            "rights": RIGHTS,
            "id_fields": [
                {"doc_kind": "p115_precedent", "field": "판례일련번호", "nullable": False},
                {"doc_kind": "p115_precedent", "field": "사건번호", "nullable": False},
                {"doc_kind": "p115_precedent", "field": "참조조문", "nullable": True},
                {
                    "doc_kind": "p115_adjudication",
                    "field": "행정심판재결례일련번호",
                    "nullable": False,
                },
                {"doc_kind": "p115_adjudication", "field": "사건번호", "nullable": False},
            ],
            "qa_id_fields": [
                {"subset": "issue_qa", "field": "caseNo", "nullable": False},
                {"subset": "issue_qa", "field": "reference_rules", "nullable": True},
                {"subset": "other_qa", "field": "id", "nullable": False},
                {"subset": "other_qa", "field": "reference_rules", "nullable": True},
            ],
            "origin_method": "unknown",
            "qa_extract": "all",
        }
    else:
        p = {
            "source": SOURCE_016,
            "adapter": "mrc016",
            "inputs": [f"{M016_DIR}/TL_*.json", f"{M016_DIR}/VL_*.json"],
            "rights": RIGHTS,
            "id_fields": [
                {"doc_kind": "mrc016_context", "field": "doc_id", "nullable": False},
                {"doc_kind": "mrc016_context", "field": "context_id", "nullable": False},
            ],
            "qa_id_fields": [
                {"subset": "all", "field": "question_id", "nullable": False},
                {"subset": "all", "field": "doc_id", "nullable": False},
            ],
            "origin_method": "unknown",
            "qa_extract": "all",
        }
    return {
        "params": p,
        "source_review": {"source": p["source"], "pending_human_decision": True, "basis": ["가상"]},
    }


if __name__ == "__main__":
    build(Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else "main")
