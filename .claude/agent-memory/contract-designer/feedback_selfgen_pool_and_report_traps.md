---
name: feedback-selfgen-pool-and-report-traps
description: 자기 생성·보고 칸 계약(D2-0662) 함정 — 작은 혼합은 045 먼저 규칙에 통째 먹힘, 원천당 같은 K 풀은 「크기 비례」를 「같은 수」로 바꿈, eval 은 원 출력을 이미 저장, 걸음 크기 바꾼 파일럿은 점검 따로
metadata:
  type: feedback
---
1. **작은 혼합 몫은 고정 채우기 순서에 통째 먹힌다**: mix 일반 몫은 045 를 먼저 채움(키 없는 상수 — D2-0522). S_C 일반(안전 제외) 약 2,100 < 045 16,449 → S_C 일반 몫 = 045 100%. 몫이 작은 갈래에 새 응답 규칙을 걸 때 그 몫이 실제로 어느 원천에서 오는지 먼저 셈 — 사람 값이면 Q2(Q2-240).
2. **생성 단계가 원천마다 같은 K 를 내면 혼합의 「크기 비례」가 「원천마다 같은 수」가 된다**: 해시 순 섞기는 풀 크기에 비례하므로 풀을 K 로 자르면 영어 원천 셋이 과반(54%)처럼 뜻밖의 구성이 나옴. 추천 비율을 적기 전에 잘린 풀 크기로 다시 셈. 장치는 「같은 파라미터·S_C 전용 키」(mix §31.4 ③ 짜임)로 원천별 상한.
3. **eval 생성 채점 결과 줄은 문항마다 원 출력 전문을 이미 싣는다**(`genscore.py` `model_output[0].continuation`). 「원 출력 저장」 결정은 구조로 성립 — 더할 것은 사람이 보는 자리뿐이고, 산출 바이트를 바꾸지 않게 logs·끝 화면에 두면 `[compat] evaluate` 가 유지됨. 봉인 tier 는 logs 에 글 대신 id 만.
4. **걸음당 기록 수를 바꾼 비교 run 은 점검을 따로**: sft `edges.preflight_same` 이 `records_per_step` 를 대조 → 같은 점검을 받으면 `preflight_mismatch`. 또 `pilot_digest` 가 lr·R 을 포함해 본 run 의 파일럿이 못 됨(보고 전용) — 사람이 본 run 을 그 설정으로 바꾸면 자동으로 맞는 파일럿이 됨.
5. **진행 중 단계의 도구에 명령을 더하는 계약**: 소스 지문·contract_version 이 바뀌므로 「그 도구 run 실행 중 커밋 금지 + `[compat]` 기존 명령 골든 증거」를 시점 조건으로 회차 표에 적는다(respgen R-sg · eval EV-n5).

**Why:** D2-0662 계약 회차(2026-11-23)에서 1·2 를 처음엔 놓쳐 추천 구성(크기 비례 → Magpie 50%)을 틀리게 적었다가 다시 셈. **How to apply:** 혼합 몫·생성 풀이 얽힌 계약에서 추천 수치를 쓰기 전 「실제 풀 크기 × 채우기 순서」로 재계산. 관련: [[feedback-share-caps-feasibility]] [[feedback-ratio-phrase-vs-key-denominator]] [[feedback-respgen-merge-contract-traps]]
