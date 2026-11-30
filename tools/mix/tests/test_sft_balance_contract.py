# SPDX-License-Identifier: Apache-2.0
"""혼합 §41의 합성 입력과 독립 대사."""

import hashlib
import json
import math
import re
import shutil
from collections import Counter

import pytest
import sft_fixture as S
from pmodel_mix import sftmix
from pmodel_mix.shards import iter_shards
from tokenizers import Tokenizer


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    return S.World(tmp_path_factory.mktemp("balance"))


def parameters(world, total, repeats):
    return world.params(
        S.config_views(
            {
                "mix.sft_total_records": total,
                "mix.sft_max_repeats": repeats,
                "sft.mix.general_source_caps": {
                    "aihub_news_mrc": 1.0,
                    "hf_magpie_ko_reasoning": 0.5,
                },
            }
        )
    )


@pytest.fixture(scope="module")
def artifact(world):
    rc, status, err = S.run_sft(world, world.root / "base", parameters(world, 150, 2))
    assert rc == 0, (status, err)
    return world.out / status["mixed"]


@pytest.mark.parametrize("limit", [1, 2])
def test_capacity(world, limit):
    rc, status, _ = S.run_sft(world, world.root / f"null-{limit}", parameters(world, None, limit))
    assert rc == 2 and status["error_type"] == "param_value_missing"
    assert "mixed" not in status
    message = status["failures"][0]["message"]
    first = re.search(r"반복 없이[^=\n]*=\s*(\d+)", message)
    second = re.search(rf"반복 상한\s*{limit}[^=\n]*=\s*(\d+)", message)
    assert first and second, message
    for repeats, match in ((1, first), (limit, second)):
        rc, status, err = S.run_sft(
            world, world.root / f"probe-{limit}-{repeats}", parameters(world, 50, repeats)
        )
        assert rc == 0, (status, err)
        report = json.loads((world.out / status["mixed"] / "measures.json").read_text())
        assert int(match[1]) == report["mix.sft_capacity"]["max_total_records"]
    assert int(first[1]) <= int(second[1])


def test_record_bytes(artifact, monkeypatch):
    (shard,) = (artifact / "records").glob("*.zst")

    def check():
        assert (
            hashlib.sha256(shard.read_bytes()).hexdigest()
            == "8b15f224b31e9eb58483651782981b05345809f2bc3a4463c1e6f3cb7166cb16"
        )

    check()
    original = shard.read_bytes()
    monkeypatch.setattr(type(shard), "read_bytes", lambda self: original + b"x")
    with pytest.raises(AssertionError):
        check()


def test_source_counts(world, artifact):
    measures = json.loads((artifact / "measures.json").read_text())
    balance = measures["mix.sft_balance"]
    inputs = Counter(row["meta"]["source"] for row in world.human_rows + world.gen_rows)
    rows = list(iter_shards(artifact / "records"))
    assert balance["tokenizer_line"] and balance["by_bucket"]
    tokenizer = Tokenizer.from_file(str(world.snap / "tokenizer.json"))
    lengths = {
        row["id"]: sum(
            len(tokenizer.encode(msg["content"], add_special_tokens=False).ids)
            for msg in row["messages"]
            if msg["role"] == "assistant"
        )
        for row in rows
    }
    unique = {row["id"].split("~r")[0] for row in rows}
    assert len(unique) < len(rows)
    assert set(balance["by_source"]) == set(inputs)
    for source, count in inputs.items():
        entry = balance["by_source"][source]
        selected = [row for row in rows if row["meta"]["source"] == source]
        keys = Counter(row["meta"]["exposure_key"] for row in selected)
        assert entry["in"] == count
        picked = len({row["id"].split("~r")[0] for row in selected})
        tokens = sorted(lengths[row["id"]] for row in selected)
        assert entry["picked_unique"] == picked
        assert entry["eligible"] == picked + entry["not_picked"]
        assert entry["in"] == entry["eligible"] + sum(entry["dropped"].values())
        assert entry["share_unique"] == pytest.approx(picked / len(unique))
        assert entry["share_response_tokens"] == pytest.approx(sum(tokens) / sum(lengths.values()))
        assert entry["response_tokens"] == {
            "sum": sum(tokens),
            "max": max(tokens, default=None),
            "p50": tokens[math.ceil(len(tokens) * 0.5) - 1] if tokens else None,
            "p90": tokens[math.ceil(len(tokens) * 0.9) - 1] if tokens else None,
        }
        assert entry["rows"] == len(selected)
        assert entry["exposure_keys"] == len(keys)
        assert entry["exposure_max"] == max(keys.values(), default=None)
        assert entry["repeat_rows"] == len(selected) - entry["picked_unique"]
        assert entry["share_rows"] == pytest.approx(len(selected) / len(rows))


def assert_recount(path, out):
    checks = sftmix.postcheck(path, out=out)
    assert any(name == "mix.balance_recount" for name, _ in checks), checks


def test_response_tamper(artifact, world, tmp_path, monkeypatch):
    target = tmp_path / "mix" / "copy" / "artifact"
    shutil.copytree(artifact, target)
    assert sftmix.postcheck(target, out=world.out) == []
    rows = list(iter_shards(target / "records"))
    for row in rows:
        for msg in row["messages"]:
            if msg["role"] == "assistant":
                msg["content"] += " 길이 변화" * 20
    shutil.rmtree(target / "records")
    S.CF.write_sharded(target / "records", rows, 50000)
    (target / "manifest.json").unlink()
    assert_recount(target, world.out)
    original = sftmix.postcheck

    def without_balance(*args, **kwargs):
        return [item for item in original(*args, **kwargs) if item[0] != "mix.balance_recount"]

    monkeypatch.setattr(sftmix, "postcheck", without_balance)
    with pytest.raises(AssertionError):
        assert_recount(target, world.out)
