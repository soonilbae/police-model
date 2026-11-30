# SPDX-License-Identifier: Apache-2.0
"""§34.2 하위 타입과 기존 입력 바이트의 독립 대조."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import census_fixture as CF
import sft_fixture as S
from pmodel_mix import sftmix, typechecks
from pmodel_mix.shards import write_sharded


def test_general_type_rule(monkeypatch):
    child = "general_sft_jsonl"
    assert typechecks.type_is_a(child, "sft_jsonl")
    monkeypatch.delitem(typechecks.IS_A, child)
    assert not typechecks.type_is_a(child, "sft_jsonl")


def test_human_context_lineage(tmp_path):
    world = S.World(tmp_path)
    src = "hf_dolly15k"
    rows = []
    for n in range(2):
        qa = f"qa:{src}:{n}"
        row = S.sft_record(src, n, family="general", qa_id=qa, doc=qa)
        row["task_name"] = "general_instruction"
        row["id"] = f"general_instruction:{qa}"
        row["meta"].update(rule_version="general-1", origin={"method": "human", "model": None})
        row["meta"]["task"]["safety"] = None
        rows.append(row)
    doc = CF.make_doc(src, 0)
    clean = CF.make_clean(world.out, "dolly-clean", [doc], world.reg0, per_shard=10)
    rows[1]["meta"]["source_doc_id"] = doc["id"]
    rows[1]["messages"][0]["content"] += "\n\n" + doc["text"]
    context = {"mode": "embedded", "doc_id": doc["id"], "chars": len(doc["text"])}
    rows[1]["meta"]["context"] = context
    for name in ("valid", "dangling"):
        if name == "dangling":
            context["doc_id"] = "doc:missing"
        art = CF.commit_art(
            world.out,
            tool="trainset",
            name=name,
            type_="general_sft_jsonl",
            parents=[
                {"role": "clean", "content_id": world.ref(clean)["content_id"]},
                {"role": "registry", "content_id": world.ref(world.reg0)["content_id"]},
            ],
            params={"refs": [world.ref(clean), world.ref(world.reg0)]},
            write=lambda path: write_sharded(path / "records", rows, 40),
        )
        params = world.params(
            S.config_views({"sft.general_sources": [*S.GENERAL_SOURCES, src]}),
            human=[world.ref(world.human), world.ref(art)],
        )
        rc, st, err = S.run_sft(world, tmp_path / name, params, precheck_only=True)
        if name == "valid":
            assert rc == 0, (st, err)
            mutant = tmp_path / "without-type"
            mutant.mkdir()
            script = (
                "import sys, runpy; sys.path.insert(0, sys.argv.pop(1)); "
                "from pmodel_mix import typechecks; "
                "del typechecks.IS_A['general_sft_jsonl']; "
                "runpy.run_module('pmodel_mix', run_name='__main__')"
            )
            result = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-c",
                    script,
                    str(Path(__file__).resolve().parents[1] / "src"),
                    "sft",
                    "--params",
                    str(tmp_path / name / "params.json"),
                    "--out",
                    str(world.out),
                    "--run-dir",
                    str(mutant),
                    "--precheck-only",
                ],
                capture_output=True,
                timeout=30,
            )
            assert result.returncode == 2, result.stderr
            assert (
                json.loads((mutant / "precheck.json").read_bytes())["error_type"] == "input_missing"  # tool.toml [errors]: 타입이 다름 = input_missing(판 8 회차 MX 와 같음; mix.md §34.2 ④ 문구는 정정 안건)
            )
        else:
            assert rc == 2 and "record.lineage" in json.dumps(st), (st, err)


def test_previous_records_bytes_and_postcheck(tmp_path):
    world = S.World(tmp_path)
    rc, st, err = S.run_sft(world, tmp_path / "run", world.params())
    assert rc == 0, (st, err)
    directory = world.out / st["mixed"]
    hashes = [
        hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted((directory / "records").glob("*.jsonl.zst"))
    ]
    assert hashes == ["adf6bc123aef122578c4b2d51f02b3005964fe8ff0a0492491f7cf9471c6e5b4"]
    assert sftmix.postcheck(directory, out=world.out) == []
    measures = json.loads((directory / "measures.json").read_bytes())
    measures["mix.sft_ledger"]["dropped"]["blocklist"] += 1
    assert "mix.sft_ledger_closure" in dict(sftmix.postcheck(directory, measures=measures))


def test_general_safety_labels_choose_equal_shares(tmp_path):
    world = S.World(tmp_path)
    ordinary = [r for r in world.human_rows if r["meta"]["source"] != "hf_square"]
    human = S.make_sft(world.out, "ordinary", ordinary, world.clean, world.reg0)
    safety = []
    for n, side in enumerate(("refuse", "refuse", "comply", "comply")):
        source = "hf_nemotron_safety_ko"
        qa = f"qa:{source}:{n}"
        row = S.sft_record(source, n, family="safety", safety=side, doc=qa, qa_id=qa)
        row["task_name"] = f"safety_{side}"
        row["id"] = f"{row['task_name']}:{qa}"
        row["meta"].update(rule_version="general-1", origin={"method": "human", "model": None})
        safety.append(row)
    art = CF.commit_art(
        world.out,
        tool="trainset",
        name="safe",
        type_="general_sft_jsonl",
        parents=[{"role": "registry", "content_id": world.ref(world.reg0)["content_id"]}],
        params={"refs": [world.ref(world.reg0)]},
        write=lambda p: write_sharded(p / "records", sorted(safety, key=lambda r: r["id"]), 40),
    )
    views = S.config_views(
        {"sft.general_safety": 0.04, "sft.general_safety_sources": [*S.SAFETY_SOURCES, source]}
    )
    rc, st, err = S.run_sft(
        world, tmp_path / "run", world.params(views, human=[world.ref(human), world.ref(art)])
    )
    assert rc == 0, (st, err)
    from collections import Counter
    from pmodel_mix.shards import iter_shards

    records = iter_shards(world.out / st["mixed"] / "records")
    assert Counter(
        r["meta"]["task"]["safety"] for r in records if r["meta"]["source"] == source
    ) == {"refuse": 2, "comply": 2}


def test_045_producer_reference_loss_mismatch(tmp_path):
    world = S.World(tmp_path)
    src = "aihub_knowledge_dialog"
    row = S.sft_record(src, 333, family="general", qa_id="qa:dialog", doc="qa:dialog")
    row["task_name"] = "general_dialogue"
    row["id"] = "general_dialogue:qa:dialog"
    row["meta"].update(qa=None, rule_version="general-1", origin={"method": "human", "model": None})
    row["meta"]["task"]["safety"] = None
    art = CF.commit_art(
        world.out,
        tool="trainset",
        name="dialog",
        type_="general_sft_jsonl",
        parents=[{"role": "registry", "content_id": world.ref(world.reg0)["content_id"]}],
        params={"refs": [world.ref(world.reg0)], "knowledge_dialog_reference_loss": "all_turns"},
        write=lambda p: write_sharded(p / "records", [row], 40),
    )
    rc, st, err = S.run_sft(
        world,
        tmp_path / "run",
        world.params(human=[world.ref(world.human), world.ref(art)]),
        precheck_only=True,
    )
    assert (rc, st["error_type"]) == (2, "producer_config_mismatch"), err
    assert "knowledge_dialog_reference_loss" in json.dumps(st["failures"])
