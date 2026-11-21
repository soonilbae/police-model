---
name: project-ckpt-gemma4-adapter
description: ckpt gemma4_unified 어댑터 회차(D2-0408 ③) — 새 구조의 저장 버퍼가 종료 검사(verify_hf.expected_shapes)를 깸·워크트리에서 시험 실행법(uv 금지, PMODEL_TRAIN_HF_PYTHON)·transformers 5.19 변환표
metadata:
  type: project
---

- 새 구조를 어댑터 표에 더하면 **저장 버퍼**(매개변수가 아닌 state_dict 항목, 예 gemma 층별 `layer_scalar`)가 실행 쪽 `hf.expected_keys` 는 통과해도 종료 검사 `verify_hf.expected_shapes`(named_parameters 만)에서 `files_present` 로 실패한다. 두 함수가 같은 규칙(매개변수 + 저장 버퍼, 묶인 별칭 제외)을 따로 구현해야 함.
  **Why:** qwen3·qwen3_5 에는 저장 버퍼가 없어 숨어 있었음. **How to apply:** 새 어댑터의 가짜 fixture 에 실제 구조의 버퍼가 들어가는지 먼저 확인.
- 워크트리(uv 금지) 시험 실행: `PMODEL_TRAIN_HF_PYTHON=/DATA/police-model/envs/train-hf/bin/python`(ckpt_fx.ROOT 가 워크트리라 envs 가 없음) + `PYTHONPATH=<워크트리>/packages/*/src:tools/*/src` 로 `/DATA/police-model/.venv/bin/python -m pytest <경로> -m 'not gpu and not network' -p no:cacheprovider --rootdir=<워크트리>`(★ `-m "slow or not slow"` 는 GPU 시험까지 돌림 — 쓰지 마라, 2026-11-21 사고); 작업 디렉터리는 /tmp. ckpt 전체 약 4분(80 통과·5 건너뜀=torch 없는 .venv 의 건너뜀).
- transformers 5.19 gemma4_unified: 저장 이름 vision_embedder.* 는 변환표로 모델 안 embed_vision.* 가 됨(save_pretrained 가 다시 되돌려 저장), 타워 없음·임베더만, 텍스트 설정 tie_word_embeddings 기본 true, 텍스트 클래스로 래퍼를 열면 예외 없이 키 전부 빠짐(87/97 fixture) — AutoModelForCausalLM 은 래퍼 클래스를 골라 줌(판마다 다름).
- gate_fx.run_ckpt 에 `pre=`(도구 호출 전 파이썬 한 줄) 추가 — 음성 대조 대역 어댑터를 꽂는 일반 통로.
