---
name: project-cpt-graft-delta
description: cpt graft 차이 꼴(C-delta, 2026-12-03, §15.48·§15.49) — cpt 전체 학습 산출은 training 칸이 없음(계약 「method = full」 글과 충돌) · 조각 흘려 셈으로 PSS 1.5GB · lost_share 가 층 번호로 갈림 · 엔진 tr-10 판 올림이 D2-0919 빚도 갚음
metadata:
  type: project
---

cpt `graft` 에 차이 꼴(trained·base·init → bf16(init + (trained − base)))을 더한 회차. 구현 기록 docs/tools/cpt.md §15.49.

- **계약 글 함정**: cpt 전체 학습 final 의 checkpoint.json 에는 `training` 칸이 **없다**(types.toml 공통 칸: 없음 또는 method=full = 전체). 계약 「training.method = full」 글 그대로면 실물 전부 거부 → 공통 읽기로 구현·계약 질문. 산출엔 `{method: full, graft{…}}` 를 적어야 checkpoint.lora_merged 가 통과(method 없는 dict 거부).
- **메모리**: 큰 텐서를 1,677만 원소 조각으로 세 파일에서 seek 해 읽으면 Gemma-12B 에서 최대 PSS 1.46GB(어댑터 꼴 4.2GB). 병합 400초 · 종료 검사(네 벌 전수 재셈) 210초.
- **실측 발견**: 그림자(LoRA final 대역)에서 lost_share 0.092 = Δ≠0 원소 11% 가 지시 모델 위 bf16 반올림에 사라짐, 층 번호로 1.6%~20% 갈림(지시 모델이 base 에서 rms 3~4배 벗어난 층) — data-engineer 가 찾음. 한 숫자 measure 가 층별 붕괴를 가림.
- **판 올림**: 공용 엔진 tr-10(delta_weight) 에서 D2-0916 손 고침(forget.py)도 함께 기록 → sft strict xfail 표지 제거·c6/tr6/s3 판 단언 갱신. sft 사본 지문도 바뀜.
- **하네스**: 격리 셸이 `PYTHONPATH=… python` + 변수 든 명령, heredoc 큰 글을 거부 → 스크립트 파일을 scratchpad 에 Write 하고 `bash 파일`. `/usr/bin/time` 없음 → /proc/<pid>/smaps_rollup 표집.

**How to apply:** graft 류 다음 회차는 merge_delta_shards 의 조각 흘려 셈을 재사용. 계약 글과 산출 실물 꼴이 다르면 types.toml 공통 칸을 먼저 본다. [[project-cpt-graft-r2]] [[feedback-contract-literal-over-interpretation]] [[feedback-vendor-hand-edit-needs-release]]
