---
name: project-respgen-qg-insp
description: respgen R-qg-insp(2026-12-05 §35.26) inspect-sheet·inspect-import — 소스 지문 변경이 끝난 qgen·qverify 단계를 낡게 함([compat] 골든으로 막음)·역할 이름 report 충돌·spine 어휘 verdict 금지
metadata:
  type: project
---

R-qg-insp(표본 에이전트 판정 — 개발 진단 전용) 구현에서 알게 된 것.

- **새 명령을 같은 도구 src 에 더하면 spine 이 그 도구의 끝난 단계를 「코드 판 변경」으로 낡음 처리**(run_key 의 source_digest = `[source] include` 트리 지문). 승인된 qgen_cpt_pilot·qverify_cpt_pilot 이 낡음이 됨 → tool.toml `[compat].commands` 에 qgen·qverify·qanswer 를 더하고 증거 ⑩(`tests/qg_compat_golden.py` — 직전 소스 git archive 4c5a698 과 새 소스의 fixture content_id 여섯 쌍 같음, 4초) + 음성 대조(qverify group_id 바꾸면 갈림). 고친 뒤 `pmodel status --json` 에서 두 단계 done.
- `pmodel status --json` 은 이 서버에서 2초(전체 2시간 아님) — 선언 오류(recipe_invalid)도 여기서 바로 드러남.
- 소비 역할 이름이 같은 도구의 산출 역할 이름(rewrite 의 `report`)과 같으면 spine 이 「다른 명령의 역할을 parent 로 가리킴」으로 도구 선언 전체 거부 → `verify_report`.
- spine 어휘 시험(test_spine_has_no_domain_vocabulary)이 types.toml 의 `verdict`(·judgement·law 등)를 막음 → 칸 이름 `result`.
- pydantic 의 `pattern` 은 lookahead 불가(Rust regex) → field_validator.
- 계약 시험 세 줄이 선언을 바이트로 고정(compat commands 둘 · leak_list commands 하나) — 선언을 바꾸면 같이 갱신하고 test-engineer 검토 요청.
- 실데이터 CPT 파일럿 시트(메모리에서만 지음 ㉠): 표본 42(ⓐ 18 원천 넷 · ⓑ 9(dedup 4 혼동행렬 밖) · ⓒ 15) · 반복 13 · 세션 10(첫 7 + 반복 3) · 지시서 약 12~17 천 자 · 짓기 6.7초.
- 기준선 respgen 374 통과·2 건너뜀 → 뒤 387 통과·2 건너뜀(3분 23초).

[[feedback-new-type-needs-types-block]] [[project-respgen-qg-balanced-runcost]] [[feedback-report-dont-fix-contracts]]
