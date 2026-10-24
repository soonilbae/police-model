---
name: feedback-contract-literal-over-interpretation
description: 계약 문안이 애매해 보여도 내 해석보다 문안 그대로를 먼저 구현하고 의문은 계약 질문으로 — 시험 손의 오라클은 문안 그대로 읽는다
metadata:
  type: feedback
---
세로 한 줄 pbench·derive 구현(2026-10-23)에서 내가 「더 나아 보이는」 해석(묶음 이름 = unit_id 최솟값, 분절 표지 `[가-하]` 를 14글자로 좁힘, 빈 조각 건너뜀)을 넣었다가 test-engineer 의 수용 시험(문안 그대로 읽은 오라클: `group:<단위 열쇠>`, 범위 그대로, 표지 조각도 k 셈)에 세 번 걸렸다.

**Why:** R2 공통 규칙 「계약이 틀렸거나 모자라면 계약 질문으로 보고(그동안은 계약 문안대로)」. 독립 오라클이 문안을 정본으로 삼으므로 해석은 곧 불일치가 된다.
**How to apply:** 문안이 정한 이름·정규식·열쇠는 글자 그대로 쓴다. 더 나은 해석이 있으면 코드 주석 + 보고의 「계약 질문」에 적고 바꾸지 않는다. 시험 손의 `tests/vslice/vslice_lib.py` 같은 오라클이 있으면 구현 전에 그 해석을 읽어 본다. [[feedback-report-dont-fix-contracts]]
