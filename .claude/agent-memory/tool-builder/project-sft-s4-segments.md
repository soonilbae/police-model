---
name: project-sft-s4-segments
description: sft S4(train-part 조각 사슬·정식 판정·조기 신호·파일럿): 대조 열쇠 문안 그대로면 사슬 불가·파이썬 전역 난수와 progress.json 걸음 시간이 상태 산출 바이트를 깸·0.50−0.48 경계·공식 지시 출발 probe 필수가 옛 시험을 깸
metadata:
  type: project
---

sft 구현 회차 S4(2026-11-22, docs/tools/sft.md §29).

**알아낸 것:**
- 계약 「params_digest = 실행 열쇠 파라미터 전부(cache_ignore 만 뺌)」를 글자 그대로 두면 둘째 조각부터 `resume` 을 받아 열쇠가 늘 달라 `edges.resume_same` 이 성립 불가 → 제어·이음 입력(params.CONTROL_PARAMS)을 대조 열쇠에서 빼고 계약 질문으로. 실행 열쇠(derivation)에는 그대로 듦.
- 조각 안 끊고 재개 시험이 잡은 것: 가중치·옵티마이저는 같은데 `rng_rank0.pt` 의 **파이썬 전역 난수**(시드 없음 — 프로세스마다 다름)와 progress.json 의 `step_seconds` 가 달라 train_state 산출 바이트가 갈림 → 엔진에 `random.seed(seed)` · 산출 사본 progress.json 의 걸음 시간 비움. cpt stable 에도 같은 결함(보고만).
- 「넘을 때만」 경계: 0.50 − 0.48 = 0.020000000000000018 → 하락 2.0 정확히가 경보로 읽힘 → `segment.over`(여유 1e-9 %p).
- 공식 지시 출발 train 에 probe 필수(`probe_required`)가 S1 `test_instruct_start_no_chat_source` 를 깸 → 망각 문항을 만들어 묶도록 시험 갱신. 새 필수 조건은 grep INSTRUCT_DECL 로 옛 시험 먼저.
- 조각 이음은 공용 Checkpointer 그대로(save_last + init_state, trace 줄 이어 받음) — 사슬 final = 끊지 않은 학습(전체·LoRA 바이트).
- 조기 신호 지점 결과는 부분 산출 폴더 `probe_points/` 에 재개 상태 저장보다 먼저(cpt C5 교훈), 기준 = probe ref_logprobs(조각 2 부터 init 없음).
- spine `parents_for` 는 없는 필수 parent 에서 멈춤 → init 을 선택 입력으로 바꾸면 parents `optional = true` 도 함께.
- 시험 장면마다 입력 뿌리를 copytree(같은 열쇠 캐시·같은 이름 산출이 장면 사이에 끼지 않게 — 한 번 섞여 `_art` 가 둘을 찾음). 산출 이름은 `[a-z0-9-]` 만(튜플 글자 거부).
- 하네스: `until … pgrep -f "<이름>"` 대기는 자기 명령 줄에 걸려 끝나지 않음(이미 기록된 함정 — 다시 밟음) → 결과 파일 존재만으로 기다리거나 background 알림을 기다림. 다른 세션의 같은 꼴 대기 프로세스가 남아 있을 수 있음 — 경로로 내 것만 골라 죽임.

**How to apply:** S5 배선은 C 단계를 조각 사슬로만 묶는지 레시피 시험에(이음 없는 지시 출발 train 은 정식 판정 없이 끝까지 돎 — §29.4 3). [[project-sft-s3-lora]] [[project-cpt-c5-alarms]] [[project-cpt-c3-resume]]
