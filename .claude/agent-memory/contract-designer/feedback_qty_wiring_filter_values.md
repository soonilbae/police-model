---
name: feedback-qty-wiring-filter-values
description: 판정 필터 값·소표본 배선(QG-wire3 2026-12-05)에서 확인한 함정 — 지시 설정 꼴 ↔ 엄격 파라미터 모델, 짝 대조 시트 대상, measure 는 나중에 못 붙임, 비결정 서빙의 비교 도구 공백
metadata:
  type: feedback
---
1. **지시받은 설정 덩이 꼴을 params.py 엄격 모델(extra forbid)에 대 볼 것** — `qa.gen.inspect.mass` 다섯 칸을 통째로 `mass` 에 넘기면 InspMass(칸 셋)가 거부 → 하위 덩이 `sample` + 형제 잎으로 나눔. 「표 판 이름 + 표」를 받는 파라미터(filter_table)는 레시피가 dict 를 못 지으니 `name` 칸을 표 안에. 확인은 spine `recipe.load_bundle` + `cfg_get` 로 값을 풀어 도구 모델 `model_validate`(ArtRef path 는 `<output>/…` 꼴) + 도구 시작 전 검사 함수(v3_param_findings·serve_findings) 직접 호출 — 실행 없이 몇 초.
2. **짝 대조 시트(compare_report)는 대상 = 신규판** — 「ⓠ 는 판 2 기준」 문구와 부딪히면, 신규판 권한 표가 새 검사 모두 보고만이면 처분 규칙이 같다는 근거로 한 시트에서 읽고 이유를 계약에 적음(시트 둘 = 판독 두 배).
3. **measure 칸은 끝난 run 에 나중에 못 붙임**(spine 재사용) — 판정 재료 measure(cpt_len)가 미구현이면 그 run 순서를 구현 커밋 뒤로 계약·레시피 주석에 박음.
4. **비결정 서빙을 사람이 받아들이면 기존 비교 도구가 쓸모없어짐** — qg-compare 는 bytes 없이도 후보 id 같음을 요구 → 집계 비교 모드를 구현 요청으로.
5. 「점검이 집계에 들어가나」 질문엔 지표별 재료 칸·있음/없음 표 + 묶는 도구 자리(구현 요청)로 답함 — 조율자 손 집계는 임시.
6. 레시피 실단계에 YAML 닻·별칭은 선례가 없어 풀어 씀(로더 지원 미확인). config 쪽 닻 추가는 값 불변이라 안전(cf1·status 불변 ㉠).

**Why:** 이 회차에 지시 꼴 그대로 넣었으면 도구가 시작 전 검사에서 거부했고, 검증 셋을 먼저 돌렸으면 양 지표가 영영 비었음.
**How to apply:** 사람 결정 값을 설정 덩이로 옮기는 배선 회차마다. 관련 [[feedback_qgen_multi_command_traps]] [[feedback_mass_production_sharding]] [[feedback_filter_accuracy_design]] [[feedback_serving_bench_and_method_compare]]
