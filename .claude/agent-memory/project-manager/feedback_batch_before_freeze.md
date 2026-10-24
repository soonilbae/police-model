---
name: batch-before-freeze
description: 동결 전 사전 점검으로 결함을 모아 재실행을 한 번에 묶고, 동결 뒤 문서 수정은 「도구 src 사본으로 가는 값 금지」 조건을 붙여라
metadata:
  type: feedback
---

① 구현자가 첫 전량 실행을 내면 바로 동결하지 말고 data-engineer 에게 **사전 점검**(「판 N 기준 결함 목록」, 결론 아님)을 시켜 계약 위반·빈틈을 모은 뒤 계약 수정·구현을 한 묶음으로 재실행한다. ② 감사(contract-auditor)는 선언이 바뀌면 산출 전에 한 번 돌려, 정체성에 닿는 모순(resolved_config 머리 등)을 재실행 전에 잡는다. ③ 동결 뒤 문서 정리를 맡길 때는 「tool.toml [errors]·[measures] 주석·[parameters]·contract_version 처럼 도구 src 사본(errors.py·meaning.py)으로 복사되는 값은 건드리지 마라, `python -m pmodel_ingest toolspec --check` 같음 유지」를 명시한다.

**Why:** 2026-10-16 ingest 회차 2 에서 판 3 사전 점검이 괘선 표 범위 빈틈을 찾아 판 4 로 한 번에 묶었고, 감사 1차가 재실행 머리 줄(content_id 에 박힘) 모순을 실행 전에 잡았다. 반대로 ux 결함 수정(src 변경)은 내용이 같아 새 판 없이 기존 v4 에 정착하면서 manifest derivation_key 가 낡아 이후 매 실행 12분 재생성이 됐다(설계 §6.3 L2, `_index/by-key` 미구현).

**How to apply:** 첫 실행 보고 → 사전 점검·선언 감사 병렬 → 묶음 수정 → 재실행 1회 → 동결 지문(`work/team/freeze_*.sha`: src 파일 sha 의 sha) → 검증자. 재현성 두 번째 루트는 구현자 실행과 병렬로 내가 work/ 아래에 돌리면 시간을 아낀다. 관련: [[freeze-before-verify]] · [[verify-own-test-harness-before-blaming-tool]]
