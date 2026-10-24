#!/bin/bash
# 음성 대조 실행. 사본은 work/vslice/B/de/<case>/ (새 디렉터리만 — 이미 있으면 건너뜀)
R=/DATA/police-model/work/vslice/B/de
cd /DATA/police-model
for c in "$@"; do
  if [ -e "$R/$c/postcheck.log" ]; then echo "skip $c (done)"; continue; fi
  if [ -e "$R/$c/.corrupted" ]; then echo "skip $c (corrupted copy exists)"; continue; fi
  [ -e "$R/$c/output" ] || { mkdir -p "$R/$c"; cp -a "$R/base/output" "$R/$c/output"; }
  /DATA/police-model/.venv/bin/python -I scripts/research/2026-10-23_vslice_B_check/neg.py "$c" "$R/$c/output" >/dev/null || exit 1; touch "$R/$c/.corrupted"
  case $c in
    bin_flip|eos_swap|docs_list_drop|excluded_in) art=$(ls -d "$R/$c"/output/mix/vslice-cpt/*/); mod=pmodel_mix;;
    cell_space) art=$(ls -d "$R/$c"/output/prep/admrul-clean/*/); mod=pmodel_prep;;
    cell_swap|drop_doc) art=$(ls -d "$R/$c"/output/prep/law-clean/*/); mod=pmodel_prep;;
    *) art=$(ls -d "$R/$c"/output/prep/precedent-clean/*/); mod=pmodel_prep;;
  esac
  UV_OFFLINE=1 uv run --offline python -m $mod postcheck "$art" --out "$R/$c/output" > "$R/$c/postcheck.log" 2>&1
  echo "### $c ($mod) rc=$?"; grep -v '^\s*$' "$R/$c/postcheck.log" | tail -4 | cut -c1-400
done
