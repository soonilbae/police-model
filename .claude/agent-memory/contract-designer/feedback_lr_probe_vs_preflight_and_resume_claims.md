---
name: feedback-lr-probe-vs-preflight-and-resume-claims
description: 「학습률 탐침을 출발 전 점검 안에」 지시를 받았을 때와 「강제 종료·재개 연습 없음」을 적기 전에 확인할 것 — 점검은 정점 하나·가중치 없음, 끊고 잇기 손잡이는 이미 있음
metadata:
  type: feedback
---

학습률 탐침을 cpt `preflight` 안에 넣을 수 없다 — 점검은 `cpt.training.preflight.lr_peak` 하나로 1/50 걸음만 돌고 가중치를 내지 않아 점마다 보기 우도를 못 잰다(cpt.md §15.9 첫 단락). 계약의 탐침 꼴은 `train` + `warmup_stable`(§15.10)이고 LoRA 도 받으며(§15.24 ②) 승인 점검을 그대로 쓴다(일정 칸 대조 밖) → 계약 질문 없이 **점검 뒤 새 단계 + eval 단계**로 배선(V1-fail-design 2026-11-28 `cpt_lr_probe_gemma_lora`·`ev_gemma_lora_lr`). 탐침 run 의 장비 쪽 잎(num_gpus·lora·fused_loss·doc_mask·seq_start_bos…)은 점검 run 과 같은 잎이어야 `edges.preflight_same` 을 지남 — 그래서 8장 점검이면 탐침도 8장 차례로(장 나눠 동시 불가).

**Why:** 지시서가 「점검 안에서 되는지 확인해 배선」이라 했는데, 확인하지 않고 점검 덩이를 갈래로 복제했으면 가중치 없는 측정이 되어 탐침이 무의미했을 것.

**How to apply:**
- 사람·조율자가 고른 Gemma 전용 값은 공유 키(Qwen run 이 읽음)를 바꾸지 말고 `cpt.gemma_lora.*` 같은 전용 잎으로 떼고, 공유 값 불변을 레시피 시험으로 묶는다.
- cpt `lr_param_problems` 의 빔 문구는 설정 키를 「config cpt.training.lr_peak」로 고정해 부른다 — 다른 키로 읽는 run 에선 틀린 안내(코드 회차 C5 로 보고).
- 「강제 종료·재개 연습이 없다」고 쓰기 전에 `grep kill_after_state tools/cpt` — 시험 손잡이(`PMODEL_CPT_BREAK=kill_after_state:<걸음>` SIGKILL)와 CPU 시험(LoRA 두 순위 포함)이 이미 있음. 빠진 것은 대상 장비 실물·바깥 SIGTERM·저장 도중 끊김.
- 점검 ④ 는 같은 점검 안에서 상태를 쓰고 새 프로세스 묶음(fsdp Popen)으로 다시 읽는다 — 「디스크 상태 재시작」은 이미 증명됨.
- 상태 스냅숏 사이 조율자 승인이 끼면 막힘 사유·next 가 바뀐다 — `next` 의 approve-id 로 가려냄([[feedback-status-diff-concurrent-commit]]).
