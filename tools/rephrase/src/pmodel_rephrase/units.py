# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(G)
"""다르게쓰기 실행 환경·열쇠 접착(docs/tools/rephrase.md §3, 생성 공통 §G3·§G6).

단위 흐름(생성·검사·고쳐 쓰기·판정·망침)은 **엔진 `packflow` 로 옮겨 갔고**(엔진 설계 §E3.1), 실행 환경의 공통 몫(플러그인 해석·교차 판정 속성·열쇠 식 입력·엔진 입력)은
엔진 `RunEnvMixin`(§E2.3)이 갖는다. 이 파일은 다르게쓰기 고유 몫만 남긴다 — 묶음에서 읽는 점검표·스키마·프롬프트 이름, skill 이름, `RunEnv` 의 고유 칸·메서드, 열쇠 접착.
요청 쪽은 `rpreq`·검사 쪽은 `rpchk`·공용 타입은 `rptypes` 에서 **직접** 가져다 쓴다(옛 다시 내보내기는 지움).
"""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import gencore as G
from . import packdata as PK
from ._vendor.pmodel_gen import packflow as PF
from ._vendor.pmodel_gen.pack import compose
from ._vendor.pmodel_gen.runenv import RunEnvMixin, harness_version  # noqa: F401 — 시험이 이 이름으로 부름
from .params import KEY_SIDE, RephraseParams
from .rpchk import ALWAYS_ON, CHECK_SHORT
from .rpreq import AUDIENCE_PURPOSE, axes_for, gen_tools
from .rptypes import TOOL, Unit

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


# ───────────────────────────── skill 이름(묶음 compose 틀) ─────────────────────────────


def gen_skill_names(stratum: str, style: str) -> list[str]:
    return [sk.name for sk in compose(PK.pack(), "gen", axes_for(stratum, style))]


def judge_skill_names(stratum: str) -> list[str]:
    return [sk.name for sk in compose(PK.pack(), "judge", axes_for(stratum, "explanatory"))]


# ───────────────────────────── 실행 환경 ─────────────────────────────


@dataclass
class RunEnv(RunEnvMixin):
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

    TOOL_NAME = TOOL
    KEY_SIDE = KEY_SIDE

    def _pack(self) -> Any:
        return PK.pack()

    def _registry(self) -> Any:
        from .plugins import REGISTRY  # noqa: PLC0415 — 등록은 plugins 모듈을 import 할 때 일어남

        return REGISTRY

    def gen_skill_descriptors(self, u: Any) -> list[dict[str, Any]]:
        return [self.skill(n).descriptor() for n in gen_skill_names(u.stratum, u.style)]

    def gen_tool_descriptors(self, u: Any) -> list[dict[str, str]]:
        return [t.descriptor() for t in gen_tools(self, u)] if self.p.harness == "agent" else []

    def gen_prompt_descriptor(self) -> dict[str, str]:
        return {"id": PROMPT_GEN_ID, "sha256": G.sha_hex(prompt_template(PROMPT_GEN_ID))}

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


# ───────────────────────────── 열쇠 접착 · 칸 실행 ─────────────────────────────


def key_base(env: RunEnv) -> dict[str, Any]:
    """`unit_key` 판 2 식의 단위 밖 부분(엔진 설계 §E7.3) — 엔진 `RunEnvMixin.key_base`."""
    return env.key_base()


def checker_version_of(env: RunEnv) -> str:
    """검사기 판 `ck-…`(엔진 설계 §E7.3) — 엔진 `RunEnvMixin.checker_version`. 생성 열쇠에는 안 듦."""
    return env.checker_version()


def unit_key_fn(env: RunEnv, unit: Unit) -> Any:
    return env.unit_key(unit.id, unit.sha256, unit.assignment)


def runtime_of(env: RunEnv, *, tool_version: str, engine: Any) -> PF.PackRuntime:
    """실행 환경 → 엔진 흐름이 받는 `PackRuntime`(엔진 설계 §E3.1). 단위 흐름(생성·검사·고쳐 쓰기·판정·망침)은 엔진 `packflow` 가 묶음 선언·플러그인 이름으로 돌리고, 이 도구는 그 입력만 만든다."""
    return env.runtime(
        lambda u: unit_key_fn(env, u),
        tool_version=tool_version,
        engine=engine,
        gen_sampling=env.gen_sampling,
    )
