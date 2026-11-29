---
name: conftest-negative-control
description: trainset tests/conftest.py 가 worktree src 를 sys.path 맨 앞에 넣어 PYTHONPATH 로 망가진 사본을 줘도 무시됨 — 음성 대조는 사본 디렉터리에 시험+conftest 를 함께 둬야
metadata:
  type: feedback
---
tools/trainset 시험의 음성 대조(규칙을 끈 사본으로 시험이 실패하는지)를 PYTHONPATH=<망가진 사본> 으로 돌리면 conftest.py 가 tests/../src 를 맨 앞에 넣어 진짜 코드를 불러 모두 통과해 버린다(EX4 에서 27 passed 로 속을 뻔함).

**Why:** 「규칙 끄면 실패」를 보였다고 착각하면 음성 대조가 빈 껍데기가 된다.
**How to apply:** 스크래치패드에 pmodel_trainset 사본 + tests/<시험>.py + 그 사본을 sys.path 에 넣는 conftest.py 를 두고 `--rootdir=.` 로 돌린다. 반대로 worktree 안 시험은 PYTHONPATH 와 무관하게 늘 worktree 코드를 쓴다. [[negative-control]]
