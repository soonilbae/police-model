---
name: new-corpora-scan-2026-10-17
description: 새 AI Hub 6종(009·017·023·029·민원 23/24) 스캔 결과 — 원천 전부 라벨 중복(35.35 GiB 삭제 후보), 029 text 정제 결함·unscramble 사본, 009 indeed LLM 흔적
metadata:
  type: project
---
2026-10-17 스캔. 스크립트 scripts/research/2026-10-17_new_corpora_scan/run_all.sh(약 15분), 산출 work/research/2026-10-17_new_corpora_scan/{scan.md, scan.json, parts/, samples/}.

- 사람 기준 「라벨이 본문을 품으면 원천 삭제」 → 6종 모두 삭제 후보, 단위 = 각 `source/` 통째, 합 37,951,507,514 B. raw-data zip 중앙 디렉터리 CRC 전수 일치(zipfile 로 풀지 않고 읽음).
- 009 원천 .txt = 라벨 JSON 사본(CRC 동일 99%). wizard 발화 「indeed」 611건 → D2-0077 human 재검토 요청. `nu` 접두 변형 80쌍.
- 017 결함 원천은 끝 쉼표 + 날 탭 둘(strict=False 필요). 응답불가 문항도 answers.text 가짐.
- 023 xlsx = Q·A 두 발언뿐, original 은 PDF URL — 회의록 전문 없음. context_learn·summary 는 생성문 정황.
- 029 TSV 6열 = id·original_text·text·wc·cc·noise(②③ 순서 주의), 깨진 행 37,797(날 탭). **text 필드는 괄호·한자·영문 삭제로 낱말이 붙음(6.8%) → original_text 추천**. unscramble 은 번호 묶음 문단 100% 사본, 같은 id 가 다른 문장. INFO.json 통계는 틀림. split = KDC 로 나뉨. 어절 105%(전량).
- 민원: 라벨 1파일 = 상담1+지시1, 연결 (기관, source_id) — 기관은 members.tsv zip 열에만. LGU+ <TAG> 마스킹·태그 오타, 공공은 _x000D_·공무원 실명.

**Why:** 원천 삭제 실행·sources.toml 행·ingest 어댑터 설계의 근거.
**How to apply:** 삭제 후 검사는 members.tsv 원천 행 = 삭제 기록으로 대사. 어댑터 산출 대사 기준값은 scan.json summary_rows. [[data-docs-2026-10-17]] [[qa-inventory-2026-10-16]]
