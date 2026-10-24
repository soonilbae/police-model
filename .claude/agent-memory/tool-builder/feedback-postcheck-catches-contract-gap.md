---
name: feedback-postcheck-catches-contract-gap
description: 선언된 postcheck 를 먼저 다 짓고 합성 fixture 로 돌리면 어댑터 규칙의 빈틈(계약 두 문장의 충돌)이 실행 전에 드러난다 — 회차 3 고아 지문 사례
metadata:
  type: feedback
---

새 산출물 타입을 구현할 때는 어댑터보다 **postcheck(선언된 검사 전부)를 먼저·함께** 짓고, 계약에서 손으로 도출한 합성 fixture 에
경계 사례(문항 없는 문단, 짝 없는 QA, 같은 문단이 두 split 에)를 일부러 넣어 돌린다.

**Why:** 2026-10-16 ingest 회차 3 — 「QA 레코드 안 지문은 한 벌로 문서화」와 「qa_context 문서는 모두 embedded QA 가 가리킴」 두 문장이
문항 없는 016 문단에서 충돌했다. 어댑터만 짰다면 실제 원천 실행(12분) 뒤에야, 혹은 하류에서 알았을 것을 합성 fixture 0.5초 실행의
`ingest.qa_context_documents` 가 잡았다. 결정은 검사 쪽을 따름(문항 없는 문단은 지문 문서를 내지 않음) + 설계 범위 결정으로 보고.

**How to apply:** 계약 문장 둘이 어느 입력에서 동시에 성립하지 못하면 검사(하류 보호) 쪽을 따르고 D2 후보로 보고한다 — 계약을
고치지 않는다. 관련: [[feedback-report-dont-fix-contracts]] · [[feedback-negative-control]]
