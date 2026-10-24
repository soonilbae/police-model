---
name: data-engineer-subagent-type
description: data-engineer 는 .claude/agents 에 정의돼 있지만 Agent 도구의 subagent_type 목록에 없을 수 있다 — output-inspector 에 역할 파일을 읽히는 방식으로 대체
metadata:
  type: reference
---

2026-10-15 세션에서 Agent 도구의 subagent_type 목록에 `data-engineer` 가 없었다(정의 파일 `.claude/agents/data-engineer.md` 는 있음). `output-inspector` 를 띄우고 프롬프트 첫 줄에 「`.claude/agents/data-engineer.md` 를 먼저 읽고 그 역할로 일하라, 스크립트는 scripts/research·work/research 에만」을 주어 대체했고 잘 작동했다(원천 기준선 → 산출 수지 대사 → 재검까지 같은 에이전트를 SendMessage 로 재개).

**How to apply:** 배분 전에 사용 가능한 subagent_type 을 확인하고, 없으면 같은 방식으로 대체. 원천 기준선을 구현과 **동시에** 다른 손으로 먼저 만들어 두면 수지 대사의 정답지가 되고, 구현자에게 기준선 특이점을 미리 넘길 수 있다(이번에 판례 머리줄뿐 973·JS 스텁 15·첨부에만 본문 739 를 구현 전에 전달).

(2026-10-16 갱신: 이 세션에서는 `data-engineer` subagent_type 이 목록에 있어 직접 띄웠다. 없을 때만 위 대체를 쓴다.)
