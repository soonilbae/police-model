---
name: feedback-bulk-decision-rollout
description: 사람 결정 여러 건을 장부·config·문서 열 곳 이상에 한 번에 반영할 때의 순서와 동시 작업 규칙 (2026-10-23 D2-0162~0165 회차)
metadata:
  type: feedback
---

순서: ① 장부 최대 번호를 쓰기 직전에 다시 확인하고 `>>` 로 행을 덧붙임(다른 팀이 같은 장부에 행을 붙이는 중일 수 있음) ② 옛 행의 대체 표시는 행 본문을 고치지 말고 `| **D2-xxxx** [② → D2-yyyy 로 대체] |` 처럼 번호 칸 뒤에 붙임(D2-0004 관례) ③ config·open.md·sources.toml 처럼 「값의 정본」을 먼저 고치고 YAML/TOML 파싱 + 전후 의미 diff(json dump 비교)로 바뀐 키만 확인 ④ 그 뒤에 문서는 파일 소유를 겹치지 않게 나눠 포크 병렬로.

**Why:** 문서가 config·장부를 가리키므로 정본이 먼저 서야 포크들이 같은 키 이름·번호를 쓴다. 같은 파일을 두 손이 고치면 통째 덮어쓰기에서 남의 행이 사라진다.

**How to apply:** 공유 파일(장부·HANDOFF·사용자 시나리오)은 python 정확 치환(assert count==1)이나 append 만 쓰고 Write 로 덮지 않는다. config 에서 키를 지우면 저장소 전체 grep 으로 그 키를 부르는 문서를 찾아 포크 지시에 넣는다. 갈래별 값처럼 새 매핑 키는 흐름 매핑 말고 블록 매핑(config.local 흐름 매핑 결함 — [[feedback_new_key_duplicates_and_label_clash]]).
