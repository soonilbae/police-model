#!/usr/bin/env bash
# 네트워크 없는 이름공간(루프백만)에서 bench.py 를 돌린다 — 외부 전송이 구조적으로 불가능한 상태에서 잰다.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../../.." && pwd)"
exec unshare -rn sh -c 'ip link set lo up && exec "$0" -I "$1" "$2" "$3"' \
  "$REPO/envs/extract-gpu/bin/python" "$HERE/bench.py" "$1" "$2"
