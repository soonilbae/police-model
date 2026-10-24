---
name: feedback-v2-declaration-pitfalls
description: v2 선언(types.toml·tool.toml·sources.toml)을 지을 때 처음 ingest 에서 걸린 함정 넷 — 권리 최솟값 전파, 보존 ID 전 중복 대표 선택, 원천 문법의 hard-fail, 상속되는 requires
metadata:
  type: feedback
---

2026-10-15 ingest 0단계 선언에서 확인한 것. 다음 도구 선언(prep·pbench·mix…)에도 그대로 걸린다.

1. **권리는 산출물 단위 + 최솟값 전파(D2-0039)** → 원천을 한 산출물에 섞으면 가장 약한 원천(예: 권리 미정 = deny)이
   나머지 전부의 train 을 막는다. 원천(권리 단위)마다 산출물을 따로 낸다.
2. **보존 ID 고정(pbench --ids-only)보다 앞선 단계는 중복 묶음에서 대표를 고르면 안 된다**(D2-0031). 보존분에 뽑힌
   문서의 동일 사본이 「대표」로 학습에 들어간다. 묶음 id 만 표시하고 대표 선택은 split-aware 단계(prep)에 맡긴다.
3. **원천 문자열이 방언 문법을 이미 품고 있다**(법령·판례·행정규칙에 `**`·`|` 줄·`](`·`#` 줄이 수천 건, ㉠). 방언
   준수를 hard-fail 로 걸면 postcheck 가 영영 못 넘는다. 렌더러가 통제하는 구조(헤딩 깊이·울타리 짝·표 모양)만 검사하고
   나머지는 measure(설계 §6.8 「허용 외 문법은 measure 로」).
4. **types.toml 의 checks·requires 는 is_a 로 상속된다**(pmodel_core/spec.py). 상위 타입(text_jsonl)에 원천별 요구를 그냥
   적으면 synthetic·clean 하위 타입이 못 지킨다 → 「source 가 X 인 레코드에 한해」 조건부로 적는다.
   spec.py 는 known 필드(is_a·checks…)를 가진 중첩 표만 하위 타입으로 본다 — enums 같은 보조 표는 known 필드 없이.

**Why:** 넷 다 선언 단계에서 파일 하나로 판별되는데, 놓치면 실행 시점에 조용히 막히거나(1·3) 오염이 생긴다(2).
**How to apply:** 새 tool.toml·types.toml 을 쓸 때 auditor 를 부르기 전에 이 넷을 먼저 본다. 관련: [[feedback-new-asset-gate-closure]] · [[feedback-rule-criteria-from-source-fields]]
