---
name: project-mix-sq1-sft-filters
description: mix 지시학습 거름 규칙 넷 sq-1(2026-11-25 감사 이식): 외국 문자 감사 함수의 오탐(가운뎃점·병기·甲乙)과 놓침(记载)·재작성만 대상·소스 지문이 blend 를 낡게 함 → [compat] 에 blend
metadata:
  type: project
---
2026-11-25 mix sft 거름 sq-1(sftfilter.py — excluded_task·foreign_script·span_answer_not_in_rationale·addenda_question, 기본 끔).

- **감사 함수를 그대로 옮기지 않음**: rules_sftaudit.foreign_script 는 ① 가타카나 가운뎃점 U+30FB(한국 문서 중점) 141건 ② 괄호 병기 「영(零)」·판결문 甲乙 ~70건을 오탐, ③ 지문에 한자가 하나라도 있으면 통과라 「记载」 혼입 ~500건 놓침. 글자 단위(사용자 턴·원 정답에 없는 한자) + 병기·천간·가운뎃점 예외로 바꿈(전수 4,519 → 4,815).
  **Why:** 감사 함수는 후보이고 원천별 오탐 표본을 읽어야 기준이 섬. **How to apply:** 남의 규칙 함수를 이식할 땐 전수로 변형 둘을 돌려 차이 표본(a_not_b·b_not_a)을 읽는다.
- 다시 쓰지 않은 원 응답(판결요지 원문)에 감사 기준을 쓰면 745건 오탐 → 대상 = meta.rewrite.applied 참만.
- 매뉴얼 조각에는 doc_kind(부칙 표지)가 없음(14,370 조각 전부 None) → 질문 글 정규식이 판정자.
- mix src 를 고치면 소스 지문이 바뀌어 끝난 blend run 이 낡음 → [compat].commands 에 blend 추가(blend 코드 불변일 때만). sft 는 끝난 산출이 없었음.
- sft_fixture 는 HEAD 에서 32 실패+6 오류(설정 실키 police_share_extra_targets·statute 셋이 WIRING 에 없음) — 새 시험은 config_views 덮기로 우회.
- 구간 답 규칙(감사 기준 그대로) 표본 36 중 약 3분의 1은 근거가 답을 다른 말로 쓴 것(오탐에 가까움) — 보고만.

[[project-mix-ps-calc]] [[project-mix-cb-closed-book]]
