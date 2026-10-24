---
name: data-docs-2026-10-17
description: AI Hub 설명서 16종 판독(2026-10-17) — 변환 함정(rhwp export-markdown 표 반복·NFD 파일명), 배포분=선언의 90%, RLHF 1/10·RAG 1/5 사본, 016 쌍둥이 누출, origin 추천
metadata:
  type: project
---
2026-10-17 사람이 /DATA/raw-data/data-doc/ 에 설명서 16종(019 없음) 반입 → corpus/aihub/data-doc/<키>/ 고정, INDEX.md, 정리 docs/data/data-docs-2026-10-17.md. 스크립트 scripts/research/2026-10-17_data_docs/run_all.sh(1분).

- 변환 함정: rhwp `export-markdown` 은 쪽 넘는 표를 쪽마다 통째로 되풀이(설명서는 문서 전체가 표 1~2개라 14배 부풂) → 본문은 `export-text`(쪽별), 표는 `export-tables`. raw 파일명이 NFD(맥 zip) — 셸 경로 리터럴로는 못 엶, os.listdir 로. 그림은 BMP(.bin)·WMF; WMF 는 `rhwp export-svg` 안 data:image/svg 로 꺼내 pymupdf 로 렌더.
- AI Hub 라벨 배포분은 하위마다 선언의 정확히 90.0%(행정·형사 설명서 80/10/10 의 테스트 미배포). 151 은 89.4%, 신뢰성·115 질의회신·114 서브라벨은 100%.
- 사본 불완전: RLHF = 1/10(13,000/33,000/31,000 선언), RAG = 20억 어절의 19.6%·출처 16/27. RAG 설명서는 「데이터 증강」 명시, 청크당 QA 는 언급 없음.
- 016 VL 문항 80% 가 TL 에 같은 지문·같은 답의 재서술 쌍둥이(설명서 「지문 1 = 질문 2 세트」). 016 정답 첫 보기 고정은 설명서가 의도라고 명시.
- origin 추천: 형사·행정·115·151·016 human; 민사·019·114·신뢰성 unknown; RAG·RLHF llm_assisted. llm_permitted 대상 없음.

**Why:** origin_method·split·사본 보충 결정의 근거. 사람 결정 전이라 sources.toml 은 안 고쳤음.
**How to apply:** QA 추출기 대사 때 「선언의 90%」 가 정상값. 설명서 인용은 쪽 번호(export-text 의 `## 쪽 N` = 인쇄 쪽). [[qa-inventory-2026-10-16]] [[qa-quality-2026-10-16]]

2차(같은 날 오후, 설명서3 낱개 11개): 115 「다른 판」 은 바이트 동일. 민사 가이드 = 질문 KoBART-QG·요약 T5 초안 + 답은 트위그팜 사람 + 3단 검수 → llm_permitted(조건부) 추천. 신뢰성 가이드 = 후보 답은 미상 LLM 20개 중 작업자 선택, ans1~5 는 자리별 루브릭(ans3 = 답하지 않음), correct_point = 정보량 점수; 가이드 예시(무해성 ans3=1)와 배포 데이터(전부 0)가 다름 → llm_assisted 추천(평가 전용 예외 필요). 새 4종(022 요약·045 지식검색·046 공감·119 국가기록물+유해질의 10,560)은 전부 크라우드 작성 human. 가이드는 `## 쪽 N` ≠ 인쇄 쪽(민사 N=M+3). PDF 는 uv run --with pypdfium2.

3차(저녁, 019): disposalform 코드표 1 손해배상금·2 손실보상금·3 재산분할액·4 위자료·5 양육비·6 징역·7 금고·8 집행유예·9 벌금·**10 취소**(단일값, 기각·무죄 코드 없음) → 이전 추정 「10=기각」 틀림, 파기+징역 6/10 반반은 다중 해당 설계 탓. 019 판결 태깅·약관 유불리 = 작업자(human), 약관 본문은 저작권 회피로 사람이 재배치·일부 생성. 판결·약관 각 선언 1만 → 배포 9,000(90%). 설명서(아키아카)와 가이드(알엠소프트) 기관 표기 불일치.
