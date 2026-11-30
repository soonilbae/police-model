---
name: feedback-prep-param-before-answer
description: 사람 답 전에 도구 파라미터 계약을 준비할 때 — 「기본값이면 열쇠 불변」을 세 겹(도구 기본·레시피 미배선·config 잎 미독)으로 보이고, 도는 run 이 읽는 사본 값은 바꾸지 않는다
metadata:
  type: feedback
---
2026-11-29 TP-contract(cpt `kernel_determinism`·배치 4×16 준비)에서 굳힌 방식.

1. 「병합해도 열쇠 불변」은 도구 쪽 기본값 생략(ADDED_PARAMS_OMIT_IF_DEFAULT)만으로는 안 된다 — spine run_key 는 레시피가 실은 값을 보므로 **기본값을 명시해 실어도 열쇠가 바뀐다**. 그래서 배선은 사람 답 뒤 그 갈래에만, 지금은 config 잎만(읽는 run 없음 · 덩이 통째 읽기 없음 grep).
2. `cpt.training` 같은 접두가 cf1 NEW_KEYS 에 이미 있으면 그 아래 새 잎·값 변경은 선언 갱신 없이 통과(㉠ 3 passed).
3. 설계 범위 값(배치)이라도 **지금 도는 run 이 읽는 사본**(lr_probe_schedule)이면 값 변경을 미루고, 열쇠를 어차피 바꿀 배선과 한 커밋으로 묶어 점검 재실행을 한 번으로.
4. 「사람 결정 값 = X」 시험(grad_accum == 64)은 뜻(걸음당 시퀀스 수 = mb × ga)으로 바꾸고, 사본을 임시로 4×16·4×64 로 바꿔 양성·음성 대조 후 원복.
5. 「is_causal + 창 길이 전달」 같은 지시는 SDPA 에 창 인자가 없어 그대로는 불가 — 문서 마스크까지 담으려면 flex_attention 또는 flash-attn varlen+window.

**How to apply:** 사람 질문이 열린 손잡이를 미리 계약할 때. 관련 [[feedback_config_leaf_move_and_group_switch]] [[feedback_throughput_triage_determinism_first]]
