# vendored from: packages/pmodel-gen/src/pmodel_gen/cells/single.py
# sha256: f4b46babcf11f350fc407942871f726eb4739ecbd2ffc913dde7705aa1e284c1
# SPDX-License-Identifier: Apache-2.0
"""단일 호출 칸 — 도구 없는 구조 출력 한 번(§E3.3 `single`)."""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from ..ledger import CallCtx, CallLedger, CallResult


async def run_single(
    ledger: CallLedger,
    ctx: CallCtx,
    *,
    system_prompt: str,
    user_prompt: str,
    schema: dict[str, Any],
    schema_name: str,
    sampling: Mapping[str, Any],
    extra_body: Mapping[str, Any],
    turn: int = 0,
) -> tuple[dict[str, Any] | None, CallResult]:
    """도구 없는 단일 호출(single_call 생성·왕복·망침 표본) — 구조 출력 response_format. 해석 실패는 None."""
    req = {
        "model": ledger.served_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "tools": None,
        "tool_choice": None,
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": schema_name, "schema": schema, "strict": True},
        },
        "sampling": dict(sampling),
        "extra_body": dict(extra_body),
    }
    res = await ledger.call(req, ctx, turn)
    content = res.raw["choices"][0]["message"].get("content") or ""
    try:
        d = json.loads(content)
    except ValueError:
        return None, res
    return (d if isinstance(d, dict) else None), res
