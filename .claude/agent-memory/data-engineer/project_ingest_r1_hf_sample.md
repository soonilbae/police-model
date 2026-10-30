---
name: ingest-r1-hf-sample
description: ingest 회차 1(HF 13원천) 표본 점검 2026-10-29 — 스크립트 위치, 외삽 measure 오류 원인, 앞 M행 라벨 편향, 그래프 dup_group 거짓 묶음
metadata:
  type: project
---

work/ingest-r1/de/ 에 독립 재계산 스크립트(replay_check·sft_check·oasst_check·smol_check·square_check·nemo_check·manifest_check·estimate·memcost·fullstats). `python3 -I` 는 스크립트 폴더를 path 에 안 넣으므로 sys.path.insert 필요.

- 수지·권리·출처·원문 일치는 13원천 전부 통과(글자 수·id 집합 독립 일치). 문제는 외삽 measure 와 dup_group 키.
- 외삽 raw: 표본에서도 파일 전체를 해시하므로 byte_ratio 만 곱해야 하는데 records 비까지 곱함(fineweb2 81,530s 대 실제 약 60s). byte_ratio=1 인 rows 전용 표본은 raw 전체 시간 = 표본 시간.
- 외삽 qa RSS: 표본 peak 전체를 레코드 비로 곱함 → 4~8배 과대. 실제는 merge_qa 의 recs 리스트(레코드당 10~35KB, 직접 잼)만 비례. 단 merge_qa 가 전부 메모리에 두는 것은 사실(yisang_stem 전체 약 55~75GB).
- dup_group 키(kind+질문+answer 필드)에 prompt.options 응답 본문이 없어 graded 기록(SQuARe·Nemotron 응답)이 응답이 달라도 묶임.
- 표본 앞 M행은 라벨 정렬 편향(SQuARe response train 500/500 비수용), aya 언어 쏠림 — 분포를 전체로 일반화 금지.
- 확인 요령: replay 산출은 id 순 정렬이라 원천 순서와 다름(id 집합·텍스트 일치로 대조).

**Why:** 조율자가 전체 실행 전 예상 시간·메모리를 사람에게 보고하려고 함. **How to apply:** 외삽 값은 출처를 의심하고 per-record 직접 측정으로 재추정.
