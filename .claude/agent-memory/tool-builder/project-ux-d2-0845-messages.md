---
name: ux-d2-0845-messages
description: D2-0845 문구·재현성 회차(mix share_unmet 두 수, trainset 절대경로 홈 제외, judge 다음 행동) — 그림자 루트 건조 실행 요령과 기준선의 기존 실패 11건
metadata:
  type: project
---

2026-11-30 회차(가지 ux-d2-0845, 커밋 c330aa0). 지시서의 「지적 2~6」은 ux 보고 표 번호(1-1·1-2·4-1·3-x·2-1)와 다르다 — 보고 원문 번호로 대조해 적을 것.

- trainset 전체 시험 기준선(HEAD archive 사본)에서도 test_general_conversion_contract 11건이 `inputs.registry_same`(marks 보존 ID 판 [])로 실패 — 내 변경과 무관한 기존 실패. 다음 회차도 전후 실패 목록 diff 로 비교.
- general 실데이터 건조 실행: scratchpad/tsg/dry.py 꼴(그림자 루트에 ingest·prep·pbench 심볼릭 링크, build_ctx→build_of 메모리 산출, _dry 에만 씀). 그림자 루트에 _registry 가 없으면 precheck 가 upstream.revoked 15건을 내지만 build 는 돈다 — 실결함 아님.
- general fixture 산출 해시 대조 시 Nemotron 한 run 은 params 의 filled_path(basetemp 경로)만 달라 content_id 가 갈린다 — records 동일이면 통과로 봄.
- mix 시험은 xdist 없음, 전체 약 6 분(360 passed, 25 deselected).

**Why:** 다음 문구 회차에서 같은 기준선·건조 실행을 다시 짜지 않게.
**How to apply:** 시험 전후 비교는 실패 목록 diff, 해시 대조는 manifest content_id + 다르면 resolved_config diff 로 경로 탓인지 확인. [[baseline-from-archive]]
