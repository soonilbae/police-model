---
name: smoke-and-repro
description: 네트워크 차단 상태에서 pmodel 연기 시험(smoke)을 두 번 돌려 산출물 해시·manifest(시간 제외)가 같은지 비교하고, 계약 테스트·spine 상한·도메인 어휘 0 을 함께 확인한다(T-23·T-24·D2-0046). 완료 판정 전·PR 전에 쓴다.
---

# /smoke-and-repro — 연기 시험 + 재현성 + 상한

P0 전(`pmodel` 이 없을 때)은 1~2 를 건너뛰고 4~5 만 돌린다.

## 절차
1. 오프라인 env 를 강제하고 소켓을 차단한다: `HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1 TRANSFORMERS_OFFLINE=1 UV_OFFLINE=1 WANDB_MODE=offline`, pytest 는 `-p pytest_socket --disable-socket`.
2. `pmodel run smoke --output <임시 output 루트 A>` → 다시 `--output <루트 B>`. 두 루트의 `output/*/*/*/manifest.json` 에서 `created`·`host`·`attempt` 를 뺀 뒤 content_id 와 files[].sha256 을 비교한다. seeded=true 도구는 전부 동일해야 하고, 비결정 도구는 measures 허용 오차 안이어야 한다. 다른 것이 있으면 어느 도구의 어느 파일인지 적는다.
3. 같은 루트에 smoke 를 **한 번 더** 돌려 두 번째는 실행 없이 재개(모든 단계 캐시 적중)되는지 본다.
4. `uv run --offline pytest -q -m "not gpu and not network" packages/pmodel-testing` (계약 테스트 — 전체 명령: 기본 addopts 는 slow(음성 대조·tiny 종단)를 빼므로 -m 을 명시), `scripts/measure_loc.py` (spine ≤ 6,000줄·도구 중앙값 2배·의존 ≤ 10), `pytest packages/pmodel-testing/tests/test_domain_vocab.py -q` 통과(도메인 어휘 0 — 목록은 `pmodel_testing/static.py` 한 곳에서만 관리, D2-0062 ①)건.
5. 걸린 시간을 적는다. smoke 합 > 10분이면 보고.
6. **파일럿 단계**(철학 원칙 10, D2-0093 — 실제 원천에 돌릴 도구가 있을 때): 그 도구를 실제 원천 1개에 `--sample`(파일럿 표준 모드, 설계 §2.3 규칙 9)로 끝까지 돌려(표본 옵션이 아직 없는 도구는 가장 작은 실제 원천 1개 전체 실행으로 대신) postcheck 통과·외삽 소요/메모리 기록을 확인한다 — 이것이 통과하기 전에는 전체 실행을 완료 판정 후보로 올리지 않는다.

## 보고
한 줄 표: 소켓 차단 통과 / 재현성(동일·상이 목록) / 재개 적중 / 계약 테스트 / 상한 / 어휘 0 / 시간. 실패는 파일·도구 이름까지.
