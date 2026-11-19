# qagen — CPT 재료용 문답 생성(모델은 질문 문장만, 정답·오답은 코드) — 계약 판 2(문안만, 구현 전)

> **상태(2026-11-12)**: 계약 **판 2** 문안 — 코드·`tools/qagen/tool.toml`·레시피 단계·types.toml·gates.toml 은 아직 없음. 공통 규약 = [`docs/design/generation-common.md`](../design/generation-common.md)(「생성 공통 §G…」: 조각·상태 기계·열쇠·캐시·엔진·끝점·하네스·단일 모델·정리·숫자 표기·오염·감사·타입·게이트·**파일럿 세로 한 줄 §G15**). 다르게쓰기 계약 [`rephrase.md`](rephrase.md) 와 **서로 독립**(D2-0436 ①). 판 1(2026-11-11)과 달라진 곳은 「판 2」로 표시.
>
> **근거**: D2-0436 ② · D2-0437 ①~⑧ · D2-0438 ② · D2-0439 ⑤ · **D2-0441**(원격 HTTP 끝점 · deepagents · 흐름 고정) · **D2-0442**(한 run = 한 모델 — 왕복 검사도 같은 모델) · 사람 지시 2026-11-12(두 갈래 병렬 파일럿·비교표 한 명령 · 판정에도 deep agents) · D2-0213 · D2-0132 ③④ · D2-0129·D2-0153 · D2-0214 ② · D2-0094 ①. 조사 `docs/research/2026-11-12_deepagents-generation-harness.md` · `2026-11-11_cpt-qa-generation-deep-review.md` · `2026-10-24_cpt-qa-type-design.md`, 설계 `docs/data/2026-10-22_police-statute-qa-generation.md`·`2026-10-22_domain-doc-qa-generation.md`.
>
> **이름**: `qagen`(판 1 그대로 — 「CPT 용」은 산출 꼴의 계약으로 지킴).
>
> **판 3.0(2026-11-13, D2-0464)**: 문답 기준을 CPT 목적(지식 주입·꺼내 쓰기·응용 연습)으로 재정의 — 엄격 유지(정확성) · 「혼자 서는 질문」→「지식을 이름으로 부르는 질문」 · 「배울 가치」→「일반 지식」 · 모호함은 기록만 · 같은 사실의 꼴 묶음 · 응용 꼴 · 사실 지표. 본문 §1·§3·§4·§5·§7·§8 에 반영, 요약은 맨 아래 「판 3.0 회차 메모」·[`generation-common.md` 판 3.0](../design/generation-common.md).

## 1. CPT 용 QA 가 SFT·벤치 QA 와 다른 점(판 1 그대로, 검증 줄만 판 2)

| 차원 | CPT 재료 QA(이 도구) | 반영한 자리 |
|---|---|---|
| 목표 | 원문 지식의 **사실 덮음** | §4 덮지 못한 사실 우선 · 조각당 자리 상한 |
| 틀 | 일반 글, 채팅 틀 없음(렌더는 mix) | §3 — `messages` 는 구조 칸 |
| 답 | **짧은 원문 구절**(≤ 30자 `ANSWER_MAX_CHARS`) + 「구절이 든 원문 문장」 — 둘 다 코드가 원문에서(D2-0437 ⑥) | §3 `answer.span`·`answer.sentence` |
| 정답 엄밀성 | 감사 오류 ≤ 2%(2단계 판정식) — **틀린 정답·도출 불가·사실 왜곡·표지 오류·성립 불가 거짓 값·깨진 글은 엄격**(판 3.0) | 생성 공통 §G8 |
| 질문 기준(판 3.0) | **지식을 이름으로 부르는 질문**(법령 이름+조문·개념·용어·기관·절차 이름 — 옆 글을 가리키지 않음) · **다시 쓰이는 일반 지식**(규칙·정의·요건·절차·기한·예외·주체; 개별 사건·문서 기록 아님). **정답이 둘로 읽히는 것·쉬움·오답 보기 질은 결함이 아님**(모호함은 기록만) | §5 `qg.key_named` · 판정 점검 목록 V3 |
| 같은 사실 반복 | **같은 사실을 여러 꼴로**(정방향·역방향·참거짓·응용) — 추출 조건(Physics 3.1) | §4.1 ⑤ · §3 `fact_id` |
| 다양성 | 서로 다른 답 자리 여럿 · 질문 틀 결정적 순환 | §4.3 |
| 검증(판 2) | C1 전수 결정적 + **같은 모델** 왕복 답(코드 대조) + **같은 모델 판정 에이전트**(전수) + 감사 200(2단계, 갈래마다) | §5 |
| 오염 | 몫 상한·출력 쪽 대조 | §5·생성 공통 §G7.3·§G1 ④ |
| 평가 문항 | **만들지 않음** | §2 |

## 2. 입력과 출력(판 2)

| 명령 | 소비(역할: 타입) | 산출(역할: 타입) |
|---|---|---|
| `generate` | `chunks`: source_chunks(권리 전달, action `train`) · `registry`: id_registry · `blocklist`: blocklist · `eval_index`: ngram_index(선택) · `covered`: training_jsonl(derive `train` 산출 — **선택, many**(파일럿 표본은 원천이 섞여 원천마다 하나씩). 덮음 표지 재료 §4.1; 없으면 measure `qagen.coverage.derive_input = null`) · `reuse`: generation_units(선택 — 같은 도구·같은 모델) · `audit`: gen_audit(scope all, 다음 회차) | `items`: synthetic_jsonl(채택분만) · `units`: generation_units(조각·문항 자리 전부 + 호출 기록) |
| `sheet` · `compare` | rephrase.md §2 와 같은 꼴(소비 역할 `arms`) | `sheet`: audit_sheet · `report`: gen_compare |

- 판 1 의 `generator`·`crosscheck`(model_receipt, 다른 계열) 입력은 **지움**(D2-0442) — 모델은 파라미터 `model` 하나, 왕복 답·판정도 그 모델.
- 감사 대상의 뜻 = **정답 정확성**(판 1 그대로).
- 원천 범위(판 1 그대로): 경찰 소관 법령(소관 필드 — D2-0129)·매뉴얼·교재·KCI(D2-0153)·판례(판결요지·판단 부분). config `qagen.sources`(precheck `scope.open_slot`). 파일럿 표본의 법령·행정규칙 층은 이미 소관 필드로 고른 것(생성 공통 §G2.3 ②).

## 3. 문항 레코드(`synthetic_jsonl` — is_a training_jsonl, 타입 추가안 생성 공통 §G9.3)

```
{id: "<form>:<source_doc_id>:<unit_id>@<answer_start>-<answer_end>",
 task_name: "qagen.<form>",
 messages: [{role: user, content: <질문>(+ 보기 줄들)}, {role: assistant, content: <정답 구절>}],
 meta: {source, source_doc_id, unit_key, group_id: "doc:<doc_id>", split: "train", rule_version: "qagen-1",
        qa: {question, answer},                                   # mix 의 차단목록 대조 재료(derive 와 같은 칸)
        gen: {unit_id, chunk_sha256, form, slot_rule, fact_id, bundle{index, size}, use, attempt, answer: {span, start, end, sentence, sentence_start, sentence_end},
              options?: [{text, key}], truth?: bool, swap?: {from, to}, anchor?: {start, end, kind}, ambiguous_value?: true, application?: {n, n_text, unit, op, word, rule, x, x_text, fits, label}, recorded?: [<기록만 규칙 이름>]  # 판 3.2 — 응용(값 비교) · 판 3.4 — 탈락시키지 않고 기록만 한 규칙(case_value_swap·answer_kind·topic_name_missing, 없으면 칸 없음). 판 3.3 의 「또는」 갈래 표지·식별형 응용 모양은 판 3.4 에서 되돌림
              generator{name, family, repo, revision, revision_verified, served_model}, engine{…}, harness{…}, skills[], tools[],
              prompt{id, sha256}, sampling, checks{<검사 id>: pass|skip},
              roundtrip{answer, match}, judge{verdict, reasons[], quotes_ok, calls, ambiguous}, bm25{rank, k}, cleanup[], flags[], eval_refs[]}}}
```

- **판 3.0**: `fact_id` = 같은 사실(정방향 정답 구간)의 문항 묶음이 공유하는 첫 문항의 자리 id, `bundle` = 묶음 안 순번·크기, `anchor` = 역방향·응용(할 일) 문항이 질문에 밝혀야 하는 핵심어(정의 용어·주체)의 원문 좌표, `ambiguous_value` = 같은 문장에 같은 꼴의 값이 나란히 있는 자리(표시만), `judge.ambiguous` = 판정이 「답이 둘로 읽힐 수 있다」고 한 값(기록 없음 = null). 레코드 id 는 `<꼴>:<문서>:<조각>@<시작>-<끝>`(역방향은 답 구간이 정의 본문·할 일이라 시작·끝이 다름), 자리 id 는 첫 문항 `<조각>@<시작>-<끝>` · 동반 문항 `…~<꼴>`.
- 판 1 의 `gen.crosscheck{model, answer, match}` → **`gen.roundtrip{answer, match}`**(모델은 generator 와 같음 — 따로 적지 않음) + `gen.judge`.
- id·좌표·`messages` 규칙은 판 1 그대로(순번 없음, 좌표 바탕 = `chunk_sha256`, CPT 글은 mix 가 평문 틀로 렌더).

## 4. 규칙(§4.1 판 1 그대로 — 덮음 입력이 many 인 것만 다름)

### 4.1 답 자리(slot) 먼저 — 코드가 정답 구간을 고름

1. **후보 추출(결정적, `qakit` — §G1)**, 꼴별: 수치·기간·금액 + 단위 · 「수치 + 경계어」 짝 · 주체(「…은/는 … 할 수 있다/하여야 한다」의 주어 구) · 정의 용어(「"…"이란 …을 말한다」) · 호 목록(요건·예외 나열 — 목록이 조각 안에서 닫힐 때만) · 판례 판결요지의 결론 구절. 답 ≤ `ANSWER_MAX_CHARS`(30자).
2. **덮음 빼기**(D2-0437 ⑧ — 규칙 QA 가 덮지 못한 사실 우선): `covered`(derive 학습 산출)의 `meta.qa.answer` 를 같은 원천 문서의 조각 글에서 찾아(정규화 `norm-1` 문자열 일치) 그 구간을 「덮음」으로 표시. 덮인 후보는 **뒤로 미룸**(버리지 않음 — 자리가 남을 때만 씀) · 같은 (원천 문서, 답 구간)은 내지 않음(교차 중복 — §G1 ⑤).
3. **배정**: 조각마다 자리 상한 `synth.domain_doc_qa.max_items_per_chunk`(3 — 기존 키, 법령 문항도 같은 값으로 읽음 — 장부 기록 후보). 덮지 않은 후보를 꼴 순환(꼴 목록을 `sha256("slot:<seed>:<unit_id>:<꼴>")` 순)으로 먼저 채움. 자리가 하나도 없으면 조각 상태 `skipped(no_slot)`, 후보가 모두 덮였으면 `skipped(covered)`.
4. 꼴(`forms` — D2-0213 시작 세트 중 **모델이 질문을 쓰는 것**): `span_question`(구절이 답인 질문 — M1) · `truefalse`(참거짓 — 모델은 참 진술 한 문장을 쓰고 거짓은 코드가 값을 바꿈 — M3) · `mcq4`(4지 — 모델은 질문만, 보기는 같은 문서·같은 꼴 값에서 코드 — M4) · `value_question`(수치·기간·주체 — M5) · `list_question`(요건 나열 — 답 = 원문 호 목록 전부, M7). 원천별 허용 꼴 = D2-0213 표(법령 = 경찰 소관만 M3·M5·M7, 판례 = M1·M3, 매뉴얼 = M1·M3·M4·M5·M7, 교재 = M1·M3·M4·M7, KCI = M1·M3) + **판 3.0 묶음 동반 꼴 둘**: `reverse_question`(역방향 — 정의 용어 ↔ 정의 본문, 주체 ↔ 주체가 하는 일; 답 = 코드가 원문에서 자른 구간 6~60자, 질문에 핵심어를 원문 그대로) · `application`(응용 — 규칙·정의·요건 문장을 짧은 일반 상황 두세 문장 + 질문으로; 답 = 규칙 문장에서 코드가 자른 구간, 주체 사실은 「주체가 해야 하는 일」, 판례는 판시사항·판결요지·법리 문장의 법리·결론만, 사건 고유 날짜·금액·이름 없이). 허용: 법령·행정규칙·매뉴얼·교재·판례 = 응용, KCI 는 역방향만(권고 — config 값). 참거짓은 주체·정의 용어에도(같은 문서 다른 조각의 같은 종류 값으로 바꿈 — 묶음 동반으로만). **빈칸**(원문 문장 그대로에 빈칸)은 틀이 쓰므로 derive 몫(§G1 ①). 절차 순서(뺌 — D2-0213)·모델 추론형(상황→조문·두 곳 비교·한 원문 2-hop — 시작 몫 0, Q2-122 ①)은 구현 값에 없음.

5. **같은 사실의 묶음(판 3.0)**: 위 ③ 에서 고른 자리 하나 = **사실**(정답 구간). `max_items_per_chunk` 는 조각당 사실 수 상한이고, 사실마다 파라미터 `forms_per_span`(기본 2, 1~4; 1 이면 옛 동작) 개까지 문항 — 첫 문항 = 고른 꼴, 동반 = 그 사실에 맞는 역방향·참거짓·응용(참거짓이 첫 문항이면 정방향 질문)을 `sha256("comp:<시드>:<사실 id>:<꼴>")` 순으로. 한 사실에 같은 꼴은 하나, 정방향 질문도 하나. 같은 사실의 문항은 근접 중복(`qg.dedup`)으로 보지 않음. 답이 둘로 갈리는 값(`ambiguous_values`)은 더 이상 후보에서 빼지 않고 표시만(`ambiguous_value`); 같은 문장의 범위·나열 수치는 한 정답(`value_set`, 구간 질문·응용만 받음)으로 묶고 30자를 넘으면 구성원 전부를 뺌. 원문 추출이 깨진 문장(숫자·부호 흩어짐·깨진 천 단위·잘린 괄호 …)은 문장째 후보에서 뺌(`qakit.garbled_reason`).

### 4.2 질문 생성 — 모델은 질문 문장만(판 2: 생성 에이전트)

- 단위(문항 자리)마다 **생성 에이전트**(생성 공통 §G6.1): skill `qg-base` + `qg-src-<원천 갈래>` + `qg-form-<꼴>`(코드가 골라 시스템 프롬프트에 넣음 — 판 1 의 프롬프트 판 `qg-1` 대체), 사용자 메시지 틀 `prompts/qg-2/user.txt`(조각 글 + 표시한 답 구간 + 꼴 + 질문 틀 하나 — 꼴마다 질문 틀 3~5개를 `sha256("tmpl:<seed>:<slot id>")` 로 결정적 순환, 판 1 그대로). 도구 `read_neighbor` · `check_question`(Q2-162 로 끄면 빠짐) · `law_full_name`(법령·행정규칙). 최종 답 = 구조 출력 `{question}`(참거짓은 `{statement}`).
- 모델이 답·보기·설명을 덧붙이면 정리(`clean-gen-1` — 생성 공통 §G7.1)와 구조 출력이 걷고, 정답은 언제나 **코드가 원문에서 자른 구간**. 정답 꼴 둘(`span`·`sentence`) — 판 1 그대로.
- 참거짓의 거짓·객관식 보기 = 코드(판 1 그대로 — `qakit`, 바꾼 값이 근거에 있으면 버림, 숫자 표기 원문 맞춤).

### 4.3 다양성(판 1 그대로)

같은 답 자리에 질문 하나(판 1·2). 같은 자리에 질문 여럿은 파일럿 측정(풀 부족률) 뒤 다음 판.

## 5. 검사 — C1 결정적(전수) + C2 왕복 답·판정 에이전트(전수)

C1(하나라도 실패 → C1 탈락 → 재시도 1회 — 생성 공통 §G3):

| 검사 id | 뜻 |
|---|---|
| `c1.form_parse` · `c1.refusal` · `c1.empty_form` · `c1.think_leak` · `c1.truncated` · `c1.call_limit` | 생성 공통 §G3·§G5.3 |
| `qg.span_in_source` | 정답 구간이 조각 글 좌표에 그대로(postcheck 재셈) |
| `qg.answer_not_in_question` | 정답 문자열이 질문에 없음 · 질문–근거 문장 겹침은 measure(판 1 그대로) |
| `qg.self_contained` | **옆 글에 기대지 않는 질문**(판 3.0 — 「혼자 서는」의 뜻을 좁힘): 풀리지 않은 지시어(동법·이러한·위 ~·이 사건·「다음 각 호·목」)·법령 이름 없는 조항 번호·개별 사건의 인물 표지가 없음. 법령 이름 몫은 아래 `qg.key_named` 로 옮김 |
| `qg.key_named` | **지식을 이름으로 부르는 질문**(판 3.0, `self_contained_question` 규칙과 함께 켜고 끔): 법령·행정규칙은 법령 이름 + (조각 글에서 이 사실이 든 `## 제N조` 제목 줄이 있으면) 조문 번호, 역방향·응용(할 일) 문항은 핵심어(정답 구간의 반대편 — 정의 용어·주체)를 질문에 그대로. 법령 이름을 알 수 없으면 그 몫은 skip. 개념·기관·절차 이름은 코드가 알 수 없어 판정 `key_named` 가 봄 |
| `qg.application_ok` | 응용 문항만(판 3.0): 짧은 상황 + 질문(두 문장 이상·너무 길지 않음 — **판 3.1**: 한 문장이어도 「(법령 인용,) 경찰관 A 가 …한 경우, …은 무엇입니까?」 꼴의 상황절 + 쉼표 + 질문이고 상황절에 철자 한 글자 인물(A·B)이 있으면 통과, 규칙을 되풀이한 인물 없는 조건절은 탈락), 상황에 근거 문장에 없는 날짜·금액·사람 이름·원고/피고 등이 없음 |
| `qg.no_context_attribution` | `CONTEXT_PHRASES_V1` 금지(판 1 그대로) |
| `qg.no_metadata_question` | 서지 질문 금지 |
| `qg.fact_preserve` | 질문·진술이 근거 문장의 조건을 바꾸지 않음(`factcheck` — `numnorm-1` 포함) |
| `qg.no_new_entities` | 원문에 없는 수·조문·법령 이름·사람 이름 없음 |
| `qg.bm25_retrieve` | 역검색 답 가능성(판 1 그대로 — `bm25_k = null` 이면 기록만) |
| `qg.eval_match` | 출력 쪽 「같음」(생성 공통 §G7.3) |
| `qg.dedup` | 같은 실행 안 질문 근접 중복 — 하나만 남김(판 1 그대로; 중복으로 빠진 쪽은 재시도하지 않고 `check_failed{c1, qg.dedup}` — 재시도해도 같은 자리라서) |

C2(재시도분도 반드시 거침, 탈락이면 재시도 없음):

| 검사 id | 뜻 |
|---|---|
| `qg.roundtrip` | **왕복 답**(판 2 — 판 1 `qg.crosscheck` 대체): **같은 모델** 단일 호출(조각 글 + 질문, 객관식은 보기도 — 프롬프트 판 `qx-2`, 구조 출력 `{answer}`, temperature 0) → 정규화 뒤 코드 정답과 일치(구절 꼴 포함 관계 허용 — 계약 상수). 불일치면 `c2.roundtrip_mismatch` 로 탈락하고 판정 에이전트를 부르지 않음. 판 1 의 `crosscheck_share`(표본 몫)는 지움 — 전수(D2-0441 ④) |
| `qg.judge` | **같은 모델의 판정 에이전트**(생성 공통 §G6.2 — 새 에이전트·작성자 가림): 판정 skill `qj-base` + `qj-src-<원천 갈래>` + `qj-form-<꼴>`, 판정 도구 `read_source`·`read_neighbor`·`verify_quote`·`get_c1_results`·`answer_span`. 최종 구조 출력 `{checklist[{item, ok}], ambiguous, verdict, reasons ⊆ QJ_REASONS_V3, quotes[{claim, quote}]}` — **판 3.0 판정 지시**: 점검 목록 V3 일곱 항목 `key_named`(지식을 이름으로 밝혔고 옆 글에 기대지 않는가) · `general_knowledge`(다시 쓰이는 일반 지식인가 — 개별 사건·문서 기록 아님) · `answer_correct`(코드 정답이 맞는가 — 라벨·역할·성립 불가 거짓 값 포함) · `answer_whole`(조각난 정답 아님) · `grounded`(원문에서 도출됨 — 응용은 정답이 상황이 아니라 규칙에서 나옴) · `natural_form` · `conditions_kept`, 근거를 원문에서 인용. 한 항목이라도 false 면 fail. `ambiguous`(정답이 둘로 읽힐 수 있나)는 **기록만** — 판정에 영향 없음(옛 `single_answer`·이유 코드 `multiple_answers` 는 뺌). 사용자 메시지 틀 `prompts/qj-4/user.txt`(판 3.0) |
| `c2.quote_missing` · `c2.no_quote` · `c2.judge_incomplete` | 생성 공통 §G6.2 ⑤⑥ |

## 6. 유형 몫 상한 — 셈의 자리

- 상한(D2-0213): 한 유형 ≤ 25% · 판정 과제와 같은 꼴 ≤ 15%(법령 객관식이 조문 번호 4지와 같은 꼴이면 함께 셈) · 구조 2-hop 합 ≤ 15% · 모델 생성 ≤ 30% — **두 도구(derive + qagen) 합, 원천 갈래별 풀 안**(§G1 ④). 셈 단위(건수/토큰)는 Q2-158.
- **강제는 mix**(붙일 문항을 고를 때 — mix 다음 판 안건). qagen 은 `covered` 입력의 derive 문항 수와 자기 채택 수로 미리 셈한 `qagen.share_projection{<원천>: {<꼴>: share}, model_generated_share}` 를 내고, 상한을 넘을 것 같으면 알림 게이트(advisory)만. 그래서 qagen 은 상한 때문에 문항을 버리지 않음(재료를 잃지 않게 — 넘친 몫은 mix 가 덜 고름).

## 7. 파라미터(계약 판 2, `pmodel_qagen.params:QagenParams`)

rephrase.md §4 와 같은 칸(`model`(판 2.5 새 선택 칸 `request_fields`·`reasoning_channel` 포함)·`scope`·`harness`·`agent_max_model_calls`·`judge_max_model_calls`·`self_check_tool`·`http_retries`·`abort_after_consecutive_failures`·`judge_probes`·`sampling`·`training_licenses`·`seed`·`engine`·`limit`·cache_ignore) + **판 2.5 교차 판정 `paired_models`(`{생성 모델 이름: 판정 모델 이름}` \| null)·`paired_model_specs`(`{판정 모델 이름: 등록부 항목}` \| null)** — 이 run 의 모델이 열쇠이면 왕복 답·2차 판정·망침 표본 칸 전부가 판정 모델 끝점(env `PMODEL_PAIRED_ENDPOINT`)으로 가고 생성·C1 재시도는 생성 모델에 남음(없으면 옛 동작 — 같은 모델이 판정) + **`judge_max_tokens`(int 256~32768 \| null, 기본 null = 2048)** — 2차 판정·왕복·망침 표본 칸(C2)의 요청 `max_tokens`(null 이면 정체성·열쇠 옛 바이트 그대로, 값을 주면 요청·호출 열쇠·단위 열쇠에 들어감, 생성 칸·끝점 검사 그대로) + `forms`(config `qagen.forms.<원천 갈래>` — 판 3.0 부터 `reverse_question`·`application` 도 허용) · `forms_per_span`(int 1~4, 기본 2 — config `qagen.forms_per_span`, **판 3.0**: 사실마다 문항 꼴 수 상한, 1 이면 옛 동작) · **`exclude_addenda`(bool, 기본 true — config `qagen.exclude_addenda`, D2-0496)**: 법령·행정규칙 부칙 조각(조각 `metadata.doc_kind` ∈ {`law_addenda`, `admrul_addenda`})을 생성 전에 `skipped(addenda)` 로 뺌(순서: `generated_input`·`short`·`held_out`·`out_of_scope` 뒤 — 옛 이유 이름은 그대로). 열쇠 쪽 = run(자리 유무만 바꿈, 요청 본문 바이트 그대로) · `max_items_per_chunk`(config `synth.domain_doc_qa.max_items_per_chunk` — 판 3.0 부터 뜻이 「조각당 **사실** 수 상한」) · `bm25_k`(config `qagen.bm25_k`, null) · `qa_rules`(config `synth.qa_generation_rules`) · `fact_checks`·`boundary_terms`(config `synth.*`) · **`topic_name_hint`(bool, 기본 false — 판 3.5, D2-0492 ② (가))**: 교재·논문·매뉴얼 질문에 주제 이름(절 제목·문서 제목)을 밝히게 하는 판 3.3·3.4 의 안내와 그 재료(`attach_topics`)를 켤지. 끄면(기본) 생성 칸 「지식의 열쇠」 줄의 주제 이름 부분·기록만 규칙 `topic_name_missing`·`qg.fact_preserve` 비교 전 주제 이름 가리기가 모두 빠지고 법령 이름·조문·별표 이름 안내는 그대로. 열쇠 쪽 = request(config 키 없음 — 레시피가 넘기지 않으면 기본값). 판 1 의 `crosscheck`·`crosscheck_share`·`generator`·`pilot_chunks`·`max_attempts` 는 지움.

## 8. precheck · postcheck · measures · 오류(판 2)

- precheck: rephrase.md §5 와 같은 꼴(`params.style_allowed` 대신 `params.forms_allowed`) + `inputs.covered_same_source`(covered 의 원천·registry 판이 chunks 의 원천들과 맞음 — many 이므로 원천마다) · `scope.open_slot`. 판 1 의 `crosscheck.family_differs`·`generator.receipt_matches`·`generator.files_present` 는 지움. 〔2026-11-14〕 엔진 공통 항목(`pack.valid`·`pack.version_bumped`·`pack.output_matches`·`plugins.registered`·`replay.reuse_present`·**`endpoint.roles`** — 모델 역할 한도, 오류 `role_model_not_allowed`)은 rephrase.md §5 와 같다(구현 = 엔진 `gencheck.COMMON_PRECHECK`).
- postcheck `items`: types `synthetic_jsonl` checks ∪ requires(상속 `split.no_registered_units`·`record.lineage` + `gen.unit_lineage`·`gen.no_held_out`(조 단위 — D2-0497 ②, 아래 메모)·`gen.single_model`) + `qg.recheck`(C1 결정적 재실행 — 왕복·판정은 기록 대조) · `qg.quotes_recheck` · `qg.span_recompute` · `qg.no_cross_duplicate` · `gen.use_matches_scope` · `qagen.ledger_closure` · `qagen.no_absolute_paths` · 공통 셋. `units`·`sheet`·`report` 는 rephrase.md §5 와 같은 꼴(접두 qagen.).
- measures: 생성 공통 §G15.5 의 파일럿 measure 전부(접두 `qagen.`) + `qagen.slot_status`(문항 자리) · `qagen.excluded_addenda{enabled, chunks, by_stratum, present_in_input}`(D2-0496 — 거른 부칙 조각 수, 끈 경우에도 읽은 조각의 부칙 수를 셈) · `qagen.by_form{<꼴>: {slots, accepted}}` · `qagen.coverage{candidates, covered_by_derive, uncovered_used, derive_input, **facts, facts_planned, facts_touched, planned_fraction, touched_fraction, touched_of_planned**(판 3.0 사실 덮음 — 주 지표)}` · **`qagen.forms_per_fact`**(사실당 꼴 수 분포) · **`qagen.form_mix`**(채택 꼴 분포) · **`qagen.ambiguous_recorded`**(모호함 기록) · **`qagen.candidate_drops`**(후보 거름 이유별 수 — 깨진 문장·값 묶음 포함) · `qagen.bm25{…}` · `qagen.roundtrip{run, match}` · `qagen.question_evidence_overlap{p50, p90}` · `qagen.truth_balance{true, false}` · `qagen.share_projection` · `qagen.eval{…}`·`qagen.held_out_overlap{…}`·`qagen.held_out_overlap_total`·`qagen.held_out_chunks{doc, item, unsure, kept_in_item_docs, by_stratum}`(D2-0497 ② — 보존 대조로 생성 전에 뺀 조각 수, 판정별) · `qagen.ledger`(단위 = 문항 자리, 보존식 `in = 자리 수 = out + Σ dropped`) · 공통 §A3 넷. 판 1 의 `qagen.crosscheck{sampled, match}`·`gpu_seconds_per_accepted_mtok`·`by_family` 는 지움.
- 오류: rephrase.md §7 표와 같은 이름 + `forms_not_open`(config — 「이 원천은 생성 연 자리가 아닙니다(`synth.open_slots`) — 열려면 사람 결정을 먼저」) · `covered_mismatch`(input — 「derive 학습 산출의 원천·보존 ID 판이 조각과 다릅니다 — `pmodel run derive_train` 을 같은 정제 산출로 다시 돌린 뒤」) · `replay_needs_reuse`(input)·`replay_miss`(contract, 끝 코드 1) — 장부 재생 엔진(`engine = replay`, rephrase.md §7·엔진 설계 §E2.5).

## 9. tool.toml 초안(rephrase.md §9 와 다른 곳만)

```toml
[tool]
name = "qagen"
version = "0.1.0"
contract_version = 1
determinism = "nondeterministic"
seeded = true
image = "pmodel/gen-agent"
entry = "pmodel_qagen.cli:main"
precheck = "pmodel_qagen.checks:precheck"
postcheck = "pmodel_qagen.checks:postcheck"
params_model = "pmodel_qagen.params:QagenParams"
commands = ["generate", "sheet", "compare"]      # bench 없음(D2-0094 ①) · audit 는 다음 회차
dev_commands = ["postcheck", "toolspec"]
network = false
cache_ignore = ["log_level"]

[commands.generate]
network = true
[commands.sheet]
network = false
[commands.compare]
network = false

[source]
include = ["tools/qagen/src", "tools/qagen/skills"]

[[consumes]]                     # rephrase 와 다른 역할 하나
type = "training_jsonl"
role = "covered"
commands = ["generate"]
required = false
many = true                      # 파일럿 표본은 원천이 섞임 — 원천마다 derive 학습 산출 하나
carries_rights = false          # 덮음 표지만 읽음 — 문항 글을 산출에 옮기지 않음
# chunks·registry·blocklist·eval_index·reuse·audit·arms·audits 역할은 rephrase.md §9 와 같음(sheet 의 pieces 자리는 type synthetic_jsonl, role items)

[[produces]]
type = "synthetic_jsonl"
role = "items"
commands = ["generate"]
provenance_class = "synthetic"
postcheck = ["layout.records_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id", "text.nfc",
             "messages.roles", "split.no_registered_units", "record.lineage", "gen.fields", "gen.unit_lineage", "gen.no_held_out",
             "gen.single_model", "gen.use_matches_scope", "qg.recheck", "qg.quotes_recheck", "qg.span_recompute", "qg.no_cross_duplicate",
             "qagen.ledger_closure", "qagen.no_absolute_paths", "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]
# units·sheet·report 산출은 rephrase.md §9 와 같은 꼴(접두 qagen.)

[precheck]
items = ["params.outdated", "params.schema", "params.implemented", "params.decided", "params.forms_allowed", "inputs.manifest", "inputs.not_sample",
         "inputs.boundary_recheck", "inputs.chunks_lineage", "inputs.covered_same_source", "upstream.revoked", "rights.train_allowed",
         "scope.open_slot", "model.served", "endpoint.declared", "endpoint.key_present", "endpoint.reachable", "endpoint.model_matches",
         "endpoint.think_off", "endpoint.tool_calls", "endpoint.json_schema", "endpoint.fixed_prompt_tokens", "network.endpoint_only",
         "env.no_tracing", "skills.present", "skills.version_bumped", "generator.license_allowed", "audit.forbidden_in_pilot",
         "reuse.same_tool", "reuse.same_model", "sheet.one_arm", "sheet.frame_decided", "compare.same_setup", "compare.pilot_only",
         "output.dir_writable", "output.by_key"]
```

`[compat]`: 없음 — 첫 구현 판.

## 10. 레시피 배선(초안)·운영자 순서

파일럿 세로 한 줄 단계 `qagen_pilot`(each_model, `covered` = `derive_train` 의 law·precedent 승인 판 — 낡음이어도 승인 판을 읽음) · `qagen_pilot_sheet` — 텍스트는 생성 공통 §G15.3. 비교표는 `gen_pilot_compare`(rephrase 의 compare 가 qagen 장부도 읽음). 순서 = 생성 공통 §G15.4(rephrase 와 서로 기다리지 않음 — 기본 「도구는 차례로, 모델은 병렬」).

## 11. 수용 시험(QG — 번호는 구현 회차가 확정)

| # | 시험 | 음성 대조 |
|---|---|---|
| QG-01 | 정답은 언제나 조각 글의 코드 구간 — fake 엔진이 답을 질문 뒤에 덧붙여도 산출 정답 = 원문 구간 | 모델 출력의 답을 쓰는 대역 → `qg.span_recompute` 실패 |
| QG-02 | 덮음 빼기(판 1 그대로) — covered 가 many 일 때 원천마다 맞는 산출만 대조 | 덮음을 끈 대역 → `qg.no_cross_duplicate` 실패 |
| QG-03 | 문맥 귀속·서지·법령 이름 없는 질문 → 각 사유로 C1 탈락 → 재시도 1회 | 목록을 비운 대역 |
| QG-04 | 참거짓: 바꾼 값이 근거에 있으면 버림, 참·거짓 반반 | — |
| QG-05 | BM25: `bm25_k = null` 이면 기록만 | null 을 0 으로 읽는 대역 |
| QG-06 | **왕복 = 같은 모델**: 왕복 호출의 `request.model` = 생성 호출과 같음 · 불일치 → `c2.roundtrip_mismatch` 이고 판정 에이전트 호출 0 | 왕복을 다른 끝점으로 보내는 대역 → `gen.single_model` 실패 |
| QG-07 | **생략**: 조각 하나의 자리 셋 중 하나만 통과 → 그 하나만 산출, 장부 두 층 보존식 | — |
| QG-08 | 답 꼴 둘이 모두 원문 그대로, `sentence` ⊇ `span` | 문장 경계를 모델에 묻는 대역 → 결정성 시험에서 갈림 |
| QG-09 | 평가 기출과 같은 질문 → `qg.eval_match`, `held_out_overlap_total = 0` | — |
| QG-10 | **파일 사본**(`_frame.py`·`_vendor/manifest.py`·`keyindex.py`)은 rephrase·chunk·derive 와 바이트 같음 · **판 고정 패키지 사본**(`_vendor/pmodel_gen/`·`_vendor/pmodel_verify/`)은 자기 판의 `RELEASES.json` 행과 같음(`test_contract_gen_vendor.py`·`test_shared_modules_identical`·`test_vendored_engine_copy_matches_its_release`; 정의: spine.md §3, 엔진 설계 §E7.1 〔GE9〕) · `qakit.py` 는 이 도구가 정본이고 왕복 일치 규칙만 검증기 패키지(`qa-roundtrip-1`) 사본을 부르는 얇은 함수 | 한 줄 바꾼 파일 사본 → 실패 · 손댄 엔진·검증기 사본 → 실패 |
| QG-11 | 판정 에이전트: `answer_span` 도구가 코드 정답을 돌려주고, 판정 pass 여도 인용이 원문에 없으면 탈락 | 인용 재대조를 끈 대역 |
| GN-01~15 | 생성 공통 §G14 | |

## 12. 선행 연구 비교

판 1 그대로(PAQ·AdaptLLM·Instruction Pre-Training·Nemotron-CC DiverseQA·Mecklenburg·WRAP++·LegalMidm). 판 2 에서 바뀐 점: PAQ 의 「전역 거르기」·다른 모델 왕복을 **같은 모델** 왕복 + 같은 모델 판정 에이전트(인용 재대조)로 — 같은 모델 왕복은 오류 상관 때문에 거름 힘이 약할 수 있음(하네스 조사 §2.9), 그 크기는 갈래별 사람 감사로 잼(선행 연구 없음 — 우리가 처음 재는 값).

## 13. 구현 지시(tool-builder — 파일럿 세로 한 줄 회차)

- 자리 `tools/qagen/`, 이미지 `pmodel/gen-agent`, 공용 정본 `qakit.py` 를 여기 둠. `factcheck.py`·`gencore.py` 는 rephrase 정본의 사본(compare 코드 포함 — 레시피는 rephrase 의 compare 를 쓰지만 사본이 같아야 함).
- **v1 선독(D2-0054)**: `dsm/pipeline/stages/s03_augment/_s03lib/qaval.py` · `derive.py` · `prompts/*.yaml` · `qarecheck.py`(판 1 그대로).

## 14. 판정 방식 비교 명령 셋 — 계약 문안(회차 1, 2026-11-15 D2-0481)

정본 설계 = `docs/design/generation-engine.md` 판 4.1 §E9.10. 명령 셋(`audit_import`·`rejudge`·`judge_compare`)의 역할·파라미터·precheck·postcheck·오류 일곱·계보는 **`rephrase.md` §14 와 같다**(엔진 `gencli` 공통 명령). 여기는 다른 곳만. `tool.toml` 선언은 회차 2 에서 파라미터 모델과 같은 커밋(GE73), 계약 판 2 유지(추가만).

- **갈래**: `current`(기준)·`single`(비용 절감) 둘. **`aligned`(문장 맞대기)는 없음**(D2-0468 ④ — 다르게쓰기만) — config 갈래 표의 `tools: [rephrase]` 를 precheck `rejudge.arm_allowed` 가 대조해 이 도구에서 막는다. 그래서 `aligned` 관련 선언(`judge_variants`·`rp.align`·`rejudge.variant_declared` 의 aligned 몫)은 이 도구에 없다.
- **역할 차이**: 이 도구에는 `compare` 명령이 없어(비교표는 rephrase 의 `compare` 가 두 도구 장부를 읽음) `audits`(gen_audit, many·선택) 항목은 **새로** 만들고 `commands = ["rejudge", "judge_compare"]` 둘. `origin_texts` 타입 = `synthetic_jsonl`(이 도구의 통과분 산출 — 단위 열쇠로 대조). 나머지 역할(`base`·`judge_reuse`·`judge_arms`·`origin_units`, 기존 `chunks`·`registry`·`blocklist` 에 `commands` 더함, `chunks` 의 `action` 에 `rejudge = "train"` — GE78)과 산출(`dev_audit`·`rerun`·`judge_report`)·계보는 rephrase 와 같다. 산출 역할 `items`·`units` 와 겹치지 않음.
- **파라미터**: `rounds` = config `synth.generation.dev_bundle.qagen`. 레시피 `each_model` 목록 = `qagen.gen_models`.
- **`rejudge.base_judge_covered` 의 호출 칸**: 판정·망침에 더해 **왕복**(`judge`·`roundtrip`·`probe` — 호출 장부 `cell` 값 그대로, 회차 2 가 기준 장부에서 확인 GE79). 개발 묶음 전용 항목은 왕복 풀이 결과가 장부에 없어 `current` run 이 왕복 칸을 한 번 실제로 부르고(판정 모델 = 왕복 모델 — D2-0453), `single` 은 `judge_reuse = current 의 judge_rerun` 으로 같은 왕복 결과를 캐시로 받는다(갈래마다 판정 칸만 다름).
- **판정 입력이 코드로 바뀐 글**: 참거짓 꼴은 거짓 진술을 코드가 바꾼 글로 판정에 넣어 시트 글 sha ≠ 시도 글 sha. 그래서 행은 **장부 위치**(`origin.unit_id`·`attempt`·`unit_key`)로 먼저 기준 장부 항목에 잇고(GE53·GE75), 도구 훅 `judge_candidate_of` 는 시트가 바뀐 뒤 글을 보였는지를 꼴마다 알아 바꿈을 두 번 하지 않는다 — 모르면 그 행은 `no_request_fields`.
- **감사 시트 꼴(GE66, ㉠ `ls work/p3-baseline/audit*` 2026-11-15)**: 파일 이름 규칙은 rephrase.md §14.6 과 같고 몫 표지는 `qa`(audit4 의 `sheet_qa.jsonl`·`labels_qa_A.jsonl`). 몫 표지 없이 섞인 audit5 는 열쇠 `task` 칸으로 가름(GE80). 라벨만 있는 판 audit6(`labels_A.jsonl`·`labels_B.jsonl` 뿐)은 `(sheet, id)` 로 audit4·5 문답 행에 붙고 `superseded[{round: audit4-qa-v1, by: audit6}]` 처럼 적는다 — audit5 문답 행의 **라벨 정본**은 audit6(`qa-v2`). 시트 칸: 지금 꼴 `{id, source, question, answer, chunk_text, form}`(㉠ audit13) · 옛 꼴 `{id, task, prompt_seen_by_judge}`(㉠ audit5). 문답 `slot{form, answer_span, stratum}` 재구성은 열쇠 파일(`form`·단위 열쇠의 `@시작-끝` 구간) → 통과분 산출 `meta` → 자리 계획 재계산 순.
- **라벨 꼴별 결함**: `qa-v2` = `strict` 가 fail(`soft` 는 기록만 — D2-0464) · `qa-v1` = 옛 기준이라 판정 비교에 쓰지 않음(audit6 이 같은 행을 새 기준으로 다시 라벨).
- **레시피 단계 초안(주석)**: `qagen_dev_audit` → `qagen_rejudge_current`·`qagen_rejudge_single`(each_model) → `qagen_judge_compare` — 기준 장부 `@v30` 판 고정. `recipes/police/recipe.yaml` 의 「판정 방식 비교(단계 3) 단계 초안」.

## 대기 안건(다음 판)

- 같은 답 자리에 질문 여럿·모델 추론형 꼴(Q2-122 ①) — 파일럿 뒤.
- `bm25_k`·질문–근거 겹침 문턱·왕복 일치 규칙의 포함 관계 — 파일럿 분포 뒤(설계 범위).
- 빈칸·매뉴얼/교재/KCI 규칙 문항을 derive 로(derive 다음 판).
- 대량 생성·`_retry`·`audit`·감사 게이트 — 다음 회차.

## 구현 회차 메모(2026-11-12, 파일럿 세로 한 줄 2회차 — tool-builder)

구현: `tools/qagen/`(generate scope=pilot) — 구조·시험 방법·계약과 다르게 한 곳 전부는 [`tools/qagen/README.md`](../../tools/qagen/README.md). `_frame.py`·`_vendor/manifest.py`·`keyindex.py` 는 파일 사본(바이트 같음), `_vendor/pmodel_gen/`(생성 엔진 — 공용 사실 검사 `factcheck.py` 도 이 정본 안)·`_vendor/pmodel_verify/`(검증기)는 판 고정 패키지 사본(시험 QG-10), `gencore.py` 는 옛 이름을 엔진 사본에서 다시 내보내는 호환 껍데기, `qakit.py` 는 이 도구가 정본.

- **장부 두 층**: `units/` 에 조각 줄(`kind = unit`, 조각마다 하나 — 상태는 자리들에서 정해짐)과 문항 자리 줄(`kind = slot`, id = `<조각 id>@<시작>-<끝>`)이 함께 있음. 상태 기계·시도·판정은 자리 줄. measure `qagen.ledger`(자리)·`qagen.chunk_ledger`(조각) 둘 다 보존식. rephrase 의 `compare` 는 맨 아래 층(slot 이 있으면 slot 줄)만 비교 단위로 읽도록 보완함.
- **정답·오답은 코드**: `qakit.assign_slots`(후보 추출 → 덮음 빼기 → 꼴 순환 → 거짓 값·보기)가 모델 호출 전에 문항 자리를 정하고, postcheck 가 같은 함수로 입력에서 다시 배정해 레코드와 대조(`qg.span_recompute`). 모델이 쓴 정답은 어디에도 쓰이지 않음.
- **왕복 답**은 판정 앞의 같은 모델 단일 호출(`qx-2`), 불일치면 `c2.roundtrip_mismatch` 로 탈락하고 판정 에이전트 호출 0. 근접 중복(`qg.dedup`)은 모든 자리가 끝난 뒤 묶음 단계(슬롯 id 순으로 먼저 온 쪽을 남김).
- 추가한 검사 `qg.language_purity`(v1 간체자 사고), 덮음의 「같은 구간 = 내지 않음 / 겹침 = 뒤로 미룸」 읽기, 참거짓 assistant 칸 = 「참」/「거짓」, 목록 꼴 답 상한 240자 — 선언 문안과 다른 곳은 README 「계약과 다르게 한 곳」에 이유와 함께.
- 열린 안건(구현 중 발견): ① `read_neighbor` 는 파일럿 표본이 조각 일부라 이웃이 대부분 없음(rephrase 와 같음) ② 판정·왕복 칸의 전송 결함은 `c2.judge_incomplete` 로 그 자리만 탈락(rephrase 는 run 오류로 올림 — 두 도구의 처리를 맞출지) ③ 판례가 열린 자리(`synth.open_slots`)의 어느 이름에 속하는지 config 에 없음 ④ 이 문서 머리의 「코드·tool.toml 은 아직 없음」은 낡음(계약 문서 소관).


## 구현 회차 메모(2026-11-12, 판 2.3 문답 생성 성공률 최적화 — tool-builder)

설계·진단·되감기 수치는 [`generation-common.md` 「판 2.3 문답 생성 성공률 최적화」](../design/generation-common.md). 계약 문안과 달라진 곳(조율자 확인): ① 프롬프트 판 `qg-2`→`qg-3`(빈칸 문장·표기 보존·빈 값 금지)·`qx-2`→`qx-3`(가장 짧은 구절) — 본문 위 「프롬프트 판」 언급은 옛 판 ② 답 후보 거름 `qakit` `qk-2`(조각난 주체 구·이상한 정의 용어·값이 아닌 숫자는 후보가 아님 — 조각 14%(표본)가 자리 없음이 됨) ③ C1 `c1.form_parse` 가 질문에 남은 빈칸 표지(〔?〕·`[정답]`)도 잡음 ④ C2 판정 인용은 공백·따옴표·부호만 다르면 원문 실제 글로 맞춘 뒤 재대조(`snapped_from` 기록) — 낱말·숫자가 다르면 탈락 그대로 ⑤ `check_question` 응답 꼴 `{passed, problems[쉬운 말], next}`(옛 `failed[{check, detail}]` 대체) ⑥ 생각 샘 검사는 한 턴의 도구 인수 글자도 「눈에 보이는 출력」으로 셈. 레코드·장부·measure 키는 그대로(장부 인용 칸에 선택 키 `snapped_from` 만 추가).

## 판 2.5 회차 메모(2026-11-12 — 교차 판정·판정 점검 목록·문답 새 C1, tool-builder)

변경: 공용 `gencore.py`(gc-2)·`factcheck.py`(fc-6) 사본 갱신(인용 맞춤·도구 호출 인지 생각 샘 비는 공용으로 올라가 qagen 쪽은 얇은 위임) · `paired_models`·`paired_model_specs` · 모델 항목 `request_fields`·`reasoning_channel` · 판정 프롬프트 `qj-3`·skill `qj-base` 5(고정 점검 목록 일곱 항목 — 혼자 서는가·정답 하나·정답 맞음·정답 온전·배울 가치·자연스러운 꼴·조건 보존)·`qj-src-*`·`qj-form-*` 판 올림 · 새 C1: `qg.self_contained` 의 풀리지 않은 지시어(동법·이러한·위 ~·이 사건·법령 이름 없는 제N항에 따라 …), `qg.language_purity` 의 형식 검사(각주 번호 누출·빈칸 표시·잘린 진술·「무엇은 …」 비문), 후보 거르기 `qk-3`(판례의 날짜·절차 날짜·익명 사례 날짜·역할어 정답·날짜 일부 거르기 — 판례 후보가 약 38% 줄어듦, 다른 갈래는 0~7%) · measure `qagen.judge_model`. 설계 정본은 생성 공통 §G15 「판 2.5」 문단, 실측은 `tools/qagen/README.md` 2.5 절.

## 판 2.6 회차 메모(2026-11-13 — 문항 대상 고르기, tool-builder)

변경(qagen 전용 — 공용 `gencore.py`·`factcheck.py` 는 손대지 않음): `qakit` `qk-4`(후보를 문장·값·정답 단위로 더 거름, `cand_penalty` 순위 벌점, 값 바꾸기 개연성 `alt_plausible`·`year_sentence_guard`, `article_without_law`·`law_names_in`, 지시어 표 확장, 형식 검사 확장) · `qg.self_contained` 가 법령 이름 없는 조항 번호를 탈락시킴(「제N조·항·호 가 법령·조례·규칙 이름 없이 글에 있으면 탈락, 조각 법령 이름이 글에 있으면 통과」 — §5 표의 이 행 문안 갱신은 계약 쪽 몫이라 보고에 적음) · 생성 프롬프트 `note` 칸에 이름 없는 조항 안내 · 피드백 문구 · skill 판 올림(`qg-base` 3·`qg-form-truefalse` 3·`qg-form-value-question` 3·`qg-src-precedent` 3·`qg-src-manual` 2·`qg-src-kci` 2 / `qj-base` 6·`qj-form-truefalse` 4·`qj-form-value-question` 3·`qj-src-precedent` 3·`qj-src-manual` 3·`qj-src-kci` 3). 후보를 거르므로 **같은 입력·시드라도 문항 자리가 달라진다**(옛 산출과 열쇠가 다름 — `qakit` 판이 열쇠에 들어 있어 자동으로 새 run). 판례 후보가 크게 줄어듦(파일럿 조각 기준 −33%, 판례 밖 갈래 −5~−13%, 법령·행정규칙 0%) — 사건 처리 결과가 판례 후보의 상당수였기 때문. 설계 정본은 생성 공통 §G15 「판 2.6」 문단. 계약(`tool.toml`·`types.toml`) 바꿈 없음.

## 판 2.8 회차 메모(2026-11-13 — 판례 사실 제외·거짓 값 타당성, tool-builder)

변경(qagen 전용 — 공용 `gencore.py`·`factcheck.py` 는 손대지 않음): `qakit` `qk-5`(판례는 판시사항·판결요지·법리 문장에서만 후보 — `precedent_sections`·`case_fact_reason`; 판례 밖 갈래의 사례·연구 참여자·연습문제·연구 표본 수치·`·` 나열 값·선고/보도/회신 날짜·서지 인용·조각 정답(`answer_fragment`)·「다음 각 목」 정의 거름; 답이 둘로 갈리는 값 `ambiguous_values`; 거짓 값 타당성 `slot_swap_blocked`·`alt_inconsistent`·`sibling_boundary` — 뒤집힌 범위·비율 쌍·나눈 개수·「A 중 B」 순서·문장의 다른 수와 같아짐·알려진 사건 시작 연도 하한·「이내 → 미만」 제거·법령 밖 갈래는 방향이 반대인 경계어 바꿈만) · C1 `qg.self_contained`(법령·행정규칙 제외)가 개별 사건 인물 표지(`individual_case_reference`)와 글에 없는 「다음 각 호·목」(`list_reference`)을 탈락시키고 `unresolved_deixis` 에 「이 중에서·이 가운데」 추가 — **§5 표의 `qg.self_contained` 행 문안 갱신은 계약 쪽 몫**(오류 글: 「개별 사건의 인물·표현 …」「풀리지 않은 지시어 다음 각 호·목(…)」) · 쉬운 말 피드백 문구 · skill 판 올림(생성 `qg-base` 4·`qg-src-precedent` 4 / 판정 `qj-base` 7·`qj-src-precedent` 4·`qj-src-kci` 4·`qj-src-manual` 4·`qj-src-textbook` 3·`qj-form-truefalse` 5·`qj-form-value-question` 4·`qj-form-span-question` 3). 후보를 더 거르므로 **같은 입력·시드라도 문항 자리가 달라진다**(`qakit` 판이 열쇠에 들어 있어 옛 산출과 자동으로 다른 run). 후보 수(파일럿 조각 기준): 판례 −86%·논문 −16%·매뉴얼 −30%·교재 −27%·법령 −2%(정의가 「다음 각 목」 목록인 것)·행정규칙 −1%. 판례는 판시사항·판결요지·법리 문장 위주만 남아 자리가 서는 조각이 36→15/64 로 줄어든다 — **판례 문항 수가 목표에 모자라면 다음 판에서 판결요지 구간에 우선순위를 주거나 판례를 문항 대상에서 뺄지 사람이 정할 일**(추천: 먼저 새 파일럿 감사로 남은 판례 문항의 품질을 본 뒤). 계약(`tool.toml`·`types.toml`) 바꿈 없음. 설계 정본은 생성 공통 「판 2.8」 문단, 실측은 `tools/qagen/README.md` 2.8 절.

## 판 3.0 회차 메모(2026-11-13 — CPT 문답 기준 재정의 D2-0464 + 감사 판 6 추가 범위, tool-builder)

설계·실측은 [`generation-common.md` 「판 3.0 CPT 문답 기준 재정의」](../design/generation-common.md). 변경(qagen 전용 — 공용 `gencore.py`·`factcheck.py` 는 손대지 않음; 새 꼴 대역은 `fakeqa.py` 의 `QagenFakeEngine`): `qakit` `qk-6`(새 꼴 둘·`Slot.fact/bundle`·`assign_slots(forms_per_span)`·`reverse_target`·`rule_sentence_ok`·`article_key`·`application_problem`·`garbled_reason`·`merge_value_sets`·`statement_source_ok`) · C1 `qg.key_named`·`qg.application_ok` 추가, `qg.self_contained` 는 옆 글 의존으로 좁힘(**§5 표 문안 갱신은 이 문서에 이미 반영**) · 판정 점검 목록 V3(`units.QJ_CHECKLIST_V3`)·이유 목록 V3·`ambiguous` 칸 · 프롬프트 `qg-4`·`qx-4`·`qj-4` · skill 판 올림(`qg-base` 5·`qg-form-span-question` 3·`qg-form-truefalse` 4·`qg-form-value-question` 4·`qg-src-*`·`qj-base` 8·`qj-form-*`·`qj-src-*`) + 새 skill 넷(`qg/qj-form-application`·`qg/qj-form-reverse-question`) · 파라미터 `forms_per_span` · measure 네 개 + `qagen.coverage` 확장. 설정 배선(`recipes/police/config/qagen.yaml`·`recipe.yaml`)은 이 회차 범위 밖 — 보고서의 제안 값 참고. 후보를 더 거르고 묶으므로 **같은 입력·시드라도 문항 자리가 달라진다**(`qakit` 판이 열쇠에 들어 있어 옛 산출과 자동으로 다른 run). 계약(`tool.toml` `[parameters]`·`[measures]`)은 `toolspec --write/--sync-copies` 로 다시 만듦. 열린 안건: ① 대리 모델 효과 측정(D2-0464 ④ — 문답 기준 확정 뒤 한 번) ② `key_named`·`general_knowledge` 판정 skill 의 실효과는 원격 파일럿으로만 잼 ③ 행정규칙은 config 에서 아직 null(열려면 사람 결정).

## 판 3.1 회차 메모(2026-11-13 — 작은 고침: 응용 꼴·새 법령 이름 오탐·참거짓 조사, tool-builder)

실제 파일럿(qwen3.5-122b-a10b, 문항 자리 628 · 채택 271 = 43%)의 꼴별 탈락 원인을 저장 호출에서 읽어 고침. `qakit` `qk-7`(열쇠에 들어 있어 옛 산출과 자동으로 다른 run).
① **응용(채택 7/98)**: 첫 시도 98 중 93 이 `qg.application_ok`「문장이 하나뿐」 — 생성 프롬프트의 일반 빈칸 안내(「나머지를 살려 질문으로 쓰십시오」)가 응용 안내(상황 두세 문장 + 질문)와 부딪쳐 모델이 규칙 문장의 빈칸만 의문사로 바꾼 한 문장 질문을 냄. 고침: 응용 전용 빈칸 안내(`units._BLANK_NOTE_APPLICATION`, 「그대로 질문으로 바꾸지 마십시오」) · 한 문장 상황절 허용(`qakit.one_sentence_situation`) · skill `qg-form-application` 판 2(지어낸 예시 둘 + 탈락 꼴) · 재시도 피드백에 예시.
② **`qg.no_new_entities` 법령 이름 오탐(86건 중 85)**: 조각 글에는 법령·규칙 이름 줄이 없고(`출처:` 로만 줌) 아는 이름 표가 약칭 표뿐이라, 질문에 꼭 넣으라는 정식 이름과 그 끝 낱말(「운영규칙」「처리규칙」「관리규칙」)이 새 이름으로 잡힘. 고침: `qakit.own_title_names` — 조각 자신의 이름·약칭의 연속 낱말 부분열(띄어쓴·붙인 꼴)만 알려진 이름으로(공용 `factcheck.py` 는 손대지 않음). 접미를 바꾼 꼴·다른 낱말이 붙은 이름은 계속 잡힘.
③ **참거짓 조사**: 주체·용어를 갈아 끼운 거짓 진술에서 조사가 안 맞음(「방법론는」「집행위원회은」) — `qakit.swap_in_statement(fix_josa=True)` 가 주체·정의 용어 바꿈에서만 뒤따르는 조사(은/는·이/가·을/를·과/와·으로/로)를 새 낱말 받침에 맞춤(값 바꿈은 옛 글자 그대로, postcheck 되돌림은 같은 인자로 왕복). 참거짓 C2 탈락(66)의 대부분은 판정의 `general_knowledge`·`key_named` 라 결정적 규칙으로 못 고침 — 근거 수치는 보고서 참고.


## 판 3.2 회차 메모(2026-11-13 — 응용을 적용 판단으로·질문 한국어·거짓 이름 같은 조각, tool-builder)

설계 배경은 독립 감사 판 9(`work/p3-baseline/audit9`, 두 감사자) — 응용 12 중 10 이 일치 「상황만 씌운 조문 회상」, 엄격 결함 Q022(독일어 질문)·Q024(이웃 조각 이름으로 바꾼 거짓)·Q008·Q030. 변경(qagen 전용 — 공용 `gencore.py`·`factcheck.py` 는 손대지 않음; 두 도구 사본 바이트 같음 유지): `qakit` `qk-8` · 문항 레코드 `gen.application{n, n_text, unit, op, word, rule, x, x_text, fits, label}`(응용만 — 위 §3 `gen` 칸에 이미 반영, postcheck 가 다시 배정한 값·`compare_holds` 와 대조) · 프롬프트 `qg-5`·`qx-5`·`qj-5` · skill 판 올림(`qg-base` 6·`qg-form-application` 3·`qg-form-truefalse` 5 / `qj-base` 9·`qj-form-application` 2·`qj-form-truefalse` 7) · 판정 점검 목록 V4(`units.QJ_CHECKLIST_V4` — `application_judgment` 추가, 여덟 항목).

- **응용(`application`)의 뜻이 바뀜**: 정답 = 「예」/「아니오」(상황 값이 규칙의 기준을 충족하나), 코드가 규칙 문장의 값·경계어와 코드가 정한 상황 값을 비교해 정함. 규칙 문장에 정수 값 + 단위 + 경계어(이내·이하·이상·미만·초과·까지·전까지)가 있는 규범 문장에서만 서고 주체·정의 용어·결론·값 묶음 응용은 없음(**§4.1 ④ 의 응용 문안 「답 = 규칙 문장에서 코드가 자른 구간, 주체 사실은 주체가 해야 하는 일」은 이 판에서 위 문장으로 바뀜 — 계약 쪽이 문안을 맞출 것**). 레코드 정답 글 = 라벨 + 코드가 쓴 한 줄 근거. 왕복 답·판정은 「예」/「아니오」를 대조.
- **C1**: `qg.application_ok` 에 적용 판단 점검(상황 값이 질문에 있음 · 규칙의 값은 질문에 없음 · 값을 묻지 않는 충족 여부 질문 · 반대 방향 낱말 없음) 추가, `qg.language_purity` 에 질문(진술)이 한국어인지(한글 글자 몫 50% 미만이면 탈락), `qg.span_in_source`(`verify_item`)에 거짓 진술의 바꾼 주체·정의 용어가 이 조각 안 낱말인지. **§5 표 문안 갱신은 계약 쪽 몫**(오류 글: 「적용 판단이 없는 응용 …」「질문(진술)이 한국어가 아님 …」「바꾼 이름 … 이 이 조각에 없음 …」). 검사 id 는 늘리지 않음(`tool.toml` 바꿈 없음).
- **후보 문장 거름 둘**: `amends_other_law`(다른 법령을 고치는 개정 조문의 문안 — Q008)·`sibling_item_reference`(형제 호를 가리키는 목록 항목 — Q030). 센 값은 measure `qagen.candidate_drops` 의 `sentence:amends_other_law`·`sentence:sibling_item_reference`.
- **거짓 이름은 같은 조각 안**: 주체·정의 용어 참거짓의 바꿔 넣는 이름을 같은 문서 다른 조각에서 이 조각으로(다른 문장이 같은 내용을 말하면 쓰지 않음). 같은 조각 이름이 더 흔해 이 꼴의 자리가 늘어남(파일럿 조각 기준 10 → 약 45) — 작은 감사 권고.
- **같은 입력·시드라도 문항 자리가 달라짐**(`qakit` 판이 열쇠에 있음): 파일럿 조각 370(500자 이상)·시드 0·조각당 3·사실당 2꼴 기준 응용 123 → 31, 전체 747 → 723. **응용 문항 수가 크게 줄어드는 것은 설계의 결과** — 값 규칙 문장이 드물고 판례·매뉴얼·교재의 값 문장은 규범이 아닌 서술이 많음. 응용 목표 수가 필요하면 다음 판에서 「누가·무엇이 적용되나」(식별형) 응용을 코드가 검증할 수 있는 설계로 따로 짓거나(추천: 먼저 이 판의 새 파일럿 감사로 효과를 본 뒤) 상한을 정할 것. 판례 「법리 → 사실 적용」 응용은 이 판에서 만들 수 없음(D2-0464 ② 의 일부 미구현 — 사람 결정 필요).
- 설정 배선 필요 없음(config 키 추가 없음). `forms_per_span`·`forms` 값은 그대로.

## 판 3.3 회차 메모(2026-11-13 — 감사 판 11 결함 여섯 가지·식별형 응용·주제 이름, tool-builder)

> **판 3.4(D2-0469)에서 이 절의 ②(사건 수치 거짓 바꿈 금지)·③(질문-답 종류)는 「기록만」으로, ④(「또는」 갈래)·⑥(식별형 응용)은 되돌림으로, ⑤ 의 주제 이름 탈락은 기록만으로 바뀜 — 아래 「판 3.4 회차 메모」가 현재 동작.** ①(거짓 이름 명사구)·⑤ 의 법령 이름 키 고침·주제 이름 재료·별표 안내는 그대로.

설계 배경은 독립 감사 판 11(`work/p3-baseline/audit11`, 두 감사자, 판 3.2 파일럿 통과 326/607 에서 40개) — 엄격 결함 일치 Q021(문장 머리 조각 「우선 헌법상의 한계」 가 거짓 이름으로 끼어 비문), 한쪽만 Q031·Q017·Q002, 두 감사자 일치 key_not_named 13개. 변경(qagen 전용 — 공용 `gencore.py`·`factcheck.py` 는 손대지 않음, 두 도구 사본 바이트 같음 유지): `qakit` `qk-9` · 프롬프트 `qg-6`·`qx-6`·`qj-6` · skill 판 올림(`qg-base` 7·`qg-form-application` 4·`qg-src-manual` 4·`qg-src-textbook` 3·`qg-src-kci` 4·`qg-src-law` 4·`qg-src-admrule` 3·`qg-src-precedent` 6 / `qj-base` 10·`qj-form-application` 3·`qj-form-truefalse` 8·`qj-src-manual` 6·`qj-src-textbook` 5·`qj-src-kci` 6·`qj-src-law` 4·`qj-src-precedent` 6). 검사 id·`tool.toml`·`[parameters]`·`[measures]` 는 그대로(새 검사는 기존 검사 id 안의 새 이유 글).

1. **거짓 이름은 온전한 명사구만(Q021)** — `qakit.name_phrase_problem`: 첫 낱말이 접속·시간·방법 부사(「우선·이제·이처럼·이상과 같이·반면에·아직까지·통상」 …)이거나 부사형 첫 낱말(세 글자 이상 「…에」·「…히」)이거나 낱말이 부사어 조사(…에서·…으로·…부터·…까지·…처럼·…같이·…에게·…마다)로 끝나면 명사구가 아님. 주체 후보(`subject_phrase_ok` 가 끝에서 부름)·정의 용어 후보(이유 `definition:<이유>` 로 `qagen.candidate_drops` 에 셈)·참거짓의 바꿔 넣는 이름 후보(`eligible`)·`verify_item`(→ C1 `qg.span_in_source`, postcheck `qg.span_recompute`)이 같은 규칙. 「배치 후 훈련」 같은 정상 명사구는 통과(감사 판 5 의 정상 정답 — 처음 넣었던 「후·때 낱말」 규칙은 이 정상 정답을 떨어뜨려 뺌).
2. **판례 사건 고유 수치의 거짓 바꿈 금지(Q017)** — `qakit.case_holding_context`·`case_value_swap_blocked`: 판례 갈래이거나 문장 안·바로 뒤에 사건 인용(「大判 …」·「대판 …」·「대법원 2001. …」)이 있는 문장의 **경계어 없는 수치**(`number`)는 참거짓의 거짓 값으로 바꾸지 않음(바꿔도 법리가 그대로 참일 수 있음 — Q017 은 매뉴얼이 옮겨 적은 판례 요지). 경계어가 붙은 규범 값(`boundary_pair`, 「N년 이하」)·주체·정의 용어는 이 규칙 밖. 파일럿 조각 기준 참거짓 312 → 294.
3. **질문-답 종류 불일치(Q031)** — 값싸게 잡히는 꼴만 C1: `qakit.answer_kind_problem`(구절·값 질문의 정답이 측정값의 이름 — …회수·횟수·시간·거리·점수·개수·금액·기간·속도·길이·높이·무게·비율·인원·수량 — 인데 질문에 그 값을 묻는 말(몇·얼마·언제·횟수·시간·측정·기록…)이 없음 → `qg.answer_not_in_question` 의 이유 글 「정답 …은 측정값의 이름인데 질문이 그 값을 묻는 꼴이 아님」). 그 밖의 어긋남은 판정 skill `qj-base` 10 의 `answer_correct` 예시(「…자세로 돌아가게 해야 하는 것」 에 「측정회수」)로 넘김(효과 미측정).
4. **응용 「또는」 갈래(Q002)** — `qakit.or_condition`: 응용의 값이 조건절의 「A 또는 B」 갈래이면(조건절에 또는·혹은·이거나·하거나가 있거나, 값 앞뒤 열 글자 안에 있음) 상황 값을 이 갈래를 채우는 쪽(「예」)만 만들고(`app.or_cond=true`), 정답 글도 「규칙이 정한 기준의 한 갈래는 …이 갈래를 충족합니다(요건이 「또는」으로 이어져 한 갈래만 충족해도 됩니다)」. 「아니오」 를 단정해야 하는 자리는 만들지 않음. 프롬프트 안내 5번·판정 후보 줄·skill 에 같은 뜻.
5. **지식 열쇠 이름 밝히기** — (a) **원천 필드 이름 고침**: 실제 원천의 법령 이름 키는 `법령명_한글`·`법령명약칭`(밑줄)인데 `units.law_title`·`law_name_table` 은 옛 키 `법령명한글`·`법령약칭명` 만 읽어, 파일럿 법령 조각 64 중 41(64%)이 법령 이름 없이(`출처:` 줄 없음, `qg.key_named` skip) 돌았음 — 두 키 모두 읽도록 고침(고친 뒤 64 전부 이름 있음). 별표 조각은 `별표제목`·`별표번호`·`별표가지번호` 에서 `Chunk.annex` 를 만들고 안내에 「별표 28 운전면허 …」 를 줌. (b) **주제 이름**(교재·논문·매뉴얼): `units.attach_topics` 가 문서 단위로 조각 안 머리글·앞 조각의 마지막 머리글·문서 제목(문서의 첫 머리글)·파일 이름의 한글 제목(교재 「강력범죄수사론.pdf」)을 정리해(`qakit.clean_heading` — 번호·개정 표지·쌍점 걷음, 30자 넘는 머리글은 설명 문장이라 제외) 프롬프트 `지식의 열쇠` 안내에 「주제 이름 「…」 또는 「…」 중 하나」 로 줌. (c) **검사**: `qg.key_named` 가 이 갈래에서 질문(진술)에 주제 이름의 핵심어(`qakit.topic_keywords` — 조사·일반어 걷음) 하나라도 있거나 법령·규칙 이름이 있으면(`qakit.law_named` — 「…특례법에」·「…국가보안법상」 포함, 「관련법」·「동법」·「방법」 은 제외) 통과, 핵심어가 하나도 없으면(영문 제목뿐 등) skip. 판례·법령은 이 점검 밖(법령은 기존 법령 이름 + 조문). 별표는 법령 이름을 요구(별표 이름은 안내만 — 별표 이름까지 요구하면 감사 정상 문항이 떨어짐).
6. **식별형 응용** — 정답이 코드가 규칙 문장에서 자른 **주체 또는 조치**: `qakit.ident_spec`(조건절이 있는 규범 문장을 (a) 「주체는 [조건] [조치]」·(b) 「[조건] 주체는 [조치]」·(c) 「[조건] [조치]」(주체 없음 — 조치만)로 나눔. 조건절 6~100자·조치 6자 이상 100자 이하, 조치가 정답이면 60자 이하. 「다만」·「다음 각 호」·지시어(「이 사실」「이를」「위」)·조치 안 조항 번호·조건절 안 다른 주제(「임시회의는」)·서술어 없는 문장은 거절) · `ident_slot_info`(판례 제외, 법령 밖 갈래는 의무·금지 표지가 있거나 기관·직위 주체의 「할 수 있다」 만, 주체 문항·조치 문항은 `sha256("idv:<시드>:<자리 id>")` 로 번갈아). 동반 꼴 `application` 이 사실(정답 구간)의 종류와 상관없이 그 문장이 식별형이 될 수 있으면 서고(숫자 값 응용이 먼저), 식별형이 서는 문장은 사실 고르기에서 먼저(순위 보너스). 답 구간 = 주체 또는 조치 구간(조치가 정답이면 주체가 `anchor` 로 질문에 밝혀져야 함), 레코드 `gen.application = {mode:"ident", ask, subject, cond, duty}`, 정답 글 = 「<구간>. 규칙: 「<규칙 문장>」」. C1 `qg.application_ok` 에 `qakit.ident_judgment_problem`(의문형 · 묻는 말(주체: 누구·어느 기관 / 조치: 조치·무엇을 하여야) · 묻는 문장이 「이 상황에서」·「이때」 로 상황을 가리킴(상황을 지우면 성립하지 않음) · 상황이 조건절의 내용어 어간 절반 이상을 말함 · 조치 문항은 상황이 조치를 그대로 말하지 않음 · 주체 문항은 질문에 규칙의 조치가 있음)과 기존 `qg.answer_not_in_question`(정답 노출)·`qg.fact_preserve`(규칙에 없는 수치 금지). 왕복 답은 상황이 아니라 규칙 문장의 주체·조치 구절(`qx-6`), 판정 후보에 조건절·조치·정답 종류 줄과 확인 항목(조건 충족 사실만·정답 노출 없음·상황을 지우면 정답 불가·도출). postcheck 는 `gen.application` 의 정보와 정답 구간이 다시 배정한 것·규칙 문장에서 자른 구간과 같은지 대조.
- **같은 입력·시드라도 문항 자리가 달라짐**(`qakit` 판이 열쇠에 있음). 파일럿 조각 370(500자 이상)·시드 0·조각당 3·사실당 2꼴 기준 꼴별 자리 수(옛 `qk-8` → 새 `qk-9`): 합계 723 → 699 · 참거짓 312 → 294 · 구절 94 → 87 · 값 234 → 233 · 역방향 44 → 39 · 객관식 8 → 7 · **응용 31 → 39**(숫자 값 응용 31 → 33(그중 「또는」 갈래 4) + **식별형 6**(주체 4·조치 2) — 규칙 문장(436) 가운데 조건 표지가 있는 규범 문장은 64, 코드가 주체·조건·조치로 나눠지는 것은 17 안팎이라 자리 수 자체가 자료에 묶임). 응용이 늘어도 목표 수에는 모자라면 다음 판 후보: 조건절 없는 주체 규칙(「…은 …을 통보하여야 한다」)에 쓸 상황 재료를 코드가 정하는 방법·판례 「법리 → 사실 적용」 응용(D2-0464 ② 의 남은 부분 — 사람 결정 필요).
- 설정 배선 필요 없음(config 키 추가 없음). **옛 코드 사고 한 줄**: 법령 이름 키 오독은 `rephrase` 의 `units.py`(약칭 표 `law_full_name`)에도 같은 `법령명한글` 키로 있음 — 이 회차 범위 밖이라 고치지 않고 보고.

## 판 3.4 회차 메모(2026-11-14 — 규칙 정리 D2-0468 ⑤·D2-0469, tool-builder)

설계 근거는 정리안 `docs/research/2026-11-14_qagen-rule-consolidation.md`(규칙 59줄 전수 + 개발 묶음·파일럿 장부 측정)와 장부 D2-0468·D2-0469. 코드는 qagen 전용 파일(`qakit.py`·`units.py`·`checks.py`·`feedback.py`·`fakeqa.py`·`factmeasure.py`·`cli.py`·skill·프롬프트)만 고침 — **공용 `gencore.py`·`factcheck.py` 는 손대지 않음**(rephrase 와 바이트 같음 유지). `qakit` `qk-10` · 프롬프트 `qg-7`·`qx-7`·`qj-7` · skill 판(`qg-form-application` 5·`qj-form-application` 4·`qj-base` 11·`qj-form-truefalse` 9·`qg-src-{precedent 7, kci 5, manual 5, textbook 4}`·`qj-src-precedent` 7).

1. **되돌림(판 3.3 응용 변경)** — 식별형 응용(`ident_*`·`assign_slots` 식별형 가지·`ident_judgment_problem`·`SlotUnit.ident`·`checks.post_items` 식별형 재계산·`fakeqa` 식별형 응답·피드백 문구)과 「또는」 갈래(`or_condition`·`compare_spec` 의 `or_cond`·`pick_situation`·`application_explanation`·`_APPLICATION_OR_NOTE`)를 지우고 `FORM_KINDS["application"]` 을 `("number", "boundary_pair")` 로, 사실 고르기 정렬의 식별형 가산을 지움 → **판 3.2 의 값 비교 응용(예/아니오)과 같은 동작**. 프롬프트·응용 skill 은 판 3.2 문안(`git show 51cf1f9`)에 판 번호만 올림. 시험 지문 `PREC_TEXT` 도 판 3.2 것으로 되돌림.
2. **남김** — 법령명 키 고침(`법령명_한글`·`법령명약칭`)·주제 이름 재료(`attach_topics`·`topic_keywords`)·별표 안내·거짓 이름 명사구(`name_phrase_problem`).
3. **주제 이름 고침** — (a) `units.topic_names` 가 **조항 제목(「제N조 …」)·숫자로 시작하는 머리글·정답 구절과 겹치는 이름**을 뺌(`topic_name_usable`, 조항 제목이 유일한 이름이면 안내 없음) (b) `qg.fact_preserve` 비교 전에 질문 속 **법령 이름·별표 표지·별표 제목·주제 이름을 가림**(`units.mask_names` — 이름 그대로만 가리고 이름 밖의 숫자·부정·경계어는 그대로 비교, 공용 `factcheck` 변경 없음) (c) 주제 이름 없는 질문은 **탈락이 아니라 기록만**(`units.topic_name_note` → `info.recorded`). 법령 이름·조문 번호·핵심어 요구(`key_named_check`)는 그대로 탈락.
4. **기록만**(탈락·자리 막기 없음, 발동은 `qagen.rules_recorded` measure 와 채택 문항의 `meta.gen.recorded` 에 남음) — `case_value_swap`(판례 사건 문장의 경계어 없는 수치를 바꾼 거짓 — `eligible` 이 막지 않고 자리에 `extra.recorded`, `verify_item` 의 `stratum` 인자·검증 삭제) · `answer_kind`(질문-답 종류 어긋남) · `generic_role_answer`(법령 밖 갈래의 일반 역할어 정답 후보 — 후보에 남기고 `extract_candidates(recorded=)` 에 셈, 법령 갈래의 순위 벌점은 그대로) · `topic_name_missing` · (`bm25_retrieve` 는 문턱 null 로 이미 순위만 기록 — 변경 없음).
5. **삭제** — 0발동 둘: 익명·사건 금액 3종(`anonymized_case_value`·`anonymized_subject`·`case_amount`)·`conclusion:case_specific`(둘 다 문장째 거르는 `case_fact` 가 먼저 걸러 옴). **삭제 전후 자리 집합 동일을 확인**(파일럿 조각 370 705 자리 = 705, 둘째 묶음 607 = 607 — 삭제한 규칙을 되살려도 발동 0).
6. **통합 8**(동작 같음) — ① 문서 번호: 문장 단위·값 단위 거름을 한 이유 `doc_number` ② 사건 사실 12 → 4 묶음(`case_party`·`case_reference`·`case_event`·`not_a_statement`) ③ 숫자 11 → 4(`citation`·`code`·`conditional_word`·`number_list`, `amendment_marker` 는 삭제) ④ 날짜 6 → 4(`procedural_date`→`case_date`, `partial_date`→`event_date`) ⑤ 조각 이름 4종 → `answer_phrase_problem` 한 함수·이유 `answer_phrase:<…>` ⑥ 문맥 귀속 + 풀리지 않은 지시어 → `unresolved_references` 한 호출 ⑦ 언어·형식(`qg.language_purity`)은 이름만 둘로 나눠 문서화(코드는 이미 둘) ⑧ 판정 `application_judgment` 는 C1 적용 판단과 한 기준으로 문서화·식별형 문안 삭제. **선언된 검사 id(`qg.no_context_attribution`·`qg.language_purity` 등)는 그대로** — 선언을 줄이는 것은 계약 몫(보고).
7. **서지 질문 오탐** — `metadata_question` 이 조건·기한 문맥의 `결정일`(`…결정일부터·로부터·까지`)·`발행`(`…발행하는·하여·하면·되는`)은 서지가 아니라 봄(`_META_CONDITIONAL`). 진짜 서지(`결정일은 언제`·`발행 연도`·`발행처`·`발행한 출판사`)는 계속 걸림. 계약 상수 `METADATA_PATTERNS_V1` 자체는 그대로.
8. **선언**: `tool.toml` measure `qagen.rules_recorded`(`{candidate{generic_role_answer}, slot{case_value_swap}, c1{answer_kind, topic_name_missing}, slots_seen}` — 코드가 돈 단계의 0 은 사실)를 더하고 `toolspec --sync-copies` 로 `meaning.py` 를 다시 만듦. 위 measure 와 `gen.recorded` 는 계약 절 「measures」 줄에 아직 안 적힘 → 계약 설계자 확인.

**규칙 수**(정리안 표 기준 59줄): 되돌림 3(#28·#29·#46) · 삭제 2(#13·#19) · 탈락 → 기록만 5(#16·#24·#34·#39 주제 이름·#47 은 이미) → **탈락시키는 규칙 줄 59 → 49**, 통합 8 은 이유 이름으로 환산해 파일럿 조각 370 의 후보 거름 이유 이름 **50 → 35**(둘째 묶음 47 → 32), 이유별 합 1,505 → 1,502(−3 = 일반 역할어 후보 3 이 남음).

**오프라인 재생**(원격 호출 없음. 개발 묶음은 두 감사자 라벨 180문항 — audit4(audit6 새 기준)·9·11·13, audit5 는 다르게쓰기 표본이라 제외. **개발 묶음 18 결함은 고치는 데 이미 쓴 표본이라 낙관적이고 결함 수가 적어 표본 오차가 큼**):

| 지표 | 판 3.2 코드 | 판 3.3 코드 | 판 3.4 코드 |
|---|---|---|---|
| 파일럿 저장 기록 재생 첫 C1 통과 | 482/607 = 79.4% | 413/583 = 70.8% | 443/556 = 79.7% (계획에서 사라진 27 자리 제외 — 같은 556 자리에 판 3.3 코드는 72.5%) |
| 파일럿 조각 370 자리 수(합 / 참거짓 / 구절 / 값 / 역방향 / 객관식 / 응용) | 723 / 312 / 94 / 234 / 44 / 8 / 31 | 699 / 294 / 87 / 233 / 39 / 7 / 39 | 705 / 304 / 87 / 233 / 41 / 9 / 31 |
| 둘째 조각 묶음(`ebfd899c477d` 370조각) 자리 수 | 600 | 599 | 607 |
| 개발: 결함 18 중 막음 | 12 | 14 | 13(`key_named` 주제 이름 기록만으로 a9Q024 를 잃음 — 정리안 §2-4 의 「빼도 14 → 13」과 같음) |
| 개발: 갈림 10 중 막음 | 2 | 5 | 2 |
| 개발: 정상 152 중 막음(그중 C1 발동) | 44(23) | 73(56) | 45(25) |

판 3.4 의 첫 C1 탈락 칸(같은 556 자리, 옛 → 새): `fact_preserve` 70 → 36 · `key_named` 10 → 1 · `no_metadata_question` 10 → 6 · `answer_not_in_question` 22 → 21 · 나머지 같음. 새로 걸리는 정상 0(통과 → 탈락 없음), 탈락 → 통과 40(`fact_preserve` 29·`key_named` 6·서지 4·종류 1). `self_contained` 34 는 줄지 않음 — 조항 제목 안내를 뺐어도 모델이 매뉴얼 본문의 조항 제목을 그대로 옮겨 쓰는 것은 막지 못함(보고). 판정(`qj-*`) 효과는 모델 호출이 필요해 미측정.

**시험**: `tests/test_v34_cleanup.py`(되돌림·주제 이름 고침·이름 가림·기록됨·삭제·통합·서지 패턴·종단·감사 판 11 재생, 시험마다 음성 대조) · `test_v33_fixes.py`(남은 3.3 시험만) · 옛 시험의 판 번호·skill 판·거름 이유 이름 핀 갱신. `test_v33_fixes.py` 55 → 28(식별형·「또는」·기록만으로 바뀐 27건 지움·`test_v34_cleanup.py` 47건 신규), 전체 439 → 459.

## 생성 엔진 이행 단계 2 회차 메모(2026-11-14 — 묶음·플러그인·검증기 정본·열쇠 식 판 2, 도구 계약 판 2, tool-builder)

- **하네스·skill 자리 절의 새 정본**: 설계 [`generation-engine.md`](../design/generation-engine.md) §E3~§E7. skill·프롬프트(생성·왕복·판정)·출력 스키마 넷(질문·진술·왕복·판정)·LLM 도구 정의 일곱·판정 점검표(V4)·결정 검사 목록·꼴 목록(`forms.yaml`)·레코드 꼴은 **`tools/qagen/pack/`**(생성기 묶음 `cpt-qa`)의 **파일**이다. skill 폴더 이름(`qg-base`·`qj-form-mcq4` …)은 그대로. 동작은 같다 — 호출 열쇠 2,214/2,214·단위 959·레코드 330 차이 0(재생 동등성, 허용 차이만 §E9.5).
- **왕복 일치 규칙 = 검증기 정본 `packages/pmodel-verify` 의 `qa-roundtrip-1`**(옛 `qakit.roundtrip_match` 를 **동작 그대로** 옮김 — 옛 소스를 박제한 오라클과 2,000건 넘는 격자 대조). `qakit.roundtrip_match` 는 사본을 부르는 얇은 함수만 두고 `ROUNDTRIP_EXTRA_CHARS` 는 정본으로 갔다. 도구는 `Registry.add_verifiers` 로 사본 표를 받아 묶음 `verify: [qa-roundtrip-1]` 이름으로 고르고, 검증기 소스 sha256 이 `checker_version`(과 `units.json verifiers`)에 든다.
- **도구 계약 판 2**(`contract_version = 2`, 소스 지문 범위 `[src, pack]`)·열쇠 식 판 2·열쇠 쪽 표지(`params.py KEY_SIDE`)·분류 기준 한 줄(GE38)은 rephrase.md 같은 회차 메모와 같다. 이 도구에서 요청 쪽 = `strata`·`qa_rules`·`boundary_terms`·공통 칸(`harness`·`*_max_model_calls`·`judge_max_tokens`·`self_check_tool`·`sampling`·`seed`), 검사 쪽 = `bm25_k`(`fact_checks` 는 자기 점검 도구 `check_question` 이 읽어 요청 쪽에도 듦), 실행 쪽 = 자리 목록만 바꾸는 `forms`·`open_slots`·`max_items_per_chunk`·`forms_per_span`·`covered`·`min_chars` 등. 오류 `pack_invalid`·`pack_version_not_bumped`·`plugin_unknown` 을 더하고 `purpose_not_open` 을 지웠다. measure `qagen.pack` 을 더했다.
- **플러그인**: `plugins_request.py`(units·span·assign·context·feedback·llm_tool)·`plugins_check.py`(check·breaker·record)가 이름만 올린다. **qakit 은 등록표를 import 하지 않고** `plugins_request` 가 `qakit.assign_slots` 를 감싸 `span` 으로 올린다(GE16 — derive 에 사본이 없음). **남은 일**: 구현 대부분이 아직 `units.py` 한 모듈이라 요청 쪽·검사 쪽 import 닫힘이 사실상 같은 파일 집합을 센다(어느 쪽을 고쳐도 두 열쇠가 모두 바뀌는 보수적 방향 — rephrase 는 `rpreq`·`rpchk` 로 갈랐음). 갈라내기는 다음 회차.
- **지운 것/옮긴 것**: 공용 사실 검사 `factcheck.py` 사본(엔진 정본 한 곳으로) · 엔진 점검표 상수와 용도 등록표 · 코드 안 스키마·도구 문안·프롬프트 파일(→ `pack/`). 시험: `test_shared_modules_identical` 에서 `gencore.py`·`factcheck.py` 를 빼고 사본 시험(`test_vendored_engine_copy_matches_its_release`)을 더했고, `QJ_REASONS_V1`·`RJ_REASONS_V1`(옛 판 박제)은 `tests/qagen_testlib.py` 로, 용도 열림 시험은 어휘·묶음 용도 시험으로 옮겼다.


## 생성 엔진 이행 단계 2 보완 회차 메모(2026-11-14 — 공통 흐름을 엔진으로 + units.py 분리(GE47), tool-builder)

- **단위 흐름이 엔진으로**: 옛 `units.py` 의 `process_slot`·`gen_attempt`·`roundtrip`·`judge_candidate`·`run_probes` 를 지우고 `cli.py` 가 `units.runtime_of(env)` → 엔진 `run_pack_unit`·`run_pack_probes` 를 부른다. 왕복 답은 엔진의 **solve 칸**(역할 judge, 호출 칸 이름 `roundtrip`)+**verify 칸**(검증기 `qa-roundtrip-1`)으로 돈다. 묶음 `pack.yaml` 은 판 3.5 로 올림(요청 바이트는 그대로 — 맥락 플러그인 이름 `qg.slots`·`flow.solve.prompt/cell/c2_key`·`flow.verify.reason`(옛 탈락 이유 `c2.roundtrip_mismatch`)·`flow.judge.record_fields: [ambiguous]` 선언만 바뀜). 꼴별 스키마·최종 답 도구는 `forms.yaml` 이 가르고 글 칸은 스키마의 문자열 속성이 하나뿐이면 그 속성(`question`·`statement`)이다.
- **`units.py` 분리(GE47)**: 1,942줄 한 모듈을 `qgtypes.py`(공용 타입 — 조각·문항 자리·`final_text`·`candidate_text`)·`qgreq.py`(요청 쪽 — 프롬프트·도구·피드백·엔진 호출 꼴 감싸기)·`qgchk.py`(검사 쪽 — C1 결정 검사·근접 중복·망침·레코드)·`units.py`(접착 425줄 — `RunEnv`·열쇠 식 입력·`runtime_of`·옛 이름 다시 내보내기)로 갈랐다. 검사 쪽 닫힘에 `qgreq` 가 없고 요청 쪽 닫힘에는 검사 코드가 있다(시험 `test_request_and_check_modules_are_split_by_import_closure`).
- **검사 순서**: `checks.yaml` 이 옛 `text_checks` 가 지적을 내던 순서이고(`qgchk.CHECK_ORDER` 와 시험이 대조), 글 꼴 검사 `c1.form_parse`(빈칸 표시·참거짓 진술 꼴)가 엔진 내장 항목과 같은 이름의 검사로 목록 맨 앞에 든다. 한 검사가 같은 글에서 지적을 여러 번 낼 수 있어 `check` 플러그인은 목록을 돌려줄 수 있다(엔진).
- **새 파라미터** `loop_runner`·오류 `role_model_not_allowed`(rephrase.md 같은 회차 메모와 같음).
- **동등성(원격 0)**: `replay_diff` 로 기준 장부 `3ca83ba5252c`(+짝 `a8d7992581b5`)를 다시 돌려 호출 2,214/2,214 열쇠·차례 같음, 보낸 호출 0, 단위 줄 959·문항 줄 330·calls 줄 2,214 차이 0. **허용한 차이 하나**: measure `qagen.judge_probe` 에 칸 `caught_by_kind`(망침 갈래별 잡은 수)가 더해진다 — 엔진 공용 망침 칸이 다르게쓰기와 같이 내는 값(이름만 허용, 나머지 칸은 같아야 함 — `replay_diff.ALLOWED_MEASURE_ADDED`).


## 생성 엔진 이행 단계 3 회차 메모(2026-11-14 — 공통 명령 틀 `gencli`, 엔진 gc-6, tool-builder)

- **옮긴 것**: rephrase 와 같다 — `cli.py` 의 `_run_generate`·끝점 0번 검사·단위 장부 머리·공통 measure 조립, `checks.py` 의 공통 precheck/postcheck, `params.py` 의 공통 칸(엔진 `GenParamsBase`), `units.RunEnv` 의 공통 몫(엔진 `RunEnvMixin`). 남은 도구 고유 몫: `cli.py` = 조각 → 문항 자리 배정(`_prepare`)·조각/자리 두 층 단위 장부 줄·고유 measure(덮음·꼴 혼합·왕복·BM25·사실 덮음·몫 미리 셈)·`GenTool` 등록(`covered` 입력·`dedup_pass` 훅·`verifiers` 머리), `checks.py` = 문답 고유 검사(`qg.*`·자리/조각 줄 상태 기계·`covered_findings`).
- **`compare` 는 qagen 에 열지 않았다**(엔진 `compare` 는 rephrase 만 `compare_enabled=True`). 열려면 `GENTOOL.compare_enabled=True`·`tool.toml commands`·`[commands.compare]`·`consumes arms`·`USED["compare"]`·`params arms/audits` 가 필요하다 — 선택지로만 보고함.
- **플러그인 꼴·시험**: `qg.units`(첫 인자 `PluginCtx` — 순수 함수 `plan_slots` 는 그대로, 등록용 `plan_slots_plugin` 이 감쌈)·`qg.span`(첫 인자 `PluginCtx`). 시험 `test_plugin_reads_params` 가 **`qg.cpt_record` 가 `purpose` 를 선언 없이 읽음**을 잡아 `reads_params` 에 더하고 플러그인 판을 2→3 으로 올렸다(검사 쪽 기술자만 바뀜 — `checker_version` 만 달라짐).
- **`endpoint.roles`**: `tool.toml [precheck] items` 에 추가(rephrase 와 같음).
- **동등성(원격 0)**: 기준 장부 `3ca83ba5252c`(+짝 `a8d7992581b5`) 재생 — 호출 2,214/2,214 열쇠 같음, 보낸 호출 0, calls 줄·단위 줄 959·레코드 330 차이 0, measure 차이 0. `output/` 변경 0.
- **줄 수**: `cli.py` 1,084→517 · `checks.py` 1,183→722 · `params.py` 424→153 · `units.py` 425→254. (qagen `units.py` 의 다시 내보내기는 시험 호출부가 많아 이번 회차에 안 지웠다 — 남은 일.)

## 판정 방식 비교 회차 2 구현 메모(2026-11-15 — 엔진 gc-7, tool-builder)

- **명령 셋 구현**: `audit_import`·`rejudge`·`judge_compare` 는 엔진 공통 명령(`GenTool` 깃발 `audit_enabled`·`rejudge_enabled`). 도구 몫은 시트 꼴 훅(`auditsheet.py` — `AuditHooks`)과 개발 묶음 행 → 판정 입력 훅(`rjcand.py` — `judge_candidate_of`) 둘뿐이다.
- **판정 탭 검증(원격 0, 기준 장부 재생)** ㉠: `current` 갈래를 `replay` 로 돌리면 문답 — 판정 항목 467·통과 331(판정 뒤 중복 제거 1건 전 — 기준 채택 330)·탭 열쇠 1,456/1,456(판정 825 + 왕복 525 + 망침 106)·보낸 호출 0, `rejudge.current_matches_base`·`rejudge.base_judge_covered` 통과.
- **`rejudge.current_matches_base` 의 범위(GE93)**: **기준 장부 항목에 대해서만** 장부 판정과 100% 같고 그 항목의 호출 열쇠가 모두 기준 장부에 있어야(보낸 호출 0) 한다. 개발 묶음 전용 항목(원격)은 대상이 아니다.
- **기준 재생 음성 대조**: 검사 하나를 뺀 도구 사본으로 돌리면 기준에 없는 요청이 나와 판정 전에 `rejudge_base_mismatch`(`rejudge.base_replays`, 끝 코드 2)로 멈춘다(문답 사본 ㉠).
- **감사 입력 금지(GE81)**: `audit.forbidden_in_pilot` 은 엔진 `gencheck.audit_forbidden_findings` 로 옮겨 `generate` 명령에만 적용한다(`audits` 칸은 공통 파라미터 — rejudge·judge_compare·compare 가 받음).
- v1 에서 가져온 것·버린 것: 해당 없음(v1 에 판정 방식 비교 명령이 없음 — 개발 묶음 감사 폴더 꼴만 v2 파일럿 회차들의 산물).

## 판정 방식 비교 회차 4 메모(2026-11-15 — 엔진 gc-8, tool-builder, D2-0486)

- 문답 묶음은 그대로(D2-0486 ② — 판정은 지금 방식 유지). 엔진 사본만 gc-8. 기준 장부 `3ca83ba5252c` 엄격 재생 ㉠: 호출 2,214/2,214 열쇠·차례 같음, 단위 줄·레코드 줄·measure 차이 0, 보낸 호출 0(`units.json` 의 `inputs` 에 재생 입력 `reuse` 가 더해지는 것만 — 재생 run 의 정상 차이).
- **개발 묶음 새 통과분 꼴(audit17)**: 시트 `{id, source, original, candidate}`(candidate = 옛 후보 블록과 같은 「질문:/진술: …」 글 — `_old_candidate` 로 읽음) + 열쇠 `{id, item_id, arms, unit_id}` → 층위 `new_pass`, 행 `origin.item_id` 로 판정 항목에 붙음.
- v1 에서 가져온 것·버린 것: 해당 없음.

## 판 3.5 회차 메모(2026-11-15 — D2-0492 ② 「A」 한 번만 고침, tool-builder)

사람 결정 D2-0492 ②: 확인 표본(audit19, 두 감사자 일치 결함 18/80 = 22.5%)에서 원인이 분명한 두 가지만 고치고 다른 시드의 새 표본(chunk_confirm2 → qagen_confirm2)으로 한 번 더 확인한다. 묶음 `pack.yaml` 의 version 은 **"3.6"**(직전 "3.5" 는 엔진 이행 때 선언만 바꾼 판이라, 사람이 부르던 「문답 판 3.4 → 3.5」가 묶음 version 으로는 3.5 → 3.6 — 같은 글자를 다시 쓰면 precheck `pack.version_bumped` 가 거부).

- **(가) 주제 이름 안내 끔**: 새 파라미터 `topic_name_hint`(기본 false, §7). 감사의 주제 이름 결함 7(M005·M031·M070·M075·M107·M112·M113)은 모두 **근거 문장 뒤에 오는 머리글(다음 절)**을 붙인 것이었다 — 원인 ㉠: `attach_topics` 의 「문서 제목」은 입력에서 그 문서의 첫 조각이 가진 첫 머리글인데, 확인 표본은 문서마다 조각 하나만 뽑혀 그 「제목」이 실제로는 그 조각 중간의 절 제목이었다 — 근거 문장 앞에 머리글이 없으면 그 이름(근거 문장 **뒤**의 절)이 안내로 나갔다(예: M005 조각의 머리글 「2) 고객만족도와 조직성과」가 문서 제목으로 잡힘, `lead_head` 는 비어 있음). 고치지 않고 기능을 끈다(사람 결정). `attach_topics` 를 부르지 않으면 재료가 비어 안내·기록만 규칙·이름 가리기가 함께 빠진다(`cli._prepare`·`checks.Inputs` 두 곳 — 생성과 postcheck 재검사가 같은 값). 생성 skill(`qg-src-*`)의 「안내에 주제 이름이 있으면」 문단은 조건부라 그대로 두었다(생성 칸 요청 바이트가 1번 변경 밖에서 바뀌지 않게).
- **(나) 판정 대조 표**: 판정·망침 칸에 새 context 플러그인 `qg.align`(`qgalign.py`, 등록 `plugins_judge.py` — 요청 쪽 등록 모듈의 닫힘 지문을 흔들지 않게, 다르게쓰기 `rp.align` 과 같은 이유)이 자리 `aligned_pairs`·`pair_count` 를 준다. 짝 셋(결정적): ① 근거 문장 ↔ 질문(진술) ② 정답(참거짓 거짓이면 원문 값 ↔ 바꾼 값 + 「근거 문장에 바꾼 값을 넣은 글」, 응용이면 규칙의 기준 ↔ 상황의 값) ③ 출처 위치(법령 이름 · 본칙/부칙 머리글 · 조문 제목 줄 · 별표 · 바로 앞 머리글 + 근거 문장 뒤 첫 머리글) ↔ 질문이 밝힌 출처 이름. 망침 칸은 후보 블록의 「질문:/진술:」·「정답 구절:」 줄을 읽어 망친 글을 그대로 싣는다. 판정 프롬프트 qj-8·스키마에 `pairs`(짝마다 ok·items) — 점검표 **V5** = V4 여덟 + `position_kept`(출처 위치) + `false_value_false`(거짓 값이 원문과 함께 읽어도 정말 거짓이고 성립하는가), `conditions_kept` 에 주체·한정어·기산점을 명시. 이유 코드는 그대로(새 항목의 결함은 condition_changed·wrong_answer). `flow.judge.record_fields` 에 `pairs` 를 더해 단위 줄 c2 에 짝 판정을 기록만 한다(감사 대조용 — verdict 에 영향 없음). skill 판: qj-base 12·qj-src-kci 7·qj-src-manual 7·qj-src-textbook 6(주제 이름 문단 — 절 제목은 꼭 밝힐 필요 없고, 밝혔다면 실제 절이어야 함).
- **판정 방식 = 도구 반복 그대로 + 대조 표**(설계 범위 안의 결정). 조율자 추천은 다르게쓰기와 같은 「한 번 호출 + 짝 표」였으나: ㉠ 이 도구에서 잰 유일한 비교는 도구 반복 → 한 번 호출(짝 표 없음)에서 판정 통과분 결함 5.1% → 10.8%(D2-0486)로 반복이 결함을 막고 있었다는 것뿐이고 ㉡ 다르게쓰기에서는 반복 → 한 번 호출 차이가 작고(21.4% → 19.1%) 개선은 짝 표에서 왔다(→ 13.5%). 두 측정을 함께 받치는 조합은 「반복 + 짝 표」다. ㉢ 사람 결정 D2-0486 ②·D2-0488 ① 이 문답 판정 방식을 「지금 방식(반복) 유지」로 두 번 정했고 D2-0492 (나) 는 대조만 더하라고 했다. ㉣ 한 번만 확인하는 회차라 결함을 막던 장치를 빼는 위험을 지지 않는다. 대가: 판정 비용은 지금과 같은 수준(한 번 호출보다 큼) — `loop.judge`·`judge_max_model_calls` 그대로.
- **오프라인 확인(원격 0)** ㉠: 확인 표본 장부(qagen-confirm-units v2 `6172ca6fb14f`)의 첫 시도 생성 칸 사용자 메시지 587개를 지금 코드로 다시 지으면 `topic_name_hint=true` 에서 587/587 바이트 같음(방법 검증), 기본(끔)에서 322 개가 바뀌고 265 개는 그대로 — 바뀐 322 개는 모두 장부에 「주제 이름 「…」」 안내가 있던 자리. audit19 판정 통과 80 중 결함 18: 주제 이름 안내가 있던 자리 13(생성 요청이 바뀜), 그중 결함 원인이 주제 이름뿐인 7 은 원인이 없어짐(새 글은 원격이라 미측정), M039·M080 은 절 이름 외 다른 결함(성립 불가 거짓 값·비문)이 남음. 나머지 9(M007 기산점·M009·M016·M032 거짓 값 여전히 참·M035·M059 성립 불가 거짓 값·M072 비문·M111 부칙/본칙·M118 범위 넓힘)는 판정 몫 — 대조 표가 짝으로 직접 드러내는 것 6(M007·M032·M035·M059·M111·M118), 효과는 원격이라 미측정.
- v1 에서 가져온 것·버린 것: 해당 없음(v1 qa 생성기에 판정 대조 표·주제 이름 안내가 없음).

## 판 3.5 사후 재검사 고침 메모(2026-11-15 — 확인 표본 2 사후 검사 실패 1건, tool-builder)

- **원인** ㉠: `qg.recheck` 는 거짓 참거짓 진술을 정방향 바꿈의 역(`swap_in_statement(최종 진술, 바꾼 값, 정답 구절)`)으로 되돌려 모델이 쓴 참 진술을 다시 짓는데, 역치환은 바꾼 값이 진술에 정확히 한 번일 때만 된다. 확인 표본 2 의 한 자리(행정규칙 `admrul:2000000026059`, 정답 「경찰서장」 → 같은 조각 이름 「지구대장 등」)는 모델 참 진술의 법령 이름 「지구대장 등 직인 관리규칙」 에 이미 「지구대장 등」 이 있어 거짓 진술에 두 번 → 역치환 실패 → 거짓 진술 그대로를 참 진술 자리에 넣고 검사해 「정답 구절이 없음」. 생성 때 검사는 모델 글로 돌아 통과. 묶음(같은 사실의 동반 꼴)·판 3.5 의 주제 이름 끔·판정 대조 표와는 무관.
- **고침**(설계 범위 안의 결정, 사후 검사만): `qakit.unswap_candidates` — 바꾼 값의 각 자리를 정답 구절로 되돌린 후보(조사 그대로·받침 맞춤·짝의 다른 쪽) 가운데 정방향 바꿈이 최종 진술을 그대로 다시 내는 것만 남기고, 형제 단위 장부의 마지막 시도 `text_sha256`(생성 글 sha)과 같은 후보로 검사한다. 장부가 있는데 맞는 후보가 없으면 `qg.recheck` 실패(새로 잡는 변조). 생성·판정 요청 바이트와 판 번호는 그대로 — 재실행이 `_partial` 호출 기록을 그대로 쓴다.
- **오프라인 재검사** ㉠: 미완성 산출(레코드 294·거짓 진술 48)에 고친 사후 검사 → 실패 0. 거짓 진술 48 전수: 바꾼 값이 두 번 나오는 것 1(이 자리), 옛 역치환이 생성 글과 다른 것 1(같은 자리), 장부 sha 와 맞는 후보가 정확히 하나인 것 48/48.

## D2-0496 회차 메모(2026-11-15 — 참거짓 꼴 빼기·부칙 조각 제외, tool-builder)

사람 결정(D2-0495 확인 결과 — 판 3.5 채택분 결함 8/77 = 10.4%, 참거짓 5/28(거짓 값 어색 3·부칙을 본칙처럼 밝힘 2), 나머지 3/49): **참거짓 꼴을 빼고 부칙 조각을 빼고** 대량 생성으로 넘어감(새 확인 생성 없음).

- **(가) 참거짓 꼴 빼기 — 설정만**: `recipes/police/config/qagen.yaml` `qagen.forms` 모든 갈래에서 `truefalse` 제거(코드·skill·검사는 `truefalse` 를 그대로 지원 — `FORMS`·`DEFAULT_FORMS` 불변, 다시 켜려면 설정에 적으면 됨). 다른 곳의 몫: `synth.yaml` 의 `verifiable_forms` 는 SFT·RL 검증 꼴 전체 목록이라 이 결정과 무관(그대로). 도구는 꼴이 없으면 그 꼴 자리가 0 이고 `qagen.truth_balance = {true: 0, false: 0}`(「재어 보니 0」 — 이 실행에 참거짓 채택이 없음).
- **(나) 부칙 조각 제외**: sftgen 이 한 방식과 같음(표지 `metadata.doc_kind`, 본문 글자 추측 아님 — `qgtypes.is_addenda`·`ADDENDA_DOC_KINDS` 는 sftgen `sgtypes` 의 복사본, 도구끼리 import 하지 않음). 새 파라미터 `exclude_addenda`(§7), config `qagen.exclude_addenda: true`, measure `qagen.excluded_addenda`, recipe 의 qagen 네 단계에 `exclude_addenda: qagen.exclude_addenda` 배선. 별표(`law_annex`·`admrul_annex`)는 이 결정 범위 밖이라 거르지 않음. sftgen 은 「짧은 글·표 위주보다 앞」에 두지만 qagen 은 옛 이유 이름(short·held_out 등)을 바꾸지 않으려고 `out_of_scope` 뒤에 둠 — 부칙이면서 짧은 조각은 `short` 로 빠지고 `present_in_input` 에만 듦.
- **판은 올리지 않음**: 요청 본문 바이트는 자리마다 그대로(자리 목록만 바뀜 — `forms`·`exclude_addenda` 는 열쇠 쪽 run). 묶음 `pack.yaml`(3.6)·`QAKIT_VERSION`·프롬프트·skill 불변. 도구 소스 지문(`[src, pack]`)은 바뀌므로 기존 qagen 단계의 「코드 판 변경 → 낡음」은 평소대로 일어남. 새 파라미터가 `USED["generate"]` 에 들어 params_hash 가 바뀜(기본 참이 기록됨) — 옛 산출 매니페스트에는 이 칸이 없어 옛 산출을 지금 코드로 사후 재검사하면 부칙이 빠진 채 다시 셈(옛 confirm2 등은 봉인·재검사 대상 아님).
- **오프라인 확인(원격 0)** ㉠: 확인 표본 2 입력(`chunk/confirm2-chunks` 6af087f813b9, 조각 370 — 읽기만)에 같은 파라미터(min_chars 800·seed 0·forms_per_span 2)로 자리 계획만 돌림. 옛 설정(참거짓 있음·부칙 안 거름)의 계획이 실제 confirm2 단위 장부와 **자리 622·꼴별 수 모두 일치**(방법 검증). 부칙 조각 34(행정규칙 16·법령 18 — 읽은 조각 중 부칙 34, 거른 34). 자리: 옛 622 → 부칙만 거름 582 → 참거짓도 뺌 **361**. 꼴별(옛 → 새): 참거짓 279 → 0 · 값 질문 180 → 164 · 구간 질문 89 → 96 · 역방향 40 → 62 · 보기 넷 18 → 25 · 응용 16 → 14 · 나열 0 → 0. 층별 자리(옛 → 새): 행정규칙 178 → 109 · 논문 85 → 43 · 법령 40 → 9 · 매뉴얼 169 → 106 · 판례 6 → 3 · 교재 144 → 91. 자리 없음(`no_slot`) 조각 159 → 163. **사실당 문항 수**: 2문항 묶음 245 → 76, 1문항 132 → 209(사실 수 377 → 285). 참거짓이 같은 사실의 동반 꼴 역할을 가장 많이 했기 때문 — 동반 꼴이 역방향·응용으로만 남아 묶음이 65% → 27% 로 줄었다. `forms_per_span` 의 뜻(「정방향 + 역방향·참거짓·응용 중 하나」)은 코드 그대로이고 config 주석만 「역방향·응용」으로 맞춤. 한 사실을 여러 꼴로 묻는 몫을 되살릴지는 사람·계약 몫(보고).
- 같은 입력을 fake 엔진으로 generate 까지 돌려(샌드박스·원격 0) measure `qagen.excluded_addenda = {enabled: true, chunks: 34, by_stratum: {admrule: 16, law: 18}, present_in_input: 34}` 를 직접 확인(위 계획 재생과 같은 수) — sftgen 의 「실제 실행에서 0」 같은 어긋남 없음 ㉠.
- v1 에서 가져온 것·버린 것: 해당 없음(v1 qa 생성기에 부칙 표지·꼴 설정이 없음).

## D2-0497 ② 회차 메모(2026-11-15 — 보존 거름을 문서 단위에서 조항 단위로, 엔진 gc-10, tool-builder)

사람 결정 D2-0497 ②: sftgen 이 D2-0494 로 한 일을 qagen 에도 똑같이 적용 — 보존 목록에 **조 단위**(`item_key` 가 있는 단위)로 등록된 조는 **그 조에 걸친 조각만** 빼고, 문서째(`item_key` null) 보존은 지금처럼 문서 조각 전부를 뺀다. 전에는 보존 조가 하나라도 있는 문서의 조각을 전부 빼서 법령 층이 거의 비었다.

- **엔진**: 고치지 않음(gc-10 이 이미 있음 — `gencli.HeldUnits`·`held_of`·`GenTool.held_units`·`RunCtx.held_units`). qagen `_vendor/pmodel_gen` 만 `devtools vendor sync --tool qagen` 으로 gc-8 → gc-10 동기화(`vendor check` 문제 0, `vendor status` qagen·sftgen gc-10 · rephrase gc-8 뒤처짐 — 실패 아님). `GENTOOL.held_units = True` 라 `_prepare` 셋째 인자가 `HeldUnits` 로 바뀜.
- **조각 ↔ 조 대응**: `pmodel_qagen/heldmap.py` = sftgen `heldmap.py` 의 복사(도구끼리 import 하지 않음 — 규칙·판정 값 `doc`·`item`·`unsure` 동일). 조각 글의 `## ` 머리 줄(보존 목록 생산자 pbench `articles.parse` 와 같은 줄 규칙)과 조각 위치(`metadata.chunk.start·end`)로 조각이 걸친 조를 정하고, 앞에서 이어지는 조각은 입력에서 (같은 문서, 앞 조각 end = 이 조각 start)를 거슬러 마지막 `## ` 줄로 정한다. 대응이 불확실하면(`unsure` — 앞 조각이 입력에 없거나 위치 메타 없음) 그 문서에 보존 조가 있을 때 보수적으로 뺀다.
- **표본 실행(limit)에서도 입력 조각 전체로 판정 꼴을 지음**: `_prepare` 가 `HM.held_view(held, all_chunks)` 를 계획에 넘김 — 표본이 이어짐 조각만 골라도 앞 조각을 거슬러 볼 수 있어야 `unsure` 로 잘못 빠지지 않는다(시험 `test_plan_records_held_kind_and_sample_view_needs_all_chunks`). `plan_slots` 의 셋째 인자는 `HeldView`·엔진 `HeldUnits`·옛 문서 id 집합(전부 문서째) 어느 것이든 받는다.
- **장부 이유는 `held_out` 그대로**(닫힌 목록 유지), 판정별 수는 새 measure `qagen.held_out_chunks{doc, item, unsure, kept_in_item_docs, by_stratum}`. 표본(limit)이면 뽑힌 조각 안에서 셈(`excluded_addenda` 와 같음). `qagen.held_out_overlap.doc` 은 이제 보존 단위(문서째·조에 걸침·불확실)의 조각에서 나온 산출 수 — 산출 레코드의 `gen.unit_id`(조각 id)로 조각을 찾아 같은 판정을 씀. 보존 목록이 비어도 칸은 0 으로 남는다(「없음」≠ 0).
- **postcheck**: `gen.no_held_out` 은 채택 레코드의 조각을 같은 규칙으로 다시 판정해 `doc`·`item`·`unsure` 이면 실패(차단목록 같은 줄은 따로 같은 이름으로). `split.no_registered_units` 의 문서째 집합은 `item_key` 가 null 인 단위의 문서만(전에는 모든 단위의 문서 — 조 단위 보존 문서의 산출이 거짓으로 걸렸을 것). 조 단위는 기존대로 `(source_doc_id, unit_key)` ∈ `exclude_item` 대조.
- **요청 바이트 동등성(원격 0)** ㉠: ① **엔진 gc-8 → gc-10 동기화 자체**: 확인 표본 2 입력·옛 설정(참거짓 있음)·fake 엔진으로 HEAD 코드와 「사본만 gc-10」 코드를 돌려 호출 2,074/2,074 열쇠·자리 줄 582·measure(시간 제외) 차이 0. ② **조항 단위 거름까지**(현재 설정 — 참거짓 없음·부칙 거름): 공통 자리 1,375 호출 열쇠 차이 0, 자리 줄 361 → 395(옛 자리는 모두 새 목록에 있고 결과도 같음), 호출 1,388 → 1,514. 목록이 늘어서 생기는 차이는 둘뿐이고 자리 단위 요청 본문과는 무관: (a) 망침 표본(`judge_probes` 64 — 채택분 전체에서 고르는 표본)이 5 자리 바뀜, (b) **참거짓 자리가 있는 옛 설정이면** 참거짓 참·거짓 균형 배정(`balance_truth` — 모든 자리에 걸친 배정)이 자리 목록 전체에 걸쳐 바뀌어 참거짓 85 자리의 요청이 달라진다 — 현재 설정은 참거짓을 뺐으므로(D2-0496) 해당 없음. 기준 장부 `3ca83ba5252c` 엄격 재생(`test_replay_equivalence`)은 **이 변경 전 HEAD 에서도 이미 실패**(판 3.5 묶음 3.6·주제 이름 안내 기본 끔 이후 기준 장부와 요청이 달라짐 — 첫 어긋남 호출 `judge` 단위 `admrul:2100000180447#k33f8de93-00008@342-345`, 변경 전후 같은 호출) — 재생 동등성 시험은 기준 장부를 다시 고를 때까지 쓸 수 없고 위 fake 대조가 대신한다(보고).
- **오프라인 자리 계획(원격 0)** ㉠: 확인 표본 2 입력(`chunk/confirm2-chunks` 6af087f813b9, 조각 370 — 읽기만) · 같은 파라미터 · 현재 설정(참거짓 없음·부칙 거름) · 보존 목록 `id-registry-study-v0`:

| | 문서째(옛) | 조항 단위(새) |
|---|---|---|
| 법령 층 계획 자리 | 9 | 43 |
| 전체 계획 자리 | 361 | 395 |
| 보존으로 뺀 조각(법령·판례) | 41(법령 39·판례 2) | 22(법령 20 = 조에 걸침 18 + 불확실 2 · 판례 2 문서째) |
| 법령 층 생성 조각(자리가 있는 조각) | 3 | 16(생성 13 · 판정 탈락 3) |
| 보존 조 문서에서 남은 조각 | — | 19 |

  새 계획 자리 가운데 보존 판정이 걸린 자리 0(보존 목록 줄에서 다시 지은 판정 꼴로 따로 재판정 ㉠). fake 생성까지 돌려 `gen.no_held_out`·`split.no_registered_units` 등 postcheck 통과. 보존 조 문서는 5,273 개(문서마다 1~5 조), 문서째 보존 문서 92,746 개.
- **시험**: `tools/qagen/tests/test_held_items.py`(보존 조에 걸친 조각만 빠짐 + 음성 대조, 문서째는 전부·문서째가 앞섬, 불확실은 빠짐·보존 조 없는 문서면 남음, 별표 머리가 조를 닫음, 표본이 이어짐 조각만 골라도 입력 전체로 판정, 종단 generate(조 단위·문서째·빈 목록 0), postcheck 음성 대조 — 조 단위·문서 단위 보존으로 다시 검사하면 `gen.no_held_out` 이 잡음). 판정 로직을 일부러 망가뜨리면(보존 조 무시) 시험 6건이 실패함을 확인하고 되돌림.
- **계약 시험 한 건 고침**: `test_contract_gen_vendor.py::test_two_tools_vendored_engine_and_shim_are_byte_identical`(rephrase·qagen 사본이 늘 바이트 같다고 가정)가 qagen 만 gc-10 이 되면서 실패 → 「같은 판인 사본끼리 바이트 같음」(`test_same_release_vendored_engines_are_byte_identical` — 판별로 묶어 같은 묶음 안 비교, 쌍이 하나도 없으면 실패)과 「gencore.py 껍데기는 판과 무관하게 rephrase·qagen 같음」으로 나눔. 사본 바이트를 일부러 바꾸면 무결성·같은 판 비교 둘이 잡음을 확인하고 되돌림. 판단이 갈릴 수 있는 변경이라 보고에 올림(대안: rephrase 도 gc-10 으로 동기화).
- **선언**: `tool.toml` `[measures]` 에 `qagen.held_out_chunks` 줄·`qagen.held_out_overlap` 문안 갱신 → `toolspec --sync-copies` 로 `meaning.py`(ruff 로 서식 바뀐 곳은 원본 서식으로 되돌림). 판은 올리지 않음(요청 바이트·묶음·프롬프트 불변, 보존 거름은 run 쪽) — 도구 소스 지문 변화로 낡음 판정은 평소대로.
- v1 에서 가져온 것·버린 것: 해당 없음(v1 에 조 단위 보존 대조가 없음).


## 대량 생성 범위 회차 메모(2026-11-16 — 엔진 gc-11, tool-builder, 사람 결정 D2-0498 · 범위 D2-0499)

- **엔진 사본 gc-10 → gc-11**(`vendor sync --tool qagen --package gen`, 사본 일곱 파일): `scope = all`(용도 `train`, 생성 모델 라이선스가 `training_licenses` 밖이면 시작 전 `generator_license_denied`) · 새 공통 파라미터 `part`(해시 몫 `{of, take, by}`)·`subsets`(층 → 해시 몫)·`police_ministries`(경찰 소관 거름 — 공통 칸, 이 도구 기본 null = 거르지 않음 = 옛 동작)·`src_filters`·`concurrency`(모두 실행 쪽 — 요청 바이트 불변). `verify` 사본은 이 회차 범위 밖(vf-1 그대로).
- **자리 계획**(`qgtypes.run_chunks`·`plan_run`, 생성 `_prepare` 와 사후 검사 `Inputs` 가 같은 함수): 입력 조각 전부로 BM25 색인·이웃 조각·보존 판정 꼴(조항 단위)·문서 풀을 짓고, 몫(`part`·`subsets`)과 표본(`limit`)으로 이 run 의 조각을 정한 뒤 몫 안 조각만 장부에 올린다(몫 밖은 줄 없음). 참거짓 균형(`balance_truth`)은 실행 전체에 걸친 결정이라 **참거짓 꼴이 허용된 갈래가 있고 몫이 있을 때만** 입력 전부를 계획한 뒤 몫 안으로 줄인다(참거짓을 뺀 현재 설정에서는 몫 안 조각만 계획 — 자리가 달라지지 않음). 몫도 `limit` 도 없으면 옛 경로 그대로.
- **소관·원천 필드 거름**: 조각 줄 `skipped(ministry)`·`skipped(src_field)` — `plan_slots` 에서 `out_of_scope` 뒤·`addenda` 앞(옛 이유 이름은 그대로). 판정은 몫과 무관해 시범·전체가 같다. measure `qagen.selection`(엔진 `Selection.measure()`) 신설.
- **run 전체 판정 둘(요청 바이트는 같음)**: ① run 끝 `qg.dedup`(근접 중복 — id 순으로 먼저 온 쪽을 남김)은 몫에 따라 판정이 갈릴 수 있다. 전체 run 이 시범 장부를 reuse 로 읽으면 보낸 호출 0 이고 전체 run 의 판정이 정본(시범 산출은 학습 재료로 따로 쓰지 않음). ② 판정 망침 표본(`judge_probes` — 채택분에서 sha 순으로 고름)은 채택 집합이 몫에 따라 달라 시범과 전체의 표본 자리가 다르다(표본 호출은 자리 호출이 아님 — 비교에서 제외).
- **실행 정체 고침(덤)**: `cli.USED["generate"]` 에 `topic_name_hint`(요청 쪽 칸 — 켜고 끈 run 이 같은 정체였음)와 새 범위 키 다섯을 더함. 값이 null·기본이면 엔진 `base_params_for` 가 빼서 범위 키의 params_hash 는 옛 그대로, `topic_name_hint` 는 기본값(false)도 키가 들어가 옛 qagen 산출의 params_hash 가 바뀐다(낡음 판정 — 계획된 영향).
- **레시피**: `qagen_bulk_pilot_<원천>`(시범 몫 `synth.generation.bulk.pilot_part.qagen` = 20 중 [0] = 5%)·`qagen_bulk_core_<원천>`(몫 없음 — 시범 장부 `@approved` 를 `reuse`) × 원천 다섯(law·admrul·manual·textbook·investigation_textbook — rephrase 와 같은 입력 판: 조각 v3, 보존 셋 `id-registry-v01@v2`·`blocklist-v01@v2`). 논문·판례 단계는 두지 않음(D2-0499). 네트워크 단계(상시 승인)·흐름 `research` 에 등록. rephrase 와 같이 꺼 두는 스위치는 없음(시범 승인 전에는 전체 단계가 reuse `@approved` 에서 막힘). 실행 순서: 시범 다섯 → 표본 감사·승인 → 전체 다섯.
- **동등성(원격 0)** ㉠: HEAD(gc-10) 사본과 새 코드에 같은 합성 입력(법령·매뉴얼·판례·부칙·보존 문서, 꼴 일곱·`forms_per_span = 2`)을 가짜 끝점으로 — 호출 열쇠 351/351·359/359(망침 표본 8 포함 두 번째 실행) 차이 0, 조각 줄 22 차이 0, 자리 줄 88 차이는 `attempts[].unit_key` 뿐, 레코드 32 차이는 `meta.gen.unit_key`·`gencore.tree`·`gencore.version` 뿐(엔진 판이 열쇠에 들어서), measure 차이는 새 칸 `qagen.selection` 하나. 스크립트는 작업 폴더에서만(저장소 밖).
- **가짜 끝점 시험**(`tests/test_bulk_scope.py`): 시범 몫 단위 줄이 전체 run 의 같은 줄과 같음(중복 제거와 무관한 줄 차이 0)·시범 호출 ⊂ 전체 호출·전체 run 이 시범 장부를 reuse 로 읽어 `cached_reuse > 0`·소관 거름이 몫 안 조각에서만 셈·두 산출 모두 사후 검사 통과·몫이 없으면 옛 동작. 참거짓 균형 단위 시험은 음성 대조 포함(몫 안 조각만으로 계획하면 라벨이 갈림).
- **대량 1단계 계획 건조 실행**(원격 0 — 조각 승인 판 v3 + 보존 v0.1@v2, 대량 레시피 값 그대로, `output/` 읽기만) ㉠ — 전체 자리 / 시범 몫 자리: 법령 863 / 30(자리 있는 조각 324 / 9; 소관 거름으로 64,739 조각 뺌) · 행정규칙 558 / 38(176 / 11; 71,301 조각 뺌) · 매뉴얼 24,947 / 1,178(9,005 / 417) · 교재 6,637 / 307(2,216 / 105) · 수사 교재 168 / 2(82 / 2) = **전체 33,173 · 시범 1,555**. 다섯 원천 모두 시범 자리 ⊂ 전체 자리. 참거짓이 설정에 없어 참거짓 균형 경로(입력 전부 계획)는 실데이터에서 타지 않음.
- **시험 고침**: 옛 「scope = all 은 미구현 거부」 단언 둘(`test_generate::test_precheck_rejections`·`test_pure`)을 「라이선스 허용 목록 밖이면 `generator_license_denied`」로(rephrase 와 같은 고침).
- v1 에서 가져온 것·버린 것: 해당 없음(v1 에 대량 몫 개념 없음).

## 판 3.7 회차 메모(2026-11-17 — 사후 정답 검사·재거름, tool-builder, 사람 결정 D2-0513 「(가)」)

- **무엇**: run 끝 사후 정답 검사 `qg.answer_shape`(새 모듈 `qgpost.py`, 검사 쪽 `qgchk.answer_shape_pass`) — 근접 중복(`qg.dedup`) **뒤에** 채택 문항만 다시 보고 걸리면 `check_failed{c1, qg.answer_shape}` 로 내림(재시도 없음). 묶음 판 3.6 → **3.7**(요청 쪽 파일·프롬프트·skill·C1 표는 그대로 — `request_digest` 불변, 검사 쪽만 바뀜).
- **왜 C1 이 아니라 사후인가**: 정답은 자리 고르기(코드)가 원문에서 뗀 구간이다. C1 에 두면 C1 탈락이 고쳐 쓰기 요청을 부르고, 자기 점검 도구(`check_question`)·판정 도구(`get_c1_results`)가 돌려주는 C1 표가 바뀌어 요청 바이트가 달라진다 → 지난 대량 산출을 장부 재생으로 다시 거를 수 없다. 사후 검사는 요청을 하나도 바꾸지 않는다(가짜 끝점 실증: HEAD 판 3.6 코드로 지은 장부를 새 코드로 재생 — 보낸 호출 0, 걸린 자리만 빠지고 나머지 레코드는 엔진 칸 넷 빼고 같음).
- **규칙 일곱**(감사 일치 결함에서 — 출처 audit25·audit21): ① `generic_answer` 정답 어절이 모두 일반명사(「관련 자료」, M061) ② `one_count_answer` 「한·하나」+단위(「한 가지」「한번」, M045·M118 — 법령·행정규칙, 뒤에 「만·에 한하여·씩」이 붙은 한정 규정, 「차례」는 제외) ③ `answer_repeats_question` 역방향 질문에 정답(6글자 이상)이 통째로 있음(M089 — 2-그램 몫 기준은 「항공기정비업을 등록한 업체 ↔ 항공기정비업체」를 잘못 잡아 버림) ④ `glued_number` 단위 없는 숫자 정답이 앞 한글에 붙은 깨진 조각(「카메라380」, M015)이거나 뒤 영문자와 붙은 이름의 일부인데 질문이 그 이름을 담음(「1.2IND」, M068 — 띄어 쓴 단위가 뒤에 있으면 살림: 「그래서5,280 피트」) ⑤ `period_dropped` 원문 「월·연·분기…」 바로 뒤 횟수인데 질문에 주기 없음(M023) ⑥ `example_value` 「(예:·(ex.」 괄호 예시 안 값·자리표시(「○」「00명」, audit21 M113 — 0 하나는 진짜 값이라 안 봄) ⑦ `cut_before_predicate` 역방향 정답이 「을/를」로 끝나고 원문 바로 뒤가 「말한다·의미한다…」(M080).
- **버린 후보**: 머리글 「…예시」 절 안의 값(audit25 M056) — 매뉴얼 대량에서 걸린 25건 중 진짜 규정(「기타소득세 계산 방법 예시」의 60% 공제·「고소장의 작성 예시」)이 다수라 버림. 질문 의문사 ↔ 정답 종류(「무엇/어디」↔ 숫자) — 감사 채택분 0건, 대량 37건이 「119」 같은 기관 이름이라 버림. 정답 앞이 낱말 중간 — 감사 0건.
- **잡힘·잡음(감사 채택분 160 = audit25 80 + audit21 80, 일치 결함 15·두 감사자 ok 141)** ㉠: 잡힘 9/15, 잡음 2/141(audit21 M037 「폭행이란 … 행사를」·M109 「월 1회」를 「1회」로 — 둘 다 같은 꼴의 audit25 문항은 두 감사자가 결함으로 봄). 규칙별: generic 1/0 · one_count 2/0 · repeats 1/0 · glued 2/0 · period 1/1 · example 1/0 · cut 1/1(잡힘/잡음). 놓친 일치 결함 6: M056(예시 절)·M074(비문)·audit21 M032·M053·M084·M103(왜곡·비문·사건 문장 깨짐).
- **결함률 추정** ㉠: 표본 안 — audit25 10/80 = 12.5% → 2/72 = 2.8%, audit21 5/80 → 4/77 = 5.2%. **다만 규칙을 이 표본에서 만들어 과대 낙관**이다 — audit25 채택분은 10%(8/80)가 걸리는데 매뉴얼 전체 채택은 1.5%(아래)만 걸린다. 전체 비율로 보면 결함률은 12.5% 에서 약 1.2~1.5%p 내려가는 데 그친다(≈ 11%). 남은 결함 대부분은 왜곡·비문처럼 결정적 검사로 잡기 어려운 꼴.
- **대량 산출에서 빠질 수**(오프라인 판정 — 채택 레코드 + 입력 조각 글, `output/` 읽기만) ㉠: 매뉴얼 **130 / 8,639(1.50%)** — cut_before_predicate 46 · one_count 49 · period 11 · example 9 · glued 8 · repeats 6 · generic 1(한 문항이 둘에 걸린 것 포함). 법령 0 / 496 · 행정규칙 1 / 369. 눈으로 본 정밀도: cut·period·repeats·example·glued 는 거의 모두 결함, one_count 는 약 4분의 1 이 판례·규정의 「한 사람」「한 개」처럼 지식이 있는 문항.
- **재거름 경로**: 레시피 `qagen_bulk_refilter_{law,admrul,manual}` — 전체 단계와 같은 입력·파라미터 + `engine: replay`·`judge_probes: 0`(config `synth.generation.bulk.refilter` 두 키 — 레시피에 리터럴 자리가 없어 배선, 값 고정) + `reuse` = 전체 단계 단위 장부 `@v1`. `network_stages` 에 넣지 않음. 망침 표본을 끄는 이유: 사후 검사가 채택을 줄이면 표본 고르기가 바뀌어 기준 장부에 없는 판정 호출이 생김(감도 측정값은 원래 전체 산출의 것이 정본). 기준 장부에 없는 호출이 하나라도 생기면 보내지 않고 `replay_miss` 로 멈춘다(산출 없음) — 원격 0 이 구조로 보장되고, 산출 measure `qagen.calls.sent = 0`·`units.json replayed_from` 으로 확인.
- **교재 대량 이어가기**: 멈춘 `qagen_bulk_core_textbook` 의 이어 받기 캐시(`_partial/<단위 장부 열쇠>`, 호출 520개 — 약 5분 몫)는 열쇠에 도구 소스 지문이 들어 새 코드로는 안 맞는다 → 그 520 호출만 다시 보낸다. 시범 장부 `reuse`(호출 열쇠 = 요청 바이트)는 그대로 맞아 시범 자리는 캐시로 나온다. 교재·수사 교재는 새 코드로 돌리면 사후 검사가 생성 run 안에서 바로 걸러 재거름 단계가 필요 없다.
- **measure** `qagen.answer_shape {checked, dropped, by_rule{7}, first_rule}` 신설, `qagen.reasons.c1["qg.answer_shape"]`. 단위 장부 자리 줄에 `answer_shape {rules, detail}`. postcheck `qg.recheck` 가 채택 레코드마다 사후 검사도 다시 돌림, 상태 기계 검사는 `qg.dedup` 과 같이 「C2 통과 뒤 c1 탈락」을 받음.
- 시험: `tests/test_v38_answer_shape.py`(규칙마다 양성·음성 + run 끝 배선 + 장부 재생 재거름 보낸 호출 0). 묶음 판 핀 두 곳(3.6 → 3.7).
- v1 에서 가져온 것·버린 것: 해당 없음(v1 에 사후 정답 검사 없음).

## 큰 원천 속도 고침 메모(2026-11-17 — 역검색 순위 계산, tool-builder, 장부 D2-0516·D2-0517 실행 중 발견)

- **증상**: 논문(조각 약 34만)·판례(약 31만) 대량에서 생성 프로세스가 한 코어 100%·메모리 33~35GB, 끝점은 대부분 쉼. 시간당 호출 논문 약 1,000·판례 약 600(매뉴얼 대량 약 6,900).
- **원인** ㉠: C1 의 `qg.bm25_retrieve` 순위(`Bm25.rank_of`)가 질의마다 **색인 모든 문장의 점수**를 매겼다(글자 2-그램의 흔한 낱말은 문장 수십만~백만 개에 걸림). 문턱 `bm25_k = null` 이어도 순위는 레코드 `meta.gen.bm25.rank`·measure `qagen.bm25` 에 기록되므로 계산은 남아야 했다. 자리별 C1 결정 검사 시간에서 순위가 차지한 몫 — 매뉴얼 98%, 논문 10% 표본 99%. 질의당 시간은 색인 문장 수에 비례(매뉴얼 28만 문장 243ms · 논문 10% 49만 문장 1.0초 · 논문 전체 487만 문장 13.5초). 색인(문장마다 `Counter`)만 30.7GB.
- **고침**(순위가 옛 전수 계산과 같게): ① 색인을 낱말별 (문장 번호, 낱말 수) `array` 로(문장별 `Counter` 없음 — 논문 전체 30.7GB → 4.3GB) ② 순위는 MaxScore 가지치기 — 낱말마다 몫의 위 한계(최대 낱말 수·가장 짧은 문장으로 잼)를 두고, 위 한계 합이 정답 문장 점수(여유 상대 1e-9)에 못 미치는 문장은 셈에서 빼고, 남은 후보만 **옛 식·같은 더하기 순서**로 다시 매겨 비교(같은 점수의 색인 번호 순까지 같음) ③ 자기 점검 도구(`check_question`)는 역검색을 돌려주지 않으므로(`SELF_CHECK_IDS`) 순위를 재지 않음(`text_checks(retrieval=False)`) ④ 사후 검사는 문턱이 null 이면 색인을 짓지 않음(순위가 재검사 판정에 쓰이지 않음).
- **개선** ㉠: 자리별 C1 결정 검사 — 매뉴얼 323 → 24ms(13배), 논문 10% 919 → 39ms(24배). 논문 전체 질의당 순위 — 질문 길이(60자, 매뉴얼 채택 질문 중앙값 58자) 질의 평균 296ms(중앙 201·p90 533), 문장 전체 길이 질의 평균 596ms; 옛 코드 13.5초(약 45배·23배). 색인 짓기는 논문 전체 352 → 457초(배열 덧붙이기)로 조금 느려짐.
- **동등성** ㉠: 매뉴얼 대량 채택 8,639 건의 기록 순위를 새 코드로 다시 셈 — 8,639/8,639 같음. 옛/새 같은 질의 대조 — 매뉴얼 202·논문 10% 102·논문 전체 42 모두 같음(순위 15,674·98,409 같은 꼬리 포함). 시험 `test_bm25_pruned_rank_equals_full_scoring`(같은 문장 동점·겹침 없는 질의 포함, 음성 대조 둘: 동점 규칙 빼기·가지치기 과다가 실패함), `test_self_check_tool_skips_retrieval_rank_but_same_report`.
- **이어가기**: 이어 받기 캐시 폴더(`_partial/<단위 장부 열쇠>`)의 열쇠에 도구 소스 지문이 들어 새 코드로 다시 시작하면 지난 호출을 못 찾는다(호출 파일 이름 = 호출 열쇠 = 요청 바이트이므로 요청은 그대로). 남은 문서 풀 짓기(입력 전체 `extract_candidates`, 논문 전체 약 30분 추정)는 이번 범위 밖.

## 큰 원천 속도 점검 2(2026-11-19 — 논문 전체 실행 `qagen_bulk_core_kci` 중, tool-builder)

- **물음**: 논문 전체(212,921 자리·호출 약 63만)가 6~7일 걸릴 것으로 보여, 우리 쪽 CPU 한 줄이 막는지 — 자리마다 전체 조각 수에 비례하는 일이 되풀이되는지.
- **잰 법**(원격 0): 실행 매개변수(`_runs/qagen_bulk_core_kci/…/params.json`)를 그대로 쓰고 엔진만 바꿈 — ① 결정적 가짜 엔진으로 논문 조각 표본(문서 해시로 1/400·1/100 — 639·3,637 조각)과 조각 전부(표본 300 조각) ② 시범 장부(`qagen-bulk-pilot-kci-units`)를 `replay` 엔진으로 재생(실제 요청·응답 그대로, 몫 1/20 안 400 조각 — 274 자리·866 호출, 망침 표본 0) ③ 실 질문 1,000 개로 `Bm25.rank_of` 만. 실행 중 과정은 `/proc` 의 CPU 누계·이어 받기 호출 파일 수만 읽음(신호·추적 없음).
- **잰 것** ㉠:
  - 실행 중 과정(생성 단계)은 **CPU 17%**(2분 관측)·시간당 호출 약 5,000~5,600. 호출 하나의 우리 쪽 CPU ≈ 0.13초 — CPU 가 막는 것이 아니다. 끝점 쪽: 판정·왕복(gpt-oss) 칸이 동시 32 단위 가운데 약 28 을 붙잡음(판정 중앙 57초 = 완성 토큰 중앙 1,359 ÷ 흐름당 약 24 토큰/초), 생성(qwen) 칸은 동시 약 2. 즉 지금 속도는 단위 동시성(32) × 판정 지연으로 정해진다.
  - 우리 쪽 CPU 의 약 90% 는 역검색 순위(`rank_of`, 문턱 null 이라 기록용) — 실 질문 평균 277ms(중앙 174·p90 669·최대 2.3초), 질의마다 필수 낱말 postings 약 29만 개를 더함(색인 487만 문장). 전체 조각 수에 비례하는 일은 이것뿐이고, 순위를 같게 유지하며 더 줄이는 길(문장 길이별 위 한계·길이 칸 나눔)을 재 보았으나 16%·7% 에 그쳐 넣지 않았다. 다음 몫은 묶음 `checks.yaml` 을 C1·판정마다 YAML 로 다시 읽는 것(호출당 약 12ms — 엔진 `Pack.checks`, 엔진 판을 올려야 해 이번 범위 밖).
  - **run 끝 근접 중복(`qg.dedup`)이 자리 수의 제곱**: 남긴 문항 전부와 짝을 지음. 시범 채택 문항 + 변형 18,364 건에 930.8초 — 전체 채택 예상 약 9.3만(시범 채택률 43.6%)이면 짝 약 43억·한 코어 약 7~8시간(제곱 외삽).
  - **postcheck 가 입력을 두 번 처음부터 지음**: 문항·단위 장부 두 산출물의 postcheck 가 각자 `Inputs`(조각 전부 읽기·문서 풀·자리 계획)를 지음 — 계획 단계 한 번(아래)만큼이 run 끝에 두 번.
  - **계획 단계**: 같은 조각의 후보를 문서 풀 짓기(`build_doc_pool`)와 자리 배정(`assign_slots`)에서 두 번 뽑음(후보 뽑기가 계획 CPU 의 대부분). 논문 전체 건조 실행(실 매개변수·조각 36.4만·자리 212,921) — 읽기 18.5초 + 문서 풀 1,730초 + 자리 계획 1,863초 ≈ 60분, 이어서 BM25 색인 짓기 약 7.5분(438초).
  - 메모리 9.3GB: 조각 행 전부 2.1GB + BM25 색인 5.1GB(487만 문장·낱말 74.6만) + 계획·장부. 호출 기록은 run 끝까지 메모리에 남아(JSON 으로 읽으면 호출당 약 32KB) 논문 전체 끝에는 10~20GB 더 늘 것으로 어림(재지 않은 어림 — 호출 63만 × 16~32KB).
- **고침**(산출 바이트 같음 — 판·규칙 판 그대로):
  - `qgchk.dedup_pass` — 같은 조각은 그 조각의 남긴 것만, 다른 조각은 질문 + 정답 8-그램 역색인 + 접두 거름(드문 낱말 순 앞 ⌊0.25|A|⌋+2 개 — 자카드 ≥ 0.8 이면 반드시 겹치는 길이보다 김)·크기 거름(0.75~1/0.75)으로 후보를 고른 뒤 옛 식 그대로 재고, 슬롯 id 순 처음 문턱을 넘는 것을 고름. 위 18,364 건 930.8 → 3.84초(결과 JSON sha256 같음), 9.6만 건 32초.
  - `checks.inputs_of` — 같은 (출력 루트, 파라미터) 의 `Inputs` 를 한 번만 지어 두 postcheck 가 같이 씀.
  - `qakit.candidate_memo` — 계획 단계(생성 준비·postcheck 입력) 안에서 같은 (글, 경계어, 갈래)의 `extract_candidates` 결과(후보·거른 이유 수·기록만 규칙 수)를 한 번만 셈. 벗어나면 버림. 논문 전체 건조 실행 자리 계획 1,863 → 139초(계획 단계 약 60 → 31분, 계획·문서 풀 해시 같음 `70614de5886197d4`·`dfed095ece14f093`). run 끝 postcheck 는 두 번 × 약 60분 → 한 번 × 약 31분.
- **동등성**: 가짜 엔진 1/100 표본(2,348 자리·호출 7,112·근접 중복 탈락 14) 고치기 전후 — 레코드·단위 장부·호출 장부가 `unit_key`·`t_start`·플러그인 닫힘 지문·`checker_version`(코드 정체 칸) 말고 같음(그 칸을 뺀 내용 해시 records `fca0c78804fddd5f`·calls `6e366803293a5328`·units `6188a8180bed2aea` 같음), measure 는 시간·메모리 칸만 다름. 호출 열쇠(요청 바이트)가 같으므로 시범 장부 reuse 도 그대로 맞음. 실 흐름 재생(시범 장부, 274 자리·866 호출)도 고치기 전후 같은 꼴로 같음(내용 해시 records `f465734013d31575`·calls `e7d9bbdd0ea38a26`·units `eb373741b7417362`). 시험 `test_speed_equiv.py`(옛 제곱 식 대조 — 접두 거름을 1 로 줄이면 실패하는 음성 대조 확인, 후보 기억 같음).
- **이어가기**: 코드가 바뀌면 이어 받기 폴더 열쇠(도구 소스 지문)가 바뀌어 지금 실행의 이어 받기 호출을 못 찾는다(호출 파일 이름 = 호출 열쇠 = 요청 바이트는 같음).
