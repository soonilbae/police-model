---
name: feedback-eval-item-marks-without-sealed
description: 봉인 평가 문항에 하위 점수 표지를 붙일 때 — 묶음엔 원천 칸이 없고 봉인 열기는 단계 하나라, 반입 기록에서 id·표지만 낸 뒤 evaluate 가 id 로 잇는다
metadata:
  type: feedback
---

봉인 묶음(pbench)을 고치지 않고 평가 문항에 표지(사례 꼴·유형 등)를 붙일 때는 **반입 산출(ingest qa_jsonl)에서 id·표지만 내는 별도 산출**을 만들고 evaluate 가 문항 id 로 잇는다(2026-11-16 eval.md §18, D2-0500).

**Why:** ① types `eval_suite` 문항에는 원천 칸(`metadata.src.*`·`metadata.subset`)이 없어 묶음 본문만으로는 원천 칸 판정자를 못 씀 ② 봉인 tier 를 여는 단계는 tier 마다 하나(최종 report 단계 — spine §5.7)라 봉인 묶음을 읽는 표지 단계를 따로 둘 수 없음 ③ 묶음 문항 id = 원천 기록 id(`qa:<원천>:<경로>:<n>`)라 이음이 결정적. 사람 확인 시트는 열린 tier(easy·main) 묶음만 pool 로 받게 해서 봉인 글이 새지 않게 함.

**How to apply:** 기출(polqa_v1)은 원천이 `metadata.src.type2`(PRECEDENT·STATUTE·DOCTRINE·APPLY — 출제 근거 종류, 꼴 아님)와 `type1`(SB_NEG 등)을 적어 둠 — 「기억/적용」류 표지는 이 칸이 판정자. 기출 2022~2025 의 열린 몫은 `suite-tune-v0`·`suite-tune-pool-v0`(805, 최종 보조 1,000 제외). 한글 「갑·을·병·정+조사」 정규식은 「그 정(情)을 알면서」에 걸려 못 씀. 하위 점수 구간은 Wilson(0/1 필요) → 순환 채점이면 엄격 정오로. 관련 [[feedback-rule-criteria-from-source-fields]] [[feedback-sealed-inputs-and-self-ref-loops]]
