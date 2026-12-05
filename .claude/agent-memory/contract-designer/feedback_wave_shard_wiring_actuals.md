---
name: feedback-wave-shard-wiring-actuals
description: 파동 샤드 생산을 실단계로 배선할 때(QG-w1 2026-12-05) 확인한 사실 — 아직 없는 목록 @v1 고정은 status 「장부에 없는 판」 막힘으로 무해, 흐름은 research(닫힌 7값), 판정 자리는 스위치로 끈 단계, 검증 셋 시간
metadata:
  type: feedback
---
1. 샤드 단계가 아직 없는 목록을 `@v1` 로 고정해도 status 는 「막힘: 장부에 없는 판: v1」뿐 — 시험·낡음 영향 없음. 대신 목록을 `--limit` 로 돌리면 v1 이 표본이 되므로 레시피 주석·계약에 금지를 적는다([[feedback-cpt-wiring-version-pin-and-arm-copies]]).
2. 새 흐름 파일은 못 만든다 — `project.flow` 가 config 닫힌 값 7개. 생산 단계도 research 흐름 uses 에 등록.
3. 「판정 규칙 판은 나중에」인 단계는 기존 판정 단계와 params 글자 그대로(판 2 자리) + 새 스위치(enabled_by false, 열쇠 밖)로 선언 — 돈 적 없는 단계라 나중에 params 를 고쳐도 낡음 없음. 집계(qg-tally all)도 같은 스위치.
4. K 를 목록 크기 어림으로 고정할 때 범위(예 22,001~24,000)를 적고, 범위 밖은 도구가 막는 자리(shard_out_of_range · tally.partition)를 함께 적는다.
5. doc_head 같은 표본 단계 파라미터를 생산 목록에 옮기기 전 쓰는 곳 grep — doc_head 는 KCI 출처 표지만 씀(qgsource).
6. 검증 셋 시간 ㉠: `pmodel status --json` 39초 · 계약 시험(test_contract_*·recipe_*·dialect·vocab·p0_contract)+chunk+respgen 시험 4,125건 6분 30초. 풀린 파라미터 대조 = `load_bundle(config.load_settings(root))` + `cfg_get`, each_model 단계의 run id 는 판정자 이름(gpt-oss-120b)으로 펼쳐져 있음.

**How to apply:** 파동 2 이후 · 다른 대량 생산 샤드 배선 때. 관련 [[feedback-mass-production-sharding]] [[feedback-qg-tally-sample-wiring]] [[feedback-vx0-wiring-partial-and-insp-rules]]
