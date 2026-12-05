---
name: feedback-qg-tally-sample-wiring
description: 묶음 집계 명령(qg-tally)을 샤드 아닌 소표본에 배선할 때 함정 — scope all 은 샤드 표지 없어 거부, 같은 후보의 짝 검증들을 verified 에 넣으면 겹쳐 셈, 선택 입력은 run 둘로
metadata:
  type: feedback
---
1. **소표본 청크엔 `select.shard` 표지가 없음** → qg-tally `scope: all` 이면 사후 검사 tally.partition 이 거부 — 소표본은 `upto`(설정 잎 `qa.gen.qty.tally_scope` — 레시피에 리터럴 자리가 없음).
2. **같은 후보를 판정한 짝 검증(ⓐ 기존판·ⓑ 반복·ⓒ 신규판)을 verified 에 함께 넣지 말 것** — 샤드가 아니라 청크·채택을 세 번 셈(inputs.tally_unique 는 content_id 만 봐서 못 잡음). 계약이 가리킨 출처 하나(ⓐ)만.
3. **반입(inspections) 매칭은 target_content_id == verified content_id** — 판 3 반입의 대상이 ⓒ 면 ⓐ 줄의 유효 채택 수는 null, 포괄·quality_base 는 대상과 무관하게 읽힘.
4. **선택 입력이 아직 안 생긴 산출(스위치로 꺼진 반입)이면 run 둘**: 반입 없는 run(지금 돌 수 있음) + 반입 있는 run(enabled_by 같은 스위치) — consumes 에 없는 산출을 넣으면 run 전체가 막힘.
5. **by_source 키 = 레코드 source 이름**(law · admrul · police_manual · police_textbook …) — 층 이름(admrule · manual)이 아님. 끝난 산출 measure 로 ㉠ 확인.
6. `pmodel` 은 PATH 에 없음 → `.venv/bin/pmodel`. 파라미터 확인은 load_bundle + cfg_get + 도구 validate 직접 호출(몇 초), `pmodel run --precheck-only` 는 run 금지 지시에 걸리므로 쓰지 않음.

**Why:** 2026-12-05 D2-1297 배선 회차에서 지시가 「verified = 셋 중 계약상 맞는 것」으로 왔고, 셋 다 넣거나 all 을 썼으면 돌릴 때 틀린 표나 거부가 났음.
**How to apply:** 파동 샤드 집계(qg_tally_mass_w1)·다른 묶음 집계 명령 배선 때. 관련 [[feedback_qty_wiring_filter_values]] [[feedback_mass_production_sharding]] [[feedback_wiring_new_run_pitfalls]]
