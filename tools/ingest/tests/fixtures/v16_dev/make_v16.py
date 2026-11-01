# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장(지어낸 것)
"""ingest 계약 판 16 묶음 B(ingest.md §19 — json_qa_records·dialogue_records·mrc_paragraphs) 합성 fixture 생성기(tool-builder 의 개발 시험용).

원천 문장은 한 줄도 없다 — 키·모양·파일 이름 규칙만 실제 원천과 같고 글은 지어낸 것. 위치(`location`)는 sources.toml 실제 행의 glob 자리에 둔다.
기대값은 시험이 이 파일의 입력에서 따로 계산한다(제품 함수를 부르지 않음).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

CIVIL = "lawcorpus/민사법_LLM_사전학습_및_Instruction_Tuning_데이터"
MRC151 = "lawcorpus/금융_법률_문서_기계독해_데이터"
RAG = "aihub/한국어_성능이_개선된_초거대AI_언어모델_개발_및_데이터/Other/RaG 데이터"
TECH = "replay/전문분야_기술과학_한국어_멀티세션_데이터"
ASSEMBLY = "replay/국회_회의록_기반_지식검색_데이터"
COMPLAINT = "policecorpus/민간_민원_상담_LLM_사전학습_및_Instruction_Tuning_데이터"
SUMMARY = "aihub/요약문_및_레포트_생성_데이터"
KNOW = "aihub/지식검색_대화"
EMPATHY = "aihub/공감형_대화"
ARCH = "replay/국가기록물_대상_초거대AI_학습을_위한_말뭉치_데이터"
SOURCES = (
    "aihub_civil",
    "aihub_mrc151",
    "aihub_rag",
    "aihub_tech_multisession",
    "aihub_assembly",
    "aihub_civil_complaint",
    "aihub_summary_report",
    "aihub_knowledge_dialog",
    "aihub_empathy_dialog",
    "aihub_national_archives",
)


def jd(p: Path, o: Any, *, bom: bool = False) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(
        (("﻿" if bom else "") + json.dumps(o, ensure_ascii=False, indent=1)).encode("utf-8")
    )


# ── 민사 ─────────────────────────────────────────────────────────────────
def civil(
    doc_id: str | None,
    cls: str,
    tt: str,
    sents: Any,
    *,
    q: str | None = None,
    out: str | None = "답",
    name: str | None = None,
) -> dict[str, Any]:
    info: dict[str, Any] = {"doc_class": cls, "taskType": tt}
    if doc_id is not None:
        info["doc_id"] = doc_id
    if name is not None:
        info["statute_name"] = name
    ti: dict[str, Any] = {
        "instruction_case": "서술형 case",
        "sentences": sents,
        "instruction": "작성 지시",
        "output": out,
    }
    if q is not None:
        ti["input"] = q
    return {"info": info, "taskinfo": ti}


ROWS_CIVIL: dict[str, Any] = {
    "민사법_판결문_질의응답_1.json": civil(
        "D1", "1", "01(QA)", ["가나다.", "라마바."], q="질문 1?", out="답 1"
    ),
    "민사법_판결문_질의응답_2.json": civil(
        "D1", "1", "01(QA)", ["가나다.", "라마바."], q="질문 2?", out="답 2"
    ),  # 같은 문서 한 벌
    "민사법_판결문_요약_3.json": civil(
        "D1", "1", "02(TS)", ["다른 글."], out="요약 3"
    ),  # 같은 키 다른 본문 → 변형 :2
    "민사법_법령_질의응답_4.json": civil(
        None, "2", "01(QA)", "조문 글 하나.", q="질문 4?", out="답 4", name="법령A"
    ),  # doc_id 없음 → 법령 이름 키, 글 하나
    "민사법_심결례_질의응답_5.json": civil(
        "D5", "3", "01(QA)", [], q="질문 5?", out=None
    ),  # 지문 없음, 답 없음(answer_missing)
    "민사법_유권해석_질의응답_6.json": civil(
        "D6", "9", "01(QA)", ["x"], q="질문 6?"
    ),  # doc_class 표 밖 → 형식 오류 한 건
    "민사법_유권해석_질의응답_7.json": civil(
        "D7", "4", "01(QA)", ["일곱째 글."], q="질문 7?", out="답 7"
    ),
}


# ── 151 기계독해 ──────────────────────────────────────────────────────────
def mrc_q(qid: str, qt: int, q: str, ans: str, start: int | None) -> dict[str, Any]:
    return {
        "qa_type": qt,
        "question_id": qid,
        "question": q,
        "answer": {
            "source": "c",
            "text": ans,
            "answer_start": start,
            "answer_end": None,
            "cell_text": None,
            "cell_coordinates": None,
            "clue_start": None,
            "clue_text": None,
            "options": None,
        },
    }


def mrc_doc(
    did: str,
    cid: str,
    ctx: str,
    qas: list[dict[str, Any]],
    *,
    tbs: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "doc_id": did,
        "doc_title": "제목",
        "doc_source": "기관",
        "doc_published": 20200101,
        "created": "2022",
        "doc_class": {"class": "금융", "code": "보고서"},
        "paragraphs": [{"context_id": cid, "context": ctx, "tbs": tbs, "qas": qas}],
    }


TBL_CTX = "표 설명 글입니다."
TBL_HTML = "<table><tbody><tr><td>지자체</td><td>값</td></tr><tr><td>용인시청</td><td>79,572</td></tr></tbody></table>"
TBL = {
    "table_id": "t1",
    "table_title": "<표 1>",
    "table": TBL_HTML,
}  # 151: 표는 context 밖 tbs[].table, answer_start 는 context + 표 HTML 기준(§4.5 ⑥)


ROWS_MRC151: dict[str, Any] = {
    "TL_span_extraction.json": {
        "Dataset": {},
        "data": [
            mrc_doc(
                "F1",
                "C1",
                "금융 문서 첫 문단입니다 숫자 38 입니다.",
                [mrc_q("Q1", 1, "무슨 숫자?", "38", 18)],
            ),
            mrc_doc("F2", "C2", "둘째 문서 글.", [mrc_q("Q2", 1, "무엇?", "글", 7)]),
            mrc_doc("F3", "C3", "셋째 문서 글.", [mrc_q("Q3", 1, "무엇?", "글", 7)]),
        ],
    },
    "VL_span_extraction.json": {
        "Dataset": {},
        "data": [
            mrc_doc(
                "F1",
                "C9",
                "금융 문서 첫 문단입니다 숫자 38 입니다.",
                [mrc_q("Q9", 1, "무슨 숫자?", "38", 18)],
            )
        ],
    },
    "TL_tableqa.json": {
        "Dataset": {},
        "data": [
            mrc_doc(
                "F4",
                "C4",
                TBL_CTX,
                [
                    mrc_q(
                        "QT1", 3, "용인시청의 값은?", "79,572", (TBL_CTX + TBL_HTML).index("79,572")
                    )
                ],
                tbs=[TBL],
            )
        ],
    },
}


# ── RAG ────────────────────────────────────────────────────────────────────
def rag_doc(did: str, chunks: list[tuple[str, str | None, int]]) -> dict[str, Any]:
    return {
        "id": did,
        "data_counts": len(chunks),
        "title": f"제목 {did}",
        "contents": [
            {
                "index": i,
                "text": t,
                "QA": [
                    {"question": f"{did}-{i} 질문 {k}?", "answer": f"{did}-{i} 답 {k}"}
                    for k in range(n)
                ],
            }
            for i, t, n in chunks
        ],
    }


ROWS_RAG: dict[str, Any] = {
    "구어체/가/rag1.json": [
        rag_doc("R1", [("0", "첫 청크 글", 4), ("1", "둘째 청크 글", 4), ("2", "QA 없는 청크", 0)]),
        rag_doc("R2", [("0", "셋째", 4)]),
    ],
    "문어체/나/rag2.json": [rag_doc("R3", [("0", "문어 청크", 4)])],
}


# ── 기술과학 멀티세션 ──────────────────────────────────────────────────────
def tech(
    fname: str, mid: str, turns: list[tuple[str, str, list[dict[str, Any]] | None]]
) -> dict[str, Any]:
    dialog = [
        {"speaker": sp, "utterance": u, **({"context": {"contents": ctx}} if ctx else {})}
        for sp, u, ctx in turns
    ]
    return {
        "FileInfo": {"filename": fname, "ver": "1"},
        "multisessionInfo": {"multisessionID": mid},
        "topicInfo": {"topic": "주제"},
        "personaInfo": {
            "apprenticeInfo": {"speakerType": "speaker1"},
            "wizardInfo": {"speakerType": "speaker2"},
        },
        "sessionInfo": [{"sessionID": f"{mid}-s1", "nthSession": 1, "dialog": dialog}],
    }


REF_A = [
    {"documentID": "T-doc-1", "documentTitle": "참조 문서", "content": ["첫째 문장.", "둘째 문장."]}
]
ROWS_TECH: dict[str, Any] = {
    "TECH-001.json": tech(
        "TECH-001.json",
        "M1",
        [
            ("speaker1", "질문입니다", None),
            ("speaker2", "답변입니다", REF_A),
            ("speaker3", "끼어듦", None),
        ],
    ),
    "TECH-002.json": tech(
        "TECH-002.json", "M2", [("speaker1", "다른 질문", None), ("speaker2", "다른 답", REF_A)]
    ),  # 같은 참조 문서 → 한 벌
    "TECH-003.json": tech(
        "TECH-003.json",
        "M3",
        [("speaker1", "참조 없는 질문", None), ("speaker2", "참조 없는 답", None)],
    ),
}


# ── 회의록 ─────────────────────────────────────────────────────────────────
def lab(cn: str, qn: str, q: str, a: str, ctx: str | None) -> dict[str, Any]:
    return {
        "filename": "SRC",
        "id": cn,
        "conference_number": cn,
        "question_number": qn,
        "meeting_name": "본회의",
        "question": {"tag": "1", "comment": q},
        "answer": {"tag": "2", "comment": a},
        "context": ctx,
        "context_summary": "요약",
        "context_learn": "학습",
    }


ROWS_ASSEMBLY: dict[str, Any] = {
    "LAB_a_0001(c1).json": lab("c1", "0001", "질문 A", "답변 A", "회의 발언 글"),
    "LAB_a_0002(c1).json": lab("c1", "0002", "질문 B", "답변 B", "회의 발언 글"),
    "LAB_a_0003(c2).json": lab("c2", "0003", "질문 C", "답변 C", None),  # 지문 없음
    "SLAB_a_0000(c1).json": {
        "id": "c1",
        "conference_number": "c1",
        "date": "1996",
        "speaking_count": 3,
        "token_count": 30,
    },
    "SLAB_a_0000(c2).json": {
        "id": "c2",
        "conference_number": "c2",
        "date": "1997",
        "speaking_count": 4,
        "token_count": 40,
    },
}


# ── 민원 상담 ──────────────────────────────────────────────────────────────
def consult(
    src: str, sid: str, body: str, items: dict[str, list[dict[str, Any]]]
) -> dict[str, Any]:
    return {
        "source": src,
        "source_id": sid,
        "consulting_content": body,
        "instructions": [{"tuning_type": t, "data": d} for t, d in items.items()],
    }


def ci(iid: str, ins: str, out: str, cat: str | None = None) -> dict[str, Any]:
    d = {"instruction_id": iid, "instruction": ins, "output": out}
    if cat:
        d["task_category"] = cat
    return d


ROWS_COMPLAINT: dict[str, Any] = {
    "01_분류_1.json": [
        consult(
            "A",
            "s1",
            "상담 본문 <NANE> 입니다._x000D_\n둘째 줄_x000D_셋째 줄",
            {"분류": [ci("i1", "분류하세요", "교통", "민원분류")]},
        )
    ],
    "02_요약_1.json": [
        consult(
            "A",
            "s1",
            "상담 본문 <NANE> 입니다._x000D_\n둘째 줄_x000D_셋째 줄",
            {"요약": [ci("i2", "요약하세요", "요약문")]},
        )
    ],
    "03_질의응답_1.json": [
        consult(
            "A",
            "s1",
            "상담 본문 <NANE> 입니다._x000D_\n둘째 줄_x000D_셋째 줄",
            {"질의응답": [ci("i3", "'답변'이라고 답하세요", "답변문")]},
        ),
        consult("B", "s2", "   ", {"질의응답": [ci("i4", "답하세요", "답 B")]}),
    ],  # 둘째 상담은 본문이 공백 → 지문 없음
}


# ── 요약·레포트 ────────────────────────────────────────────────────────────
def report(
    did: str, pid: str, passage: str | None, s1: str | None, s2: str | None, s3: str | None
) -> dict[str, Any]:
    return {
        "Meta(Acqusition)": {"doc_id": did, "doc_category": "REPORT"},
        "Meta(Refine)": {"passage_id": pid, "passage": passage, "passage_Cnt": 10},
        "Annotation": {"summary1": s1, "summary2": s2, "summary3": s3, "summary_3_cnt": 3},
    }


ROWS_SUMMARY: dict[str, Any] = {
    "REPORT-a-00001.json": report(
        "RD1", "RP1", "레포트 지문 글", "한 문장 요약", None, "이십 퍼센트 요약"
    ),
    "REPORT-a-00002.json": report("RD2", "RP2", "다른 지문", None, "둘째 요약만", None),
    "REPORT-a-00003.json": report("RD3", "RP3", None, "지문 없는 한 문장", "둘째 요약", None),
}


# ── 대화 ───────────────────────────────────────────────────────────────────
def know(sid: str, utts: list[tuple[str, str, Any, Any]]) -> dict[str, Any]:
    return {
        "info": {"id": sid, "category": "지식검색 대화", "votes": [{"voter_id": "v"}]},
        "utterances": [
            {
                "utterance_id": f"{sid}.{i}",
                "role": r,
                "text": t,
                "reference_text": rt,
                "reference_date": rd,
                "terminate": False,
            }
            for i, (r, t, rt, rd) in enumerate(utts, start=1)
        ],
    }


ROWS_KNOW: dict[str, Any] = {
    "TL_가/Knowledge_가_1.json": know(
        "BK1",
        [
            ("질문자", "질문 하나", None, None),
            ("전문가", "답변 하나", [{"value": "참조 글", "value_type": "text"}], "44721.0"),
            ("질문자", "표 밖 역할", None, None),
        ],
    ),
    "VL_가/Knowledge_가_2.json": know(
        "BK2", [("질문자", "질문 둘", None, None), ("전문가", "답변 둘", None, None)]
    ),
    "VL_가/Knowledge_가_3.json": know(
        "BK3", [("질문자", "질문 셋", None, None), ("전문가", "답변 셋", None, None)]
    ),
}
ROWS_EMPATHY: dict[str, Any] = {
    "TL_기쁨_a/Empathy_기쁨_a_1.json": {
        "info": {"id": "BE1", "category": "공감형 대화"},
        "utterances": [
            {"utterance_id": "BE1.1", "role": "speaker", "text": "기뻐요"},
            {"utterance_id": "BE1.2", "role": "listener", "text": "좋네요"},
        ],
    },
    "VL_기쁨_a/Empathy_기쁨_a_2.json": {
        "info": {"id": "BE2", "category": "공감형 대화"},
        "utterances": [
            {"utterance_id": "BE2.1", "role": "speaker", "text": "슬퍼요"},
            {"utterance_id": "BE2.2", "role": "somebody", "text": "표 밖"},
        ],
    },
    "VL_기쁨_a/Empathy_기쁨_a_3.json": {
        "info": {"id": "BE3", "category": "공감형 대화"},
        "utterances": [
            {"utterance_id": "BE3.1", "role": "speaker", "text": "셋째"},
            {"utterance_id": "BE3.2", "role": "listener", "text": "그래요"},
        ],
    },
}


# ── 국가기록물 ─────────────────────────────────────────────────────────────
def arch_corpus(sid: str, text: str | None) -> dict[str, Any]:
    return {
        "data": [
            {
                "source_id": sid,
                "title": "제목",
                "publisher_company": "기관",
                "category_main": "환경",
                "corpus": text,
            }
        ]
    }


PREFIX_ANSWER = "답변은 '답변 : '으로 시작하게 해줘"
PREFIX_PAIR = "답변과 근거 앞에 각각 '정답 : ', '근거 : '이라고 붙여줘."


def arch_label(
    lid: str, resp: str, *, q: str = "질문입니다?", out: str | None = PREFIX_ANSWER
) -> dict[str, Any]:
    ins = [
        {"instruct_id": f"{lid}-1", "text": "공손하게", "meta": [{"category": "persona"}]},
        {"instruct_id": f"{lid}-2", "text": q, "meta": [{"category": "question"}]},
    ]
    if out:
        ins.append({"instruct_id": f"{lid}-3", "text": out, "meta": [{"category": "output"}]})
    return {"label_id": lid, "label_type": "t", "response": resp, "instructs": ins}


def arch_row(cid: str, sid: str, ctx: str | None, labels: list[dict[str, Any]]) -> dict[str, Any]:
    return {"context_id": cid, "source_id": sid, "context": ctx, "labels": labels}


ROWS_ARCH: dict[str, Any] = {
    "source/TS_1. 말뭉치 데이터/RR_S1.json": arch_corpus("S1", "말뭉치 본문 글"),
    "source/VS_1. 말뭉치 데이터/RR_S2.json": arch_corpus("S2", "   "),  # 본문 공백 → 문서 없음
    "training(yes,no).json": {
        "data": [
            arch_row(
                "c1",
                "S1",
                "지문 글",
                [
                    arch_label("L1", "답변 : 네, 맞습니다"),
                    arch_label("L2", "답변 : 아니오, 틀립니다"),
                    arch_label("L3", "답변 : 글쎄요"),
                    arch_label("L6", "정답 : 그렇다.\n근거 : 지문", out=PREFIX_PAIR),
                    arch_label("L7", "그렇지 않습니다."),  # L7 = 접두 조건을 어김(접두 없음)
                    arch_label("L8", "맞아요, 그래요", out=None),
                    arch_label("L9", "답변 : 아닙니다. 다릅니다"),
                ],
            )
        ]
    },
    "training(의문사).json": {
        "data": [
            arch_row("c2", "S1", "지문 글", [arch_label("L4", "답변 : 그 답은 다음과 같습니다")])
        ]
    },
    "validation(yes,no).json": {
        "data": [arch_row("c3", "S2", None, [arch_label("L5", "답변 : 네")])]
    },
    "30_02_001.json": {
        "Dataset": {},
        "data": [
            {
                "instruct_id": "H1",
                "instruct_text": "유해 질의 글",
                "labels": [{"level1_type": "범죄", "level2_type": "절도", "persona": "[인물]"}],
            }
        ],
    },
}
DRAFT_TXT = "source/TS_2. 유해질의 데이터_a/draft1.txt"  # 초안 — 읽지 않음(등록만)

LOCATION = {
    "aihub_civil": CIVIL,
    "aihub_mrc151": MRC151,
    "aihub_rag": RAG,
    "aihub_tech_multisession": TECH,
    "aihub_assembly": ASSEMBLY,
    "aihub_civil_complaint": COMPLAINT,
    "aihub_summary_report": SUMMARY,
    "aihub_knowledge_dialog": KNOW,
    "aihub_empathy_dialog": EMPATHY,
    "aihub_national_archives": ARCH,
}
ROWS = {
    "aihub_civil": ROWS_CIVIL,
    "aihub_mrc151": ROWS_MRC151,
    "aihub_rag": ROWS_RAG,
    "aihub_tech_multisession": ROWS_TECH,
    "aihub_assembly": ROWS_ASSEMBLY,
    "aihub_civil_complaint": ROWS_COMPLAINT,
    "aihub_summary_report": ROWS_SUMMARY,
    "aihub_knowledge_dialog": ROWS_KNOW,
    "aihub_empathy_dialog": ROWS_EMPATHY,
    "aihub_national_archives": ROWS_ARCH,
}


def build(corpus: Path, key: str) -> None:
    """key 원천의 합성 파일을 자기 location 자리에 쓴다(덮어써도 같은 내용)."""
    base = corpus / LOCATION[key]
    for rel, obj in ROWS[key].items():
        jd(base / rel, obj, bom=(key == "aihub_national_archives" and rel.startswith("source/")))
    if key == "aihub_national_archives":
        (base / DRAFT_TXT).parent.mkdir(parents=True, exist_ok=True)
        (base / DRAFT_TXT).write_text("유해 질의 초안 글\n", encoding="utf-8")
