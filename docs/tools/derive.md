# derive — 규칙 파생: 평가 후보(`bench`)·학습 과제(`train`) — 계약 판 1(세로 한 줄 몫)

> 설계 [`architecture.md`](../design/architecture.md) §4(derive 행)·§5.1·§8, 계획 P4a, 결정 D2-0031(보존분 제외)·D2-0050·D2-0092(원칙 9 — 규칙 파생은 LLM 생성이 아님)·D2-0125(원천 문서는 막지 않음)·D2-0177(이 회차). 공통 규약 [`docs/design/vertical-slice.md`](../design/vertical-slice.md)(「공통 §A…」).
>
> **정본의 갈래**: `tools/derive/tool.toml`(구현됨 — 처음 초안은 §9), types.toml `bench_candidates`·`training_jsonl`. 값은 config — 판 1 은 읽는 config 키가 없음(과제 목록·틀 문구는 계약 판 상수).
>
> **상태(2026-10-23 계약 되돌림 3회차 뒤)**: 계약 판 1 — **구현됨**(`tools/derive/`, 이 문서 끝의 구현 절), 합성 fixture 시험 `tests/vslice/`, 실제 원천 표본 실행(파일럿) 전. 바뀐 결정은 `docs/design/vertical-slice.md` §A12.1·§A12.2.

## 1. 하는 일 — 세로 한 줄 몫(판 1)과 뒤로

| 판 1(지금) | 뒤로(설계의 나머지) |
|---|---|
| 정제된 원천 문서에서 **결정적 규칙**으로 두 과제를 지음 — ① **조문 번호 맞히기**(법령: 법령 이름 + 그 법령 안에서 유일한 조문 제목 → 조 번호, 보기 4, 오답은 같은 법령의 다른 조 — 코드가 고름, v1 교훈 L4) ② **판시사항 극성**(판례: 판시사항 항목 끝의 원천 표지 `(적극)`/`(소극)` → 2지). 명령 `bench` = 보존 단위에서만 평가 후보, `train` = 보존 단위가 아닌 것에서만 학습 과제(OpenAI messages) | **규칙 QA 를 시작 유형 세트로 넓힘 — 다음 derive 판**(사람 결정 D2-0210 ③ → 유형 세트는 D2-0213 이 대체: 법령·행정규칙·판례·매뉴얼·교재·KCI 별 유형과 몫 상한은 장부 D2-0213 행이 정본, 아래 ③~⑧ 은 D2-0210 ③ 당시 목록; 조사 `docs/research/2026-10-24_pretraining-qa-types.md` §6): 판 1 의 둘(조문 번호·판시사항 극성)에 ③ 수치·경계어·양태를 바꾼 참거짓 ④ 조문 → 제목·정의 조 「X란」 ⑤ 판결요지 → 참조조문(현행 조문으로 풀리는 것만) ⑥ 조문 안 수치·기간 빈칸(cloze — 빈칸이 다른 조 인용이면 쉬워짐, 사실표 §2.1) ⑦ 준용·위임 관계 ⑧ 주문 결론(상고기각 / 파기+환송). 과제 이름(`tasks` enum)은 그 판 계약에서 — 지금 enum 의 `article_cloze`·`disposition`·`cited_article` 은 ⑥·⑧·⑤ 자리이고 ③④⑦ 은 새 이름이 필요(계약 판 올림). 이 과제들은 CPT 에서 그 원문 바로 뒤에 붙음(D2-0211 — mix 안건), 유형별 토큰·노출을 따로 셈(형식 맞춤 효과와 지식 효과를 가르려고 — 조사 §0-1), 행정규칙 조문 번호, `clean_qa_jsonl` 입력(사람 저작 QA 의 결정적 변환 — SFT·RL·선호·평가 후보), `rl_tasks`·`preference_jsonl`·`verifier`, 클래스 균형·이진 과제 재구성, 정답 추출 검증률·표본 감사, 해석례 극성 시작어 목록 |

판 1 의 두 과제는 원천이 이미 적어 둔 구조만 판정자로 씁니다 — 조 번호·제목은 렌더러가 원천 조문 필드로 쓴 헤딩, 극성은 원천이 판시사항 문장 끝에 붙인 표지(제목·내용 휴리스틱으로 정답을 만들지 않음 — v1 교훈). **이 과제들은 「학습한 원천 지식의 회상」 시험**입니다: 법령 원문은 CPT 에 남으므로(D2-0125) 조문 번호 맞히기는 원문을 보고 배운 것을 묻고, 판시사항 극성은 시점 분리 판례(원문째 학습에서 뺌)에서 나오므로 「보지 않은 사건」에 가깝습니다. 이 성격은 eval 계약(eval.md §1)과 보고에 그대로 적습니다.

> 2026-10-24(사람 결정 D2-0210·D2-0211): 규칙 파생 QA 는 생성 QA 와 함께 **B1 의 CPT 레시피**에 들어가 학습 전 구간에서 그 원문 바로 뒤에 붙습니다. 판 1 의 계약(아래)은 그대로이고, 유형 확장(시작 세트 D2-0213)은 다음 derive 판, 붙이는 일은 mix 계약 안건입니다.

## 2. 입력과 출력

| 명령 | 소비(역할: 타입) | 산출(역할: 타입) |
|---|---|---|
| `bench` | `clean`: clean_text_jsonl(원천 하나), action `evaluate`, carries · `registry`: id_registry(제어) | `candidates`: bench_candidates(item_origin = derived, record_source = human) |
| `train` | `clean`(같음), action `train`, carries · `registry`(제어) | `training`: training_jsonl(provenance derived, split = train) |

- 입력 clean 의 parents 에 있는 registry 와 이 실행의 registry 가 같은 content_id 여야 함(precheck `inputs.registry_same`) — 정제할 때의 보존 판과 파생할 때의 판이 갈리면 split-aware 가 깨짐.
- 제외 라벨(`labels.exclude_reason ≠ null`)인 문서는 재료가 아님(장부 `dropped.excluded_upstream`).

## 3. 규칙(판 1)

### 3.1 조문 번호 맞히기 `article_number`(법령 본문 `law_main`)

- **헤딩 읽기**: 본문의 줄 `^## (제\s*(\d+)\s*조(?:\s*의\s*(\d+))?)[ \t]*(?:\((.+)\))?[ \t]*$`(꼴 변형 — 붙임·한 칸·두 칸·제목 없음, 사실표 §2.1·§2.3). 조 열쇠 = 공백을 지운 `제N조`/`제N조의M`, 제목 = 괄호 안(앞뒤 공백 제거·NFC). 조 본문 = 그 헤딩 뒤부터 다음 `## ` 줄 앞까지.
- **적격 `article_eligible(doc, 열쇠)`**(pbench ids 와 **같은 판정** — 대조 시험 PB-09): ① 제목이 있음 ② 조 본문이 `삭제` 로 시작하지 않고 비지 않음(원천의 삭제 조문 표기를 구조로 읽음 — 뜻 판정 아님, pbench.md §3.2) ③ 같은 조 열쇠가 문서에 한 번만 ④ 같은 제목이 문서에 한 번만 ⑤ 제목이 범용 제목 목록 `GENERIC_TITLES_V1` 밖 — `["목적", "정의", "벌칙", "과태료", "양벌규정", "시행일", "적용 범위", "적용범위", "다른 법률과의 관계", "권한의 위임", "권한의 위임·위탁", "규제의 재검토", "벌칙 적용에서 공무원 의제"]`(계약 상수. 「거의 모든 법령에 있어 번호가 뻔한 제목」을 거르는 쉬움 거름이고 관련성 판정이 아님 — 거른 수를 셈) ⑥ 그 문서의 적격 조가 4 개 이상(오답 보기 셋이 필요).
- **문항**: 질문 `「{metadata.src.법령명_한글}」에서 「{제목}」을(를) 정한 조문은 무엇입니까?`(틀 판 `tmpl-1`), 정답 = 조 열쇠, 오답 3 = 같은 문서의 다른 적격 조 열쇠를 `sha256("distract:<seed>:<doc_id>#<열쇠>#<후보>")` 오름차순 앞 셋, 보기 순서 = `sha256("shuffle:<seed>:<문항 id>:<보기>")` 오름차순(key = 섞기 전 자리 0=정답·1~3=오답 순). `item.answer_not_in_prompt`(정답 문자열이 질문에 있으면 — 제목에 「제N조」가 든 경우) 걸리면 그 항목은 `dropped.answer_in_prompt`.
- `bench`: registry 의 `item` 단위(이 문서·이 열쇠)마다 문항 하나(적격이 아니면 `dropped.unit_not_eligible` — 같은 판정이면 0). `train`: 적격 조 가운데 registry 의 `item` 단위가 **아닌** 것, 그리고 **보존 항목의 오답 보기로 쓰인 조도 뺌**(`dropped.distractor_of_held_out`) — 오답 셋이 모두 학습 레코드의 정답이면 학습한 모델이 「아는 셋을 지우고 남은 하나」로 맞힘(소거 단서, 구현 회차 실측 — fixture 경찰 소관 법령의 평가 5문항이 전부 그 꼴). derive train 은 registry 의 보존 항목마다 bench 와 같은 규칙(같은 seed·같은 sha256 순서)으로 오답 셋을 다시 골라 그 조를 학습에서 뺌 — registry·다른 도구는 바뀌지 않음(D2-0189 ⑧). 법령 원문 자체는 그대로 CPT 에 있음(D2-0125 — 원천 지식). 빠지는 학습 항목은 보존 항목 하나당 최대 3.

### 3.2 판시사항 극성 `holding_polarity`(판례 `precedent`)

- **구간**: 본문의 `## 판시사항` 헤딩 뒤 다음 `## ` 앞까지.
- **항목 분절**(사실표 §2.2 — 한 줄에 「가. …(소극) 나. …(적극)」 다항목): 구간 글을 표지 `\[\d+\]` 와 (한글 음절 뒤가 아닌 자리의) `[가나다라마바사아자차카타파하]\.`(열네 글자 열거 — `[가-하]` 범위는 그 사이 모든 음절을 잡아 넓음, D2-0189 ⑨) 에서 자름 → 항목 순서 k = 1, 2, …(원천 순서). 표지가 없으면 구간 전체가 항목 하나.
- **적격**: 항목(앞뒤 공백 제거) 끝이 `(적극)` 또는 `(소극)`(뒤 마침표·공백 허용)이고 항목 안 극성 표지가 정확히 하나, 표지를 뗀 쟁점 글이 10자 이상.
- **문항**: 질문 `다음 판시사항의 쟁점에 대한 판단은 무엇입니까?\n{쟁점}`(`tmpl-1`), 보기 `["적극", "소극"]`(key 0·1 — 자리는 pbench 가 균형 배치), 정답 = 표지. 쟁점 글에 「적극」·「소극」이 들어 있으면 `dropped.answer_in_prompt`.
- 항목 열쇠 `판시사항#<k>`. `bench`: registry 의 `doc` 단위(시점 분리·묶음 닫기 — `exclude_doc`)인 문서의 적격 항목 전부. `train`: registry 에 없는 문서의 적격 항목 전부(`exclude_doc` 문서는 원문째 학습 밖이므로 그 파생도 밖).
- 클래스 균형은 판 1 에서 하지 않고 셈(`derive.polarity{적극, 소극}` — 원천 전체로는 거의 반반, 사실표 §2.2).

### 3.3 학습 레코드 꼴(`train`)

`messages = [{role: "user", content: <질문> + "\n" + <보기 줄들 "A. …"> + "\n답:"}, {role: "assistant", content: "<문자>. <정답>"}]`, `meta = {source, source_doc_id, unit_key, group_id: "doc:<doc_id>", split: "train", rule_version: "derive-1", qa: {question, answer}}`. 보기 문자 = A·B·C·D 를 섞은 순서대로. 평문화(plain_render)·특수 토큰 없는 렌더는 mix 몫(설계 §6.4 T4).

### 3.4 결정성

입력 문서 id 순 → 문서 안 원천 순서로 항목, 출력은 id 오름차순. 섞기는 §3.1 의 sha256 규칙만(`seed` 파라미터, 기본 0).

## 4. 파라미터(계약 판 1)

`pmodel_derive.params:DeriveParams`(두 명령 공용).

| 이름 | 꼴 | 필수·기본 | 출처 | 뜻 |
|---|---|---|---|---|
| `clean` · `registry` | `{ref, content_id, path}` | 필수 | spine | §2 |
| `tasks` | `[enum article_number·holding_polarity·article_cloze·disposition·cited_article]` | `["article_number", "holding_polarity"]` | 도구 기본값 | 구현 값 = 앞 둘. 문서 doc_kind 에 맞는 과제만 돎 |
| `template` | enum `tmpl-1` | `tmpl-1` | 도구 기본값 | 틀 문구 판 |
| `seed` | int ≥ 0 | 0 | 도구 기본값 | §3.4 |
| `limit` | int ≥ 1 \| null | null | spine | 공통 §A3 |
| `log_level` · `num_workers` | | | — | cache_ignore |

## 5. precheck · postcheck

- precheck: 공통 §A5 + `inputs.registry_same`(§2) · `params.implemented`(tasks) · `rights.evaluate_allowed`(bench)·`rights.train_allowed`(train).
- postcheck `candidates`: types `bench_candidates` checks ∪ requires + `derive.rederive`(입력에서 다시 지어 같은 문항 집합·같은 보기 순서) · `derive.only_registered`(모든 문항의 단위가 registry 에 있음) · `derive.ledger_closure` · `derive.no_absolute_paths` · 공통 셋.
- postcheck `training`: types `training_jsonl` checks ∪ requires(`split.no_registered_units`·`record.lineage` 포함) + `derive.rederive` · `derive.ledger_closure` · `derive.no_absolute_paths` · 공통 셋.

## 6. measures 와 손실 장부

`derive.items{<task>: {candidates, emitted}}`(이 입력에서 돈 과제만 키로 — 돌지 않은 과제는 키 없음) · `derive.polarity{적극, 소극}`(판시사항 극성이 돌지 않으면 **null**) · `derive.article{laws_used, laws_too_few, distractor_excluded}`(조문 번호가 돌지 않으면 null — 0 은 「돌았는데 없음」, D2-0189 ⑨) · `derive.ledger`(단위 = 후보 항목 — `in` = 헤딩·분절로 찾은 항목, `out` = 낸 문항·레코드, `dropped{excluded_upstream, no_title, deleted, duplicate_key, duplicate_title, generic_title, too_few_articles, no_marker, multi_marker, too_short, answer_in_prompt, held_out(train 에서), not_held_out(bench 에서), unit_not_eligible, distractor_of_held_out(train 에서)}`) · 공통 §A3 넷.

## 7. 오류

공통 §A5 + `param_value_not_implemented`(tasks). recovery(`input_invalid` registry 다름) = 「정제(`pmodel run clean`)를 지금 보존 ID 판으로 다시 돌린 뒤 이 단계를 다시 돌립니다」.

## 8. 표본 실행

공통 §A3 — 입력이 표본이면 전부.

## 9. tool.toml 초안

```toml
[tool]
name = "derive"
version = "0.1.0"
contract_version = 1
determinism = "deterministic"
seeded = false
image = "pmodel/data-cpu"
entry = "pmodel_derive.cli:main"
precheck = "pmodel_derive.checks:precheck"
postcheck = "pmodel_derive.checks:postcheck"
params_model = "pmodel_derive.params:DeriveParams"
commands = ["bench", "train"]          # 설계의 --split bench / --split train(D2-0177 ③)
dev_commands = ["postcheck", "toolspec"]
network = false
cache_ignore = ["log_level", "num_workers"]

[run]
protocol = 1

[source]
include = ["tools/derive/src"]

[engines.builtin]
image = "pmodel/data-cpu"

[[consumes]]
type = "clean_text_jsonl"
role = "clean"
required = true
carries_rights = true
action = { bench = "evaluate", train = "train" }   # 명령별 행위(spine 요구 S4 — 구현됨, D2-0189 ⑤). 도구 precheck rights.*_allowed 도 그대로

[[consumes]]
type = "id_registry"
role = "registry"
required = true
carries_rights = false

[[produces]]
type = "bench_candidates"
role = "candidates"
commands = ["bench"]
provenance_class = "derived"
parents = [{ role = "clean", from = "clean", carries_rights = true }, { role = "registry", from = "registry", carries_rights = false }]
postcheck = ["layout.item_shards", "jsonl.parse_utf8", "item.required_fields", "item.id_unique", "item.order_by_id", "text.nfc",
             "item.enums", "item.answer_in_options", "item.answer_not_in_prompt", "item.units_registered",
             "derive.rederive", "derive.only_registered", "derive.ledger_closure", "derive.no_absolute_paths",
             "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[[produces]]
type = "training_jsonl"
role = "training"
commands = ["train"]
provenance_class = "derived"
parents = [{ role = "clean", from = "clean", carries_rights = true }, { role = "registry", from = "registry", carries_rights = false }]
postcheck = ["layout.records_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id", "text.nfc",
             "messages.roles", "split.no_registered_units", "record.lineage",
             "derive.rederive", "derive.ledger_closure", "derive.no_absolute_paths",
             "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[precheck]
items = ["params.outdated", "params.schema", "params.implemented", "inputs.manifest", "inputs.not_sample", "inputs.boundary_recheck",
         "inputs.registry_same", "upstream.revoked", "rights.evaluate_allowed", "rights.train_allowed", "output.dir_writable", "output.by_key"]

[measures]
names = ["derive.items", "derive.polarity", "derive.article", "derive.ledger", "derive.sample", "derive.extrapolated_full",
         "derive.wall_seconds", "derive.peak_rss_mb"]

[errors]   # 공통 §A5 + param_value_not_implemented

[smoke]
max_seconds = 30
network = false
```

## 10. 레시피 배선

블록 「세로 한 줄」의 `derive_bench`(run law·precedent)·`derive_train`(run law·precedent — 처음 이름 `derive`, D2-0194 ②). 행정규칙은 판 1 과제가 없어 run 없음.

## 11. 수용 시험(DV)

| # | 시험 | 음성 대조 |
|---|---|---|
| DV-01 | 헤딩 꼴 변형 넷(붙임·한 칸·두 칸·제목 없음)을 모두 읽고, 제목 없음·삭제·중복 열쇠·중복 제목·범용 제목·적격 4 미만을 사유별로 셈 | — |
| DV-02 | 오답 보기가 같은 법령의 다른 적격 조이고 정답과 겹치지 않음, 같은 seed → 같은 보기 순서 | seed 를 바꾸면 순서가 달라짐 |
| DV-03 | 판시사항 다항목(`가.`·`[1]`) 분절, 표지 둘인 항목 제외, 정답 낱말이 쟁점에 든 항목 제외 | 분절을 끈 구현 → 「가. …(소극) 나. …(적극)」가 한 문항이 되어 `multi_marker` 로 잡힘 |
| DV-04 | **bench 는 보존 단위에서만, train 은 보존 단위 밖에서만** — 두 산출물의 (문서, 열쇠) 집합이 서로소 | registry 에서 단위 하나를 지운 사본으로 돌린 train → 원래 registry 로 `split.no_registered_units` 재검사 실패(VL-03) |
| DV-05 | clean 의 registry 와 다른 registry → `inputs.registry_same` 거부 | — |
| DV-06 | 같은 입력 두 번 → content_id 같음 | — |
| DV-07 | train = deny 원천의 clean 으로 train 명령 → `rights_action_denied`, bench 는 evaluate 가 allow 면 통과 | — |
| DV-08 | **소거 단서 차단**(D2-0189 ⑧): bench 문항의 오답 보기 조가 train 산출물에 정답으로 나오지 않음, `dropped.distractor_of_held_out` = 보존 문항 × 3(겹친 조 제외) | 이 거름을 끈 구현(시험 분기) → fixture 경찰 소관 법령의 평가 문항 오답이 모두 학습 정답이 되어 시험이 잡음 |

## 12. 선행 연구 비교

가장 가까운 것: AdaptLLM(ICLR 2024 — 원문에 정규식 규칙으로 독해 과제를 붙임)·LawInstruct(Findings NAACL 2025)·LBOX OPEN(판결문에서 라벨을 결정적으로). 같은 점: 사람 저작 원천에서 코드로 과제를 지음. 다른 점: 정답을 원천 구조(헤딩·원천 표지)가 고정하고 오답 보기도 코드가 고르며, 평가 쪽과 학습 쪽을 보존 단위로 갈라 같은 규칙으로 짓는다. 주장 범위: 「규칙 파생이 새 방법」은 주장하지 않음(정본 `docs/research/2026-10-22_related-work-by-stage.md` §3).

## 13. 구현 지시(tool-builder)

- 자리 `tools/derive/`, 이미지 data-cpu, 의존 pydantic·zstandard. 명령 `bench`·`train`.
- v1 선독: `dsm/pipeline/stages/s03_augment/_s03lib/derive.py`(오답 보기를 코드가 고르는 방식 — 가져옴; LLM 재서술·제목 휴리스틱 정답 — 버림).
- `article_eligible`·헤딩 정규식은 pbench 와 같은 문안(PB-09). 틀 문구 `tmpl-1` 은 상수.
