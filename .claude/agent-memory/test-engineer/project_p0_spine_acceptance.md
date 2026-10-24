---
name: p0-spine-acceptance
description: P0 spine 수용 시험 A01~A29(2026-10-22, S2-T) — stub 도구·tiny 레시피·smoke 도우미·음성 대조 하네스 구조와 쓰다 걸린 함정
metadata:
  type: project
---
자리: `packages/pmodel-testing/stubs/{stub-a,stub-b,recipe-tiny,make_corpus.py}`, `pmodel_testing/smoke.py`(make_repo·freeze_gate·pmodel 하위 프로세스), `netblock/sitecustomize.py`, 시험 `packages/pmodel-testing/tests/test_p0_{smoke,registry,sealed,contract}.py`·`packages/pmodel-core/tests/test_p0_acceptance_units.py`, 하네스 `work/team/p0-spine/s2_negative_controls.py`(사본 W/src 를 PYTHONPATH 앞에 — 하위 프로세스 spine·stub 도 사본을 씀).

- 하위 프로세스를 띄우는 도우미가 PYTHONPATH 를 **덮어쓰면** 하네스의 돌연변이가 안 닿아 「놓침」으로 보인다 — 언제나 바깥 PYTHONPATH 를 이어 붙임.
- 타이밍 감시(스레드·SIGKILL)로 만든 음성 대조는 부하에서 흔들린다 → os.replace·rename·mkdir·fsync·Path.write_* 를 감싸 **동작 하나마다** 훑는 결정적 관찰로(A05).
- 이중 방어(runner 앞단 거르기·`.used`+완료 둘 다)면 한쪽 돌연변이는 놓침 — 그 조건만 남는 상태를 손잡이로 만들어(skip_access 로 소비 없이 완료, 쓰기 전 죽은 토큰 뒤 코드 변경) 따로 시험.
- 파일을 `s[:a] + 새 내용` 으로 잘라 고치다 뒤에 덧붙인 시험을 두 번 잃음 — 고친 뒤 `--co` 수와 선택 식(-k) 끝 코드 5 를 확인.
- scratchpad 는 같은 세션 에이전트들과 **공유**(t1·t2 이름 충돌로 남의 저장소를 지움) — `s2t_` 같은 접두를 씀.
- YAML 1.1: config 키 `on` 은 True 로 읽힌다(spine 이 recipe_invalid 로 잡음).
- 계약이 회차 중 여러 번 바뀜(명령별 produces, 끝 코드 8, verdict→outcome, outdated 규칙표 → 레시피 outdated.toml, `.used` 문항별) — 조율자 통지마다 spine.md 를 다시 읽고 시험을 맞춤. [[ci-checks-harness]] [[negative-control-required]]

**S4 되돌림(같은 날)**: 음성 대조표 정본을 저장소 시험 `packages/pmodel-testing/tests/test_p0_negative_controls.py` 로 옮김(감사 L2 — git 밖 대조는 CI 에서 안 돎). 이중 방어는 `a.py+b.py` 쌍 돌연변이로(`_apply`). 「읽히지만 무효」 manifest 는 `rights` 를 지워 만든다(`{}` 는 앞단 read 검사가 먼저 잡아 validate 자리를 못 봄). 저장소 안 대조를 넣으면 전체 실행이 약 6분 → 11분.
- 비TTY 와 TTY 를 나눠 시험(D2-0146): 파이프·DEVNULL 은 「목록만 끝 0」, 대화형 EOF·빈 Enter = 5 는 `pty.openpty()` 로 stdin 을 가짜 터미널로 줘야 보임. `slow` 마커(pyproject 등록)로 저장소 안 음성 대조를 표시만 — 기본 실행엔 그대로.
