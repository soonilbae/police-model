# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N806 — 모듈 한두 글자 별칭·계약 기호 R(걸음당 기록 수)
"""sft 시작 전·종료 검사(docs/tools/sft.md §10·§13·§14, 공통 §A5, D2-0048) — 구현 회차 S1.

- `precheck(raw_params, out, names, tok_root)` — 시작 전 전수 조사(tool.toml [precheck].items). 실패를 한 번에 모은다. 기록은 **전수**로 렌더·이중 대조·
  접두·길이를 본다(승인 뒤 틀이 바뀌는 길을 막음 — sft.md §13). tok_root 를 주면 쓰는 기록의 토큰·가림을 `<tok_root>/<캐시 서명 앞 16자>/` 에 캐시로 씀
  (학습이 읽음 — 같은 서명의 완료 캐시가 있으면 다시 쓰지 않음, 검사는 언제나 전수).
- `postcheck(art, role, …)` — 산출물 하나의 종료 검사(types checks ∪ requires + 도구 검사 + 공통 셋). 통과해야 manifest 를 쓴다.
S1 범위 밖 줄(경보·파일럿·점검 대조 — S2·S4)은 선언·코드에 아직 없다. 엔진이 없어도 import 된다(엔진이 필요한 항목만 engine_missing).
"""

from __future__ import annotations

import hashlib
import json
import math
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION
from . import chat as C
from . import data as D
from . import schedule as SC
from ._vendor import keyindex
from ._vendor import manifest as M
from ._vendor.pmodel_train.lossfn import FUSED_LOSS_CHUNK_TOKENS, FUSED_LOSS_MODEL_TYPES
from .ckcheck import checkpoint_problems
from .params import ADDED_PARAMS_OMIT_IF_DEFAULT, SftParams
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
#: 실행 열쇠 밖(산출 바이트를 바꾸지 않음) — headroom_share: 사전 메모리 검사만 · resume_every_steps: 재개 간격 · gpu_peak_tflops: 점검 ⑦ MFU 보고용 장비 값
CACHE_IGNORE = ("headroom_share", "resume_every_steps", "gpu_peak_tflops")
OUTDATED: dict[str, str] = {}
ROLES = {"final": "checkpoint_native", "trace": "sft_trace", "report": "sft_preflight"}
COMMAND_ROLES = {"train": ("final", "trace"), "preflight": ("report",)}
#: 제어 입력(권리·parents 밖 — sft.md §3) 역할 → 타입. 명령별: train = preflight(edges.preflight_same), preflight = probe(edges.probe_same — 점검 ⑨)
CONTROL_TYPES = {"preflight": "sft_preflight", "probe": "forgetting_probe"}
CONTROL_BY_COMMAND = {"train": ("preflight",), "preflight": ("probe",)}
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
    "sft.sample",
    "sft.extrapolated_full",
    "sft.test_knobs",
    "sft.wall_seconds",
    "sft.peak_rss_mb",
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
    return d


def _digest(d: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(d, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def params_digest(p: SftParams) -> str:
    """이음 대조 열쇠(sft.md §12) — 실행 열쇠 파라미터 전부(cache_ignore 만 뺌, 표본 상한 limit 도 뺌 — 같은 학습의 앞부분)의 sha256 16진."""
    d = params_for_identity(p)
    d.pop("limit", None)
    return _digest(d)


def pilot_digest(p: SftParams) -> str:
    """파일럿 대조 열쇠(sft.md §8.2 판 2) — params_digest 에서 records_share·seed 를 더 뺌."""
    d = params_for_identity(p)
    for k in ("limit", "records_share", "seed"):
        d.pop(k, None)
    return _digest(d)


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
    """산출 parents — records·init·chat_source(토크나이저·틀·생성 설정이 산출에 실림 — 권리 최솟값 전파 대상, sft.md §3)."""
    out = [
        {"role": "records", "content_id": p.records.content_id},
        {"role": "init", "content_id": p.init.content_id},
    ]
    if p.chat_source is not None:
        out.append({"role": "chat_source", "content_id": p.chat_source.content_id})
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


def _command_fit(plan: Plan, p: SftParams, command: str) -> None:
    """params.command_fit — 명령별로 받는 파라미터(sft.md §3·§12): preflight = gpu_peak_tflops 필수 · preflight 입력 안 받음,
    train = gpu_peak_tflops·probe 안 받음(probe 의 조기 신호 채점은 구현 회차 S4)."""
    if command == "preflight":
        if p.gpu_peak_tflops is None:
            plan.fail(
                "params.command_fit",
                "param_invalid",
                "preflight 는 gpu_peak_tflops 가 필요합니다(config compute.gpu_peak_bf16_tflops — 점검 ⑦ MFU 보고)",
            )
        if p.preflight is not None:
            plan.fail(
                "params.command_fit",
                "param_invalid",
                "preflight 는 preflight 입력(승인된 점검)을 받지 않습니다 — 점검을 받는 쪽은 train 입니다",
            )
    elif command == "train":
        if p.gpu_peak_tflops is not None:
            plan.fail(
                "params.command_fit",
                "param_invalid",
                "train 은 gpu_peak_tflops 를 받지 않습니다(preflight 만 — 점검 ⑦ MFU 보고용)",
            )
        if p.probe is not None:
            plan.fail(
                "params.command_fit",
                "param_value_not_implemented",
                "train 의 probe(학습 안 조기 신호 채점 — sft.md §8.1 ③)는 구현 회차 S4 에서 구현됩니다(판 1 S2: preflight 의 점검 ⑨ 만)",
            )


def model_config_sha256(init_dir: Path) -> str | None:
    f = init_dir / "model" / "config.json"
    return "sha256:" + hashlib.sha256(f.read_bytes()).hexdigest() if f.is_file() else None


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
    }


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

    plan = Plan()
    for k in sorted(set(raw_params) & set(OUTDATED)):
        plan.fail("params.outdated", "param_invalid", f"없어진 키 `{k}` — {OUTDATED[k]}")
    try:
        p = SftParams.model_validate(raw_params)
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
    root = input_root(out)
    plan.root = root
    is_sample = p.limit is not None
    # inputs.manifest · inputs.types
    refs = [("records", p.records), ("init", p.init)] + (
        [("chat_source", p.chat_source)] if p.chat_source else []
    )
    got: dict[str, tuple[Path, dict[str, Any]]] = {}
    for role, ref in refs:
        try:
            got[role] = _read_any(root, role, ref)
        except Fail as e:
            plan.fail("inputs.manifest", e.error_type, e.message)
    for role in CONTROL_BY_COMMAND.get(command, ()):
        ref = getattr(p, role)
        if ref is None:
            continue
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
        plan.control_dirs[role] = d
    if len(got) != len(refs):
        return plan
    plan.records_dir, plan.records_m = got["records"]
    plan.init_dir, plan.init_m = got["init"]
    if plan.records_m.get("type") != RECORDS_TYPE:
        plan.fail(
            "inputs.types",
            "input_invalid",
            f"records 의 타입이 {plan.records_m.get('type')!r} 입니다 — 지시학습은 mix 가 낸 {RECORDS_TYPE} 만 받습니다(차단·몫 대조를 거친 자료 — sft.md §3)",
        )
    for role in ("init", "chat_source"):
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
        #   그리고 config vocab_size · model_family · declaration.arch 같음(sft.md §4.1)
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
                "template.marked_known", "internal_error", f"TPL_MARKS_V1 표를 읽지 못함 — {e}"
            )
            table = {"entries": {}}
        plan.entry = table["entries"].get(plan.official_sha)
        if plan.entry is None:
            plan.fail(
                "template.marked_known",
                "template_unmarked",
                f"채팅 틀(sha256 {plan.official_sha[:12]})의 응답 표시 사본이 도구 표 TPL_MARKS_V1 에 없습니다",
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
    vm, _ = vocab_map(plan.src_dir / "tokenizer")
    if plan.entry is not None:
        plan.turn_end_id = vm.get(str(plan.entry["turn_end"]))
        try:
            el = eos_list(plan.src_dir / "model" / "generation_config.json")
        except (OSError, ValueError):
            el = None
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
    if "probe" in plan.control_dirs:
        from . import probe as PR  # noqa: PLC0415

        PR.probe_same_check(plan, plan.control_dirs["probe"])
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
            rnd = C.Renderer(plan.src_dir / "tokenizer", sdecl.get("thinking"), plan.entry)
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
            )
            plan.survey = sv
            _survey_findings(plan, sv, p)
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
    """env.disk_free 의 어림(× DISK_MARGIN 은 부르는 쪽) — 전체 학습은 판 1 식 그대로, LoRA 는 학습 상태가 어댑터 몫만."""
    if lora_params is None:
        return n_par * 2 + (
            n_par * 16 if command == "preflight" else (n_par * 16 * 2 if resume_every else 0)
        )
    return (n_par + lora_params) * 2 + (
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
    """measure sft.lora(sft.md §15 — {r, alpha, targets, dropout, trainable_params, trainable_share}) — 전체 학습이면 None(재지 않음).
    trainable_share 의 분모 = init checkpoint.json params(전체 매개변수 — 0 이면 null)."""
    if p.lora is None or plan.lora_params is None:
        return None
    total = int(plan.init_meta.get("params") or 0)
    return {
        **p.lora.model_dump(mode="json"),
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
    """sft.lora_merged · sft.lora_adapter_shape(sft.md §10 ⑥ — cpt §15.24 ⑨ 와 같은 뜻, 이름 앞머리만 도구 범위). 전체 학습 산출이면 training 의 LoRA 칸·adapter/ 가
    없어야 함. LoRA 산출이면 training.lora·scale·adapter_sha256(= 어댑터 파일 sha256) · 어댑터 층·모양 = lora 파라미터 · 표본 층 셋의 병합 가중치 = init + 배율 · B · A."""
    from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

    try:
        tr = _json(art / "checkpoint.json").get("training") or {}
    except (OSError, ValueError) as e:
        return [f"sft.lora_merged: checkpoint.json 을 읽지 못함 — {e}"]
    if p.lora is None:
        probs = []
        extra = [k for k in TRAINING_LORA_KEYS if k in tr]
        if extra:
            probs.append(
                f"sft.lora_merged: 전체 학습 산출의 checkpoint.json training 에 LoRA 칸 {extra} 가 있음(LoRA 산출만 — sft.md §14)"
            )
        if (art / "adapter").exists():
            probs.append("sft.lora_adapter_shape: 전체 학습 산출에 adapter/ 가 있음")
        return probs
    ad = art / "adapter"
    if not (ad / LR.ADAPTER_WEIGHTS).is_file():
        return [f"sft.lora_adapter_shape: adapter/{LR.ADAPTER_WEIGHTS} 가 없음"]
    probs = []
    want = training_lora_meta(p, LR.file_sha256(ad / LR.ADAPTER_WEIGHTS))
    got = {k: tr.get(k) for k in TRAINING_LORA_KEYS}
    if got != want:
        probs.append(
            f"sft.lora_merged: checkpoint.json training 의 LoRA 칸 {got!r} ≠ {want!r}(adapter_sha256 = 어댑터 파일 sha256)"
        )
    if init_dir is None:
        return [*probs, "sft.lora_merged: 입력 init 체크포인트를 출력 루트에서 찾지 못함"]
    spec = LR.spec_of(p.lora.model_dump())
    base = init_dir / "model"
    probs += LR.adapter_shape_problems(
        ad, spec, LR.safetensors_shapes(base), check="sft.lora_adapter_shape"
    )
    if not probs:
        probs += LR.merged_problems(art / "model", base, ad, spec, check="sft.lora_merged")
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
    }
    for (item, err), ids in sorted(sv.problems.items()):
        plan.fail(
            item,
            err,
            f"기록 {_ids_msg(ids)}에서 {words.get(item, item)} — 글은 싣지 않음(id 로 원천 확인)",
        )
    picked = len(sv.picked)
    if picked and len(sv.too_long) / picked > D.TOO_LONG_MAX_V1:
        plan.fail(
            "records.too_long_share",
            "records_too_long",
            f"seq_len {p.seq_len} 를 넘는 기록이 {len(sv.too_long)}/{picked} = {100 * len(sv.too_long) / picked:.3f}% 로 상한 {100 * D.TOO_LONG_MAX_V1}% 를 넘습니다",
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
    art: Path, p: SftParams, records_dir: Path, used: list[str] | None = None
) -> list[str]:
    """sft.order_recompute — 기록 id 를 다시 읽어 표집 수를 재계산(표집 − 길이 초과 = records_used). 실행 중 사후 검사는 쓴 기록 목록(used —
    시작 전 검사의 전수 조사)을 받아 바퀴 순서 sha·버린 나머지까지 다시 셈. 단독 재검사는 길이 초과 목록이 없어 수만 대조."""
    order = _json(art / "data_order.json")
    ids = [str(r.get("id")) for r in D.iter_records(records_dir)]
    pick = D.pick_ids(ids, p.records_share, p.seed)
    picked = [i for i in ids if i in pick]
    probs = []
    if len(picked) - order["too_long"] != order["records_used"]:
        probs.append(
            f"sft.order_recompute: 표집 {len(picked)} − 길이 초과 {order['too_long']} ≠ records_used {order['records_used']}"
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
    if (
        rec["in"] != (rec["in"] - rec["picked"]) + rec["too_long"] + rec["used"]
        or rec["picked"] != rec["too_long"] + rec["used"]
    ):
        probs.append(
            f"sft.ledger_balanced: in {rec['in']} · picked {rec['picked']} ≠ 표집 밖 + 길이 초과 {rec['too_long']} + 쓴 {rec['used']}"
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
    if init.get("mode") != "continued" or init.get("from_content_id") != p.init.content_id:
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
    # sft.lora_merged · sft.lora_adapter_shape(sft.md §10 ⑥)
    probs += lora_artifact_problems(art, p, init_dir)
    if init_dir is None or src_dir is None:
        probs.append("sft.template_carried: 입력 init·틀 출처를 출력 루트에서 찾지 못함")
        return probs
    model = art / "model"
    # checkpoint.eos_preserved — 앞 체크포인트(init, 기반 출발이면 chat_source 도)의 끝 목록을 모두 포함
    got = eos_list(model / "generation_config.json")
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
    # sft.turn_end_eos — 렌더에서 다시 센 턴 끝 토큰이 끝 목록에
    try:
        entry = C.marks_table()["entries"].get(
            C.sha256_text(C.official_template(art / "tokenizer") or "")
        )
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
    if meta.get("bos") != imeta.get("bos"):
        probs.append("sft.template_carried: bos 가 init 과 다름")
    from ._vendor.pmodel_train import determinism as DT  # noqa: PLC0415

    probs += DT.finite_problems(model, check="sft.finite_weights")
    return probs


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
        if b.get("role") == role and b["params"] == body["params"]:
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
) -> list[str]:
    """산출물 하나의 종료 검사. 단독 재검사는 role·params·line 을 manifest·resolved_config 에서, 짝·입력은 출력 루트에서 찾는다."""
    art = Path(art)
    if role is None or params is None:
        m = M.read_manifest(art)
        if m is None:
            return ["artifact.files_listed: manifest 가 없음(완성되지 않은 디렉터리)"]
        body = M.read_resolved_config(art / M.RESOLVED_CONFIG_NAME)["body"]
        role, params = body["role"], SftParams.model_validate(body["params"])
        manifest_line = m.get("tokenizer_line")
    root = input_root(art.parents[2])
    rd = records_dir or _find_dir(root, params.records.content_id)
    idir = init_dir or _find_dir(root, params.init.content_id)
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
    elif role == "final":
        probs = final_problems(art, params, manifest_line, idir, sdir)
        td = trace_dir or _sibling(art, "trace")
        if td is None:
            probs.append("sft.trace_matches: 짝 sft_trace 산출물을 찾지 못함")
        else:
            probs += trace_matches_problems(art, td)
            probs += schedule_recompute_problems(td, params)
        probs += ledger_problems(art)
    elif role == "trace":
        probs = trace_problems(art)
        if not probs:
            probs += schedule_recompute_problems(art, params)
            if rd is None:
                probs.append("sft.order_recompute: 입력 records 를 출력 루트에서 찾지 못함")
            else:
                probs += order_recompute_problems(art, params, rd, used)
        probs += ledger_problems(art)
    else:
        return [f"모르는 역할 {role!r}"]
    probs += absolute_path_problems(art, machine_roots(), check="sft.no_absolute_paths")
    probs += common_artifact_problems(art, MEASURES)
    return probs
