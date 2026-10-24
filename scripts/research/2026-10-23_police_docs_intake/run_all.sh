#!/usr/bin/env bash
# 2026-10-23 게시판 21·23번 — 경찰시험 기출·경찰백서·죄명 예규·경찰 학술지 반입의 실제 호출 기록(저장소 루트 기준, 반입 파일 밖에서 실행).
# 원본(읽기 전용 원본 보관소 /raid/Research/dsm/source, D2-0154 ③)은 읽기만. 목적지가 비어 있지 않으면 copy_intake.py 가 거부한다.
# 단계: overlap(KCI 겹침 측정 — 읽기만) → polqa · whitepaper · directive · journal(겹치지 않는 몫만) → census(기출) → check
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); root=$(cd "$here/../../.." && pwd)
SRC=/raid/Research/dsm/source; V1=/DATA/artifacts/raw; C=$root/corpus; W=$root/work/research/2026-10-23_police_docs_intake
SCANPY=$root/work/venvs/scan/bin/python   # PyMuPDF(fitz) — KCI 겹침 측정만
R() { python3 -I -c "import os,sys,unicodedata as u;d=sys.argv[1];print([os.path.join(d,e) for e in os.listdir(d) if u.normalize('NFC',e)==sys.argv[2]][0])" "$1" "$2"; }
step=${1:-all}
if [[ $step == overlap || $step == all ]]; then
  "$SCANPY" -I "$here/kci_overlap.py" "$SRC/plain_text" "$C/policecorpus/data/corpus.sqlite" "$C/policecorpus/data/pdf/kci" "$W/kci_overlap" \
    치안정책연구 형사정책연구원_논문 형사정책연구원_보고서 경찰학연구_논문
  python3 -I "$here/overlap_lists.py" "$W/kci_overlap/kci_overlap.tsv" "$W/kci_overlap"
  "$SCANPY" -I "$here/none_check.py" "$W/kci_overlap/kci_overlap.tsv" "$SRC/plain_text" "$C/policecorpus/data/corpus.sqlite" "$W/kci_overlap/none_check.tsv"
fi
if [[ $step == polqa || $step == all ]]; then
  mkdir -p "$C/polqa"
  python3 -I "$here/copy_intake.py" --dest "$C/polqa" \
    --spec "$(R "$SRC/etc" 경찰시험)=경찰시험=etc/경찰시험" --spec "$(R "$SRC/etc" 경찰시험_held-out)=경찰시험_held-out=etc/경찰시험_held-out" \
    --origin-jsonl "$V1/police_exams/origin.jsonl" --origin-jsonl "$V1/held_out_exams/origin.jsonl" \
    --skip 'polqa_raw_normalized\.jsonl$=v1 정규화 사본(origin.jsonl role normalized_view) — 원본 아님, 행 수 대조에만 읽음' \
    --manifest "$here/manifests/polqa.json"
  (cd "$C/polqa" && sha256sum --quiet -c _intake/sha256sums.txt)
fi
if [[ $step == census || $step == polqa || $step == all ]]; then
  python3 -I "$here/polqa_census.py" "$C/polqa" "$C/polqa/_intake/census" --normalized-view "$(R "$SRC/etc" 경찰시험)/polqa_raw_normalized.jsonl"
fi
if [[ $step == whitepaper || $step == all ]]; then
  mkdir -p "$C/policecorpus/whitepaper"
  python3 -I "$here/copy_intake.py" --dest "$C/policecorpus/whitepaper" --spec "$(R "$SRC/etc" 경찰백서2024)=경찰백서2024=etc/경찰백서2024" \
    --origin-jsonl "$V1/police_whitepaper/origin.jsonl" --manifest "$here/manifests/whitepaper.json"
  (cd "$C/policecorpus/whitepaper" && sha256sum --quiet -c _intake/sha256sums.txt)
fi
if [[ $step == directive || $step == all ]]; then
  mkdir -p "$C/policecorpus/directive"
  python3 -I "$here/copy_intake.py" --dest "$C/policecorpus/directive" \
    --spec "$(R "$SRC/etc" 죄명에_관한_예규)=죄명에_관한_예규=etc/죄명에_관한_예규" --spec "$(R "$SRC/etc" 죄명표예규)=죄명표예규=etc/죄명표예규" \
    --origin-jsonl "$V1/offense_code_directive/origin.jsonl" \
    --skip '\.md$=본문 PDF 의 전사본(v1 origin.jsonl role blocked_non_canonical) — 원본 아님' --manifest "$here/manifests/directive.json"
  (cd "$C/policecorpus/directive" && sha256sum --quiet -c _intake/sha256sums.txt)
fi
if [[ $step == journal || $step == all ]]; then
  J=$C/policecorpus/journal; mkdir -p "$J"
  python3 -I "$here/copy_intake.py" --dest "$J" \
    --spec "$SRC/plain_text/치안정책연구=치안정책연구=plain_text/치안정책연구" \
    --spec "$SRC/plain_text/형사정책연구원_논문=형사정책연구원_논문=plain_text/형사정책연구원_논문" \
    --spec "$SRC/plain_text/형사정책연구원_보고서=형사정책연구원_보고서=plain_text/형사정책연구원_보고서" \
    --spec "$SRC/plain_text/경찰학연구_논문=경찰학연구_논문=plain_text/경찰학연구_논문" \
    --origin-jsonl "$V1/academic_papers/origin.jsonl" \
    --include-list "$W/kci_overlap/import_list.txt" --include-reason 'KCI 에 같은 논문 원문이 있음 — CPT 에서 KCI 쪽만 씀(D2-0162 ⑤, _intake/kci_overlap.tsv)' \
    --manifest "$here/manifests/journal.json"
  cp "$W/kci_overlap/"{kci_overlap.tsv,kci_overlap_summary.json,import_list.txt,overlap_list.tsv,non_overlap_list.tsv,overlap_lists_summary.json,none_check.tsv} "$J/_intake/"
  (cd "$J" && sha256sum --quiet -c _intake/sha256sums.txt)
fi
if [[ $step == check || $step == all ]]; then
  find "$C/polqa" "$C/policecorpus/whitepaper" "$C/policecorpus/directive" "$C/policecorpus/journal" -type f -not -path '*/_intake/*' -perm /222 | wc -l | sed 's/^/writable data files: /'
  find "$C" \( -iname '*.zip' -o -iname '*.gz' -o -iname '*.tgz' -o -iname '*.tar' -o -iname '*.7z' -o -iname '*.bz2' -o -iname '*.xz' -o -iname '*.zst' -o -iname '*.rar' \) | wc -l | sed 's/^/archives in corpus: /'
fi
