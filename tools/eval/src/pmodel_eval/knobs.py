# SPDX-License-Identifier: Apache-2.0
"""시험 손잡이 — 음성 대조·시험 전용 env 를 읽는 **한 자리**(docs/design/vertical-slice.md §A6 「시험 손잡이」, D2-0189 ⑬).

켜진 실행은 measure `eval.test_knobs = {env 이름: 값}`(꺼져 있으면 null)를 남기고, spine 이 그 산출물의 승격·하류 해석을 거부(S6).
캐시 포인터에도 올리지 않는다(정상 실행이 시험 산출물을 재사용하지 않게).
"""

from __future__ import annotations

import os

BREAK_ENV = "PMODEL_EVAL_BREAK"
ENGINE_ENV = "PMODEL_EVAL_ENGINE"
FAKE_GEN_ENV = "PMODEL_EVAL_FAKE_GEN"  # 가짜 생성 엔진 행동(engines/fakegen.py — 위치 쏠림·답 줄 없음 등 음성 대조)
FAKE_ADAPTER_ENV = "PMODEL_EVAL_FAKE_ADAPTER"  # 가짜 엔진의 비병합 어댑터 행동(engines/fake.py FAKE_ADAPTER_MODES — 음성 대조, eval.md §42)
NAMES = (BREAK_ENV, ENGINE_ENV, FAKE_GEN_ENV, FAKE_ADAPTER_ENV)


def read() -> dict[str, str]:
    """켜진 시험 손잡이 {env 이름: 값} — 빈 값은 꺼진 것."""
    return {k: os.environ[k] for k in NAMES if os.environ.get(k)}


def brk() -> str:
    """`PMODEL_EVAL_BREAK` = skip_access(봉인 확인 건너뜀) | nondeterministic(결정 조건 끔 + 시각 파일) | ''."""
    return read().get(BREAK_ENV, "")


def fake_engine() -> bool:
    """`PMODEL_EVAL_ENGINE=fake` — CPU 가짜 엔진(engines/fake.py, EV-02)."""
    return read().get(ENGINE_ENV) == "fake"


def measure() -> dict[str, str] | None:
    return read() or None
