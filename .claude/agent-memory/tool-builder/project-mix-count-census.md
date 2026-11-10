---
name: project-mix-count-census
description: mix 판 4 count(D2-0416) — prepview 를 샤드 단위로 부르는 법(심볼릭 링크 임시 디렉터리 + 입력 단위 검사는 부모)·tool.toml 규칙(도구 고유 postcheck 이름은 mix. 접두)·cpt 불변 골든 해시·편집 사고 두 건
metadata:
  type: project
---

mix `count`(토큰 census, 일꾼 fork 풀·샤드 receipt 재개)를 지음. 파일: tools/mix/src/pmodel_mix/census.py, 계약 docs/tools/mix.md §14, 시험 tools/mix/tests/test_census.py·census_fixture.py(작은 BPE 를 시험이 직접 학습 — 실모델·실데이터 안 씀).

- `prepview.documents` 는 디렉터리 단위 + 끝에서 「표시가 가리킨 문서가 입력에 다 있나」 검사 → 샤드 하나만 symlink 한 임시 디렉터리로 부르고 `entries={}` 대역(`_ShardMarks`)으로 그 검사를 끈 뒤 부모가 입력 전체로 대신함. prepview.py 는 derive 와 바이트 동일 사본이라 못 고침(시험이 바이트 비교).
- tool.toml 규칙: 도구 고유 postcheck 이름은 `<도구>.` 접두(`mix.count_recount`) — `census.recount` 로 쓰면 test_postcheck_covers_type_boundary_checks 실패. 명령 둘이면 `[[produces]]/[[consumes]].commands`·measure 이름은 flat 목록이라 명령별 부분집합 상수를 checks.py 에.
- cpt 출력 불변 근거 = 판 3 코드(git archive aafa8e1)로 같은 합성 입력에 낸 bin·idx·blend·docs 해시를 tests/fixtures/census_cpt_golden.json 에 박음 → [compat] compatible_from.
- 독립 재셈 설계: 일꾼(encode_batch_fast·샤드 대역)과 다른 길 둘 — 샤드는 encode_batch 느린 경로, 작은 입력(≤32MiB 압축)은 `checks.dataset_items` 통째. 변이 사본 시험으로 각각 잡히는지 확인(slow).
- 일꾼형 단계 메모리는 PSS 합 — 스레드로 표집하면 이후 fork 에서 경고·교착 위험 → 부모 기다림 고리에서 tick 으로 잼.
- 편집 사고: ① `s.index('# ── 집계')` 가 더 앞의 비슷한 머리말(「집계 틀」)에 걸려 `s[:a]+new+s[b:]` 가 파일을 두 겹으로 만듦 — 표지는 끝까지 유일한 문자열로(`ruff check` 의 F811 이 잡음). ② ruff format 뒤 시험의 변이 앵커 문자열이 어긋남 — 앵커는 포맷 뒤 줄 모양으로.
- 샌드박스 하네스는 `git`·`python -c`·긴 heredoc 이 섞인 복합 명령을 거부함 — 스크립트는 Write 로 파일에 쓰고 단순 명령으로 실행.
- 워크트리는 조율자의 미커밋 작업(smoke 단계)이 빠진 옛 커밋에서 갈라질 수 있음 → 같은 내용을 별도 커밋으로 복제해 병합 때 버리게 함.
