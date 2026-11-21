---
name: mix-m6-samefact-floor-check
description: mix 판 8 M6(같은 사실 판정 좁힘·꼴 몫 정수 바닥·realized_ratio·doc_level_keys) 건조 검증 2026-11-21 — 전부 독립 재현 일치, 남김 풀에 잘린 근거 문장 42%
metadata:
  type: project
---

산출 A ac4c355dba05 / B 4e215a0de247 (/home/knpu/.claude/jobs/e23e1d7f/tmp/m6/shadow, shadow2), 비교 M5 d95b9c0f00fc. 스크립트 /home/knpu/.claude/jobs/e23e1d7f/tmp/m6/de/ (c.py 공용 Run 클래스·e1 같은 사실 재셈·e2/e3/e4 느슨함·d1 꼴 몫·h1 idx/realized_ratio/exposure·g2 장부·l1 잘림). 파이썬 /DATA/police-model/.venv/bin/python -I.

- 일치: 지움 249(정의 28·뜻 거꾸로 211·빈칸 10)/남김 315, B 61/97 — 레코드에서 정확 재현. 꼴 몫 93행(A)·80행(B) 위반 0·floor_items 0/1 규칙대로·모델 생성 0. 바닥으로만 통과 = 형사 2행(A)·행정 3행+형사 1행(B). realized_ratio·doc_level_keys 는 docs/idx/exposure 로 정확 일치(qa_per_1k 분모 = 조각 나뉜(chunked) 도메인 문서 text_tokens — 안 나뉜 문서 90·644 토큰 제외).
- M5 대비: 문서 장부·첨부 제외 1,603·차단 0 동일, 필요 토큰 −704(전부 domain_qa), 바뀐 건 매뉴얼 갈래 + 형사(M5 에 없음)뿐.
- 지움은 모두 같은 문장(가장 느슨 비 0.39). 남김은 대부분 다른 사실 — 거짓 남김은 「이라 함은」 대 「이란」 1건뿐. 단 남김 315 의 근거 문장 42%가 종결 아님(잘림·표 조각) vs 매뉴얼 생성 전체 19.5%.
- 함정: 에이전트 격리 환경이 heredoc+파이프 복합 명령을 거부 — 스크립트는 Write 로 파일에 쓰고 따로 실행.
