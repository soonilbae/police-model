# SPDX-License-Identifier: Apache-2.0
"""pmodel_sftgen — 지시학습(SFT)용 근거 인용 문답 생성: 조각마다 정답의 핵심(용어·순서·요건·규정·두 근거)은 코드가 고정하고, 모델은 질문 한 턴과 근거 인용 응답 한 턴을 씀(`generate`).
계약: docs/tools/sftgen.md(판 1.1), docs/design/generation-engine.md(엔진 판 4.3 — 「엔진 §E…」), docs/design/generation-common.md.

spine(pmodel-core)을 import 하지 않는다(설계 §2.3 규칙 1) — manifest·keyindex 는 _vendor 사본, 생성 엔진은 `_vendor/pmodel_gen`(엔진 gc-9 사본).
다른 도구(qagen·rephrase·pbench·prep)의 모듈도 import 하지 않는다 — 같은 뜻의 규칙(지시어 금지·근접 대조 해시)은 이 도구 안에서 다시 짓고 시험으로 고정한다(계약 §7).
"""

TOOL = "sftgen"
TOOL_VERSION = "0.1.0"
CONTRACT_VERSION = 1
__version__ = TOOL_VERSION
