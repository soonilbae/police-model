---
name: feedback-id-overlap-namespace
description: ID 겹침·중복은 네임스페이스 안에서만 세라 — 계약에 적힌 겹침 수치를 그대로 믿지 말고 방법까지 재현해 보라
metadata:
  type: feedback
---

> **v1(dsm) 에서 이식한 교훈(2026-10-15).** 경로·명령(`dsm …`, `contracts/`, `stage.yaml`, `SP*/`)은 v1 것이다. v2 대응: `pmodel …`, `recipes/police/`, `tool.toml`·`types.toml`, `docs/`. 원칙만 가져가고 경로는 v2 로 읽는다.

식별자 교집합을 셀 때 **서로 다른 네임스페이스의 ID 를 한 집합에 넣지 마라.**
한국 법률 자료의 일련번호(판례·결정례·법령·해석례·행정심판재결례)는 전부
맨 정수라 합치면 **우연히 충돌한 것이 겹침으로 잡힌다.**

**Why:** 2026-08-27 실측. `contracts/sources.yaml#precedent_aihub_criminal.
overlap_with_precedent.overlapping` 이 7,836 이었는데, 판례일련번호만 대조하면
**6,333** 이다. 차이 1,503건은 결정례 일련번호가 판례 일련번호와 충돌한 것이었다
(결정례만 따로 대조해도 정본과 1,671건이 "맞는다"). 계약의 방법을 코드로
재현했더니 7,836 이 정확히 나와 원인이 확정됐다. 같은 구조로
`unique_case_ids: 45658` 도 네 네임스페이스를 합친 수였다(파일은 45,882).

**How to apply:** 겹침을 stats 에 낼 때 ㉠ 내 방법으로 잰 값 ㉡ **계약의 방법을
재현한 값** ㉢ 계약이 뭐라 적었는지 를 **셋 다** 적는다. 셋이 다르면 어느 것이
틀렸는지가 저절로 보이고, 계약을 고치지 않고도 보고할 수 있다. 겹침은 대칭이므로
소스 순서 때문에 못 잰 쪽에는 "상대 stats 를 보라"고 경로를 적어 둔다 —
"대조 못 함"만 적으면 다음 사람이 값이 없는 것으로 읽는다.

**같은 자리의 두 번째 함정** — 소스 **안**의 중복도 따로 세라. legal_analysis 는
본문 파일 98,456건에 고유 판례가 53,802개뿐이었다(중복 45.4%). 두 벌은 빈 줄만
다르고 내용은 같아서 **해시 기준 중복 제거로는 안 잡히고 ID 기준이라야 잡힌다.**
그 중복이 `channel_body_tokens` 에 그대로 들어가면 기대값 승인 때 채널 기준선이
부풀린 채로 굳는다.

같이 볼 것: [[feedback-numbers-explain-themselves]] · [[feedback-report-dont-fix-contracts]]
