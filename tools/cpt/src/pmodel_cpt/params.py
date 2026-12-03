# SPDX-License-Identifier: Apache-2.0
"""cpt train 파라미터(계약 판 1 — docs/tools/cpt.md §4, 판 3 넓힘 — §15.12). tool.toml [parameters] 는 이 모델에서 생성한다(toolspec).

모든 모델이 `extra="forbid"`·`frozen=True`(중첩까지). 기본값은 여기에만 둔다. `num_workers` 는 비결정 도구라 두지 않는다(설계 §6.2).

`num_gpus`·`activation_checkpointing` 은 판 2 이후에 더한 파라미터(분할 학습, docs/tools/cpt.md §13)다 — 기본값이면 params 해시에서
빠져(`ADDED_PARAMS_OMIT_IF_DEFAULT`, checks.params_for_identity) 옛 run 과 정체(params_hash·resolved_config)가 같다.
`kernel_determinism`(D2-0812, §15.40)도 그 목록이다 — 기본 `bitwise` 면 정체에서 빠진다.
`headroom_share`(D2-0429, §14)는 그 목록이 아니라 `cache_ignore` — 사전 검사에만 쓰여 산출을 바꾸지 않으므로 값이 달라도 정체에 들지 않는다.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, model_validator

_STRICT = ConfigDict(extra="forbid", frozen=True)
#: 더하기만인 파라미터 — 값이 기본값이면 params 해시·resolved_config 에서 뺀다(tool.toml [compat] 근거, docs/tools/cpt.md §13.6·§15.12)
ADDED_PARAMS_OMIT_IF_DEFAULT = (
    "num_gpus",
    "activation_checkpointing",
    "lr_peak",
    "decay_floor",
    "doc_mask",
    "seq_start_bos",
    "fused_loss",
    "checkpoints",
    "merge",
    "merge_k",
    "preflight",
    "probe",
    "resume_from",
    "preflight_check",
    "early_window_tolerance",
    "mfu_min_required",
    "lora",
    "gpu_peak_tflops",  # §15.30 ②(감사 TT3) — cache_ignore 에서 정체 안으로(preflight 만 받음 · 기본 null 이면 빠짐)
    "kernel_determinism",  # §15.40 ①(D2-0812) — 기본 bitwise 면 빠짐(기존 실행 열쇠 바이트 불변)
    "adapter",  # §15.44 ③ — graft 만 · 받지 않으면 빠짐(기존 명령의 실행 열쇠 바이트 불변)
    "trained",  # §15.48 ② — graft 차이 꼴만 · 받지 않으면 빠짐(어댑터 꼴·학습 명령의 실행 열쇠 바이트 불변)
    "base",  # §15.48 ② — graft 차이 꼴만 · 받지 않으면 빠짐
)
#: 한 장 + tolerance 거부 문구(cpt.md §15.40 ①)
KERNEL_TOLERANCE_ONE_GPU = (
    "한 장 학습은 같은 기계에서 비트까지 같음을 약속합니다(cpt.md §13.5) — kernel_determinism: tolerance 는 "
    "여러 장(num_gpus ≥ 2)에서만 받습니다. 이 run 에 싣지 않거나 config cpt.training.kernel_determinism 을 bitwise 로 두세요"
)
#: 명령(cpt.md §15.2) — 학습 넷이 같은 파라미터 꼴(점검은 「본 학습과 같은 설정으로 짧게」라야 뜻이 있으므로) + graft(§15.44 — 학습 없음)
COMMANDS = ("train", "stable", "pretrain", "preflight", "graft")
#: 〔§15.44〕 어댑터 이식(학습 없음) — 받는 파라미터 = 입력 adapter·init 뿐(spine 이 넣을 수 있는 표본 상한 limit · 엔진 이름 engine · 로그 수준 log_level 은 받음)
GRAFT_COMMAND = "graft"
GRAFT_ACCEPTS = ("adapter", "trained", "base", "init", "limit", "engine", "log_level")
#: 〔§15.48 ②〕 graft 의 두 꼴 — 입력 집합이 정함: adapter 만 = 어댑터 꼴 · trained 와 base 둘 다 = 차이 꼴 · 그 밖 = graft_input_invalid
GRAFT_MODE_ADAPTER = "adapter"
GRAFT_MODE_DELTA = "delta"
#: 학습 명령의 필수 파라미터(§15.44 ③ — 이전 생성 표의 required = true 가운데 init 밖 다섯). 학습 명령(검증 문맥 command 가 graft 가 아니면 — 문맥 없음 포함)은
#: 키가 있고 null 이 아니어야 하고(이전 pydantic 필수 검사와 같은 뜻 — 거부·통과 집합 불변), graft 는 값이 있으면 거부(sft export-adapter 와 같은 장치 — sft.md §42.28 ④)
TRAINING_REQUIRED = ("train", "schedule", "training_method", "gpus", "gpu_memory_gb")


class ArtRef(BaseModel):
    model_config = _STRICT
    ref: str
    content_id: str = Field(pattern=r"^merkle:sha256:[0-9a-f]{64}$")
    path: str = Field(pattern=r"^<output>/")


class Schedule(BaseModel):
    """학습 일정. 판 3(docs/tools/cpt.md §15.12)이 넓힌 칸: budget_tokens null(= 한 바퀴, 구간 있는 binidx 만) · lr_peak 선택(본 크기는 최상위 lr_peak) ·
    decay wsd·warmup_stable · warmup_share·warmup_min_steps(wsd·warmup_stable 에서 필수 — warmup_steps 와 함께 주면 거부).
    새 칸은 **준 것만** 정체에 든다(checks.params_for_identity 가 exclude_unset 으로 덤프 — 판 2 tiny 일정의 해시 그대로)."""

    model_config = _STRICT
    budget_tokens: int | None = Field(ge=1)
    seq_len: int = Field(ge=8)
    micro_batch: int = Field(ge=1)
    grad_accum: int = Field(ge=1)
    lr_peak: float | None = Field(default=None, gt=0)
    warmup_steps: int | None = Field(default=None, ge=0)
    warmup_share: float | None = Field(default=None, gt=0, lt=0.5)
    warmup_min_steps: int | None = Field(default=None, ge=0)
    decay: Literal["linear_to_zero", "wsd", "warmup_stable"]
    seed: int = Field(ge=0)
    dtype: Literal["bf16", "fp32"]

    @model_validator(mode="after")
    def _warmup_fields_fit(self) -> Schedule:
        """예열 칸은 꼴마다 하나 — linear_to_zero 는 warmup_steps, wsd·warmup_stable 은 warmup_share + warmup_min_steps(§15.12)."""
        if self.decay == "linear_to_zero":
            if self.warmup_steps is None:
                raise ValueError("decay = linear_to_zero 는 warmup_steps 가 필요함")
            if self.warmup_share is not None or self.warmup_min_steps is not None:
                raise ValueError(
                    "decay = linear_to_zero 는 warmup_share·warmup_min_steps 를 받지 않음(warmup_steps 만)"
                )
        else:
            if self.warmup_steps is not None:
                raise ValueError(
                    f"decay = {self.decay} 는 warmup_steps 를 받지 않음(warmup_share·warmup_min_steps 로 예열 걸음을 셈)"
                )
            if self.warmup_share is None or self.warmup_min_steps is None:
                raise ValueError(f"decay = {self.decay} 는 warmup_share·warmup_min_steps 가 필요함")
        return self


class Checkpoints(BaseModel):
    """평가 지점 내보내기(cpt.md §15.7·§15.12 — `stable`·`pretrain` 에서 필수, `train` 은 받지 않음). 재개 간격은 이 객체가 아니라
    최상위 `resume_every_tokens`(cache_ignore — 계약 시험 「cache_ignore 는 최상위 이름」, §15.15 의 「안 맞으면 최상위로 올림」)."""

    model_config = _STRICT
    eval_points_tokens: list[int] = Field(min_length=1)
    eval_every_tokens_after: int = Field(ge=1)

    @model_validator(mode="after")
    def _increasing(self) -> Checkpoints:
        xs = self.eval_points_tokens
        if any(x < 1 for x in xs) or any(b <= a for a, b in zip(xs, xs[1:], strict=False)):
            raise ValueError(f"eval_points_tokens 는 1 이상이고 엄격히 오름차순이어야 함: {xs}")
        return self


class PreflightCheck(BaseModel):
    """출발 전 점검 설정(cpt.md §15.9·§15.12 — config `cpt.training.preflight` 덩이째). `preflight` 명령만 받음.
    계약 표의 이름은 `preflight` 이나 그 이름은 train·stable·pretrain 의 제어 입력 역할(cpt_preflight 참조 — spine 이 역할 이름으로 넣음)과
    겹쳐 한 파라미터 꼴에 둘 수 없으므로 `preflight_check` 로 받는다(설계 범위 — 계약 질문으로 보고)."""

    model_config = _STRICT
    share: float = Field(gt=0, le=1)
    lr_peak: float = Field(gt=0)
    mfu_report_below: float = Field(ge=0, le=1)
    doc_mask_max_throughput_loss: float = Field(ge=0, lt=1)


class ForgettingAlarm(BaseModel):
    """학습 중 일반 능력 망각 경보(cpt.md §15.8 — config `cpt.training.forgetting_alarm` 덩이째). stable·pretrain 만 받음 · cache_ignore(경보는 학습을
    멈출 뿐 산출 바이트를 바꾸지 않음 — 인정 값을 적어도 실행 열쇠가 그대로여서 부분 산출에서 이어 감)."""

    model_config = _STRICT
    enabled: bool
    after_tokens: int = Field(ge=0)
    drop_pp: float = Field(gt=0)
    ci_excludes_zero: bool
    acknowledged_until_tokens: int | None = Field(default=None, ge=0)


class DomainAlarm(BaseModel):
    """학습 중 개발 기출 경보(cpt.md §15.8a — config `cpt.training.domain_alarm` 덩이째). stable·pretrain 만 받음 · cache_ignore(§15.8 과 같은 까닭)."""

    model_config = _STRICT
    enabled: bool
    after_tokens: int = Field(ge=0)
    consecutive: int = Field(ge=1)
    ci_level: float = Field(gt=0, lt=1)
    acknowledged_until_tokens: int | None = Field(default=None, ge=0)


class Lora(BaseModel):
    """LoRA 설정(cpt.md §15.24 ② — config `cpt.lora_arm.adapter` 덩이째, 구현 회차 C-lora). `training_method = lora` ⇔ 이 칸이 있음(params.lora_fit).
    dropout 은 0 만 구현(D2-0597 — 결정적 학습 경로), targets 는 셋 모두 구현(공용 엔진 pmodel_train.lora 의 이름 규칙)."""

    model_config = _STRICT
    r: int = Field(ge=1)
    alpha: float = Field(gt=0)
    targets: Literal["all_linear", "attention", "qv"]
    dropout: float = Field(ge=0, lt=1)


class TrainParams(BaseModel):
    model_config = _STRICT
    train: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "학습 데이터 binidx 참조 {ref, content_id, path} — spine 이 넣음. 학습 명령 필수 · graft 는 받지 않음(cpt.md §15.44)"
        },
    )
    init: ArtRef = Field(
        json_schema_extra={
            "doc": "시작 체크포인트 checkpoint_hf 참조 — spine 이 넣음. graft 는 어댑터를 얹을 체크포인트(어댑터를 학습한 init 과 달라야 함 — cpt.md §15.44)"
        }
    )
    engine: Literal["hf", "automodel", "megatron"] = Field(
        default="hf", json_schema_extra={"doc": "학습 엔진", "implemented": ["hf"]}
    )
    schedule: Schedule | None = Field(
        default=None,
        json_schema_extra={
            "doc": "학습 일정(config cpt.tiny_wiring — 배선용 tiny 값, 본 크기는 cpt.training.schedule — 판 3 꼴 wsd·warmup_stable·budget_tokens null, docs/tools/cpt.md §15.12). 학습 명령 필수 · graft 는 받지 않음"
        },
    )
    training_method: Literal["full", "lora"] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "학습 방식(전체 학습 run 은 config base_model.training_method, LoRA 갈래 run 은 cpt.lora_arm.training_method — cpt.md §15.24 ②). lora 면 파라미터 lora 가 있어야 함. 학습 명령 필수 · graft 는 받지 않음",
            "implemented": ["full", "lora"],
        },
    )
    lora: Lora | None = Field(
        default=None,
        json_schema_extra={
            "doc": "LoRA 설정 {r, alpha, targets(all_linear = 각 층 주의 q·k·v·o + MLP gate·up·down · attention · qv), dropout(0 만 구현)}(config cpt.lora_arm.adapter 덩이째 — cpt.md §15.24 ②). training_method = lora ⇔ 이 칸이 있음(어긋나면 param_invalid). 동결 기반 + 어댑터(B = 0 시작 — 첫 걸음 전 모델 = 기반) 학습, 산출 final·points 는 병합 가중치(W + alpha ÷ r · B · A, fp32 로 셈해 bf16) + adapter/ 폴더(PEFT 꼴). 기본값(없음)이면 params 해시에서 빠짐"
        },
    )
    gpus: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "config compute.gpus — 장비의 GPU 장 수 선언(num_gpus 의 상한 검사에만 읽음. 몇 장으로 학습할지는 num_gpus). 산출 바이트·측정값을 바꾸지 않아 cache_ignore — 값을 바꿔도 정체·run_key 불변(docs/tools/cpt.md §14.7). 학습 명령 필수 · graft 는 받지 않음"
        },
    )
    gpu_memory_gb: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "config compute.gpu_memory_gb — 한 장 메모리(GB). 사전 메모리 검사(gpu_memory_insufficient)에만 쓰여 산출 바이트·측정값을 바꾸지 않아 cache_ignore — 값을 바꿔도 정체·run_key 불변(docs/tools/cpt.md §14.7). 학습 명령 필수 · graft 는 받지 않음"
        },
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
    kernel_determinism: Literal["bitwise", "tolerance"] = Field(
        default="bitwise",
        json_schema_extra={
            "doc": "결정 조건 ②~④(use_deterministic_algorithms · cuDNN 결정 · cuDNN 벤치마크 끔)를 켤지(config cpt.training.kernel_determinism — cpt.md §15.40 ①). bitwise = 켬(지금 동작 — 여러 장이면 순위 프로세스에도), tolerance = 켜지 않음(①cuBLAS 작업 공간·⑤ 는 그대로 · 여러 장 약속은 §13.5 의 손실 곡선 허용오차·저장 꼴 그대로). 한 장(num_gpus = 1)은 bitwise 만 받음(tolerance 면 param_invalid). 시험 손잡이 PMODEL_CPT_BREAK=nondeterministic 과 별개 — 실제 결정 조건 = bitwise 이고 손잡이 꺼짐. 출발 전 점검 ⑥ 결정성 비용의 비교 run 은 이 값의 반대 조건 · edges.preflight_same 장비 쪽 칸. 기본값(bitwise)이면 params 해시에서 빠짐"
        },
    )
    lr_peak: float | None = Field(
        default=None,
        gt=0,
        json_schema_extra={
            "doc": "본 크기 정점 학습률(config cpt.training.lr_peak — 학습률 탐침 갈래는 덮어쓰기 자리). schedule.lr_peak(tiny)와 둘 중 하나만 — 둘 다 오거나 둘 다 없으면 param_invalid, 이 칸이 null 로 오면 param_value_missing(사람·탐침이 정할 값). 기본값(없음)이면 params 해시에서 빠짐(docs/tools/cpt.md §15.12)"
        },
    )
    decay_floor: Literal["zero", "hundredth", "tenth", "probe"] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "감쇠 바닥 = lr_peak × {zero 0, hundredth 0.01, tenth 0.1}(config cpt.decay_floor — 바닥 탐침은 갈래 덮어쓰기). decay = wsd 에서 필수(probe 면 param_value_missing), linear_to_zero·warmup_stable 은 받지 않음(param_invalid — 실행 열쇠에 바닥이 들지 않게). 기본값(없음)이면 params 해시에서 빠짐(docs/tools/cpt.md §15.4)"
        },
    )
    doc_mask: bool = Field(
        default=False,
        json_schema_extra={
            "doc": "문서 경계 마스킹(config cpt.training.doc_boundary_mask — D2-0563 ②). true 면 한 시퀀스 안에서 문서마다 따로 인과 마스크·위치 번호를 문서 머리에서 0 부터 다시 셈·문서 경계를 넘는 표지(앞 문서 끝 → 다음 문서 첫 토큰)를 손실에서 뺌(cpt.ledger.dropped.doc_boundary_labels). 문서 = binidx 의 문서 하나(blend.json doc_unit = occurrence 여야 함). 기본값(false)이면 params 해시에서 빠짐(docs/tools/cpt.md §15.5)"
        },
    )
    seq_start_bos: Literal["none", "doc_prefix"] | None = Field(
        default="none",
        json_schema_extra={
            "doc": "시퀀스 첫 BOS(config cpt.training.seq_start_bos). none = 판 1 그대로 | doc_prefix = 문서 중간에서 시작하는 시퀀스 머리에 문서 접두(bos_prefix_ids)를 한 번 붙이고 그만큼 뒤를 밀어 seq_len 을 지킴. 학습 자료의 접두가 비면(Qwen 계열) 값과 무관하게 none 으로 동작하고 기록도 none. 접두가 있는데 null 이면 param_value_missing(출발 전 점검 ⑧ 뒤 사람이 적음). 기본값(none)이면 params 해시에서 빠짐(docs/tools/cpt.md §15.5)"
        },
    )
    fused_loss: bool = Field(
        default=False,
        json_schema_extra={
            "doc": "융합 손실(config cpt.training.memory.fused_loss — D2-0563 ⑥). 로짓을 시퀀스 전체로 만들지 않고 조각(engines/lossfn.FUSED_LOSS_CHUNK_TOKENS 토큰)마다 lm_head·로짓 소프트캡(final_logit_softcapping)·교차 엔트로피를 계산하고 역전파 때 다시 계산함 — 같은 값을 다른 시점에 계산하는 정확 계산(동일성 시험 통과 조건). 검증한 구조(model_type)만 받음. 기본값(false)이면 params 해시에서 빠짐(docs/tools/cpt.md §15.6)"
        },
    )
    preflight: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "승인된 출발 전 점검 cpt_preflight 참조 — stable·pretrain 필수, train 선택(학습률 탐침은 배선으로 필수 — spine 이 넣음). 제어 입력이라 권리 전파·parents 밖. 받으면 precheck edges.preflight_same 가 같은 학습 자료·init·장비 쪽 칸(seq_len·micro_batch·grad_accum·num_gpus·doc_mask·seq_start_bos·fused_loss·activation_checkpointing·dtype·training_method·lora·kernel_determinism)인지 대조(다르면 preflight_mismatch — cpt.md §15.2). preflight 명령은 받지 않음"
        },
    )
    probe: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "망각 문항 forgetting_probe 참조 — stable·pretrain 필수, preflight 선택(spine 이 넣음). 제어 입력이라 권리 전파·parents 밖. precheck inputs.probe_shape 가 꼴·토크나이저 계보·probe.json.init = init content_id·배치 구성을 대조. stable·pretrain 은 첫 걸음 전에 init 을 채점해 점검 ⑤b(probe 의 eval 기준 점수와 대조 — 어긋나면 preflight_check_failed), 평가 지점마다 채점해 measure cpt.forgetting_watch·cpt.domain_watch 와 경보 판정. preflight 는 점검 ⑤b 만(cpt.md §15.8·§15.8a·§15.9)"
        },
    )
    resume_from: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "이어 학습 상태 cpt_train_state 참조 — pretrain 만(선택). 주면 그 상태(감쇠 시작 직전 A − 1 끝)에서 감쇠 구간 A…T 만 학습. parents 에 듦(edges.resume_same — cpt.md §15.7)"
        },
    )
    checkpoints: Checkpoints | None = Field(
        default=None,
        json_schema_extra={
            "doc": "평가 지점 {eval_points_tokens[], eval_every_tokens_after}(config cpt.training.checkpoints 덩이째) — stable·pretrain 필수, preflight 선택(학습 계획 plan.json 의 평가 지점), train 은 받지 않음. 지점 = 목록의 각 토큰 위치, 목록 마지막보다 큰 eval_every_tokens_after 의 배수, 감쇠 시작 직전(A − 1 끝), 마지막 걸음(pretrain), 병합 지점(pretrain) — 그 위치를 처음 넘는 걸음 끝(cpt.md §15.7)"
        },
    )
    resume_every_tokens: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "재개 상태 저장 간격(토큰 — config cpt.training.resume_every_tokens). 그 토큰을 넘는 걸음 끝마다 모델·옵티마이저·난수·데이터 위치를 부분 산출 폴더(_partial/<열쇠>/state/, 최근 둘)에 씀 — 같은 명령을 다시 돌리면 마지막 상태에서 이어 감. 산출 바이트를 바꾸지 않아 cache_ignore. null = 저장 없음(cpt.md §15.7)"
        },
    )
    merge: Literal["last_k_average", "none"] = Field(
        default="none",
        json_schema_extra={
            "doc": "병합(config cpt.merge). last_k_average = 감쇠 구간 안 같은 간격 merge_k 지점의 bf16 가중치를 fp32 로 평균해 bf16 으로(merged 산출). pretrain 은 last_k_average 만, preflight 는 선택(학습 계획의 병합 지점), train·stable 은 받지 않음. 기본값이면 params 해시에서 빠짐(cpt.md §15.7)"
        },
    )
    merge_k: int = Field(
        default=3,
        ge=2,
        json_schema_extra={
            "doc": "병합 지점 수(config cpt.merge_k) — 감쇠 길이 L = T − A + 1 에서 걸음 A − 1 + round(L × i ÷ k), i = 1…k(마지막 = T). 기본값이면 params 해시에서 빠짐"
        },
    )
    preflight_check: PreflightCheck | None = Field(
        default=None,
        json_schema_extra={
            "doc": "출발 전 점검 설정 {share(본 학습 걸음 가운데 실제로 학습할 몫 — 걸음 = ceil(share × T)), lr_peak(점검용 정점 학습률 — 정점을 고르기 전), mfu_report_below(점검 ⑥ MFU 보고 문턱 — 판정 아님), doc_mask_max_throughput_loss(점검 ⑦ 마스킹 처리량 손실 문턱)}(config cpt.training.preflight 덩이째). preflight 명령 필수, 다른 명령은 받지 않음(param_invalid). 계약 표의 이름 preflight 는 제어 입력 역할과 겹쳐 이 이름(cpt.md §15.12). 기본값(없음)이면 params 해시에서 빠짐"
        },
    )
    early_window_tolerance: float | None = Field(
        default=None,
        ge=0,
        json_schema_extra={
            "doc": "점검 ③ 앞 1% 걸음 되새김 몫 허용 = max(이 값, 3σ̂)(config mix.share_tolerance.share_abs — cpt.md §15.9 〔PT12〕). preflight 명령 필수, 다른 명령은 받지 않음. 기본값(없음)이면 params 해시에서 빠짐"
        },
    )
    gpu_peak_tflops: float | None = Field(
        default=None,
        gt=0,
        json_schema_extra={
            "doc": "GPU 한 장 bf16 밀집 최대 연산량 TFLOPS(config compute.gpu_peak_bf16_tflops — D2-0580 후보: A100 312 · H200 989). 점검 ⑥ MFU = 6 × 매개변수 × tok/s ÷ (num_gpus × 이 값 × 10¹²). 실행 열쇠 안(cpt.md §15.30 ② — MFU 측정값·학습 관문 edges.preflight_mfu 가 이 값에 기댐). preflight 명령 필수, 다른 명령은 받지 않음"
        },
    )
    mfu_min_required: float | None = Field(
        default=None,
        gt=0,
        lt=1,
        json_schema_extra={
            "doc": "이 학습이 요구하는 출발 점검 실측 MFU 하한(Gemma 비교 학습 배선만 config cpt.training.gemma_compare_mfu_min 을 실음 — D2-0563 ⑧). 값이 있으면 precheck edges.preflight_mfu 가 받은 점검의 cpt.throughput.mfu 와 대조해 미달이면 mfu_below_required. train·stable·pretrain 만(preflight 입력 필요). null = 검사 없음 — 기본값이면 params 해시에서 빠짐(cpt.md §15.11)"
        },
    )
    forgetting_alarm: ForgettingAlarm | None = Field(
        default=None,
        json_schema_extra={
            "doc": "학습 중 일반 능력 망각 경보 {enabled, after_tokens, drop_pp, ci_excludes_zero, acknowledged_until_tokens}(config cpt.training.forgetting_alarm 덩이째 — D2-0563 ⑤). 평가 지점마다 망각 문항(probe)을 채점해 토큰 > after_tokens 인 지점에서 경보 평균 하락(학습 전 − 지금)이 drop_pp(%p)를 넘고 (ci_excludes_zero 면) 문항 단위 짝 재표집 95% 구간이 0 을 덮지 않으면 그 지점 재개 상태를 쓰고 멈춤(forgetting_alarm). acknowledged_until_tokens = 사람이 경보를 보고 계속하기로 한 지점(config.local.yaml) — 그 토큰까지는 다시 울리지 않음. stable·pretrain 만 받음. null = 끔. 산출 바이트를 바꾸지 않아 cache_ignore(cpt.md §15.8)"
        },
    )
    domain_alarm: DomainAlarm | None = Field(
        default=None,
        json_schema_extra={
            "doc": "학습 중 개발 기출 경보 {enabled, after_tokens, consecutive, ci_level, acknowledged_until_tokens}(config cpt.training.domain_alarm 덩이째 — D2-0579 [4]). 토큰 > after_tokens 인 평가 지점에서 개발 기출 문항 점수의 학습 전 대비 짝지은 차 평균의 묶음(group_id) 재표집 ci_level 구간 상한이 0 보다 작으면 「뚜렷이 낮음」, 그런 지점이 연속 consecutive 번이면 그 지점 재개 상태를 쓰고 멈춤(domain_alarm). 연속 셈은 인정 지점 뒤부터 새로. enabled = true 인데 망각 문항에 개발 기출 부분이 없으면 input_invalid. stable·pretrain 만 받음. null = 끔. cache_ignore(cpt.md §15.8a)"
        },
    )
    limit: int | None = Field(
        default=None, ge=1, json_schema_extra={"doc": "최대 옵티마이저 스텝(표본 실행, 공통 §A3)"}
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra={"doc": "로그 수준(cache_ignore)"}
    )
    adapter: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "graft 어댑터 꼴만(차이 꼴 trained·base 와 함께 주지 않음 — cpt.md §15.48 ②) — 다른 init 에서 학습한 LoRA 산출 checkpoint_native(cpt final — adapter/ 있음 · training.adapter_sha256 있음) 참조, spine 이 넣음(cpt.md §15.44). "
            "권리·parents 대상. 받으면 precheck inputs.adapter_present · edges.graft_fit · edges.graft_other_init"
        },
    )
    trained: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "graft 차이 꼴만 — 전체 파라미터 사전학습 산출 checkpoint_native(cpt final — training 칸 없음 또는 method = full · adapter/ 없음) 참조, spine 이 넣음(cpt.md §15.48). "
            "base 와 함께 줌. 권리·parents 대상. 받으면 precheck inputs.trained_full · edges.delta_base_is_trained_init · edges.delta_fit"
        },
    )
    base: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "graft 차이 꼴만 — trained 를 학습한 init checkpoint_hf(= trained 의 checkpoint.json init.from_content_id) 참조, spine 이 넣음(cpt.md §15.48). "
            "init 과 달라야 함(edges.graft_other_init). 권리·parents 대상"
        },
    )

    def graft_mode(self) -> str | None:
        """〔§15.48 ②〕 graft 꼴 가름: adapter 만 → 어댑터 꼴 · trained·base 둘 다(adapter 없음) → 차이 꼴 · 그 밖 → None(graft_input_invalid)."""
        if self.adapter is not None and self.trained is None and self.base is None:
            return GRAFT_MODE_ADAPTER
        if self.adapter is None and self.trained is not None and self.base is not None:
            return GRAFT_MODE_DELTA
        return None

    @model_validator(mode="after")
    def _command_required(self, info: ValidationInfo) -> TrainParams:
        """〔§15.44 ③〕 학습 파라미터 다섯(TRAINING_REQUIRED)은 명령별 필수 — 검증 문맥 {"command": …} 가 graft 면 값이 있으면 거부, 그 밖(문맥 없음 포함)은
        키가 있고 null 이 아니어야 함(이전 생성 표 required = true 와 같은 뜻 — 학습 명령의 거부·통과 집합 불변)."""
        cmd = (info.context or {}).get("command") if info is not None else None
        if cmd == GRAFT_COMMAND:
            got = [k for k in TRAINING_REQUIRED if getattr(self, k) is not None]
            if got:
                raise ValueError(
                    f"graft 는 학습 파라미터 {got} 를 받지 않습니다 — 학습 없이 병합하기만 하므로 받는 것은 입력(adapter·init 또는 trained·base·init)뿐입니다(cpt.md §15.44·§15.48)"
                )
            return self
        missing = [k for k in TRAINING_REQUIRED if getattr(self, k) is None]
        if missing:
            raise ValueError(
                f"{(cmd + ' 는') if cmd else '학습 명령은'} 학습 파라미터가 필요합니다 — 빠지거나 null {missing}(cpt.md §4 · §15.44 ③)"
            )
        return self

    @model_validator(mode="after")
    def _num_gpus_fits(self) -> TrainParams:
        """num_gpus 는 장비 선언(gpus) 안이고, 한 걸음의 시퀀스를 장마다 똑같이 나눌 수 있어야 함(docs/tools/cpt.md §13.2). graft(학습 없음 — 장비·일정 없음)는 건너뜀."""
        if self.gpus is None or self.schedule is None:
            return self
        if self.num_gpus > self.gpus:
            raise ValueError(f"num_gpus {self.num_gpus} 가 gpus {self.gpus}(장비 선언)보다 큼")
        if self.num_gpus == 1 and self.kernel_determinism == "tolerance":
            raise ValueError(KERNEL_TOLERANCE_ONE_GPU)
        per_step = self.schedule.micro_batch * self.schedule.grad_accum
        if per_step % self.num_gpus:
            raise ValueError(
                f"한 걸음의 시퀀스 수 micro_batch × grad_accum = {per_step} 가 num_gpus {self.num_gpus} 로 나누어떨어지지 않음"
            )
        return self
