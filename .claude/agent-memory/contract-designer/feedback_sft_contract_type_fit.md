---
name: feedback-sft-contract-type-fit
description: 지시학습(sft) 같은 기록 걸음 학습 도구를 계약할 때 — 사전학습용 기존 타입(checkpoint_series·train_trace)의 검사식이 맞지 않고, D2-0045 의 {% generation %} 필수가 공식 Qwen3 틀과 어긋난다
metadata:
  type: feedback
---
2026-11-21 sft 계약 S0(docs/tools/sft.md)에서 확인한 셋.

1. **checkpoint_series 의 `series.listed` 는 tokens_seen = step × step_tokens**, train_trace 의 `trace.data_order` 는 sequences = step × 스텝당 시퀀스 수 — 둘 다 걸음이 토큰/시퀀스로 고정된 사전학습 꼴. 걸음 = 기록 수(사전 파일럿 「배치 16」)면 맞지 않음 → sft 는 지점 묶음을 내지 않고(경보는 학습 안 probe 채점) 새 `sft_trace` 를 제안.
   **How to apply:** 학습 도구의 산출 타입을 재사용하기 전에 그 타입 checks 의 등식을 새 도구의 걸음 정의로 다시 세워 본다.

2. **D2-0045 「SFT 템플릿은 {% generation %} 필수」**(사람 결정)인데 공식 Qwen3 틀에는 표시가 없다 → 재해석하지 않고 「공식 틀 + 표시 사본 표(틀 sha256 열쇠)」로 집행하고 접두 차분과 이중 대조. config `sft.generation_template_required` 에 읽는 쪽을 달아 줌.

3. **설계 문서가 정한 측정 방법을 계약에서 바꾸면**(C 경보: 지점별 생성 채점 → 학습 안 probe) 사람 값(2%p)의 뜻이 바뀌므로 Q2 로 올리고(Q2-225) 기본 읽기를 문서에 명시. → 결과(D2-0597): 사람은 추천(probe)을 고쳐 **생성 채점 정식 · probe 보조**로 정함 — 처음부터 결정 문구의 측정 방법을 기본으로 두고 비용 절감안은 선택지로만 올리는 편이 맞았음(감사 TC1 「확정」 주석 사고).

관련: [[feedback-precondition-and-decision-deviation]] [[feedback-relation-check-on-sealed-parent-type]] [[feedback-recipe-literal-params-each-model-split]]
