---
name: v1-pdf-conversion-audit
description: 2026-10-23 v1 PDF 변환 오류 조사 — v1 은 KCI 를 한 편도 변환 안 함, MinerU 4 txt 도 OCR/VLM 돌림·줄 정보 없음, (y,x) 재정렬이 2단 섞음, 측정 스크립트 위치
metadata:
  type: project
---
2026-10-23 pdf2md 설계 입력으로 v1 PDF 변환 오류를 전수 조사했다. 보고서 `work/research/2026-10-23_v1_pdf_conversion/REPORT.md`, 스크립트 `scripts/research/2026-10-23_v1_pdf_conversion/` (s01~s11 + 이식 후보 순수 함수 `pdf2md_postcheck_rules.py`).

비자명한 사실:
- v1 policecorpus 는 KCI 26,751편을 **한 편도 텍스트로 바꾸지 않았다**(text_status 전부 NULL), DOAJ 60편만. v1 의 PDF 경험(dsm s01, MinerU 3.4.5)은 치안정책연구·경찰매뉴얼 등 2,234문서·108,102쪽. v1 원본 PDF 는 이 기계에 없다(/home/dsm 없음) — 산출 md 와 기록만 볼 수 있다.
- v1 조립기 `_middle_md` 가 블록을 (y,x) 로 다시 정렬 → 2단 섞임(KCI 표본 2단 쪽 97.8%), 되살린 머리말·각주가 문장 중간에 30,270곳.
- MinerU 4.0.12 `parse_mode=txt` 도 OCR-rec·VLM·수식 추론을 돌리고, 블록 안 줄바꿈을 지운다(4,733블록 중 3). → 「OCR 안 씀」은 텍스트층 대조로만 보장된다.
- v1 s02 는 한글 줄끝을 전부 공백 없이 이었다(경계 추정 42~53%).
- KCI 입력: 띄어쓰기 소실 29%, 비표준 DRM 18(HLSW:TYP6·Adobe.APS — 트레일러 /Encrypt), 표준 암호 53, Hancom 계열 보이지 않는 글자(렌더 모드 3) 11%.
- 측정기 검증: 내 재계산이 v1 stats 와 자간 줄 3,208·FFFD 1,632 로 일치.

**Why:** pdf2md 구현·수락 시험에서 같은 결함을 다시 찾지 않도록.
**How to apply:** pdf2md 산출 검사 때 이 보고서 §6 fixture·§5 검사표를 기준으로 쓰고, KCI 파일럿 결과는 이 수치와 대조. 관련: [[p0-spine-s4-check]]
