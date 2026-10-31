---
name: project-ingest-v14-json-records
description: ingest 판 14 묶음 A(json_records 문서 모양·register_files) 구현에서 얻은, 코드만 봐서는 안 보이는 것 — 새 장부/표본 키가 기존 오라클을 깨는 방식·잠금 배선의 config 선행 조건·층화 표본과 실질 전체 표본·JSON 외삽
metadata:
  type: project
---

ingest 판 14 묶음 A(2026-10-30): 어댑터 `json_records`(문서 모양 셋)·`register_files`. 새 모듈 adapters/jsonrec.py·jsonflow.py·jsonchecks.py, 자기 시험 tests/test_v14_dev.py.

- 새 장부 칸(`records_excluded.duplicate_record`)·새 표본 키(`ingest.sample.by_glob`)를 모든 산출물에 두면(계약 문안 그대로) 기존 판 9~13 시험 약 44건이 **오라클의 닫힌 목록/정확 일치** 때문에 깨진다. 두 칸을 임시로 빼면 15개 파일 391건이 통과 — 회귀가 아니라 오라클 갱신 몫(test-engineer). 확인 방법: 임시 패치로 칸을 빼고 돌린 뒤 되돌림.
- `ledger.build(..., duplicates=)`·`closure_problems(..., duplicates=)` 기본 0. 판 13 이하 산출물에는 키가 없으므로 단독 재검사는 `.get(k, 0)`/없으면 null 로 읽어야 통과(확인함).
- 표본 전용 잠금을 새 어댑터에 걸어도 **레시피에 `full_run_approval: sources.full_run_approval.<키>` 줄을 쓰려면 config.yaml 에 그 키(null)가 먼저 있어야** spine 이 레시피를 읽는다(없으면 「막힘(레시피 오류)」). 도구 잠금은 줄 없이도 동작(값 null → 전체 실행 거부). config 는 내 권한 밖이라 보고.
- 층화 표본(glob 마다 files:N): RLHF 처럼 단일 파일 glob 이 여럿이면 `files:4` 가 실질 전체 표본(10/10) → 승인 필요. `files:1`·`files:2` 로.
- JSON 파일은 통째 파싱(수십 MB) → `rows:M` 이어도 시간은 파일 크기에 비례. 계약 §12.4 외삽식(행 수 환산)은 json_records 에서 크게 나옴(구매도서 표본 35초 → 「85시간」).
- 프로세스 풀이 막힌(소켓 차단) 환경에서 죽지 않게 ProcessPoolExecutor 는 OSError/BrokenProcessPool 이면 단일 프로세스로 폴백.
- 위키문헌 판결 제목 정규식(`^\d{2,4}[가-힣]{1,3}\d+$`)을 DE 스캔(work/research/2026-10-17_aihub121_scan/rows.parquet)에 대 보면 원본(None) 6,234건 — 계약 기준선 5,521 과 713건 차이(WL09-00-05.json 한 파일이 정확히 713건). 아직 설명 안 됨(보고함).
- `sources.toml` id_fields 의 `metadata.id`·`meta.id`·`info.kdc` 는 `metadata.src` 키를 그 이름 그대로 두는 것으로 풀었다(hfdata.flatten_src force). §12.8 ① 「평탄한 키만」과 어긋남 — 계약 질문으로 보고.
- 판 15(2026-10-30): 외삽 고정비를 「첫 레코드 처리 시작(워커 최솟값)」으로 재도 KoBBQ(단일 행 그룹 parquet 76,568행) `rows:100` 대 `rows:2500` 환산이 6.7배 어긋남 — 행 그룹 통째 읽기가 변동 몫(행 비 배율)에 들기 때문. parquet·jsonl 까지 읽기 몫을 바이트 비로 가르면 1.67배(+14%/−31% 실측 대비)이나 판 11 시험 14건이 고정한 q(행 바이트) 식과 충돌 → 계약대로 JSON 만. 끝 꼬리(병합·쓰기)를 고정비로 넣으면 꼬리가 행 수에 비례해 반대로 틀어짐.
- 파일 단위 거름(증강 번호 어긋남 = 파일 parse_error)은 독립 재셈(`jsonchecks.count`)도 같은 단위(파일 = 1)로 — 처음엔 놓쳐 시험이 잡음. 새 파일 단위 규칙을 넣으면 recount 쪽 독립 사본도 함께.
