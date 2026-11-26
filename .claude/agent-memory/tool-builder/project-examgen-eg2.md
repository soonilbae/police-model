---
name: project-examgen-eg2
description: examgen EG2e·EG2(새 생성 도구 + 엔진 gc-14) — 판정 꼴 단계 엔진 장치 셋·내장 빈 양식이 도구 검사를 가림·types checks∩requires 금지·verify_quote 4자·YAML role false·하네스 heredoc 거부
metadata:
  type: project
---
2026-11-26 examgen(기출꼴 거짓 보기) 구현에서 배운 것:

- **엔진 C1 은 피드백 플러그인이 None 이어도 고쳐 썼다**(feedback → `fb or ""`) — 「고쳐 쓰지 않음」 계약(판정 단계·만들지 않음)은 엔진 판이 필요했음(gc-14: None = c1 탈락). 판정 pass 를 도구 규칙으로 내릴 자리도 없어 `plugins.judge_check`(검사 쪽 종류)를 더함. 단계별 샘플링은 `steps[].sampling: judge`.
- **엔진 내장 c1(빈 양식·거절·형식)이 걸리면 묶음 검사가 안 돈다**(_HARD_SKIP_CHECKS) — 빈 글을 내는 「만들지 않음」 답은 도구 검사 이름으로 못 셈 → 진술에 고정 글(「만들지 않음」). 짧은 라벨을 글 칸으로 쓰는 단계는 text_field 를 enum 칸(label)으로.
- 여러 단계 묶음에서 **판정 칸의 candidate = 마지막 단계 글** — 판정이 앞 단계 글을 봐야 하면 context 플러그인이 judge 칸에서 `candidate` 를 덮음(slots.update 가 뒤). 판정 칸 slots 에는 state.slots 가 안 들어감.
- `verify_quote` 는 정규화 4자 미만 인용을 못 찾음 — 가짜 엔진 인용은 6자 이상으로.
- 계약 시험: types 의 같은 이름이 checks·requires 양쪽이면 실패 — 계약 문안이 그랬음 → requires 에만(⊆ 규칙이 생산자 검사 강제). `check_prefixes` 에 도구 이름 넣으면 실패(선언 없이 허용).
- pack.yaml `role: false` 는 YAML 불리언 — 따옴표.
- 단독 postcheck 모듈은 `from . import packdata` 로 엔진 bind(casegen CG2 와 같은 함정 재발).
- 하네스가 `git` 낱말·복합 heredoc 명령을 거부(「too complex」) — 스크립트는 Write 로 파일, 짧은 python heredoc 은 통과하기도.
- 풀 산출 fixture 의 manifest.parents(registry)는 params 에 art 참조가 있어야 commit 됨(D2-0070).
**How to apply:** 새 생성 단계 꼴(판정형 단계)을 엔진에 얹을 땐 내장 C1·candidate·피드백 None 세 자리를 먼저 확인. [[project-casegen-cg1]] [[project-casegen-cg2]] [[project-gen-engine-step2b-flow]]
