---
name: project-sft-s3-lora
description: sft S3(LoRA 지시학습): 공용 Checkpointer 에 LoRA 칸이 없어 tr-4 로 올림(cpt 는 자기 state.py)·S1/S2 시험 두 줄이 「미구현」을 고정하고 있었음·하네스가 긴 heredoc 파이썬 편집을 거부·전체 경로 골든 대조법
metadata:
  type: project
---

sft 구현 회차 S3(2026-11-21, docs/tools/sft.md §28).

**알아낸 것:**
- 공용 `pmodel_train.state.Checkpointer`(sft 가 S1 부터 씀)에는 LoRA 칸이 없었다 — cpt C-lora 는 LoRA 재개·내보내기를 cpt 자기 `engines/state.py` 에만 넣었기 때문. 「tr-3 그대로 쓰라」는 조율자 지시로는 부족 → cpt state.py 의 LoRA 부분을 공용에 옮겨 tr-4(lora=None 이면 tr-3 동작). cpt 사본은 tr-3 그대로(뒤처짐은 시험 실패 아님).
- sft 옵티마이저 감쇠는 원래 0.0 이라 D2-0611(어댑터 감쇠 0)은 코드 변경 없이 만족.
- 기존 시험 중 「LoRA 미구현」(S1 precheck lora 사례)·「⑧ 적용 + 값 없음 → report」(S2 판정)가 미구현 상태를 고정하고 있어 뜻을 바꿔 갱신해야 했음 — 새 경로를 풀 때 grep "S3\|lora\|⑧" tests 먼저.
- 전체 경로 바이트 증명: `git archive HEAD tools/sft packages` 트리와 작업 트리에서 같은 golden.py(train + preflight, 산출 sha 출력) → diff. 구현 시작 전에 기준을 떠 둠.
- 하네스: 워크트리 파일을 고치는 `python3 - <<'EOF'` 긴 스크립트가 「too complex」 거부 → 편집 스크립트를 Write 로 tmp 에 두고 `python3 -I <경로>`. try 스크립트의 작업 폴더는 절대 경로로(run_cli 가 cwd 를 바꿔 상대 경로 params 파일을 못 찾음).
- toolspec --write 는 sync_copies 뒤 옛 모듈로 대조해 「차이 2건」을 냄 — --check 를 다시 돌리고 meaning.py 는 ruff format(끝 쉼표).

**How to apply:** S4(train-part·probe·경보)도 공용 Checkpointer 의 lora 칸·write_lora 를 그대로 씀. [[project-cpt-clora]] [[project-sft-s2-preflight]]
