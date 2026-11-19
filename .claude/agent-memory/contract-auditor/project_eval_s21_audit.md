---
name: eval-s21-audit
description: 2026-11-19 eval.md §21 감사 S1~S18 + 재감사(0a45a22) S19~S27 — S19 판 고정 검사가 trainset 의 없는 부모를 봄, 다음 번호 S28
metadata:
  type: project
---

eval.md §21(커밋 2866684 — trainblock·heldsuite·heldeval) 감사, 보고 docs/reviews/2026-11-19_eval-s21-audit.md(.gitignore `reviews/` 명시 제외라 커밋 안 됨 — docs/reviews 는 추적 0 개, 강제 추가하지 않음).

- S1 높음: D2-0545 가 Q2-185~188 닫았는데 open.md·eval.md 850/859/951/953/981/990/1008·eval.yaml 주석이 열린 것으로 둠
- S2 높음: bench-koifeval-qa 342 기록 전부 prompt.question=null(instruction 칸) → trainblock 열쇠 0, 조용히 통과
- S3 높음: mix 대조 재료 = meta.qa 뿐 → meta.qa 없는 일반 SFT·외부 선호 쌍엔 차단 미도달
- S4 높음: trainset calc_gate 는 calc_sheet 입력 필수 — heldsuite 소비 목록에 없음
- S5 중: license_objection_60d 는 시트에서 빠져 채택 불가 → 15 규칙·최대 600(문안 16×40=640)
- S6 중: aihub-admin-qa 는 id-registry-v01 부모 아님 → 일반형 registry_qa_lineage 가 거부
- S7 중: calc_train 한 역할 두 타입(sft_jsonl·rl_tasks) — spine 거부
- S8 법령 근거 찾기 group_id 미정 · S9 재료 @approved(보존 목록만 @v2) · S10 KoBBQ 고유 질문 518/78,848 과잉 차단 · S11 suites 폐포 없음 · S12 보조 1,000 닫힘이 plan 224·verdict 174 미반영 · S13 §21 수용 시험 없음 · S14 OWNER_STAGES · S15~S18 낮음
- 결론: 계약 보완(1~4) 뒤 구현 회차. 후속: D2-0546(생성 평가 문항 근접 중복)·D2-0547(짝 학습 데이터 있는 벤치만)이 §21 재점검 요구.

- **재감사(커밋 0a45a22, 보고 docs/reviews/2026-11-19_eval-s21-reaudit.md)**: S1~S18 해소 확인(S4·S6 은 판정 재료만 S19 로 남음). 새 지적:
  - S19 높음: `inputs.law_train_pin`·`inputs.calc_sheet_pin` 이 trainset 산출 parents 의 registry_final·calc_sheet 를 보는데 trainset 은 그 둘을 부모로 안 둠(GE161) — 값은 resolved_config.yaml 입력 참조에만. 선례 mix `inputs.producer_config_same`
  - S20 중 HAE-RAE: D2-0548 「반드시」 ↔ D2-0549 반입 대기 목록·sources.toml 없음 · S21 중 보완 회차 설계 범위 결정 장부 행 없음 · S22 중 D2-0549 벤치 틀 학습 금지 장치가 정확 일치뿐
  - S23 near_covered 목록 mix↔eval 다름(pairs_external·blend derived) · S24 bm-1 「rl prompt」(실제 messages)·blend 범위·measure 이름 · S25 대화형 첫 발화만 · S26 흔한 질문 실측(KoBBQ 518/518, 기출 126 은 v0.1 에 이미) · S27 gennear 두 시점 run 하나
  - 결론: S19 고친 뒤 H1. 후속: D2-0550(생성 평가 3갈래)·D2-0551(백서 학습 편입)이 §21.5·gen_suites 갱신 요구
  - 요령: `pmodel status --json` 은 280초 넘게 걸림 — 백그라운드로 돌릴 것

**Why:** 조율자 재감사는 「바뀐 축만」 + 번호로 온다.
**How to apply:** 재감사 때 S 번호 대조, 새 지적은 S19 부터. 관련 [[project_d2_0506_wiring_audit]] [[project_mix_v7_audit]].
