# vendored from: packages/pmodel-gen/src/pmodel_gen/schema.py
# sha256: 8f7d42e3395f7acd95db21ec05bb820179e6f27eb89abb1bec056ff0502351bd
# SPDX-License-Identifier: Apache-2.0
"""출력 스키마(JSON Schema 파일 정본)와 작은 검사기(엔진 설계 §E2.3 `schema`, D2-0470 ⑤).

스키마는 묶음 `schemas/<이름>.schema.json` 파일이 정본이고, 요청 본문에는 파일을 읽은 객체를 **그대로** 싣는다(파일 바이트 sha256 이 묶음 지문에 듦).
`jsonschema` 꾸러미는 쓰지 않는다(두 환경 어디에도 없음) — 엔진이 쓰는 키워드만 이 검사기가 안다: type·properties·required·additionalProperties·enum·items·description.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .canon import sha_hex
from .errors import GenError

#: 엔진 검사기가 아는 키워드(그 밖은 pack_invalid)
KEYWORDS = frozenset(
    {"type", "properties", "required", "additionalProperties", "enum", "items", "description"}
)
TYPES = frozenset({"object", "string", "integer", "boolean", "array", "number"})


@dataclass(frozen=True)
class SchemaRef:
    """묶음 스키마 파일 하나 — 상대 경로·파일 바이트 sha256·읽은 객체."""

    rel: str
    sha256: str
    obj: Mapping[str, Any]


def _problems(node: Any, path: str = "$") -> list[str]:
    """선언 검사 — 아는 키워드만, 최상위 object·additionalProperties false 는 호출부가 따로 본다."""
    out: list[str] = []
    if not isinstance(node, dict):
        return [f"{path}: 스키마 노드가 객체가 아님"]
    for k in node:
        if k not in KEYWORDS:
            out.append(f"{path}: 엔진 검사기가 모르는 키워드 {k!r}")
    t = node.get("type")
    if t not in TYPES:
        out.append(f"{path}: type 이 없거나 모르는 값 {t!r}")
    for name, sub in (node.get("properties") or {}).items():
        out += _problems(sub, f"{path}.{name}")
    if "items" in node:
        out += _problems(node["items"], f"{path}[]")
    return out


def load_schema(root: Path, rel: str) -> SchemaRef:
    """`<묶음 폴더>/<rel>` 을 읽는다 — JSON 으로 읽히고, 아는 키워드만, 최상위가 `type: object`·`additionalProperties: false` 여야 한다(§E4.2 선언 검사)."""
    p = Path(root) / rel
    try:
        data = p.read_bytes()
        obj = json.loads(data.decode("utf-8"))
    except (OSError, ValueError) as e:
        raise GenError("pack_invalid", f"스키마 {rel} 을 읽지 못했습니다: {e}", "pack.valid") from e
    probs = _problems(obj)
    if not isinstance(obj, dict) or obj.get("type") != "object":
        probs.append("최상위 type 이 object 가 아님")
    elif obj.get("additionalProperties") is not False:
        probs.append("최상위 additionalProperties 가 false 가 아님")
    if probs:
        raise GenError("pack_invalid", f"스키마 {rel}: " + "; ".join(probs[:4]), "pack.valid")
    return SchemaRef(rel, sha_hex(data), obj)


def response_format_of(s: SchemaRef, name: str) -> dict[str, Any]:
    """구조 출력 요청의 `response_format` — 단일 호출 칸이 씀."""
    return {"type": "json_schema", "json_schema": {"name": name, "schema": s.obj, "strict": True}}


def final_tool_of(s: SchemaRef, name: str, description: str) -> dict[str, Any]:
    """최종 답 도구 정의(OpenAI 꼴) — 도구 반복 칸이 씀."""
    return {
        "type": "function",
        "function": {"name": name, "description": description, "parameters": s.obj},
    }


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _check(value: Any, node: Mapping[str, Any], path: str, out: list[str]) -> None:
    t = node.get("type")
    ok = {
        "object": isinstance(value, dict),
        "string": isinstance(value, str),
        "integer": _is_int(value),
        "boolean": isinstance(value, bool),
        "array": isinstance(value, list),
        "number": isinstance(value, (int, float)) and not isinstance(value, bool),
    }.get(str(t), True)
    if not ok:
        out.append(f"{path}: {t} 이어야 하는데 {type(value).__name__}")
        return
    if "enum" in node and value not in node["enum"]:
        out.append(f"{path}: 허용 값 밖 {value!r}")
    if t == "object":
        props = node.get("properties") or {}
        for k in node.get("required") or []:
            if k not in value:
                out.append(f"{path}: 필수 칸 {k!r} 이 없음")
        for k, v in value.items():
            if k in props:
                _check(v, props[k], f"{path}.{k}", out)
            elif node.get("additionalProperties") is False:
                out.append(f"{path}: 선언에 없는 칸 {k!r}")
    elif t == "array" and "items" in node:
        for i, v in enumerate(value):
            _check(v, node["items"], f"{path}[{i}]", out)


def validate(value: Any, s: SchemaRef) -> list[str]:
    """응답 인수 검사 — 오류 글은 한국어, 모델에 되돌리지 않는다(형식 탈락 이유 `c1.form_parse` 로만 쓰임)."""
    out: list[str] = []
    _check(value, s.obj, "$", out)
    return out
