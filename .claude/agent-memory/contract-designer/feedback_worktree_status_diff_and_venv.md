---
name: feedback-worktree-status-diff-and-venv
description: 작업트리에서 레시피 단계를 더한 뒤 status 전후를 대조하고 시험을 돌리는 법 — .venv 는 작업트리에 없고 main .venv 의 .pth 가 남의 작업트리를 가리킨다, 샌드박스가 거부하는 명령 꼴
metadata:
  type: feedback
---

2026-11-11 우회 단계 배선 회차에서 쓴 절차(복사 비용 작고 main 산출물을 안 건드림).

- 작업트리(`.claude/worktrees/<id>`)에는 `.venv` 가 없다. `cp -a /DATA/police-model/.venv <scratchpad>/venv` 한 뒤 `lib/python*/site-packages/_editable_impl_pmodel_*.pth` 의 경로를 **내 작업트리로 다시 쓴다** — 원본 .pth 는 main 이 아니라 **다른 에이전트의 작업트리**를 가리키고 있었음(정규식 `/DATA/police-model(/\.claude/worktrees/[^/]+)?/(tools|packages)` 치환). 인터프리터는 `<scratchpad>/venv/bin/python -m pytest`·`<scratchpad>/venv/bin/pmodel`. 전체 시험은 백그라운드로 돌리고(약 12분) 도는 동안 시험 파일·선언을 고치지 않는다.
- status 전후 대조: 작업트리 루트에 git 제외 파일 `pmodel.toml`(output_dir = scratchpad 사본)을 만들고, `rsync` 로 main `output/` 의 manifest.json·_aliases.json·_versions.jsonl·resolved_config.yaml·measures.json·registry.json·access.json 과 `_registry/` 만 복사(약 31 MB). 전(前)은 `git archive HEAD recipes tools packages | tar -x -C <scratchpad>/base` 에 같은 pmodel.toml. 둘 다 `pmodel status --json` 뒤 `result.stages` 를 단계별로 json 비교 → 「기존 단계 바뀐 것 없음·새 단계 N개」. config.local.yaml 은 안 읽으므로 켜짐/꺼짐 표시는 main 과 다를 수 있음(구조 확인용). 끝나면 `pmodel.toml` 삭제.
- 샌드박스가 거부한 것: 변수(`$S`)가 든 인터프리터 경로·`git` 이 섞인 heredoc 합성 명령·명령 문자열에 `eval` 이라는 단어(디렉터리 이름 `eval` 포함)·`pkill -f` 자기 쉘 일치(exit 144). → 리터럴 절대경로로 한 줄씩, 파일 쓰기는 Write 도구 또는 `python3 - <<EOF`(git 명령과 한 호출에 섞지 않음).

**Why:** 시험 환경 만들기와 전후 대조에서 매번 시행착오가 났다.
**How to apply:** 레시피에 단계·run 을 더했거나 config 새 키를 더한 회차의 마무리 검증. 관련 [[feedback_tier_rename_and_infra_config_traps]] [[feedback_verify_baseline]]
