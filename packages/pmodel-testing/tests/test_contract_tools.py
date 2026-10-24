# SPDX-License-Identifier: Apache-2.0
"""tool.toml 계약(설계 §6.2·§6.6, D2-0031·0042·0048): 모양, 타입 존재, postcheck ⊇ 경계 검사,
[parameters] ↔ pydantic Params 일치, smoke 예산."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest
from pmodel_testing import repo, toolspec

ROOT = repo.find_root(Path(__file__))
TOOLS = repo.tool_dirs(ROOT)
SMOKE_BUDGET_SECONDS = 600  # 13개 도구 smoke 합 ≤ 10분(설계 §6.2 [smoke] 주석)


def test_some_tool_declared():
    assert TOOLS, "tools/*/tool.toml 이 하나도 없다"


@pytest.mark.parametrize("td", TOOLS, ids=lambda p: p.name)
def test_tool_toml_shape(td, registry):
    doc = repo.load_toml(td / "tool.toml")
    probs = toolspec.validate_tool_toml(doc, td, registry, ROOT)
    assert not probs, "\n".join(probs)


@pytest.mark.parametrize("td", TOOLS, ids=lambda p: p.name)
def test_postcheck_covers_type_boundary_checks(td, registry):
    doc = repo.load_toml(td / "tool.toml")
    probs = toolspec.postcheck_coverage(doc, registry, td.name)
    assert not probs, "\n".join(probs)


@pytest.mark.parametrize("td", TOOLS, ids=lambda p: p.name)
def test_tool_version_matches_pyproject(td):
    doc = repo.load_toml(td / "tool.toml")
    pp = repo.load_toml(td / "pyproject.toml")
    assert doc["tool"]["version"] == pp["project"]["version"], (
        "tool.toml [tool].version ≠ pyproject version"
    )


def test_smoke_budget_sum():
    total = sum(
        repo.load_toml(td / "tool.toml").get("smoke", {}).get("max_seconds", 0) for td in TOOLS
    )
    assert total <= SMOKE_BUDGET_SECONDS, f"smoke max_seconds 합 {total}s > {SMOKE_BUDGET_SECONDS}s"


# ── [parameters] ↔ Params(pydantic) ─────────────────────────────────────────────


def _import_ref(td: Path, ref: str):
    src = td / "src"
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))
    mod, attr = ref.split(":")
    return getattr(importlib.import_module(mod), attr)


def _resolve(schema: dict, prop: dict) -> dict:
    """$ref·anyOf(null 허용)를 풀어 실제 형식 스키마를 돌려준다."""
    if "$ref" in prop:
        name = prop["$ref"].split("/")[-1]
        return _resolve(schema, schema.get("$defs", {}).get(name, {}))
    if "anyOf" in prop:
        non_null = [p for p in prop["anyOf"] if p.get("type") != "null"]
        if len(non_null) == 1:
            out = dict(_resolve(schema, non_null[0]))
            out["nullable"] = True
            return out
    return prop


@pytest.mark.parametrize("td", TOOLS, ids=lambda p: p.name)
def test_parameters_match_params_model(td):
    """설계 §6.6: tool.toml [parameters] 는 Params.model_json_schema() 에서 생성 — 이름·필수·기본값·enum 이 같아야 한다."""
    doc = repo.load_toml(td / "tool.toml")
    ref = doc["tool"]["params_model"]
    model = _import_ref(
        td, ref
    )  # 없으면 ImportError/AttributeError 로 실패 — 구현 전에는 실패가 정상
    cfg = getattr(model, "model_config", {})
    assert cfg.get("extra") == "forbid", f"{ref}: extra='forbid' 아님(§6.6)"
    assert cfg.get("frozen") is True, f"{ref}: frozen=True 아님(§6.6)"
    schema = model.model_json_schema()
    props = schema.get("properties", {})
    required = set(schema.get("required", []))
    declared = doc.get("parameters", {})
    probs = []
    if set(props) != set(declared):
        probs.append(
            f"이름 불일치: 모델에만 {sorted(set(props) - set(declared))}, tool.toml 에만 {sorted(set(declared) - set(props))}"
        )
    for name, spec in declared.items():
        if name not in props:
            continue
        p = _resolve(schema, props[name])
        if bool(spec.get("required", False)) != (name in required):
            probs.append(
                f"{name}: required tool.toml={spec.get('required', False)} 모델={name in required}"
            )
        if "default" in spec and props[name].get("default", p.get("default")) != spec["default"]:
            probs.append(
                f"{name}: default tool.toml={spec['default']!r} 모델={props[name].get('default')!r}"
            )
        if "enum" in spec and sorted(p.get("enum", [])) != sorted(spec["enum"]):
            probs.append(f"{name}: enum tool.toml={spec['enum']} 모델={p.get('enum')}")
    # 중첩 모델도 forbid(§6.6): $defs 의 객체 스키마에 additionalProperties=false
    for dname, d in schema.get("$defs", {}).items():
        if d.get("type") == "object" and d.get("additionalProperties") is not False:
            probs.append(f"중첩 모델 {dname}: extra='forbid' 아님")
    assert not probs, "\n".join(probs)


@pytest.mark.parametrize("td", TOOLS, ids=lambda p: p.name)
def test_declared_entrypoints_importable(td):
    """entry·precheck·postcheck·params_model 문자열이 실제로 import 된다(설치 안 된 도구도 pmodel next 가 보여야 함, §6.2)."""
    doc = repo.load_toml(td / "tool.toml")
    probs = []
    for k in ("entry", "precheck", "postcheck", "params_model"):
        try:
            obj = _import_ref(td, doc["tool"][k])
            if k != "params_model" and not callable(obj):
                probs.append(f"{k}={doc['tool'][k]}: 호출할 수 없음")
        except Exception as e:  # noqa: BLE001 — 무엇이 빠졌는지 그대로 보고
            probs.append(f"{k}={doc['tool'][k]}: {type(e).__name__}: {e}")
    assert not probs, "\n".join(probs)


@pytest.mark.parametrize("td", TOOLS, ids=lambda p: p.name)
def test_parameters_equal_generated_table(td):
    """설계 §6.2·§6.6: [parameters] 는 Params 에서 **생성**한 것과 같아야 한다.
    도구가 생성기 `pmodel_<도구>.toolspec:parameters_table()` 를 두면 그 결과와 선언을 통째로 비교한다."""
    doc = repo.load_toml(td / "tool.toml")
    pkg = doc["tool"]["params_model"].split(".")[0]
    try:
        gen = _import_ref(td, f"{pkg}.toolspec:parameters_table")
    except (ImportError, AttributeError) as e:
        pytest.fail(f"생성기 {pkg}.toolspec:parameters_table 없음: {e}")
    got = gen()
    want = doc.get("parameters", {})
    diffs = []
    for k in sorted(set(got) | set(want)):
        if got.get(k) != want.get(k):
            diffs.append(f"{k}:\n    생성  {got.get(k)!r}\n    선언  {want.get(k)!r}")
    assert not diffs, "생성물 ≠ 선언:\n" + "\n".join(diffs)


@pytest.mark.parametrize("td", TOOLS, ids=lambda p: p.name)
def test_contract_version_matches_code_constant(td):
    """tool.toml [tool].contract_version == 구현 상수 CONTRACT_VERSION(derivation_key 에 들어가는 값이 선언과 같아야 캐시 무효화가 맞음)."""
    want = repo.load_toml(td / "tool.toml")["tool"]["contract_version"]
    found = toolspec.code_contract_versions(td / "src")
    assert found, f"{td.name}: src 에 CONTRACT_VERSION 상수가 없다(선언 {want} 와 대조 불가)"
    bad = [f"{f}:{ln} = {v!r}" for f, ln, v in found if v != want]
    assert not bad, f"tool.toml contract_version = {want} 인데 구현 상수가 다름: {bad}"
