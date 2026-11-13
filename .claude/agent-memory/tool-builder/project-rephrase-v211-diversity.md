---
name: project-rephrase-v211-diversity
description: rephrase 판 2.11 다양성 회차 — 구조 요약 94% 보존율이 문장 경계 4-gram 때문에 라벨·재배열과 충돌, audit8 오탐 보정은 반복 횟수/원문 자체 혼용을 기준으로, 워크트리·하네스 명령 제약
metadata:
  type: project
---

rephrase 판 2.11(D2-0466): C1 `rp.diversity`(diversity.py, 자유 글 새 2-그램 자 B·자카드·완전 복사), n-best(첫 바퀴 후보 n 개, gen_nbest 가 호출 수·열쇠를 합쳐 상태 기계에 하나로 돌려줌 → gencore 상태 기계 무수정), rp-5 프롬프트(독자 = 목적 문장), skill 판 올림, fc-10(audit8 오탐 보정).

**Why / 알아둘 것**
- 구조 요약 `rp.structured_keep` 94% 는 **문장 경계에 걸친 4-gram 도 셈** — 항목마다 「(요건)」 라벨을 붙이면 0.885, 순서를 바꾸면 0.92 로 떨어짐. 소제목 아래 한 줄 도입 문장은 0.96 을 지키며 새 2-그램 0.28. 경계 제외로 세면 audit7 P004(결함) 0.865→0.948 로 통과해 버림 → 기준은 안 바꾸고 보고만.
- audit8 오탐 보정은 값이 아니라 **되풀이 횟수·원문 자체의 성질**(원문이 어체를 섞음·원문이 같은 조항을 되풀이·「구분」=9분)로 가름. 「결함 catch」 중 일부는 다른 결함(예: 용어 바꿈)을 우연히 잡은 것이라, 규칙을 풀 때 22건 전부 여전히 탈락하는지(항목 단위)를 같이 확인.
- 판정 오탐 후보 F004(원문에 없는 문장을 두 번 씀)는 감사자가 놓친 진짜 반복 — 고치지 않음. 감사 라벨이 항상 정답은 아님.
- 워크트리: `git merge --ff-only` 가 HEAD 가 앞서 있으면 실패 → 일반 merge. 하네스가 worktree 밖 cwd 의 heredoc·git 합성 명령을 거부하니 cwd 를 워크트리로 두고 명령을 쪼갬. Monitor 도구 없음 → 시험은 `( … > log 2>&1 &)` 로 돌리고 로그 tail.
- FakeEngine.gen_text 를 몽키패치하는 시험(test_recheck_style)은 새 인자(seed) 때문에 깨짐 — 람다에 `seed=None` 필요.
- skill 판을 올리면 test_generate·test_fc9·test_pass_rate_pure·test_success_pure 가 판 번호를 박아 둔 곳을 같이 고쳐야 함.
- 공용 factcheck.py·gencore.py 는 ruff format 뒤에 qagen 에 cp (형식 먼저, 그 다음 복사).
