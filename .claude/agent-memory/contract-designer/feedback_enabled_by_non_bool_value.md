---
name: feedback-enabled-by-non-bool-value
description: sources.use.<키> 에 true/false 밖의 값(register_only 등)을 넣을 때 — register 는 enabled_by 가 "true" 인 run 만 돌려 원본 목록조차 안 생긴다; YAML off 는 불리언
metadata:
  type: feedback
---

`sources.use.<키>` 를 「등록만」 뜻으로 `register_only` 같은 문자열로 바꾸면, 지금 ingest shim(cli.py `_chosen_runs`)은 enabled_by 값이 문자열 "true" 가 아닌 run 을 **건너뛴다**(「register 는 이 값을 아직 받지 않음」). 등록만이 아니라 raw_files 도 생기지 않는다.

**Why:** D2-0082 ①(RLHF 제외, 2026-10-17)에서 `sources.use.aihub_rlhf: register_only` 로 바꿀 때 드러남. 결정 취지는 「영구 등록만」인데 값 그대로면 등록 자체가 사라진다. 선례 `admrul_history_versions` 는 enabled_by 가 아니라 params_from_config 로 어댑터 파라미터가 된다.

**How to apply:** 켜기 키에 세 번째 값을 넣으면 config 주석과 docs/tools/ingest.md §11.6 에 「register 가 이 값을 받는 방식은 판 N 에서」를 함께 적는다(run 이 주석인 동안만 무해). 또 config 에 `off`·`on`·`yes`·`no` 를 문자열 값으로 쓰면 YAML 1.1(PyYAML)이 불리언으로 읽으니 따옴표를 둔다 — `base_model.thinking_mode: off` 는 따옴표 없는 기존 예외. 관련 [[feedback-filter-value-single-home]].
