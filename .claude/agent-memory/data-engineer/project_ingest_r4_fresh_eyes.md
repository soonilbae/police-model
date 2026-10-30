---
name: ingest-r4-fresh-eyes
description: ingest 회차 4(13 HF 원천, 전체 실행 전) 새 눈 점검 2026-10-29 — FW2 평가 문항 포함 620 문서·Nemotron REDACTED 970·사고 잘림·tulu 언어 구멍, 스크립트 work/ingest-r4/de
metadata:
  type: project
---

work/ingest-r4/de/ (REPORT.md 포함). 원천 전 파일을 열 단위로 훑음(pyarrow compute) — 스키마 드리프트·널·행 형식 문제 없음, 어댑터 함수 건식 실행 예외 0.
- 평가 대조(contam2.py: 정규화 UTF-8 36바이트 롤링 해시, 1/8 표집, numpy): FineWeb-2 620 문서·72 문항(KMMLU-Pro 15·Redux 10·KBL 30·경찰 9[26 held-out 0]); YiSang-HQ Redux 63문항 → 등록만 유지가 맞음; ystem·magpie·aya·oasst2 0.
- 함정: contam 스크립트의 거듭제곱표를 행그룹 크기마다 캐시해 메모리 498GB 로 폭증(즉시 pkill) — 전역 한 번만. 큰 병렬 작업 전에 free -g 확인.
- 남은 일 후보: Nemotron "REDACTED" 970행·잘린 <think>(tulu chosen 838·ystem 7,062)·tulu 비라틴 프롬프트 5.4%·oasst2 deleted/리뷰 거부 6.8% 는 ingest 표식 없음 → prep 규칙 필요.

**Why:** 전체 실행(4~10시간) 전 표본이 못 보는 것. **How to apply:** 다음 회차에서 prep 에 탈오염·잘림·REDACTED 거름이 생겼는지 이 수치로 재대조.
