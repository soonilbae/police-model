#!/bin/bash
# 3차 반입 4종 스캔(2026-10-17) — 읽기 전용. 스크립트 디렉터리 밖에서 실행. 약 5분(48 프로세스).
# 주의: 022·046 의 source/ 는 2026-10-17T12:33:55 사람이 지웠다 — p_022.py 의 원천 대조와 p_dialog.py empathy 의 원천 대조는
#       그 전에 돈 결과(parts/)가 정본이다. 지금 다시 돌리면 원천 대조 칸은 「원천 없음」으로 나온다(라벨 쪽 수치는 같다).
set -e
S=/DATA/police-model/scripts/research/2026-10-17_r3_corpora_scan
cd /tmp
python3 -I $S/p_022.py && python3 -I $S/x_022_overlap.py && python3 -I $S/x_022_extra.py
python3 -I $S/p_dialog.py knowledge && python3 -I $S/x_dialog_src.py knowledge && python3 -I $S/x_045_meta.py
python3 -I $S/p_dialog.py empathy && python3 -I $S/x_dialog_src.py empathy && python3 -I $S/x_046_kw.py
python3 -I $S/p_119.py && python3 -I $S/x_119_extra.py && python3 -I $S/x_119_nfd.py && python3 -I $S/x_119_qa.py && python3 -I $S/x_119_harm_pairs.py && python3 -I $S/x_119_words.py
python3 -I $S/x_delete_plan.py                                     # raw-data zip 중앙 디렉터리 읽기만
/DATA/police-model/work/venvs/scan/bin/python -I $S/x_tok.py       # tokenizers(Qwen3.5-9B tokenizer.json)
python3 -I $S/merge.py
