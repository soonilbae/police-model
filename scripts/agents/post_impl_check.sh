#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# 구현 회차가 끝나면 자동으로 시험 점검 — Claude Code SubagentStop 훅(tool-builder·spine-builder)이 부른다 (사람 지시 2026-11-28, 장부 D2-0721).
# 입력: 훅이 주는 JSON(표준 입력). 하는 일:
#   A 구현 worktree(.claude/worktrees/agent-<id>)의 가지에서 master 대비 바뀐 파일을 보고, 바뀐 도구·패키지의 **기존 시험 묶음**을 그 worktree 에서 돈다(결정적 점검).
#   B test-engineer(Codex, scripts/agents/codex_role.sh)에게 「계약만 보고 음성 대조 시험을 쓰라」는 지시서를 자동 생성해 **master 에서 딴 시험자 worktree** 에서 돌린다
#     (구현 코드는 보여 주지 않음 — 바뀐 파일 이름·커밋 메시지·계약 절만 알림 → 구현↔시험 분리 유지).
#   C 통합 임시 worktree(구현 가지 + 시험자 가지 병합, 커밋 없음)에서 새 시험을 돌려 통과/실패를 잰다.
#   끝에 보고서(work/codex/hooks/<UTC>/REPORT.md)를 쓰고 **끝 코드 2 + 표준 오류 요약**으로 조율자(Claude)를 깨운다(asyncRewake).
# 구현 worktree 가 없거나 master 보다 앞선 커밋이 없으면 조용히 끝남(끝 코드 0). 환경 변수 POST_IMPL_SKIP_CODEX=1 이면 B·C 생략(A 만).
set -uo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"; cd "$REPO"
TS="$(date -u +%Y%m%dT%H%M%SZ)"; OUT="$REPO/work/codex/hooks/$TS"; mkdir -p "$OUT"
INPUT="$(cat)"; printf '%s' "$INPUT" > "$OUT/hook-input.json"
AGENT_ID="$(printf '%s' "$INPUT" | jq -r '.agent_id // .agentId // .subagent_id // empty' 2>/dev/null)"
AGENT_TYPE="$(printf '%s' "$INPUT" | jq -r '.agent_type // .subagent_type // .agent_name // empty' 2>/dev/null)"
case "${AGENT_TYPE:-}" in ""|tool-builder|spine-builder) ;; *) echo "구현자 아님($AGENT_TYPE) — 건너뜀" > "$OUT/skip"; exit 0;; esac
# 구현 worktree 찾기: id 로, 없으면 최근 10분 안에 바뀐 worktree 가운데 master 보다 앞선 것
WT=""
if [ -n "$AGENT_ID" ] && [ -d "$REPO/.claude/worktrees/agent-$AGENT_ID" ]; then WT="$REPO/.claude/worktrees/agent-$AGENT_ID"; fi
if [ -z "$WT" ]; then
  for d in $(ls -td "$REPO"/.claude/worktrees/agent-* 2>/dev/null); do
    b="$(git -C "$d" rev-parse --abbrev-ref HEAD 2>/dev/null)"; [ -n "$b" ] || continue
    gd="$(git -C "$d" rev-parse --git-dir 2>/dev/null)"; if [ "$(git rev-list --count master.."$b" 2>/dev/null)" -gt 0 ] && [ -n "$(find "$gd" -maxdepth 1 -mmin -30 2>/dev/null | head -1)" ]; then WT="$d"; break; fi
  done
fi
[ -n "$WT" ] || { echo "구현 worktree 없음(agent_id=${AGENT_ID:-없음}) — 건너뜀" > "$OUT/skip"; exit 0; }
BR="$(git -C "$WT" rev-parse --abbrev-ref HEAD)"
AHEAD="$(git rev-list --count master.."$BR")"
[ "$AHEAD" -gt 0 ] || { echo "가지 $BR 에 master 보다 앞선 커밋 없음 — 건너뜀" > "$OUT/skip"; exit 0; }
# 2026-11-28 D2-0774: 같은 가지·같은 머리 커밋은 한 번만(구현자가 두 번 알려 훅이 둘 돈 D2-0764 재발 방지)
HEADSHA="$(git -C "$WT" rev-parse HEAD)"; LOCK="$REPO/work/codex/hooks/.done-$BR-$HEADSHA"
[ -e "$LOCK" ] && { echo "가지 $BR 커밋 ${HEADSHA:0:7} 은 이미 점검함($LOCK) — 건너뜀" > "$OUT/skip"; exit 0; }
: > "$LOCK"
CHANGED="$(git diff --name-only master..."$BR")"; printf '%s\n' "$CHANGED" > "$OUT/changed-files.txt"
COMMITS="$(git log --format='%h %s' master.."$BR")"; printf '%s\n' "$COMMITS" > "$OUT/commits.txt"
TOOLS="$(printf '%s\n' "$CHANGED" | sed -n 's#^tools/\([^/]*\)/.*#\1#p' | sort -u)"
PKGS="$(printf '%s\n' "$CHANGED" | grep -q '^packages/pmodel-core/' && echo core || true)"
# 2026-11-28 D2-0774: .venv 의 editable 설치는 master 뿌리를 가리키므로, 작업 사본 코드를 시험하려면 바뀐 도구의 src 를 PYTHONPATH 앞에 둬야 함(CPT-fused 훅이 master 코드를 검사해 거짓 실패)
pp_for() { local root="$1" p=""; for t in $TOOLS; do [ -d "$root/tools/$t/src" ] && p="$p:$root/tools/$t/src"; done; [ -n "$PKGS" ] && p="$p:$root/packages/pmodel-core/src"; echo "${p#:}"; }
PY="$REPO/.venv/bin/python"
REPORT="$OUT/REPORT.md"
{
  echo "# 구현 뒤 자동 시험 점검 — $TS"
  echo; echo "- 구현 worktree: \`$WT\` · 가지 \`$BR\` · master 보다 앞선 커밋 $AHEAD"
  echo "- 바뀐 파일 $(printf '%s\n' "$CHANGED" | grep -c .)개 · 바뀐 도구: ${TOOLS:-없음} · 뼈대: ${PKGS:-변화 없음}"
  echo; echo "## 커밋"; printf '%s\n' "$COMMITS" | sed 's/^/- /'
  echo; echo "## A. 기존 시험 묶음(구현 worktree 에서, 결정적)"
} > "$REPORT"
A_FAIL=0
run_suite() { # $1 = 라벨, $2.. = pytest 경로(worktree 기준)
  local label="$1"; shift; local log="$OUT/pytest-$label.log"
  ( cd "$WT" && PYTHONPATH="$(pp_for "$WT")${PYTHONPATH:+:$PYTHONPATH}" CUDA_VISIBLE_DEVICES= UV_OFFLINE=1 timeout 5400 "$PY" -m pytest -q -p no:cacheprovider -m 'not gpu and not network' "$@" ) > "$log" 2>&1
  local rc=$?; local tail; tail="$(grep -E '^[0-9]+ (passed|failed)|passed|failed|error' "$log" | tail -1)"
  echo "- $label: $( [ $rc -eq 0 ] && echo 통과 || echo "**실패(끝 코드 $rc)**" ) — ${tail:-출력 없음} (\`$log\`)" >> "$REPORT"
  [ $rc -eq 0 ] || A_FAIL=$((A_FAIL+1))
}
for t in $TOOLS; do [ -d "$WT/tools/$t/tests" ] && run_suite "tools-$t" "tools/$t/tests"; done
[ -n "$PKGS" ] && run_suite "pmodel-core" packages/pmodel-core/tests --deselect packages/pmodel-core/tests/test_stage3_spine.py::test_existing_type_checks_unchanged_so_old_artifacts_stay_valid
[ -z "$TOOLS$PKGS" ] && echo "- 도구·뼈대 코드 변경 없음 — 기존 묶음 건너뜀" >> "$REPORT"
B_NOTE="생략"; C_NOTE="생략"
if [ "${POST_IMPL_SKIP_CODEX:-0}" != 1 ] && [ -n "$TOOLS$PKGS" ]; then
  TWT="$REPO/.claude/worktrees/tester-$TS"; TBR="tester-$TS"
  git worktree add -q -b "$TBR" "$TWT" master 2>>"$OUT/stderr.log" && cp "$REPO/pmodel.toml" "$TWT/pmodel.toml" 2>/dev/null
  for d in corpus output work; do [ -e "$TWT/$d" ] || ln -s "$REPO/$d" "$TWT/$d"; done
  BRIEF="$OUT/brief-test-engineer.md"
  {
    echo "## 할 일: 구현 회차 \`$BR\` 에 대한 독립 시험(계약만 보고 — 구현 코드 금지)"
    echo
    echo "구현자가 아래 커밋을 마쳤습니다. 당신은 **구현 코드를 보지 않고**(구현 worktree 경로는 주지 않음, master 에는 아직 병합되지 않음) 커밋 메시지가 가리키는 **계약 절(docs/tools/*.md)과 장부 행만** 읽고, 그 계약을 지키지 않으면 잡히는 시험(양성·음성 대조·골든 불변·규칙을 끄면 실패하는 대역)을 씁니다. 지금 이 worktree 는 master 그대로이므로 새 시험은 **구현이 병합되기 전까지 실패하는 것이 정상**입니다 — 실패 출력을 보고에 그대로 적되, 시험을 약하게 만들지 마세요."
    echo; echo "### 구현 커밋(메시지에 계약 절·장부 번호가 있음)"; printf '%s\n' "$COMMITS" | sed 's/^/- /'
    echo; echo "### 바뀐 파일 이름(내용은 보지 못함 — 어느 도구·시험 폴더가 대상인지 아는 용도)"; printf '%s\n' "$CHANGED" | sed 's/^/- /'
    echo; echo "### 할 일"
    echo "1. 커밋 메시지의 계약 절(예: ckpt.md §14.8 · mix.md §15.8)과 장부 행(D2-xxxx)을 읽고, 계약이 요구하는 동작·불변 조건·오류 코드를 목록으로 적습니다."
    echo "2. 바뀐 도구마다 \`tools/<도구>/tests/test_<주제>_contract.py\`(새 파일)에 시험을 씁니다: 양성 / 결과 불변(바이트·골든) 음성 / 규칙을 끄면 실패하는 음성 대조(몽키패치) / postcheck 재계산이 산출 조작을 잡는지(자기 인증 금지). 가짜 작은 fixture 만 쓰고 실제 모델·GPU·네트워크·pmodel run 은 쓰지 않습니다."
    echo "3. 기존 시험 묶음은 고치지 않습니다. 시험만 커밋합니다: \`git add tools/*/tests packages/*/tests\` 뒤 커밋(메시지 「시험: <계약 절> 독립 시험 — 구현 전 작성」)."
    echo "4. 보고: 계약 요구 목록, 쓴 시험 파일·함수 수, 지금(master) 실행 결과(실패가 정상), 구현에 묻고 싶은 모호한 계약 문장."
  } > "$BRIEF"
  ( cd "$REPO" && CODEX_SANDBOX=workspace-write timeout 5400 scripts/agents/codex_role.sh test-engineer "$BRIEF" "$TWT" ) > "$OUT/test-engineer-last.md" 2>>"$OUT/stderr.log"
  B_RC=$?
  T_AHEAD="$(git rev-list --count master.."$TBR" 2>/dev/null || echo 0)"
  B_NOTE="Codex test-engineer 끝 코드 $B_RC · 시험자 가지 \`$TBR\` 커밋 $T_AHEAD (\`$OUT/test-engineer-last.md\`)"
  if [ "$T_AHEAD" -gt 0 ]; then
    IWT="$REPO/.claude/worktrees/integ-$TS"
    git worktree add -q --detach "$IWT" "$BR" 2>>"$OUT/stderr.log" && cp "$REPO/pmodel.toml" "$IWT/pmodel.toml" 2>/dev/null
    for d in corpus output work; do [ -e "$IWT/$d" ] || ln -s "$REPO/$d" "$IWT/$d"; done
    if git -C "$IWT" merge --no-commit --no-ff "$TBR" >> "$OUT/stderr.log" 2>&1; then
      NEWT="$(git diff --name-only --diff-filter=AM master..."$TBR" | grep -E '^(tools|packages)/.*/tests/.*\.py$' | tr '\n' ' ')"
      # 2026-11-29 D2-0791: 새 시험을 시험 뿌리(tools/<t>/tests · packages/<p>/tests)마다 따로 돌림 — 한 번에 돌리면 서로 다른 conftest 가 같은 모듈 이름으로 충돌(ImportError)
      : > "$OUT/pytest-integ-new-tests.log"; C_RC=0
      for root in $(printf '%s\n' $NEWT | sed -E 's#^((tools|packages)/[^/]+/tests)/.*#\1#' | sort -u); do
        files="$(printf '%s\n' $NEWT | grep "^$root/" | tr '\n' ' ')"
        echo "### $root" >> "$OUT/pytest-integ-new-tests.log"
        ( cd "$IWT" && PYTHONPATH="$(pp_for "$IWT")${PYTHONPATH:+:$PYTHONPATH}" CUDA_VISIBLE_DEVICES= UV_OFFLINE=1 timeout 2400 "$PY" -m pytest -q -p no:cacheprovider -m 'not gpu and not network' $files ) >> "$OUT/pytest-integ-new-tests.log" 2>&1 || C_RC=$?
      done
      C_TAIL="$(grep -E 'passed|failed|error' "$OUT/pytest-integ-new-tests.log" | paste -sd ' ')"
      C_NOTE="구현 + 새 시험 통합: $( [ $C_RC -eq 0 ] && echo 통과 || echo "**실패(끝 코드 $C_RC)**" ) — ${C_TAIL:-출력 없음} (\`$OUT/pytest-integ-new-tests.log\`)"
    else
      C_NOTE="**구현 가지와 시험자 가지 병합 충돌** — 조율자가 직접 풀어야 함(\`$OUT/stderr.log\`)"; C_RC=1
    fi
    git -C "$IWT" merge --abort 2>/dev/null; git worktree remove --force "$IWT" 2>/dev/null
  else
    C_NOTE="시험자 커밋 없음 — 통합 점검 생략"; C_RC=1
  fi
  git worktree remove --force "$TWT" 2>/dev/null   # 가지 $TBR 는 남김(조율자 병합용)
fi
{
  echo; echo "## B. 독립 시험 작성(Codex test-engineer, 계약만 보고)"; echo "- $B_NOTE"
  echo; echo "## C. 구현 + 새 시험 통합 점검"; echo "- $C_NOTE"
  echo; echo "## 조율자 다음 일"
  echo "- A 실패 $A_FAIL 묶음 → 구현자에게 되돌림 / 통과면 시험자 가지를 구현 가지와 함께 병합(\`git merge $BR\` → \`git merge tester-$TS\`) → 장부 행."
} >> "$REPORT"
SUMMARY="[구현 뒤 자동 점검] 가지 $BR: 기존 묶음 실패 $A_FAIL · ${B_NOTE%% (*} · ${C_NOTE%% (*} → 보고서 $REPORT"
echo "$SUMMARY" >&2
exit 2
