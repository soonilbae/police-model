---
name: feedback-rule-table-dead-category
description: 우선순위가 있는 규칙 표(PII 범주·보호 꼴)는 범주마다 합성 1건으로 「항상 0」인 죽은 범주가 없는지 본다 — prep pii-1 사례
metadata:
  type: feedback
---
겹침 우선순위가 있는 탐지 규칙 표를 지으면, 범주마다 그 범주만 걸려야 할 합성 문자열 1건씩으로 실제로 잡히는지 시험한다. 앞 규칙(또는 보호 규칙)이 뒤 범주를 늘 먹으면 그 범주는 계약에 있어도 영원히 0 이다.

**Why:** 2026-10-23 prep 계약 문안 그대로면 ① resident_id [1-8] 이 foreigner_id [5-8] 을 늘 먹고 ② 보호 꼴 case_number(「연도 2~4자리 + 한글 1~3자 + 숫자」)가 차량 번호(「99가9999」)를 늘 먹어 vehicle_plate 가 죽었다. ①은 표 순서(foreigner 먼저)로 계약 문안을 지키며 풀었고 ②는 계약 문안 충돌이라 계약 질문으로 올렸다. 「0 건」은 0% 지표처럼 자를 의심할 신호([[feedback-suspect-your-own-metric]]).

**How to apply:** 규칙 표 단위 시험에 범주별 1건 + 보호 꼴과 겹치는 경계 1건을 넣고, 죽은 범주가 보이면 구현으로 풀 수 있는지(순서) vs 계약 문안 충돌인지 가른다.
