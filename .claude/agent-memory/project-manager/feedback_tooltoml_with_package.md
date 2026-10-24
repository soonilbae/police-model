---
name: tooltoml-with-package
description: 새 도구 회차에서 tool.toml 을 패키지보다 먼저 두지 마라(계약 시험이 tools/* 를 자동 발견해 실패) — 루트 pyproject members·uv.lock 은 한 손이 골격과 함께 한 번에
metadata:
  type: feedback
---

계약 담당에게 「tools/<도구>/tool.toml 은 만들지 말고 초안을 계약 문서 안에」를 명시하고, 구현 회차 첫 단계로 **한 구현자(손 A)가** 모든 새 도구의 최소 pyproject 골격 + 루트 workspace members + `uv lock --offline` 을 한 번에 한다. 그 뒤 각 도구 pyproject 소유는 그 도구 손으로 넘긴다.

**Why:** 2026-10-23 세로 한 줄(게시판 27번) 시작 때 빠른 시험 16건이 실패 중이었는데, 전부 병행 팀(pdf2md·hwp2md)이 tool.toml 을 패키지보다 먼저 둔 탓이었다(`test_tools_are_workspace_members`·entrypoint import·[parameters] 대조). 루트 pyproject.toml·uv.lock 은 병행 팀도 고치는 공유 파일이라 여러 손이 고치면 충돌한다.

**How to apply:** 회차 시작 때 기준선 시험을 직접 재서 「남의 실패」를 먼저 기록해 두고(우리 몫과 가르기), 구현 배분 공통 규칙 파일(`work/team/<회차>/R2-common.md` 꼴 — 손별 파일 집합 표)을 만들어 모든 자식에게 같은 파일을 읽힌다. 관련: [[split-impl-by-module-set]] · [[parallel-by-file-set-and-scribe]]
