# SPDX-License-Identifier: Apache-2.0
"""tool.toml 의 모양 검사(설계 §6.2). pydantic 이 아니라 stdlib 로 — 검사기가 제품 의존을 갖지 않게.

`validate_tool_toml(doc, tool_dir, registry)` 는 문제 문자열 목록을 돌려준다(빈 목록 = 통과).
여기 규칙은 설계 §6.2 표본과 D2-0031·0042·0048 에서 읽은 것만이다. 도구 고유 표(`[adapters]` 같은)는
`EXTRA_TABLES` 에 적어 허용하되, 모르는 최상위 표는 거부한다(오타가 조용히 무시되지 않게).
"""

from __future__ import annotations

import ast
import importlib.util
import re
from pathlib import Path
from typing import Any

DESIGN_TABLES = {
    "tool",
    "source",
    "engines",
    "consumes",
    "produces",
    "edges",
    "resources",
    "run",
    "models",
    "parameters",
    "measures",
    "errors",
    "strategies",
    "smoke",
    "precheck",
}
#: 설계 §6.2 표본에는 없지만 도구 선언에 쓰인 표. 늘리려면 이유를 적는다.
EXTRA_TABLES = {
    "adapters",  # ingest: 레시피에는 등록된 이름만(§6.6 코드 참조 금지) — 이름 목록의 정본
    "compat",  # 산출물 호환(ingest.md §20, D2-0271): `compatible_from` 하나 — 더하기만인 판에서만 낮게 적고, 증거는 그 도구의 회귀 시험
    "config_reads",  # mix 판 7 설정 읽기 장치(mix.md §19.3 ①, 감사 MV24): 혼합 소유 설정 잎마다 처분(read·grid·other·elsewhere) — 사본 configreads.py 를 도구 toolspec --check 가 대조
    "commands",  # 명령별 network 선언(D2-0391 ④, spine `spec._network_commands`): `[commands.<명령>] network = true | false` 하나만, 명령 이름은 [tool].commands 안
}
REQUIRED_TOOL_KEYS = (
    "name",
    "version",
    "contract_version",
    "determinism",
    "seeded",
    "entry",
    "precheck",
    "postcheck",
    "params_model",
    "commands",
)
_IMPORT_REF = re.compile(
    r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*:[A-Za-z_][A-Za-z0-9_]*$"
)
_SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
_CHECK_NAME = re.compile(r"^[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*$")
COMMON_POSTCHECK_SCOPE = (
    "artifact"  # 모든 도구 공통 postcheck 접두(tool.toml 주석 「공통(모든 도구)」)
)
#: 생성 엔진 공통 postcheck 이름의 정본 — 엔진 패키지의 stdlib 전용 파일을 **경로로** 읽는다(엔진 설계 GE29, 엔진을 import 하지 않음 — 독립 오라클)
GEN_SCOPE_REL = "packages/pmodel-gen/src/pmodel_gen/scope.py"
_PREFIX = re.compile(r"^[a-z][a-z0-9_]*$")


def load_gen_scope(repo_root: Path) -> frozenset[str]:
    """생성 공통 postcheck 이름 집합. 파일이 없으면 빈 집합(그러면 `generation_engine = true` 도구가 문제로 걸림)."""
    p = repo_root / GEN_SCOPE_REL
    if not p.is_file():
        return frozenset()
    spec = importlib.util.spec_from_file_location("_pmodel_gen_scope_oracle", p)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return frozenset(mod.COMMON_POSTCHECK)


def _dupes(xs: list[Any]) -> list[Any]:
    seen: set[Any] = set()
    return sorted({x for x in xs if x in seen or seen.add(x)}, key=str)


def validate_tool_toml(doc: dict, tool_dir: Path, registry: Any, repo_root: Path) -> list[str]:
    p: list[str] = []
    unknown = set(doc) - DESIGN_TABLES - EXTRA_TABLES
    if unknown:
        p.append(f"모르는 최상위 표: {sorted(unknown)}")

    t = doc.get("tool")
    if not isinstance(t, dict):
        return [*p, "[tool] 표가 없다"]
    if "compat" in doc:
        c, cv = doc["compat"], t.get("contract_version")
        if not isinstance(c, dict) or not (
            {"compatible_from"} <= set(c) <= {"compatible_from", "commands"}
        ):
            p.append(
                f"[compat] 은 compatible_from 과 선택 commands 만 가진다(지금 {sorted(c) if isinstance(c, dict) else c!r})"
            )
        else:
            v = c["compatible_from"]
            if not isinstance(v, int) or isinstance(v, bool) or v < 1:
                p.append(f"[compat].compatible_from 은 1 이상의 정수(지금 {v!r})")
            elif isinstance(cv, int) and not isinstance(cv, bool) and v > cv:
                p.append(f"[compat].compatible_from({v}) 이 [tool].contract_version({cv}) 보다 큼")
            if "commands" in c:
                cc, known = (
                    c["commands"],
                    t.get("commands") if isinstance(t.get("commands"), list) else [],
                )
                if (
                    not isinstance(cc, list)
                    or not cc
                    or len(set(map(str, cc))) != len(cc)
                    or any(x not in known for x in cc)
                ):
                    p.append(
                        f"[compat].commands = {cc!r} — [tool].commands({', '.join(map(str, known))})의 이름을 담은 비지 않은 목록"
                    )
    if "commands" in doc:
        cm = doc["commands"]
        if not isinstance(cm, dict):
            p.append(
                f"[commands] 는 명령마다 표(`[commands.<명령>] network = true | false`): {cm!r}"
            )
        else:
            known = t.get("commands") if isinstance(t.get("commands"), list) else []
            for name, v in cm.items():
                if name not in known:
                    p.append(f"[commands.{name}] 가 [tool].commands({known})에 없음")
                if not (
                    isinstance(v, dict) and set(v) == {"network"} and isinstance(v["network"], bool)
                ):
                    p.append(f"[commands.{name}] 는 network = true | false 하나만 받음: {v!r}")
    for k in REQUIRED_TOOL_KEYS:
        if k not in t:
            p.append(f"[tool].{k} 없음")
    if t.get("name") != tool_dir.name:
        p.append(f"[tool].name={t.get('name')!r} ≠ 디렉터리 이름 {tool_dir.name!r}")
    if "version" in t and not _SEMVER.match(str(t["version"])):
        p.append(f"[tool].version 이 MAJOR.MINOR.PATCH 가 아님: {t['version']!r}")
    cv = t.get("contract_version")
    if not (isinstance(cv, int) and not isinstance(cv, bool) and cv >= 1):
        p.append(f"[tool].contract_version 은 1 이상 정수: {cv!r}")
    if t.get("determinism") not in ("deterministic", "nondeterministic"):
        p.append(
            f"[tool].determinism ∉ {{deterministic, nondeterministic}}: {t.get('determinism')!r}"
        )
    if not isinstance(t.get("seeded"), bool):
        p.append(f"[tool].seeded 는 bool: {t.get('seeded')!r}")
    for k in ("entry", "precheck", "postcheck", "params_model"):
        if k in t and not _IMPORT_REF.match(str(t[k])):
            p.append(f"[tool].{k} 가 'module:attr' 모양이 아님: {t[k]!r}")
    cmds = t.get("commands")
    if not (isinstance(cmds, list) and cmds and all(isinstance(c, str) and c for c in cmds)):
        p.append(f"[tool].commands 는 비지 않은 문자열 목록: {cmds!r}")
    cp = t.get("check_prefixes", [])
    if not isinstance(cp, list) or not all(isinstance(x, str) and _PREFIX.match(x) for x in cp):
        p.append(f"[tool].check_prefixes 는 소문자 앞머리 문자열 목록: {cp!r}")
    elif {*cp} & {COMMON_POSTCHECK_SCOPE, str(t.get("name"))}:
        p.append("[tool].check_prefixes 에 도구 이름·artifact 를 적지 않는다(선언 없이 허용됨)")
    if "generation_engine" in t and not isinstance(t["generation_engine"], bool):
        p.append(f"[tool].generation_engine 은 bool: {t['generation_engine']!r}")
    ci = t.get("cache_ignore", [])
    if not isinstance(ci, list):
        p.append("[tool].cache_ignore 는 목록")
    elif "num_workers" in ci and t.get("determinism") != "deterministic":
        p.append("num_workers 는 determinism=deterministic 인 도구만 cache_ignore 가능(D2-0031)")
    params = doc.get("parameters", {})
    for k in ci if isinstance(ci, list) else []:
        if k not in params:
            p.append(f"cache_ignore 의 {k!r} 가 [parameters] 에 없다")

    src = doc.get("source", {})
    inc = src.get("include") if isinstance(src, dict) else None
    if not (isinstance(inc, list) and inc):
        p.append("[source].include 가 비었거나 없다(derivation_key 소스 digest 범위, D2-0031)")
    else:
        for rel in inc:
            if not (repo_root / rel).exists():
                p.append(f"[source].include 경로가 없다: {rel}")

    # 산출·소비 타입
    for sect in ("produces", "consumes"):
        items = doc.get(sect, [])
        if not isinstance(items, list):
            p.append(f"[[{sect}]] 는 표 배열이어야 한다")
            continue
        roles = []
        for i, it in enumerate(items):
            ty = it.get("type")
            if not ty:
                p.append(f"[[{sect}]][{i}] type 없음")
            elif not registry.has(ty):
                p.append(f"[[{sect}]][{i}] type={ty!r} 가 types.toml 에 없다")
            if not it.get("role"):
                p.append(f"[[{sect}]][{i}] role 없음")
            roles.append(it.get("role"))
            if sect == "produces":
                pc = it.get("postcheck")
                if not (isinstance(pc, list) and pc):
                    p.append(f"[[produces]][{i}] postcheck 목록 없음")
                else:
                    for d in _dupes(pc):
                        p.append(f"[[produces]][{i}] postcheck 중복: {d}")
                    for c in pc:
                        if not _CHECK_NAME.match(str(c)):
                            p.append(
                                f"[[produces]][{i}] postcheck 이름 모양 `<범위>.<이름>` 아님: {c!r}"
                            )
        for d in _dupes([r for r in roles if r]):
            p.append(f"[[{sect}]] role 중복: {d}")

    pre = doc.get("precheck", {})
    items = pre.get("items") if isinstance(pre, dict) else None
    if not (isinstance(items, list) and items):
        p.append("[precheck].items 없음(D2-0048 시작 전 전수 조사 목록)")
    else:
        for d in _dupes(items):
            p.append(f"[precheck].items 중복: {d}")

    meas = doc.get("measures", {}).get("names")
    if not (isinstance(meas, list) and meas):
        p.append("[measures].names 없음")
    else:
        for d in _dupes(meas):
            p.append(f"[measures].names 중복: {d}")
        for m in meas:
            if not str(m).startswith(f"{tool_dir.name}."):
                p.append(f"measure 이름이 `{tool_dir.name}.` 로 시작하지 않음: {m!r}")
        # 산출물별 쪽(선택): raw_side·both 는 names 안, 서로 겹치지 않음
        msec = doc.get("measures", {})
        for k in ("raw_side", "both"):
            v = msec.get(k)
            if v is not None and (not isinstance(v, list) or not set(v) <= set(meas)):
                p.append(
                    f"[measures].{k} 가 names 의 부분집합인 목록이 아님: {sorted(set(v or []) - set(meas))}"
                )
        if set(msec.get("raw_side") or []) & set(msec.get("both") or []):
            p.append(
                f"[measures].raw_side 와 both 가 겹침: {sorted(set(msec['raw_side']) & set(msec['both']))}"
            )

    errs = doc.get("errors", {})
    for name, e in errs.items() if isinstance(errs, dict) else []:
        if not isinstance(e, dict) or not e.get("class") or not e.get("recovery"):
            p.append(f"[errors].{name} 에 class·recovery 가 있어야 한다")
        elif "exit" in e and e["exit"] not in (1, 2):
            p.append(
                f"[errors].{name}.exit ∉ {{1, 2}}(precheck 2, 실행·postcheck 1): {e['exit']!r}"
            )

    sm = doc.get("smoke", {})
    ms = sm.get("max_seconds") if isinstance(sm, dict) else None
    if not (isinstance(ms, int) and ms > 0):
        p.append(f"[smoke].max_seconds 는 양의 정수: {ms!r}")
    if isinstance(sm, dict) and sm.get("network") not in (False, None):
        p.append("[smoke].network 는 false 여야 한다(T-24)")

    for name, spec in params.items() if isinstance(params, dict) else []:
        if not isinstance(spec, dict) or not ("type" in spec or "enum" in spec):
            p.append(f"[parameters].{name} 에 type 또는 enum 이 없다")
        elif "enum" in spec and "default" in spec and spec["default"] not in spec["enum"]:
            p.append(f"[parameters].{name}.default={spec['default']!r} ∉ enum")
        elif (
            "implemented" in spec
            and "enum" in spec
            and not set(spec["implemented"]) <= set(spec["enum"])
        ):
            p.append(f"[parameters].{name}.implemented ⊄ enum")
    return p


# 봉인된 단계의 도구는 tool.toml 을 고치면 코드 판이 바뀌어 봉인 산출이 낡음이 된다(뒤 단계가 앞 단계를 낡게
# 만들지 않음 — D2-0475). 그런 도구의 고유 postcheck 앞머리는 tool.toml 대신 여기서 선언한다.
SEALED_TOOL_CHECK_PREFIXES: dict[str, tuple[str, ...]] = {"pbench": ("suite",)}


def postcheck_coverage(
    doc: dict, registry: Any, tool: str, gen_scope: frozenset[str] | None = None
) -> list[str]:
    """[[produces]].postcheck ⊇ types.toml 의 checks ∪ requires(is_a 상속 포함), 그리고
    postcheck 의 각 항목이 (타입 경계 검사 | `<tool>.*` | `artifact.*` | 그 도구가 선언한 `[tool].check_prefixes` 앞머리 |
    `[tool].generation_engine = true` 일 때 엔진 공통 범위 정본의 이름) 중 하나 — 오타가 조용히 남지 않게(엔진 설계 GE29)."""
    p: list[str] = []
    t = doc.get("tool") if isinstance(doc.get("tool"), dict) else {}
    prefixes = tuple(x for x in (t.get("check_prefixes") or []) if isinstance(x, str))
    prefixes += SEALED_TOOL_CHECK_PREFIXES.get(tool, ())
    if gen_scope is None:
        from . import repo  # noqa: PLC0415

        gen_scope = load_gen_scope(repo.find_root())
    allowed_names = gen_scope if t.get("generation_engine") is True else frozenset()
    for it in doc.get("produces", []):
        ty = it.get("type")
        if not ty or not registry.has(ty):
            continue
        need = registry.boundary_checks(ty)
        have = list(it.get("postcheck", []))
        missing = [c for c in need if c not in have]
        if missing:
            p.append(f"[[produces]] {ty}: postcheck 에 빠진 경계 검사 {missing}")
        stray = [
            c
            for c in have
            if c not in need
            and not c.startswith(f"{tool}.")
            and not c.startswith(f"{COMMON_POSTCHECK_SCOPE}.")
            and c not in allowed_names
            and not any(c.startswith(f"{x}.") for x in prefixes)
        ]
        if stray:
            p.append(f"[[produces]] {ty}: 타입 사전에도 도구·공통 범위에도 없는 postcheck {stray}")
    return p


def code_contract_versions(src_dir: Path) -> list[tuple[str, int, object]]:
    """도구 src 의 모듈 최상위 `CONTRACT_VERSION = <상수>` 들(AST, import 하지 않음)."""
    out = []
    for py in sorted(src_dir.rglob("*.py")):
        if "__pycache__" in py.parts or "_vendor" in py.parts:
            continue
        for node in ast.parse(py.read_bytes()).body:
            if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == "CONTRACT_VERSION" for t in node.targets
            ):
                try:
                    out.append((str(py), node.lineno, ast.literal_eval(node.value)))
                except ValueError:
                    out.append((str(py), node.lineno, "<상수 아님>"))
    return out
