---
name: project-mix-ov2-ov2rule
description: mix 판 13 MX-ov2(2026-12-03): 명령별 본문 판 CONTRACT_OF · 사후 거름 잔여가 계획보다 넓던 잠재 결함 · 옛 판 코드로 같은 입력을 돌리는 대조 시험 짜임 · 하네스 거부 요령
metadata:
  type: project
---

- **명령마다 본문 판을 다르게**: `ovmix.CONTRACT_OF = {sft-pick: RULES_V12(12), sft-overlay: 13}` — body·derivation_key·manifest 세 자리 모두. 판을 올리는 회차마다 「안 바뀐 명령」 고정 상수를 하나씩 더하는 짜임(RULES_V11·FROZEN 과 같음).
- **사후 검사가 계획보다 넓으면 실데이터에서만 터짐**: 판 12 의 `mix.sft_filters_residual` 이 생산자 미적용(원 응답 그대로) 덧씌움 기록까지 sq-1 로 봐서, 원 응답에 한자 있는 kept_original 기록이면 postcheck_failed. 합성 fixture 에 그런 기록이 없어 숨음. 계획과 사후 검사의 「대상」 조건을 한 줄씩 대 볼 것.
- **옛 판 대조 시험**: `git archive <rev> tools/mix/src tools/mix/tool.toml` → run_cmd(env={"PYTHONPATH": 옛 src}) 로 같은 입력을 돌려 차이가 「규칙 하나 = 한 줄」뿐임을 단언. 음성 대조로도 쓰임.
- sft 혼합 fixture 는 표집이라 human_extra 기록이 빠질 수 있음 — 넉넉히(16) 넣고 고른 것만 씀, base 가 커지면 되새김 재료 부족(replay_share 를 낮춤).
- 진짜 루트의 판 12 pick(fc296284adb4)은 판 13 코드 사후 검사 통과·resolved_config 본문 같음(읽기만, 12.9초·170MB).
- 하네스: 파일 쓰는 긴 heredoc·`$D` 변수 든 파이프는 거부 → Write 도구·스크립트 파일 인자로. pytest 는 scratchpad/runt.sh(인자: 루트, 로그, 시험) — `--basetemp` 를 scratchpad 로 줘야 산출이 남음(/tmp/pytest-of-root 는 다른 세션이 지움).

[[project-mix-ov-pick-overlay]] [[baseline-from-archive]] [[negative-control]]
