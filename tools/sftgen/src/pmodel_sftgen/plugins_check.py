# SPDX-License-Identifier: Apache-2.0
"""SFT 문답 **검사 쪽** 플러그인 등록(엔진 설계 §E5) — check·breaker·record. 요청 쪽 등록(`plugins_request`)을 import 하지 않는다.
검사 이름은 계약 §8 의 id 그대로(`sg.*`). run 끝 중복 제거(`sg.dedup`)는 등록표가 아니라 도구 훅(`GenTool.after_run`)이다.
"""

from __future__ import annotations

from . import sgchk
from .pluginreg import REGISTRY as R

#: 검사가 읽는 파라미터(그 값이 바뀌면 checker_version 이 바뀜)
_READS = {
    "sg.no_context_reference": ["qa_rules"],
    "sg.key_named": ["qa_rules"],
    "sg.no_metadata_question": ["qa_rules"],
    "sg.eval_near": ["near_dup"],
    "sg.a_fact_consistency": ["fact_checks", "boundary_terms"],
}

for _name, _fn in sgchk.CHECKS.items():
    R.register("check", _name, version=1, reads_params=_READS.get(_name, []))(_fn)
R.register("breaker", "sg.break_answer", version=1)(sgchk.break_answer)
R.register("record", "sg.sft_record", version=1, reads_params=["scope"])(sgchk.build_record)
