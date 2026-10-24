---
name: feedback-concurrent-implementer-reads-draft
description: 설계 문구를 고치는 동안 다른 에이전트(spine-builder 등)가 동시에 구현 중일 때 — 첫 문안이 이미 구현됐을 수 있으니 문구를 다시 바꾸기 전에 그쪽 문서·코드를 먼저 본다
metadata:
  type: feedback
---

설계 §6.3·§6.6 을 고치는 회차에 spine-builder 가 동시에 같은 절을 구현하고 있으면, 내가 처음 쓴 문안을 몇 분 안에 읽고 그대로 구현한다(2026-10-15: resolved_config 고정 머리 세 줄·resolved_config_sha256·run_context 필드를 첫 문안대로 구현 — 나는 그 사이 「머리 없음·config_hash」로 바꿨다가 되돌림).

**Why:** 조율자가 「spine-builder 가 동시에 이 추천대로 고치기 시작한다」고 알려 주는 회차가 있다. 첫 문안 뒤에 문구를 바꾸면 구현과 설계가 갈라져 되돌림 회차가 하나 더 생긴다.

**How to apply:** 설계 문구를 두 번째로 고치기 전에 `docs/tools/spine.md`·`pmodel_core/*.py` 를 grep 해 그쪽이 이미 무엇을 택했는지 본다. 동등한 안이면 구현된 쪽에 맞춘다. 정말 바꿔야 하면 보고에 「spine-builder 에게 되돌림」으로 분명히 적는다. 관련: [[feedback-verify-baseline]]
