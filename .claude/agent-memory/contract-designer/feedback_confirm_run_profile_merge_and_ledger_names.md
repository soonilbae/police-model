---
name: feedback-confirm-run-profile-merge-and-ledger-names
description: 끝난 run 이 덩이째 읽는 프로필을 확인 run 에만 조금 바꿀 때 YAML 병합 키(<<)로 파생 덩이 · 동시 회차 중 장부 번호는 회차 이름으로 · 31B 생성 run 추가 시 닫힌 목록 시험
metadata:
  type: feedback
---
R-qg-crit-wire(2026-12-05 — qgen 확인 표본 다섯 단계 실단계) 에서 굳힌 것.

1. **덩이째 읽는 프로필(qa.gen.cpt)을 새 run 에만 조금 바꾸기**: 원 덩이에 닻(`cpt: &qg_cpt`, `forms: &qg_cpt_forms`)을 달고 새 잎 `rev2.cpt: {<<: *qg_cpt, forms: {<<: *qg_cpt_forms, law: [...]}}` — 설정 로더가 yaml.safe_load 라 병합 키가 풀림, 닻은 읽은 값을 바꾸지 않아 끝난 run 열쇠 불변(㉠ status --json 전후 기존 단계 차이 0). 사람 값은 한 곳에 남음. 단 병합 키는 목록을 이어 붙이지 못함 → 덮는 목록 줄은 「위 줄을 바꾸면 함께」 주석.
2. **장부 번호**: 동시에 사람 결정이 기록되면 「D2-NNNN 예정」이 세 번 밀림 → 배선 문안에는 번호 대신 「<회차 이름> 회차」로 쓰고 번호는 조율자가 커밋 때 붙임(조율자 지시).
3. **31B 생성 run 을 더하면** `tools/respgen/tests/test_engine_context_contract.py::test_local_teacher_wiring` 이 `sft.selfrw.teacher_max_model_len` 소비 run 닫힌 목록으로 실패 — 의도된 배선이면 test-engineer 몫 한 줄(보고에 적음).
4. 막힌 새 run 의 파라미터 검증: 같은 꼴의 끝난 run(파일럿)을 `recipe.plan_stage` 로 풀어 params 를 얻고 새 잎 값만 덮어 도구 pydantic + `params_findings` 로 돌림(실행 없이 거부 여부 확인).

**How to apply:** 확인·변주 run 을 끝난 run 옆에 배선할 때. 관련 [[feedback_qgen_multi_command_traps]] [[feedback_selective_field_for_single_run_staleness]] [[feedback_check_stage_refs_and_shared_config_subtree]]
