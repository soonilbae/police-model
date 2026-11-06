# SPDX-License-Identifier: Apache-2.0
"""verdict 파라미터(docs/tools/verdict.md §7). tool.toml [parameters] 는 이 모델에서 생성한다(toolspec).

모든 모델이 `extra="forbid"`·`frozen=True`(중첩까지). 값은 **config 한 곳**에서만 온다(레시피 params_from_config — 도구 상수는 config 에 두지 않음).
한 파라미터 = config 키 하나 — 대응표 `CONFIG_PATHS`(prereg 의 config 사본 키 이름이 되고, 시험이 실제 config 와 대조).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

_STRICT = ConfigDict(extra="forbid", frozen=True)

#: 파라미터 → config 점 경로. prereg.json `config_snapshot` 의 키이자 `prereg.intact` 가 다시 대조하는 값.
CONFIG_PATHS: dict[str, str] = {
    "g1_tasks": "stop_rule.g1_tasks",
    "g1_task_weight": "stop_rule.g1_task_weight",
    "g1_any_task_negative": "stop_rule.g1_any_task_negative",
    "pilot_gain_threshold_pp": "stop_rule.pilot_gain_threshold_pp",
    "trend_rule": "stop_rule.trend_rule",
    "min_cpt_gain_pp": "stop_rule.min_cpt_gain_pp",
    "indeterminate_default": "stop_rule.indeterminate_default",
    "g3_caseqa": "stop_rule.g3_caseqa",
    "caseqa_gate_min": "stop_rule.caseqa_gate_min",
    "forgetting_limits": "stop_rule.forgetting_limits",
    "replay_bump_on_violation": "stop_rule.replay_bump_on_violation",
    "pilot_tokens": "stop_rule.pilot_tokens",
    "pilot_budget_share": "stop_rule.pilot_budget_share",
    "pilot_share_alert_max": "stop_rule.pilot_share_alert_max",
    "pilot_seeds": "stop_rule.pilot_seeds",
    "cpt_budget_tokens": "cpt.budget_tokens",
    "regroup_unit": "holdout.regroup_unit",
    "polqa_split": "holdout.polqa_split",
    "audit_sample_per_task": "holdout.audit_sample_per_task",
    "audit_max_error_rate": "holdout.audit_max_error_rate",
    "polqa_subject_subscores": "holdout.polqa_subject_subscores",
    "mcq_scoring": "bench.mcq_scoring",
    "mcq_position": "bench.mcq_position",
    "thinking_mode": "base_model.thinking_mode",
    "bootstrap_n": "eval.bootstrap_n",
    "learning_curve_checkpoints": "experiments.learning_curve_checkpoints",
}
#: 판정식에 드는 사람 값 — null 이면 `human_value_missing`(prereg 를 만들지 않음). cpt_budget_tokens 는 본 예산 미정이 정상이라 뺌.
HUMAN_VALUES = ("trend_rule",)
TREND_RULES = ("ci_slope_positive", "point_slope_positive", "last_step_positive")
#: 이 판에서 구현한 값(나머지는 `param_value_not_implemented`) — tool.toml [parameters] 의 implemented 사본.
IMPLEMENTED = {
    "g1_task_weight": ["equal", "by_items"],
    "g1_any_task_negative": ["worsened", "indeterminate"],
    "trend_rule": list(TREND_RULES),
}


class ArtRef(BaseModel):
    model_config = _STRICT
    ref: str
    content_id: str = Field(pattern=r"^merkle:sha256:[0-9a-f]{64}$")
    path: str = Field(pattern=r"^<output>/")


class CaseqaGateMin(BaseModel):
    model_config = _STRICT
    items: int = Field(ge=0)
    records: int = Field(ge=0)


class ForgettingLimits(BaseModel):
    model_config = _STRICT
    bundle_avg_pp: float = Field(ge=0)
    single_task_pp: float = Field(ge=0)
    longctx_bpb_rel_pct: float = Field(ge=0)
    overrefusal_pp: float = Field(ge=0)


class PolqaSplit(BaseModel):
    model_config = _STRICT
    tune: int = Field(ge=0)
    gate: int = Field(ge=0)
    reserve: int = Field(ge=0)


class McqScoring(BaseModel):
    model_config = _STRICT
    measure: list[Literal["letter_likelihood", "generate_parse"]] = Field(min_length=1)
    judge_same_family: Literal["letter_likelihood", "generate_parse"]
    judge_vs_instruct: Literal["letter_likelihood", "generate_parse"]
    preregister: bool


class VerdictParams(BaseModel):
    model_config = _STRICT
    holdout_ids: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "보존 ID 목록 id_registry v0.1 참조 — oc·prereg 의 입력(spine 이 넣음)"
        },
    )
    oc: ArtRef | None = Field(
        default=None,
        json_schema_extra={"doc": "작동특성 표 oc_table 참조 — prereg 의 입력(승인된 판)"},
    )
    prereg: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "사전 등록 preregistration 참조 — judge 의 입력(승인된 판만 spine 이 풀어 줌)"
        },
    )
    scores: ArtRef | None = Field(
        default=None,
        json_schema_extra={"doc": "문항 단위 점수 기록 산출물 참조 — judge 의 입력(문항 글 없음)"},
    )
    g1_tasks: list[str] = Field(
        min_length=1, json_schema_extra={"doc": "판정 과제(config stop_rule.g1_tasks)"}
    )
    g1_task_weight: Literal["equal", "by_items"] = Field(
        json_schema_extra={
            "doc": "과제 가중(config stop_rule.g1_task_weight)",
            "implemented": ["equal", "by_items"],
        }
    )
    g1_any_task_negative: Literal["worsened", "indeterminate"] = Field(
        json_schema_extra={
            "doc": "어느 과제든 CI 상한 < 0 일 때의 판정(config stop_rule.g1_any_task_negative)",
            "implemented": ["worsened", "indeterminate"],
        }
    )
    pilot_gain_threshold_pp: float = Field(
        ge=0, json_schema_extra={"doc": "중단 문턱 %p(config stop_rule.pilot_gain_threshold_pp)"}
    )
    trend_rule: (
        Literal["ci_slope_positive", "point_slope_positive", "last_step_positive"] | None
    ) = Field(
        default=None,
        json_schema_extra={
            "doc": "추세가 「양」인 정의(config stop_rule.trend_rule — 사람 결정 D2-0392, null 이면 human_value_missing)",
            "implemented": list(TREND_RULES),
        },
    )
    min_cpt_gain_pp: float = Field(
        ge=0, json_schema_extra={"doc": "기대 최소 이득 %p(config stop_rule.min_cpt_gain_pp)"}
    )
    indeterminate_default: str = Field(
        min_length=1,
        json_schema_extra={
            "doc": "판단 불가일 때의 기본 행동(config stop_rule.indeterminate_default)"
        },
    )
    g3_caseqa: Literal["advisory", "gate"] = Field(
        json_schema_extra={"doc": "G3 사건기록 경로(config stop_rule.g3_caseqa)"}
    )
    caseqa_gate_min: CaseqaGateMin = Field(
        json_schema_extra={"doc": "CaseQA 승격 최소 규모(config stop_rule.caseqa_gate_min)"}
    )
    forgetting_limits: ForgettingLimits = Field(
        json_schema_extra={"doc": "안전장치 한계(config stop_rule.forgetting_limits)"}
    )
    replay_bump_on_violation: float = Field(
        ge=0,
        json_schema_extra={
            "doc": "안전장치 위반 때 replay 올리는 폭(config stop_rule.replay_bump_on_violation)"
        },
    )
    pilot_tokens: int = Field(
        ge=0, json_schema_extra={"doc": "파일럿 CPT 규모 하한 토큰(config stop_rule.pilot_tokens)"}
    )
    pilot_budget_share: float = Field(
        ge=0,
        json_schema_extra={
            "doc": "파일럿 = max(pilot_tokens, 본 예산 × 이 값)(config stop_rule.pilot_budget_share)"
        },
    )
    pilot_share_alert_max: float = Field(
        ge=0,
        json_schema_extra={"doc": "파일럿 비율 알림 상한(config stop_rule.pilot_share_alert_max)"},
    )
    pilot_seeds: int = Field(
        ge=1, json_schema_extra={"doc": "B1 데이터 순서 시드 수(config stop_rule.pilot_seeds)"}
    )
    cpt_budget_tokens: int | None = Field(
        default=None,
        ge=0,
        json_schema_extra={
            "doc": "본 CPT 예산 토큰(config cpt.budget_tokens — null 이면 본 예산 미정)"
        },
    )
    regroup_unit: list[str] = Field(
        min_length=1,
        json_schema_extra={"doc": "묶음 연결 성분의 네 키(config holdout.regroup_unit)"},
    )
    polqa_split: PolqaSplit = Field(
        json_schema_extra={"doc": "기출 분할 수(config holdout.polqa_split)"}
    )
    audit_sample_per_task: int = Field(
        ge=1,
        json_schema_extra={
            "doc": "과제마다 표본 감사 문항 수(config holdout.audit_sample_per_task)"
        },
    )
    audit_max_error_rate: float = Field(
        ge=0,
        le=1,
        json_schema_extra={"doc": "감사 강등 오류율 상한(config holdout.audit_max_error_rate)"},
    )
    polqa_subject_subscores: bool = Field(
        json_schema_extra={
            "doc": "기출 과목별 하위 점수 보고(config holdout.polqa_subject_subscores)"
        }
    )
    mcq_scoring: McqScoring = Field(
        json_schema_extra={"doc": "MCQ 채점 형식(config bench.mcq_scoring)"}
    )
    mcq_position: Literal["balanced_cyclic", "random_once", "pride"] = Field(
        json_schema_extra={"doc": "정답 위치 처리(config bench.mcq_position)"}
    )
    thinking_mode: str = Field(
        min_length=1, json_schema_extra={"doc": "추론 모드 정책(config base_model.thinking_mode)"}
    )
    bootstrap_n: int = Field(
        ge=100,
        json_schema_extra={
            "doc": "bootstrap 반복 수 B(config eval.bootstrap_n) — ci-1 꼬리 수가 1 이상이려면 39 이상"
        },
    )
    learning_curve_checkpoints: list[float] = Field(
        min_length=2,
        json_schema_extra={
            "doc": "학습 곡선 지점(config experiments.learning_curve_checkpoints) — 오름차순, 기울기에는 둘 이상 필요"
        },
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra={"doc": "로그 수준(cache_ignore)"}
    )
