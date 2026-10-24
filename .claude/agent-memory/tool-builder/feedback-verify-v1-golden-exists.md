---
name: feedback-verify-v1-golden-exists
description: 계약이 「v1 의 X 와 같은 꼴인지 golden 대조」라 적어도 v1 에 X 가 실제로 있는지 grep 으로 먼저 확인 — mix 판 1 의 MMIDIDX 사례
metadata:
  type: feedback
---
계약 문서가 가리키는 v1 golden 원본이 실제로 있는지 구현 전에 grep 으로 확인한다. 없으면 다른 정본(라이브러리 원문 꼴)으로 golden 을 짓고 구현 절과 보고에 적는다.

**Why:** 2026-10-23 mix 계약 §3 ⑥이 「v1 s06_assemble 의 bin/idx 쓰기와 같은 꼴인지 golden 대조」라 했지만 dsm 전체에 MMIDIDX 가 없었다(v1 은 arrow 로 패킹 시퀀스를 씀). 계약을 믿고 v1 golden 을 찾으면 시간만 쓰고, 없는 golden 을 「대조했다」고 적을 위험.

**How to apply:** v1 선독 단계에서 계약이 이름 붙인 함수·꼴을 `grep -rn` 으로 먼저 찾고, 없으면 계약 질문 + 대체 golden(예: Megatron `_IndexWriter` 꼴 손 바이트). [[feedback-report-dont-fix-contracts]]
