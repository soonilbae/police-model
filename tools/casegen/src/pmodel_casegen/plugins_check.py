# SPDX-License-Identifier: Apache-2.0
"""판례 사안 적용 **검사 쪽** 플러그인 등록(엔진 설계 §E5) — check·breaker·record. 요청 쪽 등록(`plugins_request`)을 import 하지 않는다.
검사 이름은 계약 §5 의 id 그대로(`cg.*`). run 끝 중복 제거·보기 길이 맞춤(`cg.dedup`·`cg.length_balance`)은 등록표가 아니라 도구 훅(`GenTool.after_run`)이다.
"""

from __future__ import annotations

from . import cgchk
from .pluginreg import REGISTRY as R

#: 검사가 읽는 파라미터(그 값이 바뀌면 checker_version 이 바뀜) — 검사 몸이 하나라(단계마다 검사 모듈을 한 번 돌림) 모든 검사 id 가 같은 칸을 읽음
_READS = ["copy_max_chars", "record_evidence_min", "near_dup"]
for _name, _fn in cgchk.CHECKS.items():
    R.register("check", _name, version=1, reads_params=_READS)(_fn)
R.register("breaker", "cg.break_answer", version=1)(cgchk.break_answer)
R.register("record", "cg.record", version=1, reads_params=["scope"])(cgchk.build_record)
