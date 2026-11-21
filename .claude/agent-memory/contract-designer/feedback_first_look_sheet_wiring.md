---
name: feedback-first-look-sheet-wiring
description: 생성 첫 보기 + 그 산출을 읽는 시트를 레시피에 배선할 때 — 단계 = 명령 하나, 표본 소비자는 CLI --limit 만, many 역할은 목록, config 주석 블록 실키 전환 시 덩이 들여쓰기
metadata:
  type: feedback
---

2026-11-21 casegen CG3(첫 보기 generate + sheet first_look)에서 겪은 넷.

1. **단계 하나 = 명령 하나**(레시피 `command` 는 단계 칸, RUN_KEYS 에 없음) → 계약 초안의 「generate + sheet 한 단계」는 단계 둘로 나눈다.
2. **표본 산출을 읽는 run 은 명령 줄 `--limit`/`--sample` 이 있어야 표본 소비자**(recipe.plan_stage `consumer_is_sample` — params_from_config 의 limit 은 안 셈). 생성 쪽 limit 을 config 로 고정(sftgen_first_look 선례)하면 그 attempt 는 표본 계획이 아니라 표본 사슬(sample_upstream)도 못 찾음 → 하류는 `@v1` 판 고정 + 「--limit 붙여 실행」 안내. status 에서는 그 단계가 막힘(정상).
3. tool.toml `[[consumes]] many = true` 역할은 레시피에서 **목록**으로 써야 함 — 문자열이면 레시피 로드 전체가 recipe_invalid(cf1 시험에서 잡힘 — status 도 전체가 깨짐).
4. config 파일 끝의 **주석 제안 블록을 실키로 풀 때 그 자리가 다른 최상위 키(chunk:) 뒤면 2칸 들여쓰기가 엉뚱한 덩이 아래로 들어감** → yaml.safe_load 로 경로를 확인하고 블록을 해당 덩이 안으로 옮긴다.

**How to apply:** 시트·감사 단계를 생성 단계 뒤에 붙일 때. 레시피를 고친 즉시 `pytest test_p1_close_te.py -k "cf1 or cf2 or cf3"`(20초)로 로드부터 확인 — status --json(약 9분)보다 먼저. 관련 [[feedback_wiring_new_run_pitfalls]] [[feedback_multi_tool_line_spine_gaps]]
