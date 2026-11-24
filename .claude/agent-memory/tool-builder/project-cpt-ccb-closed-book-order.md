---
name: project-cpt-ccb-closed-book-order
description: cpt C-cb 닫힌 책 순서: 진행 중 생산자(MX-cb) 작업 공간 mix 를 임시 저장소 사본에 넣어 진짜 blend 로 대조·문답 문서가 반복 수를 부풀림(점검 ③)·report 사후 검사가 부분 산출 자리에서 입력 못 찾음·data. 검사 이름은 check_prefixes
metadata:
  type: project
---

cpt 구현 회차 C-cb(2026-11-24, docs/tools/cpt.md §15.34 — 계약 §15.33 · mix.md §38.3).

**알아낸 것:**
- 생산자(mix MX-cb)가 다른 작업 공간에서 진행 중이어도 진짜 산출로 대조할 수 있다: `git archive HEAD tools packages recipes` 를 tmp 에 풀고 tools/mix 만 그 작업 공간 사본으로 바꿔, 그 시험 재료(`blend_fixture.World(...).with_budget(over)` + `run_blend`)로 켬/끔 blend 를 만든 뒤 cpt 함수(boundary_problems·구간 조건·assemble_phased_file·gate·blend_recount)를 돌림. mix_fixture 의 REPO = 파일 위치 parents[3] 이라 저장소 꼴(tools/·packages/·recipes/)이 필요.
- 같은 doc_id 를 가진 문답 문서가 점검 ③ `blend_recount` 의 반복 수(occurrences_max)를 부풀림 → 손 fixture 로 preflight 를 돌려서 잡힘. mix 쪽 재셈도 closed_book 줄을 뺌.
- report(preflight) 사후 검사가 입력 binidx 를 처음 읽게 되자 실행 중 부분 산출 자리에서 `_find_dir` 가 입력을 못 찾음 → postcheck 호출에 train_dir 을 넘겨야 함(trace 쪽 ctx 는 이미 넘김).
- 계약 이름 `data.closed_book_after_source` 처럼 도구 앞머리가 아닌 검사 이름은 tool.toml `[tool] check_prefixes = ["data"]` 가 있어야 `postcheck_coverage` 를 지남.
- toolspec --write 는 errors.py 를 큰따옴표로 다시 써서 ruff format 이 되돌림 — 지정 파일만 ruff format.
- `pytest -n` 은 이 workspace 에 xdist 가 없음.

**How to apply:** 소비자 쪽 회차가 생산자 회차와 동시에 돌면 위 방법으로 진짜 산출 대조를 먼저 한다. 새 검사 이름 앞머리는 check_prefixes 부터 확인. [[project-cpt-c4-preflight]] [[project-cpt-c1-schedule]]
