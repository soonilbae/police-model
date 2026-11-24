---
name: project-eval-batch-invariant-policy
description: eval 배치 불변 정책(Qwen3.5 GDN): vLLM 기동 실패 진짜 까닭은 엔진 자식 표준 오류에만·toolspec --write 가 errors.py·meaning.py 를 덮음·xdist 없음
metadata:
  type: project
---
2026-11-24 eval 파라미터 `batch_invariant`(required|best_effort, eval.md §39) — Qwen3.5-9B 가 vLLM 0.28 배치 불변 모드에서 `GDN_ATTN` 미지원으로 기동 실패.

- **vLLM 기동 실패의 진짜 글은 EngineCore 자식 프로세스 기록에만** 있고 작업 프로세스가 주고받기로 돌려주는 오류는 `Engine core initialization failed` 뿐. 그 글로 가르려면 부르는 쪽이 작업 프로세스 stderr 를 PIPE 로 받아 그대로 흘리며 찾아야 함(_StderrTee) — init 실패 뒤 프로세스 끝을 기다리고 읽기 스레드 join.
  **Why:** 오류 글만 보고 「이 오류면 재기동」을 짜면 영영 안 걸림. **How to apply:** vLLM 기동 오류로 갈래를 탈 때는 실패 로그에서 그 글이 누구 출력인지 먼저 봄.
- 방식 (b) 정책 파라미터 + 미지원 글일 때만 재기동을 고름: (a) 자동 폴백은 학습 갈래 측정에서 조용히 결정성을 낮추고 같은 derivation_key 로 섞임.
- **`python -m pmodel_eval toolspec --write` 는 [parameters] 만이 아니라 errors.py·meaning.py 를 tool.toml 에서 다시 씀**(따옴표 꼴까지 바뀜, 새로 넣은 오류 사라짐). 순서: --write → errors.py·meaning.py git checkout → tool.toml·errors.py 둘 다 손으로 → --check.
- 워크트리 시험 py.sh 에 `-n`(xdist) 없음 — 전체 eval 시험은 단일 프로세스로.
- 새 기본값 칸은 params_for_identity 에서 pop, determinism·bundle 새 칸은 기본 정책이면 안 씀 → 기본·명시 required content_id 같음 시험.
- **eval 소스를 고치면 [compat] commands 밖 명령의 끝난 run 이 낡음** — 이번엔 TB1 뒤 끝난 eval_trainblock(첫 status 전후 대조에서 잡음). 골든 = 기준 트리에 새 tb_support 를 복사해 tb_chain 으로 잼 → commands 에 trainblock 추가. **How to apply:** eval 소스 회차마다 status 전후를 꼭 돌려 「끝남→낡음」 명령을 찾음(새로 끝난 명령이 생겼을 수 있음).
- respgen 사본 대조 시험(_env_block = 「#: 엔진 실행 설정」~worker_env return)이 그 사이에 새 상수를 넣으면 깨짐 — 새 칸은 덩어리 밖에.
[[project-vllm-worker-ckpt-view]] [[project-eval-gen-v1v2]]
