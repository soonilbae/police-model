---
name: feedback-recipe-ref-trim-status-probe
description: 레시피의 낡은 모델 갈래 참조(예 Solar)를 지울지 판단할 때 — 흐름 ends 가 단계를 물고 있어 단계 통째 주석은 안 되고, 임시로 지워 status --json 전후를 단계별 state 로 대조한 뒤 되돌려 판단한다
metadata:
  type: feedback
---
2026-11-15 판정 비교 회차 1 에서 `gen_pilot_compare` 의 Solar 갈래 두 줄을 정리할 때 쓴 방법.

- 단계를 통째 「옛 기록」 주석으로 돌리는 안은 `recipes/police/flows/research.yaml` 의 `ends`·`uses` 가 그 단계 이름을 물고 있어 흐름 검증을 깨뜨린다 — 먼저 `grep -rn <단계> recipes/police/flows`.
- 판단 절차: 레시피 백업 → `sed` 로 줄만 지움 → `pmodel status --json` → 즉시 원복 → 두 json 을 단계별 `state`·`runs[].state` 로 대조. state 가 같고 reasons 글만 바뀌면(막힘 → 막힘, 이유만 다른 승격 판 없음) 「단계 상태를 바꾸지 않는 방식」으로 보고 직접 고쳤다(조율자 지시 범위).
- types.toml 에 새 타입만 더하는 것은 34 단계 모두 status 불변(㉠ 2026-11-15) — spine src 안 파일이지만 run_key 에 들지 않음.

**How to apply:** 「상태를 바꾸면 제안만」 조건이 붙은 레시피 편집은 언제나 이 임시 편집·대조·원복으로 먼저 잰다. 관련: [[feedback-worktree-status-diff-and-venv]] [[feedback-prep-v2-key-safety-and-overlay]]
