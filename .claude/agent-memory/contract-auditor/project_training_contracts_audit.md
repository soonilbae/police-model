---
name: project-training-contracts-audit
description: 2026-11-21 학습 계약 묶음(two-lines 판 3·sft S0·cpt LoRA·respgen·eval §27~30·trainset §20, D2-0579~0596) 감사 TC1~TC17, 다음 TC18
metadata:
  type: project
---
2026-11-21 감사(보고서 docs/reviews/2026-11-21_training-contracts-audit.md — git 밖). 결론: S1 은 TC2 고친 뒤, C-lora 는 TC5 결정 뒤 넘겨도 됨.
- TC1 C 멈춤 기준: 사람 결정 D2-0579 [5](분석 §9 (가) = 생성 채점)를 sft.md §8.1 이 보기 우도로 바꿈, sft.yaml 「읽는 쪽 확정」(Q2-225 열림)
- TC2 다턴 이중 대조 ㉠: Qwen3 틀은 앞 assistant 턴에 빈 생각 구간 없음 → 접두 차분 실패 mask_mismatch
- TC3 alarm(eval_points_share)·pilot_gate cache_ignore 인데 measures 를 바꿈(D2-0595 교훈 반복)
- TC4 edges.pilot_same 열쇠에 seed 포함 ↔ 파일럿 1 + 본 시드 둘
- TC5 LoRA 모듈 자리 cpt §15.24(도구 안) ↔ sft §17(pmodel-train)
- TC6 deploy_candidates 에 B1+RL 갈래 이름 없음 · TC7 짧은 B0 전체 행 없음 · TC8 판 3 잔재(시드 하나·Gemma 후보 줄) · TC9 사용자시나리오 §14·status.md 낡음 · TC10 14B 기반 반입 경로 없음 · TC11 학습 곡선이 되새김0 으로 옮겨짐 · TC12~17 낮음
㉠ 재계산 일치: cpt §15.11a·sft §18 시간·respgen 규모·probe 9,155. 꼬리 사본 세 곳 같음.
**How to apply:** 재감사가 TC 번호로 오면 바뀐 축만. pmodel status --json 은 5분 넘어 미실행 — 다음엔 run_in_background 로 일찍 띄울 것. 계약 시험 전체는 10분 넘음 — 파일을 골라 돌림.
