---
name: feedback-mix-respgen-wiring-hidden-blockers
description: 학습 자료 단계(respgen·mix sft/blend) 배선 때 status 「막힘」 뒤에 숨은 실행 시 막힘 — 도구 pydantic 이 config 통째를 거부, 사람 값 null, 재료 원천 없음, 필수 차단 목록 생산자 없음; cf1 옛 키 검사와 mix 보기
metadata:
  type: feedback
---
2026-11-22 배선 회차 R2·MX-w(respgen.md §17 · qwen3-4b-current-server.md §9)에서 배운 것.

1. **배선한 run 파라미터를 도구 pydantic 으로 직접 검증**: status·plan 은 첫 미해결 참조에서 멈춰 파라미터 꼴을 안 본다. `cfg_get` 값 + 가짜 참조(`path` 는 `<output>/…` 꼴이어야 함)로 지어 `RespgenParams`·`SftParams`·`BlendParams` 에 넣으니 respgen `models ← base_model.models` 가 생성 끝점 항목 칸(chat_template_kwargs·request_fields·thinking.reasoning_channel)에서 extra 금지로 깨짐 — 도구 시험은 작은 등록부 재료라 못 잡음. 도구 결함은 레시피 시험에 `xfail(strict=True)` 로 고정(고쳐지면 뜻밖의 통과로 알림).
2. **mix sft 실행 전 막힘 셋은 plan 에 안 보임**: `sft.mix.domain_sources` null → param_value_missing · 일반/안전 원천 지시학습 변환이 없음(안전 0 이면 ⌊N×0.03⌉=0 인 N≤16 이 최대) · `blocklist_add` 필수인데 생산자(pbench final_gen 의 입력·eval trainblock)가 없음. 재료·사람 값·필수 입력 생산자를 계약 원문에서 하나씩 대조해 Q2 로 올림(Q2-234~236).
3. **총 건수 null 은 설계된 보고 길**: `mix.sft_total_records` null = 최대·재료 표 보고 후 멈춤(D2-0522). 표본(--limit)은 총 건수를 줄이지 않아 큰 값이면 표본이 몫 미달로 실패 → 조율자가 「표본용 초기값」을 지시해도 공유 config 값은 두고 config.local.yaml 안내 + 지시와 다르게 한 까닭을 보고.
4. **cf1 「옛 키 읽음」 검사 ↔ mix 보기 파라미터**: mix sft/blend 는 `cfg_cpt ← cpt` 등 보기 여덟이 필수(없으면 param_invalid). 검사가 「지운 키의 부모 덩이 읽기」를 실패로 셌음 → 아직 설정에 남은 옛 키만 세게 좁힘(test-engineer 검토 요청).
5. **산출 이름에 모델 표지**(`-qwen3-4b`): 서버 이전 뒤 다른 크기 판이 같은 이름이면 @approved 가 옮겨 가 하류가 저절로 바뀜([[feedback-same-name-alias-is-wiring]]).
6. 재작성 대상 꼴이 없는 원천(민사)은 respgen 을 거치지 않고 원 산출을 혼합에 바로 — 레시피 시험이 「원천마다 혼합까지 길 하나」를 대상 표·trainset.tasks 로 계산해 확인.

**How to apply:** 학습 자료·학습 단계 배선(CP-w·S5 포함) 마무리 때 ① 파라미터 pydantic 검증 스크립트 ② 계약의 precheck 목록에서 「값 null 이면 멈춤」·「필수 역할」을 실제 config·output 과 대조 ③ cf1 세 집합 + 옛 키 검사. 관련 [[feedback-wiring-new-run-pitfalls]] [[feedback-config-value-frozen-by-split-test]] [[feedback-mix-line-split-and-rewrite-inputs]]
