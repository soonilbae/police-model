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

판 3(selfrw·selfgen — rewrite 는 쓰지 않음, rewrite 의 요청·글은 판 2 그대로):
- `render_ids([messages]) -> [[id]]`        채팅 틀 렌더(생각 끔·생성 머리) → 특수 토큰 추가 없이 인코딩 + 체크포인트 BOS 접두(이미 머리에 있으면
                                             붙이지 않음 — eval render-7 의 `ids` 와 같은 규칙, 시작 표지 한 번)
- `chat_lens([messages]) -> [int]`         대화 전체(생성 머리 없음)를 같은 규칙으로 인코딩한 토큰 수(학습 렌더 길이 — seq_over)
- `generate_ids([(id, ids)]) -> [Gen]`      토큰 id 프롬프트로 탐욕 1회(출력 상한 = 띄울 때 준 max_new · 채팅 틀 턴 끝이 eos 와 다르면 멈춤 토큰)
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Gen:
    text: str
    n_tokens: int
    truncated: bool  # 출력 상한에서 잘림(finish_reason = length)
    #: 판 3(selfrw·selfgen — generate_ids 만): 출력 토큰에서 채팅 틀의 생각 칸 표지(Gemma-4 <|channel>…<channel|> 같은 특수 토큰 짝)로
    #: 둘러싸인 구간의 글 목록(표지가 없으면 None — 글 안 <think> 표지는 도구가 text 에서 셈). text 는 그 구간을 뺀 글
    think: tuple[str, ...] | None = None
    #: 판 4 보강 4(srt-1 §34.3 ③ — R-srt): 마지막 생각 칸이 닫히지 않음(여는 표지 뒤 닫는 표지 없이 출력이 끝남 — 상한 잘림이 대부분).
    #: 생각 켬 갈래만 읽음. 기본 거짓이라 다른 명령의 줄 꼴·바이트 불변(참일 때만 생성 줄에 칸이 생김)
    think_unclosed: bool = False
