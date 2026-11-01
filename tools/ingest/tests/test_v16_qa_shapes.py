# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장(지어낸 것)
"""ingest 계약 판 16 묶음 B — `json_qa_records` QA 모양(민사·회의록·민원·요약·RAG) 독립 시험(test-engineer).

N4(민원: 상담 한 벌·doc_ref 모두 그 문서·정규화·열 변형), 회의록(SLAB 등록만·묶음 키·지문 키), 요약(지문 없는 파일·요약 없는 지문),
RAG(청크 문서 + QA 넷·지문 단위 셈), 민사(원천 파일 정렬 순서 첫 출현 규칙)를 §19.2·§11.6·§4.5 ⑤ 문안에서 따로 계산한 기대값으로 본다.
"""

from __future__ import annotations

import pytest
import v16_data as D
import v16_lib as X


@pytest.fixture(scope="module")
def recipe(tmp_path_factory):
    return X.make_recipe(tmp_path_factory.mktemp("v16rqa") / "recipe")


def _full(recipe, tmp_path_factory, key, files, **kw):
    corpus = X.put(tmp_path_factory.mktemp("v16c_" + key) / "corpus", files)
    return X.ok(X.run_full(recipe, key, corpus, **kw))


# ═══════════════════ 민원 상담 — N4 ═══════════════════
@pytest.fixture(scope="module")
def complaint(recipe, tmp_path_factory):
    return _full(
        recipe,
        tmp_path_factory,
        "aihub_civil_complaint",
        D.build_complaint(recipe),
        pre="files:1,rows:1",
    )


def test_n4_one_consult_document_and_every_instruction_points_to_it(complaint):
    byi = {x["metadata"]["src"]["instruction_id"]: x for x in X.recs(complaint)}
    docs = X.doc_by_id(complaint)
    assert set(byi) == {"c1", "c2", "c3", "c4", "c5", "c6", "c7"}
    assert set(docs) == {"aihub_civil_complaint:Gx:k1", "aihub_civil_complaint:Gz:k3"}, (
        "상담 하나 = 문서 하나(같은 상담의 지시 여럿이 세 파일에 걸쳐 있어도), 본문이 공백인 상담 Gy 는 문서 없음"
    )
    for q in (
        "c1",
        "c2",
        "c3",
        "c4",
        "c5",
    ):  # 같은 상담 Gx:k1 의 지시 다섯 — 분류·요약·질의응답 세 파일에 걸침
        assert byi[q]["doc_ref"]["doc_id"] == "aihub_civil_complaint:Gx:k1", q
        assert byi[q]["prompt"]["context_mode"] == "embedded"
    assert byi["c7"]["doc_ref"]["doc_id"] == "aihub_civil_complaint:Gz:k3"
    assert byi["c6"]["doc_ref"] is None and byi["c6"]["prompt"]["context_mode"] == "none", (
        "본문이 공백인 상담의 지시는 지문 없음"
    )
    assert (
        len({byi[q]["group_id"] for q in ("c1", "c2", "c3", "c4", "c5")}) == 1
        and byi["c7"]["group_id"] != byi["c1"]["group_id"]
    ), "묶음 = 상담"
    assert all(
        d["metadata"]["doc_role"] == "qa_context"
        and d["metadata"]["doc_kind"] == "complaint_consult"
        for d in docs.values()
    )
    tm = X.mt(complaint)
    assert (
        tm["ingest.embedded_context_occurrences"] == 6
        and tm["ingest.embedded_contexts_without_items"] == 0
    ), "지시 여섯이 문서가 있는 지문을 가리킴(Gy 의 공백 본문은 지문 단위가 아님)"


def test_n4_kinds_follow_the_instruction_type_files(complaint):
    byi = {x["metadata"]["src"]["instruction_id"]: x for x in X.recs(complaint)}
    assert {q: byi[q]["kind"] for q in byi} == {
        "c1": "label",
        "c2": "label",
        "c3": "summary",
        "c4": "free",
        "c5": "free",
        "c6": "free",
        "c7": "free",
    }
    assert (
        byi["c1"]["answer"]["labels"][0]["value"] == "교통"
        and byi["c2"]["answer"]["labels"][0]["value"] == "주정차"
        and len(byi["c1"]["answer"]["labels"]) == 1
    )
    assert (
        byi["c3"]["answer"]["text"] == "과태료 문의 요약"
        and byi["c4"]["answer"]["text"] == "금액 안내"
    )
    for q in ("c1", "c2"):  # 분류는 상담 문서가 대상이므로 질문 글이 없어도 제외하지 않음
        assert (
            byi[q]["triage"]["exclude_reason"] is None
            and "prompt_missing" not in byi[q]["triage"]["flags"]
        )
    assert {x["triage"]["exclude_reason"] for x in X.recs(complaint)} == {None}


def test_n4_consult_text_is_normalized_and_original_values_are_counted(complaint):
    d = X.doc_by_id(complaint)["aihub_civil_complaint:Gx:k1"]
    assert d["text"] == "안녕하세요 <NAME> 님\n주차 위반 과태료 문의입니다.\n<NAME> 올림", (
        "`_x000D_` 는 줄바꿈으로, 오타 태그 `<NANE>` 는 `<NAME>` 으로(바른 태그는 그대로)"
    )
    c = X.census_text(complaint.arts["text"])
    assert "NANE" in c and "x000d" in c.lower(), (
        "정규화 전 원래 값이 census 에 셈되어야 함(D2-0078 ⑤)"
    )


def test_n4_three_column_variants_pass_and_no_parse_error(complaint):
    """파일마다 상담 메타 열 집합이 다르다(없음 / +2 / +2 다른 것) — 모두 통과."""
    led = X.ledger(complaint)
    assert (
        led["files_read"] == 3
        and led["records_read"] == 7
        and led["records_excluded"]["parse_error"] == 0
    )
    src = {x["metadata"]["src"]["instruction_id"]: x["metadata"]["src"] for x in X.recs(complaint)}
    assert src["c3"]["consulting_category"] == "교통" and src["c6"]["extra_flag"] is True, (
        "열 변형의 상담 메타가 metadata.src 에 남음"
    )


def test_n8_complaint_sample_takes_every_instruction_type_glob(recipe, tmp_path):
    files = {}
    for i, g in enumerate(X.location(recipe, "aihub_civil_complaint")):
        for n in ("가", "나"):
            files[X.fill(g, f"{i}_{n}")] = [
                D.consult(
                    "Gx",
                    f"k{i}{n}",
                    "상담 본문입니다.",
                    ["분류", "요약", "질의응답"][i],
                    [D.ins(f"i{i}{n}", "지시", "답", cat="분류")],
                )
            ]
    r = X.ok(
        X.run(recipe, "aihub_civil_complaint", X.put(tmp_path / "corpus", files), sample="files:1")
    )
    bg = X.by_glob(r)
    assert len(bg) == 3 and sorted(bg.values()) == [1, 1, 1], (
        "지시 종류 glob 셋마다 파일 하나씩(한 종류만 뽑히지 않음)"
    )
    assert X.ledger(r, "raw")["files_sampled_out"] == 3


# ═══════════════════ 요약·레포트 ═══════════════════
@pytest.fixture(scope="module")
def summary(recipe, tmp_path_factory):
    return _full(
        recipe, tmp_path_factory, "aihub_summary_report", D.build_summary(recipe), pre="files:1"
    )


def test_summary_records_documents_and_context_units(summary):
    recs = X.recs(summary)
    by = {(x["metadata"]["src"]["passage_id"], x["metadata"]["subset"]) for x in recs}
    assert by == {
        ("sp1", "summary1"),
        ("sp1", "summary3"),
        ("sp2", "summary1"),
        ("sp2", "summary2"),
        ("sp3", "summary1"),
        ("sp3", "summary2"),
    }, "비지 않은 요약 필드마다 기록 하나 — 요약이 없는 지문(sp4)은 기록 없음"
    assert all(x["kind"] == "summary" for x in recs)
    docs = X.doc_by_id(summary)
    assert {k: d["text"] for k, d in docs.items()} == {
        "aihub_summary_report:sd1:sp1": "첫째 지문은 예산 집행 보고입니다. 둘째 문장입니다.",
        "aihub_summary_report:sd2:sp2": "둘째 지문은 안전 점검 결과입니다.",
    }
    tm = X.mt(summary)
    assert (
        tm["ingest.embedded_context_occurrences"] == 2
        and tm["ingest.embedded_contexts_without_items"] == 1
    ), "sp4 = 비지 않은 지문인데 요약이 없음 → 문서를 내지 않고 without_items 로 셈"


def test_summary_without_passage_is_instruction_only_and_cannot_be_used_as_is(summary):
    for x in X.recs(summary):
        sp = x["metadata"]["src"]["passage_id"]
        if sp == "sp3":
            assert (
                x["doc_ref"] is None
                and x["prompt"]["context_mode"] == "none"
                and "instruction_only" in x["triage"]["flags"]
            )
        else:
            assert (
                x["doc_ref"]["doc_id"]
                == f"aihub_summary_report:{'sd1' if sp == 'sp1' else 'sd2'}:{sp}"
            )
        usable = x["triage"]["exclude_reason"] is None
        has_input = (
            x["doc_ref"] is not None
            or bool(x["prompt"]["question"])
            or bool(x["prompt"]["instruction"])
        )
        assert not usable or has_input, (
            f"{x['id']}: 제외 표시가 없는데 입력(지문·질문·지시)이 하나도 없음"
        )
    assert sorted(
        x["answer"]["text"] for x in X.recs(summary) if x["metadata"]["src"]["passage_id"] == "sp3"
    ) == ["둘째 요약", "지문 없는 요약"]


# ═══════════════════ 회의록 ═══════════════════
@pytest.fixture(scope="module")
def assembly(recipe, tmp_path_factory):
    return _full(
        recipe, tmp_path_factory, "aihub_assembly", D.build_assembly(recipe), pre="files:1"
    )


def test_assembly_meta_files_are_registered_only_and_lab_files_make_records(assembly):
    recs = X.recs(assembly)
    assert len(recs) == 3 and {x["kind"] for x in recs} == {"free"}, (
        "SLAB(회의 메타) 둘은 기록·문서가 없음, LAB 셋이 기록"
    )
    assert {x["prompt"]["question"] for x in recs} == {
        "예산안의 취지는 무엇입니까",
        "집행 시기는 언제입니까",
        "근거 법령은 무엇입니까",
    }
    assert {x["answer"]["text"] for x in recs} == {
        "취지를 설명드립니다",
        "내년 상반기입니다",
        "관련 법령을 답합니다",
    }
    assert X.mq(assembly)["ingest.qa_by_subset"] == {"qa": 3}, (
        "context_summary·context_learn 하위는 기록을 내지 않음(등록만)"
    )
    raw = X.raw_rows(assembly)
    assert len(raw) == 5, "SLAB 도 raw 목록에는 등록됨"
    assert (
        X.ledger(assembly, "raw")["files_registered"] == 5
        and X.ledger(assembly)["records_read"] == 3
    )


def test_assembly_context_documents_are_keyed_by_conference_and_question_number(assembly):
    docs = X.doc_by_id(assembly)
    assert {k: d["text"] for k, d in docs.items()} == {
        "aihub_assembly:m1:0001": "회의 발언 본문 하나",
        "aihub_assembly:m1:0002": "회의 발언 본문 둘",
    }
    byq = {x["prompt"]["question"]: x for x in X.recs(assembly)}
    assert byq["예산안의 취지는 무엇입니까"]["doc_ref"]["doc_id"] == "aihub_assembly:m1:0001"
    assert (
        byq["근거 법령은 무엇입니까"]["doc_ref"] is None
        and byq["근거 법령은 무엇입니까"]["prompt"]["context_mode"] == "none"
    )
    g1, g2, g3 = (
        byq[q]["group_id"]
        for q in ("예산안의 취지는 무엇입니까", "집행 시기는 언제입니까", "근거 법령은 무엇입니까")
    )
    assert g1 == g2 != g3 and "m1" in g1 and "m2" in g3, "재분할 묶음 키 = 회의 번호"
    assert X.mt(assembly)["ingest.embedded_context_occurrences"] == 2


def test_n8_assembly_sample_takes_each_glob_separately(recipe, tmp_path):
    g1, g2 = X.location(recipe, "aihub_assembly")
    files = {
        X.fill(g1, f"x_000{n}(m{n})"): D.lab(f"m{n}", f"000{n}", "질문", "답", "지문")
        for n in (1, 2, 3)
    }
    files |= {
        X.fill(g2, f"x_000{n}(m{n})"): {
            "id": f"m{n}",
            "conference_number": f"m{n}",
            "date": "2001",
            "speaking_count": 1,
            "token_count": 1,
        }
        for n in (1, 2, 3)
    }
    r = X.ok(X.run(recipe, "aihub_assembly", X.put(tmp_path / "corpus", files), sample="files:1"))
    assert sorted(X.by_glob(r).values()) == [1, 1] and len(X.by_glob(r)) == 2, (
        "LAB 과 SLAB 이 한쪽만 뽑히지 않음"
    )


# ═══════════════════ 민사 ═══════════════════
@pytest.fixture(scope="module")
def civil(recipe, tmp_path_factory):
    return _full(recipe, tmp_path_factory, "aihub_civil", D.build_civil(recipe), pre="files:1")


def test_civil_context_documents_fold_by_key_in_source_file_order(civil):
    """같은 키(J1)에 본문이 둘 — 원천 파일 정렬 순서의 첫 출현이 본 id, 다른 본문은 `:2`. 같은 본문의 질의응답 둘은 한 벌을 가리킴.
    파일 이름 정렬: 심결례_질의응답_4 < 판결문_요약_3 < 판결문_질의응답_1 < 판결문_질의응답_2 (한글 음절 코드순: 요 < 질)."""
    docs = X.doc_by_id(civil)
    assert {k: d["text"] for k, d in docs.items() if k != "aihub_civil:J4"} == {
        "aihub_civil:J1": "전혀 다른 본문이다.",
        "aihub_civil:J1:2": "원고는 청구하였다.\n피고는 다투었다.",
    }
    assert docs["aihub_civil:J4"]["text"] == "심결 본문 한 줄."
    byf = {x["metadata"]["src_item_id"]: x for x in X.recs(civil)}
    assert byf["민사법_판결문_요약_3"]["doc_ref"]["doc_id"] == "aihub_civil:J1"
    assert (
        byf["민사법_판결문_질의응답_1"]["doc_ref"]["doc_id"]
        == byf["민사법_판결문_질의응답_2"]["doc_ref"]["doc_id"]
        == "aihub_civil:J1:2"
    )
    assert (
        X.mt(civil)["ingest.embedded_context_occurrences"] == 4
        and X.mt(civil)["ingest.doc_id_collisions_resolved"] == 1
    )


def test_civil_kinds_and_answers(civil):
    byf = {x["metadata"]["src_item_id"]: x for x in X.recs(civil)}
    assert {k: x["kind"] for k, x in byf.items()} == {
        "민사법_심결례_질의응답_4": "free",
        "민사법_판결문_요약_3": "summary",
        "민사법_판결문_질의응답_1": "free",
        "민사법_판결문_질의응답_2": "free",
    }
    assert (
        byf["민사법_판결문_질의응답_1"]["prompt"]["question"] == "청구 취지는?"
        and byf["민사법_판결문_질의응답_1"]["answer"]["text"] == "손해배상"
    )
    assert (
        byf["민사법_판결문_요약_3"]["answer"]["text"] == "요약문 셋"
        and byf["민사법_판결문_요약_3"]["prompt"]["question"] is None
    )
    assert len({x["group_id"] for x in byf.values() if "J1" in x["doc_ref"]["doc_id"]}) == 1


# ═══════════════════ RAG ═══════════════════
@pytest.fixture(scope="module")
def rag(recipe, tmp_path_factory):
    return _full(recipe, tmp_path_factory, "aihub_rag", D.build_rag(recipe), pre="files:1,rows:1")


def test_rag_chunk_documents_and_four_qa_each(rag):
    docs = X.doc_by_id(rag)
    assert {k: d["text"] for k, d in docs.items()} == {
        "aihub_rag:R1:0": "R1c0 본문입니다",
        "aihub_rag:R1:1": "R1c1 본문입니다",
        "aihub_rag:R2:0": "R2c0 본문입니다",
        "aihub_rag:W1:0": "W1c0 문어체 본문",
    }
    recs = X.recs(rag)
    assert len(recs) == 16 and {x["kind"] for x in recs} == {"free"}
    for x in (
        recs
    ):  # 질문 글의 앞 표지(청크 이름)가 지문 문서의 앞 표지와 같음 = QA 가 자기 청크를 가리킴
        assert x["prompt"]["context_mode"] == "embedded" and x["doc_ref"]["doc_id"] in docs
        assert (
            docs[x["doc_ref"]["doc_id"]]["text"].split()[0]
            == x["prompt"]["question"].split()[0]
            == x["answer"]["text"].split()[0]
        )
    per_doc = {}
    for x in recs:
        per_doc.setdefault(x["doc_ref"]["doc_id"], []).append(x)
    assert {k: len(v) for k, v in per_doc.items()} == {
        "aihub_rag:R1:0": 4,
        "aihub_rag:R1:1": 4,
        "aihub_rag:R2:0": 4,
        "aihub_rag:W1:0": 4,
    }
    assert all(
        d["metadata"]["doc_role"] == "qa_context" and d["metadata"]["doc_kind"] == "rag_chunk"
        for d in docs.values()
    ), "청크는 CPT 말뭉치가 아님(qa_context)"


def test_rag_context_unit_counts_and_provenance(rag):
    tm = X.mt(rag)
    assert tm["ingest.embedded_context_occurrences"] == 4, "QA 가 딸린 청크 넷"
    assert tm["ingest.embedded_contexts_without_items"] == 1, (
        "R1c2 = 비지 않은 청크인데 QA 가 없음 → 문서를 내지 않고 셈. 공백 청크 R1c3 은 지문 단위가 아니므로 세지 않음"
    )
    assert {x["metadata"]["origin_method"] for x in X.recs(rag)} == {"llm_assisted"}
    led = X.ledger(rag)
    assert led["records_read"] == 3 and led["records_emitted"] == 3, (
        "레코드 = 최상위 배열 원소(문서) 셋 — 청크가 아님"
    )
    sub = {x["doc_ref"]["doc_id"].split(":")[1][0]: x["metadata"]["subset"] for x in X.recs(rag)}
    assert sub["R"] != sub["W"] and len(set(sub.values())) == 2, "구어체/문어체 폴더가 하위를 가름"


# ═══════════════════ 요약 하위 판정(D2-0277 (b)) ═══════════════════
def test_summary_both_extractive_fields_filled_is_a_record_parse_error_and_both_empty_is_a_context_without_items(
    recipe, tmp_path_factory
):
    """요약 필드 summary2·summary3 가 **다 차 있으면** 그 파일(레코드)은 parse_error — 원천이 두 하위를 한 파일에 섞은 것. **다 비고 summary1 도 없으면** 요약 기록을 내지 않고 지문을 문항 없는 지문으로 셈."""
    gl = D.g(recipe, "aihub_summary_report")
    files = {
        X.fill(gl, "b-001"): D.report(
            "bd1", "bp1", "정상 지문 하나", "요약 하나", None, "발췌 하나"
        ),
        X.fill(gl, "b-002"): D.report(
            "bd2", "bp2", "정상 지문 둘", "요약 둘", "두 문장 요약", None
        ),
        X.fill(gl, "b-003"): D.report(
            "bd3", "bp3", "둘 다 찬 지문", "요약 셋", "두 문장 요약", "발췌 셋"
        ),
        X.fill(gl, "b-004"): D.report("bd4", "bp4", "요약이 하나도 없는 지문", None, None, None),
    }
    r = _full(recipe, tmp_path_factory, "aihub_summary_report", files, pre="files:1")
    got = {(x["metadata"]["src"]["passage_id"], x["metadata"]["subset"]) for x in X.recs(r)}
    assert got == {
        ("bp1", "summary1"),
        ("bp1", "summary3"),
        ("bp2", "summary1"),
        ("bp2", "summary2"),
    }, "bp3(둘 다 참)·bp4(요약 없음)의 기록은 없음"
    assert set(X.doc_by_id(r)) == {
        "aihub_summary_report:bd1:bp1",
        "aihub_summary_report:bd2:bp2",
    }, "둘 다 찬 파일·요약 없는 지문은 문서도 없음"
    assert X.ledger(r)["records_excluded"]["parse_error"] == 1 and X.ledger(r)["records_read"] == 4
    tm = X.mt(r)
    assert (
        tm["ingest.embedded_context_occurrences"] == 2
        and tm["ingest.embedded_contexts_without_items"] == 1
    ), "bp4 만 문항 없는 지문(bp3 은 parse_error 이지 지문 단위가 아님)"
