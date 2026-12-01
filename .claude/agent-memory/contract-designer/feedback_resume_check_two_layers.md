---
name: feedback-resume-check-two-layers
description: 여러 장 비결정(tolerance) 재개 점검 문턱을 다룰 때 — 첫 걸음(순전파)과 이후 걸음(역전파 잡음)을 가르고, 관측 최댓값이 어느 걸음인지 모를 때의 위험을 보고
metadata:
  type: feedback
---
재개 대조(상태 k → k+1…n)는 한 문턱으로 재지 말고 두 겹으로 가른다: k+1 손실은 되살린 가중치의 순전파라 결정적(엄격, 1e-4) · 토큰 수·학습률은 정확 대조 · 이후 걸음만 비결정 허용오차(sft.md §42.24, 2026-12-01).

**Why:** 같은 코드·입력의 두 점검 시도가 8.5e-4 / 3.0e-3 으로 갈려 옛 2e-3 한 문턱이 흔들렸다(D2-0882). 순전파 결정성 근거는 cpt 점검 ① rel_diff 4.7e-10(tolerance 판).

**How to apply:** 실패한 시도의 최댓값이 어느 걸음에서 났는지 로그에 없으면(per_step 이전 판) 엄격 겹이 다음 점검에서 걸릴 수 있음을 보고에 밝힌다 — 그때는 문턱이 아니라 복원을 고친다. 판정식을 바꾸면 기존 합성 trace 시험(`test_sft_v7` 처럼 `tokens` 칸 없는 trace)의 기대가 뒤집히는지 grep 해 시험 목록에 적는다. 관련 [[feedback_dtype_equivalence_check]].
