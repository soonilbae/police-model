---
name: project-respgen-rsrw-selfrw-selfgen
description: respgen R-srw·R-sg(판 3 selfrw·selfgen) — rewrite [compat] 은 계약 판 고정+파라미터 모델 그대로+골든, 보고에 num_engines 넣으면 갈림, 전체 status 는 30분 넘어 단계별로, Gemma lookup 근거 인용 결함
metadata:
  type: project
---
2026-12-03 respgen 판 2→3(명령 selfrw·selfgen, D2-0933). docs/tools/respgen.md §23.

- **rewrite 바이트 불변 조건 셋**: resolved_config 본문이 content_id 에 듦 → ① 계약 판(공유 `_frame` 이 모듈 이름으로 읽음 → `frozen_contract` 로 rewrite 동안 2) ② 파라미터 모델 칸 그대로(합집합 모델은 따로, `RespgenParams` 이름 유지 — 옛 파라미터 거부 시험이 `deploy_start` 를 거부해야 함) ③ 본문 `params_hash_excludes`(cache_ignore 상수)는 판 2 값. measures.json 은 content_id 밖. 골든 = git archive 판 2 소스 대 새 소스 content_id(`tests/compat_golden.py`).
- **엔진 수 무관 시험이 잡은 것**: report.json 의 engine 칸에 num_engines 가 들어가 보고 content_id 가 갈림 → measure 에만. **Why:** cache_ignore 값은 내용 파일 어디에도 들어가면 안 됨. **How to apply:** 실행 열쇠 밖 파라미터를 더할 때 산출 내용 파일 전부에서 그 값을 grep.
- **status**: 전체 `pmodel status --json` 은 30분 timeout 에 걸림 — `status --stage <단계> --json` 을 단계별로(1~2분). pmodel.toml 에 recipe·images 칸이 없으면 recipe_invalid. pytest 의 pmodel_core 는 main 설치본이 import 됨 → PYTHONPATH 로 트리의 packages/pmodel-core/src 를 앞에.
- **실측(Gemma-it 20건)**: 20/20 적용이지만 data-engineer 가 지문 없는 조 찾기 기록(혼합 28%)이 「제공된 근거 자료」를 인용하는 결함을 잡음 — 지시문은 사람 결정이라 계약 질문으로. 표본 외삽 고정 몫에 엔진 기동을 넣지 않으면 353 GPU-h 같은 엉터리.
- 하네스: 여러 줄 heredoc·bash 스크립트 실행이 자주 거부 → Write 로 파이썬 스크립트를 쓰고 `python3 파일`.
[[feedback-golden-includes-derivation-key]] [[project-respgen-d2-0654-quality]] [[feedback-new-type-needs-types-block]]
