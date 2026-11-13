---
name: project-qagen-v28-case-facts
description: qagen 판 2.8(qk-5): 판례 구간 거름이 후보 −86%·규칙을 감사 시트에 맞춰 다듬으면 상한 수치·보류 감사로 재 볼 것·하네스가 cd 뒤 heredoc 막음·ruff 위치
metadata:
  type: project
---

qagen 판 2.8(qakit qk-4→qk-5, 2026-11-13): 판례는 판시사항·판결요지·법리 문장에서만 후보, 판례 밖 갈래는 문장 특징(당사자·익명·「이 사건」·역할어+과거서술·연구 참여자·연습문제)으로 거름, 거짓 값 타당성(범위 뒤집힘·비율 쌍·나눈 개수·이내→미만 제거·사건 시작 연도 하한), 조각 정답·갈리는 값, C1 개별 사건 인물·「다음 각 호·목」.

**Why:** 감사 판 5(두 감사자)에서 판정 통과 문답 60~69% 결함. 판례 조각은 머리글(`## 판시사항`)이 첫 조각에만 있고 대부분 머리글 없는 이유 본문이라 구간 거름 한 번에 후보가 164→23.

**How to apply:**
- 재생은 시트의 `<원문>`이 조각 전체라 원격 호출 없이 가능(slot id `@시작-끝`) — 단, 규칙을 같은 시트를 보며 다듬으면 15/18 은 상한. 반드시 보류 감사(audit3·4)로 「정상인데 새로 버림」을 재라(판 4 에서 2/18 나옴: 각주 번호 붙은 문장 끝·라벨 줄).
- 문장 끝 검사(`_STATEMENT_END`·`te`)는 각주 번호(「…하였다.85)」)·끝 괄호 인용을 먼저 걷어야 함.
- 「갑」「을」 정규식은 「갑을병정」 나열·따옴표 뒤 「을」(조사)·본문 속 「을」에 오탐 — 앞 글자·뒤 조사 검사 필수.
- 옛 시험이 판 번호·fixture·skill 버전 핀(test_generate SKILL_VERSIONS·test_tuning·test_target_selection)을 박아 둠 — 판 올리면 네 곳을 같이 고침.
- 하네스: `cd 하위경로 && python3 - <<'E'` 같은 heredoc·`git diff | tail` 조합이 「too complex」로 거부됨 → 스크립트는 Write 로 /tmp 에 쓰고 `python3 /tmp/x.py` 로 실행, git 은 단독 명령. ruff 는 gen-agent 환경에 없고 `/home/knpu/anaconda3/bin/ruff`(PATH 에 있음).
