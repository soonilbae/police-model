---
name: feedback-sandbox-not-real-root
description: 산출이 바뀌는 수정은 DSM_ARTIFACT_ROOT 샌드박스에서만 검증한다 — 진짜 루트 재실행은 사람이 잡는다
metadata:
  type: feedback
---

> **v1(dsm) 에서 이식한 교훈(2026-10-15).** 경로·명령(`dsm …`, `contracts/`, `stage.yaml`, `SP*/`)은 v1 것이다. v2 대응: `pmodel …`, `recipes/police/`, `tool.toml`·`types.toml`, `docs/`. 원칙만 가져가고 경로는 v2 로 읽는다.

산출을 바꾸는 수정을 했으면 **`DSM_ARTIFACT_ROOT` 를 임시 디렉토리로 돌린 샌드박스에서만**
`dsm run` 을 친다. 진짜 아티팩트 루트에는 치지 않는다.

**Why:** 진짜 산출이 바뀌면 `contracts/corpora.yaml#expectations` 의 BLESSED 기준선과
`reproduction_verified` 블록이 낡는다. 그 재승인은 **사람만 한다**
(`bless_by: 사람만 한다`). 에이전트가 먼저 덮어쓰면 "무엇과 같아야 하는가"를
파이프라인이 스스로 정한 꼴이 된다. 2026-08-30 D-0196 작업에서 사람이 명시했다 —
"진짜 재실행은 내가 잡는다(끝나면 재현 기준을 다시 승인해야 한다)".

**How to apply:**
- 샌드박스는 **큰 디스크 위**(`$DSM_ROOT` 옆)에 잡는다 — 원천 1~2 GB 를 다시 쓰므로 `/tmp` 는 좁다.
  지금 기계(dgxa100-05)는 `/home` 이 28 TB 로 그 자리다. 옛 기계의 `/raid` 는 없다 (D-0276).
- `--unit <하나>` 로 좁히면 몇 분이면 끝난다. 그때 게이트는 `INDETERMINATE` 가 정상이다
  (나머지 단위가 안 돌았으므로) — **결함으로 보고하지 마라.**
- 대조군은 진짜 루트의 옛 산출이다. 파일별 sha256 으로 **몇 개가 왜 달라졌는지**까지 재고,
  잔차가 0 인지 확인한다(예: 토큰 증가분 = 새 문서분 − 표기 축소분).
- 기준선이 낡았다는 사실은 **보고에 적는다.** `rebless_when` 의 어느 항에 해당하는지까지.

관련: [[feedback-report-dont-fix-contracts]] · [[feedback-numbers-explain-themselves]] ·
[[feedback-negative-control]]
