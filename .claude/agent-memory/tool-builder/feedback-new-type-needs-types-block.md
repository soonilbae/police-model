---
name: feedback-new-type-needs-types-block
description: tool.toml 에 types.toml 에 없는 타입을 선언하면 레시피 전체(pmodel status)가 recipe_invalid — types 블록 커밋과 짝 병합 필수, types.toml 은 임시로도 못 고침
metadata:
  type: feedback
---

새 산출·소비 타입을 tool.toml 에 선언하면, types.toml 에 그 블록이 없는 동안 **레시피 전체가 안 읽힌다**(`pmodel status --stage` 아무 단계나 recipe_invalid · 계약 시험 test_tool_toml_shape 실패).

**Why:** EJ1(2026-11-28) calibrate 의 exam_judge_calibration — 내 가지만 병합하면 모든 단계가 죽음. types.toml 은 설계자·test-engineer 몫이라 임시 패치(검증용)도 자동 분류기가 거부했다.

**How to apply:** 새 타입이 필요한 회차면 보고 맨 앞에 「types 블록 커밋과 같이 병합」을 적고 블록 문안을 붙인다. 검증은 저장소 밖 사본(scratchpad 의 types.toml 사본 → `spec.load_types(path)`, 또는 worktree 전체 사본 + PMODEL_REPO_ROOT)으로 한다. [[project-examgen-ej1-calibrate]] [[feedback-report-dont-fix-contracts]]
