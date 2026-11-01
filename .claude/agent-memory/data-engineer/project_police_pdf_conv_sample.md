---
name: police-pdf-conv-sample-2026-11-01
description: 경찰 문서 3종(백서·죄명 예규·학술지) pdf2md 표본 점검 — 수지 일치, 결함은 표 칸 배정(통계표 숫자)·구판 2단 논문 낱말 안 공백, 스크립트 work/police-conv/de/
metadata:
  type: project
---
스크립트 `work/police-conv/de/`(load·cmp·cmp2·tbl2·tbl3·pg·table_checks), 보고서 `work/pdf2md-pilot/2026-11-01-police/REPORT.md`, 그림 `work/police-conv/png/`. 시스템 python 에 pypdfium2 없음 → `.venv/bin/python -I`.

비자명한 사실:
- 표본 입력은 pilot 표본 판 raw(3/3/10 파일, `_versions` 최신)이고 전체 raw 는 따로(7/8/60 파일: 8fffdb3dca9a·61092ea3757d·eb580b7aa213). 보고의 「전체 외삽」(약 9분)은 표본 목록 10파일 기준이라 틀림 — 실제 학술지 60편 20,181쪽 ≈ 40~75분, 작업초 약 2만.
- 결함은 거의 전부 표: 표 쪽 숫자 재현율 <0.85 인 쪽 백서 2/86·학술지 25/309, 비표 쪽 숫자 재현율 ≥0.9996. 「첫 열만 남고 칸이 빈 표」(psi_paper4 표1)·숫자 칸 뒤섞임(백서 표 1-7). 글자수 비는 못 잡음(뒤섞임은 글자 수 같음).
- 구판(2003) 2단 논문 psi_paper4 만 낱말 안 공백(한 글자 어절 12%, 긴 어절 7%) — respace spacing_fail. 예규 PDF 는 원천이 붙여 쓴 것.
- 권리 raw 와 동일, 쪽 합계·제외쪽(스캔 6·깨짐 1) 장부와 일치.
**Why:** 전체 실행 전 사람 판단 재료. **How to apply:** 새 표본이 오면 tbl2·tbl3·cmp2 재실행.
