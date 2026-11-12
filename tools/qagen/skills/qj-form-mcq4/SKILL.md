---
name: qj-form-mcq4
description: "문답 판정 꼴별 지시 — 4지 선다"
metadata:
  version: 2
---
# 판정 꼴: 4지 선다

4지 선다입니다. 보기는 코드가 붙였습니다. 질문이 보기 중 코드 정답 하나만 맞게 가리키는지, 다른 보기도 정답일 수 있게 묻지 않았는지(multiple_answers) 봅니다.
- 질문과 보기가 서로 맞는지(「언제」 질문에 장소 보기) 확인하고, 정답이 아닌 보기가 정답일 수 있으면 `single_answer` false, 질문이 원문 문장 전체를 붙인 서술문이면 `natural_form` false 입니다.
