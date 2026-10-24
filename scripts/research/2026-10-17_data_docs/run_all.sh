#!/usr/bin/env bash
# 설명서 변환 전 과정(재현용). 원천 /DATA/raw-data/data-doc 는 읽기만. 약 1분.
set -euo pipefail
R=/DATA/police-model; S=$R/scripts/research/2026-10-17_data_docs; W=$R/work/research/2026-10-17_data_docs
mkdir -p "$W"; cd "$W"
rm -rf "$R/corpus/aihub/data-doc"/*/
python3 -I $S/convert.py
$R/work/venvs/scan/bin/python -I $S/images_to_png.py $R/corpus/aihub/data-doc
python3 -I $S/check_text_cover.py $R/corpus/aihub/data-doc > cover.tsv
python3 -I $S/make_index.py $R/corpus/aihub/data-doc
