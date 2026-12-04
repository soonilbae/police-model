# SPDX-License-Identifier: Apache-2.0
# ruff: noqa — 출처 파일(pbench)의 별칭·기호·서식을 바이트 그대로 둠(생성된 사본)
"""pbench `qaunits.py` 의 공용 사본(mix ndb-1 — docs/tools/mix.md §54.1). 생성된 파일 — 손으로 고치지 않는다.

출처 = tools/pbench/src/pmodel_pbench/qaunits.py 의 Q_SEP, OPT_SEP.
다시 만들기 `python -m pmodel_mix toolspec --sync-copies` · 대조 `toolspec --check` · 시험 tests/test_mix_ndb.py(소스 sha256).
"""

from __future__ import annotations

Q_SEP = "\x1e"
OPT_SEP = "\x1f"
