# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 개발 명령의 화면 출력
"""tool.toml `[parameters]` 생성기 + 도구 안 사본(errors.py 의 ERRORS·MEASURE_NAMES)과 tool.toml 의 대조.

`python -m pmodel_hwp2md toolspec --check | --write | --sync-copies`. 생성 규칙은 ingest `pmodel_ingest/toolspec.py` 머리말과 같음
(spine `pmodel_core.toolgen.parameters_table` 과 같아야 함 — 계약 시험 A08 이 둘을 대조). 선언([parameters] 밖)은 고치지 않는다.
"""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path
from typing import Any

from .errors import ERRORS, MEASURE_NAMES, MEASURES_MEANING
from .params import ConvertParams

TOOL_TOML = Path(__file__).resolve().parents[2] / "tool.toml"
_TYPE = {
    "string": "string",
    "array": "array",
    "object": "object",
    "integer": "int",
    "boolean": "bool",
    "number": "float",
}
_EXTRA = ("doc", "implemented", "adapters", "one_of")


def _resolve(schema: dict[str, Any], node: dict[str, Any]) -> dict[str, Any]:
    if "$ref" in node:
        return schema["$defs"][node["$ref"].split("/")[-1]]
    return node


def _ftype(p: dict[str, Any]) -> str:
    if "anyOf" in p:
        alts = [a for a in p["anyOf"] if a.get("type") != "null"]
        return _ftype(alts[0]) + ("?" if len(alts) < len(p["anyOf"]) else "")
    if p.get("type") == "array":
        return f"array[{_TYPE[p['items'].get('type', 'object')]}]"
    return _TYPE[p["type"]]


def parameters_table() -> dict[str, dict[str, Any]]:
    schema = ConvertParams.model_json_schema()
    required = set(schema.get("required", []))
    out: dict[str, dict[str, Any]] = {}
    for name, prop in schema["properties"].items():
        nullable = False
        node = prop
        if "anyOf" in prop:
            alts = [a for a in prop["anyOf"] if a.get("type") != "null"]
            nullable = len(alts) < len(prop["anyOf"])
            node = alts[0]
        node = _resolve(schema, node)
        e: dict[str, Any] = {"type": _TYPE[node.get("type", "object")]}
        if name in required:
            e["required"] = True
        elif "default" not in prop or prop.get("default") is None:
            e["required"] = False
        if nullable:
            e["nullable"] = True
        if "pattern" in node:
            e["pattern"] = node["pattern"]
        if "enum" in node:
            e["enum"] = list(node["enum"])
        if node.get("type") == "array":
            items = _resolve(schema, node["items"])
            e["items"] = _TYPE[items.get("type", "object")]
            if items.get("type") == "object" and "properties" in items:
                e["fields"] = {k: _ftype(p) for k, p in items["properties"].items()}
            if "minItems" in node:
                e["min_items"] = node["minItems"]
        if "minimum" in node:
            e["minimum"] = node["minimum"]
        if node.get("type") == "object" and "properties" in node:
            props = node["properties"]
            enums = {tuple(p.get("enum", [])) for p in props.values()}
            defaults = {p.get("default") for p in props.values()}
            if len(enums) == 1 and () not in enums and len(defaults) == 1 and None not in defaults:
                e["keys"] = list(props)
                e["values"] = list(next(iter(enums)))
                e["missing"] = next(iter(defaults))
            else:
                e["fields"] = {k: _ftype(p) for k, p in props.items()}
        if "default" in prop and prop["default"] is not None:
            e["default"] = prop["default"]
        for k in _EXTRA:
            if k in prop:
                e[k] = prop[k]
        out[name] = e
    return out


def compare(tool_toml: Path) -> list[str]:
    """생성물과 정본 선언의 차이(빈 목록 = 같음). 키 순서는 보지 않는다."""
    declared = tomllib.loads(tool_toml.read_text(encoding="utf-8")).get("parameters", {})
    generated = parameters_table()
    diffs: list[str] = []
    for name in sorted(set(declared) | set(generated)):
        d, g = declared.get(name), generated.get(name)
        if d is None:
            diffs.append(f"{name}: 선언에 없음(생성물에만)")
            continue
        if g is None:
            diffs.append(f"{name}: 생성물에 없음(선언에만)")
            continue
        for k in sorted(set(d) | set(g)):
            if d.get(k) != g.get(k):
                diffs.append(f"{name}.{k}: 선언 {d.get(k)!r} ≠ 생성 {g.get(k)!r}")
    return diffs


# ── [parameters] 쓰기(생성물 — 손으로 고치지 않는다) ─────────────────────────
def _toml_key(k: str) -> str:
    return (
        k
        if k and all(c.isalnum() or c in "_-" for c in k) and k.isascii()
        else json.dumps(k, ensure_ascii=False)
    )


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


def parameters_lines() -> list[str]:
    return [f"{_toml_key(name)} = {_toml_value(e)}" for name, e in parameters_table().items()]


def write_parameters(tool_toml: Path) -> None:
    """tool.toml 의 `[parameters]` 표 본문(다음 빈 줄까지)을 ConvertParams 에서 다시 쓴다. 다른 절은 건드리지 않는다."""
    text = tool_toml.read_text(encoding="utf-8")
    lines = text.split("\n")
    a = lines.index("[parameters]") + 1
    b = a
    while b < len(lines) and lines[b].strip():
        b += 1
    lines[a:b] = parameters_lines()
    tool_toml.write_text("\n".join(lines), encoding="utf-8")


# ── 도구 안 사본 ↔ tool.toml ────────────────────────────────────────────
def _errors_literal(errs: dict[str, Any]) -> str:
    rows = [
        f'    {json.dumps(k)}: {{"class": {json.dumps(v["class"], ensure_ascii=False)}, "exit": {int(v["exit"])}, '
        f'"recovery": {json.dumps(v["recovery"], ensure_ascii=False)}}},'
        for k, v in errs.items()
    ]
    return "ERRORS: dict[str, dict[str, object]] = {\n" + "\n".join(rows) + "\n}"


def measures_meaning(text: str) -> dict[str, str]:
    """tool.toml `[measures]` names 의 줄 주석 → {이름: 뜻}(기계적 사본 — logs/measures_meaning.json)."""
    out: dict[str, str] = {}
    inside = False
    for ln in text.split("\n"):
        if ln.strip() == "[measures]":
            inside = True
            continue
        if inside and ln.startswith("["):
            break
        if inside:
            m = re.match(r'^\s*"([^"]+)",\s*(?:#\s*(.*))?$', ln)
            if m:
                out[m.group(1)] = (m.group(2) or "").strip()
    return out


def _meaning_literal(d: dict[str, str]) -> str:
    return (
        "MEASURES_MEANING: dict[str, str] = "
        + json.dumps(d, ensure_ascii=False, indent=4)
        + "  # GENERATED"
    )


def _measures_literal(names: list[str]) -> str:
    return (
        "MEASURE_NAMES: tuple[str, ...] = (\n"
        + "".join(f"    {json.dumps(n)},\n" for n in names)
        + ")"
    )


def copies_diff(tool_toml: Path = TOOL_TOML) -> list[str]:
    doc = tomllib.loads(tool_toml.read_text(encoding="utf-8"))
    diffs: list[str] = []
    if doc.get("errors", {}) != ERRORS:
        diffs.append("errors.py ERRORS ≠ tool.toml [errors] — `toolspec --sync-copies`")
    if tuple(doc.get("measures", {}).get("names", [])) != MEASURE_NAMES:
        diffs.append(
            "errors.py MEASURE_NAMES ≠ tool.toml [measures].names — `toolspec --sync-copies`"
        )
    if measures_meaning(tool_toml.read_text(encoding="utf-8")) != MEASURES_MEANING:
        diffs.append(
            "errors.py MEASURES_MEANING ≠ tool.toml [measures] 줄 주석 — `toolspec --sync-copies`"
        )
    if doc.get("tool", {}).get("contract_version") is None:
        diffs.append("tool.toml [tool].contract_version 없음")
    return diffs


def sync_copies(tool_toml: Path = TOOL_TOML) -> None:
    doc = tomllib.loads(tool_toml.read_text(encoding="utf-8"))
    ep = Path(__file__).resolve().parent / "errors.py"
    es = ep.read_text(encoding="utf-8")
    a = es.index("ERRORS: dict[str, dict[str, object]] = {")
    b = es.index("\n}\n", a) + 2
    es = es[:a] + _errors_literal(doc.get("errors", {})) + es[b:]
    a = es.index("MEASURE_NAMES: tuple[str, ...] = (")
    b = es.index("\n)\n", a) + 2
    es = es[:a] + _measures_literal(list(doc.get("measures", {}).get("names", []))) + es[b:]
    a = es.index("MEASURES_MEANING: dict[str, str] = ")
    b = es.index("  # GENERATED", a) + len("  # GENERATED")
    es = es[:a] + _meaning_literal(measures_meaning(tool_toml.read_text(encoding="utf-8"))) + es[b:]
    ep.write_text(es, encoding="utf-8")


def main(args: list[str]) -> int:
    mode = args[0] if args else "--check"
    if mode == "--write":
        write_parameters(TOOL_TOML)
        print("tool.toml [parameters] 를 ConvertParams 에서 다시 썼다")
        return 0
    if mode == "--sync-copies":
        sync_copies(TOOL_TOML)
        print("errors.py 의 ERRORS·MEASURE_NAMES 를 tool.toml 에서 다시 썼다")
        return 0
    diffs = compare(TOOL_TOML) + copies_diff(TOOL_TOML)
    for d in diffs:
        print(d)
    print("toolspec: 일치" if not diffs else f"toolspec: 차이 {len(diffs)}건")
    return 0 if not diffs else 2
