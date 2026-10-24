# SPDX-License-Identifier: Apache-2.0
"""pmodel_eval — 평가 하네스(`evaluate`). 도구 설명서: docs/tools/eval.md. 공통 규약: docs/design/vertical-slice.md.

spine(pmodel-core)을 import 하지 않는다(설계 §2.3 규칙 1) — manifest·봉인 토큰 확인은 `_vendor/` 사본.
torch·transformers 는 `engines/hf.py` 함수 안에서만 import 한다(공통 §A2). 채점 규칙은 `scoring.py`(순수 파이썬 — 가짜 엔진으로 시험).
"""

__version__ = "0.1.0"
TOOL = "eval"
TOOL_VERSION = "0.1.0"
CONTRACT_VERSION = 1
