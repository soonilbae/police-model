---
name: test-speed-split
description: 기본/전체 pytest 나누기(slow 마커) 함정 — -m 마지막만 이김, 하위 pytest 가 루트 addopts 물려받음, 종단 시험 시간의 정체
metadata:
  type: project
---
P0 spine 2회차 4번(2026-10-23) 재고 계획: work/team/p0-spine-2/T4-plan.md.

- pytest `-m` 은 마지막 것만 이긴다(addopts 의 -m 을 명령줄이 덮음). `-m "slow or not slow"` 는 gpu·network 까지 넣는다 → 전체 명령은 `-m "not gpu and not network"`. scratch 5시험으로 확인(pytest 9.1.1).
- test_p0_negative_controls `_pytest` 는 cwd=ROOT 로 하위 pytest → 루트 addopts 를 물려받는다. 대상 파일을 slow 로 옮기면 끝 코드 5 로 실패 → 하위 인자에 -m 명시 필요. pmodel-core test_negative_controls(cwd=tmp)·ingest regen6_qa_te(-c ini)는 영향 없음.
- smoke-and-repro skill 의 `pytest packages/pmodel-testing -q` 는 addopts 바뀌면 조용히 약해짐.
- 기본 묶음 시간의 대부분은 tiny 저장소 종단 시험: 단계 실행 1.49초 중 1.40초가 runner 폴링 백오프(자식은 0.22초).
- 측정 시 저장소를 안 고치려면 scratchpad 플러그인(-p, PYTHONPATH)으로 id 를 deselect 해 시뮬레이션.

**Why:** 시간 나누기가 음성 대조를 조용히 무력화하거나 GPU 시험을 CI 에 끌어들일 수 있다.
**How to apply:** 마커·addopts 를 바꿀 때 하위 pytest 를 띄우는 모든 시험의 cwd·ini 를 먼저 본다. 개수 보존은 id 목록 diff 로. [[p0-spine-acceptance]]

적용됨(2026-10-23): 기본 1,740개 132초 · 전체 2,185개 1,087초. 구조 시험 tests/ci/test_ci_pytest_split_te.py 가 addopts·CI 두 잡·명령 뜻(사본 프로젝트)·합집합을 지킨다. 새 tiny 종단 파일을 만들면 pytestmark slow 를 붙이고, 음성 대조 대상이면 하위 pytest -m 이 이미 명시돼 있다.
