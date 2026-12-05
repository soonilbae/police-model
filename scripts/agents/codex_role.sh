#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Codex CLI 로 역할 에이전트를 돌린다 — 사람 결정 D2-0719(2026-11-28): test-engineer = Codex gpt-6.2-astra · data-engineer = Codex gpt-6.2-sol(카탈로그 최신 — D2-0720; 모델 이름은 `codex debug models` 로 확인).
# 조율자(Claude Code 세션)가 지시서를 쓰고 이 스크립트로 띄운다. Claude 정의(.claude/agents/<role>.md)의 본문을 역할 지침으로 그대로 앞에 붙이고,
# 공통 금지 규칙(봉인 평가·기출 글·GPU·pmodel run/decide·API 키·봉인 도구)을 더한 뒤 지시서를 이어 붙여 `codex exec` 에 넘긴다.
# 쓰는 법:  scripts/agents/codex_role.sh <role> <지시서.md> [작업 디렉터리(기본 저장소 뿌리 — worktree 경로 권장)]
#   환경 변수: CODEX_MODEL(역할 기본 모델 덮어쓰기) · CODEX_SANDBOX(read-only | workspace-write(기본) | danger-full-access)
# 산출: work/codex/<role>/<UTC 시각>/{prompt.md, events.jsonl, last-message.md, stderr.log} — 마지막 메시지를 표준 출력에도 낸다.
# Codex 는 작업 디렉터리의 AGENTS.md 를 스스로 읽는다(저장소 운영 규칙이 함께 적용됨). 네트워크는 Codex 샌드박스 기본값(차단)을 따른다.
# 웹 검색: ROLE_SEARCH 에 든 역할(plan-reviewer — 사람 지시 D2-1173, 2026-12-05)은 `codex --search` 로 띄워 선행 연구를 인터넷에서 찾게 한다. CODEX_SEARCH=1|0 으로 덮어쓰기.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; REPO="$(cd "$HERE/../.." && pwd)"
ROLE="${1:?역할 이름(test-engineer | data-engineer | …)}"; BRIEF="${2:?지시서 파일}"; DIR="${3:-$REPO}"
SANDBOX="${CODEX_SANDBOX:-workspace-write}"
declare -A ROLE_MODEL=( [test-engineer]=gpt-6.2-astra [data-engineer]=gpt-6.2-sol [plan-reviewer]=gpt-6.2-astra [inspector]=gpt-6.2-astra )   # plan-reviewer: 사람 결정 D2-0993(2026-12-04)
declare -A ROLE_SEARCH=( [plan-reviewer]=1 )   # 사람 지시 D2-1173: plan-reviewer 인터넷(웹 검색) 허용
SEARCH="${CODEX_SEARCH:-${ROLE_SEARCH[$ROLE]:-0}}"; SEARCH_FLAG=(); [ "$SEARCH" = 1 ] && SEARCH_FLAG=(--search)
MODEL="${CODEX_MODEL:-${ROLE_MODEL[$ROLE]:-}}"
[ -n "$MODEL" ] || { echo "역할 $ROLE 의 기본 모델이 없습니다 — CODEX_MODEL=<모델> 로 지정하세요." >&2; exit 2; }
DEF="$REPO/.claude/agents/$ROLE.md"; [ -f "$DEF" ] || { echo "역할 정의 없음: $DEF" >&2; exit 2; }
[ -f "$BRIEF" ] || { echo "지시서 없음: $BRIEF" >&2; exit 2; }
command -v codex >/dev/null || { echo "codex 명령이 없습니다(~/.local/bin/codex)." >&2; exit 3; }
OUT="$REPO/work/codex/$ROLE/$(date -u +%Y%m%dT%H%M%SZ)-$$"; mkdir -p "$OUT"   # 끝 -$$: 같은 초에 둘 띄워도 폴더가 겹치지 않게(D2-1181)
{
  echo "# 역할: $ROLE (Codex $MODEL — 조율자 지시서로 한 회차만 수행)"
  echo
  echo "모든 보고·문서·커밋 메시지는 한국어로 씁니다(고유 이름·식별자만 영어). 지시서 밖의 일은 하지 않고 보고에 추천으로만 적습니다. 끝나면 보고하고 멈춥니다."
  echo
  echo "## 공통 금지(사람 규칙 — 어기면 안 됨)"
  echo "- 봉인 평가 몫(2026 최종 418·2022~25 최종 996·봉인 보조 1,000)과 개발 기출 299·505 문항의 글을 읽지 않습니다. 2026 경찰시험 기출 본문을 보고·로그·시험 고정값에 넣지 않습니다(겹침은 수·길이만)."
  echo "- GPU 실행·원격 모델 호출·\`pmodel run\`·\`pmodel decide\` 를 하지 않습니다(조율자 몫). \`pmodel status --stage <단계>\`·\`pmodel show\` 는 읽기용으로 허용. 전체 \`pmodel status\`·\`pmodel next\` 는 2시간 걸리니 돌리지 않습니다."
  echo "- API 키·\`.env\` 값을 읽거나 출력하지 않습니다. 원천 보관소·\`corpus/\`·\`output/\`·v1(\`dsm/\`)은 읽기 전용입니다. \`pmodel.toml\` 을 지우거나 옮기지 않습니다."
  echo "- 봉인 도구(pbench·derive·ckpt) 코드와 \`recipes/\`·\`types.toml\`·설계 문서는 고치지 않습니다(역할 본문의 「손대지 않는 것」 포함)."
  echo "- 시험은 \`CUDA_VISIBLE_DEVICES= uv run --offline pytest -q -m 'not gpu and not network' …\` 로. 신뢰하지 않는 데이터를 읽는 파이썬은 \`python -I\`."
  echo "- 커밋은 지시서가 허락할 때만, 자기 파일만 \`git add\`: \`git -c user.name=soonil -c user.email=soonil.bae@gmail.com commit\`, 메시지 끝 빈 줄 + \`Co-Authored-By: Codex $MODEL <noreply@openai.com>\`."
  echo
  echo "## 역할 지침(.claude/agents/$ROLE.md 본문 그대로)"
  awk 'BEGIN{c=0} /^---[[:space:]]*$/{c++; next} c>=2' "$DEF"
  echo
  echo "## 이번 회차 지시서 ($(basename "$BRIEF"))"
  cat "$BRIEF"
} > "$OUT/prompt.md"
# worktree 이면 .git 이 파일(gitdir: …)이라 색인이 작업 디렉터리 밖에 있음 → 그 gitdir 과 공용 .git 을 쓰기 가능으로 더함(커밋이 되게 — 2026-11-28 훅 첫·둘째 실행 교훈)
ADD_DIRS=()
# 작업 디렉터리가 git 저장소가 아니면(inspector 의 빈 폴더 — AGENTS.md·key.json 노출 줄임) Codex 가 거부하므로 검사 건너뛰기(D2-1181)
git -C "$DIR" rev-parse --is-inside-work-tree >/dev/null 2>&1 || ADD_DIRS+=(--skip-git-repo-check)
if [ -f "$DIR/.git" ]; then
  GD="$(sed -n 's/^gitdir: //p' "$DIR/.git")"; [ -n "$GD" ] && ADD_DIRS+=(--add-dir "$GD")
  CD="$(git -C "$DIR" rev-parse --path-format=absolute --git-common-dir 2>/dev/null)"; [ -n "$CD" ] && ADD_DIRS+=(--add-dir "$CD")
fi
echo "[codex_role] role=$ROLE model=$MODEL search=$SEARCH dir=$DIR sandbox=$SANDBOX add_dirs=${ADD_DIRS[*]:-없음} out=$OUT" >&2
set +e
codex "${SEARCH_FLAG[@]}" exec -m "$MODEL" -C "$DIR" --sandbox "$SANDBOX" "${ADD_DIRS[@]}" --json -o "$OUT/last-message.md" - < "$OUT/prompt.md" > "$OUT/events.jsonl" 2> "$OUT/stderr.log"
rc=$?
set -e
echo "exit=$rc" > "$OUT/exit"
if [ -s "$OUT/last-message.md" ]; then cat "$OUT/last-message.md"; else echo "(마지막 메시지 없음 — $OUT/stderr.log 확인)" >&2; tail -20 "$OUT/stderr.log" >&2; fi
exit $rc
