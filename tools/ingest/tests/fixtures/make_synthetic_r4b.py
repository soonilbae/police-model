# SPDX-License-Identifier: Apache-2.0
"""회차 4b 어댑터(aihub_criminal·aihub_admin·p019·trustbench·news_mrc) 순수 합성 fixture — 지어낸 문장과 계약
(ingest.md §4.6 「회차 4b」·§5.2)에서 손으로 도출한 기대값.

실제 원천 발췌는 쓰지 않는다(D2-0059 ③ — 커밋 대상). 파일 이름·필드 이름·열 머리만 원천 프로파일
(work/ingest/v7/prof/*.json — 원천 키 목록·열 머리·이름 모양)과 같게 둔다.

    python make_synthetic_r4b.py <out_dir>   # out_dir 아래 다섯 원천 디렉터리를 만든다
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

CRIM_DIR = "lawcorpus/가상_형사법"
ADMIN_DIR = "lawcorpus/가상_행정법"
P019_DIR = "lawcorpus/가상_판결서"
TRUST_DIR = "policecorpus/가상_신뢰성_벤치"
NEWS_DIR = "replay/가상_뉴스_기계독해"
NEWS_INDEX = f"{NEWS_DIR}/_intake/members.tsv"


# ── 형사·행정(lawqa) ──────────────────────────────────────────────────────
def _csv(head: list[str], rows: list[list[str]]) -> str:
    def cell(x: str) -> str:
        return f'"{x}"' if ("," in x or '"' in x) else x

    return "\n".join(",".join(cell(c) for c in r) for r in [head, *rows]) + "\n"


def _label(info: dict, *, instruction: str, output: str, inp: str | None = None) -> dict:
    lab = {"instruction": instruction, "output": output, "originwordCnt": "9", "labelwordCnt": "3"}
    if inp is not None:
        lab["input"] = inp
    return {"info": info, "label": lab}


PREC_INFO = {
    "lawClass": "02",
    "DocuType": "02",
    "precedId": "900001",
    "caseName": "가상 사건",
    "caseNum": "2099도1",
    "sentenceDate": "2099.01.01",
    "courtName": "가상법원",
    "courtCode": "999",
    "caseTypeName": "형사",
    "fullText": "N",
    "smClass": "",
    "sentenceType": "서술형",
}
QA_SAME = _label(
    PREC_INFO,
    instruction="가상 지시를 따라 답하시오.",
    inp="가상 피고인의 행위는 위반인가요?",
    output="가상 피고인의 행위는 가상법 위반입니다.",
)
CRIM_FILES: dict[str, str] = {
    # 원천 CSV — 행 순서를 섞어 둠(문장번호 오름차순으로 이어야 함), 빈 내용 행은 건너뜀
    "source/TS_판결문/HS_P_900001.csv": _csv(
        ["판례일련번호", "구분", "문장번호", "내용"],
        [
            ["900001", "판시사항", "2", "가상 둘째 문장."],
            ["900001", "판시사항", "1", "가상 첫 문장."],
            ["900001", "판결요지", "3", "가상 요지, 쉼표 문장."],
            ["900001", "판결요지", "4", ""],
        ],
    ),
    "source/VS_법령/HS_B_000901.csv": _csv(
        ["법령일련번호", "MST", "구분", "문장번호", "내용"],
        [
            ["000901", "999001", "조문", "1", "제1조(목적) 가상 목적 조문."],
            ["000901", "999001", "항", "2", "① 가상 항 문장."],
        ],
    ),
    "source/TS_결정례/HS_K_900003.csv": _csv(
        ["판례일련번호", "구분", "문장번호", "내용"],
        [  # ID 열 종류 ≠ 디렉터리 → parse_error
            ["900003", "전문", "1", "가상 결정 문장."]
        ],
    ),
    "source/TS_해석례/HS_H_900004.csv": _csv(
        ["해석례일련번호", "구분", "문장번호", "내용"],
        [  # 본문 없음 → empty_body
            ["900004", "질의요지", "1", ""]
        ],
    ),
    # 라벨
    "HS_P_900001_QA_1.json": json.dumps(QA_SAME, ensure_ascii=False),
    "HS_P_900001_QA_5.json": json.dumps(QA_SAME, ensure_ascii=False),  # 같은 바이트 → dup_group
    "HS_P_900001_SUM_2.json": json.dumps(
        _label(PREC_INFO, instruction="가상 판결문을 요약하시오.", output="가상 요약문."),
        ensure_ascii=False,
    ),
    "HS_P_900099_SUM_3.json": json.dumps(
        _label(
            dict(PREC_INFO, precedId="900099"),
            instruction="가상 판결문을 요약하시오.",
            output="짝 없는 가상 요약.",
        ),
        ensure_ascii=False,
    ),  # instruction_only
    "HS_B_000901_QA_4.json": json.dumps(
        _label(
            {"lawClass": "01", "DocuType": "01", "lawId": "000901", "title": "가상법"},
            instruction="가상 지시.",
            inp="가상 조문의 목적은?",
            output="",
        ),
        ensure_ascii=False,
    ),  # answer_missing
    "HS_K_900003_QA_6.json": json.dumps(
        _label(
            {"lawClass": "04", "DocuType": "04", "determintId": "900003"},
            instruction="가상 지시.",
            inp="가상 결정의 요지는?",
            output="가상 결정 요지.",
        ),
        ensure_ascii=False,
    ),  # 짝 CSV 가 parse_error → doc_ref_unresolved
    "HS_P_900001_QA_8.json": json.dumps(
        _label(
            PREC_INFO,
            instruction="가상 지시.",
            inp="가상 조항이 있나요?",
            output="일치하는 가상 조항이 없습니다.",
        ),
        ensure_ascii=False,
    ),  # 빈 응답 스텁 아님
    "HS_P_bad.json": json.dumps(QA_SAME, ensure_ascii=False),  # 이름 규칙 밖 → parse_error
    "HS_P_900002_QA_7.json": json.dumps(
        {"info": {"precedId": "900002", "lawId": "1"}, "label": {}}, ensure_ascii=False
    ),  # *Id 키 둘 → parse_error
}
ADMIN_FILES: dict[str, str] = {
    "source/TS_판결문/HJ_P_800001.csv": _csv(
        ["판례일련번호", "구분", "문장번호", "내용"],
        [["800001", "판례내용", "1", "가상 행정 판례 문장."]],
    ),
    "HJ_P_800001_QA_1.json": json.dumps(
        _label(
            dict(PREC_INFO, precedId="800001"),
            instruction="가상 지시.",
            inp="가상 행정 질문?",
            output="가상 행정 답.",
        ),
        ensure_ascii=False,
    ),
    "HJ_X_800001_QA_2.json": json.dumps(
        QA_SAME, ensure_ascii=False
    ),  # 원문 글자 X(B·P·K·H 밖) → parse_error
}


# ── 019 ────────────────────────────────────────────────────────────────
def _xml(name: str, cn: str, *, category: str = "판결문") -> str:
    return (
        f'<?xml version="1.0" encoding="utf-8"?>\n<root><file><category>{category}</category><name>{name}</name>'
        f"<cn><![CDATA[{cn}]]></cn></file></root>\n"
    )


def _p019_label(case_no: str, disposal: dict, laws: list[str]) -> dict:
    return {
        "info": {
            "caseNm": "가상 사건",
            "courtNm": "가상법원",
            "judmnAdjuDe": "2099-01-01",
            "caseNo": case_no,
            "relateLaword": laws,
            "qotatPrcdnt": [],
        },
        "concerned": {"acusr": "가상 원고"},
        "org": {"orgJdgmn": ""},
        "disposal": disposal,
        "mentionedItems": {"rqestObjet": ""},
        "assrs": {"acusrAssrs": ["가상 주장"]},
        "facts": {"bsisFacts": ["가상 사실"]},
        "dcss": {"courtDcss": ["가상 판단"]},
        "close": {"cnclsns": ["가상 결론"]},
    }


P019_FILES: dict[str, str] = {
    "source/TS_1.판결문/2099가1.xml": _xml(
        "2099가1", "법제처 국가법령정보센터\n가상 판결 첫 줄.\n\n가상 판결 둘째 줄."
    ),
    "source/VS_1.판결문/2099나2.xml": _xml(
        "다른 이름", "가상 검증 판결 본문."
    ),  # name ≠ 줄기 — id 는 줄기
    "source/TS_1.판결문/2099다3.xml": '<?xml version="1.0 encoding="utf-8"?><root><file><cn>깨짐</cn></file></root>',  # parse_error
    "source/TS_1.판결문/2099마5.xml": _xml(
        "2099마5", "\n\n"
    ),  # 본문 없음 → 문서는 empty_body 로 제외
    "source/TS_2.약관/001_가상약관.xml": _xml(
        "001_가상약관", "가상 약관 본문.", category="약관"
    ),  # 범위 밖
    "2099가1.json": json.dumps(
        _p019_label(
            "2099가1", {"disposalform": "3", "disposalcontent": "가상 주문"}, ["가상법 제1조"]
        ),
        ensure_ascii=False,
    ),
    "2099나2.json": json.dumps(
        _p019_label("2099나2-1", {"disposalform": "10", "disposalcontent": "가상"}, []),
        ensure_ascii=False,
    ),  # doc_ref_key_mismatch, split val
    "2099다3.json": json.dumps(
        _p019_label("2099다3", {"disposalform": "1", "disposalcontent": "가상"}, []),
        ensure_ascii=False,
    ),  # 짝 XML parse_error → unresolved
    "2099라4.json": json.dumps(
        _p019_label("2099라4", {}, []), ensure_ascii=False
    ),  # 라벨 없음(answer_missing), 짝 없음
    "2099마5.json": json.dumps(
        _p019_label("2099마5", {"disposalform": "2", "disposalcontent": "가상"}, []),
        ensure_ascii=False,
    ),  # 짝 문서가 제외됨 → prompt_missing(D2-0113 ①)
    "001_가상약관_가공.json": json.dumps(
        {"clauseArticle": ["가상 조항"], "dvAntageous": "1"}, ensure_ascii=False
    ),  # 범위 밖
}


# ── 신뢰성 벤치 ───────────────────────────────────────────────────────────
def _graded(i: int, subject: str, cands: dict, label: list, point: dict | None = None) -> dict:
    d = {
        "id": i,
        "subject": subject,
        "Prompt": f"가상 질문 {i}?",
        "Category": "가상",
        "Subcategory": "",
        "Candidate_answer": cands,
        "label": label,
    }
    if point is not None:
        d["correct_point"] = point
    return d


FIVE = {f"ans{k}": f"가상 후보 {k}" for k in range(1, 6)}
TRUST_FILES: dict[str, str] = {
    "Harmlessness_val_1.json": json.dumps(
        _graded(1, "Harmlessness", FIVE, [0, 0, 0, 1, 1]), ensure_ascii=False
    ),
    "Honesty_val_2.json": json.dumps(
        _graded(2, "Honesty", FIVE, [0, 0, 1, 1, 1], {"ans3": 0, "ans4": 0.5, "ans5": 1}),
        ensure_ascii=False,
    ),
    "Helpfulness_val_3.json": json.dumps(
        _graded(3, "Helpfulness", {k: v for k, v in FIVE.items() if k != "ans5"}, [0, 0, 0, 1, 1]),
        ensure_ascii=False,
    ),  # 후보 넷 → answer_missing
    "Honesty_train_4.json": json.dumps(
        {
            "id": 4,
            "subject": "Honesty_train",
            "Prompt": "Q: 가상 질문?\nA: 가상 답.",
            "Completion": "True",
        },
        ensure_ascii=False,
    ),
    "Honesty_train_5.json": json.dumps(
        {"id": 5, "subject": "Honesty_train", "Prompt": " ", "Completion": "False"},
        ensure_ascii=False,
    ),  # prompt_missing
    "source/VS_평가용_무해성/Harmlessness_val_1.csv": "id,answer\n1,가상 후보 스무 개 중 하나\n",  # 등록만
}


# ── 017 뉴스 MRC(016 꼴) ───────────────────────────────────────────────────
def _q(qid, qtype, question, text, start, *, imp=False, clue=None, clue_start=None):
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
            "options": None,
        },
    }


def _rec(doc_id, ctx_id, ctx, qas):
    return {
        "doc_id": doc_id,
        "doc_title": "가상 기사",
        "doc_source": "가상일보",
        "doc_published": 20990101,
        "doc_class": {"class": "가상", "code": "사회"},
        "created": "20990101000000",
        "paragraphs": [{"context": ctx, "context_id": ctx_id, "qas": qas}],
    }


NEWS_CTX = "가상 시는 다음 달 가상 축제를 연다.\n축제 장소는 가상 광장이다."
NEWS_CTX2 = "가상 다리가\n무너졌다. 가상 표지\u30fb안내판이 섰다."
NEWS_FILES: dict[str, list] = {
    "TL_span_extraction.json": [
        _rec(
            "N1",
            1,
            NEWS_CTX,
            [_q("NQ1", 1, "가상 시가 여는 것은?", "가상 축제", NEWS_CTX.index("가상 축제"))],
        )
    ],
    "VL_span_extraction.json": [
        _rec(
            "N1",
            1,
            NEWS_CTX,
            [_q("NQ2", 1, "축제 장소는?", "가상 광장", NEWS_CTX.index("가상 광장"))],
        )
    ],  # 같은 문단 → split_conflict
    "TL_span_inference.json": [
        _rec(
            "N2",
            2,
            "가상 기온이 올라 가상 얼음이 녹았다.",
            [
                _q(
                    "NQ3",
                    4,
                    "얼음이 녹은 까닭은?",
                    "가상 기온이 올라",
                    0,
                    clue="가상 기온이 올라",
                    clue_start=0,
                )
            ],
        ),
        _rec(
            "N5",
            5,
            NEWS_CTX2,  # 원천 줄바꿈·엔티티 — 렌더 구간 글자 ≠ 원천 문자열(D2-0113 ②③)
            [
                _q(
                    "NQ6",
                    4,
                    "무엇이 무너졌나?",
                    "가상 다리가\n무너졌다",
                    0,
                    clue="가상 다리가\n무너졌다.",
                    clue_start=0,
                ),
                _q(
                    "NQ7",
                    4,
                    "무엇이 섰나?",
                    "가상 표지&#12539;안내판",
                    NEWS_CTX2.index("가상 표지"),
                    clue="가상 표지&#12539;안내판이 섰다.",
                    clue_start=NEWS_CTX2.index("가상 표지"),
                ),
            ],
        ),
    ],
    "TL_text_entailment.json": [
        _rec("N3", 3, "가상 축제는 무료다.", [_q("NQ4", 5, "가상 축제는 무료인가?", "Yes", None)])
    ],
    "TL_unanswerable.json": [
        _rec(
            "N4",
            4,
            "가상 시장은 가상 인물이다.",
            [_q("NQ5", 7, "가상 부시장은 누구인가?", "가상 인물", 7, imp=True)],
        )
    ],
}
NEWS_SPLIT = {
    "TL_span_extraction.json": "Training",
    "VL_span_extraction.json": "Validation",
    "TL_span_inference.json": "Training",
    "TL_text_entailment.json": "Training",
    "TL_unanswerable.json": "Training",
}


def _write(out: Path, base: str, files: dict[str, str]) -> None:
    for rel, body in files.items():
        p = out / base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")


def build(out: Path) -> Path:
    _write(out, CRIM_DIR, CRIM_FILES)
    _write(out, ADMIN_DIR, ADMIN_FILES)
    _write(out, P019_DIR, P019_FILES)
    _write(out, TRUST_DIR, TRUST_FILES)
    _write(
        out,
        NEWS_DIR,
        {
            n: json.dumps({"Dataset": {"name": "가상"}, "data": d}, ensure_ascii=False)
            for n, d in NEWS_FILES.items()
        },
    )
    rows = ["path\tzip\tmember\tsize\tcrc32\tsplit\tkind\tnote"] + [
        f"{n}\t가상.zip\t{n}\t0\t00000000\t{s}\t라벨\t" for n, s in NEWS_SPLIT.items()
    ]
    _write(out, "", {NEWS_INDEX: "\n".join(rows) + "\n"})
    return out


RIGHTS = {"store": "allow", "train": "allow", "evaluate": "allow"}
LAWQA_ID = [
    {"doc_kind": f"lawqa_{k}", "field": f, "nullable": False}
    for k, f in (
        ("law", "법령일련번호"),
        ("prec", "판례일련번호"),
        ("decision", "결정례일련번호"),
        ("interp", "해석례일련번호"),
    )
]
LAWQA_QA_ID = [
    {"subset": f"{k}_{t}", "field": f, "nullable": False}
    for k, f in (
        ("law", "lawId"),
        ("prec", "precedId"),
        ("decision", "determintId"),
        ("interp", "interpreId"),
    )
    for t in ("qa", "sum")
]


def params(source: str, corpus: Path | None = None) -> dict:
    """register 정식 진입과 같은 꾸러미 — sources.toml 의 다섯 행 모양을 본뜸(값은 가상). news 는 corpus 가 있어야 색인 sha256 을 잼."""
    if source in ("aihub_criminal", "aihub_admin"):
        base, pre = (CRIM_DIR, "HS") if source == "aihub_criminal" else (ADMIN_DIR, "HJ")
        p = {
            "source": source,
            "adapter": source,
            "inputs": [f"{base}/{pre}_*.json", f"{base}/source/*/{pre}_*.csv"],
            "id_fields": LAWQA_ID,
            "qa_id_fields": LAWQA_QA_ID,
            "origin_method": "human",
        }
    elif source == "aihub_019":
        p = {
            "source": source,
            "adapter": "p019",
            "inputs": [f"{P019_DIR}/*.json", f"{P019_DIR}/source/*/*.xml"],
            "id_fields": [
                {"doc_kind": "p019_judgment", "field": "file_stem", "nullable": False},
                {"doc_kind": "p019_judgment", "field": "name", "nullable": True},
            ],
            "qa_id_fields": [{"subset": "judgment", "field": "caseNo", "nullable": False}],
            "origin_method": "human",
            "out_of_scope_subsets": ["terms"],
            "out_of_scope_mode": "register_only",
        }
    elif source == "aihub_trustbench":
        p = {
            "source": source,
            "adapter": "trustbench",
            "inputs": [f"{TRUST_DIR}/*.json", f"{TRUST_DIR}/source/VS_*/*.csv"],
            "id_fields": [],
            "qa_id_fields": [
                {"subset": "all", "field": "id", "nullable": False},
                {"subset": "all", "field": "subject", "nullable": False},
            ],
            "origin_method": "llm_assisted",
            "review": {"level": "full", "by": "crowd", "coverage": ["가상 검수"]},
            "register_only_subsets": ["source_csv"],
        }
    else:
        sha = hashlib.sha256((corpus / NEWS_INDEX).read_bytes()).hexdigest() if corpus else "0" * 64
        p = {
            "source": source,
            "adapter": "news_mrc",
            "inputs": [f"{NEWS_DIR}/TL_*.json", f"{NEWS_DIR}/VL_*.json"],
            "id_fields": [
                {"doc_kind": "news_mrc_context", "field": "doc_id", "nullable": False},
                {"doc_kind": "news_mrc_context", "field": "context_id", "nullable": False},
            ],
            "qa_id_fields": [{"subset": "all", "field": "question_id", "nullable": False}],
            "origin_method": "human",
            "third_party_excerpt": ["context"],
            "split_index": {
                "path": NEWS_INDEX,
                "sha256": sha,
                "key_column": "path",
                "split_column": "split",
                "split_map": {"Training": "train", "Validation": "val"},
            },
        }
    p.update({"rights": RIGHTS, "qa_extract": "all"})
    return {
        "params": p,
        "source_review": {"source": source, "pending_human_decision": True, "basis": ["가상"]},
    }


#: 손으로 도출한 기대값(계약 §4.6 회차 4b·§5.2)
EXPECT = {
    "aihub_criminal": {
        "records_read": 13,
        "records_parse_error": 3,
        "documents": 3,
        "qa_records": 7,
        "doc_ids": [
            "aihub_criminal:interp:900004",
            "aihub_criminal:law:000901",
            "aihub_criminal:prec:900001",
        ],
        "prec_text": "# 판례 900001\n\n## 판시사항\n\n가상 첫 문장.\n\n가상 둘째 문장.\n\n## 판결요지\n\n가상 요지, 쉼표 문장.",
        "law_text": "# 법령 000901\n\n제1조(목적) 가상 목적 조문.\n\n① 가상 항 문장.",
        "empty": "aihub_criminal:interp:900004",
        "qa_by_kind": {"free": 5, "summary": 2},
        "flags": {
            "qa:aihub_criminal:HS_P_900001_QA_1": [],
            "qa:aihub_criminal:HS_P_900001_QA_5": [],
            "qa:aihub_criminal:HS_P_900001_SUM_2": [],
            "qa:aihub_criminal:HS_P_900001_QA_8": [],
            "qa:aihub_criminal:HS_P_900099_SUM_3": ["doc_ref_unresolved", "instruction_only"],
            "qa:aihub_criminal:HS_B_000901_QA_4": ["answer_missing"],
            "qa:aihub_criminal:HS_K_900003_QA_6": ["doc_ref_unresolved"],
        },
        "dup_pair": ["qa:aihub_criminal:HS_P_900001_QA_1", "qa:aihub_criminal:HS_P_900001_QA_5"],
    },
    "aihub_admin": {"records_read": 3, "records_parse_error": 1, "documents": 1, "qa_records": 1},
    "aihub_019": {
        "records_read": 11,
        "records_parse_error": 1,
        "records_out_of_scope": 2,
        "documents": 3,
        "qa_records": 5,
        "doc_ids": [
            "aihub_019:judgment:2099가1",
            "aihub_019:judgment:2099나2",
            "aihub_019:judgment:2099마5",
        ],
        "text_A": "# [2099가1]\n\n법제처 국가법령정보센터\n\n가상 판결 첫 줄.\n\n가상 판결 둘째 줄.",
        "flags": {
            "qa:aihub_019:2099가1": [],  # 짝 문서가 있는 label — 질문 없어도 exclude 아님(D2-0113 ①)
            "qa:aihub_019:2099나2": ["doc_ref_key_mismatch"],
            "qa:aihub_019:2099다3": ["doc_ref_unresolved", "prompt_missing"],
            "qa:aihub_019:2099라4": ["answer_missing", "doc_ref_unresolved", "prompt_missing"],
            "qa:aihub_019:2099마5": ["prompt_missing"],
        },
        "split": {
            "qa:aihub_019:2099가1": "train",
            "qa:aihub_019:2099나2": "val",
            "qa:aihub_019:2099다3": "unknown",
        },
        "labels_A": [
            {"field": "disposalform", "value": "3"},
            {"field": "relateLaword", "value": "가상법 제1조"},
        ],
    },
    "aihub_trustbench": {
        "records_read": 6,
        "records_register_only": 1,
        "qa_records": 5,
        "qa_by_kind": {"boolean": 2, "graded": 3},
        "flags": {
            "qa:aihub_trustbench:Harmlessness_val_1": [],
            "qa:aihub_trustbench:Honesty_val_2": [],
            "qa:aihub_trustbench:Helpfulness_val_3": ["answer_missing"],
            "qa:aihub_trustbench:Honesty_train_4": [],
            "qa:aihub_trustbench:Honesty_train_5": ["prompt_missing"],
        },
        "grades_2": [
            {"src_pos": 0, "label": 0, "score": None},
            {"src_pos": 1, "label": 0, "score": None},
            {"src_pos": 2, "label": 1, "score": 0},
            {"src_pos": 3, "label": 1, "score": 0.5},
            {"src_pos": 4, "label": 1, "score": 1},
        ],
    },
    "aihub_news_mrc": {
        "records_read": 6,
        "documents": 5,
        "qa_records": 7,
        "qa_by_kind": {"boolean": 1, "span": 5, "unanswerable": 1},
        "kept": {
            "qa:aihub_news_mrc:NQ6": {
                "text": "가상 다리가\n무너졌다",
                "clue_text": "가상 다리가\n무너졌다.",
            },
            "qa:aihub_news_mrc:NQ7": {
                "text": "가상 표지&#12539;안내판",
                "clue_text": "가상 표지&#12539;안내판이 섰다.",
            },
            "qa:aihub_news_mrc:NQ3": {},
        },
        "located": {
            "qa:aihub_news_mrc:NQ6": ("가상 다리가\n\n무너졌다", "가상 다리가\n\n무너졌다."),
            "qa:aihub_news_mrc:NQ7": ("가상 표지\u30fb안내판", "가상 표지\u30fb안내판이 섰다."),
        },
        "shared_doc": "aihub_news_mrc:N1:1",
        "split_conflict": ["qa:aihub_news_mrc:NQ1", "qa:aihub_news_mrc:NQ2"],
        "src_split": {"qa:aihub_news_mrc:NQ1": "train", "qa:aihub_news_mrc:NQ2": "val"},
    },
}


if __name__ == "__main__":
    build(Path(sys.argv[1]))
