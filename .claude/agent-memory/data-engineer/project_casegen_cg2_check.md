---
name: casegen-cg2-check-2026-11-21
description: casegen CG2(첫 보기 시트·rl·정답 위치 섞기·meta.case.gold) 건조 산출 독립 검증 — 전부 일치, postcheck 가 섞기 정합을 못 봄·숫자 낱말 참조 구멍·amount chance 0 과소
metadata:
  type: project
---
2026-11-21 CG2 dry 산출(generate 레코드 75·시트 76행·rl 과제 6) 검증. 스크립트 `scripts/research/2026-11-21_casegen_cg2/de_check1~3c.py`·`de_neg.py`(음성 대조 사본 루트 tmp/cg2/neg/<case>, `FIX_CID=1` 이면 content_id 까지 고쳐 의미 검사만 보임), 출력 `work/research/2026-11-21_casegen_cg2/de/`.

- 대사·탈락 행·서명 줄·섞기 순열(sha 독립 재계산)·rl expected=gold·검증기 렌더·수지(62+7+6=75) 모두 일치. 시트 dropped/gen_failed 는 dry 데이터에 0건이라 단위 시험(test_cg2 9 통과)에만 의존.
- postcheck(generate)는 보기 글 맞바꿈(정답 번호 그대로)·답 줄 원문자 변조를 못 잡음(content_id 고치면 PASS). 섞기 정합은 장부 호출 응답 대조(de_check2.py)로만 확인됨.
- shuffle_choice 의 숫자 참조 막이(_OPT_NUM_REF)가 「두 번째 보기」「둘째」「마지막 보기」「(2)」를 못 거름 → 섞고도 풀이 위치 낱말은 안 옮김. 가짜 엔진은 풀이에 원문자를 안 써서 dry 로는 안 닿음(직접 호출로 확인).
- amount_lookup chance = 0(열린 답 가정)이나 기록 속 서로 다른 금액이 1~2개인 과제 3/5(233421 은 1개) → 실제 우연 정답률 0.5~1.0. rl limit 이 chance 계산 모집단을 바꿈(limit=3 이면 apply_article chance 1.0).

**Why:** 다음 CG 회차·실제 엔진 표본 때 같은 구멍을 다시 보지 않게. **How to apply:** 실제 엔진 run 후 풀이 속 순서 낱말·amount 기록 속 금액 수 분포를 다시 재라.
