#!/usr/bin/env bash
# verify_intake.py 확장(sha256 모드) 뒤 AI Hub 목적지(zip_manifest.jsonl 이 있는 것 전부)에 다시 돌려 통과·결과 동일을 확인(회귀).
# 원래 verify.json 은 보관했다가 되돌린다(기존 기록을 바꾸지 않음). 새 결과·비교는 work/research/2026-10-18_external_intake/regression/.
set -uo pipefail
V=/DATA/police-model/scripts/research/2026-10-17_corpus_intake/verify_intake.py
OUT=/DATA/police-model/work/research/2026-10-18_external_intake/regression
mkdir -p "$OUT"; cd "$OUT"
fail=0; n=0
while IFS= read -r zm; do
  d=$(dirname "$(dirname "$zm")"); k=$(basename "$d"); n=$((n+1))
  cp "$d/_intake/verify.json" "$OUT/$k.verify.before.json"
  if python3 -I "$V" "$d" > "$OUT/$k.log" 2>&1; then r=PASS; else r=FAIL; fail=1; fi
  cp "$d/_intake/verify.json" "$OUT/$k.verify.after.json"
  cp "$OUT/$k.verify.before.json" "$d/_intake/verify.json"
  same=$(python3 -I -c "
import json,sys
a=json.load(open(sys.argv[1]));b=json.load(open(sys.argv[2]))
for x in (a,b):
  [x.pop(k,None) for k in ('verified','seconds')]
print('same' if a==b else 'DIFF:'+','.join(k for k in set(a)|set(b) if a.get(k)!=b.get(k)))" "$OUT/$k.verify.before.json" "$OUT/$k.verify.after.json")
  echo -e "$r\t$same\t$d"
done < <(find /DATA/police-model/corpus -maxdepth 4 -path '*/_intake/zip_manifest.jsonl' | sort) | tee "$OUT/summary.tsv"
echo "목적지 $(wc -l < "$OUT/summary.tsv")개; $([ $fail = 0 ] && echo 전부 통과 || echo 실패 있음)"
exit $fail
