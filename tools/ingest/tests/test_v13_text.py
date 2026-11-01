# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 제품 모듈은 늦게 import, 한글 문장(지어낸 문항), 음성 대조 출력 증거
"""ingest 계약 판 13(ingest.md §18) 독립 시험(test-engineer) — B3 삼중 따옴표 고쳐 읽기 · B6 지문 문서 · B7 근거 열 · PDF 등록 전용(§18.3 ⑨).

기대값은 §18.3 ②⑦⑧⑨ 문안에서 이 파일이 따로 계산한다. 문항·지문 글은 모두 지어낸 것.
"""

from __future__ import annotations

import json
import unicodedata

import pytest
import v9_lib as V
import v13_lib as W

QIF = [{"subset": "all", "field": "Code", "nullable": False}]


def frow(code, ans, ctx):
    return {
        "Code": code,
        "Test": "시험",
        "Subject": "과목",
        "Number": code,
        "Answer": ans,
        "type1": "법",
        "type2": "단일",
        "Question": f"기출 {code}?",
        "Context": ctx,
        "Option_A": "가",
        "Option_B": "나",
        "Option_C": "다",
        "Option_D": "라",
    }


CTX1 = '지문 첫 줄\n  들여쓴 둘째 줄\n그가 "예" 라고 말했다.\n'
CTX2 = "다른 지문 하나"


# ═══════════════════ B3 — 삼중 따옴표 고쳐 읽기 ═══════════════════
def _repair_run():
    rows = [frow(1, 1, CTX1), frow(2, 2, ""), frow(3, 3, CTX2)]
    return W.run(
        {"exam.json": ("json", rows, {"triple": {"Context": "x"}})},
        key="polqa_v1",
        over={"qa_id_fields": QIF},
        tag="b3",
    )


def test_b3_triple_quoted_json_is_repaired_and_counted():
    path_rows = [frow(1, 1, CTX1), frow(2, 2, ""), frow(3, 3, CTX2)]
    c = W.corpus_with({"exam.json": ("json", path_rows, {"triple": {"Context": "x"}})})
    raw = (c / "x/exam.json").read_text(encoding="utf-8")
    with pytest.raises(ValueError):
        json.loads(raw)  # 전제: 엄밀한 JSON 이 아니다
    assert raw.count('"""') == 4, '삼중 따옴표 글이 둘(빈 Context 는 그냥 "")'
    r = W.ok(_repair_run())
    by = W.by_id(r)
    assert set(by) == {f"qa:polqa_v1:exam.json:{i}" for i in (1, 2, 3)}
    docs = {d["id"]: d for d in V.docs(r)}
    assert docs["polqa_v1:exam.json:1"]["text"] == CTX1, (
        "고친 글 = 삼중 따옴표 안의 내용 그대로(줄바꿈·따옴표·끝 줄바꿈 포함)"
    )
    assert docs["polqa_v1:exam.json:3"]["text"] == CTX2
    assert V.measures(r, "qa")["ingest.json_repairs"] == {"files": 1, "strings": 2}
    assert V.measures(r, "raw")["ingest.json_repairs"] == {"files": 1, "strings": 2}, (
        "raw 의 레코드 셈도 같은 읽기"
    )
    assert V.measures(r, "raw")["ingest.ledger"]["records_read"] == 3
    assert not W.oracle_problems(r)


def test_b3_original_file_is_not_modified_and_sha_is_of_the_original_bytes():
    import hashlib

    r = W.ok(_repair_run())
    raw_bytes = (r.corpus / "x/exam.json").read_bytes()
    assert raw_bytes.count(b'"""') == 4, "원본을 고치지 않는다"
    rows = {x["path"]: x for x in V.raw_rows(r)}
    assert rows["x/exam.json"]["sha256"] == hashlib.sha256(raw_bytes).hexdigest()


def test_b3_strict_json_files_are_counted_zero_not_null():
    r = W.ok(
        W.run({"a.json": ("json", [{"question": "문항?", "label": "A", "A": "가", "B": "나"}])})
    )
    assert V.measures(r, "qa")["ingest.json_repairs"] == {"files": 0, "strings": 0}, (
        "고친 게 없으면 0(null 이 아니다)"
    )


def test_b3_other_adapters_do_not_get_the_tolerance():
    from pmodel_ingest import chunkerr
    from pmodel_ingest.adapters import hfdata as H

    c = W.corpus_with({"exam.json": ("json", [frow(1, 1, CTX1)], {"triple": {"Context": "x"}})})
    with pytest.raises(chunkerr.InputReadError):
        list(H.read_slice(c / "x/exam.json", 0, None))


def test_b3_file_still_broken_after_repair_is_a_raw_parse_error():
    good = [{"question": "문항?", "label": "A", "A": "가", "B": "나"}]
    r = W.run(
        {
            "good.json": ("json", good),
            "broken.json": ("raw", '[{"question": "끊긴 파일", "label": "A", "A": '),
        }
    )
    print("고쳐도 깨진 파일 →", r.proc.returncode, W.errors(r))
    # 모든 문항 파일이 모양 확인을 통과해야 하므로 읽지 못하는 파일은 precheck 단계 오류이거나, 통과하면 raw 가 parse_error 로 등록한다 — 둘 중 하나여야 함(조용히 사라지면 안 됨)
    if r.proc.returncode == 0:
        rows = {x["path"]: x for x in V.raw_rows(r)}
        assert rows["x/broken.json"]["triage"]["exclude_reason"] == "parse_error", rows[
            "x/broken.json"
        ]["triage"]
        assert len(V.recs(r)) == 1
    else:
        assert W.errors(r) & {"input_schema_mismatch", "input_read_failed"}, W.errors(r)


# ═══════════════════ B6 — 지문 문서 ═══════════════════
def lrow(q, ctx_cols, **kw):
    return {"question": q, "label": "A", "A": "가", "B": "나", **ctx_cols, **kw}


def test_b6_one_context_column_is_raw_dialect_verbatim():
    ctx = "\n  앞 줄바꿈과 들여쓰기가 남는 지문  \n"
    r = W.ok(W.run({"a.json": ("json", [lrow("문항?", {"query": ctx})])}))
    (d,) = V.docs(r)
    assert d["id"] == "bench_kbl:a.json:1" and d["text"] == unicodedata.normalize("NFC", ctx), repr(
        d["text"]
    )
    m = d["metadata"]
    assert m["render"] == {"dialect": "raw", "renderer": "ingest.bench_items", "version": "1"}, m[
        "render"
    ]
    assert (
        m["doc_kind"] == "item_context"
        and m["doc_role"] == "qa_context"
        and m["src"] == {}
        and m["origin_method"] == "human"
    )
    (rec,) = V.recs(r)
    assert rec["prompt"]["context_mode"] == "embedded"
    assert rec["doc_ref"] == {
        "doc_id": "bench_kbl:a.json:1",
        "src_key": "query",
        "src_value": "a.json:1",
        "resolved": True,
    }, rec["doc_ref"]
    assert "query" not in rec["metadata"]["src"], "지문 열은 src 에 없다"


def test_b6_two_or_more_context_columns_make_md_v1_in_key_order():
    # 키 순서: cause → facts_charged → effect (사전순도 허용 목록 순서도 아님), 빈 값 열(defendant_claim)은 건너뜀
    row = {
        "question": "추론?",
        "label": "A",
        "A": "예",
        "B": "아니오",
        "cause": "원인 글",
        "facts_charged": "공소사실\n# 제목 모양 줄\n- 목록 모양 줄",
        "defendant_claim": "   ",
        "effect": "결과 글",
    }
    r = W.ok(W.run({"a.json": ("json", [row])}))
    (d,) = V.docs(r)
    assert (
        d["metadata"]["render"]["dialect"] == "md-v1"
        and d["metadata"]["render"]["renderer"] == "ingest.bench_items"
    )
    heads = [ln for ln in d["text"].split("\n") if ln.startswith("## ")]
    assert heads == ["## cause", "## facts_charged", "## effect"], heads
    assert "defendant_claim" not in d["text"]
    assert not [ln for ln in d["text"].split("\n") if ln.startswith("# ")], (
        "값 안의 `# ` 줄은 escape 되어 제목 줄로 읽히지 않는다"
    )
    assert "제목 모양 줄" in d["text"] and "원인 글" in d["text"] and "결과 글" in d["text"]
    (rec,) = V.recs(r)
    assert rec["doc_ref"]["src_key"] == "cause,facts_charged,effect", rec["doc_ref"]
    assert rec["prompt"]["context_mode"] == "embedded"
    # 열 경계: 머리 줄 사이가 본문 줄 + 빈 줄로 이어짐(`## 이름` → 빈 줄 → 값)
    t = d["text"]
    assert t.startswith("## cause\n\n원인 글\n\n## facts_charged\n\n"), repr(t[:60])


def test_b6_all_context_columns_blank_means_no_context():
    rows = [
        lrow("문항 하나?", {"query": "내용"}),
        lrow("문항 둘?", {"query": "   \n "}),
        lrow("문항 셋?", {}),
    ]
    r = W.ok(W.run({"a.json": ("json", rows)}))
    by = W.by_id(r)
    assert [d["id"] for d in V.docs(r)] == ["bench_kbl:a.json:1"]
    for n in (2, 3):
        x = by[f"qa:bench_kbl:a.json:{n}"]
        assert x["prompt"]["context_mode"] == "none" and x["doc_ref"] is None, (
            n,
            x["prompt"]["context_mode"],
            x["doc_ref"],
        )


def test_b6_context_is_not_in_cpt_role():
    r = W.ok(W.run({"a.json": ("json", [lrow("문항?", {"query": "내용"})])}))
    assert {d["metadata"]["doc_role"] for d in V.docs(r)} == {"qa_context"}, (
        "지문 문서는 CPT 제외 역할"
    )


# ═══════════════════ B7 — 근거 열 ═══════════════════
def test_b7_supporting_precedents_become_evidence_without_offsets_or_unlocated_flag():
    nfd = unicodedata.normalize("NFD", "분해된 근거 글")
    rows = [
        {
            "meta": "객관식 1",
            "question": "근거 문항?",
            "A": "가",
            "B": "나",
            "label": "A",
            "supporting_precedents": ["근거 하나", nfd],
        },
        {
            "meta": "객관식 2",
            "question": "근거 없는 문항?",
            "A": "가",
            "B": "나",
            "label": "B",
            "supporting_precedents": [],
        },
    ]
    r = W.ok(W.run({"mc.parquet": ("parquet", rows)}, key="bench_kcl"))
    by = W.by_id(r)
    a = by["qa:bench_kcl:mc.parquet:1"]
    assert a["evidence"] == [
        {"text": "근거 하나", "start": None, "end": None, "src_field": "supporting_precedents"},
        {
            "text": unicodedata.normalize("NFC", nfd),
            "start": None,
            "end": None,
            "src_field": "supporting_precedents",
        },
    ], a["evidence"]
    assert (
        a["metadata"]["offset_method"] is None and "evidence_unlocated" not in a["triage"]["flags"]
    ), a["triage"]
    assert by["qa:bench_kcl:mc.parquet:2"]["evidence"] == []
    m = V.measures(r, "qa")
    assert m["ingest.qa_evidence_chars"]["max"] == len("분해된 근거 글"), m[
        "ingest.qa_evidence_chars"
    ]  # 코드포인트(NFC) 최대
    assert m["ingest.qa_evidence_unlocated"] == 0 and m["ingest.qa_evidence_located"] == 0, (
        "근거 열은 located·unlocated 에 넣지 않는다"
    )
    assert "supporting_precedents" not in a["metadata"]["src"], (
        "근거 열은 기록으로 옮긴 열 — src 에 중복하지 않는다"
    )
    assert not W.oracle_problems(r)


def test_b7_essay_shape_evidence_too():
    rows = [
        {
            "meta": "서술",
            "question": "서술?",
            "rubrics": ["기준"],
            "score": 3,
            "supporting_precedents": ["판례 글 하나", "판례 글 둘"],
        }
    ]
    r = W.ok(W.run({"es.parquet": ("parquet", rows)}, key="bench_kcl"))
    (rec,) = V.recs(r)
    assert [e["text"] for e in rec["evidence"]] == ["판례 글 하나", "판례 글 둘"] and all(
        e["start"] is None and e["end"] is None for e in rec["evidence"]
    )
    assert V.measures(r, "qa")["ingest.qa_evidence_unlocated"] == 0


# ═══════════════════ §18.3 ⑨ — 문항 파일이 아닌 파일(PDF) ═══════════════════
def test_pdf_files_are_register_only_raw_rows_with_closed_ledger():
    import hashlib

    pdf = b"%PDF-1.4\n% synthetic exam paper\n%%EOF\n"
    good = [frow(1, 1, ""), frow(2, 2, "")]
    r = W.ok(
        W.run(
            {
                "exam.json": ("json", good),
                "paper.pdf": ("raw", pdf),
                "answer.pdf": ("raw", pdf + b"x"),
            },
            key="polqa_v1_heldout",
            over={"qa_id_fields": QIF},
        )
    )
    rows = {x["path"]: x for x in V.raw_rows(r)}
    for name, b in (("paper.pdf", pdf), ("answer.pdf", pdf + b"x")):
        x = rows[f"x/{name}"]
        assert (
            x["triage"]["exclude_reason"] == "register_only"
            and "register_only" in x["triage"]["flags"]
        ), x["triage"]
        assert x["sha256"] == hashlib.sha256(b).hexdigest() and x["size"] == len(b)
    assert len(V.recs(r)) == 2, "PDF 는 문항 0"
    led = V.measures(r, "raw")["ingest.ledger"]
    assert (
        led["files_located"] == 3 and led["files_registered"] == 3 and led["records_read"] == 2
    ), led
    assert not W.oracle_problems(r)
    qled = V.measures(r, "qa")["ingest.ledger"]
    assert qled["records_read"] == 2 and qled["files_registered"] == 3, qled
