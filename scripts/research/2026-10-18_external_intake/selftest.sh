#!/usr/bin/env bash
# 합성 표본 자체 검증(절차 §6.1) — 가짜 저장소(하위셋 2·parquet 2·jsonl 1·gz 1·부산물·카드)로 intake → verify → 기록까지,
# 그리고 음성 대조(sha256 틀린 사본·members 위조·압축 파일 섞기·파일 누락·금지 모델 하위셋)가 잡히는지. 사용: selftest.sh <빈 작업 디렉터리>
set -uo pipefail
T=/DATA/police-model/scripts/research/2026-10-18_external_intake
V=/DATA/police-model/scripts/research/2026-10-17_corpus_intake
PY=/DATA/police-model/work/venvs/scan/bin/python
W=$(realpath -m "$1"); rm -rf "$W"; mkdir -p "$W"; cd "$W"
fail=0; ok()  { echo "PASS: $*"; }; bad() { echo "FAIL: $*"; fail=1; }
expect0() { local d="$1"; shift; if "$@" >"$W/log.$RANDOM" 2>&1; then ok "$d"; else bad "$d"; fi; }
expect1() { local d="$1"; shift; local L="$W/log.$RANDOM"
  if "$@" >"$L" 2>&1; then bad "$d (통과하면 안 됨)"; elif grep -q Traceback "$L"; then bad "$d (판정이 아니라 오류로 끝남: $L)"; else ok "$d (잡힘)"; fi; }
$PY -I "$T/make_synth.py" "$W/raw" >/dev/null
python3 -I "$T/raw_check.py" --raw-dir "$W/raw/toy" --out "$W/pre_toy.json" --sha >/dev/null || bad "raw_check pre"
# 양성: hard link, parquet 우선(gz 건너뜀)
expect0 "intake toy(hard)" python3 -I "$T/intake_hf.py" --raw-root "$W/raw" --dataset toy --dest "$W/dest/toy" --link hard --subset-note 'subB=등록만(시험)'
expect0 "verify toy" $PY -I "$V/verify_intake.py" "$W/dest/toy"
expect0 "count toy" $PY -I "$T/count_records.py" "$W/dest/toy"
expect0 "generators toy" $PY -I "$T/check_generators.py" "$W/dest/toy"
expect0 "generators toy: json 배열·role/text 꼴까지 하위셋마다 본문 검사" $PY -I -c "
import json, sys; g = json.load(open(sys.argv[1], encoding='utf-8'))['subsets']
assert set(g) == {'subA', 'subB', 'subB/extra', 'subB/qa', 'subC/flat'}, sorted(g)
assert all(s['texts_scanned'] > 0 and not s['files_unread'] for s in g.values()), g
assert g['subB/qa']['self_qwen'] == 1 and g['subC/flat']['texts_scanned'] == 2 and g['subC/flat']['self_qwen'] == 1, (g['subB/qa'], g['subC/flat'])" "$W/dest/toy/_intake/generator_check.json"
expect0 "readme toy" python3 -I "$V/write_readme.py" "$W/dest/toy"
# 양성: parquet 없음 → gz 풀어 jsonl, copy
expect0 "intake toy_gz(copy, gunzip)" python3 -I "$T/intake_hf.py" --raw-root "$W/raw" --dataset toy_gz --dest "$W/dest/toy_gz" --link copy
expect0 "verify toy_gz" $PY -I "$V/verify_intake.py" "$W/dest/toy_gz"
# 양성: 하위셋 제외 + 파일럿
expect0 "intake toy(exclude subA, limit 1)" python3 -I "$T/intake_hf.py" --raw-root "$W/raw" --dataset toy --dest "$W/dest/toy_ex" --subset-exclude '^subA$' --exclude-reason '질문 출처 금지 모델(시험)' --limit-files 1
expect0 "verify toy_ex" $PY -I "$V/verify_intake.py" "$W/dest/toy_ex"
# 음성 1: sha256 틀린 사본(복사본의 바이트 하나 바꿈)
cp -r "$W/dest/toy" "$W/neg1"   # 하드 링크가 아니라 새 파일(원본 안전)
f=$(find "$W/neg1/subB" -name '*.jsonl' | head -1); printf 'X' | dd of="$f" bs=1 seek=0 conv=notrunc 2>/dev/null
expect1 "음성: 내용이 바뀐 사본" $PY -I "$V/verify_intake.py" "$W/neg1"
# 음성 2: members.tsv 의 sha256 위조
cp -r "$W/dest/toy" "$W/neg2"; sed -i '2s/\t[0-9a-f]\{64\}\t/\t0000000000000000000000000000000000000000000000000000000000000000\t/' "$W/neg2/_intake/members.tsv"
expect1 "음성: members sha256 위조" $PY -I "$V/verify_intake.py" "$W/neg2"
# 음성 3: 목적지에 gz 섞기 / 4: 파일 누락 / 5: 부산물
cp -r "$W/dest/toy" "$W/neg3"; cp "$W/raw/toy/legacy.jsonl.gz" "$W/neg3/"
expect1 "음성: 압축 파일 섞임" $PY -I "$V/verify_intake.py" "$W/neg3"
cp -r "$W/dest/toy" "$W/neg4"; rm "$(find "$W/neg4/subA" -name '*.parquet')"
expect1 "음성: 파일 누락" $PY -I "$V/verify_intake.py" "$W/neg4"
cp -r "$W/dest/toy" "$W/neg5"; touch "$W/neg5/subA/x.lock"
expect1 "음성: 부산물 섞임" $PY -I "$V/verify_intake.py" "$W/neg5"
# 음성 6: 금지 모델 하위셋(모델 필드 gpt-4o, 이름 claude_)
python3 -I "$T/intake_hf.py" --raw-root "$W/raw" --dataset toy_bad --dest "$W/dest/toy_bad" >/dev/null 2>&1
expect1 "음성: 금지 모델 필드" $PY -I "$T/check_generators.py" "$W/dest/toy_bad"
# 음성 6b: 금지 모델 확인이 읽지 못하는 데이터 형식(통과로 남으면 안 됨)
cp -r "$W/dest/toy" "$W/neg6"; printf 'a\tb\n' > "$W/neg6/subB/x.tsv"
printf 'subB/x.tsv\tsubB/x.tsv\t4\t-\t-\tsubB/x\t-\tcopy\t\n' >> "$W/neg6/_intake/members.tsv"
expect1 "음성: 읽지 못한 데이터 파일" $PY -I "$T/check_generators.py" "$W/neg6"
# 음성 7: 비어 있지 않은 목적지 거부
expect1 "음성: 비어 있지 않은 목적지" python3 -I "$T/intake_hf.py" --raw-root "$W/raw" --dataset toy --dest "$W/dest/toy"
# 원본 불변
expect0 "원본 불변(raw_check compare)" python3 -I "$T/raw_check.py" --raw-dir "$W/raw/toy" --out "$W/post_toy.json" --sha --compare "$W/pre_toy.json"
echo "selftest: $([ $fail = 0 ] && echo 전부 통과 || echo 실패 있음)"; exit $fail
