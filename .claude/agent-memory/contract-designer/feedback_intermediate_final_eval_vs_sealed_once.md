---
name: feedback-intermediate-final-eval-vs-sealed-once
description: 사람 결정이 중간 모델(먼저 도는 작은 모델 등)에 「최종 평가」를 적으면 봉인 묶음 1회 열기(D2-0428)와 부딪힘 — Q2 로 올리고, 배선 계획엔 생산자 없는 평가 묶음부터 찾는다
metadata:
  type: feedback
---
2026-11-22 D2-0635·D2-0636(4B 를 이 서버에서 「본 학습 → 최종 평가」까지) 배선 계획에서 걸린 둘.

1. **「최종 평가」 문구 ↔ 봉인 1회**: final_aux·final_heldout 은 학습을 모두 마친 뒤 한 번만 열림(D2-0428, spine.md §5.7 — 소비된 단계는 다른 run_key 로 다시 못 엶). 뒤에 강화학습·더 큰 모델이 남은 시점의 「최종 평가」는 열린 묶음으로 할지 사람에게 물어야 한다(Q2-232 선례 — 추천 「열지 않음」).
2. **배선 계획 전에 평가 묶음 생산자를 확인**: sft 경보·A0 망각 열은 「망각 감시 벤치 생성 채점 묶음」(eval_suite)을 전제로 쓰였지만 실제로 있는 것은 KMMLU-Redux `suite-general-v0` 하나뿐(pbench holdout_dev 는 원천 칸 거름이 없음, pbench 는 봉인). 계약 문서가 「배선이 묶음」이라 적어도 생산자가 없을 수 있다 — recipe outputs 의 `suite-*` 이름을 grep 해 대조.

**Why:** 둘 다 결정·계약 문장만 읽으면 「배선만 하면 된다」로 보이는데, 하나는 되돌릴 수 없는 사람 결정이고 하나는 구현 회차(FW-gen)가 임계 경로에 끼어든다.

**How to apply:** 「끝까지 돌리는 계획」을 지을 때 ① 봉인 tier 를 여는 단계가 계획에 있는지 ② 각 eval 단계의 suite 산출 이름이 recipe 에 실제로 있는지부터 본다. 관련 [[feedback-sealed-inputs-and-self-ref-loops]] [[feedback-recipe-literal-params-each-model-split]]
