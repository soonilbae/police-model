# SPDX-License-Identifier: Apache-2.0
"""pmodel_examgen — 기출꼴 문항의 「생성 몫」 거짓 보기 생성: 참 후보 풀(trainset exam_pool)의 원문 문장마다 생성 모델이 법적 요점 한 곳만 틀리게 다시 쓰고,
코드가 한 자리 차이를 잰 뒤 판정 모델 둘(같은 생성 모델의 눈 가린 새 요청 · 교차 판정 모델)이 모두 「원문에 비추어 틀림」일 때만 거짓 진술 레코드를 냄(`generate`).
계약: docs/tools/examgen.md(판 1), docs/design/generation-engine.md(엔진), docs/design/generation-common.md.
spine(pmodel-core)을 import 하지 않는다(설계 §2.3 규칙 1) — manifest·keyindex 는 _vendor 사본, 생성 엔진은 `_vendor/pmodel_gen`(엔진 gc-16 사본).
다른 도구(trainset 등)의 모듈도 import 하지 않는다 — 같은 뜻의 규칙(부정 셈·자족성 목록)은 이 도구 안에서 다시 적고 시험으로 고정한다(egrules.py).
"""

TOOL = "examgen"
TOOL_VERSION = "0.1.0"
CONTRACT_VERSION = 4  # 판 4 = 계약 §20.11(EJ3 — 채택 규칙 판 2: 채택 판단·레코드 칸 뜻이 바뀜, 산출 타입·칸 이름 불변)
#: 글자 그대로(설치 전에도 계약 시험이 판을 읽게 — tool.toml·pyproject 와 같은 판)
__version__ = "0.1.0"
