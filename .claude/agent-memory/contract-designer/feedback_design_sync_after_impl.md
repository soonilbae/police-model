---
name: feedback-design-sync-after-impl
description: 구현이 끝난 뒤 설계 정본을 구현에 맞춰 판 올릴 때 — 근거는 도구 계약 문서의 회차 메모·replay_diff 허용 목록, 그리고 「설계가 이름 붙인 시험·항목이 실재하나」를 grep 으로 따로 센다
metadata:
  type: feedback
---
2026-11-14 생성 엔진 설계 판 3(docs/design/generation-engine.md, 커밋 a713ab0)에서 얻은 것.

1. **구현자의 요청 목록보다 넓게 본다.** 요청에 없던 차이가 코드에 여럿 있었다: 역할 상한 검사의 항목 id(`endpoint.roles`)가 tool.toml precheck items 에 없고 precheck 뒤(generate 안)에서 돎, `loop.roundtrip` 선언은 검사를 지나지만 풀이 칸은 반복을 안 함(조용히 무시), checks.yaml args 의 `{param}` 은 load_pack 이 검사 안 함, 엔진 안 숨은 사람 값 기본값(`DEFAULT_CALL_LIMIT`), 설계가 이름 붙인 시험 둘(`test_plugin_reads_params`·`test_llm_tools_pure`)이 없음.
   **How to apply:** 설계의 시험·항목·오류 이름을 전부 grep 해 실재 여부를 세고, 엔진 코드에서 `DEFAULT_`·`or <숫자>` 꼴 숨은 기본값을 찾는다. 이런 것은 설계를 고치지 말고 「구현이 고칠 것」 표(§E9.9 꼴)로 따로 둔다.

2. **가장 좋은 근거 출처**: `docs/tools/<도구>.md` 끝의 「회차 메모」(tool-builder 가 GE 번호·바뀐 동작을 적음)와 `testing/replay_diff.py` 의 `IGNORE_*`·`ALLOWED_*` 상수(허용 차이 목록의 실제 정본). 커밋 메시지는 짧아 근거가 안 됨.

3. **문서만 고치는 회차의 변경 셈**: 판 표시 〔판 N〕을 문장 끝에, 끝에 「판 N 고침 목록」 표(무엇·근거 파일:줄·절)를 두면 재감사가 쉽다. 표 열 수는 작은 파이썬으로 검사(백틱 안 `|` 제외).

관련: [[feedback-design-doc-sync]] [[feedback-concurrent-implementer-reads-draft]] [[feedback-engine-extraction-shared-copies]]
