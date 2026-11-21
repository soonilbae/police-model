---
name: project-casegen-cg2
description: casegen CG2(first_look 시트·rl·정답 위치 섞기) — 단독 postcheck 경로 엔진 bind 누락·toolspec 같은 프로세스 비교 함정·하네스 heredoc/복합 git 거부·실데이터 rl 은 사기 조 몰림으로 apply_article 전부 빠짐
metadata:
  type: project
---

casegen 구현 회차 CG2(2026-11-21)에서 부딪힌 것.

- **새 모듈이 엔진 gencheck(GK.read_units_dir 등)를 쓰면 `from . import packdata` 로 엔진 bind 를 보장**해야 함 — 실행 경로(cli)는 이미 묶여 통과하지만 단독 `CK.postcheck` 경로에서 「frame 이 묶이지 않음」(engine_unbound). [[project-casegen-cg1]]
- `toolspec --sync-copies` 는 파일을 다시 쓰지만 **같은 프로세스의 --check 는 옛 import 값과 비교**해 「다름」을 찍음 — 따로 한 번 더 `--check`.
- CG1 이 「구현함」이라 적은 run 끝 훅에 계약 §5.2 의 **정답 위치 섞기가 빠져 있었음** — 계약 행의 덧붙은 한 문장까지 grep 으로 대 볼 것. 섞을 땐 법령 인용 속 항 번호 ①② 를 건드리지 않게 **번호 풀기 전 모델 글**에서 원문자를 옮김.
- 실데이터 표본 20 사건 rl: 조문 집합 꼴 apply_article 은 사기 조가 몰려 chance 0.357 ≥ 0.25 → 전부 빠지고 금액·날짜 과제만 6. mix 는 문턱 넘는 과제를 입력 결함으로 거부하므로 생산자가 꼴째 빼야 함.
- 검증기 article-1 은 띄어 쓴 법령 이름의 「 및 」에서 이름을 자름(정보통신망법 맞는 답도 F1 0.5) — 보상 정답 법령 이름에 「및」·「또는」이면 rl 에서 뺌.
- 금액 exact-1{norm: number} 은 「1,500,000」(단위 없음)과 「1500000원」을 다르게 읽음 — expected 는 「N원」.
- 연구 스크립트에서 Counter.most_common 동점·set 순회는 PYTHONHASHSEED 마다 결과가 바뀜 — 정렬·(수, 열쇠) 최대로.
- 하네스: heredoc 으로 스크립트 파일 만들기 + 실행 한 명령, `git diff` 를 다른 명령과 묶기, `cd 주 저장소 && git` 은 거부됨 → Write 도구로 파일, git 은 단독 명령.
