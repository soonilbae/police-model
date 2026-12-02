---
name: feedback-it-main-run-gate-and-keep-pins
description: 지시 출발 본 run 배선 — 파일럿 셋은 기반 출발 전용이라 「파일럿 > A0m 이면 시작」을 도구가 못 막음(status 실행 가능), train-keep·지점 평가는 A2-7 도구 시험이 한 단계로 고정
metadata:
  type: feedback
---
2026-12-02 D2-0907 지시 출발 본 run 배선(sft_short_gemma_it_lora · ev_sft_point_it_gemma · ev_gemma_sft_it, sft.md §42.26)에서.

1. 조율자 지시 「pilot_model/pilot_results/pilot_gate 를 지시 출발 본 run 에」는 계약상 불가 — checks._pilot_s4 가 chat_source 없으면 edges.reference_is_pair 에서 pilot_mismatch(「파일럿 확인은 기반 출발 본 학습만」). 문턱 꼴도 반대(pilot_gate = 5%p 넘게 낮으면 확인 · 결정 = 높아야 시작). → 파일럿 셋 없이 배선, 시작 조건은 조율자 사슬이 견줌. 그래서 status 는 「막힘」이 아니라 「실행 가능」 — 보고에 반드시 밝힘.
2. 새 train-keep 단계는 `tools/sft/tests/test_sft_a2_contract.py::test_a2_7_recipe_wiring` 이 깨짐(train-keep = sft_short_gemma_lora 하나 · save_epoch 다른 단계 금지 · ev_sft_point_gemma run = b0·loracpt 열). 같은 단계 run 추가는 test_recipe_gemma_lora_wiring 의 p_pilot·p_judge_names(갈래마다 505 run 요구 — 사전 등록)·probe @v1 고정이 더 많이 깨짐 → 새 단계가 덜 깨짐. 레시피 시험 목록만 돌리면 A2-7 을 놓침 — sft 도구 시험 -k a2_7 도 함께.
3. 돌리지 않을 run(b0·loracpt)의 산출을 입력으로 둔 단계에 새 run 을 섞으면 단계째 「막힘」 — 평가도 새 단계로.

**Why:** 지시·시험 기대가 계약과 어긋났고, 그대로면 GPU 직전 precheck 멈춤 또는 「막힘」 기대와 다른 화면.
**How to apply:** 시작 조건이 붙은 본 run 배선 시 그 조건이 도구 검사(파일럿 셋)로 표현되는지 checks 에서 먼저 확인. 관련 [[feedback_it_start_pilot_probe_version]] [[feedback_pilot_variant_separate_stage]] [[feedback_save_point_command_and_merge_probe]]
