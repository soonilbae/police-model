# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭(M·A·S·TL·BX·SC·TS)·계약 오류 이름(Fail)
"""체크포인트 경계 검사 — types checkpoint_hf·checkpoint_native 의 checks ∪ requires(생산자 ckpt 와 같은 규칙의 사본).

소비자 precheck(init.shape)와 sft 의 생산자 postcheck 가 같이 쓴다(cpt ckcheck.py 사본 — 엔진 import 자리만 공용 엔진 사본으로). 가중치 이름·모양 대조만 엔진(meta 장치)을 쓴다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import tokline as TL
from .runtime import safetensors_header

CHECKPOINT_FILES = ("model/config.json", "tokenizer-audit.json", "checkpoint.json")
CHECKPOINT_KEYS = (
    "format",
    "arch",
    "model_family",
    "params",
    "dtype",
    "init",
    "tokenizer_line",
    "step",
    "tokens_seen",
)
INIT_MODES = ("random", "pretrained", "continued")


def _read_json(p: Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8"))


def checkpoint_problems(art: Path, *, manifest_line: str | None, native: bool = False) -> list[str]:
    """types checkpoint_hf(·checkpoint_native) checks ∪ requires — 생산자 postcheck 와 소비자 precheck 가 같이 쓴다."""
    probs: list[str] = []
    for rel in CHECKPOINT_FILES:
        if not (art / rel).is_file():
            probs.append(f"checkpoint.files_present: {rel} 없음")
    weights = sorted((art / "model").glob("*.safetensors"))
    if not weights:
        probs.append("checkpoint.files_present: model/*.safetensors 없음")
    tok = art / "tokenizer"
    if not all((tok / n).is_file() for n in TL.REQUIRED_FILES):
        probs.append(
            "checkpoint.files_present: tokenizer/ 의 필수 파일(tokenizer.json·tokenizer_config.json) 없음"
        )
    if probs:
        return probs
    try:
        from ._vendor.pmodel_train import determinism as DT  # noqa: PLC0415, N812 — 엔진 조각(함수 안 import 규약)

        want = DT.expected_shapes(art / "model")
        got: dict[str, list[int]] = {}
        for w in weights:
            got.update(
                {k: v["shape"] for k, v in safetensors_header(w).items() if k != "__metadata__"}
            )
        if set(want) != set(got):
            probs.append(
                f"checkpoint.files_present: 가중치 이름이 config 와 다름 — 빠짐 {sorted(set(want) - set(got))[:3]}, "
                f"남음 {sorted(set(got) - set(want))[:3]}"
            )
        bad = [k for k in sorted(set(want) & set(got)) if want[k] != got[k]]
        if bad:
            probs.append(f"checkpoint.files_present: 모양이 config 와 다른 가중치 {bad[:3]}")
    except ImportError as e:
        probs.append(
            f"checkpoint.files_present: 엔진이 없어 가중치 이름·모양을 대조하지 못함 — {e}"
        )
    try:
        meta = _read_json(art / "checkpoint.json")
    except (OSError, ValueError) as e:
        return [*probs, f"checkpoint.meta_shape: checkpoint.json 을 읽지 못함 — {e}"]
    missing = [k for k in CHECKPOINT_KEYS if k not in meta]
    if missing:
        probs.append(f"checkpoint.meta_shape: 키 없음 {missing}")
    if meta.get("format") != "hf":
        probs.append(f"checkpoint.meta_shape: format = {meta.get('format')!r} (판 1 은 hf)")
    init = meta.get("init")
    if not (isinstance(init, dict) and init.get("mode") in INIT_MODES):
        probs.append(f"checkpoint.meta_shape: init.mode 가 {INIT_MODES} 가 아님: {init!r}")
    for k in ("step", "tokens_seen", "params"):
        v = meta.get(k)
        if not (isinstance(v, int) and not isinstance(v, bool) and v >= 0):
            probs.append(f"checkpoint.meta_shape: {k} 가 0 이상 정수가 아님: {v!r}")
    # checkpoint.tokenizer_line_matches
    try:
        audit_line = _read_json(art / "tokenizer-audit.json").get("line")
    except (OSError, ValueError):
        audit_line = None
    lines = {
        "checkpoint.json": meta.get("tokenizer_line"),
        "tokenizer-audit.json": audit_line,
        "manifest": manifest_line,
    }
    if len(set(lines.values())) != 1 or None in lines.values():
        probs.append(f"checkpoint.tokenizer_line_matches: 세 값이 같지 않음 {lines}")
    return probs


# ───────────── 〔T3-S — sft.md §42.28 · types.toml lora_adapter〕 병합하지 않은 어댑터 산출의 타입 검사 ─────────────
ADAPTER_FILES = (
    "adapter/adapter_config.json",
    "adapter/adapter_model.safetensors",
    "model/config.json",
    "tokenizer-audit.json",
    "checkpoint.json",
)
ADAPTER_KEYS = (
    "format",
    "arch",
    "model_family",
    "init",
    "tokenizer_line",
    "step",
    "tokens_seen",
    "training",
)
ADAPTER_FORMAT = "peft_lora"
_CID_PREFIX = "merkle:sha256:"


def _is_cid(v: Any) -> bool:
    return (
        isinstance(v, str)
        and v.startswith(_CID_PREFIX)
        and len(v) == len(_CID_PREFIX) + 64
        and all(c in "0123456789abcdef" for c in v[len(_CID_PREFIX) :])
    )


def adapter_problems(art: Path, *, manifest_line: str | None) -> list[str]:
    """types lora_adapter 의 checks(adapter.files_present · adapter.meta_shape) + requires 가운데 checkpoint.tokenizer_line_matches(checkpoint_hf 와 같은 규칙).
    eos_preserved·lora_adapter_shape 는 기반 가중치·생성 설정이 필요해 부르는 쪽(checks.adapter_*_problems)이 셈."""
    from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415, N812

    probs: list[str] = []
    for rel in ADAPTER_FILES:
        if not (art / rel).is_file():
            probs.append(f"adapter.files_present: {rel} 없음")
    tok = art / "tokenizer"
    if not all((tok / n).is_file() for n in TL.REQUIRED_FILES):
        probs.append(
            "adapter.files_present: tokenizer/ 의 필수 파일(tokenizer.json·tokenizer_config.json) 없음"
        )
    heavy = sorted(p.name for p in (art / "model").glob("*.safetensors"))
    if heavy:
        probs.append(
            f"adapter.files_present: model/ 에 가중치 {heavy[:3]} 가 있음(어댑터 산출은 몸통을 싣지 않음)"
        )
    if probs:
        return probs
    wf = art / "adapter" / LR.ADAPTER_WEIGHTS
    try:
        keys = sorted(k for k in safetensors_header(wf) if k != "__metadata__")
    except (OSError, ValueError) as e:
        return [f"adapter.files_present: adapter/{LR.ADAPTER_WEIGHTS} 머리를 읽지 못함 — {e}"]
    bad = [
        k
        for k in keys
        if not (k.startswith(LR.PEFT_PREFIX) and k.endswith((LR.A_SUFFIX, LR.B_SUFFIX)))
    ]
    mods_a = {k[: -len(LR.A_SUFFIX)] for k in keys if k.endswith(LR.A_SUFFIX)}
    mods_b = {k[: -len(LR.B_SUFFIX)] for k in keys if k.endswith(LR.B_SUFFIX)}
    if not keys:
        probs.append(f"adapter.files_present: adapter/{LR.ADAPTER_WEIGHTS} 에 텐서가 없음")
    if bad:
        probs.append(
            f"adapter.files_present: PEFT 접두({LR.PEFT_PREFIX}) + lora_A|lora_B 꼴이 아닌 열쇠 {bad[:3]}"
        )
    if mods_a != mods_b:
        probs.append(f"adapter.files_present: A·B 짝이 맞지 않는 층 {sorted(mods_a ^ mods_b)[:3]}")
    # adapter.meta_shape
    try:
        meta = _read_json(art / "checkpoint.json")
        cfg = _read_json(art / "adapter" / LR.ADAPTER_CONFIG)
    except (OSError, ValueError) as e:
        return [
            *probs,
            f"adapter.meta_shape: checkpoint.json·adapter_config.json 을 읽지 못함 — {e}",
        ]
    if not isinstance(meta, dict) or not isinstance(cfg, dict):
        return [
            *probs,
            "adapter.meta_shape: checkpoint.json·adapter_config.json 이 JSON 객체가 아님",
        ]
    missing = [k for k in ADAPTER_KEYS if k not in meta]
    if missing:
        probs.append(f"adapter.meta_shape: 키 없음 {missing}")
    if meta.get("format") != ADAPTER_FORMAT:
        probs.append(
            f"adapter.meta_shape: format = {meta.get('format')!r} (어댑터 산출은 {ADAPTER_FORMAT})"
        )
    init = meta.get("init")
    base = init.get("from_content_id") if isinstance(init, dict) else None
    if not (isinstance(init, dict) and init.get("mode") == "continued" and _is_cid(base)):
        probs.append(
            f"adapter.meta_shape: init 이 {{mode: continued, from_content_id: <content_id>}} 꼴이 아님: {init!r}"
        )
    for k in ("step", "tokens_seen"):
        v = meta.get(k)
        if not (isinstance(v, int) and not isinstance(v, bool) and v >= 0):
            probs.append(f"adapter.meta_shape: {k} 가 0 이상 정수가 아님: {v!r}")
    tr = meta.get("training")
    lo = tr.get("lora") if isinstance(tr, dict) else None
    if not (isinstance(tr, dict) and tr.get("method") == "lora" and isinstance(lo, dict)):
        probs.append(
            f"adapter.meta_shape: training.method 가 lora 가 아니거나 training.lora 가 없음: {str(tr)[:200]}"
        )
    else:
        sha = LR.file_sha256(wf)
        if tr.get("adapter_sha256") != sha:
            probs.append(
                f"adapter.meta_shape: training.adapter_sha256 {tr.get('adapter_sha256')} ≠ adapter_model.safetensors 의 sha256 {sha}"
            )
        if cfg.get("r") != lo.get("r") or cfg.get("lora_alpha") != lo.get("alpha"):
            probs.append(
                f"adapter.meta_shape: adapter_config.json r·lora_alpha({cfg.get('r')}·{cfg.get('lora_alpha')}) ≠ training.lora({lo.get('r')}·{lo.get('alpha')})"
            )
    if cfg.get("base_model_name_or_path") != base:
        probs.append(
            f"adapter.meta_shape: adapter_config.json base_model_name_or_path {cfg.get('base_model_name_or_path')!r} ≠ init.from_content_id {base!r}"
        )
    if (
        cfg.get("peft_type") != "LORA"
        or cfg.get("use_dora") is not False
        or cfg.get("use_rslora") is not False
    ):
        probs.append(
            f"adapter.meta_shape: adapter_config.json peft_type·use_dora·use_rslora = {cfg.get('peft_type')!r}·{cfg.get('use_dora')!r}·"
            f"{cfg.get('use_rslora')!r}(LORA · false · false 여야 함)"
        )
    # checkpoint.tokenizer_line_matches(checkpoint_hf 와 같은 규칙)
    try:
        audit_line = _read_json(art / "tokenizer-audit.json").get("line")
    except (OSError, ValueError, AttributeError):
        audit_line = None
    lines = {
        "checkpoint.json": meta.get("tokenizer_line"),
        "tokenizer-audit.json": audit_line,
        "manifest": manifest_line,
    }
    if len(set(lines.values())) != 1 or None in lines.values():
        probs.append(f"checkpoint.tokenizer_line_matches: 세 값이 같지 않음 {lines}")
    return probs
