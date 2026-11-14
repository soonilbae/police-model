---
name: feedback-experiment-arms-and-dev-bundle
description: 비교 실험 갈래(판정 방식 등)를 설계할 때 — 묶음 파일·플러그인 모듈을 건드리면 generate 요청 지문이 흔들림, 지난 감사 폴더를 셀 때의 결함 정의·출처 대조 방법
metadata:
  type: feedback
---
2026-11-14 생성 엔진 설계 판 4 §E9.10(판정 방식 비교 준비)에서 얻은 것.

1. **실험 갈래를 묶음 선언으로 켜지 마라.** `pack.yaml` 의 `loop`·`flow`·`prompts` 는 요청 쪽 지문(§E4.4)이라 `loop.judge.on: {param}` 한 줄만 더해도 generate 의 request_digest 가 바뀌어 `pack.version_bumped` 가 판 올림을 요구한다. 채택 전 갈래는 엔진이 실행 때 덮어쓰거나(단일 호출 = loop 끈 채 부름) generate 지문 밖 선언 자리(`judge_variants` + `variant_digest`)에 둔다.
   **Why:** 처음 초안에서 「single 갈래 = pack 에 on 참조 추가」라고 써 놓고 같은 표에 「generate 재생 불변」이라 적는 모순을 냈다.
   **How to apply:** 새 플러그인은 **새 모듈**에 둔다 — 지금 요청 쪽 플러그인 모듈을 고치면 그 모듈의 다른 플러그인 import 닫힘 지문이 바뀐다. 참고로 `unit_key` 는 엔진 판마다 바뀌고 `testing/replay_diff.py` IGNORE_KEYS 가 허용 칸으로 본다 — 「재생 불변」 근거로 unit_key 를 들지 말 것.

2. **지난 감사 폴더(work/p3-baseline/audit*)를 셀 때**: 「일치 결함」 = 두 감사자 모두 결함(다르게쓰기 `verdict=fail`, 문답 `strict=fail`) — 이 정의로 세면 D2-0468 반성 수치(27.5%·45%·5%·2.5%·10%)가 그대로 재현됨(검증 수단). 원본 산출은 단위 id 로는 못 가림(파일럿 여럿이 같은 조각 표본 `k33f8de93`) — 다르게쓰기는 시트 글 = documents text, 문답은 key 의 unit_key = records `meta.unit_key` 로 대조. 감사별 구성표는 `docs/design/generation-engine.md` §E9.10 (가).
   **How to apply:** 교차 판정 규칙 때문에 oss 생성 행(audit4·5 의 `oss→qwen판정`)은 gpt-oss 판정 비교에서 뺀다 — 자기 판정이 됨.

2-1. **기준 장부를 입력으로 쓰는 명령에 `checker_version` 문자열 대조 precheck 를 두지 마라** — 판 2 식에 엔진 사본 tree_digest 가 들어 엔진 판마다 바뀌고, 기준 장부 값은 이행 전 꼴이라 늘 실패한다. 「재생한 단위 상태·탈락 이유 = 장부 단위 줄, replay_miss 0」 같은 결과 대조로 둔다.

3. **이름 재사용 충돌**: 판 1 설계에만 있던 타입 이름(`gen_audit` = 감사 결과 요약)을 새 뜻으로 쓰면 원 문서(generation-common §G9.5)에 대체 표시를 남긴다.

관련: [[feedback-design-sync-after-impl]] [[feedback-v2-tool-contract-bump-mechanics]] [[feedback-key-impact-analysis]]
