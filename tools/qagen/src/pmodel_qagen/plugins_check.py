# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(U·K·V)
"""문답 **검사 쪽** 플러그인 등록(엔진 설계 §E5·GE47) — check·breaker·record. 검증기 `qa-roundtrip-1` 은 `pluginreg` 가 검증기 사본의 표에서 받는다.

이 모듈은 요청 쪽 등록(`plugins_request`)을 import 하지 않는다. 구현은 검사 쪽 `qgchk` 에 있다(GE47 — 요청 쪽 `qgreq` 를 import 하지 않음).
검사 이름은 지금 검사 id 그대로(`qg.*`, 엔진 설계 GE1).
"""

from __future__ import annotations

from . import qgchk
from .pluginreg import REGISTRY as R

#: 검사가 읽는 파라미터(그 값이 바뀌면 checker_version 이 바뀜)
_READS = {
    "qg.fact_preserve": ["fact_checks", "boundary_terms"],
    "qg.bm25_retrieve": ["bm25_k"],
    "qg.no_new_entities": ["qa_rules"],
    "qg.span_in_source": ["qa_rules"],
}


for _name, _fn in qgchk.CHECKS.items():
    R.register("check", _name, version=1, reads_params=_READS.get(_name, []))(_fn)
R.register("breaker", "qg.break_candidate", version=1, reads_params=["boundary_terms"])(
    qgchk.break_plugin
)
R.register(
    "record",
    "qg.cpt_record",
    version=3,  # v3 — reads_params 에 purpose 추가(레코드 `purpose` 칸을 읽음 — `test_plugin_reads_params` 가 잡음)
    reads_params=["fact_checks", "boundary_terms", "qa_rules", "bm25_k", "scope", "purpose"],
)(qgchk.record_unit)
