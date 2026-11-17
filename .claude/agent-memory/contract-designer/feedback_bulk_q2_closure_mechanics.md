---
name: feedback-bulk-q2-closure-mechanics
description: 열린 결정(Q2) 일괄 닫기 반영 때의 기계적 함정 — open.md 표기 꼴과 검사기 규칙, 주석 제안 키 실키 전환과 cf1 선언 세 집합, 백그라운드 status 중 git stash 금지
metadata:
  type: feedback
---
2026-11-17 D2-0523(「다른것들도 모두 추천대로」) 반영에서 배운 것.

1. **open.md 표기 꼴**: 표 행은 `| **Q2-xxx** (닫힘 날짜 — D2-…, …) |`, 절은 `## ~~Q2-xxx~~ 닫힘|대체|해당 없음 날짜 — D2-…, … — 제목`. `scripts/ci/check_plan_consistency.py` 는 머리말(`>` 줄)에서 `~~Q2-n~~` 또는 「Q2-n 을 닫았」 꼴을 닫힘으로, 표의 `| **Q2-n**` 머리를 열림으로 보고 겹치면 오류 → 머리말 요약은 「닫힘 Q2-005·007…」처럼 적어 그 꼴을 피함. 이 검사기는 오류가 하나라도 있으면 `--write-summaries` 를 하지 않아 docs/overview/config-summary.md 가 낡은 채 남음(2026-11-17 당시 Q2-131 겹침이 이미 있었음).
2. **주석 제안 키 → 실키**: 레시피 `params_from_config` 는 잎 단위(예: `mix.title_answer_alert_share`)라 같은 덩이에 새 잎을 더해도 run_key 불변 — 단 먼저 `grep -ohE` 로 덩이 통째 읽기가 없는지 확인. 시험 `test_p1_close_te.py` 의 NEW_KEYS_SINCE_BASE(새 키)·CHANGED_VALUES_SINCE_BASE(값 바뀜, 예 pending→none)·REMOVED_KEYS_SINCE_BASE(지운 키) 세 집합을 함께 고치면 통과(약 70초).
3. 「추천 그대로 확정」이어도 **값이 미정인 목록**(예: sft.mix.domain_sources — 구현 회차가 실측해 채움)은 주석으로 두고 결정만 적음. 다른 팀 담당 파일(synth 생성 키)의 낡은 「사람 확인 대상」 주석은 고치지 말고 보고에 「그 도구 회차가 정리」로.
4. **백그라운드 `pmodel status` 가 도는 동안 `git stash` 금지** — 작업 트리가 잠깐 되돌아가 전후 비교가 오염됨. 비교가 필요하면 status 를 다시 돌림(4분 남짓).

**How to apply:** Q2 일괄 반영 회차를 시작할 때 ① status 기준선을 먼저 백그라운드로 ② 열 / 닫음 / 대체 셋으로 나눈 표를 먼저 만들고 ③ 정본(config) → 시험 선언 → open.md → 계약 문서 순서. 관련 [[feedback-bulk-decision-rollout]] [[feedback-config-value-frozen-by-split-test]] [[feedback-audit-findings-vs-decisions]]
