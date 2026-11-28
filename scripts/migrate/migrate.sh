#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# 서버 이전 명령 묶음 (docs/design/server-migration.md 판 2 · docs/design/agent-team-handoff.md · 장부 D2-0685·0688·0711·0713)
# 쓰는 법:  NEW=<계정>@<새 서버>  NEW_HOME=/home/<계정>  bash scripts/migrate/migrate.sh <단계>
#   단계: speed | precopy | freeze-check | delta | verify-remote(새 서버에서)
# 원칙: 파일 시각 보존(rsync -a 만), 하드 링크 보존(-H, corpus 와 원천 보관소를 한 명령에), 옛 서버는 동결 뒤 쓰지 않음.
#       API 키(.env)는 저장소 안이라 함께 가지만 값을 출력하지 않음. HF 인증 파일은 옮기지 않음.
set -euo pipefail
: "${NEW:?NEW=<계정>@<새 서버> 를 주세요}"
: "${NEW_HOME:?NEW_HOME=/home/<계정> 을 주세요}"
SRC_ROOT=/DATA
REPO=police-model
OLD_HOME=/home/knpu
RS=(rsync -aH --numeric-ids --info=progress2)
REPO_EXCL=(--exclude="$REPO/.venv/" --include="$REPO/envs/_python/" --exclude="$REPO/envs/*/" --exclude="$REPO/.claude/worktrees/")
OLD_KEY=-DATA-police-model                       # 조율자 기억 폴더 이름(경로 이름)
NEW_KEY=$(echo "$NEW_HOME/$REPO" | sed 's#/#-#g')  # 예 /home/abc/police-model → -home-abc-police-model

step=${1:-}
case "$step" in
  speed)   # 복사 속도 실측(D2-0685 — 이전 당일): 약 2GB 한 파일 묶음
    t0=$(date +%s); "${RS[@]}" "$SRC_ROOT/$REPO/models/" "$NEW:$NEW_HOME/_speedtest/"; t1=$(date +%s)
    echo "약 $(du -sm "$SRC_ROOT/$REPO/models" | cut -f1) MB / $((t1-t0)) 초"; ssh "$NEW" "rm -rf $NEW_HOME/_speedtest" ;;
  precopy) # 미리 복사(이 서버를 쓰는 동안 — 몇 번 반복해도 됨)
    # ① 저장소 + 원천 보관소(하드 링크 공유 — 한 명령, 상대 경로 -R 로 같은 배치)
    "${RS[@]}" -R "${REPO_EXCL[@]}" "$SRC_ROOT/./$REPO" "$SRC_ROOT/./raw-data-agent" "$SRC_ROOT/./raw-data" "$NEW:$NEW_HOME/"
    # ② 캐시 — uv(환경 오프라인 재구축 재료), HF(인증 파일 빼고)
    "${RS[@]}" "$OLD_HOME/.cache/uv/" "$NEW:$NEW_HOME/.cache/uv/"
    "${RS[@]}" --exclude=token --exclude=stored_tokens --exclude=stored_tokens.lock \
      "$OLD_HOME/.cache/huggingface/" "$NEW:$NEW_HOME/.cache/huggingface/"
    # ③ uv 실행 파일(같은 판 0.13.1)·조율자 기억(새 경로 이름으로)
    "${RS[@]}" "$OLD_HOME/.local/bin/uv" "$OLD_HOME/.local/bin/uvx" "$NEW:$NEW_HOME/.local/bin/" || true
    "${RS[@]}" "$OLD_HOME/.claude/projects/$OLD_KEY/memory/" "$NEW:$NEW_HOME/.claude/projects/$NEW_KEY/memory/"
    # ④ (선택) /raid 원천 — 보관용, 사람 확인 §8 ⑤
    [ "${WITH_RAID:-0}" = 1 ] && "${RS[@]}" -R /raid/Research/dsm/./source "$NEW:$NEW_HOME/raid-dsm/" || true ;;
  freeze-check) # 동결 직전: 이 서버에서 도는 pmodel 일이 없어야 함(서빙 중인 vllm serve 는 건드리지 않음)
    if ps -eo args | grep -E "pmodel (run|decide)|pmodel_[a-z]+ " | grep -v grep; then echo "멈춤: 도는 pmodel 일이 있음"; exit 2; fi
    (cd "$SRC_ROOT/$REPO" && git status --short | grep -v '^??' && { echo "멈춤: 미커밋 변경"; exit 2; } || true)
    [ -s "$SRC_ROOT/$REPO/work/migration/status_S0.json" ] || { echo "멈춤: 기준 상태 S0 없음(work/migration/status_S0.json)"; exit 2; }
    date -u +%FT%TZ > "$SRC_ROOT/$REPO/work/migration/FREEZE_AT"; echo "동결 시각 기록: $(cat "$SRC_ROOT/$REPO/work/migration/FREEZE_AT")" ;;
  delta)   # 동결 뒤 바뀐 것만 — precopy 와 같은 명령을 한 번 더(--delete 는 쓰지 않음: 새 서버 쪽 새 파일 보호)
    "$0" precopy ;;
  verify-remote) # 새 서버에서(저장소 뿌리): 환경 재구축 → 기준 상태 대조
    cd "$NEW_HOME/$REPO"
    UV_OFFLINE=1 uv sync --frozen
    scripts/setup/train_hf_env.sh
    UV_OFFLINE=1 UV_PYTHON_INSTALL_DIR=envs/_python UV_PROJECT_ENVIRONMENT=envs/infer-vllm \
      uv sync --project containers/infer-vllm --frozen --no-install-project
    stat -c '%n %y' work/migration/FREEZE_AT output/_index* 2>/dev/null | head -3   # 시각 보존 표본(나노초까지 옛 서버와 같아야 함)
    .venv/bin/pmodel status --json > work/migration/status_S1.json
    python3 scripts/migrate/compare_status.py work/migration/status_S0.json work/migration/status_S1.json "$SRC_ROOT/$REPO" "$NEW_HOME/$REPO" ;;
  *) echo "단계: speed | precopy | freeze-check | delta | verify-remote"; exit 1 ;;
esac
