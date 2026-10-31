---
name: ingest-v14-tests
description: ingest 판 14(묶음 A — json_records·register_files) 시험 — test_v14_docs·test_v14_register_sample, v14_lib, 레시피 e2e 에 합성 원천 추가, 닫힌 목록 갱신 지점
metadata:
  type: project
---

2026-10-30 묶음 A 시험(구현은 판 15 가 이어서 동시에 바뀜). 파일 `tools/ingest/tests/{v14_lib,test_v14_docs,test_v14_register_sample}.py`, 변이 mutation_check 번호 91~99([v14] 9종).

- **새 장부 칸·측정이 닫힌 목록에 걸림**: 공유 오라클 `pmodel_testing.origin_rules.RECORD_EXCLUDE_REASONS` 에 `duplicate_record`·`declared` 를 더해야 판 9~13 시험 44건이 풀림. 측정 null 목록(`test_ingest_cli`·`test_ingest_qa_te` 의 cond_null)에 새 null 가능 측정(`records_declared_excluded`)을 더함.
- **버전 고정 시험은 선언을 읽게**: `test_v13_compat` 의 판 13 고정·`ADDED_PARAMS_OMIT_IF_DEFAULT` 빈 튜플 고정을 tool.toml since·실제 파라미터 필드로 바꿈. 예약 이름이 비면(모두 구현으로 옮겨 감) `adapter_not_implemented` 시험은 구현 목록에서 한 이름을 뺀 합성(`monkeypatch.setitem(checks.IMPLEMENTED,…)`).
- **새 run 을 켜면 레시피 e2e 에 합성 원천**: `v14_lib.build_synthetic`(glob 마다 파일 둘·레코드 둘 이상) + PDF 셋 + 승인 표본(json_records·register_files 도 잠금 — `LOCKED_ADAPTERS` 도우미에 더함, register_files 는 행 상한이 없어 `files:1`).
- **spine 시험은 이 기계의 승인 값에 기대지 말 것**: 임시 저장소(도구 복사 + config.local.yaml 뺀 레시피)에서 `PMODEL_CONFIG`.
- **합성 문서 입력 함정**: 각 location glob 에 파일이 ≥1(없으면 input_missing), 승인용 부분 표본이 되려면 glob 마다 파일 둘·파일마다 레코드 둘 이상(stratified `files:1` 은 glob 마다 하나). 열 판정이 모든 파일을 본다는 시험의 깨뜨릴 파일은 경로 순 첫·끝이 아닌 가운데(첫·끝은 precheck 가 먼저 잡음).
- 구현 결함 후보(보고함): 121 파일 이름-유형 불일치 파일의 장부(records_read 와 parse_error 셈이 안 맞아 `record_document_closure` 실패).
- **Why:** 새 어댑터의 거름·층화·잠금은 변이로 실제 빨개져야 믿음. **How to apply:** 판 16(묶음 B)·판 15 시험도 같은 틀 — 합성 원천은 v14_lib 에 더함.

## 판 15 덧붙임(2026-10-30)
- 파일 `test_v15_exclusions.py`(C1~C5·C9)·`test_v15_extrapolation.py`(C6~C10)·변이 100~108. 외삽 식이 두 몫(`bytes_parse_rows_build`)으로 바뀌어 판 11 q 식 시험 25건을 새 식으로 고침(키 4개↔6개, 읽은 바이트 = 읽은 행 그룹 통째 — 안분 아님, 후검사 배율은 바이트 비).
- **변이 격리**: 짝 검사 변이는 한 조건만 어긋난 격리 사례(양쪽 목록에 있고 정답만 같음 / 질문만 다름)가 있어야 잡힘 — 여러 조건이 겹친 사례는 다른 검사가 가림.
- 믿기 어려움 경계는 `cli.estimate_reliable`·`RELIABLE_MIN_*` 상수 + 가짜 run(`_fake_run`)의 `run_timings` 로 999/1000·0.99/1.0 — e2e 로는 변동 몫(시간)을 못 정함.
