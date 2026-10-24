---
name: split-impl-by-module-set
description: spine 같은 큰 구현은 구현자 둘(겹치지 않는 모듈 묶음)+시험 작성자 하나로 병렬, 계약 변경은 조율자가 셋에게 같은 판 번호(spine.md mtime)로 통지 — 줄 상한·오프라인 lock 은 첫 배분에 적어라
metadata:
  type: feedback
---

P0 spine 회차(2026-10-22)에서 spine-builder 둘(실행 쪽·장부 쪽, 파일 겹침 0)과 test-engineer 하나를 계약만 보고 동시에 돌렸고 잘 됐다. 계약이 회차 중 6번 바뀌었는데, 매번 contract-designer 가 spine.md mtime 을 멈추고 「구현을 고쳐야 함」 목록을 내면 내가 그 판 시각과 함께 셋에게 각자 몫만 통지했다.

**Why:** 구현자·시험 작성자가 같은 판을 보지 않으면 서로 다른 계약으로 짓는다. 감사(contract-auditor)는 실제로 구현이 계약을 어긴 자리(봉인 1회 소진, 완료 판정 두 벌)를 3회에 걸쳐 잡았다 — 시험이 다 통과해도 감사가 따로 재현해야 보이는 결함이 있었다.

**How to apply:** ① 첫 배분에 「manifest.py·keyindex.py 바이트 불변(ingest 사본)」「줄 상한 여유」「오프라인 lock 불가 시 멈춤」을 넣는다(typer·rich 가 uv 캐시 형식 문제로 lock 실패 → argparse 로 조율자 결정). ② 되돌림 2회차부터는 같은 파일을 두 손이 고치지 않게 한 구현자에게 몰아준다. ③ 매 동결마다 `freeze_*.sha` 지문을 만들고 감사 재현 스크립트를 내가 직접 다시 돌린다. ④ 저장소 안 음성 대조를 늘리면 전체 시험이 6→14분으로 는다 — slow 표식을 같이 준비시킨다. 관련: [[freeze-before-verify]] · [[verify-child-reports-yourself]] · [[batch-before-freeze]]
