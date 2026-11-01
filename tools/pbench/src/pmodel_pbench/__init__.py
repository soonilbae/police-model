# SPDX-License-Identifier: Apache-2.0
"""pmodel_pbench — 보존 ID 선고정(`ids`)·평가 묶음과 차단목록(`holdout`). 계약: docs/tools/pbench.md(판 2).

spine(pmodel-core)을 import 하지 않는다(설계 §2.3 규칙 1) — manifest·keyindex 는 _vendor 사본.
"""

TOOL = "pbench"
TOOL_VERSION = "0.1.0"
CONTRACT_VERSION = 4
__version__ = TOOL_VERSION
