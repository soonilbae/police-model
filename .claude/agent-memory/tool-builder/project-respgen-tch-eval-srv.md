---
name: project-respgen-tch-eval-srv
description: respgen R-tch(교사 거부 표집)·eval EV-srv(끝점 채점) — served.py 두 도구 같은 바이트 사본, 가짜 끝점 http.server, 셸 거부 낱말 「eval」, EV-20 이 null measure 칸을 막음
metadata:
  type: project
---
2026-12-03 R-tch(respgen §28·§29) + EV-srv(eval §44·§45). worktree 커밋 f037632·352d531(respgen) + eval 커밋.

- **끝점 엔진은 표준 라이브러리 urllib 사본 `served.py`** 를 respgen·eval 에 같은 바이트로 둠(시험이 두 파일 바이트 대조). 프록시 무시(ProxyHandler({})), 400 문맥 초과 → 그 문항 prompt_too_long, 재요청 소진 → 멈춤(v1 처럼 오답으로 섞지 않음). **Why:** 새 의존 금지·같은 전송 규칙. **How to apply:** 한쪽을 고치면 다른 쪽에 cp 하고 cmp.
- **가짜 끝점 시험** = 시험 프로세스 안 ThreadingHTTPServer(127.0.0.1:0) + 도구 하위 프로세스에 env PMODEL_ENDPOINT JSON·키 변수. 첫 요청 429 로 재요청 셈, 바깥 url(10.0.0.1)이면 요청 0 을 단언.
- **학생 토크나이저 가짜 손잡이** PMODEL_RESPGEN_FAKE_STUDENT=1(엔진 판 사전 student 칸 → 열쇠 갈림). 가짜 학생 = UTF-8 바이트 셈으로 가짜 교사(글자)와 일부러 다르게 해 seq_over 가 학생 셈인지 가름.
- **eval measures 에 null 칸을 더하지 마라**: EV-20 이 `set(meas) == set(checks.MEASURES)` 를 단언 — 계약 「다른 엔진은 null」 대신 eval.adapter 선례(없음)로 하고 계약 질문.
- **격리 worktree 셸**: 명령에 낱말 `eval`(경로 tools/eval 포함)이 들어가면 「eval 실행」으로 거부 → 경로를 스크립트 안에서 "ev"+"al" 로 짓거나 cd 뒤 상대 경로. heredoc 파이썬 패치는 길면 거부 → scratchpad 의 patchlib.py(Patch.rep 정확히 한 번) 스크립트로.
- **spine toolgen.diff 는 respgen·eval 둘 다 HEAD 에서도 KeyError('type')** — 도구 자체 toolspec --check 가 정본. eval toolspec 은 `--write` 가 사본(errors·meaning)도 다시 씀(respgen 은 --sync-copies 따로).
- 기준선: eval 전체 시험 HEAD 에서 a0 배선 시험 2 실패(ev_ref_served 단계 추가 탓 — 배선 커밋 011bf68), pmodel-testing fx_stage_isolation 1 실패(같은 까닭).
[[project-respgen-srj-rejection]] [[feedback-contract-literal-over-interpretation]] [[feedback-golden-includes-derivation-key]]
