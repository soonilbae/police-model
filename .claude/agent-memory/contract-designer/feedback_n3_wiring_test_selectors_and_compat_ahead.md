---
name: feedback-n3-wiring-test-selectors-and-compat-ahead
description: 기존 도구에 새 명령 단계를 배선할 때 — 레시피 시험이 도구 이름만으로 단계를 골라 깨짐, 닫힌 목록은 도구 시험이 글자대로 고정, 판 올림 전에 돌 명령은 [compat] 에 미리, 「우리 끝점」 지시도 tool.toml network 부터
metadata:
  type: feedback
---
2026-12-03 N3 응답 분포 축 배선(N3-w — respgen selfrw·selfgen, mix sft-pick·sft-overlay 실단계)에서 걸린 것.

1. **레시피 시험이 `tool == "respgen"` 만으로 단계를 고른다**(test_recipe_rw_mix_wiring `respgen_stages`) → selfrw·selfgen 단계를 더하자 23 건 실패(KeyError records/rewritten · 「run 하나여야 함」). 선언으로는 못 피함 — `and command == "rewrite"` 한 줄을 임시로 넣어 나머지 33 통과를 확인하고 되돌린 뒤 test-engineer 목록으로. 새 명령 배선 전에 `grep 'tool") == "<도구>"' packages/pmodel-testing/tests` 부터.
2. **types.toml 닫힌 목록에 값을 더하면 도구 시험이 깨진다**(tools/respgen/tests/test_srw_sg_contract.py::test_closed_reasons 가 목록을 글자대로) → 계약 문서에만 새 값을 적고, types 목록·생산자 상수·시험은 구현 회차가 한 커밋으로. types 에는 예고 주석만.
3. **판 올림 계약을 낼 때, 사슬이 그 전에 돌릴 명령은 `[compat] commands` 에 미리 넣으라고 명세**(respgen 판 4 → selfgen, mix 판 13 → sft-pick) — 안 그러면 구현 커밋 순간 먼저 만든 승인 산출이 「도구 바뀜」 낡음. 규칙이 바뀌는 명령(selfrw)은 반대로 「판 올림 뒤에만 돌림」을 레시피 머리 주석에.
4. 지시서가 「우리 vLLM 끝점 — network_stages 상시 승인」이라 해도 respgen 은 `network = false`(장마다 루프백 엔진) → network_stages 불필요. 지시 전제를 tool.toml 로 먼저 확인.
5. 「되새김 0」 같은 갈래 정의 값도 run 에 리터럴 자리가 없어 config 잎(`sft.selfrw.replay_share_rewrite_only: 0.0`)으로 — 쓰지 않는 파라미터(비중 표)는 넘기지 않아 열쇠를 까닭 없이 묶지 않음.
6. 장부 번호는 조율자가 적으므로 설정·레시피 주석에 미기록 번호(D2-09xx)를 미리 쓰지 않음 — 회차 이름(N3-w)으로.

**How to apply:** 기존 도구의 새 명령을 실단계로 푸는 배선 회차마다. 관련 [[feedback-same-sample-overlay-and-compat-gaps]] [[feedback-wiring-new-run-pitfalls]] [[feedback-recipe-literal-params-each-model-split]] [[feedback-selfgen-pool-and-report-traps]]
