#!/bin/bash
# pdf2md 원천 기준선 재실행(2026-10-23 실측: 전체 약 2.5분 벽시계, pdfium 스캔 CPU 약 43분 / 32 워커). 데이터 밖에서 실행.
set -e
cd /tmp
S=/DATA/police-model/scripts/research/2026-10-23_pdf2md_baseline
W=/DATA/police-model/work/research/2026-10-23_pdf2md_baseline
PF=/DATA/police-model/envs/extract-gpu/bin/python        # pypdfium2 5.14.0
python3 -I $S/s00_bytes.py 32                              # 바이트 확인 → bytes.jsonl (28,128 파일, 5초)
python3 -I $S/s01_select.py                                # 층화 표본 → sample.jsonl
rm -f $W/pdfium_raw.jsonl
$PF -I $S/s02_pdfium_scan.py $W/sample.jsonl $W/pdfium_raw.jsonl 32 > $W/s02.log 2>&1
python3 -I $S/s03_compare.py                               # 대조·정답지(SEG_V 기본 15000)
$PF -I $S/s04_errcodes.py                                  # 오류 코드 신뢰성
# 파일럿 산출 검사(산출이 생긴 뒤): python3 -I $S/s08_pilot_check.py [--root <둘째 실행 출력 뿌리>/pdf2md]   # 텍스트층은 $PF -I $S/s09_textlayer.py 로 먼저
