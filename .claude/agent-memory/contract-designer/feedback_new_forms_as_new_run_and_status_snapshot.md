---
name: feedback-new-forms-as-new-run-and-status-snapshot
description: 끝난 생산 run 에 꼴을 더할 때는 새 config 키 + 새 단계(같은 입력)로, 소비자 목록에 더함 · status 전 스냅숏은 약 54분 — 단계 수로 오염 확인
metadata:
  type: feedback
---

2026-11-24 사전학습 섞기 배선 회차(4지 새 꼴·닫힌 책·꼴 상한 0.35)에서 확인한 것.

1. **끝난 run 을 낡게 하지 않고 꼴을 더하는 법**: 옛 꼴 목록 키(`trainset.cpt.forms.<원천>`)에 더하면 그 키를 읽는 끝난 run 이 「낡음: 설정 변경」. 형제 키(`trainset.cpt.choice_forms.<원천>`) + 새 단계(`trainset_cpt_<원천>_choice` — 입력·enabled_by·나머지 파라미터는 옛 단계와 바이트 같게, forms 만 다름)로 두고, 산출을 소비자(blend `rule_qa`) 목록에 더한다. 소비자가 같은 원천 두 산출을 받는지(id 겹침·원천당 하나 검사 유무)는 소비자 코드로 확인 — blend 는 `meta.source` 한 풀로 셈.
   **How to apply:** 레시피 시험에 「옛 목록에 새 꼴 없음」「새 단계 입력 = 옛 단계 입력」「산출이 소비자 두 단계 목록에 있음」 음성 대조를 둔다. `plan_stage` 로 옛·새 params 차이가 forms 하나뿐인지 본다.
2. **설정 잎이 덩이째 선언된 키 아래면 값 바꿈은 cf1 통과**(`cpt.qa_type_caps` 는 NEW_KEYS_SINCE_BASE 에 덩이째 → judged_task_like_max 0.15→0.35 그대로 통과). 읽는 run 은 `grep "<키>" recipe.yaml` 로 — 보기 파라미터(`cfg_cpt: cpt`)는 실행 열쇠 밖.
3. **`pmodel status --json` 한 번이 약 54분(2026-11-24 ㉠ — 예전 3~4분)** — 백그라운드로 띄운 직후 config·레시피를 고치면 번들 읽기 전에 바뀌어 「전」이 오염될 수 있다. 「전」 json 의 단계 수(새 단계가 없음)로 오염을 확인하고(이번엔 208 = 깨끗), 띄운 뒤 번들을 읽을 시간을 두거나 git archive HEAD 사본으로 「전」을 잰다([[feedback-worktree-status-diff-and-venv]]).
4. 구현 기록 절(§38.12·§19.15)이 「계약 문안 고칠 자리」를 남기면 옛 글은 취소선 + 〔날짜 처분 번호 — 구현 절〕 새 글, 그 목록 머리에 「반영」 표시.

관련: [[feedback-wiring-new-run-pitfalls]] [[feedback-config-value-frozen-by-split-test]] [[feedback-addon-key-and-shared-checker-fit]]
