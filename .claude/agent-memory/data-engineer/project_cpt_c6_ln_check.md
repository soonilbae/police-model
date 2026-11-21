---
name: project-cpt-c6-ln-check
description: cpt C6+LN·sft ㉳(a) 검증 2026-11-21 — 골든 전후 975파일 중 가중치류 0 차이, 결정성·LoRA 타입 독립 재검 일치, 병합 검사 표본 3/7 층 구멍, 중간 수정 함정
metadata:
  type: project
---

재료 `/home/knpu/.claude/jobs/e23e1d7f/tmp/c6/`(gw-base·gw-work·gw-det-work·gw-det-neg), 내 스크립트 `.../c6/de/`(a1~a7 골든 비교, c1·c2 결정성, d1 LoRA 독립 재검, d2·d3 postcheck 음성, e1·e2 토크나이저, rerun.sh=현 트리 골든 재실행→de/gw-work2).

- 골든: 15 run 975 파일, 기준 대 작업 197 개만 다름(전부 manifest·run_context·measures 시간·로그·resolved_config resume_from·train_state progress/rng/.metadata). 가중치·어댑터·checkpoint.json·trace·data_order·series·토크나이저 0 차이. 명세에 없던 차이 하나: progress.json 의 `sig` 도 바뀜(= trace derivation_key 접두, 도구 소스 지문 변경의 결과).
- 함정: 작업 골든이 끝난 10초 뒤 checks.py 가 다시 수정됨(검증 중 트리 변동). 현 트리로 골든을 다시 돌려(de/gw-work2) 같은 197·가중치류 0 확인. 검증 시작 때 mtime 대 산출 created 비교할 것.
- 결정성: 한 장 state 바이트·content_id 같음(07a1bfcf14ef), 분할 .metadata 는 storage_meta save_id·checkpoint_id(절대 `_partial` 경로가 pickle 로 박힘)만 다름 — 기존 결함. 음성(파이썬 시드 뺌) rng_rank0.pt 다름.
- 타입 검사: 76 폴더(LoRA 24·병합 2·전체 50)·대상 7×{A,B} 전수 독립 재검 일치(허용 대비 최대 0.885). postcheck 단독 22 통과·fixture 전용 preflight 스텁(params={'k':'pf'}) 4 개는 기준 트리에서도 pydantic 실패(기존). 음성 12종 이름대로 잡힘.
- ★ 지적: checkpoint.lora_merged 는 표본 층 셋(이름순 첫·가운데·끝)뿐 — 7개 중 3(down_proj·k_proj·v_proj)만 잡고 gate·up·o·q 와 비대상(임베딩) 오염은 통과. 실모델이면 252 중 3.
- 토크나이저 ㉳: 4B·8B·14B 병합 151,387줄 순서까지 같음(기반=문자열·지시=목록), 음성 9종 전부 거부. HF 캐시는 ~/.cache/huggingface/hub(envs/hf-home 아님).
- 도구: 하위 셸이 heredoc+파이프 복합문을 "too complex" 로 거부 — 스크립트는 Write 로 쓰고 단순 명령으로.
