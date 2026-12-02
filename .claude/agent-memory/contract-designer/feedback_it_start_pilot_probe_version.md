---
name: feedback-it-start-pilot-probe-version
description: 공식 지시 모델 출발 sft run 을 배선할 때 — chat_source 를 넣지 말고(지시가 틀 출처), 학습엔 probe 필수, probe 판은 지금 ckpt 반입 판으로 잰 판(@v2)인지 probe.json init 으로 확인
metadata:
  type: feedback
---
2026-12-02 지시 출발 5% 파일럿 배선(sft_pre_gemma_lora it · sft_pilot5_it_gemma_lora · ev_sft_pilot5_it_gemma)에서 확인한 셋.

1. 조율자 지시는 「chat_source 같은 it」이었지만 지시 출발이 chat_source 를 받으면 sft 가 input_invalid(tool.toml chat_source 주석 · checks.py instruct_start) — 배선 시험 p_params 도 「지시 계보는 틀 출처를 받지 않음」. 지시를 그대로 옮기지 말 것.
2. 공식 지시 출발 train 은 probe 필수(inputs.probe_for_instruct_start, probe_required). 점검(preflight)엔 선택.
3. `forgetting-probe-gemma-4-12b-it@v1`(af763903)은 옛 반입 판 752abff 로 잰 것 — 지금 `model-ckpt.gemma-4-12b-it@gate_passed` = 42dc1e07, 맞는 판은 v2(bd29f991, D2-0886). edges.probe_same 이 probe.json init = init content_id 를 대조하므로 @v1 은 시작 전 검사에서 막힘. 그런데 배선 시험 p_tokenizer_switch_probe 가 SFT 목록 단계의 probe 를 @v1 로 하드코딩 → 점검 run(sft_pre_gemma_lora 안)엔 probe 를 빼고, 새 단계(목록 밖)의 학습 run 에만 @v2. C 사슬·cptit 의 @v1 고정도 같은 문제(test-engineer·조율자 몫으로 보고).

**Why:** 지시·시험 기대가 계약(도구)과 어긋나 있었고, 그대로 따르면 GPU 직전 precheck 에서 멈춘다.
**How to apply:** 지시 출발 run 배선 시 `python3 -I -c` 로 `output/eval/<probe>/<id>/probe.json` 의 init 을 ckpt `_aliases.json` gate_passed 와 맞대고, 판 번호는 `_versions.jsonl` 에서. 관련 [[feedback_preflight_per_init]] [[feedback_pilot_variant_separate_stage]] [[feedback_diagnose_check_init_before_hypothesis]]
