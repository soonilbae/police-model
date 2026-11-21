---
name: project-casegen-bl-m
description: casegen BL 차단 목록·질문 M(b) — 열린국회 키 없는 전체 내려받기 경로·위키데이터 429·부분 문자열 오탐 31.8%·source_tokens 상호 꼴 일반 낱말·워크트리 격리 명령 거부
metadata:
  type: project
---

casegen BL·M(b) 회차(2026-11-21)에서 부딪힌 것.

- **열린국회정보 API 는 키 없으면 5 행 표본뿐**. 키 없이 전체를 받는 길 = 서비스 화면을 한 번 열어 쿠키 → `POST /portal/infs/list/download.do`(schChkInfaId=infId) → zip(xlsx). infId 는 `selectInfsRel.do`(infsId) 로 찾음. 「역대 국회의원 인적사항」 OBL7NF0011935G18076 은 제22대 22 행뿐.
- **위키데이터 SPARQL 은 장애 때 「분당 1 요청」 429**(Retry-After 1000) — 세기 질의 하나 뒤 바로 본 질의가 막힘. 몇 분 쉬고 한 번에.
- **차단 목록을 부분 문자열로 대면 일반 낱말 오탐**(「이용하」·「이상의」·「아이디」) — 판례 범죄사실 31.8%, 어절 경계로도 12%. 가짜 끝점 건조 실행은 서식 글이라 0 — 목록을 만들면 이름이 가려진 실글에 대 보라. [[feedback-suspect-your-own-metric]]
- **skeleton.source_tokens 의 상호 꼴(`_FIRM`)에 「주식」·「자금」 같은 일반 낱말** — 새 규칙에 쓰기 전에 조각 상위 50 을 눈으로. 지명·기관만 고르는 place_org_tokens 를 따로 둠.
- 시험 차단 목록으로 돌린 건조 실행은 가상 이름이 실제 목록과 겹침(60/75) — 실제 목록 넣은 건조 실행은 dry_gen 에 목록 복사 + sha_ref 다시.
- 워크트리 격리: `git -C 주저장소`·실행 시점 계산 cd 뒤 git·복잡한 한 줄 파이프는 거부 — 원본 파일 쓰기(`/DATA/police-model/work/...` cp)는 됨, 스크립트는 Write 로.
