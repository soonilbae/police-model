---
name: project-plan-audit
description: 계획 정합 감사 계열(work/reviews/2026-10-23_plan-audit/) — 2026-10-23 최종 재감사(consistency-final.md): H/M/L·RH·CH·CM·CL 39건 풀림, 새 N1~N13(N1 높음 +생성 채택과 판정 효력)
metadata:
  type: project
---
2026-10-23 최종 재감사(사람 결정 16건 → 장부 D2-0162~0165 반영 뒤). 보고서 `work/reviews/2026-10-23_plan-audit/consistency-final.md`.
풀림 39: H1~H7, M1~M3·M5~M15, L1~L9, RH1·RH2, CH1, CM1·CM2, CL1·CL2·CL3·CL5. 넘김 M4(게시판 25번 ③ spine.md·코드 주석 「잠정」). 남음 L10(Q2-019 「P0 닫음」)·CL4(task-P0-spine-2.md:16, 의도 유지).
기계 확인 ㉠: 장부 165행 중복·결번 0, Q2 표 25행, threshold_ref 12/12, 대체 표시 16행, 지운 키 넷 참조 0, 예산표 재계산 일치.

새 지적:
- N1(높음) +생성 「이기면 최종 모델·본 CPT 에 넣음」(D2-0162 ②, 계획 :229) ↔ 판정은 생성 없는 B1 만, 2차 사전 등록에 채택 규칙 없음 — 사람 결정 필요
- N2 fixed_across_arms 에 sft_data ↔ +생성은 SFT 생성 문항(domain_doc_qa uses sft·rl)
- N3 P7.5 2주 ↔ 파일럿 GPU 일수(상한 4.0B 면 8B 13.3일·9B 14.4일, SFT 전)
- N4 재현 모델(other-family) 학습의 연산·일정 행 없음
- N5 data-plan:48 「판단 불가」 정정 표시 없음 / N6 status:9 「2회차 진행 중」 ↔ HANDOFF 19번 완료
- 낮음 N7 Q2-109 가 계획 §9(「둘」)·연구 계획 §7·예산표 §2.1·장부에 없음 / N8 CH1 잔재(research-plan:85, config :725, stop-rule.md:3) / N9 D2-0096 ①③·D2-0117 ② 대체 표시 없음 / N10 계획 :147 핵심 5종 ↔ 7종 / N11 research-plan:84 「9B 에서」 / N12 epochs_max 흐름 매핑 / N13 corpus-review:290
**How to apply:** 다음 확인 감사가 N 번호로 오면 이 목록 기준으로 바뀐 축만 본다. spine 계열 R1~R13·F1~F6 은 [[project-last-audit]].

## 2026-10-23 확인 감사(D2-0166 반영 뒤 — 바뀐 축만)
N2~N13·L10·CL4 풀림(예산표 재계산 ㉠ 전부 일치, 장부 166행 중복·결번 0). 새 지적 P1~P8:
- P1(중간) status.md:123 「2회차 마무리(진행 중)」 ↔ :10 「2회차 끝」(N6 잔재)
- P2 research-plan :56·:59·:77 「9B 에서」 남음(N11 같은 개념)
- P3 arm_changes 머리 주석·설계 :593 「대리 기준과만 견줌」 ↔ rephrase_full_replace.compare_to: with_generated
- P4 compare_to 예약어 same_model_closed_book 이 어휘 목록에 없음 / P5 B1p 주장 둘(B1 대비·B0 대비) ↔ compare_to 하나
- P6 계획 §5 「+1주」(9B +1.5주·[추정] 빠짐)·「+1.5~2.5주」 복제 — 예산표가 정본
- P7 data-plan:408 P3 완료 조건 7종 고정 정정 표시 없음, status:124·HANDOFF 22 「핵심 5종 반입」 ↔ 계획 P1 7종 반입
- P8 HANDOFF 작업 기록에 D2-0166 회차 행 없음
