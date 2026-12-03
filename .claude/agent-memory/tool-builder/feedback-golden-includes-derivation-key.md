---
name: golden-includes-derivation-key
description: 바이트 불변 골든에 derivation_key 가 들면 eval 소스를 한 글자만 바꿔도 깨진다 — 고치기 전 사본에 주석 한 줄 음성 대조로 증명하고 계약 질문으로 올림
metadata:
  type: feedback
---
독립 시험자(Codex)가 bundle.json 전체 sha 를 고치기 전 코드에서 재 골든으로 박으면, bundle 의 `derivation_key` 가 `source_digest`(tools/<도구>/src 나무 지문)를 재료로 해서 어떤 구현도 통과 못 한다. 2026-12-03 T3-E 에서 확인: 674afb8 사본 knobs.py 에 주석 한 줄 → 지문 바뀜.

**Why:** 조율자가 「바이트 완전히 같게 고쳐라」고 지시해도 구조적으로 불가 — 기준을 우회(키 재료 조작)하면 spine 캐시 규칙 위반.
**How to apply:** 바이트 골든 실패면 먼저 git archive 사본 둘(원본·주석 한 줄)로 같은 fixture 를 돌려 차이 칸을 JSON 단위로 찾는다. 선례 문구는 「derivation_key 만 뺌」(eval.md §16). 또 worktree 에서 `git stash` 쓰지 마라 — stash 는 저장소 공용 ref.
관련: [[baseline-from-archive]] [[report-dont-fix-contracts]]
