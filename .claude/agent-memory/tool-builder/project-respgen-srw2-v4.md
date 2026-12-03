---
name: project-respgen-srw2-v4
description: respgen R-srw2(판 4 srw-cite-1) — selfgen [compat] 은 SELFGEN_CONTRACT_VERSION 고정+골든, 가짜 엔진 정상 문구가 새 거름에 걸림, 「위자료」 오탐, 격리 worktree 셸 제약
metadata:
  type: project
---
2026-12-03 respgen 판 3→4(docs/tools/respgen.md §24 계약 · §25 구현 절).

- **[compat] 에 명령을 더하면 그 명령도 계약 판을 고정해야** content_id 가 지켜짐: `_frame.resolved_body` 가 모듈 전역 CONTRACT_VERSION 을 본문에 적음 → selfgen 을 `run.frozen_contract(SELFGEN_CONTRACT_VERSION=3)` 로 감싸고 selfrun 의 derivation_key·manifest 도 `F.CONTRACT_VERSION`(실행 시점 값)으로. spine 낡음 판정은 tool.toml 판 + [compat] 로 하므로 이 고정은 바이트 몫. **Why:** 고정 없이 판만 올리면 selfgen 골든이 깨짐(음성 대조로 확인). **How to apply:** 판 올림 때 [compat] 명령마다 고정 상수 + 직전 HEAD git archive 골든 + 고정 푼 사본 음성 대조.
- **새 거름을 넣으면 가짜 엔진의 정상 출력부터 대 보라**: 가짜 답 줄 풀이 「참고 풀이의 사실을」이 새 꼴 label 에 걸려 모든 selfrw 가짜 산출이 원 응답 유지가 될 뻔. FAKE_VERSION 은 올리지 않음(rewrite·selfgen 골든의 engine.version 보호).
- **계약 정규식 실측**: 원 응답 9,528 에 걸어 보니 「위자료」(慰藉料)가 `(위|아래|앞)\s*의?\s*자료` 에 걸림 — 낱말 경계 없음. 「행위의 근거」도. 계약 질문으로 올림(글자대로 구현). 맨 「지문에 따르면」은 꼴 P 에 안 맞음 — 계약 시험 문안(ⓑ)과 어긋날 수 있어 보고.
- **조율자가 고른 고침도 실데이터 조각에 다시 걸어 보라**: 「앞 글자 한글 경계(b)」를 골랐지만 실제 「위자료」 셋은 모두 공백 뒤라 하나도 안 빠짐 — 합성 예(「위자료를」 줄 머리)만 보면 놓침. strict xfail 로 틈을 남기고 보고.
- 이름 충돌: selfrules 에 이미 `_CITE`(조문 정규식)가 있어 새 dict 를 같은 이름으로 두자 new_citations 가 깨짐 — 새 모듈 전역 이름은 grep 먼저.
- 격리 worktree 셸: `$S` 변수·heredoc+python·`cd …; git` 묶음이 거부됨 → 절대 경로 평문 명령 하나씩, 스크립트는 Write 로 scratchpad 에.
[[project-respgen-rsrw-selfrw-selfgen]] [[feedback-contract-literal-over-interpretation]] [[feedback-golden-includes-derivation-key]]
