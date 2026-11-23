---
name: eval trainblock tb-1 건조 검증 2026-11-23
description: 외부 벤치 11종 열쇠 64,711 독립 재현 일치, bm-1 학습 꼴 적중 100%·보기 붙인 꼴 0, pbench 겹침 5,146(KMMLU-Redux만), de 스크립트 위치
metadata:
  type: project
---

산출 c25258baee3f(dry·dry2 바이트 같음, measures 는 wall_seconds 만 다름). 독립 재구성(common.py N()/H())으로 열쇠 집합·kind·item_id 까지 전부 일치, 원천별 셈 11개 일치, 겹침 전 줄 142,268 − 64,711 = key_collisions 77,557.

**Why:** 학습 기록이 벤치 문항을 그대로(user=질문 글, assistant=정답 글) 담으면 bm-1 열쇠가 100% 걸리지만, 보기 목록을 붙인 흔한 SFT 꼴이면 0 — 정확 일치 차단의 한계 규모(보기 꼴 101,555/111,359 기록).

**How to apply:** 다음 trainblock 회차·mix 배선 검증 시 /home/knpu/.claude/jobs/e23e1d7f/tmp/tb1/de/ (c1 재현·c2 bm-1·c6 pbench 겹침·c10 장부) 재사용. 출력 큰 스크립트는 백그라운드로(c2 약 10분, 버퍼링).
- KoSimpleQA 1,938 = 원본 1000 + updated 938(같은 질문 2번, 정답 표기만 11개 다름 → 흔한 질문 11 오분류)
- pbench v01 겹침 5,146 = KMMLU-Redux 만, 나머지 26 = pbench 가 뺀 13문항×2, pbench-only 1줄 = ext 흔한 질문 규칙이 질문 열쇠 안 지은 1건
- 지문(doc_ref) 문항: KoBBQ 78,848 전부 + KBL 288(8.5%, 고정 발문 4~5종)
- 출력에 문항 글 없음(한글은 measures_meaning 설명뿐). 거짓 양성 주의: 짧은 접두 검색은 hex 키와 우연 일치("facade")
