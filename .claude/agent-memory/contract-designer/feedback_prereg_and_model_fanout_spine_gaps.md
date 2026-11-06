---
name: feedback-prereg-and-model-fanout-spine-gaps
description: 사전 등록·봉인·모델별 run 을 선언할 때 걸리는 spine 제약 둘 — 고정 결정 하나 = 게이트 하나(봉인 단계 고정 게이트 둘 이상이면 못 엶), run 은 정적이라 config 모델 목록으로 펼칠 수 없음
metadata:
  type: feedback
---

2026-11-06 반입 관문·판정 통계 계약(ckpt.md §13·verdict.md)에서 코드 읽기로 확인:
1. `gates.py` frozen_problems 는 게이트마다 frozen_decision 의 refs.gate_id == 자기 id 를 요구하고, `sealed.py` issue 는 그 단계 고정 blocking 게이트 전부의 frozen_decision 이 `--preregistration` 번호 하나와 같기를 요구 → gate_once 를 여는 단계에 고정 게이트가 둘 이상이면 어떤 번호로도 못 엶(pilot 안전장치 게이트는 넷). 설계 §5.0.5 ⑬.
2. recipe run 은 이름을 적는 정적 목록(RUN_KEYS) — config 등록부에 모델을 더해도 run 이 안 생김 → D2-0383 「모델은 config 에서 자유롭게」는 spine 의 `each_model` 펼치기 없이는 못 지킴. 설계 §5.0.5 ⑫.

**Why:** 둘 다 문서만 보면 보이지 않고, 계약을 「지금 spine 으로 돈다」고 쓰면 구현 회차에서 막힌다.

**How to apply:** 봉인·사전 등록·모델마다 도는 단계를 선언할 때 이 둘을 먼저 확인하고, 안 되는 부분은 spine 안건으로 따로 적는다. 구현 없는 새 명령의 단계는 recipe.yaml 에 주석으로도 넣지 않음(문법 미정). 관련 [[feedback-multi-tool-line-spine-gaps]], [[feedback-new-tool-toml-before-impl]].
