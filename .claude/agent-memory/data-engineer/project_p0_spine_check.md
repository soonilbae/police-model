---
name: p0-spine-check
description: P0 spine S4 점검(2026-10-22) — ingest 26개 키 쓰기 없이 재계산하는 법, pmodel status 를 실 output 에 읽기 전용으로 돌리는 법, smoke _partial 잔재 발견
metadata:
  type: project
---
- ingest 키 재계산(쓰기 없음): `scripts/research/2026-10-22_p0_spine_check/q1_rekey.py` — cli.params_from_run + source_review_of + source_set.inventory(stat 만) + register.derivation, 조회는 keyindex.check_pointer(읽기 전용). `keyindex.lookup` 은 훑기 적중 때 포인터를 **다시 씀**, precheck 는 output 에 `_tmp-probe` mkdir/rmdir — 실 output 에 쓰지 말라는 회차엔 둘 다 피한다.
- ingest derivation_key 입력: recipe.yaml register runs·config.yaml 의 enabled_by/params_from_config 키·sources.toml 항목·tools/ingest/src digest·엔진 판. types.toml·gates.toml·pmodel-core 본체는 안 들어감(_vendor 사본만).
- `pmodel status` 는 저장소에 pmodel.toml 이 없으면 exit 2. 실 output 을 보려면 scratchpad 에 pmodel.toml(절대경로) + tools/recipes **복사본**(심링크는 source digest 「기준 밖」 오류). ingest 는 tool_protocol_missing 이라 status 는 status.json 만 보고 「done」 — 키 신선도는 판정 못 함.
- smoke(stub-a) 는 성공 뒤 `_partial/<key>/make/` 를 남김(ingest 는 지움). spine.md §5.4 쓰기 규약에 성공 시 정리 규칙 없음. smoke spans start 가 전부 0 이라 offset 시험이 약함.
**Why:** 다음 spine/ingest 회차에서 같은 대조를 반복할 때 출발점. **How to apply:** 스크립트 재사용, 위 함정 피하기.
