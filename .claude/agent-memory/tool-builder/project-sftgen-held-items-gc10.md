---
name: project-sftgen-held-items-gc10
description: sftgen 보존 대조 조항 단위(D2-0494, 엔진 gc-10) — 하위 호환 엔진 확장 꼴·표본 실행 measure 가 장부 줄로 세면 0·ruff 뒤 RELEASES 재기록·조각↔조 대응 규칙
metadata:
  type: project
---

2026-11-15 sftgen 회차(엔진 gc-10).

- **하위 호환 엔진 확장 꼴**: `GenTool` 끝에 기본값 있는 칸(`held_units: bool = False`)·`RunCtx` 끝에 기본 None 칸 — 옛 도구는 그대로. 다른 도구 사본은 옛 판 유지가 허용됨(`vendor status` 「뒤처짐 — 실패 아님」, `vendor check` 는 사본=그 판 기록만 봄).
- **ruff format 을 release 뒤에 돌리면 정본 바이트가 바뀌어 sftgen 사본이 「뒤처짐」** — 커밋 전이면 RELEASES.json 의 새 행을 지우고 release·sync 다시. **How to apply:** 정본 편집 → ruff format → release → sync 순서.
- **표본 실행(limit) measure 함정**: 조각 장부 줄·`taken_chunk_ids` 는 고른 조각만이라 건너뛴 조각 수가 늘 0 — 생성 전 제외 수는 `plan.plans` 전체에서 센다(excluded_addenda 결함 원인).
- 조각↔조 대응: chunk 글은 문서의 정확한 코드포인트 조각(text 길이 = end−start, 겹침 0), 이어지는 조는 (doc_id, end==start) 앞 조각의 마지막 `## ` 줄. 보존 목록 item 은 law 원천뿐이고 첫 보기 입력 문서마다 정확히 5 조.
- 하네스: `cd … && git …` 를 `;`·`$(…)`와 섞으면 워크트리 검증 거부 — git 은 단독 명령으로.
