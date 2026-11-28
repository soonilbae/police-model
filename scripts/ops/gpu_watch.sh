#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# GPU 감시(사람 지시 2026-11-28 D2-0740 「항상 GPU 놀지 않도록」): 1분마다 8장의 사용률·메모리를 work/ops/gpu_util.log 에 적고,
# 어느 장이든 사용률 < IDLE_UTIL(%) 가 IDLE_MIN 분 연속이면 그 장 번호를 한 줄로 내고 끝난다(조율자가 깨어나 일을 배정).
# 쓰는 법: scripts/ops/gpu_watch.sh [IDLE_MIN=10] [IDLE_UTIL=5]   (백그라운드에서 돌리고 끝나면 재무장)
set -u
IDLE_MIN=${1:-10}; IDLE_UTIL=${2:-5}; LOG=/home/police-model/work/ops/gpu_util.log
declare -A idle
while true; do
  ts=$(date -u +%FT%TZ); line="$ts"
  while IFS=, read -r idx util mem; do
    idx=${idx// /}; util=${util// /}; mem=${mem// /}
    line="$line g$idx:${util}%/${mem}MiB"
    if [ "${util:-0}" -lt "$IDLE_UTIL" ]; then idle[$idx]=$(( ${idle[$idx]:-0} + 1 )); else idle[$idx]=0; fi
  done < <(nvidia-smi --query-gpu=index,utilization.gpu,memory.used --format=csv,noheader,nounits)
  echo "$line" >> "$LOG"
  idle_list=""; for i in "${!idle[@]}"; do [ "${idle[$i]}" -ge "$IDLE_MIN" ] && idle_list="$idle_list $i"; done
  if [ -n "$idle_list" ]; then
    echo "GPU_IDLE $ts 장 ${idle_list# } 이(가) ${IDLE_MIN}분 넘게 사용률 ${IDLE_UTIL}% 미만 — 일 배정 필요 | 마지막: ${line#* }"
    exit 0
  fi
  sleep 60
done
