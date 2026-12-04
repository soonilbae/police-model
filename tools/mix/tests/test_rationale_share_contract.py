# SPDX-License-Identifier: Apache-2.0
"""mix §52 독립 계약 시험. 합성 답 줄 열 개의 토큰 수로 기대값을 정한다."""

import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
import test_mix_ovl as overlay
from pmodel_mix import ovmix
from pmodel_mix.shards import iter_shards, write_sharded
from tokenizers import Tokenizer

MEASURE = "mix.overlay.rationale"
LENGTHS = (32, 32, 32, 32, 31, 31, 31, 0, 0, 0)


@pytest.fixture(scope="module")
def sample(tmp_path_factory):
    root = tmp_path_factory.mktemp("rationale")
    world = overlay.OvWorld(root)
    rows = list(iter_shards(world.picked / "records"))
    assert len(rows) >= len(LENGTHS)
    tok = Tokenizer.from_file(str(world.w.snap / "tokenizer.json"))
    for i, row in enumerate(rows):
        body = "자유 글"
        if i < len(LENGTHS):
            reason = "!" * LENGTHS[i]
            assert len(tok.encode(reason, add_special_tokens=False).ids) == LENGTHS[i]
            body = (reason + "\n답: 가나다").strip()
        row["messages"][-1]["content"] = body
        row["meta"]["selfrw"] = {
            "applied": True,
            "route": "teacher_correct",
            "rule_ref": "srw-1",
            "model": {"content_id": "fx"},
        }
        if isinstance(row["meta"].get("task"), dict):
            row["meta"]["task"]["evidence_span"] = None
    swap = world.make_swap(rows, name="contract-swap")
    params = world.ov_params(
        swap=world.w.ref(swap),
        drop_span_answer_not_in_rationale=False,
        replay_share=0,
        replay=[],
        replay_weights={},
    )

    def run(name, extra=None, env=None):
        return overlay.run_cmd(
            world.w, root / name, "sft-overlay", params | (extra or {}), name, env=env
        )

    rc, status, err = run("contract-null")
    assert rc == 0, (status, err)
    return world, run, world.w.out / status["overlaid"]


def test_measure_boundary_and_routes(sample):
    _, _, artifact = sample
    m = overlay.meas(artifact)[MEASURE]
    assert (m["rule"], m["cut"], m["min_share"], m["ok"]) == ("rsn-share-1", 32, None, None)
    answer = m["answer_line"]
    assert (answer["n"], answer["with_rationale"], answer["share"]) == (10, 4, 0.4)
    assert answer["tokens"] == {"p50": 31, "p90": 32}
    assert (
        "rationale_min_share"
        not in overlay.mf.read_resolved_config(artifact / overlay.mf.RESOLVED_CONFIG_NAME)["body"][
            "params"
        ]
    )
    total = len(list(iter_shards(artifact / "records")))
    assert m["all"]["n"] == total
    assert m["all"]["with_rationale"] == 4
    assert sum(group["n"] for group in m["by_origin"].values()) == total
    for group in (m["by_origin"]["swapped_new"], m["by_route"]["teacher_correct"]):
        assert (group["answer_line_n"], group["with_rationale"], group["share"]) == (10, 4, 0.4)


def test_gate_rejects_without_publish(sample, monkeypatch):
    world, run, _ = sample

    def check(call, name):
        rc, status, err = call(name, {"rationale_min_share": 0.5})
        assert rc == 2, (rc, status, err)
        assert status["error_type"] == "share_unmet"
        assert ("mix.rationale_share", "share_unmet") in {
            (f["item"], f["error"]) for f in status["failures"]
        }
        assert not list((world.w.out / "mix" / name).glob("*/manifest.json"))

    check(run, "contract-reject")
    # 하한을 빼고 같은 명령을 실제로 실행하는 대역도 검출해야 한다.
    original = overlay.run_cmd

    def disabled(w, directory, command, params, name, **kwargs):
        params = dict(params)
        params.pop("rationale_min_share")
        return original(w, directory, command, params, name, **kwargs)

    monkeypatch.setattr(overlay, "run_cmd", disabled)
    with pytest.raises(AssertionError, match="^\\(0,"):
        check(run, "contract-disabled")


def test_records_match_previous_revision(sample, tmp_path):
    world, run, artifact = sample
    root = Path(overlay.REPO)
    archive = subprocess.check_output(["git", "archive", "b8bffae^", "tools/mix/src"], cwd=root)
    subprocess.run(["tar", "-x", "-C", str(tmp_path)], input=archive, check=True)
    old_src = str(tmp_path / "tools/mix/src")
    rc, status, err = run(
        "contract-previous",
        env={"PYTHONPATH": os.pathsep.join((old_src, os.environ.get("PYTHONPATH", "")))},
    )
    assert rc == 0, (status, err)
    old = world.w.out / status["overlaid"]
    assert MEASURE not in overlay.meas(old)
    rc, status, err = run("contract-explicit-null", {"rationale_min_share": None})
    assert rc == 0, (status, err)
    explicit_null = world.w.out / status["overlaid"]
    assert overlay.cid(explicit_null) == overlay.cid(artifact)
    assert (
        overlay.mf.read_manifest(explicit_null)["derivation_key"]
        == overlay.mf.read_manifest(artifact)["derivation_key"]
    )
    rc, status, err = run("contract-equal", {"rationale_min_share": 0.4})
    assert rc == 0, (status, err)
    equal = world.w.out / status["overlaid"]
    assert overlay.meas(equal)[MEASURE]["ok"] is True

    def shards(path):
        return {p.name: p.read_bytes() for p in (path / "records").iterdir()}

    assert shards(old) == shards(artifact) == shards(equal)
    assert overlay.cid(old) == overlay.cid(artifact)


def test_recount_reads_modified_records(sample, tmp_path):
    world, _, artifact = sample
    target = tmp_path / "changed"
    shutil.copytree(artifact, target)
    assert ovmix.postcheck(target, out=world.w.out) == []
    rows = list(iter_shards(target / "records"))
    row = next(r for r in rows if r["messages"][-1]["content"].startswith("!" * 32))
    row["messages"][-1]["content"] = row["messages"][-1]["content"][1:]
    for shard in (target / "records").glob("*.zst"):
        shard.unlink()
    write_sharded(target / "records", rows, 50_000)
    assert "mix.overlay_recount" in {name for name, _ in ovmix.postcheck(target, out=world.w.out)}

    # 기록과 요약의 대조가 다른 줄 무결성 검사에 가려지지 않게 요약만 바꿔 본다.
    report_only = tmp_path / "changed-report"
    shutil.copytree(artifact, report_only)
    measures = overlay.meas(report_only)
    measures[MEASURE]["answer_line"]["tokens"]["p90"] += 1
    (report_only / "measures.json").write_text(json.dumps(measures))
    assert "mix.overlay_recount" in {
        name for name, _ in ovmix.postcheck(report_only, out=world.w.out)
    }


def test_answer_line_copy_digest():
    root = Path(overlay.REPO) / "tools"
    source = root / "respgen/src/pmodel_respgen/_vendor/pmodel_verify/answer_line.py"
    copy = root / "mix/src/pmodel_mix/_rsn_answer_line.py"
    assert (
        hashlib.sha256(source.read_bytes()).digest() == hashlib.sha256(copy.read_bytes()).digest()
    )


def test_no_answer_lines_skip_gate(sample):
    world, run, _ = sample
    rows = list(iter_shards(world.swap / "records"))
    for row in rows:
        row["messages"][-1]["content"] = "자유 글"
        row["meta"]["selfrw"]["applied"] = True
        row["meta"]["selfrw"].pop("reason", None)
    swap = world.make_swap(rows, name="contract-free")
    rc, status, err = run(
        "contract-no-answers", {"swap": world.w.ref(swap), "rationale_min_share": 1}
    )
    assert rc == 0, (status, err)
    summary = overlay.meas(world.w.out / status["overlaid"])[MEASURE]
    assert summary["all"]["n"] > 0
    assert summary["answer_line"]["n"] == 0
    assert summary["answer_line"]["share"] is None
