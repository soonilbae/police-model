# SPDX-License-Identifier: Apache-2.0
"""가짜 엔진 `fake` — 시험 손잡이 `PMODEL_EVAL_ENGINE=fake` 로만 고른다(EV-02, D2-0189 ⑬). torch 없이 CPU 에서 돈다.

이어쓰기 토큰마다 로그 확률 = −1 − 9 × u, u = sha256(canonical(앞 토큰 id 전부 + [그 토큰]))의 앞 8바이트 ÷ 2⁶⁴ —
모델이 아니라 토큰 id 에서 결정적으로 만든 값이다. 그 산출물은 `eval.test_knobs` 가 붙어 승격·하류 해석이 거부된다(S6).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from typing import Any

FAKE_RULE = "fake-sha256-1"
#: 가짜 어댑터 행동 손잡이(시험 전용 — knobs.FAKE_ADAPTER_ENV): "" 정상 · ignore_scale(배율을 무시 — 음성 대조가 못 잡아야 하는 결함) ·
#: drop_module(모듈 하나를 빠뜨림) · drift(비병합 생성의 첫 토큰이 병합과 갈림) · nondet(비병합 생성을 다시 띄우면 달라짐)
FAKE_ADAPTER_MODES = ("", "ignore_scale", "drop_module", "drift", "nondet")
#: 가짜 어댑터 증분의 크기(nats) — 토큰마다 [−D, D] 안의 해시 값 × 배율
FAKE_LORA_DELTA = 3.0


def _lp(prefix: list[int], tok: int) -> float:
    h = hashlib.sha256(json.dumps([*prefix, tok], separators=(",", ":")).encode()).digest()
    return -1.0 - 9.0 * int.from_bytes(h[:8], "big") / 2**64


def _delta(prefix: list[int], tok: int) -> float:
    h = hashlib.sha256(json.dumps(["lora", *prefix, tok], separators=(",", ":")).encode()).digest()
    return FAKE_LORA_DELTA * (2.0 * int.from_bytes(h[:8], "big") / 2**64 - 1.0)


def fake_adapter_mode() -> str:
    from .. import knobs  # noqa: PLC0415

    v = knobs.read().get(knobs.FAKE_ADAPTER_ENV, "")
    if v not in FAKE_ADAPTER_MODES:
        raise ValueError(f"{knobs.FAKE_ADAPTER_ENV} = {v!r} — 받는 값 {FAKE_ADAPTER_MODES}")
    return v


def fake_lora_strength(scale: float) -> float:
    """가짜 비병합의 증분 세기 — 배율 α 그대로(손잡이 ignore_scale 이면 늘 1 — 배율 배선 결함 흉내)."""
    return 1.0 if fake_adapter_mode() == "ignore_scale" else float(scale)


def fake_modules(n: int) -> int:
    """가짜 엔진이 붙였다고 보고하는 모듈 수 — 손잡이 drop_module 이면 하나 모자람."""
    return n - 1 if fake_adapter_mode() == "drop_module" else n


class FakeScorer:
    """lora = None 이면 기반(이 판 전과 같은 값). lora = s 이면 토큰마다 로그 확률에 s × _delta 를 더함 —
    가짜 「병합본」은 lora = 1, 가짜 비병합은 lora = α(adaptercheck 시험 — 같은 모델의 두 경로가 같은 값을 내는 흉내)."""

    determinism: dict[str, Any] = {"engine": "fake", "rule": FAKE_RULE, "ok": True}

    def __init__(self, lora: float | None = None) -> None:
        self.lora = lora

    def logprobs(
        self, requests: Sequence[tuple[list[int], list[int]]]
    ) -> list[tuple[float, int, bool]]:
        out = []
        for p, c in requests:
            total, ctx = 0.0, list(p)
            for t in c:
                total += _lp(ctx, t)
                if self.lora is not None:
                    total += self.lora * _delta(ctx, t)
                ctx.append(t)
            out.append((total, len(c), False))
        return out

    def peak_gpu_mb(self) -> None:
        return None
