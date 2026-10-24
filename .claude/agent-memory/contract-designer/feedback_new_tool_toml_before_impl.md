---
name: feedback-new-tool-toml-before-impl
description: 구현 전에 tools/<새 도구>/tool.toml 초안을 둘 때 — 계약 시험이 tools/*/tool.toml 을 훑어 pyproject·import·생성물 대조가 실패하고, 레시피 run 에는 고정 값 자리가 없다
metadata:
  type: feedback
---

2026-10-23 hwp2md tool.toml 초안에서 확인:
1. `packages/pmodel-testing` 의 test_contract_tools 가 `tools/*/tool.toml` 마다 pyproject 판·entry import·params_model round-trip·toolspec 생성물 대조를 돌림 → 구현 전 초안은 그 몇 건이 「구현 몫」으로 실패(시험 docstring 도 「구현 전에는 실패가 정상」). `scripts/ci/check_structure.py` 는 `tools/<이름>/` 에 pyproject·README·tool.toml·src/__init__ 이 없으면 실패(빈 tests/ 디렉터리만 있어도).
2. `validate_tool_toml` 은 `cache_ignore` 키가 `[parameters]` 에 있어야 통과 → 생성기가 없어도 §6 문안을 손으로 옮긴 [parameters] 초안을 둬야 모양 검사가 돈다(주석에 「생성물로 덮어씀」).
3. recipe.yaml run 키는 닫힌 목록(`RUN_KEYS` = id·enabled_by·source_entry·params_from_config·consumes·params_from_art·outputs) — **고정 파라미터 값 자리(`params:`)가 없음**. 배선 값(과도 모드 스위치 등)은 config 키 + 「사람 값이 아닌 배선 값」 주석으로.
4. 장부·Q2 번호는 동시에 여러 팀이 씀 — 지시서의 「지금 최대」는 금방 낡음. 문서에 번호를 박기 전에 장부 행부터 써서 번호를 잡고, 그다음 문서에 넣는다(이번에 D2-0171→0172→0173 로 두 번 바꿈).

**How to apply:** 새 도구 선언 회차의 보고에 「예상된 실패(구현 몫)」 목록을 미리 적고, 시험 숫자는 `-x` 없이 돌려 원인별로 가른다. 관련: [[v2-tool-contract-bump-mechanics]], [[feedback-verify-baseline]]
