#!/usr/bin/env bash
# 121 전체판 정밀 스캔(읽기 전용). 약 15분. 산출 work/research/2026-10-17_aihub121_scan/{scan.json, parts/, samples/, rows.parquet}
# python 3.14 는 forkserver 기본이라 각 스크립트가 __main__ 가드를 가짐. cwd 는 데이터 밖(/tmp).
set -euo pipefail
S=/DATA/police-model/scripts/research/2026-10-17_aihub121_scan
cd /tmp
python3 -I $S/probe.py               # dataset_info(증강 유형·번호) 파일별
python3 -I $S/c1_corpus_pass.py      # 말뭉치 3,025,095 레코드 전수 → rows/*.tsv, sig/*.npy (2분)
python3 -I $S/c3_aug.py              # 증강 묶음 층화 표본 840 묶음·변형 5,069 (4분)
python3 -I $S/c5_dedup.py            # 정확·근사 중복, 묶음 유사도 (2분)
python3 -I $S/c6_canon.py            # 법령·판례·행정규칙 정본 겹침
python3 -I $S/c4_rag.py              # RaG 문서 ↔ 말뭉치 원본
python3 -I $S/c14_rag_gen.py         # RaG QA 생성 흔적
python3 -I $S/c8_rlhf.py             # RLHF 전수 (2분)
python3 -I $S/c10_external.py        # peS2o·Gutenberg 전수
python3 -I $S/c11_ext_unique.py
python3 -I $S/c12_tags.py            # 마스킹 태그·PII
python3 -I $S/c13_title.py           # 제목-본문 어긋남
python3 -I $S/c7_tok_input.py        # 토큰 표본 입력
/DATA/police-model/work/venvs/scan/bin/python -I $S/x_tok.py   # Qwen3.5-9B tokenizer
python3 -I $S/c15_samples.py         # 사람이 볼 표본
python3 -I $S/c9_summary.py          # scan.json
