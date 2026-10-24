# 경찰 매뉴얼·교재 PDF 원본 corpus 반입 결과 (2026-10-22)

> 작업: 게시판 20번(`work/team/HANDOFF.md`) — 사람 결정 D2-0153 ⑥ 「원문: 매뉴얼은 `/DATA/manual.tar` PDF 원본, 교재는 PDF 원본 확인 뒤 반입(1차 변환본 재사용 안 함), 권리는 보수 값」. 절차 `docs/data/external-intake-procedure.md` 준용(무결성 sha256 전수·원본 불변·corpus 안 압축 0·NFC·링크/경로 탈출 거부·반입 뒤 쓰기 금지).
> 도구: `scripts/research/2026-10-22_manual_textbook_intake/` — `tar_intake.py`(tar 검사·추출·기록), `dir_intake.py`(디렉터리 복사·NFC·대조), `manual_xcheck.py`(v1 원본 목록·다른 사본과 대조), `run_all.sh`(실제 호출 순서). 모두 `python3 -I`, 반입 파일 밖에서 실행. 변환(pdf2md)은 이 작업 밖.

## 결과표

| 원천 키 | 목적지 | 원본 | 파일 | 바이트 | 확장자 | 대조 | 비고 |
|---|---|---|---:|---:|---|---|---|
| `police_manual` | `corpus/policecorpus/manual/경찰매뉴얼/` | `/DATA/manual.tar` | 1,351 | 4,616,242,438 (4.30 GiB) | pdf 1,351(이름 `.PDF` 4) | 추출 스트림 = 디스크 = `sha256sum -c` 1,351/1,351; v1 원본 목록 sha 1,306/1,306; `/raid` 사본 1,351/1,351 | 같은 바이트 34묶음 73파일(남는 사본 39). 건너뜀 1(`.checkpoint.json`) |
| `police_textbook` | `corpus/policecorpus/textbook/경찰대학교재1/` | `/raid/Research/dsm/source/plain_text/경찰대학교재1/` | 24 | 524,783,931 (0.49 GiB) | pdf 24 | 원본 = 복사본 = v1 원본 목록 24/24 | v1 기록 쪽수 7,063 |
| `police_investigation_textbook` | `corpus/policecorpus/textbook/수사교재/` | `/raid/Research/dsm/source/etc/수사교재/` | 2 | 37,358,564 (0.03 GiB) | pdf 2 | 같음 2/2 | 쪽수 462(253 + 209) |
| **합계** | | | **1,377** | **5,178,384,933** (4.82 GiB) | 전부 PDF(파일 머리 `%PDF` 1,377/1,377) | 불일치 0 | HWP 원본은 없음 |

- 기록 위치: 매뉴얼 `corpus/policecorpus/manual/_intake/`(`tar_members.tsv` 풀기 전 tar 항목 전수 · `tar_check_pre.json` · `members.tsv` 파일별 path·tar_path·크기·sha256·확장자·머리·검증 · `sha256sums.txt` · `skipped.tsv`+`byproduct_checkpoint.json` · `duplicates.tsv` · `intake_summary.json` · `provenance_check.json` · `tar_stat_{pre,post}.txt` · `source_manifest.json` · `README.md`), 교재 `corpus/policecorpus/textbook/_intake/`(`members.tsv` · `sha256sums.txt` · `intake_summary.json` · `search_log.json` · `source_manifest.json` · `README.md`).
- 권한: 데이터 파일 1,377개 모두 `-r--r--r--`(D2-0120 관례). tar 안 파일 권한은 `r-xr-xr-x`(실행 비트)였으나 반입본에는 두지 않음.
- corpus 안 압축 파일(zip·gz·tar·7z·tgz·bz2·xz·zst·rar): 0(반입 뒤 `find corpus` 확인). tar 안에도 압축 파일 없음.

## 배치 — 왜 `corpus/policecorpus/` 아래인가

- `corpus/` 는 분야별로 나뉜다: 법령·판례·행정규칙과 법률 AI Hub 는 `lawcorpus/`, 일반 공개 데이터는 `replay/`·`instruct/`·`safety/`, 경찰 분야 원천(KCI·DOAJ 논문 PDF `policecorpus/data/pdf/`, 경찰 관련 AI Hub 신뢰성 벤치·행정 문서 MRC·민원 상담)은 `policecorpus/`. 매뉴얼·교재는 경찰 분야 원문이라 `policecorpus/manual/`·`policecorpus/textbook/` 에 두었다.
- 디렉터리 안은 원본 구성 그대로(매뉴얼은 tar 안 경로 `경찰매뉴얼/` 를, 교재는 v1 원천의 하위 디렉터리 이름 `경찰대학교재1/`·`수사교재/` 를 유지) — `members.tsv` 로 원본과 1:1 로 되짚을 수 있게.
- 기록은 외부 반입(2026-10-18)과 같이 목적지의 `_intake/`.

## 경과

1. **합성 표본**(scratch): 정상 tar(PDF 1 + 부산물 1)는 반입·sha256 일치·부산물은 기록으로 빠짐, 심볼릭 링크가 든 tar·`../` 항목이 든 tar 는 **둘 다 풀지 않고 거부**(목적지가 만들어지지 않음).
2. **매뉴얼 tar 검사(풀기 전)**: 항목 1,353 = 디렉터리 1 + 일반 파일 1,352. 절대경로·`..`·링크·장치 파일·NFC 아닌 이름 **0** → 풀기 진행. 확장자 pdf 1,347 · PDF 4 · json 1(`.checkpoint.json`).
3. **매뉴얼 풀기**(21초): 일반 파일만 스트림으로 꺼내며 sha256, 디스크에서 다시 sha256, `sha256sum -c` 로 한 번 더 — 1,351/1,351 일치, tar 목록의 크기와 전수 일치. tar 의 크기·mtime 은 반입 전후 같음(4,617,287,680 B · 2026-10-14 05:11:43 UTC).
4. **`.checkpoint.json`**(754 B)은 매뉴얼이 아니라 변환 도구의 진행 기록이라 데이터에서 뺐다(`_intake/byproduct_checkpoint.json` 사본, 사유 `skipped.tsv`). 내용: 변환 시도 2건(manual100·manual1000, 둘 다 「too short — skipped」), 필드에 `openai_errors`·`gemini_errors` 칸 — 어떤 외부 도구가 PDF 를 읽은 흔적[추론]이고 PDF 자체와는 무관. 1차 카드도 같은 사실을 적었다.
5. **출처 대조**: 1차 원본 목록(`/DATA/artifacts/raw/police_manual/origin.jsonl`, 1,347행)에 sha256 이 있는 1,306 파일 전부 일치. sha 가 없는 45 = 1차가 제외로 적은 40(스캔본 위주) + 1차 목록에 아예 없는 5(manual1183·1185·756·995·996 — 1,352 중 5개를 1차 census 가 빠뜨림[추론]). 같은 내용의 사본 `/raid/Research/dsm/source/plain_text/경찰매뉴얼/`(1,352 파일)과 1,351/1,351 일치.
6. **교재 원본 탐색**(아래 절) → 찾음 → **교재 복사**: 다른 파일 시스템이라 하드 링크 대신 복사, 이름 NFD → NFC(26/26), mtime 보존, 원본 = 복사본 = 1차 원본 목록 sha256 26/26. 원본 디렉터리 크기·mtime 전후 같음.
7. **원천 등록·설정**(아래 「등록」) → 관련 시험.

## 교재 원본 탐색

| 어디 | 어떻게 | 결과 |
|---|---|---|
| 단서 | 1차 카드 `/DATA/artifacts/raw/cards/{police_academy_textbook,investigation_textbook}.md`, 원본 목록 `…/origin.jsonl` | 반입분 경로 `plain_text/경찰대학교재1/`·`etc/수사교재/`, 파일별 바이트·sha256·쪽수 |
| `/DATA` 전체 | 26개 원본 바이트 수와 같은 크기 파일 | 0 |
| `/DATA` 전체 | 이름(경찰대학·수사교재·과목명·hwp/hwpx) | 1차 산출물(md·chunks·clean jsonl)과 저장소 시험용 hwp 뿐 — 원본 아님 |
| `/DATA/dsm.tar`(목록만) | 9,592 항목 | 교재·매뉴얼 0(pdf 는 v1 업로드 몇 개뿐) |
| `/DATA/artifacts.tar`(목록만) | 1,013,322 항목, pdf·hwp·크기 | 0. 크기 234,038,579,200 B·mtime 2026-10-22 11:20 UTC 가 조사 동안 세 번 같고 여는 프로세스 없음 → 쓰는 중이 아니라고 보고 목록만 읽음 |
| 루트 파일 시스템(`/home`·`/raid` 포함) | 같은 크기 | **26/26** — `/raid/Research/dsm/source/plain_text/경찰대학교재1/`(24) · `/raid/Research/dsm/source/etc/수사교재/`(2), sha256 이 1차 원본 목록과 26/26 일치 → 원본으로 판정 |

- `/raid/Research/dsm/source/` 는 1차가 읽은 원천 자리(knpu 소유, 읽기 전용, 2026-08-22)로, 매뉴얼·법령·판례·KCI 류·경찰시험 등도 있다. 이번에는 교재 둘만 반입하고 손대지 않았다.
- HWP 원본은 없다(그 자리에 PDF 만 있음). 1차 변환본(md·jsonl)은 읽지도 반입하지도 않았다 — sha256 대조에 1차의 원본 목록(origin.jsonl)만 썼다.

## 등록(`recipes/police/sources.toml`·`config.yaml`)

- `sources.toml` 맨 끝 새 블록에 세 행 — `police_manual` · `police_textbook`(경찰대학 교재 24) · `police_investigation_textbook`(수사 교재 2). 교재를 둘로 나눈 것은 1차가 「제약이 다르다」며 따로 두었고(수사 교재 카드: 「저작권 있음 — 학습 사용분 비공개」, 사건기록을 다룸) 나중에 권리를 따로 고칠 수 있게 하려는 것.
- 권리: store·train·serve_output = allow, distribute = deny(D2-0153 ⑥). evaluate = allow · rag_index = poc_only 는 기존 행의 관례를 따른 해석(평가 문항은 만들지 않음 — D2-0153 ② 는 config 쪽 쓰임 결정). 새 행위 셋(serve_passage·cross_border_process·release_weights)과 download 는 적지 않음(= deny). `pending_human_decision = true`(관례 해석 부분을 사람이 확인하면 false), `terms_sha256 = "pending"`(선언 라이선스·약관 문서 없음).
- 생성 출처: 사람 저작 — corpus 문서만 내는 원천이라 `origin_method` 를 두지 않고 `basis_note` 에 적음(D2-0079 ③).
- 어댑터: 없음(pdf2md 대기). `adapter = "police_pdf"` 는 후보 이름이고 `tools/ingest/tool.toml [adapters]` 에 없음 — 다른 「계약 판 7 대기」 행과 같은 표기. `recipe.yaml` 에 run 이 없어 실행되지 않음.
- `config.yaml`: `sources.use` 에 세 키(true — 지금은 효과 없음), `synth.domain_doc_qa.sources` 를 `[police_manual, police_textbook, police_investigation_textbook, kci]` 로 맞춤(kci 는 sources.toml 행이 아직 없는 채 그대로).
- 시험: sources.toml·config 를 읽는 시험 파일(`recipes/police`·`sources.toml`·`config.yaml` 를 참조하는 34개) — 등록 전후 결과 같음: 1,231 통과, 실패 4 는 모두 등록 전부터 있던 것(P0 spine 2회차 작업 중인 `test_p0_cli_screen.py` 2 — 합성 권리 시나리오의 끝 코드, `test_p0_d2_0146.py` 2 — `runner.py` 의 완료 판정 함수 중복). 새 원천 때문에 깨진 시험 0, 원천 레지스트리 로드 문제 0(`load_sources` problems = ()).

## 데이터에서 본 것(pdf2md·prep 에 넘김)

- 매뉴얼 파일 이름은 번호뿐(`manual<N>.pdf`)이고 제목·발행 부서·연도 메타가 tar 에 없다 — 문서 단위 메타는 pdf2md 가 PDF 문서 정보·첫 쪽에서 뽑아야 함.
- 같은 바이트 사본 39(34묶음): 지우지 않음(원본 구성 보존) — prep 의 정확 중복 제거 대상(`_intake/duplicates.tsv`).
- 1차 기록상 매뉴얼의 이미지 전용 면 약 7.3%(3,949쪽)·스캔본 위주 제외 40 — OCR 여부는 pdf2md 계약에서.
- 교재 「온라인플랫폼과 경제범죄」 1쪽은 1차에서 계약 제외(`excluded_by_contract`, 사유 미기재) — pdf2md 때 확인.
- 수사 교재는 사건기록 분석이라 개인 정보가 들었을 수 있음[추론] — prep 의 비식별 검사 대상.

## 선행 연구 비교

이 작업은 원문 반입(파일 이동·무결성 기록)이라 비교할 방법론이 없다. 쓰임(문서 기반 문항 생성)의 선행 연구 비교는 설계 `docs/data/2026-10-22_domain-doc-qa-generation.md` 몫.

## 사람에게 물을 것

1. 매뉴얼·교재의 「평가에 써도 됨(과제 안)」·「과제 안 검색 색인만」 두 값은 기존 원천들의 관례를 따라 적었다 — 그대로 확정할지(추천: 그대로 확정. 평가 문항은 어차피 만들지 않고, 검색 색인은 과제 안 시험용으로만).
2. 수사 교재(사건기록 분석 2편)도 경찰대학 교재와 같은 권리로 둘지(추천: 같게 두되 개인 정보 검사를 통과한 것만 학습에).

## 재현·복원

`scripts/research/2026-10-22_manual_textbook_intake/run_all.sh [manual|textbook|all]`(목적지가 비어 있어야 함). 같은 sha256 으로 복원되며 `_intake/sha256sums.txt` 로 대조. 원본: `/DATA/manual.tar`, `/raid/Research/dsm/source/`.

## 사람 확인(2026-10-23, 장부 D2-0154)

- 권리 값 그대로 확정. 수사 교재 사건기록은 모두 가명 — 개인 정보 검사 없음.
- `/raid/Research/dsm/source/` 는 읽기 전용 원본 보관소. 단계 1 뒤 보관소가 옮겨져도 이후 단계는 `corpus/`·`output/` 만 읽으므로 영향 없음(보관소 경로는 이 기록과 basis_note 의 정보로만).
