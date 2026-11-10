---
name: project-p2-completion-report
description: P2 prep 완료 보고 2026-11-10 — 기준별 판정(토큰·PII 탐지·QA 품질 라벨 미흡), 수지·보존 시험 통과, 스크립트 위치
metadata:
  type: project
---

P2 완료 기준 점검(2026-11-10, 보고 `work/prep-v2/p2-completion/REPORT.md`, 재생성 `gather.py`→`render.py`→`assemble.py`).
- 수지 닫힘: 정제 32원천 입 9,311,011 +만듦 20,957 −빠짐 2,779 = 9,329,189 = 가로지름 입력; QA 7,243,861 = ingest 합; 0바이트 0; fineweb2 는 50문서 표본·제외.
- 토큰 measure 없음, `prep.pii.protected`=0 은 탐지 생략(pii_mask=[])이라 「안 잼」, QA 는 위생 표시만(`clean_qa_jsonl` 생산자 없음, prep.md 655·956행).
- 보존 시험: reserved 는 레지스트리 doc 단위(kind doc)만 대표 제외 — 속성 `reserved_item` 은 item 단위까지 포함하므로 doc 단위 점검은 registry units(`8b1408a33847`)로 해야 함(속성만 쓰면 거짓 위반 1,004묶음).
- marks 의 dup 는 대표도 가짐(rep_id==id) → 표시 수 ≠ 비대표 수.
**Why:** 완료 판정 때 같은 함정 반복 방지. **How to apply:** 보존·dedup 재점검 시 `reserved_check2.py` 사용.
