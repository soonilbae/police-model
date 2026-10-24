# AI Hub 신규 6종(+121 전체판, +3차 4종) corpus 반입 결과 (2026-10-17)

> 작업: `/DATA/raw-data` 의 AI Hub 데이터 6종을 기존 corpus 와 같은 평면 구조(zip 없음)로 반입. 원천은 읽기 전용, 압축 해제는 `python3 -I` 스크립트(경로 탈출·심볼릭 링크 거부)로, 풀면서 CRC32 를 zip 과 대조. 데이터 내용 분석(스키마·품질)은 하지 않았다 — 다음 단계 몫.
> 도구: `scripts/research/2026-10-17_corpus_intake/` (`intake_aihub.py` 반입, `verify_intake.py` 검증, `write_readme.py`·`write_report.py` 문서, `run_all.sh` 호출 기록). 목적지마다 `_intake/README.md`·`zip_manifest.jsonl`·`members.tsv`·`skipped.tsv`·`intake_summary.json`·`verify.json`(T-15 split 복원 근거).

## 결과표

| 데이터셋 | 목적지 | 파일 수 | 바이트(풀린 것; zip) | split/kind 별 수 | 형식 | 최상위 키(표본) | 비고 |
|---|---|---:|---:|---|---|---|---|
| 009.전문분야_기술과학_한국어 멀티세션 데이터 | `corpus/replay/전문분야_기술과학_한국어_멀티세션_데이터/` | 108,098 | 9,604,790,075 (8.95 GiB; zip 1.49 GiB) | Training/라벨 48,045<br>Training/원천 48,045<br>Validation/라벨 6,004<br>Validation/원천 6,004 | json 54,049, txt 54,049 | 라벨 {FileInfo,participantsInfo,multisessionInfo,personaInfo,topicInfo,sessionInfo}<br>라벨 {FileInfo,multisessionInfo,participantsInfo,personaInfo,sessionInfo,topicInfo} | 검증 통과; replay(D2-0014); 멤버 이름 선행 `/` 108,098(무해) |
| 017.뉴스 기사 기계독해 데이터 | `corpus/replay/뉴스_기사_기계독해_데이터/` | 16 | 1,054,238,088 (0.98 GiB; zip 0.28 GiB) | Training/라벨 4<br>Training/원천 4<br>Validation/라벨 4<br>Validation/원천 4 | json 16 | 라벨 {Dataset,data} | 검증 통과; replay(D2-0014); 016·151 과 같은 꼴(TL_*.json 하나 = 과제 하나) |
| 023.국회 회의록 기반 지식검색 데이터 | `corpus/replay/국회_회의록_기반_지식검색_데이터/` | 91,093 | 654,650,176 (0.61 GiB; zip 0.31 GiB) | Sublabel/라벨 11,827<br>Training/라벨 35,233<br>Training/원천 35,233<br>Validation/라벨 4,400<br>Validation/원천 4,400 | json 51,460, xlsx 39,633 | 라벨 {id,date,meeting_name,conference_number,generation_number,committee_name,meeting_number,session_number}<br>라벨 {filename,original,id,date,conference_number,question_number,meeting_name,generation_number} | 검증 통과; replay(D2-0014); Sublabel(SLAB_*.json) 루트 평면; 멤버 이름 선행 `/` 91,093(무해) |
| 029.대규모 구매도서 기반 한국어 말뭉치 데이터 | `corpus/replay/대규모_구매도서_기반_한국어_말뭉치_데이터/` | 6,125 | 119,158,708,731 (110.98 GiB; zip 16.86 GiB) | Training/라벨 5,276<br>Training/원천 112<br>Validation/라벨 698<br>Validation/원천 39 | json 5,974, tsv 151 | 라벨 {chunk_number,paragraphs} | 검증 통과; replay(D2-0014); 라벨도 zip 하나 = 디렉터리 하나(perzip) |
| 23.민간 민원 상담 LLM 사전학습 및 Instruction Tuning 데이터 | `corpus/policecorpus/민간_민원_상담_LLM_사전학습_및_Instruction_Tuning_데이터/` | 130,215 | 868,652,858 (0.81 GiB; zip 0.20 GiB) | Training/라벨 105,966<br>Training/원천 9,773<br>Validation/라벨 13,216<br>Validation/원천 1,260 | json 130,215 | 라벨 [{source,source_id,consulting_category,client_gender,client_age,consulting_time,consulting_turns,consulting_length}]<br>라벨 [{source,source_id,consulting_category,consulting_time,consulting_turns,consulting_length,consulting_content,instructions}] | 검증 통과; 도메인 인접 지시 데이터; 멤버 이름 선행 `/` 130,215(무해) |
| 24.공공 민원 상담 LLM 사전학습 및 Instruction Tuning 데이터 | `corpus/policecorpus/공공_민원_상담_LLM_사전학습_및_Instruction_Tuning_데이터/` | 121,366 | 729,715,107 (0.68 GiB; zip 0.19 GiB) | Training/라벨 99,745<br>Training/원천 8,085<br>Validation/라벨 12,489<br>Validation/원천 1,047 | json 121,366 | 라벨 [{source,source_id,consulting_date,consulting_category,consulting_time,consulting_turns,consulting_length,consulting_content}]<br>라벨 [{source,source_id,consulting_date,consulting_category,consulting_time,consulting_length,consulting_content,instructions}] | 검증 통과; 도메인 인접 지시 데이터; 멤버 이름 선행 `/` 121,366(무해) |
| 022.요약문 및 레포트 생성 데이터 | `corpus/aihub/요약문_및_레포트_생성_데이터/` | 330,142 | 928,126,902 (0.86 GiB; zip 0.46 GiB) | Training/라벨 146,771<br>Training/원천 146,771<br>Validation/라벨 18,300<br>Validation/원천 18,300 | json 330,142 | 라벨 {Meta(Acqusition),Meta(Refine),Annotation}<br>원천 {Meta(Acqusition),Meta(Refine)} | 검증 통과; 3차 반입; 라벨 루트 평면(zip 내부 디렉터리 버림)·원천 source/{TS1,VS1}/; 원천 ⊆ 라벨 전수 → 삭제 후보 |
| 045.지식검색 대화 | `corpus/aihub/지식검색_대화/` | 32,898 | 389,528,135 (0.36 GiB; zip 0.10 GiB) | Training/라벨 14,622<br>Training/원천 14,622<br>Validation/라벨 1,827<br>Validation/원천 1,827 | json 16,449, tsv 16,449 | 라벨 {info,utterances}<br>원천 표 10열(첫 행: id, utterance_id, role …) | 검증 통과; 3차 반입; 라벨도 zip = 디렉터리(TL_<주제>/; T/V 이름 겹침 1,827쌍)·원천 TSV source/; 라벨 본문이 교정본이라 원천 유지; 멤버 이름 선행 `/` 32,898(무해) |
| 046.공감형 대화 | `corpus/aihub/공감형_대화/` | 57,276 | 321,606,024 (0.30 GiB; zip 0.10 GiB) | Training/라벨 25,456<br>Training/원천 25,456<br>Validation/라벨 3,182<br>Validation/원천 3,182 | json 28,638, tsv 28,638 | 라벨 {info,utterances}<br>원천 표 7열(첫 행: id, utterance_id, utterance_type …) | 검증 통과; 3차 반입; 라벨도 zip = 디렉터리(TL_<감정>_<관계>/; 겹침 3,182쌍)·원천 TSV source/; 425,362/425,367행 일치(5행 라벨 오타) → 사람 판단; 멤버 이름 선행 `/` 57,276(무해) |
| 119.국가기록물 대상 초거대AI 학습을 위한 말뭉치 데이터 | `corpus/replay/국가기록물_대상_초거대AI_학습을_위한_말뭉치_데이터/` | 51,731 | 3,158,331,156 (2.94 GiB; zip 0.81 GiB) | Training/라벨 8,450<br>Training/원천 37,736<br>Validation/라벨 1,058<br>Validation/원천 4,487 | json 41,567, txt 10,164 | 라벨 {Dataset,data}<br>원천 {data} | 검증 통과; 3차 반입(replay); 라벨 루트 평면·원천 source/<zip>/; 라벨이 원천 극히 일부만 다룸 → 원천 유지; 멤버 이름 선행 `/` 51,731(무해) |
| 121.한국어 성능이 개선된 초거대AI 언어모델 개발 및 데이터(71748 전체판) | `corpus/aihub/한국어_성능이_개선된_초거대AI_언어모델_개발_및_데이터/` | 1,610 | 56,210,869,904 (52.35 GiB; zip 16.07 GiB) | Other/기타 692<br>Training/라벨 2<br>Training/원천 457<br>Validation/라벨 2<br>Validation/원천 457 | json 1,609, txt 1 | 기타 [{text,dataset,metadata,nw}]<br>라벨 {dataset_info,data_info}<br>원천 {dataset_info,data_info} | 검증 통과; 추가 반입(2026-10-17 2차); 말뭉치 원천 zip = 디렉터리(`TS_01_구어체_SL01/`…), RLHF 라벨 루트·원천 `source/`, `Other/` 는 zip 내부 구조 보존; 기존 RAG·RLHF 부분 사본의 상위집합(§121 대조); 이름 충돌 4; 멤버 이름 선행 `/` 1,610(무해) |
| **합계** | | **930,570** | **193,079,217,156** (179.82 GiB; zip 36.88 GiB) | | | | |

> 표의 「최상위 키」는 표본 5파일에서 읽은 것(라벨 `[{…}]` 은 JSON 배열의 원소 키). 상세는 각 목적지의 `_intake/README.md`.

## 배치 규칙(기존 관행을 따름)

| 항목 | 규칙 | 근거 관행 |
|---|---|---|
| 라벨링데이터(TL_/VL_) | 목적지 루트에 평면, 파일 이름은 zip 멤버의 basename 그대로(017 은 `TL_*.json`·`VL_*.json` 하나 = 과제 하나) | 016 `행정_문서_대상_기계독해_데이터/{TL,VL}_*.json`, 형사법 LLM(라벨 루트 평면) |
| 원천데이터(TS_/VS_) | `source/<zip 이름>/` 아래 평면 | 형사법 LLM·신뢰성 벤치 `source/{TS,VS}_*/` |
| Sublabel(023 `SbL.zip`) | 루트 평면. 멤버 이름이 이미 `SLAB_` 접두로 라벨(`LAB_`)과 구별되므로 115 처럼 접두를 덧붙이지 않음 | 115 `SbL_*.json`(루트 평면·접두 구별) |
| 029 구매도서 | **라벨도 zip 하나 = 디렉터리 하나**(`TL_320/`, `VL_000/`, `TL_unscramble/`; 원천은 `source/TS_320/` 등), 그 안은 평면. 이유: `*_unscramble.zip` 4개의 멤버 1,139개가 번호 zip 멤버와 basename 이 전부 같고 내용(CRC)은 다름(루트 평면이면 1,139개 이름 변경 필요) + 풀린 용량 111 GiB + zip = 도서 묶음 번호 | 지시 ④ |
| split 복원(T-15) | 디렉터리 대신 `_intake/members.tsv`(path ↔ zip·멤버·크기·CRC32·split·kind) 와 `_intake/zip_manifest.jsonl`(zip 마다 전체 멤버 목록·CRC32·zip 크기·mtime). `/DATA/raw-data` 없이 결정적으로 복원 가능 | 설계 §4 ingest, D2-0072 ⑥ |
| 이름 | NFC 정규화(바뀐 것 0), zip 안 하위 디렉터리는 버리고 basename 만(충돌은 전 데이터셋 0 — 029 는 perzip 으로 회피) | 기존 import 스크립트 |

## 문제·건너뛴 것

- **건너뜀·거부 0**: 6종 모두 `__MACOSX`·`.DS_Store`·`._*`·0 바이트·경로 탈출·심볼릭 링크 멤버가 없었다(`_intake/skipped.tsv` 는 머리글만).
- **멤버 이름 선행 `/`**(009·023·23·24, 총 450,772개): zip 멤버 이름이 `/TECH-….json` 처럼 `/` 로 시작한다(AI Hub 포장 도구 특성). basename 만 쓰므로 영향 없음 — 거부하지 않고 수만 기록했다. 017·029 는 해당 없음.
- **017 원천 JSON 결함 1건**: `source/TS_text_entailment/TS_text_entailment.json`(71.9 MB)은 strict·관대 모드 모두 JSON 파싱 실패(배열 끝 앞의 쉼표, line 408197 col 4). zip 멤버와 CRC32 가 일치하므로 배포본 자체의 결함이다. 017 나머지 15개 파일은 strict 파싱 통과. 복구(쉼표 제거 파서 등)는 ingest 어댑터에서 결정할 일 — 여기서는 손대지 않았다.
- **029 풀린 용량**: zip 17 GB 가 풀면 **119 GB(111 GiB)** 다(압축률 ~6.6:1). 사전 공지(17 GB)와 다르므로 기록한다.
- **029 TSV 머리글 없음(표본 기준)**: 원천 `*_DATA.tsv` 첫 행이 데이터(`BOOK_CORPUS_990.1.1 \t 문장 \t 문장 \t 18 \t 86 \t 0.14`, 6열)로 보인다. 확정은 다음 단계.
- **민원 23·24 라벨 파일 이름**(`<n>_<분류|요약|질의응답>_<n>_<n>.json`)은 기관·split 을 담지 않는다 — 기관(엘지유플러스·하나카드·액티벤처 / 중앙행정기관·지방행정기관·국립아시아문화전당)·과제·split 은 `members.tsv` 의 zip 열로만 복원된다. 24개 zip 전체에서 basename 충돌은 0 이었다.
- 라벨 파일의 JSON 형태가 데이터셋마다 다르다(009·023·029 객체, 23·24 배열) — 내용 분석은 하지 않음.

## 검증 요약

- 6종 모두: 디스크 파일 수 = `members.tsv` 행 수 = zip 멤버 수 − 건너뜀(0); **CRC32 전수 대조 456,913건 불일치 0**(풀면서 1회 + 디스크 재계산 1회); `find corpus -iname '*.zip'` → **0**; NFC 아닌 이름 0; `.part` 잔여 0.
- `/DATA/raw-data` 에 새로 생기거나 바뀐 파일 없음(스크립트 작성 시각 이후 `-newer` 검색 0).

## 디스크 사용량

- 반입 전 `/DATA` 사용 165 GB → 반입 후 289 GB(**+124 GB**; 20 TB 여유). 목적지별 `du`: 구매도서 111 G, 기술과학 멀티세션 9.2 G, 민간 민원 1.2 G, 뉴스 MRC 1006 M, 공공 민원 981 M, 국회 회의록 930 M.

## 재현

`scripts/research/2026-10-17_corpus_intake/run_all.sh` 에 실제 호출을 그대로 적었다(스크립트 디렉터리 밖에서 `python3 -I` 로 실행; 목적지가 비어 있지 않으면 거부, `--resume` 로 이어하기). 소요: 5종 합계 < 2 분, 029 는 추출 667 s + 검증 18 s(페이지 캐시 상태).

## 다음 단계(이 작업의 범위 밖)

스키마·품질 심층 검토, `recipes/police/sources.toml` 등록(location glob — 029 는 하위 디렉터리 구조 유의), ingest 어댑터(017 결함 파일 처리, 023 xlsx 원천, 029 TSV 열 뜻), 공개 코퍼스 문서·이용 범위 기록.

## 2차 반입(같은 날): 121 한국어 성능이 개선된 초거대AI 언어모델 개발 및 데이터(71748 전체판)

- 원천 `/DATA/raw-data/121.…/3.개방데이터/1.데이터/` zip 55개(17.26 GB) → `corpus/aihub/한국어_성능이_개선된_초거대AI_언어모델_개발_및_데이터/` **1,610 파일 · 56,210,869,904 B(52.35 GiB)**. split/kind: Training/원천 26 zip 919 파일(TS_01 말뭉치 50묶음 중 26 + TS_02 RLHF 3) · Training/라벨 1 zip 2 · Validation/원천 26 zip 573(VS_01 + VS_02 3) · Validation/라벨 1 zip(`VL.zip`) 2 · **Other/기타 1 zip 692**(30.28 GiB — `RaG 데이터` 119 = 6.1 GiB, `외부데이터/peS2o` 300 = 13.35 GiB, `외부데이터/project_gutenberg` 272 = 10.81 GiB, `Readme.txt` 1). 형식 json 1,609 · txt 1.
- 최상위 키(표본): 말뭉치 원천 `{dataset_info, data_info}`(data_info 원소 `data_id, data_file, data_title, …, data_ccl, data_count, data_category, contents`) · RLHF 라벨/원천 `{dataset_info, data_info}`(RM `data_id, …, question, answer01~05`, SFT `… question[, answer]`, PPO `… question`) · peS2o `[{text, dataset, metadata, nw}]`.
- 배치: 말뭉치 원천 zip = 루트의 디렉터리 하나(`TS_01_구어체_SL01/` … `VS_01_문어체_WL12/`; 디렉터리 이름은 zip 이름에서 `.한국어말뭉치데이터_` 토큰을 `_` 로 줄임 — `members.tsv` 의 zip 열이 원래 이름) — 029 와 같은 이유(묶음 50개·크고, TS/VS 멤버 이름이 459쌍 동일). RLHF 라벨은 루트 평면이되 `TL_02.RLHF데이터.zip` 과 `VL.zip` 의 멤버 이름이 같아(SFTlabel.json·RMlabel.json) 규칙대로 **`TL_02.RLHF데이터_RMlabel.json`·`TL_02.RLHF데이터_SFTlabel.json`·`VL_RMlabel.json`·`VL_SFTlabel.json`** 으로 바꿈(충돌 4건). RLHF 원천은 `source/TS_02.RLHF데이터/`·`source/VS_02.RLHF데이터/`. `Other.zip` 은 `Other/` 아래 내부 구조 보존(split=Other, kind=기타). 도구 옵션 `--stem-sub`·`--root-source-pattern`·`--keep-tree-pattern` 추가(`run_all.sh` 기록).
- 검증 통과: 디스크 1,610 = members.tsv = zip 멤버 1,610 − 0; CRC32 전수 불일치 0; zip 0; NFC 0; 건너뜀·거부 0; 멤버 이름 선행 `/` 1,610(무해). 디스크 `/DATA` 289 → 358 GB(+53 GB 실측 du), 여유 20 TB.

### 부분 사본 대조(「부분집합」 판정 근거) — `work/research/2026-10-17_corpus_intake/121_subset_check.{md,json}`

| 기존 사본 | 전체판 대응 | 파일 sha256 | 레코드 | 전체판에만 있는 것 | 같은 id 내용 다름 |
|---|---|---|---|---|---|
| `policecorpus/…_RAG/` 119 파일(6.57 GB) | `Other/RaG 데이터/{구어체,문어체}/<묶음>/` 119 파일 | **119/119 동일** | 248,032 (id 유일) 전부 포함 | RaG 디렉터리 안 0 | **0** |
| `policecorpus/…_RLHF/` 5 파일(53 MB) | **Validation** `source/VS_02.RLHF데이터/{PPOdata,RMdata,SFTdata}.json` + `VL_{RMlabel,SFTlabel}.json` | **5/5 동일** | PPO 3,180 · RM 3,301 · RM라벨 3,301 · SFT 1,322 · SFT라벨 1,322 전부 포함 | Training 쪽 PPO 25,443 · RM 26,408(+라벨) · SFT 10,580(+라벨) | **0** |

- 결론: 기존 RAG·RLHF 사본은 전체판의 **엄격한 부분집합**(파일 단위 바이트 동일). 주의 — 기존 RLHF 사본의 raw 디렉터리 이름은 `RLHF/Training/{SFTdata,PPOdata,RMdata}.json` 이었으나 내용은 전체판의 **Validation**(VS_02)과 같다(Training 판은 8~10배 큼). 사람이 목록에서 빼기로 한 두 디렉터리의 삭제는 사람 몫(손대지 않음); `sources.toml` 의 `aihub_rag`·`aihub_rlhf` location 은 새 경로로 바꿔야 한다(다음 단계).
- 참고: RAG 레코드 `id`(uuid)와 말뭉치(TS_01/VS_01, 3,025,095 레코드·data_id 유일 3,012,399·파일 간 중복 data_id 12,696) `data_id` 의 겹침은 **0** — RaG 데이터는 말뭉치와 별도 구획이다(내용 관계는 분석하지 않음).

### RLHF 원천↔라벨 중복 판정(D2-0078 ① 기준) — `work/research/2026-10-17_corpus_intake/121_rlhf_label_vs_source.{md,json}`

| split | 과제 | 원천 레코드 | 원천 ⊆ 라벨(전수·중첩 포함) | 라벨이 더 가진 키 | 표본 200 |
|---|---|---:|---|---|---|
| Training | RM | 26,408 | 26,408/26,408 | `answerNN.ranking` | 200/200 |
| Training | SFT | 10,580 | 10,580/10,580 | `answer` | 200/200 |
| Training | PPO | 25,443 (8.4 MB) | **라벨 없음** | — | — |
| Validation | RM | 3,301 | 3,301/3,301 | `answerNN.ranking` | 200/200 |
| Validation | SFT | 1,322 | 1,322/1,322 | `answer` | 200/200 |
| Validation | PPO | 3,180 (1.0 MB) | **라벨 없음** | — | — |

- 판정: RM·SFT 원천(TS_02/VS_02 의 RMdata·SFTdata, 230 MB)은 라벨이 전부 품는다 → 삭제 후보. **PPOdata.json(Training 25,443 + Validation 3,180 문항, 합계 9.4 MB)은 라벨 파일이 없어 `source/` 전체를 지우면 잃는다.** 추천: `source/` 통째 삭제 대신 RMdata·SFTdata 4개만 삭제 후보로 두고 PPOdata 2개는 남김(또는 PPO 프롬프트를 학습에 쓰지 않기로 사람이 정하면 통째 삭제). 말뭉치(TS_01/VS_01)·Other 는 라벨이 없으므로 해당 없음. 현재 `remove_sources.sh`·`verify_intake.py` 의 삭제 기록 규칙은 `source/` 통째 기준이라 부분 삭제를 택하면 기록 형식(`removed` 목록) 확장이 필요하다.

## 원천 삭제 실행(2026-10-17, 사람 실행 · D2-0078 ①·D2-0080 ①)

- 새 6종의 `source/`(114,006 파일·35.35 GiB)를 `remove_sources.sh` 로 삭제. 각 `_intake/source_removed.json` 기록, `verify_intake.py` 6/6 통과(exit 0), README 재생성(「원천 삭제됨 … → 일치」).
- 옛 부분 사본 `corpus/policecorpus/aihub_…_RAG`·`…_RLHF` 를 `remove_superseded_121_copies.sh` 로 제거(전체판 `corpus/aihub/한국어_성능이_개선된_초거대AI_언어모델_개발_및_데이터/` 가 정본).
- 결과: `corpus/` 안 zip 0, `corpus/replay` 87 GB·`corpus/aihub` 53 GB, `/DATA` 사용 318 GB. 복원은 `/DATA/raw-data` 의 zip + `_intake/zip_manifest.jsonl`.

## 3차 반입(같은 날): 022 요약문·레포트 / 045 지식검색 대화 / 046 공감형 대화 / 119 국가기록물

| 데이터셋 | 목적지 | 파일 수 | 풀린 바이트(zip) | split/kind | 형식 | 최상위 키(표본 5) | 배치·비고 |
|---|---|---:|---:|---|---|---|---|
| 022 요약문 및 레포트 생성 데이터 | `corpus/aihub/요약문_및_레포트_생성_데이터/` | 330,142 | 928,126,902 (0.86 GiB; zip 0.46 GiB) | T라벨 146,771·T원천 146,771·V라벨 18,300·V원천 18,300 | json | 라벨 `{Meta(Acqusition), Meta(Refine), Annotation}`; 원천 `{Meta(Acqusition), Meta(Refine)}` | 라벨 루트 평면(zip 안 `01.news_r/20per/` 등 묶음 디렉터리는 버림, basename 유일), 원천 `source/{TS1,VS1}/`. **zip 이 아닌 파일 2개** = 원천데이터 폴더(Training·Validation)의 68 B 메모 `원천데이터는 라벨링 데이터 파일 내 포함되어 있음.txt`(내용 「원천데이터는 라벨링 데이터 파일에 포함되어 있음」) — 반입하지 않고 README 에 기록 |
| 045 지식검색 대화 | `corpus/aihub/지식검색_대화/` | 32,898 | 389,528,135 (0.36 GiB; zip 0.10 GiB) | T라벨 14,622·T원천 14,622·V라벨 1,827·V원천 1,827 | json 16,449·tsv 16,449 | 라벨 `{info, utterances}`; 원천 TSV 10열 `id, utterance_id, role, text, search_query, search_URL, reference_date, terminate, regDate, updDate` | 라벨도 zip = 디렉터리(`TL_<주제>/`, 029 방식 — T/V 라벨 이름 1,827쌍 겹침), 원천 `source/{TS,VS}_<주제>/` |
| 046 공감형 대화 | `corpus/aihub/공감형_대화/` | 57,276 | 321,606,024 (0.30 GiB; zip 0.10 GiB) | T라벨 25,456·T원천 25,456·V라벨 3,182·V원천 3,182 | json 28,638·tsv 28,638 | 라벨 `{info, utterances}`; 원천 TSV 7열 `id, utterance_id, utterance_type, utterance_text, terminate, regDate, updDate` | 라벨도 zip = 디렉터리(`TL_<감정>_<관계>/`; 겹침 3,182쌍), 원천 `source/`; zip 이름의 쉼표(`부모자녀,조손`) 그대로 |
| 119 국가기록물 대상 초거대AI 학습을 위한 말뭉치 데이터 | `corpus/replay/국가기록물_대상_초거대AI_학습을_위한_말뭉치_데이터/` | 51,731 | 3,158,331,156 (2.94 GiB; zip 0.81 GiB) | T라벨 8,450·T원천 37,736·V라벨 1,058·V원천 4,487 | json 41,567·txt 10,164 | 라벨 `{Dataset, data}`(질의응답 `training(yes,no).json` 등 2파일: data[] `context_id, source_id, title, context, labels`; 유해질의 json: data[] `instruct_id, instruct_text, labels`); 원천 말뭉치 `{data}`(data[] `source_id, title, …, corpus`), 유해질의 txt 한 줄 | 라벨 루트 평면(유해질의 라벨 이름 `30_02_05_01_<날짜>_<n>.json` 은 유형을 안 담음 — members.tsv 의 zip 열로), 원천 `source/TS_1. 말뭉치 데이터/`·`source/{TS,VS}_2. 유해질의 데이터_<유형>/`(zip 이름의 공백·마침표 그대로) |

- 검증: 4종 모두 통과(디스크 = members.tsv = zip 멤버 − 0, CRC32 전수 불일치 0, zip 0, NFC 0, 건너뜀·거부 0; 022·119 는 조율자가 `verify_intake.py` 로 재확인 exit 0). 멤버 이름 선행 `/` 045·046·119(무해). 디스크 `/DATA` 320 → 325 GB(+5 GB), 여유 20 TB. 소요: 022 76 s(33만 파일)·045 9 s·046 14 s·119 34 s.

### 원천↔라벨 중복 판정(D2-0078 ①) — `work/research/2026-10-17_corpus_intake/r3_label_vs_source.{md,json}` (`check_r3_label_vs_source.py`, 전수 + 표본 200)

| 데이터셋 | 대조 단위 | 원천 ⊆ 라벨 | 결과 | 판정 |
|---|---|---:|---|---|
| 022 | 같은 이름 JSON 쌍 165,071(원천 JSON 이 라벨 JSON 에 중첩 포함되는가) | **165,071/165,071** | 라벨 = 원천 두 Meta + `Annotation`; 표본 200/200 | **삭제 후보** |
| 045 | TSV 338,895행 ↔ 라벨 utterances(같은 id·utterance_id 의 text) | 7,462/16,449 파일 | 행 기준 정확 일치 263,478 · 공백만 다름 47,919 · **발화는 있으나 본문이 다름 27,498**(발화 자체가 라벨에 없는 행 0). 다른 27,498행은 검색어·URL 같은 부가 열이 아니라 **발화 본문** — 라벨 쪽이 맞춤법·띄어쓰기를 교정한 문장(예 「모유 수유를 하지 않는」→「모유 수유하지 않는」, 「어려울만하죠」→「어렵죠」)이라 원천 TSV 가 교정 전 원문을 유일하게 가진다 | **유지**(원천이 라벨과 다른 본문) |
| 046 | TSV 425,367행 ↔ 라벨 utterances | 28,633/28,638 파일 | 정확 일치 425,362행, 다른 5행은 라벨 쪽 오타·공백(`.` 누락, `/`, 끝 공백, 탭 뒤 「고마워.」) — 원천 본문은 사실상 전부 라벨에 있음 | 엄격 기준(전부)엔 5행이 걸림 → **사람 판단**(`remove_sources_r3.sh --with-046`) |
| 119 (a) | 말뭉치 원천 32,059문서(source_id) ↔ 질의응답 라벨 45,000레코드(context) | 0/32,059 | 라벨이 다루는 source_id 는 1,041개뿐, 그중 911문서는 context ⊂ corpus(발췌), 31,148문서는 라벨에 없음 | **유지** |
| 119 (b) | 유해질의 txt 10,164 ↔ 라벨 instruct_text 9,502 | 2,241/10,164 | 7,923 txt 본문이 라벨 instruct_text 에 없음(라벨 수 자체가 적고 본문도 다름 — 관계는 미분석) | **유지** |

- **삭제 후보 스크립트**: `scripts/research/2026-10-17_corpus_intake/remove_sources_r3.sh`(사람 실행; `--dry-run` 확인 완료 — 022 `source/` 165,071 파일 412,106,562 B; `--with-046` 을 주면 046 `source/` 28,638 파일 104,573,462 B 추가; 기록 `_intake/source_removed.json`, 이후 `verify_intake.py` 로 확인). 실제 삭제는 하지 않았다.
- 도구 메모: `check_r3_label_vs_source.py` 는 라벨 utterance_id(`<대화 id>.<n>`)와 TSV utterance_id(`<n>`)를 마지막 점 뒤 번호로 짝짓고, 119 유해질의 라벨은 이름에 유형이 없어 `members.tsv` 의 zip 열로 고른다. `--only` 로 일부만 다시 돌리면 나머지 결과는 유지된다.

## 원천 삭제 실행 2(2026-10-17, 조율자 실행 — 사람 지시)

- 3차 반입의 `source/` 두 곳 삭제(`remove_sources_r3.sh --with-046`): 요약문·레포트(022) 165,071 파일·412,106,562 B(라벨에 전부 중첩 포함), 공감형 대화(046) 28,638 파일·104,573,462 B(5행만 라벨 쪽 오타·공백 차이 — 라벨이 교정본). 기록 `_intake/source_removed.json`, `verify_intake.py` 2/2 통과, README 재생성. 지식검색 대화(045, 교정 전 원문 보존)·국가기록물(119, 원천이 곧 말뭉치)은 유지. corpus zip 0.
- 추가(같은 날): 지식검색 대화(045) `source/` 16,449 파일·101,655,750 B 도 삭제(스캔 판정: 차이는 전부 라벨 쪽 교정; 기록 `_intake/source_removed.json`, verify 통과). 046 기록의 `lost_only_in_source` 문구를 「원천 쪽 끝 찌꺼기 5행」으로 정정.
