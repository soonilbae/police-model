---
name: feedback-unread-config-guard-design
description: 「읽지 않는 설정 키가 있으면 거부」 장치를 설계할 때 — 소유 접두 안 다른 도구 키·갈래 덮어쓰기·cache_ignore 보기의 낡음 틈, 그리고 생산자 기록 이름은 실제 산출에서 확인
metadata:
  type: feedback
---
2026-11-17 mix 판 7 문안(§19) 감사에서 고쳐야 함 16건이 나온 교훈.

1. 소유 접두(예: `replay`, `synth.rephrase_*`)를 잡으면 그 안에 **다른 도구가 읽는 잎**(replay.ccl_train_allowed=prep, augmentation_types_allowed=ingest)과 표에 안 올린 옛 키가 섞여 있다 → 처분 종류에 `elsewhere=<도구>` 를 두고, 합친 config 잎을 기계로 펼쳐 처분 없는 잎 0 을 확인한 뒤 낸다.
2. 「보기 값 = 받은 파라미터」 대조는 대리·탐침 갈래 run 을 막는다 → 갈래별 config 잎(`experiments.arm_params.<갈래>`)+파라미터 `arm` 으로 덮어쓰기 자리를 선언하고 arm_changes 요인으로 제한.
3. 보기 파라미터를 cache_ignore 로 두면 새 키가 생겨도 run 이 「끝남」 — config.local 은 spine `config_unknown_key` 가 막고, config.yaml 추가는 정적 시험이 막는다는 논증을 문안에 적어야 함.
4. 「manifest 의 사후 검사 목록에 X」 같은 판정자는 **승인 산출을 열어** 실재 확인(qagen `qg.answer_shape` 는 measure `qagen.answer_shape.checked` 로만 남음).
5. 새 타입을 기존 타입의 `is_a` 자식으로 두면 spine 타입 호환이 엉뚱한 자리로 통과시키거나(mixed_training_jsonl→derived) 생산자 requires(reward.gold_passes)를 물려받는다 → mixed_* 는 뿌리 타입.
6. config 주석에 적힌 사람 결정 문구(「모자라면 비율을 낮춤」·D2-0212 ④ 예산 조정)를 「사람이 고침」으로 바꾸면 재해석 → Q2 로 일탈 표시.

**How to apply:** 큰 집행 계약 문안은 쓰기 전에 ① 합친 config 잎 펼치기 ② 입력 산출 measures 열기 ③ 같은 결정의 config 주석 원문 대조를 먼저. 관련 [[feedback-precondition-and-decision-deviation]] [[feedback-required-paths-mechanics]]
