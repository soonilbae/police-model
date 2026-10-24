---
name: pdf2md-fixture-scout
description: pdf2md 합성 PDF fixture 원형(2026-10-23) — 순수 파이썬 작성기·Type3 글꼴로 한글·pdfium 함정(오류 코드 잔류·렌더 모드 누수·공백 생성 문턱)
metadata:
  type: project
---
원형: work/pdf2md-fixture-scout/(minipdf.py 작성기, make_fixtures.py, measure_pdfium.py, neg_control.py, run_all.sh). 계약 뒤 tests 로 옮길 때 기준.

- 시스템에 한글 글꼴 파일 없음(DejaVu 만), 네트워크 없음. 비내장 Type0 한글을 글자마다 따로 놓으면 pdfium 이 한글을 버림(글리프 상자 폭 0) — reportlab 비내장 CID 도 같음. **Type3 글꼴(글리프 = 사각형, ToUnicode)** 로 해결: 글꼴 파일·라이선스 불필요, 기계 글꼴에 무관.
- pdfium 은 0쪽 문서를 「Success」로 실패시키고 FPDF_GetLastError 는 **앞 파일의 오류가 남음**(성공한 열기 뒤에도) → 열기 실패 사유를 이 값으로 적으면 순서 의존.
- 렌더 모드(Tr)는 ET 뒤에도 남는다 → 숨김 글자는 q/Q 로 가둘 것(첫 판에서 본문까지 숨김으로 만든 실수).
- pdfium 5.14/156.0.8076 은 낱말 간격 ≥0.2em 이면 공백을 스스로 만듦, ≤0.15em 이면 못 만듦(공백 글리프 유무 무관) → 띄어쓰기 소실 fixture 는 0.1em, 대조 0.3em.
- Identity 순서·ToUnicode 없음·CID=유니코드면 pdfium 이 정상 한글을 냄(미끼) — 깨짐 fixture 는 CID=순번.
- 줄 단위로 두 단을 번갈아 그리면 pdfium 원문이 단을 섞음(2단 순서 검사의 음성 재료).

**Why:** 같은 함정을 다시 밟지 않고, 계약 뒤 tests/fixtures 로 옮길 때 이 측정값을 기준으로 쓰려고.
**How to apply:** pdf2md 시험을 쓸 때 이 원형을 먼저 재실행(run_all.sh, 1초)해 pypdfium2 판이 같은지 확인. [[ingest-test-harness]]
