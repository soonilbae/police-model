# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(G·PK·PF·NH)
"""SFT 문답 실행 환경·열쇠 접착(docs/tools/sftgen.md §6·§7). 단위 흐름(생성 두 단계·검사·고쳐 쓰기·판정·망침)은 엔진 `packflow` 가 돌리고,
이 파일은 실행 환경(`RunEnv` — 검사 맥락: 차단목록 열쇠·근접 색인·법령 이름 표)·열쇠 식 입력·엔진 입력(`runtime_of`)만 만든다."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import gencore as G
from . import nearhash as NH
from . import packdata as PK
from ._vendor.pmodel_gen import packflow as PF
from ._vendor.pmodel_gen.runenv import RunEnvMixin
from .params import KEY_SIDE, SftgenParams
from .sgtypes import TOOL, SlotUnit

PACK_DIR = PK.PACK_DIR
SKILLS_DIR = PK.SKILLS_DIR
PROMPT_IDS = ("gen.question", "gen.answer", "judge")


@dataclass
class RunEnv(RunEnvMixin):
    p: SftgenParams
    ledger: G.CallLedger
    keys: set[str]  # 차단목록 파생 층 열쇠(sg.eval_match)
    near: NH.NearIndex | None  # 봉인 문항 근접 색인(sg.eval_near)
    law_names: set[str]  # 법령 정식 이름 표(입력 조각의 원천 필드)
    max_len: int
    skills_dir: Path = SKILLS_DIR
    _skills: dict[str, G.Skill] = field(default_factory=dict)
    judge_ledger: G.CallLedger | None = None
    judge_spec: Any = None
    judge_name: str | None = None
    plugins: Any = None
    _key_base: dict[str, Any] | None = None

    TOOL_NAME = TOOL
    KEY_SIDE = KEY_SIDE

    def _pack(self) -> Any:
        return PK.pack()

    def _registry(self) -> Any:
        from .plugins import REGISTRY  # noqa: PLC0415 — 등록은 plugins 모듈을 import 할 때 일어남

        return REGISTRY

    def gen_sampling(self, prompt_chars: int, chunk_chars: int) -> dict[str, Any]:
        """생성 칸 샘플링 — 응답은 서술이라 상한을 조각 길이에 비례해(질문 단계도 같은 식, 짧게 끝남)."""
        assert self.p.sampling is not None
        s = self.p.sampling[self.model_name]
        est_prompt = math.ceil(prompt_chars)  # 한 글자 ≈ 한 토큰으로 어림(보수적)
        mt = int(
            min(
                s.max_tokens_ratio * min(chunk_chars, 1200) + 256,
                max(64, self.max_len - est_prompt),
            )
        )
        return {
            "temperature": s.temperature,
            "top_p": s.top_p,
            "top_k": s.top_k,
            "presence_penalty": s.presence_penalty,
            "max_tokens": max(64, mt),
        }


def unit_key_fn(env: RunEnv, su: SlotUnit) -> Any:
    return env.unit_key(su.id, su.sha256, su.assignment)


def runtime_of(env: RunEnv, *, tool_version: str, engine: Any) -> PF.PackRuntime:
    """실행 환경 → 엔진 흐름이 받는 `PackRuntime`(엔진 설계 §E3.1)."""
    return env.runtime(
        lambda u: unit_key_fn(env, u),
        tool_version=tool_version,
        engine=engine,
        gen_sampling=env.gen_sampling,
    )


def prompt_ids() -> list[dict[str, str]]:
    pk = PK.pack()
    return [
        {"id": str(pk.decl["prompts"][c]["id"]), "sha256": G.sha_hex(pk.prompt(c))}
        for c in PROMPT_IDS
    ]
