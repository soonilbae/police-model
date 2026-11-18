---
name: project-mix-scale-d2-0532
description: mix 실규모 구조 회차(D2-0532) — 계획은 가벼운 칸·쓰기/사후 검사는 입력 다시 흘려 읽기로 바꾸며 바이트 같게 지키는 법, 줄 범위 교체 사고, rl 노출 상한 실측
metadata:
  type: project
---

mix 판 7 후속(2026-11-18): rl 노출 열쇠당 과제 상한(`rl.mix.max_tasks_per_exposure_key` 30)·외부 쌍 분모 = 규칙 쌍·sft/blend/rl 실규모 구조. 회차 메모 mix.md §25.

- **바이트 동등을 지키는 요령**: 산출 직렬화가 `shards.dumps(sort_keys)` 라 사전 열쇠 순서 무관 → 바깥 정렬(판을 zstd JSONL 로 내렸다 heapq.merge)·입력 다시 읽기로 바꿔도 같은 바이트. 샤드 경계·서명은 계획 id 만으로 미리 계산. 입력 대조는 정규 JSON sha256 지문(JSON 에서 읽은 값끼리라 dict 동치와 같음). blend 의 _lead 는 조각 끝 두 글자(tail)만, 법령 조 머리 위치는 읽을 때 미리 셈.
- **전/후 대조 틀**: `git archive -o base.tar HEAD tools/mix/src` 로 기준 소스 → 실행 래퍼(runwith.py)가 MXS_SRC 로 경로를 바꾸고 PER_SHARD 같은 상수를 작게 덮어 다중 샤드까지 대조. rl 은 새 파라미터가 resolved_config 에 들어가 content_id 는 다름 → 레코드·노출 파일만 대조.
- **사고**: 「접두로 시작 줄~끝 줄」 교체 스크립트에서 시작 접두(`    try:`)가 함수 첫 try 와 겹쳐 postcheck 머리(resolved_config·manifest 검사)를 지움 → 기준 사본에서 복원. 교체 뒤 그 구간 머리를 반드시 눈으로 볼 것, 시작 접두는 유일한 글로.
- **실측**: 실표본 rl 에서 상한 30 이 13 열쇠·1,111 과제를 덜어냄(8,459 → 7,348). 레코드 본문 사전 ≈ 5.8~6.0 KB/건, 가벼운 Rec ≈ 0.3 KB/건(tracemalloc).
- 하네스: `pkill -f <패턴>` 이 또 자기 셸을 죽임(끝 코드 144) — 쓰지 말 것. 건조 실행 중에는 src·fixture 편집 금지(뒤 실행이 시작할 때 읽음).
