---
name: project-last-audit
description: 가장 최근 감사 지적 목록 — 2026-10-23 P0 spine 2회차 마지막 감사(되돌림 2회차 + 4번 시험 속도): R1~R13 해소 판정, 새 F1~F6
metadata:
  type: project
---
2026-10-23 마지막 감사(계약 spine.md 02:34 판, 구현 되돌림 2회차 동결). R1~R13 전부 해소 판정(R6 은 §5.17 넘김으로).
㉠ 수집만으로 잰 것: 기본 1,740 + slow 445 = 전체 2,185(gpu·network 표시 시험 0개 — 전체 잡 = 전부). 시험 실행은 test_p0_cli_text 45 통과만.
ingest 불변: manifest.py·keyindex.py 는 회차 전 사본과 cmp 같음, tools/ingest/src 최신 mtime 2026-10-19.

- F1(중간-낮음) §5.17 「반말 27곳 목록: B1-progress.md 끝 구현자 보고 표」 — 그 표 없음. 목록은 세션 scratchpad `tails/keep.py` 에만(휘발)
- F2(낮음) layout.md:244 「기본 addopts = -m "not gpu and not network"」 낡음(지금 not slow 포함)
- F3(낮음) decision_invalid.ref 화면 「명령 줄: 명령 줄」(decisions.py:117 where 「명령 줄」+ at 「명령 줄」)
- F4(낮음) D2-0161 ③ 이 ci.yml timeout 10·60분 값을 장부에 복제
- F5(낮음) layout.md:247 「tests/**: S101」 ↔ pyproject `**/tests/**` = S101·N812
- F6(낮음, 기존) ingest 음성 대조는 대상 글자가 사라지면 skip(실패 아님) — 전체 잡에서 조용히 통과할 수 있음; pmodel-core 쪽은 assert
D2-0161 ⑤ 의 「적용 뒤 값 = HANDOFF 19번 행」은 아직 비어 있음(조율자 전체 시험 중).
**How to apply:** 다음 회차 재감사는 F 번호 + §5.17 넘김 목록(반말 27·외삽 수치 함수·폴링) 기준.
