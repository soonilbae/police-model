---
name: feedback-mix-line-split-and-rewrite-inputs
description: mix 에 갈래별 다른 사람 값(S·S_C)을 넣을 때는 새 명령, 재작성(파생 렌더) 산출을 받을 때 생산자 기록 검사는 부모로 거슬러 감, 경찰 몫 재료는 승인 산출에서 직접 셈(2026-11-22 MX-rw)
metadata:
  type: feedback
---
2026-11-22 mix 판 9 문안(MX-rw — D2-0608 반영)에서 배운 것.

1. **같은 명령에 갈래별 다른 값을 넘길 수 없다**: 설정 읽기 장치가 「read 잎 값 ≠ 받은 파라미터」를 `config_value_mismatch` 로 막고 레시피엔 리터럴이 없다. 갈래 덮어쓰기(`experiments.arm_params`)는 대리 실험용이라 사람 값을 experiments 아래로 옮기게 됨 → **새 명령**(`sft-instruct-start`)이 정당한 자리(처분 read 목록에 `<새 명령>:<같은 파라미터>`).
2. **비율 하한이 커진 갈래는 작은 갈래의 부분집합이 될 수 없다**(S_C 0.80 ⊄ S 0.60) — 같은 입력에서 따로 혼합.
3. **파생 렌더 산출(respgen)은 생산자 기록이 없다**: manifest 부모에 registry 없음·resolved_config 에 share_tags_known 없음 → mix 의 `inputs.registry_same`·`producer_config_same` 은 그 부모(trainset) 산출로 한 단계 거슬러 읽게 계약해야 함(안 그러면 거부되거나 검사가 조용히 건너뜀).
4. **원 산출 + 파생 산출 동시 입력**은 v1 사고(D-0592 — 같은 질문 두 번·틀린 쌍). 유형별 건너뛰기 말고 부모 관계로 시작 거부 + 「재작성 안 된 대상 꼴」 거부로 구조 차단.
5. **경찰 몫 공급은 승인 산출에서 직접 셈**: share_tags 기준 경찰 기록 ≈ 9.04만(trainset 8.21만 + sftgen 대량 0.83만), `law-sft`(조문 과제 18만)에는 경찰 표지 없음. 전체 기준 0.60 이면 반복 2 로도 총량 약 30만이 위 끝 — 총량 결정 때 꼭 보일 것.
6. `tools/mix/tests/test_mix_v8.py::test_is_a_copy_matches_types_toml` 는 respgen R1 이 types.toml 에 `sft_rewritten_jsonl` 을 넣은 뒤로 HEAD 에서 이미 실패(mix 사본 미갱신) — 내 변경 탓으로 오인하지 말 것.

**How to apply:** 혼합·학습 갈래 계약에서 갈래별 값이 갈리면 1·2 를 먼저, 파생 산출을 소비자에 이을 땐 소비자의 「생산자 manifest 를 읽는 검사」 목록을 grep 해 3 을 적용. 관련 [[feedback-ratio-phrase-vs-key-denominator]] [[feedback-recipe-literal-params-each-model-split]] [[feedback-shared-type-claims-vs-tool-validators]]
