---
name: project-ga-bench-sample-check
description: 평가 자료 (가) 9행 표본(rows:100) 독립 대조 2026-10-30 — 전부 일치, KBL criminal2019=2020 문항 복제, 외삽 8배 과대, pbench ids 표본 실행법
metadata:
  type: project
---

스크립트 `work/ingest-ga/de/check_sample.py`(원천 앞 100행 독립 대조, 불일치 0), 평가용 목록은 `work/ingest-ga/de/ids-params-limit.json`(params.limit 로만 표본 입력 허용).
- 원천 전체 독립 셈: 합 92,675·지문 342/82·KBL 제외 1 = 계약 일치. 기출 PDF 7 = raw 만(3,606,658 B).
- KBL bar_exam criminal2019.json 과 criminal2020.json 은 40문항 질문·보기 위치별 동일, 정답 gt 33건 서로 다름(원천 결함). 보기 글 중복 보기 있는 정답 3(KBL reasoning).
- 외삽: KoBBQ rows:100 은 920초 예상, rows:2500 은 108초, 실측 6초/4780기록 → 작은 표본은 고정비를 곱해 8배 과대. 계약 「수 초~수십 초」도 어긋남(실제 약 1.5~2분).
- spine 으로 표본 holdout_ids 불가(pbench 는 --sample 불가, --limit 은 승인된 qa 필요); 직접 CLI 는 params.limit 로만. input_is_sample 안내문이 없는 `--limit` 플래그를 가리킴.
**Why:** 다음 전체 실행·승인 때 같은 함정 반복 방지. **How to apply:** 전체 실행 후 check_sample.py 의 expected 로 전수 대조로 확장(M=10**9).
