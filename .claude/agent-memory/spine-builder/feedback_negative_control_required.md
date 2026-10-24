---
name: negative-control-required
description: 검증 장치는 "일부러 깨뜨려 잡히는지"를 보여야 완료로 인정된다 — 고치기 전 실패 출력까지 보고에 실을 것
metadata:
  type: feedback
---

> **v1(dsm) 에서 이식한 교훈(2026-10-15).** 경로·명령(`dsm …`, `contracts/`, `stage.yaml`, `SP*/`)은 v1 것이다. v2 대응: `pmodel …`, `recipes/police/`, `tool.toml`·`types.toml`, `docs/`. 원칙만 가져가고 경로는 v2 로 읽는다.

새 기능·수정에는 **재현 시험을 먼저** 만들고, 고치기 **전에 실패하는 출력**과 고친 뒤 통과하는 출력을 함께 보고한다. 반대 방향으로 고장 내지 않았다는 **음성 대조**도 짝으로 넣는다.

**Why:** 이 프로젝트가 가장 싫어하는 상태가 "등록만 하고 실제로 도는지 모르는" 것이다. 정상 경로를 한 번 돌려 보는 것으로는 "조용히 틀린 답"을 다시 못 잡는다 (`pipeline/selftest.sh` 머리말이 그 이유를 적는다).

**How to apply:** `pipeline/selftest.sh` 에 절을 더한다. 시험이 고치기 전에 **실패하지 않으면** 그 시험은 해당 고장을 재고 있지 않은 것이므로 다시 만든다. 완료 보고에는 합격/불합격 수를 적는다 — 불합격은 반드시 0.

관련: [[selftest-baseline-and-conventions]]
