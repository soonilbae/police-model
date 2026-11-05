# SPDX-License-Identifier: Apache-2.0
"""H23-R2 contract-first risk sampling and non-publishing full inspection tests."""

from __future__ import annotations

import ast
import hashlib
import json
import subprocess
import sys
import tomllib
from pathlib import Path

import prep_v2_world as W
import pytest
from pmodel_prep import checkonly
from pmodel_prep import clean as CL
from pmodel_prep.cli import body_for
from pmodel_prep.outread import iter_out
from pmodel_prep.params import PrepParams, SampleRisk
from pmodel_prep.risk_sample import RiskSampler, risk_kinds
from test_prep_v2_dev import _clean_params, _source_world

KINDS = ["fullwidth_run", "long_leading_spaces", "table", "fence", "html_like"]


def policy(**over):
    values = dict(
        max_extra_docs=20,
        seed="independent-r2-test",
        kinds=KINDS,
        fullwidth_run=3,
        long_leading_spaces=100,
        required_ids_by_source={},
    )
    values.update(over)
    return SampleRisk.model_validate(values)


def risk_records():
    shapes = {
        "fullwidth_run": "～" * 35,
        "long_leading_spaces": " " * 150 + "synthetic",
        "table": "| a | b |\n|---|---|\n| c | d |",
        "fence": "```text\nsynthetic\n```",
        "html_like": "<div>value</div>",
    }
    return [
        W.text_doc(f"synthetic:{kind}:{i:02}", text)
        for kind, text in shapes.items()
        for i in range(12)
    ]


def selected(records, *, required=(), base=(), source="synth"):
    p = policy(required_ids_by_source={"synth": list(required)})
    sampler = RiskSampler(p, source, base)
    for rec in records:
        sampler.feed(rec, rec["id"], "text")
    return sampler.finish(base)


@pytest.mark.parametrize(
    "kind,text",
    [
        ("fullwidth_run", "～" * 35),
        ("long_leading_spaces", " " * 100 + "shape"),
        ("table", "| a | b |\n|---|---|"),
        ("fence", "```text\nx\n```"),
        ("html_like", "＜synthetic＞"),
    ],
)
def test_risk_shape_contract_detects_each_configured_kind(kind, text):
    assert kind in risk_kinds(text, policy())


def test_risk_selection_adds_at_most_twenty_preserves_base_and_stratifies():
    records = risk_records()
    base = {records[0]["id"]}
    required = [f"required:{i}" for i in range(9)]
    records += [W.text_doc(rid, "ordinary required synthetic body") for rid in required]
    chosen, summary = selected(records, required=required, base=base)
    assert len(chosen) == 20 and not chosen & base
    assert set(required) <= chosen
    assert all(summary["selected_from_kind"][kind] > 0 for kind in KINDS)
    assert len(chosen | base) == 21
    assert summary["extra_documents"] == 20
    reverse, reverse_summary = selected(reversed(records), required=required, base=base)
    assert reverse == chosen and reverse_summary == summary


def test_required_already_in_base_is_not_an_extra_and_other_source_ignores_it():
    rec = W.text_doc("required:base", "ordinary body")
    chosen, summary = selected([rec], required=[rec["id"]], base=[rec["id"]])
    assert not chosen and summary["required_already_in_baseline"] == [rec["id"]]
    chosen, _summary = selected([rec], required=[rec["id"]], source="other")
    assert not chosen


def test_missing_required_input_is_failure():
    with pytest.raises(ValueError, match="required ids missing"):
        selected(risk_records(), required=["missing:required"])


@pytest.mark.parametrize(
    "over",
    [
        {"max_extra_docs": 21},
        {"max_extra_docs": 0},
        {"kinds": ["unknown"]},
        {"kinds": ["table", "table"]},
        {"required_ids_by_source": {"synth": ["a", "a"]}},
        {"required_ids_by_source": {"synth": [str(i) for i in range(21)]}},
    ],
)
def test_risk_policy_rejects_unbounded_or_undeclared_values(over):
    with pytest.raises(ValueError):
        policy(**over)


def files_snapshot(root: Path):
    return {
        str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in root.rglob("*")
        if p.is_file()
    }


def sample_world(tmp_path, *, bad=False):
    docs = [
        W.text_doc("synth:1", "R2_SYNTHETIC_PRIVATE_PAYLOAD_" + ("x" * 80)),
        W.text_doc("synth:2", "일반  문장 1～3"),
        W.text_doc("synth:3", "～" * 35),
    ]
    if bad:
        docs[0]["text"] = "&notKnownSynthetic;"
    world = _source_world(tmp_path, docs)
    params = _clean_params(world, {"edition": "processed"}, num_workers=1)
    return world, params


def test_check_only_checks_full_input_and_leaves_input_output_unchanged(tmp_path):
    world, params = sample_world(tmp_path)
    # A deliberately stale token must not grant actual full execution.
    params["full_run_approval"] = "D2-0001@000000000000"
    before = files_snapshot(world["out"])
    body = body_for(PrepParams.model_validate(params), "clean")
    seen = []

    def observer(directory, input_out, native):
        assert input_out == world["out"].resolve()
        assert directory.is_relative_to(tmp_path / "scratch")
        assert not (directory / "manifest.json").exists()
        actual_body = W.mf.read_resolved_config(directory / W.mf.RESOLVED_CONFIG_NAME)["body"]
        assert actual_body == body
        assert native["documents"] == 3
        seen.append(directory)
        return {"ok": True, "observed_documents": native["documents"]}

    result = checkonly.run_check_only(
        {"params": params}, world["out"], scratch_dir=tmp_path / "scratch", observer=observer
    )
    assert result["ok"] and result["full_input"] and result["documents"] == 3
    assert result["ledger"]["in"] == result["ledger"]["out"] == 3
    assert not any(result["gate_chars"].values()) and result["postcheck"]["passed"]
    assert not result["artifact_created"] and not result["execution_approval_granted"]
    assert result["temporary_files_removed"] and all(not d.exists() for d in seen)
    assert files_snapshot(world["out"]) == before
    assert not list((tmp_path / "scratch").iterdir())
    assert "R2_SYNTHETIC_PRIVATE_PAYLOAD_" not in json.dumps(result)
    assert "check_only" not in body["params"] and "report" not in body["params"]
    assert body_for(PrepParams.model_validate(params), "clean") == body


def test_check_only_failure_is_reported_and_scratch_removed(tmp_path):
    world, params = sample_world(tmp_path, bad=True)
    before = files_snapshot(world["out"])
    result = checkonly.run_check_only(
        {"params": params}, world["out"], scratch_dir=tmp_path / "scratch"
    )
    assert not result["ok"] and not result["postcheck"]["passed"]
    assert result["gate_chars"]["markup"] > 0 and result["temporary_files_removed"]
    assert files_snapshot(world["out"]) == before
    assert not list((tmp_path / "scratch").iterdir())
    assert "&notKnownSynthetic;" not in json.dumps(result)


def test_check_only_rejects_subset_and_writes_no_output(tmp_path):
    world, params = sample_world(tmp_path)
    before = files_snapshot(world["out"])
    for over in [{"limit": 1}, {"sample": 1}]:
        result = checkonly.run_check_only(
            {"params": {**params, **over}}, world["out"], scratch_dir=tmp_path / "scratch"
        )
        assert not result["ok"]
        assert result["failures"][0]["item"] == "check_only.full_input_required"
    assert files_snapshot(world["out"]) == before


def test_check_only_rejects_scratch_and_report_inside_real_output(tmp_path):
    world, params = sample_world(tmp_path)
    before = files_snapshot(world["out"])
    result = checkonly.run_check_only(
        {"params": params}, world["out"], scratch_dir=world["out"] / "forbidden"
    )
    assert not result["ok"] and result["failures"][0]["item"] == "check_only.scratch"
    with pytest.raises(ValueError, match="output"):
        checkonly.write_report(world["out"] / "forbidden.json", {}, world["out"])
    assert files_snapshot(world["out"]) == before


@pytest.mark.slow
def test_check_only_cli_and_actual_full_approval_remain_separate(tmp_path):
    world, params = sample_world(tmp_path)
    params["full_run_approval"] = "D2-0001@000000000000"
    bundle = tmp_path / "params.json"
    bundle.write_text(
        json.dumps(
            {"params": params, "outputs": {"clean": "r2-check-only"}, "origin": {}, "recipe": None}
        )
    )
    before = files_snapshot(world["out"])
    report = tmp_path / "inspection.json"
    base = [
        sys.executable,
        "-I",
        "-m",
        "pmodel_prep",
        "clean",
        "--params",
        str(bundle),
        "--out",
        str(world["out"]),
        "--run-dir",
        str(tmp_path / "run"),
    ]
    result = subprocess.run(
        [*base, "--check-only", "--report", str(report)],
        cwd=W.REPO,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(report.read_text())["ok"]
    assert files_snapshot(world["out"]) == before
    assert not (tmp_path / "run/status.json").exists()
    ordinary = subprocess.run(base, cwd=W.REPO, capture_output=True, text=True, timeout=120)
    assert ordinary.returncode != 0
    assert files_snapshot(world["out"]) == before
    precheck = json.loads((tmp_path / "run/status.json").read_text())
    assert any(
        x["item"] == "params.full_run_approved" and x["error"] == "full_run_not_approved"
        for x in precheck.get("failures", [])
    )


@pytest.mark.slow
def test_real_sample_adds_risks_without_losing_original_random_units(tmp_path):
    records = risk_records()
    world = _source_world(tmp_path, records)
    p = policy(required_ids_by_source={"synth": [records[-1]["id"]]})
    base = CL.plan_sample(iter(records), 1, None, kind="text")
    raw = _clean_params(
        world,
        {"edition": "processed"},
        limit=1,
        num_workers=1,
        sample_risk=p.model_dump(mode="json"),
    )
    rc, status, error = W.run_prep(world["out"], tmp_path / "run", "clean", raw, name="r2-risk")
    assert rc == 0, error
    artifact = W.final_dir(world["out"], status, "clean")

    selected_ids = {r["id"] for r, _attrs in iter_out(artifact)}
    assert base.taken <= selected_ids and records[-1]["id"] in selected_ids
    assert 1 < len(selected_ids) <= 21
    measures = json.loads((artifact / "measures.json").read_text())
    assert measures["prep.sample"]["risk"]["extra_documents"] <= 20
    assert measures["prep.extrapolated_full"] is None


@pytest.mark.parametrize(
    "failure,expected",
    [
        (RuntimeError("R2_SYNTHETIC_PRIVATE_PAYLOAD_EXCEPTION"), "internal_error"),
        (CL.InputFailError("R2_SYNTHETIC_PRIVATE_PAYLOAD_EXCEPTION"), "input_invalid"),
        (OSError(28, "R2_SYNTHETIC_PRIVATE_PAYLOAD_EXCEPTION"), "disk_full"),
    ],
)
def test_check_only_observer_exception_is_sanitized_and_cleanup_is_guaranteed(
    tmp_path, failure, expected
):
    world, params = sample_world(tmp_path)
    before = files_snapshot(world["out"])

    def reject(_directory, _input_out, _native):
        raise failure

    report = checkonly.run_check_only(
        {"params": params}, world["out"], scratch_dir=tmp_path / "scratch", observer=reject
    )
    assert not report["ok"] and report["exception_type"] == type(failure).__name__
    assert report["temporary_files_removed"] and not list((tmp_path / "scratch").iterdir())
    assert files_snapshot(world["out"]) == before
    assert report["failures"][0]["error"] == expected
    assert "R2_SYNTHETIC_PRIVATE_PAYLOAD" not in json.dumps(report)
    assert_declared_errors(report)


def assert_declared_errors(report):
    declared = tomllib.loads((W.REPO / "tools/prep/tool.toml").read_text())["errors"]
    assert {f["error"] for f in report.get("failures", [])} <= declared.keys()


def test_check_only_static_failure_labels_are_declared():
    declared = tomllib.loads((W.REPO / "tools/prep/tool.toml").read_text())["errors"]
    tree = ast.parse(Path(checkonly.__file__).read_text())
    labels = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            for key, value in zip(node.keys, node.values, strict=True):
                if (
                    isinstance(key, ast.Constant)
                    and key.value == "error"
                    and isinstance(value, ast.Constant)
                ):
                    labels.append(value.value)
    assert labels and set(labels) <= declared.keys()


def test_check_only_invalid_input_labels_are_declared(tmp_path):
    world, params = sample_world(tmp_path)
    baseline = files_snapshot(world["out"])
    for raw, scratch in [
        (params, world["out"] / "bad"),
        ({**params, "limit": 1}, tmp_path / "scratch"),
        ({**params, "text": None}, tmp_path / "scratch"),
    ]:
        report = checkonly.run_check_only({"params": raw}, world["out"], scratch_dir=scratch)
        assert not report["ok"] and report["failures"]
        assert_declared_errors(report)
    assert files_snapshot(world["out"]) == baseline


def test_independent_observer_rejection_cannot_be_overridden_by_native_success(tmp_path):
    world, params = sample_world(tmp_path)
    before = files_snapshot(world["out"])
    report = checkonly.run_check_only(
        {"params": params},
        world["out"],
        scratch_dir=tmp_path / "scratch",
        observer=lambda _d, _o, _r: {"ok": False, "issues": 1},
    )
    assert report["postcheck"]["passed"] and not report["ok"]
    assert report["temporary_files_removed"]
    assert files_snapshot(world["out"]) == before
