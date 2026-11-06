# SPDX-License-Identifier: Apache-2.0
"""pmodel_ckpt — 체크포인트 반입 관문(`fetch`·`import`·`gate`). 도구 설명서: docs/tools/ckpt.md. 공통 규약: docs/design/vertical-slice.md.

spine(pmodel-core)을 import 하지 않는다(설계 §2.3 규칙 1) — manifest 쓰기는 `_vendor/` 사본. torch·transformers 는
엔진 모듈(`engines/hf.py`) 함수 안에서만 import 한다(공통 §A2) — cli·checks·params·toolspec 은 torch 없이 import 된다.
"""

__version__ = "0.2.0"
TOOL = "ckpt"
TOOL_VERSION = "0.2.0"
CONTRACT_VERSION = 2
