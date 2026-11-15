# SPDX-License-Identifier: Apache-2.0
"""pmodel_trainset — 결정적 학습 과제 변환(사람 저작 QA·정제 문서 → 지시학습·강화학습·선호 쌍)과 검증기 묶음. 계약: docs/tools/trainset.md(판 1.1).

spine(pmodel-core)·다른 도구를 import 하지 않는다(설계 §2.3 규칙 1·5) — manifest·keyindex·검증기 정본은 _vendor 사본,
실행 틀(_frame)·학습 뷰(prepview)는 derive·pbench·chunk 와 바이트 같은 사본.
구현 회차 1: `verifiers` 명령만(검증기 묶음). `build`·`sheet` 는 파라미터 모델만 있고 precheck `params.implemented` 가 거부.
"""

TOOL = "trainset"
__version__ = (
    "0.1.0"  # 글자 그대로(계약 시험이 설치 전에도 읽음 — tool.toml·pyproject·uv.lock 과 같아야 함)
)
TOOL_VERSION = __version__
CONTRACT_VERSION = 1
