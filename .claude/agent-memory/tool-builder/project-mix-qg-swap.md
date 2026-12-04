---
name: project-mix-qg-swap
description: mix 판 16 MX-qg(2026-12-04): swap-plan/apply/exposure·qgen 담금질 — sft_trained_ids 타입 없음으로 consumes 주석 초안 · 역할 plan 산출=입력 충돌 · blend 는 qa 타입을 정확히 대조했음 · 재료 근접 연쇄
metadata:
  type: project
---

- **consumes 의 타입은 types.toml 에 있어야** pmodel-testing `test_tool_toml_shape` 통과(면제 목록 없음). 남의 타입(sft_trained_ids — sft S-full 미구현)을 받는 [[consumes]] 는 주석 초안으로 두고 보고 — 코드는 입력을 받게 둠. 그 역할을 가리키는 [[produces]] parents 도 같이 내려야(`from` 이 없는 역할이면 정적 계보 검사 실패).
- **역할 이름이 산출 역할이자 입력 역할**(계약이 swap-plan 산출·swap-apply 입력 모두 `plan`)이면 다른 명령 산출을 parent 로 가리킬 수 없음 → produces parents 에서 빼고 manifest.parents 에만(권리 표에서 빠진 역할은 기본 「옮김」).
- blendmix._load 는 타입을 **정확히** 대조했음(하위 타입 거부) — 계약 「하위 타입을 받으므로 선언 변경 없음」과 달랐음 → qa 역할만 type_is_a.
- tool.toml contract_version 을 올리면: 패키지 `CONTRACT_VERSION` 상수(pmodel-testing 이 대조) · `test_mix_ov2_contract::test_compat_declaration` · `test_census::test_measure_names_declared_in_tool_toml`(measure 합집합 — 새 measure 는 checks 의 제외 집합에도) 셋을 함께. cpt measure 집합은 「전체 − 다른 명령 전용」이라 새 measure 를 제외 집합에 안 넣으면 cpt 시험 수십 건이 무너짐.
- 실산출 호환 증거: 읽기 전용으로 nearallow.compute 를 승인 산출의 본문 params 로 다시 돌려 ids·counts·해시 대조 → [compat].commands 에 near-allow.
- 합성 qgen 재료가 같은 긴 보기를 공유하면 near 판정이 줄줄이 걸림 — 심을 문항만 긴 보기([[project-mix-ndb]] 와 같은 함정).
- 전체 시험이 도는 중 src 를 고치면 census 캐시 재사용 시험 등이 거짓 실패 — 고친 뒤 다시 돌림([[baseline-from-archive]]).
- 같은 회차에 조율자 보강이 셋 연달아 옴(191015Z → D2-1118 확정 → D2-1121). 첫 메시지대로 짓기 시작한 새 입력(registry·blocklist)은 확정 문안 「새 입력 대신 계보 대조」로 되돌림 — 보강이 「설계자가 맞추는 중」이면 커밋된 계약 문안(git log docs/tools/mix.md)을 먼저 확인하고 짓기. 조율자 메시지의 칸 이름·오류 분류가 계약 본문과 달랐음(계약을 따르고 보고).
- 보존 경계 계보 = qanswer 본문 params items → find_dir → qverify 본문 params registry·blocklist(머리 json 이 아니라 resolved params).

[[feedback-report-dont-fix-contracts]] [[feedback-dont-cite-coordinator-as-contract]] [[feedback-new-type-needs-types-block]]
