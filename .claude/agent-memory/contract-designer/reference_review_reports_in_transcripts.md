---
name: reference-review-reports-in-transcripts
description: 브리프가 「감사 N1~N7」「ux N2·N4~N8」처럼 번호만 줄 때 원문 찾는 곳 — 파일로 남지 않고 세션 transcript(subagents/*.jsonl)에만 있다
metadata:
  type: reference
---

contract-auditor·ux-manager 의 보고는 파일로 저장되지 않는 경우가 많다(보고는 조율자에게 텍스트로만 감). 브리프가 번호만 넘기면 원문은
`~/.claude/projects/-DATA-police-model/<세션>/subagents/agent-*.jsonl` 에 있고, 같은 디렉터리의 `*.meta.json` 의 `agentType`·`description` 으로 어느 에이전트인지 고른 뒤
python3 -I 로 마지막 assistant 텍스트(또는 SubagentHandback 입력)를 뽑아 /tmp 에 떨어뜨려 grep 한다.

**주의:** 같은 「N1·N2」라도 감사(contract-auditor)와 사용자 점검(ux-manager)의 번호 체계가 따로다 — 브리프가 둘을 섞어 부르면 원문으로 어느 쪽인지 확인한다(2026-10-15 ingest 회차 2: ux N2 = `--precheck-only` 가 status.json 덮음, 감사 N6 = measures_meaning.json 이 정본과 반대).

관련: [[feedback-audit-findings-vs-decisions]]
