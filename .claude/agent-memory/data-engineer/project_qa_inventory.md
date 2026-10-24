---
name: qa-inventory-2026-10-16
description: corpus QA·라벨형 원천 11종 실측(2026-10-16) — 스크립트 위치, 원문 결합 a/b/c 분류, 함정(MCQ 정답 첫 보기·RM 순위=위치·151 표 오프셋=context+table·split 문서 걸침)
metadata:
  type: project
---
2026-10-16 사람 지시(「ingest 에서 QA 도 체계적으로 추출해 sft·rl·bench 에 쓰자」)로 QA 인벤토리를 만듦.
산출 work/research/2026-10-16_qa_inventory/{inventory.md, inventory.json, parts/, samples/}, 스크립트 scripts/research/2026-10-16_qa_inventory/(p_*.py 원천별, 전부 1분 안쪽; x_nfc.py 만 7분).

- 원문 결합: a(레코드 안 원문) 민사법·019·151·016·RAG·114 / b(id 만) 형사·행정 LLM(원천 CSV 짝 86~95%)·115 쟁점(SbL_<사건번호> 짝 99.99%) / c 115 질의회신·RLHF·신뢰성.
- 함정(전수 ㉠): 151·016 MCQ 정답=options[0] 100%; RLHF RM answer0i=i위 100%, 1위 8.1% 가 질문 되풀이; 신뢰성 Harm·Help label 항상 [0,0,0,1,1]; 151 tableqa answer_start 는 context+tbs.table 이어붙인 문자열 기준(context 만으론 0); 151 TL/VL 겹침은 context_id 로 안 잡히고 문자열 해시로만(3,686).
- 형사·행정은 라벨 split 과 원천 CSV(TS/VS) split 이 독립 — 원천 디렉터리를 split 근거로 쓰면 안 됨.
- corpus-review 「신뢰성 원천 csv 일부 cp949」 는 재현 안 됨(83,000 전부 UTF-8). iconv -f cp949 로 미리보기하면 UTF-8 이 깨져 보여 같은 오판이 남 — 내가 처음에 그렇게 봤음.
- 데이터 설명서·약관 파일은 corpus·raw-data 어디에도 없음 → 코드표(019 disposalform, qa_type)는 [추론]뿐.

**Why:** QA 추출 설계(공통 스키마·doc_ref·split·위치 보존)의 근거 수치. 추출기 산출이 나오면 이 수치로 수지 대사.
**How to apply:** QA 추출 도구 검증 때 레코드 수·채점 필드 비율을 inventory.json summary_rows 와 대조. python -I 는 스크립트 디렉터리를 sys.path 에 안 넣으므로 각 스크립트가 sys.path.insert 로 common.py 를 부름.
