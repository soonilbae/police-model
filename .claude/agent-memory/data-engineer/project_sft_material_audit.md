---
name: 지시 학습 원재료 승인 전 감사 2026-11-25
description: 응답 재작성 9원천(respgen 4B)+추가 생성 5원천 승인 전 감사 — 수지 일치, 한자 혼입 4,519·구간 근거에 답 없음 52,937·precedent 근거 지어냄, 판정표, 스크립트 위치
metadata:
  type: project
---

㉠ 2026-11-25 내가 쟀음. 재작성 1,695,294 = 출력 1,640,263 + 빠짐 55,031 일치(원천별·과제별 id 집합까지), 추가 생성 5개 채택 17,651(새 9,381)·ledger 일치, manifest sha 730 전수 통과, 보존 목록(id-registry-v01) 교집합 0, 기출(2026 418·2022~25 996) 13어절 문항 재현 0(판결요지 pass-through 최대 0.47/새 응답 0.33).
- 결함: 한자·가나 혼입 4,519(0.32%, `lang` 한글 몫 규칙이 못 거름), mrc 구간 근거에 답 없음 5.7~7.5%, precedent 참조조문·극성 근거는 증거 입력 없음(`evidence_kinds none`)이라 지어냄, `respgen.gap.nll_new` 가 news·mrc151 에서 1.030658 로 같음(측정 의심).
- 판정: 승인 추천 law·admin·criminal·115 + 추가 5개, 조건부 mrc016·mrc151·news·019, precedent 보류 성향. textbook 추가 감사: 환각·잘림·붙여넣기 없음, 목차 표지 3~4%, 설명형 몫 39.5%.
- 함정: docs/reviews/ 는 .gitignore `reviews/`("절대 들어가지 않는다")라 커밋 불가. 섞기에 task_name 제외 설정 없음(sftmix.py). 13어절·trainblock 은 mix 단계 규칙이라 이 산출엔 안 걸림.
**How to apply:** 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/sftaudit/`(lib.py·rw_audit.py·rw_m2.py·expo2.py·reg_check.py·sg_audit.py·rules_sftaudit.py), 보고서 docs/reviews/2026-11-25_sft-material-audit.md.
