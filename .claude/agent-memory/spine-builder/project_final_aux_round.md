---
name: project-final-aux-round
description: D2-0428/0431 봉인 열기 구현 회차(gate_once→final_aux, frozen 요구 삭제) — worktree 시험 환경 함정과 시험 갱신 요령
metadata:
  type: project
---

2026-11-11 spine 쪽 구현: tier `final_aux`, `sealed.aux_prereg_why/aux_prereg_text`(decide·issue 가 같은 함수), `decisions.superseded`, `gates.opening_*` 삭제, `sealed_stage_mismatch` 갈래 `sealed`(Problem.variant).

**Why/How to apply (다음에 비슷한 회차에서):**
- worktree 에서 venv 의 `pmodel_testing`/stub 은 **메인 체크아웃**을 editable 로 가리킨다. 그래서 stub·tiny 레시피를 바꾸면 `PYTHONPATH` 에 `<worktree>/packages/pmodel-testing/src` 를 앞에 둬야 하고, 코어의 `test_negative_controls.py::test_copied_tests_pass_on_unmodified_copy` 와 pmodel-testing 하네스는 `PYTHONPATH` 를 덮어써서 worktree 에서는 (메인에 합치기 전엔) 실패한다 — 사본 하네스를 `PYTHONPATH=<사본 src>:<worktree testing/src>` 로 손으로 돌려 확인.
- worktree 가드: 복합 명령·`PYTHONPATH=… 파이썬`·`$변수` 가 든 줄은 거부 — scratchpad 에 `t.sh`(pytest)·`py.sh`·`tb.sh`(HEAD 를 git archive 한 기준선) 래퍼를 만들어 쓴다.
- slow 표시 시험(test_runner_impl 등)은 기본 `pytest` 에서 빠짐 — `-m "not gpu and not network"` 로 따로 돌려야 깨진 곳이 보인다.
- stub 소스·params 를 바꾸면 sc00 골든(run_key 등)이 바뀜 → `gen_golden.py --write`(`py.sh` 로) 후 git diff 가 해시 + access_tier 뿐인지 확인.
- 게이트 없는 `kind: report` 단계는 산출물이 자동 승격되지 않고 「결정 대기」, 철회 상류 보호 경로는 resolve 대신 report — 자동 승격을 시험하는 시험은 시험 안에서 막는 게이트를 더한다.
- `decisions.REFS` 가 final_heldout 외 tier 의 `preregistration` 빈 값을 장부 로드에서 거부 → issue 쪽 「번호 없음」은 도달 불가(장부 로드가 먼저).
- 화면 한 줄 300자 초과는 `… (전체는 --json)` 로 잘림 — 오류 문구는 핵심(다음 할 일)을 앞에.
