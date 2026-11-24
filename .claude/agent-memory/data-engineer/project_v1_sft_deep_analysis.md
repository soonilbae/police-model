---
name: v1-sft-deep-analysis
description: v1 지시학습 심층 분석 2026-11-23 — 코드·자료 디스크에 없음(로그만), 갱신량이 원인1, 형식 몫 KMMLU 70%·MMLU-Pro 4%, 스크립트 위치
metadata:
  type: project
---

v1 SFT 실행 판 코드·학습 arrow·최종 114.3만 행·새 도메인 문답 391,711 은 디스크에 없다(/DATA/dsm/dsm/{repo,source,logs,venvs}·s11_finetune 빈 디렉터리). 저장소 dsm/ 은 10월 판. 디스크 SFT 자료는 10-13 모체 1,541,501 + sft_clean 66.3만(일반 몫 직접 측정 가능)뿐.

**Why:** 이 한계가 코드 판정 불가의 원인 — 로그에 찍힌 것(응답만 손실 37.2%·전역 토큰 평균·chatfmt 심기 [1,106,50])으로만 판정. sft.md §26.1 「labels 전부」는 10월 판 기술이라 실행 판과 다름(정정 요청 N6).

**How to apply:** 결과 문서 docs/research/2026-11-23_v1-sft-deep-analysis.md, 스크립트 scripts/research/2026-11-23_v1-sft/p1~p5. 핵심 수치: 응답 토큰/행 84.6 대 82.2(재구성판 같음), 손실 토큰 17.4배·학습률 합 2.6배 차, 형식 몫 KMMLU 70%·MMLU-Pro 4%, 일반 몫 코드 0.5%, 기울기 폭주 9,595(걸음 62)·재구성판 걸음 25 손실 ×2.07. v2 연구 갈래 B 는 걸음×학습률 v1 의 약 72배(15만행·16행/걸음·2e-5).
