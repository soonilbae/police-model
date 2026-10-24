---
name: cli-text-harness
description: P0 spine 2회차(2026-10-22~23) CLI 화면 문구·끝 코드 가두기 시험 구조 — 문구 파일 폐포·시나리오 두 꼴·--json 키 기준선·음성 대조 함정
metadata:
  type: project
---
자리: `packages/pmodel-testing/tests/test_p0_cli_text.py`(정적 폐포·도움말), `test_p0_cli_screen.py`(시나리오 화면 (f)(h)(h')(j)(k)(l)),
`test_p0_status_confine.py`(§5.11.4 가두기·§5.11.5 completed_outputs), 시나리오 `pmodel_testing/cli_scenarios.py`(저장소 A·B·C 를 스레드로,
사람용·--json 두 꼴 나란히 ~15초), 기준선 `tests/fixtures/cli_json_keys/{make_keys.py,keys.json}`(회차 전 src 사본으로 생성).

- **구현이 동시에 바뀌는 회차는 시작하자마자 src 사본을 떠 둔다** — 「회차 전과 같음」 기준선(키 집합)과 「옛 동작이 새 시험에 잡힘」 증거를 그 사본(PYTHONPATH 앞)으로 만든다. 사본을 뜬 지 7분 뒤 cli.py 가 바뀌기 시작했다.
- 금지 낱말·문장 틀·「같은 명령」 조각은 모두 cli_ko.toml 에서 만든다(표가 넓어지면 검사도 넓어짐). 틀 → 정규식(`_rx`)으로 줄을 구조로 읽음. 한국어는 \w 라 `\b` 대신 ASCII 둘레 검사.
- 시험 결함 두 번: (1) 기준선 합집합에 계약이 바꾼 shot(권리 decide 가 2 → 0)의 problems[] 키가 들어 「없어진 키」로 보임 → 문제·알림 항목 키는 따로 검사. (2) 「pending_decisions 가 completed_outputs 를 부름」을 이름으로 봤는데 구현이 몸을 `_stage_items` 로 뺌 → 호출 그래프(reach)로.
- 기존 「complet* 함수 금지」 시험이 계약이 이름 지은 `completed_outputs` 와 부딪힘 → 감싸개 허용 + 감싸개가 attempt_complete 를 부르는지로 같은 성질 유지.
- 백그라운드 대기(run_in_background 의 until/while 루프)가 이 환경에서 바로 끝나 버림 — 전 시험은 `nohup setsid … > log &` 로 떼고 foreground python 폴링(≤ 9분)으로 기다림.
- 음성 대조 표의 한국어 라벨은 노드 id 에서 \u 로 이스케이프돼 `-k 한국어` 가 안 맞음 → 표 함수를 직접 부르는 scratchpad 도우미로 일부만 돌림.
[[p0-spine-acceptance]] [[negative-control-required]]

**되돌림 1·2회차(2026-10-23) 추가 교훈**
- 문구를 대상으로 한 음성 대조 행(A28①·A23·A10·A21)은 구현이 문구를 다듬으면 「대상 없음」으로 죽는다 → `test_p0_negative_controls.Structural`(AST 로 자리 찾기: 내포 조건·except 몸·`if …: raise X`)로 바꿈. **ast 의 col_offset 은 UTF-8 바이트** — 한글 줄은 바이트로 잘라 붙여야 함(글자 번호로 잘랐다가 엉뚱한 곳을 깨뜨려 「잡힘」으로 보인 적 있음 — 실패 E 줄을 꼭 확인).
- 관찰 불가 돌연변이 함정: 「역할 빠진 완료」는 attempt_complete 도 거짓이라 ⑧ 되돌림을 못 잡음 → 역할을 「다른 이름으로 냄」 꼴을 더해 잡음.
- ruff format 을 시험 쪽에 돌리면 시험이 stub 소스를 `.replace("한 줄 글자")` 로 바꾸던 자리가 조용히 무변이가 됨(A08 두 개) → 정규식 + 「자리가 정확히 하나」 단언. 형식 적용 전후 수집 node id 를 비교하고 전체를 돌릴 것.
- 「거부 사유가 서로 다름」 같은 단언은 사건 id 때문에 거저 통과할 수 있음 — 값을 지운 뒤 비교하거나 다른 성질로.
