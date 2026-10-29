---
name: pdf2md-v4012-pilot-2026-10-24
description: 2026-10-24 pdf2md 4.0.12 사전 파일럿 검사 — 엔진 판 diff·처리량 단계 가르기·전체 외삽 스크립트(v01~v06), 본 프로세스 직렬 일이 엔진보다 김
metadata:
  type: project
---
스크립트 `scripts/research/2026-10-24_pdf2md_quality/v01~v06_*.py`, 결과 `work/research/2026-10-24_pdf2md_quality/v4012/`, 보고서 `work/pdf2md-pilot/2026-10-24/REPORT.md`(보고 스크립트 출력 + 손 절 4개).

비자명한 사실:
- pdf2md 는 32파일 청크마다 쪽 판정(prepare)→엔진→병합(finish)을 **직렬**로, 끝에 사후 검사(postcheck, 텍스트층 다시 읽음)도 직렬. KCI 50편: 청크 사이 워커 0개 25초, 사후 검사 72초. 전체 외삽에서 이 직렬 몫(KCI 약 19시간)이 엔진(2장 9.4시간)보다 큼 → GPU 2장이 1장보다 조금만 빠름.
- 엔진 로그 파싱: worker*.log 의 window_plan(작업 시작)·infer_performance(끝), vlm-gpu*.log 의 'Available routes'(준비)·loggers 10초 줄. measure gpu_seconds 는 GPU 시간이 아니라 작업 초 합. wall_seconds 는 도구 시작→measure(사후 검사·종료 제외).
- 결정성: 1장/2장 shard 바이트 같음. measures 의 engine_post_ocr_events 는 진행 막대 셈이라 실행마다 다름(내용 아님).
- 4.0.12 가 KCI 10054260 목차 47자를 본문·부속 어디에도 안 남김(4.0.11 은 못 놓은 글로 보존) — 텍스트층 글자 대사(v03)로 잡음.
- 학술 범위 C 사이버 185 = census 에서 KCI 122 + DOAJ 63 — 학술 범위에 DOAJ 포함. 행정규칙 PDF 는 census 에 없음(admrul_file_decisions 로 셈).

**Why:** 다음 4.0.12·계약 판 2 파일럿 검사와 전체 변환 시간 판단에 같은 단계 가르기를 재사용.
**How to apply:** 새 파일럿 산출이 오면 v01(diff)·v03(글자 대사)·v04(로그 단계)·v06(외삽)을 다시 돌림. [[pdf2md-quality4-2026-10-24]]
