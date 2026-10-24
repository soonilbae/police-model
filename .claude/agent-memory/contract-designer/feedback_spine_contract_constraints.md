---
name: feedback-spine-contract-constraints
description: spine(pmodel-core) 계약을 지을 때 숨은 제약 셋 — 도구 사본 파일, 은퇴 점검이 읽는 status.json 꼴, 6,000줄 상한
metadata:
  type: feedback
---

spine 에 새 기능을 계약할 때 다음 셋을 먼저 본다(2026-10-22 P0 spine S1 에서 확인).

1. **도구 src 를 건드리면 그 도구 산출물 전부가 캐시 미적중.** 도구의 derivation_key 에 `[source] include`(예 `tools/ingest/src`)의 tree_digest 가 들어가므로, spine 모듈 사본(`_vendor/manifest.py`·`keyindex.py`)을 바꾸거나 **새 사본 파일을 도구에 더하는 것**도 소스 변경이다. 그래서 outdated 게이트처럼 「모든 도구 entrypoint」가 부르라는 설계 문구는 spine 진입점에서 거르는 쪽으로 계약했다(ingest tool.toml `[precheck] params.outdated` 주석이 이미 같은 해석). 새 기능은 사본 없는 새 모듈에, 사본 가능(stdlib) 모듈은 「다음 도구 회차가 사본을 만든다」로만.
   **Why:** 사람 지시 — 기존 ingest 산출물 26개의 키를 깨지 않음.
   **How to apply:** 계약에 「도구가 X 를 호출/복사」를 넣기 전에 그 도구 src 가 바뀌는지 따지고, 바뀌면 영향받는 도구 목록에 「그 회차에 전량 재생성」으로 적는다.

2. **`retire.current_runs` 는 `_runs/*/*/status.json` 의 최상위 문자열 값만 본다.** run 디렉터리를 해시 이름으로 바꾸거나 산출 경로를 중첩 키(`outputs: {…}`)에 넣으면 「지금 쓰는 산출물」 판정이 조용히 깨진다. 그래서 run 디렉터리 = `_runs/<단계>/<run id>/`, status.json 은 최상위 `<역할>: <경로>`(예약 키와 겹침 금지)로 계약했다.
   **How to apply:** 실행 기록 모양을 바꾸는 계약은 retire.py 를 먼저 grep.

3. **spine 절대 상한 6,000줄(D2-0046, scripts/measure_loc.py) — 2026-10-22 기준 이미 2,667줄.** 새 모듈마다 줄 예산을 배치표에 적어야 구현자가 넘지 않는다(P0 나머지 전부를 약 2,900줄 예산으로 잡았음). 계획 P0 표의 「도구 평균」은 D2-0046 이전 표기.

관련: [[feedback-v2-declaration-pitfalls]], [[feedback-required-paths-mechanics]]
