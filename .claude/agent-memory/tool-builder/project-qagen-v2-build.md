---
name: project-qagen-v2-build
description: qagen 판 2(CPT 문답 생성) 구현 회차 — 장부 두 층·compare 보완·gencore 사본 고치는 순서·fake 엔진 대역·실수(인덱스 편집·번호 슬롯)
metadata:
  type: project
---

qagen 판 2 `generate(pilot)` 구현(2026-11-12, 브랜치 worktree-agent-a3561b3f680e9626e). 구조는 tools/rephrase 를 그대로 따름.

- **gencore 를 고칠 때 순서**: 정본(rephrase) 고침 → `ruff format <그 파일>` → `cp` 로 qagen 사본 → 두 도구 시험. 사본을 먼저 만든 뒤 정본을 고치면 사본이 낡아 fake 가 옛 동작(`{"text":…}` 응답)을 해 종단이 이상하게 실패한다.
- **장부 두 층**: units/ 에 조각 줄(kind=unit)과 자리 줄(kind=slot)이 같이 있으면 rephrase `compare` 가 이중으로 센다 → compare.Arm 이 slot 이 있으면 slot 줄만. c2 통과는 `status` 가 아니라 `c2.outcome == pass`(근접 중복은 C2 뒤에 내려옴).
- **Why:** 편집 스크립트에서 `s.index("…")` 의 첫 일치가 다른 함수(rephrase 쪽)에 걸려 큰 구간이 지워진 적 있음(복구: 직전 사본 cp). **How to apply:** 범위 편집은 대상 함수 위치(`s.index("def X")`)로 head/tail 을 먼저 나눈 뒤 tail 안에서만 바꾼다.
- 워크트리 하네스가 `$VAR` 계산값·`sed -n '/a/,/b/p'`·긴 heredoc 복합 명령을 거부함 — 파일 쓰기는 Write, 스크립트는 scratchpad 에 쓰고 `python3 <절대경로>` 로.
- 답 노출 검사(`answer_in_question`)는 부분 문자열이면 「경찰관」 정답이 「경찰관서」·법령 이름(「경찰관 직무집행법」)에 걸려 전부 탈락 → 낱말 경계(조사 허용) + 법령 이름 걷기.
- 검사 기준만 바꾼 재실행 시험(GN-01)에 `boundary_terms`·`reject_swap_value` 를 쓰면 문항 자리 배정이 바뀌어 호출이 새로 간다(배정은 코드 몫이라 열쇠에 듦).
- gen-agent 에서 pytest 빌려 쓰기: 메인 .venv site-packages 의 pytest·_pytest·pluggy·iniconfig·packaging·pygments·py.py 심볼릭 링크 디렉터리를 PYTHONPATH 로(pydantic 등 바이너리 휠은 넣지 않음).
