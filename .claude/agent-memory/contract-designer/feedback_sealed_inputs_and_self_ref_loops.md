---
name: feedback-sealed-inputs-and-self-ref-loops
description: 봉인 묶음·누적 산출을 설계할 때 — 봉인 tier eval_suite 를 입력으로 받으면 spine 이 열기를 요구, 같은 이름 @approved 자기 입력은 영구 낡음 고리, 학습↔평가 겹침은 prep cross 가 이미 잼
metadata:
  type: feedback
---

2026-11-12 pbench 판 6(holdout v0.1 — pbench.md §20) 계약에서 겪은 함정 셋:

1. **봉인 tier(final_heldout·final_aux) eval_suite 를 consumes 에 넣으면 spine §5.7 이 열기 결정을 요구**(opens_sealed·`--open-sealed`) — 생산 뒤 단계(생성 갈래·mix·생성 도구)가 봉인 문항과 대조해야 하면 봉인 묶음 대신 **해시만 든 제어 산출**(차단목록, 근접 색인 overlap_index)을 받게 설계. easy·main 묶음도 읽으면 조회 사건이 남으니 그 run 의 차단목록을 받음.
2. **누적 산출(옛 판 ⊆ 새 판 검사)을 같은 출력 이름의 `@approved` 로 자기 입력에 걸면** 새 판 승인 순간 입력이 바뀌어 그 run 이 늘 「낡음」 — 불변 판 `@v<N>` 으로 걸고 갈래를 더할 때 번호를 적게 함.
3. **학습 자료 ↔ 평가 문항 겹침은 prep `cross` 가 이미 clean_marks(`eval.eval_refs`)에 남김**(prep.md §17.7) — pbench 가 정제 corpus 를 다시 훑지 말고 marks 를 모아 보고.

**Why:** 셋 다 문안만 보면 자연스러운 배선인데 spine 규칙 때문에 막히거나 무한 낡음이 됨.
**How to apply:** 봉인·누적·겹침이 걸린 계약을 지을 때 consumes 표를 쓰기 전에 확인. 관련 [[feedback-same-name-alias-is-wiring]], [[feedback-closure-edge-and-wiring-traps]].
