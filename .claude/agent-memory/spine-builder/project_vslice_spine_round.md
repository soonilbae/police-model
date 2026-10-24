---
name: vslice-spine-round
description: 게시판 27 세로 한 줄 S1~S4 회차(2026-10-23) 함정 — 동시 lock 깨짐에 --no-sync, 편집 중 기준선 오염, run_context 표시 불가, consumes 역할 중복 금지, 음성 대조 하네스 자리
metadata:
  type: project
---

- 다른 손(구현 A)이 루트 pyproject members·uv.lock 을 고치는 중이면 `uv run --offline` 이 해석 실패로 **전부** 죽는다 → `uv run --offline --no-sync pytest …` 로 잰다(보고에 명시).
- 기준선 시험을 백그라운드로 띄운 채 소스를 고치면 하위 프로세스 시험이 새 코드를 읽어 오염된다 → 착수 즉시 `cp -r pmodel_core <scratchpad>/before` 하고 기준선은 `PYTHONPATH=<scratchpad>/before` 로 따로 잰다.
- S1 의 「run_context 표시」는 spine 이 못 한다: run_context.json 은 도구가 쓰고 origin 값은 manifest.py 닫힌 목록(바이트 불변). spine 기록 `attempt_NNN/plan.json` `sample_inputs` + 화면 알림 `sample_input` 으로 하고 계약 질문으로 올림.
- pmodel-testing toolspec 이 `[[consumes]]` 역할 중복을 거부 → 「명령별 consumes 항목을 따로 둠」 꼴은 불가, `commands`·`action = {명령 = 행위}` 꼴 하나. spec 도 중복을 로드 문제로.
- 시험 이름 규약: `packages/pmodel-core/tests/test_vslice_spine.py`, 음성 대조 하네스는 scratchpad `nc/mut.py`(사본 깨기 + PYTHONPATH, 「끝 코드 1 + failed」만 잡힘). 다음 회차에 재사용하려면 work/ 로 옮길 것.
- 문구 파일 `spec/cli_ko.toml` 은 contract-designer 소유(머리 주석) — 새 알림·갈래를 넣으면 계약 질문 + ux-manager 검사 요청.

**Why:** 동시 회차에서 수치·꼴이 조용히 갈라지는 자리들이다.
**How to apply:** 착수 때 before 사본·progress 파일 꼴 확정 줄을 먼저 하고, 측정 명령에 --no-sync 를 쓴 이유를 보고에 적는다. 관련 [[p0-split-build]] [[toolchain-traps]].
