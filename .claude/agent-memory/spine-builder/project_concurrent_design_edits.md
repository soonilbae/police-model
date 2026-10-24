---
name: concurrent-design-edits
description: contract-designer 가 같은 회차에 설계 §6.3·§6.6 을 고치면 문구가 몇 분 사이 여러 번 뒤집힌다 — 스냅숏 후 cmp 로 안정 확인하고 마지막 판에 맞춘다 (2026-10-15 실측)
metadata:
  type: project
---

2026-10-15 D2-0059 회차: `docs/design/architecture.md` §6.6 resolved_config 규칙이 22:34~22:45 사이 세 번 바뀌었다(머리 세 줄+파일 sha256 → 머리 없음+본문 canonical config_hash → 다시 머리 세 줄+resolved_config_sha256). 내가 중간에 쓴 spine.md·코드를 설계자가 읽고 따라온 것으로 보인다.

**Why:** 동시 편집 중인 문서를 한 번 읽고 구현하면 끝날 때 어긋나 있다. 매번 뒤쫓으면 회차가 끝나지 않는다.
**How to apply:** 구현 직전에 설계 파일을 scratchpad 로 복사해 두고, 보고 직전에 `cmp` 로 바뀌었는지 확인한다. 바뀌었으면 마지막 판에 맞추고 보고에 「설계 문구 몇 시 판 기준」을 적는다. 변형별 코드·테스트도 scratchpad 에 스냅숏해 두면 되돌릴 때 다시 쓰지 않아도 된다.
