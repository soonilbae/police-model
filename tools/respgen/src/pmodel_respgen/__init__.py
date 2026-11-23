# SPDX-License-Identifier: Apache-2.0
"""pmodel_respgen — 지시학습 응답 재작성(`rewrite`). 계약: docs/tools/respgen.md(판 1).

판 고정한 공식 지시 모델을 로컬 GPU 에서 오프라인으로 돌려(vLLM, 탐욕 1회, 생각 끔) trainset 지시학습 기록 가운데 객관식·단답
기록의 응답을 「짧은 근거 + 마지막 줄 `답: …`」로 다시 쓰고, 답 줄 추출 + 그 과제의 검증기로 정답과 맞는 것만 낸다.
spine(pmodel-core)을 import 하지 않는다(설계 §2.3 규칙 1) — manifest·keyindex 는 _vendor 사본, 검증기는 _vendor/pmodel_verify(vf-3) 사본.
"""

TOOL = "respgen"
TOOL_VERSION = "0.1.0"
CONTRACT_VERSION = 2  # 2 = D2-0654 회차(닫힌 빠짐 사유 둘 더함 — prompt_too_long·evidence_unsupported, 원 응답 유지 rw-keep-1)
__version__ = "0.1.0"
