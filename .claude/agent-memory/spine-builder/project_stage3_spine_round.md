---
name: stage3-spine-round
description: 단계 3 구현 1회차(2026-11-06) — each_model 은 로드 때 정적 run 으로 펼침, 등록부 이름의 `.` 는 점 경로로 못 찾음, 샌드박스가 변수 든 복합 명령을 거부, 실제 output 거울로 run_key 불변 확인법
metadata:
  type: project
---

- **each_model 은 `load_bundle` 에서 한 번 펼쳐 정적 run 으로 만든다**(`eachmodel.py`) — runner·flows·gates 는 펼친 문서만 봄. 각 run 은 `_model`({name,use,list}) 표지, 빈 목록(미정)은 `_empty` 자리표시 run(건너뜀). `each_model` 이 없는 run 은 같은 객체라 run_key·base_key 가 안 바뀜.
- 등록부 이름에 `.`(qwen3.5-… 꼴)가 있어 `cfg_get("base_model.models.<이름>")` 점 경로로는 **못 찾는다** — `_dig(cfg, "base_model.models")[이름]` 으로 표에서 찾아야 함(첫 구현이 여기서 TypeError). 앞으로 레시피 `params_from_config` 에 이름을 직접 쓰면 같은 함정.
- 내부 키(`_model`·`_empty`)는 each_model 이 없는 레시피에서도 거부해야 함 — 안 그러면 `_empty` 로 run 을 조용히 건너뛰는 길이 열림(음성 대조 M23 이 잡음).
- 명령별 network = 단계(`compute.network_stages`) **와** 도구 `[commands.<명령>] network = true` 둘 다일 때만 오프라인 env 를 벗음(선언 없음 = 오프라인). 옛 시험(`test_p0_status_states` network_stages)은 tmp stub tool.toml 에 선언을 덧붙이도록 고침.
- (2026-11-06 2회차 D2-0398) 분야 낱말 예외는 **지움** — 타입 `verdict_record` → `outcome_record`(D2-0143 선례), static.py `_NEUTRAL_IDENT` 삭제. 산출물·레시피 산출 역할에는 쓰이지 않아 run_key 영향 0(거울 비교 137 키 동일). 새 계약 타입 이름에 영어 `verdict` 를 쓰지 말 것.
- 설정 잎은 `config.leaf_values`(점 경로 + 값을 같이)로 들고 다닌다 — 점 경로 재조회(`cfg_get`)·접두 비교(`startswith(key+".")`)는 `.` 든 키(m.one)에서 깨짐. 흐름 override 는 `_model`·`_empty` 든 단계에 거부(flows.apply_overrides).
- 샌드박스: 변수·`$(…)` 든 복합 bash 는 worktree 격리 때문에 거부 → 스크립트 파일(scratchpad)로. worktree 에선 `uv run` 이 새 .venv 를 만들고 pmodel_core 를 못 찾음 → 루트 `.venv/bin/python` + 직접 PYTHONPATH(코어·testing·tools/*/src).
- spine src 는 ruff format 알려진 공백(ci.toml) — 새 spine 파일도 포맷하지 않아도 됨, 테스트·static 은 포맷함. spine 코드 줄 6441/7000(2026-11-06, 이번 회차 +216).
- **실제 output 거울**(읽기 전용 확인): scratchpad 에 tools·recipes 복사 + output 은 manifest·_versions·access·measures 와 `_registry` 만 복사(714개, 91GB 아님) + `_runs` 11MB. before 사본(`git archive HEAD packages/pmodel-core/src`)과 `sys.path.insert` 로 코드 판을 바꿔 plan_stage 키 123개·`all_status` 16단계 diff → 동일. 변수(`$S`) 든 복합 bash 는 worktree 샌드박스가 거부하므로 **파이썬 스크립트 + 리터럴 경로**로.
- 기본 `pytest` 는 `-m 'not slow'`; pmodel-testing 전체 기본 묶음이 10분(1828 passed). 슬로 파일은 `-m "not gpu and not network"` 로 따로.
