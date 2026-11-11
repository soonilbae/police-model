---
name: project-d2-0432-audit
description: 2026-11-11 D2-0432 계약 회차(비교 학습 자료 우회 3단계·few-shot eval §16·pbench §19 개발 묶음) 감사 BQ1~BQ14; BQ1 gate 배정 재현 불가·BQ2 겹침 정의 불일치(main/easy 실측 5건); 다음 BQ15
metadata:
  type: project
---

미커밋 작업트리(fc0fa17 + contract-designer 문안) 기준. 코드 미변경 회차.

- BQ1(높음) pbench §19.4 ④⑦: gate 를 저장하지 않고 「같은 함수를 final_aux 생산이 재사용 → 어긋날 수 없다·gate 안 바뀜」 — v0.1 근접 중복이 묶음을 합치면 같은 함수라도 gate 가 바뀜 → 개발에서 본 문항이 봉인으로 갈 수 있음.
- BQ2(높음) eval §16.4 겹침 = 질문만 정규화 vs pbench 분할 단위 = group_id(·줄기+보기). ㉠ suite-main-v0↔easy-v0 질문 겹침 5(holding_polarity) → (c) 5샷 초안 precheck 거부. KMMLU-Redux 1건(2묶음). 기출은 발문 반복으로 더 큼(미측정, 열람 금지).
- BQ3 pbench §19.9 ①②③ 순서 ≠ open.md Q2-152. BQ4 eval contract_version 1 유지 근거가 §15 ③ 기준과 모순. BQ5 config bench.fewshot.exclude_same_doc_or_question 「eval 이 읽음」 vs §16 파라미터 없음·easy 에 mcq 키. BQ6 compare_mix·기준점이 baseline.smoke_models(「배선 확인용·보고 밖」) 를 읽음, candidates 와 다름.
- BQ7 ⑦ 「개발 묶음에서 뺀다」 vs §19.6 「다시 만들지 않음」. BQ8 exam_split 모양·<seed> 미정. BQ9 recipe 초안 ㉠ shots 는 로드 때 거부. BQ10 짝 열쇠 네 목록. BQ11 task 이름 polqa:<과목>. BQ12 1,000·제안값 0 복제. BQ13 장부 행·test_p1_close_te 새 키. BQ14 open.md v1 수치 출처 표기.

통과: 3단계 역할·타입·each_model·이름 충돌 없음, §17.4 코드 주장 전부, census 수치 재계산 일치, 5%/2.7% 재계산 일치.

**How to apply:** 재감사는 BQ1·BQ2·BQ3 먼저.
