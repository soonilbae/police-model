# prep — 정제(`clean`) — 계약 판 1(세로 한 줄 몫)

> 설계 [`architecture.md`](../design/architecture.md) §4(prep 행)·§5.4·§6.1·§6.7·§6.8, 결정 D2-0024(띄어쓰기 보정)·D2-0029(채널별 쪽 역할 규칙)·D2-0031(split-aware)·D2-0034(PII 결정적 마스킹)·D2-0058 ①(괘선 표 정규화는 prep)·D2-0061 ⑤(QA 정제)·D2-0177(이 회차). 공통 규약은 [`docs/design/vertical-slice.md`](../design/vertical-slice.md)(「공통 §A…」).
>
> **정본의 갈래**: `tools/prep/tool.toml`(구현됨 — 처음 초안은 §10), types.toml `clean_text_jsonl`(판 1 이 [enums]·labels.pii 를 정함). 값은 config `clean.*`.
>
> **상태(2026-10-23 계약 되돌림 3회차 뒤)**: 계약 판 1 — **구현됨**(`tools/prep/`, 이 문서 끝의 구현 절), 합성 fixture 시험 `tests/vslice/`, 실제 원천 표본 실행(파일럿) 전. 바뀐 결정은 `docs/design/vertical-slice.md` §A12.1·§A12.2.

## 1. 하는 일 — 세로 한 줄 몫(판 1)과 뒤로

| 판 1(지금) | 뒤로(설계의 나머지) |
|---|---|
| ingest `text_jsonl` 한 원천을 받아 `clean_text_jsonl` 하나: ① 상류 제외 사유 옮기기 ② **괘선 표 정규화**(D2-0058 ① — 규칙에 맞는 표만 GFM, 나머지는 사유를 세고 그대로) ③ **PII 결정적 마스킹**(config `clean.pii_mask` 아홉 범주, `pii_keep` 은 가리지 않음) ④ 「미판정」 라벨(relevance_tier `U`·quality_bucket `unjudged` — 판정 규칙이 없는 판이 거짓 등급을 적지 않음) ⑤ 쪽 없는 원천의 `page_spans = []` ⑥ **id_registry 를 필수 parent 로** — 판 1 은 통계·대표 선택을 하지 않으므로 split-aware 가 할 일이 없음을 measure 로 남김 | `md_docs` 입력(pdf2md·hwp2md)·쪽 역할 분류와 제거(page_map)·띄어쓰기 보정(kiwi)·줄끝 이음, 품질 구간·관련성 판정(규칙 + TF-IDF 선형 분류기, 정밀도 measure), exact·MinHash dedup(보존 문서는 대표 후보 제외·지우지 않음 — split-aware 의 실제 몫), 이름 NER, 별표·서식 규칙(ingest.md §12.10.2 prep 안건), 행정규칙 개정 꼬리표 잔재 걷기(사실표 §2.3), 긴 문서 정의·문서 길이 상한(사실표 §1 — 496만 자 별표), `qa_jsonl` → `clean_qa_jsonl`, `budget_ledger`, 평가 원천 완결성 gate |

## 2. 입력과 출력

| 소비(역할: 타입) | 산출(역할: 타입) |
|---|---|
| `text`: text_jsonl(원천 하나 — ingest 산출물), action `store`, carries_rights = true · `registry`: id_registry(제어, false) — **필수** | `clean`: clean_text_jsonl. parents = text(carries)·registry(제어). provenance = 입력과 같음(`provenance_rule = static` "human" — 판 1 입력은 human 원천만, 다른 값의 입력은 `input_invalid`) |

- 문서 수 보존: 입력 문서 하나 = 출력 문서 하나(제외도 라벨로 남김 — 「제외는 삭제가 아님」, 설계 §5.4). 그래서 `labels.exclude_reason` 이 있는 문서도 나옴.
- 메타데이터는 그대로 옮기고(`metadata.*` 불변 — 하류의 단위·묶음 열쇠), `metadata.render` 도 그대로(본문 방언 md-v1 유지).

## 3. 규칙(판 1)

### 3.1 제외 사유

`labels.exclude_reason` = 상류 `metadata.triage.exclude_reason`(`empty_body`·`body_in_attachment`) 그대로. 그 밖은 null. 제외 문서도 아래 ②③ 을 거침(본문이 있으면).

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

types `clean_text_jsonl` 의 checks ∪ requires(상속 포함 — `layout.documents_shards` … `pii.masking_applied`, 이름은 types 의 목록 그대로) + 도구 고유 `prep.docs_preserved`(문서 id 집합 = 입력, 순서 같음) · `prep.metadata_unchanged`(metadata 바이트 대조, render 포함) · `prep.box_tables_recheck`(입력 블록을 다시 판정해 바꾼 수·사유별 수 같음) · `prep.pii_recheck`(입력 본문에 규칙을 다시 돌려 범주별 수 같음, 출력에 다시 돌리면 0 — 보호 구간 밖) · `prep.labels_rule`(판 1 라벨 = §3.4 값 그대로 — 판정 규칙 없는 판이 등급을 적지 않음) · `prep.ledger_closure` · `prep.no_absolute_paths` · 공통 셋.

## 7. measures 와 손실 장부

`prep.docs{in, out, excluded{<사유>: n}}` · `prep.box_tables{candidates, normalized, kept{<사유>: n}}` · `prep.pii{<범주>: n, protected{<범주>: n}}` · `prep.labels{relevance_tier{…}, quality_bucket{…}}` · `prep.split_aware` · `prep.chars{in, out}`(마스킹·표 정규화로 바뀐 글자 수) · `prep.ledger`(단위 = 문서 — `in = out`, `dropped = {}`; 제외는 out 안에 라벨로 — 하류 장부가 제외 문서를 `dropped.excluded_upstream` 으로 셈) · 공통 §A3 넷.

## 8. 오류

공통 §A5. 고유: 없음.

## 9. 표본 실행

공통 §A3 — 입력 문서를 단위(공통 §A7)로 묶어 「registry 의 표본 단위가 속한 단위 ∪ 단위 해시 순 앞 N」. registry 가 전체 산출물이면 앞 N 단위만.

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
