---
name: pdf2md-baseline-2026-10-23
description: 2026-10-23 pdf2md 원천 기준선 — pdfium 대 census(PyMuPDF) 대조 3,290파일, 파일럿 정답지 위치, pdfium 함정(자르기 상자 밖 글자·U+FFFE·생성 공백·묻힘 단위·/Encrypt 거짓 양성)
metadata:
  type: project
---
2026-10-23 pdf2md 원천 기준선(게시판 24번). 스크립트 `scripts/research/2026-10-23_pdf2md_baseline/`(run.sh 로 2.5분 재실행), 결과 `work/research/2026-10-23_pdf2md_baseline/` — 정답지 `pilot_truth.jsonl`(3,290파일, 파일럿 예측 74파일 표시), 대조 `compare_summary.json`·`mismatch_files.tsv`.

비자명한 사실(다음에 pdf2md 산출을 검사할 때):
- pdfium `get_text_range` 는 **자르기 상자 밖 글자**(인쇄 표식·잘린 영역)까지 준다 → 매뉴얼 그림 쪽이 T 로 나옴. `get_text_bounded(cropbox)` 로 재야 census 와 맞음. 객체 상자도 cropbox 원점으로 옮겨야 함.
- 대응 글자 없는 글리프: GetUnicode=0, GetText 는 U+FFFE, GetBoundedText 는 **빼 버림**, PyMuPDF 는 U+0001. 어떤 PDF 는 공백을 \x07 로 줌(manual252) — ctl 전부를 공백으로 보면 G 쪽 800 이 T 가 되어 기각.
- pdfium 은 글자 위치로 **공백을 만들어 냄** → census 띄어쓰기 소실 쪽(어절>4.5) 17,172 중 pdfium 은 2,199 만. 4.5 기준·respace 비율이 엔진 따라 크게 다름.
- pdfium 이 PyMuPDF 가 깨뜨린 한글 글꼴을 살림(KCI G→T 191쪽, garbled→text 6편).
- 내용 스트림 바이트 대신 경로 조각 수 ≥ 15,000(12k~20k 평평) 이면 V — 쪽 일치 98.86→99.60%.
- 묻힘(O) 판정은 글자 객체 단위라 pdfium(줄 단위 객체)이 더 엄격 — 투명 워터마크 1편 31쪽 T→O. 투명 그림 제외는 census O 102쪽을 깨서 기각.
- 실데이터 0쪽은 없음: census zero_pages 2 = 끝이 잘린 파일(pdfium 은 오류 3 Data format). DRM 17 = 오류 5, 순서·프로세스 바꿔도 안정.
- 바이트 /Encrypt grep 은 묻힌 옛 트레일러 사전에 걸림: Standard 57 중 pdfium 이 암호로 보는 것 19.

- 옛 OCR 표지(2026-10-15) 정답은 quality.parquet 의 qflags(scanned|garbled) — census prior_fix 는 INCLUDE-AFTER-FIX 에만 있어 EXCLUDE 파일 표지를 잃음. 구현 legacy_flags 는 PyMuPDF 글에 걸면 그때 수치를 소수 4자리까지 재현(1,413/1,423, 어긋남 10 = 제목 갈래). pdfium 글로는 U+FFFD 가 줄어 25편이 표지를 잃음(engine split) — 정답지 legacy.split 에 표시(s07).

- 실제 파일럿 선정 목록은 층화(recipes/police/pilots/pdf2md_pilot_2026-10.tsv, 72편)라 sha 순 예측과 다름 — s01 이 목록을 읽어 정답지에 넣음. 산출 검사 = s08_pilot_check.py(+ s09 독립 텍스트층). 계약상 줄끝 공백은 지우고 line_ends 로만 적음 → md 낱말이 붙어 보이는 것은 정상, line_ends 밖 붙음만 결함. logs/run_context.json 절대경로는 계약이 뺌.

- 공백 글리프 종류 더: PUA U+F613 을 공백으로 쓰는 KCI(10709503). 표 칸 안 줄바꿈은 line_ends 에 안 적혀 낱말이 되돌릴 수 없게 붙음. measure pdf2md.parts 는 엔진 블록 수라 레코드 page_parts 수와 다름(사전 파일럿 2026-10-23).

**Why:** 파일럿 대사와 pdf2md 수락 시험(S-census)에서 같은 함정을 다시 밟지 않도록.
**How to apply:** 파일럿 산출을 pilot_truth.jsonl 의 expect 와 맞추고, 어긋남은 pages_engine_disagree·expect_if_no_fffe_seg_fix 로 먼저 가른다. 파일럿 표본이 표본 밖이면 s02 를 그 파일에 다시 돌림(빠름). [[pdf-census-2026-10-23]]
