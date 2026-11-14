# vendored from: packages/pmodel-gen/src/pmodel_gen/cells/tool_loop.py
# sha256: 02ced458ad1b83056d2a6b662471c44b60ceeb76b67549077f740d0e3875692e
# SPDX-License-Identifier: Apache-2.0
"""도구 반복 칸 — 자체 `own` 반복(엔진 설계 §E3.4). deepagents·langchain 없이 같은 요청 본문을 낸다.

옛 `gencore.run_agent`(deepagents 최소 꼴 + `GenChatModel`)가 하던 일을 그대로 옮긴 것이다(조사 P §2.5 의 36줄 반복 + 옛 경로의 동작 목록):
- 요청 본문은 엔진이 바이트까지 짓는다 — 메시지는 OpenAI 꼴 dict, 도구 인수는 `canonical`, 생각 칸(`reasoning_content`)은 되돌려 보내지 않는다.
- 호출 상한의 **마지막 호출**은 최종 답 도구만 붙여 지정하고, 도구 없이 글로만 답하면 남은 호출 하나로 최종 답 도구를 지정해 다시 부른다(생성 공통 §G6.1).
- 한 차례에 도구를 여럿 부르면 나온 순서대로 실행하고 결과 메시지를 같은 순서로 잇는다. 최종 답 도구와 다른 도구가 같은 차례에 나오면 최종 답이 이긴다.
- 최종 답 도구를 둘 이상 부르면 옛 틀이 모델에 돌려주던 글(`MULTI_FINAL_ERROR`)을 돌려주고 계속한다. 모르는 도구 이름은 `UNKNOWN_TOOL_ERROR`.
- 인수가 JSON 객체가 아닌 호출은 도구 호출로 세지 않는다(옛 틀의 invalid_tool_call — 최종 답이면 최종 답이 없는 채 끝남).
- 도구 함수의 예외는 삼키지 않는다(옛 틀과 같음 — 도구 결함은 단위 오류로 올라감).
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from ..canon import canonical, sha_hex
from ..ledger import CallCtx, CallLedger, CallResult

#: 반복 구현 이름·판 — 레코드·`unit_key.harness.version` 에 든다(옛 값은 `deepagents-0.7.32`).
LOOP_NAME = "own"
LOOP_VERSION = "own-1"
#: 최종 답 도구 설명(요청 본문에 실림 — 바꾸면 호출 열쇠가 바뀜)
FINAL_DESCRIPTION = "최종 답 — 이 도구를 불러 답을 냅니다"
#: 옛 틀(langgraph ToolNode·langchain 구조 출력)이 모델에 돌려주던 글 — 같은 글을 그대로 짓는다(영어 — 장부 바이트 재현).
UNKNOWN_TOOL_ERROR = "Error: {name} is not a valid tool, try one of [{names}]."
MULTI_FINAL_ERROR = (
    "Error: Model incorrectly returned multiple structured responses ({names}) when only one is expected."
    "\n Please fix your mistakes."
)


@dataclass
class ToolSpec:
    """에이전트 도구 — 순수 파이썬 함수 + JSON 스키마(틀 없이 지문을 셈). fn(args: dict) -> JSON 가능한 값."""

    name: str
    description: str
    parameters: dict[str, Any]
    fn: Callable[[dict[str, Any]], Any]
    #: 참이면 모델이 자기 글을 스스로 점검하는 도구 — 호출 수가 단위 장부의 `self_check_calls` 로 셈(요청 본문에는 영향 없음)
    self_check: bool = False

    def schema_sha256(self) -> str:
        return sha_hex(
            canonical(
                {"name": self.name, "description": self.description, "parameters": self.parameters}
            )
        )

    def descriptor(self) -> dict[str, str]:
        return {"name": self.name, "schema_sha256": self.schema_sha256()}


@dataclass
class AgentRun:
    structured: dict[str, Any] | None
    status: str  # ok | call_limit | no_structured
    n_calls: int
    call_keys: list[str]
    finish_reasons: list[str]
    reasoning_seen: bool
    completion_tokens: int
    prompt_tokens: int
    tool_names: list[str]
    tool_uses: Counter = field(default_factory=Counter)
    system_prompt_sha256: str = ""
    raws: list[dict[str, Any]] = field(default_factory=list)


def tool_def(name: str, description: str, parameters: Mapping[str, Any]) -> dict[str, Any]:
    """요청 본문의 도구 정의 — OpenAI 꼴."""
    return {
        "type": "function",
        "function": {"name": name, "description": description, "parameters": parameters},
    }


def _forced(name: str) -> dict[str, Any]:
    return {"type": "function", "function": {"name": name}}


def _parse_calls(msg: Mapping[str, Any]) -> list[dict[str, Any]]:
    """응답 메시지의 도구 호출 가운데 인수가 JSON 객체인 것만(나온 순서). 아닌 것은 도구 호출로 세지 않음."""
    out: list[dict[str, Any]] = []
    for tc in msg.get("tool_calls") or []:
        fn = tc["function"]
        try:
            args = json.loads(fn.get("arguments") or "{}")
        except ValueError:
            continue
        if not isinstance(args, dict):
            continue
        out.append({"name": fn["name"], "args": args, "id": tc["id"]})
    return out


def assistant_turn(msg: Mapping[str, Any], calls: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """도우미 차례 — 빈 글은 None, 도구 인수는 `canonical` 로 다시 씀, 생각 칸은 싣지 않음."""
    d: dict[str, Any] = {"role": "assistant", "content": (msg.get("content") or "") or None}
    if calls:
        d["tool_calls"] = [
            {
                "id": c["id"],
                "type": "function",
                "function": {"name": c["name"], "arguments": canonical(c["args"])},
            }
            for c in calls
        ]
    return d


def tool_turn(tool_call_id: str, content: str) -> dict[str, Any]:
    return {"role": "tool", "tool_call_id": tool_call_id, "content": content}


async def run_agent(
    ledger: CallLedger,
    ctx: CallCtx,
    *,
    system_prompt: str,
    user_prompt: str,
    tools: Sequence[ToolSpec],
    final_schema: dict[str, Any],
    final_name: str,
    call_limit: int,
    sampling: Mapping[str, Any],
    extra_body: Mapping[str, Any],
) -> AgentRun:
    """도구 반복 한 번(생성 공통 §G6.1·§G6.2). 최종 답 = 도구 `final_name`. 호출 상한 = `call_limit`(모델 호출 수)."""
    by_name = {t.name: t for t in tools}
    tool_defs = [tool_def(t.name, t.description, t.parameters) for t in tools]
    final_def = tool_def(final_name, FINAL_DESCRIPTION, final_schema)
    all_defs = [*tool_defs, final_def]
    uses: Counter = Counter()
    keys: list[str] = []
    finish: list[str] = []
    raws: list[dict[str, Any]] = []
    reasoning = False
    completion = prompt = 0
    turn = 0
    hit_last = False
    msgs: list[dict[str, Any]] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
    system_sha = sha_hex(system_prompt)

    async def send(force: bool) -> CallResult:
        nonlocal turn, reasoning, completion, prompt
        req = {
            "model": ledger.served_model,
            "messages": list(msgs),
            "tools": [final_def] if force else all_defs,
            "tool_choice": _forced(final_name) if force else "required",
            "response_format": None,
            "sampling": dict(sampling),
            "extra_body": dict(extra_body),
        }
        res = await ledger.call(req, ctx, turn)
        turn += 1
        raw = res.raw
        keys.append(res.record["call_key"])
        ch = raw["choices"][0]
        finish.append(str(ch.get("finish_reason")))
        m = ch["message"]
        if m.get("reasoning_content") or m.get("reasoning"):
            reasoning = True
        u = raw.get("usage") or {}
        completion += int(u.get("completion_tokens") or 0)
        prompt += int(u.get("prompt_tokens") or 0)
        raws.append(raw)
        return res

    structured: dict[str, Any] | None = None
    while turn < call_limit:  # 옛 틀의 호출 상한 중간 장치와 같은 자리 — 모델 호출 수가 상한이면 끝
        last = turn >= call_limit - 1
        hit_last = hit_last or last
        res = await send(last)
        msg = res.raw["choices"][0]["message"]
        if not msg.get("tool_calls") and turn < call_limit:
            res = await send(True)  # 글로만 답함 — 최종 답 도구로 다시(같은 메시지 목록)
            msg = res.raw["choices"][0]["message"]
        calls = _parse_calls(msg)
        if not calls:
            break  # 도구 호출 없음(또는 인수가 객체 아님) — 최종 답 없이 끝
        msgs.append(assistant_turn(msg, calls))
        finals = [c for c in calls if c["name"] == final_name]
        if len(finals) == 1:
            structured = finals[0]["args"]
            break
        if len(finals) > 1:
            err = MULTI_FINAL_ERROR.format(names=", ".join(c["name"] for c in finals))
            msgs.extend(tool_turn(c["id"], err) for c in finals)
        for c in calls:
            if c["name"] == final_name:
                continue
            spec = by_name.get(c["name"])
            if spec is None:
                content = UNKNOWN_TOOL_ERROR.format(
                    name=c["name"], names=", ".join(d["function"]["name"] for d in all_defs)
                )
            else:
                uses[spec.name] += 1
                content = canonical(spec.fn(c["args"]))
            msgs.append(tool_turn(c["id"], content))
    status = (
        "ok"
        if structured is not None
        else ("call_limit" if turn >= call_limit or hit_last else "no_structured")
    )
    return AgentRun(
        structured=structured,
        status=status,
        n_calls=turn,
        call_keys=keys,
        finish_reasons=finish,
        reasoning_seen=reasoning,
        completion_tokens=completion,
        prompt_tokens=prompt,
        tool_names=[d["function"]["name"] for d in all_defs],
        tool_uses=uses,
        system_prompt_sha256=system_sha,
        raws=raws,
    )


# ───────────────────────────── 반복 구현 자리(엔진 설계 §E3.4) ─────────────────────────────


@dataclass
class LoopSpec:
    """도구 반복 한 번의 입력 — 반복 구현은 본문을 직접 짓지 않고 이 값으로만 받는다."""

    system: str
    user: str
    tools: Sequence[ToolSpec]
    final_schema: dict[str, Any]
    final_name: str
    call_limit: int
    sampling: Mapping[str, Any]
    extra_body: Mapping[str, Any]


class ToolLoopRunner:
    """도구 반복 구현의 틀(Protocol 꼴) — `name`·`version` 은 `unit_key.harness` 에 든다. 모델에는 호출 장부(`ledger.call`)로만 닿는다."""

    name: str = ""
    version: str = ""

    async def run(  # pragma: no cover - 인터페이스
        self, spec: LoopSpec, ledger: CallLedger, ctx: CallCtx
    ) -> AgentRun:
        raise NotImplementedError


class OwnLoopRunner(ToolLoopRunner):
    """기본 구현 `own` — 위 `run_agent`(옛 deepagents 경로와 같은 요청 본문)."""

    name = LOOP_NAME
    version = LOOP_VERSION

    async def run(self, spec: LoopSpec, ledger: CallLedger, ctx: CallCtx) -> AgentRun:
        return await run_agent(
            ledger,
            ctx,
            system_prompt=spec.system,
            user_prompt=spec.user,
            tools=spec.tools,
            final_schema=spec.final_schema,
            final_name=spec.final_name,
            call_limit=spec.call_limit,
            sampling=spec.sampling,
            extra_body=spec.extra_body,
        )


#: 파라미터 `loop_runner` 의 닫힌 목록 — 틀이 들어오는 자리는 `cells/tool_loop_<이름>.py` 한 파일뿐(§E3.4). 목록에 없는 구현을 고른 run 은 시작 전 거부.
LOOP_RUNNERS: dict[str, Callable[[], ToolLoopRunner]] = {LOOP_NAME: OwnLoopRunner}


def loop_runner_of(name: str | None) -> ToolLoopRunner:
    """파라미터 `loop_runner`(null = 기본 `own`) → 구현. 이 환경에 없는 이름은 `param_invalid`(시작 전 거부)."""
    from ..errors import GenError  # noqa: PLC0415

    n = name or LOOP_NAME
    if n not in LOOP_RUNNERS:
        raise GenError(
            "param_invalid",
            f"loop_runner {n!r} 는 이 환경에 없는 구현입니다(있는 것: {sorted(LOOP_RUNNERS)})",
            "params.valid",
        )
    return LOOP_RUNNERS[n]()
