---
name: vslice-upstream-fixture
description: 세로 한 줄(게시판 27) 합성 상류·수용 시험 하네스 tests/vslice — 구조, 도구 단독 실행 규약, 쓰다 걸린 함정(postcheck 인자·status error_type·precheck-only status 없음·resolved_config 와 content_id)
metadata:
  type: project
---
자리: `tests/vslice/{make_upstream.py, vslice_lib.py, conftest.py, test_vslice_upstream.py, test_vslice_chain.py, fixtures/}` + 도구별 `tools/<도구>/tests/test_<도구>_te.py`(내 손은 `_te` 이름만 — 도구 conftest 는 구현자 몫이라 vslice_lib 를 importlib 로 읽음).

- 검사 층: spine(verify_dir·resolver) · 독립 오라클 `pmodel_testing.artifacts` · ingest 재계산 함수 · 계약 문안 독립 재계산(vslice_lib: norm1·조문 헤딩·적격·판시사항 분절·expected_registry·MMIDIDX).
- 도구 단독 실행 = `python -m pmodel_<도구> <명령> --params <run>/params.json --out <out> --run-dir <run>`, params.json 꾸러미 `{bundle_version, params, outputs{역할: 이름}}`. 실 status 의 error_type 은 "precheck" 일 수 있음 → 오류는 `failure_errors()`(failures[].error ∪ error_type)로 봄. `--precheck-only` 는 status 를 안 씀 → 출력 문자열(`says`)로.
- postcheck 개발 명령은 위치 인자 `postcheck <dir>`(prep), ingest 는 `--artifact` — 하네스가 차례로 시도.
- 음성 대조 재료는 `recommit`(사본을 고쳐 ArtifactWriter 로 다시 확정 — manifest 는 맞고 내용만 틀림). 권리만 바꿀 땐 name 을 바꿔야 함(content_id 같으면 기존 자리에 정착).
- `make_fixture_registry`: 계약 문안으로 계산한 보존 ID 판을 가짜 pbench 산출로 — prep·derive 를 pbench 와 떼어 시험.
- 함정: 같은 실행의 두 산출물은 resolved_config(params 전체)를 공유해 params 하나만 바꿔도 둘 다 content_id 가 바뀜(CK-02 「checkpoint 만 달라짐」과 충돌 — 계약 질문으로 올림). 실제 괘선 표는 표시 폭(한글·괘선 2칸)으로 열이 맞음(PR-01). `spec_from_file_location` 모듈의 dataclass 는 sys.modules 등록 먼저. 토크나이저 fixture 는 fixture 문장으로 학습 — 문장을 바꾸면 make_tokenizer.py 로 다시 생성(골든 --check 시험).
- 다른 팀 파일을 정규식 루프로 열지 말 것(tools/*/tests 루프가 ingest·pdf2md 시험 파일 mtime 을 건드림 — 내용 불변이었음). [[ingest-test-harness]] [[p0-spine-acceptance]]
- 2회차(D2-0189·0191): spine 실제 경로 하네스 `tests/vslice/vslice_spine.py` — 레시피 별칭을 @v1 로 바꾸면 S1 을 꺼도 @v1 이 풀려 음성 대조가 서지 않음 → @approved 그대로 두고 `approve()`(승격 장부 promote 사건 흉내)로 사람 승인을 대신. 음성 대조는 `Chain.fork(dest)`(루트 통째 복사) 뒤 `recommit(..., out=ch.out)` — fork 전 변수의 경로는 옛 루트라 out 을 꼭 줌(빠뜨려 옛 루트에 쓴 적 있음).
- 하네스 tiny 모델 max_seq 가 짧으면 eval 이 길이 초과 문항을 빼서(⑲) 결과가 거의 빔 — 512 로.
- 같은 프로세스에서 spine 을 부르는 하네스는 env(PMODEL_CONFIG 등)를 꼭 되돌릴 것 — 남기면 뒤의 다른 손 시험(하위 프로세스가 env 를 물려받음)이 묶어 돌릴 때만 흔들림. 가짜 엔진(PMODEL_EVAL_ENGINE=fake, workspace 인터프리터)으로 eval 몫 대부분을 zstandard·GPU 없이 돌림.
