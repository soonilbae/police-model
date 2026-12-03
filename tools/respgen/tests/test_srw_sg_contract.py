# SPDX-License-Identifier: Apache-2.0
"""respgen §21·§22와 D2-0933의 합성 입력 독립 시험."""

import hashlib
import json
import shutil
import tomllib
from pathlib import Path

import compat_golden
import pytest
import self_fx
from pmodel_respgen import _frame, checks

ROOT = Path(__file__).resolve().parents[3]


def test_closed_reasons():
    types = tomllib.loads(
        (ROOT / "packages/pmodel-core/src/pmodel_core/spec/types.toml").read_text()
    )["types"]
    for command, expected in {
        "selfgen": "prompt_too_long think_leak too_long empty",
        "selfrw": "multi_turn not_answer_record prompt_too_long think_leak too_long empty no_answer_line answer_mismatch facts_lost cites_hidden_context lang seq_over",
    }.items():
        assert types[f"{command}_report"]["enums"][f"{command}_drop_reason"] == expected.split()


def test_rewrite_v2_golden(tmp_path):
    # 생성기는 compat_golden.golden, 기대값은 391e27d 부모의 가짜 엔진 실측값.
    expected = GOLDEN
    assert compat_golden.golden(self_fx.TOOL_SRC, tmp_path) == expected


def execute(command, tmp_path, params, **kwargs):
    out = tmp_path / "out"
    code, status, log = self_fx.run(command, params, out, tmp_path / "run", **kwargs)
    assert code == 0, log
    artifact = out / status[command]
    return artifact, list(_frame.iter_shards(artifact / "records"))


def test_selfgen_selected_prompt(tmp_path):
    records = self_fx.general_records(3)[:5]
    params = self_fx.sg_world(tmp_path / "out", records=records)
    params.update(seed=37, take=4)
    _, rows = execute("selfgen", tmp_path, params)
    selected = sorted(records, key=lambda r: hashlib.sha256(f"sg:37:{r['id']}".encode()).digest())[
        :4
    ]
    assert [r["id"] for r in rows] == sorted(r["id"] for r in selected)
    for row, original in zip(rows, sorted(selected, key=lambda r: r["id"]), strict=True):
        messages = original["messages"]
        first = next(i for i, m in enumerate(messages) if m["role"] == "assistant")
        assert row["messages"][:-1] == messages[:first]
        assert row["messages"][-1]["role"] == "assistant"
        meta = row["meta"]["selfgen"]
        assert (
            meta["original_sha256"]
            == hashlib.sha256(messages[first]["content"].encode()).hexdigest()
        )
        assert meta["model"]["content_id"] == params["model"]["content_id"]


@pytest.mark.parametrize("policy", ["keep_original", "drop"])
def test_selfrw_disposition(tmp_path, policy):
    records = self_fx.many_mixed(3)
    params = self_fx.srw_world(tmp_path / "out", records=records)
    params["on_fail"] = policy
    failed = records[1]["id"]
    _, rows = execute("selfrw", tmp_path, params, env=self_fx.faults_env(extra={failed: "think"}))
    expected = [r for r in records if policy == "keep_original" or r["id"] != failed]
    assert [r["id"] for r in rows] == [r["id"] for r in expected]
    for row, original in zip(rows, expected, strict=True):
        assert row["messages"][0] == original["messages"][0]
        if row["id"] == failed:
            assert row["meta"]["selfrw"] == {"applied": False, "reason": "think_leak"}
            assert row["messages"] == original["messages"]
        else:
            assert row["meta"]["selfrw"]["applied"] is True
            assert (
                row["messages"][-1]["content"].splitlines()[-1].encode()
                == original["messages"][-1]["content"].splitlines()[-1].encode()
            )


def require_parent_model(postcheck, artifact, out):
    findings = {finding.item for finding in postcheck(artifact, out)}
    assert "selfrw.generator_single" in findings, findings


def test_postcheck_compares_parent(tmp_path, monkeypatch):
    out = tmp_path / "out"
    params = self_fx.srw_world(out, records=self_fx.many_mixed(2))
    artifact, rows = execute("selfrw", tmp_path, params)
    assert checks.postcheck(artifact, out) == []
    bad = tmp_path / "_tmp-forged"
    shutil.copytree(artifact, bad)
    (bad / "manifest.json").unlink()
    for row in rows:
        row["meta"]["selfrw"]["model"]["content_id"] = "merkle:sha256:" + "a" * 64
    _frame.write_jsonl_zst(next((bad / "records").glob("*.zst")), rows)
    require_parent_model(checks.postcheck, bad, out)
    real = checks.postcheck
    monkeypatch.setattr(
        checks,
        "postcheck",
        lambda a, o: [f for f in real(a, o) if f.item != "selfrw.generator_single"],
    )
    with pytest.raises(AssertionError):
        require_parent_model(checks.postcheck, bad, out)


GOLDEN = {
    "faults": {
        "report": "merkle:sha256:73a6446f60c6da5511f239f04cdc0ef13992bef10bea09fbfed8936488e3cece",
        "rewritten": "merkle:sha256:9a5d4cdb8dfc899a7cc55f28f305bc4f855cd7640d0a25fe29cba710de5f4ff8",
    },
    "sample": {
        "report": "merkle:sha256:876fa716e7a7671d3608985133ed81567cf984603af6681c0ae7d2a6bd083ba5",
        "rewritten": "merkle:sha256:54b6e65d15162e63066b13d61efe6f2bd80dd0cf832841781a242379d1f3e492",
    },
    "two_shards": {
        "report": "merkle:sha256:deb13af41250fcc3d2ab5f951a12fb83b294528f1057548e223525fb3965bfe8",
        "rewritten": "merkle:sha256:865b112a4614f0425297f0cecd63b48908422521ebffa033c58218d6d3d888a7",
    },
}


def test_report_recounts_outcomes(tmp_path):
    out = tmp_path / "out"
    records = self_fx.many_mixed(3)
    params = self_fx.srw_world(out, records=records)
    code, status, log = self_fx.run(
        "selfrw",
        params,
        out,
        tmp_path / "run",
        env=self_fx.faults_env(extra={records[1]["id"]: "think"}),
    )
    assert code == 0, log
    report = out / status["srw_report"]
    assert checks.postcheck(report, out) == []
    bad = tmp_path / "_tmp-report"
    shutil.copytree(report, bad)
    (bad / "manifest.json").unlink()
    path = bad / "report.json"
    data = json.loads(path.read_text())
    counts = data["counts"]
    assert counts["kept_original"]["think_leak"] == 1
    counts["kept_original"]["think_leak"] = 0
    counts["kept_original"]["empty"] = 1
    path.write_text(json.dumps(data))
    findings = {f.item for f in checks.postcheck(bad, out)}
    assert "report.ledger_matches_records" in findings, findings
