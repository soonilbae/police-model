---
name: feedback-relation-check-on-sealed-parent-type
description: 앞 체크포인트와 대조하는 검사(끝 토큰 보존 등)를 타입 요구로 올릴 때 — 봉인 생산자 타입에 두지 말고, 생산자가 아직 도구 범위 이름을 쓰면 requires 줄을 주석으로 확정; 그리고 pmodel-core 쪽 설정 최상위 키 셈 시험
metadata:
  type: feedback
---
2026-11-21 cpt C3 뒤 타입 정리 회차에서 확인(㉠).

1. **대조 검사를 어느 타입에**: 계약 문안이 「checkpoint_hf 쪽」이라 적었어도, checkpoint_hf 의 생산자 ckpt import 는 봉인 단계 도구이고 대조할 앞 체크포인트도 없다. requires 는 is_a 로 상속되고 시험 `test_requires_subset_of_every_producer_postcheck` 가 **모든 생산자** postcheck 를 보므로, 상위 타입에 넣으면 봉인 도구가 깨진다 → 하위 타입(checkpoint_native)·새 타입(checkpoint_series)에만.
2. **생산자가 아직 도구 범위 이름(cpt.eos_preserved)을 쓰면**: 기존 타입에 requires 를 바로 넣으면 계약 시험이 즉시 실패 → 줄을 **주석으로 확정**하고 「도구가 이름을 옮기는 커밋에서 함께 풂」을 적는다. 생산자가 없는 새 타입에는 바로 넣어도 시험 안전.
3. 타입 검사 이름은 타입 범위(`series.*`·`state.*`), 파라미터를 다시 세는 검사는 도구 범위(`cpt.*`)로 가른다 — postcheck 규칙상 `<tool>.*` 는 타입 밖에서도 허용.
4. `packages/pmodel-core/tests/test_p1_close.py::test_real_police_recipe_splits_into_disjoint_files` 는 설정 최상위 키 수를 **숫자로 박음**(26) — pmodel-testing 밖이라 계약 시험에 안 잡히고 2026-11-12(3efc23b: chunk·qagen·rephrase)부터 실패 중이었음(뒤에 sftgen·trainset → 31). 새 최상위 키를 제안할 때 이 시험도 함께 적는다(test-engineer 몫).
5. 인용된 옛 문안을 일괄 치환하면 「옛 문안을 글자대로 읽으면…」처럼 **인용한 자리**까지 바뀐다 — 치환 뒤 occurrence 마다 diff 로 확인.

6. **types.toml 은 spine 사본이라 분야 어휘 시험이 훑는다** — 영어 `verdict`(판정 칸 실제 키)도 금지 목록에 있어 새 타입 주석·enum 이름에 쓰면 test_domain_vocab 이 4개 실패. 자리표시 `<판정 칸>` 과 다른 enum 이름(validity_result)으로.

**How to apply:** 대조형 검사·새 타입을 선언할 때 1~3, config 최상위 키를 더할 때 4, 문안 일괄 고침 때 5. 관련 [[feedback-v2-declaration-pitfalls]] [[feedback-config-value-frozen-by-split-test]] [[feedback-respgen-merge-contract-traps]]
