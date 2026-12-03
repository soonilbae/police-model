---
name: feedback-bf16-graft-loss-split
description: 가중치 차이 이식의 bf16 손실은 둘(zero=학습 산출 저장에서 사라짐 · lost=산출 반올림에서 먹힘) — fp32 사본은 zero 만 줄임, 한 숫자 요약은 층별 붕괴를 가림
metadata:
  type: feedback
---
차이 이식(graft delta) 손실 몫은 원인이 다른 둘이다: `zero_share`(학습 산출을 bf16 으로 저장할 때 이미 사라진 갱신 — fp32 사본 내보내기로 줄어듦) · `lost_share`(Δ 가 W_init 칸 간격 반보다 작아 산출 bf16 반올림에서 먹힘 — 산출·서빙이 bf16 인 한 차이 정밀도와 무관, fp32 사본으로 안 줄고 오히려 늘 수 있음). 지시 모델 가중치가 기반보다 큰 층(‖W_init‖/‖W_base‖ 3~4배)에서 lost 가 몰림 → 전체 0.092 가 층별 1.6%~33% 를 가렸다(2026-12-03 cpt.md §15.50 ④).

**Why:** §15.48 ⑥ 이 「크면 fp32 사본 안건」을 두 몫 모두에 걸어, 사람에게 효과 없는 다음 갈래를 올릴 뻔함.
**How to apply:** 정밀도 손실 measure 를 설계할 때 원인별로 칸을 가르고 각 칸에 맞는 처방만 잇는다. 보고 measure 는 전체 값 + 묶음(이름의 `.layers.<n>` 앞부분째 — 층 번호만이면 비전 탑 등과 섞임) + 최악 n + 집계 대상 수를 함께. 관련 [[feedback-dtype-equivalence-check]]
