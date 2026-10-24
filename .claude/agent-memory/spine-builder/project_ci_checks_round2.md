---
name: project-ci-checks-round2
description: scripts/ci 2회차(이식성 검사·ruff known_gap) 함정 — 낡은 공백 규칙과 「둘 다 제외」 요청 충돌, ruff 탐색 대신 git 목록, monkeypatch 된 subprocess 시험
metadata:
  type: project
---
P0 spine 2회차 B3(2026-10-23): check_portability.py 신설, run_ruff.py 에 [[ruff.known_gap]](rule = check|format|비움).

- 「known_gap 은 위반 0이면 낡아서 실패」 규칙 때문에, 위반 없는 파일(manifest.py·keyindex.py 의 check)을 「둘 다 제외」하라는 요청은 그대로 못 한다 → format 만 빼고 보고.
  **Why:** 낡은 공백 규칙이 바로 rc1. **How to apply:** 공백을 만들기 전 그 범위·모드의 실제 위반 수를 먼저 잰다.
- run_ruff 대상은 ruff 디렉터리 탐색이 아니라 _cilib.repo_files + 범위 필터 → glob 판정이 _cilib 하나로(ruff exclude glob 과 의미 갈라짐 방지). ruff 는 pyproject.toml 도 보지만 RUF 미선택이라 차이 없음.
- tests/ci 의 test_ruff_missing_exit_2 는 subprocess.run 을 가짜로 바꾼다 — ruff_cmd() 를 git 목록보다 먼저 불러야 함(파일 모드의 「범위 밖 → 넘김」은 ruff 없이도).
- 실제 sources.toml 은 다른 회차가 동시에 고친다 — 음성 대조는 git 목록을 rsync 한 scratch 저장소에서.
관련: [[project-toolchain-traps]], [[feedback-negative-control-required]]
- 이 기계의 uv 밖 python3 = anaconda — `-m ruff`·PATH ruff 모두 0.15.1(잠근 판 0.17.1 아님, format json 은 preview 전용 → rc2). run_ruff 는 uv.lock 판과 같은 후보(-m ruff → <root>/.venv/bin/ruff → PATH)를 고른다.
- 검사기 stdout 은 위반·알려진 공백·요약 세 모양만(tests/ci 공통 형태 시험) — 안내 줄은 stderr.
