# SPDX-License-Identifier: Apache-2.0
"""tool.toml `[parameters]` 생성기와 도구 안 사본(errors.py·meaning.py) 대조 — 개발 명령 `toolspec`.

생성 규칙은 spine `pmodel_core.toolgen.parameters_table` 과 ingest `toolspec.py` 머리말과 같다(두 생성기가 갈라지면 계약
시험이 잡음): type·required(기본값이 없으면 true)·nullable·pattern·enum·items·fields·min_items·minimum·default·
json_schema_extra 의 doc·implemented·adapters·one_of.
"""

from __future__ import annotations

import json
import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from . import configreads as CR  # noqa: N812 — 모듈 한 글자 별칭
from . import nearcopy as NC  # noqa: N812
from . import rsnshare as RSN  # noqa: N812
from .errors import ERRORS
from .meaning import MEASURES_MEANING, from_tool_toml
from .params import MixToolParams

PARAMS_MODEL = MixToolParams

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


def _resolve(schema: Mapping[str, Any], node: Mapping[str, Any]) -> Mapping[str, Any]:
    return schema["$defs"][node["$ref"].split("/")[-1]] if "$ref" in node else node


def _ftype(p: Mapping[str, Any]) -> str:
    if "anyOf" in p:
        alts = [a for a in p["anyOf"] if a.get("type") != "null"]
        return _ftype(alts[0]) + ("?" if len(alts) < len(p["anyOf"]) else "")
    if p.get("type") == "array":
        return f"array[{_TYPE[p['items']['type']]}]"
    return _TYPE[p["type"]]


def parameters_table() -> dict[str, dict[str, Any]]:
    schema = PARAMS_MODEL.model_json_schema()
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
        if "exclusiveMinimum" in node:
            e["exclusive_minimum"] = node["exclusiveMinimum"]
        if node.get("type") == "object" and "properties" in node:
            props = node["properties"]
            enums = {tuple(p.get("enum", [])) for p in props.values()}
            defaults = {p.get("default") for p in props.values()}
            if len(enums) == 1 and () not in enums and len(defaults) == 1 and None not in defaults:
                e["keys"], e["values"], e["missing"] = (
                    list(props),
                    list(next(iter(enums))),
                    next(iter(defaults)),
                )
            else:
                e["fields"] = {k: _ftype(p) for k, p in props.items()}
        if "default" in prop and prop["default"] is not None:
            e["default"] = prop["default"]
        for k in _EXTRA:
            if k in prop:
                e[k] = prop[k]
        out[name] = e
    return out


def compare(tool_toml: Path = TOOL_TOML) -> list[str]:
    declared = tomllib.loads(tool_toml.read_text(encoding="utf-8")).get("parameters", {})
    generated = parameters_table()
    diffs: list[str] = []
    for name in sorted(set(declared) | set(generated)):
        d, g = declared.get(name), generated.get(name)
        if d is None or g is None:
            diffs.append(
                f"{name}: {'선언에 없음(생성물에만)' if d is None else '생성물에 없음(선언에만)'}"
            )
            continue
        diffs += [
            f"{name}.{k}: 선언 {d.get(k)!r} ≠ 생성 {g.get(k)!r}"
            for k in sorted(set(d) | set(g))
            if d.get(k) != g.get(k)
        ]
    return diffs


def _toml_key(k: str) -> str:
    return (
        k
        if k and k.isascii() and all(c.isalnum() or c in "_-" for c in k)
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


def write_parameters(tool_toml: Path = TOOL_TOML) -> None:
    """`[parameters]` 표 본문(다음 빈 줄까지)을 모델에서 다시 쓴다. 다른 절은 건드리지 않는다."""
    lines = tool_toml.read_text(encoding="utf-8").split("\n")
    a = lines.index("[parameters]") + 1
    b = a
    while b < len(lines) and lines[b].strip():
        b += 1
    lines[a:b] = [f"{_toml_key(n)} = {_toml_value(e)}" for n, e in parameters_table().items()]
    tool_toml.write_text("\n".join(lines), encoding="utf-8")


def copies_diff(tool_toml: Path = TOOL_TOML) -> list[str]:
    text = tool_toml.read_text(encoding="utf-8")
    diffs = []
    if tomllib.loads(text).get("errors", {}) != ERRORS:
        diffs.append("errors.py ERRORS ≠ tool.toml [errors] — `toolspec --sync-copies`")
    if from_tool_toml(text) != MEASURES_MEANING:
        diffs.append(
            "meaning.py MEASURES_MEANING ≠ tool.toml [measures] 줄 주석 — `toolspec --sync-copies`"
        )
    doc = tomllib.loads(text)
    if doc.get("config_reads", {}) != CR.CONFIG_READS:
        diffs.append(
            "configreads.py CONFIG_READS ≠ tool.toml [config_reads] — `toolspec --sync-copies`"
        )
    diffs += config_reads_problems(doc)
    diffs += RSN.copies_diff()  # 판 15 §52.1 ②③ — srw-split-1·rsn-1·answer-line-1 공용 사본
    diffs += NC.copies_diff()  # 판 15 §54.1 — pbench gen.near_human 등 근접 판정 공용 사본(ndb-1)
    return diffs


def config_reads_problems(doc: Mapping[str, Any]) -> list[str]:
    """[config_reads] 의 모양(§19.3 ①·③ ②): 처분 하나씩·소유 접두 안·read 의 명령이 [tool].commands 또는 planned_commands 안,
    구현된 명령의 read 파라미터가 [parameters] 에 있고 보기 파라미터 여덟이 [parameters]·cache_ignore 에 있음."""
    tbl = doc.get("config_reads") or {}
    if not tbl:
        return ["[config_reads] 가 없음"]
    probs = [f"[config_reads] {x}" for x in CR.table_problems(tbl)]
    cmds = set(doc["tool"]["commands"])
    planned = set(tbl.get("planned_commands") or [])
    params = set(doc.get("parameters") or {})
    for key, disp in tbl["leaves"].items():
        for cmd, pname in CR.reads_of(disp) if "read" in disp else []:
            if cmd not in cmds | planned:
                probs.append(
                    f"[config_reads] {key}: read 명령 {cmd} 이 [tool].commands·planned_commands 에 없음"
                )
            elif cmd in cmds and pname not in params:
                probs.append(f"[config_reads] {key}: read 파라미터 {pname} 이 [parameters] 에 없음")
    if planned & cmds:
        probs.append(
            f"[config_reads] planned_commands {sorted(planned & cmds)} 는 이미 [tool].commands 에 있음"
        )
    for v in tbl.get("views") or {}:
        if v not in params or v not in doc["tool"].get("cache_ignore", []):
            probs.append(f"[config_reads] 보기 파라미터 {v} 가 [parameters]·cache_ignore 에 없음")
    return probs


def sync_copies(tool_toml: Path = TOOL_TOML) -> None:
    text = tool_toml.read_text(encoding="utf-8")
    here = Path(__file__).resolve().parent
    ep = here / "errors.py"
    es = ep.read_text(encoding="utf-8")
    a = es.index("ERRORS: dict[str, dict[str, object]] = {")
    b = es.index("\n}\n", a) + 2
    rows = [
        f'    {json.dumps(k)}: {{\n        "class": {json.dumps(v["class"])},\n        "exit": {int(v["exit"])},\n'
        f'        "recovery": {json.dumps(v["recovery"], ensure_ascii=False)},\n    }},'
        for k, v in tomllib.loads(text).get("errors", {}).items()
    ]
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
    cp = here / "configreads.py"
    cs = cp.read_text(encoding="utf-8")
    head = cs[: cs.index("CONFIG_READS: dict[str, Any] = ")]
    body = json.dumps(tomllib.loads(text).get("config_reads", {}), ensure_ascii=False, indent=4)
    cp.write_text(
        head + "CONFIG_READS: dict[str, Any] = " + body + "  # GENERATED\n", encoding="utf-8"
    )
    RSN.sync_copies()
    NC.sync_copies()
