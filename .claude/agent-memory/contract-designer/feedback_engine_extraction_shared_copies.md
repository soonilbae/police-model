---
name: feedback-engine-extraction-shared-copies
description: 공용 코드를 엔진 패키지로 뽑는 설계 때 — 「두 도구 사본」이라는 조사 전제를 sha256 으로 다섯 도구까지 확인, 기계 사본 뒤처짐 규칙, 재생 기준 장부는 같은 검사기 판
metadata:
  type: feedback
---
2026-11-14 생성 엔진 설계(docs/design/generation-engine.md, D2-0470)에서 겪은 셋.

1. **조사가 「생성 공용」이라 부른 모듈이 실제로는 더 넓게 공유될 수 있다.** `_frame.py`·`toolspec.py` 는 rephrase·qagen 만이 아니라 chunk·derive·pbench 와도 바이트 같은 사본이었다(`sha256sum tools/*/src/*/_frame.py`). 조사 문서는 이를 엔진으로 옮기자고 적었는데, 그러면 다른 세 도구와 갈라진다 → 엔진은 옮기지 않고 `ToolContext` 로 주입받게 고쳤다.
   **How to apply:** 공용 코드 자리를 정하기 전에 같은 파일 이름 전부를 sha256 으로 묶어 누가 함께 쓰는지 센다.

2. **기계 사본(_vendor 패키지)에서 「도구마다 엔진 판을 따로 받음」과 「동일성 시험」은 그대로 두면 모순**(manifest.py 시험은 모든 사본 = 정본을 요구). 풀이: 무결성(머리 sha = 몸) + 「사본 판 = 정본 판이면 바이트 같음」(정본 수정 = 판 올림 강제) + 뒤처짐은 보고만.

3. **장부 재생 동등성의 기준 장부는 이행 직전 코드와 같은 checker_version 이어야 한다** — 생성 칸 자기 점검 도구 결과가 검사 코드에서 나오므로, 검사기 판이 다른 옛 파일럿 장부로는 도구 차례에서 요청이 갈린다. 그래서 「지금 코드로 새 파일럿 먼저」를 이행 단계 0 으로 둠.

관련: [[feedback-spine-contract-constraints]] [[feedback-key-impact-analysis]] [[feedback-v2-tool-contract-bump-mechanics]]
