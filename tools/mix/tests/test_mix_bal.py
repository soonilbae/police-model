# SPDX-License-Identifier: Apache-2.0
"""회차 SFT-impl-B(mix.md §41.3 · §41.5 — D2-0832) 최소 자기 시험 — 구현자 몫(계약·골든·음성 대조 본 시험은 test-engineer).

- §41.3 총 건수 null 보고: 두 수(반복 없이 X · 반복 상한까지 Y) · X ≤ Y · X = 같은 capacity 를 반복 상한 1 로 · 반복 상한 1 이면 X = Y ·
  X 로 돌리면 반복 상한 1 에서도 돌고, 반복 상한 2 에서도 반복이 총 건수 허용(2%) 안.
- §41.5 출처별 수지 `mix.sft_balance`: 대사 등식 ⓐ~ⓓ · 장부·갈래 measure 와 맞음 · 사후 다시 셈 `mix.balance_recount` 가 변조를 잡음(음성 대조).
"""

from __future__ import annotations

import copy
import json
import math
import re
import shutil
from pathlib import Path
from typing import Any

import census_fixture as CF
import pytest
import sft_fixture as S
from pmodel_mix import sftbalance as BAL
from pmodel_mix import sftmix
from pmodel_mix.params import SftParams
from pmodel_mix.shards import iter_shards

_TWO = re.compile(
    r"반복 없이 최대 총 건수 = (\d+)\(.*?\) · 반복 상한 (\d+) 까지 최대 총 건수 = (\d+)\("
)


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> S.World:
    return S.World(tmp_path_factory.mktemp("bal"))


@pytest.fixture(scope="module")
def rep(world: S.World) -> Path:
    """반복이 드는 산출(총 200 — 재료 125 라 반복 사본이 생김)."""
    v = S.config_views({"mix.sft_total_records": 200, "sft.mix.police_share_min": 0.35})
    rc, st, err = S.run_sft(world, world.root / "run-rep", world.params(v), name="sft-bal-rep")
    assert rc == 0, err
    return world.out / st["mixed"]


def _meas(d: Path) -> dict[str, Any]:
    return json.loads((d / "measures.json").read_text(encoding="utf-8"))


def _null_message(world: S.World, tag: str, over: dict[str, Any]) -> tuple[int, int, int]:
    v = S.config_views({"mix.sft_total_records": None, **over})
    rc, st, _e = S.run_sft(
        world, world.root / f"run-null-{tag}", world.params(v), name=f"sft-null-{tag}"
    )
    assert rc == 2 and st is not None and st["error_type"] == "param_value_missing", st
    msg = st["failures"][0]["message"]
    m = _TWO.search(msg)
    assert m is not None, msg
    assert "D2-0826" in msg and "mix.sft_total_records" in msg
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


# ───────────────────────────── §41.3 null 보고 두 수 ─────────────────────────────


def test_null_reports_two_capacities(world: S.World) -> None:
    x, reps, y = _null_message(world, "r2", {})
    assert reps == 2 and x <= y
    # 같은 계획 함수(capacity)로 직접 셈 — X = 반복 상한 1, Y = 반복 상한 2
    v = S.config_views({"mix.sft_total_records": None})
    f, ctx = sftmix.precheck(world.params(v), world.out)
    assert [z.error for z in f] == ["param_value_missing"], f
    p = ctx.params
    assert p is not None
    assert y == ctx.capacity["max_total_records"]
    assert (
        x
        == sftmix.capacity(ctx.recs, p.model_copy(update={"sft_max_repeats": 1}))[
            "max_total_records"
        ]
    )
    # 이 재료에서는 두 수가 실제로 다름(같다면 이 시험이 「한 수를 두 번 적는」 결함을 못 잡음 — 음성 대조의 전제)
    assert x < y


def test_null_with_repeat_cap_one_gives_equal_numbers(world: S.World) -> None:
    x, reps, y = _null_message(world, "r1", {"mix.sft_max_repeats": 1})
    assert reps == 1 and x == y


def test_total_x_runs_without_repeats(world: S.World) -> None:
    """X 를 총 건수로 적으면 반복 상한 1 로도 돌고(모든 몫을 지킴), 공유 값 2 로 돌려도 반복 사본은 총 건수 허용(budget_rel 2%) 안(§41.3 끝 문단)."""
    x, _reps, _y = _null_message(world, "x", {})
    for cap in (1, 2):
        v = S.config_views({"mix.sft_total_records": x, "mix.sft_max_repeats": cap})
        rc, st, err = S.run_sft(
            world, world.root / f"run-x{cap}", world.params(v), name=f"sft-bal-x{cap}"
        )
        assert rc == 0, err
        bal = _meas(world.out / st["mixed"])[BAL.MEASURE]
        rr = sum(s["repeat_rows"] for s in bal["by_source"].values())
        assert bal["total_records"] == x
        assert rr == 0 if cap == 1 else rr <= math.floor(0.02 * x + 1e-9), (cap, rr, x)


# ───────────────────────────── §41.5 출처별 수지 ─────────────────────────────


def test_balance_equations_and_ledger(rep: Path) -> None:
    m = _meas(rep)
    bal, led = m[BAL.MEASURE], m["mix.sft_ledger"]
    per = bal["by_source"]
    assert bal["total_records"] == sum(s["rows"] for s in per.values()) == led["out"] == 200
    for src, s in per.items():
        assert s["in"] == s["eligible"] + sum(s["dropped"].values()), src
        assert s["eligible"] == s["picked_unique"] + s["not_picked"], src
        assert s["rows"] == s["picked_unique"] + s["repeat_rows"], src
        assert set(s["dropped"]) == set(sftmix.REASONS), src  # 0 건 사유도 칸(없음 ≠ 0)
        if s["rows"] == 0:
            assert s["response_tokens"] == {"sum": 0, "p50": None, "p90": None, "max": None}
            assert s["exposure_max"] is None
    assert sum(s["in"] for s in per.values()) == led["in"]
    assert sum(s["picked_unique"] for s in per.values()) == led["selected"]
    assert bal["denominators"]["response_tokens"] == m["mix.evidence_tokens"]["response_tokens"]
    assert (
        sum(s["repeat_rows"] for s in per.values()) > 0
    )  # 반복이 실제로 든 산출(아래 갈래 대조가 반복을 셈)
    # 갈래 × 경찰 합 = mix.sft_buckets(같은 계획을 다른 길로 셈)
    for b, x in m["mix.sft_buckets"].items():
        cell = bal["by_bucket"][b]
        assert (
            cell["all"]["rows"] == x["records"] and cell["all"]["picked_unique"] == x["unique"]
        ), b
        assert cell["police"]["rows"] == x["police"], b
    # 몫 셋의 합 = 1(분모가 같은 정의)
    for k in ("share_rows", "share_unique", "share_response_tokens"):
        assert abs(sum(s[k] for s in per.values()) - 1.0) < 1e-9, k
    assert sftmix.postcheck(rep) == []


@pytest.mark.parametrize(
    "path",
    [
        ("by_source", "law", "rows"),
        ("by_source", "law", "picked_unique"),
        ("by_source", "law", "not_picked"),
        ("by_source", "law", "exposure_keys"),
        ("by_source", "hf_oasst2", "response_tokens", "sum"),
        ("by_source", "admrul", "dropped", "exclude_doc_v01"),
        ("by_bucket", "general", "all", "share_response_tokens"),
        ("denominators", "picked_unique"),
    ],
)
def test_recount_catches_tampered_balance(rep: Path, path: tuple[str, ...]) -> None:
    """음성 대조 — measure 칸 하나를 바꾸면 사후 다시 셈이 잡음(대사 등식 또는 산출 다시 셈)."""
    bad = copy.deepcopy(_meas(rep))
    node = bad[BAL.MEASURE]
    for k in path[:-1]:
        node = node[k]
    node[path[-1]] = (node[path[-1]] or 0) + 1
    probs = sftmix.postcheck(rep, measures=bad)
    assert any(n == BAL.CHECK for n, _m in probs), probs


def test_recount_catches_tampered_response(rep: Path, tmp_path: Path) -> None:
    """산출 기록의 응답 글을 늘린 사본 — 지문 대조(mixrec.fields)와 함께 응답 토큰 다시 셈(mix.balance_recount)이 잡음."""
    d = tmp_path / "copy" / "mix" / "x" / "y"
    shutil.copytree(rep, d)
    rows = list(iter_shards(d / "records"))
    last = next(m for m in reversed(rows[0]["messages"]) if m["role"] == "assistant")
    last["content"] += " 덧붙인 글 덧붙인 글 덧붙인 글"
    for p in (d / "records").glob("*.zst"):
        p.unlink()
    CF.write_sharded(d / "records", rows, 50_000)
    (d / "manifest.json").unlink()
    probs = sftmix.postcheck(d, out=rep.parents[2])
    assert any(n == BAL.CHECK and "response_tokens" in m for n, m in probs), probs


def test_measure_absent_is_reported(rep: Path) -> None:
    bad = copy.deepcopy(_meas(rep))
    del bad[BAL.MEASURE]
    probs = sftmix.postcheck(rep, measures=bad)
    assert any(n == "artifact.measures_present" for n, _m in probs)
    assert any(n == BAL.CHECK for n, _m in probs)


def test_percentile_nearest_rank() -> None:
    assert BAL.tok_stats([]) == {"sum": 0, "p50": None, "p90": None, "max": None}
    assert BAL.tok_stats([5]) == {"sum": 5, "p50": 5, "p90": 5, "max": 5}
    v = list(range(1, 11))  # 1..10
    assert BAL.tok_stats(v) == {"sum": 55, "p50": 5, "p90": 9, "max": 10}
    assert BAL.percentile([1, 2, 3, 4], 0.5) == 2 and BAL.percentile([1, 2, 3, 4], 0.9) == 4


def test_police_mixed_and_bucket_of(world: S.World) -> None:
    p = SftParams.model_validate(world.params())
    assert BAL.bucket_of("law", p) == "domain" and BAL.bucket_of("hf_square", p) == "safety"
    assert BAL.bucket_of("web_x", p) is None
    recs = [
        sftmix.Rec(
            rid=f"r{i}",
            inp="human[0]",
            role="human",
            source="law",
            bucket="domain",
            police=i % 2 == 0,
            generated=False,
            reading=False,
            admin_reading=False,
            explanatory=False,
            safety=None,
            order=str(i),
            ekey=f"e{i // 2}",
        )
        for i in range(4)
    ]
    picks = [(recs[0], 0), (recs[0], 1), (recs[1], 0)]
    bal = BAL.build(
        recs, picks, {("human[0]", "r0"): 3, ("human[0]", "r1"): 7}, p, sftmix.REASONS, "sha256:x"
    )
    s = bal["by_source"]["law"]
    assert s["police"] == "mixed" and s["police_rows"] == 2
    assert (s["rows"], s["picked_unique"], s["repeat_rows"], s["not_picked"]) == (3, 2, 1, 2)
    assert s["exposure_keys"] == 1 and s["exposure_max"] == 3  # r0·r1 은 같은 열쇠 e0
    assert s["response_tokens"] == {"sum": 13, "p50": 3, "p90": 7, "max": 7}
    assert (
        bal["by_bucket"]["domain"]["police"]["rows"] == 2
        and bal["by_bucket"]["domain"]["nonpolice"]["rows"] == 1
    )
    with pytest.raises(KeyError):
        BAL.build(
            recs, picks, {("human[0]", "r0"): 3}, p, sftmix.REASONS, None
        )  # 세지 않은 기록이 있으면 조용히 0 으로 두지 않음
