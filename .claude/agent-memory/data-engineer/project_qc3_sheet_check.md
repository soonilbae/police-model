---
name: qc3-sheet-check-2026-11-20
description: eval qcsheet QC3(D2-0571) 건조 산출 점검 — rows 에 id 없음·KCL law_current·음성 대조 결과와 시험 빈틈, 스크립트 위치
metadata:
  type: project
---

qcsheet KoBBQ(f69792000da1)·KCL(454bbc83bd88) 각 80행: rows 에 원 id·꼬리·조각 0건, rows·key row_id 순서 같음, 질문·보기·지시문·KoBBQ 지문(bench_text 문서) 전수 원천 일치, KCL 80/80 law_current·KoBBQ 0, sha 순서 일치.
- 음성 대조: rows 최상위에 item_id 를 넣으면 sheet.fields 가 잡지만 meta·question 에 id 를 넣거나 meta 에 칸을 더하면 sheet.fields 는 못 잡고 eval.qc_sheet_recheck 만 잡는다(meta 칸 검사 없음). postcheck 사본은 `<root>/output/eval/<이름>/<id>` + output/ingest 심볼릭 링크가 있어야 recheck 가 돈다(안 그러면 input_missing).
- 시험 빈틈: 장부 닫힘이 checked_only 에서 미확인, prompt_too_long+qc 혼합 정렬·같은 단위 둘·원천 불일치 거부 미시험.
- 스크립트: work/qc3/de/ (c1·c1b·c1c·c1d·c3·c3b·c4·c6). 셸 heredoc 에 python 넣으면 워크트리 격리 훅이 거부 → Write 로 파일 만든 뒤 실행.
**Why:** 다음 회차(heldeval H4·polqa 시트) 점검 때 같은 함정·재사용.
**How to apply:** c4.py 의 변이 틀을 새 시트에도 쓴다.
