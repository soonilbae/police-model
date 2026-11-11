---
name: feedback-no-delegation-and-comment-only-config
description: D2-0347(위임 없음) 아래 계약 회차 — 감사·ux 에이전트를 부르지 말고 보고에 추천으로; config 새 키 제안은 주석만인 yaml 로 두면 cf1·status 가 안전
metadata:
  type: feedback
---
AGENTS.md 운영 규칙 D2-0347(2026-11-03): **위임 없음** — 회차마다 보고하고 멈춤. 내 역할 규칙의 「선언을 고치면 contract-auditor 를 반드시 부름」보다 이것이 이김 → 부르지 말고 보고에 「감사 추천」으로 적는다(2026-11-11 생성 도구 계약 회차).

config 새 키 제안: `recipes/police/config/<새>.yaml` 를 **주석만**으로 두면 YAML 이 None 으로 읽혀 합침·status 에 영향 없음(㉠ status --json 전후 동일, test_p1_close_te cf1 3 통과). 실키를 넣으면 cf1 의 NEW_KEYS_SINCE_BASE 선언 집합 밖이라 실패 — 실키 전환은 구현·배선 회차 + test-engineer.

**How to apply:** 계약 회차에서 config 제안을 적을 때 주석 블록으로, 전후 status 대조는 새 파일을 잠시 빼고 HEAD synth.yaml 을 되살려 비교. 관련: [[feedback-wiring-new-run-pitfalls]] [[feedback-config-value-frozen-by-split-test]]
