---
name: feedback-status-diff-concurrent-commit
description: config 를 고친 뒤 status 전후 비교에서 「낡음: 설정 변경」이 나오면 내 탓으로 단정하기 전에 두 스냅숏 사이 남의 커밋(git log)부터 본다 — 대량 생성 시범 중 config 값 커밋이 겹침
metadata:
  type: feedback
---
2026-11-16 데이터 구성 갱신(D2-0501) 회차: 전후 `pmodel status --json` 비교에서 대량 생성 시범 4단계가 결정 대기 → 「낡음: 설정 변경」. 원인은 내 키가 아니라 그 사이 다른 팀 커밋 D2-0503(`synth.generation.bulk.concurrency` 16→32 — 그 run 들의 params). `runner.py` 의 「설정 변경」 = run params 차이.
**Why:** status 한 번이 3~4분이라 스냅숏 사이에 남의 커밋이 끼기 쉽고, 생성 단계 config 는 동시 팀이 자주 바꾼다.
**How to apply:** 전후 비교가 다르면 ① `git log` 로 스냅숏 사이 커밋 확인 ② 바뀐 단계의 run 이 읽는 키(recipe params_from_config)와 내 키를 대조 ③ 남의 변경이면 보고에 「관찰 — 내 변경 무관」으로. 관련: [[feedback-config-value-frozen-by-split-test]] [[feedback-worktree-status-diff-and-venv]]

**덤프 전후 대조도 같다(2026-12-02 share50 회차)**: 「전」 덤프를 남의 미커밋 작업(tool-builder 의 tool.toml·사본 판 변경)이 든 작업트리에서 떴는데, 그 사이 그 작업이 되돌려지고 시험만 커밋돼 「후」 덤프에서 sft run 12 개 열쇠가 바뀐 것처럼 보였다. 내 편집 탓 아님을 가르려면 `git archive HEAD` 사본(+ pmodel.toml·config.local.yaml 복사, output·corpus·envs 심볼릭 링크) 덤프를 기준으로 「HEAD 대 HEAD+내 편집」을 대조 — 차이 0 확인. 시작 때 git status 에 남의 M 파일이 있으면 처음부터 HEAD 사본 기준으로 뜰 것.
