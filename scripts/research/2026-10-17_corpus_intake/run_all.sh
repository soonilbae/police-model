#!/usr/bin/env bash
# 2026-10-17 AI Hub 6종 반입 — 실제 실행한 호출 기록(재현용). raw-data 는 읽기 전용. 스크립트 디렉터리 밖(scratchpad)에서 실행했다.
set -euo pipefail
S=/DATA/police-model/scripts/research/2026-10-17_corpus_intake
RAW=/DATA/raw-data
C=/DATA/police-model/corpus
intake() { python3 -I "$S/intake_aihub.py" --raw-root "$RAW" --dataset "$1" --dest "$2" "${@:3}"; }
intake "009.전문분야_기술과학_한국어 멀티세션 데이터"      "$C/replay/전문분야_기술과학_한국어_멀티세션_데이터"      --label-layout flat
intake "017.뉴스 기사 기계독해 데이터"                    "$C/replay/뉴스_기사_기계독해_데이터"                    --label-layout flat
intake "023.국회 회의록 기반 지식검색 데이터"             "$C/replay/국회_회의록_기반_지식검색_데이터"             --label-layout flat --sublabel flat
intake "029.대규모 구매도서 기반 한국어 말뭉치 데이터"     "$C/replay/대규모_구매도서_기반_한국어_말뭉치_데이터"     --label-layout perzip
intake "23.민간 민원 상담 LLM 사전학습 및 Instruction Tuning 데이터" "$C/policecorpus/민간_민원_상담_LLM_사전학습_및_Instruction_Tuning_데이터" --label-layout flat
intake "24.공공 민원 상담 LLM 사전학습 및 Instruction Tuning 데이터" "$C/policecorpus/공공_민원_상담_LLM_사전학습_및_Instruction_Tuning_데이터" --label-layout flat
# 2차(같은 날): 121 전체판 — 말뭉치 원천은 루트의 zip 단위 디렉터리, Other 는 내부 구조 보존, 디렉터리 이름에서 ".한국어말뭉치데이터_" 토큰 제거
intake "121.한국어 성능이 개선된 초거대AI 언어모델 개발 및 데이터" "$C/aihub/한국어_성능이_개선된_초거대AI_언어모델_개발_및_데이터" \
       --label-layout flat --stem-sub '\.한국어말뭉치데이터_' '_' --root-source-pattern '^[TV]S_01' --keep-tree-pattern '^Other$'
for d in "$C"/replay/{전문분야_기술과학_한국어_멀티세션_데이터,뉴스_기사_기계독해_데이터,국회_회의록_기반_지식검색_데이터,대규모_구매도서_기반_한국어_말뭉치_데이터} \
         "$C"/policecorpus/{민간,공공}_민원_상담_LLM_사전학습_및_Instruction_Tuning_데이터 \
         "$C"/aihub/한국어_성능이_개선된_초거대AI_언어모델_개발_및_데이터; do
  python3 -I "$S/verify_intake.py" "$d" || echo "검증 실패: $d"
  python3 -I "$S/write_readme.py" "$d"
done
# 121 부분 사본 대조·RLHF 원천↔라벨 중복 판정(읽기만) → work/research/2026-10-17_corpus_intake/
python3 -I "$S/check_121_subset.py" --full "$C/aihub/한국어_성능이_개선된_초거대AI_언어모델_개발_및_데이터" \
    --rag "$C/policecorpus/aihub_한국어_성능이_개선된_초거대AI_언어모델_개발_및_데이터_RAG" \
    --rlhf "$C/policecorpus/aihub_한국어_성능이_개선된_초거대AI_언어모델_개발_및_데이터_RLHF" \
    --out /DATA/police-model/work/research/2026-10-17_corpus_intake
python3 -I "$S/check_121_rlhf_dup.py" --full "$C/aihub/한국어_성능이_개선된_초거대AI_언어모델_개발_및_데이터" --out /DATA/police-model/work/research/2026-10-17_corpus_intake
python3 -I "$S/write_report.py" /DATA/police-model/docs/data/corpus-intake-2026-10-17.md
