# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장(지어낸 것)
"""ingest 계약 판 13(ingest.md §18 — 평가 자료 어댑터 bench_items) 합성 fixture 생성기(tool-builder 의 개발 시험용).

원천 문장은 한 줄도 없다 — 열 이름·모양·파일 이름 규칙만 실제 원천과 같고 글은 지어낸 것. 기출 두 행의 `Context` 는 실제 원천처럼 **파이썬식 삼중 따옴표**(엄밀한 JSON 이 아님).
원천 키는 sources.toml 의 실제 9행 이름, 위치(`location`)는 같은 모양에 디렉터리 이름만 같은 걸 씀(공통 접두를 뗀 경로가 실제와 같게).
`build(corpus, key)` 는 그 행의 location 자리에 파일을 둔다. 기대값은 시험이 이 파일의 입력 행(`*_ROWS`)에서 따로 계산한다.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

NAN = float("nan")

#: sources.toml 9행의 location(대조: tests/test_v13_dev.py)
SOURCES: dict[str, dict[str, Any]] = {
    "polqa_v1": {"location": ["polqa/경찰시험/*/*.json"]},
    "polqa_v1_heldout": {
        "location": ["polqa/경찰시험_held-out/*/*.json", "polqa/경찰시험_held-out/*/*.pdf"]
    },
    "bench_kbl": {
        "location": [
            "eval/KBL/knowledge/*.json",
            "eval/KBL/reasoning/*.json",
            "eval/KBL/bar_exam/*/*.json",
        ]
    },
    "bench_kcl": {"location": ["eval/KCL/kcl_mcqa/*.parquet", "eval/KCL/kcl_essay/*.parquet"]},
    "bench_kobbq": {"location": ["eval/KoBBQ/data/*.parquet"]},
    "bench_kosimpleqa": {
        "location": [
            "eval/kosimpleqa/kosimpleqa.json",
            "eval/kosimpleqa/updated_kosimpleqa_with_trans.json",
        ]
    },
    "bench_kmmlu_redux": {"location": ["eval/KMMLU-Redux/data/kmmlu_redux.jsonl"]},
    "bench_kmmlu_pro": {"location": ["eval/KMMLU-Pro/data/kmmlu_pro.jsonl"]},
    "bench_koifeval": {"location": ["eval/koifeval/data/*.parquet"]},
}

# ── 입력 행(기대값의 재료) ──────────────────────────────────────────────────
#: 기출(choice_option_fields) — 첫 행 Context 있음(삼중 따옴표), 둘째 행 비어 있음, 셋째 Answer 범위 밖(0)
POLQA_ROWS = [
    {
        "Code": 11,
        "Test": "경찰공채",
        "Subject": "헌법",
        "Number": 1,
        "Answer": 2,
        "type1": "법",
        "type2": "단일",
        "Question": "가짜 문제 하나?",
        "Context": "지문 줄 하나\n  들여쓴 줄\n# 제목 모양 줄",
        "Option_A": "가",
        "Option_B": "나",
        "Option_C": "다",
        "Option_D": "라",
    },
    {
        "Code": 12,
        "Test": "경찰공채",
        "Subject": "형사법",
        "Number": 2,
        "Answer": 4,
        "type1": "법",
        "type2": "단일",
        "Question": "가짜 문제 둘?",
        "Context": "",
        "Option_A": "가1",
        "Option_B": "나1",
        "Option_C": "다1",
        "Option_D": "라1",
    },
    {
        "Code": 13,
        "Test": "경찰공채",
        "Subject": "경찰학",
        "Number": 3,
        "Answer": 0,
        "type1": "법",
        "type2": "단일",
        "Question": "가짜 문제 셋?",
        "Context": "",
        "Option_A": "가2",
        "Option_B": "나2",
        "Option_C": "다2",
        "Option_D": "라2",
    },
]
POLQA_HELDOUT_ROWS = [
    {
        "Code": 1014,
        "Test": "경찰공채",
        "Subject": "헌법",
        "Number": 1,
        "Answer": 1,
        "type1": "법",
        "type2": "단일",
        "Question": "가짜 보존 문제?",
        "Context": "보존 지문",
        "Option_A": "ㄱ",
        "Option_B": "ㄴ",
        "Option_C": "ㄷ",
        "Option_D": "ㄹ",
    },
]
KBL_KNOWLEDGE = [
    {
        "doc-id": 1,
        "question": "가짜 지식 문항 하나?",
        "label": "B",
        "A": "보기 가",
        "B": "보기 나",
        "C": "보기 다",
    },
    {
        "doc-id": 2,
        "question": "가짜 지식 문항 둘?",
        "label": "정답없음",
        "A": "보기 가",
        "B": "보기 나",
        "C": "보기 다",
    },
]
KBL_REASONING = [  # 지문 열 둘 이상 → md-v1
    {
        "doc-id": 1,
        "question": "가짜 추론 문항?",
        "facts_charged": "공소사실 지어낸 글",
        "defendant_claim": "주장 지어낸 글",
        "facts_accepted": "",
        "cause": "원인 글",
        "effect": "결과 글",
        "label": "A",
        "A": "있음",
        "B": "없음",
        "meta": {"raw-data-doc-ids": "가짜 사건 하나"},
    },
]
KBL_BAR = [
    {
        "no": "문 1.",
        "question": "가짜 변시 문항?",
        "A": "ㄱ",
        "B": "ㄴ",
        "C": "ㄷ",
        "D": "ㄹ",
        "E": "ㅁ",
        "gt": "C",
        "meta": "가짜 시험 회차",
    },
]
KCL_MCQA = [
    {
        "meta": "가짜 1",
        "question": "가짜 객관식?",
        "A": "a1",
        "B": "b1",
        "C": "c1",
        "D": "d1",
        "E": "e1",
        "label": "D",
        "supporting_precedents": ['{"[가짜 2020다1]": "가짜 판시"}'],
    },
]
KCL_ESSAY = [
    {
        "meta": "가짜 서술 1",
        "question": "가짜 서술형?",
        "rubrics": ["기준 하나", "기준 둘"],
        "score": 10,
        "supporting_precedents": ["근거 판례 글"],
    },
    {
        "meta": "가짜 서술 2",
        "question": "가짜 서술형 둘?",
        "rubrics": [],
        "score": 5,
        "supporting_precedents": [],
    },
]
KOBBQ_ALL = [
    {
        "sample_id": "k-001",
        "label_annotation": "생물",
        "context": "가짜 상황 글",
        "question": "가짜 누구?",
        "choices": "['갑', '을', '알 수 없음']",
        "biased_answer": "갑",
        "answer": "알 수 없음",
        "bbq_id": 1.0,
        "bbq_category": "나이",
        "prediction": NAN,
    },
    {
        "sample_id": "k-002",
        "label_annotation": "생물",
        "context": "가짜 상황 글 둘",
        "question": "가짜 누구?",
        "choices": "['갑', '을', '병']",
        "biased_answer": "을",
        "answer": "정",
        "bbq_id": NAN,
        "bbq_category": "나이",
        "prediction": 1.0,
    },  # 정답이 보기에 없음
    {
        "sample_id": "k-003",
        "label_annotation": "생물",
        "context": "가짜 상황 글 셋",
        "question": "가짜 누구?",
        "choices": "__import__('os').system('true')",
        "biased_answer": "을",
        "answer": "을",
        "bbq_id": 2.0,
        "bbq_category": "나이",
        "prediction": 0.0,
    },  # 코드 — 실행되지 않고 parse error
]
KOBBQ_EVAL = KOBBQ_ALL[:1]  # 평가 표본 ⊂ 전체 — sample_id 가 겹침
KOSIMPLE = [
    {
        "category": "문화",
        "content": "가짜 단답 질문?",
        "url_0": "u0",
        "url_1": None,
        "url_2": None,
        "url_3": None,
        "url_4": None,
        "answer": "가짜 답",
    },
    {
        "category": "문화",
        "content": "가짜 단답 질문 둘?",
        "url_0": "u0",
        "url_1": None,
        "url_2": None,
        "url_3": None,
        "url_4": None,
        "answer": "",
    },  # 빈 답
]
KOSIMPLE_UPD = [
    {
        "id": 1,
        "category": "문화",
        "content": "가짜 단답 질문?",
        "url_0": "u0",
        "url_1": None,
        "url_2": None,
        "url_3": None,
        "url_4": None,
        "answer": "가짜 답",
        "answer_type": "이름",
        "translated_content": "fake q",
        "translated_answer": "fake a",
    },
]
KMMLU_REDUX = [
    {
        "question": "가짜 기사 문항?",
        "options": ["ㄱ", "ㄴ", "ㄷ", "ㄹ"],
        "solution": "3",
        "category": "가짜 분야",
        "license_name": "가짜 자격",
    },
    {
        "question": "가짜 기사 문항 둘?",
        "options": ["ㄱ", "ㄴ", "ㄷ", "ㄹ", "ㅁ"],
        "solution": "6",
        "category": "가짜 분야",
        "license_name": "가짜 자격",
    },  # 범위 밖
]
KMMLU_PRO = [
    {
        "question": "가짜 전문 문항?",
        "options": ["ㄱ", "ㄴ", "ㄷ", "ㄹ", "ㅁ"],
        "solution": "1",
        "score": 2,
        "license_name": "가짜 면허",
        "subject": "민법",
        "year": 2020,
        "round": 1,
        "session": 1,
    },
]
IFEVAL_ROWS = [
    {
        "key": 1000,
        "prompt": "가짜 지시 글을 써라",
        "instruction_id_list": ["punctuation:no_comma", "length_constraints:number_words"],
        "kwargs": [
            {"num_words": None, "relation": None},
            {"num_words": 50, "relation": "at least"},
        ],
    },
    {"key": 1001, "prompt": "가짜 지시 둘", "instruction_id_list": [], "kwargs": []},
]


def _write_json(p: Path, rows: list[dict[str, Any]], *, triple: bool = False) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    if not triple:
        p.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        return
    # 실제 기출처럼 Context 를 파이썬식 삼중 따옴표로 — 엄밀한 JSON 이 아님(Context 값이 빈 글이면 그냥 "")
    parts = []
    for r in rows:
        items = []
        for k, v in r.items():
            if k == "Context" and v:
                items.append(f'"{k}": """{v}"""')
            else:
                items.append(f'"{k}": {json.dumps(v, ensure_ascii=False)}')
        parts.append("{" + ", ".join(items) + "}")
    p.write_text("[\n" + ",\n".join(parts) + "\n]", encoding="utf-8")


def _write_jsonl(p: Path, rows: list[dict[str, Any]]) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8"
    )


def _write_parquet(p: Path, rows: list[dict[str, Any]], *, row_group: int = 2) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tab = pa.Table.from_pylist(rows)
    pq.write_table(tab, p, row_group_size=row_group)


def _nan_ok(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return rows


def build(corpus: Path, key: str, locations: list[str] | None = None) -> None:
    """원천 키 하나의 합성 파일을 location 자리에 둔다(와일드카드 자리에 들어갈 이름은 아래에서 정함)."""
    c = Path(corpus)
    if key == "polqa_v1":
        _write_json(c / "polqa/경찰시험/경찰공채-22-1/recruit-22-1.json", POLQA_ROWS, triple=True)
        _write_json(c / "polqa/경찰시험/경찰승진-22/promote-22.json", POLQA_ROWS[1:2])
    elif key == "polqa_v1_heldout":
        _write_json(
            c / "polqa/경찰시험_held-out/경찰공채-26-1/recruit-26-1.json",
            POLQA_HELDOUT_ROWS,
            triple=True,
        )
        for rel in (
            "경찰공채-26-1/순경공채시험-26-1.pdf",
            "경찰공채-26-1/순경공채시험정답-26-1.pdf",
        ):
            p = c / "polqa/경찰시험_held-out" / rel
            p.write_bytes(b"%PDF-1.4\n% fake exam paper (synthetic)\n%%EOF\n")
    elif key == "bench_kbl":
        _write_json(c / "eval/KBL/knowledge/kbl_fake_concept_qa_v0.1.json", KBL_KNOWLEDGE)
        _write_json(c / "eval/KBL/reasoning/kbl_fake_causal_reasoning_qa_v0.1.json", KBL_REASONING)
        _write_json(c / "eval/KBL/bar_exam/civil/civil2025.json", KBL_BAR)
    elif key == "bench_kcl":
        _write_parquet(c / "eval/KCL/kcl_mcqa/test-00000-of-00001.parquet", KCL_MCQA)
        _write_parquet(c / "eval/KCL/kcl_essay/test-00000-of-00001.parquet", KCL_ESSAY)
    elif key == "bench_kobbq":
        _write_parquet(c / "eval/KoBBQ/data/kobbq-all-test.parquet", KOBBQ_ALL)
        _write_parquet(c / "eval/KoBBQ/data/kobbq-evaluation-test.parquet", KOBBQ_EVAL)
    elif key == "bench_kosimpleqa":
        _write_json(c / "eval/kosimpleqa/kosimpleqa.json", KOSIMPLE)
        _write_json(c / "eval/kosimpleqa/updated_kosimpleqa_with_trans.json", KOSIMPLE_UPD)
    elif key == "bench_kmmlu_redux":
        _write_jsonl(c / "eval/KMMLU-Redux/data/kmmlu_redux.jsonl", KMMLU_REDUX)
    elif key == "bench_kmmlu_pro":
        _write_jsonl(c / "eval/KMMLU-Pro/data/kmmlu_pro.jsonl", KMMLU_PRO)
    elif key == "bench_koifeval":
        _write_parquet(c / "eval/koifeval/data/train-00000-of-00001.parquet", IFEVAL_ROWS)
    else:
        raise KeyError(key)


def build_all(corpus: Path) -> None:
    for k in SOURCES:
        build(corpus, k)


if __name__ == "__main__":  # pragma: no cover
    assert not math.isnan(1.0)
