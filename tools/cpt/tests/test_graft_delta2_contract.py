# SPDX-License-Identifier: Apache-2.0
"""cpt §15.50·§15.51 — 합성 입력의 원소에서 산출과 보고값을 독립 재계산한다."""

import json
import os
import re
import struct
from collections import defaultdict

import numpy as np
import pytest
import test_cpt_graft as harness

gw = harness.gw


def _tensors(artifact):
    result = {}
    for path in (artifact / "model").glob("*.safetensors"):
        data = path.read_bytes()
        start = 8 + struct.unpack_from("<Q", data)[0]
        for name, header in json.loads(data[8:start]).items():
            if name == "__metadata__" or header["dtype"] != "BF16":
                continue
            lo, hi = header["data_offsets"]
            bits = np.frombuffer(data[start + lo : start + hi], dtype="<u2")
            result[name] = (bits.astype("<u4") << 16).view("<f4")
    assert result
    return result


def _check_measure(delta, base, trained, init, output):
    groups = defaultdict(list)
    worst = []
    ratios = 0
    for name, weight in base.items():
        change = trained[name] - weight
        bits = (init[name] + change).view("<u4")
        rounded = ((bits + 32767 + ((bits >> 16) & 1)) >> 16) << 16
        np.testing.assert_array_equal(output[name].view("<u4"), rounded)
        zero = int(np.count_nonzero(change == 0))
        lost = int(np.count_nonzero((change != 0) & (output[name] == init[name])))
        ratios += int(zero < weight.size)
        match = re.match(r"(.*?\.layers\.(\d+))(?=\.|$)", name)
        group = match[1] if match else None
        groups[group].append(
            (
                weight.size,
                zero,
                lost,
                np.sum(weight.astype("d") ** 2),
                np.sum(init[name].astype("d") ** 2),
            )
        )
        worst.append(dict(name=name, lost_share=lost / weight.size, zero_share=zero / weight.size))
    assert delta["ratio_tensors"] == ratios
    assert delta["worst"] == sorted(worst, key=lambda row: (-row["lost_share"], row["name"]))[:5]
    ordered = sorted(
        (g for g in groups if g), key=lambda g: (g.rsplit(".", 1)[0], int(g.rsplit(".", 1)[1]))
    )
    if None in groups:
        ordered.append(None)
    assert [row["group"] for row in delta["by_layer"]] == ordered
    for row in delta["by_layer"]:
        rows = groups[row["group"]]
        size, zero, lost, base_sq, init_sq = map(sum, zip(*rows, strict=True))
        assert (row["tensors"], row["elements"]) == (len(rows), size)
        assert row["zero_share"] == pytest.approx(zero / size)
        assert row["lost_share"] == pytest.approx(lost / size)
        expected = pytest.approx(np.sqrt(init_sq / base_sq)) if base_sq else None
        assert row["init_scale"] == expected
    for key in ("zero_share", "lost_share"):
        layers = delta["by_layer"]
        assert delta[key] == pytest.approx(
            sum(r[key] * r["elements"] for r in layers) / sum(r["elements"] for r in layers)
        )


@pytest.mark.slow
def test_delta_report(gw, tmp_path):
    root = harness._root(gw, "contract-report")
    trained, base, init = (harness.C3._in(root, gw[k]) for k in ("full", "ia", "ib"))
    harness.C3._ok(harness._graft_delta(root, tmp_path, trained, base, init))
    artifact = root / harness.C3._status(tmp_path)["final"]
    delta = json.loads((artifact / "measures.json").read_bytes())["cpt.graft"]["delta"]
    _check_measure(delta, *map(_tensors, (base, trained, init, artifact)))


def test_layer_groups():
    for name, expected in [
        ("text.layers.10.layers.2.w", "text.layers.10"),
        ("vision.layers.2", "vision.layers.2"),
        ("text.layers.2x.w", None),
        ("embed", None),
    ]:
        assert harness.graft.layer_group(name) == expected


@pytest.mark.slow
def test_adapter_dtype_precheck(gw, tmp_path):
    root = harness._root(gw, "contract-dtype")
    adapter, init = (harness.C3._in(root, gw[k]) for k in ("lora", "ib"))
    harness.C3._ok(harness._graft(root, tmp_path / "good", adapter, init, precheck_only=True))
    for shard in (init / "model").glob("*.safetensors"):
        data = shard.read_bytes()
        start = 8 + struct.unpack_from("<Q", data)[0]
        header = json.loads(data[8:start])
        names = [n for n in header if n.endswith(".q_proj.weight")]
        if names:
            header[names[0]]["dtype"] = "F16"
            encoded = json.dumps(header).encode()
            encoded += b" " * (-len(encoded) % 8)
            shard.unlink()
            shard.write_bytes(struct.pack("<Q", len(encoded)) + encoded + data[start:])
            break
    else:
        pytest.fail("질의 투영 층이 없는 합성 입력")
    run = tmp_path / "bad"
    result = harness._graft(root, run, adapter, init, precheck_only=True)
    assert ("edges.graft_fit", "graft_input_invalid") in harness._fails(result, run)
    assert not (root / "cpt" / "g-on-b").exists()


@pytest.mark.slow
def test_adapter_golden(gw, tmp_path):
    root = harness._root(gw, "contract-golden")
    adapter, init = (harness.C3._in(root, gw[k]) for k in ("lora", "ib"))
    harness.C3._ok(harness._graft(root, tmp_path, adapter, init))
    artifact = root / harness.C3._status(tmp_path)["final"]
    cid = json.loads((artifact / "manifest.json").read_bytes())["content_id"]
    assert cid == "merkle:sha256:8c3b2c94f43512cd1a5e633d0c028d7056460ed062a74de27badafb32b2988aa"
    report = json.loads((artifact / "measures.json").read_bytes())["cpt.graft"]
    assert "delta" not in report


@pytest.mark.slow
def test_postcheck_recomputes(gw, tmp_path, monkeypatch):
    root = harness._root(gw, "contract-recompute")
    inputs = [harness.C3._in(root, gw[k]) for k in ("full", "ia", "ib")]
    monkeypatch.setenv("PMODEL_CPT_BREAK", "graft_break:delta_half")
    result = harness._graft_delta(
        root, tmp_path, *inputs, env={"PMODEL_CPT_BREAK": os.environ["PMODEL_CPT_BREAK"]}
    )
    assert result.returncode != 0
    status = harness.C3._status(tmp_path)
    assert status["error_type"] == "postcheck_failed"
    assert "cpt.delta_merged" in status["message"]


def test_report_negative_control(monkeypatch):
    """손으로 계산한 골든과 원소 재계산이 맞고, 순위·결측·바이트 변조는 잡힌다."""
    names = ["m.layers.2.a", "m.layers.10.a", "embed"]
    base = {n: np.ones(i + 1, dtype="<f4") for i, n in enumerate(names)}
    init = {n: a.copy() for n, a in base.items()}
    trained = {n: a.copy() for n, a in base.items()}
    trained[names[0]][0] = 1.5
    init[names[0]][0] = 256
    output = {n: a.copy() for n, a in init.items()}
    layers = [
        dict(
            group=g,
            tensors=1,
            elements=i + 1,
            zero_share=float(i != 0),
            lost_share=float(i == 0),
            init_scale=1 if i else 256,
        )
        for i, g in enumerate(["m.layers.2", "m.layers.10", None])
    ]
    report = dict(
        ratio_tensors=1,
        by_layer=layers,
        zero_share=5 / 6,
        lost_share=1 / 6,
        worst=[
            dict(name=n, lost_share=float(n == names[0]), zero_share=float(n != names[0]))
            for n in [names[0], names[2], names[1]]
        ],
    )
    _check_measure(report, base, trained, init, output)
    for key, bad in [
        ("ratio_tensors", None),
        ("worst", report["worst"][::-1]),
        ("by_layer", layers[::-1]),
        ("lost_share", 1 / 3),
    ]:
        with monkeypatch.context() as patch:
            patch.setitem(report, key, bad)
            with pytest.raises(AssertionError):
                _check_measure(report, base, trained, init, output)
    output[names[0]][0] = 258
    with pytest.raises(AssertionError):
        _check_measure(report, base, trained, init, output)
