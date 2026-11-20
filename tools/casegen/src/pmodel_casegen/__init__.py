# SPDX-License-Identifier: Apache-2.0
"""pmodel_casegen — 판례 사안 적용 학습 자료 생성: 학습 몫 형사 판결마다 결정적 뼈대(죄명·조문·죄수·소추조건·가상화)를 코드가 짓고,
모델이 짧은 사건기록(서류 3~5)과 법 적용 질문(3~5)을 쓰며, 결정적 검사·판정 뒤 문항마다 지시학습 레코드를 냄(`generate`)·죄명 표 검수 시트(`sheet`).
계약: docs/tools/casegen.md(판 3), docs/design/generation-engine.md(엔진 — 「엔진 §E…」), docs/design/generation-common.md.
spine(pmodel-core)을 import 하지 않는다(설계 §2.3 규칙 1) — manifest·keyindex 는 _vendor 사본, 생성 엔진은 `_vendor/pmodel_gen`(엔진 gc-13 사본),
검증기 공용 정규화(`article-1`)는 `_vendor/pmodel_verify`(검증기 정본 사본).
다른 도구(qagen·sftgen·trainset·eval·mix)의 모듈도 import 하지 않는다 — 같은 뜻의 규칙(근접 대조 해시 등)은 이 도구 안에서 다시 짓고 시험으로 고정한다(계약 §5.2).
"""

TOOL = "casegen"
TOOL_VERSION = "0.1.0"
CONTRACT_VERSION = 1
#: 글자 그대로(설치 전에도 계약 시험이 판을 읽게 — tool.toml·pyproject 와 같은 판)
__version__ = "0.1.0"
