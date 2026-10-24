---
name: feedback-key-impact-analysis
description: 캐시 키·정체성에 닿는 안(엔진 정체·시험 손잡이·승인 값·표본 전용 파라미터)을 분석할 때 먼저 보는 넷 — 규칙 판 = 전 산출물 무효, 사본 = 전 도구 재계산, 머리 = content_id, 이미 있는 키 칸
metadata:
  type: feedback
---

2026-10-24 spine 정리 회차(D2-0224)에서 「키를 바꾸지 말고 영향만」 분석하며 확인한 사실(코드로 다시 확인할 것):

1. `MANIFEST_RULES_VERSION` 을 올리면 resolved_config 첫 줄이 바뀌어 **모든 산출물 content_id 가 바뀌고**, `read_resolved_config` 가 옛 판을 거부해 기존 산출물 전부가 읽히지 않는다.
2. `manifest.py` 를 고치면 열 도구의 `_vendor/manifest.py` 사본(일치 시험 `check_vendored`)이 함께 바뀌고, 사본은 `[source].include` 안이라 **전 도구 소스 digest → 전 단계 낡음·캐시 미적중**(판을 안 올리면 content_id 는 그대로 다시 정착).
3. resolved_config **머리도 산출물 파일**(content_id 에 듦) — 「캐시 키 밖 값(승인 값)을 재실행 머리에 싣기」는 키 밖이 아니다. 키 밖 기록 자리 = `logs/run_context.json`(`params_ignored`)·run 기록 `plan.json`.
4. `derivation_key` 에는 이미 `engine`·`engine_versions` 칸이 있다 — 엔진 정체는 manifest 규칙을 안 건드리고 그 도구만 재계산하는 길이 있다. run_key(spine 만, `recipe.py`)만 바꾸는 안은 「한 번 낡음 → 도구 캐시 적중」이라 싸다. tool.toml 은 소스 digest 밖.

**Why:** 사람 질문(정체성에 넣을지)의 비용 칸을 「전 산출물 재생성」과 「한 도구 재계산」으로 정확히 갈라야 추천이 선다 — 지시서가 준 예시(재실행 머리 주석)가 실제로는 content_id 를 바꾸는 길이었다.
**How to apply:** 키에 닿는 안마다 ① 규칙 판 ② 사본 ③ content 파일(머리 포함) ④ 기존 칸 재사용 ⑤ run_key 만 — 다섯 갈래로 비용을 적고, output/ 의 도구별 manifest 수를 직접 세어 붙인다. 관련: [[feedback-spine-contract-constraints]], [[feedback-audit-findings-vs-decisions]]
