---
name: feedback-extrapolation-sanity
description: 표본 실행의 전체 외삽 measure(시간·메모리)를 그대로 사람에게 옮기지 말고 처리량·레코드당 크기로 한 번 맞춰 볼 것
metadata:
  type: feedback
---
표본 실행이 내는 전체 실행 외삽(wall_seconds·peak_rss_mb)은 틀릴 수 있다 — ingest 회차 1(2026-10-29)에서 raw 는 28시간(실제 수 분), qa 메모리는 280GB(실제 55~75GB)로 나왔다.

**Why:** raw 단계는 행 표본이어도 파일 전체를 해시하는데 외삽이 행 비율을 또 곱했고, 메모리는 고정 기저까지 선형으로 곱했다.

**How to apply:** 파일럿 보고 전, 원천 바이트 합 ÷ 실제 처리량, 레코드당 메모리 × 전체 수로 한 번 대조. data-engineer 지시에 「외삽 measure 를 직접 다시 추정」을 넣으면 잡힌다. [[feedback_check_metric_origin]]
