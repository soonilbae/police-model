# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한두 글자 별칭(M·LR) · 명령 줄 출력
"""cpt `graft`(docs/tools/cpt.md §15.44 — R2 지식 이식 탐침): 한 init 에서 학습한 LoRA 어댑터(adapter — cpt final 의 adapter/)를 **다른** init 에
병합해 체크포인트 산출(checkpoint_native) 하나를 낸다. 학습 없음 · CPU(GPU 를 쓰지 않음 — 같은 기계에서 두 번 돌리면 바이트가 같게).

처리(§15.44 ⑤): 대상 층마다 `bf16(fp32(W_init) + (alpha ÷ r) · fp32(B) @ fp32(A))` = 공용 엔진 `pmodel_train.lora.merge_weight`(cpt·sft 병합과 같은 함수).
init 의 safetensors 샤드를 머리 바이트 그대로 두고 텐서를 자료 위치 순서로 흘려 씀 — 대상 밖 텐서는 init 바이트 그대로, 한때 메모리 = 텐서 몇 개.
init 의 model/ 안 나머지 파일(config.json · 있으면 generation_config.json · 샤드 색인) · tokenizer/ · tokenizer-audit.json 은 바이트 그대로,
adapter/ 는 어댑터 산출에서 바이트 그대로. checkpoint.json = init 의 칸 + init{continued, init} + 어댑터 산출의 step·tokens_seen·training + training.graft.

시작 전 검사(tool.toml [precheck].items 의 일부): params.outdated · params.schema · params.command_fit · inputs.manifest · inputs.not_sample ·
inputs.boundary_recheck(init) · inputs.adapter_present · edges.graft_fit · edges.graft_other_init · upstream.revoked · env.engine_present · env.disk_free ·
output.dir_writable · output.by_key. 학습 항목(edges.tokenizer_line·doc_sep·…·env.gpu·env.memory_estimate)은 해당 없음.
권리: 학습 자료가 없어 rights.train_allowed 는 해당 없음 — 산출 rights = 입력 둘(adapter · init)의 최솟값(공통 §A9).
"""

from __future__ import annotations

import json
import os
import shutil
import signal
import statistics
import struct
import time
import uuid
from pathlib import Path
from typing import Any

from . import TOOL, checks, knobs
from ._vendor import keyindex
from ._vendor import manifest as M
from .ckcheck import checkpoint_problems
from .params import GRAFT_ACCEPTS, GRAFT_COMMAND, TrainParams
from .runtime import (
    Fail,
    _find_dir,
    absolute_path_problems,
    common_artifact_problems,
    engine_status,
    input_root,
    machine_roots,
    read_input,
    revoked_problems,
    rights_min,
    rights_of,
    sample_problem,
)

ROLE = "final"
#: adapter 가 받는 타입(tool.toml [[consumes]] adapter — cpt final 이 이 타입)
ADAPTER_TYPE = "checkpoint_native"
#: 어댑터를 얹을 init 의 저장 자료형(계약 상수 — merge_weight 가 bf16 을 냄 · §15.44 ③ 「init 의 dtype 을 따름」 · 다른 자료형 init 은 구현하지 않음)
GRAFT_DTYPES = ("bf16",)
_ST_DTYPE = {"bf16": "BF16"}
#: init 에서 바이트 그대로 이어 싣는 checkpoint.json 칸(§15.44 ⑤ — declaration·bos 는 있을 때만)
INIT_META_KEYS = ("format", "arch", "model_family", "params", "dtype", "tokenizer_line")
#: 모델 설정 의미 대조에서 빼는 칸(저장 경로·저장한 라이브러리 판 — 모델의 뜻이 아님)
CONFIG_IGNORE = ("_name_or_path", "transformers_version")
#: 큰 텐서 복사 조각(바이트)
_COPY_CHUNK = 1 << 26
#: 오류 문구 꼬리(§15.44 ⑧). 판 4 보강 §15.46 ② 부터 graft 의 시작 전 검사 셋(inputs.adapter_present · edges.graft_fit · edges.graft_other_init)과
#: 실행 중 대상 층 대조 둘(자료형 · 찾은 층 수)은 전용 이름 graft_input_invalid 로 실패 — 회복 문구가 graft 뜻. 메시지 꼬리는 어느 입력을 바꿀지 그대로 알림
GRAFT_HINT = " — 어댑터를 가진 final 산출(병합 평균·전체 학습이 아님)과, 같은 계열·같은 어휘의 다른 init(어댑터를 학습한 init 이 아닌 것)을 줍니다(cpt.md §15.44 ⑧)"


def _json(p: Path) -> Any:
    return json.loads(Path(p).read_text(encoding="utf-8"))


# ───────────────────────────── 순수 — 시작 전 대조 ─────────────────────────────


def adapter_present_problems(ad_dir: Path) -> list[str]:
    """inputs.adapter_present(§15.44 ④): checkpoint.json training.method = lora · adapter_sha256 있음 · adapter/adapter_model.safetensors sha256 = 그 값 ·
    adapter_config.json 이 PEFT 꼴(peft_type LORA · r · lora_alpha · target_modules). 병합 평균(adapter_sha256 null)·전체 학습 산출은 거부."""
    from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

    try:
        meta = _json(ad_dir / "checkpoint.json")
    except (OSError, ValueError) as e:
        return [f"adapter 의 checkpoint.json 을 읽지 못함 — {e}"]
    tr = meta.get("training") if isinstance(meta, dict) else None
    if not isinstance(tr, dict) or tr.get("method") != "lora":
        return [
            "adapter 가 LoRA 산출이 아닙니다(checkpoint.json training.method ≠ lora — 전체 학습 산출에는 얹을 어댑터가 없음)"
        ]
    if tr.get("adapter_sha256") is None:
        return [
            "adapter 의 training.adapter_sha256 = null 입니다(병합 평균 산출 — 어댑터 하나가 없음). 평균하지 않은 LoRA final 을 줍니다"
        ]
    probs = []
    f = ad_dir / "adapter" / LR.ADAPTER_WEIGHTS
    if not f.is_file():
        return [f"adapter 에 adapter/{LR.ADAPTER_WEIGHTS} 가 없습니다"]
    if LR.file_sha256(f) != tr["adapter_sha256"]:
        probs.append(
            f"adapter 의 adapter/{LR.ADAPTER_WEIGHTS} sha256 이 checkpoint.json training.adapter_sha256 과 다릅니다(산출이 바뀜)"
        )
    try:
        cfg = _json(ad_dir / "adapter" / LR.ADAPTER_CONFIG)
    except (OSError, ValueError) as e:
        return [*probs, f"adapter 의 adapter/{LR.ADAPTER_CONFIG} 를 읽지 못함 — {e}"]
    lo = tr.get("lora") if isinstance(tr.get("lora"), dict) else {}
    want = {
        "peft_type": "LORA",
        "r": lo.get("r"),
        "lora_alpha": lo.get("alpha"),
        "lora_dropout": lo.get("dropout"),
    }
    diff = {k: cfg.get(k) for k, v in want.items() if not isinstance(cfg, dict) or cfg.get(k) != v}
    if diff or not isinstance(cfg.get("target_modules"), str | list):
        probs.append(
            f"adapter 의 adapter_config.json 이 PEFT 꼴·training.lora 와 맞지 않습니다 {diff or {'target_modules': cfg.get('target_modules')}}"
        )
    return probs


def lora_spec_of(ad_meta: dict[str, Any]) -> Any:
    """어댑터 산출 checkpoint.json training.lora → 공용 엔진 LoraSpec(배율은 alpha ÷ r 로 다시 셈 — types.toml 공통 칸)."""
    from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

    lo = ad_meta["training"]["lora"]
    return LR.spec_of({k: lo[k] for k in ("r", "alpha", "targets", "dropout")})


def _vocab_pairs(tok: dict[str, Any]) -> set[tuple[int, str]]:
    v = (tok.get("model") or {}).get("vocab")
    if isinstance(v, dict):  # BPE·WordPiece — 글 → id
        return {(int(i), str(t)) for t, i in v.items()}
    if isinstance(v, list):  # Unigram — [글, 점수] 목록(자리 = id)
        return {(i, str(x[0] if isinstance(x, list) else x)) for i, x in enumerate(v)}
    return set()


def _merges(tok: dict[str, Any]) -> set[str]:
    ms = (tok.get("model") or {}).get("merges") or []
    return {json.dumps(m, ensure_ascii=False) if not isinstance(m, str) else m for m in ms}


def tokenizer_compare(ad_tok: Path, init_tok: Path) -> dict[str, Any]:
    """measure cpt.graft.tokenizer + edges.graft_fit 의 토큰 id 표 대조(§15.44 ④·⑦): 두 tokenizer.json 의 model.vocab 과 added_tokens 의 (id, 글) 집합.
    병합 규칙·후처리·대화 틀은 달라도 됨(차이 수만)."""
    a, b = _json(ad_tok), _json(init_tok)
    va, vb = _vocab_pairs(a), _vocab_pairs(b)
    aa = {(int(x["id"]), str(x["content"])) for x in a.get("added_tokens") or []}
    ab = {(int(x["id"]), str(x["content"])) for x in b.get("added_tokens") or []}
    ma, mb = _merges(a), _merges(b)
    return {
        "vocab_same": bool(va) and va == vb,
        "added_same": aa == ab,
        "merges_only_adapter_init": len(ma - mb),
        "merges_only_init": len(mb - ma),
        "post_processor_same": a.get("post_processor") == b.get("post_processor"),
        "vocab_size": {"adapter_init": len(va), "init": len(vb)},
    }


def config_compare(adapter_init_dir: Path | None, init_dir: Path) -> dict[str, Any]:
    """모델 설정 의미 대조(조율 지시 — 계약 ④ 밖 보강, 보고서 참고): 어댑터를 학습한 init(출력 루트에서 content_id 로 찾음)의 model/config.json 과
    이 init 의 것을 JSON 값으로 대조(CONFIG_IGNORE 칸 뺌). 어댑터 산출의 model/config.json 은 학습 도구가 다시 저장한 것이라(§42.25 Gemma 재저장 차이)
    대조 재료로 쓰지 않음. 어댑터의 init 을 출력 루트에서 못 찾으면 same = null(판정하지 않음 — why 에 적음)."""
    if adapter_init_dir is None:
        return {
            "same": None,
            "why": "어댑터를 학습한 init 을 출력 루트에서 찾지 못함",
            "ignored": list(CONFIG_IGNORE),
        }
    a = _json(adapter_init_dir / "model" / "config.json")
    b = _json(init_dir / "model" / "config.json")
    for d in (a, b):
        for k in CONFIG_IGNORE:
            d.pop(k, None)
    diff = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    return {"same": not diff, "diff_keys": diff, "ignored": list(CONFIG_IGNORE)}


def graft_fit_problems(
    ad_dir: Path, ad_meta: dict[str, Any], init_dir: Path, init_meta: dict[str, Any]
) -> list[str]:
    """edges.graft_fit(§15.44 ④) 가운데 메타·가중치 머리 몫: arch·model_family·params 같음 · init 저장 자료형 구현됨 ·
    어댑터 열쇠 집합 = init 가중치에서 training.lora.targets 로 고른 층 × {A, B} · 모양 (r, d_in)·(d_out, r)(checkpoint.lora_adapter_shape 와 같은 함수를 init 에 댐)."""
    from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

    probs = []
    for k in ("arch", "model_family", "params"):
        if ad_meta.get(k) != init_meta.get(k):
            probs.append(
                f"adapter 와 init 의 checkpoint.json {k} 가 다릅니다({ad_meta.get(k)!r} ≠ {init_meta.get(k)!r})"
            )
    if init_meta.get("dtype") not in GRAFT_DTYPES:
        probs.append(
            f"init 의 저장 자료형 {init_meta.get('dtype')!r} 은 이식에서 구현되지 않았습니다(구현: {', '.join(GRAFT_DTYPES)} — 병합 함수가 bf16 을 냄)"
        )
    try:
        spec = lora_spec_of(ad_meta)
    except (KeyError, TypeError, ValueError) as e:
        return [*probs, f"adapter 의 training.lora 를 읽지 못함 — {e}"]
    try:
        shapes = LR.safetensors_shapes(init_dir / "model")
    except (OSError, ValueError, struct.error) as e:
        return [*probs, f"init 가중치 머리를 읽지 못함 — {e}"]
    probs += [
        m.split(": ", 1)[-1]
        for m in LR.adapter_shape_problems(
            ad_dir / "adapter", spec, shapes, check="edges.graft_fit"
        )
    ]
    return probs


def target_dtype_problems(init_dir: Path, ad_dir: Path) -> list[str]:
    """대상 층(어댑터 lora_A 가 있는 모듈의 .weight)의 init 텐서 자료형이 BF16 인지(샤드 머리) — 병합 함수가 bf16 을 내므로 다른 자료형이면
    흘려 쓰기의 바이트 자리가 어긋남. 대상 밖 텐서는 바이트 그대로 옮기므로 자료형을 가리지 않음."""
    from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

    ad_hdr = _st_header(ad_dir / "adapter" / LR.ADAPTER_WEIGHTS)[1]
    tgt = {
        k[len(LR.PEFT_PREFIX) : -len(LR.A_SUFFIX)] + ".weight"
        for k in ad_hdr
        if k.endswith(LR.A_SUFFIX)
    }
    bad = []
    for f in sorted((init_dir / "model").glob("*.safetensors")):
        hdr = _st_header(f)[1]
        bad += sorted(k for k in tgt & set(hdr) if hdr[k]["dtype"] != "BF16")
    return (
        [
            f"init 의 대상 층 {len(bad)} 개가 BF16 이 아님 {bad[:3]}(이식은 bf16 대상 층만 구현 — 병합 함수가 bf16 을 냄)"
        ]
        if bad
        else []
    )


def _st_header(f: Path) -> tuple[int, dict[str, Any]]:
    with open(f, "rb") as h:
        (n,) = struct.unpack("<Q", h.read(8))
        return n, json.loads(h.read(n))


# ───────────────────────────── 시작 전 검사 ─────────────────────────────


def precheck_graft(
    raw_params: dict[str, Any], out: Path, *, names: dict[str, str] | None = None
) -> checks.Plan:
    from pydantic import ValidationError  # noqa: PLC0415

    plan = checks.Plan(command=GRAFT_COMMAND, roles=checks.COMMAND_ROLES[GRAFT_COMMAND])
    for k in sorted(set(raw_params) & set(checks.OUTDATED)):
        plan.fail("params.outdated", "param_invalid", f"없어진 키 `{k}` — {checks.OUTDATED[k]}")
    try:
        p = TrainParams.model_validate(raw_params, context={"command": GRAFT_COMMAND})
    except ValidationError as e:
        errs = "; ".join(
            f"{'.'.join(str(x) for x in er['loc'])}: {er['msg']}"
            for er in e.errors(include_url=False)
        )
        plan.fail("params.schema", "param_invalid", f"파라미터가 스키마에 맞지 않습니다 — {errs}")
        return plan
    plan.params = p
    # params.command_fit — 입력 둘만(표본 상한 limit · 엔진 이름 engine · 로그 수준은 spine 이 넣을 수 있어 받음)
    if p.adapter is None:
        plan.fail(
            "params.command_fit",
            "param_invalid",
            "graft 는 입력 adapter(다른 init 에서 학습한 LoRA final)와 init(얹을 체크포인트)이 둘 다 필요합니다(cpt.md §15.44)",
        )
    other = [
        k
        for k, f in TrainParams.model_fields.items()
        if k not in GRAFT_ACCEPTS and getattr(p, k) != f.get_default(call_default_factory=True)
    ]
    if other:
        plan.fail(
            "params.command_fit",
            "param_invalid",
            f"graft 는 파라미터 {other} 를 받지 않습니다 — 받는 것은 입력 adapter·init 뿐입니다(학습 없음 — cpt.md §15.44 ③)",
        )
    for k, allowed in checks.IMPLEMENTED.items():
        v = getattr(p, k)
        if v is not None and v not in allowed:
            plan.fail(
                "params.implemented",
                "param_value_not_implemented",
                f"{k} = {v!r} 는 이 판에서 구현되지 않았습니다(구현: {', '.join(allowed)})",
            )
    if plan.failures:
        return plan
    assert p.adapter is not None
    root = input_root(out)
    plan.root = root
    got: dict[str, tuple[Path, dict[str, Any]]] = {}
    for role, ref, types in (
        ("adapter", p.adapter, (ADAPTER_TYPE,)),
        ("init", p.init, checks.INIT_TYPES),
    ):
        try:
            got[role] = read_input(root, role, ref, types)
        except Fail as e:
            plan.fail("inputs.manifest", e.error_type, e.message)
    if len(got) != 2:
        return plan
    ad_dir, ad_m = got["adapter"]
    plan.init_dir, plan.init_m = got["init"]
    plan.control_dirs["adapter"] = ad_dir
    # inputs.not_sample
    for role, (d, m) in got.items():
        try:
            why = sample_problem(m, d, consumer_is_sample=p.limit is not None)
        except M.ManifestError as e:
            why = f"입력 `{role}` 의 resolved_config 를 읽지 못해 표본 여부를 모릅니다 — {e}"
        if why:
            plan.fail("inputs.not_sample", "input_is_sample", why)
    # inputs.boundary_recheck — init(checkpoint_hf 경계 검사 — 학습 명령과 같은 함수)
    cprobs = checkpoint_problems(plan.init_dir, manifest_line=plan.init_m.get("tokenizer_line"))
    eng_missing = [c for c in cprobs if "엔진이 없어" in c]
    if eng_missing:
        plan.fail("inputs.boundary_recheck", "engine_missing", "init 경계 검사: " + eng_missing[0])
    other_c = [c for c in cprobs if c not in eng_missing]
    if other_c:
        plan.fail(
            "inputs.boundary_recheck",
            "input_invalid",
            "init(checkpoint_hf) 경계 검사 실패: " + "; ".join(other_c[:5]),
        )
    # inputs.adapter_present
    ad_probs = adapter_present_problems(ad_dir)
    for why in ad_probs:
        plan.fail("inputs.adapter_present", "graft_input_invalid", why + GRAFT_HINT)
    try:
        ad_meta = _json(ad_dir / "checkpoint.json")
        init_meta = _json(plan.init_dir / "checkpoint.json")
    except (OSError, ValueError) as e:
        plan.fail("edges.graft_fit", "graft_input_invalid", f"checkpoint.json 을 읽지 못함 — {e}")
        return plan
    # edges.graft_fit — 메타·모양(어댑터가 있을 때만 — 없으면 위에서 이미 거부)
    if not ad_probs:
        for why in graft_fit_problems(ad_dir, ad_meta, plan.init_dir, init_meta):
            plan.fail("edges.graft_fit", "graft_input_invalid", why + GRAFT_HINT)
            if not plan.failures:
                for why in target_dtype_problems(plan.init_dir, ad_dir):
                    plan.fail("edges.graft_fit", "graft_input_invalid", why)
    # edges.graft_fit — 토큰 id 표(어휘 · 특수 토큰)
    try:
        tok = tokenizer_compare(
            ad_dir / "tokenizer" / "tokenizer.json", plan.init_dir / "tokenizer" / "tokenizer.json"
        )
    except (OSError, ValueError, KeyError, TypeError) as e:
        plan.fail("edges.graft_fit", "graft_input_invalid", f"tokenizer.json 을 읽지 못함 — {e}")
        tok = None
    if tok is not None and not (tok["vocab_same"] and tok["added_same"]):
        plan.fail(
            "edges.graft_fit",
            "graft_input_invalid",
            f"adapter 와 init 의 토큰 id 표가 다릅니다(어휘 같음 {tok['vocab_same']} · 특수 토큰 같음 {tok['added_same']} · "
            f"어휘 수 {tok['vocab_size']})" + GRAFT_HINT,
        )
    # edges.graft_fit — 모델 설정 의미 대조(어댑터를 학습한 init 이 출력 루트에 있을 때)
    ad_init_cid = (ad_meta.get("init") or {}).get("from_content_id")
    ad_init_dir = _find_dir(root, ad_init_cid) if isinstance(ad_init_cid, str) else None
    try:
        cfg = config_compare(ad_init_dir, plan.init_dir)
    except (OSError, ValueError) as e:
        plan.fail("edges.graft_fit", "graft_input_invalid", f"model/config.json 을 읽지 못함 — {e}")
        cfg = None
    if cfg is not None and cfg["same"] is False:
        plan.fail(
            "edges.graft_fit",
            "graft_input_invalid",
            f"어댑터를 학습한 init 과 이 init 의 모델 설정(model/config.json — {', '.join(CONFIG_IGNORE)} 뺌)이 다릅니다: {cfg['diff_keys'][:5]}"
            + GRAFT_HINT,
        )
    elif cfg is not None and cfg["same"] is None:
        plan.notes.append(f"모델 설정 대조 안 함 — {cfg['why']}(measure cpt.graft.config)")
    # edges.graft_other_init
    if ad_init_cid == p.init.content_id:
        plan.fail(
            "edges.graft_other_init",
            "graft_input_invalid",
            f"adapter 를 학습한 init({ad_init_cid})이 이 init 과 같습니다 — 그 산출의 model/ 이 이미 병합본입니다"
            + GRAFT_HINT,
        )
    plan.graft = {"tokenizer": tok, "config": cfg, "adapter_init": ad_init_cid}
    # upstream.revoked
    rv = revoked_problems(root, [c["content_id"] for c in checks.parents_of(p)])
    if rv:
        plan.fail("upstream.revoked", "upstream_revoked", "; ".join(rv))
    # env.engine_present — torch·safetensors(병합) · 실행 열쇠가 엔진 판을 실음(다른 명령과 같은 열쇠 규칙)
    plan.engine_versions, eprobs = engine_status(checks.ENGINE_DISTS)
    if eprobs:
        plan.fail("env.engine_present", "engine_missing", "엔진 확인 실패: " + "; ".join(eprobs))
    # env.disk_free — init model/ 크기 + 어댑터 · 토크나이저 × 1.1(§15.44 ④)
    need = sum(f.stat().st_size for f in (plan.init_dir / "model").iterdir() if f.is_file())
    need += (
        sum(f.stat().st_size for f in (ad_dir / "adapter").glob("*") if f.is_file())
        + sum(f.stat().st_size for f in (plan.init_dir / "tokenizer").glob("*") if f.is_file())
    )  # glob — adapter/ 가 없는 입력(전체 학습 final)은 위에서 이미 거부(여기서 멈추지 않고 실패를 모음)
    try:
        Path(out).mkdir(parents=True, exist_ok=True)
        free = shutil.disk_usage(out).free
    except OSError:
        free = None
    margin = 1.1
    plan.disk = {
        "estimate_bytes": need,
        "free_bytes": free,
        "margin": margin,
        "rule": "init model/ + 어댑터 + 토크나이저 바이트(cpt.md §15.44 ④)",
    }
    if free is not None and free < margin * need:
        plan.fail(
            "env.disk_free",
            "disk_insufficient",
            f"출력 자리의 여유 디스크 {free / 1e9:.1f} GB 가 이식본 {need / 1e9:.1f} GB 의 {margin}배보다 적습니다",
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
    plan.keys[ROLE] = checks.derivation_key(
        p,
        ROLE,
        line=plan.init_m.get("tokenizer_line"),
        engine_versions=plan.engine_versions,
        command=GRAFT_COMMAND,
    )
    nm = (names or {}).get(ROLE)
    if nm:
        hit, why = keyindex.lookup(Path(out), plan.keys[ROLE], tool=TOOL, name=nm)
        if hit is not None:
            vp = M.verify_dir(hit)
            if vp:
                plan.fail(
                    "output.by_key",
                    "artifact_check_failed",
                    f"재사용하려던 {ROLE} 완성본 {hit} 이 manifest 와 다릅니다: {vp[0]}",
                )
            else:
                plan.hits[ROLE] = hit
                plan.notes.append(f"{ROLE}: 같은 derivation_key 의 완성본을 재사용({why})")
    return plan


# ───────────────────────────── 병합(흘려 쓰기) ─────────────────────────────


def _break() -> str | None:
    """시험 손잡이 `PMODEL_CPT_BREAK=graft_break:<무엇>`(knobs) — no_scale = 배율 없이 W + B·A(checkpoint.lora_merged 음성 대조) ·
    carry = 복사한 config.json 끝에 한 바이트(cpt.graft_carry 음성 대조) · kill_after_shard:<N> = 샤드 N 개를 쓴 뒤 SIGKILL(끊고 다시 돌림 시험)."""
    return knobs.graft_break()


def merge_shards(init_model: Path, adapter_dir: Path, spec: Any, dst: Path) -> dict[str, Any]:
    """init model/ 의 샤드마다 머리 바이트를 그대로 쓰고 텐서를 자료 위치 순서로 흘려 씀 — 대상 층(어댑터 lora_A 가 있는 모듈의 .weight)은
    LR.merge_weight(fp32 가산 → bf16), 나머지는 바이트 그대로. 반환 = {tensors_merged, tensors_copied, delta_kept[], shards}."""
    import torch  # noqa: PLC0415
    from safetensors import safe_open  # noqa: PLC0415

    from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

    brk = _break() or ""
    kill_after = int(brk.split(":", 1)[1]) if brk.startswith("kill_after_shard:") else None
    scale = 1.0 if brk == "no_scale" else spec.scale
    dst.mkdir(parents=True, exist_ok=True)
    merged = copied = 0
    kept: list[float] = []
    ad_file = adapter_dir / LR.ADAPTER_WEIGHTS
    with safe_open(str(ad_file), framework="pt") as af:
        mods = {
            k[len(LR.PEFT_PREFIX) : -len(LR.A_SUFFIX)]
            for k in af.keys()  # noqa: SIM118
            if k.endswith(LR.A_SUFFIX)
        }
        shards = sorted(init_model.glob("*.safetensors"))
        for si, f in enumerate(shards):
            n, hdr = _st_header(f)
            base = 8 + n
            entries = sorted(
                (tuple(v["data_offsets"]), k, v) for k, v in hdr.items() if k != "__metadata__"
            )
            tmp = dst / f"{f.name}.part"
            with open(f, "rb") as src, open(tmp, "wb") as w:
                w.write(src.read(base))  # 머리(길이 · JSON · 채움) 바이트 그대로
                pos = 0
                for (b, e), k, v in entries:
                    if b != pos:
                        raise Fail(
                            "input_invalid",
                            f"init {f.name} 의 텐서 자리가 이어지지 않음({k} 시작 {b} ≠ {pos})",
                        )
                    src.seek(base + b)
                    mod = k[: -len(".weight")] if k.endswith(".weight") else None
                    if mod is not None and mod in mods:
                        if v["dtype"] != "BF16":
                            raise Fail(
                                "graft_input_invalid", f"대상 층 {k} 의 자료형 {v['dtype']} ≠ BF16"
                            )
                        buf = bytearray(src.read(e - b))
                        wt = torch.frombuffer(buf, dtype=torch.bfloat16).reshape(v["shape"])
                        a = af.get_tensor(LR.PEFT_PREFIX + mod + LR.A_SUFFIX)
                        bb = af.get_tensor(LR.PEFT_PREFIX + mod + LR.B_SUFFIX)
                        m = LR.merge_weight(wt, a, bb, scale)
                        if m.dtype != torch.bfloat16 or list(m.shape) != list(v["shape"]):
                            raise Fail("internal_error", f"병합 결과 꼴이 다름: {k}")
                        # delta_kept = ‖bf16(W + Δ) − W‖ ÷ ‖Δ‖ (§15.44 ⑦ — bf16 저장에서 증분이 얼마나 남았나)
                        delta = spec.scale * (bb.to(torch.float32) @ a.to(torch.float32))
                        dn = float(delta.norm())
                        kept.append(
                            float((m.to(torch.float32) - wt.to(torch.float32)).norm()) / dn
                            if dn > 0
                            else float("nan")
                        )
                        w.write(m.contiguous().view(torch.uint8).numpy().tobytes())
                        merged += 1
                        del buf, wt, a, bb, m, delta
                    else:
                        left = e - b
                        while left:
                            blk = src.read(min(_COPY_CHUNK, left))
                            w.write(blk)
                            left -= len(blk)
                        copied += 1
                    pos = e
            os.replace(tmp, dst / f.name)
            if kill_after is not None and si + 1 >= kill_after:
                os.kill(os.getpid(), signal.SIGKILL)
    if merged != len(mods):
        raise Fail(
            "graft_input_invalid",
            f"어댑터 대상 층 {len(mods)} 가운데 {merged} 개만 init 가중치에서 찾음",
        )
    return {
        "tensors_merged": merged,
        "tensors_copied": copied,
        "delta_kept": kept,
        "shards": len(shards),
    }


def graft_meta(
    init_meta: dict[str, Any], ad_meta: dict[str, Any], *, adapter_cid: str, init_cid: str
) -> dict[str, Any]:
    """이식 산출 checkpoint.json(§15.44 ⑤): init 의 format·arch·model_family·params·dtype·tokenizer_line·declaration·bos + init{continued, init} ·
    step·tokens_seen = 어댑터 산출의 값 · training = 어댑터 산출의 training(cpt 꼴 그대로) + graft{adapter_from, adapter_init}."""
    out: dict[str, Any] = {k: init_meta[k] for k in INIT_META_KEYS}
    out.update(checks.inherited_of(init_meta))
    out["init"] = {"mode": "continued", "from_content_id": init_cid}
    out["step"] = ad_meta["step"]
    out["tokens_seen"] = ad_meta["tokens_seen"]
    out["training"] = {
        **ad_meta["training"],
        "graft": {
            "adapter_from": adapter_cid,
            "adapter_init": (ad_meta.get("init") or {}).get("from_content_id"),
        },
    }
    return out


def carry_files(init_dir: Path, ad_dir: Path) -> dict[str, Path]:
    """바이트 그대로 싣는 파일(산출 상대 경로 → 원본): init 의 model/ 안 safetensors 밖 파일 전부 · tokenizer/ 전부 · tokenizer-audit.json ·
    어댑터 산출의 adapter/ 전부."""
    out: dict[str, Path] = {}
    for f in sorted((init_dir / "model").iterdir()):
        if f.is_file() and f.suffix != ".safetensors":
            out[f"model/{f.name}"] = f
    for f in sorted((init_dir / "tokenizer").iterdir()):
        if f.is_file():
            out[f"tokenizer/{f.name}"] = f
    out["tokenizer-audit.json"] = init_dir / "tokenizer-audit.json"
    for f in sorted((ad_dir / "adapter").iterdir()):
        if f.is_file():
            out[f"adapter/{f.name}"] = f
    return out


# ───────────────────────────── 종료 검사 ─────────────────────────────


def graft_carry_problems(art: Path, init_dir: Path, ad_dir: Path | None) -> list[str]:
    """cpt.graft_carry(도구 범위 — §15.44 ⑥): 복사한 파일 바이트 = init(model/ 의 safetensors 밖 · tokenizer/ · tokenizer-audit.json) ·
    adapter/ 바이트 = 어댑터 산출 · checkpoint.json declaration·bos = init · training.graft 칸이 있음 · init.from_content_id = init."""
    from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

    probs: list[str] = []
    if ad_dir is None:
        return ["cpt.graft_carry: 입력 adapter 를 출력 루트에서 찾지 못함"]
    want = carry_files(init_dir, ad_dir)
    for rel, src in want.items():
        got = art / rel
        if not got.is_file():
            probs.append(f"cpt.graft_carry: {rel} 가 없음")
        elif LR.file_sha256(got) != LR.file_sha256(src):
            probs.append(
                f"cpt.graft_carry: {rel} 바이트가 원본({src.parent.name}/{src.name})과 다름"
            )
    extra = sorted(
        p.relative_to(art).as_posix()
        for d in ("tokenizer", "adapter")
        if (art / d).is_dir()
        for p in (art / d).iterdir()
        if p.relative_to(art).as_posix() not in want
    )
    extra += sorted(
        f"model/{p.name}"
        for p in (art / "model").iterdir()
        if p.suffix != ".safetensors" and f"model/{p.name}" not in want
    )
    if extra:
        probs.append(f"cpt.graft_carry: 원본에 없는 파일 {extra[:5]}")
    init_shards = sorted(f.name for f in (init_dir / "model").glob("*.safetensors"))
    art_shards = sorted(f.name for f in (art / "model").glob("*.safetensors"))
    if init_shards != art_shards:
        probs.append(
            f"cpt.graft_carry: 가중치 샤드 이름이 init 과 다름 {art_shards[:3]} ≠ {init_shards[:3]}"
        )
    try:
        meta = _json(art / "checkpoint.json")
        im = _json(init_dir / "checkpoint.json")
    except (OSError, ValueError) as e:
        return [*probs, f"cpt.graft_carry: checkpoint.json 을 읽지 못함 — {e}"]
    for k in (*INIT_META_KEYS, *checks.INHERITED_KEYS):
        if meta.get(k, "(없음)") != im.get(k, "(없음)"):
            probs.append(f"cpt.graft_carry: checkpoint.json {k} 가 init 과 다름")
    gr = (meta.get("training") or {}).get("graft")
    if not (isinstance(gr, dict) and gr.get("adapter_from") and "adapter_init" in gr):
        probs.append(
            f"cpt.graft_carry: checkpoint.json training.graft{{adapter_from, adapter_init}} 가 없음: {gr!r}"
        )
    return probs


def graft_postcheck(
    art: Path,
    p: TrainParams,
    *,
    manifest_line: str | None,
    init_dir: Path | None = None,
    adapter_dir: Path | None = None,
) -> list[str]:
    """이식 산출의 종료 검사(§15.44 ⑥): checkpoint.files_present · checkpoint.meta_shape · checkpoint.tokenizer_line_matches · checkpoint.eos_preserved ·
    checkpoint.lora_merged(init = 이 init) · checkpoint.lora_adapter_shape · cpt.graft_carry · cpt.no_absolute_paths · 공통 셋."""
    from .merge import eos_problems  # noqa: PLC0415

    art = Path(art)
    root = input_root(art.parents[2])
    assert p.adapter is not None
    idir = init_dir or _find_dir(root, p.init.content_id)
    adir = adapter_dir or _find_dir(root, p.adapter.content_id)
    probs = checkpoint_problems(art, manifest_line=manifest_line, native=True)
    try:
        init = _json(art / "checkpoint.json").get("init") or {}
        if init.get("mode") != "continued" or init.get("from_content_id") != p.init.content_id:
            probs.append(
                f"checkpoint.meta_shape: init 이 {{mode: continued, from_content_id: init}} 가 아님: {init}"
            )
    except (OSError, ValueError, AttributeError):
        pass
    if idir is None:
        probs.append("checkpoint.lora_merged: 입력 init 체크포인트를 출력 루트에서 찾지 못함")
    else:
        probs += eos_problems(art / "model", idir / "model")
        probs += checks.lora_type_problems(art, idir)
        probs += graft_carry_problems(art, idir, adir)
    probs += absolute_path_problems(art, machine_roots(), check="cpt.no_absolute_paths")
    probs += common_artifact_problems(art, checks.GRAFT_MEASURES)
    return probs


# ───────────────────────────── 실행 ─────────────────────────────


def run_graft(bundle: dict[str, Any], out: Path, argv: list[str], t0: float) -> dict[str, Any]:
    """graft 전 경로: 시작 전 검사 → 파일 복사 · 샤드 흘려 쓰기 병합 · checkpoint.json → 종료 검사 → manifest."""
    from . import cli  # noqa: PLC0415 — cli 가 이 모듈을 함수 안에서 부름(순환 import 없음)
    from .runtime import peak_rss_mb, write_json  # noqa: PLC0415

    names = {**cli.DEFAULT_OUTPUTS, **(bundle.get("outputs") or {})}
    plan = precheck_graft(bundle.get("params") or {}, out, names=names)
    if plan.failures:
        raise cli._PrecheckFailed(plan.failures)
    p = plan.params
    assert p is not None and p.adapter is not None and plan.init_dir is not None
    ad_dir = plan.control_dirs["adapter"]
    test_knobs = knobs.measure()
    if test_knobs is None and ROLE in plan.hits:
        return {ROLE: plan.hits[ROLE].relative_to(out).as_posix(), "cached": {ROLE: True}}
    ad_meta = _json(ad_dir / "checkpoint.json")
    init_meta = _json(plan.init_dir / "checkpoint.json")
    spec = lora_spec_of(ad_meta)
    w = M.ArtifactWriter(out, tool=TOOL, name=names[ROLE])
    for rel, src in carry_files(plan.init_dir, ad_dir).items():
        (w.path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(
            src, w.path / rel
        )  # 바이트 그대로(하드 링크 아님 — 산출끼리 inode 를 나누지 않음)
    if _break() == "carry":
        with open(w.path / "model" / "config.json", "ab") as fh:
            fh.write(b" ")
    t_merge = time.monotonic()
    st = merge_shards(plan.init_dir / "model", ad_dir / "adapter", spec, w.path / "model")
    merge_s = time.monotonic() - t_merge
    write_json(
        w.path / "checkpoint.json",
        graft_meta(
            init_meta, ad_meta, adapter_cid=p.adapter.content_id, init_cid=p.init.content_id
        ),
    )
    kept = [x for x in st["delta_kept"] if x == x]  # NaN(Δ = 0 층) 뺌
    gi = plan.graft or {}
    measures: dict[str, Any] = dict.fromkeys(
        checks.GRAFT_MEASURES
    )  # 학습 없음 — 학습 measure 는 모두 null(§15.44)
    measures["cpt.test_knobs"] = test_knobs
    measures["cpt.graft"] = {
        "adapter_from": p.adapter.content_id,
        "adapter_init": gi.get("adapter_init"),
        "init": p.init.content_id,
        "targets": spec.targets,
        "tensors_merged": st["tensors_merged"],
        "tensors_copied": st["tensors_copied"],
        "tokenizer": gi.get("tokenizer"),
        "config": gi.get("config"),
        "delta_kept": {
            "median": statistics.median(kept) if kept else None,
            "min": min(kept) if kept else None,
            "zero_delta_layers": len(st["delta_kept"]) - len(kept),
        },
        "seconds": round(merge_s, 1),  # 샤드 흘려 쓰기 병합(대상 층 셈 + 바이트 복사)의 벽시계 초
    }
    body = checks.resolved_body(p, ROLE, GRAFT_COMMAND)
    ignored = {
        k: v
        for k, v in p.model_dump(mode="json").items()
        if k in checks.CACHE_IGNORE and v is not None
    }
    measures["cpt.wall_seconds"] = round(
        time.monotonic() - t0, 3
    )  # 시작 전 검사·복사·병합(종료 검사·manifest 앞까지)
    measures["cpt.peak_rss_mb"] = peak_rss_mb()
    cli._write_common(w.path, body, measures, bundle, argv, out, ignored, GRAFT_COMMAND)
    probs = graft_postcheck(
        w.path,
        p,
        manifest_line=plan.init_m.get("tokenizer_line"),
        init_dir=plan.init_dir,
        adapter_dir=ad_dir,
    )
    if probs:
        raise Fail("postcheck_failed", "; ".join(probs), item="postcheck")
    rights = rights_min(rights_of(plan.init_m), rights_of(_manifest(ad_dir)))
    final = cli._commit(w, role=ROLE, key=plan.keys[ROLE], body=body, plan=plan, rights=rights)
    if test_knobs is None:
        keyindex.record(out, plan.keys[ROLE], final)
    print(
        f"{TOOL}: 이식 — 대상 층 {st['tensors_merged']} · 그대로 {st['tensors_copied']} · 샤드 {st['shards']} · "
        f"병합 {round(merge_s, 1)}초 · 증분 보존 중앙값 {measures['cpt.graft']['delta_kept']['median']}"
    )
    return {ROLE: final.relative_to(out).as_posix(), "cached": {ROLE: False}}


def _manifest(d: Path) -> dict[str, Any]:
    return M.read_manifest(d) or {}
