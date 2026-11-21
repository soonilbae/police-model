---
name: cpt-c4-check
description: cpt 구현 회차 C4(출발 점검 preflight + 계약 정리 후속) 독립 재계산 — 120항목 중 FAIL 1(④ 재개 걸음 수 문안 대 코드), beyond_budget 16 정체, 스크립트 위치
metadata:
  type: project
---

2026-11-21 cpt C4 검증. 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/c4/de/` — `c4a_preflight.py <out-fsdp 루트> [--neg]`(report·plan 56항목), `c4b_chain.py <output-chain-fsdp>`(stable→이은 pretrain 64항목), `digest_try.py`(params_digest 직렬화 역추적). 실행 `envs/train-hf/bin/python -I`.

- 작은 시험 기대 수치(C3 와 같음): 걸음 토큰 32, main 49·anneal 12, A=50, T=61, W=2, 병합 [53,57,61], 점검 n=ceil(0.25×61)=16, 장부 in 1982 = out 512 + beyond 1456 + tail 14.
- params_digest 규칙 확정(역추적 일치): sha256(compact 정렬 JSON of params − params_hash_excludes − {decay_floor, merge, merge_k, resume_from}), preflight report 도 같은 함수(merge 뺌).
- 통과: report/plan 꼴·checks 재판정·② lr·③ 독립 재셈(σ̂ 포함)·blend 열 칸·장부·장비 시간 식·why[]·deferred_anneal 384·steps_measured 11·resume.json 이름·manifest 수지 221파일.
- 어긋남: §15.23 (나) 「k = n − min(3, n−1)」(비교 3걸음) 대 코드 `PREFLIGHT_RESUME_STEPS = 2`(k=14, 비교 2걸음 → ⑥⑦ 비는 2걸음 평균이라 재개 직후 예열이 섞임).
- 의심: stable 장부 beyond_budget 16 = main 99 시퀀스 중 한 걸음(2 시퀀스)을 못 채운 1 시퀀스 — 예산·limit 아님(C1 §15.19 ④ 결정 그대로). 계약 §15.22 「예산·limit 밖만」과 뜻 어긋남. ③ 은 이 크기에서 창 32 토큰·허용 0.53 이라 순서 결함을 못 잡음(값 일치로만 확인). `cpt.phases.tail_dropped` 27 대 `cpt.tail_tokens_dropped` 11 이름 같은 다른 정의.

**Why:** 다음 회차(C5 probe·망각 경보)가 같은 시험 재료를 쓰므로 기대 수치·스크립트 재사용. **How to apply:** 같은 작은 시험이면 두 스크립트를 그대로 돌려 비교.
