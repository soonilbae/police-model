---
name: feedback-pilot-variant-separate-stage
description: 파일럿 변주(학습률·바퀴 한 칸씩)를 기존 파일럿 단계에 run 으로 넣으면 배선 시험 p_pilot(파일럿 run id = 본 run id 짝)이 깨짐 → 별도 단계로, 시험 무수정
metadata:
  type: feedback
---
2026-12-02 긴급 회차(D2-0896): 조율자가 `sft_pilot5_gemma_lora` 에 변주 run 둘을 넣으라 했지만 test_recipe_gemma_lora_wiring 의 p_pilot 이 `set(파일럿 run) == set(본 run)` 을 요구 — 코드(시험) 수정 금지 회차라 새 단계 `sft_pilot5_var_gemma_lora`·`ev_sft_pilot5_var_gemma` 로 두고 flows/research.yaml 에 줄 더함. 시험 2,307+18 통과, 기존 run 열쇠 불변.

**Why:** 「출발점마다 파일럿 하나」 불변식은 시험이 잡고, run 없이 단계를 돌릴 때 변주가 섞이는 것도 막힘.
**How to apply:** 기존 짝 단계에 비교용 run 을 더하라는 지시는 먼저 그 단계를 짝 대조하는 시험을 grep. 새 잎이 cf1 선언 키(`sft.gemma_lora` 같은 덩이) 아래면 NEW_KEYS_SINCE_BASE 에 더하면 오히려 실패(접힘). 변주를 본 run 에 쓸 땐 pilot_model·pilot_results 도 바꿔야(edges.pilot_same — pilot_digest 에 lr·epochs), epochs 1 이면 save_epoch 1 이 param_invalid. 관련 [[feedback-stage3-wiring-spine-traps]] [[feedback-new-key-duplicates-and-label-clash]]
