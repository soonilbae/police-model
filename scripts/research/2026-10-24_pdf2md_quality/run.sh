#!/usr/bin/env bash
# pdf2md 품질 4건 진단(data-engineer, 2026-10-24) — 읽기만. 1분 안쪽(12 워커).
# 사용: bash run.sh <md_docs 산출물 디렉터리 4개…>   (없으면 v4 standard 4개)
set -euo pipefail
cd "$(dirname "$0")"
PY="nice -n 15 /DATA/police-model/.venv/bin/python -I"
O=/DATA/police-model/output/pdf2md
ARTS=("$@")
[ ${#ARTS[@]} -eq 0 ] && ARTS=($O/kci-md/ce192d4ca3f9 $O/police-manual-md/42152be2acf9 $O/police-textbook-md/d10e1d9fac4c $O/police-investigation-textbook-md/50a84389c984)
A=(); for d in "${ARTS[@]}"; do A+=(--art "$d"); done
# ① 판정 기준 — 4건 셈(제품 코드 안 씀): count4.json · count4_cases*.tsv
$PY count4.py "${A[@]}" --workers 12
# 기준 셈 맞춤(s08 낱말 셈 사례 전부를 count4 판정으로)
$PY s03_reconcile_s08.py "${A[@]}"
# 진단(제품 코드를 import 만 — 엔진 캐시에서 다시 병합): 격리 문서·엔진 블록 type
for d in "${ARTS[@]}"; do $PY s01_replay.py "$d"; done
$PY s02_parts_in_body.py
$PY s04_band_engine_types.py
