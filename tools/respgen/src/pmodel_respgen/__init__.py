# SPDX-License-Identifier: Apache-2.0
"""pmodel_respgen — 지시학습 응답 재작성(`rewrite`) · 자기 재작성(`selfrw`) · 자기 생성(`selfgen`) · 문답 후보 생성(`qgen`) · 검증(`qverify`) · SFT 응답(`qanswer`). 계약: docs/tools/respgen.md(판 5 — §21·§22·§24·§35).

판 고정한 공식 지시 모델을 로컬 GPU 에서 오프라인으로 돌려(vLLM, 탐욕 1회, 생각 끔) trainset 지시학습 기록 가운데 객관식·단답
기록의 응답을 「짧은 근거 + 마지막 줄 `답: …`」로 다시 쓰고, 답 줄 추출 + 그 과제의 검증기로 정답과 맞는 것만 낸다.
spine(pmodel-core)을 import 하지 않는다(설계 §2.3 규칙 1) — manifest·keyindex 는 _vendor 사본, 검증기는 _vendor/pmodel_verify(vf-3) 사본.
"""

TOOL = "respgen"
TOOL_VERSION = "0.1.0"
CONTRACT_VERSION = 5  # 5 = R-qg1(문답 생성 qgen — §35, D2-1031).  4 = R-srw2 회차(selfrw 지시문 srw-prompt-2 · 숨은 근거 인용 거름 srw-cite-1 — §24, 조율자 결정 D2-0937). 3 = R-srw·R-sg(selfrw·selfgen 더함). 2 = D2-0654 회차
#: 명령 rewrite 의 계약 판 고정 — rewrite 는 산출 본문(resolved_config)·manifest·도구 키에 판 2 를 계속 적는다(출력 규칙이 판 2 와 같음 —
#: tool.toml [compat] compatible_from = 2, commands = ["rewrite", "selfgen"]의 증거: tests/test_srw_compat.py 골든). trainset FROZEN_CONTRACT_VERSION 과 같은 장치.
REWRITE_CONTRACT_VERSION = 2
#: 명령 selfgen 의 계약 판 고정(판 4 — §24.5) — 판 4 는 selfgen 의 출력 규칙을 바꾸지 않으므로 selfgen 은 판 3 을 계속 적는다
#: (증거: tests/test_srw_compat.py 의 selfgen 골든 — 판 3 소스 0ed2ff5 와 content_id 같음).
SELFGEN_CONTRACT_VERSION = 3
#: 명령 selfrw 의 계약 판 고정(판 5 — §35.20): 판 5 는 selfrw 의 출력 규칙을 바꾸지 않으므로 selfrw 는 판 4 를 계속 적는다
#: (증거: 지금 골든 — rewrite·selfgen·selfrw 꼴들의 content_id 가 판 5 소스에서 같음, tests/test_qgen.py 음성 대조).
SELFRW_CONTRACT_VERSION = 4
__version__ = "0.1.0"
