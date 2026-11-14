# SPDX-License-Identifier: Apache-2.0
"""pmodel_qagen — CPT 재료용 문답 생성: 조각마다 정답 구절은 코드가 고르고 모델은 질문 문장만 씀(`generate`). 계약: docs/tools/qagen.md(판 2), docs/design/generation-common.md.

spine(pmodel-core)을 import 하지 않는다(설계 §2.3 규칙 1) — manifest·keyindex 는 _vendor 사본. 생성 쪽 코드는 이미지 pmodel/gen-agent(envs/gen-agent) 에서 돈다.
공용 코드: `gencore.py`·`factcheck.py` 는 rephrase 정본의 바이트 같은 사본(생성 공통 §G1 ③), `qakit.py` 는 이 도구가 정본.
"""

TOOL = "qagen"
TOOL_VERSION = "0.1.0"
CONTRACT_VERSION = 2
__version__ = TOOL_VERSION
