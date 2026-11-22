---
name: feedback-cpt-wiring-version-pin-and-arm-copies
description: 학습 단계 배선(cpt 등)에서 — 아직 없는 산출을 @v<N> 으로 고정할 때 표본도 판 번호를 먹는 함정, 갈래 사본 키를 정본 옆에 두고 시험으로 묶는 법, cpt 명령별 파라미터 허용표
metadata:
  type: feedback
---
2026-11-22 배선 회차 CP-w(cpt 점검·학습률 탐침·시범 2×2·본 CPT)에서 확인한 것.

1. **표본 산출도 `_versions.jsonl` 에 판 번호를 받는다**(㉠ output/ingest/police-whitepaper-raw — 표본이 v4). 「파일럿 먼저」 규칙 아래에서는 아직 없는 산출을 `@v1` 로 고정하면 v1 이 표본이 되기 쉽고, 표본 입력은 하류가 `input_is_sample` 로 거부 → 레시피 머리 주석에 「전체 산출 승인 뒤 판 번호로 한꺼번에 고침」을 적고, 레시피 시험에 「그 참조가 모든 run 에서 같다」를 넣는다(한 곳만 고치는 사고 방지).
2. **갈래 덮어쓰기 사본(탐침 점·둘째 시드·LoRA 일정)은 정본과 같은 파일·같은 덩이 아래**(cpt.training.arms) — mix 의 `experiments.arm_params` 는 「arm_changes 요인 안」 제한이 붙은 혼합 자리라 탐침을 섞지 않음. 이미 cf1 에 덩이로 선언된 키(`cpt.training`) 아래라 선언 추가 불필요. 사본 = 정본 + 허용 차이 칸만(_diff 집합 대조)으로 시험.
3. **cpt 명령별 허용**(checks.command_fit_problems): preflight = lr_peak·decay_floor·경보·preflight 입력 거부, preflight_check·early_window_tolerance·gpu_peak_tflops 필수 / train = checkpoints·probe·경보 거부 / stable = decay_floor·merge 거부 / pretrain = merge last_k_average·decay_floor 필수. LoRA 한 장 = num_gpus 를 싣지 않음(기본 1 · 점검 대조 칸이라 점검도 같게). 레시피 시험에서 TrainParams + lr/floor/command_fit/lora_pair 를 직접 불러 「사람 값 대기(null·probe)만 남음」을 확인.
4. 학습률 탐침이 **본 자료의 점검**을 받으므로 본 자료 점검은 본 CPT 직전이 아니라 탐침 앞 — 계획 문서 순서표와 계약이 어긋날 수 있으니 계약 문장(§15.10)을 먼저 본다.

**How to apply:** 학습·평가 단계를 레시피에 이을 때, 그리고 판 고정 참조를 새로 적을 때. 관련 [[feedback-sealed-inputs-and-self-ref-loops]] [[feedback-recipe-literal-params-each-model-split]] [[feedback-method-arms-and-decision-churn]]
