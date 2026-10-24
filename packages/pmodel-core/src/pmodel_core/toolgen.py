# SPDX-License-Identifier: Apache-2.0
"""pydantic 정본 → tool.toml `[parameters]` 생성·일치(spine.md §5.12). spine 은 도구 코드를 import 하지 않고 하위 프로세스로
`params_model.model_json_schema()` 만 받는다. 규칙 = ingest `toolspec.py` 머리말(type·required·enum·default·pattern·min_items·
minimum·nullable·items·fields·keys/values/missing·doc·implemented·adapters·one_of) — 두 생성기가 갈라지면 A08 이 잡는다."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .config import offline_env
from .errors import ConfigError, Problem, ProblemsMixin

_TYPE = {"string": "string", "array": "array", "object": "object", "integer": "int", "boolean": "bool", "number": "float"}
_EXTRA = ("doc", "implemented", "adapters", "one_of")
_PROBE = ("import importlib, json, sys; m, c = sys.argv[1].split(':'); "
          "print(json.dumps(getattr(importlib.import_module(m), c).model_json_schema(), ensure_ascii=False))")


class ToolSpecError(ProblemsMixin, ConfigError):
    """`params_table_mismatch`(2) 또는 스키마를 받지 못함."""


def _resolve(schema: Mapping, node: Mapping) -> Mapping:
    return schema["$defs"][node["$ref"].split("/")[-1]] if "$ref" in node else node


def _ftype(p: Mapping) -> str:
    if "anyOf" in p:
        alts = [a for a in p["anyOf"] if a.get("type") != "null"]
        return _ftype(alts[0]) + ("?" if len(alts) < len(p["anyOf"]) else "")
    if p.get("type") == "array":
        return f"array[{_TYPE[p['items']['type']]}]"
    return _TYPE[p["type"]]


def parameters_table(schema: Mapping) -> dict:
    """model_json_schema() → tool.toml `[parameters]` 표(이름 → 인라인 표)."""
    required = set(schema.get("required", []))
    out: dict[str, dict[str, Any]] = {}
    for name, prop in schema["properties"].items():
        nullable, node = False, prop
        if "anyOf" in prop:
            alts = [a for a in prop["anyOf"] if a.get("type") != "null"]
            nullable, node = len(alts) < len(prop["anyOf"]), alts[0]
        node = _resolve(schema, node)
        e: dict[str, Any] = {"type": _TYPE[node.get("type", "object")]}
        if name in required:
            e["required"] = True
        elif "default" not in prop or prop.get("default") is None:
            e["required"] = False
        if nullable:
            e["nullable"] = True
        for src, dst in (("pattern", "pattern"), ("enum", "enum")):
            if src in node:
                e[dst] = list(node[src]) if src == "enum" else node[src]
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
                e["keys"], e["values"], e["missing"] = list(props), list(next(iter(enums))), next(iter(defaults))
            else:
                e["fields"] = {k: _ftype(p) for k, p in props.items()}
        if "default" in prop and prop["default"] is not None:
            e["default"] = prop["default"]
        for k in _EXTRA:
            if k in prop:
                e[k] = prop[k]
        out[name] = e
    return out


def _tool_doc(tool_dir: Path) -> tuple[Path, dict]:
    p = Path(tool_dir) / "tool.toml"
    try:
        return p, tomllib.loads(p.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise ToolSpecError(Problem("tool_not_found", f"tool.toml 을 읽지 못함 — {e}", str(p), "같은 명령")) from e


def schema_of(root: Path, tool_dir: Path) -> dict:
    """도구 환경의 하위 프로세스로 params_model 의 JSON 스키마를 받는다(spine 프로세스는 도구 코드를 import 하지 않음)."""
    p, doc = _tool_doc(tool_dir)
    model = (doc.get("tool") or {}).get("params_model")
    if not isinstance(model, str) or ":" not in model:
        raise ToolSpecError(Problem("params_table_mismatch", "[tool].params_model(`<모듈>:<클래스>`)이 없음", str(p), "도구 선언"))
    env = offline_env()
    env["PYTHONPATH"] = os.pathsep.join(filter(None, (str(Path(tool_dir).resolve() / "src"), env.get("PYTHONPATH"))))
    r = subprocess.run([sys.executable, "-c", _PROBE, model], cwd=root, env=env, capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise ToolSpecError(Problem("params_table_mismatch", f"{model} 의 스키마를 받지 못함 — {r.stderr.strip()[-400:]}", str(p), "도구 파라미터 모델"))
    return json.loads(r.stdout)


def diff(tool_dir: Path, root: Path) -> list[str]:
    """생성물과 tool.toml `[parameters]` 의 차이(빈 목록 = 같음). 키 순서는 보지 않는다."""
    _, doc = _tool_doc(tool_dir)
    declared, generated = doc.get("parameters") or {}, parameters_table(schema_of(root, tool_dir))
    out = []
    for name in sorted(set(declared) | set(generated)):
        d, g = declared.get(name), generated.get(name)
        out += [f"{name}: {'선언에 없음(생성물에만)' if d is None else '생성물에 없음(선언에만)'}"] if d is None or g is None else [
            f"{name}.{k}: 선언 {d.get(k)!r} ≠ 생성 {g.get(k)!r}" for k in sorted(set(d) | set(g)) if d.get(k) != g.get(k)]
    return out


def _key(k: str) -> str:
    return k if k and k.isascii() and all(c.isalnum() or c in "_-" for c in k) else json.dumps(k, ensure_ascii=False)


def _val(v: Any) -> str:
    """TOML 인라인 값 — 표·목록은 재귀, 그 밖은 JSON 글자(bool·수·문자열이 TOML 과 같음). None 은 TOML 에 없어 거부."""
    if v is None:
        raise TypeError("TOML 로 옮길 수 없는 값: None")
    if isinstance(v, (list, dict)):
        return "{ " + ", ".join(f"{_key(k)} = {_val(x)}" for k, x in v.items()) + " }" if isinstance(v, dict) else "[" + ", ".join(map(_val, v)) + "]"
    return json.dumps(v, ensure_ascii=False)


def write(tool_dir: Path, root: Path) -> None:
    """`[parameters]` 블록 본문(다음 빈 줄까지)만 다시 쓴다 — 블록 밖 주석·순서는 그대로."""
    p, _ = _tool_doc(tool_dir)
    table = parameters_table(schema_of(root, tool_dir))
    lines = p.read_text(encoding="utf-8").split("\n")
    if "[parameters]" not in lines:
        raise ToolSpecError(Problem("params_table_mismatch", "[parameters] 줄이 없음", str(p), "그 줄을 먼저 둠"))
    a = b = lines.index("[parameters]") + 1
    while b < len(lines) and lines[b].strip():
        b += 1
    lines[a:b] = [f"{_key(n)} = {_val(e)}" for n, e in table.items()]
    (tmp := p.with_name(p.name + ".tmp")).write_text("\n".join(lines), encoding="utf-8")
    os.replace(tmp, p)
