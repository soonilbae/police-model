# SPDX-License-Identifier: Apache-2.0
"""흐름 계약: 선택·미구현 단계·덮기·생산자 유일성·정체성 밖 기록."""

import hashlib
import json
from types import SimpleNamespace

import pytest
import yaml
from pmodel_core import flows, recipe, runner, spec


def bundle(tmp_path):
    decl = SimpleNamespace(
        consume_decls=[spec.ConsumeDecl("checkpoint_hf", "init")],
        produce=lambda role: SimpleNamespace(
            type="checkpoint_native" if role == "native" else "text_jsonl"
        ),
    )
    return recipe.RecipeBundle(
        tmp_path,
        tmp_path,
        {"project": {"flow": "research"}},
        {},
        {
            "stages": {
                "init": {
                    "tool": "t",
                    "command": "x",
                    "runs": [{"id": "a", "outputs": {"native": "initial"}}],
                },
                "train": {
                    "tool": "t",
                    "command": "x",
                    "runs": [
                        {
                            "id": "a",
                            "outputs": {"other": "trained"},
                            "consumes": {"init": "art://t/initial@approved"},
                        }
                    ],
                },
                "eval": {
                    "tool": "t",
                    "command": "x",
                    "runs": [{"id": "a", "outputs": {"other": "score"}}],
                },
            }
        },
        None,
        None,
        spec.default_registry(),
        {"t": decl},
    )


def write_flow(tmp_path, **extra):
    path = tmp_path / "flows/research.yaml"
    path.parent.mkdir(exist_ok=True)
    doc = {
        "schema_version": 1,
        "name": "research",
        "ends": ["eval"],
        "uses": ["init", "eval"],
        "planned": ["future"],
    }
    doc.update(extra)
    path.write_text(yaml.safe_dump(doc))
    return path


def test_select_stages_and_next(tmp_path, monkeypatch):
    b = bundle(tmp_path)
    write_flow(tmp_path)
    flows.activate(b)
    assert b.stages() == ["init", "eval"]
    monkeypatch.setattr(
        runner,
        "stage_status",
        lambda b, stage: SimpleNamespace(stage=stage, state="ready" if stage != "init" else "done"),
    )
    assert runner.next_stage(b).stage == "eval"
    assert "train" in b.recipe["stages"]


@pytest.mark.parametrize(
    "extra",
    [
        {"uses": ["future"]},
        {"planned": ["eval"]},
        {"overrides": {"train": {"corpus": "art://t/initial@approved"}}},
        {"uses": None},
        {"schema_version": 3},
        {"unknown": True},
    ],
)
def test_invalid_flows(tmp_path, extra):
    write_flow(tmp_path, **extra)
    with pytest.raises(flows.FlowError):
        flows.activate(bundle(tmp_path))


def test_missing_file_and_matching_file(tmp_path):
    with pytest.raises(flows.FlowError):
        flows.activate(bundle(tmp_path))
    write_flow(tmp_path)
    flows.activate(bundle(tmp_path))


def test_override_type_and_producer_uniqueness(tmp_path):
    b = bundle(tmp_path)
    write_flow(tmp_path, overrides={"train": {"init": "art://t/initial@approved"}})
    flows.activate(b)
    assert b.types.is_a("checkpoint_native", "checkpoint_hf")
    write_flow(tmp_path, overrides={"train": {"init": "art://t/score@approved"}})
    with pytest.raises(flows.FlowError, match="호환"):
        flows.activate(bundle(tmp_path))
    b = bundle(tmp_path)
    b.recipe["stages"]["eval"]["runs"][0]["outputs"]["other"] = "initial"
    write_flow(tmp_path)
    with pytest.raises(flows.FlowError, match="중복"):
        flows.activate(b)


def test_override_on_each_model_run_is_refused(tmp_path):
    """감사 S5 — each_model 로 펼친 run 은 이름마다 입력이 다르므로 흐름 덮기가 같은 ref 를 덮으면 안 됨(조용한 덮어쓰기 금지)."""
    for marker in ("_model", "_empty"):
        b = bundle(tmp_path)
        b.recipe["stages"]["train"]["runs"][0][marker] = {"name": "m-two", "use": "candidate"}
        write_flow(tmp_path, overrides={"train": {"init": "art://t/initial@approved"}})
        with pytest.raises(flows.FlowError, match="each_model") as e:
            flows.activate(b)
        assert "train" in str(e.value)
    b = bundle(tmp_path)  # 펼친 run 이 없으면 그대로 덮음
    write_flow(tmp_path, overrides={"train": {"init": "art://t/initial@approved"}})
    flows.activate(b)
    assert b.recipe["stages"]["train"]["runs"][0]["consumes"]["init"] == "art://t/initial@approved"


def test_implicit_chain(tmp_path):
    b = bundle(tmp_path)
    write_flow(tmp_path, ends=["train"])
    path = tmp_path / "flows/research.yaml"
    doc = yaml.safe_load(path.read_text())
    del doc["uses"]
    path.write_text(yaml.safe_dump(doc))
    flows.activate(b)
    assert b.stages() == ["init", "train"]


@pytest.mark.slow
def test_real_run_flow_context_and_reuse(tmp_path):
    from pmodel_testing import smoke  # noqa: PLC0415 — 합성 종단 시험에서만 필요

    root = smoke.make_repo(tmp_path)
    tool = root / "tools/stub-a/src/pmodel_stub_a/cli.py"
    old = "    keyindex.record(out, key, final)"
    source = tool.read_text()
    assert old in source
    tool.write_text(
        source.replace(
            old,
            '    (out.parent / "context-at-commit.sha256").write_text(M.file_sha256(final / "logs/run_context.json"))\n'
            + old,
        )
    )
    rd = smoke.recipe_dir(root)
    cfg = yaml.safe_load((rd / "config.yaml").read_text())
    cfg["project"] = {**cfg.get("project", {}), "flow": "research"}
    (rd / "config.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True))
    for name in ["research", "eval_only"]:
        path = rd / f"flows/{name}.yaml"
        path.parent.mkdir(exist_ok=True)
        path.write_text(
            yaml.safe_dump(
                {
                    "schema_version": 1,
                    "name": name,
                    "ends": ["make"],
                    "uses": ["make"],
                    "planned": ["future"],
                }
            )
        )
    result = smoke.pmodel(root, "run", "make", "--run", "easy", "--json")
    assert result.rc == 0, result.stderr
    plan = next((root / "output/_runs/make/easy").glob("attempt_*/plan.json"))
    assert json.loads(plan.read_text())["flow"] == "research"
    artifacts = list((root / "output/stub-a").glob("*/*/manifest.json"))
    assert len(artifacts) == 1
    manifest = json.loads(artifacts[0].read_text())
    context = artifacts[0].parent / "logs/run_context.json"
    assert "flow" not in json.loads(context.read_text())
    assert (root / "context-at-commit.sha256").read_text() == hashlib.sha256(
        context.read_bytes()
    ).hexdigest()
    frozen = {
        str(p.relative_to(artifacts[0].parent)): p.read_bytes()
        for p in artifacts[0].parent.rglob("*")
        if p.is_file()
    }
    cfg["project"]["flow"] = "eval_only"
    (rd / "config.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True))
    repeated = smoke.pmodel(root, "run", "make", "--run", "easy", "--json")
    assert repeated.rc == 0, repeated.stderr
    assert json.loads(artifacts[0].read_text())["content_id"] == manifest["content_id"]
    assert len(list((root / "output/stub-a").glob("*/*/manifest.json"))) == 1
    assert "flow" not in json.loads(context.read_text())
    assert frozen == {
        str(p.relative_to(artifacts[0].parent)): p.read_bytes()
        for p in artifacts[0].parent.rglob("*")
        if p.is_file()
    }
    pending = smoke.pmodel(root, "next", "--stage", "future", "--json")
    assert pending.rc == 0 and pending.doc["result"]["stage"] is None
    assert pending.doc["result"]["flow"] == "eval_only"
    artifacts[0].write_text(json.dumps({**manifest, "type": "raw_files"}))
    wrong_type = smoke.pmodel(root, "run", "evaluate", "--run", "easy", "--json")
    assert wrong_type.rc == 2, wrong_type.stderr
    assert wrong_type.doc["problems"][0]["code"] == "input_invalid"
    assert not list((root / "output/_runs/evaluate/easy").glob("attempt_*"))


@pytest.mark.slow
def test_direct_run_cannot_override_disabled_switch(tmp_path):
    from pmodel_testing import smoke  # noqa: PLC0415

    root = smoke.make_repo(tmp_path)
    config = smoke.recipe_dir(root) / "config.yaml"
    cfg = yaml.safe_load(config.read_text())
    cfg["sources"]["use"]["tiny"] = False
    config.write_text(yaml.safe_dump(cfg, allow_unicode=True))
    result = smoke.pmodel(root, "run", "make", "--run", "easy", "--json")
    assert result.doc["result"]["runs"][0]["state"] == "skipped"
    assert not list((root / "output/_runs/make/easy").glob("attempt_*"))
