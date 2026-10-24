---
name: pdf-census-2026-10-23
description: 2026-10-23 pdf2md 설계 전 PDF 텍스트층 전수 실측(KCI·DOAJ·매뉴얼·교재 32,695파일 827,647쪽) — 깨짐 유형 함정(U+0001=공백, imgmask 글줄, 윤곽선 쪽), 판정 규칙 위치, 재실행 3분
metadata:
  type: project
---
2026-10-23 PDF 텍스트층 전수 실측. 보고서 `work/research/2026-10-23_pdf_census/REPORT.md`(s09_report.py 가 json 에서 생성 — 손으로 고치지 말고 다시 생성), 스크립트 `scripts/research/2026-10-23_pdf_census/`. 판정 규칙 = `census_rules.py`(순수 함수, TH)·`common_han.py` — tool-builder 이식 대상.

비자명한 사실(다시 잴 때 같은 함정):
- 환경: 저장소 .venv 에 PDF 라이브러리 없음. `work/venvs/scan`(PyMuPDF 1.28.2), `work/venvs/spacing`(pdfminer.six), uv 임시 환경 `~/.cache/uv/archive-v0/9hjtpr9xXW3dcngv`(pypdfium2 5.14.0) 를 씀. 워커 48 로 전수 3분(CPU 153분).
- **U+0001~0003 은 깨짐이 아니라 공백 글리프**(HWP 출력·Calibri). 제어문자 비율로 깨짐을 재면 정상 교재(경찰경비론)가 깨짐으로 나옴.
- 글자 없는 쪽이 「빈 쪽」으로 보이는 함정 2종: ① `fill-imgmask`(1비트 글줄 띠 — bboxlog 의 'image' 문자열 검사에 안 걸림) ② 윤곽선 글자(경로 수는 40~50 인데 내용 스트림 2~4 MB). 처음엔 KCI 271편이 empty 로 나왔음.
- U+FFFD·PUA **연속**은 점선·채움, PUA 단독은 HWP 수식 글꼴 — 본문 멀쩡.
- 한글 빠짐(문장부호·숫자만 남음)은 세 엔진 모두 같은 글자 수·`(cid:` 0 — 엔진 교체로 못 살림. Canon Publishing Manager 계열.
- 글자 밀림 모지바케(SKLVKLQJ=phishing)는 기능어+대문자/모음 비율로만 잡힘(기능어만 쓰면 리투아니아어·터키어 오탐).
- KCI 범위(21,783편) 안 파일째 제외는 4편뿐 — 2026-10-15 선별이 이미 거름. 이전 OCR 표지 1,364편 중 69편은 text 로 나옴(거짓 양성 + 놓친 글자 빠짐 섞임).
- 열기 실패 17 = 비표준 DRM(HLSW:TYP6 13·Adobe.APS 4). 표준 암호 KCI 53 은 정상 열림 — [[v1-pdf-conversion-audit]] 수치와 일치.

**Why:** pdf2md 계약·수락 시험·KCI 파일럿에서 같은 함정을 다시 밟지 않도록.
**How to apply:** pdf2md 산출을 검사할 때 census_files.jsonl 의 판정·제외 쪽 번호를 기준선으로 대조. 배포 엔진(pdfminer)은 제어문자 대신 `(cid:` 로 깨짐이 나오므로 규칙 입력을 바꿔야 함.
