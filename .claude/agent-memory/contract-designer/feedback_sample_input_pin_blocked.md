---
name: feedback-sample-input-pin-blocked
description: 표본 산출(시범 시트 등)을 `@v<N>` 판 고정으로 전체 run 에 넣는 배선은 spine 이 막는다(input_is_sample) — 표본 실행도 @v<N> 보다 같은 base_key 마지막 표본을 먼저 고름
metadata:
  type: feedback
---
2026-11-28 EJ1-w(examgen.md §20.9 ③)에서 ㉠ 확인.

1. **전체 run 은 표본 산출을 어떤 참조로도 못 받음** — `resolver.resolve` 의 `sample_input_problem` 은 판 고정 `@v<N>` 에도 걸림(예외 자리 없음). 계약이 「표본이라 승인 별칭 없음 → @v<N> 고정」이라 적어도 전체 run 이면 status 「막힘: input_is_sample」.
2. **도구 로더의 `consumer_is_sample=True` 는 spine 계획을 못 넘김** — 도구가 받아도 spine 이 먼저 거부. 그러니 그런 단계는 `--limit` 표본 실행이어야 하고, 도구가 `limit` 을 거부(`params.not_accepted`)하면 두 길 다 막힘 → 도구 계약 정정(「limit 받되 범위는 안 줄임 · 표본 표지만」)이 최소 수정.
3. **표본 실행의 입력 풀이**(`recipe._input`→`_sample_find`)는 같은 base_key 의 마지막 완료 표본 attempt 를 `@v<N>` 보다 **먼저** 고름 — 새 시범을 돌리면 판 고정 입력이 조용히 바뀔 수 있음(도구의 행 집합 대조가 있어야 멈춤).
4. 앞 기억 [[feedback-exam-wiring-gate-and-closed-list]] 5 「시범 뒤 @v<N> 고정으로 전체 열기」는 이 때문에 **틀림** — trainset_exam_gen_<원천> 주석도 같은 결함.

**How to apply:** 표본 산출을 하류 전체 run 에 잇는 배선을 짜기 전에 `plan_stage(limit=None)` 로 직접 계획해 input_is_sample 을 확인하고, 표본 실행으로 갈 때는 도구 precheck 가 `limit` 을 받는지 grep. 관련 [[feedback-closure-edge-and-wiring-traps]]
