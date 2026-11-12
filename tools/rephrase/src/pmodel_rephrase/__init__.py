# SPDX-License-Identifier: Apache-2.0
"""pmodel_rephrase — 다르게쓰기: 조각마다 뜻을 지킨 다른 글(`generate`) · 파일럿 비교표(`compare`). 계약: docs/tools/rephrase.md(판 2), docs/design/generation-common.md.

spine(pmodel-core)을 import 하지 않는다(설계 §2.3 규칙 1) — manifest·keyindex 는 _vendor 사본. 생성 쪽 코드는 이미지 pmodel/gen-agent(envs/gen-agent) 에서 돈다.
"""

TOOL = "rephrase"
TOOL_VERSION = "0.1.0"
CONTRACT_VERSION = 1
__version__ = TOOL_VERSION
