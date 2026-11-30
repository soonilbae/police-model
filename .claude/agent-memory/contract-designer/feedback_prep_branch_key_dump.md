---
name: feedback-prep-branch-key-dump
description: 사람 답 대기 배선을 별도 가지에 커밋 여럿으로 준비할 때 — 열쇠 영향은 plan_stage 직접 덤프(20초)로, status 는 이름 붙은 단계만, 커밋별 단독·조합 적용 확인
metadata:
  type: feedback
---
2026-11-29 TP-wiring(prep-tp-wiring 가지 — kernel_determinism·배치 4×16·MFU null 커밋 셋)에서 굳힌 방식.

1. `pmodel status --stage X` 는 단계 하나만 받는다(여럿 불가). 단계에 따라 몇 초~5분 — cpt 13단계 연속 13.6분. 대신 `recipe.plan_stage(b, s, sample=None, limit=None, run_ids=[id], accept_risk=None)` 를 run 마다 불러 `run_key`·`components["params"]` 를 덤프하면 33 run 20초, 전후 diff 로 「어느 칸 때문에 열쇠가 바뀌나」까지 나온다. 상류 @approved 가 없는 run 은 RefError(계획 불가) — 끝난 산출이 없으니 낡음 대상도 아님.
2. 파라미터 값만 바꿔도 status 의 낡음 이유 글은 「낡음: 코드 판 변경」으로 나온다 — 이유 글로 원인을 가리지 말고 덤프 diff 로.
3. 실행 중 run 은 열쇠가 바뀌어도 status 가 「실행 중」 — 끝나면 낡음. 보고에 「도는 탐침이 끝난 뒤 적용」을 적는다.
4. 사본 뿌리 pmodel.toml 은 output/corpus/env_file 을 main 절대경로로, work_dir 은 scratchpad 로; config.local.yaml 복사(git 무시) — 끝나면 셋 다 지움.
5. 커밋을 사람 답마다 고르게 하려면: 커밋마다 `git show <c> | git apply --check` 를 master 바탕 임시 worktree 에서, 그리고 「1 없이 2+3」 조합으로 레시피 시험 한 번.

**How to apply:** 답 전 준비 가지·cherry-pick 용 커밋 나누기. 관련 [[feedback_prep_param_before_answer]] [[feedback_worktree_status_diff_and_venv]]
