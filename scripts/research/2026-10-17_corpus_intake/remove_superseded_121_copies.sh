#!/usr/bin/env bash
# 71748 전체판 반입 뒤 중복이 된 옛 부분 사본 2개 제거(사람 실행). 근거: work/research/2026-10-17_corpus_intake/121_subset_check.md
#   (RAG 119 파일 sha256 119/119 동일 = Other/RaG 데이터, RLHF 5 파일 sha256 5/5 동일 = 전체판 Validation). 복원: /DATA/raw-data 의 옛 디렉터리.
# 사용: bash scripts/research/2026-10-17_corpus_intake/remove_superseded_121_copies.sh [--dry-run]
set -euo pipefail
cd /DATA/police-model
DRY=${1:-}
NEW="corpus/aihub/한국어_성능이_개선된_초거대AI_언어모델_개발_및_데이터"
[ -d "$NEW/Other/RaG 데이터" ] || { echo "중단: 전체판 Other/RaG 데이터 가 없음"; exit 1; }
[ -f "$NEW/source/VS_02.RLHF데이터/RMdata.json" ] || { echo "중단: 전체판 RLHF Validation 원천이 없음"; exit 1; }
for d in "corpus/policecorpus/aihub_한국어_성능이_개선된_초거대AI_언어모델_개발_및_데이터_RAG" \
         "corpus/policecorpus/aihub_한국어_성능이_개선된_초거대AI_언어모델_개발_및_데이터_RLHF"; do
  [ -d "$d" ] || { echo "건너뜀(없음): $d"; continue; }
  echo "제거 대상: $d ($(du -sh "$d" | cut -f1), 파일 $(find "$d" -type f | wc -l))"
  if [ "$DRY" != "--dry-run" ]; then rm -rf "$d"; echo "  제거됨"; fi
done
[ "$DRY" = "--dry-run" ] && echo "(dry-run: 아무것도 지우지 않음)"
exit 0
