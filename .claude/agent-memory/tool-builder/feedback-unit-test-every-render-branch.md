---
name: feedback-unit-test-every-render-branch
description: 종단 fixture 가 모든 갈래를 지나지 않는다 — 렌더·되돌림(unrender) 같은 대칭 함수는 갈래마다 단위 시험을 먼저 짓는다
metadata:
  type: feedback
---

pdf2md(2026-10-23) 에서 test-engineer 의 합성 fixture 30개로 종단 시험 161개가 통과했지만, fixture 에 표가 하나도 없어
`render.unrender` 의 표 갈래가 한 번도 실행되지 않았고 그 갈래는 호출 즉시 예외였다(실데이터 첫 표 문서에서 postcheck 가 죽었을 것).
내가 쓴 단위 시험(표·이스케이프 왕복)이 처음 잡았다.

**Why:** 종단 통과 수는 「지나간 길」만 보증한다. 시험 담당의 fixture 목록은 계약 §10 표를 따르므로 표·수식처럼 그 표에 없는 개체는 빠지기 쉽다.

**How to apply:** 렌더/되돌림·직렬화/역직렬화처럼 짝인 함수는 갈래(표·그림·제목·이스케이프)마다 왕복 단위 시험을 먼저 짓고,
종단 fixture 에 그 개체가 있는지 목록을 대조해 없으면 보고에 「fixture 공백」으로 적는다. [[feedback-negative-control]] [[feedback-independent-ruler-before-done]]
