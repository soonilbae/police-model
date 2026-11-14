---
name: feedback-replay-equivalence-claims
description: 「지난 장부 재생으로 원격 0·바이트 동등」을 설계에 적기 전 확인할 넷 — 장부 밖 요청, 가짜 엔진 서빙 이름, 이름 바꾸기, engine_versions 의 정체 기여
metadata:
  type: feedback
---
2026-11-14 생성 엔진 설계 판 1 이 감사(GE1·GE2·GE13)에서 막힌 이유. 판 2 에서 고침.

1. **시작 전 끝점 검사가 장부 밖 요청일 수 있다** — rephrase `_endpoint_probes` 는 고정 요청 셋은 장부를 지나지만 `/v1/models` 는 `engine.get_json` 으로 직접 부른다. `reuse` 만으로는 「원격 0」이 안 됨.
2. **가짜 엔진의 서빙 이름이 call_key 에 든다** — `fake` 는 `fake-model` 이라 기준 장부와 열쇠가 하나도 안 맞음. 그래서 별도 실행 엔진 `replay`(기준 units.json 의 끝점 사실 반환, send = 즉시 오류)가 필요했다.
3. **등록 이름을 새로 지으면 「탈락 이유가 같아야 함」이 깨진다** — 기준 장부의 실제 이유 id(`rp.*`·`qg.*`·`c1.truncated`)를 Counter 로 먼저 센 뒤 이름을 정한다. 이름 바꾸기는 별도 회차.
4. **manifest `engine_versions` 는 derivation_key 입력**(_vendor/manifest.py payload) — 「사람이 읽는 기록」이 아니다. 꾸러미 판이 산출 정체를 바꾸므로 잠금이 그 값을 고정해야 한다.

**How to apply:** 재생·동등성·「열쇠 안 바뀜」을 주장하는 설계는 ① 도구 cli 의 모든 네트워크 호출이 장부를 지나는지 grep(`get_json`·`httpx`) ② 엔진 선택지마다 served_model 값 ③ 기준 장부의 이유·measure 키 실측 ④ derivation_key payload 칸 목록을 먼저 본다. 같은 감사에서 「후보 여럿 순서」도 코드(gen_nbest)와 달랐다 — 흐름 그림은 코드 함수를 읽고 그린다.

관련: [[feedback-engine-extraction-shared-copies]] [[feedback-key-impact-analysis]] [[feedback-v2-tool-contract-bump-mechanics]]
