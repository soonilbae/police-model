---
name: project-respgen-qgen-r-qg1
description: respgen R-qg1(2026-12-04) qgen 구현 — 장부 재조립 사후 검사 짜임·계약 문안 checks∩requires 재발·판 5 핀 시험·leak_list 타입 부재·그림자 뿌리 status 비교
metadata:
  type: project
---
R-qg1(respgen 판 5 qgen, D2-1031) 구현 회차에서 알게 된 것.

- 짜임: `qgrun.Builder` 단계 함수 + `drive(B, fetch)` 하나를 실행(fetch = 엔진, 단계별 부분 산출)과 사후 검사(fetch = 산출의 calls 장부)가 같이 부름 → `qg.recheck` 가 사실·후보·머리를 바이트 대조. 토큰 수·잘림·prompt_too_long 은 장부 줄에 실어야 사후 검사가 엔진 없이 다시 셈.
- qagen 재료는 `pmodel_respgen/_qagen/`(qagen 짜임 그대로 — qakit·heldmap·_vendor/pmodel_gen/factcheck·pmodel_verify vf-1) 바이트 사본, 함수 단위 사본(law_title·stratum_of)은 inspect.getsource 대조.
- 계약 §35.14 문안이 또 `qgcand.spans_in_chunk` 를 checks·requires 양쪽에 둠 → test_contract_types 거부 → requires 에만(examgen EG2 선례 [[project-examgen-eg2]]).
- 판 4→5 올림은 test_hidden_evidence_contract 의 `contract_version == 4` 핀 시험 하나를 깸(시험자 몫 — 보고). selfrw 는 SELFRW_CONTRACT_VERSION=4 고정 필요(새로 생김). 합집합 파라미터 모델의 맨 끝 칸은 engine_max_model_len 이어야 함(test_rg_ctx).
- eval_leak_fingerprints 타입이 아직 types.toml 에 없어 qgen leak_list 역할 선언 불가 → 씨앗 받으면 input_invalid.
- 레시피 초안(recipe.yaml 주석)의 qgen params 는 generator_entry_name 하나뿐 — 항목 대조엔 generator_name + generator_entry(base_model.models.<이름>)·checks_report_only·strata 가 필요(보고).
- status 전후 비교: git archive HEAD 사본 둘(base / after = base + 내 변경 파일만 덮음) + 각자 그림자 출력(_index·_registry 복사, 나머지 링크) + pmodel.toml(output 절대경로·env_file 없음) → cwd 를 바꿔 `pmodel status --json`. 결과 낡음 수 같음·이유 글만 「판 4→5」.
- 31B 틀 생각 켬(enable_thinking=True) 렌더 = 시스템 `<|think|>` · 생성 머리에 빈 채널 없음(CPU 토크나이저로 확인).
관련: [[feedback-new-type-needs-types-block]] [[feedback-report-dont-fix-contracts]]
