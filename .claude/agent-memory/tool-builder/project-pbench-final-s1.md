---
name: project-pbench-final-s1
description: pbench 판 6 S1(final·final_gen) — 판 올림이 content_id 를 바꿔 옛 시험 8곳이 깨짐·공유 사본 못 고침·types 없는 타입은 tool.toml 주석 처리·워크트리 시험 실행법
metadata:
  type: project
---

pbench 판 6 S1(2026-11-12): `final`(봉인 묶음 셋·v0.1·차단목록 v0.1·contam·near_index)·`final_gen`. 모듈 = final.py·gen.py·finalchecks.py(precheck·새 타입 검사)·finalpost.py(postcheck 독립 재셈).

**Why/How to apply**
- `contract_version` 5→6 은 resolved_config 에 적혀 **registry 의 content_id 가 바뀜** → 옛 시험의 「content_id 같음·판 5」 단정(PB-47·88·91·96·97)이 깨짐. 사슬을 따로 지으면 하류 입력도 달라지므로 **같은 입력(옛 사슬의 registry)을 복사해 옛·새 소스를 따로 돌려** 내용 파일·params 해시·resolved_config(contract_version 한 줄)만 비교(PB-98 check_pb98). 새 measure 이름(null)은 `V6_NEW_MEASURES` 로 허용.
- `_frame.py`·`typechecks.py`·`toolspec.py`·`articles.py` 는 derive 와 **바이트 같은 사본** — 고치면 derive 소스 지문이 바뀜. 새 타입 검사는 별도 모듈에.
- types.toml 에 없는 타입(`overlap_index`)을 tool.toml 에 쓰면 `load_tool(strict)` 가 거부 → 그 consumes·produces 는 주석으로 두고 배선 때 풂. 테스트는 `spec.load_tool(..., strict=True)` 로 확인.
- 워크트리 시험: `.venv` editable 이 본 저장소를 가리킴 → scratchpad 의 py.sh(PYTHONPATH 를 워크트리 소스들로) 로 `-m pytest`. 하네스가 `VAR=… python`/`export`/긴 heredoc 을 막으면 스크립트 파일로.
- 한 묶음에 정책이 갈린 v0 단위가 합쳐지면 types `group.closed` 가 거부 → `pbench.v01_added.policy_conflicts` 로 셈.
- 성분 id = 구성 묶음 id 의 사전순 최소 → v0 묶음 id 는 평가 묶음 id 가 더 커서 안 바뀌는 경우가 많음(groups_changed 0 이 정상일 수 있음).
