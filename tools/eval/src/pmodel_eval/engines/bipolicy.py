# SPDX-License-Identifier: Apache-2.0
"""배치 불변 계산 모드 정책 — 생성 엔진(vLLM·가짜)을 띄울 때 엔진의 배치 불변 모드를 반드시 켜야 하나(required), 모델 구조가
지원하지 않으면 끄고 기록하며 재나(best_effort)를 정한다(docs/tools/eval.md §39 · 조율자 처분 D2-0682 뒤 — Qwen3.5 Gated DeltaNet).

정책은 파라미터 `batch_invariant`(단계마다 레시피가 정함 — 기본 required)이고, 끄는 조건은 **엔진이 「이 구조는 배치 불변 모드를 지원하지 않음」이라고
말한 경우 하나뿐**이다(vLLM 0.28 `vllm/v1/attention/selector.py` 의 RuntimeError 글). 그 밖의 기동 실패(메모리 부족 등)는 정책과 무관하게
그대로 실패 — 다른 실패를 배치 불변을 끈 재기동으로 덮지 않는다.

표준 라이브러리만 쓴다(도구 본체·시험이 엔진 라이브러리 없이 import).
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any, Literal

Policy = Literal["required", "best_effort"]
POLICIES: tuple[str, ...] = ("required", "best_effort")
#: 엔진이 배치 불변 모드를 지원하지 않는 구조라고 말하는 글(vLLM 0.28 — 기록기 줄 머리가 붙어도 찾음). 뒤 이름 = 지원하지 않는 계산 경로(예: GDN_ATTN)
UNSUPPORTED_MARK = re.compile(r"batch_invariant mode is not supported for ([A-Za-z0-9_]+)")


class BatchInvariantUnsupportedError(RuntimeError):
    """엔진이 이 모델에서 배치 불변 계산 모드를 켤 수 없음 — detail = 엔진이 낸 글(또는 까닭)."""

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


def find_unsupported(text: str) -> str | None:
    """엔진 출력 글에서 「배치 불변 모드 미지원」 글을 찾아 그 문장(머리 기록기 글 뺌)을 돌려줌. 없으면 None."""
    m = UNSUPPORTED_MARK.search(text)
    if m is None:
        return None
    return "VLLM " + text[m.start() : m.end()] + "."


def start[T](launch: Callable[[bool], T], policy: str) -> tuple[T, dict[str, Any]]:
    """launch(배치 불변 켬?) 으로 엔진을 띄운다 → (엔진, 기록 {batch_invariant, policy, reason}).

    - 먼저 켜고 띄움. 엔진이 BatchInvariantUnsupportedError 를 내면: required → 그대로 올림(호출자가 오류 코드로 바꿈),
      best_effort → 끄고 한 번 더 띄우고 reason 에 엔진 글을 적음.
    - 그 밖의 예외는 정책과 무관하게 그대로 올림(다시 띄우지 않음).
    """
    if policy not in POLICIES:
        raise ValueError(f"batch_invariant 정책 {policy!r} 은 모름(받는 값 {list(POLICIES)})")
    try:
        eng = launch(True)
    except BatchInvariantUnsupportedError as e:
        if policy == "required":
            raise
        eng = launch(False)
        return eng, {"batch_invariant": False, "policy": policy, "reason": e.detail}
    return eng, {"batch_invariant": True, "policy": policy, "reason": None}
