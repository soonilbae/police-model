---
name: filter-value-single-home
description: 원천 하위를 거르는 사람 값(증강 유형·이용허락 허용 목록 등)을 선언할 때 — sources.toml out_of_scope_subsets 와 config 키에 같은 값을 두 번 적지 말고, 분석 수치는 한정어(무엇을 뺀 값인지)까지 옮긴다
metadata:
  type: feedback
---

조율자가 「config 후보 키」로 거름 기준(예: 71748 말뭉치 `augmentation_types_allowed = ["None"]`)을 정했는데, 같은 거름을 sources.toml `out_of_scope_subsets`(파일 단위 하위 → register_only)로도 표현할 수 있을 때: **값의 정본은 config 한 곳**(D2-0049)으로 두고 sources.toml 에는 「여기 적지 않음 — 이유: 두 곳이면 갈라짐」 주석만 둔다. 읽는 도구(ingest)는 recipe run 의 params_from_config 로 받는 배선을 주석 run 에 적는다(2026-10-17 D2-0080 반영 때).

허용 목록 값은 원천 문자열 그대로 적는다 — 원천 표기가 섞여 있음(`CC BY-NC` 와 `CC BY NC SA` 처럼 하이픈 유무). 허용 목록이면 모르는 표기는 자동으로 제외되어 안전하다. 값 적기 전에 분석 산출(scan.json)에서 실제 문자열을 grep 한다.

분석 문서의 요약 수치(예: 「학습 가능 약 11.4억」)를 옮길 때는 그 값이 **무엇을 뺀 값인지**(위키문헌 판결·법령·NC 제외, 마스킹·몫 상한 적용 전)를 함께 옮긴다 — 처음에 「판결·NC 제외」로 줄여 적었다가 「법령」을 빠뜨린 것을 다시 고쳤다.

**Why:** 같은 사람 값이 두 선언에 있으면 한쪽만 바뀌어 조용히 어긋나고(정본 갈라짐), 한정어 없는 수치는 다른 문서로 퍼지며 뜻이 바뀐다.
**How to apply:** 새 거름 기준을 선언할 때 「이 값을 표현할 수 있는 다른 기존 장치가 있나」를 먼저 찾고 하나만 고른다. 함께: [[feedback-v2-tool-contract-bump-mechanics]], [[feedback-verify-relayed-numbers]].
