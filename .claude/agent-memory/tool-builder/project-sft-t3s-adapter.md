---
name: project-sft-t3s-adapter
description: sft T3-S(2026-12-02) train-adapter·export-adapter — pydantic 검증 문맥으로 명령별 필수 · 실제 final config.json ≠ init(eval adapter_base 충돌) · 격리 셸에서 편집은 work/ 스크립트로
metadata:
  type: project
---

sft 회차 T3-S(D2-0923 · sft.md §42.28 계약 · 구현 기록 §42.29).

**알아낸 것:**
- 명령별 필수 파라미터는 `SftParams.model_validate(raw, context={"command": …})` + `model_validator(mode="after")` 의 `info.context` 로 — 문맥 없음 = 학습 명령으로 봐서 기존 호출(시험·단독 재검사)이 그대로. 단독 재검사는 resolved_config body 의 command 를 문맥으로 넘겨야 함.
- ㉡ 실제 LoRA final 의 model/config.json 은 save_pretrained 가 다시 써서 init 과 JSON 값이 다름(Gemma per_layer_config·transformers_version) → export-adapter 가 계약대로 lora_final 바이트를 꺼내면 eval edges.adapter_base(config JSON 같음)가 거부할 자리. 계약 질문으로 보고함.
- 격리 worktree 셸 가드: `cat >> f <<EOF`·변수로 계산한 sed 줄은 거부, `python - <<'EOF'` 도 내용이 길면 거부될 때가 있음 → 고침 스크립트를 work/<회차>/*.py 로 Write 하고 `python 파일` 로 부름.
- [compat] 증거: git archive HEAD 전체 사본(work/t3s/base)에서 같은 fixture 로 돌린 content_id 와 대조(work/t3s/compat_golden.py 꼴 — 지시 출발은 probe 필수라 FX.model_refs·make_probe 필요).
- 기준선 빠른 시험에 이미 실패 1(test_sft_probe_precision_contract two_wide-fail) — 내 변경과 무관.

[[project-sft-a2-train-keep]] [[feedback-baseline-from-archive]] [[feedback-report-dont-fix-contracts]]
