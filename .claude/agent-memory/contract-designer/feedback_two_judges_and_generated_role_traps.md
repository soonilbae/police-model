---
name: feedback-two-judges-and-generated-role-traps
description: 「판정 모델 둘」·생성 산출을 혼합에 넣는 계약 함정 — 끝점 둘·판정 상한 1, mix 역할은 타입 is_a 로 갈림, 문서 단위 계보 공백, types 어휘 오라클이 verdict 를 잡음
metadata:
  type: feedback
---
생성 도구 계약(2026-11-26 examgen, D2-0700)에서 확인한 사실:

- **판정 모델 둘**: spine 은 run 에 끝점 둘(PMODEL_ENDPOINT·PMODEL_PAIRED_ENDPOINT)만 넘기고 엔진 `ROLE_LIMITS.judge = 1`, solver 는 끝점 목록(Q-E8) 미구현이라 judge 로 떨어짐. solar 끝점은 서빙 안 됨(pmodel.toml 주석). → 둘째 판정은 **생성 역할의 둘째 단계**(새 요청·눈 가림, C1 검사로 판정)로만 가능. 그 단계 고쳐 쓰기 막기 = c1 피드백 플러그인이 None(casegen 선례). 단계별 샘플링(temperature 0)은 엔진 공백 — `gen_sampling` 이 단계 이름을 모름(packflow 473행).
- **mix 역할은 타입으로 갈림**: human = sft_jsonl 하위, generated = synthetic_sft_jsonl 하위(sftmix TYPES·type_is_a). 생성분 상한(generated_share_max)은 generated 역할만 셈 → 모델이 쓴 글이 든 기록을 sft_jsonl 하위로 내면 상한을 우회함. 응답 꼴 검사(response_form_unmet)는 human 역할만.
- **mix gen.unit_lineage 는 조각(source_chunks) sha 만** 대조(lineage_index) → 문서·문장 단위 생성기(casegen·examgen)는 mix 고침 필요(MX·EG4 공백).
- types.toml 분야 어휘 오라클 `_types_toml_hits` 가 칸 이름 `verdict` 를 잡음(판결 뜻) → `outcome` 으로. 초안 블록은 `packages/pmodel-testing/src/pmodel_testing/static.py` 함수로 직접 돌려 볼 수 있음.

**Why:** 결정 문구(「판정 모델 둘」「같은 타입으로 섞기」)를 글자대로 옮기면 엔진 상한·생성분 상한과 부딪힘.
**How to apply:** 생성 몫 계약 때 위 넷을 먼저 grep 하고, 해석이 필요한 곳은 조율자 확인 표로. 관련: [[feedback-shared-type-claims-vs-tool-validators]] [[feedback-remote-endpoint-gen-contract]]
