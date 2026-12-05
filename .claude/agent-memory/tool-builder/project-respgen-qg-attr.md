---
name: project-respgen-qg-attr
description: respgen QG-attr(2026-12-05 §35.32) 판 3 출처 특정 — 메타 재료 표지가 기존 검사(새 실체·서지 질문·key_named)와 부딪힌 자리 · 판 2 골든 --v2 · status json 에서 도구별 낡음 세는 법
metadata:
  type: project
---

QG-attr(qg-gen-3 · qg.source_specific · chunk sample doc_head) 구현에서 알게 된 것.

- **메타에서 준 출처 표지가 판 1 검사와 부딪힘**: ① `qg.no_new_entities` — 사건번호·선고일·저자 이름이 청크 글에 없어 새 실체로 걸림 → 판 3 은 검사 원천에 지시문 표지 글을 더함 ② `qg.no_metadata_question` 의 METADATA_PATTERNS 에 「저자」「논문 제목」「사건번호」「선고일」 → 표지 글에 「저자」 낱말 금지(`<저자>의 「제목」 논문`) ③ `qg.key_named` 는 조각 제목 그대로(행정규칙 「(경찰청) …」 부기 포함)를 요구 → 표지에 메타 이름 원래 꼴 ④ 판 2 `qg.source_attributed`(QG_ATTRIB_V1 「논문은」)가 plan_span claim 에 탈락 권한 유지 → 판 3 지시문에 claim 문장을 남김. 새 표지·새 칸을 지시문에 넣을 땐 qgcheck 의 기존 검사 전부와 대 볼 것.
- **판 2 바이트 증거**: `tests/qg_compat_golden.py --v2`(golden_qg_v2 — CPT 여섯 · SFT 여섯 content_id). 판 1 은 `--insp`. 직전 HEAD 를 scratchpad 에 git archive 로 풀고 `.venv/bin/python qg_compat_golden.py <archive>/tools/respgen/src <work> out.json --v2` 두 번.
- **QgenParams.v2 를 「판 2 이상」으로** 두고 v3 속성을 더하는 게 가장 적은 변경(판 2 갈래가 판 3 에도 다 적용). 머리 판별은 `qgforms.gen_rev(rule_versions)`.
- **가짜 엔진**은 판 3 지시문의 「출처 표지(그대로 넣을 것)」를 질문 머리에 넣고 손잡이 `no_mark` 로 뺌(판 1·2 지시문에는 그 칸이 없어 바이트 그대로).
- **낡음 세기**: `pmodel status --json` → `result.stages[].state`(stale 등) — 도구는 json 에 없어 `recipes/police/recipe.yaml` 의 `stages{이름: {tool}}` 로 맞춤. 전체 낡음 45 는 다른 도구(qagen·rephrase 등) 몫으로 이전부터.
- KCI dochead-1 실측: 22,958 문서 제목 19,050 · 저자 오탐 「국문요약」 51 등 66. 무작위 100 문서 제목 77.
- 수치: respgen+chunk 437 통과·2 건너뜀(약 4분) · 기준선 426. pmodel-testing 전체는 test_fx_stage_isolation_te 의 fx5 하나가 30분 넘게 돎(fx1 두 개는 기준선부터 실패) → types.toml·respgen·chunk 를 grep 한 pmodel-testing 14 파일 + pmodel-core 만 돌리면 2분(3,876 통과) · 같은 묶음을 archive 사본에서 기준선으로.

[[project-respgen-qg-crit]] [[feedback-baseline-from-archive]] [[feedback-contract-literal-over-interpretation]]
