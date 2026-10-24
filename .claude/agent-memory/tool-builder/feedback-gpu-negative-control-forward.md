---
name: feedback-gpu-negative-control-forward
description: 결정 조건을 끄는 음성 대조는 학습(역전파 원자 덧셈)에서는 실제로 가중치가 갈리지만 순전파만 하는 평가는 갈리지 않음 — 시각 파일 선례 필요
metadata:
  type: feedback
---
cpt 에서 PMODEL_CPT_BREAK=nondeterministic 두 번 → 가중치 sha256 이 매번 달랐다(임베딩 역전파 원자 덧셈, 2026-10-23 실측). eval(순전파만)은 결정 조건을 꺼도 같은 값이 나와 음성 대조가 서지 않으므로 stub 선례대로 산출물에 시각 파일을 넣었다.
**Why:** 「끄면 달라진다」를 가정하고 음성 대조를 지으면 시험이 아무것도 못 잡는데도 통과처럼 보인다([[feedback-negative-control]]).
**How to apply:** BREAK 손잡이를 만들 때 실제로 두 번 돌려 다름을 확인하고, 순전파 전용 도구는 의도적 차이(시각 파일)를 넣는다. 그 사실을 구현 기록에 적는다.
