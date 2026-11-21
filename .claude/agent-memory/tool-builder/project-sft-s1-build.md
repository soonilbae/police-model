---
name: project-sft-s1-build
description: sft 구현 회차 S1(2026-11-21): Qwen3 기반·지시 짝 어휘가 추가 토큰 4개 다름(계약 §4.1 어긋남)·손실 비교 점검은 무작위 작은 모델에서 경계 누수를 못 잡음·jinja 표시는 제어문 경계 못 넘음·공용 엔진 pmodel-train 사본 법
metadata:
  type: project
---

sft S1(새 도구 + 공용 엔진 packages/pmodel-train tr-1 첫 사본).

**알아낸 것:**
- Qwen3 4B·8B·14B 기반 판 tokenizer.json 에는 지시 판의 추가 토큰 넷(`<tool_response>` 151665 … `</think>` 151668)이 없음(vocab_size 는 둘 다 151936). 계약 「짝은 어휘 동일」을 글자 그대로 구현하면 실제 기반 출발이 전부 chat_source_mismatch → 계약 질문으로 올림, 시험 fixture 는 기반 tokenizer.json 을 지시 판 바이트로 맞춘 합성본.
- 패킹 경계 점검을 「이어 붙인 손실 = 기록별 합(상대 2e-3)」만으로 두면 위치 번호를 안 다시 센 누수 사본도 통과(무작위 작은 모델 로짓이 평평 — cpt C4 와 같은 현상). 은닉 상태 변화 비율(켬 ≤ 1e-3 × 끔) 점검을 함께 둬야 잡힘(정상 0.0 대 누수 0.164).
- `{% generation %}` 표시는 jinja 제어문 경계를 넘지 못함 → Qwen3 틀은 assistant 가지에서 머리만 내고 응답을 gen_content 로 옮겨 한 표시 구간에. 첫 가지 lstrip('\n') 유지. 이중 대조 ① 이 글 불변을 기록마다 확인.
- 검사 순서 ①→접두→② 라 표시 시작을 옮긴 사본은 template_not_prefix, 끝을 옮긴 사본은 mask_mismatch.
- 공용 엔진 사본: pmodel_gen.devtools PACKAGES 에 "train"(접두 tr) 한 줄 → `vendor release --package train`·`vendor sync --tool sft --package train --verify`. 커밋 전 정본을 고치면 RELEASES.json 을 `{}` 로 비우고 다시 release. ruff format 은 파일 지정(정본 먼저 포맷 → release → sync).
- 오프라인 `uv lock --offline` 이 새 member 둘(pmodel-sft·pmodel-train) 추가만으로 통과.
- 하네스: 여러 명령을 &&·heredoc 으로 묶으면 「worktree 밖」 거부가 잦음 → Write 로 tmp 스크립트 + `python3 -I <경로>`.

**How to apply:** S2(preflight)·S3(LoRA — pmodel-train 에 LoRA 모듈)·S4(train-part — 역할 이름 `state` 는 spine 예약 키라 못 씀, cpt C4 교훈)에서 같은 fixture(sft_fx·cpu_cli_driver)·시험 실행기를 쓴다. [[project-cpt-c4-preflight]] [[project-cpt-c2-engine]]
