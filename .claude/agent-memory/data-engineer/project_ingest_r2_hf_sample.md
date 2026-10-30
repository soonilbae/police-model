---
name: ingest-r2-hf-sample
description: ingest 회차 2(판 10) HF 13원천 표본 재실행 점검 2026-10-29 — 회귀·언어 거름·묶음 키 확인, 외삽식 잔여 결함(qa Δ=0·id 몫 거짓·병렬 무시), 소형 3종 전체 실측 대조
metadata:
  type: project
---

work/ingest-r2/de/ — common.py(`ver(name,cv)` 로 판 9/10 구분), regress·ledgerdiff·lang_check·dup_check·extrap·overhead·memcost10·estimate10·full_lang·volume. 산출 디렉터리는 이름마다 판 9·10 둘이 남아 있으니 manifest contract_version 으로 가를 것.

- 판 10 확인됨: 11원천 기록·문서·글자 수·id 집합 판 9 와 동일(바뀐 것 장부 칸·sample.records_read·measure 뿐), Aya 3750→298(kor 5·eng 293), oasst2 표본 4186→2050, SQuARe 거짓 묶음 374→0, Nemotron 90→16(전부 같은 응답).
- 전체 실측(소형 3종): oasst2 keep 40,501·제외 44,817·Aya 전량 kor 361+eng 4,194 = 계약 숫자와 독립 재계산 일치. oasst2 한국어 경로 메시지 30개뿐(사실상 영어).
- 외삽 시간식: 단계 시간은 실측 ±20% (dolly 2.3→1.9 text, qa 3.0→3.4, nemo 12→14.9, oasst2 29.4→31.9) 하지만 후검사·기동 제외라 전체 프로세스 시간은 1.6~2.0배.
- 외삽 메모리식(잔여 결함): qa Δ=(표본 peak−base)×배율 은 워커/parquet 일시 메모리를 곱해 smoltalk2 67GB(직접 12GB), base 가 이미 peak 이면 Δ=0(SQuARe 0.5GB, 직접 2.3GB), 길이 편향(yisang 36 대 직접 67GB). text id 몫도 같은 구조(finemath 49GB 거짓). 소형 3종에서 qa 직접식(레코드당 KB×N×1.3)은 ±15%, 도구식은 −40%~+62%.
- 병렬: workers=min(16,cpu), 청크 5만 행. 웹 text 는 직렬 병합·후검사가 지배 — 20만 행 표본(4청크) 160s 대 선형 295s. 선형 외삽은 상한.
- 프로세스 maxrss(/usr/bin/time) 가 단계 peak 보다 큼(oasst2 2.2GB 대 1.18GB — 후검사 몫).

**Why:** 조율자가 전체 실행 전 사람에게 용량·시간·메모리를 보고. **How to apply:** 외삽 measure 를 그대로 옮기지 말고 직접 측정(레코드당 KB, 청크 병렬 적합)으로 재추정; 다음 회차에서 qa/text 메모리 식 고쳐졌는지 소형 전체 실측으로 재대조.
