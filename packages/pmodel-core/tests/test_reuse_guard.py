# SPDX-License-Identifier: Apache-2.0
"""재사용 판정(spine.md §5.18.6 E2·E3·E4). 키 성분 목록·content_id 는 바꾸지 않는다."""

import json

import pytest
from pmodel_core import recipe, runner, spec

smoke = pytest.importorskip("pmodel_testing.smoke")
ROOT = smoke.PKG.parents[1]


def test_e3_sample_only_param_leaves_full_run_key_and_stays_in_sample_key():
    decl = spec.load_tool(ROOT / "tools/hwp2md/tool.toml", strict=True)
    assert decl.sample_only_params == ("pilot",) and decl.external_engine is True
    assert "pilot" not in recipe.key_params({"pilot": {"strata": []}, "raw": 1}, decl)
    kept = recipe.key_params({"pilot": {"strata": []}, "sample": {"files": 7}}, decl)
    assert kept["pilot"] == {"strata": []} and kept["sample"] == {"files": 7}


def test_e2_builtin_engine_is_not_external():
    decl = spec.load_tool(ROOT / "tools/pbench/tool.toml", strict=True)
    assert decl.external_engine is False and decl.sample_only_params == ()


def test_e3_unknown_sample_only_param_is_a_load_problem(tmp_path):
    src = (ROOT / "tools/pbench/tool.toml").read_text(encoding="utf-8")
    bad = tmp_path / "tool.toml"
    bad.write_text(
        src.replace("[run]\n", '[run]\nsample_only_params = ["no_such"]\n'), encoding="utf-8"
    )
    decl = spec.load_tool(bad)
    assert any("sample_only_params" in p for p in decl.problems)


def test_e4_knob_env_and_test_variant(monkeypatch):
    monkeypatch.delenv("PMODEL_EVAL_ENGINE", raising=False)
    assert runner.knob_env("eval") == {}
    monkeypatch.setenv("PMODEL_EVAL_ENGINE", "fake")
    assert runner.knob_env("eval") == {"PMODEL_EVAL_ENGINE": "fake"}
    monkeypatch.setenv("PMODEL_HWP2MD_CRASH_AFTER", "0")
    assert runner.knob_env("hwp2md") == {}
    monkeypatch.setenv("PMODEL_HWP2MD_CRASH_AFTER", "2")
    assert "PMODEL_HWP2MD_CRASH_AFTER" in runner.knob_env("hwp2md")
    assert runner.test_variant("items-easy") == "items-easy.test"
    assert runner.test_variant("items-easy.test") == "items-easy.test"
    assert runner.knob_env("stub-a") == {}


def test_e4_blocked_reuse_by_name_or_measure(tmp_path):
    named = tmp_path / "hwp2md" / "docs.test" / "abc"
    named.mkdir(parents=True)
    (named / "measures.json").write_text("{}\n", encoding="utf-8")
    assert runner.blocked_reuse({"md": named})
    plain = tmp_path / "hwp2md" / "docs" / "abc"
    plain.mkdir(parents=True)
    (plain / "measures.json").write_text("{}\n", encoding="utf-8")
    assert not runner.blocked_reuse({"md": plain})
    (plain / "measures.json").write_text(
        json.dumps({"hwp2md.test_knobs": {"PMODEL_HWP2MD_BREAK": "1"}}) + "\n", encoding="utf-8"
    )
    assert runner.blocked_reuse({"md": plain})


def _run(root, *args, **kw):
    r = smoke.pmodel(root, *args, "--json", **kw)
    assert r.doc is not None, r.stderr
    return r


@pytest.mark.slow
def test_e2_external_engine_does_not_take_the_shortcut(tmp_path):
    root = smoke.make_repo(tmp_path)
    toml = root / "tools/stub-b/tool.toml"
    toml.write_text(
        toml.read_text(encoding="utf-8") + '\n[engines.fake]\nimage = "x"\n', encoding="utf-8"
    )
    assert _run(root, "run", "make").rc == 0
    assert _run(root, "run", "evaluate").rc == 0
    n = len(smoke.attempts(root, "evaluate", "easy"))
    again = _run(root, "run", "evaluate", "--run", "easy")
    assert again.doc["result"]["runs"][0]["state"] != "reused"
    assert len(smoke.attempts(root, "evaluate", "easy")) == n + 1


@pytest.mark.slow
def test_e4_test_knob_artifact_is_not_reused(tmp_path):
    root = smoke.make_repo(tmp_path)
    assert _run(root, "run", "make", "--run", "easy").rc == 0
    art = smoke.only_artifact(root, "stub-a", "items-easy")
    meas = art / "measures.json"
    doc = json.loads(meas.read_text(encoding="utf-8"))
    doc["stub-a.test_knobs"] = {"PMODEL_STUB_BREAK": "nondeterministic"}
    meas.write_text(json.dumps(doc) + "\n", encoding="utf-8")
    st = _run(root, "status", "--stage", "make").doc["result"]["stages"][0]
    assert st["state"] == "ready"
    n = len(smoke.attempts(root, "make", "easy"))
    again = _run(root, "run", "make", "--run", "easy")
    assert again.doc["result"]["runs"][0]["state"] != "reused"
    assert len(smoke.attempts(root, "make", "easy")) == n + 1
