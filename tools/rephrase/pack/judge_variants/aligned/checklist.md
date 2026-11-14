---
id: rj-aligned-checklist
version: 1
reasons:
- meaning_changed
- fact_added
- fact_dropped
- condition_changed
- scope_changed
- law_text_altered
- unsupported_claim
- unnatural_korean
- other
items:
- id: facts_kept
  ask: 원문의 모든 문장·사실·항목이 있음(목록·표 항목 수 포함)
  fail_if_false: true
- id: conditions
  ask: 조건·요건·「다만」 단서·한정어가 그대로
  fail_if_false: true
- id: strength
  ask: 의무·허용·금지·간주·단정·정도어·완곡·권장어·부정/긍정의 세기가 같음
  fail_if_false: true
- id: numbers
  ask: 숫자·날짜·기간·경계어의 뜻이 그대로(연도 오독·기간 단위 바꿈)
  fail_if_false: true
- id: legal_terms_kept
  ask: 개정 문언·법률 용어·정의어·인용 글자가 다른 말로 바뀌지 않음
  fail_if_false: true
- id: nothing_added
  ask: 원문에 없는 결론·제목·사실·평가·구조 표지가 더해지지 않음
  fail_if_false: true
- id: natural_korean
  ask: 한국어가 자연스럽고 형식 찌꺼기가 없음
  fail_if_false: true
---

# 문장 맞대기 판정 점검표(판정 갈래 aligned — 엔진 설계 §E9.10 (나))

머리 블록의 항목·이유 코드는 지금 판정 점검표(`checklists/judge.yaml`)와 같다 — 갈래 사이에 「무엇을 결함으로 보나」는 같고 판정 **방식**(문장 짝마다 대 보기)만 다르다(D2-0478 ①).
짝 표의 한 짝이라도 ok 가 거짓이면 그 짝이 어긋난 점검 항목의 ok 도 거짓이고, 한 항목이라도 거짓이면 fail(엔진 check_judge).
