# SPDX-License-Identifier: Apache-2.0
"""sft 파라미터(계약 판 1 — docs/tools/sft.md §12, 구현 회차 S1). tool.toml [parameters] 는 이 모델에서 생성한다(toolspec).

모든 모델이 `extra="forbid"`·`frozen=True`(중첩까지). 기본값은 여기에만 둔다. 모델 이름·등록부 항목은 파라미터가 아니다(D2-0593 — 모델은 입력 content_id 로 열쇠에 듦).
S1 범위: train 명령의 전체 학습 경로. S2: preflight 명령 · 제어 입력 preflight(train)·probe(preflight) · gpu_peak_tflops. S3: LoRA(training_method = lora · lora).
init_points·제어 입력(파일럿 셋·이음 넷)은 S4 가 더한다
(더할 때 기본 null 이면 정체에서 빠지게 — ADDED_PARAMS_OMIT_IF_DEFAULT).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

_STRICT = ConfigDict(extra="forbid", frozen=True)
#: 더하기만인 파라미터 — 값이 기본값이면 params 해시·resolved_config 에서 뺀다(S2~S4 가 더할 때 여기에 이름을 올림)
ADDED_PARAMS_OMIT_IF_DEFAULT: tuple[str, ...] = ("preflight", "probe")
COMMANDS = ("train", "preflight")


class ArtRef(BaseModel):
    model_config = _STRICT
    ref: str
    content_id: str = Field(pattern=r"^merkle:sha256:[0-9a-f]{64}$")
    path: str = Field(pattern=r"^<output>/")


class Lora(BaseModel):
    """LoRA 설정(sft.md §6.2 — 구현 회차 S3, 공용 엔진 사본 _vendor/pmodel_train/lora). dropout 은 0 만 구현(D2-0597 — precheck params.lora_fit)."""

    model_config = _STRICT
    r: int = Field(ge=1)
    alpha: float = Field(gt=0)
    targets: Literal["all_linear", "attention", "qv"]
    dropout: float = Field(ge=0, lt=1)


class Schedule(BaseModel):
    """학습률 일정(sft.md §6.1) — 예열 몫(전체 걸음 비 · 최소 10 걸음) → 정점 lr → 감쇠 꼴로 끝 걸음에 floor_share × lr."""

    model_config = _STRICT
    warmup_share: float = Field(ge=0, lt=0.5)
    decay: Literal["linear", "cosine"]
    floor_share: float = Field(ge=0, lt=1)


class Memory(BaseModel):
    """정확 계산 절감(sft.md §6.1 — cpt §15.6 과 같은 동일성 조건). 판 1 S1 구현: activation_checkpointing · fused_loss(동일성 시험 통과 구조만)."""

    model_config = _STRICT
    activation_checkpointing: bool = False
    fused_loss: bool = False


class SftParams(BaseModel):
    model_config = _STRICT
    records: ArtRef = Field(
        json_schema_extra={
            "doc": "지시학습 혼합 mixed_training_jsonl 참조 {ref, content_id, path} — spine 이 넣음(하나만)"
        }
    )
    init: ArtRef = Field(
        json_schema_extra={
            "doc": "출발 체크포인트 checkpoint_hf(is_a 하위 포함) 참조 — spine 이 넣음"
        }
    )
    chat_source: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "틀 출처 — 기반 출발이면 짝 공식 지시 모델의 반입 산출(checkpoint_hf), 지시 출발이면 없음(sft.md §4.1)"
        },
    )
    engine: Literal["hf"] = Field(default="hf", json_schema_extra={"doc": "학습 엔진(판 1 = hf)"})
    training_method: Literal["full", "lora"] = Field(
        default="full",
        json_schema_extra={
            "doc": "학습 방식 — full(전체 매개변수, 기본 D2-0127 ②) | lora(2×2·C — sft.md §6.2). lora 면 파라미터 lora 가 있어야 함",
            "implemented": ["full", "lora"],
        },
    )
    lora: Lora | None = Field(
        default=None,
        json_schema_extra={
            "doc": "LoRA 설정 {r, alpha, targets(all_linear = 각 층 주의 q·k·v·o + MLP gate·up·down · attention · qv), dropout(0 만 구현)}(config sft.lora_arm.adapter · "
            "sft.instruct_start.adapter — sft.md §6.2). training_method = lora ⇔ 이 칸이 있음(어긋나면 param_invalid). 동결 기반 bf16 + 어댑터(B = 0 시작 — 첫 걸음 전 모델 = 출발 모델) 학습, "
            "산출 final 은 병합 가중치(W + alpha ÷ r · B · A, fp32 로 셈해 bf16) + adapter/ 폴더(PEFT 꼴)"
        },
    )
    lr: float | None = Field(
        gt=0,
        json_schema_extra={"doc": "정점 학습률 — null 이면 시작하지 않음(param_value_missing)"},
    )
    epochs: int = Field(ge=1, json_schema_extra={"doc": "바퀴 수"})
    records_per_step: int | None = Field(
        ge=1,
        json_schema_extra={
            "doc": "걸음당 기록 수 R(장 수 num_gpus 의 배수) — null 이면 시작하지 않음(param_value_missing)"
        },
    )
    schedule: Schedule = Field(
        json_schema_extra={"doc": "학습률 일정 {warmup_share, decay, floor_share}"}
    )
    seq_len: int = Field(
        ge=8,
        json_schema_extra={
            "doc": "시퀀스 길이 — 기록 하나가 한 시퀀스 안에 다 들어가야 함(넘는 기록은 빼고 셈)"
        },
    )
    seed: int = Field(
        ge=0, json_schema_extra={"doc": "데이터 순서·표집 시드(갈래 덩이 잎 — CPT 시드와 짝)"}
    )
    records_share: float = Field(
        default=1.0,
        gt=0,
        le=1,
        json_schema_extra={
            "doc": "몫 표집(sha256 순 앞 ⌈share × N⌉ — 기반 출발 파일럿 0.05·시범 짧은 지시학습 0.10)"
        },
    )
    generation_template_required: bool = Field(
        default=True,
        json_schema_extra={
            "doc": "D2-0045 표시 틀 필수 — false 는 판 1 미구현(param_value_not_implemented)",
            "implemented": [True],
        },
    )
    num_gpus: int = Field(
        default=1, ge=1, json_schema_extra={"doc": "장 수(≥ 2 = FSDP2 분할 학습)"}
    )
    gpu_memory_gb: float = Field(
        gt=0, json_schema_extra={"doc": "GPU 한 장 메모리(GB) — 사전 메모리 검사"}
    )
    headroom_share: float = Field(
        default=0.10,
        ge=0,
        lt=1,
        json_schema_extra={
            "doc": "장당 메모리 여유 몫(compute.train_memory_headroom_share — 사전 검사에만, cache_ignore)"
        },
    )
    memory: Memory = Field(
        default_factory=Memory,
        json_schema_extra={"doc": "정확 계산 절감 {activation_checkpointing, fused_loss}"},
    )
    resume_every_steps: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "재개 상태 간격(걸음 — 최근 둘만 둠). null = 쓰지 않음 · cache_ignore(산출 바이트 불변)"
        },
    )
    preflight: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "승인된 출발 전 점검 sft_preflight 참조 — train 만(spine 이 넣음, 본 크기 단계는 배선으로 필수). 제어 입력이라 권리·parents 밖. "
            "받으면 precheck edges.preflight_same 가 같은 자료·모델 모양·틀 출처 줄·대조 칸인지 대조(다르면 preflight_mismatch — sft.md §11). preflight 명령은 받지 않음"
        },
    )
    probe: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "망각 문항 forgetting_probe 참조 — 판 1 S2 는 preflight 만(점검 ⑨ — init 채점 = probe 의 eval 기준 점수). 제어 입력이라 권리·parents 밖. "
            "train 의 조기 신호 채점은 구현 회차 S4(받으면 param_value_not_implemented)"
        },
    )
    gpu_peak_tflops: float | None = Field(
        default=None,
        gt=0,
        json_schema_extra={
            "doc": "GPU 한 장 bf16 밀집 최대 연산량 TFLOPS(config compute.gpu_peak_bf16_tflops) — preflight 만(점검 ⑦ MFU 보고용), 다른 명령은 받지 않음 · cache_ignore"
        },
    )
    limit: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "표본 실행 — 걸음 상한(일정은 전체 T 기준 그대로). spine --limit"
        },
    )
