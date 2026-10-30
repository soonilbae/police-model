---
name: ingest-v9-tests
description: ingest 계약 판 9(일반 분야 어댑터 6개) 시험 묶음 — test_v9_*.py·v9_lib·make_v9·mutation_check 구조와 동시 구현 중 걸린 함정
metadata:
  type: project
---
2026-10-29 판 9 시험(구현자와 동시 작업). 파일: `tools/ingest/tests/test_v9_{declare,replay,dialogue,pairs,safety,identity,negative}.py`, 공통 `v9_lib.py`(오라클 rel_of·qgroup·with_suffixes·sample_rows, 세션 캐시 run()), 생성기 `fixtures/v9_te/make_v9.py`(원천 13행 이름·열 모양만 실제와 같고 문장은 지어냄 — corpus/ 스키마만 읽어 옮김), 제품 음성 대조 `fixtures/v9_te/mutation_check.py`(src 사본에 결함 하나씩 심고 시험이 빨개지는지; env PMODEL_TE_SRC_BASE 를 v9_lib 가 in-process import 에도 적용).

- `make_v9.build(corpus, key, locations=실제 sources.toml location)` — 레시피 전체 e2e(`test_recipe_all_enabled_sources_e2e`)가 hf_* 13 run 이 켜진 뒤 이 생성기로 합성 원천을 깐다.
- **함정**: 구현자가 src 를 고치는 중에 돌리면 derivation_key(소스 digest 포함) 비교 시험(test_ingest_repro 둘, test_params_bare…)이 한두 번 빨개졌다가 단독 재실행에서 통과 — 실패하면 단독 재실행부터. 구현이 선 뒤에도 qaflow 의 answer_position_hist 는 choice 만 세던 선행 틈(graded·preference)이 있었음(나중에 채워짐).
- 선언 해석 정한 곳(보고함): 첫·끝 파일만 열 확인(가운데 파일은 안 봄) — 시험은 첫 파일을 깨뜨림; register_only_subsets 겹침 오류 이름이 선언에 없음(실제 param_not_applicable/params.subsets_known); 선호 레코드 group_id 형식이 §14 에 없음; oasst2 경로 변조를 잡는 postcheck 없음(xfail strict 탐침).
- **Why:** 구현 선언 일치만 보면 안 되고, 깨뜨린 입력과 심은 결함이 이름으로 잡혀야 함. **How to apply:** 다음 어댑터 회차도 같은 틀(독립 오라클 + 입력 깨뜨림 + src 변이)로.
