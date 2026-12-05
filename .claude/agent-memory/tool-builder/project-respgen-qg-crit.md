---
name: project-respgen-qg-crit
description: respgen R-qg-crit(2026-12-05 §35.27~35.31) 판 2 생성·검증·판정 축 — 규칙 판 파라미터 null 빼기로 판 1 바이트 지킴·장부 think 칸 충돌·ⓚ2 지시서에 시트 id 를 못 적는 순환·law 갈래 span_q 없음
metadata:
  type: project
---

R-qg-crit(qg-gen-2 · qv-2 · qg-insp-2 · chunk sample 제외 둘) 구현에서 알게 된 것.

- **판 1 바이트 지키는 법**: 규칙 판 파라미터(gen_rule·verify_rule·axes_rule)를 `params.body_params` 가 null 이면 본문에서 뺌 + 판 1 튜플은 그대로·판 2 는 `*_V2_ADD`·`RULES_V2`·고르는 함수(`check_ids(v2)` 등). 판 2 인스펙터는 새 모듈 `insp2.py`(판 1 `insp.py` 손대지 않음). 증거 = `qg_compat_golden.py --insp`(직전 HEAD git archive 와 content_id 열넷 같음) — 시트·반입까지 골든에 넣어야 inspect 두 명령을 [compat] 에 더할 근거가 됨.
- **장부 줄 `think` 는 이미 생각 글 목록 칸** — 계약의 「think ∈ on|off_retry」를 그대로 쓰면 rows.update 가 덮어씀 → `think_mode`. 비슷한 칸 이름을 더할 때 work() 의 update 칸과 겹치는지 먼저 봄.
- 생각 끔 재시도: 엔진 `render_ids(think=False)` — vLLM 작업 프로세스 op render_ids 에 template_kwargs 덮어쓰기(init 요청은 그대로) · 가짜 엔진은 표지 `<|think_off|>` 로 생각 칸 없이.
- ⓚ2 지시서에 시트 id 를 적을 수 없음(시트 content_id 가 지시서 바이트로 정해지는 순환) → 「지시서가 놓인 산출 폴더 이름」 규칙으로 경로를 가리킴.
- 설정 `qa.gen.cpt.forms` 의 law·admrule 에 span_q 가 없어 plan_span 사실은 KCI·판례·매뉴얼·교재에서만 꼴을 받음(보고함).
- qakit 문장 구간은 「다만,」 문장을 앞 문장에 붙임 — 문장 넘음 시험 사례를 만들 때 주의.
- 기준선을 뒤에서 돌리는 동안 chunk 파일을 고쳐 chunk 시험 하나가 「실패」로 찍힘(오염) — 기준선이 끝난 뒤 고치기([[feedback-baseline-from-archive]]).
- 수치: respgen+chunk 전체 426 통과·2 건너뜀(약 3분 50초) · 기준선 respgen 399 통과·2 건너뜀 · `pmodel status --json` 작업 트리 약 10초.

[[project-respgen-qg-insp]] [[feedback-contract-literal-over-interpretation]] [[feedback-report-dont-fix-contracts]]
