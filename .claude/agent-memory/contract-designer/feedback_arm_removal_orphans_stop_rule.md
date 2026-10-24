---
name: feedback-arm-removal-orphans-stop-rule
description: 사람 결정이 비교 갈래(예 RAG 조건 B2·A1)를 지우면 중단 규칙·판정 형식·봉인 토큰 범위·기본 행동이 기대던 비교가 함께 고아가 된다 — 값을 고르지 말고 Q2 로
metadata:
  type: feedback
---
갈래 삭제 결정(D2-0204, 2026-10-24 — RAG 를 연구 비교에서 뺌)을 반영할 때, 결정문에 없는 하류가 그 갈래에 기대고 있었다:
stop_rule 의 시스템 비열등(B2−A1, noninferiority_margin_pp)·g3_caseqa 시스템 조건·indeterminate_default(RAFT)·NO-GO 전환(검색 개선),
bench.mcq_scoring.judge_vs_instruct, eval.final_margin, gate_once 토큰 범위 {A1,B0,B1×2,B2×2}.

**Why:** 결정은 「무엇을 지운다」만 말하고 그 갈래를 비교 상대로 쓰던 판정 규칙(사람 값)은 말하지 않는다. 대신 정해 주면 사람 기준을 고르는 것.
**How to apply:** 갈래 삭제 반영 때 `grep "<갈래기호>"` 를 config 의 stop_rule·bench·eval·experiments 와 architecture pilot/report 행까지 돌리고,
고아가 된 판정 자리는 값은 그대로 두고 주석으로 「Q2-NNN」 표시 + open.md 에 (가)(나)(다)+추천으로 올린다(이번엔 Q2-119).
키 삭제 전 `grep -rn <키> tools packages scripts tests` — 이번엔 읽는 코드 없음, 단 eval tool.toml/params.py 의 condition enum "rag" 는 코드라 목록으로만 보고.
관련: [[feedback-relaxation-decision-gaps]] [[feedback-frozen-premise-conflict]]
