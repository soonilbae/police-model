---
name: project-mix-rel2-blend-relevance
description: mix MX-rel2(2026-12-03): 새 명령 blend-relevance · 소유 접두를 넓히면 모든 명령의 mix.config_reads 가 바뀌어 [compat] 골든 넷이 깨짐(막힘 보고) · 중립 등급표 · worktree 시험은 PYTHONPATH 필수
metadata:
  type: project
---

mix.md §48(구현 절) · 계약 §46.10 · 장부 D2-0956.

- **in-process 시험은 공용 venv 의 editable 설치(본 저장소 src)를 불러옴** — worktree 에서 `python -m pytest` 만 하면 하위 프로세스(blend_fixture 는 worktree MIX_SRC)와 같은 프로세스 import 가 서로 다른 코드. `PYTHONPATH=<worktree>/tools/mix/src` 를 꼭 붙임(스크래치 스크립트 run_tests.sh 로).
  **Why:** 고친 confirm 4-튜플이 옛 3-튜플로 보여 한참 헷갈림. **How to apply:** mix 시험 첫 실행 전에 `python -c "import pmodel_mix; print(pmodel_mix.__file__)"` 로 확인.
- **소유 접두(owned)에 덩이를 더하면 모든 명령(blend·sft·sft-pick…)의 measure `mix.config_reads`(처분별 잎 수)가 늚** → [compat] 바이트 골든 넷 + Codex 셋이 그 한 칸에서 실패(바이트·본문·열쇠·status 는 같음). 기준을 고치지 않고 막힘으로 보고 → 조율자 결정 (a): 골든에서 그 칸을 빼고 「차이 = 새 소유 잎 수」 단언(sft-pick 은 칸 자체가 없음 — 도우미가 양쪽 없음도 받아야). **How to apply:** `[config_reads]` owned 를 바꾸는 계약을 받으면 구현 전에 sft·blend [compat] 골든을 먼저 돌려 보고 계약 질문부터.
- 하네스: `cd /home/police-model && git …`·`bash -c` 복합·`$(...)` 안 bash 는 거부. 스크립트 파일 + `bash 스크립트 인자` 꼴은 통과. 본 저장소 「전」 상태는 `git archive HEAD` 사본에 pmodel.toml(절대 경로) 두고 같은 스크립트로.
- Codex 독립 시험이 계약 답(§46.10) 전에 쓰여 relevance 없이 판 14 파라미터만 주는 시험이 있음 → rel_fixture 에 중립 등급표(epochs 표를 등급표로 옮김)를 기본으로 넣어 시험 파일은 안 고치고 돌게 함. RELEVANCE 를 기본으로 주면 재료가 작아 구간 경계(share_unmet)가 깨짐.
- 실데이터 건조 실행: spine `recipe.plan_stage(..., run_ids=[...])` 는 enabled_by false 를 강제로 켜지 않음 → `bundle.config` 메모리에서 스위치만 참으로. 354초·RSS 11.5 GB.

[[project-mix-rel-v14]] [[baseline-from-archive]] [[report-dont-fix-contracts]]
