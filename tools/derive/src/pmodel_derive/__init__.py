# SPDX-License-Identifier: Apache-2.0
"""pmodel_derive — 규칙 파생: 평가 후보(`bench`)·학습 과제(`train`). 계약: docs/tools/derive.md(판 2).

spine(pmodel-core)을 import 하지 않는다(설계 §2.3 규칙 1) — manifest·keyindex 는 _vendor 사본.
"""

TOOL = "derive"
TOOL_VERSION = "0.1.0"
CONTRACT_VERSION = 3
__version__ = TOOL_VERSION
