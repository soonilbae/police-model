---
name: heldsuite H2 건조 산출 점검 2026-11-19
description: eval heldsuite issue·grounding388·deadline·prec 독립 점검 — 수지·적격 수·만료일 600/600 일치, issue 깨진 열쇠 126/500·answer_in_prompt 놓침 29, 스크립트 위치
metadata:
  type: project
---

스크립트: /home/knpu/.claude/jobs/e23e1d7f/tmp/h2/de/ (common.py 가 샌드박스 산출 glob, recs115.pkl·units.pkl·docs115.pkl 캐시, s3~s6 issue·g1~g4 grounding·d1~d6 deadline·p1~p3 prec·m1 수지).

- 통과: 수지 전부(2233=2129+104, 4542=1403+3139, grounding 388+1278+66+1+500), grounding 적격 388·제외 사유 독립 재계산 일치, evidence_spans 388/388 정확, issue∩grounding 0, 기한 600/600 독립 만료일·135 연장·288 평일·593 창 밖 일치, 학습 (규칙,기산일) 1394 와 겹침 0·프롬프트 0·틀 0, prec 정답=참조조문 번호 집합 500/500·판시사항 500/500, 깨진 이름 0.
- 결함: issue 정답 열쇠 이름 깨진 꼴(괄호 미완·현행 조각) 126/500 → F1 상한 문제(빌더 136 과 기준만 다름). answer_in_prompt 오탐 0, 놓침 29/154(27 은 깨진 열쇠 이름 때문, 2 는 「형사소송법은 제161조의2」 조사 낀 꼴).
- grounding 지문에 plain 줄 「참조조문」「판결요지」(헤딩 아님) 2건 — 판례내용 머리의 복사, 정답엔 무영향. gr-1: 한 글자 인용도 faithful, 지문 통째 인용은 hit 100%(F1 0.14) — 지표 설계상 알려진 약점.
- **Why:** 건조 판은 수지·독립 재계산이 모두 통과해도 정답 열쇠의 이름 품질은 별도 눈으로 봐야 보임. **How to apply:** 후속 held 과제도 열쇠 이름 깨짐·노출 표시 놓침을 독립 느슨 일치(법령 이름 끝 4자+제N조)로 재볼 것.
