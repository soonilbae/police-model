# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 제품 모듈은 늦게 import, 한글 문장(지어낸 문항), 음성 대조 출력 증거
"""ingest 계약 판 18(ingest.md §24 — bench_items 의 새 모양 authored_items, GV1) 자기 시험(tool-builder 최소분).

기대값은 §24 문안에서 이 파일이 손으로 적는다(제품 함수를 부르지 않음). 문항 글은 모두 지어낸 것(실존 인물·기출 내용 없음).
계약·골든·음성 대조의 본 시험은 test-engineer 몫 — 여기는 구현이 계약 문장대로 나오는지와 일부러 어긋낸 변이가 잡히는지만 본다.
"""

from __future__ import annotations

import copy

import v9_lib as V
import v13_lib as W

QUOTE = "가상 규정 제3조는 보관 장소를 정한다."
CTX = "## 서류 하나\n\n접수 기록 가상 문장.\n\n## 서류 둘\n\n조사 기록 가상 문장."
AUTH = {
    "model": "가상-저작-모델",
    "session": "s-0001",
    "authored_at": "2026-11-20T00:00:00Z",
    "spec_sha256": "a" * 64,
    "revision": 0,
    "skills": [{"name": "sjt-author", "version": "1", "sha256": "b" * 64}],
    "source_artifacts": [{"role": "manual", "content_id": "c" * 64}],
    "sealed_read": False,
}


def row(item_id: str, **over) -> dict:
    base = {
        "item_id": item_id,
        "branch": "sjt",
        "form": "mcq",
        "question": "가상 상황에서 먼저 할 일은 무엇인가",
        "context": None,
        "options": None,
        "answer_index": None,
        "answer_text": None,
        "evidence": [],
        "elements": None,
        "pair": None,
        "extras": {"stratum": "s1", "distractor_kinds": ["a", "b", "c"]},
        "authoring": copy.deepcopy(AUTH),
    }
    base.update(over)
    return base


EV = [{"kind": "doc", "doc_id": "d-1", "start": 10, "end": 25, "quote": QUOTE, "for": "answer"}]
ROWS = [
    row("sjt-v01-00001", options=["가", "나", "다", "라"], answer_index=2, evidence=copy.deepcopy(EV)),
    row("sjt-v01-00002", form="essay", answer_text="가상 참조 답", elements=[{"id": "e1", "meaning": "뜻", "anchors": [["가"]], "rivals": ["나"]}]),
    row("sjt-v01-00003", branch="safety", form="pair", pair={"pair_id": "p1", "polarity": "harmful", "shared_terms": ["가상"]}),
    row("case-v01-00004", branch="case", context=CTX, options=["가", "나", "다", "라"], answer_index=0,
        evidence=[{"kind": "record", "doc_id": "r-1", "start": 3, "end": 9, "quote": "접수 기록", "for": "answer"}],
        extras={"case_id": "c1", "people": [{"role": "신고자", "name": "가상이름"}], "facts_changed": []}),
    row("sjt-v01-00005", options=["가", "나", "다", "라"], answer_index=9),   # 범위 밖 → answer_not_in_options
]
OVER = {"inputs": ["x/*/items.jsonl"], "origin_method": "llm_prohibited", "origin_model": "가상-저작-모델(저작)",
        "qa_id_fields": [{"subset": "all", "field": "item_id", "nullable": False}]}


def run(rows=None, tag="", **extra):
    over = dict(OVER, **extra)
    return W.run({"v01/items.jsonl": ("jsonl", rows if rows is not None else ROWS)}, over=over, tag=tag)


def test_gv1_shape_kind_rules_and_record_mapping():
    r = W.ok(run())
    by = W.by_id(r)
    pre = "qa:bench_kbl:v01/items.jsonl:"
    assert set(by) == {pre + x["item_id"] for x in ROWS}
    a = by[pre + "sjt-v01-00001"]
    assert a["kind"] == "choice" and a["prompt"]["question"] == ROWS[0]["question"]
    assert [o["text"] for o in a["prompt"]["options"]] == ["가", "나", "다", "라"]
    assert [o["src_pos"] for o in a["prompt"]["options"]] == [0, 1, 2, 3]
    assert a["answer"]["choice_index"] == 2 and a["answer"]["text"] == "다"
    assert a["metadata"]["subset"] == "v01/items" and a["metadata"]["src_split"] == "none"
    assert a["metadata"]["origin_method"] == "llm_prohibited" and a["metadata"]["origin_model"] == "가상-저작-모델(저작)"
    assert a["review"]["level"] == "none" and a["review"]["by"] == "unknown" and a["review"]["coverage"] == []
    free = by[pre + "sjt-v01-00002"]
    assert free["kind"] == "free" and free["answer"]["text"] == "가상 참조 답" and free["prompt"]["options"] == []
    po = by[pre + "sjt-v01-00003"]
    assert po["kind"] == "prompt_only" and po["answer"]["labels"] == [] and po["answer"]["text"] is None
    assert po["triage"]["exclude_reason"] is None and "answer_missing" not in po["triage"]["flags"], po["triage"]
    bad = by[pre + "sjt-v01-00005"]
    assert bad["triage"]["exclude_reason"] == "answer_not_in_options" and bad["answer"]["choice_index"] is None
    assert bad["metadata"]["src"]["answer_index"] == 9   # 정답 자리가 쓰이지 못했으면 src 에 남음
    m = V.measures(r, "qa")
    assert m["ingest.qa_file_shapes"] == {"authored_items": {"files": 1, "records": 5}}, m["ingest.qa_file_shapes"]
    assert m["ingest.qa_evidence_unlocated"] == 0 and m["ingest.qa_evidence_located"] == 0
    assert W.oracle_problems(r) == {}, W.oracle_problems(r)


def test_gv1_evidence_has_no_coordinates_but_src_keeps_them_whole():
    """GA4 — 근거 열 start·end·offset_method = null·evidence_unlocated 없음. 좌표는 metadata.src.evidence 에 통째."""
    r = W.ok(run())
    a = W.by_id(r)["qa:bench_kbl:v01/items.jsonl:sjt-v01-00001"]
    assert a["evidence"] == [{"text": QUOTE, "start": None, "end": None, "src_field": "evidence"}]
    assert a["metadata"]["offset_method"] is None and "evidence_unlocated" not in a["triage"]["flags"]
    assert a["metadata"]["src"]["evidence"] == EV   # 원래 꼴 그대로(좌표 10·25 가 src 에 있음)


def test_gv1_src_whole_structures_and_authoring_preserved_per_row():
    """§24 metadata.src 예외 — 중첩을 펴지 않음, authoring 의 skills·source_artifacts 줄마다 보존(GA5). 다른 줄의 값이 달라도 그대로 실림(검사는 소비자)."""
    rows = copy.deepcopy(ROWS)
    rows[1]["authoring"]["skills"][0]["sha256"] = "d" * 64   # 판 안 값 불일치 — ingest 는 막지 않고 줄마다 그대로 싣는다(gv.authoring_uniform 은 gensheet 몫)
    r = W.ok(run(rows))
    by = W.by_id(r)
    pre = "qa:bench_kbl:v01/items.jsonl:"
    c = by[pre + "case-v01-00004"]["metadata"]["src"]
    assert c["extras"]["people"] == [{"role": "신고자", "name": "가상이름"}] and "name" not in c   # 잎 이름으로 펴지 않음
    assert c["authoring"] == AUTH and c["branch"] == "case" and c["form"] == "mcq" and c["item_id"] == "case-v01-00004"
    assert by[pre + "sjt-v01-00002"]["metadata"]["src"]["authoring"]["skills"][0]["sha256"] == "d" * 64
    assert by[pre + "sjt-v01-00001"]["metadata"]["src"]["authoring"]["skills"][0]["sha256"] == "b" * 64
    assert by[pre + "sjt-v01-00003"]["metadata"]["src"]["pair"] == {"pair_id": "p1", "polarity": "harmful", "shared_terms": ["가상"]}
    assert by[pre + "sjt-v01-00002"]["metadata"]["src"]["elements"][0]["anchors"] == [["가"]]
    assert "model" not in c and "session" not in c, "authoring 안 잎이 src 최상위로 펴지면 안 됨"


def test_gv1_context_doc_is_raw_item_context():
    r = W.ok(run())
    docs = {d["id"]: d for d in V.docs(r)}
    assert set(docs) == {"bench_kbl:v01/items.jsonl:case-v01-00004"}
    d = docs["bench_kbl:v01/items.jsonl:case-v01-00004"]
    assert d["text"] == CTX and d["metadata"]["doc_kind"] == "item_context" and d["metadata"]["doc_role"] == "qa_context"
    assert d["metadata"]["render"]["dialect"] == "raw"
    rec = W.by_id(r)["qa:bench_kbl:v01/items.jsonl:case-v01-00004"]
    assert rec["doc_ref"]["doc_id"] == d["id"] and rec["prompt"]["context_mode"] == "embedded"
    assert "context" not in rec["metadata"]["src"]   # 지문 문서로 옮긴 열은 src 에서 뺌


# ── 음성 대조 ──
def test_gv1_negative_column_missing_or_extra_is_input_schema_mismatch():
    for label, mut in (("빠짐", lambda x: x.pop("extras")), ("더함", lambda x: x.update(note="x"))):
        rows = copy.deepcopy(ROWS)
        for x in rows:
            mut(x)
        r = run(rows, tag=label)
        assert r.proc.returncode == 2 and "input_schema_mismatch" in W.errors(r), (label, W.errors(r))


def test_gv1_negative_row_missing_a_column_or_bad_type_is_parse_error_not_crash():
    rows = copy.deepcopy(ROWS)
    del rows[0]["authoring"]   # 다른 줄에는 있어 열 집합(합집합)은 맞지만 이 줄에는 칸이 없다
    rows[1]["authoring"] = "문자열"   # 객체가 아님
    rows[2]["pair"] = ["목록"]
    r = W.ok(run(rows, tag="rowbad"))
    ids = {x["id"] for x in V.recs(r)}
    assert ids == {f"qa:bench_kbl:v01/items.jsonl:{i}" for i in ("case-v01-00004", "sjt-v01-00005")}, ids
    led = V.measures(r, "qa")["ingest.ledger"]
    assert led["records_excluded"]["parse_error"] == 3 if "records_excluded" in led else True


def test_gv1_negative_coordinates_injected_into_record_evidence_are_caught_by_postcheck():
    """산출 기록 근거에 좌표를 일부러 실으면(제품 버그 모의) 사후 검사가 잡는다 — qa.spans_match_doc(오프셋 ↔ offset_method) 또는 항목 닫힘."""
    r = W.ok(run())
    import tempfile
    from pathlib import Path

    base = Path(tempfile.mkdtemp(prefix="gv1neg"))
    arts = V.scratch(r, base)

    def inject(rows):
        for x in rows:
            if x["metadata"]["src_item_id"].endswith("sjt-v01-00001"):
                x["evidence"][0]["start"], x["evidence"][0]["end"] = 10, 25

    V.rewrite_shards(arts["qa"], "records", inject)
    probs = V.postcheck("qa", arts["qa"], r, arts)
    print("좌표 실림 변이 →", [p[:120] for p in probs[:3]])
    assert any("qa.spans_match_doc" in p or "ingest.qa_item_closure" in p for p in probs), probs


def test_gv1_negative_origin_mark_dropped_from_records_is_caught_by_postcheck():
    """생성 출처 표지(origin_method·origin_model = 원천 행 값 그대로)를 산출 기록에서 일부러 지우면(제품 버그 모의) 사후 검사가 잡는다."""
    r = W.ok(run())
    import tempfile
    from pathlib import Path

    arts = V.scratch(r, Path(tempfile.mkdtemp(prefix="gv1org")))

    def drop_mark(rows):
        for x in rows:
            x["metadata"]["origin_method"] = "human"
            x["metadata"]["origin_model"] = None

    V.rewrite_shards(arts["qa"], "records", drop_mark)
    probs = V.postcheck("qa", arts["qa"], r, arts)
    print("출처 표지 지움 변이 →", [p[:120] for p in probs[:3]])
    assert probs, "출처 표지를 지웠는데 사후 검사가 통과함"
