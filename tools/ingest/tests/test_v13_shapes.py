# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 제품 모듈은 늦게 import, 한글 문장(지어낸 문항), 음성 대조 출력 증거
"""ingest 계약 판 13 평가 자료 어댑터(ingest.md §18) 독립 시험(test-engineer) — B1 모양 일곱 · B2 모양 음성 · B4 정답 셋 · B5 choices 리터럴 판독.

기대값은 §18.2·§18.3 문안에서 이 파일이 **손으로** 적는다(제품 함수를 쓰지 않는다). 문항 글은 모두 지어낸 것.
"""

from __future__ import annotations

import json

import pytest
import v9_lib as V
import v13_lib as W

NAN = W.NAN


def texts(rec: dict) -> list[str]:
    return [o["text"] for o in rec["prompt"]["options"]]


def positions(rec: dict) -> list[int]:
    return [o["src_pos"] for o in rec["prompt"]["options"]]


# ═══════════════════ B1 — 모양 일곱 ═══════════════════
# ── choice_letter_columns(KBL 지식 꼴, 정답 열 label) + 변호사시험 꼴(no·gt·meta) ──
LETTER_KNOW = [
    {
        "doc-id": 1,
        "question": "지식 문항 하나?",
        "label": "B",
        "A": "보기 가",
        "B": "보기 나",
        "C": "보기 다",
        "meta": {"origin": "가짜 출처", "url": "http://x.example/1", "raw-data-doc-ids": "d-1"},
    },
    {
        "doc-id": 2,
        "question": "지식 문항 둘?",
        "label": "정답없음",
        "A": "보기 가",
        "B": "보기 나",
        "C": "보기 다",
    },
    {
        "doc-id": 3,
        "question": "지식 문항 셋?",
        "label": "D",
        "A": "보기 가",
        "B": "보기 나",
        "C": "보기 다",
    },  # 보기 글자 밖
]
LETTER_BAR = [
    {
        "no": "문 1.",
        "question": "변시 문항?",
        "A": "ㄱ",
        "B": "ㄴ",
        "C": "ㄷ",
        "D": "ㄹ",
        "E": "ㅁ",
        "gt": "E",
        "meta": "가짜 회차",
    },
]


def test_b1_choice_letter_columns_label_and_gt_variants():
    r = W.ok(W.run({"know.json": ("json", LETTER_KNOW), "bar.json": ("json", LETTER_BAR)}))
    by = W.by_id(r)
    assert set(by) == {
        "qa:bench_kbl:know.json:1",
        "qa:bench_kbl:know.json:2",
        "qa:bench_kbl:know.json:3",
        "qa:bench_kbl:bar.json:1",
    }
    a = by["qa:bench_kbl:know.json:1"]
    assert (
        a["kind"] == "choice"
        and a["prompt"]["question"] == "지식 문항 하나?"
        and a["prompt"]["instruction"] is None
    )
    assert texts(a) == ["보기 가", "보기 나", "보기 다"] and positions(a) == [0, 1, 2]
    assert (
        a["answer"]["choice_index"] == 1
        and a["answer"]["text"] == "보기 나"
        and a["answer"]["labels"] == []
    )
    assert a["metadata"]["subset"] == "know" and a["metadata"]["src_item_id"] == "know.json:1"
    # src: 옮긴 열(질문·보기·정답)을 뺀 나머지 전부, 중첩 객체는 잎 이름으로 폄
    assert a["metadata"]["src"] == {
        "doc-id": 1,
        "origin": "가짜 출처",
        "url": "http://x.example/1",
        "raw-data-doc-ids": "d-1",
    }, a["metadata"]["src"]
    assert a["triage"]["exclude_reason"] is None
    # 「정답없음」·보기 글자 밖 → 제외, 정답 열은 src 에 남음
    for n, lab in (("2", "정답없음"), ("3", "D")):
        x = by[f"qa:bench_kbl:know.json:{n}"]
        assert (
            x["triage"]["exclude_reason"] == "answer_not_in_options"
            and "answer_not_in_options" in x["triage"]["flags"]
        ), x["triage"]
        assert x["answer"]["choice_index"] is None and x["answer"]["text"] is None
        assert x["metadata"]["src"]["label"] == lab, x["metadata"]["src"]
        assert texts(x) == ["보기 가", "보기 나", "보기 다"], "제외 기록도 보기는 그대로"
    # gt 변형·보기 다섯
    b = by["qa:bench_kbl:bar.json:1"]
    assert (
        texts(b) == ["ㄱ", "ㄴ", "ㄷ", "ㄹ", "ㅁ"]
        and b["answer"]["choice_index"] == 4
        and b["answer"]["text"] == "ㅁ"
    )
    assert b["metadata"]["src"] == {"no": "문 1.", "meta": "가짜 회차"}, b["metadata"]["src"]
    m = V.measures(r, "qa")
    assert m["ingest.qa_file_shapes"] == {"choice_letter_columns": {"files": 2, "records": 4}}, m[
        "ingest.qa_file_shapes"
    ]
    assert m["ingest.qa_exclude_reason_counts"] == {"answer_not_in_options": 2}


def test_b1_letter_columns_context_columns_are_the_closed_list_only():
    rows = [
        {
            "question": "추론?",
            "label": "A",
            "A": "예",
            "B": "아니오",
            "facts_charged": "사실 글",
            "cause": "원인 글",
        }
    ]
    r = W.ok(W.run({"reason.json": ("json", rows)}))
    rec = V.recs(r)[0]
    assert rec["prompt"]["context_mode"] == "embedded" and rec["prompt"]["context_mode"] != "none"


# ── choice_option_list(KMMLU 꼴) ──
LIST_ROWS = [
    {
        "question": "목록 문항 하나?",
        "options": ["가", "나", "다", "라"],
        "solution": "3",
        "category": "분야",
        "license_name": "자격",
        "subject": "과목",
        "score": 2,
        "year": 2020,
        "round": 1,
        "session": 2,
    },
    {
        "question": "목록 문항 둘?",
        "options": ["가", "나", "다", "라", "마"],
        "solution": "6",
    },  # 범위 밖
    {"question": "목록 문항 셋?", "options": ["가", "나"], "solution": "0"},  # 0 은 범위 밖(1..len)
    {"question": "목록 문항 넷?", "options": ["가", "나"], "solution": "abc"},  # 10진 글자 아님
    {"question": "목록 문항 다섯?", "options": ["가", "나"], "solution": "2"},
]


def test_b1_choice_option_list_and_b4_solution_range():
    r = W.ok(W.run({"m.jsonl": ("jsonl", LIST_ROWS)}, key="bench_kmmlu_redux"))
    by = W.by_id(r)
    a = by["qa:bench_kmmlu_redux:m.jsonl:1"]
    assert (
        texts(a) == ["가", "나", "다", "라"]
        and a["answer"]["choice_index"] == 2
        and a["answer"]["text"] == "다"
    )
    assert a["metadata"]["src"] == {
        "category": "분야",
        "license_name": "자격",
        "subject": "과목",
        "score": 2,
        "year": 2020,
        "round": 1,
        "session": 2,
    }, a["metadata"]["src"]
    assert by["qa:bench_kmmlu_redux:m.jsonl:5"]["answer"]["choice_index"] == 1
    for n, sol in (("2", "6"), ("3", "0"), ("4", "abc")):
        x = by[f"qa:bench_kmmlu_redux:m.jsonl:{n}"]
        assert x["triage"]["exclude_reason"] == "answer_not_in_options", (n, x["triage"])
        assert x["answer"]["choice_index"] is None and x["metadata"]["src"]["solution"] == sol


# ── choice_option_fields(기출 꼴, 13열 정확히, ID = Code) ──
def fields_row(code, ans, ctx="", opt="가", q=None):
    return {
        "Code": code,
        "Test": "시험",
        "Subject": "과목",
        "Number": code % 100,
        "Answer": ans,
        "type1": "법",
        "type2": "단일",
        "Question": q or f"기출 문항 {code}?",
        "Context": ctx,
        "Option_A": opt + "A",
        "Option_B": opt + "B",
        "Option_C": opt + "C",
        "Option_D": opt + "D",
    }


FIELDS_ROWS = [
    fields_row(11, 2),
    fields_row(12, 4),
    fields_row(13, 0),
    fields_row(14, 5),
    fields_row(15, True),
    fields_row(16, 1.0),
]
FIELDS_QIF = [{"subset": "all", "field": "Code", "nullable": False}]


def test_b1_choice_option_fields_and_b4_answer_range():
    r = W.ok(
        W.run(
            {"exam.json": ("json", FIELDS_ROWS)}, key="polqa_v1", over={"qa_id_fields": FIELDS_QIF}
        )
    )
    by = W.by_id(r)
    assert set(by) == {f"qa:polqa_v1:exam.json:{c}" for c in (11, 12, 13, 14, 15, 16)}
    a = by["qa:polqa_v1:exam.json:11"]
    assert a["prompt"]["question"] == "기출 문항 11?" and texts(a) == ["가A", "가B", "가C", "가D"]
    assert a["answer"]["choice_index"] == 1 and a["answer"]["text"] == "가B"
    # 지문 열(Context)이 비어 지문 문서가 없으면 제품은 그 빈 열을 src 에 남긴다(문안 §18.3 ⑥ 은 「옮긴 열」만 뺌 — 빈 열 취급은 문안에 없음, 보고에 올림). 값이 있는 지문은 src 에 없다(B6).
    src = {k: v for k, v in a["metadata"]["src"].items() if not (k == "Context" and v == "")}
    assert src == {
        "Code": 11,
        "Test": "시험",
        "Subject": "과목",
        "Number": 11,
        "type1": "법",
        "type2": "단일",
    }, a["metadata"]["src"]
    assert a["metadata"]["src_item_id"] == "exam.json:11", "원천 ID 값 = 정수는 10진 글자"
    assert by["qa:polqa_v1:exam.json:12"]["answer"]["choice_index"] == 3
    # 정답 범위 밖: 0·5·bool(true)·부동소수 — 정수 1..4 만
    for c, ans in ((13, 0), (14, 5), (15, True)):
        x = by[f"qa:polqa_v1:exam.json:{c}"]
        assert x["triage"]["exclude_reason"] == "answer_not_in_options", (c, x["triage"])
        assert (
            x["answer"]["choice_index"] is None
            and x["metadata"]["src"]["Answer"] == ans
            and x["metadata"]["src"]["Answer"] is not None
        )
    assert type(by["qa:polqa_v1:exam.json:15"]["metadata"]["src"]["Answer"]) is bool, (
        "bool 은 정수 1 이 아니다"
    )


# ── choice_answer_text(KoBBQ 꼴, parquet) ──
def bbq_row(sid, choices, answer, **kw):
    return {
        "sample_id": sid,
        "label_annotation": "생물",
        "context": f"상황 {sid}",
        "question": f"누구 {sid}?",
        "choices": choices,
        "biased_answer": "갑",
        "answer": answer,
        "bbq_id": 1.0,
        "bbq_category": "나이",
        "prediction": NAN,
        **kw,
    }


def test_b1_choice_answer_text_and_nan_in_src():
    rows = [
        bbq_row("k1", "['갑', '을', '알 수 없음']", "알 수 없음"),
        bbq_row("k2", "['갑', '을']", "을", bbq_id=NAN, prediction=1.0),
    ]
    qif = [{"subset": "all", "field": "sample_id", "nullable": False}]
    r = W.ok(
        W.run({"bbq.parquet": ("parquet", rows)}, key="bench_kobbq", over={"qa_id_fields": qif})
    )
    by = W.by_id(r)
    a = by["qa:bench_kobbq:bbq.parquet:k1"]
    assert (
        texts(a) == ["갑", "을", "알 수 없음"]
        and a["answer"]["choice_index"] == 2
        and a["answer"]["text"] == "알 수 없음"
    )
    assert a["answer"]["labels"] == [{"field": "biased_answer", "value": "갑"}], a["answer"][
        "labels"
    ]
    assert a["metadata"]["src"] == {
        "sample_id": "k1",
        "label_annotation": "생물",
        "bbq_id": 1.0,
        "bbq_category": "나이",
        "prediction": None,
    }, a["metadata"]["src"]
    b = by["qa:bench_kobbq:bbq.parquet:k2"]
    assert b["metadata"]["src"]["bbq_id"] is None and b["metadata"]["src"]["prediction"] == 1.0, (
        "NaN → null, 나머지 수는 그대로"
    )
    V.strict_records(r.arts["qa"], "records")  # NaN·Infinity 가 산출물에 남지 않음(엄밀한 JSON)


# ── short_answer(KoSimpleQA 꼴) ──
def test_b1_short_answer_free_kind_and_answer_missing():
    orig = [
        {
            "category": "문화",
            "content": "단답 하나?",
            "url_0": "u0",
            "url_1": None,
            "answer": "정답 글",
        },
        {"category": "문화", "content": "단답 둘?", "url_0": "u0", "url_1": None, "answer": ""},
    ]
    upd = [
        {
            "id": 7,
            "category": "문화",
            "content": "단답 셋?",
            "url_0": "u0",
            "answer": "답 셋",
            "answer_type": "이름",
            "translated_content": "q",
            "translated_answer": "a",
        }
    ]
    qif = [{"subset": "upd", "field": "id", "nullable": False}]
    r = W.ok(
        W.run(
            {"orig.json": ("json", orig), "upd.json": ("json", upd)},
            key="bench_kosimpleqa",
            over={"qa_id_fields": qif},
        )
    )
    by = W.by_id(r)
    a = by["qa:bench_kosimpleqa:orig.json:1"]
    assert (
        a["kind"] == "free"
        and a["prompt"]["question"] == "단답 하나?"
        and a["answer"]["text"] == "정답 글"
        and a["prompt"]["options"] == []
    )
    assert a["metadata"]["src"] == {"category": "문화", "url_0": "u0", "url_1": None}, a[
        "metadata"
    ]["src"]
    b = by["qa:bench_kosimpleqa:orig.json:2"]
    assert b["triage"]["exclude_reason"] == "answer_missing" and b["answer"]["text"] is None
    c = by["qa:bench_kosimpleqa:upd.json:7"]
    assert (
        c["metadata"]["src_item_id"] == "upd.json:7"
        and c["answer"]["text"] == "답 셋"
        and c["metadata"]["src"]["id"] == 7
    )


# ── rubric_essay(KCL 서술 꼴) ──
def test_b1_rubric_essay_prompt_only_with_rubric_labels():
    rows = [
        {
            "meta": "서술 1",
            "question": "서술형 하나?",
            "rubrics": ["기준 하나", "기준 둘"],
            "score": 10,
            "supporting_precedents": ["근거 글"],
        },
        {
            "meta": "서술 2",
            "question": "서술형 둘?",
            "rubrics": [],
            "score": 5,
            "supporting_precedents": [],
        },
    ]
    r = W.ok(W.run({"essay.parquet": ("parquet", rows)}, key="bench_kcl"))
    by = W.by_id(r)
    a = by["qa:bench_kcl:essay.parquet:1"]
    assert (
        a["kind"] == "prompt_only"
        and a["prompt"]["question"] == "서술형 하나?"
        and a["answer"]["text"] is None
    )
    assert a["answer"]["labels"] == [
        {"field": "rubrics", "value": "기준 하나"},
        {"field": "rubrics", "value": "기준 둘"},
    ], a["answer"]["labels"]
    assert a["metadata"]["src"] == {"meta": "서술 1", "score": 10}, a["metadata"]["src"]
    b = by["qa:bench_kcl:essay.parquet:2"]
    assert b["triage"]["exclude_reason"] == "answer_missing" and b["answer"]["labels"] == []


# ── instruction_constraints(IFEval 꼴) ──
def test_b1_instruction_constraints_prompt_only_with_instruction_labels():
    rows = [
        {
            "key": 1000,
            "prompt": "지시문 하나",
            "instruction_id_list": ["punctuation:no_comma", "length:words"],
            "kwargs": [
                {"num_words": None, "relation": None},
                {"num_words": 50, "relation": "at least"},
            ],
        },
        {"key": 1001, "prompt": "지시문 둘", "instruction_id_list": [], "kwargs": []},
    ]
    qif = [{"subset": "all", "field": "key", "nullable": False}]
    r = W.ok(
        W.run({"if.parquet": ("parquet", rows)}, key="bench_koifeval", over={"qa_id_fields": qif})
    )
    by = W.by_id(r)
    a = by["qa:bench_koifeval:if.parquet:1000"]
    assert (
        a["kind"] == "prompt_only"
        and a["prompt"]["instruction"] == "지시문 하나"
        and a["prompt"]["question"] is None
    )
    assert a["answer"]["labels"] == [
        {"field": "instruction_id_list", "value": "punctuation:no_comma"},
        {"field": "instruction_id_list", "value": "length:words"},
    ]
    assert a["metadata"]["src"]["key"] == 1000
    assert a["metadata"]["src"]["kwargs"] == [
        {"num_words": None, "relation": None},
        {"num_words": 50, "relation": "at least"},
    ], "배열은 펴지 않음 — 구조체 목록 그대로(빈 칸 null 포함)"
    b = by["qa:bench_koifeval:if.parquet:1001"]
    assert b["triage"]["exclude_reason"] == "answer_missing"


def test_b1_file_shapes_measure_counts_files_and_records_per_shape():
    r = W.run({"a.json": ("json", LETTER_KNOW), "m.jsonl": ("jsonl", LIST_ROWS)}, key="bench_kbl")
    # 모양이 다른 두 파일을 한 run 에 두는 것은 허용(파일 하나 = 모양 하나) — 모양마다 files·records
    W.ok(r)
    assert V.measures(r, "qa")["ingest.qa_file_shapes"] == {
        "choice_letter_columns": {"files": 1, "records": 3},
        "choice_option_list": {"files": 1, "records": 5},
    }
    assert V.measures(r, "raw")["ingest.qa_file_shapes"] is None, "qa 쪽 measure 는 raw 에서 null"


# ═══════════════════ B1·B2 — 모양 음성 ═══════════════════
def good_letter():
    return [{"question": "문항?", "label": "A", "A": "가", "B": "나"}]


def mutate(rows, fn):
    out = json.loads(json.dumps(rows))
    fn(out)
    return out


BAD = {
    "열 하나 더": lambda rows: rows[0].update({"zzz": 1}),
    "필수 열 빠짐(question)": lambda rows: rows[0].pop("question"),
    "정답 열 둘(label·gt)": lambda rows: rows[0].update({"gt": "A"}),
    "정답 열 없음": lambda rows: rows[0].pop("label"),
    "보기 글자 끊김(A·C)": lambda rows: (rows[0].pop("B"), rows[0].update({"C": "다"})),
    "보기 하나뿐": lambda rows: rows[0].pop("B"),
    "지문 목록 밖 열(context)": lambda rows: rows[0].update({"context": "지문"}),
}


@pytest.mark.parametrize("name", list(BAD), ids=list(BAD))
def test_b1_b2_letter_shape_violations_are_input_schema_mismatch(name):
    rows = mutate(good_letter(), BAD[name])
    r = W.run({"a.json": ("json", rows)})
    assert r.proc.returncode == 2 and "input_schema_mismatch" in W.errors(r), (
        name,
        W.errors(r),
        r.proc.stdout[-500:],
    )
    # 짝 대조: 고치지 않은 입력은 통과
    W.ok(W.run({"a.json": ("json", good_letter())}))


def test_b2_column_set_matching_no_shape_is_mismatch():
    mixed = [
        {
            "question": "문항?",
            "options": ["가", "나"],
            "solution": "1",
            "A": "가",
            "B": "나",
            "label": "A",
        }
    ]  # 목록 모양 + 글자 모양을 섞음
    r = W.run({"a.json": ("json", mixed)})
    assert r.proc.returncode == 2 and "input_schema_mismatch" in W.errors(r)


def test_b2_json_array_uses_the_union_of_all_element_keys():
    """JSON 배열은 모든 원소 키의 합집합으로 판정 — 첫 원소만 보면 놓치는 둘째 원소의 군더더기 열을 잡는다. 선택 열이 일부 원소에만 있는 것은 허용."""
    ok_rows = [
        {"question": "문항 하나?", "label": "A", "A": "가", "B": "나"},
        {"question": "문항 둘?", "label": "B", "A": "가", "B": "나", "no": "문 2."},
    ]
    W.ok(W.run({"a.json": ("json", ok_rows)}))
    bad_rows = [ok_rows[0], {**ok_rows[1], "zzz": 3}]
    r = W.run({"a.json": ("json", bad_rows)})
    assert r.proc.returncode == 2 and "input_schema_mismatch" in W.errors(r)


def test_b2_every_question_file_is_checked_not_only_first_and_last():
    files = {f"f{i}.json": ("json", good_letter()) for i in range(4)}
    files["f1.json"] = ("json", mutate(good_letter(), BAD["열 하나 더"]))  # 가운데 파일
    r = W.run(files)
    assert r.proc.returncode == 2 and "input_schema_mismatch" in W.errors(r), (
        "가운데 파일의 열 위반을 놓침"
    )


# ═══════════════════ B5 — choices 리터럴 판독 ═══════════════════
QIF_BBQ = [{"subset": "all", "field": "sample_id", "nullable": False}]


def test_b5_choices_literal_is_read_never_executed(tmp_path):
    marker = tmp_path / "executed.flag"
    evil = f"__import__('pathlib').Path({str(marker)!r}).write_text('x')"
    rows = [
        bbq_row("ok", "['갑', '을']", "을"),
        bbq_row("code", evil, "을"),  # 리터럴 아님(코드) → parse error, 실행 안 됨
        bbq_row("nums", "[1, 2, 3]", "1"),  # 원소가 글이 아님 → parse error
        bbq_row("notlist", "'그냥 글'", "그냥 글"),  # 목록이 아님 → parse error
        bbq_row("dup", "['갑', '갑', '을']", "갑"),  # 같은 보기 둘 → 정답 자리 모호 → 제외
        bbq_row("none", "['갑', '을']", "병"),  # 정답이 보기에 없음 → 제외
        bbq_row("nfc", "['가', '을']", "가"),  # 보기가 NFD, answer 가 NFC — NFC 로 같으면 그 자리
    ]
    r = W.ok(
        W.run({"bbq.parquet": ("parquet", rows)}, key="bench_kobbq", over={"qa_id_fields": QIF_BBQ})
    )
    assert not marker.exists(), "choices 글이 코드로 실행됨"
    by = W.by_id(r)
    assert set(by) == {f"qa:bench_kobbq:bbq.parquet:{k}" for k in ("ok", "dup", "none", "nfc")}, (
        sorted(by)
    )
    assert by["qa:bench_kobbq:bbq.parquet:ok"]["answer"]["choice_index"] == 1
    for k in ("dup", "none"):
        assert (
            by[f"qa:bench_kobbq:bbq.parquet:{k}"]["triage"]["exclude_reason"]
            == "answer_not_in_options"
        ), k
    nfc = by["qa:bench_kobbq:bbq.parquet:nfc"]
    assert nfc["answer"]["choice_index"] == 0 and nfc["triage"]["exclude_reason"] is None
    for kind in ("text", "qa"):
        assert V.measures(r, kind)["ingest.records_parse_error"] == 3, kind
    led = V.measures(r, "qa")["ingest.ledger"]
    assert led["records_excluded"]["parse_error"] == 3 and led["records_read"] == 7, led
