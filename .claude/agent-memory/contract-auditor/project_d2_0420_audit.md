---
name: project-d2-0420-audit
description: 2026-11-10 D2-0420(학습 중단 규칙 제외) 반영 감사 DZ1~DZ14; DZ1 분석 계획 고정 마감 문장 모호·DZ2 시점 위치 어긋남·DZ3 gate_once 열기 코드 불가; 다음 DZ15
metadata:
  type: project
---

2026-11-10 master b9a893c 기준. 계획 정합 스크립트 통과(오류 0), 계약 시험 18+174 통과 — 어긋남은 전부 문서 사이.

- DZ1 분석 계획 고정 마감 문장 셋이 다름(「학습 단계 시작 직전」·「늦어도 본 CPT 시작 전」·「학습한 모델 평가 결과를 처음 보기 전」) — P7.5 pilot 이 그 계획대로 돌므로 좁은 쪽 = P7.5 직전(P6 첫 행). 집행 수단 없음(prereg 꺼짐).
- DZ2 위치 어긋남: research-plan:156 M1 「P3 끝(분석 계획 고정)」, rebuild-plan:177 P3 baseline 행 「분석 계획의 문항 ID·해시 고정」, 사용자시나리오:260 6단계 「분석 계획 고정 서명과 본 학습 진행 결정」 vs plan:220 P6 첫 행.
- DZ3 spine.md:361 「preregistration 을 분석 계획 고정 결정 번호로 읽을 수 있음」·plan:285 P12 「확정해 열었다면 장부」 vs sealed.py:70-79 gate_once 는 active+blocking+frozen 게이트 필수(pilot.* 전부 pending_tool) → 어떤 단계도 못 엶. Q2-148 항목에 이 충돌 없음.
- DZ4 architecture:270 「reserve PolQA 300」(D2-0208 로 420 — 수치 사본 남음).
- DZ5 research-plan:97 학습 곡선 마지막 지점 B1−B0 「최종 보존 묶음에서」 vs plan P7.5 「최종 보존은 열지 않음·main」.
- DZ6 config.yaml:429 `fixed.gate_opens_once`(고정 규칙 「판정 평가는 1회」)·architecture:527·540 「사전 등록·판정 시험」 미표시. architecture:535 「외부 통계 검토 1회 있음」 vs plan:182 불필요.
- DZ7 P3 완료 조건 「= ①②③」이 옛 완료 항목(screen 결과·공개일 등록·v0.1⊇v0·오염 경로 대조) 탈락처럼 읽힘; plan:220 「P3 screen 의 짧은 학습 평가」 vs screen 행 「짧은 CPT 탐침 없음」.
- DZ8 채점형 2과제 용도(Q2-148 ①)가 P3 holdout 입력인데 P3 착수 전 필수 표시 없음; ledger ④ 「계약 회차 추천」 vs plan:178 「사람 결정 대기」 vs Q2-148 「사람이 고름」. Q2-148·149 번호가 plan·status·ledger 에 인용 없음.
- DZ9 open.md 표 Q2-086(:64)·097(:70)·114(:73) 기한이 「P3 말·1차 사전 등록 전」 — 그 사건이 P3 에서 사라짐.
- DZ10 verdict tool.toml·types.toml(oc_table·preregistration·outcome_record)·cli_ko.toml `gate_once = "판정용 봉인 시험"`·eval tool.toml sealed_access_denied 문안이 D2-0420 표시 없이 살아 있는 판정 서술.
- DZ11 eval.md:9 「access.verify 는 쓰지 않음」 — final_heldout 에도 쓰이므로 오독 소지.
- DZ12 plan 미표시 잔여: :154(핵심 5종 판정 착수 조건)·:180·:360(판정용 시험은 사람 저작만)·:223(2차 사전 등록)·architecture:94·289·692·848; philosophy T-18; open.md:59 Q2-014 gate 용 CaseQA; decision.yaml `min_cpt_gain_pp` 「연구 계획 §1.5」 근거 문구가 §1.5 에 없음.
- DZ13 sources.toml:927·937 「gate 층화 1,000」 D2-0420 미표시(키 이름 유지라 모순 아님).
- DZ14 사용자시나리오:49·50·95 「한 번만 여는 판정 시험」·「파일럿 판정」 일반 문구.

**How to apply:** 재감사는 DZ1~DZ3·DZ5 먼저. 2026 420·2022~2025 1,000 봉인 문장은 모든 곳에서 일치(통과 확인).
