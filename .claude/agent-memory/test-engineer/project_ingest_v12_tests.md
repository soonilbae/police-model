---
name: ingest-v12-tests
description: ingest 계약 판 12(메모리 외삽 제거·묶음 실패·재검토 10건·표식·글자 기준) 시험 — test_v12_*, 실질 전체 표본 때문에 바뀐 승인 도우미, 변이 시험 함정, T41 스크립트
metadata:
  type: project
---

2026-10-29 판 12 시험(구현자와 동시 — 돌려 보니 구현이 거의 서 있었음). 파일 `tools/ingest/tests/test_v12_{records,flags,script,lock,chunks}.py`, 변이는 `fixtures/v9_te/mutation_check.py` 번호 46~72([v12] 27종), 실데이터 `work/ingest-r4/te/t41_real.py`(표본→승인→전체→id 목록 대조).

- **실질 전체 표본(⑥)이 도우미를 또 바꿈**: 파일 하나뿐인 원천은 어떤 `files:1` 표본도 승인이 필요 → `run_qa` 자동 승인의 표본을 `{files:1, rows_per_file:1}`(oasst2 는 `{files:1}`)로, 파일이 하나뿐인 oasst2 합성 corpus 는 둘로(v10_lib 나무 나눔·v12 시험 둘째 파일). 실질 전체 표본으로 돌려야 하는 시험은 `V.run(..., force_approve=True)`(부분 표본을 먼저 돌려 승인). `_arts` 는 요청한 sample 과 같은 산출물을 고름.
- **변이 시험이 저장소 소스를 쓰는 함정**: `L.run_qa` 의 src 기본값은 저장소 소스 — 변이 사본을 쓰려면 `src=L.src_base()` 를 꼭 넘겨야 함(X.full 이 이걸 빠뜨려 id 충돌 변이가 MISSED 로 나왔었음).
- **manifest 만 지우는 흉내는 금물**: 최종 자리를 막는 「manifest 없는 디렉터리」는 제품이 일부러 거부함 → 후검사 실패 흉내는 산출물 디렉터리를 통째 지움.
- **동치/한계**: 원천 같음 변이(판 11)는 동치로 뺌. 묶음 시험은 `register.run_text_chunks` 에 가짜 `fn`(모듈 최상위 함수, job 은 JSON 직렬화 가능한 값만) + sitecustomize 로 `hfflow.process_hf_chunk` 의 n 번째 호출을 실패시키는 실제 명령 시험 두 겹.
- **스테이지별 parse error**: raw 는 깨진 줄도 「넘긴 것」으로 셈(parse error 는 text·qa 에서), text 는 지문만 읽으므로 질문/응답 비문자열은 text 에서 안 잡힘 — qa 4 대 text 1.
- **언어 거름 짝**: smoltalk2 `languages_allowed` 는 `language_index` 가 있어야 하므로 글자 기준 시험도 aya 색인 + 선호 글자 기준을 함께 건다(실제 배선과 같음). `records_language_register_only` 는 색인 몫 + 글자 몫 합.
- **Why:** 잠금·표식·글자 기준은 구현 선언 일치만이 아니라 틀린 입력이 이름으로 잡혀야 함. **How to apply:** 새 어댑터 시험 corpus 는 파일 둘 이상·행 둘 이상으로 지어야 승인 표본이 생김.
