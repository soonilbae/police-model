---
name: project-trainset-r3-qa
description: trainset 회차 3(QA 과제·선호 쌍): 실데이터가 잡은 셋(여러 줄 스팬 gold 실패·doc_ref 중복 문서 B5 오탐·민사 인용 대조 공회전)·계약 두 문장 충돌·건조 실행 캐시 함정
metadata:
  type: project
---

trainset 구현 회차 3(2026-11-16): QA 과제 T1·T2(T2′)·T3·T11·T13·선호 쌍 T3′·답 없음 실행 몫·근접 적중 주인 나눔 measure.

**Why / 알아낸 것(합성 fixture 는 못 잡고 실데이터 건조 실행이 잡음):**
- MRC 스팬의 7%대(016 3,126건)가 **여러 줄** — 답 줄 추출(answer-line-1)이 한 줄만 읽어 `reward.gold_passes` 가 실패. postcheck 가 manifest 전에 막음(D2-0048 이 실제로 일함) → 강화학습만 `multiline_span` 보류.
- 형사·행정 법령 문답의 doc_ref 문서(원천 안 법령 글)는 law-clean 과 중복이라 prep 표시가 duplicate 로 학습 뷰에서 뺌 → doc_ref 문서 뷰 빠짐을 B5 로 보면 T2 의 16%(6,249)가 거짓 marked. T2 지문은 statute 조 글이므로 doc_ref 문서는 보존 대조만.
- 민사 판결 문답: 지시 유형 「법조문 제시」(62%)를 빼면 남은 답에 조 인용이 0 → 「인용 조 실재」 검사는 공회전(0 이 규칙 결과가 아니라 대상 없음). 자를 의심하라([[feedback-suspect-your-own-metric]]).
- 계약 §5.1 「강화학습은 정답 글이 프롬프트에 있으면 뺌」을 글자대로면 MRC 스팬 강화학습 0 → §6.3 의 a = 0 과 부딪힘. 지문 과제는 질문만 대조로 구현하고 보고.
- 115 지문 문서(판결·재결문)에 참조조문·판결요지가 그대로 → T1 강화학습 프롬프트는 질문만(TS-13).

**How to apply:**
- 건조 실행은 cli.run_build 를 in-process 로 임시 루트에 커밋(사후 검사까지 돎). 시작 전 검사는 따로 돌려 철회 확인만 걸리는지 봄.
- 같은 임시 루트에 코드만 바꿔 다시 돌리면 산출 content_id 가 같을 때 옛 measures.json 이 남는다(measures 는 content_id 밖) — 새 measure 칸을 보려면 새 임시 루트.
- 하네스: for/heredoc 복합·`git -C` 는 거부 — 스크립트 파일(/tmp/ts3/*.py·*.sh)과 단독 `git` 명령.
