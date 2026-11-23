---
name: project-mix-corpus-dir-argv
description: mix blend 등 --corpus-dir 거부(argparse 2) — runner 가 모든 명령에 늘 넘김·새 명령 파서는 공통 함수로·시험은 runner.py argv 문장을 읽어 자로·sft 시험 38건 HEAD 기존 실패
metadata:
  type: project
---
2026-11-23 mix §37(커밋 cd7d087): spine runner.py 는 모든 실행 명령에 `--params --out --run-dir --corpus-dir`(+`--precheck-only`)를 넘긴다. 판 7·9 에 더한 sft·sft-instruct-start·blend·rl 파서가 `--corpus-dir` 를 빠뜨려 `pmodel run blend_main` 이 끝 코드 2 로 멈춤.

- **Why:** 명령마다 add_argument 를 손으로 되풀이하면 새 명령에서 빠진다. 단위 시험은 cmd_run 을 직접 부르므로 argparse 를 안 거쳐 못 잡았다.
- **How to apply:** 새 실행 명령은 `cli.RUN_COMMANDS`·`add_run_args` 로만. 시험 `test_cli_argv.py` 가 runner.py 의 argv 조립 문장을 정규식으로 읽어 자로 씀(spine 이 인자 더하면 먼저 깸). argparse 거부는 _frame 선례대로 분류 없는 2(run-dir 를 몰라 status.json 못 씀).
- 그림자 blend --limit 1000: 시작 전 검사 약 6분 통과, 본 실행 608초·RSS 8.7GB·산출 완료(9.3천만 토큰). 그림자 루트는 mix·pbench 를 진짜 폴더(자식 symlink), _runs·_partial 은 빼고, params.json 은 실패 attempt 것을 복사.
- 같은 날 mix 시험 38건(sft·rw·ps·v8·scale sft)이 HEAD 에서도 실패 — 설정 police_share_extra_targets·police_statute_ids_* 가 시험 재료와 어긋남(config_value_mismatch). 내 회차와 무관.
