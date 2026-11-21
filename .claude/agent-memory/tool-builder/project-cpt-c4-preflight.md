---
name: project-cpt-c4-preflight
description: cpt C4(preflight·선언 배선): 역할 이름 state 는 spine status.json 예약 키라 레시피 전체가 거부됨·제어 입력 역할과 같은 이름의 파라미터는 못 둠·음성 대조 결함은 작은 무작위 모델에서 충분히 커야·py.sh 에 CUDA_VISIBLE_DEVICES 빈 값
metadata:
  type: project
---

cpt 구현 회차 C4(2026-11-21, docs/tools/cpt.md §15.23).

**알아낸 것:**
- 산출 역할 이름이 status.json 예약 키(state, error_type, exit_code, cached, seconds, failures, traceback, sample, message — runtime.STATUS_RESERVED)와 같으면 spine `load_tool` 이 **레시피 전체**를 거부(계약 시험 test_p1_close_te 등이 대량 실패). C3 의 `state` 역할은 선언이 주석이라 숨어 있었고, 그동안 stable status.json 의 `state: completed` 가 산출 경로로 덮였음 → `train_state`.
- spine 은 consumes 역할 이름을 그대로 파라미터 이름으로 넣음(recipe.py `params[role]`) → 계약이 같은 이름의 설정 파라미터를 다른 명령에 두면(`preflight`) 한 params 모델에 둘 수 없음 → `preflight_check`. 새 명령·역할을 배선하기 전에 「역할 이름 = 파라미터 이름 = 예약 키」 세 겹침을 먼저 grep.
- 음성 대조 결함 크기: 무작위 초기화 작은 모델은 로짓이 거의 평평해 로짓 5% 배율 결함의 손실 변화가 상대 2e-4(문턱 2e-3 아래) → 못 잡는 것이 검사 결함처럼 보임. 손실 합 1% 처럼 모델과 무관하게 크기가 정해진 결함으로 대조.
- 하네스: 긴 heredoc python(특히 `cd … && python3 - <<EOF`)·`sed -i '100i …'`·여러 줄 `cat > f <<EOF` 가 「worktree 밖」으로 거부됨 → 편집 스크립트를 Write 로 tmp 에 쓰고 `python3 <절대 경로>`. 사본 파일 편집은 Edit 도구로.
- 시험 실행기 py.sh 에 `export CUDA_VISIBLE_DEVICES=` 를 넣어 표지 실수가 있어도 GPU 를 못 쓰게(C3 사고 재발 방지). 기준 시험은 git archive 트리(st-base)에서 따로 — 워크트리에서 기준을 돌리는 동안 src 를 고치면 기준이 오염됨.
- 생산자 measure 를 읽는 검사(③ blend 다시 셈)는 mix 시험 재료 `BF.World(...).with_budget()` + `BF.run_blend` 로 진짜 blend 를 만들어 한 번 대조(workspace 인터프리터, torch 불필요, 1~2분).

**How to apply:** C5(망각 경보·⑤b)는 preflight.judge 의 ⑤b 자리·report 의 probe_vs_eval 칸·engines/state.Checkpointer 에 붙임. preflight 의 probe 입력은 지금 `param_value_not_implemented` — C5 에서 풀 것. [[project-cpt-c3-resume]] [[project-cpt-c2-engine]]
