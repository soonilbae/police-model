# SPDX-License-Identifier: Apache-2.0
"""장부 재생 엔진 `replay`(엔진 설계 §E2.5, GE30) — 보내지 않고 열쇠로만 돌려준다, 모자라면 즉시 멈춘다."""

from __future__ import annotations

import json

import pytest
from conftest import CTX, ScriptEngine, make_ledger, reply, run
from pmodel_gen import transport as T
from pmodel_gen.errors import GenError

REQ = {
    "model": "served-x",
    "messages": [{"role": "user", "content": "q"}],
    "tools": None,
    "tool_choice": None,
    "response_format": None,
    "sampling": {"temperature": 0},
    "extra_body": {},
}
FACTS = {"served_model": "served-x", "max_model_len": 4096, "models_sha256": "ab" * 32}


def test_replay_engine_never_sends():
    eng = T.ReplayEngine(FACTS, served_model="served-x")
    with pytest.raises(GenError) as ei:
        run(eng.chat({}))
    assert ei.value.error == "replay_miss" and eng.replay_only


def test_replay_engine_gives_recorded_facts_and_fingerprint_and_ignores_env(monkeypatch):
    monkeypatch.setenv(
        "PMODEL_ENDPOINT",
        json.dumps({"url": "http://x", "key_env": "K", "model": "다른모델", "max_len": 1}),
    )
    eng = T.ReplayEngine(FACTS, served_model="served-x")
    models = run(eng.get_json("models"))
    assert models == {"data": [{"id": "served-x", "max_model_len": 4096}]}
    assert eng.models_fingerprint(models) == "ab" * 32  # 기준 장부가 적은 값 그대로
    assert T.Engine().models_fingerprint(models) != "ab" * 32  # 실제 끝점은 본문 지문


def test_ledger_serves_from_reuse_and_counts_zero_sent(tmp_path):
    src = make_ledger(ScriptEngine([reply(content="안녕", finish="stop")]), tmp_path / "a")
    first = run(src.call(dict(REQ), CTX, 0))
    key = first.record["call_key"]
    led = make_ledger(
        T.ReplayEngine(FACTS, served_model="served-x"), reuse_calls={key: first.record}
    )
    r = run(led.call(dict(REQ), CTX, 0))
    assert r.source == "reuse" and r.raw == first.raw
    assert led.counts["sent"] == 0 and led.counts["cached_reuse"] == 1


def test_ledger_miss_stops_with_the_first_difference_named(tmp_path):
    led = make_ledger(T.ReplayEngine(FACTS, served_model="served-x"), reuse_calls={})
    with pytest.raises(GenError) as ei:
        run(led.call(dict(REQ), CTX, 3))
    e = ei.value
    assert e.error == "replay_miss" and e.item == "replay.sent_zero"
    assert (
        "call_key=sha256:" in e.message
        and "칸=gen" in e.message
        and "단위=u1" in e.message
        and "차례=3" in e.message
    )
    assert led.counts["sent"] == 0, (
        "맞지 않는 열쇠는 보내지 않고 멈춘다(단위 상태 gen_failed 로 내리지 않음)"
    )


def _write_ledger(tmp_path, uj, ms=None):
    d = tmp_path / "base"
    d.mkdir()
    (d / "units.json").write_text(json.dumps(uj), encoding="utf-8")
    if ms is not None:
        (d / "measures.json").write_text(json.dumps(ms), encoding="utf-8")
    return d


def test_replay_setup_reads_endpoint_facts_serving_names_and_concurrency(tmp_path):
    uj = {
        "endpoint": FACTS,
        "model": {"served_model": "Q/served"},
        "judge_model": {
            "served_model": "J/served",
            "endpoint": {**FACTS, "max_model_len": 99, "models_sha256": "cd" * 32},
        },
    }
    d = _write_ledger(tmp_path, uj, {"t.throughput": {"max_concurrency": 16}})
    rs = T.replay_setup(d, want_judge=True, replayed_from="merkle:x")
    assert (rs.endpoint.model, rs.endpoint.max_len, rs.endpoint.max_concurrency) == (
        "Q/served",
        4096,
        16,
    )
    assert (rs.judge_endpoint.model, rs.judge_endpoint.max_len) == ("J/served", 99)
    assert rs.judge_engine.models_fingerprint({}) == "cd" * 32 and rs.replayed_from == "merkle:x"
    assert T.replay_setup(d, want_judge=False).judge_engine is None


@pytest.mark.parametrize(
    "uj",
    [{}, {"endpoint": FACTS}, {"endpoint": {"served_model": "x"}, "model": {"served_model": "x"}}],
)
def test_replay_setup_old_ledger_without_endpoint_facts_is_replay_needs_reuse(tmp_path, uj):
    d = _write_ledger(tmp_path, uj)
    with pytest.raises(GenError) as ei:
        T.replay_setup(d, want_judge=False)
    assert ei.value.error == "replay_needs_reuse" and ei.value.item == "replay.reuse_present"


def test_replay_setup_judge_facts_missing_when_judge_wanted(tmp_path):
    d = _write_ledger(tmp_path, {"endpoint": FACTS, "model": {"served_model": "x"}})
    with pytest.raises(GenError) as ei:
        T.replay_setup(d, want_judge=True)
    assert ei.value.error == "replay_needs_reuse"
