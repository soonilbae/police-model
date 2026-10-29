---
name: h15-full-check-2026-10-28
description: H15 v7 전체 변환 4산출 데이터 검증 — 조율자가 임시 대행. 수지 통과, 본문 0자 변환 24편
metadata:
  type: project
---
보고 `work/research/2026-10-28_h15_full_check/REPORT.md`, 스크립트 `de_check.py`·`parent/scan_records.py`.

비자명한 사실:
- ingest raw 레코드는 `documents/` 가 아니라 `index/shard_*.jsonl.zst`.
- 매뉴얼 디스크 `.pdf` 1,347 + `.PDF` 4 = ingest 1,351. find `*.pdf` 만 치면 4개 빠짐.
- ingest `convert=true` 집합 = pdf2md source_id 집합(네 원천 차 0). KCI convert false 2,408 = 메타 X 1,457 + C 951.
- PDF/MD 바이트 비율은 교재에서 작음(그림). 본문 글자·쪽당 글자가 판정 기준.
- 변환 성공인데 본문 0자 24편(매뉴얼 2=같은 바이트, KCI 22)은 `text_stripped` 뒤 빈 표·자리만. 학습 제외.

**Why:** 전체 변환 승인·정제 제외 목록.
**How to apply:** 같은 산출을 다시 보면 `parent/*_rows.tsv` 로 본문 0자·실패 코드를 셈. 재변환 없이 정제에서 빼면 됨.
