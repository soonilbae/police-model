# SPDX-License-Identifier: Apache-2.0
"""선언 로더 — 타입 사전 `spec/types.toml`(설계 §6.1)과 도구 선언 `tool.toml` 의 산출·계보 부분(§6.2).

- 관계는 `is_a`(형식 호환)와 `convert_to`(변환 도구 필요) 둘뿐. `checks`·`requires` 는 is_a 사슬을 따라 상속(생산자 postcheck = 소비자 precheck, §2.4).
- 파일이 없거나 비어도 로드는 실패하지 않는다(빈 사전 + 문제 목록). `strict=True` 면 문제를 예외로 올린다(CI·계약 시험).
- 로드 시점에 세운다: 없는 타입을 가리키는 is_a·convert_to, is_a 순환, 목록이 아닌 checks·requires, 알려진 필드의 오타 의심.
- tool.toml 은 `[[produces]]`·`[[consumes]]`·`[adapters]`·`[parameters]` 키 이름과, spine 실행 쪽이 읽는 선언(`[tool]` 판·명령·entry, `[source].include`,
  `[run]`, `[measures].names`, `[errors]`, `[compat]`)만 `ToolDecl` 이 노출한다(spine.md §5.1). 나머지 표의 모양은 계약 시험이 본다.
"""
from __future__ import annotations

import difflib
import tomllib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from functools import lru_cache
from importlib import resources
from pathlib import Path
from typing import Any

from pmodel_core.errors import ConfigError
from pmodel_core.manifest import RIGHT_ACTIONS

KNOWN_FIELDS = ("is_a", "convert_to", "checks", "requires")
_LIST_FIELDS = ("checks", "requires")


@dataclass(frozen=True)
class TypeSpec:
    name: str
    is_a: str | None = None
    convert_to: str | None = None
    checks: tuple[str, ...] = ()
    requires: tuple[str, ...] = ()
    #: 알려진 필드 밖의 값(설명 등). 해석하지 않고 보존만 한다.
    extra: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class TypeRegistry:
    types: Mapping[str, TypeSpec]
    source: str
    exists: bool
    problems: tuple[str, ...] = ()

    def names(self) -> list[str]:
        return sorted(self.types)

    def has(self, name: str) -> bool:
        return name in self.types

    def get(self, name: str) -> TypeSpec:
        if name not in self.types:
            near = difflib.get_close_matches(name, list(self.types), n=3)
            hint = f" — 가까운 이름: {', '.join(near)}" if near else ""
            raise KeyError(f"타입 사전에 없는 타입: {name!r}{hint} (사전: {self.source})")
        return self.types[name]

    def ancestors(self, name: str) -> list[str]:
        """is_a 사슬(자기 제외, 가까운 것부터). 순환은 로드 때 이미 걸렀다."""
        out: list[str] = []
        cur = self.get(name).is_a
        while cur is not None and cur in self.types and cur not in out:
            out.append(cur)
            cur = self.types[cur].is_a
        return out

    def is_a(self, name: str, other: str) -> bool:
        """name 산출물을 other 를 받는 자리에 넣을 수 있나(형식 호환)."""
        return name == other or other in self.ancestors(name)

    def _inherited(self, name: str, attr: str) -> list[str]:
        out: list[str] = []
        for t in [*reversed(self.ancestors(name)), name]:
            for x in getattr(self.types[t], attr):
                if x not in out:
                    out.append(x)
        return out

    def checks(self, name: str) -> list[str]:
        return self._inherited(name, "checks")

    def requires(self, name: str) -> list[str]:
        return self._inherited(name, "requires")

    def enum(self, name: str) -> tuple[str, ...]:
        """타입들의 `enums` 표에서 이름이 `name` 인 닫힌 목록. 없거나 타입마다 값이 다르면 KeyError(조용히 고르지 않음)."""
        found = {t: tuple(e[name]) for t, s in sorted(self.types.items())
                 if isinstance(e := s.extra.get("enums"), Mapping) and isinstance(e.get(name), list)}
        if not found:
            raise KeyError(f"타입 사전의 어느 enums 에도 닫힌 목록 {name!r} 가 없다 (사전: {self.source})")
        if len(set(found.values())) > 1:
            raise KeyError(f"닫힌 목록 {name!r} 가 타입마다 다르다: {', '.join(found)} (사전: {self.source})")
        return next(iter(found.values()))

    def boundary_checks(self, name: str) -> list[str]:
        """생산자 postcheck = 소비자 precheck 목록 = checks ∪ requires(순서 보존)."""
        out = self.checks(name)
        for x in self.requires(name):
            if x not in out:
                out.append(x)
        return out


_TEXT: dict | None = None


def cli_text() -> dict:
    """사람용 문구 파일 `spec/cli_ko.toml`(spine.md §5.11.3) — 로더는 여기 하나, 프로세스에서 한 번. 읽지 못하면 {}(규칙 ④ — 키 그대로)."""
    global _TEXT
    if _TEXT is None:
        try:
            _TEXT = tomllib.loads((resources.files("pmodel_core") / "spec" / "cli_ko.toml").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _TEXT = {}
    return _TEXT


class _Fill(dict):
    def __missing__(self, k: str) -> str:
        return f"<?{k}>"     # 채울 값이 없는 자리표시(규칙 ③)


def text_node(path: str) -> Any:
    node: Any = cli_text()
    for k in path.split("."):
        node = node.get(k) if isinstance(node, dict) else None
    return node


def tx(key: str, /, **kw: Any) -> str:
    """문구 한 줄(점 경로)을 채운다. 없는 키는 키 그대로의 최소 꼴."""
    s = text_node(key)
    return s.format_map(_Fill(kw)) if isinstance(s, str) else " ".join([key, *(f"{k}={v}" for k, v in kw.items())])


def nm(table: str, key: Any) -> str:
    """이름 표 — 표에 없는 값은 값 그대로(규칙 ②)."""
    return str((text_node(f"name.{table}") or {}).get(str(key), key))


def kn(table: str, key: Any) -> str:
    """message 에 내부 키를 넣을 때의 「한국어(키)」 꼴(§5.11.6 ③) — 표에 없으면 키 그대로."""
    return tx("screen.choice", ko=nm(table, key), key=key) if str(key) in (text_node(f"name.{table}") or {}) else str(key)


def default_types_path() -> Path:
    """패키지에 들어 있는 타입 사전 자리(패키지 자료 — 데이터 루트가 아니다)."""
    return Path(str(resources.files("pmodel_core") / "spec" / "types.toml"))


def _parse_entry(name: str, raw: Mapping[str, Any], out: dict[str, TypeSpec], problems: list[str]) -> None:
    known: dict[str, Any] = {}
    extra: dict[str, Any] = {}
    for k, v in raw.items():
        if isinstance(v, Mapping) and (not v or any(f in v for f in KNOWN_FIELDS)):
            # 하위 타입(예: training_jsonl.plain). 알려진 필드가 없는 표는 값(extra)으로 둔다.
            _parse_entry(f"{name}.{k}", v, out, problems)
            continue
        if k in KNOWN_FIELDS:
            known[k] = v
            continue
        near = difflib.get_close_matches(k, KNOWN_FIELDS, n=1, cutoff=0.75)
        if near:
            problems.append(f"types.{name}.{k}: 알려진 필드 {near[0]!r} 의 오타인가? (무시되지 않게 고침)")
        extra[k] = v
    for k in ("is_a", "convert_to"):
        v = known.get(k)
        if v is not None and (not isinstance(v, str) or not v):
            problems.append(f"types.{name}.{k}: 타입 이름 문자열이어야 함 (값 {v!r})")
            known.pop(k)
    for k in _LIST_FIELDS:
        v = known.get(k, [])
        if not isinstance(v, list) or not all(isinstance(x, str) and x for x in v):
            problems.append(f"types.{name}.{k}: 문자열 목록이어야 함 (값 {v!r})")
            known[k] = []
    if name in out:
        problems.append(f"types.{name}: 두 번 정의됨")
    out[name] = TypeSpec(
        name=name,
        is_a=known.get("is_a"),
        convert_to=known.get("convert_to"),
        checks=tuple(known.get("checks", [])),
        requires=tuple(known.get("requires", [])),
        extra=extra,
    )


def _check_graph(types: Mapping[str, TypeSpec], problems: list[str]) -> None:
    for t in types.values():
        for rel in ("is_a", "convert_to"):
            target = getattr(t, rel)
            if target is not None and target not in types:
                near = difflib.get_close_matches(target, list(types), n=1)
                hint = f" — 가까운 이름: {near[0]}" if near else ""
                problems.append(f"types.{t.name}.{rel} = {target!r}: 사전에 없는 타입{hint}")
    for start in types:
        seen = [start]
        cur = types[start].is_a
        while cur is not None and cur in types:
            if cur in seen:
                if cur == start:
                    problems.append(f"is_a 순환: {' → '.join([*seen, cur])}")
                break
            seen.append(cur)
            cur = types[cur].is_a


def load_types(path: Path | None = None, *, strict: bool = False) -> TypeRegistry:
    p = Path(path) if path is not None else default_types_path()
    problems: list[str] = []
    types: dict[str, TypeSpec] = {}
    exists = p.is_file()
    if not exists:
        problems.append(f"타입 사전이 없음: {p}")
    else:
        try:
            with open(p, "rb") as f:
                doc = tomllib.load(f)
        except tomllib.TOMLDecodeError as e:
            doc = {}
            problems.append(f"{p}: TOML 문법 오류 — {e}")
        table = doc.get("types", {})
        if not isinstance(table, Mapping):
            problems.append(f"{p}: [types] 가 표가 아님")
            table = {}
        for name, raw in table.items():
            if not isinstance(raw, Mapping):
                problems.append(f"types.{name}: 표가 아님 (값 {raw!r})")
                continue
            _parse_entry(name, raw, types, problems)
        _check_graph(types, problems)
    reg = TypeRegistry(types=types, source=str(p), exists=exists, problems=tuple(problems))
    if strict and problems:
        raise ConfigError("타입 사전 문제:\n  " + "\n  ".join(problems))
    return reg


@lru_cache(maxsize=1)
def default_registry() -> TypeRegistry:
    """패키지 타입 사전(관대 모드). 문제는 `.problems` 에 담긴다."""
    return load_types()


# ── 도구 선언: 선택 산출물(R1)·선택 parent(R2) ───────────────────────────────

#: `[[produces]].when` 이 받는 조건 — 닫힌 목록. 값 = `[adapters]` 의 목록 키, 대상 = 그 run 의 파라미터 `adapter`.
WHEN_KEYS = ("adapter_in",)
WHEN_PARAM = "adapter"
#: `[[produces]].provenance_rule` 의 닫힌 목록(R9). 없으면 static.
PROVENANCE_RULES = ("static", "record_origin")
#: 선언과 다르게 동작한 도구 — 사용자가 값을 고쳐 풀 일이 아니다.
TOOL_DEFECT = "도구 결함 — 실행 기록 폴더(status.json·로그)를 붙여 저장소 이슈로"
_PARENT_KEYS = ("role", "from", "carries_rights", "optional")
#: status.json 최상위의 예약 키 — 산출 역할 이름이 이것과 겹치면 경로 키와 갈리지 않는다(spine.md §5.4).
STATUS_RESERVED = ("state", "error_type", "exit_code", "cached", "seconds", "failures", "traceback", "sample", "message")


@dataclass(frozen=True)
class ConsumeDecl:
    type: str
    role: str
    required: bool = True
    carries_rights: bool = False
    action: str | None = None   # 권리 행위 하나(선택) — spine 이 실행 전에 목적 검사(§5.8)
    many: bool = False          # 한 역할에 참조 여럿(vertical-slice §A11 S2) — 파라미터는 [{ref, content_id, path}, …]
    commands: tuple[str, ...] = ()                  # 이 입력을 받는 명령(S4, 비면 모든 명령)
    actions: tuple[tuple[str, str], ...] = ()       # 명령별 행위 `action = {<명령> = "<행위>"}`(S4)

    def takes(self, command: str | None) -> bool:
        return command is None or not self.commands or command in self.commands

    def action_for(self, command: str | None) -> str | None:
        return dict(self.actions).get(command, self.action) if self.actions else self.action


@dataclass(frozen=True)
class ParentDecl:
    role: str            # manifest parents[].role 로 적히는 이름
    source_role: str     # 그 parent 가 되는 산출물의 역할(`from`) — 같은 실행의 [[produces]] 또는 [[consumes]] 역할
    carries_rights: bool = False
    optional: bool = False


@dataclass(frozen=True)
class ProduceDecl:
    type: str
    role: str
    optional: bool = False
    adapter_in: str | None = None   # when = { adapter_in = "<[adapters] 목록 키>" }
    parents: tuple[ParentDecl, ...] = ()
    #: manifest provenance_class 를 정하는 법(R9): static = 선언 값 그대로, record_origin = 생산자가 기록의 출처에서 유도
    provenance_rule: str = "static"
    #: 이 역할을 내는 도구 명령들(`[[produces]].commands`, 비면 모든 명령 — spine.md §5.1)
    commands: tuple[str, ...] = ()


@dataclass(frozen=True)
class ToolDecl:
    name: str
    source: str
    produces: tuple[ProduceDecl, ...]
    consumes: tuple[str, ...]                       # 소비 역할
    adapters: Mapping[str, tuple[str, ...]]         # [adapters] 의 문자열 목록들
    problems: tuple[str, ...] = ()
    #: when 목록에 들었지만 `[parameters].adapter.enum` 에 없는 이름(목록 키 → 이름들). 파라미터 표가 아직 다시 생성되지
    #: 않은 알려진 공백일 수 있어 problems 와 가른다 — strict 로도 막지 않고, 계약 시험·화면이 보고한다.
    unregistered: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    #: `[parameters]` 의 키(파라미터 이름) — spine 이 넣는 파라미터(R6 register_only)가 선언에 있는지 본다.
    parameters: tuple[str, ...] = ()
    limit_doc: str | None = None    # [parameters].limit 의 doc — 표본 옵션의 뜻을 화면에(vertical-slice §A3)
    compatible_from: int | None = None   # [compat].compatible_from — 이 판 이상의 옛 산출물은 도구 판·코드 판이 달라도 「끝남(호환)」(runner 낡음 판정)
    compat_commands: tuple[str, ...] = ()   # [compat].commands — 있으면 호환은 그 명령의 run 에만 적용(없으면 도구 전체, D2-0422)
    sample_rows: bool = False      # [parameters].sample 이 행 단위(rows_per_file)를 받는 선언인가 — 표본 옵션 안내 글자만 정함(받는지 거르는 일은 도구 precheck)
    # ── spine 실행 쪽이 읽는 선언(노출만, 해석은 읽는 모듈) ──
    tool_version: str | None = None
    contract_version: int | None = None
    determinism: str | None = None
    seeded: bool | None = None
    entry: str | None = None
    params_model: str | None = None
    image: str | None = None        # [tool].image — 인터프리터는 pmodel.toml [images."<image>"](vertical-slice §A11 S3)
    commands: tuple[str, ...] = ()
    dev_commands: tuple[str, ...] = ()
    cache_ignore: tuple[str, ...] = ()
    source_include: tuple[str, ...] = ()
    run_protocol: int | None = None
    approval_param: str | None = None   # [run].approval_param — 전체 실행 전 사람 승인 값을 받는 파라미터(§5.18.5)
    sample_only_params: tuple[str, ...] = ()  # [run].sample_only_params — 표본 없는 run 의 run_key 에서만 뺌(§5.18.6 E3)
    external_engine: bool = False       # [engines] 에 builtin 이 아닌 엔진 — 지름길 예외(§5.18.6 E2)
    engine_images: Mapping[str, str] = field(default_factory=dict)   # [engines.<이름>].image — 도구 본체를 그 엔진 이미지로 띄움(`environment` 가 있는 엔진은 하위 프로세스 환경이라 뺌)
    engine_default: str | None = None   # [parameters].engine.default — 레시피가 engine 을 안 줄 때 도구가 쓰는 값
    network_commands: tuple[str, ...] = ()   # `[commands.<명령>] network = true` 로 선언한 명령 — 그 명령만 네트워크 단계에서 오프라인 env 를 벗음(D2-0391 ④)
    measures: tuple[str, ...] = ()
    errors: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    consume_decls: tuple[ConsumeDecl, ...] = ()

    def image_for(self, params: Mapping[str, Any]) -> str | None:
        """실행 이미지 — 파라미터 `engine`(없으면 도구 기본값)이 [engines.<값>].image 를 갖고 있으면 그것, 아니면 [tool].image."""
        eng = params.get("engine", self.engine_default)
        return self.engine_images.get(eng, self.image) if isinstance(eng, str) else self.image

    def uses_network(self, command: str | None) -> bool:
        """그 명령이 네트워크를 쓴다고 선언했나 — 선언 없음 = 오프라인(닫힌 쪽이 기본)."""
        return command in self.network_commands

    def produce(self, role: str) -> ProduceDecl:
        for p in self.produces:
            if p.role == role:
                return p
        raise KeyError(f"{self.name}: [[produces]] 에 없는 역할 {role!r} (있는 역할: {', '.join(self.roles())})")

    def roles(self) -> list[str]:
        return [p.role for p in self.produces]

    def is_produced(self, role: str, params: Mapping[str, object], *, command: str | None = None) -> bool:
        """이 run(파라미터·명령)에서 그 역할의 산출물이 생기나 — 데이터가 아니라 선언과 어댑터 이름만으로 정한다(R1).
        command None = 명령을 보지 않음(옛 호출부)."""
        p = self.produce(role)
        if command is not None and p.commands and command not in p.commands:
            return False
        if p.adapter_in is None:
            return True
        adapter = params.get(WHEN_PARAM)
        if not isinstance(adapter, str) or not adapter:
            raise ValueError(
                f"{self.name}: 역할 {role!r} 은 when.adapter_in = {p.adapter_in!r} 로 정해지는데 "
                f"파라미터 {WHEN_PARAM!r} 가 없다(값 {adapter!r}) — sources.toml 의 그 원천 항목에 adapter 를 적는다"
            )
        if not any(adapter in xs for xs in self.adapters.values()):
            known = sorted({a for xs in self.adapters.values() for a in xs})
            raise ValueError(f"{self.name}: 어댑터 {adapter!r} 가 [adapters] 의 어느 목록에도 없다 — 등록된 이름만 쓴다"
                             f"(등록된 이름: {', '.join(known) or '없음'})")
        return adapter in self.adapters.get(p.adapter_in, ())

    def roles_for(self, params: Mapping[str, object], *, command: str | None = None) -> list[str]:
        """그 run 에서 생기는 역할 목록(선언 순서). 레시피 outputs 키 집합·postcheck·status 가 이것과 맞춘다."""
        return [p.role for p in self.produces if self.is_produced(p.role, params, command=command)]

    def check_produced(self, params: Mapping[str, object], produced: Iterable[str], *, command: str | None = None) -> list[str]:
        """실행 뒤(postcheck): 생겨야 할 역할이 다 생겼고 생기면 안 되는 역할이 생기지 않았나. 빈 목록 = 맞음.

        어긋나면 사용자가 고칠 값이 아니라 도구가 선언과 다르게 동작한 것이다 — 문구가 다음 행동(도구 관리자에게)을 적는다.
        """
        want = self.roles_for(params, command=command)
        got = list(dict.fromkeys(produced))
        out = []
        for r in want:
            if r not in got:
                p = self.produce(r)
                why = f"when.adapter_in = {p.adapter_in!r} 목록에 {params.get(WHEN_PARAM)!r} 가 들어 있음" if p.adapter_in else "선택 산출물이 아님"
                out.append(f"{self.name}: 역할 {r!r} 의 산출물이 없음 — {why}. {TOOL_DEFECT}")
        for r in got:
            if r not in want:
                out.append(f"{self.name}: 이 run 에서 생기지 않아야 할 역할 {r!r} 의 산출물이 생김. {TOOL_DEFECT}")
        return out

    def parents_for(self, role: str, available: Mapping[str, str]) -> list[dict[str, str]]:
        """manifest parents — `available` = 역할 → content_id(같은 실행에서 생긴 산출물과 입력).

        선택 parent(R2)는 그 역할의 산출물이 있으면 적고 없으면 적지 않는다. 필수 parent 가 없으면 멈춘다.
        """
        out = []
        missing = []
        for par in self.produce(role).parents:
            cid = available.get(par.source_role)
            if cid is None:
                if not par.optional:
                    missing.append(par.source_role)
                continue
            out.append({"role": par.role, "content_id": cid})
        if missing:
            raise ValueError(f"{self.name}: 역할 {role!r} 의 필수 parent 가 없다: {', '.join(missing)}")
        return out


def _parse_produces(doc: Mapping[str, Any], adapters: Mapping[str, tuple[str, ...]],
                           registry: TypeRegistry | None, problems: list[str]) -> list[ProduceDecl]:
    raw = doc.get("produces", [])
    if not isinstance(raw, list):
        problems.append("[[produces]] 는 표 배열이어야 함")
        return []
    out: list[ProduceDecl] = []
    for i, it in enumerate(raw):
        at = f"[[produces]][{i}]"
        if not isinstance(it, Mapping):
            problems.append(f"{at}: 표가 아님")
            continue
        ty, role = it.get("type"), it.get("role")
        if not isinstance(ty, str) or not ty:
            problems.append(f"{at}: type 이 없음")
            ty = ""
        elif registry is not None and registry.exists and not registry.has(ty):
            problems.append(f"{at}: type={ty!r} 가 타입 사전에 없음")
        if not isinstance(role, str) or not role:
            problems.append(f"{at}: role 이 없음")
            continue
        at = f"[[produces]] {role}"
        opt = it.get("optional", False)
        if not isinstance(opt, bool):
            problems.append(f"{at}: optional 은 true|false (값 {opt!r})")
            opt = False
        when = it.get("when")
        adapter_in = None
        if when is not None:
            if not isinstance(when, Mapping) or set(when) != {"adapter_in"}:
                near = [k for k in (when if isinstance(when, Mapping) else {}) if k not in WHEN_KEYS]
                problems.append(f"{at}: when 은 {{ adapter_in = \"<[adapters] 목록 키>\" }} 꼴이어야 함(모르는 키 {near}, 값 {when!r})")
            else:
                adapter_in = when["adapter_in"]
                if adapter_in not in adapters:
                    hint = difflib.get_close_matches(str(adapter_in), list(adapters), n=1)
                    problems.append(f"{at}: when.adapter_in = {adapter_in!r} 가 [adapters] 의 목록 키가 아님"
                                    + (f" — {hint[0]!r} 인가?" if hint else f" (목록 키: {sorted(adapters)})"))
                    adapter_in = None
        if opt and when is None:
            problems.append(f"{at}: optional = true 인데 when 이 없다 — 언제 생기는지 선언이 정해야 함")
        if when is not None and not opt:
            problems.append(f"{at}: when 이 있는데 optional = true 가 아니다")
        parents: list[ParentDecl] = []
        rp = it.get("parents", [])
        if not isinstance(rp, list):
            problems.append(f"{at}: parents 는 표 배열이어야 함")
            rp = []
        for j, par in enumerate(rp):
            if not isinstance(par, Mapping):
                problems.append(f"{at}: parents[{j}] 가 표가 아님")
                continue
            for k in par:
                if k not in _PARENT_KEYS:
                    hint = difflib.get_close_matches(str(k), _PARENT_KEYS, n=1)
                    problems.append(f"{at}: parents[{j}] 의 모르는 키 {k!r}" + (f" — {hint[0]!r} 인가?" if hint else ""))
            prole, src = par.get("role"), par.get("from")
            if not isinstance(prole, str) or not prole or not isinstance(src, str) or not src:
                problems.append(f"{at}: parents[{j}] 는 role·from 문자열이 있어야 함 (값 {dict(par)!r})")
                continue
            flags = {k: par.get(k, False) for k in ("carries_rights", "optional")}
            for k, v in flags.items():
                if not isinstance(v, bool):
                    problems.append(f"{at}: parents[{j}].{k} 는 true|false (값 {v!r})")
                    flags[k] = False
            parents.append(ParentDecl(prole, src, flags["carries_rights"], flags["optional"]))
        rule = it.get("provenance_rule", "static")
        if rule not in PROVENANCE_RULES:
            problems.append(f"{at}: provenance_rule = {rule!r} — {' | '.join(PROVENANCE_RULES)} 중 하나(없으면 static)")
            rule = "static"
        cmds = it.get("commands", [])
        if not isinstance(cmds, list) or not all(isinstance(c, str) and c for c in cmds):
            problems.append(f"{at}: commands 는 [tool].commands 의 이름 목록 (값 {cmds!r})")
            cmds = []
        out.append(ProduceDecl(ty, role, opt, adapter_in, tuple(parents), rule, tuple(cmds)))
    return out


def _check_lineage(decl_produces: list[ProduceDecl], consumes: list[str],
                   adapters: Mapping[str, tuple[str, ...]], problems: list[str], all_cmds: tuple[str, ...] = ()) -> None:
    """선택 산출물·선택 parent 가 서로 맞는지 정적으로 판정(어댑터 이름만으로)."""
    by_role = {p.role: p for p in decl_produces}
    universe = sorted({a for xs in adapters.values() for a in xs})

    def when_set(p: ProduceDecl) -> set[str] | None:  # None = 언제나
        return None if p.adapter_in is None else set(adapters.get(p.adapter_in, ()))

    for p in decl_produces:
        for par in p.parents:
            at = f"[[produces]] {p.role}: parent {par.role!r}(from {par.source_role!r})"
            if par.source_role == p.role:
                problems.append(f"{at} 가 자기 자신을 가리킴")
                continue
            src = by_role.get(par.source_role)
            if src is None:
                if par.source_role not in consumes:
                    problems.append(f"{at}: from 이 [[produces]]·[[consumes]] 의 역할이 아니다")
                continue
            if src.commands and not set(p.commands or all_cmds) <= set(src.commands):
                problems.append(f"{at}: 다른 명령({', '.join(src.commands)})의 역할을 parent 로 가리킴 — 같은 실행에서 생기지 않음")
                continue
            have, need = when_set(src), when_set(p)
            if par.optional:
                if have is None:
                    problems.append(f"{at}: optional = true 인데 그 역할은 언제나 생긴다 — optional 을 지움")
                continue
            if have is None:
                continue
            gap = sorted((set(universe) if need is None else need) - have)
            if gap:
                problems.append(f"{at}: 필수 parent 인데 이 어댑터들에서는 생기지 않음 {gap} — "
                                "parent 를 optional = true 로 하거나 when 목록을 맞춤")


def _strs(v: Any) -> tuple[str, ...]:
    return tuple(x for x in v if isinstance(x, str)) if isinstance(v, list) else ()


def _run_fields(doc: Mapping[str, Any], problems: list[str]) -> dict[str, Any]:
    """spine 실행 쪽이 읽는 선언(§5.1). 모양이 틀린 값은 문제로 올리고 None 으로 둔다(조용히 기본값을 채우지 않음)."""
    t, run = doc.get("tool") if isinstance(doc.get("tool"), Mapping) else {}, doc.get("run") or {}
    proto, ap = (run.get("protocol"), run.get("approval_param")) if isinstance(run, Mapping) else (None, None)
    sop = run.get("sample_only_params") if isinstance(run, Mapping) else None
    params_tbl = doc.get("parameters") if isinstance(doc.get("parameters"), Mapping) else {}
    if isinstance(run, Mapping) and (set(run) - {"protocol", "approval_param", "sample_only_params"} or (proto is not None and (type(proto) is not int or proto < 1))):
        problems.append(f"[run] 은 protocol·approval_param·sample_only_params 만 받음 (값 {dict(run)!r})")
        proto = None
    if ap is not None and (not isinstance(ap, str) or ap not in params_tbl or ap not in _strs(t.get("cache_ignore"))):
        problems.append(f"[run].approval_param = {ap!r} — [parameters] 에 있고 [tool].cache_ignore 에도 있는 파라미터 이름이어야 함(승인 값이 run_key·본문에 들지 않게)")
        ap = None
    if sop is None:
        sop_t: tuple[str, ...] = ()
    elif not isinstance(sop, list) or not sop or len(set(sop)) != len(sop) or any(type(x) is not str or x not in params_tbl for x in sop):
        problems.append(f"[run].sample_only_params = {sop!r} — [parameters] 에 있는 이름을 담은 목록(표본 없는 run 의 run_key 에서만 뺌)")
        sop_t = ()
    else:
        sop_t = tuple(sop)
    eng = doc.get("engines")
    external = isinstance(eng, dict) and any(k != "builtin" for k in eng)
    eimg = {k: v["image"] for k, v in eng.items() if isinstance(v, Mapping) and isinstance(v.get("image"), str) and "environment" not in v} if isinstance(eng, dict) else {}
    edef = (params_tbl.get("engine") or {}).get("default") if isinstance(params_tbl.get("engine"), Mapping) else None
    cons: list[ConsumeDecl] = []
    tcmds = _strs(t.get("commands"))
    net = _network_commands(doc.get("commands"), tcmds, problems)
    for i, c in enumerate(doc.get("consumes") or []):
        if not isinstance(c, Mapping) or not c.get("role"):
            continue
        at, act, cmds = f"[[consumes]][{i}]", c.get("action"), c.get("commands")
        acts = act if isinstance(act, Mapping) else {}
        if bad := [a for a in ([act] if act is not None and not acts else acts.values()) if a not in RIGHT_ACTIONS]:
            problems.append(f"{at}.action = {bad[0]!r} — 권리 행위 {len(RIGHT_ACTIONS)}개 중 하나({', '.join(RIGHT_ACTIONS)}) 또는 {{<명령> = \"<행위>\"}}")
        if cmds is not None and (not isinstance(cmds, list) or not cmds or set(_strs(cmds)) - set(tcmds) or len(_strs(cmds)) != len(cmds)):
            problems.append(f"{at}.commands = {cmds!r} — [tool].commands({', '.join(tcmds)})의 이름을 담은 비지 않은 목록")
        if bad := sorted(set(acts) - set(tcmds)):
            problems.append(f"{at}.action 표의 명령 {bad} 가 [tool].commands 에 없음")
        if "many" in c and type(c["many"]) is not bool:
            problems.append(f"{at}.many = {c['many']!r} — true 또는 false")
        cons.append(ConsumeDecl(str(c.get("type", "")), str(c["role"]), c.get("required", True) is not False,
                                c.get("carries_rights") is True, act if act in RIGHT_ACTIONS else None, c.get("many") is True,
                                _strs(cmds), tuple((k, v) for k, v in acts.items() if v in RIGHT_ACTIONS)))
    errs, cv = doc.get("errors") or {}, t.get("contract_version")
    cf, cf_cmds = _compat_from(doc.get("compat"), cv, tcmds, problems)
    return {"compatible_from": cf, "compat_commands": cf_cmds, "tool_version": t.get("version"), "contract_version": cv if type(cv) is int else None,
            **{k: t.get(k) for k in ("determinism", "seeded", "entry", "params_model", "image")},
            **{k: _strs(t.get(k)) for k in ("commands", "dev_commands", "cache_ignore")},
            "source_include": _strs((doc.get("source") or {}).get("include")), "run_protocol": proto, "approval_param": ap,
            "sample_only_params": sop_t, "external_engine": external, "engine_images": eimg,
            "engine_default": edef if isinstance(edef, str) else None, "network_commands": net,
            "measures": _strs((doc.get("measures") or {}).get("names")),
            "errors": {k: v for k, v in errs.items() if isinstance(v, Mapping)} if isinstance(errs, Mapping) else {},
            "consume_decls": tuple(cons)}


def _network_commands(tbl: Any, tcmds: tuple[str, ...], problems: list[str]) -> tuple[str, ...]:
    """`[commands.<명령>]` 표 — 명령마다 `network = true | false` 하나만(D2-0391 ④). 명령 이름은 [tool].commands 안, 틀린 모양은 문제로(조용히 무시하지 않음)."""
    if tbl is None:
        return ()
    if not isinstance(tbl, Mapping):
        problems.append(f"[commands] 는 명령마다 표 — [commands.<명령>] network = true | false (값 {tbl!r})")
        return ()
    out = []
    for c, v in tbl.items():
        if c not in tcmds:
            problems.append(f"[commands.{c}] 가 [tool].commands({', '.join(tcmds)})에 없음")
        elif not isinstance(v, Mapping) or set(v) != {"network"} or type(v["network"]) is not bool:
            problems.append(f"[commands.{c}] 는 network = true | false 하나만 받음 (값 {v!r})")
        elif v["network"]:
            out.append(c)
    return tuple(out)


def _compat_from(compat: Any, cv: Any, tcmds: tuple[str, ...], problems: list[str]) -> tuple[int | None, tuple[str, ...]]:
    """tool.toml `[compat] compatible_from = N [, commands = ["<명령>", …]]` — 출력 규칙을 바꾸지 않은 가장 옛 계약 판. 정수 1 이상이고 자기 contract_version 이하여야 한다.
    `commands` 가 있으면 호환은 그 명령의 run 에만 적용(D2-0422) — [tool].commands 안의 이름을 담은 비지 않은 목록. 없으면 도구 전체. 선언이 없으면 (None, ())(호환 없음)."""
    n = compat.get("compatible_from") if isinstance(compat, Mapping) else None
    if compat is None:
        return None, ()
    ok = isinstance(compat, Mapping) and {"compatible_from"} <= set(compat) <= {"compatible_from", "commands"} and type(n) is int and n >= 1 and not (type(cv) is int and n > cv)
    if not ok:
        problems.append(f"[compat] 은 compatible_from = <1 이상 정수, 자기 contract_version({cv!r}) 이하> 와 선택 commands 만 받음 (값 {compat!r})")
        return None, ()
    cmds = compat.get("commands")
    if cmds is None:
        return n, ()
    if not isinstance(cmds, list) or not cmds or len(_strs(cmds)) != len(cmds) or len(set(cmds)) != len(cmds) or set(cmds) - set(tcmds):
        problems.append(f"[compat].commands = {cmds!r} — [tool].commands({', '.join(tcmds)})의 이름을 담은 비지 않은 목록")
        return None, ()
    return n, tuple(cmds)


def _takes_rows(sample_decl: Any) -> bool:
    """`[parameters].sample` 의 선언(one_of 꼴 목록 또는 fields)에 rows_per_file 키가 있나."""
    if not isinstance(sample_decl, Mapping):
        return False
    forms = [*(sample_decl.get("one_of") or []), sample_decl.get("fields") or {}]
    return any(isinstance(f, Mapping) and "rows_per_file" in f for f in forms)


def load_tool(path: Path, registry: TypeRegistry | None = None, *, strict: bool = False) -> ToolDecl:
    """tool.toml 의 산출·소비·어댑터 목록을 읽는다. 문제는 `.problems`(strict 면 ConfigError)."""
    p = Path(path)
    problems: list[str] = []
    try:
        with open(p, "rb") as f:
            doc = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise ConfigError(f"tool.toml 을 읽지 못함: {p} — {e}") from e
    name = doc.get("tool", {}).get("name") if isinstance(doc.get("tool"), Mapping) else None
    if not isinstance(name, str) or not name:
        problems.append("[tool].name 이 없음")
        name = p.parent.name
    adapters: dict[str, tuple[str, ...]] = {}
    for k, v in (doc.get("adapters") or {}).items():
        if isinstance(v, list) and all(isinstance(x, str) and x for x in v):
            adapters[k] = tuple(v)
            dup = sorted({x for x in v if v.count(x) > 1})
            if dup:
                problems.append(f"[adapters].{k}: 이름 중복 {dup}")
    consumes = [c.get("role") for c in doc.get("consumes", []) if isinstance(c, Mapping) and c.get("role")]
    produces = _parse_produces(doc, adapters, registry, problems)
    roles = [x.role for x in produces]
    dup = sorted({r for r in roles if roles.count(r) > 1})
    if dup:
        problems.append(f"[[produces]] 역할 중복: {dup}")
    if dup := sorted({r for r in consumes if consumes.count(r) > 1}):
        problems.append(f"[[consumes]] 역할 중복: {dup} — 명령마다 다른 입력은 한 항목의 commands·action 표로")
    if clash := sorted(set(roles) & set(STATUS_RESERVED)):
        problems.append(f"[[produces]] 역할 {clash} 가 status.json 예약 키({', '.join(STATUS_RESERVED)})와 겹침 — 역할 이름을 바꿈")
    run_fields = _run_fields(doc, problems)
    _check_lineage(produces, consumes, adapters, problems, run_fields["commands"])
    for x in produces:
        if bad := [c for c in x.commands if c not in run_fields["commands"]]:
            problems.append(f"[[produces]] {x.role}: commands {bad} 가 [tool].commands 에 없음")
    params_table = doc.get("parameters") or {}
    if not isinstance(params_table, Mapping):
        problems.append("[parameters] 가 표가 아님")
        params_table = {}
    enum = (params_table.get(WHEN_PARAM) or {}).get("enum")
    unregistered: dict[str, tuple[str, ...]] = {}
    if isinstance(enum, list):
        for key in sorted({x.adapter_in for x in produces if x.adapter_in}):
            gap = tuple(a for a in adapters.get(key, ()) if a not in enum)
            if gap:
                unregistered[key] = gap
    decl = ToolDecl(name=name, source=str(p), produces=tuple(produces), consumes=tuple(consumes),
                    adapters=adapters, problems=tuple(problems), unregistered=unregistered,
                    parameters=tuple(params_table), limit_doc=(params_table.get("limit") or {}).get("doc")
                    if isinstance(params_table.get("limit"), Mapping) else None, sample_rows=_takes_rows(params_table.get("sample")), **run_fields)
    if strict and problems:
        raise ConfigError(f"{p}: 도구 선언 문제:\n  " + "\n  ".join(problems))
    return decl
