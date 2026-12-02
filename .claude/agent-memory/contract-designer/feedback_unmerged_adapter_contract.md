---
name: feedback-unmerged-adapter-contract
description: 어댑터 비병합 배포(T3) 계약에서 확인한 spine·엔진 제약 — 기존 명령에 산출 역할 추가 불가(새 명령), sft measure 새 이름 금지 vs eval 조건부 허용, vLLM 0.28 Gemma 반입본=Transformers 백엔드·랭크 상한 512·배율은 lora_alpha
metadata:
  type: feedback
---
2026-12-02 T3 계약(sft.md §42.28 · eval.md §42 · types lora_adapter·adapter_check)에서 확인한 것.

1. **기존 명령에 산출 역할을 더하면 끝난 run 이 「끝남」을 잃는다** ㉠: 역할은 명령으로만 정해짐(`spec.roles_for` — optional 은 ingest 어댑터 조건뿐) · 레시피 outputs 키 = 역할 집합(`config.check_run_outputs`) · 끝남 판정은 레시피 outputs 의 모든 역할을 status.json 에서 찾음(`runner._outputs`). → 「실패해도 어댑터는 남게」 같은 요구는 **새 명령**(train-adapter)으로. run 결과에 따라 역할 집합이 갈리는 꼴도 불가.
2. **measure 새 이름**: sft 는 선언된 measure 를 모든 산출이 다 실어야 함(`artifact.measures_present` — 새 이름 = 기존 명령 바이트 변화) → 기존 measure 의 `rule` 칸 값으로 구별. eval 은 조건부 이름 허용(`eval.subscores` 처럼 입력 있을 때만).
3. **sft 학습 파라미터는 생성 표에서 required = true** — 학습 없는 새 명령(export)은 명령별 필수로 바꿔야 함(열쇠 무관).
4. vLLM 0.28: `max_lora_rank` 허용 {1,8,…,256,320,512}(config/lora.py) · 우리 Gemma 반입본(`Gemma4UnifiedForCausalLM`)은 등록부에 없어 **Transformers 백엔드**로 뜸(채점 로그) — SupportsLoRA 선언뿐 실측 없음 · 배율 = adapter_config 의 lora_alpha ÷ r 를 lora_b 에 곱함 → α 는 설정 사본으로 · LoRA 커널 배치 불변은 부분(block_k 가 batch<128 에서 갈림) · 모르는 모듈은 거부하나 이름 대응 어긋난 층은 조용히 빠질 수 있음 → 적재 모듈 수 확인. peft 는 어느 이미지에도 없음.
5. eval 결과의 `model` 역할·`model_content_id` 를 하류(sft segment·판정 스크립트)가 체크포인트 id 와 견줌 → 기반+어댑터를 `model` 로 넣으면 기준점 점수로 오인 — 새 역할(model_base) + model_content_id = 어댑터 id.
6. 병합본 대 비병합 동일성은 「간격 넓은 문항의 우도 일치」로만 판정(반올림 뒤집힘 허용) + α 0.5 음성 대조로 검출력 증명.

**How to apply:** 학습·평가 도구에 산출·입력 꼴을 더하는 계약이면 1·2·3 을 먼저, vLLM 경로를 바꾸면 4 를 실측 항목으로. 관련 [[feedback-it-variants-graft-tolerance]] [[feedback-selective-field-for-single-run-staleness]] [[v2-tool-contract-bump-mechanics]]
