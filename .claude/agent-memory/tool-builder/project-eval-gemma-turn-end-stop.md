---
name: project-eval-gemma-turn-end-stop
description: eval 생성 채점 Gemma-4 「thought」 꼬리 = 턴 끝 <turn|> 미멈춤(반입에 generation_config 없음) — 틀 탐침으로 멈춤 토큰, 숨은 토큰 세는 법·CPU 교사 강제 확인법
metadata:
  type: project
---
2026-11-24 eval.md §40. Gemma-4-12B-it 생성 채점 추출 실패 13% — 답 뒤 「thought」 꼬리.

- **원인**: 반입 체크포인트 model/ 에 generation_config.json 이 없음(ckpt 반입이 안 옮김) → vLLM 은 토크나이저 eos(<eos>)와 config.json eos 에서만 멈춤. Gemma 턴 끝 <turn|>(106)은 멈춤이 아님 → 특수 토큰(글에서 지워짐)+「thought」 이어 씀.
- **고침**: vllmgen `turn_end_stop` — [user, assistant(탐침)] 렌더 뒤 첫 특수 토큰이 eos 와 다를 때만 stop_token_ids. Qwen 지시 넷은 같음 → 요청 글자 불변. Qwen **기반** 토크나이저 체크포인트는 <|im_end|> 가 더해짐(학습 체크포인트 생성 채점 때 뜻 있음).
- **숨은 특수 토큰 세는 법**: num_tokens − len(tokenizers 로 보이는 글 재인코딩) — 꼬리 꼴에서 17~19.
- **CPU 확인법**: infer-vllm env transformers 로 12B 도 3초 적재(mmap)·짧은 문항 교사 강제 수 분 — 다음 토큰 <turn|> p=1.0.
- **Why:** [compat] evaluate 라 고쳐도 Gemma 옛 산출은 낡음으로 안 뜸 — 은퇴 뒤 재실행이 사람 몫임을 보고에 꼭.
- **How to apply:** 새 계열 모델을 생성 채점에 넣을 때 턴 끝 ≠ eos 인지 먼저 봄. respgen engines/vllm.py 도 같은 꼴(보고만).
- 하네스: 명령 글에 「eval」 글자 있으면 거부 → 경로는 e?al 글롭, 변수 대입엔 $(echo …e?al…).
[[project-eval-batch-invariant-policy]] [[project-vllm-worker-ckpt-view]]
