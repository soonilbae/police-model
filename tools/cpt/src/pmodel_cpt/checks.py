# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭(M·A·S·TL·BX·SC·TS)·계약 오류 이름(Fail)
"""cpt 시작 전·종료 검사(docs/tools/cpt.md §5, 공통 §A5, D2-0048).

- `precheck(raw_params, out, names)` — 시작 전 전수 조사(tool.toml [precheck].items 순서). 실패를 한 번에 모은다.
- `postcheck(art, role, …)` — 산출물 하나의 종료 검사(types checks ∪ requires + 도구 검사 + 공통 셋).
엔진이 없어도 import·호출된다(엔진이 필요한 항목만 engine_missing 으로 실패).
"""

from __future__ import annotations

import hashlib
import json
import math
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, knobs
from . import binidx as BX
from . import schedule as SC
from . import series as SR
from . import tokline as TL
from ._vendor import keyindex
from ._vendor import manifest as M
from .ckcheck import checkpoint_problems
from .engines.lossfn import FUSED_LOSS_CHUNK_TOKENS, FUSED_LOSS_MODEL_TYPES
from .params import ADDED_PARAMS_OMIT_IF_DEFAULT, GRAFT_COMMAND, TRAINING_REQUIRED, TrainParams
from .runtime import (
    Fail,
    Finding,
    _find_dir,
    absolute_path_problems,
    common_artifact_problems,
    engine_status,
    input_root,
    machine_roots,
    read_input,
    revoked_problems,
    rights_of,
    sample_problem,
)

SRC_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[4]
COMMAND = (
    "train"  # 기본 명령(판 1·2 — train). 명령별 역할은 COMMAND_ROLES(cpt.md §15.2 — 구현 회차 C3)
)
ENGINE_DISTS = (
    "torch",
    "transformers",
    "tokenizers",
    "safetensors",
    "accelerate",
    "huggingface-hub",
)
IMPLEMENTED = {"engine": ["hf"], "training_method": ["full", "lora"]}
CACHE_IGNORE = (
    "log_level",
    "headroom_share",
    "resume_every_tokens",
    "forgetting_alarm",
    "domain_alarm",
    "gpus",
    "gpu_memory_gb",
)  # forgetting_alarm·domain_alarm: 경보는 학습을 멈출 뿐 산출 바이트를 바꾸지 않음(cpt.md §15.8·§15.8a — 인정 값을 적어도 같은 열쇠로 이어 감) · headroom_share: 사전 검사에만 쓰는 장비 값(cpt.md §14.2) · resume_every_tokens: 재개 간격(산출 바이트 불변 — §15.12, 출발 점검의 재개 간격 계획 칸은 logs — §15.30 ②)
# gpus·gpu_memory_gb: 장비 선언(장 수 상한 검사)·한 장 메모리(사전 메모리 검사) — 산출 바이트·측정값을 바꾸지 않음(§14.7 — 회차 R-M1, D2-0685 · 이전 설계 §5.3).
#   num_gpus(분할 경로·축약 순서를 바꿈)는 정체 안 그대로
# gpu_peak_tflops 는 정체 안(§15.30 ② — 감사 TT3): 출발 점검의 MFU 측정값과 학습 관문 edges.preflight_mfu 가 이 값에 기댐. preflight 만 받고 기본 null 이면
# params 해시에서 빠짐(ADDED_PARAMS_OMIT_IF_DEFAULT) — 학습 명령·끝난 run 의 정체 불변
OUTDATED: dict[str, str] = {}
#: 역할 → 산출 타입(cpt.md §15.2·§15.22 ① — types.toml 정본)
ROLES = {
    "final": "checkpoint_native",
    "trace": "train_trace",
    "points": "checkpoint_series",
    "merged": "checkpoint_native",
    "train_state": "cpt_train_state",
    "report": "cpt_preflight",
}
#: 명령별 산출 역할(§15.2 표 — train 은 판 2 그대로)
COMMAND_ROLES = {
    "train": ("final", "trace"),
    "stable": ("trace", "points", "train_state"),
    "pretrain": ("final", "trace", "points", "merged"),
    "preflight": ("report",),
    "graft": ("final",),  # §15.44 — 어댑터 이식(학습 없음) · 산출 = 병합 체크포인트 하나
}
#: 명령별 제어 입력 타입(권리·parents 밖 — §15.2). 내용 대조: preflight = edges.preflight_same(회차 C4), probe = inputs.probe_shape(회차 C5)
CONTROL_INPUTS = {"preflight": ("cpt_preflight",), "probe": ("forgetting_probe",)}
STATE_TYPES = ("cpt_train_state",)
#: 평가 지점·병합·이어 학습 명령(구간 있는 학습 자료 + wsd 만)
SERIES_COMMANDS = ("stable", "pretrain")
#: init 이 받는 타입 — types.toml 의 checkpoint_hf 와 is_a 하위(checkpoint_native)
INIT_TYPES = ("checkpoint_hf", "checkpoint_native")
MEASURES = (
    "cpt.tokens_seen",
    "cpt.steps",
    "cpt.loss_first",
    "cpt.loss_final",
    "cpt.data_exhausted",
    "cpt.tail_tokens_dropped",
    "cpt.memory_estimate_gb",
    "cpt.peak_gpu_mb",
    "cpt.determinism",
    "cpt.ledger",
    "cpt.sample",
    "cpt.extrapolated_full",
    "cpt.test_knobs",
    "cpt.wall_seconds",
    "cpt.peak_rss_mb",
    "cpt.phases",
    "cpt.schedule",
    "cpt.throughput",
    "cpt.doc_mask",
    "cpt.loss_path",
    "cpt.points",
    "cpt.merge",
    "cpt.disk",
    "cpt.preflight",
    "cpt.plan",
    "cpt.forgetting_watch",
    "cpt.domain_watch",
    "cpt.lora",
    "cpt.closed_book_order",
)
#: 〔§15.44 ⑦〕 graft 만 내는 measure — 학습 명령 산출의 measures.json 에는 넣지 않음(기존 명령 산출의 measures 바이트·단독 재검사 불변).
#: graft 산출은 MEASURES 전부(null) + 이 이름(artifact.measures_present 가 GRAFT_MEASURES 로 셈)
GRAFT_ONLY_MEASURES = ("cpt.graft",)
GRAFT_MEASURES = (*MEASURES, *GRAFT_ONLY_MEASURES)
TRACE_KEYS = ("step", "tokens", "loss", "lr", "grad_norm")
#: 판 3 trace 칸(cpt.md §15.9 — 판 1 칸은 그대로). 판 2 경로(구간 없는 binidx + linear_to_zero)는 쓰지 않아 줄 바이트가 판 2 와 같음.
#: 걸음 시간(step_seconds)은 trace 에 두지 않음 — 실행마다 달라 trace 바이트 결정성을 깨므로 logs/step_seconds.json·measure cpt.throughput 으로(D2-0576 ②)
TRACE_KEYS_V3 = ("clipped",)
TRACE_KEYS_NOT_IN = ("step_seconds",)
#: 토큰 장부 사유(닫힌 목록 — cpt.md §6·§15.5·§15.22 ③). doc_boundary_labels = 문서 경계를 넘어 손실에서 뺀 표지(마스킹 켬 — 그 토큰은 입력으로는 학습에 들어감) ·
#: deferred_anneal = 전체 stable run 이 맡지 않는 감쇠 구간 토큰(이은 pretrain 의 장부가 셈) · beyond_budget = 예산·limit·출발 점검 몫 밖만
LEDGER_REASONS = ("beyond_budget", "tail", "doc_boundary_labels", "deferred_anneal")
#: blend.json doc_unit 의 마스킹 단위(mix.md §27.3 — 문서 하나 = 등장 하나)
DOC_UNIT = "occurrence"
ORDER_KEYS = ("seed", "order_rule", "sequences", "first_sha256", "order_sha256")
ORDER_PHASE_KEYS = ("name", "sequences", "first_step", "steps", "first_sha256")
#: 기울기 자르기 문턱 — engines/hf.py OPT_V1["clip_grad_norm"] 과 같은 값(단위 시험이 대조). trace clipped = grad_norm > 이 값
CLIP_GRAD_NORM = 1.0
#: 감쇠 바닥을 받는 일정 꼴(cpt.md §15.4 〔PT1〕 — train 명령에서는 wsd 만)
FLOOR_DECAYS = ("wsd",)


@dataclass
class Plan:
    params: TrainParams | None = None
    failures: list[Finding] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    root: Path | None = None
    train_dir: Path | None = None
    init_dir: Path | None = None
    train_m: dict[str, Any] = field(default_factory=dict)
    init_m: dict[str, Any] = field(default_factory=dict)
    engine_versions: dict[str, str] = field(default_factory=dict)
    steps_total: int = 0
    steps_run: int = 0
    sequences_available: int = 0
    tokens_in: int = 0
    tail: int = 0
    memory_estimate_gb: float | None = None
    phased: bool = False
    legacy: bool = True
    phases: list[dict[str, Any]] = field(default_factory=list)
    schedule: SC.SchedulePlan | None = None
    #: 시퀀스 첫 BOS 로 실제로 붙일 접두(seq_start_bos = doc_prefix 이고 학습 자료 접두가 있을 때만 — 아니면 빈 목록)
    seq_prefix: list[int] = field(default_factory=list)
    keys: dict[str, str] = field(default_factory=dict)
    hits: dict[str, Path] = field(default_factory=dict)
    #: 명령·역할(cpt.md §15.2 — 구현 회차 C3)
    command: str = COMMAND
    roles: tuple[str, ...] = COMMAND_ROLES[COMMAND]
    #: 이번 run 의 걸음 범위(series.RunSpan — 이어 학습이면 A…T) · 평가 지점 걸음 · 병합 계획
    span: SR.RunSpan | None = None
    point_steps: list[int] = field(default_factory=list)
    merge: dict[str, Any] | None = None
    #: 제어 입력 디렉터리(preflight·probe) · 이어 학습 상태(resume_from)
    control_dirs: dict[str, Path] = field(default_factory=dict)
    state_dir: Path | None = None
    state_meta: dict[str, Any] = field(default_factory=dict)
    disk: dict[str, Any] | None = None
    #: 망각 문항(probe.json · 줄) — inputs.probe_shape 가 읽어 둔 것(엔진 묶음 계획의 재료, 구현 회차 C5)
    probe_doc: dict[str, Any] | None = None
    probe_lines: list[dict[str, Any]] = field(default_factory=list)
    probe_batch: dict[str, int] | None = None
    #: LoRA(cpt.md §15.24 — 구현 회차 C-lora): 대상 층 → (out, in) · 어댑터 매개변수 수 P_a(전체 학습이면 None)
    lora_shapes: dict[str, tuple[int, int]] = field(default_factory=dict)
    lora_params: int | None = None
    #: graft(§15.44): 시작 전 검사가 잰 토큰 id 표·모델 설정 대조와 어댑터의 학습 init(measure cpt.graft 재료)
    graft: dict[str, Any] | None = None

    def fail(self, item: str, error: str, message: str) -> None:
        self.failures.append(Finding(item, error, message))


def params_for_identity(p: TrainParams) -> dict[str, Any]:
    d = p.model_dump(mode="json")
    # schedule 은 준 칸만(cpt.md §15.12 — 판 3 의 새 칸 lr_peak·warmup_*·없음 값을 채워 넣지 않아 판 2 tiny 일정과 같은 해시·resolved_config)
    if p.schedule is not None:
        d["schedule"] = p.schedule.model_dump(mode="json", exclude_unset=True)
    # 〔§15.44 ③〕 명령별 필수가 된 학습 파라미터가 null 이면 빠짐 — graft 만 해당(학습 명령은 늘 값이 있어 바이트 불변)
    for k in TRAINING_REQUIRED:
        if d.get(k, 0) is None:
            d.pop(k)
    for k in CACHE_IGNORE:
        d.pop(k, None)
    for k in (
        ADDED_PARAMS_OMIT_IF_DEFAULT
    ):  # 더하기만인 파라미터 — 기본값이면 옛 run 과 같은 params(docs/tools/cpt.md §13.6)
        if d.get(k) == TrainParams.model_fields[k].default:
            d.pop(k, None)
    return d


def resolved_body(p: TrainParams, role: str, command: str = COMMAND) -> dict[str, Any]:
    return {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": role,
        "command": command,
        "contract_version": CONTRACT_VERSION,
        "params": params_for_identity(p),
        "params_hash_excludes": list(CACHE_IGNORE),
        "parents_in_run": {},
    }


def parents_of(p: TrainParams) -> list[dict[str, str]]:
    """산출 parents — train·init, 이어 학습이면 resume_from(학습 상태 — 이어 학습한 가중치의 조상, §15.2). preflight·probe 는 제어 입력이라 뺌.
    graft(§15.44) = init · adapter(tool.toml [[produces]] final 의 parents 선언 순서 — train 은 graft 에 없음).
    graft 차이 꼴(§15.48) = init · trained · base(같은 선언 순서)."""
    if p.trained is not None or p.base is not None:
        return [
            {"role": "init", "content_id": p.init.content_id},
            *([{"role": "trained", "content_id": p.trained.content_id}] if p.trained else []),
            *([{"role": "base", "content_id": p.base.content_id}] if p.base else []),
        ]
    if p.adapter is not None:
        return [
            {"role": "init", "content_id": p.init.content_id},
            {"role": "adapter", "content_id": p.adapter.content_id},
        ]
    assert p.train is not None
    out = [
        {"role": "train", "content_id": p.train.content_id},
        {"role": "init", "content_id": p.init.content_id},
    ]
    if p.resume_from is not None:
        out.append({"role": "resume_from", "content_id": p.resume_from.content_id})
    return out


def derivation_key(
    p: TrainParams,
    role: str,
    *,
    line: str | None,
    engine_versions: dict[str, str],
    command: str = COMMAND,
) -> str:
    body = resolved_body(p, role, command)
    return M.derivation_key(
        parents=parents_of(p),
        params_hash=M.params_hash(body["params"]),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=TOOL,
        tool_version=TOOL_VERSION,
        engine=p.engine,
        engine_versions=engine_versions,
        contract_version=CONTRACT_VERSION,
        source_digest=M.tree_digest([SRC_DIR], REPO_ROOT),
        image_digest=None,
        tokenizer_line=line,
        chat_line=None,
        seed=p.schedule.seed
        if p.schedule is not None
        else None,  # graft = 시드 없음(학습 없음 · 결정적 병합)
    )


def memory_threshold_bytes(p: TrainParams) -> float:
    """장당 메모리 사전 검사 임계 = (1 − headroom_share) × gpu_memory_gb × 10⁹(cpt.md §14.2). 기본 0.10 에서는
    옛 `0.9 × gpu_memory_gb × 10⁹` 와 같은 부동소수 값(곱셈 순서도 같음 — 시험이 여러 장비 값으로 대조)."""
    return (1 - p.headroom_share) * p.gpu_memory_gb * 1e9


def memory_estimate_bytes(
    *,
    params: int,
    vocab: int,
    hidden: int,
    layers: int,
    seq_len: int,
    micro_batch: int,
    num_gpus: int = 1,
    activation_checkpointing: bool = False,
    tie_embeddings: bool = True,
    bf16: bool = True,
    fused_loss: bool = False,
    lora: dict[str, int] | None = None,
) -> int:
    """GPU **한 장**이 필요한 바이트(cpt.md §3 ⑤ · §13.3).

    num_gpus = 1 · 체크포인팅 끔 — 판 1 식 그대로: 매개변수 × 16 + seq × 배치 × 어휘 × 4 × 3 + seq × 배치 × hidden × 층 × 34.
    그 밖(분할 학습, FSDP2):
      ① 분할 상태 = 매개변수 × 16 ÷ num_gpus (fp32 가중치 4 + fp32 기울기 4 + Adam 두 상태 8 을 장마다 몫으로)
      ② 모은 매개변수 순간 몫 = (뿌리 묶음 + 층 2개) × (모은 가중치 2|4 + 모은 기울기 4) — 뿌리 묶음 = 임베딩(+ 안 묶였으면 lm_head)·마지막 노름,
         층 2개 = 지금 층 + 미리 모으는 다음 층. 층 하나 = (매개변수 − 뿌리 묶음) ÷ 층 수. num_gpus = 1 이면 모을 일이 없어 0
      ③ 로짓 몫 = seq × 배치 × 어휘 × 4 × 3 (판 1 과 같음) — 융합 손실(fused_loss)이면 조각 FUSED_LOSS_CHUNK_TOKENS × 어휘 × 12(cpt.md §15.6 — 조각마다 로짓을 만들고 버림)
      ④ 활성값 몫 = seq × 배치 × hidden × 층 × 34 — 체크포인팅 켜면 층 경계 입력 seq × 배치 × hidden × 층 × 2 + 한 층의 34 배
    micro_batch 는 이 장이 한 번에 돌리는 시퀀스 수(호출하는 쪽이 min(micro_batch, 한 걸음 시퀀스 ÷ num_gpus) 로 줌).
    lora = {params(P_a), targets(대상 층 수), r} 이면 LoRA 식(cpt.md §15.24 ⑧ — 공용 엔진 lora.memory_bytes): ①′ (P × 동결 바이트 + P_a × 16) ÷ N ·
      ②′ (뿌리 + 층 2개) × 동결 바이트(기울기 없음 — N = 1 이면 0) · ③ ④ 같음 · ⑤ 어댑터 활성값. 동결 바이트 = 2(bf16) | 4(fp32).
    """
    tokens = seq_len * micro_batch
    logits = (min(FUSED_LOSS_CHUNK_TOKENS, tokens) if fused_loss else tokens) * vocab * 4 * 3
    if activation_checkpointing:
        acts = tokens * hidden * layers * 2 + tokens * hidden * 34
    else:
        acts = tokens * hidden * layers * 34
    root = vocab * hidden * (1 if tie_embeddings else 2)
    layer = max(0, params - root) // max(1, layers)
    if lora is not None:
        from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

        part = LR.memory_bytes(
            params=params,
            lora_params=lora["params"],
            n_targets=lora["targets"],
            layers=layers,
            root=root,
            layer=layer,
            tokens=tokens,
            r=lora["r"],
            num_gpus=num_gpus,
            activation_checkpointing=activation_checkpointing,
            frozen_bytes=2 if bf16 else 4,
        )
        return part["state"] + part["gather"] + logits + acts + part["adapter_act"]
    if num_gpus <= 1:
        return params * 16 + logits + acts  # 판 1 식(fused_loss 끔이면 그대로)
    gather = (root + 2 * layer) * ((2 if bf16 else 4) + 4)
    return params * 16 // num_gpus + gather + logits + acts


def text_config(cfg: dict[str, Any]) -> dict[str, Any]:
    """config.json 의 언어 모델 설정 — 다중모달 래퍼(gemma4·qwen3_5 등)는 text_config 안에 있고, 평평한 설정은 그대로."""
    inner = cfg.get("text_config")
    return inner if isinstance(inner, dict) and inner else cfg


def plan_steps(
    budget_tokens: int,
    seq_len: int,
    micro_batch: int,
    grad_accum: int,
    sequences_available: int,
    limit: int | None,
) -> tuple[int, int, bool]:
    """(일정의 전체 스텝 수, 이번에 돌 스텝 수, 데이터 모자람) — cpt.md §3 ①."""
    per = micro_batch * grad_accum
    budget_steps = budget_tokens // (seq_len * per)
    avail = sequences_available // per
    total = min(budget_steps, avail)
    run = min(total, limit) if limit is not None else total
    return total, run, avail < budget_steps


def _json(p: Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8"))


def lr_peak_of(p: TrainParams) -> float | None:
    """정점 학습률 — 최상위 lr_peak(본 크기 — 판 3)가 있으면 그것, 아니면 schedule.lr_peak(tiny — 판 1), 둘 다 없고 출발 점검 설정이 있으면
    preflight_check.lr_peak(preflight 명령 — 정점을 고르기 전의 점검용, §15.12 〔PT13〕). 자리 하나만 오는지는 precheck params.schema·command_fit."""
    if p.lr_peak is not None:
        return p.lr_peak
    if p.schedule.lr_peak is not None:
        return p.schedule.lr_peak
    return p.preflight_check.lr_peak if p.preflight_check is not None else None


def is_legacy(p: TrainParams, phased: bool, prefix: list[int] | None = None) -> bool:
    """판 2 경로 — 구간 없는 binidx + linear_to_zero + 판 3 엔진 손잡이 끔(doc_mask·fused_loss false, 시퀀스 첫 BOS 가 실제로 붙지 않음).
    이 경로는 학습·산출 바이트가 판 2 와 같다(trace 판 3 칸·checkpoint.json schedule 칸을 쓰지 않음 — cpt.md §15.15).
    prefix = 학습 자료의 문서 접두(blend.json bos_prefix_ids) — seq_start_bos = doc_prefix 라도 접두가 비면 none 으로 동작(§15.5)."""
    return (
        not phased
        and p.schedule.decay == "linear_to_zero"
        and not p.doc_mask
        and not p.fused_loss
        and not seq_prefix_of(p, prefix)
    )


def seq_prefix_of(p: TrainParams, prefix: list[int] | None) -> list[int]:
    """시퀀스 첫 BOS 로 실제로 붙일 접두 — seq_start_bos = doc_prefix 이고 학습 자료 접두가 있을 때만, 아니면 빈 목록(= none 으로 동작)."""
    return list(prefix or []) if p.seq_start_bos == "doc_prefix" else []


def seq_start_bos_effective(p: TrainParams, prefix: list[int] | None) -> str:
    """기록용 실제 동작 — 접두가 비면 값과 무관하게 none(§15.5 「기록도 none」)."""
    return "doc_prefix" if seq_prefix_of(p, prefix) else "none"


def doc_index_problems(train_dir: Path, blend: dict[str, Any]) -> list[str]:
    """edges.doc_index(cpt.md §15.5 — doc_mask = true 일 때만): 마스킹 단위가 선언됐고(blend.json doc_unit = occurrence — mix.md §27.3)
    데이터셋마다 `.idx` 문서 수 = docs.jsonl.zst 의 그 데이터셋 줄 수(구간 있는 binidx 는 구간·데이터셋마다). 문서 끝 구분 토큰은
    inputs.boundary_recheck 의 binidx.eos_terminated 가 이미 전수로 봄(같은 사실 — 구간별 데이터셋마다)."""
    probs = []
    if blend.get("doc_unit") != DOC_UNIT:
        probs.append(
            f"blend.json doc_unit = {blend.get('doc_unit', '(칸 없음)')!r} — 문서 경계 마스킹은 문서 하나 = 등장 하나({DOC_UNIT!r})로 선언된 학습 자료만 받습니다(mix.md §27.3)"
        )
    try:
        rows = BX.docs_rows(train_dir)
    except (OSError, ValueError) as e:
        return [*probs, f"docs.jsonl.zst 를 읽지 못함 — {e}"]
    count: dict[tuple[Any, Any], int] = {}
    for r in rows:
        key = (r.get("phase"), r.get("dataset"))
        count[key] = count.get(key, 0) + 1
    for ds in BX.all_datasets(blend):
        try:
            n = len(BX.read_idx(train_dir / (BX._prefix(ds) + ".idx")).lengths)
        except (OSError, ValueError) as e:
            probs.append(f"{ds.get('name')} 색인을 읽지 못함 — {e}")
            continue
        got = count.get((ds.get("_phase"), ds.get("name")), 0)
        if n != got:
            probs.append(
                f"{ds.get('_phase') or '-'}·{ds.get('name')}: .idx 문서 {n} ≠ docs.jsonl.zst 줄 {got}"
            )
    return probs


def lr_param_problems(p: TrainParams, command: str = COMMAND) -> tuple[list[str], list[str]]:
    """(params.schema 문제, params.values_present 문제) — 정점 학습률 자리 둘(cpt.md §15.12): 둘 다 오거나 둘 다 없으면 param_invalid,
    최상위 lr_peak 가 null 로 오면 param_value_missing(사람·탐침이 정할 값 — 기본값으로 대신하지 않음).
    preflight 명령은 두 자리를 다 받지 않고 preflight_check.lr_peak 로만 돈다(〔PT13〕 — 오면 params.command_fit 이 거부)."""
    if command == "preflight":
        return [], []
    top_given = "lr_peak" in p.model_fields_set
    sch = p.schedule.lr_peak is not None
    if top_given and sch:
        return [
            "정점 학습률이 두 자리에 옴(lr_peak 와 schedule.lr_peak) — 하나만 둡니다(cpt.md §15.12)"
        ], []
    if not top_given and not sch:
        return [
            "정점 학습률이 없음 — tiny 는 schedule.lr_peak, 본 크기는 lr_peak(config cpt.training.lr_peak)"
        ], []
    if top_given and p.lr_peak is None:
        return [], [
            "lr_peak 가 비었습니다(config cpt.training.lr_peak = null) — 학습률 탐침 뒤 사람이 고른 값을 적습니다(cpt.md §15.10)"
        ]
    return [], []


#: 출발 전 점검 명령만 받는 파라미터(cpt.md §15.12 — 다른 명령이 받으면 param_invalid)
PREFLIGHT_ONLY = ("preflight_check", "early_window_tolerance", "gpu_peak_tflops")
#: 학습 명령만 받는 파라미터(preflight 가 받으면 param_invalid)
TRAINING_ONLY = ("preflight", "resume_from", "mfu_min_required", "decay_floor")
#: stable·pretrain 만 받는 파라미터(학습 중 경보 — cpt.md §15.8·§15.8a, 회차 C5)
SERIES_ONLY = ("forgetting_alarm", "domain_alarm")


def command_fit_problems(p: TrainParams, command: str = COMMAND) -> list[str]:
    """params.command_fit — 이 명령·일정 꼴이 받지 않는 파라미터(cpt.md §15.4 〔PT1〕·§15.12·§15.13).
    train: 감쇠 바닥은 wsd 만 · 평가 지점·병합·이어 학습·망각 문항을 받지 않음(재개 간격만).
    stable: 바닥·병합·이어 학습을 받지 않음 · wsd 와 평가 지점 필수. pretrain: wsd·평가 지점·last_k_average 필수.
    preflight: wsd · 점검 설정 셋(preflight_check·early_window_tolerance·gpu_peak_tflops) 필수 · 정점 학습률 자리 둘·바닥·이어 학습·점검 입력·MFU 하한을 받지 않음
    (평가 지점·병합·재개 간격은 학습 계획 plan.json 의 재료로 선택). 점검 설정 셋은 다른 명령이 받지 않음."""
    probs = []
    given = p.model_fields_set
    if p.adapter is not None:  # §15.44 — 어댑터 입력은 graft 만
        probs.append(
            f"{command} 는 입력 adapter 를 받지 않습니다 — 어댑터를 다른 init 에 얹는 것은 graft 명령뿐입니다(cpt.md §15.44)"
        )
    got = [k for k in ("trained", "base") if getattr(p, k) is not None]
    if got:  # §15.48 — 차이 꼴 입력은 graft 만
        probs.append(
            f"{command} 는 입력 {got} 를 받지 않습니다 — 전체 가중치 차이를 다른 init 에 얹는 것은 graft 명령뿐입니다(cpt.md §15.48)"
        )
    if command not in SERIES_COMMANDS:
        bad = [k for k in SERIES_ONLY if getattr(p, k) is not None]
        if bad:
            probs.append(
                f"{command} 는 학습 중 경보 {bad} 를 받지 않습니다(stable·pretrain 만 — 탐침·점검은 망각을 eval 로 재서 보고할 뿐 멈추지 않음, cpt.md §15.8·§15.8a)"
            )
    if command == "preflight":
        if p.schedule.decay != "wsd":
            probs.append(
                f"preflight 는 decay = wsd 만 받습니다(지금 {p.schedule.decay}) — 본 학습과 같은 일정의 앞부분을 재므로(cpt.md §15.9)"
            )
        for k in PREFLIGHT_ONLY:
            if getattr(p, k) is None:
                probs.append(
                    f"preflight 는 {k} 가 필요합니다(config — cpt.md §15.12: preflight_check ← cpt.training.preflight · "
                    "early_window_tolerance ← mix.share_tolerance.share_abs · gpu_peak_tflops ← compute.gpu_peak_bf16_tflops)"
                )
        if "lr_peak" in given or p.schedule.lr_peak is not None:
            probs.append(
                "preflight 는 정점 학습률(lr_peak·schedule.lr_peak)을 받지 않습니다 — 정점을 고르기 전의 점검이라 preflight_check.lr_peak 로만 돎(cpt.md §15.12 〔PT13〕)"
            )
        bad = [k for k in TRAINING_ONLY if getattr(p, k) is not None]
        if bad:
            probs.append(
                f"preflight 는 {bad} 를 받지 않습니다(학습 명령의 파라미터 — 감쇠 바닥은 점검 몫 밖, 점검 입력·MFU 하한은 점검을 받는 쪽 — cpt.md §15.12)"
            )
        if "merge" in given and p.merge != "last_k_average":
            probs.append(
                f"preflight 의 merge 는 학습 계획의 병합 지점 재료라 last_k_average 만 받습니다(지금 {p.merge}) — 병합 지점이 필요 없으면 칸을 두지 않음"
            )
        return probs
    bad = [k for k in PREFLIGHT_ONLY if getattr(p, k) is not None]
    if bad:
        probs.append(
            f"{command} 는 출발 전 점검 설정 {bad} 를 받지 않습니다(preflight 명령만 — cpt.md §15.12)"
        )
    if p.mfu_min_required is not None and p.preflight is None:
        probs.append(
            "mfu_min_required 는 승인된 출발 점검(preflight 입력)의 실측 MFU 와 대조하는 값이라 preflight 입력이 있어야 합니다(cpt.md §15.11)"
        )
    if command in SERIES_COMMANDS:
        if p.schedule.decay != "wsd":
            probs.append(
                f"{command} 는 decay = wsd 만 받습니다(지금 {p.schedule.decay}) — 일정 유지 끝(감쇠 시작 직전)과 감쇠 구간이 있어야 함(cpt.md §15.2)"
            )
        if p.checkpoints is None:
            probs.append(
                f"{command} 는 평가 지점 checkpoints{{eval_points_tokens, eval_every_tokens_after}} 가 필요합니다(config cpt.training.checkpoints — cpt.md §15.7)"
            )
    else:
        if p.checkpoints is not None:
            probs.append(
                "train 은 평가 지점(checkpoints)을 받지 않습니다 — 재개 간격(resume_every_tokens)만(cpt.md §15.12). 평가 지점이 필요하면 pretrain"
            )
        for k in ("probe", "resume_from"):
            if getattr(p, k) is not None:
                probs.append(
                    f"train 은 {k} 를 받지 않습니다(stable·pretrain 의 입력 — cpt.md §15.2)"
                )
    if command in ("train", "stable"):
        bad = sorted({"merge", "merge_k"} & given)
        if bad:
            probs.append(
                f"{command} 는 병합 파라미터 {bad} 를 받지 않습니다(병합은 pretrain 만 — cpt.md §15.7)"
            )
    if command == "stable":
        if p.decay_floor is not None:
            probs.append(
                f"stable 은 감쇠 바닥(decay_floor = {p.decay_floor})을 받지 않습니다 — 감쇠 구간에 닿지 않으므로 실행 열쇠에 바닥이 들지 않게(cpt.md §15.4 〔PT1〕)"
            )
        if p.resume_from is not None:
            probs.append(
                "stable 은 resume_from 을 받지 않습니다(이어 학습은 pretrain — cpt.md §15.7)"
            )
    if command == "pretrain" and p.merge != "last_k_average":
        probs.append(
            f"pretrain 은 merge = last_k_average 만 받습니다(지금 {p.merge}) — merged 역할이 언제나 생기므로. 병합 없는 학습은 train(cpt.md §15.7)"
        )
    if command != "stable" and p.decay_floor is not None and p.schedule.decay not in FLOOR_DECAYS:
        probs.append(
            f"decay = {p.schedule.decay} 는 감쇠 바닥(decay_floor = {p.decay_floor})을 받지 않습니다 — 감쇠 구간에 닿는 wsd 만 받음"
            "(실행 열쇠에 바닥이 들지 않게; warmup_stable 은 감쇠 없음, linear_to_zero 는 0 까지 — cpt.md §15.4)"
        )
    return probs


def floor_values_problems(p: TrainParams, command: str = COMMAND) -> tuple[list[str], list[str]]:
    """(params.schema, params.values_present) — wsd 는 decay_floor 필수(없으면 param_invalid), 값이 probe 면 param_value_missing.
    stable 은 바닥을 받지 않으므로 요구하지 않음(받으면 params.command_fit 이 거부)."""
    if p.schedule.decay not in FLOOR_DECAYS or command in ("stable", "preflight"):
        return [], []
    if p.decay_floor is None:
        return [
            f"decay = {p.schedule.decay} 는 decay_floor 가 필요합니다(config cpt.decay_floor)"
        ], []
    if p.decay_floor == "probe":
        return [], [
            "decay_floor = probe — 감쇠 바닥은 파일럿 안 바닥 탐침 뒤 사람이 정합니다(config cpt.decay_floor, cpt.md §15.10). 기본값으로 대신하지 않음"
        ]
    return [], []


def anneal_phase_problems(train_dir: Path, blend: dict[str, Any]) -> list[str]:
    """edges.anneal_phase(cpt.md §15.4 〔PT6〕) — `.idx` 에서 다시 센 감쇠 구간 토큰 몫이 입력 measure `mix.shares.anneal_tokens.realized` 와 같고
    그 행이 ok = true 인지(허용 = mix 가 그 행에 적은 tolerance — 식은 mix 한 곳, 이 도구는 허용을 따로 두지 않음)."""
    try:
        tok = BX.phase_tokens(train_dir, blend)
    except (OSError, ValueError) as e:
        return [f"구간 있는 binidx 의 색인을 읽지 못함 — {e}"]
    total = sum(tok.values())
    if not total or not tok.get("anneal"):
        return [
            f"감쇠 구간(anneal) 토큰이 없음(구간 토큰 {tok}) — 감쇠 구간이 빈 학습 자료로는 학습률 일정을 세우지 못함"
        ]
    share = tok["anneal"] / total
    try:
        meas = _json(train_dir / M.MEASURES_NAME)
    except (OSError, ValueError) as e:
        return [f"입력 measures.json 을 읽지 못함 — {e}"]
    row = (meas.get("mix.shares") or {}).get("anneal_tokens")
    if not isinstance(row, dict) or not all(
        k in row for k in ("nominal", "realized", "tolerance", "ok")
    ):
        return [
            f"입력 measure mix.shares.anneal_tokens(감쇠 구간 몫의 mix 기록 — nominal·realized·tolerance·ok)가 없거나 꼴이 아님: {row!r:.200}"
        ]
    probs = []
    real = row["realized"]
    if not isinstance(real, (int, float)) or abs(share - real) > 1e-12:
        probs.append(
            f"감쇠 구간 토큰 몫을 .idx 에서 다시 세면 {share!r}(anneal {tok['anneal']} ÷ 전체 {total}) ≠ mix 기록 realized {real!r}"
        )
    if row["ok"] is not True:
        probs.append(
            f"mix 기록 mix.shares.anneal_tokens.ok = {row['ok']!r} — 감쇠 구간 몫이 mix 의 허용 밖"
        )
    try:
        if (
            row["ok"] is True
            and abs(float(real) - float(row["nominal"])) > float(row["tolerance"]) + 1e-12
        ):
            probs.append(
                f"감쇠 구간 몫 {real!r} 가 목표 {row['nominal']!r} ± 허용 {row['tolerance']!r}(mix 기록) 밖 — ok 칸과 값이 어긋남"
            )
    except (TypeError, ValueError):
        probs.append(f"mix.shares.anneal_tokens 의 nominal·tolerance 가 수가 아님: {row!r:.200}")
    return probs


def rewarm_problem(init_meta: dict[str, Any], sched: SC.SchedulePlan) -> str | None:
    """params.no_rewarm(cpt.md §15.4) — init checkpoint.json 의 schedule.phase_at_end = anneal 인데 이 run 이 예열(W > 0)로 시작하면 거부.
    schedule 칸이 없는 init(판 1·2 산출·ckpt import)은 「알 수 없음 → 통과」(§15.14)."""
    rec = init_meta.get("schedule")
    if not isinstance(rec, dict) or rec.get("phase_at_end") != "anneal" or sched.warmup <= 0:
        return None
    return (
        f"init 체크포인트는 학습률을 바닥까지 내린 뒤의 것입니다(checkpoint.json schedule.phase_at_end = anneal, lr_end {rec.get('lr_end')!r}) — "
        f"이 run 은 예열 {sched.warmup} 걸음으로 다시 올립니다(decay = {sched.decay})"
    )


def phase_layout(
    train_dir: Path,
    seq_len: int,
    per_step: int,
    *,
    seed: int | None = None,
    prefix: list[int] | None = None,
) -> dict[str, Any]:
    """`.idx` 길이만으로 구간별 토큰·걸음(토큰을 읽지 않음 — 사후 검사의 일정 재계산용). 구간 없는 binidx 면 phased = false 와 전체 토큰.
    prefix(시퀀스 첫 BOS 로 실제로 붙일 접두)가 있으면 걸음 = 구간 시퀀스 수(문서 길이·순서로 짠 수 — binidx.phase_seq_counts) ÷ per_step(seed 필요)."""
    blend = _json(train_dir / "blend.json")
    if not BX.is_phased(blend):
        total = sum(
            sum(BX.read_idx(train_dir / (BX._prefix(ds) + ".idx")).lengths)
            for ds in BX.all_datasets(blend)
        )
        return {"phased": False, "tokens": total}
    step_tok = seq_len * per_step
    tok = BX.phase_tokens(train_dir, blend)
    if prefix:
        assert seed is not None
        nseq = BX.phase_seq_counts(train_dir, seed, seq_len, prefix)
        phases = [
            {"name": ph, "tokens": tok.get(ph, 0), "steps": nseq.get(ph, 0) // per_step}
            for ph in BX.PHASE_ORDER
        ]
    else:
        phases = [
            {"name": ph, "tokens": tok.get(ph, 0), "steps": tok.get(ph, 0) // step_tok}
            for ph in BX.PHASE_ORDER
        ]
    return {
        "phased": True,
        "phases": phases,
        "steps_available": sum(x["steps"] for x in phases),
        "anneal_start": phases[0]["steps"] + 1,
    }


def build_schedule(
    p: TrainParams, *, steps_total: int, anneal_start: int | None
) -> SC.SchedulePlan:
    """이 run 의 학습률 일정(cpt.md §15.4). steps_total = 일정 전체 T(표본 limit 은 앞부분만 돎)."""
    s = p.schedule
    peak = lr_peak_of(p)
    assert peak is not None
    if s.decay == "linear_to_zero":
        assert s.warmup_steps is not None
        return SC.SchedulePlan("linear_to_zero", steps_total, s.warmup_steps, peak)
    assert s.warmup_share is not None and s.warmup_min_steps is not None
    w = SC.warmup_steps_of(s.warmup_share, s.warmup_min_steps, steps_total)
    if s.decay == "warmup_stable":
        return SC.SchedulePlan("warmup_stable", steps_total, w, peak)
    return SC.SchedulePlan(
        "wsd", steps_total, w, peak, anneal_start=anneal_start, floor_name=p.decay_floor
    )


def phased_steps(p: TrainParams, steps_available: int, limit: int | None) -> tuple[int, int, bool]:
    """구간 있는 binidx 의 (일정 전체 T, 이번에 돌 걸음, 데이터 모자람) — budget null = 한 바퀴(§15.3 ③), 정수 = 앞에서부터 그 토큰까지."""
    s = p.schedule
    if s.budget_tokens is None:
        total, short = steps_available, False
    else:
        want = s.budget_tokens // (s.seq_len * s.micro_batch * s.grad_accum)
        total, short = min(want, steps_available), steps_available < want
    run = min(total, limit) if limit is not None else total
    return total, run, short


def resume_same_problems(plan: Plan, p: TrainParams) -> tuple[list[str], list[str]]:
    """edges.resume_same(cpt.md §15.7 〔PT1·PT14〕) — (input_invalid 문제, param_invalid 문제). 이어 받을 상태의 state.json 이
    같은 학습 자료·같은 init·같은 대조 열쇠(params_digest — 감쇠 구간 전용 칸 뺀 정체 파라미터)이고, phase_at_end = stable · step = A − 1 ·
    tokens_seen = (A − 1) × 걸음 토큰인지. 장 수가 다르면 param_invalid(같은 num_gpus 로만 — §15.14)."""
    meta = plan.state_meta
    span = plan.span
    assert span is not None
    want_step = span.first - 1
    bad: list[str] = []
    if meta.get("binidx") != p.train.content_id:
        bad.append(
            f"상태의 학습 자료 {meta.get('binidx')} ≠ 이 run 의 {p.train.content_id} — 다른 학습 자료로 잇는 길은 없습니다(파일럿 자료 → 본 자료 금지, §15.7)"
        )
    if meta.get("init") != p.init.content_id:
        bad.append(f"상태의 init {meta.get('init')} ≠ 이 run 의 {p.init.content_id}")
    digest = SR.resume_digest(params_for_identity(p))
    if meta.get("params_digest") != digest:
        bad.append(
            f"상태의 대조 열쇠 params_digest {meta.get('params_digest')} ≠ 이 run 의 {digest} — 정점 학습률·데이터 순서 시드·장비 쪽 설정·평가 지점 등 "
            f"감쇠 구간 전용({', '.join(SR.RESUME_DIGEST_EXCLUDE[:3])}) 밖의 파라미터가 달라짐"
        )
    if meta.get("phase_at_end") != "stable":
        bad.append(
            f"상태의 phase_at_end = {meta.get('phase_at_end')!r} — 일정 유지 끝(stable)의 상태에서만 잇습니다"
        )
    if meta.get("step") != want_step:
        bad.append(
            f"상태의 걸음 {meta.get('step')} ≠ 감쇠 시작 직전 A − 1 = {want_step}(이 run 이 학습 자료에서 다시 센 값)"
        )
    if meta.get("tokens_seen") != want_step * span.step_tokens:
        bad.append(
            f"상태의 tokens_seen {meta.get('tokens_seen')} ≠ (A − 1) × 걸음 토큰 = {want_step * span.step_tokens}"
        )
    sd = plan.state_dir
    if sd is not None and not (sd / "state" / "progress.json").is_file():
        bad.append("상태 산출에 state/progress.json 이 없음(다 쓴 재개 상태가 아님)")
    gpus = (
        []
        if meta.get("num_gpus") == p.num_gpus
        else [
            f"상태의 num_gpus {meta.get('num_gpus')} ≠ 이 run 의 {p.num_gpus} — 분할 상태는 같은 장 수로만 이어 갑니다(cpt.md §15.14)"
        ]
    )
    return bad, gpus


def series_plan(plan: Plan, p: TrainParams) -> None:
    """이번 run 의 걸음 범위·평가 지점·병합 계획(cpt.md §15.7)과 이어 학습 대조. plan.steps_run 을 이번 run 의 마지막 걸음 번호로 맞춤."""
    s = p.schedule
    sched = plan.schedule
    assert sched is not None
    step_tok = s.seq_len * s.micro_batch * s.grad_accum
    resumed = plan.command == "pretrain" and p.resume_from is not None
    if plan.command == "preflight":
        preflight_span(plan, p, step_tok)
        return
    if plan.command in SERIES_COMMANDS and sched.anneal_start is None:
        return
    span = SR.plan_span(
        plan.command,
        total=plan.steps_total,
        anneal_start=sched.anneal_start,
        step_tokens=step_tok,
        resumed=resumed,
        limit=p.limit,
    )
    plan.span = span
    plan.steps_run = span.last
    if span.last < span.first:
        plan.fail(
            "edges.seq_len",
            "input_invalid",
            f"이번 run 이 돌 걸음이 없음(걸음 {span.first}…{span.last})",
        )
        return
    if plan.command in SERIES_COMMANDS and p.checkpoints is not None:
        mk = p.merge_k if plan.command == "pretrain" else None
        plan.point_steps = SR.point_steps(
            span, p.checkpoints.eval_points_tokens, p.checkpoints.eval_every_tokens_after, mk
        )
        if plan.command == "pretrain":
            plan.merge = SR.merge_members(span, p.merge_k)
    if resumed and plan.state_meta:
        bad, gpus = resume_same_problems(plan, p)
        for m in bad:
            plan.fail("edges.resume_same", "input_invalid", m)
        for m in gpus:
            plan.fail("edges.resume_same", "param_invalid", m)


#: 출발 점검이 대조하는 장비 쪽 칸(cpt.md §15.2 — 일정 칸 decay·예열·lr_peak·budget_tokens·decay_floor 는 대조하지 않음 〔PT2〕)
PREFLIGHT_EQUIPMENT = (
    "seq_len",
    "micro_batch",
    "grad_accum",
    "num_gpus",
    "doc_mask",
    "seq_start_bos",
    "fused_loss",
    "activation_checkpointing",
    "dtype",
    "training_method",
    "lora",
    "kernel_determinism",
)
#: 장비 쪽 칸이 없는 옛 점검 report.json 을 읽을 때의 값(C-lora 전 점검 = 전체 학습 — cpt.md §15.24 ⑦ ·
#: kernel_determinism 은 기본값이면 report 에 적지 않으므로 없음 = bitwise — §15.40 ③)
PREFLIGHT_EQUIPMENT_DEFAULTS: dict[str, Any] = {
    "training_method": "full",
    "lora": None,
    "kernel_determinism": "bitwise",
}
#: 점검 ④ 저장 → 재개로 다시 도는 걸음 수(마지막 이 걸음을 상태에서 다시 돌려 대조 — 설계 범위)
PREFLIGHT_RESUME_STEPS = 3
#: 출발 점검이 돌아야 하는 최소 걸음(④ 저장 → 재개 · 처리량 중앙값이 둘째 걸음부터)
PREFLIGHT_MIN_STEPS = 3


def kernel_deterministic(p: TrainParams) -> bool:
    """실제 결정 조건 ②~④ 를 켤지 = kernel_determinism == bitwise **그리고** 시험 손잡이 PMODEL_CPT_BREAK ≠ nondeterministic(cpt.md §15.40 ①).
    ①(cuBLAS 작업 공간)은 `__main__` 이 손잡이만 보고 정함 — tolerance 여도 켜진 채(순위 프로세스는 부모 env 를 물려받음)."""
    return p.kernel_determinism == "bitwise" and not knobs.nondeterministic()


def determinism_compare(p: TrainParams) -> tuple[bool, bool]:
    """점검 ⑥ 결정성 비용 비교 run(3 회)의 (deterministic, undo_determinism) — 본 run 의 반대 조건(cpt.md §15.40 ②).
    bitwise → 끔 + 같은 프로세스의 앞 run 이 켠 ②~④ 되돌림(지금 그대로) · tolerance → 켬(여러 장뿐 — 순위 프로세스가 새로 떠 되돌림 불필요;
    시험 손잡이가 켜져 있으면 켜지 않음)."""
    if p.kernel_determinism == "bitwise":
        return False, True
    return not knobs.nondeterministic(), False


def equipment_of(p: TrainParams) -> dict[str, Any]:
    """report.json equipment · edges.preflight_same 의 대조 칸(파라미터 값 그대로). kernel_determinism 은 기본값이 아닐 때만 적음
    (기본 점검 report 바이트 불변 — cpt.md §15.40 ③, 칸 없음 = bitwise)."""
    s = p.schedule
    # 칸 없음 = bitwise(§15.40 ③) — 파라미터 꼴만 흉내 낸 대역(재검사 시험의 이름 공간)도 회차 전 칸 그대로 받게 getattr
    kd_val = getattr(p, "kernel_determinism", "bitwise")
    kd = {} if kd_val == "bitwise" else {"kernel_determinism": kd_val}
    return {
        "seq_len": s.seq_len,
        "micro_batch": s.micro_batch,
        "grad_accum": s.grad_accum,
        "num_gpus": p.num_gpus,
        "doc_mask": p.doc_mask,
        "seq_start_bos": p.seq_start_bos,
        "fused_loss": p.fused_loss,
        "activation_checkpointing": p.activation_checkpointing,
        "dtype": s.dtype,
        # LoRA 갈래(cpt.md §15.24 ⑦ — 메모리·처리량이 방식에 달림)
        "training_method": p.training_method,
        "lora": p.lora.model_dump(mode="json") if p.lora is not None else None,
        # 결정 조건 파라미터(cpt.md §15.40 ③ — 점검 ⑥ 걸음 시간·plan.json 예상 장비 시간이 이 값에 달림)
        **kd,
    }


def preflight_same_problems(pdir: Path, p: TrainParams) -> list[str]:
    """edges.preflight_same(cpt.md §15.2) — 승인된 점검 report.json 의 inputs{train, init} = 이 run 의 입력 content_id, equipment = 이 run 의 장비 쪽 칸.
    다른 칸을 메시지에 모두 적음(회복 = 같은 설정으로 preflight 를 다시 돌려 승인)."""
    try:
        rep = _json(pdir / "report.json")
    except (OSError, ValueError) as e:
        return [f"출발 점검 report.json 을 읽지 못함 — {e}"]
    probs = []
    ins = rep.get("inputs") or {}
    for role, ref in (("train", p.train), ("init", p.init)):
        if ins.get(role) != ref.content_id:
            probs.append(f"{role}: 점검 {str(ins.get(role))[:30]}… ≠ 이 run {ref.content_id[:30]}…")
    eq = rep.get("equipment") or {}
    mine = equipment_of(p)
    diff = [
        f"{k}: 점검 {eq.get(k, PREFLIGHT_EQUIPMENT_DEFAULTS.get(k))!r} ≠ 이 run {mine.get(k, PREFLIGHT_EQUIPMENT_DEFAULTS.get(k))!r}"
        for k in PREFLIGHT_EQUIPMENT
        if eq.get(k, PREFLIGHT_EQUIPMENT_DEFAULTS.get(k))
        != mine.get(k, PREFLIGHT_EQUIPMENT_DEFAULTS.get(k))
    ]
    if diff:
        probs.append("장비 쪽 칸 — " + "; ".join(diff))
    return probs


def preflight_mfu_problem(pdir: Path, need: float) -> str | None:
    """edges.preflight_mfu(cpt.md §15.11 〔PT9〕) — 받은 점검의 measure cpt.throughput.mfu ≥ mfu_min_required. 점검에 MFU 가 없으면(잴 수 없었음) 미달로 셈."""
    try:
        thr = _json(pdir / M.MEASURES_NAME).get("cpt.throughput") or {}
    except (OSError, ValueError) as e:
        return f"출발 점검의 measures.json 을 읽지 못함 — {e}"
    mfu = thr.get("mfu")
    if not isinstance(mfu, (int, float)) or isinstance(mfu, bool) or mfu < need:
        return f"이 학습은 출발 점검의 MFU 가 {need} 이상일 때만 돕니다(실측 {mfu!r}). 사람 결정의 조건이므로 기준을 낮추려면 먼저 결정을 받습니다"
    return None


def preflight_steps_of(share: float, total: int) -> int:
    """출발 점검이 학습할 걸음 = ceil(share × T)(cpt.md §15.9 — 「preflight.share × 전체 걸음」, 걸음은 정수라 올림 — 설계 범위)."""
    return max(1, math.ceil(share * total - 1e-9))


def preflight_span(plan: Plan, p: TrainParams, step_tok: int) -> None:
    """preflight 명령의 걸음 범위 1…ceil(share × T)(limit 이면 그만큼) — 예열·일정 유지 안(A − 1 이하)이어야 하고(감쇠 바닥을 받지 않으므로),
    점검 ④(저장 → 재개)·처리량 중앙값을 재려면 PREFLIGHT_MIN_STEPS 걸음 이상."""
    sched = plan.schedule
    assert sched is not None and p.preflight_check is not None
    a = sched.anneal_start
    if a is None:
        return
    planned = preflight_steps_of(p.preflight_check.share, plan.steps_total)
    last = min(planned, p.limit) if p.limit is not None else planned
    if planned > a - 1:
        plan.fail(
            "params.schema",
            "param_invalid",
            f"파라미터가 스키마에 맞지 않습니다 — 출발 점검 걸음 ceil(share {p.preflight_check.share} × T {plan.steps_total}) = {planned} 가 "
            f"일정 유지 끝 A − 1 = {a - 1} 을 넘음(점검은 예열·일정 유지 안에서만 — 감쇠 바닥을 받지 않음, cpt.md §15.9)",
        )
        return
    if last < PREFLIGHT_MIN_STEPS:
        plan.fail(
            "params.schema",
            "param_invalid",
            f"파라미터가 스키마에 맞지 않습니다 — 출발 점검 걸음 {last} < {PREFLIGHT_MIN_STEPS}(점검 ④ 저장 → 재개와 처리량 중앙값에 필요 — "
            "share·limit 를 키우거나 더 큰 학습 자료로 점검)",
        )
        return
    plan.span = SR.RunSpan(
        "preflight",
        1,
        last,
        plan.steps_total,
        a,
        step_tok,
        sample=last < planned,
        planned_last=planned,
    )
    plan.steps_run = last


def precheck(
    raw_params: dict[str, Any],
    out: Path,
    *,
    names: dict[str, str] | None = None,
    command: str = COMMAND,
) -> Plan:
    from pydantic import ValidationError  # noqa: PLC0415 — 가벼운 의존(이 모듈 import 를 싸게)

    if command == GRAFT_COMMAND:  # §15.44 — 학습 없는 명령은 따로(graft.py)
        from .graft import precheck_graft  # noqa: PLC0415

        return precheck_graft(raw_params, out, names=names)
    plan = Plan(command=command, roles=COMMAND_ROLES[command])
    for k in sorted(set(raw_params) & set(OUTDATED)):
        plan.fail("params.outdated", "param_invalid", f"없어진 키 `{k}` — {OUTDATED[k]}")
    try:
        p = TrainParams.model_validate(raw_params, context={"command": command})
    except ValidationError as e:
        errs = "; ".join(
            f"{'.'.join(str(x) for x in er['loc'])}: {er['msg']}"
            for er in e.errors(include_url=False)
        )
        plan.fail("params.schema", "param_invalid", f"파라미터가 스키마에 맞지 않습니다 — {errs}")
        return plan
    plan.params = p
    # params.schema(자리 둘·필수 바닥) · params.command_fit · params.values_present — 판 3(cpt.md §15.12·§15.13)
    lr_bad, lr_missing = lr_param_problems(p, command)
    fl_bad, fl_missing = floor_values_problems(p, command)
    for m in lr_bad + fl_bad:
        plan.fail("params.schema", "param_invalid", f"파라미터가 스키마에 맞지 않습니다 — {m}")
    fit = command_fit_problems(p, command)
    for m in fit:
        plan.fail("params.command_fit", "param_invalid", m)
    for m in lr_missing + fl_missing:
        plan.fail("params.values_present", "param_value_missing", m)
    sched_ok = not (lr_bad or fl_bad or lr_missing or fl_missing or fit)
    for k, allowed in IMPLEMENTED.items():
        if getattr(p, k) not in allowed:
            plan.fail(
                "params.implemented",
                "param_value_not_implemented",
                f"{k} = {getattr(p, k)!r} 는 이 판에서 구현되지 않았습니다(구현: {', '.join(allowed)})",
            )
    # params.lora_fit 의 짝 검사(training_method ↔ lora — cpt.md §15.24 ②)는 입력을 읽기 전에도(나머지 lora_fit 은 init 가중치 머리를 읽은 뒤)
    why = lora_pair_problem(p)
    if why:
        plan.fail("params.lora_fit", "param_invalid", why)
    root = input_root(out)
    plan.root = root
    is_sample = p.limit is not None
    # inputs.manifest
    try:
        plan.train_dir, plan.train_m = read_input(root, "train", p.train, ("binidx",))
        # init = checkpoint_hf 와 그 is_a 하위(checkpoint_native — 앞 학습의 산출, cpt.md §15.2 표). 재가열 금지(params.no_rewarm)가 뜻을 가지는 자리
        plan.init_dir, plan.init_m = read_input(root, "init", p.init, INIT_TYPES)
    except Fail as e:
        plan.fail("inputs.manifest", e.error_type, e.message)
        return plan
    # inputs.manifest — 제어 입력(stable·pretrain 필수, train 의 preflight 선택 — §15.2)·이어 학습 상태(pretrain 선택). 내용 대조: preflight = edges.preflight_same, probe = C5
    extra_in: list[tuple[str, Path, dict[str, Any]]] = []
    wanted = (
        CONTROL_INPUTS
        if command in SERIES_COMMANDS
        else {"preflight": CONTROL_INPUTS["preflight"]}
        if command == "train" and p.preflight is not None
        else {"probe": CONTROL_INPUTS["probe"]}
        if command == "preflight" and p.probe is not None
        else {}
    )
    if wanted:
        for role, types in wanted.items():
            ref = getattr(p, role)
            if ref is None:
                plan.fail(
                    "inputs.manifest",
                    "input_missing",
                    f"{command} 의 필수 입력 `{role}`({types[0]})이 없습니다 — 레시피 단계의 inputs 에 승인된 산출을 잇습니다(cpt.md §15.2)",
                )
                continue
            try:
                d, m = read_input(root, role, ref, types)
            except Fail as e:
                plan.fail("inputs.manifest", e.error_type, e.message)
                continue
            plan.control_dirs[role] = d
            extra_in.append((role, d, m))
    if p.resume_from is not None and command == "pretrain":
        try:
            plan.state_dir, sm = read_input(root, "resume_from", p.resume_from, STATE_TYPES)
            extra_in.append(("resume_from", plan.state_dir, sm))
            plan.state_meta = _json(plan.state_dir / "state.json")
        except Fail as e:
            plan.fail("inputs.manifest", e.error_type, e.message)
        except (OSError, ValueError) as e:
            plan.fail(
                "edges.resume_same",
                "input_invalid",
                f"이어 학습 상태의 state.json 을 읽지 못함 — {e}",
            )
    # inputs.not_sample
    for role, d, m in (
        ("train", plan.train_dir, plan.train_m),
        ("init", plan.init_dir, plan.init_m),
        *extra_in,
    ):
        try:
            why = sample_problem(m, d, consumer_is_sample=is_sample)
        except M.ManifestError as e:
            why = f"입력 `{role}` 의 resolved_config 를 읽지 못해 표본 여부를 모릅니다 — {e}"
        if why:
            plan.fail("inputs.not_sample", "input_is_sample", why)
    # inputs.boundary_recheck
    try:
        bprobs = BX.boundary_problems(plan.train_dir, plan.train_m, root)
    except Fail as e:
        plan.fail("inputs.boundary_recheck", e.error_type, f"train(binidx) 경계 검사: {e.message}")
        bprobs = None
    except (OSError, ValueError) as e:
        bprobs = [f"binidx 를 읽지 못함 — {e}"]
    if bprobs:
        plan.fail(
            "inputs.boundary_recheck",
            "input_invalid",
            "train(binidx) 경계 검사 실패: " + "; ".join(bprobs[:5]),
        )
    cprobs = checkpoint_problems(plan.init_dir, manifest_line=plan.init_m.get("tokenizer_line"))
    eng_missing = [c for c in cprobs if "엔진이 없어" in c]
    if eng_missing:
        plan.fail("inputs.boundary_recheck", "engine_missing", "init 경계 검사: " + eng_missing[0])
    other = [c for c in cprobs if c not in eng_missing]
    if other:
        plan.fail(
            "inputs.boundary_recheck",
            "input_invalid",
            "init(checkpoint_hf) 경계 검사 실패: " + "; ".join(other[:5]),
        )
    # edges.tokenizer_line
    try:
        blend = _json(plan.train_dir / "blend.json")
    except (OSError, ValueError):
        blend = {}
    init_line = plan.init_m.get("tokenizer_line")
    if blend.get("tokenizer_line") != init_line or plan.train_m.get("tokenizer_line") != init_line:
        plan.fail(
            "edges.tokenizer_line",
            "edges_tokenizer_mismatch",
            f"학습 데이터의 tokenizer_line {blend.get('tokenizer_line') or plan.train_m.get('tokenizer_line')} ≠ "
            f"init 체크포인트의 {init_line}",
        )
    # edges.doc_sep — blend.json 의 문서 구분 토큰 = init 토크나이저 audit 의 doc_sep_id(cpt.md §3 ①, D2-0189 ⑩)
    try:
        init_audit = _json(plan.init_dir / "tokenizer-audit.json")
    except (OSError, ValueError):
        init_audit = {}
    if blend.get("doc_sep_id") is None or blend.get("doc_sep_id") != init_audit.get("doc_sep_id"):
        plan.fail(
            "edges.doc_sep",
            "edges_tokenizer_mismatch",
            f"학습 데이터의 문서 구분 토큰 id {blend.get('doc_sep_id')} ≠ init 토크나이저 audit 의 doc_sep_id "
            f"{init_audit.get('doc_sep_id')}",
        )
    # edges.bos_prefix — blend.json 의 문서 머리 BOS 접두 = 시작 체크포인트 checkpoint.json `bos.prefix_ids`(D2-0419).
    #   칸이 없으면 빈 접두(blend 는 판 4 이전, checkpoint 는 ckpt 가 bos 를 적기 전 산출물)
    try:
        ck_bos = (_json(plan.init_dir / "checkpoint.json")).get("bos")
    except (OSError, ValueError):
        ck_bos = None
    ck_prefix = ck_bos.get("prefix_ids", []) if isinstance(ck_bos, dict) else []
    data_prefix = BX.bos_prefix(blend)
    if data_prefix is None or data_prefix != ck_prefix:
        plan.fail(
            "edges.bos_prefix",
            "edges_tokenizer_mismatch",
            f"학습 데이터의 문서 머리 BOS 접두 {blend.get('bos_prefix_ids', '(칸 없음 = 빈 접두)')!r} ≠ "
            f"init 체크포인트 checkpoint.json bos.prefix_ids {ck_prefix!r}",
        )
    # params.values_present — 시퀀스 첫 BOS: 접두가 있는 학습 자료(Gemma 계열)에서 null 이면 사람·점검 ⑧ 이 정할 값이 빈 것(§15.5). 접두가 비면 값과 무관하게 none
    if p.seq_start_bos is None and data_prefix:
        plan.fail(
            "params.values_present",
            "param_value_missing",
            f"seq_start_bos 가 비었습니다(config cpt.training.seq_start_bos = null) — 학습 자료의 문서 접두 {data_prefix} 가 있어 문서 중간에서 시작하는 시퀀스에 접두를 붙일지"
            "(none | doc_prefix) 정해야 합니다. 출발 전 점검 ⑧ 의 추천을 보고 적습니다(cpt.md §15.5)",
        )
    plan.seq_prefix = seq_prefix_of(p, data_prefix)
    # edges.preflight_same · edges.preflight_mfu — 받은 출발 점검이 같은 자료·init·장비 쪽 칸으로 만들어졌는지, MFU 하한(cpt.md §15.2·§15.11)
    pdir = plan.control_dirs.get("preflight")
    if pdir is not None:
        for m in preflight_same_problems(pdir, p):
            plan.fail("edges.preflight_same", "preflight_mismatch", m)
        if p.mfu_min_required is not None:
            why = preflight_mfu_problem(pdir, p.mfu_min_required)
            if why:
                plan.fail("edges.preflight_mfu", "mfu_below_required", why)
    # edges.doc_index — 문서 경계 마스킹의 단위·색인(cpt.md §15.5 — doc_mask = true 일 때만)
    if p.doc_mask and not bprobs:
        for m in doc_index_problems(plan.train_dir, blend):
            plan.fail("edges.doc_index", "input_invalid", f"문서 경계 마스킹: {m}")
    # edges.anneal_phase — 감쇠 구간 토큰 몫을 .idx 에서 다시 세어 mix 기록값(mix.shares.anneal_tokens)과 대조(cpt.md §15.4 〔PT6〕)
    plan.phased = BX.is_phased(blend)
    plan.legacy = is_legacy(p, plan.phased, data_prefix)
    if plan.phased and not bprobs:
        for m in anneal_phase_problems(plan.train_dir, blend):
            plan.fail("edges.anneal_phase", "input_invalid", m)
    # inputs.closed_book_source — 닫힌 책 binidx(blend.json closed_book.rule = cb-1)의 구간 조건: 문답 문서마다 자기 원문이
    # 같은 구간이나 앞 구간에 있어야 순서 규칙이 풀림(cpt.md §15.33 · mix.md §38.3 ⑤). 닫힌 책 표지 없는 binidx 는 검사할 것 없음
    if not bprobs and plan.train_dir is not None:
        try:
            cb_probs = BX.closed_book_structure_problems(plan.train_dir)
        except (OSError, ValueError) as e:
            cb_probs = [f"docs.jsonl.zst 를 읽지 못함 — {e}"]
        for m in cb_probs:
            plan.fail("inputs.closed_book_source", "input_invalid", f"닫힌 책 문답 순서: {m}")
    # edges.seq_len
    try:
        cfg = _json(plan.init_dir / "model" / "config.json")
        meta = _json(plan.init_dir / "checkpoint.json")
    except (OSError, ValueError) as e:
        plan.fail(
            "edges.seq_len",
            "input_invalid",
            f"init 의 config.json·checkpoint.json 을 읽지 못함 — {e}",
        )
        return plan
    # params.implemented — 융합 손실은 동일성 시험을 통과한 구조(최상위 model_type)만(cpt.md §15.6 — 머리 쪽 처리를 빠뜨린 융합 손실 = v1 사고)
    if p.fused_loss and cfg.get("model_type") not in FUSED_LOSS_MODEL_TYPES:
        plan.fail(
            "params.implemented",
            "param_value_not_implemented",
            f"fused_loss = true 는 이 모델 구조(model_type {cfg.get('model_type')!r})에서 구현되지 않았습니다(구현: {', '.join(FUSED_LOSS_MODEL_TYPES)} — "
            "융합/일반 손실·기울기 동일성 시험을 통과한 구조만). config.local.yaml 에 cpt.training.memory.fused_loss: false 를 적습니다",
        )
    cfg = text_config(cfg)
    lora_mem = lora_fit_check(plan, p)
    if p.schedule.seq_len > int(cfg.get("max_position_embeddings", 0)):
        plan.fail(
            "edges.seq_len",
            "input_invalid",
            f"schedule.seq_len {p.schedule.seq_len} > init 의 max_position_embeddings {cfg.get('max_position_embeddings')}",
        )
    if p.schedule.budget_tokens is None and not plan.phased:
        plan.fail(
            "params.schema",
            "param_invalid",
            "파라미터가 스키마에 맞지 않습니다 — schedule.budget_tokens = null(한 바퀴)은 구간(main·anneal)이 있는 학습 자료에서만 받습니다(cpt.md §15.3 ③)",
        )
    elif not bprobs and plan.train_dir is not None and plan.phased:
        try:
            per = p.schedule.micro_batch * p.schedule.grad_accum
            lay = phase_layout(
                plan.train_dir,
                p.schedule.seq_len,
                per,
                seed=p.schedule.seed,
                prefix=plan.seq_prefix,
            )
            plan.phases = lay["phases"]
            plan.tokens_in = sum(x["tokens"] for x in lay["phases"])
            plan.steps_total, plan.steps_run, _ = phased_steps(p, lay["steps_available"], p.limit)
            if plan.steps_run < 1:
                plan.fail(
                    "edges.seq_len",
                    "input_invalid",
                    f"학습할 걸음이 0 — 구간마다 한 걸음(seq_len × micro_batch × grad_accum = {p.schedule.seq_len * per} 토큰)을 못 채우거나 budget_tokens 가 작음"
                    f"(구간 토큰 {[(x['name'], x['tokens']) for x in lay['phases']]})",
                )
            elif sched_ok:
                plan.schedule = build_schedule(
                    p, steps_total=plan.steps_total, anneal_start=lay["anneal_start"]
                )
        except (OSError, ValueError) as e:
            plan.fail(
                "edges.seq_len", "input_invalid", f"구간 있는 binidx 의 색인을 읽지 못함 — {e}"
            )
    elif not bprobs and plan.train_dir is not None:
        try:
            asm = BX.assemble(
                plan.train_dir, p.schedule.seed, p.schedule.seq_len, prefix=plan.seq_prefix
            )
            plan.sequences_available, plan.tokens_in, plan.tail = (
                asm["sequences_available"],
                asm["tokens_in"],
                asm["tail"],
            )
            plan.steps_total, plan.steps_run, _ = plan_steps(
                p.schedule.budget_tokens,
                p.schedule.seq_len,
                p.schedule.micro_batch,
                p.schedule.grad_accum,
                plan.sequences_available,
                p.limit,
            )
            if plan.steps_run < 1:
                plan.fail(
                    "edges.seq_len",
                    "input_invalid",
                    f"학습할 스텝이 0 — binidx {plan.tokens_in} 토큰이 한 스텝(seq_len × micro_batch × grad_accum = "
                    f"{p.schedule.seq_len * p.schedule.micro_batch * p.schedule.grad_accum})보다 적거나 budget_tokens 가 작음",
                )
            if plan.steps_run >= 1 and sched_ok:
                plan.schedule = build_schedule(p, steps_total=plan.steps_total, anneal_start=None)
        except Fail as e:
            plan.fail("edges.seq_len", e.error_type, e.message)
    if (
        plan.schedule is not None
    ):  # params.schema 의 일정 조건(§15.4 — W < A − 1 · T − A ≥ 2 · W < T)
        for m in plan.schedule.problems():
            plan.fail("params.schema", "param_invalid", f"파라미터가 스키마에 맞지 않습니다 — {m}")
    # 걸음 범위·평가 지점·병합 계획(§15.7 — stable·pretrain) · edges.resume_same(이어 학습)
    if plan.schedule is not None and plan.steps_total >= 1:
        series_plan(plan, p)
    # params.no_rewarm — 바닥까지 내린 체크포인트(phase_at_end = anneal)에서 다시 예열해 올리지 않음(D2-0563 ④, cpt.md §15.4)
    if plan.schedule is not None:
        why = rewarm_problem(meta, plan.schedule)
        if why:
            plan.fail("params.no_rewarm", "rewarm_forbidden", why)
    # tokenizer.probes_match
    try:
        audit = _json(plan.init_dir / "tokenizer-audit.json")
        tp = TL.probes_match_problems(plan.init_dir / "tokenizer", audit)
        if tp:
            plan.fail("tokenizer.probes_match", "edges_tokenizer_mismatch", "; ".join(tp))
    except ImportError as e:
        plan.fail(
            "tokenizer.probes_match",
            "engine_missing",
            f"tokenizers 가 없어 probe 를 다시 인코딩하지 못함 — {e}",
        )
    except (OSError, ValueError) as e:
        plan.fail(
            "tokenizer.probes_match",
            "input_invalid",
            f"init 의 tokenizer-audit.json 을 읽지 못함 — {e}",
        )
    # inputs.probe_shape — 망각 문항의 꼴·토크나이저 계보(probe.tokenizer_line_matches)·probe.json.init = init·배치 구성·경보에 필요한 부분(cpt.md §15.13 — 회차 C5)
    if "probe" in plan.control_dirs:
        probe_shape_check(plan, p)
    # upstream.revoked
    rv = revoked_problems(
        root,
        [p.train.content_id, p.init.content_id]
        + [r.content_id for r in (p.preflight, p.probe, p.resume_from) if r is not None],
    )
    if rv:
        plan.fail("upstream.revoked", "upstream_revoked", "; ".join(rv))
    # rights.train_allowed
    if rights_of(plan.train_m)["train"] == "deny":
        plan.fail(
            "rights.train_allowed",
            "rights_action_denied",
            f"학습 데이터 `{plan.train_m.get('name')}` 의 rights.train = deny",
        )
    # env.engine_present
    plan.engine_versions, eprobs = engine_status(ENGINE_DISTS)
    if eprobs:
        plan.fail("env.engine_present", "engine_missing", "엔진 확인 실패: " + "; ".join(eprobs))
    # env.gpu
    if not eprobs:
        from .engines import hf  # noqa: PLC0415 — 엔진 모듈(함수 안 import 규약)

        ok, n, name = hf.gpu_status()
        if not ok or n < 1:
            plan.fail(
                "env.gpu",
                "gpu_unavailable",
                "torch.cuda 가 GPU 를 보지 못합니다(CUDA_VISIBLE_DEVICES·드라이버 확인)",
            )
        else:
            if n < p.num_gpus:
                plan.fail(
                    "env.gpu",
                    "gpu_unavailable",
                    f"num_gpus = {p.num_gpus} 인데 torch.cuda 가 보는 GPU 는 {n}장입니다(CUDA_VISIBLE_DEVICES 확인)",
                )
            else:
                use = f"앞 {p.num_gpus}장(FSDP2 분할 학습)" if p.num_gpus > 1 else "첫 장만 씀"
                plan.notes.append(f"GPU: {name} (보이는 장치 {n}, {use})")
    # env.memory_estimate
    per_step = p.schedule.micro_batch * p.schedule.grad_accum
    est = memory_estimate_bytes(
        params=int(meta.get("params") or 0),
        vocab=int(cfg.get("vocab_size", 0)),
        hidden=int(cfg.get("hidden_size", 0)),
        layers=int(cfg.get("num_hidden_layers", 0)),
        seq_len=p.schedule.seq_len,
        micro_batch=min(p.schedule.micro_batch, per_step // p.num_gpus),
        num_gpus=p.num_gpus,
        activation_checkpointing=p.activation_checkpointing,
        tie_embeddings=bool(cfg.get("tie_word_embeddings", True)),
        bf16=p.schedule.dtype == "bf16",
        fused_loss=p.fused_loss,
        lora=lora_mem,
    )
    plan.memory_estimate_gb = round(est / 1e9, 3)
    if est > memory_threshold_bytes(p):
        plan.fail(
            "env.memory_estimate",
            "gpu_memory_insufficient",
            f"필요 메모리 추정 {plan.memory_estimate_gb} GB(장당, num_gpus {p.num_gpus}) > gpu_memory_gb {p.gpu_memory_gb} 의 {round((1 - p.headroom_share) * 100)}%",
        )
    # env.disk_free — 재개 상태·state·내보내기 어림의 1.2배(§15.7)
    if plan.span is not None:
        n_par = int(meta.get("params") or 0)
        need = SR.disk_estimate(
            params=n_par,
            n_points=1 if command == "preflight" else len(plan.point_steps),
            resume=command == "preflight" or p.resume_every_tokens is not None,
            state_out="train_state" in plan.roles,
            final="final" in plan.roles,
            merged="merged" in plan.roles,
            lora_params=plan.lora_params,
        )
        try:
            import shutil  # noqa: PLC0415

            Path(out).mkdir(parents=True, exist_ok=True)
            free = shutil.disk_usage(out).free
        except OSError:
            free = None
        plan.disk = {
            "estimate_bytes": need,
            "free_bytes": free,
            "margin": SR.DISK_MARGIN,
            "rule": "매개변수 × (16 바이트 × 재개 상태(최근 둘 + 쓰는 중 하나) + state 하나 + 2 바이트 × 내보내기(지점·final·merged))"
            if plan.lora_params is None
            else "LoRA(cpt.md §15.24 ⑤): 어댑터 매개변수 × 16 바이트 × (재개 상태 셋 + state 하나) + (매개변수 + 어댑터 매개변수) × 2 바이트 × 내보내기(지점·final — merged 는 전체 가중치만)",
        }
        if free is not None and free < SR.DISK_MARGIN * need:
            plan.fail(
                "env.disk_free",
                "disk_insufficient",
                f"출력 자리의 여유 디스크 {free / 1e9:.1f} GB 가 재개 상태·내보내기 어림 {need / 1e9:.1f} GB 의 {SR.DISK_MARGIN}배보다 적습니다",
            )
    # output.dir_writable
    try:
        Path(out).mkdir(parents=True, exist_ok=True)
        probe = Path(out) / f"{M.TMP_DIR_PREFIX}{uuid.uuid4().hex}"
        probe.mkdir()
        probe.rmdir()
    except OSError as e:
        plan.fail(
            "output.dir_writable", "output_not_writable", f"출력 루트에 쓸 수 없습니다: {out} — {e}"
        )
    if plan.failures:
        return plan
    # output.by_key
    names = names or {}
    for role in plan.roles:
        plan.keys[role] = derivation_key(
            p, role, line=init_line, engine_versions=plan.engine_versions, command=command
        )
        if names.get(role):
            hit, why = keyindex.lookup(Path(out), plan.keys[role], tool=TOOL, name=names[role])
            if hit is not None:
                vp = M.verify_dir(hit)
                if vp:
                    plan.fail(
                        "output.by_key",
                        "artifact_check_failed",
                        f"재사용하려던 {role} 완성본 {hit} 이 manifest 와 다릅니다: {vp[0]}",
                    )
                else:
                    plan.hits[role] = hit
                    plan.notes.append(f"{role}: 같은 derivation_key 의 완성본을 재사용({why})")
    return plan


def lora_pair_problem(p: TrainParams) -> str | None:
    """training_method = lora ⇔ lora 가 있음(cpt.md §15.24 ②)."""
    if (p.training_method == "lora") != (p.lora is not None):
        return (
            f"training_method = {p.training_method} 인데 lora 설정이 {'없습니다' if p.lora is None else '있습니다'} — "
            "training_method = lora ⇔ lora{r, alpha, targets, dropout} 가 있어야 합니다(config cpt.lora_arm — cpt.md §15.24 ②)"
        )
    return None


def lora_fit_check(plan: Plan, p: TrainParams) -> dict[str, int] | None:
    """params.lora_fit(cpt.md §15.24 ⑨) — training_method ↔ lora 짝 · dropout 구현(0 만 — D2-0597) · init 가중치(safetensors 머리)에서 고른 대상 층이 있고
    r ≤ 대상 층의 min(in, out). 통과하면 메모리 식 재료 {params(P_a), targets, r} 를 돌려주고 plan.lora_shapes·lora_params 를 채움."""
    from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

    if (
        lora_pair_problem(p) is not None or p.lora is None
    ):  # 짝 어긋남은 precheck 앞에서 이미 실패로 적음
        return None
    if float(p.lora.dropout) not in LR.IMPLEMENTED_DROPOUT:
        plan.fail(
            "params.lora_fit",
            "param_value_not_implemented",
            f"lora.dropout = {p.lora.dropout} 는 이 판에서 구현되지 않았습니다(구현: 0 — 결정적 학습 경로, D2-0597). config.local.yaml 에 cpt.lora_arm.adapter.dropout: 0 을 적습니다",
        )
        return None
    assert plan.init_dir is not None
    try:
        shapes = LR.target_shapes(LR.safetensors_shapes(plan.init_dir / "model"), p.lora.targets)
    except (OSError, ValueError) as e:
        plan.fail("params.lora_fit", "input_invalid", f"init 가중치 머리를 읽지 못함 — {e}")
        return None
    spec = LR.spec_of(p.lora.model_dump())
    for m in LR.fit_problems(shapes, spec):
        plan.fail(
            "params.lora_fit",
            "param_value_not_implemented" if not shapes else "param_invalid",
            f"LoRA 설정이 init 모델에 맞지 않습니다 — {m}",
        )
    if not shapes or LR.fit_problems(shapes, spec):
        return None
    plan.lora_shapes = shapes
    plan.lora_params = LR.trainable_params(shapes, spec.r)
    return {"params": plan.lora_params, "targets": len(shapes), "r": spec.r}


def lora_measure(plan: Plan, p: TrainParams, total_params: int) -> dict[str, Any] | None:
    """measure cpt.lora(cpt.md §15.24 ⑨) — 전체 학습이면 None(재지 않음)."""
    if p.lora is None or plan.lora_params is None:
        return None
    return {
        **p.lora.model_dump(mode="json"),
        "scale": p.lora.alpha / p.lora.r,
        "target_layers": len(plan.lora_shapes),
        "trainable_params": plan.lora_params,
        "trainable_share": (plan.lora_params / total_params) if total_params else None,
    }


def training_meta(
    p: TrainParams, adapter_sha256: str | None, *, merged: bool = False
) -> dict[str, Any]:
    """산출 checkpoint.json training 칸(LoRA 만 — 전체 학습 산출에는 칸이 없음, cpt.md §15.24 ⑤)."""
    assert p.lora is not None
    out: dict[str, Any] = {
        "method": "lora",
        "lora": {**p.lora.model_dump(mode="json"), "scale": p.lora.alpha / p.lora.r},
        "adapter_sha256": adapter_sha256,
    }
    if merged:
        out["merged_from_adapters"] = True
    return out


def lora_artifact_problems(
    d: Path, p: TrainParams, idir: Path | None, *, merged: bool = False
) -> list[str]:
    """LoRA 사후 검사(회차 LN — cpt.md §15.27 ①): 파라미터 맞대기 cpt.lora_meta + 타입 사전 검사 checkpoint.lora_merged·checkpoint.lora_adapter_shape.
    d = 체크포인트 하나(final·지점·merged 의 폴더 — model/·adapter/·checkpoint.json)."""
    return [*lora_meta_problems(d, p, merged=merged), *lora_type_problems(d, idir)]


def lora_meta_problems(d: Path, p: TrainParams, *, merged: bool = False) -> list[str]:
    """cpt.lora_meta(도구 범위 — 받은 lora 파라미터의 함수): checkpoint.json training = training_meta(파라미터, 어댑터 파일 sha256) ·
    전체 학습 산출은 training 칸이 없음 · 병합 평균은 adapter_sha256 = null + merged_from_adapters(cpt.md §15.24 ⑤ · §15.27 ②)."""
    from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

    try:
        meta = _json(d / "checkpoint.json")
    except (OSError, ValueError) as e:
        return [f"cpt.lora_meta: checkpoint.json 을 읽지 못함 — {e}"]
    if p.lora is None:
        if "training" in meta:
            return [
                "cpt.lora_meta: 전체 학습 산출의 checkpoint.json 에 training 칸이 있음(LoRA 산출만 — cpt.md §15.24 ⑤)"
            ]
        return []
    f = d / "adapter" / LR.ADAPTER_WEIGHTS
    sha = None if merged or not f.is_file() else LR.file_sha256(f)
    want = training_meta(p, sha, merged=merged)
    if meta.get("training") != want:
        return [
            f"cpt.lora_meta: checkpoint.json training {meta.get('training')!r} ≠ {want!r}(adapter_sha256 = 어댑터 파일 sha256)"
        ]
    return []


def lora_type_problems(d: Path, idir: Path | None) -> list[str]:
    """checkpoint.lora_merged · checkpoint.lora_adapter_shape(types.toml checkpoint_native·checkpoint_series requires — 회차 LN). checkpoint.json training 의
    공통 칸만 읽음(types.toml checkpoint_hf 주석 — method · lora{r, alpha, targets, dropout} · adapter_sha256, 배율은 alpha ÷ r 로 다시 셈 — sft 꼴도 같은 읽기).
    training 없음 또는 method = full → adapter/ 가 없는지만 · method = lora 이고 adapter_sha256 = null(병합 평균) → adapter/ 가 없는지만 ·
    그 밖 LoRA → 어댑터 파일 sha256 = adapter_sha256 · 열쇠·모양·설정 = init 에서 고른 대상 층 × {A, B} · 대상 층 전부의 병합 가중치 = init + 배율 · B · A(tr-6 — 표본 층 셋이던 것, D2-0621 ①) · 대상 밖 텐서 = init 바이트(tr-7 — 감사 TT4)."""
    from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

    try:
        tr = _json(d / "checkpoint.json").get("training")
    except (OSError, ValueError, AttributeError) as e:
        return [f"checkpoint.lora_merged: checkpoint.json 을 읽지 못함 — {e}"]
    ad = d / "adapter"
    method = tr.get("method") if isinstance(tr, dict) else None
    if tr is None or method == "full":
        return (
            ["checkpoint.lora_adapter_shape: 전체 학습 산출에 adapter/ 가 있음"]
            if ad.exists()
            else []
        )
    if method != "lora":
        return [
            f"checkpoint.lora_merged: checkpoint.json training.method {method!r} 가 full·lora 가 아님"
        ]
    lo = tr.get("lora")
    keys = ("r", "alpha", "targets", "dropout")
    try:
        assert isinstance(lo, dict) and all(k in lo for k in keys)
        spec = LR.spec_of({k: lo[k] for k in keys})
    except (AssertionError, KeyError, TypeError, ValueError):
        return [
            f"checkpoint.lora_merged: checkpoint.json training.lora 에 {list(keys)} 가 없거나 값이 꼴에 맞지 않음 — {lo!r}"
        ]
    sha = tr.get("adapter_sha256")
    if sha is None:  # 병합 평균(merged — 병합 가중치끼리의 평균, 어댑터 없음)
        return (
            ["checkpoint.lora_adapter_shape: adapter_sha256 = null(병합 평균)인데 adapter/ 가 있음"]
            if ad.exists()
            else []
        )
    f = ad / LR.ADAPTER_WEIGHTS
    if not f.is_file():
        return [f"checkpoint.lora_adapter_shape: {d.name}/adapter/{LR.ADAPTER_WEIGHTS} 가 없음"]
    probs = []
    got = LR.file_sha256(f)
    if got != sha:
        probs.append(
            f"checkpoint.lora_adapter_shape: 어댑터 파일 sha256 {got} ≠ checkpoint.json training.adapter_sha256 {sha}"
        )
    if idir is None:
        return [*probs, "checkpoint.lora_merged: 입력 init 체크포인트를 출력 루트에서 찾지 못함"]
    base = idir / "model"
    probs += LR.adapter_shape_problems(
        ad, spec, LR.safetensors_shapes(base), check="checkpoint.lora_adapter_shape"
    )
    if not probs:
        probs += LR.merged_problems(d / "model", base, ad, spec, check="checkpoint.lora_merged")
    return probs


def read_probe(d: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """probe.json 과 records/ 샤드 줄(id 순 그대로). zstandard 가 없으면 Fail(engine_missing — runtime.iter_jsonl_zst).
    C6: 지운 cpt forget.py 에서 옮김(채점·경보·⑤b 의 순수 계산은 공용 엔진 사본 _vendor/pmodel_train/forget — 그 사본은 도구 runtime 에 기대는 이 읽기만 뺐음)."""
    from .runtime import iter_jsonl_zst, shard_files  # noqa: PLC0415

    doc = json.loads((d / "probe.json").read_text(encoding="utf-8"))
    files, probs = shard_files(d, "records")
    if probs:
        raise ValueError("; ".join(probs))
    lines: list[dict[str, Any]] = []
    for f in files:
        lines.extend(iter_jsonl_zst(f))
    return doc, lines


def probe_shape_check(plan: Plan, p: TrainParams) -> None:
    """inputs.probe_shape(§15.13) — 꼴(받는 쪽이 쓰는 칸) · probe.tokenizer_line_matches(types 요구 — 토크나이저 계보 셋·init content_id·어휘 안)
    · 배치 구성(이 도구가 따를 수 있는 꼴) · 켜진 경보에 필요한 부분(일반 능력 경보 = 평균에 드는 벤치, 개발 기출 경보 = domain_watch 줄).
    통과하면 plan.probe_* 에 읽어 둠(엔진 묶음 계획 재료) · 알림에 벤치 이름·문항 수."""
    from ._vendor.pmodel_train import forget as FG  # noqa: PLC0415

    d = plan.control_dirs["probe"]
    assert plan.init_dir is not None
    try:
        doc, lines = read_probe(d)
    except Fail as e:
        plan.fail("inputs.probe_shape", e.error_type, f"망각 문항을 읽지 못함 — {e.message}")
        return
    except (OSError, ValueError) as e:
        plan.fail("inputs.probe_shape", "input_invalid", f"망각 문항을 읽지 못함 — {e}")
        return
    shape = FG.shape_problems(doc, lines)
    if shape:
        plan.fail("inputs.probe_shape", "input_invalid", "망각 문항 꼴: " + "; ".join(shape[:5]))
        return
    tok = FG.tokenizer_line_problems(doc, lines, M.read_manifest(d), plan.init_dir, plan.init_m)
    line_probs = [t for t in tok if "content_id" not in t]
    if line_probs:
        plan.fail("inputs.probe_shape", "edges_tokenizer_mismatch", "; ".join(line_probs))
    if len(line_probs) != len(tok):
        plan.fail(
            "inputs.probe_shape",
            "input_invalid",
            "망각 문항(probe.json.init)이 이 학습의 init 이 아닌 체크포인트로 잰 기준 점수입니다 — 같은 init 으로 eval 망각 문항을 다시 내고 승인합니다(cpt.md §15.8 〔PT5〕)",
        )
    batch, bprobs = FG.batch_of(doc)
    if bprobs:
        plan.fail(
            "inputs.probe_shape", "input_invalid", "망각 문항 배치 구성: " + "; ".join(bprobs)
        )
    # 점검 ⑤b (ⅰ) 의 채점 꼴 = probe 가 적은 자료형 · 장치 꼴(eval 이 기준 점수를 잰 꼴 — cpt.md §15.38 ④-1). 이 도구가 모르는 값이면 받지 않음
    _ef, eprobs = FG.eval_form_of(doc)
    if eprobs:
        plan.fail("inputs.probe_shape", "input_invalid", "망각 문항 채점 꼴: " + "; ".join(eprobs))
    benches = FG.bench_meta(doc)
    parts = {ln["part"] for ln in lines}
    in_avg = [b for b, v in benches.items() if v["part"] == FG.PART_FORGET and v["in_alarm_avg"]]
    if p.forgetting_alarm is not None and p.forgetting_alarm.enabled and not in_avg:
        plan.fail(
            "inputs.probe_shape",
            "input_invalid",
            "망각 문항에 경보 평균에 드는 일반 능력 벤치(part = forgetting_watch · in_alarm_avg = true)가 없습니다 — 망각 경보를 켠 학습은 시작하지 않습니다",
        )
    elif (
        plan.command == "preflight" and not in_avg
    ):  # C6 ④(cpt.md §15.27 ⑤ — sft §13 과 같은 짜임): 점검 ⑤b 가 일치율만으로 통과하지 않게 입력에서 막음
        plan.fail(
            "inputs.probe_shape",
            "input_invalid",
            "망각 문항에 경보 평균에 드는 일반 능력 벤치(part = forgetting_watch · in_alarm_avg = true)가 없습니다 — 점검 ⑤b 가 경보 평균 차를 잴 수 없어 출발 전 점검을 하지 않습니다",
        )
    if p.domain_alarm is not None and p.domain_alarm.enabled and FG.PART_DOMAIN not in parts:
        plan.fail(
            "inputs.probe_shape",
            "input_invalid",
            "망각 문항에 개발 기출 부분이 없습니다. eval forgetting_probe 를 새 판으로 다시 내고 승인합니다(cpt.md §15.8a)",
        )
    if any(f.item == "inputs.probe_shape" for f in plan.failures):
        return
    plan.probe_doc, plan.probe_lines, plan.probe_batch = doc, lines, batch
    per: dict[str, int] = {}
    for ln in lines:
        per[ln["bench"]] = per.get(ln["bench"], 0) + 1
    plan.notes.append(
        "망각 문항 "
        + " · ".join(
            f"{b}({benches[b]['part']}{'' if benches[b]['in_alarm_avg'] or benches[b]['part'] != FG.PART_FORGET else ' — 평균 밖'}) {n}줄"
            for b, n in sorted(per.items())
        )
        + f" — 경보 평균 벤치 {sorted(in_avg)}"
    )


# ══════════════════════════ 종료 검사 ══════════════════════════


def trace_problems(
    art: Path, *, per_step: int | None = None, v3: bool = False, phased: bool = False
) -> list[str]:
    """types train_trace checks: trace.shape · trace.data_order. v3 = 판 3 경로(줄마다 clipped — 걸음 시간은 trace 밖, D2-0576 ②), phased = data_order.json phases."""
    probs: list[str] = []
    try:
        rows = [
            json.loads(x)
            for x in (art / "trace.jsonl").read_text(encoding="utf-8").splitlines()
            if x.strip()
        ]
    except (OSError, ValueError) as e:
        return [f"trace.shape: trace.jsonl 을 읽지 못함 — {e}"]
    if not rows:
        probs.append("trace.shape: 줄이 없음")
    for i, r in enumerate(rows, 1):
        if not isinstance(r, dict) or any(k not in r for k in TRACE_KEYS):
            probs.append(f"trace.shape: 줄 {i} 에 키가 빠짐")
            break
        if r["step"] != i:
            probs.append(f"trace.shape: 줄 {i} 의 step = {r['step']}(1 부터 빈틈없이 올라야 함)")
            break
        if not (isinstance(r["loss"], (int, float)) and math.isfinite(r["loss"])):
            probs.append(f"trace.shape: 줄 {i} 의 loss 가 유한한 수가 아님")
            break
        if any(k in r for k in TRACE_KEYS_NOT_IN):
            probs.append(
                f"trace.shape: 줄 {i} 에 걸음 시간 칸 {list(TRACE_KEYS_NOT_IN)} 이 있음 — 실행마다 달라 trace 바이트 결정성을 깸(logs/step_seconds.json·measure cpt.throughput 으로 — D2-0576 ②)"
            )
            break
        if v3:
            if any(k not in r for k in TRACE_KEYS_V3):
                probs.append(f"trace.shape: 줄 {i} 에 판 3 칸 {list(TRACE_KEYS_V3)} 가 빠짐")
                break
            if type(r["clipped"]) is not bool:
                probs.append(f"trace.shape: 줄 {i} 의 clipped {r['clipped']!r} 가 참·거짓이 아님")
                break
            if r["clipped"] != (r["grad_norm"] > CLIP_GRAD_NORM):
                probs.append(
                    f"trace.shape: 줄 {i} 의 clipped {r['clipped']} 가 grad_norm {r['grad_norm']} > 자르기 문턱 {CLIP_GRAD_NORM} 과 다름"
                )
                break
        elif any(k in r for k in TRACE_KEYS_V3):
            probs.append(
                f"trace.shape: 줄 {i} 에 판 3 칸이 있음 — 판 2 경로(구간 없는 binidx + linear_to_zero)는 판 2 줄 그대로"
            )
            break
    try:
        do = _json(art / "data_order.json")
    except (OSError, ValueError) as e:
        return [*probs, f"trace.data_order: data_order.json 을 읽지 못함 — {e}"]
    miss = [k for k in ORDER_KEYS if k not in do]
    if miss:
        probs.append(f"trace.data_order: 키 없음 {miss}")
    elif rows and per_step is not None and do["sequences"] != rows[-1]["step"] * per_step:
        probs.append(
            f"trace.data_order: sequences {do['sequences']} ≠ 마지막 step × 스텝당 시퀀스 {rows[-1]['step']} × {per_step}"
        )
    if phased:  # 판 3 — phases[{name, sequences, first_step, steps, first_sha256}](cpt.md §15.3 ④)
        phs = do.get("phases")
        if not isinstance(phs, list) or [x.get("name") for x in phs if isinstance(x, dict)] != list(
            BX.PHASE_ORDER
        ):
            probs.append(
                f"trace.data_order: phases 가 {list(BX.PHASE_ORDER)} 순서의 목록이 아님: {phs!r:.200}"
            )
        elif any(any(k not in x for k in ORDER_PHASE_KEYS) for x in phs):
            probs.append(
                f"trace.data_order: phases 항목에 키가 빠짐(필요 {list(ORDER_PHASE_KEYS)})"
            )
        elif rows and sum(x["steps"] for x in phs) != rows[-1]["step"]:
            probs.append(
                f"trace.data_order: phases 걸음 합 {sum(x['steps'] for x in phs)} ≠ trace 마지막 step {rows[-1]['step']}"
            )
    elif "phases" in do:
        probs.append("trace.data_order: 구간 없는 binidx 인데 phases 칸이 있음")
    return probs


def order_phases(asm: dict[str, Any], steps_run: int, per_step: int) -> list[dict[str, Any]]:
    """data_order.json phases — 구간마다 이 run 이 실제로 돈 걸음·시퀀스(limit 이면 앞부분만), 구간 첫 걸음 번호, 구간 첫 조각 sha256."""
    out = []
    for ph in asm["phases"]:
        steps = max(0, min(ph["steps"], steps_run - ph["first_step"] + 1))
        out.append(
            {
                "name": ph["name"],
                "sequences": steps * per_step,
                "first_step": ph["first_step"],
                "steps": steps,
                "first_sha256": ph["first_sha256"],
                # 닫힌 책 순서 규칙만(§15.33 — 구간 전체에서 옮긴 문답 문서 수). 옛 규칙은 칸 없음(판 3 바이트)
                **({"moved": ph["moved"]} if "moved" in ph else {}),
            }
        )
    return out


def closed_book_used(
    asm: dict[str, Any], steps_run: int, per_step: int, seq_len: int
) -> dict[str, int]:
    """구간마다 이 run 이 학습한 원 열 토큰(걸음 1…steps_run 이 덮은 앞부분 — measure cpt.closed_book_order 의 셈 대상, §38.3 ⑧)."""
    out = {}
    for ph, row in zip(asm["phases"], order_phases(asm, steps_run, per_step), strict=True):
        out[ph["name"]] = BX.covered(ph["cover_end"], row["steps"] * per_step, seq_len)
    return out


def closed_book_gate(asm: dict[str, Any], steps_run: int, per_step: int, seq_len: int) -> Any:
    """학습 전 검사 data.closed_book_after_source(cpt.md §15.33 — 순서를 정하는 즉시, GPU 첫 걸음 전) + measure cpt.closed_book_order.
    닫힌 책이 아니면 None(measure null — 해당 없음). 먼저 나온 문답이 있으면 도구 결함 postcheck_failed 로 멈춤(학습 전)."""
    info = asm.get("closed_book")
    if not info:
        return None
    n, first = BX.closed_book_before_source(info["entries"])
    if n:
        raise Fail(
            "postcheck_failed",
            f"data.closed_book_after_source: 정한 학습 순서에서 자기 첫 원문보다 앞에 놓인 문답 문서 {n} 개"
            f"(첫째 원 문서 {info['docs'][int(first)] if first is not None else '?'}) — 순서 규칙 결함, 학습하지 않음",
            item="data.closed_book_after_source",
        )
    return BX.closed_book_measure(
        info, info["lengths"], closed_book_used(asm, steps_run, per_step, seq_len)
    )


def order_recompute_problems(
    art: Path,
    train_dir: Path,
    seed: int,
    seq_len: int,
    per_step: int | None = None,
    prefix: list[int] | None = None,
) -> list[str]:
    """cpt.order_recompute — binidx 에서 순서를 다시 계산해 order_sha256·first_sha256 이 같음(구간 있는 binidx 는 phases 까지 — §15.3).
    prefix = 시퀀스 첫 BOS 로 붙인 접두(학습 때와 같은 짜기로 다시 셈 — §15.5)."""
    do = _json(art / "data_order.json")
    if BX.is_phased(_json(train_dir / "blend.json")):
        assert per_step is not None
        # 학습 열을 쓰지 않고 기록값만 다시 셈(구현 회차 C3 — 토큰 전부를 메모리에 올리지 않음)
        asm = BX.assemble_phased_file(train_dir, seed, seq_len, per_step, prefix=prefix, path=None)
        probs = []
        if asm["order_sha256"] != do.get("order_sha256"):
            probs.append(
                "cpt.order_recompute: binidx 에서 구간별로 다시 계산한 order_sha256 이 data_order.json 과 다름"
            )
        if asm["first_sha256"] != do.get("first_sha256"):
            probs.append("cpt.order_recompute: 첫 조각 first_sha256 이 다시 계산한 값과 다름")
        # 닫힌 책 binidx 면 sha256-doc-phase-after-1(§15.33), 아니면 sha256-doc-phase-1
        rule = BX.order_rule_of(_json(train_dir / "blend.json"))
        if do.get("order_rule") != rule or do.get("seed") != seed:
            probs.append(f"cpt.order_recompute: order_rule·seed 가 {rule}·{seed} 가 아님")
        want = order_phases(asm, int(do.get("sequences", 0)) // per_step, per_step)
        if do.get("phases") != want:
            probs.append(
                f"cpt.order_recompute: phases {do.get('phases')!r:.300} ≠ 다시 계산한 {want!r:.300}"
            )
        return probs
    asm = BX.assemble(train_dir, seed, seq_len, prefix=prefix)
    probs = []
    if asm["order_sha256"] != do.get("order_sha256"):
        probs.append(
            "cpt.order_recompute: binidx 에서 다시 계산한 order_sha256 이 data_order.json 과 다름"
        )
    if asm["first_sha256"] != do.get("first_sha256"):
        probs.append("cpt.order_recompute: 첫 조각 first_sha256 이 다시 계산한 값과 다름")
    if do.get("order_rule") != BX.ORDER_RULE or do.get("seed") != seed:
        probs.append(f"cpt.order_recompute: order_rule·seed 가 {BX.ORDER_RULE}·{seed} 가 아님")
    return probs


def _cb_used_from_lengths(
    lengths: dict[str, list[int]], seq_len: int, per_step: int, prefix: list[int], steps_run: int
) -> tuple[dict[str, int], dict[str, int]]:
    """규칙 순서의 문서 길이만으로 구간별 (학습한 원 열 토큰, 돈 걸음) — 학습 열을 짓지 않는 사후 재셈(§15.3 ① 구간마다 걸음 단위로 자름)."""
    used: dict[str, int] = {}
    steps_of: dict[str, int] = {}
    first = 1
    for ph in BX.PHASE_ORDER:
        lens = lengths[ph]
        if prefix:
            seqs = BX.pack_layout(lens, seq_len, len(prefix))
            cover_end: list[int] | None = [take + n for _pos, take, n, _ins in seqs]
            n_seq = len(seqs)
        else:
            cover_end, n_seq = None, sum(lens) // seq_len
        avail = n_seq // per_step
        steps = max(0, min(avail, steps_run - first + 1))
        used[ph] = BX.covered(cover_end, steps * per_step, seq_len)  # type: ignore[arg-type]
        steps_of[ph] = steps
        first += avail
    return used, steps_of


def closed_book_recount_problems(
    art: Path,
    train_dir: Path,
    seed: int,
    seq_len: int,
    per_step: int,
    prefix: list[int] | None,
    steps_run: int | None = None,
) -> list[str]:
    """사후 검사 data.closed_book_after_source(cpt.md §15.33 · mix.md §38.3 ⑦⑧) — 입력 binidx 의 docs.jsonl.zst·`.idx` 길이와
    산출의 data_order.json(trace) 또는 measure cpt.preflight.steps.run(report)만 읽어 다시 셈: 규칙 순서의 order_sha256 이 같고,
    먼저 나온 문답 문서 0, 구간별 옮긴 수(data_order phases[].moved), measure cpt.closed_book_order 가 다시 센 값과 같음.
    닫힌 책 표지 없는 binidx 면 measure 가 null 이어야 함(해당 없음)."""
    name = "data.closed_book_after_source"
    try:
        meas = _json(art / M.MEASURES_NAME)
    except (OSError, ValueError) as e:
        return [f"{name}: measures.json 을 읽지 못함 — {e}"]
    got = meas.get("cpt.closed_book_order")
    try:
        info = BX.closed_book_layout(train_dir, seed)
    except (OSError, ValueError) as e:
        return [f"{name}: 입력 binidx 의 닫힌 책 재료를 읽지 못함 — {e}"]
    if info is None:
        return (
            []
            if got is None
            else [
                f"{name}: 닫힌 책 표지 없는 binidx 인데 measure cpt.closed_book_order 가 {got!r:.120}"
            ]
        )
    probs = []
    do = None
    if (art / "data_order.json").is_file():
        do = _json(art / "data_order.json")
        steps_run = int(do.get("sequences", 0)) // per_step
        ds_names = [ds["name"] for ds in BX.all_datasets(_json(train_dir / "blend.json"))]
        keys = [
            f"{ph}:{ds_names[e[1]]}:{e[2]}" for ph in BX.PHASE_ORDER for e in info["entries"][ph]
        ]
        if hashlib.sha256("\n".join(keys).encode("utf-8")).hexdigest() != do.get("order_sha256"):
            probs.append(
                f"{name}: docs 줄에서 다시 세운 규칙 순서의 order_sha256 이 data_order.json 과 다름"
            )
        if do.get("order_rule") != BX.ORDER_RULE_AFTER:
            probs.append(
                f"{name}: data_order.json order_rule {do.get('order_rule')!r} ≠ {BX.ORDER_RULE_AFTER}"
            )
        mv = {x.get("name"): x.get("moved") for x in do.get("phases") or [] if isinstance(x, dict)}
        if mv != info["moved"]:
            probs.append(f"{name}: data_order.json phases[].moved {mv} ≠ 다시 센 {info['moved']}")
    if steps_run is None:
        return [*probs, f"{name}: 이 산출이 돈 걸음 수를 모름"]
    n, first = BX.closed_book_before_source(info["entries"])
    if n:
        probs.append(
            f"{name}: 자기 첫 원문보다 앞에 놓인 문답 문서 {n} 개(첫째 원 문서 {info['docs'][int(first or 0)]})"
        )
    used, _steps = _cb_used_from_lengths(
        info["lengths"], seq_len, per_step, prefix or [], steps_run
    )
    want = BX.closed_book_measure(info, info["lengths"], used)
    if got != want:
        probs.append(f"{name}: measure cpt.closed_book_order {got!r:.300} ≠ 다시 센 {want!r:.300}")
    return probs


def ledger_closure_problems(art: Path) -> list[str]:
    """cpt.ledger_closure — 토큰 장부 in = out + Σ dropped(cpt.md §6, D2-0191 ③), 사유는 닫힌 목록 {beyond_budget, tail, doc_boundary_labels(§15.5)}."""
    try:
        led = _json(art / M.MEASURES_NAME).get("cpt.ledger")
    except (OSError, ValueError) as e:
        return [f"cpt.ledger_closure: measures.json 을 읽지 못함 — {e}"]
    if not isinstance(led, dict) or not isinstance(led.get("dropped"), dict):
        return [f"cpt.ledger_closure: cpt.ledger 꼴이 아님: {led!r}"]
    if set(led["dropped"]) - set(LEDGER_REASONS):
        return [
            f"cpt.ledger_closure: 닫힌 목록 밖 사유 {sorted(set(led['dropped']) - set(LEDGER_REASONS))}"
        ]
    if led.get("in") != led.get("out", 0) + sum(led["dropped"].values()):
        return [
            f"cpt.ledger_closure: in {led.get('in')} ≠ out {led.get('out')} + Σ dropped {sum(led['dropped'].values())}"
        ]
    return []


def trace_matches_problems(final: Path, trace: Path) -> list[str]:
    """cpt.trace_matches — checkpoint.json 의 step·tokens_seen = trace 마지막 줄의 step·tokens."""
    meta = _json(final / "checkpoint.json")
    rows = [
        json.loads(x)
        for x in (trace / "trace.jsonl").read_text(encoding="utf-8").splitlines()
        if x.strip()
    ]
    last = rows[-1] if rows else {}
    if (meta.get("step"), meta.get("tokens_seen")) != (last.get("step"), last.get("tokens")):
        return [
            f"cpt.trace_matches: checkpoint.json (step {meta.get('step')}, tokens_seen {meta.get('tokens_seen')}) ≠ "
            f"trace 마지막 줄 (step {last.get('step')}, tokens {last.get('tokens')})"
        ]
    return []


def _trace_rows(trace: Path) -> list[dict[str, Any]]:
    return [
        json.loads(x)
        for x in (trace / "trace.jsonl").read_text(encoding="utf-8").splitlines()
        if x.strip()
    ]


def recompute_schedule(p: TrainParams, train_dir: Path) -> SC.SchedulePlan:
    """파라미터와 학습 자료(.idx 만)에서 일정을 다시 세움 — precheck 와 같은 함수(build_schedule)를 쓰되 걸음 수는 색인에서 다시 셈.
    시퀀스 첫 BOS 접두를 붙이는 run 은 문서 길이·순서로 짠 시퀀스 수에서(§15.5)."""
    per = p.schedule.micro_batch * p.schedule.grad_accum
    pfx = seq_prefix_of(p, BX.bos_prefix(_json(train_dir / "blend.json")))
    lay = phase_layout(train_dir, p.schedule.seq_len, per, seed=p.schedule.seed, prefix=pfx)
    if lay["phased"]:
        total, _run, _ = phased_steps(p, lay["steps_available"], None)
        return build_schedule(p, steps_total=total, anneal_start=lay["anneal_start"])
    s = p.schedule
    assert s.budget_tokens is not None
    n_seq = (
        lay["tokens"] // s.seq_len
        if not pfx
        else BX.unphased_seq_count(train_dir, s.seed, s.seq_len, pfx)
    )
    total, _run, _ = plan_steps(
        s.budget_tokens, s.seq_len, s.micro_batch, s.grad_accum, n_seq, None
    )
    return build_schedule(p, steps_total=total, anneal_start=None)


def schedule_recompute_problems(
    final: Path, trace: Path, p: TrainParams, train_dir: Path
) -> list[str]:
    """cpt.schedule_recompute(cpt.md §15.13) — trace 의 걸음별 lr = §15.4 식으로 다시 계산한 값, 그리고 꼴마다의 불변식
    (warmup_stable: 예열 뒤 정점에서 내려가지 않음 · wsd: A 전까지 정점 아래로 안 내려감·T 에서 바닥), 산출 checkpoint.json schedule 칸 = 다시 센 기록
    (판 2 경로는 칸 없음)."""
    try:
        sched = recompute_schedule(p, train_dir)
        rows = _trace_rows(trace)
        # final·merged = checkpoint.json, state(stable) = state.json 의 schedule 칸
        meta = (
            _json(final / "checkpoint.json")
            if (final / "checkpoint.json").is_file()
            else _json(final / "state.json")
        )
    except (OSError, ValueError, KeyError, AssertionError) as e:
        return [f"cpt.schedule_recompute: 일정을 다시 세우지 못함 — {type(e).__name__}: {e}"]
    probs: list[str] = []
    bad = [
        (r["step"], r["lr"], sched.lr(r["step"]))
        for r in rows
        if not math.isclose(r["lr"], sched.lr(r["step"]), rel_tol=1e-12, abs_tol=1e-18)
    ]
    if bad:
        st, got, want = bad[0]
        probs.append(
            f"cpt.schedule_recompute: trace lr 가 §15.4 식({sched.decay}, T {sched.total}, W {sched.warmup}, A {sched.anneal_start})과 다른 걸음 {len(bad)}개 — 첫째 걸음 {st}: {got!r} ≠ {want!r}"
        )
    lrs = [r["lr"] for r in rows]
    peak = sched.lr_peak
    if sched.decay == "warmup_stable":
        after = lrs[sched.warmup :]
        if any(b < a for a, b in zip(lrs, lrs[1:], strict=False)) or any(x != peak for x in after):
            probs.append(
                "cpt.schedule_recompute: warmup_stable 인데 학습률이 내려감(감쇠 없음이어야 — 예열 뒤 정점 그대로)"
            )
    elif sched.decay == "wsd":
        a = sched.anneal_start or 0
        if any(x != peak for x in lrs[sched.warmup : a - 1]):
            probs.append(
                f"cpt.schedule_recompute: wsd 일정 유지 구간(걸음 {sched.warmup + 1}…{a - 1})에 정점이 아닌 학습률이 있음"
            )
        if (
            len(lrs) == sched.total
            and sched.lr_floor is not None
            and not math.isclose(lrs[-1], sched.lr_floor, rel_tol=1e-12, abs_tol=1e-18)
        ):
            probs.append(
                f"cpt.schedule_recompute: wsd 마지막 걸음 학습률 {lrs[-1]!r} ≠ 바닥 {sched.lr_floor!r}"
            )
    blend = _json(train_dir / "blend.json")
    legacy = is_legacy(p, BX.is_phased(blend), BX.bos_prefix(blend))
    if legacy:
        if "schedule" in meta:
            probs.append(
                "cpt.schedule_recompute: 판 2 경로인데 checkpoint.json 에 schedule 칸이 있음(판 2 산출 바이트가 바뀜)"
            )
    elif rows:
        # 기록은 그 산출의 걸음에서(final·state = trace 마지막 걸음 — cpt.trace_matches·cpt.state_shape 가 따로 봄, merged = 마지막 병합 지점)
        st = meta.get("step") if isinstance(meta.get("step"), int) else rows[-1]["step"]
        tk = (
            meta.get("tokens_seen")
            if isinstance(meta.get("tokens_seen"), int)
            else rows[-1]["tokens"]
        )
        want = sched.record(st, tk)
        if meta.get("schedule") != want:
            probs.append(
                f"cpt.schedule_recompute: checkpoint.json schedule {meta.get('schedule')!r} ≠ 다시 센 {want!r}"
            )
    return probs


def covered_trained(
    asm: dict[str, Any], steps_run: int, per_step: int, seq_len: int, phased: bool
) -> int:
    """이번에 학습한 시퀀스가 덮은 원 열(binidx 토큰) 수 — 접두를 붙이지 않았으면 걸음 × 걸음 토큰과 같음(판 1 장부의 out 그대로)."""
    if not phased:
        return BX.covered(asm.get("cover_end"), steps_run * per_step, seq_len)
    total = 0
    for ph in asm["phases"]:
        steps = max(0, min(ph["steps"], steps_run - ph["first_step"] + 1))
        total += BX.covered(ph.get("cover_end"), steps * per_step, seq_len)
    return total


def deferred_anneal_tokens(
    asm: dict[str, Any], steps_total: int, per_step: int, seq_len: int
) -> int:
    """stable 장부의 deferred_anneal(§15.22 ③) — 일정 전체 T 안 감쇠 구간 걸음 A…T 가 덮는 원 열 토큰(이은 pretrain 이 학습할 몫). 구간 없으면 0."""
    total = 0
    for ph in asm.get("phases") or []:
        if ph["name"] != "anneal":
            continue
        steps = max(0, min(ph["steps"], steps_total - ph["first_step"] + 1))
        total += BX.covered(ph.get("cover_end"), steps * per_step, seq_len)
    return total


def run_steps(step_seconds: list[float] | None, first: int, last: int) -> list[float]:
    """이번 실행이 잰 걸음 first…last 의 시간 = 엔진이 돌려준 목록의 끝 (last − first + 1) 개(구현 회차 C6).
    공용 엔진 tr-5 의 재개는 이어 받는 run(이은 pretrain · 점검 2~4 회)에 앞 run 의 걸음 시간을 싣지 않아 목록이 이번 run 첫 걸음부터이고,
    옛 cpt 엔진은 걸음 1 부터였음 — 어느 쪽이든 끝은 같은 걸음이라 끝에서 잼(같은 run 이 끊겼다 이을 때 기록이 없으면 짧은 목록 그대로)."""
    xs = list(step_seconds or [])
    m = last - first + 1
    return xs[-m:] if m > 0 else []


def throughput_of(step_seconds: list[float] | None, step_tokens: int) -> dict[str, Any]:
    """measure cpt.throughput(cpt.md §15.13 — 학습 경로 걸음 시간의 중앙값, v1 의 누적 토큰 ÷ 단계 시간 1.42배 과대를 버림).
    첫 걸음은 적재·컴파일 몫이 섞여 둘째 걸음부터. 걸음이 하나뿐이면 그 걸음. MFU 는 장비 최대치(gpu_peak_tflops — preflight 파라미터, 회차 C4)가 없어 null."""
    xs = list(step_seconds or [])
    body = xs[1:] if len(xs) > 1 else xs
    if not body:
        return {
            "step_seconds_median": None,
            "tokens_per_s": None,
            "mfu": None,
            "mfu_below_report": None,
            "steps_measured": 0,
            "why_null": "걸음 시간이 없음",
        }
    srt = sorted(body)
    n = len(srt)
    med = srt[n // 2] if n % 2 else (srt[n // 2 - 1] + srt[n // 2]) / 2
    return {
        "step_seconds_median": round(med, 6),
        "tokens_per_s": round(step_tokens / med, 3) if med > 0 else None,
        "mfu": None,
        "mfu_below_report": None,
        "steps_measured": n,
        "why_null": "mfu 는 장비 최대 연산량(preflight 의 gpu_peak_tflops)이 있어야 셈 — 학습 명령은 받지 않음",
    }


def loss_path_of(p: TrainParams) -> dict[str, Any]:
    """measure cpt.loss_path — 손실을 어느 경로로 셈했는지(판 2·C1 = transformers 평균 손실, 판 3 손잡이를 켜면 표지 합 ÷ 걸음 유효 표지 수)."""
    v3 = p.doc_mask or p.fused_loss
    return {
        "mode": "label_sum_over_step" if v3 else "hf_mean",
        "fused_loss": p.fused_loss,
        "fused_chunk_tokens": FUSED_LOSS_CHUNK_TOKENS if p.fused_loss else None,
        "doc_mask": p.doc_mask,
        "activation_checkpointing": p.activation_checkpointing,
    }


def doc_mask_recount_problems(final: Path, p: TrainParams, train_dir: Path) -> list[str]:
    """cpt.doc_mask_recount(판 3 C2 — 경계 마스크 수지): 학습한 시퀀스 안의 문서 경계 수를 색인(.idx 길이·docs 순서)만으로 다시 세어
    measure cpt.doc_mask 와 대조. 마스킹 켬이면 뺀 표지 수 = 다시 센 경계 수 = 엔진이 실제로 뺀 수 = 장부 dropped.doc_boundary_labels."""
    try:
        meas = _json(final / M.MEASURES_NAME)
        blend = _json(train_dir / "blend.json")
    except (OSError, ValueError) as e:
        return [f"cpt.doc_mask_recount: measures·blend.json 을 읽지 못함 — {e}"]
    dm = meas.get("cpt.doc_mask")
    led = (meas.get("cpt.ledger") or {}).get("dropped") or {}
    if not isinstance(dm, dict):
        return [f"cpt.doc_mask_recount: measure cpt.doc_mask 꼴이 아님: {dm!r:.200}"]
    s = p.schedule
    per = s.micro_batch * s.grad_accum
    pfx = seq_prefix_of(p, BX.bos_prefix(blend))
    try:
        starts = BX.index_doc_starts(
            train_dir, s.seed, s.seq_len, per if BX.is_phased(blend) else None, pfx
        )
    except (OSError, ValueError, KeyError) as e:
        return [f"cpt.doc_mask_recount: 색인에서 문서 머리를 다시 세지 못함 — {e}"]
    n_tok = int(meas.get("cpt.tokens_seen") or 0)
    want = BX.boundary_labels(starts, n_tok, s.seq_len)
    probs = []
    if dm.get("boundaries_in_trained") != want:
        probs.append(
            f"cpt.doc_mask_recount: 학습한 시퀀스 안 문서 경계 {dm.get('boundaries_in_trained')!r} ≠ 색인에서 다시 센 {want}"
        )
    if dm.get("enabled") is not p.doc_mask:
        probs.append(
            f"cpt.doc_mask_recount: enabled {dm.get('enabled')!r} ≠ 파라미터 doc_mask {p.doc_mask}"
        )
    if p.doc_mask:
        got = (
            dm.get("labels_dropped"),
            dm.get("engine_labels_dropped"),
            led.get("doc_boundary_labels"),
        )
        if got != (want, want, want):
            probs.append(
                f"cpt.doc_mask_recount: 뺀 표지 수(measure·엔진·장부) {got} ≠ 다시 센 경계 {want}"
            )
    elif "doc_boundary_labels" in led or dm.get("labels_dropped") not in (0, None):
        probs.append("cpt.doc_mask_recount: 마스킹 끔인데 뺀 표지가 있음")
    if dm.get("seq_start_bos") != seq_start_bos_effective(p, BX.bos_prefix(blend)):
        probs.append(
            f"cpt.doc_mask_recount: seq_start_bos 기록 {dm.get('seq_start_bos')!r} ≠ 실제 동작 {seq_start_bos_effective(p, BX.bos_prefix(blend))!r}"
        )
    return probs


#: init 의 checkpoint.json 에서 cpt 산출 checkpoint.json 으로 값 그대로 이어 싣는 칸(ckpt.md §12.1·D2-0419). source·text_body·roundtrip 은 반입 때의 출처·측정이라 학습한 가중치에는 낡은 주장이 되어 잇지 않음(init.from_content_id 가 계보)
INHERITED_KEYS = ("declaration", "bos")


def inherited_of(init_meta: dict[str, Any]) -> dict[str, Any]:
    """init checkpoint.json 에서 산출 checkpoint.json 으로 이어 싣는 칸(init 에 없는 칸은 만들지 않음)."""
    return {k: init_meta[k] for k in INHERITED_KEYS if k in init_meta}


def inherited_problems(final: Path, init_dir: Path) -> list[str]:
    """cpt.declaration_inherited — cpt 산출 checkpoint.json 의 declaration·bos 가 init 의 값과 같음(init 에 없으면 산출에도 없음)."""
    try:
        got, want = _json(final / "checkpoint.json"), _json(init_dir / "checkpoint.json")
    except (OSError, ValueError) as e:
        return [f"cpt.declaration_inherited: checkpoint.json 을 읽지 못함 — {e}"]
    probs = []
    for k in INHERITED_KEYS:
        if got.get(k, "(없음)") != want.get(k, "(없음)"):
            probs.append(
                f"cpt.declaration_inherited: {k} 가 init 과 다름 — 산출 {got.get(k, '(없음)')!r} ≠ init {want.get(k, '(없음)')!r}"
            )
    return probs


def params_of_artifact(art: Path, body: dict[str, Any]) -> dict[str, Any]:
    """단독 재검사의 파라미터 원본 = resolved_config 본문 params + `logs/run_context.json` 의 params_ignored(cache_ignore 값 — 본문에 없는 이름만).
    cache_ignore 인 필수 파라미터(장비 선언 — 회차 R-M1)는 본문에 없어 본문만으로는 모델 검사를 통과하지 못함. 실행 문맥이 없으면 본문 그대로."""
    raw = dict(body["params"])
    try:
        ctx = json.loads((art / M.LOGS_DIR / M.RUN_CONTEXT_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        ctx = {}
    for k, v in (ctx.get("params_ignored") or {}).items():
        if k in CACHE_IGNORE and k not in raw:
            raw[k] = v
    return raw


def _sibling(art: Path, role: str) -> Path | None:
    """단독 재검사: 같은 parents·같은 params·같은 명령으로 만든 다른 역할의 산출물(같은 실행의 짝)."""
    out = art.parents[2]
    mf = M.read_manifest(art) or {}
    body = M.read_resolved_config(art / M.RESOLVED_CONFIG_NAME)["body"]
    for mp in sorted(out.glob(f"{TOOL}/*/*/{M.MANIFEST_NAME}")):
        m = M.read_manifest(mp.parent) or {}
        if m.get("parents") != mf.get("parents") or m.get("type") != ROLES[role]:
            continue
        b = M.read_resolved_config(mp.parent / M.RESOLVED_CONFIG_NAME)["body"]
        if (
            b.get("role") == role
            and b["params"] == body["params"]
            and b.get("command", COMMAND) == body.get("command", COMMAND)
        ):
            return mp.parent
    return None


def _sibling_trace(final: Path) -> Path | None:
    """단독 재검사: 같은 parents·같은 params 로 만든 train_trace 산출물(같은 실행의 짝)."""
    return _sibling(final, "trace")


def recompute_span(
    p: TrainParams, command: str, train_dir: Path
) -> tuple[SC.SchedulePlan, SR.RunSpan]:
    """파라미터·학습 자료(.idx)에서 일정과 이번 run 의 걸음 범위를 다시 셈(precheck 와 같은 함수)."""
    sched = recompute_schedule(p, train_dir)
    s = p.schedule
    span = SR.plan_span(
        command,
        total=sched.total,
        anneal_start=sched.anneal_start,
        step_tokens=s.seq_len * s.micro_batch * s.grad_accum,
        resumed=command == "pretrain" and p.resume_from is not None,
        limit=p.limit,
    )
    return sched, span


def _point_meta_problems(
    d: Path,
    step: int,
    tokens: int,
    sched: SC.SchedulePlan,
    p: TrainParams,
    manifest_line: str | None,
    label: str,
) -> list[str]:
    """지점 checkpoint.json 의 걸음·토큰·init 이음·일정 기록이 다시 센 계획과 같은지(경계 검사·끝 토큰은 타입 검사 series_listed_problems)."""
    probs: list[str] = []
    try:
        meta = _json(d / "checkpoint.json")
    except (OSError, ValueError) as e:
        return [*probs, f"{label}: checkpoint.json 을 읽지 못함 — {e}"]
    if (meta.get("step"), meta.get("tokens_seen")) != (step, tokens):
        probs.append(
            f"{label}: checkpoint.json (step {meta.get('step')}, tokens_seen {meta.get('tokens_seen')}) ≠ 계획 ({step}, {tokens})"
        )
    init = meta.get("init") or {}
    if init.get("mode") != "continued" or init.get("from_content_id") != p.init.content_id:
        probs.append(f"{label}: init 이 {{mode: continued, from_content_id: init}} 가 아님: {init}")
    want = sched.record(step, tokens)
    if meta.get("schedule") != want:
        probs.append(
            f"{label}: checkpoint.json schedule {meta.get('schedule')!r} ≠ 다시 센 {want!r}"
        )
    return probs


def points_listed_problems(
    art: Path,
    p: TrainParams,
    command: str,
    train_dir: Path,
    init_dir: Path | None,
    manifest_line: str | None,
) -> list[str]:
    """cpt.points_listed(cpt.md §15.13·§15.22 ①) — series.json 지점 목록(까닭 why 포함) = 다시 센 계획(stable 은 A − 1 끝 포함, 이은 pretrain 은 A 뒤만)이고
    points/ 아래 디렉터리가 정확히 그 지점들이며, 지점마다 checkpoint.json 의 걸음·토큰·init 이음·일정 기록이 계획과 같음
    (파일만으로 서는 꼴·경계 검사·끝 토큰은 타입 검사 series.listed·checkpoint.*)."""
    try:
        sched, span = recompute_span(p, command, train_dir)
        series = _json(art / "series.json")
    except (OSError, ValueError, KeyError, AssertionError) as e:
        return [f"cpt.points_listed: 계획을 다시 세우지 못함 — {type(e).__name__}: {e}"]
    if p.checkpoints is None:
        return ["cpt.points_listed: 파라미터에 checkpoints 가 없음"]
    steps = SR.point_steps(
        span,
        p.checkpoints.eval_points_tokens,
        p.checkpoints.eval_every_tokens_after,
        p.merge_k if command == "pretrain" else None,
    )
    members = SR.merge_members(span, p.merge_k)["member_steps"] if command == "pretrain" else []
    whys = SR.point_whys(
        span,
        p.checkpoints.eval_points_tokens,
        p.checkpoints.eval_every_tokens_after,
        p.merge_k if command == "pretrain" else None,
        members,
    )
    want = [
        {
            "tokens_seen": st * span.step_tokens,
            "step": st,
            "phase": sched.phase_at(st),
            "merged_member": st in members,
            "why": whys[st],
        }
        for st in steps
    ]
    probs = []
    if series.get("points") != want or series.get("step_tokens") != span.step_tokens:
        probs.append(
            f"cpt.points_listed: series.json {series.get('points')!r:.300} ≠ 다시 센 계획 {want!r:.300}"
        )
    have = sorted(x.name for x in (art / "points").iterdir()) if (art / "points").is_dir() else []
    if have != sorted(str(w["tokens_seen"]) for w in want):
        probs.append(
            f"cpt.points_listed: points/ 아래 {have} ≠ 계획 지점 {[w['tokens_seen'] for w in want]}"
        )
        return probs
    for w in want:
        d = art / "points" / str(w["tokens_seen"])
        probs += _point_meta_problems(
            d,
            w["step"],
            w["tokens_seen"],
            sched,
            p,
            manifest_line,
            f"cpt.points_listed[{w['tokens_seen']}]",
        )
    return probs


#: series.json 지점 칸(types.toml checkpoint_series) · 닫힌 값
SERIES_POINT_KEYS = ("tokens_seen", "step", "phase", "merged_member", "why")
SERIES_PHASES = ("warmup", "stable", "anneal")


def series_listed_problems(
    art: Path, manifest_line: str | None, init_dir: Path | None
) -> list[str]:
    """타입 검사(types.toml checkpoint_series — 파일만으로 서는 것): series.listed · 지점마다 checkpoint.files_present·meta_shape·tokenizer_line_matches ·
    요구 checkpoint.eos_preserved(지점 끝 토큰 ⊇ 이어 학습한 앞 체크포인트 = 입력 init 의 목록 — init 을 못 찾으면 실패)."""
    from .merge import eos_problems  # noqa: PLC0415

    try:
        series = _json(art / "series.json")
    except (OSError, ValueError) as e:
        return [f"series.listed: series.json 을 읽지 못함 — {e}"]
    probs: list[str] = []
    if not isinstance(series, dict) or sorted(series) != ["points", "step_tokens"]:
        got = sorted(series) if isinstance(series, dict) else series
        return [f"series.listed: series.json 키 {got!r} ≠ ['points', 'step_tokens']"]
    st, pts = series["step_tokens"], series["points"]
    if not (isinstance(st, int) and not isinstance(st, bool) and st >= 1):
        return [f"series.listed: step_tokens {st!r} 가 1 이상 정수가 아님"]
    if not isinstance(pts, list) or not pts:
        return ["series.listed: points 가 비었거나 목록이 아님"]
    prev = 0
    for i, r in enumerate(pts):
        lab = f"series.listed: points[{i}]"
        if not isinstance(r, dict) or sorted(r) != sorted(SERIES_POINT_KEYS):
            got = sorted(r) if isinstance(r, dict) else r
            probs.append(f"{lab} 키 {got!r} ≠ {sorted(SERIES_POINT_KEYS)}")
            continue
        step = r["step"]
        if not (isinstance(step, int) and not isinstance(step, bool) and step > prev):
            probs.append(
                f"{lab} step {step!r} 가 앞 지점 {prev} 보다 큰 정수가 아님(걸음 오름차순·중복 없음)"
            )
        else:
            prev = step
            if r["tokens_seen"] != step * st:
                probs.append(
                    f"{lab} tokens_seen {r['tokens_seen']!r} ≠ step × step_tokens {step * st}"
                )
        if r["phase"] not in SERIES_PHASES:
            probs.append(f"{lab} phase {r['phase']!r} ∉ {SERIES_PHASES}")
        if not isinstance(r["merged_member"], bool):
            probs.append(f"{lab} merged_member 가 불리언이 아님")
        why = r["why"]
        if not (isinstance(why, list) and why and all(w in SR.POINT_WHY for w in why)):
            probs.append(f"{lab} why {why!r} 가 닫힌 값 {SR.POINT_WHY} 의 비지 않은 목록이 아님")
        elif r["merged_member"] is not ("merge" in why):
            probs.append(
                f"{lab} merged_member {r['merged_member']} 인데 why {why} — merged_member = true ⇔ why 에 merge"
            )
    if probs:
        return probs
    have = sorted(x.name for x in (art / "points").iterdir()) if (art / "points").is_dir() else []
    want = sorted(str(r["tokens_seen"]) for r in pts)
    if have != want:
        return [f"series.listed: points/ 아래 디렉터리 {have} ≠ series 의 tokens_seen {want}"]
    for r in pts:
        d = art / "points" / str(r["tokens_seen"])
        lab = f"[{r['tokens_seen']}]"
        for x in checkpoint_problems(d, manifest_line=manifest_line, native=True):
            name, rest = x.split(":", 1)
            probs.append(f"{name}{lab}:{rest}")
        try:
            meta = _json(d / "checkpoint.json")
            if (meta.get("step"), meta.get("tokens_seen")) != (r["step"], r["tokens_seen"]):
                probs.append(
                    f"series.listed{lab}: 지점 checkpoint.json (step {meta.get('step')}, tokens_seen {meta.get('tokens_seen')}) "
                    f"≠ series 행 ({r['step']}, {r['tokens_seen']})"
                )
        except (OSError, ValueError):
            pass  # checkpoint.meta_shape 가 이미 적음
        if init_dir is None:
            probs.append(
                f"checkpoint.eos_preserved{lab}: 이어 학습한 앞 체크포인트(입력 init)를 출력 루트에서 찾지 못함"
            )
        else:
            probs += [
                x.replace("checkpoint.eos_preserved:", f"checkpoint.eos_preserved{lab}:", 1)
                for x in eos_problems(d / "model", init_dir / "model")
            ]
    return probs


def state_type_problems(art: Path) -> list[str]:
    """state.shape(types.toml cpt_train_state — 파일만으로 서는 것): state.json 키 모두·phase_at_end·format 닫힌 값·num_gpus ≥ 1·params_digest 64자 16진,
    state/progress.json 의 step = state.json step·world = num_gpus, state/ 에 rng_rank*.pt 하나 이상."""
    import re  # noqa: PLC0415

    try:
        meta = _json(art / "state.json")
    except (OSError, ValueError) as e:
        return [f"state.shape: state.json 을 읽지 못함 — {e}"]
    miss = [k for k in STATE_KEYS if k not in meta]
    if miss:
        return [f"state.shape: state.json 키 없음 {miss}"]
    probs = []
    if meta["phase_at_end"] not in SERIES_PHASES:
        probs.append(f"state.shape: phase_at_end {meta['phase_at_end']!r} ∉ {SERIES_PHASES}")
    if meta["format"] not in ("torch_save", "dcp"):
        probs.append(f"state.shape: format {meta['format']!r} ∉ {{torch_save, dcp}}")
    ng = meta["num_gpus"]
    if not (isinstance(ng, int) and not isinstance(ng, bool) and ng >= 1):
        probs.append(f"state.shape: num_gpus {ng!r} 가 1 이상 정수가 아님")
    dg = meta["params_digest"]
    if not (isinstance(dg, str) and re.fullmatch(r"[0-9a-f]{64}", dg)):
        probs.append(f"state.shape: params_digest {dg!r} 가 16진 64자가 아님")
    try:
        prog = _json(art / "state" / "progress.json")
        if prog.get("step") != meta["step"] or prog.get("world") != ng:
            probs.append(
                f"state.shape: state/progress.json (step {prog.get('step')}, world {prog.get('world')}) "
                f"≠ state.json (step {meta['step']}, num_gpus {ng})"
            )
    except (OSError, ValueError) as e:
        probs.append(f"state.shape: state/progress.json 을 읽지 못함 — {e}")
    if not any((art / "state").glob("rng_rank*.pt")):
        probs.append("state.shape: state/ 에 난수 상태(rng_rank*.pt)가 없음")
    return probs


def merge_recompute_problems(
    art: Path, p: TrainParams, command: str, train_dir: Path, points_dir: Path | None
) -> list[str]:
    """cpt.merge_recompute(cpt.md §15.13) — 병합 지점 목록(감쇠 구간 같은 간격 k 지점)과 평균 식을 다시 셈: checkpoint.json merge.member_steps =
    다시 센 지점 · measure cpt.merge 와 같음 · 이름순 첫 텐서를 짝 points 산출의 지점 가중치로 다시 평균해 바이트 같음(비용 때문에 텐서 하나)."""
    from . import merge as MG  # noqa: PLC0415

    try:
        _sched, span = recompute_span(p, command, train_dir)
        meta = _json(art / "checkpoint.json")
        meas = _json(art / M.MEASURES_NAME).get("cpt.merge") or {}
    except (OSError, ValueError, KeyError, AssertionError) as e:
        return [f"cpt.merge_recompute: 계획을 다시 세우지 못함 — {type(e).__name__}: {e}"]
    plan = SR.merge_members(span, p.merge_k)
    got = (meta.get("merge") or {}).get("member_steps")
    probs = []
    if got != plan["member_steps"] or meas.get("member_steps") != plan["member_steps"]:
        probs.append(
            f"cpt.merge_recompute: 병합 지점 checkpoint.json {got} · measure {meas.get('member_steps')} ≠ 다시 센 {plan['member_steps']}"
            f"(감쇠 구간 A {span.anneal_start}…T {span.total}, k {p.merge_k})"
        )
    last = max(plan["member_steps"])
    if (meta.get("step"), meta.get("tokens_seen")) != (last, last * span.step_tokens):
        probs.append(
            f"cpt.merge_recompute: checkpoint.json step·tokens_seen ≠ 마지막 병합 지점 ({last}, {last * span.step_tokens})"
        )
    if points_dir is None:
        return [*probs, "cpt.merge_recompute: 짝 points 산출물을 찾지 못함(평균을 다시 셀 재료)"]
    members = [
        points_dir / "points" / str(st * span.step_tokens) / "model" for st in plan["member_steps"]
    ]
    miss = [m for m in members if not m.is_dir()]
    if miss:
        return [
            *probs,
            f"cpt.merge_recompute: 짝 points 에 병합 지점이 없음 {[m.parent.name for m in miss]}",
        ]
    names: list[str | None] = [None]
    if (
        p.lora is not None
    ):  # LoRA — 대상 층 텐서 하나 더(이름순 첫 대상 — 병합 가중치끼리의 평균인지, cpt.md §15.24 ⑤)
        from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

        tgt = sorted(LR.target_shapes(LR.safetensors_shapes(art / "model"), p.lora.targets))
        names.append(tgt[0] + ".weight" if tgt else None)
    for nm in names:
        try:
            bad = MG.recompute_first(art / "model", members, nm)
        except (OSError, ValueError, KeyError) as e:
            bad = f"다시 셈 실패 — {type(e).__name__}: {e}"
        if bad:
            probs.append(f"cpt.merge_recompute: {bad}")
    return probs


STATE_KEYS = (
    "step",
    "tokens_seen",
    "phase_at_end",
    "schedule",
    "num_gpus",
    "binidx",
    "init",
    "params_digest",
    "format",
)


def state_shape_problems(art: Path, p: TrainParams, command: str, train_dir: Path) -> list[str]:
    """cpt.state_shape(cpt.md §15.13) — state.json 의 키가 모두 있고 step = 이번 run 마지막 걸음(전체 run 이면 A − 1)·phase_at_end = 그 걸음의
    일정 마디(전체 run 이면 stable)·tokens_seen·schedule 기록·params_digest(이어 학습 대조 열쇠)·입력 content_id·장 수가 다시 센 값과 같고,
    state/progress.json 이 같은 걸음의 다 쓴 상태이며 그 trace 줄이 1…step."""
    try:
        sched, span = recompute_span(p, command, train_dir)
        meta = _json(art / "state.json")
    except (OSError, ValueError, KeyError, AssertionError) as e:
        return [f"cpt.state_shape: 다시 세우지 못함 — {type(e).__name__}: {e}"]
    miss = [k for k in STATE_KEYS if k not in meta]
    if miss:
        return [f"cpt.state_shape: state.json 키 없음 {miss}"]
    step = span.last
    want = {
        "step": step,
        "tokens_seen": step * span.step_tokens,
        "phase_at_end": sched.phase_at(step),
        "schedule": sched.record(step, step * span.step_tokens),
        "num_gpus": p.num_gpus,
        "binidx": p.train.content_id,
        "init": p.init.content_id,
        "params_digest": SR.resume_digest(params_for_identity(p)),
        # LoRA 상태(cpt.md §15.24 ⑤) — 전체 학습 상태에는 두 칸이 없음(없으면 full)
        "training_method": p.training_method if p.lora is not None else None,
        "lora": p.lora.model_dump(mode="json") if p.lora is not None else None,
    }
    probs = [
        f"cpt.state_shape: state.json {k} = {meta.get(k)!r} ≠ 다시 센 {v!r}"
        for k, v in want.items()
        if meta.get(k) != v
    ]
    if not span.sample and (
        step != (span.anneal_start or 0) - 1 or meta.get("phase_at_end") != "stable"
    ):
        probs.append(
            f"cpt.state_shape: 전체 run 의 상태는 감쇠 시작 직전 A − 1 = {(span.anneal_start or 0) - 1}·phase_at_end = stable 이어야 함(지금 {step}·{meta.get('phase_at_end')})"
        )
    if meta.get("format") not in ("torch_save", "dcp"):
        probs.append(f"cpt.state_shape: format {meta.get('format')!r} ∉ {{torch_save, dcp}}")
    try:
        prog = _json(art / "state" / "progress.json")
        rows = prog.get("trace") or []
        if prog.get("step") != step or [r.get("step") for r in rows] != list(range(1, step + 1)):
            probs.append(
                f"cpt.state_shape: state/progress.json 걸음 {prog.get('step')}·trace 줄이 1…{step} 가 아님"
            )
        if prog.get("world") != p.num_gpus:
            probs.append(
                f"cpt.state_shape: state/progress.json world {prog.get('world')} ≠ num_gpus {p.num_gpus}"
            )
    except (OSError, ValueError) as e:
        probs.append(f"cpt.state_shape: state/progress.json 을 읽지 못함 — {e}")
    if not any((art / "state").glob("rng_rank*.pt")):
        probs.append("cpt.state_shape: state/ 에 난수 상태(rng_rank*.pt)가 없음")
    return probs


def _checkpoint_role_problems(
    art: Path, p: TrainParams, manifest_line: str | None, idir: Path | None
) -> list[str]:
    """final·merged 공통 — 체크포인트 경계 검사 · init 이음 · 선언 이어받음 · 끝 토큰 보존 · 유한 가중치."""
    probs = checkpoint_problems(art, manifest_line=manifest_line, native=True)
    try:
        meta = _json(art / "checkpoint.json")
        init = meta.get("init") or {}
        if init.get("mode") != "continued" or init.get("from_content_id") != p.init.content_id:
            probs.append(
                f"checkpoint.meta_shape: init 이 {{mode: continued, from_content_id: init}} 가 아님: {init}"
            )
    except (OSError, ValueError):
        pass
    if idir is None:
        probs.append("cpt.declaration_inherited: 입력 init 체크포인트를 출력 루트에서 찾지 못함")
    else:
        from .merge import eos_problems  # noqa: PLC0415

        probs += inherited_problems(art, idir)
        probs += eos_problems(art / "model", idir / "model")
    return probs


def postcheck(
    art: Path,
    role: str | None = None,
    *,
    params: TrainParams | None = None,
    manifest_line: str | None = None,
    trace_dir: Path | None = None,
    train_dir: Path | None = None,
    init_dir: Path | None = None,
    command: str | None = None,
    points_dir: Path | None = None,
) -> list[str]:
    """산출물 하나의 종료 검사. 단독 재검사는 role·params·명령·line 을 manifest·resolved_config 에서, 짝·입력은 출력 루트에서 찾는다."""
    art = Path(art)
    if role is None or params is None:
        m = M.read_manifest(art)
        if m is None:
            return ["artifact.files_listed: manifest 가 없음(완성되지 않은 디렉터리)"]
        body = M.read_resolved_config(art / M.RESOLVED_CONFIG_NAME)["body"]
        command = body.get("command", COMMAND)
        role = body["role"]
        params = TrainParams.model_validate(
            params_of_artifact(art, body), context={"command": command}
        )
        manifest_line = m.get("tokenizer_line")
    command = command or COMMAND
    if command == GRAFT_COMMAND:  # §15.44 ⑥ — 이식 산출의 종료 검사는 graft.py
        from .graft import graft_postcheck  # noqa: PLC0415

        return graft_postcheck(art, params, manifest_line=manifest_line, init_dir=init_dir)
    assert params.train is not None and params.schedule is not None
    root = input_root(art.parents[2])
    per_step = params.schedule.micro_batch * params.schedule.grad_accum
    td_in = train_dir or _find_dir(root, params.train.content_id)
    try:
        blend_in = _json(td_in / "blend.json") if td_in is not None else {}
    except (OSError, ValueError):
        blend_in = {}
    phased = BX.is_phased(blend_in)
    data_prefix = BX.bos_prefix(blend_in)
    idir = init_dir or _find_dir(root, params.init.content_id)
    if role in ("final", "merged"):
        probs = _checkpoint_role_problems(art, params, manifest_line, idir)
        td = trace_dir or _sibling(art, "trace")
        if td is None:
            probs.append("cpt.trace_matches: 짝 train_trace 산출물을 찾지 못함")
        elif role == "final":
            probs += trace_matches_problems(art, td)
        if td_in is None:
            probs.append("cpt.schedule_recompute: 입력 binidx 를 출력 루트에서 찾지 못함")
        elif td is not None:
            probs += schedule_recompute_problems(art, td, params, td_in)
        probs += ledger_closure_problems(art)
        if td_in is not None and role == "final":
            probs += doc_mask_recount_problems(art, params, td_in)
        if role == "merged":
            if td_in is None:
                probs.append("cpt.merge_recompute: 입력 binidx 를 출력 루트에서 찾지 못함")
            else:
                pd = points_dir or _sibling(art, "points")
                probs += merge_recompute_problems(art, params, command, td_in, pd)
        from .engines import hf  # noqa: PLC0415 — 엔진 모듈(함수 안 import 규약)

        probs += hf.finite_problems(art / "model")
        probs += lora_artifact_problems(art, params, idir, merged=role == "merged")
    elif role == "trace":
        probs = trace_problems(
            art, per_step=per_step, v3=not is_legacy(params, phased, data_prefix), phased=phased
        )
        if td_in is None:
            probs.append("cpt.order_recompute: 입력 binidx 를 출력 루트에서 찾지 못함")
        elif not probs:
            probs += order_recompute_problems(
                art,
                td_in,
                params.schedule.seed,
                params.schedule.seq_len,
                per_step,
                prefix=seq_prefix_of(params, data_prefix),
            )
        if td_in is not None and phased and not probs:
            probs += closed_book_recount_problems(
                art,
                td_in,
                params.schedule.seed,
                params.schedule.seq_len,
                per_step,
                seq_prefix_of(params, data_prefix),
            )
    elif role == "points":
        probs = series_listed_problems(art, manifest_line, idir)
        if td_in is None:
            probs.append("cpt.points_listed: 입력 binidx 를 출력 루트에서 찾지 못함")
        else:
            probs += points_listed_problems(art, params, command, td_in, idir, manifest_line)
        pts = sorted((art / "points").iterdir()) if (art / "points").is_dir() else []
        for d in pts:
            probs += [f"{x} (지점 {d.name})" for x in lora_artifact_problems(d, params, idir)]
    elif role == "report":
        from . import preflight as PF  # noqa: PLC0415

        probs = PF.shape_problems(art)
        if not probs:
            probs += PF.recompute_problems(art, params)
        if td_in is None:
            probs.append("data.closed_book_after_source: 입력 binidx 를 출력 루트에서 찾지 못함")
        elif not probs:
            run = (
                (_json(art / M.MEASURES_NAME).get("cpt.preflight") or {}).get("steps") or {}
            ).get("run")
            probs += closed_book_recount_problems(
                art,
                td_in,
                params.schedule.seed,
                params.schedule.seq_len,
                per_step,
                seq_prefix_of(params, data_prefix),
                steps_run=run if isinstance(run, int) else None,
            )
    elif role == "train_state":
        probs = state_type_problems(art)
        if td_in is None:
            probs.append("cpt.state_shape: 입력 binidx 를 출력 루트에서 찾지 못함")
        else:
            probs += state_shape_problems(art, params, command, td_in)
            td = trace_dir or _sibling(art, "trace")
            if td is None:
                probs.append("cpt.schedule_recompute: 짝 train_trace 산출물을 찾지 못함")
            else:
                probs += schedule_recompute_problems(art, td, params, td_in)
    else:
        return [f"모르는 역할 {role!r}"]
    probs += absolute_path_problems(art, machine_roots(), check="cpt.no_absolute_paths")
    probs += common_artifact_problems(art, MEASURES)
    return probs
