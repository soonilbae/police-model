#!/usr/bin/env bash
# 설명서 쪽을 PNG 로 — HWP 는 rhwp export-svg(그림·WMF 포함) → pymupdf, PDF 는 pymupdf 직접. 산출 work/research/2026-10-17_data_docs/pages/<키>/
set -euo pipefail
ROOT=/DATA/police-model; W=$ROOT/work/research/2026-10-17_data_docs; PY=$ROOT/work/venvs/scan/bin/python
cd "$W"
for d in $ROOT/corpus/aihub/data-doc/*/; do
  k=$(basename "$d"); mkdir -p "pages/$k" "svg/$k"
  for f in "$d"*.hwp; do [ -e "$f" ] || continue
    $ROOT/work/tools/bin/rhwp export-svg "$f" -o "svg/$k" >/dev/null 2>&1
    $PY -I $ROOT/scripts/research/2026-10-17_data_docs/svg2png.py "pages/$k" 1.3 "svg/$k"/*.svg >/dev/null
  done
  for f in "$d"*.pdf; do [ -e "$f" ] || continue
    $PY -I $ROOT/scripts/research/2026-10-17_data_docs/svg2png.py "pages/$k" 1.6 "$f" >/dev/null
  done
  echo "$k $(ls pages/$k | wc -l)"
done
