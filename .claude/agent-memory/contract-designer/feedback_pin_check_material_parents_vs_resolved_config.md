---
name: feedback-pin-check-material-parents-vs-resolved-config
description: 「같은 판」 고정 검사의 판정 재료를 상류 manifest 부모로 적기 전에 그 생산자 tool.toml parents 를 확인 — 제어 입력은 resolved_config params 에만 있다
metadata:
  type: feedback
---

판 고정 precheck(예: eval `inputs.law_train_pin`·`inputs.calc_sheet_pin`)를 「그 산출의 X 부모」로 적었다가 재감사 S19(2026-11-19)에서 틀림 — trainset 은 `registry_final`·판정 시트·near_index 를 부모로 두지 않는다(tools/trainset/tool.toml 주석). 값은 산출 폴더 `resolved_config.yaml` 의 `params.<역할>.content_id` 에만 있다(JSON 본문, 머리 주석 3줄).

**Why:** 문안대로면 검사가 늘 실패하거나 구현자가 「부모 없으면 통과」로 약화한다. 생산자에 부모를 더하면 그 도구 소스가 바뀌어 진행 중 단계가 낡는다.

**How to apply:** 상류 산출을 재료로 쓰는 검사를 적을 때 실제 승인 산출 manifest parents 와 resolved_config 를 한 번 열어 보고, 부모가 아니면 resolved_config 입력 참조로 적는다(선례 mix `inputs.producer_config_same`). null 이면 실패로 명시. 관련 [[feedback-closure-edge-and-wiring-traps]].
