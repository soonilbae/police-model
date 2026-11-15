# vendored from: packages/pmodel-gen/src/pmodel_gen/request.py
# sha256: 9e5582d08ab24df7bfbfaeb5945bde2e03e5791232eeadeddc77865464c1e105
# SPDX-License-Identifier: Apache-2.0
"""요청 본문 짓기 — 장부 꼴 요청 정규화·호출 열쇠·보낼 본문(§E2.2 `request`)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .canon import canonical, sha_hex


def normalize_request(req: Mapping[str, Any]) -> dict[str, Any]:
    """열쇠용 요청 — 도구 호출 id 의 난수 부분을 등장 순서 번호로 바꾸고 나머지는 그대로(키 순서는 canonical 이 정렬)."""
    ids: dict[str, str] = {}

    def mapped(i: Any) -> str:
        return ids.setdefault(str(i), f"call_{len(ids)}")

    msgs = []
    for m in req["messages"]:
        m2 = dict(m)
        if m2.get("tool_calls"):
            m2["tool_calls"] = [{**tc, "id": mapped(tc.get("id"))} for tc in m2["tool_calls"]]
        if m2.get("tool_call_id") is not None:
            m2["tool_call_id"] = mapped(m2["tool_call_id"])
        msgs.append(m2)
    return {**req, "messages": msgs}


def call_key(served_model: str, model_name: str, req: Mapping[str, Any]) -> str:
    return "sha256:" + sha_hex(
        canonical(
            {
                "served_model": served_model,
                "model_name": model_name,
                "request": normalize_request(req),
            }
        )
    )


def http_body(req: Mapping[str, Any]) -> dict[str, Any]:
    body: dict[str, Any] = {"model": req["model"], "messages": req["messages"], "seed": req["seed"]}
    for k in ("tools", "tool_choice", "response_format"):
        if req.get(k) is not None:
            body[k] = req[k]
    body.update(req["sampling"])
    body.update(req.get("extra_body") or {})
    return body
