---
name: feedback-deterministic-sft-response-routing
description: 결정적 응답(이미 「근거 + 답:」 꼴)을 내는 새 지시학습 객관식 과제를 혼합에 넣는 길 — respgen 유지표·sft_jsonl 꼴 목록 둘 다 끝난 GPU run 을 낡게 함, 새 하위 타입 + requires 면제가 싼 길
metadata:
  type: feedback
---
새 객관식 지시학습 과제의 응답을 생산자가 결정적으로 지으면(form=mcq), mix `inputs.response_form` 이 기록 단위로 「재작성 안 된 객관식」을 거부한다(`meta.rewrite.applied` 만 봄).

피할 길 셋의 비용(㉠ 2026-11-25 확인):
- respgen `KEEP_TASKS_V1` 에 과제 추가 → `CONST_VERSIONS.keep_tasks` 가 derivation_key 재료 → **끝난 재작성 run 전부 낡음**(GPU 재실행). respgen 은 [compat] 없음. 엔진은 LazyEngine 이라 유지 과제만이면 안 뜨지만 precheck `env.gpu` 는 돎.
- `sft_jsonl.enums.form` 에 새 값 → respgen `typechecks.ENUMS` 사본(계약 시험 대조) 고쳐야 함 → 같은 낡음. 또 is_a 하위 소비자에게 부모 enum 밖 값은 위반.
- **고른 길**: 새 하위 타입(is_a sft_jsonl, form 은 mcq 그대로) + `requires = ["response.answer_line_gold"]` + mix 의 is_a 사본 한 줄·타입 수준 면제(requires 를 가진 타입). trainset §22(exam).

**How to apply:** 결정적 응답 과제를 더할 때 먼저 이 셋을 비교. 끝난 GPU 산출을 건드리는 상수·사본은 피하고, 면제 근거는 선언(requires)에 둔다. 관련 [[feedback-spine-contract-constraints]] [[feedback-types-record-string-is-parsed]]
