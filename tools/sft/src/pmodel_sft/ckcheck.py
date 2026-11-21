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
