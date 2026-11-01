---
name: feedback-dictated-text-vs-ledger-tail
description: 조율자가 「이 문구로 적어라」라고 준 상태 문안도 장부 끝 행·pmodel status 보다 늦을 수 있다 — 적기 전에 장부 끝 행부터 본다
metadata:
  type: feedback
---

지시된 상태 문구를 그대로 옮기기 전에 장부(`docs/plan/rebuild-plan.md` §10 끝 행)와 `uv run pmodel status`(읽기 전용)를 먼저 본다.

**Why:** 2026-11-01 P1 마감 문서 회차에서 지시는 「새 표본 246afa34f06b 점검 통과, 전체 실행 승인 대기」였으나, 이미 D2-0316(조율자 — 전체 실행 승인)이 장부에 있었고 status 는 study 「실행 중」이었다. 「이번 회차 번호 D2-0311~0315」라는 지시 범위 밖 행이 그새 추가된 것. 그대로 적었으면 마감 보고의 바탕(status.md)이 틀렸다.

**How to apply:** 사실은 장부·status 로 적고, 지시와 다르게 쓴 곳은 보고 첫머리에 「지시 문구와 다름 + 근거 행」으로 밝힌다. 장부 grep 은 지시받은 번호 범위가 아니라 끝 행까지 본다. 관련: [[feedback-verify-relayed-numbers]]
