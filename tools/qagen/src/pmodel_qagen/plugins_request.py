# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(U·K·V)
"""문답 **요청 쪽** 플러그인 등록(엔진 설계 §E5·GE47) — units·span·assign·context·feedback·llm_tool.

`qakit` 은 등록표를 import 하지 않는다(엔진 없는 도구에도 사본이 갈 수 있게 — GE16) — 이 모듈이 qakit 함수를 **감싸서** 올린다.
구현의 대부분이 `units.py` 한 모듈에 있어서(단계 2 에서 아직 요청 쪽·검사 쪽으로 가르지 못함) 요청 쪽·검사 쪽 닫힘 지문은 지금 사실상 같은 파일 집합을 센다 —
어느 쪽을 고쳐도 두 열쇠가 모두 바뀌는 보수적인 방향이다(엔진 설계 §E4.4 「보수 쪽으로 넉넉히」). 갈라내는 일은 남은 일(rephrase 는 갈랐음).
이름은 레코드·탈락 이유에 나오지 않는 새 이름(`qg.` 앞머리) — LLM 도구는 모델이 보는 이름 그대로.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from . import qakit as K
from . import units as U
from .pluginreg import REGISTRY as R


def span_slots(
    chunk: Any, *, forms: list[str], seed: int, max_items: int, pool: Any, **kw: Any
) -> Any:
    """`span` 플러그인 — 코드가 원문에서 정답 구간·오답·거짓 값을 고정한다(`qakit.assign_slots` 를 감쌈 — 정답은 모델이 아니라 코드가 정함)."""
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


def assign_axes(stratum: str, form: str) -> dict[str, str]:
    """`assign` 플러그인 — compose 틀의 `{축}` 값(갈래·꼴·꼴의 skill 폴더 이름 꼴). 꼴은 `span` 플러그인이 정해 둔 자리의 꼴이다."""
    return U.form_axes(stratum, form)


def _judge_tool(name: str) -> Any:
    def build(env: Any, su: Any) -> Any:
        return next(t for t in U.judge_tools(env, su, None) if t.name == name)

    build.__name__ = f"build_{name}"
    return build


def neighbors_context(rows: Any) -> Mapping[tuple[str, int], str]:
    """`context` 플러그인 — 같은 문서의 앞·뒤 조각 글 색인."""
    return U.neighbor_index(rows)


# 단위·자리 나누기는 **어느 자리가 있는지**만 정하고(forms·max_items_per_chunk·forms_per_span·min_chars·limit — 실행 쪽), 자리 하나의 요청 본문은 자리 id·조각 지문·assignment 가 정한다.
R.register("units", "qg.units", version=1, reads_params=["strata"])(U.plan_slots)
R.register(
    "span",
    "qg.span",
    version=1,
    reads_params=[
        "qa_rules",
        "boundary_terms",
    ],  # 오답 보기·거짓 값·정답 구간 규칙이 질문·보기 글에 닿음(seed 는 base_seed 칸)
)(span_slots)
R.register("assign", "qg.assign", version=1)(assign_axes)
R.register("context", "qg.neighbors", version=1)(neighbors_context)
R.register("context", "qg.law_names", version=1)(U.law_name_table)
R.register("feedback", "qg.feedback", version=1)(U.feedback_of)
R.register("llm_tool", "read_neighbor", version=1)(U.neighbor_tool)
R.register(
    "llm_tool",
    "check_question",
    version=1,
    reads_params=["fact_checks", "boundary_terms", "qa_rules"],
)(U.check_question_tool)
R.register("llm_tool", "law_full_name", version=1)(U.law_name_tool)
for _name in ("read_source", "verify_quote", "get_c1_results", "answer_span"):
    R.register("llm_tool", _name, version=1)(_judge_tool(_name))
