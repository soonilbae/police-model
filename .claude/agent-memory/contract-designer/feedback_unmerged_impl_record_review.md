---
name: feedback-unmerged-impl-record-review
description: 구현 회차 기록(§NN.21 꼴)을 검토하라는 지시인데 master 에 그 절이 없을 때 — 병합 보류 가지에만 있음, git show 로 읽고 master 문서 끝에는 덧붙이지 않음
metadata:
  type: feedback
---

구현 회차의 「설계 범위 안의 결정」 기록 절이 master 에 없으면 병합 보류 가지(장부 행에 커밋 해시)에만 있다 — `git show <해시>:docs/tools/<도구>.md` 로 읽고, 코드 확인도 `git show <해시>:<경로>` 로 한다.

**Why:** 2026-11-30 sft §42.21(회차 A, 924bcd7)이 cpt 본 run 뒤 병합 예정이라 master 엔 없었음. 그 가지는 문서 끝에 절을 더해 두었으므로 master 에서 같은 파일 끝에 덧붙이면 병합 충돌.

**How to apply:** 승인한 결정은 해당 본문 절(중간 자리)과 「폐포·설계 범위」 절에 「〔날짜 구현 X ⑨ 승인〕」 꼴로 올리고, 파일 끝·그 가지가 고친 줄은 피한다. 승인/정정/보류 판정 전 각 결정을 가지 코드에서 grep 해 문안과 실제가 같은지 본다(예: edges.bos_same 은 칸 없음↔있음을 어긋남으로 봄 — 기록 문장만으로는 안 보임).
