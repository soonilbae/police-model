---
name: project-cpt-c6-ln
description: cpt C6+LN+sft ㉳(a): tr-5 옮겨 타면 이어 받는 run 의 걸음 시간 목록이 그 run 첫 걸음부터라 옛 자르기가 빈 목록·분할 DCP .metadata 의 UUID·절대 경로·골든은 15 run 975 파일 전후 대조·ruff format 뒤 sed 음성 대조 무음 실패
metadata:
  type: project
---

cpt 구현 회차 C6 + LN(2026-11-22, docs/tools/cpt.md §15.28 · sft.md §32).

**알아낸 것:**
- 공용 `state.Checkpointer`(tr-5)는 `init_state` 로 이어 받는 run 에 앞 run 걸음 시간을 싣지 않음 → 엔진이 돌려주는 `step_seconds` 목록이 **그 run 첫 걸음부터**. cpt 의 옛 자르기 `[span.first-1:span.last]`(이은 pretrain 처리량)·`[k+1:n]`(preflight 2~4 회 — init_state = 상태 k)가 빈 목록이 됨 → 끝에서 자르는 `checks.run_steps`. 공용 엔진을 옮겨 탈 땐 그 엔진이 돌려주는 목록의 「첫 원소가 몇 걸음인가」부터 확인.
- 분할 경로 train_state 의 DCP `.metadata` 에 torch `storage_meta`(무작위 save_id UUID · 부분 산출 절대 경로)가 pickle 로 들어감 → 분할 train_state 는 실행마다 content_id 다름(기존 결함 — 보고, 공용 엔진 tr-6 거리). `.metadata` 비교는 train-hf 파이썬으로 pickle 열어 state_dict_metadata·storage_data 만 대조.
- 골든 전후: git archive HEAD 의 tools·packages 를 tmp 에 풀고 같은 golden 스크립트(시험 도우미 C1·C3·C4·CL import, run_cmd 로 CPU cli)를 두 트리로 → 파일 sha 맵 diff. 예정된 차이 목록(manifest·run_context·measures 시간·logs·progress.json·rng·이은 run 의 resolved_config(resume_from content_id))을 미리 적어 두고 나머지 0 확인.
- 하네스: ruff format 이 긴 조건을 `elif (\n  …\n):` 로 감싸서, 한 줄 sed 로 조건을 끄는 음성 대조가 **아무것도 안 바꾸고 통과**함 — sed 뒤 `grep -c <바꾼 글자>` 로 바뀌었는지 먼저 세라. 한 명령에 python heredoc + 여러 glob 이면 「too complex」 거부 → 스크립트 파일로.
- types.toml 은 tool-builder 금지지만 LN 처럼 contract-designer 가 「주석으로 확정」한 줄을 푸는 회차는 조율자 지시로 같은 커밋에서 풂(머리 변경 기록 한 줄 더함).

**How to apply:** cpt·sft 가 공용 엔진 판을 올릴 때 golden_cpt.py 꼴(tmp/c6)을 다시 쓰고, 결정성은 같은 run 두 번 + 시드 뺀 트리 사본 음성 대조. [[project-sft-s4-segments]] [[project-cpt-clora]] [[project-cpt-c5-alarms]]
