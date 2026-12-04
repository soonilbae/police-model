# SPDX-License-Identifier: Apache-2.0
"""pbench `devsuite.py` 의 공용 사본(eval leakprint — docs/tools/eval.md §50.1 규칙 leakprint-1b). 손으로 고치지 않는다.

출처 = tools/pbench/src/pmodel_pbench/devsuite.py 의 CONTEXT_SEP(지문 접기 `fold_context` 의 지문·질문 사이 구분 — 열린 개발 묶음 줄의 질문이
원 반입 질문을 접은 꼴인지 가르는 데 씀). 상수 줄이 출처와 한 글자도 다르지 않아야 한다 — 시험 tests/test_leakprint.py::test_copies_equal_pbench_source.
"""

from __future__ import annotations

CONTEXT_SEP = "\n\n"
