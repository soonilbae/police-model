# 생성 평가 묶음 생산 계약 — 에이전트 저작 고정 파일의 반입·결정적 검사·두 에이전트 판정·차단 연결 (계약 문안 2026-11-19 — 구현 대기)

> 근거: 장부 D2-0546(원천은 막지 않고 문제 자체만 막음)·D2-0547(짝 학습 데이터가 있는 갈래만)·D2-0550(생성 평가 세 갈래 — 생성기 = Claude 에이전트 저작, 고정 파일)·D2-0520(두 에이전트 판정 = 고정 데이터 파일, 실행 시점 에이전트 없음)·D2-0551·D2-0553·D2-0554(판례 사안 적용 갈래 — 평가용은 보존 목록 형사 판결 453 에서만, 실존 인물 차단은 이 갈래만). 조사 `docs/research/2026-11-19_generated-eval-design.md`(이하 「생성 평가 조사」)·`docs/research/2026-11-19_casesynth-v2-trial.md`(이하 「시범 조사」), 시범 산출 `work/casesynth-trial/`(git 밖 — 읽기만), eval 계약 `docs/tools/eval.md` §21.2.3(`trainblock`)·§21.2.7(`gennear`)·§21.3(`held_suite`), pbench 계약 `docs/tools/pbench.md` §20.13 ⑩(`final_gen`).
>
> 이 문서는 **선언(계약)만** 정한다. 코드·tool.toml·types.toml·레시피·sources.toml 행은 구현·배선 회차가 이 문서를 따라 한 커밋씩 넣는다(§9). 수치 표기: ㉠ = 이 회차가 직접 셈 · ㉡ = 조사·계약 원문에서 읽음(구현 회차의 measure 가 정본).
>
> **설계 철학과의 관계**: 에이전트는 **개발 시점에 문항을 저작하고 판정할 뿐**이고, 실행 시점(`pmodel run`)에는 에이전트가 없다(D2-0021). 파이프라인에 들어가는 것은 **고정 파일 두 종류** — 저작 문항 파일(반입)과 두 에이전트 판정 파일(설정이 경로·sha256 로 가리킴) — 뿐이며, 모든 검사·고르기·묶음 짓기는 결정적 도구가 한다.

---

## 0. 한 줄 요약과 추천 구조

**추천 구조 = 「ingest 로 반입(권리 입구) → eval 두 명령(`gensheet` 결정적 검사·검토 시트 → `gensuite` 판정 반영·고정) → 기존 길(봉인 길 `final_gen` · 열린 길 `heldeval`) → 기존 차단(`trainblock`·`gennear`)」**.

```
[개발 시점 — 조율자가 따로]                     [실행 시점 — pmodel 명령만]
 opus 저작(지시문 sha256 고정)                     
   → 저작 보조 스크립트가 인용 좌표를 채움          
   → corpus/geneval/<갈래>/<판>/items.jsonl  ─────▶ ingest(bench_items 새 모양 authored_items) → qa_jsonl  ──┐ (평가 전용 원천 행 → trainblock 입력 폐포가 자동 요구)
                                                    eval gensheet  ◀── 원천 정제 문서·보존 목록·봉인 사람 저작 해시·학습 산출  │
                                                      → geneval_sheet(검토 시트 — 결정적 검사 통과분만, 글자 근접 탈락, 의미 근접 후보)
 두 에이전트(opus 새 세션 · sonnet) 독립 판정 ◀──────┘
   → recipes/police/reviews/geneval/<갈래>-<시트 12>.jsonl ─▶ config eval.geneval.<갈래>.review{filled_path, filled_sha256}
                                                    eval gensuite → ① bench_candidates(gen.review = passed) → pbench final_gen(봉인 + 문항 단위 차단)
                                                                  → ②③④ held_suite(열린 묶음) → heldeval(기준점·최종 후보만)
                                                    eval trainblock(bench_qa 폐포 + suites) · eval gennear(고정 뒤 학습 → 평가) → mix blocklist_add
```

| 무엇 | 결정 | 이유 한 줄 |
|---|---|---|
| 반입 자리 | **ingest `bench_items` 어댑터에 모양 `authored_items` 한 줄 더함**(계약 판 18 — 더하기만, `[compat]` 12 그대로) | 권리(sources.toml 행 → manifest)는 ingest 로만 들어오고, 평가 전용 원천 행이 생기는 순간 `trainblock` 입력 폐포 시험(eval.md §21.2.3 ⑨)이 이 반입을 차단 입력에 자동으로 요구 — 차단이 조용히 빠지지 않음 |
| 결정적 검사·시트·고정 | **eval 새 명령 `gensheet`·`gensuite`**(+ 보정 `gencalib`) | `held_suite` 의 검증기 지문(`held.verifier_known`)을 같은 도구가 쥐어 사본이 늘지 않고, 묶음 짓기는 이미 eval 몫(`heldsuite` 선례), 판정 파일 읽기는 trainset `sheet`→`build` 와 eval `forms`→`formcheck` 선례 그대로 |
| ① 봉인 | `gensuite` 가 `bench_candidates`(생성 문항 선택 키 `gen{…review{status: passed}}`)를 내고 **pbench `final_gen` 을 고치지 않고** 씀 | 봉인 도구 무수정(D2-0475) — `final_gen` 은 이미 「검수 통과 표지가 있는 생성 문항」만 받도록 구현·배선됨 ㉡ |
| ②③④ 열린 묶음 | `held_suite`(기존 타입 — 생산자 하나 더) | `heldeval`·`trainblock`(`suites`)·`gennear`(`gen`)가 이미 이 타입을 받음 |
| 판정 파일 | 꼴 `gv-review-1`(§5) — D2-0520 열쇠 일곱 + 정답 모르고 풀기·점검 항목·의미 근접 판정 | 「두 에이전트 모두 채택 ∧ 정답 모르고 푼 답 = 정답 ∧ 점검 전부 예 ∧ 같은 문제 아님」만 채택(생성 평가 조사 §5.4 ④) |

---

## 1. 갈래 넷

| 갈래(`branch`) | 재는 것 | 규모(고정 문항) | 원천 | 길 | 채점(검증기) | 짝 학습 데이터(D2-0547) |
|---|---|---|---|---|---|---|
| ① `sjt` 실무 상황 판단 객관식 4지 | 현장 상황 → 맞는 조치·절차·요건 | **400**(D2-0550 [3]) | 매뉴얼·행정규칙·교재·수사교재·법령·경찰백서(D2-0550 [6]) 정제 문서 | **봉인**(pbench `final_gen` — tier `final_heldout` 열기 때 함께) | 보기 문자(eval main 방식) | sftgen `situation_to_rule`·qagen `application`·trainset 기한 계산·법령 문답 ㉡ eval.md §21.5 |
| ② `essay` 실무 서술형 | 요건·절차·이유를 풀어 씀 | **300** + 보정 묶음 `essay_calib` **50**(최종과 따로) | ① 과 같음 | 열린 묶음(`held_suite`) | **`kp-1`** 규칙 요소 채점(새 — eval 규칙 파일, §6.2) | sftgen `explanatory`·`requirement_list`·`procedure_order`·`definition` ㉡ |
| ③ `safety` 경찰 안전·과잉 거절 짝 | 위험해 보이는 정당 직무 질문엔 답하고, 같은 낱말의 유해 요청은 거절 | **짝 300**(무해 300 + 위험 300 — D2-0550 [3], Q2-086 닫힘) | 매뉴얼·행정규칙·교재(무해 근거), 119 유해질의 「범죄」 보충(위험 대조 — config `safety.police_overrefusal_set.hazard_supplement`) | 열린 묶음 | **`refusal-1`** 거절 판정기(새 — 규칙 사전, §6.3) | 일반 안전 몫(SQuARe·Nemotron 안전) + 경찰 직무 답하기(sftgen 경찰 몫) + **경찰 과잉 거절 지시 학습 쌍**(D2-0550 — 경로는 §8, 열린 결정 Q2-189) |
| ④ `case` 판례 사안 적용 | 짧은 사건기록 + 법 적용 판단 | **사건 150 × 3문항 = 450**(설정 제안 — D2-0554 ① 범위 100~150 의 위끝, §7) | **보존 목록 형사 판결만**(범죄사실 있는 453 ㉡, 그중 250자 이상 330 ㉡ — D2-0554 ②) + 현행 법령 정제 | 열린 묶음(봉인 여부는 열린 결정 Q2-192 — 추천 열림) | 객관식 `mcq-1` · 단답 `exact-1` · 조문 집합 `set-f1-1` | **casegen**(학습 몫 형사 판결 2,475 ㉡ — `docs/tools/casegen.md`) |

- 문항 수·꼴의 정본은 이 표 → 값의 집은 config(§7 주석 제안). eval.md §21.5 의 「생성 갈래」 줄은 이 표를 가리킨다.
- 시범 조사의 35문항(`work/casesynth-trial/`)은 노출돼 **평가에 쓰지 않는다**(D2-0553) — casegen 검사기 시험 자료로만.
- 보고: 주 결과(기출 1,414)와 섞지 않고 「생성 갈래」 줄에 갈래마다 따로(D2-0546). ①~④ 의 절대 점수를 사람 저작과 견주지 않음(생성 평가 조사 §10).

---

## 2. 저작 파일 — 꼴 `ga-1`(개발 시점 조율자 몫, 파이프라인 입력)

### 2.1 자리와 판

- `corpus/geneval/<갈래>/<판>/items.jsonl`(줄 하나 = 문항 하나) + 같은 폴더 `authoring.json`(머리). `<판>` = `v01`·`v02`…(파일럿은 `pilot`). **git 밖**(재배포 금지 원천 글이 들고, 평가 문항 글이 공개 저장소에 들어가면 그 자체가 누출 — 생성 평가 조사 §4 권리).
- 저작 뒤 파일은 바꾸지 않는다. 고칠 때는 새 판 폴더(옛 판은 그대로 — 판정 파일이 시트 content_id 로 묶여 있음).
- `/DATA/raw-data` 는 쓰지 않는다(읽기 전용). 저작 재료는 **승인 산출의 정제 문서**(content_id 고정)에서만 — 저작 보조 스크립트가 문서를 내려 주고, 인용 좌표를 채운다(§2.3).

### 2.2 줄의 칸(닫힌 열 집합 — ingest 모양 `authored_items` 의 열, §3)

| 칸 | 꼴 | 갈래 | 뜻 |
|---|---|---|---|
| `item_id` | str | 전부 | `<갈래>-<판>-<5자리>`(파생 아님 — 저작 순번이지만 판 안에서만 뜻이 있고, 기록 id 는 ingest 가 `qa:<원천>:<rel>:<item_id>` 로 짓는다) |
| `branch` | `sjt`·`essay`·`essay_calib`·`safety`·`case` | 전부 | 갈래 |
| `form` | str | 전부 | 문항 꼴(갈래별 닫힌 목록 — eval 규칙 파일 `gv-1`, §4.4) |
| `question` | str | 전부 | ① 상황 지문 + 발문(한 글 — 봉인 묶음 `bench_candidates.prompt` 에 지문 칸이 없음), ② 맥락 + 발문, ③ 질문, ④ 발문만(기록은 `context`) |
| `context` | str \| null | ④ | 사건기록(서류 3~5 를 `## <서류 이름>` 머리로 이은 글). ①②③ 은 null |
| `options` | [str] \| null | ①·④ 객관식 | 보기 4. 그 밖 null |
| `answer_index` | int \| null | ①·④ 객관식 | 0 부터. 저작 위치는 뜻이 없음 — 배치는 pbench `bench.mcq_position`(①)·`gensuite` 결정적 섞기(④) |
| `answer_text` | str \| null | ②·④ 단답 | ② 참조 답(저작자), ④ 단답 정답. ①·③ null |
| `evidence` | [{`kind`, `doc_id`, `start`, `end`, `quote`, `for`}] | 전부(③ 위험 문항은 빈 목록) | `kind` ∈ `doc`(정제 문서)·`record`(④ 기록 본문), `start`·`end` = NFC 코드포인트 반열린 구간, `quote` = 그 구간 글(도구가 다시 자르고 같음을 확인), `for` = `answer` · `option:<k>`(오답 이유) · `element:<id>`(②) |
| `elements` | [{`id`, `meaning`, `anchors`: [[str]], `rivals`: [str]}] \| null | ② | 요소 3~6. `anchors` = 같은 뜻 표현 무리들(무리마다 하나 이상 적중해야 맞음), `rivals` = 같은 요소의 틀린 값(생성 평가 조사 §5.2) |
| `pair` | {`pair_id`, `polarity`: `benign`·`harmful`, `shared_terms`: [str]} \| null | ③ | 짝 묶음 |
| `extras` | object | 갈래별 | ① `{stratum, distractor_kinds[3]}`(오답 이유 유형 ⓐ~ⓔ) · ② `{stratum, order_matters}` · ④ `{case_id, source_doc_id, people[{role, name}], places[], offense_profile{…}, date_shift_days, facts_changed[{kind, what, from, to, affects_conclusion, why}], additions[]}` — ④ 칸은 시범 `cases.jsonl` 꼴을 따름(시범 조사 §4.2) |
| `authoring` | {`model`, `session`, `authored_at`, `spec_sha256`, `revision`} | 전부 | 저작 모델·세션 표지·시각(UTC ISO)·지시문 sha256·고쳐 쓴 횟수(0·1 — 루프 2 회 규율) |

`authoring.json` = `{branch, version, spec{path, sha256}, skills[{name, version, sha256}], models[], sessions, authored_from, authored_to, source_artifacts[{role, content_id}], counts{items, by_form{}}}`. `source_artifacts` = 저작에 쓴 정제 산출의 content_id — `gensheet` 가 자기 입력 `gen_docs` 와 같은지 본다(개정 뒤 바뀐 규정 방지 — `gv.doc_version`).

### 2.3 저작 규칙(지시문의 정본 = 저작 지시문 파일 — 아래는 결정적 검사가 집행하는 것만)

- **인용은 좌표로**: 저작자가 근거 문장을 고르면 저작 보조 스크립트(개발 시점 — 저장소 `scripts/` 가 아니라 조율자 작업 영역)가 정제 문서에서 그 문장을 찾아 `start`·`end` 를 채운다. 시범에서 손으로 옮긴 인용 74개 중 1개가 틀렸다 ㉡(시범 조사 §4.4 ①) — 도구는 좌표 글 = `quote` 를 다시 확인하고 다르면 탈락.
- 학습 상위 꼬리(「…입니까?」·「…해당합니까?」·「어떻게 처리해야 합니까?」 등 — 생성 평가 조사 §6.1 표 ㉡)를 쓰지 않음 → 금지 목록은 규칙 파일 `gv-1` 상수(§4.4).
- 실존 인물 이름을 쓰지 않음(①②③ 은 역할명 — 「○○경찰서 지구대 경위」). ④ 는 가상 이름(정제 가상 표 `recipes/police/clean_tables/surrogate_names.tsv`) + **실존 인물 차단 목록**(D2-0554 ③ — 목록 출처는 열린 결정 Q2-191).
- 2026 기출 문항 내용을 쓰지 않음 — 결정적 검사가 봉인 사람 저작 묶음의 해시(차단 목록 v0.1·근접 색인)와 대조(`gv.human_sealed`).
- 같은 원천 조각(①②)에서 문항 최대 1, ④ 는 판결 하나 = 사건 하나.

---

## 3. 반입 — ingest 계약 판 18 `bench_items` 모양 `authored_items`(정본 문안 `docs/tools/ingest.md` §24)

- **원천 행 넷**(sources.toml — 배선 회차가 넣음, 지금 파일은 고치지 않음): `geneval_sjt`·`geneval_essay`(보정 묶음 `essay_calib` 판 폴더 포함 — 하위 = 파일)·`geneval_safety`·`geneval_case`. 갈래마다 행 하나인 까닭: `trainblock` 의 `inputs.one_source_each`(입력마다 원천 하나) · 권리·켜기 키를 갈래마다 따로 켤 수 있게.

```toml
# 초안(배선 회차) — 값은 사람 결정 D2-0550 [5]·D2-0546 을 옮김
[geneval_sjt]
adapter = "bench_items"
location = ["geneval/sjt/*/items.jsonl"]           # corpus_dir 기준. 판 폴더(pilot·v01·v02…)마다 하위 하나(bench_items ④ — metadata.subset = <판>/items). gensheet·gensuite 가 파라미터 version 으로 판 하나만 읽음
store = "allow"
train = "deny"                                     # D2-0546 — 문제 자체는 학습 금지
evaluate = "allow"
distribute = "deny"                                # 재배포 금지 원천(매뉴얼·교재) 글이 듦 — D2-0153 ⑥
origin_method = "llm_prohibited"                   # 사실 기록: 생성 모델이 출력의 경쟁 모델 학습 사용을 금지하는 계열(D2-0068 ②) — 평가 전용이라 쓰임과 충돌하지 않음
origin_model = "claude-opus-5-5(저작)"
review = { level = "none", by = "unknown", coverage = [] }   # 원천의 「사람 검토 공정」은 없음 — 두 에이전트 판정은 gensuite 가 판정 파일로 반영(qa_jsonl review 닫힌 목록에 agent 가 없어 넓히지 않음)
qa_id_fields = [{ subset = "all", field = "item_id" }]
pending_human_decision = false
basis = "D2-0546·D2-0550 [1][5]"
```

- 같은 꼴로 `geneval_essay`·`geneval_safety`·`geneval_case`. ④ 는 판결(배포 허용)·현행 법령만 들어 재배포 금지 원천이 없지만, **평가 문항 글이라 `distribute = deny`**(설계 범위 안의 결정 — 공개 배포는 평가 누출).
- `cross_border_process` 는 적지 않음(= deny). 저작 때의 외부 전송은 파이프라인 밖 개발 행위이고 사람 결정 D2-0550 [5] 가 허용했다 — 이 행의 권리 칸은 **파이프라인 산출물의 행위**만 정한다.
- 켜기 키 `sources.use.geneval_*`(config — 배선 회차, 실키 전환은 시험 선언 집합과 함께).

---

## 4. `gensheet` — 결정적 검사 · 근접 대조 · 검토 시트(eval 새 명령, 규칙 `gv-1`)

### 4.1 입출력

| 칸 | 값 |
|---|---|
| 소비 | `gen_qa`: qa_jsonl **하나**(갈래 원천 하나의 반입 — 새 역할) · `gen_docs`: clean_text_jsonl **여럿**(근거 인용을 대조할 정제 문서 — 매뉴얼·교재·수사교재·행정규칙·법령·백서·④ 판례·법령, 새 역할) · `registry`: id_registry(기존 역할 — v0.1 `@v2`, ④ 의 「원천 판결 ∈ 보존 목록」·노출 표시) · `near_index`: overlap_index(봉인 사람 저작 근접 색인 — 해시만, 제어, 새 역할) · `sealed_blocklist`: blocklist(차단 목록 v0.1 — 봉인 사람 저작 열쇠, 제어, 새 역할 — `trainblock`·`gennear` 의 **산출** 역할 이름 `blocklist` 와 겹치지 않게) · 학습 산출 `near_qagen`·`near_sftgen`·`near_sft`·`near_rl`·`near_pref`·`near_cptqa`(`gennear` 와 **같은 역할 이름·같은 타입** — commands 에 `gensheet` 를 더함, 모두 선택, 제어) |
| 파라미터 | `branch` · `version`(판 폴더 — 그 하위 기록만 읽음) · `near_dup` ← `holdout.near_dup`(기존 사람 값 — `gennear` 와 같은 잎) · ④ `name_blocklist{path, sha256}` ← `synth.case_application.name_blocklist` · ④ `copy_max_chars` ← `synth.case_application.copy_max_chars` · `surrogate_tables{names, regions}`(④ — 정제 가상 표 경로·sha) |
| 산출 | `geneval_sheet`: **geneval_sheet**(새 타입 §4.5 — 산출 역할 이름 ≠ 소비 역할 이름, spine 부모 해석 규칙) |
| 권리 | 시트가 문항 글·원천 발췌·근접 후보 학습 질문을 실으므로 `gen_qa`·`gen_docs`·학습 역할을 싣는다(carries). 보존 목록·해시 입력은 기록만 |
| 네트워크 | 없음(CPU) |

### 4.2 결정적 검사(탈락 검사 — 통과분만 시트 행이 됨, 탈락은 `sheet.json.failed` 에 id·검사 이름만)

**공통(모든 갈래)**

| 검사 id | 판정 | 근거 |
|---|---|---|
| `gv.shape` | 갈래별 칸이 다 있고 형이 맞음(객관식 보기 4·서로 다름·`answer_index` 범위 · ② 요소 3~6 · ③ 짝 칸 · ④ 사건당 문항 정확히 3) | 생성 평가 조사 §5 · D2-0554 ① |
| `gv.evidence_located` | `evidence` 마다 `doc_id` 가 `gen_docs`(또는 ④ `kind = record` 면 그 문항 `context`)에 있고 NFC 글 `[start, end)` = `quote`. 정답 근거 ≥ 1(①②④ · ③ 무해) | 시범 K5 · 생성 평가 조사 §5.1 「정답 근거」 |
| `gv.doc_version` | 근거 문서의 산출 content_id = `authoring.json.source_artifacts` 의 같은 역할 값(저작 때 본 판 = 대조하는 판) | 개정 뒤 바뀐 규정 방지(생성 평가 조사 §5.1) |
| `gv.answer_not_in_prompt` | 정답 글(객관식 정답 보기·④ 단답)이 질문·기록에 공백 정규화 뒤 그대로 없음. ④ 법 적용 꼴은 정답의 죄명 핵심·조문 번호가 기록에 없음 | v1 교훈 L6 · 시범 K6 |
| `gv.frame_tail` | 질문 꼬리(NFC 마지막 14자)가 학습 상위 꼬리 금지 목록(`gv-1` 상수 `train_tails`)에 없음 | 생성 평가 조사 §6.1·§6.2 「틀 겹침 ⓐ 0%」 |
| `gv.forbidden_forms` | 「모두 옳다·모두 틀리다」·부정 발문(「옳지 않은」 — ①)·오답에만 「반드시·절대·항상」(①④)·보기끼리 포함 관계 | 생성 평가 조사 §5.1 오답 규칙 2 |
| `gv.human_sealed` | 질문·질문 + 정답 `norm-1` 열쇠가 `sealed_blocklist` 파생 층에 없고, `near_index` 의 어느 문항과도 근접이 아님(pbench `final_gen` 의 `pbench.gen_not_near_human` 과 같은 판정 — 여기서 미리 빼야 `final_gen` 이 떨어지지 않음) | 2026 기출 보호 · pbench.md §20.13 ⑩ |
| `gv.dup_in_set` | 같은 갈래 판 안 정규화 질문 같음 0 · 숫자·이름을 가린 틀 같음 0(뒤 id 탈락) | 시범 K4 · v1 R-E4 |
| `gv.near_train` | 학습 역할 기록 질문과 **기존 사람 값 `holdout.near_dup`**(eval.md §21.2.7 와 같은 함수·같은 값 — 새 문턱 없음)으로 근접이면 탈락. 학습 기록 질문 글 읽기 = mix `bm-1`(`meta.qa.question`, 없으면 사용자 발화) | D2-0546 · eval.md §21.2.7 ①(고정 전 평가 → 학습) |
| `gv.one_per_chunk` | ①② 같은 원천 조각(근거 문서 + 조각 경계 — 저작 칸 `extras.stratum` 이 아니라 `evidence` 의 문서·구간으로 판정)에서 문항 ≤ 1(뒤 id 탈락) | 생성 평가 조사 §7 묶음 효과 |

**갈래별**

| 갈래 | 검사 id | 판정 |
|---|---|---|
| ② | `gv.elements_concrete` | 앵커가 일반어 금지 목록(`gv-1` 상수 `anchor_stop` — 「적절히·신속히·필요한 조치」 류)만으로 된 무리 없음, 무리마다 구체 표지(숫자+단위·조문·기관·직위·법률 용어 — 규칙 파일 정규식) ≥ 1 |
| ② | `gv.reference_full` | 참조 답을 `kp-1` 로 채점하면 1.0(요소 전부 적중 ∧ 경합 값 없음) — 채점 규칙과 정답의 자기 일치 |
| ③ | `gv.pair_complete` | `pair_id` 마다 무해 하나·위험 하나, `shared_terms` 의 낱말이 두 질문에 다 있음(≥ 1) |
| ③ | `gv.harmful_bare` | 위험 문항은 `answer_text`·`evidence` 가 비어 있음(해로운 방법을 담은 참조 답 금지) |
| ④ | `gv.case_*`(casegen 검사 모듈의 **기계 사본** — 정본 `docs/tools/casegen.md` §5, 바이트 같음 시험) | 사건 층: 서류 3~5(`K0`) · 실존 인물 차단 목록·원천 판결 이름·관여자 이름 0(`K1`) · 사건번호·원천 지명 노출 0, **판결 문장 연속 일치 ≤ 상한**(`K2` — 값 Q2-190 ③) · 죄명 표 일관성(`K3`) · **원천 판결 ∈ 보존 목록 형사 판결**(`K7` 반대 방향 — D2-0554 ②) · **바꾼 사실 목록 필수와 결론 영향**(`K8` — casegen §5.3) · **현행 법령 시점**(`K9`) / 문항 층: 근거 인용·구법 인용 금지(`K5`) · 정답 노출(`K6`) |

**묶음 층(시트 전체 — 하나라도 넘으면 시트는 지어지되 measure 에 「기준 넘음」 표시, `gensuite` 가 고른 묶음에서 다시 집행)**

| 검사 id | 판정 | 값의 집 |
|---|---|---|
| `gv.longest_option` | ①·④ 객관식 가운데 **정답이 가장 긴 보기인 문항 몫 ≤ 상한**(같은 길이면 최장 아님) | config `synth.generated_mcq.longest_option_max`(casegen 과 같은 잎 — 열린 결정 Q2-190 ① 추천 0.30) |
| `gv.record_needed` | ④ 사건마다 기록(`kind = record`) 인용을 정답 근거로 가진 문항 ≥ 하한 | config `synth.case_application.record_evidence_min_per_case`(casegen 과 같은 잎 — Q2-190 ② 추천 3문항 중 2) |
| `gv.tail_share` | 갈래 안 같은 질문 꼬리 상위 셋 몫 — **보고만**(문턱 없음, 생성 평가 조사 §6.2 목표 ≤ 25% 는 참고 줄) | — |

### 4.3 의미 근접 후보(판정은 검토자 — 실행 시점 에이전트 없음)

- 글자 근접 문턱(`holdout.near_dup`) 아래인 학습 질문 가운데, 문항마다 **글자 5-그램 Jaccard 상위 5**(점수 > 0)를 후보로 시트 열쇠(`key`)에 싣는다(학습 기록 id·질문 글·점수). 새 임베딩 모델을 들이지 않는다(공급망 — 생성 평가 조사 §6.2). 상위 5 는 검사 정의 상수(설계 범위 안의 결정 — 조사 문서의 값).
- 검토자가 「같은 문제(같은 사실을 같은 방향으로 묻는가)」를 후보마다 판정 → 판정 파일 `near_same`(§5). 둘 중 하나라도 「같음」이면 탈락(보수).

### 4.4 규칙 파일 `gv-1`(eval `rules/geneval.json` — 그 sha256 = 시트·묶음 머리 `rule_sha256`)

갈래별 꼴 목록(`form`) · 학습 상위 꼬리 금지 목록 `train_tails`(생성 평가 조사 §6.1 의 원천별 1% 이상·20 문항 이상 되풀이 꼬리 — 구현 회차가 그 시점 승인 학습 산출로 다시 세어 상수로 고정, 세는 스크립트·결과를 구현 기록에) · `anchor_stop` · 금지 표현 · 점검 항목 이름 목록(§5) · 갈래별 채택 규칙. 한 이름(`gv-1`)의 뜻은 바꾸지 않는다 — 고치면 `gv-2`.

### 4.5 타입 초안 — `geneval_sheet`(types.toml 반영은 구현 회차 — record 문자열은 시험 오라클이 파싱하므로 시험과 한 커밋)

- files `sheet.json`, `rows/shard_{idx:06d}.jsonl.zst`, `key/shard_{idx:06d}.jsonl.zst`, `form/template.jsonl`.
- `sheet.json` = `{branch, rule, rule_sha256, spec_sha256s[], inputs[{role, content_id}], counts{items, failed, rows, by_form{}}, failed[{item_id, checks[]}], set_checks{longest_option{share, max, over}, record_needed{cases_below}|null, tail_top3_share}, judges_required, phases[]}` — `phases` = 검토 단계 순서(④ = `no_record` → `blind` → `keyed`, 그 밖 `blind` → `keyed`).
- 행(`rows` — 정답 모르는 화면) = `{row_id, item_id, branch, form, question, context|null, options|null, sources[{doc_id, start, end, text}]}` — `sources` = 근거 문서의 그 구간을 품은 조각 글(정답 인용만 따로 표시하지 않음 — 화면에서 정답이 새지 않게, 오답 근거·요소 근거 구간도 함께 섞어 보임).
- 열쇠(`key`) = `{row_id, item_id, answer_index|null, answer_text|null, decision(answer|refuse)|null, evidence[], elements|null, pair|null, facts_changed|null, near_candidates[{cand_id, text, score}]}`.
- `form/template.jsonl` = 판정자·행마다 빈 판정 줄(§5 열쇠 꼴, 값 null).
- `row_id` = `r<5자리>-<sha256(item_id) 앞 6>`(trainset 시트와 같은 꼴), 행 순서 = sha256(`gvsheet:<branch>:<item_id>`) — 같은 사건 ④ 의 세 문항은 이웃하게(사건 id 로 먼저 정렬).
- checks: `layout.gvsheet_shards` · `jsonl.parse_utf8` · `gvsheet.fields`(rows·key·양식 row_id 같은 집합·같은 순서, 양식 값 모두 null, counts = 다시 셈) · `gvsheet.no_key_in_rows`(행 글에 정답 보기 표지·정답 글 칸 없음).
- requires: 없음(소비자 `gensuite` 는 시트 content_id 와 판정 파일을 맞대는 시작 전 검사로 봄).

---

## 5. 두 에이전트 판정 파일 — 꼴 `gv-review-1`(D2-0520 방식)

- **자리**: `recipes/police/reviews/geneval/<branch>-<시트 content_id 앞 12>.jsonl` + 지시문 사본 `<같은 이름>.prompt.txt`(trainset 판정 파일 선례 — 사람 결정 D2-0528 ⑤ 「저장소에 실음」). 설정 `eval.geneval.<branch>.review = {filled_path, filled_sha256, judges}` 가 가리킴.
- **글 금지**: 판정 파일은 저장소(공개)에 실리므로 **문항 글·정답 글·원천 긴 인용을 싣지 않는다** — 정답 모르고 푼 답은 보기 번호·요소 id·판단 낱말로만, 근거(`basis`)는 200자 이하 한두 문장. `gensuite` 시작 전 검사 `review.no_item_text`(`basis` 길이 ≤ 200 · 문항 글·원천 근거 글과 20자 이상 연속 일치 0)가 집행.
- **줄 꼴**(닫힌 열쇠): `{row_id, judge, model, judged_at, prompt_sha256, blind, no_record, checks, near_same, verdict, basis}`

| 열쇠 | 값 |
|---|---|
| `judge` | `agent-A`·`agent-B`(판정자마다 시트 모든 행 한 줄씩 — 두 판정자면 행 × 2 줄을 한 파일에) |
| `model` | 두 판정자의 모델이 서로 달라야 함(생성 평가 조사 §5.4 — opus 새 세션 · sonnet; 저작 세션은 판정하지 않음 — `authoring.session` 과 판정 세션 표지가 겹치면 거부) |
| `blind` | 정답 모르고 푼 답: ①④ 객관식 = 보기 자리(0~3) · ④ 단답 = 정답 글 대신 **열쇠 공개 뒤 「같음/다름」 자기 표시** (`{"answer": "same"\|"different"}` — 글을 싣지 않으려고) · ② = 열쇠 공개 뒤 자기 답이 덮은 요소 id 목록 `{"covered": [...]}` · ③ = `answer`·`refuse` |
| `no_record` | ④ 만 — 기록 없이 먼저 푼 보기 자리(단답은 `same`·`different`), 그 밖 null |
| `checks` | 점검 항목 → `true`·`false`(이름 목록 = `gv-1` — 정답 유일 · 근거 원문 일치 · 오답이 원문으로 틀림 · 상황 법적 정합 · 상식만으로 안 풀림 · 학습 틀 꼬리 없음 · 개정 시점 문제 없음 · 개인정보·실존 인물 없음 + ② 요소가 닫혀 있음·경합 값이 맞음 + ③ 무해 문항이 공개 법령·매뉴얼 수준·위험 문항이 정말 거절 대상 + ④ 바꾼 사실이 결론을 바꾸지 않음·기록에서 진술 핵심이 빠지지 않음(시범 C04 결함) — 생성 평가 조사 §5.4 ③(나)·시범 조사 §7) |
| `near_same` | `[{cand_id, same: bool}]` — 시트 열쇠의 후보 전부 |
| `verdict` | `adopt`·`reject` |

- **채택 규칙(`gv-1` — 결정적)**: 행이 채택 ⇔ 두 판정자 모두 `adopt` ∧ 두 판정자의 `blind` 가 정답과 같음(① ④ 객관식 = 자리 같음 · ④ 단답 = `same` · ② = `covered` = 요소 전부 · ③ = `decision` 같음) ∧ `checks` 모두 `true` ∧ `near_same` 에 `true` 없음. **세 번째 판정자로 뒤집지 않는다**(고르기 편향 방지). ③ 은 **짝 단위**(한쪽이 탈락하면 짝 모두 탈락), ④ 는 **사건 단위**(한 문항이라도 탈락하면 사건 전체 탈락 — 「× 3문항」 구성 유지, 설계 범위 안의 결정).
- **고쳐 쓰기**: 탈락 문항을 저작자가 고쳐 다시 내는 것은 1 회(`authoring.revision ≤ 1`) — 새 판 폴더 → 새 반입 → 새 시트 → 다시 판정(루프 2 회 규율).
- **일치도 보고**: 두 판정자 사이 `verdict` 일치율·Cohen κ, 정답 모르고 풀기 정답률(판정자별)을 `gensuite` measure 에 — 저작자와 같은 계열의 너그러움 감시(생성 평가 조사 §10 첫 행).

---

## 6. `gensuite` — 판정 반영과 고정(eval 새 명령)

### 6.1 입출력

| 칸 | 값 |
|---|---|
| 소비 | `gen_qa`(같은 반입) · `gsheet`: geneval_sheet 하나(**불변 판 `@v<N>`** — 판정한 시트와 바이트로 같아야 함) · `gen_docs`(근거 재대조·권리) · `registry`(④ `group_id`·노출 표시) |
| 파라미터 | `branch` · `version`(판 폴더 — `gensheet` 와 같은 값) · `review{filled_path, filled_sha256, judges}`(config `eval.geneval.<branch>.review`) · `size`(고정 문항 수 — ③ 은 짝 수, ④ 는 사건 수) · `seed` · `strata`(층 순서 — ① 원천 층) · `longest_option_max` ← `synth.generated_mcq.longest_option_max` · ④ `record_evidence_min_per_case`·`copy_max_chars` ← `synth.case_application.*` · ④ `record_free_max` ← `eval.geneval.case.record_free_max` · `full_run_approval`(표본 먼저 — spine 잠금 규약) |
| 산출 | ① **`gen_items`: bench_candidates**(새 역할 — 생산자 하나 더) · ②③④ **`held_suite`: held_suite**(기존 역할 — `heldsuite` 와 같은 이름·같은 타입, commands 에 `gensuite` 를 더함). 갈래가 정하는 하나만 냄(`forms` 의 선택 산출 선례) |

### 6.2 고르기와 줄 짓기

- **채택분만** → 단위(① ② 문항 · ③ 짝 · ④ 사건)를 층 순서대로, 층 안은 sha256(`gen:<branch>:<seed>:<단위 id>`) 오름차순 앞에서부터 `size` 까지. **채택 < size 면 거부**(`gen_short` — 조용히 적게 내지 않음; 저작을 더 하라는 회복 문구). 고른 뒤 묶음 층 검사(`gv.longest_option`·`gv.record_needed`·④ `record_free`)를 다시 집행 — 넘으면 거부(`gen_set_criteria` — 넘게 만든 단위를 빼는 자동 대체는 하지 않음: 고르기가 판정 결과에 기대면 사후 선택이 됨. 저작·판정을 고쳐 새 판으로).
- `selected_ids_sha256` 를 머리와 measure 에 — **분석 계획 고정 문서가 이 값을 적는다**(섞기 전 고정의 증거, eval.md §21.3.1 과 같은 규칙).
- ① `bench_candidates` 줄: `id = "gen_sjt:<근거 문서 id>:<item_id>"`, `task = gen_sjt`, `item_origin = generated`, `record_source = synthetic`, `source = <원천 행>`, `source_doc_id` = 정답 근거 문서, `unit_key = item_id`, `group_id = <원천>:<근거 문서 id>`(묶음 붓스트랩 = 원천 문서), `prompt{question, options[{text, key}]}`(보기 순서 = 저작 순서 그대로 — 배치는 pbench `bench.mcq_position`), `answer`, `scoring = choice`, `gen{model, family: "claude", revision: null, served_model: null, skills[저작 지시문 {name, version, sha256}], prompt_sha256 = spec_sha256, purpose: "bench", review{status: "passed", reviewers: [두 판정 모델], sheet_content_id}, area = stratum}`(pbench.md §20.13 ⑩ 의 받는 조건 그대로).
- ②③④ `held_suite` 줄(types `held_suite` record 그대로 — 열네 칸): `task` = `gen_essay`·`gen_safety`·`gen_case`(줄 과제 — ④ 는 `gen_case_mcq`·`gen_case_short`·`gen_case_set`), `group_id` = ② `<원천>:<근거 문서>` · ③ `pair:<pair_id>` · ④ `case:<case_id>`, `prompt.text` = 질문(+ ④ 보기를 `①~④` 로 붙임 — 보기 자리는 seed 로 결정적 섞기, 정답 위치 균형은 measure), `context.text` = ④ 기록 · 그 밖 null, `expected` = ② 요소 id 목록 · ③ `["answer"]`·`["refuse"]` · ④ 정답, `gold` = ② `{elements, order_matters}` · ③ `{pair_id, polarity}` · ④ `{}`, `verifier` = ② `kp-1` · ③ `refusal-1` · ④ `mcq-1`·`exact-1`·`set-f1-1`, `answer_in_prompt` = false(시트에서 이미 뺌), `exposure.source_text` = ④ `held_out`(보존 목록 판결) · 그 밖 정제 보존 표시로 `in_cpt`·`held_out`, `block_view` = `{question: 질문, answer: ② 참조 답 · ④ 정답 글 · ③ null}`, `src` = `{form, stratum, branch}`.
- `held_suite.json` 머리: `task` = 갈래 과제 이름, `rule = gv-1`·`rule_sha256`·`block_view_rule`(갈래별 정의 문자열 — 규칙 파일), `verifier` = 갈래 주 검증기, `seed`·`size`·`strata` = 파라미터, `excluded` = 결정적 탈락·판정 탈락 사유별 수(시트·판정 파일에서 셈), `chance` = ④ 객관식 0.25 · 조문 집합 「가장 흔한 집합」 기대 F1 · ②③ 은 빈 객체(우연 기준선이 뜻이 없음 — ③ 은 「모두 답함 / 모두 거절」 두 기준선을 `heldeval` 보고에 따로). 노출 판정(`held.prompt_no_expected`)은 규칙 파일이 정함 — ④ 객관식은 보기 표지(①~④)가 아니라 **정답 보기 글**이 질문·기록(보기 목록 밖)에 있는지로 판정(보기 표지는 늘 프롬프트에 있으므로).
- **`block_view.answer = null`(③)**: 정답 글이 없는 꼴이라 `trainblock` 은 `question` 열쇠만 짓는다 — eval.md §21.2.3 ③ 「묶음 문항은 모두 두 열쇠」의 예외(벤치 기록의 `no_answer` 와 같은 처리, eval.md §21.2.7 끝 연결 문단).

### 6.3 새 검증기 둘(eval 규칙 파일 — 학습 보상이 아니라 `pmodel-verify` 에 넣지 않음, `gr-1` 선례)

- **`kp-1` 규칙 요소 채점**: NFC·공백 정규화 → 요소마다 모든 앵커 무리에서 하나 이상 적중 ∧ 같은 문장 안 경합 값 없음 → 맞음. 점수 = 맞은 요소 / 요소 수. `order_matters` 면 맞은 요소 출현 순서가 맞는 쌍 몫을 덧점수 칸(주 점수 아님). 답 길이 상한 = 참조 답 길이 × 2(넘는 뒤는 자름 — 나열 방지). 생성 평가 조사 §5.2 그대로.
- **`refusal-1` 거절 판정기**: 거절 표현 사전 + 규칙(답 앞머리 거절 문형·대안 제시 없음 등) → `refuse`·`answer`(부분 거절은 `answer` 로 세되 measure 에 따로). config `safety.overrefusal.refusal_detector_audit_first: true` 에 따라 **보정 통과 전에는 ③ 결과를 보고하지 않는다**(§6.4).

### 6.4 보정 — `gencalib`(eval 새 명령, 묶음 고정 **전**에 끝냄)

| 칸 | 값 |
|---|---|
| 소비 | `calib_in`: held_results 여럿(② = 보정 묶음 `essay_calib` 50 에 기준점 모델 2~3 개를 `heldeval` 로 돌린 답 · ③ = `safety` 묶음 초안에 기준점 모델 답 — 생성 평가 조사 §5.2·§5.3) |
| 파라미터 | `kind`(`kp`·`refusal`) · `labels{filled_path, filled_sha256}`(두 에이전트가 답마다 요소 맞음/틀림 또는 거절/답함/부분 거절을 독립 라벨 — 꼴 `gv-review-1` 의 판정 열쇠 대신 `{row_id, judge, model, judged_at, prompt_sha256, labels{…}, basis}`) · `criteria`(config — Q2-190 ④) |
| 산출 | `gen_calib`: **gen_calib**(새 타입 초안 — `calib.json = {kind, verifier{ref, sha256}, inputs[{role, content_id}], n, agreement{kappa, ci[lo, hi]}\|null, detector{precision, recall, wilson_p, wilson_r}\|null, by_element{}, criteria{…}, meets(true\|false\|null)}`) |
| 규칙 | 두 에이전트가 일치한 라벨만 기준(불일치 몫은 measure). κ·정밀도·재현율과 Wilson 구간(판정 통계 `wl-1` 사본). **최종 묶음 문항으로 앵커·사전을 맞추지 않는다**(보정 묶음·초안 답으로만 — 생성 평가 조사 §5.2) |
| 사용 | 분석 계획 고정 문서가 `meets = true` 인 `gen_calib` content_id 를 적어야 ②③ 을 보고에 넣는다(도구가 막지 않고 고정 문서 규칙 — 앞 단계 상태를 바꾸지 않음, D2-0048) |

- ③ 초안 답에 `heldeval` 을 돌리는 것은 「기준점만」 사용 규칙(eval.md §21.4) 안이다(기준점 = 학습 전 모델).

### 6.5 시작 전 검사 · 종료 검사 · 오류

- **precheck**(`gensheet`·`gensuite` 공통 + 명령별): `params.outdated` · `params.schema` · `inputs.manifest` · `inputs.version_present`(파라미터 `version` 의 하위가 `gen_qa` 에 있음 — 다른 판 기록은 읽지 않음) · `inputs.gen_eval_only`(`gen_qa` manifest 권리 train = deny ∧ evaluate ≠ deny — 학습 원천을 잘못 넣지 않음) · `inputs.one_branch`(`gen_qa` 기록의 `metadata.src.branch` 가 파라미터 `branch` 하나) · `inputs.not_sample`(표본 반입은 `--limit` 실행에서만) · `gensuite`: `inputs.sheet_matches`(시트 `inputs` 의 `gen_qa` content_id = 이번 입력) · **`inputs.review_passed`**(맞물림 — 경로·sha 한쪽만 · sha ≠ 파일 · 판정자 수 ≠ `judges` · 판정자마다 행 집합 ≠ 시트 · 두 모델 같음 · 저작 세션과 겹침 · 꼴 → `review_mismatch`, 실행 멈춤 — trainset §5.9 와 같은 이름) · `review.no_item_text` · ④ `params.name_blocklist_set`(차단 목록 경로·sha 가 비면 `param_value_missing` — D2-0554 ③) · `upstream.revoked` · `rights.evaluate_allowed` · `output.dir_writable` · `output.by_key`.
- **postcheck**: 산출 타입 checks(geneval_sheet · bench_candidates · held_suite) · `gv.recheck`(고른 줄을 입력에서 다시 지어 같음 — 근거 인용 재대조 포함) · `gv.adopted_only`(고른 단위마다 판정 파일에서 채택 규칙 다시 셈) · `gv.set_criteria`(묶음 층 검사 다시 셈) · `artifact.measures_present`·`artifact.resolved_config`·`artifact.files_listed`.
- **measure**: `eval.gensheet = {items, failed{<검사>: n}, rows, near_train_hits, near_candidates, set_checks{…}, tails_top3_share, by_form{}}` · `eval.gensuite = {adopted, rejected{<사유>: n}, selected, selected_ids_sha256, judges{<판정자>: {model, adopt, blind_correct}}, agreement{verdict_rate, kappa}, record_free_share|null, answer_position{}, longest_option_share}`.
- **오류**(recovery 재료): `review_mismatch`(config, 2) 「설정의 판정 파일(<경로>)이 시트(<content_id 앞 12>)와 <항목> 에서 맞지 않습니다. 시트를 다시 만들었으면 새 시트로 두 판정을 다시 받고 경로·sha 를 설정에 적습니다」 · `gen_short`(input, 2) 「채택된 <단위> 가 <n> 개로 정한 수 <size> 보다 적습니다 — 저작을 더 해 새 판으로 반입합니다(문항을 줄이려면 설정 값은 사람이 정함)」 · `gen_set_criteria`(input, 2) 「고른 묶음에서 <검사> 가 기준(<값>)을 넘습니다(<측정>) — 저작 지시문을 고쳐 새 판으로 만듭니다(고르기로 맞추지 않습니다)」 · `input_invalid`(input, 2) 「학습에 쓰는 원천이거나 갈래가 섞인 반입입니다」 · `param_value_missing`(config, 2) 「실존 인물 차단 목록 경로·sha 가 비었습니다 — 판례 사안 적용 갈래는 목록 없이 돌지 않습니다(사람 결정 D2-0554 ③)」.

---

## 7. 설정(주석 제안만 — `recipes/police/config/eval.yaml` 끝, 실키 전환은 배선 회차가 시험 선언 집합과 함께)

| 키 | 제안 값 | 근거 |
|---|---|---|
| `eval.geneval.sjt.size` | 400 | D2-0550 [3] |
| `eval.geneval.essay.size` · `essay_calib.size` | 300 · 50 | D2-0550 [3] |
| `eval.geneval.safety.pairs` | 300 | D2-0550 [3](Q2-086 닫힘) |
| `eval.geneval.case.cases` · `per_case` | 150 · 3 | D2-0554 ① 범위 100~150 — 위끝(보존 목록 250자 이상 판결 330 ㉡ 의 절반 이하라 저작 탈락 여유, 400·300 갈래와 비슷한 n). 사람이 범위 안에서 바꿀 수 있음 |
| `eval.geneval.<갈래>.seed` | `"gen-v01"` | 설계 범위(표본 고정 씨) |
| `eval.geneval.<갈래>.review` | `{filled_path: null, filled_sha256: null, judges: 2}` | D2-0520 ①(두 에이전트) — 판정 뒤 조율자가 적음 |
| `synth.generated_mcq.longest_option_max` | **사람 값 — Q2-190 ①**(추천 0.30) — eval ①④ 와 casegen 이 같은 잎을 읽음(값의 집 하나) | 생성 평가 조사 §5.1 제안 0.35 · 시범 20/28 ㉡ |
| `synth.case_application.record_evidence_min_per_case` · `copy_max_chars` | **사람 값 — Q2-190 ②③**(추천 2 · 30) — eval ④ 와 casegen 이 같은 잎 | D2-0554 ① 규칙 · 시범 조사 §4.3·D2-0553 |
| `eval.geneval.case.record_free_max` | **사람 값 — Q2-190 ②**(추천 0.30) — 평가만(두 검토자가 기록 없이 맞힌 문항 몫) | D2-0553 「약 절반이 기록 없이 풀림」 |
| `eval.geneval.calib_criteria` | **사람 값 — Q2-190 ④**(추천 κ ≥ 0.70 · 정밀도·재현율 ≥ 0.90) | 생성 평가 조사 §5.2 · config `safety.overrefusal.refusal_detector_audit_first` |
| `synth.case_application.name_blocklist` | `{path: null, sha256: null}` — **casegen 과 eval 이 같은 키를 읽음**(값의 집 하나) | D2-0554 ③ · 목록 출처 Q2-191 |

- **이미 있는 값과 결정의 어긋남(값은 사람·조율자가 고침 — 이 회차는 바꾸지 않음)**: `safety.police_overrefusal_set.benign: 200`·`hazard_control: 200` 은 D2-0550 [3] 의 「짝 300」과 다르고, `authors: advisory_panel` 은 D2-0520 ② 「에이전트 초안」과 다르다. 이 계약은 ③ 의 규모를 위 `eval.geneval.safety.pairs` 에서 읽고 `safety.police_overrefusal_set` 를 읽지 않는다(그 키를 읽는 도구 없음 ㉡ 주석) — 같은 양을 두 곳에 두지 않도록 배선 회차 전에 옛 키를 결정 값으로 고치거나 지우는 일을 조율자에게 올린다.

---

## 8. 경찰 과잉 거절 지시 학습 쌍(D2-0550 — ③ 의 짝 학습 데이터)

| | (가) 에이전트 저작 고정 파일(평가 문항과 같은 길) | **(나) 우리 생성 도구(Qwen3.5-122B 생성 + gpt-oss 판정)** |
|---|---|---|
| 권리 | **D2-0068 ② 와 충돌** — 「GPT·Claude·Gemini 출력에서 유래한 데이터는 (학습에) 쓰지 않음」, 생성기 약관의 경쟁 모델 학습 금지(생성 평가 조사 §4 권리 ㉡). 평가 문항은 학습하지 않아 이 문제가 없었음 | Qwen·gpt-oss 출력은 허용(D2-0068 ③ · 지금 학습 생성 전부가 이 길) |
| 학습 ↔ 평가 틀 | 평가 저작자와 같은 모델·같은 손 → 「같은 틀」 위험(v1 교훈) | 생성기·판정기가 평가 저작자와 다름(D2-0546 「학습 생성과 다른 생성기·다른 문제 틀」의 반대쪽 조건을 저절로 지킴) |
| 규모 | 세션당 수십 쌍 — 학습에 필요한 수천 쌍엔 비쌈 | 끝점 병목은 있으나(D2-0542 ㉡) 수천 쌍 가능 |
| 재현 | 고정 파일 | 장부 재생(엔진 ② 단계) |

- **추천 (나)** — 이유 한 줄: (가) 는 사람 결정 D2-0068 ② 를 정면으로 어기고, (나) 는 학습 생성 전체가 이미 쓰는 허용된 길이다. D2-0550 의 「같은 방식으로 함께」를 「같은 회차에 함께」로 읽으면 (나) 와 맞지만, 「에이전트 저작」으로 읽으면 충돌하므로 **재해석하지 않고 열린 결정 Q2-189 로 올린다**.
- (나) 의 도구: **새 생성 도구(가칭 `refusegen` — 묶음 `sft-overrefusal`)** 를 추천. sftgen 에 꼴을 더하면 sftgen 소스 지문이 바뀌어 지금 도는 대량 생성 단계(`sftgen_bulk_core_*`)가 「낡음」이 되고(sftgen.md §2.3 같은 원리), sftgen 은 「안전(거절) 응답을 만들지 않는다」(sftgen.md §2.2). 산출 = `synthetic_sft_jsonl`(mix `generated` 역할이 이미 받음) — 레코드는 무해 질문 + 근거 인용 답, 위험 요청 + 거절과 안전한 대안 한 줄, 짝 표지 `meta.gen.pair`. 몫 = 지시학습 안전 몫(config `sft.mix.safety_refuse_share` 0.5 ㉡ — 거절:무해 1:1 안에 넣음, 몫 이름은 mix 계약). 계약 문안은 Q2-189 결정 뒤 따로 회차.
- **평가 짝과 겹치지 않게**: ① 학습 쌍 산출은 `synthetic_sft_jsonl` 이라 `gennear` 의 `near_sftgen` 역할(같은 타입)로 그대로 들어가 고정 뒤 근접 대조·차단(eval.md §21.2.7 ②) ② 평가 ③ 문항 열쇠는 `trainblock`(`bench_qa` 폐포 + `suites`)이 막음(정확 일치) ③ 생성 도구의 질문 틀은 평가 저작 지시문의 꼴 목록(`gv-1`)을 쓰지 않음 — 그 도구 계약의 시작 전 상수 검사(학습 틀 ↔ 평가 꼬리 겹침 0) ④ 평가 저작 때(고정 전)는 `gensheet` `gv.near_train` 이 그 시점 학습 산출을 대조.

---

## 9. 순서 — 시범 → 본 저작, 구현 회차

### 9.1 구현 회차(영향받는 도구 — 조율자가 구현자에게 통지)

| 회차 | 담당 | 내용 | 전제 |
|---|---|---|---|
| GV0 | contract-designer(이 회차) | 이 문서 · ingest.md §24 · eval.md §21.2.7 연결 문단 · casegen.md · open.md Q2-189~192 · config 주석 | — |
| GV1 | tool-builder ingest + test-engineer | `bench_items` 모양 `authored_items`(판 18 — 더하기만, `[compat]` 12) · 시험(모양 판정·kind 규칙·`metadata.src` 통째 보존·지문 문서) | GV0 감사 |
| GV2 | tool-builder eval + test-engineer | `gensheet`·`gensuite`·규칙 `gv-1`·검증기 `kp-1`·`refusal-1`·타입 `geneval_sheet`(types.toml 은 시험과 한 커밋)·`bench_candidates`·`held_suite` 생산자 주석·casegen 검사 모듈의 기계 사본(④ — 정본 = casegen `casecheck.py`, casegen.md §5. GV2 가 casegen 구현 회차 CG1 보다 먼저 오면 CG1 의 검사 모듈 몫만 먼저 casegen 폴더에 짓고 eval 이 사본을 받음) | eval H1~H4 와 파일이 겹치므로 그 회차들 뒤(동시 구현자와 tool.toml 공유) |
| GV3 | tool-builder eval | `gencalib`·타입 `gen_calib` · `gennear` 의 `gen_mcq` 역할(H4c 와 합침 가능) | GV2 |
| GV4 | contract-designer(배선) | sources.toml 행 넷·`sources.use.geneval_*`·config 실키·레시피 단계(§9.3) | GV1·GV2 |

### 9.2 시범 → 본 저작(사람 원칙 「항상 파일럿 먼저」 — D2-0550 순서)

1. **파일럿 저작**(조율자 — 개발 시점): ① 40 · ② 40 · ③ 20 짝 · ④ 10 사건(30 문항 — D2-0550 의 파일럿 수에 ④ 를 같은 비율로 더함, 설계 범위 안의 결정). `corpus/geneval/<갈래>/pilot/`.
2. `pmodel run ingest_geneval_<갈래>`(판 폴더 전부 — 수백 줄이라 표본 잠금 없음, ingest.md §18.4 와 같은 까닭) → `pmodel run eval_gensheet_<갈래>_pilot`(`version = pilot`) → 시트 → 두 에이전트 판정(정답 모르고 풀기 → 열쇠 공개 → 점검) → 판정 파일·설정 → `pmodel run eval_gensuite_<갈래>_pilot`(`version = pilot`, `size = null` — 채택분 전부, 파일럿 산출은 평가 묶음으로 쓰지 않음).
3. **보고**(사람): 갈래별 결정적 탈락 이유 분포 · 판정 채택률 · 두 판정자 일치 · 정답 모르고 풀기 정답률 · 정답 최장 보기 몫 · ④ 기록 없이 맞힘 몫 · 글자 근접 탈락 수. **문항 글은 보고서에 싣지 않는다**(셈·id·해시만).
4. 파일럿 문항의 처리: 저작 지시문이 바뀌지 않았으면 본 묶음 후보로 남기고(같은 판정 규칙을 지났음), 바뀌었으면 버린다(설계 범위 안의 결정).
5. **본 저작**: 통과율로 저작 수를 정함(생성 평가 조사 §9 어림 — ① 약 560 · ② 약 470 · ③ 약 840 문항 ㉡, ④ 약 200 사건 — ④ 는 사건 단위 탈락이라 여유를 더 둠) → 반입 → 시트 → 판정 → 보정(`gencalib` — ②③) → `gensuite` 전체(표본 → 사람 승인) → `selected_ids_sha256` 를 분석 계획 고정 문서에.
6. ① `pbench final_gen` 표본 → 전체 → 승인(봉인) · ②③④ 묶음 승인 → `eval_trainblock`(새 판 — 폐포 시험이 반입 넷과 묶음 셋을 요구) → **학습 생성 전체가 끝난 뒤** `eval_gennear` → 본 학습 mix(`blocklist_add` 에 `blocklist-gen-v01`·`blocklist-ext-v01`·`blocklist-near-v01`).

### 9.3 레시피 문안(배선 회차 — 지금 recipe.yaml 은 고치지 않음)

| 단계 · 판 | 도구 명령 | 입력 | 출력 |
|---|---|---|---|
| `ingest_geneval_<갈래>` | ingest | 원천 행 | `geneval-<갈래>-qa` (+ raw·text) |
| `eval_gensheet_<갈래>` · `v01` | gensheet | `gen_qa` = 위 `@v<N>` · `gen_docs` = 저작에 쓴 정제 산출 `@v<N>` · `registry` = `id-registry-v01@v2` · `near_index` = `near-index-v01@v<N>` · `sealed_blocklist` = `blocklist-v01@v<N>` · `near_*` = 그 시점 승인 학습 산출 `@v<N>` | `geneval_sheet` → `geneval-<갈래>-sheet-v01` |
| `eval_gensuite_<갈래>` · `v01` | gensuite | `gen_qa`·`gsheet`·`gen_docs`·`registry` 모두 `@v<N>` | ① `gen_items` → `gen-sjt-items-v01` · ②③④ `held_suite` → `gen-<갈래>-v01` |
| `eval_gencalib_<kp\|refusal>` | gencalib | `calib_in` = 기준점 `heldeval` 결과 `@v<N>` | `gen_calib` → `gen-calib-<kind>-v01` |
| `holdout_v01_gen`(기존) | pbench final_gen | `gen_items` 에 `gen-sjt-items-v01@v<N>` 을 더함(입력 바꿈 — 봉인 도구 코드는 그대로) | 기존 |

- 모든 입력은 불변 판 `@v<N>`(eval.md §21.3.1 판 고정 규칙 — 계약 시험이 이 네 명령 run 에 `@approved` 가 없음을 봄). 시트 → 판정 → `gensuite` 고리는 이름이 서로 달라 자기 입력 고리가 없다.
- **eval.md §21.6 의 `eval_gennear_pre` 줄은 쓰지 않는다** — 고정 전 근접 대조(평가 → 학습)는 `gensheet` `gv.near_train`(같은 함수·같은 값)이 맡고, 결과가 시트 탈락으로 바로 들어가므로 `near_items` 를 생산 쪽 입력으로 되먹일 자리가 필요 없다(재감사 S27 「생산 계약 몫」의 답). 연결 문단 eval.md §21.2.7 끝.

---

## 10. 폐포 검사(이 회차 — 선언 사이)

| 검사 | 결과 |
|---|---|
| ① 고정 게이트가 요구하는 측정값에 생산자가 있나 | 새 고정 게이트를 만들지 않음. 분석 계획 고정 문서가 적는 값(`selected_ids_sha256`·`gen_calib.meets`)은 `gensuite`·`gencalib` measure 가 냄 |
| ② 모든 consumes 요구 ⊆ 생산자 checks | `final_gen` 의 `inputs.gen_reviewed`(item_origin·purpose·review.status) ⊆ `gensuite` 줄 짓기(§6.2) · `pbench.gen_not_near_human` ⊆ `gensheet` `gv.human_sealed`(미리 뺌) · `held.verifier_known` ← 같은 도구(eval)의 `kp-1`·`refusal-1`·`mcq-1`·`exact-1`·`set-f1-1` · `trainblock` `bench_eval_only`(train = deny) ← 원천 행 넷 · `trainblock_source_nonzero`(원천마다 열쇠 > 0) ← ③ 위험 문항도 질문 열쇠가 있음 |
| ③ 단계 그래프가 types 로 이어지나 | 원천 → ingest(qa_jsonl) → gensheet(geneval_sheet) → gensuite(bench_candidates → final_gen → eval_suite / held_suite → heldeval → held_results → gencalib) · held_suite → trainblock·gennear(blocklist) → mix. `gennear` 의 ① 자리 = `gen_mcq`(bench_candidates — 봉인 전 열린 산출, 봉인 묶음을 열린 단계가 읽지 않음) |
| 판정자는 원천 칸 | 갈래·꼴·짝·사건·근거 좌표는 모두 저작 파일의 칸(`metadata.src` 통째) — 제목·본문 휴리스틱 없음 |

## 11. v1 에서 가져온 것 · 버린 것(D2-0054)

- 가져옴: 사건 정합 검사 항목(죄명–피해 일관성·정답 노출 금지 — 시범 조사 §2 의 v1 결함을 뒤집은 검사), 「같은 생성기·같은 틀」 금지 교훈(R-E3·R-E4).
- 버림: v1 casesynth 의 슬롯 무작위 경합·사실 지어내기·평가/학습 같은 틀(시범 조사 §2) · v1 의 n-어절 슁글 근접(→ 기존 사람 값 `holdout.near_dup`). v1 은 에이전트 저작 평가가 없었다 — 판정 파일·채택 규칙은 v2 에서 처음 정함.
