# prep — 정제(`clean`) — 계약 판 1(세로 한 줄 몫) · 판 2 초안(§17)

> 설계 [`architecture.md`](../design/architecture.md) §4(prep 행)·§5.4·§6.1·§6.7·§6.8, 결정 D2-0024(띄어쓰기 보정)·D2-0029(채널별 쪽 역할 규칙)·D2-0031(split-aware)·D2-0034(PII 결정적 마스킹)·D2-0058 ①(괘선 표 정규화는 prep)·D2-0061 ⑤(QA 정제)·D2-0177(이 회차)·D2-0247(별표 서식 학습 제외). 공통 규약은 [`docs/design/vertical-slice.md`](../design/vertical-slice.md)(「공통 §A…」).
>
> **정본의 갈래**: `tools/prep/tool.toml`(구현됨 — 처음 초안은 §10), types.toml `clean_text_jsonl`(판 1 이 [enums]·labels.pii 를 정함). 값은 config `clean.*`.
>
> **상태(2026-10-23 계약 되돌림 3회차 뒤)**: 계약 판 1 — **구현됨**(`tools/prep/`, 이 문서 끝의 구현 절), 합성 fixture 시험 `tests/vslice/`, 실제 원천 표본 실행(파일럿) 전. 바뀐 결정은 `docs/design/vertical-slice.md` §A12.1·§A12.2.

> **계약 판 2(2026-11-02, 사람 결정 D2-0323·D2-0325·D2-0327 — 정제 설계 회차 2 초안·회차 3 고침·회차 4 확정 문안, 구현 전)**: 일반 정제 — 39원천·변환 결과 수용, 위생 차단 게이트, 원천별 꼴 규칙, 쪽·표, 원천을 가로지르는 중복·평가 문항 겹침(명령 `cross`), 스트리밍. **§17** 이 정본이고 §1~§16 과 겹치면 §17 이 이깁니다. 아래 「대기 안건」 두 절과 §1 머리의 대기 안건은 §17 로 옮겨 닫힘(115 해설 → §17.4 `commentary_from_qa`, v0.1 관계 → §17.1.4, 경찰 문서 정제 몫 ①~⑦ → §17.23 C-4~C-10, 옛 열린 물음 Q2-132 ①②③ → §17.7·§17.10 — Q2-132 는 닫힘(①② D2-0287 ②, ③ D2-0323 ⑩), ③ 의 남은 몫 「생각 구간을 학습에 넣을지」는 열린 결정 Q2-141).

> **판 2 일부(2026-10-25, H6 앞 정리 회차 — D2-0231, 계약 문안만 — 구현은 다음 회차)**: **외삽 고정 몫**만(§16). 규칙·산출물 바이트는 바뀌지 않으므로 `contract_version` 은 **1 그대로**(measures 만 바뀜). 겹치는 곳은 §16 이 이깁니다.

## 1. 하는 일 — 세로 한 줄 몫(판 1)과 뒤로

> **대기 안건(일반 분야 정제를 짤 때 — 2026-10-29, 사람 결정 D2-0258 (3) 미정 → 옛 열린 물음 Q2-132, 2026-11-02 닫힘 — 남은 몫은 Q2-141)**: ① 평가 문항–학습 자료 겹침 공통 검사(prep 측정·표시 + mix 제거, 생성 산출물 포함) ② ingest 판 12 표식분(`prompt_redacted`·`think_truncated`·oasst2 셋 — `docs/tools/ingest.md` §17.4)·YiSang 안내문 616 행 제거 ③ 영어 사고 구간 정책. 사람 결정 전에는 이 계약에 넣지 않음. → **사람 결정 D2-0287 ②·D2-0323 ⑨⑩ 뒤 §17.7·§17.10 에 들어감(2026-11-02)**.

| 판 1(지금) | 뒤로(설계의 나머지) |
|---|---|
| ingest `text_jsonl` 한 원천을 받아 `clean_text_jsonl` 하나: | ① 상류 제외 사유 옮기기 ② **별표 서식 학습 제외**(D2-0247 — `law_annex`·`admrul_annex` 중 `별표구분` ≠ `별표` 이면 `annex_form`) ③ **괘선 표 정규화**(D2-0058 ① — 규칙에 맞는 표만 GFM, 나머지는 사유를 세고 그대로) ④ **PII 결정적 마스킹**(config `clean.pii_mask` 아홉 범주, `pii_keep` 은 가리지 않음) ⑤ 「미판정」 라벨(relevance_tier `U`·quality_bucket `unjudged` — 판정 규칙이 없는 판이 거짓 등급을 적지 않음) ⑥ 쪽 없는 원천의 `page_spans = []` ⑦ **id_registry 를 필수 parent 로** — 판 1 은 통계·대표 선택을 하지 않으므로 split-aware 가 할 일이 없음을 measure 로 남김 | `md_docs` 입력(pdf2md·hwp2md)·쪽 역할 분류와 제거(page_map)·띄어쓰기 보정(kiwi)·줄끝 이음, 품질 구간·관련성 판정(규칙 + TF-IDF 선형 분류기, 정밀도 measure), exact·MinHash dedup(보존 문서는 대표 후보 제외·지우지 않음 — split-aware 의 실제 몫), 이름 NER, 행정규칙 개정 꼬리표 잔재 걷기(사실표 §2.3), 긴 문서 정의·문서 길이 상한(사실표 §1 — 496만 자 별표), `qa_jsonl` → `clean_qa_jsonl`, `budget_ledger`, 평가 원천 완결성 gate |

한글 변환 결과(`md_docs`)를 받는 판에서는 config `clean.train_exclude_docs` 의 경로를 학습 제외로 남긴다(`labels.exclude_reason = excluded_from_train`). 문서는 지우지 않는다. 지금 판 1 입력은 ingest 본문이라 이 목록을 읽지 않는다.

## 2. 입력과 출력

| 소비(역할: 타입) | 산출(역할: 타입) |
|---|---|
| `text`: text_jsonl(원천 하나 — ingest 산출물), action `store`, carries_rights = true · `registry`: id_registry(제어, false) — **필수** | `clean`: clean_text_jsonl. parents = text(carries)·registry(제어). provenance = 입력과 같음(`provenance_rule = static` "human" — 판 1 입력은 human 원천만, 다른 값의 입력은 `input_invalid`) |

- 문서 수 보존: 입력 문서 하나 = 출력 문서 하나(제외도 라벨로 남김 — 「제외는 삭제가 아님」, 설계 §5.4). 그래서 `labels.exclude_reason` 이 있는 문서도 나옴.
- 메타데이터는 그대로 옮기고(`metadata.*` 불변 — 하류의 단위·묶음 열쇠), `metadata.render` 도 그대로(본문 방언 md-v1 유지).

## 3. 규칙(판 1)

### 3.1 제외 사유

`labels.exclude_reason` 은 다음 순서로 하나만 남긴다. 문서는 지우지 않는다. 제외 문서도 아래 ②③ 을 거침(본문이 있으면).

1. 상류 `metadata.triage.exclude_reason`(`empty_body`·`body_in_attachment`)이 있으면 그대로.
2. 없으면 **별표 서식 규칙(D2-0247)**: `metadata.doc_kind` 가 `law_annex` 또는 `admrul_annex` 이고 `metadata.src.별표구분`(없으면 `"별표"`)이 config `clean.annex_train_keep`(지금 `["별표"]`, 도구 상수 `ANNEX_TRAIN_KEEP`)에 없으면 `annex_form`.
3. 그 밖은 null.

**넣는 것**: 조문(`law_main`·`admrul_main`)·부칙(`law_addenda`·`admrul_addenda`)·별표구분 `별표`인 별표 문서. **빼는 것**(학습): 서식·별지·도식·부도·별도·부록. 값은 config 에 적고 도구 상수와 같아야 한다(파라미터로 올리면 골든 content_id 가 바뀌어 이번은 상수).

### 3.1.1 수용 시험(PR-13)

| # | 시험 | 음성 대조 |
|---|---|---|
| PR-13 | 별표구분 `별표` 문서 → `exclude_reason` null(상류 제외가 없을 때). 별표구분 `서식` 문서 → `annex_form`. 부칙 문서 → null | 서식을 학습에 넣은 산출물 → `prep.labels_rule` 이 기대(`annex_form`)와 달라 실패 |

### 3.2 괘선 표 정규화(types `table.box_normalized`)

- 대상 = ingest 가 원문 그대로 둔 ```` ```text ```` 울타리 블록 가운데 U+2500–U+257F 글자가 든 줄이 있는 것(목록 안이면 이어 쓰기 들여쓰기를 뗀 뒤 판정하고 다시 붙임 — types 주석).
- **바꾸는 조건**(모두 만족할 때만 GFM 표로): ① 가로 테두리 줄(박스 글자·공백만)로 행이 나뉨 ② 세로 칸막이 글자(`│┃║` 등 U+2502·2503·2551…)의 **열 위치가 모든 내용 줄에서 같음 — 열 위치는 코드포인트 수가 아니라 「표시 폭」으로 셈**: 글자마다 `unicodedata.east_asian_width` 가 W·F·A(괘선 글자는 A — 한국어 표시에서 2칸) 면 2, 결합 글자(범주 Mn·Me)·폭 없는 글자(U+200B 등)는 0, 그 밖 1(실제 별표 괘선 표는 한글·괘선을 2칸으로 쳐서 열이 맞음 — 시험 담당 확인 ㉢, 코드포인트로 세면 실제 표가 모두 `irregular_columns` 로 빠짐). 판정 함수 `display_col_v1` 은 도구 상수(규칙 판 `box-1`) ③ 칸 수 ≥ 2 ④ 첫 행을 머리로 씀 ⑤ **어느 칸도 두 줄 이상이 아님**(한 행 안 여러 줄 칸이 있으면 바꾸지 않음 — 사유 `multiline_cell`, D2-0189 ⑫). 까닭: 칸 안 줄바꿈은 GFM 에 없으므로 이어야 하는데, 「공백 하나로 이음」은 실제 법령 별표에서 낱말 가운데를 끊고(구현 회차 실측 — 여러 줄 칸 이음 88,611건, 표본 60건 중 약 40% 가 낱말 중간, `work/research/2026-10-23_vslice_B_check/` 를 직접 확인), 「한글끼리 붙여 이음」(v1)은 반대로 원래 띄어 쓴 자리를 붙임 — 어느 쪽이든 학습 본문에 띄어쓰기 오류를 넣음. 원문 코드 블록은 ingest 가 보존한 그대로라 잃는 글자가 없음. 여러 줄 칸 표의 이음은 판 2(어휘 신호 — 띄어쓰기 보정과 같은 회차, D2-0024)에서. 칸 글자의 `|` 는 `\|`.
- **바꾸지 않는 사유**(닫힌 목록 → measure `prep.box_tables.kept{<사유>: n}`): `irregular_columns`(열 위치가 줄마다 다름 — 병합 칸 포함), `single_column`, `no_row_border`, `nested_box`(블록 안 블록), `multiline_cell`(⑤ — 판정 순서는 구현 절의 순서 뒤에 마지막으로). 바꾸지 않은 블록은 원문 그대로.
- 남은 대상 블록 수 = Σ kept — types 검사 그대로.
- v1 `dsm/pipeline/stages/s02_clean/run.py` 의 `box_to_markdown` 동작을 golden fixture 로 옮기되(D2-0054), v1 이 병합 칸을 추정해 채우던 것은 가져오지 않음(추정 금지 — 사유로 셈).
- config `clean.box_tables = keep` 이면 판정만 하고 모두 `kept{config_keep}` 로 셈.

### 3.3 PII 결정적 마스킹(types `pii.masking_applied`)

- 범주 = 파라미터 `pii_mask`(config `clean.pii_mask`). 가린 자리 = `[PII:<범주>]`(types 주석의 표지). `pii_keep`(config `clean.pii_keep` — `case_number`·`statute_citation`)에 걸리는 문자열은 먼저 보호 구간으로 잡아 가리지 않음.
- 판 1 탐지 규칙(정규식 — 도구 상수 `PII_RULES_V1`, 규칙 판 `rules = "pii-1"`): `resident_id`(6자리-[1-8]6자리 + 생년월일 유효), `foreigner_id`(같은 꼴 [5-8]), `phone`(0으로 시작하는 지역·휴대 번호 꼴, 하이픈·공백·괄호 구분), `email`, `account`(2~6자리-2~6자리-2~8자리 숫자 묶음 중 앞 둘이 아닌 것 — phone·사건번호 보호 뒤), `passport`([MSRDG]\d{8} 등 꼴), `driver_license`(2자리-2자리-6자리-2자리), `vehicle_plate`(2~3자리 숫자 + 한글 1자 + 4자리), `street_address`(「…로|길 + 번지 숫자」 + 앞의 시·도·구 이름 — 도로명 주소 꼴, 지번 주소는 판 1 밖). 알려진 한계(판 1): 붙여 쓴 차량 번호(`12가3456` 꼴)가 사건번호 보호 꼴에 먼저 걸려 가려지지 않음 — 판 2 의 문맥 규칙(앞뒤 낱말)으로(D2-0189 ⑫, measure `prep.pii.protected.case_number` 에 섞여 셈). 범주별 정밀도는 **재지 않았음** — 판 1 은 결정성·표지 규약의 배선이고, 과마스킹률은 `pmodel label` 표본으로(뒤로, D2-0041).
- 보호(`pii_keep`): `case_number` = 사건번호 꼴(연도 2~4자리 + 사건 부호 한글 1~3자 + 숫자), `statute_citation` = 「제N조(의M)(제N항)(제N호)」 꼴과 그 앞 법령 이름.
- 원천이 이미 가린 표지(예: AI Hub `<NAME>` — 판 1 입력에는 없음)는 판 1 이 건드리지 않음.
- 레코드 `labels.pii = {rules: "pii-1", masked: {<범주>: n}}`(0 인 범주도 적음).

### 3.4 라벨

`labels = {quality_bucket: "unjudged", relevance_tier: "U", exclude_reason, page_basis: null, pii}`, `page_spans = []`, `attributes = {}`(사이드카 없음 — `attributes.sidecar_alignment` 는 사이드카 0 개로 통과).

### 3.5 split-aware(D2-0031)

판 1 은 빈도표·규칙 튜닝·dedup 대표 선택을 하지 않으므로 보존 문서가 영향을 줄 자리가 없습니다. 그래도 registry 를 **필수 parent** 로 받아(ingest.md §12.10.2 prep 안건) 계보에 남기고, `prep.split_aware = {registry_units, docs_in_registry, stats_used: false, dedup_used: false}` 를 냄. 보존 문서도 정제해 냄(지우지 않음 — 보존 쪽 처리는 하류).

## 4. 파라미터(계약 판 1)

`pmodel_prep.params:CleanParams`.

| 이름 | 꼴 | 필수·기본 | 출처 | 뜻 |
|---|---|---|---|---|
| `text` | `{ref, content_id, path}` | 필수 | spine | §2 |
| `registry` | `{ref, content_id, path}` | 필수 | spine | §3.5 |
| `pii_mask` | `[enum 아홉 범주]` | 필수 | config `clean.pii_mask` | §3.3. 구현 값 = 아홉 전부 |
| `pii_keep` | `[enum case_number·statute_citation]` | 필수 | config `clean.pii_keep` | |
| `box_tables` | enum `normalize_to_gfm`·`keep` | 필수 | config `clean.box_tables` | §3.2 |
| `limit` | int ≥ 1 \| null | null | spine | 공통 §A3 |
| `log_level` · `num_workers` | | `info` · 0 | — | cache_ignore(결정적이고 샤드 경계가 워커 수와 무관) |

## 5. precheck

공통 §A5 + `inputs.registry_covers_source`(이 입력 문서의 source 가 `registry.json.sources` 에 있고, registry 의 parents 에 이 text 산출물의 content_id 가 있음 — 다른 원천·다른 판으로 만든 registry 를 잘못 붙이지 않게. 보존 단위가 0 인 원천(판 1 행정규칙)도 sources 에 있어야 통과 — pbench.md §2) · `inputs.provenance_human` · `rights.store_allowed`. 해당 없음: edges.

## 6. postcheck

types `clean_text_jsonl` 의 checks ∪ requires(상속 포함 — `layout.documents_shards` … `pii.masking_applied`, 이름은 types 의 목록 그대로) + 도구 고유 `prep.docs_preserved`(문서 id 집합 = 입력, 순서 같음) · `prep.metadata_unchanged`(metadata 바이트 대조, render 포함) · `prep.box_tables_recheck`(입력 블록을 다시 판정해 바꾼 수·사유별 수 같음) · `prep.pii_recheck`(입력 본문에 규칙을 다시 돌려 범주별 수 같음, 출력에 다시 돌리면 0 — 보호 구간 밖) · `prep.labels_rule`(판 1 라벨 = §3.4 값 그대로 — 판정 규칙 없는 판이 등급을 적지 않음) · `prep.ledger_closure` · `prep.no_absolute_paths`(이 기계의 출력·저장소 루트 문자열은 모든 파일에서, `/home/…`·`/data/…` 같은 일반 경로 꼴은 `documents/` 밖 파일에서만 — 문서 본문은 판결문 속 「/data/cust.dmp」 같은 실제 글이라 일반 꼴을 걸면 헛걸림, 전체 실행에서 발견 2026-10-25) · 공통 셋.

## 7. measures 와 손실 장부

`prep.docs{in, out, excluded{<사유>: n}}` · `prep.box_tables{candidates, normalized, kept{<사유>: n}}` · `prep.pii{<범주>: n, protected{<범주>: n}}` · `prep.labels{relevance_tier{…}, quality_bucket{…}}` · `prep.split_aware` · `prep.chars{in, out}`(마스킹·표 정규화로 바뀐 글자 수) · `prep.ledger`(단위 = 문서 — `in = out`, `dropped = {}`; 제외는 out 안에 라벨로 — 하류 장부가 제외 문서를 `dropped.excluded_upstream` 으로 셈) · 공통 §A3 넷.

## 8. 오류

공통 §A5. 고유: 없음.

## 9. 표본 실행

공통 §A3 — 입력 문서를 단위(공통 §A7)로 묶어 「registry 의 표본 단위가 속한 단위 ∪ 단위 해시 순 앞 N」. registry 가 전체 산출물이면 앞 N 단위만.

**부분집합(`subset_keep_rate`, D2-0380)** — 큰 일반 원천의 **전체(표본 아닌) 실행**이 원천의 일부만 정제하게 하는 선택 파라미터(clean 전용 — cross 에 주면 `param_invalid`). 없으면(기본 null) 지금과 똑같이 전체이고 파라미터 정체성·문서 바이트·measures 가 옛 산출물과 같다. 켜면 단위 열쇠(`unit_key` — 묶음 원천은 법령키·사건 일련번호, 그 밖은 문서 id)의 `sample_rank` 해시(표본과 같은 해시)를 정수로 읽어 `rank < keep_rate × 2^256`(정확한 분수 곱) 인 단위만 정제한다. 묶음 단위는 통째로 남기거나 통째로 건너뛰고, 건너뛴 단위는 처리에 들어가지 않아 장부 `in` 에 세지 않는다(`in + created = out + Σ dropped` 그대로). 보존 목록(registry)이 가리키는 문서(`reserved_*` 표시 대상)가 든 단위는 비율과 무관하게 남긴다(cross 의 보존 문서 대표 제외·중복 판정이 그 문서를 보므로 — clean 자체는 전수 존재를 요구하지 않음); 이 때문에 더 남긴 단위 수를 `registry_units_forced` 로 적는다. 표본 실행(`--limit`)에 같은 값을 주면 표본이 **부분집합 안에서만** 고른다(위험 모양 표본 포함 — 외삽이 부분집합 크기를 예측). 전체 실행 승인(`full_run_approval`)은 표본과 `subset_keep_rate` 도 같아야 한다(파라미터 비교에 이미 들어 있음). 셈은 `prep.subset`(§17.15 — 켠 실행에만 키가 있음)에 남고, postcheck 가 같은 함수로 다시 세어 대조하며 켠 전체 실행은 `docs_kept == 장부 in` 이어야 한다. 입력은 한 번 흘리며 거르고(메모리 = 묶음 열쇠 집합 + registry 문서 수), 보존 문서가 없거나 비율이 1.0 이면 추가로 입력을 읽지 않는다. **재묶음(`regroup`) 원천(예: aihub_books)**: 단위 열쇠가 문단(문서)이면 건너뛴 문단 때문에 책이 쪼개지므로, 원천 규칙에 `regroup` 이 있으면 `regroup.subset` 에 드는 문서(`src.subset`)는 **묶음 열쇠** — `regroup.key` 칸 값들의 묶음을 정규 JSON(`sort_keys`·`ensure_ascii=false`·공백 없음)으로 직렬화하고 앞에 `regroup:` 을 붙인 문자열 — 로 같은 `sample_rank` 해시를 보아 책 하나가 통째로 남거나 건너뛴다(순서 번호가 없거나 제외 표시가 있어 묶이지 않는 문단도 칸 값이 있으면 같은 책과 함께). 재묶음 부분집합이 아니거나 묶음 칸이 모두 빈 문서는 자기 단위 열쇠(문서 id)다. 표본(`--limit`)의 선택 열쇠는 그대로 문단 단위이므로 두 열쇠가 달라도 표본이 남긴 책 안에서만 고르도록 표본 입력을 부분집합으로 먼저 거른다. 보존 문서가 든 책은 통째로 남긴다. `prep.subset.units_*` 는 책(묶음)·낱개 문서 수를 센다. 파라미터를 안 켠 실행은 이 열쇠를 쓰지 않아 바이트가 그대로다.

## 10. tool.toml 초안

```toml
[tool]
name = "prep"
version = "0.1.0"
contract_version = 1
determinism = "deterministic"
seeded = false
image = "pmodel/data-cpu"
entry = "pmodel_prep.cli:main"
precheck = "pmodel_prep.checks:precheck"
postcheck = "pmodel_prep.checks:postcheck"
params_model = "pmodel_prep.params:CleanParams"
commands = ["clean"]
dev_commands = ["postcheck", "toolspec"]
network = false
cache_ignore = ["log_level", "num_workers"]

[run]
protocol = 1

[source]
include = ["tools/prep/src"]

[engines.builtin]
image = "pmodel/data-cpu"

[[consumes]]
type = "text_jsonl"
role = "text"
required = true
carries_rights = true
action = "store"

[[consumes]]
type = "id_registry"
role = "registry"
required = true
carries_rights = false

[[produces]]
type = "clean_text_jsonl"
role = "clean"
provenance_class = "human"
parents = [{ role = "text", from = "text", carries_rights = true }, { role = "registry", from = "registry", carries_rights = false }]
postcheck = [
  "layout.documents_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id", "text.nfc",
  "text.nonempty", "metadata.render", "metadata.triage_if_present", "metadata.doc_role_enum", "metadata.origin_if_present",
  "attributes.sidecar_alignment", "attributes.span_in_range", "attributes.name_pattern", "labels.enums", "page_spans.in_range",
  "table.box_normalized", "metadata.source_identity", "dialect.md_v1_syntax", "labels.relevance_tier", "page_spans.present",
  "pii.masking_applied",
  "prep.docs_preserved", "prep.metadata_unchanged", "prep.box_tables_recheck", "prep.pii_recheck", "prep.labels_rule", "prep.ledger_closure",
  "prep.no_absolute_paths", "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed",
]

[precheck]
items = ["params.outdated", "params.schema", "params.implemented", "inputs.manifest", "inputs.not_sample", "inputs.boundary_recheck",
         "inputs.registry_covers_source", "inputs.provenance_human", "upstream.revoked", "rights.store_allowed", "output.dir_writable",
         "output.by_key"]

[measures]
names = ["prep.docs", "prep.box_tables", "prep.pii", "prep.labels", "prep.split_aware", "prep.chars", "prep.ledger",
         "prep.sample", "prep.extrapolated_full", "prep.wall_seconds", "prep.peak_rss_mb"]

[errors]   # 공통 §A5

[smoke]
max_seconds = 30
network = false
```

`text.nonempty`: 제외 문서(빈 본문)도 ingest 가 제목 헤딩을 두므로 통과(text_jsonl 규약 그대로).

## 11. 레시피 배선

블록 「세로 한 줄」의 `clean`(run law·precedent·admrul — 공통 §A10).

## 12. 수용 시험(PR)

| # | 시험 | 음성 대조 |
|---|---|---|
| PR-01 | fixture 의 정규화 가능한 괘선 표(칸에 한글이 섞여 **표시 폭으로만 열이 맞는 것** 포함) → GFM(`dialect.md_v1_syntax` (c) 통과), 병합 칸 표 → 그대로 + `kept.irregular_columns` = 1 | 열 위치를 코드포인트로 센 구현(시험 분기) → 한글 칸 표가 irregular 로 빠져 시험이 잡음. 병합 칸 표를 GFM 으로 바꾼 산출물 → `prep.box_tables_recheck` 실패 |
| PR-01b | 칸 하나가 두 줄 이상인 괘선 표 → 바꾸지 않고 `kept.multiline_cell` 로 셈, 원문 블록 바이트 그대로(D2-0189 ⑫) | 공백으로 이어 GFM 으로 바꾼 산출물 → `prep.box_tables_recheck` 실패 |
| PR-02 | PII: 전화·이메일·주민번호 꼴 → `[PII:…]`, 사건번호·「제12조의2 제3항」 → 그대로 | 사건번호를 가린 산출물 → `prep.pii_recheck` 실패 |
| PR-03 | 문서 수·id·순서·metadata 보존, 상류 exclude 문서가 labels.exclude_reason 으로 남음 | 문서 하나를 지운 산출물 → `prep.docs_preserved` 실패 |
| PR-04 | 모든 문서 relevance_tier = U, quality_bucket = unjudged | A 를 적은 판 1 산출물 → types 검사는 통과하지만 `prep.labels_rule` 실패 |
| PR-05 | registry 없이 실행 → precheck `input_missing`(필수 parent) | — |
| PR-06 | 같은 입력 두 번 → content_id 같음, `num_workers` 를 바꿔도 같음 | — |
| PR-07 | `--limit` 표본은 registry 단위의 문서를 반드시 포함 | — |
| PR-08 | **고정 몫 외삽(§16)**: 표본 실행의 `prep.extrapolated_full` 에 `fixed_seconds`·`fixed_rss_mb`, `wall_seconds = fixed + (표본 − fixed) × ratio`, 표본 시간보다 작지 않음. 입력 읽기에 지연을 둔 fixture(시험용 읽기 대역)로 `fixed_seconds` ≥ 그 지연 × 읽기 횟수(셋 — §16 의 R1·R2·R3) | 고정 몫을 비율에 곱하는 판 1 셈 대역 → 지연이 비율만큼 곱해져 기대보다 훨씬 크게 나와 잡힘 |
| PR-09 | **세 읽기 모두 고정**: 입력이 표본이 아닐 때 precheck 의 원천 훑기(R1)·`selected_inputs`(R2)·postcheck 의 다시 고르기(R3)를 각각 따로 지연시키면 `fixed_seconds` 가 셋의 합 이상 | R3(또는 R1)을 고정에서 빼먹은 구현 → 그 지연만큼 `fixed_seconds` 가 모자라 잡힘 |
| PR-10 | **이어받기 실행**(입력이 표본): 입력 읽기를 고정에 넣지 않음 — `fixed_seconds` 는 통제 입력 준비(R1 앞)까지, `inherited = true`, `basis.by` = 상류 `by`, `ratio` = 상류 최대 비율 | 입력 읽기를 고정으로 넣은 구현 → 입력 읽기에 둔 지연이 `fixed_seconds` 에 들어가 잡힘 |
| PR-11 | **정체성 불변**: 같은 fixture·같은 파라미터에서 판 2 구현이 만든 산출물의 `content_id` 가 판 1 구현의 것과 같음(골든 content_id 한 개), `contract_version = 1` | 산출물에 시간·측정 값을 넣은 구현 → content_id 가 갈라져 잡힘 |
| PR-12 | **재기록 금지**: `fixed_seconds`·`fixed_rss_mb` 는 `extrapolated_full` 안에만 있고 params·resolved_config 에 없음 | 정체성 쪽에 넣은 구현 → `artifact.resolved_config` 검사가 잡음 |
| PR-13 | 별표구분 `별표` 문서 → `exclude_reason` null(상류 제외가 없을 때). 별표구분 `서식` 문서 → `annex_form`. 부칙 문서 → null(D2-0247) | 서식을 학습에 넣은 산출물 → `prep.labels_rule` 이 기대(`annex_form`)와 달라 실패 |

## 13. 선행 연구 비교

가장 가까운 것: Dolma(ACL 2024 — 정제 도구·사이드카 속성 꼴)·FineWeb(NeurIPS 2024 D&B — 필터 하나씩 제거 실험). 같은 점: 원천별 필터·사이드카·손실 장부. 다른 점: 작은 도메인 말뭉치의 원문 충실(표 정규화·PII 결정적 마스킹)이 중심이고 판 1 은 판정(품질·관련성)을 하지 않음 — 「미판정」을 값으로 둠. 주장 범위: 정제 방법은 기여가 아님(정본 `docs/research/2026-10-22_related-work-by-stage.md` §1).

## 14. 구현 지시(tool-builder)

- 자리 `tools/prep/`, 이미지 data-cpu, 의존 pydantic·zstandard. 명령 `clean`.
- v1 선독: `dsm/pipeline/stages/s02_clean/run.py`(`box_to_markdown`·`normalize_chars`) — 가져올 것: 박스 표 판정, 버릴 것: 병합 칸 추정 채우기.
- PII 규칙은 상수 표 하나(`PII_RULES_V1`)와 보호 규칙 하나 — 같은 함수를 QA 정제(뒤로)가 씀(D2-0034 「문서와 같은 함수」).
- fixture: 공통 §A12.

## 15. 구현 절(판 1, 2026-10-23 — 구현 B) — 계약 문안은 위 그대로, 이 절은 구현이 정한 것과 v1 대조

- **v1 에서 가져온 것**(`dsm/pipeline/stages/s02_clean/run.py`): 세로선 열 위치를 표시 폭으로 재는 판정(`_display_cols` — 판 1 은 A 폭도 2칸, 결합·폭 없는 글자 0), 가로선·세로선 줄 가름(`_line_kind`), 1열 블록은 표가 아님, 표 밖 글자를 잃지 않는 글자 수 대조(`_glyphs` — 판 1 은 맞지 않으면 바꾸지 않음).
- **버린 것**: 열 일치 비율 임계(0.9 → 「모두 같음」), 병합 칸 추정 채우기(사유 `irregular_columns` 로 셈), 한글끼리 공백 없이 칸 잇기(계약 「칸마다 공백 하나」), `normalize_chars` 의 NFC·제어 문자 지우기(ingest 가 이미 NFC·방언 검사를 통과시킴 — 판 1 prep 은 본문 글자를 바꾸지 않고, 바꾸는 것은 표·PII 둘뿐).
- **설계 범위 안의 결정**: ① 순서 = 표 정규화 → PII(표지가 칸 폭을 바꿔 정규화할 수 있던 표가 어긋나지 않게) ② 사유 판정 순서 nested_box → irregular_columns → single_column → no_row_border(처음 걸린 하나), 테두리 줄에 세로선이 섞이면(위아래 병합)·내용 줄에 세로선 아닌 박스 글자가 섞이면 irregular_columns ③ 바꾼 표 앞뒤가 빈 줄이 아니면 빈 줄 하나(GFM 이 앞 문단을 머리로 흡수하지 않게) ④ PII 겹침 우선순위 = 표 순서(foreigner_id 를 resident_id 앞에 — 계약 꼴 [1-8]·[5-8] 을 그대로 두고 둘 다 살아 있게), 가리지 않을 범주도 자리를 잡음 ⑤ account 에서 유효한 `YYYY-MM-DD` 날짜는 뺌 ⑥ case_number 보호 꼴은 앞이 「제」·숫자가 아니고 숫자 뒤가 년·월·일·조·항·호 등 단위 글자가 아닐 때만(「제14조의2」·「2024년12월」을 사건번호로 세지 않게) ⑦ 표본 단위 열쇠 = pbench ids 와 같은 규칙(빈 값이면 문서 id) ⑧ 샤드 = 문서 10,000, 재개 = `_partial/<key>/clean/` receipt(spine partial 규칙의 사본).
- **사본**: mix 는 `textrules.py` 의 울타리·괘선 블록·PII 표지·방언 부분만 발췌(`pmodel_mix/textcheck.py`) — PII 탐지 재실행은 이 도구 postcheck 몫(D2-0189 ⑦). 같은 답인지는 mix 단위 시험.
- **2회차(2026-10-23)**: 사유 `multiline_cell`(판정 순서 맨 끝 — D2-0189 ⑫), 시험 손잡이 `PMODEL_PREP_BREAK=crash_after_shards:<n>` + measure `prep.test_knobs`(켜지면 캐시 재사용·키 포인터 안 씀), `input_is_sample` 문구의 표본 옵션 `--limit`.

## 16. 판 2 — 외삽 고정 몫(2026-10-25, D2-0231)

공통 §A3 판 2(고정 몫 셈·`by`·재기록 금지)를 따릅니다. **왜**: 판 1 은 입력 전체를 읽는 몫까지 비율로 곱했습니다. 판례 표본(문서 53 개 · 도구 65.8 초 — 거의 전부가 입력 읽기 몫, ㉡ `output/prep/precedent-clean/*/measures.json`)에 ratio 2296 을 곱해 약 151,069 초(≈ 42 시간)가 나왔습니다. 입력을 읽는 곳이 **세 군데**이고 모두 표본 크기와 무관하게 입력 전체를 읽습니다(㉡ `tools/prep/src/pmodel_prep/checks.py`):

| 표지 | 어디 | 하는 일 |
|---|---|---|
| R1 | `checks.precheck`(190행 근처) | 원천 이름을 모으려 `documents` 샤드 전체를 훑음 |
| R2 | `checks.selected_inputs`(`cli.run_clean` 에서 호출) | 입력 문서를 전부 읽어 표본 단위를 고름 |
| R3 | `checks.postcheck`(362행 근처) | 같은 `selected_inputs` 를 다시 불러 산출물과 대조 |

**셈**:
- **입력이 표본이 아닐 때**(표본 실행의 보통 경우): `fixed_seconds` = (t0 → R1 시작) + R1 + R2 + R3 의 시간 합. 통제 입력(registry) 준비와 세 읽기는 비율을 곱하지 않음. 세 읽기를 각각 `time.monotonic()` 으로 둘레를 재서 더함(산출물에는 쓰지 않음).
- **입력이 표본일 때**(`inherited = true`): 입력 읽기도 표본 크기에 비례하므로 읽기는 고정에서 뺌 — `fixed_seconds` = t0 → R1 시작(통제 입력 준비)까지.
- `fixed_rss_mb` = R2 끝(입력 문서 목록을 메모리에 든 직후)의 프로세스 메모리. `memory_rule` 은 판 1 그대로 `streaming` — **기록만**(`selected_inputs` 는 입력 전체를 목록으로 들고 있어 이 도구의 메모리는 입력 크기에 따라 늘고 쓰기 쪽은 표본에 비례함. 표본 실행의 peak 가 이미 입력 전체 적재를 포함하므로 지금 셈이 크게 모자라지는 않으나, 입력이 표본일 때 하류 도구가 보는 값과 다름 — 메모리 규칙 정리는 이 회차 밖).
- 표본 시간 = `prep.wall_seconds`(사후 검사까지 — 판 1 과 같은 자리).
- **`by`**: 스스로 고른 비율이면 `"문서"`(ratio 의 셈 단위 — 공통 §A3 동결 구현 표의 prep 행과 이미 같음, 바꾸지 않음), 이어받으면 상류 `by`.
- 입력이 표본이 아닌 prep 의 ratio 는 판 1 그대로 「문서 수」(고른 단위 수의 비율과 다름 — `select_units_in`·`select_units_taken` 에 적힘). 외삽 시간은 이 ratio 를 따름. 단위 비율로 바꾸는 일은 V2-02 와 함께 보는 안건이라 이 회차 밖(남은 위험).

**알려진 효과**(㉠ 같은 표본 실행의 점 두 개로 맞춘 직선 — `work/research/2026-10-23_vslice_pilot/scale_fit.json` 의 `points` ㉡ 에서 계산한 근사이며 실제 전체 실행 값이 아님): 판례 고정 ≈ 65 초 + 문서당 ≈ 0.0087 초 → 전체 ≈ 1,100 초(판 1 추정 151,069 초), 법령 고정 ≈ 33 초 + 단위당 ≈ 0.104 초 → ≈ 620 초(5,612 초), 행정규칙 고정 ≈ 59 초 + 단위당 ≈ 0.046 초 → ≈ 1,090 초(27,572 초). 파일럿 재실행에서 이 직선과 새 외삽이 몇 배 어긋나는지 보고(data-engineer, CI 밖).

**판 올림**: 없음(`contract_version = 1`). measures 의 `prep.extrapolated_full` 에 키 둘이 더해질 뿐이고 `measures.json` 은 content_id 에서 빠집니다(PR-11). 소스가 바뀌므로 `derivation_key` 의 소스 digest 가 바뀌어 캐시는 한 번 빗나가지만 같은 입력이면 같은 content_id 로 같은 산출물이 다시 만들어집니다(허용 — 표본 산출물뿐). `[measures].names` 는 그대로(`prep.extrapolated_full` 안의 키 추가라 이름 목록 불변).

**구현 지시(다음 회차 tool-builder)**:

| 자리 | 바꿀 곳 |
|---|---|
| `tools/prep/src/pmodel_prep/extrap.py` | `extrapolate(…, fixed_seconds, fixed_rss_mb, upstream_by)` — 공통 §A3 판 2 의 셈(`wall = max(표본, fixed + (표본 − fixed) × ratio)`). `upstream_ratio` 옆에 `upstream_basis`(비율과 `by`). 이 파일은 mix·eval 의 `extrap.py` 와 함수 꼴이 같은 별개 사본(㉠ `diff` — 머리 설명과 `import resource` 자리만 다르고 바이트는 같지 않음, 사본 동일 시험 없음)이므로 세 도구에 **같은 셈**을 넣되 같은 회차에서 맞춤 — cpt 의 것은 다른 셈이라 건드리지 않음. |
| `tools/prep/src/pmodel_prep/checks.py` | R1·R3 둘레 시간 재기(반환값 또는 인자로 전달 — 산출물에 쓰지 않음), R2 는 `cli.py` 에서. |
| `tools/prep/src/pmodel_prep/cli.py` | `run_clean`: R1 시작 시각·R2 둘레 시간·R2 끝 메모리 측정, `extrapolate` 호출에 넘김. 지금 `wall` 은 사후 검사 뒤에 한 번 더 잼(288행 근처). |
| 시험 | `tools/prep/tests/` 에 PR-08~PR-12 와 음성 대조. |

## 대기 안건(다음 판 — 계약 미작성) — 2026-11-02 계약 판 2 초안 §17 로 옮김(아래는 이력)

- **판례 분석 원천(115) 질의회신 해설을 학습 글로**(사람 결정 D2-0284 ②, Q2-136 닫힘): 115 `qa_jsonl` 의 `metadata.src.commentary`(약 820만 자·20,160건 ㉢ `scripts/research/2026-10-31_v1_115_reconcile/`)를 학습 문서로 냄 — 수집 산출물은 바꾸지 않음(`docs/tools/ingest.md` §22.6). 원천별 규칙 표에서 원천을 고름(코드에 원천 이름 없음).
- **v0.1 과의 관계**(사람 결정 D2-0294): 정제는 P1 의 id_registry v0 만 입력으로 씀 — P3 의 v0.1 이 나와도 **다시 돌지 않음**(원칙 — 뒷단계는 앞단계를 낡음으로 만들지 않음, 설계 §2.3 ⑩). v0.1 추가분의 학습 제외는 mix 몫. 정제 통계(빈도표·IDF 등)에 v0.1 추가분이 섞였을 수 있는 정도는 P3 holdout 이 measure 로 보고.

### 경찰 문서 3종(백서·죄명 예규·경찰 학술지) 변환 점검에서 나온 정제 몫(2026-11-01 — 조율자 D2-0302, 다음 P2 정제 계약 안건)

근거: 변환 산출 `output/pdf2md/{police-whitepaper,police-offense-directive,police-journal}-md/`, 데이터 점검 스크립트·결과 `work/police-conv/de2/`(저장소 밖 — 이 기계만; `table_checks.py`·`sweep_*.json`). 수치는 ㉢ 데이터 점검자 — 직접 확인은 그 자리.

| # | 정제 몫 | 처리(안) | 판정자 |
|---|---|---|---|
| ① | 학술지 `kicj_report39` 글자 약 23% 소실(쪽 크기 불일치 275쪽) | **문서 지정 제외** — 정제 원천별 규칙 표에 문서 id 와 까닭(「변환 소실 — 쪽 크기 불일치」) | 변환 measure(`pdf2md.page_size_mismatch`)·문서 지정(선언 목록 — 원천 이름은 코드 밖) |
| ② | KCI 와 겹친 학술지 쪽(`psi_paper2`·`psi_paper3`·`knpu_paper56`, 452쪽) | **겹침 목록을 정제 입력으로** 받아 겹친 쪽 제외(이중 반영 방지) — 입력 `corpus/policecorpus/journal/_intake/kci_overlap.tsv` 의 `kci_covered_pages`(sha256 고정 — ingest `split_index` 와 같은 `{path, sha256}` 꼴) | 반입 때 잰 겹침 목록(원천이 적어 둔 사실) |
| ③ | 죄명 예규 같은 내용 2쌍(별표 사본) | 정확 중복 제거(문서 정규화 해시 — 대표 하나) | 본문 해시 |
| ④ | 표 쪽 숫자 칸 뒤섞임 · 죄명표 7쪽의 죄명 문구 소실 | **표 쪽 숫자 보존율이 기준 미만인 쪽 거르기** — 판정 함수 `digit_recall`(쪽 원천 텍스트층 숫자 다중집합 대비 산출 재현율)·`empty_body_tables`(칸 8개 이상인데 빈 칸 비율 ≥ 0.5 인 표 수) — `work/police-conv/de2/table_checks.py` 를 정제 도구 코드로 이식. **기준값은 사람 값 후보 — 추천 0.85**. 죄명표 7쪽은 이 규칙으로 걸러지는지 시험에 넣음 | 텍스트층 대비 재현율(구조 판정 — 내용 휴리스틱 아님) |
| ⑤ | 구판 2단 논문 `psi_paper4` 의 낱말 안 공백 | 띄어쓰기 보정(정제의 기존 몫 — 자간 재결합, 계획 P2 「띄어쓰기 보정」)의 대상으로 — 보정 전후 셈 | 변환 쪽 표시 `spacing_fail` 등 |
| ⑥ | 사용자 영역(PUA) 글머리 기호 | 정제 위생 규칙(D2-0260 (나) — 사설영역 글자 차단 게이트)의 대응표로 정리(알려진 글머리는 보통 기호로, 나머지는 지움·셈) | 글자 범주 |
| ⑦ | 빈 md 행 2편(`psi_paper221`·`psi_paper222` — 글자층 깨짐으로 제외) | 하류는 빈 문서를 **학습 문서로 받지 않고** 장부에 「변환 제외」로 셈(입력 수지 — 빈 행은 변환 산출의 정상 꼴) | 변환 산출의 빈 본문·제외 표시 |

## 17. 계약 판 2 — 일반 정제(2026-11-02, 사람 결정 D2-0323·D2-0325·D2-0327 반영 — 구현 전)

> **상태**: 확정 계약 문안(정제 설계 회차 4 — 회차 3 의 감사 CL1~CL22·사용성 검토 17곳·사람 결정 D2-0325 에 이어 재감사 CL24~CL42·사람 결정 D2-0327 반영, 반영표 §17.27). 사람이 정할 값은 남지 않음(§17.24 — 생각 구간만 열린 결정 Q2-141). 구현·시험·표본 실행 전. 이 절이 §1~§16 과 겹치면 **이 절이 이깁니다**. 판 1 규칙 가운데 이 절이 바꾸지 않은 것 — 별표 서식 학습 제외(§3.1, D2-0247)·PII 결정적 마스킹과 보호 꼴(§3.3)·괘선 표 판정(§3.2 의 조건과 사유)·외삽 고정 몫(§16) — 은 그대로 이어집니다.
>
> **정본의 갈래**: 값 = `recipes/police/config/clean.yaml` 의 「판 2」 줄 아래 키(줄마다 [사람 값]·[설계 값] 표시 — 수치는 거기에만) · 대응표 = `recipes/police/clean_tables/`(§17.3.1) · 타입 = types.toml(§17.18 문안을 구현 커밋에서 사본 넷과 함께) · tool.toml = §17.19 문안(지금 반영된 것은 `[[consumes]]` 셋뿐 — 실행 키 불변 ㉠).
>
> **근거**: D2-0323(사람 값 15)·D2-0325(사람 몫 셋 — 번호 표지 남김·가림 표지 가상 값 대체·학습 QA 위생)·D2-0327(회차 3 의 사람 몫 열 — 대응표·이름 호칭 열쇠·날짜·주소·번호 꼴·밀도 상한 삭제·줄기 문턱·QA·쪽 이음·부속·생각 구간)·D2-0287·D2-0288·D2-0260·D2-0269·D2-0284 ①·D2-0294·D2-0300·0302·0304·0305·0307·0317. 실측 수치의 정본은 조사 두 편 — `docs/research/2026-11-01_cleaning-prior-art.md`(아래 「선행」)·`docs/research/2026-11-01_cleaning-source-forms.md`(아래 「꼴」). 가상 값 대체의 선행 연구·원천 실측·세부값 추천(의료 기록 비식별의 대체 값·날짜 이동, 8종 밖 표지, 법원 비실명 꼴)은 `docs/research/2026-11-02_surrogate-replacement.md`(아래 「대체 조사」). 이 절은 그 문서들을 가리키고 숫자를 옮기지 않습니다.
>
> **약칭**(처음 나올 때 한 번 — 이 절 전체에 씀): NFC·NFKC = 유니코드 정규화 두 방식(NFC 는 글자 모양을 보존하며 조합, NFKC 는 「호환」 글자까지 바꿈 — ①→1) · PUA = 유니코드 사설영역(글꼴마다 뜻이 다른 코드) · C0·C1 = 제어 문자 두 묶음(U+0000–001F·U+0080–009F) · NBSP = 줄바꿈 없는 공백(U+00A0) · GFM = GitHub 식 마크다운 표 문법 · MinHash·LSH = 근접 중복 후보를 찾는 해시 방식(조각 집합의 서명과 밴드 나누기) · Jaccard = 두 조각 집합의 겹침 비율 · QA = 문답 기록(`qa_jsonl`) · CPT = 이어 사전학습 · SFT = 지시 학습 · replay = CPT 에 섞는 일반 분야 글 · PR-NN = 이 도구의 수용 시험 번호 · C-NN = 완료 조건 번호 · CL·UX = 감사·사용성 검토 지적 번호(§17.27).

### 17.0 한눈에

| | 판 1 | 판 2 |
|---|---|---|
| 받는 것 | 법령·판례·행정규칙 text 셋 | 학습이 허용된 모든 ingest text 원천 + 변환 결과(pdf2md·hwp2md `md_docs`), 원천 규칙이 부르면 같은 원천 qa |
| 명령 | `clean` | `clean`(원천 하나씩, 스트리밍) + `cross`(원천을 가로지름 — 정확·근접 중복, 평가 문항 겹침, 학습 QA 기록 표시) |
| 본문을 바꾸는 것 | 괘선 표·PII 표지 | 위생(§17.3)·가림 표지 → 가상 값(§17.3.4)·원천별 꼴 규칙(§17.4)·쪽 정보 걷기·표 GFM 통일(§17.5)·수식 구분자(§17.9) + 판 1 의 PII |
| 학습 QA | 받지 않음 | 글은 고치지 않고(정답 위치 보존) 문서와 같은 게이트로 재서 기록 표시만 — `cross` 의 표시 겹(§17.7.1, D2-0325 ③) |
| 제외 | 지우지 않고 표시 | 같음 — 실제로 빼는 일은 혼합(D2-0287 ② (1)) |
| 보존 목록 | 배선 판 `id-registry-v0` | 연구용 `id-registry-study-v0`(record 단위 포함). 그 원천이 목록에 없으면 보존 0 으로 통과 |
| 출처 | human 만(정적 선언) | 입력의 출처를 그대로 넘김(문서 출처에서 유도) |

### 17.1 입력 수용

#### 17.1.1 `clean` 의 역할

| 역할 | 타입 | 필수 | carries_rights | action | 언제 |
|---|---|---|---|---|---|
| `text` | text_jsonl | text·md 중 정확히 하나 | true | store | ingest 원천 |
| `md` | md_docs | text·md 중 정확히 하나 | true | store | pdf2md·hwp2md 변환 결과 |
| `qa` | qa_jsonl | 원천 규칙이 부를 때만 | true | store | 같은 원천의 qa — `commentary_from_qa`(해설을 학습 문서로)·보존 record 단위의 지문 문서 표시(§17.1.4) |
| `registry` | id_registry | 필수 | false | — | 연구용 보존 목록 `art://pbench/id-registry-study-v0@approved` |
| `digits` | page_digits_jsonl(새 타입 — §17.18·§17.21) | 원천 규칙 `table_digit_check` 가 있을 때만 | false | — | 변환이 잰 쪽 숫자 재현율(§17.5.3) |

- **학습 금지 원천은 받지 않음**(D2-0323 ⑮): 입력 manifest 의 `rights.train` 이 `deny` 면 precheck `rights.train_allowed` 가 `rights_action_denied` 로 거부합니다. 레시피에도 run 을 두지 않습니다. 해당 원천 목록은 꼴 §4.2 표(평가 7·기출 2·stack-edu·yisang-hq)와 경찰백서 변환 결과(`train = deny` — 사람 결정 D2-0199 ②)입니다.
- **문서 0건 산출**(등록만 한 원천 — 꼴 §4.2 의 D)은 run 을 두지 않습니다. 와도 오류가 아니고 문서 0 개 산출입니다.
- **사람이 만든 것이 아닌 출처**는 통과시키고 표시를 넘깁니다(§17.1.3).
- **보존 목록에 없는 원천**은 보존 0 으로 통과합니다(§17.1.4).

#### 17.1.2 판 2 가 받는 run

| 갈래 | 원천(sources.toml id) | 입력 | 산출 이름 규칙 |
|---|---|---|---|
| ingest text(26) | `law`·`precedent`·`admrul`(판 1 세 run — 같은 run id·같은 산출 이름), `aihub_019`·`aihub_115`·`aihub_121_corpus`·`aihub_admin`·`aihub_assembly`·`aihub_books`·`aihub_civil_complaint`·`aihub_civil`·`aihub_criminal`·`aihub_gutenberg`·`aihub_mrc016`·`aihub_mrc151`·`aihub_national_archives`·`aihub_news_mrc`·`aihub_pes2o`·`aihub_public_complaint`·`aihub_rag`·`aihub_summary_report`·`aihub_tech_multisession`·`hf_dolly15k`·`hf_finemath_4plus`·`hf_fineweb_edu_10bt`·`hf_fineweb2_kor` | `text`(+ 보존 목록에 record 단위가 있거나 `commentary_from_qa` 가 있으면 `qa`) | `<ingest 산출 이름에서 -text 를 뗀 것>-clean`(예 `aihub-115-clean`) |
| 변환(7) | `kci`·`police_manual`·`police_textbook`·`police_investigation_textbook`·`police_offense_directive`·`police_journal`(pdf2md), `admrul`(hwp2md 첨부) | `md`(+ `digits`) | `<md 산출 이름>-clean`(예 `kci-md-clean`·`admrul-hwp-md-clean`) — 같은 원천의 text 정제와 이름이 갈림 |

`qa` 가 필요한 run: 보존 목록 `4bfb6480419d` 에 record 단위가 있는 원천(115·형사법·019·mrc016 — 꼴 §4.3; 신뢰성 벤치는 text 산출 없음)과 `commentary_from_qa` 원천(115).

#### 17.1.3 출처는 통과·전달

- 산출 `clean` 의 `provenance_rule = "record_origin"`(spine 의 닫힌 목록에 이미 있는 값 — ingest 가 씀): manifest `provenance_class` 를 문서의 `metadata.origin_method` 에서 유도합니다(모두 같으면 그 값, 섞이면 `mixed`, 없으면 `human`).
- text 입력 문서의 `metadata.origin_method`·`origin_model`·`third_party_document` 는 그대로 옮깁니다(`prep.metadata_unchanged`). md 입력 문서에는 정제가 metadata 를 새로 짓고(§17.13.2) `origin_method` = md 산출물 manifest 의 `provenance_class` 를 적습니다(지금 변환 결과는 모두 human).
- 거르기는 하지 않습니다 — 출처로 빼는 일은 혼합(권리·출처 분류).
- **문서 단위 권리**(D2-0287 ② (6) 「권리(비영리) 표시」, 감사 CL9): 원천이 문서마다 이용허락을 적어 둔 곳은 원천 규칙 `doc_license`(§17.4)로 그 필드를 읽어, 허용 목록(설정 `replay.ccl_train_allowed` — mix.yaml, 정본 한 곳) 밖이면 `labels.exclude_reason = license_not_allowed`. 지금 그런 원천은 121 말뭉치 하나(설정의 그 키 주석). md 입력은 `md_docs` 레코드에 문서 단위 권리 칸이 없어(types `md_docs` record) 정제가 metadata 를 새로 지어도 잃는 권리 정보가 없음 — 권리는 manifest 단위(`carries_rights`)로 이어짐. 변환 원천에 문서 단위 권리가 필요해지면 변환 계약(pdf2md·hwp2md)이 칸을 먼저 만듦.

#### 17.1.4 연구용 보존 목록(`id-registry-study-v0`) 수용

- **연구용 판인지 가르는 법**(`inputs.registry_study`, 감사 CL3 — 상류는 바꾸지 않음): 평가 목록도 `purpose = "study"` 라(pbench.md §16.4 — 실산출 `760412bba16d`) `purpose` 만으로는 못 가릅니다. 그래서 **생산자가 이미 적어 둔 사유 셈**(`registry.json.counts{<사유>: n}`, types `id_registry` 의 머리)으로 가릅니다: 평가 사유 = `eval_source`·`final_reserve`(평가 목록만 쓰는 사유 — pbench.md §16·§17.3 표). 연구용 판 = `purpose = study` ∧ `counts` 에 평가 사유가 하나도 없음. 평가 목록 = `purpose = study` ∧ `counts` 의 사유가 모두 평가 사유이고 합 > 0 ∧ `inputs` 의 역할이 모두 `qa`(`cross` 의 `inputs.eval_list`). 둘 다 아니면(배선 판 `wiring`, 또는 두 사유가 섞인 판) `input_invalid`. 배선 판·평가 판은 `clean` 이 받지 않습니다(평가 판은 `cross` 의 `registry_eval` 로만).
- 단위 kind `doc`·`item`·`record` 를 모두 압니다(`inputs.registry_units_known` — kind·reason·train_policy 는 types.toml `id_registry.enums`, 모르는 값은 거부. 판 1 은 `record` 를 몰랐음 — pbench.md §17.4).
- **이 원천이 `registry.json.sources` 에 없으면 보존 0** 으로 통과하고 measure `prep.registry_has_source = false` 를 적습니다(판 1 의 「sources 에 있어야 함」 검사를 없앰 — §17.16 (a)).
- 있으면 이음 검사 `inputs.registry_lineage`: `registry.json.inputs` 가운데 이 원천의 산출물이 **이 입력 자신**이거나, 이 입력과 **같은 raw 부모**를 가진 같은 실행의 qa 산출물이어야 합니다. `hwp2md`·`pdf2md`가 만든 `md_docs`는 같은 raw 부모의 `text_jsonl` 형제도 인정합니다. 변환 MD의 다른 raw 판이나 임의 생산자를 허용하지 않습니다(다른 판으로 만든 목록을 붙이지 않게 — content_id와 동일 raw 부모로 대조).
- 표시(속성 — §17.13.3): `doc` 단위 → 그 문서에 `pmodel__prep__reserved_doc`(정책 `exclude_doc`) 또는 `pmodel__prep__reserved_item`(정책 `exclude_item` — 문서는 CPT 에 남고 그 문서에서 파생한 기록만 막음, D2-0125). `item` 단위 → 그 문서에 `pmodel__prep__reserved_item`(항목 위치는 혼합이 `item_key` 로). `record` 단위 → ① 그 기록에서 만든 해설 문서(§17.4 `commentary_from_qa`)에 `pmodel__prep__reserved_doc`(정책 무관 — 해설은 그 기록 자체의 글) ② `qa` 입력에서 그 기록의 `doc_ref.doc_id`·`dialogue.messages[].refs[].doc_id` 가 가리키는 지문 문서에 **그 단위의 정책대로**(감사 CL20): `exclude_doc` → `pmodel__prep__reserved_doc`(지문 문서째 학습 재료에서 뺌 — 시점 분리 판례를 따라간 기록 `follows_doc` 등 — 연구용 목록에 실제로 있음, 건수는 `output/pbench/id-registry-study-v0/4bfb6480419d/units/` 를 직접 확인), `exclude_item` → `pmodel__prep__reserved_item`.
- 그 원천의 record 단위가 목록에 있는데 `qa` 입력이 없으면 precheck `input_missing` — 문구(문안): 「원천 `<원천>` 의 보존 기록 `<n>` 건을 지문 문서에 옮기려면 같은 원천의 문답 기록이 입력에 있어야 합니다. 레시피 `recipes/police/recipe.yaml` 단계 `clean` 의 run `<run id>` 의 `consumes` 에 `qa: "art://ingest/<원천 키>-qa@approved"` 한 줄을 더한 뒤 같은 명령을 다시 실행합니다」.
- 보존 문서도 정제해 냅니다(지우지 않음). 보존 문서는 `cross` 의 중복 대표가 되지 않습니다(§17.6).
- **v0.1 이 나와도 다시 돌지 않습니다**(사람 결정 D2-0294 — 정제는 P1 의 v0 만, 추가분은 혼합 몫).

### 17.2 명령 둘 — 왜 나누나, 그리고 돌리는 순서(명령 이름의 정본)

- **`clean`**: 원천 하나. 문서마다 처리하고(같은 원천 안 이웃 문단을 잇는 `regroup` 만 예외 — 상한이 있는 버퍼), 샤드 단위로 흘려 씁니다. 산출 = 원천마다 `clean_text_jsonl` 하나.
- **`cross`**: 승인된 모든 `clean` 산출 + 학습 쪽 qa + 보존 목록 + 평가 목록을 받아 **표시 겹** `clean_marks`(새 타입 — §17.18) 하나를 냅니다. 원천별 정제 산출을 다시 쓰지 않습니다 — 다시 쓰면 한 원천이 바뀔 때 모든 원천의 정제 산출이 함께 바뀌어 원천별 산출의 독립이 깨지고, 앞단계(clean)를 뒷단계(cross)가 낡게 만듭니다(D2-0048). 혼합은 원천별 정제 산출과 표시 겹을 함께 받습니다(mix 계약 변경 — §17.26 영향 도구).
- **이름 대응 한 줄**: 레시피 단계 `clean` = 도구 prep 명령 `clean` = 산출 이름 `<원천>-clean` = 타입 `clean_text_jsonl` · 레시피 단계 `clean_cross` = 도구 prep 명령 `cross` = 산출 이름 `clean-marks`(디렉터리 `output/prep/clean-marks/`) = 타입 `clean_marks`(밑줄 — 타입 이름은 밑줄, 산출 이름은 붙임표가 저장소 관례). stage 하나 = 도구 명령 하나.

**돌리는 순서**(사람 원칙 「표본 먼저」 — 아래 명령이 이 계약의 정본이고 다른 절은 이 표를 가리킵니다. `<원천>` = §17.1.2 의 run id)

| # | 할 일 | 명령 | 다음으로 가는 조건 |
|---|---|---|---|
| 1 | (변환 원천만) 쪽 숫자 재현율 표본 | `pmodel run convert_digits --run <원천> --limit <N>` | 데이터 점검 보고 |
| 2 | 〃 전체 → 승인 | `pmodel run convert_digits --run <원천>` → `pmodel decide`(화면이 알려 주는 승인 명령) | 산출 승인 |
| 3 | 정제 표본 | `pmodel run clean --run <원천> --limit <N>` | 데이터 점검 보고(수지·게이트 0·첫 샤드 필드·지운 양 §17.15.1) — 사람 확인 |
| 4 | 정제 전체 | `pmodel run clean --run <원천>`(구현 커밋에서 전체 실행 승인 자리 `clean.full_run_approval` 를 설정에 더함 — §17.12 문안) | 끝남 |
| 5 | 정제 산출 승인 | `pmodel decide …`(화면의 승인 명령 그대로) | 원천 묶음별로 차례로(§17.20 끝 — 경찰 분야 먼저) |
| 6 | 가로지르기 표본 | `pmodel run clean_cross --run all --limit <N>` | 근접 중복 정밀도 표본(아래 보는 명령)·평가 겹침 셈 보고 — 사람 확인(C-13) |
| 7 | 가로지르기 전체 → 승인 | `pmodel run clean_cross --run all` → `pmodel decide …` | 혼합이 받음 |

**표본을 여는 명령**(사람이 본문을 보는 길 — 파일로 쓰지 않고 화면에만. 진입점은 도구의 개발 명령으로 둡니다: `pmodel` 에는 산출물 안을 펼쳐 보는 통로가 없고(`pmodel tool` 은 산출을 만드는 실행), 그 통로를 spine 에 두는 일은 spine 계약 몫이라 이 판의 범위 밖 — §17.26 제안):

| 명령 | 무엇을 | 언제 |
|---|---|---|
| `uv run python -m pmodel_prep pairs <clean_cross 산출 경로> --n <수>` | 근접 중복으로 묶인 두 문서를 나란히 | 6 뒤(정밀도 확인 — 표본 쌍 `near_dup.precision_sample_pairs` 개) |
| `uv run python -m pmodel_prep adsample <clean 산출 경로> --n <수>` | 광고성 적중 구간별 표본 문서 | 웹 원천의 3 뒤(광고 문턱 — `ad_marking.review_sample_docs` 건) |
| `uv run python -m pmodel_prep removed <clean 산출 경로> [--class <칸>] [--top <수>]` | 지운 양을 문서·칸별로 모아 보기(§17.15.1) — 지운 글자 코드와 문서 id, 그 자리 앞뒤 20자 | 3 뒤(데이터 점검) |

평가 쪽 글(기출)은 어느 보는 명령도 보여 주지 않습니다(§17.7 ★).

### 17.3 위생 규칙(`clean`)

**순서**(고정 — 설계 범위 D2-0323 「엔터티 순서」). 「코드 울타리」 = 방언 v1 의 ```` ``` ```` 블록, 「수식 구간」 = `math` 원천의 `$…$`·`$$…$$`(§17.9).

| # | 단계 | 어디에 | 규칙 | measure 칸 |
|---|---|---|---|---|
| 0 | 쪽 정보 분류·걷기 | md 입력 | 쪽 역할을 먼저 분류(§17.5.1)한 뒤 쪽 표식·그림 표식과 남은 머리말·꼬리말·쪽 번호 줄을 지우고, 변환이 `continues_prev` 를 단 블록을 앞 블록에 이음. `page_parts`(각주 포함)는 읽기만 하고 학습 글에 넣지 않음(D2-0323 ⑪ — 각주 밖 부속은 §17.5.1 ⑤) | `prep.page_info_removed_lines`·`prep.page_info_removed_chars` |
| 1 | 표 | HTML 표·괘선 표 | §17.5.2 — 모든 표를 GFM 으로 | `prep.tables_by_outcome_tables` |
| 2 | 태그 판정 | 표·코드 울타리 밖 | 알려진 요소 이름(`tables.html_elements`) + 속성 꼴만 태그. 태그가 아닌 것: 가림 표지(`tables.mask_tag_map` 의 표지 — **대문자 정확 일치만**, 6a 에서 바뀜)와 원천 규칙 `form_field_tags` 의 소문자 양식 칸(속성 없는 그 꼴 그대로 — 행정규칙 서식의 `<date>`·`<address>` 등, D2-0325 ② 「소문자 양식 칸은 가림 표지가 아님」). 표기 변형을 대문자로 모으는 규칙은 없음(D2-0325 ② 가 삭제 — 감사 CL4). 태그는 지우고 안 글자는 남김: `<br>`·`<p>`·`</p>`·`<div>` → 줄바꿈, `<li>` → `- `, `<img>` 는 지움(그림 자리 표시도 학습 글에 남기지 않음 — D2-0288 ②) | `prep.tags_removed_items` |
| 3 | 엔터티 | 코드 울타리 밖 | HTML5 이름·숫자 엔터티를 풂, 고정점까지 `hygiene.entity_max_passes` 번. 푼 결과의 `<!--` 는 `<\!--`(방언 v1 무력화 — ingest.md §4.1 (마)). 모르는 엔터티 꼴(HTML5 이름이 아닌 `&이름;`)은 그대로 둠 — 이름이 대응표 `tables.entity_keep` 에 있으면 원천의 글(옛 인쇄 약어 `&c;`·SGML 그리스 문자 `&agr;` 같은 꼴)로 보고 게이트에서 빼고 따로 셈, 없으면 게이트 칸 `markup` 이 세어 멈춤(§17.3.3) | `prep.entities_unescaped_items` · `prep.entities_kept_items` |
| 4 | 태그 다시 판정 | 〃 | 3 이 만든 태그를 2 의 규칙으로 한 번 더(순서를 뒤집으면 `&lt;img …&gt;` 사고 — 꼴 F5) | (2 와 같은 칸) |
| 5 | NFC | 전부 | | |
| 6 | 명시 대응표 | 코드 울타리 밖 | `tables.char_map`(전각 ASCII·꺾쇠 변이·가운뎃점 변이·`㈜`→`(주)` 등 — NFKC 대신, D2-0323 ①) | `prep.char_map_chars` |
| 6a | 가림 표지 → 가상 값 | 코드 울타리·수식 구간 밖(안의 표지는 그대로 두고 셈 — 게이트도 같은 구간을 보호, 감사 CL41) | §17.3.4 — 대응표(`tables.mask_tag_map`)의 대문자 표지(정확 일치)를 8종 가운데 하나(+ 꼴) 또는 지움으로 읽어 원천 방식(`mask_style`)대로 바꾸고 자리를 속성 `surrogate`·`court_masked` 로 표시 | `prep.surrogate_places`·`prep.surrogate_docs` |
| 7 | 자모 되돌림 | `restore_jamo` 원천 | NFC 뒤에도 조합되지 않은 결합 자모 연속열을 `tables.jamo_restore` 로 호환 자모로(초성+중성이 이어진 옛 한글 블록은 그대로). 되돌린 뒤에도 결합 자모가 남은 문서는 `labels.exclude_reason = jamo_unrestored`(D2-0323 ③) | `prep.jamo_restored_chars`·`prep.jamo_unrestored_docs` |
| 8 | 사설영역(PUA) | 전부 | 원천 `pua_family` 의 표를 차례로: 표에 바꿀 글자가 있으면 바꾸고, 빈칸이면 지움. 어느 표에도 없는 코드는 지우고 셈 | `prep.pua_mapped_chars`·`prep.pua_removed_chars`(하위 키 §17.15) |
| 9 | 제어·안 보이는 글자 | 전부(코드 울타리 안 포함) | NUL → 공백 1칸(`hygiene.nul`). `math` 원천의 망가진 LaTeX 명령 복원(§17.9) 뒤 그 밖 C0(줄바꿈 제외 — 탭은 코드 울타리 밖에서 공백 1칸, 안에서는 둠)·C1·U+FFFD·U+FFFE·U+FFFF·폭 없는 글자(U+200B–200F·U+2060–2064·U+FEFF)·소프트 하이픈(U+00AD) 지움, U+2028·U+2029 → 줄바꿈, 폼 피드 → 빈 줄 | `prep.control_removed_chars{class}` |
| 10 | 특수기호 | 코드 울타리·수식 구간 밖 | §17.3.2 | `prep.symbols_removed_chars` |
| 11 | 공백 | 〃 | NBSP·U+3000·U+2007·U+202F → 공백. 줄 안 공백 2칸 이상 → 1칸(줄머리의 목록 들여쓰기는 보존, GFM 표 줄도 같은 규칙). 줄끝 공백 지움, 빈 줄 여럿 → `hygiene.max_blank_lines`, 문서 앞뒤 공백 지움 | `prep.whitespace_fixed_places` |
| 12 | 「다.」 뒤 공백 | 코드·표·수식 밖 | `hygiene.sentence_gap_after_da` 가 true 면 앞 글자가 한글 음절인 「다.」 바로 뒤에 한글 음절이 붙어 있을 때 공백 1칸. 줄머리·공백 뒤의 홑 「다.」(목록 번호)는 앞 글자 조건으로 빠짐 | `prep.sentence_gaps_inserted_places` |
| 13 | PII | 본문 | §3.3 그대로(설정 `pii_mask` 가 빈 목록이면 가리지 않고 `labels.pii` 만) | `prep.pii` |
| 14 | 게이트 | 전체 | §17.3.3 의 남은 수 = 0 | `prep.gate_left_chars`·`prep.gate_left_items` |

손대지 않는 것(설계 범위 — 꼴 §1.5 추천): 줄 끝 하이픈(영어 책 감시만), 자간 벌어진 표제(셈만 — `prep.letter_spaced_lines`), 띄어쓰기(문서마다 한 음절 어절 비율을 셈만 — `prep.spacing_one_syllable_docs`, 보정은 판 3), 탭 정렬 표(표로 추정하지 않음), 글로 펴진 표(국가기록물·019 — 되살릴 수 없음, 줄머리 `<표`·`[표` 줄 수만 셈).

#### 17.3.1 대응표 파일 — 자리·형식

- **자리**: `recipes/police/clean_tables/`(인스턴스 층 — 사람이 읽고 고치는 선언, 코드에는 원천 이름도 글자 목록도 없음). 설정 `clean.tables.<이름>`(PUA 표는 `clean.tables.pua.<계통>`) = `{path, sha256}`. 도구는 파라미터로 경로·해시를 받아 precheck `inputs.tables_digest` 에서 파일 sha256 을 대조하고 `inputs.tables_format` 에서 아래 형식을 봅니다 — 파일이 없거나·해시가 다르거나·`sha256: null` 이거나·형식이 틀리면 모두 **`table_file_invalid`**(오류 이름 하나 — 사용성 UX1; 문구가 네 까닭을 가름, §17.14). 해시가 파라미터(실행 키)에 들어가므로 **표를 고치면 그 표를 쓰는 정제 실행이 다시 돕니다**(의도된 일 — 표가 곧 규칙).
- **해시 꼴**: `"sha256:<소문자 16진 64자>"`(원천 규칙 `page_overlap_list` 의 `sha256` 과 같은 꼴 — 감사가 이미 본 값 `clean.source_rules.police_journal.page_overlap_list.sha256`).
- **표를 고친 뒤 해시를 고치는 순서**(사용성 UX2 — 표·PUA 표·겹침 목록 셋이 같음):
  1. 파일을 고침(형식은 아래 — 글자는 `U+XXXX`).
  2. `sha256sum <파일 경로>` 로 해시를 잼.
  3. 그 값을 `sha256:` 을 붙여 적음 — 저장소의 규칙을 바꾸는 개발자는 `recipes/police/config/clean.yaml` 의 그 줄(`clean.tables.<이름>.sha256` · `clean.tables.pua.<계통>.sha256` · `clean.source_rules.<원천>.page_overlap_list.sha256`), 자기 기계에서만 바꾸는 운영자는 `recipes/police/config.local.yaml` 에 같은 키 경로로.
  4. 같은 `pmodel run clean …` 명령을 다시 냄(표본부터 — §17.2). 표가 틀리면 precheck 가 쓰기 전에 멈춤(PR-41).
- **공통 형식**: UTF-8·LF. `#` 로 시작하는 줄은 주석. 탭으로 가른 표(`.tsv`)는 첫 비주석 줄이 머리. 글자는 언제나 `U+XXXX` 로 적음(안 보이는 글자·결합 글자를 파일에 그대로 쓰지 않음), 여러 글자는 `U+XXXX U+YYYY`, 범위는 `U+XXXX..U+YYYY`. `from` 은 코드포인트 오름차순·겹침 없음(시험이 확인).

| 파일 | 열 | 뜻 |
|---|---|---|
| `char_map.tsv` | `from`(한 글자) · `to`(0자 이상 — 빈칸 = 지움) · `class`(`fullwidth`·`bracket`·`middle_dot`·`space`·`compat_symbol`·`other`) · `basis` | NFC 뒤 명시 대응. 법령 구조 기호(①·ㄱ·㉠·²)는 이 표에 넣지 않음(NFKC 가 깨뜨리는 것 — 선행 §0 ①) |
| `symbol_keep.tsv` | `range` · `category`(설정 `hygiene.symbol_keep_categories` 의 값) · `basis` | §17.3.2 — 대상 범주 밖 글자를 적으면 형식 오류(남길 필요가 없는 줄) |
| `symbol_extra_targets.txt` | 줄마다 `U+XXXX`(+ `#` 주석) | 일반 범주로는 대상이 아니지만 지울 글자(§17.3.2) — 첫 판 = `U+203B`(※) 하나 |
| `surrogate_names.tsv` | `kind`(`surname`·`given`) · `value` · `weight`(양의 정수 — 고르는 비중) · `basis` | 가상 이름(§17.3.4). 형식 검사: 네 열이 모두 있고(설정 주석의 열 목록과 같음 — 감사 CL25), 두 kind 가 모두 있고, 값이 한글 음절만(성 1~2자·이름 1~3자), 같은 kind 안 중복 없음, `weight` ≥ 1. 첫 판 내용은 공개 통계의 흔한 성(인구 비율 가중)·흔한 이름(모두 1 — 균등)(출처를 `basis` 에) — 구현 회차가 채움 |
| `surrogate_regions.tsv` | `sido` · `sigungu` · `basis` | 가상 주소(§17.3.4 — 설정 `hygiene.mask_surrogate.synthetic.ADDRESS.region` 이 이 표 이름을 가리킬 때, 감사 CL26). 행정 구역 이름만(도로명·번지 없음 — 사람 결정 D2-0327 ③). 기준일 **2023-12-31**(사람 결정 D2-0331 ② — §17.3.4 「주소」). `sigungu` 빈 칸 = 시·군·구가 없는 시·도(§17.3.4) |
| `jamo_restore.tsv` | `from`(결합 자모) · `to`(호환 자모) | NFKC 역표 94쌍. 시험이 그 실행의 `unicodedata` 로 다시 만들어 같은지 봄 — 파이썬 판이 바뀌어도 이 파일이 정본 |
| `pua_<계통>.tsv` | `from` · `to`(빈칸 = 지움) · `meaning`(`bullet`·`quote_open`·`quote_close`·`ligature`·`formula`·`decoration`·`unknown`) · `confirmed`(true = 앞뒤 글자·글꼴표로 확인) · `basis` | `confirmed = false` 인 줄은 `to` 가 빈칸이어야 함(확인 안 된 뜻으로 글자를 바꾸지 않음 — 지우기만). 글머리(`bullet`)는 특수기호 규칙상 남기지 않으므로 지움 |
| `html_elements.txt` | 줄마다 요소 이름(소문자) | 태그 판정의 요소 목록 |
| `entity_keep.tsv` | `name`(엔터티 이름 — `&`·`;` 없이, 영문자로 시작하는 영문자·숫자) · `basis`(원천과 뜻 — 어느 원천의 어떤 글인지) | 위생 3 이 풀지 못하는 엔터티 꼴 가운데 **원천의 글이라 그대로 둘 것**(2026-11-02 — 구텐베르크 `&c;`·pes2o `&agr;` 가 실데이터 정제에서 게이트를 멈춘 꼴). 형식 검사: `name` 중복 없음, HTML5 엔터티 이름이면 형식 오류(풀리는 이름을 「그대로 둠」에 적는 모순). 숫자 엔터티(`&#…;`)는 적을 수 없음(풀지 못한 숫자 엔터티는 언제나 멈춤). 바꿀 글자로 대응시키는 칸은 두지 않음 — 뜻이 확인되면 그 글자를 `char_map` 처럼 따로 정하는 일은 다음 판 |
| `mask_tag_map.tsv` | `tag`(원천 표지 이름 — 대문자·숫자·밑줄, 꺾쇠 없이) · `kind`(`NAME`·`PHONE`·`ADDRESS`·`DATE`·`CHARGE`·`PASSWORD`·`NUMBER`·`UNK`·`delete`·`keep`) · `form`(그 종류 안의 꼴 — `PHONE`: mobile·landline, `ADDRESS`: region·email·url, `DATE`: date·birth, `NUMBER`: plain·card·account·resreg, 나머지는 빈칸) · `basis` | 원천 표지 → 8종(+ 꼴) 또는 지움(§17.3.4, D2-0325 ②·사람 결정 D2-0327 ①). 첫 판 = D2-0325 의 8종 + 대체 조사 §0 ① 의 실측 표지(구현 회차가 그 조사 §9 [2] (가)의 대응으로 채움 — 주민등록번호 표지는 `NUMBER/resreg`, D2-0327 ④). 형식 검사: `tag` 중복 없음, 쓰인 (kind, form) 마다 `hygiene.mask_surrogate` 의 두 방식에 값이 있음(`delete`·`keep` 은 값이 필요 없음, `form` 빈칸). **`keep`** = 가림 표지가 아니라 원천의 글(약어·이름표 — 2026-11-02 실측 `<IMF>`·`<OECD>`·`<ODA>`·`<TABLE_NAME>`, `mask_tags` 원천): 글자 그대로(꺾쇠 포함) 두고 바꾸지도 세어 멈추지도 않음(§17.3.4), `basis` 에 그 원천과 까닭을 적음 |
| `surrogate_titles.txt` | 줄마다 호칭 낱말 | `same_value = title_key`(사람 결정 D2-0327 ②) 일 때 이름의 같은 값 열쇠(§17.3.4). 첫 판 = 대체 조사 §9 [1] (다)의 예(위원·위원장·고객님·상담사·씨 …) |
| `latex_commands.txt` | 줄마다 명령 이름 | §17.9 의 복원 대상 |
| `context_dependent_phrases.txt` | 줄마다 문구 | §17.4 `context_dependent` |
| `ad_keywords.txt` | 줄마다 낱말 | §17.8 — 사람이 정식으로 정할 목록(지금은 조사의 임시 목록) |

#### 17.3.2 특수기호 — 무엇을 남기고 무엇을 지우나(D2-0323 ②·D2-0325 ①, 감사 CL2)

- **지울 수 있는 글자(대상)** = ① 유니코드 일반 범주 `So`(기타 기호)·`Sk`(수식 기호 — 악센트 등)·`No`(기타 숫자 — 위첨자·분수·원문자 숫자 등) 가운데 **U+0080 이상**인 글자 ∪ ② `tables.symbol_extra_targets` 의 글자(첫 판 = ※ U+203B — 범주가 문장부호 `Po` 라 ① 에 들지 않아 따로 적음). 코드 울타리·수식 구간 밖만.
  - **ASCII 는 대상이 아님**(U+0000–007F): `^`·`` ` `` 는 범주 `Sk` 지만 인라인 코드·지수·마크다운 문법 글자라 지우지 않습니다(감사 CL2). 전각 `＾`·`｀` 는 6(대응표)이 먼저 ASCII 로 바꾸므로 같은 결과.
  - 그 밖의 범주 — 글자(L*)·숫자(`Nd`·`Nl`)·문장부호(P*, ※ 만 예외)·수학 기호(`Sm`)·통화(`Sc`)·공백 — 는 대상이 아닙니다(문장부호의 이체는 대응표로만 모음). 그래서 `Å`(글자)·`‰`(문장부호)는 처음부터 남습니다.
- **남기는 것** = 대상 가운데 `tables.symbol_keep` 의 범위. 범주(사람 값 `hygiene.symbol_keep_categories`)와 뜻:
  - `math` — 대상 범주 안의 수학 쓰임: 위첨자·아래첨자 숫자(`²`·`₂` 등 — `No`, D2-0269 의 위·아래첨자 보존)·분수(`½` 등 — `No`). `Sm`(∑·≤ 등)은 처음부터 대상 밖.
  - `clause_number` — 번호 표지: 원문자 숫자 `①`…(`No` — 법령 항 번호), 원문자 한글 `㉠`…(`So`)·괄호 숫자 `⑴`…(`No`)·괄호 영문 `⒜`…(`So`)(사람 결정 D2-0325 ① — 감사 CL6 은 이 결정으로 풀림: PR-14 의 「㉠ 그대로」가 맞음).
  - `quote_bracket` — 「」『』(문장부호라 대상 밖이지만 PUA·대응표의 목적지라 범주로 둠 — 확인용).
  - `mask_symbol` — ○·△(`So`, D2-0266 이름 가림 기호; 법원식 대체 값 「김○○」 의 ○ 도 이것으로 남음 — §17.3.4).
  - `unit` — CJK 호환 단위 블록(U+3380–33FF 의 `㎞` 등 — `So`)·`℃`·`℉`(`So`)·`°`(U+00B0 — `So`, 감사 CL2 가 짚은 빠짐). `Å`·`‰` 는 대상 밖이라 이 범주에 적지 않음.
  - `currency` — `Sc` 는 대상 밖(범주는 확인용).
- **그 밖의 대상 글자**(■□●▶※·이모지·™·표 처리 뒤 남은 괘선 글자 등)는 지우고 셉니다(`prep.symbols_removed_chars` — 하위 키 §17.15). 지운 자리에 공백이 겹치면 11 이 한 칸으로 줄임.
- 바꿀 것은 먼저 바뀝니다: 6(`㈜`→`(주)`)·8(PUA 따옴표 → 「」) 이 10 보다 앞.
- **□·■ 글머리**(행정 문서 줄머리 기호): 결정대로 지움(줄 구조는 줄바꿈으로 남음 — D2-0323 ② 「나머지 삭제」, §17.24 에서 사람 몫이 아님으로 옮김 — 감사 CL19). 원천별로 지운 수를 보고해 표본으로 확인.

#### 17.3.3 차단 게이트 — 남은 수 0(D2-0260 (나))

postcheck `prep.hygiene_gate`: 모든 출력 문서(제외 표시 문서 포함 — 본문이 남으므로)에서 아래가 0. 하나라도 있으면 `postcheck_failed`(manifest 를 쓰지 않음). 셈은 `prep.gate_left_chars{class}`·`prep.gate_left_items{class}`. 같은 판정 함수를 `cross` 가 학습 QA 기록에도 씁니다(글은 고치지 않고 표시만 — §17.7.1, D2-0325 ③).

| 묶음(`class`) | 0 이어야 할 것 | 보호(셈에서 빠짐) |
|---|---|---|
| 글자(`char`) | C0(줄바꿈 제외, 코드 울타리 안의 탭 제외)·C1·U+FFFD·U+FFFE·U+FFFF·PUA(평면 0·15·16)·폭 없는 글자·소프트 하이픈·U+2028·U+2029 | 없음(코드 울타리 안도 0) |
| 기호(`symbol`) | 대상(§17.3.2) 가운데 남김 목록 밖 | 코드 울타리·수식 구간 |
| 자모(`jamo`) | 결합 자모 — `restore_jamo` 원천에서 `jamo_unrestored` 표시가 없는 문서 | 옛 한글 원천(선언 없음)·`jamo_unrestored` 문서(표시로 갈음) |
| 마크업(`markup`) | 좁은 판정의 HTML 태그·HTML 엔터티 꼴(`&이름;`·`&#숫자;`·`&#x16진;`)·`<!--`·쪽 표식·그림 표식 | 코드 울타리(태그·엔터티만), 원천 규칙 `form_field_tags` 의 양식 칸, 대응표 `tables.entity_keep` 의 이름인 `&이름;`(그대로 둔 원천 글 — 셈은 `prep.entities_kept_items`) |
| 가림 표지(`mask`) | 대응표(`tables.mask_tag_map`)의 표지(`kind = keep` 줄은 빼고 — 원천 글이라 남는 것이 맞음) — 모든 원천(6a 가 모든 원천에 돎) · `mask_tags` 원천의 대응표에 없는 대문자 꺾쇠 낱말(멈춤 — §17.3.4) | 코드 울타리·수식 구간(6a 가 바꾸지 않는 구간과 같음 — 감사 CL41; 수식 원천과 가림 표지 원천은 지금 겹치지 않음, 안의 표지 수는 `prep.surrogate_places.skipped_protected`) |
| 공백(`space`) | 줄끝 공백·빈 줄 여럿·줄 안 공백 2칸+ | 코드 울타리·수식 구간·줄머리 목록 들여쓰기 |
| 쪽 정보(`page`) | md 입력 문서: 그 문서 `page_parts` 의 header·footer·page_number 글과 같은 줄, 쪽 경계의 쪽 번호 줄(§17.5.1 ③) | 없음 |

그리고 `prep.hygiene_idempotent`: 출력 본문에 2~12(6a 포함 — 표지가 없으니 바뀌지 않음)를 다시 돌리면 바뀌지 않음(정규화의 고정점).

**게이트가 실패했을 때**(사용성 UX9):

- **남는 것**: 산출 디렉터리는 승격되지 않아(`manifest.json` 없음 — spine 쓰기 규약) 그 안의 `measures.json` 은 남지 않습니다. 대신 실행 자리 `<run_dir>/status.json`(표본이면 `status.sample.json` — spine.md §5.4)의 `failures[]` 에 칸마다 한 줄 `{item: "prep.hygiene_gate", error: "postcheck_failed", message, recovery}` 를 싣고, 남은 자리 목록을 `<run_dir>/gate_left.jsonl`(문서 id·칸·글자 코드 `U+XXXX`·좌표, 칸마다 앞 1,000줄 — 글은 싣지 않음)에 씁니다. 재개 영수증(`_partial/<key>/clean/`)은 남지만, 대응표 해시가 실행 키라 표를 고치면 전부 다시 돕니다.
- **문구**(문안 — 정본은 구현 커밋의 tool.toml `[errors].postcheck_failed.recovery` 와 이 칸 이름별 끝말): 「정제 뒤 학습 글에 남으면 안 되는 것이 `<칸>` 에 `<n>` 개 남았습니다(문서 `<k>` 개, 예 `<문서 id>` 의 `U+XXXX`). 무엇이 남았는지는 `<run_dir>/gate_left.jsonl` 에 있습니다. 」 + 칸별 고칠 자리:
  - `char`·`symbol` → 「그 글자를 바꿀 글자가 있으면 `clean_tables/char_map.tsv`(PUA 면 그 원천의 `pua_<계통>.tsv`)에, 남겨야 할 기호면 `symbol_keep.tsv` 에 한 줄을 더하고 해시를 고친 뒤(§17.3.1 순서) 다시 실행합니다」
  - `jamo` → 「이 원천이 옛 한글 원천이 아니면 설정 `clean.source_rules.<원천>` 에 `restore_jamo: true` 를 더합니다(옛 한글이면 더하지 않음)」
  - `markup` → 「태그로 잡힌 것이 원천의 양식 칸이면 `clean.source_rules.<원천>.form_field_tags` 에, 진짜 HTML 이면 `html_elements.txt` 에 요소 이름이 있는지 봅니다. 풀지 못한 엔터티 꼴 `&<이름>;` 이 원천의 글(옛 인쇄 약어 등)이면 `entity_keep.tsv` 에 그 이름과 근거를 더하고 해시를 고친 뒤(§17.3.1 순서) 다시 실행합니다」
  - `mask` → 「원천 `<원천>` 에 대응표에 없는 가림 표지 `<이름>`(`<n>` 개)가 있습니다. `recipes/police/clean_tables/mask_tag_map.tsv` 에 그 표지를 8종 가운데 하나(또는 `delete`)로 대응시키는 줄을 더하고 해시를 고친 뒤(§17.3.1 순서) 다시 실행합니다. 가림 표지가 아니라 원천의 글(약어·이름표 — `<OECD>` 같은 꼴)이면 그 표지를 `keep` 으로 적습니다(그 원천의 표지 대부분이 글이면 `mask_tags` 선언을 다시 봅니다)」
  - `space`·`page` → 「도구 결함입니다(규칙이 고정점에 이르지 못함) — `<run_dir>/gate_left.jsonl` 을 붙여 구현 담당에게 알립니다」

#### 17.3.4 가림 표지 → 가상 값(사람 결정 D2-0325 ②·D2-0327 ①~⑤ — 위생 6a)

D2-0080 ⑫ 「중립 표기 하나로 통일」을 대체합니다(D2-0325 ②). 같은 결정의 뒷부분 「가림 표지가 짙은 문서의 상한」(설정 `mask_tag_density_max`)은 사람 결정 D2-0327 ⑤ 로 삭제됐습니다 — 판 2 는 그 키를 읽지 않고 원천 규칙 `mask_tag_density` 도 없습니다(키를 지우는 일은 판 1 키 정리 커밋 — §17.26). 값·목록·원천별 방식의 정본은 설정 `clean.hygiene.mask_surrogate`·`clean.tables.mask_tag_map`·`surrogate_names`·`surrogate_regions`·`surrogate_titles`·`clean.source_rules.<원천>.mask_tags`·`mask_style`(여기에 값을 다시 적지 않음 — 꼴·자리 수·범위는 모두 그 설정에). 세부값의 근거는 대체 선행 `docs/research/2026-11-02_surrogate-replacement.md`(아래 「대체 조사」) §6·§8.

- **무엇을 — 대응표**(사람 결정 D2-0327 ①, 대체 조사 §0 ①·§9 [2]): D2-0325 ② 의 8종만으로는 원천의 밑줄 표지(민원 상담의 `<MOBILE_NUMBER>`·`<BIRTH_NUMBER>`·`<CARD_NUMBER>`…, RAG·121 의 `<EMAIL>`·`<CELL_PHONE>`·`<BANK_ACCOUNT>` — 20종 넘게, 수는 그 조사 §0 ① ㉠)가 대체도 차단도 되지 않고 글자 그대로 남습니다. 그래서 `tables.mask_tag_map` 이 **원천 표지 이름 → 8종 가운데 하나(+ 꼴) 또는 「지움」** 을 정합니다(예 `MOBILE_NUMBER → PHONE/mobile`, `FAX_NUMBER → PHONE/landline`, `CARD_NUMBER → NUMBER/card`, `EMAIL_ADDRESS → ADDRESS/email`, `BIRTH_NUMBER → DATE/birth`, `RESREG_NUMBER → NUMBER/resreg` — 회차 3 문안의 「지움」은 D2-0327 ④ 「주민번호류 꼴」로 바뀜). 대응표의 표지와 **정확히 같은 글자열**(`<` + 이름 + `>`)만 바꿉니다 — 소문자(`<date>` — 행정규칙 서식의 양식 칸)·다른 철자·꺾쇠 변이를 모으는 규칙은 없습니다(감사 CL4 삭제). 다만 위생 3(엔터티 풀기 — `&lt;NAME&gt;`)·6(대응표의 전각 → ASCII — `＜NAME＞`)은 모든 글에 같게 도는 일반 규칙이라, 그 뒤에 정확 일치가 된 표지는 바뀝니다(6a 가 6 뒤에 놓인 까닭).
- **대응표에 없는 표지 → 멈춤**(D2-0327 ①): 원천 규칙 `mask_tags: true` 를 선언한 원천(대문자 가림 표지를 쓰는 원천 — 설정 주석의 실측 원천)에서 대문자 꺾쇠 낱말(`<` + 대문자로 시작하고 대문자·숫자·밑줄만 + `>`)이 대응표에 없으면 차단 게이트 칸 `mask` 가 0 이 아니게 되어 정제가 멈추고, 실패 문구가 그 표지 이름과 수를 알립니다(§17.3.3 — 대응표에 한 줄을 더하는 것이 고칠 자리). 이 멈춤 규칙은 그대로이고, 대응표의 셋째 갈래 **`keep`**(2026-11-02 — 설계 범위)은 「가림 표지가 아닌 원천 글」을 사람이 표에 적어 멈춤을 푸는 자리입니다: 그 표지는 글자 그대로 남고(6a 가 바꾸지 않음, 태그 판정 2 도 태그로 보지 않음), 게이트 칸 `mask`·`cross` 의 기록 표시 `mask_tag` 에 들지 않으며, 입력에 나온 수만 `prep.mask_tag_items` 에 셉니다. D2-0327 ① 의 「8종 또는 지움」은 가림 표지에 대한 결정이고 `keep` 은 가림 표지가 아니라고 적는 줄이라 그 결정을 넓히지 않음 — 표본에서 `keep` 표지의 앞뒤 글을 보고 가림 표지로 보이면 8종·지움으로 고침 선언하지 않은 원천의 대문자 꺾쇠 낱말(KCI `<ABSTRACT>`·매뉴얼 `<VIP>`)은 원천의 글이라 그대로 두고 셈만(`prep.uppercase_angle_items`). 대응표의 표지는 어느 원천에서든 바뀜.
- **원천 방식**(`mask_style`): `court` = 법원식 익명 표기(판결·수사·범죄 원천 — 실존 인물과 범죄가 이어지지 않게), 적지 않으면 `synthetic` = 가상 값(일반 분야). **지금 `court` 를 적은 원천은 없음**: 판결·수사·범죄 원천은 원천이 이미 법원식으로 익명화해 들어와(판례 「피고인 1」·「공소외 1」, 형사법 「김○」 — 대체 조사 §0 ⑤ ㉠) 대문자 가림 표지가 없습니다. 법원식 꼴은 이름 「성○○」, 전화·주소·번호 「(… 생략)」(법원도서관 비실명 꼴 = 판례 원천 실측 꼴), 날짜·금액·비밀번호는 일반 규칙의 가상 값(법원 기준이 날짜·금액을 비실명 대상으로 두지 않음 — 대체 조사 §3.1·§7).
- **종류별 값**(키 = `hygiene.mask_surrogate.<방식>.<종류>` — 꼴·범위·목록은 그 설정에만): 이름 = 목록(`tables.surrogate_names`)에서 성과 이름을 골라 붙임 · 전화·번호·비밀번호 = 설정의 꼴 문자열(`patterns`)대로 **실제와 같은 자리 수·꼴**(사람 결정 D2-0327 ④ — 아래 「번호 꼴과 검증 숫자」) · 날짜 = 문서마다 만든 기준일에서 등장 순서대로(D2-0327 ③ — 가리지 않은 날짜는 옮기지 않음) · 주소 = 시·도와 시·군·구 이름만(D2-0327 ③), 이메일·누리집 주소는 예약 도메인 · 금액 = 단위 「원」까지 넣는 꼴(D2-0327 ④ — 원천 표지가 「원」까지 가림, 대체 조사 §0 ④) · `<UNK>` = 지움.
- **번호 꼴과 검증 숫자**(사람 결정 D2-0327 ④ + 조율자 기본값 「검증 숫자가 있는 번호는 검증 숫자를 일부러 틀리게」):
  - **꼴 문자열의 자리 표시 — 닫힌 목록 열둘**(감사 CL43 — 설정의 모든 꼴 문자열(`patterns`·`forms`·`format`·`birth_format`·`email`·`url`·법원식 `NAME`)은 이 목록만 씀. 목록 밖 표시, 또는 아래 「쓰는 자리」 밖에 쓴 표시는 precheck `params.schema` → `param_invalid`. 그 밖의 글자(붙임표·「원」·「월」 등)는 그대로 씀. `patterns`·`forms` 가 여럿이면 먼저 씨앗으로 하나를 고름 — **꼴이 하나뿐이면 꼴 고르기에 바이트를 쓰지 않음**(감사 CL54)):

    | 표시 | 뜻 | 바이트 쓰임(열쇠 바이트열에서 차례로 — 아래 「결정성」) | 쓰는 자리 |
    |---|---|---|---|
    | `{dN}` | 숫자 N 자리(N = 1~19) | 자리마다 1바이트 mod 10 | 전화·번호·비밀번호 |
    | `{nN}` | 0·1 로 시작하지 않는 숫자 N 자리(N = 1~19 — `{dN}` 과 같음, 감사 CL55) | 첫 자리 = 2 + (1바이트 mod 8), 나머지 자리마다 1바이트 mod 10 | 전화·번호 |
    | `{aN}` | 영문 소문자 N 자(N = 1~19) | 글자마다 1바이트 mod 26 → a~z(모듈로 치우침은 고정 벡터로 묶음) | 주소의 `email`·`url` |
    | `{area}` | 지역 번호 하나 | 8바이트 → 설정 `area_codes` 목록 고르기 | 유선 전화 |
    | `{birth}` | 가상 생년월일 YYMMDD(0 채움) | 8바이트 mod (`birth_range` 의 날 수 — 첫날·끝날 모두 포함, 감사 CL55) → 시작일 + 그 날 수 | `DATE.birth_format`·주민번호류 |
    | `{sex}` | 주민번호류 성별·세기 숫자 | 1바이트 mod 2 → 그 꼴의 `{birth}` 가 1900년대면 0 → 1·1 → 2, 2000년대면 0 → 3·1 → 4(감사 CL55) | 주민번호류(`{birth}` 뒤에만) |
    | `{c}` | 일부러 틀린 검증 숫자 | 아래 「일부러 틀리게 하는 법」 — 1바이트 | `check` 가 있는 꼴의 끝 한 자리 |
    | `{month}`·`{day}` | 만든 날짜의 월·일(0 채우지 않음 — 「3월 5일」) | 날짜 고르기(아래 「날짜·금액·주소·법원식 꼴」)가 정한 값 — 바이트를 더 쓰지 않음 | `DATE.format` |
    | `{won}` | 금액(원) — 세 자리마다 쉼표 | 아래 「금액」 | `CHARGE.forms` |
    | `{man}` | 금액(만 원 단위의 수) | 아래 「금액」 | `CHARGE.forms` |
    | `{surname}` | 성 하나 | 8바이트 → `tables.surrogate_names` 의 `surname` 가중 목록 고르기 | 법원식 `NAME` |

    (회차 4 첫 문안의 「여섯」과 설정의 `{m}`(월·만 두 뜻)·`{d}`·`{yy}{mm}{dd}`·`{a5}`·`{n:,}` 은 이 목록으로 바뀜 — `{m}` 은 월 `{month}`·금액 `{man}` 으로 갈라 한 이름이 두 뜻을 갖지 않게.)
  - **검증 숫자가 있는 번호와 그 규칙**(설정 `check` — 닫힌 목록 둘): `luhn` = 카드 번호의 검증 숫자(ISO/IEC 7812-1 의 Luhn mod 10 — 공개 규격) · `resreg` = 주민등록번호류 열세 자리의 마지막 검증 숫자(앞 열두 자리에 가중치 2,3,4,5,6,7,8,9,2,3,4,5 를 곱해 더한 값 S 에 대해 (11 − S mod 11) mod 10 — 법령에는 산식이 없고(주민등록법 시행규칙 제2조는 「13자리의 숫자」라고만 함) 널리 공개된 산식과 같음. 「일부러 틀림 = 실재 번호가 아님」은 **2020-10-05 이전에 부여된 번호에만** 성립 — 남는 위험 ②). 계좌 번호·전화 번호·뜻이 정해지지 않은 번호는 **공개된 공통 검증 숫자 규격이 없어** 꼴만 맞춥니다(은행 내부 검증은 은행마다 달라 계약이 다룰 수 없음). 검증 숫자 규칙이 있는 다른 번호(사업자등록번호 등)를 쓰는 표지가 나오면 그 꼴과 규칙을 이 닫힌 목록에 더하는 것은 계약 판 올림. 두 산식은 출처 조사(`docs/research/2026-11-02_surrogate-tables-sources.md` §6·§7)가 공개 산식과 대조함(Luhn = ISO/IEC 7812-1 부속서 산식, 주민번호류 = 공개 산식 — 둘 다 같음, 코드 고칠 것 없음).
  - **일부러 틀리게 하는 법**: `{c}` 자리를 뺀 나머지 숫자를 먼저 만들고(꼴 순서대로), 그 숫자로 맞는 검증 숫자 k 를 계산한 뒤, 열쇠 바이트열의 다음 바이트 b 로 **(k + 1 + (b mod 9)) mod 10** 을 씁니다(괄호대로 — b mod 9 를 먼저, 감사 CL44) — 언제나 k 와 다르고(1~9 만큼 밀림), 씨앗에서만 정해집니다. 그래서 만든 카드·주민번호류는 그 검증 규칙으로 **언제나 틀린 번호**이고, 같은 문서 씨앗으로 두 번 돌리면 결과 바이트가 같습니다(PR-54). 틀리게 만든 자리 수는 `prep.surrogate_places.check_digit_broken` 에 셈.
  - **날짜·금액·주소·법원식 꼴**(감사 CL43 — 설정 값은 그 설정에만, 여기는 고르는 법):
    - **날짜 기준일**: 문서 열쇠 `DATE` 의 바이트열 첫 8바이트(빅 엔디언 정수) mod (설정 `DATE.range` 의 첫날~끝날 날 수, 끝날 포함) → 첫날 + 그 날 수 = 기준일. 첫 날짜 표지 = 기준일, i 번째(i ≥ 2) = 앞 날짜 + 간격, 간격 = 열쇠 `DATE#<i>` 의 첫 8바이트 mod (`step_days` 의 큰 값 − 작은 값 + 1) + 작은 값. 날짜가 `range` 의 끝날을 넘어도 자르지 않음(순서가 먼저 — 넘는 폭은 표지 수 × 큰 간격 이하). 꼴은 `DATE.format`(`{month}`·`{day}`).
    - **생년월일**(`DATE/birth`): `{birth}` 하나로(설정 `birth_format`) — 같은 값 규칙은 「나머지」(같은 원천 표지 같은 값). 같은 문서의 주민번호류 앞 여섯 자리와 맞추지는 않음(열쇠가 달라 따로 고름 — 원천 표지끼리의 관계를 모름).
    - **금액**: 먼저 8바이트로 `forms` 가운데 하나를 고름(지금은 꼴 사이 균등). `{won}` 꼴이면 다음 8바이트 mod (⌊(`n_range` 큰 값 − 작은 값) ÷ `n_step`⌋ + 1) = k → 금액 = 작은 값 + k × `n_step`(원). `{man}` 꼴이면 만 단위 수를 따로 고름: 다음 8바이트 mod (⌊큰 값 ÷ 10,000⌋ − ⌈작은 값 ÷ 10,000⌉ + 1) + ⌈작은 값 ÷ 10,000⌉ — 그래서 `n_step` 과 맞물리지 않아도 언제나 만 원의 정수배이고 `n_range` 안. `n_range` 안에 만 원의 정수배가 없으면 `{man}` 꼴은 고르지 않음 — 꼴 고르기의 mod 는 **남은 꼴의 수**로 함(남은 꼴이 하나면 바이트를 쓰지 않음, 감사 CL55; 모든 꼴을 쓸 수 없으면 `param_invalid`).
    - **주소**: `region` = 열쇠의 8바이트로 `tables.surrogate_regions` 의 한 줄(시·도 + 공백 + 시·군·구, 가중 없음 — `sigungu` 칸이 빈 줄은 시·도 이름 하나만 쓰고 뒤 공백을 붙이지 않음: 세종특별자치시처럼 시·군·구가 없는 단층 시·도. 빈 칸 줄의 시·도는 표에 다른 줄을 두지 않음 — 표 형식 검사). 표의 행정구역 기준일 = **2023-12-31**(사람 결정 D2-0331 ② — 그날의 이름과 경계: 시·도 17, 광주·전남 따로, 전라북도, 대구 군위군, 인천 옛 구 — 출처 조사 §3. 가상 날짜 창(설정 `DATE.range`)의 끝과 같은 시점이라 한 문서 안에서 날짜와 지명이 어긋나지 않음. 날짜 창을 바꿀 때 이 기준일을 함께 바꿀지는 그때 사람 결정) · `email`·`url` = 그 꼴 문자열(`{aN}` 만 씀, 도메인 글자는 꼴 그대로). 어느 꼴을 쓸지는 대응표의 `form`(region·email·url)이 정함 — 씨앗으로 고르지 않음.
    - **법원식 꼴**: `NAME` = `{surname}` + 「○○」(설정 꼴), 전화·주소·번호 = 설정의 고정 글(「(… 생략)」 — 바이트를 쓰지 않음), 생년월일 = 설정 `court.DATE.birth` 의 고정 글 「○○년생」(감사 CL48 — 대체 조사 §6 ⑥·§8 「○○년생(법원식)」, 바이트를 쓰지 않음), 날짜·금액·비밀번호 = 일반 규칙(`synthetic`)의 값.
  - **비밀번호 자리 수**: 원천이 표지 앞 같은 줄 20자 안에 「N자리」(아라비아 숫자 1~8 또는 한·두·세·네·다섯·여섯·일곱·여덟)를 적어 두었으면 그 자리 수 — 숫자는 앞 경계를 지켜 읽음(바로 앞 글자가 숫자면 그 수 전체를 읽고 1~8 밖이면 쓰지 않음: 「12자리」를 「2자리」로 잡지 않음, 감사 CL55)(설정 `context_digits` — 원천이 남긴 사실이 먼저, 판정자 = 원천 글의 수사), 없으면 설정 `patterns` 가운데 씨앗으로.
- **글 맞춤**(설계 범위 — 대체 조사 §6):
  - 조사 맞춤(`josa_match`): 표지 바로 뒤가 받침을 정하는 조사(이/가·은/는·을/를·과/와·으로/로·이요/요·이에요/예요·이랑/랑)이면 받침이 맞는 후보에서만 고름(「로」 앞 ㄹ 받침은 맞는 것으로). 맞는 후보가 없으면 그대로 고르고 `prep.surrogate_places.josa_mismatch` 에 셈. 법원식 「성○○」 에는 조사 맞춤을 하지 않음(원천 조사를 그대로 둠 — 판례 원천의 꼴).
  - 한자 괄호(`drop_hanja_paren`): `<NAME>` 바로 뒤의 `(` + 한자(CJK 통합 한자·확장 A·호환 한자)만 + `)` 를 함께 지움(「김민준(李舜臣)」 처럼 어긋나지 않게).
  - `<UNK>` 가 발화 맨 앞(줄머리·`:` 뒤)에서 조사로 이어지면 그 조사까지 지움.
  - 날짜의 상대 기간 가림(민원 「《DATE》부터 적용」 — 「이번 달」 같은 말도 가림, 대체 조사 §0 ⑥)은 만든 날짜가 어색할 수 있음 — 남는 위험으로 둠(표본에서 셈하지 않음, 판정자가 없음).
- **같은 값 규칙과 우선순위**(감사 CL27 — 사람 결정 D2-0327 ② 「호칭 열쇠」가 기본):
  - **이름**(`NAME` — 설정 `same_value`, 지금 `title_key`): 표지 바로 뒤(공백 0~1칸 뒤)의 어절이 호칭으로 **시작하고 그 어절의 나머지가 비었거나 조사(위 조사 맞춤 목록 + 의·에게·께·께서·도·만·님 — 하나 또는 둘 이은 것)뿐이면** 뒤쪽 호칭, 표지 바로 앞 어절(공백 0~1칸 앞)이 호칭으로 **끝나면** 앞쪽 호칭(가장 긴 호칭 먼저, 호칭 목록 = `tables.surrogate_titles`). **둘 다 있으면 뒤쪽 호칭을 씀**(「<NAME> 고객님」·「<NAME> 위원」 처럼 호칭은 이름 뒤가 흔한 꼴 — 감사 CL45). 어절의 나머지 조건 때문에 「<NAME> 위원회」(나머지 「회」)·「<NAME> 씨름」 은 호칭이 아님(오인식 막음 — 그래도 남는 오인식은 같은 값 묶음이 틀리는 것뿐이고 글은 깨지지 않음). 열쇠 = `NAME@<호칭>` — 같은 문서에서 호칭이 같은 이름 표지는 같은 값. 호칭이 없으면 열쇠 = `NAME#<등장 순번>`(등장마다 새 값). **순번은 그 문서의 이름 표지 전체(호칭이 있는 것 포함)에서 입력 글 위치 순으로 1 부터 셈**(감사 CL53). `kind_per_doc`(열쇠 `NAME`)·`per_occurrence`(언제나 `NAME#<순번>` — 순번 정의는 같음)도 구현하고 설정으로 고름(시험이 셋 다 봄). 호칭 열쇠는 이름에만 씀 — 「<DATE> 위원회」의 「위원」 처럼 다른 종류가 호칭 낱말과 우연히 붙어도 열쇠가 바뀌지 않게.
  - **날짜**(`DATE/date`): 같은 값 규칙을 따르지 않음 — 문서 열쇠 `DATE` 로 기준일 하나를 고르고, i 번째 날짜 표지 = 기준일 + (그 앞까지 늘린 날 수의 합), 늘리는 날 수는 열쇠 `DATE#<i>` 로 설정 `step_days` 안에서(사람 결정 D2-0327 ③ 이 이김 — 회차 3 문안의 「종류마다 한 값」과 부딪치던 곳). 생년월일(`DATE/birth`)은 아래 「나머지」 규칙.
  - **나머지**(전화·주소·금액·비밀번호·번호·생년월일): 열쇠 = `<종류>/<꼴>:<원천 표지 이름>` — 한 문서 안 **같은 원천 표지는 같은 값**(D2-0325 ② 「같은 종류·같은 표지는 같은 값」 문구 그대로 — 상담에서 고객이 번호를 되풀이해 확인하는 꼴을 지킴), 다른 표지(`<PHONE_NUMBER>` 와 `<MOBILE_NUMBER>`)는 다른 값.
  - **조사 맞춤과 같은 값이 부딪칠 때**: 같은 값이 이깁니다. 한 열쇠의 값은 그 열쇠를 쓰는 **모든 등장의 받침 조건을 함께 만족하는 후보**에서 고르고(원천 글의 조사는 원래 값에 맞춰 적혀 있으므로 같은 사람이면 조건이 서로 맞음), 조건끼리 어긋나면(한 열쇠에 받침 있음·없음이 함께 요구됨 — 다른 사람이 한 열쇠로 묶였거나 원천 글이 틀린 곳) 첫 등장의 조건으로 고르고 나머지 등장을 `josa_mismatch` 에 셈. 값을 바꾸거나 조사를 고치지 않음.
  - 우선순위 한 줄: 종류별 규칙(날짜 순서) > 같은 값 열쇠 > 조사 맞춤 > 꼴 안의 무작위 선택.
- **결정성**(재실행 바이트 동일 — D2-0325 ②, 대체 조사 §5 — `random`·Faker 의 수열에 기대지 않음):
  - 열쇠 `k` 의 바이트열 = `sha256("surr-2" ‖ 0x00 ‖ <설정 seed 의 10진 글자> ‖ 0x00 ‖ <원천 id> ‖ 0x00 ‖ <출력 문서 id> ‖ 0x00 ‖ k ‖ 0x00 ‖ i)`(UTF-8 바이트, i 는 10진 글자) 를 i = 0, 1, … 차례로 이어 붙인 바이트. 열쇠 `k` 는 위 「같은 값 규칙」의 열쇠. 바이트는 앞에서부터 차례로 씀(꼴이 하나뿐이면 꼴 고르기에 바이트를 쓰지 않음 — 감사 CL54): 목록 고르기 = 다음 8바이트(빅 엔디언 정수) mod 목록 길이(가중 목록은 누적 가중치 위에서 — 모듈로 치우침은 시험이 고정 벡터로 묶음), 숫자 한 자리 = 다음 바이트 mod 10(`{nN}` 의 첫 자리는 2 + 다음 바이트 mod 8), 검증 숫자 = 위 「일부러 틀리게 하는 법」.
  - `surr-2` = 이 규칙의 판(코드 상수 — 회차 3 문안 `surr-1` 에서 번호 꼴·검증 숫자·같은 값 열쇠가 바뀌어 올림; 알고리즘을 바꾸면 판을 올리고 계약 판도 올림, measure `prep.surrogate_rule` 에 적음). 목록·꼴은 대응표 파일(sha256 — §17.3.1)·설정으로 고정이라 파이썬·라이브러리 판과 무관.
  - 문서 순서·샤드 경계·작업자 수·실행 기계와 무관(씨앗이 문서 id 와 문서 글로만 정해짐). 만든 문서(발췌 `#grp`·해설 `cmt:`)는 자기 id 로 — 발췌는 원 문단을 이은 뒤 6a 를 돌아 한 발췌 안에서 같은 규칙.
  - 설정 `seed` 를 바꾸면 모든 가상 값이 바뀜(결과 — 다시 돎).
- **표시**(D2-0325 ② 「가상 값 넣음」): 바꾼 자리마다 속성 `pmodel__prep__surrogate`(synthetic) 또는 `pmodel__prep__court_masked`(법원식)에 `[start, end, 1.0]`(출력 본문 좌표 — 코드포인트). 문서 단위 표시 = 그 속성이 비지 않음(혼합이 「가상 값 넣은 문서」를 빼고 비교할 때 이것을 읽음). 지움(`<UNK>`·대응표의 `delete`)은 자리가 없어 셈만(`prep.surrogate_places.deleted`).
- **남는 위험 — 실존 인물·실재 번호**(감사 CL31, 사람 결정 D2-0327 ④): ① 가상 이름이 실존 인물의 이름과 같을 수 있음 — 흔한 성·이름 조합이라 특정 인물을 가리키지 못하지만, 일반 분야 원천 안의 범죄 문맥(보도자료·민원의 사건 이야기)에 가상 이름이 들어가 실존 인물과 범죄가 우연히 이어지는 글이 될 수 있음. 실존 인물 제외 목록은 **두지 않음**(D2-0327 ④ — 국회의원 이름 제외 목록도 두지 않음, 사람 결정 D2-0331 ①; 가상 이름이 현직 의원 이름과 같아지는 정도는 출처 조사 `docs/research/2026-11-02_surrogate-tables-sources.md` §2.2 를 직접 확인). ② 전화·계좌 번호는 실제와 같은 꼴이라 실재 번호와 같아질 수 있음 — 한국에는 허구용으로 비워 둔 공식 번호 대역이 확인되지 않음(대체 조사 §6 ③ ㉢). 전화 번호에는 검증 숫자가 없고, 계좌 번호는 **공개된 공통 검증 규칙이 없어**(끝자리는 은행별 비공개 검증번호라는 보도 ㉢ — 출처 조사 §5) 실재 계좌와 같아질 위험이 남음 — 둘 다 막을 수 없음. 카드는 검증 숫자를 일부러 틀려 실재 번호가 되지 않음(Luhn 검사 안에서). 카드 첫 묶음의 첫 자리를 2~9(`{n4}`)로 둔 것은 **설계 결정** — 실제 발급 대역과 겹치지만 검증 숫자가 틀려 실재 번호가 되지 않으므로 실제와 같은 꼴을 택함(앞 조사의 「첫 묶음 0」 권고와 다름 — 출처 조사 §6). 주민번호류도 검증 숫자를 일부러 틀리지만 「실재 번호가 아님」은 **2020-10-05 이전에 부여된 번호에만** 성립 — 그 뒤 새로 받거나 바꾼 번호는 성별 뒤 여섯 자리가 임의라(행정안전부 2020-05-25 안내 ㉡ — 출처 조사 §7) 산식을 지킨다는 보장이 없어, 그런 사람의 실재 번호와 같아질 위험이 남음(규모 확인 못 함). ③ **대응**: 대체한 자리·문서를 속성으로 표시하고(혼합이 빼고 비교할 수 있음), **정제 산출은 배포하지 않음** — v2 산출물을 배포하지 않는다는 결정(D2-0002)이 정제 산출에도 그대로이고, 가상 값 넣은 정제 산출을 저장소 밖으로 내는 일은 새 사람 결정이 필요(D2-0327 ④ 「정제 산출 배포 금지」).
- **다른 규칙과의 관계**:
  - 바꾼 값은 9~12(기호·공백)를 지나므로 「김○○」 의 ○ 는 `mask_symbol` 범주로 남고(§17.3.2), 넣은 공백은 11 의 규칙을 따름 — 고정점(PR-23) 그대로.
  - PII(13): 바꾼 자리는 PII 보호 구간(설정 `pii_mask` 가 지금 빈 목록이라 실제로는 해당 없음 — 나중에 전화 범주를 켜도 대체 값을 다시 가리지 않게).
  - **`cross` 의 비교 글은 바꾸기 전 꼴로 되돌려 잼**: 중복 제거(§17.6)·평가 겹침(§17.7)은 `surrogate`·`court_masked` 자리를 고정 글자 하나(U+FFFC — 비교용, 산출에 쓰지 않음)로 바꾼 글에서 잽니다. 까닭: 같은 원문이 두 원천에 있을 때(121 말뭉치 원본과 RAG 청크 — 본문 83% 같음, D2-0080 ⑦) 문서 id 가 달라 가상 값이 서로 달라지므로, 바꾼 글로 재면 정확 중복을 놓치고 근접 중복 Jaccard 가 떨어짐. 평가 겹침은 가림 자리가 원래 글이 아니라 어느 쪽으로 재도 참 적중이 같지만, 가상 이름이 우연히 평가 글과 맞는 거짓 적중을 막음. 표시 좌표는 출력 본문 좌표로 되돌려 적음.
  - **QA 기록은 바꾸지 않음**(D2-0325 ③ — 정답 위치 보존): 학습 QA 에 남은 표지는 `cross` 가 기록 표시 `mask_tag` 로만(§17.7.1). 파생이 학습 문장을 만들 때 같은 대체 규칙(같은 설정)을 쓸지는 파생 계약에서 정함(D2-0327 「나머지 추천대로」 — §17.24).
- **앞단계를 낡게 하지 않음**: ingest 는 표지를 원문 그대로 두고 census 에 종류별 수만 셉니다(ingest.md §11.6 — 그대로). 바뀌는 것은 아직 한 번도 나오지 않은 정제 판 2 산출뿐이고, 회차 3·4 에 더하거나 고친 설정은 판 2 키 아래 잎이거나 판 1 키의 주석이라(`hygiene`·`tables`·`eval_overlap`·`source_rules`) 어느 run 도 읽지 않음 — 실행 키·`pmodel status` 앞뒤 같음 ㉠(§17.17).
- **선행**(대체 조사 §1·§2·§5): 가상 값 대체는 의료 기록 비식별(i2b2 2014·MIMIC)의 방식이지만 그 선례는 모두 **원래 값을 안다**(같은 실명 → 같은 가명, 날짜는 실제 날짜를 이동). 우리 원천은 원래 값이 지워진 표지라 「같은 사람 같은 값」과 「날짜 이동」을 그대로 쓸 수 없어 사람 결정 D2-0327 ②③(호칭 열쇠·문서별 날짜 만들기)으로 정했고, 원래 값 없는 일관성의 선례는 그 조사가 찾지 못했습니다. 해시 씨앗으로 결정적 대체를 하는 관행과 예약 도메인은 그 조사 §5·§6 ④. 검증 숫자를 일부러 틀리는 대체의 선례는 그 조사가 다루지 않았습니다(조사 몫 — §17.24 끝).
- 시험: PR-42~PR-48·PR-54(§17.22).

### 17.3.5 정규화의 Markdown 블록 생성 차단 (H23-R2, D2-0369)

`clean.hygiene.normalize_block_guard`는 `{enabled: true, blocks: [...]}`이다. `blocks`는 중복 없는 닫힌 목록 `fence`, `heading`, `table_separator`, `blockquote`, `unordered_list`, `ordered_list`, `thematic_break`만 받는다. clean.yaml은 일곱 종류를 모두 켠다. 설정 없음/null 또는 enabled=false는 종전 글자 정규화를 유지한다. 이 정책은 판2 hygiene 파라미터에 들어가 정체를 바꾸며 판1 경로는 바꾸지 않는다.

판정은 보수적 줄머리 어휘 판정이다(ASCII 공백 들여쓰기 깊이를 제한하지 않음). fence=백틱/물결표 3개 이상, heading=`#` 1~6개 뒤 ASCII 공백/탭/줄끝, table_separator=선택적 바깥 pipe와 `:?-{3,}:?` 칸들, blockquote=`>`, unordered_list=`-`/`+`/`*` 뒤 ASCII 공백/탭/줄끝, ordered_list=ASCII 숫자 1~9자리와 `.`/`)` 뒤 ASCII 공백/탭/줄끝, thematic_break=같은 `*`/`-`/`_` 3개 이상(사이 ASCII 공백 허용)이다. 종류는 중첩될 수 있다(예: `---`는 table_separator와 thematic_break). 선두 ASCII 공백을 한 번 걷고 토큰/칸을 순차 검사하여 줄 길이에 선형인 비용으로 판정한다. 완전한 Markdown 파서가 아니며 기존 블록을 해석·고치지 않는다.

엔터티 풀기·NFC·대응표·자모·PUA·제어/기호·공백 정리의 후보 치환을 같은 줄 단위로 함께 검사한다. 후보에 입력에 없던 설정 종류가 생기면 **그 문법 토큰을 만들거나 줄머리에 드러낸 치환만** 거부한다. 토큰은 fence의 전체 같은 기호 run, heading의 # run, 인용 기호, 목록 머리의 숫자/구두점/필수 구분 공백, 표 구분선/수평선의 구분 토큰이다. 선두 글자 삭제가 기존 토큰을 드러낸 경우도 해당 삭제만 거부한다. 남은 치환이 다른 새 블록을 만들면 같은 검사를 반복한다. 줄 전체를 이전 상태로 복구하거나 줄 전체를 잠그지 않는다. 원래 글자를 보존한 정확한 범위만 편집 닻으로 따라가며 이후 그 글자만 보호한다. 같은 줄의 다른 전각 영문·불필요 기호·연속 공백·줄끝 공백은 정상 정리한다. 태그에서 문단·목록으로 바꾸기, 표를 GFM으로 만드는 의도적 구조 변환 및 원천 줄 제거는 글자 정규화 차단 대상이 아니다.

예: `～` 35개로 된 줄은 문법 토큰에 기여한 35개를 그대로 둔다. 같은 줄의 `Ａ`는 `A`로, 불필요한 연속 공백은 한 칸으로 바꾼다. 평문 `1～3`은 `1~3`으로 변한다. 선두 기호를 지우면 `#`가 제목이 되는 경우에는 선두 기호 삭제만 거부하고 같은 줄의 일반 문자 정규화는 계속한다.

`prep.normalize_reverted_lines`는 문법 때문에 실제 거부된 치환이 있는 문서별 고유 출력 줄 수의 합(0 포함)이다. 같은 줄의 여러 치환/고정점 반복은 한 번 센다. 거부한 치환은 char_map/entities/symbols 등의 적용 수에서 제외하고, 같은 줄의 허용된 치환 수는 유지한다. 편집 닻으로 쪽·표 좌표를 유지하며 고정점 검사도 같은 정책을 사용한다.

**필수 제거 우선(H23-R4, D2-0371)**: 게이트 char 칸이 0을 요구하는 글자 — C0·C1 제어문자, 코드 울타리 밖 탭, U+FFFD, 비문자, 폭 없는 글자, 소프트 하이픈(U+00AD), U+2028/2029, 사설영역(PUA) — 의 제거·치환은 이 차단의 거부 대상이 아니다. 이 글자를 지워 줄머리에 새 블록 머리가 생기면(예: 줄머리 소프트 하이픈 뒤의 날짜 `2012. 10. 22.` → ordered_list 꼴) 지우기를 그대로 적용하고, 그 줄을 `prep.normalize_forced_lines`(문서별 고유 출력 줄 수의 합)로 센다. 앞 단계에서 이 글자가 줄머리에 있어 통과한 선택 정규화(예: 전각 숫자 `１．`)가 지우기 뒤 드러나는 경우도 같은 셈에 든다. 선택 정규화(엔터티·NFC·대응표·자모·기호·공백)만의 새 블록은 위 규칙대로 거부한다. 지우기가 md 방언 위반(짝 없는 울타리 등)을 만들면 숨기지 않고 기존 방언 검사·postcheck가 실패로 잡는다(근거: 판례 전체 사전 실행 1문서 — 게이트를 완화하지 않고 제거를 우선).

게이트는 출력만으로 동일 정규화를 메모리 재평가해 출력이 그대로일 때 실제 거부된 정확한 글자 범위만 기존 엔터티·기호 정책에 따라 확인한다. 공백 게이트에는 이 예외를 적용하지 않는다. 줄/문서 면제나 공백 게이트 완화는 없으며 미지 엔터티, HTML, 제어문자·PUA 등은 계속 차단한다. 원문 수정·닫는 울타리 추가·검사 면제로 우회하지 않는다. 실패 이력 9문서는 승인 입력에서 ID로 읽는 회귀 시험으로 검사하고, 보고/로그/고정 시험에 본문을 복사하지 않는다.

### 17.4 원천별 꼴 규칙 표(D2-0287 ② (4))

코드는 아래 **규칙 이름**만 압니다(원천 이름 없음). 원천마다 어느 규칙을 켜는지는 설정 `clean.source_rules.<원천>`(정본 — 여기 다시 적지 않음). 판정자는 **원천이 이미 적어 둔 필드·변환이 적어 둔 표시**가 먼저이고, 본문 휴리스틱은 측정만 합니다.

| 규칙 | 판정자 | 하는 일 | 표시 |
|---|---|---|---|
| `edition` (필수) | 선언 | 중복 대표 순서(§17.6). 값 = `canonical`(정본)·`processed`(가공본)·`web`(웹) 가운데 하나 — 원천마다 어느 쪽인지는 설계 값(원천의 성격으로 가름), 판끼리의 순서는 사람 값 `dedup_priority`(D2-0323 ⑧). 판 2 가 받는 원천은 모두 있어야 함(없으면 precheck `inputs.source_rule_declared` → `source_rule_invalid`) | — |
| `book` `{id_from: file}` | 원천 경로 | 파일 하나 = 책 한 권 → `metadata.book_id` = md 의 `source_id`. 쪽 역할 `cover` 는 이 원천에서만(§17.5.1) | — |
| `regroup` `{subset, key[], order, min_run}` | 원천 메타(raw 파일·분류·출판연도·저자 정보)·원천 문단 번호 | 하위셋이 `subset` 인 문서 가운데 `key` 가 모두 같고 `order` 필드의 번호가 끊김 없이 이어진 문단 `min_run` 개 이상 → **발췌 문서**를 새로 만듦(id = 첫 문단 id + `#grp`, 본문 = 문단을 빈 줄로 이음, metadata = 첫 문단 metadata + `grouped_from[]`). 원 문단 문서는 지우지 않고 `labels.exclude_reason = regrouped`(되돌릴 수 있음 — 꼴 B2). 번호는 **숫자**로 비교하고(문자열 순 아님), 같은 raw 파일 문단이 입력(id 문자열 순)에서 이어지지 않아도 됨 — 원본 파일별로 모아 묶음(§20, 2026-11-06 고침; 옛 문안은 「이어지지 않으면 `input_invalid`」였으나 실제 입력이 id 문자열 순이라 `…10001` 과 `…100020`(다른 파일)이 끼어 aihub_books 전체 실행이 2,618초 뒤 멈춤). 버퍼 = 원본 파일 하나의 문단 | 발췌 문서의 `metadata.grouped_from` |
| `restore_jamo` | NFC 뒤 조합 안 된 결합 자모 | §17.3 7 | `jamo_unrestored` |
| `pua_family` `[계통…]` | 글꼴 계통 | §17.3 8 | — |
| `header_lines` `{field}` | 문서 metadata 의 그 필드 값(019 = 사건 번호를 담은 `src.file_stem`) | 그 값(공백 제거 비교)을 담은 머리 줄 꼴(길이 120자 이하 — 이 규칙 판 `hdr-1` 의 상수, 설정에 두지 않는 세부 구현값 D2-0049: 본문 문장을 머리로 오인하지 않게 하는 줄 꼴 상한)의 줄이 문서 안에 두 번 이상이면 첫 줄(표제)을 남기고 나머지를 지움 — 쪽마다 되풀이된 사건 머리(D2-0323 ⑬ 「반복 머리말 모두 삭제」, 횟수 문턱 없음) | `prep.page_info_removed_lines.header_lines` |
| `page_number_lines` | 줄 꼴 — 쪽 번호 꼴 셋(숫자만·`- N -`·`N / M`, 이 셋이 md 입력 §17.5.1 ③ 과 같은 목록 — 감사 CL17) | 지움 — 선언한 원천만(FineMath 의 문제 번호 줄을 지키려고 — 꼴 §2.4). 쪽 정보가 없는 text 입력이라 쪽 경계 조건을 걸 수 없어 원천 선언이 판정자 | 〃 `.page_number_lines` |
| `print_stamp_lines` | 줄 꼴(날짜 + `인쇄` + `\|` + 기관 이름) | 지움 | 〃 `.print_stamp_lines` |
| `math` `latex` | 원천 선언 | §17.9 | — |
| `think_markers` `[여는, 닫는]` | 원천 선언 | §17.10 | 속성 `think` |
| `ad` | 원천 선언(웹만) | §17.8 | 속성 `ad`·`ad_strong` |
| `mask_tags` | 원천 선언(원천이 대문자 가림 표지를 쓰는지 — 대체 조사 §0 ① 의 실측) | 이 원천에서 대응표에 없는 대문자 꺾쇠 낱말이 나오면 게이트 칸 `mask` 로 멈춤(§17.3.4). 선언 없는 원천의 대문자 꺾쇠 낱말은 글로 둠 | — |
| `mask_style` `court` | 원천 선언(사람 결정 D2-0325 ② 「판결·수사·범죄 관련 원천」 — **실제로 표지가 있는 원천만** 적음, 지금은 없음) | 가림 표지를 법원식 익명 표기로(§17.3.4). 적지 않은 원천은 가상 값(synthetic) | 속성 `court_masked`(적지 않으면 `surrogate`) |
| `form_field_tags` `[이름…]` | 원천 선언(원천 서식의 양식 칸 — 조사 꼴 「가림 표지」 행) | 꺾쇠 안 소문자 이름이 이 목록에 있고 속성이 없는 꼴(`<date>`)은 태그 판정(2·4)에서 빼고 그대로 둠 — 가림 표지가 아님(D2-0325 ②). HTML 요소 이름과 같은 칸(`<address>`)이 있어 선언이 필요(감사 CL4) | — |
| `doc_license` `{field}` | 문서 metadata 의 그 필드(원천이 문서마다 적은 이용허락 — 121 = `src.data_ccl`) | 값이 허용 목록(파라미터 `ccl_train_allowed` = 설정 `replay.ccl_train_allowed` — 자리는 `config/clean.yaml`(§17.12), 원천 글자 그대로 비교 — 정규화하지 않음)에 없으면 `labels.exclude_reason = license_not_allowed`(D2-0287 ② (6)·D2-0080 ⑩). 필드가 없는 문서도 허용 목록 밖으로 셈. 전체 실행에서 허용 목록의 값이 한 번도 나오지 않으면 postcheck `prep.license_values_seen` 실패(오타 한 글자로 원천 전체가 빠지는 일 막기 — ingest.md §11.6 의 같은 규칙) | 〃 |
| `commentary_from_qa` `{field}` | qa 기록의 그 필드(115 = `metadata.src.commentary`) | 비지 않은 글마다 새 학습 문서: id = `cmt:` + 기록 id 의 `qa:` 뒤, metadata = `{doc_role: corpus, origin_method: 기록 값, qa_ref: 기록 id, render{dialect: md-v1, renderer: prep.commentary, version}}`. 줄 끝이 종결 부호·번호 항목 줄이 아니면 다음 줄과 공백 1칸으로 이음(꼴 §2.1 (1)). 위생 1~14 를 같게 거침. 완전 중복은 `cross` 가 묶음(사람 결정 D2-0284 ②) | `metadata.qa_ref` |
| `context_dependent` | `tables.context_dependent_phrases` | 문구가 든 해설 문서 표시(제외 여부는 혼합 — 꼴 B7) | 속성 `context_dependent` |
| `exclude_docs` `[{id, reason}]` | 선언 목록 | 그 문서 `labels.exclude_reason` = reason(닫힌 목록 `conversion_loss`). id 가 입력에 없으면 precheck `source_rule_invalid`(오타 막기) | 〃 |
| `page_overlap_list` `{path, sha256, column}` | 반입 때 잰 겹침 목록(원천이 적어 둔 사실) | 표의 `name`(파일 이름 — 원천 안에서 유일해야 함, 아니면 precheck `table_file_invalid`) 문서의 `column` 쪽 범위(`a-b,c-d`)에 속성 `overlap_page`. sha256 이 다르면 precheck `table_file_invalid`(해시 고치는 순서 §17.3.1) | 속성 `overlap_page` |
| `table_digit_check` | 변환이 잰 쪽 숫자 재현율 | §17.5.3 — `digits` 입력 필요 | 속성 `table_digit_low`·`page_digit_low` |
| `labeler_instructions` `mark` | qa 기록의 `prompt.instruction`(원천 필드) | 이 원천의 기록 중 지시가 비지 않은 것 = 라벨러 작성 지침(민사 5종 — 사람 결정 D2-0323 ⑭; 형사·행정의 「N어절 이상」은 문항의 작업 지시라 선언하지 않음). 표시 자리 = `cross` 의 기록 표시(`flags: [labeler_instruction]` — §17.13.4). 정제는 qa 글을 바꾸지 않음, 지시를 학습에 쓸지는 파생(derive) | 기록 표시 |
| `short_paragraph_chars` `N` | 본문 글자 수(공백 제외) | N 미만 문서 표시(꼴 B3) | 속성 `short_paragraph` |

### 17.5 쪽·표

#### 17.5.1 쪽 정보 — 분류에만 쓰고 지운다(D2-0323 ⑬, D2-0287 ③, D2-0288 ②)

- **판정자 = 변환이 적은 쪽 정보만**(`page_map` 의 label·flags, `blocks[].kind`·`continues_prev`, `page_parts`, `tables`, `figures`). 역할 분류에 본문 휴리스틱은 쓰지 않습니다. H21 그림 이름표만 변환 그림 좌표를 전제로 명시 이름표 꼴을 보조 탐지합니다(§17.29).
- **쪽 역할**(표시할 역할 = 설정 `clean.page_roles_mark`, 간지는 판정하지 않음). 한 쪽에 하나 — **위에서부터 처음 맞는 것**(조사 스크립트 `work/research/2026-11-01_cleaning/scan_roles.py` 의 순서 그대로 — 감사 CL5; 조사 수치가 이 순서로 잰 값):
  1. `blank` = 쪽 표식·그림 표식·표 태그를 뺀 본문 글자(공백 제외)가 `clean.near_empty_page_chars` 미만.
  2. `toc` = 그 쪽에 kind `toc` 블록이 하나라도 있음.
  3. `references` = kind `reference` **블록 수**가 그 쪽 블록 수의 절반 이상(그리고 1 이상) — 글자 수가 아니라 블록 수(감사 CL5).
  4. `cover` = `book` 원천에서만: 쪽 1 이고 label 이 없으며 본문 글자 400 미만(꼴 §2.3 규칙). 조사 스크립트는 이 규칙을 모든 원천에 돌렸지만 계약은 책 원천에만 둡니다 — 사람 결정 D2-0323 ⑬ 「표지는 책만」(감사 CL40).
  5. 그 밖 `body`.
  - 400·절반은 이 쪽 역할 규칙 판 `roles-1` 의 상수(설정에 두지 않는 세부 구현값 — D2-0049; 조사가 잰 규칙 그대로라 바꾸면 규칙 판을 올림 — 감사 CL18). 같은 스크립트에서 온 빈 쪽 문턱만 설정(`near_empty_page_chars`)에 두는 까닭(감사 CL40): 변환의 빈 쪽 문턱(`convert.pdf_triage.page_min_chars`)과 이름·뜻이 겹쳐 운영자가 두 값을 나란히 보고 고를 일이 있어서입니다(아래 UX16 줄). 400·절반은 짝이 되는 운영 값이 없습니다. 결과는 `page_spans[{page, label, start, end, page_role}]`(정제 뒤 본문 좌표 — 코드포인트). 빼는 일은 혼합(D2-0287 ①).
  - **`near_empty_page_chars` 와 변환의 빈 쪽**(사용성 UX16): pdf2md 의 빈 쪽(B — pdf2md.md §3.2.2)은 **PDF 글자층** 글자 수로 정하는 쪽 판정(문턱 `convert.pdf_triage.page_min_chars`)이고 `md_docs` 에 쪽마다 남지 않습니다(types `md_docs.enums.page_flags` 넷에 없음). 이 키는 **변환된 md 본문** 글자로 재는 다른 양이라 값이 다를 수 있습니다(조사 꼴 §2.3 이 md 본문으로 잰 규칙). 변환이 B 로 본 쪽은 md 에 표식만 남아 대개 이 문턱에도 걸립니다. 변환이 빈 쪽 표시를 쪽마다 적게 되면 판정자를 그것으로 바꾸는 일은 pdf2md 계약의 판 올림 뒤 정제 판 몫.
- **걷기**(조건 없음):
  ① 쪽 표식·그림 표식과 그 뒤 줄바꿈 지움(md_docs 정의 — 지운 문자열이 곧 쪽 없는 본문).
  ② 그 문서 `page_parts` 의 header·footer·page_number 글과 **같은 본문 줄**(공백 정규화 뒤 줄 전체 일치 — 같은 문서 어느 쪽의 부속과 같아도) 지움.
  ③ **쪽 경계의 쪽 번호 줄**: 한 쪽 구간의 처음·끝 비어 있지 않은 줄이 쪽 번호 꼴 셋(숫자만·`- N -`·`N / M` — text 입력의 `page_number_lines` 와 같은 목록) 가운데 하나이면 지움. 쪽 안쪽의 숫자 줄(문제 번호·표 밖 숫자)은 지우지 않음(감사 CL17 — 판 1 초안의 「무조건」을 고침; 판정자는 변환이 준 쪽 경계).
  ④ **쪽 경계 이음**(D2-0288 ② 「쪽 경계에서 끊긴 문장 잇기」·꼴 C4 — 감사 CL14): 변환이 `continues_prev = true` 를 단 블록은 앞 블록과 문단 나눔(빈 줄) 대신 **공백 1칸**으로 이음. 한글 음절끼리 붙는 이음(낱말 가운데에서 끊긴 쪽일 수 있음)은 공백을 넣되 `prep.page_joins_places.hangul_hangul` 로 따로 셈 — 표본에서 사람이 보고 공백 없이 잇는 쪽으로 바꿀지 정함(사람 결정 D2-0327 ⑧ 「표본 뒤 정함」 — §17.24 「사람이 할 일」 ㉱). `continues_prev` 가 없는 쪽 경계는 문단 나눔 그대로.
  ⑤ **`page_parts` 는 학습 글에 넣지 않음**: 각주(`footnote`·미주 `endnote`)는 사람 결정(D2-0323 ⑪), 머리말·꼬리말·쪽 번호(`header`·`footer`·`page_number`)는 D2-0323 ⑬. 나머지 부속 — `figure_text`(그림 안 글자)·`margin_note`(난외 주)·`unplaced`(자리를 정하지 못한 블록)·`formula_text` — 은 **변환이 본문 밖에 둔 것을 정제가 본문으로 들이지 않는다**는 설계 범위의 선택입니다(정제가 지우는 것이 아님 — 처음부터 본문에 없음, pdf2md.md 「본문 사이에 끼우지 않고 page_parts 에」). 결정 근거가 각주·쪽 정보뿐이라(감사 CL21) 종류별 글자 수를 `prep.page_parts_unused_chars{kind}` 로 세어 보고하고, `unplaced` 가 많은 원천이 나오면 사람에게 다시 올림(사람 결정 D2-0327 ⑨ 「넣지 않음」 — §17.24).
  - 남는 위험(사람이 고른 쪽): 진짜 소제목이 머리말과 같은 글이면 함께 지워짐(꼴 §2.1 「참고문헌」 사례). 지운 줄 수는 `prep.page_info_removed_lines`, 글자 수는 `prep.page_info_removed_chars`(§17.15.1).
- **`spacing_fail` 쪽**(변환 쪽 표시): 쪽 구간에 속성 `spacing_fail_page`(D2-0024 ③ — 학습에서 빼는 것은 혼합).
- **쪽 정보가 없는 원천**(text 입력): `page_spans = []`. 쪽 번호·머리 줄은 원천 규칙(`header_lines`·`page_number_lines`·`print_stamp_lines`)이 있는 곳만.

#### 17.5.2 표 — GFM 하나로(D2-0288 ①)

| 꼴 | 규칙 |
|---|---|
| HTML 표(md·text) | 첫 행 = 머리. 병합 칸 = 값 되풀이(`table_rules.merged_cell`). 칸 안 줄바꿈(`<br>`·원천 줄바꿈) → `table_rules.multiline_cell_separator`. 칸 글자의 `\|` 는 `table_rules.pipe_in_cell`(GFM 명세 `\|` — 엔터티 `&#124;` 금지, 선행 §0 ⑥). 칸 안 엔터티는 표 변환이 칸 글을 읽을 때 풂 |
| 한 칸 표 | 칸 글을 문단으로 벗김 |
| 중첩 표 | 안쪽 표를 칸 글 순서대로 풀어 바깥 칸 글로(칸 사이 공백 1칸). 두 겹 넘게 중첩이면 표 구간에 속성 `table_excluded` |
| 서식표 | 칸 수 ≥ `table_rules.form_table_min_cells` 이고 빈 칸 비율 > `table_rules.form_table_empty_share` → GFM 으로 바꾸되 표 구간에 속성 `form_table`(학습 제외 표시 — D2-0247 과 같은 기준) |
| 괘선 표(text 의 ```` ```text ```` 블록) | §3.2 의 조건에 맞으면 GFM(판 1 그대로). 여러 줄 칸은 이제 구분 기호로 이어 GFM(판 1 사유 `multiline_cell` 은 쓰이지 않음). 조건에 안 맞는 표는 괘선 글자를 지우고 칸 글을 원천 순서대로 줄로 펴서 코드 울타리를 벗김(남은 수 `prep.tables_by_outcome_tables.box_flattened`). `box_tables = keep` 이면 판 1 처럼 그대로 둠 |

출력의 HTML 표 태그 = 0(D2-0260 예외 없음 — 게이트 마크업 칸). 표 위주 문서 비중은 혼합이 조절.

#### 17.5.3 표 숫자 재현율(D2-0323 ⑫)

- **판정자 = 변환(pdf2md)이 원 PDF 글자층과 견준 쪽 숫자 재현율**(새 산출 `page_digits` — §17.21). 글자층 = **변환과 같은 정의**(보이는 글자·쪽 상자 안 — pdf2md.md §14.4, 2026-11-02 확정). 정제는 PDF 를 읽지 않습니다(§17.16 (c)). 이웃 쪽과 글자층이 같은 쪽은 변환이 한 묶음으로 합쳐 잰 값을 줍니다.
- 규칙(`table_digit_check` 원천): 표가 있는 쪽(`tables[].page`)의 재현율 < `table_rules.digit_recall_min` → **그 쪽의 표만** 표 구간마다 속성 `table_digit_low`(학습 제외 표시). 표가 아닌 쪽의 재현율 < 기준 → 쪽 구간에 속성 `page_digit_low`(표시만 — 혼합 기본은 빼지 않음). 재현율 null(그 쪽 숫자가 너무 적음 — 변환 쪽 정의)은 판정하지 않고 셈.
- `digits` 의 md content_id 가 이 run 의 `md` 입력과 다르면 precheck `input_invalid`.

### 17.6 중복 제거(`cross`)

H21 보강: `near_dup.guard`가 있으면 아래 Jaccard 조건에 길이 비·최장 비공유 구간·주 사건번호/알려진 법원·선고일 호환을 모두 더한다. 값과 사슬 보호는 §17.29. 없으면 종전 규칙을 유지한다.

- **비교 글**: 정제 산출 본문에서 가상 값·법원식 자리(속성 `surrogate`·`court_masked`)를 고정 글자 하나로 되돌린 글(§17.3.4 — 같은 원문의 두 사본이 가상 값만 달라 갈리지 않게). 정확·근접 중복과 평가 겹침(§17.7)이 모두 이 글로 잼.
- **정확 중복**: 비교 글의 정규화(NFC·공백 제거) sha256 이 같은 문서끼리 묶음. 후보 = `labels.exclude_reason` 이 없는 문서(제외 문서가 대표가 되어 다른 판까지 빠지지 않게).
- **근접 중복**(D2-0323 ⑦): 비교 글의 조각 `near_dup.shingle`, MinHash 칸 `near_dup.bands × near_dup.rows` 개(지금 20 × 8 = 160) → LSH 후보 쌍 → **정확 Jaccard ≥ `near_dup.threshold` 인 쌍만 간선** → 연결 성분 = 묶음. 정확 중복 묶음은 대표 하나만 근접 단계에 넣음. **서명 방식**(설계 범위 — 2026-11-02 구현 결정을 계약으로 올림, 규칙 판 이름 `oph-rot-1`): 조각 해시 함수를 칸 수만큼 돌리는 대신 **한 번 훑기**(one-permutation hashing — 조각 해시 하나를 칸 `해시 mod 칸 수` 에 넣고 칸마다 최솟값, Li·Owen·Zhang 2012) + **빈 칸 채우기**(다음 빈 아닌 칸 값을 칸 거리와 함께 빌림 — 회전 채우기, Shrivastava·Li 2014). 칸 수는 **언제나 `bands × rows`**(코드 상수가 아님 — 설정을 25 × 8 로 바꾸면 200 칸). 한 칸이 같을 확률 ≈ Jaccard 라 밴드 식 `1-(1-J^rows)^bands` 는 독립 해시의 식을 **명목값**으로 쓴 것(칸 사이가 완전히 독립은 아님 — 조각 수가 칸 수보다 적은 짧은 글은 빈 칸 채우기 때문에 어긋남이 커짐). 판정은 언제나 정확 Jaccard 검증이라 정밀도는 서명 방식과 무관하고, 서명 방식은 재현율에만 닿음 — 그래서 `marks.json.rules.near_dup` 에 `signature = "oph-rot-1"`·`slots`·조각 해시 이름(`crc32`)을 명목 확률과 함께 적음(읽는 사람이 명목값임을 알도록). 문턱은 조각 정의와 짝이라 measure 에 조각·밴드·행·「정확히 문턱인 쌍의 후보 확률」을 함께 적음(선행 §4.1 — 이름과 재현율을 갈라 보고).
- **대표**(D2-0323 ⑧): `dedup_priority` 순서의 edition → 같은 순위면 정제 글이 긴 쪽 → 원천 id → 문서 id 코드포인트 순. **보존 문서**(registry doc 단위 — 정책 무관)는 대표가 되지 않음. 묶음에 정책 `exclude_doc` 보존 문서가 있으면 그 묶음의 학습 쪽 문서 모두 `of_reserved: true`(보존 문서 보호 — 혼합이 뺌, split-aware 의 실제 몫).
- **범위**: 학습 쪽 모든 `clean` 산출, 단위 = 문서. 학습 QA 기록의 근접 중복은 이 판 밖(P3 — D2-0294).
- **정밀도 먼저**(D2-0323 ⑦): 전체 실행 전 표본 실행에서 판례 ↔ AI Hub 판결 묶음 쌍 `near_dup.precision_sample_pairs` 개를 쌍 열쇠 해시 순으로 골라 id·Jaccard 만 `logs/near_dup_sample_pairs.jsonl` 에. 사람이 본문을 여는 명령은 §17.2 표(`pairs` — 두 문서를 나란히 화면에, 파일로 쓰지 않음). 정밀도 보고 뒤에 전체 실행 승인(§17.23).
- **메모리**: 밴드 열쇠를 해시 앞자리로 나눈 조각 파일(작업 영역 `_partial/<key>/cross/bands/`)에 쓰고 조각마다 정렬해 후보를 찾음 — 문서 수에 비례해 메모리가 늘지 않음.

### 17.7 평가 문항 겹침(`cross` — D2-0323 ⑨, D2-0284 ①, D2-0317, D2-0370, D2-0421)

- **평가 쪽**: `registry_eval` = 승인된 평가 목록(`art://pbench/id-registry-eval-v0@approved` — 가르는 법 §17.1.4)과 그 목록이 만들어진 qa 산출물을 **입력 역할 `eval_qa`** 로 받음(숨은 입력을 두지 않음 — 감사 CL13: 처음 문안의 「manifest 경로로 읽음」을 고침; precheck `inputs.eval_qa_matches_list` 가 `eval_qa` 의 content_id 집합 = `registry.json.inputs` 의 qa 집합인지 봄). 목록에 없는 문항으로 대조하지 않음(ingest.md §19.5 ①). 문항마다 세 구간 — 질문 줄기(`prompt.question`), 정답(정답 보기 글·`answer.text`), 지문(문맥 문서·`evidence`).
- **학습 쪽**: `clean` 산출 문서 전부(비교 글 — §17.6) + 학습 쪽 qa 기록(질문·지시·보기·답·근거·대화 글·해설 칸). 생성 출처 원천(RAG·기술 위키 등)도 같음.
- **정규화**(감사 CL24 — 회차 3 문안의 근거가 틀렸음): 가장 긴 일치는 정본 대조 스크립트의 창 정규화와 **같은 정규화**로 잽니다 — `scripts/ops/eval_overlap/overlap.py` 의 `norm_win`(NFC → 소문자 → 파이썬 `re` 의 유니코드 `[\W_]+` 를 모두 지움 — 문장부호·기호·공백·밑줄이 빠지고 글자·숫자만 남음), 그 스크립트의 가장 긴 일치 `pair_lcs` 가 이 정규화로 잰 글에서 셈(㉠ 2026-11-02 그 파일 116~117·315~341행 읽음). 사람 값 하한(설정 `holdout.eval_overlap_min_chars` — 정본 한 곳, 파라미터 `min_chars` 로 받음)은 **이 정규화로 잰 길이**입니다(D2-0284 ① 의 「구매도서 최장 39자」가 이 정규화의 값). ingest.md §19.5 의 「NFC·공백 제거」는 같은 스크립트의 **짧은 줄기 방식**(`norm_short` — 문서 부분 문자열 후보 찾기)을 적은 것이라 가장 긴 일치의 정규화가 아님 — 회차 3 문안이 이 둘을 섞어 「공백만 제거」로 적었고, 그대로 구현하면 문장부호 한 글자(낫표·따옴표·가운뎃점) 차이로 일치가 끊겨 정본 스크립트보다 덜 잡음. 정규화 글의 위치는 원래 글 위치로 되돌리는 대응표(코드포인트 색인)를 함께 들고 다녀 평가 좌표·학습 좌표를 원래 글로 적음. 질문 틀 문구를 먼저 지우는 일(prior-art §5.5 ①)은 틀 목록이 P3(D2-0294)에 생긴 뒤 — 그 전에는 하한이 틀 거짓 양성을 막음(D2-0284 의 근거).
- **적중**: 학습 단위(문서·기록) 안에서 평가 구간과 정규화 글에서 하한 이상 연속 일치한 가장 긴 구간 — 평가 좌표 `[a, b)` 와 학습 좌표를 함께 앎(원래 글 좌표). 하한보다 한 글자 짧은 일치는 적중이 아니고 하한 길이는 적중(경계 — PR-38).
- **갈래**(평가 좌표에서 가름 — 순서대로, 처음 맞는 것. D2-0370 은 정본 원천 문서 자체에 한해 종전 CL1 의 줄기 인용 예외 금지를 바꿨고, **D2-0421 은 비정본 문서의 줄기 일치에도 갈래 2 의 인용 판정을 적용**함 — QA 기록의 줄기는 그대로 예외 없음):
  1. **정본 문서의 원천 인용 / 문항 겹침(질문 줄기)** — (가) 학습 단위가 `eval_overlap.citation_editions`에 속한 정본 원천 **문서**이면 질문 줄기 갈래도 `item`·`item_answer` 표시 없이 원천 인용으로 셈만 한다(D2-0370). 길이에 따라 `prep.eval_overlap_spans.citation_under_80`·`citation_80_plus`에 더하며 보존 문서 여부와 무관하다. (나) **비정본 문서**의 질문 줄기 일치(D2-0421): 아래 두 조건을 차례로 본다 — ① 그 문서가 이 줄기에서 일치한 구간(원래 글 좌표, 겹치면 합집합)의 **절반 이상**(`rules` 상수 0.5 — 줄기 글 길이 대비)이 같은 평가 줄기(같은 구간 번호)를 일치한 **정본 문서의 구간 어디에도 안 덮이면** 인용으로 설명되지 않아 `eval.kind = item`(문항 재게시 의심 — 계속 막음). ② 그렇지 않으면 갈래 2 의 인용 판정(정본 문서의 일치 구간이 `[a, b)` 를 통째 포함하거나, 학습 쪽 서로 다른 문서(보존 문서 제외) `eval.citation_doc_count_over` 개 넘게가 `[a, b)` 를 덮음)을 적용 — 인용이면 표시 없이 `citation_under_80`·`citation_80_plus` 에 셈만, 아니면 `item`. (다) **QA 기록**의 질문 줄기는 인용 예외 없음: `[a, b)`가 질문 줄기 안 → `eval.kind = item`. 둘째 판정(조사만 바꾼 줄기 — prior-art §5.5 (가)): 줄기와 학습 질문 칸을 **위와 같은 정규화로 바꾼 글자 5-그램 Jaccard ≥ `eval_overlap.stem_jaccard_min`**(사람 값 D2-0327 ⑥ — 값은 설정) 이어도 `item`(설정을 null 로 두면 재기만 하고 분포를 `prep.eval_overlap_stem_jaccard` 에) — 이 Jaccard 판정은 QA 기록의 질문 칸에만 있어 문서에는 해당 없음. 같은 학습 단위에 그 문항의 정답(정규화 글 — 정규화 뒤 2자 이하인 보기 번호 꼴 답은 쓰지 않음)도 있으면 `item_answer`. QA 기록은 기록 통째 제외 표시, 문서는 그 구간 표시(긴 문서를 통째로 벌하지 않음 — 선행 §5.4, GPT-3 선례).
     - (D2-0421 근거) 점검(work/p3-overlap-check)에서 문서 통째 제외 7,347문서 가운데 문항 자체를 담은 문서는 확인 0 — 대부분 줄기에 인용된 조문·판시 문장이 문서에도 있어 빠졌고, 원천 문서(판례·결정례·법령·재결례)가 정본 예외를 못 받았음. 원천 지식은 오염이 아님(D2-0125 ①). 값의 정본: 「절반」은 사람 결정 문안 그대로 규칙 상수(`cross.STEM_OUTSIDE_SHARE_MAX`), 줄기 글 길이는 평가 쪽 색인의 줄기 원래 글 길이(내부 행에 색인이 없으면 그 구간의 가장 먼 일치 끝).
     - 셈 — **「법조문 인용 문항」**(D2-0370·D2-0421): 줄기 갈래가 위 (가)·(나) 로 원천 인용이 된 겹침을 `prep.eval_overlap_records.citation_stem_by_eval_source{<평가 원천>: {spans, eval_items, docs, docs_noncanonical}}` 에 따로 셈(표시 겹에는 남기지 않음). `spans` = 인용 겹침 구간 수, `eval_items` = 그 줄기를 가진 평가 문항 수, `docs` = 학습 문서 수(정본 문서 포함·분할이 달라도 한 번만), `docs_noncanonical` = 그 가운데 (나) 로 바뀐 비정본 문서 수. 2026 기출(`holdout.final_heldout_sources`)은 그 원천 칸을 봄. 문항마다 「질문이 원천 인용」 표지를 평가 목록에 붙이는 일은 이 도구 밖(P3·pbench) — **계약 안건**으로만 올림(아래 17.7 끝).
  2. **원천 인용(셈만)** — 1(가)의 정본 문서 예외 이외에는 지문·정답 갈래에서, 그리고 **1(나)로 넘어온 비정본 문서의 질문 줄기에서**: 1 이 아니고, `[a, b)` 가 `eval_overlap.citation_editions` 원천(정본) 문서의 일치 구간 안에 들거나 학습 쪽 서로 다른 문서(보존 문서 제외) `eval_overlap.citation_doc_count_over` 개 넘게에서 `[a, b)` 를 덮는 일치가 있음 → 표시 없이 `prep.eval_overlap_spans.citation` 에 셈(길이 갈래 「하한 이상 80 미만」·「80 이상」 으로 나눠 — 80 은 꼴 D5 의 「판시 인용 80자 이상」 경계라 규칙 상수, 하한은 설정 한 곳(감사 CL46), D2-0323 ⑨ 이 「셈만」으로 정해 표시는 하지 않음).
     - (D2-0348 보탬 — 이미 시험 `test_reserved_canonical_keeps_existing_citation_exception`·`test_canonical_requires_containment_not_overlap` 이 고정한 동작을 문장으로) 「정본 문서의 일치 구간 안에 듦」은 **덮음이 아니라 포함**(평가 구간 `[a, b)` 가 정본 일치 구간 안에 완전히 듦)일 때만이고, 정본 대조는 **같은 평가 segment 안에서만**(다른 segment 의 같은 좌표 정본을 공유하지 않음 — D2-0345). **정본 문서가 보존 문서여도 그 정본은 인용 근거로 셈**합니다 — 「보존 문서 제외」는 둘째 조건(서로 다른 문서 수를 세는 빈도 갈래)에만 걸림. 이유: 정본은 원천 자체의 글이라 보존 여부와 무관하게 「원천 지식은 오염이 아님」(D2-0100)에 해당.
  3. **본문 겹침(구간 표시)**: 1·2 가 아니고 지문·정답 구간 → `eval.kind = passage`(처음 문안의 `span` — 사용성 UX12: 칸 이름 spans 와 겹쳐 바꿈), spans = 학습 좌표.
  - 한 단위에 여러 갈래가 나오면 강한 쪽(`item_answer` > `item` > `passage`), spans 는 모두 남김.
- **★ 기출 본문을 남기지 않는 규칙**:
  1. 평가 쪽 글은 메모리에만. 표시 겹·measures·logs·`status.json`·resolved_config·오류 메시지·진행 줄 어디에도 평가 쪽 글자를 쓰지 않습니다. 평가 문항은 `eval_ref` = sha256(평가 `unit_id`) 앞 12자로만.
  2. 학습 쪽 겹친 글도 표시 겹에 쓰지 않음(좌표만 — 겹친 학습 글이 곧 평가 글).
  3. `log_level = debug` 에서도 같음(구현은 글자를 찍는 자리를 두지 않음).
  4. postcheck `prep.no_eval_text`: 평가 쪽 정규화 글을 겹치지 않는 20자 창으로 잘라, 하나라도 `cross` 산출 디렉터리의 어느 파일(같은 정규화 뒤)에 나오면 실패. 실패 메시지에도 글을 싣지 않고 파일 이름·창 수만.
  5. 시험 fixture 는 시험이 만든 가짜 문항만(실제 기출을 fixture·golden 에 넣지 않음).
- **2026 기출**: 평가 목록에서 `holdout.final_heldout_sources` 원천의 적중은 measure 에서 따로 셈(`prep.eval_overlap_records.by_eval_source`) — 완료 조건 §17.23. 줄기가 원천 인용이라 표시 없이 셈만 한 겹침(D2-0370·D2-0421 — 2026 기출 줄기와 겹쳐 인용으로 바뀐 문서 포함)은 같은 평가 원천 키 아래 `citation_stem_by_eval_source` 에 따로 셈(위 1 의 「법조문 인용 문항」).

- **판·호환(D2-0421)**: 이 갈래 규칙이 바뀌어 `cross` 의 표시 겹 바이트·content_id 가 달라지므로 옛 표시 겹을 호환으로 받지 않는다(D2-0418) — `tool.toml` 의 `[compat]` 선언을 **뺐다**(옛 산출은 「낡음」). **`contract_version` 은 올리지 않는다**(2 그대로): content_id 가 resolved_config 본문의 `contract_version` 을 타서, 올리면 `clean` 을 다시 돌릴 때마다 바이트가 같은 정제 산출의 content_id 가 전부 바뀌기 때문(합성 대조로 확인). `clean` 의 출력 규칙은 불변(원천별 정제 산출 바이트·content_id 는 같음). 도구 소스 지문은 도구 하나라 `clean` 실행 열쇠에도 들어가 옛 `clean` 산출도 「낡음」으로 보이지만(spine 의 `[compat]` 이 도구 단위라 명령별로 나눌 수 없음), `cross` 는 정제 산출을 승인 별칭(`@approved`)으로 받으므로 `clean` 을 다시 돌리지 않아도 `cross` 만 다시 돌면 된다.
- **계약 안건(contract-designer 몫 — 이 절은 고치지 않음)**: ① 평가 목록 문항마다 「질문이 원천 인용」 표지(법조문 인용 문항)가 필요한가 — 지금은 평가 원천별 셈(`citation_stem_by_eval_source`)만 있고 문항 단위 표지는 없음. 문항 단위가 필요하면 표시 겹에 평가 문항 `eval_ref` 별 줄을 더하는 새 산출이 따로 필요(평가 글자 비노출 규칙은 그대로) ② spine `[compat]` 을 명령별로 선언할 수 있게 하면 `cross` 만 낡게 하고 `clean` 은 호환으로 둘 수 있음(spine·types 몫).

#### 17.7.1 학습 QA 위생(`cross` — 사람 결정 D2-0325 ③, 감사 CL8)

- **담당**: 정제(이 도구)의 `cross`. 학습 쪽 qa 를 이미 모두 받는 명령이라 새 입력이 없고, 등록만 하고 text 산출이 없는 QA 원천(대화·지시 원천)도 빠짐없이 덮습니다(`clean` 은 text·md 가 있는 원천만 돎).
- **판정**: 문서와 **같은 게이트 함수**(§17.3.3 의 칸 `char`·`symbol`·`jamo`·`markup`·`space` — 보호 구간도 같음: 코드 울타리·수식 구간·줄머리 목록 들여쓰기)를 기록의 글 칸(질문·지시·보기·답·근거·대화 글·해설)에 그대로 돌림. `jamo` 칸은 `restore_jamo` 원천에서만, `page` 칸은 QA 에 없음. 가림 표지는 게이트 칸이 아니라 따로 셈(기록은 바꾸지 않으므로 — 아래).
- **글은 고치지 않음**(정답 위치 보존 — 답 구간 좌표·`doc_ref` 가 원천 글을 가리킴): 기록 표시만. 표시 겹 `marks/` 의 기록 줄(`unit = record`)에 `hygiene{<칸>: n}`(걸린 칸만)과 `flags`:
  - H21 사람 검토 반영(D2-0349 ④·H21 §0): `qa_policy.mode = mark_minor_exclude_unusable`이면 `char`·`symbol`·`jamo`·`markup`·`space`는 **`hygiene_mark`로 표시만** 한다. 답 없음(`missing_answer`), 링크 목록(`link_list`), 제목과 본문이 문답 짝이 아닌 꼴(`unpaired_title`), 들여쓰기가 통째로 사라진 코드(`code_damage`)는 `hygiene_fail`로 제외한다. 탐지값·제목 꼴은 `clean.qa_policy`에 둔다. 기존 `qa_policy` 없는 산출의 `hygiene_fail`은 종전 제외 뜻을 유지한다. 표시와 제외를 같은 뜻으로 바꾸어 과거 산출을 재해석하지 않는다. 위생 글/답 좌표는 수정하지 않는다. 구체 탐지 한계와 음성 대조는 §17.29.

  - `mask_tag` — 글 칸에 대응표(`tables.mask_tag_map`)의 가림 표지(`kind = keep` 줄 제외 — 원천 글)가 있음(문서처럼 바꾸지 않으므로 표지가 남음). 표시만 — 파생이 학습 글을 만들 때 같은 대체 규칙을 쓸지는 파생 계약에서 정함(D2-0327 「나머지 추천대로」 — §17.24).
- **상류 표시는 다시 판정하지 않음**: ingest 가 이미 단 기록 표시(가려진 질문·잘린 응답·광고 안내문 질문 등 — Q2-132 ②, D2-0287 로 「뺌 — 표시 뒤 혼합」)는 qa 산출에 그대로 있고 혼합이 읽음.
- **`clean_qa_jsonl`(types 의 초안 타입)과의 관계**: 이 판은 QA 를 다시 쓰는 산출을 내지 않습니다(위생은 표시 겹으로 충분 — 글을 고치지 않으므로 사본이 필요 없음). 그 타입이 약속한 나머지(관련 등급·용도 목록·PII·품질 표시 — types `clean_qa_jsonl` 의 requires)는 이 판의 범위 밖이라 그 타입은 생산자 없는 초안으로 남고, 소비자(파생·벤치)는 지금처럼 `qa_jsonl` + 표시 겹을 읽음(§17.26 영향 도구 — 계획 §P2 의 산출 목록은 조율자가 고침).
- 셈: `prep.qa_hygiene_records{<칸>: n, fail, mask_tag}`(원천별 `by_source` 로 나눔). 시험 PR-49.

### 17.8 광고성(웹만 — D2-0323 ④)

- 대상: 원천 규칙 `ad` 를 선언한 원천(`clean` 이 문서마다 셈).
- 셈: 광고 키워드 적중 수(`tables.ad_keywords`, NFC 뒤 부분 문자열), 연락처 꼴 줄 수(전화 번호·메신저 아이디 꼴). 원천 안 문서 사이 반복 줄은 `cross` 가 셈(원천 전체를 봐야 하므로 — `prep.ad_repeated_lines_docs`).
- 표시: 적중 ≥ `ad_marking.keyword_hits_mark` → 속성 `ad`, ≥ `keyword_hits_strong` → `ad_strong`. 연락처·반복 줄 문턱이 null 이면 셈만.
- **문턱은 임시**(`ad_marking.status = provisional`): measure 에 상태를 적고, 사람이 표본 `ad_marking.review_sample_docs` 건을 본 뒤 정함(§17.24 「사람이 할 일」 ㉮). 표본을 여는 명령은 §17.2 표(`adsample` — 적중 구간별로 층을 나눠 결정적으로 고름, 본문은 화면에만).

### 17.9 수식(D2-0323 ⑥, D2-0269)

- `math: latex` 원천만: `\(…\)` → `$…$`, `\[…\]` → `$$…$$`. 이미 `$`·`$$` 이면 그대로. 구간 안 글자는 바꾸지 않음(기호·공백 규칙 밖). 같은 줄의 `$…$` 짝을 수식 구간으로 봄(이 원천은 LaTeX 추출을 거친 자료).
- 그 밖 원천: 맨 `$` 를 수식으로 판정하지 않음(통화 — 선행 §0 ⑤). 유니코드 수학 기호(`Sm`)는 처음부터 특수기호 대상 밖이라 그대로.
- **망가진 LaTeX 명령 복원**(꼴 F1): `math` 원천에서 C0 글자 + 영문자열이 `tables.latex_commands` 의 명령이고 그 제어 문자가 그 명령 첫 글자의 이스케이프(`\b`·`\f`·`\t`·`\v`·`\r`·`\a`)이면 `\` + 명령으로(`\x08egin` → `\begin`). 나머지 C0 는 §17.3 9 대로.
- 변환 결과의 수식: `page_parts` 의 `formula_text` 는 학습 글에 넣지 않음. 본문 안 `$$` 수식 블록이 오는지는 구현이 표본으로 확인(입력에 MathML 없음 — 선행 §0 ⑤).
- 시험: 수식이 있는 원천(FineMath·KCI·교재) golden — 수식 구간 바이트 불변.

### 17.10 영어 생각 구간(D2-0323 ⑩)

`think_markers` 원천: 여는·닫는 표지 사이 = 생각 구간. 표지는 본문에서 지우고 구간을 속성 `think`(`[start, end, 1.0]`)로. 닫는 표지가 없으면 문서 끝까지를 구간으로 하고 `prep.think_spans.unclosed` 에 셈. 지금 선언한 원천은 없습니다(문서가 있는 원천에 생각 구간이 없음 — 꼴 §4.2 의 YiSang·magpie text 0건). golden 만 둡니다. 넣을지는 지시 학습(SFT) 두 갈래 비교 뒤 사람 결정 — 열린 결정 Q2-141(D2-0327 ⑩).

### 17.11 스트리밍·메모리 상한

- **`clean`**: 입력 샤드를 차례로 읽고 쓰는 한 번 지나가기. 전량을 목록으로 들지 않습니다 — 판 1 의 `typechecks.py` `list(iter_lines(…))`·precheck 의 원천 이름 훑기(꼴 §4.2 E)를 없애고, 경계 검사(`inputs.boundary_recheck`)도 샤드마다 흘려 검사합니다.
- 붙잡아 두는 것(상한이 정해진 것만): `regroup` 의 원본 파일 하나의 문단(§20) · 보존 record 단위가 가리키는 지문 문서 id 집합(보존 목록 크기에 비례) · 해설 문서는 id(`cmt:…`)가 같은 원천 text 문서 id 뒤에 오므로 text 를 다 쓴 뒤 qa 를 흘려 씀(버퍼 없음).
- **`cross`**: 문서별 상태(서명·밴드 열쇠)는 조각 파일로, 메모리에는 조각 하나 + 평가 창 해시(평가 쪽 글 크기에 비례 — 작음).
- **메모리 상한 measure**: `prep.memory_mb{peak, base, bound, over_bound}`(단위 MB — `over_bound` 는 참/거짓) · 붙잡은 버퍼의 가장 큰 문서 수는 따로 `prep.largest_buffer_docs`(사용성 UX12 — 단위가 다른 값을 한 이름에 두지 않음). `bound` = 설정 `clean.max_rss_mb`(자원 값 — 실행 키 밖 `[tool].cache_ignore`, 바꿔도 다시 돌지 않음; `measures.json` 은 산출 정체성 밖이라 정직함 — spine `manifest.py` 의 content_id 정의). 넘어도 실패하지 않고 끝 화면에 경고 한 줄(설계 — 파일럿 peak 를 본 뒤 상한을 정함). 시험은 크기가 10배 다른 fixture 둘의 peak 차이가 고정 몫 안인지 봄(PR-33).
- **재개**: `_partial/<key>/<명령>/` receipt(판 1 과 같음). `cross` 는 단계(서명 → 밴드 조각 → 후보 → 검증 → 평가 겹침 → 쓰기)마다 receipt.
- 표본 실행의 고정 몫 셈(§16)은 그대로. 스트리밍이 되면서 `memory_rule = streaming` 이 사실이 됨(판 1 은 기록만).

### 17.12 설정 — `recipes/police/config/clean.yaml` 의 키

값은 그 파일에만 있습니다(여기는 키·갈래·읽는 쪽). 바꿀 때는 `recipes/police/config.local.yaml` 에 같은 키 경로로 적습니다(저장소 규칙 자체를 바꾸는 개발자만 `config/clean.yaml`). 「갈래」 — 사람 = 사람 결정에서 옮긴 값(바꾸려면 사람 결정) · 설계 = 이 계약이 정한 값(장부에 설계 범위 안의 결정) · 확인 대기 = 추천값을 넣고 사람 확인을 기다림(§17.24 — 회차 4 에서 D2-0327 로 모두 정해져 지금은 없음). 「바꾸면」(사용성 UX3 — 모든 파라미터는 spine 실행 키에 들어감, 예외는 `[tool].cache_ignore` 뿐): **결과** = 정제 글·표시가 바뀌어 다시 돎 · **꼴** = 글은 같고 파일 나눔만 바뀌지만 산출 id 가 바뀌어 다시 돎 · **자원** = 기록·경고만 바뀌고 실행 키 밖이라 다시 돌지 않음 · **고정** = 다른 값과 짝이라 홀로 바꾸면 뜻이 깨짐(바꾸려면 짝과 함께·사람 결정).

| 키 | 갈래 | 바꾸면 | 근거 | 읽는 명령(파라미터 이름) |
|---|---|---|---|---|
| `pii_mask`·`pii_keep`·`box_tables`·`annex_train_keep` | 사람 | 결과 | D2-0203·0034·0058 ①·0247 | clean(같은 이름) |
| `near_empty_docs`·`train_exclude_docs` | 사람 | 결과 | D2-0199 ⑥·D2-0227 | clean(같은 이름) |
| `hygiene.normalization`·`symbols`·`symbol_keep_categories`·`jamo` | 사람 | 결과 | D2-0323 ①②③·D2-0325 ① | clean·cross(`hygiene` — cross 는 학습 QA 위생의 같은 게이트, §17.7.1·감사 CL30) |
| `hygiene.sentence_gap_after_da` | 사람 | 결과 | 꼴 A12 추천 채택(D2-0323) | clean(`hygiene`) |
| `hygiene.entity_max_passes`·`nul`·`collapse_inline_spaces`·`max_blank_lines`·`tag_judge` | 설계 | 결과 | D2-0323 「설계 범위」 | clean·cross(`hygiene`) |
| `hygiene.mask_surrogate.*` | 사람(D2-0325 ②·D2-0327 ②③④ — `same_value`·`DATE`·`ADDRESS`·`PHONE`·`NUMBER`·`PASSWORD`·`CHARGE` 의 방향) + 설계(꼴 목록·범위·`seed` — 각 줄 표시) | 결과(`seed` 도) | D2-0325 ②·D2-0327·대체 조사 §6·§8 | clean(`hygiene`) |
| `tables.*`(`{path, sha256}`) | 설계(`ad_keywords` 는 사람 대기, `mask_tag_map` 은 사람 결정 D2-0327 ① 의 「대응표」·`surrogate_regions` 는 D2-0327 ③, `surrogate_names` 는 사람 결정의 「가상 목록」 — 표 내용은 설계) | 결과(해시를 함께 고침 — §17.3.1 순서) | §17.3.1 | clean·cross(`tables` — cross 는 게이트 표·`mask_tag_map`, 감사 CL30) |
| `page_roles_mark` | 사람 | 결과 | D2-0323 ⑬ | clean(`page_roles_mark`) |
| `near_empty_page_chars` | 설계 | 결과 | 꼴 §2.3(변환의 빈 쪽 판정과의 관계 §17.5.1) | clean(`near_empty_page_chars`) |
| `table_rules.digit_recall_min` | 사람 | 결과 | D2-0323 ⑫ | clean(`table_rules`) |
| `table_rules.form_table_min_cells`·`form_table_empty_share`·`merged_cell` | 사람 | 결과 | D2-0288 ①·D2-0247 | clean(`table_rules`) |
| `table_rules.multiline_cell_separator`·`pipe_in_cell` | 설계 | 결과 | D2-0288 ① 「구분 기호」·선행 §0 ⑥ | clean(`table_rules`) |
| `near_dup.threshold`·`verify`·`precision_sample_pairs` | 사람 | 결과 | D2-0323 ⑦ | cross(`near_dup`) |
| `near_dup.shingle`·`bands`·`rows` | 설계 | 고정(문턱과 짝 — 선행 §0 ③) | 선행 §4 — D2-0323 「설계 범위」 | cross(`near_dup`) |
| `dedup_priority` | 사람 | 결과 | D2-0323 ⑧ | cross(`dedup_priority`) |
| `eval_overlap.citation_doc_count_over`·`citation_editions` | 사람 | 결과 | D2-0323 ⑨ | cross(`eval_overlap`) |
| `eval_overlap.stem_jaccard_min` | 사람(D2-0327 ⑥ — null 로 두면 재기만) | 결과 | 선행 §5.5 (가)·감사 CL1 | cross(`eval_overlap`) |
| (`holdout.eval_overlap_min_chars` — 다른 파일, 정본 한 곳) | 사람 | 결과(고정 — 대조 스크립트의 창 정규화 `norm_win` 과 짝, §17.7·감사 CL24) | D2-0284 ① | cross(`min_chars`) |
| `replay.ccl_train_allowed`(키 이름은 옛 자리 그대로, **자리는 `config/clean.yaml` 맨 끝** — 2026-11-02 mix.yaml 에서 옮김: 앞단계 정제가 뒷단계 혼합 파일을 읽던 되먹임(단계 격리 시험 fx5)을 없앰. 파일 이름은 실행 열쇠에 들지 않아 옮겨도 다시 돌지 않음 ㉠ status·계획 앞뒤 같음) | 사람 | 결과 | D2-0080 ⑩·D2-0287 ② (6) | clean(`ccl_train_allowed` — `doc_license` 원천만) |
| `ad_marking.*` | 사람(문턱 둘·연락처·반복 줄은 대기) | 결과 | D2-0323 ④ | clean(`ad_marking`) · cross(`ad_marking`) |
| `formula_delimiters`·`think_spans` | 사람 | 결과 | D2-0323 ⑥⑩ | clean(같은 이름) · cross(`formula_delimiters` — 학습 QA 위생에서 수식 구간 보호를 가르는 구분자, 감사 CL50) |
| `shard_docs` | 설계 | 꼴 | §17.11 | clean·cross(같은 이름) |
| `max_rss_mb` | 설계(임시) | 자원 — `[tool].cache_ignore`(구현 커밋) | §17.11 | clean·cross(같은 이름) |
| `gate_fail_drop_min_docs` · `gate_fail_drop_min_docs_by_run.<run>` | 결정(D2-0376·D2-0378) | 전체 실행 postcheck 의 게이트 빼기 상한만 — 문서 출력 불변 | §17.15 | clean(파라미터 `gate_fail_drop_min_docs`) |
| `subset_keep_rate_by_run.<run>` | 결정(D2-0380) | 결과 — 그 run 이 정제하는 단위 집합(해시 순위 아래 비율만) | §9 | clean(파라미터 `subset_keep_rate`) |
| `source_rules.<원천>` | 설계(규칙 켜기 — 그 규칙의 값이 사람 값이면 그 근거를 줄 주석에. `edition` 값 = `canonical`·`processed`·`web` 셋 중 하나, 판끼리 순서는 사람 값 `dedup_priority`). **학습 QA 만 있는 원천**(clean run 없음 — 2026-11-02 열 원천)도 항목을 둠: 기록에 닿는 규칙(`math`·`restore_jamo`·`labeler_instructions`·`mask_tags`)만 뜻이 있고 `edition` 은 적지 않음(빈 `{}` = 규칙 없음 — 빠뜨림과 가르려고) | 결과 | §17.4·§17.7.1 | clean(`source_rule` = 그 run 원천의 항목) · cross(`source_rules` 전체) |
| `open_groups.<묶음>`(`law`·`police_docs`·`aihub`·`public_web`·`cross`) | 설계(운영 스위치 — 추천값: `law` 만 true) | 없음 — run 을 켜고 끌 뿐(레시피 `enabled_by`, 파라미터가 아님 — 실행 열쇠 밖) | §17.20 | 레시피(정제 33 run·가로지름 run 의 `enabled_by`) |
| (문안 — 구현 커밋에서 더함) `full_run_approval` | 사람이 적는 승인(배포 값 null) | 자원 — `[run].approval_param`·`cache_ignore` | 「표본 먼저」(§17.2 4·7) — pbench `holdout.study_full_run_approval` 과 같은 꼴 `D2-NNNN@<표본 id12>` | clean·cross(`full_run_approval`) |
| 판 1 키 `spacing_model`·`page_roles_drop`·`keep_law_footnotes`·`dedup`·`mask_tag_density_max` | 옛 값 | 판 2 는 읽지 않음 | D2-0287 ② (2)·D2-0323 ⑬⑪ 이 대체, `dedup` 은 `near_dup` 이 대체, `mask_tag_density_max` 는 사람 결정 D2-0327 ⑤ 가 삭제(원천 규칙 `mask_tag_density`·제외 사유 `mask_tag_dense` 도 없음). `keep_law_footnotes: true` 는 지금 결정(⑪)과 **반대 값** — 어느 run 도 읽지 않아 결과에 영향은 없음. 지우는 일은 설정 나누기 시험 기준선과 같은 커밋(§17.26 시험 담당 — `spacing_model` 만 판 3 까지 둠) | — |

`full_run_approval` 을 이번에 설정에 넣지 않는 까닭: 설정 나누기 시험이 「선언한 판 2 키 14개」 밖의 새 최상위 키를 막고(`CLEAN_V2_KEYS`), 읽는 도구가 없는 승인 자리를 먼저 두면 사람이 값을 적어도 아무 일이 일어나지 않음 — 읽는 구현과 시험 기준선을 같은 커밋에서.

### 17.13 입력·출력 양식(D2-0282 ③ 틀 — 필드·형식)

#### 17.13.1 디렉터리

```
output/prep/<원천>-clean/<id12>/          # clean — 원천 하나
  manifest.json  resolved_config.yaml  measures.json  status.json
  documents/shard_000000.jsonl.zst …      # 문서(입력 문서 + 만든 문서, id 오름차순)
  attributes/pmodel__prep__<이름>/shard_000000.jsonl.zst …   # 속성 사이드카(문서와 줄 수·id 같음)
  logs/run_context.json  logs/measures_meaning.json
  logs/removed_by_doc.jsonl.zst         # 문서 단위 흔적(§17.15.1) — 지운·바꾼 것이 있는 문서만 {id, removed{<칸>: n}}, 산출 정체성 밖(logs/)
  logs/dropped_docs.jsonl               # 내보내지 않은 빈 본문 문서(§17.15 prep.ledger) — {id, reason, input_reason}, id 순, 산출 정체성 밖(logs/)
output/prep/clean-marks/<id12>/           # cross — 하나
  manifest.json  resolved_config.yaml  measures.json  status.json  marks.json
  marks/shard_000000.jsonl.zst …          # 표시가 있는 문서·기록만(id 오름차순)
  logs/near_dup_sample_pairs.jsonl        # 표본 실행만 — id·Jaccard 만
```

#### 17.13.2 `clean` 문서 한 줄(합성 예 — md 입력)

```json
{"id": "md:synth/pdf/a.pdf", "text": "# 제1장 총칙\n\n본문 …", "source": "police_manual",
 "metadata": {"doc_role": "corpus", "origin_method": "human", "md_source_id": "raw:synth/pdf/a.pdf", "book_id": null,
              "render": {"dialect": "md-v1", "renderer": "prep.md", "version": "2"}, "extractor": {"tool": "pdf2md", "engine": "mineru", "engine_version": "…"}},
 "labels": {"quality_bucket": "unjudged", "relevance_tier": "U", "exclude_reason": null, "page_basis": "pdf-physical",
            "pii": {"rules": "pii-1", "masked": {}}},
 "page_spans": [{"page": 1, "label": null, "start": 0, "end": 812, "page_role": "toc"}, {"page": 2, "label": "3", "start": 812, "end": 2540, "page_role": "body"}],
 "attributes": {}}
```

- text 입력 문서: `metadata` 는 입력 그대로(바이트 대조). 만든 문서(발췌·해설): §17.4 의 metadata.
- md 입력 문서 metadata(정제가 지음): `doc_role = corpus`, `origin_method`(md manifest provenance), `md_source_id`(md 의 `source_id`), `book_id`(`book` 원천만, 아니면 null), `render`(`renderer = prep.md`), `extractor`(md 의 것 그대로). 원천 쪽 품질값(quality)은 옮기지 않음(md 산출에 그대로 있음).
- `labels.exclude_reason` 이 있는 문서도 본문과 함께 남음. `attributes` 는 in-band 로 비우고 사이드카에 둠(types 주석 — 최종본에서만 in-band 병합).

#### 17.13.3 속성 사이드카 한 줄

```json
{"id": "md:synth/pdf/a.pdf", "attributes": {"pmodel__prep__table_digit_low": [[1203, 1990, 1.0]]}}
```

속성 이름(닫힌 목록 — 모두 `pmodel__prep__` 뒤): `reserved_doc` · `reserved_item` · `table_digit_low` · `page_digit_low` · `form_table` · `table_excluded` · `overlap_page` · `spacing_fail_page` · `think` · `ad` · `ad_strong` · `context_dependent` · `short_paragraph` · `surrogate`(가상 값 넣은 자리 — §17.3.4) · `court_masked`(법원식으로 바꾼 자리) · `figure_excluded`(H21 그림과 이름표, 소비 뷰 학습 제외). 문서 전체에 걸린 표시는 `[[0, len(text), 1.0]]`(Dolma 꼴 — 문서 단위 속성도 구간). 표시가 없는 문서도 줄은 있고 값은 `{}`(정렬 검사 `attributes.sidecar_alignment`).

#### 17.13.4 `cross` 표시 한 줄(`marks/`)

```json
{"id": "aihub_019:judgment:2010나417", "unit": "doc", "source": "aihub_019", "input": "merkle:sha256:…",
 "dup": {"kind": "near", "cluster": "dup:3f9a1c0b2d4e", "rep_id": "prec:100083", "jaccard": 0.91, "of_reserved": false},
 "eval": null, "flags": [], "hygiene": null}
{"id": "qa:aihub_civil:…", "unit": "record", "source": "aihub_civil", "input": "merkle:sha256:…",
 "dup": null, "eval": {"kind": "item", "spans": [{"field": "prompt.question", "start": 0, "end": 88}], "eval_refs": ["9c1e…"]}, "flags": ["labeler_instruction", "hygiene_fail"], "hygiene": {"char": 1}}
```

`marks.json` = `{rules{near_dup{…}, eval_overlap{min_chars, citation_doc_count_over, citation_editions, stem_jaccard_min, norm = "norm_win"(§17.7 — 정본 대조 스크립트와 같은 정규화의 이름)}, compare_text{surrogate_placeholder: "U+FFFC"}, qa_hygiene{gate_rule}}, inputs[{role, content_id, source}], counts{…}}`. 줄 칸: `eval.kind` ∈ {`item`, `item_answer`, `passage`} · `flags` ∈ {`labeler_instruction`, `hygiene_fail`, `hygiene_mark`, `mask_tag`} · `hygiene` = 기록의 게이트 칸별 남은 수(걸린 칸만, 문서 줄은 null — §17.7.1). 표시가 하나도 없는 문서·기록은 줄이 없음(희소). 소비자는 `inputs` 에 그 산출물이 있는지로 「검사했으나 표시 없음」과 「검사하지 않음」을 가름.

### 17.14 precheck · postcheck · 오류

**precheck 와 오류 이름의 대응**(사용성 UX10 — 한 검사는 오류 이름 하나. 공통 오류 이름·끝 코드는 vertical-slice §A5. `clean`·`cross` 칸의 ● = 그 명령이 도는 검사)

| precheck | clean | cross | 오류 | 무엇을 |
|---|---|---|---|---|
| `params.outdated` · `params.schema` | ● | ● | `param_invalid` | 파라미터 꼴·옛 판 이름 |
| `params.implemented` | ● | ● | `param_value_not_implemented` | 구현 안 된 값(예: `same_value` 의 모르는 값) |
| `params.full_run_approved`(구현 커밋 — §17.12 문안) | ● | ● | `full_run_not_approved` | 표본 없는 전체 실행에 승인 값이 없음·표본 id 와 다름(pbench 와 같은 꼴) |
| `params.license_param` | ● | | `param_invalid` | `doc_license` 원천인데 `ccl_train_allowed` 가 없음, 또는 반대 |
| `inputs.manifest` | ● | ● | `input_missing` | 입력 manifest 를 읽을 수 없음 |
| `inputs.not_sample` | ● | ● | `input_is_sample` | 표본 산출을 전체 실행 입력으로 받음 |
| `inputs.one_body` | ● | | `input_combo_invalid` | text·md 가 둘 다 있거나 둘 다 없음 |
| `inputs.boundary_recheck`(샤드마다 흘려서) | ● | | `input_invalid` | 입력 타입 검사 다시 |
| `inputs.provenance_passthrough` | ● | | `input_invalid` | 입력 출처 등급이 spine 의 닫힌 목록 밖 |
| `inputs.registry_study` | ● | ● | `input_invalid` | 연구용 판이 아님(가르는 법 §17.1.4) |
| `inputs.registry_units_known` | ● | | `input_invalid` | 보존 단위 kind·reason·정책이 types enums 밖 |
| `inputs.registry_lineage` | ● | | `input_invalid` | 보존 목록이 이 입력(또는 같은 raw 부모의 qa, 정식 변환 MD와 같은 raw 부모의 text 형제)으로 만들어지지 않음 |
| `inputs.qa_same_source` | ● | | `input_invalid` | qa 의 원천·raw 부모가 본문 입력과 다름 |
| `inputs.qa_needed` | ● | | `input_missing` | record 단위·`commentary_from_qa` 가 있는데 qa 없음(문구 §17.1.4) |
| `inputs.digits_needed` · `inputs.digits_match` | ● | | `input_missing` · `input_invalid` | `table_digit_check` 원천인데 `digits` 없음 · digits 의 md content_id 가 이 run 의 md 와 다름 |
| `inputs.source_rule_declared` | ● | ● | `source_rule_invalid` | clean: 이 원천의 `clean.source_rules` 항목·`edition` 이 없음 · cross: `cleans` 입력 원천의 항목·`edition` 이 없음, 또는 학습 `qa` 입력 원천의 항목이 없음(빈 `{}` 가능 — `edition` 은 묻지 않음, 2026-11-02). 평가 쪽(`eval_qa`)은 묻지 않음 |
| `inputs.source_rule_known` | ● | ● | `source_rule_invalid` | 규칙 이름이 §17.4 닫힌 목록 밖이거나 값 꼴이 틀림 |
| `inputs.exclude_docs_present` | ● | | `source_rule_invalid` | `exclude_docs` 의 id 가 입력에 없음(오타 막기) |
| `inputs.tables_digest` · `inputs.tables_format` | ● | ● | `table_file_invalid` | 대응표 파일이 없음·해시가 다름·`sha256: null`·형식이 틀림(§17.3.1). cross 는 학습 QA 위생의 게이트 표·`mask_tag_map` 을 씀(감사 CL30) |
| `inputs.overlap_list_digest` | ● | | `table_file_invalid` | `page_overlap_list` 파일의 해시가 다르거나 `name` 이 원천 안에서 유일하지 않음 |
| `inputs.clean_contract` | | ● | `input_invalid` | 모든 `cleans` 입력이 prep 계약 판 2 산출 |
| `inputs.clean_same_registry` | | ● | `input_invalid` | 모든 `cleans` 입력(정제 산출)의 registry 부모 = 이 run 의 `registry`(검사 이름은 그대로) |
| `inputs.qa_train_side` | | ● | `input_invalid` | 학습 쪽 `qa` 의 권리 train ≠ deny(평가 전용 qa 가 학습 쪽에 섞이지 않게) |
| `inputs.eval_list` | | ● | `input_invalid` | `registry_eval` 이 평가 목록(가르는 법 §17.1.4)·승인됨 |
| `inputs.eval_qa_matches_list` | | ● | `input_invalid` | `eval_qa` 의 content_id 집합 = 평가 목록 `registry.json.inputs` 의 qa 집합(감사 CL13) |
| `inputs.canonical_present` | | ● | `input_missing` | `citation_editions` 원천의 `cleans` 입력이 하나 이상 |
| `upstream.revoked` | ● | ● | `upstream_revoked` | 입력이 철회됨 |
| `rights.store_allowed` · `rights.train_allowed`(새 — train ∈ {allow, poc_only}) | ● | ● | `rights_action_denied` | 학습 금지 원천 |
| `rights.evaluate_allowed` | | ● | `rights_action_denied` | 평가 qa 의 evaluate 권리(대조는 평가 쓰임) |
| `output.dir_writable` | ● | ● | `output_not_writable` | 출력 자리 |
| `output.disk_space` | | ● | `disk_full` | 조각 파일 자리(입력 글자 수로 어림) |
| `output.by_key` | ● | ● | (오류 아님) | 같은 실행 키의 산출이 이미 있으면 다시 쓰지 않음 |

판 1 의 `inputs.registry_covers_source`·`inputs.provenance_human` 은 없앰(§17.16 (a)).

**postcheck(`clean`)** — types `clean_text_jsonl` 의 checks ∪ requires(상속 포함, 판 1 과 같은 목록) + 도구 고유: `prep.docs_accounted`(입력 문서 id 집합 ⊆ 출력 ∪ 뺀 빈 본문 문서 — 뺀 문서는 출력에 없고 `logs/dropped_docs.jsonl` 에 있음, 그 판정을 다시 돌려 같음; 출력 − 입력 = 만든 문서뿐이고 만든 문서는 §17.4 의 id 꼴, id 순) · `prep.metadata_unchanged`(text 입력 문서) · `prep.metadata_rule`(md 입력·만든 문서 metadata = §17.13.2 규칙) · `prep.hygiene_gate` · `prep.hygiene_idempotent` · `prep.surrogate_recheck`(처음 문안 `prep.surrogate_rule` — measure 이름과 겹쳐 고침, 감사 CL28; 6a 를 입력에서 다시 돌려 같은 자리·같은 값, 속성 자리 = 바꾼 자리) · `prep.page_roles_rule`(md 입력에서 쪽 역할을 다시 셈 = page_spans) · `prep.tables_rule`(HTML 표 태그 0, 표 결과 사유별 다시 셈 일치) · `prep.box_tables_recheck`(판 1 — 결과 이름만 판 2 표로) · `prep.table_digit_rule` · `prep.source_rules_recheck`(원천 규칙마다 다시 돌린 셈 = measure — 처음 문안 `form_rules_recheck`) · `prep.license_values_seen`(전체 실행만) · `prep.reserved_rule`(보존 표시 = registry 에서 다시 유도한 집합) · `prep.attributes_rule`(속성 이름 ∈ §17.13.3 목록, 문서 단위 표시 구간 = 문서 전체) · `prep.pii_recheck` · `prep.labels_rule`(제외 사유 다시 유도 일치, 판 2 도 relevance_tier U·quality_bucket unjudged) · `prep.ledger_closure` · `prep.no_absolute_paths` · 공통 셋(`artifact.measures_present`·`artifact.resolved_config`·`artifact.files_listed`). 실패하면 모두 `postcheck_failed` — 남는 것과 문구는 §17.3.3 「게이트가 실패했을 때」(다른 postcheck 도 같은 자리: `<run_dir>/status.json` 의 `failures[]`, 고칠 자리는 항목마다 recovery).

**postcheck(`cross`)** — 새 타입 `clean_marks` 의 checks(§17.18) + `prep.marks_reference_inputs`(모든 id 가 입력에 있음) · `prep.cluster_rule`(대표 순서·보존 문서 대표 아님·`of_reserved` 유도) · `prep.near_dup_verified`(적힌 Jaccard ≥ 문턱, 쌍 열쇠 해시 순 앞 쌍 표본은 다시 재서 같음) · `prep.eval_overlap_rule`(갈래 판정을 평가 좌표에서 다시 유도해 같음 — 표본) · `prep.qa_hygiene_rule`(기록 표시를 같은 게이트 함수로 다시 유도해 같음 — 표본) · `prep.no_eval_text` · `prep.ledger_closure`(cross 의 `prep.ledger` — 아래 §17.15, 감사 CL37) · `prep.no_absolute_paths` · 공통 셋.

**오류**(공통 이름은 그대로 + 아래 넷. 회복 문구 정본은 구현 커밋의 tool.toml `[errors]` — 문안. 문구의 설정 자리는 언제나 `recipes/police/config/clean.yaml`(저장소 값)·`recipes/police/config.local.yaml`(내 기계에서 바꿀 값) — 처음 문안의 「config.yaml」은 설정 나누기 뒤 틀린 자리라 고침, 사용성 UX4·UX5):

| 이름 | class | 회복 문구(문안) |
|---|---|---|
| `table_file_invalid`(처음 문안 `table_file_mismatch` — 하나로) | config | 「대응표 `<이름>` 을(를) 쓸 수 없습니다 — `<까닭: 파일이 없음 / sha256 이 설정과 다름 / 설정의 sha256 이 비어 있음 / 형식이 틀림(줄 N: …)>`. 표를 고쳤다면 `sha256sum <파일>` 값을 `sha256:` 을 붙여 설정 `clean.tables.<이름>.sha256`(PUA 표는 `clean.tables.pua.<계통>.sha256`, 겹침 목록은 `clean.source_rules.<원천>.page_overlap_list.sha256`)에 옮겨 적고(prep.md §17.3.1 순서), 고친 적이 없다면 저장소의 그 파일을 되돌린 뒤 같은 명령을 다시 실행합니다. 표를 바꾸면 그 표를 쓰는 정제 실행이 모두 다시 돕니다」 |
| `source_rule_invalid`(처음 문안 `source_rule_missing`·`input_invalid` 두 갈래를 하나로) | config | 「원천 `<원천>` 의 정제 규칙 `clean.source_rules.<원천>` 이 `<까닭: 없음 / edition 이 없음 / 모르는 규칙 이름 <이름> / exclude_docs 의 id <id> 가 입력에 없음>`. edition 은 `canonical`(정본 — 법령·판례·행정규칙 본문)·`processed`(가공본)·`web`(웹) 가운데 이 원천에 맞는 하나를 적습니다(판끼리의 순서는 사람 결정 D2-0323 ⑧ 의 `dedup_priority`). 규칙 이름은 prep.md §17.4 표에 있는 것만 씁니다. 저장소 규칙이면 `recipes/police/config/clean.yaml`, 내 기계에서만이면 `recipes/police/config.local.yaml` 에 적고 같은 명령을 다시 실행합니다」 |
| `input_combo_invalid` | input | 「본문 입력이 `text` 와 `md` 에 둘 다 있거나 둘 다 없습니다. 레시피 `recipes/police/recipe.yaml` 단계 `clean` 의 run `<run id>` `consumes` 에 둘 중 하나만 둡니다(ingest 원천은 text, 변환 결과는 md)」 |
| `full_run_not_approved`(구현 커밋) | config | 「표본 실행 없이 전체 실행을 하려면 사람 승인이 필요합니다. `pmodel run <단계> --run <run id> --limit <N>` 으로 표본을 먼저 돌려 데이터 점검을 받고, 사람이 승인하면 설정 `clean.full_run_approval.<run id>` 에 `D2-NNNN@<표본 id 12자>` 를 적습니다(prep.md §17.2)」 |

`rights_action_denied` 회복 문구에 train 을 더함(문안): 「입력의 rights.store 가 deny 이거나 **rights.train 이 deny**(학습 금지 원천 — 정제는 학습 경로라 받지 않음)입니다. 원천 권리는 사람이 정하는 값입니다 — 레시피 `recipes/police/sources.toml` 의 그 원천 항목을 확인하고, 평가 전용 원천이면 이 run 을 레시피에서 뺍니다」.

### 17.15 measures — 이름에 단위(사용성 UX12)

**규칙**: 이름 끝이 단위입니다 — `_docs`(문서)·`_records`(QA 기록)·`_pages`(쪽)·`_paragraphs`(문단)·`_lines`(줄)·`_chars`(글자 — 코드포인트)·`_tables`(표)·`_items`(태그·엔터티 같은 낱개)·`_places`(고친 자리)·`_spans`(구간)·`_pairs`(문서 쌍)·`_groups`(묶음)·`_mb`·`_seconds`. **하위 키는 단위가 같은 갈래 이름**이고(이름의 단위를 물려받음), 단위가 다른 값은 다른 이름으로 뗍니다. 하위 키 이름은 그것을 만든 규칙·속성·사유의 이름을 그대로 씁니다(`source_rules` 의 규칙 이름, 속성 이름, `exclude_reason` 값). 예외(공통 규약 이름 — spine 이 이 이름으로 읽음): `prep.ledger`(손실 장부 — `pmodel show` 가 끝이 `.ledger` 인 이름의 뜻 문구 「단위 = …」에서 단위를 읽음, `pmodel_core/cli.py`; 처음 문안의 `prep.ledger_docs` 는 이 규약을 깨 되돌림)·`prep.sample`·`prep.extrapolated_full`·`prep.wall_seconds`·`prep.peak_rss_mb`·`prep.test_knobs`. 참/거짓·규칙 판 값·분포(비율의 사분위·히스토그램)는 단위 없는 이름(`prep.registry_has_source`·`prep.surrogate_rule`·`prep.eval_overlap_stem_jaccard` — 감사 CL38).

| 이름 | 명령 | 뜻 |
|---|---|---|
| `prep.flow_docs` | clean | `{in, created_regroup, created_commentary, dropped, out}` — 입력·만든·뺀(빈 본문)·출력 문서(처음 문안 `prep.input_docs` — 출력까지 담아 이름을 고침) |
| `prep.excluded_docs` | clean | `{<exclude_reason>: n}` — 제외 표시한 문서(0 인 사유도 적음) |
| `prep.ledger` | 둘 다 | 손실 장부(뜻 문구에 단위). clean: 단위 = 문서, **`in + created = out + Σ dropped`**, `dropped = {empty_input_body: n, empty_body_after_clean: n, hygiene_gate_failed: n}`(세 키 모두 언제나 적음 — 0 포함). `hygiene_gate_failed`(D2-0372) = 설정 `clean.hygiene.gate_fail_drop_max_rate` 가 있을 때 게이트 칸이 0 이 아니거나 md 방언 검사(§ dialect.md_v1_syntax)에 걸린 문서 — 그 문서만 내보내지 않고 measure `prep.gate_dropped_chars`(칸별·dialect)로 셈. 입력 문서 대비 비율이 그 값을 넘으면 postcheck `prep.hygiene_gate` 실패(규칙 결함 신호). 파라미터 `gate_fail_drop_min_docs`(config `clean.gate_fail_drop_min_docs`, D2-0376)가 있으면 상한 = max(비율 × 입력, 그 문서 수) — 작은 원천용. 값이 없으면 종전대로 문서 하나라도 걸리면 실패. 빈 본문 문서만 내보내지 않음(2026-11-02 확정 — 처음 문안 「`dropped = {}`, 지우지 않음」을 고침): types 의 `text.nonempty`(출력 문서마다 본문이 비지 않음)를 지키는 길이 「내보내지 않음」뿐이기 때문. `empty_input_body` = 입력 본문이 처음부터 빔(md 입력의 `md = ""` — 변환 사유 `conversion_error`·`ocr_only`·`encrypted`·`conversion_timeout` 등, 사유는 `logs/dropped_docs.jsonl` 의 `input_reason`), `empty_body_after_clean` = 입력에 글이 있었는데 정제 뒤 비었음(정제가 다 지운 것 — 0 이 아니면 표본에서 볼 것). 본문이 남은 제외 문서(`labels.exclude_reason` 표시)는 지금처럼 출력에 남음(빼는 일은 혼합). text 입력은 ingest 가 제목 헤딩을 두어 비지 않으므로(§10 의 `text.nonempty` 주석) 보통 두 키 모두 0 · cross: 단위 = 입력 단위(문서·기록을 한 단위로 셈 — 뜻 문구 「단위 = 입력 단위(문서·기록)」), `in = marked + unmarked`(표시 줄이 있는 단위 + 없는 단위), `dropped = {}`(표시만 냄) — postcheck `prep.ledger_closure` 가 두 명령 모두 이 식을 봄(감사 CL37) |
| `prep.body_chars` | clean | `{in, out}` 본문 글자 |
| `prep.gate_left_chars` · `prep.gate_left_items` | clean | 게이트 남은 수 `{<칸>: n}` — 모두 0 이어야 manifest 를 씀 |
| `prep.control_removed_chars` | clean | `{c0, c1, fffd, nonchar, zero_width, soft_hyphen, nul_to_space}` |
| `prep.symbols_removed_chars` | clean | `{total, by_block{<유니코드 블록>: n}, by_source_top[{code, n}]}`(원천 안 상위 코드 20) — 남긴 범주는 따로 `prep.symbols_kept_chars{<범주>: n}` |
| `prep.pua_mapped_chars` · `prep.pua_removed_chars` | clean | `{<계통 \| unmapped>: n}` · 지운 코드는 `prep.pua_removed_top_chars[{code, n}]`(상위 20 — 처음 문안 `pua_removed_top`, 감사 CL38) |
| `prep.char_map_chars` · `prep.jamo_restored_chars` | clean | `{<class>: n}`(대응표 `class` 열) · 되돌린 글자 |
| `prep.jamo_unrestored_docs` | clean | 되돌린 뒤에도 결합 자모가 남아 제외 표시한 문서(제외 사유 이름과 같게 — 처음 문안 `jamo_left_docs`) |
| `prep.tags_removed_items` · `prep.entities_unescaped_items` | clean | 지운 태그 `{<요소 이름>: n}` · 푼 엔터티 |
| `prep.entities_kept_items` | clean | `{<엔터티 이름>: n}` — 대응표 `tables.entity_keep` 에 있어 그대로 둔 엔터티 꼴(게이트 밖, §17.3.3) |
| `prep.uppercase_angle_items` | clean | `mask_tags` 를 선언하지 않은 원천의 대문자 꺾쇠 낱말(글로 둠) `{<낱말>: n}` 상위 20(처음 문안 `uppercase_angle_words` — 감사 CL38) |
| `prep.surrogate_places` | clean | `{<종류>: n, deleted, josa_mismatch, hanja_paren_removed, check_digit_broken, skipped_protected}` — 바꾼 자리(가상 값 + 법원식) · 검증 숫자를 틀리게 만든 자리(카드·주민번호류) · 코드 울타리·수식 구간 안이라 바꾸지 않은 표지 |
| `prep.surrogate_docs` | clean | `{surrogate, court_masked}` — 그 속성이 비지 않은 문서 |
| `prep.mask_tag_items` | clean | `{<원천 표지 이름>: n}` — 입력에 나온 대응표 표지(대응 전 이름 — 처음 문안 `mask_tags_seen`, 감사 CL38). `kind = keep` 표지도 여기에만 셈(바꾸지 않으므로 `prep.surrogate_places` 에는 없음) |
| `prep.surrogate_rule` | clean | 규칙 판(`surr-2`)·`same_value` 값·검증 숫자 규칙 이름(`luhn`·`resreg`) — 규칙 기록(postcheck 이름은 `prep.surrogate_recheck`) |
| `prep.whitespace_fixed_places` · `prep.sentence_gaps_inserted_places` | clean | 고친 자리 |
| `prep.page_roles_pages` | clean | `{toc, blank, references, cover, body}` 쪽 수(md 입력) |
| `prep.page_info_removed_lines` | clean | `{page_markers, figure_markers, page_parts_lines, edge_page_number_lines, header_lines, page_number_lines, print_stamp_lines}` — 뒤 셋은 원천 규칙 이름(처음 문안의 `header_footer_line`·`header_line` 은 이름이 비슷해 고침) |
| `prep.page_info_removed_chars` | clean | 위와 같은 하위 키의 지운 글자 수(사용성 UX14) |
| `prep.page_parts_unused_chars` | clean | `{<part_role>: n}` — 학습 글에 넣지 않은 부속의 글자(§17.5.1 ⑤) |
| `prep.page_joins_places` | clean | `{continues_prev, hangul_hangul}` 쪽 경계 이음 |
| `prep.tables_by_outcome_tables` | clean | `{html_gfm, single_cell_unwrapped, nested_flattened, nested_excluded, form_table, box_gfm, box_flattened, box_kept}` |
| `prep.table_digit_pages` | clean | `{judged, table_digit_low, page_digit_low, unknown}`(속성 이름과 같게 — 처음 문안 `table_low`·`nontable_low`) |
| `prep.source_rules_docs` | clean | 원천 규칙 이름마다 걸린 문서 수(0 포함 — 처음 문안 `form_rules_docs`, 설정 키 `source_rules` 와 같게) |
| `prep.regroup_paragraphs` · `prep.regroup_excerpt_docs` | clean | `{grouped, singles}` · 만든 발췌 문서(처음 문안은 한 이름 안에 단위가 섞임) |
| `prep.overlap_pages` | clean | 겹침 목록으로 표시한 쪽(목록 합과 같아야 함) |
| `prep.license_docs` | clean | `{<원천 표기 값>: n}`(허용 목록 안팎 모두) |
| `prep.ad_marked_docs` | clean | `{ad, ad_strong}` · 문턱 상태는 `prep.ad_marking_status`(provisional·confirmed) |
| `prep.think_spans` | clean | `{marked, unclosed}` |
| `prep.letter_spaced_lines` · `prep.spacing_one_syllable_docs` | clean | 휴리스틱 셈만(분포 — 사분위) |
| `prep.reserved_docs` | clean | `{reserved_doc, reserved_item}` — 보존 표시한 문서 |
| `prep.registry_units` · `prep.registry_has_source` | clean | `{doc, item, record}` 이 원천의 보존 단위 · 이 원천이 목록에 있나(처음 문안은 한 이름 안에 섞임) |
| `prep.pii` | clean | 판 1 그대로(범주 이름이 단위 — 「가린 자리」) |
| `prep.memory_mb` · `prep.largest_buffer_docs` | 둘 다 | `{peak, base, bound, over_bound}` — `peak` 는 공통 `prep.peak_rss_mb` 와 같은 값 · 버퍼의 가장 큰 문서 수 |
| `prep.cross_input_docs` · `prep.cross_input_records` | cross | 원천별 입력 수 |
| `prep.exact_dup_groups` · `prep.exact_dup_docs` | cross | 묶음 수 · `{members, non_rep}` |
| `prep.near_dup_pairs` · `prep.near_dup_groups` · `prep.near_dup_docs` | cross | `{candidate, verified}` · 묶음 수 · `{members, non_rep}`. 조각·밴드·행·「정확히 문턱인 쌍의 후보 확률」은 `marks.json.rules.near_dup` 에(규칙 기록 — 셈이 아님) |
| `prep.dup_of_reserved_docs` | cross | `of_reserved` 로 표시한 학습 쪽 문서 |
| `prep.eval_overlap_records` · `prep.eval_overlap_docs` | cross | `{item, item_answer, passage}` — `by_eval_source`·`by_train_source` 로 나눔. records 에는 `citation_stem_by_eval_source`(질문 줄기가 원천 인용이라 셈만 한 겹침 — 「법조문 인용 문항」, §17.7)도 있음 |
| `prep.eval_overlap_spans` | cross | `{citation_under_80, citation_80_plus, passage}` 구간 수(원천 인용은 여기서만 셈 — `citation_under_80` = 하한 이상 80 미만; 처음 문안 `citation_45_79` 는 하한 값을 이름에 박아 고침, 감사 CL46) |
| `prep.eval_overlap_stem_jaccard` | cross | 줄기 5-그램 Jaccard 분포(사분위·0.1 칸 히스토그램 — 값 확인용, `stem_jaccard_min` 이 null 일 때도) |
| `prep.qa_hygiene_records` | cross | `{<게이트 칸>: n, hygiene_fail, mask_tag}`, `by_source` 로 나눔(§17.7.1) |
| `prep.labeler_instruction_records` | cross | 표시한 기록 |
| `prep.ad_repeated_lines_docs` | cross | 원천 안 문서 사이 반복 줄 분포(웹 원천) |
| `prep.subset` | clean(선택) | `{keep_rate, docs_seen, docs_kept, units_seen, units_kept, registry_units_forced}` — `subset_keep_rate` 를 켠 실행에만 있는 키(끄면 키 자체가 없음 — 0·null 이 아님). `docs_kept` = 장부 `in`(표본 실행은 그 이상), `registry_units_forced` = 보존 문서 때문에 비율과 무관하게 남긴 단위 수. 이 이름이 **optional** 인 까닭: 필수 이름으로 두면 옛 산출물의 measures 키 집합이 달라져 단독 재검사가 깨짐(§9) |
| `prep.sample` · `prep.extrapolated_full` · `prep.wall_seconds` · `prep.peak_rss_mb` · `prep.test_knobs` | 둘 다 | 판 1 그대로(공통 §A3) |

#### 17.15.1 지운 양을 보는 자리(사용성 UX14)

- **원천 전체**: 위 measure(`pmodel show <산출물>` 이 measures 를 보여 줌) — 칸별 지운 글자(`*_removed_chars`)·지운 줄(`page_info_removed_lines`)·쪽 정보 지운 글자(`page_info_removed_chars`)·넣지 않은 부속(`page_parts_unused_chars`)·바꾼 표지(`surrogate_places`).
- **문서 단위 흔적**: `logs/removed_by_doc.jsonl.zst`(지운·바꾼 것이 있는 문서만, `{id, removed{<칸>: n}}` — 칸 이름 = 위 measure 의 하위 키 이름, 가상 값으로 바꾼 자리는 칸 `surrogate`; `logs/` 라 산출 정체성 밖, 결정적으로 id 순).
- **모아 보는 명령**: `uv run python -m pmodel_prep removed <clean 산출 경로> [--class <칸>] [--top <수>]`(§17.2 표) — 칸별로 가장 많이 지운 문서와 지운 글자 코드, 자리 앞뒤 20자를 화면에. 정제 산출은 학습 쪽 글이라 화면에 내도 됨(평가 쪽 글이 아님).

판 1 의 이름과 판 2 의 이름(사용성 UX13 — 판 1 산출의 measures 는 그대로, 판 2 산출부터 아래 이름):

| 판 1 | 판 2 |
|---|---|
| `prep.docs{in, out, excluded}` | `prep.flow_docs{in, created_*, out}` + `prep.excluded_docs{<사유>}` |
| `prep.box_tables{candidates, normalized, kept{<사유>}}` | `prep.tables_by_outcome_tables{box_gfm, box_flattened, box_kept, …}`(여러 줄 칸 사유는 없어짐 — 이제 구분 기호로 GFM) |
| `prep.pii` | `prep.pii`(같음) |
| `prep.labels{relevance_tier, quality_bucket}` | 없앰 — 판 2 도 U·unjudged 뿐이라 `prep.labels_rule` postcheck 가 봄 |
| `prep.split_aware{registry_units, docs_in_registry, stats_used, dedup_used}` | `prep.registry_units` · `prep.reserved_docs` · `prep.registry_has_source`(통계·중복 대표에 보존 문서를 안 씀은 `cross` 의 `prep.cluster_rule`) |
| `prep.chars{in, out}` | `prep.body_chars{in, out}` |
| `prep.ledger` | `prep.ledger`(같은 이름 — 공통 규약) |
| `prep.sample`·`prep.extrapolated_full`·`prep.wall_seconds`·`prep.peak_rss_mb`·`prep.test_knobs` | 같음 |

### 17.16 세 충돌의 해소안(감사가 볼 것 — 꼴 §8 의 협업 트리거 ①②③)

원칙: 뒷단계가 앞단계를 낡게 만들지 않는다(설계 §2.3 ⑩). 상류를 바꾸는 안은 그 도구의 새 판 + 호환 규칙으로, 기존 산출은 그대로.

**(a) 판 1 의 출처 규칙(정적 human)·보존 범위 검사 ↔ 39원천 수용**

- 어긋남: 판 1 은 `provenance_class = "human"`(정적)과 precheck `inputs.provenance_human` 으로 사람 출처만 받고, `inputs.registry_covers_source` 로 「registry.json.sources 에 이 원천이 있고 registry 부모에 이 text 가 있음」을 요구 — 배선 판의 원천 셋 밖은 모두 거부(꼴 §4.2 의 B·C).
- 해소: ① 산출 `provenance_rule = "record_origin"` — spine 의 닫힌 목록에 이미 있는 값이라 spine 변경 없음(ingest 가 같은 값을 씀). 정제는 출처를 바꾸지 않고 넘기며, 거르는 일은 혼합. precheck 는 `inputs.provenance_passthrough`(입력 등급이 닫힌 목록 안)로 바꿈. ② 보존 검사는 `inputs.registry_study` + `inputs.registry_lineage` 로 바꿈 — 원천이 목록에 없으면 보존 0 으로 통과(꼴 D1 추천·D2-0323 ⑮ 의 수용 방향), 있으면 그 목록이 이 입력(또는 같은 raw 부모의 qa)으로 만들어졌는지만 봄.
- 상류 영향: 없음(pbench·ingest 그대로). 판 1 산출은 그 판의 규칙으로 만들어진 그대로 유효.

**(b) 위생 게이트의 태그 판정 ↔ ingest 의 넓은 셈 함수**

- 어긋남: v1 결함 문서 R-C1 은 「ingest §4.1 ② 규칙과 같은 함수」를 요구하는데, ingest 의 `dialect_foreign_syntax.html_tag` 셈(`tools/ingest/src/pmodel_ingest/adapters/common.py` 의 영문자 꺾쇠 정규식 — ㉠ 읽음)은 KCI `<Abstract>`·121 `<NAME>` 까지 세는 넓은 꼴이라 게이트로 쓰면 KCI 문서 20%·121 79% 가 거짓으로 걸림(꼴 F4).
- 해소: **함수를 공유하지 않습니다.** 정제는 자기 판정 함수(`find_html_tags` — 알려진 요소 이름 + 속성 꼴, 가림 표지 대문자 정확 일치 제외, 규칙 판 `tag-2`)를 도구 안에 두고, ingest 의 셈은 그대로 둡니다. 까닭: ingest 함수를 좁히거나 정제가 그 모듈을 가져다 쓰면 ingest 소스 지문이 바뀌어 **ingest 의 모든 run 이 캐시를 빗나가고 「낡음: 코드 판 변경」**이 됩니다(소스 지문은 실행 키 성분 — `pmodel_core/recipe.py` run_key ㉠). 그 셈은 거부가 아니라 「셈만」(ingest.md §4.1 ②)이라 넓어도 해가 없고, 학습 글의 판정자는 정제 게이트 하나입니다.
- 「같은 답」은 시험으로 묶음: 정제 시험이 golden 묶음에서 「정제가 태그라 판정한 것 ⊆ ingest 셈 정규식이 잡는 것」을 확인(PR-17) — ingest 코드는 시험에서 읽기만. ingest 가 나중에 좁은 판정을 들이려면 그것은 ingest 자신의 판 올림(그때 호환 규칙을 그 계약이 정함).
- R-C1 문구 「같은 함수」는 「같은 판정 기준(요소 목록 표 `clean_tables/html_elements.txt`)을 정제가 정본으로 갖고, ingest 는 넓은 셈을 유지」로 읽습니다 — 장부 문안(§17.25 ③).

**(c) 표 숫자 재현율의 계산 자리 ↔ 「정제는 부모 산출만 읽는다」**

- 어긋남: 재현율은 원 PDF 글자층을 다시 읽어야 잴 수 있는데, 정제가 PDF 를 읽으면 원천 의존이 생기고(D2-0287 ② (7)) pdfium 의존·글자층 정규화를 pdf2md 와 두 벌로 갖게 됨. 꼴 C3 추천(pdf2md 쪽 표시 + 승인 판 다시 변환)은 GPU 재변환과 `md_docs` 꼴 변경을 부름.
- 해소: **pdf2md 에 새 명령 `digits` 를 더하고, 변환(`convert`) 산출은 건드리지 않습니다.** `digits` 는 승인된 `md_docs` 산출 하나와 그 raw 부모(같은 PDF)를 받아 쪽마다 숫자 재현율만 담은 작은 산출 `page_digits`(새 타입)를 냅니다 — CPU(pdfium 글자층)·엔진 없음. 「이웃 쪽과 같은 글자층은 합쳐서」(D2-0323 ⑫)도 글자층을 쥔 이 명령이 함(이식 함수 `digit_recall_pages`). 정제는 `digits` 를 control 입력으로 받아 기준값만 적용(판정은 정제 — 변환은 「판정은 하지 않음」 원칙 유지).
- 상류 영향: pdf2md 계약 판 3(명령 추가). `convert` 의 출력 규칙이 그대로라 `[compat] compatible_from = 2` 를 유지하면 기존 변환 산출(경찰 3종·KCI·매뉴얼·교재 등)은 「끝남(호환)」으로 남고 다시 변환하지 않습니다(spine 호환 규칙 — `runner._compat_why` 는 판·소스 지문 밖 성분이 같으면 호환 ㉠ 읽음). 레시피에는 새 단계 `convert_digits`(도구 pdf2md 명령 `digits`)가 생기고 다른 단계를 낡게 하지 않음. 문안은 §17.21 — pdf2md 계약 담당에게.
- **채택안과 다른 점**(감사 CL15 — 장부 문안): 꼴 C3 의 채택 추천은 「pdf2md 쪽 플래그 + 승인 판 다시 변환」이었고, 이 계약은 「변환 산출은 그대로 두고 새 명령 `digits`」로 바꿨습니다. 까닭은 사람 원칙 「뒷단계가 앞단계를 낡게 만들지 않는다」(설계 §2.3 ⑩) — 다시 변환하면 승인된 변환 산출 전부가 새 판이 되고 GPU 재변환이 듦. 판정 위치(정제)와 기준값(D2-0323 ⑫)은 같음.
- **호환 표시가 정직하려면**(감사 CL16): pdf2md 계약 판 3 은 **명령 `digits` 추가만** 담아야 `[compat] compatible_from = 2` 가 참입니다. 쪽 크기 불일치 고침(D2-0302 ① — `convert` 출력이 바뀜)을 같은 판에 묶으면 「출력 규칙이 같다」가 거짓이 되므로 그 고침은 따로 판 4(호환 표시 없음 — 해당 원천 다시 변환)로. 판 3 은 pdf2md 소스를 바꾸므로 소스 지문이 바뀌고, 이미 끝난 변환은 호환 규칙으로 「끝남(호환)」이 되지만 **아직 전체 실행 전인 변환 원천의 전체 실행 승인**(설정 `convert.pdf_full_run_approval_by_source` — 표본 id 에 묶임)이 새 소스로 다시 필요한지, 소스 지문 판별 시험(D2-0320)이 다시 깨지는지는 pdf2md 계약이 판 3 에서 확인(§17.26 영향 도구).

### 17.17 판 1 산출(`law-clean`·`precedent-clean`·`admrul-clean`)과의 관계

- **판 1 산출은 그대로**: 불변·승인 상태 그대로이고, 세로 한 줄 하류(`derive_bench`·`derive_train`·`tiny_mix`)는 지금처럼 `@approved` 로 그것을 읽습니다. 판 2 가 그것을 고치거나 철회하지 않습니다.
- **호환이 아니라 다시 실행**: 판 2 는 같은 입력에서 다른 바이트를 냅니다 — 위생(법령 문서 41% 에 줄 안 연속 공백 — 꼴 §1.4)·괘선 표 펴기·「다.」 뒤 공백·보존 목록 판 변경(배선 → 연구용). 그래서 `[compat]` 를 두지 않습니다(두면 「출력 규칙이 같다」는 거짓 보증 — 바뀐 산출을 옛 것으로 보이게 함).
- **실행 키**: 구현 커밋에서 `contract_version = 2`·소스·파라미터·consumes(registry 판)가 바뀌어 세 run 의 run_key 가 바뀝니다. ㉠ 2026-11-02 시험: tool.toml `contract_version` 만 2 로 바꿨을 때 세 run 의 run_key 가 모두 달라짐(`pmodel_core.recipe.plan_stage` 로 셈 — 되돌림). 지금도 세 run 은 이미 「낡음: 코드 판 변경」이라 `pmodel status` 화면 글은 앞뒤가 같았음(㉠). 이번 회차는 키가 바뀌지 않는 `[[consumes]]` 셋만 반영(run_key·`pmodel status --json` 바이트 같음 ㉠).
- **판 2 로 다시 돌면**: 같은 run id·같은 산출 이름(`law-clean` 등)에 새 판(새 content_id)이 생깁니다. 사람이 새 판을 승인하기 전까지 세로 한 줄 하류는 옛 판을 그대로 읽고, 승인하면 그 하류가 자기 다음 실행에서 새 판을 받습니다(하류 자신의 변경 — 정제가 하류를 낡게 하지 않음). 세로 한 줄을 옛 판으로 고정하고 싶으면 하류 run 의 consumes 를 `@<id12>` 로 적는 것은 하류 단계의 결정 — 추천은 새 판을 받음(세로 한 줄은 배선 시험이라 새 정제 판을 따라가야 끝까지 이어짐 확인이 뜻이 있음; 하류 단계의 설계 범위라 사람 몫에서 뺌 — 감사 CL19, §17.25 ⑱).
- **회차 3 의 설정 변경**(D2-0325 반영 — `hygiene.mask_surrogate`·`tables.mask_tag_map`·`surrogate_*`·`symbol_extra_targets`·`eval_overlap.stem_jaccard_min`·`source_rules` 의 `mask_tags`·`form_field_tags`·`doc_license`, 판 1 키의 주석): 모두 판 2 키 아래 잎이거나 주석이라 어느 run 도 읽지 않음. ㉠ 2026-11-02 고치기 전·뒤 `uv run pmodel status` 앞 40줄과 `pmodel status --json` 의 sha256 이 같음(보고에 두 값). 판 1 키의 값은 하나도 바꾸지 않음(설정 나누기 시험 기준선 그대로 — `keep_law_footnotes` 를 지우면 그 시험의 「키가 사라짐」 검사가 깨짐).
- **회차 4 의 설정 변경**(D2-0327 반영 — `hygiene.mask_surrogate`(같은 값·전화·날짜·주소·금액·비밀번호·번호 꼴)·`tables` 주석·`eval_overlap.stem_jaccard_min`·`think_spans` 주석·`source_rules` 의 `aihub_121_corpus` 에서 `mask_tag_density` 빼기, 판 1 키 `mask_tag_density_max` 의 주석): 모두 판 2 키 아래 잎이거나 주석이라 어느 run 도 읽지 않음. ㉠ 2026-11-02 고치기 전·뒤 `uv run pmodel status` 앞 40줄과 `pmodel status --json` 의 sha256 이 같음(보고에 두 값). `mask_tag_density_max` 의 값 30 은 그대로(지우면 설정 나누기 시험의 「키가 사라짐」 검사가 깨짐 — 판 1 키 정리 커밋 몫, §17.26).
- **보존 목록**: 판 2 의 `clean` run 은 모두 `id-registry-study-v0@approved` 를 받음(pbench.md §17.1 의 「옛 판 처리 초안」 2 — 정제 단계 자신의 변경). 배선 판 `id-registry-v0` 은 판 1 산출의 부모로 남음.

### 17.18 types.toml 문안(구현 커밋 — 사본과 함께)

**2026-11-03 H20 정정(D2-0335 ①)**: 사본 예외는 유지합니다. 세 사본은 각 도구가 정제 판 2 산출을 받는 판 올림 회차에 맞춥니다(D2-0330 ①·D2-0332). pbench 사본과 선언 주석은 37374fe로 복구했고, H20-r1 A2에서 derive도 기준 판 3값으로 복구해 pbench와 공유 사본을 맞췄습니다. 보관한 13값·엄격 표 검사는 H20 D에서 함께 재투입하며 mix의 13값은 임시 유지합니다. 앞선 「사본 미반영 예외 해소」 선언은 무효입니다. 괘선 표 엄격 일치 계약은 각 하류 문서의 H20 보충에 기록하되 pbench 적용은 D 회차입니다. 정제 전체 실행·승인을 허용하는 선언이 아닙니다.

이 회차는 types.toml 을 고치지 않습니다: `clean_text_jsonl.enums` 는 derive·pbench·mix·prep 의 `typechecks.py` 와 `pmodel_testing/static.py` 에 사본이 있어(㉠ `annex_form` grep) 지금 고치면 사본 대조 시험이 깨지고, 사본을 고치면 그 도구들의 소스 지문이 바뀌어 run 이 모두 낡음이 됩니다. 아래는 prep 판 2 구현 커밋(사본 동시 갱신 — D2-0230 의 「같은 구현 커밋」 규칙)에서 넣을 문안입니다.

**사본 예외(2026-11-02 조율자 결정)**: derive·pbench·mix 의 정제 제외 사유 사본은 각 도구가 정제 판 2 산출을 받는 회차에 맞춘다(D2-0230 ④ 의 예외, D2-0330). 그때까지 정제 판 2 산출을 그 셋에 배선하지 않는다. 이유: pbench 사본을 지금 바꾸면 소스 지문이 바뀌어 승인된 연구용 보존 목록이 호환 판정에 기댄다(D2-0292).

1. `[types.clean_text_jsonl.enums].exclude_reason` += `"conversion_error"`, `"conversion_timeout"`, `"encrypted"`, `"ocr_only"`, `"near_empty"`(md 입력의 파일 단위 사유를 같은 이름으로 옮김), `"excluded_from_train"`(config `train_exclude_docs`), `"conversion_loss"`(원천 규칙 `exclude_docs`), `"jamo_unrestored"`, `"regrouped"`, `"license_not_allowed"`(원천 규칙 `doc_license`). 주석: 「생산자 계약 판 2(prep.md §17.4) — 뜻은 생산자 계약」. 회차 3 문안의 `"mask_tag_dense"` 는 사람 결정 D2-0327 ⑤(밀도 상한 삭제)로 넣지 않음.
2. `clean_text_jsonl` 의 `record` 문자열은 **바꾸지 않음**(속성·labels 키가 같음 — 문서 단위 표시는 속성 사이드카로, 새 labels 키를 만들지 않음 — 시험 오라클이 record 문자열을 파싱하므로).
3. 새 타입 `page_digits_jsonl`(생산자 pdf2md `digits`): `files = ["documents/shard_{idx:06d}.jsonl.zst"]`, `record = "{id, md_content_id, pages[{page, group, layer_digits, out_digits, recall}]}"` — `id` = md 문서 id, `group` = 글자층이 같은 이웃 쪽 묶음 번호(같으면 한 값을 공유), `recall` = 묶음 단위 재현율 \| null(숫자가 생산자 문턱 미만), 판정 없음. checks: `layout.documents_shards`·`jsonl.parse_utf8`·`record.required_fields`·`record.id_unique`·`record.order_by_id`·`digits.pages_in_map`(쪽 ⊆ 그 md 문서 page_map 의 쪽). requires: `digits.md_matches`(소비자 prep — md_content_id = 소비자가 받은 md 입력).
4. 새 타입 `clean_marks`(생산자 prep `cross`): `files = ["marks.json", "marks/shard_{idx:06d}.jsonl.zst"]`, `record = "{id, unit, source, input, dup{kind, cluster, rep_id, jaccard, of_reserved} | null, eval{kind, spans[{field?, start, end}], eval_refs[]} | null, flags[], hygiene{<칸>: n} | null}"`, enums `unit = [doc, record]`·`dup_kind = [exact, near]`·`eval_kind = [item, item_answer, passage]`·`flags = [labeler_instruction, hygiene_fail, mask_tag]`·`hygiene_class = [char, symbol, jamo, markup, space]`. checks: `layout.marks_shards`·`jsonl.parse_utf8`·`entry.required_fields`·`entry.order_by_id`·`marks.header`(marks.json 키·inputs·counts = 줄 수)·`marks.hygiene_on_records`(`hygiene` 은 `unit = record` 에만, `hygiene_fail` ⇔ `hygiene` 이 비지 않음). requires: `marks.inputs_cover`(소비자 mix·derive — 자기가 받은 정제 산출·qa 가 `inputs` 에 있음). 소비자의 입력 역할 이름은 `marks`(mix·derive 계약 판 올림에서 `[[consumes]]` 로 선언 — 감사 CL11).
5. `id_registry` 는 바꾸지 않음(kind `record` 는 이미 있음 — 정제가 그것을 「알게」 되는 것은 prep 사본 `UNIT_REASONS`·kind 목록의 일).
6. `clean_qa_jsonl`(초안 타입)은 바꾸지 않음 — 이 판은 생산하지 않음(§17.7.1). 주석의 「품질 판단·제외는 prep(clean_qa_jsonl)」(types 머리 qa_jsonl 주석)은 「위생 표시는 prep `cross` 의 `clean_marks`, 나머지 품질 판정은 미정」으로 구현 커밋에서 고침.

### 17.19 tool.toml 문안(구현 커밋에서 — 이번에 반영한 것은 `[[consumes]]` 셋)

| 자리 | 판 2 |
|---|---|
| `[tool]` | `contract_version = 2` · `commands = ["clean", "cross"]` · `dev_commands = ["postcheck", "toolspec", "pairs", "adsample", "removed"]` · `cache_ignore = ["max_rss_mb", "full_run_approval"]`(자원·승인 값 — 실행 키 밖, §17.12) · `[run].approval_param = "full_run_approval"` · `[compat]` 없음(§17.17) |
| `[[consumes]]`(clean) | `text`(text_jsonl, required false — **반영함**) · `md`(md_docs, false — **반영함**) · `qa`(qa_jsonl, false, **`many = true`** — 레시피에는 한 줄짜리 목록; 같은 역할 이름을 두 명령이 쓰는데 spine 의 역할 표가 마지막 선언 하나만 읽어 명령마다 `many` 가 다르면 깨짐 — 2026-11-02 구현에서 확정) · `registry`(id_registry, true) · `digits`(page_digits_jsonl, false, carries_rights false — 새 타입이 생긴 뒤) — 모두 `commands = ["clean"]` |
| `[[consumes]]`(cross) | **`cleans`**(clean_text_jsonl, 여럿, carries_rights false — 표시만 내고 글을 옮기지 않음. 처음 문안의 `clean` 은 같은 도구의 산출 역할 `clean` 과 이름이 겹쳐 spine 이 parent 를 산출 쪽으로 풀어 선언을 거부 — 2026-11-02 확정) · `qa`(qa_jsonl, 여럿, false — 학습 쪽) · `registry`(id_registry, true) · `registry_eval`(id_registry, true, false, action evaluate) · `eval_qa`(qa_jsonl, 여럿, true, false, action evaluate — 평가 목록의 문항 글, 감사 CL13: 숨은 manifest 경로 읽기를 없앰) — `commands = ["cross"]`. 역할 이름 = 파라미터 이름(spine 이 역할 이름으로 넣음) |
| `[[produces]]` clean | `provenance_rule = "record_origin"`, parents = `text`·`md`·`qa`(있을 때 — `optional = true`, carries_rights true)·`registry`·`digits`(optional, false). postcheck = §17.14 |
| `[[produces]]` marks(cross) | type `clean_marks`, role `marks`, `provenance_class = "derived"`, parents = `cleans`·`qa`·`registry`·`registry_eval`·`eval_qa`(모두 carries_rights false) |
| `[precheck].items` | §17.14 두 목록의 합 |
| `[parameters]` | 생성물 — §17.12 의 파라미터 이름(`hygiene`·`tables`·`page_roles_mark`·`near_empty_page_chars`·`table_rules`·`source_rule`·`source_rules`·`near_empty_docs`·`train_exclude_docs`·`annex_train_keep`·`ad_marking`·`formula_delimiters`·`think_spans`·`near_dup`·`dedup_priority`·`eval_overlap`·`min_chars`·`ccl_train_allowed`·`shard_docs`·`max_rss_mb`·`full_run_approval` + 판 1 의 것) |
| `[measures].names` | §17.15 |
| `[errors]` | §17.14(사본 errors.py 동시) |

### 17.20 레시피 배선 문안(구현 커밋에서 — recipe.yaml 은 이번에 고치지 않음)

```yaml
  clean:
    tool: prep
    command: clean
    runs:
      - id: aihub_115                       # 같은 꼴 33 run — 원천마다 consumes 만 다름(§17.1.2)
        enabled_by: clean.open_groups.aihub # 원천 묶음 스위치(아래 「묶음별로 열고 닫기」)
        consumes:
          text: "art://ingest/aihub-115-text@approved"
          qa: "art://ingest/aihub-115-qa@approved"          # record 단위·commentary_from_qa
          registry: "art://pbench/id-registry-study-v0@approved"
        params_from_config:
          hygiene: clean.hygiene
          tables: clean.tables
          table_rules: clean.table_rules
          page_roles_mark: clean.page_roles_mark
          near_empty_page_chars: clean.near_empty_page_chars
          source_rule: clean.source_rules.aihub_115
          pii_mask: clean.pii_mask
          pii_keep: clean.pii_keep
          box_tables: clean.box_tables
          annex_train_keep: clean.annex_train_keep
          near_empty_docs: clean.near_empty_docs
          train_exclude_docs: clean.train_exclude_docs
          ad_marking: clean.ad_marking
          formula_delimiters: clean.formula_delimiters
          think_spans: clean.think_spans
          shard_docs: clean.shard_docs
          max_rss_mb: clean.max_rss_mb
          # ccl_train_allowed: replay.ccl_train_allowed   # doc_license 원천(121 말뭉치)의 run 에만 — 다른 run 에 두면 precheck params.license_param. 키 자리는 config/clean.yaml
        outputs:
          clean: aihub-115-clean
      - id: police_journal_md               # 변환 결과
        enabled_by: clean.open_groups.police_docs
        consumes:
          md: "art://pdf2md/police-journal-md@approved"
          digits: "art://pdf2md/police-journal-digits@approved"
          registry: "art://pbench/id-registry-study-v0@approved"
        params_from_config: { … 같은 줄 … , source_rule: clean.source_rules.police_journal }
        outputs:
          clean: police-journal-md-clean

  clean_cross:
    tool: prep
    command: cross
    runs:
      - id: all
        enabled_by: clean.open_groups.cross
        consumes:
          cleans: ["art://prep/law-clean@approved", "…33 개…"]
          qa: ["art://ingest/aihub-115-qa@approved", "…학습 쪽 qa…"]
          registry: "art://pbench/id-registry-study-v0@approved"
          registry_eval: "art://pbench/id-registry-eval-v0@approved"
          eval_qa: ["…평가 목록 registry.json.inputs 의 qa 산출물 그대로…"]   # precheck inputs.eval_qa_matches_list
        params_from_config:
          hygiene: clean.hygiene                          # 감사 CL30 — 학습 QA 위생의 같은 게이트(§17.7.1)
          tables: clean.tables                            # 감사 CL30 — 게이트 표·mask_tag_map(기록 표시 mask_tag)
          formula_delimiters: clean.formula_delimiters    # 감사 CL50 — 학습 QA 위생의 수식 구간 보호(source_rules 의 math 원천)
          near_dup: clean.near_dup
          dedup_priority: clean.dedup_priority
          eval_overlap: clean.eval_overlap
          min_chars: holdout.eval_overlap_min_chars       # 정본 한 곳(D2-0284 ①)
          source_rules: clean.source_rules
          ad_marking: clean.ad_marking
          shard_docs: clean.shard_docs                    # 감사 CL20 — 처음 문안에 빠짐
          max_rss_mb: clean.max_rss_mb
        outputs:
          marks: clean-marks
```

- 판 1 세 run 은 같은 id 로 consumes 의 registry 를 연구용으로, params 를 위 꼴로 바꿈(그 run 의 새 판 — §17.17).
- 학습 금지·문서 0건 원천은 run 을 두지 않음(§17.1.1).
- **묶음별로 열고 닫기**(2026-11-02 확정 — 처음 문안 「원천 묶음별로 차례로 풂」을 레시피 주석 풀기가 아니라 설정 스위치로): spine 은 단계를 계획할 때 run 마다 입력 참조를 풀다가 **처음 못 푼 곳에서 단계 전체를 멈춥니다**(승인 안 된 입력 하나 = 단계 「막힘」, 다른 run 의 줄까지 가림 — `recipe.plan_stage`). `enabled_by` 는 입력을 풀기 **전에** 보므로, 정제 33 run·가로지름 run 의 `enabled_by` 를 원천 묶음 스위치 `clean.open_groups.<묶음>` 에 잇습니다. 꺼진 묶음 run 은 「건너뜀」(입력을 풀지 않음), 켜진 묶음만 계획됩니다.
  - 묶음(닫힌 목록 — 원천 성격과 승인 시점이 같은 것끼리): `law`(law·precedent·admrul·admrul_hwp_md) · `police_docs`(kci_md·police_*_md 다섯 — 변환 산출 + 쪽 숫자 `digits` 가 모두 승인된 뒤) · `aihub`(aihub_* 열아홉) · `public_web`(hf_* 넷) · `cross`(가로지름 — 정제 산출 33개·학습 qa·평가 목록이 모두 승인된 뒤). 새 정제 run 은 이 다섯 가운데 하나에 넣음.
  - 열기 = 그 묶음의 모든 입력이 승인된 뒤 이 기계의 `config.local.yaml` 에 `true`(사람 승인 순서 — 경찰 분야 먼저, D2-0287 ① 의 표본 순서). 저장소 값은 「지금 입력이 모두 승인된 묶음」(2026-11-02: `law` 만)으로 두고 그 밖은 `false`.
  - 실행 열쇠: `enabled_by` 는 파라미터가 아니라 run 을 켜고 끄기만 함 — 값·스위치 이름을 바꿔도 run_key 가 바뀌지 않음(㉠ 2026-11-02 계획 앞뒤 대조: 계획되는 run 의 run_key·base_key·params 모두 같음).
  - 원천 켜기와의 관계: 이 스위치가 원천 켜기(`sources.use.<원천>` — ingest 의 스위치)를 대신합니다. 원천을 끄면 그 원천의 ingest 산출이 승인되지 않아 정제 run 이 막히므로 그 묶음도 끕니다(한 run 에 두 스위치를 「그리고」로 거는 문법은 spine 에 없음 — spine 요구로 남김, §17.26).
  - `--run <원천>`(직접 지정)도 꺼진 묶음 run 을 넘지 않습니다(spine.md R6 「직접 지정 실행도 이 값을 넘지 않음」, D2-0335 ①·D2-0336). 한 원천만 미리 보려면 그 묶음을 켜고 표본으로.

### 17.21 상류 제안 — pdf2md 명령 `digits`(pdf2md 계약 판 3 문안, §17.16 (c))

| | 문안 |
|---|---|
| 명령 | `digits` — 입력 역할 **`md_in`**(md_docs, 승인 판 — 처음 문안의 `md` 는 같은 도구 `convert` 의 산출 역할 `md` 와 겹쳐 spine 의 parent 검사가 산출 쪽을 가리켜 거부, 2026-11-02 확정) + `raw`(raw_files — 그 md 의 raw 부모, 레시피 consumes 에 적음; precheck 가 `raw` 의 content_id = md manifest parents 의 raw 인지 봄 — 감사 CL13: 처음 문안의 「parents 로 찾음」은 consumes 없는 숨은 입력이었음). 엔진 없음, CPU |
| 하는 일 | md 문서마다 page_map 의 쪽을 pdfium 으로 다시 열어 글자층(**변환과 같은 정의 — 보이는 글자·쪽 상자 안**, pdf2md.md §14.4 「글자층 정의」 — 2026-11-02 확정) 숫자 다중집합과 그 쪽 본문(md 쪽 범위 + 그 쪽 표 칸 — 렌더 되돌림 §3.5.1 뒤) 숫자 다중집합을 견줌. **이웃 쪽과 글자층이 글자까지 같으면 한 묶음**(`group`)으로 합쳐 한 번 잼(이식 함수 `digit_recall_pages` — `work/research/2026-11-01_cleaning/rules_candidates.py`, 국가보안법 조문별해설 거짓 양성 175쪽 → 0 ㉡ 꼴 §3.4 5.). 숫자가 생산자 문턱(파라미터 `min_digits` = 설정 `convert.pdf_digits.min_digits`) 미만인 쪽은 `recall = null` |
| 글자층 정의(2026-11-02 확정 — 조사와 다른 점) | 조사 회차(`rules_candidates.py`)는 pdfium 원문 글자층(`get_text_range`)을 썼고, 계약은 **변환이 출력의 원천으로 쓰는 층**(`PageLayer.visible_text` — 보이지 않는 글자·쪽 상자 밖 글자를 뺀 층)으로 정함. 까닭: 재현율은 「변환이 잃은 숫자」를 세는 값인데, 쪽 상자 밖 글자(두 쪽 펼침 PDF 의 이웃 쪽 글)·보이지 않는 글자는 변환이 일부러 걷어 낸 것이라 분모에 들면 거짓 양성이 됨. 구현 대조(㉠ 2026-11-02 tool-builder, 승인 md + 원 PDF 읽기 전용 — 수치 정본 pdf2md.md §14.4): 예규 죄명표 양성 7쪽 같음, 국가보안법 조문별해설 거짓 양성이 묶음 없이도 0. 이웃 쪽 묶음 규칙은 그대로 둠(같은 쪽이 실제로 겹친 PDF 의 안전장치) |
| 산출 | `page_digits_jsonl`(§17.18 3) — 판정 없음(변환 원칙 「판정은 하지 않음」 C3) |
| 호환 | `convert` 출력 규칙 불변 → `[compat] compatible_from = 2` 유지 → 기존 변환 산출은 「끝남(호환)」, 다시 변환하지 않음. **판 3 에는 이 명령만** — 쪽 크기 불일치 고침(D2-0302 ①)은 출력이 바뀌므로 다른 판(§17.16 (c), 감사 CL16) |
| 레시피 | 새 단계 `convert_digits`(run = `table_digit_check` 원천의 md 산출마다), 산출 이름 `<원천 키>-digits` |
| 시험 | 예규 죄명표 7쪽이 모두 정제 기준 미만으로 나오는 값(양성)·백서 ≥0.99 쪽 음성·글자층 같은 이웃 쪽 거짓 양성 0 — 꼴 §4 1④ 문안 그대로(PR 는 pdf2md 계약이 번호를 붙임) |

### 17.22 수용 시험 기준(PR-14~ — 시험 담당)

판 1 의 PR-01~PR-13 은 판 2 에서 바뀐 곳만 고침: PR-01b(여러 줄 칸 → 이제 구분 기호로 GFM, `kept.multiline_cell` 대신 `tables_by_outcome_tables.box_gfm`) · PR-04(같음) · PR-05(registry 없음 → 같음, 배선 판 → `input_invalid`) · PR-11(판 2 의 골든 content_id 를 새로 뜸 — 판 1 골든과 다름이 정상) · PR-13(같음).

| # | 시험 | 음성 대조 |
|---|---|---|
| PR-14 | NFC + 대응표: 「①」「ㄱ」「㉠」「⑴」「⒜」「²」 는 그대로(D2-0325 ① — 감사 CL6 은 이 결정으로 풀림), 전각 ASCII·`｢｣`·가운뎃점 변이 넷은 대응표대로 | NFKC 를 쓴 대역 → 「①」이 「1」이 되어 실패 |
| PR-15 | 특수기호(감사 CL2): 남김 범주 글자(①·㉠·⑴·⒜·「」·○·△·㎞·℃·°·²·₂·½·∑·₩)는 남고, ■●▶·※(추가 대상)·™·이모지는 지워지고 `symbols_removed_chars` 에 셈, ASCII `^`·`` ` ``(범주 Sk)는 그대로, `Å`·`‰` 는 대상 밖이라 그대로, 코드 울타리·수식 구간 안은 그대로 | 남김 목록을 비운 대역 → ○△ 가 지워져 실패 · ASCII 를 대상에 넣은 대역 → `` `x` `` 가 깨져 실패 · 추가 대상을 뺀 대역 → ※ 가 남아 게이트 실패 |
| PR-16 | 자모: `restore_jamo` 원천 fixture 의 줄머리 `ᄋ`·`ᆞ` → `ㅇ`·`ㆍ`, 옛 한글 음절 블록은 그대로, 되돌릴 수 없는 결합 자모가 남은 문서는 `jamo_unrestored`. 선언 없는 원천은 손대지 않음. `jamo_restore.tsv` = 그 실행 `unicodedata` 로 다시 만든 94쌍 | 선언 없는 원천에 되돌림을 건 대역 → 옛 한글이 바뀌어 실패 |
| PR-17 | 태그: `<Abstract>`·`<Table 1>`·`<K팝스타 3>`·`<개정 2020.1.1>` 은 남고, `<NAME>` 은 태그로 지워지지 않고 6a 가 바꿈, `form_field_tags` 원천의 `<date>`·`<address>` 는 그대로(다른 원천의 속성 없는 `<address>` 는 요소라 지워짐), `<p>`·`<div class="x">`·`<li>` 는 지워짐(글은 남음, `<li>` → `- `). golden 묶음에서 정제 판정 ⊆ ingest 셈 정규식(읽기만) | 영문자 꺾쇠 전부를 태그로 본 대역 → `<Abstract>` 가 지워져 실패 · 양식 칸 선언을 무시한 대역 → `<address>` 가 사라져 실패 |
| PR-18 | 엔터티: `&amp;lt;b&amp;gt;` 는 두 번 풀린 뒤 태그로 다시 판정돼 지워짐, `&lt;!--` 는 `<\!--`, 코드 울타리 안 엔터티는 그대로 | 한 번만 푸는 대역 → `&lt;` 가 남아 게이트 실패 |
| PR-19 | 제어·안 보이는 글자: NUL 은 공백(「그림 1 대상」), 소프트 하이픈·U+200B·U+FEFF 지움, U+FFFD 지움·셈 | NUL 을 지우는 대역 → 「그림1대상」이 되어 실패 |
| PR-20 | PUA: `kci_quote` 계통 U+F0854·U+F0855 → 「」, `latin_ligature` U+E103 → fi, 표에 없는 코드는 지움·셈, `confirmed = false` 줄이 `to` 를 가지면 precheck `table_file_invalid` | 모르는 코드를 남긴 대역 → 게이트 실패 |
| PR-21 | 공백: 줄 안 2칸+ → 1칸, 줄머리 목록 들여쓰기·코드 울타리 안 공백 그대로, NBSP → 공백, 빈 줄 셋 → 하나 | 목록 들여쓰기까지 줄인 대역 → 방언 공백 규칙·기대 실패 |
| PR-22 | 「다.」: 「규정하고 있다.이 규정」 → 「…있다. 이 규정」, 줄머리 「다. 법무부」·「가.나.다.」 목록은 그대로 | 모든 「다.」 뒤에 넣는 대역 → 목록 번호가 깨져 실패 |
| PR-23 | 게이트·고정점: 위생 뒤 출력에 다시 돌리면 같음, 게이트 셈 0 이 아니면 manifest 없음 | 게이트를 끈 대역 → U+FFFD 를 남긴 산출이 postcheck 에서 잡힘 |
| PR-24 | 쪽 정보: md fixture 의 쪽 표식·그림 표식·`page_parts` 머리말과 같은 줄·**쪽 경계의** 쪽 번호 줄(숫자만·`- N -`·`N / M`)이 모두 사라지고, 쪽 안쪽의 숫자 줄(「3」 문제 번호)은 남고(감사 CL17), 각주·`unplaced` 글은 어디에도 없고 `page_parts_unused_chars` 에 셈, `continues_prev` 블록은 앞 블록과 공백 1칸으로 이어지고 한글끼리 이음은 `hangul_hangul` 에 셈(감사 CL14), `page_spans` 쪽 역할(blank > toc > references(블록 수 절반) > cover(`book` 원천만) — 감사 CL5) 기대값 | 머리말 줄을 남긴 대역 → 게이트 쪽 정보 칸 실패 · 각주를 덧붙인 대역 → 기대 실패 · 참고문헌을 글자 수로 재는 대역 → 짧은 참고문헌 블록 다수 쪽의 역할이 틀려 실패 |
| PR-25 | 표: HTML 병합 칸 → 값 되풀이 GFM, 한 칸 표 → 문단, 두 겹 중첩 → 바깥 칸 글, 세 겹 → `table_excluded`, 서식표(칸 8개+·빈 칸 과반) → `form_table`, 칸 `\|`, 출력 HTML 표 태그 0 | `&#124;` 로 쓴 대역 → 엔터티 게이트 실패 |
| PR-26 | 괘선 표: 조건 안 맞는 표 → 괘선 글자 지우고 칸 글 줄로, 여러 줄 칸 → 구분 기호로 GFM | 판 1 처럼 코드 블록으로 남긴 대역 → `box_flattened` 기대 실패 |
| PR-27 | 표 숫자: `digits` fixture 에서 기준 미만 표 쪽의 표만 `table_digit_low`, 쪽 본문은 표시 없음, 표 없는 쪽 기준 미만은 `page_digit_low`, null 은 셈만, digits 의 md content_id 가 다르면 precheck `input_invalid` | 쪽 전체를 제외한 대역 → 기대 실패 |
| PR-28 | 꼴 규칙: `regroup` 이 끊김 없는 문단 묶음만 발췌 문서로(id `…#grp`, 원 문단 `regrouped`), 다른 저자 정보의 이웃은 잇지 않음 · `header_lines` 가 되풀이 사건 머리만 지우고 첫 표제는 남김 · `page_number_lines` 를 선언 안 한 원천의 「Question 3.」·숫자 줄은 그대로 · `exclude_docs` 의 없는 id → precheck `source_rule_invalid` · `page_overlap_list` 의 쪽 표시 수 = 목록 합 | 저자 정보를 무시하고 이은 대역 → 다른 책 오결합으로 실패 |
| PR-29 | 해설 문서: qa fixture 의 해설 칸 → `cmt:` 문서(지우지 않은 원 기록 id 를 `qa_ref` 로), 문장 중간 줄바꿈 이음·번호 줄 유지, 의존 문구 문서 `context_dependent`, 보존 record 단위 기록의 해설은 `reserved_doc` | 보존 기록의 해설을 표시 없이 낸 대역 → `prep.reserved_rule` 실패 |
| PR-30 | 입력 수용: 학습 금지(train deny) 입력 → `rights_action_denied` · 출처 `llm_assisted`·`unknown` 입력 → 통과하고 manifest 출처 = 입력과 같음·문서 metadata 그대로 · registry 에 없는 원천 → 보존 0 통과(`registry_has_source = false`) · 배선 판 registry → `input_invalid` · record 단위가 있는데 qa 없음 → `input_missing` · text·md 둘 다 → `input_combo_invalid` | human 이 아닌 입력을 거부하는 판 1 대역 → 통과 기대 실패 |
| PR-31 | 보존 record 단위: registry fixture 의 `record:qa:…` 가 가리키는 지문 문서에 `reserved_item`, doc 단위 정책 exclude_doc 문서에 `reserved_doc` | record kind 를 모르는 판 1 대역 → precheck 에서 거부되어 잡힘 |
| PR-32 | 스트리밍 순서: 만든 문서(발췌·해설)가 id 순 자리에 들어가고 샤드 경계가 `num_workers` 와 무관, 같은 입력 두 번 → 같은 content_id | 끝에 몰아 쓴 대역 → `record.order_by_id` 실패 |
| PR-33 | 메모리: 문서 수가 10배 다른 fixture 둘의 `prep.memory_mb.peak` 차이가 고정 몫 안(입력 크기에 비례하지 않음) | 입력을 목록으로 다 드는 판 1 대역 → peak 가 비례해 잡힘 |
| PR-34 | 수식: `math` 원천의 `\(x\)`·`\[y\]` → `$x$`·`$$y$$`, 구간 안 바이트 불변, `\x08egin{align}` → `\begin{align}`; `math` 없는 원천의 `$5 and $10` 은 그대로 | 맨 `$` 를 수식으로 본 대역 → `$5 and $10` 사이가 수식 구간으로 보호되어 그 안의 공백·기호 정리가 빠지고 기대 실패 |
| PR-35 | 생각 구간: 표지 지움·`think` 구간 = 표지 사이, 닫힘 없음은 문서 끝까지·`unclosed` 셈 | 표지를 남긴 대역 → 기대 실패 |
| PR-36 | 광고성: `ad` 원천 fixture 의 적중 4·5·10 문서가 각각 표시 없음·`ad`·`ad_strong`, `ad` 없는 원천은 셈 안 함, measure 에 `status = provisional` | 문턱을 코드에 박은 대역 → 설정을 바꿔도 결과가 같아 잡힘 |
| PR-37 | cross 정확·근접 중복: 서식만 다른 판결 쌍(정확 Jaccard ≥ 문턱) → 묶음, 대표 = 정본(판례) — AI Hub 판결은 `dup.rep_id = prec:…`, 문턱 바로 밑 쌍 → 묶이지 않음(후보였어도 검증에서 빠짐), 보존 문서가 든 묶음 → 학습 쪽 `of_reserved`·보존 문서는 대표 아님 | 검증 없이 LSH 후보를 묶은 대역 → 문턱 밑 쌍이 묶여 실패 |
| PR-38 | cross 평가 겹침(가짜 문항만 — 감사 CL1·CL24): 질문 줄기가 정규화(`norm_win` — §17.7) 글에서 하한 길이로 일치 → `item`, 하한보다 한 글자 짧으면 표시 없음 · **문장부호만 다른 줄기**(낫표·따옴표·가운뎃점·쉼표만 달라 원래 글 그대로는 일치가 하한 미만으로 끊기고, 정규화 뒤에는 하한 길이로 일치) → `item`(감사 CL24) · 대소문자만 다른 영문 줄기 → `item` · **줄기에 정본 원천의 판시 인용이 그대로 있어도 → `item`**(인용 예외는 지문·정답 갈래만) · 줄기를 조사만 바꾼 기록: 긴 줄기(한쪽 하한 이상 일치)는 `item`, 짧은 줄기는 `stem_jaccard_min`(설정 값) 이상일 때 `item`, 그 값을 null 로 둔 실행에서는 분포에만 · 같은 기록에 정답도 → `item_answer` · 지문만 → `passage`(학습 좌표 = 원래 글 좌표 — 정규화 색인으로 되돌림) · 지문의 정본 원천 판시 인용 구간 → 표시 없이 `citation`(길이 갈래 `citation_under_80`·`citation_80_plus`) · 학습 문서 11개에 나오는 지문 구간 → `citation`, 10개 → `passage` · 질문 틀만 같은 기록(일치가 하한보다 짧은 틀 — 감사 CL56) → 표시 없음 | 원천 인용을 먼저 보는 대역(처음 문안) → 판시 인용이 든 줄기가 `citation` 으로 빠져 실패 · 길이만 보는 대역 → 지문 판시 인용이 `passage` 로 잡혀 실패 · **NFC·공백만 지우는 대역(회차 3 문안) → 문장부호만 다른 줄기가 끊겨 표시 없음이 되어 실패** · 정규화 좌표를 그대로 적는 대역 → 학습 좌표가 원래 글과 어긋나 실패 |
| PR-39 | **기출 글 0**: 가짜 평가 문항 글의 20자 창이 cross 산출 디렉터리 모든 파일(logs·status 포함, debug 로그 켠 실행)에 0 — `prep.no_eval_text` | 적중 글을 로그에 찍는 대역 → 실패 메시지에 글 없이 파일 이름만 나오며 잡힘 |
| PR-40 | 라벨러 지시: `labeler_instructions` 원천 qa 기록 → 표시 겹 `flags: [labeler_instruction]`, 선언 없는 원천(형사·행정)은 표시 없음 | 모든 원천에 건 대역 → 형사 기록이 표시되어 실패 |
| PR-41 | 대응표 지문: `clean.tables.*.sha256` 이 파일과 다름·null·파일 없음·형식 틀림(`confirmed = false` 줄에 `to`, `symbol_keep` 에 대상 밖 범위, `mask_tag_map` 의 (kind, form) 에 방식 값 없음, `surrogate_names` 에 `weight` 열이 없거나 0 — 감사 CL25) → 모두 `table_file_invalid`(쓰기 전, cross 도 같음 — 감사 CL30), 문구에 까닭과 고칠 키 경로 | 해시 대조를 끈 대역 → 고친 표로 옛 실행 키가 재사용되어 잡힘 |
| PR-42 | **가상 값 결정성**: 같은 입력·같은 설정으로 두 번 → 출력 바이트 같음(content_id 같음), 샤드 크기·작업자 수를 바꿔도 문서 줄 바이트 같음, 고정 벡터(원천 `synth`·문서 id `d1`·seed 0 → 이름·전화·날짜 기대값)가 그대로 · 설정 `seed` 를 바꾸면 값이 바뀜 | 처리 순서에 따라 씨앗이 흐르는 대역(`random` 하나를 문서 사이에 이어 씀) → 작업자 수를 바꾼 실행에서 값이 달라져 잡힘 |
| PR-43 | **같은 값 규칙과 우선순위**(감사 CL27 — 사람 결정 D2-0327 ②): 기본 `title_key` → 「<NAME> 고객님」 둘은 같은 이름, 「상담사 <NAME>」 은 다른 이름, 호칭 없는 둘은 서로 다름(같은 문서를 다시 돌려도 같은 결과) · `kind_per_doc` → 한 문서의 `<NAME>` 셋이 한 이름 · `per_occurrence` → 셋이 서로 다름 · 날짜: 어느 `same_value` 에서든 한 문서의 `<DATE>` 셋이 기준일에서 등장 순서대로 앞 날짜보다 이르지 않음 — 글(「M월 D일」 — 연도가 없음)이 아니라 도구 안의 날짜 값으로 잼(감사 CL57; 시험은 날짜 값을 시험 훅이나 고정 벡터로 받음)(같은 값 열쇠를 쓰지 않음 — 「<DATE> 위원회」 처럼 호칭 낱말이 붙어도 같음) · 번호: 한 문서의 `<MOBILE_NUMBER>` 둘 → 같은 번호, 같은 문서의 `<PHONE_NUMBER>` → 다른 번호 · 조사 충돌: 같은 열쇠의 두 등장이 받침 있음·없음을 함께 요구하면 첫 등장 조건으로 고르고 `josa_mismatch` 1, 두 등장의 조건이 같으면 둘 다 맞는 한 이름 · 다른 문서의 같은 표지는 문서 씨앗이 달라 (거의) 다름 | 문서 씨앗 없이 원천 씨앗만 쓰는 대역 → 모든 문서가 같은 이름이 되어 실패 · 날짜에 같은 값 열쇠를 쓰는 대역(회차 3 문안의 「종류마다 한 값」) → 세 날짜가 같아 실패 · 조사마다 다시 고르는 대역 → 같은 호칭의 이름이 갈려 실패 |
| PR-44 | **꼴·자리 수**(사람 결정 D2-0327 ④ — 기대값은 설정 `patterns` 에서 읽음, 시험에 꼴을 다시 적지 않음): `<MOBILE_NUMBER>`(PHONE/mobile) → `010-` + 0·1 로 시작하지 않는 넷 + 넷 · `<FAX_NUMBER>`(landline) → `area_codes` 의 지역 번호 + 셋 또는 넷 + 넷 · `<CARD_NUMBER>`(card) → 넷씩 네 묶음 · `<BANK_ACCOUNT>`(account) → 설정 꼴 목록 가운데 하나와 자리 수·붙임표 위치가 같음 · `<RESREG_NUMBER>`(resreg) → 여섯 자리 생년월일(달력에 있는 날) + `-` + 일곱 자리, 성별 숫자가 생년의 세기와 맞음 · `<PASSWORD>` → 설정 꼴의 자리 수, 표지 앞 규칙 창 안에 「세 자리」 가 있으면 셋 · `<CHARGE>` → `{won}원` 꼴은 `n_range` 안 `n_step` 의 정수배에 쉼표(「12,300원」), `{man}만 원` 꼴은 만 원의 정수배(「7만 원」 — `n_step` 과 무관), `n_range` 에 만 원 배수가 없게 둔 설정에서는 `{won}` 꼴만 나옴(단위 포함 — 대체 조사 §0 ④) · `<DATE>` → `{month}월 {day}일`(0 채우지 않음), 기준일이 `range` 안, 간격이 `step_days` 안 · `<BIRTH_NUMBER>`(DATE/birth) → `{birth}` 여섯 자리 · `<EMAIL_ADDRESS>`(ADDRESS/email) → `{a5}` 의 영문 소문자 다섯 + `@example.com` · 법원식 시험 원천의 생년월일 → 「○○년생」 · 꼴 문자열에 `{m}`·`{yy}`·`{n:,}` 처럼 목록 밖 표시를 쓴 설정, `{won}` 을 전화 꼴에 쓴 설정 → precheck `param_invalid`(감사 CL43) · `<UNK>` 는 사라지고 공백 하나 · 모르는 자리 표시(`{q3}`)를 쓴 설정 → precheck `param_invalid` | 자리 수를 원천 글 길이로 정하는 대역 → 기대 실패 · 주민등록번호 표지를 지우는 대역(회차 3 문안) → 꼴 기대 실패 |
| PR-45 | **법원식**: `mask_style: court` 를 단 시험 원천에서 `<NAME>` → 「성○○」(성은 목록에서, 문서 안 같은 규칙), `<PHONE>`·`<ADDRESS>` → 「(전화번호 생략)」·「(주소 생략)」, `<DATE>`·`<CHARGE>` → 일반 규칙의 가상 값, 속성은 `court_masked`(날짜·금액 자리는 `surrogate`) · ○ 가 기호 규칙에서 남음 | 법원식 원천에 가상 이름을 넣는 대역 → 「김민준」 꼴이 나와 실패 |
| PR-46 | **대문자 정확 일치만**: `<NAME>` 은 바뀌고 `<name>`·`<Name>`·`<NAME >`·`<NAMES>`(대응표에 없음, `mask_tags` 없는 원천)는 그대로 · `&lt;NAME&gt;`·`＜NAME＞` 는 위생 3·6 뒤 정확 일치가 되어 바뀜 · `mask_tags` 원천의 대응표에 없는 `<FOO_NUMBER>` → 게이트 칸 `mask` 실패, 문구에 `FOO_NUMBER` 와 수, `mask_tag_map.tsv` 고칠 자리 · `mask_tags` 없는 원천의 `<ABSTRACT>` 는 그대로·`uppercase_angle_items` 에 셈 · 수식 구간(`math` 시험 원천의 `$…$`) 안 `<NAME>` 은 바뀌지 않고 게이트도 통과, `surrogate_places.skipped_protected` 1(감사 CL41) | 대소문자를 무시한 대역 → `<name>` 이 바뀌어 실패 · 모르는 표지를 그대로 두는 대역 → 게이트가 멈추지 않아 실패 · 게이트가 수식 구간을 보호하지 않는 대역 → 수식 안 표지로 게이트가 멈춰 실패 |
| PR-47 | **소문자 양식 칸 그대로**: 행정규칙 서식 fixture(`form_field_tags` 원천)의 `<date>`·`<telephone>`·`<signature>`·`<address>` 가 바이트 그대로, 속성 `surrogate` 없음, 게이트 마크업 칸 0 | 대문자로 모으는 대역(처음 문안 — 감사 CL4) → `<date>` 가 `<DATE>` 로 모여 가상 날짜가 들어가 실패 |
| PR-48 | **글 맞춤·표시**: 「<NAME>이요」 → 받침 있는 이름, 「<NAME>요」 → 받침 없는 이름, 맞는 후보가 없게 만든 목록 → `josa_mismatch` 셈 · 「<NAME>(李舜臣)」 → 괄호까지 사라짐 · 법원식 「성○○」 뒤 조사는 그대로 · 바꾼 문서의 속성 구간 = 바꾼 자리, 바꾸지 않은 문서는 `{}` · 가림 표지가 아주 짙은 fixture 문서도 제외 표시 없이 대체됨(밀도 상한 삭제 — D2-0327 ⑤) · cross 비교 글: 같은 원문을 담은 두 원천 문서(가상 이름만 다름)가 정확 중복으로 묶임 | 짙은 문서를 `mask_tag_dense` 로 빼는 대역(회차 3 문안) → 제외 사유가 남아 실패 · 바꾼 글로 비교하는 대역 → 두 사본이 묶이지 않아 실패 |
| PR-49 | **학습 QA 위생**(§17.7.1 — D2-0325 ③): U+FFFD·`<div>`·■ 가 든 학습 qa 기록 → 표시 겹에 `hygiene_fail` 과 칸별 셈, 코드 울타리 안 탭·수식 구간은 걸리지 않음, `<NAME>` 이 든 기록 → `mask_tag`, qa 산출 바이트·기록 글은 그대로(정제가 qa 를 쓰지 않음) | qa 를 고쳐 쓰는 대역 → 답 구간 좌표가 어긋나 실패 · 문서용 게이트와 다른 함수를 쓴 대역 → golden 대조 실패 |
| PR-50 | **평가 목록 가르기**(감사 CL3): `purpose = study` 이고 `counts` 가 평가 사유만인 목록 → `clean` 이 `input_invalid`, `cross` 의 `registry_eval` 로는 통과 · 연구용 목록(평가 사유 없음) → `clean` 통과 · 두 사유가 섞인 목록 → 둘 다 `input_invalid` · `eval_qa` 가 목록의 qa 와 다름 → `input_invalid` | `purpose` 만 보는 대역(처음 문안) → 평가 목록이 `clean` 에 들어가 실패 |
| PR-51 | **문서 단위 권리**: `doc_license` 원천 fixture 에서 `CC BY-NC`·`CC BY NC SA`·필드 없음 → `license_not_allowed`, `CC BY`·`CC BY-SA` → 표시 없음, 전체 실행에서 허용 값 하나가 한 번도 안 나오면 `prep.license_values_seen` 실패 · 다른 run 에 `ccl_train_allowed` 를 주면 `param_invalid` | 하이픈을 정규화하는 대역 → `CC BY NC SA` 가 다르게 읽혀 기대 실패 |
| PR-52 | **보존 기록의 정책**(감사 CL20): record 단위 `exclude_doc`(follows_doc) 기록의 지문 문서 → `reserved_doc`, `exclude_item` 기록의 지문 문서 → `reserved_item` | 정책을 무시하고 모두 `reserved_item` 으로 둔 대역(처음 문안) → `prep.reserved_rule` 실패 |
| PR-53 | **명령 이름·오류 이름**: 이 계약의 오류 이름(§17.14 표)이 tool.toml `[errors]` 와 같은 집합이고 precheck 항목마다 오류 이름이 하나 · 원천 규칙 없음·`edition` 없음·모르는 규칙 이름이 모두 `source_rule_invalid` · `prep.ledger` 이름이 그대로라 `pmodel show` 화면에 장부 단위 「문서」가 나옴 | 장부 이름을 `prep.ledger_docs` 로 바꾼 대역 → 화면에 단위 줄이 없어 실패 |
| PR-54 | **검증 숫자 일부러 틀림·결정성**(사람 결정 D2-0327 ④ 의 조율자 기본값): 문서 id 1,000개로 만든 카드 번호가 모두 Luhn 검사에서 틀리고, 주민번호류가 모두 가중합 mod 11 검사에서 틀림 · 검증 숫자 자리 말고는 꼴 그대로(자리 수·붙임표 위치) · `prep.surrogate_places.check_digit_broken` = 그 자리 수 · 같은 문서 id·같은 설정으로 두 번 → 결과 바이트 같음 · 고정 벡터(원천 `synth`·문서 id `d1`·seed 0 → 카드·주민번호류 기대값) 그대로 · 계좌·전화는 검증 숫자를 계산하지 않음(꼴만) | 검증 숫자를 맞게 계산하는 대역 → 모두 검사를 통과해 실패 · 틀린 숫자를 `random` 으로 고르는 대역 → 두 번 실행의 바이트가 달라 실패 |
| PR-55 | **엔터티 그대로 둠**(§17.3 3 — 2026-11-02): `entity_keep` 에 `c` 를 둔 fixture 의 `&c;` → 바이트 그대로·`prep.entities_kept_items{c: 1}`·게이트 통과 · 표에 없는 `&zzz;` → 게이트 `markup` 멈춤(그대로) · `entity_keep` 에 HTML5 이름(`amp`)·숫자 엔터티·중복 줄 → `table_file_invalid` | 표 이름을 게이트에서 빼지 않는 대역 → `&c;` 에서 멈춤 · 표를 무시하는 대역 → 같은 실패 |
| PR-56 | **가림 표지 `keep`**(§17.3.4 — 2026-11-02): `mask_tags` 원천 fixture 의 `<OECD>`(표에 `keep`) → 꺾쇠까지 바이트 그대로, 속성 `surrogate` 없음, 게이트 `mask` 0, `prep.mask_tag_items{OECD: 1}`, 같은 표지가 든 학습 qa 기록에 표시 `mask_tag` 없음 · 표에 없는 `<FOO>` → 멈춤(그대로) · `keep` 줄에 `form` 을 적음 → `table_file_invalid` | `keep` 을 `delete` 처럼 다루는 대역 → 글자가 사라짐 · `keep` 을 게이트에서 빼지 않는 대역 → 멈춤 |
| PR-57 | **빈 본문은 내보내지 않음**(§17.15 `prep.ledger` — 2026-11-02): md 입력 fixture 의 `md = ""`(`ocr_only`)·정제 뒤 비는 문서(태그만 있는 글) → 출력에 없음, `prep.ledger` 가 `in + created = out + Σ dropped`·`dropped = {empty_input_body: 1, empty_body_after_clean: 1}`, `logs/dropped_docs.jsonl` 에 두 줄(`input_reason` = `ocr_only`·null), 출력 문서 모두 `text.nonempty` | 빈 문서를 출력에 내는 대역 → `text.nonempty`·`prep.docs_accounted` 실패 · 장부에서 `dropped` 를 빼는 대역 → `prep.ledger_closure` 실패 |
| PR-58 | **학습 QA 만 있는 원천의 규칙**(§17.12·§17.14 — 2026-11-02): `cross` 의 학습 `qa` 원천 항목이 `clean.source_rules` 에 없음 → `source_rule_invalid` · 빈 `{}` → 통과(`edition` 을 묻지 않음) · `math: latex` 원천 기록의 수식 구간 안 `˜`(U+02DC, `Sk`)는 `hygiene_fail` 이 아니고, 같은 글을 선언 없는 원천 기록에 두면 `hygiene_fail` | 항목 없을 때 빈 규칙으로 넘어가는 대역 → 오류 없이 통과(잡혀야 함) |
| PR-59 | **묶음 스위치**(§17.20 — 2026-11-02, 진짜 레시피 사본): `clean.open_groups` 의 false 묶음 run 은 「건너뜀」이고 입력을 풀지 않음(승인 안 된 입력이 있어도 단계 `clean` 이 막히지 않음) · true 묶음 run 의 run_key·base_key·params 가 스위치 이름·값과 무관(같은 run 을 `sources.use.<원천>` 에 이은 사본과 같음) · 정제 33 run·가로지름 run 이 모두 다섯 묶음 가운데 하나의 `enabled_by` 를 가짐 | 스위치를 지운 사본 → 단계가 「막힘」 |
| PR-60 | **MinHash 칸 수 = bands × rows**(§17.6 — 2026-11-02): 합성 설정 `bands = 25, rows = 8` → 서명 200 칸, 근접 중복 쌍(합성 Jaccard 0.9) 이 후보로 잡힘 · `marks.json.rules.near_dup` 에 `signature = "oph-rot-1"`·`slots`·조각 해시 이름 · 조각 수 < 칸 수인 짧은 글 쌍도 서명이 결정적(두 번 돌려 같음) | 칸 수를 상수 160 으로 둔 대역 → 뒤쪽 밴드가 비어 그 설정에서 후보 0 |

### 17.23 완료 조건(정제 판 2 — P2 완료 절에 넣을 문안, 앞 회차 P1 넘김 몫 포함)

| # | 조건 | 근거 |
|---|---|---|
| C-1 | 학습 허용 원천 전부(§17.1.2 의 33 run)의 `clean` 표본 실행이 통과(수지·게이트 0·형식 검사)하고, 원천마다 첫 샤드 필드 점검이 통과. 받지 않는 원천은 사유(학습 금지·문서 0건)와 함께 표에 있음 | D2-0305 ①, 꼴 §4 3 |
| C-2 | 위생 게이트: 모든 정제 산출에서 `prep.gate_left_chars`·`prep.gate_left_items` 모두 0 | D2-0260 (나) |
| C-3 | 쪽 정보: md 입력 산출의 쪽 표식·그림 표식·머리말·꼬리말·쪽 번호 줄 남은 수 0, 각주 글 0 | D2-0287 ③·D2-0323 ⑪⑬ |
| C-4 | **경찰 학술지 1편 지정 제외**(D2-0302 ①): 원천 규칙 `exclude_docs` 의 그 문서가 `labels.exclude_reason = conversion_loss` 이고 본문은 남음. 변환 measure `pdf2md.page_size_mismatch` 가 0 보다 큰 문서가 `exclude_docs` 에 없으면 데이터 점검 보고에 적힘(미지정 소실 문서 0) | 꼴 §4 1① |
| C-5 | **KCI 와 겹친 학술지 쪽**(D2-0302 ③): `prep.overlap_pages` = 겹침 목록 `kci_covered_pages` 합(그 목록 판에서 학습 입력에 있는 문서만), 목록 밖 문서는 0쪽. 쪽 번호 기준(물리 쪽 여부)은 구현이 표본 셋으로 확인해 보고 | 꼴 §4 1②·§7 |
| C-6 | **죄명 예규 같은 내용 2쌍**: cross 정확 중복 묶음 = 그 원천 안 2(문서 4), 묶음마다 대표 1·나머지 `dup.kind = exact`. 한 글자 다른 사본은 정확 중복으로 묶이지 않음 | 꼴 §4 1③ |
| C-7 | **표 쪽 숫자**(D2-0300 ①·D2-0323 ⑫): `digits` 를 받은 경찰 원천에서 기준 미만 표 쪽의 표만 `table_digit_low`. 예규 죄명표 7쪽 전부 걸림(양성), 백서 기준(≥0.99) 정상 쪽은 걸림 0(백서는 학습 금지라 pdf2md `digits` 시험에서만), 글자층 같은 이웃 쪽(국가보안법 조문별해설) 거짓 양성 0 | 꼴 §4 1④ |
| C-8 | **구판 2단 논문 낱말 안 공백**: 판 2 는 보정하지 않고 `prep.spacing_one_syllable_docs` 에 그 문서의 한 음절 어절 비율이 원천 분포와 함께 남음(보정 전후 비교는 판 3 — D2-0287 ② (2) 「휴리스틱은 측정만」) | 꼴 §4 1⑤ |
| C-9 | **PUA**: 정제 산출 PUA 글자 0. 대응표로 바꾼 수·지운 수·원천별 지운 코드 상위 20 이 measure. 대응표 밖으로 지운 글자가 원천 글자의 0.1% 를 넘는 원천은 데이터 점검 보고에 적힘 | 꼴 §4 1⑥ |
| C-10 | **빈 변환 문서**(D2-0302 ②): 본문 0자 md 문서는 `labels.exclude_reason`(변환 사유 이름 그대로 — `ocr_only` 등)을 달고 장부에서 「변환 제외」로 셈. 입력 수지 = 출력 + 제외 | 꼴 §4 1⑦ |
| C-11 | **2026 기출 ↔ 학습 문항 겹침 검사**(D2-0317·D2-0284 ①·D2-0323 ⑨): cross 를 학습 쪽 정제 산출 전부 + 학습 쪽 qa 전부에 돌려 `prep.eval_overlap_records.by_eval_source` 에 최종 보존 후보 원천(2026 기출) 칸이 있음. ① 하한 이상 비인용 적중 기록·문서가 모두 표시 겹에 있음 ② **질문 줄기 겹침: 정본 문서 자체·정본이 통째 포함하거나 문서 여럿에 되풀이되는 비정본 문서의 인용은 셈만, 줄기의 절반 이상이 정본 밖이거나 QA 기록이면 `item`**(감사 CL1 을 D2-0370·D2-0421 이 바꿈), 판례 분석 쟁점 기록류의 지문·정답 쪽 판시 인용(80자 이상 포함)은 정본 원천 인용이면 `citation`(길이 갈래 `80+` 로 따로 보임 — 꼴 D5), 아니면 `passage` 로 빠짐없이 갈림 ③ 기출 글은 산출·로그·보고 어디에도 없음(`prep.no_eval_text`·PR-39) ④ 가짜 문항의 하한보다 한 글자 짧은 일치는 비적중·하한 길이 일치는 적중·문장부호만 다른 줄기·조사만 바꾼 줄기(PR-38 — 하한은 설정 한 곳, 감사 CL46). 제외는 혼합 | 꼴 §4 2 |
| C-12 | **보존 목록 수용**(D2-0307 ②·D2-0317): 연구용 목록 `4bfb6480419d` 의 doc·item·record 단위가 정제 산출 표시(`reserved_doc`·`reserved_item`)로 빠짐없이 옮겨지고(record 는 지문 문서·해설 문서), 근접·정확 중복 묶음에서 보존 문서가 대표인 경우 0·`of_reserved` 표시 누락 0. 음성 대조(보존 표시를 뺀 산출 → postcheck 실패) | 꼴 §4 5 |
| C-13 | 근접 중복 정밀도: 전체 실행 전 판결 표본 쌍(설정 `near_dup.precision_sample_pairs`)의 정밀도 보고가 있고 사람이 보고 승인 | D2-0323 ⑦ |
| C-14 | 광고성 문턱: 표본(`ad_marking.review_sample_docs`)을 사람이 본 기록이 있고 `ad_marking.status` 가 사람 결정으로 정해짐 — 그 전 산출은 「임시 문턱」으로 measure 에 적힘 | D2-0323 ④ |
| C-15 | 스트리밍: 글자 10억 자 이상 원천(꼴 §4.2 E 의 아홉)에서 `prep.memory_mb.over_bound = false`, 표본 외삽의 메모리 규칙 `streaming` | D2-0287 ② (7) |
| C-16 | 한글 이미지 의심 57건: 사람이 그림 있는 8건을 본 결과(§17.24 「사람이 할 일」 ㉯) 뒤 그 처리대로 — 그 전에는 `near_empty` 유지·본문 50자 미만 문서 수가 변환 `near_empty` 수와 같음 | 꼴 §4 4 |
| C-17 | **가림 표지 0**(D2-0325 ②·D2-0327 ①): 모든 정제 산출에서 게이트 칸 `mask` 0 — `mask_tags` 원천에 대응표 밖 표지 0(대응표가 원천의 모든 표지를 덮음), 대체한 문서마다 `surrogate`·`court_masked` 표시가 있고 `prep.surrogate_docs` = 그 수, 같은 입력 두 번 실행의 content_id 같음 | §17.3.4·PR-42~48·PR-54 |
| C-18 | **학습 QA 위생**(D2-0325 ③): 표시 겹이 학습 쪽 qa 전부를 덮고(`marks.json.inputs`), `prep.qa_hygiene_records` 가 원천마다 있으며, 걸린 기록의 원천별 비율이 데이터 점검 보고에 있음(위생에 걸린 기록 가운데 공백·기호 칸만 걸린 것의 비율 — 사람이 다시 정할 재료, D2-0327 ⑦·§17.24 「사람이 할 일」 ㉲) | §17.7.1·PR-49 |
| C-19 | **가상 값 대체 보고**(D2-0325 ②·D2-0327 ①~④ — 감사 CL32): 가림 표지 원천(설정 `mask_tags` 를 선언한 원천)마다 데이터 점검 보고에 ① 원천 표지별 수(`prep.mask_tag_items`)와 대응한 종류·꼴 ② 종류별 바꾼 자리·지운 자리(`prep.surrogate_places`) ③ 조사 맞춤 실패 비율(`josa_mismatch` ÷ 이름 자리) ④ 「가상 값 넣음」 문서 수와 그 원천 문서 대비 비율(`prep.surrogate_docs`) ⑤ 카드·주민번호류 자리의 검증 숫자가 모두 틀림(`check_digit_broken` = 그 자리 수 — postcheck `prep.surrogate_recheck` 가 다시 셈) ⑥ 원천마다 표본 문서 몇 건의 바꾼 자리를 사람이 화면으로 본 기록(`removed --class surrogate` — §17.15.1)이 있음. 조사 맞춤 실패 비율에는 문턱을 두지 않음(보고만 — 많으면 사람이 이름 목록을 늘릴지 정함) | §17.3.4·PR-43·PR-44·PR-54 |

### 17.24 사람이 정한 값과 남은 사람 몫(회차 4 — 사람 결정 D2-0327 뒤)

회차 3 에서 사람에게 올린 여덟은 **사람 결정 D2-0327 로 모두 정해졌습니다**(설정의 「사람 확인 대기 — 추천값」 표시는 모두 사람 값으로 바꿈 — 감사 CL29·CL34 는 이것으로 풀림: 열린 결정으로 올릴 것이 남지 않음). 회차 2 의 여섯 가운데 정해진 것은 회차 3 에서 이미 뺐습니다(감사 CL19).

| 회차 3 의 물음 | 사람 결정 D2-0327 | 반영한 곳 |
|---|---|---|
| ① 한 문서 안 같은 종류의 가림 표지를 같은 가상 값으로 쓸지 | ② 이름은 **앞뒤 호칭이 같으면 같은 값, 호칭이 없으면 등장마다 새 값**(추천 (다)) | 설정 `same_value: title_key`, §17.3.4 「같은 값 규칙과 우선순위」 |
| ② ㉮ 날짜 이동을 할 수 없음 | ③ 날짜는 **문서마다 만들어 넣고**, 가리지 않은 날짜는 그대로(추천대로) | 설정 `DATE`, §17.3.4 |
| ② ㉯ 「같은 자리 수」를 알 수 없음 | ④ **번호류는 실제와 같은 자리 수·꼴**(휴대 번호·유선 지역 번호·계좌·카드·생년월일·주민번호류 각자의 꼴), 숫자는 문서 id 씨앗, **금액은 「원」까지**. 조율자 기본값: 검증 숫자가 있는 번호는 검증 숫자를 일부러 틀리게. 실존 인물 제외 목록은 두지 않고 대체 표시 + 정제 산출 배포 금지 | 설정 `PHONE`·`NUMBER`·`PASSWORD`·`CHARGE`, §17.3.4 「번호 꼴과 검증 숫자」·「남는 위험」 |
| ② ㉰ 주소 규칙이 없음 | ③ **시·도 + 시·군·구 이름만**(추천대로) | 설정 `ADDRESS`·`tables.surrogate_regions` |
| ③ 8종 밖 표지 | ① **원천 표지마다 8종 또는 「지움」 대응표, 표에 없는 표지는 멈추고 알림**(추천 (가)) | `tables.mask_tag_map`, §17.3.4 |
| ④ 조사만 바꾼 줄기의 문턱 | ⑥ **추천값 그대로**(값은 설정 한 곳 — 여기 다시 적지 않음) | 설정 `eval_overlap.stem_jaccard_min`, §17.7 |
| ⑤ 가림 표지가 짙은 문서의 상한을 계속 둘지 | ⑤ **상한 삭제**(추천 「유지」 거부 — 역사 분야를 진지하게 고려할 필요 없음) | 원천 규칙 `mask_tag_density`·사유 `mask_tag_dense` 없앰, 판 1 키 `mask_tag_density_max` 는 판 2 가 읽지 않음(§17.12·§17.26) |
| ⑥ 학습 문답 기록의 처리 둘 | ⑦ 위생에 걸린 기록은 **우선 모두 제외**, 공백·기호만 걸린 것이 많으면 표본을 보고 다시 정함 · 가림 표지가 남은 기록은 표시만, 대체 여부는 파생 계약(추천대로) | §17.7.1, C-18 |
| ⑦ 쪽 경계 한글 이음의 공백 | ⑧ **표본 뒤 정함**(그때까지 공백 1칸) | §17.5.1 ④, 아래 ㉱ |
| ⑧ 각주 밖 부속을 넣지 않음 | ⑨ **넣지 않음**(추천대로) | §17.5.1 ⑤ |
| (새) 영어 생각 구간을 학습에 넣을지 | ⑩ **새 열린 결정**으로 두고 지시 학습 두 갈래 비교 뒤 정함 | `docs/decisions/open.md` **Q2-141**, §17.10 |

**사람이 할 일**(결정이 아니라 정해진 작업 — 결과가 설정 값이 됨)

- ㉮ 광고성 표본 확인(D2-0323 ④): 웹 원천 정제 표본 뒤 `adsample` 로 `ad_marking.review_sample_docs` 건을 보고 문턱 둘·연락처·반복 줄을 정함 → `ad_marking.status = confirmed`. 표본은 적중 구간별(0·1~4·5~9·10+)로 고름.
- ㉯ 한글 이미지 의심 문서 중 그림이 있는 8건을 눈으로 봄(나머지는 「거의 빈 결과」 유지 — 정해짐, 꼴 D4).
- ㉰ 근접 중복 정밀도 표본 확인(C-13): `pairs` 로 판결 표본 쌍을 보고 전체 실행 승인.
- ㉱ 쪽 경계 한글 이음 표본 확인(D2-0327 ⑧): 변환 원천 정제 표본 뒤 `prep.page_joins_places.hangul_hangul` 자리를 보고, 공백을 넣을지 붙여 이을지 정함(바꾸면 이음 규칙 판을 올림).
- ㉲ 학습 QA 위생 표본 확인(D2-0327 ⑦): `cross` 표본 뒤 원천별로 위생에 걸린 기록 가운데 공백·기호 칸만 걸린 것의 비율(C-18)을 보고, 그 두 칸을 「표시만」으로 낮출지 정함.

**열린 결정**: Q2-141(생각 구간 — 위 표 끝 줄)뿐입니다. 그 결정이 나기 전에는 경계만 표시하고(§17.10) 아무것도 빼지 않습니다.

**사람 결정이 아닌 남은 확인**(구현·조사 몫 — 계약은 지금 문안으로 확정): 출처 조사(`docs/research/2026-11-02_surrogate-tables-sources.md`, 2026-11-02)가 답함 — 검증 숫자 두 산식은 공개 산식과 같음 · 2020-10 이후 주민등록번호는 산식 보장 없음(§17.3.4 남는 위험 ②) · 계좌 번호는 공개 공통 규격 없음(같은 곳) · 유선 지역 번호 17 은 전기통신번호관리세칙 별표 1 과 같음. 남은 일은 표 값(성 비율·지역 표 보충 — 구현 몫, 출처 조사 §8).

### 17.25 설계 범위 안의 결정(장부 문안의 근거)

① 명령 둘(`clean` 원천별 + `cross` 가로지름)과 표시 겹 산출(원천별 정제 산출을 다시 쓰지 않음) ② 위생 순서표(§17.3)와 「지울 수 있는 기호 = 일반 범주 So·Sk·No 가운데 U+0080 이상 + 추가 대상 표(※)」 정의(감사 CL2 — ASCII 제외, ²₂½ = math·° = unit) ③ 태그 판정을 정제가 따로 둠(ingest 셈 그대로 — §17.16 (b)), 소문자 양식 칸은 원천 규칙 `form_field_tags` 로 보호 ④ 출처 통과 = 기존 `record_origin`, 문서 단위 권리는 원천 규칙 `doc_license` ⑤ 보존 목록: 목록에 없는 원천 보존 0, 이음 검사를 qa 쪽 raw 부모까지, 연구용·평가 목록을 `counts` 의 사유로 가름(감사 CL3), record 단위 지문 표시는 그 단위의 정책대로(감사 CL20) ⑥ 문서 단위 표시는 속성 사이드카(새 labels 키 없음) ⑦ 대응표 자리·형식(`recipes/police/clean_tables/`, `U+XXXX` 표기, `sha256:` 해시를 설정에, 고치는 순서) ⑧ 근접 중복 조각·밴드·행(값은 설정 `near_dup` — 여기 다시 적지 않음, 감사 CL18) ⑨ 대표 동률 순서(길이 → 원천 id → 문서 id) ⑩ 평가 겹침 정규화 = 정본 대조 스크립트의 창 정규화 `norm_win`(NFC → 소문자 → `[\W_]+` 제거 — 가장 긴 일치와 줄기 둘째 판정 모두, 좌표는 원래 글로 되돌림; 회차 3 문안 「NFC·공백 제거」는 짧은 줄기 방식과 섞인 거짓 근거라 고침 — 감사 CL24), 갈래 순서 = 정본 문서 자체는 줄기 포함 인용으로 셈만(D2-0370); 비정본은 줄기 먼저·인용 예외는 지문·정답에만(감사 CL1), 문서는 구간 표시·기록은 통째, 평가 문항 글은 입력 역할 `eval_qa` 로 받음(감사 CL13) ⑪ 표 숫자 재현율은 pdf2md `digits` 명령(변환 산출 불변·호환 — 꼴 C3 채택안 「다시 변환」을 바꿈, 감사 CL15) ⑫ 칸 안 줄바꿈 구분 기호(값은 설정 `table_rules.multiline_cell_separator`) ⑬ 쪽 역할 규칙 = 조사 스크립트 순서·블록 수 기준(감사 CL5), 400자·절반·머리 줄 120자는 규칙 판 상수(세부 구현값 — D2-0049) ⑭ 019 사건 머리 판정 = 문서 메타의 사건 번호를 담은 줄 ⑮ 띄어쓰기·자간·줄끝 하이픈은 셈만 ⑯ 메모리 상한은 measure·경고(실패 아님), 상한 값은 실행 키 밖(`cache_ignore`) ⑰ 판 1 산출은 그대로·판 2 는 다시 실행, 판 1 의 안 읽는 설정 다섯 가운데 넷(`page_roles_drop`·`keep_law_footnotes`·`dedup`·`mask_tag_density_max` — 마지막은 사람 결정 D2-0327 ⑤ 로 회차 4 에 더함)은 값 그대로 두고 시험 기준선과 같은 판 1 키 정리 커밋에 지움, `spacing_model` 은 판 3(띄어쓰기 보정)까지 둠 ⑱ 세로 한 줄 하류는 정제 판 2 승인 뒤 새 판을 받는 쪽을 추천(하류 단계의 결정) ⑲ 가상 값 대체의 자리(위생 6a — 6 뒤·7 앞, 코드 울타리·수식 구간 밖 — 게이트도 같은 구간 보호, 감사 CL41)·씨앗(문서 id + 설정 seed + 열쇠의 sha256, `random`·Faker 수열에 기대지 않음, 규칙 판 `surr-2`)·표시 속성 둘·법원식 꼴(성○○·「(… 생략)」·날짜 금액은 가상 값)·글 맞춤(조사 받침·한자 괄호·`<UNK>` 조사)·같은 값의 우선순위(날짜 순서 > 같은 값 열쇠 > 조사 맞춤 > 꼴 안 무작위 — 호칭 열쇠는 이름에만, 나머지는 같은 원천 표지 같은 값; 감사 CL27)·꼴 문자열 자리 표시 닫힌 목록 열둘(§17.3.4 표 — 회차 4 첫 문안의 여섯을 날짜·금액·주소·법원식 꼴까지 넓힘, 감사 CL43)과 날짜·금액·주소를 고르는 바이트 쓰임·검증 숫자 닫힌 목록 둘(`luhn`·`resreg` — 맞는 값을 계산해 씨앗 바이트로 언제나 다른 숫자로 밂, 식은 §17.3.4 한 곳; 계좌·전화는 공개 공통 규격이 없어 꼴만)·비밀번호 자리 수는 원천 글의 「N자리」 먼저 ⑳ `cross` 의 비교 글은 가림 자리를 고정 글자로 되돌린 글(같은 원문 두 사본을 놓치지 않게) ㉑ 학습 QA 위생은 `cross` 의 표시 겹 기록 표시(`hygiene_fail`·`mask_tag`) — QA 를 다시 쓰는 산출(`clean_qa_jsonl`)은 이 판에 없음(감사 CL8) ㉒ 쪽 경계 이음 = `continues_prev` 블록을 공백 1칸으로(감사 CL14), md 쪽 번호 줄은 쪽 경계에서만(감사 CL17), 각주 밖 부속은 본문으로 들이지 않고 셈(감사 CL21) ㉓ 오류 이름 하나씩(`table_file_invalid`·`source_rule_invalid`)·precheck 마다 오류 하나, measure 하위 키 이름 규칙·`prep.ledger` 공통 이름 유지 ㉔ 회차 4: `cross` 배선에 `hygiene`·`tables` 를 넣고 cross 도 대응표 지문을 봄(감사 CL30), cross 의 장부 `prep.ledger`(단위 = 입력 단위 — 감사 CL37), postcheck 이름 `prep.surrogate_recheck`(감사 CL28), 단위 규칙을 어긴 measure 셋의 이름 고침과 분포 값 예외(감사 CL38), 빈 쪽 문턱만 설정에 둔 까닭과 표지 쪽 규칙을 책에만 두는 근거(감사 CL40 — D2-0323 ⑬), 이름 목록 열 넷(`weight` 포함 — 감사 CL25), 주소 방식 자리 이름(감사 CL26).

### 17.26 구현 지시와 영향받는 도구

**구현자(tool-builder — prep)**

- 이식 함수 셋(`work/research/2026-11-01_cleaning/rules_candidates.py`, 조사 회차가 `python3 -I` 자체 시험 통과 ㉡ — 이식할 때 시험을 다시 짬):
  - `restore_jamo(text)` → prep 위생 7. 역표는 import 때 `unicodedata` 로 짓지 말고 `clean_tables/jamo_restore.tsv` 를 읽음(시험이 둘을 대조).
  - `find_html_tags(text, placeholders)` → prep 위생 2·4. 요소 목록·표지 목록은 상수가 아니라 대응표 파일에서(코드 상수 `_EL`·`PLACEHOLDERS` 는 표 파일의 첫 내용으로 옮김).
  - `digit_recall_pages(layers, outs, min_digits)` → **pdf2md `digits` 명령**(prep 이 아님 — §17.16 (c)). 숫자 문턱 `min_digits` 는 pdf2md 파라미터.
- v1 선독(D2-0054): `dsm/pipeline/stages/s02_clean/run.py` 의 `normalize_chars`(NBSP 예외·제어 문자)·`paragraph_join`(이음 교훈) — 가져올 것: 표·코드 안 NBSP 보존. 버릴 것: 엔터티 한 번 풀기, PUA 전부 지우기, NUL 지우기.
- 판 1 코드의 전량 적재(`typechecks.py` `list(iter_lines(…))`·precheck 원천 훑기) 제거.
- 사본: `typechecks.py` 의 `exclude_reason`·`UNIT_REASONS`·kind 목록, `errors.py`·`meaning.py`, `[parameters]` 생성.
- 대응표 파일의 첫 판(`char_map`·`symbol_keep`·`symbol_extra_targets`·`jamo_restore`·`html_elements`·`mask_tag_map`·`surrogate_names`·`surrogate_regions`·`surrogate_titles`·`latex_commands`·`context_dependent_phrases`·`ad_keywords`·`pua_*`)을 조사 §2.5·§1.3·§6.3 과 대체 조사 §4·§8·§9 에서 채워 만들고 `sha256:` 해시를 설정에(파일 내용은 선언이라 감사 대상). `surrogate_names` 첫 내용 = 성: 통계청 2015 인구주택총조사 성씨 상위(가중, `basis` 에 출처), 이름: 구현 회차가 직접 쓴 흔한 2음절 목록(Faker ko_KR(MIT)과 71개 겹침 ㉠ — 출처 조사 `docs/research/2026-11-02_surrogate-tables-sources.md` §2.1, `basis` 에 그대로 적음) — **Faker 는 실행 때 부르지 않음**(판 사이 수열 보장 없음 — 대체 조사 §5).
- 가상 값 대체(§17.3.4): `same_value` 세 값을 모두 구현(설정으로 고름 — 이름에만), 날짜는 문서 기준일 + 등장 순서, 나머지는 같은 원천 표지 같은 값, 우선순위는 §17.3.4 한 줄 그대로, 씨앗은 sha256 만(`random`·Faker 를 실행 경로에 두지 않음, 규칙 판 `surr-2`), 조사 받침 맞춤(한 열쇠의 모든 등장 조건을 함께)·한자 괄호·`<UNK>` 조사 지움. 꼴 문자열 해석기(자리 표시 열둘 — §17.3.4 표, 목록 밖이나 쓰는 자리 밖이면 `param_invalid`)와 날짜 기준일·간격·금액·주소의 바이트 쓰임와 검증 숫자 두 규칙(`luhn`·`resreg` — 맞는 값을 계산한 뒤 일부러 밀어 씀), 비밀번호의 원천 「N자리」 읽기. 원천 규칙 `mask_tag_density`·사유 `mask_tag_dense`·파라미터 `mask_tag_density_max` 는 만들지 않음(D2-0327 ⑤). 두 산식·계좌 꼴·지역 번호의 공개 원문을 읽어 대응표 `basis`·설정 주석에 출처를 남김(§17.24 끝). `mask_tags` 원천의 대문자 꺾쇠 낱말 판정 = `<[A-Z][A-Z0-9_]*>`(대응표 밖이면 게이트 칸 `mask`). 형사법의 `<NOTE>`(뜻 미확인 — 설정 주석)는 `mask_tags` 를 선언하지 않은 원천이라 글로 남음: 표본에서 뜻을 보고하면 대응표·원천 규칙을 정함.
- 새 개발 명령 `removed`(§17.15.1)와 `logs/removed_by_doc.jsonl.zst`, 실패 때 `<run_dir>/gate_left.jsonl`(§17.3.3).
- `[tool].cache_ignore = ["max_rss_mb", "full_run_approval"]`·`[run].approval_param`(§17.19) — 설정 키 `clean.full_run_approval` 은 이 구현 커밋에서 시험 기준선과 함께 더함.

- 평가 겹침 정규화(§17.7 — 감사 CL24): `scripts/ops/eval_overlap/overlap.py` 의 `norm_win` 과 같은 정의를 도구 안에 둠(스크립트를 가져다 쓰지 않음 — 운영 스크립트와 도구의 소스 지문을 묶지 않게), 정규화 글 → 원래 글 좌표 색인을 함께 만듦. 같은 정의임은 시험이 같은 글에 두 함수를 돌려 바이트로 봄(스크립트는 시험에서 읽기만).

**시험 담당(test-engineer)**: §17.22 PR-14~54 와 판 1 PR 고침. 설정 나누기 시험(`packages/pmodel-testing/tests/test_p1_close_te.py` — 집합 이름은 `NEW_KEYS_SINCE_BASE`·`CLEAN_V2_KEYS`, 처음 문안의 `NEW_KEYS_SINCE_HEAD` 는 틀린 이름 — 감사 CL22):
- 회차 3·4 는 **기준선을 고칠 일이 없음**(회차 4 에 바꾼 `same_value`·`stem_jaccard_min`·번호 꼴·`source_rules` 의 규칙 하나 빼기도 모두 판 2 최상위 키 아래 잎, `mask_tag_density_max` 는 값을 두고 주석만): 더한 키가 모두 `CLEAN_V2_KEYS` 의 최상위 키(`hygiene`·`tables`·`eval_overlap`·`source_rules`) 아래 잎이라 그 키 하나로 접히고, 판 1 키의 값은 하나도 바꾸지 않았음(주석만).
- 구현 커밋에서 고칠 것: ① `CLEAN_V2_KEYS` 에 `full_run_approval` 더함(새 최상위 키) ② 판 1 의 안 읽는 키 다섯(`spacing_model` 은 판 3 까지 둠 — 그래서 넷: `page_roles_drop`·`keep_law_footnotes`·`dedup`·`mask_tag_density_max` — 마지막은 사람 결정 D2-0327 ⑤)을 지울 때 `test_cf1_the_only_keys_added…` 의 `not (set(old) - set(new))` 검사가 깨지므로 「기준 이후 지운 키」 선언 집합(예 `REMOVED_KEYS_SINCE_BASE`)을 두고 그 넷을 적음 — 이름·꼴은 시험 담당이 정함 ③ `UNREAD_NEW_KEYS` 에서 판 2 구현이 읽게 되는 키를 뺌.

**영향받는 도구(조율자가 통지)**

**사본 예외**: derive·pbench·mix 의 정제 제외 사유 사본은 각 도구가 정제 판 2 산출을 받는 회차에 맞춘다(D2-0230 ④ 의 예외, D2-0330). 그때까지 정제 판 2 산출을 그 셋에 배선하지 않는다. 이유: pbench 사본을 지금 바꾸면 소스 지문이 바뀌어 승인된 연구용 보존 목록이 호환 판정에 기댄다(D2-0292).

| 도구 | 무엇 | 언제 |
|---|---|---|
| pdf2md | 새 명령 `digits`(입력 역할 `md_in`·`raw` — 감사 CL13, 이름은 2026-11-02 확정 §17.21; 글자층 = 변환 정의; `min_digits` = 설정 `convert.pdf_digits.min_digits`)·새 타입 `page_digits_jsonl`·계약 판 3 은 이 명령만(`compatible_from = 2` 유지), 쪽 크기 불일치 고침은 다른 판(감사 CL16)·아직 전체 실행 전인 원천의 승인·소스 지문 시험 확인 | prep 판 2 의 변환 원천 run 앞 |
| mix | 정제 산출 + 표시 겹(`clean_marks` — 입력 역할 `marks`)을 함께 받음, 새 제외 사유(`license_not_allowed` 등 — 회차 3 문안의 `mask_tag_dense` 는 D2-0327 ⑤ 로 없어짐)·속성(`reserved_*`·`table_digit_low`·`form_table`·`overlap_page`·`ad*`·`surrogate`·`court_masked`…)을 어떻게 뺄지, **`page_spans[].page_role` 이 `page_roles_mark` 의 역할인 쪽 구간을 학습에서 뺌**(D2-0287 ① — 감사 CL12), `of_reserved`·`eval.kind`(`passage` 로 이름 바뀜)·QA 기록의 `hygiene_fail`·`mask_tag` 처리, 「가상 값 넣은 문서」 빼고 비교하는 갈래 | prep 판 2 승인 뒤 mix 의 판 올림 |
| derive | `clean_text_jsonl.enums.exclude_reason` 사본, 표시 겹(입력 역할 `marks`)의 `labeler_instruction`(지시를 학습에 쓰지 않음)·`eval`·`hygiene_fail`(그 기록 빼기)·`mask_tag`(대체 여부는 파생 계약 — D2-0327 「추천대로」, §17.24), 정제가 지문 문서 글을 바꾸므로(위생·가상 값) QA 의 답 구간 좌표는 ingest 의 지문 글을 기준으로 읽음 | derive 판 올림(사본도 그 회차 — 위 사본 예외) |
| pbench | `clean_text_jsonl.enums` 사본(P3 v0.1 이 정제 산출을 받음 — D2-0294). 평가 목록·연구용 목록은 바꾸지 않음(정제가 `counts` 로 가름 — 감사 CL3) | pbench 가 정제 판 2 산출을 받는 회차(위 사본 예외) |
| pmodel-testing | `static.py` 사본, record 오라클(새 타입 둘), 설정 나누기 시험 기준선(위) | 같은 구현 커밋 |
| ingest | 바꾸지 않음(§17.16 (b) — 가림 표지도 원문 그대로·census 셈 그대로) | — |
| spine(제안 — 계약 몫) | 산출물 안을 펼쳐 보는 통로(`pmodel show <산출물> --open pairs` 꼴)가 생기면 `pairs`·`adsample`·`removed` 를 그리로(§17.2) | 정하지 않음 |
| spine(요구 — 계약 몫, 2026-11-02) | run 하나에 켜기 스위치 둘을 「그리고」로 거는 문법(지금 `enabled_by` 는 키 하나 — 정제 run 은 원천 켜기 대신 묶음 스위치를 씀, §17.20). 생기면 정제 run 을 `sources.use.<원천>` 그리고 `clean.open_groups.<묶음>` 으로 | 정하지 않음 |

### 17.27 검토 반영표(회차 3·4 — 2026-11-02)

**감사 CL1~CL22**(지적 원문은 감사 기록 — 번호로 찾음. 이 표의 「§17.24 ①~⑧」은 회차 3 당시 번호 — 지금 §17.24 는 D2-0327 대응표). 갈래: 반영 = 이 계약·설정에 고침 · 다르게 = 설계 범위에서 다른 답을 냄(이유) · 구현 = 구현 커밋 몫.

| # | 지적 요지 | 갈래 | 어디에·어떻게 |
|---|---|---|---|
| CL1 | 평가 겹침 갈래 순서(인용 예외가 줄기 겹침보다 앞) | 반영 + 다르게(일부) | §17.7 — 비정본은 줄기 먼저·인용 예외는 지문·정답만(D2-0370: 정본 문서 자체는 줄기 포함 인용으로 셈만), 줄기 둘째 판정(5-그램 Jaccard, 문턱 사람 확인 §17.24 ④), 「조사만 바꾼 줄기」 양성 PR-38. **다르게**: 가장 긴 일치의 정규화에 문장부호 제거를 더하지 않음 — 45자 사람 값이 그 정규화로 잰 값이라(바꾸면 사람 값의 뜻이 바뀜), 문장부호 제거는 둘째 판정에만 |
| CL2 | 특수기호 범주 ↔ 예시·시험 | 반영 | §17.3.2 — U+0080 이상만(ASCII `^`·`` ` `` 제외), ※ 추가 대상 표, ²₂½ = math·° = unit, Å·‰ 는 대상 밖, PR-15 |
| CL3 | 평가 목록도 purpose = study | 반영 | §17.1.4 — `registry.json.counts` 의 사유(평가 사유 `eval_source`·`final_reserve`)로 가름, 상류 그대로, PR-50 |
| CL4 | 가림 표지 대문자 모으기 | 반영(삭제 — D2-0325 ②) | §17.3 2·§17.3.4 — 정확 일치만, 소문자 양식 칸은 `form_field_tags` 로 보호, PR-46·47 |
| CL5 | 참고문헌 쪽 = 글자 기준·우선순위 없음 | 반영 | §17.5.1 — 블록 수 기준·조사 스크립트 순서(blank > toc > references > cover) |
| CL6 | PR-14 ㉠ 그대로 ↔ 확인 전 지움 | 반영(D2-0325 ① 로 풀림) | §17.3.2·PR-14 |
| CL7 | clean.yaml 「열 개 키」·「§17.3 ⑥」 | 반영 | clean.yaml 머리 「열한 개」, 옛 문구 지움 |
| CL8 | 학습 QA 위생 담당 미정 | 반영(D2-0325 ③ 으로 닫음) | §17.7.1 — `cross` 표시 겹, `clean_qa_jsonl` 은 이 판에 생산자 없음(§17.18 6), PR-49·C-18 |
| CL9 | 권리(비영리) 표시 0건·md 권리 유실 | 반영 | §17.1.3·§17.4 `doc_license`, md_docs 에 문서 권리 칸 없음을 밝힘, PR-51 |
| CL10 | Q2-011·Q2-132 열린 채 | 반영 | `docs/decisions/open.md` 에서 닫음(머리 주석에 닫은 결정 번호) |
| CL11 | 새 타입 둘·소비자 읽기 경로 미선언 | 구현(+ 문안 보탬) | §17.18 4 — 소비자 입력 역할 이름 `marks`, mix·derive 판 올림에서 `[[consumes]]` |
| CL12 | mix 영향에 쪽 역할 제외 없음 | 반영 | §17.26 mix 행 |
| CL13 | 숨은 입력(digits 의 raw, cross 의 평가 qa) | 반영 | §17.21 `raw` 역할, §17.7·§17.19 `eval_qa` 역할 + precheck `inputs.eval_qa_matches_list` |
| CL14 | 쪽 경계 이음 규칙 없음 | 반영 | §17.5.1 ④ — `continues_prev` 를 공백 1칸, 한글끼리 이음 셈, 사람 확인 §17.24 ⑦ |
| CL15 | 꼴 C3 채택안 변경을 장부에 | 반영(장부 문안) | §17.16 (c) 「채택안과 다른 점」 |
| CL16 | pdf2md 판 3 호환 표시가 거짓이 될 위험 | 반영 + 구현(pdf2md 몫) | §17.16 (c)·§17.21 — 판 3 은 `digits` 만, 쪽 크기 고침은 다른 판, 승인·소스 지문 시험은 pdf2md 가 확인 |
| CL17 | md 쪽 번호 줄 무조건 삭제 ↔ text 는 선언만 | 반영 | §17.5.1 ③ — 쪽 경계에서만, 꼴 셋을 text 와 같은 목록으로, PR-24 |
| CL18 | 수치 복제·설정 밖 상수 | 반영 + 다르게(일부) | §17.25 ⑧⑫ 의 값 지움(설정 키를 가리킴), §17.24 의 5·10 지움. **다르게**: 400자·절반·120자는 설정에 올리지 않고 규칙 판 상수로 한 곳(§17.4·§17.5.1)에 — D2-0049 「세부 구현값은 설정에 두지 않음」 |
| CL19 | §17.24 여섯 중 진짜 사람 결정은 하나 | 반영 | §17.24 다시 짬 — 정해진 것 뺌, 사람 작업은 「사람이 할 일」, 설계 범위는 §17.25 ⑰⑱ |
| CL20 | record 정책 무시·cross `shard_docs` 없음·`dedup` 읽는 쪽 없음 | 반영 | §17.1.4(정책대로 reserved_doc/item, PR-52)·§17.20(shard_docs)·§17.12(`dedup` 은 옛 값, 지움은 시험 기준선과 함께) |
| CL21 | page_parts 의 각주 밖 부속도 통째 버림 | 다르게 + 사람 확인 | §17.5.1 ⑤ — 정제가 버리는 것이 아니라 변환이 본문 밖에 둔 것을 들이지 않음(설계 범위), 글자 수 셈, 사람 확인 §17.24 ⑧ |
| CL22 | 시험 집합 이름 틀림 | 반영 | §17.26 — `NEW_KEYS_SINCE_BASE`·`CLEAN_V2_KEYS` |
| (CL23 — 이 회차에 찾음) | 처음 문안의 `prep.ledger_docs` 가 spine 의 장부 이름 규약(끝이 `.ledger`)을 깸 | 반영 | §17.15 — `prep.ledger` 유지, PR-53 |

**사용성 검토 17곳**(UX 번호 = 검토 보고의 번호)

| # | 지적 요지 | 갈래 | 어디에·어떻게 |
|---|---|---|---|
| UX1 | 오류 이름이 둘씩 | 반영 | §17.14 — `table_file_invalid`·`source_rule_invalid` 하나씩 |
| UX2 | sha256 고치는 순서 없음 | 반영 | §17.3.1 「표를 고친 뒤 해시를 고치는 순서」(표·PUA·겹침 목록 키 경로) |
| UX3 | 결과·시간·고정 값 구분, max_rss_mb 실행 키 | 반영 | §17.12 「바꾸면」 칸, `max_rss_mb` 는 `cache_ignore`(자원) |
| UX4·UX5 | edition 갈래 충돌·값 글자 없음, config.yaml 자리 틀림 | 반영 | §17.4 `edition` 행·§17.12·§17.14 문구 — 값 셋과 뜻, 자리 = `config/clean.yaml`·`config.local.yaml` |
| UX6 | 실행 사슬·명령 이름 한곳에 | 반영 | §17.2 「돌리는 순서」 표 |
| UX7 | cross·clean_cross·clean-marks·clean_marks 대응 | 반영 | §17.2 「이름 대응 한 줄」 |
| UX8 | 표본 여는 명령·진입점 | 반영 + 다르게 | §17.2 표 — 진입점은 도구 개발 명령, `pmodel` 쪽 통로는 spine 제안(§17.26) |
| UX9 | 게이트 실패 회복 문구·measures 가 남나 | 반영 | §17.3.3 「게이트가 실패했을 때」 |
| UX10 | precheck ↔ 오류 대응 없음 | 반영 | §17.14 표 |
| UX11 | input_missing 문구에 고칠 자리 없음 | 반영 | §17.1.4 문구(레시피 줄) |
| UX12 | 하위 키 단위 섞임 | 반영 | §17.15 규칙·이름 고침(목록 열둘) |
| UX13 | 판 1 ↔ 판 2 이름 대응 | 반영 | §17.15 끝 표 |
| UX14 | 지운 양 보는 자리 | 반영 | §17.15.1 — 하위 키·쪽 정보 글자·문서 단위 흔적·`removed` 명령 |
| UX15 | clean.yaml 판 1 키 표시·밀도 단위 | 반영 | clean.yaml 판 1 키마다 표시, `mask_tag_density_max` 단위 |
| UX16 | near_empty 문턱의 pdf2md 쪽 근거 | 반영 | §17.5.1 — 다른 양(PDF 글자층 대 md 본문)임을 밝히고 관계 적음 |
| UX17 | 약칭 풀어 쓰기 | 반영 | §17 머리 「약칭」 |

**회차 4 — 재감사 CL24~CL42**(지적 원문은 감사 기록). 갈래는 위와 같음 + 풀림 = 사람 결정으로 지적 자체가 없어짐 · 장부 = 장부 행 몫(조율자 — 이 계약은 문안만).

| # | 지적 요지 | 갈래 | 어디에·어떻게 |
|---|---|---|---|
| CL24 | 평가 겹침 정규화 근거가 거짓(「NFC·공백 제거」 ↔ 정본 `norm_win`) | 반영 | §17.7 「정규화」·「적중」 — 가장 긴 일치와 줄기 둘째 판정 모두 `norm_win`(NFC → 소문자 → `[\W_]+` 제거), 좌표는 원래 글로 되돌림, 45자 사람 값이 이 정규화의 값임을 밝힘, ingest.md §19.5 의 「NFC·공백 제거」는 짧은 줄기 방식이라 밝힘. PR-38 양성 「문장부호만 다른 줄기 → item」·음성 「NFC·공백만 지우는 대역」, §17.12·§17.13.4(`norm`)·§17.25 ⑩·§17.26. 회차 3 의 CL1 「다르게」(문장부호 제거를 가장 긴 일치에 쓰지 않음)는 거둠 |
| CL25 | 이름 목록 열 정의 둘 | 반영 | §17.3.1 — `kind`·`value`·`weight`·`basis` 넷이 정본, 형식 검사에 `weight` ≥ 1, clean.yaml 주석은 정본을 가리킴 |
| CL26 | 주소 방식 `region_list` 값 없음 | 반영 | §17.3.1·clean.yaml — `synthetic.ADDRESS.region` 이 표 이름을 가리킬 때 |
| CL27 | 같은 값 규칙 ↔ 조사 맞춤·날짜 증가 충돌 | 반영 | §17.3.4 「같은 값 규칙과 우선순위」 — 사람 결정 D2-0327 ② 를 기본으로 다시 보니 충돌 둘이 남음: (가) 호칭 열쇠도 한 열쇠에 여러 등장이 묶이므로 조사 조건이 엇갈릴 수 있음 → 모든 등장의 조건을 함께 만족하는 후보, 어긋나면 첫 등장 + 셈 (나) 날짜는 같은 값 열쇠를 쓰지 않고 문서 기준일 + 등장 순서(D2-0327 ③). 호칭 열쇠는 이름에만, 나머지는 같은 원천 표지 같은 값(D2-0325 ② 문구). PR-43 |
| CL28 | `prep.surrogate_rule` 이 postcheck·measure 겸용 | 반영 | §17.14 — postcheck `prep.surrogate_recheck`, measure 는 그대로(규칙 기록) |
| CL29 | 「사람 확인 대기」 표시 불일치 | 풀림(D2-0327) | clean.yaml — 확인 대기 표시가 모두 사람 값(+ 설계 값 꼴)으로 바뀜, §17.12 |
| CL30 | cross 배선에 `hygiene`·`tables` 없음 | 반영 | §17.20 cross `params_from_config`, §17.12 읽는 명령, §17.14 `inputs.tables_digest`·`tables_format` 을 cross 에도 |
| CL31 | 실존 인물·실재 번호 위험 | 반영(D2-0327 ④) | §17.3.4 「남는 위험」 — 제외 목록 없음, 카드·주민번호류는 검증 숫자 틀림, 전화·계좌는 막을 수 없음, 대응 = 표시 + 정제 산출 배포 금지(D2-0002) |
| CL32 | 가상 값 완료 조건 없음 | 반영 | §17.23 C-19(원천 표지별 수·바꾼 자리·조사 실패 비율·문서 수·검증 숫자·사람 표본 확인), C-17 시험 번호 |
| CL33 | 회차 3 설계 범위 장부 행·D2-0080 ⑫ 대체 꼬리표 없음 | 장부 | 장부 행은 조율자 몫 — 회차 4 보고에 장부 문안(설계 범위 결정 + D2-0080 ⑫ 「→ D2-0325 ② 대체, 밀도 상한은 D2-0327 ⑤ 삭제」 꼬리표)을 냄 |
| CL34 | §17.24 여덟이 open.md 에 없음 | 풀림(D2-0327) | §17.24 — 여덟이 모두 정해져 열 것이 없음, 남은 하나(생각 구간)만 Q2-141 |
| CL35 | Q2-132 ③ 남은 몫 번호 없음 | 반영 | `docs/decisions/open.md` Q2-141 — 추천과 이유 포함, §17.10·§17.24 |
| CL36 | 닫힌 Q2-132 를 열린 것처럼 쓴 곳 | 반영 | `docs/overview/status.md`(98·139행 근처·P2 줄), prep.md 9·15행 머리, ingest.md §19.5 머리 |
| CL37 | cross 에 `prep.ledger` 없음 | 반영 | §17.15 — cross 의 장부(단위 = 입력 단위), §17.14 |
| CL38 | measure 단위 규칙 위반 넷 | 반영 | §17.15 — `prep.uppercase_angle_items`·`prep.mask_tag_items`·`prep.pua_removed_top_chars`, 분포 값은 단위 없는 이름의 예외로(`prep.eval_overlap_stem_jaccard`) |
| CL39 | 수치 복제 | 반영 | §17.3.4 종류별 값에서 꼴·자리 수·도메인 이름을 빼고 설정을 가리킴, §17.7 45자 셋 → 「하한」, §17.24 의 4자리·0.8·30 지움, clean.yaml 씨앗 식 → 계약 한 곳을 가리킴, 「holdout 의 질문 근접 중복 추천값」 → 조사 근거로 고침(holdout.yaml 에 그 값이 없음) |
| CL40 | 빈 쪽 문턱만 설정·표지 쪽 규칙 범위 | 다르게(근거 밝힘) | §17.5.1 — 빈 쪽 문턱은 변환의 같은 이름 문턱과 나란히 볼 운영 값이라 설정, 400·절반은 규칙 판 상수, 표지 쪽 규칙을 책에만 두는 것은 사람 결정 D2-0323 ⑬ |
| CL41 | 6a 는 수식 구간 밖인데 게이트는 코드 울타리만 보호 | 반영 | §17.3 6a·§17.3.3 가림 표지 칸 — 게이트도 수식 구간 보호, 안의 표지는 셈(`skipped_protected`), PR-46 |
| CL42 | §17.18 번호 1·2·3·4·6·5 | 반영 | §17.18 — 1~6 차례 |

**사람 결정 D2-0327 반영**: ① 대응표·모르는 표지 멈춤 → §17.3.4·`tables.mask_tag_map`(주민등록번호 표지는 `NUMBER/resreg`) ② 호칭 열쇠 → `same_value: title_key`·§17.3.4 ③ 날짜 문서별·주소 시·도와 시·군·구 → `DATE`·`ADDRESS` ④ 번호류 실제 꼴·검증 숫자 일부러 틀림·금액 「원」·실존 인물 제외 목록 없음 + 배포 금지 → `PHONE`·`NUMBER`·`PASSWORD`·`CHARGE`·§17.3.4·PR-44·PR-54 ⑤ 밀도 상한 삭제 → §17.4 규칙·§17.18 사유·§17.19 파라미터·§17.20 배선에서 지움, 판 1 키는 주석만(지움은 판 1 키 정리 커밋) ⑥ 줄기 문턱 → `eval_overlap.stem_jaccard_min` ⑦ QA 위생 우선 모두 제외 → §17.7.1·C-18·「사람이 할 일」 ㉲ ⑧ 쪽 경계 이음 표본 뒤 → 「사람이 할 일」 ㉱ ⑨ 부속 넣지 않음 → §17.5.1 ⑤ ⑩ 생각 구간 → Q2-141.

**회차 4 — 같은 회차 재감사 CL43~CL52**

| # | 지적 요지 | 갈래 | 어디에·어떻게 |
|---|---|---|---|
| CL43 | 설정 꼴이 닫힌 자리 표시 여섯 밖(`{m}` 두 뜻·`{d}`·`{yy}{mm}{dd}`·`{a5}`·`{n:,}`·`{surname}`), 날짜·금액 고르는 법 미정 | 반영 | §17.3.4 — 자리 표시 닫힌 목록 열둘(뜻·바이트 쓰임·쓰는 자리 표), 「날짜·금액·주소·법원식 꼴」(기준일·간격의 바이트, `{man}` 은 만 원 정수배를 따로 골라 `n_step` 과 무관, 배수가 없으면 그 꼴 안 고름), `{m}` → `{month}`·`{man}`. clean.yaml 꼴을 목록 안으로(㉠ 파싱해 목록 밖 0 확인), §17.25 ⑲·§17.26, PR-44 |
| CL44 | 검증 숫자 식 괄호 | 반영 | §17.3.4 — (k + 1 + (b mod 9)) mod 10 |
| CL45 | 호칭이 앞뒤 둘 다일 때·「위원회」 오인식 | 반영 | §17.3.4 — 뒤쪽 호칭 먼저, 뒤쪽은 어절 나머지가 비었거나 조사뿐일 때만 |
| CL46 | 하한 값 복제(「45-79」·「44자/45자」) | 반영 | §17.7 갈래 2·§17.15 `citation_under_80`·PR-38·C-11 — 「하한」 꼴, 80 은 꼴 D5 경계 상수 |
| CL47 | 이름 길이 정본 둘 | 반영 | 정본 = §17.3.1 형식 검사 범위, clean.yaml 주석은 첫 판 목록 내용으로만 |
| CL48 | 법원식 생년월일이 설정 주석에만 | 반영 | §17.3.4 법원식 꼴·clean.yaml `court.DATE.birth` 「○○년생」 |
| CL49 | `ad_marking` 주석 「Q2 제안」 | 반영 | clean.yaml — 정해진 사람 작업 ㉮ 를 가리킴 |
| CL50 | cross 에 `formula_delimiters` 없음 | 반영 | §17.20 cross 배선·§17.12 읽는 명령 |
| CL51 | 회차 4 장부 행·D2-0080 ⑫ 꼬리표 | 장부 | 조율자 몫 — 보고의 장부 문안 |
| CL52 | 범위 밖 낡은 문구 | 반영(주석·꼬리표만, 값 불변) | `recipes/police/config.yaml`·`sources.toml` 의 ⑫ 주석, data-plan·training-volume·corpus-review 의 밀도 상한, ingest.md 의 닫힌 Q2-132 ① — 대체 꼬리표 한 줄씩. ㉠ `pmodel status --json` sha256 앞뒤 같음 |
| CL53~CL57 | 이름 순번 정의·꼴 하나일 때 바이트·`{sex}` 대응·생년 끝날·`{nN}` 범위·「N자리」 앞 경계·`{man}` 없을 때 mod·PR-38 39자·PR-43 날짜 값 | 반영 | §17.3.4 표·「금액」·「비밀번호 자리 수」·「같은 값」 이름·「결정성」, PR-38·PR-43 |


### 17.28 구현 중 드러난 계약 빈틈(2026-11-02 — 구현 A·B 보고 뒤 계약 담당)

구현이 먼저 정한 것을 계약으로 올리거나 계약을 고친 것. 사람 결정에 닿는 것은 없음(모두 설계 범위 — 장부 문안의 근거).

| # | 빈틈 | 정한 것 | 자리 |
|---|---|---|---|
| ① | 121 run 이 뒷단계(혼합) 설정 파일의 `replay.ccl_train_allowed` 를 읽음(단계 격리 시험 fx5) | 잎을 **같은 키 이름으로** `config/clean.yaml` 에 옮김 — 파일 이름은 실행 열쇠에 들지 않아 status·모든 run 계획이 앞뒤 같음(㉠). 이름을 `clean.*` 로 바꾸는 길은 설정 나누기 시험의 키 대조를 깨서 택하지 않음 | §17.12, clean.yaml 끝, mix.yaml 주석 |
| ② | 모르는 엔터티 꼴(구텐베르크 `&c;`·pes2o `&agr;`)에서 게이트가 멈추는데 고칠 표가 없음 | 대응표 `entity_keep.tsv`(「그대로 둠」) — 그 이름은 게이트 밖에서 셈, 표에 없는 꼴은 여전히 멈춤 | §17.3 3·§17.3.1·§17.3.3·PR-55 |
| ③ | `mask_tags` 원천의 대문자 약어(`<IMF>`·`<OECD>`·`<ODA>`·`<TABLE_NAME>`)가 대응표에 없어 멈춤 | `mask_tag_map` 의 `kind = keep`(가림 표지가 아닌 원천 글) — 표에 없는 표지에서 멈추는 규칙은 그대로 | §17.3.1·§17.3.4·PR-56 |
| ④ | 빈 본문 문서(변환 `md = ""`·정제 뒤 빈 글)는 `text.nonempty` 때문에 낼 수 없는데 장부가 `dropped = {}` | 내보내지 않음 + `in + created = out + Σ dropped{empty_input_body, empty_body_after_clean}` + `logs/dropped_docs.jsonl` | §17.13.1·§17.14·§17.15·PR-57 |
| ⑤ | spine 때문에 바뀐 역할 이름 | prep `cross` 입력 `cleans`, 두 명령의 `qa` 는 `many = true` · pdf2md `digits` 입력 `md_in` | §17.19·§17.20·§17.21 |
| ⑥ | `digits` 의 글자층 정의가 조사(원문 층)와 구현(보이는 글자·쪽 상자 안)에서 다름 | 구현 쪽(변환과 같은 정의)으로 확정 — 실데이터 거짓 양성 0·예규 양성 7쪽 같음(㉠ 구현 B) | §17.5.3·§17.21·pdf2md.md §14.4 |
| ⑦ | `min_digits`(15)가 도구 기본값에만 있음 | 설정 키 `convert.pdf_digits.min_digits`(설계 값) + 레시피 `convert_digits` 여섯 run 의 `params_from_config`(경찰백서 run 은 뺌 — D2-0330 ②) — 그 여섯 run 의 run_key 가 바뀌지만 산출이 아직 없음(㉠ output 에 `*-digits` 없음) | convert.yaml, recipe.yaml |
| ⑧ | MinHash 를 한 번 훑기 160 칸으로 구현 — 계약의 「밴드 20 × 행 8」과 맞나 | 맞음(칸 수 = 밴드 × 행 = 160). 다만 칸 수를 코드 상수가 아니라 `bands × rows` 로, 서명 방식 이름을 규칙 기록에. 후보 확률 식은 명목값 | §17.6·PR-60 |
| ⑨ | 학습 QA 만 있는 원천(열)의 `source_rules` 가 비어 `cross` 가 조용히 빈 규칙을 씀 | 열 원천 항목을 설정에 둠(`math: latex` 셋 — ㉠ 실측), `cross` precheck 가 항목 없음을 잡음(`edition` 은 묻지 않음) | §17.12·§17.14·PR-58, clean.yaml |
| ⑩ | 정제 33 run 이 모두 배선돼 승인 안 된 입력 하나가 단계 전체를 막음 | 원천 묶음 스위치 `clean.open_groups.<묶음>` 을 `enabled_by` 로 — 저장소 값은 `law` 만 true(입력이 모두 승인된 묶음), `police_docs` 는 쪽 숫자 승인 뒤 | §17.20·PR-59, clean.yaml, recipe.yaml |

### 17.29 H21 검토 반영과 다음 계약 초안 (2026-11-04)

이번에 확정된 몫은 문답 위생 표시 전환·그림과 이름표 제외·근접 중복의 오삭제 보강이다. 아래 광고·표·쪽 이음 행은 H21 시점 **초안 기록**이며 H22의 D2-0354·0355와 §19가 현재 규칙이다. 일반 구현이 끝나면 H21 보고 후 멈춘다.

| 축 | 이번 계약/초안 | 설정과 검증 |
|---|---|---|
| 문답 위생(확정) | 위생5칸은 관측 `hygiene_mark`, 사용 불가4꼴만 `hygiene_fail`. 구조화 선택/boolean 답과 assistant 대화·선호 응답도 답으로 인정. 옛 fail 해석 유지 | `clean.qa_policy`; 실제 원천100건에서16·81·96만 제외, 글은 불변. 포맷 손실 코드 탐지는 전체 들여쓰기 소실에 한정하고 설명 속 일부 오류는 관측으로 남김 |
| 그림+이름표(확정) | 변환 `figures`/figure 블록과 같은 쪽의 인접 caption, 명시적 그림 번호 이름표를 `figure_excluded`에 표시. 표 이름표·일반적인 그림 참조 문장은 남김. 원문은 남기고 derive/mix의 학습 뷰에서 같은 구간 제외 | `clean.figure_policy`; 원천 좌표를 위생 편집 닻으로 옮김. blocks 없는 HWP도 그림 좌표와 명시 이름표 사용. 변환이 놓친 그림/이름표·비정형 캡션 회수는 보장하지 않음 |
| 근접 중복(보강) | 기존 Jaccard와 **길이 비≥설정**, **대칭 정렬 최장 비공유 구간≤설정**. 법률 원천에서는 주 사건번호 집합 동일, 둘 다 알려진 법원/선고일 충돌 없음. 주 사건번호가 없으면 근접 합병 보류. 본문 인용 사건번호 집합을 신원으로 쓰지 않음 | `clean.near_dup.guard`; `length_ratio_min=0.95`, `max_unmatched_chars=80`, `legal_sources`, `component_max_docs=32`. 표본100/사람27을 나누고9음성쌍 전부 보존. 문턱 탐색에 쓴 개발 자료라는 한계 별도 |
| 근접 사슬(보강) | 합병 전 서로 다른 두 성분의 **모든 구성원 쌍**이 보강 조건을 만족해야 함. 32대표 초과 합병은 보류. 거절 후보를 UnionFind에 미리 넣지 않음 | 사후 검사도 표본 묶음 전체의 보강 조건 재검사. 정확 중복으로 접힌 동일 본문 사본은 기존 처리 유지. 대형 버킷 후보 누락의 기존 한계는 그대로 |
| 광고(열린 초안) | 기존 신호에 상품·구매 유도·연락처·SEO·덤프·반복 신호와 로컬 소형 분류기를 비교. 소형 분류기+추가 사람 검증을 추천, 실제 제외기로는 아직 미적용 | Q2-143. 모델을 택하면 파일SHA·정규화·학습 라벨/버전·CPU 추론 고정, 개발/검증 분리 |
| 표(열린 초안) | (가) GFM+영역 표시, (나) CPT에서 표 제외하고 SFT/평가 선택용 표시는 보존, (다) 현재 글자 유지. 불규칙/병합을 임의 격자로 추정하지 않음 | Q2-144, 실제33원천 표본의 표 글자·고정 토큰 손실/변환 실패 원인. 시행 전 결정 필요 |
| 쪽 이음(열린 초안) | 평가 문서를 제외한 낱말 사전으로 비교. 55/60=91.7%로95% 목표 미달. 기존 공백 한 칸 유지, 고정판 형태소/문맥 비교 및 추가 사람 정답을 추천 | Q2-145. 사전 해시/입력·오류5개 번호 보존. 사람 직접 확인3건과 나머지 지시서 수용 정답57건 구분 |

`flags`의 새 `hygiene_mark`는 관측만이다. `hygiene`는 위생5칸과 사용 불가4칸의 양수 개수이고 `hygiene_fail 또는 hygiene_mark ⇔ hygiene 비지 않음`이다. 사용 불가 칸이 있으면 fail이 필수라 minor 표시로 위조할 수 없다. `qa_policy` 없는 옛 산출은 기존 의미로 검사한다. 새 속성은 `figure_excluded` 하나, 학습 제외 구간에 합집합으로 적용한다. 레시피는 clean에 figure_policy, cross에 qa_policy를 배선하며 null 기본값을 숨은 운영 기준으로 쓰지 않는다.

검토 정답 고정값은 `tools/prep/tests/fixtures/h21_review_labels.json`의 문서ID·번호·판정·출처뿐이다. 실제 기출 본문을 고정값으로 쓰지 않는다. 사람 확인 없는 광고154·표30 등을 사람 정답으로 승격하지 않는다. 역할 분리는 위임 없이 조사/실측 → 계약 → 구현 → 별도 시험/감사 산출로 기록한다.

### 17.30 위험 모양 표본과 검사 전용 전체 실행 (H23-R2, D2-0369)

`clean.sample_risk`는 clean run의 선택적 `sample_risk` 파라미터다. `max_extra_docs`는 1~20, `seed`는 명시 문자열, `kinds`는 중복 없는 닫힌 목록 `fullwidth_run`, `long_leading_spaces`, `table`, `fence`, `html_like` 다섯 종류다. 임계 키 `fullwidth_run`은 최소3, `long_leading_spaces`는 최소1이다. `required_ids_by_source`는 원천별 실제 문서ID 목록(원천마다 중복 없이20 이하)이다. 운영값은 최대20, 시드 h23-r2-v1, 전각연속3·선두공백100이다. 법령의 실패이력9ID는 설정에 명시하며 코드에 원천ID를 넣지 않는다. 모양은 각각 F폭 P/S 문자 연속, 줄머리 ASCII공백/탭/U+3000/NBSP 길이, pipe/괘선, 줄머리 backtick·tilde 울타리, ASCII/전각 꺾쇠 쌍의 보수적 선형 탐지다.

`limit`가 있을 때 기존 SHA 해시 단위 표본과 registry 추가단위는 그대로 보존한다. 두 번째 스트리밍 pass에서 그 단위 밖 문서만 위험 후보로 본다. 필수ID를 먼저 넣고, 설정의 층 순서를 round-robin하며 층별 SHA256(seed NUL kind NUL docID) 순 문서를 더한다. 겹친 문서는 한 번, 기존 단위의 문서는 추가 수에 넣지 않는다. 위험 문서는 전체 소속 단위를 확장하지 않고 문서ID만 추가해 20 상한을 지킨다. 각 층 후보는 최대20만 보관한다. 필수ID가 입력에 없거나 필수 추가 수가 상한을 넘으면 실패한다. `prep.sample.risk`에 선택ID·필수ID·층별 후보/할당수를 기록한다. 위험 층화 표본은 비율 외삽에 쓰지 않아 `prep.extrapolated_full=null`, sample.no_extrapolation 사유를 기록한다. 정책 없으면 종전 표본 그대로이며, limit가 없는 전체에서는 위험 정책이 입력을 줄이지 않는다. 위험 정책은 선택 내용에 영향을 주는 파라미터로 정체성에 반영된다.

`python -I -m pmodel_prep clean --params <꾸러미> --out <실입력output> --run-dir <work자리> --check-only --report <수치JSON>`은 산출 승격 없는 전체 검사다. `limit`/`sample`이 있으면 거부하고, 입력·권리·부모·해시·스키마의 전수 사전 검사를 유지한다. 실행 승인·키 인덱스·기존 산출 재사용은 호출하지 않으며 이 결과는 실제 전체 실행 승인으로 사용할 수 없다. `--check-only`/`--report`는 runtime flag라 params/body/key에 들어가지 않는다. 일반 full 명령의 기존 승인 가드는 불변이다. --precheck-only와 동시 지정도 거부한다.

실제 output에는 쓰기 probe도 하지 않는다. work run-dir 안의 TemporaryDirectory에만 native 전체 정제·샤드·attrs·dropped log를 쓰고 native postcheck로 입력에서 다시 정제해 전수 대조한다. manifest/canonical/keyindex/alias/status/성공 flow기록을 만들지 않고, 성공·실패·observer예외 때 임시 전체를 삭제한다. 결과에는 문서수·장부·사유별 수·게이트·postcheck 항목별 수·시간·메모리만 남기고 입력 본문이나 오류 본문 예시는 싣지 않는다. report와 scratch는 실제 output 아래일 수 없다.

`checkonly.run_check_only(bundle,input_out,*,scratch_dir,observer=None)`의 observer는 삭제 전 임시 artifact·실입력 root·수치 보고를 받아 독립 읽기 검사만 수행하고 본문 없는 요약을 반환할 수 있다. observer실패도 전체검사 실패이며 임시 파일은 삭제한다. CLI 기본은 observer 없음이다. 원천별 전체 결과와 판1 대비 사유별 편차, 독립 보호문항/NFC 등의 observer 요약을 프로젝트 실행기가 full-dryrun.json으로 합친다. 네 원천이 모두 통과하기 전 새 표본·전체 승인 요청으로 넘어가지 않는다.

## 18. 구현 절(판 2, 2026-11-02 — 구현 A) — 계약 문안은 위 §17 그대로, 이 절은 구현이 정한 것·v1 대조·계약과 어긋난 곳

**코드 지도**(`tools/prep/src/pmodel_prep/`): `params.py`(파라미터 한 모델 `PrepParams` — 두 명령 공용, 명령별 필수 키 `REQUIRED`) · `tables.py`(대응표 읽기·형식·해시) · `buf.py`(닻이 달린 본문 — 글을 바꿔도 쪽 경계·표 구간·가상 값 자리가 따라옴) · `hygiene.py`(위생 2~12 와 게이트) · `surrogate.py`(가상 값 `surr-2`) · `tableconv.py`(HTML·괘선 표 → GFM) · `pages.py`(쪽 정보) · `srules.py`(원천별 줄 규칙·수식·생각 구간·광고 셈) · `regmod.py`(보존 목록) · `docclean.py`(문서 하나) · `clean.py`(스트리밍·샤드·재개·작업자) · `post.py`(clean 종료 검사) · `evalmatch.py`·`dedup.py`·`cross.py`·`cross_run.py`·`post_cross.py`(cross) · `devtools.py`(`pairs`·`adsample`·`removed`) · `typechecks.py`·`typechecks2.py`(경계 검사) · `measures.py`.

**v1 선독(D2-0054) — `dsm/pipeline/stages/s02_clean/run.py` 의 `normalize_chars`·`_fence_flags`·`rejoin_letter_spacing`**
- 가져온 것: ① 표·코드 안 NBSP 보존(위생 11 의 보호 구간) ② FFFD 는 원천이 이미 잃은 바이트라 지워도 추가 손실 없음(위생 9) ③ **짝이 안 맞는 울타리 표시는 울타리가 아님**(v1 `manual994`·`manual408` 사고 — 토글 하나가 짝을 잃으면 그 뒤 문서 끝까지 위생을 못 탐): `hygiene.fence_zones` 가 닫히지 않은 울타리를 보호 구간으로 보지 않음 ④ 엔터티·전각은 「계약이 없으면 세기만」 — 판 2 는 계약(§17.3)이 있으므로 풂·대응표.
- 버린 것: 엔터티 한 번만 풀기(고정점 `entity_max_passes`), PUA 전부 지우기(원천 계통 표), NUL 지우기(공백 1칸 — 「그림 1 대상」), 자간 되붙임(판 3 안건 — 측정만), 공용 계약·상태 전이.

**계약 문안의 틈을 메운 설계 범위 안의 결정**
1. **위생 2~6 은 바뀌지 않을 때까지 되풀이**(최대 3바퀴): 6(대응표)이 글자를 바꾸면 전각 `＜HEAD＞` → `<HEAD>` 처럼 2~4 가 못 본 태그가 새로 생겨 게이트(마크업)와 고정점 검사가 어긋남(실데이터 구매도서 0.2%). 값은 같고 순서표에 「반복」만 더함.
2. **빈 본문 문서는 출력에 내지 않고 장부 `dropped`**: 변환의 `md = ""`(conversion_error·ocr_only·…)와 정제 뒤 빈 글은 `text.nonempty`(types) 를 못 지킴. `prep.flow_docs.dropped`·`prep.ledger.dropped{empty_body_after_clean}` 에 셈, `prep.docs_accounted` 는 「입력 ⊆ 출력 ∪ 뺀 문서」. §17.15 의 「`dropped = {}`」와 어긋남 — 계약 질문(보고 참조). → **계약에 올림**(§17.28 ④): 사유를 둘로 가름(`empty_input_body`·`empty_body_after_clean`)과 `logs/dropped_docs.jsonl` 은 구현이 맞출 것.
3. **제외 사유가 둘 이상일 때의 우선순위**: 상류 표시 → excluded_from_train → conversion_loss → license_not_allowed → annex_form → jamo_unrestored → regrouped. 만든 문서(발췌·해설)는 `jamo_unrestored` 외 사유 없음.
4. **MinHash 는 한 번 훑기(one-permutation, 160 칸)** → **계약에 올림**(§17.6·§17.28 ⑧ — 칸 수는 상수 160 이 아니라 `bands × rows`, 규칙 기록에 서명 방식 이름): 조각마다 해시 160 개를 도는 것은 순수 파이썬으로 문서당 수십 ms. 밴드 `bands × rows`·후보 확률 식·정확 Jaccard 검증은 그대로. 조각 해시는 `zlib.crc32`(결정적), 검증 집합은 blake2b 64비트. 큰 후보 묶음(31 이상)은 별 모양 + 이웃 사슬로 쌍을 만들고 간선은 정확 Jaccard 로 검증(후보 쌍 수 `near_dup_pairs.candidate` 에 셈).
5. **근접 중복 표시의 `jaccard`** = 그 문서가 가진 검증된 간선 중 가장 큰 값(항상 문턱 이상). 묶음 대표와의 값이 아님(연결 성분이라 사슬로 이어진 구성원은 대표와 문턱 밑일 수 있음). 대표 자신도 `dup`(`rep_id` = 자기 id)를 가짐.
6. **cross 의 표본(`--limit`)**: 입력이 이미 표본이면 그 입력 전부, 전체 입력이면 입력마다 단위 열쇠 해시 순 앞 N 개(근접 쌍 표본은 표본 입력으로 돌릴 때 뜻이 있음).
7. **작업자 풀(`num_workers`)**: 샤드 단위로 나눠 주고(진행 중인 샤드는 작업자 수만큼만), 작업자 수를 바꿔도 문서 줄·산출 id 가 같음. 부모가 죽으면 작업자도 같이 죽음(PR_SET_PDEATHSIG).
8. **`prep.pii.protected`**: 가릴 범주가 없으면(`pii_mask = []`) 탐지를 돌리지 않아 0 으로 둠(탐지는 문서당 ms 단위라 큰 원천에서 비용).
9. **가상 값 열쇠**: 나머지 종류의 열쇠는 문안대로 `<종류>/<꼴>:<표지 이름>` — 꼴이 없는 종류(`CHARGE`·`PASSWORD`)는 `CHARGE/:CHARGE` 꼴(시험 담당이 고정 벡터를 만들 때 이 글자열을 씀).
10. **대응표 첫 판**: `surrogate_names` 의 성 비율은 KOSIS 2015 상위 30 의 **기억에 의한 근사**(원문 대조 필요 — `basis` 열에 적음), 이름은 구현 회차가 직접 쓴 흔한 2음절 207 개(Faker ko_KR 과 71개 겹침 ㉠ — 출처 조사 §2.1; §17.26 문구도 이것으로 고침). `surrogate_regions` 첫 판은 시·도 16(세종 없음)의 일부 시·군·구 — 기준일 2023-12-31(D2-0331 ②)·세종(빈 칸 줄)·군 보충은 구현 몫(출처 조사 §8 R1~R7), `mask_tag_map` 은 8종 + 민원·RAG·121 앞 샤드에서 센 28 표지(뜻 미확인 표지는 `basis` 에 ㉢ 표시), `pua_*` 는 확인된 따옴표 쌍·영문 합자만 바꾸고 나머지는 지움.

**계약과 이름·모양이 다른 곳(spine 제약 때문 — 보고 참조, 2026-11-02 계약에 올림 §17.28 ⑤ — 지금은 다르지 않음)**: cross 입력 역할 `clean` → **`cleans`**(산출 역할 `clean` 과 겹치면 spine 이 parent 를 못 풀어 도구 선언이 거부됨) · `qa` 는 두 명령 모두 `many = true`(spine 의 run 계획이 같은 역할 이름의 마지막 선언만 읽음 — clean 은 한 줄짜리 목록).

**검증**: dev 시험 `tools/prep/tests/test_prep_v2_dev.py`(순수 함수 + 합성 종단 44건: 결정성·재개·샤드/작업자 무관·게이트 멈춤·regroup·해설·md 쪽 속성·표 숫자·cross 정확/근접/평가/위생·dev 명령). 실데이터는 읽기만: ingest 텍스트 21 원천 × 앞 샤드와 변환 6 원천의 정제 함수를 돌려 크래시 0·게이트 실패는 모르는 엔터티 꼴(`&c;`·`&agr;`)뿐임을 확인(산출물은 쓰지 않음). → 계약 §17.28 ② 의 `entity_keep.tsv` 로 고칠 자리가 생김.

## 19. H22 계약 — 사람 결정 D2-0354·0355 (2026-11-04)

수정 결정0355가 우선한다. 한국어 웹은 등록 산출·sources.use를 유지하고 정제와 혼합에서 학습 제외한다. 광고 분류기/600건 보강/새 사람 확인 목록은 만들지 않는다. 기존 광고 표시만 남은 웹 원천에 유지한다. 전체 실행/승인/local값/커밋 없음. 근접20쌍은 에이전트 판정만이며 사람 확인 없음.

### 19.1 표의 CPT 정책

`clean.table_rules.cpt_by_outcome`은 기존 결과8종(`html_gfm`, `single_cell_unwrapped`, `nested_flattened`, `nested_excluded`, `form_table`, `box_gfm`, `box_flattened`, `box_kept`)의 완전한 keep/exclude 표다. 기본 keep=html_gfm·box_gfm·form_table(격자 GFM), 나머지는 exclude. 설정 표는 결과 이름만 알고 원천을 하드코딩하지 않는다. 한 칸 풀기도 기본 제외이며 운영값으로 바꿀 수 있다. 제외한 결과의 **변환 뒤 본문** 구간을 `table_cpt_excluded` 속성으로, 기존 위생 편집 뒤에도 닻으로 따라가게 한다. 글 자체는 남겨 SFT/평가용으로 열 수 있게 한다. mix는 train 뷰에서 그 구간을 합집합 제외하고 원문/평가 뷰는 보존한다. legacy policy 없는 산출은 기존 동작/키를 유지한다. H22에서 유효한 GFM 서식표는 기존 form_table 속성만으로 일괄 제외하지 않도록 명시 policy가 있는 소비 뷰에서 처리한다(legacy form_table 제외는 그대로).

### 19.2 쪽 경계 빈도 사전

`page_join` 선택 파라미터는 `{dictionary:{path,sha256}, min_frequency, min_log_score}`이다. 기본 설정 min_frequency=5, min_log_score=4(H21 55/60 후보). 단어 사전은 정규화 NFC 한국어 연속2~24글자의 빈도 TSV(`word\tcount`, 코드포인트 정렬, LF), 헤더 주석 `# total_tokens=N`. 설정의 SHA256을 검증하고 누락·해시불일치·중복/정렬/형식 오류는 실행 전 input_invalid로 거부한다. 원천 승인 manifest·train=allow와 평가 전용 원천/평가60문서 제외를 확인한 결정적 생성 CLI `python -I -m pmodel_prep build-join-dictionary --params ... --destination ...`를 제공한다. params JSON은 `{inputs:[승인 산출 절대경로], exclude_ids:[문서ID]}`이며 변경된 승인 입력·동일 출력 바이트의 재생성은 파일을 다시 쓰지 않는 no-op로 허용하고, 다른 바이트로 기존 파일을 덮는 것은 거부한다. 출력 옆 provenance JSON에는 입력 content_id·manifest SHA·문서수·사전 SHA·규칙판을 남긴다. 2026 평가 원천은 읽지 않는다. 임의 corpus 경로를 승인 입력인 것처럼 받지 않는다.

변환 `continues_prev=true` 경계이며 좌우 모두 한글일 때만 낱말 빈도를 비교한다. 마지막/처음 연속한글을 l/r이라 하면 붙임 조건은 count(l+r)≥min_frequency AND log((count(l+r)+1)*total_tokens/((count(l)+1)*(count(r)+1)))≥min_log_score이다. 그때 공백을 넣지 않고, 그 밖에는 기존 공백 한 칸. 표/그림 블록 경계는 합치지 않는다. 사전은 평가 문서 자체를 빼서 만들고 정답60건의 판정/이유를 넣지 않는다. 일반 문장 내부의 띄어쓰기는 바꾸지 않는다. 기존 page_join 없는 동작·판1 키는 불변이다. 기존 쪽 닻/표/그림 속성 좌표는 계속 맞아야 한다.

### 19.3 한국어 웹 학습 제외

`clean.source_enabled.hf_fineweb2_kor=false`를 clean run enabled_by와 파라미터 train_enabled 양쪽에 배선한다. public_web 묶음 스위치도 함께 지켜야 한다(기존 묶음 스위치를 우회하지 않음). cross 소비 목록에서도 해당 참조를 명시 제거한다(비교 실험에서 clean/mix 설정을 바꿀 때 이 참조도 명시 재추가). 직접 도구 검증은 산출을 보존하고 excluded_from_train 표시를 내며, 정식 pmodel 직접 지정은 꺼진 run을 거부한다. `mix.excluded_sources`를 실제 혼합 파라미터로 배선하고 이전 clean/derive 산출을 넣어도 source명으로 학습 유입을 막는다. 등록 단계와 다른 웹 원천은 그대로. 나중 비교 실험에서는 두 설정을 명시적으로 바꿔 켤 수 있다.

### 19.4 검증 기준

구현자와 별도 시험 담당. 표 GFM 포함·실패 구간만 CPT 제외/평가 보존, 다중 편집 좌표, 사전 해시/결정성/평가 입력 차단, 경계 붙임/띄움과 비연속 경계 음성, 한국어 웹 직접 지정/혼합 차단·등록 상태 불변을 확인한다. 보존60 정답 ≥55/60(목표57/60); 신규 사람 확인 없음. 기존 다름9쌍은 유지하고 후보1867 재확인. 승인별칭88/상류상태/판1 키 불변. 실제 표본과 잘못된 정책 음성 대조·사후 검사를 기록한다.

H22 사전 보충: 입력 권리 train=allow인 승인6원천만 사용하며 KCI의 poc_only는 이 생성기에서 확대 해석하지 않아 제외했다. 기존 평가60에 해당하는10문서ID를 뺀다. 사전 크기를 줄이기 위해 최소빈도5 이상 단어와 그 단어를 나눈 좌우 부분 중 원래 사전에 있던 단어를 모두 보존한다. 보존 단어의 빈도와 원래 total_tokens는 그대로라 min_frequency≥5에서 전체 사전과 같은 판정을 낸다. 생성 최소빈도보다 낮은 정책은 거부한다. 이것은 전체 사전의 임의 상위빈도 절단이 아니다.

## 20. 재묶음 입력 순서 고침 (2026-11-06 — 구현, 사람 승인: 「1번 방법」)

**결함**: `regroup` 원천(aihub_books)은 입력이 문서 id **문자열** 순이라 같은 원본 파일(`raw_file_id`)의 문단이 이어지지 않는다(`aihub_books:unscramble:BOOK_CORPUS_000.10001:001` 다음에 다른 파일의 `…100020:001`). 옛 구현은 「같은 raw 파일 문단이 이어져야 함」을 가정해 `InputFailError`(`input_invalid`, 끝 코드 2)로 2,618초 뒤 멈췄다.

**고침**(`clean.py` 의 `RegroupSpool`·`regroup_stream`): ① 재묶음 대상 문단을 원본 파일별 임시 파일(`_partial/<key>/regroup/spool/`, zstd 틀을 이어 붙임)에 나눠 담음(입력 한 번 흘림) → ② 원본 파일 하나씩 읽어 번호(**숫자**)·id 순으로 정렬해 묶음(메모리 = 원본 파일 하나, `prep.largest_buffer_docs` = 가장 큰 원본 파일의 문단 수) → ③ 문단마다 고정 길이 한 줄(`flags.bin`: 묶임 표시·id crc32·발췌 위치)과 발췌 본문(`excerpts.bin`)을 남김 → ④ 입력을 한 번 더 id 순으로 흘리며 그 줄을 찾아 붙임(발췌는 첫 문단 바로 뒤). 출력 순서 = 입력 id 순이고 입력·임시 파일 순서가 결정적이라 같은 입력 → 같은 바이트.
- **일찍 알림**: 입력이 id 순(엄격 증가)이 아니면 ① 의 첫 어긋남에서 바로 `input_invalid`(몇 시간 뒤가 아님). 원본 파일 연속성 요구는 없앰.
- **재개**: ①②③ 이 끝나면 `done.json`(셈·크기 포함)을 원자적으로 씀. 재개 때 표가 있고 파일 크기가 맞으면 ①②③ 을 건너뛰고 셈을 되돌림, 없거나 어긋나면 처음부터. 끝난 출력 샤드는 종전 receipt 로 건너뜀. postcheck·검사 전용은 임시 자리를 매번 새로 만들고 지움.
- **영향 범위**: `regroup` 이 있는 원천 실행(레시피에서는 `aihub_books` 하나)만. 그 밖의 실행은 코드 경로가 같고(재묶음 분기 밖) 산출 바이트·`content_id`·measures 가 같음(합성 입력으로 옛 판과 대조: 일반·묶음 열쇠·재묶음 모두 같음). 옛 판이 완료한 재묶음 산출은 없음(전체 실행이 실패함). 입력이 옛 판도 돌 수 있던 모양(원본 파일이 이어지고 숫자 순 = 문자열 순)이면 재묶음 결과도 같음. `[compat] compatible_from = 2` 유지(출력 규칙 불변 — tool.toml 주석).
- **달라진 의미**(입력이 옛 판이 멈추던 모양일 때만): 번호가 숫자로 이어지면 묶음(예: 9999 → 10000), 재묶음 대상이 아닌 문단이 사이에 끼어도 같은 원본 파일의 번호가 이어지면 묶음(옛 구현은 그 사이에 낀 문단이 묶음을 끊었음 — 번호가 +1 로 이어져야 하므로 사이 번호가 비면 어차피 끊김).
- **시험**: `tools/prep/tests/test_regroup_spool.py`(섞인 입력 독립 자 대조·숫자 순 경계·정렬 끄기 음성 대조·결정성·재개·손상 재구성·일찍 알림·종단 끊고 재개 바이트 동일·작업자 둘).

## 21. `cross` 병렬 실행·속도 (2026-11-09 — 구현, 사람 지시 「전체 실행을 1시간 내외로」)

계약(§17.6~§17.8·§17.14)은 그대로이고 **산출 바이트가 같아야** 한다는 조건 아래 실행만 고쳤다. 코드 = `cross_par.py`(작업 조각·작업자 풀·receipt·진행) · `cross.py`(단계 함수) · `cross_run.py`(틀) · `post_cross.py`(종료 검사).

### 21.1 왜 고쳤나 (㉢ 조율자 보고 — 멈춘 실행의 run 디렉터리를 직접 확인하지 않음)
멈춘 실행(2026-11-06 22:44 시작): 단계 A 11시간 50분 · Q 7시간 10분 · D 32시간 넘게 진행 중에 멈춤(후보 쌍 8,153,877개). 전 과정이 CPU 1개. D3 의 병목은 `DocStore` 가 샤드를 통째로 풀어 LRU 4개만 두어, 쌍의 한쪽이 먼 샤드면 그 샤드를 매번 다시 풀고 조각을 다시 계산한 것(읽은 양 388 GB). 표본(--limit 9)은 쌍이 거의 없어 병목이 안 보였다.

### 21.2 구조 — 일꾼은 순수 함수만, 순서가 결과를 바꾸는 것은 부모가 같은 순서로
| 단계 | 일꾼에 나누는 단위 | 일꾼이 하는 일(순수 함수) | 부모가 순서대로 하는 일 |
|---|---|---|---|
| A 문서 훑기 | 압축 푼 JSON 32 MiB 안팎의 **조각**(큰 샤드는 줄 범위로 쪼개고 작은 샤드는 이웃과 묶음 — 일꾼 수와 무관) | 정확 해시·밴드 열쇠·평가 대조·근접 검증용 정규화 글(압축)·서지 정체성·광고 줄 해시 | 조각 결과를 입력 순서로 이어 읽음 · 광고 반복 줄 셈 재생 |
| Q QA 훑기 | 같은 조각 | 위생·평가 대조·표시 행(조각 안 정렬 run) | 셈 합산 |
| D1 정확 중복 | 분할 32 | 같은 해시 묶음 | 대표 정하기(묶음 순서 그대로) |
| D2 근접 후보 | 밴드 분할 32 | 같은 열쇠 문서 묶음의 쌍 | — |
| D3 쌍 모으기·정확 Jaccard | 쌍 분할 32 → 쌍 배열 조각 | 중복 쌍 지우기·적용 순서로 정렬 · 쌍마다 정확 Jaccard | **union·guard 를 정렬된 순서대로 적용**(`_simulate`) |
| D3 guard | (문서, 문서) 판정 조각(비용 큰 것부터) | guard 판정(순수 함수) | 아래 「guard 모아 돌리기」 |
| E 평가 겹침 | 분할 32 | 판정·표시 run(분할 번호 이름) | — |
| 합쳐 쓰기·measure·종료 검사 | (종료 검사의 입력 다시 읽기는 샤드 단위) | 입력 다시 훑기 | 합쳐 쓰기·비교는 순차 |

### 21.3 같은 바이트임을 지키는 방식
1. **조각은 입력 순서로 이어 읽음**: 조각 결과 파일 이름 `<접두>_<분할>.t<조각 번호>.jsonl`. 분할마다 조각 번호 순으로 이어 읽으면 한 일꾼이 한 파일에 쓴 것과 같은 줄 순서. 문서 번호(`idx`)는 **줄 수를 먼저 세어**(`count_shard`, 압축 푼 줄 수 — 읽기와 같은 빈 줄 규칙) 조각마다 미리 정하므로 표본(`--limit`)에서 건너뛴 문서도 번호를 센다.
2. **근접 합치기의 순서 의존**: 간선 적용 순서 = 분할 j 오름차순 → (샤드 위치, 번호) 정렬 — 지금 판과 같은 키. 일꾼은 정확 Jaccard(순수 함수)만 계산해 「문턱 이상인 위치와 값」을 돌려주고, 부모가 그 순서대로 union·성분 검사(`nd.guard` 의 `component_max_docs`·전체 구성원 guard)를 한다.
3. **guard 모아 돌리기**(`_apply_with_guard`): guard 판정 `guard_pair(x, y)` 는 순수 함수라 일꾼이 계산할 수 있다. 아직 모르는 판정은 「통과」로 두고 한 번 적용해 필요한 판정 목록을 모으고, 일꾼에게 한꺼번에 계산시킨 뒤 알게 된 값으로 **처음부터 다시** 적용한다. 모르는 판정 없이 끝난 적용의 결과는 판정을 하나씩 직접 부른 순차 적용과 같다(적용 중 쓰인 판정이 모두 진짜 값). 몇 개 안 남으면(`GUARD_DIRECT_BELOW`)·회차 상한(`GUARD_ROUNDS`)이면 남은 판정만 부모가 직접 계산. 무작위 그래프에서 순차 기준과 같음을 시험(`test_cross_parallel.py`).
4. **광고 반복 줄 셈**(원천마다 처음 3,000,000 개 서로 다른 줄까지만 세는 규칙 — 문서 순서에 의존): 조각이 문서별 줄 해시를 남기고 부모가 문서 순서대로 다시 셈. 작은 상한에서 순차 기준과 같음을 시험.
5. **표시 줄 합치기**: E·Q 의 run 파일이 분할·조각 번호 순이라 `merged_rows` 의 같은 키 합치기 순서가 한 일꾼으로 돌린 것과 같음(같은 키는 파일 번호 순으로 합침).
6. **정확 Jaccard 의 조각 집합**: 조각 글 자체의 집합(`dedup.shingle_set_text`)으로 잼. 옛 판의 blake2b 64비트 값 집합(`shingle_set64`)과 **두 서로 다른 조각이 같은 64비트 값이 되는 충돌이 없으면** 같은 값(쌍마다 확률 ≈ 조각 수² / 2⁶⁴ ≈ 1e-13 — 전체 쌍 8백만 개에서 문턱을 뒤집을 확률은 사실상 0). 값을 만들 때 해시 호출이 없어 10배 남짓 빠르다. 종료 검사의 다시 재기는 옛 값(`shingle_set64`)을 그대로 씀 — 두 방법의 값이 같다는 독립 대조를 겸함.
7. **가속 경로의 동치**: 평가 대조의 창 해시(numpy — 있을 때만, 짧은 글은 순수 파이썬)·걸러내기 비트맵·위치표 지연 생성은 순수 파이썬 기준과 같은 값(시험 `test_evalmatch_fast.py` 가 두 경로를 기준과 대조). numpy 는 prep 의 선언 의존이 아니라 **선택**이다(없으면 같은 결과를 더 느리게).
8. 그 밖의 동치 검사: 일꾼 수 1·5·3·4·6·7 × 조각 크기 5 KB~실제값 × Jaccard·guard 조각 크기 × guard 회차 상한 1·2·12 에서 표시 줄·measures·marks.json·D 단계 셈·표본 쌍·샤드 줄 수가 **지금 판(master 1721eee)으로 떠 둔 golden**(`fixtures/cross_golden_s11.json`·`s12.json`)과 같고 marks 샤드 파일 바이트도 일꾼 1개·7개가 같다. golden 은 합성 세계(정확 중복·근접 중복·guard 거부 셋·큰 묶음(>30)·평가 겹침(줄기·답·본문·인용)·가림 표지·광고 줄)에서 떠 가짜 글만 쓴다.

### 21.4 이어 하기
단계 receipt(`phase_A/Q/D/E`)는 그대로. 더해서 **A·Q 의 조각마다**(`A_00012`·`Q_00003`)와 D3 의 정확 Jaccard 조각(`J_…`)이 receipt 를 남긴다. 중간에 죽어도 끝난 조각은 다시 하지 않는다(조각 목록의 해시가 receipt 서명에 들어 조각 나누기가 바뀌면 옛 receipt 는 쓰이지 않음). receipt 없는 조각의 파일은 다시 읽기 전에 지움(`sweep_stale`). 조각 파일은 일꾼이 fsync 한 뒤 부모가 receipt 를 씀(조각 파일 → receipt 순서가 규약). 일부러 죽였다 재개하는 시험이 있다(`test_killed_midway_resumes…`).

### 21.5 진행 표시
단계마다 `prep cross: [단계 이름] 시작·진행·끝 · 처리한 양/전체 (퍼센트) · 단계 경과 · 전체 경과 · 남은 시간 약 …(추정)` 줄을 **30초 간격**(`PROGRESS_SECONDS`)으로 표준 오류(= attempt 의 `stdout.log`)에 내고, 같은 값을 `<run 디렉터리>/progress.json`(원자적 덮어쓰기)에 둔다. 처리한 양은 압축 푼 바이트(A·Q·guard)·조각 수(D)·줄 수(쓰기). `attempt_NNN/events.jsonl` 은 spine 이 닫힌 사건 목록(plan·submit·…)으로만 덧붙이는 자리라 도구가 쓰지 않는다. 사람이 보는 법: `tail -f output/_runs/<단계>/<run>/attempt_*/stdout.log` 또는 `cat output/_runs/<단계>/<run>/progress.json`.

### 21.6 설정 키
`clean.cross_workers`(일꾼 수 — 파라미터 `num_workers`, `cache_ignore`)와 `clean.cross_max_rss_mb`(부모 + 일꾼 합 메모리 상한 — 파라미터 `max_rss_mb`, 알림만) — 둘 다 `recipes/police/config/clean.yaml` · 레시피 `clean_cross` run 이 읽음. 둘 다 **자원 값**: 산출물 정체·실행 키에 들지 않고 바꿔도 다시 돌지 않는다. `num_workers = 0` 은 자동(CPU 수와 32 중 작은 값). 추천값(`cross_workers: 108` · `cross_max_rss_mb: 65536`)과 근거는 §21.8.

### 21.7 메모리
`prep.memory_mb.peak`·`prep.peak_rss_mb` 는 cross 에서 **부모 + 작업자 프로세스 나무의 PSS 합**(fork 로 공유한 쪽을 나눠 센 값 — 실행 중 10초 이상 간격으로 표본, 읽기가 느리면 간격을 늘림)과 부모의 최대 사용량 가운데 큰 값. 표본 사이의 짧은 솟음은 놓칠 수 있다.

### 21.8 실측(합성 대용량)과 실측 규모 환산 — ㉠ 내가 잰 것 / ㉢ 조율자 보고
**잰 곳**: 이 기계(논리 112 = 물리 56 × 2 스레드, 메모리 503 GB), 합성 세계(가짜 글만 — `tests/fixtures/make_cross_bench.py`). `b2` = 문서 30만 건(압축 푼 JSON 1.71 GB)·QA 15만 건(105 MB)·평가 문항 4천·후보 쌍 167,771 개 / `b3` = 문서 90만 건(5.14 GB)·QA 45만 건·후보 쌍 634,416 개. 명령 줄 실행(`python -m pmodel_prep cross`, 표본 → 전체 승인 흐름 그대로), 조각 크기만 시험용으로 작게(1 MB — 실제 값은 32 MiB).

| 일꾼 수 | 전체 시간 | A 문서 훑기 | Q QA 훑기 | D3 Jaccard | D3 guard | 합쳐 쓰기 | 메모리 최대(부모+일꾼 PSS) |
|---|---|---|---|---|---|---|---|
| 14 | 167초 | 72초 | 8초 | 16초 | 47초 | 4초 | 1.3 GB |
| 28 | 97초 | 39초 | 4초 | 9초 | 24초 | 4초 | 2.4 GB |
| 56 | 73초 | 30초 | 3초 | 8초 | 13초 | 5초 | 3.9 GB |
| 108 | 63초 | 22초 | 3초 | 6초 | 12초 | 5초 | 7.5 GB |

`b3`(일꾼 108): 전체 189초(A 67 · Q 6 · D1~D3 준비 7 · Jaccard 22 · guard 47+꼬리 4 · 묶음 문서 정보 8 · 합쳐 쓰기 13 · 종료 검사 8) · 메모리 최대 7.8 GB. 처리량은 문서 수·쌍 수에 거의 선형(b2→b3: 문서 3배에 A 3배, 쌍 3.8배에 Jaccard 3.7배).
- **일꾼 56 → 108 은 11% 만 빨라진다**: 이 기계는 물리 코어 56 개라 순수 계산 루프도 일꾼 28 개에서 56 개로 가면 처리량이 늘지 않고(㉠ 별도 측정 — 28 개 ×32.9, 56 개 ×32.5, 112 개 ×58.3 단위 일), 논리 스레드를 다 채울 때(≈108) 가장 높다. 그래서 추천 `cross_workers = 108`(부모·운영체제용 4 스레드 남김). 일꾼 하나가 약 70 MB(공유 제외) — 108 개가 7.5 GB.
- **한 일꾼으로 돌린 계산량(같은 합성 입력, 한 프로세스)**: A 는 지금 판 72.6초 → 50.8초(문서 2만 건 — 평가 대조의 창 해시 numpy·위치표 지연 생성으로 −30%), Q 는 같음(8.7 → 8.6초). 일꾼 하나가 맡는 조각은 입력 순서로 이어 읽을 뿐이라 계산량은 늘지 않는다(조각마다 샤드 앞부분을 건너뛰어 읽는 몫 ≈ 2~8%).
- **D3 guard 가 가장 비싸다**: 판정 하나가 글 길이의 제곱에 가깝게 늘어난다(㉠ 정규화 글 2천자 10ms · 8천자 119ms · 3.1만자 1.4초 — 같은 글 쌍의 difflib 한 번). 쌍의 대부분이 긴 판결문이면 이 단계가 길어진다 — 환산은 아래.

**실측 규모(문서 9,329,189건·후보 쌍 8,153,877 개)로 환산한 예상 전체 시간 — 한 시간 안팎** (정확하지 않음: 합성 글의 길이·쌍 모양이 실데이터와 다를 수 있어 파일럿 전체 실행으로 확인할 것):
| 단계 | 환산 근거 | 예상 |
|---|---|---|
| A | ㉢ 지금 판 11시간 50분(= 42,600초, 한 프로세스) × 합성에서 잰 비율(조각 계산량 0.70 × 일꾼 108 개 병렬 효과 1/34.7 = 1/50) | 약 14분 |
| Q | ㉢ 7시간 10분(25,800초) ÷ A 와 같은 병렬 효과 약 35배로 가정(합성 Q 는 너무 짧아 따로 재지 못함 — b3 의 QA 316 MB 가 6초) | 약 12분 |
| D(D1~D3·guard·묶음 정보) | 합성 b3 의 쌍당 시간 0.139 ms/쌍 × 8.15M 쌍(쌍 수에 선형 — b2 0.143 ms/쌍과 같음) | 약 19분 |
| 합쳐 쓰기·종료 검사·준비 | b3 의 줄당 44 µs × 약 380만 줄(쌍 비율로 환산) + 입력 다시 훑기 · 준비 1~2분 | 약 5분 |
| **합계** | | **약 50분** |
환산이 틀릴 수 있는 곳: ① 실제 문서가 합성보다 길면 guard 가 쌍당 제곱으로 늘어남(D 가 길어짐) ② 실제 평가 색인이 크면 A·Q 의 창 조회가 느려짐(옛 판 실측 11시간 50분에 이미 들어 있음) ③ 디스크 처리량 — 조각 파일은 입력과 비슷한 크기(합성: 압축 푼 JSON 1.71 GB → 중간 산출 1.4 GB, 조각 파일 12만 개)라 실측 규모에서 수십 GB·13만 개 안팎.

### 21.9 시험(`tools/prep/tests`)
`test_cross_parallel.py`(동일성 — golden 대조·조각·일꾼 수 바꿔 가며·바이트·광고 줄 상한·이어 하기·진행 표시·작업자 예외·guard 모아 돌리기·성분별 적용을 순차 기준과 무작위 그래프 대조·guard 판정의 대칭성·종료 검사 음성 대조 넷) · `test_evalmatch_fast.py`(가속 경로 = 순수 파이썬 기준) · 변이 시험 둘의 앵커 위치만 새 코드로 옮김(`pr37-no-jaccard-verification`·`pr60-slots-constant-160`) · `test_cross_citation_coverage.py` 의 변이 대상 함수 이름(`_e_task`).

### 21.11 guard 판정 가속 — 같은 불리언을 일찍 끝내기, 조각 나누기 (2026-11-09 — 실데이터 D3 guard 0회차가 99.9% 에서 한 일꾼에 1시간 넘게 걸린 일)
- **원인**: `unmatched_max` 가 정규화한 글 전체에 `SequenceMatcher.get_matching_blocks()` 를 끝까지 돌려 모든 일치 틈을 구했다 — 아주 긴 글 쌍은 글자 위치 쌍을 훑는 비용이 길이의 제곱에 가깝게 커지고, 일치 블록이 많으면 재귀 호출 수도 곱해진다. 또 조각 나누기가 비용을 길이 **합**으로 어림해 가장 비싼 쌍들이 한 조각(한 일꾼)에 몰렸다.
- **`dedup.unmatched_exceeds(a, b, limit)`**: 정확히 `unmatched_max(a, b) > limit` 와 같은 불리언(`guard_pair` 가 이것을 씀 — `unmatched_max` 는 숫자가 필요한 호출자를 위해 그대로). 같은 이유(코드 docstring): `get_matching_blocks` 의 일치 블록 사이 틈 = 재귀 나무의 잎 구간(일치가 없는 구간 또는 한쪽이 빈 구간)의 `max(a쪽, b쪽 길이)` 와 일대일, 구간은 서로 독립 → ① 두 길이가 모두 limit 이하인 구간은 건너뜀 ② 한쪽이 빈 구간·일치가 없는 구간의 긴 쪽이 limit 초과면 즉시 True ③ 같은 `SequenceMatcher`(같은 b2j·autojunk)에 같은 `find_longest_match` 만 불러 블록이 difflib 과 같음 ④ `sorted((a, b))` 대칭 유지. 근사 없음(길이 차이·같은 글이면 통과 같은 지름길은 일부러 넣지 않음 — 틈의 합이 길이 차이일 뿐 하나가 아니고, 같은 글도 0 이라는 보장을 증명하지 않았음).
- **`_evaluate_guards`**: 비용 어림 = 두 글 크기의 **곱**, 곱이 큰 쌍부터 · 가장 비싼 쌍은 혼자 한 조각 · 조각 하나의 쌍 수 상한을 `min(GUARD_CHUNK, ceil(쌍 수 / (일꾼 × 8)))` 로 해 곱 하나가 합을 지배해도 조각이 일꾼 수의 8배 이상 나오게. 값·결과 순서는 그대로(조각 나누기는 순수 함수의 묶음 방식일 뿐).
- **시험**: `test_guard_exceeds.py` — 무작위 쌍 3000×문턱 6개에서 `unmatched_exceeds == (unmatched_max > limit)`(짧은 글·긴 글·거의 같은 글·한글 비슷한 글자·반복 글·빈 글·덩어리 순서 바꾼 글) · 변이 음성 대조(문턱 한 칸 어긋남·잎 판정 생략·길이 차이 지름길이 잡힘) · 조각 나누기(가장 비싼 쌍이 혼자 맨 앞 조각·질의 순서 유지). 수작업으로 193,529 건(6 시드 × 3000 쌍 × 문턱 ≤ 11개 — 문턱에 값−1·값·값+1 포함) 불일치 0.
- **한계**: 일치 블록 하나를 찾는 `find_longest_match` 의 첫(전체 구간) 호출 비용은 그대로다 — 되풀이 틀이 많은 아주 긴 글 쌍은 이 한 번이 길 수 있다(아래 합성 측정). 같은 결과를 내는 더 빠른 최장 일치 구현은 별도 과제(이 시험이 기준).

- **합성 측정(㉠ 내가 잰 것 — 가짜 글, 한 프로세스, 실행 중인 다른 일이 있는 기계라 ±수십 % 흔들림. 결과 불리언은 옛·새가 모두 같았음)**: 글자 수 = 쌍 두 글 각각. 「틀」 = 정해진 틀 줄 30종이 숫자만 달리 되풀이(표·판결문 틀 모양), 「틀+순서」 = 거기에 줄 순서 바꿈, 「곳곳 수정」 = 300자마다 1~40자 수정, 「조금 수정」 = 10자 수정 3곳, 「다른 글」 = 같은 길이 무관한 글.
| 글자 수 | 모양 | 옛 `unmatched_max<=80` | 새 `unmatched_exceeds` |
|---|---|---|---|
| 5만 | 틀 / 틀+순서 / 곳곳 수정 | 2.04 / 0.56 / 0.22 초 | 0.45 / 0.31 / 0.04 초 |
| 20만 | 틀 / 틀+순서 / 곳곳 수정 / 다른 글 | 8.0 / 8.0 / 1.68 / 1.57 초 | 6.8 / 6.7 / 0.24 / 0.26 초 |
| 50만 | **틀** / **틀+순서** / 곳곳 수정 / 다른 글 / 조금 수정 | **674 초 / 126 초** / 13.1 / 5.8 / 2.2 초 | **15.4 초 / 15.6 초** / 1.3 / 1.3 / 2.2 초 |
- 50만자 틀 모양에서 옛 방식이 20만자의 약 84배(길이 2.5배)로 늘어나는 곳이 실데이터의 꼬리와 같은 모양이다. 조금 수정(첫 일치가 거의 전부)·5만자 이하는 이득이 없음(같은 한 번의 호출). 새 방식에 남는 비용은 전체 구간의 첫 `find_longest_match` 한 번.

### 21.10 남은 위험
1. 환산(§21.8)은 합성 입력에서 잰 것 — 파일럿 전체 실행이 진짜 시간을 알려 준다(진행 표시의 「남은 시간 추정」과 `progress.json` 으로 도중에도 보임).
2. guard 의 쌍당 비용이 글 길이에 제곱으로 늘어난다(difflib 의 정의 — 같은 결과를 내는 더 빠른 방법을 찾지 못함: 비공유 구간 판정은 `SequenceMatcher` 의 탐욕 알고리즘 결과라 다른 알고리즘으로 바꾸면 결과가 달라질 수 있음). 긴 글 쌍이 많으면 D 가 길어짐 — 그때는 비용 큰 쌍부터 일꾼에 나눠 꼬리를 줄이는 것까지만 되어 있다.
3. 정확 Jaccard 의 조각 집합을 글 자체로 바꿈(§21.3 ⑥) — 64비트 충돌이 없는 한 같은 값.
4. numpy 는 선택 의존 — 실행 환경에 없으면 같은 결과·더 느림(A·Q 약 +25%).
5. 조각 크기·일꾼 수를 바꿔도 결과는 같지만 receipt 이름·조각 파일 수가 달라지므로 중단 뒤 이어 하기는 같은 설정으로(다르면 끝난 조각을 다시 함 — 결과는 같음).
