# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 늦은 import, 음성 대조 출력 증거
"""회차 3 자기 시험(tool-builder 최소): p115·mrc016 합성 fixture → raw·text·qa 세 산출물, postcheck 통과, 손으로 도출한 기대값.

계약 시험·골든·음성 대조의 본격판은 test-engineer 몫이다. 여기서는 배선과 핵심 수치, 재실행 정체성(같은 content_id)만 본다.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

FIX = Path(__file__).resolve().parents[1] / "fixtures"
sys.path.insert(0, str(FIX))
import make_synthetic_qa as SQ  # noqa: E402


def _run(tmp: Path, adapter: str, out: Path):
    from pmodel_ingest import checks, register

    bundle = SQ.params(adapter)
    stem = bundle["params"]["source"].replace("_", "-")
    params, fail, _info = checks.precheck(
        bundle["params"],
        tmp / "corpus",
        out,
        raw_name=f"{stem}-raw",
        text_name=f"{stem}-text",
        qa_name=f"{stem}-qa",
        source_review=bundle["source_review"],
    )
    assert not fail, [f.line() for f in fail]
    env = register.Env(
        corpus=tmp / "corpus",
        out=out,
        raw_name=f"{stem}-raw",
        text_name=f"{stem}-text",
        qa_name=f"{stem}-qa",
        workers=1,
        source_review=bundle["source_review"],
        log=lambda m: None,
    )
    return register.run(params, env)


def _rows(d: Path, sub: str) -> list[dict]:
    from pmodel_ingest.shards import iter_shards

    return list(iter_shards(d / sub)) if (d / sub).is_dir() else []


def _meas(d: Path) -> dict:
    return json.loads((d / "measures.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("qa")
    SQ.build(tmp / "corpus")
    return tmp, {a: _run(tmp, a, tmp / "out") for a in ("p115", "mrc016")}


def test_p115(built):
    _tmp, res = built
    r = res["p115"]
    e = SQ.EXPECT["p115"]
    mq, mt, mr = _meas(r.qa_dir), _meas(r.text_dir), _meas(r.raw_dir)
    assert (
        mr["ingest.records_read"]
        == mt["ingest.records_read"]
        == mq["ingest.records_read"]
        == e["records_read"]
    )
    assert mr["ingest.records_parse_error"] == e["records_parse_error"]
    assert (
        mq["ingest.qa_records"] == e["qa_records"]
        and mq["ingest.qa_records_without_output"] == e["qa_records_without_output"]
    )
    assert mq["ingest.qa_by_kind"] == e["qa_by_kind"]
    assert (
        mq["ingest.qa_doc_ref_resolved"] == e["doc_ref_resolved"]
        and mq["ingest.qa_doc_ref_unresolved"] == e["doc_ref_unresolved"]
    )
    docs = {d["id"]: d for d in _rows(r.text_dir, "documents")}
    assert set(docs) == {e["prec_doc"], e["adjud_doc"]} and mt["ingest.documents_by_role"] == {
        "corpus": 2,
        "qa_context": 0,
    }
    assert all(d["metadata"]["doc_role"] == "corpus" for d in docs.values())
    prec = docs[e["prec_doc"]]["text"]
    assert (
        "## 판시사항\n\n[1]" in prec
        and "【판시사항】" not in prec
        and "### 주문" in prec
        and "이름없음" not in prec
    )
    recs = {q["id"]: q for q in _rows(r.qa_dir, "records")}
    assert list(recs) == e["ids"]
    assert recs["qa:aihub_115:2099가1:1"]["triage"]["flags"] == e["flags_A1"]
    assert recs["qa:aihub_115:2099-0002:1"]["triage"]["flags"] == e["flags_B1"]
    assert recs["qa:aihub_115:2099-0002:1"]["triage"]["exclude_reason"] == "answer_missing"
    for k, v in e["polarity"].items():
        assert recs[k]["answer"]["polarity"] == v
    ev = recs["qa:aihub_115:2099가1:1"]["evidence"][0]
    assert (
        prec[ev["start"] : ev["end"]] == SQ.SUMM
        and recs["qa:aihub_115:2099가1:1"]["metadata"]["offset_method"] == "searched"
    )
    assert (
        recs["qa:aihub_115:QA_99001"]["doc_ref"] is None
        and recs["qa:aihub_115:QA_99001"]["metadata"]["src_split"] == "none"
    )


def test_mrc016(built):
    _tmp, res = built
    r = res["mrc016"]
    e = SQ.EXPECT["mrc016"]
    mq, mt = _meas(r.qa_dir), _meas(r.text_dir)
    assert (
        mq["ingest.records_read"] == e["records_read"]
        and mq["ingest.records_parse_error"] == e["records_parse_error"]
    )
    assert (
        mt["ingest.documents"] == e["documents"]
        and mt["ingest.embedded_context_occurrences"] == e["embedded"]
    )
    assert mt["ingest.documents_by_role"] == {"corpus": 0, "qa_context": e["documents"]}
    assert mq["ingest.qa_records"] == e["qa_records"] and mq["ingest.qa_by_kind"] == e["qa_by_kind"]
    assert mq["ingest.qa_split_conflict_docs"] == e["split_conflict_docs"]
    assert mq["ingest.qa_records_without_output"] == e["qa_records_without_output"]
    docs = {d["id"]: d for d in _rows(r.text_dir, "documents")}
    assert all(d["metadata"]["doc_role"] == "qa_context" for d in docs.values())
    # 표 칸 참조를 원천 글자 그대로(`;` 를 더하지 않음), 허용 목록 밖 꺾쇠는 칸 안 본문 글자로(렌더 판 3)
    assert "| R&D투자 | 열 개 <IEKC :가상 꺾쇠> |" in docs["aihub_mrc016:D2:C2"]["text"]
    recs = {q["id"]: q for q in _rows(r.qa_dir, "records")}
    conflict = sorted(k for k, q in recs.items() if "split_conflict" in q["triage"]["flags"])
    assert conflict == e["split_conflict_ids"]
    assert (
        sorted(
            k for k, q in recs.items() if q["triage"]["exclude_reason"] == "span_relocate_failed"
        )
        == e["relocate_failed"]
    )
    assert (
        sorted(
            k for k, q in recs.items() if q["triage"]["exclude_reason"] == "answer_not_in_options"
        )
        == e["not_in_options"]
    )
    for k, want in e["span_text"].items():
        sp = recs[k]["answer"]["spans"][0]
        assert (
            sp["text"]
            == want
            == docs[recs[k]["doc_ref"]["doc_id"]]["text"][sp["start"] : sp["end"]]
        )
    # 계약 판 7 ⑬: 공백 접기 대조 — span.text 는 렌더 구간 글자(줄바꿈 그대로), 원천 답 글자는 answer.text 에
    q2 = recs["qa:aihub_mrc016:Q2"]
    sp = q2["answer"]["spans"][0]
    assert (
        sp["text"] == docs[q2["doc_ref"]["doc_id"]]["text"][sp["start"] : sp["end"]]
        and " ".join(sp["text"].split()) == "개최 가상 구청"
    )
    assert q2["answer"]["text"] == "개최\n가상 구청" and q2["metadata"]["offset_method"] in (
        "mapped",
        "searched",
    )
    for k, want in e["plausible"].items():
        q = recs[k]
        assert (
            q["kind"] == "unanswerable"
            and q["answer"]["spans"] == []
            and q["answer"]["plausible_spans"][0]["text"] == want
        )
        assert q["triage"]["exclude_reason"] is None
    assert recs["qa:aihub_mrc016:Q4"]["doc_ref"]["doc_id"] == e["shared_doc"]
    assert recs["qa:aihub_mrc016:Q6"]["answer"]["choice_index"] == 0
    assert [o["src_pos"] for o in recs["qa:aihub_mrc016:Q6"]["prompt"]["options"]] == [0, 1, 2, 3]
    assert (
        mq["ingest.qa_source_offset_invalid"] >= 2
    )  # Q6 clue_start·Q9 answer_start 를 일부러 틀리게 둠 → searched 로 옮김
    assert mq["ingest.qa_answer_position_hist"] == {"choice": {"0": 1}}


def test_rerun_same_content_and_pointer_hit(built, tmp_path):
    """두 번째 실행 = 같은 content_id(재사용 — 키 포인터 적중), 다른 출력 루트에서 새로 만들어도 같은 content_id(결정성)."""
    from pmodel_ingest._vendor import manifest as M

    tmp, res = built
    for a in ("p115", "mrc016"):
        again = _run(tmp, a, tmp / "out")
        assert again.cached == {"raw": True, "text": True, "qa": True}
        fresh = _run(tmp, a, tmp_path / f"out_{a}")
        for k in ("raw_dir", "text_dir", "qa_dir"):
            assert (
                M.read_manifest(getattr(fresh, k))["content_id"]
                == M.read_manifest(getattr(res[a], k))["content_id"]
            )
        assert any((tmp / "out" / "_index" / "by-key").iterdir())


def test_negative_offset_recheck_catches_moved_span(built):
    """음성 대조: 같은 글자를 다른 자리로 옮긴 스팬은 spans_match_doc 는 통과해도 qa_offset_recheck 가 잡는다."""
    from pmodel_ingest import qachecks

    tmp, res = built
    r = res["mrc016"]
    recs = _rows(r.qa_dir, "records")
    docs = {d["id"]: d for d in _rows(r.text_dir, "documents")}
    q = next(x for x in recs if x["id"] == "qa:aihub_mrc016:Q1")
    text = docs[q["doc_ref"]["doc_id"]]["text"]
    sp = q["answer"]["spans"][0]
    other = text.find(sp["text"], sp["end"])
    if other == -1:  # 다른 자리가 없으면 제목 줄의 같은 글자로
        other = text.find(sp["text"])
    assert other != sp["start"]
    q["answer"]["spans"] = [{"start": other, "end": other + len(sp["text"]), "text": sp["text"]}]
    from pmodel_ingest.params import RegisterParams

    params = RegisterParams.model_validate(SQ.params("mrc016")["params"])
    raw = {x["id"]: x for x in _rows(r.raw_dir, "index")}
    census = qachecks.source_census(params, tmp / "corpus", raw)
    hits: list[str] = []
    qachecks._offset_recheck(params, docs, [q], census, lambda n, m: hits.append(n))
    print("음성 대조(옮긴 스팬):", hits)
    assert "ingest.qa_offset_recheck" in hits


def test_dev_qa_enums_match_types():
    """qa.py 의 닫힌 목록·kind_shape 사본 = types.toml [types.qa_jsonl](개발 시험 — 정본은 types.toml)."""
    import tomllib

    from pmodel_ingest import qa as Q
    from pmodel_ingest import qachecks

    types = (
        Path(__file__).resolve().parents[4] / "packages/pmodel-core/src/pmodel_core/spec/types.toml"
    )
    t = tomllib.loads(types.read_text(encoding="utf-8"))["types"]["qa_jsonl"]
    en = t["enums"]
    assert list(Q.KINDS) == en["kind"] and list(Q.CONTEXT_MODES) == en["context_mode"]
    assert set(Q.SPLITS) == set(en["src_split"]) and set(Q.QA_FLAGS) == set(en["triage_flags"])
    assert set(Q.EXCLUDE_ORDER) == set(en["exclude_reason"])
    assert {k: list(v) for k, v in Q.KIND_SHAPE.items()} == t["kind_shape"]
    assert qachecks.ENUMS["origin_method"] == set(en["origin_method"])
    assert qachecks.ENUMS["polarity"] - {None} == set(en["polarity"])
