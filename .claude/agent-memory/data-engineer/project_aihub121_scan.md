---
name: aihub121-scan-2026-10-17
description: AI Hub 121(71748) 전체판 정밀 분석 — 말뭉치 73% 가 증강(파일 dataset_info.augmentation_type), typeB 사실 뒤집힘, 위키문헌 판례 5,508 = 정본 중복, RLHF 답 GPT-3.5 단서, data_id 비유일
metadata:
  type: project
---
2026-10-17 스캔. 스크립트 scripts/research/2026-10-17_aihub121_scan/run_all.sh(약 15분, py3.14 forkserver 라 __main__ 가드 필수), 산출 work/research/2026-10-17_aihub121_scan/{scan.md, scan.json, rows.parquet(3,025,095행 캐시), parts/, samples/}.

- 말뭉치: 파일마다 `dataset_info.augmentation_type` None(원본)/typeB(1~4, 어절 치환 — 극성 뒤집힘 10.7%·숫자 생성 34.8%)/typeA(5~12, 문장 재서술). 원본 5.49억 어절(26.8%)·12.3억 토큰, 그중 회의록 74%. 증강은 MinHash ≥0.8 로 안 걸림 → augmentation_type 으로 거를 것. 묶음 키 = data_file.
- 설명서 20억 어절·3,702,452건은 증강 포함. 배포 = 출처별 정확히 90.0%, 한국사 데이터베이스(WL10) 미배포. 「서울 시의회 회의록」 = 서울시의회 typeB 의 별칭. 옛 「RAG 사본 19.6%」 는 「원본의 72%」 였음.
- 위키문헌 = 대법원 판례 5,508건(정본과 같은 판결, 띄어쓰기만 교정) + 법령 구판 2,168종 + 그 증강 → 보존분 누출 경로. data_id 비유일(유튜브 원본·typeA7 12,687쌍). <NAME> 과잉 마스킹 원본 77.5%. 제주 제목-본문 95% 어긋남.
- RaG 문서 본문 = 말뭉치 원본과 83% 문자 동일 → CPT 는 말뭉치 원본으로(Q2-047 예외 불필요).
- RLHF: 전체판 = 선언 90~92%, 위치=순위 100%, 1위 질문 되풀이 7.1%. AI 자기지칭 691 + 「JWST 2021년 발사 예정」류 → 지식 마감 2021 = GPT-3.5 계열[추론] → D2-0068 ② 사람 결정.
- 외부: peS2o 300만(s2ag 초록 88%, 29.7억 토큰, 라이선스 표기 없음), Gutenberg 27,107 중 고유 22,546(23.4억 토큰, Readme 어절 2배 틀림).

**Why:** 121 원천 행·어댑터(augmentation 필터·id_fields)·replay 구성·RLHF 사용 결정의 근거.
**How to apply:** 121 어댑터 산출 대사 기준값은 scan.json corpus.by_aug·by_inst. 「RAG 19.6%」 류 옛 서술을 보면 이 결과로 정정. [[data-docs-2026-10-17]] [[qa-quality-2026-10-16]] [[new-corpora-scan-2026-10-17]]
