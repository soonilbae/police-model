---
name: reference-review-findings-in-transcripts
description: 브리프가 「ux N4·N5」「감사 N1」처럼 번호만 주면 원문은 파일이 아니라 세션 transcript(subagents/agent-*.jsonl)에 있다 — 찾는 법
metadata:
  type: reference
---

ux-manager·contract-auditor 의 보고는 파일로 남지 않고 조율자에게 텍스트로만 가는 경우가 많다. 번호만 받으면:
`~/.claude/projects/-DATA-police-model/*/subagents/*.meta.json` 에서 `"agentType":"ux-manager"`(또는 contract-auditor)를 grep →
같은 이름의 `.jsonl` 에서 마지막 assistant 텍스트(또는 SubagentHandback 입력)를 `python3 -I` 로 뽑아 /tmp 에 떨어뜨린 뒤 읽는다.

**Why:** 2026-10-15 ingest 회차 2 에서 ux N4~N8 의 구체 내용(어느 줄·어떤 메시지)이 브리프·문서 어디에도 없었다.
**How to apply:** ux 번호와 감사 번호는 체계가 따로다(같은 N2 라도 다른 것) — 원문으로 어느 쪽인지 확인하고, 계약 문서(ingest.md §11 작업 목록)가 요약한 문구와 대조한다.
