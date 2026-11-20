---
name: project-cpt-c1-schedule
description: cpt 판 3 C1(wsd·warmup_stable·구간 순서·재가열 금지): GPU 없이 cli 전 경로를 도는 CPU 구동기로 판 2 바이트 골든 대조, 진짜 mix blend 에 blocklist_residual 없음, init 이 checkpoint_native 를 거부하던 결함
metadata:
  type: project
---

cpt 구현 회차 C1(2026-11-20, docs/tools/cpt.md §15.19).

**알아낸 것:**
- GPU 금지 회차에서도 cli 전 경로를 돌릴 수 있다: `tests/cpu_cli_driver.py` 가 `hf.gpu_status`·`hf.train` 두 자리만 `fsdp.train_sharded(num_gpus=1, device="cpu")` 로 바꿈(train-hf, OMP_NUM_THREADS=2). 같은 기계에서 가중치까지 바이트 결정적 → `git archive` 옛 src 와 새 src 로 같은 합성 입력을 돌려 판 2 호환을 파일 sha 로 증명(골든 tests/fixtures/c1_legacy_golden.json). 한 장 경로(engines/hf.py 단일 프로세스)는 여전히 GPU 시험 대기.
- 계약 판을 올리면 resolved_config.yaml 의 contract_version 한 줄만 달라짐(content_id 는 달라지나 spine [compat] 가 덮음). 실제 승인 tiny 산출은 판 1.
- 진짜 mix blend 산출 measures 에 `mix.blocklist_residual` 이 없어 cpt `binidx.exclusions_applied` 가 거부(mix 시험 재료 World.with_budget + run_blend 로 진짜 blend 를 만들어 대조해서 잡음). 손 fixture 만으로는 못 봄.
- 판 2 코드는 init 으로 `checkpoint_hf` 만 받아 앞 cpt 산출(checkpoint_native)에서 잇지 못했음 — 재가열 거부 종단 시험이 input_missing 으로 실패해 발견.
- status 전후: git archive 기준 트리 + 두 트리에 pmodel.toml(그림자 출력: _registry·_index 복사, 나머지 링크, endpoints 절 없음·빈 env_file) — 각 수십 분, run_in_background.

**How to apply:** C2~C4 도 같은 CPU 구동기로 종단 시험·옛 코드 골든 대조를 먼저 한다. 소비자가 읽는 생산자 measure 는 진짜 생산자 코드 산출로 한 번 대조한다.
