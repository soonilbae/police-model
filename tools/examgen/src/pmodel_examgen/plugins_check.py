# SPDX-License-Identifier: Apache-2.0
"""기출꼴 거짓 진술 **검사 쪽** 플러그인 등록(엔진 설계 §E5) — check·judge_check·judge_decide(gc-16)·breaker·record. 요청 쪽 등록(`plugins_request`)을 import 하지 않는다.
검사 이름은 계약 §5 의 id 그대로(`eg.*`). 판정 칸 코드 대조는 엔진 gc-14 `judge_check`(`c2.eg_label`·`c2.eg_elsewhere`·`c2.eg_point`·`c2.eg_source`·`c2.eg_codes`)."""

from __future__ import annotations

from . import egchk
from .pluginreg import REGISTRY as R

#: 검사 판(판 5 = 채택 규칙 판 2 — 계약 §20.11 X1): assess_point·assess_quote 고친 셈 + 기록만 · assess_codes 경성 (나)(사)만 · easy_vote 새 검사
_CHECK_VERSIONS = {"eg.assess_point": 2, "eg.assess_quote": 2, "eg.assess_codes": 2}
for _name, _fn in egchk.CHECKS.items():
    R.register("check", _name, version=_CHECK_VERSIONS.get(_name, 1))(_fn)
R.register("judge_check", "eg.judge_check", version=4, reads_params=["true_vet"])(
    egchk.judge_check
)  # 판 2: c2.eg_source(계약 §17) · 판 3: c2.eg_codes(결함 코드별 질문 — 계약 §20.2) · 판 4: c2.eg_point 고친 셈(§20.11 X1)
R.register("judge_decide", "eg.judge_decide", version=1)(
    egchk.judge_decide
)  # 엔진 gc-16 — 채택 규칙 판 2(경성 · 쉬움 표 · 기록만 — 계약 §20.11 ③)
R.register("breaker", "eg.break_to_source", version=1)(egchk.break_to_source)
R.register("record", "eg.record", version=3, reads_params=["scope", "true_vet"])(
    egchk.build_record
)  # 판 2: judges.vet · chunk_sha256 = 문서 sha · 판 3: gen.flags(채택 규칙 판 2 — 계약 §20.11 X2)
