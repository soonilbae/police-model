#!/bin/bash
# ingest 회차 2 검사 일괄 실행.
# 사용: bash run_r2.sh <law-raw> <law-text> <precedent-raw> <precedent-text> <admrul-raw> <admrul-text> [결과 이름(기본 v3)]
#   인자 = output/ingest/<이름>/<id>/ 의 id(12자 또는 앞부분). 결과: work/research/2026-10-15_ingest_r2/<결과 이름>/
set -u
[ $# -ge 6 ] || { sed -n 2,4p "$0"; exit 2; }
S=/DATA/police-model/scripts/research/2026-10-15_ingest_r2; W0=/DATA/police-model/work/research/2026-10-15_ingest_r2
IDS="law-raw=$1,law-text=$2,precedent-raw=$3,precedent-text=$4,admrul-raw=$5,admrul-text=$6"; TAG=${7:-v3}; W=$W0/$TAG
mkdir -p "$W"; cd /tmp
echo "$(date +%T) 시작 $TAG $IDS" | tee "$W/run.log"
python3 -I $S/baseline_r2.py /DATA/police-model/corpus $W0/baseline_r2.json > $W/baseline_r2.out 2>&1
python3 -I $S/recon_r2.py --ids "$IDS" --out $W/recon.json > $W/recon.out 2>&1 &
python3 -I $S/unpaired_table_r2.py --ids "$IDS" --out $W/unpaired.json > $W/unpaired.out 2>&1 &
python3 -I $S/rights_join_r2.py --ids "$IDS" --out $W/rights_join.json > $W/rights_join.out 2>&1 &
python3 -I $S/content_r2.py --ids "$IDS" --out $W/content.json > $W/content.out 2>&1 &
for s in law admrul; do python3 -I $S/seg_check.py --ids "$IDS" --src $s --out $W/seg_$s.json > $W/seg_$s.out 2>&1; done &
wait
for f in recon unpaired rights_join content seg_law seg_admrul; do grep -q Traceback $W/$f.out && echo "!! $f 실패: $W/$f.out" | tee -a $W/run.log; done
REF=""; [ -d $W0/smoke_v2 ] && [ "$TAG" != smoke_v2 ] && REF=$W0/smoke_v2
python3 -I $S/verdict_r2.py $W $REF | tee $W/verdict.txt
echo "$(date +%T) 끝" | tee -a $W/run.log
