---
name: feedback-surrogate-and-spine-name-conventions
description: 가림 표지 대체·measure 이름 바꾸기·자원 파라미터를 설계할 때 숨은 함정 — 표지 셈 정규식, spine 이 이름으로 읽는 measure, cache_ignore, 결정 문구가 원래 값을 전제할 때
metadata:
  type: feedback
---

2026-11-02 prep 판 2 회차 3(D2-0325 가상 값 대체)에서 걸린 것:
- 원천 가림 표지를 `<[A-Z]+>` 로 세면 밑줄 표지(`<MOBILE_NUMBER>` 등 20종+)를 통째로 놓친다 — 조사가 8종이라 한 것은 이 정규식 탓. 표지 목록은 「원천 표지 → 종류 대응표 + 표에 없으면 멈춤」으로, 멈춤은 그 표지를 쓰는 원천(`mask_tags` 선언)에만(KCI `<ABSTRACT>` 같은 대문자 꺾쇠 낱말이 글로 있음).
- 사람 결정 문구가 원래 값을 전제하는 경우(「날짜를 같은 날 수만큼 이동」「같은 자리 수」「같은 표지 같은 값」)는 가린 표지엔 성립하지 않음 — 재해석해 구현하지 말고 추천값을 넣되 「사람 확인 대기」로 올린다.
- measure 이름을 단위 규칙으로 바꿀 때 spine 이 이름으로 읽는 것(`<도구>.ledger` — `pmodel show` 가 끝이 `.ledger` 인 이름에서 단위를 읽음, cli.py)은 바꾸지 않는다.
- 결과를 바꾸지 않는 자원 값(메모리 상한)·승인 값은 `[tool].cache_ignore` 로 실행 키 밖에 둘 수 있다(spine recipe.py; measures.json 은 content_id 밖).
- 설정 나누기 시험은 판 2 최상위 키 아래 잎을 그 키 하나로 접으므로, 새 설정은 기존 판 2 키 아래 잎으로 두면 기준선을 안 건드림. 옛 키 삭제는 「키가 사라짐」 검사로 깨짐.

**Why:** 첫 초안이 8종만 다뤄 민원 문서 상당수에 표지가 남을 뻔했고, measure 개명이 spine 화면 규약을 깰 뻔했다.
**How to apply:** 원천 표지·패턴을 셀 때는 조사 정규식의 범위를 먼저 의심하고, 이름을 바꾸기 전 `pmodel_core` 에서 그 이름을 grep. 관련: [[feedback-config-value-frozen-by-split-test]], [[feedback-precondition-and-decision-deviation]]
