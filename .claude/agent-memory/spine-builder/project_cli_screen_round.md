---
name: cli-screen-round
description: P0 spine 2회차(2026-10-22~23) CLI 한국어 화면·status 가두기 구현에서 겪은 함정 — argparse 3.14·문구 파일 규칙·시험이 동시에 생김·옛 시험과 새 계약 충돌
metadata:
  type: project
---

- 문구 정본 `spec/cli_ko.toml` 은 contract-designer 것(쓰기 금지). cli.py 는 `tx(key, /, **kw)` — 자리표시 `path` 와 이름이 겹치므로 첫 인자는 위치 전용으로.
- argparse(Py 3.14): `color=True` 기본 → `color=False` 를 넘김(3.14+ 만). 하위 파서 usage 는 부모가 prefix `''` 로 add_usage 를 부르므로 덮을 때 `prefix is None` 일 때만 바꾼다(안 그러면 「사용법: 사용법:」). `add_subparsers(title=…)` + `metavar`, 하위 명령 순서는 COMMANDS 로 돌려야 함(ARGS dict 순서와 다름).
- test-engineer 가 같은 회차에 시험(test_p0_cli_text/screen/status_confine)을 먼저 써 두고 고침 — 중간에 돌려 보면 내 구현의 빈 곳을 바로 알려 줌. 실패가 시험 쪽 진행 중일 수 있으니 다시 돌려 확인.
- 옛 시험 `test_p0_d2_0146::test_one_completion_function_shared` 는 runner 에 'complet' 이름 함수를 금지 → 새 계약 `runner.completed_outputs` 와 충돌(보고로 넘김).
- 음성 대조 돌연변이 자리(test_p0_negative_controls.py 의 old 글자)는 AST 로 뽑아 각 1회 남았는지 확인하는 스크립트가 빠름(scratchpad 에 둔 방식).
- 사람용 화면 누출 검사는 scratchpad `sc/scen.py` 꼴(stub 저장소에서 --json 없이 돌려 코드·상태 키·None 낱말 검사)로 미리 돌리면 runner/sealed 메시지의 `None`·repr 따옴표가 바로 보인다.

**Why:** 화면 문구 회차는 계약·문구·시험·구현이 몇 분 간격으로 같이 움직인다.
**How to apply:** 착수 때 spine.md·cli_ko.toml 스냅숏, 끝에 cmp. 새 시험 파일이 생기면 바로 돌려 보고, 옛 시험과 새 계약이 부딪히면 고치지 말고 「시험 이름 — 계약 절」로 보고. 관련 [[p0-split-build]] [[toolchain-traps]]
