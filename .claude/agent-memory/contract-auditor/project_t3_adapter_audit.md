---
name: project-t3-adapter-audit
description: 2026-12-03 T3 어댑터 비병합 구현 두 가지(T3-E eval·T3-S sft) 병합 전 감사 TA1~TA21 — TA1 adaptercheck 가 spine 으로 못 뜸(train-hf 이미지)
metadata:
  type: project
---

2026-12-03 감사(가지 worktree-agent-a19056ec9e1f40a55 = T3-E, worktree-agent-af9b80a5d3ebaceba = T3-S, 기준 674afb8). 다음 번호 TA22.

- TA1 높음·구현: adaptercheck 는 engine 칸을 거부 → spine image_for 기본 hf → pmodel/train-hf(vllm 없음) → engine_missing. ㉠ 재현.
- TA2 높음·레시피/계약: 레시피 주석 outputs `adapter_check:` → 구현 역할 `adapter_eq`(load_bundle KeyError ㉠). eval.md §42.5·§42.6 도 adapter_check.
- TA3 높음·레시피: ev_adapter_check_gemma 의 thinking·position → adaptercheck.params_consistent param_invalid ㉠.
- TA4 중간·계약+tool.toml: sft [[produces]] adapter parents records 필수인데 export-adapter 는 records 없음(parents_for ValueError ㉠, spine 실행은 안 씀).
- TA5 중간·계약: config 의미 대조(장부 D2-0925)가 eval.md §42.2·types lora_adapter 주석에 없음 + T3-E 가 7곳에서 D2-0924 로 잘못 인용.
- TA6 중간·계약+시험: §42.4 「같은 바이트」에 derivation_key 제외 문안 · 시험자 시험 셋(둘은 키 빼기, 하나는 fixture 기반에 대상 층).
- TA7 중간·병합 누락: types.toml(adapter_check record model_type·vllm_note, 「구현 전·주석 초안」 낡음, eval_results bundle adapter 주석) 어느 가지도 안 고침.
- TA8 절차: master 미커밋 tool-builder/MEMORY.md + 두 가지 모두 같은 파일 수정 → 충돌.
- TA9~TA21 낮음: one_model input_invalid(계약) · hf fp32(계약) · 직렬화 환경변수(그대로+기록) · 실패 산출 보존(그대로) · (가-음)>0(계약) · 가짜 엔진 판(그대로) · rights.store_allowed(구현 추가 권장) · (가′) 장부 「경고만」 문구 · sft 측정값 뜻풀이 adapter-rt-1 없음 · lora_adapter 검사 두 사본 동기 시험 없음 · pins 대조 hf 경로 · 실측 스크립트 미보존 등 · adaptercheck GPU 전체 경로 미실행.

[compat] 은 선언상 통과(eval evaluate·probe 등, sft preflight·train·train-keep — 끝난 train-keep 없음). 합친 상태 계약 시험 283 통과 ㉠.
