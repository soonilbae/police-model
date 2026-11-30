# SPDX-License-Identifier: Apache-2.0
"""spine §5.11·A22·D2-0845. 합성 완료 기록을 상태 명령으로 다시 읽는다."""

import json
from copy import deepcopy

import pytest
from pmodel_core import config, manifest, recipe
from pmodel_testing import smoke
from test_manifest import _fields, _make_tree


@pytest.fixture
def completed(tmp_path):
    root = smoke.make_repo(tmp_path)
    writer = manifest.ArtifactWriter(root / "output", tool="demo", name="demo-a")
    _make_tree(writer.path)
    artifact = writer.commit(_fields())
    return root, artifact


def status(completed, changes, compatible=False):
    root, artifact = completed
    if compatible:
        with (root / "tools/stub-a/tool.toml").open("a") as stream:
            stream.write("\n[compat]\ncompatible_from = 1\n")
    bundle = recipe.load_bundle(config.load_settings(root, env={}))
    (plan,) = recipe.plan_stage(
        bundle, "make", run_ids=["easy"], sample=None, limit=None, accept_risk=None
    )
    old = deepcopy(plan.components)
    for change in changes:
        if change == "inputs":
            old["inputs"] = {"parent": "merkle:sha256:" + "a" * 64}
        elif change == "params":
            old["params"]["score"] = 0.123
        elif change == "rights":
            old["params"]["rights"] = {"train": "deny"}
        elif change == "tool_version":
            old["tool_version"] = "0.0.1"
        else:
            assert change == "source_digest"
            old["source_digest"] = "sha256:" + "b" * 64
    run_dir = smoke.run_dir(root, "make", "easy")
    attempt = run_dir / "attempt_001"
    attempt.mkdir(parents=True)
    record = {"run_key": recipe.run_key(old), "components": old, "sample": None, "limit": None}
    path = attempt / "plan.json"
    before = json.dumps(record).encode()
    path.write_bytes(before)
    (attempt / "handle.json").write_text(
        json.dumps({"kind": "local", "pid": 99999999, "start_time": 0})
    )
    (attempt / "rc").write_text("0\n")
    (run_dir / "status.json").write_text(json.dumps({"state": "completed", "items": str(artifact)}))
    result = smoke.pmodel(root, "status", "--stage", "make", "--json")
    assert result.rc == 0 and result.doc["problems"] == [], str(result)
    assert path.read_bytes() == before
    return next(r for r in result.doc["result"]["stages"][0]["runs"] if r["run_id"] == "easy")


@pytest.mark.parametrize("compatible", [False, True])
def test_single_code_change(completed, compatible):
    row = status(completed, ["source_digest"], compatible)
    if compatible:
        assert row["state"] == "done" and row["reason"].startswith("끝남(호환")
    else:
        assert (row["state"], row["reason"]) == ("stale", "낡음: 코드 판 변경")


def assert_changes(reason, labels):
    assert reason.startswith("낡음: 상류 판 변경"), reason
    for label in labels:
        assert label in reason, reason


def test_all_changes(completed):
    row = status(completed, ["params", "source_digest", "rights", "inputs", "tool_version"])
    assert row["state"] == "stale"
    assert_changes(row["reason"], ["설정 변경", "권리 변경", "코드 판 변경", "도구 판 변경"])


def test_compatible_code_with_changed_input(completed):
    row = status(completed, ["inputs", "params", "source_digest"], compatible=True)
    assert row["state"] == "stale"
    assert_changes(row["reason"], ["설정 변경", "코드", "호환"])


def test_first_reason_only_control(completed, monkeypatch):
    row = status(completed, ["inputs", "params"])
    monkeypatch.setitem(row, "reason", "낡음: 상류 판 변경")
    with pytest.raises(AssertionError, match="설정 변경"):
        assert_changes(row["reason"], ["설정 변경"])


def test_verify_changed_bytes(completed):
    _, artifact = completed
    shard = artifact / "documents/shard_000000.jsonl"
    assert shard.read_bytes() == b'{"id":"a"}\n'
    assert manifest.verify_dir(artifact) == []
    shard.write_bytes(b'{"id":"c"}\n')
    assert any(shard.name in problem for problem in manifest.verify_dir(artifact))
