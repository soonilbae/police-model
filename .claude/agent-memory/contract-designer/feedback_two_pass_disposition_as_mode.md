---
name: feedback-two-pass-disposition-as-mode
description: 「거부 표집 실패분은 정답 주고 다시 쓰기」 같은 결합 처분은 on_fail 새 값·run 둘 말고 mode 새 값 하나로 — 근거·함정(engine_max_model_len 소비자 고정 시험, 교사 채택 응답이 짧음)
metadata:
  type: feedback
---
2026-12-04 D2-0988 교사 전량 덮기(respgen.md §32 — mode `rejection_rewrite`) 회차에서 굳힌 판단.

1. **on_fail 에 「다시 쓰기」를 넣지 않는다**: on_fail 은 마지막 처분 — 2차도 실패할 수 있어 그 뒤 처분이 또 필요하고, 실패가 아닌 자유 글까지 on_fail 이 고르게 됨. 게다가 on_fail 잎은 여러 run 이 함께 읽어 값을 못 바꿈.
2. **run 둘(앞 selfrw 산출을 입력으로) 은 더럽다**: selfrw 는 `mixed`(생산자 mix)만 받고 `inputs.mixed_not_selfrw` 가 거부 → 새 역할·검사 완화·앞 run 대조 다섯, 한 산출에 두 생성 run 기록 섞임. 이득은 1차 재계산(31B 약 24 분)뿐.
3. **mode 새 값**: mode 가 이미 받는 파라미터·입력(facts_keep_min·evidence)을 가르는 자리. 1차 덩이·배치 구성을 기존 모드와 같게 계약하면(배치 불변 엔진) 앞 run 채택 글과 같음을 시험·실데이터로 대조 가능. 경로 칸(`route`)·1차 사유(`first_reason`)는 `meta.selfrw` 안에 두면 mix `meta_unchanged` 대조 밖(`ovmix._strip_meta`).
4. 함정: `tools/respgen/tests/test_engine_context_contract.py::test_local_teacher_wiring` 이 `engine_max_model_len` 소비 run 목록을 [pick5_rej31b] 로, config 값을 32768 로 고정(값은 이미 10240 — 회차 전부터 실패) → 새 교사 run 을 더하면 test-engineer 몫.
5. ㉠ 31B 거부 표집이 채택한 응답 p50 56 토큰(12B 재작성 187) — 사용자 턴이 「답: …」만 요구해 풀이가 짧음. 「추론 흔적 몫」(Q2-249 [3]) 이야기엔 이 사실을 먼저.

**How to apply:** 생성 도구에 「1차 실패분을 다른 처방으로 2차」를 더하라는 지시가 오면 3 의 꼴로. 관련 [[feedback-r2-rejection-baseline-wiring]] [[feedback-teacher-endpoint-wiring-traps]] [[feedback-same-sample-overlay-and-compat-gaps]]
