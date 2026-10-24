---
name: project-train-hf-determinism
description: train-hf 이미지(torch 2.13 cu130) 에서 tiny CPT 결정성은 use_deterministic_algorithms 가 실제로 필요 — 끄면 같은 시드 두 번의 가중치 해시가 다름(2026-10-23 실측)
metadata:
  type: project
---
2026-10-23 세로 한 줄 환경 실측(scripts/research/2026-10-23_vslice/env_probe_*.{py,sh}): 같은 시드 두 프로세스에서 손실 열·model.safetensors sha256 이 같으려면
CUBLAS_WORKSPACE_CONFIG=:4096:8 + torch.use_deterministic_algorithms(True) + cudnn.deterministic 가 필요. CUBLAS 만 걸고 deterministic 을 끄면 해시가 달라진다(속도 차 ~8%).
Qwen3.5 토크나이저(len 248,077)를 쓰면 tiny 모델 매개변수의 ~92% 가 임베딩 — 메모리 대부분이 logits(batch×seq×248k).

**Why:** cpt 도구의 「결정적 도구는 두 번 돌려 해시 같음」 시험이 이 조건에 달려 있다.
**How to apply:** cpt/eval 도구 구현 때 이 조건을 코드에 넣고, 끈 판을 음성 대조로 쓴다. 판·GPU 가 바뀌면 다시 잰다.
