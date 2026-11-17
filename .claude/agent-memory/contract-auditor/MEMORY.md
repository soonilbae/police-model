# v1 에서 이식한 교훈(feedback)


- [기계 대조 수단](reference_mechanical_checks.md) — pmodel-testing 계약 시험·spec strict 로드·방언 오라클을 감사 첫 단계로 돌리는 법
- [지적 번호 남기기](feedback_persist_finding_ids.md) — 재감사가 M2 등 번호로 오므로 감사 끝에 지적 목록을 메모리에 덮어쓴다
- [최근 감사 지적](project_last_audit.md) — 2026-10-23 spine 2회차 마지막 감사: R1~R13 해소, 새 F1~F6(F1 §5.17 반말 27곳 목록이 휘발 파일에만)
- [계획 정합 감사 지적](project_plan_audit.md) — 2026-10-23 D2-0166 확인 감사: N2~N13 풀림, 새 P1(status:123 2회차 진행 중)~P8 낮음; N1 사람 대기
- [hwp2md 감사 지적](project_hwp2md_audit.md) — 계약 H1~H37 · 동결 구현 R2 H38~H54(대부분 R3 에서 해소), R3 H55~H58 해소, R4 H59~H62, R5 H63~H65(H63 D2-0201 중복), 다음 H66
- [pdf2md 감사 지적](project_pdf2md_audit.md) — 판1 PD1~20·판1.3 PD21~40·구현 v1 PD41~54·v3 PD55~60·계약 판 2 PD61~75(PD61 재추출 쪽 「판 1 그대로」 모순), 다음 PD76
- [세로 한 줄 감사 지적](project_vslice_audit.md) — 계약 V1~V29 · 구현 R1 I1~I11 · R2 I12~I20(I12 손잡이 산출물 재사용·I13 외삽 단위 이름), 다음 I21
- [계획 점검 10-24](project_plan_audit_1024.md) — RAG 제외 뒤 전체 점검: H1~H4(H2 KCI 되살림 값 false)·M1~M8·L1~L5·방향 D1~D7; 하위 에이전트는 보고 파일을 못 씀
- [계획 점검 10-24 2차](project_plan_audit_1024b.md) — CPT 레시피(D2-0210~0212) 뒤: C1~C14(C3 생성 QA 보존 단위 게이트 없음)·방향 E1~E5
- [spine 정리 회차 감사](project_spine_cleanup_audit.md) — 2026-10-24 D2-0224: SR1~SR17(SR1 pbench 판 2 가 content_id 바꿈·SR2 pbench↔derive 사본), 다음 SR18
- [replay·평가 자료 수집 감사](project_ingest_replay_audit.md) — ingest 판 9~17 RP1~RP56 · P1 완료 점검 RP57~RP62(RP57 prep 판 1 은 3원천만 수용)
- [P1 마감 전 감사](project_p1_close_audit.md) — 2026-11-01 pbench 판 4 연구용 보존 목록 RP63~RP80(RP80 승인 대조가 계약 판만·RP63 승인 행 없음), 다음 RP81
- [정제 판 2 계약 감사](project_prep_v2_audit.md) — CL1~CL57 계약 · 구현 감사 CL58~CL69(CL58 types↔derive·pbench·mix 사본 갈라짐 D2-0230 ④), 다음 CL70
- [H19 Codex 작업 감사](project_h19_codex_audit.md) — 2026-11-03 CX1~CX15(CX1 사본 예외 「해소」 선언으로 D2-0332 승인 문 풀림·CX3 run_context 덮어쓰기), 다음 CX16
- [D2-0383·0384 반영 감사](project_d2_0383_0384_audit.md) — 2026-11-06 MD1~MD12(MD1 types chat_line enable_thinking 닫힌 키·MD2 D2-0385 장부 행 없음), 다음 MD13
- [단계 3 관문·판정 감사](project_p3_gate_verdict_audit.md) — 2026-11-06 ckpt §13·verdict.md: PV1~PV15(PV1 안전장치 게이트 순서·PV2 plan 「eval 순전파」), 다음 PV16
- [단계 3 레시피 연결 감사](project_stage3_wiring_audit.md) — 2026-11-06 SW1~SW8(SW1 시험 둘 실패·SW2 D2-0395 장부 행 없음·SW3 보존 ID 판 v0), 다음 SW9
- [단계 3 구현·연결 감사](project_stage3_impl_audit.md) — 2026-11-06 IM1~IM15(IM3 cfg_get 점 경로 KeyError 재현·IM6 타당도 검사 약화 c), 다음 IM16
- [D2-0420 반영 감사](project_d2_0420_audit.md) — 2026-11-10 DZ1~DZ14(DZ1 분석 계획 마감 문장 셋 불일치·DZ2 시점 위치·DZ3 gate_once 열기 코드 불가), 다음 DZ15
- [D2-0428 계약 회차 감사](project_d2_0428_audit.md) — 2026-11-11 FA1~FA13(FA1 봉인 1회=run_key 하나라 최종 평가 모델 둘 이상 불가·FA3 장비 값이 cpt 정체에 듦), 다음 FA14
- [D2-0432 계약 회차 감사](project_d2_0432_audit.md) — 2026-11-11 BQ1~BQ14(BQ1 gate 배정 재현 불가·BQ2 겹침 정의 불일치 main/easy 실측 5), 다음 BQ15
- [생성 엔진 설계 감사](project_generation_engine_audit.md) — 판 1~4.1 GE1~83 · 판정 비교 GE84~97 · sftgen 판 1 GE98~127 · 판 1.1 GE128~143(GE128 sheet 명령 엔진 자리 없음), 다음 GE144(trainset 은 별도 파일)
- [trainset 계약 감사](project_trainset_audit.md) — 2026-11-15 판 1 문안 GE144~GE171(GE145 verifiers 역할 겹침·GE146 probes 사본 밖·GE150 판례 doc exclude_item), 다음 GE172
- [D2-0501 선언 반영 감사](project_d2_0501_config_audit.md) — 2026-11-16 DC1~DC9(DC1 기출 먼저 1판 묶음 Wilson 이 오류 0 요구·DC2 325 대 355행), 다음 DC10
- [D2-0506 배선·실제 사건 적용 감사](project_d2_0506_wiring_audit.md) — 2026-11-16 eval §20 EW1~EW16(EW1 판마다 양식 값 바꿔 1판 영구 낡음·EW3 qa 역할 겹침), 다음 EW17
- [mix 판 7 문안 감사](project_mix_v7_audit.md) — 2026-11-17 §19 blend·sft·rl·설정 읽기 장치 MV1~MV30(MV1 다른 도구 키로 장치 첫 실행 거부·MV4 재거름 판정 근거 없음), 다음 MV31
- [D2-0523 열린 결정 일괄 감사](project_d2_0523_audit.md) — 2026-11-17 OQ1~OQ18(OQ1 admin_doc 소유 접두 충돌·OQ2 저관련 판례 키 무소유·OQ3 compat 낡음 처리 불가), 다음 OQ19
