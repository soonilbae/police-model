# SPDX-License-Identifier: Apache-2.0
"""다르게쓰기 **검사 쪽** 플러그인 등록(엔진 설계 §E5·GE47) — check·select·breaker·record.

구현은 `rpchk`(검사 쪽 모듈)에 있고 여기서는 이름만 올린다. 이 모듈은 요청 쪽(`rpreq`·`plugins_request`)을 import 하지 않는다 — 그래서 요청 쪽만 고친 것은 검사 쪽 닫힘 지문(`checker_version`)을 바꾸지 않는다.
검사 이름은 지금 검사 id 그대로(`rp.*`, 엔진 설계 GE1).
"""

from __future__ import annotations

from . import rpchk
from .pluginreg import REGISTRY as R

#: 검사가 읽는 파라미터(그 값이 바뀌면 checker_version 이 바뀜)
_READS = {
    "rp.numbers": ["boundary_terms"],
    "rp.fluency": ["speech_levels"],
    "rp.hedges": ["boundary_terms"],
    "rp.diversity": ["diversity_floor", "jaccard_max", "diversity_mode", "boundary_terms"],
}
for _name, _fn in rpchk.CHECKS.items():
    R.register("check", _name, version=1, reads_params=_READS.get(_name, []))(_fn)
R.register("select", "rp.most_diverse", version=1, reads_params=["diversity_floor", "jaccard_max"])(
    rpchk.select_keys
)
R.register("breaker", "rp.break_fact", version=1, reads_params=["boundary_terms"])(rpchk.break_fact)
R.register(
    "record",
    "rp.cpt_piece",
    version=2,
    reads_params=[
        "boundary_terms",
        "diversity_floor",
        "jaccard_max",
        "diversity_mode",
        "fact_checks",
        "speech_levels",
        "scope",
    ],
)(rpchk.record_unit)
