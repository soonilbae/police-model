---
name: feedback-sample-param-and-hf-adapters
description: 표본 실행에 새 축(행 단위 등)을 더할 때와 외부 HF 데이터 어댑터를 계약할 때 걸리는 숨은 제약 — spine --limit 의 안내 우선순위, NaN 리터럴, 별도 표본 단계의 비용
metadata:
  type: feedback
---

2026-10-29 ingest 계약 판 9(일반 분야 공개 데이터 6 어댑터, D2-0249)에서 겪음:

1. **도구에 `limit` 파라미터를 새로 두지 마라(ingest 처럼 기존 어댑터가 많은 도구)**: spine 은 이미 `--limit <N>` → 도구 `limit` 을 넘기고 `recipe.sample_option` 이 `[parameters]` 에 `limit` 이 있으면 **`--limit` 을 표본 안내로 먼저** 고름 → 그 파라미터를 못 받는 옛 어댑터 run 의 「다음 명령」이 `param_not_applicable` 로 깨짐. 행 단위 표본은 `sample.rows_per_file` 처럼 기존 `sample` 안의 키로 두고 spine `cli._sample` 꼴 확장을 영향 목록에 적음.
2. **HF jsonl 에 `NaN` 리터럴**(Nemotron `reconstruction_id_if_redacted` 41,423행): 파이썬 json 은 읽지만 산출 `jsonl.parse_utf8`(표준 JSON)를 깸 → 계약에 「NaN·±Inf → null」을 명시. 외부 데이터 계약 때 `parse_constant` 로 한 번 훑어 볼 것.
3. **sources.toml 주석의 열 설명을 믿지 말고 스키마·값을 직접 재라**: 「YiSang-STEM responses(목록)」는 실제로 행마다 문자열 하나(같은 질문이 떨어진 행에 반복). 유일성 주장도 전수로(FineWeb-2 id 3 겹침, FineMath warc 쌍 1 겹침).
4. **표본 전용 run 을 새 레시피 단계로 두는 길은 비쌈**: 단계를 더하면 `recipes/police/flows/*.yaml` 7개의 `uses` 에 넣어야 하고 shim 은 `stages.register` 만 읽음. 구현 전이면 register 안 주석 블록 + 「표본 먼저」 표기가 싸고 안전.
5. contract_version 만 올려도 tools/ingest 시험 ~9건이 상수 대조로, adapters 사본 6건, meaning.py 사본 2건(측정 주석 고침)이 「구현 몫」으로 실패 — 기준선(651 통과)을 먼저 떠 두면 가르기 쉬움.

**How to apply:** 표본·파라미터 축을 더하기 전에 `packages/pmodel-core/src/pmodel_core/recipe.py` 의 `SAMPLE_KEYS`·`sample_option` 을 본다. 관련 [[v2-tool-contract-bump-mechanics]], [[feedback-new-tool-toml-before-impl]].
