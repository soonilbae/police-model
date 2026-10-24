#!/usr/bin/env bash
# 2026-10-22 게시판 20번 — 경찰 매뉴얼·교재 원문 반입의 실제 호출 기록(저장소 루트에서, 반입 파일 밖에서 실행).
# 목적지가 비어 있지 않으면 도구가 거부한다. 원본(/DATA/manual.tar, /raid/Research/dsm/source)은 읽기만.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); root=$(cd "$here/../../.." && pwd)
M=$root/corpus/policecorpus/manual; T=$root/corpus/policecorpus/textbook; SRC=/raid/Research/dsm/source
step=${1:-all}
if [[ $step == manual || $step == all ]]; then
  python3 -I "$here/tar_intake.py" /DATA/manual.tar "$M" "$M/_intake" --byproduct '경찰매뉴얼/.checkpoint.json=byproduct_checkpoint.json'
  (cd "$M" && sha256sum --quiet -c _intake/sha256sums.txt)
  python3 -I "$here/manual_xcheck.py" "$M/_intake/members.tsv" /DATA/artifacts/raw/police_manual/origin.jsonl \
    "$SRC/plain_text/경찰매뉴얼" "$M/_intake/provenance_check.json"
fi
if [[ $step == textbook || $step == all ]]; then
  mkdir -p "$T"
  E=$(python3 -I -c "import os,sys,unicodedata;d=sys.argv[1];print([os.path.join(d,e) for e in os.listdir(d) if unicodedata.normalize('NFC',e)=='수사교재'][0])" "$SRC/etc")
  python3 -I "$here/dir_intake.py" "$T" "$T/_intake" \
    "$SRC/plain_text/경찰대학교재1=경찰대학교재1=/DATA/artifacts/raw/police_academy_textbook/origin.jsonl=plain_text/경찰대학교재1" \
    "$E=수사교재=/DATA/artifacts/raw/investigation_textbook/origin.jsonl=etc/수사교재"
  (cd "$T" && sha256sum --quiet -c _intake/sha256sums.txt)
fi
