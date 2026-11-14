# SPDX-License-Identifier: Apache-2.0
"""자체 `own` 도구 반복(엔진 설계 §E3.4·§E9.5 「바이트를 맞춰야 할 동작」) — 옛 deepagents 경로가 하던 일을 하나씩."""

from __future__ import annotations

import importlib
import json
import sys

import pytest
from conftest import CTX, ScriptEngine, make_ledger, reply, run
from pmodel_gen.canon import sha_hex
from pmodel_gen.cells import tool_loop as TL
from pmodel_gen.errors import GenError

SCHEMA = {
    "type": "object",
    "properties": {"text": {"type": "string"}},
    "required": ["text"],
    "additionalProperties": False,
}


def spec(name="read_neighbor", fn=None, ran=None):
    def f(args):
        if ran is not None:
            ran.append((name, args))
        return fn(args) if fn else {"found": False}

    return TL.ToolSpec(name, "d", {"type": "object", "properties": {}}, f)


def agent(eng, tools, limit=3, tmp_path=None):
    return run(
        TL.run_agent(
            make_ledger(eng, tmp_path),
            CTX,
            system_prompt="S",
            user_prompt="U",
            tools=tools,
            final_schema=SCHEMA,
            final_name="Final",
            call_limit=limit,
            sampling={"temperature": 0},
            extra_body={"x": 1},
        )
    )


def test_request_body_shape_and_tool_order():
    eng = ScriptEngine([reply(("Final", '{"text":"끝"}'))])
    r = agent(eng, [spec("a"), spec("b")])
    b = eng.bodies[0]
    assert [t["function"]["name"] for t in b["tools"]] == ["a", "b", "Final"]
    assert b["tool_choice"] == "required" and "response_format" not in b
    assert b["messages"] == [{"role": "system", "content": "S"}, {"role": "user", "content": "U"}]
    assert b["tools"][-1]["function"]["description"] == TL.FINAL_DESCRIPTION
    assert b["tools"][-1]["function"]["parameters"] == SCHEMA
    assert r.status == "ok" and r.structured == {"text": "끝"} and r.n_calls == 1
    assert r.tool_names == ["a", "b", "Final"]


def test_tool_args_are_canonical_empty_content_is_none_and_reasoning_not_echoed():
    ran = []
    eng = ScriptEngine(
        [
            reply(("a", '{"z": 1, "b": "가"}'), reasoning="생각", content=""),
            reply(("Final", '{"text":"끝"}')),
        ]
    )
    agent(eng, [spec("a", ran=ran)])
    asst, tool = eng.bodies[1]["messages"][2:4]
    assert asst == {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": "c0",
                "type": "function",
                "function": {"name": "a", "arguments": '{"b":"가","z":1}'},
            }
        ],
    }
    assert "reasoning_content" not in asst and "reasoning" not in asst
    assert tool == {"role": "tool", "tool_call_id": "c0", "content": '{"found":false}'}
    assert ran == [("a", {"z": 1, "b": "가"})]


def test_two_tools_in_one_turn_run_in_order_and_results_follow_in_order():
    ran = []
    eng = ScriptEngine([reply(("a", "{}"), ("b", '{"k":1}')), reply(("Final", '{"text":"끝"}'))])
    agent(eng, [spec("a", ran=ran), spec("b", ran=ran)])
    assert [n for n, _ in ran] == ["a", "b"]
    msgs = eng.bodies[1]["messages"]
    assert [m["role"] for m in msgs[2:]] == ["assistant", "tool", "tool"]
    assert [m["tool_call_id"] for m in msgs[3:]] == ["c0", "c1"]


def test_final_wins_over_other_tool_in_same_turn_and_other_tool_is_not_run():
    ran = []
    eng = ScriptEngine([reply(("a", "{}"), ("Final", '{"text":"끝"}'))])
    r = agent(eng, [spec("a", ran=ran)])
    assert r.status == "ok" and not ran and len(eng.bodies) == 1


def test_last_turn_forces_final_tool_only():
    eng = ScriptEngine([reply(("a", "{}")), reply(("a", "{}")), reply(("Final", '{"text":"끝"}'))])
    r = agent(eng, [spec("a")], limit=3)
    last = eng.bodies[2]
    assert [t["function"]["name"] for t in last["tools"]] == ["Final"]
    assert last["tool_choice"] == {"type": "function", "function": {"name": "Final"}}
    assert r.status == "ok" and r.n_calls == 3


def test_text_only_answer_gets_one_forced_final_call():
    eng = ScriptEngine([reply(content="그냥 글"), reply(("Final", '{"text":"끝"}'))])
    r = agent(eng, [spec("a")], limit=3)
    assert r.status == "ok" and r.n_calls == 2
    forced = eng.bodies[1]
    assert forced["messages"] == eng.bodies[0]["messages"], (
        "강제 호출은 같은 메시지 목록(글 답은 이어 붙이지 않음)"
    )
    assert [t["function"]["name"] for t in forced["tools"]] == ["Final"]


def test_text_only_answer_on_the_last_allowed_call_ends_as_call_limit():
    eng = ScriptEngine([reply(("a", "{}")), reply(("a", "{}")), reply(content="글")])
    r = agent(eng, [spec("a")], limit=3)
    assert r.structured is None and r.status == "call_limit" and r.n_calls == 3


def test_invalid_json_arguments_are_not_a_tool_call_and_end_the_run():
    """옛 틀의 invalid_tool_call — 인수가 깨진 최종 답은 도구 호출로 안 세고, 응답에 도구 호출 항목이 있으니 글 답 강제도 없이 최종 답 없이 끝."""
    eng = ScriptEngine([reply(("Final", "{깨짐")), reply(("Final", '{"text":"x"}'))])
    r = agent(eng, [spec("a")], limit=5)
    assert r.structured is None and r.status == "no_structured" and r.n_calls == 1


def test_non_object_arguments_are_not_a_tool_call():
    eng = ScriptEngine([reply(("a", "[1,2]")), reply(("a", "[1,2]"))])
    r = agent(eng, [spec("a")], limit=4)
    assert r.structured is None and r.n_calls == 1


def test_invalid_json_on_the_last_allowed_call_is_call_limit():
    eng = ScriptEngine([reply(("a", "{}")), reply(("a", "{}")), reply(("Final", "{깨짐"))])
    r = agent(eng, [spec("a")], limit=3)
    assert r.structured is None and r.status == "call_limit" and r.n_calls == 3


def test_multiple_final_calls_get_the_old_framework_error_text_then_continue():
    eng = ScriptEngine(
        [
            reply(("Final", '{"text":"1"}'), ("Final", '{"text":"2"}')),
            reply(("Final", '{"text":"3"}')),
        ]
    )
    r = agent(eng, [spec("a")], limit=4)
    assert r.status == "ok" and r.structured == {"text": "3"} and r.n_calls == 2
    errs = [m["content"] for m in eng.bodies[1]["messages"] if m["role"] == "tool"]
    assert (
        errs
        == [
            "Error: Model incorrectly returned multiple structured responses (Final, Final) when only one is expected.\n Please fix your mistakes."
        ]
        * 2
    )


def test_unknown_tool_gets_error_text_and_is_not_run():
    ran = []
    eng = ScriptEngine([reply(("write_todos", "{}")), reply(("Final", '{"text":"끝"}'))])
    agent(eng, [spec("a", ran=ran)])
    assert not ran
    assert eng.bodies[1]["messages"][-1]["content"] == (
        "Error: write_todos is not a valid tool, try one of [a, Final]."
    )


def test_tool_exception_propagates_not_swallowed():
    def boom(_):
        raise RuntimeError("도구 결함")

    eng = ScriptEngine([reply(("a", "{}"))])
    with pytest.raises(RuntimeError, match="도구 결함"):
        agent(eng, [spec("a", fn=boom)])


def test_counts_tokens_finish_reasons_reasoning_and_system_sha():
    eng = ScriptEngine([reply(("a", "{}"), reasoning="r"), reply(("Final", '{"text":"끝"}'))])
    r = agent(eng, [spec("a")])
    assert r.prompt_tokens == 6 and r.completion_tokens == 2 and r.reasoning_seen
    assert r.finish_reasons == ["tool_calls", "tool_calls"]
    assert r.tool_uses == {"a": 1} and len(r.call_keys) == 2 and len(set(r.call_keys)) == 2
    assert r.system_prompt_sha256 == sha_hex("S")


def test_same_requests_give_same_call_keys_and_cache_serves_them(tmp_path):
    """같은 응답이면 같은 요청 → 같은 호출 열쇠 → 두 번째 실행은 캐시(보내지 않음)."""
    replies = [reply(("a", '{"k":1}')), reply(("Final", '{"text":"끝"}'))]
    e1 = ScriptEngine(replies)
    r1 = agent(e1, [spec("a")], tmp_path=tmp_path)
    e2 = ScriptEngine([])
    r2 = agent(e2, [spec("a")], tmp_path=tmp_path)
    assert r1.call_keys == r2.call_keys and not e2.bodies
    assert json.dumps(r1.structured) == json.dumps(r2.structured)


def test_no_langchain_or_deepagents_in_engine_modules():
    for m in (
        "flow",
        "measures",
        "output",
        "fake",
        "cells.single",
        "cells.judge",
        "pack",
        "quotes",
        "transport",
    ):
        importlib.import_module(f"pmodel_gen.{m}")
    bad = [
        n
        for n in sys.modules
        if n.split(".")[0]
        in {"langchain", "langchain_core", "langgraph", "deepagents", "langsmith"}
    ]
    assert bad == []


def test_generror_type_is_exported():
    assert issubclass(GenError, Exception)
