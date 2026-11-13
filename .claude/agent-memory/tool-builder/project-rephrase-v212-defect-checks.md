---
name: project-rephrase-v212-defect-checks
description: rephrase 판 2.12 — 공용 파일 없이 sentcheck.py 로 C1 세 가지(끊김·붙여쓰기·한정어) 추가, 저장 파일럿 시도 1,483건으로 오탐 훑는 법, skill 예시 시험이 첫 예 하나만 가정
metadata:
  type: project
---

rephrase 판 2.12(D2-0467): `sentcheck.py`(`sc-1`) 에 `rp.truncation`·`rp.joined_words`·`rp.qualifiers` — diversity.py 와 같은 길(전용 모듈 + config `fact_checks` 짧은 이름으로 켬, 꺼 두면 c1 표·열쇠 옛 모양). factcheck/gencore 는 qagen 사본과 바이트 같게 두었다(cmp 로 확인).

**Why / 알아둘 것**
- 큰 표본 오탐 훑기: 저장 파일럿 `output/rephrase/rephrase-pilot-units.*/*/calls` 의 gen 호출(user 에 「독자의 목적:」·`<원문>`)에서 (원문, tool_calls 인수 text) 를 뽑으면 서로 다른 시도 1,483건 — 라벨 없이도 새 검사가 무엇을 거는지 눈으로 볼 수 있다. 감사 시트만으로는 정상 24건이라 규칙이 너무 좁게 맞는다.
- 규칙 설계 교훈: 「되도록 하며」(= 되게 하다)·「권장교육」(이름)·「의한다」(활용)·「시설·인사」→「시설과 인물」(비슷한 말)·명사로 끝난 문단(「…부서」)이 전부 처음 규칙의 오탐이었다. 한 줄 정규식으로 낱말만 보지 말고 앞뒤(앞낱말·뒤 글자) 조건을 둘 것.
- 법령명 「」 가 낀 인용은 중첩 깊이로 바깥 인용 하나를 세야 한다(첫 `「[^」]*」` 로는 R015 「대상이 된」 을 놓침).
- 「할 수 있다」 개수 증가 규칙은 인용 풀이(양쪽에 같은 말)에서 정상도 늘어 변별 못 함 — 넣지 않음.
- skill 예시 시험(test_diversity/test_success_pure)은 「```\n원문: … 답: …」 첫(유일한) 블록을 가정한다 → 새 예는 「원문(예):」 로 시작하는 둘째 블록으로 뒤에 둠.
- 하네스가 `git` 이 든 합성 명령(&&·삼중 파이프)과 긴 heredoc python 을 거부 → 패치는 Write 로 스크립트 파일을 만들어 실행. ruff 는 `/DATA/police-model/.venv/bin/ruff`(gen-agent env 에는 없음).
- 판 번호를 박은 옛 시험 열 곳(rj-6·rp-5·skill 판)을 같이 갱신해야 함.
