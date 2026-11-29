# vendored from: packages/pmodel-gen/src/pmodel_gen/pack.py
# sha256: 2ae57bfe1cfaeccd141c63aeb24689fcbc26139414c8e42a3d1cc92bc6680be9
# SPDX-License-Identifier: Apache-2.0
"""생성기 묶음(pack) 읽기·선언 검사·지문·skill 이어 붙이기·프롬프트 채우기·파라미터 참조 풀기(엔진 설계 §E2.2 `pack`·§E4).

묶음은 **파일**이다(`tools/<도구>/pack/`): `pack.yaml`(선언 `pack-1`) · `skills/` · `prompts/` · `schemas/` · `tools/` · `forms.yaml` · `checklists/` · `checks.yaml` · `record.yaml`.
데이터 묶음에는 코드도, 사람이 정하는 숫자 기본값도 없다 — 사람 값은 파라미터 **이름**(`{param: <이름>}`)으로만 가리킨다(§E4.5 〔GE10〕).

지문은 두 갈래다(§E4.4 〔GE5〕): 요청 본문의 어느 바이트든 바꿀 수 있는 것은 `request_digest`(→ unit_key), 마지막 요청이 나간 뒤 판정·기록만 바꾸는 것은 `check_digest`(→ checker_version).
"""

from __future__ import annotations

import json
import re
import string
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .canon import canonical, sha_hex
from .errors import GenError
from .schema import load_schema

PACK_SCHEMA = "pack-1"
#: 용도 어휘(「열림」 상수 없음 — 그 용도가 허용되는지는 도구 계약(tool.toml produces)이 정함, §E4.2 〔GE11〕)
PURPOSES = ("cpt", "sft", "rl", "bench")
REQUIRED_KEYS = (
    "schema",
    "id",
    "version",
    "purpose",
    "output",
    "engine",
    "plugins",
    "compose",
    "prompts",
    "flow",
    "record",
)
OPTIONAL_KEYS = ("extracted_from", "loop", "forms", "judge_variants")
#: 판정 변형 자리(엔진 설계 §E9.10 (나) GE68) — `judge_variants/<변형 이름>/` 아래 이 넷만. 요청·검사 지문(`request_digest`·`check_digest`) 밖이고
#: `rejudge` 열쇠에만 `variant_digest` 로 든다(경로 규칙으로 가름 — 파일 이름 열거 아님). 선언 `pack.yaml judge_variants.<이름>{prompt, schema, checklist, context}` 과 폴더가 1:1
VARIANTS_DIR = "judge_variants"
VARIANT_FILES = {
    "prompt": "prompt.md",
    "schema": "schema.json",
    "checklist": "checklist.md",
    "context": "context.yaml",
}
#: 요청 쪽 선언 키 — pack.yaml 에서 요청 본문을 바꾸는 것(`version` 은 사람이 읽는 판 이름이라 빠짐 — 비교 대상)
REQUEST_DECL_KEYS = ("schema", "id", "purpose", "compose", "prompts", "flow", "loop", "forms")
#: 검사·기록 쪽 선언 키
CHECK_DECL_KEYS = ("plugins", "output", "engine", "record", "extracted_from")
REQUEST_DIRS = ("skills", "prompts", "schemas", "tools", "checklists")
REQUEST_FILES = ("forms.yaml",)
CHECK_FILES = ("checks.yaml", "record.yaml")
#: 흐름 칸 이름(§E3.2) · 모델 칸(loop 가 붙을 수 있는 칸)
CELL_NAMES = (
    "generate",
    "check",
    "rewrite",
    "select",
    "solve",
    "verify",
    "filter",
    "judge",
    "record",
    "probe",
)
MODEL_CELLS = ("generate", "rewrite", "judge", "solve")
#: `loop.<칸>` 은 호출 칸 이름(CallCtx.cell)으로 적는다 — gen·judge·roundtrip·solve
LOOP_CELLS = ("gen", "judge", "roundtrip", "solve")
#: 선언 칸 이름으로는 맞지만 흐름이 반복을 쓰지 않는 칸(언제나 단일 호출) — `loop.<칸>` 선언은 pack_invalid
LOOP_UNUSED_CELLS = ("roundtrip", "solve")
SOLVE_ROLES = ("judge", "solver")
#: 생성 단계 샘플링 표지(gc-14) — `steps[].sampling` 이 없으면 도구 생성 샘플링, `judge` 면 판정 칸 계약 상수
STEP_SAMPLING = ("judge",)
PLUGIN_KINDS = (
    "units",
    "span",
    "assign",
    "context",
    "feedback",
    "check",
    "select",
    "verify",
    "filter",
    "breaker",
    "record",
    "llm_tool",
    "judge_check",  # gc-14 — 판정 칸 코드 대조(검사 쪽, 묶음 plugins.judge_check 의 첫째만)
    "judge_decide",  # gc-16 — 판정 칸 최종 결과를 도구 규칙이 정함(검사 쪽, 묶음 plugins.judge_decide 의 첫째만 — 선언되면 judge_check 대신)
)
_ENGINE_VER = re.compile(r"^gc-(\d+)$")
_PLACE = re.compile(r"\{([a-z_][a-z0-9_]*)\}")


@dataclass(frozen=True)
class Skill:
    name: str
    version: int
    sha256: str
    description: str
    body: str

    def descriptor(self) -> dict[str, Any]:
        return {"name": self.name, "version": self.version, "sha256": self.sha256}


_FRONT = re.compile(r"\A---\n(.*?)\n---\n(.*)\Z", re.S)


def load_skill(skills_dir: Path, name: str) -> Skill:
    """`<skills_dir>/<name>/SKILL.md` — YAML 머리(name·description·metadata.version) + 본문. 꼴이 틀리면 GenError(skills.present)."""
    import yaml  # noqa: PLC0415

    p = Path(skills_dir) / name / "SKILL.md"
    if not p.is_file():
        raise GenError("param_invalid", f"skill 파일이 없습니다: {name}", "skills.present")
    data = p.read_bytes()
    m = _FRONT.match(data.decode("utf-8"))
    if not m:
        raise GenError(
            "param_invalid", f"skill {name}: YAML 머리(--- … ---)가 없습니다", "skills.present"
        )
    head = yaml.safe_load(m.group(1)) or {}
    ver = (head.get("metadata") or {}).get("version")
    if (
        head.get("name") != name
        or not isinstance(ver, int)
        or isinstance(ver, bool)
        or not str(head.get("description") or "").strip()
    ):
        raise GenError(
            "param_invalid",
            f"skill {name}: name·description·metadata.version(정수) 머리 꼴이 틀립니다",
            "skills.present",
        )
    return Skill(name, ver, sha_hex(data), str(head["description"]), m.group(2).strip())


def compose_system_prompt(skills: Sequence[Skill]) -> str:
    """정해진 순서(base → source → style/form)로 이어 시스템 프롬프트로 — 모델이 skill 을 고르지 않음(생성 공통 §G6.1)."""
    return "\n\n".join(s.body for s in skills)


# ───────────────────────────── 묶음 ─────────────────────────────


@dataclass(frozen=True)
class Pack:
    """읽어 들인 묶음 — 선언·지문·파일 목록. 칸 실행기가 받는 모든 것의 한 갈래(전역 상태 없음)."""

    root: Path
    decl: Mapping[str, Any]
    id: str
    version: str
    purpose: str
    request_digest: str
    check_digest: str
    files: Mapping[str, str]  # 묶음 안 상대 경로 → 파일 바이트 sha256
    param_refs: Mapping[str, str]  # 묶음 자리 경로 → 파라미터 이름(§E4.5)
    variant_files: Mapping[str, Mapping[str, str]] = field(
        default_factory=dict
    )  # 변형 이름 → {묶음 안 상대 경로: sha256}(지문 밖 — GE68)
    _cache: dict[str, Any] = field(default_factory=dict, compare=False, hash=False, repr=False)

    def identity(self) -> dict[str, Any]:
        """레코드 `gen.pack` · 열쇠 `unit_key.pack` 꼴 — `{id, version, request_digest}`."""
        return {"id": self.id, "version": self.version, "request_digest": self.request_digest}

    def read_text(self, rel: str) -> str:
        return (self.root / rel).read_text(encoding="utf-8")

    def skill(self, name: str) -> Skill:
        c = self._cache.setdefault("skills", {})
        if name not in c:
            c[name] = load_skill(self.root / "skills", name)
        return c[name]

    def prompt(self, cell: str, which: str = "user") -> str:
        """칸의 프롬프트 틀 글(`prompts.<칸>.user|system`)."""
        spec = (self.decl.get("prompts") or {}).get(cell) or {}
        if which not in spec:
            raise GenError("pack_invalid", f"프롬프트 {cell}.{which} 가 선언에 없음", "pack.valid")
        return self.read_text(spec[which])

    def prompt_id(self, cell: str) -> str:
        return str((self.decl["prompts"][cell]).get("id"))

    def schema(self, rel: str):
        c = self._cache.setdefault("schemas", {})
        if rel not in c:
            c[rel] = load_schema(self.root, rel)
        return c[rel]

    def tool_def(self, name: str) -> dict[str, Any]:
        """LLM 도구 정의 `{name, description, parameters}` — 묶음 `tools/<name>.json` 바이트 그대로 읽음."""
        return json.loads(self.read_text(f"tools/{name}.json"))

    def checklist(self, rel: str) -> dict[str, Any]:
        import yaml  # noqa: PLC0415

        return yaml.safe_load(self.read_text(rel))

    def variant(self, name: str) -> dict[str, Any]:
        """판정 변형 선언 `{prompt, schema, checklist, context}`(경로) — 없으면 `pack_invalid`."""
        v = (self.decl.get("judge_variants") or {}).get(name)
        if not isinstance(v, dict):
            raise GenError(
                "pack_invalid",
                f"판정 변형 {name!r} 이 묶음 judge_variants 에 없음(있는 변형: {sorted(self.decl.get('judge_variants') or {})})",
                "pack.valid",
            )
        return v

    def variant_checklist(self, name: str) -> dict[str, Any]:
        """변형 점검표 `checklist.md` — 머리 YAML 블록(`---` … `---`)이 {reasons, items}(그 뒤 글은 사람용 설명)."""
        import yaml  # noqa: PLC0415

        m = _FRONT.match(self.read_text(self.variant(name)["checklist"]))
        if not m:
            raise GenError(
                "pack_invalid",
                f"변형 {name} 의 checklist.md 에 머리 YAML 블록이 없음",
                "pack.valid",
            )
        got = yaml.safe_load(m.group(1)) or {}
        if not isinstance(got.get("items"), list) or not isinstance(got.get("reasons"), list):
            raise GenError(
                "pack_invalid",
                f"변형 {name} 의 점검표 머리에 items·reasons 목록이 없음",
                "pack.valid",
            )
        return got

    def variant_context(self, name: str) -> dict[str, Any]:
        """변형 `context.yaml` — {plugins: [context 플러그인 이름…], final_tool: 구조 출력 도구 이름}."""
        import yaml  # noqa: PLC0415

        got = yaml.safe_load(self.read_text(self.variant(name)["context"])) or {}
        if not isinstance(got, dict):
            raise GenError(
                "pack_invalid", f"변형 {name} 의 context.yaml 이 객체가 아님", "pack.valid"
            )
        return got

    def variant_digest(self, name: str, closures: Sequence[str] = ()) -> str:
        """`variant_digest` = 변형 폴더 파일의 (상대 경로, sha256) 을 경로 순으로 이은 것 + 변형이 부르는 context 플러그인의 import 닫힘 지문(GE68)."""
        files = self.variant_files.get(name)
        if files is None:
            self.variant(name)
            files = {}
        return sha_hex(canonical({"files": sorted(files.items()), "plugins": list(closures)}))

    def checks(self) -> dict[str, Any]:
        import yaml  # noqa: PLC0415

        return yaml.safe_load(self.read_text(self.decl["flow"]["check"]["bundle"]))

    def forms(self) -> dict[str, Any] | None:
        import yaml  # noqa: PLC0415

        rel = self.decl.get("forms")
        return yaml.safe_load(self.read_text(rel)) if rel else None


def _bad(msg: str) -> GenError:
    return GenError("pack_invalid", msg, "pack.valid")


def _walk_refs(node: Any, path: str, out: dict[str, str]) -> None:
    """`{param: 이름}` 꼴 참조를 모은다(묶음 자리 경로 → 파라미터 이름)."""
    if isinstance(node, dict):
        if set(node) == {"param"}:
            out[path] = str(node["param"])
            return
        for k, v in node.items():
            _walk_refs(v, f"{path}.{k}" if path else str(k), out)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _walk_refs(v, f"{path}[{i}]", out)


#: 파라미터가 있는 자리(= 사람 값이 오는 자리) — 이 자리에 숫자·불리언을 **직접** 적으면 거부(§E4.2 〔GE10〕). 값은 변환표 종류
PARAM_SLOTS: dict[str, str] = {
    "flow.generate.n": "count",
    "flow.rewrite.after_c2": "count",
    "flow.probe.n": "count",
    "flow.solve.k": "count",
}
_LOOP_SLOT = re.compile(r"^loop\.[a-z_]+\.(on|call_limit)$")


def _refs_and_literals(decl: Mapping[str, Any]) -> tuple[dict[str, str], list[str]]:
    refs: dict[str, str] = {}
    _walk_refs({k: decl[k] for k in ("flow", "loop") if k in decl}, "", refs)
    bad: list[str] = []

    def lit(path: str, node: Any) -> None:
        if isinstance(node, dict) and set(node) != {"param"}:
            for k, v in node.items():
                lit(f"{path}.{k}" if path else str(k), v)
        elif isinstance(node, list):
            return
        elif (path in PARAM_SLOTS or _LOOP_SLOT.match(path)) and not (
            isinstance(node, dict) and set(node) == {"param"}
        ):
            bad.append(path)

    lit("", {k: decl[k] for k in ("flow", "loop") if k in decl})
    return refs, bad


def _files_under(root: Path) -> list[str]:
    out = []
    for p in sorted(root.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts and not p.name.startswith("."):
            out.append(p.relative_to(root).as_posix())
    return out


def _skill_patterns(compose: Mapping[str, Sequence[str]]) -> list[re.Pattern[str]]:
    pats = []
    for tpl_list in compose.values():
        for tpl in tpl_list:
            t = tpl.rstrip("?")
            rx = ""
            pos = 0
            for m in _PLACE.finditer(t):
                rx += re.escape(t[pos : m.start()]) + ".+"
                pos = m.end()
            rx += re.escape(t[pos:])
            pats.append(re.compile(rx + r"\Z"))
    return pats


def _engine_ok(min_ver: str, now: str) -> bool:
    a, b = _ENGINE_VER.match(str(min_ver)), _ENGINE_VER.match(now)
    return bool(a and b and int(a.group(1)) <= int(b.group(1)))


def load_pack(root: Path, *, engine_version: str, param_names: Iterable[str] | None = None) -> Pack:
    """묶음을 읽고 선언을 검사한다(§E4.2) — 실패는 `GenError("pack_invalid")`(precheck `pack.valid`).

    검사: 꼴·파일(밖 경로·남는 파일)·skill 머리·스키마·칸·파라미터 참조(이름이 있나·참조 자리에 숫자를 직접 적지 않았나)."""
    import yaml  # noqa: PLC0415

    root = Path(root)
    pp = root / "pack.yaml"
    if not pp.is_file():
        raise _bad(f"묶음 선언 {pp} 가 없음")
    try:
        decl = yaml.safe_load(pp.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise _bad(f"pack.yaml 을 읽지 못함: {e}") from e
    if not isinstance(decl, dict):
        raise _bad("pack.yaml 최상위가 객체가 아님")
    # YAML 1.1 은 따옴표 없는 `on` 키를 불리언 True 로 읽는다 — loop.<칸>.on 을 위해 되돌림
    for spec in (decl.get("loop") or {}).values():
        if isinstance(spec, dict) and True in spec:
            spec["on"] = spec.pop(True)
    if decl.get("schema") != PACK_SCHEMA:
        raise _bad(f"선언 꼴 {decl.get('schema')!r} 는 이 엔진이 모름(아는 판: {PACK_SCHEMA})")
    miss = [k for k in REQUIRED_KEYS if k not in decl]
    if miss:
        raise _bad(f"필수 키 없음: {', '.join(miss)}")
    extra = sorted(set(decl) - set(REQUIRED_KEYS) - set(OPTIONAL_KEYS))
    if extra:
        raise _bad(f"모르는 최상위 키: {', '.join(extra)}")
    if not _engine_ok((decl["engine"] or {}).get("min", ""), engine_version):
        raise _bad(
            f"이 묶음은 엔진 {(decl['engine'] or {}).get('min')!r} 이상이 필요(지금 {engine_version})"
        )
    if decl["purpose"] not in PURPOSES:
        raise _bad(f"용도 {decl['purpose']!r} 가 어휘 {PURPOSES} 밖")
    if not isinstance(decl.get("version"), str):
        raise _bad('version 은 문자열(예: "2.13")')

    # ── 칸 이름
    flow = decl["flow"] or {}
    for cname in flow:
        if cname not in CELL_NAMES:
            raise _bad(f"flow 의 칸 이름 {cname!r} 이 닫힌 목록 {CELL_NAMES} 밖")
    solve = flow.get("solve") or {}
    if solve and solve.get("role") not in SOLVE_ROLES:
        raise _bad(f"solve 칸 역할 {solve.get('role')!r} 이 {SOLVE_ROLES} 밖")
    plugins = decl["plugins"] or {}
    for kind in plugins:
        if kind not in PLUGIN_KINDS:
            raise _bad(f"plugins 종류 {kind!r} 이 닫힌 목록 밖")
    loop = decl.get("loop") or {}
    for cname, spec in loop.items():
        if cname not in LOOP_CELLS:
            raise _bad(f"loop 의 칸 {cname!r} 은 모델 칸({LOOP_CELLS})이 아님")
        if cname in LOOP_UNUSED_CELLS:
            # 풀이 칸(왕복 답·풀이)은 언제나 단일 호출 — 선언이 조용히 무시되지 않게 거부(설계 판 3 §E9.9 ③)
            raise _bad(
                f"loop.{cname} 선언은 쓰이지 않습니다 — {cname} 칸은 언제나 단일 호출(도구 반복은 {tuple(c for c in LOOP_CELLS if c not in LOOP_UNUSED_CELLS)} 칸만)"
            )
        undeclared = set(spec.get("tools") or []) - set(plugins.get("llm_tool") or [])
        if undeclared:
            raise _bad(
                f"loop.{cname}.tools 가 plugins.llm_tool 에 없는 도구를 가리킴: {sorted(undeclared)}"
            )

    # ── 파라미터 참조
    refs, literals = _refs_and_literals(decl)
    if literals:
        raise _bad(
            "파라미터가 있는 자리에 값을 직접 적었음(`{param: 이름}` 으로): " + ", ".join(literals)
        )
    if param_names is not None:
        names = set(param_names)
        unknown = sorted(f"{p}→{n}" for p, n in refs.items() if n not in names)
        if unknown:
            raise _bad("없는 파라미터를 가리킴: " + ", ".join(unknown))
        # 검사 묶음 `checks.yaml` 의 `args`·`modes_from` 참조도 같은 규칙(이름 존재 — 오타가 실행 중 예외가 되지 않게, 설계 판 3 §E9.9 ④)
        bundle_rel = ((flow.get("check") or {}).get("bundle")) or ""
        if bundle_rel and (root / bundle_rel).is_file():
            by = yaml.safe_load((root / bundle_rel).read_text(encoding="utf-8")) or {}
            miss: list[str] = []
            for c in by.get("checks") or []:
                for k, v in (c.get("args") or {}).items():
                    if isinstance(v, dict) and set(v) == {"param"} and str(v["param"]) not in names:
                        miss.append(f"{bundle_rel}:{c.get('name')}.args.{k}→{v['param']}")
            for k, v in (by.get("modes_from") or {}).items():
                if str(v) not in names:
                    miss.append(f"{bundle_rel}:modes_from.{k}→{v}")
            if miss:
                raise _bad("없는 파라미터를 가리킴: " + ", ".join(miss))

    # ── 파일 참조 모으기
    referenced: set[str] = {"pack.yaml"}
    for spec in (decl["prompts"] or {}).values():
        for which in ("user", "system"):
            if which in spec:
                referenced.add(str(spec[which]))
    schema_rels: list[str] = []
    for st in (flow.get("generate") or {}).get("steps") or []:
        schema_rels.append(st["schema"])
        # gc-14: 단계 샘플링 표지 — 없음(도구 생성 샘플링) | judge(판정 칸 계약 상수). 그 밖 값은 조용히 무시되지 않게 거부
        if "sampling" in st and st["sampling"] not in STEP_SAMPLING:
            raise _bad(
                f"generate.steps[{st.get('name')!r}].sampling {st['sampling']!r} 은 {STEP_SAMPLING} 밖"
            )
        # gc-16: 단계 반복 표 `steps[].votes` — 정수 ≥ 1(1 = 반복 없음, 옛 동작). 같은 요청 바이트로 votes − 1 번 더 부름(배정 「r<k>」 씨앗)
        if "votes" in st:
            v = st["votes"]
            if not isinstance(v, int) or isinstance(v, bool) or v < 1:
                raise _bad(
                    f"generate.steps[{st.get('name')!r}].votes 는 1 이상 정수만 받음(값 {v!r})"
                )
        # gc-15: 단계 켬/끔 `steps[].when: {param: 이름}` — 파라미터 참조만(숫자·불리언을 직접 적으면 사람 값이 묶음에 박힘). 마지막 단계는 판정이 붙어 끌 수 없음
        if "when" in st:
            on = st["when"]
            if not (isinstance(on, dict) and set(on) == {"param"}):
                raise _bad(
                    f"generate.steps[{st.get('name')!r}].when 은 {{param: 이름}} 꼴만 받음(값 {on!r})"
                )
            if st is ((flow.get("generate") or {}).get("steps") or [])[-1]:
                raise _bad(
                    f"generate.steps[{st.get('name')!r}].when — 마지막 단계(판정이 붙는 단계)는 끌 수 없음"
                )
    for key in ("judge", "solve"):
        if (flow.get(key) or {}).get("schema"):
            schema_rels.append(flow[key]["schema"])
    if (flow.get("judge") or {}).get("checklist"):
        referenced.add(flow["judge"]["checklist"])
    if (flow.get("check") or {}).get("bundle"):
        referenced.add(flow["check"]["bundle"])
    if decl.get("forms"):
        referenced.add(decl["forms"])
        fy = yaml.safe_load((root / decl["forms"]).read_text(encoding="utf-8")) or {}
        for fm in fy.get("forms") or []:
            if fm.get("schema"):
                schema_rels.append(fm["schema"])
    referenced.add(decl["record"])
    referenced.update(schema_rels)
    for name in plugins.get("llm_tool") or []:
        referenced.add(f"tools/{name}.json")
    variants = decl.get("judge_variants") or {}
    if not isinstance(variants, dict):
        raise _bad("judge_variants 는 변형 이름 → {prompt, schema, checklist, context} 표여야 함")
    for vname, vdecl in variants.items():
        if not re.fullmatch(r"[a-z][a-z0-9_]*", str(vname)):
            raise _bad(f"판정 변형 이름 {vname!r} 은 영소문자·숫자·밑줄만")
        if not isinstance(vdecl, dict) or set(vdecl) != set(VARIANT_FILES):
            raise _bad(
                f"judge_variants.{vname} 선언은 {sorted(VARIANT_FILES)} 넷을 정확히 가져야 함(받은 키 {sorted(vdecl or {})})"
            )
        for k, fname in VARIANT_FILES.items():
            want = f"{VARIANTS_DIR}/{vname}/{fname}"
            if vdecl[k] != want:
                raise _bad(f"judge_variants.{vname}.{k} 는 {want} 여야 함(받은 값 {vdecl[k]!r})")
            referenced.add(want)
        schema_rels.append(f"{VARIANTS_DIR}/{vname}/{VARIANT_FILES['schema']}")
    pats = _skill_patterns(decl["compose"] or {})
    files = _files_under(root)
    for rel in files:
        if rel.split("/")[0] == VARIANTS_DIR:
            parts = rel.split("/")
            if (
                len(parts) != 3
                or parts[1] not in variants
                or parts[2] not in VARIANT_FILES.values()
            ):
                raise _bad(
                    f"판정 변형 폴더에 허용 밖 파일: {rel}(허용: {VARIANTS_DIR}/<선언한 변형>/{{{', '.join(VARIANT_FILES.values())}}})"
                )
    for rel in files:
        if rel.startswith("skills/"):
            parts = rel.split("/")
            if len(parts) != 3 or parts[2] != "SKILL.md":
                raise _bad(f"skills 아래에 SKILL.md 가 아닌 파일: {rel}")
            if not any(p.match(parts[1]) for p in pats):
                raise _bad(f"skill {parts[1]} 를 compose 틀이 가리키지 않음(남는 파일)")
            referenced.add(rel)
    for rel in referenced:
        if rel.startswith("/") or ".." in Path(rel).parts:
            raise _bad(f"묶음 밖 경로: {rel}")
        if not (root / rel).is_file():
            raise _bad(f"선언이 가리키는 파일이 없음: {rel}")
    stray = sorted(set(files) - referenced)
    if stray:
        raise _bad("선언이 가리키지 않는 파일(지문에 몰래 들 수 있음): " + ", ".join(stray))

    # ── skill 머리·스키마
    for rel in files:
        if rel.startswith("skills/"):
            try:
                load_skill(root / "skills", rel.split("/")[1])
            except (
                GenError
            ) as e:  # skill 머리 꼴(name=폴더 이름·metadata.version 정수) 위반은 묶음 선언 위반
                raise _bad(e.message) from e
    for rel in schema_rels:
        load_schema(root, rel)

    # ── 지문
    shas = {rel: sha_hex((root / rel).read_bytes()) for rel in files}
    # 판정 변형 폴더는 요청·검사 지문 밖(경로 규칙 — GE68): generate 요청을 짓는 길에 들지 않으므로 채택 전 시험 변형이 묶음 판 올림을 요구하지 않음
    var_files: dict[str, dict[str, str]] = {v: {} for v in variants}
    for rel in [r for r in shas if r.split("/")[0] == VARIANTS_DIR]:
        var_files[rel.split("/")[1]][rel] = shas.pop(rel)
    req_files = {
        rel: s
        for rel, s in shas.items()
        if rel.split("/")[0] in REQUEST_DIRS or rel in REQUEST_FILES
    }
    chk_files = {rel: s for rel, s in shas.items() if rel in CHECK_FILES}
    # 선언 가운데 파일명이 CHECK_FILES·REQUEST_FILES 에 없는데 pack.yaml 이 가리키는 파일(예: 다른 이름의 점검표 폴더) 도 요청 쪽 — 위 두 분류 밖 파일은 없어야 함
    other = sorted(set(shas) - {"pack.yaml"} - set(req_files) - set(chk_files))
    if other:
        raise _bad(
            "묶음 폴더 구성 밖 파일(허용: skills·prompts·schemas·tools·checklists·forms.yaml·checks.yaml·record.yaml): "
            + ", ".join(other)
        )
    request_digest = sha_hex(
        canonical({"decl": {k: decl.get(k) for k in REQUEST_DECL_KEYS}, "files": req_files})
    )
    check_digest = sha_hex(
        canonical({"decl": {k: decl.get(k) for k in CHECK_DECL_KEYS}, "files": chk_files})
    )
    return Pack(
        root=root,
        decl=decl,
        id=str(decl["id"]),
        version=decl["version"],
        purpose=str(decl["purpose"]),
        request_digest=request_digest,
        check_digest=check_digest,
        files=shas,
        param_refs=refs,
        variant_files=var_files,
    )


# ───────────────────────────── 파라미터 참조 풀기 ─────────────────────────────


def _convert(kind: str, value: Any, name: str) -> Any:
    """닫힌 변환표(§E4.5 〔GE27〕) — 이 밖 꼴은 pack_invalid."""
    if kind == "count":
        if isinstance(value, bool):
            return 1 if value else 0
        if isinstance(value, int):
            return value
    elif kind == "switch":
        if isinstance(value, bool):
            return value
        if value in (
            "agent",
            "single_call",
        ):  # 지금 뜻: agent → 켬, single_call → 끔(이 짝 하나만 엔진 표에 적음)
            return value == "agent"
    elif kind == "limit":
        if value is None or (isinstance(value, int) and not isinstance(value, bool)):
            return value
    elif kind == "any":
        return value
    raise _bad(f"파라미터 {name} 의 값 {value!r} 을 {kind} 자리로 바꿀 수 없음(변환표 밖)")


def resolve_refs(pack: Pack, params: Any) -> dict[str, Any]:
    """묶음의 `{param: 이름}` 참조를 파라미터 값으로 푼다 — `flow`·`loop` 의 복사본을 돌려줌(묶음은 안 바뀜).

    자리 종류: `flow.generate.n`·`flow.rewrite.after_c2`·`flow.probe.n`·`flow.solve.k`(횟수) · `loop.<칸>.on`(켬/끔) · `loop.<칸>.call_limit`(정수|null) · 그 밖 `args` 아래(그대로)."""

    def kind_of(path: str) -> str:
        if path in PARAM_SLOTS:
            return PARAM_SLOTS[path]
        m = _LOOP_SLOT.match(path)
        if m:
            return "switch" if m.group(1) == "on" else "limit"
        return "any"

    def rec(node: Any, path: str) -> Any:
        if isinstance(node, dict):
            if set(node) == {"param"}:
                name = str(node["param"])
                if not hasattr(params, name):
                    raise _bad(f"없는 파라미터 {name!r} ({path})")
                return _convert(kind_of(path), getattr(params, name), name)
            return {k: rec(v, f"{path}.{k}" if path else str(k)) for k, v in node.items()}
        if isinstance(node, list):
            return [rec(v, f"{path}[{i}]") for i, v in enumerate(node)]
        return node

    return {k: rec(pack.decl[k], k) for k in ("flow", "loop") if k in pack.decl}


# ───────────────────────────── 이어 붙이기·채우기 ─────────────────────────────


def compose(pack: Pack, cell: str, axes: Mapping[str, str]) -> list[Skill]:
    """칸의 skill 이어 붙이기 — `compose.<칸>` 틀의 `{축}` 을 `assign` 플러그인이 낸 값으로 채운다.

    틀 끝의 `?` = 그 skill 이 없거나 축 값이 비었으면 건너뜀(없으면 `?` 없는 틀은 오류). 이름은 **틀 그대로**(축 값에 `_` 가 있으면 플러그인이 skill 폴더 이름 꼴로 넘김)."""
    out: list[Skill] = []
    for tpl in pack.decl["compose"][cell]:
        optional = tpl.endswith("?")
        t = tpl[:-1] if optional else tpl
        names = _PLACE.findall(t)
        vals = {n: axes.get(n) for n in names}
        if any(not v for v in vals.values()):
            if optional:
                continue
            raise _bad(f"compose.{cell} 틀 {tpl!r} 의 축 값이 비었음: {vals}")
        name = t
        for n, v in vals.items():
            name = name.replace("{" + n + "}", str(v))
        if optional and not (pack.root / "skills" / name / "SKILL.md").is_file():
            continue
        out.append(pack.skill(name))
    return out


def system_prompt(skills: Sequence[Skill]) -> str:
    return compose_system_prompt(skills)


def render(template: str, slots: Mapping[str, str]) -> str:
    """`{자리}` 채우기 — 틀에 없는 자리나 채우지 않은 자리는 오류(`str.format` 의 `{{`·`}}` 규칙 그대로)."""
    fields = {f for _, f, _, _ in string.Formatter().parse(template) if f}
    extra = sorted(set(slots) - fields)
    if extra:
        raise _bad(f"프롬프트에 없는 자리를 채우려 함: {extra}")
    try:
        return template.format(**slots)
    except (KeyError, IndexError) as e:
        raise _bad(f"프롬프트의 자리 {e} 를 채우지 않았음") from e


def check_compose(pack: Pack, cell: str, axis_values: Iterable[Mapping[str, str]]) -> list[str]:
    """`assign` 플러그인이 낼 수 있는 축 값 조합마다 필수 skill 이 있는지(§E4.2 선언 검사 「skill」) — 빠진 이름 목록."""
    miss: set[str] = set()
    for axes in axis_values:
        try:
            compose(pack, cell, axes)
        except GenError as e:
            miss.add(str(e.message))
        except (OSError, KeyError) as e:  # 파일 없음
            miss.add(str(e))
    return sorted(miss)


def pack_findings(now: Pack, approved: Mapping[str, Any] | None) -> list[tuple[str, str]]:
    """precheck `pack.version_bumped`(§E4.4) — 직전 승인 산출의 같은 묶음과 요청 쪽 지문이 다른데 `version` 이 같으면 거부.

    approved = {id, version, request_digest} (직전 승인 산출의 `units.json` 머리 `pack`) 또는 None(첫 산출 — 대조 없음). 결과 = [(항목 id, 쉬운 말)]."""
    if not approved or approved.get("id") != now.id:
        return []
    if (
        approved.get("request_digest") != now.request_digest
        and approved.get("version") == now.version
    ):
        return [
            (
                "pack.version_bumped",
                f"묶음 {now.id} 의 요청 쪽 파일이 직전 승인 산출과 다른데 version({now.version})이 같습니다 — pack.yaml 의 version 을 올리십시오",
            )
        ]
    return []
