---
name: pilot-without-human-approval
description: 실제 원천 파일럿이 사람 승인(pmodel decide)을 요구하는 경로면 승인을 대행하지 말고 도구 단독 실행(protocol 1) 드라이버로 work/ 아래 두 루트에서 돌려라 — spine 경로는 합성 fixture 로 따로 시험
metadata:
  type: feedback
---

세로 한 줄(게시판 27번, 2026-10-23)에서 레시피 첫 입력이 `@approved` 라 실제 원천으로 `pmodel run` 을 하려면 ingest 세 산출물의 사람 승인이 먼저였다. 승인을 대행하지 않고 data-engineer 에게 도구 단독 실행 드라이버(입력은 output/ingest 를 심볼릭 링크로 읽기만, 출력은 work/vslice/pilot/<루트>)를 짓게 해 두 루트 content_id 비교·재실행 캐시·오염 차단 독립 재계산까지 했다. spine 의 표본 사슬(`pmodel run --limit`)은 합성 fixture 의 임시 저장소에서 시험(승인 사건은 시험 장부에만).

**Why:** 사람 몫(승인) 대행 금지와 원칙 10(파일럿 먼저)을 동시에 지키는 길. 또 파일럿 실행은 구현이 바뀌면 낡는다(재감사 I20) — 최종 동결 지문으로 `sha256sum -c` 확인 뒤 다시 돌려야 보고에 쓸 수 있다.

**How to apply:** 파일럿 전에 동결 지문을 만들고, 파일럿 실행이 끝나면 `RUNS_DONE` 표지를 받은 뒤에야 다음 구현 회차를 보낸다(실행 중 소스가 바뀌면 루트 비교가 무의미). 외삽 measure 는 고정비를 비율로 곱해 크게 부풀 수 있으니 data-engineer 의 세 점(표본 크기 셋) 직선 추정과 나란히 보고한다. 관련: [[freeze-before-verify]] · [[verify-child-reports-yourself]]
