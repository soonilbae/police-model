---
name: prep-v2-tests
description: prep 계약 판 2(PR-14~60) 시험 구조 — 점검 함수 레지스트리 + 변이 사본, 고정 벡터 오라클, 종단 도우미 W2, 발견한 결함, 함정
metadata:
  type: project
---
파일(tools/prep/tests/): `test_prep_v2_te.py`(시험·MUTANTS 표) · `prep_v2_te_checks.py`(점검 함수 `@check(이름)` — 임시 폴더 받아 문제 목록 반환, 빈 목록 = 통과) · `prep_v2_te_lib.py`(Env: 고정 대응표 사본+install_src, W2: 합성 상류+clean/cross 종단, run_check_in: 변이 사본 PYTHONPATH 로 같은 점검을 하위 프로세스에서) · `fixtures/make_surrogate_vectors.py`(독립 오라클 — 제품 import 안 함)+`surrogate_vectors.json`+`frozen_tables/` · `test_prep_v2_te_recipe.py`(PR-59). 판 1 시험은 prep_fixture.clean_params 가 판 2 파라미터를 더하고 conftest.World.run 이 표본→승인 흐름을 함.

- 음성 대조 = MUTANTS 항목 (id, 점검, {파일:[(옛,새)]}) — `slow`. 옛 글이 사본에 정확히 한 번 없으면 시험이 먼저 실패(조용한 무력화 방지). W2(tmp, edits)/Env.install_src 가 변이를 **그 뿌리의 tools/prep/src** 에 넣고 뿌리의 recipes/police/clean_tables 를 읽게 함(도구 ROOT = src 4단계 위).
- 종단 시험의 설정 표는 저장소가 아니라 Env 가 만든 사본(고정 이름·지역·호칭·표지표) — 계약 담당이 표·설정을 고쳐도 고정 벡터가 안 흔들림. PR-44 만 고정/저장소 설정 둘 다 돎.
- 함정: ru_maxrss 는 fork 한 부모 RSS 를 물려받음 → 메모리 시험은 small_parent=True(중개 프로세스). 입력 샤드 하나가 읽기 단위라 메모리 시험은 입력 샤드도 작게(W2.text(shard=25)). 가상 값 뒤 공백 같은 건 위생 11 이 지워 안 보임(바로 뒤 글자를 붙여 시험). `uv run pytest packages/pmodel-testing -k "p1_close or fx"` 는 7분, fx5 만 5분.
- 발견한 결함(2026-11-02): ① 필수 파라미터(hygiene/tables) 빠지면 precheck 가 assert 로 죽음(xfail strict) ② cross 학습 QA mask_tag 가 kind=keep 표지(<OECD>)에도 붙음(xfail strict, cross.py `mask_tags = mask_tag_map`) ③ prep.reserved_rule 은 생산과 같은 함수 재사용(같은 결함이면 둘 다 통과) ④ digits postcheck 복구 문구가 「convert 실행 중」. pdf2md 줄끝 공백 검사는 D2-0242 이후 문턱 미만이면 실패가 아니라 logs/line_end_reports.json 보고.
- 다른 도구 영향: tests/vslice Chain.clean_params 가 판 1 파라미터라 derive·mix 느린 시험이 prep 판 2 에서 깨짐(별도 정리 필요).

**Why:** 다음 회차에 같은 도구·계약 변경이 오면 MUTANTS 의 옛 글을 새 줄에 맞추고 고정 벡터는 JSON+스크립트로 재생성. **How to apply:** 새 PR 는 점검 함수 하나 + 변이 하나로 추가.
