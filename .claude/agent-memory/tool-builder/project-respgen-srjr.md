---
name: project-respgen-srjr
description: respgen R-srjr(selfrw mode rejection_rewrite — 두 차 생성) — 가짜 엔진 first: 손잡이, 보고 칸 음성 대조는 종료 검사가 먼저 잡음, 열쇠·status 전후 스크립트, 2차 호출 어림 이중 셈 주의
metadata:
  type: project
---
2026-12-04 respgen §32(계약)·§33(구현 기록). 한 기록이 1차(사용자 턴 그대로)·2차(srw-prompt-2)를 모두 지나는 모드.

- **가짜 엔진 손잡이는 기록 id 로 걸려 두 차 모두에 적용됨** → 「1차 오답·2차 정답」을 만들려고 `first:<손잡이>`(2차 프롬프트의 [정답]·[참고 답] 칸이 없을 때만) 를 더함. FAKE_VERSION 그대로. **How to apply:** 한 run 안에서 같은 기록을 여러 번 생성하는 모드를 만들면 손잡이가 어느 차에 걸리는지부터 정하라.
- **보고에 칸을 넣는 음성 대조는 종료 검사(report.shape)가 먼저 멈춤** — 골든이 잡는 것까지 보이려면 사본에서 검사 칸 목록도 같이 넓혀야 함. 둘 다 시험으로 남김(test_srjr).
- **run_selfrw 끝 commit 을 `_srw_commit` 으로 빼도 골든 스물둘 같음** — 큰 함수에 모드 갈래를 끼우기보다 새 모드는 별 함수(srjr_work·srjr_finish) + 꼬리 공유가 안전.
- **열쇠 전후**: `scratchpad/dump_keys.py`(plan_stage 를 run 하나씩 — 단계 통째면 막힌 run 하나로 전부 오류) · **status 전후**: 그림자 출력 루트(_index·_registry·_runs 사본) + 뿌리마다 pmodel.toml·config.local.yaml(작업 사본에는 잠깐 두고 지움 — 둘 다 gitignore). mix_sft_overlay_it5 의 srw_rp10·rej_rp10 「낡음: 코드 판 변경」은 HEAD 에서도 있음(이 회차 밖).
- **조율자 브리프의 「6,327 + 서술형 3,156」은 이중 셈** — 6,327 = 1차 탈락 답 줄 3,171 + 자유 글 3,156(㉠ pick5_rej31b measure). 남의 수치는 measure 로 다시 잼.
- 기존 실패 test_local_teacher_wiring(32768 단언)은 config 잎이 조율자 회차에서 10240 으로 내려간 탓 — 이유 주석과 함께 고침.
[[project-respgen-srj-rejection]] [[project-respgen-tch-eval-srv]] [[feedback-negative-control]]
