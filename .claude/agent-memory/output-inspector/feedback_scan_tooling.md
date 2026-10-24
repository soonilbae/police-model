---
name: scan-tooling-pitfalls
description: 대용량 산출 스캔 스크립트의 함정 — pkill -f 자기 셸 살해, Python 3.14 forkserver, 무한 정규식 역추적, 재실행 중 산출 삭제
metadata:
  type: feedback
---
- `pkill -f "<패턴>"` 은 그 패턴을 담은 내 bash 명령줄도 죽인다(종료코드 144). 다른 에이전트의 도구 프로세스(.venv python forkserver)도 같은 패턴에 걸릴 수 있으니 PID 를 골라 kill 한다.
- 이 기계의 python3 는 3.14(forkserver 기본): 모듈 최상위에서 Pool 을 쓰면 실패 → `set_start_method("fork")` 를 main 에서.
- `[^<>]*` 같은 무한 반복 정규식은 수 MB 줄에서 몇십 분 멈춘다 → `{0,200}` 처럼 유계로.
- 산출 검사 중 tool-builder 가 전량 재실행하며 output/ 를 지울 수 있다 → 결과는 원천별로 즉시 덤프하고, 확정 id 를 받은 뒤 run_all 로 한 번에 돌린다.

**Why:** 2026-10-15 ingest 검사에서 세 가지가 모두 일어나 1시간 가까이 잃음.
**How to apply:** 대용량 스캔 스크립트를 쓸 때마다.
