---
name: feedback-gen-gate-small-branch
description: 생성판(exam_gen) 관문엔 보류 꼴이 없어 행 < 80 갈래는 탈락(산출 0) · Wilson 결함 0 통과 최소 73 행 · 판정자 지시서는 수치를 직접 세고 적을 것
metadata:
  type: feedback
---
2026-11-29 EG-brief(trainset.md §22.32.12) ㉠.

1. `examgencmd.gate_of` 는 `examgate.gate` 에 deferred·셈 단위·combine 을 넘기지 않음 → 꼴 `gen` 하나, 정답·쉬움 모두 시트 전체, union 고정. 행 < sample_n 이면 「보류」가 아니라 `failed_on rows` → review_failed → 산출 0.
2. Wilson95 상한 5% 는 결함 0 이어도 n ≥ 73 이어야 통과(47 → 0.0756, 24 → 0.138, 19 → 0.168). 「작은 갈래 전수」 규칙을 더해도 못 넘음 — 기준 변경은 사람 값.
3. 시범(`--limit`) 관문 통과 산출은 표본이라 섞기 전체 run 에 못 감(input_is_sample) — 통과 뒤 전체 사슬 설계가 따로 필요.
4. 발문 꼴 수를 어림으로 적었다가 틀림(41/39 → 실제 32/48) — 문서에 수를 넣기 전에 반드시 셀 것.

**How to apply:** 조율자가 「행 < 80 은 보류?」를 물으면 위 1·2 로 답하고, 판정자 지시서에 수치를 넣을 땐 직접 센 값만. 관련 [[feedback-sample-input-pin-blocked]] [[feedback-final-qc-sealed-and-bench-rate]]
