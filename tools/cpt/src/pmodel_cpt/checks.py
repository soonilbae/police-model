# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭(M·A·S·TL·BX·SC·TS)·계약 오류 이름(Fail)
"""cpt 시작 전·종료 검사(docs/tools/cpt.md §5, 공통 §A5, D2-0048).

- `precheck(raw_params, out, names)` — 시작 전 전수 조사(tool.toml [precheck].items 순서). 실패를 한 번에 모은다.
- `postcheck(art, role, …)` — 산출물 하나의 종료 검사(types checks ∪ requires + 도구 검사 + 공통 셋).
엔진이 없어도 import·호출된다(엔진이 필요한 항목만 engine_missing 으로 실패).
"""

from __future__ import annotations

import json
import math
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION
from . import binidx as BX
from . import tokline as TL
from ._vendor import keyindex
from ._vendor import manifest as M
from .ckcheck import checkpoint_problems
from .params import ADDED_PARAMS_OMIT_IF_DEFAULT, TrainParams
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
COMMAND = "train"
ENGINE_DISTS = (
    "torch",
    "transformers",
    "tokenizers",
    "safetensors",
    "accelerate",
    "huggingface-hub",
)
IMPLEMENTED = {"engine": ["hf"], "training_method": ["full"]}
CACHE_IGNORE = (
    "log_level",
    "headroom_share",
)  # headroom_share: 사전 검사에만 쓰는 장비 값(cpt.md §14.2)
OUTDATED: dict[str, str] = {}
ROLES = {"final": "checkpoint_native", "trace": "train_trace"}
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
)
TRACE_KEYS = ("step", "tokens", "loss", "lr", "grad_norm")
ORDER_KEYS = ("seed", "order_rule", "sequences", "first_sha256", "order_sha256")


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
    keys: dict[str, str] = field(default_factory=dict)
    hits: dict[str, Path] = field(default_factory=dict)

    def fail(self, item: str, error: str, message: str) -> None:
        self.failures.append(Finding(item, error, message))


def params_for_identity(p: TrainParams) -> dict[str, Any]:
    d = p.model_dump(mode="json")
    for k in CACHE_IGNORE:
        d.pop(k, None)
    for k in (
        ADDED_PARAMS_OMIT_IF_DEFAULT
    ):  # 더하기만인 파라미터 — 기본값이면 옛 run 과 같은 params(docs/tools/cpt.md §13.6)
        if d.get(k) == TrainParams.model_fields[k].default:
            d.pop(k, None)
    return d


def resolved_body(p: TrainParams, role: str) -> dict[str, Any]:
    return {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": role,
        "command": COMMAND,
        "contract_version": CONTRACT_VERSION,
        "params": params_for_identity(p),
        "params_hash_excludes": list(CACHE_IGNORE),
        "parents_in_run": {},
    }


def parents_of(p: TrainParams) -> list[dict[str, str]]:
    return [
        {"role": "train", "content_id": p.train.content_id},
        {"role": "init", "content_id": p.init.content_id},
    ]


def derivation_key(
    p: TrainParams, role: str, *, line: str | None, engine_versions: dict[str, str]
) -> str:
    body = resolved_body(p, role)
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
        seed=p.schedule.seed,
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
) -> int:
    """GPU **한 장**이 필요한 바이트(cpt.md §3 ⑤ · §13.3).

    num_gpus = 1 · 체크포인팅 끔 — 판 1 식 그대로: 매개변수 × 16 + seq × 배치 × 어휘 × 4 × 3 + seq × 배치 × hidden × 층 × 34.
    그 밖(분할 학습, FSDP2):
      ① 분할 상태 = 매개변수 × 16 ÷ num_gpus (fp32 가중치 4 + fp32 기울기 4 + Adam 두 상태 8 을 장마다 몫으로)
      ② 모은 매개변수 순간 몫 = (뿌리 묶음 + 층 2개) × (모은 가중치 2|4 + 모은 기울기 4) — 뿌리 묶음 = 임베딩(+ 안 묶였으면 lm_head)·마지막 노름,
         층 2개 = 지금 층 + 미리 모으는 다음 층. 층 하나 = (매개변수 − 뿌리 묶음) ÷ 층 수. num_gpus = 1 이면 모을 일이 없어 0
      ③ 로짓 몫 = seq × 배치 × 어휘 × 4 × 3 (판 1 과 같음)
      ④ 활성값 몫 = seq × 배치 × hidden × 층 × 34 — 체크포인팅 켜면 층 경계 입력 seq × 배치 × hidden × 층 × 2 + 한 층의 34 배
    micro_batch 는 이 장이 한 번에 돌리는 시퀀스 수(호출하는 쪽이 min(micro_batch, 한 걸음 시퀀스 ÷ num_gpus) 로 줌).
    """
    tokens = seq_len * micro_batch
    logits = tokens * vocab * 4 * 3
    if activation_checkpointing:
        acts = tokens * hidden * layers * 2 + tokens * hidden * 34
    else:
        acts = tokens * hidden * layers * 34
    if num_gpus <= 1:
        return params * 16 + logits + acts
    root = vocab * hidden * (1 if tie_embeddings else 2)
    layer = max(0, params - root) // max(1, layers)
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


def precheck(raw_params: dict[str, Any], out: Path, *, names: dict[str, str] | None = None) -> Plan:
    from pydantic import ValidationError  # noqa: PLC0415 — 가벼운 의존(이 모듈 import 를 싸게)

    plan = Plan()
    for k in sorted(set(raw_params) & set(OUTDATED)):
        plan.fail("params.outdated", "param_invalid", f"없어진 키 `{k}` — {OUTDATED[k]}")
    try:
        p = TrainParams.model_validate(raw_params)
    except ValidationError as e:
        errs = "; ".join(
            f"{'.'.join(str(x) for x in er['loc'])}: {er['msg']}"
            for er in e.errors(include_url=False)
        )
        plan.fail("params.schema", "param_invalid", f"파라미터가 스키마에 맞지 않습니다 — {errs}")
        return plan
    plan.params = p
    for k, allowed in IMPLEMENTED.items():
        if getattr(p, k) not in allowed:
            plan.fail(
                "params.implemented",
                "param_value_not_implemented",
                f"{k} = {getattr(p, k)!r} 는 이 판에서 구현되지 않았습니다(구현: {', '.join(allowed)})",
            )
    root = input_root(out)
    plan.root = root
    is_sample = p.limit is not None
    # inputs.manifest
    try:
        plan.train_dir, plan.train_m = read_input(root, "train", p.train, ("binidx",))
        plan.init_dir, plan.init_m = read_input(root, "init", p.init, ("checkpoint_hf",))
    except Fail as e:
        plan.fail("inputs.manifest", e.error_type, e.message)
        return plan
    # inputs.not_sample
    for role, d, m in (
        ("train", plan.train_dir, plan.train_m),
        ("init", plan.init_dir, plan.init_m),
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
    cfg = text_config(cfg)
    if p.schedule.seq_len > int(cfg.get("max_position_embeddings", 0)):
        plan.fail(
            "edges.seq_len",
            "input_invalid",
            f"schedule.seq_len {p.schedule.seq_len} > init 의 max_position_embeddings {cfg.get('max_position_embeddings')}",
        )
    if not bprobs and plan.train_dir is not None:
        try:
            asm = BX.assemble(plan.train_dir, p.schedule.seed, p.schedule.seq_len)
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
        except Fail as e:
            plan.fail("edges.seq_len", e.error_type, e.message)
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
    # upstream.revoked
    rv = revoked_problems(root, [p.train.content_id, p.init.content_id])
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
    )
    plan.memory_estimate_gb = round(est / 1e9, 3)
    if est > memory_threshold_bytes(p):
        plan.fail(
            "env.memory_estimate",
            "gpu_memory_insufficient",
            f"필요 메모리 추정 {plan.memory_estimate_gb} GB(장당, num_gpus {p.num_gpus}) > gpu_memory_gb {p.gpu_memory_gb} 의 {round((1 - p.headroom_share) * 100)}%",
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
    for role in ROLES:
        plan.keys[role] = derivation_key(
            p, role, line=init_line, engine_versions=plan.engine_versions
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


# ══════════════════════════ 종료 검사 ══════════════════════════


def trace_problems(art: Path, *, per_step: int | None = None) -> list[str]:
    """types train_trace checks: trace.shape · trace.data_order."""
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
    return probs


def order_recompute_problems(art: Path, train_dir: Path, seed: int, seq_len: int) -> list[str]:
    """cpt.order_recompute — binidx 에서 순서를 다시 계산해 order_sha256·first_sha256 이 같음."""
    do = _json(art / "data_order.json")
    asm = BX.assemble(train_dir, seed, seq_len)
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


def ledger_closure_problems(art: Path) -> list[str]:
    """cpt.ledger_closure — 토큰 장부 in = out + Σ dropped(cpt.md §6, D2-0191 ③), 사유는 닫힌 목록 {beyond_budget, tail}."""
    try:
        led = _json(art / M.MEASURES_NAME).get("cpt.ledger")
    except (OSError, ValueError) as e:
        return [f"cpt.ledger_closure: measures.json 을 읽지 못함 — {e}"]
    if not isinstance(led, dict) or not isinstance(led.get("dropped"), dict):
        return [f"cpt.ledger_closure: cpt.ledger 꼴이 아님: {led!r}"]
    if set(led["dropped"]) - {"beyond_budget", "tail"}:
        return [
            f"cpt.ledger_closure: 닫힌 목록 밖 사유 {sorted(set(led['dropped']) - {'beyond_budget', 'tail'})}"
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


def _sibling_trace(final: Path) -> Path | None:
    """단독 재검사: 같은 parents·같은 params 로 만든 train_trace 산출물(같은 실행의 짝)."""
    out = final.parents[2]
    mf = M.read_manifest(final) or {}
    body = M.read_resolved_config(final / M.RESOLVED_CONFIG_NAME)["body"]
    for mp in sorted(out.glob(f"{TOOL}/*/*/{M.MANIFEST_NAME}")):
        m = M.read_manifest(mp.parent) or {}
        if m.get("type") == "train_trace" and m.get("parents") == mf.get("parents"):
            b = M.read_resolved_config(mp.parent / M.RESOLVED_CONFIG_NAME)["body"]
            if b["params"] == body["params"]:
                return mp.parent
    return None


def postcheck(
    art: Path,
    role: str | None = None,
    *,
    params: TrainParams | None = None,
    manifest_line: str | None = None,
    trace_dir: Path | None = None,
    train_dir: Path | None = None,
    init_dir: Path | None = None,
) -> list[str]:
    """산출물 하나의 종료 검사. 단독 재검사는 role·params·line 을 manifest·resolved_config 에서, 짝·입력은 출력 루트에서 찾는다."""
    art = Path(art)
    if role is None or params is None:
        m = M.read_manifest(art)
        if m is None:
            return ["artifact.files_listed: manifest 가 없음(완성되지 않은 디렉터리)"]
        body = M.read_resolved_config(art / M.RESOLVED_CONFIG_NAME)["body"]
        role, params = body["role"], TrainParams.model_validate(body["params"])
        manifest_line = m.get("tokenizer_line")
    root = input_root(art.parents[2])
    per_step = params.schedule.micro_batch * params.schedule.grad_accum
    if role == "final":
        probs = checkpoint_problems(art, manifest_line=manifest_line, native=True)
        try:
            meta = _json(art / "checkpoint.json")
            init = meta.get("init") or {}
            if (
                init.get("mode") != "continued"
                or init.get("from_content_id") != params.init.content_id
            ):
                probs.append(
                    f"checkpoint.meta_shape: init 이 {{mode: continued, from_content_id: init}} 가 아님: {init}"
                )
        except (OSError, ValueError):
            pass
        idir = init_dir or _find_dir(root, params.init.content_id)
        if idir is None:
            probs.append(
                "cpt.declaration_inherited: 입력 init 체크포인트를 출력 루트에서 찾지 못함"
            )
        else:
            probs += inherited_problems(art, idir)
        td = trace_dir or _sibling_trace(art)
        if td is None:
            probs.append("cpt.trace_matches: 짝 train_trace 산출물을 찾지 못함")
        else:
            probs += trace_matches_problems(art, td)
        probs += ledger_closure_problems(art)
        from .engines import hf  # noqa: PLC0415 — 엔진 모듈(함수 안 import 규약)

        probs += hf.finite_problems(art / "model")
    elif role == "trace":
        probs = trace_problems(art, per_step=per_step)
        td = train_dir or _find_dir(root, params.train.content_id)
        if td is None:
            probs.append("cpt.order_recompute: 입력 binidx 를 출력 루트에서 찾지 못함")
        elif not probs:
            probs += order_recompute_problems(
                art, td, params.schedule.seed, params.schedule.seq_len
            )
    else:
        return [f"모르는 역할 {role!r}"]
    probs += absolute_path_problems(art, machine_roots(), check="cpt.no_absolute_paths")
    probs += common_artifact_problems(art, MEASURES)
    return probs
