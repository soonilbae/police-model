# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(U·K·V)
"""문답 **검사 쪽** 플러그인 등록(엔진 설계 §E5·GE47) — check·breaker·record. 검증기 `qa-roundtrip-1` 은 `pluginreg` 가 검증기 사본의 표에서 받는다.

이 모듈은 요청 쪽 등록(`plugins_request`)을 import 하지 않는다. 구현은 `units.py`(요청 쪽과 같은 모듈 — 갈라내기는 남은 일)에 있다.
검사 이름은 지금 검사 id 그대로(`qg.*`, 엔진 설계 GE1).
"""

from __future__ import annotations

from typing import Any

from . import units as U
from .pluginreg import REGISTRY as R

#: 검사가 읽는 파라미터(그 값이 바뀌면 checker_version 이 바뀜)
_READS = {
    "qg.fact_preserve": ["fact_checks", "boundary_terms"],
    "qg.bm25_retrieve": ["bm25_k"],
    "qg.no_new_entities": ["qa_rules"],
    "qg.span_in_source": ["qa_rules"],
}


def check_by_name(name: str) -> Any:
    """검사 하나를 이름으로 — `text_checks`(결정 검사 묶음)가 낸 검사 표에서 그 이름 것을 골라 돌려준다(없으면 None = 재지 못함)."""

    def fn(env: Any, su: Any, text: str) -> Any:
        checks, failed, _info = U.text_checks(env.ctx, su, text)
        return {
            "check": name,
            "status": checks.get(name),
            "failed": [f for f in failed if f["check"] == name],
        }

    fn.__name__ = "check_" + name.replace("qg.", "")
    return fn


for _name in U.QG_IDS:
    R.register("check", _name, version=1, reads_params=_READS.get(_name, []))(check_by_name(_name))
R.register("breaker", "qg.break_candidate", version=1)(U.break_candidate)
R.register("record", "qg.cpt_record", version=1)(U.build_cpt_record)
