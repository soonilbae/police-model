---
name: feedback-teacher-endpoint-wiring-traps
description: 교사(학생 ≠ 생성 모델)·끝점 채점 배선(2026-12-03 D2-0947)에서 확인 — 끝점 env 는 파라미터 model(each_model)로만, consumes model 이 덮으면 사라짐 → 학생은 새 역할; 새 역할 run 은 로드 검사 때문에 주석만; a0 시험이 each_model 감시 단계를 다 집음; 끝점 서빙은 GPU 0~3 점유
metadata:
  type: feedback
---
1. **spine 끝점 env(`runner._endpoint_env`)는 `plan.params["model"]` 이 `name` 있는 표일 때만** 붙는다 = each_model run. 그런데 `plan_stage` 는 consumes 역할 `model` 을 파라미터 `model` 위에 덮어씀 → **입력 `model` 을 받는 도구(respgen 등)로 끝점 생성을 하려면 입력 `model` 을 빼고 학생 같은 다른 체크포인트는 새 역할(`student`)로**. 끝점 각 run 은 each_model 이라 run id = 모델 이름(지시받은 `pick5_rejqwen` 같은 이름 불가).
2. **레시피 로더(`_recipe_problems`)가 모든 run 의 consumes 역할을 tool.toml 과 대조** → tool.toml 에 아직 없는 역할을 쓰는 run 은 `enabled_by` 스위치로도 못 살림(로드 실패) → 주석 초안. 하류(overlay·파일럿·채점)는 실단계로 둬도 로드·시험 통과(참조 미승인 = 막힘). 파라미터 값(engine 새 값 등)만 다르면 스위치로 실단계 가능.
3. `tools/eval/tests/test_eval_a0_wiring.py::a0_watch_stages` 는 **each_model 이 있는 evaluate 단계 중 감시 묶음을 읽는 것 전부**를 A0 로 봄 → 새 each_model 참고 행 단계는 산출 이름을 `a0-gen-*` 로 맞추거나(측정 전용 선례) test-engineer 예외. 같은 파일 `test_generation_runs_read_string_thinking` 은 engine == vllm 도 단언.
4. Qwen3.5-122B 끝점은 **이 서버 GPU 0~3 서빙**(pmodel.toml 주석) — 8장 학습과 동시에 못 돎, 사전학습 창엔 내려감. 끝점 run 일정은 이것부터.
5. 「교사 응답」 실험은 D2-0050 ③ `sft.distill: off`(증류 보류)와 맞닿음 — 읽는 run 은 없지만 Q2 로 관계 확인.
6. 같은 회차에 tool-builder 가 이미 worktree 에서 계약 절 번호(ckpt.md §14.9)를 가리키며 구현 중이었음 — 시작 때 `git worktree list` + 각 worktree `git status` 로 겹침부터.
7. 등록부 새 항목은 cf1 `NEW_KEYS_SINCE_BASE` 한 줄(`base_model.models.<이름>`)이 필요 — 임시로 넣어 3 통과 확인 후 되돌림(test-engineer 몫). `eval.generation`·`sft.selfrw`·`base_model.model_choice` 아래 잎은 접혀 줄 불필요.
8. 기준점 용도 등록부는 `released` 가 필수(ckpt NEED_BY_USE baseline) — null 이면 받기·반입이 거부.

**How to apply:** 끝점 모델로 생성·채점을 배선하거나, 기존 도구에 「생성 모델 ≠ 학습 모델」 입력을 더할 때. 관련 [[feedback_remote_endpoint_gen_contract]] [[feedback-measure-only-rows-separate-stages]] [[feedback-r2-rejection-baseline-wiring]] [[feedback-n3-wiring-test-selectors-and-compat-ahead]]
