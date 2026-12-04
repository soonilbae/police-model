---
name: eval-leakprint-ev-leak2
description: eval EV-leak2(leakprint §50 보완) — 원 질문 길은 줄 추가가 아니라 한 문항 한 줄(조율자 「variant」 문구는 계약에 없음), near_dup 은 no_eval_text 에서 빼야 함, 시험 재료 suite.json inputs 는 직접 지음
metadata:
  type: project
---

2026-12-04 eval `leakprint` 를 계약 §50(D2-1054·1055·1057)에 맞춤 — 구현 기록 eval.md §51. 커밋 안 함.

- 조율자 지시서는 「원 질문 줄 추가·variant 칸」이라 했으나 계약 §50.1 은 (다)두 줄을 버리고 (나)를 골랐음 → 한 문항 한 줄, 대조 글만 원 질문. 계약 문안을 따름([[dont-cite-coordinator-as-contract]]).
- list.json near_dup 의 answer_token_vocab(「ㄱ」 등)이 짧은 보기 글과 같아 eval.no_eval_text 거짓 경보 → rules 처럼 near_dup 도 검사에서 뺌.
- 묶음 줄엔 접힘 표지가 없음(pbench 가 `_` 칸을 지움) → 원 질문과 비교해 plain/folded(지문+"\n\n"+원 질문)/어긋남을 가름. 묶음 id = 반입 기록 id(holdout.external_item).
- cpt_fx.make_suite 는 suite.json inputs 가 늘 [] → 계보 시험용 묶음은 leak_support.dev_suite 가 FX.commit 으로 직접 지음(남의 fixture 안 고침).
- 기준선(HEAD archive) eval: 3 실패(engine_limits 1·served 2)·446 통과·12 건너뜀 → 작업 사본 472 통과·2 건너뜀, 같은 3 실패.
- respgen qvleak 은 아직 list.json near_dup 을 읽지 않음(그쪽 회차).

- EV-leak3(D2-1063 뒤): rule = "leakprint-1b" · no_eval_text 예외는 near_dup.answer_token_vocab(입력 색인 값과 같을 때만)뿐 — rules·다른 near_dup 칸은 검사(plan-reviewer 131115Z). 「칸 통째로 예외」는 리뷰에서 좁히라 함.

**How to apply:** mix MX-ndb·respgen qverify 인터페이스 질문이 오면 §51.2. rule 값·오류 갈래는 D2-1063 으로 닫힘. respgen qvleak 의 rule 대조 상수는 그쪽 회차.
