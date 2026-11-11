# SPDX-License-Identifier: Apache-2.0
"""cpt train 파라미터(계약 판 1 — docs/tools/cpt.md §4). tool.toml [parameters] 는 이 모델에서 생성한다(toolspec).

모든 모델이 `extra="forbid"`·`frozen=True`(중첩까지). 기본값은 여기에만 둔다. `num_workers` 는 비결정 도구라 두지 않는다(설계 §6.2).

`num_gpus`·`activation_checkpointing` 은 판 2 이후에 더한 파라미터(분할 학습, docs/tools/cpt.md §13)다 — 기본값이면 params 해시에서
빠져(`ADDED_PARAMS_OMIT_IF_DEFAULT`, checks.params_for_identity) 옛 run 과 정체(params_hash·resolved_config)가 같다.
`headroom_share`(D2-0429, §14)는 그 목록이 아니라 `cache_ignore` — 사전 검사에만 쓰여 산출을 바꾸지 않으므로 값이 달라도 정체에 들지 않는다.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

_STRICT = ConfigDict(extra="forbid", frozen=True)
#: 더하기만인 파라미터 — 값이 기본값이면 params 해시·resolved_config 에서 뺀다(tool.toml [compat] 근거, docs/tools/cpt.md §13.6)
ADDED_PARAMS_OMIT_IF_DEFAULT = ("num_gpus", "activation_checkpointing")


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
        json_schema_extra={
            "doc": "config compute.gpus — 장비의 GPU 장 수 선언(num_gpus 의 상한 검사에만 읽음. 몇 장으로 학습할지는 num_gpus)"
        },
    )
    gpu_memory_gb: int = Field(
        ge=1, json_schema_extra={"doc": "config compute.gpu_memory_gb — 한 장 메모리(GB)"}
    )
    headroom_share: float = Field(
        default=0.10,
        ge=0,
        lt=1,
        json_schema_extra={
            "doc": "config compute.train_memory_headroom_share — 활성값·조각 여유 몫(0 이상 1 미만). 장당 필요 추정이 (1 − 이 값) × gpu_memory_gb 를 넘으면 gpu_memory_insufficient. 기본 0.10 은 옛 상수 0.9 와 같은 판정을 하는 호환용(레시피 run 은 config 값을 실음). 사전 검사에만 쓰여 산출 바이트를 바꾸지 않으므로 cache_ignore — 값을 바꿔도 정체·run_key 불변(docs/tools/cpt.md §14.2)"
        },
    )
    num_gpus: int = Field(
        default=1,
        ge=1,
        json_schema_extra={
            "doc": "학습에 쓰는 GPU 장 수(레시피에서 config compute.gpus 로 실을 수 있음). 1 = 한 장·단일 프로세스(지금 경로 그대로), 2 이상 = FSDP2 분할 학습(docs/tools/cpt.md §13) — 한 걸음의 전체 시퀀스 수(micro_batch × grad_accum)가 이 값으로 나뉘어야 함. 기본값(1)이면 params 해시에서 빠짐"
        },
    )
    activation_checkpointing: bool = Field(
        default=False,
        json_schema_extra={
            "doc": "활성값 체크포인팅(역전파에서 층 활성값을 다시 계산해 메모리를 줄임 — 속도는 느려짐). 기본값(false)이면 params 해시에서 빠짐"
        },
    )
    limit: int | None = Field(
        default=None, ge=1, json_schema_extra={"doc": "최대 옵티마이저 스텝(표본 실행, 공통 §A3)"}
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra={"doc": "로그 수준(cache_ignore)"}
    )

    @model_validator(mode="after")
    def _num_gpus_fits(self) -> TrainParams:
        """num_gpus 는 장비 선언(gpus) 안이고, 한 걸음의 시퀀스를 장마다 똑같이 나눌 수 있어야 함(docs/tools/cpt.md §13.2)."""
        if self.num_gpus > self.gpus:
            raise ValueError(f"num_gpus {self.num_gpus} 가 gpus {self.gpus}(장비 선언)보다 큼")
        per_step = self.schedule.micro_batch * self.schedule.grad_accum
        if per_step % self.num_gpus:
            raise ValueError(
                f"한 걸음의 시퀀스 수 micro_batch × grad_accum = {per_step} 가 num_gpus {self.num_gpus} 로 나누어떨어지지 않음"
            )
        return self
