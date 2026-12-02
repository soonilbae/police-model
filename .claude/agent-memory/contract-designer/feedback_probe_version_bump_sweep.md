---
name: feedback-probe-version-bump-sweep
description: 재반입 뒤 레시피의 probe @v<N> 참조를 일괄 올릴 때 — 실행 흔적 확인법, 열쇠 덤프가 아무것도 못 보이는 까닭, 두 번째 시험 파일(full_wiring)도 @v1 하드코딩
metadata:
  type: feedback
---
2026-12-02 `forgetting-probe-gemma-4-12b-it@v1→@v2` 40곳 일괄(지시 40·조율자는 39라 함 — 직접 grep 한 수를 보고).

1. 실행 흔적 = `output/_runs/<단계>/<run id>/`(각 단계 아래 run id 폴더) + 출력 이름 `output/<도구>/<이름>/` 존재. 이번엔 대상 run 모두 없음(같은 단계의 base run 만 있음).
2. 전후 열쇠 덤프(scratchpad dump.py, cpt·sft·eval 833 run, 2분)는 차이 0 — 대상 run 은 상류 @approved 없음(RefError)이거나 enabled_by 꺼짐(run_key 빈 값)이라 원래 계획 불가. 「끝난 run 열쇠 불변」 증거로는 충분하지만 바뀐 run 의 새 열쇠는 안 보임.
3. 레시피 시험은 lora_wiring 의 strict xfail 21(XPASS 실패) 말고도 `test_recipe_gemma_full_wiring.py` 두 시험(cf 사슬 이름 사상 SUB·p_tokenizer_switch_probe 의 want `@v1`)이 판 번호를 하드코딩 → 함께 실패. 음성 대조(cf_seg1 probe 를 @v2 로 = 나쁨)도 뒤집어야 함. test-engineer 넘김 목록에 모두 적을 것.
4. status 를 백그라운드로 돌리는 동안 레시피를 임시 원복해 시험 원인을 가리는 일은 금지(status 가 그 순간 레시피를 읽음).

**How to apply:** 판 번호 일괄 교체 전 `grep -rn '<이름>@v' packages/pmodel-testing/tests tools/*/tests` 로 하드코딩 시험 전부 찾아 넘김 목록을 미리 만든다. 관련 [[feedback_it_start_pilot_probe_version]] [[feedback_prep_branch_key_dump]]
