# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·M·K·T·U·H·N·C·P)
"""tool.toml `[parameters]` 생성기와 사본 대조 — params_model.model_json_schema() → 인라인 표.

생성 규칙은 spine 생성기(packages/pmodel-core/src/pmodel_core/toolgen.py `parameters_table`)·ingest toolspec 머리말과 같다
(두 생성기가 갈라지면 spine 의 params_table_mismatch 가 잡음). 도구는 spine 을 import 하지 않으므로 같은 알고리즘의 사본을 둔다.
"""

from __future__ import annotations

import json
import tomllib
from pathlib import Path
from typing import Any

from . import params as P
from .errors import ERRORS
from .meaning import MEASURES_MEANING, from_tool_toml

MODEL = P.PARAMS_MODEL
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
    return schema["$defs"][node["$ref"].split("/")[-1]] if "$ref" in node else node


def _ftype(p: dict[str, Any], schema: dict[str, Any] | None = None) -> Any:
    """칸 하나의 꼴 글자 — 중첩 객체(등록부 항목 rewriter_entry 의 thinking·dims·tokenizer)는 칸 표, null 허용 객체는
    {nullable, fields}(ckpt toolspec 과 같은 꼴 — 감사 QW2 로 항목 하나를 받게 되며 필요해짐)."""
    while "$ref" in p and schema is not None:
        p = _resolve(schema, p)
    if "anyOf" in p:
        alts = [a for a in p["anyOf"] if a.get("type") != "null"]
        inner = _ftype(alts[0], schema)
        if len(alts) == len(p["anyOf"]):
            return inner
        return {"nullable": True, "fields": inner} if isinstance(inner, dict) else inner + "?"
    if p.get("type") == "object" and "properties" in p:
        return {k: _ftype(x, schema) for k, x in p["properties"].items()}
    if "const" in p:
        return f"enum({p['const']})"
    if "enum" in p:
        return "enum(" + "|".join(str(x) for x in p["enum"]) + ")"
    if p.get("type") == "array":
        return f"array[{_TYPE[p['items']['type']]}]"
    return _TYPE[p["type"]]


def parameters_table() -> dict[str, dict[str, Any]]:
    schema = MODEL.model_json_schema()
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
                e["fields"] = {k: _ftype(p, schema) for k, p in items["properties"].items()}
            if "minItems" in node:
                e["min_items"] = node["minItems"]
        if "minimum" in node:
            e["minimum"] = node["minimum"]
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
                e["fields"] = {k: _ftype(p, schema) for k, p in props.items()}
        if "default" in prop and prop["default"] is not None:
            e["default"] = prop["default"]
        for k in _EXTRA:
            if k in prop:
                e[k] = prop[k]
        out[name] = e
    return out


def _toml_key(k: str) -> str:
    return (
        k
        if k and all(c.isalnum() or c in "_-" for c in k) and k.isascii()
        else json.dumps(k, ensure_ascii=False)
    )


def _toml_value(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int | float):
        return json.dumps(v)
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, list):
        return "[" + ", ".join(_toml_value(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{ " + ", ".join(f"{_toml_key(k)} = {_toml_value(x)}" for k, x in v.items()) + " }"
    raise TypeError(f"TOML 로 옮길 수 없는 값: {v!r}")


def compare(tool_toml: Path = TOOL_TOML) -> list[str]:
    declared = tomllib.loads(tool_toml.read_text(encoding="utf-8")).get("parameters", {})
    got = parameters_table()
    return [
        f"{k}: 선언 {declared.get(k)!r} ≠ 생성 {got.get(k)!r}"
        for k in sorted(set(declared) | set(got))
        if declared.get(k) != got.get(k)
    ]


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
    from . import _ndb  # noqa: PLC0415 — ndb-1 공용 사본(mix 원본과 바이트 같음 — respgen.md §35.13 ③)

    diffs += _ndb.copies_diff()
    return diffs


def sync_copies(tool_toml: Path = TOOL_TOML) -> None:
    from . import _ndb  # noqa: PLC0415

    _ndb.sync_copies()  # 바이트만 옮김 — 고정 지문 _ndb.COPY_FILES 는 손으로(바뀌었으면 copies_diff 가 계속 알림)
    text = tool_toml.read_text(encoding="utf-8")
    here = Path(__file__).resolve().parent
    ep = here / "errors.py"
    es = ep.read_text(encoding="utf-8")
    a = es.index("ERRORS: dict[str, dict[str, object]] = {")
    b = es.index("\n}\n", a) + 2
    rows = [
        f"    {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)},"
        for k, v in tomllib.loads(text).get("errors", {}).items()
    ]
    ep.write_text(
        es[:a] + "ERRORS: dict[str, dict[str, object]] = {\n" + "\n".join(rows) + "\n}\n" + es[b:],
        encoding="utf-8",
    )
    mp = here / "meaning.py"
    ms = mp.read_text(encoding="utf-8")
    head = ms[: ms.index("MEASURES_MEANING: dict[str, Any] = ")]
    body = json.dumps(from_tool_toml(text), ensure_ascii=False, indent=4)
    mp.write_text(
        head + "MEASURES_MEANING: dict[str, Any] = " + body + "  # GENERATED\n", encoding="utf-8"
    )
    # 생성물도 저장소 ruff format 규칙을 지킴(감사 I6) — 개발 명령이라 ruff 가 있는 개발 환경에서만 돎
    import subprocess  # noqa: PLC0415
    import sys  # noqa: PLC0415

    r = subprocess.run(
        [sys.executable, "-m", "ruff", "format", str(ep), str(mp)],
        capture_output=True,
        text=True,
        check=False,
    )
    if r.returncode != 0:
        msg = (
            f"경고: ruff format 을 돌리지 못함 — 손으로 `ruff format {ep} {mp}`: {r.stderr.strip()}"
        )
        print(msg)  # noqa: T201 — 개발 명령의 출력


def main(args: list[str]) -> int:
    """개발 명령 `toolspec [--check|--write|--sync-copies]`."""
    if "--write" in args:
        write_parameters()
    if "--sync-copies" in args:
        sync_copies()
    diffs = compare() + copies_diff()
    for d in diffs:
        print(d)  # noqa: T201 — 개발 명령의 출력
    return 1 if diffs else 0
