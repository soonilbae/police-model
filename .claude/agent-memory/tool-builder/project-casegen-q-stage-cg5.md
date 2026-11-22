---
name: project-casegen-q-stage-cg5
description: casegen 문항 단계 집중 고침(cg-check-5·묶음 판 6, D2-0625 ④) — 판정 quote_missing 3/4 가 pass 판정이었음·기록 쪽 노출은 문항 재시도로 못 고침·FIX_DETAIL 이 「Q3: 」 머리 때문에 안 맞던 결함·재생 틀 facts_also
metadata:
  type: project
---

casegen 두 번째 실생성(units 516ea92adfd9) 문항 단계 고침 회차(2026-11-22)에서 알게 된 것.

- **판정 탈락 4 중 3 은 `c2.quote_missing` 인데 점검 9 항목 모두 참·verdict pass** — 판정자가 항목마다 인용 하나씩, 기록·문항·「도구가 정한 바꿈」 글을 넣어 재대조(원천 = unit.text 판결 글)가 못 찾음. 장부 `c2.outcome`·`quotes[].found` 를 먼저 볼 것. 엔진은 quote_missing 이면 고쳐 쓰지 않고 끝냄 → 판정 칸 지시만이 지렛대. [[feedback-suspect-your-own-metric]]
- **기록 쪽 결함은 문항 재시도로 못 고친다**(문항 단계엔 서류가 고정) — k6 법 적용 노출이 두 사건 × 두 시도 모두 같은 지적. 서류 단계로 같은 규칙을 앞당김(checks.yaml 에서 step 을 비우면 엔진이 두 단계 모두 부름 — `_enabled_checks` 의 `c.get("step") not in (None, step)`).
- **cg-check-4 의 피해자 FIX_DETAIL 은 실제로 한 번도 안 맞았음** — 문항 검사 지적 detail 은 `_make` 가 「Q3: 」 를 앞에 붙임. 시험은 머리 없는 detail 로 짜서 못 잡음. 갈래 대조 전 문항 번호를 떼라.
- 오프라인 재생 틀(`tmp/cg7/replay.py`)은 `case_checks(..., facts_also=(V.shifted_facts(u), V.shown_facts(u, regions)))` 를 넣어야 장부와 46/46 같음(빠지면 k2_copy 하나 다름). 기준 소스는 `git archive HEAD tools/casegen` 사본을 `py.sh --src` 로.
- 정답 표지 「정답 보기만 담음」 규칙(긴급체포 「할 수 있/가능」)은 모델이 지키기 어려워 4/4 탈락 → 도구가 보기 넷을 씀. 오답 길이를 정답 이상으로 맞춰 run 끝 길이 맞춤에 안 걸리게(시험으로 고정).
- 이 run 객관식 63 중 정답이 유일하게 가장 긴 보기 46%(상한 0.30) — 판정 통과가 늘면 run 끝 길이 맞춤·기록 근거 비율 재셈이 사건째 지우는 것이 다음 병목.
- 하네스는 `cat > 파일 <<EOF` + 실행을 한 명령에 묶으면 거부 — 스크립트는 Write 로. [[project-casegen-k6-victim]] [[project-casegen-firstlook-fix]]
