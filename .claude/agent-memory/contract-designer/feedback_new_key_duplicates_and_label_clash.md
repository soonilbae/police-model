---
name: feedback-new-key-duplicates-and-label-clash
description: 조율자가 config 새 키를 지시할 때 — 같은 뜻의 기존 키(다른 절)와 YAML 숫자 표기, 결정 문서의 축 이름이 기존 규칙 문서의 이름과 겹치는지 먼저 본다
metadata:
  type: feedback
---

조율자가 「config 에 X 키 추가」를 지시하면 추가 전에 같은 뜻의 키가 다른 절에 있는지 grep 한다(2026-10-17: `stop_rule.pilot_tokens` 지시, 이미 `cpt.pilot_tokens` 있었음). 값 삭제는 사람 변수라 하지 않고, 옛 키에 「폐기 — 새 키로 옮김, 다음 정리 때 삭제」를 달고 보고에 올린다.
숫자는 정수로 적는다 — PyYAML 은 `0.5e9`(지수 부호 없음)를 **문자열**로 읽는다, `500_000_000` 도 YAML 1.2 파서는 문자열.
결정 문서의 축 이름(G1/G2/G3 등)이 기존 규칙 문서의 같은 이름과 뜻이 다를 수 있다(D2-0096 의 G2 = 외부 벤치 ≠ 중단 규칙 문서의 G2 = 시스템 비열등) — 반영 문장에 「이름 주의」를 적고 조율자에게 보고.

**Why:** 두 곳 기재 금지(D2-0049)와 타입 오류는 감사에서야 드러났고, 이름 충돌은 판정식 해석을 바꾼다.
**How to apply:** 새 키·새 결정을 선언에 옮기는 모든 회차. 관련: [[feedback_filter_value_single_home]], [[feedback_audit_findings_vs_decisions]]
