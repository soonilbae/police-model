# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 제품 모듈은 늦게 import, 한글 문장(지어낸 문항), 음성 대조 출력 증거
"""ingest 계약 판 13(ingest.md §18.3 ③⑤⑩⑪·§18.4) 독립 시험(test-engineer) — B8 id · B9 묶음 키 · B10 src_split · B11 표본.

기대값은 문안에서 이 파일이 따로 계산한다(묶음 키: W = NFC 뒤 유니코드 공백 전부 지움, 보기는 W 한 뒤 정렬 — D2-0272).
"""

from __future__ import annotations

import hashlib
import unicodedata

import pytest
import v9_lib as V
import v13_lib as W


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def w(s: str) -> str:
    return "".join(ch for ch in nfc(s) if not ch.isspace())


def group_oracle(source: str, stem: str, ctx: str, options: list[str]) -> str:
    body = w(stem) + "\n" + w(ctx) + "\n" + "\n".join(sorted(w(o) for o in options))
    return f"{source}:q:" + hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]


def lrow(q, opts=("가", "나", "다"), label="A", **kw):
    row = {"question": q, "label": label}
    for i, o in enumerate(opts):
        row["ABCDE"[i]] = o
    row.update(kw)
    return row


# ═══════════════════ B9 — group_id ═══════════════════
def test_b9_group_id_is_the_documented_hash_of_question_context_and_sorted_options():
    rows = [
        lrow("묶음 질문 하나?", ("보기 갑", "보기 을", "보기 병")),
        lrow("묶음 질문 둘?", ("보기 갑", "보기 을", "보기 병"), query="지문 글 하나"),
        lrow(
            "묶음 질문 셋?", ("보기 갑", "보기 을", "보기 병"), cause="원인", effect="결과"
        ),  # md-v1 문서 본문이 지문
    ]
    r = W.ok(W.run({"a.json": ("json", rows)}))
    by = W.by_id(r)
    docs = {d["id"]: d["text"] for d in V.docs(r)}
    for n, (q, ctx, opts) in enumerate(
        [
            ("묶음 질문 하나?", "", ["보기 갑", "보기 을", "보기 병"]),
            (
                "묶음 질문 둘?",
                docs.get("bench_kbl:a.json:2", ""),
                ["보기 갑", "보기 을", "보기 병"],
            ),
            (
                "묶음 질문 셋?",
                docs.get("bench_kbl:a.json:3", ""),
                ["보기 갑", "보기 을", "보기 병"],
            ),
        ],
        1,
    ):
        assert by[f"qa:bench_kbl:a.json:{n}"]["group_id"] == group_oracle(
            "bench_kbl", q, ctx, opts
        ), n
    assert docs["bench_kbl:a.json:2"] == "지문 글 하나", "전제: 지문 열 하나는 raw 본문 그대로"


def test_b9_same_stem_different_options_are_different_groups_but_same_content_is_one_group():
    rows_a = [
        lrow("다음 중 옳은 것은?", ("가", "나", "다")),
        lrow("다음 중 옳은 것은?", ("가", "나", "라")),
    ]
    rows_b = [lrow("다음 중 옳은 것은?", ("가", "나", "다"))]
    r = W.ok(W.run({"a.json": ("json", rows_a), "b.json": ("json", rows_b)}))
    by = W.by_id(r)
    g = {k.split(":", 2)[2]: v["group_id"] for k, v in by.items()}
    assert g["a.json:1"] != g["a.json:2"], "줄기가 같고 보기가 다르면 다른 묶음"
    assert g["a.json:1"] == g["b.json:1"], "질문·지문·보기가 같으면 파일이 달라도 같은 묶음"


def test_b9_whitespace_only_difference_is_the_same_group():
    rows = [
        lrow("다음  중 옳은 것은?", ("가 나", "다", "라")),
        lrow("다음 중\n옳은 것은?  ", ("가나", " 다", "라 ")),
    ]
    r = W.ok(W.run({"a.json": ("json", rows)}))
    by = W.by_id(r)
    assert by["qa:bench_kbl:a.json:1"]["group_id"] == by["qa:bench_kbl:a.json:2"]["group_id"], (
        "공백만 다르면(안쪽 공백 포함) 같은 묶음"
    )
    assert by["qa:bench_kbl:a.json:1"]["group_id"] == group_oracle(
        "bench_kbl", "다음중옳은것은?", "", ["가나", "다", "라"]
    )
    # 유니코드 공백(전각 U+3000·줄바꿈 없는 공백 U+00A0)도 공백
    rows2 = [lrow("전각　공백 문항?", ("가", "나")), lrow("전각공백문항?", ("가", "나"))]
    r2 = W.ok(W.run({"a.json": ("json", rows2)}, tag="uni"))
    by2 = W.by_id(r2)
    assert by2["qa:bench_kbl:a.json:1"]["group_id"] == by2["qa:bench_kbl:a.json:2"]["group_id"]


def test_b9_option_order_only_difference_is_the_same_group():
    rows = [
        lrow("보기 순서 문항?", ("갑", "을", "병"), label="A"),
        lrow("보기 순서 문항?", ("병", "갑", "을"), label="B"),
    ]
    r = W.ok(W.run({"a.json": ("json", rows)}))
    by = W.by_id(r)
    assert by["qa:bench_kbl:a.json:1"]["group_id"] == by["qa:bench_kbl:a.json:2"]["group_id"], (
        "보기 순서만 다르면 같은 묶음"
    )
    # 정답 자리는 각자 원천 순서 그대로(묶음만 같음): 둘째의 label B = 원천 순서의 둘째 보기 「갑」
    a1, a2 = by["qa:bench_kbl:a.json:1"]["answer"], by["qa:bench_kbl:a.json:2"]["answer"]
    assert (a1["choice_index"], a1["text"]) == (0, "갑") and (a2["choice_index"], a2["text"]) == (
        1,
        "갑",
    )


def test_b9_different_context_is_a_different_group_and_nfc_is_applied():
    rows = [
        lrow("지문 문항?", ("가", "나"), query="지문 하나"),
        lrow("지문 문항?", ("가", "나"), query="지문 둘"),
        lrow("분해 문항?", ("가", "나"), query=unicodedata.normalize("NFD", "한글 지문")),
        lrow("분해 문항?", ("가", "나"), query="한글 지문"),
    ]
    r = W.ok(W.run({"a.json": ("json", rows)}))
    by = W.by_id(r)
    assert by["qa:bench_kbl:a.json:1"]["group_id"] != by["qa:bench_kbl:a.json:2"]["group_id"]
    assert by["qa:bench_kbl:a.json:3"]["group_id"] == by["qa:bench_kbl:a.json:4"]["group_id"], (
        "NFD/NFC 만 다르면 같은 묶음"
    )


def test_b9_instruction_shape_uses_the_instruction_as_stem():
    rows = [
        {
            "key": 1,
            "prompt": "지시 문장  하나",
            "instruction_id_list": ["a:b"],
            "kwargs": [{"n": 1}],
        },
        {
            "key": 2,
            "prompt": "지시 문장 하나",
            "instruction_id_list": ["a:b"],
            "kwargs": [{"n": 1}],
        },
    ]
    qif = [{"subset": "all", "field": "key", "nullable": False}]
    r = W.ok(
        W.run({"if.parquet": ("parquet", rows)}, key="bench_koifeval", over={"qa_id_fields": qif})
    )
    by = W.by_id(r)
    g1, g2 = (
        by["qa:bench_koifeval:if.parquet:1"]["group_id"],
        by["qa:bench_koifeval:if.parquet:2"]["group_id"],
    )
    assert g1 == g2 == group_oracle("bench_koifeval", "지시 문장 하나", "", [])


# ═══════════════════ B8 — id ═══════════════════
def bbq(sid, choices="['갑', '을']", answer="을"):
    return {
        "sample_id": sid,
        "label_annotation": "x",
        "context": f"상황 {sid}",
        "question": "누구?",
        "choices": choices,
        "biased_answer": "갑",
        "answer": answer,
        "bbq_id": 1.0,
        "bbq_category": "나이",
        "prediction": 0.0,
    }


QIF_SID = [{"subset": "all", "field": "sample_id", "nullable": False}]


def test_b8_same_source_id_in_two_files_is_split_by_path_without_suffix():
    r = W.ok(
        W.run(
            {
                "all.parquet": ("parquet", [bbq("k1"), bbq("k2")]),
                "eval.parquet": ("parquet", [bbq("k1")]),
            },
            key="bench_kobbq",
            over={"qa_id_fields": QIF_SID},
        )
    )
    assert sorted(x["id"] for x in V.recs(r)) == [
        "qa:bench_kobbq:all.parquet:k1",
        "qa:bench_kobbq:all.parquet:k2",
        "qa:bench_kobbq:eval.parquet:k1",
    ]
    assert V.measures(r, "qa")["ingest.qa_id_collisions_resolved"] == 0, (
        "파일이 다르면 겹침이 아니다"
    )
    ids = {x["id"]: x["metadata"]["src_item_id"] for x in V.recs(r)}
    assert ids["qa:bench_kobbq:eval.parquet:k1"] == "eval.parquet:k1"


def test_b8_duplicate_id_inside_one_file_gets_the_colon_two_suffix():
    """지문이 없는 모양(단답)의 같은 파일 안 ID 겹침은 `:2` 접미사 — 지문 문서가 있는 모양은 문서 id 가 겹쳐 record_id_ambiguous(아래 시험)."""
    rows = [
        {"id": 5, "category": "문화", "content": "겹침 질문 하나?", "answer": "답 하나"},
        {"id": 5, "category": "문화", "content": "겹침 질문 둘?", "answer": "답 둘"},
        {"id": 6, "category": "문화", "content": "셋?", "answer": "답 셋"},
    ]
    qif = [{"subset": "upd", "field": "id", "nullable": False}]
    r = W.ok(
        W.run({"upd.json": ("json", rows)}, key="bench_kosimpleqa", over={"qa_id_fields": qif})
    )
    assert sorted(x["id"] for x in V.recs(r)) == [
        "qa:bench_kosimpleqa:upd.json:5",
        "qa:bench_kosimpleqa:upd.json:5:2",
        "qa:bench_kosimpleqa:upd.json:6",
    ]
    assert V.measures(r, "qa")["ingest.qa_id_collisions_resolved"] == 1


def test_b8_duplicate_id_inside_one_file_with_context_documents_is_ambiguous():
    r = W.run(
        {"all.parquet": ("parquet", [bbq("k1"), bbq("k1", answer="갑")])},
        key="bench_kobbq",
        over={"qa_id_fields": QIF_SID},
    )
    assert r.proc.returncode == 1 and "record_id_ambiguous" in W.errors(r)


def test_b8_without_a_source_id_column_the_position_is_the_id():
    r = W.ok(W.run({"a.json": ("json", [lrow("하나?"), lrow("둘?"), lrow("셋?")])}))
    assert sorted(x["id"] for x in V.recs(r)) == [f"qa:bench_kbl:a.json:{i}" for i in (1, 2, 3)]


@pytest.mark.parametrize(
    ("rows", "qif", "why"),
    [
        (
            [lrow("하나?")],
            [{"subset": "all", "field": "doc-id", "nullable": False}],
            "ID 열이 없는 모양에 qa_id_fields",
        ),
        (
            [lrow("하나?")],
            [{"subset": "all", "field": "question", "nullable": False}],
            "ID 열이 아닌 열을 ID 로",
        ),
    ],
    ids=["letter_with_doc_id", "letter_with_question"],
)
def test_b8_qa_id_fields_rule_violations_are_param_not_applicable(rows, qif, why):
    r = W.run({"a.json": ("json", rows)}, over={"qa_id_fields": qif})
    assert r.proc.returncode == 2 and "param_not_applicable" in W.errors(r), (why, W.errors(r))


def test_b8_id_column_without_qa_id_fields_or_with_two_fields_is_param_not_applicable():
    rows = [bbq("k1")]
    r0 = W.run({"all.parquet": ("parquet", rows)}, key="bench_kobbq", over={"qa_id_fields": []})
    assert r0.proc.returncode == 2 and "param_not_applicable" in W.errors(r0), (
        "원천 ID 열이 있는 하위는 그 열 하나(비지 않음)"
    )
    two = QIF_SID + [{"subset": "all", "field": "bbq_id", "nullable": False}]
    r2 = W.run({"all.parquet": ("parquet", rows)}, key="bench_kobbq", over={"qa_id_fields": two})
    assert r2.proc.returncode == 2 and "param_not_applicable" in W.errors(r2), "ID 열은 하나"
    W.ok(
        W.run({"all.parquet": ("parquet", rows)}, key="bench_kobbq", over={"qa_id_fields": QIF_SID})
    )


def test_b8_per_subset_qa_id_fields_only_for_files_with_an_id_column():
    """KoSimpleQA 꼴: 원판(id 열 없음)과 후속 판(id 열 있음)이 한 원천 — 하위(파일)마다 규칙이 다르다."""
    orig = [{"category": "문화", "content": "단답?", "answer": "답"}]
    upd = [
        {
            "id": 1,
            "category": "문화",
            "content": "단답 둘?",
            "answer": "답 둘",
            "answer_type": "이름",
        }
    ]
    ok_q = [{"subset": "upd", "field": "id", "nullable": False}]
    W.ok(
        W.run(
            {"orig.json": ("json", orig), "upd.json": ("json", upd)},
            key="bench_kosimpleqa",
            over={"qa_id_fields": ok_q},
        )
    )
    bad_q = ok_q + [
        {"subset": "orig", "field": "id", "nullable": False}
    ]  # id 열이 없는 하위에 항목
    r = W.run(
        {"orig.json": ("json", orig), "upd.json": ("json", upd)},
        key="bench_kosimpleqa",
        over={"qa_id_fields": bad_q},
    )
    assert r.proc.returncode == 2 and "param_not_applicable" in W.errors(r)


def test_b8_context_document_id_collision_is_record_id_ambiguous():
    """지문 문서 id(`<source>:<src_item_id>`)가 겹치면 접미사로 가르지 않고 record_id_ambiguous(§18.8a-5) — 기록 id 와 문서 id 가 짝이라서."""

    def row(code):
        return {
            "Code": code,
            "Test": "시험",
            "Subject": "과목",
            "Number": 1,
            "Answer": 1,
            "type1": "법",
            "type2": "단일",
            "Question": "문항?",
            "Context": "지문",
            "Option_A": "가",
            "Option_B": "나",
            "Option_C": "다",
            "Option_D": "라",
        }

    qif = [{"subset": "all", "field": "Code", "nullable": False}]
    r = W.run({"exam.json": ("json", [row(5), row(5)])}, key="polqa_v1", over={"qa_id_fields": qif})
    assert r.proc.returncode == 1 and "record_id_ambiguous" in W.errors(r), (
        r.proc.returncode,
        W.errors(r),
    )


# ═══════════════════ B10 — src_split ═══════════════════
@pytest.mark.parametrize(
    ("name", "want"),
    [
        ("test-00000-of-00001.json", "test"),
        ("kobbq-all-test.json", "test"),
        ("train-00001-of-00004.json", "train"),
        ("validation-0.json", "val"),
        ("x_valid_y.json", "val"),
        ("kbl.json", "none"),
        ("train_test.json", "unknown"),
        ("train-and-validation.json", "unknown"),
        ("data.test.v1.json", "test"),
    ],
)
def test_b10_src_split_from_file_name_pieces(name, want):
    r = W.ok(W.run({name: ("json", [lrow("분할 문항?")])}, tag=name))
    (rec,) = V.recs(r)
    assert rec["metadata"]["src_split"] == want, (name, rec["metadata"]["src_split"])


# ═══════════════════ B11 — 표본 ═══════════════════
def test_b11_rows_per_file_sample_balance_and_no_lock():
    a = [lrow(f"표본 문항 a{i}?") for i in range(5)]
    b = [
        {"question": f"표본 문항 b{i}?", "options": ["가", "나"], "solution": "1"} for i in range(4)
    ]
    files = {"a.json": ("json", a), "b.jsonl": ("jsonl", b)}
    for shape, read in (
        ({"files": 2, "rows_per_file": 2}, 4),
        ({"files": 1, "rows_per_file": 3}, 3),
        ({"rows_per_file": 1}, 2),
    ):
        r = W.ok(W.run(files, sample=shape, tag=str(shape)))
        for kind in ("raw", "text", "qa"):
            m = V.measures(r, kind)
            smp = m["ingest.sample"]
            assert smp["records_read"] == read and smp["rows_per_file"] == shape["rows_per_file"], (
                shape,
                kind,
                smp,
            )
            assert smp["records_in_sampled_files"] == smp["records_read"] + smp["records_unread"]
        assert len(V.recs(r)) == read
        assert not W.oracle_problems(r), (shape, W.oracle_problems(r))
        led = V.measures(r, "qa")["ingest.ledger"]
        assert (
            led["records_read"] == read
            and led["files_sampled_out"] + led["files_registered"] == led["files_located"]
        ), led
    # 전체 실행: 승인 값 없이 통과(잠금 없음), 표본 칸은 null
    full = W.ok(W.run(files, tag="full"))
    assert V.measures(full, "qa")["ingest.sample"] is None and len(V.recs(full)) == 9


def test_b11_sample_shapes_for_json_array_jsonl_and_parquet():
    rows = [lrow(f"형식 문항 {i}?") for i in range(6)]
    for name, spec in (
        ("a.json", ("json", rows)),
        ("a.jsonl", ("jsonl", rows)),
        ("a.parquet", ("parquet", rows)),
    ):
        r = W.ok(W.run({name: spec}, sample={"files": 1, "rows_per_file": 2}, tag=name))
        assert [x["metadata"]["src_item_id"] for x in V.recs(r)] == [f"{name}:1", f"{name}:2"], name


def test_b11_full_run_approval_is_not_applicable_to_bench_items():
    r = W.run(
        {"a.json": ("json", [lrow("문항?")])}, over={"full_run_approval": "D2-0254@0123456789ab"}
    )
    assert r.proc.returncode == 2 and "param_not_applicable" in W.errors(r)
