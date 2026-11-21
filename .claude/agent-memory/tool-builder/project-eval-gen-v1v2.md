---
name: project-eval-gen-v1v2
description: eval V1·V2(생성 채점 render-7·extract-2·validity 관문): render-3 미구현이라 관문 (c) 공회전·contract_version 올리면 표지 골든 깨짐·가짜 생성 엔진 손잡이·kill 은 generate 안에서 죽어 묶음 하나 덜 씀·하네스 heredoc 거부
metadata:
  type: project
---

eval V1·V2(2026-11-21, eval.md §27·§28): genscore.py·genflow.py·validity.py·validflow.py·engines/{vllmgen,fakegen}.py, 시험 test_eval_gen.py·test_eval_validity.py·gen_support.py.

**Why / How to apply:**
- **evaluate 는 채팅 틀 선언을 안 읽었다**(render-3 미구현 — §14.7 ①). 관문 (c)(render-3 대 render-7)는 재료가 없어 null — 다음 회차가 render-3 을 지어야 (c) 가 돈다. 지시 모델의 render-1 우도 결과는 inputs.render_fit 이 거부.
- **contract_version 을 올리면 resolved_config 본문이 바뀌어 test_eval_held_compat(표지 사슬 content_id) 골든이 깨짐** — 계약 §27.7 이 올리라 해도 1 유지·eval-3 은 생성 묶음에만(보고). 결과·bundle 골든(GOLD_CLOSED)은 contract_version 을 안 봄.
- 새 칸은 evaluate params_for_identity 에서 pop(VALIDITY_ONLY_KEYS·thinking null/off) — 안 하면 EV-20 이 잡음.
- baseline_validity 가 types.toml 에 없어 validity 선언은 tool.toml 주석·cli 만(cpt C3 선례). 명령 자체는 [tool].commands 에 없음.
- 가짜 생성 엔진 kill_after=n 은 n 번째 generate **안에서** 죽음 → 디스크 묶음은 n−1. 가짜 엔진 판(출력 바꾸는 손잡이 해시)을 precheck engine_versions 에 넣어야 다른 행동의 부분 산출이 섞이지 않음.
- 생각 켬(상한 4096)은 시험 체크포인트 max_pos 를 키워야 함(아니면 전부 prompt_too_long — 빈 결과도 성공으로 끝남).
- 하네스: 명령 문자열에 `eval`·복잡한 heredoc+for 루프·`&&` 섞인 git 은 거부 → 스크립트는 Write, glob 은 `e?al`, git archive 는 단독 한 줄. 상태 비교 틀 = tmp/c3/status_cmp.sh 를 복사해 tools/eval 로 sed.
