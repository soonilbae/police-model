# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N806 — 모듈 한두 글자 별칭·계약 기호 R(걸음당 기록 수)
"""sft 시작 전·종료 검사(docs/tools/sft.md §10·§13·§14, 공통 §A5, D2-0048) — 구현 회차 S1.

- `precheck(raw_params, out, names, tok_root)` — 시작 전 전수 조사(tool.toml [precheck].items). 실패를 한 번에 모은다. 기록은 **전수**로 렌더·이중 대조·
  접두·길이를 본다(승인 뒤 틀이 바뀌는 길을 막음 — sft.md §13). tok_root 를 주면 쓰는 기록의 토큰·가림을 `<tok_root>/<캐시 서명 앞 16자>/` 에 캐시로 씀
  (학습이 읽음 — 같은 서명의 완료 캐시가 있으면 다시 쓰지 않음, 검사는 언제나 전수).
- `postcheck(art, role, …)` — 산출물 하나의 종료 검사(types checks ∪ requires + 도구 검사 + 공통 셋). 통과해야 manifest 를 쓴다.
S4: 명령 train-part · 이음 넷(edges.resume_same·edges.alarm_same·alarm.drop) · 파일럿 셋(edges.pilot_same·edges.reference_is_pair·pilot.gap) ·
init_points(inputs.init_one_of·init.point_listed) · 조기 신호 probe(inputs.probe_for_instruct_start) · params.alarm_shares — 판정 계산은 segment.py.
엔진이 없어도 import 된다(엔진이 필요한 항목만 engine_missing).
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
from . import chat as C
from . import data as D
from . import schedule as SC
from . import segment as SG
from ._vendor import keyindex
from ._vendor import manifest as M
from ._vendor.pmodel_train.lossfn import FUSED_LOSS_CHUNK_TOKENS, FUSED_LOSS_MODEL_TYPES
from .ckcheck import checkpoint_problems
from .params import (
    ADDED_PARAMS_OMIT_IF_DEFAULT,
    CONTROL_PARAMS,
    EXPORT_COMMAND,
    NO_TRAIN_COMMANDS,
    TRAINING_REQUIRED,
    ArtRef,
    SftParams,
)
from .runtime import (
    Fail,
    Finding,
    _find_dir,
    absolute_path_problems,
    common_artifact_problems,
    engine_status,
    input_root,
    machine_roots,
    resolve_ref_path,
    revoked_problems,
    rights_of,
    sample_problem,
)

SRC_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[4]
COMMAND = "train"
ENGINE_DISTS = (
    "torch",
    "transformers",
    "tokenizers",
    "safetensors",
    "accelerate",
    "huggingface-hub",
)
IMPLEMENTED = {"training_method": ["full", "lora"], "generation_template_required": [True]}
#: 실행 열쇠 밖(산출 바이트를 바꾸지 않음) — headroom_share: 사전 메모리 검사만 · resume_every_steps: 재개 간격(출발 점검의 재개 간격 계획 칸은 logs — §34 ②) ·
#: alarm_judge·pilot_gate: 판정 문턱·사람 인정만(S4 — 판정 결과는 logs, sft.md §8.1 ④·§8.2) · mfu_report_below: 점검 ⑦ MFU 표시 문턱(S4b — 표시는 logs, §11 ⑦)
CACHE_IGNORE = (
    "headroom_share",
    "resume_every_steps",
    "alarm_judge",
    "pilot_gate",
    "mfu_report_below",
    "gpu_memory_gb",
)
# gpu_memory_gb: 한 장 메모리 — 사전 메모리 검사에만(산출 바이트·측정값 불변, sft.md §40 — 회차 R-M1, D2-0685 · cpt 와 같은 규칙). num_gpus 는 정체 안 그대로
# gpu_peak_tflops 는 정체 안(§34 ② — 감사 TT3, cpt 와 같은 규칙): 점검 ⑦ MFU 측정값이 이 값에 기댐. preflight 만 받고 기본 null 이면 params 해시에서 빠짐
OUTDATED: dict[str, str] = {}
ROLES = {
    "final": "checkpoint_native",
    "trace": "sft_trace",
    "report": "sft_preflight",
    "point": "checkpoint_native",
    "train_state": "sft_state",
    "epoch_point": "checkpoint_native",  # 〔A2 — §42.22 ②〕 train-keep 의 save_epoch 바퀴 끝 저장점(final 과 같은 꼴 + training.save_point)
    "adapter": "lora_adapter",  # 〔T3-S — §42.28 ③④〕 병합하지 않은 어댑터 + 기반 지목 + 토크나이저·틀·생성 설정(train-adapter · export-adapter)
    # 〔S-full — §42.31·§42.32〕 학습 없는 읽기 전용 명령의 산출(역할 이름은 소비 역할 split 과 가름 — spine 이 부모 from 을 산출 역할부터 찾는 함정 GE145)
    "partition": "sft_split",  # split — 학습·검증 공통 분할
    "ids": "sft_trained_ids",  # trained-ids — 학습 run 의 학습 가능·실제 학습·검증 id 집합
    "compare": "sft_ids_compare",  # compare-ids — 두 trained-ids 의 양방향 집합 차 수
}
COMMAND_ROLES = {
    "train": ("final", "trace"),
    "train-part": ("point", "train_state", "trace"),
    "train-keep": ("final", "epoch_point", "trace"),
    "preflight": ("report",),
    "train-adapter": ("adapter", "trace"),  # 〔T3-S — §42.28 ③〕 train 과 같은 학습 · 병합 없음
    "export-adapter": (
        "adapter",
    ),  # 〔T3-S — §42.28 ④〕 끝난 LoRA 병합 산출에서 어댑터를 꺼냄(학습 없음)
    "split": ("partition",),  # 〔S-full — §42.31 판 1.1〕
    "trained-ids": ("ids",),  # 〔S-full — §42.32〕
    "compare-ids": ("compare",),  # 〔S-full — §42.31 판 1.3〕
}
#: 제어 입력(권리·parents 밖 — sft.md §3) 역할 → 타입. 명령별: train·train-part = preflight(edges.preflight_same)·probe(조기 신호 — S4)·
#: 이음 셋(alarm_* — edges.alarm_same)·(train 만) 파일럿 셋(edges.pilot_same) · preflight = probe(점검 ⑨)
CONTROL_TYPES = {
    "preflight": "sft_preflight",
    "probe": "forgetting_probe",
    "alarm_model": "checkpoint_native",
    "alarm_results": "eval_results",
    "alarm_reference": "eval_results",
    "pilot_model": "checkpoint_native",
    "pilot_results": "eval_results",
    "reference_results": "eval_results",
    "domain_results": "eval_results",
    "domain_reference": "eval_results",
    "split": "sft_split",  # 〔S-full — §42.31 판 1.1〕 학습·검증 공통 분할(train · train-keep · preflight)
}
_ALARM_CTRL = ("alarm_model", "alarm_results", "alarm_reference")
#: 〔A2 — §8.1 ⑤〕 경찰 상승 짝(보고만 — 이음 넷이 있을 때만, inputs.domain_pair)
_DOMAIN_CTRL = ("domain_results", "domain_reference")
_TRAIN_CTRL = (
    "preflight",
    "probe",
    *_ALARM_CTRL,
    *_DOMAIN_CTRL,
    "pilot_model",
    "pilot_results",
    "reference_results",
)
CONTROL_BY_COMMAND = {
    "train": (
        *_TRAIN_CTRL,
        "split",
    ),  # 〔S-full — §42.31〕 split 은 train · train-keep · preflight 만
    "train-part": ("preflight", "probe", *_ALARM_CTRL, *_DOMAIN_CTRL),
    "train-keep": (*_TRAIN_CTRL, "split"),  # 〔A2 — §42.22 ②〕 train 과 같은 입력
    "preflight": ("probe", "split"),
    "train-adapter": _TRAIN_CTRL,  # 〔T3-S — §42.28 ③〕 train 과 같은 입력
    "export-adapter": (),  # 〔T3-S — §42.28 ④〕 입력 lora_final·init 만(제어 입력 없음)
    "split": (),  # 〔S-full〕 학습 없는 명령 셋 — 입력 읽기는 ids.py
    "trained-ids": (),
    "compare-ids": (),
}
#: 〔S-full — §42.31〕 분할(split)을 받는 명령(제어 입력 — 그 밖 명령이 받으면 params.command_fit)
SPLIT_TAKERS = ("train", "train-keep", "preflight")
#: 〔S-full — §42.30〕 weight_decay 를 받는 명령(학습 명령 넷 — 그 밖 명령이 받으면 params.command_fit)
WEIGHT_DECAY_TAKERS = ("train", "train-keep", "train-part", "train-adapter")
#: 학습 명령(재개·조각·조기 신호를 받는 명령) — train-keep = train + 저장점(§42.22) · train-adapter = train 의 병합 없는 꼴(§42.28 ③)
TRAIN_COMMANDS = ("train", "train-part", "train-keep", "train-adapter")
#: 〔T3-S — §42.28 ③〕 병합하지 않는 학습 명령(LoRA 만 — 끝 점검 = 내보내기 왕복 adapter-rt-1)
ADAPTER_TRAIN_COMMAND = "train-adapter"
#: edges.preflight_same 의 대조 칸(sft.md §11 — report.json equipment). 일정 칸(lr·warmup_share·decay·epochs·records_share)은 대조하지 않음
PREFLIGHT_EQUIPMENT = (
    "model_config_sha256",
    "tokenizer_line",
    "seq_len",
    "records_per_step",
    "num_gpus",
    "training_method",
    "lora",
    "fused_loss",
    "activation_checkpointing",
    "dtype",
)
#: 계산 자료형(sft.md §6.1 — bf16 계산 고정, 파라미터 아님)
DTYPE = "bf16"
RECORDS_TYPE = "mixed_training_jsonl"
INIT_TYPES = ("checkpoint_hf", "checkpoint_native")
#: inputs.records_requires — mix 의 사후 검사가 내는 mixed_training_jsonl requires(mix.md §19.8 · mix tool.toml [[produces]] mixed). manifest 는 사후 검사가
#: 모두 통과해야만 쓰이므로(D2-0048) 생산자가 이 이름들을 postcheck 로 선언한 mix 이고 measure mix.shares 가 모두 ok 인지로 확인한다.
RECORDS_REQUIRES = (
    "split.no_registered_units",
    "split.no_registered_docs",
    "split.no_registered_records",
    "split.no_blocklist_hit",
    "record.lineage",
    "gen.no_held_out",
    "mix.shares_recount",
)
RECORDS_PRODUCER = "mix"
MEASURES = (
    "sft.records",
    "sft.records.render_trimmed",
    "sft.tokens",
    "sft.tokens.boundary_straddle",
    "sft.steps",
    "sft.loss",
    "sft.lora",
    "sft.engine",
    "sft.throughput",
    "sft.preflight",
    "sft.plan",
    "sft.alarm_check",
    "sft.forgetting_probe",
    "sft.pilot_gap",
    "sft.tokenizer_rule",
    "sft.merge_roundtrip",
    "sft.sample",
    "sft.extrapolated_full",
    "sft.test_knobs",
    "sft.wall_seconds",
    "sft.peak_rss_mb",
    "sft.ids_compare",  # 〔S-full — §42.31 판 1.3〕 compare-ids 만(그 밖 명령은 null)
)
TRACE_KEYS = (
    "step",
    "epoch",
    "records",
    "tokens",
    "loss_tokens",
    "loss",
    "lr",
    "grad_norm",
    "clipped",
)
ORDER_KEYS = (
    "seed",
    "order_rule",
    "records_used",
    "records_share",
    "epochs",
    "records_per_step",
    "steps",
    "dropped_tail",
    "too_long",
    "epoch_order_sha256",
)
#: checkpoint.json training 의 LoRA 칸(sft.md §14 — LoRA 산출만, 전체 학습 산출에는 없음)
TRAINING_LORA_KEYS = ("lora", "scale", "adapter_sha256")
TRAINING_KEYS = (
    "kind",
    "method",
    "records",
    "records_share",
    "chat_source",
    "template",
    "params_digest",
    "pilot_digest",
)
#: 디스크 어림 여유 배수(cpt §15.7 과 같은 값)
DISK_MARGIN = 1.2
#: 토큰 캐시 규칙(렌더·가림·토큰화가 바뀌면 올림 — 캐시 서명에 듦)
TOKENIZE_RULE = "sft-tok-1"


@dataclass
class Plan:
    params: SftParams | None = None
    failures: list[Finding] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    root: Path | None = None
    records_dir: Path | None = None
    init_dir: Path | None = None
    src_dir: Path | None = None  # 틀 출처(기반 출발 = chat_source, 지시 출발 = init)
    records_m: dict[str, Any] = field(default_factory=dict)
    init_m: dict[str, Any] = field(default_factory=dict)
    src_m: dict[str, Any] = field(default_factory=dict)
    init_meta: dict[str, Any] = field(default_factory=dict)
    src_meta: dict[str, Any] = field(default_factory=dict)
    instruct_start: bool = False
    official_sha: str | None = None
    entry: dict[str, Any] | None = None
    survey: D.Survey | None = None
    steps_total: int = 0
    steps_run: int = 0
    warmup: int = 0
    pack: dict[str, Any] | None = None
    memory_estimate_gb: float | None = None
    disk: dict[str, Any] | None = None
    engine_versions: dict[str, str] = field(default_factory=dict)
    keys: dict[str, str] = field(default_factory=dict)
    hits: dict[str, Path] = field(default_factory=dict)
    tok_sig: str | None = None
    tok_dir: Path | None = None
    turn_end_id: int | None = None
    command: str = COMMAND
    control_dirs: dict[str, Path] = field(default_factory=dict)
    probe_doc: dict[str, Any] | None = None
    probe_lines: list[dict[str, Any]] = field(default_factory=list)
    probe_batch: dict[str, int] | None = None
    #: LoRA(sft.md §6.2 — 구현 회차 S3): 대상 층 → (out, in) · 어댑터 매개변수 수 P_a(전체 학습이면 None)
    lora_shapes: dict[str, tuple[int, int]] = field(default_factory=dict)
    lora_params: int | None = None
    #: S4 — 이번 run 의 걸음 구간(first_step … steps_run) · train-part 의 끝 몫 · 경보 지점 걸음 · 이어 받은 상태(sft_state 디렉터리·state.json)
    first_step: int = 1
    until_share: float | None = None
    point_steps: list[int] = field(default_factory=list)
    resume_dir: Path | None = None
    resume_m: dict[str, Any] = field(default_factory=dict)
    state_doc: dict[str, Any] | None = None
    #: 제어 입력 목록(alarm_results 등 — 역할 → [(디렉터리, manifest)])
    control_lists: dict[str, list[tuple[Path, dict[str, Any]]]] = field(default_factory=dict)
    #: 측정값(measure — 입력에서 정해짐)과 판정(logs — 문턱·인정·경보 여부)
    alarm_check: dict[str, Any] | None = None
    alarm_judgment: dict[str, Any] | None = None
    pilot_gap: dict[str, Any] | None = None
    pilot_judgment: dict[str, Any] | None = None
    #: init_points 면 지점 디렉터리(series/points/<tokens>/)
    init_point_dir: Path | None = None
    #: 〔판 2 — sft.md §42.4〕 measure sft.tokenizer_rule · ㉳-나 (ⅱ) 의 출발 토크나이저(병합 규칙이 다를 때만 — 전수 렌더가 id 열을 대조)
    tok_rule: dict[str, Any] | None = None
    alt_tok_dir: Path | None = None
    #: 〔§42.3〕 틀 출처 bos.prefix_ids(학습 id 의 BOS 규칙 — None = 기록 없음)
    bos_prefix: list[int] | None = None
    #: 〔§42.8〕 틀 출처에 model/generation_config.json 이 없으면 파생(산출 쪽 끝 목록 — 시작 전 검사가 계산)
    gen_config_derived: dict[str, Any] | None = None
    #: 〔§42.6·§42.17〕 파일럿 짝의 추출 실패율·상한 도달률 보고(logs/pilot_gate.json — 판정 밖)
    pilot_report: dict[str, Any] | None = None
    #: 〔S-full — §42.31·§42.32〕 학습 없는 명령(split · trained-ids · compare-ids — ids.py)의 시작 전 검사가 모은 재료
    extra: dict[str, Any] = field(default_factory=dict)
    #: 〔S-full — §42.31 판 1.1〕 받은 분할(split.json 문서)과 그 검증 id(val_ids.json — 받지 않으면 None)
    split_doc: dict[str, Any] | None = None
    val_ids: list[str] | None = None
    #: 〔A2 — §42.22 ②〕 train-keep 의 저장 걸음(이번 run 에서 실제로 저장하는 걸음 — 표본이 그 바퀴 끝에 못 미치면 limit 걸음) ·
    #:   바퀴 끝 걸음 s_e = save_epoch × ⌊쓴 기록 ÷ 걸음당 기록⌋ · 표본이 s_e 에 닿았는지(표본 아니면 None)
    save_step: int | None = None
    save_epoch_step: int | None = None
    save_reached: bool | None = None

    def fail(self, item: str, error: str, message: str) -> None:
        self.failures.append(Finding(item, error, message))

    def records_blocked(self) -> bool:
        """기록·틀 검사가 하나라도 실패했나(걸음 계획을 세우지 않음)."""
        return any(f.item.startswith(("records.", "template.")) for f in self.failures)


def _json(p: Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8"))


def params_for_identity(p: SftParams) -> dict[str, Any]:
    d = p.model_dump(mode="json")
    for k in CACHE_IGNORE:
        d.pop(k, None)
    for k in ADDED_PARAMS_OMIT_IF_DEFAULT:
        if d.get(k) == SftParams.model_fields[k].default:
            d.pop(k, None)
    # 〔T3-S — §42.28 ④〕 명령별 필수가 된 학습 파라미터가 null 이면 빠짐 — export-adapter 만 해당(학습 명령의 끝난 run 은 모두 값이 있어 바이트 불변 ·
    #   lr·records_per_step 가 null 인 학습 run 은 시작 전 검사가 param_value_missing 으로 멈춰 산출이 없음)
    for k in TRAINING_REQUIRED:
        if d.get(k, 0) is None:
            d.pop(k, None)
    return d


def _digest(d: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(d, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def params_digest(p: SftParams) -> str:
    """이음 대조 열쇠(sft.md §12) — 실행 열쇠 파라미터 전부(cache_ignore 만 뺌, 표본 상한 limit 도 뺌 — 같은 학습의 앞부분)의 sha256 16진.
    〔S4 — 설계 범위·계약 질문〕 제어·이음 입력(CONTROL_PARAMS — preflight·probe·이음 넷·파일럿 셋)도 뺌: 조각 사슬의 둘째 조각부터 resume 을 받으므로 넣으면
    앞뒤 조각 열쇠가 늘 달라 edges.resume_same 이 성립하지 않음. 학습을 정하는 입력(records·init·init_points·chat_source)은 남음."""
    d = params_for_identity(p)
    d.pop("limit", None)
    for k in CONTROL_PARAMS:
        d.pop(k, None)
    return _digest(d)


def pilot_digest(p: SftParams) -> str:
    """파일럿 대조 열쇠(sft.md §8.2 판 2) — params_digest 에서 records_share·seed 를 더 뺌."""
    d = params_for_identity(p)
    for k in ("limit", "records_share", "seed", *CONTROL_PARAMS):
        d.pop(k, None)
    return _digest(d)


def init_ref(p: SftParams) -> ArtRef:
    """출발 입력 참조 — init 또는 init_points(학습 곡선 — 정확히 하나, inputs.init_one_of)."""
    r = p.init if p.init is not None else p.init_points
    assert r is not None
    return r


def init_cid(p: SftParams) -> str:
    return init_ref(p).content_id


def resolved_body(p: SftParams, role: str, command: str = COMMAND) -> dict[str, Any]:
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


def parents_of(p: SftParams) -> list[dict[str, str]]:
    """산출 parents — records·init·chat_source(토크나이저·틀·생성 설정이 산출에 실림 — 권리 최솟값 전파 대상, sft.md §3).
    〔T3-S — §42.28 ④〕 export-adapter = init · lora_final(선언 순서 — tool.toml [[produces]] adapter 의 parents)."""
    if p.lora_final is not None:
        assert p.init is not None
        return [
            {"role": "init", "content_id": p.init.content_id},
            {"role": "lora_final", "content_id": p.lora_final.content_id},
        ]
    if (
        p.left is not None or p.right is not None
    ):  # 〔S-full — §42.31 판 1.3〕 compare-ids = left · right
        return [
            {"role": r, "content_id": ref.content_id}
            for r, ref in (("left", p.left), ("right", p.right))
            if ref is not None
        ]
    if p.trace is not None:
        # 〔S-full — §42.32〕 trained-ids = records · init(· chat_source) — trace·split·checkpoint 는 제어 입력
        #   (역할 이름 trace 가 학습 명령의 산출 역할과 같아 spine 이 parent from 을 산출 역할로 읽음 — GE145, tool.toml 주석)
        out = []
        for r in ("records", "init", "chat_source"):
            ref = getattr(p, r)
            if ref is not None:
                out.append({"role": r, "content_id": ref.content_id})
        return out
    assert p.records is not None
    out = [{"role": "records", "content_id": p.records.content_id}]
    if p.init is not None:
        out.append({"role": "init", "content_id": p.init.content_id})
    if p.init_points is not None:
        out.append({"role": "init_points", "content_id": p.init_points.content_id})
    if p.chat_source is not None:
        out.append({"role": "chat_source", "content_id": p.chat_source.content_id})
    if p.resume is not None:  # 이음 조각 — 앞 조각 가중치가 이어짐(sft.md §3)
        out.append({"role": "resume", "content_id": p.resume.content_id})
    return out


def derivation_key(
    p: SftParams,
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
        seed=p.seed,
    )


def text_config(cfg: dict[str, Any]) -> dict[str, Any]:
    inner = cfg.get("text_config")
    return inner if isinstance(inner, dict) and inner else cfg


def memory_estimate_bytes(
    *,
    params: int,
    vocab: int,
    hidden: int,
    layers: int,
    seq_len: int,
    num_gpus: int,
    activation_checkpointing: bool,
    tie_embeddings: bool,
    fused_loss: bool,
    lora: dict[str, int] | None = None,
) -> int:
    """장당 필요 바이트(cpt §13.4 식의 사본 — 시퀀스 하나씩 돌리므로 micro_batch = 1, 로짓·활성값은 seq_len 으로 — sft.md §13 env.memory_fit).
    lora = {params(P_a), targets(대상 층 수), r} 이면 LoRA 식(cpt.md §15.24 ⑧ — 공용 엔진 lora.memory_bytes, sft.md §6.2 ⑤): ①′ (P × 2 + P_a × 16) ÷ N ·
    ②′ (뿌리 + 층 2개) × 2(모은 동결 bf16 몫 — N = 1 이면 0) · 로짓·활성값 같음 · 어댑터 활성값 seq_len × r × 대상 수 × 2."""
    tokens = seq_len
    logits = (min(FUSED_LOSS_CHUNK_TOKENS, tokens) if fused_loss else tokens) * vocab * 4 * 3
    acts = (
        tokens * hidden * layers * 2 + tokens * hidden * 34
        if activation_checkpointing
        else tokens * hidden * layers * 34
    )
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
            frozen_bytes=2,  # 동결 기반 bf16(sft.md §6.2 ② — 계산 자료형 bf16 고정)
        )
        return part["state"] + part["gather"] + logits + acts + part["adapter_act"]
    if num_gpus <= 1:
        return params * 16 + logits + acts
    gather = (root + 2 * layer) * (2 + 4)
    return params * 16 // num_gpus + gather + logits + acts


def vocab_map(tok_dir: Path) -> tuple[dict[str, int], list[str]]:
    """tokenizer.json 의 토큰 → id(일반 어휘 + 추가 토큰). 읽지 못하면 문제."""
    try:
        tj = _json(tok_dir / "tokenizer.json")
    except (OSError, ValueError) as e:
        return {}, [f"tokenizer.json 을 읽지 못함 — {e}"]
    v = dict((tj.get("model") or {}).get("vocab") or {})
    for a in tj.get("added_tokens") or []:
        v[str(a.get("content"))] = int(a.get("id"))
    return v, []


#: ㉳ 토큰화 규칙 칸(sft.md §4.1 — 〔D2-0620 (a)〕 병합 규칙은 두 칸 목록으로 정규화 · ignore_merges 는 칸 없음 = 기본값 false)
TOKENIZER_RULE_KEYS = (
    "model.type",
    "model.merges",
    "model.ignore_merges",
    "model.rest",
    "pre_tokenizer",
    "normalizer",
)
#: 〔판 2 — sft.md §42.4 ㉳-가〕 model 의 병합·어휘 밖 칸 전부 같음 — 비교에서 빼는 칸(병합은 ㉳-나, 어휘는 edges.chat_source_vocab 어휘 포함 · type·ignore_merges 는 따로)
MODEL_REST_SKIP = frozenset({"merges", "vocab", "type", "ignore_merges"})


def merges_pairs(merges: Any) -> list[list[str]] | None:
    """BPE 병합 규칙 목록을 [왼, 오] 두 칸 목록으로 정규화(㉳ — D2-0620 (a)): 문자열 꼴 「a b」 는 첫 공백에서 가름, 목록 꼴 [a, b] 는 그대로.
    tokenizers 판에 따라 같은 규칙을 두 꼴로 저장함(Qwen3 기반 판 = 문자열 · 지시 판 = 목록 — sft.md §31.1). 칸이 없으면 None(병합 규칙 없는 모델).
    꼴에 맞지 않는 줄(공백 없는 문자열 · 두 칸이 아닌 목록)은 그 값 그대로 한 칸 목록 — 다른 쪽과 같지 않으면 다름으로 읽힘."""
    if merges is None:
        return None
    out: list[list[str]] = []
    for m in merges if isinstance(merges, list) else [merges]:
        if isinstance(m, str):
            a, sep, b = m.partition(" ")
            out.append([a, b] if sep else [m])
        elif isinstance(m, list | tuple) and all(isinstance(x, str) for x in m):
            out.append(list(m))
        else:
            out.append([repr(m)])
    return out


def tokenizer_rules(tj: dict[str, Any]) -> dict[str, Any]:
    """tokenizer.json 의 토큰화 규칙(㉳ — TOKENIZER_RULE_KEYS): model.type · 정규화한 model.merges · model.ignore_merges(칸 없음 = false — tokenizers BPE 의
    기본값, Qwen3 지시 판에만 false 가 적혀 있음) · pre_tokenizer · normalizer 는 JSON 값 그대로."""
    m = tj.get("model") or {}
    return {
        "model.type": m.get("type"),
        "model.merges": merges_pairs(m.get("merges")),
        "model.ignore_merges": bool(m.get("ignore_merges", False)),
        "model.rest": {k: v for k, v in sorted(m.items()) if k not in MODEL_REST_SKIP},
        "pre_tokenizer": tj.get("pre_tokenizer"),
        "normalizer": tj.get("normalizer"),
    }


def merges_subset(longer: list[list[str]], shorter: list[list[str]]) -> bool:
    """㉳-나 (ⅰ)(sft.md §42.4): shorter 가 longer 에서 몇 줄을 뺀 것이고 공통 줄의 상대 순서가 같음(부분 수열 — 순위가 갈린 규칙 없음)."""
    i = 0
    for x in longer:
        if i < len(shorter) and x == shorter[i]:
            i += 1
    return i == len(shorter)


def tokenizer_rule_check(init_tok: Path, src_tok: Path) -> tuple[list[str], dict[str, Any] | None]:
    """㉳(sft.md §4.1 · 판 2 §42.4): 출발·틀 출처 tokenizer.json 의 토큰화 규칙. 반환 (문제[], 병합 규칙 정보 — measure sft.tokenizer_rule 의 앞 셋).
    ㉳-가(type·ignore_merges·model 의 병합·어휘 밖 칸·pre_tokenizer·normalizer)는 같아야 함. ㉳-나 병합 규칙: 같으면 통과 · 다르면 (ⅰ) 한쪽이 다른 쪽에서
    몇 줄을 뺀 것(공통 줄 순서 같음)일 때만 문제 없음으로 두고 정보 {merges_equal: false, only_init, only_source} 를 돌려줌 — (ⅱ) 그 run 의 학습 기록 전부가 두
    토크나이저에서 같은 id 열인지는 시작 전 검사의 전수 렌더가 잼(records_checked·records_differ). (ⅰ) 을 어기면 첫 다른 줄 번호로 문제."""
    try:
        ra = tokenizer_rules(_json(init_tok / "tokenizer.json"))
        rb = tokenizer_rules(_json(src_tok / "tokenizer.json"))
    except (OSError, ValueError, AttributeError) as e:
        return [f"tokenizer.json 을 읽지 못함 — {e}"], None
    probs = []
    info: dict[str, Any] | None = None
    for k in TOKENIZER_RULE_KEYS:
        if ra[k] == rb[k]:
            if k == "model.merges":
                info = {"merges_equal": True, "only_init": None, "only_source": None}
            continue
        if k == "model.merges" and isinstance(ra[k], list) and isinstance(rb[k], list):
            a, b = ra[k], rb[k]
            if (len(a) >= len(b) and merges_subset(a, b)) or (
                len(b) > len(a) and merges_subset(b, a)
            ):
                sa = {tuple(x) for x in a}
                sb = {tuple(x) for x in b}
                info = {
                    "merges_equal": False,
                    "only_init": len(sa - sb),
                    "only_source": len(sb - sa),
                }
                continue
            i = next(
                (j for j, (x, y) in enumerate(zip(a, b, strict=False)) if x != y),
                min(len(a), len(b)),
            )
            xa = a[i] if i < len(a) else "(끝)"
            xb = b[i] if i < len(b) else "(끝)"
            probs.append(
                f"토큰화 규칙 model.merges 가 다름(출발 {len(a)}줄 · 틀 출처 {len(b)}줄 — 첫 다른 줄 {i + 1}: {xa!r} ≠ {xb!r} · "
                "한쪽이 다른 쪽에서 줄을 뺀 꼴이 아니거나 공통 줄 순서가 갈림 — sft.md §42.4 (ⅰ))"
            )
        else:
            probs.append(f"토큰화 규칙 {k} 가 다름({str(ra[k])[:80]} ≠ {str(rb[k])[:80]})")
    return probs, info


def tokenizer_rule_problems(init_tok: Path, src_tok: Path) -> list[str]:
    """㉳ 문제만(옛 이름 — tokenizer_rule_check 의 앞 값)."""
    return tokenizer_rule_check(init_tok, src_tok)[0]


def vocab_inclusion(
    init_vocab: dict[str, int], src_vocab: dict[str, int], init_vocab_size: int | None
) -> dict[str, Any]:
    """어휘 포함 검사(sft.md §4.1 · D2-0604 ① (a) — Qwen 이 기반 판에 토큰을 더해 지시 판을 만든 길과 같은 조건):
    ① 출발(init) 어휘의 모든 토큰이 틀 출처에 있고 ② 같은 id ③ 틀 출처에만 있는 토큰(더한 토큰)의 id 는 출발 config vocab_size 보다 작고
    출발 어휘의 어떤 id 와도 겹치지 않음(임베딩 행이 이미 있고 다른 토큰의 행을 빌리지 않음). 반환 {problems[], added[], added_ids[]}."""
    missing = sorted(t for t in init_vocab if t not in src_vocab)
    moved = sorted(t for t in init_vocab if t in src_vocab and src_vocab[t] != init_vocab[t])
    added = sorted((t for t in src_vocab if t not in init_vocab), key=lambda t: src_vocab[t])
    added_ids = [src_vocab[t] for t in added]
    taken = set(init_vocab.values())
    clash = [i for i in added_ids if i in taken]
    over = [i for i in added_ids if init_vocab_size is None or i >= int(init_vocab_size)]
    probs = []
    if missing:
        probs.append(f"출발 어휘의 토큰 {len(missing)}개가 틀 출처에 없음")
    if moved:
        probs.append(f"공통 토큰 {len(moved)}개의 id 가 다름")
    if clash:
        probs.append(f"더한 토큰 {len(clash)}개가 출발 어휘의 id 를 씀(id {clash[:3]})")
    if over:
        probs.append(
            f"더한 토큰 {len(over)}개의 id 가 출발 vocab_size {init_vocab_size} 이상(id {over[:3]})"
        )
    return {"problems": probs, "added": added, "added_ids": added_ids}


def eos_list(gen_cfg: Path) -> list[int] | None:
    """generation_config.json 의 eos_token_id 목록(정수 하나는 [그것]). 파일이 없으면 None."""
    if not gen_cfg.is_file():
        return None
    v = _json(gen_cfg).get("eos_token_id")
    if v is None:
        return []
    return [int(v)] if isinstance(v, int) else [int(x) for x in v]


def derive_generation_config(init_dir: Path, turn_end_id: int) -> dict[str, Any]:
    """틀 출처에 model/generation_config.json 이 없을 때 산출에 쓸 생성 설정(sft.md §42.8): eos_token_id = [init model/config.json 의 eos(정수면 하나 —
    다중모달 래퍼는 text_config 먼저) …, 턴 끝 id](순서 유지·중복 없음) · bos_token_id·pad_token_id 는 init 설정에 값이 있을 때만. 키 정렬은 쓰는 쪽."""
    cfg = _json(init_dir / "model" / "config.json")
    inner = cfg.get("text_config") if isinstance(cfg.get("text_config"), dict) else {}

    def val(k: str) -> Any:
        v = inner.get(k) if inner else None
        return cfg.get(k) if v is None else v

    eos = val("eos_token_id")
    lst = [eos] if isinstance(eos, int) else list(eos or [])
    out: list[int] = []
    for x in [*lst, turn_end_id]:
        if int(x) not in out:
            out.append(int(x))
    d: dict[str, Any] = {"eos_token_id": out}
    for k in ("bos_token_id", "pad_token_id"):
        if val(k) is not None:
            d[k] = val(k)
    return d


def tok_signature(p: SftParams, official_sha: str, src_cid: str) -> str:
    """토큰 캐시 서명 — 자료·틀 출처·틀·표·몫·시드·seq_len·도구 소스(렌더·가림 코드)."""
    return _digest(
        {
            "rule": TOKENIZE_RULE,
            "records": p.records.content_id,
            "src": src_cid,
            "template": official_sha,
            "marks": C.marks_ref(),
            "share": p.records_share,
            "seed": p.seed,
            "seq_len": p.seq_len,
            "source": M.tree_digest([SRC_DIR], REPO_ROOT),
            # 〔§42.31〕 분할을 받으면 검증 기록이 캐시의 val 목록으로 감
            **({"split": p.split.content_id} if p.split is not None else {}),
        }
    )


def _ids_msg(ids: list[str]) -> str:
    head = ids[: D.REPORT_IDS]
    return (
        f"{len(ids)}건(id 앞 {len(head)}: {', '.join(head)}{' …' if len(ids) > len(head) else ''})"
    )


#: 출발 전 점검 걸음 PREFLIGHT_STEPS_V1 = max(20, ⌈T ÷ 50⌉)(sft.md §11 — T 를 넘지 않음, 표본이면 limit 까지)
PREFLIGHT_STEPS_MIN_V1 = 20
PREFLIGHT_STEPS_DIV_V1 = 50
#: 점검 ⑤ 저장 → 재개에 필요한 최소 걸음(재개 상태 걸음 + 다시 돌 걸음 하나 이상)
PREFLIGHT_MIN_STEPS = 2


def preflight_steps(total: int, limit: int | None) -> int:
    n = min(total, max(PREFLIGHT_STEPS_MIN_V1, -(-total // PREFLIGHT_STEPS_DIV_V1)))
    return min(n, limit) if limit else n


def _split_s_full(plan: Plan, p: SftParams, sdir: Path) -> None:
    """edges.split_same(〔S-full — §42.31 판 1.1〕): 받은 분할의 꼴(split.json·val_ids.json — 목록 해시 = 칸) · records_content_id = 이 run 의 records ·
    records_share = 이 run 의 records_share. 통과하면 plan.val_ids(검증 id — 전수 조사에서 학습 밖으로 뺌)·plan.split_doc."""
    from . import ids as IDS  # noqa: PLC0415

    doc, val, probs = IDS.read_split(sdir)
    if probs:
        for why in probs:
            plan.fail("edges.split_same", "input_invalid", f"받은 분할의 꼴 — {why}")
        return
    assert doc is not None and val is not None and p.records is not None
    diff = []
    if doc.get("records_content_id") != p.records.content_id:
        diff.append(
            f"records_content_id({doc.get('records_content_id')} ≠ 이 run 의 records {p.records.content_id})"
        )
    if doc.get("records_share") != p.records_share:
        diff.append(f"records_share({doc.get('records_share')!r} ≠ 이 run {p.records_share!r})")
    if diff:
        plan.fail(
            "edges.split_same",
            "input_invalid",
            "받은 분할이 이 run 과 다른 자료·몫으로 만든 것입니다 — 다른 칸: "
            + "; ".join(diff)
            + " — 이 run 의 혼합으로 split 을 돌려 승인한 산출을 묶습니다(sft.md §42.31)",
        )
        return
    plan.split_doc, plan.val_ids = doc, val


def _command_fit(plan: Plan, p: SftParams, command: str) -> None:
    """params.command_fit — 명령별로 받는 파라미터(sft.md §3·§12): preflight = gpu_peak_tflops 필수 · preflight 입력·이음 넷·파일럿 셋 안 받음,
    train·train-part = gpu_peak_tflops·mfu_report_below 안 받음 · train-part = 파일럿 셋 안 받음(파일럿 확인은 기반 출발 본 학습 train 만)."""

    def bad(msg: str) -> None:
        plan.fail("params.command_fit", "param_invalid", msg)

    if command == "preflight":
        if p.gpu_peak_tflops is None:
            bad(
                "preflight 는 gpu_peak_tflops 가 필요합니다(config compute.gpu_peak_bf16_tflops — 점검 ⑦ MFU 보고)"
            )
        if p.preflight is not None:
            bad(
                "preflight 는 preflight 입력(승인된 점검)을 받지 않습니다 — 점검을 받는 쪽은 train·train-part 입니다"
            )
        got = [k for k in (*SG.QUAD, *SG.PILOT) if getattr(p, k) is not None]
        if got:
            bad(
                f"preflight 는 조각 이음·파일럿 입력 {got} 을 받지 않습니다(출발 전 점검은 처음부터 짧게 학습 — sft.md §11)"
            )
    else:
        if p.gpu_peak_tflops is not None:
            bad(f"{command} 은 gpu_peak_tflops 를 받지 않습니다(preflight 만 — 점검 ⑦ MFU 보고용)")
        if p.mfu_report_below is not None:
            bad(
                f"{command} 은 mfu_report_below 를 받지 않습니다(preflight 만 — 점검 ⑦ MFU 「낮음」 표시 문턱)"
            )
        if command == "train-part":
            got = [k for k in SG.PILOT if getattr(p, k) is not None]
            if got:
                bad(
                    f"train-part 는 파일럿 셋 {got} 을 받지 않습니다(파일럿 확인은 기반 출발 본 학습 train — sft.md §8.2)"
                )
    # 〔T3-S — §42.28 ③〕 train-adapter = LoRA 만(전체 학습은 병합할 것이 없음)
    if command == ADAPTER_TRAIN_COMMAND and p.training_method != "lora":
        bad(
            f"train-adapter 는 LoRA(training_method = lora)만 받습니다 — 전체 학습(training_method = {p.training_method})은 병합할 것이 없음: train 을 씀(sft.md §42.28 ③)"
        )
    # 〔A2 — §42.22 ②〕 save_epoch = train-keep 만·필수(그 밖 명령이 받으면 무시하지 않고 거부)
    if command == "train-keep" and p.save_epoch is None:
        bad(
            "train-keep 은 save_epoch 가 필요합니다(config sft.gemma_lora.save_epoch — 몇 바퀴 끝의 가중치를 epoch_point 로 남길지, sft.md §42.22)"
        )
    if command != "train-keep" and p.save_epoch is not None:
        bad(
            f"{command} 은 save_epoch 를 받지 않습니다(train-keep 만 — 바퀴 끝 저장점 epoch_point 는 그 명령의 산출, sft.md §42.22)"
        )
    if command == "preflight" and any(getattr(p, k) is not None for k in _DOMAIN_CTRL):
        bad(
            "preflight 는 경찰 상승 짝(domain_results·domain_reference)을 받지 않습니다(조각 이음의 보고 입력 — sft.md §8.1 ⑤)"
        )
    # 〔S-full — §42.30·§42.31·§42.32〕 명령별 새 파라미터(받지 않는 명령이 받으면 무시하지 않고 거부)
    if p.split is not None and command not in SPLIT_TAKERS:
        bad(
            f"{command} 은 split(학습·검증 공통 분할)을 받지 않습니다 — 받는 명령은 {', '.join(SPLIT_TAKERS)}(sft.md §42.31)"
        )
    if p.weight_decay is not None and command not in WEIGHT_DECAY_TAKERS:
        bad(
            f"{command} 은 weight_decay 를 받지 않습니다 — 받는 명령은 {', '.join(WEIGHT_DECAY_TAKERS)}(sft.md §42.30)"
        )
    got = [
        k
        for k in ("val_share", "trace", "checkpoint", "left", "right")
        if getattr(p, k) is not None
    ]
    if got:
        bad(
            f"{command} 은 {got} 를 받지 않습니다 — split(val_share) · trained-ids(trace·checkpoint) · compare-ids(left·right) 의 파라미터입니다(sft.md §42.31·§42.32)"
        )


def _inputs_s4(plan: Plan, p: SftParams, command: str) -> None:
    """S4 입력 조합(sft.md §13): inputs.probe_for_instruct_start · inputs.alarm_quad · inputs.pilot_triplet · params.alarm_shares(T 와 무관한 몫).
    〔판 4 — S4b〕 probe 는 공식 지시 출발만 받음(preflight·train·train-part 모두 — 기반·학습 곡선 출발이 받으면 input_invalid, sft.md §11·§13)."""
    pretrained = (plan.init_meta.get("init") or {}).get("mode") == "pretrained"
    official = plan.instruct_start and pretrained and p.init_points is None
    if p.probe is not None and not official:
        plan.fail(
            "inputs.probe_for_instruct_start",
            "input_invalid",
            "망각 문항 probe 는 공식 지시 모델(채팅 틀 선언 from_tokenizer · init.mode = pretrained)에서 출발하는 run 만 받습니다 — 이 run 은 "
            + ("학습 곡선 출발(init_points)" if p.init_points is not None else "기반 출발")
            + "입니다. 기반 모델로 잰 망각 문항은 기반 토크나이저 줄·render-1 이라 산출 토크나이저(틀 출처)와 맞지 않고, 기반 출발의 일반 능력 확인은 "
            "파일럿(sft.md §8.2)이 맡습니다 — 이 단계의 probe 입력을 뺍니다",
        )
    if command not in TRAIN_COMMANDS:
        if p.alarm_points is not None:
            for m in SG.alarm_shares_problems(p.alarm_points, None):
                plan.fail("params.alarm_shares", "param_invalid", m)
        return
    # inputs.probe_for_instruct_start — 공식 지시 출발이면 망각 문항(조기 신호 — sft.md §8.1 ③)
    if official and p.probe is None:
        plan.fail(
            "inputs.probe_for_instruct_start",
            "probe_required",
            "공식 지시 모델(채팅 틀 선언 from_tokenizer · init.mode = pretrained)에서 출발하는 지시학습은 망각 문항 probe"
            "(eval probe — 같은 출발 모델)가 필요합니다(D2-0579 [5])",
        )
    # inputs.alarm_quad — 이음 넷은 함께, train-part 는 공식 지시 출발만
    have = [k for k in SG.QUAD if getattr(p, k) is not None]
    if have and len(have) != len(SG.QUAD):
        plan.fail(
            "inputs.alarm_quad",
            "input_invalid",
            f"조각 이음 넷({', '.join(SG.QUAD)})은 함께 받습니다 — 받은 것 {have}",
        )
    # 〔A2 — §8.1 ⑤〕 inputs.domain_pair — 경찰 상승 짝은 둘 함께 · 이음 넷이 있을 때만(보고 재료 — 앞 지점 모델의 299 와 출발의 같은 채점)
    dom = [k for k in _DOMAIN_CTRL if getattr(p, k) is not None]
    if dom and len(dom) != len(_DOMAIN_CTRL):
        plan.fail(
            "inputs.domain_pair",
            "input_invalid",
            f"경찰 상승 짝({', '.join(_DOMAIN_CTRL)})은 함께 받습니다 — 받은 것 {dom}",
        )
    elif dom and not have:
        plan.fail(
            "inputs.domain_pair",
            "input_invalid",
            "경찰 상승 짝(domain_results·domain_reference)은 조각 이음 넷(resume·alarm_model·alarm_results·alarm_reference)을 받은 조각만 받습니다"
            "(앞 지점 모델의 개발 기출 채점 — sft.md §8.1 ⑤). 첫 조각·이음 없는 학습에서는 뺍니다",
        )
    if command == "train-part" and not official:
        plan.fail(
            "inputs.alarm_quad",
            "input_invalid",
            "train-part 는 공식 지시 출발(선언 from_tokenizer · init.mode = pretrained)에서만 씁니다 — 기반 출발은 파일럿 확인(sft.md §8.2)으로 train 하나",
        )
    # params.alarm_shares — C 만(다른 갈래가 받으면 무시하지 않고 거부)
    if p.alarm_points is not None:
        if not official:
            plan.fail(
                "params.alarm_shares",
                "param_invalid",
                "alarm_points(C 경보 지점)는 공식 지시 출발 갈래만 받습니다 — 이 run 은 기반 출발·학습 곡선 출발입니다(sft.md §12)",
            )
        for m in SG.alarm_shares_problems(p.alarm_points, None):
            plan.fail("params.alarm_shares", "param_invalid", m)
    elif command == "train-part" or have:
        plan.fail(
            "params.alarm_shares",
            "param_invalid",
            "조각 학습(train-part · 이음 넷을 받은 train)은 alarm_points(config sft.alarm.instruct_start.eval_points_share)가 필요합니다",
        )
    if have and p.alarm_judge is None:
        plan.fail(
            "params.alarm_shares",
            "param_value_missing",
            "이음 넷을 받은 조각은 판정 설정 alarm_judge(config sft.alarm.instruct_start.drop_pp·ci_excludes_zero·acknowledged_until_share)가 필요합니다",
        )
    # inputs.pilot_triplet — 파일럿 셋은 함께
    pl = [k for k in SG.PILOT if getattr(p, k) is not None]
    if pl and len(pl) != len(SG.PILOT):
        plan.fail(
            "inputs.pilot_triplet",
            "input_invalid",
            f"파일럿 셋({', '.join(SG.PILOT)})은 함께 받습니다 — 받은 것 {pl}",
        )
    if pl and p.pilot_gate is None:
        plan.fail(
            "inputs.pilot_triplet",
            "param_value_missing",
            "파일럿 셋을 받은 run 은 확인 설정 pilot_gate(config sft.alarm.base_start_pilot.exam_gap_pp·acknowledged_pilot)가 필요합니다",
        )


def _span_s4(plan: Plan, p: SftParams, command: str) -> None:
    """이번 run 의 걸음 구간(sft.md §8.1 ① — 조각 끝은 입력으로): 이음 없음 = 1 부터, 있음 = resume step + 1 부터 · train-part 끝 = 다음 경보 지점,
    train 끝 = T(이음을 받았으면 resume 이 마지막 경보 지점이어야 — 남은 지점이 있으면 train-part 로) · 표본이면 시작에서 limit 걸음까지."""
    T = plan.steps_total
    if p.alarm_points is not None:
        for m in SG.alarm_shares_problems(p.alarm_points, T):
            plan.fail("params.alarm_shares", "param_invalid", m)
    if any(f.item == "params.alarm_shares" for f in plan.failures):
        return
    shares = list(p.alarm_points or [])
    plan.point_steps = [SG.point_step(x, T) for x in shares]
    st = plan.state_doc
    idx = 0
    if st is not None:
        us = st.get("until_share")
        if us not in shares:
            plan.fail(
                "edges.resume_same",
                "resume_mismatch",
                f"이어 받은 상태의 until_share {us!r} 가 이 run 의 경보 지점 {shares} 에 없습니다 — 같은 사슬의 앞 조각 상태를 묶습니다",
            )
            return
        idx = shares.index(us) + 1
        plan.first_step = int(st["step"]) + 1
    if command == "train-part":
        if idx >= len(shares):
            plan.fail(
                "inputs.alarm_quad",
                "param_invalid",
                f"마지막 경보 지점({shares[-1] if shares else None}) 뒤는 train 으로 돕니다(train-part 는 다음 경보 지점까지 — sft.md §8.1 ①)",
            )
            return
        plan.until_share = shares[idx]
        last = plan.point_steps[idx]
    else:
        if st is not None and idx < len(shares):
            plan.fail(
                "inputs.alarm_quad",
                "param_invalid",
                f"이어 받은 상태(지점 {st.get('until_share')}) 뒤에 경보 지점 {shares[idx:]} 이 남아 있습니다 — 다음 조각은 train-part 로"
                "(train 은 마지막 지점부터 끝까지)",
            )
            return
        last = T
    plan.steps_run = min(last, plan.first_step - 1 + p.limit) if p.limit else last
    if plan.steps_run < plan.first_step:
        plan.fail(
            "params.schedule",
            "param_invalid",
            f"이번 run 에 학습할 걸음이 없습니다({plan.first_step}…{plan.steps_run})",
        )


def save_epoch_step(save_epoch: int, used: int, per_step: int) -> int:
    """바퀴 끝 걸음 s_e = save_epoch × ⌊쓴 기록 ÷ 걸음당 기록⌋(sft.md §42.22 ② — 바퀴 끝 나머지 버림, §5 와 같은 경계 · 반올림 없음)."""
    return save_epoch * (used // per_step)


def _save_point_s4(plan: Plan, p: SftParams, used: int, per_step: int) -> None:
    """params.save_epoch 의 나머지 — 저장 걸음이 이번 run 의 걸음 구간 안인가(sft.md §42.22 ② · 재개·표본).
    이음 조각이 그 바퀴 끝을 이미 지나 시작하면 저장점을 낼 수 없음 → param_invalid. 표본(limit)이 바퀴 끝에 못 미치면 limit 걸음에서 저장(reached = false)."""
    if plan.steps_run < plan.first_step or any(
        f.item in ("params.alarm_shares", "inputs.alarm_quad", "edges.resume_same")
        for f in plan.failures
    ):
        return
    assert p.save_epoch is not None
    se = save_epoch_step(p.save_epoch, used, per_step)
    plan.save_epoch_step = se
    if se < plan.first_step:
        plan.fail(
            "params.save_epoch",
            "param_invalid",
            f"저장 걸음 {se}(바퀴 {p.save_epoch} 끝)이 이번 run 의 첫 걸음 {plan.first_step} 보다 앞입니다 — 이어 받은 상태가 그 바퀴 끝을 이미 지났습니다(sft.md §42.22)",
        )
        return
    if p.limit is not None:
        plan.save_reached = se <= plan.steps_run
    plan.save_step = min(se, plan.steps_run)


def _results_of(
    plan: Plan, role: str
) -> list[tuple[str, dict[str, Any], list[dict[str, Any]]]] | None:
    """제어 입력 결과 묶음(이름, bundle, rows) — 읽지 못하면 실패를 적고 None."""
    out = []
    for d, m in plan.control_lists.get(role, []):
        bd, rows, probs = SG.read_results(d)
        if probs:
            plan.fail(
                "inputs.types", "input_invalid", f"{role} {m.get('name')}: " + "; ".join(probs[:3])
            )
            return None
        out.append((str(m.get("name")), bd, rows))
    return out


def _alarm_s4(plan: Plan, p: SftParams) -> None:
    """edges.alarm_same · alarm.drop(sft.md §8.1 ②·§13)."""
    st = plan.state_doc
    assert st is not None
    ad = plan.control_dirs["alarm_model"]
    am = plan.control_lists["alarm_model"][0][1]
    try:
        ameta = _json(ad / "checkpoint.json")
    except (OSError, ValueError) as e:
        plan.fail(
            "edges.alarm_same",
            "alarm_mismatch",
            f"alarm_model 의 checkpoint.json 을 읽지 못함 — {e}",
        )
        return
    tr = ameta.get("training") or {}
    why = []
    if tr.get("segment_key") != st.get("segment_key") or ameta.get("step") != st.get("step"):
        why.append(
            f"alarm_model 이 이어 받은 상태와 같은 조각의 지점이 아님(segment_key·step {str(tr.get('segment_key'))[:12]}·{ameta.get('step')} ≠ "
            f"{str(st.get('segment_key'))[:12]}·{st.get('step')})"
        )
    pr = _results_of(plan, "alarm_results")
    rf = _results_of(plan, "alarm_reference")
    if pr is None or rf is None:
        return
    why += SG.pair_problems(
        [(n, b) for n, b, _ in pr],
        [(n, b) for n, b, _ in rf],
        a_model=am.get("content_id"),
        b_model=init_cid(p),
        a_label="alarm_results",
        b_label="alarm_reference",
    )
    if why:
        plan.fail("edges.alarm_same", "alarm_mismatch", "; ".join(why))
        return
    step = int(st["step"])
    pt = SG.drop_point([(b, r) for _, b, r in pr], [(b, r) for _, b, r in rf], step)
    probe_prev = (st.get("probe") or {}).get("drop_pp")
    # measure — 입력에서 정해지는 측정값만(문턱·판정·인정은 아래 logs 칸)
    plan.alarm_check = {
        "share": st["until_share"],
        "step": step,
        "start_avg": pt["start_avg"],
        "point_avg": pt["point_avg"],
        "drop_pp": pt["drop_pp"],
        "ci": pt["ci"],
        "by_bench": pt["by_bench"],
        "probe_drop_pp": probe_prev,
    }
    if (
        pt["drop_pp"] is None
    ):  # 〔판 4 — S4 질문 6〕 짝지을 문항 없음 = 판정 불가(edges.alarm_same 의 한 줄 — sft.md §13·§16)
        plan.fail(
            "edges.alarm_same",
            "alarm_mismatch",
            "두 결과에 같은 문항(item_id)이 하나도 없어 판정할 수 없습니다 — 두 결과가 같은 평가 묶음을 잰 것인지 확인합니다",
        )
        return
    assert p.alarm_judge is not None
    j = p.alarm_judge
    hit = SG.alarmed(pt, j.model_dump())
    ack = j.acknowledged_until_share
    acked = ack is not None and float(st["until_share"]) <= ack
    plan.alarm_judgment = {
        "share": st["until_share"],
        "drop_pp_threshold": j.drop_pp,
        "ci_excludes_zero": j.ci_excludes_zero,
        "acknowledged_until_share": ack,
        "alarm": hit,
        "acknowledged": bool(hit and acked),
        "stopped": bool(hit and not acked),
        "note": "정식 멈춤 판정(sft.md §8.1 ②) — 문턱·인정은 실행 열쇠 밖(alarm_judge)이라 measure 가 아니라 logs",
    }
    if hit and not acked:
        by = "; ".join(
            f"{b} {v['base'] * 100:.1f}→{v['acc'] * 100:.1f}%" for b, v in pt["by_bench"].items()
        )
        lo, hi = pt["ci"]
        ps = "없음" if probe_prev is None else f"{probe_prev:.2f}%p"
        plan.fail(
            "alarm.drop",
            "sft_forgetting_alarm",
            f"진행 {st['until_share']} 지점 모델의 일반 능력(생성 채점 평균)이 출발보다 {pt['drop_pp']:.2f}%p 낮습니다"
            f"(구간 {lo:.2f}, {hi:.2f} · 벤치별 {by} · 학습 안 조기 신호 {ps}). 다음 조각을 시작하지 않았습니다. "
            f"계속하려면 config.local.yaml 에 sft.alarm.instruct_start.acknowledged_until_share: {st['until_share']} 을 적고 같은 단계를, "
            "멈추려면 학습률 등을 바꿔 새로 돌립니다",
        )


DOMAIN_MISMATCH_HEAD = "경찰 상승 짝 — "


def domain_gain(
    point: list[tuple[dict[str, Any], list[dict[str, Any]]]],
    ref: list[tuple[dict[str, Any], list[dict[str, Any]]]],
    step: int,
) -> dict[str, Any]:
    """measure sft.alarm_check.domain(sft.md §8.1 ⑤) — 감시 하락과 같은 계산(segment.drop_point — 벤치마다 문항 짝 · 벤치 단순 평균 · 같은 재표집)을
    상승 방향으로 읽음: gain_pp = 지점 − 출발(%p) = −drop_pp · gain_rel = 지점 ÷ 출발 − 1(출발 0 이면 null) · ci = 상승의 95% 구간(하락 구간을 뒤집음) ·
    questions = 짝 문항 수. 문턱·판정 낱말 없음(§8.1 ④)."""
    pt = SG.drop_point(point, ref, step)
    lo_hi = pt["ci"]
    s0, s1 = pt["start_avg"], pt["point_avg"]
    return {
        "start_acc": s0,
        "point_acc": s1,
        # 0.0 − x: 부호 뒤집기에서 −0.0 이 measure 에 찍히지 않게
        "gain_pp": 0.0 - pt["drop_pp"] if pt["drop_pp"] is not None else None,
        "gain_rel": (s1 / s0 - 1) if s0 and s1 is not None else None,
        "ci": [0.0 - lo_hi[1], 0.0 - lo_hi[0]] if lo_hi is not None else None,
        "questions": sum(v["questions"] for v in pt["by_bench"].values()),
    }


def _domain_s4(plan: Plan, p: SftParams) -> None:
    """edges.domain_same(sft.md §8.1 ⑤ — edges.alarm_same 과 같은 짝 함수: 모델 = alarm_model · 출발 = init · 묶음 집합 · render-7·생각 끔·추출 규칙·생성 설정 ·
    뺀 문항 · 짝 문항 ≥ 1) → 어기면 alarm_mismatch(머리 「경찰 상승 짝 —」). 맞으면 measure sft.alarm_check.domain · logs alarm_judgment 의 같은 줄.
    멈춤 판정(alarm.drop)·인정과 무관(보고만)."""
    st = plan.state_doc
    assert st is not None
    am = plan.control_lists["alarm_model"][0][1]
    pr = _results_of(plan, "domain_results")
    rf = _results_of(plan, "domain_reference")
    if pr is None or rf is None:
        return
    why = SG.pair_problems(
        [(n, b) for n, b, _ in pr],
        [(n, b) for n, b, _ in rf],
        a_model=am.get("content_id"),
        b_model=init_cid(p),
        a_label="domain_results",
        b_label="domain_reference",
    )
    dom = domain_gain([(b, r) for _, b, r in pr], [(b, r) for _, b, r in rf], int(st["step"]))
    if not why and dom["gain_pp"] is None:
        why.append(
            "두 결과에 같은 문항(item_id)이 하나도 없어 상승을 셀 수 없습니다 — 두 결과가 같은 평가 묶음을 잰 것인지 확인합니다"
        )
    if why:
        plan.fail("edges.domain_same", "alarm_mismatch", DOMAIN_MISMATCH_HEAD + "; ".join(why))
        return
    if plan.alarm_check is not None:
        plan.alarm_check["domain"] = dom
    if plan.alarm_judgment is not None:
        plan.alarm_judgment["domain"] = {
            **dom,
            "note": "같은 지점의 개발 기출 299 생성 채점 — 경찰 상승(보고만 · 멈춤 판정·인정과 무관, sft.md §8.1 ⑤)",
        }


#: 평가 조건 대조 표(sft.md §42.17 — 규칙 이름 evcond-1, 정본 = 계약 표). 「필수 같음」 칸 = (갈래, 이름, 읽는 파일, 경로).
EVCOND_RULE = "evcond-1"
EVCOND_REQUIRED: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
    ("묶음", "bundle.eval_suite_content_id", "bundle", ("eval_suite_content_id",)),
    ("묶음", "bundle.dropped_items", "bundle", ("dropped_items",)),
    ("묶음", "measures eval.ledger.in", "measures", ("eval.ledger", "in")),
    ("묶음", "measures eval.ledger.out", "measures", ("eval.ledger", "out")),
    ("렌더", "bundle.render.id", "bundle", ("render", "id")),
    ("렌더", "bundle.render.ans_inst_sha256", "bundle", ("render", "ans_inst_sha256")),
    ("렌더", "bundle.render.chat_template_sha256", "bundle", ("render", "chat_template_sha256")),
    ("렌더", "bundle.render.thinking.mode", "bundle", ("render", "thinking", "mode")),
    ("렌더", "bundle.render.thinking.method", "bundle", ("render", "thinking", "method")),
    ("렌더", "bundle.render.thinking.value", "bundle", ("render", "thinking", "value")),
    ("렌더", "measures eval.fewshot", "measures", ("eval.fewshot",)),
    ("추출·채점", "bundle.extract_ref", "bundle", ("extract_ref",)),
    ("추출·채점", "bundle.harness_version", "bundle", ("harness_version",)),
    ("추출·채점", "bundle.chance", "bundle", ("chance",)),
    ("생성", "bundle.gen_config.max_tokens", "bundle", ("gen_config", "max_tokens")),
    ("생성", "bundle.gen_config.temperature", "bundle", ("gen_config", "temperature")),
    ("생성", "bundle.gen_config.seed", "bundle", ("gen_config", "seed")),
    ("생성", "bundle.seeds", "bundle", ("seeds",)),
    ("엔진 적용값", "measures eval.determinism.engine", "measures", ("eval.determinism", "engine")),
    ("엔진 적용값", "measures eval.determinism.batch", "measures", ("eval.determinism", "batch")),
    (
        "엔진 적용값",
        "measures eval.determinism.tensor_parallel",
        "measures",
        ("eval.determinism", "tensor_parallel"),
    ),
    (
        "엔진 적용값",
        "measures eval.determinism.prefix_caching",
        "measures",
        ("eval.determinism", "prefix_caching"),
    ),
    (
        "엔진 적용값",
        "measures eval.determinism.batch_invariant",
        "measures",
        ("eval.determinism", "batch_invariant"),
    ),
    (
        "엔진 적용값",
        "measures eval.determinism.turn_end_stop.id",
        "measures",
        ("eval.determinism", "turn_end_stop", "id"),
    ),
    (
        "엔진 적용값",
        "manifest producer.engine_versions",
        "manifest",
        ("producer", "engine_versions"),
    ),
    ("토크나이저", "manifest tokenizer_line", "manifest", ("tokenizer_line",)),
)
#: 「보고」 칸(멈춤 아님 — §42.6): 생성 채점 결과 꼴의 과제별 몫과 문항 수
EVCOND_REPORT_RATES = (
    "extract_fail_rate",
    "truncated_rate",
    "abstain_rate",
    "fallback_rate",
    "multi_rate",
)
#: 「보고」 칸 — 엔진 설정 방식(〔정정 2026-11-30 · D2-0837〕 §42.17: 대조하지 않고 정규화 뒤 값을 보고만). 칸 없음 = 기본값
EVCOND_REPORT_ENGINE = (
    ("batch_invariant_policy", "required"),
    ("batch_invariant_reason", None),
)
_ABSENT = object()


def evcond_normalized(doc: dict[str, Any]) -> dict[str, Any]:
    """칸 없음 정규화(sft.md §42.17 〔정정 2026-11-30 · D2-0837〕 — 대조 전에 두 쪽 모두): eval.determinism 의 ⓐ batch_invariant_policy·
    batch_invariant_reason 칸 없음 = "required"·null(보고 칸) ⓑ turn_end_stop 칸 없음 = null(→ turn_end_stop.id 는 null 로 대조 — 한쪽만 있으면 어긋남)
    ⓒ batch_invariant 는 정규화하지 않음(칸 없음 = 어긋남 — evcond_problems 가 봄). 받은 문서는 바꾸지 않고 사본을 돌려줌."""
    out = dict(doc)
    meas = dict(out.get("measures") or {})
    det = dict(meas.get("eval.determinism") or {})
    for k, v in EVCOND_REPORT_ENGINE:
        det.setdefault(k, v)
    if "turn_end_stop" not in det:
        det["turn_end_stop"] = {"id": None}
    meas["eval.determinism"] = det
    out["measures"] = meas
    return out


def _dig(doc: Any, path: tuple[str, ...]) -> Any:
    cur = doc
    for k in path:
        if not isinstance(cur, dict) or k not in cur:
            return _ABSENT
        cur = cur[k]
    return cur


def _eval_docs(d: Path, m: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {"manifest": m}
    for name, f in (("bundle", "bundle.json"), ("measures", M.MEASURES_NAME)):
        try:
            out[name] = _json(d / f)
        except (OSError, ValueError):
            out[name] = {}
    return out


def evcond_problems(
    a: list[tuple[Path, dict[str, Any]]],
    b: list[tuple[Path, dict[str, Any]]],
    *,
    a_bos_dir: Path | None,
    b_bos_dir: Path | None,
) -> list[str]:
    """평가 조건 대조 evcond-1(sft.md §42.17): 같은 묶음(eval_suite_content_id)을 잰 두 생성 채점 결과마다 칸 없음 정규화(evcond_normalized) 뒤
    「필수 같음」 칸을 모두 대조하고, 두 모델의 checkpoint.json bos.prefix_ids 를 대조. 어긋난 칸 이름을 모두 적음(보고 칸 — 추출 실패율·엔진 설정 방식은 보지 않음).
    정규화 규칙 밖 칸이 두 쪽 모두 없으면 같음(없음끼리) — 다만 batch_invariant 는 칸이 없으면 어긋남(정규화하지 않는 칸, 정정 D2-0837)."""
    probs: list[str] = []
    da = {str(_eval_docs(d, m)["bundle"].get("eval_suite_content_id")): (d, m) for d, m in a}
    db = {str(_eval_docs(d, m)["bundle"].get("eval_suite_content_id")): (d, m) for d, m in b}
    for s in sorted(set(da) & set(db)):
        xa, xb = evcond_normalized(_eval_docs(*da[s])), evcond_normalized(_eval_docs(*db[s]))
        diff = [
            name
            for _g, name, f, path in EVCOND_REQUIRED
            if _dig(xa[f], path) != _dig(xb[f], path)
            or (path[-1] == "batch_invariant" and _dig(xa[f], path) is _ABSENT)
        ]
        if diff:
            probs.append(
                f"{EVCOND_RULE}: 묶음 {s.split(':')[-1][:8]} 의 평가 조건이 두 쪽에서 다름 — {', '.join(diff)}"
                f"({da[s][1].get('name')} ↔ {db[s][1].get('name')})"
            )
    bos = []
    for d in (a_bos_dir, b_bos_dir):
        try:
            bos.append(
                (_json(d / "checkpoint.json").get("bos") or {}).get("prefix_ids") if d else _ABSENT
            )
        except (OSError, ValueError):
            bos.append(_ABSENT)
    if bos[0] is _ABSENT or bos[1] is _ABSENT or bos[0] != bos[1]:
        show = ["(읽지 못함)" if x is _ABSENT else x for x in bos]
        probs.append(
            f"{EVCOND_RULE}: 두 모델의 BOS 접두가 다름(checkpoint.json bos.prefix_ids — 파일럿 {show[0]} ↔ 기준 {show[1]})"
        )
    return probs


def gen_rates(lst: list[tuple[Path, dict[str, Any]]]) -> dict[str, Any]:
    """생성 채점 결과 묶음들의 추출 실패율·길이 상한 도달률 등(measures eval.generation.by_task.* — 문항 수 가중 평균) · 문항 수(eval.n 합). 보고만."""
    tot: dict[str, float] = dict.fromkeys(EVCOND_REPORT_RATES, 0.0)
    seen: dict[str, int] = dict.fromkeys(EVCOND_REPORT_RATES, 0)
    n_all = 0
    engine: list[dict[str, Any]] = []
    for d, m in lst:
        doc = _eval_docs(d, m)
        meas = doc["measures"]
        det = evcond_normalized(doc)["measures"]["eval.determinism"]
        engine.append({"name": m.get("name"), **{k: det.get(k) for k, _v in EVCOND_REPORT_ENGINE}})
        by = ((meas.get("eval.generation") or {}).get("by_task")) or {}
        for v in by.values():
            n = int((v or {}).get("n") or 0)
            for k in EVCOND_REPORT_RATES:
                if isinstance((v or {}).get(k), int | float) and n:
                    tot[k] += float(v[k]) * n
                    seen[k] += n
        if isinstance(meas.get("eval.n"), int):
            n_all += int(meas["eval.n"])
    return {
        **{k: (round(tot[k] / seen[k], 6) if seen[k] else None) for k in EVCOND_REPORT_RATES},
        "n": n_all or None,
        # 엔진 설정 방식(보고 칸 — 정규화 뒤 값, §42.17 〔정정 D2-0837〕)
        "engine_setting": engine,
    }


def _pilot_s4(plan: Plan, p: SftParams) -> None:
    """edges.pilot_same · edges.reference_is_pair · pilot.gap(sft.md §8.2)."""
    cs = p.chat_source.content_id if p.chat_source else None
    pd = plan.control_dirs["pilot_model"]
    pm = plan.control_lists["pilot_model"][0][1]
    why = []
    try:
        pmeta = _json(pd / "checkpoint.json")
    except (OSError, ValueError) as e:
        pmeta = {}
        why.append(f"pilot_model 의 checkpoint.json 을 읽지 못함 — {e}")
    tr = pmeta.get("training") or {}
    if tr.get("records") != p.records.content_id:
        why.append("파일럿 records(학습 자료)가 이 run 과 다름")
    if (pmeta.get("init") or {}).get("from_content_id") != init_cid(p):
        why.append("파일럿 init(출발)이 이 run 과 다름")
    if tr.get("chat_source") != cs:
        why.append("파일럿 chat_source(틀 출처)가 이 run 과 다름")
    if tr.get("pilot_digest") != pilot_digest(p):
        why.append("파일럿 대조 열쇠 pilot_digest(records_share·seed 를 뺀 학습 설정)가 다름")
    pr = _results_of(plan, "pilot_results")
    rf = _results_of(plan, "reference_results")
    if pr is None or rf is None:
        return
    # 〔판 2 — sft.md §13 표 · §42.17〕 결과 짝(파일럿 채점 ↔ 기준 채점) 문제는 항목 edges.reference_is_pair 로 따로 적음(오류 이름은 같은 pilot_mismatch)
    pair: list[str] = []
    if cs is None:
        pair.append(
            "이 run 에 chat_source(짝 공식 지시 모델)가 없어 비교 결과의 짝을 확인할 수 없습니다 — 파일럿 확인은 기반 출발 본 학습만"
        )
    pair += SG.pair_problems(
        [(n, b) for n, b, _ in pr],
        [(n, b) for n, b, _ in rf],
        a_model=pm.get("content_id"),
        b_model=cs,
        a_label="pilot_results",
        b_label="reference_results",
    )
    # 〔판 2 — §42.17 evcond-1〕 edges.reference_is_pair 대조 칸 = 표의 「필수 같음」 전부(같은 묶음끼리 짝) + 두 모델 BOS 접두
    # (짝 검사 문제가 있어도 함께 — 어긋난 칸을 하위 이름까지 모두 적음, pilot_mismatch 문구의 <어긋난 칸>)
    pair += evcond_problems(
        plan.control_lists["pilot_results"],
        plan.control_lists["reference_results"],
        a_bos_dir=pd,
        b_bos_dir=plan.src_dir if cs is not None else None,
    )
    if why:
        plan.fail("edges.pilot_same", "pilot_mismatch", "; ".join(why))
    if pair:
        plan.fail("edges.reference_is_pair", "pilot_mismatch", "; ".join(pair))
    if why or pair:
        return
    plan.pilot_report = {
        "rule": EVCOND_RULE,
        "pilot": gen_rates(plan.control_lists["pilot_results"]),
        "reference": gen_rates(plan.control_lists["reference_results"]),
        "note": "생성 채점 짝의 추출 실패율·길이 상한 도달률(문항 수 가중 평균 — 판정 밖 보고, sft.md §42.6 비교 기준)",
    }
    a0 = SG.pooled_accuracy([(b, r) for _, b, r in rf])
    pa = SG.pooled_accuracy([(b, r) for _, b, r in pr])
    gap = None if a0 is None or pa is None else (a0 - pa) * 100
    plan.pilot_gap = {"pilot": pa, "reference": a0, "gap_pp": gap}
    assert p.pilot_gate is not None
    g = p.pilot_gate
    tag = str(pm.get("content_id")).split(":")[-1][:12]
    over = SG.over(gap, g.exam_gap_pp)
    acked = g.acknowledged_pilot == tag
    plan.pilot_judgment = {
        "exam_gap_pp_threshold": g.exam_gap_pp,
        "acknowledged_pilot": g.acknowledged_pilot,
        "pilot_tag": tag,
        "over": over,
        "acknowledged": bool(over and acked),
        "stopped": bool(over and not acked),
        "note": "파일럿 확인(sft.md §8.2) — 문턱·인정은 실행 열쇠 밖(pilot_gate)이라 measure 가 아니라 logs",
    }
    if over and not acked:
        plan.fail(
            "pilot.gap",
            "sft_pilot_gap",
            f"5% 파일럿의 개발 기출이 공식 지시 모델보다 {gap:.2f}%p 낮습니다(기준 {g.exam_gap_pp}%p). 레시피를 바꿀지 그대로 갈지 정한 뒤, "
            f"그대로 가려면 config.local.yaml 에 sft.alarm.base_start_pilot.acknowledged_pilot: {tag} 를 적습니다",
        )


def _edges_s4(plan: Plan, p: SftParams, command: str) -> None:
    """edges.resume_same · edges.alarm_same · alarm.drop · edges.pilot_same · edges.reference_is_pair · pilot.gap(sft.md §8·§9·§13).
    앞 검사에서 실패가 있으면 돌지 않음(판정은 대조가 모두 맞은 입력에서만)."""
    if plan.failures:
        return
    st = plan.state_doc
    if st is not None:
        mine = {
            "records": p.records.content_id,
            "init": init_cid(p),
            "chat_source": p.chat_source.content_id if p.chat_source else None,
            "params_digest": params_digest(p),
            "num_gpus": p.num_gpus,
            "steps": plan.steps_total,
        }
        diff = [f"{k}({st.get(k)!r} ≠ 이 run {v!r})" for k, v in mine.items() if st.get(k) != v]
        if diff:
            plan.fail(
                "edges.resume_same",
                "resume_mismatch",
                "이어 받은 학습 상태가 이 단계와 다른 자료·출발·설정·장 수로 만든 것입니다 — 다른 칸: "
                + "; ".join(diff),
            )
            return
        if plan.control_dirs.get("alarm_model") is not None:
            _alarm_s4(plan, p)
            if plan.control_lists.get("domain_results") is not None:
                _domain_s4(plan, p)
    if plan.control_dirs.get("pilot_model") is not None:
        _pilot_s4(plan, p)


#: 모델 모양에서 빼는 칸 — 저장 흔적(어느 transformers 판·어느 경로로 저장했나)과 추론 실행 손잡이. 가중치 꼴·계산 꼴을 바꾸지 않음(감사 QW1, sft.md §36)
SHAPE_DROP_KEYS = frozenset(
    {
        "transformers_version",  # 저장한 라이브러리 판(반입 4.51.0 ↔ 학습 이미지 5.19.0 — 실측)
        "_name_or_path",  # 저장 경로
        "_commit_hash",
        "_attn_implementation_autoset",
        "use_cache",  # 생성 때 KV 캐시 손잡이 — 학습 순전파는 늘 use_cache=False
    }
)
#: 값이 null 이면 칸 없음과 같게 보는 칸 — 5 저장기가 null 로 적어 넣는 칸만(실측: pad_token_id·bos_token_id). 나머지 칸의 null 은 남김
SHAPE_NULL_AS_ABSENT = frozenset({"pad_token_id", "bos_token_id", "eos_token_id"})
#: 회전 위치 부호화 칸 — transformers 4 는 rope_theta·rope_scaling·partial_rotary_factor 를 맨 위에, 5 는 rope_parameters 한 덩이에 둠(실측). 하나로 모음
_ROPE_TOP_KEYS = ("rope_theta", "rope_scaling", "rope_parameters", "partial_rotary_factor")


def _shape_num(v: Any) -> Any:
    """정수 값 실수(1000000.0)를 정수로 — 저장기가 숫자 꼴만 바꾼 경우를 같게 봄."""
    return int(v) if isinstance(v, float) and v.is_integer() else v


def _shape_value(v: Any) -> Any:
    if isinstance(v, dict):
        return model_shape(v)
    if isinstance(v, list):
        return [_shape_value(x) for x in v]
    return _shape_num(v)


def _rope_of(cfg: dict[str, Any]) -> dict[str, Any] | None:
    """rope 칸 한 꼴: {rope_theta, rope_type, …}. 5 꼴(rope_parameters)이 있으면 그것을 바탕으로, 없으면 4 꼴(rope_scaling + 맨 위 rope_theta).
    맨 위 partial_rotary_factor 는 덩이에 없을 때만 넣음(5 저장기가 덩이 값을 맨 위에 베껴 둠 — Qwen3.5 실측). type → rope_type, 없으면 default."""
    base = cfg.get("rope_parameters")
    if not isinstance(base, dict):
        base = cfg.get("rope_scaling")
    r = dict(base) if isinstance(base, dict) else {}
    if "type" in r and "rope_type" not in r:
        r["rope_type"] = r.pop("type")
    for k in ("rope_theta", "partial_rotary_factor"):
        if cfg.get(k) is not None and r.get(k) is None:
            r[k] = cfg[k]
    if not r:
        return None
    r.setdefault("rope_type", "default")
    return {k: _shape_value(v) for k, v in sorted(r.items()) if v is not None}


def model_shape(cfg: dict[str, Any]) -> dict[str, Any]:
    """config.json 의 뜻 있는 모양(감사 QW1 — sft.md §36). 빼는 칸 목록 방식: 모르는 새 칸은 모양에 남아 어긋남 쪽으로 틀림(점검을 다시 돌리면 풀림 — 다른 모양을
    같다고 받는 쪽보다 안전). 정규화: ① 저장 흔적 칸 뺌(SHAPE_DROP_KEYS) ② null = 칸 없음은 5 저장기가 null 로 적는 칸(SHAPE_NULL_AS_ABSENT)과 미닫이 창을 끈 구조의 sliding_window 만 — 다른 칸의 null 은 클래스 기본값과 다를 수 있어 남김(독립 검증 반례 A)
    ③ torch_dtype(4) · dtype(5) → dtype 하나 ④ rope 칸 → rope 한 덩이(_rope_of) ⑤ layer_types 가 모두 full_attention 이고 미닫이 창이 꺼졌으면(use_sliding_window false 또는 sliding_window null — 반례 B·C) 뺌(5 저장기가 미닫이 창 없는
    구조에 기본값을 펼쳐 적음 — 8B 실측; 다른 값이 섞이면 그대로 남음) ⑥ 정수 값 실수 → 정수. text_config 같은 안쪽 덩이도 같은 규칙."""
    out: dict[str, Any] = {}
    no_window = cfg.get("use_sliding_window") is False
    for k, v in cfg.items():
        if k in SHAPE_DROP_KEYS or k in _ROPE_TOP_KEYS or k in ("torch_dtype", "dtype"):
            continue
        if v is None and (k in SHAPE_NULL_AS_ABSENT or (k == "sliding_window" and no_window)):
            continue
        if (
            k == "layer_types"
            and isinstance(v, list)
            and all(x == "full_attention" for x in v)
            and (no_window or ("sliding_window" in cfg and cfg["sliding_window"] is None))
        ):
            continue
        out[k] = _shape_value(v)
    dt = cfg.get("dtype") if cfg.get("dtype") is not None else cfg.get("torch_dtype")
    if dt is not None:
        out["dtype"] = dt
    rope = _rope_of(cfg)
    if rope is not None:
        out["rope"] = rope
    return dict(sorted(out.items()))


def model_config_sha256(init_dir: Path) -> str | None:
    """init model/config.json 의 모델 모양(model_shape) 정규 JSON sha256 — 바이트가 아님(감사 QW1: cpt 가 다른 transformers 판으로 다시 저장한 config 도
    같은 모양이면 같음). 파일이 없으면 None, JSON 이 아니면 그대로 오류."""
    f = init_dir / "model" / "config.json"
    if not f.is_file():
        return None
    shape = model_shape(json.loads(f.read_text(encoding="utf-8")))
    blob = json.dumps(shape, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "sha256:" + hashlib.sha256(blob.encode("utf-8")).hexdigest()


def equipment_of(p: SftParams, plan: Plan) -> dict[str, Any]:
    """report.json equipment · edges.preflight_same 의 대조 칸(sft.md §11): init 의 model/config.json sha256(모델 모양 — CPT 산출끼리 같으면 같은
    점검을 씀) · 틀 출처 tokenizer_line · seq_len·records_per_step·num_gpus·training_method·lora·fused_loss·activation_checkpointing·dtype."""
    assert plan.init_dir is not None
    return {
        "model_config_sha256": model_config_sha256(plan.init_dir),
        "tokenizer_line": plan.src_m.get("tokenizer_line"),
        "seq_len": p.seq_len,
        "records_per_step": p.records_per_step,
        "num_gpus": p.num_gpus,
        "training_method": p.training_method,
        "lora": p.lora.model_dump(mode="json") if p.lora is not None else None,
        "fused_loss": p.memory.fused_loss,
        "activation_checkpointing": p.memory.activation_checkpointing,
        "dtype": DTYPE,
        # 〔판 2 — §42.5〕 기본값(bitwise)이 아닐 때만 적음(칸 없음 = bitwise — 기본 점검 report 바이트 불변, cpt.md §15.40 ③ 과 같은 꼴)
        **({"kernel_determinism": _kd(p)} if _kd(p) != KERNEL_DEFAULT else {}),
        # 〔S-full — §42.31 판 1.1〕 분할을 받았을 때만 적음(칸 없음 = 분할 없음 — 기존 점검 report 바이트 불변)
        **({"split": _split_cid(p)} if _split_cid(p) is not None else {}),
    }


def _split_cid(p: Any) -> str | None:
    """받은 분할의 content_id — 없으면 None(파라미터 꼴만 흉내 낸 대역도 받게 getattr)."""
    sp = getattr(p, "split", None)
    return sp.content_id if sp is not None else None


#: kernel_determinism 기본값 — report.json equipment 에 칸이 없으면 이 값(sft.md §42.5)
KERNEL_DEFAULT = "bitwise"
#: 장비 쪽 선택 칸(기본값이 아닐 때만 report 에 있음)
PREFLIGHT_EQUIPMENT_OPTIONAL = ("kernel_determinism", "split")


def kernel_deterministic(p: SftParams) -> bool:
    """실제 결정 조건 ②~④ 를 켤지 = kernel_determinism == bitwise **그리고** 시험 손잡이 PMODEL_SFT_BREAK ≠ nondeterministic(sft.md §42.5 · cpt.md §15.40 ①).
    ①(cuBLAS 작업 공간)은 `__main__` 이 손잡이만 보고 정함 — tolerance 여도 켜진 채(순위 프로세스는 부모 env 를 물려받음)."""
    return _kd(p) == KERNEL_DEFAULT and not knobs.nondeterministic()


def _kd(p: Any) -> str:
    """kernel_determinism 값 — 칸 없음 = bitwise(파라미터 꼴만 흉내 낸 대역도 회차 전 칸 그대로 받게 — cpt equipment_of 와 같은 규칙)."""
    return str(getattr(p, "kernel_determinism", KERNEL_DEFAULT))


def preflight_same_problems(pdir: Path, p: SftParams, plan: Plan) -> list[str]:
    """edges.preflight_same(sft.md §11) — 승인된 점검 report.json 의 inputs.records = 이 run 의 records content_id, equipment = 이 run 의 대조 칸.
    다른 칸을 메시지에 모두 적음(회복 = 같은 설정으로 preflight 를 다시 돌려 승인). init content_id 는 대조하지 않음(모델 모양으로 — 계약)."""
    try:
        rep = _json(pdir / "report.json")
    except (OSError, ValueError) as e:
        return [f"승인된 점검의 report.json 을 읽지 못함 — {e}"]
    if plan.init_dir is None:
        return []
    diff = []
    if (rep.get("inputs") or {}).get("records") != p.records.content_id:
        diff.append("records(학습 자료 content_id)")
    got = rep.get("equipment") or {}
    mine = equipment_of(p, plan)
    for k in PREFLIGHT_EQUIPMENT:
        if k not in got or got.get(k) != mine[k]:  # 칸이 빠진 점검은 null 과 같다고 보지 않음
            diff.append(f"{k}({got.get(k)!r} ≠ 이 run {mine[k]!r})")
    kd_got = got.get("kernel_determinism", KERNEL_DEFAULT)  # 칸 없음 = bitwise(§42.5)
    if kd_got != _kd(p):
        diff.append(f"kernel_determinism({kd_got!r} ≠ 이 run {_kd(p)!r})")
    sp_got = got.get("split")  # 〔§42.31〕 칸 없음 = 분할 없음
    if sp_got != _split_cid(p):
        diff.append(f"split({sp_got!r} ≠ 이 run {_split_cid(p)!r})")
    if not diff:
        return []
    return [
        "승인된 출발 전 점검이 이 run 과 다른 자료·모델 모양·장비 설정으로 만든 것입니다 — 다른 칸: "
        + "; ".join(diff)
    ]


def _read_any(root: Path, role: str, ref: Any) -> tuple[Path, dict[str, Any]]:
    d = resolve_ref_path(root, ref.path)
    try:
        m = M.read_manifest(d) if d.is_dir() else None
    except (M.ManifestError, ValueError) as e:
        raise Fail(
            "input_missing", f"입력 `{role}` 의 manifest 를 읽지 못합니다: {ref.path} — {e}"
        ) from e
    if m is None:
        raise Fail(
            "input_missing",
            f"입력 `{role}` 산출물이 없습니다(manifest 없음): {ref.path} — 앞 단계를 먼저 돌립니다",
        )
    if m.get("content_id") != ref.content_id:
        raise Fail(
            "input_missing",
            f"입력 `{role}` 의 content_id 가 파라미터와 다릅니다: manifest {m.get('content_id')} ≠ 파라미터 {ref.content_id}",
        )
    return d, m


def precheck(
    raw_params: dict[str, Any],
    out: Path,
    *,
    names: dict[str, str] | None = None,
    tok_root: Path | None = None,
    command: str = COMMAND,
) -> Plan:
    from pydantic import ValidationError  # noqa: PLC0415

    if (
        command == EXPORT_COMMAND
    ):  # 〔T3-S — §42.28 ④〕 학습 없는 명령 — 입력·항목이 따로(export.py)
        from .export import precheck_export  # noqa: PLC0415

        return precheck_export(raw_params, out, names=names)
    if (
        command in NO_TRAIN_COMMANDS
    ):  # 〔S-full — §42.31·§42.32〕 split · trained-ids · compare-ids — 입력·항목이 따로(ids.py)
        from . import ids as IDS  # noqa: PLC0415

        return IDS.precheck(raw_params, out, names=names, command=command)
    plan = Plan()
    for k in sorted(set(raw_params) & set(OUTDATED)):
        plan.fail("params.outdated", "param_invalid", f"없어진 키 `{k}` — {OUTDATED[k]}")
    try:
        p = SftParams.model_validate(raw_params, context={"command": command})
    except ValidationError as e:
        errs = "; ".join(
            f"{'.'.join(str(x) for x in er['loc'])}: {er['msg']}"
            for er in e.errors(include_url=False)
        )
        plan.fail("params.schema", "param_invalid", f"파라미터가 스키마에 맞지 않습니다 — {errs}")
        return plan
    plan.params = p
    # params.values
    if p.lr is None:
        plan.fail(
            "params.values",
            "param_value_missing",
            "lr 가 비었습니다(config sft.training.lr — 사람 결정 값). 도구는 기본값으로 대신하지 않습니다",
        )
    if p.records_per_step is None:
        plan.fail(
            "params.values",
            "param_value_missing",
            "records_per_step 가 비었습니다(config sft.training.records_per_step · LoRA 는 sft.lora_arm.grad_accum — 뜻 = 걸음당 기록 수)",
        )
    elif p.records_per_step % p.num_gpus:
        plan.fail(
            "params.values",
            "param_invalid",
            f"records_per_step {p.records_per_step} 가 num_gpus {p.num_gpus} 의 배수가 아닙니다(배선이 ⌈R ÷ G⌉ × G 로 올려 적음 — sft.md §5)",
        )
    why = lora_pair_problem(p)
    if why:
        plan.fail("params.lora_fit", "param_invalid", why)
    # params.implemented
    for k, allowed in IMPLEMENTED.items():
        if getattr(p, k) not in allowed:
            plan.fail(
                "params.implemented",
                "param_value_not_implemented",
                f"{k} = {getattr(p, k)!r} 는 이 판에서 구현되지 않았습니다(구현: {', '.join(map(str, allowed))})",
            )
    plan.command = command
    _command_fit(plan, p, command)
    if (
        p.save_epoch is not None and p.save_epoch >= p.epochs
    ):  # 〔A2 — §42.22 ②〕 마지막 바퀴 끝은 final
        plan.fail(
            "params.save_epoch",
            "param_invalid",
            f"save_epoch {p.save_epoch} 는 1 이상 epochs({p.epochs}) 미만이어야 합니다 — 마지막 바퀴 끝은 final 이 곧 그 가중치입니다(sft.md §42.22)",
        )
    root = input_root(out)
    plan.root = root
    is_sample = p.limit is not None
    # inputs.init_one_of — init ⊕ init_points(학습 곡선 출발 — sft.md §3)
    if (p.init is None) == (p.init_points is None):
        plan.fail(
            "inputs.init_one_of",
            "input_invalid",
            "init 과 init_points(학습 곡선 — cpt 평가 지점 묶음) 가운데 정확히 하나를 받아야 합니다(sft.md §3)",
        )
        return plan
    if (p.init_points is None) != (p.init_point_tokens is None):
        plan.fail(
            "inputs.init_one_of",
            "input_invalid",
            "init_point_tokens 는 init_points 와 함께만 받습니다(묶음의 한 지점 — sft.md §12)",
        )
    if p.init_points is not None and command == "train-part":
        plan.fail(
            "inputs.alarm_quad",
            "input_invalid",
            "train-part 는 공식 지시 출발(C)만 — 학습 곡선 출발(init_points)은 train 하나로 돕니다(sft.md §7)",
        )
    # inputs.manifest · inputs.types
    refs = (
        [("records", p.records), ("init", init_ref(p))]
        + ([("chat_source", p.chat_source)] if p.chat_source else [])
        + ([("resume", p.resume)] if p.resume is not None else [])
    )
    got: dict[str, tuple[Path, dict[str, Any]]] = {}
    for role, ref in refs:
        try:
            got[role] = _read_any(root, role, ref)
        except Fail as e:
            plan.fail("inputs.manifest", e.error_type, e.message)
    for role in CONTROL_BY_COMMAND.get(command, ()):
        val = getattr(p, role)
        if val is None:
            continue
        lst = val if isinstance(val, list) else [val]
        if isinstance(val, list) and not val:
            plan.fail("inputs.types", "input_invalid", f"{role} 목록이 비었습니다")
            continue
        read: list[tuple[Path, dict[str, Any]]] = []
        for ref in lst:
            try:
                d, m = _read_any(root, role, ref)
            except Fail as e:
                plan.fail("inputs.manifest", e.error_type, e.message)
                continue
            if m.get("type") != CONTROL_TYPES[role]:
                plan.fail(
                    "inputs.types",
                    "input_invalid",
                    f"{role} 의 타입이 {m.get('type')!r} 입니다 — 받는 타입: {CONTROL_TYPES[role]}",
                )
                continue
            try:
                why = sample_problem(m, d, consumer_is_sample=is_sample)
            except M.ManifestError as e:
                why = f"입력 `{role}` 의 resolved_config 를 읽지 못해 표본 여부를 모릅니다 — {e}"
            if why:
                plan.fail("inputs.not_sample", "input_is_sample", why)
            read.append((d, m))
        if isinstance(val, list):
            if len(read) == len(lst):
                plan.control_lists[role] = read
        elif read:
            plan.control_dirs[role] = read[0][0]
            plan.control_lists[role] = read
    if len(got) != len(refs):
        return plan
    plan.records_dir, plan.records_m = got["records"]
    plan.init_dir, plan.init_m = got["init"]
    if "resume" in got:
        plan.resume_dir, plan.resume_m = got["resume"]
        if plan.resume_m.get("type") != SG.STATE_TYPE:
            plan.fail(
                "inputs.types",
                "input_invalid",
                f"resume 의 타입이 {plan.resume_m.get('type')!r} 입니다 — 받는 타입: {SG.STATE_TYPE}(앞 조각 train-part 의 학습 상태)",
            )
        else:
            sp_ = SG.state_problems(plan.resume_dir)
            if sp_:
                plan.fail(
                    "edges.resume_same",
                    "input_invalid",
                    "이어 받을 학습 상태 꼴: " + "; ".join(sp_[:3]),
                )
            else:
                plan.state_doc = _json(plan.resume_dir / "state.json")
    # init.point_listed — init_points 면 series.json 에서 지점 디렉터리(points/<tokens_seen>/)를 init 자리로
    if p.init_points is not None:
        if plan.init_m.get("type") != SG.SERIES_TYPE:
            plan.fail(
                "inputs.types",
                "input_invalid",
                f"init_points 의 타입이 {plan.init_m.get('type')!r} 입니다 — 받는 타입: {SG.SERIES_TYPE}",
            )
            return plan
        try:
            series = _json(plan.init_dir / "series.json")
            toks = [int(x["tokens_seen"]) for x in series.get("points") or []]
        except (OSError, ValueError, KeyError, TypeError) as e:
            plan.fail(
                "init.point_listed",
                "input_invalid",
                f"init_points 의 series.json 을 읽지 못함 — {e}",
            )
            return plan
        if p.init_point_tokens not in toks:
            plan.fail(
                "init.point_listed",
                "input_invalid",
                f"init_point_tokens {p.init_point_tokens} 가 init_points 의 지점 목록 {toks[:8]} 에 없습니다",
            )
            return plan
        plan.init_point_dir = plan.init_dir / "points" / str(p.init_point_tokens)
        plan.init_dir = plan.init_point_dir
    if plan.records_m.get("type") != RECORDS_TYPE:
        plan.fail(
            "inputs.types",
            "input_invalid",
            f"records 의 타입이 {plan.records_m.get('type')!r} 입니다 — 지시학습은 mix 가 낸 {RECORDS_TYPE} 만 받습니다(차단·몫 대조를 거친 자료 — sft.md §3)",
        )
    for role in ("init", "chat_source"):
        if role == "init" and p.init_points is not None:
            continue  # 묶음 타입은 위 init.point_listed 에서
        if role in got and got[role][1].get("type") not in INIT_TYPES:
            plan.fail(
                "inputs.types",
                "input_invalid",
                f"{role} 의 타입이 {got[role][1].get('type')!r} 입니다 — 받는 타입: {', '.join(INIT_TYPES)}",
            )
    # inputs.not_sample
    for role, (d, m) in got.items():
        try:
            why = sample_problem(m, d, consumer_is_sample=is_sample)
        except M.ManifestError as e:
            why = f"입력 `{role}` 의 resolved_config 를 읽지 못해 표본 여부를 모릅니다 — {e}"
        if why:
            plan.fail("inputs.not_sample", "input_is_sample", why)
    # inputs.records_requires
    if plan.records_m.get("type") == RECORDS_TYPE:
        prod = (plan.records_m.get("producer") or {}).get("tool")
        try:
            shares = _json(plan.records_dir / M.MEASURES_NAME).get("mix.shares")
        except (OSError, ValueError):
            shares = None
        if prod != RECORDS_PRODUCER:
            plan.fail(
                "inputs.records_requires",
                "input_invalid",
                f"records 의 생산자가 {prod!r} 입니다 — 요구 검사({', '.join(RECORDS_REQUIRES)})를 사후 검사로 내는 생산자는 {RECORDS_PRODUCER} 입니다",
            )
        bad = (
            [
                k
                for k, v in (shares or {}).items()
                if not (isinstance(v, dict) and v.get("ok") is True)
            ]
            if isinstance(shares, dict)
            else None
        )
        if bad is None or not shares:
            plan.fail(
                "inputs.records_requires",
                "input_invalid",
                "records 의 measure mix.shares 가 없습니다(몫 규칙 결과 — mix.md §19.8)",
            )
        elif bad:
            plan.fail(
                "inputs.records_requires",
                "input_invalid",
                f"records 의 몫 규칙이 ok 가 아닙니다: {bad[:5]}",
            )
    # init.shape · init.declaration_present
    for role in ("init", "chat_source"):
        if role not in got:
            continue
        d, m = got[role]
        if role == "init":
            d = (
                plan.init_dir
            )  # init_points 면 지점 디렉터리(같은 checkpoint 꼴 — 줄은 묶음 manifest 의 것)
        probs = checkpoint_problems(d, manifest_line=m.get("tokenizer_line"))
        eng = [c for c in probs if "엔진이 없어" in c]
        if eng:
            plan.fail("init.shape", "engine_missing", f"{role} 경계 검사: {eng[0]}")
        other = [c for c in probs if c not in eng]
        if other:
            plan.fail(
                "init.shape",
                "input_invalid",
                f"{role}(checkpoint_hf) 경계 검사 실패: " + "; ".join(other[:5]),
            )
    try:
        plan.init_meta = _json(plan.init_dir / "checkpoint.json")
    except (OSError, ValueError) as e:
        plan.fail("init.shape", "input_invalid", f"init 의 checkpoint.json 을 읽지 못함 — {e}")
        return plan
    decl = plan.init_meta.get("declaration")
    plan.instruct_start = isinstance(decl, dict) and decl.get("chat_template") == "from_tokenizer"
    _inputs_s4(plan, p, command)
    # edges.chat_source_required — 틀은 한 곳에서만(sft.md §4.1)
    if plan.instruct_start and p.chat_source is not None:
        plan.fail(
            "edges.chat_source_required",
            "input_invalid",
            "출발 체크포인트가 공식 지시 모델(채팅 틀 선언 from_tokenizer)인데 chat_source 도 받았습니다 — 틀이 두 곳에서 오지 않게 chat_source 를 뺍니다",
        )
    if not plan.instruct_start and p.chat_source is None:
        plan.fail(
            "edges.chat_source_required",
            "chat_source_required",
            "출발 체크포인트에 채팅 틀 선언이 없습니다(기반 모델) — chat_source 로 짝 공식 지시 모델의 반입 산출을 묶습니다",
        )
        return plan
    if plan.instruct_start:
        plan.src_dir, plan.src_m, plan.src_meta = plan.init_dir, plan.init_m, plan.init_meta
    else:
        plan.src_dir, plan.src_m = got["chat_source"]
        try:
            plan.src_meta = _json(plan.src_dir / "checkpoint.json")
        except (OSError, ValueError) as e:
            plan.fail(
                "init.shape", "input_invalid", f"chat_source 의 checkpoint.json 을 읽지 못함 — {e}"
            )
            return plan
        sdecl = plan.src_meta.get("declaration")
        if not isinstance(sdecl, dict):
            plan.fail(
                "init.declaration_present",
                "model_declaration_missing",
                "chat_source 의 checkpoint.json 에 선언(declaration)이 없습니다 — 등록부 선언을 실어 반입한 짝 공식 지시 모델이어야 합니다",
            )
            return plan
        if sdecl.get("chat_template") != "from_tokenizer":
            plan.fail(
                "edges.chat_source_required",
                "input_invalid",
                f"chat_source 의 채팅 틀 선언이 {sdecl.get('chat_template')!r} 입니다 — 공식 지시 모델(from_tokenizer)이어야 합니다",
            )
            return plan
        # edges.chat_source_vocab — 어휘 포함(D2-0604 ① (a)): 틀 출처 어휘 ⊇ 출발 어휘 · 공통 토큰 같은 id · 더한 토큰 id < 출발 vocab_size,
        #   그리고 config vocab_size · model_family · declaration.arch 같음 · ㉳ 토큰화 규칙 같음(sft.md §4.1)
        va, pa = vocab_map(plan.init_dir / "tokenizer")
        vb, pb = vocab_map(plan.src_dir / "tokenizer")
        try:
            ca = text_config(_json(plan.init_dir / "model" / "config.json")).get("vocab_size")
            cb = text_config(_json(plan.src_dir / "model" / "config.json")).get("vocab_size")
        except (OSError, ValueError):
            ca = cb = None
        why = []
        if pa or pb:
            why += pa + pb
        else:
            inc = vocab_inclusion(va, vb, ca)
            why += inc["problems"]
            # ㉳ 토큰화 규칙(sft.md §4.1 — D2-0620 (a)): 어휘 포함은 토큰 → id 만 보아 같은 글을 다른 조각으로 자르는 사본도 지나므로
            #   〔판 2 §42.4〕 병합 규칙이 (ⅰ) 줄을 뺀 꼴로만 다르면 (ⅱ) 학습 기록 전부의 id 열 대조를 전수 렌더에 맡김(출발 토크나이저를 렌더러에 줌)
            tr_probs, tr_info = tokenizer_rule_check(
                plan.init_dir / "tokenizer", plan.src_dir / "tokenizer"
            )
            why += tr_probs
            if tr_info is not None:
                plan.tok_rule = {**tr_info, "records_checked": None, "records_differ": None}
                if tr_info["merges_equal"] is False and not tr_probs:
                    plan.alt_tok_dir = plan.init_dir / "tokenizer"
                    plan.notes.append(
                        f"출발·틀 출처 토크나이저의 병합 규칙이 줄 수로 다름(출발에만 {tr_info['only_init']} · 틀 출처에만 {tr_info['only_source']}) — "
                        "쓰는 기록 전부의 학습 렌더가 두 토크나이저에서 같은 id 열인지 전수로 봅니다(sft.md §42.4 (ⅱ))"
                    )
            if inc["added"]:
                plan.notes.append(
                    f"틀 출처 어휘가 출발 어휘에 토큰 {len(inc['added'])}개를 더함(id {inc['added_ids'][0]}~{inc['added_ids'][-1]} — "
                    "출발 vocab_size 안, 임베딩 행이 이미 있음 — D2-0604 ①)"
                )
        if ca is None or ca != cb:
            why.append(f"config vocab_size {ca} ≠ {cb}")
        if plan.init_meta.get("model_family") != plan.src_meta.get("model_family"):
            why.append(
                f"model_family {plan.init_meta.get('model_family')!r} ≠ {plan.src_meta.get('model_family')!r}"
            )
        ia = (decl or {}).get("arch") if isinstance(decl, dict) else plan.init_meta.get("arch")
        if ia != sdecl.get("arch"):
            why.append(f"declaration.arch {ia!r} ≠ {sdecl.get('arch')!r}")
        if why:
            plan.fail(
                "edges.chat_source_vocab",
                "chat_source_mismatch",
                f"틀 출처 {plan.src_m.get('name')} 의 어휘가 출발 체크포인트와 다릅니다({'; '.join(why)}) — 같은 계열의 짝 지시 모델을 묶습니다",
            )
        # edges.bos_same(판 2 — sft.md §42.3): 기반 출발이면 init 과 chat_source 의 bos.prefix_ids 가 같아야 함(source·add_bos_token 칸은 보지 않음)
        ib = (plan.init_meta.get("bos") or {}).get("prefix_ids")
        sb = (plan.src_meta.get("bos") or {}).get("prefix_ids")
        if ib != sb:
            plan.fail(
                "edges.bos_same",
                "chat_source_mismatch",
                f"출발 체크포인트의 BOS 접두 {ib} 가 틀 출처 {plan.src_m.get('name')} 의 BOS 접두 {sb} 와 다릅니다 — 같은 반입 판의 짝 지시 모델을 묶습니다"
                "(옛 반입 판은 BOS 접두가 비어 있음 — ckpt 다시 반입 판, sft.md §42.3)",
            )
    if plan.instruct_start:
        # 지시 출발 — 출발 = 틀 출처라 토큰화 규칙이 같음(㉳ 대조할 것 없음)
        plan.tok_rule = {
            "merges_equal": True,
            "only_init": None,
            "only_source": None,
            "records_checked": None,
            "records_differ": None,
        }
    bp = (plan.src_meta.get("bos") or {}).get("prefix_ids")
    plan.bos_prefix = [int(x) for x in bp] if isinstance(bp, list) else None
    sdecl = plan.src_meta.get("declaration") or {}
    # template.marked_known
    official = C.official_template(plan.src_dir / "tokenizer")
    if official is None:
        plan.fail(
            "template.marked_known",
            "template_unmarked",
            "틀 출처 토크나이저에 채팅 틀(문자열)이 없습니다",
        )
    else:
        plan.official_sha = C.sha256_text(official)
        try:
            table = C.marks_table()
        except (OSError, ValueError, KeyError) as e:
            plan.fail(
                "template.marked_known", "internal_error", f"틀 표(tpl-marks-2)를 읽지 못함 — {e}"
            )
            table = {"entries": {}}
        plan.entry = table["entries"].get(plan.official_sha)
        if plan.entry is None:
            plan.fail(
                "template.marked_known",
                "template_unmarked",
                f"채팅 틀(sha256 {plan.official_sha[:12]})의 응답 표시 사본이 도구 틀 표(tpl-marks-2)에 없습니다",
            )
    # template.thinking_off_supported
    if C.thinking_kwargs(sdecl.get("thinking")) is None:
        plan.fail(
            "template.thinking_off_supported",
            "param_value_not_implemented",
            f"생각 끄는 법 {(sdecl.get('thinking') or {}).get('off_method')!r} 는 판 1 에서 구현되지 않았습니다(구현: template_kwarg · none)",
        )
    # template.turn_end_eos — 내보낼 생성 설정(틀 출처의 model/generation_config.json 바이트)의 끝 목록에 턴 끝 토큰이 있어야 생성이 멈춤(sft.md §4.4·§10 ③).
    #   사후 검사 sft.turn_end_eos 와 같은 조건을 학습 전에 — 긴 학습 뒤에 발견하지 않게(설계 범위 안 더함)
    #   〔판 2 — §42.8〕 틀 출처에 파일이 없으면(ckpt 반입은 옮기지 않음) 산출 생성 설정을 파생 — 턴 끝 id 가 틀 출처 어휘에 있으면 통과(파생이 넣음)
    vm, _ = vocab_map(plan.src_dir / "tokenizer")
    if plan.entry is not None:
        plan.turn_end_id = vm.get(str(plan.entry["turn_end"]))
        gpath = plan.src_dir / "model" / "generation_config.json"
        try:
            el = eos_list(gpath)
        except (OSError, ValueError):
            el = None
        if not gpath.exists() and plan.turn_end_id is not None:
            try:
                plan.gen_config_derived = derive_generation_config(plan.init_dir, plan.turn_end_id)
                el = list(plan.gen_config_derived["eos_token_id"])
            except (OSError, ValueError, TypeError) as e:
                plan.notes.append(f"생성 설정 파생 실패 — init model/config.json: {e}")
        if plan.turn_end_id is None or el is None or plan.turn_end_id not in el:
            plan.fail(
                "template.turn_end_eos",
                "input_invalid",
                f"틀 출처 {plan.src_m.get('name')} 의 model/generation_config.json 끝 토큰 목록 {el} 에 턴 끝 토큰 {plan.entry['turn_end']}"
                f"(id {plan.turn_end_id})이 없습니다 — 내보낸 모델의 생성이 멈추지 않습니다(sft.md §4.4)",
            )
    # edges.preflight_same(train — 받은 출발 전 점검이 같은 자료·모델 모양·틀 출처 줄·대조 칸으로 만들어졌나, sft.md §11)
    if "preflight" in plan.control_dirs:
        for msg in preflight_same_problems(plan.control_dirs["preflight"], p, plan):
            plan.fail("edges.preflight_same", "preflight_mismatch", msg)
    # edges.probe_same(preflight 의 probe — 점검 ⑨ 재료, sft.md §13)
    if "probe" in plan.control_dirs and not any(
        f.item == "inputs.probe_for_instruct_start" for f in plan.failures
    ):  # 받지 않을 probe(기반·학습 곡선 출발)는 대조하지 않음 — 거부 한 줄만
        from . import probe as PR  # noqa: PLC0415

        PR.probe_same_check(plan, plan.control_dirs["probe"])
    # edges.split_same(〔S-full — §42.31 판 1.1〕 받은 분할이 이 run 의 자료·몫으로 만든 것인가 — 검증 id 를 전수 조사 전에 읽음)
    if "split" in plan.control_dirs:
        _split_s_full(plan, p, plan.control_dirs["split"])
    # env.engine_present — 렌더(transformers·jinja2)·학습에 필요
    plan.engine_versions, eprobs = engine_status(ENGINE_DISTS)
    if eprobs:
        plan.fail("env.engine_present", "engine_missing", "엔진 확인 실패: " + "; ".join(eprobs))
    # records.* · template.prefix_consistent · template.mask_agrees — 전수
    if (
        plan.entry is not None
        and not eprobs
        and C.thinking_kwargs(sdecl.get("thinking")) is not None
        and plan.records_m.get("type") == RECORDS_TYPE
    ):
        try:
            rnd = C.Renderer(
                plan.src_dir / "tokenizer",
                sdecl.get("thinking"),
                plan.entry,
                bos_prefix=plan.bos_prefix,
                alt_tok_dir=plan.alt_tok_dir,
                always_bos=knobs.bos_twice(),
            )
        except (OSError, ValueError) as e:
            plan.fail(
                "template.marked_known", "template_unmarked", f"표시 틀을 준비하지 못함 — {e}"
            )
            rnd = None
        if rnd is not None:
            plan.tok_sig = tok_signature(
                p, plan.official_sha or "", plan.src_m.get("content_id", "")
            )
            plan.tok_dir = tok_root / plan.tok_sig[:16] if tok_root is not None else None
            sv = D.survey(
                plan.records_dir,
                rnd,
                seq_len=p.seq_len,
                share=p.records_share,
                seed=p.seed,
                sink=plan.tok_dir,
                sink_sig=plan.tok_sig,
                exclude=set(plan.val_ids) if plan.val_ids is not None else None,
            )
            plan.survey = sv
            _survey_findings(plan, sv, p)
            if plan.val_ids is not None and len(sv.val) != len(
                plan.val_ids
            ):  # 〔§42.31〕 분할의 검증 id ⊆ 이 run 의 표집
                plan.fail(
                    "edges.split_same",
                    "input_invalid",
                    f"분할의 검증 id {len(plan.val_ids)}개 가운데 {len(plan.val_ids) - len(sv.val)}개가 이 run 의 표집(records_share {p.records_share}) 안에 없습니다 — "
                    "같은 혼합·같은 몫으로 만든 분할을 묶습니다(sft.md §42.31)",
                )
    # params.schedule — 걸음·예열·표본 범위
    sv = plan.survey
    if sv is not None and p.records_per_step and not plan.records_blocked():
        per = p.records_per_step
        plan.steps_total = p.epochs * (len(sv.used) // per)
        if plan.steps_total < 1:
            plan.fail(
                "params.schedule",
                "param_invalid",
                f"쓰는 기록 {len(sv.used)}건이 걸음 하나(records_per_step {per})를 채우지 못합니다(records_share {p.records_share})",
            )
        else:
            plan.steps_run = min(plan.steps_total, p.limit) if p.limit else plan.steps_total
            if command == "preflight":
                plan.steps_run = preflight_steps(plan.steps_total, p.limit)
                if plan.steps_run < PREFLIGHT_MIN_STEPS:
                    plan.fail(
                        "params.schedule",
                        "param_invalid",
                        f"출발 전 점검 걸음 {plan.steps_run} < {PREFLIGHT_MIN_STEPS} — 점검 ⑤(저장 → 재개)와 처리량 중앙값에 필요합니다"
                        f"(전체 걸음 T {plan.steps_total}{', 표본 상한 ' + str(p.limit) if p.limit else ''})",
                    )
            plan.warmup = SC.warmup_steps(plan.steps_total, p.schedule.warmup_share)
            sp = D.StepPlan(sv.used, p.epochs, per, p.seed)
            plan.pack = D.pack_stats(sp, sv.lengths, p.seq_len, p.num_gpus, plan.steps_run)
            if command in TRAIN_COMMANDS:
                _span_s4(plan, p, command)
                if command == "train-keep" and p.save_epoch is not None:
                    _save_point_s4(plan, p, len(sv.used), per)
                _edges_s4(plan, p, command)
    # upstream.revoked
    rv = revoked_problems(root, [c["content_id"] for c in parents_of(p)])
    if rv:
        plan.fail("upstream.revoked", "upstream_revoked", "; ".join(rv))
    # rights.train_allowed
    for role in ("records", "init", "chat_source"):
        if role in got and rights_of(got[role][1])["train"] == "deny" and role == "records":
            plan.fail(
                "rights.train_allowed",
                "rights_action_denied",
                f"학습 자료 `{got[role][1].get('name')}` 의 rights.train = deny",
            )
    # env.gpu
    if not eprobs:
        from . import engine as E  # noqa: PLC0415

        ok, n, name = E.gpu_status()
        if not ok or n < 1:
            plan.fail(
                "env.gpu",
                "gpu_unavailable",
                "torch.cuda 가 GPU 를 보지 못합니다(CUDA_VISIBLE_DEVICES·드라이버 확인)",
            )
        elif n < p.num_gpus:
            plan.fail(
                "env.gpu",
                "gpu_unavailable",
                f"num_gpus = {p.num_gpus} 인데 torch.cuda 가 보는 GPU 는 {n}장입니다",
            )
        else:
            plan.notes.append(f"GPU: {name} (보이는 장치 {n}, 앞 {p.num_gpus}장)")
    # params.lora_fit(나머지 — init 가중치 머리에서 대상 층·r)
    lora_mem = lora_fit_check(plan, p)
    # env.memory_fit
    try:
        cfg_full = _json(plan.init_dir / "model" / "config.json")
    except (OSError, ValueError):
        cfg_full = {}
    cfg = text_config(cfg_full)
    if p.memory.fused_loss and cfg_full.get("model_type") not in FUSED_LOSS_MODEL_TYPES:
        plan.fail(
            "params.implemented",
            "param_value_not_implemented",
            f"memory.fused_loss = true 는 이 모델 구조(model_type {cfg_full.get('model_type')!r})에서 구현되지 않았습니다(구현: {', '.join(FUSED_LOSS_MODEL_TYPES)})",
        )
    if p.seq_len > int(cfg.get("max_position_embeddings", 0) or 0):
        plan.fail(
            "params.values",
            "param_invalid",
            f"seq_len {p.seq_len} > init 의 max_position_embeddings {cfg.get('max_position_embeddings')}",
        )
    n_par = int(plan.init_meta.get("params") or 0)
    est = memory_estimate_bytes(
        params=n_par,
        vocab=int(cfg.get("vocab_size", 0) or 0),
        hidden=int(cfg.get("hidden_size", 0) or 0),
        layers=int(cfg.get("num_hidden_layers", 0) or 0),
        seq_len=p.seq_len,
        num_gpus=p.num_gpus,
        activation_checkpointing=p.memory.activation_checkpointing,
        tie_embeddings=bool(cfg.get("tie_word_embeddings", True)),
        fused_loss=p.memory.fused_loss,
        lora=lora_mem,
    )
    plan.memory_estimate_gb = round(est / 1e9, 3)
    if est > (1 - p.headroom_share) * p.gpu_memory_gb * 1e9:
        plan.fail(
            "env.memory_fit",
            "memory_insufficient",
            f"필요 메모리 추정 {plan.memory_estimate_gb} GB(장당, num_gpus {p.num_gpus}) > gpu_memory_gb {p.gpu_memory_gb} 의 {round((1 - p.headroom_share) * 100)}%",
        )
    # env.disk_free — 내보내기(bf16) + 재개 상태 둘(fp32 가중치·Adam) × 1.2 · LoRA 는 내보내기 = 병합 가중치 + 어댑터, 재개 상태 = 어댑터 몫만
    need = disk_need_bytes(n_par, plan.lora_params, command, p.resume_every_steps)
    try:
        import shutil  # noqa: PLC0415

        Path(out).mkdir(parents=True, exist_ok=True)
        free = shutil.disk_usage(out).free
    except OSError:
        free = None
    plan.disk = {"estimate_bytes": need, "free_bytes": free, "margin": DISK_MARGIN}
    if free is not None and free < DISK_MARGIN * need:
        plan.fail(
            "env.disk_free",
            "disk_insufficient",
            f"출력 자리의 여유 디스크 {free / 1e9:.1f} GB 가 내보내기·재개 상태 어림 {need / 1e9:.1f} GB 의 {DISK_MARGIN}배보다 적습니다",
        )
    # output.dir_writable
    try:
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
    line = plan.src_m.get("tokenizer_line")
    for role in COMMAND_ROLES[command]:
        plan.keys[role] = derivation_key(
            p, role, line=line, engine_versions=plan.engine_versions, command=command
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


DISK_RULE_FULL = "매개변수 × (2 바이트 내보내기 + 16 바이트 × 재개 상태 둘 — preflight 는 하나)"
DISK_RULE_LORA = "LoRA(sft.md §6.2 ④): (매개변수 + 어댑터 매개변수) × 2 바이트 내보내기 + 어댑터 매개변수 × 16 바이트 × 재개 상태 둘(preflight 는 하나)"


def disk_need_bytes(
    n_par: int, lora_params: int | None, command: str, resume_every: int | None
) -> int:
    """env.disk_free 의 어림(× DISK_MARGIN 은 부르는 쪽) — 전체 학습은 판 1 식 그대로, LoRA 는 학습 상태가 어댑터 몫만.
    〔A2 — §42.22 ②〕 train-keep 은 내보내기 한 벌(저장점 epoch_point)을 더함."""
    exports = 2 if command == "train-keep" else 1
    if command == ADAPTER_TRAIN_COMMAND and lora_params is not None:
        # 〔T3-S — §42.28 ③〕 내보내기 = 어댑터만(병합 가중치 없음 — init 의 model/config.json 은 무시할 만큼 작음)
        return lora_params * 2 + (lora_params * 16 * 2 if resume_every else 0)
    if lora_params is None:
        return exports * n_par * 2 + (
            n_par * 16 if command == "preflight" else (n_par * 16 * 2 if resume_every else 0)
        )
    return exports * (n_par + lora_params) * 2 + (
        lora_params * 16
        if command == "preflight"
        else (lora_params * 16 * 2 if resume_every else 0)
    )


def lora_pair_problem(p: SftParams) -> str | None:
    """training_method = lora ⇔ lora 가 있음(sft.md §6.2 ① — params.lora_fit 의 짝 검사)."""
    if (p.training_method == "lora") != (p.lora is not None):
        return (
            f"training_method = {p.training_method} 인데 lora 설정이 {'없습니다' if p.lora is None else '있습니다'} — "
            "training_method = lora ⇔ lora{r, alpha, targets, dropout} 가 있어야 합니다(config sft.lora_arm·sft.instruct_start — sft.md §6.2)"
        )
    return None


def lora_fit_check(plan: Plan, p: SftParams) -> dict[str, int] | None:
    """params.lora_fit(sft.md §13 — cpt §15.24 ⑨ 와 같음): dropout 구현(0 만 — D2-0597) · init 가중치(safetensors 머리)에서 고른 대상 층이 있고
    r ≤ 대상 층의 min(in, out). 통과하면 메모리 식 재료 {params(P_a), targets, r} 를 돌려주고 plan.lora_shapes·lora_params 를 채움. 짝 어긋남은 앞에서 이미 적음."""
    from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

    if lora_pair_problem(p) is not None or p.lora is None:
        return None
    if float(p.lora.dropout) not in LR.IMPLEMENTED_DROPOUT:
        plan.fail(
            "params.lora_fit",
            "param_value_not_implemented",
            f"lora.dropout = {p.lora.dropout} 는 이 판에서 구현되지 않았습니다(구현: 0 — 결정적 학습 경로, D2-0597). "
            "config.local.yaml 에 sft.lora_arm.adapter.dropout: 0 을 적습니다",
        )
        return None
    assert plan.init_dir is not None
    try:
        shapes = LR.target_shapes(LR.safetensors_shapes(plan.init_dir / "model"), p.lora.targets)
    except (OSError, ValueError) as e:
        plan.fail("params.lora_fit", "input_invalid", f"init 가중치 머리를 읽지 못함 — {e}")
        return None
    spec = LR.spec_of(p.lora.model_dump())
    probs = LR.fit_problems(shapes, spec)
    for m in probs:
        plan.fail(
            "params.lora_fit",
            "param_value_not_implemented" if not shapes else "param_invalid",
            f"LoRA 설정이 init 모델에 맞지 않습니다 — {m}",
        )
    if probs:
        return None
    plan.lora_shapes = shapes
    plan.lora_params = LR.trainable_params(shapes, spec.r)
    return {"params": plan.lora_params, "targets": len(shapes), "r": spec.r}


def lora_measure(plan: Plan, p: SftParams) -> dict[str, Any] | None:
    """measure sft.lora(sft.md §15 〔판 4〕 — {r, alpha, targets, dropout, scale, target_layers, trainable_params, trainable_share} — cpt.lora 와 같은 여덟 칸)
    — 전체 학습이면 None(재지 않음). scale = alpha ÷ r · target_layers = 대상 선형 층 수(init 가중치 머리에서 고른 층 — params.lora_fit) ·
    trainable_share 의 분모 = init checkpoint.json params(전체 매개변수 — 0 이면 null)."""
    if p.lora is None or plan.lora_params is None:
        return None
    total = int(plan.init_meta.get("params") or 0)
    return {
        **p.lora.model_dump(mode="json"),
        "scale": p.lora.alpha / p.lora.r,
        "target_layers": len(plan.lora_shapes),
        "trainable_params": plan.lora_params,
        "trainable_share": (plan.lora_params / total) if total else None,
    }


def training_lora_meta(p: SftParams, adapter_sha256: str | None) -> dict[str, Any]:
    """checkpoint.json training 의 LoRA 칸(sft.md §14 — lora{r, alpha, targets, dropout} · scale = alpha ÷ r · adapter_sha256). 전체 학습은 빈 dict(칸 없음)."""
    if p.lora is None:
        return {}
    return {
        "lora": p.lora.model_dump(mode="json"),
        "scale": p.lora.alpha / p.lora.r,
        "adapter_sha256": adapter_sha256,
    }


def lora_artifact_problems(art: Path, p: SftParams, init_dir: Path | None) -> list[str]:
    """LoRA 사후 검사(회차 LN — sft.md §10 6 · §30): 파라미터 맞대기 sft.lora_meta + 타입 사전 검사 checkpoint.lora_merged·checkpoint.lora_adapter_shape."""
    return [*lora_meta_problems(art, p), *lora_type_problems(art, init_dir)]


def lora_meta_problems(art: Path, p: SftParams) -> list[str]:
    """sft.lora_meta(도구 범위 — 받은 lora 파라미터의 함수): 전체 학습 산출이면 training 에 LoRA 칸(lora·scale·adapter_sha256)이 없음 ·
    LoRA 산출이면 training.lora·scale·adapter_sha256 = 파라미터 · alpha ÷ r · 어댑터 파일 sha256(sft.md §14)."""
    from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

    try:
        tr = _json(art / "checkpoint.json").get("training") or {}
    except (OSError, ValueError, AttributeError) as e:
        return [f"sft.lora_meta: checkpoint.json 을 읽지 못함 — {e}"]
    if p.lora is None:
        extra = [k for k in TRAINING_LORA_KEYS if k in tr]
        if extra:
            return [
                f"sft.lora_meta: 전체 학습 산출의 checkpoint.json training 에 LoRA 칸 {extra} 가 있음(LoRA 산출만 — sft.md §14)"
            ]
        return []
    f = art / "adapter" / LR.ADAPTER_WEIGHTS
    want = training_lora_meta(p, LR.file_sha256(f) if f.is_file() else None)
    got = {k: tr.get(k) for k in TRAINING_LORA_KEYS}
    if got != want:
        return [
            f"sft.lora_meta: checkpoint.json training 의 LoRA 칸 {got!r} ≠ {want!r}(adapter_sha256 = 어댑터 파일 sha256)"
        ]
    return []


def lora_type_problems(art: Path, init_dir: Path | None, *, merged: bool = True) -> list[str]:
    """checkpoint.lora_merged · checkpoint.lora_adapter_shape(types.toml checkpoint_native requires — 회차 LN, cpt 와 같은 이름·같은 읽기). checkpoint.json training 의
    공통 칸만 읽음(types.toml checkpoint_hf 주석 — method · lora{r, alpha, targets, dropout} · adapter_sha256, 배율은 alpha ÷ r 로 다시 셈 — sft 의 scale 칸은 읽지 않음).
    training 없음 또는 method = full → adapter/ 가 없는지만 · adapter_sha256 = null → adapter/ 가 없는지만 · 그 밖 LoRA → 어댑터 파일 sha256 = adapter_sha256 ·
    열쇠·모양·설정 = init 에서 고른 대상 층 × {A, B} · 대상 층 전부의 병합 가중치 = init + 배율 · B · A(tr-6 — 표본 층 셋이던 것, D2-0621 ①) · 대상 밖 텐서 = init 바이트(tr-7 — 감사 TT4).
    〔T3-S — §42.28〕 merged = False(어댑터 산출 lora_adapter — 병합 가중치 없음)면 checkpoint.lora_adapter_shape 만(같은 함수 · 병합 다시 셈 없음)."""
    from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

    head = "checkpoint.lora_merged" if merged else "checkpoint.lora_adapter_shape"
    try:
        tr = _json(art / "checkpoint.json").get("training")
    except (OSError, ValueError, AttributeError) as e:
        return [f"{head}: checkpoint.json 을 읽지 못함 — {e}"]
    ad = art / "adapter"
    method = tr.get("method") if isinstance(tr, dict) else None
    if tr is None or method == "full":
        return (
            ["checkpoint.lora_adapter_shape: 전체 학습 산출에 adapter/ 가 있음"]
            if ad.exists()
            else []
        )
    if method != "lora":
        return [f"{head}: checkpoint.json training.method {method!r} 가 full·lora 가 아님"]
    lo = tr.get("lora")
    keys = ("r", "alpha", "targets", "dropout")
    try:
        assert isinstance(lo, dict) and all(k in lo for k in keys)
        spec = LR.spec_of({k: lo[k] for k in keys})
    except (AssertionError, KeyError, TypeError, ValueError):
        return [
            f"{head}: checkpoint.json training.lora 에 {list(keys)} 가 없거나 값이 꼴에 맞지 않음 — {lo!r}"
        ]
    sha = tr.get("adapter_sha256")
    if sha is None:
        return (
            ["checkpoint.lora_adapter_shape: adapter_sha256 = null 인데 adapter/ 가 있음"]
            if ad.exists()
            else []
        )
    f = ad / LR.ADAPTER_WEIGHTS
    if not f.is_file():
        return [f"checkpoint.lora_adapter_shape: adapter/{LR.ADAPTER_WEIGHTS} 가 없음"]
    probs = []
    got = LR.file_sha256(f)
    if got != sha:
        probs.append(
            f"checkpoint.lora_adapter_shape: 어댑터 파일 sha256 {got} ≠ checkpoint.json training.adapter_sha256 {sha}"
        )
    if init_dir is None:
        return [*probs, f"{head}: 입력 init 체크포인트를 출력 루트에서 찾지 못함"]
    base = init_dir / "model"
    probs += LR.adapter_shape_problems(
        ad, spec, LR.safetensors_shapes(base), check="checkpoint.lora_adapter_shape"
    )
    if not probs and merged:
        probs += LR.merged_problems(art / "model", base, ad, spec, check="checkpoint.lora_merged")
    return probs


def _survey_findings(plan: Plan, sv: D.Survey, p: SftParams) -> None:
    if sv.unreadable:
        plan.fail("records.roles", "input_invalid", f"records 샤드를 읽지 못함 — {sv.unreadable}")
        return
    if sv.duplicate_ids:
        plan.fail(
            "records.roles",
            "input_invalid",
            f"records 의 id 가 겹칩니다 — {_ids_msg(sv.duplicate_ids)}",
        )
    if sv.n_in == 0:
        plan.fail("records.roles", "input_invalid", "records 에 기록이 없습니다")
    words = {
        "records.roles": "messages 꼴(system 은 맨 앞 · user/assistant 번갈아 · 마지막 assistant · 칸 = role·content 만)이 아님",
        "records.no_think": "생각 구간 표지(<think>·</think>)가 있음(설계 §5)",
        "records.no_special_tokens": "틀 출처 토크나이저의 특수 토큰 글(<|im_end|> 등)이 있음 — 진짜 특수 토큰으로 토큰화돼 응답 중간 턴 끝·턴 주입이 됨",
        "records.response_nonempty": "응답 글이 비었거나 손실 대상 토큰이 0",
        "template.prefix_consistent": "학습 렌더의 손실 밖 머리가 평가 render-7 의 생성 직전 프롬프트와 다름",
        "template.mask_agrees": "응답 구간 두 판정(표시 틀·자리표 차분)이 어긋나거나 기록 글에 자리표 표지(U+E000·U+E001)가 있음",
        "template.bos_once": "학습 id 의 BOS 접두가 한 번이 아님(접두로 시작하지 않거나 접두가 두 번 — sft.md §42.3)",
    }
    for (item, err), ids in sorted(sv.problems.items()):
        plan.fail(
            item,
            err,
            f"기록 {_ids_msg(ids)}에서 {words.get(item, item)} — 글은 싣지 않음(id 로 원천 확인)",
        )
    # ㉳-나 (ⅱ)(sft.md §42.4) — 병합 규칙이 줄 수로 다를 때 쓰는 기록 전부의 학습 렌더 id 열이 두 토크나이저에서 같은가
    if plan.tok_rule is not None and sv.alt_checked is not None:
        plan.tok_rule["records_checked"] = sv.alt_checked
        plan.tok_rule["records_differ"] = len(sv.alt_differ)
    if sv.alt_differ:
        head = sv.alt_differ[: D.REPORT_IDS]
        plan.fail(
            "edges.chat_source_vocab",
            "chat_source_mismatch",
            f"출발·틀 출처 토크나이저의 병합 규칙 차이가 학습 기록 {len(sv.alt_differ)}건의 id 열을 바꿉니다(기록 id·다른 첫 자리 앞 {len(head)}: "
            + ", ".join(f"{r}@{k}" for r, k in head)
            + (" …" if len(sv.alt_differ) > len(head) else "")
            + ") — 글은 싣지 않음. 출발 모델의 사전학습 토크나이저와 같은 열을 내는 짝 지시 모델을 묶거나 그 기록을 혼합에서 뺍니다(sft.md §42.4 (ⅱ))",
        )
    picked = len(sv.picked)
    n_long = len(sv.too_long) + len(
        sv.val_too_long
    )  # 〔§42.31〕 검증 몫의 길이 초과도 같은 몫에 셈(분할 없으면 0)
    if picked and n_long / picked > D.TOO_LONG_MAX_V1:
        plan.fail(
            "records.too_long_share",
            "records_too_long",
            f"seq_len {p.seq_len} 를 넘는 기록이 {n_long}/{picked} = {100 * n_long / picked:.3f}% 로 상한 {100 * D.TOO_LONG_MAX_V1}% 를 넘습니다",
        )


# ─────────────────────────────── 사후 검사 ───────────────────────────────


def trace_rows(trace_dir: Path) -> list[dict[str, Any]]:
    return [
        json.loads(ln)
        for ln in (trace_dir / "trace.jsonl").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]


def trace_problems(art: Path, per_step: int | None = None) -> list[str]:
    """types sft_trace checks — trace.sft_shape · trace.sft_order(파일만으로 성립하는 것)."""
    probs: list[str] = []
    try:
        rows = trace_rows(art)
    except (OSError, ValueError) as e:
        return [f"trace.sft_shape: trace.jsonl 을 읽지 못함 — {e}"]
    if not rows:
        probs.append("trace.sft_shape: 줄이 없음")
    for i, r in enumerate(rows, 1):
        miss = [k for k in TRACE_KEYS if k not in r]
        if miss:
            probs.append(f"trace.sft_shape: {i} 번째 줄 키 없음 {miss}")
            break
        if r["step"] != i:
            probs.append(
                f"trace.sft_shape: step 이 1 부터 빈틈없이 오르지 않음({i} 번째 줄 step {r['step']})"
            )
            break
        if not (isinstance(r["loss"], (int, float)) and math.isfinite(r["loss"])):
            probs.append(f"trace.sft_shape: 걸음 {i} loss 가 유한한 수가 아님")
            break
    try:
        order = _json(art / "data_order.json")
    except (OSError, ValueError) as e:
        return [*probs, f"trace.sft_order: data_order.json 을 읽지 못함 — {e}"]
    miss = [k for k in ORDER_KEYS if k not in order]
    if miss:
        return [*probs, f"trace.sft_order: data_order.json 키 없음 {miss}"]
    R = order["records_per_step"]
    if rows and any(r.get("records") != R for r in rows):
        probs.append(f"trace.sft_shape: 줄의 records 가 걸음당 기록 {R} 와 다름")
    want = order["epochs"] * (order["records_used"] // R) if R else None
    if order["steps"] != want:
        probs.append(
            f"trace.sft_order: steps {order['steps']} ≠ epochs × ⌊records_used ÷ R⌋ = {want}"
        )
    last = rows[-1]["step"] if rows else None
    until = order.get("until_share")
    end = order["steps"] if until is None else round(until * order["steps"])
    sample_end = order.get("sample_steps")
    if last != (sample_end if sample_end is not None else end):
        probs.append(
            f"trace.sft_order: 마지막 줄 step {last} ≠ {sample_end if sample_end is not None else end}"
        )
    if (
        len(order["epoch_order_sha256"]) != order["epochs"]
        or len(order["dropped_tail"]) != order["epochs"]
    ):
        probs.append(
            "trace.sft_order: 바퀴별 칸(epoch_order_sha256·dropped_tail) 수가 epochs 와 다름"
        )
    return probs


def order_recompute_problems(
    art: Path,
    p: SftParams,
    records_dir: Path,
    used: list[str] | None = None,
    val_ids: list[str] | None = None,
) -> list[str]:
    """sft.order_recompute — 기록 id 를 다시 읽어 표집 수를 재계산(표집 − 길이 초과 = records_used). 실행 중 사후 검사는 쓴 기록 목록(used —
    시작 전 검사의 전수 조사)을 받아 바퀴 순서 sha·버린 나머지까지 다시 셈. 단독 재검사는 길이 초과 목록이 없어 수만 대조.
    〔S-full — §42.31〕 분할을 받은 run 은 표집 − 검증(분할의 val — 실행 중이면 val_ids, 단독 재검사는 출력 루트의 분할 산출) − 길이 초과 = records_used."""
    order = _json(art / "data_order.json")
    ids = [str(r.get("id")) for r in D.iter_records(records_dir)]
    pick = D.pick_ids(ids, p.records_share, p.seed)
    picked = [i for i in ids if i in pick]
    probs = []
    n_val = 0
    if p.split is not None:
        if val_ids is None:
            from . import ids as IDS  # noqa: PLC0415

            sd = _find_dir(input_root(art.parents[2]), p.split.content_id)
            _, val_ids, sprobs = (
                IDS.read_split(sd)
                if sd is not None
                else (None, None, ["분할 산출을 출력 루트에서 찾지 못함"])
            )
            if sprobs or val_ids is None:
                return [f"sft.order_recompute: 받은 분할을 읽지 못함 — {'; '.join(sprobs)}"]
        n_val = len(set(val_ids) & set(picked))
    if len(picked) - n_val - order["too_long"] != order["records_used"]:
        probs.append(
            f"sft.order_recompute: 표집 {len(picked)} − 검증 {n_val} − 길이 초과 {order['too_long']} ≠ records_used {order['records_used']}"
        )
    if used is not None:
        if not set(used) <= pick or len(used) != order["records_used"]:
            probs.append("sft.order_recompute: 쓴 기록 목록이 표집 안이 아니거나 수가 다름")
        sp = D.StepPlan(used, p.epochs, int(order["records_per_step"]), p.seed)
        want = [D.order_sha(o) for o in sp.orders]
        if (
            want != order["epoch_order_sha256"]
            or sp.dropped_tail != order["dropped_tail"]
            or sp.total != order["steps"]
        ):
            probs.append(
                "sft.order_recompute: 바퀴 순서 sha·버린 나머지·걸음 수가 규칙 sft-order-1 재계산과 다름"
            )
    return probs


def schedule_recompute_problems(trace_dir: Path, p: SftParams) -> list[str]:
    """sft.schedule_recompute — trace 의 걸음별 lr = 일정 식(sft.md §6.1)."""
    order = _json(trace_dir / "data_order.json")
    total = int(order["steps"])
    bad = []
    for r in trace_rows(trace_dir):
        want = SC.lr_at(int(r["step"]), total, float(p.lr or 0), p.schedule.model_dump())
        if not math.isclose(float(r["lr"]), want, rel_tol=1e-12, abs_tol=1e-15):
            bad.append(int(r["step"]))
    return [f"sft.schedule_recompute: 일정 식과 다른 걸음 lr {bad[:5]}"] if bad else []


def ledger_problems(art: Path) -> list[str]:
    """sft.ledger_balanced — measure sft.records: in = 표집 밖 + 길이 초과 + 쓴 기록 · 바퀴별 버린 나머지 = 쓴 기록 − 바퀴 걸음 × R."""
    try:
        ms = _json(art / M.MEASURES_NAME)
        rec = ms["sft.records"]
        st = ms["sft.steps"]
    except (OSError, ValueError, KeyError) as e:
        return [f"sft.ledger_balanced: measures 의 sft.records·sft.steps 를 읽지 못함 — {e}"]
    probs = []
    n_val = rec.get(
        "val", 0
    )  # 〔§42.31〕 분할을 받은 run 만 칸이 있음(검증 몫으로 뺀 수 — 없으면 0)
    if (
        rec["in"] != (rec["in"] - rec["picked"]) + n_val + rec["too_long"] + rec["used"]
        or rec["picked"] != n_val + rec["too_long"] + rec["used"]
    ):
        probs.append(
            f"sft.ledger_balanced: in {rec['in']} · picked {rec['picked']} ≠ 표집 밖 + 검증 {n_val} + 길이 초과 {rec['too_long']} + 쓴 {rec['used']}"
        )
    R = st["records_per_step"]
    spe = rec["used"] // R if R else 0
    if any(x != rec["used"] - spe * R for x in rec["dropped_tail"]):
        probs.append(
            f"sft.ledger_balanced: 바퀴별 버린 나머지 {rec['dropped_tail']} ≠ {rec['used'] - spe * R}"
        )
    return probs


def trace_matches_problems(final: Path, trace: Path) -> list[str]:
    """sft.trace_matches — final checkpoint.json 의 step·tokens_seen = trace 마지막 줄 걸음 · 토큰 합."""
    try:
        meta = _json(final / "checkpoint.json")
        rows = trace_rows(trace)
    except (OSError, ValueError) as e:
        return [f"sft.trace_matches: 읽지 못함 — {e}"]
    if (
        not rows
        or meta.get("step") != rows[-1]["step"]
        or meta.get("tokens_seen") != sum(r["tokens"] for r in rows)
    ):
        return [
            f"sft.trace_matches: checkpoint.json step·tokens_seen({meta.get('step')}·{meta.get('tokens_seen')}) ≠ trace"
        ]
    return []


def final_problems(
    art: Path, p: SftParams, manifest_line: str | None, init_dir: Path | None, src_dir: Path | None
) -> list[str]:
    """final 의 checkpoint 검사 · 끝 토큰 · 턴 끝 · 모델 설정 토큰 · 틀 이어 받음(sft.md §10)."""
    probs = checkpoint_problems(art, manifest_line=manifest_line, native=True)
    try:
        meta = _json(art / "checkpoint.json")
    except (OSError, ValueError):
        return probs
    init = meta.get("init") or {}
    if init.get("mode") != "continued" or init.get("from_content_id") != init_cid(p):
        probs.append(
            f"checkpoint.meta_shape: init 이 {{mode: continued, from_content_id: init}} 가 아님: {init}"
        )
    tr = meta.get("training")
    want_keys = TRAINING_KEYS + (TRAINING_LORA_KEYS if p.lora is not None else ())
    if (
        not isinstance(tr, dict)
        or [k for k in want_keys if k not in tr]
        or tr.get("kind") != "sft"
        or tr.get("method") != p.training_method
    ):
        probs.append(
            f"checkpoint.meta_shape: training 칸이 sft 꼴이 아님(키 {want_keys} · method = {p.training_method})"
        )
    # checkpoint.lora_merged · checkpoint.lora_adapter_shape · sft.lora_meta(sft.md §10 6 — 회차 LN)
    probs += lora_artifact_problems(art, p, init_dir)
    if init_dir is None or src_dir is None:
        probs.append("sft.template_carried: 입력 init·틀 출처를 출력 루트에서 찾지 못함")
        return probs
    probs += carried_problems(art, meta, init_dir, src_dir)
    from ._vendor.pmodel_train import determinism as DT  # noqa: PLC0415

    probs += DT.finite_problems(art / "model", check="sft.finite_weights")
    return probs


def eos_preserved_problems(
    art: Path, init_dir: Path, src_dir: Path | None
) -> tuple[list[str], list[int] | None]:
    """checkpoint.eos_preserved — 앞 체크포인트(init, 기반 출발이면 chat_source 도)의 끝 목록을 모두 포함. 반환 (문제, 산출 끝 목록)."""
    probs: list[str] = []
    got = eos_list(art / "model" / "generation_config.json")
    for name, d in (("init", init_dir), ("chat_source", src_dir if src_dir != init_dir else None)):
        if d is None:
            continue
        want = eos_list(d / "model" / "generation_config.json")
        if want is None:
            continue
        if got is None:
            probs.append(
                f"checkpoint.eos_preserved: {name} 에는 generation_config.json 이 있는데 산출 model/ 에 없음(끝 토큰 {want})"
            )
        elif [x for x in want if x not in got]:
            probs.append(
                f"checkpoint.eos_preserved: 산출 끝 토큰 {got} 에 {name} 의 {[x for x in want if x not in got]} 가 빠짐"
            )
    return probs, got


def carried_problems(art: Path, meta: dict[str, Any], init_dir: Path, src_dir: Path) -> list[str]:
    """final·어댑터 산출이 같이 쓰는 이어 받음 검사(sft.md §10): checkpoint.eos_preserved · sft.turn_end_eos · sft.config_tokens_unchanged · sft.template_carried."""
    model = art / "model"
    probs, got = eos_preserved_problems(art, init_dir, src_dir)
    # sft.turn_end_eos — 렌더에서 다시 센 턴 끝 토큰이 끝 목록에
    #   틀 줄을 고르는 열쇠 = 산출 토크나이저의 채팅 틀 sha256 · 틀 글이 없으면 산출 checkpoint.json training.template.official_sha256(산출 안 기록 —
    #   재셈이 산출만으로 자립하게, 2026-11-30 훅 시험 보완). 틀이 없거나 출처와 다른 것은 sft.template_carried 가 따로 잡음
    try:
        off = C.official_template(art / "tokenizer")
        key = (
            C.sha256_text(off)
            if off is not None
            else ((meta.get("training") or {}).get("template") or {}).get("official_sha256")
        )
        entry = C.marks_table()["entries"].get(str(key))
        te = vocab_map(art / "tokenizer")[0].get(str(entry["turn_end"])) if entry else None
    except (OSError, ValueError, KeyError):
        te = None
    if te is None or got is None or te not in got:
        probs.append(
            f"sft.turn_end_eos: 턴 끝 토큰(id {te})이 산출 generation_config.json 끝 목록 {got} 에 없음"
        )
    # sft.config_tokens_unchanged
    try:
        a = text_config(_json(model / "config.json"))
        b = text_config(_json(init_dir / "model" / "config.json"))
        diff = [
            k
            for k in ("eos_token_id", "bos_token_id", "pad_token_id", "vocab_size")
            if a.get(k) != b.get(k)
        ]
    except (OSError, ValueError) as e:
        diff = [f"읽지 못함 — {e}"]
    if diff:
        probs.append(f"sft.config_tokens_unchanged: model/config.json 의 {diff} 가 init 과 다름")
    # sft.template_carried — tokenizer/ 바이트 = 틀 출처 · 선언
    sa = (
        {f.name: f.read_bytes() for f in sorted((art / "tokenizer").iterdir())}
        if (art / "tokenizer").is_dir()
        else {}
    )
    sb = {f.name: f.read_bytes() for f in sorted((src_dir / "tokenizer").iterdir())}
    if sa != sb:
        probs.append("sft.template_carried: tokenizer/ 파일 바이트가 틀 출처와 다름")
    try:
        imeta = _json(init_dir / "checkpoint.json")
        smeta = _json(src_dir / "checkpoint.json")
    except (OSError, ValueError):
        imeta, smeta = {}, {}
    d_out = meta.get("declaration") or {}
    d_in = imeta.get("declaration") or {}
    d_src = smeta.get("declaration") or {}
    if d_out.get("chat_template") != "from_tokenizer" or d_out.get("thinking") != d_src.get(
        "thinking"
    ):
        probs.append(
            "sft.template_carried: 선언 chat_template·thinking 이 틀 출처의 것(from_tokenizer)이 아님"
        )
    for k in ("arch", "released", "license"):
        if k in d_in and d_out.get(k) != d_in.get(k):
            probs.append(f"sft.template_carried: 선언 {k} 가 init 과 다름")
    if meta.get("bos") != smeta.get("bos"):  # 〔판 2 — §42.3〕 산출 bos = 틀 출처의 것
        probs.append("sft.template_carried: bos 가 틀 출처와 다름")
    return probs


#: 〔T3-S — §42.28 ④〕 export-adapter 가 lora_final 에서 바이트 그대로 꺼내는 파일(model/generation_config.json 은 있을 때만) · tokenizer/ 는 폴더 통째
EXPORT_FILES = (
    "adapter/adapter_config.json",
    "adapter/adapter_model.safetensors",
    "model/config.json",
    "model/generation_config.json",
    "tokenizer-audit.json",
)


def export_meta(lf_meta: dict[str, Any], lora_final_cid: str) -> dict[str, Any]:
    """export-adapter 의 checkpoint.json — lora_final 의 것에서 format = peft_lora · exported_from = lora_final content_id 만 바꾸고 나머지 칸 그대로(§42.28 ④)."""
    return {**lf_meta, "format": "peft_lora", "exported_from": lora_final_cid}


def export_bytes_problems(art: Path, lf_dir: Path | None, lora_final_cid: str | None) -> list[str]:
    """sft.export_bytes(도구 범위 — §42.28 ④): 꺼낸 파일이 lora_final 의 같은 파일과 바이트 같음(adapter/ 둘 · model/config.json · 있으면 generation_config.json ·
    tokenizer/ 파일 집합과 바이트 · tokenizer-audit.json) · checkpoint.json = lora_final 의 것 + format peft_lora · exported_from."""
    if lf_dir is None:
        return ["sft.export_bytes: 입력 lora_final 을 출력 루트에서 찾지 못함"]
    probs = []
    for rel in EXPORT_FILES:
        a, b = art / rel, lf_dir / rel
        if not b.is_file() and rel == "model/generation_config.json":
            if a.exists():
                probs.append(f"sft.export_bytes: lora_final 에 없는 {rel} 가 산출에 있음")
            continue
        if not a.is_file() or not b.is_file() or a.read_bytes() != b.read_bytes():
            probs.append(
                f"sft.export_bytes: {rel} 가 lora_final 의 같은 파일과 바이트가 다름(또는 없음)"
            )
    ta = {f.name: f.read_bytes() for f in sorted((art / "tokenizer").glob("*")) if f.is_file()}
    tb = {f.name: f.read_bytes() for f in sorted((lf_dir / "tokenizer").glob("*")) if f.is_file()}
    if ta != tb:
        probs.append(
            f"sft.export_bytes: tokenizer/ 가 lora_final 과 다름(파일 {sorted(set(ta) ^ set(tb))[:3]} · "
            f"바이트 다름 {sorted(k for k in set(ta) & set(tb) if ta[k] != tb[k])[:3]})"
        )
    try:
        got = _json(art / "checkpoint.json")
        want = export_meta(_json(lf_dir / "checkpoint.json"), str(lora_final_cid))
    except (OSError, ValueError) as e:
        return [*probs, f"sft.export_bytes: checkpoint.json 을 읽지 못함 — {e}"]
    if got != want:
        diff = sorted(k for k in set(got) | set(want) if got.get(k) != want.get(k))
        probs.append(
            f"sft.export_bytes: checkpoint.json 이 lora_final 의 것 + format·exported_from 과 다름(칸 {diff[:5]})"
        )
    return probs


def adapter_train_problems(
    art: Path, p: SftParams, manifest_line: str | None, init_dir: Path | None, src_dir: Path | None
) -> list[str]:
    """train-adapter 의 adapter 산출 검사(§42.28 ③): 타입 checks·requires(adapter.files_present · adapter.meta_shape · checkpoint.tokenizer_line_matches ·
    checkpoint.eos_preserved · checkpoint.lora_adapter_shape) + final 과 같은 도구 검사(sft.turn_end_eos · sft.config_tokens_unchanged · sft.template_carried ·
    sft.finite_weights(A·B) · sft.lora_meta) + init·training 꼴(final 과 같은 칸)."""
    from .ckcheck import adapter_problems  # noqa: PLC0415

    probs = adapter_problems(art, manifest_line=manifest_line)
    try:
        meta = _json(art / "checkpoint.json")
    except (OSError, ValueError):
        return probs
    init = meta.get("init") or {}
    if init.get("mode") != "continued" or init.get("from_content_id") != init_cid(p):
        probs.append(
            f"adapter.meta_shape: init 이 {{mode: continued, from_content_id: init}} 가 아님: {init}"
        )
    tr = meta.get("training")
    want_keys = TRAINING_KEYS + TRAINING_LORA_KEYS
    if (
        not isinstance(tr, dict)
        or [k for k in want_keys if k not in tr]
        or tr.get("kind") != "sft"
        or tr.get("method") != "lora"
    ):
        probs.append(f"adapter.meta_shape: training 칸이 sft LoRA 꼴이 아님(키 {want_keys})")
    probs += lora_meta_problems(art, p)
    probs += lora_type_problems(art, init_dir, merged=False)
    if init_dir is None or src_dir is None:
        probs.append("sft.template_carried: 입력 init·틀 출처를 출력 루트에서 찾지 못함")
        return probs
    probs += carried_problems(art, meta, init_dir, src_dir)
    from ._vendor.pmodel_train import determinism as DT  # noqa: PLC0415

    probs += DT.finite_problems(art / "adapter", check="sft.finite_weights")
    return probs


def adapter_export_problems(
    art: Path,
    manifest_line: str | None,
    init_dir: Path | None,
    lf_dir: Path | None,
    lora_final_cid: str | None,
) -> list[str]:
    """export-adapter 의 adapter 산출 검사(§42.28 ④): adapter.files_present · adapter.meta_shape · checkpoint.tokenizer_line_matches · checkpoint.eos_preserved ·
    checkpoint.lora_adapter_shape · sft.export_bytes(학습 검사는 해당 없음)."""
    from .ckcheck import adapter_problems  # noqa: PLC0415

    probs = adapter_problems(art, manifest_line=manifest_line)
    probs += lora_type_problems(art, init_dir, merged=False)
    if init_dir is None:
        probs.append("checkpoint.eos_preserved: 입력 init 을 출력 루트에서 찾지 못함")
    else:
        probs += eos_preserved_problems(art, init_dir, None)[0]
    probs += export_bytes_problems(art, lf_dir, lora_final_cid)
    return probs


def _order(trace_dir: Path) -> dict[str, Any]:
    return _json(trace_dir / "data_order.json")


def segment_meta_problems(art: Path, p: SftParams, trace_dir: Path, role: str) -> list[str]:
    """sft.alarm_points_listed 의 산출 칸 — point 는 checkpoint.json training 의 segment_key = 다시 센 조각 열쇠 · until_share = data_order 의 끝 몫 ·
    step = round(until_share × T)(표본이면 sample_steps). final 은 두 칸이 없어야(sft.md §14)."""
    try:
        tr = _json(art / "checkpoint.json").get("training") or {}
        step = _json(art / "checkpoint.json").get("step")
        order = _order(trace_dir)
    except (OSError, ValueError) as e:
        return [f"sft.alarm_points_listed: 읽지 못함 — {e}"]
    us = order.get("until_share")
    if role == "final":
        if "segment_key" in tr or "until_share" in tr or us is not None:
            return [
                "sft.alarm_points_listed: train 산출(final)에 조각 칸(segment_key·until_share)이 있음"
            ]
        return []
    probs = []
    if us is None or tr.get("until_share") != us:
        probs.append(
            f"sft.alarm_points_listed: point 의 until_share {tr.get('until_share')!r} ≠ data_order {us!r}"
        )
        return probs
    want = SG.segment_key(
        params_digest(p),
        us,
        p.records.content_id,
        init_cid(p),
        p.chat_source.content_id if p.chat_source else None,
    )
    if tr.get("segment_key") != want:
        probs.append("sft.alarm_points_listed: point 의 segment_key 가 다시 센 조각 열쇠와 다름")
    end = order.get("sample_steps", SG.point_step(us, int(order["steps"])))
    if step != end:
        probs.append(f"sft.alarm_points_listed: point step {step} ≠ round(until_share × T) = {end}")
    return probs


def state_meta_problems(art: Path, p: SftParams, trace_dir: Path | None) -> list[str]:
    """train_state 의 칸이 이 run 의 파라미터·입력에서 다시 센 값과 같은가(sft.md §14 — 다음 조각 edges.resume_same 의 재료)."""
    st = _json(art / "state.json")
    want = {
        "records": p.records.content_id,
        "init": init_cid(p),
        "chat_source": p.chat_source.content_id if p.chat_source else None,
        "params_digest": params_digest(p),
        "num_gpus": p.num_gpus,
    }
    diff = [k for k, v in want.items() if st.get(k) != v]
    probs = [f"state.sft_shape: state.json 의 {diff} 가 이 run 과 다름"] if diff else []
    if st.get("segment_key") != SG.segment_key(
        want["params_digest"],
        st.get("until_share"),
        want["records"],
        want["init"],
        want["chat_source"],
    ):
        probs.append("state.sft_shape: state.json segment_key 가 다시 센 조각 열쇠와 다름")
    if trace_dir is not None:
        order = _order(trace_dir)
        rows = trace_rows(trace_dir)
        if st.get("steps") != order.get("steps") or not rows or rows[-1]["step"] != st.get("step"):
            probs.append("state.sft_shape: state.json steps·step 이 짝 trace 와 다름")
    return probs


def alarm_points_listed_problems(art: Path, p: SftParams) -> list[str]:
    """sft.alarm_points_listed(sft.md §14) — measure sft.forgetting_probe 의 지점 걸음: 목록 지점(alarm_points)이면 round(몫 × T), 아니면 몫 = 걸음 ÷ T ·
    지점이 이번 run 구간(시작 − 1 … 마지막) 안 · 시작·끝 지점을 모두 포함. 조기 신호가 없는 run(probe 없음)은 measure 가 null 이어야."""
    try:
        ms = _json(art / M.MEASURES_NAME)
    except (OSError, ValueError) as e:
        return [f"sft.alarm_points_listed: measures 를 읽지 못함 — {e}"]
    fp = ms.get("sft.forgetting_probe")
    if p.probe is None:
        return (
            []
            if fp is None
            else ["sft.alarm_points_listed: probe 를 받지 않은 run 에 sft.forgetting_probe 가 있음"]
        )
    if not isinstance(fp, dict):
        return ["sft.alarm_points_listed: probe 를 받은 run 에 sft.forgetting_probe 가 없음"]
    T = (ms.get("sft.steps") or {}).get("T")
    shares = list(p.alarm_points or [])
    probs = []
    for pt in fp.get("points") or []:
        share, step = pt.get("share"), pt.get("step")
        if share in shares:
            if step != SG.point_step(share, T):
                probs.append(
                    f"sft.alarm_points_listed: 지점 {share} 의 걸음 {step} ≠ round(몫 × T)"
                )
        elif not (isinstance(step, int) and T and share == round(step / T, 6)):
            probs.append(f"sft.alarm_points_listed: 목록 밖 지점의 몫 {share} ≠ 걸음 {step} ÷ T")
    return probs


SAVE_POINT_KEYS = ("epoch", "step", "steps_total")
#: 조각 칸(train-part 의 point 만) — 저장점에는 없어야(sft.md §42.22 ②)
SEGMENT_KEYS = ("segment_key", "until_share")


def save_point_listed_problems(art: Path, p: SftParams, trace_dir: Path | None) -> list[str]:
    """sft.save_point_listed(sft.md §42.22 ② — train-keep 의 epoch_point): checkpoint.json training.save_point{epoch, step, steps_total} ·
    epoch = save_epoch · step = epoch × ⌊쓴 기록 ÷ 걸음당 기록⌋(표본이 못 미치면 reached = false · step = 표본 마지막 걸음) · checkpoint step = save_point.step ·
    steps_total = data_order steps · 그 걸음의 trace 줄이 있음 · tokens_seen = trace 의 그 걸음까지 누적 · 조각 칸 없음 ·
    measure sft.steps.save_point{epoch, step, tokens_seen, loss} = 같은 값(loss = 그 걸음 trace 손실)."""
    tag = "sft.save_point_listed"
    try:
        meta = _json(art / "checkpoint.json")
        ms = _json(art / M.MEASURES_NAME)
    except (OSError, ValueError) as e:
        return [f"{tag}: 읽지 못함 — {e}"]
    if trace_dir is None:
        return [f"{tag}: 짝 sft_trace 산출물을 찾지 못함"]
    try:
        order = _order(trace_dir)
        rows = trace_rows(trace_dir)
    except (OSError, ValueError) as e:
        return [f"{tag}: 짝 trace 를 읽지 못함 — {e}"]
    tr = meta.get("training") or {}
    sp = tr.get("save_point")
    if not isinstance(sp, dict) or [k for k in SAVE_POINT_KEYS if k not in sp]:
        return [
            f"{tag}: checkpoint.json training.save_point 가 {list(SAVE_POINT_KEYS)} 꼴이 아님: {sp!r}"
        ]
    probs = []
    seg = [k for k in SEGMENT_KEYS if k in tr]
    if seg:
        probs.append(f"{tag}: 저장점에 조각 칸 {seg} 이 있음")
    used, per = order.get("records_used"), order.get("records_per_step")
    if p.save_epoch is None or not isinstance(used, int) or not isinstance(per, int) or per < 1:
        return [*probs, f"{tag}: save_epoch·data_order(records_used·records_per_step)를 읽지 못함"]
    want = save_epoch_step(p.save_epoch, used, per)
    step = sp.get("step")
    if sp.get("epoch") != p.save_epoch:
        probs.append(f"{tag}: save_point.epoch {sp.get('epoch')!r} ≠ save_epoch {p.save_epoch}")
    if sp.get("steps_total") != order.get("steps"):
        probs.append(
            f"{tag}: save_point.steps_total {sp.get('steps_total')!r} ≠ data_order steps {order.get('steps')}"
        )
    if "reached" in sp:
        last = order.get("sample_steps")
        if last is None:
            probs.append(f"{tag}: 표본이 아닌 run 의 저장점에 reached 칸이 있음")
        elif sp["reached"] is True and step != want:
            probs.append(f"{tag}: 표본 저장점 step {step} ≠ 바퀴 끝 걸음 {want}(reached = true)")
        elif sp["reached"] is False and not (step == last and last < want):
            probs.append(
                f"{tag}: 표본 저장점(reached = false) step {step} ≠ 표본 마지막 걸음 {last}(< {want})"
            )
        elif not isinstance(sp["reached"], bool):
            probs.append(f"{tag}: save_point.reached {sp['reached']!r} 가 참·거짓이 아님")
    elif step != want:
        probs.append(
            f"{tag}: save_point.step {step!r} ≠ save_epoch × ⌊쓴 기록 ÷ 걸음당 기록⌋ = {want}"
        )
    if meta.get("step") != step:
        probs.append(f"{tag}: checkpoint.json step {meta.get('step')!r} ≠ save_point.step {step!r}")
    upto = [r for r in rows if isinstance(step, int) and r["step"] <= step]
    row = next((r for r in rows if r["step"] == step), None)
    # 저장점의 sft.trace_matches(final 은 trace 마지막 줄 — 저장점은 그 걸음 줄·누적)
    if row is None:
        probs.append(f"sft.trace_matches: 저장 걸음 {step} 의 trace 줄이 없음")
    elif meta.get("tokens_seen") != sum(r["tokens"] for r in upto):
        probs.append(
            f"sft.trace_matches: 저장점 tokens_seen {meta.get('tokens_seen')} ≠ trace 의 걸음 {step} 까지 누적 {sum(r['tokens'] for r in upto)}"
        )
    msp = (ms.get("sft.steps") or {}).get("save_point")
    want_m = (
        {
            "epoch": sp.get("epoch"),
            "step": step,
            "tokens_seen": meta.get("tokens_seen"),
            "loss": row["loss"],
        }
        if row is not None
        else None
    )
    if want_m is not None and "reached" in sp:
        want_m["reached"] = sp["reached"]
    if (
        want_m is not None and getattr(p, "split", None) is not None
    ):  # 〔§42.31〕 분할을 받은 run — 그 걸음의 검증 손실(sft.loss.val 의 같은 걸음 점)
        pts = ((ms.get("sft.loss") or {}).get("val") or {}).get("points") or []
        want_m["val_loss"] = next(
            (x.get("loss") for x in pts if x.get("step") == sp.get("step")), None
        )
    if want_m is not None and msp != want_m:
        probs.append(f"{tag}: measure sft.steps.save_point {msp!r} ≠ 저장점·trace 의 값 {want_m!r}")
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
    """단독 재검사: 같은 parents·같은 params 로 만든 다른 역할의 산출물(같은 실행의 짝 — cpt checks._sibling 과 같은 규칙)."""
    out = art.parents[2]
    mf = M.read_manifest(art) or {}
    body = M.read_resolved_config(art / M.RESOLVED_CONFIG_NAME)["body"]
    for mp in sorted(out.glob(f"{TOOL}/*/*/{M.MANIFEST_NAME}")):
        m = M.read_manifest(mp.parent) or {}
        if m.get("parents") != mf.get("parents") or m.get("type") != ROLES[role]:
            continue
        b = M.read_resolved_config(mp.parent / M.RESOLVED_CONFIG_NAME)["body"]
        # 〔T3-S〕 같은 파라미터의 다른 명령(train · train-keep · train-adapter)이 한 출력 루트에 있으면 명령까지 같은 짝을 고름
        if (
            b.get("role") == role
            and b["params"] == body["params"]
            and b.get("command") == body.get("command")
        ):
            return mp.parent
    return None


def postcheck(
    art: Path,
    role: str | None = None,
    *,
    params: SftParams | None = None,
    manifest_line: str | None = None,
    trace_dir: Path | None = None,
    records_dir: Path | None = None,
    init_dir: Path | None = None,
    src_dir: Path | None = None,
    used: list[str] | None = None,
    plan: Plan | None = None,
    lora_final_dir: Path | None = None,
    val_ids: list[str] | None = None,
) -> list[str]:
    """산출물 하나의 종료 검사. 단독 재검사는 role·params·line 을 manifest·resolved_config 에서, 짝·입력은 출력 루트에서 찾는다.
    〔S-full〕 val_ids = 분할을 받은 학습 run 의 검증 id(실행 중 — 단독 재검사는 출력 루트의 분할 산출을 읽음)."""
    art = Path(art)
    if role is None or params is None:
        m = M.read_manifest(art)
        if m is None:
            return ["artifact.files_listed: manifest 가 없음(완성되지 않은 디렉터리)"]
        body = M.read_resolved_config(art / M.RESOLVED_CONFIG_NAME)["body"]
        role = body["role"]
        params = SftParams.model_validate(
            params_of_artifact(art, body), context={"command": body.get("command")}
        )
        manifest_line = m.get("tokenizer_line")
    if role in (
        "partition",
        "ids",
        "compare",
    ):  # 〔S-full — §42.31·§42.32〕 학습 없는 명령의 산출(ids.py)
        from . import ids as IDS  # noqa: PLC0415

        return IDS.postcheck(art, role, params, records_dir=records_dir, trace_dir=trace_dir)
    root = input_root(art.parents[2])
    rd = records_dir or (
        _find_dir(root, params.records.content_id) if params.records is not None else None
    )
    idir = init_dir or _find_dir(root, init_cid(params))
    if init_dir is None and idir is not None and params.init_points is not None:
        idir = idir / "points" / str(params.init_point_tokens)  # 학습 곡선 출발 — 묶음의 그 지점
    sdir = src_dir or (
        _find_dir(root, params.chat_source.content_id) if params.chat_source else idir
    )
    if role == "report":
        from . import preflight as PF  # noqa: PLC0415

        if plan is None and idir is not None and sdir is not None:
            plan = Plan(init_dir=idir, src_m=M.read_manifest(sdir) or {})
        eq = equipment_of(params, plan) if plan is not None else None
        probs = PF.shape_problems(art) + PF.recompute_problems(art, params, eq)
        if eq is None:
            probs.append(
                "sft.preflight_recompute: 입력 init·틀 출처를 출력 루트에서 찾지 못해 equipment 를 대조하지 못함"
            )
    elif (
        role == "epoch_point"
    ):  # 〔A2 — §42.22 ②〕 final 과 같은 목록 · sft.alarm_points_listed 자리에 sft.save_point_listed(trace_matches 도 그 걸음까지로)
        probs = final_problems(art, params, manifest_line, idir, sdir)
        td = trace_dir or _sibling(art, "trace")
        if td is None:
            probs.append("sft.trace_matches: 짝 sft_trace 산출물을 찾지 못함")
        else:
            probs += schedule_recompute_problems(td, params)
        probs += save_point_listed_problems(art, params, td)
        probs += ledger_problems(art)
    elif role in ("final", "point"):
        probs = final_problems(art, params, manifest_line, idir, sdir)
        td = trace_dir or _sibling(art, "trace")
        if td is None:
            probs.append("sft.trace_matches: 짝 sft_trace 산출물을 찾지 못함")
        else:
            probs += trace_matches_problems(art, td)
            probs += schedule_recompute_problems(td, params)
            probs += segment_meta_problems(art, params, td, role)
        probs += ledger_problems(art)
        probs += alarm_points_listed_problems(art, params)
    elif role == "trace":
        probs = trace_problems(art)
        if not probs:
            probs += schedule_recompute_problems(art, params)
            if rd is None:
                probs.append("sft.order_recompute: 입력 records 를 출력 루트에서 찾지 못함")
            else:
                probs += order_recompute_problems(art, params, rd, used, val_ids)
        probs += ledger_problems(art)
        probs += alarm_points_listed_problems(art, params)
    elif (
        role == "adapter"
    ):  # 〔T3-S — §42.28 ③④〕 명령 = 입력으로 가름(lora_final 을 받은 run = export-adapter)
        if params.lora_final is not None:
            lfd = lora_final_dir or _find_dir(root, params.lora_final.content_id)
            probs = adapter_export_problems(
                art, manifest_line, idir, lfd, params.lora_final.content_id
            )
        else:
            probs = adapter_train_problems(art, params, manifest_line, idir, sdir)
            td = trace_dir or _sibling(art, "trace")
            if td is None:
                probs.append("sft.trace_matches: 짝 sft_trace 산출물을 찾지 못함")
            else:
                probs += trace_matches_problems(art, td)
                probs += schedule_recompute_problems(td, params)
            probs += ledger_problems(art)
    elif role == "train_state":
        probs = SG.state_problems(art)
        td = trace_dir or _sibling(art, "trace")
        if not probs:
            probs += state_meta_problems(art, params, td)
    else:
        return [f"모르는 역할 {role!r}"]
    probs += absolute_path_problems(art, machine_roots(), check="sft.no_absolute_paths")
    probs += common_artifact_problems(art, MEASURES)
    return probs
