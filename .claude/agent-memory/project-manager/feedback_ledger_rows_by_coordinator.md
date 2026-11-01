---
name: feedback-ledger-rows-by-coordinator
description: 결정 장부 새 행은 main(조율자 세션)이 올린다 — 하위가 행을 써야 하면 번호를 main 에게 먼저 받게 할 것
metadata:
  type: feedback
---
결정 장부(decisions.jsonl·rebuild-plan §10)의 새 D2 행은 main 이 올리는 것이 원칙이다. 하위(설계자 등)가 행을 써야 하면 번호를 main 에게 미리 받아 지시문에 넣는다.

**Why:** 2026-11-01 설계자가 D2-0308 을 스스로 올려 main 이 준비하던 행과 번호가 겹쳤다(main 행이 D2-0309 로 밀림).

**How to apply:** contract-designer 지시문에 「장부 행 쓰지 말 것 — 필요하면 문안만 보고」 또는 「번호 D2-NNNN(main 에게 받은 것)만 사용」을 적는다.
