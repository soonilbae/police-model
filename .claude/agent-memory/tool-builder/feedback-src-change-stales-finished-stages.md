---
name: feedback-src-change-stales-finished-stages
description: 도구 src 를 고치면(새 명령만 더해도) 그 도구의 끝난 단계가 「코드 판 변경」으로 낡는다 — 끝나기 전·후 pmodel status --json 으로 낡음 수를 재고, [compat] 골든으로 막거나 보고
metadata:
  type: feedback
---

도구 src 를 바꾸는 회차는 끝나기 전에 `pmodel status --json`(2초)으로 그 도구 단계의 낡음을 센다. 이유가 「코드 판 변경」이면 내 변경 탓이다.

**Why:** spine run_key 에 `[source] include` 트리 지문이 들어 있어, 출력 규칙과 무관한 새 명령 추가도 승인된 단계를 낡게 만든다(2026-12-05 R-qg-insp 에서 qgen_cpt_pilot·qverify_cpt_pilot). 사람 원칙 「뒤 단계가 앞 단계를 낡게 하지 않는다」에 어긋남.

**How to apply:** 기존 명령의 출력이 같음을 직전 소스(git archive)와 새 소스의 fixture content_id 대조로 보이고 `[compat].commands` 에 그 명령을 더함(+ 음성 대조). 출력이 바뀌면 [compat] 에 넣지 말고 보고. [compat] 에 든 명령은 뒤 회차가 출력 규칙을 바꿀 때 빼야 한다고 tool.toml 주석에 적는다.

[[project-respgen-qg-insp]] [[baseline-from-archive]]
