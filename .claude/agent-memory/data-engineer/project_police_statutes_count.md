---
name: project-police-statutes-count
description: 경찰 출제 법령의 법령 조문 과제(law-sft 18.1만) 셈 — 소관 경찰청 1,473·기출 언급 포함 층별 수, 총량 위 끝 15.1→17~20만, 스크립트·목록 위치
metadata:
  type: project
---

2026-11-21 D2-0625 ① 측정. law-sft 승인 판 8ddd0104b1fc(181,419 = article_number 139,313 + cloze 40,606 + deadline_calc 1,500), 문서 id→법령명·소관부처는 prep/law-clean/5d7fc3014a2d(5,628문서·이름 유일).
- A(소관=경찰청 84이름) 1,473 · A∪기출(2022~2025 1,810문항 언급≥1) 28,947(274이름 중 B) · ≥3문항 14,119 · ≥5 9,967.
- 위 끝(경찰≥0.60 전체·반복 없음, p=1.0): 15.1만 → 17.4만(≥3)·19.9만(≥1). 법령 조문 과제는 전부 재작성 대상 꼴(mcq·cloze·date).
- 경찰 소관 법령 조문은 held-out·distractor·blocklist 로 이미 얇음(경찰관직무집행법 11건).
**Why:** 총량 15만 한계가 법령 조문 과제만으로는 풀리지 않음 → sftgen 추가 필요.
**How to apply:** 스크립트 scripts/research/2026-11-22_police-statutes/(count_police_statutes.py·totals.py), 목록 work/police-statutes/police_statutes.tsv. 레코드에 법령명 칸 없음 → source_doc_id 앞 6자리=법령ID 로 대조. 기출 JSON 은 깨진 JSON(정규식 파싱).
