---
name: ingest-test-harness
description: ingest 시험 구조(합성·실제 발췌 두 층·오라클·CLI 실행·제품 음성 대조)와 쓰다 걸린 함정 — 다음 도구 시험을 지을 때 재사용
metadata:
  type: project
---
ingest 시험(2026-10-15, 계약 판 3)은 두 fixture 층 + 세 검사 층.

- **합성 층(커밋)**: `tools/ingest/tests/fixtures/make_synthetic.py` = 지어낸 문장·99xxxx 번호의 생성기 + 손 도출 기대값 EXPECT. 세션마다 tmp 에 build. CI 에서도 돈다.
- **실제 발췌 층(git 제외, D2-0059 ③)**: make_fixtures.py·corpus/·corpus_synth/·expected/ 전부 ignore. 없는 기계에서는 conftest 가 skip(ensure_fixture_corpus → None). 기대값에 원천 문장이 들어 있으면 생성기도 발췌다 — `test_committable_files_hold_no_real_source_text` 가 16자+ 한글 구절로 스캔(처음 돌렸을 때 make_fixtures.py 55구절을 잡음).
- 검사 함수는 문제 목록을 돌려주고 양성·음성 대조가 같은 함수를 씀(ingest_v3_lib.py). 제품 음성 대조는 `mutated_src`(src 를 tmp 로 복사해 문자열 치환, PYTHONPATH 로 사본 실행) — 대상 문자열이 사라지면 skip 하고 보고.
- 골든 기대값은 정확 문자열이 아니라 조각·순서·표 행·id 집합으로. 괘선 fallback 처럼 계약이 「바이트 그대로」라 정한 곳만 정확 비교.
- **Why:** 구현자가 동시에 src 를 고치면 결과가 흔들린다(한 번은 cli↔register 불일치 TypeError 상태를 만남). **How to apply:** 실패하면 다시 돌려 확인한 뒤 보고. 「박스문자가 든 연속 줄 = 표 구간」이라 공백 줄을 표 안에 넣으면 구간이 갈린다(합성 fixture 만들 때 걸림).
- 선언이 자주 바뀐다. 시험 쓰기 전과 보고 직전에 tool.toml·ingest.md 를 다시 읽는다. [[negative-control-required]]
- packages/pmodel-testing 쓰기는 D2-0062 ①(2026-10-16)로 허용됨(그 전엔 auto 분류기가 거부). 공유 오라클 dialect.py 는 _scan 이 줄마다 (역할, 컨테이너 열)을 내고 code_blocks·outside_code·gfm_tables·headings 가 그것을 공유 — 판정을 한 곳에서만 고칠 것. 시스템 python3 에 markdown-it 이 있어 CommonMark 독립 파서로 씀(venv 에는 없음; 토큰 map 으로 부모 항목을 찾음 — `- 1. …` 은 CommonMark 에서 bullet 안 ordered list 라 inline 으로 찾으면 틀림).

**QA 회차 3 추가(2026-10-16)**: 독립 오라클 `pmodel_testing/qa_oracle.py` 는 enums·kind_shape·**레코드 키 모양(record 문자열 파싱)**을 types.toml 에서 읽는다 — 계약이 바뀌면 사본 수정 없이 따라감(판 6 origin_model 이 작업 중에 들어와 바로 잡힘). 골든은 `fixtures/make_synthetic_qa_te.py`(main·collide 두 변형) + `ingest_qa_te_lib.run_qa`(정식 `register --params` subprocess). 소스 digest 시험은 사본을 `<root>/tools/ingest/src` 모양으로 둬야 저장소와 같은 키; 음성 대조는 env `PMODEL_TE_SRC_BASE` 로 망가뜨린 사본을 줌.
- 함정: 동시에 다른 에이전트가 선언(types.toml·tool.toml·manifest.py)을 올리면 전체 실패가 수십 건 늘어난다 — 실패를 「선언-구현 판 차이」와 「내 시험/제품 결함」으로 나눠 보고. 교차 음성 대조는 오라클이 모양 실패 레코드를 건너뛰면 무력해지므로, 아래 검사가 읽지 않는 키(origin_model)만 빠진 경우는 계속 검사.
- dialect 오라클은 「문단 바로 뒤 표」를 표로 봐야 함(GFM·markdown-it 은 표가 문단을 끊음) — 예전 `prev_kind != "para"` 조건이 표 뒤 붙은 문장(행으로 흡수)을 놓쳤다.

**재생성 회차(계약 판 6·규칙 판 6, 2026-10-16) 추가**: `test_ingest_regen6_te.py`·`test_ingest_regen6_qa_te.py`.
- 원천 바이트는 derivation_key 에 없다(원천 파일을 고쳐도 「재사용 3/3」). 그래서 「같은 내용·다른 parent」는 레코드 없는 원천 파일 추가 + 소스 사본 주석(digest 변경)으로 만든다(`build_two_versions`). 판 5 동작 음성 = parents_in_run {} + vendored lineage_problems 끄기.
- `uv run` 아래 `shutil.which("python3")` = venv(markdown-it 없음) → 조용한 skip 이었다. `ingest_v3_lib.python_with_markdown_it()` 를 쓴다.
- precheck 의 keyindex.lookup 이 포인터를 다시 적어, `_index` 삭제 뒤에도 완료 줄은 FOUND_INDEX(FOUND_SCAN 이 보이지 않음) — 보고함.
- 다른 에이전트가 tool.toml 을 고치는 동안엔 사본(errors.py·meaning.py) 대조 시험이 잠시 빨갛다 — 몇 분 뒤 다시 돌려 확인.
