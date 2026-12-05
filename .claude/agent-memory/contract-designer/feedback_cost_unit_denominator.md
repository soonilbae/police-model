---
name: feedback-cost-unit-denominator
description: 문답 생성 단가를 옮길 때 분모가 「검증 통과」인지 「생성 단계 통과」인지 measure 로 확인 — 장부·연구의 817 GPU·시간/1만은 검증 전 분모라 약 1.86배 과소였다
metadata:
  type: feedback
---
2026-12-05 RD3(재설계 판 3) 회차: 장부 D2-1193·1205 와 연구 문서가 qgen 판 1 신규 출제 단가를 「채택 1만당 817 GPU·시간」으로 적었는데, 분모 79 는 생성 단계 통과(검증 전) 후보였다. qverify measure `respgen.qverify.cost.per_accepted_record.gpu_seconds`(545.95초 = 검증 통과 42 분모)로 다시 세면 1만당 1,516.5. 또 「≈96일」은 신규 출제 45% 가정이었고 잠정 비율(25:25:25:25, 법령·판례·논문 전부 출제)은 67.5% 라 144~267일.

**Why:** 남이 계산한 단가의 분모가 깔때기 어느 단계인지 문구에 드러나지 않았고, 세 문서·한 결정이 그대로 옮겼다.

**How to apply:** 예산표를 짓기 전에 산출 measure 의 `per_accepted_*` 칸을 python3 -I 로 직접 읽고, 분모(검증 통과·생성 통과·시도)를 칸 이름으로 적는다. 시나리오 가정(신규 출제 몫)이 지금 결정 비율과 같은지도 다시 계산. 관련 [[feedback-verify-relayed-numbers]]
