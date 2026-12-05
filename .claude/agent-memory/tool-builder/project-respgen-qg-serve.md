---
name: project-respgen-qg-serve
description: respgen R-qg-serve(2026-12-05 §35.33 ②④) 서빙 손잡이·벤치 — 같은 도구 열쇠·다른 run 이 부분 산출 공유 결함, RG-ctx 시험이 vllm.LLM 부름 글을 잼, 계약 시험 1시간+
metadata:
  type: project
---

R-qg-serve(qgen 서빙 손잡이 8개 + 벤치 단계 qgen_bench_serve run 8) 에서 알게 된 것.

- **재현 실측용 「run id 만 다른 두 run」은 도구 derivation_key 가 같다** — run id 는 spine run_key 에만 듦. qgen 부분 산출이 `_partial/<열쇠>/qgen` 이면 늦은 run 이 앞 run 덩이를 이어 받아 재현이 거저 같게 나오고 먼저 끝난 run 이 남의 부분 산출을 지움 → 자리에 산출 이름 칸을 넣음. 도구 캐시(keyindex lookup)는 이름별이라 안전.
  **How to apply:** 「같은 설정 두 번」 벤치를 설계·배선할 때 도구 쪽 공유 자리(부분 산출·캐시·tmp)를 먼저 grep.
- `tests/test_rg_ctx.py::test_worker_llm_call_adds_only_ctx_kwargs` 가 `self.llm = vllm.LLM(` 첫 부름의 **소스 글**(8칸 들여쓰기 닫는 괄호까지)을 단언 → 새 엔진 인자는 기본 부름을 그대로 두고 손잡이 갈래를 별도 함수(serve_llm)로.
- vLLM 0.28 `LLM.get_metrics()` 는 `disable_log_stats=False` 일 때만(기본 True 라 assert) — 손잡이 준 run 만 지표 켬. Prometheus 이름 `vllm:num_preemptions`.
- 가짜 엔진 `*kill_after` 는 엔진마다 셈 — 엔진 4 + 연속 채움이면 엔진당 호출이 적어 4 로는 안 죽음(2 로).
- 기준선: tools/respgen 만은 `git archive HEAD tools packages recipes pyproject.toml` + pmodel.toml + docs 로 사본 실행 가능(docs 없으면 4 실패). pmodel-testing·core 를 사본으로 돌리면 수집 오류 15 → 새 트리 실패만 하나씩 원인 확인. 그 계약 묶음(fx_stage_isolation 제외)은 1시간 넘게 걸림.
- `test_engine_context_contract::test_local_teacher_wiring` 은 HEAD 부터 실패(teacher_max_model_len 소비 목록) — 이 잎을 읽는 run 을 더하면 목록이 더 늘어남(test-engineer 몫).

[[feedback-baseline-from-archive]] [[project-respgen-qg-balanced-runcost]] [[feedback-negative-control]]
