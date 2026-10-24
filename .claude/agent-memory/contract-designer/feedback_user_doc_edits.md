---
name: feedback-user-doc-edits
description: 사용자 문서(README 등)를 고칠 때 selftest [8s] 가 잡는 함정 — "N단계/N개 스테이지" 표기와 구현 현황 문구
metadata:
  type: feedback
---

> **v1(dsm) 에서 이식한 교훈(2026-10-15).** 경로·명령(`dsm …`, `contracts/`, `stage.yaml`, `SP*/`)은 v1 것이다. v2 대응: `pmodel …`, `recipes/police/`, `tool.toml`·`types.toml`, `docs/`. 원칙만 가져가고 경로는 v2 로 읽는다.

`README.md`·`design_pipeline.md`·`pipeline/README.md`·`scenario_pipeline.md` 를 고칠 때 **`selftest.sh` 의 `[8s]` 절이 문서와 도구의 어긋남을 기계로 잡는다**(D-0110). 걸리는 자리 둘:

- **숫자 + `단계`/`스테이지`/`DAG`.** 정규식 `(\d+)\s*개?\s*(?:스테이지|단계|DAG)` 가 5~40 범위의 값을 잡아 **실제 `pipeline/stages/*/stage.yaml` 개수와 다르면 불합격**시킨다. 절차를 "① ② ③" 이나 "걸음"으로 쓰고 **"3단계로 진행합니다" 같은 표기를 피한다** — 스테이지 수를 말하려는 게 아니어도 걸린다.
- **"스테이지 구현은 아직 없다" 계열 문구.** `run.py` 가 하나라도 있으면 거짓이 되어 불합격한다.

**Why:** 사용자는 "이게 나에게 쓸모 있나" 걸음에서 이 문장들을 만난다. 문서가 거짓이면 나머지를 스스로 확인할 방법이 없다. 실제로 문서가 "15개 스테이지"를 세 번 적는 동안 실제는 16이었다.

**How to apply:** 사용자 문서에 절차·목록을 새로 쓸 때. 고친 뒤 `bash pipeline/selftest.sh` 로 확인하되, 미리 이 정규식을 직접 돌려 보면 빠르다. 기준선 확인은 [[feedback-verify-baseline]], 문서 동기화 원칙은 [[feedback-design-doc-sync]].
