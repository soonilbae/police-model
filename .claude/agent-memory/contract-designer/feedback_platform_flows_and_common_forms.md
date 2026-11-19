---
name: feedback_platform_flows_and_common_forms
description: 플랫폼화(D2-0221 흐름 비강제)·입출력 꼴 통일(D2-0222) 선언 작업 때 — 흐름은 이미 `next --stage` 상류 사슬로 됨, 통일은 뿌리 타입 이름 유지 + is_a 로, spine 은 입력 타입 대조를 안 함
metadata:
  type: feedback
---

흐름·꼴 통일을 선언할 때 지킬 것(2026-10-24 작업에서 잰 것):

- **흐름 = 끝 단계 + 상류 사슬**은 spine 변경 없이 이미 된다(`pmodel next --stage <끝>` → runner `_upstream`). 막히는 것은 그냥 `pmodel next` 가 레시피 파일 순서 전체를 걷는 점, RECIPE_TOP 이 닫혀 flows 자리가 없는 점, producer_stage 가 같은 (도구, 이름) 중복을 잡지 않는 점.
  **Why:** 새 문법을 제안하기 전에 지금 되는 길을 「대안 A·첫 걸음」으로 두면 사람이 고르기 쉽다.
  **How to apply:** 흐름·순서 관련 제안은 cli ARGS·runner.next_stage·stage_target 을 먼저 grep.
- **꼴 통일은 뿌리 타입 이름을 바꾸지 말고 is_a 로 묶는다**. 이름을 바꾸면 기존 manifest.type 이 전부 어긋나 ingest 26판 등이 소비자에게 무효가 된다. 꼴(레코드) 바꾸는 타입은 생산 도구 contract_version 을 함께 올려야 옛 판이 조용히 통과·차단되지 않는다.
- ~~spine 은 입력 산출물 manifest.type 을 consumes 타입과 is_a 로 대조하지 않는다~~ → **낡음(2026-11-19 확인): spine.md FL-04 가 이제 입력 타입 = consumes 타입 또는 is_a 하위인지 대조(아니면 input_invalid)** — 아래는 옛 기록(is_a 사용처는 config.py `_carries_review` 하나) — 흐름 자유화의 숨은 구멍. 선언 안건으로 올릴 것.
- 장부 번호 충돌을 본 적 있음(D2-0222 가 placeholder 행과 사람 결정 행 둘) — 결정 행 번호를 인용하기 전에 grep 결과 행 수를 확인. 관련: [[feedback_parallel_teams_shared_files]]
