---
name: project-sft-v7-impl-a
description: sft 판 7(계약 판 2) SFT-impl-A — Gemma 틀 표·R′·BOS·㉳ 넓힘·label-tap·merge-rt·evcond: 다턴 접두 가림·Qwen 틀은 tokenizer_config 칸·탐욕 생성 묶음화·도는 시험 중 소스 수정 금지
metadata:
  type: project
---

sft 판 7 구현 회차 A(2026-11-30, docs/tools/sft.md §42 · 기록 §42.21).

**알아낸 것:**
- 왕복 (다) 「손실 밖 접두」를 「접두 안 가림 0」으로 짜면 다턴 기록이 전부 실패 — 앞 턴 응답은 생성 프롬프트 안에서 학습된다. 조건 = 학습 id 가 프롬프트 id 로 시작 + 접두 끝 토큰이 손실 밖.
- Qwen fixture 의 채팅 틀은 `tokenizer_config.json` 칸(Gemma 는 `chat_template.jinja`) — 「틀 지움」 음성 대조는 두 자리 모두 지워야 잡힘.
- 왕복 탐욕 생성을 한 줄씩 돌리면 CPU 작은 모델에서 run 당 +50~110초(Python 걸음 부담). 8줄 왼쪽 채움 묶음(가림·위치 = 가림 누적 − 1·logits_to_keep 1)으로 — 작은 Gemma(창 4)에서 묶음 = 한 줄 = 캐시 없는 참조 일치 확인.
- 계약 정정이 회차 중 옴(D2-0837 evcond 칸 없음 정규화) → `git merge master` 후 반영. 조율자 메시지는 도는 시험보다 먼저.
- 시험 하네스 함정: 백그라운드 pytest 를 감싼 bash 만 pkill 하면 pytest 자식이 같은 로그에 계속 써서 다음 실행과 섞임 → 부모 pid 를 /proc/<pid>/cwd 로 확인해 죽임. 기준선은 `git archive HEAD` 를 work/ 아래 풀어 그 사본 경로로 돌림. **백그라운드 시험이 도는 동안 소스를 고치지 않는다**(하위 프로세스가 고친 중간 코드를 읽음).
- train-hf 에는 pytest 가 없음 — pytest 는 뿌리 .venv, 하위 학습은 `PMODEL_TRAIN_HF_PYTHON`. 격리 사본의 낡음은 사본 뿌리에 pmodel.toml(본 저장소 절대 경로·env_file 없음) 두고 `python -m pmodel_core.cli status`.
- 기존 cpt 골든 둘(test_cpt_c1 legacy · test_cpt_c2 v3)은 기준 사본에서도 실패(환경) — 내 변경과 무관.

**How to apply:** 회차 B·test-engineer 가 G-1~G-15 를 쓸 때 이 꼴(v7_probe.py)을 재료로. [[project-sft-s4-segments]] [[feedback-negative-control]] [[project-egfix-pool2-compat]]
