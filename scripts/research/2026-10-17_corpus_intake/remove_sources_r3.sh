#!/usr/bin/env bash
# 3차 반입(022·045·046·119)의 원천(source/) 삭제 후보 — 라벨이 원천 본문을 전부 품는 것만(D2-0078 ① 기준; 판정 work/research/2026-10-17_corpus_intake/r3_label_vs_source.md).
#   기본 대상: 022 요약문·레포트(원천 JSON 165,071개가 라벨 JSON 에 중첩 포함, 전수 일치).
#   선택 대상(--with-046): 046 공감형 대화 — 원천 TSV 425,367행 중 425,362행 일치, 5행만 라벨 쪽 오타·공백 차이(원천 본문은 라벨에 사실상 전부 있음). 엄격 기준에는 5행이 걸리므로 사람이 정한다.
#   제외: 045 지식검색 대화(원천 발화 27,498행의 본문이 라벨에서 교정되어 다름 — 원천이 교정 전 원문), 119 국가기록물(말뭉치 32,059문서 중 라벨 context 가 있는 것 911 뿐).
# 사람이 직접 실행한다(에이전트의 자동 삭제는 거부됨). 복원: /DATA/raw-data 의 원천 zip + _intake/zip_manifest.jsonl + intake_aihub.py.
# 사용: bash scripts/research/2026-10-17_corpus_intake/remove_sources_r3.sh [--dry-run] [--with-046]
set -euo pipefail
cd /DATA/police-model
DRY=0; WITH046=0
for a in "$@"; do case "$a" in --dry-run) DRY=1;; --with-046) WITH046=1;; *) echo "모르는 인자: $a"; exit 2;; esac; done
declare -A FILES=( ["corpus/aihub/요약문_및_레포트_생성_데이터"]=165071 )
declare -A BYTES=( ["corpus/aihub/요약문_및_레포트_생성_데이터"]=412106562 )
declare -A LOST=( ["corpus/aihub/요약문_및_레포트_생성_데이터"]="없음(원천 JSON 의 Meta(Acqusition)·Meta(Refine) 가 라벨 JSON 에 그대로 있음)" )
if [ "$WITH046" = 1 ]; then
  FILES["corpus/aihub/공감형_대화"]=28638; BYTES["corpus/aihub/공감형_대화"]=104573462
  LOST["corpus/aihub/공감형_대화"]="발화 5행의 원천 표기(라벨 쪽 오타·공백 차이) · 원천 열 utterance_type·regDate·updDate(본문 아님)"
fi
total=0
for d in "${!FILES[@]}"; do
  src="$d/source"
  [ -d "$src" ] || { echo "건너뜀(없음): $src"; continue; }
  n=$(find "$src" -type f | wc -l)
  if [ "$n" != "${FILES[$d]}" ]; then echo "중단: $src 파일 수 $n ≠ 기대 ${FILES[$d]} (반입 뒤 바뀜?)"; exit 1; fi
  echo "삭제 대상: $src  (파일 $n, 바이트 ${BYTES[$d]})"
  if [ "$DRY" != 1 ]; then
    python3 -I - "$d" "${FILES[$d]}" "${BYTES[$d]}" "${LOST[$d]}" <<'PY'
import json, sys, time
d, n, b, lost = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
rec = {"removed": "source/", "files": n, "bytes": b,
       "reason": "라벨 파일이 원천 본문을 전부 품고 있어 중복(사람 기준 2026-10-17; 판정 work/research/2026-10-17_corpus_intake/r3_label_vs_source.md)",
       "restore": "/DATA/raw-data 원천 zip(_intake/zip_manifest.jsonl kind=원천) + scripts/research/2026-10-17_corpus_intake/intake_aihub.py",
       "lost_only_in_source": lost, "decided_by": "사람 실행(remove_sources_r3.sh), 기준 D2-0078 ①", "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
json.dump(rec, open(f"{d}/_intake/source_removed.json", "w"), ensure_ascii=False, indent=1)
PY
    rm -rf "$src"
    echo "  삭제됨, 기록: $d/_intake/source_removed.json — 이어서 python3 -I scripts/research/2026-10-17_corpus_intake/verify_intake.py $d 로 확인"
  fi
  total=$((total + BYTES[$d]))
done
echo "합계 바이트: $total"
[ "$DRY" = 1 ] && echo "(dry-run: 아무것도 지우지 않음)"
exit 0
