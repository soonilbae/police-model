# hwp2md — HWP·HWPX·HML·DOCX·XLSX → Markdown(`md_docs`)

> 설계 [`architecture.md`](../design/architecture.md) §4(hwp2md 행)·§6.1·§6.7·§6.8, 결정 D2-0017(rhwp 확정)·D2-0019(쪽 경계 보존)·D2-0022(OCR 하지 않음)·D2-0029(인용의 page_basis)·D2-0031(캐시 키)·D2-0048(도구는 다른 단계의 상태를 바꾸지 않음)·D2-0049(설정값은 config 한 곳)·D2-0054(v1 선독)·D2-0065(변환기는 raw_files 만 읽음)·D2-0071 ②(HWP·PDF 쌍은 둘 다 배정, 고르는 것은 prep)·D2-0093(표본 실행)·D2-0126(선행 연구 비교), 이 회차의 결정 D2-0173(§15).
>
> **이 문서의 약칭**: ㉠ 직접 잰 것 · ㉡ 원문에서 읽은 것 · ㉢ 남에게 들은 것(옮기지 않고 「직접 확인」으로 적음). **계약 판 N** = 이 도구의 출력 모양·규칙 판(tool.toml `contract_version`). **rhwp** = HWP 뷰어·변환기(Rust, MIT — [`docs/research/2026-10-15_rhwp-review.md`](../research/2026-10-15_rhwp-review.md)). **조판 쪽** = rhwp 가 문서를 배치해 나눈 쪽(한컴오피스 화면 쪽과 다를 수 있음). **표본 실행** = `--sample` 로 같은 명령을 일부 파일에 끝까지 돌리는 것(설계 원칙 10). **파일럿** = 사람에게 보고하기 전에 표본 실행으로 하는 변환 시범(시나리오·pdf2md 와 같은 말 — 중단 규칙의 「파일럿 CPT」(작은 학습 실험)와 다름). **임시 고르기** = 경로 배정이 생기기 전까지 ingest 가 적은 형식 필드로 변환할 행을 고르는 방식(`input_select = ingest_format`, §2.2). **DocLang** = rhwp 가 내보내는 문서 구조 XML(문단·표·각주를 구조로 줌, §4.3). **배포용 HWP** = 한컴오피스의 읽기 전용 배포 문서. **HML**(HWPML) = 한글 문서의 XML 저장 형식. **PUA** = 유니코드 사용자 정의 영역(한컴 기호·옛한글 글자가 들어감). **누름틀** = 한글 문서의 입력란 개체(안내 글이 회색으로 보임). **해경** = 해양경찰청(소속 기관 포함).
>
> **정본의 갈래**: 기계용 정본은 [`tools/hwp2md/tool.toml`](../../tools/hwp2md/tool.toml)(소비·산출·precheck·postcheck·measures·errors)과 [`types.toml`](../../packages/pmodel-core/src/pmodel_core/spec/types.toml) `[types.md_docs]`(출력 모양 — pdf2md 와 한 벌)입니다. `[parameters]` 의 정본은 구현의 pydantic 모델이고 tool.toml 의 표는 그것에서 생성합니다 — 이 문서 §6 의 표는 그 모델을 짓는 문안입니다. 어긋나면 tool.toml·types.toml 이 맞고 이 문서를 고칩니다. 값은 [`recipes/police/config.yaml`](../../recipes/police/config.yaml) `convert.hwp_*`.
>
> **상태(2026-10-23)**: 계약 판 1 — 구현·시험·감사 되돌림 중(되돌림 1~4회차 D2-0181·0182·0184·0187 반영). 되돌림이 끝나면 행정규칙 첨부 파일럿(§11.2)을 하고 **멈춤** — 전체 변환은 사람 승인 뒤(원칙 10, 승인 표시는 §0).

## 목차

0. [운영자가 돌리는 법 — 파일럿 → 보고 → 승인 → 전체](#0-운영자가-돌리는-법--파일럿--보고--승인--전체)
1. [하는 일 · 하지 않는 일](#1-하는-일--하지-않는-일)
2. [입력과 입력 선택 규칙](#2-입력과-입력-선택-규칙)
3. [출력 — md_docs 를 hwp2md 가 채우는 법](#3-출력--md_docs-를-hwp2md-가-채우는-법)
4. [엔진 고정과 형식별 변환](#4-엔진-고정과-형식별-변환)
5. [실패·빈 결과 판정과 격리](#5-실패빈-결과-판정과-격리)
6. [파라미터(계약 판 1)](#6-파라미터계약-판-1)
7. [시작 전 검사(precheck)](#7-시작-전-검사precheck)
8. [사후 검사(postcheck)](#8-사후-검사postcheck)
9. [measures 와 손실 장부](#9-measures-와-손실-장부)
10. [오류](#10-오류)
11. [표본 실행과 파일럿 표본](#11-표본-실행과-파일럿-표본)
12. [이식성 · 결정성 · 캐시 키](#12-이식성--결정성--캐시-키)
13. [선행 연구 비교](#13-선행-연구-비교)
14. [v1 에서 가져온 것 / 버린 것 / 이유](#14-v1-에서-가져온-것--버린-것--이유)
15. [이 회차의 결정 · 열린 결정 · 다른 도구 안건](#15-이-회차의-결정--열린-결정--다른-도구-안건)
16. [구현자가 알아야 할 것](#16-구현자가-알아야-할-것)

---

## 0. 운영자가 돌리는 법 — 파일럿 → 보고 → 승인 → 전체

> 아래 명령은 저장소 루트에서 그대로 돕니다(spine `pmodel run` 과 도구 `tools/hwp2md`). 처음 한 번 rhwp 를 빌드해야 함 — 인터넷·C 링커(`cc`) 필요, ㉡ 이 서버에서 약 14분(§4.1 빌드 전제). 값은 `recipes/police/config.yaml` 의 `convert.hwp_*` 를 읽고, 바꿀 때는 `config.local.yaml` 에 적습니다.

| 차례 | 하는 일 | 명령·자리 |
|---|---|---|
| 1 | 입력(행정규칙 원천 등록) 확인 | **표본 변환이면 행정규칙 표본 하나면 됨**(표본 잇기 규칙 — [사용자 시나리오](../guides/사용자시나리오.md#표본으로-먼저--표본-잇기-규칙이-절이-정본-2026-10-31-d2-0290) — 앞 단계의 같은 run 의 가장 최근 완성 표본을 입력으로), **전체 변환은 승인된 행정규칙 전체 산출물이 필요**(`pmodel status` 로 `register` 의 `admrul` 이 끝남·승인인지 — 아니면 `pmodel run register --run admrul` 뒤 `pmodel decide`). ※ 행정규칙 **표본**을 입력으로 한 파일럿은 첨부 색인이 작아 대부분 층의 몫이 0 — **배선 점검용**이고, 층대로 고르는 점검은 전체 행정규칙 입력으로 |
| 2 | **파일럿** — 층대로 고른 표본만 변환 | `pmodel run convert --sample files:<층 몫의 합>`(지금 **135** — 층 18개, ㉠ 2026-10-31 config 셈; config 가 정본) — 합 = config `convert.hwp_pilot` 의 층 `count` 를 모두 더한 수(층을 고치면 합도 바뀜. 다르면 도구가 맞는 합을 알려 주고 멈춤 — `pilot_sample_mismatch`) |
| 3 | 결과 보기 | 표본 산출물 = `<output>/hwp2md/admrul-hwp-md/<id 12자>/`(표본은 승격되지 않고 다음 단계 입력이 되지 않음), 실행 결과 = `<output>/_runs/convert/admrul/status.sample.json`(전체 실행의 `status.json` 을 덮지 않음), 측정값 = 그 산출물의 `measures.json` 과 뜻 사본 `logs/measures_meaning.json`. 요약은 `pmodel show hwp2md/admrul-hwp-md/<id 12자>`(단계)·`pmodel show hwp2md/admrul-hwp-md/<id 12자>`(측정값·계보) |
| 4 | 문서 몇 개를 눈으로 | `uv run --offline python -m pmodel_hwp2md show artifact=hwp2md/admrul-hwp-md/<id 12자> doc=<문서 id>` — 본문을 쪽 표식과 함께 화면에 냄. 문서 id 꼴 = `md:` + 원천 상대경로(예 `md:lawcorpus/admrul/files/000/10548000.hwp`). `pmodel tool` 은 아직 개발 명령을 받지 않음(spine 안건) |
| 5 | **사람에게 보고하고 멈춤** | 보고 항목은 §11.2 끝. 조율자가 결과를 사람에게 올림 |
| 6 | 사람 승인 → 승인 표시 | 사람이 「전체 변환 진행」을 정하면 장부에 결정 행(D2-NNNN)이 생기고, **이 기계의 승인은 `config.local.yaml`(git 제외 — 승인한 파일럿 표본도 이 기계의 산출물이라 이 기계에서만 뜻이 있음)**의 `convert.hwp_full_run_approval` 에 **`D2-NNNN@<승인한 파일럿 표본 산출물 id 12자>`** 를 적음. 배포 `config.yaml` 의 값은 null 로 둠 — 다른 기계의 운영자는 자기 파일럿을 보고 자기 `config.local.yaml` 에 적음(사람 결정 D2-0209 ③ 의 실제 값도 이 자리). [2026-10-24 정정: 옛 문구 「`config.yaml`(커밋 — 다른 운영자도 같은 승인을 봄)」] **비어 있거나, 그 표본이 지금 실행과 같은 입력·층·도구 판·엔진으로 만든 표본이 아니면 `--sample` 없는 실행을 도구가 거부**(`full_run_not_approved` — 무엇이 다른지와 이 표의 2·6 번 명령) |
| 7 | 전체 변환 | `pmodel run convert` — 끝나면 산출물을 `pmodel decide` 로 승인(다음 단계 정제의 입력) |

- **왜 도구가 막나(D2-0181 ①)**: spine 의 「파일럿 먼저」 알림(`pilot_missing`)은 알림뿐이고 convert 단계 게이트도 없어, 파일럿 없이 `pmodel run convert` 하면 승인 기록 없이 13만 파일이 돎. `pmodel decide` 는 **만들어진 산출물**의 승격 승인이라 「실행 전 승인」 자리가 없음. 그래서 사람이 관리하는 설정값(결정 번호 + 승인한 파일럿 표본)을 도구 precheck 가 봄(D2-0182 ②).
  - **무엇을 대조하나(D2-0182 ②·D2-0187 ①⑦)**: **지금 실행과 같은 산출물 이름** 아래 `<output>/hwp2md/<그 이름>/<id 12자>/` 가 있고, 그 resolved_config 의 `sample` 이 null 이 아니며(표본 실행 산출물 — spine 공용 판정 `is_sample_artifact`), ① 그 표본의 resolved_config `params` 에서 `sample` 과 캐시 키 밖 키(`log_level`·`num_workers`·`full_run_approval`)를 뺀 나머지가 지금 실행의 같은 값과 **모두** 같음(`input_select`·`engine`·`timeout_seconds`·`near_empty_chars`·`pilot` … — 다만 입력 참조 `raw`·`text` 는 **content_id 로만** 비교하고 `ref`·`path` 문자열은 이름표로 봄: 같은 내용을 `@v7`·`@approved` 처럼 다른 꼴로 가리켜도 같은 입력, D2-0192 ①) ② 그 표본의 `pilot` 이 null 이 아님(「층 무시」 표본은 승인 근거가 될 수 없음) ③ 도구 판(manifest 의 `contract_version`·도구 소스 digest)이 같음 ④ 엔진 정체 = **rhwp 판·커밋·탐침 digest** 가 같음(바이너리 sha256·python 판은 기록만 — 같은 커밋을 다시 빌드해도 승인이 유지되게). 하나라도 다르면 거부 — 입력이 바뀌었거나(ingest 재생성) 층·도구·엔진이 바뀐 뒤에는 그 입력으로 파일럿을 다시 돌려 다시 승인받아야 함. 승인 번호 자체가 장부에 있는지는 보지 않음(도구는 장부를 읽지 않음 — 번호는 사람이 적는 기록).
  - 이 값은 **캐시 키 밖**(넣으면 파일럿-전체 짝짓기 `pilot_missing` 이 깨지고 번호만 바꿔도 전량을 다시 변환) — 실행 기록 `logs/run_context.json` 의 `params_ignored` 한 곳에 남음(D2-0182 ③).
  - **재실행**: resolved_config 머리의 재실행 명령(`pmodel tool hwp2md convert -c resolved_config.yaml`)은 캐시 키 밖 값을 싣지 않으므로 `+full_run_approval=<값>` 을 덧붙여야 함(꼴: `pmodel tool hwp2md convert -c <resolved_config.yaml> +full_run_approval=D2-NNNN@<id 12자>` — spine 안건 §15.3).
  - **한계**: 승인 대조는 도구 precheck 가 합니다(spine §5.18.5 와 함께 — §15.3). 엔진이 있는 도구는 「같은 명령 두 번」 지름길을 타지 않아, 이미 끝난 실행도 도구가 떠서 재사용 직전 엔진 대조를 합니다.
- **「파일 몇 개만 빨리」**(층 무시 — 배선만 볼 때): `config.local.yaml` 에 `convert: {hwp_pilot: null}` 을 적고 `pmodel run convert --sample files:5` — 고른 행을 경로 sha256 순으로 앞 5 개(§11.1). 끝나면 그 줄을 지움(층이 없으면 파일럿 보고 항목의 층별 수가 비어 있음).
- **설정을 바꾸면**: `convert.hwp_pilot` 은 표본 없는 실행의 run_key 에서 빠져, 층만 바꿔도 `pmodel status` 가 전체 실행을 「낡음」으로 띄우지는 않음(§15.3). 본문에는 층 값이 그대로라 전체를 다시 돌리면 도구 캐시는 미적중. `text` 입력이 바뀌면 전체 실행 키가 바뀜.

## 1. 하는 일 · 하지 않는 일

| 한다 | 하지 않는다 |
|---|---|
| ingest 의 `raw_files` 한 산출물(원천 하나)에서 **고른 행마다 문서 하나**를 `md_docs` 로 냄(실패한 파일도 표시한 레코드로 — §5) | 스스로 바이트를 보고 형식을 판정하거나 경로를 배정(그것은 ingest — D2-0065. 임시 고르기도 ingest 가 적은 필드만 읽음 — §2.2) |
| HWP·HWPX·HML = rhwp v0.8.7, DOCX·XLSX = 도구 안의 표준 라이브러리 zip+XML 판독기(§4.2 — 외부 의존 0) | OCR(D2-0022). 그림은 자리 표시만(§3.3) |
| 원천의 **문단 경계**를 지킴 — 조판 줄바꿈(쪽 폭 때문에 생긴 줄바꿈)은 본문에 넣지 않음(§3.2) | 머리말·꼬리말·각주 **제거 판단**(따로 두기만 — 판단은 prep) |
| 표는 병합·중첩까지 잃지 않는 HTML 표 하나의 꼴(§3.3) | 표를 GFM 으로 바꾸는 정규화(prep — D2-0058 ① 과 같은 갈래) |
| 쪽 표식·쪽 지도(D2-0019), 조판 쪽이라는 표시(`page_basis = rhwp-layout`) | 같은 문서의 PDF 결과와 견주거나 고르기(prep — D2-0071 ②) |
| 파일별 시간 상한, 실패·빈 결과는 **그 문서의 표시**(§5), 손실 장부(§9.2) | 실패가 많다고 실행 전체를 실패로 판정(도구는 세고 표시만 — 판정은 사람·게이트) |

## 2. 입력과 입력 선택 규칙

### 2.1 소비하는 산출물

| 역할 | 타입 | 필수 | 권리 | 쓰는 곳 |
|---|---|---|---|---|
| `raw` | `raw_files` | 예 | 넘겨받음(`carries_rights`, 행위 `store`) | 변환할 행을 고름. 파일은 `corpus_dir` 아래 `path_on_disk`(있으면) 또는 `path` |
| `text` | `text_jsonl` | 아니오 | 넘겨받지 않음(parent 아님 — 같은 원천이라 권리도 같음. 그래서 text 산출물의 은퇴·철회는 계보로 이 산출물에 번지지 않음 — 표본 고르기에만 쓰므로 받아들임) | **표본 실행의 층별 고르기에만**(§11.2 — 첨부가 딸린 문서의 소관 기관·본문이 첨부에만 있는지를 읽음). 전체 실행에 주어져도 읽지 않음. 같은 원천의 ingest 산출물이어야 함(그 manifest 의 parents 에 `raw` 의 content_id). 고르기에만 쓰는 값 참조라 parent 로 적지 않고, content_id 는 파라미터로 resolved_config·캐시 키에 듦 |

- 한 실행 = `raw_files` 한 산출물 = `md_docs` 한 산출물(원천을 섞지 않음 — 권리가 산출물 단위, D2-0039).
- 입력 산출물의 경계 검사(`raw_files` 의 checks ∪ requires — 파일 존재·크기 대조 `entry.files_exist_size_match` 포함)를 precheck 에서 **입력에 대해 다시** 돌림(설계 §2.4).

### 2.2 입력 선택 규칙 — 설계 정본 `route` 와 임시 고르기 `ingest_format`

**사실(㉠ 2026-10-23, `output/ingest/admrul-raw/b3616bd230f4`)**: 237,239 행 전부 `triage.convert`·`triage.route` 가 null 입니다. 경로 배정(`route_assignment = by_canonical_format`)이 ingest 에서 아직 「미배정」이기 때문입니다(ingest.md §12.10). 설계대로 `route = hwp2md` 인 행만 고르면 0 건이라 hwp2md 를 시험할 길이 없고, 이 회차는 ingest 소스를 고칠 수 없습니다(소스 바이트가 기존 산출물의 캐시 키에 들어감).

그래서 **파라미터 `input_select` 하나**로 두 방식을 명시적으로 고르게 합니다. 고른 방식은 파라미터라 resolved_config 에 적히고 캐시 키에 들어가며, measure `hwp2md.selection.mode` 에도 남습니다.

| `input_select` | 고르는 행(모두 ingest 가 적은 필드만 읽음 — 바이트를 보지 않음) | 언제 |
|---|---|---|
| **`route`**(기본, 설계 정본) | `triage.convert = true` ∧ `triage.route = "hwp2md"` | ingest 가 경로 배정을 낸 뒤 |
| **`ingest_format`**(임시 고르기) | `format ∈ {hwp, hwpx, hml, docx, xlsx}` ∧ `triage.exclude_reason = null` ∧ `triage.canonical = true` | 경로 배정이 생기기 전까지만 |

- **임시 고르기의 형식 목록은 D2-0065 가 적은 정본 형식 목록 그대로**입니다(HWP·HWPX·HML·DOCX·XLSX → hwp2md). 같은 문서의 HWP·PDF 쌍에서 PDF 는 `canonical = false` 라 이 규칙에 들지 않고, pdf2md 쪽 일입니다. `format_mismatch` 표시가 붙은 행도 고릅니다(ingest 가 「옛 HWP 같은 정상 파일도 걸리므로 exclude 아님」으로 정함 — ingest.md §5.1). 그 행이 실제로 읽히는지는 엔진이 답하고, 결과는 measure `hwp2md.format_mismatch_outcomes` 에 갈라 셉니다.
- **엔진 고르기**는 두 방식 모두 행의 `format` 필드로 합니다(§4.2 표). `magic`·바이트는 보지 않습니다. HWP 이름에 HWPX 용기가 든 행처럼 이름과 용기가 다른 경우는 rhwp 가 안에서 스스로 알아봅니다(엔진의 일).
- **임시 고르기가 스스로 꺼지는 조건**: 입력에 `triage.route` 또는 `triage.convert` 가 null 이 아닌 행이 **하나라도** 있으면 `ingest_format` 은 precheck 에서 거부됩니다(오류 `input_select_obsolete` — 「입력에 경로 배정이 있으니 `route` 로」). 그래서 ingest 가 경로 배정을 내는 순간 임시 고르기로는 돌 수 없고, 같은 규칙을 두 도구가 따로 갖는 상태가 오래 남지 않습니다.
- **임시 고르기를 없애는 조건(계약에서 지우는 때)**: ① ingest 가 `route_assignment = by_canonical_format` 을 구현하고 admrul 을 다시 만든 판이 승인됨 ② 그 판으로 `route` 방식 실행이 끝까지 통과함 — 둘이 되면 다음 hwp2md 계약 판에서 `ingest_format` 값을 enum 에서 지우고 이 절을 줄입니다(옛 값을 쓰면 outdated 게이트가 안내).
- **알려진 차이(임시 고르기가 경로 배정과 다를 수 있는 곳)** — ingest 안건으로 넘김(§15.3): ① 연혁 판을 「등록만」으로 둔 행정규칙의 첨부(㉠ 고른 행 중 1,257 행 — `attached_to` 가 가리키는 문서가 text 산출물에 없음)도 임시 고르기는 고름(변환 비용 ≈ 1%, 쓸지는 prep) ② `hwtx`(2)·`xls`(39)·`doc`(1) 은 D2-0065 목록에 없어 어느 방식으로도 고르지 않음(measure `hwp2md.selection.not_selected` 에 형식별로 셈).
- **입력에서 고른 행이 0 개**면 precheck 실패(`no_rows_selected` — 방식과 그 방식으로 센 수를 함께 알림). 표본 실행도 같음.

㉠ 임시 고르기로 고르면(admrul 판 7): hwp 62,167 · hwpx 65,668 · xlsx 287 · docx 13 · hml 3 = **128,138 행**. 고르지 않는 형식 후보: hwp `response_stub` 15 · xlsx `junk_file` 1 · hwtx 2 · xls 39 · doc 1(그 밖은 pdf·json·image 등). 고른 행 중 `format_mismatch`: hwp 1,303 · hwpx 557 · xlsx 3.

## 3. 출력 — md_docs 를 hwp2md 가 채우는 법

산출 역할 `md`(pdf2md 와 같은 이름), 타입 `md_docs`, provenance `human`, parent = 입력 `raw`(권리 넘겨받음). 모양의 정본은 types.toml `[types.md_docs]`(이 회차가 정함 — pdf2md 와 한 벌). 여기는 hwp2md 가 그 칸을 **어떻게** 채우는지입니다.

### 3.1 레코드

| 칸 | hwp2md 의 값 |
|---|---|
| `id` | `"md:" + source_id[4:]`(source_id 의 앞 `raw:` 를 뗌) — 원천 경로에서 파생(순번 없음). 같은 문서의 PDF 는 경로가 달라 id 가 겹치지 않음 |
| `source_id` | 고른 raw_files 행의 `id` |
| `page_basis` | hwp·hwpx·hml = `rhwp-layout`(쪽을 맞추지 못한 문서는 `none` + flag `pages_unmapped` — §4.3), xlsx = `xlsx-sheet`(시트 하나 = 쪽 하나, label = 시트 이름), docx = `none` — **변환 실패 레코드(encrypted·conversion_timeout·conversion_error)는 형식과 무관하게 `none`**(D2-0193 ②) |
| `pages_total` | 조판 쪽 수(rhwp) · 시트 수(xlsx) · null(docx, 변환 실패, 그리고 `pages_unmapped` 문서 — §4.3) |
| `pages_excluded` | 언제나 빈 목록(hwp2md 는 쪽을 빼지 않음 — 빈 쪽도 표식을 둠) |
| `page_map[]` | `{page, label: null, start_char, end_char}`(xlsx 는 label = 시트 이름). **인쇄 쪽 번호(label)는 이 판에서 적지 않음** — 한컴 화면 쪽과 맞춘 표본 회귀 전에는 단정하지 않음(D2-0029). `source_bbox` 없음 |
| `extractor` | `{tool: "hwp2md", engine: "rhwp" \| "hwp2md-docx" \| "hwp2md-xlsx", engine_version: "v0.8.7" \| <도구 판 [tool].version>}`(DOCX·XLSX 판독기는 도구 소스 안이라 도구 판이 곧 엔진 판. rhwp 바이너리 해시는 manifest `producer.engine_versions` — §4.1) |
| `quality` | `body_chars`(공통) + `paragraphs`·`tables`·`figures`·`page_parts`·`engine_warnings`·`parts_dropped{<종류>: n}`·`pua_chars`·`replacement_chars`·`source_comment_escaped`·`control_removed`·`engine_format`(DocLang 이 거절하며 알린 형식 — `hwp3`·`hml`·`hwp5-distribution` 등, DocLang 이 받은 문서는 null. 엔진의 말을 기록만, 판정에 쓰지 않음 — D2-0187 ⑩, §5.3)·`xml_malformed_parts`(§5.2 ⑤). 변환 시간은 넣지 않음(기계마다 달라 content_id 를 흔듦 — §12.2) |
| `triage` | `{flags, exclude_reason}` — §5 |
| `failure` | 변환 실패일 때만 `{code, detail}` — §5.3 |
| `page_parts[]` | 머리말·꼬리말·쪽 번호·각주·미주(§3.3) |
| `tables[]` | 본문 안 표의 자리·격자 크기 `{n, page, start_char, end_char, rows, cols, cells, merged_cells, nested}` |
| `figures[]` | 그림 자리 표시의 자리 `{n, page, start_char, end_char}` |
| `outline[]` | hwp·hwpx·hml 만: rhwp 조문·개요 구조(`export-structure`, 방식 auto)의 마디마다 `{level, kind, marker, start_char, end_char}` — **본문 위치만**(글자를 복사하지 않음). 행정규칙의 조 단위 청킹·색인용(rhwp 검토 §2, 설계 §6.7 「행정규칙은 조문 트리를 본문으로」) |
| `blocks`·`line_ends` | 내지 않음(pdf2md 몫) |

### 3.2 본문(md) — 문단 경계와 쪽 표식

- **문단 = 원천의 문단**(HWP 문단 레코드·HWPX/HML 문단 요소·DOCX `w:p` — rhwp 경로 A 는 DocLang 의 문단 요소, §4.3). 대체 경로 B 는 예외(조판 줄바꿈이 남고 flag `layout_line_breaks`). 문단 사이는 빈 줄 하나(`\n\n`). 문단 안의 **강제 줄바꿈**(원천에 적힌 줄 나눔)은 `\n` 하나. **조판 줄바꿈은 넣지 않습니다** — ㉠ rhwp `export-markdown`·`export-text` 는 쪽 폭에서 꺾인 줄마다 `\n` 을 넣어 낱말이 잘립니다(예: 「따\n라」, 2026-10-23 행정규칙 첨부 표본). 원천이 문단 경계를 적어 두었으므로 그것을 판정자로 씁니다(휴리스틱 이음 없음 — pdf2md 처럼 줄끝 위치를 남기고 prep 이 잇는 방식을 쓰지 않는 이유).
- 글자만 공백인 빈 문단은 옮기지 않습니다(글자 손실 없음 — 수는 `quality.paragraphs` 와 함께 measure 로).
- **쪽 표식**: 쪽 k 의 내용 앞에 `<!-- page: k -->` + `\n`. 쪽이 문단 한가운데서 바뀌면 표식이 그 자리(쪽이 바뀐 글자 위치)에 끼고, **표식과 그 뒤 줄바꿈 하나를 모두 지운 문자열 = 쪽 없는 본문**입니다(types.toml md_docs 주석). 문단이 쪽을 넘는 자리는 rhwp 의 쪽 배치(문단의 줄 조각이 시작하는 글자 위치)로 정함.
- 원천 글자의 `<!--` 는 `&lt;!--` 로, **표 밖 원천 글자의 `<table`(대소문자 무관)은 `&lt;table` 로** 바꿈(표식·그림 자리 표시·변환기 표와 섞이지 않게 — 원천 글자 하나가 표 판정을 흔들어 실행 전체를 세우지 않게, D2-0187 ②). 수는 `quality.source_comment_escaped`·`quality.source_table_tag_escaped` 에. 그 밖의 원천 글자는 바꾸지 않음(NFC 만 — §3.4). 그래서 본문의 `<table`(대소문자 무관)은 언제나 변환기가 그린 표.
- **표·쪽 표식·그림 자리 표시 밖의 본문은 글자 그대로**(Markdown 이스케이프를 하지 않음 — 원천의 `*`·`<개정 2016. 3. 9>`·`|` 가 그대로 있음). 그래서 이 본문은 Markdown 으로 해석하면 안 되고, 구조는 `tables`·`figures`·`page_map` 의 글자 위치로만 읽습니다(prep 이 지킬 것 — ㉢ tool-builder 실측: rhwp 는 원천 글자 `<br>` 과 자기 칸 줄바꿈 `<br>` 을 구별하지 않음, `work/team/hwp2md/v1-port-notes.md` §2.3 을 직접 확인).
- 제목·목록 표지를 추측해 붙이지 않습니다(`#`·`-` 를 만들지 않음). 원천 글자 「1.」「①」 은 그대로. 방언 v1 정규화(헤딩·목록)는 prep(설계 §6.8).

### 3.3 형식별 구조 — 표·병합 격자·각주·머리말/꼬리말·그림

| 구조 | 본문에서의 꼴 | 따로 두는 칸 |
|---|---|---|
| **표** | 언제나 HTML `<table>` 하나 — `<tr>`·`<td>`(머리 칸은 `<th>`), 병합은 `rowspan`·`colspan`, 칸 안 문단 사이는 `<br>`, 칸 글자는 `&`·`<`·`>` 를 HTML 이스케이프, 표 안 표는 칸 안에 그대로 중첩. 표 하나가 블록 하나(앞뒤 빈 줄) | `tables[]` 에 자리와 `rows`·`cols`·`cells`·`merged_cells`·`nested`(중첩 깊이). 격자의 정본은 **경로 A = DocLang 의 OTSL 칸**(병합·중첩 보존), **경로 B = rhwp `export-tables`**(㉡ rhwp 검토 §3) — `tables[]` 의 rows·cols·cells·merged_cells·nested 는 그 엔진 격자에서 채우고, postcheck 는 다시 읽은 HTML 과 대조(D2-0187 ④). 엔진과 독립인 대조(원문 표 수, §4.4)는 measure 로 파일럿이 봄. `quality.engine_table_count` = 엔진이 센 최상위 표 수 — **`export-markdown` 은 쪽을 넘는 표를 쪽마다 통째로 다시 찍으므로**(㉢ tool-builder 실측: 142행 표 하나가 30쪽에 반복돼 본문의 약 36배, port-notes §2.3 을 직접 확인) 본문 표를 거기서 가져오지 않고, 최상위 표 수 = 엔진 표 수를 postcheck 가 대조 |
| **쪽을 넘는 표** | 쪽 표식이 표 사이에 끼지 않게, 표가 시작한 쪽에 표 전체를 둠(표 하나는 쪽 범위 하나 안) | `tables[].page` = 시작 쪽. 행이 넘어간 쪽은 이 판에서 적지 않음(설계 §6.7 「행마다 쪽」은 다음 판 — §15.5) |
| **각주·미주** | 본문에 넣지 않음. 참조 자리에도 표지를 넣지 않음 | `page_parts[]` `{page, role: footnote \| endnote, text, anchor_char}` — `anchor_char` = 경로 A 는 참조가 든 문단의 끝(DocLang 이 문단 안 자리를 주지 않음), DOCX 는 참조의 정확한 자리, 경로 B 는 가르지 못해 `page_parts` 를 비우고 flag `page_parts_mixed`(D2-0187 ⑤ — 아래 [구현 확인]) |
| **머리말·꼬리말·쪽 번호** | 본문에 넣지 않음 | `page_parts[]` role `header`·`footer`·`page_number`, 그것이 걸린 쪽마다 한 줄(반복 제거는 prep) |
| **그림** | 자리 표시 `<!-- figure: n -->`(n = 문서 안 1부터) 를 블록 하나로. **그림 바이트는 산출물에 넣지 않음**(rhwp 가 쓰는 그림 파일은 작업 디렉터리에서 지움) | `figures[]`, `quality.engine_image_count`(엔진이 센 그림 수 — 자리 표시 수와 대조) |
| **글상자·도형 안 글자** | 앵커 문단 바로 뒤 문단으로 | — |
| **수식·차트·OLE 개체** | 넣지 않음 | `quality.parts_dropped{equation, chart, ole, …}` + flag `parts_dropped` |
| **XLSX 셀** | 시트(통합 문서의 시트 순서) 하나 = 쪽 하나: 쪽 표식 `<!-- page: k label="<시트 이름>" -->` 뒤에 **값 또는 병합 칸이 하나라도 있는 행·열만으로** 지은 격자를 표 하나로 — 빈 행·빈 열은 격자에서 뺌(값은 하나도 버리지 않음, 새 문턱 없음 — 끝 열 한 칸 때문에 거대한 빈 표가 생기지 않게, D2-0201 ②), 뺀 수는 `quality.xlsx_empty_rows_dropped`·`xlsx_empty_cols_dropped`(빈 시트 = 표식만). 칸 값 = **저장된 값**(`<v>` — 수식 문자열이 아님, 저장값 없는 수식 칸은 빈 칸 + `quality.formula_without_value` 에 셈): 공유·인라인 문자열은 그 글자, 불리언 `TRUE`/`FALSE`, 오류 값은 그 글자(`#DIV/0!`), 수는 XML 에 적힌 글자 그대로, **날짜 서식 칸만** ISO 8601(내장 서식 번호 14–22·45–47, 또는 사용자 서식에 따옴표 밖 `y`·`d` 가 있는 것 — 통합 문서의 1900/1904 체계대로). 병합 칸(`mergeCells`)은 rowspan·colspan | 숨은 시트·행·열도 넣고 수를 `quality` 에 |
| **DOCX** | `word/document.xml` 의 본문 순서대로 문단(`w:p`)·표(`w:tbl` — `w:gridSpan`·`w:vMerge` 를 colspan·rowspan 으로). 쪽 개념 없음(page_basis none — 표식 0) | 머리말·꼬리말(`word/header*.xml`·`footer*.xml`)·각주·미주(`word/footnotes.xml`·`endnotes.xml`)는 `page_parts`(page = null). `anchor_char` = 본문의 `w:footnoteReference`·`w:endnoteReference` 가 있던 **정확한 자리** |

- **[구현 확인] 항목**: test-engineer 실측(㉢ `work/team/hwp2md/test-plan.md` §4 ⑤ 를 직접 확인)으로 rhwp `export-markdown`·`export-text` 는 머리말·꼬리말을 구분 표지 없이 본문 줄로 섞어 냄. 그래서 본문은 그 출력이 아니라 문단 단위 출력에서 짓고, 머리말·꼬리말·각주 글자는 rhwp 의 개체별 명령(`headers-footers` 등)으로 따로 얻어 `page_parts` 에 둡니다. **`anchor_char` 규칙(D2-0187 ⑤)**: 경로 A = 참조가 든 **문단의 끝**(DocLang 이 문단 안 자리를 주지 않음), DOCX = 참조의 정확한 자리, 경로 B = 가르지 못함(아래). **경로 B(배포용·HWP3·HML)는 머리말·꼬리말·각주·쪽 번호를 본문과 가르지 못함**(㉢ tool-builder 확인 — `export-markdown` 이 본문에 섞음): 그 문서는 `page_parts` 를 비우고 flag **`page_parts_mixed`** 를 붙임(비어도 「없음」이 아님 — prep 이 반복 줄 제거 규칙으로 다룸). 2026-10-23 표본 셋에서는 각주·머리말이 0 개였음(㉠ `rhwp explain`·`headers-footers` — 셋뿐이라 일반화하지 않음).

### 3.4 글자 규칙

- 모든 문자열 NFC(본문은 NFC 로 바꾼 **뒤에** 글자 위치를 셈 — 코드포인트).
- 제어문자: `\n`·`\t` 말고 C0·C1 제어문자와 U+FFFE·U+FFFF·짝 없는 서로게이트는 본문에 없음(옮길 때 지우고 `quality` 에 셈) — postcheck `hwp2md.control_chars`.
- 사용자 정의 영역(PUA) 글자·대체 문자(U+FFFD)는 지우지 않고 셈(`quality.pua_chars`·`replacement_chars`) — 옛한글·기호의 HWP 사용자 정의 글자를 버리지 않음. 바꿀지는 prep.

## 4. 엔진 고정과 형식별 변환

### 4.1 rhwp 판 고정

| 항목 | 값 | 출처 |
|---|---|---|
| 판 | `v0.8.7`(`rhwp --version` 이 `rhwp v0.8.7`) | ㉠ 2026-10-23, D2-0017 |
| 소스 커밋 | `1a76570e833917d15817415a53c09ad61ab3203f` | ㉡ `scripts/tools/build_rhwp.sh` |
| 빌드 | `scripts/tools/build_rhwp.sh`(이 기계에서 소스 빌드 — 시스템 glibc 를 올리지 않음). 바이너리 자리 `<work_dir>/tools/bin/rhwp` | ㉡ 스크립트 |
| 기준 바이너리 sha256 | `0edae2f2ae7a030cfc98f996c7c4b6290e65efed5bee28edeb376c4ba03a5dca` | ㉠ `sha256sum work/tools/bin/rhwp`(2026-10-23, 호스트 ubuntu22) |
| 실행 환경 glibc | 그 빌드가 요구하는 가장 높은 glibc 기호 판 = `GLIBC_2.35`, 이 서버 glibc 2.35. 공식 릴리스 바이너리는 2.39 이상을 요구해 이 서버에서 돌지 않음 | ㉠ `objdump -T` · `ldd --version`, ㉡ rhwp 검토 |

- **빌드 전제**(`scripts/tools/build_rhwp.sh`): ① **인터넷이 필요함** — Rust 설치(rustup)·소스 받기(git)·의존 crate 받기. 폐쇄망 기계는 소스 + vendored crates 를 담은 오프라인 묶음(D2-0017 의 ※, D2-0041 — **아직 없음**)이 생겨야 빌드할 수 있음 ② C 링커(`cc`)가 있어야 함(Rust 빌드가 씀) ③ sudo 불필요, 시간은 ㉡ 이 서버에서 13분 48초(rhwp 검토 「확정」 절) ④ 결과 자리: 스크립트가 pmodel.toml 의 `work_dir` 아래 `tools/bin/rhwp` 에 씀(구현 회차가 스크립트를 work_dir 을 따르게 고침 — §16).
- **다른 기계에서 빌드하면 바이너리 해시가 달라질 수 있습니다**(빌드 스크립트가 그때의 Rust 안정판을 받음). 그래서 precheck 는 해시 일치를 요구하지 않고 **행동으로** 고정합니다: ① 바이너리가 있고 실행됨(glibc 가 맞지 않으면 여기서 걸림 — `engine_cannot_run`) ② `--version` = `rhwp v0.8.7`(`engine_version_mismatch`) ③ **행동 대조** — 도구 소스에 든 합성 HWPX 탐침 파일(원천 글자 없음, `tools/hwp2md/src/` 안 — 소스 digest 에 듦)을 이 계약이 쓰는 rhwp 명령으로 돌린 출력의 sha256 이 도구 상수와 같음(`engine_probe_mismatch`). 해시가 기준과 다르면 **알림만**(「기준 빌드와 다른 빌드 — 행동 대조 통과」) 하고 manifest 에 그 해시를 적음.
- **엔진 정체 = 행동(D2-0187 ①)**: 재사용·승인 대조가 보는 엔진 정체는 **rhwp 판·커밋·탐침 digest** 셋. manifest `producer.engine_versions` 에는 바이너리 sha256·python 판도 적지만 대조하지 않음 — 같은 커밋을 다시 빌드하면 출력이 같아 같은 content_id 의 옛 manifest(옛 해시)가 남으므로, 해시를 대조하면 승인·재사용이 영영 실패함(㉢ 감사 재현 `work/team/hwp2md/audit_repro/r1_engine_change_dedupe.py`). 바이너리는 도구 소스(`[source].include`) 밖이라 바이너리 해시 자체는 derivation_key 에 들지 않습니다. 같은 셋(판·커밋·탐침)은 캐시 키 `engine_versions` 에도 들어가고, 재사용 직전에 한 번 더 대조합니다(ingest §12.6 과 같은 꼴 — §15.3). 다르면 다시 만듭니다.
- **판을 올릴 때**: 표본 회귀(같은 표본 → 같은 출력)를 거침(D2-0017). 판·커밋·탐침 digest 를 함께 바꾸고 계약 판을 올림.
- **해시를 설정으로 고정하지 않는 이유**: 같은 커밋을 다른 기계·다른 Rust 판으로 빌드하면 바이너리 해시가 달라질 수 있어, 해시 고정은 다른 기계의 운영자를 막음(이식성). 판 문자열은 흉내 낼 수 있으므로(㉢ test-plan 의 가짜 엔진) 판 + 행동 대조 둘로 막고, 실제 해시는 manifest 에 적어 사후에 가릴 수 있게 함.
- **허용 명령(닫힌 목록)**: `info`·`export-text`·`export-markdown`·`export-tables`·`export-structure`·`dump-pages`·`headers-footers`·`export-doclang`·`batch`(앞의 것들로만). 그 밖의 명령(편집·변환 저장·`mcp-serve`·서명·계보·`threat-scan` 포함)은 부르지 않음 — 원천 파일 옆에 쓰거나 다른 일을 하는 명령을 막음. rhwp 의 JSON 봉투에 든 `source`(입력 절대경로)는 산출물에 옮기지 않음.

### 4.2 형식별 엔진

| `format`(raw_files) | 엔진 | 판 | 쪽 기준 |
|---|---|---|---|
| `hwp`·`hwpx` | rhwp | v0.8.7 | `rhwp-layout` |
| `hml` | **rhwp**(이 계약이 정함 — D2-0065 의 「HML 엔진은 hwp2md 계약에서」). rhwp 가 HWPML 2.9 를 읽음(㉠ rhwp 오류 문구 「HWP 5.0, HWPX, 일부 HWP 3.0, HWPML 2.9 문서를 지원」, 표본 HML 2개 변환 성공 ㉠) | v0.8.7 | `rhwp-layout` |
| — | ㉢ port-notes §3(직접 확인): HML 후보 실제 174개(`.hml` 3 + 이름이 `.hwp` 인 HWPML 171 — ingest `format = hwp`, `magic = text`), HWPML 2.7 두 개는 rhwp 가 거부(→ `conversion_error`), 평문 1개. 모두 rhwp 로 보내고(엔진 고르기는 형식 묶음만 — §2.2) rhwp 가 알린 실제 형식은 `quality.engine_format` 에 | | |
| `docx` | `hwp2md-docx`(도구 안 판독기 — 파이썬 표준 `zipfile` + `xml.etree`/expat) | 도구 판 | `none` |
| `xlsx` | `hwp2md-xlsx`(같음) | 도구 판 | `xlsx-sheet` |

- **설계 표의 python-docx·openpyxl 을 쓰지 않음(이 회차의 결정 D2-0173 ⑪ — 설계 §4 hwp2md 행을 고침)**: ① 작업 환경에 둘 다 없고(㉠ `import docx` 실패), test-engineer 실측으로 uv 캐시의 lxml(python-docx 의 의존)은 다른 파이썬 판 바퀴뿐이라 오프라인 설치가 안 됨(㉢ `test-plan.md` §4 ⑥ 을 직접 확인) — 의존을 늘리려면 잠금 변경·네트워크가 필요 ② 대상이 적음(㉠ 임시 고르기 기준 DOCX 13·XLSX 287) ③ 두 형식 모두 zip 안 XML 이라 표준 라이브러리로 결정적으로 읽을 수 있고, 판독 코드가 도구 소스 안이라 캐시 키에 듦. XML 판독은 외부 엔티티를 풀지 않음(표준 expat 기본). HML 은 내부 DTD 엔티티를 씀(㉢ port-notes §3) — 신뢰하지 않는 XML 이므로 엔티티 증폭 방어가 있는 expat(파이썬 3.12 이상에 든 판)에서만 읽고, 무결성 확인(§5.2 ⑤)도 같은 판독기로.
- `.docm`·`.xlsm`(매크로 포함)은 형식 목록에 없음. 매크로·외부 연결은 읽지 않음.
- rhwp 는 DOCX·XLSX 를 읽지 못함(㉠ `UNSUPPORTED_FILE_FORMAT`).

### 4.3 rhwp 안의 두 경로 — 주 경로 DocLang, 대체 경로 쪽별 Markdown (설계 표의 「export-markdown」을 바꿈, D2-0173 ⑬)

**사실(㉢ data-engineer 기준선 `work/research/2026-10-23_hwp2md/BASELINE.md` §4.3 — 직접 확인; 한 건은 조율자 재현)**: `export-markdown` 을 쪽 파일 그대로 이으면 ① 쪽을 넘는 표가 걸친 쪽마다 통째로 다시 나옴(HWP5 계통 표본 글자 10.1배·표 4,208 → 23,260, HWPX 3.2배; 극단 한 파일 17만 자 → 984만 자) ② 조판 줄바꿈이 남아 낱말이 잘림(표 밖 줄 쌍의 약 14%) ③ 본문에 없는 글을 넣음(중첩 표의 `[하위 표 1-1 참조]`·굵은 제목, 그림 링크와 그림 파일). 같은 표본에서 `export-doclang`(DocLang XML)은 문단 단위(조판 줄바꿈 없음)·표 수가 원문과 같은 파일 2,505/2,517·글자 비율 1.00~1.02·PUA 보존·합계 시간 약 8배 짧음. 단 DocLang 은 **배포용 HWP·HWP 3.x·HML 을 읽지 못하고**, **조판 쪽이 없음**(명시적 쪽 나눔만).

| 경로 | 언제 | 본문·표·각주 | 쪽(page_map) |
|---|---|---|---|
| **A 주 경로** | rhwp `export-doclang` 이 그 파일을 받을 때(HWP5·HWPX 대부분) | DocLang 의 문단(`<text>`)·제목(`<heading>` — 글자만, `#` 을 만들지 않음)·표(OTSL 칸 → HTML 표, 병합·중첩 보존)·각주(`<footnote>` → `page_parts`)·머리말(`<page_header>` → `page_parts`, 걸린 쪽을 주지 않으면 page = null)·그림(`<picture>` → 자리 표시, 자원은 `--assets-dir` 로 임시 디렉터리에 받고 지움 — `<src uri>` 에 박히는 경로 문자열을 옮기지 않음) | rhwp 조판(`dump-pages` — 조판 명령 한 번)의 쪽별 문단 배치로 A 의 문단 흐름을 쪽으로 나눔. **맞추지 못한 문서**(문단 수·글자열이 맞지 않음)는 실패로 버리지 않고 `page_basis = none` + flag `pages_unmapped`(본문은 온전 — 설계 §6.7 의 「표식이 어긋나면 실패」는 쪽을 적었을 때의 규칙이고, 쪽을 적지 않은 문서는 그렇다고 표시) |
| **B 대체 경로** | rhwp 가 DocLang 을 지원하지 않는다고 답할 때(오류 코드로 — 배포용·HWP3·HML. 변환기가 바이트를 보고 고르지 않음, 엔진의 답으로 고름) | `export-markdown` 쪽 파일을 쪽 순서로 잇되 **쪽을 넘는 표는 하나로**(「앞 쪽 마지막 표 = 다음 쪽 첫 표」면 다음 쪽 것을 지움 — ㉢ 기준선: HML 은 접합 뒤 글자 비율 1.00, HWPX 1.08, 일반 HWP5 는 이 규칙으로 다 못 고침. 그래서 일반 HWP5 는 언제나 A 이고, B 에 오는 HWP5 계통은 DocLang 이 거부한 배포용뿐 — 그 몫(㉢ 약 133)은 표 반복이 남을 수 있어 `hwp2md.source_ratio` 로 드러냄, 알려진 공백), 엔진이 넣은 글(`[하위 표 … 참조]`·`**하위 표 …**`)과 그림 링크는 지우고 자리 표시로, 조판 줄바꿈은 남기고 flag `layout_line_breaks`(이음은 prep). 표는 `export-tables` 격자로 다시 그림(엔진이 그 형식의 격자를 주지 않으면 Markdown 표를 HTML 로 옮기고 `merged_cells = null`) | 쪽 파일 = 조판 쪽 그대로(`rhwp-layout`) |

- 경로는 `quality.engine_path` = `doclang` | `markdown` 로 기록하고 measure `hwp2md.engine_paths` 로 셈. ㉢ 기준선 기준 B 대상은 배포용 133·HWP3 760·HML 171 정도(전체의 1% 미만).
- DocLang 봉투의 `lossCount`(㉠ 26쪽 HWPX 하나에서 478)는 `quality.engine_loss_count` 로 적음 — 무엇을 잃었다는 것인지(서식 정보로 보임 — ㉢ 조율자)는 **[구현 확인]**: 글자 손실이면 보고 → 계약 개정.
- **누름틀(입력란)**: 현재 값은 그 자리 본문으로, 안내문(빈 칸에 회색으로 보이는 설명)은 옮기지 않음. 그 수 `quality.field_guides_dropped` 는 DocLang 이 안내 글 수를 주지 않아 **null(재지 않음)** — ㉢ tool-builder 가 rhwp 소스에서 확인(DocLang 은 누름틀의 현재 값만 남기고 안내 글을 내지 않음, `work/team/hwp2md/impl-notes.md` ②).
- **쪽 번호 줄**(쪽 번호 개체가 찍는 `- 1 -` 등)은 본문에 넣지 않고 `page_parts` role `page_number`.
- PUA 기호는 지우지 않음(§3.4) — ㉢ 기준선: export-markdown 은 일부를 빠뜨림, DocLang 은 32/32 보존.

### 4.4 원문 쪽 독립 자 — 「글자가 나오면 정상」 금지(v1 G3)

data-engineer 의 순수 함수(`scripts/research/2026-10-23_hwp2md/truth.py` — 엔진과 무관하게 HWP5 레코드·HWPX/HML·DOCX XML 에서 원문 글자·표 수를 셈)를 도구 안으로 옮겨(구현 회차 — 소스 digest 에 듦) 문서마다 `quality.source_chars`·`source_tables`(그 형식을 셀 수 없으면 null)를 적습니다. 어느 계측기를 쓸지는 **`format` 필드로만** 고르고(hwp → HWP5 레코드, hwpx → 구역 XML, hml → HWPML, docx·xlsx → 각 XML), 그 계측기가 열지 못하면 null(실제 용기를 따로 알아내지 않음 — D2-0065). 판정은 하지 않고 measure `hwp2md.source_ratio`(본문 글자 / 원문 글자의 분포와 구간별 문서 수, 표 수 일치 문서 수)로 냄 — 반복(36배)·누락을 파일럿이 봄. 「거의 빈 결과」도 원문이 짧은 것과 엔진이 놓친 것을 가르게 `hwp2md.near_empty_split` = `{source_short, source_long, source_unknown}`(원문 글자가 문턱 미만인지) — ㉢ 기준선: 결과 50자 미만 수가 원문 50자 미만 수와 거의 같음(원문 쪽 HWP5 3.9%·HWPX 4.2%).

## 5. 실패·빈 결과 판정과 격리

### 5.1 격리

- **예외의 갈래(R3 H56)**: 원천 바이트를 읽다 난 예외 = **그 문서의 표시**(`conversion_error`, code = 예외 이름), 엔진 출력을 판독하다 난 예외 = **그 문서의** `conversion_error`(code `layout_mismatch`), **도구 자체 결함**(그 밖의 파이썬 예외·엔진 프로세스 그룹을 끝내지 못함)만 실행 전체 `internal_error`(§5.3 작업 프로세스 줄).
- **파일마다 따로 띄운 하위 프로세스**(rhwp 는 별도 프로세스, DOCX·XLSX 판독기는 파일별 작업 프로세스)에서 변환하고, 한 파일의 실패·멈춤·메모리 폭주가 다른 파일에 번지지 않게 함. 작업 디렉터리는 `<work_dir>/hwp2md/<derivation_key 앞 12자>/` 아래 파일별 임시 디렉터리, 끝나면 지움. 원천 디렉터리에는 쓰지 않음(입력 읽기 전용).
- **엔진에 넘기는 이름**: 입력 파일을 파일별 임시 디렉터리에 ASCII 이름 `input.<format>`(심볼릭 링크 — 복사하지 않음)으로 두고 그것을 엔진에 줌. 엔진이 입력 이름을 따라 짓는 출력 파일 이름(NFD 이름이면 NFD — ㉢ test-plan)이 산출물에 들어갈 길을 막음. 산출물 내용은 엔진 출력 파일 **이름**에서 아무것도 가져오지 않음.
- **시간 상한**: 파일 하나에 드는 **작업 전체**(엔진 호출 + 원천·엔진 출력 판독 + 본문 짓기 — HTML 표 그리기·다시 읽기·글자 수 세기, DOCX·XLSX 판독기도 같음)의 경과 시간 ≤ 파라미터 `timeout_seconds`(D2-0192 ②)(값 = config `convert.hwp_timeout_seconds` — 시험은 config 를 덮어 1~2초로). 엔진은 새 세션(프로세스 그룹)으로 띄우고, 넘으면 **그 그룹 전체**(손자 프로세스 포함)에 SIGTERM → 도구 상수 유예 뒤 SIGKILL, 파이프를 닫고 임시 디렉터리를 지운 뒤 그 문서를 `conversion_timeout` 으로 표시(그룹이 끝나지 않으면 실행 전체를 `internal_error` 로 멈춤 — 떠도는 프로세스를 남기지 않음). ㉡ rhwp 검토: 표본 600 중 1 개가 60초를 넘음(단독 약 6분), 중앙값 0.01초.
- **명령마다 조판을 다시 함**: ㉢ tool-builder 실측(port-notes §2.2 를 직접 확인) — 475 KB·117쪽 HWPX 하나가 조판하는 명령(`info`·`export-markdown`·`export-structure`·`export-tables`)마다 29~32초, 조판하지 않는 `export-doclang` 은 0.28초. 상한은 **파일 합계**이므로 구현은 조판 명령 수를 줄여야 함(같은 파일에 조판 명령 셋이면 지금 config 상한을 넘음). 파일럿이 상한 근처 파일 수(`timing.over_half_timeout`)를 보고하고, 상한 값을 바꿀지는 사람(config).
- 엔진의 경고(예: ㉠ rhwp 가 표준 오류로 내는 `LAYOUT_OVERFLOW…`)는 실패가 아님 — `quality.engine_warnings` 에 수, flag `engine_warning`.

### 5.2 판정(문서마다 하나 — 앞의 것이 붙으면 뒤는 보지 않음)

| 순서 | `exclude_reason` | 판정자 |
|---|---|---|
| 1 | `encrypted` | 엔진이 암호·DRM 보호라고 알림(rhwp 오류 코드 — ㉠ `DRM_PROTECTED`, 암호 문서 코드는 구현이 rhwp 소스에서 닫힌 목록으로). **DOCX·XLSX 판독기가 zip 을 열지 못했을 때만 DRM 판별용으로 `rhwp info` 를 한 번 부르고**(DRM 판정은 조판 전에 끝나 0초대 — ㉢ data-engineer ㉠, 파일 시간 상한 안), `DRM_PROTECTED` 면 이것(묶음 `locked`), 아니면 3 의 `conversion_error`(묶음 `broken`) — 변환기가 바이트를 보지 않고 엔진의 답으로(㉠ `.xlsx` 이름의 Fasoo DRM 용기를 rhwp 가 알아봄, D2-0201 ①) |
| 2 | `conversion_timeout` | §5.1 시간 상한 |
| 3 | `conversion_error` | 엔진 종료 코드 ≠ 0(code = rhwp 오류 코드), 판독기 예외(code = 예외 이름), 종료 코드 0 인데 출력이 없음(code `engine_no_output` — 빈 결과와 가름), 또는 엔진 출력이 이 계약의 모양으로 옮겨지지 않음(code `layout_mismatch` — 쪽 배치와 문단이 맞지 않음, 설계 §6.7 「표식이 어긋나면 그 문서를 실패로」) |
| 4 | `near_empty` | `quality.body_chars` < 파라미터 `near_empty_chars`(값 = config `convert.hwp_near_empty_chars`) |
| — | 없음(null) | 그 밖 |

- **⑤ 부분 결과(flag `partial_result`, 제외 아님)** — 확인 대상은 **`format` 필드로만** 고름(`hwpx` → zip 안 구역 XML, `hml` → 문서 XML). 그 용기로 열리지 않으면(예: 이름은 hwpx 인데 OLE — ㉢ 감사 셈 556) 확인을 건너뛰고 `quality.integrity_check = skipped` 로 셈(변환기가 실제 용기를 판정하지 않음). 그 밖의 형식은 `not_applicable`: ㉢ test-engineer 실측(`test-plan.md` §4 ④ 를 직접 확인) — rhwp 는 구역 XML 이 깨진 HWPX 에서 **종료 코드 0 으로 부분 출력을 내고 끝 문장을 조용히 버림**. 그래서 HWPX(zip 안 `Contents/section*.xml`)와 HML(문서 XML)은 변환 전에 표준 expat 로 **잘 짜인 XML 인지** 봅니다(형식 판정이 아니라 원천 무결성 확인 — 경로·엔진 고르기에 쓰지 않음). 깨진 부분이 있으면 엔진 결과는 그대로 두고 flag `partial_result` + `quality.xml_malformed_parts` = 깨진 부분 이름 목록. HWP5(OLE)는 이 확인이 없음(엔진만 믿음 — 알려진 공백). 판정 순서표의 사유와 함께 붙을 수 있음.
- **표시만 합니다**: 레코드는 남고(문서 수 = 고른 행 수), 쓸지는 prep 이 정합니다. 같은 문서의 PDF 는 ingest 가 처음부터 pdf2md 에도 배정해 두므로 prep 이 고를 수 있습니다(D2-0071 ②) — hwp2md 는 PDF 결과를 보지 않습니다.
- `near_empty` 는 본문을 지우지 않습니다(짧은 본문 그대로). `body_chars` 에는 그림 자리 표시·쪽 표식·표 태그가 들지 않고, 머리말·꼬리말·각주는 본문 밖(`page_parts`)이라 처음부터 들지 않음 — 머리말만 있는 빈 서식이 「비지 않음」으로 세지지 않게. ㉡ rhwp 검토는 50자 미만을 「거의 빈 결과」로 세어 HWP 3.3%·HWPX 2.3% 였고 이미지로만 된 서식으로 추정했습니다. 그 셈은 rhwp 출력 길이였고 이 계약의 `body_chars` 는 **공백·표식·자리 표시·표 태그를 뺀 글자**라 같은 문턱에서 비율이 다를 수 있음 — 파일럿에서 다시 잼(§11.2). **정상인 짧은 문서도 걸림 — ㉢ port-notes §2.3: 「[별지 제6호 서식] 삭제 <2022.7.21.>」(28자). 표시일 뿐이라 prep 이 「삭제」 꼴을 따로 가를 수 있음(파일럿이 near_empty 문서의 꼴을 셈). 문턱 값은 사람이 정할 포함 기준이라 config 키로 두고 열린 결정 Q2-111 ①** 으로 올림(추천 50).

### 5.3 실패 기록 `failure`

- `code` = rhwp 오류 코드(표준 오류의 `오류코드: <CODE>` — ㉠ `DRM_PROTECTED`·`UNSUPPORTED_FILE_FORMAT`), 코드가 없으면 `rhwp_exit_<n>`; python 라이브러리는 예외 클래스 이름; 시간 초과는 `timeout`.
- `detail` = 엔진 메시지 첫 줄, NFC, 200자 이하, **절대경로를 지움**(입력 경로는 `<corpus>/<상대경로>` 로 바꿈 — §12.1).
- **작업 프로세스(D2-0187 ⑧)**: 파일 하나를 맡은 작업 프로세스가 결과 없이 끝나면 — 부모가 안전 상한으로 죽인 경우만 `conversion_timeout`(code `timeout`), 신호로 죽은 경우(메모리 폭주로 커널이 죽인 것 포함)는 `conversion_error`(code `worker_signal_<n>`). **작업 프로세스 안의 파이썬 예외(도구 결함)와 엔진 프로세스 그룹을 끝내지 못한 경우는 그 문서의 표시가 아니라 실행 전체 `internal_error`**(traceback 을 status.json 에) — 도구 결함을 「원천이 깨짐」 칸으로 세지 않게.
- **실패 묶음**(운영자 대응표 §10): 도구 상수인 닫힌 대응표 `code → 묶음`(`locked`·`broken`·`unsupported_or_broken`·`unsupported_version`·`timeout`·`tool_mismatch`·`other`)으로 measure `hwp2md.failure_groups` 에 셈(레코드에는 싣지 않음 — code 로 다시 셀 수 있음).
- **`quality.engine_format`**(D2-0187 ⑩) = DocLang 이 거절하며 알린 형식(`hwp3`·`hml`·`hwp5-distribution` 등), DocLang 이 받은 문서는 null. **rhwp `info` 는 HWP 류 경로에서 부르지 않음** — 조판을 해 큰 파일에서 상한을 먹음(D2-0193 ①). **단 하나의 예외는 DOCX·XLSX 판독기가 zip 을 열지 못했을 때의 DRM 판별 한 번**(§5.2 판정표 1, D2-0201 ①).
- **조판이 상한에 걸릴 때(D2-0193 ①)**: 경로 A 의 본문(DocLang)이 파일 상한 안에 끝났는데 쪽 배치용 조판 명령(`dump-pages`·쪽을 넘는 문단용 `export-text`)이 상한 시각까지 끝나지 않으면, 조판 쪽 프로세스 그룹만 끝내고 본문은 살려 `page_basis = none` + flag `pages_unmapped` + `quality.pages_unmapped_reason = layout_timeout` 으로 냄(쪽을 맞추지 못한 문서와 같은 갈래 — 그때는 `layout_mismatch`). 새 문턱 값은 두지 않음 — 조판 몫은 파일 상한에서 본문 뒤 남은 시간. 본문이 상한 안에 끝나지 못하면 지금처럼 `conversion_timeout`. 경로 B 는 본문 자체가 조판 출력이라 이 예외가 없음. ㉢ data-engineer 파일럿 점검(`work/research/2026-10-23_hwp2md/check_6de404408abf/`): 1.9 MB HWPX 하나가 DocLang 2.7초·조판 명령 각 300초 초과.

## 6. 파라미터(계약 판 1)

pydantic 모델(`pmodel_hwp2md.params:ConvertParams`, `extra = "forbid"`, `frozen = True`, 중첩도 forbid)의 문안. tool.toml `[parameters]` 는 이 모델에서 생성합니다(손으로 고치지 않음).

| 이름 | 꼴 | 필수·기본 | 값의 출처 | 뜻 |
|---|---|---|---|---|
| `raw` | `{ref, content_id, path}` | 필수 | spine(레시피 `consumes.raw`) | 입력 raw_files. `path` 는 `<output>/…` 자리표시(spine §5.3) |
| `text` | `{ref, content_id, path}` \| null | null | spine(`consumes.text`) | §2.1 — 표본 실행 + `pilot` 층이 `text.`·`text_rule.` 필드를 쓸 때만 읽음 |
| `input_select` | enum `route` \| `ingest_format` | `route` | config `convert.hwp_input_select`(임시 고르기 기간 `ingest_format` — 사람 값이 아니라 배선 값. 레시피 run 에는 고정 값 자리가 없어 config 에 둠, 경로 배정이 생기면 키를 지움) | §2.2 |
| `engine` | enum `rhwp` | 필수 | config `convert.hwp_engine` | HWP 류 엔진(이 판은 rhwp 만) |
| `timeout_seconds` | int ≥ 1 | 필수 | config `convert.hwp_timeout_seconds` | §5.1 |
| `near_empty_chars` | int ≥ 0 | 필수 | config `convert.hwp_near_empty_chars`(새 키, Q2-111 ①) | §5.2 |
| `sample` | `{files: int ≥ 1}` \| `{fraction: 0 < p ≤ 1}` \| null | null | spine(`--sample`) | §11.1 |
| `pilot` | `{strata: [{name: str, count: int ≥ 0, where: [{field: str, values: [str ≥ 1개]}], order: sha256 \| size_desc}] ≥ 1개}` \| null | null | config `convert.hwp_pilot`(새 키, Q2-111 ②) | 표본 실행의 표집 규칙(§11.2). `sample = null` 이면 읽지 않음. 표본 없는 실행의 run_key 에서는 빠짐(§15.3 E3)이라 층 값만 바꿔도 단계가 「낡음」으로 뜨지는 않음. 본문에는 그대로라, 층을 바꾼 뒤 전체를 다시 돌리면 도구 캐시는 미적중 |
| `full_run_approval` | str `D2-NNNN@<12 hex>`(꼴 `^D2-[0-9]{4}@[0-9a-f]{12}$`) \| null | null | config `convert.hwp_full_run_approval`(사람이 적는 승인 결정 번호 + 승인한 파일럿 표본 산출물 id — 이 기계의 값은 `config.local.yaml`, 배포 config 는 null) | 표본 실행이 아닌데 null 이거나 표본 대조가 맞지 않으면 precheck 거부(§0 — D2-0181 ①·D2-0182 ②). `cache_ignore`(산출물 정체에 들지 않음), 값은 `logs/run_context.json` 의 `params_ignored` 에만 |
| `log_level` | enum `debug` \| `info` \| `warning` | `info` | — | `cache_ignore` |
| `num_workers` | int ≥ 0 | 0(자동) | — | 파일 간 병렬 수. 결과와 무관(`cache_ignore`) |

`input_select` 의 구현 값(`implemented`)은 둘 다, `engine` 은 `rhwp` 만.

## 7. 시작 전 검사(precheck)

설계 §2.4 ①~⑧. 목록의 정본은 tool.toml `[precheck].items`.

| 항목 | 내용 | 실패 오류 |
|---|---|---|
| `params.outdated` | 없어진·바뀐 키 거부(spine) | `param_invalid` |
| `params.schema` | ConvertParams 검증 | `param_invalid` |
| `params.implemented` | `input_select`·`engine` 이 이 판에서 구현된 값 | `param_value_not_implemented` |
| `params.sample_shape` | `sample` 꼴(ingest §12.4 와 같은 규칙) | `param_invalid` |
| `params.full_run_approved` | 표본 실행이 아니면 `full_run_approval` 이 있고 그 파일럿 표본이 지금 실행과 같은 입력(raw·text 는 content_id 로 비교)·파라미터·층·도구 판·엔진으로 만든 표본(§0, D2-0192 ①) | `full_run_not_approved` |
| `params.pilot_shape` | 층 이름 유일, `field` 가 `raw.`·`text.`·`text_rule.` 로 시작, `text.`·`text_rule.` 필드를 쓰면 `text` 입력이 있어야 함(꼴 위반 = `param_invalid`). 표본 실행이면 `sample.files` = 층 몫의 합이고 `fraction` 아님(어기면 `pilot_sample_mismatch` — 문구에 맞는 명령) | `param_invalid` · `pilot_sample_mismatch` |
| `inputs.manifest` | `raw`(·`text`) 의 manifest 가 읽히고 타입이 `raw_files`(·`text_jsonl`), content_id 가 파라미터와 같음 | `input_missing` |
| `inputs.not_sample` | 표본 산출물을 전체 실행의 입력으로 쓰지 않음(spine 공용 판정) | `input_is_sample` |
| `inputs.boundary_recheck` | 입력 raw_files 의 types 경계 검사(checks ∪ requires) 전수 — 파일 존재·크기 대조 포함 | `input_invalid` |
| `inputs.text_pairing` | `text` 가 있으면 그 manifest parents 에 `raw` 의 content_id | `input_invalid` |
| `inputs.selection` | §2.2 의 방식으로 고른 행 ≥ 1. `ingest_format` 인데 route·convert 가 적힌 행이 있으면 거부 | `no_rows_selected` · `input_select_obsolete` |
| `rights.store_allowed` | 입력 rights.store ∈ {allow, poc_only} | `rights_store_denied` |
| `upstream.revoked` | 입력과 그 조상에 철회 사건 없음(spine 해석 ④ 와 같은 규칙 — 도구 단독 실행에서도) | `upstream_revoked` |
| `env.paths_known` | corpus_dir·output_dir·work_dir 를 모두 앎(pmodel.toml 또는 spine 이 넘긴 값) | `paths_unknown` |
| `env.engine_present` | `<work_dir>/tools/bin/rhwp` 가 있고 실행 권한 | `engine_missing` |
| `env.engine_runs` | `rhwp --version` 이 0 으로 끝남(glibc·동적 라이브러리 문제를 여기서) | `engine_cannot_run` |
| `env.engine_version` | 출력이 `rhwp v0.8.7` | `engine_version_mismatch` |
| `env.engine_probe` | §4.1 행동 대조 | `engine_probe_mismatch` |
| `env.python_deps` | zstandard 를 불러옴(DOCX·XLSX 판독기는 표준 라이브러리 — 의존 없음) | `env_missing_dependency` |
| `env.offline` | 네트워크 없이 돎(알림 항목) | — |
| `env.disk_free` | 출력 여유 ≥ 고른 파일 크기 합 × 도구 상수, 작업 디렉터리 여유 ≥ 가장 큰 파일 × 도구 상수 | `disk_full` |
| `env.work_dir_writable` | `<work_dir>/hwp2md/` 에 임시 디렉터리를 만들 수 있음 | `output_not_writable` |
| `output.dir_writable` | 출력에 `_tmp-<uuid>` 를 만들 수 있음 | `output_not_writable` |
| `output.by_key` | 같은 derivation_key 의 완성본이 있고 **엔진 정체(rhwp 판·커밋·탐침 digest)가 같으면** 재사용, partial 이 있으면 재개 | `artifact_check_failed`(재사용하려던 완성본이 manifest 와 다름) |

해당 없음: `edges`(토크나이저·대화 형식 무관).

## 8. 사후 검사(postcheck)

통과한 산출물만 manifest 를 씁니다. 목록의 정본은 tool.toml `[[produces]].postcheck`.

- **types.toml `md_docs` 의 checks ∪ requires**(이름 그대로): `layout.documents_shards`·`jsonl.parse_utf8`·`record.required_fields`·`record.id_unique`·`record.order_by_id`·`text.nfc`·`page.markers_match_map`·`page.map_offsets_in_range`·`page.basis_present`.
- **도구 고유**:

| 검사 | 내용 |
|---|---|
| `hwp2md.selection_recheck` | **디스크에 쓴** resolved_config 의 `input_select`·`sample`·`pilot` 와 parent raw_files(·text)를 다시 읽어 고르기를 독립으로 다시 해(precheck 가 고른 목록을 재사용하지 않음), 레코드의 `source_id` 집합 = 고른 행 집합(빠짐·남음 0) |
| `hwp2md.ledger_closure` | §9.2 보존식 + 칸 = 같은 산출물의 다른 measure |
| `hwp2md.engine_dispatch` | 레코드마다 `extractor.engine`·`engine_version`·`page_basis` 가 그 행 `format` 의 §4.2 표 값 — 예외 둘: flag `pages_unmapped` 이면 `page_basis = none`(그 flag 는 rhwp 문서에만), 변환 실패 레코드(encrypted·conversion_timeout·conversion_error)는 `page_basis = none`(D2-0193 ②) |
| `hwp2md.exclusion_consistent` | §5 규칙: 실패 셋이면 `md = ""`·page_map 빈 목록·`failure` 있음, `near_empty` 면 `body_chars < near_empty_chars`, 표시 없음이면 `body_chars ≥ near_empty_chars`, `exclude_reason` 이 있으면 같은 이름이 flags 에 |
| `hwp2md.body_chars_recount` | `quality.body_chars` 를 본문에서 다시 셈(표식·자리 표시·표 태그·공백을 뺀 코드포인트 수) |
| `hwp2md.tables_shape` | 최상위 표 수 = `quality.engine_table_count`(쪽 반복 표를 잡음 — 경로 A 는 같은 DocLang 판독이라 직렬화 대조, 독립 대조는 §4.4 measure), 본문의 최상위 `<table`(대소문자 무관 — 원천 글자는 이스케이프되어 있음)마다 `tables[]` 하나, 각 범위가 `<table` 로 시작해 짝이 맞는 `</table>` 로 끝나는 HTML 표 하나이고, 그 표를 다시 읽은 격자 크기(rows·cols·cells·merged_cells·nested)가 칸 값과 같음, 본문의 최상위 `<table` 수 = `tables` 길이, 범위가 한 쪽 범위 안 |
| `hwp2md.figures_shape` | 본문의 `<!-- figure: n -->` 수 = `figures` 길이 = `quality.engine_image_count`, n 이 1부터 빈틈없이, 자리가 칸 값과 같음 |
| `hwp2md.page_parts_shape` | `page_parts[].role` 이 닫힌 목록, `page` 가 page_map 의 쪽(page_basis none 이면 null), `anchor_char` 가 각주·미주에만 |
| `hwp2md.control_chars` | 본문·칸 글자에 `\n`·`\t` 밖의 C0·C1 제어문자, U+FFFE·U+FFFF, 짝 없는 서로게이트 없음 |
| `hwp2md.no_absolute_paths` | **검사하는 파일(정확한 목록)**: `documents/shard_*.jsonl.zst`(레코드 전부 — `failure.detail` 포함), `resolved_config.yaml`, `measures.json`, `logs/` 아래 도구가 쓰는 파일 전부(`measures_meaning.json`·파일별 시간표·엔진 경고 기록). **빼는 파일**: `logs/run_context.json`(spine 규약상 절대경로 `paths.*.path` 와 명령 줄 `argv` 를 담는 실행 문맥 — content_id 밖, 설계 §6.6, D2-0182 ①), `manifest.json`(postcheck 뒤에 씀). 검사 내용(D2-0187 ②): **모든 대상 파일**에 `corpus_dir`·`output_dir`·`work_dir`·임시 디렉터리의 실제 절대경로 문자열이 없음, 그리고 **본문 밖 값**(`failure.detail`·`resolved_config.yaml`·`measures.json`·`logs/` 파일)에만 `/DATA/` 가 없음 — 본문(`md`)·`page_parts` 글자는 원천 사실이라 `/DATA/` 바늘을 대지 않음(원천 URL 속 `/DATA/` 하나가 실행 전체를 세우던 결함). ㉢ rhwp 의 표준 출력·JSON 봉투(`source`·`outputDir`)에 절대경로가 들어감(㉠ 2026-10-23 확인) — 그대로 옮기지 않음. 도구가 쓰는 status.json 의 메시지도 같은 규칙(검사는 postcheck 밖 — 단위 시험) |
| `artifact.measures_present` · `artifact.resolved_config` · `artifact.files_listed` | 공통(모든 도구) |

## 9. measures 와 손실 장부

이름 접두는 `hwp2md.`(도구 이름). **null = 재지 않음**(닫힌 경우: `sample`·`extrapolated_full` ⇔ 표본 실행이 아님). dict 측정은 잰 경우 빈 dict 가 「쟀는데 없음」. 정본은 tool.toml `[measures]` 줄 주석.

### 9.1 목록

| measure | 뜻 |
|---|---|
| `hwp2md.selection` | `{mode, rows_in, selected, selected_by_format{<format>: n}, not_selected{<사유>: n}}` — 사유: `format_not_routed`(형식 목록 밖 — 임시 고르기)·`not_routed_here`(route ≠ hwp2md 또는 convert ≠ true — route 모드)·`raw_excluded`(exclude_reason 있음)·`noncanonical` |
| `hwp2md.documents_by_format` | 형식별 `{selected, ok, encrypted, conversion_timeout, conversion_error, near_empty}` |
| `hwp2md.exclude_reason_counts` | 사유별 문서 수 |
| `hwp2md.failure_codes` | `failure.code` 별 수 |
| `hwp2md.failure_groups` | 운영자 묶음(§10 표) 별 수 — 도구 상수 대응표로 code 를 묶음(D2-0187 ⑨) |
| `hwp2md.format_mismatch_outcomes` | `format_mismatch` 행을 `<format>/<magic>` 별로 `{selected, ok, failed}` |
| `hwp2md.near_empty_rate` | 형식별 near_empty / 고른 수 |
| `hwp2md.success_rate` | 형식별 (제외 사유가 없는 문서) / 고른 수 — **flag(`partial_result`·`pages_unmapped`·`layout_line_breaks`·`engine_warning`·`parts_dropped`)가 붙은 문서도 성공에 듦**, flag 별 수는 `{flagged: {<flag>: n}}` 로 함께 |
| `hwp2md.body_chars` | 표시 없는 문서의 `{sum, p50, p90, p99, max}` |
| `hwp2md.pages` | `{total, by_basis{<page_basis>: n}, docs_with_page_break_inside_paragraph}` |
| `hwp2md.tables` | `{docs_with_tables, tables, cells, merged_tables, nested_tables, multi_page_tables}` |
| `hwp2md.figures` | 그림 자리 표시 수 |
| `hwp2md.page_parts` | role 별 수 |
| `hwp2md.parts_dropped` | 종류별 수 |
| `hwp2md.char_issues` | `{nfc_changed_docs, control_removed, pua_chars, replacement_chars, source_comment_escaped, source_table_tag_escaped}` |
| `hwp2md.empty_paragraphs_dropped` | §3.2 빈 문단 수 |
| `hwp2md.engine_warnings` | 엔진 경고가 있었던 문서 수 |
| `hwp2md.partial_results` | flag `partial_result` 문서 수(형식별) |
| `hwp2md.engine_paths` | rhwp 경로별(`doclang`·`markdown`) 문서 수, `layout_line_breaks` 수, `pages_unmapped` = 사유별 `{layout_timeout: n, layout_mismatch: n}`(D2-0193 ④) |
| `hwp2md.source_ratio` | §4.4 — 본문/원문 글자 비율 `{p1, p50, p99, buckets{<0.5, 0.5–0.9, 0.9–1.1, 1.1–2, ≥2}: n}`·표 수 일치 문서 수·원문을 셀 수 없던 문서 수 |
| `hwp2md.near_empty_split` | near_empty 를 원문이 짧은 것·긴 것·모름으로 |
| `hwp2md.timing` | 파일당 변환 시간 `{p50, p90, p99, max, over_half_timeout}`(초) — `over_half_timeout` = 상한의 절반을 넘긴 파일 수(기계 차이로 결과가 갈릴 수 있는 파일 — §12.2) |
| `hwp2md.ledger` | §9.2 |
| `hwp2md.sample` | 표본 실행만: `{mode, value, rows_eligible, bytes_eligible, rows_sampled, bytes_sampled, byte_ratio, by_stratum{…}}` |
| `hwp2md.extrapolated_full` | 표본 실행만: `{basis: "bytes_linear", wall_seconds, peak_rss_mb}` |
| `hwp2md.wall_seconds` · `hwp2md.peak_rss_mb` | **실행 전체**(precheck 시작부터 실행 안 postcheck 를 마치고 커밋하기 직전까지)의 경과 초와 최대 메모리 MB — 메모리는 작업 프로세스·엔진 하위 프로세스를 포함한 최대(D2-0192 ③). spine 외삽 대조의 짝(spine §4 R7) |

### 9.2 손실 장부 `hwp2md.ledger`

```text
{rows_in, rows_not_selected{<사유>: n}, rows_sampled_out, rows_selected,
 documents_emitted, documents_ok, documents_excluded{encrypted, conversion_timeout, conversion_error, near_empty}}
```

보존식(`hwp2md.ledger_closure`): ① `rows_in = Σ rows_not_selected + rows_sampled_out + rows_selected` ② `rows_selected = documents_emitted`(문서 1 = 행 1) ③ `documents_emitted = documents_ok + Σ documents_excluded` ④ 칸 = `selection`·`exclude_reason_counts`·실제 레코드 수. 이 장부가 원천 × 단계 수지(분석 C2)의 hwp2md 고리이고, prep 이 다음 고리로 읽습니다.

## 10. 오류

메시지 = 「무엇이 / 왜 / 어떻게(recovery)」. 끝 코드: precheck 실패 2, 실행·postcheck 실패 1. 정본(문구)은 tool.toml `[errors]`.

| 이름 | 갈래 | 끝 | 언제 |
|---|---|---|---|
| `param_invalid` | config | 2 | 스키마 밖·없어진 키·`pilot` 꼴 |
| `pilot_sample_mismatch` | config | 2 | 파일럿 층이 있는데 `--sample files:<N>` 의 N ≠ 층 몫의 합, 또는 `fraction` — 문구에 `--sample files:<층 합>` 과 「층 무시」 길(§0) |
| `full_run_not_approved` | human | 2 | `--sample` 없는 실행인데 승인 표시(`convert.hwp_full_run_approval`)가 비었거나, 적힌 파일럿 표본이 없거나 지금 실행과 입력·층·도구 판·엔진이 다름 — 문구에 무엇이 다른지·파일럿 명령·승인 적는 자리 |
| `param_value_not_implemented` | config | 2 | 이 판에 없는 값 |
| `input_missing` | input | 2 | 입력 manifest 없음·타입 다름 |
| `input_is_sample` | input | 2 | spine 공용 문구 그대로 |
| `input_invalid` | input | 2 | 입력 raw_files 가 경계 검사를 못 넘음(파일이 corpus 에 없거나 크기 다름 포함), text 짝 불일치 |
| `no_rows_selected` | input | 2 | 고른 행 0 |
| `input_select_obsolete` | config | 2 | 임시 고르기인데 입력에 경로 배정이 있음 — 운영자: `config.local.yaml` 에 `convert: {hwp_input_select: route}`, 배포판 관리자: config 의 그 키와 recipe 의 그 줄을 함께 지움 |
| `rights_store_denied` | rights | 2 | 입력 권리가 보관을 막음 |
| `upstream_revoked` | rights | 2 | 입력·조상 철회 |
| `engine_missing` | environment | 2 | rhwp 바이너리 없음 → 빌드 스크립트(§4.1 「빌드 전제」) |
| `engine_cannot_run` | environment | 2 | 실행 안 됨(glibc 등) → 이 기계에서 빌드 |
| `engine_version_mismatch` | environment | 2 | 판이 다름 |
| `engine_probe_mismatch` | environment | 2 | 같은 판인데 행동이 다름 |
| `env_missing_dependency` | environment | 2 | zstandard |
| `disk_full` | resource | 2 | 여유 부족 |
| `output_not_writable` | environment | 2 | 출력·작업 디렉터리에 못 씀 |
| `paths_unknown` | environment | 2 | corpus_dir·output_dir·work_dir 를 모름(precheck `env.paths_known`) |
| `postcheck_failed` | contract | 1 | 새 산출물이 계약 검사를 못 넘음 |
| `artifact_check_failed` | contract | 1 | 이미 있는 산출물이 검사를 못 넘음 |
| `internal_error` | bug | 1 | 예상 못 한 예외 |

**실패 코드 → 운영자가 할 일**(문서마다의 `failure.code`, measure `hwp2md.failure_codes` 를 묶어 봄 — 파일 하나의 실패라 실행은 성공):

| 묶음(measure `hwp2md.failure_groups` 의 키) | 코드 | 뜻 | 다음 행동 |
|---|---|---|---|
| 잠긴 파일 `locked` | `DRM_PROTECTED`(→ `encrypted`) | 문서 보안(DRM)·암호로 잠김 | 없음(원본을 잠금 해제해 다시 받아야 — 수집 문제). 같은 문서의 PDF 가 있으면 정제 단계가 그쪽을 고름 |
| 깨진 파일 `broken` | `rhwp_exit_1`(문서 구조가 깨짐 — 코드 없이 끝남)·`EMPTY_FILE`·`BadZipFile`·`OSError`·`engine_no_output` | 파일이 잘렸거나 손상(㉢ 기준선: 깨진 zip 4건은 크기가 4 KiB 배수 — 잘린 내려받기로 보임) | 원천을 다시 받는 수집 회차 안건으로(이 도구는 고치지 않음) |
| 지원 안 됨 또는 깨짐 `unsupported_or_broken` | `UNSUPPORTED_FILE_FORMAT` | 엔진이 형식을 알아보지 못함 — 평문·다른 형식만이 아니라 **잘린 HWPX 도 이 코드**로 옴(㉢ UX 점검) | 건수와 문서 id 를 보고. 원천 크기가 비정상이면 다시 받기, 아니면 다른 엔진 검토(다음 판) |
| 지원 안 되는 옛 판 `unsupported_version` | HWPML 2.7 거부(rhwp 가 코드 없이 문구로 — 구현이 그 문구를 이 코드로 적음) | 엔진이 그 판을 읽지 못함 | 없음 — 건수만 보고 |
| 시간 초과 `timeout` | `timeout`(→ `conversion_timeout`) | 파일 하나의 엔진 시간이 상한을 넘음 | 건수가 많으면 상한 값(config `convert.hwp_timeout_seconds`)을 사람이 정함 |
| 도구·엔진 불일치 `tool_mismatch` | `layout_mismatch`·`worker_signal_<n>` | 엔진 출력이 이 계약 모양으로 옮겨지지 않음, 또는 작업 프로세스가 신호로 죽음(메모리 등) | 도구 결함일 수 있음 — 건수와 문서 id 를 붙여 도구 관리자에게 |
| 그 밖 `other` | 대응표에 없는 rhwp 코드 | — | 도구 관리자에게(대응표에 더함) |

**파일 하나의 변환 실패는 오류가 아닙니다**(그 문서의 표시 — §5). 실패율이 높아도 실행은 성공으로 끝나고, 판단은 measures 를 본 사람·게이트가 합니다.

## 11. 표본 실행과 파일럿 표본

### 11.1 `--sample` (공통 규칙)

- spine 의 `--sample files:<N>|fraction:<p>` 가 파라미터 `sample` 로 옴. `--limit` 은 받지 않음(파라미터에 없음 → spine 이 `sample_not_supported` 꼴로 거부).
- **고르는 법(결정적)**: §2.2 로 고른 행을 **NFC `path` 의 sha256(UTF-8) 오름차순**으로 줄 세우고 앞에서 N 개(`fraction` 이면 `ceil(p × 고른 수)`, 최소 1) — ingest §12.4 와 같은 규칙(내용을 읽지 않고 고름, 기계와 무관).
- `pilot` 이 있으면 위 대신 §11.2 의 층별 고르기. 층 안의 순서는 같은 sha256 순.
- 같은 검사(precheck·postcheck 전부 — 모집단 = 고른 표본). 장부의 `rows_sampled_out` 칸이 고르지 않은 행을 셈.
- 표본 산출물은 승격되지 않고, 전체 실행의 입력이 되지 않음(spine §5.4). status 는 `status.sample.json`.
- `hwp2md.extrapolated_full` = 표본의 시간·메모리를 `1 / byte_ratio` 배(시간만 늘림, 메모리는 표본 값 그대로 — 파일별 프로세스라 문서 수에 비례하는 자료 구조가 없음).

### 11.2 파일럿 표본(지시서 3번 — 행정규칙 첨부, 경찰청·해경 우선, HWP·HWPX 각 50 정도)

`pilot = {strata: [...]}` 이 있으면(표본 실행에서만) §11.1 의 앞 N 개 대신 **층 목록**으로 고릅니다. 규칙은 data-engineer 의 표본 틀(`scripts/research/2026-10-23_hwp2md/s2_pilot_frame.py` 의 `select_frame` — sha256 오름차순, 시드 없음; 결과 `work/research/2026-10-23_hwp2md/pilot_frame.jsonl`)과 같은 꼴로 맞췄습니다(다른 곳은 아래 「틀과 다른 점」).

- 층 하나 = `{name, count, where: [{field, values}], order: sha256 | size_desc}`(`order` 를 적지 않으면 `sha256`). `where` 는 모두 만족(AND). `field` 는 ① `raw.<필드>`(그 raw_files 행 — 예 `raw.format`·`raw.magic`, ingest 가 적은 값) 또는 ② `text.<점 경로>`(행의 `attached_to` 가 가리키는 문서 중 **하나라도** 만족 — 예 `text.metadata.src.소관부처명`) 또는 ③ `text_rule.<점 경로>`(`attached_to` 문서**와 그 id 에 `:` 로 이어 붙은 하위 문서**(별표·부칙 등) 가운데 하나라도 만족 — 예 `text_rule.metadata.triage.exclude_reason`). 값은 **원천 문자열 그대로** 비교. `raw.` 의 점 경로도 받음(예 `raw.origin.subtype`).
- **③ 이 있는 까닭과 근사(D2-0184)**: 「본문이 첨부에만」(`body_in_attachment`) 문서의 대부분은 규칙 본문이 아니라 **별표 문서**(id `<본문 id>:annex:…`)라 ② 로는 보이지 않음(조율자 ㉠: ② 로는 경찰 ∩ 첨부 의존 층이 0 건). raw 첨부 행과 별표 문서를 1:1 로 잇는 키는 ingest 산출에 없음(raw 행 = 경로·`origin.subtype`, 별표 문서 = `별표키`·`별표구분` — 원천 JSON 의 별표 파일 링크를 다시 읽지 않는 한 못 이음). 그래서 ③ 은 **규칙 단위 근사**: 그 규칙에 본문이 첨부에만 있는 문서가 하나라도 있으면 그 규칙의 첨부 전부가 해당 — 빈 별표와 무관한 같은 규칙의 첨부까지 드는 넓은 쪽 오차. ㉠ 근사로 잡히는 고른 행(HWP·OLE 기준): 규칙 단위 8,118 · 그중 소관부처 경찰청·해양경찰청 34(admrul 판 7, 2026-10-23). 정확한 1:1 은 ingest 안건(§15.3 ⑥).
- 고르기: 층을 목록 순서대로 — 층마다 아직 뽑히지 않은 고른 행 가운데 `where` 를 만족하는 것을 `order` 순(`sha256` = 파일 sha256 오름차순, `size_desc` = 크기 내림차순, 같으면 sha256)으로 `count` 개. **모자라면 모자란 수를 다음 층의 count 에 더함**(앞 층이 비어도 형식 몫이 유지되게 — 틀의 「A+B=20」). **같은 sha256 은 틀 전체에서 한 번만**(먼저 뽑힌 층).
- 표본 수 = 층 몫의 합. `--sample files:N` 의 N 이 그 합과 다르면 precheck 가 층 합을 알려 주고 멈춤(`pilot_sample_mismatch` — 조용히 고치지 않음). `fraction` 은 pilot 과 함께 쓸 수 없음.
- `hwp2md.sample.by_stratum` = 층마다 `{count, picked, spilled_to_next}`. 외삽(`extrapolated_full`)은 바이트 비율로만 내고, 층별 성공률을 함께 내 「틀은 치우친 표본」임을 보고서에 적음.
- **추천 층(Q2-111 ②)** — 정본은 config `convert.hwp_pilot`(층·몫을 여기 옮기지 않음). 꼴: 형식(hwp·ole / hwpx·zip)마다 경찰청·해양경찰청 ∩ 본문이 첨부에만 → 경찰청·해양경찰청 → 본문이 첨부에만 → 나머지, 그리고 특수 형식 덤(확장자·내용 불일치 넷, DRM 후보, hml, docx, xlsx, 가장 큰 파일). `--sample files:<층 몫의 합>`. 이유: 경찰 첨부 품질, 본문이 첨부에만 있는 규칙(그 본문을 얻는 유일한 길), 특수 형식의 실패 모양을 한 번에 봄.
- **틀과 다른 점**: 틀은 앞 바이트로 실제 형식(HWP3·HML·DRM)을 갈랐지만 이 도구는 바이트를 보지 않으므로 ingest 의 `magic` 으로만 가름 — `hwp/unknown` 은 HWP3(㉢ 기준선 760)와 DRM 일부가 섞이고, DRM 6 을 모두 고르지는 못함(칸별 수만 대조). ㉢ 기준선(직접 확인): 경찰청 「본문이 첨부에만」 문서는 16(규칙 4), 해경 0 — 「경찰청·해경 우선」과 「첨부 의존 우선」은 거의 겹치지 않는 두 기준이라 층을 나눔.
- ㉠ 경찰 층의 크기(admrul 판 7, 소관부처명이 정확히 「경찰청」·「해양경찰청」인 문서에 딸린 고른 행): hwp 2,618 · hwpx 1,545.
- **파일럿이 보고할 것**(멈춤 지점 — 원칙 10): 형식·층별 성공률, `near_empty` 비율과 원문이 짧은 몫(`near_empty_split`), 실패 코드, 경로 A/B 수와 `pages_unmapped`, 표 보존(엔진 표 수·원문 표 수 대조, 병합·중첩), 원문 대비 글자 비율 분포, 쪽 표식 대조, 시간(p50·p99·최대·상한 절반 초과), 전체 외삽(시간·메모리), `format_mismatch` 결과. 사람 확인용으로 문서 몇 개를 여는 길은 도구가 줌(개발 명령 `show <id>` — 표본 파일을 저장소에 두지 않음).

## 12. 이식성 · 결정성 · 캐시 키

### 12.1 이식성

- 입력 파일 자리는 언제나 **`corpus_dir` + raw_files 의 상대경로**(`path_on_disk` 가 있으면 그것). `/DATA/raw-data` 등 절대경로를 코드·파라미터·산출물에 두지 않음. `corpus_dir`·`output_dir`·`work_dir` 은 pmodel.toml(또는 spine 이 넘기는 env)에서.
- 엔진 바이너리도 `<work_dir>/tools/bin/rhwp` 로만 찾음(경로를 설정에 두지 않음). 다른 기계는 `scripts/tools/build_rhwp.sh` 로 그 기계에서 빌드.
- 산출물에 절대경로 없음(postcheck `hwp2md.no_absolute_paths`) — 엔진 메시지·JSON 봉투의 입력 경로를 옮기지 않거나 `<corpus>/…` 로 바꿈.

### 12.2 결정성

- `determinism = "deterministic"`: 같은 입력·파라미터·소스·엔진 → 같은 content_id. 샤드 경계·문서 순서는 id 순 + 도구 상수(파일 간 병렬 수와 무관 — `num_workers` 는 캐시 키 밖).
- **예외 하나 — 시간 초과**: 상한 근처에서 끝나는 파일은 기계 속도에 따라 `conversion_timeout` 여부가 갈릴 수 있습니다. 그래서 `hwp2md.timing.over_half_timeout`(상한 절반을 넘긴 파일 수)을 언제나 내고, 재현성 시험은 이 값이 0 인 표본으로 합니다. 0 이 아닌 실행의 재현성 주장은 그 파일들을 빼고 함.
- **[구현 확인] 글꼴 의존**: rhwp 조판(`dump-pages`)이 글자 폭을 재려고 시스템 글꼴을 읽는지 확인 — 읽는다면 기계마다 쪽 나눔이 달라져 content_id 가 갈림. 그 경우 글꼴을 판 고정 자원으로 두거나(행동 대조 탐침에 쪽 나눔을 넣어 걸리게) 계약을 고침(실측은 tool-builder).
- 시각·호스트·pid·변환 시간은 레코드에 넣지 않음 — 파일별 시간은 `logs/` 의 시간표(content_id 밖)와 measure `hwp2md.timing` 에만.

### 12.3 캐시 키

derivation_key = 설계 §6.3 의 성분(params_hash·소스 digest·contract_version·resolved_config sha256·parents content_id)에 엔진 정체(판·커밋·탐침)를 `engine_versions` 로 더한 것. 바이너리 해시·파이썬 판은 키 밖이고, 재사용 직전에 판·커밋·탐침을 한 번 더 대조합니다(§4.1·§15.3).

## 13. 선행 연구 비교

정본 조사: [`docs/research/2026-10-22_related-work-by-stage.md`](../research/2026-10-22_related-work-by-stage.md) §1(정제 — 변환은 별도 절이 없음), PDF 쪽 비교는 [`2026-10-23_mineru-optimization.md`](../research/2026-10-23_mineru-optimization.md)(Docling·Marker·olmOCR), HWP 후보 비교는 [`2026-10-15_rhwp-review.md`](../research/2026-10-15_rhwp-review.md) §5.

| 가장 가까운 것 | 같은 점 | 다른 점 |
|---|---|---|
| Docling(문서 → Markdown/구조 JSON, DOCX·XLSX·PDF 를 한 형식으로 — FinePDFs 가 텍스트층 경로로 채택, ㉡ mineru 조사) | 여러 형식을 한 중간 형식으로, 표 구조·쪽 출처를 남김 | HWP·HWPX·HML 을 다루지 않음 [기억 — 재확인 필요]. 우리는 원천 문단 경계를 판정자로 쓰고(조판 줄 휴리스틱 없음), 실패를 지우지 않고 문서마다 표시, 손실 장부로 수지를 닫음 |
| pyhwp·hwp5txt·LibreOffice 변환(rhwp 검토 §5) | HWP 글자 추출 | HWP5 만·유지보수 멈춤·이 서버에 없음(㉡ 검토 — 실측하지 않음). rhwp 는 HWPX·HML·표 격자·조문 트리를 줌 |
| Dolma·FineWeb 의 문서 변환 단계(관련 연구 §1) | 원천별 변환 뒤 정제·dedup | 웹 HTML 이 아니라 행정규칙 첨부(별표·서식) — 표가 본문의 큰 몫 |

- **선행 연구 없음 — 우리가 처음 재는 값**: 한국어 행정규칙 첨부(HWP·HWPX)의 변환 성공률·빈 결과율·표 보존을 공개 비교한 자료는 찾지 못함(관련 연구 §1 「한국어 행정규칙·별표 정제의 공개 선례는 찾지 못했다」와 같은 범위 — 이번 회차는 네트워크 없이 새로 찾지 않음).
- **보고 항목(논문)**: 형식별 고른 수·성공·실패 사유별 수(손실 장부), 빈 결과 문턱과 그 비율, 표 보존(표·병합·중첩 수, 격자 대조), 쪽 표식 대조 통과율, 파일당 시간 분포, 엔진 판·커밋·행동 대조 digest. **주장 범위**: 「공개 HWP 변환기로 한국어 행정규칙 첨부를 어디까지 옮길 수 있나」의 측정(데이터 카드 수준). 변환 방법 자체는 기여로 내세우지 않음.

## 14. v1 에서 가져온 것 / 버린 것 / 이유

재료: tool-builder 선독 `work/team/hwp2md/v1-port-notes.md` §1(작업 영역 — git 제외라 링크하지 않음)(D2-0054 — v1 `/DATA/dsm.tar` 를 풀지 않고 읽음). **v1 에는 HWP·HWPX·HML·DOCX 변환기가 없었음**(그 메모 §1 — 변환 코드 0). 가져올 것은 XLSX 한 함수와 「추출됐다 = 정상 아님」 계열 사고들.

| 가져온 것 | 이 계약의 자리 | 이유 |
|---|---|---|
| G1 XLSX 를 dimension 선언을 믿는 방식으로 읽으면 오류 없이 1칸만 나옴 | 판독기는 시트 XML 의 칸(`<c>`)을 직접 읽음(선언된 범위를 믿지 않음), 칸 수는 `quality` 에 | 조용한 누락 |
| G2 시트마다 경계, 빈 행·폭 맞춤 | 시트 = 쪽(`xlsx-sheet`, label = 시트 이름), 표는 HTML 이라 폭 맞춤 대신 colspan | 시트 경계를 인용·쪽 판정에 씀 |
| G3 「글자가 나오면 정상」 금지 | 엔진 표 수·그림 수와 대조(`tables_shape`·`figures_shape`), HWPX·HML 무결성 확인(§5.2 ⑤) | 깨진 결과의 통과 |
| G4·G5·G6 뺀 것을 뺐다고 적음, 0 의 종류를 가름, 격리와 제외를 섞지 않음 | 손실 장부(§9.2)·실패 사유 넷·`failure.code`·`parts_dropped` | 수지 대사 |
| G8 판정자는 원천 필드 먼저 | 문단 경계 = 원천 문단(§3.2), 별표·서식 판정은 하지 않음(ingest `origin.subtype` 그대로) | 휴리스틱 오분류 |
| G9 엔진은 계약이 정적으로 고름 | `format` 묶음 → 엔진(§4.2), 실제 형식은 엔진이 알아봄 | 런타임 판별 금지 |
| G10 같은 바이트 두 번 | 문서는 raw 행마다(중복 표시는 ingest `dup_group` — 대표 고르기는 prep) | 보존 ID 전 대표 금지 |
| G11 마크업 몫은 토큰으로 | 표가 HTML 이라 마크업이 많음 → 파일럿이 표 태그 몫을 보고(정규화는 prep) | 학습 본문의 문법 오염 |

| 버린 것 | 이유 |
|---|---|
| B1 모든 원천을 한 597 KB 파일에서 | 도구 독립(설계 §2.3) — 형식별 판독기 |
| B2 공용 계약의 트랙 지정 | 경로는 ingest, 값은 config |
| B3 전역 설정 캐시 | pydantic 파라미터 + resolved_config |
| B4 XLSX 를 보조 트랙으로만 | 첨부 XLSX 는 그 자체로 문서 |
| B5 칸 값 `str(c)` | 날짜 repr·`1.0` — 저장값 글자 그대로 + 날짜 서식만 ISO(§3.3) |
| B6 칸 전체 일괄 이스케이프(v1 에서 이중 이스케이프 사고) | HTML 표 칸만 한 번 이스케이프, 본문은 글자 그대로(§3.2) |
| B7 v1 단계 상태 전이·`stats.json` | spine manifest·measures·status.json |

## 15. 이 회차의 결정 · 열린 결정 · 다른 도구 안건

### 15.1 설계 범위 안의 결정(장부 D2-0173)

① 입력 선택: 파라미터 `input_select = route | ingest_format`, 임시 고르기는 ingest 가 적은 필드만 읽고 입력에 경로 배정이 생기면 스스로 거부(§2.2) ② md_docs 모양(types.toml — 본문·쪽 지도를 레코드 안에, `page_basis` 넷, 실패도 표시한 레코드, 선택 필드) ③ HML 엔진 = rhwp(D2-0065 가 이 계약에 맡긴 것) ④ 문단 경계 = 원천 문단, 조판 줄바꿈 없음 ⑤ 표 = 언제나 HTML 표 하나의 꼴(병합·중첩 보존, GFM 정규화는 prep) ⑥ 각주·머리말·꼬리말은 `page_parts` 로 따로 ⑦ 엔진 고정은 판·커밋 + 행동 대조(바이너리 해시는 기준 값으로 적고 알림만), 엔진 정체는 재사용 직전 대조 ⑧ 실패·빈 결과의 판정 순서와 표시(§5.2), 파일별 프로세스 격리 ⑨ 표본 실행·파일럿 층별 고르기(§11) ⑩ 레코드에 기계마다 다른 값(변환 시간)을 넣지 않음 ⑪ DOCX·XLSX 는 표준 라이브러리 판독기(설계 표의 python-docx·openpyxl 을 바꿈 — 오프라인 설치 불가·대상 300 건, §4.2) ⑫ HWPX·HML 의 XML 무결성 확인과 `partial_result` 표시(§5.2 ⑤), 시간 초과 때 프로세스 그룹 전체 종료, 엔진에는 ASCII 임시 이름(§5.1) ⑬ rhwp 주 경로 = DocLang, 대체 경로 = 쪽별 Markdown(배포용·HWP3·HML), 쪽을 맞추지 못하면 `pages_unmapped`(§4.3) ⑭ 원문 쪽 독립 자로 원문 글자·표 수 기록(§4.4).

### 15.2 열린 결정(사람) — Q2-111

① 「거의 빈 결과」 문턱 `convert.hwp_near_empty_chars` ② 파일럿 표본 층 `convert.hwp_pilot`(추천값과 이유는 open.md 와 config 주석 — 여기 옮기지 않음). [`docs/decisions/open.md`](../decisions/open.md).

**Q2-116·Q2-117(사람 보고 대기 두 건 — D2-0182 ⑥)**: Q2-116 = 임시 고르기(§2.2)를 전체 실행에도 쓰는 것(사람 결정 D2-0065 「변환 경로가 자기 이름인 행만」의 예외), Q2-117 = 쪽을 맞추지 못한 문서를 실패가 아니라 「쪽 정보 없음」(`pages_unmapped`)으로 남기는 것(사람 지시 D2-0019 「표식 수 = 원본 쪽수」 검사의 해석, §4.3). 둘 다 파일럿 보고 때 전체 변환 승인과 함께 묻습니다 — 전체 변환을 승인하면 두 예외를 사실상 받아들이는 셈이라.

### 15.3 다른 도구 안건(이 회차는 고치지 않음)

- **ingest(게시판 8번에 덧붙임)**: ① `route_assignment = by_canonical_format` 구현 — 들어오면 hwp2md 임시 고르기 은퇴(§2.2) ② 연혁 판 「등록만」 행정규칙의 첨부를 배정할지(㉠ 1,257 행) ③ `hwtx`·`xls`·`doc` 의 경로(지금 어느 변환기에도 배정 안 됨, ㉠ 42 행) ④ `encrypted` 표시(rhwp 가 DRM 보호를 알아봄 — ㉠ `.xlsx` 이름의 Fasoo DRM 용기) ⑤ 메타데이터 관련성 등급(`relevance_meta`)이 생기면 파일럿 우선 층을 text 입력 대신 그 필드로 ⑥ raw 별표 첨부 행에 그 별표 문서를 가리키는 키(예 `별표키`) — 있으면 파일럿 층의 「본문이 첨부에만」을 규칙 단위 근사(`text_rule.`) 대신 1:1 로(D2-0184).
- **spine(게시판 25번에 덧붙임 — ⑦~⑩)**: ⓪ 실행 전 사람 승인 장치는 spine §5.18.5 와 도구 precheck 가 함께 봄. ① 엔진 정체는 resolved_config 본문에 넣지 않음(D2-0229). 캐시 키 `engine_versions` 에는 행동(rhwp 판·커밋·탐침)만 넣고, `[engines]` 도구는 「같은 명령 두 번」 지름길을 타지 않아 §4.1 의 재사용 직전 대조가 `pmodel run` 에서도 돈다(spine.md §5.18.6 E1·E2). ② `pilot` 은 표본 없는 실행의 run_key 에서만 빠짐(`[run].sample_only_params`, E3) — 본문에는 그대로라 층 값을 바꾼 뒤 전체를 다시 돌리면 도구 캐시만 미적중.
- **공용 시험 기준(spine·사람 몫 — 이 회차에 못 고침)**: `packages/pmodel-testing` 의 `md_docs_oracle` 이 `body_chars` 를 옛 정의(`<table>…</table>` 최단 일치로 표 전체를 지움)로 셈 — types.toml md_docs 의 공용 정의(최상위 표 범위 `tables[]` 안의 표 태그만 뺌, D2-0187 ⑥)로 맞춰야 함(R3 H45).
- **prep(계약 없음)**: md_docs 를 읽을 때 HTML 표 → GFM 정규화, `page_parts` 제거 판단, HWP·PDF 쌍 고르기, `near_empty` 문서와 PDF 짝.

### 15.4 남은 일(다른 계약)

- **serve·eval 계약 안건**: 쪽 기준 넷(`pdf-physical`·`rhwp-layout`·`xlsx-sheet`·`none`)과 flag 셋(`pages_unmapped`·`layout_line_breaks`·`partial_result`)을 일선 경찰관이 읽는 인용 문구로 바꾸는 표(예: 「한글 조판 기준 3쪽(한컴 화면과 다를 수 있음)」·「시트 '차량'」·「쪽 정보 없음」) — 인용을 만드는 쪽(serve·eval retrieve)의 계약이 정함.
- **승인 번호 꼴(사람 몫 후보 — 메모)**: 승인 값은 `D2-` + 네 자리로 고정이라 다른 기관이 자기 결정 번호 체계를 쓸 수 없음. 기관 운영 묶음(설계 §6.6.1)을 지을 때 꼴을 넓힐지 사람에게 올릴 후보.
- **pdf2md 와 키 표기 통일(제안만)**: 배선 값 키의 머리 표지(「바꾸지 않음 — 배선 값」)와 「읽는 쪽」 주석 꼴을 두 변환기 config 키에 같게 — pdf2md 쪽 키는 이 회차에 건드리지 않음.

### 15.5 다음 판으로 미룸

- 쪽을 넘는 표의 행별 쪽(설계 §6.7) — 이 판은 시작 쪽만.
- 인쇄 쪽 번호 label — 한컴 화면 쪽과 맞춘 표본 회귀 뒤.

## 16. 구현자가 알아야 할 것

- **measures 뜻 사본**: ingest 선례대로 `logs/measures_meaning.json` = tool.toml `[measures]` 줄 주석의 기계적 사본(content_id 밖) — 운영자가 measures.json 을 읽을 때 씀(§0).
- **자리**: `tools/hwp2md/{tool.toml, pyproject.toml(version 0.1.0), README.md, src/pmodel_hwp2md/{__init__, __main__, cli, params, checks, toolspec, …}.py}`, 루트 `pyproject.toml` workspace members 에 `tools/hwp2md`. 지금 `tools/hwp2md/tests/` 만 있어 구조 검사(`scripts/ci/check_structure.py`)가 이미 실패 중(㉠ 2026-10-23).
- **tool.toml**: `tools/hwp2md/tool.toml` 이 계약 선언. `[parameters]` 는 모델에서 생성(`python -m pmodel_hwp2md toolspec --write`) — 손으로 고치지 않음.
- **명령**: `convert`(산출물), 개발 명령 `postcheck`·`toolspec`·`show`. `show` 의 꼴 = `python -m pmodel_hwp2md show artifact=<도구/이름/id12> doc=<문서 id> [out=<출력 루트>]`(구현 그대로, §0).
- **실행 안 postcheck(D2-0187 ③)**: 커밋 전에 임시 디렉터리에 **쓴 파일을 다시 읽어** types 검사 전부(`layout.documents_shards`·`jsonl.parse_utf8` 포함)·도구 고유 검사·`artifact.measures_present`·`artifact.resolved_config` 를 돌림(메모리의 레코드로 대신하지 않음). `artifact.files_listed` 만 manifest 를 쓴 뒤라 실행 안에서는 못 돌고, 개발 명령 `postcheck` 와 재사용 직전 대조에서 돎.
- **승인 표시**: 파라미터 `full_run_approval`(cache_ignore, 꼴 `D2-NNNN@<12 hex>`) — 표본 실행이 아닌데 null 이거나 §0 의 표본 대조가 맞지 않으면 precheck `params.full_run_approved` 가 `full_run_not_approved` 로 거부, 값은 `logs/run_context.json` 의 `params_ignored` 에만(`logs/approval.json` 은 쓰지 않음 — D2-0182 ②③).
- **시험 빈틈의 답(D2-0182 ⑤)**: ① 안 고른 사유가 겹치면 형식 → 제외 → 정본 아님 순서로 첫 사유 하나(구현 `select.py` 그대로) ② `tables[]`: `rows` = 최상위 행 수, `cols` = 병합을 펼친 격자 폭, `cells` = 최상위 칸(`td`·`th`) 수(중첩 표 칸 제외), `merged_cells` = rowspan 또는 colspan > 1 인 최상위 칸 수(엔진이 병합을 주지 않으면 null), `nested` = 칸 안 표의 최대 중첩 깊이(없으면 0) ③ `body_chars`: 표 범위 안에서는 표 태그(`<table>`·`<tr>`·`<td …>`·`<th …>`·`<caption>`·`<br>` 와 닫는 태그)만 빼고 HTML 이스케이프는 쓰인 대로 셈(`&lt;` = 4글자), 표 밖 원천 글자 `<br>` 은 그대로 셈 ④ `success_rate.flagged` = 최상위 한 벌(제외 사유가 없는 문서의 flag 별 수 — 형식별 아님) ⑤ manifest `producer.engine_versions` 키 = `rhwp`·`rhwp_commit`·`rhwp_sha256`·`rhwp_probe`·`python` ⑥ 엔진이 정상 종료한 뒤에도 그 프로세스 그룹에 남은 프로세스는 SIGKILL 로 끝내고 `logs/` 경고 기록에 셈 ⑦ 개발 명령 `python -m pmodel_hwp2md postcheck --artifact <dir> [--corpus-dir <dir>] [--out <dir>]` — 실패면 끝 코드 1·`artifact_check_failed`, 표준 오류에 실패한 검사 이름과 문제를 줄마다 ⑧ `paths_unknown` 의 precheck 항목 이름 = `env.paths_known` ⑨ 음성 대조가 불가능한 항목: `params.implemented`(지금 enum 값이 모두 구현됨 — 「시험 불가」, 값이 늘면 음성 대조), `env.offline`(알림 항목 — 실패하지 않음). `env.disk_free` 는 단위 시험에서 여유 계산 함수를 바꿔 끼워 음성 대조(환경 변수 손잡이를 두지 않음)
- **생산자별 표시 부분집합(H34 — 메모)**: hwp2md 는 pdf2md 전용 표시(`ocr_only`·`prior_ocr_only`·`text_stripped`, 쪽 부속 `figure_text`·`formula_text`·`unplaced`)를 내지 않음 — 공용 목록 안의 생산자별 허용 부분집합을 시험 하나로 묶기를 test-engineer 에게 제안(검사 이름은 늘리지 않음).
- **빌드 스크립트**: `scripts/tools/build_rhwp.sh` 가 pmodel.toml `work_dir` 을 따르게(지금 저장소 `work/` 고정 — §4.1 빌드 전제 ④). `[run] protocol = 1`(spine 실행 규약 — spine.md §5.4).
- **파라미터**: §6. **오류 이름**: §10. **measure 이름**: §9.1. **postcheck 이름**: §8.
- **엔진 호출 단서(규범 아님)**: 문단 글자는 rhwp 의 문단 단위 출력(`export-doclang` 은 문단마다 한 요소 — ㉠, 쪽 정보 없음)에서, 문단의 쪽 나눔은 `dump-pages --json` 의 쪽별 항목(`paraIndex`·`kind = fullParagraph | partialParagraph | table`·줄 조각의 `textStart`)에서 얻을 수 있어 보임(㉠ 26쪽 HWPX 한 개로 본 모양 — 대응을 시험으로 고정할 것). `export-markdown` 의 줄바꿈은 조판 줄이라 그대로 쓰지 않음.
- **합성 fixture 와 탐침**: 표(병합·중첩)·각주·머리말·빈 문서·깨진 파일·시간 초과·DRM 흉내·HML·DOCX·XLSX 를 합성으로(원천 문장 없음). HWPX 는 zip+XML 이라 합성 가능. 행동 대조 탐침 파일은 `src/` 안(소스 digest 에 들게).
- **의존**: 새 파이썬 의존 없음(DOCX·XLSX 는 표준 라이브러리 판독기 — §4.2). zstandard 만.
- **가짜 엔진으로 시험하는 법**: 엔진 자리는 `<work_dir>/tools/bin/rhwp` 하나(설정·파라미터로 열지 않음 — 기계마다 다른 경로·해시를 공용 설정에 두지 않음). 시험은 `work_dir` 을 임시 디렉터리로 주고 거기에 가짜 엔진을 둠. 가짜 엔진이 판 문자열을 흉내 내도 **행동 대조 탐침**(§4.1 ③)이 막음 — 탐침을 통과하는 가짜(시험용)는 시험이 일부러 만든 것만.


---

## 입력·출력 양식(D2-0282 ③ — ingest.md §22.8 틀, 2026-10-31)

> 처음 보는 사람이 산출물을 열어 보고 검사하는 길. 예시 줄은 이 도구의 **합성 fixture**(지어낸 글 — 실제 원천·평가 글 아님)를 돌린 산출물의 한 줄이고, 긴 값은 `…` 로 줄였습니다.

### 산출물 디렉터리 그림

```
output/hwp2md/<이름>/<id 12자>/
├── manifest.json        (마지막에 씀)
├── measures.json
├── resolved_config.yaml
├── documents/shard_000000.jsonl.zst   (md_docs — 한 줄 = 한글·워드 문서 하나)
└── logs/ (content_id 밖)
    ├── run_context.json · measures_meaning.json
    └── engine_warnings.tsv · timing.tsv
<run_dir>/status.json (표본이면 status.sample.json) — 산출물 경로는 출력 루트 기준 상대경로 hwp2md/<이름>/<id 12자>
```

### 산출물 종류마다 예시 한 줄

**`md_docs`(`documents/shard_*.jsonl.zst`) — 변환한 문서 하나(본문 Markdown·쪽 지도·개요·표·그림 위치)**

```json
{"extractor": {"engine": "rhwp", "engine_version": "v0.8.7", "tool": "hwp2md"}, "figures": [{"end_char": 282, "n": 1, "page": 1, "start_char": 264}], "id": "md:synthsrc/files/hwpx/basic.hwpx", "md": "<!-- page: 1 -->\n가상 운영 지침 제9901호\n\n제1조(목적) 이 지침은 시험용으로 지어낸 문장…", "outline": [{"end_char": 242, "kind": "조", "level": 5, "marker": "제1조", "start_char": 34}, {"end_char": 284, "kind": "조", "level": 5, "marker": "제2조", "start_char": 242}], "page_basis": "rhwp-layout", "page_map": [{"end_char": 306, "label": null, "page": 1, "start_char": 17}], "page_parts": [{"page": null, "role": "header", "text": "머리말 가상 문구"}, {"page": null, "role": "footer", "text": "꼬리말 가상 문구"}], "pages_excluded": [], "pages_total": 1, "quality": {"body_chars": 106, "control_removed": 0, "empty_paragraphs_dropped": 0, "engine_format": null, "engine_image_count": 1, "engine_loss_count": 14, "engine_path": "doclang", "engine_table_count": 1, "engine_warnings": 0, "field_guides_dropped": null, "figures": 1, "integrity_check": "checked", "multi_page_tables": 0, "nfc_changed": false, "page_parts": 3, "pages_unmapped_reason": null, "paragraphs": 4, "parts_dropped": {}, "pua_chars": 0, "replacement_chars": 0, "source_chars": 130, "source_comment_escaped": 0, "source_table_tag_escaped": 0, "source_tables": 1, "tables": 1, "xml_malformed_parts": []}, "source_id": "raw:synthsrc/files/hwpx/basic.hwpx", "tables": [{"cells": 7, "cols": 3, "end_char": 240, "merged_cells": 2, "n": 1, "nested": 0, "page": 1, "rows": 3, "start_char": 80}], "triage": {"exclude_reason": null, "flags": []}}
```

> 예시의 `figures`·`outline`·`page_parts`·`tables` 칸은 그 문서에 그 요소가 있을 때만 나타납니다(없으면 키가 없음).

### 검사 명령

```
uv run --offline python -m pmodel_hwp2md postcheck --artifact output/hwp2md/<이름>/<id 12자>   # 산출물 단독 재검사
pmodel show <산출물>                                                                           # 산출물 요약(spine)
```

### 표본 꼴 표

표본 꼴은 `--sample files:<N>`(층 고르기 포함)이고 파일럿 → 승인 순서는 이 문서 0절을 따릅니다.
