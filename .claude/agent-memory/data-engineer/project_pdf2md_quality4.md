---
name: pdf2md-quality4-2026-10-24
description: 2026-10-24 pdf2md 품질 4건(D2-0216 ③) 진단 — s08 붙음·띠 셈은 거짓 양성투성이(75·16 은 문서당 3건 자른 줄 수), count4.py 가 수정 후 판정 기준, pdfium IsHyphen U+0002·생성 공백 함정
metadata:
  type: project
---
2026-10-24 pdf2md v4 품질 4건 진단. 스크립트 `scripts/research/2026-10-24_pdf2md_quality/`(run.sh 2분), 결과 `work/research/2026-10-24_pdf2md_quality/`. **4.0.12 재파일럿 판정 = count4.py --art <산출물들>**(제품 import 없음). REPORT.md 는 하네스가 막아 handback 본문으로만 냄.

비자명한 사실:
- s08_pilot_check 의 glue_unrecorded 는 쪽 전체 낱말 집합 판정이라 KCI 123 중 113 이 거짓 양성(「구|속영장을」). header_footer_in_body 도 위치만 봄(161 중 143 = 슬라이드 본문). 사람이 들은 75·16 은 defects.tsv 의 문서당 3건 자른 줄 수. **s08 의 이 두 지표를 다시 쓰지 말 것** — count4 로.
- pdfium 은 줄끝 하이픈을 U+0002(FPDFText_IsHyphen=1)로 내고 줄바꿈을 만들지 않음 → 제품은 공백 글리프로 보고 line_ends 빠짐(KCI 229). 표본 U+0002 는 IsHyphen 1:285자/0:26자로 갈림.
- 공백 없는 PDF(참고문헌)에서 글자 상자 간격이 −0.05/+0.05em 이라 GAP_RATIO 0.15 재추출이 못 띄움, pdfium 생성 공백은 맞음(엔진 공백과 일치 99.3%).
- pdfium 줄바꿈 미기록은 0(엔티티 &gt; 끝 오프셋 처리 안 하면 2건 거짓 양성이 남).
- no_parts_in_body 격리 3편은 모두 원문에 같은 글 두 번(텍스트층 사본 2) — 검사가 글 일치로 판정한 오탐.
- v4 KCI 는 revive=false 로 돌았고(config 는 지금 true), 파일럿 50편에 옛 표지 0 — true 면 legacy 를 아예 안 셈.
- s01_replay.py 로 엔진 캐시에서 제품 병합을 재생하면 md sha 가 산출과 같음(격리 문서의 버린 본문을 볼 수 있음).

**Why:** 수정 후 같은 기준으로 판정하고, 같은 거짓 양성 지표를 다시 사람에게 올리지 않도록.
**How to apply:** pdf2md 산출 품질 수치는 count4.json 의 기준_셈으로 보고, ①은 원인별(줄끝 계열/공백 계열/양성)로 나눠 말한다. [[pdf2md-baseline-2026-10-23]]
