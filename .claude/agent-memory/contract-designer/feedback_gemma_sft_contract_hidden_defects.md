---
name: feedback-gemma-sft-contract-hidden-defects
description: Gemma 지시학습 계약(SFT-contract 2026-11-29)에서 감사가 못 본 결함 셋과 배선 기법 — 생성 머리 빈 생각 칸, 반입에 generation_config 없음, 패킹 차단은 use_cache=False 에 달림, mix 설정 읽기 대조, 미구현 파라미터 배선 시험
metadata:
  type: feedback
---
감사가 「멈추는 결함 셋」을 넘겼어도 첫 결함(틀 표)이 뒤 검사를 가려 더 있다. 실제 틀·산출로 렌더해 볼 것.

1. **Gemma-4 틀은 생각 끔 생성 머리에만 `<|channel>thought\n<channel|>` 을 붙이고 학습 렌더(대화 전체)엔 안 붙임** → sft §4.2 `template.prefix_consistent` 가 전 기록 실패. 처분: 틀 표 줄에 `gen_head_extra` 칸 · R′ = R[:p]+extra+R[p:](이중 대조는 R 위, 접두 검사는 R′ 위). 표시 사본에 넣으면 ①(표시가 글을 안 바꿈)이 깨짐.
2. **ckpt 반입은 `model/generation_config.json` 을 옮기지 않음**(Qwen 포함 반입 11 벌 전부) → sft `template.turn_end_eos`·`_copy_template_source` 가 모든 실제 틀 출처에서 멈춤. 처분: 없으면 init eos + 턴 끝으로 파생.
3. **패킹 기록 경계 차단은 `use_cache=False`·attention_mask 없음일 때만** — 작은 무작위 gemma4_unified_text(창·전역)·Qwen3 모두 캐시 기본값이면 0.5~0.9 샘, 끄면 1e-6. 공용 lossfn 은 끔. 실측 스크립트: AutoConfig.for_model(**반입 config 줄인 것) + position_ids 재시작.
4. **mix 는 읽는 설정 잎 값 = 받은 파라미터를 대조**(configreads `read`) → 첫 실험 전용 새 키로 돌리면 도구가 거부. 잠정 값은 같은 키에서 바꾸고 「옛 값·복귀」 주석 + 레시피 시험에 원/잠정 세 값 묶음 검사.
5. mix `capacity` 는 반복 상한(2)까지의 최대 — 결정 문구 「반복 없이 최대」와 다름. 보고 두 수로 고치는 계약 + 그 전엔 config.local 로 반복 1.
6. 도구가 아직 모르는 파라미터를 지금 배선하라면: 레시피 시험에 `SFT_PENDING_IMPL` 로 그 칸만 빼고 pydantic 검증 + `xfail(strict=True)` 「구현됨」 시험(구현되면 뜻밖의 통과로 알림).

**How to apply:** 새 모델 계열 학습 계약 전 ① 틀을 실제로 렌더해 학습 렌더/생성 프롬프트 접두 관계 ② 반입 산출 폴더에 도구가 읽는 파일이 다 있나 ③ 작은 무작위 모델로 경계 차단 실측. 관련 [[feedback-gemma-lora-wiring-traps]] [[feedback-chain-readiness-audit-method]] [[feedback-mix-respgen-wiring-hidden-blockers]]
