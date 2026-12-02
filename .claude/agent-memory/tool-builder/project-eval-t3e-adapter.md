---
name: eval-t3e-adapter
description: eval T3-E 어댑터 비병합 적재 실측(2026-12-02) — vLLM 0.28 Transformers 백엔드에 r256 LoRA 붙음 328/328, 병합본과 첫 토큰 8/8, 계약 config 대조가 실데이터에서 어긋남
metadata:
  type: project
---
2026-12-02 GPU 한 장 실측(sft-pilot5-it-lora-gemma-4-12b/28ab30015714 + 기반 ckpt 42dc1e07b726, envs/infer-vllm):
- Resolved architecture TransformersForCausalLM, enable_lora·max_lora_rank 256 로 뜸. 기동 210초(LoRA 예열·Triton JIT 포함, 병합본 64초).
- 적재 모듈 수 = 328(어댑터 파일 모듈 수와 같음). 셈법: collective_rpc 로 worker.model_runner.lora_manager._adapter_manager 의
  modules 마다 _get_lora_layer_weights(lora_model, name) — packed(gate_up)는 lora_a 목록의 None 아닌 수. callable rpc 는
  VLLM_ALLOW_INSECURE_SERIALIZATION=1 이 있어야 함. lora_model.loras 열쇠는 묶음 뒤라 280(셈에 쓰지 말 것).
- 어댑터 없음 ≠ α1, α0.5 는 그 사이, α1 재요청 완전 같음. 병합본 대 α1: 첫 토큰 8/8, 전체 같음 6/8, 첫 로그확률 차 ~0.01.
- Gemma v_proj 는 48 층 중 40 층만(전역 층 k=v) → 328 = 48·6 + 40.
- 함정: sft 산출 model/config.json 은 transformers 5.19 재직렬화(per_layer_config)라 기반 config.json 과 JSON 이 다름
  (AutoConfig.to_dict 로는 _name_or_path 만 다름) → 계약 edges.adapter_base 「JSON 값 같음」이 추천 입력에서 실패.

**Why:** 다음 회차(adaptercheck 실실행·sft export-adapter)가 같은 함정을 다시 밟지 않게.
**How to apply:** config 대조 규칙이 바뀌었는지 eval.md §42.2 를 먼저 확인하고, 모듈 수는 packed 를 풀어 센다.
