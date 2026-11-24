---
name: project-q4b-wiring-audit
description: 2026-11-23 4B 현재 서버 전 과정 배선 묶음(D2-0635~0645) 감사 QW1~QW12 — QW1 CPT 출발 sft 점검 짝 config.json 바이트 불일치, QW2 respgen 열쇠에 등록부 통째, 다음 QW13
metadata:
  type: project
---
2026-11-23 감사(보고서 docs/reviews/2026-11-23_q4b-wiring-audit.md — git 밖). 결론: GPU 전에 막는 것 QW1·QW2(+QW3 계약 판단).
- QW1 sft edges.preflight_same 모양 칸 = init config.json 바이트 sha — cpt save_pretrained(transformers 5.19.0) ↔ 반입 HF(4.51.0) → CPT 출발 8 run preflight_mismatch 거의 확실. tiny 사슬은 같은 저장기라 숨김. 실행 열쇠에 source_digest 가 들어 뒤에 고치면 끝난 sft run 낡음 — 높음
- QW2 respgen 열쇠에 base_model.models 통째·instruct_pairs·primary → 등록부 아무 수정·이전 뒤 primary 변경이 4B 사슬 전부 낡게(재실행은 rewriter_not_pair)
- QW3 cpt·sft 열쇠에 gpus·gpu_memory_gb(41 run) ↔ config.yaml:45 주석 「예외 gpu_peak 만」
- QW4 Q2-232(기한 EV-w 전)·Q2-233(기한 S5 전) 지난 채 열림 — B0 본 행 없음
- QW5 일정 합에 Q2-235 변환·Q2-236 trainblock 없음, status.md 11-21 이후 미갱신
- QW6 sftgen extra 승인 시 sft_main 입력 교체 → S @approved 이동(시범/본 S 갈라짐)
- QW7 probe @v1 24곳(기반 11·지시 13) 표본 먼저 규칙상 손 고침 필수, @vN 승인 불요
- QW8 장 겹침 보호 없음·동시 점검이 MFU 흐림 · QW9 설정 사본 셋(시험이 묶음) · QW10 열쇠 밖 판정 문턱 · QW11 문서 낡음 · QW12 s1 바닥 선택 이득
통과: 결정↔배선(2×2·시드·되새김0·B0 두 벌·C 사슬·몫·덧붙임·casegen·봉인), 참조 결측 0·같은 계산 run 0·산출 이름 중복 0·흐름 누락 0, 사람 값 대기, 메모리·처리량 다시 셈, 시험 59 통과.
기계 수단: eachmodel.expand(read_base_config) 로 펼친 뒤 참조↔생산 대조 스크립트(/tmp 에 둠 — 다시 만들 것).
**How to apply:** 재감사가 QW 번호로 오면 바뀐 축만. TT1(LoRA 감쇠 0)은 이번에 해소 확인(hf.py LORA_WEIGHT_DECAY).
