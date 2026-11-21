---
name: project-tr6-check
description: 공용 엔진 tr-6 검증 2026-11-21 — 골든 전후 가중치류 0 차이, 분할 .metadata storage_meta 제거 확인, LoRA 병합 전수 27산출 일치, 표본 밖 오염 잡음(기준 트리는 놓침)
metadata:
  type: project
---

재료 `/home/knpu/.claude/jobs/e23e1d7f/tmp/tr6/`(gw-cpt/sft-base·work, gw-det-*), 내 스크립트 `.../tr6/de/`(a1~a5 골든 비교, b1 .metadata 열기, b2 반복 r1·r2, c0~c4 LoRA 전수·오염, lib.py 독립 재계산).

- 골든: cpt 1320·sft 428 파일, 다른 파일은 시간 칸·resume_from·progress sig·.metadata 와 그 연쇄(content_id·derivation_key·by-key 이름·params_hash)뿐. 가중치·어댑터·checkpoint.json·trace·data_order·series·rng 0 차이. 연쇄(이은 run 의 final/merged/points/trace content_id 21 개, sft 4 개)는 resolved_config resume_from 한 줄 탓.
- .metadata: 기준 storage_meta(save_id·절대 `_partial` 경로) 대 작업 None, 경로 조각 바이트 0, 상태사전·planner·storage_data 같음. 반복: 작업 cpt single/fsdp·sft segf/segl content_id·state 바이트 같음, 기준 코드 반복은 .metadata 만 달라 content_id 갈림(음성 3 중 3; 한 장은 같음).
- LoRA 병합 전수 27 산출(cpt 24·sft 3, 층 7·14) 최대 허용 비율 0.948(sft p1, scale 2) 위반 0. 오염: 표본 밖 층 22 중 22 를 새 공용 함수 잡음, 기준 트리 사본은 표본 안 6 만 잡고 밖 19 전부 놓침. 비대상(임베딩) 오염은 두 판 모두 못 잡음(merged_problems 범위 밖).
- 함정: base 트리 sample_targets = idx {0,n//2,n-1}. by-key 포인터는 출력 뿌리 기준 상대 경로 json(링크 아님).
