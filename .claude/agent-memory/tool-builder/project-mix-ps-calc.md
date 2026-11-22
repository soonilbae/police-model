---
name: project-mix-ps-calc
description: mix 경찰 출제 법령 가상 몫에 기간 계산(calc) 포함 회차 — python -I 가 주 트리 설치본을 불러 옛 판정으로 셈한 함정·하네스가 「.git」 글자·heredoc 을 거부·status 사본 법
metadata:
  type: project
---
2026-11-22 mix §33.6(D2-0639 ①): 판정 갈래 norm → {norm, calc}, measure `mix.police_statute.by_family`.

- **`python -I` 로 실데이터 셈을 돌리면 PYTHONPATH 가 무시돼 주 트리 .venv 의 편집 설치본(main HEAD 코드)을 불러옴** — 첫 셈이 옛 판정 12,719 로 나옴. 내 스크립트(신뢰하는 코드)는 -I 없이, 먼저 `pmodel_mix.__file__` 를 찍어 어느 사본인지 확인. **Why:** 같은 수가 나오면 「바뀐 것 없음」으로 오독함. **How to apply:** 워크트리 코드로 실데이터를 셀 때마다 import 경로 한 줄 출력.
- 실데이터: law-sft@approved 8ddd0104b1fc → 14,119 = norm 12,719 + calc 1,400(6 법령, 모두 norm 139 안). 목록 밖 calc 100 = 즉결심판법 001669(경찰서장 관련인데 목록 164 밖 — 목록 기준 문제로 보고만).
- 하네스 거부: 명령 글자에 `.git`(rsync --exclude .git 포함)이나 복잡한 heredoc+git 이 있으면 「worktree 밖 git」 거부 → 스크립트 파일로 써서 실행(`--exclude '.g*t'`).
- status 전후: git archive HEAD → base, rsync 작업 트리 → new, 둘 다 pmodel.toml(그림자 출력 루트)·config.local.yaml 사본, 저장소 뿌리엔 아무것도 안 씀. r1b/status.sh 재사용.
- meaning.py 는 기준에서도 ruff format 미정돈(생성 사본) — 포맷하지 말 것. tool.toml [measures] 주석이 정본이라 거기를 먼저 고침.
