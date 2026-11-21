---
name: feedback-config-value-frozen-by-split-test
description: config.yaml 값을 바꾸기 전에 — 실행 열쇠·status 가 그대로여도 설정 나누기 시험(test_p1_close_te cf1)이 모든 옛 키 값 = git HEAD 단일 파일 값을 단언해 실패한다
metadata:
  type: feedback
---
config 값 하나(예: sources.use.doaj true→false)를 바꾸면, run 이 주석이라 run_key·`pmodel status --json` 이 바이트까지 같아도
`packages/pmodel-testing/tests/test_p1_close_te.py::test_cf1_the_only_keys_added_since_the_single_file_are_the_declared_ones...` 가 실패한다
(나누기 전 HEAD 의 단일 config.yaml 잎 값과 지금 잎 값이 모두 같아야 함).

**Why:** 2026-11-01 P1 마감 정리에서 D2-0280 ①(DOAJ 를 P1 에서 뺌)을 값으로 옮기려다 걸림 — status 전후 비교만으로는 못 잡는다.

**How to apply:** 값 변경 지시를 받으면 status 비교와 함께 이 시험을 먼저 돌린다. 실패하면 값을 되돌리고 「값 변경 = 시험 기준선(HEAD 비교) 갱신 필요 — test-engineer 몫, 커밋 뒤에는 기준선이 바뀌어 자연 해소」로 보고. [[feedback_wiring_new_run_pitfalls]] 의 NEW_KEYS_SINCE_HEAD 와 같은 시험.

**갱신 2026-11-21(D2-0603)**: 조율자가 「설정 바꾸면 시험 선언 집합 갱신」을 지시하면 contract-designer 가 직접 `CHANGED_VALUES_SINCE_BASE` 에 키 한 줄(결정 번호·옛→새 값·「어느 run 도 안 읽음」 주석)을 더하고 `pytest test_p1_close_te.py -k cf1`(약 8초)로 확인한다. 이미 선언된 키(예: sft.mix.police_share_min)의 값을 또 바꾸면 줄 추가 없이 통과 — 주석만 보강.
