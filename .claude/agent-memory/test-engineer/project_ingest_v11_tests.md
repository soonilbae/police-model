---
name: ingest-v11-tests
description: ingest 계약 판 11(표본 전용 잠금·언어 물려받기·외삽 판 11·끝 화면 두 줄) 시험 — test_v11_*·v11_lib, run_qa 자동 승인, 동치 변이·NFC 시험 함정, T30 측정 스크립트
metadata:
  type: project
---

2026-10-29 판 11 시험(구현자와 동시). 파일: `tools/ingest/tests/test_v11_{lock,language_index,extrapolation,screen,shim_spine}.py`, 공통 `v11_lib.py`(표본→승인→전체를 명시적으로 돌리는 도우미), 음성 대조는 `fixtures/v9_te/mutation_check.py` 번호 17·18(판 10 외삽 변이를 판 11 식으로 고침)·25~49([v11] 변이 25종).

- **잠금이 판 9·10 시험 전부를 건드림**: `ingest_qa_te_lib.run_qa(approve=True 기본)` 가 판 9 어댑터 여섯을 표본 없이 돌리면 같은 out 에 `files:1` 표본을 먼저 돌려 raw 디렉터리 이름(=id 12자)으로 `D2-0254@<id>` 를 params 에 넣음. 같은 out 에 표본·전체 raw 가 둘이라 `v9_lib._arts` 가 resolved_config params.sample 이 null 인 쪽을 고름. in-process `V.precheck` 는 기본으로 `full_run_not_approved` 를 목록에서 뺌(lock=True 로 남김) — 그 도우미를 쓰는 시험은 다른 검사를 보므로.
- **실패한 표본 실행의 기록은 `status.sample.json`** (status.json 아님) — `X.latest_status` 가 둘 중 나중 것을 읽음.
- **동치 변이**: 「승인 대조에서 원천이 같은지 안 봄」은 source 가 params 에도 있어 ⓒ·ⓓ 가 가림 → 변이 목록에서 뺐다(MISSED 가 아니라 동치).
- **NFC 시험 함정**: 레코드와 색인이 둘 다 NFD 면 NFC 안 해도 바이트가 같아 변이가 안 잡힘 → 한쪽 NFD·한쪽 NFC 를 양방향으로(레코드 NFD↔색인 NFC, 레코드 NFC↔색인 NFD).
- **합성 실행은 시간 0초·메모리 증가분 ≈0**: 식 시험은 `ledger.extrapolate(...)`·`cli.run_timings`·`cli.end_screen_lines` 에 손으로 준 상수(시그니처 판 11: `rss_base_mb, rss_delta_mb, fixed_seconds, prev_peak, shard_mb, docs, hw_fallback`)로. `current_rss_mb` 는 300MB 할당→해제로 「지금 상주 vs 고수위」를 직접 보임.
- **spine 이 sources.toml `language_index` 를 모르면** `pmodel` 이 `recipe_invalid` 로 멈춰 T23 이 빨개짐(spine-builder 몫: config.SOURCE_PASSTHROUGH·SOURCE_ENTRY_KEYS).
- **T30**: 시험이 아니라 `work/ingest-r3/te/t30_accept.py`(표본→승인→전체→대조 표). 실제 corpus 로 돌려 보니 dolly qa 메모리 외삽 −39%(기준 밖) — 계수 조정은 계약 담당 몫.
- **Why:** 잠금·외삽은 구현 선언 일치만이 아니라 틀린 승인·고수위 기저·후검사 배율 누락이 이름으로 잡혀야 함. **How to apply:** 다음 판도 입력 깨뜨림 + 산출물 변조 + src 변이 + 손 상수 대조 네 겹.
