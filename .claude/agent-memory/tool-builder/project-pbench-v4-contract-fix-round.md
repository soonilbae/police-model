---
name: project-pbench-v4-contract-fix-round
description: pbench 판 4 계약 확정(§17.11 ⑥) 구현 회차에서 알아낸 것 — _frame 은 derive 와 바이트 같아 건드리지 않음, status 전후 차이의 원인 가리기, params_hash 는 None 을 버림
metadata:
  type: project
---

- `_frame.py` 는 tools/derive 와 바이트 같음 → precheck 에 산출물 이름을 넘기려고 틀을 고치지 않고 `cli._precheck_with_name` 이 명령 줄 `--params` 꾸러미를 다시 읽어 `C.precheck(..., name)` 로 건넴. 전체 실행 승인은 표본 디렉터리 `output/pbench/<이름>/<id12>` 의 resolved_config 와 derivation_key 재계산으로 대조(hwp2md 와 같은 방식).
- `pmodel status` 전후가 다르면 먼저 recipes/police/ledger/decisions.jsonl mtime 을 본다 — 이 회차에 조율자가 승인 장부를 쓰는 바람에 「막힘 1」→「낡음 7」이 됐고 내 변경과 무관했음. 확인법: 저장소를 rsync 로 복사(tools/·packages/·recipes/·docs/·pmodel.toml, output·work 는 심볼릭) 후 복사본 tool.toml 만 옛 모양으로 되돌려 status 비교(`uv run --offline --project <실제 저장소>`).
- `M.params_hash` 는 None 값을 재귀로 버림 → 옛 run 바이트 불변 음성 대조는 None 키가 아니라 값 있는 키를 dump 에 넣어야 PB-47 이 깨짐.
- 시험 담당의 변이 시험(test_pbench_v4_te.py)은 study.py 의 정확한 줄 글자를 앵커로 씀 — 구현을 고칠 때 그 줄(예: `points_at[node].update(by_case.get(...))`)을 보존하고 새 셈은 따로 줄을 둬야 시험이 안 깨짐.
- 옛 `contains`/`disjoint_from` 로 만든 scratch 산출물은 단독 postcheck 가 params 를 못 읽음(extra forbid) — 정식 산출물이 없어 별칭을 두지 않음.
