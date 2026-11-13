---
name: project-qagen-v26-target-selection
description: qagen 판 2.6(qk-4) 문항 대상 고르기 — 문장 거름이 공용 fixture(PREC_TEXT)를 깸·하네스 명령 제약(heredoc/redirect 거부)·감사 재생 방법과 수치
metadata:
  type: project
---

qagen 판 2.6: 후보 문장 거름(사건 처리 결과·공문번호·이용허락·그림표)·값 바꾸기 개연성(alt_plausible)·법령 이름 없는 조항 C1(article_without_law)·지시어/형식 확장. 브랜치 worktree-agent-a10ad46f26b687fc4 커밋 9cda51b.

- 감사 재생은 감사 시트의 `<원문>`(조각 전체)+unit_id 의 `@start-end` 로 옛(`git archive HEAD`로 /tmp 에 푼 사본)·새 qakit 를 각각 PYTHONPATH 로 돌려 JSON 비교 — 옛 코드가 이미 잡은 몫과 새 몫을 가르는 것이 핵심. 감사 판 3 은 qk-3 로 생성돼 옛 규칙이 0건을 잡음(판 2 는 qk-2 생성이라 옛 규칙이 13건).
- **Why:** 판례 fixture `PREC_TEXT` 는 「상고 기각」·「징역 선고」 문장으로 구성돼 새 거름에 후보가 사라져 테스트 9건이 깨짐 → fixture 문장을 지식 문장으로 교체(「이러한 …」 지시어도 피할 것 — fake 엔진이 문장을 그대로 질문으로 옮겨 C1 첫 시도 통과율 0.83 으로 떨어짐).
- **How to apply:** 새 거름을 넣으면 test_generate happy path 의 `c1_pass_first == 1.0` 과 fake 엔진 출력(문장 통째·「…다.」 끝)이 새 형식 검사에 걸리지 않는지 먼저 본다. skill 판을 올리면 test_generate SKILL_VERSIONS·test_tuning 파라미터·`version: N→N+1` 치환 시험(test_skill_version_must_be_bumped)을 함께 갱신.
- 하네스: `cat > file <<E`·`cmd && cmd2 <<E` 형태와 긴 `&&` 체인이 「too complex」로 거부됨 → `python3 - <<'E'` 단독 호출, 파일은 Write 도구, 대기는 `until grep …; do sleep; done`(foreground sleep 차단).
