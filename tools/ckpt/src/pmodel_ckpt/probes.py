# SPDX-License-Identifier: Apache-2.0
"""③ 순전파·④ 왕복의 확인 문장과 도구 상수(docs/tools/ckpt.md §13.3). torch 를 부르지 않는다.

확인 문장 = 한국어 일반 문장 셋 · 영어 둘 · 숫자 섞인 서술 하나. **원천 발췌·시험 문항 없음**(문장을 바꾸면 PROBES_VERSION 을 올림).
생산자(engines/hf.py)와 독립 재셈(engines/verify_hf.py)이 같은 상수를 읽는다 — 계산은 각자 따로 한다.
"""

from __future__ import annotations

import math

PROBES_VERSION = "fwd-1"
FORWARD_PROBES_V1: tuple[str, ...] = (
    "봄이 오면 강가의 나무들이 새싹을 틔우고 사람들은 천천히 산책을 나선다.",
    "도서관에서는 조용히 책을 읽고 필요한 자료는 사서에게 문의하면 안내를 받을 수 있다.",
    "하루 일과를 마치고 집에 돌아온 가족이 함께 저녁을 먹으며 이야기를 나누었다.",
    "The committee reviewed the proposal carefully and decided to postpone the final vote until next week.",
    "Water boils at a lower temperature on high mountains because the air pressure there is lower.",
    "2024년 3월 15일 오후 2시에 열린 회의에는 참석자 48명 가운데 36명이 찬성표를 던졌다.",
)
#: ③-a 참조 대조의 허용 오차(nats, 토큰별 로그 확률의 최대 절대 차). 가중치가 틀리면 차이는 nats 단위라 갈림 — 실측으로 고정(docs/tools/ckpt.md §13.3)
TOL_REF = 1e-3
#: 기준 손실 범위 — 토큰당 평균 음의 로그 확률 ÷ ln(어휘 행 수) 가 이보다 작아야 함(난수 적재는 균일 분포 근처이거나 그보다 나쁨)
NLL_RATIO_MAX = 0.8
#: 봉인 예외(D2-0675) — 지시 모델(등록부 kind = instruct)이 ③-a 원본 대조를 실제로 했고 통과했으면 기준 손실 범위를 판정에 쓰지 않고 기록만.
#: 지시 모델은 채팅 형식 밖 평범한 글에 손실이 높아 거짓 경보(Gemma-4-12B-it 1.510)이고, 난수 적재는 원본 대조가 잡음.
#: 판정을 실제로 바꾼 때(손실 비율 ≥ NLL_RATIO_MAX)만 checkpoint.json roundtrip 에 이 사유를 적음 — 범위 안 모델의 산출 바이트는 그대로
NLL_EXEMPT_KEY = "nll_ratio_not_gated"
NLL_EXEMPT_REASON = (
    "지시 모델·③-a 원본 대조 통과 — 기준 손실 범위는 판정에 쓰지 않고 기록만(D2-0675)"
)


def nll_exempt(kind: object, max_ref_diff: object, tol_ref: object) -> bool:
    """지시 모델이고 ③-a 원본 대조를 실제로 해(최대 차이·허용 오차가 수) 통과했나 — 생산자·재셈·관문이 같은 규칙을 읽음."""
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)  # noqa: E731
    return kind == "instruct" and num(max_ref_diff) and num(tol_ref) and max_ref_diff <= tol_ref  # type: ignore[operator]


#: 결정 조건 — CPU·fp32·use_deterministic_algorithms(True)·스레드 수 고정·문장마다 배치 1·채움 없음
FORWARD_THREADS = 8
#: 재셈이 기록 값과 같아야 하는 허용(같은 기계·같은 판에서는 비트까지 같음 — 다른 기계의 부동소수 차이만 받음)
RECOMPUTE_ABS = 1e-4


def ln_vocab(rows: int) -> float:
    return math.log(rows)
