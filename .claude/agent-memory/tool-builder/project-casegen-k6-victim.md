---
name: project-casegen-k6-victim
description: casegen cg-check-4 피해자 특정 꼴 k6 조건부 면제 — 「조건 깨지면 탈락」 을 면제만 없앰으로 읽음, 재생 틀 RUNTIME_SKELETON=1 필수, 하네스 복합 명령 거부
metadata:
  type: project
---

casegen 피해자 특정 꼴 `cg.k6_leak` 면제(D2-0617 조율자 선택, 2026-11-22) 회차에서 알게 된 것.

- 「보기 넷이 모두 기록 속 인물·기관이어야 — 깨지면 그대로 탈락」 을 **면제의 전제**로만 구현(깨지면 면제 없음 → 정답이 기록에 있을 때만 탈락). 새 일반 탈락 규칙으로 읽으면 정답 6자 미만 문항(「공소외 1」 등)까지 새로 걸림 — 보고에 해석을 밝힐 것. [[feedback-contract-literal-over-interpretation]]
- 오프라인 재생(`tmp/cg5/replay.py` 사본)은 `RUNTIME_SKELETON=1` 없으면 자리 해시 0/20·k1_names 21 거짓 지적 — 반드시 켜고 「자리 글 해시 20/20」 줄부터 확인. 전후는 소스 고치기 **전에** 한 번 돌려 둠.
- 지적 detail 머리를 바꾸면 `cgreq.FIX_DETAIL`(startswith 대조) 갈래와 맞춰야 재시도 안내가 맞게 나감.
- sheet 바이트 대조에서 measures.json 은 peak_rss·wall_seconds 로 늘 다름 — 산출 id 와 나머지 파일로 판단. [[project-casegen-firstlook-fix]]
- 하네스가 `cd 워크트리 && heredoc+sed` 복합 명령을 「worktree 밖 검증 불가」 로 거부 — 파일은 Write 로, git 은 `git -C` 로.
