# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: F401, N812 — 옛 이름을 다시 내보내는 것이 목적(시험·cli 호환), 모듈 한 글자 별칭(F·FC·G·K)
"""문답 실행 환경·열쇠 접착(docs/tools/qagen.md §4~§5, 생성 공통 §G3·§G6).

단위 흐름(생성·검사·고쳐 쓰기·왕복 답·판정·망침 — 옛 `process_slot`·`gen_attempt`·`roundtrip`·`judge_candidate`·`run_probes`)은 **엔진 `packflow` 로 옮겨 갔다**(단계 2 보완, 엔진 설계 §E3.1).
이 도구는 요청 쪽 `qgreq`·검사 쪽 `qgchk`·공용 타입 `qgtypes`(GE47 — 한 모듈이던 것을 가름)의 플러그인과 묶음 `pack/` 만 내놓고, 이 파일은 실행 환경(`RunEnv`)·열쇠 식 입력·엔진 입력(`runtime_of`)만 만든다.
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
from ._vendor.pmodel_gen import factcheck as FC
from ._vendor.pmodel_gen import packflow as PF
from ._vendor.pmodel_gen.runenv import RunEnvMixin, harness_version
from .params import KEY_SIDE, QagenParams
from .qgchk import (
    _LISTHEAD,
    _PLACEHOLDER,
    after_run,
    answer_shape_pass,
    bm25_sentence_end,
    break_candidate,
    build_cpt_record,
    c1_of,
    dedup_pass,
    key_named_check,
    mask_names,
    probe_order,
    recorded_tags,
    text_checks,
    think_leak_tool_aware,
    topic_name_note,
)
from .qgreq import (
    _APP_DEADLINE_WORDS,
    _APP_DIRECTION,
    _APP_TIME_UNITS,
    _APPLICATION_NOTE,
    _ARTICLE_NOTE,
    _BLANK_NOTE,
    _BLANK_NOTE_APPLICATION,
    _KEY_NOTE,
    _LANG_NOTE,
    _NOTES,
    _PROMPT_CELL,
    _REVERSE_NOTE,
    BLANK_MARK,
    PROMPT_GEN_ID,
    PROMPT_JUDGE_ID,
    PROMPT_RT_ID,
    QUOTE_SNAP_MIN,
    _article_note,
    _form_note,
    _key_note,
    _spec,
    answer_info,
    application_direction,
    blank_sentence,
    check_question_tool,
    feedback_of,
    gen_skill_names,
    gen_tools,
    judge_skill_names,
    judge_tools,
    law_name_tool,
    neighbor_tool,
    prompt_template,
    snap_judge_quotes,
    snap_quote,
    user_prompt,
)
from .qgtypes import (
    _ANNEX_PAREN,
    _ARTICLE_TITLE,
    _STEM_OK,
    BASE_C1,
    C1_IDS,
    C2_OUTCOMES,
    LEGAL_STRATA,
    QG_IDS,
    RULE_VERSION,
    SELF_CHECK_IDS,
    STRATA_ALL,
    TOOL,
    TOPIC_NAME_MAX,
    TOPIC_STRATA,
    CheckCtx,
    Chunk,
    ChunkPlan,
    SlotUnit,
    _titled,
    _without_titles,
    annex_of,
    assistant_content,
    attach_topics,
    candidate_text,
    check_ctx,
    chunk_status,
    final_text,
    form_axes,
    forms_of,
    is_addenda,
    law_name_table,
    law_title,
    make_chunk,
    neighbor_index,
    plan_run,
    plan_slots,
    run_chunks,
    stratum_of,
    take_spread,
    topic_name_usable,
    topic_names,
    user_content,
)

FINAL_Q = "QuestionOut"


FINAL_S = "StatementOut"


FINAL_JUDGE = "JudgeOut"


FINAL_RT = "RoundtripOut"


PACK_DIR = PK.PACK_DIR


SKILLS_DIR = PK.SKILLS_DIR


#: 출력 스키마(질문·참 진술·왕복 답·판정)와 판정 점검표·이유 코드 — 묶음 파일(`pack/schemas/*.json`·`pack/checklists/judge.yaml`)이 정본이고 코드는 읽어 쓴다(엔진 설계 §E4.3).
#: 점검표 V3(D2-0464 — CPT 문답 기준)·V4(판 3.2 = V3 + application_judgment)·이유 V3(multiple_answers 를 뺌)의 항목 이름·순서는 판정 스키마 enum 과 같아야 한다(시험이 대조).
_CHECKLIST = PK.pack().checklist("checklists/judge.yaml")


#: 점검표 V5(판 3.6 묶음 — D2-0492 ② (나): V4 + position_kept·false_value_false) = 묶음 점검표 항목 전부. V4·V3 은 옛 판정 기록 대조용 앞부분
QJ_CHECKLIST_V5 = tuple(it["id"] for it in _CHECKLIST["items"])


QJ_CHECKLIST_V4 = QJ_CHECKLIST_V5[:8]


QJ_CHECKLIST_V3 = QJ_CHECKLIST_V4[:-1]


QJ_REASONS_V3 = tuple(_CHECKLIST["reasons"])


Q_SCHEMA = copy.deepcopy(dict(PK.pack().schema("schemas/question.schema.json").obj))


S_SCHEMA = copy.deepcopy(dict(PK.pack().schema("schemas/statement.schema.json").obj))


RT_SCHEMA = copy.deepcopy(dict(PK.pack().schema("schemas/roundtrip.schema.json").obj))


JUDGE_SCHEMA = copy.deepcopy(dict(PK.pack().schema("schemas/judge.schema.json").obj))


def prompts_sha256() -> str:
    return G.sha_hex(
        "\x1e".join(
            [
                prompt_template(PROMPT_GEN_ID),
                prompt_template(PROMPT_RT_ID),
                prompt_template(PROMPT_RT_ID, "system.txt"),
                prompt_template(PROMPT_JUDGE_ID),
            ]
        )
    )


@dataclass
class RunEnv(RunEnvMixin):
    p: QagenParams
    ledger: G.CallLedger
    neighbors: dict[tuple[str, int], str]
    law_names: dict[str, str]
    ctx: CheckCtx
    max_len: int
    skills_dir: Path = SKILLS_DIR
    _skills: dict[str, G.Skill] = field(default_factory=dict)
    #: 교차 판정(판 2.5) — paired_models 가 이 run 의 모델을 가리키면 2차 판정·왕복·망침 표본 칸의 호출 장부(판정 모델 끝점)·그 모델의 등록부 항목·이름. 없으면(None) 같은 모델이 판정(옛 동작)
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

    def gen_skill_descriptors(self, su: Any) -> list[dict[str, Any]]:
        return [self.skill(n).descriptor() for n in gen_skill_names(su.stratum, su.form)]

    def gen_tool_descriptors(self, su: Any) -> list[dict[str, str]]:
        return [t.descriptor() for t in gen_tools(self, su)] if self.p.harness == "agent" else []

    def gen_prompt_descriptor(self) -> dict[str, str]:
        return {"id": PROMPT_GEN_ID, "sha256": G.sha_hex(prompt_template(PROMPT_GEN_ID))}

    def gen_sampling(self, prompt_chars: int, chunk_chars: int) -> dict[str, Any]:
        assert self.p.sampling is not None
        s = self.p.sampling[self.model_name]
        est_prompt = math.ceil(prompt_chars)  # 한 글자 ≈ 한 토큰으로 어림(보수적)
        mt = int(
            min(
                s.max_tokens_ratio * min(chunk_chars, 600) + 256, max(64, self.max_len - est_prompt)
            )
        )
        return {
            "temperature": s.temperature,
            "top_p": s.top_p,
            "top_k": s.top_k,
            "presence_penalty": s.presence_penalty,
            "max_tokens": max(64, mt),
        }


def key_base(env: RunEnv) -> dict[str, Any]:
    """`unit_key` 판 2 식의 단위 밖 부분(엔진 설계 §E7.3) — 엔진 `RunEnvMixin.key_base`."""
    return env.key_base()


def checker_version_of(env: RunEnv) -> str:
    """검사기 판 `ck-…`(엔진 설계 §E7.3) — 엔진 `RunEnvMixin.checker_version`(검증기 왕복 일치 규칙 `qa-roundtrip-1` 의 소스 sha256 포함). 생성 열쇠에는 안 듦."""
    return env.checker_version()


def unit_key_fn(env: RunEnv, su: SlotUnit) -> Any:
    return env.unit_key(su.id, su.chunk.sha256, su.assignment)


def runtime_of(env: RunEnv, *, tool_version: str, engine: Any) -> PF.PackRuntime:
    """실행 환경 → 엔진 흐름이 받는 `PackRuntime`(엔진 설계 §E3.1). 단위 흐름은 엔진 `packflow` 가 묶음 선언·플러그인 이름으로 돌리고, 이 도구는 그 입력만 만든다."""
    return env.runtime(
        lambda u: unit_key_fn(env, u),
        tool_version=tool_version,
        engine=engine,
        gen_sampling=env.gen_sampling,
    )
