# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: F401, N812 — 옛 이름을 다시 내보내는 것이 목적(시험·cli 호환)
"""다르게쓰기 실행 환경·열쇠 접착(docs/tools/rephrase.md §3, 생성 공통 §G3·§G6).

단위 흐름(생성·검사·고쳐 쓰기·판정·망침 — 옛 `process_unit`·`gen_attempt`·`judge_text`·`run_probes`)은 **엔진 `packflow` 로 옮겨 갔다**(단계 2 보완, 엔진 설계 §E3.1):
이 도구는 요청 쪽 `rpreq`·검사 쪽 `rpchk`·공용 타입 `rptypes` 의 플러그인과 묶음 `pack/` 만 내놓고, 이 파일은 실행 환경(`RunEnv`)·열쇠 식 입력·엔진 입력(`runtime_of`)만 만든다.
옛 이름은 아래에서 다시 내보낸다(시험·cli 호환).
"""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import gencore as G
from . import packdata as PK
from ._vendor.pmodel_gen import keys as KEYS
from ._vendor.pmodel_gen import packflow as PF
from ._vendor.pmodel_gen.cells.tool_loop import loop_runner_of
from ._vendor.pmodel_gen.endpoint import check_role_limits
from ._vendor.pmodel_gen.pack import compose, resolve_refs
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
        runner = loop_runner_of(getattr(self.p, "loop_runner", None))
        return {
            "kind": self.p.harness,
            "runner": runner.name if agent else "single_call",
            "version": runner.version if agent else harness_version(self.p.harness),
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


def runtime_of(env: RunEnv, *, tool_version: str, engine: Any) -> PF.PackRuntime:
    """실행 환경 → 엔진 흐름이 받는 `PackRuntime`(엔진 설계 §E3.1). 단위 흐름(생성·검사·고쳐 쓰기·판정·망침)은 엔진 `packflow` 가 묶음 선언·플러그인 이름으로 돌리고, 이 도구는 그 입력만 만든다."""
    p = env.p
    # 모델 역할 한도(엔진 설계 §E3.6) — 생성 모델 하나·판정 모델 짝 하나 안인지 시작 전에 봄(넘으면 role_model_not_allowed)
    check_role_limits(
        {
            "generator": [p.model],
            **({"judge": [env.judge_ledger]} if env.judge_ledger is not None else {}),
        }
    )
    resolved = resolve_refs(PK.pack(), p)
    return PF.PackRuntime(
        tool=TOOL,
        pack=PK.pack(),
        flow=resolved["flow"],
        loop=resolved["loop"],
        plugins=env.resolved(),
        params=p,
        ledger=env.ledger,
        sampling={},
        extra_body=env.extra_body,
        unit_key=lambda u, _a: unit_key_fn(env, u),
        shared=env,
        role_ledgers={
            "generator": [env.ledger],
            **({"judge": [env.judge_ledger]} if env.judge_ledger is not None else {}),
        },
        role_extra_body={"generator": env.extra_body, "judge": env.judge_extra_body},
        role_separate={
            "generator": env.separate_channel,
            "judge": env.judge_separate_channel,
        },
        gen_sampling=env.gen_sampling,
        judge_sampling=env.judge_sampling,
        judge_identity=env.judge_identity(),
        loop_runner=loop_runner_of(getattr(p, "loop_runner", None)),
        seed=p.seed,
        tool_version=tool_version,
        engine=engine,
    )
