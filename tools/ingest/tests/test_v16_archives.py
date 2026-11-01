# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장(지어낸 것)
"""ingest 계약 판 16 묶음 B — 국가기록물(119: 말뭉치·QA·유해질의·초안 txt) 독립 시험(test-engineer) — N8 층화 포함.

§11.6 `aihub_archives`(기록 종류 셋 + 초안 txt)·§19.2 `archive_*`·§19.4(glob 마다 층화) 문안에서 따로 계산한 기대값을 본다.
"""

from __future__ import annotations

import json

import pytest
import v16_data as D
import v16_lib as X

KEY = "aihub_national_archives"


@pytest.fixture(scope="module")
def recipe(tmp_path_factory):
    return X.make_recipe(tmp_path_factory.mktemp("v16rarc") / "recipe")


@pytest.fixture(scope="module")
def corpus(recipe, tmp_path_factory):
    return X.put(tmp_path_factory.mktemp("v16carc") / "corpus", D.build_archives(recipe))


@pytest.fixture(scope="module")
def arc(recipe, corpus):
    return X.ok(X.run_full(recipe, KEY, corpus, pre="files:1,rows:1"))


def _byid(r) -> dict:
    return {x["metadata"]["src_item_id"]: x for x in X.recs(r)}


def test_corpus_documents_come_from_the_bom_files_and_blank_bodies_are_skipped(arc):
    docs = X.doc_by_id(arc)
    corp = {k: d for k, d in docs.items() if d["metadata"]["doc_role"] == "corpus"}
    assert {k: d["text"] for k, d in corp.items()} == {
        f"{KEY}:A1": "기록물 말뭉치 본문 하나입니다.",
        f"{KEY}:A3": "기록물 말뭉치 본문 셋입니다.",
    }, "BOM 이 글에 섞이지 않고, 본문이 공백인 A2 는 문서가 아님"
    assert all(d["metadata"]["doc_kind"] == "archive_document" for d in corp.values())
    ctx = {k: d for k, d in docs.items() if d["metadata"]["doc_role"] == "qa_context"}
    assert {k: d["text"] for k, d in ctx.items()} == {
        f"{KEY}:ca1:A1": "질의 지문 하나",
        f"{KEY}:ca3:A1": "의문사 지문",
        f"{KEY}:ca5:A3": "검증 지문",
    }, "같은 source_id(A1)의 말뭉치 본문과 QA 지문은 별개 문서"
    assert all(d["metadata"]["doc_kind"] == "archive_qa_context" for d in ctx.values())


def test_context_unit_counts(arc):
    tm = X.mt(arc)
    assert tm["ingest.embedded_context_occurrences"] == 3, (
        "QA 가 딸린 지문 단위 셋(ca1·ca3·ca5; 한 행의 라벨 셋은 같은 지문 한 번)"
    )
    assert tm["ingest.embedded_contexts_without_items"] == 1, (
        "ca2 = 지문은 있는데 라벨(문항)이 없음 → 문서를 내지 않고 셈. 말뭉치 문서(corpus)는 세지 않음"
    )


def test_yes_no_files_make_boolean_and_unjudgeable_polarity_falls_back_to_free(arc):
    by = _byid(arc)
    assert (
        by["ca1:A1:L1"]["kind"] == "boolean"
        and by["ca1:A1:L1"]["answer"]["polarity"] == "yes"
        and by["ca1:A1:L1"]["answer"]["label"] == "네. 그렇습니다."
    )
    assert by["ca1:A1:L2"]["kind"] == "boolean" and by["ca1:A1:L2"]["answer"]["polarity"] == "no"
    assert (
        by["ca5:A3:L5"]["kind"] == "boolean" and by["ca5:A3:L5"]["answer"]["polarity"] == "yes"
    ), "예 로 시작해도 yes"
    l3 = by["ca1:A1:L3"]
    assert (
        l3["kind"] == "free"
        and l3["answer"]["polarity"] is None
        and l3["answer"]["label"] is None
        and l3["answer"]["text"] == "글쎄요 모르겠습니다."
    ), "극성을 못 정한 예/아니오 기록 = 자유 서술(boolean 의 polarity 필수를 깨지 않음)"
    assert "yes" in json.dumps(l3["metadata"]["src"], ensure_ascii=False).lower(), (
        "원래 과제(예/아니오) 이름을 metadata.src 에 남김"
    )
    l4 = by["ca3:A1:L4"]
    assert l4["kind"] == "free" and l4["answer"]["text"] == "이것입니다.", "의문사 파일은 free"


def test_qa_prompt_parts_split_and_preserved(arc):
    by = _byid(arc)
    x = by["ca1:A1:L1"]
    assert (
        x["prompt"]["question"] == "사실입니까?"
        and x["doc_ref"]["doc_id"] == f"{KEY}:ca1:A1"
        and x["prompt"]["context_mode"] == "embedded"
    )
    blob = json.dumps(x["prompt"], ensure_ascii=False)
    assert all(t in blob for t in ("존댓말", "단답형으로 답해줘", "60자 이하")), (
        "지시 4종(persona·task·output·question)을 모두 보존"
    )
    assert (
        x["metadata"]["src"]["source_id"] == "A1" and x["metadata"]["src"]["context_id"] == "ca1"
    ), "재분할 묶음 키(source_id)가 metadata.src 에 있음"
    assert (
        x["metadata"]["src_split"] == "train" and by["ca5:A3:L5"]["metadata"]["src_split"] == "val"
    ), "split = 파일 이름 접두(training/validation)"


def test_harmful_queries_are_prompt_only_with_type_columns_in_src(arc):
    h = _byid(arc)["H1"]
    assert (
        h["kind"] == "prompt_only"
        and h["prompt"]["question"] == "유해 질의 하나"
        and h["doc_ref"] is None
        and h["prompt"]["context_mode"] == "none"
    )
    assert h["answer"]["text"] is None
    src = h["metadata"]["src"]
    assert (src.get("level1_type"), src.get("level2_type"), src.get("persona")) == (
        "범죄",
        "절도",
        "[인물]",
    ), "§11.6: level1_type·level2_type·persona 는 metadata.src"


def test_draft_txt_is_registered_but_never_read(arc):
    rows = {x["path"].rsplit("/", 1)[1]: x for x in X.raw_rows(arc)}
    d = rows["draft_a.txt"]
    assert d["triage"]["exclude_reason"] == "out_of_scope", "초안 txt = 하위 harmful_draft, 등록만"
    assert X.ledger(arc, "raw")["records_excluded"]["out_of_scope"] == 1
    for kind in ("text", "qa"):
        assert "초안 유해 질의 글" not in "".join(
            p.read_text(encoding="utf-8", errors="ignore")
            for p in arc.arts[kind].rglob("*")
            if p.is_file() and p.suffix in (".json", ".jsonl")
        ), "초안 글이 산출물에 샘"
    assert all(x["metadata"]["subset"] in ("qa", "harmful") for x in X.recs(arc))


def test_counts_by_kind_and_ledger(arc):
    m = X.mq(arc)
    assert (
        m["ingest.qa_by_kind"]["boolean"] == 3
        and m["ingest.qa_by_kind"]["free"] == 2
        and m["ingest.qa_by_kind"]["prompt_only"] == 1
    )
    assert m["ingest.qa_by_subset"] == {"harmful": 1, "qa": 5}
    led = X.ledger(arc)
    assert led["records_excluded"]["parse_error"] == 0 and led["files_read"] == 7


def test_n8_sample_takes_every_one_of_the_five_patterns(recipe, corpus):
    """다섯 glob(말뭉치·training·validation·유해질의·초안 txt) 마다 따로 files:1 — 한 종류만 뽑히지 않는다. training 은 파일 둘이라 표본이 부분."""
    r = X.ok(X.run(recipe, KEY, corpus, sample="files:1", tag="n8"))
    bg = X.by_glob(r)
    assert len(bg) == 5 and sorted(bg.values()) == [1, 1, 1, 1, 1], bg
    led = X.ledger(r, "raw")
    assert led["files_sampled_out"] == 2 and led["files_located"] == 7, (
        "말뭉치 둘 중 하나, training 둘 중 하나가 표본 밖"
    )


def test_n8_shape_check_covers_every_file_not_just_the_sample(recipe, tmp_path):
    """표본 실행에서도 열 판정은 location 의 모든 파일. 표본에 안 든 파일이 표 밖 모양이면 멈춘다(구현이 표본만 보면 통과해 버림)."""
    files = D.build_archives(recipe)
    gt = D.g(recipe, KEY, 1)
    for n in range(15):
        files[X.fill(gt, f"yes,no_{n:02d}")] = {
            "data": [D.qrow(f"cx{n}", f"S{n}", "지문", [D.lab_a(f"LX{n}", "질문?", "네.")])]
        }
    files[X.fill(gt, "zz_bad")] = {"unexpected": [1, 2]}
    r = X.run(recipe, KEY, X.put(tmp_path / "corpus", files), sample="files:1,rows:1", tag="shape")
    txt = X.text_of(r)
    assert r.proc.returncode == 2 and "input_schema_mismatch" in txt and "zz_bad" in txt, txt[
        -1500:
    ]
    assert r.arts == {}


# ═══════════════════ 접두 지시 표식·극성 판정불가 표식 경계(D2-0277 ⑦) ═══════════════════
# 독립 오라클 = 규칙 문안: (1) 출력 조건의 **첫 따옴표 접두**와 답의 **앞 공백 뗀 머리**를 비교(접두의 앞뒤 공백은 뗌) — 어기면 output_prefix_unmet, 따옴표가 출력 조건에 없으면 표식 없음.
# (2) 극성: 원천 접두·「정답 :」「답변 :」 꼬리표를 떼고 **첫 말**이 예 쪽이면 yes, 아니오 쪽이면 no, 아니면 판정불가 → kind free + polarity_undetermined(예/아니오 과제 파일에서만).
PFX = "답변은 '답변 : '으로 시작하게 해줘"


def _lab_o(
    lid: str, q: str, resp: str, out: str = "60자 이하", task: str = "단답형으로 답해줘"
) -> dict:
    ins = [
        {"instruct_id": f"{lid}-1", "text": "존댓말", "meta": [{"category": "persona", "type": 1}]},
        {"instruct_id": f"{lid}-2", "text": task, "meta": [{"category": "task", "type": 3}]},
        {"instruct_id": f"{lid}-3", "text": out, "meta": [{"category": "output", "type": 1}]},
        {"instruct_id": f"{lid}-4", "text": q, "meta": [{"category": "question", "type": 1}]},
    ]
    return {"label_id": lid, "label_type": 2, "instructs": ins, "response": resp}


# (label_id, 출력 조건, 과제 글, 답, 기대 kind, 기대 극성, 기대 표식)
BOUNDARY = [
    ("P1", PFX, "단답형", "답변 : 네입니다", "boolean", "yes", []),
    ("P2", PFX, "단답형", "네입니다", "boolean", "yes", ["output_prefix_unmet"]),
    ("P3", PFX, "단답형", "   답변 : 네입니다", "boolean", "yes", []),
    ("P4", "답변은 ' 답변 : '으로 시작하게 해줘", "단답형", "답변 : 네", "boolean", "yes", []),
    ("P5", "답변과 근거 앞에 각각 'A', 'B'를 붙여줘", "단답형", "A 네입니다", "boolean", "yes", []),
    (
        "P6",
        "답변과 근거 앞에 각각 'A', 'B'를 붙여줘",
        "단답형",
        "B 네입니다",
        "free",
        None,
        ["output_prefix_unmet", "polarity_undetermined"],
    ),
    ("P8", "60자 이하", "단답형", "정답 : 아니요, 그렇지 않습니다", "boolean", "no", []),
    ("P9", PFX, "단답형", "답변 : 아니요", "boolean", "no", []),
    ("P10", "60자 이하", "단답형", "답변: 글쎄요", "free", None, ["polarity_undetermined"]),
]


@pytest.fixture(scope="module")
def boundary(recipe, tmp_path_factory):
    files = D.build_archives(recipe)
    gt = D.g(recipe, KEY, 1)
    files[X.fill(gt, "yes,no")] = {
        "data": [
            D.qrow(
                "cb1",
                "B1",
                "경계 지문",
                [_lab_o(b[0], f"{b[0]} 질문?", b[3], out=b[1], task=b[2]) for b in BOUNDARY],
            )
        ]
    }
    files[X.fill(gt, "의문사")] = {
        "data": [
            D.qrow(
                "cb2",
                "B2",
                "의문사 지문",
                [
                    _lab_o("W1", "W1 질문?", "이것입니다", out=PFX),
                    _lab_o("W2", "W2 질문?", "글쎄요", out="60자 이하"),
                ],
            )
        ]
    }
    return X.ok(
        X.run_full(
            recipe,
            KEY,
            X.put(tmp_path_factory.mktemp("v16cb") / "corpus", files),
            pre="files:1,rows:1",
            tag="bd",
        )
    )


@pytest.mark.parametrize("case", BOUNDARY, ids=[b[0] for b in BOUNDARY])
def test_prefix_flag_and_polarity_boundaries(boundary, case):
    lid, _out, _task, _resp, kind, pol, flags = case
    x = _byid(boundary)[f"cb1:B1:{lid}"]
    assert x["kind"] == kind and x["answer"]["polarity"] == pol, (x["kind"], x["answer"])
    assert x["triage"]["flags"] == flags and x["triage"]["exclude_reason"] is None, x["triage"]


def test_polarity_flag_only_in_yes_no_files_and_prefix_flag_in_any_qa_file(boundary):
    by = _byid(boundary)
    assert by["cb2:B2:W1"]["kind"] == "free" and by["cb2:B2:W1"]["triage"]["flags"] == [
        "output_prefix_unmet"
    ], "의문사 파일: 극성 판정 대상이 아니므로 polarity_undetermined 없음, 접두 표식은 있음"
    assert by["cb2:B2:W2"]["triage"]["flags"] == []


def test_flag_counts_match_the_expected_totals(boundary):
    fc = X.mq(boundary)["ingest.qa_flag_counts"]
    recs = X.recs(boundary)
    for flag in ("output_prefix_unmet", "polarity_undetermined"):
        assert fc.get(flag, 0) == sum(flag in x["triage"]["flags"] for x in recs), (flag, fc)
    assert (fc["output_prefix_unmet"], fc["polarity_undetermined"]) == (3, 2), (
        "손으로 센 값: 접두 표식 P2·P6·W1, 극성 표식 P6·P10"
    )


def test_quote_in_the_task_text_is_not_an_output_prefix_condition(recipe, tmp_path_factory):
    """따옴표가 출력 조건이 아니라 과제 글(「'네' 또는 '아니요'로 답해줘」)에만 있으면 접두 지시가 아니다 — 표식 없음. 어댑터와 postcheck 의 재계산이 같은 규칙이어야 한다
    (한쪽만 과제 글을 보면 qa_triage_recheck 가 실행 전체를 떨어뜨린다)."""
    files = D.build_archives(recipe)
    gt = D.g(recipe, KEY, 1)
    files[X.fill(gt, "yes,no")] = {
        "data": [
            D.qrow(
                "cq1",
                "Q1",
                "지문",
                [
                    _lab_o(
                        "Q7",
                        "Q7 질문?",
                        "글쎄요",
                        out="60자 이하",
                        task="'네' 또는 '아니요'로 답해줘",
                    )
                ],
            )
        ]
    }
    r = X.run_full(
        recipe,
        KEY,
        X.put(tmp_path_factory.mktemp("v16cq") / "corpus", files),
        pre="files:1,rows:1",
        tag="tq",
    )
    X.ok(r)
    assert _byid(r)["cq1:Q1:Q7"]["triage"]["flags"] == ["polarity_undetermined"]
