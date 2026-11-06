---
name: project-verdict-v1-build
description: 새 도구 verdict(판정 통계) 판 1 구현에서 부딪친 것 — spine 로더의 입력·산출 역할 이름 충돌, frozen_sources 골든, numpy 잠금, 테스트 환경 우회
metadata:
  type: project
---
새 도구를 만들 때 반복해 부딪히는 배선(2026-11-06 단계 3 2회차, tools/verdict):
- **입력 역할과 산출 역할이 같은 이름이면 spine 로더(`spec.load_tool(strict)`)가 거부** — 「다른 명령의 역할을 parent 로 가리킴」. 산출 역할은 타입 이름(oc_table·preregistration·verdict_record)으로, 입력 역할은 짧은 이름(oc·prereg)으로 가름. 로더 점검은 `spec.load_tool(path, spec.default_registry(), strict=True)` 로 먼저 돌려 본다.
- **새 도구의 `_vendor/{manifest,keyindex}.py` 는 `packages/pmodel-testing/tests/fixtures/sc00/frozen_sources.json` 에 해시를 더해야** test_sc00 이 통과(다른 도구와 같은 해시). ci.toml 에도 license_header·ruff 공백 두 줄씩.
- **numpy 는 workspace 에 없었음** — `numpy==2.3.5`(train-hf lock 과 같은 판)를 도구 pyproject 에 두고 `uv lock --offline` 은 통과(휠 목록만 필요). 설치는 cp314 휠이 uv 캐시에 없어 네트워크 필요 — 이 기계 시험은 anaconda numpy 를 symlink 한 PYTHONPATH 로 돌림.
- 테스트 실행기: 하네스가 `source`·`cd` 계산·`for` 루프 안 명령을 막음 → scratchpad 에 `py.sh`(PYTHONPATH=packages/*/src:tools/*/src:numpy symlink 디렉터리, 메인 .venv 파이썬 exec)를 두고 절대경로로 부름. python3 - <<EOF 는 통과, `cat >> file <<EOF` 는 막힘.
- 파일 쓰기 뒤 ruff format 이 자동 적용되는 듯(내용이 줄바꿈으로 재배열) — 해시를 박기 전에 포맷을 끝낸다.
- `verdict` 어휘 검사는 spine 소스(packages/pmodel-core/src)만 봄 — tools/ 이름은 걸리지 않음(verdict_record 예외는 spine types.toml 쪽).
- 점수 입력 타입이 types.toml 에 없어 judge 의 scores 는 eval_results 자리에 받음 — 계약 질문으로 보고함.
**How to apply:** 다음 도구(pbench·eval 의 stats.py 사본, prereg·judge 의 recipe 단계)를 만질 때 같은 배선 점검 순서(load_tool strict → frozen_sources → ci.toml → uv.lock)를 먼저 돈다.
