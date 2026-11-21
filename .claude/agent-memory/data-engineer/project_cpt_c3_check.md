---
name: cpt-c3-check
description: cpt 구현 회차 C3 CPU 시험 산출 독립 재계산 — 81항목 중 78 통과, 실패 3 = 죽인 뒤 남은 _tmp-, 지적 = 이은 학습 measures 혼합 누적, 스크립트 위치
metadata:
  type: project
---

2026-11-21 cpt C3 (stable·pretrain·resume_from·points·merged·state) 검증. 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/c3/de/c3check.py`(전 항목)·`neg.py`(음성 대조)·`ledger_disk.py`(수지 대사). 실행 `envs/train-hf/bin/python -I c3check.py <c3_cpu0>`.

- 작은 시험 기대 수치: 걸음 토큰 32, main 49·anneal 12, A=50, T=61, W=2, 병합 지점 53·57·61, 지점 걸음 [2,5,10,20,40,49,53,57,60,61]. 「마지막+간격」 해석이면 [2,5,10,30,49,50,53,57,61] 로 갈려 시험이 해석을 가름.
- 통과: 일정·지점·병합(텐서 13개 바이트)·이어 학습 바이트 동일·kill 재개 동일(single·fsdp·fsdp_n 바이트까지)·state 칸·eos·장부 닫힘.
- 의심: 이은 학습(c) measures 가 혼합 — cpt.steps=12(이번)·loss_first(이번)인데 tokens_seen·ledger·step_seconds·throughput.steps_measured 는 누적 1…T. measures_meaning 이 steps=이번, tokens_seen=스텝×걸음토큰 이라 12×32≠1952.
- 죽인 run 뒤 `_tmp-*`(빈 uuid 4 + `_tmp-fsdp-*` 열 파일) 가 남음 — spine 규약상 보이지 않는 것이나 실제 크기에서는 tokens 열 파일이 디스크를 먹음.
- 시험 빈틈: 지점 위치가 전부 걸음 토큰의 정수배(올림 경로 미시험), 끝 토큰이 정수 하나(목록 ⊇ 미시험), 이은 학습 2 순위 없음.

**Why:** 다음 회차(C4·C5)가 같은 산출 꼴을 쓰므로 기대 수치와 혼합 누적 문제를 재사용. **How to apply:** 새 산출이 같은 작은 시험이면 c3check.py 를 그대로 돌려 비교.
