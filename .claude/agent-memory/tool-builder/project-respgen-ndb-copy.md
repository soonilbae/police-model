---
name: project-respgen-ndb-copy
description: respgen R-ndb(2026-12-04): mix ndb-1 바이트 사본 _ndb/ · 대조 글 = 구조 칸 ndb-text-1 ①(렌더 턴은 O/X 지시 줄이 남아 29자 진술 놓침) · selfrw 전달 measure 는 manifest 없음=새 산출로 요구 · leak_list 소비 역할
metadata:
  type: project
---
- 사본 방식: mix `ndb.py`·`shards.py`·`nearcopy/` 여섯을 **바이트 그대로**(`__init__` 둘만 respgen 것), 고정 지문 `_ndb.COPY_FILES` + `toolspec --check`. pbench 조각 대조는 mix `nearcopy/__init__.py` 를 importlib 경로로 읽어 씀(시험만).
- 대조 글: 렌더한 사용자 턴을 split_turn 하면 respgen O/X 지시 `QV_OX_STEM_V1` 이 mix NDB_INSTRUCTIONS_V1 에 없어 줄기에 남음 → 짧은 진술 미적중. plan-reviewer 161126Z 조건으로 거름·qgv.leak_zero 재계산·xmode 열쇠를 모두 구조 칸 `record_texts` 로 통일(계약 §35.13 ③ 문안과 다름 — 보고함).
- 합성 qgen 질문은 서로 근접 — 실제 ndb-1 종단 시험 기대값은 pbench near_human 으로 셀 것([[project-mix-ndb]] 와 같은 교훈).
- 「새 산출부터 요구」 판별 = 종료 검사 시점에 manifest.json 이 아직 없음(_commit 은 postcheck 뒤 manifest). 끝난 산출 단독 재검사는 [compat].
- [[consumes]] 에는 requires 칸이 없음 — 조율자가 「requires leak.*」라 해도 생산자 타입 checks 에 있어 선언 자리 없음(mix 와 같이 주석). sft_trained_ids 타입은 아직 없음.
- 회차 중 조건이 메시지로 두 번 더 옴(D2-1092 · 161126Z) — 매번 관련 시험 파일만 돌리고 끝에 전체(약 2분 50초).
[[project-respgen-qverify-r-qg2]] [[feedback-contract-literal-over-interpretation]]
