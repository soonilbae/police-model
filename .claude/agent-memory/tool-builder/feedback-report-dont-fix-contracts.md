---
name: feedback-report-dont-fix-contracts
description: 계약·다른 단위의 결함은 고치지 말고 선택지와 근거를 붙여 보고한다 — 특히 계약과 구현이 말이 다를 때
metadata:
  type: feedback
---

> **v1(dsm) 에서 이식한 교훈(2026-10-15).** 경로·명령(`dsm …`, `contracts/`, `stage.yaml`, `SP*/`)은 v1 것이다. v2 대응: `pmodel …`, `recipes/police/`, `tool.toml`·`types.toml`, `docs/`. 원칙만 가져가고 경로는 v2 로 읽는다.

`contracts/**` · `SP*/PRD.md` · `pipeline/dsm_core/**` 는 수정 금지다. 작업 중 계약과 구현이
어긋난 것을 발견하면 **고치지 말고** 선택지 + 근거 + 파급(무엇이 재생성되는가)을 적어
보고한다. `contracts/decisions.jsonl` 도 쓰지 않는다 — 사람이 쓴다.

**Why:** 구현이 막혀서 인터페이스를 바꾸려는 것인지 인터페이스가 정말 틀린 것인지는
사람이 판단한다. 게이트를 못 넘을 때 게이트를 고치고 싶어지는 것과 같은 유혹이다.

**How to apply:** 보고에 세 가지를 함께 적는다 — ① 계약의 어느 절과 구현의 어느 줄이
어긋나는가 ② 갈래가 몇이고 각각 무엇을 바꾸는가 ③ 고치면 어떤 산출의 해시가 바뀌고
무엇을 재등록해야 하는가. 선택지는 내놓되 **고르지 않는다.**

같이 볼 것: [[feedback-negative-control]]
