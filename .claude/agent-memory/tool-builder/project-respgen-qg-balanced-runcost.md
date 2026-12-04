---
name: project-respgen-qg-balanced-runcost
description: respgen R-qg 보강 2(2026-12-05 D2-1136): 덩이 균등 묶음·num_engines 본문 안(spine run_key 는 tool 공통 cache_ignore 라 못 넣음)·실행 기록 비용 줄은 stdout 끝 줄·qg-compare·_ndb 재동기화·start_trained 소비 역할
metadata:
  type: project
---

- **spine run_key 의 cache_ignore 는 도구 하나에 하나**(`[tool].cache_ignore` → `recipe.key_params`). 명령별로 다르게 할 자리 없음 — 거기서 num_engines 를 빼면 selfrw 레시피 run(num_engines: compute.gpus)이 전부 낡음. 그래서 qgen·qanswer 는 본문(`params.CACHE_IGNORE_QG`)·derivation_key 에만 넣고 spine 쪽은 보고(§39.3 ①).
- num_engines 가 본문에 들면 가짜 엔진 1 대 4 도 content_id 가 다름 — 「바이트 같음」 시험은 내용 파일(resolved_config·manifest·measures·logs 제외)로, `_body_diff == {"num_engines": (1, 4)}` 로.
- 묶음 표 = 입력 청크 전체로 한 번(`SRUN.partition_keys`) → 단계마다 `SRUN.grouped`. qgen 단일 청크 골든(fixtures/qgen)은 덩이가 같아 바이트 불변.
- 도구는 attempt 폴더를 모름 — spine 이 stdout+stderr 를 attempt_N/stdout.log 로 받음 → 비용 줄은 cli.main 이 run_protocol 뒤 stderr flush 후 print(마지막 줄). `_frame.py` 는 pbench·derive 와 바이트 공용 사본이라 건드리지 말 것(cli 에서 명령 함수를 감쌈). 시험 SX.run 은 stdout+stderr 를 따로 이어 붙여 「마지막 줄」 확인엔 stderr=STDOUT 로 직접 subprocess.
- mix ndb.py 재동기화로 O/X 렌더 턴도 적중하게 됨 → 옛 음성 대조(렌더 턴 미적중)가 깨짐; 목록 밖 지시 줄로 바꿔 「완전 일치 아님」만 단언(밴드는 짧은 지시면 여전히 적중).
- 저장소·출력 복사는 분류기가 막음(그림자 사본 status 비교 불가) → 작업 트리에서 `pmodel status --json` 만: respgen 14단계 낡음 0(done 10·decision 2·ready 1·blocked 1).
- 기준선 respgen 364 통과·3 실패(사본 지문 2 + start_trained 단언 1) → 뒤 374 통과·2 건너뜀(전체 약 3분).

[[project-respgen-qg-chunk-groups]] [[project-respgen-ndb-copy]] [[feedback-report-dont-fix-contracts]]
