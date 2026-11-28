---
name: feedback-exam-wiring-gate-and-closed-list
description: 기출꼴(EX-w·EG-w) 배선에서 지시서 글자대로면 깨지던 곳 — 원천별 판정 파일 잎, 도메인 닫힌 목록, YAML false 열쇠, 풀과 같은 보존 목록, 시범 시트로 전체 열기
metadata:
  type: feedback
---
2026-11-26 배선 회차 EX-w·EG-w(trainset.md §22.29)에서 확인(㉠).

1. **검수 관문 판정 파일은 원천마다 잎**: trainset `examgate.gate` 가 시트 원천 = run 원천 · 판정자 행 집합 = 시트 행 전부를 요구 → 계약 문안의 키 하나(`trainset.exam_gate.filled_path`)로는 두 원천을 못 덮음. `filled_path.<원천>`·`filled_sha256.<원천>` 로 두면 한 원천 판정이 다른 원천 run 을 낡게 하지도 않음.
2. **mix `sft.mix.domain_sources` 는 닫힌 목록** — 일반·안전·도메인 어디에도 없는 입력 원천은 시작 전 `source_not_in_list`. 조율자 기록이 「원천 넷」이라 적어도 넷만 쓰면 나머지 도메인 입력 아홉이 막힘 → 실산출 원천을 세어(산출 meta.source 첫 줄) 전부 넣고, 레시피 시험에 「입력 원천 ⊆ 세 목록」 + 넷만 음성 대조.
3. **산출 역할 이름 `false`** 는 YAML 1.1 safe_load 가 불리언 열쇠로 읽음 → 레시피에 `"false":` 따옴표.
4. **examgen registry = 풀의 registry**(precheck `inputs.pool_registry_same` 가 풀 manifest 부모 content_id 와 대조) → trainset 경계 재료 `id-registry-study-v0@approved`, 생성 공통 단계의 `v01@v2` 아님.
5. **표본 소비자(`--limit`)는 `@approved` 참조를 표본 사슬로 풂**(recipe `_input`→`sample_upstream`: 같은 base_key 의 마지막 완료 표본 attempt) → 시범 하류는 `@approved` 그대로 둬도 됨. 단 **전체 run 이 시범 시트를 써야 하면**(도구 관문이 묶음 판만 봄 — D2-0700 시범 통과로 넓힘) 표본은 승인 별칭이 없어 시범 뒤 `@v<N>` 고정이 필요 — 레시피 주석·실행 순서에 적음. ※ 2026-11-28 정정: 전체 run 은 표본을 @v<N> 으로도 못 받음(input_is_sample) — [[feedback-sample-input-pin-blocked]].
6. 사람 값 키라도 읽는 run 이 없으면(시범 limit 값·과목 목표) 실키 + cf1 `UNREAD_NEW_KEYS`, 같은 단계에서 시범·전체가 갈리면 limit 을 config 로 고정하지 않는다.

**How to apply:** 시트 → 판정 → 관문 사슬을 원천별로 배선할 때 1·5, 섞기 입력을 늘릴 때 2, 새 생성 도구 배선 때 3·4. 파라미터는 `work/ex-eg-w/check_params.py` 꼴(도구 pydantic + 도구 validate 직접)로 확인. 관련 [[feedback-mix-respgen-wiring-hidden-blockers]] [[feedback-first-look-sheet-wiring]] [[feedback-check-stage-refs-and-shared-config-subtree]]
