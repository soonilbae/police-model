---
name: project-respgen-srj-rejection
description: respgen R-srj(selfrw mode rejection) — 새 measure 는 새 모드에만 요구, 가짜 엔진 answer= 손잡이, [compat]·닫힌 목록 단언 시험 파일 셋, toolspec --write 와 --sync-copies 는 따로
metadata:
  type: project
---
2026-12-03 respgen 판 4 보강 R-srj(respgen.md §26·§27) + cpt graft_input_invalid(§15.47). 커밋 980bed9·725ab40(worktree).

- **새 measure 이름을 필수 목록(SRW_MEASURES)에 넣지 마라** — common_postcheck 의 artifact.measures_present 가 끝난 산출 단독 재검사에서 깨짐. 새 모드 산출에만 요구(SRJ_MEASURES), 이름은 meaning 으로 모두에 null. **Why:** cpt graft 와 같은 함정. **How to apply:** 「더하기만」 회차마다 postcheck 요구 목록을 모드별로.
- **본문에서 빠지는 파라미터는 음성 대조로 증명** — mode 빼기를 지운 사본에서 mode=rewrite 명시 run 의 content_id 가 갈림을 확인. 골든은 직전 HEAD git archive 로 두 번 재어 같음.
- **정답 없이 푸는 모드의 가짜 엔진**: 프롬프트에 정답이 없으니 손잡이 `answer=<답>[|꼴]` 로 시험이 답을 줌(FAKE_VERSION 그대로 — 손잡이 없으면 기존 출력 불변).
- **[compat]·닫힌 목록을 글자대로 단언하는 test-engineer 파일이 셋**(test_srw_sg_contract · test_hidden_evidence_contract · test_srw2_independent_contract) — 바꿀 때 grep `compat"]["commands"` 먼저, 보고에 이름 적기.
- `toolspec --write && toolspec --sync-copies` 는 첫 명령이 사본 차이로 1 을 내 둘째가 안 돎 — 따로 부르기.
- status 전후(worktree pmodel.toml 절대 경로): 재작성 아홉 done 그대로, selfgen·selfrw 는 아직 끝난 산출 없음(ready).
[[project-respgen-srw2-v4]] [[feedback-golden-includes-derivation-key]] [[feedback-contract-literal-over-interpretation]]
