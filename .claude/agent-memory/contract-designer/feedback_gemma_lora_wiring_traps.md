---
name: feedback-gemma-lora-wiring-traps
description: 새 모델 계열(Gemma-4)을 기존 학습 배선에 얹을 때 레시피 밖에서 걸리는 다섯 — 기반·지시 토크나이저 줄·BOS 다름, 지시 판 BOS 없음, sft 틀 표, 병합 규칙 한 줄, 점검 전 seq_start_bos 필요
metadata:
  type: feedback
---
2026-11-27 Gemma-4-12B LoRA 탐색 배선(D2-0710 ①)에서 코드·산출을 읽어 찾은 것. 조율자는 「it·base 공용 섞기」라 적었으나 틀렸다.

1. **같은 계열 기반·지시라도 tokenizer_line·BOS 접두가 다를 수 있다**: Gemma 기반 후처리기는 `<bos>` 를 붙이고(prefix [2]) 지시 판은 안 붙임([] — 채팅 틀만). cpt 는 `edges.tokenizer_line`·`edges.bos_prefix` 로 섞기 ↔ init 을 대조 → **출발 모델마다 그 토크나이저로 섞기를 따로**. 확인: 두 `checkpoint.json` 의 `tokenizer_line`·`bos` 와 blend.json `bos_prefix_ids`.
2. **지시 판 BOS 없음 = 무너진 순전파**: 반입 `roundtrip.nll_ratio`(÷ ln V) 지시 1.51 대 기반 0.16 — 1 이상이면 균등보다 나쁨. 사전학습 점검 ①(첫 걸음 손실 = init 의 같은 글 손실)은 같은 무너진 값끼리라 못 잡음. 봉인 ckpt 예외라 사람 결정(Q2-241) — 그동안 run 은 **enabled_by 스위치(false)** 로 살려 두면 레시피 시험이 꼴을 지킴(주석보다 나음).
3. **sft 채팅 틀 표 `TPL_MARKS_V1` 는 Qwen3 틀 하나뿐** — 새 계열 지시학습 전부 `template.marked_known`. 틀 sha = 반입 `tokenizer/chat_template.jinja` 의 sha256.
4. **sft ㉳(병합 규칙 같음)는 한 줄 차이도 막음**: `pmodel_sft.checks.tokenizer_rule_problems(기반 tok 폴더, 지시 tok 폴더)` 를 직접 불러 확인(인자는 폴더) — Gemma 는 기반에만 merge 한 줄. `vocab_inclusion` 은 통과.
5. **cpt `params.values_present` 의 seq_start_bos 는 명령을 가리지 않음** — 접두 있는 자료면 preflight 도 null 거부 → 점검 ⑧ 전에 잠정 값 필요. Qwen 공용 키에 값을 적으면 Qwen run 열쇠가 바뀌므로(기본값이면 열쇠 밖) 새 계열 전용 키로.

부수: 445ddb5 가 blend 단계를 run 둘로 만든 뒤 `test_recipe_tbw_wiring` 의 `one_run`(run 하나 가정)이 깨져 있었음 — 섞기 단계에 run 을 더하면 `rw_mix`·`cpt_choice`·`tbw` 세 시험의 run 수 가정을 함께 고친다. Gemma 생성 채점 묶음 다섯 ≈ 3.1시간(A0m 실측), LoRA 12B 어댑터(r 256) ≈ 10.5억(전체 주의 층엔 v_proj 없음).

**How to apply:** 새 모델·새 계열을 학습 배선에 얹기 전에 위 다섯을 산출·도구 함수로 먼저 재고, 막는 것은 코드 회차 표로. 관련 [[feedback-cpt-wiring-version-pin-and-arm-copies]] [[feedback-s5-evw-wiring-traps]] [[feedback-chat-template-multiturn-and-segment-stop]]
