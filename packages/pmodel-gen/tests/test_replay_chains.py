# SPDX-License-Identifier: Apache-2.0
"""사슬 대조(엔진 설계 §E3.5·§E9.2 단계 1 ③) — 기준 장부 전 사슬을 자체 반복으로 다시 돌려 요청이 100% 같은지. output/ 장부가 없는 기계에서는 건너뜀(GE45).

조사 P §2.5 실험(저장소 밖 임시 폴더)을 옮긴 것이다. 원격 호출 0 — 응답·도구 결과는 기록에서."""

from __future__ import annotations

import json

import pytest
from conftest import baseline_dirs
from pmodel_gen.testing import replay_diff as RD
from pmodel_gen.testing.chains import agent_chains, compare_chain


@pytest.mark.parametrize("tool", ["rephrase", "qagen"])
def test_every_baseline_chain_is_reproduced_by_the_own_loop(tool):
    d = baseline_dirs(tool)["units"]
    recs = RD.read_shards(d / "calls")
    h = json.loads((d / "units.json").read_text(encoding="utf-8"))["harness"]
    limits = {
        "gen": h["agent_max_model_calls"],
        "judge": h["judge_max_model_calls"],
        "probe": h["judge_max_model_calls"],
    }
    total = turns = 0
    for cell, lim in limits.items():
        for chain in agent_chains(recs, cell):
            diff, _run = compare_chain(chain, call_limit=lim)
            assert diff is None, (
                f"{tool} {cell} {chain[0]['unit_id']} 차례 {diff.first_turn} 칸 {diff.field}: 우리 {str(diff.ours)[:200]} ≠ 기록 {str(diff.recorded)[:200]}"
            )
            total += 1
            turns += len(chain)
    assert total > 500 and turns > 1000, (
        "대조한 사슬이 너무 적다(기준 장부가 아닌 것을 가리킨 것은 아닌지)"
    )


def test_negative_control_a_changed_request_is_caught():
    """음성 대조 — 도구 정의 한 글자를 바꾼 사슬은 ChainDiff 가 첫 차이 칸(tools)을 가리킨다."""
    d = baseline_dirs("rephrase")["units"]
    recs = RD.read_shards(d / "calls")
    chain = agent_chains(recs, "gen")[0]
    bad = [json.loads(json.dumps(r)) for r in chain]
    for r in bad:
        r["request"]["tools"][-1]["function"]["description"] += "!"
    # 기록된 요청을 바꿨으니 우리(원래 설명 상수)가 낸 요청과 갈린다
    diff, _ = compare_chain(bad, call_limit=3)
    assert diff is not None and diff.field == "tools" and diff.first_turn == 0
