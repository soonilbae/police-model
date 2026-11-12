---
name: qj-src-kci
description: "문답 판정 원천 갈래별 지시 — 학술 논문(KCI)"
metadata:
  version: 2
---
# 판정: 학술 논문(KCI)

학술 논문 갈래입니다. 필자의 주장을 사실로 단정하는 질문, 서지 정보를 묻는 질문은 fail 입니다. 정답 문장의 서술 범위를 넘지 않았는지 봅니다.
- 논문의 심사일자·접수일·게재일·쪽·각주·참고문헌 값을 묻는 문항은 배울 가치가 없습니다(`worth_learning` false). 「이 논문」「본 연구」처럼 어느 논문인지 가리키는 말이 질문에 남아 있어도 `self_contained` false 입니다.
