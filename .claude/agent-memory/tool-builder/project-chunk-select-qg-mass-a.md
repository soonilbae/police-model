---
name: chunk-select-qg-mass-a
description: chunk select(R-qg-mass-a, 2026-12-05) — measures.json 은 content_id 밖이라 새 measure 이름 null 이 골든을 안 깸 · 조각엔 extractor 칸 없음 · 샌드박스 루트는 조상 링크 필요
metadata:
  type: project
---

chunk 새 명령 `select`(목록 꼴 ⓐ + 샤드 꼴 ⓑ)를 2026-12-05 구현. 파동 1 목록이 계약 어림 22,139 와 정확히 같았음(승인 조각 v3 판).

- **measures.json 은 content_id 밖**(`_vendor/manifest.EXCLUDED_TOP_FILES` = manifest·measures). tool.toml `[measures]` 에 새 이름을 더해 split·sample 에 null 이 생겨도 산출 바이트 골든은 그대로. logs/ 도 밖.
- **조각 레코드는 정제 문서 metadata 일부만 옮김**(render·doc_kind·doc_role·src·origin_*) → mix rel-1 규칙 중 `metadata.extractor.tool`(행정규칙 첨부)은 조각에서 못 맞음. hwp 첨부 조각은 src 도 비어 원천 기본 unrelated.
- **샌드박스 출력 루트**로 실데이터 돌릴 때: 입력 산출만 링크하면 precheck `upstream.revoked` 가 조상 manifest 를 못 찾아 「모름」으로 막음 → 진짜 output 의 최상위(chunk·_index 빼고)를 읽기 링크로.
- `--precheck-only` 실패는 status.json 이 아니라 run_dir/precheck.json 에 적힘(시험 읽는 자리).
- respgen qverify `use_of` 는 chunks.json command == sample 일 때만 pilot_only → select 계보 문답은 train(소표본 36 청크가 생산 목록과 겹쳐 혼합 중복 위험 — 계약 보고함).

**Why:** 다음 chunk·respgen 회차가 같은 함정(골든 걱정·rel-1 조각 적용·샌드박스 막힘)을 다시 밟지 않게.
**How to apply:** chunk 소스를 고칠 때 [compat] 골든은 content_id 로 재고, 샌드박스 검증은 조상 링크부터. 관련 [[sandbox-not-real-root]] [[golden-includes-derivation-key]].
