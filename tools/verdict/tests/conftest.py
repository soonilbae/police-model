# SPDX-License-Identifier: Apache-2.0
"""verdict 단위 시험 fixture — 재료는 verdict_fx.py·verdict_env.py(모듈 이름이 도구마다 달라야 함께 돌 때 겹치지 않음)."""

from __future__ import annotations

import pytest
from pmodel_verdict import oc as O
from verdict_env import Env


@pytest.fixture
def small_oc(monkeypatch):
    """작동특성 하한·격자를 시험용으로 줄임(제품 상수는 그대로 — 이 fixture 가 모듈 전역을 일시로 바꿈)."""
    monkeypatch.setattr(O, "REPS_NULL_MIN", 3000)
    monkeypatch.setattr(O, "REPS_OTHER_MIN", 1000)
    monkeypatch.setattr(O, "REAL_REPS", 4)
    monkeypatch.setattr(O, "GRID", {k: v[:1] for k, v in O.GRID.items()})


@pytest.fixture
def env(tmp_path, small_oc) -> Env:
    return Env(tmp_path)
