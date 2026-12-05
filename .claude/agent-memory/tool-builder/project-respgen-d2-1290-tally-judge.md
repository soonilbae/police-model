---
name: project-respgen-d2-1290-tally-judge
description: respgen D2-1290 작은 회차(감사 QF1·QF6·QF13) — insp-tally 승격 불가 축·판정자 지시서 판(judge_instructions)·[compat] ⑬ · 시험 실패 1건은 다른 회차 레시피 탓
metadata:
  type: project
---

2026-12-05 respgen 감사 조치 회차(장부 D2-1290)에서 알게 된 것.

- **판정 모델 이름은 이미 반입에 있었다**(`judge{model, role, sandbox}` 파라미터 기본 gpt-6.2-astra) — 빠진 것은 지시서 판뿐. 판정자 지시서 = `.claude/agents/inspector.md` 본문(codex_role.sh 가 역할 지침으로 붙임) · 세션 지시서는 시트 산출(sessions_sha256)에 이미 고정.
- 새 칸은 InspJudge 안이 아니라 **최상위 선택 파라미터 `judge_instructions{path, sha256}` + `INSP3_PARAMS` 를 NULL_DROP_PARAMS 에** — 중첩 모델에 칸을 더하면 model_dump 에 null 이 들어가 판 1·2 반입 바이트가 바뀜.
- 음성 대조(골든): 사본에서 INSP3 null 빼기를 끊으면 --insp(CPT·SFT)·--v2(CPT) inspection 만 갈림 — **--v2 골든 SFT 에는 inspection 열이 없다**.
- `toolspec --write --sync-copies` 를 한 번에 돌리면 끝 비교가 이미 import 된 옛 MEASURES_MEANING 과 대조해 「다름」을 냄 → `--check` 를 따로 다시 돌리면 0.
- 전체 시험 446 통과·1 실패(test_engine_context_contract::test_local_teacher_wiring — 다른 회차 미커밋 레시피 qgen_cpt_qty engine_max_model_len 배선 탓, HEAD 사본 기준선 439 통과·2 건너뜀은 실패 0).
- `pmodel status --json` 38초 · respgen 단계 낡음 0 · 전체 낡음 45 단계/49 run(다른 도구 — 이전부터).

[[project-respgen-qv3-filter]] [[feedback-baseline-from-archive]] [[feedback-negative-control]]
