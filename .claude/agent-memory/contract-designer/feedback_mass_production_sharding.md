---
name: feedback-mass-production-sharding
description: 생성 대량 생산(수만 청크) 계약 함정 — 양 손잡이 진단·rel-1 모집단·샤드 배선(spine 제약)·커밋 창 (QG-mass 2026-12-05)
metadata:
  type: feedback
---
1. 「양을 올려라」 전에 깔때기를 ㉠ 로 갈라 볼 것: 확인 run 은 계획 상한 6 에 13/18 청크가 닿았지만, 「사실당 꼴 2」는 설정일 뿐 실현 1.15(코드 후보 없는 사실 = span_q 한 꼴) — 꼴 수는 규칙 문제라 양 설정으로 못 올림.
2. 계획 호출은 전용 상한이 없음(max_tokens = think_max_new) · 보이는 글 사실당 약 120 토큰 → 상한을 올리면 생각이 먼저 잘림. 코드 안 바꾸려면 think_max_new 와 engine_max_model_len 을 같이 올려 프롬프트 한도(문맥 − think_max_new)를 그대로 지킴.
3. 「경찰 직접 법령」 = mix rel-1 등급(core_law·police_law·police_admrul) — chunk sample 의 police_ministries(경찰청 소관) 거름은 형법 같은 법무부 소관 핵심 법령을 빠뜨림. 등급 판정은 mix relmix.Grader 사본으로, 덩이 cpt.relevance_pilot.relevance(끝난 시범이 읽어 바뀌지 않는 잎).
4. 샤드 배선 spine 제약: qverify each_model → 샤드마다 단계 · 레시피 리터럴 없음 → shard_index 는 설정 표 · 목록은 @v<N> 판 고정(목록 단계가 낡아도 샤드 열쇠 불변) · 목록 증가로 샤드가 바뀌지 않게 파동 목록은 고정, 새 청크는 다음 파동(앞 목록 제외).
5. respgen 은 run 중 커밋 금지(§35.20) → 몇 주 생산이면 샤드(약 하루) 사이가 커밋 창 · 그 커밋은 [compat] 골든 필수 · 생산이 읽는 잎(설정·서빙) 동결.
6. 생산 설정 정본 = 소표본이 읽은 덩이를 생산이 그대로 읽음(사본 없음) — 바꾸면 새 덩이 + 새 소표본.

**Why:** QG-mass 계약 회차에서 산출·코드 실측으로 드러남(문안대로 「상한만 올림」이면 계획 잘림·모집단 어긋남이 났음).
**How to apply:** 대량 생성·샤드 계약, 양 목표(1:1) 설정 때. 관련 [[feedback_qgen_multi_command_traps]] [[feedback_serving_bench_and_method_compare]] [[feedback_cost_unit_denominator]]
