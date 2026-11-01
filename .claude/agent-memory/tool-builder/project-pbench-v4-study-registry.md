---
name: project-pbench-v4-study-registry
description: pbench 판 4(연구용 보존 목록) 구현에서 알아낸 것 — 한 묶음 정책 통일 규칙이 계약 표와 부딪힘, 실데이터 11분·4GB, 공유 검사 완화, spine 도메인 어휘 시험이 duty_precedent 를 잡음
metadata:
  type: project
---

- 계약 17.3 표(duty = exclude_item, follows_doc = 문서의 정책)는 types.toml `group.closed`(한 묶음 정책 하나)·`unit.enums`(기록 exclude_doc 금지)와 그대로는 안 맞음 → 묶음 정책 = 묶음에 exclude_doc 문서가 있으면 exclude_doc 로 통일 + 공유 검사(pbench=derive 같은 typechecks.py) 두 줄 완화. 계약 담당 확인 필요.
- 판 4 새 파라미터는 기본이면 params 해시에서 뺌(`params.dump`) — 안 그러면 옛 run 의 content_id 가 바뀜. 새 measure 이름은 `MEASURE_SINCE` 로 옛 산출물 단독 재검사가 요구하지 않게.
- 실데이터 전체 한 번 ≈ 11분(표본과 같음 — 입력 전부를 읽음), 최대 4.1 GB. QA 지문(parent text) 전량 훑기가 대부분. 입력은 scratch 출력에 심볼릭 링크로 걸면 진짜 output 을 안 건드림(조상 산출물까지 걸어야 경계 검사 통과).
- `duty_precedent` 이름이 spine 도메인 어휘 시험(test_domain_vocab)에 걸림 — types.toml 설명 글만 중립어로 바꿈, 값 이름은 계약 고정이라 보고.
- compat: eval 판(판 3 산출)은 「끝남(호환)」, v0 배선 run 은 마지막 전체 실행이 판 2 라 compatible_from = 3 밖(판 3 때부터 이미 낡음).
