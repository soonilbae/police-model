---
name: project-cpt-clora-check
description: cpt C-lora(LoRA 사전학습, §15.24) CPU 시험 산출 독립 검증 2026-11-21 — 병합·평균·이음 독립 일치, 분할 재개 상태에 동결 lm_head 섞임, ⑨ 둔감
metadata:
  type: project
---

재료 `/home/knpu/.claude/jobs/e23e1d7f/tmp/clora/de/clora_cpu0/out-*`(복사본), 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/clora/de_check/`(lib·c1~c9, 제품 코드 import 없음, train-hf 인터프리터).

- 병합 = 기반 + 8·B·A: 어댑터 폴더 51곳 모두 허용 이내(최대 차 1.38e-3, 허용 대비 0.887), 대상 밖 텐서 init 과 바이트 같음, sha·모양·config 일치. bf16 완전 일치 비율은 60~67%뿐(델타가 가중치의 ~2배라 상쇄 근처 ulp 수백 차) — 허용 식(2^-8·|e| + 2^-7·배율·|B||A|) 안.
- merged = 지점 병합 가중치 fp32 평균→bf16 전 텐서 일치. A·B 따로 평균하면 최대 2e-3 달라짐.
- a↔c·a↔b 지점·kr-a↔kr-b·g2-a↔g2-b·단일↔분할 모두 바이트 같음.
- 독립 순전파(transformers Qwen3, peft 없음): 어댑터 단 모델 = fp32 무반올림 병합 로짓 4e-6, bf16 병합본과는 로짓 3e-2(반올림 고유). 손실 상대 차 9.5e-6.
- 발견: 분할(DCP) 경로 train_state 에 동결 bf16 `model.lm_head.weight`(묶인 임베딩) 가 들어감 — 계약 「기반 저장 안 함」과 어긋남(한 장 model.pt 는 A·B 14개뿐). 실모델이면 0.8~1.2GB/상태.
- ⑨ 는 가짜 모델에서 둔감: 임의 토큰으로 배율 1 대 8 손실 차 4e-4 < 허용 2e-3 → ⑤a 가 실제 방어선.
- fsdp 라벨 run 은 params 가 single 과 같고 env `PMODEL_CPT_TEST_ENGINE_PATH` 로만 갈림 — 산출만으로 어느 경로인지 못 가림(run_context 에 없음).
