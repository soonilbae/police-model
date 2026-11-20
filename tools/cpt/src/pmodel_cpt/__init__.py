# SPDX-License-Identifier: Apache-2.0
"""pmodel_cpt — 추가 사전학습(`train`). 도구 설명서: docs/tools/cpt.md. 공통 규약: docs/design/vertical-slice.md.

spine(pmodel-core)을 import 하지 않는다(설계 §2.3 규칙 1). torch·transformers 는 `engines/hf.py` 함수 안에서만 import 한다(공통 §A2).
"""

__version__ = "0.1.0"
TOOL = "cpt"
TOOL_VERSION = "0.1.0"
CONTRACT_VERSION = 3
