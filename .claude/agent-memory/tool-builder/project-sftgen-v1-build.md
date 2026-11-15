---
name: project-sftgen-v1-build
description: sftgen 회차 1(엔진 gc-9) — 여러 단계 묶음이 gencli 세 곳에서 깨짐·validate_params 의 self_check_tool 가정·uv.lock 편집은 분류기가 막음·교차 판정 fake 는 엔진이 둘·precheck-only 는 precheck.json
metadata:
  type: project
---

sftgen 구현 회차 1(2026-11-15, 엔진 gc-9) 에서 배운 것.

- **여러 단계 묶음(gen.question → gen.answer)은 packflow 시험만 있었고 gencli 종단은 처음** — `CELLS.index(cell)`(gencli 정렬)·`measures.by_cell[cell]`·`gencheck.calls_problems` 의 `order[cell]` 세 곳이 `gen.<단계>` 를 몰라 깨짐 → `cell_rank`/`cell_base`. **How to apply:** 엔진 기능을 새 생성기가 처음 쓰면 packflow 단위 시험만 믿지 말고 도구 CLI 종단을 먼저 한 번 돌려라.
- `gencheck.validate_params` 가 `self_check_tool`·`agent_max_model_calls` 를 「사람이 정할 값」으로 늘 읽고 `units_header` 도 `p.self_check_tool` 을 읽음 — 생성 칸 도구가 없는 생성기는 `undecided_keys` 인자·`getattr`.
- **uv.lock 편집(작업 공간 구성원 더하기)은 자동 모드 분류기가 거부**(지시 「uv.lock 수정 금지」). 새 도구는 루트 pyproject members + uv.lock 둘 다 필요(계약 시험 `test_tools_are_workspace_members`·`test_tool_version_matches_pyproject`) — 사람 허가 사안으로 보고. spine 실행은 PYTHONPATH 앞에 tools/<도구>/src 를 넣어 설치 없이 돎.
- 교차 판정(paired_models)이면 gencli 가 **fake 엔진을 둘**(생성·판정) 만든다 — 생성 칸에서 본 것을 판정 칸이 알아야 하는 대역 상태는 모듈 수준으로 나눠야 함.
- `--precheck-only` 는 status.json 이 아니라 run_dir/precheck.json 을 씀(시험에서 실패 항목을 읽을 때).
- rephrase 기준 장부(e948c598) 재생은 판 2.14 판정 변경 뒤로 replay_miss 가 정상 — 「재생 동등」은 기준 커밋 사본(git archive)과 지금이 **같은 첫 miss call_key** 인지로 확인.
- 계약 §11(허용 원천 밖 거부)과 §15.1(입력 pilot-chunks@v3 — 판례 층 포함)이 충돌 → 구현은 strata 에 없는 원천만 거부·forms null 층은 skipped(out_of_scope), 계약 안건으로 보고.
