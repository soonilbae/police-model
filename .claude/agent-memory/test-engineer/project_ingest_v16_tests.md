---
name: project-ingest-v16-tests
description: ingest 판 16 묶음 B(json_qa_records·dialogue_records·mrc_paragraphs) 시험 — 레시피 사본 멱등 도우미·승인 전체 실행 도우미·열 판정 시험의 가운데 파일 규칙
metadata:
  type: project
---

`tools/ingest/tests/` 에 `v16_lib.py`(실행·읽기 도우미)·`v16_data.py`(지어낸 입력 생성기)·`test_v16_{mrc151,qa_shapes,dialogue,archives,lock,inputs,repro,rows_regress}.py`. tool-builder 의 fixtures/v16_dev 는 쓰지 않음(구현자 가정이 시험에 들지 않게).

- **레시피 사본(`X.make_recipe`)은 멱등**: 진짜 recipes/police 를 복사(config.local.yaml·pilots·ledger 제외)해 묶음 B run 이 주석이면 풀고 이미 풀려 있으면 그대로. 계약 소유자가 공유 파일을 정리하는 중이라 tool-builder 의 recipe_b.make_recipe 는 이미 정리된 뒤 TOML 중복 키로 깨졌음.
- **잠금 어댑터는 `X.run_full`**: 표본 한 번(`files:1,rows:1` 등 — 실질 전체가 아니게 글로브 하나에 파일 둘↑ 또는 행 둘↑ 필요) → 그 raw 디렉터리 이름 12자로 사본 config.local.yaml 에 승인 → 같은 out 에서 전체 실행. 승인 파일은 try/finally 로 지움.
- **표본은 글로브마다 층화**: 글로브가 하나뿐이면 `files:1` 은 파일 하나(RAG 의 `*/*/*.json`). `files:N` 이 모든 파일을 고르면 실질 전체 표본이라 거부(rc 2).
- **열 판정 시험은 가운데 파일**: precheck 가 패턴마다 첫·끝 파일을 먼저 봐서 이름이 맨 끝이면 변이(표본 파일만 훑기)가 안 잡힘. 표본에 안 드는지는 올바른 모양 decoy 로 같은 표본 실행을 돌려 고른 파일 집합이 안 변하는 자리를 찾아 가림(`test_shape_scan_covers_files_outside_the_sample`).
- **원천 문장 순서**: 같은 키 다른 본문은 원천 파일 정렬(한글 음절 코드순) 첫 출현이 본 id, 나머지 `:2`.
- **실데이터 모양 함정**: 009 는 발화마다 `context.contents=[{documentID:null,…content:[]}]` 빈 꼴이 붙음(참조 아님). 119 질의응답 `instructs[].meta=[{category,type}]` 네 범주(persona/task/output/question).
- **발견한 구현 결함(보고함)**: `ingest.record_document_closure` 가 레코드(data[] 원소) 하나가 문서 둘 이상을 내면 문서 수를 레코드 수로 세어 떨어짐(v12 mrc016 도 같음 — 기준 커밋으로 확인). 119 유해질의 `level1_type` 등은 계약(§11.6)이 metadata.src 인데 구현은 answer.labels.
- 변이 112~128 (mutation_check.py 끝). 전부 CAUGHT(118 은 가운데 파일 규칙으로 고친 뒤).

**후속(D2-0277 정리 회차)**: qa_oracle `_label_exempt` 가 summary 도 받음(types.toml 표식은 오라클이 enum 에서 읽어 목록 사본 없음). 읽지 못하는 파일 = raw parse_error 1 로 계속(B·json_records, 구현됨). 접두 표식·극성 경계는 `test_v16_archives.py::BOUNDARY`(독립 오라클 = 규칙 문안). 남은 빨강: 과제 글에만 따옴표가 있으면 어댑터는 표식 없음·postcheck(qachecks)는 접두 표식 → `qa_triage_recheck` 로 실행 전체가 떨어짐(구현 결함). 요약 summary1 만 있는 파일은 구현이 summary1 기록을 냄(계약 「둘 다 비면 기록 없음」과 모호 — 시험은 고정 안 함). 변이 129~132. 승인·미완단계 시험은 어댑터 셋마다 원천 하나(시간 예산).
