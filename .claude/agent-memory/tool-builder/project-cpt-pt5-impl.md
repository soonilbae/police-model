---
name: project-cpt-pt5-impl
description: cpt·sft PT5-impl(2026-11-28, D2-0776) 점검 ⑤b 두 겹 — 실가중치 (ⅰ) 비트 일치 4,096/4,096 · (ⅱ) 0.972/0.982, c5 일곱 실패 원인 = iterdir 순서, measure 에 시간 칸 금지
metadata:
  type: project
---

공용 엔진 tr-8 로 점검 ⑤b 를 (ⅰ) eval 동형 채점(init 을 fp32 로 따로 올림 — `probescore.score_eval_form`) · (ⅱ) 학습 경로(머리 fp32 — `score(head_fp32)`)로 나눔.

- **실측 ㉠**(GPU 0·1, probe 59989851502f 묶음 0·23): (ⅰ) 4,096 줄 모두 비트 같음 · 순위당 978초/2,048줄 · 47.6GB. (ⅱ) LoRA r256·FSDP2 bf16 + 머리 fp32: 일치 0.9720/0.9820 · 간격 ≥1 nat 뒤집힘 0/0 · 평균 차 −0.12%p · 135초. 진단 D(0.9747/0.9810)와 맞음.
- **c5 일곱 실패(D2-0773) 원인**: 시험이 `next(name_dir.iterdir())` 로 완성본을 집었는데 새 서버는 `_versions.jsonl` 이 먼저 나옴 → `cpt_fx.art_dir`. 워크트리에선 `PMODEL_TRAIN_HF_PYTHON=/home/police-model/envs/train-hf/bin/python` 을 줘야 HF 시험이 건너뛰지 않음(envs 가 워크트리에 없음).
- **measure 에 시간 칸을 넣으면** 「경보 인정 run = 경보 끈 run」 measure 같음 시험이 깨짐 → 시간은 logs/watch.json.
- 바이트 골든 둘(c1 legacy · c2 v3)은 HEAD 에서도 실패(환경) — 이 회차와 무관.
- **Why:** 같은 자료형이어야 완전 일치가 증명됨(§15.38). **How to apply:** 다음 ⑤b·probe 회차는 이 두 겹 구조 위에서; 전체 49,293 줄 (ⅰ) 은 `cpt_preflight_gemma_lora --run base` 가 잼.

관련: [[feedback-bf16-batch-shape-noise]] [[feedback-negative-control]]
