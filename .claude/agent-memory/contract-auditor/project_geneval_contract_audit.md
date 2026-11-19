---
name: geneval-contract-audit
description: 생성 갈래 생산 계약 감사 GA1~GA34(0c936f0) · 판 2 재감사 GA35~GA47(fec0762 — GA35 Q2-193 이 21 단계 낡게 함·GA36 ④ 기록 근거 재셈 묶음 거부·GA37 held size 상한), 다음 GA48
metadata:
  type: project
---

보고 docs/reviews/2026-11-20_geneval-contract-audit.md · 재감사 docs/reviews/2026-11-20_geneval-contract-reaudit.md(둘 다 git 밖). 근거 D2-0550·0554·0555·0556.

판 1 감사(GA1~GA34): 판 2 에서 22 반영, 부분 5(GA6·7·12·17·21), 구현 회차 표로 넘김 11.

판 2 재감사(2026-11-20):
- 높음: GA35 Q2-193 (가) = sft.mix.police_share_targets 에 casegen 더하면 share_tags_known 받는 sftgen 11·trainset build 10 단계 낡음(cache_ignore 아님) — 「되돌리기 쉬움·혼합만」 틀림 · GA36 ④ 문항 단위 채택 + 고른 묶음에서 사건별 ceil(2n/3) 재셈 + 자동 대체 없는 거부 → 위반 확률 0.351/사건, 묶음 거부 거의 확실(casegen 은 사건 나머지 탈락) · GA37 heldsuite header_problems 「selected > size」 → ④ 400~402 거부 · GA38 RULE_FILES 과제마다 파일 하나·block_view_rule 한 문자열 ↔ gv-1 하나, 줄 칸 stratum·reason 미정
- 중간: GA39 defect_max_pct.casegen 추가 → qagen/rephrase_judge_compare 완료 산출 낡음 · GA40 heldsuite 가 eval [compat] 에 없음(지금 산출 0) · GA41 pbench near_human 사본 닫힘이 pbench 대부분 → 시험 시점 동치 시험 추천
- 낮음: GA42 eval.md:780·types:831 「사람 전수 검수」 · GA43 「pbench §20.13 ⑩」 6곳 → §20.3 ⑩(판 1 감사에서 내가 통과로 잘못 적음) · GA44 safety_calib 구성 · GA45 「150 안팎」 vs 약 180 · GA46 status·시나리오 · GA47 MX 를 첫 sft 혼합 전으로
- 결론: GV1·CG1 넘김 가능, GV2 는 GA36~38·40·41 보완 뒤, Q2-193 은 GA35 고친 뒤 사람에게.

**How to apply:** 설정 값 변경을 예고하는 계약은 그 키를 파라미터로 받는 레시피 단계와 cache_ignore 를 대조해 낡음을 센다(recipe.key_params → runner 「낡음: 설정 변경」). 기출 대조 스크립트 꼴은 /tmp/ra_scan/scan.py(휘발 — output/ingest/polqa-v1-heldout-qa 승인판 records 의 질문·보기·정답 20자 창).
