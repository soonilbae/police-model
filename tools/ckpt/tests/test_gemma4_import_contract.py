# SPDX-License-Identifier: Apache-2.0
"""ckpt §14.9 — 독립 합성 스냅숏에서 텍스트 가중치와 판정을 확인한다."""

import hashlib
import inspect
import json
import os
import re
import shutil
import struct
import subprocess
from pathlib import Path

import ckpt_fx as FX
import gate_fx as GX
import pytest
from pmodel_ckpt import adapters, probes, stfile
from test_ckpt_chain import Chain

HERE = Path(__file__).resolve().parent
REPO = "pmodel-test/contract-tower"
REV = "7" * 40
PREFIX = "model.language_model."
BRANCHES = ("vision_tower", "embed_vision", "audio_tower", "embed_audio")


def make_snapshot(path):
    import torch  # noqa: PLC0415 — 합성 모델 생성 환경에서만 적재
    from fx_models import write_common  # noqa: PLC0415 — 합성 모델 생성 환경에서만 적재
    from transformers import (  # noqa: PLC0415 — 합성 모델 생성 환경에서만 적재
        Gemma4Config,
        Gemma4ForConditionalGeneration,
    )

    torch.manual_seed(47)
    write_common(path)
    cfg = Gemma4Config(
        text_config=dict(
            vocab_size=258,
            hidden_size=32,
            intermediate_size=48,
            num_hidden_layers=2,
            num_attention_heads=2,
            num_key_value_heads=1,
            head_dim=16,
            layer_types=["sliding_attention", "full_attention"],
            hidden_size_per_layer_input=0,
            vocab_size_per_layer_input=258,
            pad_token_id=256,
            eos_token_id=257,
            bos_token_id=256,
        ),
        vision_config=dict(
            hidden_size=16,
            intermediate_size=32,
            num_hidden_layers=1,
            num_attention_heads=1,
            num_key_value_heads=1,
            head_dim=16,
            position_embedding_size=16,
            patch_size=4,
        ),
        audio_config=None,
    )
    Gemma4ForConditionalGeneration(cfg).save_pretrained(path)
    tok = path / "tokenizer_config.json"
    tok.write_text(
        json.dumps(
            {
                **json.loads(tok.read_bytes()),
                "bos_token": "<|endoftext|>",
                "tokenizer_class": "PreTrainedTokenizerFast",
                "chat_template": "{{ bos_token }}{{ messages[0]['content'] }}",
            }
        )
    )


def tensor_bytes(path):
    result = {}
    for shard in path.glob("*.safetensors"):
        data = shard.read_bytes()
        (size,) = struct.unpack("<Q", data[:8])
        for key, info in json.loads(data[8 : 8 + size]).items():
            if key != "__metadata__":
                start, end = info["data_offsets"]
                assert key not in result
                result[key] = (
                    info["shape"],
                    info["dtype"],
                    data[8 + size + start : 8 + size + end],
                )
    assert result
    return result


@pytest.fixture(scope="module")
def snapshot(tmp_path_factory):
    if not FX.TRAIN_PY.is_file():
        pytest.skip("train-hf 인터프리터 없음")
    root = tmp_path_factory.mktemp("tower")
    snap = root / "remote" / REPO.replace("/", "--") / REV
    code = (
        "import sys; from pathlib import Path; "
        "sys.path[:0] = sys.argv[1:3]; "
        "import json\n" + inspect.getsource(make_snapshot) + "\nmake_snapshot(Path(sys.argv[3]))"
    )
    subprocess.run(
        [str(FX.TRAIN_PY), "-I", "-c", code, str(HERE), str(HERE.parent / "src"), str(snap)],
        check=True,
        timeout=90,
    )
    return root, snap


@pytest.fixture
def harness(tmp_path, monkeypatch, snapshot, request):
    root, snap = snapshot
    mutation = getattr(request, "param", None)
    if mutation:
        relative = snap.relative_to(root)
        root = tmp_path / "damaged"
        snap = shutil.copytree(snap, root / relative)
        code = """
import sys
from safetensors.torch import load_file, save_file
path, mutation = sys.argv[1:]
weights = load_file(path)
name = "model.language_model.norm.weight"
if mutation == "missing":
    del weights[name]
else:
    weights[name] = weights[name][:-1].contiguous()
save_file(weights, path, metadata={"format": "pt"})
"""
        (shard,) = snap.glob("*.safetensors")
        subprocess.run(
            [str(FX.TRAIN_PY), "-I", "-c", code, str(shard), mutation], check=True, timeout=30
        )
    chain = Chain(tmp_path, tmp_path / "out", tmp_path / "cache", root, monkeypatch)
    chain.out.mkdir()
    rc, status = chain.fetch(
        "tower",
        REPO,
        REV,
        arch="gemma4",
        kind="instruct",
        chat_template="from_tokenizer",
        use="baseline",
        tokenizer=None,
    )
    assert rc == 0, status

    def run(pre=None, **over):
        run_dir = tmp_path / "import"
        result = GX.run_ckpt(
            "import",
            chain.params("tower", **over),
            chain.out,
            run_dir,
            chain.cache,
            outputs={"checkpoint": "body", "tokenizer": "tok"},
            pre=pre,
        )
        assert (run_dir / "status.json").is_file(), result.stderr
        return result.returncode, FX.status(run_dir)

    return chain, snap, run


def test_adapter_selects_only_declared_branches():
    ad = adapters.get("gemma4")
    assert ad is not None, "gemma4 어댑터 누락"
    assert (ad.model_types, ad.text_config_key, ad.text_class, ad.reference_class) == (
        ("gemma4",),
        "text_config",
        "Gemma4ForCausalLM",
        "Gemma4ForConditionalGeneration",
    )
    for branch in BRANCHES:
        assert ad.is_dropped(f"model.{branch}.weight")
        assert not ad.is_dropped(f"model.{branch}_extra.weight")


@pytest.mark.slow
def test_import_matches_source_bytes(harness):
    chain, snap, run = harness
    rc, status = run()
    assert rc == 0, status
    ck = chain.out / status["checkpoint"]
    source = tensor_bytes(snap)
    for branch in BRANCHES[:2]:
        assert any(k.startswith(f"model.{branch}.") for k in source)
    golden = {"model." + k[len(PREFIX) :]: v for k, v in source.items() if k.startswith(PREFIX)}
    assert golden and tensor_bytes(ck / "model") == golden
    cfg = json.loads((ck / "model/config.json").read_bytes())
    assert (cfg["model_type"], cfg["architectures"]) == ("gemma4_text", ["Gemma4ForCausalLM"])
    meta = json.loads((ck / "checkpoint.json").read_bytes())
    assert meta["bos"]["prefix_ids"] == [256] and meta["bos"]["source"] == "chat_template_head"
    assert meta["roundtrip"]["reload_exact"] is True
    assert 0 <= meta["roundtrip"]["max_ref_diff"] <= probes.TOL_REF
    patterns = meta["text_body"]["dropped_patterns"]
    for key in source:
        if key.startswith(("model.vision_tower.", "model.embed_vision.")):
            assert any(re.match(pattern, key) for pattern in patterns)


@pytest.mark.slow
@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ("rename=()", "빠진 키"),
        (
            "drop=tuple(p for p in ad.drop if not re.match(p, 'model.vision_tower.weight'))",
            "남는 키",
        ),
    ],
)
def test_disabled_rule_rejects_import(harness, change, reason):
    chain, _, run = harness
    pre = (
        "import dataclasses, re; from pmodel_ckpt import adapters; "
        "ad = adapters.ADAPTERS.get('gemma4'); "
        f"ad and adapters.ADAPTERS.update(gemma4=dataclasses.replace(ad, {change}))"
    )
    rc, status = run(pre)
    assert rc == 2 and status["error_type"] == "model_roundtrip_failed", status
    assert reason in status["message"]
    assert not list((chain.out / "ckpt" / "body").rglob("manifest.json"))


@pytest.mark.slow
def test_postcheck_recounts_after_tampering(harness):
    chain, _, run = harness
    rc, status = run()
    assert rc == 0, status
    ck = chain.out / status["checkpoint"]

    def verify():
        return subprocess.run(
            [str(FX.TRAIN_PY), "-m", "pmodel_ckpt", "postcheck", str(ck)],
            env={
                **os.environ,
                "PYTHONPATH": os.pathsep.join([str(HERE.parent / "src"), str(GX.NETBLOCK_DIR)]),
                "HF_HUB_OFFLINE": "1",
                "HF_HUB_CACHE": str(chain.cache),
            },
            capture_output=True,
            text=True,
            timeout=90,
        )

    clean = verify()
    assert clean.returncode == 0, clean.stdout + clean.stderr
    record = ck / "checkpoint.json"
    meta = json.loads(record.read_bytes())
    body = meta["text_body"]
    body["params_text"] += 1
    body["params_dropped"] -= 1
    record.write_text(json.dumps(meta))
    bad = verify()
    assert bad.returncode != 0 and "ckpt.params_recount" in bad.stdout + bad.stderr


@pytest.mark.parametrize(
    ("arch", "prefix", "discard"),
    [
        ("qwen3", "model.", ()),
        ("qwen3_5", PREFIX, ("model.visual.weight", "mtp.weight")),
        ("gemma4_unified", PREFIX, ("model.vision_embedder.weight", "model.embed_audio.weight")),
    ],
)
def test_legacy_shard_bytes(tmp_path, arch, prefix, discard):
    """같은 두 바이트를 담은 판 2 몸통 샤드를 고정한다."""

    raw = tmp_path / "raw"
    raw.write_bytes(b"\x80\x3f" + b"\xff\xff" * len(discard))
    names = (prefix + "norm.weight", *discard)
    refs = {
        k: stfile.TensorRef(k, raw, "BF16", (1,), 2 * i, 2 * i + 2) for i, k in enumerate(names)
    }
    part = stfile.partition(refs, adapters.get(arch))
    assert set(part.dropped) == set(discard)
    out = tmp_path / "model"
    shards = stfile.write_shards(part.kept, out, shard_bytes=1024)
    assert shards["files"] == ["model.safetensors"]
    digest = hashlib.sha256((out / "model.safetensors").read_bytes()).hexdigest()
    assert digest == "efbe3b33cb20a43ebddc0f684d050cc627ce81f665fce6f7b73e392f8da1c718"


@pytest.mark.slow
def test_mismatched_declaration(harness):
    _, _, run = harness
    rc, status = run(arch="gemma4_unified")
    assert rc == 2 and status["error_type"] == "arch_declaration_mismatch", status


@pytest.mark.slow
@pytest.mark.parametrize("harness", ["missing", "shape"], indirect=True)
def test_damaged_text_tensor_rejected(harness):
    chain, _, run = harness
    rc, status = run()
    assert rc == 2 and status["error_type"] == "model_roundtrip_failed", status
    assert not list((chain.out / "ckpt" / "body").rglob("manifest.json"))
