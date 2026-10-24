---
name: verify-child-reports-yourself
description: 자식 에이전트의 "했다"를 믿지 말고 조율자가 직접 명령을 다시 돌려 확인하라
metadata:
  type: feedback
---

> **v1(dsm) 에서 이식한 교훈(2026-10-15).** 경로·명령(`dsm …`, `contracts/`, `stage.yaml`, `SP*/`)은 v1 것이다. v2 대응: `pmodel …`, `recipes/police/`, `tool.toml`·`types.toml`, `docs/`. 원칙만 가져가고 경로는 v2 로 읽는다.

subagent 가 보고한 검사 결과를 그대로 옮기지 말고, **조율자가 같은 명령을 직접 다시 돌려** 출력을 확보하라.

**Why:** 사람이 명시적으로 "이 프로젝트에서 '했다고 보고했는데 안 된 것'이 여러 번 나왔다"고 말했다. 실제로 이번에도 자식 보고와 내 실측이 갈린 지점이 있었다(음성 대조에서 사례2 가 어긋난 배터리 수가 달랐고, haerae 층화는 계약 500 인데 499 였다).

**How to apply:** 게이트·selftest·grep 은 조율자가 직접 돌린다. 계약이 안 건드려졌는지는 `git diff`(작업 트리에 미커밋 변경이 많으면 신뢰 불가) 대신 **mtime + 값 재파싱**으로 확인하라. 산출물 실물은 `output-inspector` 를 따로 불러 교차 검증한다 — 자식이 이미 불렀더라도 다시 부를 값이 있다.

관련: [[block-until-children-finish]] · [[negative-control-required]]
