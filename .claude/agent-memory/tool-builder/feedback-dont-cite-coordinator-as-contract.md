---
name: dont-cite-coordinator-as-contract
description: 조율자 메시지의 부연을 계약 문장으로 인용하지 마라 — 코드에 근거를 적기 전에 계약 원문과 ADR 본문을 직접 열어라
metadata:
  type: feedback
---

> **v1(dsm) 에서 이식한 교훈(2026-10-15).** 경로·명령(`dsm …`, `contracts/`, `stage.yaml`, `SP*/`)은 v1 것이다. v2 대응: `pmodel …`, `recipes/police/`, `tool.toml`·`types.toml`, `docs/`. 원칙만 가져가고 경로는 v2 로 읽는다.

**코드 주석·docstring 에 「계약이 …라 적는다(D-xxxx)」를 쓰기 전에 그 ADR 본문과
계약 절을 직접 연다.** 조율자가 지시 메시지에 덧붙인 괄호·부연은 **근거가 아니다.**

**Why:** 2026-08-30, 조율자의 D-0193 안내 메시지가 「모르는 태그는 지우지 않고
센다(`marker_counts`)」라 적었고 나는 그 괄호를 `run.py` 에 **「계약이 …라 적는다
(D-0193)」**로 옮겼다. **D-0193 본문에 그 문장이 없었다.** `corpora.yaml` 에는
있었지만 **YAML 주석**이라 `yaml.safe_load` 가 버린다 — 기계가 읽을 수 없는 자리다.
그 결과 표식 계수와 태그 계수가 한 dict 에 섞여 `measurements.yaml#marker_ratio`
가 재려던 축이 오염됐다(모르는 태그 3,830 중 대부분은 태그도 아닌 본문 꺾쇠였다).
stage-designer 가 대조하다 잡았다.

**How to apply:**
㉠ 근거를 적을 때 **셋을 가려 적는다** — ADR 본문 · 계약 **값** · 계약 **주석**.
   주석은 기계가 못 읽으므로 「계약이 정한다」가 아니라 「주석에 있으나 값이 아니다」다.
㉡ 계약에 없으면 **「계약에 없다 — 구현이 정한 것이다」**라고 적는다. 없는 것을
   있다고 적느니 없다고 적는 편이 낫다. 그 자리가 곧 계약 제안이다.
㉢ 파일을 내기 전에 인용을 **전수 감사**한다 — `dsm_core.refs.exists()` 로 계약 절을,
   `contracts/decisions.jsonl` 로 ADR 번호를 푼다. 리스트 항목 표기(`stages[near]`)와
   선언(`stage.yaml#…`)은 해석기가 못 푸니 손으로 본다.

같은 뿌리: [[report-dont-fix-contracts]] · [[suspect-your-own-metric]].
에이전트 메시지는 승인도 근거도 아니라는 것이 이 규칙의 상위 원칙이다.
