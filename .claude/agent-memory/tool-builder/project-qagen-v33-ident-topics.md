---
name: project-qagen-v33-ident-topics
description: qagen 판 3.3(qk-9): 법령 원천 키 `법령명_한글` 오독 발견(법령 조각 64% 이름 없음)·식별형 응용 자리는 자료가 묶음(6/370)·key_named 확장의 오탐 수치·audit 재생 요령·하네스 제약
metadata:
  type: project
---

qagen 판 3.3(qakit qk-9, 2026-11-13, 감사 판 11): 거짓 이름 명사구 규칙·판례 사건 수치 거짓 바꿈 금지·질문-답 종류(C1 answer_not_in_question 안)·「또는」 갈래 응용은 예만·주제 이름/별표 이름 key_named 확장·식별형 응용(ident_spec).

**Why:** 실제 원천의 법령 이름 키는 `법령명_한글`·`법령명약칭`(밑줄)인데 qagen·rephrase 의 `law_title`/약칭 표는 `법령명한글`·`법령약칭명` 만 읽었음 → 파일럿 법령 조각 64 중 41(64%)이 이름 없이(`출처:` 줄 없음·key_named skip) 돌았고 감사 key_not_named 의 상당수(별표)가 이것. 시험 fixture 가 옛 키를 써서 몰랐음. rephrase `units.py` 도 같은 오독(이 회차 범위 밖, 보고만).

**How to apply:**
- 감사 재생: 시트 `unit_key`(`<doc>#<chunk>@s-e[~form]`)의 chunk id 는 doc 접두 포함 전체(`admrul:…#k…-00002`) — slot 해시(`alt:<seed>:<slot id>`)가 이 전체를 써서 접두를 빼면 거짓 값이 달라짐. 진짜 정답은 파일럿 records shard 의 `meta.gen.swap`/`gen.application`(slot_id = unit_key)로 대조 가능.
- 식별형 응용은 자료가 자리를 묶음: 파일럿 조각 370 중 조건 표지 있는 규범 문장 64·나눠지는 것 ~17·실제 자리 6. 판례 제외·법령 밖은 의무/기관 주체만. 늘리려면 새 설계(조건절 없는 규칙의 상황 재료)·사람 결정.
- key_named 주제 이름 확장은 감사 정상 20(표시 없음) 중 1 오탐(Q003 「관련법이」)·한쪽 표시 2·양쪽 표시 8 걸림 — soft 라벨 잡음이라 규칙으로 더 못 가름. 30자 넘는 머리글 제외·별표는 법령 이름만 요구(별표 이름까지 요구하면 정상 Q013 이 떨어짐).
- 정상 정답 「배치 후 훈련」(audit5)을 「후/때 낱말 포함 이름」 규칙이 떨어뜨림 — 새 이름 규칙은 audit5 재생(test_case_facts)으로 꼭 확인.
- 시험 실행 중 src 를 고치면 결과가 오염됨(실패 4건 중 하나가 유령) — 긴 전체 시험은 background + 끝날 때까지 src 편집 금지. 하네스: `cd X && python3 - <<E` 거부 → heredoc 은 cd 없이 `python3 -I - <<'E'`, 파일은 Write 후 `cat >>`·단독 실행. ruff 는 `/home/knpu/anaconda3/bin/ruff`, 파일만 지정해 format.
- 판례 fixture `PREC_TEXT` 에 경계어 문장(3년 이하)이 있어야 precedent truefalse 시험이 섬(수치 거짓 바꿈 금지 때문).
