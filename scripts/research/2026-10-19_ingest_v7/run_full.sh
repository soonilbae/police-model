#!/bin/bash
# ingest 계약 판 7 최종 전량 실행 — 10개 원천을 출력 루트 하나에 차례로 등록하고, 단독 postcheck 전부와 content_id 목록을 낸다.
# 사용: scripts/research/2026-10-19_ingest_v7/run_full.sh <출력 루트>      (예: output — 저장소 루트 기준 상대 경로 또는 절대 경로)
# 로그: work/ingest/v7/final/<출력 루트 이름>/<원천>.log(등록·/usr/bin/time -v), postcheck.log, content_ids.tsv
# 네트워크 없이(uv --offline) 돌고, 원천은 corpus/ 만 읽는다. 한 원천이 실패해도 나머지는 계속 돌리고 끝 코드로 알린다.
set -u
REPO=/DATA/police-model
cd "$REPO" || exit 2
[ $# -eq 1 ] || { echo "사용: $0 <출력 루트>" >&2; exit 2; }
OUT=$1
LOG=work/ingest/v7/final/$(basename "$(realpath -m "$OUT")")
mkdir -p "$LOG"
SOURCES="law precedent admrul aihub_115 aihub_mrc016 aihub_criminal aihub_admin aihub_019 aihub_trustbench aihub_news_mrc"
fail=0

echo "== 등록 $(date -Is) → $OUT (로그 $LOG)"
for s in $SOURCES; do
  /usr/bin/time -v uv run --offline python -I -m pmodel_ingest register --recipe recipes/police --source "$s" \
      --corpus-dir corpus --out "$OUT" > "$LOG/$s.log" 2>&1
  rc=$?
  echo "rc=$rc $s" >> "$LOG/$s.log"
  wall=$(grep -o "Elapsed (wall clock) time (h:mm:ss or m:ss): .*" "$LOG/$s.log" | awk '{print $NF}')
  rss=$(grep -o "Maximum resident set size (kbytes): [0-9]*" "$LOG/$s.log" | awk '{printf "%.1fGB", $NF/1e6}')
  echo "  $s rc=$rc 벽시계 $wall 최대 RSS $rss — $(grep -o '완료 .*' "$LOG/$s.log" | tail -1)"
  [ $rc -eq 0 ] || fail=1
done

# 이번 실행이 확정·재사용한 산출물(로그의 경로) — 이름·역할·content_id 앞 12자리
grep -ho "/ingest/[a-z0-9-]*-\(raw\|text\|qa\)/[0-9a-f]\{12\}" "$LOG"/*.log | sort -u \
  | sed 's#^/ingest/##' > "$LOG/artifacts.txt"

echo "== 단독 postcheck $(date -Is) ($(wc -l < "$LOG/artifacts.txt")개)"
: > "$LOG/postcheck.log"
while read -r a; do
  d="$OUT/ingest/$a"
  echo "== $a" >> "$LOG/postcheck.log"
  if uv run --offline python -I -m pmodel_ingest postcheck --artifact "$d" --corpus-dir corpus >> "$LOG/postcheck.log" 2>&1; then
    echo "  통과 $a"
  else
    echo "  실패 $a (자세한 것 $LOG/postcheck.log)"; fail=1
  fi
done < "$LOG/artifacts.txt"

echo "== content_id 목록($LOG/content_ids.tsv)"
printf "산출물\tcontent_id\n" > "$LOG/content_ids.tsv"
while read -r a; do
  printf "%s\t%s\n" "${a%/*}" "$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["content_id"])' "$OUT/ingest/$a/manifest.json")" \
    >> "$LOG/content_ids.tsv"
done < "$LOG/artifacts.txt"
column -t -s $'\t' "$LOG/content_ids.tsv"
echo "== 끝 $(date -Is) 끝 코드 $fail"
exit $fail
