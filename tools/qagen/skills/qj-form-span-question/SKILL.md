---
name: qj-form-span-question
description: "문답 판정 꼴별 지시 — 구절 질문"
metadata:
  version: 3
---
# 판정 꼴: 구절 질문

구절 질문입니다. 질문이 가리키는 구절이 코드 정답 하나뿐인지(정답이 둘 이상이면 multiple_answers), 정답이 질문에 드러나지 않았는지 봅니다.
- 질문이 하나의 구절만 가리키는지 확인하고(`single_answer`), 정답이 잘린 조각(`answer_whole`)이거나 문법이 깨진 질문(「무엇은 …합니까」, `natural_form`)이면 fail 입니다.
- **조각 정답(판 2.8)**: 정답이 「…라 함」「…라는」「…라」로 끝나거나(「신뢰관계자라 함」「소매치기라」), 「아직 …」「다음의 각 …」처럼 부사·지시어로 시작하거나, 「인정할 수 없다」처럼 서술어만 남았으면 `answer_whole` false(이유 `wrong_answer`). 질문이 원문의 **한 당사자의 주장**(「~라고 주장한다」)을 일반 단정으로 묻거나, 사건의 당사자·경위를 묻는 문항이면 `self_contained` false 입니다.
