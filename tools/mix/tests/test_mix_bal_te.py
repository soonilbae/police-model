# SPDX-License-Identifier: Apache-2.0
"""합성 혼합에서 최대 건수와 출처별 수지를 독립적으로 센다."""

import json
import re
from collections import Counter, defaultdict

import pytest
import sft_fixture as S
from pmodel_mix import sftmix
from pmodel_mix.shards import iter_shards
from tokenizers import Tokenizer


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    return S.World(tmp_path_factory.mktemp("balance"))


def test_null_capacity_pair(world):
    pairs = []
    for cap in (1, 2):
        views = S.config_views({"mix.sft_total_records": None, "mix.sft_max_repeats": cap})
        rc, status, err = S.run_sft(world, world.root / f"null-{cap}", world.params(views))
        assert rc == 2 and status["error_type"] == "param_value_missing", err
        message = status["failures"][0]["message"]
        match = re.search(rf"반복 없이[^=]*=\s*(\d+).*?반복 상한 {cap} 까지[^=]*=\s*(\d+)", message)
        assert match, message
        pairs.append(tuple(map(int, match.groups())))
    (single, capped), (single_again, repeated) = pairs
    assert 0 < single == capped == single_again < repeated


@pytest.fixture(scope="module")
def mixed(world):
    views = S.config_views({"mix.sft_total_records": 200, "sft.mix.police_share_min": 0.35})
    rc, status, err = S.run_sft(world, world.root / "mixed", world.params(views))
    assert rc == 0, err
    return world.out / status["mixed"]


def test_balance_against_records(world, mixed):
    per = json.loads((mixed / "measures.json").read_bytes())["mix.sft_balance"]["by_source"]
    inputs = Counter(r["meta"]["source"] for r in world.human_rows + world.gen_rows)
    grouped = defaultdict(list)
    for row in iter_shards(mixed / "records"):
        grouped[row["meta"]["source"]].append(row)
    tok = Tokenizer.from_file(str(world.snap / "tokenizer.json"))
    assert per.keys() == inputs.keys()
    assert sum(s["rows"] for s in per.values()) == 200
    for source, s in per.items():
        rows = grouped[source]
        assert inputs[source] == s["in"] == s["eligible"] + sum(s["dropped"].values())
        assert s["eligible"] == s["picked_unique"] + s["not_picked"]
        assert len(rows) == s["rows"] == s["picked_unique"] + s["repeat_rows"]
        assert s["picked_unique"] == len({r["id"].partition("~r")[0] for r in rows})
        assert s["exposure_keys"] == len({r["meta"]["exposure_key"] for r in rows})
        assert s["response_tokens"]["sum"] == sum(
            len(tok.encode(m["content"], add_special_tokens=False).ids)
            for r in rows
            for m in r["messages"]
            if m["role"] == "assistant"
        )
    assert sftmix.postcheck(mixed) == []


@pytest.mark.parametrize("field", ["not_picked", "exposure_keys"])
def test_balance_recount_refuses_false_measure(mixed, field):
    measures = json.loads((mixed / "measures.json").read_bytes())
    measures["mix.sft_balance"]["by_source"]["hf_oasst2"][field] += 1
    assert "mix.balance_recount" in {k for k, _ in sftmix.postcheck(mixed, measures=measures)}
