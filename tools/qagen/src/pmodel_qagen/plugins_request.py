# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(U·K·V)
"""문답 **요청 쪽** 플러그인 등록(엔진 설계 §E5·GE47) — units·span·assign·context·feedback·llm_tool.

`qakit` 은 등록표를 import 하지 않는다(엔진 없는 도구에도 사본이 갈 수 있게 — GE16) — 이 모듈이 qakit 함수를 **감싸서** 올린다.
구현은 요청 쪽 `qgreq`·공용 타입 `qgtypes` 에 있고(GE47 — 한 모듈이던 `units.py` 를 가름) 이 모듈은 검사 쪽 등록(`plugins_check`)을 가리키지 않는다.
이름은 레코드·탈락 이유에 나오지 않는 새 이름(`qg.` 앞머리) — LLM 도구는 모델이 보는 이름 그대로.
"""

from __future__ import annotations

from typing import Any

from . import qakit as K
from . import qgreq, qgtypes
from .pluginreg import REGISTRY as R


def span_slots(
    ctx: Any, chunk: Any, *, forms: list[str], seed: int, max_items: int, pool: Any, **kw: Any
) -> Any:
    """`span` 플러그인 — 첫 인자는 엔진 꼴 `PluginCtx`(엔진 설계 §E5.1 〔판 3〕, 이 함수는 파라미터를 안 읽음). 코드가 원문에서 정답 구간·오답·거짓 값을 고정한다(`qakit.assign_slots` 를 감쌈 — 정답은 모델이 아니라 코드가 정함)."""
    return K.assign_slots(
        chunk.id,
        chunk.doc_id,
        chunk.text,
        stratum=chunk.stratum or "",
        forms=forms,
        seed=seed,
        max_items=max_items,
        pool=pool,
        **kw,
    )


# 단위·자리 나누기는 **어느 자리가 있는지**만 정하고(forms·max_items_per_chunk·forms_per_span·min_chars·limit — 실행 쪽), 자리 하나의 요청 본문은 자리 id·조각 지문·assignment 가 정한다.
R.register("units", "qg.units", version=1, reads_params=["strata"])(qgtypes.plan_slots_plugin)
R.register(
    "span",
    "qg.span",
    version=1,
    reads_params=[
        "qa_rules",
        "boundary_terms",
    ],  # 오답 보기·거짓 값·정답 구간 규칙이 질문·보기 글에 닿음(seed 는 base_seed 칸)
)(span_slots)
R.register("assign", "qg.assign", version=1)(qgreq.assign_axes)
R.register(
    "context",
    "qg.slots",
    version=1,
    reads_params=["qa_rules", "boundary_terms"],
)(qgreq.context_slots)
R.register("feedback", "qg.feedback", version=1)(qgreq.c1_feedback)
R.register("llm_tool", "read_neighbor", version=1)(qgreq.tool_read_neighbor)
R.register(
    "llm_tool",
    "check_question",
    version=1,
    reads_params=["fact_checks", "boundary_terms", "qa_rules"],
)(qgreq.tool_check_question)
R.register("llm_tool", "law_full_name", version=1)(qgreq.tool_law_full_name)
R.register("llm_tool", "read_source", version=1)(qgreq.tool_read_source)
R.register("llm_tool", "verify_quote", version=1)(qgreq.tool_verify_quote)
R.register("llm_tool", "get_c1_results", version=1)(qgreq.tool_get_c1_results)
R.register("llm_tool", "answer_span", version=1)(qgreq.tool_answer_span)
