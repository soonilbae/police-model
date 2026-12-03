# SPDX-License-Identifier: Apache-2.0
"""eval.md §46의 지역 엔진 계약. 기존 합성 자료와 생성 골든을 공유한다."""

import hashlib
import json
import sys
from pathlib import Path

import pytest
import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))

import adapter_support as adapters  # noqa: E402
import gen_support as generation  # noqa: E402
from pmodel_eval import checks  # noqa: E402
from pmodel_eval.engines import vllmgen  # noqa: E402
from test_eval_adapter import GOLD_GEN  # noqa: E402
from test_eval_served import env_for, served_params  # noqa: E402


@pytest.fixture
def inputs(tmp_path):
    out = tmp_path / "o-gen"
    suite = generation.FX.make_suite(out, items=generation.gen_items(16), name="suite")
    return out, suite, generation.make_model(out)


@pytest.mark.parametrize("batch", [None, 3])
def test_results_identity_and_batch(tmp_path, inputs, batch):
    out, suite, model = inputs
    params = generation.gen_params(
        out, suite, model, engine_max_model_len=10240 if batch else None, engine_max_num_seqs=batch
    )
    result, art = generation.run_eval(tmp_path, out, params, "gold-gen")
    assert result.returncode == 0, result.stderr
    assert (
        hashlib.sha256((art / "results.jsonl").read_bytes()).hexdigest() == GOLD_GEN["results_sha"]
    )
    measures = json.loads((art / "measures.json").read_bytes())
    assert measures["eval.generation"]["batch"] == (64 if batch is None else batch)
    body = generation.M.read_resolved_config(art / generation.M.RESOLVED_CONFIG_NAME)["body"][
        "params"
    ]
    if batch is None:
        bundle = json.loads((art / "bundle.json").read_bytes())
        bundle.pop("derivation_key")
        for key in adapters.VOLATILE:
            measures.pop(key)
        for obj, golden_key in ((bundle, "bundle_sha"), (measures, "measures_sha")):
            canonical = json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()
            assert hashlib.sha256(canonical).hexdigest() == GOLD_GEN[golden_key]
        assert sorted(body) == GOLD_GEN["params_keys"]
        assert (
            json.loads((art / "manifest.json").read_bytes())["params_hash"]
            == GOLD_GEN["params_hash"]
        )
    else:
        assert (body["engine_max_model_len"], body["engine_max_num_seqs"]) == (10240, batch)


@pytest.mark.xfail(strict=False, reason="조율자 2026-12-03: 결정 조건 기록·종료 검사의 배치 칸은 eval.md §46 계약에 없음(구현은 eval.generation.batch 측정값만) — 설계자 확정 안건(D2-0968)")
def test_determinism_records_explicit_batch(tmp_path, inputs):
    out, suite, model = inputs
    params = generation.gen_params(out, suite, model, engine_max_num_seqs=3)
    result, art = generation.run_eval(tmp_path, out, params, "det")
    assert result.returncode == 0, result.stderr
    assert json.loads((art / "measures.json").read_bytes())["eval.determinism"]["batch"] == 3


@pytest.mark.parametrize(
    ("mode", "options", "item"),
    [
        ("generate", {"engine_max_model_len": 2048}, "params.schema"),
        ("generate", {"thinking": "on", "engine_max_model_len": 4096}, "params.schema"),
        ("generate", {"engine_max_model_len": 2049}, "params.schema"),
        ("generate", {"engine_max_num_seqs": 0}, "params.schema"),
        ("hf", {"engine_max_model_len": 10240}, "params.schema"),
        ("hf", {"engine_max_num_seqs": 3}, "params.schema"),
        ("served", {"engine_max_model_len": 10240}, "params.served"),
        ("served", {"engine_max_num_seqs": 3}, "params.served"),
        ("adaptercheck", {"engine_max_model_len": 2048}, "adaptercheck.params_consistent"),
    ],
)
def test_refusal_without_artifact(tmp_path, inputs, mode, options, item):
    out, suite, model = inputs
    env = {}
    command, role = "evaluate", "results"
    if mode == "adaptercheck":
        command, role = mode, "adapter_eq"
        base = adapters.make_base(out)
        params = adapters.check_params(out, suite, adapters.make_native(out, base), base)
    elif mode == "hf":
        params = generation.FSUP.eval_params(out, suite, model)
    elif mode == "served":
        params = served_params(out, suite)
        env = env_for(1)
    else:
        params = generation.gen_params(out, suite, model)
    result, art, status = adapters.run_tool(
        tmp_path,
        out,
        command,
        params | options,
        "refuse",
        role,
        env=env,
        precheck_only=mode == "served",
    )
    assert result.returncode == 2 and art is None
    if mode == "served":
        status = json.loads((tmp_path / "runs/refuse/precheck.json").read_bytes())
    assert status["error_type"] == "param_invalid"
    assert item in json.dumps(status)


def test_postcheck_recomputes_capped_result(tmp_path, inputs):
    out, suite, model = inputs
    params = generation.gen_params(out, suite, model, engine_max_num_seqs=3)
    result, art = generation.run_eval(tmp_path, out, params, "tamper")
    assert result.returncode == 0, result.stderr
    assert checks.postcheck(art) == []
    path = art / "results.jsonl"
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    rows[0]["reward"] = 1 - rows[0]["reward"]
    path.chmod(0o644)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))
    assert any("eval.extract_recompute" in finding for finding in checks.postcheck(art))


def test_five_reference_runs_only():
    root = HERE.parents[2] / "recipes/police"
    config = yaml.safe_load((root / "config/eval.yaml").read_bytes())
    limits = config["eval"]["generation"]["reference_upper_engine"]
    assert (limits["max_model_len"], limits["max_num_seqs"]) == (10240, 32)
    stages = yaml.safe_load((root / "recipe.yaml").read_bytes())["stages"]
    target = "ev_ref_upper_gemma"
    assert len({run["id"] for run in stages[target]["runs"]}) == 5
    for name, stage in stages.items():
        if stage.get("tool") != "eval":
            continue
        for run in stage.get("runs", []):
            for leaf in ("max_model_len", "max_num_seqs"):
                key = f"engine_{leaf}"
                wiring = run.get("params_from_config", {})
                assert key not in run.get("params", {})
                if name == target:
                    assert wiring[key] == f"eval.generation.reference_upper_engine.{leaf}"
                else:
                    assert key not in wiring


@pytest.mark.parametrize("limit", [None, 10240])
def test_worker_receives_engine_limits(tmp_path, monkeypatch, limit):
    capture = tmp_path / "init.json"
    worker = """
import json, sys
from pathlib import Path
Path(sys.argv[1]).write_text(sys.stdin.readline())
print(json.dumps({"ok": True, "result": {"batch_invariant": True, "versions": {}}}), flush=True)
sys.stdin.readline()
print(json.dumps({"ok": True, "result": None}), flush=True)
"""
    monkeypatch.setattr(
        vllmgen, "worker_command", lambda: [sys.executable, "-I", "-c", worker, str(capture)]
    )
    engine = vllmgen.VllmGenerator(
        model_dir=tmp_path,
        tokenizer_dir=tmp_path,
        template_kwargs={},
        bos_prefix=[],
        batch=3,
        seed=0,
        max_tokens=2048,
        mode="current",
        max_model_len=limit,
    )
    try:
        req = json.loads(capture.read_bytes())
        assert req["batch"] == engine.determinism["batch"] == 3
        if limit is None:
            assert "max_model_len" not in req
        else:
            assert req["max_model_len"] == limit
    finally:
        engine.close()


def test_adapter_precheck_accepts_minimum(tmp_path, inputs):
    out, suite, _ = inputs
    base = adapters.make_base(out)
    params = adapters.check_params(out, suite, adapters.make_native(out, base), base)
    params.update(engine_max_model_len=2049, engine_max_num_seqs=1)
    result, _, _ = adapters.run_tool(
        tmp_path, out, "adaptercheck", params, "minimum", "adapter_eq", precheck_only=True
    )
    assert result.returncode == 0, result.stderr


def test_rendered_overflow_passes_precheck(tmp_path, inputs):
    out, suite, model = inputs
    params = generation.gen_params(out, suite, model, engine_max_model_len=2049)
    result, _, _ = adapters.run_tool(
        tmp_path, out, "evaluate", params, "minimum", "results", precheck_only=True
    )
    assert result.returncode == 0, result.stderr
    result, art, status = adapters.run_tool(tmp_path, out, "evaluate", params, "render", "results")
    assert result.returncode == 2 and art is None
    assert status["error_type"] == "param_invalid" and "params.schema" in json.dumps(status)


@pytest.mark.xfail(strict=False, reason="조율자 2026-12-03: 결정 조건 기록·종료 검사의 배치 칸은 eval.md §46 계약에 없음(구현은 eval.generation.batch 측정값만) — 설계자 확정 안건(D2-0968)")
def test_postcheck_batch_matches_resolved_params(tmp_path, inputs):
    out, suite, model = inputs
    params = generation.gen_params(out, suite, model, engine_max_num_seqs=3)
    result, art = generation.run_eval(tmp_path, out, params, "batch")
    assert result.returncode == 0, result.stderr
    assert checks.postcheck(art) == []
    path = art / "measures.json"
    measures = json.loads(path.read_bytes())
    assert measures["eval.generation"]["batch"] == 3
    measures["eval.generation"]["batch"] = 4
    path.chmod(0o644)
    path.write_text(json.dumps(measures, ensure_ascii=False))
    assert checks.postcheck(art), "resolved params와 다른 배치를 종료 검사가 허용함"
