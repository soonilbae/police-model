# SPDX-License-Identifier: Apache-2.0
"""pmodel_respgen — 지시학습 응답 재작성(`rewrite`) · 자기 재작성(`selfrw`) · 자기 생성(`selfgen`). 계약: docs/tools/respgen.md(판 3 — §21·§22).

판 고정한 공식 지시 모델을 로컬 GPU 에서 오프라인으로 돌려(vLLM, 탐욕 1회, 생각 끔) trainset 지시학습 기록 가운데 객관식·단답
기록의 응답을 「짧은 근거 + 마지막 줄 `답: …`」로 다시 쓰고, 답 줄 추출 + 그 과제의 검증기로 정답과 맞는 것만 낸다.
spine(pmodel-core)을 import 하지 않는다(설계 §2.3 규칙 1) — manifest·keyindex 는 _vendor 사본, 검증기는 _vendor/pmodel_verify(vf-3) 사본.
"""

TOOL = "respgen"
TOOL_VERSION = "0.1.0"
CONTRACT_VERSION = 3  # 3 = R-srw·R-sg 회차(명령 selfrw·selfgen 더함 — §21·§22, 사람 결정 D2-0933). 2 = D2-0654 회차(prompt_too_long·evidence_unsupported·rw-keep-1)
#: 명령 rewrite 의 계약 판 고정 — rewrite 는 산출 본문(resolved_config)·manifest·도구 키에 판 2 를 계속 적는다(출력 규칙이 판 2 와 같음 —
#: tool.toml [compat] compatible_from = 2, commands = ["rewrite"]의 증거: tests/test_srw_compat.py 골든). trainset FROZEN_CONTRACT_VERSION 과 같은 장치.
REWRITE_CONTRACT_VERSION = 2
__version__ = "0.1.0"
