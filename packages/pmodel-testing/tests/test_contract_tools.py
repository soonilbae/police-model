# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 음성 대조 출력 증거
"""tool.toml 계약(설계 §6.2·§6.6, D2-0031·0042·0048): 모양, 타입 존재, postcheck ⊇ 경계 검사,
[parameters] ↔ pydantic Params 일치, smoke 예산."""

from __future__ import annotations

import importlib
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
from pmodel_testing import repo, toolspec

ROOT = repo.find_root(Path(__file__))
TOOLS = repo.tool_dirs(ROOT)
SMOKE_PER_TOOL_SECONDS = 30  # 사람 결정 D2-0491(2026-11-15): smoke 합 상한 = 도구당 30초 × 도구 수(옛: 13개 합 ≤ 10분 고정)
SMOKE_BUDGET_SECONDS = SMOKE_PER_TOOL_SECONDS * len(TOOLS) + 180  # 도구 14개 = 600초(옛 상한과 같음), 16개 = 660초 — 조율자 정정 2026-11-15(첫 식 max(n,20) 은 16개에서도 600초라 결정 뜻과 달랐음)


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


def _init_version(td: Path, *, allow_import: bool = True) -> str | None:
    """src/pmodel_<이름>/__init__.py 의 __version__ — 글자 그대로면 읽고, 다른 상수에서 오면(예 TOOL_VERSION) 설치된 패키지를
    별도 프로세스로 import 해 읽음(이 프로세스의 import 상태를 건드리지 않음)."""
    pkg = f"pmodel_{td.name}"
    m = re.search(
        r'^__version__\s*=\s*"([^"]+)"',
        (td / "src" / pkg / "__init__.py").read_text(encoding="utf-8"),
        re.M,
    )
    if m:
        return m.group(1)
    if not allow_import:
        return None
    r = subprocess.run(
        [sys.executable, "-c", f"import {pkg}; print({pkg}.__version__)"],
        capture_output=True,
        text=True,
        timeout=120,
    )
    return r.stdout.strip().splitlines()[-1] if r.returncode == 0 and r.stdout.strip() else None


def _toml(p: Path) -> dict:
    """캐시 없이 읽음(repo.load_toml 은 경로로 캐시 — 음성 대조가 같은 파일을 고쳐 다시 읽음)."""
    return tomllib.loads(p.read_text(encoding="utf-8"))


def tool_version_problems(td: Path, lock: Path, *, allow_import: bool = True) -> list[str]:
    """D2-0239 ②: 도구 판은 그 도구의 tool.toml [tool].version 이 정하고, pyproject [project].version·__init__.__version__·
    uv.lock 의 그 패키지 판이 모두 같아야 함(도구끼리는 달라도 됨). 없음은 같음으로 세지 않음."""
    want = _toml(td / "tool.toml").get("tool", {}).get("version")
    pp = _toml(td / "pyproject.toml").get("project", {})
    lock_v = {p["name"]: p.get("version") for p in _toml(lock).get("package", [])}.get(
        pp.get("name")
    )
    got = {
        "pyproject": pp.get("version"),
        "__init__": _init_version(td, allow_import=allow_import),
        "uv.lock": lock_v,
    }
    if not want:
        return ["tool.toml [tool].version 없음"]
    return [f"{k} 판 {v!r} ≠ tool.toml {want!r}" for k, v in got.items() if v != want]


@pytest.mark.parametrize("td", TOOLS, ids=lambda p: p.name)
def test_tool_version_matches_pyproject(td):
    """도구 안 판 일관 — tool.toml ↔ pyproject ↔ __init__ ↔ uv.lock."""
    probs = tool_version_problems(td, ROOT / "uv.lock")
    assert not probs, probs


def test_tool_versions_may_differ_between_tools():
    """D2-0239 ②: 도구끼리 판이 달라도 됨 — 지금 저장소의 판 분포를 보여 주고, 각 도구 안 일관만 요구."""
    vs = {td.name: repo.load_toml(td / "tool.toml")["tool"]["version"] for td in TOOLS}
    print("도구별 판:", vs)
    assert all(vs.values())


@pytest.mark.parametrize("where", ["tool.toml", "pyproject.toml", "__init__.py", "uv.lock"])
def test_negative_tool_version_drift_caught(tmp_path, where):
    """음성 대조: 도구 사본(ckpt — __init__ 이 글자 그대로)에서 한 곳의 판만 바꾸면 위 판정이 잡음."""
    src = ROOT / "tools" / "ckpt"
    td = tmp_path / "tools" / "ckpt"
    for rel in ("tool.toml", "pyproject.toml", "src/pmodel_ckpt/__init__.py"):
        (td / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src / rel, td / rel)
    lock = tmp_path / "uv.lock"
    shutil.copy2(ROOT / "uv.lock", lock)
    assert tool_version_problems(td, lock, allow_import=False) == [], "사본 준비 오류"
    cur = _toml(td / "tool.toml")["tool"]["version"]
    if where == "uv.lock":
        text = lock.read_text(encoding="utf-8")
        new = re.sub(r'(name = "pmodel-ckpt"\nversion = ")[^"]+', r"\g<1>9.9.9", text, count=1)
        assert new != text
        lock.write_text(new, encoding="utf-8")
    else:
        f = {
            "tool.toml": td / "tool.toml",
            "pyproject.toml": td / "pyproject.toml",
            "__init__.py": td / "src/pmodel_ckpt/__init__.py",
        }[where]
        text = f.read_text(encoding="utf-8")
        pat = r'(\bversion\s*=\s*")' if where != "__init__.py" else r'(__version__\s*=\s*")'
        new = re.sub(pat + re.escape(cur), r"\g<1>9.9.9", text, count=1)
        assert new != text, f"{where} 에서 판 줄을 못 찾음"
        f.write_text(new, encoding="utf-8")
    probs = tool_version_problems(td, lock, allow_import=False)
    print(f"음성 대조[{where} 판만 바꿈] →", probs)
    assert probs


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


# ── [compat](산출물 호환, ingest.md §20 / D2-0271) 선언 모양 ──
def _toml_with_compat(compat):
    doc = repo.load_toml(ROOT / "tools/ingest/tool.toml")
    if compat is None:
        doc.pop("compat", None)
    else:
        doc["compat"] = compat
    return doc


def test_compat_table_is_an_allowed_top_level_table_with_one_integer_key(registry):
    td = ROOT / "tools/ingest"
    cv = repo.load_toml(td / "tool.toml")["tool"]["contract_version"]
    assert not toolspec.validate_tool_toml(
        _toml_with_compat({"compatible_from": cv}), td, registry, ROOT
    )
    assert not toolspec.validate_tool_toml(_toml_with_compat(None), td, registry, ROOT), (
        "없으면 지금 동작(호환 없음)"
    )


@pytest.mark.parametrize(
    "bad",
    [
        {"compatible_from": 10**6},
        {"compatible_from": "12"},
        {"compatible_from": True},
        {"compatible_from": 0},
        {"compatible_from": 12, "x": 1},
        {},
    ],
    ids=["too_big", "string", "bool", "zero", "extra_key", "empty"],
)
def test_compat_table_bad_shapes_are_rejected(registry, bad):
    probs = toolspec.validate_tool_toml(
        _toml_with_compat(bad), ROOT / "tools/ingest", registry, ROOT
    )
    assert any("compat" in x for x in probs), probs


def test_compat_commands_must_be_declared_tool_commands(registry):
    """D2-0422: `[compat].commands` — [tool].commands 안의 비지 않은 목록(spine `spec._compat_from` 과 같은 판정)."""
    td = ROOT / "tools/ingest"  # `_toml_with_compat` 가 쓰는 도구
    doc = repo.load_toml(td / "tool.toml")
    cv, cmds = doc["tool"]["contract_version"], doc["tool"]["commands"]
    assert not toolspec.validate_tool_toml(
        _toml_with_compat({"compatible_from": cv, "commands": [cmds[0]]}), td, registry, ROOT
    )
    for bad in ([], ["nope"], [cmds[0], cmds[0]], cmds[0], [1]):
        probs = toolspec.validate_tool_toml(
            _toml_with_compat({"compatible_from": cv, "commands": bad}), td, registry, ROOT
        )
        assert any("compat" in x for x in probs), (bad, probs)


def test_unknown_top_level_table_is_still_rejected(registry):
    doc = _toml_with_compat(None)
    doc["compatibility"] = {"x": 1}  # 오타 표는 계속 거부(compat 허용이 문을 열어 두지 않는다)
    probs = toolspec.validate_tool_toml(doc, ROOT / "tools/ingest", registry, ROOT)
    assert any("모르는 최상위 표" in x for x in probs), probs


# ── `[commands]` 검증기 두 곳이 같은 판정을 내는가(D2-0398 — 같은 규칙의 사본이 둘이라 한쪽만 고치면 갈림) ──
#   하나는 계약 시험의 `toolspec.validate_tool_toml`, 하나는 spine 로더의 `pmodel_core.spec._network_commands`.
_COMMANDS_CASES = {
    "none": None,
    "ok_mixed": {"fetch": {"network": True}, "import": {"network": False}},
    "ok_all_false": {"fetch": {"network": False}},
    "not_a_table": ["fetch"],
    "unknown_command": {"nope": {"network": True}},
    "non_bool": {"fetch": {"network": 1}},
    "string_bool": {"fetch": {"network": "true"}},
    "extra_key": {"fetch": {"network": True, "x": 1}},
    "empty_entry": {"fetch": {}},
    "entry_not_table": {"fetch": True},
}


@pytest.mark.parametrize("case", sorted(_COMMANDS_CASES))
def test_commands_table_validators_agree(case, registry):
    from pmodel_core.spec import _network_commands  # noqa: PLC0415 — 비공개 함수라 시험 안에서만

    td = ROOT / "tools/ckpt"
    doc = repo.load_toml(td / "tool.toml")
    tcmds = tuple(doc["tool"]["commands"])
    assert {"fetch", "import", "gate"} <= set(tcmds)
    tbl = _COMMANDS_CASES[case]
    if tbl is None:
        doc.pop("commands", None)
    else:
        doc["commands"] = tbl
    testing = [
        x for x in toolspec.validate_tool_toml(doc, td, registry, ROOT) if x.startswith("[commands")
    ]
    core: list[str] = []
    net = _network_commands(tbl, tcmds, core)
    assert bool(testing) == bool(core), (case, testing, core)
    if not core:  # 둘 다 받아들이면 network = true 인 명령 집합이 선언 그대로
        assert set(net) == {c for c, v in (tbl or {}).items() if v["network"]}, (case, net)
