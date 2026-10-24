---
name: hwp2md-baseline-2026-10-23
description: hwp2md 원천 기준선 — rhwp export-markdown 쪽 넘는 표 되풀이(HWP5 글자 10배)·doclang 이 원문과 일치, 형식 뒤바뀜 1,868, 본문 첨부 의존 6,650=문서(규칙 2,092)·경찰 16
metadata:
  type: project
---
2026-10-23 게시판 26번 기준선(`work/research/2026-10-23_hwp2md/BASELINE.md`, 스크립트 `scripts/research/2026-10-23_hwp2md/`).

- rhwp `export-markdown` 은 쪽을 넘는 표를 걸친 쪽마다 통째로 다시 낸다 — 계통 표본 HWP5 글자 10.1배·표 5.5배. 배치 줄바꿈으로 낱말 잘림 ~14%, `[하위 표 N 참조]`·`**하위 표…**` 주입, 그림 링크+PNG 출력.
- `export-doclang` 은 표 수 2,505/2,517·글자 1.00 으로 원문과 맞음. 단 배포용·HWP3·HML 미지원.
- 원문 쪽 독립 계측기 `truth.py`(자체 CFB 리더, olefile 없음) — 전수 12.8만 파일 18초. 원문 <50자 HWP5 3.9%·HWPX 4.2% = 「거의 빈 결과」 하한.
- ingest magic: HWP3=`unknown`, HML=`text` 로 적힘(못 읽음이 아님). DOCX·XLSX 는 rhwp 미지원.
- 「본문이 첨부에만 있는 6,650」은 문서 수(별표 5,914), 규칙 2,092, 대법원 39%, 경찰청 16·해경 0.

- 2026-10-23 파일럿 점검(`c_check_artifact.py`, 산출 6de404408abf): truth.py 가 HWP5 서로게이트 쌍을 2자로 세던 결함을 파일럿이 드러냄(도구 port 도 같은 결함) → 고침, 전수 재계측. 시간 초과 2 = HWPX 조판(dump-pages·info >300초, doclang 2.7초)·XLSX dimension XFD 열 밀집 격자(작업 안전 상한 240초). 표 불일치 2 = 머리말 안 표(원문 계측이 머리말 표도 셈).
- 재파일럿 88bda104ef33(r4): 조판 시간 초과 문서 본문 살림 확인, 그러나 info 제거로 DRM XLSX 3건이 BadZipFile(깨짐)으로 오분류(계약 §5.2 와 D2-0193 ① 이 서로 어긋남), XLSX 한 칸(XFD43 값 9) 때문에 1.47M 빈 칸 표·md 13.3M 자. 비교 스크립트 `c_diff_artifacts.py`.

**Why:** hwp2md 파일럿·전체 실행 결과를 이 정답지(`truth_census.jsonl`)와 대조해야 하고, 구현이 export-markdown 을 그대로 이으면 수지가 터진다.
**How to apply:** hwp2md 산출 검사 때 표 수·글자 수를 truth_census 와 파일별 대조, 빈 결과율 분모에서 원문 <50자 제외. 관련 [[pdf-census-2026-10-23]].
