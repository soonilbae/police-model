---
name: feedback-wiring-new-run-pitfalls
description: 기존 단계에 새 run 을 배선하거나 config 키를 더할 때 걸리는 셋 — consumes 역할 이름 = 파라미터 이름, NEW_KEYS_SINCE_HEAD 시험, 승인 안 된 입력이 단계 전체를 「막힘」으로
metadata:
  type: feedback
---

새 run 을 레시피에 풀기 전에 세 가지를 먼저 본다(2026-11-01 pbench study run 에서 실제로 걸림).

1. **spine 은 레시피 consumes 의 역할 이름을 그대로 도구 파라미터 이름으로 넣는다**(recipe.py plan_stage `params[role] = ...`). 도구가 제어 parent 를 다른 이름(contains ↔ 역할 registry_prior)으로 받으면 레시피로는 배선할 수 없다 — 역할 키를 쓰면 도구 pydantic(extra=forbid)이 거부, 파라미터 이름을 쓰면 spine 의 consume_problems 가 거부(pmodel status 전체가 깨짐). 도구 직접 시험은 파라미터를 바로 넣어서 이 어긋남을 못 잡는다.
   **How to apply:** tool.toml 의 [[consumes]] role 과 [parameters] 키를 맞대 보고, 다르면 「구현자에게」로 이름 맞춤을 보낸다. 레시피에는 역할 이름을 쓴다(status 를 안 깨는 쪽).

2. **config 에 키를 더하면 `packages/pmodel-testing/tests/test_p1_close_te.py` 의 `NEW_KEYS_SINCE_HEAD`(선언 집합)에 없는 키라 CF1 시험 셋이 fixture 에러로 깨진다.** 시험은 시험 담당 몫이라 직접 고치지 말고 보고에 키 목록을 적는다. HEAD 가 단일 config.yaml 인 동안만 해당.

3. **한 단계에 run 을 더했는데 그 입력이 아직 승인 전이면 `pmodel status` 가 단계 전체를 「막힘(앞 단계가 먼저)」으로 보이고 다른 run 의 상태(낡음 등) 줄이 사라진다.** 실행 키는 그대로지만 화면이 바뀐다 — 보고에 전후 대조와 「--run <id> 로 따로 돌 수 있음」을 적는다.

**Why:** 셋 다 선언만 보고는 안 보이고 status·시험·파라미터 모델을 직접 돌려야 드러났다.

관련: [[feedback-new-tool-toml-before-impl]] [[feedback-verify-baseline]]
