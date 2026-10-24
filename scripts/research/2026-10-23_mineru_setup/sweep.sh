#!/usr/bin/env bash
# 2026-10-23 설치 검증 실측 묶음. 이름|설정JSON 한 줄씩. 이미 summary.json 이 있는 이름은 건너뜀.
# 사용: sweep.sh <목록 파일>
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../../.." && pwd)"
while IFS= read -r line; do
  [[ -z "$line" || "$line" == \#* ]] && continue
  name="${line%%|*}"; cfg="${line#*|}"
  [[ -f "$REPO/work/research/2026-10-23_mineru_setup/runs/$name/summary.json" ]] && { echo "skip $name"; continue; }
  echo "== $name $(date +%T)"
  "$HERE/run_offline.sh" "$name" "$cfg" 2>&1 | tail -1
  nvidia-smi --query-gpu=index,memory.used --format=csv,noheader | tr '\n' ' '; echo
done < "$1"
