---
name: feedback-numbers-explain-themselves
description: 산출의 숫자는 자기 뜻을 스스로 밝혀야 한다 — rows_meaning·scope·status 같은 옆칸을 붙이라는 확인된 선호
metadata:
  type: feedback
---

> **v1(dsm) 에서 이식한 교훈(2026-10-15).** 경로·명령(`dsm …`, `contracts/`, `stage.yaml`, `SP*/`)은 v1 것이다. v2 대응: `pmodel …`, `recipes/police/`, `tool.toml`·`types.toml`, `docs/`. 원칙만 가져가고 경로는 v2 로 읽는다.

manifest·stats 에 숫자를 남길 때 **그 숫자가 무엇을 센 것인지 옆칸에 적는다.**
`rows_meaning`("origin.jsonl 행 수 = 인벤토리에 올린 파일 수다. 판례 건수가 아니다") ·
`source_bytes_meaning` · `extensions_scope`("role=data 만") ·
`status: "설계 제안치 — 계약 미등록"` 같은 형태다.

**Why:** `project-manager` 가 조달 3단위 검수에서 이 방식을 명시적으로 짚고
"그대로 유지하라"고 했다. 이 저장소가 폐기한 코퍼스의 직접 원인이 "만든 방법을
모른다"였고, 숫자만 남은 기록은 다음 사람이 **다른 뜻으로 읽는다** — 실제로
`outputs[].tokens` 가 646배 어긋난 채 기록된 사고가 있었다(D-0098).

**How to apply:** 새 산출 필드를 만들 때마다. 특히 ① 같은 이름이 단위마다 다른
것을 셀 수 있을 때(`rows`·`records`·`bytes`) ② 계약에 등록되지 않은 값을 낼 때
(반드시 `설계 제안치 — 계약 미등록` 을 붙이고 등록 제안을 보고에 올린다)
③ 세는 범위가 일부일 때(어느 role·어느 config 만 셌는지).

**같은 원리의 구조적 형태** — 얇은 공통 몸통 하나(`unit_acquire(ctx, unit_id)`)에
단위별 래퍼를 붙이는 모양도 함께 승인받았다. 단위마다 관례를 복제하면
다음 단위에서 반드시 하나가 빠진다(실제로 `ctx.heartbeat()` 가 그렇게 빠졌다).

같이 볼 것: [[feedback-negative-control]] · [[feedback-report-dont-fix-contracts]]
