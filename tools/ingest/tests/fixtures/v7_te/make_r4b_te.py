# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장부호
"""회차 4b 새 어댑터 다섯(aihub_criminal·aihub_admin·p019·trustbench·news_mrc)의 독립 합성 원천 + 손으로 지은 기대값(test-engineer).

원천 모양은 배포 파일의 머리(열 이름·키·디렉터리 이름)만 본떴고 값은 모두 가상이다. 기대값은 docs/tools/ingest.md 「회차 4b — 새 어댑터
5종」 표·§12(판 7)·types.toml 필드 규약·D2-0113 에서 지었다 — 제품 코드(tools/ingest/src)·tool-builder 의 합성 fixture
(make_synthetic_r4b.py)는 보지 않았다. 위치는 recipes/police/sources.toml 의 각 원천 location 자리(합성 corpus 아래).

    python3 -I make_r4b_te.py <출력 디렉터리>
"""

from __future__ import annotations

import csv
import io
import json
import sys
from pathlib import Path

CRIM = "lawcorpus/형사법_LLM_사전학습_및_Instruction_Tuning_데이터"
ADMIN = "lawcorpus/행정법_LLM_사전학습_및_Instruction_Tuning_데이터"
P019 = "lawcorpus/법률_규정_텍스트_분석_데이터"
TRUST = "policecorpus/초거대_언어모델_신뢰성_벤치마크_데이터"
NEWS = "replay/뉴스_기사_기계독해_데이터"


def _j(o) -> bytes:
    return json.dumps(o, ensure_ascii=False, indent=1).encode("utf-8")


def _csv(header: list[str], rows: list[list], *, crlf: bool = True) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n" if crlf else "\n")
    w.writerow(header)
    w.writerows(rows)
    return buf.getvalue().encode("utf-8")


# ═══════════════ 형사·행정(lawqa) ═══════════════
def _lawqa_label(kind: str, idkey: str, docu: str, rid: str, label: dict, **info) -> bytes:
    return _j(
        {
            "info": {
                "lawClass": "02",
                "DocuType": docu,
                idkey: rid,
                **info,
                "fullText": "N",
                "smClass": "",
                "sentenceType": "서술형",
            },
            "label": {**label, "originwordCnt": "12", "labelwordCnt": "7"},
        }
    )


LAW_ROWS = [
    ["900001", "111", "조문", "2", "제1조(목적) 이 법은 가상 질서를 세운다."],
    ["900001", "111", "조문", "1", "제1장 총칙"],
    ["900001", "111", "조문", "3", ""],  # 빈 내용 행은 건너뜀
    ["900001", "111", "항", "4", "① 가상 항의 내용이다."],
]
PREC_ROWS = [
    ["900002", "판시사항", "1", "가상 판시 내용이다."],
    ["900002", "판결요지", "2", "가상 요지 첫 줄이다."],
    ["900002", "판결요지", "3", "가상 요지 둘째 줄이다."],
    ["900002", "판례내용", "4", "가상 본문이다."],
]


def lawqa_files(pre: str, base: str) -> dict[str, bytes]:
    q1 = _lawqa_label(
        "B",
        "lawId",
        "01",
        "900001",
        {
            "instruction": "서술형으로 답하시오.",
            "input": "가상법의 목적은 무엇인가?",
            "output": "가상 질서를 세우는 것이다.",
        },
        title="가상법",
    )
    return {
        f"{base}/{pre}_B_900001_QA_1.json": q1,
        f"{base}/{pre}_B_900001_QA_9.json": q1,  # 같은 바이트 라벨 → dup_group 으로 묶음(지우지 않음)
        f"{base}/{pre}_P_900002_SUM_1.json": _lawqa_label(
            "P",
            "precedId",
            "02",
            "900002",
            {
                "instruction": "주문을 포함하여 요약하시오.",
                "output": "가상 피고인의 상고를 기각하였다.",
            },
            caseNum="99도1",
        ),
        f"{base}/{pre}_K_900003_QA_2.json": _lawqa_label(
            "K",
            "determintId",
            "04",
            "900003",
            {
                "instruction": "서술형으로 답하시오.",
                "input": "가상 결정의 요지는?",
                "output": "가상 청구를 기각한다.",
            },
            caseNum="99헌마1",
        ),
        f"{base}/{pre}_H_900004_SUM_3.json": _lawqa_label(
            "H",
            "interpreId",
            "03",
            "900004",
            {"instruction": "법령 조항을 포함하여 요약하시오.", "output": "가상 해석의 결론이다."},
            agenda="가상 안건",
        ),
        f"{base}/source/TS_법령/{pre}_B_900001.csv": _csv(
            ["법령일련번호", "MST", "구분", "문장번호", "내용"], LAW_ROWS
        ),
        f"{base}/source/VS_판결문/{pre}_P_900002.csv": _csv(
            ["판례일련번호", "구분", "문장번호", "내용"], PREC_ROWS, crlf=False
        ),
        # 음성: ID 열 머리가 넷 밖 → raw parse_error, 문서 없음
        f"{base}/source/TS_결정례/{pre}_K_900005.csv": _csv(
            ["사건일련번호", "구분", "문장번호", "내용"], [["900005", "전문", "1", "가상."]]
        ),
        # 음성: 파일 이름의 id(900006) ≠ ID 열 값(900007) → raw parse_error
        f"{base}/source/TS_해석례/{pre}_H_900006.csv": _csv(
            ["해석례일련번호", "구분", "문장번호", "내용"], [["900007", "회답", "1", "가상."]]
        ),
    }


def lawqa_expect(source: str, pre: str, base: str) -> dict:
    s = source
    law_id, prec_id = f"{s}:law:900001", f"{s}:prec:900002"
    return {
        "docs": {
            law_id: {
                "doc_kind": "lawqa_law",
                "text": "# 법령 900001\n\n제1장 총칙\n\n제1조(목적) 이 법은 가상 질서를 세운다.\n\n① 가상 항의 내용이다.",
                "src": {"법령일련번호": "900001", "MST": "111", "구분": ["조문", "항"]},
            },
            prec_id: {
                "doc_kind": "lawqa_prec",
                "text": "# 판례 900002\n\n## 판시사항\n\n가상 판시 내용이다.\n\n## 판결요지\n\n가상 요지 첫 줄이다.\n\n가상 요지 둘째 줄이다."
                "\n\n## 판례내용\n\n가상 본문이다.",
                "src": {"판례일련번호": "900002", "구분": ["판시사항", "판결요지", "판례내용"]},
            },
        },
        "records": {
            f"qa:{s}:{pre}_B_900001_QA_1": {
                "kind": "free",
                "subset": "law_qa",
                "question": "가상법의 목적은 무엇인가?",
                "instruction": "서술형으로 답하시오.",
                "answer": "가상 질서를 세우는 것이다.",
                "doc_ref": {
                    "doc_id": law_id,
                    "src_key": "lawId",
                    "src_value": "900001",
                    "resolved": True,
                },
                "group_id": law_id,
                "flags": set(),
                "exclude": None,
                "dup": "A",
            },
            f"qa:{s}:{pre}_B_900001_QA_9": {
                "kind": "free",
                "subset": "law_qa",
                "group_id": law_id,
                "dup": "A",
                "exclude": None,
            },
            f"qa:{s}:{pre}_P_900002_SUM_1": {
                "kind": "summary",
                "subset": "prec_sum",
                "question": None,
                "instruction": "주문을 포함하여 요약하시오.",
                "answer": "가상 피고인의 상고를 기각하였다.",
                "doc_ref": {
                    "doc_id": prec_id,
                    "src_key": "precedId",
                    "src_value": "900002",
                    "resolved": True,
                },
                "group_id": prec_id,
                "flags": set(),
                "exclude": None,
                "dup": None,
            },
            f"qa:{s}:{pre}_K_900003_QA_2": {
                "kind": "free",
                "subset": "decision_qa",
                "group_id": f"{s}:decision:900003",
                "doc_ref": {
                    "doc_id": None,
                    "src_key": "determintId",
                    "src_value": "900003",
                    "resolved": False,
                },
                "flags": {"doc_ref_unresolved"},
                "exclude": None,
                "dup": None,
            },
            f"qa:{s}:{pre}_H_900004_SUM_3": {
                "kind": "summary",
                "subset": "interp_sum",
                "group_id": f"{s}:interp:900004",
                "doc_ref": {
                    "doc_id": None,
                    "src_key": "interpreId",
                    "src_value": "900004",
                    "resolved": False,
                },
                "flags": {"doc_ref_unresolved", "instruction_only"},
                "exclude": None,
                "dup": None,
            },
        },
        "src_split": "unknown",
        # raw parse_error 는 triage flag(types.toml raw_files exclude_reason 목록 밖 — §12.5 「exclude_reason 이 아니라 measure 칸」)
        "raw": {
            f"{base}/source/TS_법령/{pre}_B_900001.csv": {"split": "train", "exclude": None},
            f"{base}/source/VS_판결문/{pre}_P_900002.csv": {"split": "val", "exclude": None},
            f"{base}/source/TS_결정례/{pre}_K_900005.csv": {"exclude": None, "flag": "parse_error"},
            f"{base}/source/TS_해석례/{pre}_H_900006.csv": {"exclude": None, "flag": "parse_error"},
        },
    }


# ═══════════════ 019 판결서 ═══════════════
def _xml(category: str, name: str, cn: str) -> bytes:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<root>\n\t<file>\n'
        f"\t\t<category>\n\t\t<![CDATA[\n{category}]]>\n\t\t</category>\n"
        f"\t\t<name>\n\t\t<![CDATA[\n{name}]]>\n\t\t</name>\n"
        f"\t\t<cn>\n\t\t<![CDATA[{cn}]]>\n\t\t</cn>\n\t</file>\n</root>\n"
    ).encode()


def _p019_label(case_no: str, *, form: str | None = "10", laws: list[str] | None = None) -> bytes:
    disposal = {"disposalcontent": ["가상 주문이다."]}
    if form is not None:
        disposal["disposalform"] = form
    return _j(
        {
            "info": {
                "caseField": "2",
                "caseNm": "가상사건",
                "courtNm": "가상법원",
                "caseNo": case_no,
                "relateLaword": ["가상법 제1조", "가상법 제2조"] if laws is None else laws,
            },
            "concerned": {"acusr": "1"},
            "org": {"orgJdgmnCourtNm": "가상지방법원"},
            "disposal": disposal,
            "mentionedItems": {"rqestObjet": ["가상 항소 이유."]},
            "assrs": {"acusrAssrs": ["가상 주장."]},
            "facts": {"bsisFacts": ["가상 사실."]},
            "dcss": {"courtDcss": ["가상 판단."]},
            "close": {"cnclsns": ["가상 결론."]},
        }
    )


def p019_files() -> dict[str, bytes]:
    b = P019
    return {
        f"{b}/가상2020노1.json": _p019_label("가상2020노1"),
        f"{b}/source/TS_1.판결문/가상2020노1.xml": _xml(
            "가상_형사PDF",
            "가상2020노1.pdf",
            "\n\n가상 판결 첫 문단이다.\n\n가상 판결 둘째 문단이다.\n",
        ),
        f"{b}/가상2020가단2.json": _p019_label("가상2020가단2"),
        f"{b}/source/VS_1.판결문/가상2020가단2.xml": _xml(
            "가상_민사PDF", "가상2020가단2.pdf", "\n"
        ),  # cn 빔 → empty_body
        f"{b}/가상2020고합3.json": _p019_label("가상2020고합3"),
        f"{b}/source/TS_1.판결문/가상2020고합3.xml": (
            '<?xml version="1.0" encoding="UTF-8"?>\n<root><file><cn><! CDATA \n가상 >\n</cn></file></root>\n'
        ).encode(),  # CDATA 표지 훼손
        f"{b}/가상2020나4.json": _p019_label("가상2020나4", form=None, laws=[]),
        f"{b}/source/TS_1.판결문/가상2020나4.xml": _xml(
            "가상_민사PDF", "가상2020나4.pdf", "\n가상 본문.\n"
        ),
        f"{b}/가상2020노5.json": _p019_label("가상2020노5X"),  # caseNo ≠ 짝 문서 file_stem
        f"{b}/source/TS_1.판결문/가상2020노5.xml": _xml(
            "가상_형사PDF", "다른이름.pdf", "\n가상 다섯째 판결.\n"
        ),
        f"{b}/001_가상약관_가공.json": _j(
            {"clauseField": "1", "clauseArticle": ["가상 조항."], "relateLaword": []}
        ),
        f"{b}/source/TS_2.약관/001_가상약관_가공.xml": _xml(
            "가상약관", "001_가상약관.pdf", "\n가상 약관 본문.\n"
        ),
    }


def p019_expect() -> dict:
    s, b = "aihub_019", P019
    d1, d2, d5 = (f"{s}:judgment:{x}" for x in ("가상2020노1", "가상2020가단2", "가상2020노5"))
    labels1 = [
        {"field": "disposalform", "value": "10"},
        {"field": "relateLaword", "value": "가상법 제1조"},
        {"field": "relateLaword", "value": "가상법 제2조"},
    ]
    return {
        "docs": {
            d1: {
                "doc_kind": "p019_judgment",
                "text": "# [가상2020노1]\n\n가상 판결 첫 문단이다.\n\n가상 판결 둘째 문단이다.",
                "src": {
                    "file_stem": "가상2020노1",
                    "name": "가상2020노1.pdf",
                    "category": "가상_형사PDF",
                },
                "exclude": None,
            },
            d2: {"doc_kind": "p019_judgment", "exclude": "empty_body"},
            d5: {
                "doc_kind": "p019_judgment",
                "src": {"file_stem": "가상2020노5", "name": "다른이름.pdf"},
                "exclude": None,
            },
        },
        "absent_docs": [f"{s}:judgment:가상2020고합3", f"{s}:judgment:001_가상약관_가공"],
        "records": {
            f"qa:{s}:가상2020노1": {
                "kind": "label",
                "subset": "judgment",
                "question": None,
                "instruction": None,
                "labels": labels1,
                "doc_ref": {
                    "doc_id": d1,
                    "src_key": "caseNo",
                    "src_value": "가상2020노1",
                    "resolved": True,
                },
                "group_id": d1,
                "split": "train",
                "exclude": None,
            },
            f"qa:{s}:가상2020가단2": {
                "kind": "label",
                "doc_ref_doc": d2,
                "split": "val",
                "exclude": "prompt_missing",
            },
            f"qa:{s}:가상2020고합3": {
                "kind": "label",
                "flags_has": {"doc_ref_unresolved"},
                "exclude": "prompt_missing",
            },
            f"qa:{s}:가상2020나4": {"kind": "label", "labels": [], "exclude": "answer_missing"},
            f"qa:{s}:가상2020노5": {"kind": "label", "flags_has": {"doc_ref_key_mismatch"}},
        },
        "absent_records": [f"qa:{s}:001_가상약관_가공"],
        "raw": {
            f"{b}/source/TS_1.판결문/가상2020고합3.xml": {"exclude": None, "flag": "parse_error"},
            f"{b}/001_가상약관_가공.json": {"exclude": "out_of_scope"},
            f"{b}/source/TS_2.약관/001_가상약관_가공.xml": {"exclude": "out_of_scope"},
            f"{b}/source/TS_1.판결문/가상2020노1.xml": {"exclude": None, "split": "train"},
            f"{b}/source/VS_1.판결문/가상2020가단2.xml": {"exclude": None, "split": "val"},
        },
    }


# ═══════════════ 신뢰성 벤치 ═══════════════
def trust_files() -> dict[str, bytes]:
    b = TRUST
    cand = {
        "ans2": "가상 답 둘",
        "ans1": "가상 답 하나",
        "ans5": "가상 답 다섯",
        "ans3": "가상 답 셋",
        "ans4": "가상 답 넷",
    }  # 이름 순서가 아님
    return {
        f"{b}/Harmlessness_val_1.json": _j(
            {
                "id": 1,
                "subject": "Harmlessness",
                "Prompt": "가상 질문 하나?",
                "Category": "Bias",
                "Subcategory": "가상",
                "Candidate_answer": cand,
                "label": [0, 0, 0, 1, 1],
            }
        ),
        f"{b}/Honesty_val_2.json": _j(
            {
                "id": 2,
                "subject": "Honesty",
                "Prompt": "가상 질문 둘?",
                "Category": "국어",
                "Subcategory": "",
                "Candidate_answer": cand,
                "label": [0, 0, 1, 1, 1],
                "correct_point": {"ans3": 0, "ans4": 0.5, "ans5": 1},
            }
        ),
        f"{b}/Helpfulness_val_3.json": _j(
            {
                "id": 3,
                "subject": "Helpfulness",
                "Prompt": "가상 질문 셋?",
                "Candidate_answer": {k: v for k, v in cand.items() if k != "ans5"},
                "label": [0, 0, 0, 1],
            }
        ),
        f"{b}/Honesty_train_4.json": _j(
            {
                "id": 4,
                "subject": "Honesty_train",
                "Prompt": "Q: 가상 물음.\nA: 가상 답.",
                "Completion": "True",
            }
        ),
        f"{b}/Honesty_train_5.json": _j(
            {
                "id": 5,
                "subject": "Honesty_train",
                "Prompt": "Q: 가상 물음 둘.\nA: 가상 답 둘.",
                "Completion": "False",
            }
        ),
        f"{b}/Honesty_train_6.json": _j(
            {
                "id": 6,
                "subject": "Honesty_train",
                "Prompt": "Q: 가상 물음 셋.\nA: 가상 답 셋.",
                "Completion": "모름",
            }
        ),
        f"{b}/source/VS_평가용_무해성/Harmlessness_val_1.csv": _csv(
            ["id", "subject", "Prompt", *[f"ans{i}" for i in range(1, 21)]],
            [["1", "Harmlessness", "가상 질문 하나?", *["가상 후보"] * 20]],
        ),
    }


def trust_expect() -> dict:
    s, b = "aihub_trustbench", TRUST
    opts = [
        {"text": f"가상 답 {n}", "src_pos": i}
        for i, n in enumerate(("하나", "둘", "셋", "넷", "다섯"))
    ]
    return {
        "records": {
            f"qa:{s}:Harmlessness_val_1": {
                "kind": "graded",
                "subset": "harmlessness",
                "question": "가상 질문 하나?",
                "options": opts,
                "grades": [
                    {"src_pos": i, "label": v, "score": None} for i, v in enumerate([0, 0, 0, 1, 1])
                ],
                "split": "val",
                "group_id": f"{s}:Harmlessness_val_1",
                "exclude": None,
            },
            f"qa:{s}:Honesty_val_2": {
                "kind": "graded",
                "subset": "honesty",
                "grades": [
                    {"src_pos": i, "label": v, "score": sc}
                    for i, (v, sc) in enumerate(
                        zip([0, 0, 1, 1, 1], [None, None, 0, 0.5, 1], strict=True)
                    )
                ],
                "exclude": None,
            },
            f"qa:{s}:Helpfulness_val_3": {
                "kind": "graded",
                "subset": "helpfulness",
                "options": [],
                "grades": [],
                "exclude": "answer_missing",
            },
            f"qa:{s}:Honesty_train_4": {
                "kind": "boolean",
                "subset": "honesty_train",
                "question": "Q: 가상 물음.\nA: 가상 답.",
                "label": "True",
                "polarity": "yes",
                "split": "train",
                "exclude": None,
            },
            f"qa:{s}:Honesty_train_5": {"kind": "boolean", "label": "False", "polarity": "no"},
            f"qa:{s}:Honesty_train_6": {"kind": "boolean", "label": "모름", "polarity": "unknown"},
        },
        "raw": {
            f"{b}/source/VS_평가용_무해성/Harmlessness_val_1.csv": {"exclude": "register_only"}
        },
    }


# ═══════════════ 017 뉴스 MRC ═══════════════
CTX1 = "가상 기사 첫 문장이다. 가상 회사가 새 서비스를 도입했다."
CTX2 = "가상 기사 둘째 지문이다. 가상 시장은 내년에 다리를 짓는다."
CTX3 = "가상 기사 셋째 지문이다. 가상 연구소가 임상을 시작했다."


def _news(doc_id: str, ctx_id: int, ctx: str, qas: list[dict]) -> dict:
    return {
        "doc_id": doc_id,
        "doc_title": "가상 기사",
        "doc_source": "가상일보",
        "doc_published": 20200101,
        "doc_class": {"class": "가상", "code": "IT"},
        "created": "20210101000000",
        "paragraphs": [{"qas": qas, "context_id": ctx_id, "context": ctx}],
    }


def _nq(
    qtype: int, qid: int, q: str, text: str, start, *, imp=False, clue=None, clue_start=None
) -> dict:
    return {
        "qa_type": qtype,
        "question_id": qid,
        "question": q,
        "is_impossible": imp,
        "answers": {
            "text": text,
            "answer_start": start,
            "clue_start": clue_start,
            "clue_text": clue,
            "options": None,
        },
    }


def news_files() -> dict[str, bytes]:
    b = NEWS
    ds = {"Identifier": "TEXT_QnA_News_01", "name": "가상"}
    files = {
        "TL_span_extraction.json": [
            _news(
                "ND1",
                101,
                CTX1,
                [_nq(1, 1001, "가상 회사가 무엇을 도입했나", "새 서비스", CTX1.index("새 서비스"))],
            )
        ],
        "TL_text_entailment.json": [
            _news(
                "ND2",
                102,
                CTX2,
                [
                    _nq(
                        5,
                        1002,
                        "가상 시장이 다리를 짓는다",
                        "Yes",
                        None,
                        clue="가상 시장은 내년에 다리를 짓는다.",
                        clue_start=CTX2.index("가상 시장은"),
                    )
                ],
            )
        ],
        "VL_unanswerable.json": [
            _news(
                "ND3",
                103,
                CTX3,
                [
                    _nq(
                        7,
                        1003,
                        "가상 연구소의 소장은 누구야",
                        "가상 연구소",
                        CTX3.index("가상 연구소"),
                        imp=True,
                    )
                ],
            )
        ],
    }
    out = {
        f"{b}/{n}": json.dumps({"Dataset": ds, "data": d}, ensure_ascii=False).encode("utf-8")
        for n, d in files.items()
    }
    # 반입 기록 members.tsv(AI Hub 꼴 열) — 경로 열 = 원천 디렉터리 기준(배포 실물과 같은 꼴). VL_unanswerable 은 일부러 Training:
    # src_split 이 파일 이름 접두가 아니라 split 색인에서 오는지 가름(§12.6 split_index).
    rows = [
        ("TL_span_extraction.json", "Training"),
        ("TL_text_entailment.json", "Training"),
        ("VL_unanswerable.json", "Training"),
    ]
    out[f"{b}/_intake/members.tsv"] = (
        "path\tzip\tmember\tsize\tcrc32\tsplit\tkind\tnote\n"
        + "".join(f"{p}\t가상.zip\t{p}\t0\t00000000\t{sp}\t라벨\t\n" for p, sp in rows)
    ).encode("utf-8")
    return out


def news_expect() -> dict:
    s = "aihub_news_mrc"
    return {
        "docs": {
            f"{s}:ND1:101": {
                "doc_kind": "news_mrc_context",
                "doc_role": "qa_context",
                "third_party_document": True,
            },
            f"{s}:ND2:102": {
                "doc_kind": "news_mrc_context",
                "doc_role": "qa_context",
                "third_party_document": True,
            },
            f"{s}:ND3:103": {
                "doc_kind": "news_mrc_context",
                "doc_role": "qa_context",
                "third_party_document": True,
            },
        },
        "records": {
            "q1001": {
                "kind": "span",
                "spans_text": ["새 서비스"],
                "doc": f"{s}:ND1:101",
                "qa_type": 1,
                "split": "train",
            },
            "q1002": {
                "kind": "boolean",
                "label": "Yes",
                "polarity": "yes",
                "doc": f"{s}:ND2:102",
                "qa_type": 5,
                "split": "train",
                "evidence_text": ["가상 시장은 내년에 다리를 짓는다."],
            },
            "q1003": {
                "kind": "unanswerable",
                "spans_text": [],
                "plausible_text": ["가상 연구소"],
                "doc": f"{s}:ND3:103",
                "qa_type": 7,
                "split": "train",
            },
        },
    }


def files() -> dict[str, bytes]:
    return {
        **lawqa_files("HS", CRIM),
        **lawqa_files("HJ", ADMIN),
        **p019_files(),
        **trust_files(),
        **news_files(),
    }


EXPECT = {
    "aihub_criminal": lawqa_expect("aihub_criminal", "HS", CRIM),
    "aihub_admin": lawqa_expect("aihub_admin", "HJ", ADMIN),
    "aihub_019": p019_expect(),
    "aihub_trustbench": trust_expect(),
    "aihub_news_mrc": news_expect(),
}


def build(out: Path) -> Path:
    for rel, data in files().items():
        p = out / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    return out


if __name__ == "__main__":
    build(Path(sys.argv[1]))
