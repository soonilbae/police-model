---
name: project-vllm-flashinfer-jit-ninja
description: respgen·eval vLLM 작업 프로세스 2차 막힘: 예열의 FlashInfer 표본기 JIT 가 ninja 못 찾음 → PATH 에 venv bin + VLLM_USE_FLASHINFER_SAMPLER=0(탐욕이면 원래 안 씀); CPU 로 JIT 빌드까지 재현하는 법
metadata:
  type: project
---

2026-11-23 §19 고침 뒤 다시 `Engine core initialization failed`. vLLM 0.28 은 기동 예열에서 top-k/top-p 표본기를 한 번 돌리고, 기본값이면 FlashInfer 표본기를 실행 중 JIT 빌드(ninja·nvcc) — 환경에 flashinfer_jit_cache/cubin 없음. 작업 프로세스는 envs/infer-vllm/bin/python 으로만 떠서 PATH 에 venv bin 없음.

**Why:** 실제 요청은 온도 0·명시 씨앗이라 vLLM 이 FlashInfer 표본기를 안 씀(sampler.py any_greedy/any_explicit_seed) → 끄면 결과 같고 빌드 0. pdf2md 선례도 「실행 중 빌드 금지」로 같은 env.
**How to apply:**
- 작업 프로세스 env 는 `worker_env(environ, executable)` 순수 함수(두 도구 글자 같음 — eval 시험이 대조). venv python 은 심볼릭 링크라 resolve 하지 말 것.
- nvcc 판: 시스템 /usr/local/cuda 13.2(PATH 밖), envs nvidia/cu13 13.4, torch 13.0 — CUDA_HOME 을 cu13 으로 가리키지 않음.
- CPU 에서 JIT 까지 확인 가능: infer-vllm 인터프리터로 `gen_sampling_module().build()` + FLASHINFER_WORKSPACE_BASE=tmp + FLASHINFER_CUDA_ARCH_LIST=8.0 → 113초에 sampling.so (A100). PATH 빼면 같은 ninja 오류.
- 하네스: git 과 heredoc/for 가 한 명령에 섞이면 거부 → 스크립트는 Write 로, git 명령은 따로.
[[project-vllm-worker-ckpt-view]]
