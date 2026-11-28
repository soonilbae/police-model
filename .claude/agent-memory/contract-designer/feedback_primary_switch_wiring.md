---
name: feedback-primary-switch-wiring
description: 주 모델(base_model.primary)을 바꾸는 배선 때 — primary 를 읽는 run 은 거의 없고(사슬은 이름 배선), each_model 목록 키를 바꿔도 끝난 run 이 남으며, 목록에서 이름을 빼면 끝난 run 이 사라지고, 후보 목록에 넣으면 반입 run 이 낡는다
metadata:
  type: feedback
---
2026-11-28 회차 GP-w(주 모델 Qwen3-4B → Gemma-4-12B, D2-0716 ①)에서 재서 확인한 것.

1. **primary 를 읽는 레시피 run 은 forgetting_probe base 하나뿐**(each_model) — 학습·평가 사슬은 모두 모델 이름으로 박힘(each_model 은 단계당 모델당 배선 하나라 사슬을 펼칠 수 없음). 그대로 두면 새 주 모델 망각 문항이 기존 `forgetting_probe_gemma` 와 같은 것으로 두 번 생김 → 목록을 `base_model.replication`(옛 주 모델)으로 바꿔 옛 run 을 지킴.
2. **펼친 run 의 열쇠 = 등록부 항목 + name·use**(eachmodel.model_param) — 목록 키 이름은 열쇠 밖이라 목록을 바꿔도 같은 이름·같은 use 면 끝난 run 상태 그대로 ㉠(status 전후). 반대로 **목록에서 이름을 빼면 그 run 이 레시피에서 사라짐**(measure_only 에서 gemma-4-12b-it 를 빼 보니 a0m 단계에 다른 run 만 남음) — 「뜻만 바꾸고 값은 둔다」.
3. **후보(candidates)에 이미 기준점으로 반입된 이름을 넣으면** 같은 단계의 두 목록이 run 하나로 합쳐지며 use 가 candidate 로 바뀜 → fetch·import run 낡음, 그리고 후보 용도는 등록부 `tokenizer.doc_sep_token` 필수(ckpt declared_for_use). 실행 순서에 「반입 다시 → 그 토크나이저를 받는 섞기」를 적을 것.
4. Qwen 사슬을 primary 로 가정한 레시피 시험 셋(cpt_wiring·rw_mix·sft_evw)이 primary 변경으로 깨짐 → `replication[0]`(옛 primary) 도우미로 바꿈. respgen.md §18 ③ 「짝 표 기반 = 주 모델」 같은 계약 문구는 영향 문서로 보고.
5. 학습 단계는 Qwen 단계에 run 을 더하지 말고 새 단계로(미승인 입력 하나가 단계 전체 계획을 막아 옛 run 상태가 가려짐) — 섞기처럼 입력이 모두 승인된 단계만 run 을 더함.
6. **status 전후 대조는 HEAD 사본 뿌리 + 병렬**: 단계 하나 3초~수 분, 258 단계 순차는 1시간 넘음. `git archive HEAD recipes tools packages` + config.local + pmodel.toml(경로·이미지 절대, env_file 없는 경로) 사본에서 `uv run --offline --project /home/police-model pmodel status --json --stage X` 를 일꾼 8로. 사본은 주 저장소와 같은 답(확인함). 스냅숏 사이 남의 커밋(README 등)도 git log 로 봄.

7. **LoRA × 여러 장(FSDP2)은 코드가 이미 됨**(cpt fsdp.py·sft engine.py 가 분할 전에 어댑터를 닮 · CPU 시험 있음) — 「LoRA = 한 장」은 2장 서버 때 조율자 선택일 뿐(cpt.md §15.31 (라)). 장 수를 바꾸면 거울 시험의 허용 차이 칸(num_gpus)을 함께. 단 sft.md §18 은 작은 걸음이면 장을 나눠 run 여럿을 권함.
8. 회차 중 목표가 바뀌면(D2-0724·0725 가 두 시간 사이 셋) 생성기 스크립트(HEAD 사본 → 다시 지음)로 짜 두면 고친 뒤 사본·주 저장소에 같은 결과를 바로 다시 낼 수 있었음. 다른 팀 커밋 뒤 `uv run --offline` 이 작업공간 재설치(hatchling 없음)로 실패 → `--no-sync`.

**How to apply:** 주 모델·후보·짝을 바꾸는 지시를 받으면 1~3 을 먼저 재고, 「읽는 쪽」 표에 run 없음을 적는다. 관련 [[feedback-registry-entry-is-run-param]] [[feedback-gemma-lora-wiring-traps]] [[feedback-status-diff-concurrent-commit]] [[feedback-worktree-status-diff-and-venv]]
