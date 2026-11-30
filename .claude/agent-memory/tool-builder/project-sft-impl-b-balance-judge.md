---
name: sft-impl-b-balance-judge
description: SFT-impl-B(2026-11-30) mix 총 건수 null 두 수·mix.sft_balance + judge_gemma_repro.py — evcond-1 의 batch_invariant_policy 가 A0m(best_effort)·후보(required, 칸 없음)로 갈려 판정이 늘 3
metadata:
  type: project
---

- mix: `sftbalance.py`(measure `mix.sft_balance` + 사후 `mix.balance_recount`) · 응답 토큰은 `sft_outputs` 의 토큰화를 입력 기록마다 받아 옴 · null 문구는 `null_total_message`(X = capacity 반복 1). 레코드·exposure·resolved_config·content_id 불변, derivation_key 만 바뀜(소스 지문) — mix content_id 는 measures 를 안 담는다.
- `scripts/ops/judge_gemma_repro.py` 자기 시험 19 · 실제 출력 루트에서 기준 여섯 승인·문턱 0.67743/0.65208 재현.
- **막힘(계약 질문으로 보고)**: §42.17 `evcond-1` 이 `eval.determinism.batch_invariant_policy` 를 필수 같음으로 두는데, A0m 단계만 `eval.measure_only.batch_invariant`(best_effort)를 받고 ev_gemma_sft·ev_final_pool_gemma·ev_sft_pilot5_gemma 는 기본 required → eval 은 required 면 그 칸을 안 적음 → 문안대로면 모든 짝 불일치. 구현 회차 A 의 `edges.reference_is_pair` 넓힘도 같은 이유로 pilot_mismatch.
- 작업 사본 격리 가드: 셸 변수·`;`·heredoc 안 파이썬에 PYTHONPATH 를 주면 거부 — `PYTHONPATH=<절대 경로 나열> python …` 한 줄, 파일 수정은 Edit/Write.

관련: [[baseline-from-archive]] [[contract-literal-over-interpretation]] [[report-dont-fix-contracts]]
