# SPDX-License-Identifier: Apache-2.0
"""생성 엔진 둘 — `vllm`(실엔진, 판 고정 모델을 로컬 GPU 에서 오프라인) · `fake`(결정적 가짜 — 시험·배선 점검, 산출 engine.name = "fake").

엔진 규약(둘이 같은 함수를 가짐):
- `render(messages) -> str`               채팅 틀 렌더(생각 끔 — 등록부 선언의 끄는 법), 생성 머리까지
- `generate([(id, prompt)]) -> [Gen]`     탐욕 1회, 출력 상한 RW_MAX_NEW_V1 — 결과 순서 = 입력 순서
- `count_tokens(text) -> int` · `count_many([text]) -> [int]`
- `count_prompts([rendered]) -> [int]`     렌더한 프롬프트의 토큰 수(엔진이 글 프롬프트를 토큰으로 바꾸는 방식 그대로 — 특수 토큰 기본값)
- `max_model_len() -> int`                 엔진의 문맥 상한(프롬프트 + 출력) — 규칙 rw-ctx-1(prompt_too_long)의 기준
- `nll([(prompt, completion)]) -> [float]`  completion 토큰의 평균 음의 로그 우도(분포 격차 — 보고만)
- `info() -> {name, version, batch, max_new_tokens, batch_invariant}` · `versions() -> {패키지: 판}`(derivation_key 재료)
- `close()`
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Gen:
    text: str
    n_tokens: int
    truncated: bool  # 출력 상한에서 잘림(finish_reason = length)
