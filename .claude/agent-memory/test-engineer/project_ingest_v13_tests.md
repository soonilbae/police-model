---
name: ingest-v13-tests
description: ingest 판 13(bench_items)·호환 1단계(§20)·pbench 판 3 시험 — test_v13_*, test_pbench_v3_te.py, 기준 커밋 git archive 로 B12 바이트 회귀, 실데이터 real_checks.py
metadata:
  type: project
---

2026-10-30 평가 자료 (가) 시험. 파일 `tools/ingest/tests/{v13_lib,test_v13_shapes,test_v13_text,test_v13_ids,test_v13_compat}.py`, `tools/pbench/tests/test_pbench_v3_te.py`(PB-30~35), `work/ingest-ga/te/real_checks.py`(B13+PB-36, 점검자가 돌림). 변이는 mutation_check 번호 73~90([v13] 12 + [v13/pbench] 6). pmodel-testing: `toolspec.EXTRA_TABLES` 에 `compat` + 모양 검사(`compatible_from` 정수 ≤ contract_version), test_contract_tools 에 시험 넷.

- **B12 회귀는 기준 커밋에서 소스를 꺼냄**: `git archive 35fe357 tools/ingest/src`(판 12) 로 같은 합성 입력을 돌려 index·documents·records 바이트 대조(`L.run_qa(src=…)`). 커밋 해시를 고정(`BASELINE_COMMIT`)해야 HEAD 가 움직여도 의미가 남음. 판 12 *진짜* 산출물도 같은 방법으로 만들어 판 13 단독 재검사를 시험(manifest 만 고쳐 흉내 내면 resolved_config 의 contract_version 대조에서 걸림).
- **bench_items 합성 문항**: 한 파일 안 모든 행은 같은 열·같은 보기 수여야 함(다르면 모양 불일치가 아니라 행 단위 parse error). 지문 열이 있으면 모든 행에 둠(빈 값 = 지문 없음). 지문 문서가 있는 모양의 파일 안 ID 겹침은 `record_id_ambiguous`(문서 id 가 짝). `V.oracle_problems` 는 hf 원천 전용이라 `v13_lib.oracle_problems` 따로.
- **pbench 시험은 ingest 시험 도우미를 빌려 씀**(sys.path 삽입 후 `v13_lib`·`ingest_qa_te_lib`): 같은 출력 루트에 원천별 `L._exec` 로 쌓고 `P.run("pbench","ids")`. 레지스트리는 여러 번 만들면 디렉터리가 여럿이라 mtime 최댓값으로 고름.
- **pbench 변이**: mutation_check 가 `pbench:<파일>` 접두로 pbench 소스 사본을 PYTHONPATH 앞에 둠(시험 프로세스·도구 하위 프로세스 모두).
- **Why:** 호환 선언(`compatible_from`)은 바이트 증거 시험이 변이로 실제 빨개져야 믿을 수 있음. **How to apply:** 다음 판 14·15 도 같은 기준 커밋 방식(N9)으로.
