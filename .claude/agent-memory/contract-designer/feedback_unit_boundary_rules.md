---
name: feedback-unit-boundary-rules
description: 스테이지 안에서 단위를 나눌 때 쓰는 판단 근거 — 소요 차이가 아니라 "그 검사가 어느 단위의 일도 아니게 되는가"와 "계약이 약속한 pass 가 단위로 존재하는가"
metadata:
  type: feedback
---

> **v1(dsm) 에서 이식한 교훈(2026-10-15).** 경로·명령(`dsm …`, `contracts/`, `stage.yaml`, `SP*/`)은 v1 것이다. v2 대응: `pmodel …`, `recipes/police/`, `tool.toml`·`types.toml`, `docs/`. 원칙만 가져가고 경로는 v2 로 읽는다.

`stage.yaml` 의 `units` 를 나눌 때 소요 시간 차이만으로 정하지 않는다. 두 질문이 더 세다.

- **쪼개면 어느 단위의 일도 아니게 되는 검사가 있는가.** 있으면 쪼개지 않는다.
  2026-08-27 `s02#sft`: 원천이 넷이라 넷으로 쪼갤 뻔했는데,
  `sources.yaml#sft_external_pool.local_snapshot.realqa_caution` 이
  "같은 자료의 두 판이 함께 들어가지 않는지 **s02 dedup 이 확인해야 한다**"
  라고 **소스를 가로지르는** 검사를 요구한다. 넷으로 쪼개면 그 검사의 주인이 없다.
- **계약이 "pass 하나만 돈다"고 약속한 것이 단위로 존재하는가.** 없으면 뗀다.
  `corpora.yaml#chunking.tokenizer_dependency_policy.recut_procedure` 가
  재자르기를 "분절 재묶기 pass 하나"로 적는데, 청킹이 채널 단위 안에 섞여 있으면
  `--unit <channel>` 이 정규화·dedup 까지 함께 돌려 **계약이 약속한 것이 실행 단위로
  존재하지 않는다.**

**보존 등급이 갈린 경로는 산출을 가르라는 신호다.** `paths.yaml#retention` 이
`data/material/` 을 `manual_only`, `data/material/chunks/` 를 `regenerable` 로
적었다 — 다시 만들어도 되는 것과 아닌 것이 한 경로 아래 있으면 그 구분이
실행 단위로 내려오지 못한다. **레코드 스키마가 다른 것도 같은 신호다**(문서 vs 질문·답 쌍).

**계약이 산문으로 적은 선후는 `after:` 로 옮겨 적는다.** 2026-08-28 감사: `models.yaml#augment_roles.selection_protocol.when` 이 "**본 생성 전에** 돈다"라고 적었는데 `s03_augment` 의 생성 단위 넷에 `after: [role_select]` 가 없어 다섯이 **같은 물결**이었다. 선언 순서 덕에 우연히 먼저 돌았을 뿐이고 물결은 그것을 보장하지 않는다 — 동시 실행이 켜진 뒤로는 우연도 사라진다. **계약에 "먼저/뒤에"가 적혀 있으면 선언에 그 줄이 있는지 확인한다.**

**Why:** 단위는 "재실행·진행·격리의 입도"이지 작업량 분할이 아니다. 잘못 쪼개면
계약이 시킨 일이 선언에 받을 자리가 없는 상태가 생기고, 그 상태는 게이트에 안 잡힌다.

**How to apply:** 단위를 늘리거나 합칠 때. 산출 경로를 가를지 정할 때.
고친 뒤에는 [[feedback-verify-baseline]] 의 확인 셋을 돌린다.
관련: [[feedback-identity-design]] · [[feedback-design-doc-sync]]
