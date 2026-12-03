---
name: mandatory-param-vs-tester-files
description: 명령에 필수 파라미터를 더하기 전에 시험자(고칠 수 없는) 파일이 그 명령 params 를 직접 짓는지 grep — 지시가 「필수」와 「시험자 파일 통과」를 함께 요구하면 모순이라 보고
metadata:
  type: feedback
---

eval adaptercheck 에 engine = vllm 필수(빠짐 거부)를 넣자 시험자 파일 둘이 spine 을 거치지 않고 params 를 직접 지어 16건 실패(2026-12-03, 감사 D2-0930 TA1).
**Why:** 조율자 지시가 「빠짐 거부」와 「시험자 파일 포함 전체 통과 · 시험자 파일 수정 금지」를 함께 걸었는데 셋을 동시에 만족할 수 없었다.
**How to apply:** 필수 칸을 더하기 전에 `grep -n '"<명령>"' tests/*.py` 로 params 를 직접 짓는 파일을 찾고, 고칠 수 없는 파일이면 지시대로 구현한 뒤 「그 칸 한 줄만 더한 사본 디렉터리(git ls-files 통째 복사)에서 통과」를 증거로 보고한다. 기준을 낮춰(빠짐 허용) 맞추지 않는다. [[report-dont-fix-contracts]] [[conftest-negative-control]]
