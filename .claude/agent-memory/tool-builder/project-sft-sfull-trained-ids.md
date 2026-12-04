---
name: project-sft-sfull-trained-ids
description: sft S-full(2026-12-04) split·trained-ids·compare-ids·weight_decay·검증 손실 — 소비 역할 trace 가 GE145 로 parents 불가 · train_state sig 는 compat 불가 · merge-rt-1 (나) 보류 분석 · postcheck 보류 재발행은 재개 간격 걸음부터
metadata:
  type: project
---

sft 회차 S-full(sft.md §42.30·§42.31 판 1.3·§42.32 · 구현 기록 §42.33). 격리 worktree work/sfull/wt 에서 구현(본 트리에 GPU run it_srw 가 PYTHONPATH=tools/sft/src 로 돌고 있어 — 끝 단계에서 preflight.py 를 늦게 import 함).

**알아낸 것:**
- 소비 역할 이름이 다른 명령의 산출 역할과 같으면(`trace`) spine 이 parent `from` 을 산출 역할로 읽어 recipe_invalid(「다른 명령의 역할을 parent 로」 — GE145). → trained-ids 의 parents 에서 trace 를 빼고 제어 입력으로(실행 식별은 ids.json run.trace_content_id). 새 역할은 `pmodel status` 로 먼저 확인.
- spine 은 역할당 타입 하나(같은 역할 두 [[consumes]] 금지) — 「checkpoint 는 checkpoint_native 또는 lora_adapter」 같은 계약 문안은 선언 불가 → 보고.
- train-part 의 train_state `state/progress.json` 에는 sig(실행 열쇠 — 소스 지문 포함)가 있어 소스를 고치면 반드시 바이트가 달라짐 → [compat] 에 정직하게 넣을 수 없음. train-adapter·export-adapter 는 넣음(골든 같음).
- 산출 이름은 [a-z0-9-] 만(밑줄 불가) · ArtRef content_id 는 16진 64자 — 시험 고정물에서 두 번 걸림.
- `math.ceil(0.07*100)` = 8 — 계약의 ⌈몫 × N⌉ 은 Fraction(repr(share)) 로 셈.
- merge-rt-1 (나) it_srw 보류(28/32 vs 30/32): loss_rel 1.9e-4 · 첫 토큰 31/32 · (다) 전부 통과 · 잃은 턴 끝 2 = 길이 상한(256) 2 → 4. 끝난 파일럿 10개는 cap 0~2·차 0. 응답이 긴 31B 교사 자료일수록 mcp 가 낮고 cap 근처 줄이 많음 — 병합 결함이 아니라 반올림 뒤 탐욕 분기가 길이 상한을 넘긴 꼴.
- postcheck 보류 뒤 재발행은 「처음부터」가 아니라 마지막 재개 간격 걸음(500 배수 — 1000)부터: Checkpointer 는 train 의 마지막 걸음 상태를 안 씀(save_last = train-part 만) · 재발행 시작에서 partial 의 final_model/final_adapter 를 지움. 8장 tolerance 라 재학습 가중치는 비트가 달라 재발행 = 잡음 다시 뽑기.

[[project-sft-t3s-adapter]] [[feedback-bf16-batch-shape-noise]] [[feedback-report-dont-fix-contracts]]
