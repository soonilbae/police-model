# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(FC·C)
"""SFT 문답 **요청 쪽** 플러그인 등록(엔진 설계 §E5) — units·span·assign·context·feedback·llm_tool. 검사 쪽 등록(`plugins_check`)을 import 하지 않는다.

`reads_params` 는 자리 하나의 요청 바이트를 바꾸는 칸만 적는다(엔진 판 2 교훈 — 단위 나누기 플러그인에 「어느 자리가 있나」 칸(forms·min_chars·limit·police_ministries·max_items_per_chunk·explanatory_max_share)을 적으면
그 실행 쪽 칸이 unit_key 를 흔든다). 자리 계획이 읽는 실행 쪽 칸은 자리 목록만 바꾼다(엔진 §E5.1 면제 ② — 자리 id·조각 지문·assignment 가 요청을 정함).
"""

from __future__ import annotations

from typing import Any

from . import core as C
from . import sgreq, sgtypes
from .pluginreg import REGISTRY as R


def span_cores(ctx: Any, chunk: sgtypes.Chunk, form: str) -> list[C.Core]:
    """`span` 플러그인 `sg.core` — 꼴별 핵심을 코드가 조각에서 고정(계약 §5.1). 못 찾으면 빈 목록(그 꼴 자리 없음 — 재배정 없음)."""
    from ._vendor.pmodel_gen import factcheck as FC  # noqa: PLC0415, N812

    terms = tuple(ctx.params.boundary_terms or FC.DEFAULT_BOUNDARY_TERMS)
    return C.find_cores(
        form, chunk.text, law_name=chunk.law_name, regulation=chunk.regulation, terms=terms
    )


def plan_units(ctx: Any, chunks: Any, held: set[str], span: Any = None) -> sgtypes.Plan:
    """`units` 플러그인 `sg.units` — 조각 → (조각, 꼴, 핵심 구간) 자리(계약 §7 첫 행). 첫 인자는 엔진 꼴 `PluginCtx.for_build(params)`."""
    fn = span or (lambda c, f: span_cores(ctx, c, f))
    return sgtypes.plan_slots(ctx.params, chunks, held, span=fn)


R.register("units", "sg.units", version=1, reads_params=["strata"])(plan_units)
R.register("span", "sg.core", version=1, reads_params=["boundary_terms"])(span_cores)
R.register("assign", "sg.assign", version=1)(sgreq.assign_axes)
R.register("context", "sg.context", version=1, reads_params=["boundary_terms"])(sgreq.context_slots)
R.register("feedback", "sg.c1_feedback", version=1)(sgreq.c1_feedback)
R.register("feedback", "sg.c2_feedback", version=1)(sgreq.c2_feedback)
R.register("llm_tool", "read_source", version=1)(sgreq.tool_read_source)
R.register("llm_tool", "verify_quote", version=1)(sgreq.tool_verify_quote)
R.register("llm_tool", "get_c1_results", version=1)(sgreq.tool_get_c1_results)
