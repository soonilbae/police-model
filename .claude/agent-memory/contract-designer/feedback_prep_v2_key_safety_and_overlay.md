---
name: feedback-prep-v2-key-safety-and-overlay
description: 도구 계약 판 올림 초안 때 tool.toml 에서 실행 키를 바꾸는 것/안 바꾸는 것(㉠ 실측), 그리고 원천을 가로지르는 처리를 원천별 산출 재작성 대신 「표시 겹」 별도 명령으로 두는 이유
metadata:
  type: feedback
---

2026-11-02 prep 판 2 초안에서 `uv run python`(pmodel_core.recipe.plan_stage 로 run_key 출력)으로 앞뒤를 쟀다:
- `contract_version` 1→2 만 바꿔도 그 도구 모든 run 의 run_key 가 바뀜 — 단, 이미 「낡음: 코드 판 변경」인 run 은 `pmodel status` 화면 글이 같아 화면 비교로는 안 보임. **키 비교는 plan_stage 로 run_key 를 직접 찍어 해야 함.**
- `[[consumes]]` 의 required 변경·새 역할 추가는 run_key·`status --json` 바이트 불변. 단 없는 타입(types.toml 에 없는 이름)을 consumes 에 넣으면 로드가 깨지므로 넣지 않음. [parameters] 에 그 역할이 없어 계약 시험 몇 건이 「구현 몫」으로 실패할 수 있음(시험 미실행 시 예상으로 보고).
- `[compat] compatible_from` 은 출력 규칙이 그대로일 때만 정직 — 출력 바이트가 바뀌는 판(위생 추가 등)엔 두지 않는다. 새 **명령**만 더하는 상류 변경(pdf2md `digits`)은 기존 명령 산출을 호환으로 남기는 길.
- 원천을 가로지르는 일(근접 중복·평가 겹침)은 원천별 산출을 다시 쓰지 말고 별도 명령의 희소 「표시 겹」 산출로 — 다시 쓰면 한 원천 변경이 전 원천 산출을 바꿔 독립이 깨짐.
- 지시서가 「새 파일」이라 해도 이미 있을 수 있음(config 나누기 뒤 clean.yaml 존재) — 옛 키 값은 두고 주석만 고쳐 설정 나누기 시험(HEAD 값 대조)을 피함.

**Why:** 사람 원칙 「뒷단계가 앞단계를 낡게 만들지 않는다」와 정직한 호환 표시를 함께 지키려면 키 영향을 실측해야 했다.
**How to apply:** 판 올림 초안마다 run_key 를 plan_stage 로 앞뒤 찍기 → 바뀌는 줄은 되돌리고 문안으로. 관련: [[v2-tool-contract-bump-mechanics]], [[feedback-key-impact-analysis]], [[feedback-config-value-frozen-by-split-test]]
