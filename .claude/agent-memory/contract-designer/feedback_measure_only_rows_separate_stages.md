---
name: feedback-measure-only-rows-separate-stages
description: 끝난(또는 승인 대기) 모델별 평가 단계에 모델을 「측정만」 더할 때 — 같은 단계에 run 을 더하지 말고 같은 배선·같은 산출 이름의 별도 단계 + 별도 목록 키, 반입은 기존 반입 단계에 같은 배선 run 하나
metadata:
  type: feedback
---
2026-11-23 Gemma-4-12B 지시·Qwen3.5-9B 지시를 A0 에 「함께 보여줘」(측정 전용) 배선에서 정한 방식.

1. **같은 단계에 run 을 더하면 단계 상태가 바뀜**(끝나지 않은 run 이 생김) + `tools/eval/tests/test_eval_a0_wiring.py` 가 `a0_validity` run 수 == 1 을 단언 → 별도 단계 `a0m_*` 일곱(흐름 research uses 에도). 
2. **산출 이름은 A0 와 같게**(`a0-gen-tune` 등 — 갈래만 다름): 같은 시험의 `produced == 관문 generation` 대조가 그대로 통과하고 보고가 한 이름 묶음을 읽음. 산출 이름 공유는 spine 이 막지 않음(producer_stage 는 안내용 첫 단계만).
3. 목록은 등록부 밖 새 키(`base_model.model_choice.measure_only`) — `base_model.model_choice` 가 cf1 NEW_KEYS 에 통째 선언돼 있어 잎이 접힘. each_model list 는 run 이 「읽는」 키로 세지 않음(params_from_config·enabled_by 만).
4. 반입: `fetch_models`·`model_import` 에 `- id: meas` 같은 배선 run — 이미 `baseline.matrix` 에 있는 이름은 eachmodel 이 run 하나로 합침(배선이 같을 때만).
5. vLLM 0.28: 반입 산출 구조 이름(ckpt 가 텍스트 몸통으로 다시 씀 — 예 `Gemma4UnifiedForCausalLM`, `Qwen3_5ForCausalLM`)으로 지원 여부를 봐야 함(원본 HF 구조 이름 아님). 고유 목록에 없으면 transformers `is_backend_compatible()` 로 대체 경로 가능 여부만 확인 가능 → 표본으로 먼저.
6. `pmodel status --json` 은 다른 팀 status 셋과 겹치면 **52분** — 전 스냅숏은 일찍 띄우고 그 사이 편집은 HEAD 사본에 스크립트로 시험 적용.

**How to apply:** 모델 「측정만 추가」 요청마다. 관련 [[feedback-eval-wiring-each-model-tricks]] [[feedback-registry-entry-is-run-param]] [[feedback-status-diff-concurrent-commit]]
