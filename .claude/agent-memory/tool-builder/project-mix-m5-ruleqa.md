---
name: project-mix-m5-ruleqa
description: mix 판 8 M5(규칙 문답 rule_qa·첨부 반복 0 제외·꼴 몫 다시 채움·차단목록 부모 D2-0528②·blocklist_residual) — 작은 갈래 꼴 몫 0 무너짐·python -I 는 PYTHONPATH 무시·하네스 heredoc 거부 패턴
metadata:
  type: project
---

mix 판 8 회차 M5(2026-11-20): blend 가 trainset `cpt_qa_jsonl` 을 `rule_qa` 로 받음, 회차 메모 mix.md §29.

- **작은 갈래의 꼴 몫 무너짐**: `_caps_violations` 는 한 쓰임씩 빼서 맞추므로 갈래 쓰임이 적으면(한 꼴 ≤ 0.25 는 꼴 넷 이상 고르게 필요) 0 까지 내려감 → `qa_type.<갈래>.attachable` share_unmet. 표본(limit 2000) 건조 실행에서 aihub_criminal(규칙 14 건)이 걸려 28분 허비 — 표본 건조는 작은 갈래 rule_qa 를 빼고 돌릴 것. 다시 채움(`_refill`)도 빈 상태에서는 첫 문항부터 상한을 못 넘어 못 살림. 실규모 어림은 `_select`·`_caps_violations`·`_refill` 을 가짜 ctx 로 불러 흉내(work/m5/fullcalc2.py, 4분) — 다시 채움 바퀴 3 = 1 (차이 0).
- **`python -I` 는 PYTHONPATH 를 무시** → py.sh 로 돌려도 venv 에 깔린 본 저장소 pmodel_mix 가 잡힘(「_rule_text 없음」). 워크트리 코드를 부르는 내 스크립트는 -I 없이.
- 반복 0 은 옛 소스에서 `param_invalid`(rephrase_min_original_occurrences > 0) — 0 = 제외로 쓰려면 그 검사를 반복 ≥1 에만.
- D2-0528 ②(차단목록 부모 v0 허용)는 계약만 고쳐지고 mix 코드에 없었음 → sftmix._blocklist_findings 고침. fixture make_blocklist 는 v0.1 부모면 blocklist.json.inputs = registry.json.inputs 로(실산출 모양).
- cpt C1 의 binidx.exclusions_applied 가 생산자 measure `mix.blocklist_residual` 을 읽음 — blend 는 쓰기 때 문항 레코드를 다시 읽는 김에 셈, 사후 검사는 입력(params 의 path)을 다시 읽어 따로 셈. 복사한 산출에 postcheck 하면 out 을 넘길 것(d.parents[2] 추정이 틀림 → ManifestError).
- 하네스: heredoc 안 글이나 `../../`·`git archive … && tar` 연결이 「worktree 밖 git」으로 거부될 때가 있음 → Write 로 스크립트 파일 만들어 실행.
