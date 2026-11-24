---
name: feedback-registry-dotted-names-cf1
description: config 모델 등록부(base_model.models) 항목에 키를 더할 때 — (갱신 2026-11-23) 점 든 이름 잎도 이제 cf1 선언 가능, 등록부 통째 선언은 tiny-wiring 변경을 가림
metadata:
  type: feedback
---

`test_p1_close_te.py` 의 cf1_world 는 선언 키를 `key.split(".")` 로 내려가 옛 사본에 값을 복사한다. 그래서 `base_model.models.qwen3.5-9b-base.arch` 같은 잎은 선언하면 KeyError(점 든 이름: qwen3.5-9b-base·qwen3.5-9b·qwen3-1.7b·qwen3.5-text).
`base_model.models` 를 통째로 선언하면 기계적으로는 되지만, run 이 읽는 `tiny-wiring` 의 값 변경까지 옛 사본에 복사돼 cf1 이 못 잡는다(시험 약화).

**Why:** 2026-11-06 D2-0383 ② 로 등록부 선언 항목(arch·chat_template·thinking·released·license)을 더할 때 걸림. 「키 목록만 맞춘다」 범위에서는 시험 논리를 못 바꿈.

**How to apply:** 등록부에 새 항목을 더할 때는 머리 주석에 「적지 않음 = 미선언 → 쓰는 도구가 이유와 함께 거부」로 정의하고, 명시 null 은 새 이름(점 없는) 자리에만 둔다 — 그 자리 하나를 NEW_KEYS 에 접어 넣음. 이름 바꾸기는 REMOVED(옛 이름)·NEW(새 이름)·CHANGED(그 이름을 담은 목록 키) 셋을 함께. tiny-wiring 은 ckpt run 이 통째로 읽으므로 키를 더하면 run_key 가 바뀐다 — 손대지 않는다. 관련 [[feedback-config-value-frozen-by-split-test]], [[feedback-wiring-new-run-pitfalls]].


**갱신 2026-11-23**: cf1_world 가 「지금 설정에 있는 가장 긴 앞머리」로 점 든 이름을 붙여 읽도록 고쳐짐 — `base_model.models.qwen3.5-9b.arch`·`.revision` 같은 잎 선언이 그대로 통과(측정 전용 등록 회차에서 ㉠ cf1 3 통과). 위의 KeyError 서술은 옛 사실.
