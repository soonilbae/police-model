"""tool.toml `[parameters]` 생성기 — RegisterParams.model_json_schema() → tool.toml 의 인라인 표 모양.

정본 선언(tools/ingest/tool.toml, contract-designer)과 **같아야** 한다. 다르면 선언을 고치지 않고 차이를 보고한다
(`python -m pmodel_ingest toolspec --check`). 생성 규칙:
  type: string|array|object|int · required: 기본값이 없으면 true · enum(Literal) · default · pattern ·
  min_items(minLength) · minimum · nullable(Optional) · items(배열 원소형) · fields(중첩 모델의 필드형) ·
  keys/values/missing(Rights 처럼 모든 필드가 같은 Literal 이고 기본값이 있는 중첩 모델) ·
  json_schema_extra 의 doc·implemented·adapters 는 그대로.
"""
from __future__ import annotations

import json
import tomllib
from pathlib import Path
from typing import Any

from .errors import ERRORS
from .meaning import MEASURES_MEANING, from_tool_toml
from .params import ADAPTERS, IMPLEMENTED_ADAPTERS, PRODUCES_QA, PRODUCES_TEXT, RegisterParams

_TYPE = {"string": "string", "array": "array", "object": "object", "integer": "int", "boolean": "bool", "number": "float"}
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
        return f"array[{_TYPE[p['items']['type']]}]"
    return _TYPE[p["type"]]


def parameters_table() -> dict[str, dict[str, Any]]:
    schema = RegisterParams.model_json_schema()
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
    return k if k and all(c.isalnum() or c in "_-" for c in k) and k.isascii() else json.dumps(k, ensure_ascii=False)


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
    """tool.toml 의 `[parameters]` 표 본문(다음 빈 줄까지)을 RegisterParams 에서 다시 쓴다. 다른 절은 건드리지 않는다."""
    text = tool_toml.read_text(encoding="utf-8")
    lines = text.split("\n")
    a = lines.index("[parameters]") + 1
    b = a
    while b < len(lines) and lines[b].strip():
        b += 1
    lines[a:b] = parameters_lines()
    tool_toml.write_text("\n".join(lines), encoding="utf-8")


# ── 도구 안 사본(errors.py · meaning.py · params 의 어댑터 목록)과 tool.toml 의 일치 ──────────────────
def _pkg_file(name: str) -> Path:
    return Path(__file__).resolve().parent / name


def _errors_literal(errs: dict[str, Any]) -> str:
    rows = [f'    {json.dumps(k)}: {{"class": {json.dumps(v["class"], ensure_ascii=False)}, "exit": {int(v["exit"])}, '
            f'"recovery": {json.dumps(v["recovery"], ensure_ascii=False)}}},' for k, v in errs.items()]
    return "ERRORS: dict[str, dict[str, object]] = {\n" + "\n".join(rows) + "\n}"


def copies_diff(tool_toml: Path) -> list[str]:
    """errors.py 의 ERRORS·meaning.py 의 MEASURES_MEANING 이 tool.toml 에서 기계적으로 옮긴 값과 같은지(빈 목록 = 같음)."""
    text = tool_toml.read_text(encoding="utf-8")
    diffs: list[str] = []
    if tomllib.loads(text).get("errors", {}) != ERRORS:
        diffs.append("errors.py ERRORS ≠ tool.toml [errors] — `toolspec --sync-copies`")
    if from_tool_toml(text) != MEASURES_MEANING:
        diffs.append("meaning.py MEASURES_MEANING ≠ tool.toml [measures] 줄 주석 — `toolspec --sync-copies`")
    ad = tomllib.loads(text).get("adapters", {})
    if tuple(ad.get("implemented", [])) != IMPLEMENTED_ADAPTERS:
        diffs.append(f"params.IMPLEMENTED_ADAPTERS {IMPLEMENTED_ADAPTERS} ≠ tool.toml [adapters].implemented {ad.get('implemented')}")
    if set(ad.get("implemented", [])) | set(ad.get("reserved", [])) != set(ADAPTERS):
        diffs.append("params.ADAPTERS ≠ tool.toml [adapters].implemented ∪ reserved")
    for k, mine in (("produces_text", PRODUCES_TEXT), ("produces_qa", PRODUCES_QA)):
        if tuple(ad.get(k, [])) != mine:
            diffs.append(f"params.{k.upper()} ≠ tool.toml [adapters].{k}")
    return diffs


def sync_copies(tool_toml: Path) -> None:
    """tool.toml → errors.py·meaning.py 의 생성 구간을 다시 쓴다(개발용 — 손으로 고치지 않기 위함)."""
    text = tool_toml.read_text(encoding="utf-8")
    ep = _pkg_file("errors.py")
    es = ep.read_text(encoding="utf-8")
    a = es.index("ERRORS: dict[str, dict[str, object]] = {")
    b = es.index("\n}\n", a) + 2
    ep.write_text(es[:a] + _errors_literal(tomllib.loads(text).get("errors", {})) + es[b:], encoding="utf-8")
    mp = _pkg_file("meaning.py")
    ms = mp.read_text(encoding="utf-8")
    head = ms[: ms.index("MEASURES_MEANING: dict[str, Any] = ")]
    body = json.dumps(from_tool_toml(text), ensure_ascii=False, indent=4)
    mp.write_text(head + "MEASURES_MEANING: dict[str, Any] = " + body + "  # GENERATED\n", encoding="utf-8")
