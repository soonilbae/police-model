---
name: feedback-declared-measure-text-vs-impl
description: tool.toml measure 줄 주석(문안)이 기존 구현보다 넓을 수 있다 — 새 어댑터가 그 문안의 칸을 처음 채우면 test-engineer 오라클이 문안대로 읽어 잡는다. 어댑터 추가 때 measure 문안을 한 줄씩 대 보라
metadata:
  type: feedback
---
ingest 판 9(2026-10-29) 구현에서 `ingest.qa_answer_position_hist` 문안(「choice 의 정답 위치, graded 의 허용(label 1) 위치, preference 의 1위 후보 위치」)은 처음부터 graded·preference 를 적었는데 구현(`qaflow.qa_measures`)은 choice 뿐이었다. 새 어댑터(square·nemotron 의 graded, smoltalk 선호)가 처음 그 kind 를 대량으로 내자 test-engineer 의 `test_sq_answer_position_hist...` 가 문안대로 읽어 실패했다.

**Why:** 이전 어댑터들은 그 kind 가 없어(또는 시험이 없어) 문안과 구현의 틈이 안 드러났다. 시험 오라클은 문안이 정본이다.
**How to apply:** 어댑터·kind 를 새로 낼 때 tool.toml `[measures]` 줄 주석을 한 줄씩 읽어 「이 kind 에서 이 칸이 비면 문안과 다른가」를 확인하고 구현한다. 그 밖에 `text.nonempty` 처럼 이름이 「비지 않음」인 검사는 공백뿐인 값(strip 뒤 빈 문자열)도 잡는지 음성 대조 한 번. [[feedback-contract-literal-over-interpretation]] [[feedback-independent-ruler-before-done]]
