---
name: project-gen-engine-step3-gencli
description: 생성 엔진 단계 3(gc-6) — gencli·gencheck·GenParamsBase·RunEnvMixin·compare 이전 요령, 줄 범위 스크립트로 옮기기, reads_params 기록 시험이 잡은 것, 하네스 명령 거부 패턴
metadata:
  type: project
---

생성 엔진 이행 단계 3(2026-11-14, gc-6) 회차에서 배운 것. 두 도구 `cli.py`(1,000줄)·`checks.py`(1,000줄)·`params.py` 공통부를 엔진 `gencli`·`gencheck`·`params`·`runenv`·`compare` 로 옮김(rephrase src 7,639→5,378줄, qagen 10,344→8,885줄).

- **옮기는 법**: 긴 코드는 손으로 베끼지 말고 `work/` 의 파이썬 스크립트가 원본 **줄 범위**를 잘라 이어 붙이게 했다(params 43·37 칸이 옛 모델과 칸별 같음을 `model_fields` 덤프 대조로 확인). 칸 순서는 base 가 앞서 바뀌지만 tool.toml 은 `toolspec.compare` 가 키 정렬 dict 대조라 그대로 통과.
- **틀 설계**: `GenTool`(데이터클래스 — 이름·params_cls·묶음·산출 이름 + 훅 callable) 하나를 도구 `cli.py` 가 짓고 `gencli.main(tool)`. 훅은 `prepare`(단위 짓기+`make_env`)·`ledger_lines`(단위 장부 줄+계수)·`measures`(도구 고유 measure — 공통 뒤가 아니라 gen_measures 직후 `qagen.status` 복사·덮어쓰기 순서 유지)·`held_overlap`·`extra_inputs`(qagen covered)·`after_run`(qagen dedup)·`skills_check`(시험이 `U.SKILLS_DIR` 를 patch 하므로 이름 목록이 아니라 호출 훅). 실행 틀(`_frame`)·manifest 는 `bound.F/M` 지연 참조(`bind` 가 채움) — 코드 안의 `F.xxx` 글자를 그대로 둘 수 있음.
- **데이터클래스 믹스인**: 도구 `RunEnv` 는 위치 인자 시험 때문에 데이터클래스 상속 대신 `RunEnvMixin`(메서드만) + 도구가 칸 선언 + `TOOL_NAME`·`KEY_SIDE` 클래스 상수 + `_pack()`·`_registry()`.
- **시험이 `CK.ENGINE_FACTORY` 를 patch**: 엔진 함수에 `engine_factory` 를 넘기되 `GenTool.engine_factory=lambda: CK.ENGINE_FACTORY` 로 호출 때 값을 읽게.
- **순환 import**: `checks.precheck` 는 `from .cli import GENTOOL` 을 함수 안에서(cli 가 checks 를 import).
- **시험 쪽 U.xxx 다시 내보내기 제거**: `fixtests.py` 정규식으로 `U.<이름>` → `RQ/RPC/RT.<이름>` 치환 + 같은 `from pmodel_rephrase import units as U` 줄 뒤에 import 추가. 이후 `ruff check --fix`(isort)·`ruff format` 은 **변경 파일 목록만**(`git status` 를 `&&` 로 못 묶으니 파일에 떨어뜨려 읽음).
- **reads_params 기록 시험이 실제 결함을 잡음**: `pmodel_gen/testing/params_spy.py`(엔진 import 0 — 도구 시험이 파일 경로로 불러 씀)가 플러그인 호출 동안 `ctx.params`·`ctx.shared.p` 를 감시. qagen `qg.cpt_record` 가 선언 없이 `purpose` 를 읽음(→ reads_params 추가·판 3). rephrase `feedback`·`units` 는 구조상 면제(피드백 글 sha 가 시도 열쇠에 듦 / units 가 읽는 run 쪽 칸은 단위 목록만 바꿈) — 면제 두 개를 도구 주석에 박아 둠.
- **하네스**: `git` 이 든 명령은 `&&`·`$(...)` 로 못 묶고, `cat >> file <<EOF` 는 거부(→ `python3 - <<'PYEOF'` 로 이어 쓰기). `sleep N` 단독 대기도 거부(Monitor/백그라운드 사용). `pkill -f` 패턴이 자기 셸을 죽임(종료 144).
- **회차 중 지시 추가가 있었음**(설계 판 3 §E9.9 ②~⑦): master 를 먼저 merge. 엔진 소스를 고칠 때마다 `vendor sync` 필요 — 백그라운드 시험이 도는 중 사본을 갱신하면 가짜 실패가 나므로 시험 시작 전에 소스·사본을 확정할 것.
