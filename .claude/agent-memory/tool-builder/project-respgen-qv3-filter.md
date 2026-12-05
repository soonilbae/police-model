---
name: project-respgen-qv3-filter
description: R-qv3(판정 필터 강화 qv-3·plant-1·qg-insp-3·insp-tally) 구현에서 알게 된 것 — 판 1·2 바이트 지키는 법·사본 맹검·반사실 처분·qanswer 장부 재생·시험 함정
metadata:
  type: project
---

R-qv3(respgen §35.36 · 2026-12-05) 구현에서 알게 된 것.

- **판 1·2 바이트 지키기**: 새 칸은 `params.QV3_PARAMS` 를 `NULL_DROP_PARAMS` 에 더해 null 이면 본문에서 뺌 · 판 3 프롬프트는 별도 묶음(`PROMPTS_V3`·`PACK_V3`)으로 — 판 1 `pack_sha256()` 에 넣으면 판 1·2 머리 prompt_pack_sha256 이 바뀜. 판 3 시트·반입은 새 모듈 insp3.py(insp2 손대지 않음 — build_sheet 복사본).
- **골든 넷**: `qg_compat_golden.py`(기본·--insp·--v2) + gen-3 경로는 scratch 에서 `Q.world` 를 감싸 gen_rule 만 qg-gen-3 로 바꾼 golden_qg_v2. 기준은 HEAD git archive 사본 src 로(in-process 는 작업 트리 — 기준 뜰 때 src 를 고치지 말 것). 음성 대조 = 사본 src 에서 QV3_PARAMS null 빼기를 끊으면 qverify·qv_report·qanswer 가 갈림.
- **값 바꿈 사본은 질문 글이 기반과 같다**(답만 다름) → 격리 검사는 보이는 글이 아니라 (사용자 턴, 답 턴) 짝으로. 끝점 요청도 기반과 같은 글이 됨(정상).
- **사본 맹검**: key.json 에도 넣지 않고 sheet.json 항목을 {insp_id, kind} 로 줄임 · 반입은 시트를 입력에서 다시 지어(`sheet_hidden`) 숨긴 번호를 앎 → inspect-import 도 지문 판정 함수(시험은 PMODEL_RESPGEN_FAKE_NDB=1)가 필요. 층 이름에 「plant」 금지(s|extra).
- **qanswer 탈락 응답 글**은 qgen_sft_jsonl 의 calls(31B raw · gpt-oss 주장 대조)에 이미 있음 → `qarun.replay` 로 다시 돌려 읽음(qa_report 넓히지 않음 — 계약과 다름, 보고함).
- **계약 시험 충돌**: test_qg_inspect 의 「qgen_inspection 소비자 없음」 단언 ↔ 계약 §35.36 이 insp-tally 소비를 요구 → 단언을 「respgen insp-tally 만 예외」로 최소 갱신 + test-engineer 검토 요청.
- gpt-oss 끝점은 usage.reasoning_tokens 를 늘 0 으로 주지만 completion_tokens 에 추론이 들어 있음(확인 검증 488 줄 ㉠).
- qverify 사후 검사의 누출 대조 고리가 `cand_by_id[r["id"]]` 를 지킴 없이 써서, 후보에 없는 id 의 기록이면 KeyError(내부 오류)로 죽음 — 음성 대조가 찾아냄.
- 수치: respgen 436 통과·2 건너뜀(약 4분 30초) · 기준선 430 · `pmodel status --json` respgen 낡음 0(끝남 18 · 결정 2 · 실행 중 1 — 다른 회차 qgen_bench_serve) · 전체 낡음 45(다른 도구 — 이전부터).

[[project-respgen-qg-insp]] [[project-respgen-qg-crit]] [[feedback-baseline-from-archive]] [[feedback-report-dont-fix-contracts]]
