---
name: project-casegen-cg4
description: casegen CG4(범죄사실 인용 막기 D2-0602) — 판정 칸은 범죄사실을 번호 없이 계속 봐야 함·건조 실행 전후 대조(git archive 사본엔 recipes/clean_tables 도)·판단 절이 원천 날짜를 다시 적음
metadata:
  type: project
---

casegen CG4(2026-11-21)에서 부딪힌 것.

- 범죄사실 번호를 빼도 **판정 칸은 범죄사실이 필요**(바꾼 사실 대조·판결 표기) → 번호 없는 블록 + `CaseUnit.text`(인용 재대조 원천)에 남김. 문항 칸 원천만 J 번호(적용·판단)로.
- 근거 차단은 `marks.facts_span` 을 `k5_basis` 가 봄 — 생성 C1·사후 `cg.recheck`(_view_of_records → marks_of) 둘 다 같은 함수라 레코드 변조 시험이 그대로 됨.
- 건조 실행 전후 대조: `git archive HEAD tools/casegen` 사본만으론 실패 — testlib 이 `REPO/recipes/police/clean_tables` 를 복사함 → 그것도 풀 것. 회차 전 75/75 범죄사실 근거·원천 날짜 109 → 뒤 0.
- 판단 절이 사실을 다시 적음: 19 사건 J 492 중 원천 날짜 19(3 사건) — 계약 질문 M 으로 보고(가짜 끝점은 첫 J 만 인용해 안 보임). [[feedback-suspect-your-own-metric]]
- 지명 정규식 `…(로|길)` 은 「쪽으로」 오탐 — 훑기 자는 시·군·구·읍·면·동만.
- `python -I` 는 PYTHONPATH 무시 — 훑기 스크립트는 py.sh(-I 없이), 하위 프로세스는 testlib 이 SRC 를 PYTHONPATH 로 줌. [[project-casegen-cg2]]
- **레코드 meta.gen.judge.quotes 가 판정 인용을 그대로 실음**(cgchk 레코드 짓기) — 「판정 글은 레코드에 안 실림」이라 문서에 적었다가 data-engineer 가 잡음. 원천 글을 판정 칸에 더 보이면 meta 로 새는 길도 grep 할 것 → quote_in_facts 거름 + cg.recheck.
