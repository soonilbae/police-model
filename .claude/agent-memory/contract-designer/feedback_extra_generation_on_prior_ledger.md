---
name: feedback-extra-generation-on-prior-ledger
description: 지난 생성 run 위에 「추가 생성」 단계를 배선할 때 — reuse 하나라 대량은 시범 승인을 입력으로 못 기다림(스위치로), sftgen police_ministries 는 null 불가, part.take 필수, 두 갈래 거름 겹침, mix sft 입력 사이 id 겹침 미차단
metadata:
  type: feedback
---
2026-11-22 sftgen_extra_* 배선(D2-0628 ②)에서 지시서대로 못 한 곳 넷과 그 처리.

1. **reuse 역할은 하나** — 대량이 지난 대량 장부(지난 자리 전부)와 시범 장부를 둘 다 캐시로 받을 수 없다. 지난 장부를 고르면 대량이 시범 @approved 를 입력으로 갖지 않아 「시범 승인 전 막힘」이 저절로 안 생김 → 대량 단계는 별도 스위치(`core_enabled`, 배포 false — bulk_enabled 선례)로 「건너뜀」. 시범 새 자리는 대량에서 다시 보냄(몫만큼).
2. **sftgen `police_ministries` 는 `list[str]`(null 불가, 기본 [경찰청])** — 엔진 공통 칸은 null 을 받지만 도구가 덮어씀. 「소관 거름 끔」 지시는 실제 조각 소관부처 값 집합을 명시 목록으로(파이썬으로 셈).
3. **`part` 의 `take` 는 필수**(min_length=1) — 지시가 {of:25} 만 줘도 take:[0] 을 적어야 검증 통과. 배선 뒤 `plan_stage` 로 params 를 뽑아 도구 pydantic 으로 검증하는 스크립트가 싸고 확실(work/sftgen-extra/check_params.py 꼴).
4. **두 갈래 거름이 겹치면 산출 중복** — 출제 법령 164 = 소관 84 ∪ 기출 80 이라 「164 + 소관 끔」은 소관 갈래와 겹침. 소관 목록에서 경찰청을 빼 서로소로.
5. **mix sft 는 generated 입력 사이 같은 레코드 id 를 시작 전에 막지 않음**(입력 안만 — 산출 후검사 record.id_unique 에서야). rl 은 막음. 「지난+추가」 산출은 교체 규칙을 계약·레시피 주석에 적고 mix 회차 안건으로.

**Why:** 지시서는 장부 추천 문구에서 바로 왔고 도구 파라미터 꼴·역할 수를 안 봤다.
**How to apply:** 추가·확장 생성 배선 지시를 받으면 먼저 tool.toml 역할 수·params.py 의 nullable·엔진 Part 모델을 grep 하고, 두 갈래 거름의 교집합을 실제 조각으로 센다. 관련: [[feedback-wiring-new-run-pitfalls]] [[feedback-recipe-literal-params-each-model-split]] [[feedback-same-name-alias-is-wiring]]
