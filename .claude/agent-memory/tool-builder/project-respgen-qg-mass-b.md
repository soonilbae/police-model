---
name: project-respgen-qg-mass-b
description: respgen R-qg-mass-b(2026-12-05 §35.35·§35.37) cpt_len·qg-tally·qg-compare --agg·quality_from — 돌고 있는 qgen 이 본 트리 src 를 읽어 worktree 에서 짓고 끝에 복사 · pydantic 칸 이름 list 함정 · 실측 값
metadata:
  type: project
---

- **돌고 있는 respgen run(qgen_cpt_qty)은 본 트리 src 를 PYTHONPATH 로 읽는다**(/proc/<pid>/environ) · qgrun 이 보고·사후 검사 때 qvrun 을 지연 import → 반쯤 고친 파일이 실행 끝에 읽히면 GPU 몇 시간 손실. **How to apply:** scratchpad 에 git worktree 를 만들어 짓고·시험하고, 다 통과한 뒤 새 모듈 먼저 → 고친 파일 순으로 한 번에 복사. 복사 전 `git diff c<base> HEAD --stat` 으로 본 트리가 그 파일을 안 바꿨는지 확인.
- **pydantic 칸 이름 `list`**: 값(Field)을 대입하면 클래스 이름공간에 묶여 다른 칸의 `list[...]` 주석 평가가 깨짐(순서 무관) → `list: Annotated[X | None, Field(default=None, …)]`(대입 없음).
- 판 3 시트 꼴 검사(insprun insp.sheet_shape)는 층 표본 수를 열쇠 줄 stratum 으로 셈 — 다른 층 문항을 재사용해 표지만 더하는 층을 만들면 그 표지도 세게 고쳐야 함.
- 실측 ㉠: 확인 run cpt_len 비 0.356 · 근거 뺀 비 0.170(근거 문장이 문답 토큰의 절반 넘음) · 조각 합 어림이 mix 렌더 통째 셈보다 2.4% 큼 · S2 벤치 짝의 계획 첫 호출 잘림 11/21 대 8/21(상대 차 0.27 — 0.15 폭이면 자기 짝도 경보).
- 수치: respgen 기준선 439 통과·2 건너뜀 → 453 통과·2 건너뜀(5분) · 계약 묶음(respgen·types grep 16 파일 + pmodel-core) 4,025 통과 · status 전체 낡음 45 · respgen 0.

[[feedback-baseline-from-archive]] [[project-respgen-qv3-filter]] [[feedback-contract-literal-over-interpretation]]
