# SPDX-License-Identifier: Apache-2.0
"""§32·§33의 두 차 생성과 마지막 처분을 합성 기록 다섯 개로 검증한다."""

import json
import shutil

import pytest
import self_fx as fx
from pmodel_respgen import _frame as frame
from pmodel_respgen import selfchecks

DIRECT = "mrc_boolean:qa:fx:1"
RETRY = "mrc_boolean:fault-no_line"
KEEP = "mrc_boolean:fault-wrong"
FREE = "open_qa:qa:1"
DIALOG = "dialog:qa:1"
ROUTES = {
    DIRECT: ("teacher_correct", "srj-prompt-1", None, "answer_line"),
    RETRY: ("rewritten_with_answer", "srw-prompt-2", None, "answer_line"),
    FREE: ("facts_rewrite", "srw-prompt-2", "srw-facts-1", "free"),
}


@pytest.fixture
def world(tmp_path):
    rows = {r["id"]: r for r in fx.mixed_records() if r["id"] in {*ROUTES, KEEP, DIALOG}}
    out = tmp_path / "out"
    params = fx.srw_world(out, records=list(rows.values()))
    return out, params, rows


def generate(world, path, mode, faults):
    out, params, _ = world
    params = dict(params, mode=mode)
    if mode == "rejection":
        del params["facts_keep_min"]
        del params["evidence"]
    code, status, log = fx.run("selfrw", params, out, path, env=fx.faults_env(extra=faults))
    assert code == 0, (status, log)
    rows = frame.iter_shards(out / status["selfrw"] / "records")
    return {r["id"]: r for r in rows}, out / status["srw_report"]


FAULTS = {DIRECT: "answer=예", RETRY: "first:no_line", KEEP: "wrong"}


def test_routes_and_bytes(world, tmp_path):
    _, _, inputs = world
    old, _ = generate(world, tmp_path / "old", "rejection", {DIRECT: "answer=예", RETRY: "no_line", KEEP: "wrong"})
    rows, report = generate(world, tmp_path / "new", "rejection_rewrite", FAULTS)
    assert rows.keys() == inputs.keys()
    accepted = {rid for rid, row in old.items() if row["meta"]["selfrw"]["applied"]}
    assert accepted == {DIRECT}
    assert rows[DIRECT]["messages"] == old[DIRECT]["messages"]
    for rid, expected in ROUTES.items():
        meta = rows[rid]["meta"]["selfrw"]
        assert meta["rule_ref"] == "srjr-1"
        assert tuple(meta[k] for k in ("route", "prompt_ref", "facts_ref", "kind")) == expected
    assert rows[RETRY]["messages"][-1]["content"].splitlines()[-1].encode() == "답: 예".encode()
    for rid in (KEEP, DIALOG):
        assert rows[rid]["messages"] == inputs[rid]["messages"]
    assert rows[KEEP]["meta"]["selfrw"] == {
        "applied": False, "reason": "answer_mismatch", "first_reason": old[KEEP]["meta"]["selfrw"]["reason"],
    }
    doc = json.loads((report / "report.json").read_text())
    assert doc["fill"]["routes"] == {
        "teacher_correct": 1, "rewritten_with_answer": 1, "facts_rewrite": 1,
        "kept_original": 2, "dropped": 0,
    }
    assert doc["rationale"]["answer_line"]["n"] == 3
    assert doc["rationale"]["free"]["n"] == 1


def test_postcheck_recounts_routes(world, tmp_path, monkeypatch):
    out, _, _ = world
    _, report = generate(world, tmp_path / "new", "rejection_rewrite", FAULTS)
    assert selfchecks.srw_report_postcheck(report, out) == []
    damaged = shutil.copytree(report, tmp_path / "_tmp-report")
    for filename, key in (("report.json", "fill"), ("measures.json", "respgen.selfrw.fill")):
        path = damaged / filename
        doc = json.loads(path.read_text())
        routes = doc[key]["routes"]
        routes["teacher_correct"] -= 1
        routes["rewritten_with_answer"] += 1
        path.write_text(json.dumps(doc))

    def check():
        issues = {issue.item for issue in selfchecks.srw_report_postcheck(damaged, out)}
        assert "report.ledger_matches_records" in issues, issues

    check()
    monkeypatch.setattr(selfchecks, "srw_report_postcheck", lambda *_: [])
    with pytest.raises(AssertionError, match="report.ledger_matches_records"):
        check()
