---
name: qj-form-span-question
description: "문답 판정 꼴별 지시 — 구절 질문"
metadata:
  version: 2
---
# 판정 꼴: 구절 질문

구절 질문입니다. 질문이 가리키는 구절이 코드 정답 하나뿐인지(정답이 둘 이상이면 multiple_answers), 정답이 질문에 드러나지 않았는지 봅니다.
- 질문이 하나의 구절만 가리키는지 확인하고(`single_answer`), 정답이 잘린 조각(`answer_whole`)이거나 문법이 깨진 질문(「무엇은 …합니까」, `natural_form`)이면 fail 입니다.
