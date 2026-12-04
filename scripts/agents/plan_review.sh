#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# 설계 방향 자동 리뷰 하네스 — 사람 지시 2026-12-04(장부 D2-0993): 「설계를 수립·갱신할 때, 선행연구 조사 결과에 대해 항상 리뷰」.
# 부르는 곳: ① Claude Code SubagentStop 훅(contract-designer·researcher 가 끝날 때 — .claude/settings.json)
#            ② 조율자 수동:  scripts/agents/plan_review.sh --manual "<검토 대상 한 줄>" [파일…]
# 하는 일: 작업트리에서 바뀐 설계 문서(docs/design·docs/plan·docs/research·docs/tools·recipes/·types.toml — 미커밋 변경 + 최근 커밋)를 모아
#   plan-reviewer(Codex gpt-6.2-astra, read-only 샌드박스)에게 지시서를 만들어 돌리고, 보고를 work/codex/plan-review/<UTC>/REPORT.md 에 남긴 뒤
#   끝 코드 2 + 표준 오류 요약으로 조율자를 깨운다(asyncRewake). 바뀐 설계 문서가 없으면 조용히 끝남(끝 코드 0).
# 환경 변수: PLAN_REVIEW_DRY=1 이면 지시서만 만들고 Codex 는 부르지 않음 · PLAN_REVIEW_SINCE=<커밋> 이면 그 커밋 이후의 커밋 변경도 포함(기본 HEAD~1).
set -uo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"; cd "$REPO"
TS="$(date -u +%Y%m%dT%H%M%SZ)"; OUT="$REPO/work/codex/plan-review/$TS"; mkdir -p "$OUT"
MODE=hook; DESC=""; FILES=()
if [ "${1:-}" = "--manual" ]; then MODE=manual; DESC="${2:-수동 리뷰}"; shift 2; FILES=("$@"); else
  INPUT="$(cat 2>/dev/null || true)"; printf '%s' "$INPUT" > "$OUT/hook-input.json"
  AGENT_TYPE="$(printf '%s' "$INPUT" | jq -r '.agent_type // .subagent_type // .agent_name // empty' 2>/dev/null)"
  case "${AGENT_TYPE:-}" in ""|contract-designer|researcher) ;; *) echo "설계자·조사자 아님($AGENT_TYPE) — 건너뜀" > "$OUT/skip"; exit 0;; esac
  DESC="${AGENT_TYPE:-설계·조사} 회차가 끝남"
fi
PAT='^(docs/design/|docs/plan/|docs/research/|docs/tools/|docs/decisions/|recipes/police/(recipe\.yaml|config\.yaml|config/|sources\.toml|gates\.toml)|packages/pmodel-core/src/pmodel_core/spec/types\.toml)'
if [ ${#FILES[@]} -eq 0 ]; then
  SINCE="${PLAN_REVIEW_SINCE:-HEAD~1}"
  mapfile -t FILES < <( { git status --porcelain=v1 | awk '{print $2}'; git diff --name-only "$SINCE"..HEAD 2>/dev/null; } | grep -E "$PAT" | grep -vE '^docs/plan/rebuild-plan\.md$' | sort -u )
fi
[ ${#FILES[@]} -gt 0 ] || { echo "바뀐 설계 문서 없음 — 건너뜀" > "$OUT/skip"; exit 0; }
printf '%s\n' "${FILES[@]}" > "$OUT/files.txt"
# 같은 변경 묶음은 한 번만(파일 목록 + 내용 지문)
SIG="$( { printf '%s\n' "${FILES[@]}"; for f in "${FILES[@]}"; do [ -f "$f" ] && sha256sum "$f"; done; } | sha256sum | cut -c1-16)"
LOCK="$REPO/work/codex/plan-review/.done-$SIG"; [ -e "$LOCK" ] && { echo "같은 변경 묶음($SIG)은 이미 리뷰함 — 건너뜀" > "$OUT/skip"; exit 0; }; : > "$LOCK"
BRIEF="$OUT/brief.md"
{
  echo "# 설계 방향 리뷰 지시서 — $TS ($MODE)"
  echo; echo "검토 대상: $DESC"
  echo; echo "## 바뀐 설계 문서(읽고 판단할 것 — 전체 파일은 저장소에서 직접 읽는다)"
  printf -- '- %s\n' "${FILES[@]}"
  echo; echo "## 변경 내용(미커밋 변경은 diff, 새 파일은 머리 200줄, 커밋된 변경은 최근 커밋 diff 요약)"
  for f in "${FILES[@]}"; do
    echo; echo "### $f"
    if git ls-files --error-unmatch "$f" >/dev/null 2>&1; then
      d="$(git diff -- "$f" | head -400)"; [ -n "$d" ] || d="$(git diff "${PLAN_REVIEW_SINCE:-HEAD~1}"..HEAD -- "$f" | head -400)"
      [ -n "$d" ] && printf '```diff\n%s\n```\n' "$d" || echo "(이 회차 변경 없음 — 참고용)"
    else
      printf '```\n%s\n```\n' "$(head -200 "$f")"
    fi
  done
  echo; echo "## 반드시 대조할 정본"
  echo "- 과제 목표·운영 원칙: AGENTS.md · docs/plan/rebuild-plan.md 머리 · docs/plan/2026-12-03_redesign-google-pipeline.md §10(확정 설계)"
  echo "- 선행 연구·공식 자료: docs/research/2026-12-03_gemma-finetuning-official.md · docs/research/2026-12-04_gemma-tuning-site-sections.md · 그 밖 docs/research/*.md 중 관련 것"
  echo "- 우리 실측: docs/plan/rebuild-plan.md 의 최근 D2 행 40개(tail), docs/decisions/open.md 의 열린 결정"
  echo; echo "## 산출"
  echo "역할 지침의 「보고 형식」대로 한국어로 표준 출력에만 쓴다. 파일을 만들거나 고치지 않는다."
} > "$BRIEF"
if [ "${PLAN_REVIEW_DRY:-0}" = 1 ]; then echo "[plan-review 건조] 지시서 $BRIEF (파일 ${#FILES[@]}개)" >&2; exit 0; fi
CODEX_SANDBOX=read-only "$REPO/scripts/agents/codex_role.sh" plan-reviewer "$BRIEF" "$REPO" > "$OUT/last-message.md" 2> "$OUT/stderr.log"; RC=$?
cp "$OUT/last-message.md" "$OUT/REPORT.md" 2>/dev/null
VERDICT="$(grep -m1 -oE '(승인|조건부 승인[^·\n]*|재검토 요청)' "$OUT/REPORT.md" 2>/dev/null | head -1)"
SUMMARY="[설계 방향 리뷰 plan-reviewer] $DESC — 판정: ${VERDICT:-판정 줄 없음(rc=$RC)} · 파일 ${#FILES[@]}개 → 보고서 $OUT/REPORT.md"
echo "$SUMMARY" >&2
exit 2
