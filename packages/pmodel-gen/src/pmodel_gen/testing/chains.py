# SPDX-License-Identifier: Apache-2.0
"""사슬 대조(엔진 설계 §E3.5) — 지난 장부의 호출 기록을 「한 도구 반복 실행」 사슬로 묶고, 그 사슬을 지금 `own` 반복으로 다시 돌려 요청이 같은지 본다.

개발·시험 전용(사본에 싣지 않음). 원격 호출 0 — 응답은 기록된 원응답(응답 신탁), 도구 결과는 다음 차례 요청에 실린 기록된 도구 결과(도구 신탁).
조사 P §2.5 실험(`chains.py`·`exp_ownloop.py`)을 저장소로 옮긴 것이다(GE45).

    build_chains(records, cell)     단위·시도·칸으로 묶고, 차례 k 의 요청이 차례 k-1 의 요청 + 그 응답의 도구 호출 id 를 이어받는지로 가름
    compare_chain(chain, limit)     own 반복으로 다시 돌려 → ChainDiff(첫 차이 차례·칸·우리 값·기록 값) 또는 None
"""

from __future__ import annotations

import asyncio
import collections
import contextlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from ..canon import canonical
from ..cells.tool_loop import AgentRun, ToolSpec, run_agent
from ..ledger import CallResult
from ..request import normalize_request


def build_chains(records: Sequence[Mapping[str, Any]], cell: str) -> list[list[Mapping[str, Any]]]:
    groups: dict[tuple[Any, ...], list[Mapping[str, Any]]] = collections.defaultdict(list)
    for r in records:
        if r["cell"] == cell:
            groups[(r["unit_id"], r["attempt"], r.get("unit_key"))].append(r)
    out: list[list[Mapping[str, Any]]] = []
    for g in groups.values():
        g = sorted(g, key=lambda r: r["turn"])
        open_chains: list[list[Mapping[str, Any]]] = []
        for r in g:
            if r["turn"] == 0:
                c = [r]
                open_chains.append(c)
                out.append(c)
                continue
            msgs = r["request"]["messages"]
            ids = {m.get("tool_call_id") for m in msgs if m.get("role") == "tool"}
            ids |= {tc["id"] for m in msgs if m.get("tool_calls") for tc in m["tool_calls"]}
            hit = None
            for c in open_chains:
                last = c[-1]
                if last["turn"] != r["turn"] - 1:
                    continue
                prev = last["request"]["messages"]
                tcs = last["response"]["raw"]["choices"][0]["message"].get("tool_calls") or []
                if msgs[: len(prev)] == prev and (all(tc["id"] in ids for tc in tcs) or not tcs):
                    hit = c
                    break
            if hit is None:
                out.append([r])  # 이을 곳 없음 — 따로(대조에서 빠짐)
            else:
                hit.append(r)
    return out


def agent_chains(records: Sequence[Mapping[str, Any]], cell: str) -> list[list[Mapping[str, Any]]]:
    """대조 대상 — 첫 차례(turn 0)에 도구가 붙고 차례 번호가 빈틈없는 사슬(도구 없는 단일 호출·끝점 0번 검사의 ping 은 빠짐)."""
    return [
        c
        for c in build_chains(records, cell)
        if c[0]["turn"] == 0
        and c[0]["request"].get("tools")
        and [x["turn"] for x in c] == list(range(len(c)))
    ]


@dataclass(frozen=True)
class ChainDiff:
    first_turn: int  # 처음 갈린 차례(없는 차례를 보내려 했으면 기록 길이)
    field: str  # 갈린 요청 칸(messages·tools·tool_choice·sampling·seed·extra_body·model·response_format·turns)
    ours: Any
    recorded: Any


class _OracleLedger:
    """호출 장부 대역 — 우리 요청을 기록된 요청과 맞대고 기록된 원응답을 돌려준다(보내지 않음)."""

    def __init__(self, chain: Sequence[Mapping[str, Any]]) -> None:
        self.chain = chain
        self.served_model = chain[0]["request"]["model"]
        self.diff: ChainDiff | None = None
        self.sent: list[Mapping[str, Any]] = []

    async def call(self, req: dict[str, Any], ctx: Any, turn: int) -> CallResult:
        i = min(turn, len(self.chain) - 1)
        rec = self.chain[i]
        want = rec["request"]
        got = {**req, "seed": want["seed"]}
        self.sent.append(got)
        if self.diff is None:
            if turn >= len(self.chain):
                self.diff = ChainDiff(turn, "turns", turn + 1, len(self.chain))
            else:
                a, b = normalize_request(got), normalize_request(want)
                if canonical(a) != canonical(b):
                    for k in sorted({*a, *b}):
                        if canonical(a.get(k)) != canonical(b.get(k)):
                            self.diff = ChainDiff(turn, k, a.get(k), b.get(k))
                            break
        return CallResult(rec["response"]["raw"], dict(rec), "reuse")


def tool_oracle(chain: Sequence[Mapping[str, Any]]) -> dict[tuple[str, str], list[Any]]:
    """도구 신탁 — (도구 이름, canonical 인수) → 기록된 결과 값 목록(나온 순서). 결과는 도구 메시지의 글(= canonical(결과))에서 되살린다."""
    calls: dict[str, tuple[str, str]] = {}
    out: dict[tuple[str, str], list[Any]] = collections.defaultdict(list)
    seen: set[str] = set()
    for rec in chain:
        for m in rec["request"]["messages"]:
            for tc in m.get("tool_calls") or []:
                fn = tc["function"]
                calls[tc["id"]] = (fn["name"], canonical(json.loads(fn["arguments"] or "{}")))
            if (
                m.get("role") == "tool"
                and m["tool_call_id"] not in seen
                and m["tool_call_id"] in calls
            ):
                seen.add(m["tool_call_id"])
                with contextlib.suppress(
                    ValueError
                ):  # 오류 글(JSON 아님 — 모르는 도구·다중 최종 답)은 own 이 직접 짓는다
                    out[calls[m["tool_call_id"]]].append(json.loads(m["content"]))
    return out


def compare_chain(
    chain: Sequence[Mapping[str, Any]], *, call_limit: int
) -> tuple[ChainDiff | None, AgentRun]:
    q0 = chain[0]["request"]
    defs = [t["function"] for t in q0["tools"]]
    final = defs[-1]
    oracle = tool_oracle(chain)
    queues = {k: collections.deque(v) for k, v in oracle.items()}
    specs = []
    for d in defs[:-1]:

        def fn(args: dict[str, Any], _name: str = d["name"]) -> Any:
            q = queues.get((_name, canonical(args)))
            return q.popleft() if q else None

        specs.append(ToolSpec(d["name"], d["description"], d["parameters"], fn))
    led = _OracleLedger(chain)
    run = asyncio.run(
        run_agent(
            led,  # type: ignore[arg-type]
            None,  # type: ignore[arg-type]
            system_prompt=q0["messages"][0]["content"],
            user_prompt=q0["messages"][1]["content"],
            tools=specs,
            final_schema=final["parameters"],
            final_name=final["name"],
            call_limit=call_limit,
            sampling=q0["sampling"],
            extra_body=q0["extra_body"],
        )
    )
    diff = led.diff
    if diff is None and len(led.sent) != len(chain):
        diff = ChainDiff(min(len(led.sent), len(chain)), "turns", len(led.sent), len(chain))
    return diff, run
