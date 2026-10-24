---
name: feedback-persist-finding-ids
description: 재감사는 직전 보고의 지적 번호(M2·비대칭 4 등)로 오는데 보고서가 저장되지 않으므로, 감사 끝에 지적 번호→한 줄 요약을 메모리에 남긴다
metadata:
  type: feedback
---

감사 보고를 마칠 때 지적 번호(M1…·결측 n·비대칭 n)와 한 줄 요약·파일:행을 이 디렉터리의 `project_last_audit.md` 에 덮어써 둔다.

**Why:** 2026-10-17 재감사에서 조율자가 「M2·M3·M4, 비대칭 2·4·5·6 반영 확인」을 요청했으나 직전 보고 본문이 docs/reviews 에도 메모리에도 없어 항목별 대조를 못 했다(사람이 저장하지 않는 경우가 있음).
**How to apply:** 매 감사 마지막 단계(SubagentHandback 직전)에 갱신. 재감사 요청이 오면 먼저 이 파일을 읽어 「바뀐 축만」 범위를 정한다. [[reference-mechanical-checks]]
