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
import re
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
from .params import GRAFT_ACCEPTS, GRAFT_COMMAND, GRAFT_MODE_DELTA, TrainParams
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
#: 〔§15.48 ⑦〕 차이 꼴(trained·base) 오류 꼬리 — 회복 문구에 덧붙인 문장과 같은 뜻
GRAFT_DELTA_HINT = " — 차이 꼴(trained·base)은 전체 학습 final 과 그 학습의 init 을 함께 주고, init 은 그와 같은 구조·텐서 이름·토큰 id 표의 다른 체크포인트여야 합니다(cpt.md §15.48)"
#: 〔§15.48 ②〕 trained 가 받는 타입 · 차이 꼴 대상 텐서 자료형(safetensors 머리 — 세 쪽 모두 이 자료형이어야 대상)
TRAINED_TYPE = "checkpoint_native"
DELTA_DTYPE = "BF16"
#: 실물 그림자 전용 손잡이 값(PMODEL_CPT_BREAK=graft_break:<이것> — §15.48 ⑨ ⓔ)
SHADOW_KNOB = "shadow_lora_trained"
#: 차이 꼴 조각 크기(원소) — 큰 텐서(임베딩 등)를 조각으로 흘려 셈(원소마다 셈이라 결과 바이트는 조각과 무관). 한때 메모리 ≈ 조각 × (bf16 셋 + fp32 몇) 바이트
_DELTA_CHUNK = 1 << 24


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
    # params.command_fit — 꼴 가름(§15.48 ②): adapter 만 = 어댑터 꼴 · trained·base 둘 다 = 차이 꼴 · 그 밖 = graft_input_invalid
    #   (표본 상한 limit · 엔진 이름 engine · 로그 수준은 spine 이 넣을 수 있어 받음)
    mode = p.graft_mode()
    if mode is None:
        given = [k for k in ("adapter", "trained", "base") if getattr(p, k) is not None]
        plan.fail(
            "params.command_fit",
            "graft_input_invalid",
            f"graft 의 입력은 adapter 하나(어댑터 꼴 — 다른 init 에서 학습한 LoRA final) 또는 trained·base 둘(차이 꼴 — 전체 학습 final 과 그 init)이어야 합니다 "
            f"— 받은 것 {given or '없음'}(cpt.md §15.44·§15.48 ②)",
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
            f"graft 는 파라미터 {other} 를 받지 않습니다 — 받는 것은 입력(adapter·init 또는 trained·base·init)뿐입니다(학습 없음 — cpt.md §15.44 ③·§15.48)",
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
    if mode == GRAFT_MODE_DELTA:
        return precheck_delta(plan, p, out, names=names)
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
        fit = graft_fit_problems(ad_dir, ad_meta, plan.init_dir, init_meta)
        for why in fit:
            plan.fail("edges.graft_fit", "graft_input_invalid", why + GRAFT_HINT)
        # 대상 층 자료형(§15.45 (나) · §15.50 ⑤) — 메타·모양이 맞을 때 한 번, 무거운 병합 전에 멈춤(실행 중 merge_shards 대조는 지킴)
        if not fit:
            try:
                dprobs = target_dtype_problems(plan.init_dir, ad_dir)
            except (OSError, ValueError, struct.error) as e:
                dprobs = [f"대상 층 자료형을 읽지 못함 — {e}"]
            for why in dprobs:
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


def carry_files(init_dir: Path, ad_dir: Path | None) -> dict[str, Path]:
    """바이트 그대로 싣는 파일(산출 상대 경로 → 원본): init 의 model/ 안 safetensors 밖 파일 전부 · tokenizer/ 전부 · tokenizer-audit.json ·
    어댑터 산출의 adapter/ 전부(차이 꼴 — ad_dir = None — 은 adapter/ 없음, §15.48 ③)."""
    out: dict[str, Path] = {}
    for f in sorted((init_dir / "model").iterdir()):
        if f.is_file() and f.suffix != ".safetensors":
            out[f"model/{f.name}"] = f
    for f in sorted((init_dir / "tokenizer").iterdir()):
        if f.is_file():
            out[f"tokenizer/{f.name}"] = f
    out["tokenizer-audit.json"] = init_dir / "tokenizer-audit.json"
    if ad_dir is None:
        return out
    for f in sorted((ad_dir / "adapter").iterdir()):
        if f.is_file():
            out[f"adapter/{f.name}"] = f
    return out


# ───────────────────────────── 종료 검사 ─────────────────────────────


def graft_carry_problems(
    art: Path, init_dir: Path, ad_dir: Path | None, *, delta: bool = False
) -> list[str]:
    """cpt.graft_carry(도구 범위 — §15.44 ⑥): 복사한 파일 바이트 = init(model/ 의 safetensors 밖 · tokenizer/ · tokenizer-audit.json) ·
    adapter/ 바이트 = 어댑터 산출 · checkpoint.json declaration·bos = init · training.graft 칸이 있음 · init.from_content_id = init.
    차이 꼴(delta — §15.48 ⑤)은 adapter/ 대조 대신 adapter/ 없음 · training.graft{mode: delta, trained_from, base}."""
    from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

    probs: list[str] = []
    if ad_dir is None and not delta:
        return ["cpt.graft_carry: 입력 adapter 를 출력 루트에서 찾지 못함"]
    if delta and (art / "adapter").exists():
        probs.append("cpt.graft_carry: 차이 꼴 산출에 adapter/ 가 있음")
    want = carry_files(init_dir, None if delta else ad_dir)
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
    if delta:
        if not (
            isinstance(gr, dict)
            and gr.get("mode") == GRAFT_MODE_DELTA
            and gr.get("trained_from")
            and gr.get("base")
        ):
            probs.append(
                f"cpt.graft_carry: checkpoint.json training.graft{{mode: delta, trained_from, base}} 가 없음: {gr!r}"
            )
    elif not (isinstance(gr, dict) and gr.get("adapter_from") and "adapter_init" in gr):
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
    if p.graft_mode() == GRAFT_MODE_DELTA:
        return delta_postcheck(art, p, manifest_line=manifest_line, init_dir=init_dir)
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
    assert p is not None and plan.init_dir is not None
    if p.graft_mode() == GRAFT_MODE_DELTA:
        return run_delta(bundle, out, argv, t0, plan, names)
    assert p.adapter is not None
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


# ═════════════════════ 차이 꼴(§15.48 — 전체 가중치 차이 이식) ═════════════════════
#
# 입력 셋: trained(전체 파라미터 사전학습 final) · base(그 학습의 init) · init(얹을 체크포인트 — 지시 반입본).
# 처리: init 의 샤드마다 머리 바이트 그대로 + 텐서를 자료 위치 순서로 흘려 씀 — 대상(세 쪽 같은 이름·모양·BF16 인 텐서 전부, 임베딩 포함)은
# 공용 엔진 LR.delta_weight(fp32(W_init) + (fp32(W_trained) − fp32(W_base)) → bf16 한 번), 그 밖(부동소수 아닌 텐서·다른 자료형)은 init 바이트 그대로.
# trained·base 는 이름으로 찾음(샤드 나눔이 init 과 달라도 됨) · 큰 텐서는 조각(_DELTA_CHUNK 원소)으로 흘려 셈.


def _st_index(model_dir: Path) -> dict[str, tuple[Path, int, int, str, list[int]]]:
    """model/ 의 safetensors 샤드 머리 → {텐서 이름: (파일, 파일 안 자료 시작 바이트, 바이트 수, 자료형, 모양)}(머리만 읽음)."""
    out: dict[str, tuple[Path, int, int, str, list[int]]] = {}
    for f in sorted(Path(model_dir).glob("*.safetensors")):
        n, hdr = _st_header(f)
        for k, v in hdr.items():
            if k == "__metadata__":
                continue
            b, e = v["data_offsets"]
            out[k] = (f, 8 + n + b, e - b, v["dtype"], list(v["shape"]))
    return out


def _is_target(
    k: str,
    dtype: str,
    shape: list[int],
    nbytes: int,
    it: dict[str, tuple[Path, int, int, str, list[int]]],
    ib: dict[str, tuple[Path, int, int, str, list[int]]],
) -> bool:
    """차이 꼴 대상 = 세 쪽에 같은 이름·같은 모양·BF16 으로 있는 텐서(§15.48 ③)."""
    return (
        dtype == DELTA_DTYPE
        and k in it
        and k in ib
        and all(
            x[3] == DELTA_DTYPE and x[4] == list(shape) and x[2] == nbytes for x in (it[k], ib[k])
        )
    )


def trained_full_problems(tr_dir: Path, tr_meta: dict[str, Any]) -> list[str]:
    """inputs.trained_full(§15.48 ④): trained 가 전체 학습 산출 — checkpoint.json training 칸 없음 또는 method = full(types.toml checkpoint_hf
    「하류가 읽어도 되는 공통 칸」 — cpt 의 전체 학습 산출은 training 칸 자체가 없음) · adapter/ 없음(LoRA 산출은 어댑터 꼴로)."""
    probs = []
    tr = tr_meta.get("training")
    method = tr.get("method") if isinstance(tr, dict) else None
    if not (tr is None or method == "full"):
        probs.append(
            f"trained 가 전체 학습 산출이 아닙니다(checkpoint.json training.method = {method!r} — LoRA 산출은 입력 adapter 로 어댑터 꼴을 씁니다)"
        )
    if (tr_dir / "adapter").exists():
        probs.append(
            "trained 에 adapter/ 가 있습니다(LoRA 산출 — 입력 adapter 로 어댑터 꼴을 씁니다)"
        )
    return probs


def delta_fit_problems(
    dirs: dict[str, Path], metas: dict[str, dict[str, Any]]
) -> tuple[list[str], dict[str, Any]]:
    """edges.delta_fit(§15.48 ④) 가운데 메타·가중치 머리 몫: 세 쪽(trained·base·init) arch·model_family·params 같음 · model/ 텐서 이름 집합·모양·자료형이
    셋 다 같음 · 대상(BF16) 텐서가 하나 이상. 반환 = (문제, {tensors, targets})."""
    probs = []
    for k in ("arch", "model_family", "params"):
        vals = {r: metas[r].get(k) for r in ("trained", "base", "init")}
        if len({json.dumps(v, sort_keys=True) for v in vals.values()}) != 1:
            probs.append(f"세 입력의 checkpoint.json {k} 가 다릅니다 {vals}")
    try:
        idx = {r: _st_index(dirs[r] / "model") for r in ("trained", "base", "init")}
    except (OSError, ValueError, KeyError, struct.error) as e:
        return [*probs, f"가중치 머리를 읽지 못함 — {e}"], {}
    names = {r: set(v) for r, v in idx.items()}
    for r in ("trained", "base"):
        only_r, only_i = sorted(names[r] - names["init"]), sorted(names["init"] - names[r])
        if only_r or only_i:
            probs.append(
                f"{r} 와 init 의 텐서 이름이 다릅니다({r} 에만 {len(only_r)} 개 {only_r[:3]} · init 에만 {len(only_i)} 개 {only_i[:3]})"
            )
    common = names["trained"] & names["base"] & names["init"]
    bad = sorted(
        k
        for k in common
        if len({(idx[r][k][3], tuple(idx[r][k][4])) for r in ("trained", "base", "init")}) != 1
    )
    if bad:
        probs.append(
            f"세 입력의 텐서 모양·자료형이 다른 것 {len(bad)} 개 "
            f"{[(k, {r: (idx[r][k][3], idx[r][k][4]) for r in ('trained', 'base', 'init')}) for k in bad[:2]]}"
        )
    targets = [k for k in common if k not in bad and idx["init"][k][3] == DELTA_DTYPE]
    if not targets:
        probs.append(f"대상 텐서({DELTA_DTYPE} — 세 쪽 같은 이름·모양)가 하나도 없습니다")
    return probs, {"tensors": len(names["init"]), "targets": len(targets)}


def precheck_delta(
    plan: checks.Plan, p: TrainParams, out: Path, *, names: dict[str, str] | None = None
) -> checks.Plan:
    """graft 차이 꼴의 시작 전 검사(§15.48 ④ — 전수): inputs.manifest · inputs.not_sample · inputs.boundary_recheck(init) · inputs.trained_full ·
    edges.delta_base_is_trained_init · edges.graft_other_init(init ≠ base) · edges.delta_fit(메타·텐서 머리·토큰 id 표 두 짝·모델 설정 base↔init) ·
    upstream.revoked · env.engine_present · env.disk_free(init model/ × 1.1) · output.dir_writable · output.by_key."""
    assert p.trained is not None and p.base is not None
    root = input_root(out)
    plan.root = root
    got: dict[str, tuple[Path, dict[str, Any]]] = {}
    for role, ref, types in (
        ("trained", p.trained, (TRAINED_TYPE,)),
        ("base", p.base, checks.INIT_TYPES),
        ("init", p.init, checks.INIT_TYPES),
    ):
        try:
            got[role] = read_input(root, role, ref, types)
        except Fail as e:
            plan.fail("inputs.manifest", e.error_type, e.message)
    if len(got) != 3:
        return plan
    plan.init_dir, plan.init_m = got["init"]
    plan.control_dirs["trained"] = got["trained"][0]
    plan.control_dirs["base"] = got["base"][0]
    dirs = {r: d for r, (d, _m) in got.items()}
    # inputs.not_sample
    for role, (d, m) in got.items():
        try:
            why = sample_problem(m, d, consumer_is_sample=p.limit is not None)
        except M.ManifestError as e:
            why = f"입력 `{role}` 의 resolved_config 를 읽지 못해 표본 여부를 모릅니다 — {e}"
        if why:
            plan.fail("inputs.not_sample", "input_is_sample", why)
    # inputs.boundary_recheck — init(어댑터 꼴과 같은 함수)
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
    try:
        metas = {r: _json(d / "checkpoint.json") for r, d in dirs.items()}
    except (OSError, ValueError) as e:
        plan.fail("edges.delta_fit", "graft_input_invalid", f"checkpoint.json 을 읽지 못함 — {e}")
        return plan
    # inputs.trained_full — 시험 손잡이 graft_break:shadow_lora_trained(§15.48 ⑨ ⓔ 실물 그림자 전용 — 전체 학습 산출이 생기기 전 LoRA final 의
    #   병합 가중치를 「전체 학습 산출」처럼 넣어 이름·모양·시간·메모리를 잼. 손잡이는 measure cpt.test_knobs 에 남고 열쇠 색인에 기록하지 않음)
    tf = trained_full_problems(dirs["trained"], metas["trained"])
    if tf and _break() == SHADOW_KNOB:
        plan.notes.append(f"그림자 손잡이 {SHADOW_KNOB} — inputs.trained_full 건너뜀: {tf}")
        tf = []
    for why in tf:
        plan.fail("inputs.trained_full", "graft_input_invalid", why + GRAFT_DELTA_HINT)
    # edges.delta_base_is_trained_init
    tr_init = (metas["trained"].get("init") or {}).get("from_content_id")
    if tr_init != p.base.content_id:
        plan.fail(
            "edges.delta_base_is_trained_init",
            "graft_input_invalid",
            f"base({p.base.content_id})가 trained 를 학습한 init(checkpoint.json init.from_content_id = {tr_init})이 아닙니다"
            + GRAFT_DELTA_HINT,
        )
    # edges.graft_other_init — init ≠ base(같으면 차이를 자기 자신에 더함 = trained 의 bf16 사본)
    if p.init.content_id == p.base.content_id:
        plan.fail(
            "edges.graft_other_init",
            "graft_input_invalid",
            f"init 과 base 가 같습니다({p.base.content_id}) — 차이를 학습한 init 에 다시 더하면 trained 의 사본입니다"
            + GRAFT_DELTA_HINT,
        )
    # edges.delta_fit — 메타 · 텐서 이름·모양·자료형
    fit_probs, fit = delta_fit_problems(dirs, metas)
    for why in fit_probs:
        plan.fail("edges.delta_fit", "graft_input_invalid", why + GRAFT_DELTA_HINT)
    # edges.delta_fit — 토큰 id 표(base·init 짝과 trained·init 짝 — §15.44 ④ 와 같은 함수). measure 는 base·init 짝(§15.44 ⑦ 꼴 그대로)
    toks: dict[str, Any] = {}
    for r in ("base", "trained"):
        try:
            toks[r] = tokenizer_compare(
                dirs[r] / "tokenizer" / "tokenizer.json",
                plan.init_dir / "tokenizer" / "tokenizer.json",
            )
        except (OSError, ValueError, KeyError, TypeError) as e:
            plan.fail(
                "edges.delta_fit",
                "graft_input_invalid",
                f"{r} 의 tokenizer.json 을 읽지 못함 — {e}",
            )
            continue
        t = toks[r]
        if not (t["vocab_same"] and t["added_same"]):
            plan.fail(
                "edges.delta_fit",
                "graft_input_invalid",
                f"{r} 와 init 의 토큰 id 표가 다릅니다(어휘 같음 {t['vocab_same']} · 특수 토큰 같음 {t['added_same']} · "
                f"어휘 수 {t['vocab_size']})" + GRAFT_DELTA_HINT,
            )
    # edges.delta_fit — 모델 설정 의미 대조 base ↔ init(§15.46 ① 과 같은 뺄 칸 — base 가 입력이라 출력 루트를 찾지 않음)
    try:
        cfg = config_compare(dirs["base"], plan.init_dir)
    except (OSError, ValueError) as e:
        plan.fail("edges.delta_fit", "graft_input_invalid", f"model/config.json 을 읽지 못함 — {e}")
        cfg = None
    if cfg is not None and cfg["same"] is False:
        plan.fail(
            "edges.delta_fit",
            "graft_input_invalid",
            f"base 와 init 의 모델 설정(model/config.json — {', '.join(CONFIG_IGNORE)} 뺌)이 다릅니다: {cfg['diff_keys'][:5]}"
            + GRAFT_DELTA_HINT,
        )
    plan.graft = {
        "mode": GRAFT_MODE_DELTA,
        "tokenizer": toks.get("base"),
        "config": cfg,
        "fit": fit,
    }
    # upstream.revoked
    rv = revoked_problems(root, [c["content_id"] for c in checks.parents_of(p)])
    if rv:
        plan.fail("upstream.revoked", "upstream_revoked", "; ".join(rv))
    # env.engine_present
    plan.engine_versions, eprobs = engine_status(checks.ENGINE_DISTS)
    if eprobs:
        plan.fail("env.engine_present", "engine_missing", "엔진 확인 실패: " + "; ".join(eprobs))
    # env.disk_free — init model/ 바이트 × 1.1(§15.48 ④)
    need = sum(f.stat().st_size for f in (plan.init_dir / "model").iterdir() if f.is_file())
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
        "rule": "init model/ 바이트(cpt.md §15.48 ④)",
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


class _Reader:
    """파일 손잡이 묶음 — 같은 파일을 여러 텐서가 읽을 때 한 번만 엶."""

    def __init__(self) -> None:
        self.fh: dict[Path, Any] = {}

    def read(self, f: Path, at: int, n: int) -> bytearray:
        h = self.fh.get(f)
        if h is None:
            h = self.fh[f] = open(f, "rb")  # noqa: SIM115 — close() 에서 닫음
        h.seek(at)
        buf = bytearray(n)
        if h.readinto(buf) != n:
            raise Fail("input_invalid", f"{f.name} 의 텐서 자료가 짧음(자리 {at} · {n} 바이트)")
        return buf

    def close(self) -> None:
        for h in self.fh.values():
            h.close()
        self.fh.clear()


def _delta_chunk(
    bi: bytearray, bt: bytearray, bb: bytearray, half: bool
) -> tuple[bytes, dict[str, float]]:
    """조각 하나: 산출 바이트 + 통계(zero = Δ = 0 원소 · lost = Δ ≠ 0 인데 산출 = W_init · 제곱합 넷(fp64 — 보존·차이·기반·init) · ident = 자기 대조 어긋난 원소)."""
    import torch  # noqa: PLC0415

    from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

    wi = torch.frombuffer(bi, dtype=torch.bfloat16)
    wt = torch.frombuffer(bt, dtype=torch.bfloat16)
    wb = torch.frombuffer(bb, dtype=torch.bfloat16)
    if half:  # 시험 손잡이 graft_break:delta_half — Δ 를 0.5 배(cpt.delta_merged 음성 대조)
        out = (wi.to(torch.float32) + 0.5 * (wt.to(torch.float32) - wb.to(torch.float32))).to(
            torch.bfloat16
        )
    else:
        out = LR.delta_weight(wi, wt, wb)
    d = wt.to(torch.float32) - wb.to(torch.float32)
    of, wif = out.to(torch.float32), wi.to(torch.float32)
    ident = LR.delta_weight(wb, wt, wb)
    st = {
        "zero": int((d == 0).sum()),
        "lost": int(((d != 0) & (of == wif)).sum()),
        "ss_kept": float((of - wif).double().pow(2).sum()),
        "ss_delta": float(d.double().pow(2).sum()),
        "ss_base": float(wb.to(torch.float64).pow(2).sum()),
        "ss_init": float(wi.to(torch.float64).pow(2).sum()),
        "ident": int((ident.view(torch.int16) != wt.view(torch.int16)).sum()),
    }
    return out.contiguous().view(torch.uint8).numpy().tobytes(), st


def merge_delta_shards(
    init_model: Path, trained_model: Path, base_model: Path, dst: Path
) -> dict[str, Any]:
    """init model/ 의 샤드마다 머리 바이트 그대로 + 텐서를 자료 위치 순서로 흘려 씀 — 대상(세 쪽 같은 이름·모양·BF16)은 LR.delta_weight 를
    조각마다, 그 밖은 init 바이트 그대로. 반환 = {tensors_merged, tensors_copied, shards, elements, zero, lost, identity_mismatch[이름], kept[], norm_ratio[],
    per_tensor[{name, elements, zero, lost, ss_init, ss_base}](대상 텐서마다 — delta_breakdown 재료, 자료 위치 순서)}."""
    brk = _break() or ""
    kill_after = int(brk.split(":", 1)[1]) if brk.startswith("kill_after_shard:") else None
    half = brk == "delta_half"
    it, ib = _st_index(trained_model), _st_index(base_model)
    dst.mkdir(parents=True, exist_ok=True)
    merged = copied = 0
    tot = {"elements": 0, "zero": 0, "lost": 0}
    ident_bad: list[str] = []
    kept: list[float] = []
    ratio: list[float] = []
    per: list[dict[str, Any]] = []
    rd = _Reader()
    shards = sorted(init_model.glob("*.safetensors"))
    try:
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
                    if _is_target(k, v["dtype"], v["shape"], e - b, it, ib):
                        s = dict.fromkeys(
                            ("zero", "lost", "ss_kept", "ss_delta", "ss_base", "ss_init", "ident"),
                            0.0,
                        )
                        step = _DELTA_CHUNK * 2
                        for o in range(0, e - b, step):
                            m = min(step, e - b - o)
                            bi = bytearray(src.read(m))
                            bt = rd.read(it[k][0], it[k][1] + o, m)
                            bb = rd.read(ib[k][0], ib[k][1] + o, m)
                            ob, cs = _delta_chunk(bi, bt, bb, half)
                            w.write(ob)
                            for kk in s:
                                s[kk] += cs[kk]
                            del bi, bt, bb, ob
                        tot["elements"] += (e - b) // 2
                        tot["zero"] += int(s["zero"])
                        tot["lost"] += int(s["lost"])
                        per.append(
                            {
                                "name": k,
                                "elements": (e - b) // 2,
                                "zero": int(s["zero"]),
                                "lost": int(s["lost"]),
                                "ss_init": s["ss_init"],
                                "ss_base": s["ss_base"],
                            }
                        )
                        if s["ident"]:
                            ident_bad.append(k)
                        if s["ss_delta"] > 0:
                            kept.append((s["ss_kept"] / s["ss_delta"]) ** 0.5)
                            if s["ss_base"] > 0:
                                ratio.append((s["ss_delta"] / s["ss_base"]) ** 0.5)
                        merged += 1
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
    finally:
        rd.close()
    if merged == 0:
        raise Fail(
            "graft_input_invalid",
            "차이 꼴 대상 텐서(세 쪽 같은 이름·모양·BF16)를 init 가중치에서 하나도 찾지 못함",
        )
    return {
        "tensors_merged": merged,
        "tensors_copied": copied,
        "shards": len(shards),
        **tot,
        "identity_mismatch": ident_bad,
        "kept": kept,
        "norm_ratio": ratio,
        "per_tensor": per,
    }


#: 층 묶음(§15.50 ④) — 텐서 이름의 첫 `.layers.<n>`(n 뒤는 `.` 또는 끝)까지가 묶음 이름
_LAYER_GROUP = re.compile(r"\.layers\.(\d+)(?=\.|$)")
#: worst 에 싣는 텐서 수(§15.50 ④)
WORST_N = 5


def layer_group(name: str) -> str | None:
    """텐서 이름의 첫 `.layers.<n>` 까지의 앞부분 — 없으면 None(층 밖 묶음)."""
    m = _LAYER_GROUP.search(name)
    return name[: m.end()] if m else None


def _group_order(g: str | None) -> tuple[int, str, int]:
    """앞부분 글자에서 층 번호 앞까지 → 층 번호(정수) → None 마지막."""
    if g is None:
        return (1, "", 0)
    stem, n = g.rsplit(".", 1)
    return (0, stem, int(n))


def _share(a: int, n: int) -> float | None:
    return a / n if n else None


def delta_breakdown(per: list[dict[str, Any]]) -> dict[str, Any]:
    """measure cpt.graft.delta 의 층별 분해(§15.50 ④ — 판정 없음): by_layer[{group, tensors, elements, zero_share, lost_share, init_scale}]
    (분모 = 묶음 대상 원소 · init_scale = √ΣW_init² ÷ √ΣW_base², 기반 제곱합이 0 이면 null) · worst[{name, lost_share, zero_share}]
    (텐서 lost_share 큰 순 다섯 — 같으면 이름 글자 순)."""
    acc: dict[str | None, dict[str, Any]] = {}
    for t in per:
        a = acc.setdefault(
            layer_group(t["name"]),
            {"tensors": 0, "elements": 0, "zero": 0, "lost": 0, "ss_init": 0.0, "ss_base": 0.0},
        )
        a["tensors"] += 1
        for k in ("elements", "zero", "lost", "ss_init", "ss_base"):
            a[k] += t[k]
    by_layer = [
        {
            "group": g,
            "tensors": a["tensors"],
            "elements": a["elements"],
            "zero_share": _share(a["zero"], a["elements"]),
            "lost_share": _share(a["lost"], a["elements"]),
            "init_scale": (a["ss_init"] ** 0.5) / (a["ss_base"] ** 0.5)
            if a["ss_base"] > 0
            else None,
        }
        for g, a in sorted(acc.items(), key=lambda x: _group_order(x[0]))
    ]
    rows = [
        {
            "name": t["name"],
            "lost_share": _share(t["lost"], t["elements"]),
            "zero_share": _share(t["zero"], t["elements"]),
        }
        for t in per
    ]
    rows.sort(key=lambda r: (-(r["lost_share"] or 0.0), r["name"]))
    return {"by_layer": by_layer, "worst": rows[:WORST_N]}


def graft_meta_delta(
    init_meta: dict[str, Any],
    tr_meta: dict[str, Any],
    *,
    trained_cid: str,
    base_cid: str,
    init_cid: str,
) -> dict[str, Any]:
    """차이 꼴 산출 checkpoint.json(§15.48 ③ — §15.44 ⑤ 그대로이되): init 의 칸 + init{continued, init} · step·tokens_seen = trained 의 값 ·
    training = trained 의 training(cpt 전체 학습 산출은 칸이 없음 → {method: full}) + graft{mode: delta, trained_from, base}."""
    out: dict[str, Any] = {k: init_meta[k] for k in INIT_META_KEYS}
    out.update(checks.inherited_of(init_meta))
    out["init"] = {"mode": "continued", "from_content_id": init_cid}
    out["step"] = tr_meta["step"]
    out["tokens_seen"] = tr_meta["tokens_seen"]
    tr = tr_meta.get("training")
    out["training"] = {
        **(tr if isinstance(tr, dict) else {"method": "full"}),
        "graft": {"mode": GRAFT_MODE_DELTA, "trained_from": trained_cid, "base": base_cid},
    }
    return out


def delta_merged_problems(
    art: Path, init_dir: Path, trained_dir: Path, base_dir: Path
) -> list[str]:
    """cpt.delta_merged · cpt.delta_identity(§15.48 ⑤ — 도구 범위): 산출 샤드마다 머리 바이트 = init · 대상 텐서 전부를 세 입력에서 다시 셈해
    산출 = bf16(fp32(W_init) + (fp32(W_trained) − fp32(W_base))) 비트 같음 · 대상 밖 = init 바이트 · 양성 대조(산출을 쓰지 않고 셈만):
    대상마다 bf16(fp32(W_base) + (fp32(W_trained) − fp32(W_base))) = W_trained 비트 같음."""
    import torch  # noqa: PLC0415

    from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

    probs: list[str] = []
    try:
        it, ib = _st_index(trained_dir / "model"), _st_index(base_dir / "model")
        ii, ia = _st_index(init_dir / "model"), _st_index(art / "model")
    except (OSError, ValueError, KeyError, struct.error) as e:
        return [f"cpt.delta_merged: 가중치 머리를 읽지 못함 — {e}"]
    for f in sorted((init_dir / "model").glob("*.safetensors")):
        g = art / "model" / f.name
        if not g.is_file():
            probs.append(f"cpt.delta_merged: 산출에 {f.name} 가 없음")
            continue
        n = _st_header(f)[0]
        with open(f, "rb") as a, open(g, "rb") as b:
            if a.read(8 + n) != b.read(8 + n):
                probs.append(f"cpt.delta_merged: 산출 {f.name} 의 머리 바이트가 init 과 다름")
    if set(ii) != set(ia):
        return [*probs, "cpt.delta_merged: 산출의 텐서 이름 집합이 init 과 다름"]
    bad_m: list[str] = []
    bad_i: list[str] = []
    n_t = 0
    rd = _Reader()
    try:
        for k in sorted(ii):
            fi, oi, ni, dt, sh = ii[k]
            fa, oa, _na, _d, _s = ia[k]
            tgt = _is_target(k, dt, sh, ni, it, ib)
            step = _DELTA_CHUNK * 2 if tgt else _COPY_CHUNK
            mm = ident = False
            for o in range(0, ni, step):
                m = min(step, ni - o)
                got = rd.read(fa, oa + o, m)
                wi = rd.read(fi, oi + o, m)
                if not tgt:
                    mm = mm or got != wi
                    continue
                wt = rd.read(it[k][0], it[k][1] + o, m)
                wb = rd.read(ib[k][0], ib[k][1] + o, m)
                ti, tt, tb = (torch.frombuffer(x, dtype=torch.bfloat16) for x in (wi, wt, wb))
                want = LR.delta_weight(ti, tt, tb).view(torch.int16)
                mm = mm or not torch.equal(want, torch.frombuffer(got, dtype=torch.int16))
                ident = ident or not torch.equal(
                    LR.delta_weight(tb, tt, tb).view(torch.int16), tt.view(torch.int16)
                )
            n_t += int(tgt)
            if mm:
                bad_m.append(k)
            if ident:
                bad_i.append(k)
    finally:
        rd.close()
    if bad_m:
        probs.append(
            f"cpt.delta_merged: 텐서 {len(bad_m)} 개가 다시 셈(대상 = init + (trained − base) 의 bf16 · 대상 밖 = init 바이트)과 다름 {bad_m[:3]}"
        )
    if n_t == 0:
        probs.append("cpt.delta_merged: 대상 텐서가 하나도 없음")
    if bad_i:
        probs.append(
            f"cpt.delta_identity: 대상 텐서 {len(bad_i)} 개에서 bf16(base + (trained − base)) ≠ trained {bad_i[:3]}"
        )
    return probs


def delta_postcheck(
    art: Path,
    p: TrainParams,
    *,
    manifest_line: str | None,
    init_dir: Path | None = None,
    trained_dir: Path | None = None,
    base_dir: Path | None = None,
) -> list[str]:
    """차이 꼴 산출의 종료 검사(§15.48 ⑤): checkpoint.files_present · checkpoint.meta_shape · checkpoint.tokenizer_line_matches · checkpoint.eos_preserved ·
    checkpoint.lora_merged·lora_adapter_shape(method = full — adapter/ 없는지만) · cpt.graft_carry(adapter/ 없음) · cpt.delta_merged · cpt.delta_identity ·
    cpt.no_absolute_paths · 공통 셋."""
    from .merge import eos_problems  # noqa: PLC0415

    art = Path(art)
    root = input_root(art.parents[2])
    assert p.trained is not None and p.base is not None
    idir = init_dir or _find_dir(root, p.init.content_id)
    tdir = trained_dir or _find_dir(root, p.trained.content_id)
    bdir = base_dir or _find_dir(root, p.base.content_id)
    probs = checkpoint_problems(art, manifest_line=manifest_line, native=True)
    try:
        meta = _json(art / "checkpoint.json")
        init = meta.get("init") or {}
        if init.get("mode") != "continued" or init.get("from_content_id") != p.init.content_id:
            probs.append(
                f"checkpoint.meta_shape: init 이 {{mode: continued, from_content_id: init}} 가 아님: {init}"
            )
        gr = (meta.get("training") or {}).get("graft") or {}
        if (gr.get("trained_from"), gr.get("base")) != (p.trained.content_id, p.base.content_id):
            probs.append(
                f"cpt.graft_carry: training.graft 의 trained_from·base 가 입력과 다름: {gr!r}"
            )
    except (OSError, ValueError, AttributeError):
        pass
    if idir is None:
        probs.append("cpt.delta_merged: 입력 init 체크포인트를 출력 루트에서 찾지 못함")
    else:
        probs += eos_problems(art / "model", idir / "model")
        probs += checks.lora_type_problems(art, idir)
        probs += graft_carry_problems(art, idir, None, delta=True)
        if tdir is None or bdir is None:
            probs.append("cpt.delta_merged: 입력 trained·base 를 출력 루트에서 찾지 못함")
        else:
            probs += delta_merged_problems(art, idir, tdir, bdir)
    probs += absolute_path_problems(art, machine_roots(), check="cpt.no_absolute_paths")
    probs += common_artifact_problems(art, checks.GRAFT_MEASURES)
    return probs


def _med(xs: list[float]) -> float | None:
    return statistics.median(xs) if xs else None


def run_delta(
    bundle: dict[str, Any],
    out: Path,
    argv: list[str],
    t0: float,
    plan: checks.Plan,
    names: dict[str, str],
) -> dict[str, Any]:
    """graft 차이 꼴 전 경로(§15.48): 파일 복사 · 샤드 흘려 쓰기(trained − base 를 init 에) · checkpoint.json → 종료 검사 → manifest."""
    from . import cli  # noqa: PLC0415
    from .runtime import peak_rss_mb, write_json  # noqa: PLC0415

    p = plan.params
    assert p is not None and p.trained is not None and p.base is not None
    assert plan.init_dir is not None
    tr_dir, b_dir = plan.control_dirs["trained"], plan.control_dirs["base"]
    test_knobs = knobs.measure()
    if test_knobs is None and ROLE in plan.hits:
        return {ROLE: plan.hits[ROLE].relative_to(out).as_posix(), "cached": {ROLE: True}}
    tr_meta = _json(tr_dir / "checkpoint.json")
    if (
        _break() == SHADOW_KNOB
    ):  # 그림자 — LoRA final 의 training 칸을 싣지 않음(산출은 전체 가중치 — method = full 로 읽힘)
        tr_meta = {k: v for k, v in tr_meta.items() if k != "training"}
    init_meta = _json(plan.init_dir / "checkpoint.json")
    w = M.ArtifactWriter(out, tool=TOOL, name=names[ROLE])
    for rel, src in carry_files(plan.init_dir, None).items():
        (w.path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, w.path / rel)  # 바이트 그대로(하드 링크 아님)
    if _break() == "carry":
        with open(w.path / "model" / "config.json", "ab") as fh:
            fh.write(b" ")
    t_merge = time.monotonic()
    st = merge_delta_shards(
        plan.init_dir / "model", tr_dir / "model", b_dir / "model", w.path / "model"
    )
    merge_s = time.monotonic() - t_merge
    write_json(
        w.path / "checkpoint.json",
        graft_meta_delta(
            init_meta,
            tr_meta,
            trained_cid=p.trained.content_id,
            base_cid=p.base.content_id,
            init_cid=p.init.content_id,
        ),
    )
    gi = plan.graft or {}
    nel = st["elements"]
    measures: dict[str, Any] = dict.fromkeys(
        checks.GRAFT_MEASURES
    )  # 학습 없음 — 학습 measure 는 모두 null
    measures["cpt.test_knobs"] = test_knobs
    measures["cpt.graft"] = {
        "mode": GRAFT_MODE_DELTA,
        "trained_from": p.trained.content_id,
        "base": p.base.content_id,
        "init": p.init.content_id,
        "tensors_merged": st["tensors_merged"],
        "tensors_copied": st["tensors_copied"],
        "tokenizer": gi.get("tokenizer"),
        "config": gi.get("config"),
        "delta": {
            # 대상 원소 가운데 W_trained = W_base(사전학습 산출의 bf16 저장에서 이미 사라진 갱신) 몫
            "zero_share": st["zero"] / nel if nel else None,
            # 대상 원소 가운데 Δ ≠ 0 인데 산출 = W_init(이식의 bf16 반올림에서 사라짐) 몫 — 분모도 대상 원소 전부(zero_share 와 같은 분모)
            "lost_share": st["lost"] / nel if nel else None,
            "kept": {"median": _med(st["kept"]), "min": min(st["kept"]) if st["kept"] else None},
            "norm_ratio": {
                "median": _med(st["norm_ratio"]),
                "max": max(st["norm_ratio"]) if st["norm_ratio"] else None,
            },
            # ‖Δ‖ > 0 인 대상 텐서 수 = kept·norm_ratio 를 모은 수(Δ = 0 텐서는 비율이 정의되지 않아 뺌 — §15.50 ④)
            "ratio_tensors": len(st["kept"]),
            **delta_breakdown(st["per_tensor"]),
        },
        "identity_mismatch": len(st["identity_mismatch"]),
        "seconds": round(merge_s, 1),
    }
    body = checks.resolved_body(p, ROLE, GRAFT_COMMAND)
    ignored = {
        k: v
        for k, v in p.model_dump(mode="json").items()
        if k in checks.CACHE_IGNORE and v is not None
    }
    measures["cpt.wall_seconds"] = round(time.monotonic() - t0, 3)
    measures["cpt.peak_rss_mb"] = peak_rss_mb()
    cli._write_common(w.path, body, measures, bundle, argv, out, ignored, GRAFT_COMMAND)
    probs = delta_postcheck(
        w.path,
        p,
        manifest_line=plan.init_m.get("tokenizer_line"),
        init_dir=plan.init_dir,
        trained_dir=tr_dir,
        base_dir=b_dir,
    )
    if probs:
        raise Fail("postcheck_failed", "; ".join(probs), item="postcheck")
    rights = rights_min(
        rights_of(plan.init_m), rights_of(_manifest(tr_dir)), rights_of(_manifest(b_dir))
    )
    final = cli._commit(w, role=ROLE, key=plan.keys[ROLE], body=body, plan=plan, rights=rights)
    if test_knobs is None:
        keyindex.record(out, plan.keys[ROLE], final)
    d = measures["cpt.graft"]["delta"]
    print(
        f"{TOOL}: 차이 이식 — 대상 텐서 {st['tensors_merged']} · 그대로 {st['tensors_copied']} · 샤드 {st['shards']} · "
        f"병합 {round(merge_s, 1)}초 · 차이 0 몫 {d['zero_share']} · 반올림 소실 몫 {d['lost_share']} · 보존 중앙값 {d['kept']['median']}"
    )
    return {ROLE: final.relative_to(out).as_posix(), "cached": {ROLE: False}}
