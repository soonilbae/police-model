---
name: project-cpt-cfp-state-fp
description: C-fp 회차(2026-12-05) — 점검 재개 대조를 상태 지문 state-fp-1 로, 공용 엔진 tr-11 · 계약이 회차 중 네 번 바뀜 · types.toml files 와 별도 state_fp.json 충돌
metadata:
  type: project
---

cpt ④·sft ⑤ 재개 대조 판정을 공용 엔진 `resumecheck.py`(한 몸) + `state.state_fingerprint`·`Checkpointer.fingerprint` 로 옮김. 엔진 판은 tr-11(계약은 「tr-10」이라 적었으나 C-delta 가 이미 씀).

**회차 중 바뀐 것(조율자·설계자 정정 순서)**: 체제 「이후 걸음 보고만」 = 처음 「전체+장 수≥2」(D2-1162) → **8장 전체 cpt 만**(D2-1166) · sft 는 언제나 판정 · 지문 증거 = report.json 안 → **별도 내용 파일 `state_fp.json` + report 참조(sha256)**(D2-1166) · 1 회는 부분 산출에서 잇지 않고 언제나 처음부터(§15.54 ⑦-1 — 그래서 점검 끊고 재개 시험은 「다시 돌리면 처음부터 → 통과」).

**함정**: types.toml `cpt_preflight`·`sft_preflight` 의 files 는 두 파일 그대로 — spine 은 files 를 강제하지 않고 도구 `preflight.shape` 만 검사함. 별도 파일을 더하며 shape 이 받게 하고 types.toml 갱신은 설계자에게 보고. 학습 명령 바이트 대조: stable train_state 의 progress.json `sig` 는 소스 지문을 품어 어떤 소스 변경에도 갈림(기존 성질) — 나머지 학습 산출 같음.

**How to apply:** 지문·재개 판정을 다시 여는 회차면 `resumecheck` 하나만 고치고 vendor sync. 계약 절이 「마감」 되면 구현 기록을 쓰기 전 그 절 끝(⑦ 같은 덧붙임)까지 다시 읽을 것. [[cpt-preflight-resume-noise-2]] [[vendor-hand-edit-needs-release]]
