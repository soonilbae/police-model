---
name: project-mix-ov-pick-overlay
description: mix 판 12 MX-ov(sft-pick·sft-overlay, 2026-12-03): 안 바뀐 명령은 본문 판 11 고정(RULES_V11)·consumes 새 타입은 spine 은 통과해도 계약 시험이 막음·실데이터 pick 대조법·status 전체는 30분 넘음
metadata:
  type: project
---

- **판을 올려도 안 바뀐 명령의 resolved_config 는 그대로여야 [compat] 바이트 골든이 성립** → `RULES_V11_CONTRACT_VERSION = 11` 을 sft·blend·rl 이 적게 함(cpt·count 의 FROZEN 과 같은 짜임). 옛 자기 시험 test_mix_rw 가 「본문 판 = tool.toml 판」을 단언하고 있어 고침 · test_census 의 measure 이름 합집합에도 새 명령 집합을 더해야 함 · checks.CPT_MEASURES 가 「전체 − 다른 명령」이라 새 measure 를 빼는 집합을 꼭 더할 것.
- **consumes 에 types.toml 에 없는 타입**: spine load_tool(strict)은 통과하지만 pmodel-testing test_tool_toml_shape[mix] 가 실패 → types 블록(respgen R-srw) 커밋과 함께 병합. 검증 = worktree 전체 rsync 사본에 types 블록 덧붙여 계약 시험.
- **실데이터 pick 대조(글 안 봄)**: sft 파일럿은 고른 id 목록을 안 남김 → `output/_partial/sft-tok/<sig>/index.json`(쓴 기록 id) ⊆ picked, 차 = too_long, 그 집합으로 `epoch_order`→`order_sha` 가 trace `data_order.json` 의 epoch_order_sha256 과 같으면 동일 증명.
- 그림자 출력 루트: 도구 폴더는 심볼릭 링크, mix 만 실폴더(이름마다 링크), `_registry` 복사 — 진짜 루트에 안 씀. 승인 sft 혼합 재생성은 41분+.
- `pmodel status --json`(전 단계)은 30분 넘어 timeout → `--stage` 로 해당 도구 단계만 전후 대조.
- 하네스: 긴 heredoc 파이썬·변수 든 sed 루프는 거부 → scratchpad 스크립트 파일로.

[[feedback-new-type-needs-types-block]] [[baseline-from-archive]] [[project-mix-sq1-sft-filters]]
