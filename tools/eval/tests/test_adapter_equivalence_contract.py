# SPDX-License-Identifier: Apache-2.0
"""eval.md §42. 가짜 엔진의 공개 명령과 산출물로 비병합 계약을 확인한다."""

import hashlib
import json
import re
import shutil
import struct
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen_support as gs
from pmodel_eval import checks, cli, genflow, runtime


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tensors(path, shapes, value=b"\x80\x3f"):
    header = {}
    data = bytearray()
    for key, shape in shapes.items():
        start = len(data)
        data.extend(value * (shape[0] * shape[1]))
        header[key] = {"dtype": "BF16", "shape": shape, "data_offsets": [start, len(data)]}
    raw = json.dumps(header).encode()
    raw += b" " * (-len(raw) % 8)
    path.write_bytes(struct.pack("<Q", len(raw)) + raw + data)


def golden_hashes(tmp, out, suite, model, tag, monkeypatch):
    # 실행 때마다 변하는 두 측정원만 고정해 measures.json 전체를 비교한다.
    clock = SimpleNamespace(monotonic=lambda: 1.0)
    monkeypatch.setattr(cli, "time", clock)
    monkeypatch.setattr(genflow, "time", clock)
    monkeypatch.setattr(runtime, "peak_rss_mb", lambda: 64.0)
    monkeypatch.setenv("PMODEL_EVAL_ENGINE", "fake")
    params = tmp / "params.json"
    params.write_text(
        json.dumps(
            {
                "bundle_version": 1,
                "origin": {},
                "recipe": None,
                "outputs": {"results": f"res-{tag}"},
                "params": gs.gen_params(out, suite, model),
            }
        )
    )
    run = tmp / "runs" / tag
    assert (
        cli.main(["evaluate", "--params", str(params), "--out", str(out), "--run-dir", str(run)])
        == 0
    )
    artifact = out / gs.KF.status(run)["results"]
    raw = (artifact / "bundle.json").read_bytes()
    # 값만 비워 칸 순서·공백·개행까지 보존한다.
    raw, count = re.subn(rb'(?m)^(  "derivation_key": ")sha256:[0-9a-f]{64}(",)$', rb"\1\2", raw)
    assert count == 1
    return {
        "bundle.json": hashlib.sha256(raw).hexdigest(),
        "results.jsonl": digest(artifact / "results.jsonl"),
        "measures.json": digest(artifact / "measures.json"),
    }


def test_generation_bytes_without_adapter(tmp_path, monkeypatch):
    out = tmp_path / "out"
    suite = gs.FX.make_suite(out, items=gs.gen_items(5))
    assert golden_hashes(tmp_path, out, suite, gs.make_model(out), "gold", monkeypatch) == GOLD


# 합성 다섯 문항을 병합 전 674afb8에서 생성한 지문. 실행 시간과 최대 메모리는 고정한다.
GOLD = {
    "results.jsonl": "30ebd2e61b084c7c8ad82cede0841c9f13680a1854eaaf6dc71fe83092f88e76",
    "bundle.json": "ea7d608f4773e25641647d5d99aef73d3c974671dffcf996a20fc389795353f3",
    "measures.json": "e9b2dd07b35507c4799472e4fe5b3f38b6a1ae4381c836072a19d4580621f2d7",
}


def make_base(out):
    template = gs.make_model(out)
    layer = "model.layers.0.self_attn.q_proj"

    def write_base(path):
        for name in ("model", "tokenizer"):
            shutil.copytree(template / name, path / name)
        for name in ("checkpoint.json", "tokenizer-audit.json"):
            shutil.copyfile(template / name, path / name)
        tensors(path / "model/model.safetensors", {layer + ".weight": (32, 32)})

    return gs.FX.commit(
        out,
        name="base",
        tool="ckpt",
        type_="checkpoint_hf",
        write=write_base,
        params={},
        parents=[],
        tokenizer_line=gs.LINE,
    )


@pytest.fixture
def inputs(tmp_path):
    out = tmp_path / "out"
    suite = gs.FX.make_suite(out, items=gs.gen_items(64))
    base = make_base(out)
    layer = "model.layers.0.self_attn.q_proj"

    def artifact(name, kind, write):
        return gs.FX.commit(
            out,
            name=name,
            tool="sft",
            type_=kind,
            write=write,
            params={},
            parents=[],
            tokenizer_line=gs.LINE,
        )

    base_id = gs.FX.ref(out, base)["content_id"]

    def write_lora(path, merged):
        for name in ("model", "tokenizer"):
            shutil.copytree(base / name, path / name)
        for name in ("checkpoint.json", "tokenizer-audit.json"):
            shutil.copyfile(base / name, path / name)
        adapter = path / "adapter"
        adapter.mkdir()
        stem = "base_model.model." + layer
        weights = adapter / "adapter_model.safetensors"
        tensors(weights, {stem + ".lora_A.weight": (8, 32), stem + ".lora_B.weight": (32, 8)})
        config = {
            "r": 8,
            "lora_alpha": 16,
            "peft_type": "LORA",
            "target_modules": ["q_proj"],
            "base_model_name_or_path": base_id,
            "lora_dropout": 0.0,
            "bias": "none",
            "task_type": "CAUSAL_LM",
        }
        (adapter / "adapter_config.json").write_text(json.dumps(config))
        meta_path = path / "checkpoint.json"
        meta = json.loads(meta_path.read_bytes())
        meta.update(
            init={"mode": "continued", "from_content_id": base_id},
            training={
                "method": "lora",
                "scale": 2.0,
                "adapter_sha256": digest(weights),
                "lora": {"r": 8, "alpha": 16, "targets": "all_linear", "dropout": 0.0},
            },
        )
        if merged:
            # 기반 1에 전부 1인 두 행렬의 곱 × 16/8을 더하면 17이다.
            tensors(path / "model/model.safetensors", {layer + ".weight": (32, 32)}, b"\x88\x41")
        else:
            meta["format"] = "peft_lora"
            (path / "model/model.safetensors").unlink()
        meta_path.write_text(json.dumps(meta))
        (path / "model/generation_config.json").write_text('{"eos_token_id":257}')

    merged = artifact("final", "checkpoint_native", lambda path: write_lora(path, True))
    adapter = artifact("adapter", "lora_adapter", lambda path: write_lora(path, False))
    return out, suite, base, merged, adapter


def run_check(tmp, inputs, monkeypatch, fault=None):
    out, suite, base, merged, _ = inputs
    run = tmp / "check"
    refs = {
        key: gs.FX.ref(out, path)
        for key, path in (("suite", suite), ("model_base", base), ("model_native", merged))
    }
    env = {"PMODEL_EVAL_ENGINE": "fake"}
    if fault:
        monkeypatch.setitem(env, "PMODEL_EVAL_FAKE_ADAPTER", fault)
    result = gs.KF.run_tool(
        "eval",
        "adaptercheck",
        {
            "bundle_version": 1,
            "origin": {},
            "recipe": None,
            "params": {**refs, "engine": "vllm"},
            "outputs": {"adapter_eq": "contract-check"},
        },
        out,
        run,
        python=Path(sys.executable),
        env=env,
    )
    return result, out / "eval/contract-check"


def approved(tmp, inputs, monkeypatch):
    result, root = run_check(tmp, inputs, monkeypatch)
    assert result.returncode == 0, result.stderr
    (document,) = root.glob("*/adapter_check.json")
    assert json.loads(document.read_bytes())["pass"] is True
    return document


def test_approved_adapter_identity(tmp_path, inputs, monkeypatch):
    document = approved(tmp_path, inputs, monkeypatch)
    out, suite, base, _, adapter = inputs
    params = gs.gen_params(out, suite, base)
    params["model_base"] = params.pop("model")
    params.update(
        adapter=gs.FX.ref(out, adapter),
        adapter_check=gs.FX.ref(out, document.parent),
        adapter_scale=0.5,
    )
    result, artifact = gs.run_eval(tmp_path, out, params, "scaled")
    assert result.returncode == 0, result.stderr
    bundle = json.loads((artifact / "bundle.json").read_bytes())
    details = bundle["adapter"]
    assert bundle["model_content_id"] == details["content_id"] == params["adapter"]["content_id"]
    assert details["base_content_id"] == params["model_base"]["content_id"]
    assert details["check_content_id"] == params["adapter_check"]["content_id"]
    assert details["scale"] == 0.5 and details["effective_scale"] == 1
    assert details["merged"] is False
    assert json.loads((artifact / "measures.json").read_bytes())["eval.adapter"] == details


@pytest.mark.parametrize("fault", ["ignore_scale", "drift", "nondet", "drop_module"])
def test_broken_engine_refused(tmp_path, inputs, monkeypatch, fault):
    result, root = run_check(tmp_path, inputs, monkeypatch, fault)
    assert result.returncode != 0
    documents = list(root.glob("*/adapter_check.json"))
    assert len(documents) == 1, result.stderr
    document = documents[0]
    report = json.loads(document.read_bytes())
    assert report["pass"] is False and report["reasons"]
    assert gs.KF.status(tmp_path / "check")["error_type"] == "adapter_check_failed"


def test_postcheck_recomputes_module_count(tmp_path, inputs, monkeypatch):
    document = approved(tmp_path, inputs, monkeypatch)
    assert checks.postcheck(document.parent) == []
    report = json.loads(document.read_bytes())
    assert report["modules"]["expected"] == report["modules"]["hf"] == 1
    report["modules"]["hf"] = 0
    document.chmod(0o644)
    document.write_text(json.dumps(report))
    problems = checks.postcheck(document.parent)
    assert any("adapter_check.pass_consistent" in problem for problem in problems), problems


def test_unknown_vllm_module_count(inputs, monkeypatch):
    from pmodel_eval import adapterflow  # noqa: PLC0415 — 골든은 어댑터 도입 전 판에서도 실행한다.

    out, suite, base, merged, _ = inputs
    refs = {
        key: gs.FX.ref(out, path)
        for key, path in (("suite", suite), ("model_base", base), ("model_native", merged))
    }
    monkeypatch.setenv("PMODEL_EVAL_ENGINE", "fake")
    plan = adapterflow.precheck({**refs, "engine": "vllm"}, out, name="unknown")
    assert not plan.failures
    generate = adapterflow.run_generation
    note = "엔진 판에서 모듈 수를 제공하지 않음"

    def unknown(plan, items):
        merged, adapter, rerun, _, _, versions = generate(plan, items)
        return merged, adapter, rerun, None, note, versions

    monkeypatch.setattr(adapterflow, "run_generation", unknown)
    report, _, _ = adapterflow.build(plan)
    assert report["modules"] == {"expected": 1, "hf": 1, "vllm": None, "vllm_note": note}
    assert report["pass"] is True and report["reasons"] == []


def test_bundle_adapter_field_presence(tmp_path, inputs, monkeypatch):
    out, suite, base, _, adapter = inputs
    params = gs.gen_params(out, suite, base)
    result, plain = gs.run_eval(tmp_path, out, params, "plain")
    assert result.returncode == 0, result.stderr
    assert "adapter" not in json.loads((plain / "bundle.json").read_bytes())

    document = approved(tmp_path, inputs, monkeypatch)
    params["model_base"] = params.pop("model")
    params.update(adapter=gs.FX.ref(out, adapter), adapter_check=gs.FX.ref(out, document.parent))
    result, adapted = gs.run_eval(tmp_path, out, params, "adapted")
    assert result.returncode == 0, result.stderr
    assert (
        json.loads((adapted / "bundle.json").read_bytes())["adapter"]["content_id"]
        == params["adapter"]["content_id"]
    )
