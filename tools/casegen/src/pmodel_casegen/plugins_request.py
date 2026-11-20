# SPDX-License-Identifier: Apache-2.0
"""판례 사안 적용 **요청 쪽** 플러그인 등록(엔진 설계 §E5) — units·span·assign·context·feedback·llm_tool. 검사 쪽 등록(`plugins_check`)을 import 하지 않는다.
`reads_params` 는 자리 하나의 요청 바이트를 바꾸는 칸만 적는다(엔진 판 2 교훈 — 자리 유무만 바꾸는 칸은 적지 않음: min_facts_chars·forms·questions_per_case·
offense_table_review·limit). 꼴 배정·가상화·코드 정답은 자리 assignment 글에 들어 단위 열쇠를 정한다(엔진 §E5.1 면제 ②).
"""

from __future__ import annotations

from . import cgreq, plan
from .pluginreg import REGISTRY as R

R.register("units", "cg.units", version=1)(plan.plan_units)
R.register("span", "cg.skeleton", version=1)(plan.skeleton_of)
R.register("assign", "cg.assign", version=1)(cgreq.assign_axes)
R.register("context", "cg.context", version=1, reads_params=["record_evidence_min"])(
    cgreq.context_slots
)
R.register("feedback", "cg.c1_feedback", version=1)(cgreq.c1_feedback)
R.register("feedback", "cg.c2_feedback", version=1)(cgreq.c2_feedback)
R.register("llm_tool", "read_source", version=1)(cgreq.tool_read_source)
R.register("llm_tool", "verify_quote", version=1)(cgreq.tool_verify_quote)
R.register("llm_tool", "get_c1_results", version=1)(cgreq.tool_get_c1_results)
