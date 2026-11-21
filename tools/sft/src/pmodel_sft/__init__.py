# SPDX-License-Identifier: Apache-2.0
"""pmodel_sft — 지시학습(`train`). 도구 설명서: docs/tools/sft.md. 공통 규약: docs/design/vertical-slice.md.

spine(pmodel-core)을 import 하지 않는다(설계 §2.3 규칙 1). torch·transformers 는 함수 안에서만 import 한다(공통 §A2).
공용 학습 엔진은 `_vendor/pmodel_train`(packages/pmodel-train 의 기계 사본 — sft.md §17).
"""

__version__ = "0.1.0"
TOOL = "sft"
TOOL_VERSION = "0.1.0"
CONTRACT_VERSION = 1
