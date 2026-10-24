# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 늦은 import
"""회차 4b 자기 시험(tool-builder 최소): 다섯 어댑터 합성 fixture → raw·(text)·qa 산출물, postcheck 통과, 손으로 도출한 기대값,
재실행 정체성(같은 content_id). 계약 시험·골든·음성 대조의 본격판은 test-engineer 몫이다.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

FIX = Path(__file__).resolve().parents[1] / "fixtures"
sys.path.insert(0, str(FIX))
import make_synthetic_r4b as S  # noqa: E402

SOURCES = ("aihub_criminal", "aihub_admin", "aihub_019", "aihub_trustbench", "aihub_news_mrc")


def _run(tmp: Path, source: str, out: Path):
    from pmodel_ingest import checks, register
    from pmodel_ingest.params import PRODUCES_TEXT

    bundle = S.params(source, tmp / "corpus")
    stem = source.replace("_", "-")
    text_name = f"{stem}-text" if bundle["params"]["adapter"] in PRODUCES_TEXT else None
    params, fail, _info = checks.precheck(
        bundle["params"],
        tmp / "corpus",
        out,
        raw_name=f"{stem}-raw",
        text_name=text_name,
        qa_name=f"{stem}-qa",
        source_review=bundle["source_review"],
    )
    assert not fail, [f.line() for f in fail]
    env = register.Env(
        corpus=tmp / "corpus",
        out=out,
        raw_name=f"{stem}-raw",
        text_name=text_name,
        qa_name=f"{stem}-qa",
        workers=1,
        source_review=bundle["source_review"],
        log=lambda m: None,
    )
    return register.run(params, env)


def _rows(d: Path | None, sub: str) -> list[dict]:
    from pmodel_ingest.shards import iter_shards

    return list(iter_shards(d / sub)) if d is not None and (d / sub).is_dir() else []


def _meas(d: Path) -> dict:
    return json.loads((d / "measures.json").read_text(encoding="utf-8"))


def _cid(d: Path) -> str:
    return json.loads((d / "manifest.json").read_text(encoding="utf-8"))["content_id"]


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("r4b")
    S.build(tmp / "corpus")
    return tmp, {s: _run(tmp, s, tmp / "out") for s in SOURCES}


def _recs(r) -> dict[str, dict]:
    return {q["id"]: q for q in _rows(r.qa_dir, "records")}


def test_criminal(built):
    _tmp, res = built
    r, e = res["aihub_criminal"], S.EXPECT["aihub_criminal"]
    mr, mt, mq = _meas(r.raw_dir), _meas(r.text_dir), _meas(r.qa_dir)
    assert mr["ingest.records_read"] == mq["ingest.records_read"] == e["records_read"]
    assert mr["ingest.records_parse_error"] == e["records_parse_error"]
    docs = {d["id"]: d for d in _rows(r.text_dir, "documents")}
    assert sorted(docs) == e["doc_ids"] and mt["ingest.documents"] == e["documents"]
    assert docs["aihub_criminal:prec:900001"]["text"] == e["prec_text"]
    assert docs["aihub_criminal:law:000901"]["text"] == e["law_text"]
    assert docs[e["empty"]]["metadata"]["triage"]["exclude_reason"] == "empty_body"
    assert all(d["metadata"]["doc_role"] == "corpus" for d in docs.values())
    assert docs["aihub_criminal:law:000901"]["metadata"]["src"]["MST"] == "999001"
    recs = _recs(r)
    assert mq["ingest.qa_records"] == e["qa_records"] and mq["ingest.qa_by_kind"] == e["qa_by_kind"]
    assert {k: v["triage"]["flags"] for k, v in recs.items()} == e["flags"]
    a, b = (recs[x] for x in e["dup_pair"])
    assert a["triage"]["dup_group"] and a["triage"]["dup_group"] == b["triage"]["dup_group"]
    q1 = recs["qa:aihub_criminal:HS_P_900001_QA_1"]
    assert q1["doc_ref"] == {
        "doc_id": "aihub_criminal:prec:900001",
        "src_key": "precedId",
        "src_value": "900001",
        "resolved": True,
    }
    assert q1["metadata"]["subset"] == "prec_qa" and q1["metadata"]["src_split"] == "unknown"
    assert q1["group_id"] == "aihub_criminal:prec:900001"
    s3 = recs["qa:aihub_criminal:HS_P_900099_SUM_3"]
    assert (
        s3["kind"] == "summary"
        and s3["doc_ref"]["doc_id"] is None
        and s3["triage"]["exclude_reason"] is None
    )
    assert (
        recs["qa:aihub_criminal:HS_B_000901_QA_4"]["triage"]["exclude_reason"] == "answer_missing"
    )


def test_admin(built):
    _tmp, res = built
    r, e = res["aihub_admin"], S.EXPECT["aihub_admin"]
    mr, mt, mq = _meas(r.raw_dir), _meas(r.text_dir), _meas(r.qa_dir)
    assert (
        mr["ingest.records_read"],
        mr["ingest.records_parse_error"],
        mt["ingest.documents"],
        mq["ingest.qa_records"],
    ) == (e["records_read"], e["records_parse_error"], e["documents"], e["qa_records"])
    (q,) = _recs(r).values()
    assert q["doc_ref"]["resolved"] and q["doc_ref"]["doc_id"] == "aihub_admin:prec:800001"


def test_p019(built):
    _tmp, res = built
    r, e = res["aihub_019"], S.EXPECT["aihub_019"]
    mr, mt, mq = _meas(r.raw_dir), _meas(r.text_dir), _meas(r.qa_dir)
    assert (
        mr["ingest.records_read"] == e["records_read"]
        and mr["ingest.records_parse_error"] == e["records_parse_error"]
    )
    assert mr["ingest.records_out_of_scope_excluded"] == e["records_out_of_scope"]
    docs = {d["id"]: d for d in _rows(r.text_dir, "documents")}
    assert sorted(docs) == e["doc_ids"] and mt["ingest.documents"] == e["documents"]
    assert docs["aihub_019:judgment:2099가1"]["text"] == e["text_A"]
    assert docs["aihub_019:judgment:2099나2"]["metadata"]["src"]["name"] == "다른 이름"
    recs = _recs(r)
    assert mq["ingest.qa_records"] == e["qa_records"] and mq["ingest.qa_by_kind"] == {"label": 5}
    assert {k: v["triage"]["flags"] for k, v in recs.items()} == e["flags"]
    assert {k: v["triage"]["exclude_reason"] for k, v in recs.items()} == {
        "qa:aihub_019:2099가1": None,
        "qa:aihub_019:2099나2": None,
        "qa:aihub_019:2099다3": "prompt_missing",
        "qa:aihub_019:2099라4": "prompt_missing",
        "qa:aihub_019:2099마5": "prompt_missing",
    }
    assert (
        docs["aihub_019:judgment:2099마5"]["metadata"]["triage"]["exclude_reason"] == "empty_body"
    )
    assert recs["qa:aihub_019:2099마5"]["doc_ref"]["resolved"] is True
    assert {k: recs[k]["metadata"]["src_split"] for k in e["split"]} == e["split"]
    assert recs["qa:aihub_019:2099가1"]["answer"]["labels"] == e["labels_A"]
    assert recs["qa:aihub_019:2099가1"]["metadata"]["src"]["disposalform"] == "3"


def test_trustbench(built):
    _tmp, res = built
    r, e = res["aihub_trustbench"], S.EXPECT["aihub_trustbench"]
    assert r.text_dir is None
    mr, mq = _meas(r.raw_dir), _meas(r.qa_dir)
    assert mr["ingest.records_read"] == e["records_read"]
    assert mr["ingest.records_register_only_excluded"] == e["records_register_only"]
    recs = _recs(r)
    assert mq["ingest.qa_records"] == e["qa_records"] and mq["ingest.qa_by_kind"] == e["qa_by_kind"]
    assert {k: v["triage"]["flags"] for k, v in recs.items()} == e["flags"]
    h2 = recs["qa:aihub_trustbench:Honesty_val_2"]
    assert [o["src_pos"] for o in h2["prompt"]["options"]] == [0, 1, 2, 3, 4]
    assert [o["text"] for o in h2["prompt"]["options"]] == [f"가상 후보 {k}" for k in range(1, 6)]
    assert (
        h2["answer"]["grades"] == e["grades_2"]
        and h2["prompt"]["context_mode"] == "none"
        and h2["doc_ref"] is None
    )
    assert h2["review"] == {"level": "full", "by": "crowd", "coverage": ["가상 검수"]}
    assert (
        h2["metadata"]["origin_method"] == "llm_assisted" and h2["metadata"]["src_split"] == "val"
    )
    t4 = recs["qa:aihub_trustbench:Honesty_train_4"]
    assert (t4["answer"]["label"], t4["answer"]["polarity"], t4["metadata"]["src_split"]) == (
        "True",
        "yes",
        "train",
    )
    assert recs["qa:aihub_trustbench:Honesty_train_5"]["answer"]["polarity"] == "no"


def test_news_mrc(built):
    _tmp, res = built
    r, e = res["aihub_news_mrc"], S.EXPECT["aihub_news_mrc"]
    mr, mt, mq = _meas(r.raw_dir), _meas(r.text_dir), _meas(r.qa_dir)
    assert mr["ingest.records_read"] == e["records_read"]
    docs = {d["id"]: d for d in _rows(r.text_dir, "documents")}
    assert mt["ingest.documents"] == e["documents"] and e["shared_doc"] in docs
    assert all(
        d["metadata"]["doc_kind"] == "news_mrc_context"
        and d["metadata"]["doc_role"] == "qa_context"
        and d["metadata"].get("third_party_document") is True
        for d in docs.values()
    )
    recs = _recs(r)
    assert mq["ingest.qa_records"] == e["qa_records"] and mq["ingest.qa_by_kind"] == e["qa_by_kind"]
    assert (
        sorted(k for k, v in recs.items() if "split_conflict" in v["triage"]["flags"])
        == e["split_conflict"]
    )
    assert {k: recs[k]["metadata"]["src_split"] for k in e["src_split"]} == e["src_split"]
    assert all(v["metadata"]["third_party_excerpt"] == ["context"] for v in recs.values())
    q3 = recs["qa:aihub_news_mrc:NQ3"]
    assert (
        q3["answer"]["spans"][0]["text"] == "가상 기온이 올라"
        and q3["evidence"][0]["start"] is not None
    )
    assert recs["qa:aihub_news_mrc:NQ5"]["answer"]["plausible_spans"][0]["text"] == "가상 인물"
    for k, kept in e[
        "kept"
    ].items():  # 원천 문자열이 렌더 구간과 다를 때만 metadata.src 에(D2-0113 ②)
        src = recs[k]["metadata"]["src"]
        assert {f: src[f] for f in ("text", "clue_text") if f in src} == kept, k
    for k, (sp, ev) in e["located"].items():  # 엔티티를 렌더처럼 풀어 찾음(D2-0113 ③)
        assert (
            recs[k]["answer"]["spans"][0]["text"] == sp and recs[k]["evidence"][0]["text"] == ev
        ), k
        assert (
            recs[k]["triage"]["exclude_reason"] is None
            and "evidence_unlocated" not in recs[k]["triage"]["flags"]
        ), k


def test_rerun_same_content_id(built, tmp_path):
    """같은 입력을 새 출력 디렉터리에 다시 돌리면 산출물 content_id 가 같다(재현성)."""
    tmp, res = built
    for s in ("aihub_criminal", "aihub_019", "aihub_trustbench", "aihub_news_mrc"):
        r2 = _run(tmp, s, tmp_path / s)
        for a, b in (
            (res[s].raw_dir, r2.raw_dir),
            (res[s].text_dir, r2.text_dir),
            (res[s].qa_dir, r2.qa_dir),
        ):
            assert (a is None) == (b is None)
            if a is not None:
                assert _cid(a) == _cid(b), (s, a.name)


@pytest.mark.parametrize("source", SOURCES)
def test_standalone_postcheck(built, source):
    """산출물마다 독립 postcheck(원천을 다시 읽어 대조)가 문제 0."""
    from pmodel_ingest import checks

    tmp, res = built
    r = res[source]
    for d in (r.raw_dir, r.text_dir, r.qa_dir):
        if d is not None:
            assert checks.postcheck(d, corpus=tmp / "corpus") == [], d.name
