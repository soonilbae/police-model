# SPDX-License-Identifier: Apache-2.0
"""eval §42 · D2-0923 독립 계약 시험. 모든 입력은 임시 폴더에 합성한다."""

import hashlib
import json
import shutil
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen_support as gs
from pmodel_eval import checks
from test_adapter_equivalence_contract import golden_hashes, make_base


def read(path):
    return json.loads(path.read_bytes())


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def make_training_output(out, base, merged):
    base_id = gs.FX.ref(out, base)["content_id"]

    def populate(path):
        for name in ("model", "tokenizer"):
            shutil.copytree(base / name, path / name)
        if not merged:
            (path / "model/model.safetensors").unlink()
        shutil.copy(base / "tokenizer-audit.json", path)
        folder = path / "adapter"
        folder.mkdir()
        rank, alpha = 8, 16
        write(
            folder / "adapter_config.json",
            {
                "peft_type": "LORA",
                "r": rank,
                "lora_alpha": alpha,
                "base_model_name_or_path": base_id,
                "target_modules": ["q_proj"],
                "bias": "none",
                "lora_dropout": 0.0,
            },
        )
        header = {"__metadata__": {"format": "pt"}}
        width = rank * 32 * 2
        for i, (side, shape) in enumerate([("A", [rank, 32]), ("B", [32, rank])]):
            key = f"base_model.model.model.layers.0.self_attn.q_proj.lora_{side}.weight"
            header[key] = {
                "dtype": "BF16",
                "shape": shape,
                "data_offsets": [i * width, (i + 1) * width],
            }
        raw = json.dumps(header).encode()
        raw += b" " * (-len(raw) % 8)
        data = struct.pack("<Q", len(raw)) + raw + bytes.fromhex("803f") * width
        (folder / "adapter_model.safetensors").write_bytes(data)
        meta = read(base / "checkpoint.json")
        meta.update(
            init={"mode": "continued", "from_content_id": base_id},
            training={
                "kind": "sft",
                "method": "lora",
                "scale": alpha / rank,
                "adapter_sha256": hashlib.sha256(data).hexdigest(),
                "lora": {"r": rank, "alpha": alpha, "targets": "all_linear", "dropout": 0},
            },
        )
        if not merged:
            meta["format"] = "peft_lora"
        write(path / "checkpoint.json", meta)

    return gs.FX.commit(
        out,
        tool="sft",
        name="final" if merged else "adapter",
        type_="checkpoint_native" if merged else "lora_adapter",
        command="train" if merged else "train-adapter",
        write=populate,
        tokenizer_line=gs.LINE,
        params={"merged": merged},
        parents=[],
    )


@pytest.fixture
def inputs(tmp_path):
    out = tmp_path / "out"
    suite = gs.FX.make_suite(out, name="suite", items=gs.gen_items(64))
    return out, suite, make_base(out)


def run_check(tmp_path, inputs):
    out, suite, base = inputs
    merged = make_training_output(out, base, True)
    params = {
        k: gs.FX.ref(out, p)
        for k, p in [("model_base", base), ("model_native", merged), ("suite", suite)]
    }
    params["engine"] = "vllm"
    bundle = {
        "bundle_version": 1,
        "origin": {},
        "recipe": None,
        "outputs": {"adapter_eq": "check"},
        "params": params,
    }
    run = tmp_path / "check"
    result = gs.KF.run_tool(
        "eval",
        "adaptercheck",
        bundle,
        out,
        run,
        python=Path(sys.executable),
        env={"PMODEL_EVAL_ENGINE": "fake"},
    )
    return result, run


@pytest.fixture
def approved(tmp_path, inputs):
    result, run = run_check(tmp_path, inputs)
    assert result.returncode == 0, result.stderr
    return inputs[0] / gs.KF.status(run)["adapter_eq"]


def test_insufficient_items(tmp_path, inputs):
    out, _, base = inputs
    suite = gs.FX.make_suite(out, name="short", items=gs.gen_items(49))
    result, run = run_check(tmp_path, (out, suite, base))
    assert (run / "status.json").is_file(), result.stderr
    assert result.returncode != 0
    assert gs.KF.status(run)["error_type"] == "adapter_check_failed"
    (path,) = (out / "eval/check").glob("*/adapter_check.json")
    record = read(path)
    assert record["pass"] is False and record["reasons"]
    assert record["likelihood"]["n_wide"] <= 49


def test_adapter_scale_and_identity(tmp_path, inputs, approved):
    out, suite, base = inputs
    adapter = make_training_output(out, base, False)
    params = gs.gen_params(out, suite, base)
    del params["model"]
    for key, path in [("model_base", base), ("adapter", adapter), ("adapter_check", approved)]:
        params[key] = gs.FX.ref(out, path)
    keys = set()
    for scale in (1.0, 0.5):
        if scale != 1:
            params["adapter_scale"] = scale
        result, art = gs.run_eval(tmp_path, out, params, str(scale).replace(".", "-"))
        assert result.returncode == 0, result.stderr
        bundle = read(art / "bundle.json")
        record = bundle["adapter"]
        assert bundle["model_content_id"] == record["content_id"] == params["adapter"]["content_id"]
        assert record["base_content_id"] == params["model_base"]["content_id"]
        assert record["check_content_id"] == params["adapter_check"]["content_id"]
        assert record["merged"] is False
        assert (record["scale"], record["effective_scale"]) == (scale, scale * 2)
        assert read(art / "measures.json")["eval.adapter"] == record
        keys.add(read(art / "manifest.json")["derivation_key"])
    assert len(keys) == 2


@pytest.mark.parametrize(
    "group,field,value",
    [
        ("likelihood", "n_wide", 49),
        ("likelihood", "agree_wide", 0.98),
        ("generation", "first_token_agree", 0.89),
        ("generation", "rerun_identical", False),
        ("modules", "hf", 0),
        ("modules", "vllm", 0),
    ],
)
def test_check_recomputes_pass(approved, tmp_path, group, field, value, monkeypatch):
    art = tmp_path / "copy"
    shutil.copytree(approved, art)
    assert checks.postcheck(art) == []
    path = art / "adapter_check.json"
    record = read(path)
    assert record["pass"] is True
    record[group][field] = value
    path.chmod(0o644)
    write(path, record)
    # 요약과 측정값을 함께 바꿔 단순 복사 대조로는 통과할 수 없게 한다.
    measure_path = art / "measures.json"
    measures = read(measure_path)
    if group in measures["eval.adapter_check"]:
        measures["eval.adapter_check"][group][field] = value
    measure_path.chmod(0o644)
    write(measure_path, measures)

    def require_detection():
        assert any("adapter_check.pass_consistent" in str(p) for p in checks.postcheck(art)), (
            "판정 재계산 누락"
        )

    require_detection()
    real_postcheck = checks.postcheck
    monkeypatch.setattr(
        checks,
        "postcheck",
        lambda path: [
            p for p in real_postcheck(path) if "adapter_check.pass_consistent" not in str(p)
        ],
    )
    with pytest.raises(AssertionError, match="판정 재계산 누락"):
        require_detection()


def test_scale_requires_adapter(tmp_path, inputs):
    out, suite, base = inputs
    params = gs.gen_params(out, suite, base, adapter_scale=0.5)
    result, art = gs.run_eval(tmp_path, out, params, "scale")
    assert result.returncode != 0 and art is None
    assert gs.KF.status(tmp_path / "runs/scale")["error_type"] == "param_invalid"
    assert "inputs.adapter_pair" in (tmp_path / "runs/scale/status.json").read_text()


def test_legacy_bytes(tmp_path, monkeypatch):
    out = tmp_path / "out"
    suite = gs.FX.make_suite(out, name="suite", items=gs.gen_items(64))
    assert golden_hashes(tmp_path, out, suite, gs.make_model(out), "legacy", monkeypatch) == LEGACY


LEGACY = {
    "bundle.json": "baae6c9f2e5c826e496c1032505b8c27771f00f29c5a4a7b48e8c3109b7437d5",
    "results.jsonl": "1cadf8323873356b2c0afe6b61d9bdeef90bb29cfaa9348f98adfa51af7b45a6",
    "measures.json": "befc0e17d2f307ccff814c9c669cb42a63f88321aa4fe6b32346916eb7dcf529",
}
