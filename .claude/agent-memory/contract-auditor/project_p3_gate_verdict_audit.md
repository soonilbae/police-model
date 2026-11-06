---
name: project-p3-gate-verdict-audit
description: 2026-11-06 단계 3 설계 회차(ckpt §13 반입 관문·verdict.md·pbench §18.11·eval §14.9) 선언 감사 지적 PV1~PV15, 다음 PV16
metadata:
  type: project
---

2026-11-06 감사(정제 전체 실행 중 — 읽기만). 이전 MD 감사 다음 회차.

- PV1 verdict §5 추천 ⓐ(gate_change 가 게이트 목록) 가 설계 263·table-1 ⓪-b 「안전장치는 판정 시험 전」과 어긋남 — 안전장치 게이트가 봉인 여는 단계에 있으면 봉인을 쓴 뒤에 판정됨; sealed.issue 는 상류 게이트 통과를 보지 않음. runner.py:955-957 은 고정 결정 중 아무 하나로 open_sealed 를 기록하게 두고 sealed.py:73-74 는 거부(비대칭)
- PV2 계획 P3 screen 행 ② 「eval 순전파」·config candidates 주석 「칸 정본 §12.2」 vs ckpt §13.3(import 가 ③④, CPU) — §12.2 ③ 도 eval
- PV3 ckpt §13.1 순서 2(fetch_enabled false 로 --precheck-only) — enabled_by false 면 run skipped, 도구 precheck 안 돎(runner.py:569)
- PV4 CK-10 음성 대조 model_files_missing vs §13.3 model_files_changed; 「fetch 없이 import」 vs 영수증 소비 필수
- PV5 CK-11 가짜 fixture(난수 가중치)는 정상 경우도 손실 비율 ≈1 ≥ 0.8 → 양성 사례가 실패
- PV6 메모리 식 정본이 external_gpu 주석(헤드룸 키 언급 없음) + 새 키 주석 + ckpt §13.4 세 사본; CK-16 「지금 headroom 0.10」 vs config null; verdict §10 ③ 이 ckpt 결정을 verdict 문서에
- PV7 each_model vs 설계 §6.6 variants(STAGE_KEYS 에 있으나 미구현) 겹침; 놓친 길 = 한 run 이 목록 전체를 params_from_config 로 받는 길(기각 이유 미기재)
- PV8 config-summary(새 키 4개 없음)·ledger-summary(D2-0385~0390 없음) 재생성 안 됨
- PV9 test_p1_close_te UNREAD_NEW_KEYS 에 새 4키 안 더함(주석은 「어느 run 도 안 읽음」)
- PV10 PB-70 「derive·synth·mix 계약에도 같은 번호」 — 실제 없음
- PV11 eval §14.4·pbench §18.5 「Wilson·베타 사후」 vs verdict 라이브러리에 베타 없음
- PV12 ckpt gate ⑥ 의 license 출처 둘(checkpoint.declaration vs 파라미터 model) 우선 미정
- PV13 v1 줄 표기 작은 오차: blocklist _STATUTE_CACHE :56→:57, unit_stem_link 397-470→397-476, benchgate 727-790(파일 787줄), _largest_remainder 876-916(함수 909 끝), generation.py 66-140(클래스 66-162)
- PV14 장부 번호 D2-0391~0399 결번 + 0400~0406 선점(기존) → 다음 번호 모호; verdict.md 파일 이름이 자리 결정 ① 를 앞질러 정함; 설계 §4 ckpt 행 출력 칸에 model_receipt·model_gate 없음
- PV15 ckpt §12 머리에 「§13 이 이김」과 「이 절이 이김」 공존, §12.2 끝·§12.3 ④ 「구현 회차가 정함」 낡음

통과: spine 주장 ⓐⓑ 코드로 맞음(recipe.py:37, gates.py:237, sealed.py:73-74); 수치 재계산 전부 일치(1−0.975^K, 감사 이항 꼬리, mid-p, Wilson, ⑤ 식); Q2-147 닫힘 반영; CK/VD/PB 번호 충돌 없음; 시험 문항 원문 없음; config 키 경로 전부 실재; check_plan_consistency 오류 0; frozen 게이트 없음(새 공백 없음).

**How to apply:** 재감사는 PV1·PV2·PV3·PV4·PV5 먼저.
