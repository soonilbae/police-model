---
name: feedback-chain-readiness-audit-method
description: 학습 사슬 준비 감사(읽기만)에서 쓴 방법 — status 는 첫 막힘만 보이므로 레시피 art:// 참조를 _aliases.json 로 전수 해소, 기록 수는 zstd 로, 그리고 Gemma 에서 반드시 멈추는 sft 결함 셋
metadata:
  type: feedback
---

2026-11-29 SFT-audit(D2-0821)에서 확인한 것.

1. `pmodel status --stage` 는 **첫 미해결 참조 하나만** 보인다(sft_main 은 precedent-exam 만 보였지만 실제로는 다섯). 레시피 YAML 의 `stages.<s>.runs[].consumes` 를 훑어 `output/<tool>/<name>/_aliases.json`(`aliases[].alias/content_id/revoked`)·`_versions.jsonl` 로 직접 해소하는 짧은 스크립트가 빠르다(단계당 status 25초 대신 전체 1초). 레코드는 `records/*.jsonl.zst` 라 `zstd -dc | wc -l`.
2. 「도구 구현됨」과 「돈 적 있음」을 가른다 — `output/<tool>` 이 없으면 GPU 시험 대기 절(§26.4 등)이 전부 미검증.
3. sft 가 Gemma 에서 멈추는 자리 셋(코드로 확인): 틀 표 `rules/tpl_marks_v1.json` 에 Qwen 줄만 · 기반/지시 tokenizer.json 병합 규칙 한 줄 차(514,668/514,667) · 공용 `packages/pmodel-train` lossfn 융합 목록에 `gemma4_unified_text` 없음(cpt 는 자기 engines 에만 더함 → vendor check 는 0 문제로 나와 못 잡음). sft 에는 `kernel_determinism` 도 없음.
4. 혼합 S 의 일반·안전 몫은 trainset `general`(계약 §21, 미구현)에 달림 — 017 하나로는 일반 상한 0.10 때문에 일반 몫이 0 이 됨.
5. 이 하위 에이전트 환경은 Write 로 보고 파일을 쓰는 것을 막는다 — 지시가 REPORT.md 를 요구해도 보고는 핸드백 글로.

**How to apply:** 사슬 감사·배선 마무리 때 참조 전수 해소부터, 그다음 소비 도구의 precheck 를 실제 config·체크포인트 config.json 과 맞대기. 관련 [[feedback-mix-respgen-wiring-hidden-blockers]] [[feedback-gemma-lora-wiring-traps]]
