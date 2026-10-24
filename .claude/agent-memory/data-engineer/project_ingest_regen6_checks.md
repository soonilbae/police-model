---
name: ingest-regen6-checks
description: ingest 재생성 회차(계약 판 6·규칙 판 6) 검증 묶음 de_v5v6.py·de_check6.py — 판 대조 방법과 판정, 남은 지적(out2 12개, _tmp 잔재)
metadata:
  type: project
---
2026-10-16 판 5→6 재생성 검증. 스크립트 `scripts/research/2026-10-16_ingest_regen6/de_v5v6.py`(판 대조: 파일 sha·manifest·resolved_config·measures·QA 기록 줄 단위, ~10분), `de_check6.py`(016 원천 문단 수지 + 016·115 qa 오프셋 전수 text[start:end] 대조, ~15분). 출력 work/research/2026-10-16_ingest_regen6/.

- 판정(㉠): 본문 샤드 전부 sha 같음, QA 기록은 origin_model:null 만 추가, parents_in_run == manifest.parents(12개), out2 독립 재계산 12개 id 동일(문서엔 「15개」로 적힘 — 실제 산출 12), verify_dir 12개 통과.
- 016 qa_span_verified 305,863 = 스팬 287,413 + **unanswerable 의 plausible_spans 18,450** — plausible 도 스팬으로 센다. 전부 text 일치.
- 디스크에서 판 간 달라지는 파일은 resolved_config 외에 measures.json·logs/measures_meaning.json·logs/run_context.json·manifest.json(모두 manifest.files[] 밖) — 「다른 파일은 resolved_config 뿐」은 files[] 기준일 때만 참.
- output/_index/by-key 의 옛 판 포인터 36개는 _retired 를 가리켜 끊김 — keyindex 가 _GONE 으로 처리(설계된 동작). output/_tmp-0210… 은 규칙 판 5 admrul-raw 실패 잔재(manifest 없음).

**Why:** 다음 계약 판(7, 회차 4) 재생성 때 같은 대조를 그대로 돌린다.
**How to apply:** PAIRS 의 id 만 바꿔 de_v5v6.py 재사용; QA 오프셋은 spans + plausible_spans + evidence 셋 다 대조. [[ingest-r3-checks]]
