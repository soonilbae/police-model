---
name: feedback-rl-and-full-sft-existing-infra
description: 전체 SFT·GRPO(rl) 설계 때 먼저 볼 기존 자리 — sft train 은 이미 full 경로, RL 타입·검증기·mix rl·rl.yaml 이 이미 있고 객관식 RL 은 우연 0.25 규칙과 충돌, extract-2 는 eval 안에만, trl·peft 없음, sft trace 에 검증 손실 없음
metadata:
  type: feedback
---
2026-12-04 D2-0996 ①④ 회차(sft.md §42.31 · docs/design/rl.md · docs/tools/rl.md · Q2-261~265)에서 확인한 것.

1. **「새 명령」 지시라도 기존 명령부터 grep**: sft `train`/`train-keep` 은 `training_method: full`(D2-0127 ② 기본, FSDP2)을 이미 가짐 → 전체 SFT 는 새 run + 새 파라미터만. 장부 문구가 명령 이름(`train-full`)을 적어도 역할이 안 늘면 새 명령은 compat·시험 중복 — 단계 이름으로 남기고 일탈을 보고.
2. **RL 자리는 이미 넓게 깔려 있음**: types `rl_tasks`·`verifier`(trainset 생산) · `packages/pmodel-verify`(mcq-1 은 「보상에 안 씀」) · mix `rl` 명령(M3 — `inputs.rl_chance` 로 우연 정답률 문턱 집행) · `config/rl.yaml`(phases dpo→rlvr · rlvr_rewards · control_arms 다섯 · stop_on_hidden_drop · report_thinking) · 계획 P10(0/G·G/G 학습 제외 · 엔진 TRL) · 아키텍처 rl 행(rollouts 자리표시). **4지 객관식은 우연 정답률 0.25 = 「0.25 이상 RL 제외」(D2-0501 ① · trainset §6.3)에 걸림** → 새 RL 설계가 기출 객관식이면 Q2(Q2-263).
3. **eval `extract-2` 는 `tools/eval/src/pmodel_eval/genscore.py` 에만**(read_marks·extract_fallback) · pmodel-verify `answer_line.strip_thinking` 은 `<think>` 만 — Gemma 생각 칸은 토큰 id 로 가름(respgen `engines/vllm.py` `split_channel` · eval §47 `think-split-1`). 「같은 코드」 요구 = pmodel-verify 새 검증기로 옮기고 eval 은 다음 판까지 차분 대조 시험(eval src 를 지금 고치면 전 산출 열쇠).
4. **이미지 잠금에 trl·peft 없음** ㉠; `infer-vllm`·`train-hf` 가 torch 2.13.0·transformers 5.19.0 같은 판 → vLLM+학습 한 이미지는 합집합으로 오프라인 가능. vLLM LoRA 로 우리 어댑터 꼴을 Gemma 위에 채점한 실적(adapter-check) = 걸음마다 어댑터 바꿔 끼우기 근거.
5. **조사 문서의 「지금 있음」 주장도 확인**: 「검증 손실은 sft trace 에 있음」(조사 §2.3)은 틀림 — trace 는 학습 손실뿐. 새 칸은 새 measure 이름 대신 기존 measure 하위 칸(값 없으면 칸 없음)으로.

**How to apply:** 학습 단계(전체 SFT·RL·DPO)를 새로 계약할 때 1~5 를 먼저 grep. 관련 [[feedback-unmerged-adapter-contract]] [[feedback-v2-rl-sft-contract-traps]] [[feedback-think-on-teacher-and-leaf-homes]] [[feedback-precondition-and-decision-deviation]]
