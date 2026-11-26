# SPDX-License-Identifier: Apache-2.0
"""기출꼴 거짓 진술 **요청 쪽** 플러그인 등록(엔진 설계 §E5) — units·context·feedback·llm_tool. 검사 쪽 등록(`plugins_check`)을 import 하지 않는다.
`reads_params` 는 단위 하나의 요청 바이트를 바꾸는 칸만 적는다 — 닻 고르기 칸(anchor_quota·limit)은 단위 유무만 바꿔 적지 않음(엔진 판 2 교훈)."""

from __future__ import annotations

from . import egreq, plan
from .pluginreg import REGISTRY as R

R.register("units", "eg.units", version=2)(
    plan.plan_units
)  # 판 2: true_vet 켬이면 주제째 고름(eg-anchor-2)
R.register("context", "eg.context", version=2, reads_params=["true_vet"])(
    egreq.context_slots
)  # 판 2: 참 보기 판정 칸·<원문 점검>(계약 §17)
R.register("feedback", "eg.c1_feedback", version=1)(egreq.c1_feedback)
R.register("llm_tool", "verify_quote", version=1)(egreq.tool_verify_quote)
