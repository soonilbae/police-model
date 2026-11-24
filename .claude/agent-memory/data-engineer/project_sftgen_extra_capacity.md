---
name: project-sftgen-extra-capacity
description: sftgen 추가 생성 여력(D2-0628 ②) — 지난 run 은 소관 조각 100% 사용(조각당 3자리 상한), 남은 후보 합 12~18천 채택 어림 ≪ 6~8만, 목록 164건 sha, 스크립트 위치
metadata:
  type: project
---

2026-11-21 측정. 지난 bulk core 5원천: 조각 전부 사용(part 없음·seed 0·max_items_per_chunk 3·설명형 30%), 자리 27,182→채택 8,334, 서버 22.1h(자리당 2.8~4.3초·채택당 9.2~23.5초, 동시 32, 판정 끝점 gpt-oss 가 병목).
- 남은 후보는 같은 조각의 상한 밖 자리 27,495(매뉴얼 19.2k) → 채택 어림 7.2k(situation_to_rule 이 20%대). 기출 법령 80개(소관 밖) 2.4~6.9k, 학술지 1~4k(설명형 몫 상한이 막음).
- 6~8만은 경찰 원천만으론 불가; 판례·AIHub 판결 등 새 층만 가능(계약 §5.3 판례 null, 코드 변경 필요). 서버 시간은 원천 무관 약 160~260h.
- 법령ID 는 src 필드 `법령ID`(6자리) → src_filters 로 config 만으로 거를 수 있음. reuse+max_items 상향=상위집합 산출.
- 목록 recipes/police/clean_tables/police_statute_ids.tsv sha 09b5e230…500c4 (164건=소관 84 ∪ 기출≥3 96, 겹침 16).
**How to apply:** scripts/research/2026-11-22_sftgen-capacity/{capacity,law_extended,journal_cand,estimate}.py, 결과 work/research/2026-11-22_sftgen-capacity/. 제품 모듈 import 는 .venv/bin/python -I + sys.path.insert(tools/sftgen/src).
