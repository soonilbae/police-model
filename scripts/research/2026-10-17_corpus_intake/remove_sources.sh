#!/usr/bin/env bash
# 새 AI Hub 6종의 원천(source/) 삭제 — 라벨 파일이 원천 본문을 전부 품고 있어 중복(스캔 2026-10-17, D2-0078).
# 사람이 직접 실행한다(에이전트의 자동 삭제는 거부됨). 복원: /DATA/raw-data 의 원천 zip + _intake/zip_manifest.jsonl + intake_aihub.py.
# 사용: bash scripts/research/2026-10-17_corpus_intake/remove_sources.sh [--dry-run]
set -euo pipefail
cd /DATA/police-model
DRY=${1:-}
declare -A FILES=(
  ["corpus/replay/전문분야_기술과학_한국어_멀티세션_데이터"]=54049
  ["corpus/replay/뉴스_기사_기계독해_데이터"]=8
  ["corpus/replay/국회_회의록_기반_지식검색_데이터"]=39633
  ["corpus/replay/대규모_구매도서_기반_한국어_말뭉치_데이터"]=151
  ["corpus/policecorpus/민간_민원_상담_LLM_사전학습_및_Instruction_Tuning_데이터"]=11033
  ["corpus/policecorpus/공공_민원_상담_LLM_사전학습_및_Instruction_Tuning_데이터"]=9132
)
declare -A BYTES=(
  ["corpus/replay/전문분야_기술과학_한국어_멀티세션_데이터"]=4805269434
  ["corpus/replay/뉴스_기사_기계독해_데이터"]=441105751
  ["corpus/replay/국회_회의록_기반_지식검색_데이터"]=189324045
  ["corpus/replay/대규모_구매도서_기반_한국어_말뭉치_데이터"]=32451834627
  ["corpus/policecorpus/민간_민원_상담_LLM_사전학습_및_Instruction_Tuning_데이터"]=36955882
  ["corpus/policecorpus/공공_민원_상담_LLM_사전학습_및_Instruction_Tuning_데이터"]=27017775
)
total=0
for d in "${!FILES[@]}"; do
  src="$d/source"
  [ -d "$src" ] || { echo "건너뜀(없음): $src"; continue; }
  n=$(find "$src" -type f | wc -l)
  if [ "$n" != "${FILES[$d]}" ]; then echo "중단: $src 파일 수 $n ≠ 기대 ${FILES[$d]} (스캔 뒤 바뀜?)"; exit 1; fi
  echo "삭제 대상: $src  (파일 $n, 바이트 ${BYTES[$d]})"
  if [ "$DRY" != "--dry-run" ]; then
    python3 - "$d" "${FILES[$d]}" "${BYTES[$d]}" <<'EOF'
import json, sys, time
d, n, b = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
rec = {"removed": "source/", "files": n, "bytes": b,
       "reason": "라벨 파일이 원천 본문을 전부 품고 있어 중복(사람 기준 2026-10-17; 스캔 work/research/2026-10-17_new_corpora_scan/scan.md (다))",
       "restore": "/DATA/raw-data 원천 zip(_intake/zip_manifest.jsonl kind=원천) + scripts/research/2026-10-17_corpus_intake/intake_aihub.py",
       "lost_only_in_source": "017 QA 없는 지문 66 · 023 의원ID 153 · 민원 consulting_length(파생값) · 029 없음",
       "decided_by": "사람 실행, 조율자 결정 D2-0078", "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
json.dump(rec, open(f"{d}/_intake/source_removed.json", "w"), ensure_ascii=False, indent=1)
EOF
    rm -rf "$src"
    echo "  삭제됨, 기록: $d/_intake/source_removed.json"
  fi
  total=$((total + BYTES[$d]))
done
echo "합계 바이트: $total (약 35.35 GiB)"
[ "$DRY" = "--dry-run" ] && echo "(dry-run: 아무것도 지우지 않음)"
exit 0
