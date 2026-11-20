---
name: project-cpt-mix-plan-audit
description: 2026-11-20 사전학습 계획 계약 반영(b6c2007 — mix §27 판 9·cpt §15 판 3·config cpt.training, D2-0562·0563·0568) 감사 PT1~PT16, 다음 PT17
metadata:
  type: project
---
2026-11-20 감사(보고서 docs/reviews/2026-11-20_cpt-mix-plan-audit.md — git 밖). 결론: 구현 회차 M4(mix)는 넘겨도 됨(PT6·PT7·PT10 함께 고치는 조건), cpt C1~C5 는 PT1~PT5 를 계약에서 먼저 고쳐야 함.
- PT1 감쇠 바닥 순환: decay_floor=probe 면 preflight·파일럿 param_value_missing, 바닥 탐침은 pretrain 의 state 가 필요 — 계약 안에서 출발 불가(계획 본문 P6·초안 3주차·계약 「파일럿 뒤」 셋이 다름)
- PT2 학습률 탐침 「예열→유지(감쇠 없음)」를 decay enum 으로 못 적음, train 은 points 없음, preflight_same 꼴 대조와 충돌
- PT3 망각 경보 벤치가 D2-0566 ⑥(HRM8K 수치 답·KMMLU-Pro 비법률)·D2-0567(수능 하위 제외)과 어긋남, forgetting_probe 꼴은 보기형만
- PT4 구현 순서 D2-0568 「C4 → C3」 대 §15.17 표 「C4 선행 C1~C3」, 점검 ⑤ 는 C5·eval 회차 필요
- PT5 preflight 입력에 probe·eval 결과 없음(점검 ⑤ 실행 불가)
- PT6 감쇠 몫 허용 두 정의(cpt 한 걸음+최대 등장 대 mix max(share_abs, 최대 등장))
- PT7 cpt.budget_tokens 「참고값」인데 verdict prereg 가 파일럿 크기로 씀
- PT8 rebuild-plan:250 「짧은 재워밍」·:337·사용자시나리오:328 「본 예산×25%」·status.md:90 「예산 상한」
- PT9 mfu_min 한 키 두 뜻 + 일반 경로 hard block 화 · PT10 §26 과 M4 순서·판 번호 · PT11 점검 ⑤ 「점수 차 0」 · PT12 앞 1% 창 허용 0.01 · PT13 cpt §4 미표시·lr_peak 규칙 · PT14 pretrain resume 없음 · PT15 config-summary 낡음(Q2-131 CI 오류로 재생성 막힘) · PT16 Q2-110 기한 칸·Q2-194~202 번호
㉠ 첨부 판정 칸 전수: admrul-clean 125,100 칸 없음 · admrul-hwp-md-clean 127,999 전부 hwp2md.
㉠ 이번 커밋 키를 받는 레시피 단계 0, pmodel status 낡음 35 는 기존(생성 단계 코드·설정 변경).
**How to apply:** 재감사가 PT 번호로 오면 바뀐 축만 본다.
