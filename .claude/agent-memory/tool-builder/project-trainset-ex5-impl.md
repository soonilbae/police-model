---
name: trainset-ex5-impl
description: trainset EX5-impl(2026-11-29) — R2′ 항·호 꼬리표 anchor 는 띄어쓰기 지우기 전에 갈라야 함, 결합 방식 union 은 info 칸 없이 바이트 불변, toolspec 은 python -m pmodel_trainset toolspec 로
metadata:
  type: project
---
EX5-impl(커밋 c7fa802, 가지 worktree-agent-a0b8efaac3bcb66ef) 에서 알게 된 것.

- 원천 anchor 는 「제23조의2 ① 2.」·「제62조 1.」처럼 조 열쇠 뒤를 띄어 씀. 띄어쓰기를 먼저 지우면 「제270조의2 3.」→「제270조의23.」으로 다른 조가 됨 — 가름은 지우기 전에. 설계 자(r2x.py)는 숫자로 이어지는 꼴을 통째로 버렸지만 상태 바뀌는 조 0 이라 129 가 같았다.
- `python -m pmodel_trainset.toolspec --write` 는 아무것도 안 하고 rc 0(모듈에 __main__ 없음) — 반드시 `python -m pmodel_trainset toolspec --write --sync-copies` 후 `--check`.
- 시스템 python3 에는 pmodel_core 가 없어 test_ex2_contract::test_2232_pool_content_id 하나가 실패 — 시험은 /home/police-model/.venv/bin/python 로.
- 낡음 전후: worktree 에 임시 pmodel.toml(output_dir = 그림자 루트 — _index·_registry·_runs 사본, 나머지 링크) + git archive HEAD 사본에도 같은 pmodel.toml. 전후 같음 확인 뒤 worktree 의 pmodel.toml 은 지움.
- 결합 방식 기본값 바이트 불변: union 이면 info 에 combine 칸을 아예 안 넣음(reviewers_required 2 그대로).

**Why:** 수치가 설계와 같아도 셈 방법이 다르면 다음 회차에 갈라진다; 생성기 진입점 착각은 조용히 통과한다.
**How to apply:** 꼬리표·anchor 를 다시 만질 때, toolspec 을 돌릴 때. [[trainset-ex4-impl]] [[conftest-negative-control]]
