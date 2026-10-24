# SPDX-License-Identifier: Apache-2.0
"""cpt train 파라미터(계약 판 1 — docs/tools/cpt.md §4). tool.toml [parameters] 는 이 모델에서 생성한다(toolspec).

모든 모델이 `extra="forbid"`·`frozen=True`(중첩까지). 기본값은 여기에만 둔다. `num_workers` 는 비결정 도구라 두지 않는다(설계 §6.2).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

_STRICT = ConfigDict(extra="forbid", frozen=True)


class ArtRef(BaseModel):
    model_config = _STRICT
    ref: str
    content_id: str = Field(pattern=r"^merkle:sha256:[0-9a-f]{64}$")
    path: str = Field(pattern=r"^<output>/")


class Schedule(BaseModel):
    model_config = _STRICT
    budget_tokens: int = Field(ge=1)
    seq_len: int = Field(ge=8)
    micro_batch: int = Field(ge=1)
    grad_accum: int = Field(ge=1)
    lr_peak: float = Field(gt=0)
    warmup_steps: int = Field(ge=0)
    decay: Literal["linear_to_zero"]
    seed: int = Field(ge=0)
    dtype: Literal["bf16", "fp32"]


class TrainParams(BaseModel):
    model_config = _STRICT
    train: ArtRef = Field(
        json_schema_extra={"doc": "학습 데이터 binidx 참조 {ref, content_id, path} — spine 이 넣음"}
    )
    init: ArtRef = Field(
        json_schema_extra={"doc": "시작 체크포인트 checkpoint_hf 참조 — spine 이 넣음"}
    )
    engine: Literal["hf", "automodel", "megatron"] = Field(
        default="hf", json_schema_extra={"doc": "학습 엔진", "implemented": ["hf"]}
    )
    schedule: Schedule = Field(
        json_schema_extra={"doc": "학습 일정(config cpt.tiny_wiring — 배선용 tiny 값)"}
    )
    training_method: Literal["full", "lora"] = Field(
        json_schema_extra={
            "doc": "학습 방식(config base_model.training_method)",
            "implemented": ["full"],
        }
    )
    gpus: int = Field(
        ge=1,
        json_schema_extra={"doc": "config compute.gpus — 메모리 검사 상한으로만 읽음(판 1 은 1장)"},
    )
    gpu_memory_gb: int = Field(
        ge=1, json_schema_extra={"doc": "config compute.gpu_memory_gb — 한 장 메모리(GB)"}
    )
    limit: int | None = Field(
        default=None, ge=1, json_schema_extra={"doc": "최대 옵티마이저 스텝(표본 실행, 공통 §A3)"}
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra={"doc": "로그 수준(cache_ignore)"}
    )
