# SPDX-License-Identifier: Apache-2.0
"""QA 어댑터(p115·mrc016) 순수 합성 fixture — 지어낸 문장과 계약(ingest.md §4.5·§4.6·§5.2)에서 손으로 도출한 기대값.

실제 원천 발췌는 쓰지 않는다(D2-0059 ③ — 커밋 대상). 필드 이름만 원천 표본
(work/research/2026-10-16_qa_inventory/samples/p115_*.jsonl·mrc016_*.jsonl)과 같게 둔다.

    python make_synthetic_qa.py <out_dir>   # out_dir 아래 lawcorpus/…115…/·policecorpus/…016…/ 를 만든다
"""

from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path

P115_DIR = "lawcorpus/가상_상황별_판례"
M016_DIR = "policecorpus/가상_행정문서_기계독해"

# ── 115 ────────────────────────────────────────────────────────────────
SBL_TEXT = "가상 피고인은 가상 도로에서 시험 차량을 몰았다."
SUMM = (
    "가상 피고인은 가상 도로에서 시험 차량을 몰았다."  # 짝 문서 판례내용에 그대로 있음 → 근거 찾음
)
SUMM_MISSING = "짝 문서에 없는 가상 발췌 문장."  # 찾지 못함 → evidence_unlocated
ISSUE_A = {  # 짝 있음, 문항 2(긍정·불명), 사건번호 다름(doc_ref_key_mismatch)
    "info": {
        "id": 1,
        "dataType": "판결문",
        "caseNm": "가상 사건",
        "caseTitle": "가상법원 2099. 1. 1. 선고 2099가1 판결",
        "courtType": "판례(대법원)",
        "courtNm": "가상법원",
        "judmnAdjuDe": "2099-01-01",
        "caseNoID": "2099가1",
        "caseNo": "2099가1,2",
    },
    "jdgmn": "가상 판시사항 문장",
    "jdgmnInfo": [
        {"question": "가상 차량 운전이 시험 규정 위반인가?", "answer": "긍정"},
        {"question": "가상 위반이 처벌 대상인가?", "answer": "불명"},
    ],
    "Summary": [{"summ_contxt": SUMM, "summ_pass": SUMM_MISSING}],
    "keyword_tagg": [{"id": 1, "keyword": "가상"}, {"id": 2, "keyword": "시험"}],
    "Reference_info": {"reference_rules": "가상법 제1조", "reference_court_case": None},
    "Class_info": {"class_name": "가상분류", "instance_name": "가상하위"},
}
ISSUE_B = {  # 짝 없음 → doc_ref_unresolved + evidence_unlocated, 답 빈 값 → answer_missing
    "info": {
        "id": 2,
        "dataType": "결정례",
        "caseNm": "짝 없는 가상 사건",
        "caseTitle": "가상",
        "courtType": "심결례",
        "courtNm": "가상위원회",
        "judmnAdjuDe": "2099-02-02",
        "caseNoID": "2099-0002",
        "caseNo": "2099-0002",
    },
    "jdgmn": "",
    "jdgmnInfo": [{"question": "짝 없는 가상 질문인가?", "answer": ""}],
    "Summary": [{"summ_contxt": "짝 없는 가상 발췌.", "summ_pass": ""}],
    "keyword_tagg": [],
    "Reference_info": {"reference_rules": None, "reference_court_case": None},
    "Class_info": {"class_name": "가상분류", "instance_name": "가상하위"},
}
ISSUE_EMPTY = {  # 문항 목록이 빔 → qa_records_without_output 1
    "info": {
        "id": 3,
        "dataType": "판결문",
        "caseNm": "빈 가상 사건",
        "caseTitle": "가상",
        "courtType": "하급심",
        "courtNm": "가상법원",
        "judmnAdjuDe": "2099-03-03",
        "caseNoID": "2099나3",
        "caseNo": "2099나3",
    },
    "jdgmn": "",
    "jdgmnInfo": [],
    "Summary": [{"summ_contxt": "", "summ_pass": ""}],
    "keyword_tagg": [],
    "Reference_info": {"reference_rules": None, "reference_court_case": None},
    "Class_info": {"class_name": "가상분류", "instance_name": "가상하위"},
}
SBL_A = {
    "판례일련번호": 900001,
    "사건명": "가상 사건",
    "사건번호": "2099가1",
    "선고일자": "2099-01-01",
    "법원명": "가상법원",
    "법원종류코드": None,
    "사건종류명": "형사",
    "사건종류코드": 400102,
    "판결유형": "판결",
    "선고": "선고",
    "판례상세링크": "/가상",
    "판시사항": "【판시사항】\n\n[1] 가상 판시 문장(적극)",
    "판결요지": None,
    "참조조문": "【참조조문】\n가상법 제1조",
    "참조판례": None,
    "판례내용": "【피고인】 피고인\n【주 문】\n가상 주문 문장.\n【이 유】\n"
    + SBL_TEXT
    + "\n【이름 없음】",
}
SBL_ADJ = {
    "행정심판재결례일련번호": 900002.0,
    "사건명": "가상 처분 취소청구",
    "사건번호": "2099-0009",
    "의결일자": "2099-04-04",
    "처분일자": None,
    "처분청": None,
    "재결청": "가상위원회",
    "재결구분명": "가상",
    "재결구분코드": 429036.0,
    "행정심판례상세링크": "/가상",
    "재결요지": "가상 재결요지.",
    "주문": "청구를 기각한다.",
    "청구취지": "가상 청구취지.",
    "이유": "1. 가상 사건개요\n가상 이유 문장.",
}
SBL_BAD = {
    "판례일련번호": 1,
    "행정심판재결례일련번호": 2,
    "사건번호": "2099-BAD",
}  # 둘 다 있음 → parse_error
OTHER = {
    "id": "QA_99001",
    "title": "가상 질의 제목",
    "question": "가상 질의회신 질문입니까?",
    "answer": "예, 가상 답입니다.",
    "commentary": "가상 해설.",
    "keyword": "가상",
    "reference_rules": "가상법 제2조",
    "reference_court_case": None,
    "reference_general": "가상 해설집 1면",
}
P115_FILES = {
    "2099가1.json": ISSUE_A,
    "2099-0002.json": ISSUE_B,
    "2099나3.json": ISSUE_EMPTY,
    "SbL_2099가1.json": SBL_A,
    "SbL_2099-0009.json": SBL_ADJ,
    "SbL_2099-BAD.json": SBL_BAD,
    "Other_QA_99001.json": OTHER,
}

# ── 016 ────────────────────────────────────────────────────────────────
CTX_SHARED = "제목 가상 행사 개최\n가상 구청은 다음 달 가상 행사를 연다.\n- 일시: 2099. 1. 1.\n- 장소: 가상 회관"
CTX_TABLE = "가상 표 문단<table><tr><td>항목</td><td>값</td></tr><tr><td>R&D투자</td><td>열 개 <IEKC :가상 꺾쇠></td></tr></table>표 뒤 문장."
CTX_NFD = unicodedata.normalize(
    "NFD", "가상 자모 문단. 정답은 한글이다."
)  # NFC 로 오프셋이 밀림 → 재계산
ANS_NFD = unicodedata.normalize("NFD", "한글")


def _q(qid, qtype, question, text, start, *, imp=False, clue=None, clue_start=None, options=None):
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


def _rec(doc_id, ctx_id, ctx, qas, title="가상 문서"):
    return {
        "doc_id": doc_id,
        "doc_title": title,
        "doc_source": "가상시청",
        "doc_published": 20990101,
        "doc_class": {"class": "가상 분류체계", "code": "가상행정"},
        "created": "20990101000000",
        "paragraphs": [{"context": ctx, "context_id": ctx_id, "qas": qas}],
    }


S_SHARED = CTX_SHARED.index("가상 행사를")
M016_FILES = {
    "TL_span_extraction.json": [
        _rec(
            "D1",
            "C1",
            CTX_SHARED,
            [
                _q("Q1", 1, "가상 구청이 여는 것은?", "가상 행사", S_SHARED),
                _q("Q2", 1, "줄을 넘는 답은?", "개최\n가상 구청", CTX_SHARED.index("개최")),
            ],
        ),
        _rec("D3", "C3", CTX_NFD, [_q("Q3", 1, "정답은?", ANS_NFD, CTX_NFD.index(ANS_NFD))]),
    ],
    "VL_span_extraction.json": [  # 같은 문단(D1·C1)이 Val 에도 — 문서 한 벌, split_conflict
        _rec(
            "D1",
            "C1",
            CTX_SHARED,
            [_q("Q4", 1, "가상 행사 장소는?", "가상 회관", CTX_SHARED.index("가상 회관"))],
        ),
    ],
    "TL_tableqa.json": [
        _rec(
            "D2",
            "C2",
            CTX_TABLE,
            [_q("Q5", 3, "R&D투자의 값은?", "열 개", CTX_TABLE.index("열 개"))],
        ),
    ],
    "TL_multiple_choice.json": [
        _rec(
            "D4",
            "C4",
            "가상 선택 문단. 가상 사과가 정답이다.",
            [
                _q(
                    "Q6",
                    6,
                    "정답 과일은?",
                    "사과",
                    None,
                    clue="가상 사과가 정답이다.",
                    clue_start=7,
                    options=["사과", "배", "감", "귤"],
                ),
                _q("Q7", 6, "보기에 없는 답은?", "포도", None, options=["사과", "배", "감", "귤"]),
            ],
        ),
    ],
    "TL_text_entailment.json": [
        _rec(
            "D4",
            "C5",
            "가상 함의 문단이다.",
            [
                _q(
                    "Q8",
                    5,
                    "가상 함의 문단이다.",
                    "Yes",
                    None,
                    clue="가상 함의 문단이다.",
                    clue_start=0,
                )
            ],
        ),
    ],
    "TL_unanswerable.json": [
        _rec(
            "D5",
            "C6",
            "가상 답 없음 문단. 위원장은 가상 국장이다.",
            [_q("Q9", 7, "가상 간사는 누구야", "가상 국장", 18, imp=True)],
        ),
        _rec("D5", "C7", "문항이 없는 가상 문단.", []),
    ],
    "TL_span_extraction_how.json": [
        {"doc_id": "", "paragraphs": "깨진 레코드"}
    ],  # 레코드 모양 틀림 → records_parse_error 1
}

EXPECT = {
    "p115": {
        "records_read": 7,
        "records_parse_error": 1,
        "qa_records": 4,
        "qa_records_without_output": 1,
        "qa_by_kind": {"boolean": 3, "free": 1},
        "documents": 2,
        "doc_ref_resolved": 2,
        "doc_ref_unresolved": 1,
        "ids": [
            "qa:aihub_115:2099-0002:1",
            "qa:aihub_115:2099가1:1",
            "qa:aihub_115:2099가1:2",
            "qa:aihub_115:QA_99001",
        ],
        "prec_doc": "aihub_115:prec:900001",
        "adjud_doc": "aihub_115:adjud:900002",
        "flags_A1": ["doc_ref_key_mismatch", "evidence_unlocated"],
        "flags_B1": ["answer_missing", "doc_ref_unresolved", "evidence_unlocated"],
        "polarity": {"qa:aihub_115:2099가1:1": "yes", "qa:aihub_115:2099가1:2": "unknown"},
    },
    "mrc016": {
        "records_read": 9,
        "records_parse_error": 1,
        "qa_records": 9,
        "documents": 6,  # 문항 없는 문단(D5·C7)은 지문 아님
        "embedded": 7,
        "qa_records_without_output": 1,
        "qa_by_kind": {"boolean": 1, "choice": 2, "span": 5, "unanswerable": 1},
        "split_conflict_docs": 1,
        "split_conflict_ids": ["qa:aihub_mrc016:Q1", "qa:aihub_mrc016:Q2", "qa:aihub_mrc016:Q4"],
        # 계약 판 7(D2-0069 ⑬): 줄을 넘는 답(Q2)은 공백 접기 대조로 찾음 — 판 6 의 span_relocate_failed 가 아님
        "relocate_failed": [],
        "not_in_options": ["qa:aihub_mrc016:Q7"],
        "span_text": {
            "qa:aihub_mrc016:Q1": "가상 행사",
            "qa:aihub_mrc016:Q3": "한글",
            "qa:aihub_mrc016:Q4": "가상 회관",
            "qa:aihub_mrc016:Q5": "열 개",
        },
        "plausible": {"qa:aihub_mrc016:Q9": "가상 국장"},
        "shared_doc": "aihub_mrc016:D1:C1",
    },
}


def build(out: Path) -> Path:
    for name, obj in P115_FILES.items():
        p = out / P115_DIR / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    for name, data in M016_FILES.items():
        p = out / M016_DIR / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(
            json.dumps({"Dataset": {"name": "가상"}, "data": data}, ensure_ascii=False),
            encoding="utf-8",
        )
    return out


def params(adapter: str) -> dict:
    """register 정식 진입(--params)과 같은 꾸러미 — sources.toml aihub_115·aihub_mrc016 행의 모양을 본뜸(값은 가상)."""
    rights = {"store": "allow", "train": "allow", "evaluate": "allow"}
    if adapter == "p115":
        p = {
            "source": "aihub_115",
            "adapter": "p115",
            "inputs": [f"{P115_DIR}/*.json"],
            "rights": rights,
            "id_fields": [
                {"doc_kind": "p115_precedent", "field": "판례일련번호", "nullable": False},
                {
                    "doc_kind": "p115_adjudication",
                    "field": "행정심판재결례일련번호",
                    "nullable": False,
                },
            ],
            "qa_id_fields": [
                {"subset": "issue_qa", "field": "caseNo", "nullable": False},
                {"subset": "other_qa", "field": "id", "nullable": False},
            ],
            "origin_method": "unknown",
            "qa_extract": "all",
        }
    else:
        p = {
            "source": "aihub_mrc016",
            "adapter": "mrc016",
            "inputs": [f"{M016_DIR}/TL_*.json", f"{M016_DIR}/VL_*.json"],
            "rights": rights,
            "id_fields": [
                {"doc_kind": "mrc016_context", "field": "doc_id", "nullable": False},
                {"doc_kind": "mrc016_context", "field": "context_id", "nullable": False},
            ],
            "qa_id_fields": [{"subset": "all", "field": "question_id", "nullable": False}],
            "origin_method": "unknown",
            "qa_extract": "all",
        }
    return {
        "params": p,
        "source_review": {"source": p["source"], "pending_human_decision": True, "basis": ["가상"]},
    }


if __name__ == "__main__":
    build(Path(sys.argv[1]))
