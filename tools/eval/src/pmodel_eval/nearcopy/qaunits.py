# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N803, N806, SIM300 — 출처 파일의 별칭·기호를 바이트 그대로 둠
"""pbench `qaunits.py` 의 공용 사본(eval leakprint — docs/tools/eval.md §48.2 ①). 손으로 고치지 않는다.

출처 = tools/pbench/src/pmodel_pbench/qaunits.py 의 Q_SEP, OPT_SEP.
상수 줄·함수 소스가 출처와 한 글자도 다르지 않아야 한다 — 시험 tests/test_leakprint.py::test_copies_equal_pbench_source(sha256 대조).
"""

from __future__ import annotations

Q_SEP = "\x1e"
OPT_SEP = "\x1f"
