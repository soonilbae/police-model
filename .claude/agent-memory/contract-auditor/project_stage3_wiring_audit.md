---
name: project-stage3-wiring-audit
description: 2026-11-06 단계 3 레시피 연결(fetch_models·model_import·model_gate·prereg_oc·prereg, 게이트 3, D2-0395) 감사 SW1~SW8, 다음 SW9
metadata:
  type: project
---

2026-11-06 contract-designer 의 단계 3 연결 감사(작업 트리 미커밋 변경). 이전 PV 감사 다음 회차.

- SW1 시험 둘 실패 ㉠: test_p1_close_te UNREAD_NEW_KEYS(training_licenses·headroom_share·trend_rule 를 이제 run 이 읽음 — used 는 params_from_config 만 셈), test_gates_impl::test_police_gates_load(tools={} + 전부 pending_tool 단언)
- SW2 D2-0395 가 10곳 넘게 인용되는데 장부 행 없음(장부 D2-0394 다음 0400)
- SW3 verdict 보존 ID 입력: 승인 study-v0 = version v0 → ACCEPT_VERSIONS(v0.1·v1) 거부 맞음. 레시피 주석 「study 승인은 study-v0 뿐」 거짓 — id-registry-eval-v0(승인 027266b774e9)도 purpose study, polqa 는 eval 쪽에. 레시피 1005 주석 승인 별칭 760412bba16d 도 낡음
- SW4 ckpt.md §13.1 4·5단계 --run 없음 vs 머리 문단·레시피 주석; 242행 「spine 으로 할 수 없음·레시피 주석으로만」 낡음
- SW5 ckpt.md 소비 역할 이름 receipt·checkpoint vs 도구 approved_receipt·imported_checkpoint; §13.4 equipment 중첩 vs 평평한 파라미터
- SW6 spine.md §5.5 자동 승격 규칙이 「blocking 단계의 게이트 없는 역할」을 말하지 않음(코드는 판정 기록 없음으로 거부)
- SW7 decision.yaml:45 experiments 머리 「읽는 도구 없음」 낡음, test 주석 base_model.candidates 「어느 run 도 안 읽음」 낡음
- SW8 설계 §4 도구 표에 verdict 행 없음; plan:181 「자리 사람 결정 대기」 낡음(D2-0392)

판단: 토크나이저 짝 게이트는 코드상 필요(역할 필수·outputs 모든 역할 필수). 더 나은 측정값 = 토크나이저 measures 에도 있는 ckpt.reload_exact. 두 게이트 모두 commit 된 산출에선 실패 불가(hf.py ok=False 면 commit 전 raise).

**How to apply:** 재감사는 SW1·SW2·SW3 먼저.
