---
name: project-ga-full-run-check
description: 평가 자료 (가) 9원천 전체 실행 점검 2026-10-31 — 전수 대조 일치, 평가용 목록 판 2(001fb62dd3b3) 92,602단위, AI Hub 표본 겹침 거짓 양성 1건, 스크립트 위치
metadata:
  type: project
---

- 독립 전수 대조 `work/ingest-ga/de/check_full.py`(원천 전체 읽어 기록·지문·장부·권리·raw sha), `check_full2.py`(manifest 대 디스크·장부 보존식·id 중복), `check_ids_full.py`(목록 단위·성분 독립 재계산). 산출물 위치는 `work/ingest-ga/full/*.log` 의 「qa/text/raw =」 줄에서 읽음(output 에 판이 여럿 — 최신 = 판 3).
- 결과: 합 92,675 → KBL 선언 제외 73(2020 형법 40 전부 + 2019 33, 2019 의 7 만 남음) → 92,602, id 중복 0, 지문 342/82/288/78,848, 권리 27개 산출물 모두 학습 deny·평가 allow. measures.qa_dup_groups 는 triage.dup_group(정확 중복) 기준이지 group_id 묶음이 아님(KoBBQ 7,648 group_id 묶음 대 measure 0).
- KoBBQ 정답 위치 C 50%(19,712·19,712·39,424) 원천 성질. ingest.peak_rss_mb(KoBBQ 1,012)는 time -v 최대(2,245 MB)의 절반 — 다른 원천은 일치.
- 평가용 목록 판 2 = `output/pbench/id-registry-eval-v0/001fb62dd3b3`(판 1 7278d951881b 은 표본 5,854단위 — 쓰면 안 됨). 성분 77,862·원천 사이 291(KBL·KCL·KMMLU-Pro), final_reserve 420 = 2026 기출 전부. 도구 CLI 27초·815MB.
- 겹침: `work/ingest-n/de2/overlap_full.py` → `work/ingest-n/overlap/REPORT_full_eval.md`. 4분 18초·551MB. 적중 1건(polqa_v1 ↔ mrc151, 법령명 24자 겹침 = 거짓 양성), 2026 기출 0. 짧은 줄기 방식은 (나) 표본 9천만 자를 5,782번 훑어도 4분.
**Why:** 다음에 AI Hub 전체 실행 후 같은 대조를 돌릴 때 재사용. **How to apply:** (나) 산출물이 전체판이 되면 na_texts 의 로그 경로만 바꿈.
