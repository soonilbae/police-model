---
name: freeze-before-verify
description: 검증자(data-engineer·auditor·ux)를 띄우기 전에 구현을 동결시켜라 — 구현자가 재실행하며 산출을 지우면 검사가 무효가 된다
metadata:
  type: feedback
---

검증자를 산출물에 붙이기 전에 구현자에게 「코드 수정 중단·재실행 금지」를 명시하고, 동결 후의 확정 id 를 검증자에게 넘겨라. 구현자에게는 처음부터 「output/ 기존 산출을 지우지 마라, 재실행은 계약 변경까지 묶어 한 번만」을 적어 둔다.

**Why:** 2026-10-15 ingest 루프에서 tool-builder 가 스스로 결함을 찾고 output/ingest 를 지운 뒤 두 번 재실행했다. 그 사이 data-engineer 는 지워진 디렉터리를 검사하고 있었고(내 postcheck 도 FileNotFoundError), 판 번호가 다른 내용에 재사용되는 사고(M3)까지 생겼다. 세 번째 신호를 받고서야 「재실행 끝나면 보고하고 멈춰라」를 보냈다.

**How to apply:** 구현 배분 프롬프트에 동결 규칙을 넣고, 검증자 배분은 구현자 최종 보고(확정 id) 뒤에. 급하면 검증자에게 「확정 id 를 보낼 때까지 스크립트만 준비」를 지시한다. tools/<도구>/src 의 바이트 하나(주석·_vendor 포함)만 바뀌어도 derivation_key 가 바뀌어 전량 재생성이 필요하니, 작은 수정은 묶어서 한 회차로.

관련: [[block-until-children-finish]] · [[verify-child-reports-yourself]]
