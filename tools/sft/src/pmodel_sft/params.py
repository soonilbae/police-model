# SPDX-License-Identifier: Apache-2.0
"""sft 파라미터(계약 판 2 — docs/tools/sft.md §12 · §42.5, 구현 회차 S1 · 판 7 SFT-impl-A). tool.toml [parameters] 는 이 모델에서 생성한다(toolspec).

모든 모델이 `extra="forbid"`·`frozen=True`(중첩까지). 기본값은 여기에만 둔다. 모델 이름·등록부 항목은 파라미터가 아니다(D2-0593 — 모델은 입력 content_id 로 열쇠에 듦).
S1 범위: train 명령의 전체 학습 경로. S2: preflight 명령 · 제어 입력 preflight(train)·probe(preflight) · gpu_peak_tflops. S3: LoRA(training_method = lora · lora).
S4b(판 4): mfu_report_below(preflight 만, cache_ignore).
S4: 명령 train-part · init_points/init_point_tokens(학습 곡선 출발) · 이음 넷(resume·alarm_model·alarm_results·alarm_reference) ·
파일럿 셋(pilot_model·pilot_results·reference_results) · alarm_points(정체 안)·alarm_judge·pilot_gate(cache_ignore) · train 의 probe(조기 신호).
A2(판 2 보강 — §42.22): 명령 train-keep · save_epoch(train-keep 만 · 대조 열쇠 밖) · 경찰 상승 짝 domain_results·domain_reference(제어 입력 — §8.1 ⑤).
T3-S(판 2 보강 — §42.28): 명령 train-adapter(LoRA 만 · 병합 없음) · export-adapter(입력 lora_final·init 만) · 학습 파라미터 여덟(TRAINING_REQUIRED)을 명령별 필수로 —
  학습 명령은 필수 그대로(검증 문맥 command 로 가름 · 문맥 없음 = 학습 명령), export-adapter 는 받으면 param_invalid. 생성 표 required 칸은 false 가 됨(run 열쇠와 무관).
(더할 때 기본 null 이면 정체에서 빠지게 — ADDED_PARAMS_OMIT_IF_DEFAULT. init 도 init_points 를 받는 run 에서는 null 이라 같은 규칙).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, model_validator

_STRICT = ConfigDict(extra="forbid", frozen=True)
#: 한 장 + tolerance 거부 문구(sft.md §42.5 — cpt.md §15.40 ① 의 문구에서 키만 sft.training.kernel_determinism)
KERNEL_TOLERANCE_ONE_GPU = (
    "한 장 학습은 같은 기계에서 비트까지 같음을 약속합니다(cpt.md §13.5) — kernel_determinism: tolerance 는 "
    "여러 장(num_gpus ≥ 2)에서만 받습니다. 이 run 에 싣지 않거나 config sft.training.kernel_determinism 을 bitwise 로 두세요"
)
#: 더하기만인 파라미터 — 값이 기본값이면 params 해시·resolved_config 에서 뺀다(S2~S4 가 더할 때 여기에 이름을 올림)
ADDED_PARAMS_OMIT_IF_DEFAULT: tuple[str, ...] = (
    "preflight",
    "probe",
    "init",
    "init_points",
    "init_point_tokens",
    "resume",
    "alarm_model",
    "alarm_results",
    "alarm_reference",
    "pilot_model",
    "pilot_results",
    "reference_results",
    "alarm_points",
    "alarm_judge",
    "pilot_gate",
    "gpu_peak_tflops",  # §34 ②(감사 TT3) — cache_ignore 에서 정체 안으로(preflight 만 받음 · 기본 null 이면 빠짐)
    "kernel_determinism",  # 판 2 §42.5(D2-0826 ③) — 기본 bitwise 면 빠짐(기존 실행 열쇠 바이트 불변)
    "save_epoch",  # 〔A2 — §42.22 ②〕 train-keep 만 · 기본 null 이면 빠짐(train·train-part·preflight 의 실행 열쇠 바이트 불변)
    "domain_results",  # 〔A2 — §8.1 ⑤〕 경찰 상승 짝(제어 입력) — 받지 않으면 빠짐
    "domain_reference",
    "lora_final",  # 〔T3-S — §42.28 ④〕 export-adapter 만 · 받지 않으면 빠짐(기존 명령의 실행 열쇠 바이트 불변)
    # 〔S-full — §42.30·§42.31·§42.32〕 받지 않으면(기본 null) 빠짐 — 기존 run 의 실행 열쇠·resolved params 바이트 불변
    "weight_decay",  # §42.30 — null = SFT_OPT_V1 의 0.0
    "split",  # §42.31 판 1.1 — 학습·검증 공통 분할(train·train-keep·preflight·trained-ids)
    "val_share",  # §42.31 판 1.1 — split 명령만
    "trace",  # §42.32 — trained-ids 만
    "checkpoint",  # §42.32 — trained-ids 만(선택)
    "left",  # §42.31 판 1.3 — compare-ids 만
    "right",
)
COMMANDS = (
    "train",
    "train-part",
    "train-keep",
    "preflight",
    "train-adapter",
    "export-adapter",
    "split",
    "trained-ids",
    "compare-ids",
)
#: 〔T3-S — §42.28 ④〕 어댑터 꺼내기(학습 없음) — 받는 파라미터 = 입력 lora_final·init 뿐(spine 이 넣는 표본 상한 limit · 엔진 이름 engine 은 받음)
EXPORT_COMMAND = "export-adapter"
EXPORT_ACCEPTS = ("lora_final", "init", "limit", "engine")
#: 〔S-full — §42.31·§42.32〕 학습 없는 읽기 전용 명령 셋(CPU · GPU·가중치 없음)과 받는 파라미터(spine 이 넣는 limit·engine 은 받음 — 셈에 쓰지 않음).
#: split 의 records_share 는 판 1.3 에서 1.0 만 구현(분할 명령에 시드가 없어 1.0 미만 몫 표집을 학습 run 의 표집과 맞출 수 없음 — 계약 질문)
SPLIT_COMMAND = "split"
IDS_COMMAND = "trained-ids"
COMPARE_COMMAND = "compare-ids"
COMMAND_ACCEPTS: dict[str, tuple[str, ...]] = {
    EXPORT_COMMAND: EXPORT_ACCEPTS,
    SPLIT_COMMAND: ("records", "records_share", "val_share", "limit", "engine"),
    IDS_COMMAND: (
        "trace",
        "records",
        "init",
        "chat_source",
        "split",
        "checkpoint",
        "limit",
        "engine",
    ),
    COMPARE_COMMAND: ("left", "right", "limit", "engine"),
}
#: 학습하지 않는 명령(학습 파라미터 여덟을 받지 않음 — 받는 것은 COMMAND_ACCEPTS 만)
NO_TRAIN_COMMANDS = tuple(COMMAND_ACCEPTS)
#: 학습 명령의 필수 파라미터(§42.28 ④ — 이전 생성 표의 required = true 여덟). 학습 명령(문맥 command 가 export-adapter 가 아니면)은 키가 있어야 하고
#: NULLABLE_REQUIRED 밖은 null 도 안 됨(이전 pydantic 필수 검사와 같은 뜻), export-adapter 는 값이 있으면 거부
TRAINING_REQUIRED = (
    "records",
    "lr",
    "epochs",
    "records_per_step",
    "schedule",
    "seq_len",
    "seed",
    "gpu_memory_gb",
)
NULLABLE_REQUIRED = (
    "lr",
    "records_per_step",
)  # null 이면 시작 전 검사가 param_value_missing(이전과 같음)
#: 제어·이음 입력(학습 자체를 정하지 않는 입력) — 대조 열쇠(params_digest·pilot_digest)에서 뺌(sft.md §12 「대조 열쇠 둘」 — 조각 사슬의 앞뒤 조각·파일럿과 본 run 이
#: 같은 학습 설정인지 보는 열쇠라, 조각마다·본 run 마다 다른 이음·제어 입력은 들지 않음. 실행 열쇠(derivation_key)에는 그대로 듦)
CONTROL_PARAMS: tuple[str, ...] = (
    "preflight",
    "probe",
    "resume",
    "alarm_model",
    "alarm_results",
    "alarm_reference",
    "pilot_model",
    "pilot_results",
    "reference_results",
    "domain_results",  # 〔A2 — §8.1 ⑤〕 경찰 상승 짝(제어 입력 — 권리·parents·대조 열쇠 밖)
    "domain_reference",
    # 〔A2 — §42.22 ②〕 입력은 아니지만 학습을 정하지 않는 파라미터 — 대조 열쇠(params_digest·pilot_digest)에서 뺌(파일럿 train ↔ 본 train-keep 의
    #   edges.pilot_same · 점검 edges.preflight_same 이 그대로 성립). 실행 열쇠에는 듦(산출이 하나 더 생김)
    "save_epoch",
)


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


class AlarmJudge(BaseModel):
    """C 의 정식 멈춤 판정(sft.md §8.1 ② — config sft.alarm.instruct_start 의 판정·인정 잎). 실행 열쇠 밖(cache_ignore) — 판정 결과·문턱·인정은 logs 에만."""

    model_config = _STRICT
    drop_pp: float = Field(ge=0)
    ci_excludes_zero: bool
    acknowledged_until_share: float | None = Field(default=None, gt=0, lt=1)


class PilotGate(BaseModel):
    """기반 출발 본 학습의 파일럿 확인(sft.md §8.2 — config sft.alarm.base_start_pilot 의 문턱·인정 잎). 실행 열쇠 밖(cache_ignore)."""

    model_config = _STRICT
    exam_gap_pp: float = Field(ge=0)
    acknowledged_pilot: str | None = Field(default=None, pattern=r"^[0-9a-f]{12}$")


class Memory(BaseModel):
    """정확 계산 절감(sft.md §6.1 — cpt §15.6 과 같은 동일성 조건). 판 1 S1 구현: activation_checkpointing · fused_loss(동일성 시험 통과 구조만)."""

    model_config = _STRICT
    activation_checkpointing: bool = False
    fused_loss: bool = False


class SftParams(BaseModel):
    model_config = _STRICT
    records: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "지시학습 혼합 mixed_training_jsonl 참조 {ref, content_id, path} — spine 이 넣음(하나만). 학습 명령 필수 · export-adapter 는 받지 않음(§42.28 ④)"
        },
    )
    init: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "출발 체크포인트 checkpoint_hf(is_a 하위 포함) 참조 — spine 이 넣음. init_points 와 정확히 하나(inputs.init_one_of)"
        },
    )
    init_points: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "학습 곡선 출발 — cpt 평가 지점 묶음 checkpoint_series 참조(init_point_tokens 로 한 지점, sft.md §3·§7). init 과 정확히 하나. 권리·parents 대상"
        },
    )
    init_point_tokens: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "init_points 의 출발 지점(series.json 의 tokens_seen — init.point_listed). init_points 와 함께만"
        },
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
        default=None,
        gt=0,
        json_schema_extra={
            "doc": "정점 학습률 — null 이면 시작하지 않음(param_value_missing). 학습 명령 필수(키) · export-adapter 는 받지 않음"
        },
    )
    epochs: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={"doc": "바퀴 수 — 학습 명령 필수 · export-adapter 는 받지 않음"},
    )
    records_per_step: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "걸음당 기록 수 R(장 수 num_gpus 의 배수) — null 이면 시작하지 않음(param_value_missing). 학습 명령 필수(키) · export-adapter 는 받지 않음"
        },
    )
    schedule: Schedule | None = Field(
        default=None,
        json_schema_extra={
            "doc": "학습률 일정 {warmup_share, decay, floor_share} — 학습 명령 필수 · export-adapter 는 받지 않음"
        },
    )
    seq_len: int | None = Field(
        default=None,
        ge=8,
        json_schema_extra={
            "doc": "시퀀스 길이 — 기록 하나가 한 시퀀스 안에 다 들어가야 함(넘는 기록은 빼고 셈). 학습 명령 필수 · export-adapter 는 받지 않음"
        },
    )
    seed: int | None = Field(
        default=None,
        ge=0,
        json_schema_extra={
            "doc": "데이터 순서·표집 시드(갈래 덩이 잎 — CPT 시드와 짝). 학습 명령 필수 · export-adapter 는 받지 않음"
        },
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
    gpu_memory_gb: float | None = Field(
        default=None,
        gt=0,
        json_schema_extra={
            "doc": "GPU 한 장 메모리(GB) — 사전 메모리 검사에만(산출 바이트·측정값 불변) · cache_ignore — 값을 바꿔도 정체·run_key 불변(sft.md §40). "
            "학습 명령 필수 · export-adapter 는 받지 않음"
        },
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
    kernel_determinism: Literal["bitwise", "tolerance"] = Field(
        default="bitwise",
        json_schema_extra={
            "doc": "결정 조건 ②~④(use_deterministic_algorithms · cuDNN 결정 · cuDNN 벤치마크 끔)를 켤지(config sft.training.kernel_determinism — sft.md §42.5 · cpt.md §15.40 ①). "
            "bitwise = 켬(지금 동작), tolerance = 켜지 않음(①cuBLAS 작업 공간·⑤ 는 그대로 · 여러 장 약속은 §9·§11 ⑤ 의 손실 허용오차·저장 꼴 그대로). "
            "한 장(num_gpus = 1)은 bitwise 만 받음(tolerance 면 param_invalid). 시험 손잡이 PMODEL_SFT_BREAK=nondeterministic 과 별개 — 실제 결정 조건 = bitwise 이고 손잡이 꺼짐. "
            "edges.preflight_same 장비 쪽 칸(기본값이면 report 에 적지 않음 — 칸 없음 = bitwise) · 기본값(bitwise)이면 params 해시에서 빠짐"
        },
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
            "doc": "망각 문항 forgetting_probe 참조 — preflight 의 점검 ⑨(init 채점 = probe 의 eval 기준 점수) · train·train-part 의 조기 신호(sft.md §8.1 ③ — 보고만, "
            "공식 지시 출발이면 필수 inputs.probe_for_instruct_start · 그 밖(기반·학습 곡선 출발)이 받으면 input_invalid — 공식 지시 출발만 받음). 제어 입력이라 권리·parents 밖"
        },
    )
    resume: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "C 조각 이음 — 앞 조각(train-part)의 학습 상태 sft_state 참조(sft.md §8.1 ①). 이음 넷(resume·alarm_model·alarm_results·alarm_reference)은 함께. "
            "parents 대상(앞 조각 가중치가 이어짐). 받으면 precheck edges.resume_same"
        },
    )
    alarm_model: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "C 조각 이음 — 앞 조각의 지점 가중치(point, checkpoint_native) 참조. 제어 입력(가중치는 읽지 않고 선언·대조 칸만 — edges.alarm_same)"
        },
    )
    alarm_results: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "C 조각 이음 — 그 지점 모델의 생성 채점 eval_results(망각 감시 벤치마다 하나). 제어 입력 — 다음 조각 시작 전 판정 alarm.drop 의 재료"
        },
    )
    alarm_reference: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "C 조각 이음 — 출발 모델(init)의 같은 묶음·같은 채점 eval_results. 제어 입력"
        },
    )
    domain_results: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "C 조각 이음의 경찰 상승 짝 — 그 지점 모델의 개발 기출 299 생성 채점 eval_results(sft.md §8.1 ⑤ · 보고만 — 멈춤 판정과 무관). "
            "domain_reference 와 함께 · 이음 넷이 있을 때만(inputs.domain_pair) · 제어 입력(권리·parents·대조 열쇠 밖) · 받으면 edges.domain_same · measure sft.alarm_check.domain"
        },
    )
    domain_reference: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "C 조각 이음의 경찰 상승 짝 — 출발 모델(init)의 같은 묶음·같은 채점 eval_results(기준점 a0-gen-tune.<출발 지시 모델>). 제어 입력"
        },
    )
    save_epoch: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "train-keep 만·필수(params.command_fit) — 이 바퀴 끝 걸음(= save_epoch × ⌊쓴 기록 ÷ 걸음당 기록⌋)의 가중치를 산출 epoch_point 로 남김"
            "(sft.md §42.22 ② · config sft.gemma_lora.save_epoch). 범위 1 ≤ 값 < epochs(params.save_epoch — 어기면 param_invalid). 학습을 정하지 않아 대조 열쇠(params_digest·pilot_digest) 밖 · 실행 열쇠 안"
        },
    )
    pilot_model: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "기반 출발 본 학습의 파일럿 확인 — 5% 파일럿 train 의 final(checkpoint_native) 참조. 파일럿 셋(pilot_model·pilot_results·reference_results)은 함께 · train 만. 제어 입력(sft.md §8.2)"
        },
    )
    pilot_results: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "파일럿 모델의 개발 기출 생성 채점 eval_results(여럿). 제어 입력"
        },
    )
    reference_results: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "짝 공식 지시 모델(A0 — 이 run 의 chat_source)의 같은 묶음·같은 채점 eval_results(여럿). 제어 입력"
        },
    )
    alarm_points: list[float] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "C 경보 지점(진행 몫 — config sft.alarm.instruct_start.eval_points_share, 오름차순·(0,1) 안). 조각 끝·지점 걸음 round(몫 × T)을 정하므로 실행 열쇠 안(감사 TC3). "
            "공식 지시 출발만(기반 출발이 받으면 param_invalid)"
        },
    )
    alarm_judge: AlarmJudge | None = Field(
        default=None,
        json_schema_extra={
            "doc": "C 정식 멈춤 판정 {drop_pp, ci_excludes_zero, acknowledged_until_share}(config sft.alarm.instruct_start) — 이음 넷을 받으면 필수. "
            "cache_ignore(판정·인정만 — 판정 결과·문턱·인정은 logs 에만, sft.md §8.1 ④)"
        },
    )
    pilot_gate: PilotGate | None = Field(
        default=None,
        json_schema_extra={
            "doc": "파일럿 확인 {exam_gap_pp, acknowledged_pilot(파일럿 content_id 16진 앞 12자)}(config sft.alarm.base_start_pilot) — 파일럿 셋을 받으면 필수. cache_ignore(sft.md §8.2)"
        },
    )
    gpu_peak_tflops: float | None = Field(
        default=None,
        gt=0,
        json_schema_extra={
            "doc": "GPU 한 장 bf16 밀집 최대 연산량 TFLOPS(config compute.gpu_peak_bf16_tflops) — preflight 만(점검 ⑦ MFU), 다른 명령은 받지 않음 · 실행 열쇠 안(sft.md §34 ② — MFU 측정값이 이 값에 기댐)"
        },
    )
    mfu_report_below: float | None = Field(
        default=None,
        ge=0,
        le=1,
        json_schema_extra={
            "doc": "점검 ⑦ MFU 「낮음 — 원인 확인 필요」 표시 문턱(config cpt.training.preflight.mfu_report_below — cpt 와 같은 잎, sft 키를 따로 두지 않음). "
            "preflight 만(다른 명령은 param_invalid) · cache_ignore · 표시는 logs/preflight_flags.json 과 끝 화면 한 줄에만(report.json·measure 에는 MFU 값만) · null 이면 표시 없음"
        },
    )
    limit: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "표본 실행 — 걸음 상한(일정은 전체 T 기준 그대로). spine --limit"
        },
    )
    lora_final: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "export-adapter 만·필수 — 끝난 LoRA 병합 산출 checkpoint_native(sft train·train-keep final · cpt LoRA 산출) 참조, spine 이 넣음(sft.md §42.28 ④). "
            "권리·parents 대상. 받으면 precheck edges.export_same(training.method = lora · adapter_sha256 있음 · 어댑터 파일 sha256 · 기반 = init)"
        },
    )
    weight_decay: float | None = Field(
        default=None,
        ge=0,
        json_schema_extra={
            "doc": "AdamW 분리 감쇠(decoupled) 값(sft.md §42.30 — train · train-keep · train-part · train-adapter 만, 그 밖 명령이 받으면 param_invalid). null = 계약 상수 SFT_OPT_V1 의 0.0"
            "(resolved params 본문에서 빠짐 — 기존 run 열쇠·바이트 불변). 대상 = 옵티마이저가 받는 매개변수 전부(LoRA 는 어댑터만). 학습을 정하는 값이라 대조 열쇠(params_digest·pilot_digest)에 듦"
        },
    )
    split: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "학습·검증 공통 분할 sft_split 참조(sft.md §42.31 판 1.1 — train · train-keep · preflight 의 제어 입력, trained-ids 는 그 run 이 받았으면). 권리·parents 밖. "
            "받으면 precheck edges.split_same(분할의 records_content_id·records_share = 이 run 의 값) 뒤 검증 id 를 학습에서 빼고(학습 몫 = 분할의 train · 그 뒤 길이 초과 빼기) "
            "바퀴 끝 걸음(train-keep 은 저장 걸음도)마다 검증 몫 응답 손실을 잼(measure sft.loss.val). content_id 는 실행 열쇠·대조 열쇠·점검 대조 칸(edges.preflight_same)에 듦. null = 검증 몫 없음(본문에서 빠짐)"
        },
    )
    val_share: float | None = Field(
        default=None,
        gt=0,
        le=0.2,
        json_schema_extra={
            "doc": 'split 만·필수 — 검증 몫(0, 0.2](config sft.gemma_full.teacher.val_share — 제안 0.05). 몫 표집 뒤 기록을 sha256("pmodel-sft-val-1|<id>") 오름차순으로 세워 '
            "끝 ⌈val_share × N⌉ 개가 검증(sft.md §42.31 규칙 sft-val-1)"
        },
    )
    trace: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "trained-ids 만·필수 — 학습 run 의 sft_trace(train · train-keep · train-part · train-adapter 어느 산출이든) 참조(sft.md §42.32). 권리·parents 대상"
        },
    )
    checkpoint: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "trained-ids 만·선택 — 그 run 의 저장점 하나(final · epoch_point · point 의 checkpoint_native, train-adapter 의 lora_adapter). 주면 그 저장점 걸음까지만 "
            "실제 학습 집합을 셈 · precheck edges.checkpoint_same_run(params_hash·parents·producer 가 trace 와 같음 · 저장점 걸음 ≤ trace 마지막 걸음). 제어 입력(권리·parents 밖)"
        },
    )
    left: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "compare-ids 만·필수 — 왼쪽 sft_trained_ids 참조(sft.md §42.31 판 1.3). 권리·parents 대상"
        },
    )
    right: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "compare-ids 만·필수 — 오른쪽 sft_trained_ids 참조(sft.md §42.31 판 1.3). 권리·parents 대상"
        },
    )

    @model_validator(mode="after")
    def _command_required(self, info: ValidationInfo) -> SftParams:
        """〔T3-S — §42.28 ④〕 학습 파라미터 여덟은 명령별 필수 — 검증 문맥 {"command": …} 가 export-adapter 면 값이 있으면 거부, 그 밖(문맥 없음 포함)은
        키가 있어야 하고 NULLABLE_REQUIRED 밖은 null 도 거부(이전 생성 표 required = true 와 같은 뜻 — 학습 명령의 거부·통과 집합 불변)."""
        cmd = (info.context or {}).get("command") if info is not None else None
        if cmd == EXPORT_COMMAND:
            got = [k for k in TRAINING_REQUIRED if getattr(self, k) is not None]
            if got:
                raise ValueError(
                    f"export-adapter 는 학습 파라미터 {got} 를 받지 않습니다 — 끝난 LoRA 병합 산출(lora_final)에서 어댑터를 꺼내기만 하므로 받는 것은 입력 lora_final·init 뿐입니다(sft.md §42.28 ④)"
                )
            return self
        if cmd in NO_TRAIN_COMMANDS:  # 〔S-full — §42.31·§42.32〕 split · trained-ids · compare-ids
            acc = COMMAND_ACCEPTS[cmd]
            got = [k for k in TRAINING_REQUIRED if k not in acc and getattr(self, k) is not None]
            if got:
                raise ValueError(
                    f"{cmd} 는 학습 파라미터 {got} 를 받지 않습니다 — 학습하지 않는 명령이라 받는 것은 {list(acc)} 뿐입니다(sft.md §42.31·§42.32)"
                )
            return self
        missing = [k for k in TRAINING_REQUIRED if k not in self.model_fields_set]
        nulls = [
            k
            for k in TRAINING_REQUIRED
            if k in self.model_fields_set
            and k not in NULLABLE_REQUIRED
            and getattr(self, k) is None
        ]
        if missing or nulls:
            raise ValueError(
                f"{(cmd + ' 은') if cmd else '학습 명령은'} 학습 파라미터가 필요합니다 — 빠짐 {missing} · null {nulls}(sft.md §12 · §42.28 ④)"
            )
        return self

    @model_validator(mode="after")
    def _kernel_tolerance_needs_gpus(self) -> SftParams:
        """한 장 + tolerance → param_invalid(sft.md §42.5 — 한 장은 같은 기계 비트 같음 약속)."""
        if self.num_gpus == 1 and self.kernel_determinism == "tolerance":
            raise ValueError(KERNEL_TOLERANCE_ONE_GPU)
        return self
