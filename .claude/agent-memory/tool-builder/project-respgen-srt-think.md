---
name: project-respgen-srt-think
description: respgen R-srt(2026-12-04) selfrw 교사 생각 켬 srt-1 — qathink 를 기본값 보존으로 넓혀 재사용 · lang 기준 글 대체 · 새 골든 --selffill · 시험 도중 tool.toml 고치면 사본 시험 경합 · 전체 status 38초
metadata:
  type: project
---
R-srt(계약 §34, 구현 기록 §37) + 26판 cite_mismatch 소수정 회차에서 알게 된 것.

- **공유 모듈을 넓힐 때는 키워드 기본값 = 기존 호출자 동작**: qathink.compose/judge/annotate 에 kind·facts_keep_min·passage·lang_ref·kind_of 를 더하되 기본값이 qanswer 동작 그대로라 qanswer 시험 무변. seq_over 반환도 예전 꼴(new=None)로 맞춤. **Why:** 두 명령이 같은 규칙을 쓰는 게 계약(34.10)이고 qanswer 골든을 깨면 안 됨.
- **lang 「지금 규칙」을 글자대로 쓰면 답 줄뿐인 원 응답(pick5 다수)에서 영어 생각이 통과** — 기준 글에 글자가 없으면 사용자 턴으로 대체(설계 범위 결정, 보고함). 계약 문안의 뜻(영어 생각 → lang)과 글자가 충돌하는 자리는 fixture 의 원 응답 꼴을 먼저 보라.
- 덩이 줄 꼴: srjr 는 `{id, orig_len, rsn_orig, p1{…}, p2{…}}` — 생각 셈은 p1/p2 안에(재개 시험 단언 틀림 1회).
- §34.8 ⓐ 가 요구한 rejection_rewrite 골든이 없었음 → compat_golden `--selffill`(지역 교사 · test_srjr.KNOBS) 추가, HEAD 4dc1931 값 고정.
- **전체 시험을 배경으로 돌리는 중에 tool.toml 을 고치면 test_toolspec_copies_match 가 경합으로 실패** — 선언 고침은 시험 전에 끝내라.
- `pmodel status --json` 전체가 이번엔 38초(옛 기억 「30분」은 낡음 — [[project-respgen-rsrw-selfrw-selfgen]]). 낡음 47은 다른 도구(qagen·rephrase·mix 등) 몫이었음 — 까닭 글에 respgen 이 있는지로 가름.
- 하위 에이전트 금지 회차라 data-engineer 는 보고로 요청.
[[project-respgen-qanswer-r-qg3]] [[feedback-contract-literal-over-interpretation]] [[feedback-negative-control]]
