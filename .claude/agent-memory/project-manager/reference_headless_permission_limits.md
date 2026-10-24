---
name: headless-permission-limits
description: 헤드리스 auto 모드에서 packages/pmodel-testing 쓰기와 retire 점검 실행이 자식에게 거부될 수 있다 — 우회시키지 말고 사람 몫으로
metadata:
  type: reference
---

2026-10-16 ingest 회차 2: test-engineer 의 `packages/pmodel-testing/src/pmodel_testing/{dialect.py,static.py}` 쓰기와 contract-auditor 의 `python -m pmodel_core.retire` 실행이 auto 모드 분류기에 「공유 자원」으로 거부됐다. `packages/pmodel-core/tests` 쓰기는 허용됐다. 우회(다른 에이전트에게 시키기)는 권한 세탁이므로 하지 않고, 같은 판정을 도구 시험 안에 두게 한 뒤 「사람이 해야 하는 것」에 올렸다. retire 점검(읽기 전용)은 조율자가 직접 돌릴 수 있었다.

**How to apply:** 공유 오라클 수정이 필요한 회차는 시작 보고에 「pmodel-testing 쓰기 허용 필요」를 미리 적는다. 관련: [[contract-decides-not-human]]
