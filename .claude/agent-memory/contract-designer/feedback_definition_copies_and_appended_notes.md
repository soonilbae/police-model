---
name: feedback-definition-copies-and-appended-notes
description: enum 값의 뜻(예 origin_method unknown)을 바꾸거나 basis_note 에 문장을 덧붙일 때 — 사본 6곳 이상을 grep 하고, 덧붙인 앞부분의 낡은 문구도 고친다
metadata:
  type: feedback
---

2026-10-17 D2-0077 반영 때 감사가 잡은 것 둘:
1. basis_note 끝에 새 근거를 **덧붙이기만** 해서 앞머리 「약관 원문 확인 전 잠정값」(D2-0076 으로 이미 낡음)이 11행에 남았고 basis 에 D2-0076 이 빠졌다 — 권리 근거라 `pmodel status` 에 그대로 뜬다.
2. origin_method `unknown` 의 뜻을 「설명서 미확보 또는 작성 주체 미기재」로 넓혔는데 사본이 types.toml(qa_jsonl enums·clean_qa_jsonl quality_flags 주석), sources.toml 머리, config.yaml(qa.unknown_origin·켜기 키 주석), docs/tools/ingest.md(§2.2 표·§2.3 파라미터 표), tool.toml [parameters] doc(생성물), params.py(코드) 에 흩어져 있었다.

**Why:** 정의 사본이 하나라도 옛 뜻이면 「확인했으니 human 으로」 같은 오독으로 값이 잘못 바뀐다. 덧붙인 문장은 앞 문장의 시효를 가려 준다.
**How to apply:** 뜻을 바꾸면 `grep -rn "<값> = \|<값>(" packages tools recipes docs/tools` 로 사본을 전수 찾고, 생성물·코드 사본은 보고에 「tool-builder 몫」으로 적는다. basis_note 를 고칠 땐 행 전체를 다시 읽는다. 또 types.toml 은 spine 이라 「AI Hub」 같은 원천 이름을 넣지 않고 인스턴스 레지스트리 주석을 가리킨다. 관련: [[feedback-name-content-split]], [[v2-tool-contract-bump-mechanics]]
