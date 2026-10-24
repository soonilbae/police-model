#!/usr/bin/env bash
# data-engineer 회차 3(계약 판 5) 검증 묶음. 결과: work/research/2026-10-16_ingest_r3/*.json|txt (전체 약 8분)
# 사용: bash run_de_r3.sh  (id 는 아래 기본값, 바꾸려면 환경변수)
set -euo pipefail
D=$(cd "$(dirname "$0")" && pwd); cd /tmp
R115=${R115:-f46a6a238a61}; T115=${T115:-2f4e2def2b61}; Q115=${Q115:-46cad1c87dd6}
T016=${T016:-b1cac330d3c4}; Q016=${Q016:-f019d894fbd0}; R016=${R016:-b2bee4f8b5bd}; T016_OLD=${T016_OLD:-c098c1c0de4e}
python3 -I $D/de_p115.py $R115 $T115 $Q115                  # 115 수지·문항 전수 대조·근거 원인
python3 -I $D/de_p115_evrelax.py $T115 $Q115                # 115 근거 단계적 느슨 대조(순수 함수 locate_relaxed)
python3 -I $D/de_p115_render.py $T115 > /DATA/police-model/work/research/2026-10-16_ingest_r3/p115_render.txt
python3 -I $D/de_m016.py $R016 $T016 $Q016                  # 016 수지·문항·같은 자리·제외 분포
python3 -I $D/de_m016_occ.py $T016 $Q016                    # 출현 순번 불일치 재판정
python3 -I $D/de_m016_render.py $T016 > /DATA/police-model/work/research/2026-10-16_ingest_r3/m016_render.txt
python3 -I $D/de_m016_relax.py $T016 $Q016                  # 공백 접기 재배치(순수 함수 relocate_ws)
python3 -I $D/de_m016_parent.py $T016_OLD $T016 $Q016       # qa manifest 옛 parent 와 현재 text 차이
python3 -I $D/de_m016_show.py $T016 $Q016 > /DATA/police-model/work/research/2026-10-16_ingest_r3/m016_show.txt
python3 -I $D/de_nfc_dup.py $T115 $Q115 $T016 $Q016
python3 -I $D/de_v4v5.py law=da93f6502c91,eba3f577ce42 precedent=cf4d6ba563a0,6b1f21580d30 admrul=7ec521107e9e,5c722d8a3123
