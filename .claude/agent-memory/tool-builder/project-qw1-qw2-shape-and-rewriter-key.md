---
name: project-qw1-qw2-shape-and-rewriter-key
description: 4B 감사 QW1·QW2(2026-11-22): transformers 4→5 재저장 차이 칸 실측법·빼는 칸 목록 모양 해시·respgen 항목 하나 파라미터·toolspec sync-copies 가 errors.py 를 tool.toml 로 덮음
metadata:
  type: project
---
QW1(sft 점검 모양 칸)·QW2(respgen 열쇠 좁히기) 회차에서 알아낸 것.

- **재저장 차이 실측법**(GPU 없이): config.json 만 tmp 로 복사 → envs/train-hf 파이썬 `-I` 로 AutoConfig → `torch.device("meta")` 안 from_config → gradient_checkpointing_enable → config.dtype="bfloat16" → config.save_pretrained. 4.51 저장본(Qwen3 4B·8B)은 transformers_version·torch_dtype 빠짐·rope_theta/rope_scaling→rope_parameters·layer_types 전부 full·pad_token_id null 이 생김. Qwen3.5 는 tie_word_embeddings 칸이 새로 생기고 Gemma4 는 per_layer_config 로 바꿔 씀(모두 정규화 밖 = 안전한 어긋남).
- 모양 해시는 「빼는 칸 목록」으로(모르는 칸은 어긋남 쪽). cpt preflight_same 은 init content_id 대조라 결함 없음.
- 4B 기반·지시 고정 판 config 는 ~/.cache/huggingface/hub/models--Qwen--Qwen3-4B{,-Base}/snapshots 에 있음(사람이 받아 둠).
- **toolspec --sync-copies 방향 = tool.toml [errors] → errors.py**: errors.py 를 먼저 고치면 덮여 사라짐. 문구는 tool.toml 에서 고치고 sync. 중첩 객체 파라미터(등록부 항목)는 respgen toolspec `_ftype` 이 $ref 를 못 따라가 KeyError — ckpt toolspec 꼴로 넓힘.
- 레시피는 문자 그대로 값을 못 넘김(params_from_config 점 경로만) → 이름+항목을 두 파라미터로(짝 표 한 칸 `instruct_pairs.<기반>` + `models.<짝>`). 도구 파라미터를 바꾸면 레시피 시험(test_recipe_rw_mix_wiring)이 배선 회차 전까지 실패 — 보고에 명시.
- status 전후: tmp/qw1/status.sh(git archive HEAD 사본 vs rsync 작업본, 그림자 출력 루트).

**How to apply:** 체크포인트 대조를 바이트로 하는 곳을 보면 저장기 판 차이를 먼저 의심하고 위 실측법으로 칸을 잰다. [[project-sft-s2-preflight]] [[project-respgen-registry-entry]]
