# derive — 규칙 파생: 평가 후보(`bench`)·학습 과제(`train`) — 계약 판 1(세로 한 줄 몫)

> **정제 판 2 수용은 H20 단계 D의 계약·도구 판 올림 회차에서 완료합니다(D2-0335).** 사본 13값만으로 수용 조건이 충족된 것은 아닙니다.

> 설계 [`architecture.md`](../design/architecture.md) §4(derive 행)·§5.1·§8, 계획 P4a, 결정 D2-0031(보존분 제외)·D2-0050·D2-0092(원칙 9 — 규칙 파생은 LLM 생성이 아님)·D2-0125(원천 문서는 막지 않음)·D2-0177(이 회차). 공통 규약 [`docs/design/vertical-slice.md`](../design/vertical-slice.md)(「공통 §A…」).
>
> **정본의 갈래**: `tools/derive/tool.toml`(구현됨 — 처음 초안은 §9), types.toml `bench_candidates`·`training_jsonl`. 값은 config — 판 1 은 읽는 config 키가 없음(과제 목록·틀 문구는 계약 판 상수).
>
> **상태(2026-10-23 계약 되돌림 3회차 뒤)**: 계약 판 1 — **구현됨**(`tools/derive/`, 이 문서 끝의 구현 절), 합성 fixture 시험 `tests/vslice/`, 실제 원천 표본 실행(파일럿) 전. 바뀐 결정은 `docs/design/vertical-slice.md` §A12.1·§A12.2.

> **판 2(2026-10-25, H6 앞 정리 회차 — D2-0230·D2-0231, 계약 문안만 — 구현은 다음 회차)**: ① 후보·학습 기록에 **제목 필드**를 따로 실음(§14.1 — 평행 법령 차단 `title_answer` 의 재료) ② **외삽 고정 몫**(§14.2). 판 올림 = 1 → **2**(§14.3 — 산출물 줄이 바뀌므로). 판 1 문안(§1~§13)은 그대로 읽고, 겹치는 곳은 §14 가 이깁니다. 규칙 QA 유형 확장(D2-0213 — H5)은 이 판에 섞지 않음.

> **동결(2026-11-14, D2-0480 ② 의 계약 회차 — 조율자 기록 대기)**: 이 도구는 계약 판 3 에서 멈춥니다. `derive_bench_study` 의 산출을 단계 3 봉인 묶음(`holdout_v01`)이 입력으로 쓰므로 src·tool.toml 을 고치면 봉인 계보가 「낡음」이 됩니다(D2-0475). P4a 학습 과제(아래 「대기 안건」의 학습 쪽 항목 포함)는 새 도구 **`trainset`**(`docs/tools/trainset.md` §1)이 맡고, 조문 번호·판시 극성 두 규칙은 그 도구가 같은 판정으로 따로 구현해 대조 시험으로 묶습니다. 115 쟁점 극성 평가 후보는 봉인판 입력을 바꾸므로 조율자·pbench 안건입니다(trainset.md §1.3 ③).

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

`messages = [{role: "user", content: <질문> + "\n" + <보기 줄들 "A. …"> + "\n답:"}, {role: "assistant", content: "<문자>. <정답>"}]`, `meta = {source, source_doc_id, unit_key, group_id: "doc:<doc_id>", split: "train", rule_version: "derive-1", qa: {question, answer}}`. 보기 문자 = A·B·C·D 를 섞은 순서대로. 평문화(plain_render)·특수 토큰 없는 렌더는 mix 몫(설계 §6.4 T4). **판 2**: 조문 번호 과제의 `qa` 는 `title` 도 가짐(§14.1).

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

`derive.items{<task>: {candidates, emitted}}`(이 입력에서 돈 과제만 키로 — 돌지 않은 과제는 키 없음) · `derive.polarity{적극, 소극}`(판시사항 극성이 돌지 않으면 **null**) · `derive.article{laws_used, laws_too_few, distractor_excluded}`(조문 번호가 돌지 않으면 null — 0 은 「돌았는데 없음」, D2-0189 ⑨) · `derive.ledger`(단위 = 후보 항목 — `in` = 헤딩·분절로 찾은 항목, `out` = 낸 문항·레코드, `dropped{excluded_upstream, no_title, deleted, duplicate_key, duplicate_title, generic_title, too_few_articles, no_marker, multi_marker, too_short, answer_in_prompt, held_out(train 에서), not_held_out(bench 에서), unit_not_eligible, distractor_of_held_out(train 에서)}`) · 공통 §A3 넷. **판 2**: `derive.titles{<task>: {policy, with_title, without_title}}` 가 더해짐(§14.1).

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

**후보 비교 학습 자료 묶기의 임시 우회(D2-0432 ① — 코드 변경 없음)**: 단계 `derive_bench_study`(run `law`·`precedent`)가 `bench` 를 **연구용 보존 목록 `id-registry-study-v0` + 표시 `clean-marks`** 로, 새 출력 이름(`law-bench-candidates-study`·`precedent-bench-candidates-study`)으로 돎. 이 도구는 registry 의 purpose 를 보지 않고 정제 문서의 부모 판과 같은지(`inputs.registry_same`)만 보며, `marks` 는 선택 입력이라(정제 판 2 의 clean 에는 도구가 필수로 요구) 코드 변경이 없다. 새 이름을 쓰는 까닭·조건·닫는 절차는 `docs/tools/mix.md` §17.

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
| DV-09 | **제목 필드(판 2)**: fixture 의 조문 번호 후보마다 `title` 이 있고 질문에 끼운 조문 제목과 글자까지 같음(`ARTICLE_TMPL` 에 넣은 `a.title`), 학습 기록은 `meta.qa.title` 이 같은 값, 판시사항 극성은 후보·기록 모두 키 없음. `derive.titles` 가 과제별 `policy`·`with_title`·`without_title` 을 맞게 셈 | `title` 을 질문 문자열에서 정규식으로 떼어 채우는 구현(시험 분기) 대신 틀 문구 `tmpl-1` 을 바꿔 보기 → 정상 구현은 `title` 이 그대로, 떼어 채우는 구현은 `title` 이 틀린 값이 되어 시험이 잡음 |
| DV-10 | **정책 검사**: `derive.title_policy` — policy 가 `required` 인 과제(조문 번호)는 낸 후보·기록 전부 `title` 이 있음, `none` 인 과제(판시사항 극성)는 전부 없음 | 조문 후보 한 줄에서 `title` 을 지운 산출물 → `derive.title_policy` 실패, 극성 후보에 `title: null` 을 넣은 산출물 → 실패(null·빈 글 거부) |
| DV-11 | **형 검사**: 공유 `typechecks.py` 의 후보·학습 기록 검사가 `title` 이 있으면 비지 않은 NFC 문자열일 것을 요구(빈 글·null·정수·NFD → 실패), `meta.qa.title` 도 같음 | `title: ""`·`title: null`·NFD 제목 후보 각 1 줄 → 각각 `item.required_fields`/`record.required_fields`/`text.nfc` 로 잡힘 |
| DV-12 | **차단 연결(한 쌍)**: derive 판 2 의 `bench` 후보 → pbench `holdout` → 파생 층에 `title_answer` 열쇠가 후보의 조문 수만큼 생기고(`pbench.blocklist` 의 `title_answer` 줄 수 = `derive.titles.article_number.with_title`), 같은 법령으로 지은 `train` 기록은 mix 판 2 에서 그 열쇠에 걸려 빠짐(MX-07). **이 시험은 사슬 시험 — derive·pbench·mix 가 같은 합성 fixture 를 씀** | derive 가 `title` 을 싣지 않는 대역 → 줄 수가 0 이 되어 `title_answer` 줄 수 ≠ `with_title` 로 잡힘(조용한 0 방지) |
| DV-13 | **판 1 과의 관계**: 판 2 후보에서 `title` 키를 뺀 줄이 판 1 후보 줄과 같고, 판 2 학습 기록에서 `meta.qa.title` 을 뺀 줄이 판 1 줄과 같음(문항·보기 순서·id 불변) | 틀·섞기·id 규칙을 건드린 구현 → 두 줄이 갈라져 잡힘 |
| DV-14 | **고정 몫 외삽(§14.2)**: 고정 구간 끝에서 잰 `fixed_seconds`·`fixed_rss_mb` 가 `derive.extrapolated_full` 에 들고, `wall_seconds = fixed + (표본 − fixed) × ratio`, 이어받은 표본이면 `basis.by` = 상류 `by`, 표본 시간보다 작게 나오지 않음, 고정 몫을 안 넘기면 판 1 셈(공통 §A3 판 2) | 고정 몫을 비율에 곱하는 대역(표본 시간 × ratio) → 고정 몫이 큰 fixture(입력 읽기에 `sleep` 을 둔 시험 분기)에서 기대보다 훨씬 커 잡힘 |

## 12. 선행 연구 비교

가장 가까운 것: AdaptLLM(ICLR 2024 — 원문에 정규식 규칙으로 독해 과제를 붙임)·LawInstruct(Findings NAACL 2025)·LBOX OPEN(판결문에서 라벨을 결정적으로). 같은 점: 사람 저작 원천에서 코드로 과제를 지음. 다른 점: 정답을 원천 구조(헤딩·원천 표지)가 고정하고 오답 보기도 코드가 고르며, 평가 쪽과 학습 쪽을 보존 단위로 갈라 같은 규칙으로 짓는다. 주장 범위: 「규칙 파생이 새 방법」은 주장하지 않음(정본 `docs/research/2026-10-22_related-work-by-stage.md` §3).

## 13. 구현 지시(tool-builder)

- 자리 `tools/derive/`, 이미지 data-cpu, 의존 pydantic·zstandard. 명령 `bench`·`train`.
- v1 선독: `dsm/pipeline/stages/s03_augment/_s03lib/derive.py`(오답 보기를 코드가 고르는 방식 — 가져옴; LLM 재서술·제목 휴리스틱 정답 — 버림).
- `article_eligible`·헤딩 정규식은 pbench 와 같은 문안(PB-09). 틀 문구 `tmpl-1` 은 상수.

## 14. 판 2 — 제목 필드와 외삽 고정 몫(2026-10-25, D2-0230·D2-0231)

### 14.1 제목 필드 `title` — 평행 법령 차단의 재료

**왜**: 같은 법령 조문을 평가 문항으로 빼고도 학습에서 그 법령 조문을 「조문 이름 → 번호」꼴이 다른 틀로 가르치면(예: 학습 쪽은 `qa.question` 이 달라짐) 문항 문자열이 달라 `question`·`question_answer` 열쇠(§4.3 pbench)에 안 걸립니다. pbench 는 항목 **제목 + 정답** 의 세 번째 열쇠(`title_answer`, pbench.md §4.3.1)를 이미 짓습니다. 그 열쇠를 지을 **재료**(제목)를 derive 가 후보에, 같은 값을 학습 기록에 싣는 것이 이 절입니다(§A14.1 V2-09).

**과제별 정책 표(판 2 상수 `TITLE_POLICY`)** — 새 과제는 행을 더해야 합니다(행이 없으면 구현은 그 과제를 만들 수 없음 — `param_value_not_implemented` 와 같은 꼴로 거부, 조용히 `none` 으로 두지 않음):

| 과제 | policy | 후보 `title` | 학습 기록 `meta.qa.title` |
|---|---|---|---|
| `article_number` | `required` | 문항 질문에 끼운 그 조문 제목(조문 헤딩 괄호 안 — 앞뒤 공백 제거·NFC, `ARTICLE_TMPL.format(law=…, title=a.title)` 의 `a.title` 과 같은 값). **법령 이름은 들지 않음** | 같은 값 |
| `holding_polarity` | `none` | 키 없음 | 키 없음 |

- **질문 문자열에서 다시 떼어내지 않음** — 짓는 자리(`tasks.article_docs`)에서 `a.title` 을 그대로 `_item`·`_record` 에 넘깁니다(틀이 바뀌면 조용히 0 건이 되는 길을 막음).
- `title` 키는 값이 있는 줄에만 둡니다 — null·빈 글을 쓰지 않음(소비자가 둘 다 받아 주지만 선언은 「있으면 비지 않은 NFC 문자열」, types.toml `bench_candidates.record` 의 `title?`).
- 조문 제목이 없어 빠지는 조(`no_title`)는 §3.1 대로 후보가 되지 않으므로 `required` 인 과제에 제목 없는 줄은 생기지 않습니다(DV-10 이 확인).
- 학습 기록의 `meta.qa` = `{question, answer}`(극성) 또는 `{question, answer, title}`(조문 번호). 선언 `training_jsonl.record` 의 `qa{…}` 에 `title?` 를 더하는 일은 **이 회차가 types.toml 의 그 타입을 건드리지 않으므로 구현 회차(조율자 승인) 몫** — 한 줄 변경안은 `work/team/task-h6-prereq.md` §0.
- `rule_version = derive-1`·`template = tmpl-1` **불변** — 문항을 짓는 규칙·틀은 바뀌지 않고 필드만 늘기 때문(DV-13).
- measure `derive.titles{<task>: {policy, with_title, without_title}}`(이 입력에서 돈 과제만 키 — 돌지 않으면 키 없음, 모두 0 이면 0): 소비자·사람이 「제목이 몇 건 실렸나」를 보는 자리. 과제 표본이 0 건이라 `with_title = 0` 이어도 정책이 `required` 인데 `without_title > 0` 이면 postcheck `derive.title_policy` 실패.
- postcheck 에 `derive.title_policy`(새 이름, 두 produces 모두 — 후보·학습 기록의 줄 단위로 위 표 대조)를 더합니다. 공유 `typechecks.py` 의 `BOUNDARY` 이름은 **늘리지 않음**(`test_boundary_names_match_types_toml` 가 types.toml 의 검사 목록과 같아야 하므로 — 형 검사는 기존 `item.required_fields`·`record.required_fields` 안에 넣음).

### 14.2 외삽 — 고정 몫(V2-04)

공통 §A3 판 2(고정 몫 셈·`by`·재기록 금지)를 따릅니다. 이 도구의 값:

- **`fixed_seconds`** = 도구 `main()` 첫 줄(= `derive.wall_seconds` 의 t0)에서 **입력 읽기 직전**까지(인자 검증·precheck·import 몫). 입력이 표본인 경우(레시피의 보통 경우)는 입력 읽기를 고정에 넣지 않습니다 — 입력은 이미 표본이라 비율을 곱해야 전체 크기가 됩니다. 입력이 표본이 아니면 문서를 읽어 `sample_docs` 로 표본을 고르는 일까지가 고정 몫(그 일은 표본 크기와 무관하게 전체를 한 번 읽음 — 비율을 곱하면 안 됨).
- **`fixed_rss_mb`** = 위 구간 끝의 프로세스 최대 메모리. 입력 문서·보존 단위·파생 기록을 목록으로 보관하므로 `memory_rule = holds_units`를 사용합니다(2026-11-03). 예상 메모리 = `max(표본 peak, fixed_rss_mb + (표본 peak − fixed_rss_mb) × ratio)`. 시간의 고정 몫 셈은 그대로이며, 메모리 환산은 측정치를 바탕으로 한 근사입니다.
- **`by`**: 입력이 표본이면 **상류의 `by`**(`inherited = true` 와 짝 — 비율의 단위를 지금처럼 이 도구가 새로 이름 붙이지 않음), 아니면 ratio 가 세는 **고른 단위**(`"단위"` — 법령키·판례정보일련번호, 공통 §A3 동결 구현 표의 derive 행. 판 1 의 `후보 항목` 은 장부 단위 이름이라 ratio 의 셈과 달랐음). 구현은 공유 `_frame.sample_measures` 에 선택 인자(`by_from_upstream: bool = False`)를 더해 하며, 이 파일은 pbench 와 **바이트가 같은 공유 사본**이라 같은 커밋에서 두 도구 사본을 함께 고칩니다 — 기본값이 꺼짐이라 pbench ids 의 산출 measures 는 그대로이고, pbench holdout 만 호출에서 켭니다(pbench.md §10 `by` 항목, PB-24). 두 도구 모두 산출물 내용·content_id 는 불변(소스 digest 만 바뀜)이고 PB-16~22 는 그대로 통과해야 합니다.
- **표본 시간**은 `derive.wall_seconds` 그대로(사후 검사 앞까지 — 사후 검사의 다시 짓기는 안 셈. 전체 규모에서 사후 검사가 다시 짓기만큼 더 걸리는 한계는 공통 §A3 판 2 「알려진 한계」).
- 값을 넘기는 곳: `cli._run` 의 `F.sample_measures(…)` 호출(지금 고정 인자 없음) — 입력 읽기 직전에 `time.monotonic()` 과 최대 메모리를 한 번 재서 넘깁니다. 고르는 쪽(`tasks.sample_docs`)은 바뀌지 않음.
- 판 1 대비 효과: 입력이 표본인 경우 `derive.wall_seconds` 가 작아(0.05~0.34 초, ㉠ 파일럿 measures) 고정 몫이 곧 표본 시간에 가깝고 외삽 시간은 고정 몫 + 작은 기울기로 줄어듦 — derive 의 추정(115~329 초)은 원래 작아서 결정에 영향이 적고, 이 절은 **공통 셈을 다섯 도구가 같게 하려는 것**(§A14.1 V2-04).

### 14.3 판 올림과 tool.toml 갱신안

- `contract_version` **1 → 2**. 이유: 후보 줄에 `title`·학습 기록 `meta.qa` 에 `title` 이 더해져 **산출물 바이트가 바뀌므로**(content_id 가 한 번 바뀜 — 표본 산출물뿐이라 허용). 외삽 고정 몫 부분만이라면 measures 만 바뀌어 판을 올리지 않아도 됨(measures.json 은 content_id 에서 빠짐) — 올리는 까닭은 제목 필드 하나입니다.
- `[measures].names` 에 `derive.titles` 추가(맨 뒤).
- `[produces.candidates].postcheck`·`[produces.training].postcheck` 에 `derive.title_policy` 추가(`derive.rederive` 옆 — tool.toml 의 postcheck 이름 목록).
- `tool.toml` 의 `contract_version` 과 코드 상수 `CONTRACT_VERSION` 을 같은 커밋에서 올립니다(`test_contract_version_matches_code_constant`).
- 고치지 않는 것: content_id 규칙, `resolved_config` 본문 규칙, 저장 규칙 판 7, `derivation_key` 성분, `run_key` 성분, 소스 digest 규칙(하나도 안 건드림 — 바뀌는 것은 도구 코드·`contract_version` 뿐).

### 14.4 구현 지시(다음 회차 tool-builder — 코드는 이 회차에 쓰지 않음)

| 자리 | 바꿀 곳 |
|---|---|
| `tools/derive/src/pmodel_derive/tasks.py` | 상수 `TITLE_POLICY`(위 표). `_item`·`_record` 에 선택 인자 `title: str \| None = None`(있으면 후보 줄 `title`, 학습 기록 `meta.qa.title`). `article_docs` 가 `a.title` 을 넘김. `Out` 에 `titles: Counter`(과제 × with/without)와 `measures()` 의 `derive.titles`. |
| `tools/derive/src/pmodel_derive/typechecks.py`(**공유 사본**) | `_check_items` 의 `title` 형 검사(있으면 비지 않은 str, NFC), `_check_training` 의 `meta.qa.title` 형 검사. `CAND_KEYS` 는 그대로(부분집합 검사라 선택 키는 통과). `DERIVED_KINDS` 는 이미 세 값 — 바꾸지 않음. pbench 사본도 같은 커밋. |
| `tools/derive/src/pmodel_derive/_frame.py`(**공유 사본**) | `sample_measures(…, by_from_upstream=False)` — 켜면 `inherited` 일 때 `basis.by` 를 상류 `extrapolated_full.basis.by`(최대 ratio 를 낸 입력의 것)로. pbench 사본도 같은 커밋. |
| `tools/derive/src/pmodel_derive/checks.py` | `post` 에 `derive.title_policy`. |
| `tools/derive/src/pmodel_derive/cli.py` | `_run`: 입력 읽기 직전의 시각·메모리를 재서 `sample_measures` 에 `fixed_seconds`·`fixed_rss_mb`·`by_from_upstream=True`, `by` 는 입력이 표본이 아닐 때만 `"단위"`. |
| `tools/derive/src/pmodel_derive/meaning.py`·`__init__.py`·`tools/derive/tool.toml` | `derive.titles` 뜻 문구(이름 목록은 meaning 에서 나옴), `CONTRACT_VERSION = 2`, `contract_version = 2`. |
| 시험 | `tools/derive/tests/` 에 DV-09~DV-14 와 이 표의 음성 대조. |

**순서 제약**: derive 판 2 는 mix 판 2(mix.md §13)보다 **나중이거나 같은 커밋**이어야 합니다(pbench.md §4.3.1 순서 제약 ②). derive 판 2 의 후보가 먼저 들어가면 판 1 mix 가 `title_answer` 줄이 든 차단목록을 거부합니다.

## 대기 안건(다음 판 — 계약 미작성)

- **115 쟁점 극성 평가 후보 `issue_polarity`(pbench 판 6 의 채점형 묶음 재료 — `docs/tools/pbench.md` §20.3 ①·§20.17 회차 D, 열린 결정 Q2-165)**: 지금 이 과제의 생산자가 없음(채점형 2과제 중 조문 번호만 `bench` 가 냄). 자리 추천 = derive `bench` 의 새 과제 — 입력에 qa_jsonl 역할 `qa`(`aihub-115-qa`, 하위 `issue_qa`)를 더하고, **연구용 보존 목록(`id-registry-study-v0`)이 `case_reserve` 로 떼어 둔 기록만** 평가 후보로(학습 쪽 기록은 `train` 의 115 통합 과제 몫). 정답 = 원천이 적어 둔 긍정·부정 필드(질문·답 글에서 극성을 추정하지 않음 — v1 교훈, 판정자는 원천 필드), 꼴 = 2지 choice(보기 순서는 결정적 섞기 — §3.4), 근거 발췌는 질문에 싣지 않음(`answer_key_not_in_prompt`). 문항 수: 1차 몫 `holdout.qa_reserve.aihub_115.target_items`(1,500) 가운데 적격분이 `holdout.min_items_per_task`(1,000)에 닿는지는 표본 실행이 셈(빠듯하면 Q2-165 로 되돌림). 레시피는 새 단계 `derive_bench_issue`(기존 `derive_bench_study` 에 run 을 더하지 않음). 판: derive 판 4(새 입력 역할·새 과제 — 기존 두 과제 산출 바이트 불변이면 `[compat]` 으로 기존 run 「끝남(호환)」). Q2-165 에서 「채점형 115 과제를 두지 않음」이 고르면 이 안건은 닫힘.
- **연구용 보존 목록 + 표시를 받는 학습 과제 run**(본 학습 mix 의 전제 — mix.md §18.4): `derive_train` 의 지금 run 은 배선 판 v0 를 받음 → 연구용 v0 + `clean-marks` 를 받는 새 단계(`derive_bench_study` 와 같은 꼴, 출력 새 이름). 회차 D.

- **판례 분석 원천(115) 쟁점 근거 요약**(사람 결정 D2-0284 ②): 학습 기록·QA 렌더에 근거 요약을 실을 때 혼합 단계가 분량에서 뺄 수 있게 그 몫을 표시(필드 이름은 이 판 계약에서) — `docs/tools/ingest.md` §22.6, mix.md 대기 안건과 짝.

### H20 정제 표 수 경계 계약

정제 판 2 측정값 prep.tables_by_outcome_tables가 있으면 box_kept는 0 이상 정수여야 하고 실제 남은 괘선 표 블록 수와 정확히 같아야 합니다. 누락·음수·다른 값은 table.box_normalized로 거부합니다. 판 1의 prep.box_tables.kept도 계속 받습니다. 판 1은 기존 규칙을 유지합니다. pbench는 A1에서 기준 판으로 복구했으므로 이 수용은 H20 D의 판 올림과 함께 적용합니다. derive·mix도 사본만으로 판 2 수용 완료로 보지 않으며 D에서 marks·속성과 함께 정합합니다.


### H20 D 계약 판 3 — 정제 판 2 표시 겹 수용

입력 역할 `marks`는 `clean_marks` 제어 입력이다(권리 비전달). prep 계약 판 2 clean을 받으면 필수이며, 판 1 입력은 기본 없음으로 기존 params·parents 및 내용 바이트를 보존한다. marks.header의 inputs가 실제 clean content_id를 포함해야 한다. 잘못된 표시·범위·사이드카 정렬은 input_invalid다.

train 입력 view에서 중복 비대표·of_reserved·평가 item/item_answer·reserved_doc를 제외하고, 평가 passage·table_digit_low·form_table·table_excluded·overlap_page·spacing_fail_page 및 생산자 page_roles_mark의 쪽 구간 합집합을 제거한다. bench의 보존 문서는 train 누출차단과 분리한다. 원본 artifact는 바꾸지 않는다. 위 view를 실제 생성기와 독립 postcheck 재파생이 함께 사용한다. 제외 합계는 기존 excluded_upstream에 포함하고 상세는 정체성 밖 `logs/prep_view.json`에 남긴다.

page_digit_low는 기본 보존(D2-0323⑫), ad/ad_strong은 임시 문턱의 사람 확인 전 관측만(D2-0270·0323④), think는 유지(D2-0323⑩), court_masked도 보존한다. surrogate는 기본 보존이다.

현재 derive는 clean 문서의 두 과제만 만들며 raw QA 입력 경로가 없다. record policy helper는 item/item_answer·hygiene_fail·미대체 mask_tag를 제외하고 labeler_instruction의 prompt.instruction만 제거한다. QA passage는 답 구간 좌표를 보존하려고 해당 기록을 제외한다. 이 함수의 시험을 QA ingestion 완료로 간주하지 않는다. 향후 답 구간은 ingest 원문 context로 해석해야 하며 바뀐 clean context에 원좌표를 적용하지 않는다.

새 판/소스는 기존 run_key를 바꾼다. 키 정의를 변경하지 않는다. legacy 내용·params 호환 시험과 키 변화는 별도로 보고한다. 새 출력 규칙 전체에 대한 compatible_from은 선언하지 않는다.

### H21 정제 표시 수용 (2026-11-04)

정제의 새 `hygiene_mark`는 관측만 하고 `hygiene_fail`은 계속 학습 제외한다. `missing_answer`·`link_list`·`unpaired_title`·`code_damage`가 있는데 fail이 없으면 거부한다. 옛 fail(공백·기호 포함)의 뜻은 그대로 유지한다. 문서의 `pmodel__prep__figure_excluded`는 다른 제외 구간과 합친 학습 뷰에서만 제거하고 원본은 보존한다. derive와 mix의 prepview 사본은 바이트 동일. 근거와 검증 범위는 prep.md §17.29 및 work/prep-v2/h21/REPORT.md.
