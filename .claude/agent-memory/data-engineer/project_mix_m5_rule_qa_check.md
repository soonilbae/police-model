---
name: mix-m5-rule-qa-check
description: mix 판 8 M5(규칙 문답 연결·첨부 제외·꼴 몫 다시 채움·blocklist_residual) 건조 검증 2026-11-20 — 수지·배치·꼴 몫·차단 독립 일치, dup_rule 56% 다른 사실, 전체 어림 검산
metadata:
  type: project
---

산출 d95b9c0f00fc(/home/knpu/.claude/jobs/e23e1d7f/tmp/m5/shadow/mix/blend-dry-m5), 스크립트 /home/knpu/.claude/jobs/e23e1d7f/tmp/m5/de/ (c.py 공용·load.py 캐시·b1 배치 정확 일치·d1 꼴 몫·e2 dup_rule·f1/f2 차단·h1 공급 분해·n1 음성 대조·same_fact.py). 파이썬은 /DATA/police-model/.venv/bin/python -I(tokenizers 필요), 토크나이저 파일은 .../7bb9ecaf2045/tokenizer/tokenizer.json.

- 일치: 문서·문항 장부 in=out+Σ drop 입력마다·사유 합계, 첨부 2,000 전부 hwp2md(excluded_group 1,603+upstream 397)·산출 docs 에 md: admrul 0, 등장 5,346 전수를 「조각 글 + 규칙 렌더 + \n\n」 재구성과 정확 일치(음성 대조: 한 칸 밀기·근거 줄 지우기·보기 문자 틀리기 모두 잡힘), 꼴 몫 91행 독립 일치·상한 위반 0, 차단 0(실 차단목록 파생 28,393·id 98,331 × 붙은 28,120 — 전체 규칙 문답에서도 법령·행정규칙 cross_ref 3건뿐).
- 결함: dup_rule 564 중 315(56%)가 다른 사실 — 열쇠(문서|정규화 답)가 값만 같아도 지움: value_cloze 278/288, definition_reverse 37/248, definition 0/28. 생성 offset 은 조각 기준·규칙 offset 은 문서 기준이라 offset 겹침으로는 못 가름(문장 포함으로 가름).
- 어림: fc_full 32.09억 산술·그룹 합 일치. 문답 토큰 어림(글자÷원천 비)은 표본에서 −2.3%(kci −12%). 법령·행정규칙 92 = 재료(공급 상한 약 2/3)×상한(약 2/3), 판례·AI Hub 판결류는 재료만(조각의 80~99%에 문항 0). 표본 건조 45분·최대 RSS 31.6GB.
- 노출 열쇠: 단위 열쇠 없는 매뉴얼·교재·학술지는 「문서#」 하나라 노출 수 712까지(하류 RL 상한 30 무력).
