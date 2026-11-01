# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장(지어낸 것)
"""ingest 계약 판 16 묶음 B — `mrc_paragraphs`(151 금융·법률 기계독해) 독립 시험(test-engineer).

기대값은 §4.5 ⑥(표 문항: 오프셋 기준 S = context + tbs[0].table + tbs[1].table …, 구분자 없음)·§4.6 `mrc016` 표·§19.3 문안에서 이 파일이 따로 계산한다.
입력은 지어낸 글(v16_data.build_151). 실행은 레시피 사본(v16_lib.make_recipe)으로 — 진짜 레시피의 정리 상태에 기대지 않는다.
"""

from __future__ import annotations

import pytest
import v16_data as D
import v16_lib as X

KEY = "aihub_mrc151"


@pytest.fixture(scope="module")
def recipe(tmp_path_factory):
    return X.make_recipe(tmp_path_factory.mktemp("v16r151") / "recipe")


@pytest.fixture(scope="module")
def r151(recipe, tmp_path_factory):
    corpus = X.put(tmp_path_factory.mktemp("v16c151") / "corpus", D.build_151(recipe))
    return X.ok(X.run_full(recipe, KEY, corpus))


def _byq(r) -> dict:
    return {x["metadata"]["src"]["question_id"]: x for x in X.recs(r)}


def test_records_documents_and_context_units(r151):
    byq = _byq(r151)
    assert set(byq) == {"P1", "P2", "T1", "T2", "T3", "M1", "M2", "P9"}
    docs = X.doc_by_id(r151)
    assert set(docs) == {
        f"{KEY}:{d}" for d in ("A1:a1c1", "A1:a1c9", "A2:a2c1", "B1:b1c1", "C1:c1c1")
    }, "문항이 있는 문단만 문서 — a1c2(문항 없음)는 문서가 아님"
    assert all(
        d["metadata"]["doc_role"] == "qa_context" and d["metadata"]["doc_kind"] == "mrc151_context"
        for d in docs.values()
    )
    assert (
        X.mt(r151)["ingest.embedded_context_occurrences"] == 5
        and X.mt(r151)["ingest.embedded_contexts_without_items"] == 1
    )
    led = X.ledger(r151)
    assert (
        led["records_read"] == 5
        and led["records_excluded"]["parse_error"] == 0
        and X.mq(r151)["ingest.qa_items_read"] == 8
    )
    # 같은 문맥이 Train·Val 에서 다른 context_id — 문서는 둘(id 가 다름), 글은 같다
    assert docs[f"{KEY}:A1:a1c1"]["text"] == docs[f"{KEY}:A1:a1c9"]["text"]


def test_table_questions_use_context_plus_tables_as_offset_base(r151):
    byq, docs = _byq(r151), X.doc_by_id(r151)
    doc = docs[f"{KEY}:B1:b1c1"]
    t = doc["text"]
    want = {"T1": "4,812", "T2": "5,096", "T3": "37"}
    for qid, ans in want.items():
        rec = byq[qid]
        assert (
            rec["triage"]["exclude_reason"] is None
            and "span_relocate_failed" not in rec["triage"]["flags"]
        ), (qid, rec["triage"])
        assert rec["metadata"]["offset_method"] == "mapped", (
            f"{qid}: 원천 오프셋이 맞는 문항은 mapped 여야 함(기준 문자열이 틀리면 searched 로 떨어짐)"
        )
        sp = rec["answer"]["spans"]
        assert len(sp) == 1 and t[sp[0]["start"] : sp[0]["end"]] == ans == sp[0]["text"]
    # 본문에도 4,812 가 있다 — 원천 오프셋은 표 칸 쪽이므로 스팬은 표 영역 안(첫 출현이 아님)
    s1 = byq["T1"]["answer"]["spans"][0]["start"]
    assert t.index("4,812") < s1 and s1 > t.index("| 분기"), (
        "표 칸의 4,812 가 아니라 본문의 4,812 를 가리킴 — 표를 지문에 이어 붙인 기준이 어긋남"
    )
    assert byq["T3"]["answer"]["spans"][0]["start"] > t.index("| 부서"), (
        "둘째 표의 칸 — 표가 둘일 때 목록 순서대로 이어 붙여야 함"
    )
    assert byq["T3"]["metadata"]["src"]["answer_start"] == D.S_T.index("37"), (
        "원천 오프셋은 metadata.src 에 원래 값으로 남음"
    )
    m = X.mq(r151)
    assert m["ingest.qa_source_offset_invalid"] == 0
    assert m["ingest.qa_offsets_by_method"] == {"mapped": 6, "searched": 0}


def test_plain_paragraph_span(r151):
    byq, docs = _byq(r151), X.doc_by_id(r151)
    p1 = byq["P1"]
    d = docs[p1["doc_ref"]["doc_id"]]
    sp = p1["answer"]["spans"][0]
    assert d["text"][sp["start"] : sp["end"]] == "906억 원" and sp["start"] == d["text"].index(
        "906억 원"
    )
    assert (
        p1["kind"] == "span"
        and p1["metadata"]["subset"] == "span_extraction"
        and p1["metadata"]["src_split"] == "train"
    )
    assert byq["T1"]["kind"] == "span" and byq["T1"]["metadata"]["subset"] == "tableqa"


def test_options_make_choice_and_answer_must_be_an_option(r151):
    byq = _byq(r151)
    m1, m2 = byq["M1"], byq["M2"]
    assert (
        m1["kind"] == "choice"
        and m1["answer"]["choice_index"] == 2
        and m1["answer"]["text"] == "셋째 보기"
    )
    assert [o["text"] for o in m1["prompt"]["options"]] == D.OPTS and [
        o["src_pos"] for o in m1["prompt"]["options"]
    ] == [0, 1, 2], "보기는 원천 순서 그대로"
    assert (
        m2["kind"] == "choice"
        and m2["answer"]["choice_index"] is None
        and m2["triage"]["exclude_reason"] == "answer_not_in_options"
    )


def test_split_from_file_name_and_conflict_by_source_doc_id(r151):
    byq = _byq(r151)
    assert (
        byq["P9"]["metadata"]["src_split"] == "val"
        and byq["P1"]["metadata"]["src_split"] == "train"
    )
    for q in ("P1", "P9"):
        assert "split_conflict" in byq[q]["triage"]["flags"], (
            f"{q}: 같은 doc_id 가 Train·Val 양쪽에 있는데 표시가 없음(context_id 가 달라도 doc_id 로 잡아야 함)"
        )
    for q in ("P2", "T1", "M1"):
        assert "split_conflict" not in byq[q]["triage"]["flags"]


def test_all_spans_match_document_text(r151):
    docs = X.doc_by_id(r151)
    for rec in X.recs(r151):
        for sp in rec["answer"]["spans"]:
            assert docs[rec["doc_ref"]["doc_id"]]["text"][sp["start"] : sp["end"]] == sp["text"], (
                rec["id"]
            )


def test_wrong_source_offset_is_counted_and_relocated(recipe, tmp_path):
    """원천 오프셋이 이미 틀린 문항(답 글자는 본문에 있음) → 원천 검증 실패로 세고 다시 찾음(searched) — 조용히 맞는 척하지 않는다."""
    files = D.build_151(recipe)
    tl = D.g(recipe, KEY, 0)
    bad = D.q151("B9", 1, "총액은 얼마입니까", "906억 원", D.CTX_P.index("906억 원") + 3)
    files[X.fill(tl, "span_extraction")]["data"].append(
        D.doc151("A9", [D.para151("a9c1", D.CTX_P, [bad])])
    )
    corpus = X.put(tmp_path / "corpus", files)
    r = X.ok(X.run_full(recipe, KEY, corpus, tag="bad"))
    rec = _byq(r)["B9"]
    d = X.doc_by_id(r)[rec["doc_ref"]["doc_id"]]
    sp = rec["answer"]["spans"][0]
    assert (
        rec["metadata"]["offset_method"] == "searched"
        and d["text"][sp["start"] : sp["end"]] == "906억 원"
    )
    assert (
        X.mq(r)["ingest.qa_source_offset_invalid"] == 1
        and X.mq(r)["ingest.qa_offsets_by_method"]["searched"] == 1
    )


def test_record_with_several_paragraphs_with_questions_passes_the_closure_checks(recipe, tmp_path):
    """data[] 원소(레코드) 하나에 문항 있는 문단이 셋 → 문서 셋. 레코드 수지(`ingest.record_document_closure`)는 「문서를 낸 레코드」를 세는 것이지 문서 수가 아니다."""

    def el(tag: str, n: int) -> dict:
        return D.doc151(
            tag,
            [
                D.para151(
                    f"{tag}c{i}",
                    f"{tag}{i} 글입니다",
                    [D.q151(f"Q{tag}{i}", 1, "무엇", "글", len(f"{tag}{i} "))],
                )
                for i in range(n)
            ],
        )

    tl, vl = D.g(recipe, KEY, 0), D.g(recipe, KEY, 1)
    files = {
        X.fill(tl, "span_extraction"): {"Dataset": {}, "data": [el("a", 3)]},
        X.fill(tl, "text_entailment"): {"Dataset": {}, "data": [el("z", 1)]},
        X.fill(vl, "span_extraction"): {"Dataset": {}, "data": [el("v", 3)]},
    }
    r = X.run(recipe, KEY, X.put(tmp_path / "corpus", files), sample="files:1")
    assert r.proc.returncode == 0, X.text_of(r)[-900:]
    assert len(X.docs(r)) >= 4 and X.ledger(r)["records_read"] == 2
