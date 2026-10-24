#!/bin/bash
# 교차 엔진 확인: 경로 목록(코퍼스 기준 상대 경로, 줄당 하나) → 엔진 둘로 각각 파일당 timeout 300s, 병렬 16.
# 사용: s05_run.sh <paths.txt> <out_dir>
set -u
L=$1; O=$2; mkdir -p "$O"
D=/DATA/police-model/scripts/research/2026-10-23_pdf_census
PDFIUM_PY=/home/knpu/.cache/uv/archive-v0/9hjtpr9xXW3dcngv/bin/python   # 이미 있는 uv 임시 환경(pypdfium2 5.14.0)
MINER_PY=/DATA/police-model/work/venvs/spacing/bin/python              # pdfminer.six 20260107
cd /tmp
run() { eng=$1; py=$2; p=$3
  r=$(timeout 300 nice -n 5 "$py" -I "$D/s05_engine.py" "$eng" "/DATA/police-model/corpus/$p" 2>/dev/null) && echo "$r" || echo "{\"engine\":\"$eng\",\"path\":\"/DATA/police-model/corpus/$p\",\"status\":\"fail_or_timeout\"}"; }
export -f run; export D
xargs -a "$L" -d '\n' -P 16 -I{} bash -c 'run pypdfium2 '"$PDFIUM_PY"' "{}"' > "$O/pypdfium2.jsonl"
xargs -a "$L" -d '\n' -P 16 -I{} bash -c 'run pdfminer '"$MINER_PY"' "{}"' > "$O/pdfminer.jsonl"
echo done
