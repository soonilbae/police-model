---
name: feedback-method-arms-and-decision-churn
description: 학습 방식(LoRA 등) 비교 갈래를 선언할 때와 반영 중 사람 결정이 연달아 바뀔 때 — 원칙 예외 범위, 산출 공유, 검증기 새 판의 [compat], 결정 번복 대응
metadata:
  type: feedback
---
2026-11-21 D2-0587·0588·0590·0591·0592 반영(LoRA 비교 갈래 · Qwen3 후보)에서 배운 것.

1. **반영 도중 결정이 세 번 바뀜**(3갈래 → 2×2 → 2갈래 → 2×2 원복, 한 시간 안). 설정·시험 선언 편집은 python 치환 한 덩이로 묶어 두면 되돌리기 쉽고, 문서(설계·계약)는 설정이 굳은 뒤 마지막에 손대는 편이 덜 버림. 장부 끝 행을 매번 다시 읽고 번복 행([D2-xxxx 로 철회])을 확인.
2. **원칙 예외는 범위를 이름으로 적는다**: 「전체 매개변수만」(D2-0127) 같은 키 값은 그대로 두고, 예외 run 만 새 키(`cpt.lora_arm`·`sft.lora_arm`)를 읽게. 옵티마이저 절감 금지(D2-0167)는 LoRA 와 별개라 그대로 지킨다고 명시. 배포 후보 쪽이 예외에 들어오면(C 의 LoRA SFT) 「본 학습은 전체」 문장을 고쳐야 함.
3. **2×2 갈래는 사전학습 산출을 공유**(전체 CPT 하나를 두 SFT 갈래가) — 비용 셈은 CPT 벌 수와 SFT 벌 수를 따로. 바닥 탐침·학습 곡선 자리가 옛 갈래(B1 첫 시드)에 묶여 있으면 새 기준 갈래로 옮겨 적음.
4. **검증기·도구 소스를 더할 때**: spine 은 source_digest 를 run_key 에 넣지만 `[compat]` 선언이면 「끝남(호환)」 유지(runner `_COMPAT_SKIP`) — 새 이름 검증기(set-f1-2)를 새 모듈로 더하고 기존 파일 sha 를 건드리지 않게 계약에 적는다.
5. 새 갈래 키(experiments.arms.*·arm_changes.*·새 덩이)는 cf1 NEW_KEYS 에 잎/덩이로 선언(덩이로 선언된 `experiments.selection`·`sft.instruct_start` 아래 잎은 선언 불필요).

**How to apply:** 방식 비교·갈래 추가 결정을 반영할 때, 그리고 코디네이터가 같은 회차 중 결정 갱신을 계속 보낼 때. 관련 [[feedback-config-value-frozen-by-split-test]] [[feedback-registry-entry-is-run-param]] [[feedback-recipe-literal-params-each-model-split]]
