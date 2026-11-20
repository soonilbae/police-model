---
name: project-ingest-v18-authored-items
description: ingest 판 18 authored_items(GV1) — gv.authoring_uniform 은 계약상 gensheet 몫(ingest 새 이름 없음)·prompt_only 의 answer_missing 면제 필요·status 전후 비교는 git archive 사본+worktree pmodel.toml 로(8분)·오류 글은 바이트라 그대로
metadata:
  type: project
---

- 조율자 브리프가 「ingest 가 gv.authoring_uniform 검사」라 적었으나 계약 §24 는 「새 이름 없음」, 설계 §4.2 는 gensheet 몫 → 글자 그대로 ingest 는 줄마다 authoring 통째 보존 + 줄 형 검사(records_parse_error)만 하고 보고에 선택지로 올림.
- 기존 bench_items 코드가 `prompt_only` 에 labels 없으면 answer_missing(제외)을 붙였음 — ③ 위험·무해 문항은 질문만이 정상이라 authored 꼴 src(`BC.is_authored_src`)만 면제해야 함. 근거 `evidence_unlocated` 면제 집합도 supporting_precedents → NO_COORD_EVIDENCE 로 확장(qaflow·qachecks 두 곳).
- `pmodel status --json` 전후 비교: worktree 안에서 돌리면 위쪽 /DATA/police-model/pmodel.toml 을 찾아 main 을 봄. worktree 루트에 pmodel.toml(절대경로 corpus/output, work 는 /tmp)을 두고, 전 = `git archive HEAD` 사본(/tmp/gv1_base)+같은 pmodel.toml, 후 = worktree. 각 약 8분(백그라운드). 차이는 paths.origin 글자뿐이어야 정상.
- file_facts 의 오류 글(「모양 일곱(ingest.md §18.2) 중」)은 raw 장부 바이트라 바꾸지 않음. 사후 검사 digest 에 근거 start·end·src_field·offset_method 를 더해(모든 모양) 좌표 실림을 closure 가 잡음.
- 시험 실행: `PYTHONPATH=<worktree>/tools/ingest/src /DATA/police-model/.venv/bin/pytest tools/ingest/tests` 약 17분, 1437 통과·134 skip. 음성 대조(제품 변이)는 `PMODEL_TE_SRC_BASE=<사본>/tools/ingest/src`.
- pkill 은 하네스가 거부(남의 프로세스 위험) — 내 PID 만 cwd 로 골라 kill. 여러 줄 cat >> 와 git -C 섞인 명령은 거부되니 쪼갤 것.
