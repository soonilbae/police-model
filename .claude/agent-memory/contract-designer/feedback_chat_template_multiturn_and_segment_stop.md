---
name: feedback-chat-template-multiturn-and-segment-stop
description: 채팅 틀 손실 가림·지점별 외부 평가 멈춤 기준을 계약할 때 — Qwen3 틀의 「마지막 질문」 분기가 접두 차분을 깨고, 생성 채점 멈춤은 조각 사슬로 짓는다; 막힌 등록부 항목 채우기의 cf1·status 꼴
metadata:
  type: feedback
---
2026-11-21 학습 계약 감사(TC1~17)·D2-0597 반영에서 배운 셋.

1. **다턴 손실 가림을 「턴마다 add_generation_prompt 렌더 길이로 자름」으로 정의하지 말 것.** 고정 판 Qwen3 지시 틀(4B·8B·14B 같은 sha a55ee1b1…)은 마지막 사용자 질문 **뒤** assistant 턴에만 빈 생각 구간을 붙이고 앞 턴엔 안 붙임 → 생성 직전 머리(`<think>\n\n</think>\n\n` 포함)가 앞 턴 렌더의 접두가 아님. 앞 턴까지 자른 기록을 렌더해도 그 턴이 「마지막」이 되어 역시 어긋남. 맞는 자 = **자리표 차분**(그 턴 응답만 사용 영역 밖 표지로 바꾼 기록을 *전체* 렌더해 위치·꼬리 비교, 대조는 문자 구간). 마지막 턴 응답 앞 줄바꿈은 틀이 lstrip.
   **How to apply:** 틀 관련 규칙은 계약에 적기 전 실제 캐시 틀을 렌더해 본다 — jinja2 는 `.venv`(= data-cpu 이미지)에 없음. 새 서버(2026-11-28~)에는 `/usr/bin/python3` 가 없고 `envs/train-hf/bin/python -I`(jinja2 3.1.6·transformers 5.19 — `apply_chat_template` 로 대조 가능)나 `python3`(anaconda)에 있음(ImmutableSandboxedEnvironment, trim_blocks·lstrip_blocks). 스크립트는 work/ 에.

2. **「지점마다 외부 도구(eval)가 재고 넘으면 멈춤」 = 조각 사슬**: 새 명령(`train-part` — 산출 지점 가중치 + 재개 상태 타입) → eval → 다음 조각이 이음 입력 넷(state·지점 모델·지점 결과·출발 결과)을 받아 **시작 전 검사에서 판정**(경보면 시작 안 함 — D2-0048 안전). 조각 끝은 입력으로 유도(레시피 리터럴 없음), 일정은 전체 T 하나라 끊어도 같은 학습. spine 선택 산출은 `when={입력}` 뿐이라 산출이 다르면 명령을 나눔. 지점 결과가 「그 조각의 지점」인지는 지점 모델을 제어 입력으로 받고 조각이 쓴 `segment_key` 를 양쪽에 실어 대조(spine 의 형제 content_id 에 기대지 않음).
   **How to apply:** 학습 안 대리 측정(probe)으로 바꾸고 싶어도 사람이 측정 방법을 정했으면 대리는 「보고만」으로. 판정 문턱·결과는 logs, measure 엔 입력에서 정해지는 측정값만(D2-0595 교훈 — cache_ignore 설정이 measures 를 바꾸지 않게), 지점 목록처럼 산출을 정하는 값은 정체 안.

3. **「모델 미정」 막힘 등록부 항목 채우기**: status 전후 run 상태는 그대로(blocked → blocked, 이유만 「receipt 승인 없음」으로) · cf1 은 새 잎(arch·chat_template·thinking·released·license·tokenizer)을 NEW_KEYS 에 항목마다, repo·revision 은 CHANGED_VALUES 에 · 덩이로 선언된 항목(qwen3-14b-base 처럼 기준 뒤 새 항목)은 선언 불필요.

관련: [[feedback-registry-entry-is-run-param]] [[feedback-sft-contract-type-fit]] [[feedback-config-value-frozen-by-split-test]] [[feedback-precondition-and-decision-deviation]]
