---
name: feedback-shared-type-claims-vs-tool-validators
description: 「기존 타입·역할로 코드 무변경으로 받는다」고 쓰기 전에 — spine FL-04(is_a 허용)와 별개로 도구 자기 시작 전 검사·줄 검사가 정확 일치·더 엄격한 규칙을 쥐고 있다
metadata:
  type: feedback
---
2026-11-20 생성 갈래 계약 감사(GA3·GA6)에서 판 1 문안의 「이미 된다」 주장 둘이 틀렸다.

1. **is_a 하위 타입**: spine 은 consumes 타입의 `is_a` 하위를 받지만(flows.py), mix 는 자기 precheck 에서 `m.get("type") != TYPES[role]` 정확 일치로 다시 대조 → 하위 타입 거부. 「mix 코드 무변경」은 거짓이었다.
2. **기존 타입에 생산자 하나 더**: types record 의 `block_view{question, answer}` 는 null 을 막지 않아 보였지만 eval `heldsuite.py` `line_problem` 이 두 칸 모두 비지 않은 글을 요구, `chance` 도 `held.header` 가 정해진 식으로 다시 셈. record 문자열만 보고 「빈 객체」「null」을 넣으면 구현 때 막힘.
3. 상속 requires(`sftrec.evidence_rechecked`)를 「빈 목록이라 해당 없음」으로 넘기면 안 됨 — 생산자 postcheck 가 같은 id 로 집행해야 하므로 하위 타입의 뜻을 types 주석으로 정한다.

**How to apply:** 새 생산자·하위 타입을 기존 소비자에 붙이는 문안을 쓸 때, 소비자 도구 src 에서 `TYPES`·`!= `·`line_problem`·`*_problems` 를 grep 해 자기 검사의 실제 규칙을 확인하고, 다르면 「소비자 코드 고침 회차」를 구현 목록에 넣는다(주장을 문안에 두지 않음). 관련: [[feedback-platform-flows-and-common-forms]] [[feedback-v2-declaration-pitfalls]] [[feedback-consumer-text-form]]
