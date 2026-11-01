---
name: feedback-format-specific-files
description: 서식 정리(ruff format)는 파일을 지정해서만 — 폴더째 돌리면 도구 안 공용 모듈 바이트 사본(_vendor)이 바뀌어 원본 대조가 깨짐
metadata:
  type: feedback
---
구현자에게 서식 정리를 맡길 때 「폴더 전체」가 아니라 「바뀐 파일 지정」으로 지시한다.

**Why:** 2026-11-01 pdf2md 폴더째 format 이 _vendor 사본 3개를 바꿔 사본 대조 시험이 깨짐(되돌림). 도구 소스 서식 변경은 소스 지문도 바꿔 승인 근거를 깨뜨릴 수 있음.

**How to apply:** 지시문에 「그 파일만 ruff format, _vendor 금지」를 넣고, 도구 src 서식은 [compat] 확인과 함께. [[feedback_freeze_before_verify]]
