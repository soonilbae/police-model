# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 시험은 몽키패치·환경 변수 설정 뒤에 모듈을 불러야 하는 곳에서 지역 import 를 씀
"""gencore 엔진·호출 장부·하네스 시험 — envs/gen-agent. HTTP 는 httpx.MockTransport(네트워크 없음), 모델은 FakeEngine.

GN-01(열쇠에 검사기 판이 안 듦) · GN-04(난수 id 정규화) · GN-07(끝점 밖 연결 0·추적 끔) · 전송 재요청 규칙(§G5.4) · 기본 도구 누수 방지."""

from __future__ import annotations

import asyncio
import json
import socket

import httpx
import pytest
import rephrase_testlib as T
from pmodel_rephrase import gencore as G

EP = G.EndpointInfo("http://endpoint.invalid:8000/v1", "PMODEL_KEY_T", "served-x", 4096, 2, 5)


def run(coro):
    return asyncio.run(coro)


def body():
    return {
        "model": "served-x",
        "messages": [{"role": "user", "content": "q"}],
        "seed": 1,
        "temperature": 0,
        "chat_template_kwargs": {"enable_thinking": False},
    }


OK = {
    "choices": [{"message": {"role": "assistant", "content": "ok"}, "finish_reason": "stop"}],
    "usage": {"prompt_tokens": 3, "completion_tokens": 1},
}


def engine(handler, retries=3):
    slept: list[float] = []

    async def sleep(s):
        slept.append(s)

    return G.HttpEngine(
        EP, http_retries=retries, transport=httpx.MockTransport(handler), sleep=sleep
    ), slept


def test_http_retries_same_call_with_backoff_then_succeeds():
    calls = []

    def h(req):
        calls.append(json.loads(req.content))
        return (
            httpx.Response(503)
            if len(calls) == 1
            else (httpx.Response(429) if len(calls) == 2 else httpx.Response(200, json=OK))
        )

    eng, slept = engine(h)
    res = run(eng.chat(body()))
    assert res.tries == 3 and slept == [2, 4] and len(res.latency_ms) == 3
    assert all(c == calls[0] for c in calls), "같은 호출 그대로 재요청"


def test_http_exhaustion_4xx_and_auth():
    eng, slept = engine(lambda r: httpx.Response(502))
    with pytest.raises(G.TransportFailure) as ei:
        run(eng.chat(body()))
    assert ei.value.kind == "transport" and slept == [2, 4, 8]
    eng, slept = engine(lambda r: httpx.Response(400, json={"error": "ctx"}))
    with pytest.raises(G.TransportFailure) as ei:
        run(eng.chat(body()))
    assert ei.value.kind == "http_4xx" and slept == [], "400 은 재요청 없이"
    for code in (401, 403):
        eng, _ = engine(lambda r, c=code: httpx.Response(c))
        with pytest.raises(G.AuthFailure):
            run(eng.chat(body()))

    def down(req):
        raise httpx.ConnectError("down")

    eng, slept = engine(down, retries=2)
    with pytest.raises(G.TransportFailure):
        run(eng.chat(body()))
    assert slept == [2, 4]


def test_http_client_sends_key_header_but_ignores_env_proxy(monkeypatch):
    monkeypatch.setenv("PMODEL_KEY_T", "k-secret-1234")
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy:3128")
    seen = {}

    def h(req):
        seen["auth"] = req.headers.get("authorization")
        seen["url"] = str(req.url)
        return httpx.Response(200, json=OK)

    eng, _ = engine(h)
    run(eng.chat(body()))
    assert (
        seen["auth"] == "Bearer k-secret-1234"
        and seen["url"] == "http://endpoint.invalid:8000/v1/chat/completions"
    )
    assert eng._client._trust_env is False


def mk_ledger(tmp_path, eng, **kw):
    return G.CallLedger(
        eng,
        tool="rephrase",
        base_seed=7,
        served_model="served-x",
        model_name="n",
        partial_dir=tmp_path / "calls",
        **kw,
    )


def req(content="q", tools=None):
    return {
        "model": "served-x",
        "messages": [{"role": "user", "content": content}],
        "tools": tools,
        "tool_choice": None,
        "response_format": None,
        "sampling": {"temperature": 0},
        "extra_body": {"chat_template_kwargs": {"enable_thinking": False}},
    }


CTX = G.CallCtx("u1", "sha256:k", 0, "gen", "explanatory/officer")


def test_ledger_records_raw_response_and_never_the_key(tmp_path, monkeypatch):
    monkeypatch.setenv("PMODEL_KEY_T", "k-secret-1234")
    raw = {
        **OK,
        "choices": [
            {
                "message": {"role": "assistant", "content": "ok", "reasoning_content": "생각"},
                "finish_reason": "stop",
            }
        ],
        "system_fingerprint": "fp",
    }
    eng, _ = engine(lambda r: httpx.Response(200, json=raw))
    led = mk_ledger(tmp_path, eng)
    res = run(led.call(req(), CTX, 0))
    rec = res.record
    assert rec["response"]["raw"]["choices"][0]["message"]["reasoning_content"] == "생각", (
        "원응답 그대로(reasoning 포함)"
    )
    assert rec["request"]["seed"] == G.seed_for(
        "rephrase", 7, "u1", "explanatory/officer", 0, "gen", 0
    )
    assert rec["http"]["status"] == 200 and rec["cached"] is False and led.counts["sent"] == 1
    blob = json.dumps(led.records, ensure_ascii=False) + "".join(
        p.read_text() for p in (tmp_path / "calls").glob("*.json")
    )
    assert (
        "k-secret-1234" not in blob
        and "Authorization" not in blob
        and "endpoint.invalid" not in blob
    )


def test_ledger_cache_replays_from_partial_and_reuse(tmp_path):
    fake = G.FakeEngine()
    led = mk_ledger(tmp_path, fake)
    r1 = run(led.call(req("a"), CTX, 0))
    led2 = mk_ledger(
        tmp_path, G.FakeEngine(G.FakeKnobs(die_after_sent=0))
    )  # 보내면 죽는 엔진 — 캐시가 덮어야 함
    r2 = run(led2.call(req("a"), CTX, 0))
    assert (
        led2.counts["cached_partial"] == 1
        and led2.counts["sent"] == 0
        and r2.raw == r1.raw
        and r2.record == r1.record
    )
    reuse = {r1.record["call_key"]: r1.record}
    led3 = G.CallLedger(
        G.FakeEngine(G.FakeKnobs(die_after_sent=0)),
        tool="rephrase",
        base_seed=7,
        served_model="served-x",
        model_name="n",
        reuse_calls=reuse,
    )
    run(led3.call(req("a"), CTX, 0))
    assert led3.counts["cached_reuse"] == 1


def test_ledger_key_is_stable_under_random_tool_call_ids_and_changes_with_content(tmp_path):
    led = mk_ledger(tmp_path, G.FakeEngine())

    def r(call_id):
        q = req("a")
        q["messages"] += [
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": call_id,
                        "type": "function",
                        "function": {"name": "t", "arguments": "{}"},
                    }
                ],
            },
            {"role": "tool", "tool_call_id": call_id, "content": "x"},
        ]
        return q

    a = run(led.call(r("call_aaa"), CTX, 0))
    b = run(led.call(r("chatcmpl-tool-bbb"), CTX, 0))
    assert a.record["call_key"] == b.record["call_key"] and led.counts["cached_partial"] == 1, (
        "난수 id 가 달라도 같은 호출 — 캐시 적중"
    )
    c = run(led.call(req("different"), CTX, 0))
    assert c.record["call_key"] != a.record["call_key"]


def test_ledger_key_does_not_include_checker_version(tmp_path):
    """GN-01 — 검사기 판은 열쇠 어디에도 없다(검사만 바꾼 재실행은 생성을 다시 하지 않음). 열쇠 재료 = 요청 본문뿐."""
    led = mk_ledger(tmp_path, G.FakeEngine())
    k1 = run(led.call(req("a"), CTX, 0)).record["call_key"]
    from pmodel_rephrase import factcheck as FC

    old = FC.CHECKER_VERSION
    FC.CHECKER_VERSION = "fc-999"
    try:
        led2 = mk_ledger(tmp_path, G.FakeEngine(G.FakeKnobs(die_after_sent=0)))
        r = run(led2.call(req("a"), CTX, 0))
        assert r.record["call_key"] == k1 and led2.counts["sent"] == 0
    finally:
        FC.CHECKER_VERSION = old
    # 음성 대조: 검사기 판을 열쇠에 넣는 대역은 같은 요청에 다른 열쇠를 줌(그러면 sent > 0 으로 잡힘)
    naive = lambda q, v: G.sha_hex(G.canonical(q) + v)  # noqa: E731
    assert naive(req("a"), "fc-1") != naive(req("a"), "fc-999")


def test_consecutive_failures_abort_the_run(tmp_path):
    led = mk_ledger(
        tmp_path, G.FakeEngine(G.FakeKnobs(transport={"u": "transport"})), abort_after=3
    )
    ctxs = [G.CallCtx("u", None, 0, "gen", "") for _ in range(3)]

    def r(i):
        q = req(f"조각 id: u{i}\n<원문>x</원문>")
        return q

    for i in range(2):
        with pytest.raises(G.TransportFailure):
            run(led.call(r(i), ctxs[i], 0))
    with pytest.raises(G.GenError) as ei:
        run(led.call(r(2), ctxs[2], 0))
    assert ei.value.error == "endpoint_unavailable"


def test_chat_model_refuses_tools_outside_allowed_list(tmp_path):
    from langchain_core.tools import StructuredTool

    led = mk_ledger(tmp_path, G.FakeEngine())
    trace = G.ModelTrace()
    m = G.make_chat_model(
        led, CTX, sampling={}, extra_body={}, allowed_tools=["read_neighbor"], trace=trace
    )
    ok = StructuredTool(
        name="read_neighbor",
        description="d",
        args_schema={"type": "object", "properties": {}},
        func=lambda: "x",
    )
    m.bind_tools([ok])
    leak = StructuredTool(
        name="write_todos",
        description="d",
        args_schema={"type": "object", "properties": {}},
        func=lambda: "x",
    )
    with pytest.raises(G.GenError) as ei:
        m.bind_tools([ok, leak])
    assert ei.value.item == "harness.tools"


def test_default_agent_tools_list_matches_installed_deepagents():
    """deepagents 판이 바뀌어 새 기본 도구가 생기면 이 시험이 먼저 깨진다 — DEFAULT_AGENT_TOOLS 를 고쳐야 함."""
    from deepagents.middleware.filesystem import _FS_TOOL_ORDER

    assert set(_FS_TOOL_ORDER) | {"execute", "write_todos", "task"} == set(G.DEFAULT_AGENT_TOOLS)


def test_end_to_end_no_connection_outside_endpoint_and_tracing_off(tmp_path, monkeypatch):
    """GN-07 — fake 엔진 실행 중 소켓 연결 0, LangSmith 환경 변수는 도구가 지움."""
    from pmodel_rephrase import cli

    attempts = []
    real = socket.socket.connect
    monkeypatch.setattr(
        socket.socket, "connect", lambda self, addr: attempts.append(addr) or real(self, addr)
    )
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    monkeypatch.setenv("LANGSMITH_API_KEY", "ls-secret")
    monkeypatch.setenv("PMODEL_REPHRASE_ENGINE", "fake")
    out = tmp_path / "output"
    c, r, b = T.standard_inputs(out, 2)
    pf = tmp_path / "p.json"
    pf.write_text(
        json.dumps({"params": T.params(c, r, b), "outputs": {"pieces": "p", "units": "p-units"}}),
        encoding="utf-8",
    )
    assert (
        cli.main(
            ["generate", "--params", str(pf), "--out", str(out), "--run-dir", str(tmp_path / "run")]
        )
        == 0
    )
    assert attempts == [], f"끝점 밖(또는 어디로든) 연결 시도: {attempts}"
    import os

    assert "LANGSMITH_TRACING" not in os.environ and "LANGSMITH_API_KEY" not in os.environ


def test_fake_engine_is_deterministic_function_of_request():
    e1, e2 = G.FakeEngine(), G.FakeEngine()
    b = {
        "model": "m",
        "messages": [{"role": "user", "content": "조각 id: x\n<원문>\n본문 3년\n</원문>"}],
        "tools": None,
    }
    assert run(e1.chat(b)).raw == run(e2.chat(b)).raw
