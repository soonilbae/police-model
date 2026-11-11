---
name: feedback-recipe-literal-params-each-model-split
description: 레시피로 조건(0샷/5샷 등)을 갈라 선언할 때 — run 에는 리터럴 파라미터 자리가 없고(params_from_config·params_from_art 뿐) each_model 은 단계 안에서 모델당 배선 하나라 조건마다 단계를 나눈다
metadata:
  type: feedback
---

2026-11-11 D2-0432 계약 회차(기준점 0샷/5샷 단계 선언)에서 코드 읽기로 확인한 레시피 제약 둘.

1. **run 에는 값을 직접 적는 자리가 없다**(`recipe.py` RUN_KEYS = id·enabled_by·source_entry·params_from_config·consumes·params_from_art·outputs·sample_from_config). `condition: fewshot` 같은 리터럴 파라미터를 레시피에 못 둔다 → 조건은 **입력의 존재**(예: `shots` 있으면 few-shot)나 config 키(`fewshot_k`)로만 갈린다. 도구 계약에서 「조건은 입력·파라미터 존재가 정한다」로 쓰고 기존 enum 파라미터(`condition`)는 도구가 정하는 값으로 내린다.
2. **each_model 은 run id = 모델 이름이라 한 단계 안에 같은 목록 each_model run 둘을 다른 배선으로 못 둔다**(`eachmodel.py` 「같은 모델 이름 두 each_model 이 서로 다른 배선」 오류). 0샷/5샷·묶음마다 **단계를 나눈다**(model_smoke_main·model_smoke_easy 선례). 시드 여럿도 같은 이유로 단계 복제 — config 목록 인덱싱(`cfg_get` 은 매핑만)도 안 되므로 시드 수를 늘리는 설계는 값 키를 늘려야 함 → 「한 run = 시드 하나」로 두고 평균은 보고 몫으로 넘김.
3. 도구에 아직 없는 파라미터·출력 역할·입력 이름을 쓰는 단계는 **주석 초안**으로만(spine 은 파라미터를 도구 [parameters] 와 대조하지 않고, 출력 역할이 tool.toml 에 없으면 로드가 거부) — 초안 머리에 「왜 아직 못 푸는가」와 「푸는 순서」를 적는다.

**Why:** 처음엔 `condition: fewshot` 을 run 에 적고 단계 하나에 0샷·5샷 run 둘을 두려 했는데 둘 다 문법상 불가능했다.
**How to apply:** 조건·변형 갈래를 레시피에 선언할 때. 관련 [[feedback_prereg_and_model_fanout_spine_gaps]] [[feedback_wiring_new_run_pitfalls]]
