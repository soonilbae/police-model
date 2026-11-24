---
name: feedback-pytest-k-and-full-suite-time
description: 시험 묶음을 한 명령으로 돌릴 때 -k 는 모든 파일에 걸려 다른 파일 시험을 전부 뺀다 · pmodel-testing 전체는 남의 작업과 겹치면 50분을 넘김(2026-11-24)
metadata:
  type: feedback
---
2026-11-24 배치 불변 배선 회차에서 겪음.

1. `pytest A.py -k cf1 B.py C.py` 는 -k 가 B·C 에도 걸려 「3 passed, 38 deselected」 — 다른 파일 시험이 하나도 안 돎. cf1 은 따로, 나머지는 따로 돌린다.
2. `pytest packages/pmodel-testing` 전체가 status·decide·다른 작업트리 시험과 겹쳐 50분 상한에서 약 60% 지점까지만 감(실패 0). 배선 회차는 관련 시험(cf1 3 · 레시피 배선 시험 · test_contract_types/structure · test_domain_vocab · test_p0_contract · test_dialect_checker · pmodel-core test_config_spec — 합쳐 약 1분)을 먼저 돌려 근거로 삼고, 전체는 상한을 넉넉히(90분+) 두거나 보고에 「부분 실행」으로 밝힌다.
3. status 전후 대조는 git archive HEAD 사본(+config.local 복사, pmodel.toml 의 corpus/output/work·이미지 python 을 main 절대경로로)으로 「전」을 먼저 띄우고 바로 편집해도 오염 없음 — 이번에 각 약 40분, 211 단계 차이 0.

관련: [[feedback-worktree-status-diff-and-venv]] [[feedback-new-forms-as-new-run-and-status-snapshot]]
