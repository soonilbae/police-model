# SPDX-License-Identifier: Apache-2.0
"""다르게쓰기 **요청 쪽** 플러그인 등록(엔진 설계 §E5·GE47) — units·assign·context·feedback·llm_tool.

구현은 `rpreq` 에 있고 여기서는 이름만 올린다(함수 자체를 등록하므로 import 닫힘 지문은 `rpreq` 에서 시작함). 이 모듈은 검사 쪽(`plugins_check`)을 가리키지 않는다.
이름은 레코드·탈락 이유에 나오지 않는 새 이름(`rp.` 앞머리) — LLM 도구는 모델이 보는 이름 그대로.
"""

from __future__ import annotations

from . import rpreq
from .pluginreg import REGISTRY as R

# 단위 나누기는 **어느 단위가 있는지**(min_chars·limit — 실행 쪽)와 갈래 표(strata — 요청 쪽: 갈래가 skill 을 가름)만 정한다.
R.register("units", "rp.units", version=1, reads_params=["strata"])(rpreq.units_from)
R.register(
    "assign",
    "rp.assign",
    version=1,
    reads_params=["styles", "styles_by_stratum", "audiences", "law_variant_kinds", "seed"],
)(rpreq.assign_axes)
R.register(
    "context",
    "rp.preserve_list",
    version=1,
    reads_params=["boundary_terms", "speech_levels", "fact_checks"],
)(rpreq.context_slots)
R.register("context", "rp.neighbors", version=1)(rpreq.neighbors_context)
R.register("context", "rp.law_names", version=1)(rpreq.law_names_context)
R.register(
    "feedback", "rp.c1_feedback", version=1, reads_params=["boundary_terms", "speech_levels"]
)(rpreq.c1_feedback)
R.register("feedback", "rp.c2_feedback", version=1)(rpreq.c2_feedback)
R.register("llm_tool", "read_neighbor", version=1)(rpreq.tool_read_neighbor)
R.register(
    "llm_tool",
    "check_draft",
    version=1,
    reads_params=["boundary_terms", "speech_levels", "fact_checks"],
)(rpreq.tool_check_draft)
R.register("llm_tool", "law_full_name", version=1)(rpreq.tool_law_full_name)
R.register("llm_tool", "read_source", version=1)(rpreq.tool_read_source)
R.register("llm_tool", "verify_quote", version=1)(rpreq.tool_verify_quote)
