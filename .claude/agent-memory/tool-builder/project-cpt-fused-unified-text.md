---
name: cpt-fused-unified-text
description: cpt 회차 CPT-fused(2026-11-28, D2-0769 ①) — 융합 손실 목록에 gemma4_unified_text 추가, 머리 경로 동일, 코드 판만 바뀐 run 은 compat 로 낡지 않음
metadata:
  type: project
---

융합 손실 허용 목록(lossfn.FUSED_LOSS_MODEL_TYPES)에 `gemma4_unified_text` 를 더함. ckpt 가 gemma-4-12b 에서 떼어 낸 글자 모델의 config 최상위 model_type 이 이 값(Gemma4UnifiedForCausalLM)이라 precheck 가 막았음. transformers 5.19 소스 대조로 머리 경로(norm→lm_head→소프트캡)가 gemma4_text 와 같아 코드는 목록만 넓힘. 시험 = c2_driver 의 `gemma4_unified_text` 꼴(k_eq_v·global_head_dim·짧은 미끄럼 창).

**Why:** 실행 키에 `source_digest`(tools/cpt/src)가 들어가지만 cpt tool.toml `[compat] compatible_from = 1` 이라 코드 판만 다른 끝난 run 은 「끝남(호환)」 — 낡음 보고 시 이걸 먼저 확인.
**How to apply:** 낡음 질문엔 runner._compat_why 와 도구 [compat] 를 먼저 본다. pmodel status 는 워크트리에서 돌리지 말고(산출 폴더 없음) 소스 지문(manifest.tree_digest)을 두 뿌리에서 비교. 공용 엔진 사본(packages/pmodel-train·_vendor)의 같은 목록은 이 회차에 안 바꿈 — sft 가 Gemma 융합 손실을 쓰면 따로 동기화.

**같은 회차 ⑤b 진단(D2-0770)**: Gemma-4-12B ⑤b 불일치(0.94)는 bf16 자료형뿐 — fp32 로 cpt Watcher 를 돌리면 eval ref 와 비트 같음. 큰 몫은 소프트캡 30 로짓의 bf16 간격 0.125 양자화(머리만 fp32 → 0.976), 나머지는 몸통 bf16. 코드 안 고치고 계약 질문(§15.37). 한 장에서 `model.to(bf16)` 가 FSDP param_dtype bf16 8장 결과를 거의 그대로 재현.
**How to apply:** 학습 도구 채점과 eval 대조가 어긋나면 먼저 같은 코드를 fp32 로 돌려 비트 일치부터 확인 — 코드 결함과 자료형 오차를 한 번에 가름.
