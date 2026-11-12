# SPDX-License-Identifier: Apache-2.0
"""pmodel_chunk — 조각: 정제 문서의 학습 쪽 보기를 조각으로(`split`) · 파일럿 층화 표본(`sample`). 계약: docs/design/generation-common.md §G2.

spine(pmodel-core)을 import 하지 않는다(설계 §2.3 규칙 1) — manifest·keyindex 는 _vendor 사본.
"""

TOOL = "chunk"
TOOL_VERSION = "0.1.0"
CONTRACT_VERSION = 1
__version__ = TOOL_VERSION
