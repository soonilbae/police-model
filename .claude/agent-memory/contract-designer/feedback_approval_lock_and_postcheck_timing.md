---
name: feedback-approval-lock-and-postcheck-timing
description: 원천별 「표본 전용」 승인 잠금·외삽 보정·언어 물려받기를 계약할 때 — 도구 쪽 잠금은 어댑터 집합으로(배선된 null = 없음), 후검사 시간은 measures 가 아니라 상태 파일, 보정 계수는 순환 검증을 피하라, 결정 적용 결과를 먼저 재라
metadata:
  type: feedback
---

2026-10-29 ingest 계약 판 11(D2-0254·0255)에서 겪음:

1. **승인 잠금은 기존 장치 재사용**: hwp2md·pdf2md 의 `full_run_approval`(`D2-NNNN@<표본 id 12>`)·precheck `params.full_run_approved`·오류 `full_run_not_approved`·tool.toml `[run].approval_param`(+ `cache_ignore`). 날짜·누가는 결정 번호가 가리키는 장부 행에 있으니 값에 넣지 않음.
2. **도구 쪽 잠금 범위는 어댑터 집합으로**: pydantic 에서는 「레시피가 실은 null」과 「없음」이 같아 배선만으로 13원천을 가를 수 없음. spine `runner._gap` 은 `plan.params.get(ap, 0) is None` 이라 실은 run 만 잡음(옛 run 무영향) — 두 층이 다르게 범위를 정한다는 점을 계약에 적음.
3. **배선·새 원천 키는 주석으로**: 새 파라미터를 레시피에 풀면 판 N 코드가 `param_invalid` 로 표본까지 막고, sources.toml 새 키는 spine strict 로드(SOURCE_ENTRY_KEYS)가 거부 → 구현 커밋이 풂.
4. **후검사 시간은 measures.json 에 못 넣음**: measures 는 후검사 전에 쓰이고 후검사가 그 파일을 검사함 → 덧쓰면 검사 안 된 값. run 상태 파일(status(.sample).json)에 `timings`·`extrapolated_full` 로. 단계 밖 몫이 단계보다 큰 원천이 실제로 있었음(SQuARe 7.4/25 초).
5. **보정 계수를 같은 원천 셋으로 정하고 같은 셋으로 합격 판정하면 순환** — 보정에 안 쓴 원천 하나를 합격 기준에 더함(Aya).
6. **결정을 메커니즘으로 옮기기 전에 적용 결과를 잰다**: 「Aya 질문과 같으면 언어 물려받기」를 재 보니 15,222 전부 일치·한국어·영어 0 → 하위 통째 등록만, 데이터 계획 몫이 0 → Q2-131 로 올림(결정은 그대로 반영, 하류 결과만 사람에게).

**How to apply:** 승인·잠금·외삽·레코드 거름 계약 때. 관련 [[feedback-run-end-screen-and-record-filters]], [[v2-tool-contract-bump-mechanics]], [[feedback-precondition-and-decision-deviation]].
