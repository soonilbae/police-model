# qagen — CPT 재료용 문답 생성(모델은 질문 문장만, 정답·오답은 코드) — 계약 판 1(문안만, 구현 전)

> **상태(2026-11-11)**: 계약 판 1 **문안만** — 코드·`tools/qagen/tool.toml`·레시피 단계·types.toml·gates.toml 은 아직 없음. 공통 규약 = [`docs/design/generation-common.md`](../design/generation-common.md)(「생성 공통 §G…」: 조각·단위 상태·요청 열쇠·엔진·모델·출력 쪽 오염·감사·타입·게이트·원격·**운영자 명령 순서표 §G12**). 다르게쓰기 계약 [`rephrase.md`](rephrase.md) 와 **서로 독립**(D2-0436 ① — 입출력·파라미터·검사·판 올림이 따로, 서로의 산출을 읽지 않음).
>
> **근거**: D2-0436 ②(CPT 용 QA 는 SFT·벤치 QA 와 목표가 다름) · D2-0437 ①~⑧(특히 ⑥ 답 꼴 파일럿 비교·⑦ 생략 가능·⑧ derive 경계·BM25 역검색·문맥 귀속 금지·덮지 못한 사실 우선) · D2-0438 ②(잇는 단위 = 조각) · D2-0213(시작 유형 세트·몫 상한·모델은 질문만) · D2-0132 ③④(생성 문항 규칙·정답 감사) · D2-0129·D2-0153(연 자리 — 경찰 소관 법령 문항·매뉴얼/교재/KCI 문항) · D2-0214 ②(평가 근접 중복은 학습 쪽에서 버림) · D2-0094 ①(평가 문항을 만들지 않음 — `bench` 없음). 조사 `docs/research/2026-11-11_cpt-qa-generation-deep-review.md`·`2026-10-24_cpt-qa-type-design.md`, 설계 `docs/data/2026-10-22_police-statute-qa-generation.md`·`2026-10-22_domain-doc-qa-generation.md`.
>
> **이름**: `qagen`(문답 생성). 「CPT 용」은 이름이 아니라 **산출 꼴의 계약**(§3 — 채팅 틀 없음·짧은 답·정답 엄밀)으로 지킴 — derive 가 쓰임(평가 후보·학습)을 명령으로 가르듯. `cptqa` 도 견줬으나 SFT·RL 용 생성 문항(D2-0153 uses)은 D2-0266 ⓪ 대로 다른 독립 도구가 맡으므로 이름 충돌이 없고, 도구 이름에 쓰임을 넣는 관례가 없어 짧은 쪽을 둠.

## 1. CPT 용 QA 가 SFT·벤치 QA 와 다른 점 — 이 계약이 반영한 것(D2-0436 ②, 조사 §2)

| 차원 | CPT 재료 QA(이 도구) | 반영한 자리 |
|---|---|---|
| 목표 | 원문 지식을 파라미터에 넣고 꺼내는 길 — **사실 덮음**이 목표(「좋은 것만 조금」의 SFT 원리를 들여오지 않음) | §4 덮지 못한 사실 우선 배정 · 조각당 자리 상한 |
| 틀 | 일반 글. **채팅 틀·시스템 문구 없음**. 렌더 틀은 mix 가 여러 개 돌려 씀 | §3 레코드 — `messages` 는 구조 칸일 뿐, mix 평문 렌더(D2-0052) |
| 답 | **짧은 원문 구절**(≤ 30자 — 계약 상수 `ANSWER_MAX_CHARS`), 모델이 쓴 설명 없음. 「구절 + 그 구절이 든 원문 문장」 꼴과 파일럿 비교(D2-0437 ⑥) — 두 꼴을 레코드에 모두 실어 **다시 생성하지 않고** mix 가 고름 | §3 `answer.span`·`answer.sentence` |
| 정답 엄밀성 | SFT 이상 — 감사 오류 ≤ 2%(2단계 판정식) | §G8 |
| 다양성 | 같은 사실을 **여러 질문**으로(나올 때마다 다른 문항 — D2-0212 ②), 질문 틀(지시문) 여러 개 결정적 순환 | §4.3 |
| 검증 | 전수 기계 검사 + 다른 계열 왕복 + 감사 200(2단계) | §5 |
| 오염 | 평가와 같은 꼴·같은 문항이 학습에 → 몫 상한·출력 쪽 대조 | §5·§G7·§G1 ④ |
| 평가 문항 | **만들지 않음**(`bench` 명령 없음) | §2 |

## 2. 입력과 출력

| 명령 | 소비(역할: 타입) | 산출(역할: 타입) |
|---|---|---|
| `generate` | `chunks`: source_chunks(원천 하나, 권리 전달, action `train`) · `registry`: id_registry · `blocklist`: blocklist · `eval_index`: ngram_index(선택 — §G7) · `covered`: training_jsonl(derive `train` 산출 — **선택**, 같은 원천. 덮음 표지의 재료 §4.1; 없으면 덮음 없음으로 보고 measure `qagen.coverage.derive_input = null`) · `generator`: model_receipt · `crosscheck`: model_receipt(다른 계열 — 왕복 검사) · `reuse`: generation_units(선택) · `audit`: gen_audit(scope all 에서 필수) | `items`: synthetic_jsonl(채택분만) · `units`: generation_units(조각·문항 자리 전부) |
| `sheet` · `audit` | rephrase.md §2 와 같은 꼴(원천 고정 역할 — S-G5) | `sheet`: audit_sheet · `audit`: gen_audit |

- 감사 대상의 뜻 = **정답 정확성**(질문이 그 원문 구절을 정답으로 갖는가 · 답이 하나인가 · 질문이 원문의 조건을 바꿔 묻지 않는가). 보정용 망친 표본 = 정답 조문 바꿈·수치 바꿈·극성 뒤집음(config `synth.run_guards`).
- 원천 범위: 연 자리 = 경찰 소관 법령(D2-0129 — 대상 법령은 소관 부처 필드로 고름, 제목으로 고르지 않음) · 매뉴얼·교재·KCI(D2-0153) · 판례(D2-0213 — 판결요지·판단 부분만, 사실관계의 당사자 세부 금지). config `qagen.sources`(제안 — 지금 `synth.open_slots`·`synth.domain_doc_qa.sources` 를 읽어 만든 목록과 같아야 함, precheck `scope.open_slot`).

## 3. 문항 레코드(`synthetic_jsonl` — is_a training_jsonl, 타입 추가안 §G9.3)

```
{id: "<form>:<source_doc_id>:<unit_id>@<answer_start>-<answer_end>",
 task_name: "qagen.<form>",
 messages: [{role: user, content: <질문>(+ 보기 줄들)}, {role: assistant, content: <정답 구절>}],
 meta: {source, source_doc_id, unit_key: "<unit_id>@<s>-<e>", group_id: "doc:<doc_id>", split: "train", rule_version: "qagen-1",
        qa: {question, answer},                                   # mix 의 차단목록 대조 재료(derive 와 같은 칸)
        gen: {unit_id, chunk_sha256, form, slot_rule, answer: {span, start, end, sentence, sentence_start, sentence_end},
              options?: [{text, key}], truth?: bool, swap?: {from, to},
              generator{…}, engine{…}, prompt{id, sha256}, sampling, seed, request_key,
              checks{<검사 id>: pass|skip}, crosscheck{model, answer, match}, bm25{rank, k}, flags[], eval_refs[]}}}
```

- id 는 원천 문서·조각·답 구간에서 파생(순번 없음) — 같은 조각·같은 답 구간에서 문항이 둘 나오지 않음(§4.2 중복 규칙). `start`·`end` = 조각 글 안 코드포인트(조각은 `source_chunks` 레코드 글 — 좌표의 바탕 글 해시 = `chunk_sha256`).
- `messages` 는 training_jsonl 꼴을 맞추는 구조 칸. **CPT 에 들어가는 글은 mix 가 `meta.qa`·`gen.answer` 로 평문 틀을 렌더**(특수 토큰 없음). 답 꼴(구절만 / 구절 + 원문 문장)은 mix 의 렌더 갈래.

## 4. 규칙

### 4.1 답 자리(slot) 먼저 — 코드가 정답 구간을 고름

1. **후보 추출(결정적, `qakit` — §G1)**, 꼴별: 수치·기간·금액 + 단위 · 「수치 + 경계어」 짝 · 주체(「…은/는 … 할 수 있다/하여야 한다」의 주어 구) · 정의 용어(「"…"이란 …을 말한다」) · 호 목록(요건·예외 나열 — 목록이 조각 안에서 닫힐 때만) · 판례 판결요지의 결론 구절. 답 ≤ `ANSWER_MAX_CHARS`(30자).
2. **덮음 빼기**(D2-0437 ⑧ — 규칙 QA 가 덮지 못한 사실 우선): `covered`(derive 학습 산출)의 `meta.qa.answer` 를 같은 원천 문서의 조각 글에서 찾아(정규화 `norm-1` 문자열 일치) 그 구간을 「덮음」으로 표시. 덮인 후보는 **뒤로 미룸**(버리지 않음 — 자리가 남을 때만 씀) · 같은 (원천 문서, 답 구간)은 내지 않음(교차 중복 — §G1 ⑤).
3. **배정**: 조각마다 자리 상한 `synth.domain_doc_qa.max_items_per_chunk`(3 — 기존 키, 법령 문항도 같은 값으로 읽음 — 장부 기록 후보). 덮지 않은 후보를 꼴 순환(꼴 목록을 `sha256("slot:<seed>:<unit_id>:<꼴>")` 순)으로 먼저 채움. 자리가 하나도 없으면 조각 상태 `skipped(no_slot)`, 후보가 모두 덮였으면 `skipped(covered)`.
4. 꼴(`forms` — D2-0213 시작 세트 중 **모델이 질문을 쓰는 것**): `span_question`(구절이 답인 질문 — M1) · `truefalse`(참거짓 — 모델은 참 진술 한 문장을 쓰고 거짓은 코드가 값을 바꿈 — M3) · `mcq4`(4지 — 모델은 질문만, 보기는 같은 문서·같은 꼴 값에서 코드 — M4) · `value_question`(수치·기간·주체 — M5) · `list_question`(요건 나열 — 답 = 원문 호 목록 전부, M7). 원천별 허용 꼴 = D2-0213 표(법령 = 경찰 소관만 M3·M5·M7, 판례 = M1·M3, 매뉴얼 = M1·M3·M4·M5·M7, 교재 = M1·M3·M4·M7, KCI = M1·M3). **빈칸**(원문 문장 그대로에 빈칸)은 틀이 쓰므로 derive 몫(§G1 ①). 절차 순서(뺌 — D2-0213)·모델 추론형(상황→조문·두 곳 비교·한 원문 2-hop — 시작 몫 0, Q2-122 ①)은 구현 값에 없음.

### 4.2 질문 생성 — 모델은 질문 문장만

- 요청 = 조각 글 + 표시한 답 구간 + 꼴 + 지시문(프롬프트 판 `qg-1`, 꼴마다 질문 틀 3~5개를 `sha256("tmpl:<seed>:<slot id>")` 로 결정적 순환). 모델 출력 = 질문 한 문장(참거짓은 진술 한 문장). 모델이 답·보기·설명을 덧붙이면 걷고(정리 규칙), 정답은 언제나 **코드가 원문에서 자른 구간**.
- 정답 꼴 둘을 함께 실음: `answer.span`(구절) · `answer.sentence`(그 구절이 든 원문 문장 — 문장 경계는 `qakit` 의 결정적 규칙). 둘 다 원문 그대로 — 모델이 쓴 글 없음(D2-0437 ⑥).
- 참거짓의 거짓: 답 구간의 값을 같은 문서·같은 꼴의 다른 값으로 바꿈, **바꾼 값이 조각 글(근거)에 이미 있으면 버림**(`synth.qa_generation_rules.reject_swap_value_in_evidence`), 참·거짓 몫은 `sha256` 로 반반 배정·기록. 객관식 보기 = derive 의 오답 규칙과 같은 꼴(`qakit`)·숫자 표기 원문 맞춤(`normalize_number_format`).

### 4.3 다양성

같은 답 자리에 질문 하나(판 1). 「나올 때마다 다른 문항」(D2-0212 ②)은 조각마다 서로 다른 답 자리 여럿(≤3)과 derive 문항이 함께 이루는 풀에서 mix 가 고름. 같은 자리에 질문을 여럿 내는 갈래는 파일럿 측정(풀 부족률) 뒤 다음 판.

## 5. 검사 — 하나라도 실패하면 그 문항 버림(`check_failed`, 이유 = 검사 id)

| 검사 id | 뜻 |
|---|---|
| `qg.span_in_source` | 정답 구간이 조각 글의 그 좌표에 그대로 있음(postcheck 가 다시 셈) |
| `qg.answer_not_in_question` | 정답 문자열(정규화)이 질문에 없음 · 질문이 근거 문장을 길게 베끼지 않음(질문–근거 문장 글자 겹침은 measure — 문턱은 파일럿 분포 뒤 조율자 제안, 판 1 은 기록만) |
| `qg.self_contained` | 혼자 서는 질문 — 법령 문항은 법령 이름 포함(「제N조…」만으로 묻지 않음), 이름 없는 사건의 금액·날짜·인물 금지(`synth.qa_generation_rules.self_contained_question`) |
| `qg.no_context_attribution` | 문맥 귀속 표현 금지 — 닫힌 목록 `CONTEXT_PHRASES_V1`(「이 글에 따르면」「위 자료」「본문에서」「이 사건」「제시문」 등, 계약 상수 — WRAP++ 금지 규칙의 한국어판) |
| `qg.no_metadata_question` | 서지 질문 금지 — 개정·신설·시행·공포일, 사건번호, 죄명(`forbid_metadata_questions`) |
| `qg.fact_preserve` | 질문·진술이 근거 문장의 조건을 바꾸지 않음 — 공용 `factcheck` 의 숫자·「수치 + 경계어」 짝·양태·극성·단서(질문은 모델 글이므로). 「…하거나」↔「…하고」 접속어 바뀜은 판 1 에서 기록만(재배열 오탐 — D2-0132 감사 반영 「및·또는은 기록만」과 같음) |
| `qg.no_new_entities` | 질문에 원문에 없는 수·조문·법령 이름·사람 이름 꼴 없음(가공 인명 규칙 D2-0266 ⑥) |
| `qg.bm25_retrieve` | **역검색 답 가능성**(D2-0437 ⑧ — PAQ 「전역 거르기」의 결정적 꼴): 질문 글만으로 이 실행 입력 조각 전체의 BM25 색인(글자 2-그램, 계약 상수 k1·b)을 찾아 근거 조각이 상위 `bm25_k` 안. **판 1 은 `bm25_k = null` — 순위를 재 기록만 하고 버리지 않음**, k 는 원격 파일럿 분포 뒤 조율자가 정함(설계 범위 — 조사 §4 끝) |
| `qg.crosscheck` | **왕복**: 다른 계열 모델이 조각 글 + 질문(객관식은 보기도)으로 답함(프롬프트 판 `qx-1`, 시드 기록) → 정규화 뒤 코드 정답과 일치(구절 꼴은 포함 관계 허용 규칙 — 계약 상수). 대상 몫 `crosscheck_share`(Q2-159) |
| `qg.refusal` · `qg.empty_form` | 거절·빈 양식·질문 되풀이 탐지(`synth.refusal_detector`) |
| `qg.eval_match` · `qg.eval_similar` | 출력 쪽 오염(§G7) — 질문 + 정답 + 보기를 평가 기출 줄기 + 정렬 보기와 대조, 같음 버림 · 닮음 표지 |
| `qg.dedup` | 같은 실행 안 질문 근접 중복(글자 5-그램 MinHash — prep 함수 사본, pbench §18.11 선례) — 하나만 남김 |

## 6. 유형 몫 상한 — 셈의 자리

- 상한(D2-0213): 한 유형 ≤ 25% · 판정 과제와 같은 꼴 ≤ 15%(법령 객관식이 조문 번호 4지와 같은 꼴이면 함께 셈) · 구조 2-hop 합 ≤ 15% · 모델 생성 ≤ 30% — **두 도구(derive + qagen) 합, 원천 갈래별 풀 안**(§G1 ④). 셈 단위(건수/토큰)는 Q2-158.
- **강제는 mix**(붙일 문항을 고를 때 — mix 다음 판 안건). qagen 은 `covered` 입력의 derive 문항 수와 자기 채택 수로 미리 셈한 `qagen.share_projection{<원천>: {<꼴>: share}, model_generated_share}` 를 내고, 상한을 넘을 것 같으면 알림 게이트(advisory)만. 그래서 qagen 은 상한 때문에 문항을 버리지 않음(재료를 잃지 않게 — 넘친 몫은 mix 가 덜 고름).

## 7. 파라미터(계약 판 1, `pmodel_qagen.params:QagenParams`)

rephrase.md §4 와 같은 칸(`scope`·`pilot_chunks`·`generator`·`sampling`·`max_attempts`·`seed`·`engine`·`limit`·cache_ignore) + `crosscheck`(모델 — config `qagen.crosscheck_model`) · `forms`(원천별 허용 꼴 — config `qagen.forms.<원천>`, 구현 값 = §4.1 ④) · `max_items_per_chunk`(config `synth.domain_doc_qa.max_items_per_chunk`) · `bm25_k`(config `qagen.bm25_k`, null) · `crosscheck_share`(config `qagen.crosscheck_share`) · `qa_rules`(config `synth.qa_generation_rules` 통째) · `fact_checks`·`boundary_terms`(config `synth.*`).

## 8. precheck · postcheck · measures · 오류

- precheck: rephrase.md §5 와 같은 꼴(`judge.family_differs` 대신 `crosscheck.family_differs`, `params.style_allowed` 대신 `params.forms_allowed`) + `inputs.covered_same_source`(covered 의 원천·registry 판이 chunks 와 같음) · `scope.open_slot`(원천이 연 자리 안).
- postcheck `items`: types `synthetic_jsonl` checks ∪ requires(상속 `split.no_registered_units`·`record.lineage` + `gen.unit_lineage`·`gen.no_held_out`) + `qg.recheck`(결정적 검사 재실행 — 왕복 검사는 기록 대조만) · `qg.span_recompute` · `qg.no_cross_duplicate`(covered 와 같은 (문서, 답 구간) 0) · `qagen.ledger_closure` · `qagen.no_absolute_paths` · 공통 셋.
- measures: `qagen.status`(조각) · `qagen.slot_status`(문항 자리 — 같은 닫힌 목록) · `qagen.status_pct` · `qagen.checks{<id>: {run, failed}}` · `qagen.by_form{<꼴>: {slots, accepted}}` · `qagen.coverage{candidates, covered_by_derive, uncovered_used, derive_input}` · `qagen.bm25{rank_p50, rank_p90, within{1, 5, 10, 20}}` · `qagen.crosscheck{sampled, match}` · `qagen.question_evidence_overlap{p50, p90}` · `qagen.truth_balance{true, false}` · `qagen.share_projection` · `qagen.eval{…}`·`qagen.held_out_overlap{…}`·`qagen.held_out_overlap_total` · `qagen.requests` · `qagen.tokens` · `qagen.gpu_seconds_per_accepted_mtok` · `qagen.by_family` · `qagen.ledger`(단위 = 문항 자리; 보존식 `in = 자리 수 = out + Σ dropped`) · 감사 measures(rephrase.md §6 과 같은 이름 꼴, 접두 `qagen.`) · 공통 §A3 넷.
- 오류: rephrase.md §7 표와 같은 이름(접두 없음 — 도구별 [errors]) + `forms_not_open`(config — 「이 원천은 생성 연 자리가 아닙니다(`synth.open_slots`) — 열려면 사람 결정을 먼저」) · `covered_mismatch`(input — 「derive 학습 산출의 원천·보존 ID 판이 조각과 다릅니다 — `pmodel run derive_train` 을 같은 정제 산출로 다시 돌린 뒤」).

## 9. tool.toml 초안(rephrase.md §9 와 다른 곳만)

```toml
[tool]
name = "qagen"
version = "0.1.0"
contract_version = 1
determinism = "nondeterministic"
seeded = true
image = "pmodel/vllm"
entry = "pmodel_qagen.cli:main"
precheck = "pmodel_qagen.checks:precheck"
postcheck = "pmodel_qagen.checks:postcheck"
params_model = "pmodel_qagen.params:QagenParams"
commands = ["generate", "sheet", "audit"]        # bench 없음 — 평가 문항을 만들지 않음(D2-0094 ①)
dev_commands = ["postcheck", "toolspec"]
network = false
cache_ignore = ["log_level", "num_workers", "engine_batch"]

[source]
include = ["tools/qagen/src"]

[[consumes]]                     # rephrase 와 다른 역할 둘
type = "training_jsonl"
role = "covered"
commands = ["generate"]
required = false
carries_rights = false          # 덮음 표지만 읽음 — 문항 글을 산출에 옮기지 않음
[[consumes]]
type = "model_receipt"
role = "crosscheck"
commands = ["generate"]
required = true
carries_rights = false
# chunks·registry·blocklist·eval_index·generator·reuse·audit·sheet 쪽 역할은 rephrase.md §9 와 같음

[[produces]]
type = "synthetic_jsonl"
role = "items"
commands = ["generate"]
provenance_class = "synthetic"
postcheck = ["layout.records_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id", "text.nfc",
             "messages.roles", "split.no_registered_units", "record.lineage", "gen.fields", "gen.unit_lineage", "gen.no_held_out",
             "qg.recheck", "qg.span_recompute", "qg.no_cross_duplicate", "qagen.ledger_closure", "qagen.no_absolute_paths",
             "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]
# units·sheet·audit 산출은 rephrase.md §9 와 같은 꼴(접두 qagen.)

[precheck]
items = ["params.outdated", "params.schema", "params.implemented", "params.forms_allowed", "inputs.manifest", "inputs.not_sample",
         "inputs.boundary_recheck", "inputs.chunks_lineage", "inputs.covered_same_source", "upstream.revoked", "rights.train_allowed",
         "scope.open_slot", "generator.receipt_matches", "generator.files_present", "generator.license_allowed", "crosscheck.family_differs",
         "audit.passed", "audit.same_setup", "audit.forbidden_in_pilot", "reuse.same_tool", "engine.available",
         "sheet.stage_matches", "judgments.complete", "output.dir_writable", "output.by_key"]
```

`[compat]`: 없음 — 판 1.

## 10. 레시피 배선(초안)·운영자 순서

단계 `qagen_pilot`(each_model) · `qagen_sheet`·`qagen_audit`·`qagen_sheet2`·`qagen_audit2` · `qagen`(대량, 원천마다 — `covered` = 같은 원천의 `derive_train` 산출) · `qagen_retry`. 순서는 생성 공통 §G12(rephrase 와 같은 줄, 서로 기다리지 않음 — 두 도구는 같은 조각 산출만 공유).

## 11. 수용 시험(QG — 번호는 구현 회차가 확정)

| # | 시험 | 음성 대조 |
|---|---|---|
| QG-01 | 정답은 언제나 조각 글의 코드 구간 — fake 엔진이 답을 질문 뒤에 덧붙여도 산출 정답 = 원문 구간 | 모델 출력의 답을 쓰는 대역 → `qg.span_recompute` 실패 |
| QG-02 | 덮음 빼기: covered 의 정답 구간과 같은 (문서, 구간) 문항 0, 덮지 않은 후보가 먼저 배정 | 덮음을 끈 대역 → `qg.no_cross_duplicate` 실패 |
| QG-03 | 문맥 귀속 표현·서지 질문·법령 이름 없는 법령 질문 → 각 사유로 버림 | 목록을 비운 대역 → 「이 글에 따르면」 질문이 남아 잡힘 |
| QG-04 | 참거짓: 바꾼 값이 근거에 있으면 버림, 참·거짓 반반 기록 | — |
| QG-05 | BM25: `bm25_k = null` 이면 순위만 기록하고 버리지 않음, k 를 주면 그 밖은 버림 | null 을 0 으로 읽는 대역 → 전부 버려 잡힘 |
| QG-06 | 왕복 불일치 → 버림, 왕복 모델 계열 = 생성 계열 → precheck 거부 | — |
| QG-07 | **생략**: 조각 하나의 자리 셋 중 하나만 통과 → 그 하나만 산출, 장부 두 층(조각·자리) 보존식 | — |
| QG-08 | 답 꼴 둘(`span`·`sentence`)이 모두 원문 그대로, `sentence` 가 `span` 을 포함 | 문장 경계를 모델에 묻는 대역 → 결정성 시험(같은 입력 두 번)에서 갈림 |
| QG-09 | 평가 기출과 같은 질문 → 버림(차단목록 열쇠), `held_out_overlap_total = 0` | — |
| QG-10 | 공용 사본(`qakit.py` 정본, `factcheck.py`·`gencore.py` 사본) 바이트 같음 | 한 줄 바꾼 사본 → 실패 |
| GN-01~05 | 생성 공통 시험(rephrase.md §11 끝) | |

## 12. 선행 연구 비교

가장 가까운 것: PAQ(답 구간 먼저 → 질문 생성 → 전역 거르기)·AdaptLLM·Instruction Pre-Training(원문 뒤 과제 — 일반 벤치 기준 70~78% 정답에도 이득)·Nemotron-CC DiverseQA·Mecklenburg(사실 기준 생성이 덮음을 올림)·WRAP++(문맥 귀속 금지)·LegalMidm(합성 QA 인용 조문이 원문 부분 문자열인지 검사). 다른 점: **모델은 질문 문장만, 정답·오답·거짓 진술은 코드**(1차 객관식 기계 탐지 오류 17% 의 원인 제거 — D2-0213), 결정적 BM25 역검색, 규칙 QA 가 덮지 못한 사실 우선, 정답 감사 2단계 판정식, 출력 쪽 오염 대조. 「질문만 모델 + 답 원문 구간」 방식과 「모델이 답까지 씀」의 CPT 효과 직접 비교는 선행 연구 없음(조사 §8).

## 13. 구현 지시(tool-builder — 다음 회차)

- 자리 `tools/qagen/`, 공용 정본 `qakit.py` 를 여기 둠(derive 는 다음 판에 사본, §G1). `factcheck.py`·`gencore.py` 는 rephrase 정본의 사본.
- **v1 선독(D2-0054)**: `dsm/pipeline/stages/s03_augment/_s03lib/qaval.py`(「검증할 수 없는 형식은 채택하지 않는다」 — 형식별 고유 검사: 가져올 생각, 모델이 쓴 오답·서식은 버림) · `derive.py`(오답을 코드가 고름 — derive 판 1 이 이미 가져옴) · `prompts/*.yaml`(형식당 프롬프트 — 질문만 쓰게 고쳐 씀) · `qarecheck.py`(재채점 분리). 코드는 import 하지 않고 고쳐서 복사.

## 대기 안건(다음 판)

- 같은 답 자리에 질문 여럿·모델 추론형 꼴 열기(Q2-122 ①) — 파일럿 뒤.
- `bm25_k`·질문–근거 겹침 문턱·왕복 일치 규칙의 포함 관계 — 원격 파일럿 분포 뒤(설계 범위).
- 빈칸·매뉴얼/교재/KCI 의 규칙 문항을 derive 로(derive 다음 판 안건과 짝).
