---
name: project-sft-a2-train-keep
description: sft A2(2026-12-01) train-keep·epoch_point·domain 짝 — 공용 엔진 export_steps 재사용·from_pretrained 는 난수 불변·격리 worktree 셸 규칙(스크립트 파일로)·레시피 시험 셋 손봄
metadata:
  type: project
---

sft 회차 A2(D2-0867 · sft.md §42.22 ⑨) — train-keep(저장점 epoch_point) · 경찰 상승 짝 domain_results/reference · judge 「1바퀴 끝 대 final」 행.

**알아낸 것:**
- 바퀴 끝 저장은 공용 엔진 Checkpointer 의 `export_root`/`export_steps`(cpt 평가 지점용)를 그대로 쓰면 됨 — LoRA 면 병합 + adapter/, 완료 표지 = `<걸음>/model/` 디렉터리(os.replace). 엔진 사본을 건드리지 않음.
- ㉠ transformers 5.19 `from_pretrained`(내보내기 틀 모델)는 torch 난수 상태를 바꾸지 않음 — 저장점이 학습 바이트를 바꾸지 않는 근거. CPU 시험으로 train ↔ train-keep final·trace·data_order 바이트 같음(LoRA·전체) 확인.
- 격리 worktree 의 셸 가드: `cd X && python …`·`PYTHONPATH=… python` 을 && 로 잇거나 for/<() 를 쓰면 거부됨 → work/<회차>/*.sh 스크립트 파일로 감싸 `bash 파일` 로 부름. git 은 `git -C <worktree>` 단독 명령.
- 레시피에 새 입력·파라미터를 실으면 기존 레시피 시험이 깨짐: test_recipe_sft_evw_wiring p_chain(이음 밖 입력 같음 — domain_* 도 빼야), test_recipe_gemma_lora_wiring(MIRROR_DIFF·파일럿 몫 밖 설정 — save_epoch). 최소로 고치고 보고(새 단언은 test-engineer A2-7).
- pmodel status 는 입력 막힘이면 run 열쇠를 보이지 않음 → 레시피 YAML 을 (단계, run) 별로 파싱 대조해 바뀐 run 을 셈(work/a2/recipe_diff.py 꼴).
- -I 인터프리터는 PYTHONPATH 무시 — 하위 프로세스 단독 재검사는 경로를 인자로 sys.path 에 넣음.

[[project-sft-v7-impl-a]] [[project-sft-s4-segments]] [[feedback-baseline-from-archive]]
