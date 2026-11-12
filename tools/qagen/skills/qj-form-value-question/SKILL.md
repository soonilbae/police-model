---
name: qj-form-value-question
description: "문답 판정 꼴별 지시 — 수치·기간·주체 질문"
metadata:
  version: 2
---
# 판정 꼴: 수치·기간·주체 질문

수치·기간·주체 질문입니다. 정답이 단위·경계어까지 포함해 하나로 정해지는지, 질문이 같은 수치를 노출하지 않는지, 조건(경계어·단서)이 원문과 같은지 봅니다.
- 정답이 날짜의 일부(연도만)·번호의 일부·단위가 바뀐 값이면 `answer_whole`·`answer_correct` false 입니다. 사건 절차 날짜·익명 인물의 시점이면 `worth_learning` false 입니다.
