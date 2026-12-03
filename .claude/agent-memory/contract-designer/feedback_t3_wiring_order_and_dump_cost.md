---
name: feedback-t3-wiring-order-and-dump-cost
description: T3 어댑터 비병합 배선(2026-12-03)에서 확인 — 지시서의 「export 먼저 → adaptercheck」 순서는 레시피 간선이 아님(adaptercheck 는 model_native 의 adapter/ 직접), 같은 열쇠 점검 재사용 판정법, 911 run 덤프 6.5분
metadata:
  type: feedback
---
2026-12-03 T3 주석 블록 풀기(단계 다섯·새 run 29)에서 확인한 것.

1. **지시서가 적은 실행 순서를 레시피 의존으로 만들 수 없는 경우가 있다**: 「export-adapter 가 먼저 어댑터를 내야 adaptercheck」라고 왔지만 eval.md §42.5 는 adaptercheck 가 `model_native` 의 `adapter/` 를 직접 읽음(export 없이) — 입력 역할이 없어 간선 불가. 가짜 간선을 만들지 말고 「둘은 독립, 둘을 함께 받는 것은 하류 채점」으로 보고. 순서 주장은 tool.toml [[consumes]] commands 로 먼저 확인.
2. **점검(preflight) 재사용 판정**: sft `edges.preflight_same` 대조 칸 = records content_id + equipment(PREFLIGHT_EQUIPMENT 열 + kernel_determinism) — 명령 이름·lr·records_share 는 대조 밖. 새 명령(train-adapter) run 의 plan params 를 기존 같은 점검 쓰는 run(it_lr1e5)과 dict 대조해 lr 외 차이 0 이면 재사용 가능.
3. **열쇠 덤프 비용**: 도구 일곱(sft·eval·ckpt·mix·cpt·pbench·verdict) 911 run plan_stage 덤프 = 약 6.5분(33 run 20초 기억은 작은 범위). 전 덤프를 편집 전에 먼저 띄울 것.
4. 지시서가 「사람 결정 D2-xxxx」라 해도 장부 행이 「제안」이면 보고에 「장부에 사람 결정 행 없음 — 기록 필요」를 적는다([[feedback-dictated-text-vs-ledger-tail]]).

**How to apply:** 새 단계 배선 지시의 순서·재사용 주장을 받으면 1·2 로 먼저 검증. 관련 [[feedback-unmerged-adapter-contract]] [[feedback-prep-branch-key-dump]]
