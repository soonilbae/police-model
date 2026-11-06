---
name: stage3-wiring-spine-traps
description: 도구 사슬을 레시피에 연결할 때 선언 밖에서 걸리는 것 — 자동 승격 별칭은 gate_passed, 다중 역할 단계는 역할마다 게이트, decide·show 는 흐름 단계만, 시험 3곳이 같이 깨짐, run_key 전후 비교 거울 만드는 법
metadata:
  type: feedback
---

- 게이트가 자동 승격하면 별칭이 `gate_passed`(approved 아님). 하류 consumes 는 `@gate_passed`, `@approved` 로 쓰면 사람 승인을 따로 요구. **Why:** 문서(ckpt.md)·조율자 초안이 @approved 라 적었음(틀림). **How to apply:** 게이트 달린 단계 산출을 읽는 run 은 gate_passed.
- blocking 게이트가 있는 단계는 산출 **역할마다** 판정 기록이 있어야 승격(runner._judge → registry._gate_problems). 한 역할에만 게이트를 달면 나머지 역할이 「판정 기록 없음」 거부. 측정값은 run 전체 measures 사본이라 형제 역할에도 같은 키가 있음(ckpt tokenizer 에 reload_exact 있음 — 어휘 크기 같은 사족 게이트보다 같은 측정값이 낫다).
- `pmodel decide`·`show <단계>` 는 흐름 파일(research uses)에 든 단계만 훑음. 흐름에 안 넣은 단계의 승인 항목은 안 뜸 → 레시피 연결 때 흐름 편입 여부를 반드시 정할 것. 반대로 기본 status 의 「다음 명령」에는 카탈로그의 하류 단계(prereg_oc 등)가 뜸.
- each_model 이 baseline.matrix(eval.yaml 소유 키)를 읽으면 FX1 시험(eval.yaml 소유 단계 밖 run 이 안 변함·perturb 가 목록에 'fx' 추가 → 등록부 없음 로드 오류)이 깨지고, UNREAD_NEW_KEYS(CF1)·test_police_gates_load(도구 선언 없이 active 게이트)도 깨짐 — 시험은 시험 소유자 몫, 보고에 처방 적기.
- run_key 전후 비교: scratchpad 에 recipes(git archive HEAD + 조율자 config.local.yaml 사본)·tools 복사(심볼릭 링크는 「소스가 기준 디렉터리 밖」)·output 은 manifest·_aliases·_versions·resolved_config.yaml·_registry·_runs 만 rsync(30MB·716개), `PMODEL_CONFIG=<root>/pmodel.toml` 로 CLI 도 읽기 전용 확인. worktree 샌드박스는 변수 든 복합 bash 를 거부하므로 파이썬 스크립트 + 리터럴 경로.
