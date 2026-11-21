---
name: project-cpt-c5-alarms
description: cpt C5(망각·개발 기출 경보·⑤b): 작은 모델은 학습으로 크게 흔들려 경보가 실제로 울림 → 하락 주입 손잡이는 기준점 고정형·cache_ignore 덩이 파라미터는 run_context 에 model_dump·scratch 는 measures 전에 지워짐
metadata:
  type: project
---

cpt 구현 회차 C5(2026-11-21, docs/tools/cpt.md §15.25 — LoRA 경로 §15.24 와 번호가 겹쳐 바뀜, D2-0595).

**알아낸 것:**
- 작은 무작위 모델(ckpt import 가짜)은 lr 3e-3 CPU 학습에서 망각 문항 정확도가 크게 흔들림(기준 100% → 160 토큰 지점 70.8%, 640 에서 29%) → 경보가 **실제로** 울림. 「한 지점만 낮음」 같은 판정 시험은 손잡이 `watch_flip` 을 「지점 고른 보기 = 기준점 그대로, 정한 범위만 오답」으로 둬야 결정적. 정상 경로 시험은 after_tokens 를 크게.
- 시험 probe 의 정답을 init 이 고른 보기로(`gold = argmax(refs)`) 두면 기준 정확도 ≈ 1 → 하락 주입이 100%p 라 구간이 늘 0 을 안 덮음.
- bf16(분할 = FSDP param_dtype 전부 bf16, 한 장 = autocast)로 채점해도 독립 bf16 autocast 기준과 ⑤b 일치 1.0·차 0(가짜 모델). 실모델은 GPU 대기.
- cache_ignore 파라미터가 pydantic 객체면 `run_context.params_ignored` 가 JSON 직렬화 실패 → `p.model_dump(mode="json")` 에서 고름.
- run_train 의 `finally: rmtree(scratch)` 가 measures 계산 **전에** 돎 → measures 가 다시 읽을 파일은 부분 산출 폴더(probe_plan/)에.
- 경보 멈춤 상태가 마지막 걸음일 수 있어 `Checkpointer.restore` 조건을 `≤ last_step` 으로(학습할 걸음 없이 산출로).
- 분할 경로 판정은 순위 0 이 하고 `broadcast_object_list` 로 알림 — 모든 순위가 같이 EngineFailure. fsdp `_raise_worker_failure` 의 옮길 종류 목록에 새 오류 이름을 더해야 status 에 계약 이름이 감.
- 평가 지점에서 「내보내기·상태 저장(+kill 손잡이)」이 채점보다 먼저라, 상태를 쓴 직후 끊기면 그 지점이 영영 채점되지 않음 — C3 끊고 재개 시험이 잡음 → 재개 직후 불러온 걸음이 지점이고 결과가 없으면 그 자리에서 채점(check_restart). 새 학습 안 작업을 after_step 뒤에 붙이면 끊기는 자리부터 따져라.
- data-engineer 지적: preflight ⑤b 를 학습 뒤 판정하면 실모델 1/50 학습 낭비 → 엔진 첫 걸음 전 멈춤으로.
- 하네스: `git -C .`·복합 heredoc(`cat >> f <<EOF` + 다른 명령) 거부 → Write 로 tmp 에 쓰고 `cat a >> b` 한 줄. 시험 도는 중 src 편집 금지(source digest).

**How to apply:** C-mg·C-lora 도 경보 measure·손잡이를 건드리면 test_cpt_c5 의 손잡이 시험부터. 실모델 ⑤b·지점당 채점 시간은 첫 GPU 회차에서 잼(실규모 준비 6초·익명 418MB ㉠, 재표집 지점당 0.9초 ㉠). [[project-cpt-c4-preflight]] [[project-cpt-c3-resume]] [[project-eval-probe-efp]]
