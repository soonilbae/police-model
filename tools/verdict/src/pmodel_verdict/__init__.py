# SPDX-License-Identifier: Apache-2.0
"""pmodel_verdict — 판정 통계·작동특성·사전 등록(`oc`·`prereg`·`judge`). 도구 설명서: docs/tools/verdict.md. 공통 규약: docs/design/vertical-slice.md.

spine(pmodel-core)을 import 하지 않는다(설계 §2.3 규칙 1) — manifest 쓰기는 `_vendor/` 사본. 통계 정본은 `stats.py`, 판정 순서는 `table.py`,
postcheck 의 독립 재셈은 `recheck.py`(stats·table 을 import 하지 않음 — 정적 시험).
"""

__version__ = "0.1.0"
TOOL = "verdict"
TOOL_VERSION = "0.1.0"
CONTRACT_VERSION = 1
