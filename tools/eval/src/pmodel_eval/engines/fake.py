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


def _lp(prefix: list[int], tok: int) -> float:
    h = hashlib.sha256(json.dumps([*prefix, tok], separators=(",", ":")).encode()).digest()
    return -1.0 - 9.0 * int.from_bytes(h[:8], "big") / 2**64


class FakeScorer:
    determinism: dict[str, Any] = {"engine": "fake", "rule": FAKE_RULE, "ok": True}

    def logprobs(
        self, requests: Sequence[tuple[list[int], list[int]]]
    ) -> list[tuple[float, int, bool]]:
        out = []
        for p, c in requests:
            total, ctx = 0.0, list(p)
            for t in c:
                total += _lp(ctx, t)
                ctx.append(t)
            out.append((total, len(c), False))
        return out

    def peak_gpu_mb(self) -> None:
        return None
