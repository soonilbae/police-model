---
name: project-ingest-v12-chunk-fail-and-full-sample
description: ingest 판 12 구현에서 배운 것 — 묶음 풀은 워커 수만큼만 제출해야 「시작 안 한 묶음 취소」가 서고, 실질 전체 표본 거부(⑥)가 단일 파일·단일 레코드 합성 fixture 의 표본→승인 흐름을 깸
metadata:
  type: project
---

묶음 실패 fail fast 는 `register.run_text_chunks` 에서 워커 수만큼만 제출(느린 제출)하고 `wait(FIRST_COMPLETED)` 로 영수증을 끝나는 순서로 씀 — ProcessPoolExecutor 에 전부 submit 하면 호출 큐에 든 묶음은 cancel 이 안 돼 「시작 안 한 묶음」이 정해지지 않는다. 분류는 `chunkerr.py`(InputReadError 는 `hfdata.read_slice` 래퍼가 반복자 예외를 바꿔 올림, OSError 는 errno 로 disk_full/output_not_writable).

**Why:** 계약 §17.3 ① 의 `chunks.cancelled` 가 결정적이어야 시험(T31)이 서고, 읽기 예외는 jsonl 한 줄 오류(레코드 하나)와 구분돼야 했음.
**How to apply:** 새 병렬 단계를 만들 때도 같은 풀 모양을 쓰고, 워커 예외 클래스는 인자 하나(문자열)만 받게(pickle).

판 12 ⑥(표본이 고른 파일=전부이고 행 상한 ≥ 최대 레코드 수면 전체 실행으로 봄)은 파일이 하나뿐이거나 레코드가 한 개뿐인 합성 원천을 표본으로 승인할 수 없게 만든다. 내 자기 시험은 `files:1,rows:2`(oasst2 는 `files:1`)로, test-engineer 라이브러리는 `files:1,rows_per_file:1` 로 사전 표본을 돈다. 레코드 1개짜리 파일만 있는 합성 원천은 fixture 를 키워야 한다(test_ingest_qa_te::test_recipe_all_enabled_sources_e2e 가 그 사례).
