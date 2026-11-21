---
name: project-cpt-clora
description: cpt C-lora(LoRA 사전학습 — pmodel-train tr-3 lora 모듈): 한 장 bf16 은 동결 기반 bf16 이라 autocast 밖 순전파가 자료형 충돌·DCP ignore_frozen 은 불러올 때 strict 꺼야·RELEASES 판은 커밋 전이면 지우고 다시 기록·status 그림자 루트
metadata:
  type: project
---

cpt 구현 회차 C-lora(2026-11-21, docs/tools/cpt.md §15.26 — 계약 §15.24, D2-0597 TC5).

**알아낸 것:**
- 어댑터는 대상 nn.Linear 의 자식 `lora_A`·`lora_B`(가중치 하나짜리 모듈 — nn.Linear 생성자는 전역 난수를 씀) + forward hook. 자식 이름이 PEFT 열쇠와 같고 FSDP2 층 묶음 안에 들어감. B = 0 이면 `out + 0` 이라 로짓 바이트 같음.
- 동결 기반을 bf16 으로 두면(계약 ① 글자) 한 장 경로에서 autocast 밖 순전파(doc_mask_selfcheck)가 `BFloat16 != float` 로 죽음 → 훅을 PEFT 꼴(입력을 A 자료형으로, 결과를 out 자료형으로)로. autocast 안 값은 같음. bf16 의 첫 걸음 손실은 전체 학습 run 과 다름(fp32 면 바이트 같음).
- FSDP2 + DCP `StateDictOptions(ignore_frozen_params=True)`: 저장은 그대로 되지만 `set_state_dict` 는 strict 로 동결 열쇠 없음을 거부 → 불러올 때만 `strict=False`. FSDP2 는 학습 매개변수만 같은 자료형이면 됨(torch 2.13 `_init_mp_dtypes` 가 trainable 만 봄).
- 공용 엔진 판 기록: `vendor release` 는 같은 판의 다른 바이트를 거부 → 커밋 전이면 RELEASES.json 의 그 판을 지우고 다시 기록 + `vendor sync --tool cpt --package train`(스크립트 resync.sh). sft 사본은 tr-2 그대로(뒤처짐은 시험 실패 아님).
- D2-0595(판정 칸 logs)는 cpt forget.py 를 고치지 않고 cli.watch_measures 에서 다시 빚음 — sft 시험 test_forget_copy_matches_cpt 가 cpt forget.py 와 pmodel_train forget.py 본문을 대조하므로 forget.py 를 건드리면 둘 다 고쳐야 함.
- 계약 메모리 식 예(25.2·35.5·44.7 GB)는 「약」 — 매개변수 어림 때문에 35.56 이 나옴, 시험은 ±0.15.
- 하네스: 워크트리 밖 경로에 `.gitignore` 같은 git 글자가 든 명령·`cat >> f <<EOF` 거부 → 워크트리 안 파일을 grep, 덧붙임은 Edit.

**How to apply:** sft S3 는 `_vendor/pmodel_train` 을 tr-3 으로 sync 하고 `lora.attach`·`cast_frozen`·`merged_state_dict`/`gather_merged_state`·`save_adapter`·`merged_problems` 를 그대로 씀(cpt engines/state.Checkpointer.write_lora·_sd_options 가 참고). [[project-cpt-c5-alarms]] [[project-sft-s2-preflight]] [[project-cpt-c3-resume]]
