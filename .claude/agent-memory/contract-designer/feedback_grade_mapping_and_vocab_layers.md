---
name: feedback-grade-mapping-and-vocab-layers
description: 사람 결정을 등급 유도 규칙·예외 키로 옮길 때 — 애매한 값(unknown)을 넓은 쪽으로 묶지 말 것, 권리 행위 어휘와 용도 라벨 어휘를 같은 키 이름에 섞지 말 것
metadata:
  type: feedback
---
D2-0084(평가는 human 원천만)를 옮기며 types.toml 주석에 `unknown → human` 으로 적었다가 감사에서 「사람 결정 범위를 넓힘」으로 차단급 지적(2026-10-17). 결정 본문(「human 만」)과 결정이 적은 금지 목록(unknown 누락)이 다른 답을 주면, 어느 쪽도 고르지 말고 별도 등급으로 두고 Q2 로 올린다(추천: 좁은 쪽).

**Why:** 유도 규칙 주석은 다음 계약 판에서 그대로 검사로 올라간다 — 주석 한 줄이 사람 결정을 조용히 바꾼다.

**How to apply:** 등급·라벨 유도표를 쓸 때 원천 레지스트리의 실제 값 분포를 먼저 센다(unknown 행이 114 하나라고 착각했으나 4개였음). 또 config 예외 키의 `allowed_uses` 같은 이름은 types.toml `clean_qa_jsonl.enums.allowed_uses`(sft·rl·preference·bench)와 겹치므로, 권리 행위 어휘(evaluate·train)를 그 이름에 넣으면 소비자 검사에서 거부되거나 대응표 사본이 생긴다 — 조율자 지시 값이면 유지하고 어휘 갈림을 주석·보고에 적는다. 관련 [[feedback-precondition-and-decision-deviation]].
