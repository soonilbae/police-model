---
name: feedback-r2-rejection-baseline-wiring
description: R2 graft 실단계·N3 거부 표집 갈래·기준점 둘 배선(2026-12-03)에서 확인 — 도구가 아직 모르는 파라미터 run 은 enabled_by 스위치(false)로, 모드 추가 시 「0 건도 칸」 사유 목록은 모드별, 생성 run 전부 thinking "off" 시험, Gemma 생각 표지 미제거, 31B 는 구조 gemma4(ckpt 봉인), poc_only 평가 통과 조건
metadata:
  type: feedback
---
1. **도구에 아직 없는 파라미터를 쓰는 run**(구현 대기 모드 등)은 주석 초안 대신 `enabled_by: <config bool false>` 스위치로 실단계에 둘 수 있다 — status 「건너뜀」, 단계 통째 `pmodel run` 이 그 run 을 건너뜀, 하류 run 은 실제 참조(승인 없음 = 막힘)로 남아 레시피 시험·덤프가 그대로 돎. 스위치는 실행 열쇠 밖 ㉠(전후 덤프 차이 0). 구현 커밋과 함께 true.
2. **명령에 모드를 더할 때 보고의 사유 칸이 「0 건도 칸」이면** 닫힌 목록에 값을 더하는 순간 기존 모드 보고 바이트가 갈림 → 모드별 사유 집합으로 계약(기존 모드 = 지금 집합 그대로) + 골든·음성 대조. 새 meta 칸 대신 `rule_ref` 로 모드 구분. 판 안 보강이면 `[compat] commands` 에 그 명령을 더해야 구현 전에 끝난 산출이 안 낡음(compatible_from 은 도구 전체 값 — 옛 판 산출 유무 ㉠ 확인).
3. `tools/eval/tests/test_eval_a0_wiring.py::test_generation_runs_read_string_thinking` 이 **생성 채점 run 전부 thinking == "off"** 를 단언 → 생각 켬 보조 run 은 test-engineer 예외 필요. 켬 값은 새 키 대신 `rl.report_thinking.aux`("on" — eval.md §27.6 이 보조 표 값으로 가리킴, cf1 통째 선언).
4. eval `extract-2` 의 `strip_thinking` 은 `<think>` 쌍만 지움 — Gemma `<|channel>thought…<channel|>` 는 대상 아님 → 잘린 생각 응답의 초안 답 줄이 잡힐 수 있음(truncated_rate 병기·표본 확인).
5. Gemma-4-31B-it(캐시 842da379)는 model_type **gemma4**(시각 타워 포함) — ckpt 구조 어댑터 표(qwen3·qwen3_5·gemma4_unified)에 없어 반입 불가 → 봉인 예외 = 사람 결정(Q2-250). 참고 상한 목록은 이미 `base_model.model_choice.reference_upper`(measure_only 에 넣으면 505 최종 몫·validity 까지 펼침).
6. poc_only 계보 평가: eval `rights.evaluate_allowed` 는 deny 만 막고, spine 목적 검사는 deploy 에서만 poc_only 를 막음 → purpose poc 면 통과(병합본 선례).

**How to apply:** 구현 대기 기능을 미리 배선할 때 1, 기존 명령에 모드·사유를 더하는 계약에 2, 보조 조건(생각 켬 등) 평가 run 을 더할 때 3·4, 새 모델 반입 지시엔 5 를 config.json model_type 으로 먼저. 관련 [[feedback-n3-wiring-test-selectors-and-compat-ahead]] [[feedback-recipe-literal-params-each-model-split]] [[feedback-measure-only-rows-separate-stages]]
