---
name: blend-relevance 판 14 검사 2026-12-03
description: blend-pilot-relevance 3373923416d1 수지·rel-1 전수 재판정·xdup Jaccard·담금질 문답 전부 일치, 설계 쏠림 6건(경찰 문서 표집 8%·019 xdup 밖), 스크립트 위치
metadata:
  type: project
---

output/mix/blend-pilot-relevance-gemma-4-12b-base/3373923416d1 검사(work/data-engineer/blend-relevance-2026-12-03/, REPORT.md). 수지·등급(26,761 문서 독립 재판정 0 어긋남)·같은 판결(Jaccard)·문답(근거 줄 3,395/3,395 원문 존재, 진위 극성 100%) 전부 통과.

**Why:** 구조 결함은 없고 설계 선택 쏠림이 핵심 — 경찰 문서 `sample_share` null 이라 8% 표집(수사 교재 2→0, 교재 24→2), 경찰 소관 법령(경찰수사규칙 등) 핵심 목록 밖, 019 가 xdup 원천 밖(019 사건번호의 72% 가 판례와 겹침, 같은 판결 27/28).
**How to apply:** 같은 산출을 다시 볼 때 s*.py 재사용(common.py 가 parents.txt·docs 장부·idx 읽기). 함정: ① measures 의 `precedent_low_relevance` 분자·분모는 원문+경계(2/등장), 장부 text_tokens 와 정확히 2×등장 수 차 ② 문답 문서는 bin 순서상 원문 앞일 수 있음(학습 순서는 cpt 가 고침) — 계약 조건은 「같은 구간이나 앞 구간」 ③ bin 본문은 코퍼스 원문과 다름(준비 뷰가 표 본문·참고문헌 제거) ④ `python3 -I` 에는 tokenizers 없음 → /home/police-model/.venv/bin/python 사용.
