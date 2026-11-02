---
name: feedback-config-leaf-move-and-group-switch
description: 설정 잎을 다른 단계 파일로 옮기거나 run 묶음을 켜고 끌 때 — 같은 키 경로로 옮기면 정체 불변, enabled_by 는 입력 풀기 전이라 묶음 스위치로 「단계 막힘」을 푼다, 기본값과 같은 값도 명시하면 run_key 가 바뀐다
metadata:
  type: feedback
---
2026-11-02 정제 판 2 빈틈(prep.md §17.28)에서 잰 것(㉠ plan_stage 전수·status sha 앞뒤):

1. **설정 잎 옮기기 = 키 경로 그대로, 파일만**: `replay.ccl_train_allowed` 를 mix.yaml → clean.yaml(최상위 `replay:` 매핑이 두 파일에 걸침 — cf2 가 허용) 로 옮기니 status sha·모든 run 계획이 바이트 같음. fx5 의 주인 판정은 「잎이 실제로 있는 파일」. 이름을 `clean.*` 로 바꾸면 cf1(기준 커밋 88d6767 잎 경로 대조)이 깨짐.
2. **enabled_by 는 consumes 를 풀기 전에 봄**(recipe.plan_stage) → 승인 안 된 입력 하나가 단계 전체를 막는 문제는 run 마다 `enabled_by: <단계>.open_groups.<묶음>` 스위치로 풂(false = 건너뜀, 입력 안 풂). enabled_by 는 파라미터가 아니라 run_key 불변. `--run <id>` 직접 지정은 forced 로 꺼진 run 도 계획(그래서 run_ids 하나씩 도는 탐침은 스위치 효과를 못 봄 — status 로 볼 것). enabled_by 는 키 하나뿐이라 sources.use 와 「그리고」 불가.
3. **enabled_by 가 없는 run 은 실행**(옛 메모 「없음=건너뜀」은 지금 코드와 다름 — `if "enabled_by" in r` 일 때만 판정).
4. **도구 기본값과 같은 값을 params_from_config 로 명시해도 run_key 가 바뀜**(spine 은 레시피가 준 params 로 키를 셈, 기본값은 안 넣음) — 산출이 아직 없는지(output/<도구>/<이름>) 먼저 확인.

**How to apply:** 되먹임(fx5) 고칠 때는 1, 단계 막힘은 2, 새 설정 키 배선 전에 4. 새 키는 cf1 `NEW_KEYS_SINCE_BASE`(시험 담당 몫). 관련 [[feedback-closure-edge-and-wiring-traps]], [[feedback-config-value-frozen-by-split-test]], [[feedback-multi-tool-line-spine-gaps]].
