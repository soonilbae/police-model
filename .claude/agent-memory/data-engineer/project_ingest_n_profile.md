---
name: ingest-n AI Hub 17종·경찰 PDF 4종 프로파일 2026-10-30
description: 21원천 반입·꼴·수 실측(전부 corpus 에 있음, 어댑터 14종 미구현), 스크립트 work/ingest-n/de/, 4 PDF 원천은 pdf2md 산출물 없음
metadata:
  type: project
---

work/ingest-n/de/ 의 census.py(location glob 수·바이트)·prof.py(원천별 스트리밍 통계, --every N)·shape.py(키 구조)·pages.py(pdfium 쪽수, .venv python) 가 재실행 기준. 결과 prof_<source>.json.

핵심: 21원천 모두 corpus/ 에 있고 수·바이트가 sources.toml 주석과 일치(121 3,025,095·pes2o 3,000,000·gutenberg 27,107/22,546·rlhf 분할별·archives 32,059/45,000/9,504/10,164·백서 424쪽·예규 66쪽·학술지 20,181쪽·DOAJ 4,567). 
**Why:** 어긋남 대신 미구현·층화 문제가 실제 위험 — `[adapters].implemented` 에 17종 중 police_pdf(3)·kci_meta(doaj, 단 IMPLEMENTED_SOURCES={kci}) 뿐. replay 어댑터는 flat `row.get` 이라 `metadata.id` 점 경로 없음. 
**How to apply:** 119(archives)는 location 5패턴이 해시순 files:N 표본에서 QA 4파일을 놓침 → 패턴별 층화 필요. rows_per_file 은 HF 어댑터 전용. 민원 파일 119,182 = 상담 11,033 (복제 ~11배).
