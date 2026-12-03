---
name: project-cpt-full-resume-noise
description: cpt 전체 파라미터 점검 ④ 실패(D2-0975) 진단 — 3 회(⑥ 비교 run)가 같은 상태의 공짜 잡음 기준, 실패 시 detail 이 안 남음, DCP .metadata 는 train-hf 파이썬으로 열기
metadata:
  type: project
---

2026-12-03 cpt 점검 ④(전체 파라미터, 8장, tolerance) 상대 0.596% > 2e-3 실패 진단(코드 무변경, 보고만).

- 점검 엔진 세 run 이 모두 stdout 에 첫·끝 걸음 손실을 찍는다: 1 회(끊지 않음) 걸음 6 = 1.2865, 2 회(재개·결정 끔) 걸음 4 = 1.4745·6 = 1.2942, 3 회(⑥ 비교·같은 상태·결정 켬) 걸음 4 = 1.4745·6 = 1.3163. **같은 상태에서 출발한 2 회·3 회가 1.7% 갈림** → 역전파 수치 잡음이 ④ 차보다 큼. 3 회는 「같은 상태의 잡음 기준」으로 쓸 수 있다.
- 실패하면 measures/report 를 쓰지 않아 detail(걸음별 손실·①·⑧)이 사라진다 — progress.json 의 trace(걸음 1…k)와 stdout 첫·끝 줄만 남음. 재개 첫 걸음(k+1) 의 1 회 손실이 없어서 복원 정확성을 확정 못 함.
- 상태 .metadata(DCP)는 `envs/train-hf/bin/python -I` 로 pickle 을 열어 dtype·크기 대조 가능(GPU 불필요): 전체 학습은 모델 fp32 667 열쇠(묶인 lm_head 중복 저장 4GB) + Adam m·v fp32 + step.
- 이른 웜업(걸음 1–6, 모든 걸음 기울기 노름 38–678 이 클립 1.0 에 걸림)은 Adam 이 좌표마다 ±lr 로 미는 구간이라 잡음 증폭이 크다. LoRA 의 2e-3 은 여기서 성립 안 함.

**How to apply:** cpt ④ 를 고치는 회차(sft §42.24 두 겹을 옮기는 cpt.md §15.40 ③ 약속)에선 (1) 실패해도 detail 을 부분 산출 logs 에 남기고 (2) 재개 첫 걸음 비교를 판정 겹으로, (3) 3 회의 잡음을 보고 칸으로 둘 것을 먼저 제안. [[negative-control]] [[suspect-your-own-metric]]

**구현(같은 날, 커밋 0abdc6f):** `_resume_check` 를 sft 두 겹 몸으로 바꾸고 `same_state_noise`·`run_restarted_at_step`·`logs/preflight_failed.json` 을 더함(계약 판 4 안 정정, compatible_from 1).
- 음성 대조 검출력: CPU 두 순위 c4 픽스처(점검 lr 3e-3)에서 `skip_optim_resume` 효과가 손실 1.4e-3 뿐 — 1e-2 는 물론 옛 2e-3 도 못 잡음(기울기 노름은 20–69% 갈림). lr 3e-2 로 키워야 잡힘. 여러 순위 tolerance ④ 음성 대조는 전에도 검출력이 없었다.
- 점검이 ④ 에서 실패한 뒤 **같은 열쇠로 다시 돌리면** 1 회가 부분 산출의 상태 k 에서 이어 와 ④ 가 같은 상태 두 재개를 대조함(결함을 가림) — 코드 바뀌면 소스 지문으로 열쇠가 갈려 새로 돎. 계약 질문으로 보고.
- 격리 worktree 시험: `uv run --offline` 실패 → 본 저장소 `.venv/bin/python -m pytest` + worktree src 들을 PYTHONPATH, slow 는 `PMODEL_TRAIN_HF_PYTHON=/home/police-model/envs/train-hf/bin/python`. tests/ci 의 실패 6건(라이선스 머리줄·recipe.yaml 크기·ruff)은 남의 파일 — 기준선 확인.
