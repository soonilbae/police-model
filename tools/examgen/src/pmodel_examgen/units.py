# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(PK·PF)
"""examgen 실행 환경·열쇠 접착(docs/tools/examgen.md §4). 단위 흐름(쓰기·눈 가린 판정 두 단계·검사·고쳐 쓰기·판정·망침)은 엔진 `packflow` 가 돌리고,
이 파일은 실행 환경(`RunEnv` — 차단목록 열쇠)·열쇠 식 입력·엔진 입력(`runtime_of`)만 만든다."""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import packdata as PK
from ._vendor.pmodel_gen import packflow as PF
from ._vendor.pmodel_gen.ledger import CallLedger
from ._vendor.pmodel_gen.pack import Skill
from ._vendor.pmodel_gen.runenv import RunEnvMixin
from .params import KEY_SIDE, ExamgenParams
from .plan import ExamUnit

TOOL = "examgen"
PACK_DIR = PK.PACK_DIR
SKILLS_DIR = PK.SKILLS_DIR
PROMPT_IDS = ("gen.write", "gen.assess", "judge")
#: 쓰기 칸 출력 토큰 상한의 바탕 — 문장 하나(200자 안)와 짧은 칸 넷이라 원문 길이 비례 + 여유
WRITE_BASE_TOKENS = 512


@dataclass
class RunEnv(RunEnvMixin):
    p: ExamgenParams
    ledger: CallLedger
    keys: set[str]  # 차단목록 파생 층 열쇠(산출 진술의 보존 겹침 셈)
    max_len: int
    skills_dir: Path = SKILLS_DIR
    _skills: dict[str, Skill] = field(default_factory=dict)
    judge_ledger: CallLedger | None = None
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

    def gen_sampling(self, prompt_chars: int, source_chars: int) -> dict[str, Any]:
        """쓰기 칸 샘플링 — 출력이 문장 하나라 상한은 원천 길이 비례(한 글자 ≈ 한 토큰 어림, 보수적). 눈 가린 판정 단계는 엔진이 판정 칸 상수를 씀(gc-14)."""
        assert self.p.sampling is not None
        s = self.p.sampling[self.model_name]
        mt = int(
            min(
                s.max_tokens_ratio * min(source_chars, 400) + WRITE_BASE_TOKENS,
                max(256, self.max_len - math.ceil(prompt_chars)),
            )
        )
        return {
            "temperature": s.temperature,
            "top_p": s.top_p,
            "top_k": s.top_k,
            "presence_penalty": s.presence_penalty,
            "max_tokens": max(256, mt),
        }


def unit_key_fn(env: RunEnv, u: ExamUnit) -> Any:
    return env.unit_key(u.id, u.sha256, u.assignment or "")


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
        {
            "id": str(pk.decl["prompts"][c]["id"]),
            "sha256": hashlib.sha256(pk.prompt(c).encode("utf-8")).hexdigest(),
        }
        for c in PROMPT_IDS
    ]
