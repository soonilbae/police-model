#!/usr/bin/env bash
# 2026-10-23 외부 평가 벤치 반입 — 실제 실행한 호출 기록(재현용). 게시판 22번, 사람 승인 D2-0168 ②(네트워크는 plan·download 단계만).
# 절차 docs/data/external-intake-procedure.md 를 그대로 따름 — 반입·검증 도구는 2026-10-18 것을 고치지 않고 재사용(--manifest 로 이번 계획 파일 지정).
# /DATA/raw-data-agent/<이름> 은 받은 뒤 읽기 전용(lock-raw), corpus 쪽은 하드 링크. /DATA/raw-data·/raid·/DATA/artifacts 는 건드리지 않음.
# 사용: run_all.sh <단계> ...   (단계: plan download report lock-raw inspect intake lock selftest — 실제 실행 순서. inspect 는 download 직후에도 한 번 돌림.
#   selftest 는 반입 도구(10-18 판, 그 뒤 수정 없음)의 합성 표본·음성 대조 재확인 — 이번에는 반입 뒤에 돌림(작은 원천 5개라 파일럿을 따로 두지 않음))
set -euo pipefail
S=/DATA/police-model/scripts/research/2026-10-23_eval_bench_intake
T=/DATA/police-model/scripts/research/2026-10-18_external_intake
V=/DATA/police-model/scripts/research/2026-10-17_corpus_intake
PY=/DATA/police-model/work/venvs/scan/bin/python          # parquet 읽기(pyarrow) — -I, 경로는 인자로
RAW=/DATA/raw-data-agent
MF=$RAW/manifest.eval-2026-10-23.json
C=/DATA/police-model/corpus/eval
W=/DATA/police-model/work/research/2026-10-23_eval_bench_intake
D=D2-0168
NAMES="kbl kcl kobbq KoSimpleQA IFEval-Ko"

# one <원본 이름> <목적지> [intake_hf.py 옵션...]
one() {
  local name="$1" dest="$2"; shift 2
  local t0=$SECONDS
  mkdir -p "$W/raw_check" "$W/timing"
  python3 -I "$T/raw_check.py" --raw-dir "$RAW/$name" --out "$W/raw_check/${name}_pre.json" --sha        # §1 시작 조건 + §5.6 전
  python3 -I "$T/intake_hf.py" --raw-root "$RAW" --dataset "$name" --dest "$dest" --link hard --decision "$D" --manifest "$MF" "$@"
  cp "$W/raw_check/${name}_pre.json" "$dest/_intake/raw_check_pre.json"
  $PY -I "$V/verify_intake.py" "$dest"                                                                  # §5.1~5.4
  $PY -I "$T/count_records.py" "$dest"                                                                  # §5.4 행 수·열 전수
  $PY -I "$T/check_generators.py" "$dest"                                                               # §5.5(평가 벤치는 참고 — 모델 필드 없음)
  python3 -I "$T/raw_check.py" --raw-dir "$RAW/$name" --out "$dest/_intake/raw_check_post.json" --sha \
          --compare "$dest/_intake/raw_check_pre.json"                                                  # §5.6 후
  python3 -I "$V/write_readme.py" "$dest"
  echo -e "$name\t$dest\ttotal_s=$((SECONDS-t0))\t$(du -sh --apparent-size "$dest" | cut -f1)\t$(date -Is)" | tee -a "$W/timing/timing.tsv"
}

for stage in "$@"; do case "$stage" in
plan)     python3 -I "$S/plan.py" --dest "$RAW" ;;                                              # 목록 API 만(네트워크)
download) python3 -I "$S/download.py" --dest "$RAW" >> "$RAW/_logs/download_eval_2026-10-23.log" 2>&1 ;;   # 네트워크
lock-raw) for n in $NAMES; do chmod -R a-w "$RAW/$n"; done ;;                                   # 받은 뒤 원본 읽기 전용
inspect)  mkdir -p "$W"; $PY -I "$S/inspect_benches.py" "$RAW" "$W/inspect.json" ;;            # 문항 수·KoSimpleQA 두 사본 대조
intake)
  one kbl "$C/KBL" --use-status "평가 전용" \
      --note "KBL = 지식 7과제 510 · 추론 4과제 288 · 변호사시험 4분야 2,658(2010~2025, 2025년분 150 은 논문 이후 추가 — 2025-05 커밋). benchmark_statistic.json 은 문항이 아닌 통계"
  one kcl "$C/KCL" --use-status "평가 전용" \
      --note "KCL = MCQA 283 · Essay 169(루브릭). v1 원본 보관소 사본(/raid/Research/dsm/source/question_answer/kcl/)의 parquet 2개는 이 판(bdfe4f5e)과 sha256 같음 — 대조만"
  one kobbq "$C/KoBBQ" --use-status "평가 전용(보조)" \
      --note "data/kobbq-evaluation-test.parquet(2,280) = 저자 평가용 표본, data/kobbq-all-test.parquet(76,568) = 전체 표본. 카드 「학습 데이터로 쓰지 말 것」"
  one KoSimpleQA "$C/kosimpleqa" --use-status "평가 전용" \
      --subset-exclude '^hf_bzantium/' --exclude-reason "대조 사본(HF bzantium — 정본은 저자 GitHub; 질문·답 1,000쌍 동일 확인)" \
      --subset-note '^updated_kosimpleqa_with_trans$=후속 판(938문항·영어 번역 동반 — 쓰임은 사람 확인)' \
      --note "정본 = 논문이 가리키는 저자 GitHub naver-ai/KoSimpleQA @1bdbb613 의 kosimpleqa.json(1,000). HF bzantium/KoSimpleQA @f066b879(NeMo-Skills 가 읽는 사본)와 질문·답 다중집합 동일 — 대조 사본은 원본에만 두고 corpus 에 들이지 않음"
  cp "$RAW/KoSimpleQA/hf_bzantium/README.md" "$C/kosimpleqa/_intake/README.hf_bzantium.card.md"   # 저자 GitHub README 는 142 B 라 HF 카드(필드 설명·논문 링크)를 함께 둠
  one IFEval-Ko "$C/koifeval" --use-status "평가 전용" \
      --note "IFEval-Ko 342문항(원 IFEval 에서 대소문자·알파벳 과제 등 제거). 프롬프트는 GPT-4o 번역 — 평가 전용 사용 여부 사람 확인(D2-0068 ②). ifeval_ko/*.py(lm-eval 채점 코드)는 반입하지 않음(실행 금지 — 평가 도구 계약 때 검토)" ;;
lock)  # D2-0105 ② 와 같은 규칙 — corpus 쪽 데이터 파일 쓰기 금지(하드 링크라 원본과 같은 inode)
  for d in KBL KCL KoBBQ kosimpleqa koifeval; do
    tail -n +2 "$C/$d/_intake/members.tsv" | cut -f1 | while IFS= read -r p; do chmod a-w "$C/$d/$p"; done
  done ;;
report) python3 -I "$S/manifest_md.py" "$RAW" ;;
selftest) bash "$T/selftest.sh" "$W/selftest" ;;                                         # 절차 §6.1 합성 표본 + 음성 대조(도구 불변 확인)                                                # MANIFEST.md 에 이번 절 덧붙임
*) echo "알 수 없는 단계: $stage" >&2; exit 2 ;;
esac; done
