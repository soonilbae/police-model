---
name: eval-leakprint-ev-leak
description: eval EV-leak(leakprint 지문 목록) 회차 — 역할 suites 충돌로 dev 재사용, near_dup 은 색인 resolved params, 개발 묶음 지문 접기 문제, 실데이터 suite 열람은 권한 분류기가 막음
metadata:
  type: project
---

2026-12-04 eval `leakprint`(계약 eval.md §48, 구현 기록 §49) 구현. 커밋 안 함(조율자 몫).

- spine 은 `[[consumes]]` 역할 하나 = 타입 하나(spec.load_tool 역할 중복 거부, recipe 가 입력 타입 is_a 대조). 계약의 입력 이름 `suites` 는 이미 trainblock held_suite → probe 의 `dev`(eval_suite·봉인 거부)를 함께 씀 — 계약 보완 요청으로 보고.
- `M.read_resolved_config` 는 `{rules_version, tool, command, body}` — params 는 `body["params"]`(처음에 틀려 near_dup 없음 오류).
- pbench 개발 묶음은 지문 필요 기출의 질문 앞에 지문을 접음(devsuite fold_context) → 열린 몫 지문이 봉인 쪽(접기 전 질문)과 다른 대조 글. 계약 보완 ③ 으로 보고(선택지: 그대로·qa_jsonl 셋째 입력·두 줄).
- 봉인 쪽 eval_ref 는 sha(`record:`+id), 계약 문안은 sha(id) — 열린 몫은 문안대로.
- 실제 output/pbench 묶음의 suite.json 머리 읽기도 자동 권한 분류기가 거부함(봉인·개발 기출 규칙). measures.json·manifest·_versions 만 봄.
- 함께 작업하던 respgen 회차가 types.toml/tool.toml 을 고치는 중이면 pmodel status 가 잠깐 recipe_invalid — 다시 돌리면 통과.

**How to apply:** mix MX-ndb·respgen qverify 가 이 목록을 받을 때 몫 이름·checks 이름은 §49.2 그대로. 레시피 배선 회차는 consumes 키가 `dev`·`near_index`. [[report-dont-fix-contracts]] [[contract-literal-over-interpretation]]
