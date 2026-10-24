---
name: vocab-detector-design
description: spine 도메인 어휘 탐지기(static.py)를 넓힐 때의 기준 — 일반어·거짓 양성 회피, 음성 대조 방식
metadata:
  type: feedback
---
spine 어휘 탐지는 한국어=부분 문자열, 영문=식별자 낱말(snake/camel/점 경계) 단위로 본다. 일반 뜻이 큰 말(연혁·공포·고시·검사·조항·일련번호·사건, judge·suspect·legal, 단독 case)은 넣지 않거나 분야 필드명 꼴로만 넣는다.

**Why:** 감사 M3(2026-10-16) — 좁은 목록이 「행정규칙·별표·부칙·조문」을 놓쳤고, 반대로 넓게 잡으면 「참고 시→고시」「lowercase→case」「LLM judge」「applicable law(Apache 머리)」 같은 거짓 양성이 spine 에 rephrase 비용을 만든다. 일반 파이썬 코드 1천만 줄에 돌려 보니 law·addendum·article·precedent(연산자 우선순위) 가 주된 거짓 양성이었다.
**How to apply:** 말을 추가하면 test_domain_vocab.py 의 NEUTRAL 목록에도 그 말의 일반어 꼴을 넣어 거짓 양성 시험을 같이 늘린다. 테두리 말(예: types.toml 의 「문서·사건 단위」)은 탐지기에 넣지 말고 contract-designer 에게 보고. [[ingest-test-harness]]
