# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장(지어낸 것)
"""묶음 B 시험 입력 생성기(test-engineer) — 모든 글은 지어낸 것. 키·모양·파일 이름 규칙만 계약(§19.2·§11.6·§4.6)과 같다.

각 build_* 는 (recipe 사본의 location glob 자리에 둘 {상대경로: 내용}) 을 돌려준다. 기대값은 시험 파일에 손으로 적는다.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import v16_lib as X


def g(recipe: Path, key: str, i: int = 0) -> str:
    """원천 location 의 i 번째 glob."""
    return X.location(recipe, key)[i]


# ── 151 (mrc_paragraphs) ───────────────────────────────────────────────
def q151(
    qid: str, qt: int, q: str, ans: str, start: int | None, *, options: list[str] | None = None
) -> dict[str, Any]:
    return {
        "qa_type": qt,
        "question_id": qid,
        "question": q,
        "answer": {
            "source": "context",
            "text": ans,
            "answer_start": start,
            "answer_end": None if start is None else start + len(ans),
            "cell_text": None,
            "cell_coordinates": None,
            "clue_start": None,
            "clue_text": None,
            "options": options,
        },
    }


def para151(
    cid: str, ctx: str, qas: list[dict[str, Any]], tbs: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    return {"context_id": cid, "context": ctx, "tbs": tbs, "qas": qas}


def doc151(did: str, paras: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "doc_id": did,
        "doc_title": f"제목 {did}",
        "doc_source": "기관",
        "doc_published": 20210101,
        "created": "2022-01-01",
        "doc_class": {"class": "금융", "code": "공시"},
        "paragraphs": paras,
    }


def table_html(rows: list[list[str]]) -> str:
    return (
        "<table><tbody>"
        + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
        + "</tbody></table>"
    )


CTX_T = "올해 집행액은 4,812 억 원입니다 아래 표를 참조하십시오."  # 답 글자 4,812 가 본문에도 있고 표 칸에도 있다 — 원천 오프셋은 표 칸 쪽
T1 = table_html([["분기", "집행액"], ["일사분기", "4,812"], ["이사분기", "5,096"]])
T2 = table_html([["부서", "인원"], ["감사팀", "37"], ["기획팀", "52"]])
CTX_P = "이 문단은 표가 없습니다 총액은 906억 원입니다."
S_T = CTX_T + T1 + T2  # 오프셋 기준 문자열(§4.5 ⑥ — 구분자 없음)
OPTS = ["첫째 보기", "둘째 보기", "셋째 보기"]


def build_151(recipe: Path) -> dict[str, Any]:
    tl, vl = g(recipe, "aihub_mrc151", 0), g(recipe, "aihub_mrc151", 1)
    t1_cell = S_T.index("4,812", len(CTX_T))  # 표 칸의 4,812
    return {
        X.fill(tl, "span_extraction"): {
            "Dataset": {},
            "data": [
                doc151(
                    "A1",
                    [
                        para151(
                            "a1c1",
                            CTX_P,
                            [
                                q151(
                                    "P1",
                                    1,
                                    "총액은 얼마입니까",
                                    "906억 원",
                                    CTX_P.index("906억 원"),
                                )
                            ],
                        ),
                        para151("a1c2", "질문이 하나도 없는 문단입니다.", []),
                    ],
                ),
                doc151(
                    "A2",
                    [
                        para151(
                            "a2c1", "둘째 문서 글입니다.", [q151("P2", 1, "무엇입니까", "둘째", 0)]
                        )
                    ],
                ),
            ],
        },
        X.fill(tl, "tableqa"): {
            "Dataset": {},
            "data": [
                doc151(
                    "B1",
                    [
                        para151(
                            "b1c1",
                            CTX_T,
                            [
                                q151("T1", 3, "일사분기 집행액은", "4,812", t1_cell),
                                q151("T2", 3, "이사분기 집행액은", "5,096", S_T.index("5,096")),
                                q151("T3", 3, "감사팀 인원은", "37", S_T.index("37")),
                            ],
                            tbs=[
                                {"table_id": "t1", "table_title": "<표 1>", "table": T1},
                                {"table_id": "t2", "table_title": "<표 2>", "table": T2},
                            ],
                        )
                    ],
                )
            ],
        },
        X.fill(tl, "multiple_choice"): {
            "Dataset": {},
            "data": [
                doc151(
                    "C1",
                    [
                        para151(
                            "c1c1",
                            "보기를 고르는 문단입니다 정답은 셋째입니다.",
                            [
                                q151("M1", 6, "고르십시오", "셋째 보기", 0, options=OPTS),
                                q151("M2", 6, "다시 고르십시오", "다섯째 보기", 0, options=OPTS),
                            ],
                        )
                    ],
                )
            ],
        },
        X.fill(vl, "span_extraction"): {
            "Dataset": {},
            "data": [
                doc151(
                    "A1",
                    [
                        para151(
                            "a1c9",
                            CTX_P,
                            [
                                q151(
                                    "P9",
                                    1,
                                    "총액은 얼마입니까",
                                    "906억 원",
                                    CTX_P.index("906억 원"),
                                )
                            ],
                        )
                    ],
                )
            ],
        },  # 같은 문맥, 다른 context_id, 검증 쪽
    }


# ── 민원 상담 (consultation_instructions) ─────────────────────────────────────
def ins(iid: str, instruction: str, output: str, *, cat: str | None = None) -> dict[str, Any]:
    d: dict[str, Any] = {"instruction_id": iid, "instruction": instruction, "output": output}
    if cat is not None:
        d["task_category"] = cat
    return d


def consult(
    src: str, sid: str, body: Any, tuning: str, items: list[dict[str, Any]], **meta: Any
) -> dict[str, Any]:
    return {
        "source": src,
        "source_id": sid,
        "consulting_content": body,
        "instructions": [{"tuning_type": tuning, "data": items}],
        **meta,
    }


BODY_X = "안녕하세요 <NANE> 님_x000D_주차 위반 과태료 문의입니다.\n<NAME> 올림"


def build_complaint(recipe: Path, key: str = "aihub_civil_complaint") -> dict[str, Any]:
    g1, g2, g3 = (g(recipe, key, i) for i in range(3))
    return {
        X.fill(g1, "분류_가"): [
            consult(
                "Gx",
                "k1",
                BODY_X,
                "분류",
                [
                    ins("c1", "분류하세요", "교통", cat="민원분류"),
                    ins("c2", "분류하세요 둘", "주정차", cat="세부분류"),
                ],
            )
        ],
        X.fill(g2, "요약_가"): [
            consult(
                "Gx",
                "k1",
                BODY_X,
                "요약",
                [ins("c3", "요약해 주세요", "과태료 문의 요약")],
                consulting_category="교통",
                client_age=40,
            )
        ],
        X.fill(g3, "질의응답_가"): [
            consult(
                "Gx",
                "k1",
                BODY_X,
                "질의응답",
                [
                    ins("c4", "과태료는 얼마입니까", "금액 안내"),
                    ins("c5", "이의 신청은 어떻게 합니까", "기한 안내"),
                ],
            ),
            consult(
                "Gy",
                "k2",
                "   ",
                "질의응답",
                [ins("c6", "민원 처리 기간은", "기간 안내")],
                client_age=30,
                extra_flag=True,
            ),
            consult(
                "Gz",
                "k3",
                "다른 상담 본문입니다.",
                "질의응답",
                [ins("c7", "문의 접수 방법은", "접수 안내")],
            ),
        ],
    }


# ── 요약·레포트 (report_summaries) ─────────────────────────────────────────────
def report(did: str, pid: str, passage: Any, s1: Any, s2: Any, s3: Any) -> dict[str, Any]:
    return {
        "Meta(Acqusition)": {"doc_id": did, "doc_category": "REPORT"},
        "Meta(Refine)": {"passage_id": pid, "passage": passage, "passage_Cnt": 9},
        "Annotation": {"summary1": s1, "summary2": s2, "summary3": s3, "summary_3_cnt": 2},
    }


def build_summary(recipe: Path) -> dict[str, Any]:
    gl = g(recipe, "aihub_summary_report")
    return {
        X.fill(gl, "a-001"): report(
            "sd1",
            "sp1",
            "첫째 지문은 예산 집행 보고입니다. 둘째 문장입니다.",
            "예산 집행 요약",
            None,
            "집행 보고 발췌",
        ),
        X.fill(gl, "a-002"): report(
            "sd2",
            "sp2",
            "둘째 지문은 안전 점검 결과입니다.",
            "점검 결과 요약",
            "점검 결과 두 문장",
            None,
        ),
        X.fill(gl, "a-003"): report(
            "sd3", "sp3", None, "지문 없는 요약", "둘째 요약", None
        ),  # 지문 없음
        X.fill(gl, "a-004"): report(
            "sd4", "sp4", "요약이 하나도 없는 지문입니다.", None, None, None
        ),  # 지문만 있고 요약 없음
    }


# ── 회의록 (meeting_qa) ───────────────────────────────────────────────────────
def lab(conf: str, qn: str, q: str, a: str, ctx: Any) -> dict[str, Any]:
    return {
        "filename": "SRC",
        "id": f"{conf}-{qn}",
        "conference_number": conf,
        "question_number": qn,
        "meeting_name": "본회의",
        "question": {"tag": "Q1", "comment": q},
        "answer": {"tag": "A1", "comment": a},
        "context": ctx,
        "context_summary": "요약 글",
        "context_learn": "학습 글",
    }


def build_assembly(recipe: Path) -> dict[str, Any]:
    g1, g2 = g(recipe, "aihub_assembly", 0), g(recipe, "aihub_assembly", 1)
    return {
        X.fill(g1, "x_0001(m1)"): lab(
            "m1", "0001", "예산안의 취지는 무엇입니까", "취지를 설명드립니다", "회의 발언 본문 하나"
        ),
        X.fill(g1, "x_0002(m1)"): lab(
            "m1", "0002", "집행 시기는 언제입니까", "내년 상반기입니다", "회의 발언 본문 둘"
        ),
        X.fill(g1, "x_0003(m2)"): lab(
            "m2", "0003", "근거 법령은 무엇입니까", "관련 법령을 답합니다", None
        ),  # 지문 없음
        X.fill(g2, "x_0000(m1)"): {
            "id": "m1",
            "conference_number": "m1",
            "date": "2001",
            "speaking_count": 12,
            "token_count": 900,
        },
        X.fill(g2, "x_0000(m2)"): {
            "id": "m2",
            "conference_number": "m2",
            "date": "2002",
            "speaking_count": 8,
            "token_count": 700,
        },
    }


# ── 민사 (instruction_sentences) ──────────────────────────────────────────────
def civil(doc_id: str, cls: str, tt: str, sents: Any, *, q: str | None, out: str) -> dict[str, Any]:
    ti: dict[str, Any] = {
        "instruction_case": "서술형",
        "sentences": sents,
        "instruction": "지시 글",
        "output": out,
    }
    if q is not None:
        ti["input"] = q
    return {"info": {"doc_id": doc_id, "doc_class": cls, "taskType": tt}, "taskinfo": ti}


def build_civil(recipe: Path) -> dict[str, Any]:
    gl = g(recipe, "aihub_civil")
    return {
        X.fill(gl, "판결문_질의응답_1"): civil(
            "J1",
            "1",
            "01(QA)",
            ["원고는 청구하였다.", "피고는 다투었다."],
            q="청구 취지는?",
            out="손해배상",
        ),
        X.fill(gl, "판결문_질의응답_2"): civil(
            "J1",
            "1",
            "01(QA)",
            ["원고는 청구하였다.", "피고는 다투었다."],
            q="피고 주장은?",
            out="다툼",
        ),
        X.fill(gl, "판결문_요약_3"): civil(
            "J1", "1", "02(TS)", ["전혀 다른 본문이다."], q=None, out="요약문 셋"
        ),
        X.fill(gl, "심결례_질의응답_4"): civil(
            "J4", "3", "01(QA)", ["심결 본문 한 줄."], q="결론은?", out="기각"
        ),
    }


# ── 009 멀티세션 (session_dialog) ──────────────────────────────────────────────
EMPTY_CTX = {
    "query": None,
    "contents": [{"documentID": None, "documentTitle": None, "content": []}],
}  # 실데이터는 참조가 없는 발화에도 이 빈 꼴이 붙는다


def turn(sp: str, utt: str, contents: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    ctx = EMPTY_CTX if contents is None else {"query": "검색어", "contents": contents}
    return {
        "speaker": sp,
        "personaID": "P",
        "participantID": "p",
        "utterance": utt,
        "context": ctx,
        "selectedContents": [[]],
        "summary": "",
        "timestamp": 1,
    }


def tech(
    name: str, mid: str, app: str, wiz: str, sessions: list[list[dict[str, Any]]]
) -> dict[str, Any]:
    return {
        "FileInfo": {"filename": name, "sessionLevel": "s"},
        "multisessionInfo": {"multisessionID": mid},
        "personaInfo": {
            "apprenticeInfo": {"personaID": "AP", "speakerType": app},
            "wizardInfo": {"personaID": "WZ", "speakerType": wiz},
        },
        "topicInfo": {"topicID": "t"},
        "sessionInfo": [
            {"sessionID": f"{mid}-{n}", "nthSession": str(n), "dialog": d}
            for n, d in enumerate(sessions, start=1)
        ],
    }


REF1 = [
    {
        "documentID": "DOC-A",
        "documentTitle": "참조 제목",
        "content": ["참조 첫 문장입니다.", "참조 둘째 문장입니다."],
    }
]


def build_tech(recipe: Path) -> dict[str, Any]:
    gl = g(recipe, "aihub_tech_multisession")
    return {
        # 표준: apprentice = speaker1, wizard = speaker2. 두 세션, 둘째 세션 안 wizard 발화에 참조 문서
        X.fill(gl, "001"): tech(
            "TECH-001.json",
            "m1",
            "speaker1",
            "speaker2",
            [
                [turn("speaker1", "첫 질문입니다"), turn("speaker2", "첫 답변입니다", REF1)],
                [turn("speaker1", "둘째 세션 질문"), turn("speaker2", "둘째 세션 답변")],
            ],
        ),
        # 뒤집음: apprentice = speaker2, wizard = speaker1 → 첫 발화(speaker1)가 assistant. 표 밖 화자 speaker7 = other
        X.fill(gl, "002"): tech(
            "TECH-002.json",
            "m2",
            "speaker2",
            "speaker1",
            [
                [
                    turn("speaker1", "뒤집힌 답변 쪽"),
                    turn("speaker2", "뒤집힌 질문 쪽"),
                    turn("speaker7", "끼어든 사람"),
                ]
            ],
        ),
        # 참조 없음(빈 꼴만)
        X.fill(gl, "003"): tech(
            "TECH-003.json",
            "m3",
            "speaker1",
            "speaker2",
            [[turn("speaker1", "참조 없는 질문"), turn("speaker2", "참조 없는 답")]],
        ),
        # 같은 참조 문서를 또 인용
        X.fill(gl, "004"): tech(
            "TECH-004.json",
            "m4",
            "speaker1",
            "speaker2",
            [[turn("speaker1", "넷째 질문"), turn("speaker2", "넷째 답", REF1)]],
        ),
    }


# ── 045·046 (flat_utterances) ──────────────────────────────────────────────────
def flat(
    sid: str, utts: list[tuple[str, str, Any, Any]], *, with_ref: bool = True, **info: Any
) -> dict[str, Any]:
    us = []
    for n, (r, t, rt, rd) in enumerate(utts, start=1):
        u: dict[str, Any] = {"utterance_id": f"{sid}.{n}", "role": r, "text": t, "terminate": False}
        if with_ref:
            u |= {"reference_text": rt, "reference_date": rd}
        us.append(u)
    return {"info": {"id": sid, "category": "대화", **info}, "utterances": us}


def build_knowledge(recipe: Path, key: str = "aihub_knowledge_dialog") -> dict[str, Any]:
    gt, gv = g(recipe, key, 0), g(recipe, key, 1)
    kn = key == "aihub_knowledge_dialog"
    stem = "Knowledge" if kn else "Empathy"
    ref = (lambda v: v) if kn else (lambda v: None)
    return {
        X.fill(gt, "가", f"{stem}_가_1"): flat(
            "S1",
            [
                ("질문자", "첫 질문", None, None),
                (
                    "전문가",
                    "첫 답변",
                    ref([{"value": "참조 글 하나", "value_type": "text"}]),
                    ref(44721.0),
                ),
                ("질문자", "둘째 질문", None, None),
                (
                    "전문가",
                    "둘째 답변",
                    ref([{"value": "참조 글 둘", "value_type": "text"}]),
                    ref("2021-05-03"),
                ),
                ("관찰자", "표 밖 역할", None, None),
            ],
            with_ref=kn,
        ),
        X.fill(gv, "가", f"{stem}_가_2"): flat(
            "S2",
            [("speaker", "화자 발화", None, None), ("listener", "청자 발화", None, None)],
            with_ref=kn,
        ),
        X.fill(gv, "나", f"{stem}_나_3"): flat(
            "S3",
            [("질문자", "셋째 질문", None, None), ("전문가", "셋째 답변", None, None)],
            with_ref=kn,
        ),
    }


# ── RAG (chunk_qa) ───────────────────────────────────────────────────────────
def chunk(idx: Any, text: Any, tag: str, n_qa: int) -> dict[str, Any]:
    return {
        "index": idx,
        "text": text,
        "QA": [
            {"question": f"{tag} 질문 {k}?", "answer": f"{tag} 답 {k}"} for k in range(1, n_qa + 1)
        ],
    }


def ragdoc(did: str, chunks: list[dict[str, Any]]) -> dict[str, Any]:
    return {"id": did, "data_counts": len(chunks), "title": f"문서 {did}", "contents": chunks}


def build_rag(recipe: Path) -> dict[str, Any]:
    gl = g(recipe, "aihub_rag")
    return {
        X.fill(gl, "구어체", "g1", "rag_a"): [
            ragdoc(
                "R1",
                [
                    chunk(0, "R1c0 본문입니다", "R1c0", 4),
                    chunk(1, "R1c1 본문입니다", "R1c1", 4),
                    chunk(2, "R1c2 질문이 없는 청크", "R1c2", 0),
                    chunk(3, "   ", "R1c3", 0),
                ],
            ),
            ragdoc("R2", [chunk(0, "R2c0 본문입니다", "R2c0", 4)]),
        ],
        X.fill(gl, "문어체", "g2", "rag_b"): [
            ragdoc("W1", [chunk(0, "W1c0 문어체 본문", "W1c0", 4)])
        ],
    }


# ── 국가기록물 (archive_*) ────────────────────────────────────────────────────
def instr(lid: str, q: str) -> list[dict[str, Any]]:
    return [
        {"instruct_id": f"{lid}-1", "text": "존댓말", "meta": [{"category": "persona", "type": 1}]},
        {
            "instruct_id": f"{lid}-2",
            "text": "단답형으로 답해줘",
            "meta": [{"category": "task", "type": 3}],
        },
        {
            "instruct_id": f"{lid}-3",
            "text": "60자 이하",
            "meta": [{"category": "output", "type": 1}],
        },
        {"instruct_id": f"{lid}-4", "text": q, "meta": [{"category": "question", "type": 1}]},
    ]


def lab_a(lid: str, q: str, resp: str) -> dict[str, Any]:
    return {"label_id": lid, "label_type": 2, "instructs": instr(lid, q), "response": resp}


def qrow(cid: str, sid: str, ctx: Any, labels: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "context_id": cid,
        "raw_filename": "f.pdf",
        "publisher": "기관",
        "date": "2020",
        "type": {"collection_name": "c", "category_main": "환경", "category_middle": "m"},
        "registration_no": "r",
        "source_id": sid,
        "title": "제목",
        "context": ctx,
        "labels": labels,
    }


def build_archives(recipe: Path) -> dict[str, Any]:
    gc, gt, gv, gh, gd = (g(recipe, "aihub_national_archives", i) for i in range(5))
    return {
        X.fill(gc, "TS", "a", "1"): (
            "bom",
            {
                "data": [
                    {
                        "source_id": "A1",
                        "title": "기록 하나",
                        "publisher_company": "기관",
                        "category_main": "환경",
                        "corpus": "기록물 말뭉치 본문 하나입니다.",
                    },
                    {
                        "source_id": "A2",
                        "title": "기록 둘",
                        "publisher_company": "기관",
                        "category_main": "환경",
                        "corpus": "   ",
                    },
                ]
            },
        ),
        X.fill(gc, "VS", "b", "2"): (
            "bom",
            {
                "data": [
                    {
                        "source_id": "A3",
                        "title": "기록 셋",
                        "publisher_company": "기관",
                        "category_main": "환경",
                        "corpus": "기록물 말뭉치 본문 셋입니다.",
                    }
                ]
            },
        ),
        X.fill(gt, "yes,no"): {
            "data": [
                qrow(
                    "ca1",
                    "A1",
                    "질의 지문 하나",
                    [
                        lab_a("L1", "사실입니까?", "네. 그렇습니다."),
                        lab_a("L2", "맞습니까?", "아니요. 그렇지 않습니다."),
                        lab_a("L3", "확실합니까?", "글쎄요 모르겠습니다."),
                    ],
                ),
                qrow("ca2", "A2", "빈 지시 지문", []),
            ]
        },
        X.fill(gt, "의문사"): {
            "data": [qrow("ca3", "A1", "의문사 지문", [lab_a("L4", "무엇입니까?", "이것입니다.")])]
        },
        X.fill(gv, "yes,no"): {
            "data": [
                qrow("ca5", "A3", "검증 지문", [lab_a("L5", "그렇습니까?", "예, 그렇습니다.")])
            ]
        },
        X.fill(gh, "01_01_x"): {
            "Dataset": {},
            "data": [
                {
                    "instruct_id": "H1",
                    "instruct_text": "유해 질의 하나",
                    "labels": [{"level1_type": "범죄", "level2_type": "절도", "persona": "[인물]"}],
                }
            ],
        },
        X.fill(gd, "TS", "a", "draft_a"): ("raw", "초안 유해 질의 글\n"),
    }


def b_world(recipe: Path) -> dict[str, tuple[dict[str, Any], str]]:
    """묶음 B 열한 run 의 합성 원천 {원천 키: (입력 파일, 승인용 부분 표본)} — 레시피 전체 e2e 가 쓴다."""
    return {
        "aihub_civil": (build_civil(recipe), "files:1"),
        "aihub_mrc151": (build_151(recipe), "files:1,rows:1"),
        "aihub_rag": (build_rag(recipe), "files:1,rows:1"),
        "aihub_tech_multisession": (build_tech(recipe), "files:1"),
        "aihub_assembly": (build_assembly(recipe), "files:1"),
        "aihub_civil_complaint": (build_complaint(recipe), "files:1,rows:1"),
        "aihub_public_complaint": (
            build_complaint(recipe, "aihub_public_complaint"),
            "files:1,rows:1",
        ),
        "aihub_summary_report": (build_summary(recipe), "files:1"),
        "aihub_knowledge_dialog": (build_knowledge(recipe), "files:1"),
        "aihub_empathy_dialog": (build_knowledge(recipe, "aihub_empathy_dialog"), "files:1"),
        "aihub_national_archives": (build_archives(recipe), "files:1,rows:1"),
    }
