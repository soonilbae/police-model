# SPDX-License-Identifier: Apache-2.0
"""§15.48 이식 결과를 세 입력과 산출 파일에서 독립적으로 확인한다."""

import json
import os
import shutil
import signal
import struct
import subprocess

import numpy as np
import pytest
import test_cpt_graft as harness

gw = harness.gw
pytestmark = pytest.mark.slow


def _shards(artifact):
    headers = {}
    tensors = {}
    for path in (artifact / "model").glob("*.safetensors"):
        data = path.read_bytes()
        start = 8 + struct.unpack_from("<Q", data)[0]
        headers[path.name] = data[:start]
        for name, entry in json.loads(data[8:start]).items():
            if name != "__metadata__":
                lo, hi = entry["data_offsets"]
                assert name not in tensors
                tensors[name] = entry["dtype"], data[start + lo : start + hi]
    assert tensors
    return headers, tensors


def _fp32(raw):
    return (np.frombuffer(raw, "<u2").astype("<u4") << 16).view("<f4")


def test_delta_bytes_and_tamper(gw, tmp_path):
    root = harness._root(gw, "independent-bytes")
    trained, base, init = [harness.C3._in(root, gw[k]) for k in ("full", "ia", "ib")]
    harness.C3._ok(harness._graft_delta(root, tmp_path, trained, base, init))
    art = root / harness.C3._status(tmp_path)["final"]
    heads, output = _shards(art)
    init_heads, initial = _shards(init)
    assert heads == init_heads
    learned, original = [_shards(a)[1] for a in (trained, base)]
    assert output.keys() == initial.keys() == learned.keys() == original.keys()
    zero = lost = count = merged = 0
    for name, (dtype, raw) in initial.items():
        expected = raw
        if dtype == "BF16":
            delta = _fp32(learned[name][1]) - _fp32(original[name][1])
            bits = (_fp32(raw) + delta).view("<u4")
            rounded = ((bits + 0x7FFF + ((bits >> 16) & 1)) >> 16).astype("<u2")
            expected = rounded.tobytes()
            zero += np.count_nonzero(delta == 0)
            lost += np.count_nonzero((delta != 0) & (rounded == np.frombuffer(raw, "<u2")))
            count += delta.size
            merged += 1
        assert output[name] == (dtype, expected), name
    report = json.loads((art / "measures.json").read_bytes())["cpt.graft"]
    assert report["tensors_merged"] == merged > 0
    assert report["tensors_copied"] == len(initial) - merged
    assert report["identity_mismatch"] == 0
    for key, numerator in (("zero_share", zero), ("lost_share", lost)):
        assert report["delta"][key] == pytest.approx(numerator / count)
    assert not (art / "adapter").exists()
    for rel in ("model/config.json", "tokenizer/tokenizer.json", "tokenizer/tokenizer_config.json"):
        assert (art / rel).read_bytes() == (init / rel).read_bytes()
    meta = json.loads((art / "checkpoint.json").read_bytes())
    source = json.loads((trained / "checkpoint.json").read_bytes())
    assert [meta[k] for k in ("step", "tokens_seen")] == [
        source[k] for k in ("step", "tokens_seen")
    ]
    assert meta["training"]["graft"] == {
        "mode": "delta",
        "trained_from": json.loads((trained / "manifest.json").read_bytes())["content_id"],
        "base": json.loads((base / "manifest.json").read_bytes())["content_id"],
    }
    shard = next((art / "model").glob("*.safetensors"))
    data = bytearray(shard.read_bytes())
    data[-1] ^= 1
    shard.unlink()
    shard.write_bytes(data)
    result = subprocess.run(
        [harness.KF.TRAIN_PY, "-P", "-m", "pmodel_cpt", "postcheck", art],
        env={**os.environ, "PYTHONPATH": str(harness.HERE.parent / "src")},
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "cpt.delta_merged" in result.stdout + result.stderr


def test_half_delta_rejected(gw, tmp_path, monkeypatch):
    root = harness._root(gw, "independent-half")
    inputs = [harness.C3._in(root, gw[k]) for k in ("full", "ia", "ib")]
    monkeypatch.setenv("PMODEL_CPT_BREAK", "graft_break:delta_half")
    result = harness._graft_delta(
        root,
        tmp_path,
        *inputs,
        env={
            "PMODEL_CPT_BREAK": os.environ["PMODEL_CPT_BREAK"],
        },
    )
    assert result.returncode != 0
    status = harness.C3._status(tmp_path)
    assert status["error_type"] == "postcheck_failed"
    assert "cpt.delta_merged" in status["message"]
    assert not list((root / "cpt/gd-on-b").glob("*/manifest.json"))


@pytest.mark.parametrize(
    ("roles", "check"),
    [
        (("lora", "ia", "ib"), "inputs.trained_full"),
        (("full", "ib", "ia"), "edges.delta_base_is_trained_init"),
        (("full", "ia", "ia"), "edges.graft_other_init"),
        (("full", "ia", "iw"), "edges.delta_fit"),
        (("full", "ia", "isw"), "edges.delta_fit"),
    ],
)
def test_delta_input_gate(gw, tmp_path, roles, check):
    root = harness._root(gw, "independent-gate")
    inputs = [harness.C3._in(root, gw[k]) for k in roles]
    result = harness._graft_delta(root, tmp_path, *inputs, precheck_only=True)
    assert (check, "graft_input_invalid") in harness._fails(result, tmp_path)


def test_delta_recovery(gw, tmp_path):
    identities = []
    for index in range(2):
        root = harness._root(gw, f"independent-recovery-{index}")
        inputs = [harness.C3._in(root, gw[k]) for k in ("full", "ia", "ib")]
        if index:
            result = harness._graft_delta(
                root,
                tmp_path / "interrupted",
                *inputs,
                env={"PMODEL_CPT_BREAK": "graft_break:kill_after_shard:1"},
            )
            assert result.returncode == -signal.SIGKILL
            assert not (root / "cpt/gd-on-b").exists()
        run = tmp_path / str(index)
        harness.C3._ok(harness._graft_delta(root, run, *inputs))
        artifact = root / harness.C3._status(run)["final"]
        identities.append(json.loads((artifact / "manifest.json").read_bytes())["content_id"])
    assert identities[0] == identities[1]


def test_adapter_bytes(gw, tmp_path):
    root = harness._root(gw, "independent-adapter")
    adapter, init = [harness.C3._in(root, gw[k]) for k in ("lora", "ib")]
    harness.C3._ok(harness._graft(root, tmp_path, adapter, init))
    artifact = root / harness.C3._status(tmp_path)["final"]
    identity = json.loads((artifact / "manifest.json").read_bytes())["content_id"]
    assert (
        identity == "merkle:sha256:8c3b2c94f43512cd1a5e633d0c028d7056460ed062a74de27badafb32b2988aa"
    )
    assert "delta" not in json.loads((artifact / "measures.json").read_bytes())["cpt.graft"]


@pytest.mark.parametrize("change", ["config", "tensor_name"])
def test_delta_fit_rejects_one_change(gw, tmp_path, change):
    root = harness._root(gw, f"independent-{change}")
    trained, base, init = [harness.C3._in(root, gw[k]) for k in ("full", "ia", "ib")]
    if change == "config":
        path = init / "model/config.json"
        config = json.loads(path.read_bytes())
        config["hidden_size"] += 1
        changed = json.dumps(config).encode()
    else:
        path = next((init / "model").glob("*.safetensors"))
        data = path.read_bytes()
        start = 8 + struct.unpack_from("<Q", data)[0]
        header = json.loads(data[8:start])
        name = next(k for k in header if k != "__metadata__")
        header[name + "_changed"] = header.pop(name)
        encoded = json.dumps(header).encode()
        encoded += b" " * (-len(encoded) % 8)
        changed = struct.pack("<Q", len(encoded)) + encoded + data[start:]
    path.unlink()
    path.write_bytes(changed)
    result = harness._graft_delta(root, tmp_path, trained, base, init, precheck_only=True)
    assert ("edges.delta_fit", "graft_input_invalid") in harness._fails(result, tmp_path)


@pytest.mark.parametrize("roles", [(), ("trained",), ("base",), ("trained", "base", "adapter")])
def test_ambiguous_inputs(gw, tmp_path, roles):
    root = harness._root(gw, "independent-roles")
    keys = {"init": "ib", "trained": "full", "base": "ia", "adapter": "lora"}
    params = {
        role: harness.FX.ref(root, harness.C3._in(root, gw[keys[role]]))
        for role in ("init", *roles)
    }
    bundle = {
        "bundle_version": 1,
        "origin": {},
        "recipe": None,
        "outputs": {"final": "invalid-roles"},
        "params": params,
    }
    path = tmp_path / "params.json"
    path.write_text(json.dumps(bundle))
    result = subprocess.run(
        [
            harness.KF.TRAIN_PY,
            "-P",
            "-m",
            "pmodel_cpt",
            "graft",
            "--params",
            path,
            "--out",
            root,
            "--run-dir",
            tmp_path,
            "--precheck-only",
        ],
        env={**os.environ, "PYTHONPATH": str(harness.HERE.parent / "src")},
        capture_output=True,
        text=True,
    )
    assert ("params.command_fit", "graft_input_invalid") in harness._fails(result, tmp_path)


def _five_element_checkpoint(root, src, role, values, base_id=None):
    """합성 모델에 경계값 다섯을 넣고 샤드 구성을 바꾼 뒤 출처를 다시 기록한다."""

    def write(dest):
        shutil.copytree(
            src,
            dest,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns(
                "manifest.json", "resolved_config.yaml", "measures.json", "logs"
            ),
        )
        model = dest / "model"
        for path in model.glob("*.safetensors*"):
            path.unlink()
        _, source = _shards(src)
        tensors = {}
        for path in sorted((src / "model").glob("*.safetensors")):
            data = path.read_bytes()
            start = 8 + struct.unpack_from("<Q", data)[0]
            for name, item in json.loads(data[8:start]).items():
                if name == "__metadata__":
                    continue
                dtype, raw = source[name]
                if name == "model.norm.weight":
                    dtype = "I32"
                    value = {"base": 2, "trained": 3, "init": 9}[role]
                    raw = np.full(item["shape"], value, dtype="<i4").tobytes()
                elif dtype == "BF16":
                    weights = np.ones(len(raw) // 2, dtype="<f4")
                    if name == "model.embed_tokens.weight":
                        weights[:5] = values
                    raw = (weights.view("<u4") >> 16).astype("<u2").tobytes()
                tensors[name] = dtype, item["shape"], raw
        names = sorted(tensors)
        groups = [names] if role == "init" else [names[::2], names[1::2]]
        index = {}
        for group, members in enumerate(groups):
            header = {}
            payload = bytearray()
            filename = f"part-{group}.safetensors"
            for name in members:
                dtype, shape, data = tensors[name]
                header[name] = dict(
                    dtype=dtype, shape=shape, data_offsets=[len(payload), len(payload) + len(data)]
                )
                payload.extend(data)
                index[name] = filename
            encoded = json.dumps(header).encode()
            encoded += b" " * (-len(encoded) % 8)
            (model / filename).write_bytes(struct.pack("<Q", len(encoded)) + encoded + payload)
        (model / "model.safetensors.index.json").write_text(
            json.dumps(
                {
                    "metadata": {"total_size": sum(len(data) for _, _, data in tensors.values())},
                    "weight_map": index,
                }
            )
        )
        if base_id:
            path = dest / "checkpoint.json"
            meta = json.loads(path.read_bytes())
            meta["init"]["from_content_id"] = base_id
            path.write_text(json.dumps(meta))

    manifest = json.loads((src / "manifest.json").read_bytes())
    return harness.FX.commit(
        root,
        tool=manifest["producer"]["tool"],
        name=f"five-{role}",
        type_=manifest["type"],
        params={"role": role},
        write=write,
        parents=[],
        tokenizer_line=manifest["tokenizer_line"],
    )


def test_five_element_golden(gw, tmp_path):
    root = harness._root(gw, "independent-five")
    base = _five_element_checkpoint(root, gw["ia"], "base", [1, 1, 0, 0.5, 1])
    trained = _five_element_checkpoint(
        root,
        gw["full"],
        "trained",
        [2, 2, 256, 256, 1],
        json.loads((base / "manifest.json").read_bytes())["content_id"],
    )
    init = _five_element_checkpoint(root, gw["ib"], "init", [256, 258, -256, -256, 7])
    harness.C3._ok(harness._graft_delta(root, tmp_path, trained, base, init))
    artifact = root / harness.C3._status(tmp_path)["final"]
    heads, output = _shards(artifact)
    assert heads == _shards(init)[0]
    name = "model.embed_tokens.weight"
    assert output[name][1][:10] == struct.pack("<5H", 17280, 17282, 0, 48896, 16608)
    dtype, buffer = output["model.norm.weight"]
    assert dtype == "I32" and np.all(np.frombuffer(buffer, "<i4") == 9)
    count = sum(len(data) // 2 for dtype, data in output.values() if dtype == "BF16")
    report = json.loads((artifact / "measures.json").read_bytes())["cpt.graft"]
    assert report["delta"]["zero_share"] == pytest.approx((count - 4) / count)
    assert report["delta"]["lost_share"] == pytest.approx(1 / count)
