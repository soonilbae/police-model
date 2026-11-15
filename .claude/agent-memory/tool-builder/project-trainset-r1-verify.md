---
name: project-trainset-r1-verify
description: trainset 회차 1(vf-2·verifiers): 계약 초안이 spine·계약 시험에 걸린 두 곳, __version__ 글자 그대로, pmodel-verify 시험 stdlib 화이트리스트, status 바이트 비교법
metadata:
  type: project
---

trainset 구현 회차 1(2026-11-15)에서 계약 초안(docs/tools/trainset.md 판 1.1 §8)이 그대로는 안 됐던 곳:
- 명령마다 다른 꼴(하나 vs many)의 같은 소비 역할 이름은 spine `spec.py` 가 「[[consumes]] 역할 중복」으로 거부 → sheet 쪽을 `sheet_qa`·`sheet_clean` 으로 가름.
- measure 이름은 반드시 `<도구>.` 앞머리(toolspec.validate_tool_toml) → `verifier.probes`·`sheet.rows` 를 `trainset.probes`·`trainset.sheet_rows` 로.

**Why:** 계약 문안을 쓴 쪽이 계약 시험·spine 로더 규칙을 돌려 보지 않음 — 새 도구 tool.toml 은 먼저 `load_tool(strict)`·`validate_tool_toml` 로 돌려 볼 것([[feedback-postcheck-catches-contract-gap]]).

**How to apply:**
- 새 도구 `__init__.__version__` 은 글자 그대로 — 설치 전(uv sync 전)에는 계약 시험이 import 로 판을 못 읽어 「__init__ 판 None」.
- 새 workspace 도구는 uv.lock 에 없어 판 일관 시험이 실패 — 임시 폴더에 pyproject 들(+ pmodel-core `package_info.py`)만 복사해 `uv lock --offline` 으로 제안본을 work/ 에 두고, `tool_version_problems(td, 제안본)` 으로 확인.
- pmodel-verify 의 `test_stdlib_only_and_relative_imports_only` 는 고정 stdlib 화이트리스트 — 새 stdlib import 를 쓰면 목록에 더해야 함.
- 정본 .py 를 고친 뒤 RELEASES 행을 다시 쓰려면 vf 행을 지우고 `devtools vendor release` 를 다시(이미 있는 판은 바이트가 다르면 거부).
- `pmodel status --json` 불변 확인: `git archive HEAD` 를 /tmp 에 풀고 pmodel.toml 사본을 두 루트에 놓은 뒤 PMODEL_OUTPUT 을 같은 출력 루트로, PYTHONPATH 를 각 루트의 pmodel-core/src 로 돌려 `cmp` — 바이트 같았음. 작업트리의 pmodel.toml 사본은 끝나고 지움.
- 하네스가 `cd … && git …` 복합 명령을 거부 — git 은 단독 명령으로.
