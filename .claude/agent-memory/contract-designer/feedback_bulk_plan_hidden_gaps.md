---
name: feedback-bulk-plan-hidden-gaps
description: 생성 대량 계획을 짤 때 숨은 공백 — scope all 미구현, 소관 거름이 sftgen·chunk sample 에만, 반복 1바퀴 원천의 다르게쓰기 몫 0, 정답 감사 미실행
metadata:
  type: feedback
---

생성 도구(rephrase·qagen·sftgen)의 대량 계획을 세울 때 확인할 공백(2026-11-16 제안서 docs/data/2026-11-16_bulk-generation-plan.md 에서 발견):
- 엔진 `GenParamsBase.scope` 는 `pilot` 만 구현 — 파일럿 산출은 용도 pilot_only 라 mix 로 못 넘어감. 대량 = 구현 선행.
- 경찰 소관 거름(`police_ministries`)은 sftgen 도구와 `chunk sample` 에만 있음 — rephrase·qagen 이 전체 조각 산출을 읽으면 전 부처 법령이 들어감.
- `synth.rephrase_replace_repeat_share` 식은 반복 1바퀴 원천(매뉴얼·교재·KCI)에 0 을 주는데 D2-0268 ④ 는 그 원천도 대상 — 어긋남.
- D2-0473 ② 의 정답 감사(2%)·검사기 보정은 장부에 실행 기록이 없었음.
- 도구별 대상 조각 수는 조각 표집 measure `chunk.pilot_sample.per_stratum.*.eligible` 로 셈 방법을 검증할 수 있다(전체 조각 줄 세기와 일치).

**Why:** 품질 단계가 「대량으로」 결정돼도 실행 경로·거름·몫 식이 대량을 가정하지 않은 채 남아 있었다.
**How to apply:** 대량·전체 실행 계획을 쓸 때 이 넷을 먼저 grep 하고 0단계(구현 선행) 표로 올린다. 관련 [[feedback-v2-declaration-pitfalls]].
