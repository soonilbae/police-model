---
name: feedback-same-sample-overlay-and-compat-gaps
description: 학습 표본을 같게 두고 응답만 바꾸는 비교 갈래 계약 — sft 는 mix 산출만 받아 표본·덧씌움도 mix 명령, mix [compat] 에 sft 없음·respgen [compat] 없음, 새 자료면 점검 재사용 불가(점검 빼는 쪽이 짧음), 주석만 바꿨으면 YAML 의미 비교
metadata:
  type: feedback
---
2026-12-03 N3(응답 분포 축 — 5% 표본 자기 재작성 + 자기 생성 되새김) 배선 준비에서 확인한 것.

1. **sft 는 혼합을 mix 산출로만 받는다**(checks.py inputs.records_requires — 생산자 tool = mix · measure mix.shares 행 모두 ok). 그래서 「대조군과 같은 기록 집합」은 mix 새 명령으로 만든다: 표본 고르기는 sft 의 `sft-pick-1`(`sha256("<seed>:pick:<id>")` 앞 ⌈share×N⌉) 사본, 몫 행은 부모 것을 물려받아 ok 유지(표본에 하한을 다시 걸면 0.5938 같은 실현값이 걸릴 수 있음). sft run 은 records_share 줄을 빼면 기본 1.0.
2. **도구 소스를 바꾸면 끝난 승인 산출의 run 이 「도구 바뀜」 낡음**: mix `[compat] commands` = cpt·count·blend 뿐(sft 없음 — 11-30 당시 sft 산출이 없었음)인데 지금 `sft-mix-qwen3-4b` 가 승인돼 있음. respgen 은 `[compat]` 자체가 없음(재작성 run 아홉). 새 명령을 더하는 계약엔 「[compat] 에 기존 명령 + 바이트 같음 골든 + status 전후 낡음 0」을 커밋 조건으로 적는다.
3. **새 자료면 점검 재사용 불가**: `edges.preflight_same` 이 records content_id 를 대조. 새 점검(망각 문항 (ⅰ) 포함 약 95분) 대신 점검 없이 학습(학습이 (ⅰ) 약 44분)이 짧음 — 점검 필수 시험은 목록 단계에만 걸림.
4. 한 도구 안 같은 산출 타입이라도 부모 필수 역할이 다르면 새 산출 역할 이름(`picked`·`overlaid`)으로 — 있는 역할에 명령만 더하면 필수 부모(`human`)가 안 맞음.
5. 주석만 고친 레시피·설정은 `yaml.safe_load(HEAD) == safe_load(지금)` 로 의미 같음 확인(20초) — status(9분) 대신. recipe.yaml 은 HEAD 부터 check_large_files 1 MiB 상한을 넘음(남의 위반).

**Why:** 지시는 「기존 재작성 도구에 자기 재작성 경로가 있다」였지만 실제로는 원천 단위·다른 표본 순서·짧게 쓰기 상수라 같은 표본을 못 만들었고, compat 공백은 구현 뒤에야 낡음으로 드러날 뻔했다.
**How to apply:** 「같은 표본·한 변수만 다른」 비교 갈래, 도구에 명령을 더하는 계약 회차. 관련 [[feedback_sample_input_pin_blocked]] [[feedback_v2_tool_contract_bump_mechanics]] [[feedback_selfgen_pool_and_report_traps]] [[feedback_preflight_per_init]]
