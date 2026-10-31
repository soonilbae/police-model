---
name: ingest-r5-full-run-check
description: ingest 일반 분야 13원천 전체 수집 점검 2026-10-30 — 장부·표식·언어 거름 전부 독립 대조 일치, FW2 스팸 2.5%·판 13 선언 변경으로 단독 postcheck 실패, 스크립트 work/ingest-r5/de
metadata:
  type: project
---

work/ingest-r5/de/ (ledger.py·flags.py·scan_qa.py·scan_text.py·tulu_check.py·cmp_files.py·table.py). 13원천 전부 rc 0, 산출 56.1 GB(FW2 26.2·FWE 16.2·finemath 9.9·ystem 2.9·smoltalk2 0.8).
- 장부: 모든 단계 read = emitted + 제외 + 출력 없음 으로 닫힘(oasst2 prompter 49,856 = 출력 없음, 원천 role 열로 재확인). 원천 행 수·입력 바이트 parquet 꼬리/줄 수와 정확히 일치. 표식 972·11,789·14,670·744·oasst2 1,910/966/64·ystem 7,062 일치; smoltalk2 think_truncated 는 1,975(전체 2,166 중 언어 거름 밖 191 — tulu_check.py 로 독립 재현).
- 함정: measures 에 후검사 결과 칸 없음(manifest 존재 = 통과). 판 13 이 tool.toml measures 에 키 둘(qa_file_shapes·json_repairs) 추가 + contract_version 13 → 판 12 산출물은 `postcheck --artifact` 가 measure 키 집합 불일치로 전부 실패(산출물 결함 아님; 재등록 또는 호환 규칙 필요).
- measures peak_rss_mb 는 단계 끝 값이라 /usr/bin/time 최대(후검사 포함)의 1/2~1/3 (FW2 5.1 vs 17.1, ystem qa 35 vs 63.4 GB).
- FW2: 출장샵·콜걸 등 SEO 스팸 키워드 3회+ 문서 ≈2.5%(50샤드 50만 문서 표집), 평가 문항 포함 620 문서는 표식 없음(prep 몫).
**Why:** 전체 실행 뒤 장부·표식 독립 검증의 기준선. **How to apply:** 다음 재등록(판 13 이후) 산출물과 이 수치 대조.
