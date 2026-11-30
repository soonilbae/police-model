# SPDX-License-Identifier: Apache-2.0
"""혼합 §41.3·§41.5의 합성 재료와 독립 대사."""

import hashlib
import json
import re
import shutil
from collections import Counter

import census_fixture as CF
import pytest
import sft_fixture as S
from pmodel_mix import sftmix
from pmodel_mix.shards import iter_shards
from tokenizers import Tokenizer


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    return S.World(tmp_path_factory.mktemp("balance"))


def params(world, **over):
    values = {
        "sft.mix.general_source_caps": {"aihub_news_mrc": 1.0, "hf_magpie_ko_reasoning": 0.5},
        "mix.sft_total_records": 200,
        "sft.mix.police_share_min": 0.35,
        **over,
    }
    return world.params(S.config_views(values))


@pytest.fixture(scope="module")
def mixed(world):
    rc, status, err = S.run_sft(world, world.root / "positive", params(world))
    assert rc == 0, err
    return world.out / status["mixed"]


@pytest.mark.parametrize("limit", [1, 2])
def test_capacity(world, limit):
    over = {"mix.sft_total_records": None, "mix.sft_max_repeats": limit}
    rc, status, _ = S.run_sft(world, world.root / f"null-{limit}", params(world, **over))
    assert rc == 2 and status["error_type"] == "param_value_missing"
    assert "mixed" not in status
    message = status["failures"][0]["message"]
    single = re.search(r"반복 없이[^=\n]*=\s*(\d+)", message)
    repeated = re.search(rf"반복 상한\s*{limit}[^=\n]*=\s*(\d+)", message)
    assert single and repeated, message
    x, y = int(single[1]), int(repeated[1])
    assert x == 108
    assert y == {1: 108, 2: 227}[limit]
    assert 0 < x <= y
    assert (x == y) == (limit == 1)


def test_records_golden(mixed):
    shards = sorted((mixed / "records").glob("*.zst"))
    assert len(shards) == 1
    assert (
        hashlib.sha256(shards[0].read_bytes()).hexdigest()
        == "4c8683b19ca923d1b956e55031d9139cfc578bc89b1ebd4d6b9095740e59de71"
    )


def test_source_balance(world, mixed):
    measures = json.loads((mixed / "measures.json").read_text())
    balance = measures["mix.sft_balance"]
    incoming = Counter(r["meta"]["source"] for r in world.human_rows + world.gen_rows)
    table = balance["by_source"]
    assert set(table) == set(incoming)
    assert balance["tokenizer_line"] and balance["by_bucket"]
    tokenizer = Tokenizer.from_file(str(world.snap / "tokenizer.json"))
    rows = list(iter_shards(mixed / "records"))
    assert len(rows) == 200
    total_tokens = total_unique = 0
    for source, report in table.items():
        picked = [r for r in rows if r["meta"]["source"] == source]
        unique = len({r["id"].split("~r")[0] for r in picked})
        keys = Counter(r["meta"]["exposure_key"] for r in picked)
        lengths = [
            len(tokenizer.encode(r["messages"][-1]["content"], add_special_tokens=False).ids)
            for r in picked
        ]
        assert (
            report["in"] == incoming[source] == report["eligible"] + sum(report["dropped"].values())
        )
        assert report["eligible"] == unique + report["not_picked"]
        assert report["picked_unique"] == unique
        assert report["rows"] == len(picked) == unique + report["repeat_rows"]
        assert report["exposure_keys"] == len(keys)
        assert report["response_tokens"]["sum"] == sum(lengths)
        if picked:
            assert report["exposure_max"] == max(keys.values())
            assert report["response_tokens"]["max"] == max(lengths)
        total_unique += unique
        total_tokens += sum(lengths)
    assert total_unique < len(rows)
    for report in table.values():
        assert report["share_rows"] == pytest.approx(report["rows"] / len(rows))
        assert report["share_unique"] == pytest.approx(report["picked_unique"] / total_unique)
        assert report["share_response_tokens"] == pytest.approx(
            report["response_tokens"]["sum"] / total_tokens
        )
    assert sftmix.postcheck(mixed) == []


@pytest.mark.parametrize("field", ["rows", "picked_unique", "exposure_keys", "response_tokens"])
def test_measure_tampering(mixed, field):
    measures = json.loads((mixed / "measures.json").read_text())
    report = measures["mix.sft_balance"]["by_source"]["law"]
    if field == "response_tokens":
        report[field]["sum"] += 1
    else:
        report[field] += 1
    problems = sftmix.postcheck(mixed, measures=measures)
    assert "mix.balance_recount" in {name for name, _ in problems}, problems


def assert_recount(directory, out):
    problems = sftmix.postcheck(directory, out=out)
    assert "mix.balance_recount" in {name for name, _ in problems}, problems


def test_output_tampering(mixed, world, tmp_path, monkeypatch):
    directory = tmp_path / "mix" / "changed" / mixed.name
    shutil.copytree(mixed, directory)
    records = directory / "records"
    rows = list(iter_shards(records))
    rows[0]["messages"][-1]["content"] += " 추가" * 20
    for shard in records.glob("*.zst"):
        shard.unlink()
    CF.write_sharded(records, rows, 50_000)
    (directory / "manifest.json").unlink()
    with monkeypatch.context() as patch:
        patch.setattr(sftmix, "postcheck", lambda *args, **kwargs: [])
        with pytest.raises(AssertionError, match="mix.balance_recount"):
            assert_recount(directory, world.out)
    assert_recount(directory, world.out)
