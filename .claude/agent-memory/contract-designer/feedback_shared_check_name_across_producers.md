---
name: feedback-shared-check-name-across-producers
description: 두 생산자(cpt·sft)가 같은 뜻 검사를 다른 도구 범위 이름으로 낼 때 타입 사전 이름으로 올리는 법 — 꼴이 다르면 공통 읽기 칸 정의, 이름 옮김은 모든 생산자·types.toml 한 커밋
metadata:
  type: feedback
---
2026-11-22 sft S4c 계약 정리(cpt.lora_merged ↔ sft.lora_merged)에서 확인.

1. **이름 옮김은 한 커밋**: requires 에 넣으면 `test_requires_subset_of_every_producer_postcheck` 가 **모든** 생산자를 보고, 생산자가 먼저 새 이름을 쓰면 `postcheck_coverage` 의 「타입에도 도구 범위에도 없는 이름」이 막는다 → 둘 다 피하려면 types.toml 주석 확정 줄 풀기 + 모든 생산자 postcheck 이름 바꾸기가 같은 커밋(회차 LN). 각 도구 회차 가운데 **나중 회차가 함께** 하도록 회차 표에 적는다.
2. **산출 꼴이 생산자마다 다르면**(training: sft `{kind, scale 밖}` · cpt `{lora.scale, kind 없음, 전체 학습은 칸 없음}`) 꼴을 통일하지 말고(끝난 산출 꼴 변경 = 판 올림) types.toml 주석에 두 꼴 + **하류가 읽어도 되는 공통 칸**을 정의하고, 자리가 갈리는 파생 값(배율)은 「읽지 말고 alpha ÷ r 로 다시 셈」. 타입 검사도 공통 칸만 읽게 정의하고, 파라미터 ↔ 칸 대조는 도구 범위 새 이름(`<tool>.lora_meta`)으로 떼어 둔다.
3. 부모(init)와 대조하는 검사는 checks 가 아니라 requires(eos_preserved 선례) — 생산자 셋 이상(checkpoint_series 포함)에 같은 줄.
4. 이 회차 기준 `test_fx3_later_stages_consumption_requirements_do_not_move_earlier_keys[ckpt|mix]` 는 HEAD 에서도 실패(fixture repo 의 ingest tool.toml 선언 문제) — 내 변경 탓으로 읽지 말 것(HEAD types.toml 로 되돌려 같은 실패 확인).

**How to apply:** 「같은 뜻 같은 이름」 처분 때 1·2·3, 계약 시험 실패를 가를 때 4. 관련 [[feedback-relation-check-on-sealed-parent-type]] [[feedback-shared-type-claims-vs-tool-validators]]
