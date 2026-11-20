# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(PK·PF)
"""casegen 실행 환경·열쇠 접착(docs/tools/casegen.md §6). 단위 흐름(서류·문항 두 단계·검사·고쳐 쓰기·판정·망침)은 엔진 `packflow` 가 돌리고,
이 파일은 실행 환경(`RunEnv` — 검사 맥락: 차단목록 열쇠·근접 색인·가상 표·보존 조·원천 글)·열쇠 식 입력·엔진 입력(`runtime_of`)만 만든다."""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import nearhash as NH
from . import packdata as PK
from ._vendor.pmodel_gen import packflow as PF
from ._vendor.pmodel_gen.ledger import CallLedger
from ._vendor.pmodel_gen.pack import Skill
from ._vendor.pmodel_gen.runenv import RunEnvMixin
from .cgtypes import TOOL, CaseUnit
from .params import KEY_SIDE, CasegenParams
from .skeleton import SurrogateTables
from .statute import StatuteIndex

PACK_DIR = PK.PACK_DIR
SKILLS_DIR = PK.SKILLS_DIR
PROMPT_IDS = ("gen.render", "gen.questions", "judge")


@dataclass
class RunEnv(RunEnvMixin):
    p: CasegenParams
    ledger: CallLedger
    keys: set[str]  # 차단목록 파생 층 열쇠(cg.eval_match)
    near: NH.NearIndex | None  # 봉인 문항 근접 색인(cg.eval_near)
    tables: SurrogateTables  # 가상 이름·지명 표 + 실존 인물 차단 목록(cg.k1_names)
    held_article_keys: set[str]  # 보존 목록 법령 조 단위 열쇠(cg.k5_held_article)
    statute: StatuteIndex | None
    prec_texts: dict[str, str]  # 자리 판결 글(근거 좌표 대조)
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

    def source_texts(self, u: CaseUnit) -> dict[str, str]:
        """근거 좌표 대조 원천 — 자리 판결 글 + 자리에 실린 법령 문서 글."""
        out: dict[str, str] = {}
        if u.id in self.prec_texts:
            out[u.id] = self.prec_texts[u.id]
        if self.statute is not None:
            docs = {d.doc_id: d.text for d in self.statute.laws.values()}
            for s in u.sents:
                if s.source == "law" and s.doc_id in docs:
                    out[s.doc_id] = docs[s.doc_id]
        return out

    def gen_sampling(self, prompt_chars: int, source_chars: int) -> dict[str, Any]:
        """생성 칸 샘플링 — 서류 3~5·문항 3~5 를 한 번에 쓰므로 상한을 원천 길이에 비례(한 글자 ≈ 한 토큰 어림, 보수적)."""
        assert self.p.sampling is not None
        s = self.p.sampling[self.model_name]
        est_prompt = math.ceil(prompt_chars)
        mt = int(
            min(
                s.max_tokens_ratio * min(source_chars, 2400) + 1024,
                max(256, self.max_len - est_prompt),
            )
        )
        return {
            "temperature": s.temperature,
            "top_p": s.top_p,
            "top_k": s.top_k,
            "presence_penalty": s.presence_penalty,
            "max_tokens": max(256, mt),
        }


def unit_key_fn(env: RunEnv, u: CaseUnit) -> Any:
    return env.unit_key(u.id, u.sha256, u.assignment)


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
