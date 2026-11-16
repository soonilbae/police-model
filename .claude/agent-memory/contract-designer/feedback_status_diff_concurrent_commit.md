---
name: feedback-status-diff-concurrent-commit
description: config 를 고친 뒤 status 전후 비교에서 「낡음: 설정 변경」이 나오면 내 탓으로 단정하기 전에 두 스냅숏 사이 남의 커밋(git log)부터 본다 — 대량 생성 시범 중 config 값 커밋이 겹침
metadata:
  type: feedback
---
2026-11-16 데이터 구성 갱신(D2-0501) 회차: 전후 `pmodel status --json` 비교에서 대량 생성 시범 4단계가 결정 대기 → 「낡음: 설정 변경」. 원인은 내 키가 아니라 그 사이 다른 팀 커밋 D2-0503(`synth.generation.bulk.concurrency` 16→32 — 그 run 들의 params). `runner.py` 의 「설정 변경」 = run params 차이.
**Why:** status 한 번이 3~4분이라 스냅숏 사이에 남의 커밋이 끼기 쉽고, 생성 단계 config 는 동시 팀이 자주 바꾼다.
**How to apply:** 전후 비교가 다르면 ① `git log` 로 스냅숏 사이 커밋 확인 ② 바뀐 단계의 run 이 읽는 키(recipe params_from_config)와 내 키를 대조 ③ 남의 변경이면 보고에 「관찰 — 내 변경 무관」으로. 관련: [[feedback-config-value-frozen-by-split-test]] [[feedback-worktree-status-diff-and-venv]]
