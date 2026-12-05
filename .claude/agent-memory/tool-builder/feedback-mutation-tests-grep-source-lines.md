---
name: mutation-tests-grep-source-lines
description: 학습 고리·엔진 줄을 정리하기 전에 시험 파일이 그 줄 글자를 바꿔 끼우는지(s.replace(old…)) grep — 정리로 줄이 사라지면 음성 대조가 빗나감
metadata:
  type: feedback
---
엔진 코드 줄을 함수로 옮기거나 바꾸기 전에 `grep -rn "<그 줄 일부>" tools/<도구>/tests` 로 시험이 그 글자를 치환하는 음성 대조인지 본다. 있으면 같은 글자의 줄을 새 자리(같은 효과가 나는 곳)에 남긴다.

**Why:** C-fp(2026-12-05) 에서 cpt fsdp 학습 고리의 `mine = tokens[s - 1, rank * local : (rank + 1) * local]` 를 자료 선택기로 옮겼더니 `test_cpt_fsdp::test_negative_control_wrong_split_is_caught`(그 글자를 바꿔 끼워 손실 곡선이 달라지는지 봄)가 `assert old in s` 에서 깨짐 — 빠른 묶음에선 안 보이고 느린 전체에서만 드러남(30 분 뒤).

**How to apply:** 학습 경로 리팩터는 느린 시험을 돌리기 전에 grep 한 번. [[baseline-from-archive]] [[negative-control]]
