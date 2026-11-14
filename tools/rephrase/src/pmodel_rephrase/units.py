# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, F401 — 모듈 한 글자 별칭(F·FC·G), 옛 이름을 다시 내보내는 것이 목적(시험·cli 호환)
"""다르게쓰기 상태 기계 접착 — 칸 실행(생성·판정)·열쇠·실행 환경·망침 표본(docs/tools/rephrase.md §3, 생성 공통 §G3·§G6).

단계 2 에서 이 모듈의 규칙 코드는 갈라져 나갔다(엔진 설계 §E9.4·GE47): 요청 쪽 `rpreq`(배정·사용자 메시지·LLM 도구·피드백) · 검사 쪽 `rpchk`(C1 검사·다양성·고르기·망침·레코드) ·
공용 타입 `rptypes`. 이 파일은 그 셋을 엔진 사본(`_vendor/pmodel_gen`)의 칸·상태 기계에 잇는 접착이다 — 묶음 자료(skill·프롬프트·스키마·점검표)는 `pack/` 파일이 정본이다.
옛 이름은 아래에서 다시 내보낸다(시험·cli 호환).
"""

from __future__ import annotations

import asyncio
import copy
import dataclasses
import math
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import diversity as D
from . import gencore as G
from . import packdata as PK
from . import rpcheck as RC
from . import sentcheck as SCK
from ._vendor.pmodel_gen import factcheck as FC
from ._vendor.pmodel_gen import keys as KEYS
from ._vendor.pmodel_gen.pack import compose, render
from .params import KEY_SIDE, RephraseParams
from .rpchk import (
    ALWAYS_ON,
    C1_IDS,
    CHECK_SHORT,
    Candidate,
    break_fact,
    build_cpt_piece,
    c1_of,
    diversity_of,
    eval_hit,
    is_refusal_text,
    pick_break_kind,
    probe_order,
    recorded_below_floor,
    run_fact_checks,
    select_keys,
)
from .rpreq import (
    AUDIENCE_PURPOSE,
    C2_FB_MAX_CHARS,
    C2_FB_QUOTE_CHARS,
    C2_FB_QUOTES,
    HARD_WHY,
    ITEM_FIX,
    ITEM_FIX_BY_STYLE,
    ITEM_LABEL,
    REASON_FIX,
    SPEECH_LINE,
    assign,
    axes_for,
    c2_failed_items,
    c2_feedback_of,
    check_draft_tool,
    checklist_block,
    explain_failures,
    feedback_of,
    gen_tools,
    judge_tools,
    law_name_tool,
    neighbor_tool,
    read_source_tool,
    styles_for,
    units_from,
    user_prompt,
    verify_quote_tool,
)
from .rptypes import (
    LEGAL_STRATA,
    STRATA_ALL,
    TABLE_HEAVY_SHARE,
    TOOL,
    Unit,
    law_name_table,
    neighbor_index,
    norm1,
    speech_level_of,
    stratum_of,
    take_spread,
)

FINAL_GEN = "RephraseOut"
FINAL_JUDGE = "JudgeOut"
PACK_DIR = PK.PACK_DIR
SKILLS_DIR = PK.SKILLS_DIR
PROMPT_GEN_ID, PROMPT_JUDGE_ID = PK.pack().prompt_id("gen"), PK.pack().prompt_id("judge")
#: 판정 점검표(판 2.13 일곱 항목)·이유 코드·스키마 — 묶음 파일(`pack/checklists/judge.yaml`·`pack/schemas/*.json`)이 정본이고 코드는 읽어 쓴다(엔진 설계 §E4.3).
#: 점검표 항목·이유가 판정 스키마의 enum 과 같은지는 시험이 대조한다.
_CHECKLIST = PK.pack().checklist("checklists/judge.yaml")
RJ_CHECKLIST_V3 = tuple(it["id"] for it in _CHECKLIST["items"])
RJ_REASONS = tuple(_CHECKLIST["reasons"])
GEN_SCHEMA = copy.deepcopy(dict(PK.pack().schema("schemas/rephrase.schema.json").obj))
JUDGE_SCHEMA = copy.deepcopy(dict(PK.pack().schema("schemas/judge.schema.json").obj))


_PROMPT_CELL = {PROMPT_GEN_ID: "gen", PROMPT_JUDGE_ID: "judge"}


def prompt_template(pid: str) -> str:
    """프롬프트 틀 글 — 묶음 `prompts/<칸>.user.txt`(id 는 사람이 읽는 판 이름)."""
    return PK.pack().prompt(_PROMPT_CELL[pid])


def prompts_sha256() -> str:
    return G.sha_hex(
        prompt_template(PROMPT_GEN_ID)
        + "\x1e"
        + prompt_template(PROMPT_JUDGE_ID)
        + "\x1e"
        + G.canonical(AUDIENCE_PURPOSE)
    )


def harness_version(kind: str) -> str:
    """도구 반복 구현의 판 — 지금은 자체 `own` 반복(옛 값은 `deepagents-0.7.32`, 엔진 설계 §E9.5 ①②)."""
    return "single_call-1" if kind != "agent" else G.LOOP_VERSION


# ───────────────────────────── skill 이름(묶음 compose 틀) ─────────────────────────────


def gen_skill_names(stratum: str, style: str) -> list[str]:
    return [sk.name for sk in compose(PK.pack(), "gen", axes_for(stratum, style))]


def judge_skill_names(stratum: str) -> list[str]:
    return [sk.name for sk in compose(PK.pack(), "judge", axes_for(stratum, "explanatory"))]


# ───────────────────────────── 실행 환경 ─────────────────────────────


@dataclass
class RunEnv:
    p: RephraseParams
    ledger: G.CallLedger
    neighbors: dict[tuple[str, int], str]
    law_names: dict[str, str]
    eval_keys: set[str]
    max_len: int
    skills_dir: Path = SKILLS_DIR
    _skills: dict[str, G.Skill] = field(default_factory=dict)
    #: 교차 판정(판 2.5) — paired_models 가 이 run 의 모델을 가리키면 2차 판정 칸의 호출 장부(판정 모델 끝점)·그 모델의 등록부 항목·이름. 없으면(None) 같은 모델이 판정(옛 동작)
    judge_ledger: G.CallLedger | None = None
    judge_spec: Any = None
    judge_name: str | None = None
    #: 이 run 이 쓰는 플러그인 — 묶음 선언 ∪ 설정을 등록표에서 푼 것(`Resolved`). 시험이 직접 만든 환경은 None 이면 처음 쓸 때 푼다
    plugins: Any = None
    _key_base: dict[str, Any] | None = None

    def resolved(self) -> Any:
        if self.plugins is None:
            from .plugins import REGISTRY  # noqa: PLC0415 — 등록은 plugins 모듈을 import 할 때 일어남

            self.plugins = REGISTRY.resolve(PK.pack())
        return self.plugins

    def plugin(self, kind: str, name: str | None = None) -> Any:
        """묶음이 고른 플러그인의 함수 — 이름이 없으면 그 종류의 첫 번째."""
        ps = self.resolved().of(kind)
        for p_ in ps:
            if name is None or p_.name == name:
                return p_.fn
        raise G.GenError(
            "plugin_unknown",
            f"{kind} 플러그인 {name or ''} 가 묶음에 없습니다",
            "plugins.registered",
        )

    # ── 레코드·단위 장부에 남는 정체(엔진 설계 §E7.3)
    def harness_identity(self) -> dict[str, Any]:
        agent = self.p.harness == "agent"
        return {
            "kind": self.p.harness,
            "runner": G.LOOP_NAME if agent else "single_call",
            "version": harness_version(self.p.harness),
        }

    def gen_skill_descriptors(self, u: Any) -> list[dict[str, Any]]:
        return [self.skill(n).descriptor() for n in gen_skill_names(u.stratum, u.style)]

    def gen_tool_descriptors(self, u: Any) -> list[dict[str, str]]:
        return [t.descriptor() for t in gen_tools(self, u)] if self.p.harness == "agent" else []

    def gen_prompt_descriptor(self) -> dict[str, str]:
        return {"id": PROMPT_GEN_ID, "sha256": G.sha_hex(prompt_template(PROMPT_GEN_ID))}

    def pack_identity(self) -> dict[str, Any]:
        return PK.pack().identity()

    def gencore_identity(self) -> dict[str, Any]:
        return {"version": G.GENCORE_VERSION, "tree": G.gencore_tree()}

    def skill(self, name: str) -> G.Skill:
        if name not in self._skills:
            self._skills[name] = G.load_skill(self.skills_dir, name)
        return self._skills[name]

    @property
    def model_name(self) -> str:
        assert self.p.model is not None
        return self.p.model.name

    @property
    def extra_body(self) -> dict[str, Any]:
        assert self.p.model is not None
        return self.p.model.extra_body()

    @property
    def separate_channel(self) -> bool:
        assert self.p.model is not None
        return self.p.model.separate_channel

    # ── 교차 판정 — 판정 칸(판정·망침 표본)은 이 셋을 씀. 교차가 아니면 생성 모델 것과 같음
    @property
    def paired(self) -> bool:
        return self.judge_ledger is not None

    @property
    def jledger(self) -> G.CallLedger:
        return self.judge_ledger or self.ledger

    @property
    def judge_extra_body(self) -> dict[str, Any]:
        return self.judge_spec.extra_body() if self.paired else self.extra_body

    @property
    def judge_separate_channel(self) -> bool:
        return self.judge_spec.separate_channel if self.paired else self.separate_channel

    @property
    def judge_sampling(self) -> dict[str, Any]:
        """판정 칸(2차 판정·왕복·망침 표본) 샘플링 — `judge_max_tokens` 가 null 이면 계약 상수 그대로(옛 요청과 같은 바이트)."""
        if self.p.judge_max_tokens is None:
            return dict(G.JUDGE_SAMPLING)
        return dict(G.JUDGE_SAMPLING, max_tokens=int(self.p.judge_max_tokens))

    def judge_identity(self) -> dict[str, Any] | None:
        """교차 판정일 때만 판정 모델의 이름·서빙 id(단위 줄 c2·단위 장부 머리·열쇠에 적음). 아니면 None — 옛 기록과 같은 바이트."""
        if not self.paired:
            return None
        sp = self.judge_spec
        return {
            "name": self.judge_name,
            "repo": sp.repo,
            "revision": sp.revision,
            "served_model": self.jledger.served_model,
            "request_fields": dict(sp.request_fields or {}) or None,
        }

    def gen_sampling(self, prompt_chars: int, chunk_chars: int) -> dict[str, Any]:
        assert self.p.sampling is not None
        s = self.p.sampling[self.model_name]
        est_prompt = math.ceil(prompt_chars)  # 한 글자 ≈ 한 토큰으로 어림(보수적)
        mt = int(min(s.max_tokens_ratio * chunk_chars + 256, max(64, self.max_len - est_prompt)))
        return {
            "temperature": s.temperature,
            "top_p": s.top_p,
            "top_k": s.top_k,
            "presence_penalty": s.presence_penalty,
            "max_tokens": max(64, mt),
        }

    def enabled_checks(self) -> set[str]:
        on = {CHECK_SHORT[k] for k in self.p.fact_checks}
        return (
            on | set(ALWAYS_ON)
        )  # 수치+경계어(boundary_pairs)는 rp.numbers 의 한 갈래 — 켜짐은 boundary_terms 가 있는지(boundary_on)


# ───────────────────────────── 칸 실행 ─────────────────────────────


def key_base(env: RunEnv) -> dict[str, Any]:
    """`unit_key` 판 2 식의 단위 밖 부분(엔진 설계 §E7.3) — 요청 쪽 파라미터(표지 `request` ∪ 요청 쪽 플러그인이 읽는 것)·요청 쪽 플러그인 기술자·묶음 요청 지문·엔진 사본 지문·역할 모델."""
    if env._key_base is None:
        res = env.resolved()
        p = env.p
        dump = p.model_dump(mode="json")
        params = KEYS.params_of_side(dump, KEY_SIDE, "request", extra=res.reads_params("request"))
        if "sampling" in params:  # 이 run 모델의 것만(다른 모델 표본 설정이 열쇠를 흔들지 않게)
            params["sampling"] = p.sampling[env.model_name].model_dump() if p.sampling else None
        roles: dict[str, Any] = {
            "generator": [
                {
                    "name": env.model_name,
                    "repo": p.model.repo if p.model else None,
                    "revision": p.model.revision if p.model else None,
                    "served_model": env.ledger.served_model,
                }
            ]
        }
        ji = env.judge_identity()
        if ji is not None:  # 교차 판정 — 판정 모델이 열쇠에 듦(없으면 같은 모델 판정)
            roles["judge"] = [ji]
        env._key_base = KEYS.unit_key_base(
            tool=TOOL,
            pack=PK.pack().identity(),
            plugins=res.request_descriptors(),
            gencore={"version": G.GENCORE_VERSION, "tree_digest": G.gencore_tree()},
            harness=env.harness_identity(),
            roles=roles,
            params=params,
            base_seed=p.seed,
        )
    return env._key_base


def checker_version_of(env: RunEnv) -> str:
    """검사기 판 `ck-…`(엔진 설계 §E7.3) — 엔진 사본 tree_digest·묶음 검사 쪽 지문·검사 쪽 플러그인 기술자·검사 쪽 파라미터·검증기. 생성 열쇠에는 안 듦."""
    res = env.resolved()
    params = KEYS.params_of_side(
        env.p.model_dump(mode="json"), KEY_SIDE, "check", extra=res.reads_params("check")
    )
    return KEYS.checker_version(
        gencore={"version": G.GENCORE_VERSION, "tree_digest": G.gencore_tree()},
        check_digest=PK.pack().check_digest,
        plugins=res.check_descriptors(),
        params=params,
        verifiers=res.verifier_descriptors(),
    )


def unit_key_fn(env: RunEnv, unit: Unit) -> Any:
    return KEYS.unit_key_fn(
        key_base(env), unit_id=unit.id, chunk_sha256=unit.sha256, assignment=unit.assignment
    )


async def gen_attempt(
    env: RunEnv, unit: Unit, attempt: int, fb: str | None, ukey: Any, cand: int = 0
) -> G.GenAttempt:
    skills = [env.skill(n) for n in gen_skill_names(unit.stratum, unit.style)]
    system = G.compose_system_prompt(skills)
    user = user_prompt(
        unit,
        fb,
        speech_level_of(env.p, unit.audience),
        env.p.boundary_terms,
        SCK.qualifier_lines(unit.text)
        if "rp.hedges" in env.enabled_checks()
        else (),  # 판 2.13 — qualifiers 는 hedges 의 한 갈래
    )
    sampling = env.gen_sampling(len(system) + len(user), len(unit.text))
    # 판 2.11 n-best — 후보 j ≥ 1 은 배정 글에 「#c{j}」 를 붙여 호출 시드가 달라짐(후보 0 은 옛 호출과 같은 바이트 → 캐시 재생이 됨)
    assignment = unit.assignment if cand == 0 else f"{unit.assignment}#c{cand}"
    ctx = G.CallCtx(
        unit.id, ukey(attempt, G.sha_hex(fb) if fb else None), attempt, "gen", assignment
    )
    try:
        if env.p.harness == "agent":
            run = await G.run_agent(
                env.ledger,
                ctx,
                system_prompt=system,
                user_prompt=user,
                tools=gen_tools(env, unit),
                final_schema=GEN_SCHEMA,
                final_name=FINAL_GEN,
                call_limit=int(env.p.agent_max_model_calls or 3),
                sampling=sampling,
                extra_body=env.extra_body,
            )
            structured, status = run.structured, run.status
            keys, raws, n, sc, finish = (
                run.call_keys,
                run.raws,
                run.n_calls,
                run.tool_uses.get("check_draft", 0),
                run.finish_reasons,
            )
        else:
            structured, res = await G.run_single(
                env.ledger,
                ctx,
                system_prompt=system,
                user_prompt=user,
                schema=GEN_SCHEMA,
                schema_name=FINAL_GEN,
                sampling=sampling,
                extra_body=env.extra_body,
            )
            status = "ok" if structured is not None else "no_structured"
            keys, raws, n, sc = [res.record["call_key"]], [res.raw], 1, 0
            finish = [str(res.raw["choices"][0].get("finish_reason"))]
    except G.AuthFailure as e:
        raise G.GenError(
            "endpoint_auth_failed", "끝점이 인증을 거부했습니다(401/403)", "endpoint.key_present"
        ) from e
    text = (
        structured.get("text")
        if isinstance(structured, dict) and isinstance(structured.get("text"), str)
        else None
    )
    if text is not None:
        text = unicodedata.normalize("NFC", FC.fix_fullwidth(text))
    form_error = None
    if status == "call_limit":
        form_error = "c1.call_limit"
    elif text is None:
        form_error = "c1.form_parse"
    return G.GenAttempt(
        text=text,
        form_error=form_error,
        truncated="length" in finish,
        think=G.think_leak(raws, text or "", separate_channel=env.separate_channel),
        call_keys=keys,
        n_calls=n,
        self_check_calls=sc,
        raws=raws,
    )


async def judge_text(
    env: RunEnv,
    unit: Unit,
    text: str,
    c1: G.C1Result | None,
    attempt: int,
    ukey: Any,
    *,
    cell: str = "judge",
) -> G.JudgeOutcome:
    jn = judge_skill_names(unit.stratum)
    skills = [env.skill(n) for n in jn]
    system = G.compose_system_prompt(skills)
    user = render(
        PK.pack().prompt("judge"),
        {
            "unit_id": unit.id,
            "style": unit.style,
            "source": unit.text,
            "candidate": text,
            "c1_summary": G.c1_summary_text(c1, RC.labels()),
        },
    )
    ctx = G.CallCtx(unit.id, ukey(attempt, None), attempt, cell, unit.assignment)
    try:
        run = await G.run_agent(
            env.jledger,
            ctx,
            system_prompt=system,
            user_prompt=user,
            tools=judge_tools(env, unit, c1),
            final_schema=JUDGE_SCHEMA,
            final_name=FINAL_JUDGE,
            call_limit=int(env.p.judge_max_model_calls or 4),
            sampling=env.judge_sampling,
            extra_body=env.judge_extra_body,
        )
    except G.AuthFailure as e:
        raise G.GenError(
            "endpoint_auth_failed", "끝점이 인증을 거부했습니다(401/403)", "endpoint.key_present"
        ) from e
    res = G.check_judge_snapped(
        run.structured,
        unit.text,
        RJ_REASONS,
        status=run.status,
        checklist_items=RJ_CHECKLIST_V3,
    )
    return G.JudgeOutcome(
        res, run.call_keys, run.n_calls, [s.descriptor() for s in skills], run.status
    )


async def gen_nbest(env: RunEnv, unit: Unit, ukey: Any, state: dict[str, Any]) -> G.GenAttempt:
    """판 2.11 n-best — 첫 생성 칸을 독립 시드로 n 번 돌려 후보마다 C1 을 전부 돌리고, 모든 검사를 통과한 것 가운데 다양성이 가장 높은 하나를 골라 돌려줌(그 하나만 상태 기계의 C1·C2 로 감).
    통과한 후보가 없으면 탈락 검사가 가장 적은(같으면 다양성 높은) 후보 — 재시도 피드백이 그 글을 가리킴. 일부 후보의 전송 실패는 건너뜀(전부 실패하면 단위 gen_failed).
    합쳐 돌려주는 GenAttempt 의 호출 수·호출 열쇠는 모든 후보의 합(고른 후보 것이 앞)이라 비용과 장부가 맞음."""
    n = env.p.n_candidates
    res = await asyncio.gather(
        *(gen_attempt(env, unit, 0, None, ukey, cand=j) for j in range(n)), return_exceptions=True
    )
    cands: list[Candidate] = []
    transport: list[G.TransportFailure] = []
    for j, r in enumerate(res):
        if isinstance(r, G.TransportFailure):
            transport.append(r)
        elif isinstance(r, BaseException):
            raise r
        else:
            text, _ = G.clean_generated(r.text, unit.text) if r.text is not None else ("", [])
            cands.append(
                Candidate(
                    j,
                    r,
                    text,
                    c1_of(env, unit, r, text),
                    diversity_of(env, unit, text) if text else D.measure(unit.text, "", unit.style),
                )
            )
    if not cands:
        raise transport[0]
    keys = env.plugin("select")(
        cands, unit
    )  # 정렬 열쇠 튜플(GE32) — 엔진 규칙: (탈락 검사 수 ↑, 열쇠 ↑, 후보 번호 ↑)
    best = min(range(len(cands)), key=lambda i: (len(cands[i].c1.failed), *keys[i], cands[i].j))
    best = cands[best]
    state["nbest"] = {
        "n": n,
        "picked": best.j,
        "transport_failed": len(transport),
        "candidates": [
            {
                "cand": c.j,
                "call_keys": list(c.g.call_keys),
                "n_calls": c.g.n_calls,
                "text_sha256": G.sha_hex(c.text) if c.text else None,
                "c1_failed": [f["check"] for f in c.c1.failed],
                "diversity": c.dv.as_dict() if c.text else None,
            }
            for c in sorted(cands, key=lambda c: c.j)
        ],
    }
    others = [c for c in sorted(cands, key=lambda c: c.j) if c is not best]
    return dataclasses.replace(
        best.g,
        call_keys=[*best.g.call_keys, *(k for c in others for k in c.g.call_keys)],
        n_calls=sum(c.g.n_calls for c in cands),
        self_check_calls=sum(c.g.self_check_calls for c in cands),
    )


async def process_unit(env: RunEnv, unit: Unit) -> G.UnitOutcome:
    ukey = unit_key_fn(env, unit)
    state: dict[str, Any] = {}

    async def gen(attempt: int, fb: str | None) -> G.GenAttempt:
        if attempt == 0 and env.p.n_candidates > 1:
            return await gen_nbest(env, unit, ukey, state)
        return await gen_attempt(env, unit, attempt, fb, ukey)

    def c1(g: G.GenAttempt, text: str) -> G.C1Result:
        r = c1_of(env, unit, g, text)
        state["text"] = text  # 되돌림 피드백이 지난 초안(정리한 글)을 되돌려 줌
        state["attempt"] = state.get("attempt", -1) + 1
        # 자연스러움 신호는 마지막 시도 것만 남김(measure rephrase.fluency — 검사를 껐어도 잼). 글이 없으면 재지 않음(None)
        lv = speech_level_of(env.p, unit.audience)
        state["fluency"] = (
            {**FC.fluency_signals(unit.text, text, speech_level=lv), "level_known": lv is not None}
            if text
            else None
        )
        return r

    async def judge(text: str, c1res: G.C1Result) -> G.JudgeOutcome:
        return await judge_text(env, unit, text, c1res, state["attempt"], ukey)

    c1_fb, c2_fb = (
        env.plugin("feedback", "rp.c1_feedback"),
        env.plugin("feedback", "rp.c2_feedback"),
    )

    def feedback(res: G.C1Result, g: G.GenAttempt) -> str:
        return c1_fb(res, g, env=env, unit=unit, text=state.get("text"))

    def c2_feedback(jo: G.JudgeOutcome, text: str) -> str | None:
        return c2_fb(unit, jo, text)

    out = await G.run_state_machine(
        unit.id,
        source=unit.text,
        gen=gen,
        c1=c1,
        judge=judge,
        unit_key=ukey,
        feedback=feedback,
        c2_feedback=c2_feedback if env.p.c2_retry else None,
    )
    if (
        out.c2 is not None and env.paired
    ):  # 교차 판정 — 어느 모델이 판정했는지 단위 줄에 남김(같은 모델 판정이면 이 칸이 없음 = 옛 줄과 같음)
        out.c2["judge_model"] = env.judge_identity()
    out.extra = {
        "split": (unit.row["metadata"]["chunk"].get("pilot") or {}).get("split"),
        "stratum": unit.stratum,
        "style": unit.style,
        "audience": unit.audience,
        "ukey": out.attempts[-1]["unit_key"] if out.attempts else None,
        "final_attempt": state.get("attempt", 0),
        "fluency": state.get("fluency"),
    }
    # 판 2.11 — 마지막 시도 글의 다양성(검사를 껐어도 잼). 글이 없으면 None(재지 않음 — 0 이 아님)
    last = out.text if out.status == "generated" else state.get("text")
    out.extra["diversity"] = diversity_of(env, unit, last).as_dict() if last else None
    out.extra["below_floor"] = bool(
        out.status == "check_failed" and out.stage == "c1" and out.reasons == [D.CHECK_ID]
    ) or recorded_below_floor(env, out.status, out.extra["diversity"])
    if "nbest" in state and out.attempts and "transport" not in out.attempts[0]:
        out.extra["nbest"] = state["nbest"]
    return out


async def run_probes(
    env: RunEnv, units: Mapping[str, Unit], outcomes: Sequence[G.UnitOutcome]
) -> dict[str, Any] | None:
    """판정 감도 — C2 를 통과한 후보 가운데 sha256 순 앞 judge_probes 개를 사실 하나(숫자·경계어·양태·부정·단서 — 갈래 고르기 pick_break_kind) 바꿔 같은 판정 에이전트(새 대화)로 다시 판정. 망친 글은 산출에 들어가지 않음."""
    k = env.p.judge_probes
    if k <= 0:
        return None
    ok = {o.unit_id: o for o in outcomes if o.status == "generated" and o.text}
    unbreakable = 0
    items: list[tuple[Unit, str, str, G.UnitOutcome]] = []
    terms = env.p.boundary_terms or FC.DEFAULT_BOUNDARY_TERMS
    per_kind: Counter = Counter()
    breaker = env.plugin("breaker")
    for uid in probe_order(env.p.seed, ok):
        if len(items) >= k:
            break
        o = ok[uid]
        broken = breaker(o.text or "", terms, per_kind)
        if broken is None:
            unbreakable += 1
            continue
        kind, bad = broken
        per_kind[kind] += 1
        items.append((units[uid], bad, kind, o))

    async def one(it: tuple[Unit, str, str, G.UnitOutcome]) -> bool:
        unit, bad, _kind, o = it
        ukey = unit_key_fn(env, unit)
        jo = await judge_text(
            env, unit, bad, None, int(o.extra.get("final_attempt", 0)), ukey, cell="probe"
        )
        return jo.result.outcome != "pass"

    got = await asyncio.gather(*[one(i) for i in items]) if items else []
    n, caught = len(got), sum(1 for g in got if g)
    kinds = Counter(i[2] for i in items)
    return {
        "n": n,
        "caught": caught,
        "sensitivity": G.pct(caught, n),
        "unbreakable": unbreakable,
        "by_kind": dict(sorted(kinds.items())),
        "caught_by_kind": dict(
            sorted(Counter(i[2] for i, g in zip(items, got, strict=True) if g).items())
        ),
        "items": [
            {"unit_id": i[0].id, "kind": i[2], "caught": g} for i, g in zip(items, got, strict=True)
        ],
    }
