#!/bin/bash
# ingest 산출 독립 검사 일괄 실행. 사용: bash run_all.sh   (작업 디렉터리는 데이터 밖 /tmp)
set -u
: "${INGEST_PICK:?INGEST_PICK=law-raw=<id>,law-text=<id>,... 필요}"
export INGEST_PICK
S=/DATA/police-model/scripts/research/2026-10-15_ingest_recon; W=/DATA/police-model/work/research/2026-10-15_ingest_recon; ING=/DATA/police-model/output/ingest; C=/DATA/police-model/corpus
cd /tmp
for n in law precedent admrul; do a=$ING/$n-text/$(echo ",$INGEST_PICK," | sed -n "s/.*,$n-text=\([0-9a-f]*\),.*/\1/p"); python3 -I $S/text_scan.py ${a%/} $W/$n-text.json > $W/$n-text.summary.json 2> $W/$n-text.err & done
python3 -I $S/raw_recon.py $ING $C /DATA/police-model/work/research/2026-10-15_ingest_baseline/baseline.json $W/raw_recon.json > $W/raw_recon.out 2>&1 &
python3 -I $S/src_recon.py $ING $C $W/src_recon.json > $W/src_recon.out 2>&1 &
wait
for n in law admrul; do a=$ING/$n-text/$(echo ",$INGEST_PICK," | sed -n "s/.*,$n-text=\([0-9a-f]*\),.*/\1/p"); python3 -I $S/gfm_split.py ${a%/} $W/gfm_split_$n.json > /dev/null 2>&1; done
python3 -I $S/compare.py $ING $W > $W/compare.txt 2>&1
python3 -I $S/id_ref_check.py $ING > $W/id_ref.txt 2>&1
for n in law admrul; do a=$ING/$n-text/$(echo ",$INGEST_PICK," | sed -n "s/.*,$n-text=\([0-9a-f]*\),.*/\1/p"); python3 -I $S/amend_residual.py $a > $W/amend_residual_$n.txt 2>&1; python3 -I $S/code_share.py $a > $W/code_share_$n.txt 2>&1; done
echo done; date +%T
