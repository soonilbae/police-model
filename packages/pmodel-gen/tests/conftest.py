# SPDX-License-Identifier: Apache-2.0
"""엔진 시험 공통 — 정본 `src` 를 경로에 넣고(설치 안 해도 돎), 스크립트 엔진·응답 짓기 도우미를 둔다. 네트워크 없음."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from pmodel_gen import ledger as L  # noqa: E402
from pmodel_gen import transport as T  # noqa: E402

REPO = Path(__file__).resolve().parents[3]
#: 기준 장부(단계 0) — output/ 이 없는 기계에서는 이를 쓰는 시험을 건너뛴다(GE45)
BASELINES = {
    "rephrase": {
        "units": REPO / "output/rephrase/rephrase-pilot-units.qwen3-5-122b-a10b/e948c598febc",
        "pieces": REPO / "output/rephrase/rephrase-pilot.qwen3-5-122b-a10b/e73261bd7a58",
    },
    "qagen": {
        "units": REPO / "output/qagen/qagen-pilot-units.qwen3-5-122b-a10b/3ca83ba5252c",
        "pieces": REPO / "output/qagen/qagen-pilot.qwen3-5-122b-a10b/a8d7992581b5",
    },
}


def baseline_dirs(tool: str) -> dict[str, Path]:
    """기준 장부 폴더 — 이 기계에 없으면 건너뜀. 개발 기계의 정식 출력 루트(`/DATA/police-model/output`)도 찾는다(워크트리에서 돌 때)."""
    out = {}
    for k, p in BASELINES[tool].items():
        if not p.is_dir():
            alt = Path("/DATA/police-model") / p.relative_to(REPO)
            p = alt if alt.is_dir() else p
        out[k] = p
    if not all(p.is_dir() for p in out.values()):
        pytest.skip(f"기준 장부 없음({tool}) — output/ 장부가 없는 기계에서는 건너뜀")
    return out


def run(coro):
    return asyncio.run(coro)


class ScriptEngine(T.Engine):
    """정해 둔 응답을 차례로 돌려주는 엔진 — 요청 본문·반복 상태만 본다."""

    name = "script"
    version = "script-1"

    def __init__(self, replies):
        self.replies = list(replies)
        self.bodies: list[dict] = []

    async def chat(self, body):
        self.bodies.append(body)
        return T.EngineResult(raw=self.replies.pop(0), status=200, tries=1, latency_ms=[1.0])


def reply(*calls, content=None, finish="tool_calls", reasoning=None):
    msg = {
        "role": "assistant",
        "content": content,
        "tool_calls": [
            {"id": f"c{i}", "type": "function", "function": {"name": n, "arguments": a}}
            for i, (n, a) in enumerate(calls)
        ],
    }
    if not calls:
        msg.pop("tool_calls")
    if reasoning is not None:
        msg["reasoning_content"] = reasoning
    return {
        "choices": [{"message": msg, "finish_reason": finish if calls else "stop"}],
        "usage": {"prompt_tokens": 3, "completion_tokens": 1},
    }


def make_ledger(engine, tmp_path=None, **kw):
    return L.CallLedger(
        engine,
        tool="t",
        base_seed=7,
        served_model="served-x",
        model_name="n",
        partial_dir=None if tmp_path is None else tmp_path / "calls",
        **kw,
    )


CTX = L.CallCtx("u1", "sha256:k", 0, "gen", "a")
