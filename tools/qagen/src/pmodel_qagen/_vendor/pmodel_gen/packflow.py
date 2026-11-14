# vendored from: packages/pmodel-gen/src/pmodel_gen/packflow.py
# sha256: e6d09883ea78ea49c54238c014d0b4234c668ed2e6c3e876db1ec786f2c7a1ea
# SPDX-License-Identifier: Apache-2.0
"""묶음 구동 흐름 — 묶음 선언·등록된 플러그인만으로 단위 하나를 끝까지 돌린다(엔진 설계 §E3.1·§E4·§E5, GE49).

엔진을 고치지 않고 **새 생성기**를 만들 수 있다는 약속의 시험대다: SFT 질문 → 응답처럼 **단계(step)가 여럿**인 생성기가 자기 묶음(`pack.yaml`·skill·프롬프트·스키마)과 플러그인 이름만 내놓으면,
이 흐름이 단계마다 요청 짓기 → 후보 → 정리 → 단계별 검사 → (탈락이면) 피드백으로 고쳐 쓰기 → 다음 단계 자리 채우기 → 레코드 짓기를 한다.

지원하는 칸: `generate`(단일 호출 구조 출력 · 단계 여럿 · 후보 n 개) · `check`(엔진 내장 `c1.form_parse`·`c1.truncated`·`c1.empty_form`·`c1.refusal` + 묶음 `checks.yaml` 의 검사, 단계별) · `rewrite`(C1 탈락 → 피드백 플러그인 글로 새 요청 한 번)
· `select`(후보 여럿 — 순위 = (탈락 검사 수 ↑, select 정렬 열쇠 ↑, 후보 번호 ↑) 〔GE32〕) · `record`(플러그인). 판정·풀이·검증·거름·망침 칸과 LLM 도구 반복은 이 흐름이 아직 다루지 않는다(그 칸을 선언한 묶음은 `pack_invalid`).
지금 두 이행 도구(rephrase·qagen)는 각자의 상태 기계(`flow.run_state_machine`)로 돌고, 이 흐름으로 옮기는 것은 판정 칸이 들어온 뒤의 일이다.
"""

from __future__ import annotations

import asyncio
import json
import string
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from .canon import sha_hex
from .cleanup import clean_generated, is_empty_form, is_refusal
from .errors import GenError, TransportFailure
from .flow import UnitOutcome
from .ledger import CallCtx, CallLedger
from .pack import Pack, compose, render, system_prompt
from .registry import Resolved
from .schema import SchemaRef, response_format_of, validate

#: 이 흐름이 아는 칸 — 그 밖 칸을 선언한 묶음은 시작 전에 거부(엔진이 조용히 건너뛰지 않음)
SUPPORTED_CELLS = ("generate", "check", "rewrite", "select", "record")


@dataclass(frozen=True)
class PackUnit:
    """플러그인 `units` 가 내는 단위 — 한 입력 조각(또는 한 문항 자리)."""

    id: str
    sha256: str
    text: str
    stratum: str = ""
    meta: Mapping[str, Any] = field(default_factory=dict)
    skip_reason: str | None = None


@dataclass(frozen=True)
class Draft:
    """한 단계의 생성 결과 — 구조 출력 객체와 정리한 글. 후보 번호·시도 번호 포함."""

    step: str
    fields: Mapping[str, Any] | None
    text: str
    attempt: int
    cand: int = 0
    finish_reason: str | None = None
    call_key: str | None = None


@dataclass(frozen=True)
class CheckOne:
    """검사 하나의 결과 — `passed` None = 재지 못함(skip)."""

    check: str
    passed: bool | None
    detail: Mapping[str, Any] = field(default_factory=dict)
    span: tuple[int, int] | None = None


@dataclass
class CheckReport:
    passed: bool
    failed: list[CheckOne] = field(default_factory=list)
    recorded: list[CheckOne] = field(default_factory=list)
    all: list[CheckOne] = field(default_factory=list)


@dataclass
class PackRuntime:
    """칸 실행기가 받는 모든 것 — 전역 상태 없음."""

    tool: str
    pack: Pack
    flow: Mapping[str, Any]  # `resolve_refs` 를 거친 flow(파라미터 참조가 값으로)
    plugins: Resolved
    params: Any
    ledger: CallLedger
    sampling: Mapping[str, Any]
    extra_body: Mapping[str, Any]
    unit_key: Callable[[PackUnit, str], Callable[[int, str | None], str]]
    max_tokens_field: str = "max_tokens"


def _cell_name(steps: Sequence[Mapping[str, Any]], step: str) -> str:
    """호출 칸 이름 — 단계가 하나면 `gen`(지금 값 그대로), 둘 이상이면 `gen.<단계 이름>`(시드가 겹치지 않게, §E3.1)."""
    return "gen" if len(steps) == 1 else f"gen.{step}"


def _plugin(rt: PackRuntime, kind: str):
    ps = rt.plugins.of(kind)
    return ps[0].fn if ps else None


def validate_runtime(rt: PackRuntime) -> None:
    """묶음이 이 흐름이 아는 칸만 쓰는지(`pack_invalid`)·단계 이름이 겹치지 않는지·필요한 플러그인이 있는지."""
    flow = rt.flow
    extra = sorted(set(flow) - set(SUPPORTED_CELLS))
    if extra:
        raise GenError(
            "pack_invalid", f"이 흐름이 다루지 않는 칸: {', '.join(extra)}", "pack.valid"
        )
    if rt.pack.decl.get("loop"):
        raise GenError("pack_invalid", "LLM 도구 반복(loop)은 이 흐름이 다루지 않음", "pack.valid")
    steps = (flow.get("generate") or {}).get("steps") or []
    names = [s["name"] for s in steps]
    if not steps or len(set(names)) != len(names):
        raise GenError("pack_invalid", "generate.steps 가 비었거나 이름이 겹침", "pack.valid")
    if (flow.get("generate") or {}).get("n", 1) > 1 and not _plugin(rt, "select"):
        raise GenError("pack_invalid", "후보가 여럿인데 select 플러그인이 없음", "pack.valid")


def _enabled_checks(rt: PackRuntime, step: str) -> list[tuple[str, Mapping[str, Any], bool]]:
    """단계의 켜진 검사 [(이름, 인수, 탈락시키나)] — 모드는 파라미터(`modes_from`)가 정함(묶음엔 모드 값이 없음, §E4.3 〔GE10〕)."""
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
        out.append(
            (
                c["name"],
                args,
                bool(c.get("always")) or fail_names is None or c["name"] in fail_names,
            )
        )
    return out


def _slots_for(template: str, slots: Mapping[str, str]) -> dict[str, str]:
    need = {f for _, f, _, _ in string.Formatter().parse(template) if f}
    miss = sorted(need - set(slots))
    if miss:
        raise GenError("pack_invalid", f"프롬프트의 자리를 채우지 못함: {miss}", "pack.valid")
    return {k: slots[k] for k in need}


async def _one_call(
    rt: PackRuntime,
    unit: PackUnit,
    step: Mapping[str, Any],
    steps: Sequence[Mapping[str, Any]],
    slots: Mapping[str, str],
    axes: Mapping[str, str],
    attempt: int,
    assignment: str,
    ukey: Callable[[int, str | None], str],
    fb: str | None,
    cand: int,
) -> tuple[Draft, str | None]:
    cell = _cell_name(steps, step["name"])
    ckey = cell if cell in rt.pack.decl["compose"] else "gen"
    pkey = cell if cell in rt.pack.decl["prompts"] else "gen"
    system = system_prompt(compose(rt.pack, ckey, axes))
    tpl = rt.pack.prompt(pkey)
    user = render(tpl, _slots_for(tpl, {**slots, "feedback": (fb + "\n") if fb else ""}))
    sref: SchemaRef = rt.pack.schema(step["schema"])
    req = {
        "model": rt.ledger.served_model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "tools": None,
        "tool_choice": None,
        "response_format": response_format_of(sref, step["final_tool"]),
        "sampling": dict(rt.sampling),
        "extra_body": dict(rt.extra_body),
    }
    ctx = CallCtx(
        unit.id,
        ukey(attempt, sha_hex(fb) if fb else None),
        attempt,
        cell,
        assignment if cand == 0 else f"{assignment}#c{cand}",
    )
    res = await rt.ledger.call(req, ctx, 0)
    ch = res.raw["choices"][0]
    content = ch["message"].get("content") or ""
    form_error: str | None = None
    fields: Mapping[str, Any] | None = None
    try:
        d = json.loads(content)
        fields = d if isinstance(d, dict) else None
    except ValueError:
        fields = None
    if fields is None or validate(fields, sref):
        form_error, fields = "c1.form_parse", None
    tf = step.get("text_field", "text")
    text = str(fields.get(tf, "")) if fields is not None else ""
    cleaned, _ = clean_generated(text, unit.text) if text else ("", [])
    return (
        Draft(
            step["name"],
            fields,
            cleaned,
            attempt,
            cand,
            str(ch.get("finish_reason")),
            res.record["call_key"],
        ),
        form_error,
    )


def _check(
    rt: PackRuntime,
    draft: Draft,
    form_error: str | None,
    unit: PackUnit,
    assignment: Mapping[str, str],
) -> CheckReport:
    """엔진 내장 C1 + 단계 검사. 내장 항목이 하나라도 걸리면 그 글에는 묶음 검사를 돌리지 않는다(지금 두 도구와 같은 규칙)."""
    rep = CheckReport(True)
    hard: list[CheckOne] = []
    if form_error:
        hard.append(CheckOne(form_error, False, {"detail": "구조 출력 해석 실패"}))
    if draft.finish_reason == "length":
        hard.append(CheckOne("c1.truncated", False, {"detail": "finish_reason = length"}))
    if draft.fields is not None and draft.text:
        if is_refusal(draft.text):
            hard.append(CheckOne("c1.refusal", False, {"detail": draft.text[:40]}))
        elif is_empty_form(draft.text):
            hard.append(CheckOne("c1.empty_form", False, {"detail": "정리 뒤 비었거나 빈 양식"}))
    elif draft.fields is not None and not draft.text:
        hard.append(CheckOne("c1.empty_form", False, {"detail": "정리 뒤 비었거나 빈 양식"}))
    rep.all += hard
    rep.failed += hard
    if hard:
        rep.passed = False
        return rep
    for name, args, fails in _enabled_checks(rt, draft.step):
        fn = rt.plugins.of("check")
        info = next((p for p in fn if p.name == name), None)
        if info is None:
            raise GenError(
                "plugin_unknown", f"check 플러그인 {name!r} 가 없음", "plugins.registered"
            )
        r: CheckOne = info.fn(draft, unit, assignment, args)
        rep.all.append(r)
        if r.passed is False:
            (rep.failed if fails else rep.recorded).append(r)
    rep.passed = not rep.failed
    return rep


async def _run_step(
    rt: PackRuntime,
    unit: PackUnit,
    step: Mapping[str, Any],
    steps: Sequence[Mapping[str, Any]],
    slots: Mapping[str, str],
    axes: Mapping[str, str],
    assignment: str,
    ukey: Callable[[int, str | None], str],
    out: UnitOutcome,
) -> Draft | None:
    gen = rt.flow["generate"]
    n = int(gen.get("n", 1))
    r1 = int((rt.flow.get("rewrite") or {}).get("after_c1", 0))
    select = _plugin(rt, "select")
    feedback = _plugin(rt, "feedback")
    fb: str | None = None
    for attempt in range(r1 + 1):
        ncand = n if attempt == 0 else 1
        coros: list[Awaitable[tuple[Draft, str | None]]] = [
            _one_call(rt, unit, step, steps, slots, axes, attempt, assignment, ukey, fb, j)
            for j in range(ncand)
        ]
        got = await asyncio.gather(*coros, return_exceptions=True)
        cands: list[tuple[Draft, CheckReport]] = []
        transport: list[TransportFailure] = []
        for r in got:
            if isinstance(r, TransportFailure):
                transport.append(r)
            elif isinstance(r, BaseException):
                raise r
            else:
                cands.append((r[0], _check(rt, r[0], r[1], unit, axes)))
        if not cands:
            out.status, out.stage, out.reasons = "gen_failed", None, [transport[0].kind]
            return None
        if len(cands) > 1 and select is not None:
            keys = select([c for c, _ in cands], unit)
            order = sorted(
                range(len(cands)),
                key=lambda i: (len(cands[i][1].failed), *tuple(keys[i]), cands[i][0].cand),
            )
            draft, rep = cands[order[0]]
        else:
            draft, rep = cands[0]
        out.attempts.append(
            {
                "step": step["name"],
                "attempt": attempt,
                "unit_key": ukey(attempt, sha_hex(fb) if fb else None),
                "c1": {
                    c.check: "pass" if c.passed else ("skip" if c.passed is None else "fail")
                    for c in rep.all
                },
                "c1_failed": [{"check": c.check, "detail": dict(c.detail)} for c in rep.failed],
                "text_sha256": sha_hex(draft.text) if draft.text else None,
            }
        )
        if rep.passed:
            return draft
        if attempt == r1:
            out.status, out.stage = "check_failed", "c1"
            out.reasons = [c.check for c in rep.failed]
            out.extra["step"] = step["name"]
            return None
        fb = feedback(draft, rep, unit, axes) if feedback is not None else None
    return None


async def run_pack_unit(rt: PackRuntime, unit: PackUnit) -> UnitOutcome:
    """단위 하나 — §E3.1 의 순서(생성 단계들 → 레코드). 전송 결함은 단위 상태 `gen_failed`, 검사 탈락은 `check_failed{stage: c1, step}`."""
    validate_runtime(rt)
    out = UnitOutcome(unit.id, "generated")
    if unit.skip_reason:
        out.status, out.stage, out.reasons = "skipped", None, [unit.skip_reason]
        return out
    steps = rt.flow["generate"]["steps"]
    assign = _plugin(rt, "assign")
    axes: Mapping[str, str] = assign(unit, 0, rt.params) if assign else {}
    assignment = "/".join(f"{k}={axes[k]}" for k in sorted(axes))
    ukey = rt.unit_key(unit, assignment)
    slots: dict[str, str] = {"unit_id": unit.id, "source": unit.text}
    for c in rt.plugins.of("context"):
        slots.update(c.fn(unit, axes, rt.params))
    results: dict[str, Draft] = {}
    for step in steps:
        d = await _run_step(rt, unit, step, steps, slots, axes, assignment, ukey, out)
        if d is None:
            return out
        results[step["name"]] = d
        slots[step["name"]] = d.text  # 앞 단계 결과 → 뒤 단계 프롬프트 자리
        for k, v in (d.fields or {}).items():
            slots[f"{step['name']}.{k}"] = str(v)
    last = results[steps[-1]["name"]]
    out.text = last.text
    out.status = "generated"
    out.extra["steps"] = {k: v.text for k, v in results.items()}
    rec = _plugin(rt, "record")
    if rec is not None:
        out.extra["records"] = rec(out, unit, results, rt.params)
    return out
