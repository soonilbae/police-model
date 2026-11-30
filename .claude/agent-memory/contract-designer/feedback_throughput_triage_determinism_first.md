---
name: feedback-throughput-triage-determinism-first
description: 사전학습 처리량이 낮을 때 — 점검 산출 ⑥ determinism_cost(결정 켬/끔 걸음 실측)를 먼저 보고, micro_batch·FSDP 통신은 어림으로 작음을 보인다
metadata:
  type: feedback
---
처리량 가름은 출발 전 점검 measures 의 `cpt.preflight.detail.⑥.determinism_cost` 부터 본다 — Gemma-4-12B LoRA 8장에서 결정 켬 184초 vs 끔 89.6초(2.05배)가 이미 실측돼 있었다(2026-11-29 THROUGHPUT-triage).
**Why:** 조율자는 micro_batch·FSDP all-gather·재계산을 의심했지만, 어림하면 통신 ≤2%·mb 1.05~1.15배, 재계산 끄면 mb1 도 ~100GB 로 OOM. 8장은 cpt.md §13.5 로 이미 비트 같음을 약속하지 않아 결정 조건은 보장 없이 2배를 치른다.
**How to apply:** ① determinism_cost 비율 ② nvidia-smi 사용률·전력(100%·고전력이면 CPU/통신 아님) ③ 모델 config 의 sliding_window·head_dim(Gemma 전역 512 → flash 불가, SDPA 명시 마스크라 창 층도 8,192² 전부) 순서. 결정 조건 끄기는 config 키가 없고 시험 손잡이뿐 → 사람 질문(계획 초안 §2.3) + 계약. mb 바꾸면 `schedule.grad_accum == cpt.lora_arm.grad_accum` 시험 두 곳이 깨짐(뜻은 mb×ga=64).
