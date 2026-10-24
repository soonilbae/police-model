#!/usr/bin/env bash
# 2026-10-18 외부 공개 데이터 반입 — 실제 실행한 호출 기록(재현용, 절차 docs/data/external-intake-procedure.md, 결정 D2-0103).
# /DATA/raw-data-agent 는 읽기만(하드 링크), /DATA/raw-data 는 건드리지 않음. 스크립트 디렉터리·원본 디렉터리 밖(scratchpad)에서 실행.
# 사용: run_all.sh selftest | regress | <단계> ...   (단계: dolly small smoltalk2 big-pilot big recheck-gen lock report — 아래 순서가 실제 실행 순서, 원칙 10)
set -euo pipefail
T=/DATA/police-model/scripts/research/2026-10-18_external_intake
V=/DATA/police-model/scripts/research/2026-10-17_corpus_intake
PY=/DATA/police-model/work/venvs/scan/bin/python          # parquet 읽기(pyarrow) — -I, 경로는 인자로
RAW=/DATA/raw-data-agent
C=/DATA/police-model/corpus
W=/DATA/police-model/work/research/2026-10-18_external_intake
D=D2-0103

# one <이름> <목적지> <금지모델확인 yes|no> [intake_hf.py 옵션...]
one() {
  local name="$1" dest="$2" gen="$3"; shift 3
  local t0=$SECONDS
  mkdir -p "$W/raw_check" "$W/timing"
  python3 -I "$T/raw_check.py" --raw-dir "$RAW/$name" --out "$W/raw_check/${name}_pre.json" --sha        # §1 시작 조건 + §5.6 전
  python3 -I "$T/intake_hf.py" --raw-root "$RAW" --dataset "$name" --dest "$dest" --link hard --decision "$D" "$@"
  cp "$W/raw_check/${name}_pre.json" "$dest/_intake/raw_check_pre.json"
  local t1=$SECONDS
  $PY -I "$V/verify_intake.py" "$dest"                                                                  # §5.1~5.4
  $PY -I "$T/count_records.py" "$dest"                                                                  # §5.4 행 수·열 전수
  if [ "$gen" = yes ]; then $PY -I "$T/check_generators.py" "$dest"; fi                                 # §5.5
  python3 -I "$T/raw_check.py" --raw-dir "$RAW/$name" --out "$dest/_intake/raw_check_post.json" --sha \
          --compare "$dest/_intake/raw_check_pre.json"                                                  # §5.6 후
  python3 -I "$V/write_readme.py" "$dest"
  echo -e "$name\t$dest\tintake_s=$((t1-t0))\ttotal_s=$((SECONDS-t0))\t$(du -sh --apparent-size "$dest" | cut -f1)\t$(date -Is)" | tee -a "$W/timing/timing.tsv"
}

for stage in "$@"; do case "$stage" in
selftest) bash "$T/selftest.sh" "$W/selftest" ;;                    # §6.1 합성 표본 + 음성 대조
regress)  bash "$T/regress_aihub_verify.sh" ;;                      # verify_intake.py 확장 회귀(AI Hub 목적지 전부)
dolly)                                                              # §6.2 실제 원천 하나
  one databricks-dolly-15k "$C/instruct/databricks-dolly-15k" yes --use-status 사용 ;;
small)                                                              # §6.3 나머지 작은 것
  one oasst2 "$C/instruct/oasst2" yes --use-status 사용 --prefer parquet \
      --note "jsonl.gz 6개(2023-11-05_oasst2_{all,ready,prompts,spam}.messages·{all,ready}.trees)는 parquet 우선 규칙(절차 §2)으로 건너뜀 — parquet(train/validation)은 ready 트리의 메시지. all·spam·prompts·trees 꼴이 필요하면 원본에서"
  one aya_dataset "$C/instruct/aya_dataset" yes --use-status 사용
  one SQuARe "$C/safety/SQuARe" yes --use-status 사용
  one Nemotron-Safety-Guard-Dataset-v3 "$C/safety/Nemotron-Safety-Guard-Dataset-v3" yes --use-status 사용 \
      --note "ko/ 만 내려받음(다국어 adapted_samples.zip 없음)"
  one Magpie-Ko-Qwen2.5-Reasoning-Raw "$C/instruct/Magpie-Ko-Qwen2.5-Reasoning-Raw" yes --use-status 사용 \
      --note "배포 의무: 학습 모델 배포 시 「Built with Qwen」 표기(답 Qwen2.5-72B-Instruct, Qwen License §4(b); _intake/QWEN2.5-72B-LICENSE.txt) — $D ④"
  one YiSang-STEM_Code-Unfiltered "$C/instruct/YiSang-STEM_Code-Unfiltered" yes --use-status 사용 \
      --note "YiSang 은 STEM·Code 판만 사용($D ②). 라이선스 카드 Apache-2.0 / 논문 MIT 불일치 — 원천 등록 때 더 엄한 쪽으로(절차 §7.1)"
  one YiSang-HighQuality "$C/instruct/YiSang-HighQuality" yes --use-status "등록만(하위셋 분리 불가)" \
      --note "하위셋(OpenThought/Code/Science/Exams) 표시 열이 없어 시험 크롤·Gemini 번역분을 분리할 수 없음 → 등록만, 학습 사용 안 함($D ②)" ;;
smoltalk2)                                                          # §6.3 마지막 — small 실행 중 12:41 에 다른 작업자가 intake_hf.py 를 덮어써 멈춤, 도구 복원 뒤 같은 명령으로 따로 실행
  one smoltalk2 "$C/instruct/smoltalk2_qwen3" yes --use-status 사용 \
      --subset-exclude '^SFT/(multi_turn_reasoning_if_think|smoltalk_multilingual8_Qwen3_32B_think|LongAlign_64k_Qwen3_32B_yarn_131k_think)$' \
      --exclude-reason "질문 출처 금지 모델(D2-0103 ③)" \
      --subset-note '^SFT/smoltalk_multilingual_8languages_lang_5_no_think$=등록만(라이선스 불명)' \
      --note "사용 하위셋 5개: SFT/aya_dataset_Qwen3_32B_think · SFT/smoltalk_everyday_convs_reasoning_Qwen3_32B_think · SFT/smoltalk_systemchats_Qwen3_32B_think · SFT/table_gpt_Qwen3_32B_think · Preference/tulu_3_8b_pref_mix_Qwen3_32B_Qwen3_0.6B_think($D ③)" \
      --note "SFT/smoltalk_multilingual_8languages_lang_5_no_think 는 반입하되 등록만(라이선스 불명 — 카드 Apache 목록에 없음, Qwen 버전 미표기)" ;;
big-pilot)                                                          # §6.4 큰 것 파일럿(파일 2개) → 소요·디스크 외삽
  for x in "fineweb-2:replay" "finemath:replay" "fineweb-edu:replay" "stack-edu:replay"; do
    n=${x%%:*}; rm -rf "$W/pilot/$n"
    one "$n" "$W/pilot/$n" no --use-status 파일럿 --limit-files 2
  done ;;
big)
  one fineweb-2 "$C/replay/fineweb-2_kor_Hang" no --use-status 사용 \
      --note "kor_Hang train 샤드 25개 중 9개 결정적 표본(sha256 순, 내려받기 단계 — manifest notes.sampling)"
  one finemath "$C/replay/finemath-4plus" no --use-status 사용
  one fineweb-edu "$C/replay/fineweb-edu_sample-10BT" no --use-status 사용
  one stack-edu "$C/replay/stack-edu" no --use-status "메타데이터만(본문 보류)" \
      --note "본문 보류($D ①): parquet 은 blob_id·repo·path·license_type 등 메타데이터만. 본문은 Software Heritage S3(협약·AWS 자격 필요) — 코드 채널은 비워 두고 빈 채널 재배분 금지" ;;
recheck-gen)  # 정합 감사(10-18): check_generators.py 가 .json(SQuARe)·role/text 꼴(oasst2) 본문을 안 읽고 통과시킴 → 도구 고침·selftest 뒤 금지 모델 확인만 다시
  mkdir -p "$W/recheck_gen"
  for d in instruct/databricks-dolly-15k instruct/oasst2 instruct/aya_dataset safety/SQuARe safety/Nemotron-Safety-Guard-Dataset-v3 \
           instruct/Magpie-Ko-Qwen2.5-Reasoning-Raw instruct/YiSang-STEM_Code-Unfiltered instruct/YiSang-HighQuality instruct/smoltalk2_qwen3; do
    cp "$C/$d/_intake/generator_check.json" "$W/recheck_gen/$(basename "$d").before.json"
    $PY -I "$T/check_generators.py" "$C/$d" >"$W/recheck_gen/$(basename "$d").log" 2>&1
    python3 -I "$V/write_readme.py" "$C/$d"
  done ;;
lock)  # 사람 결정 D2-0105 ②: 하드 링크 데이터 파일 쓰기 금지(같은 inode 라 원본 권한도 바뀜 — 내용·mtime 은 그대로)
  for d in replay/fineweb-2_kor_Hang replay/finemath-4plus replay/fineweb-edu_sample-10BT replay/stack-edu instruct/oasst2 instruct/databricks-dolly-15k \
           instruct/aya_dataset instruct/smoltalk2_qwen3 instruct/YiSang-HighQuality instruct/YiSang-STEM_Code-Unfiltered \
           instruct/Magpie-Ko-Qwen2.5-Reasoning-Raw safety/SQuARe safety/Nemotron-Safety-Guard-Dataset-v3; do
    tail -n +2 "$C/$d/_intake/members.tsv" | cut -f1 | while IFS= read -r p; do chmod a-w "$C/$d/$p"; done
  done ;;
report) python3 -I "$T/write_report.py" /DATA/police-model/docs/data/corpus-intake-2026-10-18.md ;;
*) echo "알 수 없는 단계: $stage" >&2; exit 2 ;;
esac; done
