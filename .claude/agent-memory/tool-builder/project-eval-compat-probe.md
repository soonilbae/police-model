---
name: project-eval-compat-probe
description: EV-compat(2026-11-30) eval [compat] 에 probe — 곁효과로 qwen forgetting_probe 도 호환, it run 은 입력 변경인데 화면은 「코드 판 변경」, 격리 가드가 git+「eval」 낱말을 막음
metadata:
  type: project
---

- `[compat] commands` 에 명령을 더하면 **그 명령의 모든 단계** run 이 호환 대상 — probe 추가로 `forgetting_probe` qwen 둘(소스 912c31a)도 「끝남(호환)」이 됨. 더하기 전에 `output/_runs/<단계>/*/attempt_*/plan.json` 의 source_digest 를 전부 모아 커밋별 eval 소스 지문(git archive + `pmodel_core.manifest.tree_digest`)과 짝짓고, 그 커밋마다 골든을 재서 같은지 확인했다.
- spine 낡음 이유는 STALE_WHY 순서(source_digest 먼저) — 호환 선언으로 코드 차이가 용서돼도 입력이 바뀐 run 은 화면에 「코드 판 변경」으로 남음(forgetting_probe_gemma it: gemma-4-12b-it 승격 체크포인트 교체). 진짜 원인은 components 대조 스크립트로(plan_stage vs plan.json).
- 골든 재는 법: 기준 커밋 archive 를 새 폴더에 풀고 새 support 함수만 복사 → ckpt_fx.run_tool 이 그 트리의 tools/<도구>/src 로 하위 프로세스를 띄움(ROOT = 파일 위치). scratchpad 는 다른 세션과 공유 — 고유 하위 폴더(evc/)를 새로 만들 것(neg·pre 같은 이름은 이미 있었음).
- 격리 worktree 가드: `git ... tools/eval` 처럼 명령에 「eval」 낱말이 git 과 같이 있거나, `cd` 뒤 여러 명령·변수 확장 python -c 를 섞으면 거부 — 명령을 쪼개고 스크립트는 파일로.

관련: [[project-eval-trainblock-tb1]] [[project-egfix-pool2-compat]]
