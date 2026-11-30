---
name: feedback-condition-table-conditional-fields
description: 두 산출의 조건 대조표를 지을 때 — eval 이 조건부로만 적는 칸(정책·턴 끝 id)은 칸 없음 정규화를 명시하고, 설정 방식 칸이 아니라 실제 적용값을 대조한다
metadata:
  type: feedback
---
조건 대조표(예 sft §42.17 evcond-1)에 칸을 「필수 같음」으로 넣기 전에, 기준 쪽과 후보 쪽 **실제 산출 둘 다**에서 그 칸이 적히는지 확인한다. eval 은 `batch_invariant_policy`·`_reason`(best_effort 일 때만)·`turn_end_stop`(더했을 때만)을 조건부로 적는다; `batch_invariant` 는 생성 채점이면 늘 적힘.

**Why:** 2026-11-30 evcond-1 이 정책 칸을 필수 같음으로 둬서, best_effort 로 잰 기준 A0m 여섯과 required(칸 없음)인 후보 평가 전부가 어긋나게 될 뻔 — 구현 회차가 발견. 기준 한 쪽 산출만 보고 「칸이 모두 있음 ㉠」이라 적었던 게 원인.

**How to apply:** 대조표마다 ① 설정 방식 칸은 보고로, 적용값만 대조 ② 조건부 칸은 「칸 없음 = 기본값」 규칙을 표 아래에 명시(한쪽만 있음 = 어긋남 여부까지) ③ 확인 ㉠ 은 기준·후보 두 꼴(다른 정책으로 돈 산출)에서. 같은 판 안 문안 정정이면 판 번호 그대로 + 정정 이력 한 줄.
