---
name: project-sft-s3-check
description: sft S3(LoRA 지시학습, §28) CPU 시험 산출 독립 검증 2026-11-21 — 병합·어댑터·trace·⑧ 독립 일치, 결함 없음, 한계(어댑터 파일 bf16·declared params)
metadata:
  type: project
---

재료 `/home/knpu/.claude/jobs/e23e1d7f/tmp/s3/de_art/out`, 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/de_s3/`(lib·c1 병합/어댑터/full 칸·c4 trace·c5 measure·c6 분할 대 한 장·c7 ⑧ 독립(transformers+zstandard, 기록 순서·마스크 직접 재구현)·c8 manifest 수지·c9 토크나이저), train-hf 인터프리터 `-I`, peft 없음.

- 병합 = 기반 + scale·B·A: 3 run 전 대상 층(14·14·8) 허용(2^-8|e| + 2^-7·scale·|B||A|) 안, 최대 차 1.2e-3/1.8e-3/5.6e-4. 대상 밖 텐서 init 과 바이트 같음. 어댑터 파일은 **bf16**(A·B 모두) — 병합은 fp32 어댑터에서 났을 것이라 파일 재병합과 bf16 정확 일치율 57~59%뿐.
- trace: lora1·lora2·inst 와 full 의 records·tokens·loss_tokens·lr·data_order.json 바이트 같음. 첫 걸음 손실 lora 11.930277 대 full 11.930190(상대 7.2e-6 = 동결 bf16). 분할 2 순위 대 한 장 손실 최대 상대 6.4e-5(걸음 15), 병합 가중치 최대 절대 6.3e-3·갱신 크기 대비 1.35%.
- 기록 순서(sha256 "seed:e:id")·토큰 수·손실 토큰 수를 독립 재구현해 20걸음 전부 일치. ⑧ 독립: bf16 병합 손실 11.730484451 대 도구 11.730484327; 배율 1 병합 8.78e-3(도구 8.8e-3 일치).
- sft.lora trainable 4096(r=8 all_linear)·896(r=4 attention) 일치. 분모 params=2,500,000 은 init checkpoint.json 선언값(실제 텐서 원소 2,435,696) — 픽스처 한정.
- MFU = (4P+6P_a)·tok/s ÷ (peak 100 TFLOPs, params 의 gpu_peak_tflops) 정확 일치.
- 한계: peft 없어 PEFT 실제 로드 미시험, target_modules 가 정규식 문자열, base_model_name_or_path 가 content_id(HF 경로 아님).
