# v1 ↔ v2 「AI Hub 115 상황별 판례」 수지 대사 (결정 근거 스크립트)

v1 의 115 판례 문서(정제 산출)와 v2 ingest 의 `aihub-115-text` 를 맞대어, 문서 수·글자 수·본문 일치·중복이 어디서 갈리는지 센 일회성 계산입니다.
이 계산의 결과 해석은 `docs/tools/ingest.md` 「v1 대 v2 분량 대사(2026-10-31)」 절(그 절의 수치는 ㉢ — 이 스크립트를 다시 돌려 직접 확인)에 있습니다. 스크립트는 **작업 폴더 `work/ingest-v1cmp/` 에서** 돌린다는 전제(상대경로로 읽고 씀)이며 v1 쪽은 읽기만 합니다.

## 입력 (읽기만)

| 입력 | 쓰는 스크립트 |
|---|---|
| v1 원본 `/DATA/artifacts/raw/precedent_aihub_legal_analysis/unpacked/…` | `sha_raw.py` · `cnt_raw.py` |
| v1 정제 문서 `/DATA/artifacts/data/material/clean/precedent_aihub_legal_analysis/raw/…/unpacked/…` (jsonl) | `v1scan.py` · `meta.py` · `pair.py` |
| v2 원천 `corpus/lawcorpus/법률-규정_텍스트_분석_데이터_고도화_상황에_따른_판례_데이터/` | `sha_raw.py` · `cnt_raw.py` · `rawqa.py` |
| v2 산출물 `output/ingest/aihub-115-text/39ef859b5727` · `output/ingest/aihub-115-qa/2369d81d2adc` | `v2scan.py` · `pair.py` · `qascan.py` |

(산출물 id 는 스크립트 안에 박혀 있음 — 다른 산출물과 맞대려면 그 줄을 고침.)

## 스크립트와 산출

| 스크립트 | 하는 일 | 산출 |
|---|---|---|
| `sha_raw.py` | v1 원본·v2 원천 파일마다 sha256·크기 | `work/ingest-v1cmp/sha.tsv`(약 45 MB, git 제외) |
| `cmp_sha.py` | `sha.tsv` 로 v1 파일이 v2 어디에 같은 바이트로 있나 | 표준 출력 |
| `cnt_raw.py` | v1·v2 원천의 묶음별 파일 수·바이트 | 표준 출력 |
| `v1scan.py` | v1 문서의 묶음·절 머리·글자 수·판례일련번호·사건번호 | `v1_docs.tsv`, 표준 출력 |
| `v2scan.py` | v2 text 문서의 doc_kind·글자 수·판례일련번호·사건번호·중복 묶음 | `v2_docs.tsv`, 표준 출력 |
| `ov.py` | `v1_docs.tsv` × `v2_docs.tsv` — 일련번호·사건번호가 서로 있나, v1 중복 | 표준 출력 |
| `pair.py` | 같은 판례일련번호의 본문(「판례내용」 절)을 v1·v2 가 같은지(같음·포함·다름) | 표준 출력 |
| `meta.py` | v1 SbL 문서의 메타 절(사건번호·선고일자 …)이 차지한 글자 수 | 표준 출력 |
| `qascan.py` | v2 QA 산출물의 하위 묶음별 질문·답·근거 글자 수 | 표준 출력 |
| `rawqa.py` | v2 원천 QA JSON 의 필드별 글자 수(원천 쪽 독립 셈) | 표준 출력 |

## 다시 만드는 명령 (저장소 뿌리에서)

```
mkdir -p work/ingest-v1cmp && cd work/ingest-v1cmp
for s in sha_raw v1scan v2scan; do (ulimit -v 6000000; python3 -I ../../scripts/research/2026-10-31_v1_115_reconcile/$s.py > $s.out); done
for s in cmp_sha ov pair cnt_raw meta qascan rawqa; do python3 -I ../../scripts/research/2026-10-31_v1_115_reconcile/$s.py > $s.out; done
```

㉠ 2026-10-31 재실행으로 `v1scan.py`·`v2scan.py` 의 두 tsv 가 기존 작업 파일과 바이트 같음을 확인(`sha_raw.py` 는 원본 전량 해시라 다시 돌리지 않음). 한글 집계는 파이썬 `Counter` 만 씀(로케일 병합 사고 없음).
