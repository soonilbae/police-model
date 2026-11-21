#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# 실존 인물 차단 목록 원천 받기 — 사람 결정 D2-0572(외부 내려받기 승인: 한 번만 받고 sha256 고정, 이후 오프라인).
# 2026-11-21 에 한 번 실행했다(기록용). 다시 돌리면 원천이 갱신돼 바이트가 달라질 수 있고, 그러면
# build_name_blocklist.py 가 sha 불일치로 멈춘다 — 다시 받는 것은 새 판(사람 승인)이다.
# 요청에는 개인 정보·API 키를 넣지 않는다(일반 User-Agent, 열린국회정보 「전체 데이터 내려받기」는 인증키 없음).
#
# 쓰기: scripts/data/blocklist/fetch_name_blocklist_sources.sh <받을 폴더>   (예: work/blocklist/raw — git 밖)
set -euo pipefail
RAW="${1:?받을 폴더(예: work/blocklist/raw)}"
HERE="$(cd "$(dirname "$0")" && pwd)"
UA="research-data-fetch/1.0"
mkdir -p "$RAW/assembly" "$RAW/wikidata" "$RAW/licenses"

# ① 열린국회정보 「역대 국회의원 인적사항」(국회사무처, OBL7NF0011935G18076) — 미리 만든 전체 데이터 zip(xlsx 하나).
#    서비스 화면을 한 번 열어 세션 쿠키를 받은 뒤, 화면의 「전체 데이터 내려받기」와 같은 요청(/portal/infs/list/download.do).
B=https://open.assembly.go.kr
CJ="$(mktemp)"
curl -sS -m 60 -A "$UA" -c "$CJ" -b "$CJ" -o "$RAW/assembly/dataset_page_OBL7NF0011935G18076.html" \
  "$B/portal/data/service/selectServicePage.do/OBL7NF0011935G18076"
curl -sS -m 300 -A "$UA" -c "$CJ" -b "$CJ" -e "$B/portal/data/service/selectServicePage.do/OBL7NF0011935G18076" \
  -d "schChkInfaId=OBL7NF0011935G18076&infId=OBL7NF0011935G18076&infSeq=1" \
  -o "$RAW/assembly/assembly_members_history_OBL7NF0011935G18076.zip" "$B/portal/infs/list/download.do"
rm -f "$CJ"

# ② 위키데이터(CC0) — 질의 wikidata_korean_people.rq, TSV. 질의 서비스가 분당 요청 수를 제한할 수 있음(429 면 몇 분 뒤 다시).
curl -sS -m 300 -A "$UA" -H "Accept: text/tab-separated-values" \
  --data-urlencode "query@$HERE/wikidata_korean_people.rq" \
  -D "$RAW/wikidata/response_headers.txt" -o "$RAW/wikidata/wikidata_korean_people.tsv" \
  https://query.wikidata.org/sparql

# ③ 라이선스 원문 동봉(D2-0572 조건)
curl -sS -m 60 -L -A "$UA" -o "$RAW/licenses/CC0-1.0-legalcode.txt" https://creativecommons.org/publicdomain/zero/1.0/legalcode.txt
curl -sS -m 60 -L -A "$UA" -o "$RAW/licenses/KOGL-type1.html" https://www.kogl.or.kr/info/licenseType1.do

(cd "$RAW" && sha256sum assembly/* wikidata/* licenses/* | tee SHA256SUMS)
