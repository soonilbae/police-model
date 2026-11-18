---
name: project-mix-v7-m3-rl
description: mix 판 7 M3 rl — 산출 둘 한 명령(열쇠·partial 따로)·계보 색인이 실행 시간 거의 전부(캐시+고정 외삽)·소스 편집이 돌고 있는 시험의 source_digest 를 바꿈·status 읽기 전용 작업 공간 만드는 법
metadata:
  type: project
---

mix 판 7 M3(2026-11-18): `rlmix.py`(명령 rl → `mixed_rl_tasks` + `mixed_preference_jsonl`), `RlParams`, 시험 `tests/{rl_fixture,test_rl_mix}.py`, 회차 메모 mix.md §22.

- **산출 둘 한 명령**: 역할마다 본문 role·열쇠·`P.Partial`(스테이지 이름 다름)·`ArtifactWriter`·`exposure.jsonl.zst`·measures 를 따로. 재사용은 둘 다 열쇠 적중일 때만. `[[produces]]` 역할 둘은 spine 이 받음(`spec.load_tool(tool.toml, strict=True)` 로 확인 — 경로는 디렉터리가 아니라 tool.toml). cli `run` 의 대표 역할은 `rlmix.ROLE`(= tasks_mixed).
- **시간은 계보 색인이 거의 전부**: `S.lineage_index` 는 정제 문서 **전체**(글 포함)를 읽음 → 실표본 13 입력 precheck 만 약 4~5분(첫 판은 사후 검사가 같은 입력을 셋 더 읽어 7분+). 입력은 content_id 로 불변이라 `(루트, content_id)` 캐시로 한 번만 읽고 run 끝에 비움. 외삽은 `fixed_seconds`(입력 적재·계보)를 넘겨야 함 — 안 넘기면 상류 비율(MRC 1,853배)이 시간·메모리를 수백 배 부풀림.
- **소스를 고치면 돌고 있는 시험의 source_digest 가 바뀜**: 시험 도중 params.py 를 편집했더니 test_mx05(재사용 `cached True` 기대)가 실패 — 기준 시험은 편집 없이 따로 돌릴 것. 건조 실행 중에도 src 를 건드리지 말 것.
- **실표본 관찰**: 과제 trainset 표본(limit 200) 14개 중 법령(조 번호·빈칸·기한 계산)이 대부분(7,472/8,459), 법령 한 조문에 과제 100~200개(노출 열쇠 집중), 선호 쌍은 MRC 016·뉴스 둘뿐 32(기권:답 1:1). 기한 계산 과제의 form 이 mcq 여도 chance 0.0(열린 답 RL).
- **status 전후**: `git archive -o work/.../base.tar HEAD` → 풀어서 기준 트리, 두 트리에 pmodel.toml 복사 + `output` 심볼릭(읽기 전용 사본: `_registry`·`_index` 복사, 나머지 링크). `status --json` 이 2분 넘게 걸림 → run_in_background. 끝나면 트리의 pmodel.toml·output 링크는 지울 것.
- 하네스: heredoc·`git archive | tar` 파이프·`sleep N && …`·`pkill -f` 패턴(자기 명령줄이 걸려 bash 가 죽음) 거부/주의, Monitor 도구 없음 — 오래 걸리는 것은 `run_in_background`.
- 기준 시험(`test_census::test_measure_names_declared_in_tool_toml`)은 measure 이름 합집합 시험이라 새 명령의 이름 집합을 한 줄 더해야 함. CPT_MEASURES 에서 새 전용 집합을 빼야 cpt 의 `artifact.measures_present` 가 안 깨짐(M1·M2 와 같은 규칙).
