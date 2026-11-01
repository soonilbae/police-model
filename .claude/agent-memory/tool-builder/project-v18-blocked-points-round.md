---
name: project-v18-blocked-points-round
description: spine.md §5.21 막힌 곳 고침 회차에서 알아낸 것 — 오프라인 uv lock 은 requires-python 바꾸면 재해석 실패, EV1 은 @v3 vs @approved 참조 글자 때문에 content_id 불일치, MinerU 잠금 자리는 엔진에 박힘
metadata:
  type: project
---

- `tools/*/pyproject.toml` 의 `requires-python` 을 한 곳만 바꿔도 `uv lock --offline --check` 가 재해석을 하다 pydantic-core 휠 캐시 없음으로 실패(스크래치 복사본으로 확인, 원본 lock 은 그대로면 통과). 진짜 트리에서 바꾸면 `uv run --offline` 이 모두 깨짐 → 네트워크 되는 기계에서 lock 재생성과 같은 커밋으로만. 또 cpt·ckpt·eval 은 이미지가 train-hf(3.12)라 3.14 고정 밖일 수 있음.
- EV1(`pmodel run holdout_ids --run eval`)은 같은 content_id 로 수렴하지 않음: 직접 실행한 옛 산출물 resolved_config 의 입력 참조가 `@v3`, spine 실행은 `@approved` 글자 그대로 기록 → params_hash 다름. registry.json 페이로드 sha 는 같음. 샌드박스 확인법: 진짜 output 에서 ingest 산출물 디렉터리를 심볼릭 링크 + `_registry` 복사 + `registry.append(sandbox, "promotions", …)`(event_id 는 내용 해시라 손으로 쓰면 깨짐) + 조상 산출물까지 링크.
- MinerU `ModelRepo.lock_path` = `MINERU_MODEL_BASE_DIR/.locks/…` 로 박혀 환경 변수로는 못 옮김 → worker.py `relocate_locks()` 가 메서드를 바꾸고 base_env 가 `PMODEL_PDF2MD_LOCK_DIR` 을 줌. `[compat] compatible_from = 2` 를 빼 보면 convert_pdf 넷이 「낡음: 코드 판 변경」이 됨(양성/음성 대조).
- 표본 admrul 첨부: `rules` 값 = 규칙 파일 이름 줄기. 안 고른 행의 첨부 파일은 색인 밖 파일이 아님(claimed 로 셈).
- 옛 산출물 admrul-raw(contract 7)는 HEAD 소스로도 단독 postcheck 실패(measures_present 7키 없음) — 내 변경 때문이 아니라 판 8~16 에서 이미 낡음.
- 옛 스크립트를 도구 개발 명령으로 옮기면 test-engineer 시험이 경로로 불러 쓰던 것(`test_report_unit` 등)이 깨짐 — 한 줄(경로)만 바꾸면 통과함을 임시 복사본으로 확인하고 보고.
