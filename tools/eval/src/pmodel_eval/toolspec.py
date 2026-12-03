# SPDX-License-Identifier: Apache-2.0
"""tool.toml `[parameters]` 생성기와 도구 안 사본(errors.py·meaning.py) 대조 — `python -m pmodel_eval toolspec [--check|--write]`.

[parameters] 의 정본은 pydantic 모델(params.py)이고 tool.toml 의 표는 이 생성물이다(설계 §6.6, 공통 §A1). 생성 규칙:
type(string|int|float|bool|array|object) · required(기본값이 없으면 true, 기본값이 null 이면 false) · nullable · enum ·
default(null 이 아닐 때) · minimum·exclusive_minimum·maximum·exclusive_maximum·pattern·min_length · fields(중첩 모델 — 필드형 문자열 또는 중첩 표) ·
items(배열 원소형) · json_schema_extra 의 doc·implemented 는 그대로. torch 없이 import 된다(계약 시험이 workspace 환경에서 부름).
"""

from __future__ import annotations

import json
import tomllib
from pathlib import Path
from typing import Any

from .errors import ERRORS
from .meaning import MEASURES_MEANING, from_tool_toml
from .params import EvalParams

PARAMS_MODEL = EvalParams
TOOL_TOML = Path(__file__).resolve().parents[2] / "tool.toml"
_TYPE = {
    "string": "string",
    "array": "array",
    "object": "object",
    "integer": "int",
    "boolean": "bool",
    "number": "float",
}
_EXTRA = ("doc", "implemented")


def _deref(schema: dict[str, Any], node: dict[str, Any]) -> dict[str, Any]:
    while "$ref" in node:
        node = schema["$defs"][node["$ref"].split("/")[-1]]
    return node


def _unnull(node: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    if "anyOf" in node:
        alts = [a for a in node["anyOf"] if a.get("type") != "null"]
        if len(alts) == 1:
            return alts[0], len(alts) < len(node["anyOf"])
    return node, False


def _ftype(schema: dict[str, Any], node: dict[str, Any]) -> Any:
    node, nullable = _unnull(node)
    node = _deref(schema, node)
    q = "?" if nullable else ""
    if node.get("type") == "object" and "properties" in node:
        inner = {k: _ftype(schema, p) for k, p in node["properties"].items()}
        return {"nullable": True, "fields": inner} if nullable else inner
    if "const" in node:
        return f"enum({node['const']})" + q
    if "enum" in node:
        return "enum(" + "|".join(str(x) for x in node["enum"]) + ")" + q
    if node.get("type") == "array":
        return f"array[{_ftype(schema, node['items'])}]{q}"
    return _TYPE[node["type"]] + q


def parameters_table() -> dict[str, dict[str, Any]]:
    schema = PARAMS_MODEL.model_json_schema()
    required = set(schema.get("required", []))
    out: dict[str, dict[str, Any]] = {}
    for name, prop in schema["properties"].items():
        node, nullable = _unnull(prop)
        node = _deref(schema, node)
        e: dict[str, Any] = {"type": _TYPE[node.get("type", "object")]}
        if name in required:
            e["required"] = True
        elif prop.get("default") is None:
            e["required"] = False
        if nullable:
            e["nullable"] = True
        if "enum" in node:
            e["enum"] = list(node["enum"])
        for src, dst in (
            ("minimum", "minimum"),
            ("exclusiveMinimum", "exclusive_minimum"),
            ("maximum", "maximum"),
            ("exclusiveMaximum", "exclusive_maximum"),
            ("pattern", "pattern"),
            ("minLength", "min_length"),
        ):
            if src in node:
                e[dst] = node[src]
        if node.get("type") == "object" and "properties" in node:
            e["fields"] = {k: _ftype(schema, p) for k, p in node["properties"].items()}
        if node.get("type") == "array":
            items = _deref(schema, node["items"])
            if (
                items.get("type") == "object" and "properties" in items
            ):  # 객체 목록(qa·pool) — items = "object" + fields
                e["items"] = "object"
                e["fields"] = {k: _ftype(schema, q) for k, q in items["properties"].items()}
            else:
                e["items"] = _ftype(schema, node["items"])
        if prop.get("default") is not None:
            e["default"] = prop["default"]
        for k in _EXTRA:
            if k in prop:
                e[k] = prop[k]
        out[name] = e
    return out


def compare(tool_toml: Path = TOOL_TOML) -> list[str]:
    """생성물과 선언의 차이(빈 목록 = 같음)."""
    declared = tomllib.loads(tool_toml.read_text(encoding="utf-8")).get("parameters", {})
    generated = parameters_table()
    return [
        f"{k}: 선언 {declared.get(k)!r} ≠ 생성 {generated.get(k)!r}"
        for k in sorted(set(declared) | set(generated))
        if declared.get(k) != generated.get(k)
    ]


def _toml_key(k: str) -> str:
    ok = k and k.isascii() and all(c.isalnum() or c in "_-" for c in k)
    return k if ok else json.dumps(k, ensure_ascii=False)


def _toml_value(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return json.dumps(v)
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, list):
        return "[" + ", ".join(_toml_value(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{ " + ", ".join(f"{_toml_key(k)} = {_toml_value(x)}" for k, x in v.items()) + " }"
    raise TypeError(f"TOML 로 옮길 수 없는 값: {v!r}")


def write_parameters(tool_toml: Path = TOOL_TOML) -> None:
    """tool.toml 의 `[parameters]` 본문(다음 빈 줄까지)만 다시 쓴다(생성물 — 손으로 고치지 않는다)."""
    lines = tool_toml.read_text(encoding="utf-8").split("\n")
    a = lines.index("[parameters]") + 1
    b = a
    while b < len(lines) and lines[b].strip():
        b += 1
    lines[a:b] = [f"{_toml_key(n)} = {_toml_value(e)}" for n, e in parameters_table().items()]
    tool_toml.write_text("\n".join(lines), encoding="utf-8")


def copies_diff(tool_toml: Path = TOOL_TOML) -> list[str]:
    """errors.py ERRORS·meaning.py MEASURES_MEANING 이 tool.toml 의 기계적 사본인지(빈 목록 = 같음)."""
    text = tool_toml.read_text(encoding="utf-8")
    diffs = []
    if tomllib.loads(text).get("errors", {}) != ERRORS:
        diffs.append("errors.py ERRORS ≠ tool.toml [errors]")
    if from_tool_toml(text) != MEASURES_MEANING:
        diffs.append("meaning.py MEASURES_MEANING ≠ tool.toml [measures] 줄 주석")
    return diffs


def sync_copies(tool_toml: Path = TOOL_TOML) -> None:
    """개발용: tool.toml → errors.py ERRORS·meaning.py MEASURES_MEANING 생성 구간을 다시 쓴다."""
    text = tool_toml.read_text(encoding="utf-8")
    here = Path(__file__).resolve().parent
    errs = tomllib.loads(text).get("errors", {})
    rows = [
        f'    {json.dumps(k)}: {{\n        "class": {json.dumps(v["class"], ensure_ascii=False)},\n'
        f'        "exit": {int(v["exit"])},\n'
        f'        "recovery": {json.dumps(v["recovery"], ensure_ascii=False)},\n    }},'
        for k, v in errs.items()
    ]
    ep = here / "errors.py"
    es = ep.read_text(encoding="utf-8")
    a = es.index("ERRORS: dict[str, dict[str, object]] = {")
    b = es.index("\n}\n", a) + 2
    ep.write_text(
        es[:a] + "ERRORS: dict[str, dict[str, object]] = {\n" + "\n".join(rows) + "\n}" + es[b:],
        encoding="utf-8",
    )
    mp = here / "meaning.py"
    ms = mp.read_text(encoding="utf-8")
    head = ms[: ms.index("MEASURES_MEANING: dict[str, Any] = ")]
    body = json.dumps(from_tool_toml(text), ensure_ascii=False, indent=4)
    mp.write_text(
        head + "MEASURES_MEANING: dict[str, Any] = " + body + "  # GENERATED\n", encoding="utf-8"
    )
