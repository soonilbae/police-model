---
name: project-mix-ex3-eg4
description: mix EX3+EG4(기출꼴 받기): 시험 중 src 를 고치면 기준선이 오염 — HEAD 사본 트리로 기준선·status, status 는 링크 말고 실제 사본이어야 함
metadata:
  type: project
---
2026-11-26 mix 회차 EX3(규칙판 exam_sft_jsonl human·응답 꼴 면제·exam-first-1·mix.exam)+EG4(exam_gen_sft_jsonl 문서 단위 계보 — prepview 학습 뷰 sha) + sft_fixture WIRING 실키 일곱. 회차 메모 mix.md §40.

- **기준선 시험을 돌리는 중에 src 를 고치면 오염**: mix 시험은 하위 프로세스로 `tools/mix/src`(살아 있는 트리)를 부름. 기준선 = `git archive HEAD tools/mix` 를 tmp 트리에 풀고 나머지는 링크 + `PYTHONPATH=<사본>/tools/mix/src` + `--rootdir <사본>`. tests/·scripts/ 링크도 필요(test_mix_te 가 REPO/tests/vslice 를 읽음).
  **Why:** 기준선 수치가 틀리면 「새 실패 0」 주장이 무너짐. **How to apply:** 고치기 전에 기준선을 먼저 끝내거나 사본 트리로.
- **pmodel status 기준 트리는 tools/·packages/·recipes/ 를 실제 사본으로**(링크면 「소스가 기준 디렉터리 밖」 artifact_invalid).
- **전체 `pmodel status --json` 이 2026-11-26 에 50 분+ 계산만(파일 읽기 0)** — 내 도구를 쓰는 단계만 `--stage <단계>` 로 두 트리 대조하면 1~2 분.
- 기준선(HEAD 2180740) mix 시험 40 실패 + 9 오류 — 대부분 config_value_mismatch(WIRING 에 실키 없음) + is_a 사본에 exam 두 타입 없음.
- 생산자 share_tags_known 은 명령마다 다른 config 키를 읽음(build = police_share_targets, exam·exam_gen·examgen = police_share_extra_targets) → 대조 짝을 입력 타입으로 가름.

[[project-mix-sq1-sft-filters]] [[project-mix-v8-m4]]
