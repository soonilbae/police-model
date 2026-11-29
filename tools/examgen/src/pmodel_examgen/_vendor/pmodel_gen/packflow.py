# vendored from: packages/pmodel-gen/src/pmodel_gen/packflow.py
# sha256: 259925749d610f0c0ca767eb08704d7eb9a6214bc5dc54a8650cc3eaa46f70e7
# SPDX-License-Identifier: Apache-2.0
"""묶음 구동 흐름 — 묶음 선언·등록된 플러그인만으로 단위 하나를 끝까지 돌린다(엔진 설계 §E3.1·§E3.2·§E4·§E5).

칸 조합은 `pack.yaml` 이 선언하고 순서는 이 모듈이 고정한다:

    units → assign → context → generate(단계 s, 후보 n 개) → check → rewrite(c1) → select → solve → verify → filter → judge → rewrite(c2) → record
    (run 끝) probe

- `generate` 단일 호출 구조 출력 또는(`loop.gen` 이 켜지면) 도구 반복 — 단계 여럿·후보 n 개 · `check` 엔진 내장 `c1.*` + 묶음 `checks.yaml` 의 검사(단계별, 이름으로 골라 부름)
- `rewrite` C1 탈락·판정 탈락 → 피드백 플러그인 글로 **새 요청**(생성 공통 §G3 — 마지막 단계의 단위당 생성 바퀴 합계 2) · `select` 후보 고르기 〔GE7·GE32〕
- `solve` 질문을 모델이 풂(역할 `judge`|`solver`, 모델 여럿 × k 회) → `verify` 검증기 대조 → `filter` 풀이 묶음으로 거름 → `judge` 점검표 구조 출력 판정 + 코드가 인용 재대조
- `probe` 판정 통과분을 `breaker` 플러그인으로 망쳐 같은 판정 칸으로 다시 판정 · `record` 플러그인이 산출 레코드·단위 장부 부가 칸을 지음
- 모델 칸은 켠 곳에서만 `ToolLoopRunner`(기본 `own`) 뒤의 도구 반복으로 돈다(`loop.<칸>`)

**플러그인은 모두 첫 인자로 `PluginCtx` 를 받는다** — 그 단위가 볼 수 있는 읽기 전용 자료(`params`·`shared`(도구가 준 실행 전체 자료)·`unit`·`axes`·`assignment`·`state`)만 담는다.
프로토콜: `assign(ctx)` → 축 값 · `context(ctx, cell, text)` → 프롬프트 자리 값 · `check(ctx, draft, args)` → `CheckOne` · `select(ctx, cands)` → 정렬 열쇠(`Scored` 가능) ·
`feedback(ctx, report, attempt)` → 글|None · `llm_tool(ctx)` → `ToolSpec`|None · `verify(answer, expected, args)`(검증기 표) · `filter(ctx, results, args)` → `FilterResult` ·
`breaker(ctx, text, per_kind)` → (갈래, 망친 글)|None · `record(ctx, outcome)` → 레코드 목록 ·
`judge_check(ctx, structured, cell)` → 탈락 이름|None(gc-14) · `judge_decide(ctx, structured, judge_result, cell)` → 최종 결과(`pass`|탈락 이름)|None(gc-16 — None 이면 옛 길).

gc-16 단계 반복 표 `steps[].votes: k`: 첫 호출이 그 단계 검사를 통과하면 같은 요청 바이트로 k − 1 번 더 부르고(배정 `vote_assignment` — 시드만 다름),
구조 출력 묶음을 `ctx.state.memo["votes"][<단계>]` 에 둔다(검사·판정 결정 플러그인이 읽음). 반복 호출에도 내장 항목(c1.*)을 돌린다. 선언 없는 단계는 옛 동작.
"""

from __future__ import annotations

import asyncio
import copy
import string
import unicodedata
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from .canon import sha_hex
from .cells.judge import (
    JUDGE_SAMPLING,
    JudgeResult,
    c1_summary_text,
    check_judge,
    check_judge_snapped,
)
from .cells.single import run_single
from .cells.tool_loop import LoopSpec, OwnLoopRunner, ToolLoopRunner, ToolSpec
from .cleanup import clean_generated, is_empty_form, is_refusal, think_leak
from .errors import AuthFailure, GenError, TransportFailure
from .factcheck import fix_fullwidth
from .flow import C1Result, GenAttempt, JudgeOutcome, UnitOutcome, run_state_machine
from .ledger import CallCtx, CallLedger
from .measures import pct
from .pack import Pack, compose, render, system_prompt
from .registry import Resolved

#: 이 흐름이 아는 칸(`pack.yaml flow` 키) — 그 밖 칸은 선언 검사가 이미 거부한다(`pack.CELL_NAMES`)
SUPPORTED_CELLS = (
    "generate",
    "check",
    "rewrite",
    "select",
    "solve",
    "verify",
    "filter",
    "judge",
    "probe",
)
#: 엔진 내장 C1 항목(언제나 켜짐 — 표 순서 = 이 순서)
BUILTIN_C1 = (
    "c1.form_parse",
    "c1.refusal",
    "c1.empty_form",
    "c1.think_leak",
    "c1.truncated",
    "c1.call_limit",
)
#: 이 항목이 걸리면 그 글에는 묶음 검사를 돌리지 않는다(지금 두 도구와 같은 규칙 — 생각 샘은 아님)
_HARD_SKIP_CHECKS = frozenset(
    {"c1.form_parse", "c1.refusal", "c1.empty_form", "c1.call_limit", "c1.truncated"}
)


@dataclass(frozen=True)
class PackUnit:
    """플러그인 `units` 가 내는 단위 — 한 입력 조각(또는 한 문항 자리). 도구는 자기 단위 타입을 써도 된다(`id`·`text` 만 있으면 됨 —
    `assignment`·`expected`·`verify_args`·`sha256` 은 있으면 읽음)."""

    id: str
    sha256: str
    text: str
    stratum: str = ""
    meta: Mapping[str, Any] = field(default_factory=dict)
    skip_reason: str | None = None
    assignment: str | None = None
    expected: Any = None
    verify_args: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Draft:
    """한 단계의 생성 결과 — check 플러그인이 받는 꼴(구조 출력 객체와 정리한 글)."""

    step: str
    fields: Mapping[str, Any] | None
    text: str
    attempt: int
    cand: int = 0
    finish_reason: str | None = None
    call_key: str | None = None


@dataclass(frozen=True)
class CheckOne:
    """검사 하나의 결과 — `passed` None = 재지 못함(skip). `note` = 탈락시키지 않고 판정 요약에만 알리는 기록만 지적."""

    check: str
    passed: bool | None
    detail: Any = ""
    span: tuple[int, int] | None = None
    note: str | None = None


@dataclass(frozen=True)
class Scored:
    """`select` 플러그인이 정렬 열쇠와 함께 후보 장부에 남길 값(예: 다양성)을 낼 때 쓰는 꼴."""

    key: tuple[Any, ...]
    info: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class FilterResult:
    """`filter` 플러그인의 결과 — `keep` 거짓이면 단위는 `check_failed{stage: filter, reasons: [f.<reason>]}`."""

    keep: bool
    pass_rate: float | None = None
    reason: str = ""


@dataclass
class SolveResult:
    """풀이 한 번 — 모델·k·답·검증 결과(`match`·`score`)와 호출 열쇠."""

    model: str
    k: int
    answer: str | None
    match: bool
    score: float | None = None
    detail: Any = None
    call_keys: list[str] = field(default_factory=list)
    transport: bool = False


@dataclass
class Cand:
    """n 후보 가운데 하나 — 생성 결과·정리한 글·C1 결과."""

    j: int
    g: GenAttempt
    text: str
    c1: C1Result


@dataclass
class UnitState:
    """한 단위의 칸 사이 상태 — 칸은 이것만 읽고 쓴다(D2-0048). 플러그인이 읽는 부분은 읽기 전용으로 친다."""

    text: str | None = None  # 마지막 시도의 정리한 글(탈락해도 남음)
    attempt: int = -1  # 마지막 C1 을 돈 시도 번호
    c1: C1Result | None = None  # 판정 칸에 넘기는 1차 결과(probe 에서는 None)
    step: str | None = None
    slots: dict[str, Any] = field(default_factory=dict)  # 앞 단계 결과 → 뒤 단계 프롬프트 자리
    nbest: dict[str, Any] | None = None
    steps: dict[str, str] = field(default_factory=dict)
    solves: list[SolveResult] = field(default_factory=list)
    memo: dict[Any, Any] = field(
        default_factory=dict
    )  # 플러그인이 같은 단위 안에서 쓰는 작은 캐시(예: 합쳐 돌리는 검사 결과)
    checked: bool = False  # 마지막 C1 이 묶음 검사까지 돌았나(내장 항목이 걸리면 안 돎)


@dataclass
class PluginCtx:
    """플러그인이 받는 읽기 전용 자료.

    단위 흐름 안에서는 `rt`(실행 입력)·`unit`·`axes`·`assignment`·`state` 가 모두 있다. **단위를 짓는 자리**(`units` 플러그인 — 입력을 읽은 직후, 호출 장부·실행 환경이 생기기 전)에서는
    `PluginCtx.for_build(params)` 로 만든 것을 준다: `rt`·`unit`·`state` 는 None, `params` 만 읽을 수 있다(엔진 설계 §E5.1 〔판 3〕 — `units` 도 첫 인자는 `PluginCtx`)."""

    rt: PackRuntime | None
    unit: Any
    axes: Mapping[str, str]
    assignment: str
    state: UnitState | None
    build_params: Any = None

    @classmethod
    def for_build(cls, params: Any) -> PluginCtx:
        """단위 짓기 자리용 — 파라미터만 있는 맥락."""
        return cls(rt=None, unit=None, axes={}, assignment="", state=None, build_params=params)

    @property
    def params(self) -> Any:
        return self.rt.params if self.rt is not None else self.build_params

    @property
    def shared(self) -> Any:
        return self.rt.shared if self.rt is not None else None

    @property
    def enabled(self) -> frozenset[str]:
        """이 단계에서 탈락시키는 검사 이름(`always` ∪ `modes_from` 이 고른 것) — 합쳐 돌리는 검사 플러그인이 모드를 알 때 씀."""
        assert self.rt is not None and self.state is not None, "단위 흐름 밖에서는 enabled 가 없음"
        return enabled_check_names(self.rt, self.state.step)


def _call_limit(spec: Mapping[str, Any], cell: str) -> int:
    """`loop.<칸>.call_limit` — 사람 값(파라미터)에서만 온다. 엔진에는 두 번째 기본값이 없다(설계 판 3 §E9.9 ⑦) — 비었으면(precheck `params.decided` 가 막는 자리) 묶음 오류."""
    v = spec.get("call_limit")
    if not v:
        raise GenError(
            "pack_invalid",
            f"loop.{cell}.call_limit 이 비었습니다 — 도구 반복의 호출 상한은 파라미터(사람이 정하는 값)에서만 옵니다",
            "pack.valid",
        )
    return int(v)


@dataclass(frozen=True)
class JudgeVariant:
    """판정 변형 하나(묶음 `judge_variants/<이름>/` — 엔진 설계 §E9.10 (나) GE68). `generate` 요청을 짓는 길에는 들지 않고 `rejudge` 의 갈래만 쓴다.
    판정 칸이 묶음 `flow.judge` 의 프롬프트·스키마·점검표 대신 이것을 쓰고, `context` 플러그인 자리를 더한다(도구 반복 없이 한 번 호출)."""

    name: str
    prompt: str  #: user 틀 글
    schema: Mapping[str, Any]
    final_tool: str
    checklist: Mapping[str, Any]  #: {reasons, items}
    context: tuple[Callable[..., Mapping[str, Any]], ...] = ()
    digest: str = ""


@dataclass
class PackRuntime:
    """칸 실행기가 받는 모든 것 — 전역 상태 없음."""

    tool: str
    pack: Pack
    flow: Mapping[str, Any]  # `resolve_refs` 를 거친 flow(파라미터 참조가 값으로)
    plugins: Resolved
    params: Any
    ledger: CallLedger  # generator 역할의 호출 장부
    sampling: Mapping[str, Any]
    extra_body: Mapping[str, Any]
    unit_key: Callable[[Any, str], Callable[[int, str | None], str]]
    loop: Mapping[str, Any] = field(default_factory=dict)  # `resolve_refs` 를 거친 loop
    shared: Any = None  # 도구가 주는 실행 전체 자료(플러그인 ctx.shared)
    #: 역할 → 그 역할 모델들의 호출 장부(§E3.6). 없는 역할: judge 는 generator 가 맡음(옛 동작 — 같은 모델 판정), solver 는 judge 를 씀
    role_ledgers: Mapping[str, Sequence[CallLedger]] = field(default_factory=dict)
    role_extra_body: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    role_separate: Mapping[str, bool] = field(default_factory=dict)
    gen_sampling: Callable[[int, int], dict[str, Any]] | None = (
        None  # (프롬프트 글자 수, 입력 글자 수) → 생성 샘플링
    )
    judge_sampling: Mapping[str, Any] | None = None  # None 이면 계약 상수 `JUDGE_SAMPLING`
    judge_identity: Mapping[str, Any] | None = (
        None  # 교차 판정일 때 단위 줄 c2.judge_model 에 적는 값
    )
    loop_runner: ToolLoopRunner = field(default_factory=OwnLoopRunner)
    seed: int = 0
    #: `record` 플러그인이 산출 레코드에 적는 실행 정체 — 도구 판·실행 엔진(이름·판)
    tool_version: str = ""
    engine: Any = None
    #: 판정 탭(엔진 설계 §E9.10 (나) — `rejudge`): 마지막 단계의 판정 칸이 `_judge_call` 을 부르기 직전에 `(ctx, text, c1, attempt, ukey)` 로 부름. None 이면 아무 일 없음(generate)
    on_judge_input: Callable[..., None] | None = None
    #: 판정 변형(묶음 `judge_variants/<이름>` — `rejudge` 의 갈래만, GE68). None 이면 묶음 `flow.judge` 그대로
    judge_variant: JudgeVariant | None = None

    def ledgers_of(self, role: str) -> Sequence[CallLedger]:
        got = self.role_ledgers.get(role)
        if got:
            return got
        if role == "solver" and self.role_ledgers.get("judge"):
            return self.role_ledgers["judge"]
        return self.role_ledgers.get("generator") or [self.ledger]

    def extra_body_of(self, role: str) -> Mapping[str, Any]:
        """역할의 요청 `extra_body` — 칸에 따로 없으면 풀이는 판정의 것, 판정은 생성의 것(같은 모델 판정 = 옛 동작)."""
        if role in self.role_extra_body:
            return self.role_extra_body[role]
        if role == "solver":
            return self.extra_body_of("judge")
        return self.extra_body

    def separate_of(self, role: str) -> bool:
        if role in self.role_separate:
            return bool(self.role_separate[role])
        if role == "solver":
            return self.separate_of("judge")
        if role == "judge":
            return self.separate_of("generator")
        return False

    def judge_sampling_dict(self) -> dict[str, Any]:
        return dict(JUDGE_SAMPLING if self.judge_sampling is None else self.judge_sampling)


# ───────────────────────────── 선언 검사·도우미 ─────────────────────────────


def vote_assignment(assignment: str, vote: int) -> str:
    """gc-16 단계 반복 표 — 반복 k(≥ 1)의 배정 글. 배정이 빈 단위는 「r<k>」(examgen 보정 반복 k 의 배정과 같은 글 → 같은 호출 시드·call_key), 아니면 「<배정>#r<k>」."""
    return f"r{vote}" if not assignment else f"{assignment}#r{vote}"


def step_votes(step: Mapping[str, Any]) -> int:
    """단계 반복 표 `steps[].votes`(gc-16) — 없으면 1(옛 동작)."""
    return int(step.get("votes") or 1)


def _cell_name(steps: Sequence[Mapping[str, Any]], step: str) -> str:
    """호출 칸 이름 — 단계가 하나면 `gen`(지금 값 그대로), 둘 이상이면 `gen.<단계 이름>`(시드가 겹치지 않게, §E3.1)."""
    return "gen" if len(steps) == 1 else f"gen.{step}"


def _plugin(rt: PackRuntime, kind: str, name: str | None = None) -> Callable[..., Any] | None:
    ps = rt.plugins.of(kind)
    if name is not None:
        return next((p.fn for p in ps if p.name == name), None)
    return ps[0].fn if ps else None


def _need(rt: PackRuntime, kind: str, name: str | None = None) -> Callable[..., Any]:
    fn = _plugin(rt, kind, name)
    if fn is None:
        raise GenError(
            "plugin_unknown",
            f"{kind} 플러그인 {name or ''} 가 묶음에 없음".replace("  ", " "),
            "plugins.registered",
        )
    return fn


def validate_runtime(rt: PackRuntime) -> None:
    """묶음이 이 흐름이 아는 칸만 쓰는지(`pack_invalid`)·단계 이름이 겹치지 않는지·필요한 플러그인이 있는지 — 시작 전 한 번."""
    flow = rt.flow
    extra = sorted(set(flow) - set(SUPPORTED_CELLS))
    if extra:
        raise GenError(
            "pack_invalid", f"이 흐름이 다루지 않는 칸: {', '.join(extra)}", "pack.valid"
        )
    steps = (flow.get("generate") or {}).get("steps") or []
    names = [s["name"] for s in steps]
    if not steps or len(set(names)) != len(names):
        raise GenError("pack_invalid", "generate.steps 가 비었거나 이름이 겹침", "pack.valid")
    if (flow.get("generate") or {}).get("n", 1) > 1 and not _plugin(rt, "select"):
        raise GenError("pack_invalid", "후보가 여럿인데 select 플러그인이 없음", "pack.valid")
    if (flow.get("rewrite") or {}).get("after_c1", 1) != 1:
        raise GenError(
            "pack_invalid",
            "rewrite.after_c1 은 1 만 받음 — C1 탈락 재시도는 정확히 한 번(D2-0441 ④ 계약 상수, 단위당 생성 바퀴 합계 2)",
            "pack.valid",
        )
    if flow.get("verify") and not flow.get("solve"):
        raise GenError("pack_invalid", "verify 칸은 solve 칸이 있어야 함", "pack.valid")
    if flow.get("filter") and not flow.get("solve"):
        raise GenError("pack_invalid", "filter 칸은 solve 칸이 있어야 함", "pack.valid")
    if flow.get("solve") and not (flow.get("verify") or {}).get("verifier"):
        raise GenError("pack_invalid", "solve 칸에는 verify.verifier 가 있어야 함", "pack.valid")
    if flow.get("filter") and _plugin(rt, "filter", (flow["filter"] or {}).get("plugin")) is None:
        raise GenError("pack_invalid", "filter 플러그인이 등록되어 있지 않음", "pack.valid")
    for cell in ("gen", "judge", "solve", "roundtrip"):
        spec = rt.loop.get(cell)
        if spec and spec.get("on", True) and spec.get("tools"):
            for t in spec["tools"]:
                if _plugin(rt, "llm_tool", t) is None:
                    raise GenError(
                        "plugin_unknown",
                        f"loop.{cell} 이 가리키는 llm_tool {t!r} 가 등록되어 있지 않음",
                        "plugins.registered",
                    )


def enabled_check_names(rt: PackRuntime, step: str | None) -> frozenset[str]:
    """단계의 켜진(탈락시키는) 검사 이름 집합 — `always` ∪ `modes_from.fail` 이 가리키는 파라미터 값(별칭 풀이 뒤)."""
    return frozenset(n for n, _a, fails, _t in _enabled_checks(rt, step) if fails)


def _enabled_checks(
    rt: PackRuntime, step: str | None
) -> list[tuple[str, Mapping[str, Any], bool, bool]]:
    """단계의 검사 [(이름, 인수, 탈락시키나, 표 등장 조건이 「켠 때만」인가)] — 모드는 파라미터(`modes_from`)가 정함(묶음엔 모드 값이 없음, §E4.3 〔GE10〕)."""
    if not (rt.flow.get("check") or {}):
        return []
    bundle = rt.pack.checks()
    aliases: Mapping[str, str] = bundle.get("aliases") or {}
    fail_names: set[str] | None = None
    mf = bundle.get("modes_from") or {}
    if "fail" in mf:
        fail_names = {aliases.get(n, n) for n in (getattr(rt.params, mf["fail"], None) or [])}
    out = []
    for c in bundle.get("checks") or []:
        if c.get("step") not in (None, step):
            continue
        args = {}
        for k, v in (c.get("args") or {}).items():
            args[k] = (
                getattr(rt.params, v["param"]) if isinstance(v, dict) and set(v) == {"param"} else v
            )
        fails = bool(c.get("always")) or fail_names is None or c["name"] in fail_names
        out.append((c["name"], args, fails, bool(c.get("table_when_enabled"))))
    return out


def _slots_for(template: str, slots: Mapping[str, Any]) -> dict[str, str]:
    """틀이 쓰는 자리만 골라 채운다 — 모르는 자리는 `pack_invalid`(없는 자리를 채우려는 것이 아니라 비워 둔 자리)."""
    need = {f for _, f, _, _ in string.Formatter().parse(template) if f}
    miss = sorted(need - set(slots))
    if miss:
        raise GenError("pack_invalid", f"프롬프트의 자리를 채우지 못함: {miss}", "pack.valid")
    return {k: slots[k] for k in need}


def _auth(e: AuthFailure) -> GenError:
    return GenError(
        "endpoint_auth_failed", "끝점이 인증을 거부했습니다(401/403)", "endpoint.key_present"
    )


def _context_slots(ctx: PluginCtx, cell: str, text: str | None) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for p in ctx.rt.plugins.of("context"):
        out.update(p.fn(ctx, cell, text))
    return out


def _llm_tools(ctx: PluginCtx, spec: Mapping[str, Any]) -> list[ToolSpec]:
    """`loop.<칸>.tools` 이름 → 이 단위의 도구(플러그인이 None 을 내면 이 단위에는 안 붙임 — 예: 법령 층만 쓰는 도구)."""
    out: list[ToolSpec] = []
    for name in spec.get("tools") or []:
        t = _need(ctx.rt, "llm_tool", name)(ctx)
        if t is not None:
            out.append(t)
    return out


# ───────────────────────────── 칸: generate ─────────────────────────────


def _step_schema(rt: PackRuntime, ctx: PluginCtx, step: Mapping[str, Any]) -> tuple[str, str]:
    """단계의 출력 스키마 파일·최종 답 도구 이름 — 묶음에 `forms`(문답 꼴 목록)가 있고 단위의 배정 축 `form` 이 그 꼴이면 그 꼴의 것(꼴마다 스키마가 다른 생성기), 아니면 단계 선언 그대로."""
    form = ctx.axes.get("form") if rt.pack.decl.get("forms") else None
    if form:
        for f in (rt.pack.forms() or {}).get("forms") or []:
            if f.get("id") == form:
                return f["schema"], f["final_tool"]
    return step["schema"], step["final_tool"]


def _text_field(step: Mapping[str, Any], schema: Mapping[str, Any]) -> str:
    """구조 출력에서 글을 꺼낼 칸 — 단계가 `text_field` 로 밝히면 그것, 아니면 스키마의 문자열 속성이 **하나뿐**일 때 그 속성(`text`·`question`·`statement` …), 그 밖은 `text`."""
    if step.get("text_field"):
        return str(step["text_field"])
    props = [k for k, v in (schema.get("properties") or {}).items() if v.get("type") == "string"]
    return props[0] if len(props) == 1 else "text"


async def _gen_call(
    rt: PackRuntime,
    ctx: PluginCtx,
    step: Mapping[str, Any],
    steps: Sequence[Mapping[str, Any]],
    attempt: int,
    fb: str | None,
    ukey: Callable[[int, str | None], str],
    cand: int,
    vote: int = 0,
) -> GenAttempt:
    """생성 칸 한 번(후보 하나) — 요청 짓기 → 단일 호출 또는 도구 반복 → 글 꺼내기(NFC·전각 정리) → 생각 샘 탐지.
    `vote` ≥ 1 = gc-16 단계 반복 표의 둘째 이후 호출 — 요청 바이트는 같고 배정 글만 `vote_assignment` 로 바뀌어 호출 시드가 다름."""
    unit = ctx.unit
    cell = _cell_name(steps, step["name"])
    ckey = cell if cell in rt.pack.decl["compose"] else "gen"
    pkey = cell if cell in rt.pack.decl["prompts"] else "gen"
    system = system_prompt(compose(rt.pack, ckey, ctx.axes))
    tpl = rt.pack.prompt(pkey)
    slots: dict[str, Any] = {"unit_id": unit.id, "source": unit.text, **ctx.state.slots}
    slots.update(_context_slots(ctx, cell, None))
    slots["feedback"] = (fb + "\n") if fb else ""
    user = render(tpl, _slots_for(tpl, slots))
    if step.get("sampling") == "judge":
        # gc-14: 판정 꼴 단계(`steps[].sampling: judge` — examgen 눈 가린 판정 단계)는 생성 모델이 부르되 판정 칸 계약 상수 샘플링(temperature 0).
        # 선언 안 한 단계는 옛 동작(도구 gen_sampling — 요청 바이트 그대로)
        sampling = rt.judge_sampling_dict()
    else:
        sampling = (
            rt.gen_sampling(len(system) + len(user), len(unit.text))
            if rt.gen_sampling is not None
            else dict(rt.sampling)
        )
    # 판 2.11 n-best — 후보 j ≥ 1 은 배정 글에 「#c{j}」 를 붙여 호출 시드가 달라짐(후보 0 은 옛 호출과 같은 바이트 → 캐시 재생이 됨)
    assignment = ctx.assignment if cand == 0 else f"{ctx.assignment}#c{cand}"
    if vote:
        assignment = vote_assignment(assignment, vote)
    cctx = CallCtx(unit.id, ukey(attempt, sha_hex(fb) if fb else None), attempt, cell, assignment)
    schema_rel, final_tool = _step_schema(rt, ctx, step)
    sref = rt.pack.schema(schema_rel)
    schema = copy.deepcopy(dict(sref.obj))
    spec = rt.loop.get("gen")
    try:
        if spec and spec.get("on", True):
            tools = _llm_tools(ctx, spec)
            run = await rt.loop_runner.run(
                LoopSpec(
                    system=system,
                    user=user,
                    tools=tools,
                    final_schema=schema,
                    final_name=final_tool,
                    call_limit=_call_limit(spec, "gen"),
                    sampling=sampling,
                    extra_body=rt.extra_body_of("generator"),
                ),
                rt.ledger,
                cctx,
            )
            structured, status = run.structured, run.status
            keys, raws, n, finish = run.call_keys, run.raws, run.n_calls, run.finish_reasons
            sc = sum(run.tool_uses.get(t.name, 0) for t in tools if t.self_check)
        else:
            structured, res = await run_single(
                rt.ledger,
                cctx,
                system_prompt=system,
                user_prompt=user,
                schema=schema,
                schema_name=final_tool,
                sampling=sampling,
                extra_body=rt.extra_body_of("generator"),
            )
            status = "ok" if structured is not None else "no_structured"
            keys, raws, n, sc = [res.record["call_key"]], [res.raw], 1, 0
            finish = [str(res.raw["choices"][0].get("finish_reason"))]
    except AuthFailure as e:
        raise _auth(e) from e
    tf = _text_field(step, sref.obj)
    text = (
        structured.get(tf)
        if isinstance(structured, dict) and isinstance(structured.get(tf), str)
        else None
    )
    if (
        text is None
        and step.get("text_json")
        and isinstance(structured, dict)
        and isinstance(structured.get(tf), (list, dict))
        and structured.get(tf)
    ):
        # gc-13: 글 칸이 목록·객체인 단계(`text_json: true` — casegen 문항 목록)는 그 값을 JSON 글로(키 순서는 응답 그대로 — 결정적). 선언 안 한 단계는 옛 동작
        import json  # noqa: PLC0415

        text = json.dumps(structured[tf], ensure_ascii=False)
    if text is not None:
        text = unicodedata.normalize("NFC", fix_fullwidth(text))
    form_error = None
    if status == "call_limit":
        form_error = "c1.call_limit"
    elif text is None:
        form_error = "c1.form_parse"
    return GenAttempt(
        text=text,
        form_error=form_error,
        truncated="length" in finish,
        think=think_leak(raws, text or "", separate_channel=rt.separate_of("generator")),
        call_keys=keys,
        n_calls=n,
        self_check_calls=sc,
        raws=raws,
        fields=dict(structured) if isinstance(structured, dict) else None,
    )


# ───────────────────────────── 칸: check ─────────────────────────────


def _c1(rt: PackRuntime, ctx: PluginCtx, g: GenAttempt, text: str, *, attempt: int) -> C1Result:
    """엔진 내장 C1 + 단계 검사. 내장 항목이 하나라도 걸리면(생각 샘 제외) 그 글에는 묶음 검사를 돌리지 않는다(지금 두 도구와 같은 규칙)."""
    entries = _enabled_checks(rt, ctx.state.step)
    checks: dict[str, str] = dict.fromkeys(BUILTIN_C1, "pass")
    for name, _a, fails, when_enabled in entries:
        if not (when_enabled and not fails):
            checks[name] = "skip"
    failed: list[dict[str, Any]] = []
    notes: list[str] = []

    def fail(cid: str, detail: str) -> None:
        checks[cid] = "fail"
        failed.append({"check": cid, "detail": detail})

    if g.form_error:
        fail(
            g.form_error,
            "구조 출력 해석 실패"
            if g.form_error == "c1.form_parse"
            else "생성 칸 모델 호출 상한 도달",
        )
    if g.truncated:
        fail("c1.truncated", "finish_reason = length")
    if g.think:
        fail("c1.think_leak", g.think)
    if g.text is not None:
        if is_refusal(text):
            fail("c1.refusal", text[:40])
        elif is_empty_form(text):
            fail("c1.empty_form", "정리 뒤 비었거나 빈 양식")
    for k, v in enumerate(g.votes or [], 1):
        # gc-16 단계 반복 표 — 둘째 이후 호출에도 같은 내장 항목(형식·잘림·생각 샘·거절·빈 양식). 걸리면 그 이름(c1.*)으로 탈락 · 묶음 검사는 돌지 않음
        if v.form_error:
            fail(
                v.form_error,
                f"반복 {k}: "
                + (
                    "구조 출력 해석 실패"
                    if v.form_error == "c1.form_parse"
                    else "생성 칸 모델 호출 상한 도달"
                ),
            )
        if v.truncated:
            fail("c1.truncated", f"반복 {k}: finish_reason = length")
        if v.think:
            fail("c1.think_leak", f"반복 {k}: {v.think}")
        if v.text is not None:
            vt, _ = clean_generated(v.text, ctx.unit.text)
            if is_refusal(vt):
                fail("c1.refusal", f"반복 {k}: {vt[:40]}")
            elif is_empty_form(vt):
                fail("c1.empty_form", f"반복 {k}: 정리 뒤 비었거나 빈 양식")
    hard = {f["check"] for f in failed}
    if text and not hard & _HARD_SKIP_CHECKS:
        draft = Draft(
            ctx.state.step or "",
            g.fields,
            text,
            attempt,
            0,
            "length" if g.truncated else "stop",
            g.call_keys[0] if g.call_keys else None,
        )
        for name, args, fails, when_enabled in entries:
            if (
                when_enabled and not fails
            ):  # 켠 때만 표에 오르는 검사 — 끄면 돌리지도 않음(옛 c1 표 모양 그대로)
                continue
            got = _need(rt, "check", name)(ctx, draft, args)
            # 한 검사가 같은 글에서 지적을 여러 번 낼 수 있다(목록 — 낸 순서 그대로 탈락 이유에 이어 붙음)
            results: list[CheckOne] = list(got) if isinstance(got, (list, tuple)) else [got]
            bad = [r for r in results if r.passed is False]
            if bad:
                checks[name] = "fail" if fails else "skip"
            else:
                checks[name] = "pass" if any(r.passed for r in results) else "skip"
            for r in results:
                if r.passed is False and fails:
                    failed.append({"check": name, "detail": r.detail})
                elif r.passed is False:
                    notes.append(r.note or f"{name} — 기록만")
                elif r.note:
                    notes.append(r.note)
    return C1Result(checks, failed, notes, checked=bool(text and not hard & _HARD_SKIP_CHECKS))


# ───────────────────────────── 칸: judge · solve · verify · filter ─────────────────────────────


async def _judge_call(
    rt: PackRuntime,
    ctx: PluginCtx,
    text: str,
    c1: C1Result | None,
    attempt: int,
    ukey: Callable[[int, str | None], str],
    *,
    cell: str = "judge",
) -> JudgeOutcome:
    """판정 칸 한 번 — 점검표 구조 출력(도구 반복은 `loop.judge`)을 부르고 코드가 인용을 다시 대조한다(생성 공통 §G6.2 ④⑤)."""
    unit = ctx.unit
    jf = rt.flow["judge"]
    var = rt.judge_variant
    checklist = dict(var.checklist) if var is not None else rt.pack.checklist(jf["checklist"])
    skills = compose(rt.pack, "judge", ctx.axes)
    system = system_prompt(skills)
    tpl = var.prompt if var is not None else rt.pack.prompt("judge")
    ctx.state.c1 = c1
    slots: dict[str, Any] = {
        "unit_id": unit.id,
        "source": unit.text,
        "candidate": text,
        "c1_summary": c1_summary_text(c1, {}),
    }
    slots.update(_context_slots(ctx, cell, text))
    for fn in var.context if var is not None else ():
        slots.update(fn(ctx, cell, text))
    user = render(tpl, _slots_for(tpl, slots))
    cctx = CallCtx(unit.id, ukey(attempt, None), attempt, cell, ctx.assignment)
    schema = copy.deepcopy(
        dict(var.schema) if var is not None else dict(rt.pack.schema(jf["schema"]).obj)
    )
    final_tool = var.final_tool if var is not None else jf["final_tool"]
    spec = rt.loop.get("judge") if var is None else None  # 변형은 언제나 한 번 호출
    ledger = rt.ledgers_of("judge")[0]
    sampling = rt.judge_sampling_dict()
    extra = rt.extra_body_of("judge")
    try:
        if spec and spec.get("on", True):
            run = await rt.loop_runner.run(
                LoopSpec(
                    system=system,
                    user=user,
                    tools=_llm_tools(ctx, spec),
                    final_schema=schema,
                    final_name=final_tool,
                    call_limit=_call_limit(spec, "judge"),
                    sampling=sampling,
                    extra_body=extra,
                ),
                ledger,
                cctx,
            )
            structured, status, keys, n = run.structured, run.status, run.call_keys, run.n_calls
        else:
            structured, res = await run_single(
                ledger,
                cctx,
                system_prompt=system,
                user_prompt=user,
                schema=schema,
                schema_name=final_tool,
                sampling=sampling,
                extra_body=extra,
            )
            status = "ok" if structured is not None else "no_structured"
            keys, n = [res.record["call_key"]], 1
    except AuthFailure as e:
        raise _auth(e) from e
    except TransportFailure:
        return JudgeOutcome(
            JudgeResult(None, [], [], False, "c2.judge_incomplete"), [], 0, [], "transport"
        )
    checker = check_judge_snapped if jf.get("quote_recheck", True) else check_judge
    res_j = checker(
        structured,
        unit.text,
        checklist["reasons"],
        status=status,
        checklist_items=[it["id"] for it in checklist["items"]],
    )
    jdecide = _plugin(rt, "judge_decide")
    decided = None
    if jdecide is not None and res_j.verdict is not None:
        # gc-16: 판정 결정 훅(묶음 `plugins.judge_decide` — 검사 쪽). 판정 답을 읽었으면(형식 실패·호출 상한 c2.parse·c2.judge_incomplete 는 그대로) 최종 결과를
        # 모델 verdict 가 아니라 훅이 정한다 — 인용 재대조 결과(res_j)·구조 출력·앞 단계 메모(ctx.state.memo — 반복 표 `votes`)를 받아 `pass` 또는 탈락 이름.
        # verdict fail 도 pass 로 둘 수 있다(이유·인용은 그대로 남음). 훅이 None 이면 옛 길(judge_check). 선언 없는 묶음은 옛 동작 그대로
        decided = jdecide(ctx, structured, res_j, cell)
        if decided is not None:
            res_j = JudgeResult(
                res_j.verdict,
                list(res_j.reasons),
                res_j.quotes,
                res_j.quotes_ok,
                str(decided),
                res_j.checklist,
                res_j.checklist_override,
            )
    jcheck = _plugin(rt, "judge_check")
    if decided is None and jcheck is not None and res_j.outcome == "pass":
        # gc-14: 판정 칸 코드 대조(묶음 `plugins.judge_check` — 검사 쪽). 판정이 pass 여도 도구 규칙(예 examgen 라벨·차이 구간 겹침)에
        # 어긋나면 그 이름(`c2.<이름>`)으로 내린다 — 판정 모델이 아니라 코드가 지킴. 플러그인이 없는 묶음은 옛 동작 그대로
        why = jcheck(ctx, structured, cell)
        if why:
            res_j = JudgeResult(
                res_j.verdict,
                list(res_j.reasons),
                res_j.quotes,
                res_j.quotes_ok,
                str(why),
                res_j.checklist,
                res_j.checklist_override,
            )
    jo = JudgeOutcome(res_j, keys, n, [s.descriptor() for s in skills], status)
    # 판정 출력에서 기록만 하는 칸(예 ambiguous) — 판정 결과에는 영향 없음. 마지막 판정의 것만 단위 줄 c2 에 남음
    for f in jf.get("record_fields") or []:
        v = structured.get(f) if isinstance(structured, dict) else None
        jo.extra[f] = v
    ctx.state.memo["judge_extra"] = dict(jo.extra)
    return jo


async def _solve_one(
    rt: PackRuntime,
    ctx: PluginCtx,
    sf: Mapping[str, Any],
    ledger: CallLedger,
    role: str,
    k: int,
    attempt: int,
    ukey: Callable[[int, str | None], str],
    text: str,
    single: bool,
) -> SolveResult:
    unit = ctx.unit
    pkey = sf.get("prompt", "solve")  # 묶음 prompts 의 칸 이름
    tpl = rt.pack.prompt(pkey)
    system = (
        rt.pack.prompt(pkey, "system")
        if "system" in rt.pack.decl["prompts"][pkey]
        else system_prompt(compose(rt.pack, pkey, ctx.axes))
    )
    cell = (
        sf.get("cell") if single and k == 0 and sf.get("cell") else f"solve.{ledger.model_name}.{k}"
    )
    slots: dict[str, Any] = {"unit_id": unit.id, "source": unit.text, "question": text}
    slots.update(_context_slots(ctx, "solve", text))
    user = render(tpl, _slots_for(tpl, slots))
    cctx = CallCtx(unit.id, ukey(attempt, None), attempt, cell, ctx.assignment)
    schema = copy.deepcopy(dict(rt.pack.schema(sf["schema"]).obj))
    sampling = rt.judge_sampling_dict() if role == "judge" else dict(rt.sampling)
    try:
        structured, res = await run_single(
            ledger,
            cctx,
            system_prompt=system,
            user_prompt=user,
            schema=schema,
            schema_name=sf["final_tool"],
            sampling=sampling,
            extra_body=rt.extra_body_of(role),
        )
    except AuthFailure as e:
        raise _auth(e) from e
    af = sf.get("answer_field", "answer")
    ans = (
        structured.get(af)
        if isinstance(structured, dict) and isinstance(structured.get(af), str)
        else None
    )
    think = think_leak([res.raw], ans or "", separate_channel=rt.separate_of(role))
    vf = rt.flow["verify"]
    verifier = _verifier(rt, vf["verifier"])
    args = {**(vf.get("args") or {}), **dict(getattr(unit, "verify_args", None) or {})}
    r = verifier.fn(ans, getattr(unit, "expected", None), args) if ans is not None else None
    ok = ans is not None and not think and bool(r.match)
    return SolveResult(
        ledger.model_name,
        k,
        ans,
        ok,
        getattr(r, "score", None),
        getattr(r, "detail", None),
        [res.record["call_key"]],
    )


def _verifier(rt: PackRuntime, name: str) -> Any:
    for v in rt.plugins.verifiers:
        if v.name == name:
            return v
    raise GenError(
        "plugin_unknown", f"검증기 {name!r} 가 등록되어 있지 않습니다", "plugins.registered"
    )


async def _solve_and_verify(
    rt: PackRuntime,
    ctx: PluginCtx,
    text: str,
    attempt: int,
    ukey: Callable[[int, str | None], str],
) -> JudgeOutcome | None:
    """solve → verify → filter. 통과하면 None(판정 칸으로), 아니면 판정을 부르지 않는 결과(생성 공통 §G6.2 ⑦ — 비용 절약)."""
    sf = rt.flow["solve"]
    role = sf.get("role", "judge")
    ledgers = list(rt.ledgers_of(role))
    ks = int(sf.get("k", 1))
    single = len(ledgers) == 1 and ks == 1
    try:
        results = await asyncio.gather(
            *(
                _solve_one(rt, ctx, sf, lg, role, k, attempt, ukey, text, single)
                for lg in ledgers
                for k in range(ks)
            )
        )
    except TransportFailure:
        key = sf.get("c2_key")
        ctx.state.solves = [SolveResult("", 0, None, False, transport=True)]
        if key:
            ctx.state.memo["c2_extra"] = {
                key: {"answer": None, "match": False, "call_keys": [], "transport": True}
            }
        return JudgeOutcome(
            JudgeResult(None, [], [], False, "c2.judge_incomplete"), [], 0, [], "transport"
        )
    ctx.state.solves = list(results)
    if sf.get("c2_key") and len(results) == 1:
        r0 = results[0]
        ctx.state.memo["c2_extra"] = {
            sf["c2_key"]: {"answer": r0.answer, "match": r0.match, "call_keys": r0.call_keys}
        }
    vf = rt.flow["verify"]
    if rt.flow.get("filter"):
        ff = rt.flow["filter"]
        fr: FilterResult = _need(rt, "filter", ff.get("plugin"))(ctx, results, ff.get("args") or {})
        if not fr.keep:
            ctx.state.memo["filter"] = {"pass_rate": fr.pass_rate, "reason": fr.reason}
            return JudgeOutcome(JudgeResult(None, [], [], False, f"f.{fr.reason}"), [], 0, [], "ok")
        return None
    if not all(r.match for r in results):
        reason = vf.get("reason") or f"v.{vf['verifier']}"
        return JudgeOutcome(JudgeResult(None, [], [], False, reason), [], 0, [], "ok")
    return None


# ───────────────────────────── 단위 흐름 ─────────────────────────────


def restore_steps(ctx: PluginCtx, steps: Mapping[str, str] | None) -> None:
    """여러 단계 묶음의 앞 단계 글 되살리기(gc-9 — docs/tools/sftgen.md §6.3 E1·E2·E3): 단계 글(`state.steps`)과 같은 이름 프롬프트 자리(`state.slots[<단계>]`)만.
    `<단계>.<칸>` 자리(구조 출력 칸 값)는 되살리지 않는다(E3). `steps` 가 비면 아무것도 하지 않는다 — 한 단계 묶음의 요청 바이트·열쇠 그대로(E4)."""
    if not steps:
        return
    assert ctx.state is not None
    for name, text in steps.items():
        ctx.state.steps[str(name)] = str(text)
        ctx.state.slots[str(name)] = str(text)


def _make_ctx(rt: PackRuntime, unit: Any) -> PluginCtx:
    state = UnitState()
    ctx = PluginCtx(rt, unit, {}, "", state)
    assign = _plugin(rt, "assign")
    ctx.axes = dict(assign(ctx)) if assign else {}
    own = getattr(unit, "assignment", None)
    ctx.assignment = own if own else "/".join(f"{k}={ctx.axes[k]}" for k in sorted(ctx.axes))
    return ctx


async def _nbest(
    rt: PackRuntime,
    ctx: PluginCtx,
    step: Mapping[str, Any],
    steps: Sequence[Mapping[str, Any]],
    ukey: Callable[[int, str | None], str],
    n: int,
) -> GenAttempt:
    """판 2.11 n-best — 첫 생성 칸을 독립 시드로 n 번 돌려 후보마다 C1 을 전부 돌리고 하나를 고른다. 순위 = (탈락 검사 수 ↑, select 정렬 열쇠 ↑, 후보 번호 ↑).
    통과한 후보가 없어도 탈락이 가장 적은 후보를 고른다. 일부 후보의 전송 실패는 건너뜀(전부 실패하면 단위 gen_failed). 합쳐 돌려주는 호출 수·열쇠는 모든 후보의 합(고른 후보 것이 앞)."""
    unit = ctx.unit
    res = await asyncio.gather(
        *(_gen_call(rt, ctx, step, steps, 0, None, ukey, j) for j in range(n)),
        return_exceptions=True,
    )
    cands: list[Cand] = []
    transport: list[TransportFailure] = []
    for j, r in enumerate(res):
        if isinstance(r, TransportFailure):
            transport.append(r)
        elif isinstance(r, BaseException):
            raise r
        else:
            text, _ = clean_generated(r.text, unit.text) if r.text is not None else ("", [])
            cands.append(Cand(j, r, text, _c1(rt, ctx, r, text, attempt=0)))
    if not cands:
        raise transport[0]
    raw_scores = _need(rt, "select")(ctx, cands)
    scores = [s if isinstance(s, Scored) else Scored(tuple(s)) for s in raw_scores]
    best_i = min(
        range(len(cands)),
        key=lambda i: (len(cands[i].c1.failed), *scores[i].key, cands[i].j),
    )
    best = cands[best_i]
    ctx.state.nbest = {
        "n": n,
        "picked": best.j,
        "transport_failed": len(transport),
        "candidates": [
            {
                "cand": c.j,
                "call_keys": list(c.g.call_keys),
                "n_calls": c.g.n_calls,
                "text_sha256": sha_hex(c.text) if c.text else None,
                "c1_failed": [f["check"] for f in c.c1.failed],
                **dict(scores[i].info),
            }
            for i, c in sorted(enumerate(cands), key=lambda t: t[1].j)
        ],
    }
    others = [c for c in sorted(cands, key=lambda c: c.j) if c is not best]
    import dataclasses  # noqa: PLC0415

    return dataclasses.replace(
        best.g,
        call_keys=[*best.g.call_keys, *(k for c in others for k in c.g.call_keys)],
        n_calls=sum(c.g.n_calls for c in cands),
        self_check_calls=sum(c.g.self_check_calls for c in cands),
    )


def _dummy_pass(text: str) -> JudgeOutcome:
    return JudgeOutcome(JudgeResult("pass", [], [], True, "pass"), [], 0, [], "ok")


async def judge_step(
    rt: PackRuntime,
    ctx: PluginCtx,
    text: str,
    c1res: C1Result | None,
    attempt: int,
    ukey: Callable[[int, str | None], str],
) -> JudgeOutcome:
    """마지막 단계의 판정 한 걸음 — solve → verify → filter(있으면) → 판정 칸. 판정 칸을 부르기 직전에 판정 탭(`rt.on_judge_input`)을 부른다.
    `rejudge` 는 같은 함수를 고정한 글에 다시 부른다(고쳐 쓰기·후보 고르기 없음 — 엔진 설계 §E9.10 (나))."""
    if rt.flow.get("solve"):
        early = await _solve_and_verify(rt, ctx, text, attempt, ukey)
        if early is not None:
            return early
    if not rt.flow.get("judge"):
        return _dummy_pass(text)
    if rt.on_judge_input is not None:
        rt.on_judge_input(ctx, text, c1res, attempt, ukey)
    return await _judge_call(rt, ctx, text, c1res, attempt, ukey)


def snapshot_ctx(ctx: PluginCtx) -> PluginCtx:
    """판정 탭이 받은 맥락의 사본 — 그 순간의 단위 상태(자리·메모·풀이)를 떼어 둔다(뒤 시도가 상태를 바꿔도 탭 항목은 그대로)."""
    st = ctx.state
    assert st is not None
    state = UnitState(
        text=st.text,
        attempt=st.attempt,
        c1=st.c1,
        step=st.step,
        slots=dict(st.slots),
        nbest=copy.deepcopy(st.nbest),
        steps=dict(st.steps),
        solves=list(st.solves),
        memo=copy.copy(st.memo),
        checked=st.checked,
    )
    return PluginCtx(ctx.rt, ctx.unit, dict(ctx.axes), ctx.assignment, state, ctx.build_params)


def with_runtime(ctx: PluginCtx, rt: PackRuntime) -> PluginCtx:
    """같은 단위·상태 사본을 다른 실행기(판정 갈래)로 — 판정 칸만 다시 부를 때."""
    out = snapshot_ctx(ctx)
    out.rt = rt
    return out


def _set_votes(ctx: PluginCtx, step: str, g: GenAttempt | None) -> None:
    """gc-16 단계 반복 표의 구조 출력 묶음을 `ctx.state.memo["votes"][<단계>]` 에 둔다 — [첫 호출, 반복 1, …]. 반복을 부르지 않았으면(첫 호출 검사 탈락) 그 단계 칸을 지움.
    검사(check)·판정 결정(judge_decide) 플러그인은 여기서 읽는다(반복이 없으면 그 단계 칸이 없음 = 「표를 세지 않음」)."""
    assert ctx.state is not None
    vm = dict(ctx.state.memo.get("votes") or {})
    if g is not None and g.votes is not None:
        vm[step] = [g.fields, *(v.fields for v in g.votes)]
    else:
        vm.pop(step, None)
    ctx.state.memo["votes"] = vm


async def _more_votes(
    rt: PackRuntime,
    ctx: PluginCtx,
    step: Mapping[str, Any],
    steps: Sequence[Mapping[str, Any]],
    attempt: int,
    fb: str | None,
    ukey: Callable[[int, str | None], str],
    g: GenAttempt,
    votes: int,
) -> GenAttempt:
    """gc-16 단계 반복 표 — 첫 호출이 이 단계 검사(내장 항목 + 묶음 검사 — 반복 표를 읽는 검사는 표가 없어 건너뜀)를 통과했을 때만 같은 요청 바이트로 votes − 1 번 더 부른다.
    첫 호출이 탈락하면 더 부르지 않는다(호출을 아낌 — 같은 시도의 C1 이 다시 같은 탈락을 냄). 반복 호출 수는 시도의 호출 수에 더하되 열쇠는 `votes` 에 따로."""
    import dataclasses  # noqa: PLC0415

    _set_votes(ctx, step["name"], None)
    text, _ = clean_generated(g.text, ctx.unit.text) if g.text is not None else ("", [])
    pre = _c1(rt, ctx, g, text, attempt=ctx.state.attempt + 1)
    if pre.failed:
        return g
    extra = [
        await _gen_call(rt, ctx, step, steps, attempt, fb, ukey, 0, vote=k) for k in range(1, votes)
    ]
    return dataclasses.replace(
        g,
        votes=extra,
        n_calls=g.n_calls + sum(v.n_calls for v in extra),
        self_check_calls=g.self_check_calls + sum(v.self_check_calls for v in extra),
    )


async def _run_step(
    rt: PackRuntime,
    ctx: PluginCtx,
    step: Mapping[str, Any],
    steps: Sequence[Mapping[str, Any]],
    ukey: Callable[[int, str | None], str],
    *,
    last: bool,
) -> UnitOutcome:
    """한 단계를 상태 기계로 — 마지막 단계만 solve·verify·filter·판정·C2 고쳐 쓰기를 갖고, 앞 단계는 C1 과 C1 고쳐 쓰기 한 번까지."""
    unit = ctx.unit
    ctx.state.step = step["name"]
    ctx.state.attempt = -1
    n = int((rt.flow.get("generate") or {}).get("n", 1))
    c1_fb = _plugin(rt, "feedback", (rt.flow.get("rewrite") or {}).get("c1_feedback"))
    c2_name = (rt.flow.get("rewrite") or {}).get("c2_feedback")
    after_c2 = int((rt.flow.get("rewrite") or {}).get("after_c2", 0)) if last else 0
    c2_fb = None
    if last and after_c2:
        fbs = rt.plugins.of("feedback")
        c2_fb = (
            _plugin(rt, "feedback", c2_name) if c2_name else (fbs[1].fn if len(fbs) > 1 else None)
        )
        if c2_fb is None:
            raise GenError(
                "pack_invalid",
                "rewrite.after_c2 가 켜졌는데 c2 피드백 플러그인이 없음",
                "pack.valid",
            )

    votes = step_votes(step)

    async def gen(attempt: int, fb: str | None) -> GenAttempt:
        if attempt == 0 and n > 1:
            g = await _nbest(rt, ctx, step, steps, ukey, n)
        else:
            g = await _gen_call(rt, ctx, step, steps, attempt, fb, ukey, 0)
        if votes > 1:
            g = await _more_votes(rt, ctx, step, steps, attempt, fb, ukey, g, votes)
        return g

    def c1(g: GenAttempt, text: str) -> C1Result:
        ctx.state.attempt += 1
        ctx.state.text = text
        ctx.state.memo["fields"] = g.fields
        if votes > 1:
            _set_votes(ctx, step["name"], g)
        res = _c1(rt, ctx, g, text, attempt=ctx.state.attempt)
        ctx.state.checked = res.checked
        return res

    async def judge(text: str, c1res: C1Result) -> JudgeOutcome:
        if not last:
            return _dummy_pass(text)
        return await judge_step(rt, ctx, text, c1res, ctx.state.attempt, ukey)

    def feedback(res: C1Result, g: GenAttempt) -> str | None:
        if c1_fb is None:
            return ""
        fb = c1_fb(ctx, res, g)
        # gc-14: C1 피드백 플러그인이 None 을 내면 고쳐 쓰지 않음(그 시도로 c1 탈락 — examgen 판정 단계·「만들지 않음」 답).
        # 지금 도구들의 C1 피드백은 언제나 글을 내므로 옛 동작 그대로(빈 글이면 옛 동작대로 피드백 없이 다시 생성)
        return None if fb is None else fb

    def c2_feedback(jo: JudgeOutcome, text: str) -> str | None:
        return c2_fb(ctx, jo, text) if c2_fb is not None else None

    return await run_state_machine(
        unit.id,
        source=unit.text,
        gen=gen,
        c1=c1,
        judge=judge,
        unit_key=ukey,
        feedback=feedback,
        c2_feedback=c2_feedback if c2_fb is not None else None,
    )


async def run_pack_unit(rt: PackRuntime, unit: Any) -> UnitOutcome:
    """단위 하나 — §E3.1 의 순서. 전송 결함은 단위 상태 `gen_failed`, 검사 탈락은 `check_failed{stage: c1|c2|filter}`(단계가 여럿이면 `extra.step`)."""
    validate_runtime(rt)
    if getattr(unit, "skip_reason", None):
        out = UnitOutcome(unit.id, "skipped", reasons=[unit.skip_reason])
        return out
    steps = rt.flow["generate"]["steps"]
    ctx = _make_ctx(rt, unit)
    ukey = rt.unit_key(unit, ctx.assignment)
    multi = len(steps) > 1
    done: list[UnitOutcome] = []
    out: UnitOutcome | None = None
    for i, step in enumerate(steps):
        last = i == len(steps) - 1
        if step.get("when") is False:
            # gc-15: 파라미터로 끈 단계(`steps[].when: {param: …}` 이 거짓으로 풀림) — 호출·검사 없이 건너뜀. 칸 이름(gen.<단계>)·시드 식은 전체 단계 목록 기준 그대로
            continue
        sub = await _run_step(rt, ctx, step, steps, ukey, last=last)
        if multi:
            for a in sub.attempts:
                a["step"] = step["name"]
        done.append(sub)
        if sub.status != "generated":
            out = sub
            if multi:
                out.extra["step"] = step["name"]
            break
        ctx.state.steps[step["name"]] = sub.text or ""
        ctx.state.slots[step["name"]] = sub.text or ""
        for k, v in (ctx.state.memo.get("fields") or {}).items():
            ctx.state.slots[f"{step['name']}.{k}"] = str(v)
    if out is None:
        out = done[-1]
    if len(done) > 1:  # 앞 단계의 시도·호출 수를 앞에 이어 붙임
        out.attempts = [a for d in done for a in d.attempts]
        for d in done[:-1]:
            out.gen_calls += d.gen_calls
            out.self_check_calls += d.self_check_calls
            out.cleanup_total.update(d.cleanup_total)
    if multi and out.status == "generated":
        out.extra["steps"] = dict(ctx.state.steps)
    if ctx.state.solves:
        out.extra["solve"] = [
            {
                "model": r.model,
                "k": r.k,
                "answer": r.answer,
                "match": r.match,
                "score": r.score,
                "call_keys": r.call_keys,
            }
            for r in ctx.state.solves
        ]
    if ctx.state.memo.get("filter") is not None:
        out.extra["filter"] = ctx.state.memo["filter"]
    if out.c2 is not None:
        for k, v in (ctx.state.memo.get("c2_extra") or {}).items():
            out.c2[k] = v
        for k, v in (ctx.state.memo.get("judge_extra") or {}).items():
            if isinstance(
                v, bool
            ):  # 판정이 낸 기록만 칸 — 값이 없거나 꼴이 틀리면 안 적음(옛 줄과 같은 모양)
                out.c2[k] = v
        if (
            rt.judge_identity is not None
        ):  # 교차 판정 — 어느 모델이 판정했는지 단위 줄에 남김(같은 모델 판정이면 이 칸이 없음 = 옛 줄과 같음)
            out.c2["judge_model"] = dict(rt.judge_identity)
    rec = _plugin(rt, "record")
    if rec is not None:
        out.records = list(rec(ctx, out) or [])
    return out


# ───────────────────────────── 칸: probe ─────────────────────────────


def probe_order(seed: int, ids: Sequence[str]) -> list[str]:
    """망침 표본을 고르는 결정적 순서 — sha256(`probe:<seed>:<id>`) 순(같으면 id 순)."""
    return sorted(ids, key=lambda i: (sha_hex(f"probe:{seed}:{i}"), i))


async def run_pack_probes(
    rt: PackRuntime,
    units: Mapping[str, Any],
    outcomes: Sequence[UnitOutcome],
    *,
    limit: int | None = None,
) -> dict[str, Any] | None:
    """판정 감도 — 판정을 통과한 단위 가운데 결정적 순서로 앞 n 개를 `breaker` 로 망쳐 같은 판정 칸(새 대화)으로 다시 판정. 망친 글은 산출에 들어가지 않는다.
    `limit`(rejudge 파일럿 — GE58)이 n 보다 작으면 앞 limit 개만."""
    k = int(((rt.flow.get("probe") or {}).get("n")) or 0)
    if limit is not None:
        k = min(k, int(limit))
    if k <= 0 or not rt.flow.get("probe"):
        return None
    ok = {o.unit_id: o for o in outcomes if o.status == "generated" and o.text}
    breaker = _need(rt, "breaker", (rt.flow["probe"] or {}).get("breaker"))
    unbreakable = 0
    per_kind: Counter = Counter()
    items: list[tuple[Any, str, str, UnitOutcome, PluginCtx]] = []
    for uid in probe_order(rt.seed, list(ok)):
        if len(items) >= k:
            break
        o = ok[uid]
        ctx = _make_ctx(rt, units[uid])
        restore_steps(
            ctx, o.extra.get("steps")
        )  # E1 — 통과 단위의 앞 단계 글(여러 단계 묶음에만 있음)을 망침 판정 자리로
        broken = breaker(ctx, o.text or "", per_kind)
        if broken is None:
            unbreakable += 1
            continue
        kind, bad = broken
        per_kind[kind] += 1
        items.append((units[uid], bad, kind, o, ctx))

    async def one(it: tuple[Any, str, str, UnitOutcome, PluginCtx]) -> bool:
        unit, bad, _kind, o, ctx = it
        ukey = rt.unit_key(unit, ctx.assignment)
        jo = await _judge_call(
            rt, ctx, bad, None, int(o.extra.get("final_attempt", 0)), ukey, cell="probe"
        )
        return jo.result.outcome != "pass"

    got = await asyncio.gather(*[one(i) for i in items]) if items else []
    n, caught = len(got), sum(1 for g in got if g)
    kinds = Counter(i[2] for i in items)
    return {
        "n": n,
        "caught": caught,
        "sensitivity": pct(caught, n),
        "unbreakable": unbreakable,
        "by_kind": dict(sorted(kinds.items())),
        "caught_by_kind": dict(
            sorted(Counter(i[2] for i, g in zip(items, got, strict=True) if g).items())
        ),
        "items": [
            {"unit_id": i[0].id, "kind": i[2], "caught": g} for i, g in zip(items, got, strict=True)
        ],
    }


__all__ = [
    "Cand",
    "CheckOne",
    "Draft",
    "FilterResult",
    "JudgeVariant",
    "PackRuntime",
    "PackUnit",
    "PluginCtx",
    "Scored",
    "SolveResult",
    "UnitState",
    "enabled_check_names",
    "judge_step",
    "probe_order",
    "restore_steps",
    "run_pack_probes",
    "run_pack_unit",
    "snapshot_ctx",
    "step_votes",
    "validate_runtime",
    "vote_assignment",
    "with_runtime",
]
