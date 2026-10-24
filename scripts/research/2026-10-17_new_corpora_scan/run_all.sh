#!/bin/bash
# 새 AI Hub 6종 스캔(2026-10-17) — 읽기 전용. 스크립트 디렉터리 밖에서 실행. 총 약 15분(029 가 대부분, 112코어 기준).
set -e
S=/DATA/police-model/scripts/research/2026-10-17_new_corpora_scan
cd /tmp
python3 -I $S/p_009.py
python3 -I $S/p_017.py
python3 -I $S/p_023.py && python3 -I $S/x_023_meta.py          # openpyxl 필요(시스템 python3)
python3 -I $S/p_029.py && python3 -I $S/x_029_dup.py && python3 -I $S/x_029_textdiff.py && python3 -I $S/x_029_toksample.py
python3 -I $S/p_complaint.py civil && python3 -I $S/p_complaint.py public
python3 -I $S/x_complaint_extra.py && python3 -I $S/x_complaint_meta.py
python3 -I $S/x_009_llm.py
python3 -I $S/x_delete_plan.py                                     # raw-data zip 중앙 디렉터리 읽기만
/DATA/police-model/work/venvs/scan/bin/python -I $S/x_tok.py       # tokenizers(Qwen3.5-9B tokenizer.json)
python3 -I $S/merge.py
