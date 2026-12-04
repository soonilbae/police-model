# mix — CPT 학습 데이터 조립(`cpt` → binidx)과 토큰 셈(`count` → token_census) — 계약 판 1(세로 한 줄 최소 몫)·판 4(§14)·판 5(§15)·문서 표집(§16)·후보 비교 학습 자료 임시 우회 길(§17)·판 6 문안 v0.1 받기(§18 — 구현 대기)·**판 7 문안 — 정해 둔 값을 읽고 지키는 혼합(§19 — 구현 대기)**·되새김 장르 판정 표(§22)·trainset 판 2 규칙 문답 받기(§23 — 2026-11-18 문안, 구현 대기)·rl 노출 열쇠 상한·외부 쌍 분모·실규모 구조(§25 — D2-0532)·**판 8 문안 — `meta.qa` 없는 학습 기록의 차단 재료·추가 차단 목록과의 보존 목록 대조·근접 대조 빠짐 막기(§26 — 2026-11-19, 구현 대기)**·**판 8 문안 둘째 몫(처음 이름 「판 9」 — 감사 PT10 으로 §26 과 한 회차 M4·한 판 8) — 필요 토큰 계산과 적정성 점검표·행정규칙 첨부 반복 그룹·문서 경계 단위·blend 문서 표집(파일럿 자료)(§27 — 사람 결정 D2-0562·D2-0563, 2026-11-20, 구현 대기)**·**판 9 문안 — 회차 MX-rw: 지시학습 몫 전체 기준·C 갈래 혼합 S_C·응답 재작성 산출 받기·되새김 0·객관식 보고(§31 — 사람 결정 D2-0608, 2026-11-22, 구현 대기)**·**판 11 문안 — 닫힌 책 문답 `cb-1`: 모든 원천의 사전학습 문답을 원문과 다른 문서로, 자기 원문을 본 뒤에만(§38 — 사람 결정 D2-0671 ①·D2-0672, 2026-11-24, 구현 MX-cb·C-cb 대기)**

> **정제 판 2 수용은 H20 단계 D의 계약·도구 판 올림 회차에서 완료합니다(D2-0335).** 사본 13값만으로 수용 조건이 충족된 것은 아닙니다.

> 설계 [`architecture.md`](../design/architecture.md) §4(mix 행)·§6.1(binidx 요구)·§6.4·§8 ②③, 결정 D2-0029(예산 단위 = 토큰)·D2-0052(Q·A 문자열은 평문화로만)·D2-0061 ④(CPT 에는 doc_role corpus 만)·D2-0125(원천 문서는 막지 않음)·D2-0177 ②(세로 한 줄의 여섯째·일곱째 최소 도구 가운데 하나). 공통 규약 [`docs/design/vertical-slice.md`](../design/vertical-slice.md)(「공통 §A…」).
>
> **왜 지금 있나**: cpt 의 입력 타입이 `binidx`(mix 산출)이고, 차단목록·보존 ID 를 학습 데이터에 적용하는 자리가 mix 입니다(설계 §8). 판 1 은 그 두 일만 합니다.
>
> **정본의 갈래**: `tools/mix/tool.toml`(구현됨 — 처음 초안은 §8), types.toml `binidx`(판 1 이 checks 를 채움). **상태(2026-10-23 계약 되돌림 3회차 뒤)**: 계약 판 1 — **구현됨**(`tools/mix/`, 이 문서 끝의 구현 절), 합성 fixture 시험 `tests/vslice/`, 실제 원천 표본 실행(파일럿) 전. 바뀐 결정은 `docs/design/vertical-slice.md` §A12.1·§A12.2.

> **판 2(2026-10-25, H6 앞 정리 회차 — D2-0230·D2-0231, 계약 문안만 — 구현은 다음 회차)**: ① 차단목록 파생 층의 **`title_answer` 줄을 받고**, 학습 기록의 `meta.qa.title` 로 같은 열쇠를 지어 대조함(§13.1 — 평행 법령 차단) ② **외삽 고정 몫**(§13.2). 판 올림 = 1 → **2**(§13.3). 겹치는 곳은 §13 이 이깁니다.

> **판 4(2026-11-10, D2-0416 — 사람 결정 D2-0413 ① 의 구현)**: 새 명령 **`count`** — 학습에 들어갈 정제 코퍼스의 **토큰 수를 반입한 모델의 토크나이저로 셈**(읽기만 — binidx 를 쓰지 않음). 거름은 `cpt` 와 같은 코드 길을 부르고 입력 샤드 단위로 일꾼 프로세스에 나눠 돎. 새 타입 `token_census`. 판 올림 3 → **4**(cpt 출력 규칙은 그대로라 `[compat] compatible_from = 3`). 정본은 §14.

> **판 5(2026-11-10, D2-0419 — 사람 결정)**: **문서 머리마다 BOS 접두를 넣는다** — 문서 = `접두 + encode(text, add_special_tokens=False) + [doc_sep_id]`. 접두 = 입력 tokenizer 로 **빈 문자열을 특수 토큰 포함으로 인코딩한 id 목록**(ckpt 「BOS 규칙」과 같은 규칙 — 모델 계열 분기 없음: gemma-4-12b `[2]`, qwen3-8b·qwen3.5 `[]` 라 Qwen 은 토큰이 바뀌지 않음). blend.json·census.json 에 `bos_prefix_ids` 를 적고, 검사 `binidx.bos_prefixed` 를 더하며, cpt 가 blend 접두 = 시작 체크포인트 `bos.prefix_ids` 를 precheck 에서 대조함. 판 올림 4 → **5**, `[compat]` 선언 없음. 정본은 §15.

## 1. 하는 일 — 판 1 과 뒤로

| 판 1(지금) | 뒤로(설계의 나머지) |
|---|---|
| 정제 문서(여럿)와 파생 학습 과제(여럿)를 받아 ① 문서: 제외 라벨·doc_role(기본 corpus 만)·시점 분리 보존 문서(`exclude_doc`)를 거름 ② 과제: 평문화(특수 토큰 없음) + blocklist 파생 층 대조 + 보존 단위 재검사 ③ 토큰화(공통 §A8)·EOS 종결 ④ Megatron 색인 데이터(bin/idx) + `blend.json` + 문서 목록 — **한 단계(phase) 하나, 무게 = 실제 토큰 몫** | 토큰 예산·phase 별 blend(학습률 감쇠 구간 config `cpt.anneal_share`), **CPT QA 를 원문 바로 뒤에 붙이기 — 다음 mix 판 안건**(사람 결정 D2-0210 ②·D2-0211·D2-0212: 학습 전 구간에서 도메인 원문·재서술(문서 또는 조각)이 나올 때마다 그 원문의 QA — 규칙 파생 유형(시작 세트 D2-0213) + 정답 감사를 통과한 생성 QA — 를 붙여 한 문서로 냄, 나올 때마다 그 원문 QA 풀의 다른 문항(`cpt.instruction_mix_distinct_per_occurrence`)·모자라면 같은 문항 ≤ `cpt.instruction_mix_max_repeats`, 양 = 붙는 글 1,000 토큰당 구간별 `cpt.instruction_mix_per_1k_source_tokens`(처음 80% 200·학습률 감쇠 구간 400, 잠정), 늘어난 QA 토큰은 CPT 예산 안에서 맞춤(replay·반복 조정), 일반 replay 에는 붙이지 않음; 어느 바퀴를 재서술로 낼지 문서마다 무작위(`synth.rephrase_epoch_assignment`·`rephrase_min_original_occurrences`); 배치 `cpt.instruction_mix_placement` 와 비교 갈래 `anneal_only`; 원문↔QA 대응 열쇠·문항 고르기 결정성·질문 노출 표지(`sft.mix.cpt_qa_overlap` 의 「같은 조문·사건」 정의가 바뀜)를 함께 정함 — 지금 판 1 은 과제를 따로 된 문서로 평문화), 재서술 입력(synth `synthetic_text_jsonl` — 원문 반복분 대체 `synth.rephrase_replace_repeat_share`, D2-0210 ④), **붙이기 전 재서술·QA 의 평가 보존 단위 재검사 — 「생성 산출 ∩ 평가 보존 단위 = 0」 게이트를 다음 판 안건으로 둠**(평가 보존 단위에서는 재서술·QA 를 만들지 않음 — D2-0210 ⑤·D2-0212 ⑤; 지금 이를 막는 곳은 derive 의 보존 단위 서로소 검사뿐; 값·설계는 그 판 계약에서 — 계획 점검 2차 C3), 갈래별 혼합(`experiments.arm_changes`), replay 채널·장르 상한, epoch 상한(config `cpt.epochs_max`), 관련성 등급 거름(admrul A 만 — config `screening.admrul.cpt_tiers`; 판 1 입력은 등급이 `U` 라 거름을 켤 수 없음 — types `labels.relevance_tier` 주석), 문서 길이 상한·긴 문서 비율, 2차 의미 오염 검사(K6), packing·`packed_parquet`, `mixed_*`(SFT·RL), `mix longctx`, 시점 분리 보존분의 1-hop 역링크 제거 |

> **대기 안건(SFT 일반 지시 몫을 짤 때 — 2026-10-29, 사람 결정 D2-0254, 새 물음 아님)**: ① oasst2 는 한국어+영어 대화만 남기되 **영어 보조로만** 셈(한국어 몫으로 세지 않음 — 남는 40,501 대화의 발화는 영어 130,016·한국어 30, `docs/tools/ingest.md` §16) ② smoltalk2 의 aya 하위는 언어 거름으로 전부 등록만 → 「허용 모델 생성 일반 지시」 몫 0(사람 물음 Q2-131 — 추천 그대로 비움).

> **대기 안건(안전 몫을 짤 때 — 2026-10-29, 사람 결정 D2-0257 ⑩, 새 물음 아님)**: Nemotron 안전 기록의 라벨 출처 표식(`prompt_label_by_model`·`response_label_by_model`·`response_label_augmented` — `docs/tools/ingest.md` §17.3 ⑩)으로 「다수 모델 판정분」의 비중을 고를 자리를 둠. 지금은 모두 사용(값 없음).

## 2. 입력과 출력

| 소비(역할: 타입) | 산출(역할: 타입) |
|---|---|
| `corpus`: clean_text_jsonl, **여럿**(S2), action `train`, carries · `derived`: training_jsonl, 여럿, 선택, action `train`, carries · `registry`: id_registry(제어) · `blocklist`: blocklist(제어) · `tokenizer`: tokenizer_line(제어) | `binidx`: binidx. manifest `tokenizer_line` = tokenizer 의 line. parents = 모든 입력(제어는 carries_rights = false) |

- 입력 corpus·derived 의 registry 가 이 실행의 registry 와 같고(precheck `inputs.registry_same`), blocklist 의 parents 에도 같은 registry(같은 보존 판).

## 3. 규칙(판 1)

1. **문서 거름**(corpus): `labels.exclude_reason ≠ null` → `dropped.excluded_upstream` · `metadata.doc_role`(없으면 corpus) ∉ `doc_roles_allowed` → `dropped.doc_role` · 문서 id 가 registry 의 `exclude_doc` 단위 → `dropped.exclude_doc`. **항목 단위(`exclude_item`)의 문서는 넣음**(D2-0125 keep_in_cpt).
2. **과제 평문화**(derived): `messages` 의 content 를 차례로 `\n` 으로 이은 글(역할 표지·특수 토큰 없음 — 설계 §6.4 `plain_render`, 렌더 판 `plain-1`). doc_role 은 corpus(판 1 과제는 corpus 문서에서만 나옴 — 다르면 `binidx.doc_role_allowed` 규칙대로 물려받음).
3. **차단목록 대조**(derived): 레코드 `meta.qa` 의 질문·정답으로 `norm-1`(pbench.md §4.3 사본) 열쇠 `question`·`question_answer`(**판 2: 제목이 있으면 `title_answer` 도 — §13.1**)를 만들어 blocklist 파생 층과 대조 — 적중하면 넣지 않고 `dropped.blocklist` 와 `mix.blocklist_dropped` 에 셈(조용히 넣지 않음). 다 넣은 뒤 산출물의 학습 레코드 전부를 다시 대조한 **남은** 적중 수 `mix.blocklist_residual` 은 0 이어야 함(types `binidx.exclusions_applied` — cpt 가 읽는 값은 이것). 레코드의 (source_doc_id, unit_key) 가 registry 단위면 `dropped.registered_unit`(derive 가 이미 막았어야 함 — 0 이 아니면 경고 measure, VL-03).
4. **토큰화**: 공통 §A8 — 문서마다 `bos_prefix_ids + encode(text, add_special_tokens=False) + [doc_sep_id]`(tokenizer audit 의 문서 구분 토큰 — 공통 §A8, D2-0189 ⑩. **판 5**: `bos_prefix_ids` = 문서 머리 BOS 접두 — 빈 문자열을 특수 토큰 포함으로 인코딩한 id 목록, 접두가 빈 토크나이저는 판 4 와 같음 — §15). dtype = int32(어휘가 65,535 를 넘음 — 블렌드에 적음).
5. **데이터셋**: 입력 하나 = 데이터셋 하나(이름 = 입력 산출물 이름, 예 `law-clean`·`law-train`), 순서 = 레시피 입력 순서(corpus 들 → derived 들), 데이터셋 안 문서 순서 = 문서 id 순. 무게 = 그 데이터셋 토큰 / 전체 토큰(판 1 은 자연 몫 — `blend_rule = natural`). 섞는 순서는 cpt 가 시드로 정함(cpt.md §3).
6. **파일**: types `binidx`(`data/<dataset>.bin|.idx` — MMIDIDX 판 1: 머리 `MMIDIDX\x00\x00` + `<Q` 판 1 + `<B` dtype 코드 + `<Q` 문서 수 + `<Q` 문서 색인 수, 그 뒤 int32 길이들·int64 바이트 포인터들·int64 문서 색인; golden 은 Megatron-Core `_IndexWriter` 의 바이트 꼴을 손으로 짠 작은 bin/idx(v1 에는 bin/idx 쓰기가 없음 — 구현 B 확인, D2-0189 ⑯)), `blend.json`, `docs.jsonl.zst`.

## 4. 파라미터(계약 판 1)

`pmodel_mix.params:MixParams`.

| 이름 | 꼴 | 필수·기본 | 출처 | 뜻 |
|---|---|---|---|---|
| `corpus` | `[{ref, content_id, path}]` ≥ 1 | 필수 | spine(S2) | |
| `derived` | `[{ref, content_id, path}]` | `[]` | spine(S2) | |
| `registry` · `blocklist` · `tokenizer` | `{ref, content_id, path}` | 필수 | spine | |
| `context_to_cpt` | bool | 필수 | config `qa.context_to_cpt` | false → `doc_roles_allowed = [corpus]`, true → `[corpus, qa_context]` |
| `tier_filter` | enum `none`·`by_source_config` | `none` | 도구 기본값 | 구현 값 `none`(§1 뒤로) |
| `blend_rule` | enum `natural`·`phase_budget` | `natural` | 도구 기본값 | 구현 값 `natural` |
| `doc_sample_share` · `doc_sample_seed` | float (0, 1] · 문자열 | `1.0` · `"mix-sample-1"` | 도구 기본값(레시피) | 문서 표집(§16) — `cpt` 만, 기본은 표집 없음 |
| `limit` | int ≥ 1 \| null | null | spine | 공통 §A3 |
| `log_level` · `num_workers` | | | — | cache_ignore |

## 5. precheck · postcheck

- precheck: 공통 §A5 + `inputs.registry_same` · `inputs.blocklist_norm`(blocklist `norm_version` 이 아는 판 — types `blocklist.norm_declared`) · `tokenizer.probes_match`(공통 §A8) · `rights.train_allowed`(corpus·derived 마다) · `params.implemented`.
- postcheck: types `binidx` checks ∪ requires(`binidx.layout`·`binidx.index_consistent`·`binidx.docs_listed`·`binidx.blend_json`·`binidx.tokenizer_line`·`binidx.eos_terminated`·`binidx.bos_prefixed`(판 5 — §15.3)·`manifest.files_sha256`·`binidx.doc_role_allowed`·`binidx.exclusions_applied`) + `mix.retokenize`(데이터셋마다 첫·끝·해시 순 표본 문서 32 개를 다시 토큰화해 bin 과 같음 — 판 5: 접두 포함) · `mix.ledger_closure` · `mix.no_absolute_paths` · 공통 셋.

## 6. measures 와 손실 장부

`mix.datasets{<이름>: {docs, tokens, chars, weight}}` · `mix.tokens_total` · `mix.tokens_per_char{<이름>: x}` · `mix.blocklist_dropped`(뺀 수) · `mix.blocklist_residual`(남은 적중 — 0) · `mix.exclusions{exclude_doc, registered_unit}` · `mix.ledger`(단위 둘 — 문서: `in = out + Σ dropped{excluded_upstream, doc_role, exclude_doc, blocklist, registered_unit}`, 토큰: `out` 만, 「계획·적격·실현」 토큰은 뒤로) · 공통 §A3 넷. **판 2**: `mix.blocklist_dropped_by_kind`·`mix.title_coverage` 가 더해짐(§13.1).

## 7. 오류

공통 §A5 + `edges_tokenizer_mismatch`(probe 불일치 — recovery 「mix 와 cpt·eval 의 tokenizers 판을 이미지 lock 과 맞춥니다(docs/design/vertical-slice.md §A8)」).

## 8. tool.toml 초안

```toml
[tool]
name = "mix"
version = "0.1.0"
contract_version = 1
determinism = "deterministic"
seeded = false
image = "pmodel/data-cpu"
entry = "pmodel_mix.cli:main"
precheck = "pmodel_mix.checks:precheck"
postcheck = "pmodel_mix.checks:postcheck"
params_model = "pmodel_mix.params:MixParams"
commands = ["cpt"]                     # 판 1 은 CPT 용 binidx 하나. sft·rl 용 mixed_* 는 뒤로(다른 명령)
dev_commands = ["postcheck", "toolspec"]
network = false
cache_ignore = ["log_level", "num_workers"]

[run]
protocol = 1

[source]
include = ["tools/mix/src"]

[engines.builtin]
image = "pmodel/data-cpu"

[[consumes]]
type = "clean_text_jsonl"
role = "corpus"
required = true
many = true
carries_rights = true
action = "train"

[[consumes]]
type = "training_jsonl"
role = "derived"
required = false
many = true
carries_rights = true
action = "train"

[[consumes]]
type = "id_registry"
role = "registry"
required = true
carries_rights = false

[[consumes]]
type = "blocklist"
role = "blocklist"
required = true
carries_rights = false

[[consumes]]
type = "tokenizer_line"
role = "tokenizer"
required = true
carries_rights = false

[[produces]]
type = "binidx"
role = "binidx"
provenance_class = "derived"
parents = [{ role = "corpus", from = "corpus", carries_rights = true }, { role = "derived", from = "derived", carries_rights = true, optional = true },
           { role = "registry", from = "registry", carries_rights = false }, { role = "blocklist", from = "blocklist", carries_rights = false },
           { role = "tokenizer", from = "tokenizer", carries_rights = false }]
postcheck = ["binidx.layout", "binidx.index_consistent", "binidx.docs_listed", "binidx.blend_json", "binidx.tokenizer_line",
             "binidx.eos_terminated", "manifest.files_sha256", "binidx.doc_role_allowed", "binidx.exclusions_applied",
             "mix.retokenize", "mix.ledger_closure", "mix.no_absolute_paths",
             "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[precheck]
items = ["params.outdated", "params.schema", "params.implemented", "inputs.manifest", "inputs.not_sample", "inputs.boundary_recheck",
         "inputs.registry_same", "inputs.blocklist_norm", "tokenizer.probes_match", "upstream.revoked", "rights.train_allowed",
         "output.dir_writable", "output.by_key"]

[measures]
names = ["mix.datasets", "mix.tokens_total", "mix.tokens_per_char", "mix.blocklist_dropped", "mix.blocklist_residual", "mix.exclusions", "mix.ledger",
         "mix.sample", "mix.extrapolated_full", "mix.wall_seconds", "mix.peak_rss_mb"]

[errors]   # 공통 §A5 + edges_tokenizer_mismatch

[smoke]
max_seconds = 30
network = false
```

- parents 의 `from` 이 many 역할이면 그 역할의 산출물 **모두**가 같은 role 이름으로 manifest parents 에 적힘(manifest parents 는 도구가 씀 — spine 은 S2 의 run_key·검사만; 같은 role 이름이 여럿인 parents 를 spine 의 계보 검사가 받는지는 S2 시험에 함께).
- 의존: pydantic·zstandard·`tokenizers==0.23.2`(workspace 에 들어가는 유일한 새 의존 — uv 캐시에 abi3 휠 있음 ㉠).

## 9. 수용 시험(MX)

| # | 시험 | 음성 대조 |
|---|---|---|
| MX-01 | exclude_doc 문서·제외 라벨 문서·qa_context 문서가 빠지고, exclude_item 단위가 있는 법령 본문은 들어감 | exclude_doc 문서를 넣은 binidx(손으로) → `binidx.exclusions_applied` 실패 |
| MX-02 | 평가 문항과 같은 질문+정답의 학습 레코드 → 빠지고 `blocklist_dropped` = 1·`blocklist_residual` = 0 | blocklist 를 비운 사본 → 그 레코드가 들어가 VL-04 가 잡음 |
| MX-03 | 모든 문서 EOS 종결, idx 머리·포인터·길이 합 = blend tokens, 다시 토큰화한 표본이 bin 과 같음 | bin 한 바이트를 바꾼 산출물 → `binidx.index_consistent` 또는 `mix.retokenize` 실패 |
| MX-04 | train = deny 인 corpus → `rights_action_denied`(VL-06) | — |
| MX-05 | 같은 입력 두 번 → content_id 같음, num_workers 무관 | — |
| MX-06 | tokenizers 판을 바꾼 환경(시험용 probe 사본 변조) → `edges_tokenizer_mismatch` | — |
| MX-07 | **제목 열쇠 차단(판 2)**: 질문 문구는 평가 문항과 다르지만 `meta.qa.title`+정답이 평가 문항의 `title_answer` 열쇠와 같은 학습 기록이 빠지고(`dropped.blocklist` +1), `mix.blocklist_dropped_by_kind.title_answer` = 그 수, 산출물을 다시 대조한 `mix.blocklist_residual` = 0 | 판 1 처럼 `title` 을 무시하는 구현(시험 분기) → 그 레코드가 남아 `blocklist_residual` ≥ 1 과 `binidx.exclusions_applied` 실패로 잡힘 |
| MX-08 | **열쇠 같음**: mix 의 `norm-1` 사본이 만든 `title_answer` 열쇠가 pbench `key_title_answer` 와 골든 묶음(NFC 두 꼴·대소문자·공백 종류·구두점)에서 같음 — 앞서 둘(`question`·`question_answer`)의 대조(단위 시험)와 같은 자리 | 정규화 한 단계(공백 제거 등)를 뺀 사본 → 골든이 갈라져 잡힘 |
| MX-09 | **경계 kind**: 차단목록의 파생 층에 `title_answer` 줄이 있어도 입력 경계 검사(`entry.required_fields`)가 받고, types 닫힌 목록 밖 kind(예 `answer_only`) 줄은 거부 | 닫힌 목록 검사를 푼 구현 → 모르는 kind 줄이 통과해 잡힘 |
| MX-10 | **닫힌 목록 사본**: mix `typechecks.py` 의 kind 목록이 types.toml `blocklist.enums.derived_kind` 와 같은 값·같은 순서(pbench·derive 공유 사본은 PB-23) | 사본에서 `title_answer` 를 빼면(판 1 목록) 시험 실패 — 판 1 사본이 남은 구현을 잡음 |
| MX-11 | **조용한 0 방지**: 차단목록에 `title_answer` 줄이 1 줄 이상인데 학습 과제 입력의 measures 에 `derive.titles` 가 없음(derive 판 1 산출물) → precheck `inputs.title_coverage` 가 `input_invalid` 로 거부(실행 시작 전) — recovery 는 「학습 과제 산출물을 지금 derive 판으로 다시 만듭니다」 | 이 검사를 뺀 구현 → 판 1 학습 과제 + 판 2 차단목록이 조용히 통과해 `mix.title_coverage.with_title` = 0 인 채로 끝남(시험이 그 0 을 단언) |
| MX-12 | **제목 없는 기록**: `meta.qa.title` 이 없는 기록(극성 과제)은 `title_answer` 열쇠를 만들지 않고 오류도 없음, 앞서 둘의 대조(MX-02)는 그대로 | `title` 없음을 빈 글로 간주해 열쇠를 지으면 모든 극성 기록이 한 열쇠로 모여 잘못 걸림 → 시험이 잡음 |
| MX-13 | **고정 몫 외삽(§13.2)**: `mix.extrapolated_full` 에 `fixed_seconds`(= 통제 입력·토크나이저 적재 + 사후 검사 `mix.retokenize` 시간)·`fixed_rss_mb`(적재 직후), `wall_seconds = fixed + (표본 − fixed) × ratio`, 표본 시간보다 작지 않음 | 고정 몫을 비율에 곱하는 대역(표본 시간 × ratio) → 적재에 지연을 둔 시험(토크나이저 적재 대역)에서 기대보다 크게 나와 잡힘 |
| MX-14 | **비율 단위 이어받기**: 입력이 표본이면 `basis.by` = 상류 `by`, `basis.ratio` = 상류 최대 비율, `inherited = true`; 입력이 표본이 아니면 `by = "문서"` | `by` 를 늘 `"문서"` 로 쓰는 판 1 구현 → 상류가 다른 단위일 때 잡힘 |

## 10. 선행 연구 비교

가장 가까운 것: Megatron-Core 의 색인 데이터·블렌드 꼴(그대로 씀), Dolma 의 문서 단위 혼합. 판 1 은 혼합 비율을 정하지 않으므로(자연 몫) 혼합 연구(DoReMi·RegMix 류, 정본 `docs/research/2026-10-22_related-work-by-stage.md` §5)와 비교할 주장이 없음 — 주장 범위: 「차단목록·보존 ID 가 학습 데이터 조립에서 기계적으로 집행됨」까지.

## 11. 구현 지시(tool-builder)

- 자리 `tools/mix/`, 이미지 data-cpu. 명령 `cpt`. v1 선독 `dsm/pipeline/stages/s06_assemble/`(bin/idx 쓰기 — 가져옴; 비율 휴리스틱 — 버림).
- `norm-1` 은 pbench 사본과 같은 문안(PB-10), 토큰화는 공통 §A8.

## 12. 구현 절(판 1, 2026-10-23 — 구현 B) — 계약 문안은 위 그대로, 이 절은 구현이 정한 것과 v1 대조

- **v1 대조**: `dsm/pipeline/stages/s06_assemble/run.py` 에는 bin/idx 쓰기가 **없음**(`_unit_tokenize` 가 패킹 시퀀스를 arrow 로 씀 — `_write_arrow`). 그래서 MMIDIDX 꼴의 golden 은 v1 이 아니라 Megatron-Core `_IndexWriter` 꼴 문안(머리·판·dtype 코드 4·시퀀스 수·문서 색인 수·int32 길이·int64 포인터·int64 문서 색인 0…n)으로 둠(`tools/mix/tests/test_mix_cpt.py::test_golden_mmidx_layout`). 가져온 것: 「어휘를 확장하지 않음」·문서 끝 EOS. 버린 것: 비율 휴리스틱·패킹(판 1 은 cpt 가 seq_len 조각으로 자름).
- **설계 범위 안의 결정**: ① blend.json 키 = types 의 닫힌 꼴 그대로(`phase = "anneal"`, `seq_len_hint = null` — 판 1 은 seq_len 을 cpt 가 정함), `datasets[].doc_role` 은 문자열(한 가지면 그 값, 섞이면 `mixed`) ② 과제 거름 순서 = 원천 문서 doc_role → 보존 단위 → 차단목록 ③ 과제의 doc_role 은 lineage parent(정제 문서)의 doc_role 을 물려받음 ④ `mix.tokens_per_char` = (토큰 − EOS 수) / 글자 수 ⑤ 표본(`limit`) = 입력이 표본이 아니면 입력마다 `sha256("sample:"+문서 id)` 앞 N ⑥ 재개 조각 = 데이터셋마다 문서 10,000(산출물 바이트와 무관) ⑦ tokenizer probe 가 다르면 line 재계산 실패도 같은 원인이라 `edges_tokenizer_mismatch` 하나로 보고(MX-06).
- **사본**: `norm.py`(pbench `norm.py` 와 결과 대조 — 단위 시험), `tokline.py`(ckpt `tokline.py` 바이트 사본, 2회차 판 sha256 69e565ec2dd6…), `textcheck.py`(prep `textrules.py` 의 울타리·괘선 블록·표지·방언 발췌 — `pii.masking_applied` 는 꼴만, D2-0189 ⑦).
- **2회차(2026-10-23)**: 문서 끝 토큰 = audit `doc_sep_id`(blend.json `doc_sep_id`, ⑩), 시험 손잡이 `PMODEL_MIX_BREAK=crash_after_chunks:<n>` + measure `mix.test_knobs`, `input_is_sample` 문구 `--limit`.

## 13. 판 2 — `title_answer` 차단과 외삽 고정 몫(2026-10-25, D2-0230·D2-0231)

### 13.1 `title_answer` — 평행 법령 차단의 소비자 쪽

**배경**: pbench 판 2 는 차단목록 파생 층에 세 번째 열쇠 `title_answer`(= `sha256("title_answer" + "␞" + norm(제목) + "␞" + norm(정답))` — 정규화 `norm-1`)를 이미 지음(pbench.md §4.3.1). 판 1 mix 는 `kind ∉ {question, question_answer}` 줄을 경계 검사에서 거부합니다(㉠ `typechecks.py` 594~598행). 이 절은 그 거부를 풀고 열쇠를 실제로 대조하는 문안입니다.

1. **경계 검사의 받는 kind**: 차단목록 파생 층의 `kind` 는 types.toml `blocklist.enums.derived_kind`(`question`·`question_answer`·`title_answer`) 안이어야 함. mix `typechecks.py` 의 목록은 이 표의 **사본**이고 MX-10 이 같음을 확인. 목록 밖이면 지금처럼 `entry.required_fields`(kind·key 꼴)로 거부(조용히 건너뛰지 않음).
2. **열쇠 만들기**: `norm.keys(question, answer, title=None)` 가 `title` 이 (공백 제거 뒤) 비지 않은 문자열이면 `title_answer` 열쇠를 **더** 돌려줌 — 키가 없거나 비었으면 열쇠 둘만(MX-12). 규칙은 pbench `norm.py` 의 `key_title_answer` 와 같은 사본(MX-08).
3. **차단 대조**: `rules.block_hit` 가 세 열쇠 가운데 하나라도 차단목록에 있으면 적중. 재료는 학습 기록의 `meta.qa.{question, answer, title}`(`title` 은 derive.md §14.1).
4. **셈**: 한 기록은 **가장 먼저 걸린 열쇠 하나**로만 셈 — 순서 `question_answer` → `question` → `title_answer`. 그래서 `mix.blocklist_dropped_by_kind{question_answer, question, title_answer}` 의 합 = `mix.blocklist_dropped`, 그리고 `title_answer` 칸은 「**앞 두 열쇠로는 안 걸리고 제목 열쇠로만 걸려 새로 빠진 수**」입니다. **제외 수 ÷ 제목 필수 법령 학습 기록 수가 10%를 넘으면 알림**을 냅니다(D2-0232 ①, 구현 2026-11-03). 분모는 `mix.title_coverage`의 `with_title` 합입니다. 현행 파생 계약에서 법령 조문 번호 과제만 제목이 필수이고 판례 극성 과제는 제목이 없으므로, 판례 기록이 분모를 희석하지 않습니다. 새 과제에 제목을 더할 때는 이 기반도 확장합니다. 원문 문서 수는 포함하지 않습니다. `mix.title_answer_alert_share`가 설정 자리, 도구 매개변수는 `title_answer_alert_share`(기본 0.1, cache_ignore)입니다. 경계와 같은 10%는 알리지 않으며 0건 입력은 건너뜁니다. 새 실행과 캐시 재사용 모두 stderr에 안내하고 실행은 계속합니다. 첫 전체 규모 값은 2.1%였습니다. 손실 장부의 `dropped.blocklist`는 그대로입니다.
5. **남은 적중**: `mix.blocklist_residual`(산출물의 학습 기록 전부를 같은 세 열쇠로 다시 대조한 수)은 0 이어야 함 — 판 1 과 같은 규칙, 열쇠만 셋(types `binidx.exclusions_applied`).
6. **조용한 0 방지**(precheck `inputs.title_coverage`): 차단목록 파생 층에 `title_answer` 줄이 1 줄 이상이면 **학습 과제 입력마다** 그 산출물의 measures 에 `derive.titles` 가 있어야 함(derive 판 2 가 싣는 measure — derive.md §14.1). 없으면 `input_invalid`(derive 판 1 이 만든 학습 과제는 제목이 없어 이 열쇠가 영원히 안 걸림 — 거부가 조용한 누출보다 낫습니다). 줄이 0 이면 이 검사는 하지 않음(제목 열쇠가 없는 차단목록은 판 1 과 같음). 읽는 값은 입력 manifest·measures 뿐이라 비용 없음.
7. **`mix.title_coverage{<학습 과제 데이터셋 이름>: {records, with_title}}`**: 데이터셋마다 들어온 기록 수와 그중 `meta.qa.title` 이 있는 수(차단으로 빠지기 전 입력 기준). 판정은 하지 않고 사람이 본다 — 단 6 의 검사를 통과했는데 `with_title` 이 0 인 데이터셋이 있으면(극성만 든 입력이면 정상) 보고서가 그대로 보여 줌.
8. **바뀌지 않는 것**: 문서 거름(§3-1)·평문화·토큰화·파일 꼴·`norm_version = norm-1`·`blocklist.norm_declared`(같은 정규화 판이라 새 판 이름 없음).

### 13.2 외삽 — 고정 몫(V2-03)

공통 §A3 판 2(고정 몫 셈·`by`·재기록 금지)를 따릅니다. 이 도구가 **고정**으로 세는 곳(판 1 은 이 곳도 비율을 곱해 3.2 시간으로 부풀었음 — 표본 시간의 큰 몫이 토크나이저·통제 입력 적재였음, ㉠ 같은 파일의 두 점으로 맞춘 직선의 절편 ≈ 4 초):

- **구간 ①(실행 앞 고정)**: t0(= `main()` 첫 줄 — `mix.wall_seconds` 의 t0) → **첫 입력 문서를 읽기 직전**까지 = precheck(통제 입력 manifest·registry·blocklist 읽기·`tokenizer.probes_match` 탐침)·registry·blocklist 적재·`Tokenizer.from_file`. 통제 입력은 표본 비율과 무관한 전체 크기라 비율을 곱하지 않음.
- **구간 ②(사후 검사 고정)**: postcheck 의 `mix.retokenize`(데이터셋마다 문서 32 개를 다시 토큰화 — 문서 수가 아니라 데이터셋 수에 비례). 나머지 사후 검사(인덱스 일관·EOS·교차 대조)는 문서 수에 비례하므로 **고정이 아님**.
- `fixed_seconds` = ① + ②. 입력 문서 읽기·거름·평문화·차단 대조·토큰화·쓰기는 모두 비율을 곱하는 쪽.
- `fixed_rss_mb` = 구간 ① 끝(토크나이저 적재 직후)의 프로세스 메모리. 입력 기록·계보·토큰 배열을 보관하므로 `memory_rule = holds_units`를 사용합니다(2026-11-03). 예상 메모리 = `max(표본 peak, fixed_rss_mb + (표본 peak − fixed_rss_mb) × ratio)`. 과거 실측은 문서 1,766 → 20,804 → 86,726개에 777 → 3,759 → 6,090MB였습니다(`work/research/2026-10-23_vslice_pilot/scale_fit.json`). 환산은 근사이며 다음 전체 실행의 실측으로 다시 확인합니다.
- **`by`**: 입력이 표본이면 상류 `by`(최대 비율을 낸 입력의 것)·`inherited = true`, 아니면 `"문서"`(`sample.units_taken` 이 센 단위).
- 표본 시간 = `mix.wall_seconds`(사후 검사까지 포함 — 판 1 과 같은 자리라 기준 변화 없음).
- 구현: 도구 자체 `extrap.py` 의 `extrapolate` 에 `fixed_seconds`·`fixed_rss_mb`·`upstream_by` 인자, `upstream_ratio` 옆에 `upstream_basis`(비율과 `by` 를 함께 돌려줌). 값은 `cli.run_cpt` 가 구간 ① 끝(`Tokenizer.from_file` 직후)에 한 번 재고, 구간 ② 는 `checks.postcheck` 가 `mix.retokenize` 둘레의 시간을 돌려주는 자리(타이밍 값을 넘기는 인자 하나 — 산출물에 쓰지 않음).

### 13.3 판 올림과 tool.toml 갱신안

- `contract_version` **1 → 2**. 이유: 같은 입력이라도 차단목록에 `title_answer` 줄이 있으면 **빠지는 기록이 달라져 산출물 바이트가 바뀌고**, precheck 가 새 검사·새 거부를 가짐(입력 경계가 달라짐). 외삽 고정 몫만이라면 measures 만 바뀌어 올리지 않아도 됨.
- `[precheck].items` 에 `inputs.title_coverage` 추가(`inputs.blocklist_norm` 뒤). `[measures].names` 에 `mix.blocklist_dropped_by_kind`·`mix.title_coverage` 추가(`mix.blocklist_residual` 뒤).
- tool.toml `contract_version` 과 코드 상수 `CONTRACT_VERSION` 은 같은 커밋에서 올림. `[errors]` 는 새 이름이 없음(`input_invalid` 재사용).
- 고치지 않는 것: content_id 규칙, `resolved_config` 본문 규칙, 저장 규칙 판 7, `derivation_key` 성분, `run_key` 성분(이 도구 `body_and_key` 의 성분은 그대로 — `title_answer` 열쇠는 입력 안에 있으므로 새 성분이 없음), `_vendor` 사본.

### 13.4 구현 지시(다음 회차 tool-builder — 코드는 이 회차에 쓰지 않음)

| 자리 | 바꿀 곳 |
|---|---|
| `tools/mix/src/pmodel_mix/typechecks.py` | 파생 층 kind 검사(594~598행 근처 `("question", "question_answer")`)를 모듈 상수 `DERIVED_KINDS`(세 값 — types 닫힌 목록 사본)로. |
| `tools/mix/src/pmodel_mix/norm.py` | `keys(question, answer, title=None)` 에 `title_answer` 추가(`key_title_answer` — pbench 사본과 같은 규칙). |
| `tools/mix/src/pmodel_mix/rules.py` | `block_hit` 이 `meta.qa.title` 을 읽어 세 열쇠 대조, 적중 종류를 돌려주는 짝 함수(셈 순서 §13.1-4). `derived_drop` 은 적중 종류를 호출자에게 전달. |
| `tools/mix/src/pmodel_mix/checks.py` | precheck `inputs.title_coverage`(입력 measures 의 `derive.titles` 확인), postcheck `mix.retokenize` 의 시간 돌려주기. |
| `tools/mix/src/pmodel_mix/cli.py` | `run_cpt`: 구간 ① 끝 시각·메모리 측정, `blocklist_dropped_by_kind`·`title_coverage` measures, `extrap.extrapolate` 호출에 고정 몫. |
| `tools/mix/src/pmodel_mix/extrap.py` | `upstream_basis`·`extrapolate(fixed_seconds, fixed_rss_mb, upstream_by)`(공통 §A3 판 2 의 셈). |
| `tools/mix/src/pmodel_mix/meaning.py`·`__init__.py`·`tools/mix/tool.toml` | 새 measure 뜻 문구, `CONTRACT_VERSION = 2`, 위 §13.3. |
| 시험 | `tools/mix/tests/` 에 MX-07~MX-14 와 음성 대조. 합성 fixture 의 차단목록은 pbench `holdout` 이 만든 것(또는 같은 규칙으로 손으로 짠 골든 — `title_answer` 줄 포함)을 씀. |

**순서 제약**: **mix 판 2 가 derive 판 2 보다 먼저이거나 같은 커밋**이어야 합니다(pbench.md §4.3.1 순서 제약 ②). mix 판 2 는 `title_answer` 줄이 없는 차단목록·제목 없는 학습 기록도 판 1 처럼 처리하므로(§13.1-6 은 줄이 0 이면 검사 안 함) 단독으로 먼저 들어가도 안전합니다.

## 14. 판 4 — `count` 명령(토큰 셈, 2026-11-10, D2-0416)

**배경**: 사람 결정 D2-0413 ① — 단계 2(P2 prep)의 완료 조건 「채널별 토큰」은 모델 토크나이저가 정해져야 셀 수 있어 단계 3 으로 옮김(P2 는 글자만: 정제 본문 311.1억 자). 단계 3 에서 세 모델(qwen3-8b-base·qwen3.5-9b-base·gemma-4-12b)의 토크나이저가 반입되어(D2-0411) 이제 셀 수 있음. `count` 는 **`mix cpt` 가 학습에 넣을 문서와 같은 문서**를 같은 거름으로 골라 모델 토크나이저로 센 수를 입력·원천별로 적은 작은 산출물(census)을 냄. 학습 데이터(bin/idx)는 쓰지 않음.

### 14.1 입력과 출력

| 소비(역할: 타입) | 산출(역할: 타입) |
|---|---|
| `corpus`: clean_text_jsonl, **여럿**(action `train`, carries) · `marks`: clean_marks(제어, 선택 — prep 계약 판 2 이상의 clean 이면 필수, 판 3 과 같은 규칙) · `registry`: id_registry(제어) · `tokenizer`: tokenizer_line(제어 — ckpt import 의 `model-tokenizer`) | `census`: **token_census**. manifest `tokenizer_line` = tokenizer 의 line. parents = corpus 들·registry·tokenizer·(marks), 제어 입력은 carries_rights = false |

- **받지 않는 것**: `derived`(학습 과제)·`blocklist` — 주면 `param_invalid`(precheck `params.schema`). 이유 ① 단계 2 완료 조건의 대상은 원천(채널)별 **원문 코퍼스** 토큰이고 ② 과제의 거름(차단목록·보존 단위 재검사)은 cpt 입력 쪽 일이라 이 명령에 넣으면 정의가 둘로 갈라짐. **QA 는 셈하지 않음**(raw QA·`qa_jsonl` 은 cpt 도 소비하지 않음 — 판 1 표). 학습 과제 토큰은 mix cpt 의 `mix.datasets` 가 낸다.
- 토크나이저의 모델 이름·계열은 이 도구가 모름 — 입력 산출물(tokenizer_line)의 `line` 으로만 식별(census 에 값으로 박힘).

### 14.2 거름 — `cpt` 와 같은 코드 길(다르게 다시 짓지 않음)

문서 흐름(순서 그대로, 코드 = `checks.corpus_uses_view`·`prepview.documents`·`rules.corpus_reason`·`rules.take_sample` — cpt 의 `checks.dataset_items` 와 같은 함수를 부름):

1. **읽기**: marks 가 있거나 `exclude_surrogate` 이면 표시 뷰 `prepview.documents(train=True)`(중복 비대표·예약 문서 중복·평가 항목 겹침·hygiene_fail·mask_tag·`reserved_doc` 속성 → 문서 제외, 속성 구간(`table_*`·`figure_excluded`·`overlap_page`·`spacing_fail_page`·H22 `table_cpt_excluded`)·평가 지문 구간은 **글만 줄임**), 아니면 원본 문서 그대로.
2. **사유**(`rules.corpus_reason` — 원본 문서의 사유가 뷰의 사유보다 먼저): `excluded_upstream`(제외 라벨 `labels.exclude_reason` · config `mix.excluded_sources`(H22) · 뷰가 더한 제외) → `doc_role`(`doc_roles_allowed` 밖 — `qa_context` 는 `context_to_cpt` 가 켤 때만) → `exclude_doc`(registry 시점 분리 보존 문서). **`exclude_item` 단위가 있는 문서는 넣음**(D2-0125). 닫힌 목록 3 개 = cpt `mix.ledger.dropped` 의 앞 셋(`rules.CORPUS_DROP_REASONS`).
3. **표본**(`limit` 이 있고 입력이 표본이 아닐 때): 입력마다 `sha256("sample:"+문서 id)` 순위 앞 N(cpt 와 같은 `take_sample`). 입력이 이미 표본이면 전부.
4. **토큰화**: 거르고 남은 글(뷰를 거친 글)마다 `encode(text, add_special_tokens=False)` 의 길이 + **BOS 접두 길이(판 5, §15)** + 문서 구분 토큰 `doc_sep_id` 1 개. truncation·padding 은 끔(파일에 켜져 있었으면 census `tokenizer.disabled_in_file` 에 적음). 즉 `tokens_kept` 는 cpt 가 같은 입력으로 낼 binidx 의 `mix.tokens_total` 과 **같은 정의·같은 값**(시험 `test_census_equals_cpt_tokens`).

### 14.3 census 의 꼴

`census.json`(types `token_census`): `{format: "token-census-1", tokenizer{line, doc_sep_id, bos_prefix_ids(판 5), vocab_size, disabled_in_file}, rules{doc_roles_allowed, excluded_sources, exclude_surrogate, marks, registry{content_id, exclude_doc_units}, eos_per_doc, encode, sample}, inputs[{name, content_id, shards, sampled}], totals, by_input{<입력 이름>{…, by_source}}, by_source{<원천>}, events}`.

- **한 칸**(totals·입력·원천) = `{docs_in, docs_kept, chars_in, chars_kept, tokens_text, tokens_kept, chars_per_token, dropped_by_reason{excluded_upstream, doc_role, exclude_doc}, excluded_upstream_causes{…}}`. `docs_in = docs_kept + Σ dropped_by_reason`(표본이면 `docs_in` 은 표본 뒤 문서 수), `tokens_kept = tokens_text + docs_kept × (접두 길이 + 1)`(문서마다 BOS 접두 + EOS 하나 — 판 4 까지는 접두 없이 `docs_kept`; 칸이 없는 판 4 census 는 빈 접두로 읽음), `chars_in` = **원본 정제 글자 수**(거름·뷰 이전 — 단계 2 의 글자 수와 맞대 보는 독립 자), `chars_kept` = 뷰를 거쳐 남은 글 글자 수, `chars_per_token = chars_kept / tokens_text`(**토큰이 0 이면 null — 0 이 아님**).
- **입력 이름**(`by_input` 키) = 입력 산출물 이름(예 `law-clean`), **원천**(`by_source` 키) = 문서의 `source` 칸(한 입력에 원천이 여럿일 수 있음). 입력·원천별 합이 모두 totals 와 닫힘(`census.sums_closed`).
- **`excluded_upstream_causes`**: `excluded_source` · `label:<labels.exclude_reason 값>` · `view:<뷰 원인>`. 뷰 원인은 한 문서에 여럿이 겹칠 때 `prepview.documents` 가 처음 정한 사유 하나로 셈: `reserved_duplicate` → `duplicate` → `eval_overlap` → `hygiene_fail` → `mask_tag` → `reserved_doc` → `surrogate_comparison` → `empty_view`(`census.VIEW_CAUSES` — prepview 는 derive 와 바이트 동일 사본이라 이 표를 시험이 지킴: `test_view_cause_order_matches_prepview`). 원인 합 = `dropped_by_reason.excluded_upstream`.
- **`events`**: 표시 뷰가 센 사건 수(`prepview.diagnostics` 와 같은 뜻 — 고른 문서 전체, 구간만 줄인 `attribute:*`·`eval_passage`·`observed:*` 포함). 한 문서가 사건을 여럿 가질 수 있어 사유 합과 다름.
- `shards.jsonl.zst`: 입력 순서 → 샤드 이름 순 한 줄씩(입력·샤드·셈 정수·`dropped`·`causes`·`by_source`·`events`, 표본이면 `selected`) — census 합의 근거이자 재셈의 단위.

### 14.4 규모·병렬 — 입력 샤드 하나가 작업 하나

전체 규모는 문서 9.3M·글자 311억(단계 2 완료 보고)이라 cpt 처럼 입력 하나를 메모리에 올릴 수 없음(`checks.dataset_items`·`text_family_problems` 는 입력을 통째로 읽음).

- **일꾼**: 부모가 입력의 샤드(`documents/shard_*.jsonl.zst`)마다 작업을 만들어 일꾼 프로세스(fork — 토크나이저·registry·marks 를 물려받음)에 나눔. 일꾼은 샤드 하나를 읽고(표시 뷰는 그 샤드만 심볼릭 링크한 임시 디렉터리로 `prepview.documents` 를 부름) 거르고 토큰을 셈(`encode_batch_fast` — 배치 100만 자·2,048 문서 상한). 일꾼 수 = `num_workers`(0 = 자동 = min(물리 코어 56, 사용 가능 CPU, 작업 수)), 결과·산출물 바이트·실행 열쇠는 일꾼 수와 무관(`cache_ignore`; 합이 정수라 순서 무관 — 시험 `test_workers_do_not_change_the_bytes`). 부모가 죽으면 일꾼도 죽음(PR_SET_PDEATHSIG — 고아 없음).
- **샤드 대역과 입력 단위 두 검사**: `prepview.documents` 는 입력 끝에서 「표시가 가리킨 문서가 입력에 다 있나」·「기록 단위 표시가 정제 문서 입력에 없나」를 보는데 샤드 하나만 읽는 일꾼에서는 틀리므로, 일꾼은 `get` 만 진짜 marks 에 위임하는 대역(`_ShardMarks`)을 넘겨 그 둘을 끄고 **부모가 입력 전체로 같은 두 검사를 함**(`_global_marks_checks`). 시험 `test_marks_entry_for_missing_doc_fails_globally`·`test_marks_record_entry_on_clean_input_fails`, 음성 대조 `test_mutant_without_global_marks_check_passes_silently`.
- **입력 경계 재검사는 가볍게**: cpt precheck 의 `text_family_problems`(샤드를 통째로 메모리에 올려 문서마다 nfc·방언·속성 구간까지 봄)는 하지 않음 — 그 전수는 생산자(prep)의 postcheck 가 이미 함. count 는 manifest·타입·content_id·표본 여부·샤드 번호 빈칸·registry·tokenizer·marks 덮음·같은 보존 판·철회·권리를 시작 전에 보고(precheck), 문서 필수 칸(id·text·source·metadata)·샤드 안 id 순서는 일꾼이 읽으며, 샤드 경계를 넘는 id 순서는 부모가 봄(`input_invalid`).
- **샤드 단위 디스크 기록·재개**: 작업이 끝날 때마다 `<output>/_partial/<키>/count/<입력>.s<샤드>.receipt.json` 에 그 샤드 줄을 씀. 일부러 죽였다 다시 돌리면 끝난 샤드는 건너뜀(`PMODEL_MIX_BREAK=crash_after_chunks:<n>` — n 개 샤드를 쓴 뒤 끝 코드 75, 시험 `test_crash_then_resume`).
- **메모리**: 일꾼마다 샤드 하나의 문서와 토큰 객체(배치 100만 자 상한) + 물려받은 읽기 전용 객체. `mix.peak_rss_mb` 는 본 프로세스 + 일꾼의 **PSS 합 최댓값**(1 초 표집 — 일꾼형 단계의 메모리는 프로세스 나무 합으로 잼). 전체 규모의 시간·메모리는 **아직 안 잼** — 첫 표본 실행의 `mix.extrapolated_full`(고정 몫 + 비율 × 표본 시간, 메모리는 일꾼 수에 비례 `per_worker`)과 그 뒤 전체 실행의 실측으로 확인.

### 14.5 표본 실행(`--limit N`)

두 단계: ① 일꾼이 샤드마다 문서 id·표본 순위 앞 N 개를 돌려주면 부모가 입력별 전체 앞 N 을 고름(cpt 의 `take_sample` 과 같은 순위) ② 고른 문서가 든 샤드만 셈. `mix.sample{limit, units_in, units_taken}`, 표본 선택 id 는 샤드 줄의 `selected` 에 남아 사후 재셈이 같은 문서로 다시 셈. 외삽은 공통 §A3 판 2(`extrap.py` 그대로) — 메모리만 `memory_rule = per_worker`(표본이 쓴 일꾼 수 → 전체 실행이 쓸 일꾼 수 비례). `limit` 이 없는 실행은 표본 산출물을 입력으로 받지 않음(`inputs.not_sample`).

### 14.6 measures

공유(이름·뜻은 cpt 와 같음): `mix.tokens_total`(= census `totals.tokens_kept`) · `mix.sample` · `mix.extrapolated_full` · `mix.wall_seconds` · `mix.peak_rss_mb`(count 는 프로세스 나무 PSS 합) · `mix.test_knobs`. count 만: `mix.tokens_by_source{<원천>: 토큰}` · `mix.chars_per_token{total, by_source}`(토큰 0 이면 null) · `mix.count_ledger`(totals 칸 + `by_input`) · `mix.count_workers{workers, tasks}`(산출물 정체성 밖). measure 이름 목록의 정본은 tool.toml, 명령별 부분집합은 `checks.CPT_MEASURES`·`checks.COUNT_MEASURES`(시험 `test_measure_names_declared_in_tool_toml`).

### 14.7 precheck · postcheck

- precheck: 공통 §A5 + `inputs.registry_same`(corpus 의 parent registry = 이 실행의 registry) · `tokenizer.probes_match` · `rights.train_allowed`(corpus 마다) · `params.implemented` · `params.schema`(derived·blocklist 거부) · 가벼운 `inputs.boundary_recheck`(위 §14.4). `inputs.blocklist_norm`·`inputs.title_coverage` 는 cpt 전용.
- postcheck: types `token_census` checks ∪ requires(`census.layout`·`census.shape`·`census.sums_closed`·`census.tokenizer_line`·`manifest.files_sha256`) + `mix.count_recount` + `mix.count_no_absolute_paths` + 공통 셋. `census.sums_closed` 는 샤드 줄 → 입력 → 합계 → 원천이 정수로 닫히고 칸마다 보존식·EOS 식이 맞고 measure 가 census 와 같음을 봄. **`mix.count_recount`(독립 재셈)**: ① 입력마다 고른 샤드(첫 샤드·해시 순 하나)를 일꾼이 쓴 `encode_batch_fast` 가 아닌 `encode_batch`(느린 경로)로 다시 세어 샤드 줄과 같음 ② 압축 크기 32 MiB 이하 입력은 통째로 cpt 의 입력 단위 길(`checks.dataset_items`)과 `encode_batch` 로 다시 세어 입력 칸(문서·글자·토큰·사유)과 같음 — 샤드 대역·일꾼·배치·집계와 무관한 길. 큰 입력은 ① 만이라 전체 규모의 보증은 합의 닫힘 + 샤드 재셈 + 부모의 입력 전체 검사.
- 완성본 단독 재검사 `python -m pmodel_mix postcheck <디렉터리>` 와 `checks.postcheck` 는 manifest 의 type 이 `token_census` 이면 위 검사로 갈라짐.

### 14.8 파라미터(판 4)

`MixParams` 그대로(§4)에서 **count 가 쓰는 것**: `corpus`·`marks`·`registry`·`tokenizer`·`context_to_cpt`·`excluded_sources`·`exclude_surrogate`·`limit`·`num_workers`·`log_level`(`tier_filter`·`blend_rule` 은 구현 값만 — 뜻 없음). **쓰지 않는 것**: `derived`(주면 거부)·`blocklist`(주면 거부)·`title_answer_alert_share`. 바뀐 것은 `blocklist` 가 **선택**이 된 것 하나(cpt 는 precheck 가 여전히 필수로 확인 — 없으면 `input_missing`, 파라미터 값이 있으면 `model_dump` 가 그대로라 cpt 실행 열쇠 성분 불변). 더한 것: `model`(선택, cache_ignore — each_model 레시피에서 spine 이 등록부 항목을 넣는 자리. 셈에 쓰지 않음, 모델 구분은 `tokenizer` 입력의 content_id. 첫 CLI 상태 확인에서 「[parameters] 에 model 이 없음」으로 막혀 더함 — D2-0417).

### 14.9 판 올림과 tool.toml 갱신(구현됨)

- `contract_version` **3 → 4**, 코드 상수 `CONTRACT_VERSION` 도 같은 커밋. **`[compat] compatible_from = 3`**(D2-0271 장치): 이 판은 cpt 의 출력 규칙을 바꾸지 않음 — 거름·평문화·토큰화·파일 꼴·measures 는 그대로이고, 같은 합성 입력에 판 3 코드(커밋 aafa8e1)로 낸 bin·idx·blend.json·문서 목록의 sha256 이 지금 코드와 같음(골든 `tests/fixtures/census_cpt_golden.json`, 시험 `test_cpt_bytes_unchanged_by_count`). 그래서 이미 있는 tiny_mix 산출물이 코드 판만 달라 낡음으로 보이지 않음(spine 의 호환 판정 — `[compat]` 은 `contract_version`·`tool_version`·`source_digest` 만 빼고 params·입력·명령을 비교).
- tool.toml: `commands = ["cpt", "count"]`, `derived`·`blocklist` 소비에 `commands = ["cpt"]`, `[[produces]]` binidx 에 `commands = ["cpt"]`, 새 `[[produces]]` token_census(role `census`, `commands = ["count"]`, postcheck 목록 위 §14.7), measures 이름 넷 추가, `[parameters]` 는 `toolspec --write` 로 재생성(`blocklist` 선택·`num_workers` 설명). `[precheck].items`·`[errors]` 는 새 이름 없음(`param_invalid`·`input_invalid` 재사용). types.toml: **`token_census` 신설**(checks 3·requires 2, 기존 타입 불변).
- 바뀌지 않는 것: `cpt` 명령의 모든 규칙·`body_and_key` 성분(count 는 `command`·`role` 이 다른 본문 — `derived`·`blocklist` 키는 본문에서 뺌)·`_vendor` 사본·`extrap.py`·`prepview.py`(derive 와 바이트 동일).

### 14.10 레시피에서 쓰는 법

단계 `token_census`(`recipes/police/recipe.yaml`, 흐름 research): 모델마다 한 run(`each_model: {list: baseline.smoke_models, use: baseline}` — run 이름 = 등록부 이름의 `.`→`-`), 입력 = 교차 정제(`clean_cross`)와 **같은 정제 32 원천 목록**·`art://prep/clean-marks@approved`·`art://pbench/id-registry-study-v0@approved`·`art://ckpt/model-tokenizer@gate_passed`(그 모델의 갈래), config `qa.context_to_cpt`·`mix.excluded_sources`. 순서: `pmodel run token_census --run <모델> --limit 1000`(표본 — 시간·메모리 외삽 확인) → `pmodel run token_census --run <모델>`(전체). 정제 목록과 marks 의 `inputs` 가 어긋나면 precheck(`marks.inputs_cover`)가 거름. 이 단계의 산출 `token-census.<모델>` 의 `totals.tokens_kept`·`by_source` 가 단계 2 완료 조건 「채널별 토큰」의 값(채널 = 원천의 묶음 — 묶는 표는 config `replay.channel_ratio` 쪽 몫이라 census 는 원천까지만).

### 14.11 v1 에서 가져온 것 · 버린 것(D2-0054)

v1 대응: `dsm/pipeline/dsm_core/tokens.py`(마크업 제외 본문 토큰 `body_tokens`·`body_fertility` — s01·s02 게이트의 자) · `dsm/pipeline/stages/s06_assemble/run.py` 의 `_unit_tokenize`(문서마다 `add_special_tokens=False` + EOS).

- **가져온 것(동작·사고 → 시험)**: ① 「자를 하나로」 — v1 은 s01·s02 가 같은 자(`dsm_core/tokens.py`)를 써야 한다고 적었고, 갈라진 자로 잰 값은 갈라진 줄 모르고 게이트를 통과함. v2 의 count 는 cpt 와 **같은 거름 함수**를 부르고, 같음을 시험(`test_census_equals_cpt_tokens`·`test_census_equals_dataset_items`)과 사후 재셈이 지킴. ② 「재는 양이 조각 크기에 달리면 안 됨」 — v1 `strip_markup` 의 정규식이 조각 경계를 넘어 다음 문서까지 삼켜 조각 500 으로 재면 본문 982,790 자(1.2%)가 사라졌음. v2 는 샤드·일꾼 수가 달라도 같은 값임을 바이트 단위로 시험(`test_workers_do_not_change_the_bytes`)하고 `chars_in` 을 시험이 만든 글자 수 합과 맞대는 독립 자로 둠. ③ 문서 끝 EOS 포함(`tokens_kept` 정의).
- **버린 것**: ① v1 은 마크업을 걷어낸 **본문 토큰**(표시 제외)을 게이트 값으로 삼았고 마크업 포함 토큰은 기록만 했음 — v2 는 학습이 실제로 보는 글(방언 v1 마크다운 포함)의 토큰을 셈(정의가 다름: 단계 2 의 글자 수 311.1억 자와는 표 정규화·구간 제거로 글자가 달라질 수 있어, `chars_in`(원본 정제 글자)을 그 자리에서 맞대 봄). ② v1 의 글자 × 상수 환산(예산 추정)은 버림 — 실제 토큰화만.

## 15. 판 5 — 문서 머리 BOS 접두(2026-11-10, D2-0419)

**배경**: Gemma base 토크나이저는 문서 머리 BOS 를 기대함(ckpt.md §12 「BOS」 — 빈 문자열의 특수 토큰 포함 인코딩 = `[2]`). 판 4 까지 mix 는 `encode(text, add_special_tokens=False) + [doc_sep_id]` 라 **BOS 없는 문서로 학습**하게 됨 — 평가(eval D2-0418)는 같은 접두를 프롬프트 머리에 붙이도록 고쳤으므로 학습도 맞춰야 함. v1 은 이 결정을 미뤘음(`dsm/tools/train/run.py` `load_base_model` 독스트링 「패킹된 시퀀스에 BOS 가 없으면 s06 패킹 규약에서 정한다(후속)」 — 읽기만). 사람 결정(2026-11-10): 문서 머리마다 BOS 접두를 넣는다 — 접두는 토크나이저에서 기계적으로 얻고 **모델 계열 분기는 코드에 두지 않는다**. 「단위(시퀀스) 머리에 한 번만 넣는 안」은 버림(Gemma 원 학습 형태와 다르고, 문서 경계마다 모델이 기대하는 머리가 사라짐).

### 15.1 접두를 얻는 법(ckpt 와 같은 규칙)

`prefix = Tokenizer.from_file(<tokenizer 입력>/tokenizer/tokenizer.json).encode("", add_special_tokens=True).ids` — ckpt 가 반입 때 `checkpoint.json bos.prefix_ids` 에 적은 값과 **같은 코드 규칙**(ckpt.md §12 「BOS 규칙(계열 무관)」, `tools/ckpt/.../engines/hf.py encode`). mix 의 입력은 체크포인트가 아니라 `tokenizer_line` 산출물(ckpt `model-tokenizer.*` — audit 에는 bos 칸이 없음)이라 **mix 가 tokenizer.json 에서 직접 얻음**(ckpt 판을 올려 tokenizer 산출물을 다시 만들지 않음). 후처리기(post-processor)가 BOS 를 붙이는 토크나이저는 접두가 비지 않고, 안 붙이는 토크나이저는 `[]`. 같은 토크나이저 파일에서 나온 값이므로 `tokenizer_line` 이 같으면 접두도 같음(line 의 `semantics_sha256` 이 tokenizer.json 전체 해시). 실측(㉠ 이 저장소 output/ckpt 의 토크나이저로 잼): gemma-4-12b `[2]` · qwen3-8b·qwen3.5-9b·tiny `[]`. **〔D2-0716 ② — 두 단계로 넓힘, §15.8〕** 빈 문자열 인코딩이 비고 입력 tokenizer-audit.json 에 `bos_prefix`(채팅 틀 머리) 칸이 있으면 그 접두(Gemma 지시 판 `[2]`) — 그 밖은 이 규칙 그대로.

### 15.2 문서의 모양

문서마다 토큰열 = `prefix + encode(text, add_special_tokens=False) + [doc_sep_id]`. 접두는 **문서마다 정확히 한 번**(본문 인코딩은 `add_special_tokens=False` 라 접두가 이중으로 붙지 않음). `cpt`(binidx)와 `count`(census)가 같은 정의: `tokens_kept = tokens_text + docs_kept × (len(prefix) + 1)` — cpt 의 `mix.tokens_total` 과 count 의 `totals.tokens_kept` 는 같은 입력에서 같은 값(시험 `test_census_equals_cpt_tokens_with_bos`). `mix.tokens_per_char` 는 `(토큰 − 문서 수 × (접두 길이 + 1)) / 글자 수`(본문 토큰만). 접두가 `[]` 이면 판 4 와 bin·idx·문서 목록 바이트 같음(시험 `test_empty_prefix_bytes_unchanged`).

### 15.3 기록과 검사

- `blend.json` 에 `bos_prefix_ids`(정수 목록 — 비어도 `[]` 로 적음, 칸이 없으면 판 4 이전 산출물이라 빈 접두로 읽음), `census.json` 의 `tokenizer.bos_prefix_ids` 도 같음.
- types `binidx` requires 에 **`binidx.bos_prefixed`**(types.toml): ① blend 의 `bos_prefix_ids` 가 입력 tokenizer 에서 위 규칙으로 **다시 얻은** 접두와 같음(생산자 postcheck — blend 가 적은 값이 아니라 파일에서 다시 잼) ② 모든 문서가 그 접두로 시작(길이 ≥ 접두 + 1). 소비자 cpt 의 경계 재검사는 ②(와 칸의 꼴)를 blend 만으로 다시 봄. `mix.retokenize` 는 표본 문서를 `접두 + 본문 + EOS` 로 다시 만들어 bin 과 대조. 접두를 뺀 사본은 ②로 잡힘(시험 `test_binidx_bos_check_negative_control`).
- `census.tokenizer_line`(types) 에 `bos_prefix_ids` 대조를 더함 — census 의 값이 입력 tokenizer 의 접두와 같고, `census.sums_closed` 의 `tokens_kept` 식은 census 가 적은 값이 아니라 **다시 얻은 접두**의 길이로 닫음.
- 옛(판 4 이하) 산출물은 칸이 없어 빈 접두로 읽음 — 접두가 빈 토크나이저의 것은 그대로 통과, 접두가 비지 않은 토크나이저(Gemma)의 판 4 binidx 는 `binidx.bos_prefixed` ① 에서 걸림(접두가 `[2]` 인데 blend 는 빈 접두).

### 15.4 cpt 와의 연결(cpt.md precheck `edges.bos_prefix`)

cpt precheck 가 blend 의 `bos_prefix_ids`(없으면 `[]`) ≠ 시작 체크포인트 `checkpoint.json bos.prefix_ids`(`bos` 칸이 없으면 `[]` — ckpt 가 bos 를 적기 전 산출물)이면 `edges_tokenizer_mismatch` 로 막음. 학습 데이터의 접두와 체크포인트가 기대하는 접두가 다른 채로 학습되는 것을 시작 전에 막는 짝 검사. cpt 의 산출 `checkpoint.json` 은 init 의 `declaration`·`bos` 를 이어 적고 종료 검사 `cpt.declaration_inherited` 가 확인함(학습 뒤 체크포인트를 읽는 eval 이 같은 접두를 쓰고, 산출을 다시 init 으로 쓰는 학습의 대조가 가능하도록).

### 15.5 판 올림과 `[compat]`

- `contract_version` **4 → 5**(코드 상수 같은 커밋). **`[compat]` 선언 없음**(D2-0418 의 eval 사고 — 거절된(규칙상 틀린) Gemma 결과가 호환으로 「끝남」 재사용 — 를 반복하지 않음). 이유: ① 접두가 비지 않은 토크나이저의 산출은 규칙이 바뀌었음(옛 판 산출물은 접두 없이 만든 것) ② 접두가 빈 토크나이저의 bin·idx·문서 목록은 판 4 와 바이트 같지만(시험), blend.json·census.json 에 `bos_prefix_ids` 칸이 더해져 산출물 파일이 달라짐 — 호환으로 이어 쓰면 「v5 산출물은 이 칸이 있음」이라는 계약이 깨짐. 비용: 기존 qwen census 와 tiny binidx 를 다시 돌려야 함(내용은 같음 — 전체 census 한 번이 약 81분, ㉠ output/mix/token-census.qwen3-8b-base 의 `mix.wall_seconds` 4856.9).
- types.toml: binidx `blend.json` 꼴·requires `binidx.bos_prefixed`·token_census 의 `tokens_kept` 정의·`census.tokenizer_line`·`census.sums_closed` 문안(판 이력 한 줄).
- 바뀌지 않는 것: 거름·평문화·차단목록·샤드 배정·`prepview.py`·`_vendor`·`tokline.py`(ckpt·cpt·eval 과 바이트 동일 사본 — 접두 함수는 `checks.bos_prefix_ids`).

### 15.6 미결 — 시퀀스 청크 첫 위치의 BOS(측정 뒤 결정, 이번에 정하지 않음)

문서 머리 접두는 **문서마다**(binidx 안) 들어가지만, cpt 가 문서를 이어 붙인 뒤 `seq_len` 으로 자르면(cpt.md §3 ①) **대부분의 학습 시퀀스는 문서 중간에서 시작**해 첫 토큰이 BOS 가 아님. v1 이 증상(손실 5.7 → 16)을 본 조건은 「시퀀스 첫 위치에 BOS 없음」이라 이 판의 규칙(문서 경계마다 모델이 기대하는 머리)이 그 조건까지 덮는지는 측정 없이 모름. 후보: 청크 경계를 문서 시작에 맞춤 / 청크마다 BOS 강제 / 현상 유지. **파일럿 먼저**(원칙 10) — base Gemma 에서 문서 중간부터 시작하는 시퀀스의 앞 k 토큰 손실을 BOS 유무로 비교(소규모·GPU 1장). 결정 전까지 mix·cpt 는 이 판대로(문서 머리만). 감사 F2-4(work/p3-gemma-audit/REPORT.md).

### 15.7 v1 에서 가져온 것 · 버린 것(D2-0054)

- **가져온 것(사고 → 검사)**: v1 `train/run.py` 주석의 「base 토크나이저는 문서 머리에 BOS 를 기대한다」 — 결정을 미룬 채 학습하면 BOS 없는 문서로 학습한다는 사고 가능성 → 접두를 blend 에 적고 cpt precheck 가 체크포인트와 대조(조용히 어긋난 채 학습하지 못함).
- **버린 것**: v1 의 모델 계열별 분기(`harness/model.py` 의 계열 분기 — ckpt.md 가 이미 버림)와 「패킹 규약에서 후속으로 정한다」는 미룸. 접두는 계열 이름이 아니라 토크나이저 파일이 정함.

### 15.8 봉인 예외 D2-0716 ② 의 짝 — 지시 모델 토크나이저의 두 단계 접두(2026-11-28, 계약 문안 — 구현 대기)

사람 결정 D2-0716 ②(Q2-241 (가)) — 정본은 ckpt.md §14.8. Gemma 지시 판 토크나이저는 후처리기가 BOS 를 붙이지 않아 §15.1 규칙(빈 문자열 인코딩)이 `[]` 를 내고, 채팅 틀만 `<bos>` 를 씀. ckpt 가 그 모델의 접두를 틀 머리에서 얻도록 바뀌므로 **mix 의 `bos_prefix_ids` 도 같은 두 단계로 바뀌어야 함** — blend·census 의 접두 대조(`binidx.bos_prefixed` ①·`census.tokenizer_line`)와 소비자 cpt 의 `edges.bos_prefix`(blend 접두 = 시작 체크포인트 `bos.prefix_ids`)가 같은 사실을 보기 때문(한쪽만 바뀌면 지시 판 Gemma 쌍이 `[2] ≠ []` 로 cpt 시작 전에 막힘 — 조용히 틀리지는 않음).

**규칙** — `bos_prefix_ids(<tokenizer 입력 산출 디렉터리>)`(인자를 지금의 `<산출>/tokenizer` 가 아니라 산출 디렉터리로 — audit 을 함께 읽어야 함):
1. `E = Tokenizer.from_file(<산출>/tokenizer/tokenizer.json).encode("", add_special_tokens=True).ids`(§15.1 그대로). **E 가 비지 않으면 E** — 이때 audit 에 `bos_prefix` 칸이 있으면 입력 결함(ckpt 는 E 가 비지 않으면 칸을 쓰지 않음 — 어긋난 기록).
2. E 가 비고 입력 `<산출>/tokenizer-audit.json` 에 선택 칸 `bos_prefix = {prefix_ids, source: "chat_template_head"}` 가 있으면 **그 `prefix_ids`** — 받기 전 확인: 비지 않은 정수 목록 · 모든 원소 = `tokenizer/tokenizer_config.json` 의 `bos_token`(문자열 또는 `{content}`)을 `token_to_id` 로 바꾼 id · 그 id 가 `tokenizer.json` 의 특수 토큰(`added_tokens` 의 `special = true`). 어긋나면 입력 결함(시작 전 `inputs.boundary_recheck` `input_invalid` · postcheck 는 각 검사 이름 `binidx.bos_prefixed`·`census.tokenizer_line` 으로).
3. 칸이 없으면 E(지금 output 의 토크나이저 산출 9 벌 전부 — 판 11 결과 그대로).

**왜 mix 가 틀을 렌더하지 않고 audit 칸을 읽나**: ⓐ mix 입력은 체크포인트가 아니라 토크나이저 산출(`model-tokenizer.*`)이라 등록부 `kind`·`chat_template` 선언이 없음 — ckpt 의 ⓑ 조건(kind instruct · from_tokenizer)을 mix 가 따로 판정할 재료가 없고, 그 조건의 기록이 audit 칸 ⓑ mix 이미지(`pmodel/data-cpu` = 저장소 `.venv`)에 jinja2·transformers 가 없음 ㉠ — 틀 렌더 대조는 생산자 ckpt 의 postcheck(train-hf 이미지 — `ckpt.forward_recomputes`·토크나이저 산출 postcheck)가 다시 렌더해 함. mix 는 칸의 꼴과 「그 id 가 이 토크나이저의 BOS 특수 토큰인가」만 파일에서 다시 봄. 버린 안: mix 가 kind 없이 「틀 머리에 BOS 가 있으면 늘」 렌더 — ckpt 와 기반 모델에서 갈릴 수 있고(지금은 그런 토크나이저가 없으나) data-cpu 에 의존성을 더해야 함.

**부르는 곳 셋이 같은 함수**: `checks.py` `_tokenizer_findings`(452행 — blend·cpt·count 시작 전) · `checks.py` binidx postcheck(944행) · `census.py` census postcheck(1258행). blendmix 는 `tctx.bos_prefix` 를 받아 씀(그대로). 꼴·칸 이름(`blend.json bos_prefix_ids`·`census.json tokenizer.bos_prefix_ids`)·문서 모양(§15.2)은 그대로 — 값만 새 규칙의 값.

**판·호환**: `contract_version` **11 그대로**(같은 판 안 보강 — §38 MX-cb2 선례), `[compat] compatible_from = 5, commands = ["cpt", "count", "blend"]` **그대로**. 근거: audit 칸이 없는 토크나이저 입력의 접두는 판 11 규칙과 같으므로 cpt·count·blend 의 출력 바이트가 같음(증거 = §15 의 BOS·census 골든과 문서 표집 골든이 그대로 통과 + 새 시험) — 출력 규칙이 갈리는 입력은 이 판에 처음 생기는 것(칸이 있는 새 토크나이저 산출)뿐.

**Qwen 섞기가 낡지 않는 길과 Gemma 지시 판 섞기가 낡는 길(㉠ 2026-11-28 `pmodel status --stage blend_main|blend_pilot|token_census|compare_mix` 기준선 — `work/gemma-primary/tmp/GB-c/status_*_before.json`)**:
- 지금: `blend_main`·`blend_pilot` 의 `qwen3-4b` 는 「끝남(호환 — 계약 판 11 …)」, `gemma-4-12b` 는 「끝남」(`blend_pilot` 의 `gemma-4-12b-base` 는 실행 가능) · token_census·compare_mix 셋은 「끝남(호환 — 계약 판 5 …)」.
- mix 코드가 바뀌면(소스 지문) 위 run 들은 호환 판정(`runner._compat_why` — 판 범위 안 + `[compat].commands` 안 + params·inputs·rights 같음)으로 「끝남(호환)」. **Qwen 섞기(본 30.1억 · 시범 7.5억, D2-0687·0688)**: 입력 토크나이저 `model-tokenizer.qwen3-4b-base`(23566be1e0d4)는 ckpt 가 다시 반입하지 않으므로 content_id 그대로 → 호환 유지 — **낡지 않음**. token_census·compare_mix(기반 토크나이저 — E 가 `[]`·`[2]`)도 같음.
- **Gemma 지시 판 섞기 `blend-main-gemma-4-12b`·`blend-pilot-gemma-4-12b`**(접두 `[]` 로 만들어짐 — D2-0710 승인): ckpt 가 gemma-4-12b-it 를 다시 반입하면(ckpt.md §14.8 처분 — `--rebuild-compatible`) 새 토크나이저 산출에 audit 칸이 생겨 **content_id 가 바뀌고**, 관문 자동 승격으로 `model-tokenizer.gemma-4-12b-it@gate_passed` 가 새 판을 가리킴 → 두 run 의 입력 성분이 달라 호환이 아니라 **「낡음(상류 판 변경)」** 으로 드러남. 다시 돌리면 접두 `[2]` 섞기(새 판 — 사람 승인 `pmodel decide` 필요). 섞기 쪽에서 따로 할 일 없음(`--rebuild-compatible` 불필요).
- 버린 길: ⓐ mix `[compat].commands` 에서 blend 를 빼기 → Qwen 섞기 둘까지 낡음(지시와 어긋남) ⓑ audit 칸 없이 ckpt 기록만 바꾸기 → 토크나이저 산출 바이트가 같아 content_id 가 같고 Gemma 지시 판 섞기가 「끝남(호환)」으로 남음(낡음이 안 보이고 cpt `edges.bos_prefix` 에서야 막힘 — 섞기마다 `--rebuild-compatible` 을 따로 기억해야 함).

**시험(구현 회차 — 목록은 `work/gemma-primary/GB-impl-brief.md`)**: audit 칸 있는 가짜 토크나이저 산출 → blend·census 의 `bos_prefix_ids = [b]`·모든 문서가 `[b]` 로 시작·census `tokens_kept` 가 접두 길이 1 로 닫힘·cpt 짝(같은 접두 체크포인트) 통과 · 칸 없는 입력의 blend/census/cpt-tiny 산출 바이트가 기준 커밋과 같음(기존 골든) · 칸 값이 BOS id 가 아닌 대역·칸은 있는데 E 가 비지 않은 대역 → 입력 결함 · 함수가 칸을 무시하는 대역이면 양성 시험 실패.

**구현 기록(2026-11-28, 회차 GB-2)**: `checks.bos_prefix_ids(tok_art)` — 인자 = 토크나이저 산출 디렉터리, 규칙 1~3(칸이 있는데 E 가 비지 않음·칸 꼴 깨짐(키 {prefix_ids, source}·source = chat_template_head·비지 않은 정수 목록)·원소가 `tokenizer_config.json bos_token` 의 id 가 아님·그 id 가 `added_tokens` 의 특수 토큰이 아님 → ValueError, 부르는 세 곳이 지금 문구 그대로 `inputs.boundary_recheck`(input_invalid)·`binidx.bos_prefixed`·`census.tokenizer_line` 결함으로). 상수 `AUDIT_BOS_PREFIX_KEY`·`BOS_SOURCE_TEMPLATE`. 부르는 곳 셋(`_tokenizer_findings`·binidx postcheck·census postcheck)은 인자만 산출 디렉터리로. `blendmix.py`·판 11·`[compat]` 값 그대로(주석 한 줄). 확인 ㉠: mix 시험 전체 331 통과·5 실패 — 실패 다섯(`test_mix_rw::test_instruct_start_runs_with_its_own_keys`·`test_scale_golden::test_sft_bytes_unchanged`·`test_sft_mix` 셋)은 기준 커밋 a06cf1b 사본에서도 같은 다섯이 실패(sft 갈래 — 이 회차와 무관, 시험자 몫). BOS·census·문서 표집 골든(`test_bos_prefix.py`·`test_census.py`·`test_doc_sample.py`) 그대로 통과. 새 양성 `tests/test_bos_prefix_template.py` 2(재료 `census_fixture.World(chat_bos=True | audit_bos_prefix=…)`·`tiny_tokenizer_dir(chat_bos=True)`·`mix_fixture.make_tokenizer_line(audit_extra=…)` — 기본값이면 판 11 시험과 같은 바이트): 규칙 2 → `[b]`, cpt-tiny 의 blend.json 접두·모든 문서 머리 `[b]`, census `tokens_kept = tokens_text + docs_kept × 2` = cpt 토큰 합. 실 토크나이저 산출 10 벌(`output/ckpt/*tokenizer*`) — 칸 없음이라 모두 E(gemma-4-12b `[2]`, 나머지 `[]`), gemma-4-12b-it 사본에 ckpt 규칙의 칸을 더하면 `[2]`. `pmodel status --stage blend_main|blend_pilot|token_census|compare_mix` 전후 상태가 바뀐 run 0(gemma-4-12b 섞기 둘의 이유 글만 「끝남」 → 「끝남(호환 — 계약 판 11 …)」).

## 16. 문서 표집 — 후보 모델 비교 학습용(2026-11-11, D2-0425·D2-0426)

**배경**: 사람 결정 — 기반 모델 후보 셋(Gemma 4 12B·Qwen3.5 9B·Qwen3 8B)을 **같은 자료**로 짧게(수억 토큰) 추가 학습해 비교한다. 자료는 경찰·법률 원천의 일부이고, 셋이 **같은 문서 집합**을 봐야 비교가 공정하다. 토큰 수로 줄이면 토크나이저마다 다른 문서가 남으므로 **문서 단위의 결정적 표집**으로 줄인다.

### 16.1 규칙

- 파라미터 `doc_sample_share`(0 초과 1 이하 실수, 기본 1.0 = 표집 없음)·`doc_sample_seed`(비지 않은 문자열, 기본 `"mix-sample-1"`). 둘 다 `cpt` 명령용.
- 정제 문서(corpus 입력) 하나마다 `v = int.from_bytes(sha256(f"{seed}:{문서 id}")[:8], "big") / 2^64` (빅엔디언, [0, 1)). **`v < share` 면 남기고 아니면 뺀다**(경계값 `v == share` 는 뺌). 문서 id 외 아무것에도 기대지 않음 — 토크나이저·문서 순서·입력 순서·일꾼 수·다른 문서와 무관하므로 **같은 seed·같은 입력이면 모델이 달라도 같은 문서 집합**이고, share 를 키우면 남는 집합이 작은 표집을 포함함(`v` 가 같으므로).
- **적용 순서**: 표시(marks)·제외 규칙(config 제외 원천·제외 라벨·doc_role·시점 분리 보존 문서)을 **먼저** 적용하고, 그것을 모두 통과한 문서에만 표집을 적용한다. 따라서 제외 사유별 셈은 표집과 무관하게 같고, `doc_sample` 은 「제외 규칙을 통과했으나 표집으로 빠진 문서」만 센다.
- **학습 과제(derived) 입력은 표집하지 않는다**(문서가 아니라 기록 단위이고, 비교 학습 자료는 정제 문서). 과제를 같이 넣으면 과제는 전부 들어간다 — 비교 학습 단계에는 derived 를 넣지 않는 것을 권한다.
- `share = 1.0`(기본)은 **표집이 없는 것**: 문서 해시를 계산하지 않고, 산출물·params 본문·derivation key 가 표집 도입 전과 바이트 같다(16.4).

### 16.2 수지(손실 장부) 기록

표집이 켜진 실행(`share < 1`)만 다음이 더해진다. 꺼진 실행은 두 칸 모두 없다(「없음」과 0 을 구분 — 기본 산출물의 모양을 바꾸지 않기 위함).

- `measures.json` `mix.ledger.dropped.doc_sample` = 표집으로 뺀 정제 문서 수(`by_input.<입력>.dropped.doc_sample` 에도 입력별로, 학습 과제 입력은 0). 항등식 `in = out + Σ dropped`(`doc_sample` 포함)가 전체·입력별로 닫힌다.
- `mix.ledger.doc_sample` = `{share, seed}`(쓴 값), `blend.json` 의 `doc_sample` = 같은 `{share, seed}`.
- 닫힌 사유 목록: 꺼짐 = `excluded_upstream · doc_role · exclude_doc · blocklist · registered_unit`, 켜짐 = 거기에 `doc_sample` 이 더해짐. postcheck `mix.ledger_closure` 가 이 목록·장부 칸이 파라미터와 같은지 대조하고, 표집 값을 `rules` 를 거치지 않고 해시로 **독립 재계산**해 넣은 문서가 모두 `v < share`·표집으로 뺀 문서가 모두 `v ≥ share` 인지 본다. `binidx.blend_json` 은 blend 의 표집 칸이 파라미터와 같은지 본다.
- `doc_sample_share`·`doc_sample_seed` 는 cache_ignore 가 **아니다** — 값이 다르면 다른 산출물(키가 갈림). 표집이 꺼지면 두 키는 params 본문에서 빠진다(그래서 share 1.0 이면 seed 를 바꿔도 같은 산출물).

### 16.3 `count` 는 받지 않는다

`count`(토큰 census)에 `doc_sample_share < 1` 을 주면 `param_invalid`(끝 코드 2)로 막는다. 이유: ① census 는 표집 **전** 전체 코퍼스의 토큰 몫을 주는 도구이고, 표집한 집합의 토큰 수는 같은 값을 준 `cpt` 의 `mix.tokens_total`·`blend.json` 이 이미 냄 ② census 의 일꾼·샤드 합산 경로(`census.py`)에 표집을 넣으면 거름 길이 둘로 갈라질 위험(§14.2 「다르게 다시 짓지 않음」)이 있고 census 산출 모양이 바뀜 ③ 몫 정하기는 전체 census 의 `tokens_kept × share` 로 충분(문서 길이가 id 와 무관하게 섞이므로 기대값은 선형, 실제 값은 `cpt` 장부가 준다). 조용히 무시하지 않고 거부하는 것은 레시피가 같은 파라미터를 두 명령에 흘려 보냈을 때 「표집한 줄 알았는데 전체를 센」 오독을 막기 위함이다.

### 16.4 판 올림 없음(근거)

`contract_version` 은 **5 그대로**: 기본값(share 1.0)에서 산출물의 모든 내용 파일(bin·idx·docs·blend·measures·resolved_config)과 params_hash 가 표집 도입 전(커밋 `bb4c16f`)과 바이트 같음을 골든 시험(`tests/test_doc_sample.py::test_default_output_bytes_equal_pre_sampling_golden`, 골든 `tests/fixtures/doc_sample_golden.json`)이 지킨다. 새 파라미터 둘은 기본값에서 본문에 나타나지 않고, 새 장부 칸은 표집이 켜진 실행에만 있다 — BOS 접두(§15.5)처럼 기본 산출물의 모양이 바뀌지 않으므로 「호환으로 이어 쓰면 규칙상 틀린 결과가 재사용」되는 일이 없다. 바뀌는 것은 `logs/measures_meaning.json` 의 `mix.ledger` 뜻 문안뿐(logs 는 산출물 정체성 밖). tool.toml 은 `[parameters]` 두 줄(`exclusive_minimum` 은 pydantic `gt=0` 의 표기 — ckpt 와 같은 키 이름)과 `mix.ledger` 줄 주석만 바뀜.

### 16.5 레시피에서 쓰는 법

비교 학습 단계의 mix 를 세 모델(each_model)에 같은 `doc_sample_share`·`doc_sample_seed` 로 준다 — 문서 집합은 같고 토큰 수만 모델마다 다르다(`mix.tokens_total`). share 는 모델별 전체 census 의 `tokens_kept` 에서 목표 토큰 수로 거꾸로 잡는다. 세 모델의 `blend.json.doc_sample` 과 `docs.jsonl.zst` 의 `(dataset, doc_id)` 목록이 같음을 사람이 확인하는 한 줄 검사가 쓸모 있다(필요하면 별도 게이트). **지금 레시피에서 쓰는 사슬과 조건은 §17**(단계 `compare_mix`, config `mix.compare_doc_sample_share`·`mix.compare_doc_sample_seed`).

### 16.6 v1 에서 가져온 것 · 버린 것(D2-0054)

- **읽은 곳**: `dsm/pipeline/stages/s06_assemble/run.py`(조립 — 문서 단위 표집 없음, 토큰 예산 기준)·`s13_battery/run.py` `_stable_sample`(㉠ 직접 읽음: seed 해시로 `random.Random` 을 만들어 정렬한 id 목록에서 `sample(n)`).
- **가져온 것**: 「seed 를 문자열로 받아 해시로 결정」「id 정렬 기준이라 실행 순서와 무관」이라는 결정성의 틀.
- **버린 것**: ① 토큰 예산으로 문서를 자르는 방식(토크나이저마다 다른 집합이 남아 비교가 불공정) ② `_stable_sample` 의 「전체 id 목록에서 n 개 뽑기」 — 뽑히는 문서가 **같이 있는 다른 문서 집합**에 따라 바뀐다(상류 제외가 조금만 달라도 전 집합이 흔들림). 여기서는 문서마다 독립 해시라 한 문서의 운명이 자기 id·seed 로만 정해지고, 개수는 n 이 아니라 비율(`share`)이 정한다.

## 17. 후보 비교 학습 자료 묶기 — 임시 우회 길(사람 결정 D2-0432 ①②, 2026-11-11, 조율자 계획의 단계 이름 A0 — `baseline.same_size_instruct` 의 A0 와 다른 뜻 — 코드 변경 없이 돎)

> 근거: 사람 결정 D2-0432 ①(비교 학습 자료 임시 우회 허용 — 조건: 문서만·후보 선별용) ②(자료 = 경찰·법률 분야 원천의 문서 표집, 모델당 약 5억 토큰, 같은 문서 집합)와 D2-0425·D2-0426(비교 학습은 H200 에서, 자료는 이 서버에서 준비). 표집 규칙은 §16, 이 절은 그 자료를 **어떤 단계 사슬로 지금 묶는가**와 **조건·닫는 절차**. 수치(몫·토큰·시드)는 config `mix.compare_doc_sample_*` 주석(census 근거)이 정본이라 여기 옮기지 않는다.

### 17.1 왜 우회인가 — 막힌 곳 하나

mix 의 입력 정합 검사 `inputs.registry_same` 은 정제 문서·학습 과제·차단목록이 **이 실행의 registry 와 같은 보존 판**을 부모로 가져야 한다고 본다(§2). 지금 승인된 정제 문서·표시(clean-marks)의 부모 보존 판은 연구용 `id-registry-study-v0` 인데, 승인된 `blocklist-v0`·derive 산출(`*-bench-candidates`·`*-train`)·`suite-*-v0` 의 부모는 배선 판 `id-registry-v0` 라 어느 쪽 registry 를 줘도 하나가 어긋난다(㉠ 코드 `tools/mix/src/pmodel_mix/checks.py` 의 같은 보존 판 대조). 정식 해결(v0.1 보존 목록·최종 차단목록 — D2-0432 ③)은 pbench 계약 판 6 이 나와야 하므로, 그 전에 후보 비교 학습 자료를 **study-v0 에 매단 임시 차단목록**으로 먼저 묶는다.

### 17.2 조건 — 어기면 이 길은 닫는다(D2-0432 ①)

1. **문서만 묶는다**: 파생 학습 과제(derive train)·QA 는 넣지 않는다(비교 학습 단계의 mix 에 `derived` 입력이 없음). 그래서 이 길의 차단목록은 형식 요건(mix 가 필수로 요구)일 뿐 학습 과제를 거르는 일이 없다.
2. **결과는 후보 선별에만 쓴다**: 최종 보고·논문 표에 넣지 않는다.
3. **본 학습 자료는 새로 만든다**: v0.1·최종 차단목록으로(이 사슬의 산출은 본 학습에 재사용하지 않음).
4. **v0.1 이 나오면 교집합을 다시 센다**(data-engineer): 비교 자료의 문서 목록(각 모델 산출물 `docs.jsonl.zst` 의 `(dataset, doc_id)` — 문서 집합은 모델이 달라도 같음)과 **v0.1 이 v0 보다 더한 제외 단위**의 교집합. **0 이 아니면 해당 문항을 비교 평가에서 뺀다**(비교 자료를 다시 묶지 않음). 이 재셈은 v0.1 산출 뒤 data-engineer 일회성 검사이고 도구 변경이 없다.

### 17.3 사슬 — 새 단계 셋, 새 출력 이름(`recipes/police/recipe.yaml`)

| 단계 | 도구·명령 | 입력 | 출력(새 이름) |
|---|---|---|---|
| `derive_bench_study` (run `law`·`precedent`) | derive bench | 정제 문서(`law-clean`·`precedent-clean`) + 표시 `clean-marks` + 보존 목록 **`id-registry-study-v0`** | `law-bench-candidates-study`·`precedent-bench-candidates-study` |
| `holdout_study` (run `study`) | pbench holdout | 위 후보 둘 + `id-registry-study-v0` | `suite-easy-study-v0`·`suite-main-study-v0`(**부산물 — 평가에 쓰지 않음**)·**`blocklist-study-v0`** |
| `compare_mix` (run `compare` — `each_model`) | mix cpt | 정제 문서 14개 + `clean-marks` + `id-registry-study-v0` + `blocklist-study-v0` + 모델별 토크나이저(`model-tokenizer` — `gate_passed`) · config `mix.compare_doc_sample_share`·`mix.compare_doc_sample_seed` | `compare-binidx.<모델>` |

- **새 출력 이름이어야 하는 까닭**: 기존 이름으로 낸 새 판을 승인하면 `@approved` 별칭이 옮겨 가 tiny 사슬(`tiny_baseline`·`tiny_mix` 등)이 저절로 새 판을 읽는다(같은 이름 = 사실상 배선). **새 단계로 둔 까닭**: 기존 `derive_bench`·`holdout` 단계에 run 을 더하면 아직 승인 안 된 입력 하나로 그 단계 전체가 「막힘」으로 보여 기존 run 의 상태 줄이 가려진다(실측: 새 단계 셋은 `pmodel status` 의 기존 단계 줄을 바꾸지 않음 — 2026-11-11 작업트리에서 전후 대조).
- 모델 목록 = config `baseline.smoke_models`(`token_census` 와 같은 목록 — D2-0416), 모델마다 토크나이저·BOS 접두(§15)가 달라 토큰 수는 모델마다 다르고 문서 집합은 같다.
- **입력 14개** = 경찰·법률 분야 원천: 법령·판례·행정규칙 둘(`admrul-clean`·`admrul-hwp-md-clean`)·AI Hub 019·115·형사(`aihub-criminal`)·행정(`aihub-admin`)·KCI(`kci-md`)·경찰 문서 5종(`police-manual-md`·`police-textbook-md`·`police-investigation-textbook-md`·`police-offense-directive-md`·`police-journal-md`). `token_census` 의 corpus 32개 중 같은 이름·같은 승인판 14개라 census 의 `tokens_kept` 로 몫을 잡은 근거가 그대로 맞다(config 주석). 교차 정제 표시 `clean-marks` 는 32개 입력을 모두 덮으므로 14개 부분집합도 덮인다.
- 실행 순서·승인: `derive_bench_study`(두 run) → `pmodel decide` 승인 → `holdout_study` → 승인 → `compare_mix`(모델마다 — 표본 `--limit` 먼저) → 승인. 승인 전 단계는 `pmodel status` 에 「막힘(앞 단계가 먼저)」으로 보이는 것이 정상이다. `holdout_study` 의 산출 셋 중 부산물 `suite-*-study-v0` 둘은 **승인하지 않고 `pmodel decide` 의 거부(reject)로 닫는다**(평가에 잘못 이어지지 않게, 「승인 대기 0」 완료 조건 유지) — 차단목록만 승인. 이 사슬을 따라가려면 `pmodel next --stage compare_mix`(상류 사슬을 걸음).

### 17.4 지금 코드가 이 조합을 받는가 — 읽은 곳(㉠ 2026-11-11 코드 읽기, 실행하지 않음)

| 질문 | 답 | 읽은 곳 |
|---|---|---|
| derive 가 연구용 registry·marks 를 받나 | **받음** — `registry` 는 타입(`id_registry`)과 정제 문서의 부모 판 일치만 보고 purpose 를 안 봄, `marks` 는 선택 입력(정제 판 2 는 필수 — 도구가 `require_marks`) | `tools/derive/src/pmodel_derive/checks.py` `load`·`precheck`(`inputs.registry_same`)·`input_docs`, `tool.toml [[consumes]]` marks |
| derive bench 가 연구용 registry 에서 문항을 내나 | 냄 — 연구용 목록은 배선 판을 품고(`pbench.contains_prior`) 법령 `item` 단위·판례 `doc` 단위가 있음(㉠ 승인판 `id-registry-study-v0` 단위 집계: 법령 item 단위 있음, 판례 doc 단위 있음 — 수는 산출물 measures 를 직접 확인) | `docs/tools/derive.md` §3 · 승인판 `units/` |
| pbench holdout 판 1 이 purpose = study registry 를 받나 | **받음** — `registry.json` 의 `version = "v0"` 만 요구하고 purpose 는 헤더 검사의 닫힌 목록 안이면 됨, 후보의 부모 registry 가 이 registry 와 같으면 통과. 산출 suite.json 의 `purpose` 는 상수 `wiring`(그대로 — 부산물) | `tools/pbench/src/pmodel_pbench/checks.py` `inputs.registry_version`, `holdout.py` `PURPOSE` |
| mix 가 marks·연구용 registry·새 차단목록·토크나이저 each_model 을 받나 | **받음** — `registry_same` 은 입력 정제 문서·차단목록의 부모 registry == 이 registry, 차단목록은 `norm_version` 만 확인, derived 가 없으면 `title_coverage` 도 안 걸림, 표집은 `cpt` 만, `token_census` 가 이미 같은 each_model·marks·study registry 로 돎 | `checks.py` precheck `registry_same`·`blocklist_norm`, §16, 레시피 `token_census` |
| 새 단계가 기존 status 를 깨나 | 안 깸 — 작업트리에서 `pmodel status` 전후 대조(기존 단계 줄 동일, 새 단계 `derive_bench_study` 실행 가능·나머지 둘 막힘) | `pmodel status`(복사한 출력 사본) |

**결론: 코드 변경 없음.** 실행 전 확인(사람·data-engineer): ① 표본 실행에서 derive·pbench·mix 의 사전 점검이 새 조합을 통과하는지(위는 코드 읽기와 계획 해석까지 — 실제 입력으로 precheck 를 돌리지는 않았음) ② KCI(`kci-md`)의 학습 권리가 `poc_only` 라 `project.purpose = deploy` 로 바뀌면 spine 이 `compare_mix` 를 막음(config.yaml `sources.use` 머리 주석) — 지금은 막히지 않음.

### 17.5 닫는 방법 — 이 사슬을 지울 때

본 학습 자료가 v0.1·최종 차단목록으로 만들어지면 이 사슬의 산출(`*-study`·`compare-binidx.*`)을 본 학습에 쓰지 않았음을 확인하고, 비교 결과가 후보 선별 외에 쓰이지 않았음을 보고에 적는다. 산출물은 불변이라 지우지 않는다(사용 중단 — 필요하면 `pmodel revoke`/retire 는 사람 결정).

### 17.6 영향받는 선언·구현

없음(코드·도구 선언·types.toml 변경 없음). 레시피·config(새 키 둘 `mix.compare_doc_sample_*`)·flows(`research` 의 `uses` 에 세 단계)만. 시험: config 새 키는 설정 나누기 시험(`test_p1_close_te.py` 의 선언 집합)에 더해야 통과 — test-engineer 몫(보고에 처방).

## 18. 판 6 — 보존 목록 v0.1·최종 차단목록 받기(사람 결정 D2-0294 · D2-0432 ③ (가) · D2-0446, 계약 문안 2026-11-12 — 구현 대기)

> 생산자 계약은 `docs/tools/pbench.md` §20(판 6 — `final`·`final_gen`). 이 절은 mix 쪽 받기만. 지금 `tools/mix/tool.toml` 은 판 5 그대로(구현 회차가 올림 — 판을 올리는 순간 mix 의 모든 run 이 run_key 가 바뀌므로 아래 `[compat]` 과 같은 커밋).

### 18.1 입력 — 선택 역할 둘(기존 역할은 그대로)

| 역할 | 타입 | 뜻 |
|---|---|---|
| `registry_v01` | id_registry, 선택, 제어 | pbench `final` 의 보존 목록 v0.1(`id-registry-v01`). 주면 v0.1 이 `registry`(정제·marks·학습 과제의 부모 판 — 연구용 v0)보다 **더한** 단위를 학습 재료에서 뺌 |
| `blocklist_add` | blocklist, **여럿**, 선택, 제어 | 덧붙는 차단목록 — 지금은 생성 갈래의 문항 단위 차단목록(`blocklist-gen-v01`, D2-0446 ②). **파생 층만**(id 층이 0줄이 아니면 거부). 〔2026-11-19 사람 결정 D2-0544 ⑤ — 생산자 계약 eval.md §21.2〕 **외부 벤치·떼어 둔 몫 평가 묶음 차단목록**(eval `trainblock` → `blocklist-ext-v01`, 파생 층만)도 이 역할로 받음 — 규칙·검사·판은 그대로(§18.2 ③ 합집합). 〔2026-11-19 D2-0546 — eval.md §21.2.7〕 생성 평가 문항과 근접한 **학습 기록의 질문 열쇠** 목록(eval `gennear` → `blocklist-near-v01`, 파생 층만)도 같은 역할. 〔같은 날 감사 S3〕 이 차단이 `meta.qa` 없는 기록에도 닿게 하는 판 8 문안은 §26 |

- `registry` 는 그대로 정제 문서·학습 과제의 부모 판(연구용 v0)이어야 함(`inputs.registry_same` 그대로 — 정제를 다시 돌리지 않으므로 v0.1 을 `registry` 자리에 줄 수 없음, D2-0294).
- `blocklist` 의 부모 보존 판: ~~`registry_v01` 이 있으면 **그 판**(차단목록 v0.1 은 v0.1 에 매달림 — H-f (가)), 없으면 지금처럼 `registry`~~ → **사람 결정 D2-0528 ②(2026-11-18)**: `registry_v01` 이 있으면 **「같은 pbench `final` 실행의 v0 또는 v0.1」** — 판정(precheck `inputs.blocklist_parent`): ① `blocklist` manifest 의 parent 가운데 type 이 id_registry 이고 역할이 `registry` 인 것의 content_id ∈ {이 실행의 `registry`(v0), `registry_v01`} ② 「같은 실행」 = `blocklist.json.inputs` 목록이 `registry_v01` 의 `registry.json.inputs` 목록과 **같음**(역할·content_id 짝 전부 — pbench `final` 이 두 산출을 같은 입력으로 냄). 둘 중 하나라도 어긋나면 `input_invalid`(recovery 는 §18.3 그대로). `registry_v01` 이 없으면 지금처럼 parent = `registry`. 근거 ㉠(2026-11-18 이 회차 실측 — 승인 산출 `pbench/blocklist-v01/c071258a33a6` 의 parent registry = v0 `8b1408a33847`, 그 `blocklist.json.inputs` 와 `pbench/id-registry-v01/a2c512702d56` 의 `registry.json.inputs` 가 목록째 같음 · 두 manifest 의 `parents` 도 같음, `derivation_key` 는 산출마다 다름 — 그래서 대조 열쇠로 쓰지 않음). 옛 문장대로면 실산출이 sft·blend 모두에서 거부됐다(§21.4 ①).

### 18.2 규칙

1. **v0.1 ⊇ v0 확인**(precheck `inputs.registry_v01_contains`): `registry_v01` 의 `registry.json.version = v0.1` 이고 `inputs` 에 이 실행의 `registry` content_id 가 있음 — pbench 가 postcheck `pbench.contains_prior` 로 이미 본 사실을 입력 경계에서 다시 확인(단위 집합 ⊇ 는 소비자도 셈 — 산출 measure 를 믿지 않음).
2. **더해진 단위 빼기**: 추가분 = v0.1 단위 − `registry` 단위. 정책 `exclude_doc` 인 추가 단위의 문서 → `dropped.exclude_doc_v01`, 그 문서와 같은 중복 묶음(marks `dup.cluster`)의 학습 문서 전부 → `dropped.v01_dup_cluster`(D2-0031 split-aware 「보존 클러스터의 학습 문서 전부 제거」와 같은 규칙 — 정제가 v0 로만 묶음을 지켰으므로 여기서 메움). 정책 `exclude_item`(기록·항목) 인 추가 단위 → 그 단위에서 나온 학습 과제 레코드(`(source_doc_id, unit_key)` 또는 기록 id 가 그 단위)를 `dropped.registered_unit_v01`. pbench 판 6 의 추가분은 기록 단위(`exclude_item`)뿐이라 문서 몫은 0 이 정상 — 규칙은 일반형으로 둠.
3. **차단목록 합치기**: 대조 열쇠 집합 = `blocklist` 파생 층 ∪ `blocklist_add` 파생 층들(규칙 3 의 `question`·`question_answer`·`title_answer` 그대로, `norm-1`). 적중은 지금처럼 `dropped.blocklist`, 출처별 수는 measure. `mix.blocklist_residual`(산출 전체 재대조)도 합친 집합으로 — 0 이어야 함(types `binidx.exclusions_applied` 그대로).
4. **생성 학습물**: 다르게쓰기·문답 생성 레코드를 받는 판(대기 안건 「생성 조각 잇기」)에서도 같은 합친 열쇠 집합으로 거름(D2-0446 ② — 벤치 문항 자체를 학습하지 않음). 이 판에는 생성 입력이 없음.

### 18.3 measures · 검사 · 오류

- measure: `mix.v01{added_units, by_policy{exclude_doc, exclude_item}, dropped_docs, dropped_dup_cluster, dropped_records}`(v0.1 을 받지 않으면 null) · `mix.blocklist_dropped_by_source{blocklist, add}`.
- 손실 장부 사유 셋 더함: `exclude_doc_v01`·`v01_dup_cluster`·`registered_unit_v01`.
- precheck 더함: `inputs.registry_v01_contains` · `inputs.blocklist_parent`(위 18.1 끝 규칙) · `inputs.blocklist_add_derived_only`. 오류 이름은 기존 `input_invalid`(recovery: 「보존 목록 v0.1 과 차단목록 v0.1 을 같은 pbench final 실행의 승인 산출로 맞춥니다 — `pmodel show holdout_v01`」).
- postcheck: 기존 + `mix.v01_applied`(산출 문서·레코드에 추가 단위가 0 — **독립 재셈**).

### 18.4 판·호환

- `contract_version` 5 → 6. `[compat] compatible_from = 5` 유지(commands 제한 없음): 새 역할을 주지 않는 run(`token_census`·`compare_mix`·`tiny_mix`)은 params·입력·산출 바이트가 판 5 와 같음 — 증거 = 회귀 시험(새 역할 없는 fixture 산출 바이트 동일 — 시험 번호는 구현 회차). 그래서 census·비교 학습 자료가 낡지 않음.
- 레시피: 본 학습 mix run(P5·P6 — 아직 없음)이 `registry_v01: "art://pbench/id-registry-v01@approved"`·`blocklist: "art://pbench/blocklist-v01@approved"`·`blocklist_add: ["art://pbench/blocklist-gen-v01@approved"]` 로 받음〔2026-11-19 D2-0544 ⑤: `blocklist_add` 에 `"art://eval/blocklist-ext-v01@approved"` 를 더함 — eval.md §21.2.4〕. 기존 run 에는 더하지 않음(별칭 이동·「낡음」 방지). 학습 과제(`derived`)는 연구용 v0 를 부모로 한 derive train 산출(derive 다음 판 — pbench.md §20.17 회차 D)이어야 `inputs.registry_same` 을 통과.

### 18.5 구현 회차가 할 일(tool-builder mix + test-engineer — 이 회차는 코드 없음)

① pydantic `MixParams` 에 `registry_v01`·`blocklist_add` 와 `toolspec` 재생성 ② checks 셋·postcheck 하나·measure 둘·손실 장부 사유 셋(`meaning.py`·`errors.py` 사본 동기화) ③ `tool.toml` 판 6 + `[compat]` 주석의 증거 갱신 ④ 시험: 추가 단위 문서·기록이 빠짐, 중복 묶음 동반 제거, `blocklist_add` id 층 있는 입력 거부(음성 대조), 차단목록 부모가 v0 인데 v0.1 을 준 조합 거부, 새 역할 없는 회귀 바이트 ⑤ 어림 1 실작업일.

## 19. 판 7 문안 — 정해 둔 값을 읽고 지키는 혼합: 본 학습 CPT `blend`·지시학습 `sft`·강화학습 `rl`(사람 결정 D2-0519 — 취약점 ② 대응(순서 (가))·(다), 계약 문안 2026-11-17 — 구현 대기 · 정합 감사 MV1~MV30 반영)

> **왜**: config 에 「읽는 도구 없음(mix 다음 판)」으로 적힌 혼합 값이 많은데, 지금 mix(판 5 구현 + 판 6 문안 §18)가 읽는 혼합 값은 `mix.excluded_sources`·`mix.title_answer_alert_share`·`mix.compare_doc_sample_*`·`qa.context_to_cpt` 뿐이다. 그대로 학습 자료를 만들면 생성분 상한·경찰 몫·문답 붙이기·재서술 몫 0 같은 결정이 **조용히 무시된다**. v1 에서 실제로 일어난 일이다 — 복습 비율 계약값이 배합을 바꾸지 못하고 「총량 배수」로만 작동했다(조립본에 이미 복습이 섞여 있었음 — `docs/research/2026-11-15_v1-data-plan-comparison.md` 「복습 비율」 행 ㉢, 원문은 그 문서가 인용한 v1 장부를 직접 확인).
> **이 판의 두 장치**: ① 혼합이 맡은 설정 자리에 **읽지 않는 키가 하나라도 있으면 시작을 거부**(§19.3) ② 산출의 **실현 몫을 다시 세어 설정 ± 허용 밖이면 거부**(§19.4·§19.6). 값을 대신 정하지 않는다 — 값이 비었거나(`pending`·null) 재료가 모자라면 기본값으로 메우지 않고 멈춘 뒤 사람에게 돌려준다.
> **범위**: 이 회차는 문안만. `tools/mix/tool.toml`·types.toml·config 실키·레시피는 구현 회차(§19.10). 판 6(§18 — 보존 목록 v0.1·최종 차단목록)은 이 판의 전제라 먼저 또는 같은 회차에 구현한다. 겹치면 이 절이 §1 「뒤로」 칸과 대기 안건 「생성 조각 잇기」를 이긴다.
> **정본의 갈래**: 값은 config 한 곳(D2-0049) — 이 절은 키 이름과 결정 번호만 적고 값을 옮기지 않는다. 결정 원문은 장부(`docs/plan/rebuild-plan.md` §10).

### 19.1 읽어야 할 결정 — 전수 표(㉠ 2026-11-17 config 주석 grep + 장부 D2-0210~D2-0519 의 mix·혼합 언급 행 대조)

「지금」 칸: **읽음** = 지금 mix 가 파라미터로 받음 · **없음** = 어떤 도구도 읽지 않음 · **레시피** = 실험 격자라 레시피의 대리 갈래 run 이 한 점씩 넘김. 「판 7」 칸 = 읽는 명령과 집행(자세한 규칙은 §19.4).

**A. CPT — 도메인 원문·문답**

| # | 설정 키 | 뜻 | 결정 | 지금 | 판 7 |
|---|---|---|---|---|---|
| A1 | `cpt.budget_tokens` | 본 CPT 예산(미정) | D2-0050·D2-0094 ⑥ | 없음 | blend — 값이면 실현 총 토큰 대조(자동 조정 없음 — Q2-175 ③), null 이면 본 학습 run 거부 〔2026-11-20 → §27(D2-0562)〕 대조·거부를 지움 — 필요 토큰과 적정성 점검표를 내고 사람이 산출 승인으로 확인, 값은 참고값 |
| A2 | `cpt.epochs_max.*` | 원천 그룹별 원문 반복 상한 | D2-0166 ④·D2-0162 ⑤·D2-0165 ⑥·D2-0210 ① | 없음 | blend — 문서마다 원문 등장 수 = 그룹 값, 재셈 |
| A3 | (키 없음 → 제안 `cpt.epochs_group`) | 원천 → 반복 그룹 표 — AI Hub 판결류(형사·행정·019)·115 재결례가 어느 그룹인지 config 에 없음(죄명 예규·경찰 학술지는 `epochs_max.police_docs` 주석에 적혀 있으나 기계가 읽는 표가 아님) | 공백(Q2-175 ②) | — | blend — 표에 없는 도메인 원천은 거부 〔2026-11-20 → §27.4(D2-0563 ①)〕 원소에 `{source, field, equals}` 꼴을 더해 행정규칙 첨부를 따로 그룹으로 |
| A4 | `synth.rephrase_replace_repeat_share.core` | 반복 자리를 재서술로 대신하는 몫(지금 0 — 반복 자리는 원문) | **D2-0511 ①** | 없음 | blend — 0 이면 재서술 입력을 받지 않음(오면 거부). 구현 값은 0 하나(다시 넣는 조건 D2-0511 ② 충족 뒤 판 올림) |
| A5 | `synth.rephrase_epoch_assignment` · `synth.rephrase_min_original_occurrences` | 어느 바퀴를 재서술로 · 문서마다 원문 최소 횟수 | D2-0212 ① | 없음 | blend — 몫 0 에서는 집행할 것 없음(값 검사만 — 원문 최소 횟수 ≤ 반복 상한) |
| A6 | `cpt.instruction_mix_placement` | 원문(조각)이 나올 때마다 그 글의 문답을 바로 뒤에 | D2-0210 ②·D2-0211·D2-0212 ② | 없음 | blend — 구현 값 `every_occurrence`·`anneal_only`(대리 갈래) |
| A7 | `cpt.instruction_mix_per_1k_source_tokens.{main, anneal}` | 붙는 글 1,000 토큰당 문답 토큰(구간별) | D2-0212 ③(잠정) | 없음 | blend — 상한으로 채움, 실현 값 대조 |
| A8 | `cpt.instruction_mix_distinct_per_occurrence` · `cpt.instruction_mix_max_repeats` | 등장마다 다른 문항 · 같은 문항 반복 상한 | D2-0211·Q2-121 ① | 없음 | blend — 고르기 규칙·재셈 |
| A9 | `cpt.instruction_mix_attach_to_rephrase` | 재서술에도 문답 붙임 | D2-0212 ② | 없음 | blend — 재서술 0 이라 집행할 것 없음(값 검사만) |
| A10 | `cpt.instruction_mix_denominator` | 문답 양의 분모 = 붙는 글 토큰 | D2-0212 | 없음 | blend — 구현 값 `attached_text_tokens` 하나 |
| A11 | `cpt.instruction_mix_status` | 문답 값이 잠정인지 | D2-0211·D2-0212 | 없음 | blend — measures 에 그대로 찍음(잠정 값으로 만든 자료임을 산출이 말함) |
| A12 | `cpt.anneal_share` | 학습률 감쇠 구간 = 토큰의 마지막 몫 | 조율자 기본값 · D2-0211 · D2-0212 ③ | 없음 | blend — 구간 나눔(§19.4.1 ⑤), cpt 가 같은 값으로 일정을 짬 |
| A13 | `cpt.instruction_mix_placement_probe` · `cpt.instruction_mix_probe` | 문답 위치·양 탐침 격자 | D2-0211·D2-0212 ③ | 레시피 | 레시피 — 갈래별 덮어쓰기 자리(§19.3 ⑤)로 A6·A7 에 한 점씩 |
| A14 | `synth.domain_doc_qa.cpt_forms_removed` · `cpt_forms_start_share_zero` | CPT 문답에서 뺀 꼴 · 시작 몫 0 인 꼴 | D2-0213 · Q2-122 ① | 없음 | blend — 그 꼴 문항을 붙이지 않음(읽기만 — 생성 키 파일은 고치지 않음). 이 두 목록은 synth·sftgen 꼴 이름이라 qagen 꼴(`application`·`reverse_question` 등)과 이름이 다름 → 꼴 대응표(§19.4.1 ⑧)로 집행. qagen 응용 꼴은 뒤 결정 D2-0464 ②·D2-0465 가 CPT 문답에 열었으므로 「시작 몫 0」에 넣지 않음(뒤 결정이 이김 — 대응표에 근거로 적음, Q2-175 ① 참조) |
| A15 | `cpt.qa_type_caps`(실키 2026-11-17 — D2-0523, 읽는 도구 없음) | 문답 꼴 몫 상한 — 한 꼴·판정 과제와 같은 꼴·구조 2-hop·모델 생성 | D2-0213(장부에만 값) | 없음 | blend — **원천 갈래별 풀 안에서**(규칙 + 생성 두 생산자 합 — 생성 공통 §G1 ④·qagen.md 「유형 몫」·Q2-158 전제와 같음) 상한, 넘으면 덜어냄. 「모델 생성」 상한은 규칙 문답이 없는 갈래(매뉴얼·교재·수사 교재·논문·행정규칙)에서 지킬 수 없음(Q2-175 ① — Q2-121 ⑤ 와 같은 물음) |
| A16 | `synth.qa_share_unit` = items(실키 2026-11-17) | A15 의 셈 단위(건수·토큰) | **D2-0523 — Q2-158 (가) 건수** | 없음 | blend — 건수로 셈(선행 조건 풀림) |
| A17 | 문답 입력 = 재거름 산출 | 법령·행정규칙·매뉴얼은 `qagen-bulk-refilter-*`, 교재·수사 교재·판례·논문은 판 3.7(생성 중 거름) 산출 | **D2-0514 ③** · D2-0516 · D2-0517 | — | blend — 입력 manifest 의 사후 검사 목록에 `qg.answer_shape` 가 없으면 거부(§19.4.4) |
| A18 | 조각 잇기 | 원문 조각 → 그 조각의 문답, 없는 조각은 건너뜀 | D2-0436·D2-0437 ⑦·D2-0438 ② | 없음 | blend — §19.4.1 ③ |
| A19 | 답 꼴 | 「구절만」 대 「구절 + 원문 문장」 | D2-0437 ⑥ | 없음 | blend — 파라미터 `qa_answer_render` ← 제안 키 `cpt.qa_answer_render`(본 학습 값은 Q2-175 ⑤) |
| A20 | `cpt.kci_gate` | 학술논문을 예산에 넣는 조건 | D2-0122 | 없음 | blend — `always` 면 논문 입력이 없을 때 거부 |
| A21 | ~~`cpt.long_doc_ratio`~~(지움 2026-11-17) | 「긴 문서 비율」 | D2-0029 → **D2-0522 Q2-175 ④ 지움** | 없음 | 긴 문서 토큰 몫은 보고(measure)만 |
| A23 | `cpt.precedent_low_relevance_max_share`(실키 2026-11-17) | 경찰 관련성이 낮은 판례(근로복지 산재·세무·특허) 합의 판례 그룹 토큰 몫 상한 0.10(잠정 — 대리 탐침으로 바꿀 수 있음) | **D2-0523 — Q2-008** | 없음 | blend(**M2 가 읽음** — 처분 「읽음」) — 판례 그룹 안에서 상한, 넘으면 해당 문서를 결정적으로 덜어냄. 판정자 = 원천 칸(사건 종류·법원 — 제목 휴리스틱 금지, M2 가 실측해 회차 메모에 적음). measure `mix.precedent_low_relevance_share` |
| A21b | (키 없음 → 제안 `mix.seed`) | 등장·문항·구간·되새김 순서의 결정적 seed(사람 값 아님 — 바꾸면 다른 산출) | 설계 범위 | — | blend·sft·rl — 레시피가 config 키로 배선(리터럴 금지 — §19.3 ③) |
| A22 | 질문 노출 기록 | CPT 문답 ∩ SFT 겹침 허용, 문항별 노출 횟수 기록 | D2-0130 ② (`sft.mix.cpt_qa_overlap`) · D2-0501 ① | 없음 | blend·sft·rl — 노출 장부 파일(§19.5). 노출 열쇠 단위(qagen 조각 레코드의 `unit_key` ↔ trainset 조 `unit_key`)가 같은 문법인지는 M1 첫 일로 확인 |
| A23 | `synth.rephrase_compare_share` | 「전부 대체」 갈래 몫(쉼) | D2-0210 ④ · D2-0511 ① | 레시피(쉼) | 레시피 격자(갈래 쉼 — 재서술 몫 0 인 동안 돌지 않음) |
| A24 | 다양성 미달 재서술 = 원문 반복 취급 | | D2-0469 ① | 없음 | blend — 재서술 몫 0 이라 집행할 것 없음(재서술을 다시 넣는 판에서 규칙화) |

**B. CPT — 되새김(일반 데이터)**

| # | 설정 키 | 뜻 | 결정 | 지금 | 판 7 |
|---|---|---|---|---|---|
| B1 | `cpt.replay_ratio` | 일반 데이터 비율(명목) — 〔2026-11-21 사람 결정 D2-0603 ①〕 본 CPT 기본 **0.0**(옛 0.25) | D2-0029 · D2-0116 ⑨ · **D2-0603 ①** | 없음 | blend — 명목·실현 둘 기록, 실현 = 빈 채널을 뺀 값. 0.0 이면 되새김 몫 없음(명목 총량 = 도메인 — 아래 §19.4.1 ⑥, 되새김 재료 입력이 없어도 돌아야 함 — B2 줄의 배선 확인과 같은 조건) |
| B2 | (주석에만 → 제안 `cpt.replay_ratio_probe`) | ~~탐침 점 넷 + 〔2026-11-21 D2-0579 성공 기준〕 **0.0(「되새김 0」 — 다섯 점)**~~ 〔2026-11-21 사람 결정 D2-0603 ①〕 **0·0.05·0.10·0.25 네 점**(0.15·0.30·0.50 뺌 — D2-0489 [5] 갱신; 본 CPT 값 확정 규칙은 갈래 설계 `docs/design/two-lines-post-training.md` §7.1); 주 모델 크기 파일럿에도 되새김 0 갈래 `experiments.arms.cpt_then_sft_replay0`(시드 하나 — 같은 덮어쓰기 자리, 되새김 몫만큼 도메인이 늘어 반복 상한 안 실현을 점검표가 보임) | **D2-0489 [5]** · D2-0579 | 레시피(키 없음) | 레시피 — 갈래별 덮어쓰기 자리로 B1 에 한 점씩(총량 고정 `experiments.replay_compare_fixed`). 되새김 0 은 되새김 재료 입력 없이도 blend 가 돌아야 함(배선 회차 확인 — 갈래 설계 `docs/design/two-lines-post-training.md` §7.1) |
| B3 | `replay.channel_ratio` | 채널 비율(한국어·영어·수학·코드) | D2-0082 ②·D2-0094 ④ | 없음 | blend |
| B4 | `replay.empty_channel` | 원천 없는 채널 몫은 총량을 줄임 | D2-0116 ⑨ · D2-0103 ① | 없음 | blend — 계획·적격·실현·손실 토큰을 함께 기록(Q2-085 의 일부 — 원천 켜기 `sources.use.*` 와 채널 표의 관계는 「켜기가 꺼진 원천은 입력에 없음 → 그 채널의 적격 토큰이 줄어 기록됨, 1순위 원천이 꺼지면 다음 원천」, `ko_web`·`ko_general` 하위 채널은 이 판에서 나누지 않음) |
| B5 | `replay.genre_caps` | 한국어 되새김 안 장르 상한 | D2-0116 ⑬ | 없음 | blend — 판정자는 원천이 적은 필드만(§19.4.1 ⑥) |
| B6 | `replay.aihub121_council_max_share` | 121 말뭉치 안 회의록 몫 | D2-0080 ⑬ | 없음 | blend |
| B7 | `replay.english_channel.{primary, gutenberg_max_share}` | 영어 채널 구성 | D2-0082 ② · D2-0119 ③ | 없음 | blend |
| B8 | (키 없음 → 제안 `replay.channel_sources`) | 원천 → 채널 표 | 공백(Q2-175 ⑥) | — | blend — 표에 없는 되새김 원천은 거부 |
| B9 | `mix.excluded_sources` | 학습 유입 차단 원천 | D2-0355 · D2-0358 | **읽음**(판 5) | 세 명령 모두 그대로 |

**C. 지시학습(SFT)**

| # | 설정 키 | 뜻 | 결정 | 지금 | 판 7 |
|---|---|---|---|---|---|
| C1 | `sft.general_ratio` | 일반 지시 몫(안전 포함) — 〔판 9〕 `general_ratio + police_share_min ≤ 1` 이어야 함(`params.shares_sum` — §31.2 ⑤, 비교 범위 0.3~0.6 은 Q2-231) | D2-0067 · **D2-0501 ①** · D2-0608 | 없음 | sft — 목표 몫(S_C 는 C6c) |
| C2 | `sft.general_sources` | 일반 지시 원천 — **닫힌 목록** | D2-0501 ① · D2-0504 ① · D2-0505 ③ | 없음 | sft — 목록 밖 일반 원천 레코드가 오면 거부. 도메인도 닫힌 목록(제안 키 `sft.mix.domain_sources`)으로 둠 — 「그 밖 = 도메인」 묵시 기본값을 두지 않음(Q2-176 ⑥) |
| C3 | `sft.general_safety` · `sft.general_safety_sources` | 안전 몫과 그 원천 | D2-0071 ① · D2-0117 ⑨ · D2-0501 ① | 없음 | sft — 목표 몫 |
| C4 | (키 없음 → 제안 `sft.mix.safety_refuse_share`) | 안전 몫 안 거절 : 무해 수행 | D2-0068 ④(장부와 `sft.general_safety` 주석에만 값) | 없음 | sft — Q2-176 ④ |
| C5 | `sft.mix.denominator` | 몫의 분모 = 건수 | D2-0116 ⑩ | 없음 | sft — 구현 값 `records` 하나 |
| C6 | `sft.mix.police_share_min` | ~~도메인 안~~ 경찰 몫 하한 — 사람 저작 먼저 · 〔2026-11-21 사람 결정 D2-0603 ②〕 **0.40 → 0.60**(S — 연구 갈래 B0·B1·2×2 의 혼합) · 〔판 9 — D2-0608(Q2-228 (나))〕 **분모 = 전체 건수**(이름·값 그대로, 뜻만 — §31.2) | **D2-0487 ⑦ · D2-0501 ① · D2-0603 ② · D2-0608** | 없음 | sft — 하한, 모자라면 거부. 몫 규칙 이름 `police_in_domain` → `police`(판 9) |
| C6b | (제안 — 회차 MX-rw) `sft.mix.instruct_start_police_share_min` | C 갈래 혼합 S_C(공식 지시 출발 가벼운 지시학습)의 ~~도메인 안~~ 경찰 몫 하한 — **0.80 이상**(값 = D2-0603 ②) · 〔판 9 — D2-0608〕 **전체 기준**, 읽는 명령 = 새 명령 `sft-instruct-start`(§31.4) | **D2-0603 ② · D2-0608** | 없음 | sft(S_C 갈래 — MX-rw). `sft.mix` 는 이 도구의 소유 접두라 실키는 `[config_reads.leaves]` 에 처분을 더한 회차에만(아니면 모든 mix run 이 `config_key_unread`). S_C 의 그 밖 몫 규칙은 S 와 같음(갈래 설계 §2.6) |
| C6c | (제안 — 판 9 §31.4) `sft.mix.instruct_start_general_ratio` | S_C 의 일반 지시 몫(안전 포함 — `sft.general_ratio` 의 S_C 판). 경찰 ≥ 0.80(전체)이면 0.20 이하 | 없음 — **열린 결정 Q2-230** | 없음 | sft-instruct-start — `pending` 이면 `param_value_missing`. 실키는 MX-rw 구현 커밋에서 처분과 함께 |
| C7 | `sft.mix.police_share_targets` | 경찰 몫으로 세는 몫 이름 | D2-0487 ⑦ | trainset·sftgen 이 이름 목록으로만 읽음 | sft — 판정자 = 레코드 `task.share_tags`. 생산자가 받은 목록과 같은지 대조 |
| C7a | (제안 — 회차 MX) `sft.mix.police_share_extra_targets` | 경찰 몫으로 **더** 세는 몫 이름(기존 C7 목록을 받는 생성·변환 단계를 낡게 하지 않으려고 따로 둔 목록 — 지금 `[casegen]`) | **D2-0557 ②**(Q2-193 닫힘) | 없음 — 실키는 이 판이 잎 표 처분 `read` 를 선언한 뒤(소유 접두 `sft.mix` — `config_key_unread`) | sft — 경찰 판정 = `task.share_tags` ∩ (C7 ∪ C7a) · 두 목록 겹침 0(`params.police_share_lists_disjoint`) · 생산자 기록값 대조에 casegen 파라미터 `police_share_extra` 짝. 설계 `docs/tools/casegen.md` §10.1 |
| C8 | `sft.mix.generated_share_max` | 도메인 안 생성분 상한 | **D2-0501 ① · D2-0504 ②** | 없음 | sft — 상한, 넘으면 덜어냄 |
| C9 | `sft.mix.domain_reading_max` | 도메인 안 문서 독해 상한 | D2-0116 ⑩ | 없음 | sft — 상한. 그 안 행정문서 하위 상한은 C9a. 일반 비율 실험 범위는 `sft.general_ratio` 주석(**D2-0523 — Q2-077 ① 닫힘**, 대리 갈래 점은 실험 계획) |
| C9a | `sft.mix.admin_doc_reading_max`(실키 2026-11-17) | 도메인 독해 안 행정문서 상한(도메인 지시 건수 기준) | **D2-0523 — Q2-077 ②** | 없음 | sft(**M1 이 읽음** — 처분 「읽음」) — 상한, 넘으면 덜어냄. 판정자 = 입력 레코드의 원천 행 이름(행정문서 독해 원천 목록은 M1 이 실제 입력을 세어 회차 메모에 적음 — 제목 휴리스틱 금지) |
| C9b | (주석 제안 `sft.mix.general_source_caps`) | 일반 몫 안 원천별 상한 — Magpie-Ko 상한·045 최대 사용 | **D2-0522 끝 문장(D2-0520 ③)** — 상한 값은 열린 결정 Q2-179 | 없음 | sft(M1) — 값이 정해지기 전에는 주석이라 처분 대상 아님. 정해지면 실키 + 「읽음」 |
| C10 | `sft.mix.news_mrc_share` | 017 뉴스 MRC = 일반 몫 | D2-0116 ⑩ | 없음 | sft — 갈래 배정 |
| C11 | `sft.mix.long_response_max_tokens` | 긴 응답 상한(`pending`) | Q2-088(열림) | 없음 | sft — `pending` 이면 거부, 사람이 명시한 「상한 없음」 값을 받음(Q2-176 ③) |
| C12 | `sft.mix.cpt_qa_overlap` | 겹침 허용 + 노출 횟수 기록 | D2-0130 ② | 없음 | sft — 노출 장부(A22) |
| C13 | `synth.domain_doc_qa.explanatory_max_share` | 생성분 안 설명형 상한 — **최종 집행은 mix** | D2-0153 ④ · **D2-0487 ③** | sftgen 이 계획 단계에서만 | sft — 상한(읽기만 — 생성 키 파일은 고치지 않음) |
| C14 | (키 없음 → 제안 `mix.sft_max_repeats`) | 업샘플 반복 상한(경찰 소관 법령 등) — 「상한 값은 mix 계약」 | D2-0487 ⑦ 주석 · D2-0119 ① | 없음 | sft — Q2-176 ② |
| C15 | (키 없음 → 제안 `mix.sft_total_records`) | 지시학습 총 건수 | 공백 | — | sft — Q2-176 ① |
| C16 | `qa.knowledge_dialog_reference_loss` | 045 참조문은 입력에만, 손실은 전문가 발화만 | D2-0102 ⑦ | 없음 | sft — 생산자 기록값 대조(변환은 trainset 판 2 일반 원천 회차) |
| C17 | 근거 발췌 분량 | 115 쟁점 근거 요약은 분량 합산에서 뺌 | D2-0284 ② | 없음 | sft — `task.evidence_span` 토큰을 뺀 분량을 따로 기록(대기 안건 「판례 분석 원천 근거 요약」을 여기로 흡수) |
| C18 | trainset 산출 읽기 | `sft_jsonl`·`rl_tasks`·`preference_jsonl` 의 `task.family`·`share_tags`·`evidence_span`·`exposure_key` | D2-0489 [1] · trainset.md §15 | 없음 | sft·rl — 입력 타입 |

**D. 강화학습·선호**

| # | 설정 키 | 뜻 | 결정 | 지금 | 판 7 |
|---|---|---|---|---|---|
| D1 | `rl.external_preference.max_share` | 선호 학습 안 외부 쌍 상한(`pending`) — 몫 = 외부 쌍 ÷ **규칙 선호 쌍**(D2-0532 ② — D2-0116 ⑪ 「규칙 파생 쌍 대비」) | Q2-087(열림) · D2-0501 ① · D2-0532 ② | 읽음(rl) | rl — `pending` 이면 외부 쌍을 준 run 거부 |
| D2 | `rl.external_preference.thinking_span_in_loss` | 생각 구간은 학습 신호에서 뺌 | D2-0117 ⑬ | 없음 | rl — 혼합은 구간 표시가 기록에 있는지만 검사, 마스킹은 rl 도구(rl 계약) |
| D3 | 강화학습 과제 몫 | 결정적 과제만 — 과제 목록 키는 rl 계약 회차 | D2-0501 ① · trainset.md §15 「rl」 | — | rl — 판 7 은 합침·검사·노출 기록만, 몫 키가 생기면 판 올림 |
| D4 | `rl.mix.max_tasks_per_exposure_key` | 노출 열쇠(같은 조문·규칙·QA — 과제의 `meta.exposure_key`) 하나에서 나온 강화학습 과제 수 상한 **30**(SFT 는 trainset `per_rule_max` 100 그대로) | D2-0532 ① | 읽음(rl — 2026-11-18) | rl — 넘으면 그 열쇠의 과제를 sha256(`<mix.seed>:<입력 키>␟<id>`) 순 끝에서 덜어냄(장부 `exposure_cap`), null 이면 거부 |

**E. 공통 — 평가 보존·차단·생성물**

| # | 설정 키·결정 | 뜻 | 결정 | 지금 | 판 7 |
|---|---|---|---|---|---|
| E1 | 보존 목록 v0.1 · 최종 차단목록 · 생성 갈래 차단목록 | 학습 재료에서 더해진 보존 단위·평가 문항을 뺌 | D2-0294 · D2-0432 ③ · D2-0446 ② | 판 6 문안(§18) — 구현 대기 | 세 명령 모두 — 본 학습 run 에서는 **필수 역할** |
| E2 | 생성 산출 ∩ 평가 보존 단위 = 0 | 붙이기 전 재검사 | D2-0214 ① | 없음 | blend·sft — types `gen.no_held_out` 소비자 재셈 |
| E3 | 학습 쪽 평가 문항 남은 표시 | 본 mix 에서 빠지는지 확인, 안 빠지면 차단목록에 더함 | D2-0460 ① · D2-0462 | 없음 | 세 명령 — 0 이 아니면 시작 거부 `eval_marked_residual`(혼합은 차단목록을 고치지 않음 — 회복 = pbench 차단목록에 더해 다시 승인) |
| E3b | 생성 갈래 봉인은 본 학습 혼합 전 | 생성 차단목록이 본 혼합 입력 | D2-0448 | — | blend·sft — `blocklist_add` 필수(E1)로 집행 |
| E3c | 학습 쪽 근접 중복은 버림 | 평가 문항과 가까운 학습 문항 | D2-0214 ② | qagen `qg.eval_match`(생성 때) | 혼합은 차단목록 대조로 다시 거름(새 근접 판정은 두지 않음) |
| E4 | 출력 쪽 오염 닮음 표지(`eval_similar`) | 붙이되 셈해 보고 | Q2-157 · D2-0437 | 없음 | blend·sft — 표지별 수 |
| E5 | `mix.title_answer_alert_share` | 제목 열쇠 제외 알림 | D2-0232 | **읽음** | 그대로 |
| E6 | `qa.context_to_cpt` | QA 지문은 CPT 에 넣지 않음 | D2-0061 ④ | **읽음** | 그대로 |
| E7 | `mix.compare_doc_sample_share` · `_seed` | 후보 비교 자료 표집 | D2-0432 ② | **읽음**(compare_mix) | `cpt` 명령 그대로(판 7 의 새 명령은 읽지 않음 — 혼합 소유 목록에서 「`cpt` 전용」으로 선언) |

**F. 지울 키(대체·흡수 — 남아 있으면 「읽지 않는 키」이므로 구현 회차가 지우고 `recipes/police/outdated.toml` 에 규칙을 더함)**: `cpt.instruction_mix_ratio`(D2-0212 로 대체) · `synth.rephrase_replace_repeat_share.with_generated`(D2-0210 ④ 흡수) · `synth.rephrase_k_default`·`synth.rephrase_k_candidates`(옛 「사실당 재서술 수」 — D2-0210 ④ 뒤 양은 `rephrase_replace_repeat_share` 가 정함). 지우는 것은 cf1 시험의 지운 키 선언(`REMOVED_KEYS_SINCE_BASE`)과 같은 회차(test-engineer). `synth.*` 두 키는 생성 키 파일이라 대량 생성이 끝난 뒤.

**G. 혼합이 아닌 것(표에 둔 이유만)**: `replay.ccl_train_allowed`(정제가 읽음 — clean.yaml) · `replay.augmentation_types_allowed`(ingest 가 읽음 — ingest.yaml) — 둘 다 혼합 소유 접두 `replay` 안에 있어 §19.3 의 처분 `elsewhere` 로 선언 · `sources.use.rag_briefing`·`council_minutes` 의 `cpt_subsample`(원천 행이 sources.toml 에 없음 — 원천이 생기면 집행 규칙을 그때) · `screening.*.cpt_tiers`(등급 거름은 앞 단계의 「등록만」이 집행 — 혼합은 입력 등급 칸이 허용 목록 안인지 검사만 하고, 그 칸이 실제로 채워지는지는 구현 회차 전 확인 항목) · 표 위주 문서 비중(D2-0288 ① — 값 없음, 표 표시별 토큰을 measure 로만) · 안전 자료 라벨 출처 비중(D2-0257 ⑩ — 「지금은 모두 사용」, 라벨 출처별 수를 measure 로만) · 질문 틀 겹침(D2-0489·D2-0501 ① — eval·holdout 계약 몫) · 우연 정답률 문턱(trainset 계약 상수).

**셈(㉠ 위 표, 감사 MV17 뒤 다시 셈)**: 행 64(A 25 · B 9 · C 18 · D 3 · E 9). 「지금」 칸 — mix 가 읽음 4(B9·E5·E6·E7) · 다른 도구만 읽음 3(C7 trainset·sftgen 이 이름 목록으로, C13 sftgen 이 계획 단계에서, E3c qagen 이 생성 때) · 레시피 격자 3(A13·A23·B2) · **집행하는 도구 없음 54**(「—」 7 과 판 6 문안만 있는 E1 포함). 그 가운데 config 에 실키가 없는 공백 8(A3·A15·A21b·B8·C4·C14·C15, 주석 제안뿐인 A16 — 그 밖 C2 의 도메인 목록 제안).

### 19.2 명령 · 입력 · 출력

- **`cpt`·`count` 는 그대로(동결)** — 후보 비교 자료(`compare_mix`)·토큰 셈(`token_census`)의 산출을 「끝남」으로 지키려고 출력 규칙을 바꾸지 않는다(판 7 `[compat] compatible_from = 5, commands = ["cpt", "count"]`). `cpt` 는 「원문만·문서 표집」 비교·배선 자료 전용으로 남는다 — **본 학습 흐름에서 학습 도구 cpt 가 받는 binidx 는 `blend` 산출만**(레시피 시험 — test-engineer).
- **`blend`(새, 본 학습 CPT)** → `binidx`(판 7 — 구간 둘, §19.8).

| 역할 | 타입 | 필수 | 뜻 |
|---|---|---|---|
| `corpus` | clean_text_jsonl, 여럿, carries, train | 예 | 도메인·되새김 정제 문서(원천 배정은 §19.4.1 ①) |
| `marks` | clean_marks | 정제 판 2 면 예 | 판 3(H20 D) 그대로 |
| `chunks` | source_chunks, 여럿 | 문답을 받으면 예 | 조각 잇기 열쇠 — 문답 입력의 조상 조각 산출과 같은 content_id |
| `qa` | synthetic_jsonl, 여럿, carries, train | 아니오 | qagen 산출(재거름·판 3.7 — A17). `synthetic_sft_jsonl`·`sft_jsonl` 은 거부 |
| `derived` | training_jsonl, 여럿, carries, train | 아니오 | 규칙 문답(지금 생산자 derive 동결 · 다음 trainset 판 2 `cpt` — 그때 타입을 바꾸는 판 올림). 지시학습 타입은 거부. **→ blend 는 이 역할 대신 새 역할 `rule_qa`(trainset 판 2 `cpt_qa_jsonl` — §23, 2026-11-18 문안)를 받고, 이 역할은 동결 `cpt` 전용으로 좁힘** |
| `rephrase` | synthetic_text_jsonl, 여럿 | 아니오 | 재서술 — 몫 0 인 동안 주면 거부(A4) |
| `registry` · `registry_v01` | id_registry | 예 · **예** | §18 — 본 학습은 v0.1 필수 |
| `blocklist` · `blocklist_add` | blocklist · blocklist 여럿 | 예 · **예** | §18 |
| `tokenizer` | tokenizer_line | 예 | 그대로 |

- **`sft`(새)** → `mixed_training_jsonl`(§19.8). 입력: `human`(sft_jsonl 여럿 — trainset, 일반·안전 원천 변환분도 여기) · `generated`(synthetic_sft_jsonl 여럿 — sftgen) · `registry`·`registry_v01`·`blocklist`·`blocklist_add` · `tokenizer`(긴 응답 토큰 셈). 생산자가 같은 역할 이름(`sft`·`pref`)을 쓰는 것과 겹치지 않게 소비 역할 이름은 위와 같이 둔다(spine 이 역할 이름을 파라미터 이름으로 씀).
- **`rl`(새)** → `mixed_rl_tasks` + `mixed_preference_jsonl`. 입력: `tasks`(rl_tasks 여럿) · `pairs`(preference_jsonl 여럿 — trainset 규칙 쌍) · `pairs_external`(preference_jsonl 여럿, 선택 — 외부 쌍 변환기는 아직 없음) · `verifier`(검증기 묶음 — 과제의 검증기가 묶음에 있는지 재확인) · 보존·차단 넷.
- **선언 정리**(감사 MV25): 지금 명령 제한 없는 기존 consumes 에 명령 목록을 붙인다 — `corpus`·`marks` = `["cpt", "count", "blend"]`, `derived`·`blocklist` = `["cpt", "blend"]`(sft·rl 의 차단목록은 각자 다시 선언), `tokenizer` = `["cpt", "count", "blend", "sft"]`, `registry` 는 모든 명령. 산출 역할 이름: blend `binidx`(cpt 와 같은 역할·타입, parents 에 `chunks`·`qa`·`rephrase`·`registry_v01`·`blocklist_add` 더함) · sft `mixed` · rl `tasks_mixed`·`pairs_mixed`. 레시피 산출 이름은 배선 회차에서 기존 `cpt` 산출 이름과 겹치지 않게.

### 19.3 설정 읽기 장치 — 「설정에 있는데 읽지 않은 혼합 키」가 있으면 시작 거부

1. **선언**(tool.toml 새 절 `[config_reads]`, 구현 회차 M1): 혼합이 맡은 설정 자리(`owned` — 접두 목록: `mix`·`replay`·`sft.mix`·`sft.general_*`·`cpt.replay_ratio*`·`cpt.epochs_*`·`cpt.instruction_mix_*`·`cpt.anneal_share`·`cpt.budget_tokens`·`cpt.kci_gate`·`cpt.precedent_low_relevance_*`·`cpt.qa_type_caps`·`cpt.qa_answer_render`·`synth.rephrase_*`·`synth.qa_share_unit`·`synth.domain_doc_qa.cpt_forms_*`·`synth.domain_doc_qa.explanatory_max_share`·`rl.external_preference`·`qa.context_to_cpt`·`qa.knowledge_dialog_reference_loss`·`experiments.arm_params`)와 그 안 **잎 키마다** 처분 하나:
   - `read = "<명령>:<파라미터>"` — 읽어 집행
   - `grid = "<격자 설명>"` — 실험 격자(A13·A23·B2), 갈래 run 이 덮어쓰기 자리(⑤)로 한 점씩
   - `other = "<명령>"` — mix 의 다른 명령 전용(E7)
   - `elsewhere = "<도구>"` — 혼합 접두 안에 있으나 다른 도구가 읽음(`replay.ccl_train_allowed` = prep · `replay.augmentation_types_allowed` = ingest — 표 G)
   처분 없는 잎은 없다. 지울 키(표 F)는 처분을 주지 않고 config 에서 지운다.
2. **실행 때 검사**(precheck `config.owned_keys_read` — blend·sft·rl): 레시피가 혼합 소유 부분 트리를 **통째로** 넘기는 보기 파라미터(`cfg_mix ← mix`, `cfg_replay ← replay`, `cfg_sft ← sft`, `cfg_cpt ← cpt`, `cfg_synth ← synth`, `cfg_rl ← rl`, `cfg_qa ← qa`, `cfg_experiments ← experiments`)를 받는다 — 모두 `cache_ignore`(실행 열쇠·정체성 밖, logs 의 `params_ignored` 에만 — spine.md run_key 「params 에서 cache_ignore 를 뺀 것」, manifest 가 본문에 남은 cache_ignore 키를 거부). 그 안에서 `owned` 접두에 드는 잎을 펼쳐
   - 처분이 없는 잎 → **`config_key_unread`**(시작 거부)
   - `read` 잎의 보기 값 ≠ 받은 파라미터 값 → **`config_value_mismatch`**(레시피가 다른 키·리터럴을 배선한 경우). 단 갈래 run(⑤)의 덮어쓰기 자리는 이 대조에서 그 갈래 값을 씀
   - `read` 잎인데 값이 `pending`·null 이고 규칙이 값을 요구 → **`param_value_missing`**(기본값으로 대신하지 않음)
   부분 트리를 cache_ignore 로 넘기므로 혼합과 무관한 cpt 학습 값(학습률 등)이 바뀌어도 혼합 산출이 낡지 않는다. 읽는 값 자체는 개별 파라미터로 받아 실행 열쇠에 든다.
3. **정적 시험**(test-engineer — 계약 시험): ① 합친 config 의 `owned` 잎 ⊆ `[config_reads]` 처분 ② `read` 파라미터가 `[parameters]` 에 있음 ③ 레시피의 blend·sft·rl run 이 모든 `read` 를 바로 그 키로(갈래 run 은 ⑤ 의 자리로) `params_from_config` 배선하고 보기 파라미터 여덟을 넘김 — 리터럴 파라미터 없음.
4. **「이미 끝난 run 뒤에 새 키가 생긴」 경우**(감사 MV3): 보기가 cache_ignore 라 실행 열쇠만으로는 「낡음」이 나지 않는다. 그래도 새는 길이 없는 이유 — ㉮ config.local.yaml 에는 config.yaml 에 없는 키를 적을 수 없음(spine 오류 `config_unknown_key` — spine.md 오류 표) ㉯ config.yaml(저장소)에 소유 접두 키가 더해지면 ③ ① 이 처분 없는 잎으로 시험에서 실패 ㉰ 처분을 더하려면 tool.toml·코드가 바뀌어 도구 소스 지문이 바뀌므로 모든 혼합 run 이 「낡음」. 남는 틈(시험을 돌리지 않고 config.yaml 만 고친 사본)은 권고로 spine 안건에 올림: tool.toml 에 「잎 경로 집합만 실행 열쇠에 넣는 파라미터」 표시(값은 넣지 않음) — spine 계약 회차.
5. **갈래 덮어쓰기 자리**(감사 MV2): 대리 갈래 run 은 레시피에 리터럴을 둘 수 없으므로 갈래마다 config 잎 `experiments.arm_params.<갈래>.<파라미터>`(제안 — 그 갈래의 격자 점·`total_tokens_fixed`·`repeat_override`)를 두고, run 은 그 잎을 파라미터로 배선하며 파라미터 `arm`(갈래 이름 — 실행 열쇠 안)을 넘긴다. precheck: 덮어쓴 파라미터 ⊆ 그 갈래의 `experiments.arm_changes.<갈래>.changes` 가 허락하는 요인의 파라미터(요인 → 파라미터 표는 계약 표로 M2 에), 덮어쓴 값 ∈ 해당 격자 키 값(격자가 있는 경우). 선언 밖 차이 → `arm_override_not_declared`. 이로써 `experiments.arm_changes` 주석의 「갈래를 돌리는 도구가 생기면 선언 밖 차이를 거부」가 혼합에서 집행된다.
6. **생산자 기록값 대조**(precheck `inputs.producer_config_same`): 입력 산출의 resolved_config 에 같은 뜻의 값이 있으면 이 실행 값과 같아야 함 — trainset·sftgen 의 몫 이름 목록 ↔ `sft.mix.police_share_targets`, (trainset 판 2) 045 참조문 처리 ↔ `qa.knowledge_dialog_reference_loss`, sftgen 의 설명형 상한 ↔ `synth.domain_doc_qa.explanatory_max_share`. 다르면 `producer_config_mismatch`.

### 19.4 집행 규칙

#### 19.4.1 `blend`(본 학습 CPT)

1. **원천 배정**: `mix.excluded_sources` 와 문서 거름(제외 라벨·doc_role·보존 단위 — 판 1~6 규칙)을 먼저 적용한 뒤 **남은 문서가 하나라도 있는 원천에만**(지문 문서만 있는 원천 — census 에서 토큰 0 인 원천 — 은 배정 검사 밖), 도메인 = `cpt.epochs_group` 의 그룹, 되새김 = `replay.channel_sources` 의 채널. 둘 다 없거나 둘 다 있으면 `source_unassigned`(조용히 넣거나 빼지 않음).
2. **등장 계획**: 도메인 문서는 그룹의 반복 상한만큼 **원문으로** 등장(재서술 몫 0 — A4). 등장마다 따로 된 문서로 쓴다(등장마다 붙는 문답이 다르므로 — 판 5 까지의 「문서 한 번 + 무게」와 다름).
3. **조각 잇기**(D2-0438 ②·D2-0437 ⑦): 문답이 있는 원천의 문서는 조각 순서대로 「원문 조각 → 그 조각에 붙일 문답」. 문답 없는 조각은 원문만, 순서는 지킴. 조각을 이은 글 = 문서의 학습 쪽 보기 글(`chunk.cover` 와 같은 사실 — 다르면 거부). 문서 머리 BOS·끝 EOS 는 문서마다 한 번(판 5 규칙 — 조각마다 넣지 않음).
   - **생성 문답**(`qa`): 레코드의 `gen.unit_id`·`gen.chunk_sha256` 이 받은 조각과 맞지 않으면 붙이지 않고 사유별로 셈.
   - **규칙 문답**(`derived` — 지금 derive 의 법령·판례 학습 과제, 조각 칸이 없음 — 감사 MV5): `(meta.source_doc_id, meta.unit_key)` 로 잇는다. 그 단위 글이 정제 문서에서 끝나는 자리(생산자 계약의 unit_key 문법으로 찾음 — 법령은 조, 판례는 문서 전체)를 담은 조각 뒤에 붙이고, 문서 전체 단위·자리를 못 찾은 것은 문서 끝 조각 뒤에 붙여 `rule_qa_doc_end` 로 셈. **〔2026-11-18 → §23〕 blend 는 `derived` 를 받지 않고 `rule_qa` 의 `attach{chunk_id, chunk_sha256}` 로 잇는다 — 이 unit_key 잇기는 구현 회차가 blend 에서 지움**(`derived` 를 받는 동결 `cpt` 는 조각을 잇지 않으므로 남길 자리가 없음).
4. **문답 고르기**: 조각의 풀 = 그 조각에 이어진 생성·규칙 문답 − 빼는 꼴(A14 — 대응표 ⑧) − 차단·보존 적중. **같은 사실이 두 생산자에서 오면 생성 쪽을 버림** — 열쇠 = `(원천 문서 id, norm-1(정답 문자열))`(qagen 의 「덮음」 판정과 같은 열쇠 — qagen.md §4 「덮음 빼기」; 규칙 문답에 답 구간 좌표가 없으므로 구간이 아니라 정답 문자열). 〔2026-11-20 사람 결정 D2-0578 ② — §30: 열쇠가 같고 **근거 문장까지 같을 때만**(생성 `meta.gen.answer.sentence` 와 규칙 `qa.evidence.text` 가 norm-1 뒤 서로 포함) 같은 사실로 지움. 열쇠만 같은 것은 남기고 셈〕 양 = 그 등장의 구간 값(A7) × 조각 토큰 ÷ 1,000 을 넘지 않는 데까지, 문항 순서 = `sha256("<seed>:<조각 id>:<등장 번호>:<문항 id>")` 순(seed = `mix.seed`). 같은 조각의 다음 등장에는 아직 안 쓴 문항 먼저, 다 쓰면 같은 문항을 반복 상한까지(A8). 렌더 = 평문 틀(특수 토큰 없음 — D2-0052, 새 렌더 판 이름과 틀 문구는 구현 회차 golden 으로 고정), 답 꼴 = `qa_answer_render`.
5. **구간**: 등장 목록을 `sha256("<seed>:<문서 id>:<등장 번호>")` 순으로 늘어놓고, 끝에서부터 문답을 포함한 토큰이 전체의 `cpt.anneal_share` 가 되는 첫 자리를 경계로(누적이 단조라 한 자리로 정해짐) 뒤쪽 = 감쇠 구간. 문답 양은 구간 값으로 다시 셈. 되새김은 두 구간에 같은 비율로 나눔. binidx 의 구간 둘(§19.8)로 내고 cpt 가 구간 안에서 시드로 섞는다.
6. **되새김**: 명목 총량 = 도메인 토큰(문답 포함) ÷ (1 − `cpt.replay_ratio`)(〔D2-0603 ①〕 기본 0.0 이면 명목 총량 = 도메인 토큰, 채널 몫·빈 채널 손실 모두 0 — 되새김 재료 입력 없이 돌고 measure 의 되새김 칸은 0 — 〔판 9〕 규칙은 §31.6: 되새김 원천 입력을 주면 `replay_not_allowed`). 채널 몫 = 되새김 명목 × 채널 비율. 원천 없는 채널은 `replay.empty_channel` 대로 버리고 총량을 줄임(계획·적격·실현·손실 기록). 채널 안 문서는 `sha256("<seed>:<문서 id>")` 순으로 앞에서부터. **되새김 문서의 반복은 이 판에서 하지 않는다 — 결정된 적이 없는 새 기준이라 Q2-175 ⑦ 로 올림**(그 전에는 모자라면 `share_unmet`). 장르 상한·회의록 몫·영어 채널 구성(1순위 원천 먼저, 고어체 원천 상한)은 넘는 몫을 순서 끝에서 덜어냄. 장르 판정자는 **원천이 적어 둔 필드만**(029 KDC 분류 등 — ~~판정 표는 구현 회차 전 data-engineer 가 실측해 계약에 붙임~~ → **계약 표 §22**(사람 결정 D2-0528 ③, 2026-11-18), 제목·내용 휴리스틱 금지).
7. 〔2026-11-20 — 이 항목의 예산 대조는 **§27 이 대체**(D2-0562): 예산 null·값과 무관하게 진행하고 필요 토큰·점검표를 냄, 갈래 고정 총량 문장만 남음〕 **예산**(D2-0212 ④ 「늘어난 문답 토큰은 예산 안에서 되새김·반복을 조정해 맞춤」 — 감사 MV11): 이 판은 그 조정을 **혼합이 자동으로 하지 않고** 실현 총 토큰을 `cpt.budget_tokens` ± 허용과 대조만 한다(밖이면 `share_unmet`, 사람이 반복·비율·예산을 고침). 이는 D2-0212 ④ 의 「누가 조정하나」를 바꾸는 일이라 **일탈로 세우고 Q2-175 ③ 에서 사람이 고름**(추천은 그 항목). 예산이 null 이면 본 학습 run 은 `param_value_missing`. 대리·탐침 run 은 갈래 덮어쓰기 `total_tokens_fixed`(§19.3 ⑤ — `experiments.replay_compare_fixed = total_tokens`)로 총량을 고정 — 도메인 쪽이 고정 총량 × (1 − 되새김 비율)을 넘으면 **덮어쓰지 않은 그룹들의** 반복 바퀴를 비례로 뒤에서부터 덜어 맞추고(덮어쓴 그룹은 덜지 않음 — §19.12), 모자라면(늘려야 맞으면) `share_unmet`(반복을 상한 위로 늘리지 않음).
8. **꼴 몫 상한**(A15·A16): **원천 갈래별 풀 안에서**(생성 + 규칙 두 생산자 합) 꼴 갈래별 몫 ≤ 상한. 넘으면 그 갈래의 문항을 순서 끝에서 빼고 **상한 안에서만** 다른 꼴로 다시 채움(결정적 — 바퀴 한도는 구현 회차, 장부 D2-0528 「남은 일 — 꼴 몫 다시 채움」; 지금 구현은 붙인 쓰임 단위로 빼기만 — §21.2 ③), 문답 풀이 있는 갈래가 하나도 못 붙이면 `share_unmet`. 〔2026-11-20 사람 결정 D2-0578 ③ — §30: 꼴·판정 과제 꼴·구조 2-hop 상한은 **정수 눈금 바닥 한 쓰임**(그 갈래의 쓰임 수 t 에서 허용 = max(상한 × t, 1)) — 작은 갈래가 0 까지 무너지지 않음. 모델 생성 몫은 바닥 없음(규칙 문답 없는 갈래의 `share_unmet` 은 그대로)〕 상한을 지킬 수 있는 조건(원천 갈래마다 비판정 규칙 꼴이 넷 이상 — 상한 합)과 갈래별 실현 어림은 `docs/tools/trainset.md` §19.8. **꼴 대응표**(설계 범위 — M2 에 계약 표로 붙임): qagen 꼴 id(`span_question`·`value_question`·`list_question`·`reverse_question`·`application`·…)와 derive 규칙 꼴 id 를 → 「D2-0213 의 유형」·「판정 과제와 같은 꼴」·「구조 2-hop」·「모델 생성」 표지와 synth 꼴 이름(`cpt_forms_*` 대조용)으로 옮김. qagen `application` 은 D2-0464 ②·D2-0465 로 CPT 에 열린 꼴이라 `cpt_forms_start_share_zero` 의 `situation_to_rule` 과 대응시키지 않음(뒤 결정이 이김 — 표에 근거 적음).

#### 19.4.2 `sft`

1. **갈래**(닫힌 목록 셋 — 묵시 기본값 없음): 일반 = `meta.source` ∈ `sft.general_sources`(017 은 `news_mrc_share` 로 일반) · 안전 = ∈ `sft.general_safety_sources` · 도메인 = ∈ 제안 키 `sft.mix.domain_sources`(Q2-176 ⑥). 셋 어디에도 없으면 `source_not_in_list`. 생성 = 입력 타입 `synthetic_sft_jsonl`. 경찰 = `task.share_tags` ∩ `police_share_targets` ≠ ∅. 독해 = `task.family = reading`(갈래 목록 합침 — trainset `{norm, case, reading, interpretation, label, calc}` ∪ sftgen `{regulation, knowledge}`, 독해는 `reading` 하나). 설명형 = 생성분 가운데 `task.form = explanatory`.
2. **총 건수와 순서**(결정적): 총 건수 N = `mix.sft_total_records`(Q2-176 ①). 안전 → 일반(안전 제외) → 도메인 순으로 목표 몫을 채우고, 도메인 안에서는 **경찰 몫을 사람 저작(trainset)으로 먼저**(〔판 9 — D2-0608〕 경찰 하한의 분모 = 총 건수 — §31.2), 모자라는 만큼 생성 경찰(D2-0501 ①) → 나머지. 상한(생성분·독해·생성 안 설명형)을 넘으면 넘은 쪽을 `sha256("<seed>:<레코드 id>")` 순 끝에서 덜어냄(measure `dropped_by_cap`). 하한·목표가 허용 밖으로 모자라면 반복을 `mix.sft_max_repeats` 안에서만 쓰고, 그래도 모자라면 `share_unmet`.
   - **일탈 표시(감사 MV10)**: config `sft.mix.police_share_min` 주석의 「반복 상한은 그대로, 모자라면 비율을 낮춤」(D2-0487 ⑦)을 이 문안은 「혼합이 거부하고 사람이 값을 낮춤」으로 집행한다 — 「누가 낮추나」를 정하는 일이라 Q2-176 ⑤ 로 올림(자동으로 낮추는 안을 고르면 혼합은 재료가 허락하는 최대 경찰 몫으로 낮추고 명목·실현을 기록).
3. **긴 응답**(C11): 값이면 응답 토큰(입력 tokenizer)이 상한을 넘는 레코드를 빼고 셈. `pending` 이면 `param_value_missing`. 사람이 「상한 없음」을 명시하는 새 값을 받는다(Q2-176 ③).
4. **분량 기록**: `task.evidence_span` 토큰을 뺀 응답 토큰 합을 따로(C17 — 몫은 건수라 계산에 안 씀).
5. 출력 레코드 = 입력 레코드 그대로 + `meta.mix`(§19.8). 렌더(채팅 틀)·손실 마스크는 학습 도구 sft 몫 — 혼합은 틀을 입히지 않는다.

#### 19.4.3 `rl`

과제·선호 쌍을 합치고 보존·차단을 다시 거른 뒤 노출 장부를 쓴다. 외부 선호 쌍 몫 ≤ `rl.external_preference.max_share` — **몫 = 외부 쌍 수 ÷ 규칙 선호 쌍 수**(사람 결정 D2-0532 ② — D2-0116 ⑪·config 주석 「규칙 파생 쌍 대비」; 2026-11-18 이전 문안의 「외부 ÷ 전체」를 고침, 더 보수적), 넘으면 sha256(`<mix.seed>:<입력 키>␟<id>`) 순 끝에서 덜어냄(`pending` 이면 `pairs_external` 을 준 run 은 `param_value_missing`, 주지 않은 run 은 몫 0 으로 기록). **노출 열쇠당 과제 상한**(D2-0532 ①): 같은 `meta.exposure_key` 에서 나온 과제가 `rl.mix.max_tasks_per_exposure_key` 를 넘으면 그 열쇠의 과제를 같은 순서 끝에서 덜어냄(장부 사유 `exposure_cap`, measure `mix.shares.tasks_per_exposure_key` — 사후 검사가 산출에서 열쇠당 최댓값을 다시 셈). 과제 몫 키는 rl 계약 회차가 정함 — 판 7 은 몫을 정하지 않고 과제 갈래별 수를 measure 로만. **혼합은 검증기를 실행하지 않는다**(감사 MV7): 과제의 `(verifier_ref, verifier_sha256)` 가 받은 `verifier` 묶음에 있는지만 대조하고, 정답 통과(`reward.gold_passes`)는 입력 생산자가 이미 본 사실(입력 manifest 검사 기록)을 확인 — 다시 돌리는 일은 소비자 rl 몫(§19.8).

#### 19.4.4 공통(세 명령)

- **판 6(§18) 규칙 그대로**, 다만 본 학습 명령에서는 `registry_v01`·`blocklist_add` 가 필수 역할(생성 갈래 봉인이 본 혼합보다 먼저 — D2-0448).
- **입력 타입이 주던 보증을 소비자로서 다시 확인**(감사 MV6): `split.no_registered_units`·`split.no_registered_docs`·`split.no_registered_records`·`split.no_blocklist_hit`·`record.lineage`(sft_jsonl·rl_tasks·preference_jsonl), `gen.unit_lineage`·`gen.no_held_out`·`gen.single_model`(synthetic_jsonl·synthetic_sft_jsonl·synthetic_text_jsonl) — 생산자 measure 를 믿지 않고 독립으로 셈(E2 포함).
- **재거름 산출만**(A17 — 감사 MV4 로 판정자 바꿈): `qa` 입력의 measures 에 `qagen.answer_shape` 가 있고 `checked` 가 null 이 아님(판 3.7 이상 qagen 이 사후 정답 검사를 실제로 돌린 산출 — ㉠ 승인된 `output/qagen/qagen-bulk-refilter-law.qwen3-5-122b-a10b/88afc2627b42` measures 에 `qagen.answer_shape{checked, dropped, by_rule, first_rule}` 있음, manifest·`qagen.checks` 목록에는 `qg.answer_shape` 이름이 없음). 아니면 `input_not_refiltered`(이름이 아니라 기록으로 판정 — 같은 이름의 옛 판을 막음).
- **규칙 문답 보증**〔2026-11-18 — §23〕: blend 의 `rule_qa`(cpt_qa_jsonl)는 `split.no_registered_units`·`split.no_registered_docs`·`split.no_blocklist_hit`·`record.lineage`·`cptqa.attach_lineage`·`cptqa.evidence_in_parent` 를 소비자로서 다시 셈.
- **지시학습 타입 막음**(trainset.md §1.3 ④·§15 ③): blend 의 `qa`·~~`derived`~~ `rule_qa`(§23) 와 **동결된 `cpt` 명령의 `derived`** 에 `sft_jsonl`·`synthetic_sft_jsonl`·`mixed_training_jsonl` 이 오면 `input_invalid`(trainset 계약 제안과 같은 오류 이름 — 검사 `inputs.instruction_types_excluded`). `cpt` 명령에 이 검사를 더하는 것은 정상 입력의 산출을 바꾸지 않음(거부만 늘어남) — `[compat]` 유지.
- **평가 문항 남은 표시**(E3 — 0 이 아니면 거부)·**닮음 표지 셈**(E4)·**노출 장부**(A22).

### 19.5 measures — 명목과 실현을 나란히

- **`mix.shares`**(세 명령 공통 꼴): `{<규칙>: {key, kind: cap | min | target, nominal, realized, tolerance, basis: records | tokens | items, numerator, denominator, ok}}` — `nominal` 은 받은 설정값 그대로, `realized` 는 산출을 센 값. 규칙 이름: blend `replay`·`channel.<채널>`·`genre.<장르>`·`council`·`gutenberg`·`qa_per_1k.<구간>`·`qa_type.<갈래>`·`anneal_tokens`·`budget`(〔§27 — 갈래 run 의 `total_fixed` 로 바뀜, 본 학습 run 에는 없음〕) / sft `general`·`safety`·`safety_refuse`·`police_in_domain`(〔판 9〕 `police` — 분모 총 건수, §31.2)·`generated_in_domain`·`reading_in_domain`·`explanatory_in_generated` / rl `external_pairs`(쌍 — 외부 ÷ 규칙 쌍)·`tasks_per_exposure_key`(과제 — 열쇠당 과제 수 최댓값, 분모 null).
- blend: `mix.domain_epochs{<그룹>: {cap, docs, occurrences}}` · `mix.qa_attach{<구간>: {pool_short_chunks, repeats{1: n, 2: n, …}, unmatched_by_reason}}` · `mix.replay_plan{<채널>: {planned, eligible, realized, lost}}`(Q2-085) · `mix.instruction_mix_status`(A11 그대로) · `mix.rephrase{share, records: 0}`.
- sft: `mix.sft_buckets{<갈래>: {records, repeated}}` · `mix.dropped_by_cap{<규칙>: n}` · `mix.long_response{max_tokens, dropped}` · `mix.evidence_tokens`.
- 공통: `mix.config_reads{read, grid, other, unread: 0}` · `mix.exposure{keys, max_count, hist}` · `mix.eval_marked_residual` · `mix.eval_similar{<표지>: n}` · §18 의 `mix.v01`·`mix.blocklist_dropped_by_source`.
- **노출 장부 파일** `exposure.jsonl.zst`(산출 안 — 정체성 안): 줄마다 `{exposure_key, count, by_channel{cpt_qa | sft | rl | pref}}`. 열쇠 꼴은 trainset 과 같게(QA 과제 `qa:<qa_id>`, 그 밖 `<source_doc_id>#<unit_key 또는 ''>` — qagen 문답은 뒤 꼴). CPT·SFT 사이 합산은 혼합이 하지 않는다 — 두 산출의 장부를 읽는 보고 쪽(eval 「같은 조문·사건을 학습에서 봤나」 표지)이 합친다(뒤 단계가 앞 단계를 낡게 하지 않음).

### 19.6 실현 몫 검사와 허용 오차

- **계획 때**(쓰기 전): 규칙마다 실현 값을 미리 셈 → 상한은 넘으면 덜어냄, 하한·목표·예산(〔§27 — blend 본 학습 run 은 예산 대조 없음, 갈래 고정 총량만〕)이 허용 밖이면 **`share_unmet`**(시작 거부 — 끝 코드 2, 사람이 값이나 재료를 고칠 일이라 「도구 결함」이 아님).
- **사후 검사**(쓴 뒤): **`mix.shares_recount`** — 산출 파일만 읽어 `mix.shares` 의 실현 값을 독립으로 다시 세고 계획 값과 같은지(다르면 결함 — `postcheck_failed`). 함께 `mix.epochs_recount`(문서별 원문 등장 ≤ 상한) · `mix.qa_attach_recount`(문항 반복 ≤ 상한, 붙은 조각이 맞음) · `mix.exposure_closure`(노출 장부 합 = 산출 레코드·문답 수).
- **허용 오차**: 사람 값 `mix.share_tolerance`(Q2-177). 상한은 오차 없이(넘으면 실패), 하한·목표·예산에만 오차를 씀.

### 19.7 precheck · 오류(더함)

- precheck: `config.owned_keys_read` · `params.arm_overrides`(§19.3 ⑤) · `inputs.rule_qa_chunks_same`(§23 ② — 2026-11-18) · `inputs.eval_marked_residual`(E3) · `inputs.producer_config_same` · `inputs.refiltered` · `inputs.instruction_types_excluded` · `inputs.sources_assigned` · `inputs.gen_no_held_out` · `inputs.chunk_lineage`(types `gen.unit_lineage`) · `params.values_present` + §18 셋.
- 오류(새 — recovery 는 사용자 문구):

| 이름 | class · exit | recovery |
|---|---|---|
| `config_key_unread` | config · 2 | 「설정 `<키>` 는 혼합 단계가 맡은 자리인데 이 판의 mix 가 읽지 않습니다. 그대로 두면 값이 학습 자료에 반영되지 않으므로 시작하지 않습니다. 오타면 config.local.yaml 에서 고치고, 새로 정한 값이면 mix 계약(docs/tools/mix.md §19.1)에 읽는 자리를 먼저 더해야 합니다」 |
| `config_value_mismatch` | config · 2 | 「레시피가 `<파라미터>` 에 설정 `<키>` 와 다른 값을 넘겼습니다(설정 <값> · 받은 값 <값>). recipe.yaml 의 그 단계가 설정 키를 그대로 가리키게 고칩니다」 |
| `param_value_missing` | config · 2 | 「설정 `<키>` 가 아직 정해지지 않았습니다(<값>). 이 값은 사람이 정하는 기준이라 기본값으로 대신하지 않습니다. 정해진 값을 메시지의 설정 키에 적고(파일 정본 = recipes/police/config/ 아래 그 키가 있는 yaml 의 그 줄 — 커밋, 기관 값만 따로 두려면 config.local.yaml) 다시 실행합니다. 총 건수 설정 키 `mix.sft_total_records` 가 null 이면 따로 정할 물음이 없습니다 — 이 실행이 보고한 「반복 없이」 최대를 recipes/police/config/mix.yaml 의 그 줄에 적고 다시 돌립니다(사람 결정 D2-0826 ①)」 〔2026-11-30 정본 tool.toml 과 맞춤 — ux D2-0845 1-2·1-4: 옛 문구 「open.md 의 해당 물음을 정한 뒤 config.local.yaml 에」는 닫힌 물음(Q2-176)을 가리켜 낡음〕 |
| `share_unmet` | input · 2 | 「<규칙> 몫이 설정과 맞지 않습니다 — 설정 <명목>, 지금 재료로 <실현>(허용 ±<오차>). 재료가 모자라면 앞 단계 산출을 더하거나, 사람이 config.local.yaml 에서 그 값을 바꿉니다. 혼합은 비율을 스스로 바꾸지 않습니다」 |
| `source_unassigned` | config · 2 | 「원천 `<원천>` 이 도메인 반복 그룹(`cpt.epochs_group`)에도 되새김 채널(`replay.channel_sources`)에도 없거나 둘 다에 있습니다. 한 곳에만 적고 다시 실행합니다」 |
| `source_not_in_list` | config · 2 | 「원천 `<원천>` 의 지시학습 레코드가 일반 지시 원천 목록(`sft.general_sources`) 밖입니다. 목록은 닫힌 목록이라 넣지 않습니다 — 레시피 입력에서 빼거나, 넣기로 했다면 사람 결정으로 목록에 더합니다」 |
| `input_not_refiltered` | input · 2 | 「문답 입력 `<이름>` 이 사후 정답 검사(재거름)를 거치지 않은 산출입니다. 재거름 산출(`qagen-bulk-refilter-<원천>`) 또는 판 3.7 이상 산출을 승인해 입력으로 씁니다」 |
| `input_invalid`(기존 이름 — 지시학습 타입 막음에 씀) | input · 2 | 「`<이름>` 은 지시학습 레코드라 사전학습 문답 자리에 넣을 수 없습니다. 지시학습 자료는 sft 혼합 단계 입력으로 옮깁니다」 |
| `arm_override_not_declared` | config · 2 | 「갈래 `<갈래>` 가 `<파라미터>` 를 바꾸는데 실험 선언(`experiments.arm_changes.<갈래>`)에 그 요인이 없습니다. 선언 밖 차이는 비교를 망가뜨리므로 시작하지 않습니다 — 선언을 고치거나 덮어쓰기를 지웁니다」 |
| `eval_marked_residual` | input · 2 | 「학습 쪽 입력에 평가 문항 표시가 남은 기록 <수> 건이 있습니다. 혼합은 차단목록을 고치지 않습니다 — 그 문항을 평가 문항 차단목록(pbench)에 더해 다시 승인한 뒤 실행합니다(D2-0460 ①)」 |
| `producer_config_mismatch` | input · 2 | 「입력 `<이름>` 을 만들 때의 설정 `<키>`(<값>)가 지금 설정(<값>)과 다릅니다. 앞 단계를 지금 설정으로 다시 만들거나, 설정을 되돌립니다」 |
| `rephrase_not_allowed` | config · 2 | 「재서술 몫이 0 인데 재서술 입력 `<이름>` 이 들어왔습니다(D2-0511). 레시피에서 그 입력을 뺍니다」 |

### 19.8 타입 — types.toml 제안(구현 회차에 test-engineer 와 함께 옮김 — record 문자열은 시험 오라클이 파싱하므로 이 회차에 쓰지 않음)

- `mixed_training_jsonl`(자리표시를 채움 — 감사 MV6): **`is_a` 를 두지 않는 뿌리 타입**(training_jsonl 의 자식이면 spine 타입 호환이 blend·`cpt` 의 `derived` 자리로 통과시킴). record = training_jsonl 의 칸 + 입력의 `meta.task`·`meta.context`·`exposure_key` 그대로 + `meta.mix{bucket: domain | general | safety, police, generated, reading, repeat, input}`. checks: `layout.records_shards`·`jsonl.parse_utf8`·`record.required_fields`·`record.id_unique`·`record.order_by_id`·`text.nfc`·`messages.roles`·`mixrec.fields`. requires(입력이 주던 보증을 떨구지 않음): `split.no_registered_units`·`split.no_registered_docs`·`split.no_registered_records`·`split.no_blocklist_hit`·`record.lineage`·`gen.no_held_out`(생성분 레코드)·`mix.shares_recount`(소비자 sft 가 manifest `mix.shares` 가 모두 ok 인지 봄).
- `mixed_rl_tasks`(감사 MV7): **뿌리 타입**(rl_tasks 의 자식이면 생산자가 검증기를 다시 돌리는 `reward.gold_passes` 를 물려받음). record = rl_tasks 칸 + `meta.mix{bucket, repeat, input}`. checks = rl_tasks 의 checks + `mixrec.fields`. requires = `split.*` 넷·`record.lineage`·`reward.verifier_in_bundle`(혼합이 sha 대조로 확인)·`mix.shares_recount` — `reward.gold_passes` 는 소비자 rl 이 자기 precheck 에서 돌림(rl 계약 안건).
- `mixed_preference_jsonl`: 뿌리 타입, preference_jsonl 칸 + `meta.mix`, requires = preference_jsonl 의 requires + `mix.shares_recount`.
- `binidx`(판 7 이 넓힘): `blend.json` 에 `phases[{name: main | anneal, token_share, datasets[…]}]`(없으면 한 구간 — 판 5 산출 그대로 읽힘), `docs.jsonl.zst` 줄에 `{phase, occurrence, qa_ids[]}` 선택 칸. 새 검사 `binidx.phases`(구간 토큰 몫 합 = 1, 감쇠 구간 몫 = blend 의 anneal 값 ± 1 문서). **소비자 cpt 가 구간을 읽어야 함 — cpt 계약 안건**(§19.11).

### 19.9 판 · 호환 · 레시피 · 새 config 키

- `contract_version` 6(§18) → **7**. `[compat] compatible_from = 5, commands = ["cpt", "count"]`(새 명령은 호환 선언 없음 — 처음 만듦).
- 레시피: 본 학습 run 은 아직 없다. 구현 뒤 배선 회차(조율자)가 `blend_proxy_<갈래>`·`blend_main`·`sft_main`·`rl_main` 을 만든다(기존 run 에는 더하지 않음 — 「낡음」 방지).
- 새 config 실키(구현·배선 회차 — cf1 시험의 새 키 선언 `NEW_KEYS_SINCE_BASE`·지운 키 선언과 같은 회차, test-engineer): `cpt.epochs_group` · `cpt.qa_type_caps` · `cpt.replay_ratio_probe` · `replay.channel_sources` · `mix.share_tolerance` · `mix.sft_total_records` · `mix.sft_max_repeats` · `sft.mix.safety_refuse_share` · `sft.mix.domain_sources` · `cpt.qa_answer_render` · `mix.seed` · `experiments.arm_params.<갈래>.*`(§19.3 ⑤) · `synth.qa_share_unit`(Q2-158) · `experiments.arms.police_docs_repeat_4x` 와 그 짝(§19.12). 지금은 주석 제안만(`recipes/police/config/{cpt,mix,decision}.yaml`).

### 19.10 구현 회차 계획(tool-builder mix + test-engineer 분리 — 이 회차는 코드 없음)

| 회차 | 내용 | 선행 | 어림 |
|---|---|---|---|
| **M0** | 판 6(§18) 구현 — 보존 목록 v0.1·차단목록 받기 | 없음 | 1 실작업일(§18.5) |
| **M1** | 설정 읽기 장치(§19.3 전부 — `[config_reads]`·보기 파라미터·precheck·정적 시험) + **`sft` 명령**(§19.4.2) + `mixed_training_jsonl` 타입 + 노출 장부 + `mix.shares`·`shares_recount` + 지울 키 셋 정리(`outdated.toml`·cf1 선언) | M0 · Q2-176 · Q2-177 · trainset 산출 승인 | 2~3 실작업일 |
| **M2** | **`blend` 명령**(§19.4.1 — 조각 잇기·문답 고르기·구간·되새김 채널·장르·예산 대조·꼴 몫) + binidx 구간 + cpt 의 구간 읽기(cpt 계약 회차가 먼저 — 같은 주) | M1 · Q2-175 · Q2-158 · 장르 판정 표 실측(data-engineer) | 3~4 실작업일 |
| **M3** | **`rl` 명령**(§19.4.3) + `mixed_rl_tasks`·`mixed_preference_jsonl` | M1 · rl 계약 회차 · Q2-087 | 1~2 실작업일 |

- 시험(회차마다, test-engineer): 설정 소유 자리에 모르는 잎을 넣으면 거부(음성 대조) · 상한을 넘는 입력이 결정적으로 덜어짐 · 하한 부족은 거부 · 사후 재셈이 계획을 바꾼 결함을 잡음(일부러 깨뜨림) · `cpt`·`count` 산출 바이트 불변(호환 증거) · 지시학습 타입을 blend 에 주면 거부 · 재거름 기록 없는 문답 입력 거부.
- 각 회차 뒤 표본 실행 → data-engineer 검증 → 사람 보고(파일럿 먼저).

### 19.11 영향받는 도구

- **cpt** — binidx 구간 둘을 읽어 학습률 감쇠 구간과 맞춤(`cpt.anneal_share` 와 같은 경계), 본 학습 흐름에서 `blend` 산출만 받는지 precheck(레시피 시험과 같은 사실) — cpt 계약 회차.
- **trainset** — 일반·안전 원천 변환(판 2 — 지금 없음, `sft` 의 일반 몫이 이것 없이는 `share_unmet`) · 045 참조문 처리 기록 · CPT 규칙 문답 `cpt` 명령(판 2 — Q2-175 ① 과 묶임).
- **sftgen·qagen·chunk** — 변경 없음(산출·resolved_config 를 읽기만). qagen 의 `covered` 지시학습 타입 거부는 기존 qagen 계약 안건 그대로.
- **sft·rl 학습 도구**(미작성) — `mixed_*` 만 받음(config `fixed.sft_rl_inputs` — K3).
- **eval** — 두 노출 장부를 합쳐 문항별 「같은 조문·사건을 학습에서 봤나」 표지(D2-0130 ②) — eval 계약 안건.
- **spine** — 변경 없음(부분 트리 `params_from_config` 는 cpt `schedule: cpt.tiny_wiring` 선례, 객체 파라미터의 `cache_ignore` 는 run_key 규칙 그대로). 구현 회차 1 첫 일로 확인.
- **시험(test-engineer)** — §19.3 ③ 정적 시험, 레시피 시험(본 학습 cpt ← blend), cf1 선언 갱신, **새 최상위 표 `[config_reads]` 를 계약 시험 toolspec 의 허용 표 목록(EXTRA_TABLES)에 더함**(안 하면 「모르는 최상위 표」로 거부 — 감사 MV24).
- **계획 문서(조율자)** — D2-0519 (다) 갈래를 대리 실험 계획(`docs/plan/research-plan.md`)에 반영하는 일과, 이 회차의 설계 범위 결정(§19.3 소유 접두·처분 넷, 되새김 반복 안 함, `share_unmet` 의 뜻·class, 규칙 문답 잇는 열쇠, 뿌리 타입 셋)의 장부 「설계 범위 안의 결정」 행 — contract-designer 는 장부를 쓰지 않음.
- **data-engineer** — 되새김 장르 판정 표(원천 필드) 실측, 채널별 적격 토큰 표.

### 19.12 대리 모델 실험 갈래 — 「매뉴얼·교재 원문 반복 1회 대 4회」(사람 결정 D2-0519 (다), 제안 키만 — 실행하지 않음)

- **왜**: 매뉴얼·교재의 반복 상한이 1회이고(`cpt.epochs_max.police_docs`) 재서술을 뺐기 때문에(D2-0511 ①) 경찰 실무 원문 노출이 「원문 1회 + 문답」뿐이다(D2-0519 ①). 근거 `docs/research/2026-11-16_rephrase-effect-evidence.md` §1·§5.1: 원문 4바퀴 반복은 손실 기준으로 거의 공짜(Muennighoff 2305.16264 — ㉡ 그 문서 경유)이고 이어 학습에서도 약 20번 노출까지 오름(2609.04180 — ㉡ 그 문서 경유). 이 갈래는 D2-0511 ② 의 「재서술을 다시 넣을 조건 — 원문 반복 + 문답 이상의 효과」를 잴 때의 기준점도 된다.
- **갈래**: 대리 B1(`cpt_then_sft`, 대리 크기)과 견줌 · 바꾸는 것 = 매뉴얼·교재·수사 교재의 원문 반복 1 → 4 · 같게 두는 것 = 총 CPT 토큰·SFT 업데이트 · 제안 이름 `police_docs_repeat_4x`(config `decision.yaml` 의 주석 블록).
- **같은 연산량 조건(Q2-178)**: 늘어난 매뉴얼·교재 토큰만큼 무엇을 줄일지가 결과 해석을 가른다. 추천 = 총 토큰·되새김 비율을 같게 두고 **덮어쓰지 않은 도메인 그룹의 반복 바퀴를 비례로 덜어 맞춤**(§19.4.1 ⑦ — 덮어쓴 그룹은 덜지 않음), 그리고 **문답 총량·문항 집합을 두 갈래에서 같게**. 문답을 같게 두려면 그 갈래에서 덮어쓴 그룹의 「붙는 글 1,000 토큰당 문답」(A7, D2-0212 ③)을 반복 배수로 나눈 값으로 덮어쓴다(4회면 4분의 1 — 같은 문항을 네 등장에 나눠 붙임). 이것은 그 갈래에서만 D2-0212 ③ 값을 바꾸는 일이라 Q2-178 에 드러냄. 표현: 갈래 덮어쓰기 자리(§19.3 ⑤) `experiments.arm_params.police_docs_repeat_4x` 에 `repeat_override{sources, epochs}`·`total_tokens_fixed`·그 그룹의 문답 양.
- **한계**: 대리 모델(약 2B)은 결과가 모델 크기에 따라 뒤집힐 수 있다(같은 조사 §5.2 ① — 2609.04180 의 1B 해로움). 순위·방향만 보고 판정에 쓰지 않음(D2-0148 ②와 같은 규칙).

### 19.13 사람이 정할 것 → `docs/decisions/open.md` Q2-175 ~ Q2-178

> **2026-11-17 모두 닫힘** — Q2-175~178 과 Q2-121 ⑤(Q2-175 ① 과 함께)는 사람 결정 D2-0522(추천대로), 선행 Q2-158(건수)·관련 Q2-077·Q2-085 는 D2-0523. 새로 더한 두 키 — `sft.mix.admin_doc_reading_max`(C9a, M1 이 읽음)·`cpt.precedent_low_relevance_max_share`(A23, M2 가 읽음) — 도 처분 「읽음」으로 구현 회차에 들어감. 남은 열린 값: Q2-179(일반 몫 원천별 상한 — C9b). 값은 config(`cpt.epochs_group`·`cpt.qa_answer_render`·`cpt.qa_type_caps`·`replay.channel_sources`·`mix.share_tolerance`·`mix.sft_total_records`·`mix.sft_max_repeats`·`sft.mix.safety_refuse_share`·`sft.mix.long_response_max_tokens: none`·`synth.qa_share_unit`) — 실키로 옮겼고 읽는 도구는 아직 없음. §19.9 의 「새 config 실키(구현·배선 회차)」 가운데 이 열은 이미 들어갔으므로 구현 회차는 `[config_reads]` 처분만 더함(cf1 선언도 이미 더함). 아직 주석인 것: `mix.seed`·`cpt.replay_ratio_probe`·`sft.mix.domain_sources`(값은 M1 실측 뒤)·`experiments.arms.police_docs_repeat_4x`·`experiments.arm_params`.

Q2-175(CPT 쪽 일곱 — 원천 갈래별 모델 생성 문답 상한(Q2-121 ⑤ 와 같은 물음)·반복 그룹 표·예산 조정 주체(D2-0212 ④ 일탈)·긴 문서 비율의 뜻·답 꼴 본값·되새김 채널 표·되새김 반복) · Q2-176(SFT 쪽 여섯 — 총 건수·업샘플 반복 상한·긴 응답 「상한 없음」·거절 대 무해·경찰 몫 부족 때 낮추는 주체(D2-0487 ⑦ 일탈)·도메인 원천 목록) · Q2-177(실현 몫 허용 오차) · Q2-178(반복 실험의 같은 연산량 조건).

열린 그대로 이 판의 선행·관련: Q2-158(꼴 몫 셈 단위 — blend 배선 전 필수) · Q2-077(행정문서 하위 상한·일반 비율 실험 범위 — 정해지면 sft 판 올림) · Q2-088(긴 응답 값 — Q2-176 ③ 은 그 전 잠정 「상한 없음」) · Q2-087(외부 선호 쌍 상한 — rl 의 외부 쌍) · Q2-121 ⑤(규칙 : 생성 몫 — Q2-175 ① 과 함께 닫음) · Q2-122 ①(모델 추론형을 CPT 에 여는 기준 — 꼴 대응표가 D2-0464 ②·D2-0465 를 근거로 qagen 응용 꼴을 엶) · Q2-156(조각 순서와 재서술 바퀴 — 재서술을 다시 넣을 때까지 보류) · Q2-157(닮음 표지 기준 — 표지 셈만) · Q2-085(이 절이 계획·적격·실현·손실 기록과 원천 켜기와의 관계를 정함 — `ko_web`·`ko_general` 하위 채널은 남음, 설계 범위).

### 19.14 v1 에서 가져온 것 · 버린 것(D2-0054)

- 버린 것: 계약 값을 「총량 배수」로만 쓰고 배합 실현 몫을 재지 않은 방식(위 v1 교훈) → 실현 몫 재셈과 거부. 「외부 풀 한 칸」에 QA 를 섞는 방식(설계 §4 mix 행) → 원천·갈래별 몫.
- 구현 회차는 v1 의 대응 모듈(복습 조립)을 먼저 읽고 회차 메모에 「가져온 것·버린 것」을 적는다(이 문안 회차는 v1 코드를 읽지 않음 — 위 교훈은 비교 조사 문서 경유 ㉢).

## 20. 구현 절 — 판 7 회차 M0·M1(2026-11-17, tool-builder) — 계약 문안은 §18·§19 그대로, 이 절은 구현이 정한 것과 남은 물음

> 만든 것: 명령 `sft`(→ `mixed_training_jsonl` + `exposure.jsonl.zst`), 설정 읽기 장치 `[config_reads]`(사본 `configreads.py`, `toolspec --check` 가 대조), 판 6 받기(보존 목록 v0.1·덧붙는 차단목록 — sft 가 받음), cpt 의 지시학습 타입 거부. 코드: `tools/mix/src/pmodel_mix/{sftmix,configreads}.py`·`params.py`(SftParams·합집합 MixToolParams)·`checks.py`·`cli.py`. 시험: `tools/mix/tests/{sft_fixture,test_sft_mix}.py`(18건 — 정상 경로·결정성·반복·총 건수 null·끊고 재개·음성 대조 10).

### 20.1 설계 범위 안의 결정(장부 「설계 범위 안의 결정」 후보 — 조율자가 올림)

1. **동결 명령의 판 표기**: cpt·count 는 산출 본문·manifest·도구 키에 계약 판 **5** 를 그대로 적는다(`FROZEN_CONTRACT_VERSION`). 판 7 코드로 다시 돌려도 같은 바이트·content_id(문서 표집·BOS·census 골든이 그대로 통과). 도구 전체 판(tool.toml `contract_version`)은 7 — spine 의 호환 판정(`[compat] compatible_from = 5, commands = ["cpt", "count"]`)이 옛 run 을 「끝남(호환)」으로 둔다.
2. **판 6(§18)은 sft 에만 붙임**: §19.2 가 cpt 를 동결하고 §19.4.4 가 「세 명령」(blend·sft·rl)에 §18 을 적용하므로, cpt 에는 v0.1·덧붙는 차단목록 역할을 더하지 않았다(§19 가 겹침을 이김). cpt 에 더한 것은 지시학습 타입 거부(`inputs.instruction_types_excluded`)뿐.
3. **처분 열쇠의 모양**: 잎 경로 또는 그 위 마디(마디의 처분은 아래 잎 전부를 덮고 `read` 면 파라미터가 마디 값을 통째로 받음 — 예 `mix.share_tolerance`). `read` 는 목록도 받음(`mix.excluded_sources` — cpt·count·sft). `planned_commands = ["blend", "rl"]` — 그 명령의 `read` 파라미터는 M2·M3 가 `[parameters]` 에 더함(`toolspec --check` 는 구현된 명령의 파라미터만 대조). 설정에 아직 없는 키(주석 제안 `mix.seed`·`sft.mix.domain_sources`·`sft.mix.general_source_caps`)의 처분도 미리 둠 — 키가 없으면 파라미터가 기본값이어야 하고(다르면 `config_value_mismatch`), 사람 값이 필요한 것은 `param_value_missing`.
4. **정수 눈금**: 하한·목표 몫의 ok 는 「건수가 명목 × 분모에서 max(허용 × 분모, 반 건) 안」. 건수로는 반 건보다 가까이 맞출 수 없어서(예: 안전 3 건 안 거절 1:1 은 2/3 이 최선) — 큰 분모에서는 사람 허용 0.01 이 그대로 이김. measure 에 `granularity`(= 0.5 / 분모) 칸을 함께 적음. 상한은 오차 0.
5. **총 건수 규칙 `total`**: 갈래마다 목표를 정수로 채우므로 재료가 모자라면 총 건수가 줄어듦 — `mix.sft_total_records` ± `share_tolerance.budget_rel`(상대)로 대조(총량 = 「예산」 성격이라 상대 허용을 씀).
6. **채우는 순서**(결정적, 순서 = sha256("<seed>:<입력>\x1f<레코드 id>")): 안전(거절 → 수행) → 일반(045 지식 대화 먼저 — D2-0522 끝 문장 「045 최대 사용」, 키 없음) → 도메인 경찰 하한(사람 저작 → 생성 → 반복) → 도메인 나머지. 상한(생성분·독해·행정문서 독해·생성 안 설명형·일반 원천별)에 걸리는 레코드는 건너뜀 = 순서 끝이 덜어짐(`mix.dropped_by_cap`). 반복은 고유 레코드를 다 쓴 뒤에만, `sft_max_repeats` 안.
7. **총 건수 null**: 같은 계획 함수로 「모든 몫을 지키는 최대 총 건수」를 찾아(위에서 반씩 내려가 가능한 점 → 그 위 경계 이분 탐색) 메시지와 measure `mix.sft_capacity` 로 알리고 멈춤(`param_value_missing`). 그 위에서 먼저 모자라는 갈래도 함께(`채우기.<갈래> 실제/목표`).
8. **반복 사본 id** = `<입력 id>~r<k>`(k ≥ 1). 출력 레코드 = 입력 그대로 + `meta.mix{bucket, police, generated, reading, repeat, input}` — 사후 검사가 meta.mix 를 뺀 나머지가 입력과 같은지 대조.
9. **보존 단위**: v0 단위에 걸린 입력 레코드는 생산자 보증(split.*) 위반 → 시작 거부(`input_invalid`). v0.1 에서 더해진 단위는 거름(`exclude_doc_v01`·`registered_unit_v01`). record 단위는 `qa_ref.qa_id` 로만 대조. 차단목록은 파생 층 열쇠 + id 층 `(source_doc_id, unit_key)`(sft_jsonl requires 문장대로).
10. **행정문서 독해 판정자** = 원천 행 `aihub_mrc016`(016 행정 문서 대상 기계독해 — trainset T3 의 독해 원천 셋 016·151·017 가운데 행정문서는 016 하나, 151 은 금융·법률, 017 은 일반 몫). 코드 상수 `ADMIN_DOC_READING_SOURCES`.
11. **입력의 parent 보존 판**: sft 입력(trainset·sftgen)의 parent registry ⊆ {registry, registry_v01} 이고 비지 않음(trainset 이 둘 다 받으므로).
12. **record.lineage 의 조각 parent**: sftgen 은 정제가 아니라 조각(source_chunks)을 parent 로 가짐 → 조각 문서 id 또는 `metadata.source_doc_id` 로 대조. 실데이터 확인(㉠ 2026-11-17, 읽기만): `output/sftgen/sftgen-first-look.qwen3-5-122b-a10b/25d0a67546e0` 13 레코드 — record.lineage·gen.unit_lineage 어긋남 0, 원천 admrul·police_manual·law·police_textbook, form 에 explanatory 있음, share_tags 채워짐, 생성기 하나.
13. **임시 선언 둘**: ① types.toml `mixed_training_jsonl` 이 자리표시라 §19.8 제안 검사 이름을 계약 시험이 받게 tool.toml `check_prefixes` 를 둠(types 가 채워지면 지움) ② 계약 시험 허용 표 `EXTRA_TABLES` 에 `config_reads` 한 줄(packages/pmodel-testing — §19.11 이 test-engineer 몫으로 적은 일, 계약 시험이 통과하게 이 회차가 한 줄 더함 — test-engineer 확인 요청).
14. **규모**: 입력 레코드를 모두 메모리에 올림(계획이 전체를 봐야 함). 사후 검사는 입력·parent 를 다시 읽음. 실규모(trainset 약 100만+) 메모리·시간은 표본 실행 외삽으로 잴 일(파일럿 먼저).

### 20.2 처분 표 — 지금 저장소 config(㉠ 2026-11-17, `config.yaml ⊕ config/*.yaml ⊕ config.local.yaml`)

처분 표 항목 64(읽음 55·격자 5 — 설정에 아직 없는 키 포함·다른 명령 2·다른 도구 2 — 마디 처분은 아래 잎 여럿을 덮음). 혼합 소유 잎 86(목록 값은 한 잎): 읽음 75(sft 21 — 그 가운데 `mix.excluded_sources` 는 cpt·count 도 읽음 · blend(M2 예정) 50 · rl(M3 예정) 2 · cpt·count 만 2), 격자 3(A13 둘·A23), 다른 명령 2(E7), 다른 도구 2(표 G), **처분 없음 4 = 지울 키(표 F)**(`cpt.instruction_mix_ratio`·`synth.rephrase_k_candidates`·`synth.rephrase_k_default`·`synth.rephrase_replace_repeat_share.with_generated`). 그래서 지금 config 로는 sft 가 `config_key_unread` 로 시작하지 않는다 — 지울 키 정리(contract-designer — `outdated.toml` 규칙, test-engineer — cf1 `REMOVED_KEYS_SINCE_BASE`)가 먼저. 그 뒤에도 `mix.seed`·`sft.mix.domain_sources` 가 설정에 없고 `mix.sft_total_records` 가 null 이라 `param_value_missing`(총 건수는 최대값을 알리고 멈춤 — Q2-176 ① 이 정한 동작).

### 20.3 계약 물음(contract-designer — 고르지 않음)

- **안전 몫의 거절·수행 라벨 칸**(C4): 판정자 「원천이 적은 라벨」의 레코드 자리가 types.toml sft_jsonl 에 없음 — 이 판은 `meta.task.safety ∈ {refuse, comply}` 를 읽고 없으면 입력 결함으로 거부. 선택지: (a) trainset 판 2 계약에 그 칸을 이 이름으로 둠 (b) 다른 칸(예 share_tags 의 몫 이름)으로 판정 (c) 라벨 대신 원천 행으로 판정.
- **E3 평가 문항 남은 표시(sft)**: sft 입력에 표시(clean_marks)가 없어 「학습 쪽 평가 문항 표시」를 셀 재료가 없음 → `mix.eval_marked_residual` = null(재지 않음), precheck `inputs.eval_marked_residual` 은 구현하지 않음. 선택지: (a) sft 에 marks 입력을 더함 (b) pbench final 의 학습 쪽 적중 목록(문항 → 학습 레코드)을 산출로 내고 sft 가 받음 (c) trainset·sftgen 이 이미 거른다는 생산자 보증으로 갈음(계약 문장 수정).
- **types.toml `mixed_training_jsonl`**: §19.8 제안을 옮길 때 이 구현의 검사 이름(`layout.records_shards`·`jsonl.parse_utf8`·`record.*`·`text.nfc`·`messages.roles`·`mixrec.fields`·`split.*` 넷·`record.lineage`·`gen.no_held_out`·`mix.shares_recount`)과 맞추고 tool.toml `check_prefixes` 를 지움.
- **도메인 닫힌 목록 값**(Q2-176 ⑥ — 「M1 이 실제 입력을 세어 채움」): trainset 실산출이 아직 없어 셀 수 없음. sftgen 첫 보기 실산출의 원천은 admrul·police_manual·law·police_textbook(위 12) — config 주석 제안 목록(13 원천)에 모두 있음. trainset 회차 5 산출이 나오면 원천을 세어 실키 값을 정함(사람 확인).

### 20.4 v1 에서 가져온 것·버린 것(D2-0054 — v1 `pipeline/stages/s06_assemble/stage.yaml` 의 `sft_assemble` 단계 설명을 읽음, 코드는 그 판 저장소에 없음)

- 가져온 것: ① 조립하면서 계보 칸(문서 id·조각 id)을 떨어뜨리지 않는다 — 출력 = 입력 레코드 그대로 + meta.mix(사후 검사가 대조). ② 외부·일반 지시 풀도 같은 차단목록을 탄다(v1 은 `sft_clean` 이 없으면 외부 SFT 풀이 차단을 우회) — sft 는 모든 입력을 차단목록 v0.1 + 덧붙는 차단목록으로 거름.
- 버린 것: 계약 비율을 「총량 배수」로만 쓰고 실현 몫을 재지 않은 방식(§19 머리 — v1 복습 비율 사고 ㉢) → 계획 때 몫 검사(`share_unmet`) + 사후 독립 재셈(`mix.shares_recount` — 산출 레코드만 읽어 원천 목록·share_tags 로 다시 판정).

## 21. 구현 절 — 판 7 회차 M1 후속(D2-0525)·M2 `blend`(2026-11-18, tool-builder) — 계약 문안은 §19 그대로, 이 절은 구현이 정한 것과 남은 물음

> 만든 것: 명령 `blend`(→ `binidx` 구간 둘 + `docs.jsonl.zst`·`qa_items.jsonl.zst`·`exposure.jsonl.zst`), 코드 `tools/mix/src/pmodel_mix/blendmix.py`·`params.py`(BlendParams — 합집합 MixToolParams 에 더함)·`checks.py`(measure 집합·명령 분기)·`cli.py`. 시험 `tools/mix/tests/{blend_fixture,test_blend_mix}.py`(14건 — 정상 경로·결정성·끊고 재개·음성 대조 10). M1 후속은 `sftmix.py` 한 곳과 config·cf1 선언.

### 21.1 M1 후속(D2-0525)

1. **도메인 「나머지」도 사람 저작 먼저**(①): 경찰 하한을 채운 뒤 도메인 나머지를 사람 저작(trainset) → 생성(sftgen) 순으로 채움(반복 바퀴마다 같은 순서). 시험: 순서 열쇠가 생성분을 앞세워도 사람 저작 6 + 생성 4(옛 코드 5 : 5 — 음성 대조), 사람 저작이 넉넉하면 생성 0.
2. **Magpie-Ko 상한**(④): config 실키 `sft.mix.general_source_caps.hf_magpie_ko_reasoning: 0.5`(분모 = 일반 몫, 안전 제외 — 이름은 §19.1 C9b 의 제안 그대로), 처분 「읽음」(sft:general_source_caps). 집행·measure(`mix.shares.general_source.hf_magpie_ko_reasoning`)는 M1 코드 그대로. 시험: 저장소 config 값을 배선해 10 건 중 5(상한 없으면 10 — 음성 대조).
3. **실키 셋**: `mix.seed: "mix-7"`(설계 범위 값 — sft·blend 가 읽음) · `sft.mix.domain_sources: null`(D2-0525 ③ — trainset 실산출 뒤 정함; null 이면 sft 는 `param_value_missing`, 계약 §20.1-3 의 「사람 값이 필요한 것」과 같은 꼴) · `sft.mix.general_source_caps`(위 2).
4. **지울 키 넷**(§19.1 표 F): 읽는 곳 없음을 먼저 확인(㉠ 2026-11-18 grep — tools·packages·recipe.yaml 에 없음, 시험 fixture 의 지울 키 목록뿐) → config 에서 지우고 `recipes/police/outdated.toml` 에 「없어진 키」 규칙 넷. cf1 시험(`test_p1_close_te.py`)은 지운 키 선언 넷·새 키 셋을 더하고, **옛 단일 config 사본에서도 지금 설정에 없는 지울 키를 뺌**(outdated 게이트가 옛 사본을 계획 전에 멈추지 않게 — 지울 키는 어느 run 도 안 읽으므로 비교 뜻은 같음, test-engineer 확인 요청).

### 21.2 설계 범위 안의 결정(장부 「설계 범위 안의 결정」 후보 — 조율자가 올림)

1. **꼴 대응표**(§19.4.1 ⑧ — 코드 상수 `GEN_FORMS`·`RULE_FORMS`): qagen `span_question`·`value_question`·`list_question`·`reverse_question`·`truefalse` → 같은 이름(판정 과제 꼴 아님), `mcq4` → 판정 과제와 같은 꼴, `application` → synth 이름 없음(D2-0464 ②·D2-0465 로 CPT 에 열림 — `situation_to_rule` 과 대응시키지 않음). derive `article_number`(조문 번호 4지)·`holding_polarity` → **판정 과제와 같은 꼴**(벤치 후보를 같은 과제로 만듦 — D2-0213 「조문 번호 4지와 같은 꼴」). 「구조 2-hop」 꼴은 지금 생산자에 없음. 표에 없는 꼴은 입력 결함(거부 — v1 의 「못 읽는 꼴은 세어 드러냄」).
2. **원천 갈래 = 레코드 `meta.source`**(꼴 몫을 세는 풀의 단위).
3. **꼴 몫 상한 집행**: 붙인 **쓰임**(등장·조각·문항) 단위로, 가장 많이 넘은 꼴의 쓰임을 고르기 열쇠(`sha256(seed:조각:등장:문항)`) 큰 것부터 하나씩 빼고 매번 다시 잼(분모도 줄어 단조 — 끝남). 구간 위치와 무관한 열쇠라 감쇠 구간만 깎이지 않음. **뺀 자리를 다른 꼴로 다시 채우지 않음**(계약 「다른 갈래로 다시 채움」과 다름 — 다시 채우면 상한을 또 넘을 수 있어 결정적 수렴을 보장하기 어려움; 실현 양은 `qa_per_1k` 로 드러남 — 계약 물음 21.4 ②). **실패 조건** = 문답 풀이 있는 갈래가 상한 때문에 하나도 못 붙임(`mix.shares.qa_type.<원천>.attachable` — 상한 없이 붙일 수 있던 수를 분모로) → `share_unmet`.
4. **문답 양**: 조각마다 `구간 값 × 조각 원문 토큰 ÷ 1000` 을 넘지 않게, 고르기 순서대로 들어가는 문항만(넘는 문항은 건너뛰고 다음 문항). 같은 등장 안 문항은 안 쓴 것 먼저(`instruction_mix_distinct_per_occurrence`), 문항 반복 ≤ `instruction_mix_max_repeats`. `anneal_only` 는 주 구간 값을 0 으로.
5. **구간**: 고르기 ↔ 구간 경계를 최대 7번 되풀이(구간 값이 고르기를 바꾸므로 경계가 멈출 때까지). 감쇠 몫 허용 = max(`share_abs`, 가장 큰 등장 한 개의 토큰 몫)(§19.8 「± 1 문서」). 되새김은 도메인 감쇠 몫과 같은 몫에서 자름.
6. **되새김**: 반복 없음(D2-0522 Q2-175 ⑦), 채널 안 `sha256(seed:문서)` 순, 영어는 1순위(`pes2o` → 원천 `aihub_pes2o`) 먼저, Gutenberg 는 **실현 채널 토큰 대비** 상한(들일 때마다 `gut + n ≤ 상한 × (채널 + n)` — 재료가 모자라 채널이 덜 차도 몫을 넘지 않음). 재료 부족 몫(`replay`·`channel.*`)은 `enforced: false`(보고만 — Q2-175 ⑦), `mix.replay_plan` 에 계획·적격·실현·손실.
7. 〔2026-11-20 → §27 — M4 가 지움〕 **예산**: 실현 총 토큰 ÷ `cpt.budget_tokens` 가 1 ± `budget_rel` 밖이면 `share_unmet`(자동 조정 없음 — Q2-175 ③). null 이면 **지금 재료로 낸 실현 총 토큰(도메인·되새김)을 알리고 멈춤**(`param_value_missing` — sft 의 총 건수 null 과 같은 꼴).
8. **저관련 판례 판정자**(A23 — 원천이 적은 칸): `src.데이터출처명` ∈ {근로복지공단산재판례, 지방세법령정보시스템} 또는 `src.사건종류명` ∈ {세무, 특허}(㉠ 2026-11-18 precedent-clean 한 판 앞 문서 실측에서 칸 이름·값을 봄 — 전수 분포는 data-engineer 확인 요청). AI Hub 판결류(형사·행정·019·115)는 이 칸이 없어 저관련 아님. 분모 = 판례 그룹 원문 토큰 × 반복(문답 제외), 넘으면 저관련 문서를 `sha256(seed:문서)` 순 끝에서 통째로 뺌(`dropped.low_relevance`).
9. **문답 렌더 `cpt-qa-plain-1`**(특수 토큰 없음 — D2-0052): 생성 = `물음: <질문>\n답: <답>`, `span_sentence` 면 `\n근거: <원문 문장>`(답에 그 문장이 이미 들어 있으면 생략) — 표기는 v1 사람 결정(D-0361 「물음:」·「답:」)과 v1 근거 줄을 따름. 규칙 = plain-1(messages 를 `\n` 으로 — 보기·「답:」 그대로). 조각 뒤 이음 = 빈 줄 하나가 되게 앞을 맞추고 끝에 빈 줄. 등장 토큰열 = 접두 + (조각 → 그 조각 문답)… + EOS(조각·문답을 따로 토큰화해 이음 — 재토큰화 검사도 같은 정의).
10. **규칙 문답 잇기**(§19.4.1 ③): 법령 `unit_key = 제N조[의M]` → 문서 글에서 `## 제N조` 머리부터 다음 `## ` 앞까지가 끝나는 자리를 담은 조각, 못 찾거나 판례(문서 전체 단위)면 문서 끝 조각(`rule_qa_doc_end` 로 셈). 같은 사실 열쇠 `(원천 문서, norm-1(답))` 이 규칙에 있으면 생성을 버림(`dup_rule`). 〔2026-11-18 — §23: blend 는 `derived` 대신 `rule_qa` 를 받고 생산자가 적은 조각에 잇게 되어, 이 규칙은 구현 회차가 blend 에서 지움〕
11. **산출 꼴**: `data/main.{bin,idx}`·`data/anneal.{bin,idx}`, `blend.json.phases[{name, token_share, datasets[…]}]`·`render`·`anneal_share`, `docs.jsonl.zst` 줄 = `{dataset, index, doc_id, tokens, phase, occurrence, kind, source, group, channel, low_relevance, chunked, text_tokens, qa_tokens, qa_ids[]}`, `qa_items.jsonl.zst`(붙은 문항의 꼴·갈래·노출 열쇠·쓰인 수 — 사후 재셈 재료), `exposure.jsonl.zst`(`by_channel.cpt_qa`). `mix.datasets.chars` = null(등장마다 글이 달라 세지 않음).
12. **[[produces]] 하나**: spine 은 역할 하나에 선언 하나만 받음(`[[produces]] 역할 중복` 으로 레시피 전체가 거부됨 — ㉠ status 로 확인) → cpt 의 binidx 선언에 `commands = ["cpt", "blend"]`·blend 의 parents(optional)·postcheck 다섯을 합침. §19.2 「blend `binidx`(cpt 와 같은 역할·타입)」의 표현만 바뀜.
13. **아직 받지 않는 값**(거부 — 조용히 넘기지 않음): `replay.genre_caps`·`replay.aihub121_council_max_share`(판정 표 — 원천 칸 — 가 없어 한국어 되새김·121 말뭉치 문서가 있으면 `param_value_not_implemented`) · 갈래 덮어쓰기 `arm`(§19.3 ⑤ — 다음 회차) · `kci_gate = pilot50` · 재서술 몫 > 0. `mix.eval_marked_residual` = null(sft 와 같음 — 계약 물음 §20.3).

### 21.3 실데이터 건조 실행(표본 — 그림자 출력 루트, output/ 에 쓰지 않음)

입력(㉠ 2026-11-18, 입력마다 문서 id 해시 순 앞 2,000 — `limit` 2000): 정제 법령·판례·논문·경찰 매뉴얼(도메인) + 도서 029(ko)·peS2o(en)·FineMath(math) — 표시 판 `clean-marks/9cb2b5758314`, 조각 `law-chunks/4a3203caaaef`, 문답 `qagen-bulk-refilter-law/88afc2627b42`(재거름 496 건), 보존 v0 `8b1408a33847`·v0.1 `a2c512702d56`, 토크나이저 Qwen3.5-9B. 덧붙는 차단목록은 실산출이 없어 빈 파생 층 하나를 지었고, 실 차단목록은 parent 어긋남(21.4 ①) 때문에 같은 파일을 v0.1 에 다시 맨 사본으로 씀. 장르·회의록 상한은 판정 표가 없어 비움(그림자 실행만).

| 실행 | 결과 | 시간 · 최대 메모리 |
|---|---|---|
| 예산 null | `param_value_missing` — 실현 총 토큰 64,764,148(도메인 59,986,570 · 되새김 4,777,578)을 알리고 멈춤 | 16분 · 11.2 GB(첫 판 — 목록 읽기는 30 GB 넘어 멈춤, 흘려 읽기로 고침) |
| 예산 = 위 값 · 저장소 꼴 몫 상한 | `share_unmet` — 법령 갈래: 상한 없이 48 건 붙일 수 있는데 상한 안에서는 0(풀 = 생성 18 건, 규칙 문답 없음) | 13.6분 · 11.3 GB |
| 같은 예산 · 꼴 몫 상한을 1 로 푼 사본(경로 시험용 — 사람 값 아님) | 끝남, 사후 재검사(단독 `postcheck`) 통과 | 13.6분 · 12.6 GB |

푼 실행의 산출(그림자 `mix/blend-dry/997a2d6f8b0c`): 구간 main 0.801 · anneal 0.199(설정 0.20). 반복 그룹 — 법령 896 문서 × 4 · 판례 1,427 × 2 · 논문 1,987 × 1 · 경찰 문서 1,170 × 1. 법령 표본 2,000 가운데 1,104 가 앞 단계 제외(`excluded_upstream`), 판례 표본에서 **저관련 531 문서를 덜어냄**(저관련 몫이 0.10 을 넘어서 — 표본에서 저관련 비중이 큼, 전수 분포는 data-engineer 확인 요청). 문답 18 문항 · 48 쓰임(main 38 · anneal 10, 문항 반복 ≤ 3), 붙은 글은 「조각 → 물음/답/근거」 꼴로 눈으로 확인. 되새김: 명목 2,000만 토큰 가운데 ko 10.2만(도서 표본이 짧음 — 손실 989.7만)·en 217.6만(손실 282.3만)·math 250.0만(채움)·code 0(빈 채널 249.9만) → 되새김 실현 비율 약 7.4%(표본이라 재료가 적음 — 반복으로 메우지 않음). 보존 v0.1 이 v0 에 더한 단위 = 0(이 두 판에서).

실규모 어림(외삽 아님 — 메모 ㉠ 표본 관찰): 시간은 입력 크기에 비례(문서 읽기·표시 뷰가 대부분, 2,000 표본에서도 입력 전체를 두 번 읽음), 메모리는 표시 판 적재 약 4 GB + 남긴 문서 글·조각 토큰(4 바이트/토큰). 본 학습 전체(수십억 토큰)는 글·토큰을 메모리에 다 올리는 지금 구조로는 어려움 — 실규모 전에 「계획은 토큰 수만, 쓰기는 입력을 다시 흘려 읽음」으로 바꾸는 회차가 필요(21.4 ⑤).

### 21.4 계약 물음·어긋남(contract-designer — 고르지 않음) → 정리(2026-11-18, 사람 결정 D2-0528 뒤 contract-designer)

| # | 물음 | 처리 | 자리 |
|---|---|---|---|
| ① | 차단목록 v0.1 의 부모 보존 판 | **닫힘 — 사람 결정 D2-0528 ②** (a): 「같은 pbench `final` 실행의 v0 또는 v0.1」. 판정 = parent registry ∈ {v0, v0.1} + `blocklist.json.inputs` = `registry_v01` 의 `registry.json.inputs` | §18.1 끝 |
| ② | 꼴 몫 「다시 채움」 | **(b) 상한 안에서만 다시 채움 — 구현 남음**: 장부 D2-0528 은 「덜어냄 단위 = 붙인 쓰임」을 설계 범위로 기록하고 「꼴 몫 다시 채움」을 남은 일로 둠 → 계약 문장 §19.4.1 ⑧ 을 「상한 안에서만 다시 채움(바퀴 한도)」으로 맞춤. 상한을 지킬 수 있는 조건(상한 합 ≥ 1)은 다시 채움과 무관 — trainset.md §19.8 | §19.4.1 ⑧ · §21.2 ③ |
| ③ | D2-0213 상한 합이 1 미만(규칙 문답이 판정 과제 꼴뿐이면 아무것도 못 붙임) | **사람 결정 D2-0528 ①** — 상한 유지, 규칙 비판정 꼴 CPT 문답 경로를 먼저 만듦 → **trainset 판 2 `cpt` 문안**(`docs/tools/trainset.md` §19). 받는 쪽 꼴은 §23. 상한을 지킬 수 있는 조건과 갈래별 실현 어림은 trainset.md §19.8 | §23 |
| ④ | 긴 문서 토큰 몫 보고(A21) | **설계 범위로 닫음** — 문턱을 두지 않고 **분포로 보고**: measure `mix.long_doc_tokens{bins{"le_2k", "2k_8k", "8k_32k", "gt_32k"}: {docs, tokens}}`(문서 하나의 등장 토큰 — 접두·EOS·문답 포함, 구간 경계는 계약 상수 2,048·8,192·32,768 토큰), 도메인·되새김을 나눠 냄. 판정·거부에 쓰지 않음(Q2-175 ④ 「보고만」). 문턱(「긴 문서」의 뜻)은 정하지 않음 — 정할 일이 생기면 Q2 로 | 구현 회차(blend 실규모 회차와 같이) |
| ⑤ | 실규모 구조 | **설계 범위 — 다음 구현 회차**(D2-0528 「남은 일」 첫째): 계획은 토큰 수만, 쓰기는 입력을 다시 흘려 읽어 토큰화 · 되새김은 채널 몫만큼만 토큰화. 산출 바이트는 지금 판과 같아야 함(같은 fixture 바이트 대조 — test-engineer) | §21.3 끝 |
| ⑥ | cpt·count 의 같은 성능 결함 | **보고만**(동결 명령 — 고치지 않음). 실규모 cpt·count 를 다시 돌릴 일이 생기면 조율자가 그때 판 올림 여부를 정함 | — |
| ⑦(새) | 되새김 장르 판정 표 | **사람 결정 D2-0528 ③ + 이 회차 실측** → 계약 표 §22. 이로써 §21.2 ⑬ 의 「`replay.genre_caps`·`replay.aihub121_council_max_share` 를 받지 않음(`param_value_not_implemented`)」을 푸는 구현 회차가 열림 | §22 |

### 21.5 v1 에서 가져온 것·버린 것(D2-0054 — v1 `pipeline/stages/s06_assemble/run.py` RC 문서 조립·pilot 몫 채우기 부분을 읽음)

- 가져온 것: ① 문답 표기 「물음: / 답:」(v1 사람 결정 D-0361)과 근거 한 줄(D-0559) ② 꼴마다 읽는 칸이 달라 「못 읽는 꼴이 조용히 사라지는」 사고 → 꼴 대응표에 없는 꼴은 세어 거부 ③ 몫별로 따로 채우고 못 채우면 멈춤(v1 D-0538 — 앞에서 자르면 되새김 몫이 코퍼스 순서에 달림) → 예산은 멈춤, 되새김 재료 부족은 사람 결정대로 보고(Q2-175 ⑦).
- 버린 것: 「총량 배수」로만 쓰는 비율(§19 머리), 문서 순서 앞에서 자르기, 조각마다 다시 렌더하지 않는 「본문 + 다르게쓰기 + 확인문제」 한 덩어리(재서술 몫 0 — 조각 뒤에 바로 문답).

## 22. 되새김 장르 판정 표 — 계약 표(사람 결정 D2-0528 ③, 계약 문안 2026-11-18 — 구현 대기)

> §19.4.1 ⑥ 「장르 판정자는 원천이 적어 둔 필드만」의 판정 표. 값(상한)은 config `replay.genre_caps`·`replay.aihub121_council_max_share` 한 곳(D2-0049) — 이 표는 **어느 문서가 그 장르인가**만 정한다. 판정 값(문학 분류 첫 글자·회의록 기관 아홉·기록물 중분류)은 **사람이 정한 포함 기준**이므로 코드 상수가 아니라 config 한 곳 — 제안 키 `replay.genre_rules.<장르> = {source, field, match: prefix|in|equals, values[]}`(구현 회차가 실키로 넣음, 값 = 아래 표, 처분 `read`) 〔감사 GE204〕. 코드는 칸 이름·비교 방식만 알고 값은 읽는다. 제목·본문 휴리스틱은 쓰지 않는다(v1 교훈 — 원천 칸 먼저).

| 장르(설정 키) | 걸리는 원천(sources.toml 키) | 판정 칸(정제 문서 `metadata.src.…`) | 그 장르인 문서 | 분모 |
|---|---|---|---|---|
| `literature`(문학) | `aihub_books`(029 도서) | `kdc` | 값의 **첫 글자가 `8`**(KDC 대분류 800 문학). **값이 비면(`None`) 비문학**(사람 결정 D2-0528 ③) | 한국어 되새김 채널(`ko`)의 실현 토큰 |
| `council_minutes`(지방의회 회의록) | `aihub_121_corpus` | `data_institution` | 값이 아래 **아홉 가지 중 하나**(조율자가 전한 사람 결정 범위 「121 말뭉치 기관 칸 9종」 — 장부 D2-0528 ③ 행에는 아직 이 문구가 없음, 조율자 기록 요청)(원천 글자 그대로 — 띄어쓰기 포함, 바꿔 쓰지 않음): `경기도의회` · `서울시의회` · `부산시의회` · `대전 시의회 회의록` · `울산시의회` · `강남구 회의록` · `대구시의회` · `강원도 도의회 회의록` · `부산시 회의록` | `genre_caps.council_minutes` = `ko` 채널 실현 토큰 · `aihub121_council_max_share` = 원천 `aihub_121_corpus` 의 되새김 실현 토큰(둘 다 걸림 — 넘는 쪽을 덜어냄) |
| `public_doc_single_topic`(공공문서 단일 주제) | `aihub_national_archives`(국가기록물) | `category_middle` | 값이 **`환경`**(사람 결정 D2-0528 ③) | `ko` 채널 실현 토큰 |

- **표에 없는 원천·값의 문서는 어느 장르에도 들지 않는다**(장르 몫 0). 판정 칸이 **키째 없는** 문서(아래 실측에서는 0)는 조용히 비장르로 넘기지 않고 `input_invalid`(「원천 칸 `<칸>` 이 없는 문서 n 개 — 정제 판을 확인」) — 빈 값(`None`)과 키 없음을 구분한다.
- **덜어내기**: §19.4.1 ⑥ 그대로 — 채널 안 `sha256("<seed>:<문서 id>")` 순서의 끝에서 그 장르 문서를 통째로 뺌(`dropped.genre_cap` · 회의록 몫은 `dropped.council_cap`), 반복으로 메우지 않음(Q2-175 ⑦). measure `mix.replay_genre{<장르>: {eligible, realized, dropped, share}, rules_digest}`(채널 열쇠 사전 `mix.replay_plan{<채널>: …}` 와 섞지 않으려고 따로 둠 〔GE204〕).
- **실측 ㉠**(2026-11-18 이 회차 — 승인 정제 산출을 읽기만, `/tmp` 스크립트·`python3 -I`, 제외 표시(`labels.exclude_reason`)·`doc_role ≠ corpus` 문서 뺌, 몫은 **글자 수** 기준 — 토큰 몫은 구현 회차 measure 로):
  - `aihub-books-clean/fab7b4fb3766`: 문서 3,675,429 — `kdc` 칸은 모두 있음, 빈 값 115,544 문서(글자 5.4%). 첫 글자 `8` = 문서 51.4% · 글자 34.9%.
  - `aihub-121-corpus-clean/b6f25bf8253a`: 문서 359,919, `data_institution` 값 24 가지 — 위 아홉 가지 = 글자 75.5%(원천 안. 옛 config 주석의 「원본 토큰 71%」는 제외 전·토큰 기준이라 다름). 아홉의 이름은 「의회」 또는 「회의록」이 든 값 전부이고, 그 밖 값(정책브리핑·뉴스포털·백과사전·유튜브 등)에는 회의록이 없음 — 이름을 보고 고른 것이 아니라 값 목록 전체(24 가지)를 사람이 결정한 범위(조율자가 전한 「121 말뭉치 기관 칸 9종」)와 대조함.
  - `aihub-national-archives-clean/c85f9d539982`: 학습 문서(`doc_role = corpus`) 32,026, `category_middle` 25 가지 — `환경` = 문서 43.2%(13,830) · 글자 35.5%(다음은 `보건` 14.9%). `doc_role = qa_context`(44,999)는 학습 문서가 아니라 대상 밖.
- **구현 회차가 할 일**(tool-builder mix + test-engineer): ① config 실키 `replay.genre_rules`(값 = 위 표 — cf1 선언 동반)·읽기·measure·손실 장부 사유 둘, config `mix.yaml` 의 `genre_caps` 주석을 이 절로 가리키게 ② §21.2 ⑬ 의 「`replay.genre_caps`·`replay.aihub121_council_max_share` 받지 않음」 풀기(처분 `read`) ③ 시험 — 장르 문서가 상한 위로 들어가지 않음, `kdc` 빈 값 문서가 문학으로 세이지 않음(음성 대조: 빈 값을 문학으로 세는 판), 기관 값 띄어쓰기 하나 다른 문서(`대전시의회 회의록`)는 회의록이 아님, 키 없는 문서 거부.

## 23. trainset 판 2 CPT 규칙 문답 받기 — blend 의 규칙 문답 역할(계약 문안 2026-11-18 — 〔2026-11-20 구현: 판 8 회차 M5 — §29〕)

> 생산자 계약 `docs/tools/trainset.md` §19(판 2 `cpt` 명령 · 새 타입 `cpt_qa_jsonl`). 이 절은 받는 쪽만. §19.2 표의 `derived` 행(「다음 trainset 판 2 `cpt` — 그때 타입을 바꾸는 판 올림」)을 구체화한다.

1. **역할**: blend 에 새 역할 **`rule_qa`**(`cpt_qa_jsonl`, 여럿, carries, train, 선택 — 원천마다 trainset `cpt` run 하나). 기존 `derived`(training_jsonl)는 **동결 명령 `cpt` 전용**으로 명령 목록을 `["cpt"]` 로 좁힘 — blend 는 derive 동결 산출(`training_jsonl`)을 더는 받지 않음(D2-0490 — 새 학습 흐름에서 derive train 을 쓰지 않음). 같은 역할 이름에 두 타입을 둘 수 없어(spine 은 역할 하나에 선언 하나) 이름을 새로 둠. `cpt_qa_jsonl` 은 `training_jsonl` 의 자식이 아니므로 동결 `cpt` 의 `derived` 에는 들어가지 않음(타입 호환 판정 `is_a`).
2. **잇기**: 레코드의 `attach{chunk_id, chunk_sha256}` 가 받은 `chunks` 의 조각과 맞아야 붙임(생성 문답과 같은 규칙 — 어긋나면 `no_chunk`·`chunk_sha` 로 셈). §19.4.1 ③ 의 「규칙 문답은 `unit_key` 로 조각을 찾음」(§21.2 ⑩)은 blend 에서 **지움**(받던 `derived` 가 빠지고, `derived` 를 받는 동결 `cpt` 는 조각을 잇지 않음 〔GE194〕) — 생산자가 근거 구간의 끝자리를 담은 조각을 이미 적음. precheck `inputs.rule_qa_chunks_same`: `rule_qa` 산출의 parent 조각(역할 `chunks`) content_id ∈ 이 실행의 `chunks` 입력.
3. **꼴 표지**: 레코드의 `qa.form`·`flags{judged_task_like, structural_2hop}` 를 읽되, 생산자 계약의 꼴 표 `CPT_FORMS_V1`(trainset.md §19.4)의 **사본 표**(코드 상수 `RULE_FORMS` 를 넓힘)와 대조해 다르면 `input_invalid`(「꼴 `<form>` 의 표지가 계약 표와 다름」 — 생산자·소비자 표가 갈라진 것) — 표에 없는 꼴도 `input_invalid`(§21.2 ① 그대로). `model_generated` 는 이 역할에서 언제나 거짓.
   〔2026-11-24 사람 결정 D2-0679 ① — trainset.md §19.15(65eab4b)〕 사본 표 15 꼴 → **18 꼴**: 4지 새 꼴 `value_choice`·`cited_article_choice`·`charge_choice` — 셋 다 (판정 과제 꼴 = 참, 2-hop = 거짓)(보기 중에서 고르는 꼴 — trainset §19.2 (가)). 생산자 `cptforms.CPT_FORMS_V1` 과 같은 커밋으로 넓힘(코드 `blendmix.CPT_FORMS_V1`). 셋 다 `qa.options` 를 실어 ④ 의 보기 렌더(`cpt-qa-plain-2`)를 그대로 탐 · 새 꼴 레코드 `meta.rule_version` = `cpt-rule-2`(대조 칸 아님). 레시피는 새 run 셋(`trainset_cpt_*_choice`)의 산출을 `rule_qa` 에 더함 — 같은 원천의 두 산출은 원천 갈래(레코드 `meta.source`) 한 풀로 셈(꼴 몫 상한도 합친 풀에), 레코드 id 는 꼴 id 가 달라 겹치지 않음.
4. **렌더**: 생성 문답과 같은 틀(`cpt-qa-plain-1` — `물음:`·`답:`·`근거:`, §21.2 ⑨). 근거 줄 = 레코드 `qa.evidence.text`(원문 그대로의 문장·구절), 답에 그 글이 이미 들어 있으면 생략. **진술 판이 있는 꼴(`*_truefalse`)은 답 꼴 설정(`cpt.qa_answer_render`)과 무관하게 근거 줄을 늘 냄** — 거짓 진술 뒤에 원문 값이 보여야 틀린 진술만 남지 않음 〔GE200〕. 그 밖 꼴은 생성 문답과 같이 `span_sentence` 일 때만. 보기가 있는 꼴(판정 과제 꼴 `article_number` — `qa.options`)〔2026-11-20 §30 정리: 꼴 이름이 아니라 **`qa.options` 가 있는 꼴** — 지금 `article_number`(조문 번호 4지)·`holding_polarity`(판시 극성, 보기 「적극·소극」)〕은 물음 다음 줄부터 보기 줄 `A. …`, 답 = `<문자>. <정답>`(렌더 판 이름 `cpt-qa-plain-2` — 구현 회차 golden 으로 고정).
5. **나머지는 그대로**: 같은 사실 열쇠 `(원천 문서, norm-1(답))` 이 규칙에 있으면 생성을 버림(규칙이 이김) — 규칙 쪽 열쇠는 **레코드의 `meta.fact_key` 를 그대로 읽음**(다시 짓지 않음 — 참거짓 꼴은 생산자가 근거 글로 지음, 답 글자 「참」·「거짓」은 사실이 아님). 짧은 답(「30일」 등) 하나가 같은 문서의 다른 단위 생성 문답까지 지울 수 있어, 지운 수를 꼴별 measure `mix.qa_attach.dup_rule_by_form` 로 보고 — 열쇠를 좁힐지(단위 열쇠 포함)는 그 수를 보고 정함 〔GE201〕 〔2026-11-20 사람 결정 D2-0578 ② — 좁힘: 열쇠 일치 + 근거 문장 서로 포함일 때만 지움, 열쇠만 같아 남긴 수 `mix.qa_attach.dup_key_kept_by_form` — §30〕 · 원천 갈래 = `meta.source` · 노출 열쇠 = 레코드 `meta.exposure_key` · 보존·차단 재대조 · 입력 보증 재확인(§19.4.4 — `split.*`·`record.lineage` 와 새 요구 `cptqa.attach_lineage`·`cptqa.evidence_in_parent` — 정답 다시 짓기는 생산자 고유 검사라 혼합은 하지 않음).
5′. **권리 전파**〔GE193〕: 공유 `binidx` 산출 선언(§21.2 ⑫)의 parents 에 `rule_qa`(carries_rights = true, optional)를 더함 — `derived` 처럼 학습 재료라 권리 최솟값이 산출로 전파돼야 함.
6. **판·호환**: blend 산출이 아직 승인된 적이 없으므로(레시피에 blend 단계 없음 ㉠ 2026-11-18 `recipes/police/recipe.yaml` grep) **판 7 안의 구현 회차(M2′)로 넣는다**(설계 범위 — 판 7 의 승인 산출은 sft 뿐이고 sft 의 입력·규칙은 바뀌지 않음; 도구 소스 지문이 바뀌어 mix run 이 「낡음: 코드 판 변경」이 되는 것은 판 7 회차마다 같은 일) 〔GE205〕. 동결 `cpt`·`count` 의 산출 바이트 불변(`FROZEN_CONTRACT_VERSION`·`[compat] commands = ["cpt", "count"]`)은 그대로 지킴.
7. **구현 회차**(tool-builder mix + test-engineer, trainset 판 2 회차 1 뒤): 역할·precheck·사본 표·렌더 판 둘·시험(규칙 비판정 꼴이 넷 이상인 갈래에서 꼴 몫 상한을 지키며 붙음 · 표지가 사본 표와 다른 레코드 거부 · 참거짓 꼴이 생성 문답을 「같은 사실」로 지우지 않음 · `derived` 를 blend 에 주면 거부).

### 23.1 연결 설계 — 생산자 배선(trainset 회차 9, 2026-11-19) 뒤 blend 가 받을 것(〔2026-11-20 mix 코드·tool.toml 은 §29 회차 M5 가 구현 — 레시피 blend 단계는 배선 회차〕)

> 왜 설계만인가: 위 1~7 은 새 역할·precheck·사본 표 넓힘(`RULE_FORMS`(지금 2 꼴) → `CPT_FORMS_V1` 15 꼴)·렌더 판 둘·`unit_key` 잇기 지우기·꼴별 measure·시험이 함께 드는 판 7 안 회차(M2′)이고, 레시피에는 아직 blend 단계 자체가 없다(㉠ 2026-11-19 grep). trainset 회차 9 는 생산자 쪽(설정·조각·`trainset_cpt_<원천>` 단계)만 배선하고 받는 쪽 구현은 다음 회차(조율자 배분)로 넘긴다.

1. **받을 산출**(생산자 단계 — `recipes/police/recipe.yaml`): `art://trainset/<이름>-cptqa@approved` 열셋 — `law`·`admrul`(행정규칙 본문)·`admrul-hwp-md`(행정규칙 첨부)·`precedent`·`police-manual-md`·`police-textbook-md`·`police-investigation-textbook-md`·`kci-md`·`police-journal-md`·`aihub-criminal`·`aihub-admin`·`aihub-019`·`aihub-115`. 죄명 예규는 생산자가 잇지 않음(규칙 꼴 0 — trainset.md §19.8 읽는 법 1) → blend 의 `rule_qa` 목록에도 없음. 원천 갈래 = 레코드 `meta.source`(행정규칙 본문·첨부 두 산출이 같은 갈래 `admrul` — 꼴 몫 상한은 두 산출을 합쳐 셈, GE192).
2. **조각 입력**(precheck `inputs.rule_qa_chunks_same` — `rule_qa` 산출의 parent `chunks` content_id ∈ blend 의 `chunks`): 생산자가 쓰는 조각 판 = 기존 여덟 `art://chunk/<원천>-chunks@v3`(qagen 대량 단계와 같은 판 = 지금 승인판) + 새 단계 `chunk_cpt` 의 다섯(`police-journal-md-chunks`·`aihub-criminal-chunks`·`aihub-admin-chunks`·`aihub-019-chunks`·`aihub-115-chunks` — 승인 뒤 `@approved`). blend 단계를 지을 때 `chunks` 목록에 이 열셋을 같은 판으로 넣어야 함(판이 다르면 시작 전 거부). 조상 정제 문서(`clean`)는 blend 의 `corpus` 에 있어야 함(`inputs.chunk_lineage`).
3. **레코드 칸**(㉠ 회차 8·9 건조 실행 산출): `attach{doc_id, chunk_id, chunk_sha256, at}` · `qa{form, question, answer, evidence{start, end, text}, (options — article_number), (target — 참거짓·빈칸)}` · `flags{judged_task_like, structural_2hop, model_generated=false}` · `meta{source, source_doc_id, unit_key, exposure_key, fact_key, group_id, rule_version="cpt-rule-1", split, qa{question, answer}}`. 3 의 사본 표 대조는 `qa.form` + `flags` 두 칸.
4. **mix 코드에서 바뀔 곳**(M2′ 회차 목록 — 위 7 을 구체화): ① `tool.toml` `[[consumes]]` 새 역할 `rule_qa`(cpt_qa_jsonl, 여럿, `commands = ["blend"]`) · `derived` 의 commands 를 `["cpt"]` 로 · `binidx` 산출 parents 에 `rule_qa`(carries_rights, optional) ② `blendmix.py` 의 입력 타입 표(지금 `"derived": "training_jsonl"`)·`ctx.of("derived")` 여러 자리(잇기·문서 수지·권리·계보·사후 재셈)를 `rule_qa` 로 · 규칙 문답 잇기(`_rule_chunk` — `unit_key` → 조각)를 `attach.chunk_id`·`chunk_sha256` 대조로 바꾸고 `rule_qa_doc_end` 장부 칸은 0 고정 또는 지움 ③ `RULE_FORMS` 를 생산자 `cptforms.CPT_FORMS_V1` 과 같은 15 꼴로(사본 — 두 표 대조 시험 TS-22 짝) ④ 같은 사실 열쇠 = 레코드 `meta.fact_key` 그대로 · `mix.qa_attach.dup_rule_by_form` measure ⑤ 렌더 `cpt-qa-plain-2`(보기 꼴) · 참거짓 꼴은 근거 줄 늘 냄 ⑥ precheck `inputs.rule_qa_chunks_same` · `inputs.instruction_types_excluded` 에 `rule_qa` 더함.
5. **양**(㉠ trainset 회차 8·9 건조 실행 — 상한 안 규칙만 붙는 쓰임은 trainset.md §19.8 둘째 표; 회차 9 의 AI Hub 이름 고침(D2-0536 ②)으로 형사·행정은 문서 안 사건명 칸이 있는 결정례만 남아 레코드가 크게 줄었음 — trainset.md §18.11). 비판정 꼴이 넷 미만으로 떨어진 갈래가 생기면 그 갈래는 blend 에 잇지 않음(배선 규칙 — §19.8 읽는 법 1, 멈추지 않게).

## 24. 구현 절 — 판 7 회차 M3 `rl`(2026-11-18, tool-builder) — 계약 문안은 §19.4.3 그대로, 이 절은 구현이 정한 것과 남은 물음

> 만든 것: 명령 `rl`(→ `mixed_rl_tasks` + `mixed_preference_jsonl` — 한 실행에서 산출 둘, 각각 열쇠·manifest·measures·`exposure.jsonl.zst`), 코드 `tools/mix/src/pmodel_mix/rlmix.py`·`params.py`(`RlParams` — 합집합 `MixToolParams` 에 더함)·`checks.py`(measure 집합·명령 분기)·`cli.py`. 시험 `tools/mix/tests/{rl_fixture,test_rl_mix}.py`(25건 — 정상 경로·결정성·재사용·끊고 재개·외부 쌍 상한·음성 대조·선언 대조). `cpt`·`count`(동결)·`sft`·`blend` 의 동작·산출 바이트는 그대로.

### 24.1 입력·출력의 구현 꼴

- 소비 역할: `tasks`(rl_tasks, 여럿, 필수) · `pairs`(preference_jsonl, 여럿, 필수) · `pairs_external`(preference_jsonl, 여럿, 선택) · `verifier`(검증기 묶음, 필수) · `registry` · `registry_v01` · `blocklist` · `blocklist_add`(하나 이상 — §19.4.4). tokenizer 는 받지 않는다(§19.2 「보존·차단 넷」 — 레코드를 토큰으로 셀 규칙이 없음).
- 산출 역할: `tasks_mixed`(`mixed_rl_tasks`) · `pairs_mixed`(`mixed_preference_jsonl`). status.json 에 둘 다 적고, 「재사용」은 둘 다 이미 있을 때만(하나만 있으면 둘 다 다시 씀 — 같은 내용이면 같은 완성본으로 합쳐짐). 산출마다 열쇠(본문 role 이 다름)·`exposure.jsonl.zst`(과제 = `by_channel.rl`, 쌍 = `by_channel.pref`)·measures 를 따로 가진다.
- 산출 레코드 = 입력 레코드 그대로 + `meta.mix{bucket, repeat, input}`. 과제 bucket = `task.family`, 쌍 bucket = `rule`(trainset 규칙 쌍) | `external`(외부 쌍), `repeat` 은 늘 0(rl 은 반복하지 않음 — §19.4.3 에 반복 규칙이 없음), `input` = 입력 키(`tasks[0]`·`pairs_external[1]` …). 사후 검사가 `meta.mix` 를 뺀 나머지가 입력과 같은지 대조한다.

### 24.2 설계 범위 안의 결정(장부 「설계 범위 안의 결정」 후보 — 조율자가 올림)

1. **우연 정답률 문턱 = 코드 상수 0.25**(`RL_CHANCE_MAX`): trainset 계약 상수(trainset.md §6.3 · `tools/trainset/src/pmodel_trainset/build.py` 의 `CHANCE_MAX`)와 같은 값이고 config 에는 두지 않는다(`rl.rlvr_rewards` 주석 「두 곳 기재 금지」). 두 곳이 어긋나지 않게 시험이 대조한다(`test_chance_threshold_matches_trainset`). 넘는 과제가 하나라도 있으면 **입력 결함으로 거부**(`input_invalid`, 검사 `inputs.rl_chance`) — 몫을 맞추려고 넘는 과제를 빼 주지 않는다(trainset 이 이미 걸렀어야 하는 것이라 그 틈이 보여야 함). 경계: 0.249 는 받고 0.25 는 거부(시험).
2. **「결정적 과제만」의 판정**: 과제의 `(verifier_ref, verifier_sha256)` 가 받은 묶음의 검증기에 있고, 그 `ref` 가 별칭표의 `reward.family` 항목에 들어 있어야 한다(보상 갈래와 검증기가 어긋난 과제·형식 보상 `format-1` 처럼 별칭이 없는 검증기를 가리키는 과제는 거부). 묶음 모든 검증기의 사전 검증 셋 통과율이 1 이어야 한다(types.toml `verifier` requires). 혼합은 검증기를 실행하지 않고 `reward.gold_passes` 도 다시 돌리지 않는다(소비자 rl 몫 — §19.4.3·§19.8). 입력 검사 `inputs.verifier_in_bundle`, 산출 사후 검사 `reward.verifier_in_bundle`.
3. **외부 쌍 몫의 정의와 집행**: 몫 = 외부 쌍 수 ÷ (규칙 쌍 + 외부 쌍)(「선호 학습 안」 몫 — 계약 글자 그대로), 상한은 오차 0. 넘으면 허용 수 ⌊s × 규칙 쌍 ÷ (1 − s)⌋ 만 남기고 sha256(`<mix.seed>:<입력 키>␟<id>`) 순 끝에서 덜어낸다(장부 사유 `external_cap`). D2-0116 ⑪ 의 「규칙 파생 쌍 대비」(외부 ÷ 규칙)와 분모가 다르다 — 계약 물음 ①. **→ 2026-11-18 사람 결정 D2-0532 ② 로 바뀜: 몫 = 외부 ÷ 규칙 쌍, 허용 수 ⌊s × 규칙 쌍⌋(§25.1).** 상한이 `pending` 이면 외부 쌍을 준 실행은 `param_value_missing`, 주지 않은 실행은 외부 0 건으로 적는다(`mix.shares.external_pairs` 의 `nominal` 은 받은 글 그대로 `"pending"`, `ok` 는 외부 0 일 때 참).
4. **외부 쌍 입력은 계보를 요구하지 않는다**: 변환기·계약이 없어(§19.2 「변환기는 아직 없음」) 코퍼스 parent 도 `meta.source_doc_id` 도 `meta.qa` 도 없을 수 있다고 보고, `record.lineage`·parent registry 대조에서 뺀다. 보존 단위(v0 어김은 입력 결함, v0.1 추가 단위는 거름)·차단목록·원천 제외는 외부 쌍에도 건다 — 차단 열쇠는 `meta.qa` 가 없으면 마지막 user 턴(질문)·chosen 글(답)로 만든다. `pair.kind` 는 규칙 쌍에서는 enum(`abstain_preferred`·`answer_preferred`), 외부 쌍에서는 비지 않은 글(계약 물음 ②).
5. **생각 구간 검사**(`rl.external_preference.thinking_span_in_loss` = false 일 때만): 쌍의 턴마다 `<think>`·`</think>` 가 열고 닫는 짝이 맞는지만 본다(어긋나면 `inputs.thinking_span`, 값이 true 면 검사 없음 — 시험이 양쪽을 대조). 마스킹은 학습 도구 rl 몫이고, 짝이 맞는 구간을 가진 쌍의 수는 `mix.rl_pairs.thinking` 에 센다.
6. **기권률 보고용 표지**: 입력 레코드를 그대로 두고(`pair.kind`·`task.form = unanswerable`) 산출에서 센 값을 `mix.rl_abstention` 으로 적는다 — 과제 = {독해 갈래 수, 답 없음 수, 몫}, 쌍 = {기권 선호·답 선호·그 밖·기권 선호 몫}. 분모 0 이면 몫은 null. config `rl.report_abstention_rate` 는 보고 쪽 값이라 혼합이 읽지 않는다(처분 표 owned 밖).
7. **산출 0 건은 실패**: 거름·상한 뒤 과제 또는 쌍이 0 건이면 시작을 거부한다(`input_invalid`, 상한이 원인이면 `share_unmet` — 검사 `inputs.shares_feasible`). 입력 하나가 0 건인 것(예: 민사 과제 0 건)은 허용하고 장부 `by_input` 에 `in 0` 으로 남긴다.
8. **id 겹침**: 과제 입력들 사이, 쌍 입력들 사이에 같은 `id` 가 있으면 입력 결함(산출은 id 하나에 레코드 하나, `record.id_unique`).
9. **장부·노출**: `mix.rl_ledger` = 입력 레코드 단위, `in = out + Σ dropped`(사유 `excluded_source`·`exclude_doc_v01`·`registered_unit_v01`·`blocklist`·`external_cap`) 가 총합·입력별·산출별로 닫힌다. 노출 장부는 산출마다 따로이고 CPT·SFT·RL·선호 합산은 하지 않는다(§19.5 — 합산은 보고 쪽).
10. **표본 실행(`limit`)**: sft 와 같다(표본 입력은 전부, 전체 입력은 id 해시 순 앞 N). 외삽은 고정 몫(입력 적재·보존·차단·검증기 묶음·정제 문서 계보 색인)에 비율을 곱하지 않는다(`fixed_seconds`·`fixed_rss_mb`) — 정제 문서 전체를 읽는 계보 색인이 실행 시간의 거의 전부라 이것을 고정 몫으로 잡지 않으면 외삽이 수백 배 부풀려진다(첫 건조 실행에서 보고 고침). 같은 실행 안에서 계보 색인은 입력마다 한 번만 읽고 사후 검사가 다시 쓴다(입력은 content_id 로 못 박힌 불변이라 같은 바이트 — 단독 `postcheck` 는 항상 다시 읽음).
11. **선언 변화**: `tool.toml` — 명령 `rl`·소비 넷(`tasks`·`pairs`·`pairs_external`·`verifier`)·산출 둘·`registry_v01`/`blocklist`/`blocklist_add` 의 명령 목록에 `rl` 더함·precheck 항목 셋(`inputs.rl_chance`·`inputs.verifier_in_bundle`·`inputs.thinking_span`)·`check_prefixes` 에 `reward`·`pair` 임시 선언(types.toml 의 `mixed_rl_tasks`·`mixed_preference_jsonl` 이 아직 자리표시)·`[config_reads]` 에서 `planned_commands` 를 지우고 처분 `rl` 읽음 4(`excluded_sources`·`seed`·`external_preference_max_share`·`thinking_span_in_loss`)·measure 이름 넷(`mix.rl_ledger`·`mix.rl_tasks`·`mix.rl_pairs`·`mix.rl_abstention`) 신설. 공용 measure 일곱(`mix.shares` 등)의 뜻은 「(sft·rl)」 로 넓힘. `tests/test_census.py::test_measure_names_declared_in_tool_toml` 가 rl 의 이름 집합을 합집합에 더하게 한 줄 고침(test-engineer 확인 요청).

### 24.3 실데이터 건조 실행(㉠ 2026-11-18, 그림자 출력 루트 — output/ 에 쓰지 않음)

입력: trainset 원천별 실산출 표본(`--limit 200` — 과제 8,459·10개, 쌍 10개), 검증기 묶음 `trainset/trainset-verifiers/d69f9a41842a`(vf-3), 보존 v0 `8b1408a33847`·v0.1 `a2c512702d56`, 차단목록 `blocklist-v01/b73ea20ab176`(같은 파일, parent 를 v0.1 로 다시 맨 사본 — §21.4 ①), 덧붙는 차단목록은 빈 파생 층 하나. 설정은 저장소 config 그대로(`rl.external_preference.max_share = pending` → 외부 쌍 없음).

| 실행 | 결과 | 시간 · 최대 메모리 |
|---|---|---|
| 저장소 config 그대로(`limit` 200 — 입력이 표본이라 소비도 표본 실행) | **끝남**, 사후 검사 통과(산출 둘 + 단독 `postcheck`). 과제 8,459 → 8,459(거름 0) · 쌍 32 → 32(규칙 쌍 — 기권 선호 16·답 선호 16, 외부 쌍 0 = 상한 pending 이라 몫 0 으로 기록) · 우연 정답률 최대 0.196(문턱 0.25 — 문턱 넘는 과제 0) · 검증기 소속 위반 0 · 처분 표 읽지 않는 잎 0(읽음 78·격자 3·다른 명령 2·다른 도구 2) | 166초 · 최대 1.1 GB(첫 판은 사후 검사가 정제 문서 계보 색인을 셋 더 읽어 425초 — 캐시로 고침, 산출 content_id 는 두 판이 같음) |

- 과제 구성: 갈래 norm 6,104 · calc 1,500 · reading 520 · case 290 · label 45, 꼴 mcq 4,724 · date 1,500 · cloze 1,272 · span 480 · set 238 · open 132 · polarity 97 · unanswerable 16, 원천 law 7,472 · 그 밖 9 원천 987, 검증기 exact-1 7,604 · mrc-1 520 · set-f1-1 238 · issue-1 97. 독해 과제 520 가운데 답 없음 16(3.1%) — 쌍 쪽 기권 선호는 50%(trainset 이 쌍을 1:1 로 짓는 규칙).
- **거름 경로는 실데이터로 보지 못했다**: 표본에서 보존 목록 v0.1 이 v0 에 더한 단위 0 · 차단목록 적중 0 이라 `excluded_source`·`exclude_doc_v01`·`registered_unit_v01`·`blocklist` 가 모두 0 — 합성 시험(손 셈 거름 표본)으로만 확인했다.
- **독립 자**: 입력 과제·쌍 레코드를 원천 산출에서 직접 센 값(8,459·32)이 산출 수와 같고, 입력 id 전부가 산출에 있다(data-engineer 가 전수로 재계산해 통과: 누락·추가·중복·바이트 차이 0, 검증기 sha·별칭 위반 0, 쌍 1:1·chosen ≠ rejected·「답 없음」이 기권 쪽, 기한 계산 정답 3건 손 확인 맞음).
- **외삽·메모리**: 산출 measure 의 외삽(약 4.4 시간·메모리 813 GB)은 상류 최대 비율(MRC 1,853 배)을 모든 입력에 곱한 보수적 상한이라 믿지 않는다. 직접 잰 값(㉠): 입력 과제 8,459 행 적재 52.7 MB(행당 6.4 KB), 깊은 복사 +16 MB, 계보 색인 적재 후 677 MB(고정 몫), 시간 중 144초가 정제 문서 계보 색인(고정 몫). 전체 규모 어림(㉡ 표본 과제 수 ÷ 200 × trainset 원천별 전체 단위 수 — 법령 5,628 단위 → 약 21만, 독해 셋 각 약 30만·실선형 가정): **과제 약 131만·쌍 약 5.9만**. 지금 구조는 입력·산출·사후 검사에 레코드 사본을 모두 들고 있어(행당 약 26 KB — 입력 한 벌 + 산출 복사 + 사후 검사 둘) 전체 과제에 약 35 GB — 실규모 전에 「계획은 키·id 만, 쓰기·사후 검사는 입력을 흘려 읽음」으로 바꾸는 회차가 필요(§21.4 ⑤ 와 같은 문제, 계약 물음 ⑧).

### 24.4 계약 물음·어긋남(contract-designer — 고르지 않음)

1. **외부 쌍 몫의 분모**: §19.4.3 「외부 선호 쌍 몫 ≤ max_share」(선호 학습 안 몫)와 D2-0116 ⑪·config 주석 「규칙 파생 쌍 대비」(외부 ÷ 규칙)가 다르다. 구현은 글자 그대로 전자. 선택지: (a) 그대로(외부 ÷ 전체) (b) 외부 ÷ 규칙으로 계약을 고침(같은 상한 값이면 (a) 가 외부 쌍을 더 많이 허용: s = 0.3 이면 (a) 외부는 규칙 쌍의 43%(전체의 30%)까지, (b) 는 규칙 쌍의 30%(전체의 23%)까지). **→ 닫힘: D2-0532 ② (b)(§19.4.3·§25.1).**
2. **외부 쌍 레코드 꼴**: 변환기 계약이 없어 `meta.source_doc_id`·`meta.qa`·`pair.kind` 의 값 집합을 정할 수 없다(types.toml `preference_jsonl` 은 규칙 쌍 전용 enum). 지금 구현은 4번 결정처럼 최소 칸만 요구. 외부 변환기 계약(trainset 판 2 일반 원천 회차)이 정해지면 이 검사를 그 꼴로 좁힌다.
3. **생각 구간 표시의 기록 자리**: 「구간 경계는 4d 어댑터가 기록」(config 주석 D2-0117 ⑬)인데 쌍 레코드 칸에 그 자리가 없다. 구현은 글 안 `<think>` 짝만 본다. 선택지: (a) 그대로 (b) 쌍 레코드에 `meta.pair.thinking_spans` 같은 칸을 계약에 더하고 그 칸을 검사.
4. **과제 몫 키(D3)**: 판 7 은 몫을 정하지 않고 갈래별 수를 `mix.rl_tasks` 로만 센다(구현 그대로). 실표본(아래) 에서는 법령 과제(조 번호·빈칸·기한 계산)가 88%(법령 7,472 / 8,459) 로 다수 — 갈래 몫 키가 필요한지는 사람 판단.
5. **노출 집중 관찰**: 법령 한 조문(`exposure_key` = `law:<문서>#제N조`)에 기한 계산·조 번호 과제가 100~201 건씩 몰린다 — 노출 50 건 이상 열쇠 13 개가 과제 1,501 건(18%), `mix.exposure.max_count` 201. 노출 장부는 이를 드러내기만 하고 혼합은 거르지 않는다(과제 몫·노출 상한 키가 없음 — D3). data-engineer 확인: 열쇠 하나에 한 조문의 기한 규칙 하나가 12개 문장 틀 가운데 붙고 날짜만 바꿔 100건씩 찍어낸 변형이며(완전히 같은 문제는 아님 — 날짜를 가리면 930가지), 형사소송법 한 법이 7개 조에 700건. 열쇠 5,810 개 중 13 개가 과제의 17.7%. 선택지: (a) 그대로(보고만) (b) 노출 열쇠 단위 과제 수 상한 키를 계약에 더함 (c) trainset 쪽에서 조문당 변형 수를 줄임(trainset 계약 안건). 추천 (b) 또는 (c) — 같은 규칙·조문이 100~200번 반복되면 보상 평균이 그 조문에 쏠리고 날짜만 바뀐 문항은 정보량이 거의 늘지 않는다. **→ 닫힘: D2-0532 ① (b) 상한 30(§19.1 D4·§25.1).**
6. **`eval_marked_residual`·`eval_similar`**: sft 와 같이 rl 입력에도 표시(clean_marks)·`meta.gen.flags` 가 없어 null(재지 않음). 선택지는 §20.3 의 (a)(b)(c) 와 같다.
7. **types.toml 자리표시**: `mixed_rl_tasks`·`mixed_preference_jsonl` 을 §19.8 제안(검사 이름 — 위 선언 11)으로 채우면 `check_prefixes` 의 `reward`·`pair` 를 지운다(contract-designer·test-engineer).
8. **실규모 구조**(설계 범위 — 다음 회차): 지금은 입력 레코드·산출 사본·사후 검사의 입력 대조 사본을 모두 메모리에 둔다(위 건조 실행 — 전체 과제에 약 35 GB 어림). 전체 규모 전에 계획을 id·열쇠만으로 세우고 쓰기·사후 검사는 입력을 흘려 읽게 바꾸는 회차가 필요하다(blend §21.4 ⑤ 와 같은 문제). **→ 이 회차가 함(D2-0532 ③ — §25.2).**
9. **차단목록 parent**: §21.4 ① 이 rl 에도 그대로다 — 실산출 `pbench/blocklist-v01` 의 parent 가 v0 라 rl 도 실데이터에서 `inputs.blocklist_parent` 로 거부한다(건조 실행은 같은 파일을 v0.1 에 다시 맨 그림자 사본). 선택지는 §21.4 ① 과 같다.

10. **과제 꼴 이름**(trainset 몫 — 보고): 법령 `article_number` 4,700 건은 `task.form = mcq` 인데 프롬프트에 보기가 없는 주관식 회상 문항이다(data-engineer 확인 — 우연 정답률은 0.0 이라 점수에는 영향 없음, 이름만 어긋남). 혼합은 꼴 이름으로 거르지 않아 영향 없음. 선택지: trainset 계약에서 꼴 이름을 실제와 맞춤.

### 24.5 v1 에서 가져온 것·버린 것(D2-0054 — v1 `pipeline/stages/s12_reinforce/run.py` 의 프롬프트 풀·RL 사슬 부분을 읽음)

- 가져온 것: ① 프롬프트 풀을 **기록 단위**로 가른다(`_record_holdout` — 같은 기록의 과제가 양쪽에 갈리지 않게) → rl 은 노출 열쇠(`exposure_key` — 같은 원천 단위·QA)별 노출 횟수를 장부로 남기고 보존 단위·차단목록을 레코드·원천 문서 단위로 다시 건다. ② 선호 쌍은 `{prompt, chosen, rejected}` 한 꼴로 모은다(`rlaif` 의 preference_pairs) → 산출도 그 세 칸을 그대로 둠.
- 버린 것: 정책 모델로 굴려 보고 난이도로 거르는 필터(`_difficulty_filter` — 모델 실행이 필요해 결정적 혼합에 둘 수 없음; 우연 정답률 문턱은 trainset 이 규칙으로 계산한 값으로 대신), 단위마다 평면 보상·판정 모델을 정하는 실행 코드(보상은 검증기 묶음이 갖고 혼합은 소속만 확인).

## 25. 구현 절 — 판 7 M3 후속(사람 결정 D2-0532 ①②③, 2026-11-18, tool-builder) — 계약 문안은 §19.1 D1·D4·§19.4.3 그대로, 이 절은 구현이 정한 것과 남은 물음

> 만든 것: ① rl 노출 열쇠당 과제 상한 ② rl 외부 쌍 몫의 분모 = 규칙 쌍 ③ sft·blend·rl 실규모 구조(계획은 id·열쇠·토큰 수만, 쓰기·사후 검사는 입력을 다시 흘려 읽음). 코드 `rlmix.py`·`sftmix.py`·`blendmix.py`·`params.py`(`RlParams.max_tasks_per_exposure_key`)·`shards.py`(`write_jsonl_lines_zst` — 같은 바이트), 선언 `tool.toml`(`[config_reads]` owned `rl.mix`·처분 D4·파라미터·measure 뜻 문안), config `recipes/police/config/rl.yaml`(`rl.mix.max_tasks_per_exposure_key: 30`), cf1 선언(`packages/pmodel-testing/tests/test_p1_close_te.py` NEW_KEYS_SINCE_BASE 한 줄), 시험 `tests/test_rl_mix.py`(상한·분모)·`tests/test_scale_golden.py`(전/후 바이트 골든·바깥 정렬). **cpt·count 는 손대지 않음**(동결 — 바이트·「끝남(호환)」 유지).

### 25.1 rl 후속 ①②(D2-0532 ①②)

1. **노출 열쇠당 과제 상한**: 설정 `rl.mix.max_tasks_per_exposure_key`(값 30 — D2-0532 ①, 설정 자리는 sft 의 `sft.mix.*` 와 같은 꼴로 `rl.mix.*` 를 새로 둠 → `[config_reads].owned` 에 `rl.mix` 더함, 처분 `rl:max_tasks_per_exposure_key` — §19.1 D4). 파라미터는 1 이상 정수, null 이면 `param_value_missing`(기본값으로 대신하지 않음). 집행: 거름(원천 제외·v0.1·차단) 뒤 남은 과제를 `meta.exposure_key` 별로 모아 상한을 넘는 열쇠는 sha256(`<mix.seed>:<입력 키>␟<id>`) 순 끝에서 덜어냄(장부 사유 **`exposure_cap`** — `REASONS` 에 더함, 쌍 산출은 늘 0). measure 는 새 이름을 만들지 않고 `mix.shares` 의 과제 규칙 **`tasks_per_exposure_key`**{nominal, realized = 열쇠당 과제 수 최댓값, numerator = 같은 값, denominator null(몫이 아니라 건수), tolerance 0, keys_over(상한으로 덜어낸 열쇠 수), dropped(덜어낸 과제 수), ok}로 둠(§19.5 「명목과 실현을 나란히」). 사후 검사는 산출만 읽어 열쇠당 최댓값을 다시 세고 measure 와 대조·상한 넘음을 거부하며, `dropped` 를 장부 `dropped.exposure_cap` 과 대조(산출만으로는 덜어낸 수를 셀 수 없음).
2. **외부 쌍 몫의 분모 = 규칙 선호 쌍**(D2-0532 ②): 몫 = 외부 ÷ 규칙 쌍, 허용 수 = ⌊s × 규칙 쌍⌋(옛 판 ⌊s × 규칙 ÷ (1 − s)⌋), `granularity` = 0.5 ÷ 규칙 쌍. §19.4.3·§19.1 D1·tool.toml `mix.shares` 뜻 문안을 고침. fixture(규칙 12·외부 4, s = 0.3) 에서 외부 4 → 3(덜어냄 1 — 옛 분모면 4 모두).
3. **음성 대조**(시험 `test_exposure_key_cap_drops_from_order_end`): 같은 조문 과제 5 개에 상한 30 → 덜어냄 0 · 2 → 순서 앞 2 개만 남고 3 개 `exposure_cap` · null → 시작 거부 · measure 명목을 1 로 고쳐 사후 검사에 넘기면 `mix.shares_recount` 로 잡음. 분모는 `test_external_cap_drops_from_order_end`(s = 0.1 → 외부 1)·종단 시험(s = 0.3 → 외부 3).
4. **실데이터**(㉠ 2026-11-18, 아래 §25.4 그림자 실행): 상한 30 이 **13 열쇠·과제 1,111 개**를 덜어냄(8,459 → 7,348), 노출 최댓값 201 → 30. D2-0532 ① 의 「13 열쇠에 과제 1,501」과 맞음(13 × 30 = 390 남김 → 1,501 − 390 = 1,111).

### 25.2 실규모 구조 ③(D2-0532 ③ · §21.4 ⑤ · §24.4 ⑧)

| 명령 | 계획이 들고 있는 것(옛 판 → 이 판) | 쓰기 | 사후 검사 |
|---|---|---|---|
| rl | 입력 레코드 사전 전부 + 산출 깊은 복사 → **가벼운 Rec**(id·입력·원천·갈래·순서·노출 열쇠·내용 셈 칸 6 개) | 샤드 경계·서명은 계획 id 로 미리 셈, 본문은 입력마다 다시 흘려 읽어 고른 것만 `meta.mix` 를 붙이고 id 로 합침(heapq.merge — 입력은 id 오름차순, 산출 id 는 서로 다름) | 산출을 한 번 흘려 읽으며 꼴·보존·차단·계보·몫을 셈, 입력 대조는 레코드 지문(`meta.mix` 를 뺀 정규 JSON sha256)으로 — 입력을 다시 흘려 읽어 맞춤 |
| sft | 같음(가벼운 Rec — 노출 열쇠·`eval_similar` 표지 칸 더함) | 반복 사본 id(`~r<k>`)가 입력 id 순서를 깨므로 **바깥 정렬**(판 `SPOOL_ROWS` = 2만 줄 — 넘으면 정렬된 판을 부분 산출 폴더 `spool/` 에 내렸다 합침). 긴 응답 토큰·근거 토큰(`mix.evidence_tokens`)도 다시 흘려 읽으며 셈 | rl 과 같음(반복 사본은 같은 입력 레코드 지문을 공유 — 사본끼리 다르면 잡음) |
| blend | 문서 글 + 조각별 토큰 배열(4 바이트/토큰) + 문항 글·토큰 → **조각 경계·끝 두 글자·조각별 토큰 수·법령 조 머리 위치**·문항의 앞 이음별 토큰 수 | 입력을 다시 흘려 읽어 계획에 든 문서(조각별)·붙인 문항(쓰이는 앞 이음별)만 토큰화해 부분 산출 폴더의 임시 저장(`spool/tokens.i32`)에 쓰고, 등장(계획 순서)은 거기서 읽어 이음(같은 문서의 반복 등장은 한 벌). 문서 목록 줄은 사전 대신 dumps 한 글로 | `docs.jsonl.zst` 을 한 번 흘려 읽어 셈만 모으고, bin 은 mmap 으로 문서 경계만 읽음(재토큰화 검사는 구간마다 앞 8 등장 — 그 글만 쓰기 때 붙잡아 둠) |

- **바이트가 같은 까닭**: 산출 직렬화가 열쇠 정렬(`shards.dumps`)이라 사전 열쇠 순서와 무관하고, 정렬 결과·토큰열이 같음(토큰화는 글마다 같은 결과 — encode_batch 묶음 크기와 무관). 조각 덮음 검사는 「조각 글 = 문서 글[start:end]」를 글 지문(sha256)으로 같게 봄. 문항 앞 이음은 조각 끝 두 글자로 정해지고(첫 문항) 그 뒤는 늘 「」(앞 문항이 「\n\n」 으로 끝남) — 옛 판의 `_lead(prev)` 와 같은 값.
- **쓰기 때 다시 읽은 토큰 수가 계획과 다르면 멈춤**(`postcheck_failed` — 입력이 실행 중에 바뀐 경우): rl·sft 는 샤드의 id 목록, blend 는 조각·문항 토큰 수를 계획 값과 대조.
- **실패 때 문제 목록**: 통과하는 실행의 산출은 같지만, 실패하는 실행의 문제 목록 순서·개수는 옛 판과 다를 수 있음(사후 검사가 한 번 훑기로 모으고 입력 대조를 뒤에 붙임 — 같은 검사 이름은 다 나옴).

### 25.3 전/후 바이트 동등(㉠ 2026-11-18)

- **fixture 골든**(`tests/test_scale_golden.py`): 같은 fixture 입력으로 기준 소스(커밋 3287b92 의 `tools/mix/src`)를 돌린 content_id — sft 기본·sft 200 건(반복 사본 섞임)·blend(예산 맞춤) — 와 rl 레코드·노출 파일 sha256(외부 쌍 몫 0.5 — 두 분모 모두 외부 4 개를 받는 값)을 박제. 새 소스가 모두 같음.
- **작은 경계 대조**(개발 스크립트 — 기준·작업 소스를 같은 입력으로, 경계 상수만 작게): sft 샤드 7 줄·바깥 정렬 판 5 줄(200 건 → 29 샤드·판 40 개), blend 조각 3 문서, rl 샤드 5 줄 — 산출 파일 전부 같음. measures 도 같음(다른 것은 `mix.config_reads.read` +1 — 새 처분 잎 `rl.mix.max_tasks_per_exposure_key` 를 읽음으로 셈, rl 은 새 규칙·장부 칸).
- **실데이터 rl**(그림자 루트, 상한을 사실상 끔): 과제·쌍 레코드와 노출 장부 바이트가 기준 소스와 같음.

### 25.4 실데이터 건조 실행 — 전/후 메모리·시간(㉠ 2026-11-18, 그림자 출력 루트 `work/mxs/shadow` — output/ 에 쓰지 않음, 토큰화 스레드 16)

입력: rl·sft = trainset 원천별 실산출 표본 10 개(과제 8,459·규칙 쌍 32 / 지시학습 9,326 — `limit` 200), blend = 정제 법령·판례·논문·경찰 매뉴얼 + 도서·peS2o·FineMath(입력마다 문서 id 해시 순 앞 2,000 — `limit` 2000), 표시 판 `clean-marks/9cb2b5758314`, 조각 `law-chunks/4a3203caaaef`, 문답 `qagen-bulk-refilter-law/88afc2627b42`, 보존 v0 `8b1408a33847`·v0.1 `a2c512702d56`, 차단목록 `blocklist-v01/c071258a33a6`(같은 파일을 v0.1 에 다시 맨 그림자 사본 — §21.4 ①), 토크나이저 Qwen3.5-9B. 그림자 덮어쓰기(사람 값 아님 — 경로를 끝까지 지나게): sft 는 일반·안전 몫 0·경찰 몫 하한 0·긴 응답 상한 8192·도메인 목록 = 표본 원천(017 뉴스 MRC 빼고)·총 건수 18,626(같은 실행이 알린 최대), blend 는 장르·회의록 표 비움·꼴 몫 상한 1·예산 64,770,763(같은 실행이 알린 실현 총 토큰). 시간·최대 메모리는 `/usr/bin/time -v`(한 프로세스).

| 명령 | 기준 소스(HEAD) | 이 판 | 산출 바이트 |
|---|---|---|---|
| rl(상한 사실상 끔 — 바이트 대조용) | 166.5 초 · 1,143 MB | 168.9 초 · 1,010 MB | 레코드·노출 파일 같음 |
| rl(저장소 config — 상한 30) | — | 167.6 초 · 1,009 MB | 과제 8,459 → 7,348(13 열쇠·1,111 덜어냄), 쌍 32 그대로 |
| sft(총 18,626 — 반복 사본 섞임) | 241.5 초 · 1,307 MB | 243.5 초 · 1,109 MB | content_id 같음(산출 18,254 줄) |
| blend(계획만 — 예산 null) | (§21.3 첫 판 16 분 · 11.2 GB — 다른 날 다른 설정) | 809 초 · 7.17 GB | — |
| blend(예산 맞춤 — 쓰기·사후 검사까지) | 812.7 초 · 8.72 GB | 1,380 초 · 7.87 GB | content_id 같음(bin 2억 5,908만 바이트 — main·anneal) |

- 표본 규모에서는 메모리가 거의 다 고정 몫이다(rl·sft = 정제 문서 계보 색인 약 0.7 GB, blend = 표시 판 적재 약 4 GB + 보존·차단 집합). 줄어든 몫(rl 133 MB · sft 198 MB · blend 0.85 GB)은 레코드·문서 본문 사본이 빠진 만큼이다.
- **시간은 blend 만 늘었다(+70%)**: 쓰기 때 정제 입력의 표시 뷰를 한 번 더 흘려 읽기 때문(표본 실행이어도 입력 전체를 읽음 — 계획 때 두 번 · 쓰기 때 한 번). rl·sft 는 같음(입력이 작음).
- 레코드당·문서당 메모리(㉠ tracemalloc — 같은 표본): rl 과제 레코드 사전 5.8 KB/건 → 가벼운 Rec 0.32 KB/건, sft 6.0 KB → 0.28 KB. blend 문서(입력마다 앞 300 문서 — 무작위 표본 아님): 옛(글 + 토큰 배열) 법령 53.4 KB · 판례 9.5 KB · 논문 113 KB · 경찰 매뉴얼 119 KB · 도서 0.8 KB · peS2o 5.7 KB · FineMath 16.1 KB → 새(가벼운 Doc) 0.29~0.42 KB(조각이 있으면 조각마다 약 0.5 KB 더함).

### 25.5 전체 규모 메모리 어림

어림(㉠ 위 문서당·레코드당 측정 × 규모 — 규모의 출처는 칸마다 적음). 고정 몫(표시 판·계보 색인·보존·차단)은 옛 판과 같아 빼고 본다.

| 명령 | 규모 | 옛 판(본문을 메모리에) | 이 판 |
|---|---|---|---|
| blend | 정제 입력 「in」 문서 수(㉠ 각 산출 measures `prep.flow_docs.in` — 제외 전 상한): 법령 51,584 · 판례 121,708 · 논문 24,343 · 경찰 매뉴얼 1,351 · 도서 4,578,002 · peS2o 299,366 · FineMath 669,964 | 글 + 토큰 약 23 GB(법령 2.8 · 판례 1.2 · 논문 2.8 · 매뉴얼 0.2 · 도서 3.7 · peS2o 1.7 · FineMath 10.8) + 고정 | 가벼운 Doc 약 2.0 GB(도서 1.5 — 문서 수가 많음) + 법령 조각 83,637 × 0.5 KB ≈ 0.04 GB + 쓰기 때 문서 목록 줄 약 1 GB(등장 수 비례) + 고정. 토큰 임시 저장은 디스크(계획에 든 문서·문항 토큰 × 4 바이트 — 예산 10억 토큰이면 약 4 GB, 부분 산출 폴더) |
| rl | 과제 N 건(전체 규모 N 은 §24.3 어림 약 131만 — ㉢ 앞 회차 값, 직접 확인 필요) | N × 약 16~23 KB(입력 사본 + 산출 깊은 복사 + 사후 검사 사본 둘 — 표본 실측 줄어든 몫 15.7 KB/건) → 131만이면 20~30 GB | N × 약 0.5 KB(가벼운 Rec + 사후 검사 지문·id) → 131만이면 약 0.7 GB |
| sft | 산출 M 줄(반복 포함) | M × 약 18~24 KB | 입력 레코드 × 0.3 KB + 바깥 정렬 한 판(2만 줄 × 약 6 KB ≈ 0.12 GB) |

- 남는 큰 몫: blend 의 표시 판 적재(약 4 GB — 정제 산출 전체의 표시라 입력 크기에 비례, 이 회차 범위 밖)와 되새김 문서 수에 비례하는 가벼운 Doc(도서 457만 문서). **시간**은 되새김 전부 토큰화(§25.7 ①)와 표시 뷰 두 번 읽기가 대부분.

### 25.6 설계 범위 안의 결정(장부 「설계 범위 안의 결정」 후보 — 조율자가 올림)

1. 노출 열쇠당 상한의 measure 를 새 이름 대신 `mix.shares` 의 과제 규칙 `tasks_per_exposure_key`(분모 null)로 둠 — measure 이름 집합·계약 시험의 이름 합집합을 바꾸지 않으려고.
2. 설정 자리 `rl.mix.*` 신설(sft 의 `sft.mix.*` 와 같은 꼴), 값은 사람 결정 30.
3. 사후 검사의 입력 대조를 「사전 동치」에서 「정규 JSON sha256 동치」로 — 둘 다 JSON 에서 읽은 값이라 뜻이 같음(1 과 1.0 은 JSON 글이 달라 원래도 다른 레코드).
4. sft 바깥 정렬 판 2만 줄, 임시 판·토큰 저장은 부분 산출 폴더(`_partial/<열쇠>/spool`) 안 — 끝나면 지우고 `P.cleanup` 이 폴더째 지움.
5. blend 쓰기 때 문서는 거름 판정·표본 id 훑기를 다시 하지 않고 표시 뷰만 흘려 읽어 계획에 든 문서 id 로 고름(계획에 든 문서는 이미 거름을 통과한 것).

### 25.7 남은 일·계약 물음(contract-designer — 고르지 않음)

1. **되새김은 채널 몫만큼만 토큰화**(§21.4 ⑤ 둘째 문장): 이 판은 메모리만 줄였고 되새김 문서는 여전히 **전부** 토큰화함(옛 판과 같음 — 시간은 입력 크기에 비례). 몫만큼만 토큰화하면 `mix.replay_plan.<채널>.eligible`(채널 전체 토큰)을 셀 수 없음 → 선택지: (a) 그대로(전부 토큰화) (b) `eligible` 을 「글자 수 어림」 또는 null(재지 않음)로 바꾸는 계약 고침 뒤 몫만큼만 토큰화 (c) 표본으로 어림. 실규모(도서 457만 문서 등 — §25.5)에서는 (b)·(c) 가 아니면 되새김 토큰화가 실행 시간의 대부분.
2. `mix.long_doc_tokens`(§21.4 ④ — 「blend 실규모 회차와 같이」)는 이 회차 범위 밖이라 아직 없음(measures 가 바뀌어 별도 회차 — 산출 바이트는 안 바뀜).
3. cpt·count 의 같은 성능 결함(§21.4 ⑥)은 동결이라 그대로.
4. test-engineer: 바뀐 시험(rl 기대값·`Rec` 생성 도움 함수의 `rec=` 칸 제거)과 새 골든을 계약·변이 시험 쪽에서 확인 요청.

### 25.8 v1 에서 가져온 것·버린 것(D2-0054)

- v1 `pipeline/stages/s12_reinforce/run.py` 의 프롬프트 풀은 기록 단위로 가르기만 하고 같은 기록·조문에서 나온 과제 수는 제한하지 않았다(§24.5) → 이 판은 노출 열쇠 단위 상한을 더함(가져온 것: 기록 단위 묶음의 생각 — 버린 것: 상한 없는 풀). v1 s06_assemble 은 조립본을 메모리에 다 올려 arrow 로 썼다(§21.5) → 이 판은 계획과 쓰기를 갈라 쓰기를 흘려 읽기로(v1 의 16.6 GPU-h 손실 사고와 같은 「메모리에만 두기」를 피함).

## 26. 판 8 문안(첫째 몫 — §27 과 같은 구현 회차 M4, 〔감사 PT10 2026-11-20〕) — `meta.qa` 없는 학습 기록의 차단 재료 · 추가 차단 목록과의 보존 목록 대조 · 근접 대조 빠짐 막기(사람 결정 D2-0544 ⑤ · D2-0546, 감사 `docs/reviews/2026-11-19_eval-s21-audit.md` S3·S9·S10, 계약 문안 2026-11-19 — 구현 대기)

> 생산자 계약 `docs/tools/eval.md` §21.2(`trainblock`)·§21.2.7(`gennear`). 본 학습 mix run(blend·sft·rl)은 아직 레시피에 없어(㉠ 2026-11-19 recipe.yaml 의 mix run 은 `cpt` 둘·`count` 하나) 이 판으로 **낡는 단계가 없다**. 동결된 `cpt`·`count` 의 출력 규칙은 바꾸지 않는다(아래 ⑥).

### 26.1 왜 — 「외부 벤치 전부 차단」이 `meta.qa` 있는 기록에만 닿음

㉠ 지금 구현: sft·blend 의 차단 대조 재료는 학습 기록의 `meta.qa.{question, answer, title}` 뿐이다(`tools/mix/src/pmodel_mix/rules.py` `block_hit_kind` · `sftmix.py` `block_source` — `meta.qa` 가 없으면 빈 글로 열쇠를 지어 사실상 대조되지 않음). rl 만 외부 선호 쌍에 「`meta.qa` 가 없으면 마지막 user 턴·chosen 글」 대체를 둔다(`rlmix.py` `blk_rec` · §24 ④). 그런데 외부 벤치 문항(HRM8K 수학 번역·MMLU-Pro·지시 따르기 벤치)이 섞여 들어올 가능성이 가장 큰 곳이 **일반 지시학습·선호 자료**이고, 그 변환기 계약은 아직 없어(trainset.md §1 「일반 지시 원천은 판 2 안건」·§24 계약 물음 ②) 기록에 `meta.qa` 가 있으리라는 보장이 없다. 그래서 감사 S3 의 두 안 가운데 **(가) 혼합이 사용자 발화로 열쇠를 짓는 안**을 택한다 — 변환기마다 `meta.qa` 를 의무로 지우는 (나)는 아직 없는 계약에 기대고, 소비자가 한 곳에서 지키는 쪽이 빠짐이 없다(설계 범위 안의 결정 — 사람 확인 불필요: 결정 D2-0544 ⑤ 의 뜻을 바꾸지 않고 집행 범위를 결정 문구에 맞춤).

### 26.2 규칙 `bm-1` — 차단 재료 읽기(sft·blend·rl 공통, 생산자 eval `gennear` 도 같은 함수의 기계 사본)

1. 기록의 `meta.qa.question` 이 비지 않은 문자열이면 **지금 그대로**(판 2 의 세 열쇠 `question`·`question_answer`·`title_answer` — 재료 `meta.qa.{question, answer, title}`). 이 경우 산출은 판 7 과 바이트 같다.
2. 아니면 대화에서 짓는다. 대화 = sft 기록의 `messages`, rl 과제의 `messages`(types `rl_tasks` — 〔재감사 S24 ①〕 처음 문안 「`prompt`」를 고침), 선호 쌍의 `prompt` + `chosen`. **질문 글 = 사용자(user) 발화마다**(첫 사용자 발화가 첫 대상 — 벤치 문항이 한 턴짜리 질문으로 들어오는 꼴; 여러 턴이면 사용자 발화 모두 — rl 의 지금 규칙 「마지막 user 턴」을 포함하는 상위 집합이라 rl 대체 함수 `blk_rec` 는 이 규칙으로 바뀜). **정답 글 = 그 사용자 발화 바로 뒤 assistant 발화**(선호 쌍은 chosen 의 첫 assistant 글, 없으면 정답 열쇠 없음). 사용자 발화마다 `question` 열쇠, 뒤 assistant 가 있으면 `question_answer` 열쇠. `title_answer` 는 짓지 않음(제목 재료 없음). system 발화는 재료가 아님.
3. 1·2 둘 다로도 질문 글을 하나도 못 지으면(사용자 발화가 없거나 모두 빈 글) **넣지 않고 거부**한다 — 시작 전 검사 `inputs.block_material`(오류 `input_invalid`, recovery 「학습 기록 <id> 에서 차단 대조용 질문 글을 지을 수 없습니다(`meta.qa` 도 사용자 발화도 없음) — 그 생산자 산출을 확인합니다」). 조용히 대조를 건너뛰지 않는다(v1 교훈 「차단이 조용히 0」).
4. 정규화 = `norm-1`(판 1 사본 그대로). 사후 재대조 `mix.blocklist_residual`(0 이어야 함)도 같은 함수로.
5. **한계(고정 문구 — eval.md §21.5 보고와 같은 뜻)**: 정확 일치라서 벤치 문항이 사용자 발화의 **일부**로만 든 경우(앞뒤에 지시를 덧붙임·한 턴에 여러 문항)는 못 잡는다. 생성 평가 문항에는 근접 대조(`gennear`)가 따로 있고, 외부 사람 저작 벤치에는 근접 대조를 하지 않는다. 〔재감사 S22〕 그 틈이 가장 큰 형식 제약 학습 자료는 그 계약이 지시 따르기 벤치 지시문과의 근접 대조 0 을 전제로 가진다(eval.md §21.5 고정 문구).

### 26.3 사전 검사 더함

- **`inputs.block_material`**(위 3).
- **`inputs.registry_v01_matches_ext`**(감사 S9): `blocklist_add` 가운데 eval `trainblock` 산출(measure `eval.trainblock.registry` 가 null 이 아님)은 그 값 = 이 혼합의 `registry_v01` content_id 여야 함 — 떼어 둔 몫 평가 묶음이 쓴 보존 목록과 혼합이 거르는 보존 목록이 갈라지지 않게. 아니면 `input_invalid`(recovery 「평가 묶음이 쓴 보존 목록(<id>)과 혼합의 보존 목록(<id>)이 다릅니다 — 두 run 의 `@v<N>` 을 같은 판으로 맞춥니다」). 판정 재료 = 입력 manifest 의 measures(이름이 아니라 기록 — §19.4.4 재거름 판정과 같은 방식).
- **`inputs.near_covered`**(D2-0546 — eval.md §21.2.7): `blocklist_add` 에 eval `gennear` 산출이 있으면, 이 혼합이 받는 학습 입력(sft `human`·`generated` · rl `tasks`·`pairs`·`pairs_external` · blend `qa`·`rule_qa`)의 content_id 가 **모두** 그 산출의 학습 입력 parents 에 있어야 함 — 근접 대조 뒤 새로 생긴 학습 산출이 대조 없이 섞이지 않게. 아니면 `input_invalid`(recovery 「학습 입력 <id> 가 근접 대조(<gennear 산출>)를 거치지 않았습니다 — `eval_gennear` 를 그 입력까지 넣어 다시 돌린 뒤 혼합합니다」). `gennear` 산출이 없으면 이 검사는 건너뜀(생성 평가 묶음이 없을 때).

### 26.4 measure 더함

- **`mix.block_material`** = `{<입력 역할>[<i>]: {meta_qa, from_messages, user_turns}}` — 재료 출처별 기록 수(사람이 봄, 문턱 없음).
- **`mix.blocklist_dropped_by_input_source`**(감사 S10 — 과잉 차단 감시) = `{<학습 기록 meta.source>: {blocklist, add}}` — 원천별로 몇 건이 빠졌는지(sft·blend·rl 모두). 한 원천의 탈락 몫이 튀면 사람이 생산자 `trainblock` 의 `generic_question_keys`·질문 길이 분포(eval.md §21.2.3 ②)와 맞대 본다(판정 없음 — 표본 단계에서 확인). 합 = sft·rl 은 `mix.blocklist_dropped_by_source` 의 합, blend 는 `mix.blend_ledger.qa.dropped.blocklist`(〔재감사 S24 ③〕 앞 measure 는 sft·rl 전용 — tools/mix/tool.toml). 〔재감사 S24 ② — H4b〕 blend 의 `bm-1` 적용 범위(문답 입력 `qa`·`rule_qa`·`derived` 만, `rephrase`·`corpus` 는 문서 거름)와 S23(근접 대조 빠짐 막기 목록 하나로)은 구현 회차가 맞춤 — eval.md §21.8 끝 표.

### 26.5 시험(test-engineer — 문안)

MX-B1 `meta.qa` 없는 sft 기록의 첫 사용자 발화가 차단 목록 `question` 열쇠와 같으면 빠지고 `mix.blocklist_residual` = 0(음성 대조: 판 7 함수로 돌리면 남아 `blocklist_residual` ≥ 1) · MX-B2 여러 턴 기록의 둘째 사용자 발화 + 뒤 assistant 가 `question_answer` 열쇠와 같으면 빠짐 · MX-B3 `meta.qa` 가 있는 기록만 든 입력은 판 7 과 산출 바이트 같음 · MX-B4 사용자 발화 없는 기록 → `input_invalid`, 아무것도 쓰지 않음 · MX-B5 `trainblock` measure 의 보존 목록이 `registry_v01` 과 다르면 거부 · MX-B6 `gennear` parents 에 없는 학습 입력을 주면 거부 · MX-B7 `bm-1` 사본 둘(mix·eval)이 같은 합성 기록 묶음에서 같은 열쇠 · MX-B8 동결 `cpt`·`count` 골든 그대로(`[compat]`).

### 26.6 판·호환·영향

- `contract_version` 7 → **8** — §27(처음 이름 「판 9」)과 **같은 구현 회차 M4 에서 한 번만 올림**(〔PT10〕 §27.7). `[compat]` 은 그대로 `commands = ["cpt", "count"]` — `bm-1` 은 sft·blend·rl 에만 쓰고 동결 `cpt` 는 판 1 함수(`rules.block_hit`)를 그대로 쓴다(구현이 함수를 갈라 둠 — 바꾸면 `cpt` 의 `derived` 대조가 달라질 수 있어 호환 증거가 깨짐). sft·blend·rl 산출은 아직 레시피에 없어 낡는 것 없음.
- tool.toml: precheck 셋 · measure 둘 · rl `blk_rec` 대체. `[config_reads]` 변화 없음(새 설정 키 없음).
- **영향받는 도구**: mix(코드) · eval(`gennear` 가 `bm-1` 사본을 떠 감 — 원본이 바뀌면 사본 시험 MX-B7·EV-42 가 실패해 알림) · 생산자(trainset·sftgen·qagen) 영향 없음.

## 27. 판 8 문안 둘째 몫(처음 이름 「판 9」 — §26 과 한 회차 M4·한 판, 감사 PT10) — 필요 토큰 계산과 적정성 점검표(D2-0562 — D2-0522 ③ 대체) · 행정규칙 첨부 반복 그룹(D2-0563 ①) · 문서 경계 단위(D2-0563 ②) · blend 문서 표집 — 파일럿 자료(§27.10)(계약 문안 2026-11-20 — 구현 대기)

> **왜**: 사람 결정 D2-0562 — 「사전학습 예산은 30억 토큰을 넘어도 돼. 40억 토큰으로 미리 제한하지 말고, 필요한 토큰을 계산해서 적정한지 점검하는 방식으로」. 지금 blend 는 실현 총 토큰을 `cpt.budget_tokens` ± `budget_rel` 과 대조해 밖이면 `share_unmet`, 예산이 null 이면 총 토큰을 알리고 `param_value_missing` 으로 멈춘다(§19.4.1 ⑦ · §21.2 ⑦ — D2-0522 Q2-175 ③). 이 판은 **예산 대조를 지우고, 규칙(반복·되새김·문답 붙이기)의 결과인 필요 토큰과 적정성 점검표를 산출에 실어 사람이 산출 승인(`pmodel decide`)으로 확인**하게 바꾼다. 같은 회차에 사람 값 D2-0563 ①(행정규칙 첨부 반복 1회 — 판례 2회 유지)과 ②(학습 쪽 문서 경계 마스킹의 경계 정보)를 받는다.
> **범위**: 문안만. 코드·tool.toml·types.toml·config 실키는 구현 회차 M4(§27.8). 동결 명령 `cpt`·`count` 는 그대로(산출 바이트·「끝남(호환)」 유지). sft·rl 규칙은 바뀌지 않음.
> **겹치면 이 절이 이김**: §19.1 A1·A3, §19.4.1 ⑦, §19.5 의 blend `budget` 규칙, §19.6 의 「예산이 허용 밖이면 `share_unmet`」, §21.2 ⑦.

### 27.1 무엇이 바뀌나 — 예산 대조 → 필요 토큰 + 점검표 + 사람 확인

| | 판 7(지금 구현) | 판 8(이 절) |
|---|---|---|
| `cpt.budget_tokens` null | `param_value_missing`(실현 총 토큰을 알리고 멈춤) | **정상** — 고정 상한이 없는 것이 기본(D2-0562) |
| `cpt.budget_tokens` 값 | 실현 ÷ 값이 1 ± `budget_rel` 밖이면 `share_unmet` | **참고값** — 점검표에 「참고값 대비 배수」 한 줄로만(거부하지 않음, 값을 무시하지도 않음 — 조용히 버려지는 설정이 없게). 〔PT7〕 **단 값을 적지 않는다**: 같은 키를 사전 등록 두 단계(`prereg_oc`·`prereg` — 지금 꺼짐)가 받아 파일럿 크기를 바꾸므로(cpt.md §15.16) — config 주석에 경고 |
| 산출 | 예산 안일 때만 | 다른 규칙(꼴 몫·저관련 판례·재료·보존·차단·구간)을 지나면 언제나 — **필요 토큰과 점검표 `mix.adequacy` 를 measures 에** |
| 사람 확인 | 예산 값을 config 에 적어 다시 돌림 | blend 산출에는 blocking 게이트를 두지 않으므로 자동 승격되지 않고 **`pmodel decide` 승인**을 기다림 → 하류(cpt `preflight`·`train`)는 `@approved` 만 읽음. 거절하면 사람이 반복·비율·재료 설정을 고쳐 다시 돌림(혼합은 여전히 스스로 비율을 바꾸지 않음 — D2-0522 ③ 의 「자동 조정 없음」은 남음) |
| 대리·탐침 갈래의 고정 총량(`total_tokens_fixed` — Q2-178 같은 연산량) | §19.4.1 ⑦ 끝 문장 | **그대로**(예산이 아니라 비교 조건 — 덮어쓰지 않은 그룹의 반복 바퀴를 비례로 덜어 맞춤, 모자라면 `share_unmet`). `mix.shares` 의 규칙 이름은 `budget` 대신 **`total_fixed`**(갈래 run 에만) |

- **장비 쪽은 여기서 재지 않는다**: D2-0562 의 점검 항목 가운데 「장비 소요 시간」은 모델·장비에 달려 있다(토큰당 시간 = 모델 크기 × 장비 처리량). 혼합 산출은 토크나이저까지만 알고, 장비 값(`compute.*`)이나 처리량 가정을 혼합의 파라미터로 받으면 **장비를 바꿀 때마다 학습 자료가 「낡음」** 이 된다(뒤 단계 값이 앞 단계를 낡게 함). 그래서 장비 쪽 점검표는 학습 도구의 출발 전 점검(cpt `preflight` — `docs/tools/cpt.md` §15.9)이 대상 장비에서 실측으로 내고, 이 점검표 요약을 그 보고에 옮겨 적어 사람이 한 화면에서 본다. 점검표의 `device_time` 칸은 null 고정(「cpt preflight 에서」 표시).

### 27.2 필요 토큰 — 규칙의 결과를 그대로 센 값

계산 순서는 §19.4.1 ①~⑥ 그대로이고 예산이 개입하지 않는다:
1. 도메인 원문 = 그룹별 반복(`cpt.epochs_max` — §27.4 의 행정규칙 첨부 그룹 포함) × 거름 뒤 문서 토큰(접두·EOS 포함).
2. 문답 = 구간별 붙는 글 1,000 토큰당 값(`cpt.instruction_mix_per_1k_source_tokens`)을 상한으로, 풀·꼴 몫 상한·반복 상한이 허락하는 만큼(§19.4.1 ④⑧) — 재료가 모자란 원천은 모자란 그대로(D2-0530 — Q2-183).
3. 되새김 = 도메인(문답 포함) ÷ (1 − `cpt.replay_ratio`) × 채널 비율, 빈 채널은 총량에서 뺌(`replay.empty_channel`), 재료 부족 채널은 반복하지 않고 모자란 그대로(D2-0522 ⑦).
4. **필요 토큰** = 1 + 2 + 3 의 실현 값(= 산출 binidx 의 총 토큰, 구간별). 다시 셈 `mix.adequacy_recount`(사후 검사 — 산출 파일에서 독립으로 셈, `mix.shares_recount` 와 같은 자리).

### 27.3 문서 경계 단위 — 마스킹용 경계 정보(D2-0563 ②)

- blend 의 binidx **문서 하나 = 등장 하나**(도메인: 접두 + (원문 조각 → 그 조각의 문답)… + EOS — §19.4.1 ③·§21.2 ⑨, 되새김: 접두 + 문서 + EOS). 학습 도구가 문서 경계 마스킹을 켜면 문답은 자기 원문 조각을 보고(「원문 바로 뒤」 국소성 — D2-0210 ②), 짧은 되새김 문서끼리는 서로 보지 않는다(분석 §12 — 도서 문서 평균 약 72 토큰).
- 새 칸: `blend.json.doc_unit = "occurrence"`(뜻 선언 — 학습 도구가 마스킹 단위를 이 값으로 확인) · 검사 `binidx.doc_index`(구간·데이터셋마다 `.idx` 의 문서 수 = `docs.jsonl.zst` 의 그 데이터셋 줄 수, 문서마다 `doc_sep_id` 로 끝남 — 기존 EOS 종결 검사를 구간별로). 경계 자체는 Megatron 색인에 이미 있으므로 새 파일은 없다.
- 조각·문답 사이 경계는 마스킹하지 않는다(한 문서 안 — 의도). 조각 경계 정보가 필요하면 `docs.jsonl.zst` 의 `chunked`·`text_tokens`·`qa_tokens` 로 셈(이미 있음).

### 27.4 행정규칙 첨부 반복 그룹(D2-0563 ① — 첨부 1회, 본문 4회 그대로, 판례 2회 유지)

- **문제**: 행정규칙 본문(`admrul-clean`)과 첨부(서식·별표 — hwp 를 md 로 바꾼 `admrul-hwp-md-clean`)는 **같은 원천 키 `admrul`** 이다(sources.toml 행 하나 — 첨부는 같은 행의 `attachments`). 그룹 표 `cpt.epochs_group` 은 원천 키를 그룹에 매므로 지금 꼴로는 둘을 가를 수 없다.
- **판정자 = 원천 쪽이 이미 적어 둔 칸**(제목·내용 휴리스틱 금지 — v1 교훈): 정제 문서의 `metadata.extractor.tool` — 첨부를 바꾼 변환 도구가 적는 칸(값 `hwp2md`). ㉠ 2026-11-20 승인 정제 산출 표본(각 산출 앞 두 샤드 3,000 문서씩, `python3 -I`·읽기만): `admrul-clean/ea10b932f22e` 6,000 문서 전부 칸 없음 · `admrul-hwp-md-clean/1579b4eacc61` 6,000 문서 전부 `hwp2md`(문서 id 머리 `md:`). 전수 분포는 구현 회차 전 data-engineer 확인 요청.
- **그룹 표 문법 넓힘**(config 제안 — 실키는 M4, 지금 `cpt.yaml` 에 주석): 그룹의 원소는 원천 키(문자열 — 그 원천의 문서 전부) **또는** `{source, field, equals}`(그 원천에서 칸 값이 같은 문서만). 
  ```yaml
  epochs_max:
    admrul_attachment: 1        # D2-0563 ①
  epochs_group:
    admrul: [admrul]            # 본문 — 아래 원소에 걸리지 않은 admrul 문서
    admrul_attachment: [{source: admrul, field: metadata.extractor.tool, equals: hwp2md}]
  ```
  - 문서의 그룹 = 그 문서에 맞는 `{…}` 원소의 그룹이 있으면 그것, 없으면 원천 키 원소의 그룹(구체적인 쪽이 이김). `{…}` 원소 둘에 맞는 문서·원천 키가 두 그룹에 있는 경우 = `source_unassigned`(지금과 같은 오류). `field` 는 정제 문서의 점 경로, 칸이 없는 문서는 「맞지 않음」(본문 문서는 이 칸이 없는 것이 정상 — 되새김 장르 표 §22 의 「키 없음 = 거부」와 다른 까닭: 거기는 모든 문서가 칸을 가져야 하는 원천).
  - 이 표는 사람이 정한 포함 기준이라 config 한 곳(§22 `replay.genre_rules` 와 같은 꼴 — 코드는 칸 이름·비교 방식만 앎).
- **문답 풀은 그대로**: 꼴 몫을 세는 풀은 레코드 `meta.source`(= `admrul`)라 본문·첨부가 한 풀(§23.1 ① — GE192). 반복 그룹만 갈림.
- **양**(참고 — 정본은 blend 산출): 분석 §11 표의 안 B(첨부만 1 — Qwen3.5 토크나이저 어림). 동결 `count`(census)는 원천·입력 단위로만 세므로 그룹 단위 몫은 blend 점검표가 처음 낸다.

### 27.5 적정성 점검표 `mix.adequacy`(measure — blend 만)

```
mix.adequacy {
  required_tokens: {total, domain_text, domain_qa, replay, by_phase: {main, anneal}},
  budget_reference: {value, ratio} | null,                 # cpt.budget_tokens 가 값일 때만(§27.1)
  sources: [{group, source, member, unique_tokens, epochs, pass_tokens, share_of_domain, share_of_total, natural_share}],   # 원천 몫 쏠림 — natural_share = 반복 전 고유 토큰 몫
  concentration: {top_group: {name, share_of_domain}, top_source: {name, share_of_domain}, multiplier_max: {name, share_of_domain ÷ natural_share}},
  repeats: {groups: {<그룹>: {cap, docs, occurrences_max, docs_at_cap}}, qa_item_repeat_max, qa_item_repeat_cap, replay_repeat: 0},
  forgetting_risk: {replay_nominal, replay_realized, by_phase: {main, anneal}, channels: {<채널>: {planned, realized, lost}}, domain_share},
  qa: {per_1k: {main: {nominal, realized}, anneal: {nominal, realized}}, generated_share, sources_below_nominal: [..]},
  long_doc_tokens: (mix.long_doc_tokens 와 같은 값 — §21.4 ④),
  device_time: null,                                       # 장비 쪽 = cpt preflight(cpt.md §15.9)
  tokenizer_line
}
```

- **문턱을 두지 않는다**: 쏠림·반복·망각 위험 칸에 「경고」 기준을 기계가 정하지 않는다 — D2-0562 는 「점검해 보고한 뒤 사람이 확인」이고, 쏠림 문턱 같은 값은 정한 적 없는 새 기준이다(정하면 사람 값 — 그때 Q2). 이미 정해진 규칙(반복 상한·문답 반복 상한·저관련 판례 상한·꼴 몫 상한·되새김 명목 비율 ± `share_abs`)은 지금처럼 `mix.shares` 에서 집행하고 점검표는 그 결과를 한데 모아 보인다.
- 망각 위험 칸의 「되새김이 첫 걸음부터 섞이는지」는 혼합이 아니라 학습 쪽 순서의 일이다 — 혼합은 두 구간에 같은 비율로 나누는 것(§19.4.1 ⑤)까지 보이고, 앞 1% 걸음의 실현 몫은 cpt 출발 전 점검 ③ 이 잰다.
- 사람이 읽는 길: `pmodel show <blend 단계>`(measures) — `pmodel decide` 화면에 요약을 띄우는 것은 spine·ux 안건(cpt.md §15.16).

### 27.6 설정 읽기 장치(§19.3)·오류의 변화

- `[config_reads]`: `cpt.budget_tokens` 처분은 `read = "blend:budget_tokens"` 그대로(뜻만 「참고값 — 대조 거부 없음」). `cpt.epochs_group` 의 원소 꼴이 넓어지므로 `params.py` 의 `epochs_group` 검사(원소 = 문자열 또는 `{source, field, equals}` — 그 밖 꼴은 `param_invalid`)를 고침. 새 잎 없음(`epochs_max.admrul_attachment`·`epochs_group.admrul_attachment` 는 기존 처분 `cpt.epochs_max`·`cpt.epochs_group` 의 아래 잎 — 처분은 가장 가까운 마디).
- 오류: `share_unmet` 은 예산 사유로는 더는 나지 않음(갈래 고정 총량·하한·목표·꼴 몫 사유는 그대로). blend 의 `param_value_missing` 은 예산 null 사유가 없어짐(다른 사유 — 문답 양 null 등 — 그대로). recovery 문구는 바꾸지 않음(예산을 언급하지 않는 일반 문구 — ㉠ `tools/mix/tool.toml` `[errors]` 의 두 줄).

### 27.7 판 · 호환 · 레시피

- `contract_version`: 〔PT10 — 정함〕 **§26 과 같은 구현 회차 M4, 판 8 하나**(7 → 8). 까닭: §27 만 먼저 구현해 blend 실규모를 돌리면 사용자 발화로 짓는 외부 벤치 차단 재료(`bm-1` — D2-0544 ⑤·D2-0546)가 빠진 학습 자료가 사람 승인(§27.1 — 이 판에서 blend 의 확인 자리)을 받을 수 있다. 승인이 확인 자리가 된 판에서 차단이 덜 된 자료가 승인되는 길을 열지 않으려고 둘을 묶는다(어림 +0.5~1 실작업일 — §27.8). 「판 9」는 처음 문안 이름으로만 남음(장부 D2-0568 의 「판 9 문안」 = 이 절). `[compat] compatible_from = 5, commands = ["cpt", "count"]` 그대로 — 승인된 `compare-binidx.*`·`token-census.*`·`cpt-tiny-binidx` 는 「끝남(호환)」(㉠ 2026-11-20 `output/mix/` 에 blend·sft·rl 산출 없음 — 판 올림으로 낡는 승인 산출 없음).
- blend 산출 바이트가 바뀜(`blend.json.doc_unit`·그룹 표 넓힘·measures) — blend 는 레시피 단계가 아직 없고 승인 산출이 없어 낡는 것 없음.
- 레시피: 본 학습 `blend_main`(모델 토크나이저마다) 배선 회차에서 — 그 단계는 blocking 게이트를 두지 않음(사람 승인이 확인 자리). 배선 회차 전에 이 판의 config 실키(§27.4)를 넣음.

### 27.8 구현 회차 M4(tool-builder mix + test-engineer — 이 회차는 코드 없음 · 〔PT10〕 §26 을 함께)

| # | 바꿀 곳 | 시험(음성 대조) |
|---|---|---|
| 1 | `blendmix.py` 예산 대조 지움(null·값 모두 진행) → 참고값 한 줄 · `total_tokens_fixed` 갈래 규칙 이름 `total_fixed` | 예산 null 로 끝까지 감 · 예산을 작은 값으로 줘도 거부 없음, 점검표 배수 칸에 나옴(옛 판 — 거부 — 을 음성 대조로) |
| 2 | `mix.adequacy` measure + `mix.adequacy_recount` 사후 검사 | 점검표 total 을 고친 measures → 사후 검사가 잡음 |
| 3 | 그룹 표 원소 `{source, field, equals}`·우선순위·충돌 오류 · config 실키 `cpt.epochs_max.admrul_attachment: 1`·`cpt.epochs_group.admrul_attachment`(cf1 `NEW_KEYS_SINCE_BASE` 에 둘 — test-engineer) | 첨부 문서가 1회·본문이 4회 · 칸 없는 본문 문서가 첨부로 세이지 않음 · 같은 문서가 원소 둘에 맞으면 `source_unassigned` |
| 4 | `blend.json.doc_unit` · `binidx.doc_index` 검사(구간별) | 문서 하나를 둘로 쪼갠 색인 → 잡힘 |
| 5 | `mix.long_doc_tokens`(§21.4 ④ — 실규모 회차 몫을 함께) | — |
| 6 | `tool.toml` measure 뜻·`[parameters]` 재생성·판 올림(7 → 8 한 번) | `cpt`·`count` 산출 바이트 불변(호환 증거) |
| 7 | **§26 전부**(`bm-1`·precheck 셋·measure 둘·rl `blk_rec` 대체) — §26.5 의 MX-B1~B8 | §26.5 |
| 8 | **blend 문서 표집**(§27.10) | 표집 1.0 이면 바이트 같음 · 0.25 에서 구간 몫·문답 밀도·반복 상한이 1.0 과 허용 안 · 되새김 문서는 표집하지 않음 |

- 어림 약 2 실작업일(§27 1 + §26 0.5~1 + 표집 0.5). 선행: 첨부 판정 칸 전수 확인(§27.4 — 감사 보고 `docs/reviews/2026-11-20_cpt-mix-plan-audit.md` 머리가 정제 산출 둘 전수로 재어 충족이라 적음 ㉢ — 직접 확인). cpt 판 3 C1(구간 읽기)과 같은 주. 〔PT6〕 시험 하나 더: 허용 안(`share_abs` 안이지만 한 걸음 + 가장 큰 등장 한 개 밖)의 감쇠 몫 산출을 cpt 의 `edges.anneal_phase` 가 받는지 — cpt 는 이 절의 `mix.shares.anneal_tokens` 기록값만 읽음(cpt.md §15.4).

### 27.9 영향받는 도구

- **cpt** — `preflight` 가 `mix.adequacy` 요약을 보고에 옮겨 적음 · `blend.json.doc_unit` 로 마스킹 단위 확인(cpt.md §15.5·§15.9).
- **verdict(사전 등록 두 단계 `prereg_oc`·`prereg`)·파일럿** — 파일럿 크기 식의 「본 예산」은 승인된 blend 산출의 `required_tokens.total`(cpt.md §15.16). 〔PT7〕 지금 두 단계가 `cpt.budget_tokens` 를 읽으므로(꺼져 있음) 그 키에 값을 적으면 사전 등록의 파일럿 크기가 바뀜 — verdict 재정의 회차가 입력을 바꿀 때까지 값을 적지 않음.
- **cpt** — 〔PT6〕 감쇠 구간 몫의 대조는 cpt 가 이 도구의 `mix.shares.anneal_tokens{realized, tolerance, ok}` 를 그대로 읽음(허용 식은 §21.2 ⑤ 한 곳) · 파일럿 자료 = §27.10 의 표집 산출.
- **data-engineer** — 첨부 판정 칸 전수 분포, blend 실규모 표본 검증 때 점검표 값 대사.
- **trainset·qagen·chunk** — 변경 없음.

### 27.10 blend 문서 표집 — 파일럿 자료(〔감사 PT1 후속〕 cpt.md §15.10 — 같은 레시피를 줄인 모양)

- **왜**: 파일럿(P7.5)은 본 CPT 를 같은 모양으로 줄인 학습이다(사람 결정 D2-0102 ② — 크기 = max(`stop_rule.pilot_tokens`, 본 예산 × `stop_rule.pilot_budget_share`), D2-0562 뒤 「본 예산」 = 승인된 본 blend 의 필요 토큰). 학습률 일정이 `wsd` 라 파일럿 자료에도 감쇠 구간(문답을 더 붙이는 구간 — D2-0212 ③)이 있어야 하는데, 본 자료의 앞부분을 잘라 쓰면 main 구간뿐이다. 갈래 고정 총량(`total_tokens_fixed` — §19.4.1 ⑦)은 반복 바퀴를 덜어 맞추는 장치라 25% 로 줄이면 반복 1회 그룹(KCI·경찰 문서 등)을 1 아래로 줄일 수 없고, 덜어낸 모양도 원천 몫이 본 자료와 달라진다(반복이 큰 그룹만 줄어듦). 그래서 **문서를 표집**한다(§16 과 같은 규칙).
- **규칙**: blend 파라미터 `doc_sample_share`·`doc_sample_seed`(§16.1 과 같은 뜻·같은 해시 — `cpt` 전용이던 것을 `blend` 에도). **도메인 문서에만** 적용하고(거름 뒤 — §16.1 의 적용 순서), 등장 계획·반복 상한·문답 붙이기·구간 나누기·되새김 명목 비율은 그대로 돈다 — 되새김은 「도메인 ÷ (1 − 비율)」로 따라 줄어 표집하지 않음(되새김 문서는 채널 안 순서의 앞에서부터 — §19.4.1 ⑥). 문답 풀은 표집된 문서의 조각에 이어진 것만(다른 문서의 문답은 붙을 자리가 없음 — 셈은 `qa.dropped.doc_not_sampled`). 수지: `mix.ledger.dropped.doc_sample`(§16.2 와 같은 칸), 점검표 `mix.adequacy` 에 `doc_sample{share, seed}` 한 줄.
- **값**: 표집 몫 = max(`stop_rule.pilot_tokens` ÷ 필요 토큰, `stop_rule.pilot_budget_share`) — 필요 토큰이 20억을 넘으면 0.25(㉠). 조율자가 승인된 본 blend 의 `mix.adequacy.required_tokens.total` 로 계산해 파일럿 갈래 덮어쓰기 자리(`experiments.arm_params.pilot.doc_sample_share` — 이름은 배선 회차)에 적음(사람 값의 식을 옮기는 일 — 새 기준 아님). 1.0(기본)이면 표집 없음 — 산출·params 바이트가 표집 도입 전과 같음(§16.4 와 같은 증명).
- **한계(보고)**: 문서 단위 표집이라 실현 토큰은 몫 × 필요 토큰과 정확히 같지 않음(긴 문서 몇 개의 운) — 파일럿 크기 식은 하한 의미(D2-0102 ②)라 넘쳐도 되고, 모자라면 점검표에 그 비를 보임(멈추지 않음 — 사람이 승인 때 봄).

## 28. 구현 절 — 판 8 회차 M4(§26 + §27 + §27.10) · 회차 MX(casegen.md §8.1·§10.1)(2026-11-20, tool-builder) — 계약 문안은 §26·§27 그대로, 이 절은 구현이 정한 것과 남은 물음

> 코드: `tools/mix/src/pmodel_mix/{blockmat.py(새 — bm-1), sftmix.py, rlmix.py, blendmix.py, params.py, checks.py, typechecks.py}` · `tool.toml`(판 8 · precheck 넷 · measure 넷 · postcheck 둘 · `[config_reads]` 잎 하나 · `[parameters]` 재생성) · 자기 시험 `tests/test_mix_v8.py`(14) · 바뀐 시험 `test_blend_mix.py`(예산 시험 → 「참고값은 막지 않음」)·`test_scale_golden.py`(sft·blend 골든을 content_id → 산출 파일 sha256). config 실키 `cpt.epochs_max.admrul_attachment: 1`·`cpt.epochs_group.admrul_attachment`(cf1 선언 `cpt.epochs_max.admrul_attachment` — 그룹 원소는 `cpt.epochs_group` 한 키에 접힘).

### 28.1 구현한 것

| # | 계약 | 구현 |
|---|---|---|
| ① | §26.2 `bm-1` | `blockmat.material(rec)` → (재료 출처 `meta_qa`·`from_messages`·None, 열쇠, 사용자 발화 수). 대화 = `messages`(sft·rl 과제) 또는 `prompt` + `chosen`(선호 쌍 — 프롬프트 마지막 사용자 발화의 정답 = chosen 첫 assistant). 모듈은 `norm` 밖에 기대지 않음(eval `gennear` 기계 사본용). sft·blend·rl 의 `block_source` 가 이 함수를 씀, rl `blk_rec` 지움. 동결 `cpt` 는 판 1 `rules.block_hit` 그대로 |
| ② | §26.3 사전 검사 셋 | `inputs.block_material`(셈 `BlockTally` — 재료 없는 기록이 있는 입력마다 한 줄) · `inputs.registry_v01_matches_ext`·`inputs.near_covered`(`sftmix.ext_findings` — 판정 재료 = 덧붙는 차단목록 manifest 옆 measures 의 `eval.trainblock.registry`·`eval.gennear` 있음, 근접 산출의 학습 입력 = parents 가운데 역할 `near_*`) |
| ③ | §26.4 measure 둘 | `mix.block_material`(입력별 — 차단 대조에 닿은 기록만) · `mix.blocklist_dropped_by_input_source`(기록 `meta.source` 별 — 사후 검사가 합 = 출처별 탈락을 대조: sft·rl `mix.*_ledger_closure`, blend `mix.ledger_closure`) |
| ④ | §27.1 예산 | blend 의 예산 null 멈춤·`budget` 규칙 행 지움 → 점검표 `budget_reference{value, ratio}`(값이 있을 때만) |
| ⑤ | §27.2·§27.5 | `mix.adequacy`(계획 등장에서 셈) + 사후 검사 `mix.adequacy_recount`(docs·qa_items·idx 합에서 따로 다시 셈 — 필요 토큰·원천 줄의 통과·고유 토큰(그룹·원천 단위)·반복 표·긴 문서 분포·참고값 배수·표집 칸) |
| ⑥ | §27.4 그룹 원소 | `GroupMember{source, field, equals}`(strict — 다른 꼴은 `param_invalid`) · 칸 원소가 원천 키 원소를 이김 · 칸 원소 둘에 맞는 문서·원천 키가 두 그룹 = `source_unassigned` · 칸 없는 문서 = 「맞지 않음」 · 값 비교는 타입까지 같아야 함 |
| ⑦ | §27.3 | `blend.json.doc_unit = "occurrence"` · 사후 검사 `binidx.doc_index`(구간·데이터셋마다 `.idx` 문서 수 = docs 줄 수, 문서 끝 = `doc_sep_id`, `doc_unit` 값) |
| ⑧ | §27.8 ⑤ | `mix.long_doc_tokens{domain|replay: {le_2k, 2k_8k, 8k_32k, gt_32k: {docs, tokens}}}`(등장 단위) — 점검표에 같은 값 |
| ⑨ | §27.10 표집 | `BlendParams.doc_sample_share·seed`(§16.1 같은 해시 `rules.doc_sampled_out`) — 거름을 모두 지난 **도메인** 문서에만, 표집으로 뺀 문서의 문답 = `qa.dropped.doc_not_sampled`, 문서 장부 `dropped.doc_sample`·`doc_sample{share, seed}`(켠 실행만 — 꺼지면 칸도 params 본문 두 키도 없음) |
| ⑩ | 〔PT6〕 감쇠 허용 한 곳 | `anneal_tolerance()` = max(`share_abs`, 가장 큰 등장 몫) — `mix.shares.anneal_tokens.tolerance` 에 **실제로 쓴 허용**을 적음(판 7 은 `share_abs` 를 적고 판정은 넓은 값으로 했음 — cpt 가 그 칸을 읽으면 좁은 값으로 읽혔을 것). 사후 검사 `binidx.phases` 도 같은 함수, `mix.shares_recount` 가 기록된 tolerance = 다시 잰 값인지 봄 |
| ⑪ | MX | `typechecks.IS_A`(types.toml `is_a` 사본 — 단위 시험이 대조)·`type_is_a` 로 sft·rl 역할 타입 대조를 하위 타입 허용으로(blend 는 계약 범위 밖이라 정확 일치 그대로) · 파라미터 `police_share_extra`(기본 []) · `[config_reads]` `sft.mix.police_share_extra_targets → sft:police_share_extra` · 경찰 판정(계획 `classify`·사후 독립 재셈) = 기존 ∪ 덧붙임 · `params.police_share_lists_disjoint` · 생산자 기록값 대조 짝. **실키는 넣지 않음**(casegen 쓰임 결정 D2-0561 전 — 키가 없으면 빈 목록이 기본값 대조를 통과). rl 과제 bucket = `task.family` 라 닫힌 목록이 없어 `case` 를 그대로 받음(㉠ 코드) |

**호환(㉠ 2026-11-20)**: `pmodel status --json` 을 기준(HEAD 7eee2d8)·이 판 두 트리에서 같은 출력 루트 읽기 전용 사본으로 돌려 대조 — 다른 곳은 동결 산출 셋(`compare-binidx`·`token-census`·`cpt-tiny-binidx` 계열 6 단계)의 사유 문구 「끝남(호환 — 계약 판 5 산출물, 지금 판 **7 → 8** 와 같은 출력 규칙)」 뿐, 상태·낡음 수는 같음(낡는 단계 0 — 기존 「낡음」 70 은 전후 같음). sft·blend 의 fixture 산출은 판 7 기준 소스와 레코드·bin·idx·docs·qa_items·노출 장부 바이트 같음(blend.json 은 `doc_unit` 한 칸만 더해짐), rl 레코드 골든은 그대로 통과.

### 28.2 설계 범위 안의 결정(장부 「설계 범위 안의 결정」 후보 — 조율자가 올림)

1. 「비지 않은 문자열」은 글자 그대로 `""` 아님(공백만 있는 발화도 재료) — eval 사본과 같은 읽기가 되게.
2. `mix.block_material` 은 차단 대조까지 온 기록만 셈(원천 제외·보존 목록 v0.1·문서 없음 등 앞 거름으로 빠진 기록은 셈하지 않음 — 넣지 않는 기록을 거부하지 않으려고. `inputs.block_material` 도 같은 범위).
3. 점검표 `sources` 의 고유·통과 토큰은 **원문 토큰(접두·EOS 포함, 붙인 문답 뺌)**, `share_of_domain` 분모 = 도메인 원문(문답 뺌) — 문답은 `required_tokens.domain_qa` 에 따로. 되새김 원천 줄은 group·share_of_domain·natural_share null. `concentration.multiplier_max.name` = `<그룹>/<원천>[<원소>]`.
4. `qa.sources_below_nominal`(문턱 없음): 문서 원천별 실현 < 명목이고 **고르기 시작 때 붙일 수 있는 문항이 하나도 없던 조각 × 등장**(풀 없음 · 모두 반복 상한 · 모두 그 등장 예산보다 김)이 하나라도 있는 원천 = 재료 부족(D2-0530). 수는 원천별 줄 `qa.by_source{chunk_occurrences, short_chunk_occurrences, text_tokens, qa_tokens, nominal, realized, pool_items, pool_unreachable, pool_exhausted}` 로 보임(셈만 — 고르기는 그대로라 산출 바이트 같음). 꼴 몫 상한으로 덜어낸 몫은 상한 탓(`mix.qa_attach.total.dropped_by_cap`). 〔data-engineer 검증 2026-11-20: 첫 정의(「풀이 반복 상한까지 다 쓰임」)는 문항이 없는 조각을 보지 못해 법령(실현 0.39 대 명목 243)·매뉴얼(45.7 대 239)을 놓침 → 조각 × 등장 단위로 고침〕
4a. 점검표 표시 둘(같은 검증): 빈 채널은 `forgetting_risk.channels.<채널>.empty = true`(planned·lost 는 계획 값 그대로 — 총량에서 뺀 몫)와 `replay_nominal_after_empty`(빈 채널을 뺀 뒤 명목 몫 = r(1−e)/(1−r·e), 지금 값 0.2258)를 더함. `concentration.multiplier_max` 는 같은 값의 이름을 모두 `names` 목록으로(반복 4 회 그룹 법령·행정규칙 본문이 같은 배수).
5. 표집 장부 칸은 blend 의 장부 `mix.blend_ledger.docs.dropped.doc_sample`·`mix.blend_ledger.doc_sample`(계약 문안의 `mix.ledger` 는 cpt 장부 이름 — blend 는 판 7 부터 `mix.blend_ledger`).
6. blend 의 `inputs.near_covered` 학습 입력 = `qa`·`derived`(§23 `rule_qa` 역할이 아직 없음 — 재감사 S23·S24 ②).
7. sft·blend 골든(test_scale_golden)은 content_id 대신 산출 파일 sha256 — 판이 올라 content_id 는 바뀌고 레코드·bin 은 판 7 과 같음을 기준 소스와 대조해 박음.

### 28.3 실데이터 건조 실행·전체 규모 어림(㉠ 2026-11-20 — 그림자 출력 루트, output/ 에 쓰지 않음)

**표본 실행**(입력마다 문서 id 해시 순 앞 2,000 — `limit` 2000): 정제 도메인 14(법령·행정규칙 본문·행정규칙 첨부·판례·AI Hub 판결서 넷·논문·경찰 문서 다섯) + 되새김 7(121 말뭉치·도서·국가기록원·peS2o·FineWeb-Edu·Gutenberg·FineMath), 표시 판 `clean-marks/9cb2b5758314`, 조각 3(법령·행정규칙·경찰 매뉴얼), 문답 = 승인 qagen 재거름 셋(법령 496·행정규칙 368·매뉴얼 8,509), 보존 v0 `8b1408a33847`·v0.1 `a2c512702d56`, 차단목록 = 승인 `blocklist-v01` 을 v0.1 에 다시 맨 그림자 사본, 덧붙는 차단목록 = 빈 파생 층(실산출 없음), 토크나이저 Qwen3.5-9B(`7bb9ecaf2045`). 그림자 덮어쓰기(사람 값 아님): 장르·회의록 판정 표 비움, 꼴 몫 상한 1(규칙 문답 경로가 아직 없어 저장소 값이면 생성 문답 갈래가 `share_unmet` — §21.3 과 같음). 규칙 문답(derive)은 §28.4 ③ 때문에 뺌.

- 결과: 끝남(산출 `mix/blend-dry/b5e896225381`), 단독 사후 검사 통과. **41분 54초 · 최대 메모리 31.4 GB**(`/usr/bin/time` — 입력이 §25.4 의 7 개에서 21 개로 늘어 표시 판 뷰·되새김 Doc 이 커짐). data-engineer 검증(㉡ 같은 날): 점검표·첨부 가름(전수 — 본문 125,100 문서 칸 없음·첨부 127,999 문서 전부 `hwp2md`, id 겹침 0)·문서 경계(문서 안 `doc_sep_id` 0 건)·눈 검사 통과, 점검표 표시 셋을 고친 뒤(§28.2 ④·④a) 새 출력 이름 `mix/blend-dry3` 으로 다시 돌려 bin·idx 바이트 같음·점검표만 바뀜을 확인(43분 34초 · 31.3 GB — measures 는 content_id 밖이라 같은 이름으로 다시 돌리면 옛 판이 남음).
- 필요 토큰(표본) 1억 6,333만 = 도메인 원문 1억 3,270만 + 문답 66.5만 + 되새김 2,996만, 구간 main 1억 3,073만 · anneal 3,260만(몫 0.1996, 허용 0.01 = max(share_abs, 가장 큰 등장 몫)).
- 첨부 가름: 행정규칙 본문 901 문서 × 4 등장, 첨부 1,603 문서 × 1 등장(그룹 `admrul_attachment`, 원소 `metadata.extractor.tool=hwp2md`) — docs 장부와 점검표 반복 표가 같음.
- 점검표 쏠림(표본): 가장 큰 그룹 판례 0.439, 가장 큰 원천 논문 0.182(표본은 입력마다 2,000 문서라 원천 몫이 실규모와 다름 — 아래 어림이 정본에 가까움), 반복 배수 최대 2.72 — 법령·행정규칙 본문 둘(둘 다 4 회라 같은 값, `names` 둘).
- 되새김 실현 18.3%(명목 25%) — 표본이라 en·math 재료가 모자라 손실(en 641만·math 258만) + code 빈 채널(556만 — `empty: true`, 빈 채널을 뺀 명목 몫 0.2258). 반복으로 메우지 않음.
- 문답: 붙는 글 1,000 토큰당 명목 main 200 · anneal 400 에 실현 19.0 · 26.6 — 풀이 작음(법령 표본 18 문항, 행정규칙 0 — 표본 문서에 맞는 문답이 없음, 매뉴얼 8,509). 재료 부족 원천 = 행정규칙(조각×등장 7,088 전부 붙일 문항 없음)·법령(15,183/15,220)·매뉴얼(9,173/14,370). 생성 몫 1.0(규칙 문답 없음).
- 긴 문서(등장 토큰): 도메인 32 k 넘는 등장 352 개가 3,362만 토큰(도메인의 25%), 되새김 32 k 넘는 213 개가 1,524만(되새김의 51%).
- bm-1: 문답 입력 셋 모두 `meta_qa`(대화 재료 0), 차단 적중 0.

**전체 규모 필요 토큰 어림**(계산만 — 쓰기 없음; `work/m4/fullcalc.py` — 승인 토큰 셈 `token-census.qwen3-5-9b-base/6847391d6eda` 의 입력별 남긴 토큰 × 저장소 config 반복·되새김·채널 비율, 저관련 판례 덜어냄은 판정자 칸 전수 글자 몫으로 어림):

| 그룹 | 고유 토큰 | 반복 | 통과 토큰 | 도메인 원문 몫 | 반복 전 몫 |
|---|---:|---:|---:|---:|---:|
| 판례(판례·AI Hub 판결서 넷 — 저관련 덜어낸 뒤) | 7억 4,648만 | 2 | 14억 9,297만 | 0.518 | 0.443 |
| 행정규칙 첨부 | 4억 7,769만 | 1 | 4억 7,769만 | 0.166 | 0.283 |
| 행정규칙 본문 | 7,774만 | 4 | 3억 1,095만 | 0.108 | 0.046 |
| 법령 | 7,318만 | 4 | 2억 9,270만 | 0.101 | 0.043 |
| 논문 | 2억 8,354만 | 1 | 2억 8,354만 | 0.098 | 0.168 |
| 경찰 문서 | 2,645만 | 1 | 2,645만 | 0.009 | 0.016 |

- 도메인 원문 28억 8,431만 + 문답 위끝 270만(풀 89.9만 토큰 × 반복 상한 3) → 되새김 명목 9억 6,233만(ko 4억 8,117만 · en 2억 4,058만 · math 1억 2,029만 · code 0 — 빈 채널) = 실현 8억 4,204만(재료는 ko 20.3억·en 12.9억·math 10.1억으로 충분).
- **필요 토큰 약 37억 2,904만**(되새김 실현 몫 22.58% — 그때 config 주석의 값과 같음 · 〔2026-11-21 D2-0603 ①〕 본 CPT 기본 되새김은 이제 0.0 이라 이 값은 되새김 0.25 기준의 역사 기록 — 되새김 0 어림은 장부 D2-0603 ③). 첨부를 본문처럼 4 회로 두었다면 약 55억 8,011만 — 사람 결정 D2-0563 ① 로 약 18.5억 줄어듦.
- 파일럿 표집 몫(§27.10 식) = max(5억 ÷ 37.3억, 0.25) = **0.25**.
- 한계: 판례 저관련 몫은 원본 글자(표시 뷰 전)로 어림(판례 정제 32%·115 8.9% → 그룹 14.6%, 상한 0.10 까지 4,223만 토큰/회 덜어냄). 문답은 지금 승인된 생성 문답만(규칙 문답 `cpt_qa_jsonl` 은 §23 `rule_qa` 역할 구현 전이라 셈에 없음 — 들어오면 도메인 문답·되새김이 그만큼 늘어남). 정본은 승인될 본 blend 산출의 `mix.adequacy.required_tokens.total`.

### 28.4 계약 물음·남은 일(contract-designer·test-engineer — 고르지 않음)

1. **`inputs.block_material` 이 sft·rl 에서 먼저 닿지 않음**: sft·rl 의 꼴 검사(`messages.roles` — 첫 비시스템 발화 user, 선호 쌍 `pair_problems`)가 사용자 발화 없는 기록을 먼저 `inputs.boundary_recheck` 로 거부한다(오류 이름은 같은 `input_invalid`). 그래서 MX-B4 는 「거부·아무것도 안 씀」은 맞지만 검사 이름이 다름 — 시험 문안(MX-B4)이 이름까지 요구하면 (가) 꼴 검사보다 앞에 재료 검사를 둠 (나) MX-B4 를 「input_invalid · 쓰지 않음」으로 읽음 (다) 재료 검사를 꼴 검사가 없는 입력(외부 변환기 산출) 방어선으로 문안에 명시.
2. **표집 + 감쇠 몫 허용**: 합성 fixture(도메인 등장 수십)에서 표집 0.5 는 감쇠 몫이 허용(가장 큰 등장 몫 ≈ 5%)을 0.3%p 넘어 `share_unmet`(시험은 0.7 로 둠). 실규모(등장 수백만)에서는 일어나지 않지만, 파일럿 자료가 작은 갈래(대리 탐침)에서 표집 몫을 낮추면 걸릴 수 있음 — 허용 식(§21.2 ⑤)을 그대로 둘지.
3. **승인 derive 산출이 지금 정제와 짝이 안 맞음**: `derive/law-train@approved`(17a444cd5dab)의 parent registry 는 v0 `1407d7d087c2`, 정제 산출 전부는 `8b1408a33847`(id-registry-study-v0) — blend `inputs.registry_same` 이 거부하므로 건조 실행에서 규칙 문답(derived)을 뺐다. 본 학습 배선 전에 둘 중 하나로 맞춰야 함(data·배선 회차).
4. 차단목록 v0.1(`blocklist-v01@approved` c071258a33a6)의 parent registry 가 여전히 v0(§21.4 ①과 같음) — 건조 실행은 v0.1 에 다시 맨 그림자 사본.
6. **어림의 빈칸(data-engineer 검증 ㉡)**: ① 장르·회의록 상한은 판정 표가 없어 그림자에서 비움 — 표를 넣으면 ko 되새김 가용분(20.3억, 필요 4.8억)이 줄 수 있음 ② v0.1 보존 제외는 표본에서 0 이라 전체 효과 모름 ③ 문답 위끝은 매뉴얼도 × 3 으로 쳐 약 160만 과대(총량의 0.04%) ④ **행정규칙 첨부 4.78억 토큰의 글자 56% 가 표, 이웃 같은 칸 되풀이(병합 칸 복제) 21%**(표본 1,603 문서) — 첨부 1 회 몫의 약 5분의 1 이 되풀이 칸일 수 있음(판단은 사람 — prep·hwp2md 안건 후보) ⑤ 표본(입력마다 2,000 문서)은 원천 몫·문답 밀도·저관련 판례 덜어냄을 대표하지 못함(저관련 덜어냄 경로는 실규모에서 처음 돎). 전체 규모의 문답 밀도는 법령·행정규칙 원문이 분모에 들어와 약 1.6/1k(명목 200·400 의 1% 미만)로 어림.
5. test-engineer: MX-B1~B8·§27.8 시험 문안을 계약 시험으로(자기 시험은 `test_mix_v8.py` — 하위 타입·덧붙임 경찰 몫·평가 쪽 차단목록 짝·첨부 그룹·문서 경계 변조·점검표 변조·표집·예산 참고값). MX-B7(`bm-1` 사본 동치)은 eval 구현 회차(H4c) 뒤.

### 28.5 v1 에서 가져온 것·버린 것(D2-0054 — v1 `pipeline/stages/s06_assemble/run.py` 의 `pilot/v0` 조립 부분 ㉠ 직접 읽음)

- **가져온 것**: 「파일럿 자료는 본 학습과 채널·되새김 비율을 같게」(v1 ★ `pilot/v0`) — 이 판의 표집은 도메인 문서만 줄이고 되새김은 같은 비율로 따라 줄어듦.
- **버린 것**: v1 은 파일럿 몫을 「앞에서부터 토큰 예산까지 채움」(몫별 상한 `want_v0`)으로 잘랐다 — 감쇠 구간이 빠지고 코퍼스 순서에 몫이 달림(v1 사후 감사 G2). 이 판은 문서 id 해시 표집(§16.1)이라 순서·토크나이저와 무관하고, 등장 계획·구간 나누기가 본 자료와 같은 규칙으로 돈다. 또 v1 의 「예산 수」 대조(토큰 예산에 맞춰 자름)는 D2-0562 로 버리고 필요 토큰을 규칙의 결과로 셈.

## 29. 구현 절 — 판 8 회차 M5(§23 규칙 문답 `rule_qa` 연결 · 사람 결정 D2-0575 행정규칙 첨부 제외 · 꼴 몫 다시 채움 · §18.1 D2-0528 ② 차단목록 부모)(2026-11-20, tool-builder) — 계약 문안은 §23·§23.1·§27.4·§18.1 그대로, 이 절은 구현이 정한 것과 남은 물음

> 코드: `tools/mix/src/pmodel_mix/{blendmix.py, params.py, sftmix.py(차단목록 부모 — sft·blend·rl 공용)}` · `tool.toml`(새 역할 `rule_qa` · `derived` 명령 `["cpt"]` · binidx parents · precheck `inputs.rule_qa_chunks_same` · measure 뜻 둘 · `[parameters]` 재생성) · 자기 시험 `tests/test_mix_m5.py`(17) · 바뀐 시험 `blend_fixture.py`(규칙 문답 = trainset `cpt_qa_jsonl`)·`mix_fixture.py`(v0.1 에 매단 차단목록의 `blocklist.json.inputs` = 보존 목록 v0.1 의 inputs — 실산출 모양)·`test_blend_mix.py`(장부 수·저장소 꼴 몫 상한 음성 대조는 규칙 문답을 뺀 입력으로)·`test_mix_v8.py`(첨부 그룹 가름은 반복 1 덮어쓰기로)·`test_scale_golden.py`(blend 골든 다시 뜸). config 값 `cpt.epochs_max.admrul_attachment` 1 → **0**(새 키 아님 — 옛 값 work/m5/cpt.yaml.bak).

### 29.1 구현한 것

| # | 계약 | 구현 |
|---|---|---|
| ① | §23 ①·§23.1 ④ ① | `[[consumes]] rule_qa`(cpt_qa_jsonl, 여럿, carries, train, 선택, `commands = ["blend"]`) · `derived` 는 `["cpt"]`(blend 파라미터 모델에서 칸을 지워 주면 `param_invalid` — 정의되지 않은 칸 거부) · binidx parents 에 `rule_qa`(carries_rights, optional) · 권리 최솟값·`inputs.registry_same`·`inputs.instruction_types_excluded`·`inputs.near_covered` 의 학습 입력에 `rule_qa` |
| ② | §23 ②·§23.1 ④ ② | 규칙 문답 잇기 = 레코드 `attach{chunk_id, chunk_sha256}` ↔ 받은 조각(어긋나면 `no_chunk`·`chunk_sha` 로 셈 — 생성 문답과 같은 규칙) · `attach.doc_id = meta.source_doc_id` · 조각이 근거 끝자리를 담음(아래 29.2 ③) — 어긋나면 `input_invalid`(cptqa.attach_lineage). `unit_key` 잇기(`_rule_chunk`·법령 조 머리 셈 `article_heads`)·장부 칸 `rule_qa_doc_end` **지움**. precheck `inputs.rule_qa_chunks_same`(parent 역할 chunks 의 content_id ⊆ 이 실행의 chunks) |
| ③ | §23 ③·§23.1 ④ ③ | 사본 표 `CPT_FORMS_V1`(15 꼴 〔2026-11-24 → 18 꼴 — 4지 새 꼴 셋, §23 ③〕 — 생산자 `tools/trainset/src/pmodel_trainset/cptforms.py` 와 같은지 시험이 소스 리터럴을 읽어 대조) → `RULE_FORMS`. 레코드 `flags` 두 칸이 표와 다르거나(불리언이 아닌 같은 값도 다름) 표에 없는 꼴·`model_generated` 가 거짓이 아님·보기 짝(`options`·`key` 가 정답과 안 맞음)이면 `input_invalid` |
| ④ | §23 ④·§23.1 ④ ⑤ | 렌더 `_rule_text` — 생성 문답과 같은 틀(`물음:`·`답:`·`근거:`). 보기가 있는 꼴(`qa.options`)은 물음 다음 줄부터 `A. …`, 답 = `<문자>. <정답>`(렌더 판 2 `cpt-qa-plain-2`). 근거 줄 = `qa.evidence.text` — `*_truefalse` 는 답 꼴 설정과 무관하게 늘, 그 밖은 `span_sentence` 일 때만, 답에 그 글이 들어 있으면 생략 |
| ⑤ | §23 ⑤·§23.1 ④ ④ | 같은 사실 열쇠 = 레코드 `meta.fact_key` 그대로(생성 쪽 「`<문서>|<norm-1(답)>`」과 대조) · 지운 생성 수를 규칙 꼴별 `mix.qa_attach.dup_rule_by_form` · 노출 열쇠 = `meta.exposure_key` · 입력 보증 재확인: `split.*`(보존 단위 적중 = `input_invalid`)·`cptqa.attach_lineage`(②)·`cptqa.evidence_in_parent`(근거 글 = 정제 문서 학습 쪽 보기 글의 `[start, end)` — 아래 29.2 ②) |
| ⑥ | §19.4.1 ⑧(D2-0528 남은 일 「꼴 몫 다시 채움」) | `_refill` — 덜어내기(`_caps_violations`) 뒤 상한 때문에 뺀 것이 있는 갈래의 조각만, 등장 순서대로 남은 예산에 고르기 순서로 문항을 더하되 더한 뒤에도 그 갈래의 꼴 몫이 모두 상한 안일 때만. 바퀴 한도 `REFILL_PASSES = 1`. measure `mix.qa_attach.total.refilled_within_caps`·`by_source.<원천>.{pool_rule, dropped_by_cap, refilled_within_caps}` |
| ⑦ | D2-0575(§27.4 의 그룹 표 그대로) | **반복 상한 0 = 그 그룹 문서를 학습에서 뺌**: 문서 장부 사유 `excluded_group`(반복 0 인 그룹이 있는 실행만 칸이 생김 — 표집 칸과 같은 꼴), 그 문서에 이어진 문답(생성·규칙)도 문항 장부 `excluded_group`. 표집보다 먼저 뺌. 「문서마다 원문 최소 횟수」(D2-0212 ①) 검사는 반복 ≥ 1 인 그룹에만, 음수는 `param_invalid`. 사후 검사 `mix.epochs_recount`(문서 등장 수 = 그룹 상한)가 반복 0 그룹 문서가 산출에 들어오면 잡음. config `cpt.epochs_max.admrul_attachment: 0`(그룹 원소 표 `cpt.epochs_group.admrul_attachment` 는 그대로 — 가름이 있어야 본문은 4 회로 남고 첨부만 빠짐) |
| ⑨ | types.toml `binidx.exclusions_applied`(조율자 추가 요청 D2-0576 ① — cpt C1 이 생산자 measure 를 읽음) | blend measures 에 `mix.blocklist_residual`(붙인 문답 문항을 쓰기 때 다시 읽어 차단목록 — 파생·id 층 + 덧붙는 차단목록, 규칙 bm-1 — 과 다시 대조한 남은 적중 수, 0 이어야 함)·`mix.blocklist_dropped`(뺀 수 = `mix.blend_ledger.qa.dropped.blocklist`). 사후 검사 `binidx.exclusions_applied`(blend 쪽 — 이름은 binidx 선언의 postcheck 목록에 이미 있음): ① parents 에 registry·blocklist ② 넣은 문서가 v0·v0.1 의 exclude_doc 단위 아님 ③ qa_items 의 문항을 입력에서 다시 읽어 남은 적중을 따로 셈 = measure = 0 ④ 뺀 수 = 장부. 동결 cpt 의 같은 이름 measure·검사는 그대로 |
| ⑧ | §18.1 끝(D2-0528 ②) — §28.4 ④ | `sftmix._blocklist_findings`: 차단목록 parent registry ∈ {이 실행의 registry(v0), registry_v01} **그리고** `blocklist.json.inputs` = registry_v01 의 `registry.json.inputs`(목록째). M4 까지는 「parent = v0.1」 하나만 받아 실산출(`blocklist-v01` — parent v0)이 sft·blend·rl 에서 거부됐음(사람 결정은 2026-11-18 에 났는데 mix 코드가 따라가지 않은 구현 누락) |

### 29.2 설계 범위 안의 결정(장부 「설계 범위 안의 결정」 후보 — 조율자가 올림)

1. **첨부 제외 = 반복 상한 0**(원천 거름 `{source, field, equals}` 새 키를 두지 않음): 사람 결정 D2-0575 는 D2-0563 ① 「첨부 1회」를 대체 — 같은 키의 값을 1 → 0 으로 옮기는 것이 글자 그대로의 대응이고, 판정자(원천 칸 `metadata.extractor.tool = hwp2md`)·가름 규칙(§27.4)은 이미 계약에 있음. 새 거름 키는 config 새 키·`[config_reads]` 처분·cf1 선언·계약 문안이 함께 드는 일이라 더 큼. 「반복 0 = 문서마다 원문 최소 1회(D2-0212 ①)에 어긋남」이 아닌 까닭: 그 규칙은 학습에 넣는 문서의 규칙이고 0 은 넣지 않는다는 뜻(넣지 않는 문서에 원문 횟수가 없음). 옛 판 소스는 반복 0 을 `param_invalid`(「rephrase_min_original_occurrences 1 > 반복 상한 0」 — ㉠ 기준 소스로 돌려 확인)로 막았으므로 조용히 0 등장이 되던 일은 없었음.
2. **근거 글 대조 시점**: 실규모 구조(문서 글을 들고 있지 않음 — D2-0532 ③)라 규칙 문답의 근거 구간을 문서 id 별로 먼저 모으고(글은 sha256 앞 16 바이트), 정제 문서를 읽는 김에(조각 덮음 검사와 같은 자리) 대조 — 문서를 한 번 더 읽지 않음. 넣지 않는 문서(앞 거름·첨부 제외)의 근거는 대조하지 않음(붙을 자리가 없음).
3. **붙임 자리 판정 = `start < at ≤ end`**(생산자 trainset 의 판정·사후 검사와 같음 — trainset.md §19 구현 절 ★1). 타입 주석 「[start, end) 가 at 을 담음」을 글자대로 읽으면 근거가 조각 끝에서 끝나는 레코드가 근거 글자가 없는 다음 조각에 붙고 문서 끝에서 끝나는 근거는 어디에도 못 붙음 — 생산자가 이미 문안 고침을 요청한 자리(아래 29.4 ①).
4. **렌더 판 기록**: `blend.json.render` = 붙은 문항 가운데 규칙 문답이 하나라도 있으면 `cpt-qa-plain-2`, 생성 문항만이면 `cpt-qa-plain-1`(생성 문항의 글은 두 판이 같음 — 생성만 든 입력은 산출 바이트가 판 이전과 같음, 29.3).
5. **보기 꼴 = `qa.options` 가 있는 꼴**: 계약 문안은 「보기가 있는 꼴(판정 과제 꼴 `article_number` — `qa.options`)」로 조문 번호 4지만 예로 들지만, 실레코드에서 판시 극성(`holding_polarity` — 보기 「적극·소극」, `key`)도 `options` 를 가짐(㉠ 2026-11-20 승인 `precedent-cptqa/9c36fed36771` 첫 샤드). 꼴 이름이 아니라 칸 유무로 렌더.
6. `dup_rule_by_form` 의 꼴: `fact_key` 하나를 규칙 꼴 여럿이 가지면 사전순 앞 꼴로 셈(결정적).
7. 꼴 몫 다시 채움은 **상한 때문에 뺀 것이 있는 갈래만**·**한 바퀴**: 더할 때마다 분모가 커지는 단조라 끝나고 결정적. 실규모 어림에서 바퀴 셋과의 차이는 29.3 끝 줄.
8. **판**: 판 8 안의 보강(올리지 않음) — §23 ⑥ 과 같은 논리: blend 는 승인 산출·레시피 단계가 없어(㉠ 2026-11-20 `output/mix/` 에 blend 없음, `recipe.yaml` 에 blend 단계 없음) 낡는 것이 없고, 동결 `cpt`·`count` 는 소스를 건드리지 않음(`[compat] commands = ["cpt", "count"]` 그대로). sft·rl 은 차단목록 부모 검사만 넓어짐(받던 입력은 그대로 받음 — 산출 바이트 불변, sft·rl 골든 통과).

### 29.3 호환·시험·건조 실행·전체 규모 어림(㉠ 2026-11-20)

**호환**: `pmodel status --json` 을 기준(HEAD e81969a)·이 판 두 트리에서 같은 출력 루트 읽기 전용 사본으로 돌려 대조 — 117 단계 모두 같음(다른 단계 0 · 끝남 54 · 낡음 35 · 막힘 9 · 결정 9 · 꺼짐 5 · 준비 4 · 도는 중 1, 문제 0 — 전후 같음). 판은 8 그대로라 동결 산출 셋의 사유 문구도 바뀌지 않음. **생성 문답만 든 입력은 산출 바이트가 바뀌지 않음**: 기준 소스(e81969a 의 tools/mix/src)와 이 판 소스를 같은 fixture(규칙 문답 없음)로 돌려 bin·idx·docs·qa_items·노출 장부·blend.json 바이트가 같음(`work/m5/genonly_cmp.py` — measures 는 장부 칸 `rule_qa_doc_end` 지움·`mix.qa_attach` 새 칸만 다름). sft·rl 골든 그대로 통과(차단목록 부모 검사가 넓어져도 산출 같음), cpt·count 소스 불변.

**시험**: tools/mix 전부 203 통과(느린 표지 25 는 기본 선택 밖) · `toolspec --check` 통과 · `packages/pmodel-testing/tests/test_p1_close_te.py` 18 통과(config 값만 바뀌어 cf1 선언 그대로). 자기 시험 `test_mix_m5.py` 18 — 음성 대조 출력(㉠): 표지 「꼴 article_number 의 표지가 계약 표와 다름: 1 건」 · 꼴 「꼴 표(CPT_FORMS_V1 사본)에 없는 꼴 two_span_compare」 · 근거 「근거 글이 정제 문서 학습 쪽 보기 글의 [start, end) 와 다름(cptqa.evidence_in_parent) 1 건」 · 붙임 자리 「cptqa.attach_lineage(조각이 근거 끝자리를 담지 않음 — start < at ≤ end): 1 건」 · 생성 몫 넘김 「qa_type.law.model_generated: 상한 0.3 을 넘음(136/136)」 · 판정 과제 꼴 넘김 「상한 0.15 을 넘음」 · 첨부 섞임 「원문 등장 수 ≠ 그룹 상한 3 문서 — 예 ['md:admrul:0005', …]」 · 차단 남은 적중 「차단목록 남은 적중 1(measure mix.blocklist_residual 0)」 · 다른 보존 판의 차단목록 → `inputs.blocklist_parent` · `derived` 를 blend 에 → `param_invalid` · 저장소 꼴 몫 상한에서 규칙 문답을 빼면 `share_unmet`(규칙 문답을 넣으면 같은 상한으로 붙고 `refilled_within_caps > 0`). 소비자 쪽: master 의 cpt C1 `exclusions_problems` 를 blend fixture 산출에 대어 문제 0, `mix.blocklist_residual` 칸을 뺀 measures 는 「생산자 measure mix.blocklist_residual = None(0 이어야 함)」(`work/m5/cpt_consumer.py`).

**실데이터 건조 실행**(그림자 출력 루트 — output/ 에 쓰지 않음; 입력마다 문서 id 해시 순 앞 2,000): 정제 도메인 14(행정규칙 첨부 포함 — 제외 확인용) + 되새김 7, 조각 12(규칙 문답 parent 와 같은 판), 생성 문답 4(재거름 법령·행정규칙·매뉴얼 + 판례 대량), 규칙 문답 = 승인 trainset cptqa 12, 차단목록 = **실산출 `blocklist-v01/c071258a33a6` 그대로**(⑧ 로 받음 — M4 의 재매기 사본 없음), 덧붙는 차단목록 = 빈 파생 층(실산출 없음), 꼴 몫 상한·반복 상한 = 저장소 값(그림자 덮어쓰기는 장르·회의록 판정 표 비움뿐).
- 첫 실행(12 원천 모두): 시작 전 검사는 실데이터로 모두 통과(차단목록 부모·조각 판·근거 글·표지·붙임 자리), 계획에서 **`share_unmet`** — 「원천 갈래 `aihub_criminal`: 꼴 몫 상한 안에서는 문답을 하나도 붙일 수 없습니다(상한 없이는 11 건) … rule 14」(27분 58초 · 최대 32.8 GB). 표본(입력마다 2,000 문서)에서 그 갈래 문항이 14 건뿐이라 정수 눈금으로 「한 꼴 ≤ 0.25」를 맞출 수 없어 덜어내기가 0 까지 내려감(아래 29.4 ③ — 실규모에서는 88 쓰임이 붙음).
- 둘째 실행(형사 규칙 문답만 뺌 — 조각은 그대로): **끝남**(산출 그림자 `mix/blend-dry-m5/d95b9c0f00fc`, 45분 48초 · 최대 32.4 GB), 단독 사후 검사 0 · master 의 cpt C1 `exclusions_problems` 0. 필요 토큰(표본) 1억 5,993만 = 도메인 원문 1억 2,675만 + 문답 349만 + 되새김 2,969만(M4 표본: 문답 66.5만). 붙는 글 1,000 토큰당 실현 main 20.9 · anneal 55.1(M4 19.0 · 26.6), 모델 생성 몫 6.6%, 판정 과제 꼴 행정규칙 0.150 · 법령 0.150 · 판례 0.144, 생성 몫 매뉴얼 0.300 · 판례 0.115(모두 상한 안). 꼴 몫으로 뺀 쓰임 23,553 · 다시 채운 쓰임 6,986. 붙은 문항 28,120(규칙 꼴 15 모두 + 생성 꼴 넷). **첨부**: 문서 장부 `excluded_group` 1,603(표본의 첨부 전부), 산출 docs 에 첨부 문서 0, 반복 표에 첨부 그룹 없음. 같은 사실로 지운 생성 564(뜻 거꾸로 248·빈칸 288·뜻 28). 차단: 실 차단목록 그대로 받음, 남은 적중 0 · 뺀 수 0. 눈 검사(㉠ 토큰을 풀어 봄): 조문 번호 4지 「물음: …「비밀유지」을(를) 정한 조문은 무엇입니까?\nA. 제4조\nB. 제14조\nC. 제13조\nD. 제15조\n답: D. 제15조\n근거: 제15조(비밀유지)」 · 판시 극성 「A. 적극\nB. 소극\n답: B. 소극」 · 참거짓 「…다음 진술이 맞습니까?\n<진술>\n답: 참\n근거: <같은 문장>」(참 진술은 근거 줄이 진술을 되풀이 — 계약 〔GE200〕 그대로, 보고) · 사건명은 답 = 근거라 근거 줄 생략.

**전체 규모 필요 토큰 다시 계산**(쓰기 없음 — `work/m5/fullcalc2.py`, 3분 45초 · 3.4 GB): 원문·되새김은 M4 방식(승인 토큰 셈 `token-census.qwen3-5-9b-base/6847391d6eda` 의 입력별 남긴 토큰 × 저장소 반복, 첨부 반복 0), 문답은 blend 의 고르기·꼴 몫 덜어내기·다시 채움 함수를 그대로 불러 흉내(조각 = 규칙 문답 parent 조각 12 판의 401,798 문서, 문항 = 규칙 1,302,541 + 생성 24,138, 조각·문항 토큰 ≈ 글자 ÷ 그 원천의 글자/토큰, 구간 = 등장 순서 끝 20%).

| 원천 갈래 | 명목 문답 토큰(붙는 글 × 구간 값) | 붙는 문답 토큰 | 1,000 토큰당 | 규칙 쓰임 | 생성 쓰임 |
|---|---:|---:|---:|---:|---:|
| 행정규칙(본문) | 7,446만 | 2,827만 | 91.0 | 321,815 | 426 |
| 법령 | 7,021만 | 2,705만 | 92.4 | 270,479 | 670 |
| 판례 | 1억 5,190만 | 1,804만 | 28.6 | 180,216 | 23,093 |
| 논문 | 6,772만 | 282만 | 10.0 | 25,218 | 0 |
| 경찰 매뉴얼 | 346만 | 70만 | 48.2 | 4,239 | 1,816 |
| AI Hub 재결례(115) | 8,926만 | 57만 | 1.5 | 4,566 | 0 |
| 경찰 학술지 | 214만 | 17만 | 18.9 | 1,413 | 0 |
| 경찰 교재 | 68만 | 13만 | 43.3 | 1,172 | 0 |
| AI Hub 019 | 1,984만 | 7.1만 | 0.9 | 730 | 0 |
| AI Hub 행정 | 6,312만 | 2.2만 | 0.1 | 177 | 0 |
| AI Hub 형사 | 5,480만 | 1.0만 | 0.0 | 88 | 0 |
| 수사 교재 | 3.3만 | 0.4만 | 21.2 | 26 | 0 |
| 합 | 5억 9,762만 | **7,785만** | 32.3(도메인 원문 대비) | 810,139 | 26,005 |

- **필요 토큰 약 32억 910만** = 도메인 원문 24억 661만(법령 2억 9,270만 · 행정규칙 본문 3억 1,095만 · 첨부 0 · 판례 14억 9,297만 · 논문 2억 8,354만 · 경찰 문서 2,645만) + 문답 7,785만 + 되새김 7억 2,463만(ko 4억 1,408만 · en 2억 704만 · math 1억 352만 · code 0 — 빈 채널, 명목 8억 2,815만). M4 어림(첨부 1회·문답 270만 위끝) 37.3억 대비 첨부 제외로 −4.78억, 문답 +0.75억(되새김 따라 늚).
- 모델 생성 몫(쓰임 건수) **3.1%**(상한 0.30 — 생성 문답 재료가 적어 상한에 닿지 않음), 판정 과제 꼴: 행정규칙 15.0%·법령 15.0%·판례 14.4%(상한 0.15). 꼴 몫 상한으로 뺀 쓰임 약 73.8만, 다시 채운 쓰임 약 20.5만(바퀴 셋으로 돌려도 한 쓰임도 늘지 않음 — 바퀴 한도 1 로 충분). 같은 사실로 지운 생성 문항 645(빈칸 335·뜻 거꾸로 249·뜻 51·조 제목 9·사건명 1).
- **문답 몫이 명목에 못 미치는 까닭**(실현 7,785만 / 명목 5.98억 = 13.0%): AI Hub 판결류 넷·논문·판례는 규칙 문항이 원문에 비해 적음(재료 부족 — D2-0530 「모자란 그대로」), 법령·행정규칙은 문항은 많으나 조 제목(32%·39%)·조문 번호 4지(31%·33%)가 풀의 대부분이라 한 꼴 ≤ 0.25 · 판정 과제 꼴 ≤ 0.15 로 덜어낸 뒤 다른 꼴로 채울 문항이 같은 조각에 모자람. 규칙이 정한 결과 그대로(혼합은 비율을 바꾸지 않음).
- 파일럿 표집 몫(§27.10 식) = max(5억 ÷ 32.1억, 0.25) = **0.25**.
- 한계: 문서 거름(v0.1·차단·doc_role·앞 단계 제외)은 문답 흉내의 문서 단위에 반영하지 않음(조각 산출의 문서 전부 — 원문 쪽은 토큰 셈의 남긴 토큰 그대로), 판례 저관련 덜어냄은 글자 몫 어림(M4 와 같음), 구간은 원문 토큰 기준 근사, 토큰 수는 글자 비 어림. 정본은 승인될 본 blend 산출의 `mix.adequacy.required_tokens`.

### 29.4 계약 물음·남은 일(contract-designer·test-engineer — 고르지 않음)

1. 〔2026-11-20 → §30.1 ③·30.4 ① — mix 쪽 할 일 없음, 타입 사전 주석은 contract-designer〕 **붙임 자리 문안**(29.2 ③): 타입 사전 `cpt_qa_jsonl` 의 `cptqa.attach_lineage` 주석 「[start, end) 가 attach.at 을 담음」 ↔ 생산자·소비자 구현 「start < at ≤ end」. (가) 주석을 「at − 1(근거 마지막 글자)을 담음」으로 고침(생산자 요청과 같음) (나) 지금 문안대로 두고 두 구현을 바꿈 (다) 문안에 두 뜻을 함께 적음.
2. 〔2026-11-20 → §30.1 ④ — §23 ④ 에 〔〕로 넓힘〕 **보기 꼴 문안**(29.2 ⑤): §23 ④ 「보기가 있는 꼴(판정 과제 꼴 `article_number`)」 — 판시 극성도 보기를 가짐. 문안을 「`qa.options` 가 있는 꼴」로 넓힐지.
3. 〔2026-11-20 사람 결정 D2-0578 ③ → §30.1 ② — 정수 눈금 바닥 한 쓰임〕 **작은 갈래의 꼴 몫 무너짐**: 덜어내기가 한 쓰임씩 빼서 맞추므로 갈래의 쓰임이 적으면(정수 눈금 — 한 꼴 ≤ 0.25 는 꼴 넷 이상이 고르게 있어야 함) 0 까지 내려가 `share_unmet`(표본 건조 실행의 형사 갈래 14 건). 실규모에서는 형사 88·행정 177·019 730 쓰임이 붙지만, 문서 표집 파일럿(§27.10 — 0.25)·대리 탐침 갈래에서는 작은 갈래가 다시 걸릴 수 있음. (가) 그대로(그 갈래 규칙 문답을 레시피에서 뺌 — §23.1 ⑤ 배선 규칙을 「표집 뒤 꼴 수」로 넓힘) (나) sft 처럼 반 건 허용(ok = max(상한×분모, 반 건) — 사람 기준을 바꾸는 일) (다) 갈래 쓰임이 꼴 몫을 맞출 수 없을 만큼 적으면 그 갈래는 상한 검사 대신 「붙이지 않음」으로 기록하고 멈추지 않음.
4. **§28.4 ③ derive 보존 판 — 해소**: 원인은 `derive_train` 단계(recipe.yaml)가 세로 줄기용 보존 판 `id-registry-v0`(1407d7d087c2)에 매여 있고 본 학습 줄기 정제는 `id-registry-study-v0`(8b1408a33847)이라는 것(구현 결함 아님 — 두 줄기). §23 ① 로 blend 는 derive 산출을 더는 받지 않고 규칙 문답을 trainset cptqa(보존 판 8b1408a33847 — 정제와 같음)로 받으므로 **다시 돌릴 것 없음**. 동결 `cpt`(tiny 줄기)의 `derived` 는 v0 줄기 그대로.
5. **§28.4 ④ 차단목록 부모 — 해소**(⑧): 사람 결정 D2-0528 ②(2026-11-18)를 mix 코드가 구현하지 않았던 것. 이 회차 뒤 실산출 `blocklist-v01` 을 그대로 받음(건조 실행 ㉠). 다시 돌릴 것 없음.
6. 행정규칙 첨부 규칙 문답(`trainset_cpt_admrul_hwp_md`)은 실행되지 않았고(승인 없음) 첨부 생성 문답도 없음(㉠ 승인 qagen 넷의 조각 판에 첨부 조각 없음) — 들어와도 문항 장부 `excluded_group` 으로 빠짐(시험 ㉠). 레시피 `trainset_cpt` 의 첨부 run 은 배선 회차에서 빼거나 둠(조율자).
8. 〔2026-11-20 사람 결정 D2-0578 ② → §30.1 ① — (나) 안〕 **같은 사실 열쇠가 넓음**(data-engineer 검증 ㉡ 2026-11-20 — 표본 건조 산출): `dup_rule` 564 건 가운데 315 건(56%)은 근거 문장이 다른 사실 — 열쇠가 「문서|정답」이라 흔한 값(「24시간」·「5년」)이 같은 문서의 무관한 문장끼리 겹침(빈칸 288 가운데 278, 뜻 거꾸로 248 가운데 37; 뜻 28 은 모두 같은 문장). 영향: 매뉴얼 수치 생성 문답이 체계적으로 빠짐(표본 매뉴얼 생성 풀의 3.7%, 전체 어림 약 300 건 — 토큰 0.05% 수준). §23 ⑤ 〔GE201〕 「열쇠를 좁힐지는 그 수를 보고 정함」의 자리 — 구현은 문안대로(레코드 fact_key 그대로) 둠. (가) 그대로 (나) 열쇠 일치 + 생성 근거 문장이 규칙 근거 글에 들어 있을 때만 지움(검증자가 순수 함수 시안을 둠 — 지우는 수 249) (다) 단위 열쇠까지 넣음.
9. 〔2026-11-20 → §30.1 ⑤ — 혼합은 셈만(`mix.exposure.doc_level_keys`)〕 **단위 열쇠 없는 원천의 노출 열쇠**(같은 검증): 매뉴얼·교재·학술지 규칙 문답의 `exposure_key` 가 「문서#」 하나라 한 열쇠의 노출이 712 까지 쌓임 — rl 의 열쇠당 과제 상한(30)처럼 노출 열쇠로 세는 규칙이 이 원천에서는 문서 단위가 됨. 생산자 문법(sft_jsonl 과 같은 「<문서>#<unit_key>」) 그대로라 혼합은 고치지 않음 — trainset·계약 쪽.
10. 〔2026-11-20 → §30.1 ⑥ — `realized_ratio` 칸, 화면 표시는 spine·ux〕 **문답 양 부족의 표시**(같은 검증 — ux): `mix.shares.qa_per_1k.*` 는 상한(cap) 종류라 실현이 명목의 1/10 이어도 `ok: true`. 부족은 `mix.adequacy.qa.sources_below_nominal`(표본에서 12 원천 전부)로만 드러남 — `pmodel show` 요약에 띄울지(spine·ux 안건).
7. test-engineer: §23 ⑦ 시험 문안(규칙 비판정 꼴 넷 이상 갈래에서 상한을 지키며 붙음 · 표지 다른 레코드 거부 · 참거짓이 생성을 지우지 않음 · derived 거부)을 계약 시험으로 · 사본 표 대조(TS-22 짝) · 첨부 제외·차단 남은 적중 음성 대조. 자기 시험은 `test_mix_m5.py`.

### 29.5 v1 에서 가져온 것·버린 것(D2-0054 — v1 `pipeline/stages/s06_assemble/run.py` 의 확인문제 렌더 `_qa_text` 부분 ㉠ 직접 읽음)

- **가져온 것**: 「못 편 문항을 조용히 버리지 않는다」(v1 — 꼴마다 `parsed` 모양이 달라 읽히는 꼴만 실리고 나머지가 사라진 사고) → 이 판은 사본 표에 없는 꼴·표지가 다른 꼴·보기 짝이 안 맞는 레코드를 버리지 않고 시작 전 거부(`input_invalid`, 사유별 건수). 보기 꼴은 보기 없이 정답만 싣지 않음(v1 「사지선다인데 보기가 없으면 펴지 못한다 — 지어내지 않는다」) — 보기 짝 검사. 근거 줄은 원문 그대로 한 줄(v1 D-0559).
- **버린 것**: v1 의 보기 번호 「1) …」 → 계약 렌더 판 2 의 「A. …」(평가 객관식 표기와 같은 문자). v1 은 참거짓을 렌더에서 「다음 진술이 맞습니까?」로 다시 지었으나, 이 판은 생산자 질문을 그대로 씀(물음 글을 혼합이 짓지 않음 — 정답·질문의 정본은 생산자).

## 30. 구현 절 — 판 8 회차 M6(사람 결정 D2-0578 ②③ · §29.4 정리)(2026-11-20, tool-builder) — 계약 문안은 §19.4.1 ④⑧·§23 ④⑤ 의 〔2026-11-20〕 표시, 이 절은 구현이 정한 것과 남은 물음

> 코드: `tools/mix/src/pmodel_mix/blendmix.py`(같은 사실 판정 `same_fact`·생성 열쇠 미리 훑기 `_gen_fact_keys`·꼴 몫 바닥 `CAP_FLOOR_ITEMS`·`_cap_allow`·몫 행 `floor_items`·`qa_per_1k` 의 `realized_ratio`·`mix.exposure.doc_level_keys`·사후 재셈) · `tool.toml` measure 문안 셋(`mix.exposure`·blend `mix.shares` 규칙 줄·`mix.qa_attach`) → `meaning.py` 사본(`toolspec --sync-copies`) · 자기 시험 `tests/test_mix_m6.py`(9). config·types.toml·레시피·sft·rl·동결 cpt·count 는 건드리지 않음.

### 30.1 구현한 것

| # | 결정·물음 | 구현 |
|---|---|---|
| ① | D2-0578 ② 같은 사실 열쇠 좁힘(§29.4 ⑧) | 생성 문항을 지우는 조건 = 규칙 `meta.fact_key` 와 열쇠가 같음 **그리고** 생성 근거 문장(`meta.gen.answer.sentence`)과 그 열쇠를 가진 규칙 문항의 근거 글(`qa.evidence.text`) 가운데 하나가 norm-1 뒤 **서로 포함**. 생성 근거 문장이 비면 지우지 않음. 열쇠만 같아 남긴 수 = `mix.qa_attach.dup_key_kept_by_form`(규칙 꼴별 — 좁히기 전이면 지워졌을 수), 지운 수 = `dup_rule_by_form`(뜻 그대로). 규칙 꼴끼리는 여전히 지우지 않음(trainset.md §19 「같은 사실 여러 꼴」). 규칙 쪽 열쇠 정의(생산자 `fact_key` — 참거짓 = 근거 글, 그 밖 = 정답)는 그대로 맞물림: 참거짓 열쇠는 생성 답과 겹치지 않아 지우지 않고, 빈칸·정의 꼴은 열쇠가 겹쳐도 근거가 같아야 지움. 규칙 근거 글은 **생성 열쇠와 겹치는 fact_key 것만** 모음 — 생성 입력을 먼저 한 번 훑어 열쇠 모음을 만듦(규칙 문항 실규모 130만 건의 글을 들고 있지 않으려고; 생성 입력은 수만 건이라 두 번 읽어도 작음) |
| ② | D2-0578 ③ 작은 갈래 꼴 몫 무너짐(§29.4 ③) | **정수 눈금 바닥 한 쓰임**: 원천 갈래의 붙인 쓰임 t 에서 꼴 갈래 k 의 허용 = max(상한 × t, 1) — 꼴(`form.*`)·판정 과제 꼴·구조 2-hop. **모델 생성 몫은 바닥 없음**(0 — 규칙 문답 없는 갈래는 크기와 무관하게 생성 몫 100% 라 `qa_type.<갈래>.attachable` → `share_unmet`, D2-0522 Q2-175 ① 그대로). 덜어내기(`_caps_violations`)·다시 채움(`_refill`)·몫 행 ok·사후 재셈이 같은 식(`_cap_allow`). 몫 행에 `floor_items`(1 또는 0) — 사후 검사는 이 칸을 믿지 않고 규칙으로 다시 정해 대조 |
| ③ | §29.4 ① 붙임 자리 문안 | 구현은 그대로 `start < at ≤ end`(생산자 trainset 과 같음). mix.md 문안은 §29.2 ③ 이 구현 뜻으로 적음 — **타입 사전 `cptqa.attach_lineage` 주석 「[start, end) 가 attach.at 을 담음」(types.toml · trainset.md §19 사본 줄)은 contract-designer 몫**(이 회차는 types.toml 을 고치지 않음 — 30.4 ①) |
| ④ | §29.4 ② 판시 극성 보기 꼴 | 렌더는 M5 부터 꼴 이름이 아니라 `qa.options` 유무로 보기 줄을 냄 — 계약 §23 ④ 문안에 〔〕로 「`qa.options` 가 있는 꼴 — 지금 `article_number`·`holding_polarity`」를 적음(코드 변경 없음) |
| ⑤ | §29.4 ⑨ 단위 열쇠 없는 노출 열쇠 | blend 에는 노출 열쇠 단위 상한이 없고(노출 장부는 셈만), 노출 열쇠로 과제를 덜어내는 rl 은 `cpt_qa_jsonl` 을 받지 않음 → **혼합이 바꿀 규칙 없음**(생산자 문법 「<문서>#<unit_key 또는 ''>」 그대로). 대신 드러냄: `mix.exposure.doc_level_keys{keys, count, max_count}` — 「<문서>#」 꼴 열쇠의 수·노출 합·최댓값(blend 만). 단위 열쇠를 채울지는 trainset·계약 쪽(30.4 ③) |
| ⑥ | §29.4 ⑩ `qa_per_1k` 가 모자라도 ok | `mix.shares.qa_per_1k.<구간>` 에 덧칸 `realized_ratio` = 실현 ÷ 명목(소수 여섯째 자리, 명목 0·실현 null 이면 null). 상한 종류라 ok 의 뜻은 그대로(넘지 않음) — 모자람은 이 칸으로 읽음. 사후 검사가 산출로 다시 잰 값과 대조. `pmodel show` 요약에 띄우는 일은 spine·ux 안건(30.4 ②) |

### 30.2 설계 범위 안의 결정(장부 「설계 범위 안의 결정」 후보 — 조율자가 올림)

1. **「근거 문장까지 같음」 = norm-1 뒤 서로 포함**(글자 같음이 아니라): 규칙 근거 글은 꼴에 따라 문장 하나·구절(조 머리 「제15조(비밀유지)」 등)·여러 문장이고 생성 근거 문장은 문장 하나라, 글자 같음이면 같은 문장을 가리키는 짝도 놓침. data-engineer 검증 시안(M5 표본 — 지우는 수 249)과 같은 판정.
2. **바닥 = 한 쓰임, 모델 생성 제외** — 다른 안과의 비교: (가) 올림(ceil(상한 × t)) — 큰 갈래에서도 꼴마다 최대 한 쓰임씩 상한을 넘어 기존 산출이 바뀜; (나) 갈래 쓰임 수 문턱 아래는 상한 미적용 — 문턱이라는 새 사람 값(config 새 키)이 듦; (다) sft 「반 건」(max(상한 × t, 0.5)) — 정수 쓰임에서 0.5 는 0 과 같아 무너짐이 그대로. 한 쓰임 바닥은 상한 × t ≥ 1 인 갈래(꼴 0.25 는 쓰임 4 이상, 0.15 는 7 이상)에서 아무것도 바꾸지 않아 기존 산출·골든이 그대로이고(㉠ 시험 212 통과 — blend 골든 포함), sft 의 정수 눈금(§20)·감쇠 몫의 「한 등장」(§21.2 ⑤)과 같은 생각. 모델 생성을 빼는 까닭: 생성뿐인 갈래의 거부는 크기 문제가 아니라 비율 문제(D2-0522 Q2-175 ① 사람 결정).
3. **대리 탐침 갈래**: 갈래 덮어쓰기(`arm`)는 아직 `param_value_not_implemented`(§21.2 ⑬)라 종단으로 돌릴 수 없음 — 같은 함수(`_caps_violations`)를 쓰므로 단위 시험(작은 갈래·생성뿐 갈래·큰 갈래)과 표집 0.25 실데이터 건조 실행으로 봄. 갈래 덮어쓰기 회차에서 종단 시험을 더할 것.
4. **판**: 판 8 안의 보강(올리지 않음) — §29.2 ⑧ 과 같은 논리(blend 승인 산출·레시피 단계 없음, 동결 `cpt`·`count` 소스 불변, sft·rl 코드 불변).

### 30.3 호환·시험·건조 실행(㉠ 2026-11-20)

**호환**: `pmodel status --json` 을 기준(HEAD aec51ff — git archive)·이 트리에서 같은 출력 루트 읽기 전용 사본(`_registry`·`_index` 복사 + 나머지 링크, 빈 env)으로 돌려 대조 — 117 단계 모두 같음(끝남 55 · 낡음 35 · 막힘 9 · 결정 9 · 꺼짐 5 · 준비 3 · 도는 중 1; problems·alerts·next 도 같음, 다른 칸은 트리 경로뿐). sft·rl·cpt·count 소스는 바뀌지 않음.

**시험**: tools/mix 전부 212 통과(느린 표지 25 — 18 통과 · 7 건너뜀, 따로 돌림) · `toolspec --check` 통과 · `packages/pmodel-testing/tests/test_p1_close_te.py` 18 통과 · `test_prep_v2_marks_consumers.py` 35 통과. 자기 시험 `test_mix_m6.py` 9 — 음성 대조 출력(㉠): 바닥 0 으로 되돌리면 작은 갈래 「{'aihub_criminal': 0, 'gen_only': 0, 'big': 100}」(바닥 1: 2·0·100 — 생성뿐 갈래는 바닥이 있어도 0, 큰 갈래는 같음) · 종단 계획 「원천 갈래 `aihub_criminal`: 꼴 몫 상한(cpt.qa_type_caps) 안에서는 문답을 하나도 붙일 수 없습니다(상한 없이는 2 건)…」(바닥 0) ↔ 바닥 1 은 끝남(붙음 1 · ok · 사후 검사 0) · measure 변조 「floor_items 5 ≠ 규칙의 정수 눈금 바닥 1」·「realized_ratio 1.0 ≠ 산출로 다시 잰 실현 ÷ 명목」 · 열쇠만 같고 근거 문장이 다른 9 건은 지우지 않고 `dup_key_kept_by_form = {value_cloze: 9}`(근거까지 같으면 9 를 지움 — M5 시험 그대로).

**실데이터 건조 실행**: 그림자 출력 루트 둘(output/ 에 쓰지 않음 — `_index` 동시 쓰기를 피해 실행마다 따로), M5 첫 실행(§29.3 — 형사 규칙 문답 때문에 `share_unmet`)과 **같은 파라미터**(입력마다 문서 id 해시 순 앞 2,000 · 정제 21 · 조각 12 · 생성 문답 4 · 규칙 문답 12 — AI Hub 형사 포함 · 실 차단목록 `blocklist-v01` · 저장소 꼴 몫·반복 상한).
- **A(표집 없음)**: **끝남**(산출 그림자 `mix/blend-dry-m6/ac4c355dba05`, 46분 37초 · 최대 33.0 GB), 단독 사후 검사 0. 형사 갈래 = 상한 없이 11 쓰임 → **2 쓰임 붙음**(꼴 `definition` 1 · `proviso` 1 — 바닥으로만 ok 인 행은 이 둘뿐; 행정 8 쓰임은 0.25 로 맞음). 그 밖 갈래의 붙은 수는 M5 둘째 실행(형사 뺌)과 같음(매뉴얼만 5,912 → 5,904 — 아래). 붙은 쓰임 33,470(M5 33,476), 문답 토큰 349.4만(M5 349.5만), 필요 토큰 1억 5,993만(같음), 모델 생성 몫 6.57%(M5 6.58%). 1,000 토큰당 실현 main 20.9 · anneal 55.1 — `realized_ratio` main **0.1046** · anneal **0.1377**(ok 는 참 — 상한 종류). `mix.exposure.doc_level_keys` = 열쇠 2,404 · 노출 11,519 · 최댓값 711(전체 열쇠 12,865 · 최댓값 711 — 가장 많이 쌓인 열쇠가 문서 단위 열쇠). 차단 남은 적중 0.
- **같은 사실 전후**(A, 표본): 지운 생성 문답 **564 → 249**(정의 28 · 뜻 거꾸로 211 · 빈칸 10), 열쇠만 같아 남긴 것 **315**(빈칸 278 · 뜻 거꾸로 37) — data-engineer 검증 수(㉡ §29.4 ⑧ — 249·315)와 같음. 남긴 315 는 모두 경찰 매뉴얼 생성 문답(풀 21,602 → 21,917)이나, 매뉴얼 갈래는 이미 모델 생성 몫 상한 0.30 에 닿아 있어(1,771/5,904 = 0.29997) 붙는 쓰임은 늘지 않음(고르기 순서만 바뀌어 5,912 → 5,904). 눈 검사(㉠ 무작위 셋씩): 남김 — 「긴급체포 뒤 구속영장 신청 48시간」 ↔ 규칙 근거 「압수물 계속 압수 … 48시간 이내 압수수색영장」(다른 사실) · 「통지한 공개일 후 10일 경과 시 내부 종결」 ↔ 「공개를 결정한 날부터 10일 이내」(다른 사실) · 「잠복 1개월」 ↔ 「이의 제기 1개월 이내」(다른 사실); 지움 — 「전유부분」·「실종아동등」·「개인위치정보」 정의(규칙 근거와 같은 문장).
- **B(문서 표집 0.25 — 파일럿 표집 몫 §29.3)**: **끝남**(그림자 `mix/blend-dry-m6-s25/4e215a0de247`, 45분 22초 · 최대 32.6 GB), 단독 사후 검사 0. 표집으로 뺀 도메인 문서 10,897. 작은 갈래: 형사 상한 없이 1 → 1 쓰임(`proviso`), 행정 17 → 3 쓰임(꼴 셋 1 씩 — 바닥으로만 ok), 019 36 · 115 21(0.25 로 맞음). 바닥이 없던 M5 코드라면 형사·행정 둘 다 0 → `share_unmet`(단위 음성 대조와 같은 꼴). `realized_ratio` main 0.0926 · anneal 0.1243. 같은 사실: 지움 61 · 남김 97.
- 대리 탐침 갈래(`arm`)는 미구현이라 종단으로 못 돌림(30.2 ③).
- **data-engineer 검증**(㉡ 2026-11-21 — 검증 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/m6/de/`): 통과. 장부 닫힘·idx = docs·꼴 몫 93/80 행 재셈·`realized_ratio`·`doc_level_keys`·같은 사실 249/315(A)·61/97(B)를 독립 재셈해 일치, 지운 249 는 모두 같은 문장(짧은 쪽 최단 13자), 남긴 315 가운데 거짓 남김 1(「이라 함은」 ↔ 「이란」 — 포함이 안 됨). 덧붙은 지적: ① `realized_ratio` 의 분모는 `qa_per_1k` 행과 같은 「조각이 있는 도메인 문서의 원문 토큰」(조각 없는 문서 토큰은 빠짐 — §19.5 정의 그대로) ② 남긴 매뉴얼 생성 문답의 근거 문장이 잘린 비율이 높음(남겨 붙은 66 쓰임 중 약 42% — 생성기 결함이 드러난 것, 좁힘 탓 아님) → 상류 qagen 의 미종결 근거 문장 거름은 사람 안건(추천: 이번 회차는 두고 실규모 전에 검토).

### 30.4 계약 물음·남은 일(고르지 않음)

1. **contract-designer**: 타입 사전 `cpt_qa_jsonl` 의 `cptqa.attach_lineage` 주석(types.toml · trainset.md §19 의 사본 줄) 「그 조각의 [start, end) 가 attach.at 을 담음」 → 생산자·소비자 구현 「start < at ≤ end(근거 마지막 글자 at − 1 을 담음)」로 고침 — §29.4 ① (가) 안. 이 회차는 types.toml 수정 권한이 없어 고치지 않음. 〔2026-11-21 처리됨 — contract-designer 가 types.toml·trainset.md §19.3 사본 줄을 (가) 안대로 고침〕
2. **spine·ux**: `pmodel show` 요약에 `qa_per_1k.*.realized_ratio`(또는 `mix.adequacy.qa.sources_below_nominal`)를 띄울지 — 이 회차는 measure 칸만 더함.
3. **trainset·계약**: 매뉴얼·교재·학술지 규칙 문답의 단위 열쇠(노출 열쇠 「<문서>#」) — 채우면 `doc_level_keys` 가 0 으로 감.
4. **test-engineer**: `test_mix_m6.py` 의 바닥·같은 사실 좁힘·`realized_ratio`·`doc_level_keys` 를 계약 시험으로(§19.4.1 ⑧ 〔〕 문안 — 작은 갈래가 멈추지 않음, 생성뿐 갈래는 멈춤).

## 31. 판 9 문안 — 회차 MX-rw: 지시학습 몫 전체 기준 · C 갈래 혼합 S_C · 응답 재작성 산출 받기 · 되새김 0 · 객관식 보고(사람 결정 D2-0603 ①②·D2-0608, D2-0579 [2]·D2-0584 ③⑥·D2-0588 ②, 계약 문안 2026-11-22 — 구현 회차 MX-rw 끝남, 구현 절 §32)

> 근거: **D2-0608**(Q2-228 (나) — 지시학습 몫은 **전체 기준** 경찰 ≥ 0.60 · 경찰 밖 도메인 ≤ 0.10 · 일반 0.30, C 갈래 경찰 ≥ 0.80, 객관식은 도메인 문답에서 · Q2-229 (가)) · D2-0603 ①(본 CPT 되새김 기본 0)·②(경찰 몫) · D2-0606(조율자 기록 — 분모 정정) · D2-0579 [2](응답 꼴 「짧은 근거 + 마지막 줄 `답: …`」, 정답 일치분만) · D2-0584 ③(재작성 한 번을 B0·B1·C 가 함께)·⑥(C 분량 30,000) · D2-0588 ②(017 도 재작성) · D2-0557 ②·D2-0561(casegen 경찰 몫 덧붙임 키 — 쓰임 미확정이라 선언만, 그대로) · D2-0048(다른 단계 상태를 바꾸지 않음) · D2-0049(값은 config 한 곳). 이음의 정본: 설계 `docs/design/two-lines-post-training.md` §2.6 · `docs/tools/respgen.md` §4·§5·§9 · `docs/tools/sft.md` §3(혼합 하나만 받음).
>
> 이름: 이 「판 9」는 §27 의 처음 이름 「판 9」(지금 판 8 둘째 몫)와 다른 판이다. 이 절이 §19 와 겹치면 이 절이 이긴다. 이 회차는 **계약 문안만** — 코드·tool.toml·types.toml record·config 실키는 구현 회차 MX-rw(§31.11)가 시험과 한 커밋씩. 수치 표기 ㉠ = 이 회차가 셈, ㉡ = 원문에서 읽음, ㉢ = 들은 것.

### 31.1 무엇이 바뀌나

| 항목 | 지금(판 8) | 판 9 |
|---|---|---|
| ① 경찰 몫 하한 `sft.mix.police_share_min` 0.60 | 분모 = 도메인 몫(전체 0.70) → 전체의 0.42 | **분모 = 전체 건수** → 전체의 0.60. 키 이름·값 그대로, 뜻만 바뀜 · 몫 규칙 이름 `police_in_domain` → **`police`** |
| 경찰 밖 도메인 ≤ 0.10 | 없음 | 새 키 없음 — 일반 목표와 경찰 하한에서 따라 나옴(1 − 0.30 − 0.60). measure `mix.sft_composition` 으로 보임 |
| ② C 갈래 혼합 S_C | 없음 | 새 명령 **`sft-instruct-start`** — 경찰 ≥ 0.80(전체), 일반 몫 = 새 키(사람 값 Q2-230), 총 건수 = `sft.instruct_start.max_records` |
| ③ 재작성 산출 `sft_rewritten_jsonl` | mix 의 is_a 사본에 없어 거부됨 | `human` 역할로 받음 — 원 산출과 함께 오면 거부 · 재작성 안 된 객관식·단답이 오면 거부 · 실패분은 되채우지 않음 · 생산자 기록은 한 단계 거슬러 읽음 |
| ④ 되새김 0 | 계산은 0 이지만 되새김 원천 입력을 줘도 받음 | 되새김 0 이면 되새김 원천 입력을 거부(`replay_not_allowed`) · 되새김 전용 값이 비어도 막지 않음 · 칸은 0 과 빈 표 |
| ⑤ 객관식 | 셈 없음 | measure `mix.sft_forms` — 목표·문턱 없이 보고만 |

### 31.2 ① 경찰 몫을 전체 기준으로 — 키 처리

1. **키 처리(설계 범위)**: `sft.mix.police_share_min` 의 이름과 값 0.60 은 그대로 두고 **분모만 「총 건수」로** 바꾼다. 까닭 ㉮ 사람이 정한 숫자(0.60)가 설정에 그대로 보임 — 도메인 안 비율로 환산하면(0.60 ÷ 0.70 = 0.857…) 반올림 값이 하한을 낮추는 문제도 생김(0.857 × 0.70 = 0.5999) ㉯ 이 잎을 실행 열쇠로 받는 단계가 지금 **0**(㉠ 2026-11-22 recipe.yaml — mix 단계는 `tiny_mix`·`token_census`·`compare_mix` 셋이고 명령은 동결 `cpt`·`count`, sft·blend·rl 단계 없음; `sft.mix` 에서 레시피가 받는 잎은 `police_share_targets` 하나) → 뜻을 바꿔도 낡는 단계 0 ㉰ 새 키를 만들고 옛 키를 지우면 지운 키 선언(cf1)·처분 표·`outdated.toml` 이 함께 바뀌고 얻는 것이 없음. 갈린 사실은 만나는 자리마다 적는다(config 주석 · §19.1 C6 줄 · 몫 규칙 이름).
2. **옛 뜻으로 읽는 길 막기**: 몫 규칙 이름을 `police_in_domain` → **`police`**(`kind = min`, `basis = records`, `denominator` = 총 건수)로 바꾼다. 소비자 sft 는 `mix.shares` 가 모두 ok 인지만 보므로(sft.md §13 `inputs.records_requires`) 영향이 없다(㉠ `police_in_domain` 을 쓰는 곳은 mix 의 코드·시험·tool.toml·이 문서뿐 — grep).
3. **계획(§19.4.2 ② 고침)**: 경찰 하한 건수 = ⌈N × `police_share_min`⌉(옛 ⌈N_도메인 × …⌉). 채우는 순서 그대로 — 사람 저작 경찰 → 생성 경찰 → 반복(`mix.sft_max_repeats` 안) → 도메인 나머지(사람 저작 먼저).
4. **경찰 밖 도메인 ≤ 0.10 은 키를 두지 않는다**: 도메인 몫 = N − 일반 목표(`general_ratio`, 안전 포함)이고 경찰 ≥ 하한이므로 경찰 밖 도메인 ≤ N × (1 − `general_ratio` − `police_share_min`) = 0.10 이 저절로 성립한다. 같은 양을 두 키로 적지 않는다. measure **`mix.sft_composition`** `{police, nonpolice_domain, general, safety}`(각 `{records, share}` — 분모 총 건수)로 보이고, 사후 재셈(`mix.shares_recount`)이 같은 정의로 다시 셈.
5. **새 시작 전 검사 `params.shares_sum`**: `general_ratio + police_share_min ≤ 1` 그리고 `general_safety ≤ general_ratio`(S_C 는 그 명령이 받은 값). 어기면 `param_invalid`(config · 2) — 「일반 몫 <a> 와 경찰 몫 하한 <b> 의 합이 1 을 넘어(또는 안전 몫 <c> 가 일반 몫보다 커서) 둘 다 지킬 수 없습니다. 설정을 고치려면 먼저 사람 결정을 받습니다」. 까닭: `sft.general_ratio` 주석의 비교 범위 0.3~0.6(D2-0523) 가운데 0.40 을 넘는 점은 전체 기준 경찰 0.60 과 함께 설 수 없음 — 그 범위를 어떻게 할지는 **Q2-231**.
6. **기존 처리 그대로**: 재료가 모자라면 혼합이 거부하고 실현 가능한 최대를 알림(D2-0522 Q2-176 ⑤) · `mix.sft_total_records` 가 null 이면 「반복 없이 모든 몫을 지키는 최대」와 몫별 재료 표를 보고하고 멈춤(Q2-176 ①).

### 31.3 경찰 몫 재료 — 총량 결정 전에 알아 둘 셈(㉠ 2026-11-22, 승인 산출 전수 · /tmp 셈 스크립트 `python3 -I` · 읽기만)

| 재료(승인 산출) | 경찰 몫 기록 | 그 가운데 재작성 대상(객관식·단답) | 그대로 통과(서술형) |
|---|---|---|---|
| trainset 형사 법령 문답(`aihub-criminal-sft`) | 70,863 | 35,412(객관식) | 35,451 |
| trainset 115 형사 쟁점(`aihub-115-sft`) | 10,456 | 10,456(극성) | 0 |
| trainset 행정 법령 문답 중 경찰 소관(`aihub-admin-sft`) | 778 | 390 | 388 |
| sftgen 대량(시범 산출 제외 — 매뉴얼 6,263 · 교재 1,333 · 법령 424 · 행정규칙 270 · 수사 교재 44) | 8,334 | 0(재작성 대상 아님 — 설계 §2.2) | 8,334 |
| **합** | **90,431** | 46,258 | 44,173 |

- 법령 조문 과제(`law-sft` 181,419 — 조문 번호 4지 139,313 포함)에는 경찰 몫 표지가 없다(생산자 trainset 의 몫 이름 규칙 — T2 형사·행정 문답에만 표지, trainset.md §5). 형법·형사소송법 등 경찰 소관 법령의 조문 과제를 경찰 몫으로 셀지는 trainset·config 몫 이름의 일(이 회차 밖 — 보고만).
- 경찰 ≥ 0.60(전체)에서 지킬 수 있는 총 건수 N 의 위 끝(어림 — 재작성 통과율 p 가정, 반복 상한 `mix.sft_max_repeats` = 2 ㉡ config):

| 재작성 통과율 p | 경찰 재료 | 반복 없이 | 반복 2 까지 |
|---|---|---|---|
| 1.0 | 90,431 | 약 15.1만 | 약 30.1만 |
| 0.7 | 76,554 | 약 12.8만 | 약 25.5만 |
| 0.5 | 67,302 | 약 11.2만 | 약 22.4만 |

  - 지시학습 총량(조율자 전달 「30~40만」 ㉢ — 정본은 mix 보고 뒤 사람이 적는 `mix.sft_total_records`)은 위 끝 근처이거나 넘는다. mix 의 보고(총량 null → 최대값과 재료 표를 알리고 멈춤)가 이 표를 실측으로 보이고 사람이 총량·반복을 고른다 — 이 문서는 값을 정하지 않는다.
  - S_C(30,000 × 0.80 = 경찰 24,000)는 반복 없이 선다(p = 0.5 에서도 재료 67,302).

### 31.4 ② C 갈래 혼합 S_C — 새 명령 `sft-instruct-start`

1. **왜 새 명령인가(설계 범위)**: S_C 는 S 와 같은 규칙·같은 입력에 **세 값만 다르다**(경찰 하한 · 일반 몫 · 총 건수). 레시피에는 리터럴 파라미터 자리가 없고(§19.3 ③), 설정 읽기 장치는 같은 명령의 같은 파라미터가 다른 키를 받으면 `config_value_mismatch` 로 막으므로(§19.3 ②) `sft` 명령으로는 S_C 값을 넘길 수 없다. 갈래 덮어쓰기 자리(§19.3 ⑤ `experiments.arm_params`)는 대리 실험 갈래용이라 사람 값(0.80)을 `experiments` 아래로 옮기게 되어 쓰지 않는다. 레시피의 `command:` 는 리터럴이라 갈래를 가르는 정당한 자리다. 코드는 `sft` 와 같은 길(파라미터 배선만 다름).
2. **S 의 부분집합이 아니다**: S_C 의 경찰 몫(0.80)이 S(0.60)보다 커서 S 에서 고르게 뽑으면 지킬 수 없다 → **같은 입력에서 따로 혼합**한다(같은 `mix.seed`·같은 순서 열쇠 `sha256("<seed>:<레코드 id>")` — 두 혼합의 겹침은 저절로 큼). 설계 §2.6 의 「C 는 그 부분집합」은 「같은 재작성 산출에서 뽑음」으로 고쳐 적는다(설계 판 6).
3. **파라미터 배선**:

| 파라미터 | `sft`(S — B0·B1·2×2) | `sft-instruct-start`(S_C — C) |
|---|---|---|
| `police_share_min` | `sft.mix.police_share_min`(0.60) | **`sft.mix.instruct_start_police_share_min`**(0.80 — 전체 기준, D2-0608) |
| `general_ratio` | `sft.general_ratio`(0.30) | **`sft.mix.instruct_start_general_ratio`**(새 — 사람 값 **Q2-230**; 결정 전 `pending` → `param_value_missing`) |
| `sft_total_records` | `mix.sft_total_records`(null — 최대를 알리고 멈춤) | `sft.instruct_start.max_records`(30,000 — D2-0584 ⑥; 소유 접두 밖이라 처분 없이 배선) — 목표 건수, 못 채우면 `share_unmet` |
| 그 밖(안전·거절 몫 · 생성분·독해·행정문서 상한 · 긴 응답 · 원천 목록 · 경찰 이름 두 목록 · 반복 상한 · seed · 오차 · 차단 · 보존) | 그대로 | **S 와 같은 키** — 처분 `read` 목록에 `sft-instruct-start:<같은 파라미터>` 를 더함 |

   - 안전 몫 `sft.general_safety`(0.03)는 「전체의 3% — 일반 몫 안」 뜻 그대로 — S_C 의 일반 몫이 0.03 보다 작으면 `params.shares_sum` 이 막음(§31.2 ⑤).
   - 산출: 같은 타입 `mixed_training_jsonl`(산출 역할 `mixed`). measure **`mix.line`** = `"S"` | `"S_C"`(명령에서 정함 — C 학습 단계가 S_C 를 받았는지 소비자가 볼 수 있는 자리; sft 가 이것을 검사할지는 sft 계약 회차).
   - 소유 접두 `sft.mix` 안의 새 잎 둘은 **구현 커밋에서만 실키**(tool.toml `[config_reads.leaves]` 처분 + cf1 새 키 선언과 한 커밋). 처분보다 먼저 실키로 넣으면 정적 시험(§19.3 ③ ①)이 실패하고 혼합 run 이 `config_key_unread` 로 막힌다. 지금은 config 주석 제안.

### 31.5 ③ 응답 재작성 산출(`sft_rewritten_jsonl`)을 받는 규칙

1. **역할**: 새 역할을 두지 않고 `human` 이 받는다 — 타입이 `sft_jsonl` 의 is_a 하위(types.toml ㉠). mix 의 is_a 사본(`typechecks.IS_A`)에 `"sft_rewritten_jsonl": "sft_jsonl"` 을 더한다(사본 대조 시험이 types.toml 과 맞춤). 까닭: 재작성 산출은 「같은 기록의 다른 렌더」(id·meta 그대로)이고 대상 밖 기록도 그대로 실어(respgen §4) 원 산출의 쓸 수 있는 기록을 모두 담는다 → 원 산출을 함께 받을 까닭이 없다.
2. **재작성분 우선 = 원 산출과 함께 받지 않음**(새 시작 전 검사 `inputs.rewrite_not_doubled`): 재작성 입력 manifest 의 `parents` 가운데 역할 `records` 의 content_id 가 같은 실행의 다른 `human` 입력 content_id 와 같으면 `input_invalid` — 「`<원 산출>` 과 그 재작성 산출 `<재작성 산출>` 을 함께 받았습니다. recipe.yaml 의 이 단계 입력에서 원 산출을 뺍니다」. 같은 원천의 다른 판(옛 trainset 판의 재작성 + 새 trainset 판)은 같은 id 가 두 번이라 기존 id 중복 재확인이 잡음. (v1 은 두 원천을 함께 읽고 유형으로 건너뛰다 「같은 질문 두 번 + 정답 키가 응답 자리에 있는 틀린 쌍」을 냄 — §31.15.)
3. **재작성 안 된 객관식·단답은 거부**(새 시작 전 검사 `inputs.response_form` · 새 오류 **`response_form_unmet`**): 파라미터 `response_form`(← `sft.response_form.form` — 소유 접두 밖, 처분 없이 배선)이 `rationale_then_answer_line` 이면,
   - `human` 입력 가운데 타입이 정확히 `sft_jsonl`(재작성 아님)인 산출에 꼴(`meta.task.form`)이 **재작성 대상 일곱**(`mcq`·`polarity`·`span`·`unanswerable`·`cloze`·`set`·`date` — respgen 대상 표 `RW_SCOPE_V1` 의 꼴 열을 옮긴 사본 `RW_FORMS_V1`, 같은지는 계약 시험)인 기록이 하나라도 있으면 거부.
   - 재작성 산출 안에서도 대상 꼴인데 `meta.rewrite.applied = false` 인 기록이 있으면 같은 오류(생산자 `rewrite.passthrough_bytes` 를 소비자로서 다시 확인 — 기록 수만 셈).
   - 서술형(`open`·`summary`)만 든 `sft_jsonl`(앞으로의 일반 지시 원천 변환분 등)은 그대로 받음. `generated` 역할(sftgen — 재작성 대상 0 · casegen — 쓰임 결정 전)은 이 검사 밖(respgen 판 2 때 다시).
4. **재작성 실패 기록은 되채우지 않는다**: 대상인데 실패한 기록은 재작성 산출에 없고(`sft.response_form.keep = answer_match_only` — respgen §1), ②·③ 때문에 원 산출에서 되살릴 길도 없다. 실패로 재료가 줄어 몫이 모자라면 기존 규칙(`share_unmet` — 사람이 값·재료를 고침)이 다룬다. `share_unmet` 문구에 「재작성에서 빠진 기록 <n>(mix.rewrite)」을 덧붙인다.
5. **생산자 기록을 읽는 검사는 한 단계 거슬러 감**: 재작성 산출의 manifest 에는 보존 목록 부모(`registry`)가 없고 resolved_config 에 몫 이름 목록(`share_tags_known`)이 없다(respgen 산출의 부모는 `records`·`model` — tool.toml ㉠). 그래서 `inputs.registry_same`·`inputs.producer_config_same`(몫 이름 목록 · 045 참조문 처리)은 재작성 입력이면 **부모 `records` 산출(trainset)의 manifest·resolved_config** 로 본다(그 부모를 content_id 로 찾고, 없으면 `input_missing`). 기록 단위 검사(`split.*` · `record.lineage` · 차단 재료 `bm-1` · 노출 열쇠)는 재작성 기록 자체로 센다(meta 그대로 — respgen §9 requires 상속).
6. **재작성 설정 대조**(`inputs.producer_config_same` 짝 하나 더함): 재작성 입력 resolved_config 의 `params.form` ↔ 이 실행의 `response_form` — 다르면 `producer_config_mismatch`.
7. **재작성 모델 하나**(새 시작 전 검사 `inputs.rewriter_single`): 한 혼합 안 재작성 입력들의 재작성 모델(resolved_config `params.model.content_id`)이 모두 같아야 함 — 다르면 `input_invalid`(「재작성 입력들의 재작성 모델이 둘 이상입니다(<목록>). 한 혼합은 한 모델이 한 번 다시 쓴 자료만 씁니다 — 같은 모델로 다시 쓴 산출로 맞춥니다」). 까닭: B0·B1·C 는 한 모델이 한 번 다시 쓴 자료를 함께 쓴다(D2-0584 ③ · 설계 §2.3). 짝이 아닌 모델은 생산자의 `rewriter_not_pair` 가 이미 막음 — 혼합은 같은지만 본다. 배포 출발을 짝과 다른 모델로 고르면(설계 §2.3) S_C 는 그 모델의 재작성 산출로 따로 혼합하므로 S 와 S_C 의 재작성 모델이 다를 수 있다(각 혼합 안에서는 하나).
8. **표본 재작성 산출**: 기존 `inputs.not_sample`(spine 공용 판정 — respgen 의 `respgen.sample` 이 null 이 아니면 표본) 그대로 → `input_is_sample`.
9. **measure `mix.rewrite`**: `{by_input: {<입력 열쇠>: {source, rewriter_content_id, records_seen, applied, passed_through, producer_dropped{<사유>: n}}}, applied_share}` — `records_seen`·`applied`·`passed_through` 는 혼합이 입력을 읽으며 셈, `producer_dropped` 는 생산자 measure `respgen.counts.dropped` 를 옮겨 적은 사본(다시 세지 않음 — 칸 설명에 그렇게 밝힘), `applied_share` = 산출 기록 가운데 `meta.rewrite.applied = true` 의 몫(보고만). 재작성 입력이 없는 실행은 `{by_input: {}, applied_share: null}`(재지 않은 칸은 null).
10. **출력 기록**: 입력 기록 그대로(`meta.rewrite` 포함) + `meta.mix`(§19.8 — 칸을 더하지 않음). 렌더·손실 마스크는 학습 도구 sft 몫 그대로.

### 31.6 ④ 되새김 0 — blend 가 되새김 재료 없이 도는 규칙(§19.4.1 ⑥ 의 〔D2-0603 ①〕 문장을 규칙으로)

1. `replay_ratio = 0`(본 학습 run 의 값 또는 갈래 덮어쓰기 값)이면 **되새김 원천 입력을 받지 않는다**: `corpus` 입력 가운데 원천이 `replay.channel_sources` 에 든 산출이 있으면 새 오류 **`replay_not_allowed`**(config · 2 — `rephrase_not_allowed` 와 같은 꼴, 새 시작 전 검사 `inputs.replay_unused`). 까닭: 쓰지 않는 입력이 실행 열쇠에 들어 그 산출이 바뀔 때마다 blend 가 까닭 없이 낡음.
2. 되새김 전용 값(`replay.channel_ratio`·`channel_sources`·`english_channel`·`genre_caps`·`aihub121_council_max_share`·`empty_channel`)은 비어 있어도(null) `param_value_missing` 으로 막지 않는다. 값이 있으면 읽고 대조(`config_value_mismatch`)는 그대로. 남는 틈(기록만): 이 값들은 파라미터라 바꾸면 되새김 0 run 도 낡는다 — 실행 열쇠는 조건에 따라 키를 빼지 못함(spine 규칙 그대로, 고치지 않음).
3. 원천 배정 검사(`source_unassigned`)는 들어온 입력에만 — 되새김 원천이 없으면 채널 쪽은 할 일이 없음.
4. 기록: `mix.shares.replay` = `{nominal 0, realized 0, ok true}` · `mix.replay_plan = {}`(채널 칸을 두지 않음 — 「빈 채널 손실」로 적지 않음) · 점검표 `mix.adequacy.forgetting_risk` 는 `replay_nominal 0`·`replay_realized 0`·`channels {}` · `required_tokens.replay 0` · 사후 재셈이 되새김 문서 0 을 확인(`mix.blend_ledger.units.replay_docs = 0`).
5. 0 이 아닌 갈래(대리 탐침 0.05·0.10·0.25 — B2)는 판 8 규칙 그대로(되새김 원천 입력을 받고, 재료 없는 채널은 총량을 줄이고 기록).

### 31.7 ⑤ 객관식 몫 — 보고만

- measure **`mix.sft_forms`**: `{by_bucket: {domain | general | safety: {<꼴>: n}}, mcq: {records, share, police, nonpolice_domain, by_source{<원천>: n}}}` — 꼴 = 입력 `meta.task.form`(꼴 칸이 sft_jsonl 열거와 다른 생성 기록은 그 값 그대로, 없으면 `none`). **목표·상한·문턱 없음** — D2-0608 의 「객관식은 도메인 문답에서」는 재료가 어디서 오는지의 방향이지 기계 판정 기준이 아니다(정하면 사람 값 — 그때 Q2). S·S_C 둘 다 냄.
- 재료 ㉠(2026-11-22, 승인 지시학습 산출 전수): 객관식 270,272 — 경찰 몫 35,802(형사 35,412 · 행정 390) · 경찰 밖 도메인 234,470(법령 조문 번호 139,313 · MRC 151 36,712 · MRC 016 28,193 · 행정 30,252). 일반 몫 원천 0(017 뉴스 독해는 스팬·극성·답 없음 꼴). 경찰 밖 도메인이 전체의 0.10 이하라 혼합 안 객관식은 형사 객관식과 경찰 밖 몫의 일부에서 온다 — 실현은 이 measure 로 보임.

### 31.8 시작 전 검사 · 오류 · measure (판 9 더함)

- 시작 전 검사 더함: `params.shares_sum`(sft·sft-instruct-start) · `inputs.rewrite_not_doubled` · `inputs.response_form` · `inputs.rewriter_single`(둘 다) · `inputs.replay_unused`(blend). 뜻 바뀜: `inputs.registry_same`·`inputs.producer_config_same`(재작성 입력은 부모로 — §31.5 ⑤⑥), `inputs.shares_feasible`(전체 기준).
- 오류 더함:

| 이름 | class · exit | recovery |
|---|---|---|
| `response_form_unmet` | input · 2 | 「입력 `<이름>` 에 응답을 다시 쓰지 않은 객관식·단답 기록이 <n> 건 있습니다(꼴 <꼴 목록>). 지시학습 응답 꼴(설정 sft.response_form.form — 짧은 근거 + 마지막 줄 답)을 지키려면 그 원천의 응답 재작성 단계(respgen) 산출을 입력으로 씁니다 — recipe.yaml 의 이 단계 입력을 원 산출에서 재작성 산출로 바꿉니다. 응답 꼴을 바꾸려면 먼저 사람 결정을 받습니다」 |
| `replay_not_allowed` | config · 2 | 「되새김 비율(cpt.replay_ratio)이 0 인데 되새김 원천 입력 `<이름>`(원천 <원천>)이 들어왔습니다. 쓰지 않는 입력은 결과를 까닭 없이 낡게 하므로 시작하지 않습니다 — recipe.yaml 의 이 단계에서 그 입력을 뺍니다. 되새김을 쓰기로 했다면 먼저 비율 결정을 바꿉니다」 |

- 기존 이름을 씀: `param_invalid`(몫 합) · `input_invalid`(함께 받음 · 재작성 모델 둘) · `producer_config_mismatch`(재작성 꼴) · `input_missing`(부모 없음) · `param_value_missing`(S_C 일반 몫 `pending`) · `share_unmet`(문구 덧붙임).
- measure 더함: `mix.sft_composition` · `mix.rewrite` · `mix.sft_forms` · `mix.line`. 이름 바뀜: `mix.shares.police_in_domain` → `mix.shares.police`(S·S_C 같은 이름 — 값은 그 명령의 하한).

### 31.9 타입 — types.toml

- record 문자열은 바꾸지 않는다. `mixed_training_jsonl` 은 아직 자리표시 — §19.8 의 record·checks·requires 를 옮기는 일은 구현 회차가 test-engineer 와(판 9 는 record 칸을 더하지 않음: `meta.rewrite` 는 입력 칸이 그대로 실려 오고, `mix.line` 은 measure).
- `sft_rewritten_jsonl` 의 주석 한 줄(「mix 의 역할 타입 정확 일치 대조는 MX-rw 가 고침」)만 사실대로 고침 — 판 8 회차 MX 가 이미 하위 타입을 받게 했고 mix 의 is_a 사본에 이 타입만 없음(이 회차, 주석).

### 31.10 판 · 호환 · 레시피 · config

- `contract_version` 8 → **9**. `[compat] compatible_from = 5, commands = ["cpt", "count"]` 그대로 — 동결 두 명령의 출력 바이트가 그대로라는 시험이 증거(판 7·8 과 같은 방식). 지금 레시피의 mix 단계는 동결 명령 셋뿐(㉠) → **낡는 단계 0** 이어야 함(구현 회차가 `pmodel status --json` 전후로 확인).
- 레시피(배선 회차 — 조율자): `sft_main`(S) · `sft_instruct_start`(S_C) — `human` 입력은 재작성 대상 꼴이 있는 원천이면 `respgen_<원천>` 산출, 서술형만인 원천이면 trainset 산출. 대상 꼴이 있는 원천을 trainset 산출로 배선하면 `response_form_unmet` 으로 실행 전에 막힘(레시피 시험으로도 — test-engineer).
- config(지금은 **주석만** — 실키는 구현 커밋과 cf1 선언을 한 커밋): `sft.mix.instruct_start_police_share_min: 0.80` · `sft.mix.instruct_start_general_ratio`(값 = Q2-230 결정 뒤). `sft.mix.police_share_min` 0.60 은 값 그대로·주석만 고침(판 9 부터 전체 기준). `sft.mix.police_share_extra_targets`(casegen 덧붙임 — D2-0557 ②)는 쓰임 결정(D2-0561) 전이라 키 없음 그대로 — 처분을 `sft`·`sft-instruct-start` 둘 다 읽음으로 넓혀 둠(키가 없으면 빈 목록 — 판 8 그대로).

### 31.11 구현 회차 MX-rw(tool-builder mix + test-engineer 분리 — 이 회차는 코드 없음)

| 일 | 내용 | 어림 |
|---|---|---|
| ① 몫 전체 기준 | 경찰 하한의 분모 · 몫 규칙 이름 `police` · `params.shares_sum` · `mix.sft_composition` · 최대 N 보고 표(재작성 통과 후 재료로) | 0.3일 |
| ② S_C 명령 | `sft-instruct-start` — `[tool].commands`·consumes 의 `commands` 목록·`[parameters]`(같은 이름) · `[config_reads.leaves]`(새 잎 둘 + 기존 sft 잎의 read 목록 넓힘) · `mix.line` · config 실키 둘(일반 몫은 Q2-230 값 — 결정 전이면 `pending` 실키로 넣어 S_C 만 `param_value_missing`) + cf1 `NEW_KEYS_SINCE_BASE` | 0.5일 |
| ③ 재작성 받기 | is_a 사본 · `inputs.rewrite_not_doubled`·`inputs.response_form`(`RW_FORMS_V1` 사본)·`inputs.rewriter_single` · 부모 거슬러 읽기(`registry_same`·`producer_config_same`) · 꼴 짝 · `mix.rewrite` · `share_unmet` 문구 | 0.7일 |
| ④ 되새김 0 | `inputs.replay_unused`·`replay_not_allowed` · 되새김 전용 값 null 허용 · 칸 0·빈 표 | 0.3일 |
| ⑤ 객관식 보고 | `mix.sft_forms` | 0.1일 |
| 시험(test-engineer) | 음성 대조 — 원 산출 + 재작성 함께 · 대상 꼴 원 산출 · 대상 꼴 applied false · 재작성 모델 둘 · 표본 재작성 · 부모 보존 목록 다름 · 꼴 설정 다름 · 몫 합 > 1 · 안전 > 일반 · 되새김 0 에 되새김 입력 → 각각 잡힘 / 양성 — 재작성 산출(가짜 엔진 respgen 산출 — `engine.name = fake` 로 갈림)만으로 S 혼합 · S_C 경찰 0.80 실현 · 되새김 0 blend 가 되새김 입력 없이 끝남 / 사본 대조 `RW_FORMS_V1` ↔ respgen `RW_SCOPE_V1` 꼴 열, `IS_A` ↔ types.toml / `cpt`·`count` 바이트 불변 / 정적 시험(§19.3 ③)·cf1 | 0.5일 |
| 표본 건조 실행 · data-engineer | 그림자 출력 루트(output/ 에 쓰지 않음) — S 최대 N 보고 표 · S_C 30,000 · 되새김 0 blend | 0.3일 |

- 합 **약 2.5~3 실작업일**(구현 약 1.9 · 시험 0.5 · 검증 0.3). 선행: respgen R1·R1b(가짜 엔진 산출로 시험 가능 — 실제 재작성 산출은 R2 실행 뒤). Q2-230 은 구현을 막지 않음(S_C 실행만 막힘). 진행 중 단계(논문 qagen)와 겹치는 파일 없음. 지금 `tools/mix/tests/test_mix_v8.py::test_is_a_copy_matches_types_toml` 은 HEAD 에서 이미 실패한다(㉠ 2026-11-22 — respgen R1 이 types.toml 에 `sft_rewritten_jsonl` 을 더했고 mix 사본은 그대로) → ③ 의 사본 갱신으로 풀림.

### 31.12 영향받는 도구

- **mix** — 구현 회차 MX-rw(위 표).
- **sft**(문서만 — 다음 sft 문서 회차): sft.md §2 표의 「경찰 몫」 줄과 §7 C 줄의 「도메인 안 경찰 몫 0.80」을 「전체 기준 0.80」으로, C 학습 단계가 받은 혼합의 `mix.line = S_C` 를 확인할지(sft 계약 판단). 이 회차는 sft.md 를 고치지 않음(다른 에이전트 작업 중).
- **respgen** — 변경 없음(산출 꼴 그대로 — 이 절이 그 산출을 받는 쪽 규칙). respgen.md §12 의 「mix 정확 일치 대조」 문장에 이 절을 가리키는 표시만.
- **trainset · sftgen · casegen · cpt** — 변경 없음.
- **레시피(조율자)** — S·S_C 배선(§31.10). **test-engineer** — §31.11 시험 · cf1 선언.

### 31.13 사람이 정할 것 → `docs/decisions/open.md`

- **Q2-230** C 갈래 혼합(S_C)의 일반 지시 몫 — 경찰 ≥ 0.80(전체)이면 일반 몫은 0.20 이하라 S 의 0.30 을 그대로 쓸 수 없음.
- **Q2-231** 일반 비율 비교 범위 0.3~0.6(D2-0523) — 경찰 ≥ 0.60(전체)과 0.40 넘는 점에서 함께 설 수 없음.
- 지시학습 총량(`mix.sft_total_records`)은 기존대로 mix 보고 뒤 사람 결정(Q2-176 ①) — 새 물음 없음(§31.3 의 표가 그 보고의 미리 보기).

### 31.14 폐포 검사(이 회차)

| 검사 | 결과 |
|---|---|
| ① frozen 게이트가 요구하는 측정값의 생산자 | 이 판은 게이트를 더하지 않음 — 해당 없음 |
| ② consumes 요구 ⊆ 생산자 checks | `human` 이 받는 `sft_rewritten_jsonl` 의 requires = `sft_jsonl` 상속 다섯(`split.*` 넷 · `record.lineage`) — 혼합이 소비자로서 이미 다시 셈(§19.4.4 · §31.5 ⑤). 생산자 checks(`rewrite.*` 여덟)는 혼합이 요구하지 않고, §31.5 ③ 의 applied 확인은 소비자 재확인 |
| ③ 단계 그래프가 types 로 이어지나 | trainset `sft_jsonl` → respgen `sft_rewritten_jsonl`(is_a `sft_jsonl`) → mix `sft`·`sft-instruct-start` → `mixed_training_jsonl` → sft `train` — spine FL-04(is_a) · mix is_a 사본에 더함 |
| 결정 ↔ 키 | D2-0608 경찰 ≥ 0.60(전체) → `police_share_min`(뜻 바뀜) · 경찰 밖 ≤ 0.10 → 따라 나옴(키 없음, measure) · 일반 0.30 → `sft.general_ratio` · C ≥ 0.80 → `instruct_start_police_share_min` · 객관식 → `mix.sft_forms`(보고) · C 의 일반 몫 → 결정 없음 → Q2-230 · D2-0603 ① 되새김 0 → §31.6 |

### 31.15 v1 에서 가져온 것 · 버린 것(D2-0054 — v1 `dsm/pipeline/stages/s06_assemble/run.py` 의 `_unit_sft_assemble` ㉠ 직접 읽음)

- **버림**: v1 은 응답 없는 골격 원천과 응답을 붙인 원천을 **함께 읽고 유형 목록으로 건너뛰었다**(D-0592 — 둘 다 읽으면 같은 질문이 두 번 들어가고 한쪽은 정답 키가 응답 자리에 있는 틀린 쌍). v2 는 건너뛰기 대신 **함께 받으면 시작 거부**(§31.5 ②)와 **재작성 안 된 대상 꼴 거부**(§31.5 ③)로 구조에서 막는다.
- **버림**: v1 의 「같은 응답 글 반복 상한」(D-0607 — 유형별 상한)은 들이지 않는다. 재작성 응답은 근거 문장을 가져 같은 글이 되풀이될 일이 적고, 상한 값은 정한 적 없는 새 기준이라 필요하면 시범 보고(`mix.rewrite`·respgen 길이 분포) 뒤 사람 값으로.
- **가져옴**: 「유형 목록은 계약이 정본, 코드에 박지 않음」 — v2 는 대상 꼴 목록을 respgen 계약 상수의 사본으로 두고 계약 시험이 대조.

## 32. 구현 절 — 판 9 회차 MX-rw(§31 ①~⑤)(2026-11-22, tool-builder) — 계약 문안은 §31 그대로, 이 절은 구현이 정한 것과 남은 물음

> 코드: `tools/mix/src/pmodel_mix/sftmix.py`(명령 둘 `SFT`·`SFT_INSTRUCT` · 세 키 표 `CMD_KEYS` · `LINE` · `RW_FORMS_V1` · `is_rewritten`·`producer_of` · `_rewrite_findings`·`_shares_sum_findings` · `composition`·`forms_of` · `rewrite_dropped`) · `blendmix.py`(`_value_findings` 되새김 0 · `read_docs` 의 `replay_off` · `plan` 의 `chans` · 사후 검사 되새김 0 확인) · `params.py`(`general_ratio` 가 `pending` 을 받음 · 새 파라미터 `response_form`) · `typechecks.IS_A`(`sft_rewritten_jsonl`) · `checks.py`·`cli.py`(명령 `sft-instruct-start`) · `__init__.CONTRACT_VERSION = 9`. 선언: `tool.toml`(판 9 · 명령 · consumes/produces 명령 목록 · precheck 다섯 · `[config_reads.leaves]` 새 잎 둘 + 기존 sft 잎의 read 에 `sft-instruct-start:` · measure 넷 · 오류 둘 · `[parameters]` 다시 생성). config: `recipes/police/config/sft.yaml` 실키 둘(`sft.mix.instruct_start_police_share_min: 0.80` · `sft.mix.instruct_start_general_ratio: 0.10` — **Q2-230 사람 확인 대기, 추천값**). 백업 `work/backup-2026-11-22-mx-rw/sft.yaml.before`. cf1 선언 `NEW_KEYS_SINCE_BASE` 에 두 키.
> 시험: 새 `tools/mix/tests/test_mix_rw.py`(17) · 재료 `rw_fixture.py`(가짜 respgen 산출 — 대상 꼴 다시 씀·대상 밖 그대로·실패분 뺌·applied false 섞기·표본·form 다름) · `sft_fixture.run_sft(command=)`.

### 32.1 구현한 것

| # | 계약 | 구현 |
|---|---|---|
| ① | §31.2 경찰 몫 전체 기준 | `targets()` 경찰 하한 = ⌈N × `police_share_min`⌉. 몫 규칙 이름 `police_in_domain` → **`police`**(분모 = 총 건수, key 칸은 명령의 키). `params.shares_sum`(일반 + 경찰 > 1 또는 안전 > 일반 → `param_invalid`). measure `mix.sft_composition` + 사후 재셈. 최대 N 보고(`mix.sft_capacity`)는 같은 계획 함수라 저절로 전체 기준 |
| ② | §31.4 S_C | 명령 `sft-instruct-start` — `sftmix` 의 같은 길에 `command` 를 넘김(설정 읽기 대조·`params.values_present` 키 이름·`mix.shares` key 칸·본문 `command`·부분 산출 이름). `mix.line` = `S`/`S_C`. 세 값만 `CMD_KEYS` 로 갈림 |
| ③ | §31.5 재작성 받기 | `IS_A` 사본 · `inputs.rewrite_not_doubled` · `inputs.response_form`(`response_form_unmet` — 원 `sft_jsonl` 의 대상 꼴 · 재작성 산출 안 `applied` 참이 아닌 대상 꼴) · `inputs.rewriter_single` · 부모 `records` 로 거슬러 `inputs.registry_same`·`inputs.producer_config_same`·`record.lineage`(시작 전·사후 둘 다) · `params.form` ↔ `response_form` 짝 · `mix.rewrite` · `share_unmet` 문구 「재작성에서 빠진 기록 <n>(mix.rewrite)」 |
| ④ | §31.6 되새김 0 | `replay_ratio = 0` 이면 채널 원천 목록·영어 채널 null 을 막지 않음 · 채널에 배정된 문서가 오면 `replay_not_allowed`(`inputs.replay_unused`) · 채널 칸·`channel.*`·`gutenberg` 행을 두지 않음(`mix.replay_plan = {}`) · 사후 검사가 되새김 문서 0·빈 채널 표를 확인 |
| ⑤ | §31.7 객관식 보고 | `mix.sft_forms`(갈래별 꼴 셈·객관식 몫·경찰/경찰 밖·원천별) + 사후 재셈. 문턱 없음 |

### 32.2 설계 범위 안의 결정(장부 「설계 범위 안의 결정」 후보 — 조율자가 올림)

1. **규칙 `police` 의 분자 = 도메인 갈래의 경찰 기록**(판 8 의 분자 그대로 — 분모만 총 건수). 경찰 몫 이름을 단 기록이 일반·안전 원천 목록의 원천이면 세지 않는다(그런 원천은 지금 없음). 그래서 `mix.sft_composition` 의 넷(경찰·경찰 밖 도메인·일반(안전 제외)·안전)은 합이 총 건수 — 규칙 `general`(안전 포함)과 칸 뜻이 다름을 칸 설명에 적음.
2. **`response_form` 파라미터 기본 null** — null(레시피 배선 전)이면 꼴 검사를 하지 않는다(판 8 과 같은 길, 기존 시험·골든 그대로). 대신 재작성 입력이 있으면 생산자 `params.form` 과의 대조는 null 과도 한다(→ `producer_config_mismatch`) — 재작성 입력을 쓰는 혼합은 사실상 배선을 요구. 레시피가 이 키를 넘기는지는 배선 회차·레시피 시험 몫.
3. **`general_ratio` 가 `pending` 을 받음**(S·S_C 같은 칸 — 파라미터 이름을 가르지 않음). tool.toml 타입은 생성기 규칙대로 `float`(첫 갈래).
4. **되새김 0 판정은 문서를 읽으며**: 정제 산출 manifest 에 원천 칸이 없어 입력 단위로 미리 알 수 없다 → `read_docs` 가 문서 원천이 채널에 배정되면 그 입력을 센다(시작 전 검사 안 — 정제 문서를 한 번 읽은 뒤). 채널 원천 목록이 null 이면 그 입력은 `source_unassigned` 로 걸린다(§31.6 ③ 「들어온 입력에만」).
5. **`mix.rewrite`**: `records_seen`·`applied`·`passed_through` 는 표본 실행이면 고른 기록 수(시작 전 검사가 읽는 범위). `source` 는 기록 `meta.source` 가 하나면 글, 여럿이면 목록(respgen 은 원천 하나에 run 하나라 실산출은 글). `inputs.response_form` 도 표본 실행이면 고른 기록만 본다.
6. **부모 records 를 못 찾으면** `inputs.registry_same` · `input_missing`(보존 목록·생산자 설정·계보를 볼 수 없음). 철회 검사도 같은 산출을 「manifest 를 찾지 못함」으로 따로 알림.
7. **S_C 의 부분 산출 이름 = 명령 이름**(열쇠가 달라 겹치지 않지만 사람이 `_partial` 을 볼 때 가르기 쉽게).
8. **시험 재료 고침 둘**(test-engineer 확인 요청): ㉮ `blend_fixture.BLEND_VALUES` 에 `cpt.replay_ratio: 0.25` — HEAD 에서 이미 5 시험이 실패하고 있었음(㉠ 2026-11-22 — config 가 D2-0603 ① 로 0.0 이 된 뒤 blend 재료가 저장소 값을 읽음: `test_blend_mix::test_end_to_end…`·`test_mix_v8` 둘·`test_scale_golden::test_blend_bytes_unchanged` + 사본 시험 하나). 되새김이 있는 갈래(대리 탐침)의 규칙을 시험하는 재료라 0.25 로 고정, 되새김 0 은 `test_mix_rw` 가 따로 ㉯ `test_sft_mix` 의 몫 미달 시험(0.9 → 0.65 — 0.9 + 0.3 > 1 은 이제 `params.shares_sum`) · 반복 시험(200 × 0.4 = 80 은 재료 밖 → 0.35).
9. **sft 골든의 등가 증명**: `test_scale_golden::test_sft_bytes_unchanged` 를 전체 기준 0.28(= 판 8 의 0.4 × 도메인 0.70 — ⌈100 × 0.28⌉ = ⌈70 × 0.4⌉ = 28, 200 이면 56)로 돌리면 **판 8 골든과 레코드·노출 장부 바이트가 같다**(㉠ — 골든 값 그대로 통과). 판 9 의 sft 변화는 경찰 하한의 분모뿐임을 보임.

### 32.3 호환·시험·status(㉠ 2026-11-22)

- **동결 명령 바이트 불변**: `cpt`·`count` 는 `FROZEN_CONTRACT_VERSION = 5` 를 그대로 적고 이 회차는 두 명령의 코드 길을 바꾸지 않음(바뀐 공용 코드는 `typechecks.IS_A` 한 줄 — cpt 의 입력 타입 대조는 정확 일치라 무관). 판 5·7·8 골든(`test_doc_sample` 문서 표집 골든 · census · BOS 접두 · cpt) 모두 통과 → `[compat] compatible_from = 5, commands = ["cpt", "count"]` 그대로.
- **status 전후**: `pmodel status --json` 을 기준(HEAD 475e78b — git archive)·이 트리에서 같은 그림자 출력 루트(`_registry`·`_index` 복사 + 나머지 링크, 빈 env, 본 저장소 config.local.yaml 사본)로 돌려 대조 — **120 단계 모두 같음, 문제 0 → 0, 낡은 단계 0**. 다른 글은 pmodel.toml 경로 셋과 끝난 mix 단계 여섯(token_census 셋 × 2 줄)의 이유 문구 「지금 판 8 → 9」뿐(호환 판정 그대로).
- **시험**: tools/mix 전부 **247 통과 · 7 건너뜀 · 실패 0**(기준 HEAD 는 5 실패 — 32.2 ⑧ 의 재료 4 + is_a 사본 1, 모두 풀림) · 새 `test_mix_rw.py` 17 통과 · `toolspec --check` 통과 · ruff 통과. `packages/pmodel-testing` 의 `test_contract_tools`·`test_p1_close_te`(cf1 선언 둘 더함)·`test_contract_v7_qa`·`test_contract_v7_spine`·`test_fx_stage_isolation_te` — 실패 2 는 `test_fx3_…[ckpt]`·`[mix]` 로 **기준 HEAD 트리에서도 같은 까닭으로 실패**(시험 재료 사본의 ingest 선언 `raw_files` 가 타입 사전에 없음 — 이 회차와 무관, test-engineer 확인 요청).
- **data-engineer 독립 검증**: 통과(㉡ 2026-11-22 — 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/mxrw/de/`): S·S_C 구성·경찰 몫(분모 = 총 건수, S 40/100 · S_C 40/50)·갈래 표시 다시 셈 일치, 재작성 입력 혼합에서 meta.mix 뺀 레코드 = 재작성 입력 · 대상 꼴 applied 아님 0 · 재작성 실패 7 건이 원 응답으로 되채워지지 않음 · `mix.rewrite`(98·28·70·dropped 7)·`applied_share` 0.22 · `mix.sft_forms` 일치, 되새김 0 blend 의 되새김 줄 0·빈 채널 표. 음성 대조(경찰 하나 비경찰로·원 기록 주입)를 잡음. 관찰: fixture 에 객관식 꼴이 없어 `mix.sft_forms.mcq` 0 이 아닌 경우는 못 봄(test-engineer — 객관식 섞인 재료로), S_C 안전 2/50(목표 1.5 건)은 정수 눈금 「반 건」 허용으로 ok(부동소수 우연 아님 — `shares_of` 의 slack = max(허용 × 분모, 0.5)).
- **음성 대조**(출력은 `test_mix_rw` 의 print): 원 산출 + 재작성 함께 → `inputs.rewrite_not_doubled` · 재작성 안 된 대상 꼴(span 35) → `response_form_unmet` · 재작성 산출 안 applied false → 같음 · 재작성 모델 둘 → `inputs.rewriter_single` · 표본 재작성 → `input_is_sample` · form 다름 → `producer_config_mismatch` · 부모 보존 목록 다름 → `inputs.registry_same` · 몫 합 > 1·안전 > 일반 → `params.shares_sum` · S_C 일반 몫 pending → `param_value_missing` · S_C 에 S 값 → `config_value_mismatch` · 재작성 실패분으로 몫 미달 → `share_unmet` + 「재작성에서 빠진 기록 17」 · 되새김 0 에 되새김 입력 → `replay_not_allowed` · measure 변조(구성·꼴·갈래 표시·applied_share·replay_plan) → 사후 재셈.

### 32.4 계약 물음·남은 일(고르지 않음)

1. **contract-designer**: cpt `derived` 의 지시학습 타입 거부(`inputs.instruction_types_excluded`)는 정확 일치 목록(`sft_jsonl`·`synthetic_sft_jsonl`·`mixed_training_jsonl`)이라 하위 타입(`sft_rewritten_jsonl`·`case_sft_jsonl`)은 그 검사가 아니라 뒤의 타입 대조(`input_missing`)로 막힘 — 결과는 거부로 같으나 오류 이름이 다름. cpt 는 동결이라 고치지 않음(목록을 is_a 로 넓힐지 — 판단).
2. **contract-designer**: 되새김 0 판정이 정제 문서를 읽은 뒤에야 남(32.2 ④) — 입력 단위 원천 표시(정제 manifest 의 원천 칸)를 두면 읽기 전에 거부 가능.
3. **contract-designer**: types.toml `sft_rewritten_jsonl` 주석 한 줄(§31.9 — 「mix 의 정확 일치 대조는 MX-rw 가 고침」)은 이 회차가 고치지 않음(선언 수정 금지 — 지금 mix 는 is_a 로 받음). `mixed_training_jsonl` 은 아직 자리표시(§19.8 옮기기는 test-engineer 와).
4. **test-engineer**: §31.11 시험 표(이 회차 `test_mix_rw` 17 은 구현자 최소 시험) · `RW_FORMS_V1` ↔ respgen `consts.FORMS` 사본 대조 · `IS_A` ↔ types.toml(기존 시험이 풀림) · 32.2 ⑧ 재료 고침 확인 · 레시피 배선 시험(대상 꼴 원천을 trainset 산출로 배선하면 `response_form_unmet`).
5. **사람(Q2-230)**: `sft.mix.instruct_start_general_ratio` 는 추천값 0.10 으로 실키를 넣음 — 사람이 다른 값을 고르면 그 값으로 고침(지금 그 값을 받는 레시피 단계 없음).
6. **조율자(배선)**: `sft_main`·`sft_instruct_start` 단계, S_C 의 세 값 배선(`sft.mix.instruct_start_police_share_min`·`sft.mix.instruct_start_general_ratio`·`sft.instruct_start.max_records`) + `response_form ← sft.response_form.form`.

### 32.5 v1 에서 가져온 것·버린 것(D2-0054 — v1 `dsm/pipeline/stages/s06_assemble/run.py` `_unit_sft_assemble` ㉠ 직접 읽음)

- §31.15 그대로 — v1 은 골격 원천과 응답 원천을 함께 읽고 유형 목록(`response_written_by.types`)으로 골격 쪽을 건너뜀(D-0592), 같은 응답 반복 상한(`dup_cap_by_type`, D-0607). v2 는 건너뛰기 대신 시작 거부(`inputs.rewrite_not_doubled`·`response_form_unmet`)로 구조에서 막고, 반복 상한은 들이지 않음. 대상 꼴 목록은 계약 상수 사본(`RW_FORMS_V1`)으로 두고 시험이 대조(v1 의 「유형 목록은 계약이 정본」을 가져옴).

## 33. 판 9 보강 — 회차 MX-ps: 경찰 출제 법령 몫 · 지시학습 입력 겹침 시작 전 거부(사람 결정 D2-0628 ①, 조율자 기록 D2-0627·D2-0631, 2026-11-22 — 구현 절, tool-builder)

> 근거: **D2-0628 ①**(경찰 몫에 넣는 법령 조문 과제 = 소관 경찰청 ∪ 2022~2025 기출 3 문항 이상 언급 법령 — 구현은 mix 쪽 목록: 법령ID → 가상 몫 이름 `law_statute_qa_police`, trainset 불변·낡음 0, 목록 파일 sha 고정) · D2-0627(셈 · 반영 방법 추천) · **D2-0631**(mix 가 두 산출 동시 입력을 시작 전에 막지 않음 — 사후 `record.id_unique` 에서야 실패 → mix 회차 안건) · 계획 `docs/design/qwen3-4b-current-server.md` 회차 MX-ps.
> 판: `contract_version` 9 그대로(같은 판 안 보강 — 판 8 의 M5 처럼). 새 파라미터 둘은 기본 null 이고 null 이면 실행 본문에 칸을 적지 않아 판 9 본문과 바이트 같음. config 실키는 다음 배선 회차(이 회차는 파라미터·tool.toml·시험만 — recipes/ 불변).
> 코드: `tools/mix/src/pmodel_mix/sftmix.py`(`POLICE_STATUTE_TAG`·`statute_list`·`statute_hit`·`police_of`·`statute_measure`·`_statute_findings`·`_lineage_overlap_findings`·`read_records` 의 겹침·예약 이름 셈·사후 재셈) · `params.py`(`police_statute_ids_path`·`police_statute_ids_sha256`) · `artifacts.ancestors` · `checks.SFT_ONLY_MEASURES` · `configreads.py`·tool.toml `[config_reads]`·`[precheck]`·`[measures]`·`[parameters]`(생성).
> 시험: 새 `tools/mix/tests/test_mix_ps.py`(11).

### 33.1 구현한 것

| # | 내용 | 구현 |
|---|---|---|
| ① | 목록 받기 | 파라미터 `police_statute_ids_path`(저장소 뿌리 = 실행 위치 기준 상대 경로 — casegen·trainset 판정 파일과 같은 규칙)·`police_statute_ids_sha256`(`sha256:` 머리 있어도 없어도). 파일 = TSV(`#` 줄 주석, 머리 첫 칸 `법령ID`, 행 첫 칸 6 자리 숫자). 정본 `recipes/police/clean_tables/police_statute_ids.tsv`(164 법령, sha256 `09b5e230…00c4` ㉠). |
| ② | 가상 몫 판정 | `meta.source = law` · `meta.task.family = norm`〔2026-11-22 §33.6: `∈ {norm, calc}`〕 · `meta.source_doc_id` 가 `law:` 로 시작하고 그 뒤 6 자리가 목록 안 → 가상 몫 이름이 붙은 것으로 봄. **경찰 = 기록 몫 이름 ∩ (기존 ∪ 덧붙임 목록) 이거나 (가상 이름이 그 목록에 있고 가상 몫 기록)**. 판정자는 원천 칸만(제목·내용 휴리스틱 없음). 입력 기록은 바꾸지 않음(`meta.task.share_tags` 에 쓰지 않음 — 산출은 `meta.mix.police` 만 참). 계획·몫 규칙 `police`·`mix.sft_composition`·`mix.sft_buckets` 는 `Rec.police` 를 그대로 씀. |
| ③ | `params.police_statute_list`(param_invalid) | 경로·sha 한쪽만 · 절대 경로·`..` · 파일 없음 · sha 다름 · UTF-8 아님 · 머리 · 6 자리 아닌 값·겹침·빈 목록. |
| ④ | `params.share_tags_known` | 목록을 받았는데 가상 이름이 경찰 몫 이름 목록(기존 ∪ 덧붙임)에 없음 → param_invalid · 가상 이름이 목록에 있는데 목록 파일이 없음 → param_invalid · 입력 기록이 가상 이름을 `share_tags` 에 이미 들고 있음 → input_invalid(혼합만 붙이는 이름). |
| ⑤ | measure `mix.police_statute` | `{applied, tag, list{path, sha256, ids}, input_records, output_records, by_input}`〔§33.6: `by_family` 더함〕 — 목록을 받지 않았으면 applied false·셈 칸 null·by_input {}. `input_records` = 입력에서 가상 몫으로만 경찰이 된 기록(표본이면 고른 기록, 거름 전), `output_records` = 산출의 그 기록(반복 포함). 사후 검사가 목록을 다시 읽어(sha 대조) 같은 규칙으로 경찰을 다시 판정해 `mix.shares_recount` 로 대조(applied·tag·list·output_records). |
| ⑥ | `inputs.ids_disjoint`(input_invalid) — D2-0631 | 지시학습 입력(human ∪ generated) ㉮ 하나가 다른 하나의 **조상**(manifest parents 를 거슬러 감)이면 거부 — 재작성 산출과 그 부모 records 짝은 `inputs.rewrite_not_doubled` 가 이미 막으므로 거듭 적지 않음 ㉯ 두 입력에 **같은 기록 id** 가 있으면 입력 짝마다 수·예와 함께 거부(산출 id = 입력 id 라 지금까지는 둘 다 뽑힐 때만 사후 `record.id_unique` 에서 실패). 「지난 sftgen-bulk + 새 sftgen-extra」(같은 조각의 지난 채택을 다시 낸 산출 — 형제라 조상 관계는 아님)는 ㉯ 로 잡힘. |

### 33.2 설계 범위 안의 결정(장부 「설계 범위 안의 결정」 후보 — 조율자가 올림)

1. **가상 이름은 덧붙임 목록 `sft.mix.police_share_extra_targets` 에 넣는 것을 추천**(시작 전 검사는 기존 ∪ 덧붙임 어느 쪽이든 받음): 기존 목록 `sft.mix.police_share_targets` 는 trainset·sftgen 단계가 `share_tags_known` 으로 받는 값이라 이름을 더하면 그 단계들이 낡고, mix 의 `inputs.producer_config_same`(생산자 기록 대조)도 옛 산출과 어긋남. 덧붙임 목록은 mix·casegen 만 읽고 지금 실키가 없음(casegen 은 D2-0634 로 학습 밖).
2. **목록을 받지 않은 실행의 본문에서 두 칸을 뺌**(null 이면 `params` 에 적지 않음) → 판 9 의 sft 본문·실행 열쇠와 바이트 같음(sft 골든 그대로 통과).
3. **목록 파일 기준 = 실행 위치**(pmodel 이 도는 저장소 뿌리). 사후 검사도 같은 곳에서 다시 읽음 — 다른 위치에서 사후 검사를 돌리면 「목록을 읽지 못함」으로 실패(시험은 `chdir`).
4. **「같은 id」 판정은 거름 전 전체 입력 기록**(표본 실행이면 고른 기록) — 혼합이 둘 다 뽑지 않을 수도 있는 겹침도 거부함. 같은 문항을 두 산출로 받는 것 자체가 입력 결함이라(§24.2 ⑧ 의 rl 규칙과 같은 뜻) 몫 계산 결과에 따라 통과 여부가 갈리지 않게.
5. 가상 몫 `input_records` 는 몫 이름 목록으로 이미 경찰이던 기록을 세지 않음(가상 몫이 더한 몫만 — law 원천 trainset 기록은 몫 이름이 비어 있어 실데이터에서는 같은 수).

### 33.3 실데이터 건조 셈 · 호환 · 시험(㉠ 2026-11-22)

- **가상 몫이 붙는 기록**(승인 `law-sft` 181,419 전수 — `statute_list`·`statute_hit` 를 그대로 불러 셈, 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/r1b/lawcount.py`): **12,719**(139 법령 — `article_number` 9,880 · `article_cloze` 2,839). D2-0627·D2-0628 의 「약 1.4만(14,119)」과의 차 **1,400 = `deadline_calc`**(기간 계산 과제 — `task.family = calc`, 셈 원본 `work/police-statutes/police_statutes.tsv` 의 `조문과제수(합)` 열이 이 과제를 포함 ㉠ 같은 164 행 합 14,119 = 12,719 + 1,400). 이 회차는 브리프의 「과제 갈래 norm」 그대로 — 아래 33.4 ①.
- **동결 명령 바이트 불변**: cpt·count 의 코드 길은 바뀌지 않음(바뀐 공용 코드 = `artifacts.ancestors` 더함 · `checks.SFT_ONLY_MEASURES` 한 줄 — cpt·count measure 집합 밖). 판 5·7·8·9 골든 시험 그대로 통과. `[compat]`(cpt·count, compatible_from 5) 그대로.
- **시험**: tools/mix 전부 **258 통과 · 7 건너뜀 · 실패 0**(기준 HEAD 6c83b9f git archive 사본 247 통과 · 7 건너뜀 — 새 `test_mix_ps.py` 11 더함) · `toolspec --check`·ruff 통과. **음성 대조**(스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/r1b/negctl.py` — 같은 재료에 기준 사본 코드와 이 회차 코드): 같은 id 12 건이 든 두 입력 → 기준 코드는 시작 전 검사 통과(끝 코드 0) 뒤 실행에서 사후 `record.id_unique`·`record.order_by_id` 로 실패(끝 코드 1), 이 회차는 시작 전 `inputs.ids_disjoint`(끝 코드 2 — 「입력 `trainset-law-sft`(human[1]) 와 `trainset-law-sft-again`(human[2]) 에 같은 기록 id 가 12 건」). 사후 재셈 음성 대조: measure `mix.police_statute.output_records` 를 1 올리면 `mix.shares_recount`.
- **status 전후**: `pmodel status --json` 을 기준(git archive 사본)·이 트리에서 같은 그림자 출력 루트(`_registry`·`_index` 복사 + 나머지 링크, 빈 env, config.local.yaml 사본 — 끝나고 지움)로 돌려 대조 — **130 단계 모두 같음**(끝남 61·낡음 35·꺼짐 10·막힘 10·실행 가능 9·결정 4·실행 중 1 — 낡음 35 는 기준에도 같음), 문제 0 → 0.
- **data-engineer 독립 검증**(㉡ 2026-11-22, 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/r1b/de/b*.py`): 가상 몫 12,719·139 법령 재현 · sha 일치 · 차 1,400 = 모두 `deadline_calc`(source law · family calc · form date · share_tags 빈 것) · 법령ID ↔ 문항 안 법령명 12,719 전수 일치(목록 이름의 「ᆞ」(U+119E)와 문항의 「ㆍ」(U+318D) 차이 198 건은 글자 정규화 뒤 0) · 문서 id 길이 23 고정·법령 하나에 앞 6 자리 하나(겹침 위험 없음) · law-sft 의 `share_tags` 가 빈 것이 아닌 기록 0(기존 경찰 표지와 겹침 없음) · 목록 164 가운데 25 법령은 norm 기록 0(시행규칙·규정류).

### 33.4 계약 물음·남은 일(고르지 않음)

1. 〔**해소 2026-11-22 — 조율자 선택 D2-0639 ① = (b), 구현 §33.6**〕 **contract-designer → 사람**: 가상 몫 대상 갈래 — (a) 지금대로 `norm`(조문 번호·빈칸, 12,719) (b) `calc` 의 기간 계산 1,400 도 넣음(D2-0628 의 「약 1.4만」 셈과 같아짐 — 판정자 `task.family ∈ {norm, calc}`) (c) 다른 기준. 사람 결정 문구는 「법령 조문 과제」이고 셈은 (b) 였음.
2. **조율자(배선 MX-w)**: config `sft.mix.police_statute_ids_path: recipes/police/clean_tables/police_statute_ids.tsv` · `sft.mix.police_statute_ids_sha256: sha256:09b5e230fbdd9c14eaa17c2ef8d88772e3e60b0159dfb1a5b021edbef1b500c4` · `sft.mix.police_share_extra_targets: [law_statute_qa_police]` 세 실키(처분은 이미 [config_reads] 에 — 키가 생기면 바로 읽힘) + sft·sft-instruct-start 단계 `params_from_config` 에 `police_statute_ids_path`·`police_statute_ids_sha256`·`police_share_extra`. 목록 파일이 바뀌면 sha 를 사람이 고침(sftgen.yaml `law_ext.src_filters` 주석과 같은 짝).
3. **조율자(배선)**: D2-0631 의 섞기 교체 규칙(네 원천은 bulk 대신 extra, law_ext 는 더하기)을 지키지 않으면 이제 시작 전에 `inputs.ids_disjoint` 로 멈춤 — 배선이 bulk·extra 를 함께 넣지 않게.
4. **test-engineer**: 계약 시험(가상 몫 판정 = 원천 칸만 · 사후 재셈 음성 대조 · 실데이터 꼴 골든 — 19 자리 법령 문서 id) · `inputs.ids_disjoint` 의 표본 실행 갈래 · `police_statute_ids_*` 를 types/config 폐포 시험(cf1)에 — 키가 생길 때.

### 33.6 보강 — 기간 계산(calc)도 가상 몫에(조율자 선택 D2-0639 ① = §33.4 ① (b), 2026-11-22 — 구현 절, tool-builder)

> 근거: D2-0639 ①(형사소송법 기한 700 등 경찰 기출 핵심이고 D2-0628 「약 1.4만」의 셈과 같음). 판: `contract_version` 9 그대로(같은 판 안 보강 — 목록을 받지 않은 실행은 바이트 같음). 코드: `sftmix.py`(`STATUTE_FAMILIES`·`statute_hit`·`Rec.statute_family`·`statute_families`·`statute_measure`·사후 재셈) · `params.py` 문안 · tool.toml `[parameters]`(생성)·`[measures]` 주석(정본) → `meaning.py`(사본). 시험: `test_mix_ps.py` 12(1 더함 · 2 고침).

| # | 내용 |
|---|---|
| ① | **판정자**: `meta.source = law` · `meta.task.family ∈ {norm, calc}` · `meta.source_doc_id` 의 「law:」 뒤 6 자리가 목록 안. 기간 계산 기록의 법령ID = **`meta.source_doc_id` 의 법령 하나**(질문의 「참고 조문」에 행정기본법·민법 등 다른 법령이 함께 나와도 그 법령으로 세지 않음 — 원천 칸만). 그 밖 갈래(`reading`·`regulation` 등)는 목록 안이어도 아님. |
| ② | **measure `mix.police_statute.by_family`** = `{input: {norm, calc}, output: {norm, calc}}` — 갈래 칸은 0 까지 늘 적음(없는 갈래와 0 건을 가르지 않게 칸 고정). `input` 은 `input_records` 를, `output` 은 `output_records` 를 갈래로 나눈 것(합이 같음). 목록을 받지 않았으면 **`by_family` null**(by_input 은 지금대로 {}). |
| ③ | **사후 재셈**: `mix.shares_recount` 가 `applied·tag·list·output_records` 에 더해 `by_family.output` 도 산출을 다시 판정해 대조(입력 쪽은 지금처럼 다시 세지 않음). |

**실데이터 건조 셈**(㉠ 2026-11-22 — 승인 `trainset/law-sft@approved` `8ddd0104b1fc` 181,419 전수를 이 회차 `statute_hit`·`police_of` 로 읽기만, 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/psc/realcount.py`): 가상 몫 **14,119**(조문 과제 12,719 — `article_number` 9,880 · `article_cloze` 2,839 · 기간 계산 **1,400** — `deadline_calc`) — D2-0627·D2-0628 셈과 같음. 법령 139(기간 계산 6 법령은 모두 조문 과제 139 안: 형사소송법 700 · 행정소송법 200 · 행정심판법 200 · 도로교통법 100 · 경범죄처벌법 100 · 질서위반행위규제법 100). 모두 「가상 몫으로만 경찰」(law-sft 의 몫 이름은 비어 있음). **목록 밖 기간 계산 100**(즉결심판에 관한 절차법 `001669` 하나 — 경찰서장에게 정식재판청구서를 내는 기한 문항이나 목록 164 에 없는 법령; 목록 짓는 기준의 일이라 이 회차는 그대로). 표본 7 개(법령마다 하나)를 눈으로 봄 — 질문·답의 법령과 `source_doc_id` 법령이 맞음.

**호환**: cpt·count 코드 길 불변(바뀐 곳은 sft 명령의 판정·measure 뿐) — 판 5·7·8·9 골든 그대로 통과, `[compat]`(cpt·count, compatible_from 5) 그대로. 목록을 받지 않은 sft 실행의 measure 는 `by_family: null` 한 칸이 늘고 본문·산출 바이트는 같음(실키 배선 전이라 지금 이 칸이 든 승인 산출 없음).

**남은 일**: test-engineer — 계약 시험에 기간 계산 갈래(목록 안·밖·다른 갈래)·`by_family` 사후 재셈 음성 대조를 넣음. 배선(MX-w)은 §33.4 ② 그대로.

### 33.5 v1 에서 가져온 것·버린 것(D2-0054 — v1 `dsm/pipeline/stages/s06_assemble/run.py` `_unit_sft_assemble` ㉠ 직접 읽음, 2026-11-22)

- 가져온 것: **D-0592 사고**(골격 원천과 응답 원천을 함께 읽어 같은 질문이 두 번 들어가고 한쪽은 정답키가 응답 자리에 있던 쌍) → 같은 문항을 두 입력으로 받는 일을 시작 전 검사로(`inputs.ids_disjoint`). v1 에는 법령 단위 경찰 몫이 없음(가져올 것 없음).
- 버린 것: v1 의 처리 = 원천 이름·유형 목록(`response_written_by.types`)으로 한쪽을 **조용히 건너뜀** — v2 는 건너뛰지 않고 시작을 거부하고 어느 두 입력이 몇 건 겹치는지 알림(어느 쪽을 쓸지는 배선이 정함).

## 34. 받는 쪽 맞춤 — 일반 대화·안전 변환 산출 · 덧붙는 차단 목록 교체 · 일반 몫 안 017 상한(사람 결정 D2-0647 ⑥⑦, 계약 문안 2026-11-23 · G3 구현 끝 D2-0835(§34.2 끝 — 계약 판 11 그대로) · 생산자 레시피 단계 2026-11-30 배선(원천 여섯 — Nemotron 은 관문 뒤) · 혼합 `human` 입력은 다음 실험부터(D2-0826 ④ — 레시피 주석 줄))

> 생산자 계약: `docs/tools/trainset.md` §21(구현 판 6 — 문안의 「판 3」 · `general` — 새 타입 `general_sft_jsonl`) · `docs/tools/eval.md` §34(`trainblock` → `blocklist-ext-v01`). 이 절은 받는 쪽만. 수치 ㉠ = 이 회차가 mix 코드·승인 산출을 읽어 셈(2026-11-23).

### 34.1 무엇이 바뀌나

| | 바뀌는 것 | mix 코드 |
|---|---|---|
| ① 일반·안전 지시학습 자료 | trainset `general` 산출 일곱(`<원천>-general-sft`)을 `human` 역할로 받음 — 일반 지시 원천 다섯(oasst2·dolly·aya·Magpie·045)과 안전 원천 둘(SQuARe·Nemotron) | **고침(G3)** — 34.2 |
| ② 안전 몫의 거절·수행 표지 | §20.3 계약 물음 C4 의 (a) — 생산자가 `meta.task.safety ∈ {refuse, comply}` 를 이 이름으로 냄(판정자 = 원천 라벨: SQuARe 는 질문의 민감 라벨, Nemotron 은 요청 라벨 — trainset §21.4 ④⑤). 지금 구현(`sftmix.py` `classify` — 안전 원천이면 `task.safety` 를 읽음)과 같은 칸이라 **코드 그대로** | 없음 |
| ③ 덧붙는 차단 목록 | 혼합 넷의 `blocklist_add` = `blocklist-ext-v01@approved`(생성 갈래 봉인은 생성 평가를 쓰기로 할 때만 — eval §34.4) | 없음 — 검사는 「하나 이상 · 파생 층만」뿐(㉠ `sftmix.py` 덧붙는 목록 읽기) |
| ④ 일반 몫 안 017 상한 | config `sft.mix.general_source_caps` 에 `aihub_news_mrc` 잎 하나(값 = Q2-238) | 없음 — 원천별 상한은 키를 일반으로 읽음(`general_source_caps.items()`) |

### 34.2 G3 — `general_sft_jsonl` 받기(tool-builder mix)

1. **is_a 사본 한 줄**: `typechecks.py` `IS_A` 에 `"general_sft_jsonl": "sft_jsonl"`(types.toml 과 같은지 보는 단위 시험 `test_mix_v8` 이 이미 있음 — 판 8 회차 MX 의 casegen 하위 타입과 같은 꼴). spine 의 입력 타입 대조(FL-04)는 하위 타입을 이미 받음.
2. **`record.lineage` 의 하위 타입 규칙**: 지금 검사(`training_problems`)는 text 계열 부모가 있으면 **모든 기록의** `source_doc_id` 가 그 부모 문서에 있어야 한다. `general_sft_jsonl` 은 지문이 있는 기록만 정제 문서를 부모로 갖고(dolly — 지문 4,467 / 15,011 ㉠), 지문 없는 기록의 `source_doc_id` 는 원천 QA 기록 id 다(trainset §21.8). 그래서 이 타입의 입력은 **`meta.context.doc_id` 가 null 이 아닌 기록만** 그 문서를 text 계열 부모에서 찾고, null 이면 이 검사 밖(생산자 사후 검사 `general.lineage` 가 `qa_ref.qa_id` ∈ 부모 QA 기록을 이미 봄). 다른 타입의 규칙은 그대로.
3. 그 밖은 그대로 맞음 ㉠: 필수 meta 칸(`TRAIN_META_KEYS` — `qa` 는 칸이 있으면 되고 null 허용) · 역할 검사(system 은 맨 앞 하나 허용 — 045 참조문) · 원천 목록 판정(`classify` — `meta.source` ∈ 일반·안전·도메인 목록 하나) · 차단 재료 `bm-1`(다턴 기록은 `meta.qa` 가 null 이라 사용자 발화마다) · 노출 열쇠(`exposure_key`) · 재작성 겹침 검사(§31.5 — 꼴이 `open`·`summary` 뿐이라 걸리지 않음) · 생산자 기록값 대조 C16(045 산출의 resolved_config `knowledge_dialog_reference_loss`).
4. **시험(test-engineer)**: MX-G1 `general_sft_jsonl` 합성 산출을 `human` 으로 받음(음성 대조: 사본 줄을 지우면 `input_missing` — tool.toml `[errors]` 정의(타입이 다름 = input_missing, 판 8 회차 MX 선례)에 맞춤, 2026-11-30 감사 SM2 정정(원문 `input_invalid`)) · MX-G2 지문 없는 기록이 든 산출에 정제 문서 부모가 있어도 `record.lineage` 통과, 지문 기록의 문서를 지우면 실패 · MX-G3 안전 원천 기록 `task.safety` 로 거절·수행 몫이 0.5 에 맞음 · MX-G4 기존 입력만으로는 산출 바이트 불변.
5. **판·호환**: 받는 타입 하나를 넓히고 계보 규칙을 그 타입에만 두므로 기존 입력의 산출은 바이트 같다. `contract_version` 은 구현 회차가 정함(판 8 회차 MX 처럼 같은 판 안 보강이면 올리지 않음 — 장부에 적음). `[compat] commands = ["cpt", "count"]` 그대로 — sft·blend·rl 산출은 아직 없음 ㉠ `output/mix/`.
6. **어림**: 0.3 실작업일(코드 두 곳 + 시험 넷).

**구현 기록(G3, 2026-11-30 — tool-builder TS-general 회차, 병합 D2-0835 · 감사 SM7 로 추가):** `typechecks.IS_A` 에 `"general_sft_jsonl": "sft_jsonl"` 한 줄(types.toml 과 같은지 `test_mix_v8` 이 봄) · `CONTEXT_LINEAGE_TYPES_V1 = ("general_sft_jsonl",)` — 이 타입만 「지문이 있는 기록(`meta.context` 있음)만 `record.lineage` 대상」 규칙(시작 전 `read_records`·사후 `postcheck` 둘 다) · `contract_version` 11 그대로(같은 판 안 보강 — 기존 입력의 산출 바이트 불변, MX-G4) · 시험 `test_mix_g3.py` 6(MX-G1~G3·음성 대조 둘: is_a 줄 지움 → `input_missing`, 계보 규칙 끔 → `record.lineage` 거부) + 시험자 `test_general_input_contract.py`.

### 34.3 일반 몫 안 017 뉴스 독해 — 상한이 없으면 무엇이 되나(Q2-238 의 재료)

㉠ 채우기 규칙(`sftmix.py`): 일반 몫은 **045 를 먼저** 가진 만큼 채우고, 나머지 원천은 **해시 순서로 섞어** 상한(지금 Magpie 0.5 하나)까지 채운다 — 원천 크기에 비례해 뽑힌다. 017 지시학습 산출은 ㉠ 359,215 기록(`aihub-news-mrc-sft` measure — 응답 재작성 통과분은 그보다 적음, respgen 미실행)이라 나머지 원천(Magpie 11.2만 · 영어 2.5만)보다 훨씬 크다. 어림(가정: 총 17.4만 ㉡ · 017 재작성 통과 30만 가정): 일반 몫 4.70만 = 045 1.64만 + 나머지 3.05만 가운데 **017 약 2.1만(일반 몫의 약 45%)** · Magpie 약 0.8만 · 영어 약 0.2만. 017 은 짧은 근거 + 답 줄 꼴(재작성 대상 — D2-0588 ②)이라 Q2-235 가 걱정한 「대화 능력 약화」가 그대로 남는다. 상한 0.10 이면 017 약 0.47만 · Magpie 약 2.35만(자기 상한) · 영어 약 0.2만 — 045·Magpie 의 한국어 대화·지시가 일반 몫의 약 85%. **값은 사람 결정 → `docs/decisions/open.md` Q2-238**(키는 이미 있는 `sft.mix.general_source_caps` 의 잎 — 새 키 아님, 배선 회차가 cf1 선언과 함께 적음).

### 34.4 영향받는 도구 · 순서

- mix(G3 — 코드 두 곳) · trainset(G1 — 생산) · eval(TB1 — 생산) — 조율자가 구현자에게 통지.
- 순서: G1 → G3 → G-rev(Nemotron 판정) → G-w 배선(혼합 둘의 `human` += 일곱 · Q2-238 값) · TB1 → TB-w(혼합 넷의 `blocklist_add` 교체) → 혼합 표본(`pmodel run sft_main --limit 1000`). Q2-234(도메인 목록 — D2-0647 ⑤ 로 닫힘)의 config 값은 배선 회차가 함께 적음.

## 35. 판 9 보강 — 평가 벤치 13 어절 겹침 · 일반 몫 안 017 상한 검사(사람 결정 D2-0654 ④⑥, 2026-11-23 — 구현 절, tool-builder)

> 근거: **D2-0654 ④**(벤치 유출 대조에 13 토큰 겹침 — 학습 기록에 벤치 문항과 13 토큰 이상 이어진 같은 구간이 있으면 뺌, v1 과 같은 방식) · **⑥**(Q2-238 — 일반 몫 안 017 뉴스 독해 상한 0.10) · D2-0650(정확 일치 한계 실측 — 보기 붙인 꼴 91% 적중 0, 지문 + 발문 꼴 못 막음) · **D2-0546**(막는 것은 문제 자체 — 원천 지식은 오염 아님) · eval.md §34·§35(trainblock — 정확 일치 열쇠).
> 판: `contract_version` 9 그대로(같은 판 안 보강 — §33 처럼). 새 입력 둘·measure 하나·사후 검사 하나·시작 전 검사 넷은 sft·sft-instruct-start 에만. 벤치 재료를 받지 않은 실행은 본문·parents·산출 바이트가 판 9 와 같음(아래 35.4). config 실키·레시피 배선은 다음 배선 회차(recipes/ 불변).
> 코드: 새 `tools/mix/src/pmodel_mix/overlap.py`(규칙 `ov-1` — 순수) · 새 `benchov.py`(혼합 이음 — 입력 읽기·시작 전 검사·거름·measure·사후 재셈) · `sftmix.py`(`TYPES`·`REASONS` 의 `bench_overlap`·`Ctx.ov*`·`load_inputs`·`read_records` 적중 기록·`source_corpora`·`parents_of`·본문 빈 목록 빼기·`ov_problems`·`_list_findings` 의 상한 검사) · `params.py`(`bench_qa`·`bench_text`) · `checks.SFT_ONLY_MEASURES` · tool.toml(`[[consumes]]` 둘·mixed parents 둘·postcheck·precheck 넷·measure·`[parameters]` 재생성) · `meaning.py`(사본). 시험: 새 `tools/mix/tests/test_mix_ov.py`(20).

### 35.1 구현한 것

| # | 내용 | 구현 |
|---|---|---|
| ① | **어절 단위 sh-1** | NFC → casefold → 유니코드 문장부호(범주 P*)를 공백으로 → 유니코드 공백으로 가름 → **렌더 표지 낱말을 뺌**(보기 표지 한 낱말 a~j · ①~⑳ · 1~2 자리 수 · 가~차 · ㄱ~ㅎ, 머리 낱말 보기·선택지·질문·지문·문제·정답·답·options·choices·question·answer). 표지를 뺀 정규화 어절(`raw_tokens`)을 이으면 norm-1(정확 일치 열쇠의 정규화 — `norm.py`)과 같은 글(시험 3,005 글). 양쪽(벤치·학습)에 같은 함수라 「A. …」「① …」「보기: …」로 렌더한 글과 표지 없는 원문이 같은 어절 줄 |
| ② | **벤치 줄** | 기록마다 지문(qa `doc_ref` → 같은 반입의 text 문서) + 질문(`prompt.question` → 비면 `instruction`, 대화 꼴은 모든 발화 — trainblock 과 같은 읽기) + 보기(원래 순서) + 정답 글(보기 글과 다를 때만). 같은 줄은 한 번. 13 어절 미만 줄은 슁글 없음(`short` — 정확 일치 bm-1 몫). 색인 = 이어진 13 어절의 어절 id 튜플(정확 비교 — 해시 충돌 없음) |
| ③ | **학습 줄·적중** | 사용자·도우미 발화를 차례로 이은 어절(system 뺌 — bm-1 과 같은 자리, 선호 쌍은 prompt + chosen). 색인 어휘에 없는 어절이 끼면 그 창은 건너뜀(빠른 거름). 적중 = 색인에 있는 창 |
| ④ | **원천 지식 예외**(D2-0546) | 적중 슁글 가운데 **이 혼합의 학습 입력이 가진 원천 말뭉치**(지시학습 입력 — 재작성 입력은 부모 records — 의 text 계열 parent: 정제 문서·조각, content_id 로 한 번씩)에 나오는 것은 적중으로 세지 않음. 말뭉치는 적중이 하나라도 있을 때만 읽고, 그때도 적중 슁글만 찾음 |
| ⑤ | 거름 | 남은 적중이 하나라도 있는 기록을 사유 **`bench_overlap`** 로 뺌 — 앞 거름(원천 제외·v0.1 단위·차단목록 정확 일치) 뒤, 긴 응답 거름 앞. 장부 `mix.sft_ledger.dropped.bench_overlap` |
| ⑥ | 입력 두 역할(선택·여럿·권리 안 나름) | **`bench_qa`**(qa_jsonl — 평가 전용 벤치 반입) · **`bench_text`**(text_jsonl — 그 반입의 지문 문서). sft·sft-instruct-start 만. mixed parents 에 optional · `carries_rights = false`. 빈 목록이면 본문 `params` 에 칸을 적지 않고 parents 에도 없음 |
| ⑦ | 시작 전 검사 넷 | `inputs.bench_overlap_matches_ext`(input_invalid — 덧붙는 차단 목록에 eval trainblock 산출(measure `eval.trainblock`)이 있으면 bench_qa = 그 산출의 parent 역할 bench_qa 집합 · 같은 반입 두 번 · 32 개 넘음) · `inputs.bench_eval_only`(input_invalid — bench_qa·bench_text 의 rights.train ≠ deny: 학습 원천을 넣으면 그 원천과 겹치는 학습 기록이 통째로 빠짐) · `inputs.bench_passages`(input_invalid — bench_text 가 어느 bench_qa 의 parent 역할 text 도 아님 · doc_ref 지문을 bench_text 에서 못 찾음) · `params.general_source_caps_known`(⑨) |
| ⑧ | measure **`mix.bench_overlap`** · 사후 검사 **`mix.bench_overlap_residual`** | measure 칸은 tool.toml [measures] 줄 주석이 정본(벤치별 줄 셈·색인 크기·적중·원천 예외·뺀 수(입력·원천·벤치별)·지문만 적중). bench_qa 가 없으면 `{rule, applied: false, reason}`(0 이 아님). 사후 검사는 벤치 색인을 입력에서 다시 짓고 학습 입력을 다시 흘려 읽어(표본이면 같은 표본)·원천 말뭉치도 다시 읽어 뺄 기록을 다시 정함 → 산출에 남은 적중 기록 0 · measure 칸 = 다시 센 값 · 장부 dropped.bench_overlap = measure dropped · applied 와 입력 유무 일치 |
| ⑨ | **017 상한(D2-0654 ⑥)** | 새 코드 없이 이미 일반으로 읽음(§34.1 ④ — `general_source_caps.items()`, 몫 행 `mix.shares.general_source.<원천>`·`mix.dropped_by_cap`). 더한 것은 시작 전 검사 `params.general_source_caps_known`(param_invalid): 상한 원천이 일반 목록이 아니라 안전·도메인 목록에 있음(상한이 조용히 아무 기록에도 안 걸림) · 값이 0~1 밖. 잎 이름 오타(어느 목록에도 없는 이름)는 막지 않음 — 일반 목록에서 원천을 뺀 뒤 남은 상한 줄도 막히게 되고(시험 재료가 바로 그 꼴), 설정 잎 선언 시험(cf1)이 오타를 잡음 |

### 35.2 설계 범위 안의 결정(장부 「설계 범위 안의 결정」 후보 — 조율자가 올림)

1. **어절 13**(토크나이저 토큰이 아님): v1 이 정규화 뒤 **13 어절**(`dsm/pipeline/dsm_core/blocklist.py` `norm_tokens` — NFC·소문자·문장부호를 공백으로·공백 가름 ㉠ 직접 읽음)이었고 사람 결정이 「v1 과 같은 방식」. GPT-3(Brown 외 2020 부록 C)의 13-gram 도 공백 단어 단위. 토크나이저 토큰 13 개는 한국어에서 4~6 어절로 짧아 흔한 구 오탐이 늘고, 모델마다(Qwen3·Gemma) 차단 결과가 달라짐 — 어절은 모델과 무관.
2. **재료의 집 = mix 가 벤치 반입을 직접 읽음**(eval trainblock 산출에 슁글 층을 더하지 않음): ㉮ blocklist 타입의 `layout.blocklist_shards` 가 「files 의 자리만」이라 슁글 층은 types.toml 변경(contract-designer 몫)이 필요 ㉯ 과다 차단을 막는 장치(④ 원천 지식 예외)가 **학습 쪽 원천 말뭉치**를 알아야 해서 생산자(eval)에서는 못 함 ㉰ eval 은 A0 기준점 run 이 지금 돌고 있어 소스 지문을 바꾸면 호환 증명이 더 필요. 대신 `inputs.bench_overlap_matches_ext` 가 정확 일치 열쇠(trainblock)와 같은 벤치를 덮는지 시작 전에 봄. eval 코드는 바꾸지 않음.
3. **과다 차단을 막는 장치 = 원천 지식 예외, 빈도 문턱 둘은 끔**(실측 35.3): 예외 없이는 법령·판례 학습 기록 5.5 만이 빠지고 그 적중 슁글의 **99.8%** 가 학습 원천 말뭉치에 그대로 있음(법률 시험 보기·지문이 조문·판결문을 옮긴 글 — D2-0546 이 막지 말라고 한 원천 지식). 학습 안 빈도 문턱(5)은 예외 뒤 68 → 63 건뿐이고 **같은 벤치 문항이 학습 기록 여럿에 되풀이된 유출을 오히려 통과시킴** → 끔. 벤치 안 빈도 문턱(5)은 학습 쪽 차이 2 건뿐이고 KoBBQ 처럼 틀 글을 공유하는 벤치의 지문 슁글을 색인에서 지워 실벤치 렌더 시험(지문 + 발문)이 291 → 212/300 으로 떨어짐 → 끔. 둘 다 규칙 상수(`benchov.BENCH_COMMON_MIN`·`TRAIN_COMMON_MIN` = None)로 남겨 measure 에 null 로 적음.
4. **원천 말뭉치 범위 = 이 혼합의 학습 입력 전부의 text 계열 parent 합집합**(그 기록 자기 원천 문서만이 아님): 자기 문서만이면 253 건이 남는데 대부분이 다른 법령·판례(같은 판결의 다른 정제 문서, 관계 법령 parent)를 옮긴 글이라 같은 원천 지식. 합집합이어도 비법률 벤치(KoBBQ·HAE-RAE·MMLU-Pro·HRM8K 등)의 색인 슁글은 학습 원천에 거의 없어(0~0.6%) 그 벤치의 유출 대조는 그대로 살아 있음.
5. 지문은 벤치 줄에 넣음(D2-0650 의 「KoBBQ·KBL 지문 + 발문 꼴」을 막으려면 필요). KBL 지문 가운데 판결문 원문은 ④가 원천 지식으로 덮음(지문만 적중으로 남은 기록 `dropped_passage_only` 로 따로 셈).
6. 학습 기록의 적중은 **거름 전 모든 기록**에서 셈(사후 재셈이 같은 모집단을 다시 셀 수 있게 — 다른 사유로 이미 빠진 기록은 `records_left_hit` 에만 들고 `dropped` 에는 안 듦).
7. 017 상한 잎 이름 제안: **`sft.mix.general_source_caps.aihub_news_mrc: 0.10`**(새 키 아님 — 이미 있는 마디의 잎, D2-0654 ⑥ = Q2-238 (가)). 일반 몫 기준 건수 몫(⌊0.10 × 일반 몫 목표⌋)이고 넘는 기록은 `dropped_by_cap["general_source.aihub_news_mrc"]` 로 셈.

### 35.3 실데이터 건조 셈(㉠ 2026-11-23 — 읽기만, 출력 루트에 쓰지 않음. 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/mx13/`)

입력: 승인 벤치 반입 qa 11(111,359 기록) + 지문 text 2(KBL 288·KoBBQ 78,848 문서) · 승인 지시학습 입력 15 = trainset sft 10 + sftgen bulk 5(**1,734,510 기록**). 색인 2,382,380 슁글(어휘 235,133), 짓기 약 15초.

| 단계 | 빠지는 기록 | 비고 |
|---|---|---|
| 예외 없음(13 어절 같으면 뺌) | **54,750**(3.2%) | 벤치별 KBL 52,150 · KMMLU-Pro 3,838 · KCL 348 · KMMLU-Redux 42 · MMLU-Pro 19 · HAE-RAE 2 / 입력별 115 14,748 · 형사 13,554 · 민사 12,636 · 행정 8,076 · 판례 3,259 · 019 1,465 · 법령 734 … · 뉴스 MRC 10 / 지문만 적중 33,000 |
| 학습 안 빈도 문턱만(5) | 6,301 | 눈으로 본 표본 30 건 모두 조문·판결 요지 인용 |
| **원천 지식 예외(채택 — 제품 코드 길 그대로 `finaldry.py`)** | **68**(0.004%) | 입력별 형사 32 · 115 15 · 행정 11 · 019 6 · 민사 2 · 법령 1 · 경찰 매뉴얼 생성 1 / 벤치별 KBL 62 · KMMLU-Pro 6 / 지문만 적중 8 · 적중 슁글 86,760 중 86,615(99.8%)가 원천 말뭉치(parent 15 · 문서 1,173,631)에 있음 |
| 예외 + 학습 안 문턱 5 | 63 | (끔 — 35.2 ③) |

남는 기록(68): KBL 판례 지문(판결 사실관계 — 019 판결문 문답에 같은 사실관계가 있으나 정제 문서에는 없음)과 조문 머리 꼴(「공인중개사법 제30조 손해배상책임의 보장 ①…」처럼 법령명 + 조 제목 + 본문이 이어진 꼴 — 정제 문서는 법령명을 조마다 붙이지 않음). **data-engineer 독립 재구현 검증(2026-11-23, 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/mx13/de/`)**: 색인·기록·원천 문서·적중·예외·뺄 기록 68·지문만 8·입력·원천·벤치별 전부 일치. 68 건 전수 눈 확인 = **벤치 문제 자체 0 건**, 조문 머리 꼴 44 · 판결 법리·요지 인용 18 · 019 같은 사건 사실관계 6(모두 원천 지식 쪽 거짓 양성 — 한 기록이 벤치 줄을 담은 몫 최대 0.31). 예외로 살아난 기록 무작위 43 건 모두 조문·판결문 문구. 실벤치 다섯 렌더 꼴(숫자 표지·①표지 + 지시·한 턴 두 문항·NFD/겹공백/CRLF·도우미 발화 쪽) 벤치마다 100/100 막힘(정확 일치 0) · 무관 글 0 적중. 알릴 것: KBL 3,371 줄 가운데 슁글 80% 이상이 원천 말뭉치에 든 줄 31(판결문 쌍 지문·조문 매칭 — 예외가 그 문항을 가림) · 보기 순서를 섞으면 짧은 보기 벤치가 약함(KMMLU-Redux 48/100) · 낱말을 끼운 변형은 못 막음(대상 밖).

**벤치별 원천 예외가 덮는 색인 몫**(예외 때문에 그 슁글로는 유출을 못 잡는 몫): KBL 20.0% · KMMLU-Pro 6.6% · KCL 5.8% · KMMLU-Redux 0.6% · KITE 0.3%(3 슁글) · 나머지 여섯 0.00%(HAE-RAE 1 · MMLU-Pro 3 슁글) — 빈도 문턱 끈 색인 기준(data-engineer 재계산과 같음).

**실벤치 렌더 음성 시험**(벤치마다 기록 id 해시 순 앞 300 — 13 어절 이상 줄만, 원천 예외 켬 · 스크립트 `recall.py`): 보기 표지를 붙인 객관식(「질문\nA. …\nB. …」 — 지문이 있으면 앞에) **모든 벤치 100%**(KBL·KMMLU-Redux·KMMLU-Pro·MMLU-Pro·KoBBQ 300/300 — 같은 렌더를 정확 일치는 0) · 지문 + 발문(「지문: …\n질문: …」) KoBBQ 291/300 · KBL 23/23 · 앞뒤 지시를 덧붙인 꼴 HAE-RAE·HRM8K·KCL·KITE·KMMLU 둘·KoIFEval·MMLU-Pro 100%, KBL 290/300, KoBBQ 132/300(지문 없이 질문 + 보기뿐이면 13 어절 미만), KoSimpleQA 55/135(질문이 13 어절 미만이라 답과 떨어지면 못 잡음 — 정확 일치도 못 잡는 남은 틈).

**걸린 시간·메모리**(단일 프로세스, 다른 작업과 함께 돈 기계): 색인 짓기 14초 · 학습 173만 기록 적중 셈 529초 · 원천 말뭉치 15 parent 읽기 약 650초 · 합 1,176초 · 최대 1.55 GB. 표본 실행(limit)도 적중이 하나라도 있으면 원천 말뭉치를 다 읽음(약 11 분).

### 35.4 호환 · 시험 · status(㉠ 2026-11-23)

- **기존 입력 바이트 불변**: 벤치 재료 없이 같은 합성 입력을 기준 코드(HEAD c9c720a git archive 사본)와 이 회차 코드로 sft·sft-instruct-start 를 돌려 **content_id·파일 sha 같음**(스크립트 `sftbytes.py` — 계약 시험 `test_scale_golden::test_sft_bytes_unchanged` 는 기준 HEAD 에서도 실패(재료 설정 보기 낡음 — 아래)라 이 대조로 보임). measure 는 `mix.bench_overlap`(applied false) 한 칸과 장부 dropped 에 `bench_overlap: 0` 이 늘 뿐(measures.json 은 content_id 밖).
- **동결 명령**: cpt·count 코드 길 불변(바뀐 공용 코드 = `checks.SFT_ONLY_MEASURES` 한 줄 — cpt measure 집합 밖). `[compat]`(cpt·count, compatible_from 5) 그대로.
- **시험**: 새 `test_mix_ov.py` 20 통과 — 정규화 사본 대조(norm-1) · 렌더 표지 빼기 · 음성 시험 여섯 꼴(보기 표지 A./①·보기 먼저·지문 + 발문 둘·앞뒤 지시) 막힘 + 같은 기록이 정확 일치 열쇠로는 안 걸림 · 12 어절은 안 막힘 · 짧은 문항은 bm-1 몫 · 문턱 경계 둘 · 원천 지식 예외 · 혼합 끝까지(겹침 기록 2 건만 빠짐·measure·장부·산출에 문항 글 없음·사후 검사 통과 + 음성 대조 둘: 재료 빼고 다시 재면 applied 어긋남·records_hit 고친 measure) · 벤치 없이 돌리면 겹침 기록이 산출에 남음(음성 대조) · 본문·parents 에 칸 없음 · 시작 전 거부 셋 · 017 상한 검사 셋·계획 몫. tools/mix 전체 **242 통과 · 7 건너뜀 · 31 실패 · 6 오류** — 실패·오류 37 은 기준 HEAD 사본(222 통과)과 **같은 이름 목록**(sft 재료 설정 보기 낡음 — 35.5 ④), 새로 깨진 시험 0. `toolspec --check`·ruff 통과.
- **status 전후**: `pmodel status --json` 을 기준(HEAD c9c720a git archive 사본)·이 회차 트리에서 같은 꼴의 그림자 출력 루트(`_registry`·`_index` 복사 + 나머지 링크, 빈 env, config.local.yaml 사본 — 스크립트 `tmp/mx13/status.sh`)로 돌려 대조 — **190 단계 상태·이유 차이 0**(끝남 63 · 낡음 35 · 막힘 52 · 실행 가능 17 · 결정 11 · 꺼짐 10 · 실행 중 2 — 양쪽 같음).

### 35.5 계약 물음·남은 일(고르지 않음)

1. **사람(조율자가 올림 — 기준에 영향)**: 원천 지식 예외(35.2 ③④)는 D2-0546 을 13 어절 겹침에 적용한 설계 범위 안의 결정으로 보았으나, 「v1 과 같은 방식」(D2-0654 ④)의 v1 은 조문 본문만 예외(D-0518)였다. 예외를 (가) 학습 원천 말뭉치 전부(지금 — 법령·판례 학습 기록 대부분 유지, 법률 벤치의 원천 인용은 못 막음) (나) 조문 본문만(v1 그대로 — 판례 인용 학습 기록 수천 건이 빠짐 — 실측 필요) (다) 예외 없음(5.5 만 건 빠짐). **추천 (가)** — 이유: 빠지는 적중의 99.8% 가 조문·판결문 원문이고 그것은 D2-0546 이 「원천 지식은 오염 아님」으로 정한 것.
2. ~~배선 대기~~ → **배선함(TB-w 2026-11-23 — eval.md §35 ⑩; 017 상한 잎 `sft.mix.general_source_caps.aihub_news_mrc: 0.10` 실키, cf1 은 이미 선언된 키 아래 잎이라 접힘)**. 옛 글: **조율자(배선 — contract-designer)**: 혼합 넷 가운데 sft 둘(`sft_main`·`sft_instruct_start`)에 `bench_qa`(eval trainblock 과 같은 11 반입 `@v<N>` 목록) · `bench_text`(지문이 있는 반입 둘 — `bench-kbl-text`·`bench-kobbq-text`) 배선 — **TB-w(blocklist_add 에 blocklist-ext-v01) 와 같은 회차여야 함**(그 뒤로는 bench_qa 없으면 시작 전 거부). config `sft.mix.general_source_caps.aihub_news_mrc: 0.10` 실키 + 설정 잎 선언(cf1). types.toml 영향 없음(qa_jsonl·text_jsonl 그대로 — mix 가 받는 쪽이 하나 늘 뿐).
3. **다음 회차(tool-builder mix)**: rl(과제·선호 쌍 — 같은 `train_text_tokens` 가 prompt + chosen 을 이미 읽음)·blend(문답 입력 qa·rule_qa)에 같은 규칙 — 이 회차는 sft 둘만(D2-0654 ④ 「학습 기록(사용자·도우미 발화)」 = 지시학습 기록).
4. **test-engineer**: 계약 시험(ov-1 사본 정규화 대조 · 렌더 꼴 음성 시험 · 원천 예외 경계 · `bench_overlap_matches_ext` 음성 대조) · **기준 HEAD 에서 이미 실패하는 31 실패·6 오류**(`sft_fixture.config_views` 가 저장소 config 의 `police_share_extra_targets`·`police_statute_ids_*`·`instruct_start_*` 보다 낡음 — 이 회차 시험은 그 키를 재료 기본값으로 맞춰 돎) 정리.
5. **성능**: 실규모 혼합에 적중 셈 약 9 분 + 원천 말뭉치 읽기 약 11 분(35.3 — 최대 1.55 GB)이 더해지고 사후 검사가 한 번 더 함 — 단일 프로세스. 실행 시간이 문제면 다음 회차에 원천 말뭉치 읽기를 작업 프로세스 여럿으로.

### 35.6 v1 에서 가져온 것·버린 것(D2-0054 — v1 `dsm/pipeline/dsm_core/blocklist.py`·`stages/s04_evalset/run.py`(등재)·`stages/s06_assemble/run.py`(대조) ㉠ 직접 읽음)

- 가져온 것: 13 **어절** 슁글(정규화 뒤 공백 가름) · 벤치 글 = 질문 + 보기(v1 `" ".join([question] + choices)`) · **조문 인용 예외**(D-0518 — 조문 본문 슁글은 등재하지 않음)를 학습 원천 말뭉치 전부로 넓힘 · 교훈 「쓰는 쪽과 읽는 쪽의 정규화가 한 글자 갈리면 차단이 조용히 0」 → 벤치·학습 양쪽이 같은 함수, norm-1 과의 대조 시험 · 교훈 D-0602(작업 프로세스가 빈 색인을 읽어 0 건) → 「대조하지 않음」을 applied false 로 적고 0 으로 쓰지 않음.
- 버린 것: v1 의 blake2b-64 해시 색인(충돌 가능 — v2 는 어절 id 튜플로 정확 비교) · 짧은 글 항목(13 어절 미만 전체 문자열 — v2 는 정확 일치 bm-1 이 맡음) · 보기 표지를 그대로 둔 대조(v1 은 학습 쪽 「A.」 표지가 끼면 보기 사이 창이 끊김 — v2 는 양쪽에서 표지 낱말을 뺌) · 보기 순서 바꾼 파생 줄(v1 기출 전용 — 보기 하나 안의 13 어절은 순서와 무관하게 잡힘).

## 36. 판 10 문안 — C 갈래 일반 몫 자기 생성 받기 · 일반 몫 꼴·길이 보고(사람 결정 D2-0662 ①·③ N3, 계약 문안 2026-11-23 · contract-designer — 구현 회차 MX-sg 대기)

> 생산자 계약: `docs/tools/respgen.md` §21(명령 `selfgen` — 새 타입 `general_selfgen_jsonl`, `general_sft_jsonl` 의 하위). 이 절은 받는 쪽만. 근거: D2-0662 ①(S_C 의 일반 몫 응답 = 출발 모델 자기 생성 · B 갈래 일반 몫은 외부 응답 그대로) · ③ N3(일반 몫 꼴·길이 분포 보고) · D2-0661(분석 §4.2 N3 ㉡) · D2-0595(문턱이 측정값을 바꾸지 않게). 수치 ㉠ = 이 회차가 셈.

### 36.1 무엇이 바뀌나

| | 바뀌는 것 | 명령 |
|---|---|---|
| ① 받기 | `human` 역할이 `general_selfgen_jsonl` 을 받음(is_a 사본 한 줄 · 계보 규칙을 `general_sft_jsonl` **과 그 하위**에 · 생산자 기록을 읽는 검사는 한 단계 거슬러) | sft · sft-instruct-start |
| ② S_C 규칙 | 일반 몫(안전 제외) 기록은 **출발 모델의 응답만** — 자기 생성 산출 또는 재작성(`applied`) 산출. 그 밖의 일반 기록이 든 입력은 시작 전 거부 · 응답 모델 하나 검사를 자기 생성까지 넓힘 | sft-instruct-start |
| ③ B 거부 | 자기 생성 산출을 받으면 시작 전 거부(B 갈래 일반 몫 = 외부 응답 그대로 — D2-0662 ①) | sft |
| ④ N3 보고 | 새 measure `mix.general_profile`(일반·안전 몫의 꼴·길이 — 문턱 없음) · `mix.self_gen`(자기 생성 입력 장부) | sft · sft-instruct-start |

### 36.2 ① 받기(MX-sg — G3 와 같은 자리)

1. `typechecks.py` `IS_A` 에 `"general_selfgen_jsonl": "general_sft_jsonl"`(사본 대조 시험이 types.toml 과 맞춤 — §34.2 ① 의 줄과 같은 꼴). spine 의 입력 타입 대조(FL-04)는 하위 타입을 이미 받음.
2. **`record.lineage`** — §34.2 ② 의 하위 타입 규칙(「`meta.context.doc_id` 가 null 이 아닌 기록만 text 계열 부모에서 문서를 찾음」)을 **`general_sft_jsonl` 과 그 is_a 하위 전부**에 적용(정확 타입 비교로 짜면 자기 생성 산출이 옛 규칙으로 떨어져 지문 없는 기록에서 실패함 — 구현자가 정확 일치를 쓰지 않게 이 줄을 둠).
3. **생산자 기록을 읽는 검사는 한 단계 거슬러 감**(§31.5 ⑤ 와 같은 규칙을 자기 생성 입력에도): 자기 생성 산출의 manifest 에는 보존 목록 부모가 없고 resolved_config 에 trainset 의 값(몫 이름 목록 · 045 참조문 처리 `knowledge_dialog_reference_loss` — C16)이 없다(부모는 `records`·`model` — respgen.md §21.4). 그래서 `inputs.registry_same`·`inputs.producer_config_same` 은 자기 생성 입력이면 **부모 `records` 산출(trainset general)의 manifest·resolved_config** 로 본다(없으면 `input_missing`). 기록 단위 검사(`split.*`·`record.lineage`·`bm-1`·노출 열쇠·13 어절 겹침 §35)는 자기 생성 기록 자체로 센다 — 응답 글이 바뀌었으므로 겹침 검사가 새 응답을 대조한다(생산자가 하지 않는 검사).
4. 표본 산출: 기존 `inputs.not_sample` 그대로(`respgen.sample` 이 null 이 아니면 `input_is_sample`).

### 36.3 ② S_C 규칙(sft-instruct-start)

1. **새 파라미터 `self_gen_buckets`**(목록 — 원소 `general`·`safety`, sft-instruct-start 만 받음 · `sft` 가 받으면 `param_invalid`) ← 제안 키 **`sft.mix.instruct_start_self_gen_buckets: [general]`**(값 = D2-0662 ① — 안전 몫을 넣을지는 Q2-239; 빈 목록 = 자기 생성 규칙 끔(되돌리기 자리 — 사람 결정을 바꿀 때). 소유 접두 `sft.mix` 안이라 **구현 커밋에서만 실키**(tool.toml `[config_reads.leaves]` 처분 + cf1 새 키 선언과 한 커밋 — §31.4 끝 줄과 같은 까닭). 지금은 제안(config 를 고치지 않음).
2. **새 시작 전 검사 `inputs.self_gen_cover`**: `human` 입력마다 기록의 몫(`classify` — `meta.source` 가 일반 목록이면 general, 안전 목록이면 safety)을 보고, 몫이 `self_gen_buckets` 안인 기록이 **자기 생성 기록(`meta.selfgen` 있음 · 입력 타입 `general_selfgen_jsonl`) 또는 재작성 기록(`meta.rewrite.applied = true` — 017)** 이 아니면 새 오류 **`self_gen_missing`**(input · 2). 재작성 산출 안의 대상 밖 기록(`applied = false`)도 여기서 걸림(017 은 모두 대상 꼴이라 실제로는 없음 ㉡ respgen.md §5).
   - 몫이 `self_gen_buckets` **밖**인데 자기 생성 산출이 오면 `input_invalid`(「안전 몫 자기 생성은 사람 결정(Q2-239) 전입니다」 — 생산자 시작 전 검사와 같은 문장을 받는 쪽에서도 · 결정 반영이 한 곳(이 파라미터)에서 끝나게).
3. **`inputs.rewriter_single` 의 뜻을 넓힘**(이름 그대로 — 새 이름을 두지 않음): 한 혼합 안 재작성 입력의 재작성 모델(resolved_config `params.model.content_id`)과 자기 생성 입력의 생성 모델(같은 칸)이 **모두 같아야 함**(「한 혼합 = 응답 모델 하나」). 다르면 `input_invalid` — 문구에 「재작성·자기 생성 입력들의 모델이 둘 이상입니다(<목록>)」. S 에는 자기 생성 입력이 없으므로(③) S 의 뜻은 그대로.
4. **S_C 일반 몫의 원천 구성 — Q2-240**: 지금 채우기 순서(§20.1 ⑥)는 일반 몫에서 045 를 먼저 채운다(키 없음 — D2-0522). S_C 의 안전 제외 일반 몫 약 2,100 건(30,000 × 0.07 ㉠) < 045 16,449 건(㉡ trainset.md §21.3)이라 **S_C 일반 몫이 전부 045 첫 턴 자기 생성**이 된다. 045 먼저를 끄면, 자기 생성 산출은 원천마다 같은 수(K = 3,000 — respgen.md §21.5 ①)라 해시 순서로 섞을 때 **원천마다 거의 같은 수**가 뽑힌다(017 은 재작성 산출이 커서 상한 0.10 에 닿음): 상한 없이 ≈ 다섯 원천 각 약 18% · 017 10% — 영어 셋(oasst2·dolly·aya) 합 약 54% ㉠.
   - (가 — 추천) 045 먼저 끔 + **S_C 전용 원천별 상한**(영어 셋 하나에 0.08): ≈ 045 약 33% · Magpie 약 33% · 영어 합 약 24% · 017 약 10% ㉠(남은 몫을 고르게 나눈 셈). 장치 = 있는 것 둘 — `general_source_caps` 파라미터를 sft-instruct-start 에서는 새 키 **`sft.mix.instruct_start_general_source_caps`**(제안)에서 읽음(§31.4 ③ 의 「같은 파라미터·다른 키」 짜임) · 045 먼저를 끄는 불리언 **`sft.mix.instruct_start_general_first: false`**(제안). 값은 결정 뒤.
   - (나) 지금 그대로 — 045 100%. 바뀌는 것 없음.
   - 결정 전에는 지금 규칙 그대로. (가) 의 장치는 MX-sg 가 결정 뒤에 넣는다(먼저 넣지 않음 — 값 없는 키를 실키로 두지 않음).

### 36.4 ③ B 거부(sft)

- **새 시작 전 검사 `inputs.self_gen_line`**(sft 만): `human` 입력에 타입 `general_selfgen_jsonl`(또는 `meta.selfgen` 이 있는 기록)이 있으면 `input_invalid` — 「입력 <이름> 은 C 갈래 출발 모델의 자기 생성 산출입니다. 연구 갈래(B) 혼합의 일반 몫은 외부 원천 응답 그대로 씁니다(사람 결정 D2-0662 ①) — recipe.yaml 의 이 단계 입력을 trainset general 산출로 바꿉니다」. 규칙은 결정 그대로의 계약 상수(키 없음 — 바꾸려면 사람 결정 뒤 계약 판).

### 36.5 ④ 일반 몫 꼴·길이 보고 — measure `mix.general_profile`(N3 · 셈 규칙 `gp-1`, 계약 상수)

```
mix.general_profile = {rule: "gp-1",
  by_bucket: {general | safety: {
    records, loss_tokens,                       # loss_tokens = 기록의 assistant 턴 글 토큰 합(이 혼합의 토크나이저 — mix.long_response 와 같은 셈, 턴 끝 토큰 제외라 sft 의 손실 토큰과 턴 수만큼 다름)
    resp_tokens{p50, p90, p99, max},            # 기록당 assistant 토큰
    by_source{<원천>: {records, resp_tokens{p50, p90}}},
    code_fence_share,                           # assistant 글에 ``` 로 시작하는 줄이 있는 기록 몫
    multi_sentence_share,                       # 마지막 assistant 글(마지막 `답:` 줄 제외)의 문장 수 ≥ 4 인 기록 몫 — 문장 = 정규식 (?<=[.?!。])\s+ 와 줄바꿈으로 가른 빈 아닌 조각(「풀이형」 대용 — 분석 N3 의 「풀이 4문장 이상」)
    latin_major_share,                          # assistant 글의 글자(유니코드 L*) 가운데 라틴 글자가 0.5 이상인 기록 몫(영어 응답 대용)
    long_record_share, long_loss_token_share,   # assistant 토큰 ≥ 200 인 기록의 몫 · 그 기록들의 손실 토큰 몫(분석 N3 의 「바닥 후보」 재료 — 문턱 없음)
    self_gen_share, rewritten_share}}}          # meta.selfgen 있음 · meta.rewrite.applied = true 의 기록 몫
```

- **문턱·판정 없음**(보고만 — D2-0595: 같은 실행 열쇠면 measure 바이트 같음). 객관식 몫은 이 칸에 두지 않는다 — `mix.sft_forms.by_bucket.general.mcq` 가 이미 같은 양(같은 양 두 표현 금지).
- 분석 N3 의 바닥 후보(「200 토큰 이상 응답이 일반 몫 손실 토큰의 20% 이상」)는 **근거가 약해(v1 에서 시험한 적 없음 ㉡) 지금 정하지 않는다** — 5% 파일럿 뒤 이 measure 를 보고 사람이 정할 값(그때 Q2). 지금 열린 결정으로 올리지 않음.
- 셈 함수 `gp-1` 은 respgen `selfgen` 의 꼴 셈(`respgen.selfgen.forms`)과 **같은 함수의 사본**(도구끼리 import 하지 않음 — 사본 대조는 계약 시험).
- **`mix.self_gen`** = `{by_input: {<입력 열쇠>: {source, model_content_id, records_seen, producer_dropped{<사유>: n}}}, general_self_gen_share}` — `producer_dropped` 는 생산자 measure `respgen.selfgen.counts.dropped` 를 옮겨 적은 사본(다시 세지 않음 — `mix.rewrite` 와 같은 짜임). 자기 생성 입력이 없는 실행(S 전부)은 `{by_input: {}, general_self_gen_share: null}`(재지 않은 칸은 null).

### 36.6 시작 전 검사 · 오류 · measure(판 10 더함)

- 시작 전 검사 더함: `inputs.self_gen_cover`(sft-instruct-start) · `inputs.self_gen_line`(sft). 뜻 넓힘: `inputs.rewriter_single`(자기 생성 모델 포함) · `inputs.registry_same`·`inputs.producer_config_same`(자기 생성 입력은 부모로) · `record.lineage`(하위 타입 포함).
- 오류 더함:

| 이름 | class · exit | recovery |
|---|---|---|
| `self_gen_missing` | input · 2 | 「입력 `<이름>` 에 출발 모델이 쓰지 않은 일반 몫 기록이 <n> 건 있습니다(원천 <목록>). C 갈래 혼합의 일반 몫은 출발 모델의 자기 생성 응답만 씁니다(설정 sft.mix.instruct_start_self_gen_buckets — 사람 결정 D2-0662 ①) — recipe.yaml 의 이 단계 입력을 그 원천의 자기 생성 단계(respgen selfgen) 산출로 바꿉니다. 규칙을 끄려면 먼저 사람 결정을 받습니다」 |

- 파라미터 더함: `self_gen_buckets`(sft-instruct-start) · Q2-240 (가) 면 `general_first`(sft-instruct-start — 불리언)와 `general_source_caps` 의 S_C 키(있는 파라미터 — 키만 다름).
- measure 더함: `mix.general_profile` · `mix.self_gen`(sft·sft-instruct-start 둘 다).

### 36.7 판 · 호환 · 낡음

- `contract_version` 9 → **10**(받는 타입·검사·measure 를 더함 — G3 가 먼저 판을 올리면 그다음 번호, 장부 먼저). `[compat] compatible_from = 5, commands = ["cpt", "count"]` 그대로 — 동결 두 명령의 출력 바이트는 그대로(판 7~9 와 같은 증거 시험). sft·blend·rl 산출은 진짜 출력 루트에 없음 ㉠(`output/mix/` — compare·census·tiny 뿐) → **낡는 단계 0** 이어야 함(구현 회차가 `pmodel status --json` 단계별 전후 대조).
- 레시피(배선 회차 SG-w — `docs/design/qwen3-4b-current-server.md` §12): `sft_instruct_start` 의 `human` 에서 일반 원천의 trainset general 산출 → `respgen_selfgen_<원천>` 산출로(G-w 가 일반 일곱을 넣는 회차와 같이 — 그 전에는 S_C 일반 몫 = 017 재작성뿐이라 규칙이 걸리지 않음) · `sft_main` 은 trainset general 산출 그대로.

### 36.8 구현 회차 MX-sg(tool-builder mix + test-engineer 분리 — 이 회차는 코드 없음)

| 무엇 | 어림 |
|---|---|
| is_a 사본 · 계보 하위 타입 규칙 · 생산자 기록 거슬러 읽기 · `self_gen_buckets` 처분·파라미터 · `inputs.self_gen_cover`·`inputs.self_gen_line` · `rewriter_single` 넓힘 · `self_gen_missing` · `mix.general_profile`(`gp-1`)·`mix.self_gen` · (Q2-240 (가) 면) `general_first` | 0.5 실작업일 |
| 시험(test-engineer): MX-S1 자기 생성 산출을 S_C 가 받음(음성 대조: is_a 줄을 지우면 `input_invalid`) · MX-S2 S_C 에 trainset general 일반 원천 → `self_gen_missing` · MX-S3 S 에 자기 생성 → `input_invalid` · MX-S4 재작성 모델 ≠ 자기 생성 모델 → `input_invalid` · MX-S5 안전 자기 생성 + buckets `[general]` → `input_invalid` · MX-S6 `gp-1` 셈 골든(코드 울타리·문장 넷·라틴 과반·200 토큰 경계) · MX-S7 buckets `[]` 이면 지금 동작 바이트 같음 · MX-S8 045 자기 생성 입력의 C16 대조가 부모 trainset resolved_config 로 | 0.3 실작업일 |

- 선행: trainset G1(`general_sft_jsonl`) · respgen R-sg(타입 `general_selfgen_jsonl` — types.toml 이 먼저 있어야 is_a 사본 대조가 맞음) · mix G3(같은 회차로 묶어도 됨 — 같은 코드 자리).

### 36.9 폐포 검사(이 회차 — 선언 사이)

| 검사 | 결과 |
|---|---|
| ① frozen 게이트의 측정값 생산자 | gates.toml 그대로 — 새 measure 둘은 보고만(게이트 줄 없음) |
| ② consumes 요구 ⊆ 생산자 checks | `general_selfgen_jsonl` 의 requires 는 `general_sft_jsonl` 에서 상속(차단·보존·계보) — 생산자 respgen `selfgen` 의 postcheck 에 그 이름들(`split.*`·`record.lineage`)을 실음(respgen.md §21.8 — R-sg 가 tool.toml `[[produces]]` 에 적음, 지금 `rewrite` 의 postcheck 와 같은 목록) |
| ③ 단계 그래프 | trainset `general`(`general_sft_jsonl`) → respgen `selfgen`(`general_selfgen_jsonl`) → mix `sft-instruct-start`(`mixed_training_jsonl` — S_C) → sft `train-part`·`train`(C) · trainset `general` → mix `sft`(S — 자기 생성 거부) |

## 37. 구현 절 — 실행 명령 공통 인자 결함 고침(2026-11-23, tool-builder)

spine 실행기는 모든 실행 명령에 `--params·--out·--run-dir·--corpus-dir`(시작 전 검사면 `--precheck-only`)를 넘기는데, 판 7·9 에 더한 `sft`·`sft-instruct-start`·`blend`·`rl` 파서가 `--corpus-dir` 를 몰라 `pmodel run blend_main` 이 argparse 끝 코드 2 로 멈췄다 → 공통 인자를 `cli.add_run_args` 한 곳에서 여섯 명령 모두에 붙임(`--corpus-dir` 는 받기만 — 도구 틀 `_frame` 과 같은 꼴). 출력 규칙·산출 바이트는 그대로(`[compat]`·`contract_version` 손대지 않음). argparse 거부는 `_frame` 선례대로 분류 없는 끝 코드 2 로 둔다(인자를 못 읽으면 `--run-dir` 도 몰라 status.json 을 쓸 곳이 없음). 시험 `tests/test_cli_argv.py` 는 runner.py 의 argv 조립 문장에서 인자 이름을 읽어 tool.toml 명령 전부·레시피 mix 단계 명령을 파싱하고, 실제 `python -m pmodel_mix` 가 분류된 오류(`param_invalid`)에 닿는지 본다(고치기 전 코드에서 네 명령 실패 확인).

## 38. 판 11 문안 — 닫힌 책 문답 `cb-1`: 사전학습 문답은 모든 원천에서 원문과 다른 문서로, 자기 원문을 본 뒤에만(사람 결정 D2-0671 ① · D2-0672, 계약 문안 2026-11-24 · contract-designer — 구현 회차 MX-cb · C-cb 대기)

> 근거: 장부 D2-0670(blend 표본 점검 — 붙인 문답의 정답 글이 같은 시퀀스 앞 본문에 그대로 있음 99.3% ㉡, 「앞 글에서 베끼면 되는 문제」) · D2-0671 ①(법령·행정규칙 반복 바퀴 2~4 의 닫힌 책 문답 — 근거 Allen-Zhu & Li 2023 「Physics of LMs 3.1」, 우리 조건 효과는 확인 전) · **D2-0672**(D2-0671 ① 을 넓힘 — **모든 원천**의 문답(qagen·규칙 문답)을 원문 조각과 같은 시퀀스에 붙이지 않고 문답만의 시퀀스로, 형식(물음/답/근거)·문답 총량 불변 · **순서 조건**: 문답은 자기 원문을 한 번 본 뒤에만 — 반복 원천은 바퀴 2 부터, 한 번만 보는 원천은 같은 바퀴 안에서 원문보다 뒤 · 사후 검사 「문답이 자기 원문보다 먼저 나온 비율 = 0」 · 지문 읽기 능력은 SFT 기계독해 자료가 맡음). D2-0671 은 **4지 객관식 몫 늘리기(D2-0670 보강 1)는 하지 않음**으로도 정함 — `cpt.qa_type_caps` 그대로. 수치 ㉠ = 이 회차가 셈, ㉡ = 원문에서 읽음.

### 38.1 무엇이 바뀌나 — 두 도구에 한 규칙

| | 바뀌는 것 | 도구 |
|---|---|---|
| ① 문서 나누기 | 문답이 있는 등장(도메인 문서의 원문 등장 하나 — §27.3 의 「문서 하나 = 등장 하나」)을 **원문 문서**(조각 원문만)와 **문답 문서**(그 등장에 고른 문항만)로 나눠 씀. 고르기(양·순서·꼴 몫·같은 사실 지움)·등장 수·구간 경계는 계산 그대로 | mix `blend` |
| ② 학습 순서 | 학습 순서를 정하는 쪽(cpt — §15.3 `sha256-doc-phase-1`: 문서마다 `sha256("order:<seed>:<구간>:<dataset>:<index>")`)이 **문답 문서를 자기 원문이 처음 나온 자리 뒤로만** 놓음(새 순서 규칙 `sha256-doc-phase-after-1`). 원문 문서의 순서는 지금과 바이트 같음 | cpt(`stable`·`pretrain`·`train`·`preflight`) |
| ③ 검사·측정 | 「문답이 자기 원문보다 먼저 나온 문답 문서 수 = 0」(학습 전 — 순서를 정하는 즉시) · 닫힌 책 몫 · 원문 ↔ 문답 거리 분포 | blend(몫·구간 조건) · cpt(순서·거리) |

**왜 순서를 cpt 가 지키나**: blend 가 bin 에 쓰는 순서는 학습 순서가 아니다 — cpt 가 구간 안 문서를 시드로 다시 섞는다(§15.3 ①, 2×2 의 둘째 시드가 바로 이 순서 시드). 「원문을 본 뒤」는 학습 순서의 조건이므로 그 순서를 만드는 도구가 지키고, blend 는 그 조건이 **풀릴 수 있게**(같은 구간 안에 원문이 있게) 자료를 짓는다.

**「바퀴」의 뜻(설계 범위 — 장부 기록 요청)**: 등장 번호는 학습 시점이 아니다(구간 배정·순서가 모두 해시 — 반복 그룹의 둘째 등장이 첫 등장보다 먼저 학습될 수 있음). 그래서 결정 문구의 「반복 원천은 바퀴 2 부터 · 한 번만 보는 원천은 같은 바퀴 안 원문 뒤」를 **학습 순서에서 그 문서의 원문이 처음 나온 자리보다 뒤**라는 한 조건으로 집행한다 — 반복 원천의 모든 문답 문서는 첫 원문 열람 뒤(= 둘째 바퀴 자리 어디든), 한 번만 보는 원천의 문답 문서는 그 하나뿐인 원문 뒤. 두 뜻이 결정 문구와 같은 순서 조건이다.

### 38.2 blend 규칙 `cb-1`(결정적 — 시드·입력이 같으면 바이트 같음)

1. **대상**: 파라미터 `closed_book_qa = true` 이면 **모든 도메인 그룹**(§19.4.1 ① — 법령·행정규칙·판례·KCI·경찰 문서; 행정규칙 첨부는 반복 0 이라 학습 밖). 원천·그룹 목록 키를 두지 않는다(목록을 두면 새 원천이 조용히 빠질 수 있음 — D2-0672 「모든 원천」). 되새김 문서는 문답이 없어 해당 없음.
2. **고르기 그대로**: §19.4.1 ④ 의 문답 고르기를 지금 계산 그대로(양 = 그 등장 구간 값 × 조각 토큰 ÷ 1,000 — 분모는 여전히 그 조각의 원문 토큰 · 순서 `sha256("<seed>:<조각 id>:<등장 번호>:<문항 id>")` · 안 쓴 문항 먼저 · 꼴 몫 상한·다시 채움 · 같은 사실 지움). 고른 뒤 등장마다 둘로 쓴다:
   - (가) **원문 문서** = 접두 + 조각 원문을 조각 순서대로 이은 글(= `chunk.cover` 와 같은 글 — 지금 검사 그대로) + EOS. 문답 0.
   - (나) **문답 문서** = ~~접두 + 그 등장에 고른 문항을 **조각 순서 → 조각 안 고른 순서**대로 렌더 틀 그대로 이은 글 + EOS. 첫 문항의 앞 이음은 빈 글(원문 꼬리에 잇던 이음이 없음), 문항 사이 이음은 지금 렌더 그대로.~~ 〔2026-11-24 조율자 처분 D2-0678 Q-cb-2 (b) — 구현 §38.12〕 그 등장에 고른 **문항마다 문서 하나** = 접두 + 문항 렌더(앞 이음 빈 글 — 원문 꼬리가 없음) + EOS. 문항 자리 **k** = 그 등장의 고른 문항 열(조각 순서 → 조각 안 고른 순서)의 몇째(0..n−1) — 줄 칸 `closed_book_pos`. 까닭: 한 문서에 여러 문항을 이으면 앞 문항의 근거 줄이 뒤 문항 정답을 보여 줌(그림자 건조 19.3% — 문서 마스크 안에서 열린 책) · 거대 문답 문서(최대 878 문항). 문항끼리는 문서 마스크로 서로 못 봄. 고른 문항이 0 이면 (나) 없음.
3. **구간**: (나) 는 (가) 와 **같은 구간**(main·anneal). 경계(§19.4.1 ⑤)는 등장 단위 토큰 합으로 정하므로 나누기 전과 같은 자리(경계를 정한 뒤 나눔). → 모든 문답 문서는 **같은 구간 안에 자기 원문 문서가 적어도 하나** 있음 — cpt 순서 규칙이 늘 풀림(§38.3).
4. **쓰는 순서(bin 안)**: (가) 는 지금 열쇠 `sha256("<seed>:<문서 id>:<등장 번호>")`, (나) 는 ~~`sha256("<seed>:<문서 id>:<등장 번호>:cb")`~~ 〔§38.12〕 **`sha256("<seed>:<문서 id>:<등장 번호>:cb:<k>")`**(문항 자리마다 — 한 등장 안에서 열쇠가 겹치지 않음). bin 순서는 학습 순서가 아니므로 뜻은 「결정성」뿐(학습 순서는 cpt).
5. **불변(구현 시험이 켬/끔 두 실행으로 확인)**: 문서별 원문 등장 수 · 원문 토큰 합 · 등장마다 고른 문항 id 와 쓰임 수(문항 쓰임 다중집합) · 렌더된 문항 글 · 구간 경계 자리. **달라지는 것은 토큰 몇 개**: (나) 하나마다 접두 + EOS 한 벌(〔§38.12〕 문항마다 문서 하나이므로 = 문항 쓰임 수만큼), 조각 첫 문항의 앞 이음 차이 — measure `mix.closed_book.extra_tokens`(㉡ §38.12 그림자 건조: 문답 문서 21,824 · +20,605 토큰 = EOS 21,824 − 앞 이음 차이 1,219, Qwen3 은 BOS 접두 없음). 결정 문구 「문답 총량 불변」은 이 뜻(문항·글 그대로, 이음·EOS 만 다름)으로 집행.
6. **계보·차단**: (나) 의 `docs.jsonl.zst` 줄 `doc_id` = 원 문서 id(원문과 같은 id — 오염·차단 대조가 문서 id 로 거꾸로 찾는 자리, types `binidx.exclusions_applied` 그대로 지남 · cpt 가 「자기 원문」을 찾는 열쇠). 문항 차단·보존 대조(§18·§26)는 고르기 전에 끝나 바뀌지 않음.
7. **문서 표집(blend_pilot — §27.10)·표본(`--limit`)**: 같은 규칙.
8. 판정자: 그룹 표지 = §19.4.1 ① 의 그룹(원천 키와 원천이 적어 둔 칸) — 제목·내용 휴리스틱 없음. 「자기 원문」 = 같은 `doc_id` 의 원문 문서(문항의 `gen.unit_id`·`attach.chunk_id` 가 이미 그 문서의 조각에 묶임 — 새 판정 없음).

### 38.3 cpt 순서 규칙 `sha256-doc-phase-after-1`(규칙 전문은 이 절 한 곳 — cpt 계약의 판·명령·오류·호환은 `docs/tools/cpt.md` §15.33)

1. 받는 binidx 의 `blend.json.closed_book.rule = "cb-1"` 일 때만. 아니면 지금 규칙 `sha256-doc-phase-1` 그대로(옛 binidx·되새김만·동결 mix `cpt` 산출의 순서 바이트 같음).
2. 구간 P 마다 모든 문서의 바탕 순위 r(x) = 지금 열쇠 `sha256("order:<seed>:<P>:<dataset>:<index>")` 오름차순 순위(0 … N_P − 1).
3. 원 문서 s 의 **첫 원문 자리** f(s) = 학습 순서(main 다음 anneal)에서 `closed_book` 아닌 s 의 문서 가운데 가장 앞.
4. 문답 문서 q(원 문서 s, 구간 P): f(s) 가 앞 구간이면 그대로 r(q). f(s) 가 같은 구간 P 의 순위 r_f 이고 r(q) > r_f 이면 그대로. 아니면 새 열쇠 **r_f + 0.5 + (N_P − 1 − r_f) × U(q)**, U(q) = `int(sha256("after:<seed>:<P>:<dataset>:<index>"), 16) ÷ 2^256`(0 이상 1 미만) — 첫 원문 뒤의 남은 자리 안에서 고르게(원문 바로 뒤에 몰리지 않게). 원문 문서는 움직이지 않음(원문 순서는 규칙 없을 때와 바이트 같음). 정렬 열쇠가 같으면 바탕 sha256 으로 가름.
5. f(s) 가 q 보다 뒤 구간이거나 없으면(blend 규칙 3 을 어긴 자료) 학습 전 거부 `input_invalid`(「문답 문서 <n> 개가 자기 원문이 같은 구간이나 앞 구간에 없습니다 — blend 산출 결함」).
6. 열 잇기·`seq_len` 자르기·구간 끝 버림은 지금 그대로(§15.3 ①). 끝 조각 버림으로 원문이 잘려도 순서 조건은 문서 시작 자리로 셈(설계 범위).
7. **검사(학습 전 — 순서를 정하는 즉시, GPU 첫 걸음 전)**: `data.closed_book_after_source` — 정한 순서에서 자기 첫 원문보다 앞에 놓인 문답 문서 수 = 0(아니면 도구 결함 `postcheck_failed` 와 같은 끝 코드로 멈춤 — 학습 전). 사후 검사로 `data_order.json` 과 `docs.jsonl.zst` 만 읽어 다시 셈(독립 재셈 — 같은 값).
8. **measure `cpt.closed_book_order`**: `{rule, qa_docs, moved, before_source: 0, distance_docs{min, p10, p50, p90, max}, distance_tokens{min, p10, p50, p90, max}, by_group{<그룹>: {qa_docs, distance_tokens_p50}}}` — 거리 = 문답 문서 시작 자리 − 그 원 문서의 첫 원문 시작 자리(학습 열 안 토큰·문서 수). `train`(학습률 탐침 — 앞 5,000만 토큰)·`preflight` 는 자기가 쓰는 앞부분 열에서 같은 값을 셈. 판정 문턱 없음(보고만).
9. `data_order.json` 의 `order_rule` = `sha256-doc-phase-after-1` · `phases[].moved`(옮긴 문답 문서 수).
10. 알아 둘 점(점검 ③ 과의 관계): 구간 첫머리일수록 본 원문이 적어 문답 문서가 덜 놓인다(문답 몫이 구간 앞에서 낮고 뒤에서 높음). 출발 전 점검 ③ 의 앞 1% 창 대조는 **되새김 몫만**이라(§15.9 — 지금 되새김 0) 이 치우침으로 걸리지 않음 — 창의 문답 몫은 점검표에 보고만 더함.

### 38.4 출력 · measure(blend)

- `docs.jsonl.zst` 줄: (나) 에 `closed_book: true`(없으면 false) · `occurrence`(이미 있는 칸) · `text_tokens: 0` · `qa_tokens` · 〔§38.12〕 **`closed_book_pos`**(= 문항 자리 k — 사후 재셈이 조각 첫 문항의 앞 이음을 되살림) · `qa_ids` 는 문항 하나. (가) 는 `qa_tokens: 0`(`closed_book_pos` 칸 없음 — 끈 실행의 줄은 판 9 바이트 그대로). 타입 `binidx` 의 줄 꼴 주석(`{dataset, index, doc_id, tokens, doc_role}`)은 최소 칸 — 칸 더함은 생산자 계약 몫(판 5 의 `chunked`·`text_tokens`·`qa_tokens` 와 같은 자리).
- `blend.json`: `closed_book: {rule: "cb-1", order_rule: "sha256-doc-phase-after-1"}`(꺼지면 null) — 소비자 cpt 가 이 칸으로 순서 규칙을 고름. `doc_unit` 은 `"occurrence"` 그대로(문답 문서는 「그 등장의 문답 쪽」 — 문서 경계 마스킹 단위의 뜻은 같음: 문서 하나 = 마스킹 단위).
- **measure `mix.closed_book`**: `{rule, enabled, docs, qa_docs, item_uses, qa_tokens, extra_tokens, share_of_qa_tokens, share_of_all_tokens, by_group{<그룹>: {docs, qa_docs, item_uses, qa_tokens}}}` + 〔§38.12〕 `items_per_qa_doc_max`(문답 문서 하나의 문항 수 최댓값 — 1 이어야 함) · `qa_doc_tokens{min, p10, p50, p90, max, mean}`(문답 문서 토큰 — 접두·EOS 포함, 분위수는 가장 가까운 순위) — `share_of_qa_tokens` = 문답 문서의 문답 토큰 ÷ blend 전체 문답 토큰(닫힌 책 몫 — 이 규칙이면 1.0 이어야 함, 아니면 사후 검사 실패) · `share_of_all_tokens` = ÷ 전체 토큰. 꺼지면 `{enabled: false}`. 적정성 점검표(`mix.adequacy` — §27.5)에 한 줄 「닫힌 책 문답 몫」(문턱 없음). 거리 분포는 학습 순서가 정해지는 cpt 의 measure(위 §38.3 ⑧).

### 38.5 사후 검사 · 시작 전 검사 · 오류(blend)

- postcheck **`mix.closed_book_recount`**(산출만 읽어 독립 재셈): ① 문답 토큰이 0 이 아닌 줄은 모두 `closed_book: true`(원문 줄에 문답 없음 — 닫힌 책 몫 1.0) ② 문답 문서마다 같은 `doc_id` 의 원문 문서가 **같은 구간이나 앞 구간**에 있음(cpt 순서 규칙이 풀리는 조건) ③ ~~문답 문서의 토큰 안에 그 문서 조각 원문의 토큰 줄(조각 글 sha 로 찾은 첫 64 토큰)이 없음~~ 〔조율자 처분 D2-0678 Q-cb-1 (a) — 구현 §38.12: 64 토큰 창 대조는 근거 줄의 원문 인용과 겹쳐 거짓 실패(40/3,058)〕 **정확 구성 대조** — 산출만으로 ⓐ 문답 문서마다 문항 정확히 하나 ⓑ 토큰 = 접두 + `qa_tokens` + EOS ⓒ bin 이 접두로 시작·EOS 로 끝남 ⓓ 등장마다 `closed_book_pos` 가 0..n−1 이어짐 ⓔ 같은 문항의 문답 문서 본문은 모두 바이트 같음 ⓕ 본문 머리가 자기 원문 머리(64 토큰 — 둘 중 짧은 쪽까지)로 시작하지 않음, **실행 중에는 더해** ⓖ 본문 = 그 문항을 따로 토큰화한 렌더(앞 이음 빈 글)와 바이트 같음(commit 뒤 재검사는 렌더 토큰이 산출에 없어 ⓑⓔⓕ 로 대신) ④ 다시 센 `mix.closed_book` = 계획 값. 어기면 `postcheck_failed`. 기존 `mix.epochs_recount`·`mix.qa_attach_recount`(문항 반복 ≤ 상한 · 붙은 조각이 맞음)는 그대로.
- precheck: 새 검사 없음(대상이 모든 그룹이라 그룹 이름 검사가 필요 없음). 설정 읽기 장치(§19.3): 혼합 소유 접두에 `cpt.closed_book_qa` 를 더하고 처분 `read = "blend:closed_book_qa"`. 지금(판 9) 소유 접두 밖이라 실키가 있어도 blend 가 거부하지 않는다(그래서 이 회차에 실키를 둘 수 있음 — §38.7).

### 38.6 파라미터 · 판 · 호환 · 낡음

- 새 파라미터 `closed_book_qa`(blend 만 · bool · 기본 false = 판 9 동작, **기본값이면 params 해시에서 빠짐** → 옛 blend 산출의 정체 불변). `sft`·`sft-instruct-start`·`rl`·동결 `cpt`·`count` 는 받지 않음.
- mix `contract_version` → **11**(MX-sg 의 판 10 과 한 회차로 묶으면 판 10 안 보강 — 조율자가 순서를 정함, 장부 먼저). `[compat] compatible_from = 5, commands = ["cpt", "count"]` 그대로. cpt 쪽 판 올림은 cpt.md §15.33.
- **낡음**: 레시피 배선(`blend_main`·`blend_pilot` 에 `closed_book_qa: cpt.closed_book_qa`)을 더하는 순간 두 run 의 실행 열쇠가 바뀜. ㉠ 2026-11-24 진짜 출력 루트의 blend 산출 = `output/mix/blend-main-qwen3-4b/2dd8eddc82e8` 표본 하나(승인 산출 없음) · cpt 4B 산출 0. **본 blend 를 MX-cb 전에 전부 돌려 승인하면 MX-cb 배선 뒤 그 산출이 낡아 다시 돌아야 한다** → 순서 추천: MX-cb·C-cb 구현 → 배선 → blend_main 표본 다시 → 전체(일정이 급하면 지금 판으로 먼저 돌리고 다시 도는 비용을 받음 — 조율자 판단).
- 타입: types.toml 변경 없음(줄 칸·blend.json 칸 더함은 생산자 계약 몫 — record 문자열 아님).

### 38.7 config — 실키(이 회차)

`recipes/police/config/cpt.yaml` 의 **`cpt.closed_book_qa: true`** — 사람 결정 D2-0671 ①·D2-0672 의 값(모든 원천 — 대상 목록 키 없음). **읽는 run 없음**(MX-cb 가 읽고 배선 회차가 run 에 실음 — 그 전에는 어느 run 의 열쇠도 바꾸지 않음 ㉠ status 전후). 〔2026-11-24 배선 — `blend_main`·`blend_pilot` 이 파라미터 `closed_book_qa` 로 읽음〕 키 이름이 혼합 소유 접두(`cpt.instruction_mix_*` 등) 밖인 까닭: 지금 mix 판 9 의 「읽지 않는 혼합 키 거부」(`config_key_unread`)에 걸리면 진행 중인 blend_main 실행이 막히므로 — MX-cb 가 소유 접두에 이 이름을 더한다.

### 38.8 구현 회차 MX-cb · C-cb(tool-builder mix · cpt + test-engineer 분리 — 이 회차는 코드 없음)

| 회차 | 무엇 | 담당 | 어림(실작업일) |
|---|---|---|---|
| **MX-cb** | `plan` 의 `Unit` 을 (가)·(나) 로 나누기(고른 뒤 — 고르기·경계 코드 불변) · 쓰는 열쇠 `:cb` · `materialize`·`unit_tokens` 의 (나) 렌더(빈 앞 이음) · `docs.jsonl.zst` 칸 · `blend.json.closed_book` · measure `mix.closed_book`·점검표 한 줄 · postcheck `mix.closed_book_recount` · tool.toml `[parameters]`(생성물)·`[config_reads]`(소유 접두 + read)·판 올림 · 사본 동기화 | tool-builder mix | **약 1일** |
| **C-cb** | 순서 규칙 `sha256-doc-phase-after-1`(binidx 읽기 쪽 — 원문·문답 문서 표 · 첫 원문 자리 · 옮김 열쇠) · 검사 `data.closed_book_after_source`(학습 전 + 사후 재셈) · measure `cpt.closed_book_order` · `data_order.json` 칸 · precheck 의 구간 조건 거부 · 판 올림(`[compat]` — 닫힌 책 표지 없는 binidx 의 순서 바이트 같음 증거) | tool-builder cpt | **약 0.5~1일** |
| 시험 | MX-cb1 켬/끔 같은 입력 — 문항 쓰임 다중집합·원문 토큰 합·문서별 원문 등장 수·구간 경계 같음(차이 = `extra_tokens` 뿐) · MX-cb2 원문 줄에 문답 0·닫힌 책 몫 1.0 · MX-cb3 ~~문답 문서에 조각 원문 토큰 줄 없음~~ 〔§38.12〕 정확 구성 대조(문답 문서마다 문항 하나 · 본문 = 문항 렌더 바이트 · 옛 꼴(등장마다 문항 모두 한 문서)·본문 토큰 하나 바꿈은 실행 중 음성 대조로 실패) · MX-cb4 두 번 실행 바이트 같음 · MX-cb5 끔이면 판 9 산출 바이트와 같음 · MX-cb6 음성 대조(원문 줄에 문답을 심으면 recount 실패) / C-cb1 순서 조건 — 먼저 나온 문답 0(시드 둘) · C-cb2 원문 문서 순서 = 옛 규칙 순서(바이트) · C-cb3 닫힌 책 표지 없는 binidx 는 옛 순서 바이트 같음 · C-cb4 음성 대조(문답 문서의 원문을 다음 구간으로 옮긴 binidx → `input_invalid` · 옮김 열쇠를 끈 순서 → 검사 실패) · C-cb5 거리 measure 골든 | test-engineer | 약 0.5일 |
| 배선 | `blend_main`·`blend_pilot` 에 `closed_book_qa: cpt.closed_book_qa` · 레시피 시험(두 blend 가 같은 키) · status 전후 〔2026-11-24 끝 — 4지 새 꼴 입력·꼴 상한 0.35 와 한 회차〕 | contract-designer → 조율자 | 0.1일 |
| 실데이터 | blend_main 표본(`--limit 1000`)으로 `mix.closed_book` · 열린 책 비율 0(D2-0670 `c6_open_book.py` 재사용) · cpt preflight 표본에서 `cpt.closed_book_order` 거리 분포 | data-engineer | 0.2일 |

선행: MX-cb → C-cb(cpt 가 blend.json 칸을 읽으므로 같은 날 묶어도 됨 — 시험 자료는 MX-cb 골든). MX-sg 와 독립(MX-sg 는 sftmix 쪽). **영향받는 도구: mix · cpt**(구현) · eval(없음).

### 38.9 폐포 검사(이 회차 — 선언 사이)

| 검사 | 결과 |
|---|---|
| ① frozen 게이트가 요구하는 측정값 | 새 measure `mix.closed_book`·`cpt.closed_book_order` 는 보고만 — gates.toml 줄 없음 |
| ② consumes 요구 ⊆ 생산자 checks | 소비자 cpt 의 binidx 요구(`binidx.eos_terminated`·`binidx.bos_prefixed`·`binidx.exclusions_applied` 등)는 문답 문서에도 그대로 성립(접두·EOS 한 벌 · `doc_id` = 원 문서). cpt 의 새 순서 조건이 기대는 「같은·앞 구간에 원문」은 생산자 postcheck `mix.closed_book_recount` ② 가 보장 — 소비자는 학습 전에 다시 확인(§38.3 ⑤) |
| ③ 단계 그래프 | `blend_main`·`blend_pilot`(binidx) → `cpt_*` 그대로 — 새 간선 없음 |

### 38.10 v1 에서 가져온 것 · 버린 것(D2-0054 — v1 `dsm/pipeline/stages/s06_assemble/run.py` 의 확인문제 렌더 `_qa_text` 는 §29.5 에서 ㉠ 직접 읽음, 이 절은 그 기록을 따름)

가져옴: 없음 — v1 은 문답을 원문 뒤에만 붙였다(열린 책 — 1차 Gemma 의 문답 꼴도 같은 구조 ㉡ D2-0670). 버림: 문답을 원문 바로 뒤 같은 시퀀스에 두는 꼴 전부(이 절이 모든 원천에서 고침).

### 38.11 구현 절 — 회차 MX-cb(2026-11-24, tool-builder)

**구현한 것**(`tools/mix/src/pmodel_mix/blendmix.py` 중심)
- 파라미터 `closed_book_qa`(blend 만 · bool · 기본 false — 끔이면 resolved_config 본문·params 해시에서 빠짐). tool.toml `[parameters]`(생성)·`[config_reads]`(소유 접두 `cpt.closed_book_qa` + `read = "blend:closed_book_qa"`)·사본(configreads.py·meaning.py — `toolspec --sync-copies`).
- `plan()`: 고르기·꼴 몫·구간 경계 고리(③④⑤)를 **그대로** 돈 뒤 `split_closed_book` 이 등장마다 (가) 원문 등장(`Unit.cb = False`, 문답 0)과 (나) 문답 문서(`Unit.cb = True`, 열쇠 `sha256(seed:문서:등장:cb)`, 같은 구간)로 나눔. 나누기 전 등장(`sel`)은 `mix.domain_epochs`·`mix.qa_attach` 재료(고르기 결과라 켬/끔 같음), 나눈 문서는 토큰·구간 몫·되새김 명목·`mix.shares` 의 재료(실제로 쓰는 토큰).
- 쓰기: `materialize` 가 문답 문서의 문항을 앞 이음 「」 로만 토큰화(`item_leads` 가 늘 「」 를 셈해 두므로 계획 토큰과 같음), `unit_tokens`·`unit_text`(재토큰화 검사)에 (나) 갈래. 부분 산출 서명에 「\x1fcb」(끔이면 서명 그대로 — 판 9 이어 받기 불변).
- `docs.jsonl.zst` 줄: 켠 실행만 `closed_book`(원문 false · 문답 true). (나) 는 `text_tokens: 0`·`qa_tokens`·`qa_ids`, (가) 는 `qa_tokens: 0`·`qa_ids: []`. `doc_id`·`occurrence` 는 원 문서·그 등장.
- `blend.json.closed_book = {rule: "cb-1", order_rule: "sha256-doc-phase-after-1"}`(켠 실행만).
- measure `mix.closed_book`(켬 — §38.4 칸 그대로 · 끔 `{enabled: false}`), 점검표 `mix.adequacy.qa.closed_book_share`(끔이면 null — 재지 않음).
- postcheck `mix.closed_book_recount`(산출만 읽어 다시 셈): ① 원문 줄 문답 0 ② 문답 문서마다 같은 `doc_id` 원문이 같은·앞 구간에 ③ 문답 문서 토큰 안에 자기 조각 원문 머리 64 토큰 줄 없음(토큰 경계 정렬 대조) ④ 다시 센 `mix.closed_book`·점검표 몫 = measure, 닫힌 책 몫 1.0 · 끈 실행은 「칸·measure·blend.json 표지 없음」. 기존 `mix.epochs_recount`·`mix.adequacy_recount` 는 원문 등장(`closed_book` 아닌 줄)만 셈.
- `contract_version` 9 → **11**(§38.6 문안대로 — 판 10 MX-sg 는 아직 구현 전, 번호를 건너뜀). `[compat]` 그대로(cpt·count 는 이 회차가 건드리지 않음 — FROZEN 5).

**설계 범위 안의 결정(장부 후보 — 조율자가 올림)**
1. **끈 실행의 표지는 「칸 없음」**: §38.4 는 `blend.json.closed_book` 을 「꺼지면 null」이라 적었으나 같은 계약 §38.8 MX-cb5 는 「끔이면 판 9 산출 바이트와 같음」이고 기존 골든(`test_scale_golden.test_blend_bytes_unchanged` — blend.json 해시)이 판 9 바이트를 박제함. 두 문장이 부딪혀 표집(`doc_sample`, §16.2 「꺼진 실행은 칸 자체가 없음」) 선례를 따름 — 소비자 cpt 는 칸 없음·null 을 같게(끔) 읽으면 됨(C-cb 에 알림). `docs.jsonl` 의 `closed_book` 칸도 같은 까닭으로 켠 실행만. measure `mix.closed_book` 은 계약대로 끔이어도 `{enabled: false}`(measures.json 은 골든 대상이 아님).
2. **(나) 의 앞 이음은 모두 「」**: 여러 조각 문서에서 둘째 조각의 첫 문항도 앞 문항 꼬리(「\n\n」) 뒤라 「」. 그래서 `extra_tokens` = Σ 문답 문서(토큰 − 같은 문항을 원문 뒤에 붙였을 때의 문답 토큰) — 접두·EOS 한 벌과 조각마다 첫 문항의 앞 이음 차이(대개 음수 몇 토큰)를 함께 셈.
3. **구간 몫은 나눈 문서로 다시 잼**: 경계는 나누기 전에 정함(§38.2 ③). `anneal_tokens` 허용(가장 큰 등장 몫)·실현 몫·`qa_per_1k` 분자는 실제로 쓴 문서 토큰이라 사후 재셈과 맞음 — 판정이 뒤집힐 수 있는 차이는 `extra_tokens` 크기뿐.
4. **③ 의 창**: 조각 머리 64 토큰(조각이 더 짧으면 조각 전체). 실행 중 검사는 조각마다(`Doc.piece_lens`), commit 뒤 재검사(계획 재료 없음)는 문서 머리 하나만 — 조각 경계가 산출에 없음. ④ 의 `extra_tokens` 도 원문 뒤에 붙였을 때의 토큰 수가 계획 재료에만 있어 실행 중에만 대조(commit 뒤에는 0 이상 정수인지만).
5. **배선 전까지 blend 는 거부됨(의도)**: 이 회차가 `cpt.closed_book_qa` 를 소유 접두에 넣었으므로 설정 값 true 와 레시피가 넘기는 파라미터(배선 전 기본 false)가 다르면 `config_value_mismatch`. 배선(§38.8 표 「배선」 행)이 이 회차 바로 뒤에 와야 `blend_main`·`blend_pilot` 가 돈다 — 열린 책으로 조용히 도는 일을 막음.

**실데이터 건조 실행(㉠ 2026-11-24 — 그림자 출력 루트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/mxcb/shadow/output`, 진짜 output/ 에 쓰지 않음, 스크립트 같은 폴더)**: 입력 = `_runs/blend_main/qwen3-4b/attempt_002/params.json`(표본 `--limit 1000`, 판 9 표본 `2dd8eddc82e8` 과 같은 입력) + `closed_book_qa: true`(설정 보기 `cfg_cpt` 에도 — 배선 흉내).
- **제품 코드 그대로 돌리면 사후 검사 ③ 에서 실패**(끝 코드 1, 산출 없음, 시작 전 검사 포함 약 10분): 「문답 문서 안에 자기 조각 원문 머리 64 토큰 줄」 **40 / 3,058 문답 문서**(예 경찰 매뉴얼 929·1177·780). 원인(진단 스크립트 `diag.py` 로 되살려 봄): 문답 형식의 `근거:` 줄이 원문 문장을 그대로 인용하는데(D2-0672 「형식 불변」) 그 문장이 조각의 **첫 문장**이고 64 토큰보다 길면 조각 머리 64 토큰과 토큰까지 같음 — 예 「1의2. "따돌림"이란 학교 내외에서 2명 이상의 …」(근거 인용) = 조각 70 의 머리. 산출 결함이 아니라 계약 ③ 의 창이 형식과 겹치는 것 → **계약 물음**(아래). commit 뒤 재검사(문서 머리 하나만)는 0.
- ③ 만 「보고만」으로 바꾼 **진단 사본**(`tmp/mxcb/diagsrc` — 제품 코드 아님, 소스 지문이 달라 키도 다름)으로 끝까지: 10분 07초·최대 RSS 8.5 GB, 산출 `3e6a327e14ae`(그림자). ①②④ 와 기존 사후 검사 전부 통과.
- 켬(그림자) 대 끔(진짜 표본 `2dd8eddc82e8` = 판 9 바이트) 대조(`onoff.py`): 원문 등장 14,924 = 14,924(문서·등장 번호·종류 다중집합 같음) · 등장마다 구간 같음 · 등장마다 고른 문항 id(순서까지) 같음 · 문항 쓰임 다중집합 같음 · 원문 토큰 합 같음 · `mix.domain_epochs`·`mix.qa_attach` 같음 · 문답 문서 3,058(= 끔에서 문답이 붙은 등장 3,058) 모두 자기 원문과 같은 구간 · 원문 줄 문답 토큰 0.
- 토큰: 끔 93,347,050 → 켬 93,348,889, 차이 **1,839 = `extra_tokens`**(Qwen3 은 BOS 접두 없음 → 문답 문서마다 EOS 1 × 3,058 − 조각 첫 문항 앞 이음 차이 1,219). 문답 토큰 2,763,573 → 2,762,354. 감쇠 몫 0.200040 → 0.200040, `mix.shares` 집행 규칙 모두 ok.
- `mix.closed_book`: 원문 문서 14,924 · 문답 문서 3,058 · 문항 쓰임 21,824 · 문답 토큰 2,762,354 · `share_of_qa_tokens` 1.0 · `share_of_all_tokens` 0.0296. 그룹별 문답 문서(문항 쓰임·문답 토큰): 판례 1,159(1,848·20만) · KCI 664(1,848·25만) · 법령 446(7,630·89만) · 행정규칙 406(2,638·28만) · 경찰 문서 383(7,860·113만).
- **열린 책 재측정**(D2-0670 `c6_open_book.py` 규칙 그대로 — `openbook.py`·`openbook2.py`): 판 9 표본 **99.34%**(D2-0670 의 99.3% 재현) → 켬 **원문 글에서 0.0%**. 다만 c6 의 글자 그대로 정의(「같은 시퀀스 앞쪽 어디든」)로는 **19.29%** — 같은 문답 문서 안 **앞 문항의 글**에 정답이 있음, 그 가운데 17.18%p 는 앞 문항의 `근거:` 줄(원문 인용)에서. 꼴별로 값 빈칸(`value_cloze`) 1,494/2,918(51%)·조 번호 329/1,539·지문 질문 263/977. 원문 조각은 문답 문서에 없으나 근거 인용이 같은 문서의 다른 문항 정답을 담는 길이 남음 → **계약 물음**(아래).

**계약 물음(고르지 않음 — contract-designer)**
- Q-cb-1(③ 의 창): (a) ③ 을 **정확 구성 대조**로 — 실행 중에는 문답 문서 토큰 = 접두 + 고른 문항 렌더 토큰(앞 이음 「」)의 이음 + EOS 와 바이트 같음(원문이 섞이면 반드시 걸리고 근거 인용은 문항 글이라 통과), commit 뒤 재검사는 「문답 문서 본문 머리가 자기 원문 머리로 시작하지 않음」 (b) 64 토큰 창은 두되 적중 자리가 그 문항 렌더 글 안(근거 인용)이면 면제 (c) 계약 그대로(근거가 조각 첫 문장을 인용하는 문답 — 표본 1.3% — 이 있는 한 blend 가 돌지 못함).
- Q-cb-2(문답 문서 안 다른 문항 근거에서 베끼기 19.3%): (a) 그대로 — 원문 지름길(99.3%)은 없앴고 남은 것은 같은 문서 문답끼리, 순서 규칙(§38.3)도 원문 기준이라 범위 밖 (b) 문답 문서 하나 = 문항 하나(등장마다 문답 문서 여럿 — 문서·EOS 수 약 7배, `extra_tokens` 늘어남) (c) 문답 문서 안에서 `근거:` 줄을 빼는 렌더(형식 바뀜 — D2-0672 「형식 불변」과 부딪힘, 사람 결정).

**시험**(㉠ 2026-11-24 — `CUDA_VISIBLE_DEVICES= … -m 'not gpu and not network'`, 워크트리 코드 PYTHONPATH): 새 `tools/mix/tests/test_closed_book.py` 8건 통과(켬/끔 불변·문답 문서 토큰 = 접두 + 문항 + EOS·두 번 실행·끊었다 이어 받기 content_id 같음·commit 뒤 재검사 통과 · 음성 대조 넷: 원문 줄에 문답 심기 → ①, 자기 원문을 뒤 구간으로 옮긴 표지 → ②, 문답 문서 bin 에 원문 머리 심기 → ③, measure 변조 → ④). `blend_fixture.py` 에 `cpt.closed_book_qa: False` 덮기 + 배선 한 줄(저장소 설정 true 와 어긋나 기존 blend 시험 13건이 `config_value_mismatch` 로 깨지는 것을 막음 — 기존 시험은 판 9 동작을 박제). mix 전체 시험: 기준(HEAD 2958fbd) 실패·오류 38 = 이 판 38(같은 목록 — sft·rw·ps·v8·scale sft 의 설정 어긋남, 기존 결함 §37 기록), 통과 262 → 270(새 8). 끔 골든 `test_scale_golden.test_blend_bytes_unchanged`(bin·idx·docs·qa_items·노출 장부·blend.json 해시) 통과 = MX-cb5. 계약 시험(pmodel-testing 의 contract_tools·structure·vendor·domain_vocab·types·recipe_cpt_wiring·p1_close_te) 377 통과. `toolspec --check` 통과.

**독립 검증(data-engineer, ㉡ 그 보고 — 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/mxcb/de/`)**: 7 항목 중 6 PASS(수지·켬/끔 불변·원문 문서 문답 0·문답 문서 원문 섞임 없음(인용 밖)·같은/앞 구간 원문·measure 재셈), 열린 책은 위와 같은 19.3%(앞 문항 근거 줄 87% — 다른 문서 대조 1.9%). 더한 관찰: ① **거대 문답 문서** — 4,096 토큰 초과 125·32,768 초과 7, 최대 경찰 매뉴얼 731 의 165,231 토큰·878 문항(문항이 많은 원문의 한 등장 = 문답 문서 하나) — 문항 수 상한으로 쪼갤지 `seq_len` 자르기에 맡길지 **계약 물음 Q-cb-3** ② 문항 하나짜리 문답 문서 34.3%(판례 55%) — 256 토큰 이하 문서 몫 10.7% → 18.2% ③ 근거 줄 없는 문항 880(판례 참조조문형 등 — 이 규칙 이전부터의 렌더).

**v1 에서 가져온 것·버린 것**: §38.10 그대로(이 회차 새 v1 참고 없음).

### 38.12 구현 절 — 회차 MX-cb2(2026-11-24, tool-builder · 조율자 처분 D2-0678)

> 처분: Q-cb-1 (a) 사후 검사 ③ = 정확 구성 대조 · Q-cb-2 (b) 문답 문서 하나에 문항 하나 · Q-cb-3 은 (b) 로 해소. 위 §38.2 ②(나)·④·§38.4·§38.5 ③ 의 문안은 이 절이 고친 뜻으로 읽는다(계약 문안 정리는 contract-designer 몫 — 아래 「계약 문안 고칠 자리」).

**바꾼 것**(`tools/mix/src/pmodel_mix/blendmix.py`)
- `split_closed_book`: 등장마다 (가) 원문 문서는 그대로, (나) 는 **그 등장에 고른 문항마다 문서 하나** = 접두 + 문항 렌더(앞 이음 「」 — 원문 꼬리가 없음) + EOS. 문항 자리 k = 그 등장의 고른 문항 열(조각 순서 → 조각 안 고른 순서)의 몇째(0..). 같은 구간(경계는 나누기 전에 정함 — 그대로). 고르기·꼴 몫·경계 코드는 손대지 않음.
- 쓰는 열쇠(bin 순서 — 학습 순서 아님) **`sha256("<seed>:<문서 id>:<등장 번호>:cb:<k>")`**(§38.2 ④ 의 `:cb` 를 문항마다로 넓힘 — 설계 범위).
- `docs.jsonl.zst` 의 문답 줄에 **`closed_book_pos`**(= k) 칸 — 사후 재셈이 「원문 뒤에 붙였다면 어느 문항이 조각 첫 문항이었나」(앞 이음)를 되살리는 데 씀(`extra_tokens` 재셈). 원문 줄·끈 실행에는 칸 없음(끔 = 판 9 줄 바이트 그대로). `qa_ids` 는 문항 하나.
- measure `mix.closed_book` 에 **`items_per_qa_doc_max`**(문답 문서 하나의 문항 수 최댓값 — 1) · **`qa_doc_tokens{min, p10, p50, p90, max, mean}`**(문답 문서 토큰 — 접두·EOS 포함, 분위수는 가장 가까운 순위·정수 셈). tool.toml measure 문안·`meaning.py` 사본(`toolspec --sync-copies`).
- 사후 검사 `mix.closed_book_recount` ③ → **정확 구성 대조**(64 토큰 창 대조는 뺌): 산출만으로(commit 뒤 재검사 포함) ⓐ 문답 문서마다 문항 정확히 하나 ⓑ 토큰 = 접두 + `qa_tokens` + EOS ⓒ bin 이 접두로 시작·EOS 로 끝남 ⓓ 등장마다 `closed_book_pos` 가 0..n−1 ⓔ 같은 문항의 문답 문서 본문은 모두 바이트 같음 ⓕ 본문 머리가 자기 원문 머리(64 토큰 — 둘 중 짧은 쪽까지)로 시작하지 않음. **실행 중에는 더해** ⓖ 본문 = 그 문항을 쓰기 때 따로 토큰화한 렌더(앞 이음 「」)와 바이트 같음(토큰 임시 저장을 닫기 전에 문항마다 토큰 수·blake2b 지문을 모아 둠). 원문이 섞이면 ⓖ(실행 중)·ⓑ/ⓔ(commit 뒤)에 걸리고, 근거 줄의 원문 인용은 문항 글이라 통과 — §38.11 의 40 문서 실패가 사라짐. ①②④ 는 그대로(④ 는 새 measure 칸까지 재셈).
- `contract_version` **11 그대로**(같은 판 안 보강 — tool.toml 주석). 까닭: 켠 실행의 산출은 아직 그림자 건조뿐(배선 전이라 켠 run 이 없음 — §38.11 ⑤)이고 끈 실행 바이트는 같음. 소스 지문은 바뀌므로 모든 blend run 의 실행 열쇠는 바뀜(아래 낡음).

**설계 범위 안의 결정(장부 후보 — 조율자가 올림)**
1. 문항 자리 k 와 열쇠 `:cb:<k>`: 문항 id 대신 자리를 씀 — 한 등장 안에 같은 문항이 두 번 고를 일은 없으나(안 쓴 문항 먼저), 자리면 그 가정 없이도 열쇠가 겹치지 않음.
2. 되새김 명목은 실제로 쓰는 도메인 토큰 × 비율(§38.11 결정 3 그대로) — 문답 문서가 약 7 배로 늘어 EOS 만큼 도메인 토큰이 늘면 되새김 명목도 조금 늘 수 있음. 합성 시험 재료(되새김 있음)에서 되새김 문서가 하나 더 뽑힘 — 그래서 자기 시험의 켬/끔 불변 비교를 도메인 문서로 좁힘. 실 설정은 되새김 0 이라 영향 없음(아래 건조 실행 — 문서 수 같음).
3. commit 뒤 재검사는 문항 렌더 토큰이 산출에 없어 ⓖ 를 못 함 — ⓑⓔⓕ 로 대신(같은 문항이 여러 등장에 쓰이면 ⓔ 가 서로 대조). ⓖ 의 음성 대조는 실행 중 시험으로 보임(아래).

**실데이터 건조 실행(㉠ 2026-11-24 — 그림자 출력 루트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/mxcb2/shadow/output`, 진짜 output/ 에 쓰지 않음, 스크립트 같은 폴더)**: 입력 = §38.11 과 같은 꾸러미(`blend_main` 표본 `--limit 1000` + `closed_book_qa: true`, 설정 보기 `cfg_cpt` 에도 — 배선 흉내). **제품 코드 그대로 끝까지 통과**(끝 코드 0, 시작 전 검사 포함 10분 10초·최대 RSS 8.3 GB), 산출 `1affb1895e77`(그림자) — 사후 검사 전부 통과(③ 정확 구성 대조 포함).
- 켬 대 끔(진짜 표본 `2dd8eddc82e8` = 판 9 바이트) 대조(`onoff.py`): 원문 등장 14,924 = 14,924(문서·등장·종류 다중집합) · 등장마다 구간 같음 · 등장마다 `closed_book_pos` 순서로 이은 문항 id = 끔의 `qa_ids`(순서까지, 문답이 붙은 등장 3,058 모두) · 문항 쓰임 다중집합 같음 · 원문 토큰 합 같음 · `mix.domain_epochs`·`mix.qa_attach` 같음 · 문답 문서 모두 자기 원문과 같은 구간 · 원문 줄 문답 토큰 0 · 문답 문서마다 문항 하나·자리 0..n−1 이어짐.
- 문서 수: 문답 문서 3,058(MX-cb) → **21,824**(= 문항 쓰임, 7.14 배). 한 등장의 문항 수 최대 878(경찰 매뉴얼) — 이제 문서 878 개로 나뉨.
- 토큰: 끔 93,347,050 → 켬 93,367,655, 차이 **20,605 = `extra_tokens`**(문답 문서마다 EOS 1 × 21,824 − 조각 첫 문항 앞 이음 차이 1,219 — Qwen3 은 BOS 접두 없음). 문답 토큰 2,763,573 → 2,762,354(MX-cb 와 같음). 감쇠 몫 0.200040 → 0.200072, `mix.shares` 집행 규칙 모두 ok.
- `mix.closed_book`: 원문 문서 14,924 · 문답 문서 21,824 · 문항 쓰임 21,824 · `items_per_qa_doc_max` 1 · `share_of_qa_tokens` 1.0 · `share_of_all_tokens` 0.0296 · **`qa_doc_tokens` 최소 36 · p10 57 · p50 110 · p90 220 · 최대 550 · 평균 127.6** — 거대 문답 문서 없음(MX-cb 최대 165,231 → 550, **Q-cb-3 해소**). 그룹별 문답 문서: 경찰 문서 7,860 · 법령 7,630 · 행정규칙 2,638 · KCI 1,848 · 판례 1,848.
- **열린 책 재측정**(D2-0670 c6 규칙 — 정답 글 정규화 앞 40 글자가 앞쪽에 그대로 있나; `openbook2.py`·`openbook3.py`): 판정 문항 17,860(참·거짓·적극·소극 뺌 — MX-cb 와 같은 수). ⓐ **문서 마스크 기준(시퀀스 = 문서 — cpt `doc_mask = true`, §15.5 블록 대각)**: 판 9 표본 99.34% → MX-cb 19.29% → **이번 0.0%**(앞 문항의 근거 줄이 같은 문서에 없음). ⓑ 참고 — 문서 마스크를 껐을 때(cpt 점검 ⑦ 의 처리량 문턱을 넘으면 사람이 끔 — 그러면 같은 8,192 창의 다른 문서를 봄; bin 순서로 창을 잘라 표본 3,000 줄): 끔 99.38%(자 음성 대조 — 같은 문서 원문) · MX-cb 22.0% · **이번 4.79%** — 값 빈칸(70/385)·조 번호(28/221)처럼 짧은 정답 꼴에 몰림(적중 글이 어느 문서에서 왔는지는 나눠 재지 않음). 학습 순서는 cpt 가 다시 섞으므로(§38.3) 이 값은 크기 어림뿐.

**시험**(㉠ 2026-11-24 — `CUDA_VISIBLE_DEVICES= … -m 'not gpu and not network'`, 워크트리 코드 PYTHONPATH): `tools/mix/tests/test_closed_book.py` 11건 통과(고친 것: 켬/끔 불변을 문항 자리로 이어 대조·문항 하나·measure 새 칸 · ③ 음성 대조 메시지 · 새 셋: commit 뒤 문답 줄에 문항 하나 더 적기 → 「문항이 하나가 아닌」 · **실행 중** 음성 대조 둘(하위 프로세스에 sitecustomize 로 제품 함수 바꿔 끼움): MX-cb 옛 꼴(등장마다 문항 모두 한 문서) → 실패·산출 없음 · 문답 문서 본문 토큰 하나 바꿈(길이 같음 — commit 뒤 재검사로는 못 잡는 꼴) → ⓖ 실패). mix 전체: 기준(HEAD a886f89, git archive 사본) 실패·오류 38 = 이 판 38(같은 목록 — sft·rw·ps·v8·scale sft 의 기존 결함), 통과 270 → 273. 끔 골든 `test_scale_golden.test_blend_bytes_unchanged` 통과. 계약 시험(pmodel-testing contract_tools·structure·vendor·gen_vendor·types·domain_vocab·p1_close_te·recipe_cpt_wiring) 405 통과. `toolspec --check` 통과.

**독립 검증(data-engineer, ㉡ 그 보고 — 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/mxcb2/de/`)**: 7 항목 모두 PASS — 수지(93,367,655 넷 같음)·켬/끔 불변(문항 자리 순서 대조 어긋남 0)·문답 문서 21,824 전수 구조(물음·답 줄 하나씩, 본문 안 EOS 0)·**독립 렌더 자**(입력 레코드에서 따로 렌더한 글 = 산출 디코드 글, 18,850 문항 전부 바이트 같음·재토큰화 같음)·열린 책(문서 기준 0/17,860 · 끔 99.34% 로 자 음성 대조 · 창 기준 5.55% 대 무관한 창 대조 3.5%)·분포(4,096 초과 0, 최대 550). 더한 관찰(결함 아님): ① 256 토큰 이하 문서 몫 10.7% → 61.0%(토큰 몫은 문답 전체 2.98%) — cpt 문서 마스킹이 켜져 있다는 전제가 중요 ② `mix.adequacy.required_tokens.domain_text` 가 문답 문서 EOS 21,824 를 품음(이름은 「도메인 원문」 — MX-cb 부터 같은 꼴, 칸 뜻 정리는 계약 몫) ③ `multiplier_max` 동률 이름이 EOS 차이로 둘 → 하나 ④ bin 순서에서 문답 문서가 자기 원문보다 앞 56.5%(bin 순서는 학습 순서 아님 — cpt C-cb 몫).

**낡음(㉠ `pmodel status --json` 전후 — 기준 HEAD a886f89 사본 대 이 회차 사본, 둘 다 그림자 출력 루트)**: 단계 208 · 낡음 35 → 35. 차이는 두 실행 사이에 진짜 run 하나(`respgen_aihub_news_mrc` 실행 중 → 결정 대기)가 끝난 것뿐 — 이 회차와 무관. `blend_main`·`blend_pilot` 은 전후 모두 「실행 가능」(진짜 blend 산출은 표본 `2dd8eddc82e8` 하나 — 승인 산출이 아니라 낡음으로 세지 않음; 소스 지문이 바뀌어 다음 표본·본 실행의 실행 열쇠는 새 것). 배선(§38.8 「배선」 행) 전까지 켠 실행은 없음.

**계약 문안 고칠 자리(contract-designer — 이 회차는 고치지 않음)** 〔2026-11-24 반영 — 배선 회차: §38.2 ②(나)·④·⑤ · §38.4 · §38.5 ③ · §38.8 MX-cb3 을 이 절의 뜻으로 고침(옛 글은 취소선) · 레시피 `blend_main`·`blend_pilot` 에 `closed_book_qa: cpt.closed_book_qa` 배선〕: §38.2 ②(나)「그 등장에 고른 문항을 … 이은 글」→ 문항마다 문서 하나 · ④ 열쇠 `:cb` → `:cb:<k>` · ⑤ `extra_tokens` 뜻(문답 문서마다 접두 + EOS) · §38.4 줄 칸 `closed_book_pos`·measure 새 칸 둘 · §38.5 ③ 정확 구성 대조 · §38.8 시험 MX-cb3 의 뜻(「조각 원문 토큰 줄 없음」→ 정확 구성).

## 39. 구현 절 — 지시학습 섞기 거름 규칙 넷 `sq-1`(2026-11-25, tool-builder — 지시학습 원재료 감사 `docs/reviews/2026-11-25_sft-material-audit.md` §2·§6·§7 이식, 장부 D2-0691 부근)

계약 판은 올리지 않았다(`contract_version` 11 그대로 — 새 규칙은 기본값이 끔이라 끈 실행의 산출 레코드·노출 장부·실행 본문(resolved_config)·`params_hash` 가 이 회차 전 코드와 바이트 같음 ㉠). 새 선언(파라미터 넷·measure 하나·사후 검사 이름 하나·시작 전 검사 이름 하나·설정 읽기 처분 넷)은 설계 범위 안에서 더했고 ~~**contract-designer 확인 대기**다~~ → **확인함(2026-11-25 배선 회차 — §39.8)**.

### 39.1 규칙(판정자는 원천 칸 먼저 — `pmodel_mix/sftfilter.py`, 순수 함수)

| 사유(장부 `mix.sft_ledger.dropped` 열쇠) | 대상(원천 칸) | 판정 | 파라미터(기본 = 끔) · 제안 설정 키 |
|---|---|---|---|
| `excluded_task` | `meta.source` 가 표의 원천 | `task_name` 이 그 원천의 목록 안 | `excluded_tasks: {원천: [과제]}`(빈 표) · `sft.mix.excluded_tasks` |
| `foreign_script` | 다시 쓴 기록(`meta.rewrite.applied` 참) | ① 괄호 속 한자만의 병기(「영(零)」)를 지우고 ② 가나(가운뎃점 U+30FB 밖)가 있거나 ③ 당사자 표지(천간 甲乙丙丁…) 밖 한자 가운데 사용자 턴·원 정답 글(`meta.qa.answer`)에 없는 글자가 있으면 | `drop_foreign_script`(거짓) · `sft.mix.drop_foreign_script` |
| `span_answer_not_in_rationale` | 다시 쓴 기록 · `meta.task.form = span` | 마지막 줄 「답: X」 의 X 가 그 앞 근거 글에 없음(공백·문장부호·괄호·따옴표·낫표·가운뎃점을 지운 부분 문자열 — 감사 함수와 같은 기준). 근거 없이 답 줄만인 응답도 걸림 | `drop_span_answer_not_in_rationale`(거짓) · `sft.mix.drop_span_answer_not_in_rationale` |
| `addenda_question` | `meta.source` 가 목록의 원천 | 첫 사용자 질문에 `부칙`·`시행일`·`언제부터 시행` | `addenda_question_sources: [원천]`(빈 목록) · `sft.mix.addenda_question_sources` |

- 순서: 원천 제외 → 보존 v0.1 → 차단목록 → **이 넷(표 순서, 사유 하나)** → 13 어절 겹침 → 긴 응답. 넷을 켜도 앞 거름의 셈(차단·보존 measure, bm-1 셈)은 바뀌지 않는다(시험 `test_on_off_same_otherwise`).
- 매뉴얼 부칙: 법령·행정규칙 생성은 조각 표지 `metadata.doc_kind`(`law_addenda`·`admrul_addenda`)로 거르지만 **매뉴얼 조각에는 그 칸이 없다**(㉠ `police-manual-md-chunks` e32d83f78bae 14,370 조각 전부 null) — 그래서 질문 글이 판정자다(대상은 설정이 적은 원천으로 좁힘).
- 설정 오타 막기(시작 전 검사 `params.sft_filters_known`, `param_invalid`): 적은 (원천, 과제)·원천이 입력 기록에 한 건도 없으면 전체 실행을 거부한다(조용히 아무것도 거르지 않는 실행 방지). 표본 실행은 표본에 없을 수 있어 measure `mix.sft_filters.unmatched` 로만 적는다.
- measure `mix.sft_filters`: 규칙·켬·파라미터·대상(분모)·적중(앞 사유와 겹침 포함)·빠짐(= 장부)·원천/과제별 빠짐·unmatched. 끈 규칙의 대상·적중은 null(재지 않음 — 0 이 아님), 빠짐은 0.
- 사후 검사 `mix.sft_filters_residual`: 산출에 규칙 적중 기록 0 · 입력을 다시 흘려 읽어(표본이면 같은 표본) 대상·적중 = measure · 빠짐 = 장부 · 빠짐 ≤ 적중 · 원천/과제별 합 = 빠짐 · 꺼진 규칙 빠짐 0.

### 39.2 감사 함수와 다르게 정한 것(설계 범위 안의 결정 — 조율자가 장부에 올림)

외국 문자 규칙을 감사 함수(`rules_sftaudit.foreign_script` — 「응답에 가나가 있거나, 한자가 있는데 사용자 턴에 한자가 하나도 없으면」) 그대로 쓰지 않았다. 재작성 9 원천 전수(1,640,263 기록 ㉠)에서 두 기준을 함께 돌려 차이 표본을 읽은 결과:

| 원천 | 다시 쓴 기록 | 감사 기준 적중 | 이 규칙 적중 | 이 규칙에만 | 감사 기준에만 |
|---|---|---|---|---|---|
| law | 175,139 | 190 | 192 | 7 | 5 |
| precedent | 60,777 | 396 | 414 | 19 | 1 |
| aihub_admin | 32,147 | 78 | 73 | 0 | 5 |
| aihub_criminal | 35,411 | 91 | 85 | 0 | 6 |
| aihub_mrc016 | 355,651 | 1,595 | 1,771 | 286 | 110 |
| aihub_mrc151 | 353,220 | 1,212 | 1,296 | 107 | 23 |
| aihub_news_mrc | 353,743 | 730 | 821 | 93 | 2 |
| aihub_115 | 45,679 | 179 | 115 | 3 | 67 |
| aihub_019 | 11,955 | 48 | 48 | 0 | 0 |
| 합 | 1,423,722 | **4,519**(감사 보고와 같음) | **4,815** | 515 | 219 |

- 「감사 기준에만」 219 건은 읽은 표본 전부 정상 표기였다 — 가타카나 가운뎃점을 중점으로 쓴 것(「관리・감독」 141 건), 법령 괄호 병기(「영(零)」「의정(醫政)」「경과(警科)」「전보(轉補)」), 판결문 당사자 표지(「甲이 신고한…」), 원 정답에 있던 연호(「隆熙」).
- 「이 규칙에만」 515 건은 지문에 한자가 몇 자 있어 감사 기준이 통과시킨 혼입이다(「…记载되어 있다」「생活터전」「중央정부」「进行了」).
- 남은 적중 표본(원천별 14 건씩, 법률 원천 여섯 + 뉴스) 에서 정상 표기는 찾지 못했다(모두 「철道」「위원会有」「返还」「について」 꼴).
- 다시 쓰지 않은 원 응답은 대상 밖: 감사 기준을 원 응답에 쓰면 precedent 판결요지 요약 745 건·admin 23·criminal 7 이 걸린다(원문 한자). v1 의 같은 규칙(`dsm/pipeline/stages/s03_augment/_s03lib/qaval.py` `language_purity`)도 「법률 원문은 한자 병기가 정상(채택분의 22.8%)」이라 병기를 뺐다.

구간 답 규칙은 감사 기준 그대로다. 표본 36 건(세 원천 12 건씩)을 읽으니 근거에 다른 값(「25.7%」 뒤 「답: 5.8」)·답과 무관한 근거·근거 없이 답 줄만이 대부분이고, **약 3분의 1은 근거가 답과 같은 뜻을 다른 말로 쓴 것**(「부실대학을 퇴출하는 방안」 뒤 「답: 부실대학의 퇴출」 — 오탐에 가까움)이었다. 기준을 넓히는 것은 사람·감사자 판단으로 남긴다(§39.6 ①).

### 39.3 실데이터 건조 셈(㉠ 2026-11-25 — 읽기만, 레시피 `sft_main` 입력 + 교체 뒤 받을 추가 생성, 제안 설정: 제외 과제 precedent·aihub_019 의 `reference_articles`, 외국 문자·구간 답 켬, 부칙 질문 `police_manual`)

| 입력 | 기록 | 빠짐(사유 하나) | 적중(겹침 포함) |
|---|---|---|---|
| law 재작성 | 175,139 | 외국 문자 192 | 192 |
| precedent 재작성 | 121,898 | 제외 과제 35,123 · 외국 문자 239 | 제외 과제 35,123 · 외국 문자 414 |
| aihub_115 · criminal · admin 재작성 | 45,679 · 115,070 · 107,908 | 외국 문자 115 · 85 · 73 | 같음 |
| aihub_019 재작성 | 11,955 | 제외 과제 4,912 · 외국 문자 16 | 제외 과제 4,912 · 외국 문자 48 |
| aihub_mrc016 재작성 | 355,651 | 외국 문자 1,771 · 구간 답 20,675 | 외국 문자 1,771 · 구간 답 20,853 |
| aihub_mrc151 재작성 | 353,220 | 외국 문자 1,296 · 구간 답 15,813 | 외국 문자 1,296 · 구간 답 15,942 |
| aihub_news_mrc 재작성 | 353,743 | 외국 문자 821 · 구간 답 16,069 | 외국 문자 821 · 구간 답 16,142 |
| aihub_civil · 추가 생성 law·admrul·textbook·law_ext · bulk 수사 교재 | — | 0 | 0 |
| 추가 생성 manual(extra) · bulk manual | 9,914 · 6,263 | 부칙 질문 4 · 2 | 같음 |
| **합(manual 은 extra 만)** | | **97,204** = 제외 과제 40,035 + 외국 문자 4,608 + 구간 답 52,557 + 부칙 질문 4 | |

원천 제외·보존·차단에 먼저 빠지는 기록은 실제 섞기에서 이보다 조금 적게 잡힌다(그 거름은 이 셈에 넣지 않음). 섞기 끈 실행과의 차이는 장부 `in = selected + not_selected + Σ dropped` 로 맞는다.

### 39.4 호환 · 시험 · 낡음

- `[compat].commands` 에 `blend` 를 더했다(`["cpt", "count", "blend"]`, `compatible_from` 5 그대로): 이 회차는 blend 코드 길을 바꾸지 않고 소스 지문만 바뀌므로, 끝난 blend run(판 11)이 낡지 않게. sft·sft-instruct-start 는 끝난 산출이 없어(㉠ `output/mix`) 넣지 않았다 — 끈 실행도 장부 사유 칸 넷·measure 하나가 더해져 measures 바이트는 다르다.
- 끈 실행 바이트 대조(㉠ 같은 합성 입력·params 를 이 회차 전 코드(HEAD c9f79fd 사본)와 작업 코드로): records 샤드·exposure·resolved_config 같음, `params_hash` 같음, measures 는 `mix.sft_filters`(새)·`mix.sft_ledger` 사유 칸 넷(0)만 다름.
- 시험 `tools/mix/tests/test_mix_sq.py`(9 건): 순수 함수 셋 · 끈 실행 = 옛 거동 · 켠 실행 사유별 빠짐 = 적중 = measure = 장부 · 앞 거름 셈 불변 · 설정 오타 전체 거부/표본 measure · **음성 대조 둘**(끈 산출을 켠 설정으로 사후 검사 → `mix.sft_filters_residual` 「산출에 남음」 · measure 빠짐 수를 고치면 장부 대조가 잡음).
- mix 시험 전체(㉠): HEAD 사본 32 실패 + 6 오류(설정 실키 `sft.mix.police_share_extra_targets`·`police_statute_ids_*` 가 `sft_fixture.WIRING` 에 없어 config_value_mismatch — 이 회차 전부터), 작업 트리도 **같은 38 건**(새 실패 0) + 새 시험 9 통과. 그 기존 실패를 걷어 낸 진단 사본(시험 재료의 설정 보기에 세 키의 끈 값을 덮음 — 저장소 밖 사본)에서 sft 계열 시험 8 파일: 기준·작업 모두 같은 5 실패(판 9 골든 `test_sft_bytes_unchanged` 포함 — 두 쪽 산출 해시가 서로 같음, 즉 이 회차가 바꾼 바이트 없음).
- `pmodel status --json` 전후(㉠ 그림자 출력 루트 — HEAD c9f79fd 사본 대 작업 트리): 단계 211, 낡음 36 → 36(증가 0). blend_main·blend_pilot 은 「끝남(호환 — 계약 판 11 산출물…)」 으로 끝남 유지. 다른 차이 하나(respgen_law 결정 대기 → 끝남)는 두 실행 사이 진짜 출력 루트의 승인이라 이 회차와 무관.
- 계약 시험 `packages/pmodel-testing/tests/test_recipe_rw_mix_wiring.py::test_mix_config_reads_wired` 는 §39.5 배선 전까지 실패한다(처분 넷 × 두 단계 = 8 줄 「배선 없음」) — 설정 키·레시피 줄을 함께 넣으면 통과. 처분을 미리 둔 까닭: 키를 먼저 넣는 회차가 mix 소스를 다시 고치지 않게(소스 지문 변경 = 끝난 run 낡음).

### 39.5 레시피 배선(조율자·contract-designer 몫 — 이 회차는 recipes 를 고치지 않음) 〔**반영 2026-11-25** — 아래 값·넉 줄 그대로 배선, §39.8〕

설정(`recipes/police/config.yaml` 또는 `config/*.yaml`, 키 선언 cf1) — 감사 추천대로 켤 때의 값:

```yaml
sft:
  mix:
    excluded_tasks: {precedent: [reference_articles], aihub_019: [reference_articles]}
    drop_foreign_script: true
    drop_span_answer_not_in_rationale: true
    addenda_question_sources: [police_manual]
```

`recipe.yaml` 의 `sft_main`·`sft_instruct_start` 두 단계 `params_from_config` 에 같은 넉 줄:

```yaml
          excluded_tasks: sft.mix.excluded_tasks
          drop_foreign_script: sft.mix.drop_foreign_script
          drop_span_answer_not_in_rationale: sft.mix.drop_span_answer_not_in_rationale
          addenda_question_sources: sft.mix.addenda_question_sources
```

설정에 키를 넣고 레시피를 배선하지 않으면 시작 전에 `config_value_mismatch`(설정 읽기 장치 — 처분은 이미 `[config_reads.leaves]` 에 있음), 레시피만 배선하고 키가 없으면 레시피 오류다. 키가 없고 배선도 없으면 끔(옛 거동).

### 39.6 계약 물음 · 남은 일(고르지 않음)

① 〔**처분 2026-11-25 조율자: (a) 감사 기준 그대로 켬** — 1.64M 재작성 기록 가운데 약 5.3만(건조 셈 §39.3 구간 답 52,557) 빠짐. 오탐에 가까운 몫까지 잃어도 근거·답이 어긋난 응답을 학습하는 해보다 작다고 봄. (b)(c) 는 다음 재작성 판·감사 안건으로 남음〕 구간 답 규칙의 오탐에 가까운 몫(표본 약 3분의 1 — 같은 뜻 다른 말): (a) 감사 기준 그대로(지금) (b) 낱말 겹침 비율 같은 느슨한 기준을 더함 (c) 재작성 규칙 새 판에서 「답은 근거의 구절을 그대로」로 막음. ② 〔**처분 2026-11-25 — §39.8**〕 새 선언 다섯(파라미터 넷의 config 키·measure `mix.sft_filters`·사후 검사 `mix.sft_filters_residual`·시작 전 검사 `params.sft_filters_known`)의 계약 문안·types.toml 반영. ③ `sft_fixture` 의 기존 실패 38 건(배선 밖 실키 셋)은 test-engineer 몫 — 진단 사본에서 쓴 덮기(설정 보기에 세 키의 끈 값)가 한 가지 고침안. ④ 「근거 없이 답 줄만」 응답(감사 §2.1-4 — admin 해석례 39% 등)은 구간 답 꼴 밖에서는 거르지 않음 — 넓힐지 사람 판단.

### 39.7 v1 에서 가져온 것 · 버린 것(D2-0054 — v1 `dsm/pipeline/stages/s03_augment/_s03lib/qaval.py` `language_purity` ㉠ 직접 읽음)

- 가져온 것: 외국 문자 검사는 모델을 부르지 않는 규칙 검사 · 「한글(漢字)」 괄호 병기는 원문의 정상 표기라 검사에서 뺌(v1 실측: 한자를 담은 채택분의 22.8% 가 병기).
- 버린 것: 간체자 목록 축(v1 은 「几条对会…」 같은 간체 글자만 막음) — 우리 재작성 혼입은 「道」「別/别」「会有」처럼 번체·간체 공통 글자가 많아 목록으로는 놓친다. 대신 「사용자 턴·원 정답에 없는 한자」 글자 단위로. 기록 JSON 전체를 훑던 방식도 버리고 응답 글만 본다.

### 39.8 배선 회차(2026-11-25, contract-designer — 원재료 감사 D2-0692 추천값 · §39.5 그대로)

- **설정**: `recipes/police/config/sft.yaml` 의 `sft.mix` 에 키 넷(§39.5 값 그대로 — 구간 답 규칙은 §39.6 ① 처분대로 켬). cf1 선언: `NEW_KEYS_SINCE_BASE`·`READ_NEW_KEYS` 에 넷(`excluded_tasks` 는 잎 전부 한 키). 배선 전 설정은 `work/sq1-wire/config-backup-before/`.
- **레시피**: `sft_main`·`sft_instruct_start` 의 `params_from_config` 에 넉 줄(같은 자리 — `general_source_caps` 바로 뒤). 두 단계 입력에 precedent·019 재작성과 매뉴얼 대량 생성이 모두 있음(㉠ recipe.yaml) — 오타 막기 검사가 걸리지 않음.
- **과제 이름 확인**(㉠ 재작성 산출 레코드 `task_name` 직접 셈): precedent v2(919b79d8836c) `reference_articles` 35,123 · aihub_019(cc52c6ab39aa) `reference_articles` 4,912 — §39.3 의 제외 과제 셈과 같음, 설정 값 그대로. 매뉴얼 생성의 `meta.source` = `police_manual`(㉠).
- **새 선언 다섯의 문안 확인**(§39.6 ②): 파라미터 넷(tool.toml `[parameters]`)·measure `mix.sft_filters`(tool.toml 줄 주석 = meaning.py 사본)·사후 검사 `mix.sft_filters_residual`(mixed_sft 산출 postcheck)·시작 전 검사 `params.sft_filters_known`(param_invalid — 메시지에 설정 키 이름과 고칠 일)·설정 읽기 처분 넷 — §39.1 과 이름·뜻이 맞음. types.toml 은 고치지 않음: 생산자 고유 사후 검사는 tool.toml 에만 두는 선례(§35 `mix.bench_overlap_residual`)와 같고, 하류(sft)가 요구하는 것이 아님. **도구 쪽 문구 둘(tool-builder 다음 회차 — 소스 지문에 드는 파일이라 이 회차는 손대지 않음)**: ① 파라미터 doc 의 「제안 config」 → 실키가 되었으니 「config」 ② `drop_foreign_script` doc 의 판정 요약이 §39.1(괄호 병기 지움·천간 표지 제외·원 정답 글에 있는 한자 허용)보다 짧음.
- **시험**(㉠): 계약 `test_recipe_rw_mix_wiring.py` 32 통과(`test_mix_config_reads_wired` 포함 — 「배선 없음」 8 줄 해소), cf1 3 통과, 관련 계약 묶음(p1_close_te·contract_structure/types·dialect 둘·domain_vocab·p0_contract·레시피 배선 시험 여섯·pmodel-core test_config_spec) 314 통과. **mix 도구 시험**: HEAD 사본 32 실패 + 6 오류 → 배선 뒤 39 실패 + 9 오류(**새 10 건** — test_mix_sq 넷·test_mix_ps 넷·test_mix_ov 둘). 원인 하나: 시험 재료 `tests/sft_fixture.py` 의 `WIRING` 이 새 실키 넷을 넘기지 않아 `config_value_mismatch`(§39.6 ③ 과 같은 종류) — 고침은 test-engineer 몫(`WIRING` 에 네 줄).
- **낡음**: sft 섞기 끝난 산출 없음(㉠ `output/mix` — blend·compare·census 만). `pmodel status --json` 전후(㉠ HEAD 3c880bb 사본 대 작업 트리, 같은 출력 루트): 단계 211 → 211, 낡음 36 → 36(**증가 0**), 단계별 상태 차이 0. 두 혼합 단계는 전후 모두 「막힘」(precedent 재작성 승인 판 없음 — 조건부 승인 대기, D2-0692).

## 40. 구현 절 — 회차 EX3 + EG4: 기출꼴 문항 받기(2026-11-26, tool-builder — trainset.md §22.11·§22.25 EX3 · examgen.md §12 EG4, 장부 D2-0695 [가][라] · D2-0701 ④ · D2-0703)

계약 판은 올리지 않았다(`contract_version` 11 그대로 — 규칙판·생성판 입력이 없으면 계획·산출 레코드가 이 회차 전과 같고, sft 의 measures 에 `mix.exam`(applied false · 셈 칸 null)이 한 칸 더해짐. sft·sft-instruct-start 는 끝난 산출이 없음 ㉠ `output/mix`). `[compat].commands` 는 그대로(`cpt`·`count`·`blend` — blend 코드 길 불변).

### 40.1 구현한 것

| # | 곳 | 무엇 |
|---|---|---|
| ① | `typechecks.IS_A` | `exam_sft_jsonl: sft_jsonl`(EX3) · `exam_gen_sft_jsonl: synthetic_sft_jsonl`(EG4) — types.toml is_a 전부와 같음(시험 `test_mix_v8`·`test_mix_ex`) |
| ② | 응답 꼴 면제 | 상수 `FORMED_TYPES_V1 = (exam_sft_jsonl, exam_gen_sft_jsonl)` = types.toml 에서 requires(상속 포함)에 `response.answer_line_gold` 를 가진 타입(시험이 types.toml 을 읽어 대조). 입력 타입이 그 하위면 `inputs.response_form` 셈에서 뺌 — **타입 선언에만** 걸림(같은 기록을 `sft_jsonl` 로 넣으면 `response_form_unmet`, 음성 대조 ㉠) |
| ③ | 생산자 기록값 대조 짝 | 입력 타입이 `EXTRA_SHARE_TYPES_V1`(위 두 타입)이면 생산자 resolved_config 의 `share_tags_known` 을 **덧붙임 목록** `sft.mix.police_share_extra_targets` 과 대조(trainset exam·exam_gen 의 그 파라미터가 이 키를 읽음 — trainset.md §22.11). 다른 입력은 옛 짝(기존 목록 `sft.mix.police_share_targets`) 그대로 |
| ④ | 경찰 몫 판정 [가] | 코드 없음 — 기록 몫 이름 `exam_style` ∩ (기존 ∪ 덧붙임 목록). ③ 의 대조가 「생산자가 `exam_style` 을 쓴다 ⇒ 덧붙임 목록에 있다」를 닫음 |
| ⑤ | 규칙판 먼저 [라] — 규칙 `exam-first-1` | `Rec.exam`(human 역할 · ② 의 타입) → `plan` 의 경찰 단계 차례 = 규칙판 → 다른 경찰 사람 저작 → 경찰 생성, 도메인 단계 = 규칙판 → 다른 사람 저작 → 생성. 규칙판이 없으면 옛 목록 그대로(바이트 불변). 앞 거름을 통과한 규칙판(eligible)이 다 못 들어가면 시작 전 `inputs.shares_feasible`·`share_unmet`(새 이름 없음 — 회복 글: 도메인 몫 건수 · 총 건수 또는 규칙판 양은 사람 값) |
| ⑥ | measure `mix.exam` | {rule, applied, inputs, input_records, eligible, dropped{사유}, output_records, output_unique, police_human_other_unique} — 규칙판 입력이 없으면 applied false · 셈 칸 null. 사후 검사 `mix.shares_recount` 가 산출에서 규칙판 기록 수·고유 수를 다시 세고 `output_unique = eligible` 을 확인 |
| ⑦ | 생성판 [D2-0701 ④] | 코드 없음 — generated 역할 · 생성분 상한(`generated_in_domain`) 안 · 경찰 생성분 차례(해시 순). 응답 꼴 검사는 원래 human 만 |
| ⑧ | 문서 단위 계보(EG4) | 상수 `DOC_LINEAGE_TYPES_V1 = (exam_gen_sft_jsonl,)` — types.toml 주석이 `gen.chunk_sha256` = 원문 문서 **학습 뷰** 글 sha 로 정한 생성 타입(casegen 은 아래 §40.2 ④). 이 타입 입력은 `gen.unit_lineage` 를 조각 대신 **원문 문서 학습 뷰 글 sha256** 과 대조: `gen.unit_id` 가 「<문서 id>#<시작>-<끝>」(닻 열쇠)이면 앞, 아니면 그대로를 문서 id 로, 생산자의 정제 parent(clean_text_jsonl)를 `prepview.documents(train=True)` — 생산자 parent `marks` 가 그 정제를 덮으면 그 표시 겹으로 — 읽어 글 sha256(필요할 때 입력마다 한 번). trainset `exam_pool` 의 `meta.doc_sha256`(같은 뷰 — `prepview` 는 trainset·mix 사본 바이트 같음 ㉠ diff)을 examgen 이 옮긴 값과 같은 뜻. 다른 생성 타입(sftgen 등)은 옛 조각 대조 그대로 |
| ⑨ | 13 어절·보존 대조 | 코드 없음 — 원천 지식 예외의 말뭉치는 생산자의 text 계열 parent(규칙판·생성판 모두 `clean`)라 원문 문서가 이미 들어감(`source_corpora`). 보존 대조(`split.no_registered_units`·`gen_no_held_out`)는 `meta.source_doc_id`·`unit_key`(정답 보기 출처) — 네 보기 출처 전부는 생산자 `exam.origins_unregistered` 가 봄 |
| ⑩ | 파라미터 문구(§39.8 넘김 둘) | sq-1 넷의 「제안 config」 → 「config」 · `drop_foreign_script` 설명을 §39.1 판정(괄호 병기 지움 · 천간 표지 제외 · 원 정답 글의 한자 허용)대로. tool.toml `[parameters]` 는 `toolspec --write` 생성물 |
| ⑪ | 시험 재료(D2-0696 남은 일) | `tests/sft_fixture.py` 의 `WIRING` 에 실키 일곱(`police_share_extra`·`police_statute_ids_path`·`_sha256`·sq-1 넷) + 설정 보기 덮기(`SFT_VALUES`)에 끈 값 — 저장소 config 의 켠 값이 옛 시험을 흔들지 않게(켜는 시험은 over 로) |

### 40.2 설계 범위 안의 결정(장부 「설계 범위 안의 결정」 후보 — 조율자가 올림)

1. **면제·대조는 is_a 하위까지**(타입 이름 같음이 아니라): requires 는 하위로 상속되므로 같은 뜻.
2. **규칙판 「전부」를 시작 전 거부로 지킴**: 도메인 몫이 규칙판보다 작으면 조용히 일부만 넣지 않고 멈춤 — 양은 사람 값(총 건수·`trainset.exam.max_items`).
3. **규칙판이 비경찰로 판정돼도 먼저 넣음**(경찰·도메인 두 단계 모두 규칙판 먼저): ③ 의 대조가 덧붙임 목록을 강제하므로 실제로는 늘 경찰.
4. **문서 단위 계보에서 marks 가 정제를 덮지 않으면 표시 없는 뷰**(trainset 은 그 경우 시작 전에 막으므로 실산출에서는 생기지 않음). **casegen(`case_sft_jsonl`)은 문서 단위 갈래에 넣지 않음** — 그 `gen.chunk_sha256` 은 자기 판결 뷰(`cgtypes.JudgmentView` 글 — prepview 학습 뷰 아님 ㉠ 코드)라 이 갈래로 대조하면 실산출이 모두 걸림. 학습 밖(D2-0634)이라 옛 조각 대조 그대로(받으면 지금처럼 `gen.unit_lineage` 로 막힘) — casegen 을 학습에 넣게 되면 (a) casegen 이 prepview 학습 뷰 sha 를 적거나 (b) mix 가 판결 뷰를 다시 짓는 갈래를 더함(고르지 않음).

### 40.3 시험 · 호환(㉠ 2026-11-26)

- 새 시험 `tools/mix/tests/test_mix_ex.py`(7 건, 7.6 초): 사본 셋 ↔ types.toml · 응답 꼴 면제/음성 대조(sft_jsonl 로 받은 같은 기록 10 건 → `response_form_unmet`) · 규칙판 전부 들어감(10/10, 경찰) · `plan` 단위 — 순서 열쇠가 늦은 규칙판 10 이 전부(표시를 끄면 0 — 음성 대조) · 규칙판 80 > 도메인 몫 70 → `share_unmet` · 덧붙임 목록에 `exam_style` 이 없으면 `producer_config_mismatch`(기존 목록과는 대조하지 않음) · 생성판 문서 단위 계보 통과 / 원문 그대로 sha(학습 뷰와 한 문서만 다름) → `gen.unit_lineage` 1 건(음성 대조).
- mix 시험 전체·`pmodel status --json` 전후는 아래 보고(§40.4).

### 40.4 시험 수 · 실측 · 낡음

- **mix 시험 전체**(㉠ — 기준 = HEAD 2180740 사본 트리(`git archive`)를 따로 풀어 같은 명령): 기준 **40 실패 + 9 오류** → 작업 트리 **5 실패 + 0 오류**(새 시험 7 포함 통과 327 − 기준 271). 남은 5 는 모두 기준에서도 실패하던 시험이고, 시험 재료 고침(WIRING) 사본을 HEAD 코드로 돌려도 **같은 5 가 같게** 실패(골든 `test_sft_bytes_unchanged` 의 산출 해시 records `47b8cae3…`·exposure `aa925e49…` 가 기준·작업 같음 — 이 회차가 규칙판 없는 산출 바이트를 바꾸지 않음): `test_instruct_start_runs_with_its_own_keys`(판 번호 9 기대 — 지금 11) · `test_end_to_end_shares_and_ledger`(장부 사유 칸 — sq-1·bench_overlap 칸 없던 때 기대값) · `test_repeats_within_cap`·`test_magpie_ko_cap_from_repo_config`(저장소 config 의 일반 몫 원천 상한에 017 뉴스 독해 0.1 이 더해짐 — §35) · `test_scale_golden::test_sft_bytes_unchanged`(옛 판 골든). **test-engineer 몫**(기대값 갱신).
- **문서 단위 계보 실측**(㉠ 승인 판례 정제 202ba460530d + 승인 표시 겹 9cb2b5758314, 읽기만): 학습 뷰 121,708 문서 sha 를 51 초 · 최대 RSS 3.9 GB 로 셈(입력 하나에 한 번 — 생성판 입력에만).
- **낡음**(㉠ 그림자 출력 루트 — 진짜 output 의 도구 폴더 링크 + `_registry`·`_index` 사본, API 키 없는 빈 env): mix 를 도구로 쓰는 단계 일곱(`blend_main`·`blend_pilot`·`compare_mix`·`token_census`·`sft_main`·`sft_instruct_start`·`tiny_mix`)을 `pmodel status --json --stage <단계>` 로 기준(HEAD 사본)·작업 트리 둘 다 — **일곱 모두 상태·까닭 같음**(blend 둘 「끝남(호환 — 계약 판 11 산출물…)」 유지, compare·census 끝남(호환 판 5), sft 둘 실행 가능, tiny 건너뜀). 다른 단계는 mix 소스 지문에 걸리지 않음(산출 content_id 로만 잇기). 전체 `pmodel status --json` 은 두 트리 모두 50 분 넘게 계산만 하고(파일 읽기 없음 — 같은 시각 다른 작업 트리의 진짜 루트 status 도 40 분+) 끝나지 않아 멈춤 — spine 쪽 확인 거리.

### 40.5 v1 에서 가져온 것 · 버린 것(D2-0054)

가져온 것 없음 — v1(`/DATA/dsm`)에 서술문 고르기 문항을 혼합에 넣는 경로·응답 꼴 면제·문서 단위 생성 계보가 없음(trainset.md §22.16·§22.26 과 같은 확인). 버린 것 없음.

> 〔2026-11-26 배선 회차 EX-w·EG-w 반영(contract-designer — trainset.md §22.29)〕 `sft.mix.police_share_extra_targets` += `exam_style` · `sft_main`·`sft_instruct_start` 의 `human` += 규칙판 둘(`precedent-exam`·`law-exam`) · `generated` += 생성판 넷(`<원천>-exam-gen`) · `sft.mix.domain_sources` = 기출꼴 원천 넷 + 섞기 입력의 나머지 도메인 원천(넷만이면 `source_not_in_list` — 조율자 확인 요청). 도메인 몫 > 규칙판 건수는 S_C(총 `sft.instruct_start.max_records`) 에서 분명하고, S 는 총 건수 null 이라 최대 보고에서 확인.

## 41. 지시학습 첫 Gemma 실험 배선 — 혼합 S·S_C 입력 · 잠정 일반 몫 규칙 · 총 건수 절차(2026-11-29 — contract-designer 회차 SFT-contract · 감사 D2-0825 · 사람 결정 D2-0826 ①②④ · 레시피·설정은 이 회차 커밋, 도구 고침은 §41.3·§41.5 — 구현 회차 B · 시험 고침 §41.6 — test-engineer)

수치 출처: ㉠ 이 회차가 셈(`output/` 별칭·`records/*.jsonl.zst` 줄 수) · ㉡ 장부.

### 41.1 S·S_C 입력 고침(레시피 `sft_main`·`sft_instruct_start` — 두 단계 같은 입력 그대로, §31.4 ②)

- **뺌(보류 다섯)**: 판례 규칙판 `trainset/precedent-exam`(꼴 모두 표본 80 미만 — 관문 산출 없음 ㉡ D2-0825) · 기출꼴 생성판 넷 `trainset/{law, precedent, police-textbook-md, police-manual-md}-exam-gen`(사람 결정 D2-0818 ⓛ 「이번 판 보류」 · 승인 산출 0 ㉠). 승인 산출 없는 참조가 하나라도 있으면 단계 전체가 「막힘」이라 혼합이 시작조차 못 했다. 레시피에 주석 줄로 남김 — **다시 넣는 길**: 관문을 지나 승인되면 그 줄만 되살리고 레시피 시험 `test_recipe_exam_wiring` 의 `HELD_EXAM` 에서 뺌(S·S_C 함께). 규칙판(법령) `trainset/law-exam`(승인 907 ㉡ D2-0818)은 그대로 — 경찰 몫 맨 앞(`exam-first-1`).
- **추가 생성 1.8만(사람 결정 D2-0826 ②)**: 교체 규칙 D2-0631 그대로 — 법령·행정규칙·매뉴얼·교재는 `sftgen-bulk-*` → `sftgen-extra-*`(추가 생성 run 이 지난 대량 장부를 이어 받아 그 자리를 포함 — 함께 넣으면 `inputs.ids_disjoint` 가 시작 전에 막음) · 소관 밖 법령 `sftgen-extra-law-ext` 더함 · 수사 교재는 추가 생성이 없어 `sftgen-bulk-investigation-textbook` 그대로. ㉠ 승인 기록 수: extra 법령 758 · 행정규칙 483 · 매뉴얼 9,914 · 교재 2,281 · 소관 밖 법령 4,215(합 17,651 — 장부 수와 같음) · 수사 교재 bulk 44 · (빠지는 옛 bulk 넷 424 · 270 · 6,263 · 1,333). 소관 밖 법령 기록의 원천 칸 = `law` ㉠(도메인 닫힌 목록 안). 〔재시작 회차 2026-11-30 ㉠ id 대조〕 bulk 기록이 extra 에 든 수: 법령 424/424 · 행정규칙 270/270 · 교재 1,333/1,333 · **매뉴얼 6,243/6,263 — 20 건은 extra 에 없어 이번 혼합에서 빠짐**(추가 생성 run 이 그 자리를 다시 내지 않은 까닭은 미확인 — 첫 혼합 산출 확인(권고 9) 때 data-engineer 가 sftgen 장부로 확인 · 몫 영향 0.3% 안이라 배선은 그대로).
- 그 밖 입력(재작성 아홉 · 민사 · 차단 · 겹침 대조 · 토크나이저)은 그대로.

### 41.2 첫 실험 한정 잠정 일반 몫 규칙(사람 결정 D2-0826 ④ — 「일반·안전 변환 전 잠정 완화, 변환 뒤 원 규칙 복귀」)

- **왜 막혔나 ㉠(코드)**: 일반 몫은 일반 닫힌 목록(`sft.general_sources`) 원천으로만 채운다(`plan` — 안전 → 일반 → 도메인). 지금 승인된 일반 원천 기록은 017 뉴스 독해(재작성) 하나뿐이고(일반 다섯·안전 둘 변환 `trainset general` 은 이 결정 때 미구현 ㉡ D2-0825 — 〔2026-11-30〕 도구 구현 끝 D2-0835 · 레시피 단계 배선(원천 여섯, Nemotron 은 관문 판정 뒤) · 혼합 입력은 아직 아님 — 아래 「복귀」) 017 은 일반 몫의 0.10 이하(`general_source_caps.aihub_news_mrc` — D2-0654 ⑥)라 일반 몫이 0 이 된다 → 어떤 총 건수에서도 `share_unmet`(일반 0.30 · 안전 0.03 목표).
- **값(설정 — 이 회차 커밋, 세 줄이 함께 움직임)**: `sft.general_ratio` 0.3 → **0.10** · `sft.general_safety` 0.03 → **0.0** · `sft.mix.general_source_caps.aihub_news_mrc` 0.10 → **1.0**. 뜻: 일반 몫 10% 를 017 이 다 채우고 · 안전 몫 0(혼합은 안전 0 이면 거절 몫 판정을 건너뜀 — `shares_of` 그대로) · 경찰 ≥ 0.60(그대로) · 경찰 밖 도메인(민사 · 기존 QA 변환 · 경찰 밖 생성)이 0.30 까지(원 규칙 D2-0608 에서는 따라 나오는 0.10). 「017·민사·기존 QA 로 채움」(D2-0826 ④ 문구)을 이 꼴로 집행한다 — 민사·기존 QA 는 도메인 목록 그대로이고 그 몫이 늘어나는 것.
- **고른 까닭**: ⓐ 0.10 은 S_C 일반 몫(D2-0625)과 같은 기존 사람 값 ⓑ 일반 30% 를 017 한 과제(뉴스 독해)로 채우는 길(일반 0.3 유지 + 017 상한 1.0)보다 과제가 고르게 남고 도메인 쪽이 커짐(도메인 이득 우선) ⓒ 민사·기존 QA 를 일반 목록으로 옮기는 길은 목록 겹침 금지(`inputs.sources_assigned`)로 도메인 목록에서 빼야 해 경찰 밖 도메인과 일반의 뜻이 섞임 — 버림. ⓓ 새 키로 돌리는 길(예: 첫 실험 전용 잎)은 혼합의 설정 읽기 대조(§19.3 — 읽는 잎의 값 = 받은 파라미터)가 막아 도구 변경이 필요 — 같은 키의 값만 바꿈.
- **영향**: 세 키는 S_C(`sft-instruct-start`)도 읽는다 — S_C 일반 0.10(`instruct_start_general_ratio` 그대로)이 017 로 채워지고 안전 0. C 갈래는 첫 실험 밖이라 실행 영향 없음. 도메인 상한들(`generated_share_max`·`domain_reading_max`·`admin_doc_reading_max`)의 분모 = 도메인 몫이라 0.70N → 0.90N 으로 커짐(상한 비율 그대로).
- **복귀**: 일반·안전 변환(trainset general)이 승인되면 세 값을 원 값(0.3 · 0.03 · 0.10)으로 한 커밋에 되돌림 + cf1 선언(`CHANGED_VALUES_SINCE_BASE`)에서 `sft.general_ratio`·`sft.general_safety` 두 줄을 뺌 + 일반·안전 변환 산출을 섞기 입력에 배선(〔2026-11-30〕 `sft_main`·`sft_instruct_start` 의 `human` 에 주석 줄 일곱이 준비됨 — 되살림. 생산 단계 `trainset_general_<원천>` 여섯은 레시피에 있음, Nemotron 과 검수 시트는 관문 판정 파일 뒤 — trainset.md §21.11). 레시피 시험 `test_recipe_tbw_wiring::p_cfg` 가 셋이 원 규칙 또는 잠정 규칙 가운데 하나로만 있게 지킴(하나만 바뀌면 실패).

### 41.3 총 건수(사람 결정 D2-0826 ① — 섞기가 보고하는 「반복 없는 최대」) · null 보고에 두 수(구현 회차 B)

- **절차(설정 `mix.sft_total_records` 주석에도)**: ⓐ 조율자가 `pmodel run sft_main`(null 이라 산출 없이 최대·재료 표를 알리고 끝 코드 2) ⓑ 보고의 「반복 없이」 최대를 `mix.sft_total_records` 에 적는 커밋(cf1 `CHANGED_VALUES_SINCE_BASE` 에 `mix.sft_total_records` 를 같은 커밋에 더함) ⓒ 다시 돌림 → 승인.
- **틈 ㉠(코드 ↔ 결정 문구)**: 설정 주석·결정(D2-0522 Q2-176 ① (가) · D2-0826 ①)은 「반복 없이 모든 몫을 지키는 최대」인데 `capacity` 는 반복 상한(`sft_max_repeats` 2)까지 허용한 최대를 센다(`hi = 쓸 수 있는 기록 × 반복 상한` — 문구 「반복 상한 2 로 모든 몫을 지키는 최대」). 둘은 다른 수다(반복 허용 쪽이 클 수 있음).
- **고침(회차 B — 보고 글만, 산출 바이트·실행 열쇠 불변)**: null 길의 `param_value_missing` 문구에 **두 수**를 함께 — 「반복 없이 모든 몫을 지키는 최대 = X(그 위에서 먼저 모자라는 규칙 …) · 반복 상한 N 까지 = Y(…)」. X = 같은 `capacity` 를 반복 상한 1 로(`p.model_copy(update={"sft_max_repeats": 1})`). 시험: 재료 하나에서 X ≤ Y · 문구에 두 수 · 반복 1 이면 X = Y. ~~그 전까지 ⓐ 는 `config.local.yaml` 에 `mix.sft_max_repeats: 1` 을 잠시 적고 돌림~~ 〔2026-11-30 — 회차 B 구현(D2-0838)으로 이 임시 길은 쓰지 않음 — 보고가 두 수를 함께 냄〕.
- X 로 적은 총 건수에서는 반복 상한 2 여도 반복이 거의 들지 않는다 ㉠(코드): `plan` 은 반복 번호 0 의 모든 갈래를 먼저 채우고 목표에 이르면 멈춘다. 다만 반복 1 의 「됨」 판정은 총 건수 허용(`share_tolerance.budget_rel` 2%) 안의 모자람을 받아 주므로, 반복 2 에서는 그 모자람(많아야 총 건수의 2%)만큼 반복이 채워질 수 있다 — 실현 반복 수는 산출 measure 로 보임.

### 41.4 낡음 · 영향

- 산출 없음 ㉠(`output/mix` 에 지시학습 혼합 없음) → 입력·설정 값이 바뀌어도 낡음 0. blend(사전학습 섞기)는 이 키들을 읽지 않음.
- 영향받는 도구: mix(§41.3 보고 글 · §41.5 measure·사후 다시 셈 — 회차 B) · 그 밖 도구 변경 없음. 시험 고침(§41.6)은 test-engineer.

### 41.5 출처별 수지 대사 `mix.sft_balance`(1차 재점검 권고 5 · 구현 회차 B · 보고 — 문턱 없음)

수치 출처: ㉡ `work/v1-failure/REPORT-recheck.md` 「1차 지시학습 원 기록에서 보강한 발견」(1차: 닫힌책 원재료 9,868 행을 보기 회전 4 벌로 39,472 행 — 29,604 행이 재노출 · 전체 87,472 행 가운데 고유 원재료 상한 57,868 · 일반 몫 행 기준 9.15% · 회전 전후 MMLU-Pro 71.85→71.73% 로 개선 증거 없음).

- **왜**: 지금 measures(`mix.shares` — 행 몫 · `mix.sft_ledger` — 전체 들어옴/거름 · `mix.exposure` — 노출 열쇠별 횟수 · `mix.evidence_tokens` — 전체 응답 토큰)로는 **원천마다** 「몇 건이 들어와 몇 건이 고유하게 들어갔고 몇 행이 반복 사본인지, 응답 토큰으로는 몇 몫인지」를 한자리에서 못 본다 ㉠(`sftmix.py` measure 목록). D2-0826 의 세 변화(반복 없는 최대 · 추가 생성 1.8만 · 잠정 일반 몫)가 실제로 어떻게 실현됐는지 이 표가 보인다.
- **measure `mix.sft_balance`(새)** — 줄 = 원천(`meta.source`), 줄마다 그 원천의 갈래(`safety`·`general`·`domain`)와 경찰 여부:
  - `in`(입력 기록 수) · `dropped`(거름 사유별 — `mix.sft_ledger.dropped` 와 같은 사유 이름 · 몫 밖으로 남은 것 `not_picked` 따로) · `eligible`(거름 뒤) · `picked_unique`(산출에 한 번 이상 든 입력 기록 수) · `rows`(산출 행 — 반복 사본 포함) · `repeat_rows`(= `rows` − `picked_unique`) · `exposure_keys`(산출 행의 `meta.exposure_key` 고유 수 — 원재료 축: 같은 원재료의 재작성·보기 회전은 같은 열쇠라 하나로 셈) · `exposure_max`(한 열쇠의 최다 행).
  - **경찰 여부 칸 `police`(〔2026-11-30 감사 SM13 — 구현 결정 ⓑ(§41.7)를 문안으로〕 값 꼴 셋)**: 경찰 판정은 **기록 단위**다(`police_of` — 기록의 몫 이름 `task.share_tags` ∩ 경찰 몫 목록, 또는 출제 법령 가상 몫 §33). 그래서 원천 하나 안에서 갈릴 수 있다(㉡ §41.7 — `law` 원천이 그 꼴: 출제 법령 기록만 경찰). 값 = 그 원천의 **입력 기록 전부**(`in` — 거름 전) 기준으로 모두 경찰이면 `true` · 하나도 아니면 `false` · 섞이면 문자열 `"mixed"` · 입력 기록이 없으면 `null`. 이 칸은 **분류 표시**이지 수가 아니다 — 불리언으로 읽으면 `"mixed"` 가 참으로 셈해지므로 소비자(확인 스크립트·표시 표)는 세 값을 갈라 읽는다. 경찰 정량은 **`police_rows`**(그 원천의 산출 행 가운데 경찰 기록 행 — 반복 사본 포함)를 쓴다: `police = true` 이면 `police_rows = rows` · `false` 이면 0 · `"mixed"` 이면 0 ≤ `police_rows` ≤ `rows`(모집단이 달라 — 입력 전부 대 산출 행 — 「섞임」 원천의 산출 행이 우연히 한쪽뿐일 수 있음). `by_bucket` 의 police/nonpolice 가름도 기록 단위 판정을 따른다(원천 칸 `police` 가 아님).
  - `response_tokens: {sum, p50, p90, max}` — 섞기 토크나이저(입력 `tokenizer` — 이름을 measure 머리 `tokenizer_line` 에 적음. 학습 토크나이저로 본 길이는 sft 점검 `plan.json by_source` — sft.md §42.19). **뜻(〔2026-11-30 감사 SM12〕)**: 산출 행마다 **마지막 assistant 글만**(특수 토큰 없이 — `mix.evidence_tokens` 정의 승계 · 행 기준·반복 포함). sft 점검 `plan.json by_source.*.response_tokens` 는 같은 이름이지만 **손실 토큰 전부**(모든 assistant 턴 + 턴 끝 토큰 · 학습 토크나이저 · 표집 뒤 기록)라 다턴 기록에서는 이쪽이 작게 나온다 — 두 표를 같은 뜻으로 읽지 않는다. 지금 입력(첫 실험 혼합 S)은 단턴이라 앞 턴 차이는 0. 일반 다턴 자료(045·oasst2 변환)를 섞기 전에 한 뜻으로 맞추거나 이름을 가르는 일은 조율자·사람 결정 사항(sft.md §42.19 「뜻」 줄).
  - 몫 세 가지: `share_rows` · `share_unique`(분모 = Σ`picked_unique`) · `share_response_tokens`(분모 = Σ`response_tokens.sum`).
  - 머리 줄 `by_bucket`: 갈래(안전·일반·도메인) × 경찰/경찰 밖 합 — 같은 세 몫. 「일반 몫」을 행·고유·응답 토큰 셋으로 함께 보인다(1차 교훈 — 행 몫만으로는 노출과 학습량이 가려짐).
- **대사 등식(사후 다시 셈 `mix.balance_recount` — 기존 `mix.shares_recount` 와 같은 자리)**: ⓐ Σ`rows` = 총 건수 ⓑ 원천마다 `in` = `eligible` + Σ`dropped` ⓒ `eligible` = `picked_unique` + `not_picked` ⓓ `rows` = `picked_unique` + `repeat_rows` ⓔ 산출을 다시 읽어 센 `rows`·`picked_unique`·`exposure_keys`·`response_tokens.sum` = measure. 하나라도 어기면 사후 검사 실패(산출 없음 — 셈 회귀).
- 문턱·판정 없음(보고) — 사람 기준이 없는 자리라 새 값을 만들지 않는다. 첫 혼합 산출 뒤 data-engineer 확인(권고 9)의 재료.
- 산출 영향: 혼합 레코드 바이트 불변 · `measures.json` 이 바뀜(끝난 지시학습 혼합 없음 ㉠ — 낡음 0). blend·cpt 섞기 measure 는 그대로.

### 41.6 혼합 시험 실패 셋 — 원인 확인(1차 재점검 권고 5 끝 문장 · ㉠ 2026-11-30 `tools/mix/tests/test_sft_mix.py` 실행 — 고침은 test-engineer)

| 시험 | 지금 | 원인 ㉠ | 고칠 것 |
|---|---|---|---|
| `test_end_to_end_shares_and_ledger` | 실패 | 기대 거름 사전에 섞기 거름 넷 sq-1(§39)·벤치 겹침 ov-1(§35)이 더한 0 건 사유 다섯(`addenda_question`·`bench_overlap`·`excluded_task`·`foreign_script`·`span_answer_not_in_rationale`)이 없음 — 코드는 맞고 시험 기대값이 낡음 | 기대 사전에 다섯 사유를 0 으로 더함(0 건 사유도 칸이 있는 것이 계약 — 없음 ≠ 0) |
| `test_magpie_ko_cap_from_repo_config` | 실패 | 저장소 `sft.mix.general_source_caps` 를 `{hf_magpie_ko_reasoning: 0.5}` 와 **통째 같음**으로 단언 — D2-0654 ⑥ 으로 017 칸이 더해진 뒤부터 실패(원 값 0.10 이든 잠정 값 1.0 이든) | Magpie 칸만 단언(017 칸은 레시피 시험 `test_recipe_tbw_wiring::p_cfg` 가 세 값 묶음으로 지킴) |
| `test_repeats_within_cap` | **지금은 통과** | 시험 설정 `sft_fixture.SFT_VALUES` 가 `general_ratio`·`general_safety` 는 고정하지만 `general_source_caps` 는 저장소 값을 새어 받음 → 원 값(017 ≤ 0.10)이면 일반 몫 미달로 `share_unmet`(일반 45/54 · 191/200 ㉠ 이 회차가 같은 시험을 원 값으로 다시 돌려 재현) · 지금 잠정 값(1.0 — §41.2)이면 통과 → **설정 복귀 때 다시 깨짐** | `SFT_VALUES` 에 `sft.mix.general_source_caps` 를 고정(시험이 저장소 사람 값에 흔들리지 않게 — 017 상한 시험은 따로 `over` 로) |

- 같은 회차에 함께 돌린 이웃 시험에서 하나 더 ㉠: `test_mix_rw.py::test_instruct_start_runs_with_its_own_keys` 가 산출 `resolved_config` 의 `contract_version == 9` 를 단언하는데 지금 도구 판은 11 — 기대값 낡음(설정 값 변경과 무관 — 같은 시험의 몫 단언은 통과). 고칠 것: 판 숫자를 도구 상수(`tool.toml contract_version`)에서 읽어 대조. `test_mix_ov.py` 는 통과.
- 셋 다 도구 코드 결함이 아니다(혼합 계약 그대로). 「같은 계약으로 재시험」(권고 5)은 고친 뒤 `pytest tools/mix/tests/test_sft_mix.py` 20 개 통과가 조건.

### 41.7 구현 기록(회차 SFT-impl-B · 2026-11-30 · tool-builder — §41.3 · §41.5)

- **§41.3**: `sftmix.null_total_message` — null 길의 `param_value_missing` 문구에 「반복 없이 최대 총 건수 = X(먼저 모자라는 규칙) · 반복 상한 N 까지 최대 총 건수 = Y(…)」와 「총 건수는 「반복 없이」 값을 씀(D2-0826 ①) — 설정 `<키>` 에 적고 다시 돌림」. X = 같은 `capacity` 를 `p.model_copy(update={"sft_max_repeats": 1})` 로(반복 상한이 이미 1 이면 다시 세지 않고 X = Y) · 재료를 다 쓴 경우의 표시는 X 쪽만 「재료 전부 사용(반복 없이)」. 보고 글만 — `mix.sft_capacity` measure·실행 열쇠·산출 바이트 그대로(이 길은 산출 없이 멈춤). ㉠ 합성 fixture: X 94 · Y 197(옛 문구는 197 하나).
- **§41.5**: 새 모듈 `sftbalance.py`(measure `mix.sft_balance` 짓기 + 사후 다시 셈 `Recount`) · 응답 토큰은 `sft_outputs` 가 이미 세는 토큰화(섞기 토크나이저 · 특수 토큰 없이 — `mix.evidence_tokens` 와 같은 셈)를 입력 기록마다 받아 옴(새 토큰화 없음). 사후 검사 이름 `mix.balance_recount` 를 tool.toml `postcheck` 에 더함 — 대사 등식 ⓐ~ⓔ + 원천별 합 = `mix.sft_ledger`(in·selected·not_selected·사유별 dropped) + Σ응답 토큰 = `mix.evidence_tokens.response_tokens` · 산출 응답은 입력 기록마다 한 번 다시 토큰화(반복 사본은 지문 대조가 같은 글임을 따로 봄). **설계 범위 안의 결정**: ⓐ 백분위 = 최근접 순위 · 행 기준(반복 사본 포함 — sum 과 같은 모집단) ⓑ 원천의 `police` = 그 원천 입력 기록 전부가 경찰이면 true · 하나도 아니면 false · 섞이면 `"mixed"`(경찰은 기록 단위 판정이라 원천 하나에서 갈림 — `law` 가 그 꼴 ㉠) + 산출 행 기준 `police_rows` ⓒ 행이 없는 원천은 `response_tokens.sum` 0 · p50/p90/max·`exposure_max` null(없음 ≠ 0) ⓓ `by_bucket` 은 갈래 셋 × {police, nonpolice, all} 칸을 늘 다 적음(0 건 칸도) ⓔ 세지 않은 산출 기록이 있으면 0 으로 두지 않고 예외(셈 회귀).
- **바이트 불변 증거(MX-G4 꼴) ㉠**: 같은 합성 입력(총 100 · 반복이 드는 총 200 두 판)을 고치기 전 사본(HEAD 525b68a)과 고친 사본으로 각각 돌림 — `records/shard_000000.jsonl.zst`·`exposure.jsonl.zst`·`resolved_config.yaml` sha256 같음 · manifest `content_id`·`params_hash` 같음 · `derivation_key` 만 다름(소스 지문) · measures 는 `mix.sft_balance` 하나 더해지고 나머지 이름의 값은 모두 같음(시간 칸 제외) · 바뀐 파일은 measures·logs·manifest 뿐. tool.toml `[compat]` 주석에 이 회차를 적음(blend·cpt·count 출력 규칙 불변 — 소스 지문만).
- **시험 ㉠**: `tools/mix/tests/test_mix_bal.py` 16 통과(두 수·X ≤ Y·X = 반복 1 capacity·반복 1 이면 같음·X 로 반복 1/2 실행 — 반복 2 의 반복 사본 ≤ 총 건수 2% · 등식·장부·갈래 대조 · measure 칸 여덟 변조 · 응답 글 변조 · measure 없음 · 백분위 · 경찰 섞임). 음성 대조: X 를 반복 2 로 세게 바꾸면 두 시험 실패 · measure 쪽 응답 토큰을 반복 사본에서 0 으로 세게 바꾸면 사후 검사가 산출을 막음(`postcheck_failed [mix.balance_recount] ⓔ …`) — 둘 다 되돌림. mix 전체·이웃 시험은 조율자 보고에.

## 42. 판 12 문안 — 명령 `sft-pick`(지시학습 혼합의 몫 표본) · `sft-overlay`(응답 덧씌움 + 되새김 얹기) — N3 응답 분포 축(계약 문안 2026-12-03 · contract-designer — 구현 회차 MX-ov 대기, 실행은 사람 결정 D2-0927 Q1·Q2 뒤)

> 생산자 계약: `docs/tools/respgen.md` §22(명령 `selfrw` — 새 타입 `selfrw_jsonl`) · §21·§22.8(명령 `selfgen` — `general_selfgen_jsonl`). 근거: 계획 `docs/plan/2026-12-02_redesign-it-start.md` §7 N3(D2-0927 제안) · 조사 `docs/research/2026-12-02_replay-mix-design.md` 안 B·물음 [2]·[3]·[4](열린 결정 Q2-246) · 사람 값 Q2-247 · D2-0048 · D2-0049. §36(MX-sg — S_C 의 자기 생성 받기)과 따로: 이 절은 **이미 승인된 혼합 위에** 표본을 고르고 응답을 덧씌우는 두 명령이고, `sft`·`sft-instruct-start` 의 규칙은 바꾸지 않는다. 수치 ㉠ = 이 회차가 셈(승인 혼합 `sft-mix-qwen3-4b/5cf85edb76c2` 읽기만).

### 42.1 무엇이 바뀌나 · 왜 기존 명령으로 안 되나

- N3 의 비교 변수는 「응답을 누가 썼나」 하나다. 대조군(지시 출발 5% 파일럿)은 sft 가 혼합 190,542 에서 몫 표집 `sft-pick-1`(`sha256("<seed>:pick:<id>")` 오름차순 앞 ⌈0.05 × N⌉)로 고른 9,528 기록을 썼다 ㉠. 처치군은 **같은 9,528 기록 · 같은 사용자 턴**에 응답만 출발 모델의 것으로 바꾸고, 그 위에 자기 생성 되새김을 얹는다.
- `sft`·`sft-instruct-start` 는 원천 산출에서 총 건수·몫 규칙으로 **다시 섞으므로** 같은 기록 집합을 낼 수 없다. sft 는 혼합을 mix 산출로만 받는다(`inputs.records_requires` — 생산자 mix · measure `mix.shares` 가 모두 ok ㉠ sft checks.py). 그래서 표본 고르기와 덧씌움을 mix 의 새 명령 둘로 둔다.

| 명령 | 입력 → 산출 | 하는 일 |
|---|---|---|
| **`sft-pick`** | `base`(혼합) → `picked`(`mixed_training_jsonl`) | sft 몫 표집과 같은 규칙으로 기록을 고름(바이트 그대로) |
| **`sft-overlay`** | `base`(표본 또는 혼합) + `swap`(자기 재작성) + `replay`(자기 생성 여럿) + 경계 재료 → `overlaid`(`mixed_training_jsonl`) | 응답 덧씌움 · 13 어절 겹침 재검 · 되새김 얹기 · 몫 기록 |

### 42.2 `sft-pick` — 규칙 `pick-1`(sft `sft-pick-1` 의 사본)

1. **입력**: 새 소비 항목 `base`(`mixed_training_jsonl` 하나 · `commands = ["sft-pick", "sft-overlay"]` · 부모 carries) — 생산자 mix 의 `sft`·`sft-instruct-start` 산출만(`sft-pick`·`sft-overlay` 산출을 다시 받으면 `input_invalid` — 표본의 표본·덧씌움의 덧씌움 금지).
2. **고르기**: base 기록 id 전부 N 개를 `sha256("<pick_seed>:pick:<id>")`(16진 글) 오름차순 · 같으면 id 순으로 세워 앞 ⌈`pick_share` × N⌉. `pick_share` ≥ 1 이면 전부. **sft `data.pick_ids` 의 사본**(도구끼리 import 하지 않음 — 계약 시험이 두 함수에 같은 id 목록·몫·씨앗을 주어 같은 집합인지 대조; sft 쪽 규칙 이름이 바뀌면 시험이 깨짐).
3. **산출 `picked`**(새 산출 역할 · `mixed_training_jsonl`): 고른 기록의 **원 줄 바이트 그대로**(id 순 — base 와 같은 순서) · 노출 장부(`exposure.jsonl.zst`)는 고른 id 의 줄만.
4. **몫 `mix.shares`**: base 의 행을 그대로 옮기고 행마다 `inherited: true` · `realized_sample`(이 산출 기록으로 다시 센 실현 몫 — 같은 분모 규칙) 칸을 더함. **`ok` 는 base 행의 값**(표본은 몫 규칙을 다시 지키지 않음 — 대조군 5% 파일럿도 표본에 규칙을 다시 걸지 않았음. 경찰 몫 실현값 ㉠ 전체 0.5900 · 표본 0.5938).
5. **measure**: `mix.line = "pick"` · `mix.pick{rule: "pick-1", share, seed, in, picked}`.
6. **파라미터**: `pick_share` ← `sft.alarm.pilot_share`(있는 잎 — 대조군 sft 파일럿이 읽는 같은 잎) · `pick_seed` ← `cpt.training.schedule.seed`(있는 잎 — 대조군 sft 의 `seed` 와 같은 잎). 사본 값을 두지 않으므로 대조군 설정이 바뀌면 이 run 도 같이 바뀜(정상).
7. **사후 검사**: 공통 기록 검사 + `split.no_registered_units`·`split.no_registered_docs`·`split.no_registered_records`·`split.no_blocklist_hit`·`record.lineage`·`gen.no_held_out`·`mix.shares_recount`(sft 가 요구하는 일곱 — 부분집합이라 성립하나 이름을 실어야 sft·overlay 가 받음) + **`mix.pick_recount`**(산출 id 집합 = 2 의 규칙을 base 에 다시 적용한 집합 · 줄 바이트 = base 줄).
8. **시작 전 검사**: 공통(`params.*`·`inputs.manifest`·`inputs.not_sample`·`upstream.revoked`·`rights.train_allowed`·`output.*`) + `inputs.types`(base 하나 · 생산자 명령 sft·sft-instruct-start).

### 42.3 `sft-overlay` — 규칙 `ov-1`

1. **입력**

| 역할 | 타입 | 필수 | 부모 | 뜻 |
|---|---|---|---|---|
| `base` | `mixed_training_jsonl` | 예 | carries | `sft-pick` 산출(또는 전체 혼합 — 전체로 넓힐 때) |
| **`swap`**(새) | `selfrw_jsonl`(하나) | 아니오 | carries | respgen `selfrw` 산출 — 없으면 덧씌움 없이 되새김만(안 A·B 대조 갈래가 같은 명령을 씀) |
| **`replay`**(새, many) | `general_selfgen_jsonl`(원천마다 하나) | 아니오 | carries | respgen `selfgen` 산출 — 없으면 되새김 없음 |
| `registry` · `registry_v01` · `blocklist` · `blocklist_add` · `bench_qa` · `bench_text` · `tokenizer` | 있는 항목(`commands` 에 `sft-overlay` 를 더함) | `sft` 와 같음 | 제어 | 되새김 기록의 경계 검사 · 새 응답의 13 어절 겹침 · 토큰 셈(토크나이저 = 학습 출발 모델 것 — N3 은 `model-tokenizer.gemma-4-12b-it@gate_passed`) |

2. **덧씌움**(`ov-swap-1`): `swap` 의 부모 `mixed` content_id = `base` content_id 여야 함(`inputs.swap_matches_base` — 아니면 `input_invalid`). `swap` 이 요구하는 생산자 검사(`selfrw.ids_preserved`·`selfrw.user_turn_unchanged`·`selfrw.meta_unchanged`·`selfrw.answer_line_kept`·`selfrw.generator_single`·`split.*`·`record.lineage`)가 생산자 manifest 사후 검사 목록에 있어야 함(`inputs.swap_requires`). base 기록마다 같은 id 의 swap 기록으로 줄을 바꿈(`meta` = swap 의 것 — base meta + `meta.selfrw`). swap 에 없는 base id 는 생산자 처분 `drop` 으로 빠진 기록이므로 산출에서도 뺌(셈 `dropped_by_swap`). swap 에만 있는 id 는 `input_invalid`.
3. **새 응답 재검**(대상 = 덧씌워 적용된 기록의 새 응답과 되새김 기록): ⓐ 13 어절 겹침(§35 규칙 그대로) ⓑ 섞기 거름 `sq-1` 의 응답 쪽 둘(외국 문자 혼입 · 구간 답이 근거 글에 없음 — §39.1, 켜짐 여부는 `sft` 와 같은 키 `sft.mix.drop_foreign_script`·`sft.mix.drop_span_answer_not_in_rationale` 를 같은 이름 파라미터로 받음 — 대조군 혼합에 걸렸던 거름을 새 응답에도 같게). 〔**판 13 — §44.1 ①**: 덧씌운 기록의 외국 문자 판정은 허용 글자에 **원 응답(base 줄의 마지막 assistant 글)** 을 더함 — 「모델이 새로 넣은 외국 문자」만 걸림〕 덧씌운 기록이 걸리면 **base 줄로 되돌림**(기록 집합 유지 — 셈 `restored{bench_overlap, foreign_script, span_not_in_rationale}`) · 되새김 기록이 걸리면 그 기록을 후보에서 뺌(다음 후보가 채움).
4. **되새김 얹기**(`ov-replay-1`):
   - 수 R = round(`replay_share` ÷ (1 − `replay_share`) × N′)(N′ = 덧씌움 뒤 base 기록 수; `replay_share` 는 **되새김 ÷ 산출 전체** — 조사 §2.0 의 r 정의). N3 은 N′ = 9,528 이면 R = **1,059** ㉠.
   - 원천 몫 q_s = ⌊R × w_s⌋(w = `replay_weights` — 원천 이름 → 비중, 합 1) · 남는 수는 소수부가 큰 원천부터 하나씩(같으면 원천 이름 순).
   - 원천 안 후보 = `replay` 기록 가운데 경계 검사(보존 목록 `split.*` · 차단 `bm-1`(질문 대조) · 13 어절 겹침 · **노출 열쇠가 base 와 겹치지 않음**(같은 질문 둘 금지))를 지난 것 · 순서 `sha256("ov:<seed>:<id>")` 오름차순 앞 q_s.
   - 후보가 q_s 보다 적으면 새 오류 **`replay_insufficient`**(input · 2 — 「되새김 원천 <이름> 의 쓸 수 있는 기록이 <가용> 건으로 필요한 <q_s> 건보다 적습니다 — config sft.selfrw.replay_take.<원천> 을 늘려 그 원천의 자기 생성 단계를 다시 돌립니다」). 줄여서 채우지 않음(사람이 정한 비중을 기계가 바꾸지 않음).
   - 되새김 기록의 `meta.mix = {bucket: "general", replay: true, police: false, reading: false, generated: false, repeat: 0, input: "replay[<i>]"}`(sft 의 갈래 셈 `bucket_share` 는 general 에 들어감 — 017 뉴스 독해 일반 몫과 함께; 따로 보려면 measure `mix.overlay`).
5. **몫 `mix.shares`**: base 행을 옮기고 `inherited: true`(ok = base 행 값 · `realized_sample` = **덧씌움 뒤 base 기록만으로** 다시 셈 — 경찰 몫 하한의 분모에 되새김을 넣지 않음, Q2-246 [3] 추천 (나) · 결정이 (가)(분모에 넣음)면 `ov-replay-1` 을 바꾸는 계약 판이 먼저 — 그 경우 표본에서 경찰 밖 도메인을 덜어내야 해 대조군과의 비교가 깨짐) + 새 행 `replay{kind: target, key: sft.selfrw.replay_share, nominal, realized = R ÷ (N′ + R), tolerance = mix.share_tolerance.share_abs, ok}`. 되새김을 넣은 분모의 경찰 몫(어림 0.594 × 0.9 ≈ 0.53)은 판정 없이 measure `mix.overlay.police_share_total` 로만 보고.
6. **산출 `overlaid`**(새 산출 역할 · `mixed_training_jsonl`): base′ 기록(덧씌움·되돌림 반영) + 되새김 R 기록 · id 순 · 노출 장부 = base 줄(뺀 기록 제외) + 되새김 줄. 학습은 이 산출 **전부**를 씀(sft `records_share` 기본값 1.0 — 레시피에 그 줄을 두지 않음).
7. **measure**: `mix.line = "overlay"` · `mix.overlay{rule: "ov-1", n_base, swap{applied, kept_original(생산자 measure 사본), dropped_by_swap, restored{bench_overlap, foreign_script, span_not_in_rationale}}, replay{share, R, by_source{<원천>: {weight, quota, candidates, excluded{registry, blocklist, exposure_dup, foreign_script, span_not_in_rationale, bench_overlap}(〔§44.1 ② — sq-1 둘을 더해 입력 = candidates + Σexcluded 가 닫힘 · 규칙을 끈 칸은 null〕)}}}, police_share_total, resp_tokens{swapped_new{p50, p90}, swapped_original{p50, p90}, replay{p50, p90}}}` · `mix.general_profile`(§36.5 `gp-1` — 구현이 MX-sg 와 같은 함수를 씀; MX-sg 가 먼저 없으면 이 회차가 함수를 만듦) · `mix.self_gen`(§36.5 꼴).
8. **사후 검사**: 공통 기록 검사 + sft 가 요구하는 일곱(`split.*` 넷 · `record.lineage` · `gen.no_held_out` · `mix.shares_recount`) + `mix.exposure_closure` · `mix.bench_overlap_residual` · `manifest.files_sha256` · 공통 산출 검사 + **`mix.overlay_recount`**(산출 id = base′ ∪ 고른 되새김 · 덧씌운 줄 = swap 줄 바이트 · 되돌린 줄 = base 줄 바이트 · 원천 몫 q_s 다시 셈).
9. **시작 전 검사**: 공통 + `inputs.types`(base·swap·replay 타입 · base 생산자 명령 sft·sft-instruct-start·sft-pick) · `inputs.swap_matches_base` · `inputs.swap_requires` · **`inputs.replay_sources_known`**(replay 원천 집합 = `replay_weights` 키 집합 · 비중 합 1 ± 1e-9 — 아니면 `param_invalid`) · **`inputs.rewriter_single`**(뜻 넓힘 §36.3 ③ 과 같은 이름: swap 의 모델 content_id = replay 들의 생성 모델 content_id — 「한 혼합 = 응답 모델 하나」) · `inputs.bench_overlap_matches_ext`(sft 와 같음) · `inputs.not_sample`.
10. **파라미터**: `replay_share` ← `sft.selfrw.replay_share`(제안 — 사람 값 Q2-246 [2]·Q2-247) · `replay_weights` ← `sft.selfrw.replay_weights`(제안 — 사람 값 Q2-247 [5]) · `seed` ← `mix.seed`(있는 잎) · `share_tolerance` ← `mix.share_tolerance`(있는 잎) · `drop_foreign_script`·`drop_span_answer_not_in_rationale` ← `sft.mix.` 같은 이름 잎(있는 잎). `sft.selfrw` 는 mix 소유 접두(`sft.mix`) 밖이라 mix 의 「읽지 않는 키 거부」 장치(§19.3)와 무관 — 단 구현 회차가 `[config_reads.leaves]` 처분을 적음.

### 42.4 판 · 호환 · 낡음

- `contract_version` 11 → **12**(MX-sg 판 10 은 아직 구현 전 — 번호는 장부 먼저, §38 머리와 같은 규칙). 새 산출 역할 둘 `picked`·`overlaid`(타입 `mixed_training_jsonl` — 한 역할에 [[produces]] 하나 규칙 때문에 있는 `mixed` 역할에 명령을 더하지 않음: `mixed` 의 부모 `human` 이 필수라 맞지 않음).
- **★ 호환 증거가 없으면 커밋하지 않는다**: `[compat] commands` 는 지금 `cpt`·`count`·`blend` 뿐이다(tool.toml ㉠ — 2026-11-30 회차 때 「끝난 sft 혼합 산출 없음」). 지금은 승인된 `sft-mix-qwen3-4b`(5cf85edb76c2)가 있고 지시 출발 파일럿·사슬 v29 가 그것을 읽는다. 소스가 바뀌면 `sft_main` run 이 「도구 바뀜」 낡음이 된다(산출 content_id 는 그대로라 하류 열쇠는 안 바뀌나 끝남 조건 「낡음 0」이 깨짐). 그래서 구현 회차가 `[compat] commands` 에 **`sft` 를 더하고**, 판 11 코드 대 판 12 코드의 `sft` 산출(기록·노출·measures(시간 칸 제외)·resolved_config) 바이트 같음 골든 + `pmodel status --json` 단계별 전후 대조 낡음 0 을 커밋 조건으로 둔다(`sft-instruct-start` 는 끝난 산출 없음 ㉠ `output/mix` — 넣지 않음).
- 새 명령은 처음 만드는 산출이라 낡는 run 없음.

### 42.5 구현 회차 MX-ov(tool-builder mix + test-engineer 분리 — 이 회차는 코드 없음)

| 무엇 | 어림 |
|---|---|
| `sft-pick`(`pick-1` 사본 · 산출 `picked` · 물려받는 몫 · `mix.pick_recount`) · `sft-overlay`(42.3 1~10) · 새 소비 항목 `base`·`swap`·`replay` · 있는 제어 항목에 `commands` 더함 · 새 오류 `replay_insufficient` · `[compat]` sft 골든 | 1 실작업일 |
| 시험(test-engineer): OV-1 `pick-1` 사본 = sft `pick_ids`(같은 입력 셋) · OV-2 pick 산출 줄 바이트 = base · OV-3 swap 부모 ≠ base → `input_invalid` · OV-4 keep_original swap 이면 산출 id = base id · OV-5 덧씌운 새 응답이 벤치와 13 어절 겹침 → base 줄로 되돌림 · OV-6 R·q_s 셈 골든(9,528·0.10 → 1,059 · 비중 반올림) · OV-7 후보 부족 → `replay_insufficient` · OV-8 되새김 노출 열쇠가 base 와 겹침 → 후보 밖 · OV-9 몫 행 ok 물려받음 · replay 행 공차 · OV-10 sft 가 overlaid 를 받음(`inputs.records_requires` — 가짜 sft 시작 전 검사) · OV-11 `[compat]` sft 바이트 같음 | 0.5 실작업일 |

- 선행: respgen R-srw·R-sg(타입 `selfrw_jsonl`·`general_selfgen_jsonl` 이 types.toml 에 먼저 — is_a 사본 대조) · 사람 결정 D2-0927 Q1·Q2 · Q2-247.

### 42.6 폐포 검사(이 회차 — 선언 사이)

| 검사 | 결과 |
|---|---|
| ① frozen 게이트 측정값 생산자 | 새 게이트 없음 — `mix.overlay`·`mix.pick` 는 보고만 |
| ② consumes 요구 ⊆ 생산자 checks | sft 가 `overlaid`·`picked` 에 요구하는 일곱 ⊆ 42.2 ⑦·42.3 ⑧ · overlay 가 `swap` 에 요구하는 다섯 + `split.*`·`record.lineage` ⊆ respgen.md §22.6 · `replay`(`general_selfgen_jsonl`) 요구 = `general_sft_jsonl` 상속(§36.9 ②) |
| ③ 단계 그래프 | respgen.md §22.12 ③ 과 같음 |

## 43. 구현 절 — 판 12 회차 MX-ov(§42 `sft-pick`·`sft-overlay`)(2026-12-03, tool-builder — 사람 결정 D2-0933 · 장부 D2-0929) — 계약 문안은 §42 그대로, 이 절은 구현이 정한 것과 남은 물음

> 코드: `tools/mix/src/pmodel_mix/ovmix.py`(두 명령) · `genprofile.py`(셈 규칙 `gp-1` — §36.5 를 이 회차가 먼저 만듦, MX-sg 가 그대로 씀) · `params.py`(`PickParams`·`OverlayParams`) · 자기 시험 `tools/mix/tests/test_mix_ovl.py`. v1 대응 모듈 없음(N3 응답 분포 축은 v2 설계 — 가져온 것·버린 것 없음).

### 43.1 판 번호 — 바뀌지 않은 명령은 판 11 을 그대로 적음

- `[tool].contract_version` = 12. 그러나 `sft`·`sft-instruct-start`·`blend`·`rl` 은 산출 본문(resolved_config)·manifest·도구 키에 **11** 을 적는다(`pmodel_mix.RULES_V11_CONTRACT_VERSION` — 동결 명령 `cpt`·`count` 의 `FROZEN_CONTRACT_VERSION = 5` 와 같은 짜임). 까닭: §42.4 의 커밋 조건이 「판 11 코드 대 판 12 코드의 `sft` 산출 resolved_config 바이트 같음」인데, 본문에 12 를 적으면 그 조건이 구조적으로 깨진다. 그 명령의 출력 규칙을 바꾸는 판에서 이 값을 그 판으로 올린다.
- runner 호환 판정은 run 성분의 판(tool.toml — 12)으로 하므로 `[compat] commands` 에 `sft` 를 더해 승인된 `sft-mix-qwen3-4b` run 이 「끝남(호환)」으로 남는다.
- 자기 시험 `test_mix_rw.py` 의 한 줄(본문 판 = tool.toml 판)을 「본문 판 = 11 · tool.toml 판 = 12」로 고침(test-engineer 확인 요청).

### 43.2 `sft-pick`

- `pick_ids` 는 sft `data.pick_ids` 의 글자 그대로 사본(규칙 이름 사본 `SFT_PICK_RULE = "sft-pick-1"` — 시험이 두 함수를 직접 불러 대조).
- 산출 줄 = base 의 압축 푼 줄 글 그대로(파싱 전 글을 들고 다님 → `write_jsonl_lines_zst`). 샤드 = 50,000 기록(sft 와 같은 상수). 노출 장부 = 고른 기록의 `exposure_key` 를 sft 와 같은 함수로 센 줄.
- `mix.shares`: base 행 + `inherited: true` + `realized_sample`. realized_sample 은 base 를 거슬러 찾은 바탕 혼합(sft·sft-instruct-start)의 resolved_config params 로 `sftmix.shares_of` 를 그대로 부른 값(행 판정은 산출 기록의 `meta.mix` — base 가 정한 갈래·경찰 표시). 계약 문안대로 두 칸만 더함.
- 사후 검사 `split.*`·`record.lineage`·`gen.no_held_out` 의 근거 = base 생산자가 mix `sft`·`sft-instruct-start`(그 이름들을 사후 검사로 낸 명령) + `mix.pick_recount`(산출 줄 = base 에서 규칙으로 다시 고른 줄, 바이트). 표본에는 보존·차단 재료를 주지 않으므로(tool.toml 에서 `registry` 소비 항목의 `commands` 에서 `sft-pick` 을 뺌) 다시 대조하지 않는다.
- `--limit` 표본 실행은 받지 않음(파라미터 없음 — CPU 수십 초).

### 43.3 `sft-overlay`

- **읽기**: base·swap 은 둘 다 id 순이라 맞물려 한 번에 읽음(실규모 — swap 을 메모리에 올리지 않음). swap 에만 있는 id·순서 어긋남은 `input_invalid`.
- **덧씌움 검증**(시작 전, 전수 — 검사 이름 `inputs.swap_matches_base` 에 묶음: 부모 content_id 와 같은 「swap 이 base 와 맞음」 뜻): 마지막 assistant 앞 턴 전부 바이트 같음(정규 JSON 대조) · 마지막 턴 assistant · meta 같음(`selfrw` 칸과 `task.evidence_span` 밖) · `meta.selfrw.applied` 가 불리언 · 적용 안 된 기록은 응답도 같음.
- **재검 순서**: sq-1 응답 쪽 둘(외국 문자 → 구간 답) → 13 어절 겹침(원천 지식 예외 포함 — 재료 = base 를 거슬러 바탕 혼합의 학습 입력(재작성 입력은 부모 records) + 되새김 입력의 부모 records 의 text 계열 parent). sft 의 거름 순서와 같음. 재검 대상 = `meta.selfrw.applied` 가 참인 덧씌움(원 응답 유지 기록은 base 내용이라 대상 밖) + 되새김 후보. 13 어절 대조 글은 기록 전체(`train_text_tokens` — §35 그대로).
- sq-1 규칙 함수는 `sftfilter` 그대로 부르되 대상 표시를 `meta.rewrite.applied` 대신 「이 혼합이 받은 새 응답」 전부로 둠. 외국 문자 판정의 허용 글자 = 사용자 턴 + `meta.qa.answer`(sq-1 과 같은 인자 — 원 응답은 넣지 않음, 남은 물음 ①).
- **경계 재검**: base′ 기록(덧씌운 줄 또는 base 줄)도 받은 보존·차단 재료로 다시 대조 — 걸리면 시작 전 `input_invalid`(base 와 다른 판을 준 것). 되새김은 걸리면 후보에서 뺌(`registry`·`blocklist`).
- **노출 겹침 `exposure_dup`**: base 기록 전부(생산자 drop 으로 빠진 것 포함)의 노출 열쇠·id 와 겹치면 뺌 + 되새김끼리는 원천 이름 순 · 순서 열쇠 순으로 앞 것이 남음(같은 id 도 같이 셈).
- **R·q_s**: 설정 소수 글자 그대로의 유리수(`Fraction(str(x))`)로 셈 — 반올림은 반 올림(.5 위로). q_s 나머지 = 소수부 큰 원천부터, 같으면 원천 이름 순. N3 값 9,528 · 0.10 → R 1,059 · q = Magpie 370 · 045 265 · Dolly 159 · oasst2 159 · Aya 106(시험 골든).
- **되새김 부족** = 오류 `replay_insufficient`, 검사 이름 `inputs.shares_feasible`(몫 재료 부족과 같은 자리 — 새 검사 이름을 두지 않음).
- **「재작성만」 갈래**: `replay_share = 0` 이면 R = 0 · 되새김 입력을 주면 `inputs.types` 거부(쓰지 않는 입력). 비중 표는 되새김이 있을 때만 검사.
- `inputs.swap_requires`: 생산자 = respgen · 본문 command = `selfrw`(manifest 는 사후 검사가 모두 통과해야 쓰이므로 — sft `inputs.records_requires` 와 같은 짜임). 요구 이름 목록(`ovmix.SWAP_REQUIRES`) ⊆ respgen `[[produces]] selfrw` 사후 검사 대조는 계약 시험 몫(도구는 남의 tool.toml 을 읽지 않음).
- `inputs.rewriter_single`: swap·replay 의 manifest 부모 역할 `model` content_id 가 하나.
- **measure**: `mix.overlay.replay.by_source.<원천>.excluded` 에 계약 열쇠 넷(`registry`·`blocklist`·`bench_overlap`·`exposure_dup`)과 **sq-1 둘(`foreign_script`·`span_not_in_rationale`)을 더함** — 「입력 = candidates + Σ excluded」 수지가 닫히게(남은 물음 ②). 규칙을 끈 칸은 `null`(재지 않음 — 0 과 가름), swap 이 없으면 `swap: null`. `swap.applied` = 산출에서 새 응답인 기록(되돌린 것 제외).
- 되새김 기록 줄 = 입력 기록 + `meta.mix{bucket: general, replay: true, police·reading·generated: false, repeat: 0, input: "replay[<i>]"}` 를 정규 JSON 으로(바이트 그대로 아님 — meta.mix 를 더해야 하므로).
- 사후 검사는 입력에서 계획을 다시 세워(같은 함수) 산출 줄 바이트·measure·노출 장부를 대조하고, 산출 기록 단위로 보존·차단·계보(되새김 = 생산자 부모 trainset general 의 text 계열 parent, 지문 있는 기록만)·13 어절 잔여·sq-1 잔여를 다시 셈.

### 43.4 설정 읽기 장치

- `mix.seed`·`mix.share_tolerance`·`sft.mix.drop_foreign_script`·`sft.mix.drop_span_answer_not_in_rationale` 의 `read` 에 `sft-overlay:<같은 이름>` 을 더함(sft 의 값 대조는 자기 명령 처분만 보므로 sft 거동 불변). `sft.selfrw.*`·`sft.alarm.pilot_share`·`cpt.training.schedule.seed` 는 소유 접두 밖이라 처분을 두지 않음(§42.3 ⑩ 끝 줄의 「처분을 적음」은 소유 접두 안 잎만 해당한다고 읽음).

### 43.5 실측(㉠ 2026-12-03 — 그림자 출력 루트, 진짜 루트에 쓰지 않음)

- 실제 승인 혼합 `sft-mix-qwen3-4b/5cf85edb76c2`(190,542)에 `sft-pick`(몫 0.05 · 씨앗 0): 9,528 기록 · sft `pick_ids` 와 같은 집합 · 줄 바이트 = base · 지시 출발 5% 파일럿의 토큰 캐시(9,502 = 고른 기록 − 길이 초과 26)가 부분집합이고 그 기록으로 다시 낸 바퀴 순서 sha256 두 개가 파일럿 `data_order.json` 과 같음 · 경찰 몫 전체 0.5900 · 표본 0.5938 · 벽시계 27.8 초 · 최대 메모리 368 MB.

### 43.6 남은 물음(계약 질문 — contract-designer)

① 덧씌운 응답의 외국 문자 판정에 원 응답 글을 허용 글자로 넣을지: 지금(sq-1 그대로)은 원 응답(판결요지 원문 등)의 한자를 새 응답이 옮기면 걸려 base 로 되돌아감 → 그런 기록은 자기 재작성이 될 수 없음. (가) 그대로(대조군 거름과 같은 인자) (나) 허용 글자에 원 응답을 더함(「모델이 새로 넣은 외국 문자」만). 추천 (나) — N3 의 비교 변수(응답을 누가 썼나)를 원문 꼴 기록에서 잃지 않음. 실제 selfrw 산출이 나오면 `restored.foreign_script` 로 크기를 봄.
② `excluded` 열쇠 둘 더함(43.3) — 계약 문안에 넣을지.
③ overlay 의 보존·차단 재료가 base 를 만든 판과 같은지는 검사하지 않음(다르면 base′ 경계 재검이 걸리는 경우만 잡힘). 필요하면 `inputs.registry_same` 류 검사를 계약에.
④ 규모: 실행·사후 검사가 measure 셈에 산출 기록을 메모리에 올림 — 표본(9,528 + 1,059)은 수백 MB 안, 전체 17만으로 넓히면 수 GB 어림(넓히는 회차가 흘려 셈으로 바꿈).

## 44. 판 13 문안 — MX-ov 구현 질문 처리 · `sft-overlay` 외국 문자 허용 글자(계약 문안 2026-12-03 · contract-designer 배선 회차 N3-w — 구현 회차 MX-ov2 대기)

> 근거: §43.6 남은 물음 ①~④ · 장부 D2-0936(구현 보고 — 추천 (나)) · D2-0933(N3 준비) · D2-0048 · D2-0049. 이 절이 §42 와 겹치면 이 절이 이김. `cpt`·`count`·`sft`·`sft-instruct-start`·`blend`·`rl`·`sft-pick` 의 출력 규칙은 바꾸지 않음.

### 44.1 처리

| 물음(§43.6) | 처리 |
|---|---|
| ① 덧씌운 응답의 외국 문자 판정 허용 글자 | **(나) 채택** — 규칙 `ov-1` → **`ov-2`**: `sft-overlay` 가 덧씌운 기록(`meta.selfrw.applied` 참)의 새 응답을 sq-1 외국 문자 규칙으로 재검할 때 허용 글자 = 사용자 턴 + `meta.qa.answer` + **원 응답(같은 id 의 base 줄 마지막 assistant 글)**. 까닭: 원 응답(판결요지 원문 등)의 한자를 새 응답이 옮긴 것은 「모델이 새로 넣은 외국 문자」가 아니고, 그대로 두면 원문 꼴 기록이 자기 재작성 갈래에서 빠져 비교 변수(응답을 누가 썼나)를 잃음. 되새김 기록은 그대로(사용자 턴 + `meta.qa.answer` — 대조할 원 응답이 혼합 밖). 대조군 혼합(`sft`)의 거름은 바뀌지 않음. 크기는 실제 selfrw 산출의 `mix.overlay.swap.restored.foreign_script` 로 봄 |
| ② `excluded` 열쇠 둘 | **계약에 넣음**(§42.3 ⑦ 고침): `mix.overlay.replay.by_source.<원천>.excluded = {registry, blocklist, exposure_dup, foreign_script, span_not_in_rationale, bench_overlap}`(처음 걸린 하나) — 원천마다 「입력 기록 = candidates + Σexcluded」(규칙을 끈 칸은 `null` = 재지 않음, 0 과 가름). 구현(판 12)이 이미 이 꼴 — 판 13 에서 바뀌지 않음 |
| ③ 보존·차단 재료의 판 대조 | **기록 — 대조 검사를 두지 않음**: `sft-overlay` 는 받은 `registry`·`registry_v01`·`blocklist`·`blocklist_add`·`bench_qa`·`bench_text` 가 base 를 만든 혼합의 것과 같은 판인지 검사하지 않는다. 다르면 base′ 경계 재검(§43.3)에 실제로 걸리는 기록이 있을 때만 `input_invalid` 로 드러남. 배선 쪽 보장: 레시피 `mix_sft_overlay_it5` 두 run 은 `sft_main` 과 같은 참조·같은 판(`@approved`·`@v2`·`@v3`)을 줌 — 레시피 시험으로 묶기 추천(test-engineer 목록) |
| ④ 규모 | **기록 — 계약 한계**: 실행·사후 검사가 measure 셈에 산출 기록을 메모리에 올림. 표본(9,528 + 되새김 1,059)은 수백 MB 안 ㉡ §43.6 ④, **전체 혼합 17만 이상을 base 로 주는 것은 이 판의 범위 밖**(수 GB 어림) — 전체로 넓히는 회차(D2-0927 Q2 「통과하면 전체」)가 흘려 셈으로 바꾸는 판을 먼저 냄. respgen `selfrw` 의 전체 입력 메모리(respgen.md §23.8)도 같은 회차 |

### 44.2 판 · 호환

- `contract_version` 12 → **13**(덧씌움 재검 규칙 `ov-2` — `sft-overlay` 산출 바이트가 바뀔 수 있음). 진짜 출력 루트에 `sft-overlay` 산출 없음 ㉠(2026-12-03 `output/mix`) → 낡는 run 없음.
- **`[compat] commands` 에 `sft-pick` 을 더함**(`compatible_from = 5` 그대로 — `sft-pick` 은 판 12 부터라 범위 안): 사슬이 판 13 커밋 전에 `mix_sft_pick_it5` 를 먼저 돌려 승인해도 「도구 바뀜」 낡음이 되지 않게. 증거 = 판 12 소스(5d25f7c) 대 판 13 소스의 `sft-pick` 산출 기록·measures(시간 칸 제외)·resolved_config content_id 같음 골든 + 판 12 의 `sft` 골든 그대로. 바뀌지 않은 명령 본문에 적는 판은 지금처럼 고정(`RULES_V11_CONTRACT_VERSION` · `sft-pick` 은 12 고정 상수를 새로).
- 커밋 조건: mix run 실행 중 아님 · `pmodel status` mix 단계 전후 낡음 0.

### 44.3 구현 회차 MX-ov2(tool-builder mix — 명세 한 단락)

`ovmix` 의 덧씌움 재검에서 sq-1 외국 문자 함수(`sftfilter`)에 넘기는 허용 글 인자에 같은 id 의 base 줄 마지막 assistant 글을 더하고(덧씌운 기록만 — 되새김 후보는 그대로), 규칙 이름 `OV_RULE_ID = "ov-2"`(measure `mix.overlay.rule`)로 바꾸며, 사후 검사(`mix.overlay_recount`)가 같은 인자로 다시 세게 한다. `tool.toml` 은 `contract_version = 13` · `[compat] commands = ["cpt", "count", "blend", "sft", "sft-pick"]` · `sft-pick` 본문 판 고정 상수. **시험**(test-engineer 분리): ⓐ 원 응답에 있던 한자를 새 응답이 옮기면 되돌리지 않음 ⓑ 원 응답·사용자 턴·정답 어디에도 없는 한자·가나를 새 응답이 넣으면 base 줄로 되돌림(`restored.foreign_script`) ⓒ 되새김 기록은 판 12 와 같은 판정 ⓓ `sft-pick` 바이트 골든(판 12 대 13) + 음성 대조 ⓔ `excluded` 수지(원천마다 입력 = candidates + Σexcluded). 어림 0.3 실작업일. 선행 없음.

### 44.4 폐포 검사(이 회차)

| 검사 | 결과 |
|---|---|
| ① frozen 게이트 측정값 생산자 | 새 게이트 없음 |
| ② consumes 요구 ⊆ 생산자 checks | sft 가 `overlaid` 에 요구하는 일곱 — 판 13 에서 그대로 · `swap` 요구 — respgen 판 4(§24) 에서 그대로 |
| ③ 단계 그래프 | 레시피 N3 여섯 단계 실배선(`mix_sft_pick_it5` → `respgen_selfrw_gemma` → (`respgen_selfgen_gemma` ×5) → `mix_sft_overlay_it5` ×2 → `sft_pilot5_it_srw_gemma_lora` ×2 → `ev_sft_pilot5_it_srw_gemma` ×10) — 각 간선의 타입: `mixed_training_jsonl` → `selfrw_jsonl` · `general_selfgen_jsonl` → `mixed_training_jsonl` → `checkpoint_native`(sft final) → eval |

## 45. 구현 절 — 판 13 회차 MX-ov2(§44 — `sft-overlay` 재검 규칙 `ov-2` · `[compat]` 에 `sft-pick`)(2026-12-03, tool-builder — 장부 D2-0936·D2-0938) — 계약 문안은 §44 그대로, 이 절은 구현이 정한 것

> 코드: `tools/mix/src/pmodel_mix/ovmix.py` · `__init__.py`(`CONTRACT_VERSION = 13` · `RULES_V12_CONTRACT_VERSION = 12`) · `tool.toml`(판 13 · `[compat] commands` 에 `sft-pick` · measure `mix.overlay` 문안) · `meaning.py`(사본) · 자기 시험 `tools/mix/tests/test_mix_ov2.py`. v1 대응 모듈 없음(N3 응답 분포 축은 v2 에서 처음 — 가져온 것·버린 것 없음).

### 45.1 판 번호

- `[tool].contract_version` = 13. 명령마다 산출 본문·manifest·도구 키에 적는 판은 `ovmix.CONTRACT_OF` — `sft-pick` = **12**(`RULES_V12_CONTRACT_VERSION`, 출력 규칙이 판 12 그대로) · `sft-overlay` = 13. `sft`·`sft-instruct-start`·`blend`·`rl` 은 11, `cpt`·`count` 는 5 그대로.
- `[compat] commands = ["cpt", "count", "blend", "sft", "sft-pick"]`(`compatible_from = 5` 그대로). `sft-overlay` 는 넣지 않음 — 판 13 산출만 있음(§44.2 — 진짜 루트에 판 12 산출 없음).

### 45.2 `ov-2`

- `sq_reason(rec, p, *, orig="")` — 외국 문자 허용 글 = `meta.qa.answer` + `orig`(사용자 턴은 sftfilter 가 따로 더함). 덧씌워 적용된 기록(`meta.selfrw.applied` 참)만 `orig` = 같은 id 의 base 줄 마지막 assistant 글. 되새김 후보는 `orig` 없이(판 12 와 같은 판정).
- 계획(`OvPlan.orig_chars`)은 원 응답 글 대신 **글자 모음**(중복 뺀 정렬 글)을 든다 — 판정이 글자 집합만 보므로 결과가 같고 메모리가 작음. 사후 검사는 입력에서 계획을 다시 세우므로 같은 인자를 씀.
- 가나는 원 응답에 있어도 걸림: 허용 글은 sftfilter 의 한자 판정(③)에만 쓰이고 가나 판정(②)은 허용 글을 보지 않음 — 계약 문안 「허용 글 인자에 원 응답을 더함」(§44.3) 글자 그대로. 원 응답에 가나가 있는 기록이 많으면 계약 질문.
- **사후 검사의 거름 잔여(`mix.sft_filters_residual`) 대상을 계획과 맞춤**: 판 12 는 산출에서 「swap 출처」 기록 전부(생산자가 적용하지 않아 원 응답 그대로인 기록 포함)를 sq-1 로 다시 봤음 — 원 응답에 사용자 턴·정답 밖 한자가 있는 미적용 기록(생산자 `kept_original` — 판결요지 원문 꼴이면 실데이터에 흔할 것)이면 계획은 그대로 두는데 사후 검사가 잔여로 걸어 실행이 `postcheck_failed` 로 멈춤(㉠ 판 12 코드로 재현 — 시험 `test_overlay_unapplied_original_han_not_residual`; 판 12 합성 fixture 에는 그런 기록이 없어 드러나지 않았음). 판 13 은 §42.3 ③ 의 대상(덧씌워 **적용된** 새 응답 + 되새김)만 봄 — 출력 규칙 변화 없음(계획이 이미 그 대상만 봄), 사후 검사의 거짓 실패만 없앰.
- `excluded` 열쇠 여섯·원천별 수지(입력 = candidates + Σexcluded)는 판 12 구현이 이미 계약 꼴(§44.1 ②) — 바꾸지 않음, 시험으로 확인.

### 45.3 골든(㉠ 2026-12-03 — `test_mix_ov2.py`, 판 12 코드 = `git archive 0ed2ff5 tools/mix/src tools/mix/tool.toml`)

- `sft`(승인 혼합 꼴)·`sft-pick`: 같은 입력에서 판 12 코드와 판 13 코드의 records·exposure·resolved_config 바이트·measures(시간 칸 밖)·content_id 같음, manifest 판 11·12.
- `sft-overlay`(원 응답에 한자 없는 입력 — ov-1 과 결과가 같음): records·exposure 바이트 같음 · measures 는 `mix.overlay.rule`(ov-1 → ov-2)만 · resolved_config 본문은 `contract_version`(12 → 13)만 다름 → content_id 는 다름(판 13 산출, `[compat]` 밖).
- 원 응답에 한자가 있는 입력: 판 13 은 옮긴 한자 기록을 유지하고(새 한자·가나·원 응답에 한자 없는 기록의 한자는 base 줄로 되돌림 — `restored.foreign_script` 3), 판 12 코드는 그 기록까지 되돌림(4) — 두 산출의 차이는 그 한 줄뿐, 되새김 measure 같음.
- 음성 대조: `RULES_V12_CONTRACT_VERSION` 을 13 으로 → `sft-pick` 골든 실패(resolved_config 해시) · `orig` 를 버리게 → ov-2 시험 셋 실패 · 산출 위조 둘(되돌린 줄을 새 응답으로 · 유지한 새 응답에 새 한자) → 사후 검사 `mix.overlay_recount`·`mix.sft_filters_residual`.

## 46. 판 14 문안 — `blend` 과목 관련성 재배합 시범: 관련성 등급(`rel-1`) · 원천 간 같은 판결 하나(`xdup-1`) · 담금질 문답 실현 몫(`aqa-1`) · 꼴 묶음 상한(계약 문안 2026-12-03 · contract-designer 배선 회차 CPR-w — 구현 회차 MX-rel 대기)

> 근거: 사람 결정 D2-0948(Q2-248 닫힘 — [1] 무관 1바퀴 [2] 시범 한정 형사 판결 3·KCI 2·경찰 문서 3 [3] 담금질 문답 25%·번호/제목 ≤ 10% [4] 겹친 판결 하나 [5] 이식 뒤 채점) · 조사 `docs/research/2026-12-03_cpt-data-composition.md` §2·§3 안 A+B · data-engineer 확인 `work/data-engineer/cpt-composition-2026-12-03/REPORT.md`(㉡ 이하 수치는 그 보고·`counts.json` 에서 읽음) · D2-0048 · D2-0049 · D2-0054. 이 절이 앞 절과 겹치면 이 절이 이김. **새 파라미터 넷은 모두 선택**이고 주지 않으면 params 본문에서 빠져 `blend` 의 지금 출력·열쇠가 그대로다(`cpt`·`count`·`sft`·`sft-instruct-start`·`rl`·`sft-pick`·`sft-overlay` 무관). 〔2026-12-03 계약 질문 답(§46.10)이 이 절을 고침 — 네 파라미터는 새 명령 `blend-relevance` 전용, `blend` 는 판 13 파라미터 그대로〕

### 46.1 무엇이 바뀌나 · 왜 지금 장치로 안 되나

| 결정 | 지금 장치 | 모자란 것 |
|---|---|---|
| 관련성 등급별 반복(직접·간접·무관) | `epochs_group`(원천 키 또는 `{source, field, equals}` — 칸 하나 · 값 하나, §27.4) · `epochs_max` | 칸 둘 이상의 「그리고」(법령 = 본문 꼴 **그리고** 핵심 법령 이름) · 값 목록(사건 종류 넷) · 등급 보고(직접 몫)가 없음 |
| 원천 간 같은 판결 하나 | 정제 단계 근접 중복(`clean-marks`) | 115 판결의 84.47%(토큰 ㉡)가 판례와 같은 일련번호인데, 정제의 사건 식별 검사가 **선고일 표기 차이**(115 `1984-12-26` 대 판례 `19841226` ㉠ 표본)로 2,380쌍을 놓침 ㉡ — 혼합이 원천 칸으로 다시 가를 자리가 없음 |
| 담금질 문답 실현 25% | `instruction_mix_per_1k.anneal`(명목 400) | 실현 5.50% ㉡ — 주 구간이 풀을 먼저 쓰고 꼴 상한에 잘림. 목표 몫·모자람 알림이 없음 |
| 조문 번호·제목 꼴 합 ≤ 10% | `qa_type_caps.per_form_max`(꼴 하나 25%) | 두 꼴 합 상한이 없음(실현 35.38% ㉡) |

### 46.2 `rel-1` — 과목 관련성 등급(파라미터 `relevance`)

- **꼴**: `relevance = {classes: {<등급 이름>: {tier: direct|indirect|unrelated, epochs: int ≥ 0, sample_share: float (0,1] | null}}, lists: {<목록 이름>: {names: [글…], suffixes: [글…]}}, rules: [{source, when: {<점 경로>: [글…] | {list: <목록 이름>}}, class}], source_default: {<원천>: <등급 이름>}}`.
- **판정(문서마다 — 판정자는 원천이 적어 둔 칸만, 제목·본문 휴리스틱 없음)**: `rules` 를 위에서부터 보아 `source` 가 같고 `when` 의 **모든** 칸이 맞는 첫 규칙의 `class`. 칸 맞음 = 정제 문서의 점 경로 값(문자열)이 목록 안에 있음 — 비교는 NFC 뒤 **모든 공백을 지운 글이 같음**(`{list}` 이면 목록의 `names` × `suffixes` 를 이어 붙인 글 전부와 대조 — 예 「형법」·「형법 시행령」·「형법 시행규칙」). 칸이 없거나 문자열이 아니면 「맞지 않음」. 맞는 규칙이 없으면 `source_default[<원천>]`. 원천이 `source_default` 에 없으면 시작 전 `source_unassigned`(지금 `epochs_group` 과 같은 이름 · 같은 뜻).
- **반복**: 문서의 원문 등장 수 = 그 등급의 `epochs`(0 = 학습에서 뺌 — 지금 `epochs_max` 0 과 같은 뜻 D2-0575). 등장 계획·문답 붙이기·구간 나누기는 지금 규칙이 이 등장 수를 받아 그대로 돈다.
- **`relevance` 를 주면 `epochs_max`·`epochs_group` 은 주지 않는다**(둘 다 주면 `param_invalid` — 같은 문서의 반복을 두 표가 정하지 않게). 〔2026-12-03 Q-rel-1 답 — §46.10〕 판 14 의 네 파라미터는 새 명령 **`blend-relevance`** 만 받는다: `blend-relevance` 는 `relevance` 필수 · `epochs_max`·`epochs_group` 을 받지 않음(주면 `param_invalid`), `blend` 는 판 13 과 같은 파라미터만 받음(네 파라미터를 주면 `param_invalid` — 「blend-relevance 명령 전용」). 되새김 원천(`replay.channel_sources`)은 지금처럼 따로(이 시범은 되새김 0).
- **표집과의 관계**: 문서 표집(§27.10 `doc_sample_share`)은 등급의 `sample_share` 가 값이면 그 등급 문서에 그 몫을, null 이면 run 의 `doc_sample_share` 를 쓴다(같은 해시 `rules.doc_sampled_out` — 등급마다 문턱만 다름). 까닭 ㉠ 어림: 1.6억 시범을 고른 몫 약 0.08 로 뽑으면 핵심 법령 본문(법령마다 문서 하나 ㉠ — 38 문서)이 약 3개만 남아 「핵심 법령 4바퀴」가 뜻을 잃음 → 작은 직접 등급(핵심 법령·경찰 소관 행정규칙 — 합쳐 고유 약 160만 토큰 ㉠ `counts.json` 셈)은 1.0.
- **`precedent_low_relevance_max_share`(D2-0523)** 는 그대로 적용하되, `relevance` 가 있으면 분모 = **판례 원천 문서의 등장 토큰 합**(지금은 판례 반복 그룹 — 그룹이 등급으로 바뀌므로). 어림 ㉠ 세무·특허 합은 판례 원천 등장 토큰의 약 4.7% → 상한 0.10 에 걸리지 않음.
- **산출**: `docs.jsonl.zst` 줄에 칸 `relevance_class`(등급 이름) · `blend.json` 에 `relevance{rule: "rel-1", classes{<등급>: {tier, epochs, sample_share}}}` — **`relevance` 를 준 run 만**(안 준 run 의 바이트 그대로).
- **measure `mix.relevance`**(준 run 만 — 안 준 run 에는 이름 자체 없음): `{rule, classes{<등급>: {tier, epochs, sample_share, docs, unique_tokens, tokens}}, tiers{direct|indirect|unrelated: {tokens, share}}, by_source{<원천>: {<등급>: docs}}, default_hits{<원천>: docs}}` — `tokens` = 원문 등장 토큰(문답·경계 밖), `share` 분모 = 원문 등장 토큰 합. 판정 없음(보고).
- **사후 검사 `mix.relevance_recount`**(도구 범위): `docs.jsonl.zst` 의 문서마다 `relevance_class` 를 corpus 칸으로 다시 판정해 같음 · 등장 수 = 등급 `epochs` · measure 합 다시 셈.

### 46.3 `xdup-1` — 원천 간 같은 판결 하나(파라미터 `cross_source_judgments`)

- **꼴**: `cross_source_judgments = {keeper: <원천>, sources: [<원천>…]}` — 남길 원천 하나 · 지울 쪽 원천 목록(둘 다 corpus 입력에 있어야 — 아니면 `input_invalid`).
- **잇기(원천 칸 — 계약 상수)**: 지울 쪽 문서의 `metadata.src.판례일련번호` = 남길 쪽 문서의 `metadata.src.판례정보일련번호`. 〔2026-12-03 Q-rel-3 답 — §46.10〕 값 읽기: **정수**(불 아님)는 십진 글로, **글**은 앞뒤 공백을 지운 뒤 ASCII 숫자만일 때만 값(앞자리 0 그대로 — 글로 비교), null·빈 글·그 밖 꼴은 「칸 없음」(그 문서는 잇지 않음). ㉠ 승인 정제 전수: 판례 원천·115 는 정수, 행정법·형사법 원천은 숫자 글(앞자리 0·앞뒤 공백 0 건 — 정수 비교와 결과 같음). ㉠ 표본: 115 판결(`aihub_115:prec:*`)·행정법 원천 판결(`aihub_admin:prec:*`)에 `판례일련번호`, 판례 원천에 `판례정보일련번호`(판례 원천의 `판례일련번호` 칸은 비어 있음).
- **확인(두 쪽에 칸이 모두 있을 때만 — 하나라도 없으면 그 항목은 확인 생략)**: ① 사건번호 = `src.사건번호` 를 NFC 뒤 모든 공백을 지운 글이 같음 **또는** 규칙 **`case-set-1`** 의 두 집합이 모두 비지 않고 한쪽이 다른 쪽에 포함(〔2026-12-03 Q-rel-5 답 — §46.10〕 병합 사건 꼴 「2009다10638,10645」 ↔ 「2009다10638」). `case-set-1`: NFC 뒤 모든 공백과 괄호 `(…)` 안 글(「(병합)」·「(반소)」 등)을 지우고 `,`·`·` 로 나눈 조각마다 ⓐ `숫자 2~4 + 한글 1~5 + 숫자` 에 온전히 맞으면 사건번호 하나(그 앞 두 부분을 「앞머리」로 기억) ⓑ 숫자만이면 직전 앞머리 + 그 숫자 ⓒ 빈 조각은 건너뜀 ⓓ 그 밖(앞머리 없는 숫자 포함)이 하나라도 있으면 그 값의 집합은 빈 집합(글 같음만 남음) ② 선고일 = `src.선고일자` 를 규칙 **`date-norm-1`** 로 (연, 월, 일) 로 바꿔 같음. `date-norm-1`: 앞뒤 공백과 끝의 「.」을 지운 뒤 ⓐ 숫자 8자 `YYYYMMDD` ⓑ `YYYY` 구분 `M` 구분 `D`(구분 = `-` `.` `/` 하나와 그 뒤 공백 0개 이상, 월·일 한두 자리) ⓒ `YYYY년 M월 D일`(공백 자유) 셋 가운데 하나에 온전히 맞고 실제 달력 날짜일 때만 값 — 그 밖은 「읽지 못함」. 법원명은 대조하지 않음(보고만 — ㉡ 법원 불일치 427쌍은 표기 차이로 보임, 판정 근거 아님).
- **처분**: 잇기 + 확인을 지난 지울 쪽 문서를 학습에서 뺌(남길 쪽 하나만 남음). 확인 실패(사건번호 다름 · 선고일 다름 · 선고일 읽지 못함)는 **둘 다 남김**(다른 사건일 수 있음 — 사유별로 셈). 남길 쪽 문서가 거름(보존 목록·차단·정제 표시·원천 제외)으로 빠졌으면 지울 쪽도 뺌(같은 판결이 다른 이름으로 들어오지 않게 — 사유 `keeper_excluded.<거름 이름>`). 남길 쪽에 그 번호가 없으면 남김(`no_keeper`).
- **순서**: 거름(보존·차단·표시) 뒤, 문서 표집·등급 판정 앞 — 표집이 같은 판결의 두 사본 가운데 하나를 고르는 일이 없게(남길 쪽 하나가 표집 단위).
- **measure `mix.cross_dup`**(준 run 만): `{rule: "xdup-1", keeper, date_rule: "date-norm-1", case_rule: "case-set-1", sources{<원천>: {docs_with_link, linked, confirmed{both, case_number_only, date_only, serial_only}, case_set_inclusion, dropped{docs, unique_tokens}, kept_mismatch{case_number, date, date_unread}, keeper_excluded{<거름>: docs}, no_keeper, court_differs}}}` — 〔2026-12-03 Q-rel-2 답 — §46.10〕 `confirmed` 넷은 서로 배타(합 = 확인 통과 수): both = 사건번호·선고일 둘 다 대조해 같음 · case_number_only = 사건번호만 대조(선고일이 어느 쪽에 없음) · date_only = 선고일만 대조 · serial_only = 둘 다 생략(번호만으로 이음). `case_set_inclusion` = 확인 통과 가운데 사건번호 글은 달랐고 `case-set-1` 포함으로 같다고 본 수(both·case_number_only 의 부분) · 사후 검사 **`mix.cross_dup_recount`**(뺀 문서 id 가 `docs.jsonl.zst` 에 없음 · 다시 셈 같음).
- **v1·정제와의 관계**: 정제 `clean-marks` 의 근접 중복 규칙(prep `dedup.legal_identity` — 선고일 글자 비교)은 바꾸지 않는다(봉인·승인 산출 — D2-0048 다른 단계 상태를 바꾸지 않음). 정제가 날짜 정규화를 들이는 일은 정제 계약의 다음 판 안건(조율자 — 보고만).

### 46.4 `aqa-1` — 담금질 문답 실현 몫(파라미터 `anneal_qa_share`) · 꼴 묶음 상한(파라미터 `qa_form_group_caps`)

- **`anneal_qa_share`**(실수 (0, 1) · `closed_book_qa` 참일 때만 — 아니면 `param_invalid`): 담금질 구간의 문답 토큰 ÷ 담금질 구간 전체 토큰(원문 + 문답 + 경계)을 이 값에 맞춘다. 구간 경계 규칙(`anneal_share`)은 그대로. **붙이는 차례만 바뀜**: 담금질 구간 등장에 먼저 붙이고(목표에 닿으면 멈춤), 남은 풀로 주 구간을 지금 규칙(`instruction_mix_per_1k.main`)대로. 고르기 규칙(같은 원문의 문답은 그 원문이 나온 뒤 — `sha256-doc-phase-after-1` · 등장마다 다른 문항 · 반복 상한 `instruction_mix_max_repeats` · 꼴 상한)은 그대로. 이 run 에서 `instruction_mix_per_1k.anneal` 은 쓰지 않음(받은 값을 measure 에 「대체됨」으로 적음 — 조용히 버리지 않음).
- 실현 몫 < 값 − `share_tolerance.share_abs` 이면 **`share_unmet`**(끝 코드 그대로 — 산출 없음): 메시지에 실현 몫 · 모자란 토큰 · 꼴별 남은 풀 · 걸린 상한을 적음. 처분(사람·조율자 — 도구가 고르지 않음): 표집 몫을 올림(총 토큰이 늚) · 목표를 낮춤(사람 결정 D2-0948 [3] 을 바꾸는 일 — Q2) · 반복 상한(사람 값 D2-0523)을 바꿈(Q2).
- **`qa_form_group_caps`**: `{<묶음 이름>: {forms: [꼴…], max_share: float}}` — 묶음 안 꼴들의 **합** 건수 몫 상한(셈 단위 = 건수 `synth.qa_share_unit` · 원천 갈래별 풀 안 — `qa_type_caps` 와 같은 자리에서 셈, 둘 다 지켜야 함). 상한은 오차 없음(넘으면 실패 — §19 Q2-177). 원천마다 지키면 전체도 지킴.
- **measure `mix.qa_anneal`**(값을 준 run 만): `{rule: "aqa-1", target, realized, qa_tokens, phase_tokens, shortfall_tokens, per_1k_anneal_replaced: <받은 값>, by_form{<꼴>: rows}}` · **`mix.qa_form_groups`**(준 run 만): `{<묶음>: {forms, max_share, realized_share, dropped_rows}}`. 사후 검사 **`mix.qa_anneal_share`**(문서 장부로 다시 셈 — 목표 ± 오차 안) · **`mix.qa_form_group_caps`**(원천 갈래마다 다시 셈 ≤ 상한).

### 46.5 파라미터 · 판 · 호환 · 낡음

〔2026-12-03 Q-rel-1 답 — §46.10〕 아래 넷은 명령 **`blend-relevance`** 의 파라미터다(`blend` 는 받지 않음). `relevance` 는 `blend-relevance` 에서 필수, 나머지 셋은 선택(설정에 값이 있으면 설정 읽기 장치가 배선 빠짐을 `config_value_mismatch` 로 잡음).

| 파라미터 | 타입 | 기본 | 설정 키(레시피) |
|---|---|---|---|
| `relevance` | 객체(§46.2) — `blend-relevance` 필수 | 없음 | `cpt.relevance_pilot.relevance` |
| `cross_source_judgments` | 객체(§46.3) \| 없음 | 없음 | `cpt.relevance_pilot.cross_source_judgments` |
| `anneal_qa_share` | 실수 \| 없음 | 없음 | `cpt.relevance_pilot.anneal_qa_share` |
| `qa_form_group_caps` | 객체 \| 없음 | 없음 | `cpt.relevance_pilot.qa_form_group_caps` |

- ~~`epochs_max`·`epochs_group` 은 `relevance` 가 있을 때 받지 않도록 **선택**으로 바꿈~~ → 〔2026-12-03 Q-rel-1 답〕 명령으로 가름: `blend` 는 판 13 그대로(둘 다 받아야 함 — 없으면 `param_invalid`), `blend-relevance` 는 둘을 받지 않음.
- `contract_version` 13 → **14**(`blend` 에 규칙 셋 — 준 run 의 산출 바이트가 다름). 새 파라미터를 주지 않은 `blend` 는 출력 규칙 판 11 그대로(본문·manifest 에 11 — `RULES_V11_CONTRACT_VERSION`), `[compat] commands` 는 이미 `blend` 를 담음 → 끝난 `blend_main`·`blend_pilot` 산출이 낡지 않음(골든 — 판 13 코드와 판 14 코드의 같은 fixture `blend` 산출 content_id·measures(시간 칸 밖)·resolved_config 같음).
- `[config_reads]`: ~~`read = "blend:<파라미터>"`~~ 〔2026-12-03 Q-rel-1 답 — §46.10 이 이김〕 `owned` 에 `cpt.relevance_pilot` 를 더하고 잎 처분 — `relevance`·`cross_source_judgments`·`anneal_qa_share`·`qa_form_group_caps`·`doc_sample_share` = `read = "blend-relevance:<파라미터>"`, `blend_ready` = `elsewhere = "recipe"`(배선 스위치 — 레시피 `enabled_by` 를 spine 이 읽음. `other` 는 「mix 의 다른 명령」 뜻이라 쓰지 않음), `lr_peak`·`decay_floor` = `elsewhere = "cpt"`. 그리고 지금 `blend:<p>` 를 읽는 모든 잎의 `read` 목록에 `blend-relevance:<p>` 를 더함 — **`cpt.epochs_max`·`cpt.epochs_group` 만 빼고**(그 두 잎은 `blend:` 하나 그대로). **구현 커밋 전에는 소유 접두에 없어 지금 run 의 `config.owned_keys_read` 가 이 잎을 보지 않음**(설정 잎을 먼저 실키로 둔 까닭).
- 커밋 조건: mix run 실행 중 아님 · `pmodel status` mix 단계 전후 낡음 0.

### 46.6 config(이 회차 실키 — `cpt.relevance_pilot`, 값은 config 한 곳)

`recipes/police/config/cpt.yaml` `cpt.relevance_pilot` 덩이가 정본(값을 여기에 다시 적지 않음). 〔2026-12-03 §49 가 고침 — 경찰 문서 표집 1.0 · 새 등급 경찰 관련 법령 · 019 규칙 둘 · run 표집 몫과 다시 맞추는 식. 아래 수는 판 14 첫 배선 때〕 등급 여덟(형사 판결 3 · 핵심 법령 4 · 경찰 소관 행정규칙 4 · KCI 2 · 경찰 문서 3 · 간접 1 · 무관 1 · 행정규칙 첨부 0 — D2-0575 그대로), 규칙 여덟 · 원천 기본 열셋, 핵심 법령 명단 38(조사 문서에 이름이 실린 15 = data-engineer 확인 · 나머지 23 = 설계자 제안 「조율자 확정」 — 23 모두 `law-clean` 승인 산출의 `법령명_한글` 에 실재 ㉠ 2026-12-03), 경찰 소관 부처 넷(경찰청·해양경찰청 = data-engineer 셈 · 법무부·대검찰청 = 조사 §3 안 A 표 「조율자 확정」), 원천 간 중복(남길 쪽 판례 · 지울 쪽 115·행정법·형사법 원천 — 사람 물음 [4] 의 변수 정의), 담금질 문답 0.25 · 번호/제목 묶음 0.10, 표집 몫(조율자가 첫 실행의 `mix.tokens_total` 로 1.6억 ± 10% 에 맞춤 — §46.8).

### 46.7 구현 회차 MX-rel(tool-builder mix + test-engineer 분리 — 이 회차는 코드 없음)

`params.py`: `BlendParams` 에 네 칸(선택 · strict — `Relevance{classes, lists, rules, source_default}` · `CrossSourceJudgments{keeper, sources}` · `anneal_qa_share` · `qa_form_group_caps: dict[str, FormGroupCap{forms, max_share}]`) · `epochs_max`·`epochs_group` 선택 + 상호 배타 검사 · 없으면 dump 에서 빠짐(열쇠 불변). `blendmix.py`: ① 거름 뒤 `xdup-1`(원천 칸 잇기 · `date-norm-1` 순수 함수 · 처분 · 셈) ② 등급 판정 `rel-1`(순수 함수 — `GroupMember` 판정과 같은 점 경로 읽기 · 공백 지운 비교 · 목록 × 꼬리) → 등장 수 · 등급별 표집 문턱 ③ 문답 붙이기 차례(담금질 먼저 · 목표에서 멈춤) · 묶음 상한(`_cats` 에 묶음 범주 더함 — `qa_type_caps` 셈과 같은 자리) ④ `docs.jsonl` `relevance_class` · `blend.json relevance` · measure 넷 · 사후 검사 넷(`checks.py` · `tool.toml` postcheck · `meaning.py` 사본). `tool.toml`: 판 14 · `[config_reads]`(§46.5) · measure 줄 넷 · postcheck 넷. **시험**(test-engineer): ⓐ 골든 — 새 파라미터 없는 `blend` 산출이 판 13 코드와 바이트 같음 ⓑ `rel-1` — 칸 둘 「그리고」·값 목록·목록 × 꼬리(시행령)·공백 차이·칸 없음 = 기본 등급·`source_unassigned`·`epochs` 0 = 뺌·`relevance` + `epochs_max` = `param_invalid` · 등급 `sample_share` 1.0 이면 그 등급 문서 전부 ⓒ `xdup-1` — `1984-12-26` ↔ `19841226` ↔ `1984. 12. 26.` 같음 · `1984-13-01` 읽지 못함 → 둘 다 남김 · 사건번호 공백 차이 같음 · 다름 → 둘 다 남김 · 남길 쪽이 보존 목록으로 빠짐 → 지울 쪽도 빠짐 · 남길 쪽 없음 → 남김 · 표집 전 처분(표집 seed 를 바꿔도 같은 판결 두 사본이 함께 남지 않음) ⓓ `aqa-1` — 담금질 실현 몫이 목표 ± 오차 · 풀 모자람 → `share_unmet`(메시지 칸) · 주 구간이 남은 풀만 씀 · per_1k.anneal 「대체됨」 기록 ⓔ 묶음 상한 — 번호·제목 합 ≤ 0.10(원천 갈래마다) · 넘김 손잡이 → 사후 검사 실패 ⓕ 음성 대조 — 손잡이로 등급을 하나 틀리게 쓰면 `mix.relevance_recount` · 뺀 판결 하나를 되살리면 `mix.cross_dup_recount` ⓖ 실데이터 그림자(진짜 루트에 쓰지 않음): 레시피 run `blend_pilot_relevance gemma-4-12b-base` 입력으로 `mix.relevance`·`mix.cross_dup`·`mix.qa_anneal` 숫자를 data-engineer 보고와 대조(115 판결 같은 번호 43,470 문서 ㉡ · 확인 통과 몫 · 등급 몫). 어림 1.5~2 실작업일. 영향받는 도구: mix(코드) · cpt(코드 없음 — 받는 binidx 꼴 그대로) · types.toml 무변경(`binidx` 의 `docs.jsonl.zst` 칸은 주석 꼴 — 새 칸은 선택).

### 46.8 레시피 · 실행 순서(배선 이 회차)

- 새 단계 `blend_pilot_relevance` run `gemma-4-12b-base`(〔2026-12-03 Q-rel-1 답〕 레시피 `command: blend-relevance` — 구현 회차와 같은 커밋에서 바꿈 · 입력 = `blend_pilot` 의 같은 이름 run 과 같은 참조 · 같은 기반 판 토크나이저 — 기반 init 학습용) → 산출 **`blend-pilot-relevance-gemma-4-12b-base`**. 스위치 `cpt.relevance_pilot.blend_ready`(지금 false = 건너뜀 — MX-rel 커밋과 함께 조율자가 true).
- 순서: MX-rel 병합 → 스위치 true → `pmodel run blend_pilot_relevance`(CPU 약 10~15 분 어림 ㉡ `blend-pilot-gemma-4-12b-base` 실측 689초) → `mix.tokens_total` 이 1.6억 ± 10% 밖이면 조율자가 `doc_sample_share` ← 값 × 1.6억 ÷ 실현으로 고쳐 다시(〔2026-12-03 §49.2 가 고침 — 고정 몫을 뺀 식〕)(값 변경은 그 run 열쇠만) · `share_unmet` 이면 메시지의 처분을 사람에게 → data-engineer 검증(등급 몫·중복 처분 표본·문답 꼴) → 승인.

### 46.9 폐포 검사(이 회차)

| 검사 | 결과 |
|---|---|
| ① frozen 게이트 측정값 생산자 | 새 게이트 없음 |
| ② consumes 요구 ⊆ 생산자 checks | cpt 가 `train`(binidx)에 요구하는 것 — 같은 `blend` 명령의 산출이라 그대로(`binidx.*`·`manifest.files_sha256`·`binidx.exclusions_applied` 등). 새 사후 검사 넷은 도구 범위(`mix.` 접두) |
| ③ 단계 그래프 | `blend_pilot_relevance`(binidx) → `cpt_preflight_relevance_gemma`(preflight_report) → `cpt_pilot_full_relevance_gemma`(checkpoint_native final) → (cpt.md §15.48 `graft` 차이 꼴 — 주석 초안) `checkpoint_native` → `ev_cptit_delta_gemma`(eval_results ×5) |

### 46.10 계약 질문 답(§47.4 Q-rel-1~5 — 2026-12-03 contract-designer · 구현 회차 MX-rel2 대기)

> 근거: §47.4 질문 · `tools/mix/src/pmodel_mix/configreads.py`(설정 읽기 장치는 **mix 의 코드**와 그 사본을 읽는 pmodel-testing 배선 시험 — spine 이 아님) · §31.4 ①(같은 규칙에 설정 키만 다른 갈래 = 새 명령 — 「레시피의 `command:` 는 리터럴이라 갈래를 가르는 정당한 자리」) · D2-0048 · D2-0049 · ㉠ = 2026-12-03 승인 정제 산출의 `metadata.src` 칸을 이 회차가 직접 셈(글 본문은 보지 않음). 이 절이 §46.2~§46.8 과 겹치면 이 절이 이김.

**① Q-rel-1 — 새 명령 `blend-relevance`(설계 범위 — 선택지 (a)·(b)·(c) 아님)**

- **결정**: `blend` 와 같은 코드 길(blendmix)에 명령 이름만 넘기는 새 명령 `blend-relevance`. 판 14 의 네 파라미터(`relevance`·`cross_source_judgments`·`anneal_qa_share`·`qa_form_group_caps`)는 이 명령만 받는다 — `relevance` 필수, `epochs_max`·`epochs_group` 은 받지 않음(주면 `param_invalid`). `blend` 는 판 13 의 파라미터 그대로(네 파라미터를 주면 `param_invalid` — 메시지 「blend-relevance 명령 전용」, `epochs_max`·`epochs_group` 은 다시 필수). 그 밖의 규칙·입력·산출 타입(`binidx`)·measure·사후 검사는 §46.2~§46.4 그대로.
- **왜 (a)·(b)·(c) 가 아닌가**:
  - (a) 처분에 run 조건(when/unless): 값 대조가 받은 파라미터에 따라 켜지고 꺼진다 → 시범 단계에서 `relevance` 배선을 빠뜨리면 `cpt.relevance_pilot` 대조가 조용히 꺼지고 산출은 평범한 `blend`(판 11)로 나옴 — 장치가 막으려던 「설정을 읽지 않은 채 돎」이 그대로 생김. 사본 둘(`configreads.py`·pmodel-testing `mix_reads`)이 조건 문법을 새로 배워야 함.
  - (b) epochs 둘을 「대체됨」으로 받음: 쓰지 않는 값이 시범 run 의 열쇠에 들어가 `cpt.epochs_*` 를 고치면 시범 산출이 거짓으로 낡음 · §46.2 의 「두 표가 반복을 정하지 않게」 안전장치를 풂 · ⓑ 는 그대로 남음.
  - (c) 소유 접두 밖 그대로: 덩이 안 오타 키·읽지 않는 키를 아무도 잡지 않음(장치의 목적 「읽지 않는 설정 거부」에 구멍).
  - 새 명령은 지금 장치를 **문법 변화 없이** 쓰고 「명령 하나 = 설정 값 하나」를 지킨다. 배선을 빠뜨리면 `relevance` 필수로 시작 전에 멈춤. 다음에 본 혼합이 등급을 쓰기로 하면 그때 본 혼합 쪽 덩이를 정하는 결정과 함께 명령·덩이를 다시 정함(지금 정하지 않음).
- **낡음과의 관계**: 실행 열쇠에 드는 설정 값은 지금도 `params_from_config` 의 각 파라미터로 들어감(보기 `cfg_cpt` 는 `cache_ignore`) — `cpt.relevance_pilot` 값을 고치면 시범 run 의 열쇠가 바뀌어 낡음 판정에 이미 든다. 덩이를 소유 접두에 넣는 일은 낡음이 아니라 「읽지 않는 키 · 배선 값 어긋남」 거부를 위한 것.
- **판 번호**: **14 그대로**(판 안 정정 — 판 14 산출이 아직 하나도 없음 ㉠ 2026-12-03 `output/mix` 에 relevance 이름 0 · 시범 단계 스위치 false). `blend-relevance` 산출은 본문·manifest·도구 키에 14, `blend` 는 11 그대로(`RULES_V11_CONTRACT_VERSION`). `[compat] commands` 그대로(`blend` 있음 · `blend-relevance` 는 끝난 산출이 없어 넣지 않음).
- **승인 blend 둘(`blend-pilot-gemma-4-12b-base`·`blend-main-gemma-4-12b`)**: 저장된 params 에 네 파라미터가 없고 epochs 둘이 있음 → `blend` 가 받는 파라미터·본문·판 11 모두 같음 → 열쇠 성분 불변(소스 지문만 바뀜 — `[compat]` 의 `blend`). 구현 회차가 §47.5 골든(판 13 코드 대 새 코드 `blend` 산출 바이트)과 「승인 두 산출의 저장 params → 새 코드 resolved_config = 저장 본문」을 다시 돌려 보이고, 커밋 전후 `pmodel status` mix 단계 상태가 같음을 확인.
- **설정 읽기 처분**: §46.5 의 고친 글(`read = "blend-relevance:<p>"` · `blend_ready` = `elsewhere = "recipe"` · `blend:` 를 읽는 모든 잎에 `blend-relevance:` 를 더하되 `cpt.epochs_max`·`cpt.epochs_group` 만 뺌).
- **레시피**: `blend_pilot_relevance` 의 `command: blend` → `blend-relevance` — 구현 커밋과 **같은 커밋**(먼저 바꾸면 레시피 검증이 모르는 명령으로 거부). `params_from_config` 는 그대로(이미 epochs 둘이 없고 `doc_sample_share` 는 `cpt.relevance_pilot` 덩이).

**② Q-rel-3 — 판례 일련번호·선고일이 정수**: 구현(§47.3 ①)을 그대로 계약에 적음(§46.3 「잇기」 글). ㉠ 행정법 원천 숫자 글 21,925 · 형사법 원천 36,590 — 앞자리 0·앞뒤 공백 0 건이라 글 비교와 정수 비교의 결과가 같음. 선고일 정수(판례 원천 `19841226` 꼴)는 십진 글로 읽은 뒤 `date-norm-1` ⓐ 에 맞춤.

**③ Q-rel-2 — 확인 셈을 넷으로**: `confirmed{both, case_number_only, date_only, serial_only}`(배타 — §46.3 measure 글). 까닭: 데이터 검증이 「번호만으로 뺀 몫」을 따로 표본해야 함(행정법·형사법은 전부 번호만 ㉡ §47.6) — 칸 하나만 대조한 쌍을 번호만과 섞으면 표본 틀이 흐려짐.

**④ Q-rel-5 — 사건번호 확인을 `case-set-1` 로 넓힘(설계 범위 — 「같은 판결」 판정 규칙, 사람 결정 [4] 의 뜻 안)**: 글 같음 **또는** 펼친 집합 포함(§46.3 확인 ①). ㉠ 셈(승인 정제 115 × 판례 원천, mix 거름 전이라 산출 셈과 조금 다름): 이은 115 문서 48,993 · 사건번호 글 같음 45,317 · 글 다름 3,676(선고일 같음 1,859 · 남길 쪽 선고일 null 1,817) → `case-set-1` 포함으로 확인 **1,849 — 모두 선고일이 `date-norm-1` 로 같음**(꼴: 「2009다10638」↔「2009다10638,10645」 · 「2002고단111」↔「2002고단111, 2002고단719(병합)」) · 여전히 다름 1,827(선고일 같음 10 · 1,817 은 남길 쪽 선고일 null — 번호 충돌로 보이는 무리, 지금처럼 둘 다 남김). 정제 `dedup.legal_identity` 의 정규식은 「2009다10638,10645」 를 한 덩이로 묶어 펼치지 않아(그대로 쓰면 포함이 80 쌍만 걸림 ㉠) 사본하지 않고 `case-set-1` 을 새로 둠. 정제는 바꾸지 않음(D2-0048).

**⑤ Q-rel-4 — 목록 밖 사건 종류**: 설정 `cpt.relevance_pilot.relevance.rules` 의 115 두 규칙에 세부 꼴을 더함 — 사람 결정 [1]·[2] 의 이름 「형사」「민사」「가사」를 그대로 적용(새 사람 값 아님). ㉠ 승인 정제 115 문서 수: 형사_교통 178 · 형사_폭행 120 → 형사 판결(3바퀴) · 가사_상속 142 · 가사_이혼 495 · 가사_재산분할 68 · 제조물_책임_민사 37 → 무관. 결정에 이름이 없는 근로_*(328)·기업_*(836)·국가배상(173)·행정·행정_*·행정강제(1,031)는 원천 기본(간접) — 간접·무관 모두 1바퀴라 학습량은 같고 층 보고만 다름. 판례 원천의 목록 밖 값(선거,특별 8 · 보호 7 · 신청 1 · null 2)도 기본(간접). (§47.4 의 「가사_상속 2,594」는 이 셈의 142 와 다름 — 셈 단위가 다른 것으로 보임, 「`counts.json`·건조 실행 보고를 직접 확인」.)

**⑥ 후속 구현 범위(회차 MX-rel2 — tool-builder mix + test-engineer 분리, 어림 0.5~1 실작업일)**

1. 명령 `blend-relevance`: `tool.toml` `commands` · `[[consumes]]`/`[[produces]]` 의 `commands` 목록에서 `blend` 가 있는 곳마다 더함 · cli 설명·`--corpus-dir` 붙임 · 파라미터 분기(위 ①) · blendmix 의 명령 이름(본문 `command`·부분 산출 이름·measure 이름 집합·사후 검사 분기) · `contract_of` = 14.
2. `[config_reads]`: §46.5 처분 + `configreads.py` 사본 동기(`toolspec --sync-copies`).
3. `xdup-1`: `case-set-1` · `confirmed` 넷 · `case_set_inclusion` · `case_rule` · `meaning.py` 사본.
4. 시험: `test_mix_rel` 의 판 14 갈래를 `blend-relevance` 로 · `blend` + 네 파라미터 = `param_invalid` · `blend-relevance` + epochs = `param_invalid` · `relevance` 빠짐 = `param_invalid` · 설정 읽기: `blend` run 은 `cpt.relevance_pilot` 값과 무관하게 통과, `blend-relevance` run 은 epochs 두 잎과 무관하게 통과, 덩이에 모르는 잎 → `config_key_unread` · `case-set-1` 단위(위 두 꼴 · 괄호 · 앞머리 없는 숫자 → 빈 집합 · 다른 번호 → 다름) · `confirmed` 배타 합 · pmodel-testing `test_recipe_rw_mix_wiring.p_config_reads` 의 단계 목록에 `("blend_pilot_relevance", "blend-relevance")`(test-engineer) · 판 14 골든·승인 두 산출 resolved_config 대조 다시.
5. 같은 커밋: 레시피 `command` 바꿈 · 커밋 전후 `pmodel status` mix 단계 같음(낡음 0) · `blend_pilot_relevance` 건조 실행이 §47.6 의 진단(보기에서 잎 빼기) **없이** 시작 전 검사를 통과.

영향받는 도구: mix(코드) · pmodel-testing(배선 시험) · 레시피(같은 커밋). spine·types.toml·cpt 무변경.

## 47. 구현 절 — 판 14 회차 MX-rel(§46 — `rel-1`·`xdup-1`·`aqa-1`·꼴 묶음 상한)(2026-12-03, tool-builder — 장부 D2-0948·D2-0954) — 계약 문안은 §46 그대로, 이 절은 구현이 정한 것과 남은 물음

> 코드: `tools/mix/src/pmodel_mix/relmix.py`(새 — rel-1 판정기·date-norm-1·xdup-1 처리기·measure 셈, 사후 검사도 같은 함수) · `blendmix.py`(읽기·계획·쓰기·사후 검사 넷) · `params.py`(`Relevance`·`CrossSourceJudgments`·`FormGroupCap` · `BlendParams` 칸 넷) · `checks.py`(`BLEND_V14_MEASURES`·`blend_measure_names`) · `__init__.py`(`CONTRACT_VERSION = 14` · `RULES_V13_CONTRACT_VERSION = 13`) · `ovmix.py`(sft-overlay 13 고정) · `tool.toml`(판 14 · measure 넷 · postcheck 넷 · `[parameters]` 생성 · `[config_reads]` 는 **§46.5 의 relevance_pilot 처분을 넣지 않음** — Q-rel-1) · 사본(`meaning.py`). 자기 시험 `tools/mix/tests/test_mix_rel.py`(37) · 재료 `rel_fixture.py` · 판 번호·이름 집합을 단언하던 옛 시험 둘(`test_census` measure 합집합 · `test_mix_ov2_contract` 판 13 → 14)을 고침.

### 47.1 v1 에서 가져온 것 · 버린 것(D2-0054 — v1 `pipeline/stages/s02_clean/config.yaml` `natural_key`·`s01_acquire/run.py` 사건 종류 주석을 읽음)

- 가져온 것: 판례 **일련번호를 자연 열쇠**로 씀(v1 `natural_key.precedent` = 판례정보일련번호) · 「사건 종류는 원천 라벨 칸이 정본, 다른 칸·디렉터리로 짐작하지 않음」(v1 s01 주석 — 2026-08-29 오독 사고).
- 버린 것: v1 은 번호를 본문 머리 줄 정규식(`^- 판례정보일련번호:`)으로 읽고 원천 **안** 열쇠로만 씀 → v2 는 정제 문서의 원천 칸(`metadata.src`)만 읽고 원천 **사이**를 이음. v1 에는 과목 관련성 등급·담금질 문답 몫에 대응하는 모듈이 없음(가져온 것 없음).

### 47.2 판 번호 · 호환

- 판 14 파라미터 넷 가운데 하나라도 준 blend run 만 본문·manifest·도구 키에 **14**(`blendmix.contract_of`), 안 준 run 은 **11** 그대로. 새 파라미터가 None 이면 본문에서 빠짐 → 판 11 열쇠 그대로.
- `sft-overlay` 는 출력 규칙이 판 13 그대로라 **13 고정**(`RULES_V13_CONTRACT_VERSION` — `RULES_V12` 와 같은 짜임). `[compat] commands` 는 바꾸지 않음(blend 이미 있음).
- measure 이름 집합: 안 준 run = `BLEND_MEASURES` 그대로(판 11 measures 바이트) · 준 run = 그 파라미터의 measure 만 더함(`checks.blend_measure_names`). `CPT_MEASURES` 에서 넷을 뺌. `logs/measures_meaning.json` 은 실제 낸 이름만.

### 47.3 설계 범위 안의 결정(장부 「설계 범위 안의 결정」 후보 — 조율자가 올림)

1. **일련번호·선고일이 정수인 원천**(㉠ 2026-12-03 승인 정제 전수: 판례 원천 `판례정보일련번호` 121,708 전부 정수 · `선고일자` 정수 8자리 92,633 · null 29,075 / 115 판결 `판례일련번호` 53,751 전부 정수 · `선고일자` 글 `YYYY-MM-DD` / 행정법·형사법 원천 `판례일련번호` 숫자 글, 사건번호·선고일 칸 없음): 정수(불 아님)는 십진 글로 읽음 — 계약 「둘 다 숫자 글」을 글자 그대로 하면 115 가 하나도 잇기지 않음. 글은 앞뒤 공백을 지운 뒤 ASCII 숫자만일 때만 값(앞자리 0 그대로). null·빈 글은 「칸 없음」(확인 생략).
2. **확인 셈 `confirmed{both, serial_only}`**: both = 사건번호·선고일 **둘 다** 대조해 같음, serial_only = 둘 가운데 하나라도 생략(칸 하나만 대조한 쌍 포함 — 계약 열쇠 둘에 맞춤). 판례 원천 선고일 null(29,075)인 남길 쪽과 이은 115 판결은 사건번호만 대조 → serial_only.
3. **남길 쪽 색인**: 남길 쪽 원천을 첫 문서로 가진 정제 입력을 먼저 읽음(안정 정렬 — 그 밖의 순서 그대로, 산출 바이트는 입력 순서와 무관 ㉠ 계획이 해시 순). 같은 번호가 둘이면 앞의 것. 지울 쪽 문서를 본 뒤 남길 쪽 문서가 오면(한 입력에 원천이 섞임) 시작 전 `input_invalid`. 남길 쪽 거름 결과(사유)까지 색인 → `keeper_excluded.<거름>`.
4. **처분 순서**: 확인을 먼저 보고(어긋나면 둘 다 남김), 지나면 남길 쪽이 거름으로 빠졌어도 지울 쪽을 뺌(`keeper_excluded` 는 `dropped` 의 부분). `court_differs` = 뺀 쌍 가운데 두 쪽 법원명(공백 지움)이 다른 수. `dropped.unique_tokens` = 뺀 문서 글 전체를 한 번 토큰화한 수(조각 경계 없음).
5. **장부 사유** `cross_dup`(문서 — 거름 사유 바로 뒤) · 그 문서의 문답은 문항 장부 `cross_dup`(준 run 만 — 수지 대사 in = out + Σ dropped 유지).
6. **rel-1 꼴**: `classes`·`lists`·`rules`·`source_default` 넷 다 필수(빈 표는 `{}`·`[]` — spine 생성기 `toolgen` 이 사전 기본값을 셀 수 없음), `when` 은 칸 하나 이상·값 목록 하나 이상, 규칙·기본의 등급 이름·목록 이름이 표에 없으면 `param_invalid`. 설정 열쇠 `class`·`list` 는 별칭으로 받고 냄(본문·설정 대조가 설정 글자 그대로). 등급이 곧 반복 그룹(`docs.jsonl` 의 `group` = `relevance_class`), 등급 epochs 도 `synth.rephrase_min_original_occurrences` 하한(0 제외)을 지킴.
7. **저관련 판례 상한(D2-0523)**: relevance 가 있으면 저관련 판정·분모 모두 판례 **원천** 문서(문서마다 자기 등급 epochs) — §46.2.
8. **measure `mix.relevance` 의 문서 수**는 모두 **산출에 든** 문서(첫 원문 등장) 기준 — `docs.jsonl` 에서 다시 셀 수 있게. 표집으로 빠진 문서는 장부(`doc_sample`)에.
9. **aqa-1 붙이는 차례**: 담금질 등장·조각을 계획 순서로 **한 바퀴에 하나씩** 돌며 붙임(앞 등장에 몰리지 않게) — 목표 셈 = 문답 토큰 ≥ 목표 × (원문 + 경계 + 문답) ÷ (1 − 되새김 몫)(되새김이 0 이면 정확). 꼴 몫·묶음 상한은 **주 구간 쓰임부터** 덜어냄(같은 구간 안은 고르기 열쇠 순 — 「담금질 먼저」) → 담금질은 상한 안에서 목표까지 다시 채움 → 주 구간은 지금 다시 채움 규칙. `mix.shares.qa_per_1k.anneal` 행은 `kind = "replaced"`(enforced false — 상한 대조 없음, 실현 칸은 그대로). share_unmet 메시지 = 실현·모자란 토큰·꼴별 남은 풀(담금질 조각 풀 가운데 반복 상한 전 문항)·걸린 상한(덜어낸 쓰임 — 넘은 갈래별)·처분 셋.
10. **꼴 묶음 상한**: `_cats` 에 `group.<묶음>` 갈래(묶음 안 꼴인 문항) — `mix.shares` 행 `qa_type.<원천 갈래>.group.<묶음>`(열쇠 `cpt.relevance_pilot.qa_form_group_caps.<묶음>.max_share`) · **정수 눈금 바닥 없음**(「오차 없음」 — D2-0578 ③ 바닥은 꼴·판정·2-hop 만) · `qa_items` 의 `cats` 에도 들어감(준 run 만). `forms` 에 꼴 표(GEN_FORMS·CPT_FORMS_V1)에 없는 이름이면 `param_invalid`(오타면 상한이 조용히 안 걸림).
11. **사후 검사 `mix.cross_dup_recount` 의 범위**: 산출 뒤 재검사는 지울 쪽 문서의 자기 거름(표시 뷰)을 다시 하지 않으므로 ① 원본 칸으로 다시 이은 「확인 통과」 문서가 산출에 하나도 없음 ② measure 항등식·장부 합 ③ 뺀 수 ≤ 원본 확인 수 · 실행 중이면 뺀 id 집합 ⊆ 원본 확인 집합. `mix.relevance_recount` 는 산출 문서마다 corpus 원본 칸으로 다시 판정(표시 뷰는 글·문서 집합만 바꿈 — metadata 같음).

### 47.4 계약 질문(contract-designer — 보고, 고치지 않음)

> 〔2026-12-03 contract-designer 답 — §46.10〕 Q-rel-1 = 새 명령 `blend-relevance`(선택지 (a)·(b)·(c) 아님 — 판 9 `sft-instruct-start` 선례) · Q-rel-2 = `confirmed` 넷으로 나눔 · Q-rel-3 = 구현 그대로 계약에 적음 · Q-rel-4 = 115 세부 꼴을 설정 규칙에 더함(결정 이름 그대로만) · Q-rel-5 = `case-set-1`(병합 사건 꼴을 펼친 집합 포함). Q-rel-6 은 D2-0955 로 처리됨(담금질 몫 0.10).


- **Q-rel-1(막힘 — 이대로 병합하면 `pmodel run blend_pilot_relevance` 가 시작 전 검사 `config.owned_keys_read` 에서 `config_value_mismatch`)**: 설정 읽기 장치는 「명령 하나 = 설정 값 하나」를 전제하는데, 같은 명령 `blend` 의 run 들이 서로 다른 덩이를 읽음. ⓐ relevance run 은 `epochs_max`·`epochs_group` 을 받지 않는데(§46.2 — 주면 param_invalid) 설정 `cpt.epochs_max`·`cpt.epochs_group` 잎의 처분이 `read = "blend:…"` 라 받은 값(기본 `{}`·null) ≠ 설정 → 실패(이 회차 코드로도 그대로 — 계약끼리 부딪힘). ⓑ §46.5 문안대로 `cpt.relevance_pilot` 을 소유 접두에 넣고 잎을 `read = "blend:<파라미터>"` 로 두면, 그 파라미터를 받지 않는 `blend_main`·`blend_pilot`(표집 몫은 `stop_rule.pilot_budget_share`)이 다시 돌 때 같은 실패 — ㉠ 이 회차가 문안대로 넣고 돌린 시험: mix `test_mix_v8`(표집 0.7 run 이 거부) · pmodel-testing `test_recipe_rw_mix_wiring::test_mix_config_reads_wired`(blend_main·blend_pilot 에 relevance 등 배선 없음 10 건). 그래서 **ⓑ 의 처분은 넣지 않고**(덩이는 지금처럼 소유 접두 밖 — 값 대조 없음) 나머지만 구현함. ⓐ 는 어느 쪽이든 남음. 선택지(고르지 않음): (a) `[config_reads]` 잎 처분에 run 조건을 둠(예 `{ read = "blend:epochs_max", unless = "blend:relevance" }` · relevance_pilot 잎 `{ read = …, when = "blend:relevance" }` — 그 조건일 때만 값 대조, 잎 셈은 그대로; configreads.check·toolspec 사본·pmodel-testing 배선 시험이 조건을 알아야 함) (b) relevance run 도 `epochs_max`·`epochs_group` 을 받되 「대체됨」으로 measure 에 적음(§46.2 param_invalid 철회 — ⓐ 만 풂) + relevance_pilot 덩이는 소유 접두 밖 그대로 (c) relevance_pilot 덩이를 소유 접두 밖에 두는 지금 상태를 정식으로 하고 ⓐ 는 (a)·(b) 가운데 하나. 시험 재료는 ⓐ 의 두 잎을 보기에서 빼서 돎(`rel_fixture.rel_views`), 실데이터 건조 실행도 같은 진단(§47.6).
- **Q-rel-6(사람 결정 거리 — 조율자가 올림)**: 담금질 문답 25%(D2-0948 [3])는 지금 재료로 닿지 않음(§47.6 — 실현 10.85%, 꼴 묶음 상한을 빼도 14.0%). 문답은 자기 원문 조각의 등장에만 붙고(고르기 규칙 그대로), 담금질 구간에 든 조각의 풀이 모자람 — 표집 몫을 올려도 원문과 풀이 함께 늘어 비율은 거의 그대로(어림 ㉢ 구조상). 계약 §46.4 의 처분 셋 가운데 「목표를 낮춤」이 실현 가능한 유일한 길로 보임(목표 0.10 이면 전 검사 통과 ㉠).
- **Q-rel-5**: 사건번호 확인이 글 같음이라 사건번호 표기가 다른 같은 판결을 남김 — ㉠ 115 「사건번호 다름」 3,572 가운데 표본 60 쌍의 글 유사도(글자 5-그램 Jaccard, NFC·공백 지움) 중앙 0.031·0.5 미만 32 → 절반쯤은 정말 다른 판결(번호 충돌 — 남기는 게 맞음), 나머지(p90 0.964)는 같은 판결로 보임(병합 사건번호 등 꼴 차이 ㉢ 짐작 — 글은 보지 않음). 사건번호를 집합 포함(정제 `dedup.legal_identity` 의 사건번호 집합 규칙)으로 넓힐지.
- **Q-rel-2**: `confirmed` 열쇠 둘에 「칸 하나만 대조」가 serial_only 로 섞임(§47.3 ②) — 셋으로 나눌지(예 `one_field`).
- **Q-rel-3**: 일련번호·선고일 정수 읽기(§47.3 ①)를 계약 문안에 적을지.
- **Q-rel-4**: 사건 종류 값이 `선거,특별`(판례 8 ㉠)·`가사_상속`(115 2,594 ㉠)·`제조물_책임_민사`(115 37 ㉠)처럼 목록 밖 꼴이면 규칙에 안 맞아 원천 기본(간접)으로 감 — 설정 `relevance.rules` 값 목록에 더할지(사람·조율자).

### 47.5 골든 · 호환(㉠ 2026-12-03)

- **합성 fixture 전후 대조**(`test_mix_rel.py::test_golden_no_v14_params_equals_v13_code` — 판 13 코드 = `git archive 4aa3d37 tools/mix/src tools/mix/tool.toml`, 닫힌 책 끔·켬 둘): 새 파라미터 없는 blend 의 bin·idx·`docs.jsonl.zst`·`qa_items`·`exposure`·`blend.json`·`resolved_config.yaml` 바이트 같음 · measures 는 시간 칸(`wall_seconds`·`peak_rss_mb`·`extrapolated_full`) 밖 같음 · manifest 판 11·params_hash 같음. content_id 는 measures.json 의 시간 칸을 담아 run 마다 달라 직접 비교하지 않음(시간 칸을 뺀 모든 파일이 같음 = 같은 출력 규칙).
- **음성 대조**: 판 14 사본에서 본문의 None 파라미터 하나(`anneal_qa_share`)를 빼지 않게 하면 같은 비교가 `resolved_config.yaml` 차이로 잡음 · `relevance_class` 칸을 늘 쓰게 하면 사후 검사 `mix.relevance_recount` 가 「안 준 run 에 칸 있음」으로 실행을 멈춤.
- **승인 산출(진짜 루트 — 읽기만, 그림자 루트 경유)**: `blend-pilot-gemma-4-12b-base`(ccddd243b7a1)·`blend-main-gemma-4-12b`(73d8481d3126) 의 저장된 params 로 판 14 코드가 짓는 resolved_config 본문 = 저장된 본문(판 11) — 열쇠 성분 불변. `blend-pilot-gemma-4-12b-base` 를 판 14 사후 검사로 다시 봄 → 문제 0(47.8초).

### 47.6 실데이터 건조 실행(㉠ 2026-12-03 — 시작 전 검사·계획까지, 산출 쓰기 없음 · 그림자 출력 루트 · 기록 글 출력 없음)

입력 = `blend_pilot` gemma-4-12b-base 두째 attempt 의 참조(별칭 지금도 같음 — 옮겨진 입력 0), 값 = 지금 config + 레시피 `blend_pilot_relevance` 배선. 진단 하나: 보기 `cfg_cpt` 에서 `epochs_max`·`epochs_group` 을 뺌(Q-rel-1 ⓐ). 시작 전 검사 338~352초 · 최대 RSS 11.4~11.5 GB.

| 항목 | 설정 그대로(목표 0.25 · 묶음 0.10) | 묶음 상한 뺌(보고용) | 목표 0.10(보고용) |
|---|---|---|---|
| 시작 전 검사 | **share_unmet**(aqa-1) | share_unmet | 통과 |
| 총 토큰(`mix.tokens_total` 어림 = 계획 합) | 165,858,907(목표 1.6억의 +3.7% — ±10% 안) | 167,287,427 | 165,570,067 |
| 구간 몫 main·anneal | 0.7997 · 0.2003 | — | 0.7998 · 0.2002 |
| 담금질 문답 실현(문답 / 구간 토큰) | **0.1085**(3,602,590 / 33,214,367) · 모자람 4,701,002 | 0.1400 · 모자람 3,687,598 | 0.1000 |
| 꼴 묶음(번호·제목) 실현 몫(전체) · 덜어낸 쓰임 | 0.0544 · 47,653 | — | 0.0527 · 35,978 |
| 층 몫(원문 등장 토큰) 직접·간접·무관 | 0.7006 · 0.1664 · 0.1330(111.5M · 26.5M · 21.2M) | — | 같음 |
| 저관련 판례 상한(0.10) | 2,316 문서 덜어냄 · 실현 0.09999 | — | — |

- 등급별(설정 그대로): 형사 판결 4,869 문서·원문 등장 38.75M(3바퀴) · KCI 1,879·50.26M(2) · 경찰 문서 109·9.31M(3) · 핵심 법령 82·4.36M(4 · 표집 1.0) · 경찰 소관 행정규칙 2,176·8.80M(4 · 1.0) · 간접 8,233·26.48M · 무관 9,547·21.16M · 행정규칙 첨부 0. 원천 기본으로 정한 문서: 115 3,055 · 형사법 3,063 · 행정법 2,282 · 판례 1,858 · 행정규칙 4,337 · 법령 477 · 019 561 · KCI 1,879 · 경찰 문서 109.
- **원천 간 같은 판결(xdup-1)**: 115 — 번호 있음 52,810 · 잇김 48,108 · 뺌 44,529(둘 다 대조 44,529 · 고유 123,967,582 토큰) · 남김: 사건번호 다름 3,572 · 선고일 다름 7 · 읽지 못함 0 · 남길 쪽 없음 4,702 · 남길 쪽이 거름으로 빠져 함께 뺌 35 · 뺀 쌍 가운데 법원명 다름 5,950. 행정법 — 번호 21,263 · 잇김·뺌 10,493(사건번호·선고일 칸이 없어 모두 번호만 — serial_only) · 29.35M 토큰. 형사법 — 번호 36,330 · 잇김·뺌 6,150(serial_only) · 31.41M. ㉡ data-engineer 「115 같은 번호 43,470」은 승인 혼합(blend_main — 저관련 덜어냄 뒤 판례)과의 대조라 분모가 다름(여기 잇김 48,108 은 거름만 지난 판례 전부와).
- **잇기 표본 확인**(글자 5-그램 Jaccard — 수치만): 115 확인 통과 60 쌍 최소 0.829·중앙 0.939 · 115 선고일 다름 7 쌍 모두 0.91 이상(같은 판결로 보이나 규칙대로 남김) · 115 사건번호 다름 60 쌍 중앙 0.031(Q-rel-5) · 행정법 번호만 40 쌍 최소 0.703·중앙 0.874 · 형사법 번호만 29 쌍 최소 0.687·중앙 0.901 — 번호만으로 뺀 행정법·형사법 쌍도 같은 판결로 보임(번호 체계가 판례 원천과 같음).
- **표집 몫 보정**: 0.08 로 1.6억 ± 10% 안(+3.7%) — 고칠 필요 없음. 정확히 1.6억에 맞추려면 0.08 × 1.6억 ÷ 165,858,907 ≈ 0.0772(표집 1.0 인 두 등급·문답은 비례하지 않아 근사).


## 48. 구현 절 — 판 14 회차 MX-rel2(§46.10 ⑥ — 새 명령 `blend-relevance` · 설정 읽기 처분 · `case-set-1`·확인 셈 넷)(2026-12-03, tool-builder — 장부 D2-0956) — 계약 문안은 §46.10 그대로, 이 절은 구현이 정한 것과 남은 물음

> 코드: `checks.py`(`BLEND_REL`·`BLEND_COMMANDS` — 시작 전·사후 검사 분기) · `cli.py`(명령 설명·실행 분기 — 공통 인자 `--corpus-dir` 는 `add_run_args` 그대로) · `blendmix.py`(`Ctx.command` · `precheck(command=)` · `_value_findings` 명령별 파라미터 거부 · `body_and_key(command)` — 본문 `command`, blend-relevance 는 본문에서 `epochs_max`·`epochs_group` 뺌 · `run_blend(command=)` — 부분 산출 자리·`re_run` 줄 · 사후 검사는 두 명령 본문 모두 받음 · `cross_dup_recount` 머리 `case_rule`·확인 열쇠 넷·`case_set_inclusion` 항등식 · `relevance_recount` 목록 밖 등급 · `form_group_recount` 두 장부) · `relmix.py`(`CASE_RULE`·`CONFIRMED`·`case_set`·`case_same` · `confirm` 4-튜플) · `params.py`(설명 글) · `tool.toml`(명령 목록·입출력 선언 13 곳·`[config_reads]` — 소유 접두 `cpt.relevance_pilot`·잎 여덟·`blend:` 읽기 31 잎에 `blend-relevance:`(`cpt.epochs_max`·`cpt.epochs_group` 제외)·measure 뜻 줄 넷) · 사본(`configreads.py`·`meaning.py` — `toolspec --sync-copies`) · 레시피 `blend_pilot_relevance` 의 `command: blend-relevance`(같은 커밋). 시험: `tests/test_mix_rel.py`(판 14 갈래를 새 명령으로 · 명령 가름·설정 읽기·`case-set-1`·확인 넷 시험 더함) · `tests/blend_fixture.py`(`run_blend(command=)` — 주지 않으면 relevance 있을 때 blend-relevance) · `tests/rel_fixture.py`(보기에서 epochs 잎 빼던 진단 지움 · 중립 등급표) · Codex 독립 시험 `tests/test_blend_relevance_contract.py`(가지 `tester-20261203T131955Z` 4cdf34e 그대로 가져옴 — 고치지 않음) · pmodel-testing `test_recipe_rw_mix_wiring.py`(`p_config_reads` 에 `("blend_pilot_relevance", "blend-relevance")` + 명령 대조 · 음성 대조 셋).

### 48.1 v1 에서 가져온 것 · 버린 것(D2-0054 — v1 `pipeline/stages/s03_augment/_s03lib/metrics.py` 사건번호 슬롯 검증기를 읽음)

- 가져온 것: 「정규식만으로는 거짓 양성이 난다 — 패턴마다 검증기」(v1 2026-08-31 실측 교훈) → `case-set-1` 은 조각이 **온전히** 꼴에 맞을 때만 값이고, 하나라도 어긋나면 집합 전체를 비워 글 같음만 남김(넓히는 쪽으로 틀리지 않게).
- 버린 것: v1 의 사건부호 화이트리스트(대법원 재판예규 부호 목록)·연도 1945~2100 문턱 — v1 은 본문 속 아무 글에서 사건번호를 **찾는** 일이라 필요했으나, v2 는 이미 일련번호로 이은 쌍의 원천 칸 둘을 **대조**만 함(계약 꼴 `숫자 2~4 + 한글 1~5 + 숫자` 그대로). v1 에 병합 사건번호를 펼치는 규칙은 없음.

### 48.2 설계 범위 안의 결정(장부 후보 — 조율자가 올림)

1. **명령별 파라미터 거부의 「주면」 = 받은 꾸러미에 열쇠가 있음**(`model_fields_set`): blend-relevance 에 `epochs_max: {}`(빈 표)를 직접 줘도 `param_invalid`. blend 의 판 14 넷은 값이 null 이 아니면 거부(null 은 「안 줌」과 같음 — 판 13 본문 규칙).
2. **blend 의 `epochs_group` 다시 필수**: 판 13 과 같은 `param_value_missing`(설정 `cpt.epochs_group` 이 정해지지 않음 — 기본값으로 대신하지 않음). `epochs_max` 는 판 13 처럼 그룹마다 값이 있어야 함(기존 검사).
3. **blend-relevance 본문에서 `epochs_max`·`epochs_group` 을 뺌**(기본값 `{}`·null 도 싣지 않음) — 받지 않는 파라미터가 열쇠·본문에 보이지 않게. 판 14 산출이 아직 없어 바꿀 것 없음(㉠ `output/mix` 에 relevance 이름 0).
4. **부분 산출 자리**: blend 는 지금처럼 `_partial/<열쇠>/blend`, blend-relevance 는 `_partial/<열쇠>/blend-relevance`(열쇠가 달라 겹치지 않으나 이름으로도 가름).
5. **`case-set-1` 의 「한글」 = 완성형 음절 `가`~`힣`, 「숫자」 = ASCII 0~9**, 괄호는 짝이 맞는 `(…)` 만 지움(닫히지 않은 괄호는 그 밖 조각 → 빈 집합). 포함 판정은 두 쪽 원 글(공백 지우기 전)을 각각 `case_set` 에 넣음.
6. **확인 결과 차례**: 사건번호를 먼저 대조(다르면 바로 `kept_mismatch.case_number`), 다음 선고일. `case_set_inclusion` 은 사건번호 글이 다르고 포함으로 같다고 본 확인 통과 쌍(그 뒤 선고일에서 어긋난 쌍은 세지 않음 — 「확인 통과 가운데」).
7. **사후 검사 결함 둘 고침**(Codex 독립 시험이 잡음 — 기준선 실패 3 가운데 2): ⓐ `mix.relevance_recount` — 장부의 `relevance_class` 가 등급표에 없는 이름이면 KeyError 로 사후 검사가 멈췄음 → 문제 한 줄로 세고 measure 다시 셈에서는 그 줄을 뺌(어긋남으로 잡힘). ⓑ `mix.qa_form_group_caps` — 문서 장부(`docs` 의 `qa_ids`)로만 셌음 → 문항 장부(`qa_items` 의 `count`)로도 세어 두 장부가 묶음 꼴 문항에서 다르면 문제, 상한은 두 장부 각각으로 대조(문항 장부 하나만 고쳐 상한을 숨기지 못하게).
8. **시험 재료 중립 등급표**(`rel_fixture.neutral_relevance`): 판 14 의 다른 파라미터(xdup·aqa·groups)만 고른 시험은 보기의 `cpt.epochs_group`·`epochs_max` 를 그대로 옮긴 등급표(그룹 = 등급 · 원천 원소 = 원천 기본 · `{source, field, equals}` 원소 = 규칙)를 함께 줌 — 새 명령은 relevance 필수라 「relevance 없이 그 파라미터만」인 실행이 없고, 중립 표는 반복을 blend 와 같게 둠. Codex 시험(4cdf34e — §46.10 전 작성)의 relevance 없는 시험이 이 길로 돎.

### 48.3 골든 · 호환(㉠ 2026-12-03)

- **합성 재료 전후 대조**(〔2026-12-03 조율자 결정 Q-rel2-1 (a) — 장부 D2-0964 예정〕 골든 일곱(내 넷 · Codex 셋)은 measures 대조에서 `mix.config_reads` 를 빼고 「차이 = 새 소유 잎 수 read +48 · elsewhere +3」을 따로 단언 — 설정을 읽지 않는 sft-pick 은 두 쪽 다 칸 없음. 고친 뒤 mix 전체 481 통과·실패 0): `test_mix_rel::test_golden_no_v14_params_equals_v13_code`(판 13 코드 4aa3d37, 닫힌 책 끔·켬) — blend 산출의 bin·idx·`docs.jsonl.zst`·`qa_items`·`exposure`·`blend.json`·`resolved_config.yaml` 바이트 같음 · manifest 판 11·params_hash 같음 · measures 는 **`mix.config_reads` 한 칸만 다름**(read 89 → 137 · elsewhere 2 → 5). 같은 까닭으로 sft 쪽 [compat] 골든 둘(`test_mix_ovl::test_compat_sft_bytes_same_as_v11` · `test_mix_ov2::test_compat_sft_and_pick_same_as_v12` — read 91 → 139 · elsewhere 2 → 5)과 Codex 시험 `test_blend_relevance_contract::test_legacy_bytes`(둘)·`test_mix_ov2_contract::test_version_12_golden` 도 그 한 칸에서 실패. 까닭: §46.10 이 소유 접두에 `cpt.relevance_pilot` 을 더해, 설정 읽기 장치가 **모든 명령**에서 그 덩이 잎을 처분별로 셈(read +48 = relevance·cross_source_judgments·anneal_qa_share·qa_form_group_caps·doc_sample_share 아래 잎 · elsewhere +3 = blend_ready·lr_peak·decay_floor). 이 칸은 받은 설정 보기에 따라 원래 달라지는 보고(승인 blend 산출 넷 read 93 · 이 재료 89 ㉠)이고 실행 열쇠·낡음과 무관(아래 status 전후 같음)이나, 계약의 골든 글(§46.5 「measures(시간 칸 밖) 같음」 · §42·§44 의 sft·sft-pick [compat] 바이트 골든)과 부딪힘 → 시험 기준을 고치지 않고 올림.
- **승인 산출 둘(진짜 루트 — 읽기만, 그림자 루트 경유)**: `blend-pilot-gemma-4-12b-base`(ccddd243b7a1)·`blend-main-gemma-4-12b`(73d8481d3126) 의 저장 params → 새 코드 `body_and_key(blend)` 본문 = 저장 본문(판 11·command blend — 차이 0). 새 코드 사후 검사로 다시 봄 — §48.4 표 아래.
- **`pmodel status` 전후**(기준 = HEAD 730fc79 사본, 뒤 = 이 회차 worktree — 같은 진짜 출력 루트·읽기만): mix 단계 열(tiny_mix·token_census·compare_mix·sft_main·sft_instruct_start·blend_main·blend_pilot·mix_sft_pick_it5·mix_sft_overlay_it5·blend_pilot_relevance)의 상태·사유 줄이 pmodel.toml 경로 줄 밖 모두 같음(낡음 0 늘지 않음 — blend_main·blend_pilot 의 gemma-4-12b run 낡음은 앞서부터 있던 상류 토크나이저 변경).

### 48.4 실데이터 건조 실행(㉠ 2026-12-03 — 시작 전 검사·계획까지, 산출 쓰기 없음 · 그림자 출력 루트 · 기록 글 출력 없음)

입력·값 = 레시피 `blend_pilot_relevance` gemma-4-12b-base 계획(spine `plan_stage` 로 풂 — 배선 스위치 `blend_ready` 만 메모리에서 참) · 지금 config 그대로(담금질 0.10). **보기에서 잎을 빼는 진단 없이** 시작 전 검사 문제 0 — 354.6초 · 최대 RSS 11.48 GB.

| 항목 | 값 |
|---|---|
| 시작 전 검사 | 통과(문제 0) |
| 총 토큰(계획 합) | 164,986,166(1.6억의 +3.1% — ±10% 안) |
| 구간 몫 main·anneal | 0.7998 · 0.2002 |
| 담금질 문답 실현 | 0.1000(3,302,404 / 33,023,700) · 모자람 0 |
| 꼴 묶음(번호·제목) 실현 몫 · 덜어낸 쓰임 | 0.0526 · 35,943 |
| 층 몫(원문 등장 토큰) 직접·간접·무관 | 0.7029 · 0.1649 · 0.1322(111.45M · 26.14M · 20.96M) |
| 저관련 판례 상한(0.10) | 2,316 문서 덜어냄 · 실현 0.09999 |
| 115 확인 넷 both · case_number_only · date_only · serial_only | 46,283 · 0 · 0 · 0 |
| 115 `case-set-1` 로 더 뺀 문서(`case_set_inclusion`) | **1,754**(뺀 고유 토큰 123,967,582 → 130,802,508) |
| 115 남김 사건번호 다름 · 선고일 다름 · 읽지 못함 · 남길 쪽 없음 | 1,818 · 7 · 0 · 4,702 |
| 행정법 원천 · 형사법 원천(번호만 — serial_only) | 10,493 · 6,150 |

- 등급별 원문 등장 토큰(산출 문서): 형사 판결 38.72M(4,873) · KCI 50.26M(1,879) · 경찰 문서 9.31M(109) · 핵심 법령 4.36M(82) · 경찰 소관 행정규칙 8.80M(2,176) · 간접 26.14M(8,129) · 무관 20.96M(9,513).
- **`case-set-1` 표본 확인**(글자 5-그램 Jaccard — 수치만, 승인 정제 115 × 판례 전수 — mix 거름 전): 포함으로 새로 이은 쌍 1,849 가운데 60 쌍 최소 0.779 · p10 0.873 · 중앙 0.942(0.5 미만 0) — 같은 판결. 여전히 사건번호 다름 1,827 가운데 60 쌍 중앙 0.015 · 모두 0.5 미만 — 다른 판결(번호 충돌), 둘 다 남기는 것이 맞음. 수는 §46.10 ④ ㉠ 셈(1,849 · 1,827)과 같음.

### 48.5 계약 질문(contract-designer — 보고, 고치지 않음)

- **Q-rel2-1(〔2026-12-03 조율자 결정 (a) — D2-0964 예정, 구현함〕) — 소유 접두 넓힘이 모든 명령의 `mix.config_reads` 를 바꿈**: §46.10 ① 의 처분(덩이를 소유 접두에)을 문안대로 넣으면 [compat] 골든 넷(blend 둘 — 닫힌 책 끔·켬 · sft 하나 · sft·sft-pick 하나 — 위 §48.3)과 Codex 골든 셋이 measures 한 칸에서 실패. 산출 바이트·본문·열쇠·판은 모두 같고 `pmodel status` 전후 같음. 선택지(고르지 않음): (a) 골든의 measures 대조에서 `mix.config_reads` 를 빼고 「차이 = 새 소유 잎 수(read +48 · elsewhere +3)」로 대조 — 보고 칸은 설정 따라 원래 달라짐을 계약에 적음(시험 넷 + Codex 셋 고침 — test-engineer) (b) 소유 접두에 명령 범위를 둠(예 `owned_by_command = { "blend-relevance" = ["cpt.relevance_pilot"] }` — 그 명령에서만 소유·셈, 다른 명령의 셈·바이트 그대로) — `[config_reads]` 문법·사본 둘(`configreads.py`·pmodel-testing `mix_reads`)·`toolspec` 검증이 새 칸을 알아야 함 (c) 덩이를 소유 접두 밖에 두는 판 14 MX-rel 상태로 되돌리고 시범 덩이 잎 대조는 새 명령의 시작 전 검사가 덩이 열쇠 집합만 따로 봄(장치 밖 규칙 — §46.10 이 (c) 를 버린 까닭 「읽지 않는 키를 아무도 잡지 않음」은 이 검사로 메움).
- **Q-rel2-2 — Codex 독립 시험**(가지 `tester-20261203T131955Z` 4cdf34e, 고치지 않음): 기준선 실패 셋 가운데 둘(`test_qa_ledger_tampering[count-…]` · `test_unknown_class_recount`)은 도구 결함이었고 고쳐서 통과, `test_relevance_with_shared_config` 는 새 명령으로 통과. `test_legacy_bytes`(둘)는 Q-rel2-1 의 그 한 칸으로 실패. relevance 없이 판 14 파라미터만 주는 시험들은 §46.10 전 작성이라 재료의 중립 등급표(§48.2 ⑧)로 돎 — test-engineer 가 시험 글을 새 명령에 맞출지 정함.

## 49. 판 14 설정 보정 — 재배합 첫 산출 검증의 쏠림 후속(2026-12-03 contract-designer · 데이터 검증 D2-0970 · D2-0954 「표집 0.08 은 첫 실행 뒤 보정」 범위) — 계약 판 14 그대로, 코드 변경 없음(설정 값·규칙 행만)

> 근거: `work/data-engineer/blend-relevance-2026-12-03/REPORT.md` 의 쏠림 ★1~★6(㉡) · D2-0948 · D2-0954 · D2-0970 · §46.2(판정자는 원천 칸만) · D2-0048 · D2-0049. ㉠ = 이 회차가 승인 정제 산출(`law-clean` 5d7fc3014a2d · `aihub-019-clean` 1348dd71beb3 · 경찰 문서 다섯 원천)의 `metadata` 칸과 첫 산출 `blend-pilot-relevance-gemma-4-12b-base/3373923416d1` 의 문서 장부를 직접 셈(본문은 글자 수만). **값의 정본은 `recipes/police/config/cpt.yaml` `cpt.relevance_pilot`** — 이 절은 까닭과 셈만 적고 값을 다시 옮기지 않는다. 이 절이 §46.6 과 겹치면 이 절이 이김.

### 49.1 처분 표

| 쏠림(검증 보고 번호) | 처분 | 자리 | 코드 |
|---|---|---|---|
| ★1 경찰 문서가 run 표집에 걸림 | 경찰 문서 등급 표집 1.0 · run 표집 몫 다시 셈 · 다시 맞추는 식 고침 | 설정 | 없음 |
| ★2 경찰 소관 법령이 간접 | 새 등급 「경찰 관련 법령」(직접 · 4바퀴 · 표집 1.0) + 규칙 둘(법령 원천의 소관부처 칸 · 형사 특별법 명단) | 설정 | 없음 |
| ★4 019 판결이 모두 간접 | 규칙 둘(019 꾸러미 분류 칸 — 형사 → 형사 판결 · 민사 → 무관) | 설정 | 없음 |
| ★4 019 ↔ 판례 같은 판결 | `xdup-2` 안건(§49.6) — 이번 재생성엔 쓰지 않음 | 다음 판 | tool-builder |
| ★6 담금질 문답이 등급 무관 | `aqa-2` 안건(§49.6) — 이번 재생성엔 쓰지 않음 | 다음 판 | tool-builder |
| ★3 행정규칙 별표·부칙 4바퀴 | 기록만(§49.5) | — | — |
| ★5 KCI 비관련 약 10~12% | 기록만(§49.5) | — | — |

### 49.2 ★1 — 경찰 문서 표집 1.0 · run 표집 몫

- **까닭**: 경찰 문서 등급의 `sample_share` 가 null 이라 run 몫 0.08 이 걸려 실제 노출이 약 0.24바퀴(수사 교재 2 문서 → 0)였다 ㉡. §46.2 가 작은 직접 등급을 1.0 으로 둔 까닭(「바퀴가 뜻을 잃음」)이 경찰 문서에도 같다 → 1.0.
- **크기 ㉠**: 경찰 문서 다섯 원천 1,374 문서 · 66,308,985 자, 첫 산출 표본의 토큰/글자 0.563(표시 뷰가 뺀 몫 포함) → 고유 약 37.4M 토큰. 상류 제외 121 문서(8.8% ㉡)를 같은 몫으로 빼면 약 34M → 3바퀴 약 **102~112M**.
- **run 표집 몫(형사 판결·KCI·간접·무관에 걸림)**: 고정 몫 F = 표집 1.0 등급 원문(핵심 법령 4.38M · 경찰 소관 행정규칙 8.84M ㉡ 첫 산출 measures · 경찰 관련 법령 약 3.3M ㉠ 어림 · 경찰 문서 102~112M) + 문답·경계 약 6.4M(㉡ 첫 산출 6.24M + 0.19M — 담금질 몫 0.10 이라 총량과 함께 거의 그대로) ≈ **1.25~1.35억**. 표집 대상 가중 모집단 W = Σ 등급 (첫 산출 고유 토큰 ÷ 0.08) × 바퀴 ≈ **17.2억**(형사 판결 172.5M × 3 · KCI 314.3M × 2 · 간접 296M · 무관 281.6M — 019 재배정 §49.4 반영). 몫 = (1.6억 − F) ÷ W ≈ 0.014~0.020 → **0.02**: 경찰 문서가 102M 이면 총 약 1.60억, 112M 이면 약 1.70억(둘 다 ± 10% 안). 0.025 이면 위 끝이 약 1.79억으로 밖.
- **다시 맞추는 식(§46.8 의 「값 × 1.6억 ÷ 실현」 대체)**: 고정 몫이 총의 약 80% 라 비례 보정은 크게 넘친다 → 새 값 = 값 × (1.6억 − F) ÷ (실현 − F), F = 산출 `mix.relevance.classes.<등급>.tokens` 가운데 표집 1.0 등급의 합 + `mix.qa_attach` 문답 토큰 + 경계(등장 수 × 2). 값을 고치면 그 run 열쇠만 바뀜(학습 전 — 낡는 것 없음).
- **구성 어림(원문 등장 토큰, 몫 0.02 · 경찰 문서 102M)**: 경찰 문서 약 66% · KCI 약 8% · 형사 판결 약 7%(첫 산출 38.7M → 약 10M) · 법령·행정규칙 약 11% · 간접·무관 약 8% → 직접 층 약 92%(첫 산출 70%).
- **바퀴 3 유지(판단)**: 유지 — 같은 데이터 4바퀴까지는 새 데이터와 손실 차이가 거의 없다는 데이터 제약 스케일링 결과(Muennighoff et al. 2023, 「Scaling Data-Constrained Language Models」) 안이고, 바퀴는 사람 결정 D2-0948 [2] 값이다. 대가: 1.6억 안에서 형사 판결·KCI 노출이 첫 산출의 약 1/4 로 준다. 그 몫을 지키는 손잡이는 사람 값(경찰 문서 바퀴 3 → 2 면 약 34M 이 풀려 몫 약 0.04) — 조율자가 사람에게 물을지 정함(이 회차는 등록하지 않음).

### 49.3 ★2 — 경찰 관련 법령(새 등급 `police_law`)

- **판정자**: 법령 원천은 소관부처를 칸 `metadata.src.소관부처` 에 이미 적어 둠(㉠ `law_main` 5,628 전부 칸 있음 · 73 부처). 행정규칙의 「경찰 소관」 규칙(`소관부처명`)과 같은 판정자다.
- **이름 낱말 규칙을 재서 버린 까닭 ㉠**: 과목 낱말 19개(경찰·수사·범죄·형사·교통·청소년·아동 …)를 법령 이름에 대 보면 핵심 밖 `law_main` 270 이 걸리고, 그 가운데 163 은 경찰 부처 밖이며 「교통시설특별회계법」·「대도시권 광역교통 관리에 관한 특별법」·「청소년활동 진흥법」·「육군군수사령부령」(「수사」가 「군수사령부」 안에 있음) 같은 무관 법령이 섞인다. 그리고 `rel-1` 은 「칸 값 = 목록 글」 대조만 있어 낱말 포함 판정은 코드 변경이다.
- **핵심 법령 목록 보강을 버린 까닭**: `core_law` 는 「기출 핵심 38」 등급 — 섞으면 핵심 법령 노출을 따로 셀 수 없다.
- **처분**: 새 등급 `police_law`(직접 · 바퀴 4 · 표집 1.0). 바퀴 4 = 이 원천의 지금 바퀴(`cpt.epochs_max.law` — D2-0948 「핵심 법령·경찰 소관 행정규칙은 지금 바퀴 4 유지」와 같은 뜻, 새 사람 값 아님). 규칙 둘(핵심 법령 규칙 바로 뒤): ① 본문 ∧ 소관부처 ∈ 목록 `police_law_agencies`(경찰청·해양경찰청) — ㉠ 핵심 밖 96 문서 · 897,222 자 ② 본문 ∧ 법령 이름 ∈ 목록 `criminal_special_laws`(× 시행령·시행규칙) — 형사 특별법·수사 절차 22 이름, ㉠ 41 문서 · 약 44.5만 자(22 이름 모두 `법령명_한글` 에 실재). ㉠ 판정기(`relmix.Grader`)로 지금 설정을 정제 전수에 돌린 결과 `police_law` 137 문서(= 96 + 41 — 겹침 0).
- **법무부·대검찰청을 소관부처 목록에 넣지 않은 까닭 ㉠**: 법무부 소관 법률 145 에 민법·상법·민사소송법·민사집행법·채무자회생법 등 민사가 크다(사람 결정 [1] 「민사 = 무관」과 어긋남). 형사 쪽만 명단 ②로 — 명단은 **설계자 제안 「조율자 확정」**(핵심 법령 뒤 23 과 같은 절차).
- 고유 약 1.34M 자 × 0.62(㉠ 법령 토큰/글자) ≈ 0.8M 토큰 × 4 ≈ 3.3M.

### 49.4 ★4 — 019 판결의 형사·민사

- **판정자**: 019 에는 사건 종류 칸이 없고 꾸러미 분류 칸 `metadata.src.category`(원천이 적어 둔 폴더 분류)가 있다 ㉠ 8,759 전부. 값 11 — 형사 셋(`03.형사_OCR` 949 · `판결문_형사 PDF` 1,377 · `판결문오류2차_형사_OCR` 10 = **2,336**) · 민사 다섯(`01.민사_OCR` 558 · `01.민사_ㅇCR` 1 · `민사사건2` 1 · `판결문_민사PDF` 3,089 · `판결문오류2차_민사_OCR` 369 = **4,018**) · 행정 셋(`02.행정_OCR` 372 · `211103_행정사건PDF` 2,026 · `판결문오류2차_행정_OCR` 7 = 2,405).
- **처분**: 규칙 둘 — 형사 셋 → 형사 판결(3바퀴) · 민사 다섯 → 무관(사람 결정 [1] 「민사」 그대로 — §46.10 ⑤ Q-rel-4 와 같은 절차). 행정 셋은 원천 기본(간접). ㉠ 판정기 전수: 형사 판결 2,336 · 무관 4,018 · 간접 2,405.
- **사건부호(재서 버림 ㉠)**: 파일 이름의 사건부호(노·고단·고합·고정·도)로 형사인 문서 2,583 — category 형사와 2,326 겹침 · category 형사인데 부호가 아님 10 · 부호는 형사인데 category 행정 215 · 민사 42(폴더에 잘못 담긴 것으로 보임 ㉢ 짐작). 칸 우선 원칙대로 category 를 판정자로 두고 어긋남 257(2.9%)은 기록만. ㉡ 검증 보고의 「형사 36%」(산출 561 중 202)는 표집 뒤 산출 안 셈이고 이 셈은 정제 전수(category 26.7% · 부호 29.5%).
- **`xdup-1` 에 019 를 넣지 않은 까닭**: 019 에는 잇기 칸(`판례일련번호`)도 사건번호·선고일 칸도 없다(src = `category`·`file_stem`·`name` 셋 ㉠) → `sources` 에 넣으면 잇기 0 인 빈 처분이 되어 measure 가 「했다」로 보인다. 사건번호로 잇는 규칙은 코드(§49.6 `xdup-2`). 이번 재생성 영향 어림: 표집이 문서마다 독립 해시라 두 사본이 함께 남을 확률 ≈ 몫² — 몫 0.02 면 019 6,289(㉡ 판례·115 와 같은 사건번호) 가운데 기대 약 3.

### 49.5 ★3 · ★5 — 기록만

- **★3 경찰 소관 행정규칙의 별표·부칙**(1,635 문서 · 등급 토큰 24% ㉡ — 별표 중 48% 가 100 토큰 미만): 원천 칸 `metadata.doc_kind`(`admrul_annex`·`admrul_addenda` ㉠)로 한 줄 규칙(→ 무관)이 가능하나, 사람 결정 [1] (나) 는 **법령** 부칙·별표만 이름을 댐 — 행정규칙으로 넓히는 것은 결정 문구 밖(§46.10 ⑤ 선례: 이름이 없는 것은 넓히지 않음). 영향 약 2.1M 토큰(총의 약 1.3%) → 이번은 기록만. 넓히려면 사람 결정(조율자가 올림). 길이 문턱(「100 토큰 미만 제외」)은 내용 휴리스틱이고 `rel-1` 에 길이 조건이 없어 코드 — 버림.
- **★5 KCI 비관련**: KCI 정제 문서에 주제·분야 칸이 없음(㉠ `metadata` = `book_id`·`extractor`·`md_source_id`·`origin_method`·`render`) → 판정자가 없다. 몫 0.02 에서 KCI 는 총의 약 8% → 비관련 몫 약 1%. 기록만(선별은 정제 `kci_gate` 의 일 — 이 단계가 바꾸지 않음, D2-0048).

### 49.6 다음 판 안건(tool-builder mix 범위 — 이번 재생성엔 쓰지 않음, 계약 미작성)

- **`xdup-2` — 019 ↔ 판례·115 사건번호 잇기**: 지울 쪽 019 의 `src.file_stem` 에서 법원 약칭 `(<법원>)` 과 `case-set-1` 집합(괄호 안 글을 지운 나머지)을 얻고, 남길 쪽(판례 원천 → 없으면 남긴 115) 문서의 `사건번호` 의 `case-set-1` 집합과 겹치고 법원 약칭이 남길 쪽 `법원명` 에 들어 있으면 같은 판결. 019 에 선고일 칸이 없어 확인은 사건번호·법원 둘. 새 파라미터 칸 또는 `cross_source_judgments` 꼴 넓힘 · 판 15. 시점: 019 를 표집 1.0 이나 큰 몫으로 쓰는 실행 전.
- **`aqa-2` — 담금질 문답 층 우선**: 지금 `aqa-1` 은 담금질 등장을 한 바퀴씩 돌며 붙여(§47.3 ⑨) 풀 크기에 비례한다. 안: 층 차례 직접 → 간접 → 무관(앞 층이 목표에 닿으면 멈춤) 또는 파라미터 `anneal_qa_tiers`(붙일 층 목록). 보류 까닭: 몫 0.02 에서 무관 층 원문이 약 4% 로 줄어 그 문답도 함께 준다(첫 산출 무관 문답 17% ㉡ 은 무관 원문 13% 와 같은 크기) · 담금질 문답 전체가 총의 약 2%.

### 49.7 판 · 호환 · 낡음 · 시험

- 계약 판 **14 그대로**(코드·`tool.toml`·types.toml 무변경). 등급은 이름이 자유(`params.Relevance` — 규칙·기본이 가리키는 이름이 표에 있으면 됨 ㉠ pydantic 검증 통과 · 등급 아홉 · 규칙 열둘).
- ㉠ `plan_stage` 덤프 전후(5 단계 · 10 run): **`blend_pilot_relevance/gemma-4-12b-base` 열쇠만 바뀜**(파라미터 `relevance`·`doc_sample_share`) → 판 14 첫 산출 3373923416d1 낡음(재생성 예정). `blend_main`·`blend_pilot` 여섯 run 열쇠 같음(판 13 이하 blend 불변). 하류 시범 학습 둘은 상류 별칭을 읽어 지금 열쇠 그대로.
- 설정 나누기 시험(`test_p1_close_te.py` cf1) 통과 — `cpt.relevance_pilot` 은 한 키로 선언됨.
- **시험 일곱 실패(㉠ 2026-12-03 — test-engineer 몫, 설정과 같은 커밋에 고쳐야 함)**: 골든 일곱(`test_mix_rel::test_golden_no_v14_params_equals_v13_code` 둘 · `test_blend_relevance_contract::test_legacy_bytes` 둘 · `test_mix_ovl::test_compat_sft_bytes_same_as_v11` · `test_mix_ov2_contract::test_version_12_golden` · `test_mix_ov2::test_compat_sft_and_pick_same_as_v12`)이 `mix.config_reads` 의 read 차이를 **저장소 설정의 잎 수 상수 +48**(§48.3 Q-rel2-1 (a))로 단언 → 새 등급 하나(잎 셋)·새 목록 둘(잎 넷)로 +55. 산출 바이트·본문·열쇠는 같음. 고침: 상수를 고치기보다 시험이 받은 설정 보기의 `cpt.relevance_pilot` 아래 잎 수(처분 read 인 것)로 차이를 셈 — 사람 값 덩이를 고칠 때마다 시험이 깨지지 않게.

### 49.8 폐포 검사

| 검사 | 결과 |
|---|---|
| ① frozen 게이트 측정값 생산자 | 새 게이트 없음 |
| ② consumes 요구 ⊆ 생산자 checks | 무변경(같은 `blend-relevance` 산출 · 같은 사후 검사 — `mix.relevance_recount` 가 새 등급도 다시 판정) |
| ③ 단계 그래프 | 무변경(§46.9 ③) |

영향받는 도구: 없음(코드 무변경). 시험: mix 골든 일곱(§49.7 — test-engineer).

## 50. 구현 절 — 교사 모드 swap 의 「입력 모델 하나」 대조(2026-12-03, tool-builder — 장부 D2-0978 예정) — 계약 판 14 그대로, 시작 전 검사 하나의 대조 칸만 넓힘

### 50.1 사고 · 원인

`pmodel run mix_sft_overlay_it5 --run rej31b_rp10`(교사 비교 D2-0947·D2-0966 — swap = 31B 교사 거부 표집 `respgen/sft-pick5-rej-gemma-4-31b-it`, 되새김 다섯 = 12B-it 자기 생성)이 시작 전 검사 `inputs.rewriter_single` 에서 `input_invalid`. 이 검사는 §42.3 ⑨ 문안대로 swap 의 부모 `model`(= 교사 31B `6f1f99fa90cf`)과 되새김들의 부모 `model`(12B-it `42dc1e07b726`)을 맞대었다. 교사 모드 selfrw(respgen.md §28 — 부모 역할 `student` 가 있음)에서는 응답을 교사가 쓰고 **학습하는 모델은 학생**이므로, 「한 혼합 = 응답을 학습할 모델 하나」의 대조 상대는 학생이어야 한다. respgen 쪽 설계(§28.8 ⓓ 「mix sft-overlay 가 두 교사 산출을 swap 으로 받아 통과」·「mix 코드 없음」)가 이 검사를 놓쳤다. 끝점 교사(`rejqwen_rp10`)는 부모 `model` 이 아예 없어 같은 검사의 「없음」 갈래로 막혔을 것이다(㉠ 산출 전이라 실측 없음 — 시험 ②로 갈음).

### 50.2 고친 것

- `ovmix.swap_answer_model`: swap manifest 부모에 역할 `student` 가 있으면 그 content_id, 없으면 지금처럼 `model`. 읽는 칸 = **swap manifest `parents[]` 의 `role = "student"`**(respgen 교사 모드가 쓰는 선택 부모 — ㉠ `output/respgen/sft-pick5-rej-gemma-4-31b-it/29a2282970cf/manifest.json` parents = mixed `fc296284adb4` · model `6f1f99fa90cf`(31B) · student `42dc1e07b726`(12B-it) — 되새김 다섯의 model 과 같음). 학생 없는 12B 산출(`sft-pick5-rej-gemma-4-12b-it`·`sft-pick5-srw-gemma-4-12b-it`)은 부모가 mixed·model 둘뿐(㉠) → 대조 그대로.
- 오류 글: 교사 모드 swap 은 키가 `swap(학생)` 으로 찍힘 · 끝 문구 「교사 응답 산출은 그 학생 모델로 대조」를 더함.
- measure `mix.overlay.teacher_model{mode, name, content_id, student_content_id, student_name}` — **교사 모드 swap 일 때만**(학생 없는 갈래는 칸 없음 → measures 바이트 그대로). `content_id` = swap 부모 `model`(끝점 교사는 null), `mode`·`name`·`student_name` = 생산자 measure `respgen.selfrw.teacher` 사본(다시 세지 않음). tool.toml `[measures]` 줄 주석·`meaning.py` 사본 같이 고침.
- 판 번호·규칙 이름·파라미터·산출 기록 규칙 무변경(시작 전 검사 하나의 대조 칸만 다름).

### 50.3 증거(㉠ 2026-12-03)

- 시험 `tools/mix/tests/test_mix_ov_teacher.py` 넷: ① 지역 교사(부모 model = 다른 체크포인트, student = 되새김 모델) 통과 · 산출 기록·노출 바이트 = 같은 줄의 학생 없는 swap 산출 · `teacher_model` 칸 ② 끝점 교사(부모 model 없음) 통과 · `teacher_model.content_id = null` ③ 음성 대조 — 학생 ≠ 되새김 모델이면 `inputs.rewriter_single` 거부 ④ 학생 없는 swap — 고치기 전 코드(`git archive 4ab049f`)와 산출 content_id·resolved_config·measures(시간 칸 밖) 같음. 고치기 전 코드에 ① 의 입력을 주면 사고와 같은 글로 거부(사본 시험, 저장소에 두지 않음).
- 실데이터 시작 전 검사(그림자 출력 루트 — 진짜 산출 링크, 쓰기 없음): 사고 run 의 params 그대로 · 고치기 전 코드 rc 2 `inputs.rewriter_single`(사고 재현) · 고친 코드 rc 0.
- mix 시험 전체 499 통과(25 건너뜀은 표지 선택).
- derivation_key 는 도구 소스 지문(`source_digest`)을 재료로 하므로 mix 소스를 고친 모든 회차처럼 열쇠는 달라진다 — 산출 content_id·기록 바이트는 ④ 로 같음.

### 50.4 계약 보완 요청(contract-designer — 고치지 않음)

§42.3 ⑨ `inputs.rewriter_single` 문안 「swap 의 모델 content_id = replay 들의 생성 모델 content_id」를 「swap 의 **학습 대상 모델**(교사 모드 — 부모 `student` 가 있으면 그 content_id, 아니면 재작성 모델 `model`) = replay 들의 생성 모델」로, §42.3 ⑦ measure 꼴에 `teacher_model`(교사 모드에서만)을 더하는 문안. respgen.md §28.8 ⓓ 의 「mix 코드 없음」도 이 절을 가리키게. 판 올림은 필요 없다고 봄(받는 입력 꼴·산출 규칙 무변경 — 판단은 contract-designer).

## 51. 계약 보완 — §50.4 처리 · 교사 전량 덮기 run `full31b_rp10`(2026-12-04 contract-designer · 사람 결정 D2-0988 ① · respgen.md §32) — 판 14 그대로, 코드 변경 없음

- **§50.4 처리**: §42.3 ⑨ `inputs.rewriter_single` 의 대조 상대를 「swap 의 **학습 대상 모델**(swap manifest 부모에 역할 `student` 가 있으면 그 content_id, 없으면 재작성 모델 `model`) = replay 들의 생성 모델 content_id」로 고쳐 읽는다(§50.2 구현 그대로 — 이 줄이 §42.3 ⑨ 를 이김). §42.3 ⑦ measure `mix.overlay` 에 `teacher_model{mode, name, content_id, student_content_id, student_name}`(교사 모드 swap 일 때만 — 학생 없는 갈래는 칸 없음)을 더한 꼴이 정본. respgen.md §28.8 의 「mix 코드 없음」은 이 절과 §50 을 가리킨다. 받는 입력 꼴·산출 규칙 무변경이라 판 올림 없음.
- **`full31b_rp10`**(레시피 `mix_sft_overlay_it5`): swap = respgen `selfrw` mode `rejection_rewrite` 산출(`sft-pick5-full31b-gemma-4-31b-it` — respgen.md §32)만 `rej31b_rp10` 과 다름. 받는 데 필요한 것은 지금과 같다 ㉠: 생산자 = (respgen, selfrw) · 요구 다섯(`selfrw.*`)은 그 모드에서도 성립(respgen.md §32.5) · 교사 모드 학생 대조(§50) · `kept_original` 사본은 사유 이름 대조 없이 옮김. 새 meta 칸 `meta.selfrw.route`·`first_reason` 은 `selfrw` 칸 안이라 `meta_unchanged` 대조 밖(§42.3 — `ovmix._strip_meta` 가 `selfrw` 칸을 뺌 ㉠). 되돌림 재검(외국 문자 · 구간 답 · 벤치 겹침)은 경로와 무관하게 같은 규칙 — 정답 제시 재작성 응답이 길어 되돌림 수가 늘 수 있음(`mix.overlay.swap.restored` 로 봄).
- 「보이는 풀이 몫」 하한(열린 결정 Q2-249 [3])이 닫히면 그 판정 자리는 혼합 전체를 보는 이 명령이 맞다(respgen.md §32.10) — 그때 계약 문안(지금은 respgen 보고 칸 `respgen.selfrw.rationale` 만).

## 52. 판 15 문안 ① — `sft-overlay` 풀이 몫 규칙 `rsn-share-1`(계약 문안 2026-12-04 · contract-designer · 설계 정본 `docs/plan/2026-12-03_redesign-google-pipeline.md` §10.1 S1-3 · D2-0992 — 구현 회차 MX-rsn 대기)

> 근거: **사람 결정 D2-0999(2026-12-04 — Q2-249 [3] 닫힘): 분모 = 답 줄(객관식) 기록 · 기준 = `rationale.answer_line.share_ge."32"` ≥ 0.50** · §10.1 S1-3(「보이는 풀이 ≥ 50%」를 overlay 규칙으로) · Google 점검표 「SFT 예의 50% 이상에 추론 흔적」 ㉡(조사 `docs/research/2026-12-04_gemma-tuning-site-sections.md` §2.5) · respgen.md §32.5 `rsn-1`(생산자 보고 칸 — 「풀이 글」의 정의) · §34(교사 생각 켬) · §42·§44(sft-overlay). 판정 자리가 생산자(respgen)가 아니라 여기인 까닭: 학습에 들어가는 것은 덧씌운 새 응답 · 되돌린 원 응답 · 원 응답 유지 · 되새김이 **섞인 전체**이고 그 전체를 보는 단계가 overlay 하나뿐(respgen.md §32.10).

### 52.1 규칙 `rsn-share-1`

1. **대상** = `sft-overlay` 산출 기록 전부(덧씌움 적용 · 되돌림 · 원 응답 유지 · swap 없는 base 줄 · 되새김).
2. **답 줄 기록** = respgen `srw-split-1`(respgen.md §22.4 ①)과 **같은 판정 함수**로 답 줄 기록인 것(구현은 그 함수의 공용 사본 — 사본 sha 대조 시험). **판정 분모는 답 줄(객관식) 기록만**(사람 결정 D2-0999 (나)) — 서술형(자유 글)·되새김은 **판정 밖(보고만)**. 서술형의 풀이를 따로 재는 규칙이 생기면 그때 분모를 전체 예 기준으로 넓힌다(그 판에서 — 지금은 넓히지 않음).
3. **풀이 글** = `rsn-1` 그대로(마지막 assistant 글에서 마지막 답 줄을 뺀 글, NFC · 앞뒤 공백 지움) · 토큰 = 입력 `tokenizer`(학습 출발 모델 — 지금 overlay 입력).
4. **풀이 있음** = 풀이 토큰 ≥ **`RSN_SHARE_CUT_V1 = 32`**(계약 상수 — respgen `RSN_CUTS_V1` 의 눈금 하나 · 사람 결정 D2-0999 의 기준 눈금 「share_ge.32」 그대로).
5. **몫** = 풀이 있음 답 줄 기록 ÷ 답 줄 기록(0 이면 null — 판정하지 않음).
6. **판정**: 파라미터 `rationale_min_share`(설정 값 **0.50** — D2-0999)가 null 이면 **보고만**(resolved params 본문에서 빠짐 — 지금 run 열쇠 불변). 값이 있고 몫 < 값이면 사후 검사 **`mix.rationale_share`** 실패 → 오류 **`share_unmet`**(지금 이름 · class human · exit 2 — 회복: 「풀이 있는 답 줄 응답 몫 <x> < 하한 <y>(config sft.selfrw.rationale_min_share) — 풀이를 쓰는 응답 갈래(예: 교사 생각 켬 respgen.md §34)를 swap 으로 쓰거나, 하한을 사람 결정으로 바꾼 뒤 같은 명령」) · 산출을 내지 않음. 몫이 하한을 넘기려고 기록을 빼거나 고르지 않는다(기록 집합은 overlay 규칙 그대로 — 판정만).

- **주장 범위**(〔plan-reviewer 재검토 20261204T075656Z ⑥〕): D2-0999 의 「답 줄 기록 중 풀이 ≥ 32 토큰이 50% 이상」은 우리 확정 기준이며, Google 점검표의 「**전체** SFT 예 중 추론 흔적 50%」를 충족했다는 근거로 쓰지 않는다(분모·「추론 흔적」 정의가 다름 — 보고서·논문 표기도 「답 줄 기록 기준」으로).

### 52.2 measure · 보고

- **새 이름 `mix.overlay.rationale`**(sft-overlay 모든 run — 값 칸): `{rule: "rsn-share-1", cut: 32, min_share(null 이면 null), answer_line{n, with_rationale, share, tokens{p50, p90}}, all{n, with_rationale, share}(보고 — 자유 글·되새김은 응답 전체를 풀이 글로 셈), by_origin{swapped_new | restored | kept_original | base_only | replay: {n, answer_line_n, with_rationale, share}}, by_route{teacher_correct | rewritten_with_answer | facts_rewrite | kept_original | none(meta.selfrw.route 없음): {answer_line_n, with_rationale, share}}(덧씌운 기록의 respgen 경로별 — 「정답 없이 맞힌 경로」와 「정답 제시 재작성 경로」의 풀이 몫을 따로), ok(min_share null 이면 null)}`. 판정은 전체 답 줄 몫 하나(D2-0999)이고 경로별 칸은 보고만. 사후 재셈 `mix.overlay_recount` 의 갈래로 산출을 다시 읽어 같은 값.
- 끝난 overlay 산출(`srw_rp10` · `rej_rp10` · `rej31b_rp10` · `rejqwen_rp10` · `full31b_rp10` 등)은 다시 돌리지 않는다 — 이 measure 는 새 run 부터. 견줌 재료가 필요하면 data-engineer 가 산출을 같은 규칙으로 읽어 보고(판정 아님).

### 52.3 파라미터 · 설정 · 판

- `rationale_min_share`(float (0, 1] · null) ← config **`sft.selfrw.rationale_min_share`**(값 **0.50** — 사람 결정 D2-0999, 2026-12-04 · 조율자 지시의 자리 `sft.overlay.rationale_min_share` 대신 이 자리 — 까닭은 아래). 자리를 `sft.overlay.*` 새 마디가 아니라 `sft.selfrw` 아래에 둔 까닭: overlay run 들이 이미 `sft.selfrw.replay_share`·`replay_weights` 를 읽는 마디이고, `sft.selfrw` 는 cf1 선언 한 키로 접혀 새 최상위 마디(cf1 선언 줄 추가 — 시험 파일)가 필요 없으며, mix 소유 접두(`sft.mix`) 밖이라 「읽지 않는 키 거부」(§19.3)와 무관.
- **배선 = 새 run `think31b_rp10` 하나**(교사 생각 켬 갈래 — 아직 돈 적 없음). 끝난 overlay run(`srw_rp10`·`rej_rp10`·`rej31b_rp10`·`rejqwen_rp10`)과 곧 도는 `full31b_rp10` 에는 싣지 않음 — 실으면 열쇠가 바뀌고, MX-rsn 전에는 mix 가 이 파라미터를 몰라 거부. 그래서 **MX-rsn 은 교사 생각 켬 사슬의 overlay 단계보다 먼저** 병합돼야 함(아니면 `think31b_rp10` 이 시작 전 `param_invalid`). `full31b_rp10` 결과의 풀이 몫은 MX-rsn 뒤 data-engineer 가 같은 규칙으로 읽어 보고(판정 아님).
- 판: mix 계약 **판 15**(`sft-overlay` 사후 검사·measure 추가 — 기록 바이트 불변). `[compat]` 의 `sft-overlay` 가 판 14 산출을 덮음(골든: 지금 overlay 골든 content_id 같음 · measure 만 늘어남).

### 52.4 구현 회차 MX-rsn(tool-builder mix — 명세 한 단락)

`srw-split-1` 공용 사본(respgen 판정 함수 — `--sync-copies` 대상) · `rsn-1` 풀이 글 함수 사본 · `RSN_SHARE_CUT_V1` · measure `mix.overlay.rationale`(52.2) · 파라미터 `rationale_min_share`(null 빼기) · 사후 검사 `mix.rationale_share`(값이 있을 때만 판정) · tool.toml measure·`[parameters]`·postcheck 한 줄. **시험**(test-engineer 분리): 가짜 overlay 산출 — 답 줄 기록 10(풀이 31·32·0 토큰 섞음) → 몫 셈 · 눈금 경계(31 = 없음 · 32 = 있음) · by_origin 합 = 전체 · min 0.5 에서 몫 0.4 → share_unmet(산출 없음) · null → 판정 없음·바이트 같음(지금 골든) · 공용 사본 sha 대조. 어림 반나절. 영향받는 도구: mix(코드) · respgen(사본 원본 — 코드 불변).

### 52.5 구현 기록 — 회차 MX-rsn(2026-12-04, tool-builder — 계약 문안은 52.1~52.4 그대로, 이 절은 구현이 정한 것과 남은 물음)

바뀐 파일: `tools/mix/src/pmodel_mix/rsnshare.py`(새 — 규칙·셈·사본 대조) · `_rsn_answer_line.py`(새 — 생성된 사본) · `ovmix.py`(measure·판정·판) · `params.py`(`rationale_min_share` · `OVERLAY_V15_PARAMS`) · `__init__.py`(판 15 · `RULES_V14_CONTRACT_VERSION`) · `blendmix.py`(판 14 고정 상수 이름만) · `checks.py`(measure 이름 집합) · `toolspec.py`(사본 대조·생성) · `meaning.py`(생성) · `tool.toml` · 시험 `tests/test_mix_rsn.py`(새) · 기존 시험 셋의 measure 대조에 새 measure 한 칸 빼기(`test_mix_ov2.py` · `test_mix_ov_teacher.py` · test-engineer 의 `test_teacher_swap_contract.py` — 빼면 옛 골든 해시 그대로).

설계 범위 안의 결정:
1. **공용 사본 두 가지**(52.1 ②③): ① `_rsn_answer_line.py` = 검증기 정본 `packages/pmodel-verify/.../answer_line.py`(answer-line-1) 바이트 사본 + 머리 두 줄(원본 경로·sha256) — respgen `_vendor/pmodel_verify/answer_line.py` 와 바이트까지 같음 ② `rsnshare.py` 의 「생성된 사본」 구역 = respgen `selfrules.py` 의 함수 넷(`last_line`·`turns`·`split_kind`·`rationale_text`) 소스 그대로. 대조 = `toolspec --check`(ast 로 함수 소스를 떼어 비교), 갱신 = `toolspec --sync-copies`. mix 에 pmodel_verify 전체를 들이지 않은 까닭: 쓰는 함수가 answer-line-1 하나뿐이고 vendor 등록(저장소 공용 장치)은 이 역할 밖.
2. **답 줄 판정은 산출 기록에**(덧씌운 기록은 새 응답으로). 실데이터에서 답 줄 기록 수는 swap 갈래와 무관하게 6,372 로 같음 ㉠(새 응답이 답 줄 꼴을 지킴).
3. **되새김**: 답 줄 꼴이어도 판정 분모 밖 — `by_origin.replay` 의 `answer_line_n·with_rationale·share` 는 null(재지 않음), `n` 만. `all` 은 되새김·자유 글·다턴을 마지막 assistant 글 전부로 셈(52.2 문안).
4. **by_route 대상** = 산출에서 swap 줄인 기록(swapped_new·kept_original). `kept_original` = `selfrw.applied` 거짓 · `none` = 적용됐는데 `meta.selfrw.route` 칸 없음(경로를 적지 않는 모드 srw·rejection — 끝난 넷은 모두 여기). 되돌린 기록(restored)은 산출 글이 base 줄이라 by_route 밖.
5. **몫은 반올림하지 않은 비율**(json float — 사후 재셈과 정확히 같음) · 판정 `share ≥ min_share` 면 통과(같으면 통과).
6. **판정 자리** = 사후 검사(52.1 ⑥ 글자 그대로): 실행이 기록을 다 쓴 뒤 사후 검사가 `mix.rationale_share` 하나만 실패하면 오류 `share_unmet`(끝 코드 2 · manifest 안 씀 · 부분 산출은 남아 같은 명령이 이어 감), 다른 검사도 실패하면 `postcheck_failed`. 시작 전에는 판정하지 않음(계획은 시작 전에 서지만 계약이 사후로 정함).
7. **판**: `CONTRACT_VERSION = 15`. 하한을 준 run 만 본문·manifest·열쇠에 15(`ovmix.contract_of`), null 이면 본문에서 빠지고 13 그대로. blend 의 판 14 파라미터 run·blend-relevance 는 새 상수 `RULES_V14_CONTRACT_VERSION = 14` 를 적음(판 15 가 바꾸지 않음 — **MX-gtx·MX-ndb 회차는 이 상수를 기준으로 판을 올릴 것**). `[compat] commands` 에 sft-overlay 를 더함(골든 `test_mix_rsn.py::test_compat_overlay_same_as_v14` — 기준 커밋 e70b9c4 코드와 records·exposure·resolved_config 바이트·content_id 같음, measures 는 새 칸 하나만).
8. **사후 재계산 CLI**(`--recompute-rationale` 같은 것)는 52.2 에 없어 만들지 않음 — 끝난 산출의 풀이 몫은 data-engineer 가 같은 함수로 읽어 보고(판정 아님). 아래 표는 구현자가 같은 함수(`rsnshare.measure`)로 읽기 전용 재계산한 것(판정 아님 · 출처 칸은 산출 meta 와 swap 입력의 applied 로 복원).

실데이터 읽기 전용 재계산 ㉠(2026-12-04 · 승인 산출 넷 · 토크나이저 gemma-4-12b-it · 산출 기록 10,587 · 되새김 1,059):

| 산출(swap 갈래) | 답 줄 기록 | 풀이 ≥ 32 | 몫 | 풀이 토큰 p50·p90 | 덧씌운 새 응답 몫 | 원 응답 유지 몫 | 되돌림 몫 | 하한 0.50 이면 |
|---|---|---|---|---|---|---|---|---|
| srw(12B 자기 재작성) | 6,372 | 6,314 | 0.991 | 188·280 | 1.000(6,059) | 0.839(267) | 0.674(46) | 통과 |
| rej(12B 거부 표집) | 6,372 | 4,458 | 0.700 | 42·95 | 0.751(2,120) | 0.703(3,645) | 0.504(607) | 통과 |
| rej31b(31B 거부 표집) | 6,372 | 4,719 | 0.741 | 44·106 | 0.773(3,161) | 0.714(3,171) | 0.300(40) | 통과 |
| rejqwen(Qwen 거부 표집) | 6,372 | 4,740 | 0.744 | 48·168 | 0.909(1,938) | 0.700(3,747) | 0.518(687) | 통과 |

(괄호 = 그 출처의 답 줄 기록 수.) 눈으로 본 것: 풀이 0 토큰 = 「답: 예」 한 줄(mrc_boolean) · 31 토큰 = 「「관세법」에서 … 정한 조문은 제102조입니다.」 한 문장 — 자가 「풀이 한 문장 이하」를 가름. 답 줄 기록에는 객관식만이 아니라 예/아니요·단답도 듦(srw-split-1 이 「답:」 줄만 봄 — 문안의 「답 줄(객관식) 기록」보다 넓음, 남은 물음 ②).

남은 물음(계약 질문 — contract-designer):
① 오류 `share_unmet` 의 class — 52.1 ⑥ 은 「class human」이라 적었으나 지금 선언은 `class = "input"`(sft·blend·rl 과 함께 쓰는 이름)이고 spine 에 human class 가 없음 → 선언 그대로 두고 회복 문구의 구체 내용은 메시지에 실음. ② 답 줄 기록 = srw-split-1 이 「답:」 줄로 끝나는 [user, assistant] 기록 전부(예/아니요·단답 포함) — 「객관식」이라는 이름표와 범위 차이를 문안에 적을지. ③ 분모 0(답 줄 기록 없음)이면 하한이 있어도 판정하지 않음(52.1 ⑤ 글자 그대로) — 다턴·시스템 턴 혼합이면 조용히 통과할 수 있음(실데이터 분모 6,372 라 지금은 해당 없음). ④ data-engineer 독립 재계산(따로 짠 정규식 — 네 산출 수 전부 일치 ㉠) 관찰: rej 갈래의 「풀이 ≥ 32」 4,458 가운데 87% 가 줄바꿈 없는 한 줄 해설이고(srw 는 4%), 풀이 토큰 30~33 에 각 130~140 건이 몰려 눈금 하나에 몫이 약 2%p 움직임 — 눈금 32 는 「풀이 없음·한 문장 미만」과 「한 문장 이상」을 가를 뿐 「단계별 추론」을 가르지 않음. 보고서 표기는 「답 줄 기록 기준 · 한 문장 해설 포함」으로(52.1 주장 범위와 같은 결).

## 53. 판 15 문안 ② — `blend-relevance` 일반 글 등급 `gtx-1` · 퍼플렉서티 보존 조각 `pplx-1`(계약 문안 2026-12-04 · contract-designer · 설계 정본 §10.2 S2-4 · S2-7 · D2-0992 — 구현 회차 MX-gtx 대기)

> 근거: §10.2 S2-4(재배합에 일반 글 등급 5~10% · 「무관」 등급은 일반 글이 아님) · S2-7(도메인·일반 퍼플렉서티 둘을 학습 trace 에) · Google 추가 사전학습 안내 「일반 글 5~10% 혼합」·「검증 집합 둘(도메인·일반)」 ㉡(조사 §4) · §46(판 14 `rel-1`) · §49(설정 보정) · D2-0355(한국어 웹 FineWeb2 학습 제외) · D2-0603(사전학습 되새김 기본 0 · 탐침 0·0.05·0.10·0.25 · 확정 규칙) · D2-0116 ⑬(한국어 되새김 장르 상한). 이 절은 `blend-relevance`(시범 명령)에만 — `blend`·`cpt` 명령 바이트 그대로.

### 53.1 일반 글 등급 `gtx-1`

- **무엇**: 관련성 등급 표(`relevance.classes`)에 tier **`general`**(새 값) 등급 `general_text` 를 둔다. 「무관」 등급(`unrelated` — 민사·세무·특허·가사 판결 · 다른 부처 행정규칙 · 법령 부칙·별표)은 **법률 글이라 일반 글이 아니다** — 이 등급은 법률 밖 한국어 일반 글이다.
- **원천**(권리 ㉠ `recipes/police/sources.toml` — 셋 다 `train = "allow"` · 정제 산출 있음 `output/prep/<원천>-clean`): **한국어 되새김 채널 셋 = config `replay.channel_sources.ko`**(정본 — 지금 `aihub_121_corpus`(한국어 말뭉치 — 문서별 이용허락 허용 목록은 정제가 걸러 둠) · `aihub_books`(구매 도서) · `aihub_national_archives`(국가기록물)). 원천 목록을 이 등급에 다시 적지 않는다(값 한 곳 — D2-0049). 장르 상한 `replay.genre_caps`(문학 ≤ 0.20 · 지방의회 회의록 ≤ 0.15 · 공공문서 단일 주제 ≤ 0.30) · `replay.aihub121_council_max_share` 를 이 등급 토큰 안에서 그대로 지킴(D2-0116 ⑬ — 장르 판정은 원천 칸, 판 7 과 같은 함수).
  - **넣지 않는 것**: `hf_fineweb2_kor`(D2-0355 — 사람 결정으로 학습 제외) · 영어·수학 채널(이 시범은 한국어 도메인 모델의 일반 한국어 유지가 목적 — 영어 감시 MMLU-Pro 는 지금 기준점 비교로 봄) · 017 뉴스(`aihub_news_mrc` — 지시학습 일반 몫 재료, 사전학습 글로는 지문이 짧고 문항과 짝) · 백과(한국어 위키 등 — **원천 없음**: sources.toml 에 행이 없음. 필요하면 「원천 확보 안건」으로 사람에게 — 이 판은 위 셋으로 충분 ㉠ 고유 토큰이 일반 글 몫 수천만 토큰보다 수십 배 큼(D2-0355 본문 ㉡ — 구매 도서 약 21억 · 71748 약 11.4억 · 국가기록물 약 7.1억)).
- **몫**: 파라미터 `general_text_share`(float [0, 0.5) · null) = 일반 글 등급 원문 토큰 ÷ **섞기 총 토큰**(문답·경계 포함 — 시범 목표 1.6억). null·0 = 등급을 만들지 않음(지금 바이트 그대로). 값은 **사람 값**(아래 53.4 — D2-0603 확정 규칙과 맞닿음). 추천 **0.05**.
- **고르기**: 바퀴 1(반복 없음) · 문서 통째(문서 안을 자르지 않음) · 후보 문서를 `sha256(doc_id + "gtx-1")` 오름차순으로 훑어 장르 상한을 지키며 누적 토큰이 목표(⌈몫 × 총⌉)에 닿으면 멈춤. 총 토큰이 일반 글 등급 자체에 기대므로 「도메인 쪽 토큰(문답·경계 포함) D」로 풀어 목표 = ⌈D × s ÷ (1 − s)⌉(s = 몫). 등장 계획·구간(main·anneal)은 바퀴 1 문서와 같은 지금 규칙 — 담금질 구간에 들어가는 몫도 같은 비율(구간마다 몫 차이는 measure).
- **입력**: 레시피 `corpus` 목록에 위 셋의 정제 산출을 더함(새 입력 역할 없음 — `source_default` 에 `general_text` 를 줌). 등급 판정은 원천 단위(규칙 행 없음 — 원천 기본만).
- **measure**: `mix.relevance.tiers.general{tokens, share}`(지금 칸에 tier 하나 더함) · 새 `mix.general_text{rule: "gtx-1", target_share, realized_share, target_tokens, tokens, docs, by_source{<원천>: {docs, tokens}}, genre{<장르>: {tokens, share, cap}}, by_phase{main, anneal: share}}`. 실현 < 목표 − `share_abs` 면 시작 전 `share_unmet`(지금 이름 — aqa-1 과 같은 꼴), 장르 상한 넘김은 그 장르를 더 고르지 않음(넘지 않게 고름 — 실패 아님).
- **사후 검사**: `mix.relevance_recount` 갈래(등급 = 원천 기본 · 등장 수 1 · 장르 상한 다시 셈).

### 53.2 퍼플렉서티 보존 조각 `pplx-1`(S2-7 의 조각)

- **무엇**: 사전학습이 도메인 글과 일반 글의 다음 토큰 예측을 각각 얼마나 바꾸는지 보는 **학습에 쓰이지 않은 작은 고정 조각 둘**(도메인 · 일반). 판정 없음(보고 — 논문용 싼 신호). 계산은 cpt(cpt.md §15.53 ③).
- **고르기 — 조각을 먼저 고정하고 학습 후보에서 뺀다**(〔plan-reviewer 재검토 20261204T075656Z ③〕 — 학습용 표집 *뒤* 남은 문서에서 뽑으면 일반 글 0% 갈래와 5% 갈래가 서로 다른 글로 재게 됨):
  1. **공통 후보**: 도메인 조각 후보 = 문서 표집 등급(`sample_share` null — 지금 형사 판결 · KCI)의 문서 전부 · 일반 조각 후보 = 일반 글 원천(53.1) 문서 전부. 후보는 `corpus` 입력과 `relevance` 규칙에만 기대고 **`general_text_share`·`doc_sample_share` 에 기대지 않는다** — 그래서 같은 corpus·같은 규칙이면 몫이 다른 갈래끼리 후보가 같다. 일반 글 0% 갈래도 조각을 만들려면 일반 글 원천 셋을 `corpus` 입력에 넣는다(넣고 몫 0 → 일반 글 등급 문서 0, 조각만 생김).
  2. **고정**: 후보를 `sha256(doc_id + "pplx-1")` 오름차순으로 훑어 토큰 합이 `PPL_SLICE_TOKENS_V1 = 1,000,000`(계약 상수 — 8,192 길이 약 122 시퀀스)에 닿을 때까지 고름(조각마다). 이 단계가 **학습용 표집·일반 글 고르기보다 먼저**다.
  3. **양쪽 학습에서 뺌**: 고른 문서와 **같은 사건**(판결 — 원천 간 같은 판결 열쇠 `xdup-1` 의 사건 번호·선고일, 칸이 없으면 문서만)의 모든 문서를 학습 후보에서 지운 뒤 문서 표집(`doc_sample_share`)·일반 글 고르기(`gtx-1`)를 돈다. 문서 표집은 문서마다 독립 해시 문턱이라 지운 문서 밖의 표집 결과는 바뀌지 않는다(㉠ §27.10 규칙). 근접 중복(글이 거의 같은 다른 문서)은 대조하지 않음 — 보고만(`near_pairs` 셈은 다음 판 안건).
  4. 작은 직접 등급(핵심 법령 · 경찰 소관 법령·행정규칙 · 경찰 문서 — 표집 1.0)은 조각 후보가 아님(모두 학습에 들어가야 하는 등급).
- **두 갈래 비교 조건**(일반 글 효과를 읽는 조건 — 도구 밖 대조 · data-engineer 가 확인, 어긋나면 비교 무효로 보고): ① 두 갈래 `ppl_slices` 산출의 **content_id 가 같음**(같은 조각의 증거 — 위 1·2 로 바이트가 같아야 함) ② 섞기 **총 토큰**이 같은 목표(1.6억)의 ± `share_abs` 안 — 5% 갈래는 도메인 쪽 표집 몫을 줄여 맞춤(§49.2 의 보정식 — 몫이 다른 갈래마다 `doc_sample_share` 값이 다를 수 있음, 그 차이는 결과에 적음) ③ 학습 쪽 **정점 학습률·예열·감쇠 바닥·임베딩 학습률 비·길이·걸음 크기·시드**가 같음(cpt.md §15.53 ④ — 같은 설정 잎을 읽는 두 run) ④ 같은 init·같은 점검 규칙. 추정 효과 = 「일반 글 5% 를 넣고 도메인 토큰을 그만큼 덜 넣은 것」의 묶음 효과.
- **산출**: 새 출력 역할 **`ppl_slices`**(파라미터 `ppl_holdout`(bool · 기본 거짓 — 거짓이면 본문에서 빠지고 역할 없음)이 참일 때만) · 새 타입 `ppl_text_slices`(초안 — 구현 회차에 types.toml·tool.toml 과 한 커밋): files `domain.jsonl.zst`·`general.jsonl.zst` · 줄 `{id, source, class, tokens, text}`(정제 문서 글 그대로 — 학습 렌더와 같은 정규화) · checks `layout.ppl_slices` · `jsonl.parse_utf8` · `record.id_unique` · **`ppl.disjoint_from_blend`**(조각 id ∩ 같은 실행의 섞기 문서 id = ∅ · 같은 사건 키 ∩ = ∅) · `split.no_registered_docs` · `split.no_blocklist_hit` · `record.lineage`. 권리: 조각은 학습에 쓰지 않지만 생산자 권리 전파는 지금 규칙 그대로(정제 산출의 train allow 원천만).
- **measure**: `mix.ppl_slices{rule: "pplx-1", domain{docs, tokens, by_source}, general{docs, tokens, by_source}}`.

### 53.3 파라미터 · 설정 · 판 · 레시피

- 새 파라미터(`blend-relevance` 만): `general_text_share` · `ppl_holdout` — 둘 다 null·거짓이면 본문에서 빠짐(지금 `blend_pilot_relevance` 열쇠 불변). 판 15(위 §52 와 같은 판). `[compat]` 의 `blend-relevance` 가 판 14 산출을 덮음.
- **설정 — 이 회차는 주석 제안만**: 자리는 `cpt.relevance_pilot.general_text_share`·`cpt.relevance_pilot.ppl_holdout` 이 자연스러우나 ⓐ `cpt.relevance_pilot` 은 mix 소유 접두라 처분 없는 새 잎은 `blend-relevance` 시작 전 `config_key_unread` 로 막힘(§19.3) ⓑ 그 마디 아래 잎 수를 mix 골든 일곱이 상수로 단언(`mix.config_reads` read +55 — `tests/test_mix_ovl.py` 등) → **실키는 구현 회차 MX-gtx 커밋과 함께**(tool.toml `[config_reads.leaves]` 처분 두 줄 · 골든 상수 +2 — test-engineer). `config/cpt.yaml` 의 그 마디 끝에 주석 제안 두 줄을 둠.
- **레시피 — 지금 run 은 건드리지 않음**: 끝난 `blend_pilot_relevance` 의 열쇠를 지키려고, 판 15 를 쓰는 재배합은 **새 run**(예: `blend_pilot_relevance` 의 run `base_gtx` — 같은 corpus + 일반 글 원천 셋 · 두 파라미터)과 그 뒤 점검·학습 새 run 으로 — 학습률 Q2-252(재제안 1e-5)·예열 결정과 한 번에 배선(cpt.md §15.53).

### 53.4 사람에게 올릴 값(열린 결정 Q2-260 — `docs/decisions/open.md`)

- 일반 글 몫 `general_text_share`: (가) 0(넣지 않음 — D2-0603 확정 규칙 「시범에서 일반 능력 하락 5%p 안이면 0」 그대로) (나) **0.05 — 시범 한정으로 넣음**(추천) (다) 0.10. 추천 이유: Google 안내의 하한(5~10%)이고 D2-0603 탐침 점(0.05) 안이라 새 값이 아니며, 1.6억 시범에서 도메인 토큰 손실이 약 800만에 그친다. 다만 D2-0603 의 「기본 0 · 하락 확인 뒤 올림」 순서를 이 시범에서 뒤집는 것이라 사람 결정.

### 53.5 구현 회차 MX-gtx(tool-builder mix — 명세 한 단락)

`relevance` 꼴에 tier `general` · 등급 `general_text`(원천 기본만 — 규칙 행 금지: 규칙 행이 이 등급을 가리키면 `param_invalid`) · `gtx-1` 고르기(장르 상한 함수는 판 7 되새김 것 재사용) · `pplx-1` 조각 · 출력 역할 `ppl_slices`(선택) · 새 타입 초안 → types.toml(contract-designer 와 같은 커밋) · measure 둘 · 사후 검사 둘. **시험**: 가짜 말뭉치에서 몫 0.05 → 실현 ±share_abs · 장르 상한 경계 · null·거짓 → 판 14 골든 바이트 같음 · 조각 ∩ 섞기 = ∅(음성 대조: 뽑힌 문서를 조각에 넣으면 사후 검사 실패) · 조각 고르기 결정성(두 번 같은 바이트) · 「무관」 등급 문서가 일반 글로 세지지 않음. 어림 1 실작업일.

### 53.6 폐포 검사

| 검사 | 결과 |
|---|---|
| ① frozen 게이트 측정값 생산자 | 새 게이트 없음 |
| ② consumes 요구 ⊆ 생산자 checks | cpt 의 새 입력 `ppl_slices` 요구(`ppl.disjoint_from_blend` · `split.*` 둘 · `record.lineage`) ⊆ `ppl_text_slices` checks(53.2) · 학습 자료 `blended_jsonl` 요구는 변경 없음 |
| ③ 단계 그래프 | prep `clean`(도메인 13 + 일반 글 셋) → mix `blend-relevance`(판 15) → [`blended` · `ppl_slices`] → cpt `preflight`·`train`(`ppl_slices` 는 선택 제어 입력) → cpt `graft` → eval |

## 54. 판 15 문안 ③ — 다섯 평가 몫 근접 지문 차단 `ndb-1` · 허용 기록 집합 `near-allow`(계약 문안 2026-12-04 · contract-designer · 설계 §10.1 S1-7 · §10.7 지적 1 · plan-reviewer 재리뷰 075656Z 「빠진 것」·080351Z ④·081158Z ①~④ · 생산자 = `docs/tools/eval.md` §48 `leakprint` · 받는 쪽 rl = `docs/tools/rl.md` §3.1 — 구현 회차 MX-ndb 대기 · 〔081158Z 반영으로 이 절 전체를 다시 씀〕)

> 근거: 학습 자료(S1 교사 응답 혼합 · S2 담금질 문답 · S4 강화학습 프롬프트)는 **같은 지문 목록 한 판**으로 다섯 평가 몫(개발 299 · 동결 개발 505 · 봉인 418 · 996 · 보조 1,000)과의 근접 중복을 뺀다(§10.7 지적 1). 지금 mix 의 차단은 차단 목록 파생 층의 정규화 문자열 일치뿐이다(§18). 문항 글은 어느 단계도 읽거나 싣지 않는다(D2-0691·0692) — 지문(해시·MinHash 밴드)과 수·길이만.

### 54.1 판정 함수 하나 — `ndb-1` = 봉인 도구 `final_gen` 의 근접 판정 그대로(081158Z ①)

- **지문만으로 할 수 있는 판정**이 하나뿐이라 그것으로 정한다: 지문 목록 줄은 `{len_norm, exact_key, bands[16]}` 뿐이고 글이 없어 **정확한 Jaccard 는 셈할 수 없다**. 그래서 판정 = ㉠ pbench `gen.near_human`(`tools/pbench/src/pmodel_pbench/gen.py` 111~143줄 — 생성 문항 ↔ 봉인 색인)과 **같은 함수**(공용 사본 — 봉인 도구는 고치지 않고 읽기만, 사본 sha 대조 시험):
  1. 학습 쪽 글에서 **대조 글 변형**을 지음 = (줄기 원글 · 지문 목록 `rules.tmpl` 의 틀 조각을 뗀 줄기) × (정렬한 보기를 붙인 꼴 · 보기 없는 꼴) — `near.compose`·`gen_variants` 와 같은 이음.
  2. **적중** = 어느 변형이든 ⓐ `exact_key` 가 목록에 있음, 또는 ⓑ 목록의 한 줄과 **밴드 열쇠 일치 수 ≥ 3**(`GEN_MIN_BAND_HITS`) **이고** 두 글 길이 비(짧은 ÷ 긴) ≥ 0.5(`GEN_LEN_RATIO`) — **짧은 글 분기는 공용 함수의 실제 분기 그대로**(〔plan-reviewer 141636Z ② · ㉠ pbench `gen.near_human` 111~143줄 · `near.skip_reason` 80~93줄〕): 학습 쪽 글에 `near.skip_reason(원 질문, 원 보기, near_dup)` 이 사유를 내면(`no_text` 어절 0 · `too_few_words` 어절 수 < `near_dup.short_min_words` · `answer_token_only` 어절이 모두 `near_dup.answer_token_vocab` — 숫자를 뺀 뒤) ⓑ 를 하지 않고 ⓐ 만. 목록 쪽은 생산자가 **같은 `skip_reason` 으로** 짧은 글을 가려 그 줄의 `bands` 를 **빈 목록**으로 실음(eval.md §48·§50 — `pbench.near.build_node` 와 같은 분기) → 빈 밴드 줄은 ⓐ 로만 맞음. 글자 수 문턱(`near_dup.exact_max_chars` 20 등)은 **이 판정에 쓰지 않음**(글이 있는 쪽의 정확 Jaccard 판정 `near.accepted` 의 값 — 지문 판정의 분기가 아님. 옛 문안의 「20 이하」는 근거 없는 별도 문턱이라 지움 · 구현 §56.2 ① 과 같음). `near_dup` 값은 목록 `list.json.near_dup`(eval.md §50 ②)에서 읽음.
  3. 사람 값 `holdout.near_dup` 의 「60자부터 Jaccard 0.8 · 사이 선형」은 **글이 있는 쪽**(pbench `overlap`·`final` 의 색인 안 대조 — 정확 Jaccard)의 판정이고, 지문만 가진 쪽에서는 쓸 수 없어 위 밴드 판정이 그것을 갈음한다(봉인 도구가 `final_gen` 에서 이미 같은 갈음을 씀 — 새 규칙 아님). 성질 ㉠(이 회차 셈 — 밴드 16 × 행 4, 한 밴드 일치 확률 J⁴): Jaccard 0.8 이면 일치 밴드 ≥ 3 일 확률 약 0.98, 0.5 이면 약 0.07 → 「0.8 이상을 거의 다 잡고 0.5 근처는 대부분 놓아줌」. 문턱의 정확한 재현율·오탐은 생산자 쪽에서 글이 있는 짝으로 다음 판에 실측(`pbench.overlap` 표와 같은 꼴 — 안건).
- **정규화·판정 함수의 정본 = pbench 소스**(`tools/pbench/src/pmodel_pbench/` norm·mhash·qaunits·near·gen·final — 봉인 도구, 읽기만). mix MX-ndb 의 사본도 **pbench 출처에서 직접** 옮기고 소스 sha256 을 pbench 와 대조한다(eval `nearcopy/` 사본을 다시 베끼지 않음 — 사본의 사본은 출처 대조가 끊김 · eval.md §48.2 ① · §50). 짧은 글 문턱은 받은 목록 `list.json` 머리의 `near_dup`(eval.md §50 ② · ⑤)을 쓰고 `holdout.near_dup` 설정 잎을 따로 읽지 않음(값 한 곳).
- **학습 쪽 줄기·보기 꺼내기 `ndb-text-1`**(색인은 「줄기 + 정렬한 보기」인데 학습 기록은 지시문까지 든 사용자 턴 전체 — 081158Z ①): ① 기록에 구조 칸이 있으면 그것(`meta.qa.question` · 보기 칸 — trainset 이 쓰는 칸 이름 그대로, 구현이 생산자 계약에서 확인) ② 없으면 사용자 턴에서 **고정 지시 글을 뗌**(eval `GEN_INST_V1`·`ANS_INST_V1` · trainset 응답 꼴 지시 — 사본 + sha, rl 객관식 렌더와 같은 사본) → 보기 표지 줄(「A.」·「①」·「1)」·「(가)」 — 계약 상수 `NDB_OPTION_MARKS_V1`)을 보기로, 나머지를 줄기로 ③ 보기가 없으면 줄기 = 지시를 뗀 사용자 턴 전부(보기 없는 변형만). 보기 순서·지시문만 달라진 같은 문항은 ①② 와 「정렬한 보기」로 같은 변형이 됨(시험: 가짜 객관식의 보기 순서·지시문을 바꿔도 같은 판정).
- **계약 질문 — O/X 지시 글 상수**(〔D2-1104 ④〕 respgen 의 O/X 사용자 턴 지시 `QV_OX_STEM_V1` 이 mix `NDB_INSTRUCTIONS_V1` 에 없어, 구조 칸 없이 사용자 턴만 있는 기록을 mix 가 꺼낼 때 지시 글이 진술 앞에 남음 · qverify 는 구조 칸이라 영향 없음): (가) **mix 상수 `NDB_INSTRUCTIONS_V1` 에 `QV_OX_STEM_V1` 사본 한 줄 추가**(이 절 `ndb-text-1` ② 「고정 지시 글을 뗌」 표 — 사본 sha 대조, 구현은 mix 회차) (나) 그대로 두고 qgen 기록은 구조 칸 복원만 믿음 (다) respgen 이 O/X 지시를 render-7 지시로 바꿈(trainset 정본 생기기 전엔 불가). **추천 (가)** — 지시 글을 떼지 못하면 같은 진술이 다른 글로 대조돼 근접 판정을 놓칠 수 있고(§38.3 의 29자 사례와 같은 꼴), 상수 한 줄이라 비용이 작음.
- **소비자 의무 — qgen 산출의 보기 복원**(〔plan-reviewer 161349Z ① · respgen.md §35.13 ③·§35.14 생산자 의무와 같은 문장〕): qverify 산출 기록은 보기를 구조 칸(`meta.gen.options` · 정답 글자 `meta.gen.letter` — 〔D2-1104 ① (b) 문안을 구현에 맞춤 · 기록 바이트 불변〕)으로 보존하고, 그 산출을 받는 mix(`swap-plan`(SFT 경로 qverify → qanswer → **swap-plan** → swap-apply 의 교체 후보 지문 검사 — mix §55.2 ②) · `blend-relevance`(지금 파일럿 — 본 혼합에서 `blend` 로 받으면 `blend` 도 같은 보기 복원·검사 의무 · 〔161735Z ②〕) · `rl` — `sft-overlay` 는 기준 혼합의 near_block 만, qgen 문항을 받지 않음 · 〔161558Z ①〕)는 렌더된 사용자 턴이 아니라 그 구조 칸에서 질문 + 정렬한 보기를 복원해 `ndb-text-1` 과 같은 글로 지문 대조한다 — 적중 0 은 생산자·소비자 양쪽 통일이 구현된 뒤에만 누출 차단의 근거. (mix 쪽 구현 몫 — `ndb-text-1` 의 ① 「구조 칸이 있으면 그것」 갈래에 qgen 칸 이름을 더함)
- **보증하는 단계 — 모든 계약에서 같게**: 지문 목록의 **완전성**은 생산자 eval `leakprint` 가(§48 — `leak.parts_complete`), 학습 기록 쪽 **적중 0** 은 **그 학습 자료를 최종으로 짓는 mix 명령**이 보증한다(아래 표). 다른 단계는 검사하지 않고 그 기록을 확인만 한다.

| 학습 경로 | 검사 주체(적중 0 보증) | 검사 기록이 남는 곳 | 확인하는 쪽 |
|---|---|---|---|
| S1 교사 응답(respgen `selfrw` → mix `sft-overlay`) | **mix `near-allow`**(54.3 — 공통 후보에서 허용 집합) + `sft-overlay`(허용 집합만 남김) | `near-allow` 산출 머리 `list_content_id` · overlay measure `mix.near_block` | sft 는 확인 없음 · rl 은 출발 SFT 혼합(overlay)의 기록 |
| S1 교사 문제 생성(respgen `qgen`·`qverify`·`qanswer` — 판 5 문안 respgen.md §35, 〔2026-12-04 — 책임 표 정본 = respgen.md §35.13〕) | **생성 쪽**(qgen 이 같은 목록으로 생성 문항을 거름) **과** 혼합 쪽(그 산출을 받는 mix 명령) 둘 다 | 각 산출 머리 | rl · 혼합 |
| S2 담금질 문답(사전학습) | **실제 담금질 혼합 명령** — 지금 시범 = mix `blend-relevance`(본 혼합이 `blend` 로 돌면 그 판에서 `blend` 에도 같은 규칙) | measure `mix.near_block` | rl(이식본 출발일 때) |
| S4 강화학습 프롬프트 | mix `rl` | measure `mix.near_block` | rl `edges.leak_list_same` |
| 일반 지시학습(mix `sft`·`sft-instruct-start`) | 그 명령 | measure `mix.near_block` | — |

- **respgen `selfrw` 는 검사하지 않고 「전달 기록」만**(081158Z ②): selfrw 는 사용자 턴을 바이트 그대로 두므로(`selfrw.user_turn_unchanged`) 근접 판정이 입력과 같다 → 검사는 overlay 쪽(위 표). 대신 selfrw 산출 보고·measure 에 **`leak_list_passthrough{input_list_content_id(입력 혼합 산출의 measure `mix.near_block.list_content_id` — 없으면 null), checked_here: false}`** 를 그대로 적는다(respgen.md §34.9 — 모든 selfrw 갈래). 지금 입력 혼합(`sft-mix-qwen3-4b-pick5`)은 지문 목록 전에 만든 산출이라 값 null — 정상(overlay 가 검사).
- **rl 쪽에 맞출 요청**(rl.md §3.1 은 다른 설계자 절 — 고치지 않음): ① 같은 목록 대조 (나) 의 재료를 「respgen 산출의 resolved_config」가 아니라 **출발 SFT 혼합(overlay)의 `mix.near_block.list_content_id`·`near-allow` 머리**로(respgen 은 지문 목록을 입력으로 받지 않아 resolved_config 에 그 칸이 생기지 않음 — 요구하면 정상 교사 자료가 거부됨) · respgen 의 `leak_list_passthrough` 는 보지 않거나 null 허용 ② (다) 의 담금질 혼합 명령 이름을 `blend` → 지금 시범의 **`blend-relevance`**(본 혼합이 `blend` 로 돌 때 그 판에서 둘 다).

### 54.2 받는 명령 · 입력 · 처분

- **받는 명령**: `sft` · `sft-instruct-start` · `blend-relevance` · **`blend`**(〔161857Z〕 본 혼합에서 qgen 산출을 받을 때 — §55.1) · `rl` 은 입력 **`leak_list`**(하나 · 제어 입력 — 권리·parents 밖, 실행 열쇠 안) + 파라미터 `near_block`(bool · 기본 거짓 — 거짓이면 본문에서 빠지고 지금 run 바이트·열쇠 그대로). `sft-overlay` 는 `leak_list` 대신 **`allow_ids`**(54.3 산출 — 제어 입력)를 받음. 새 명령 `near-allow` 는 `leak_list` 필수.
- **요구**(types `requires` — 생산자 checks 에 있음): `leak.parts_complete` · `leak.fields`. 시작 전 검사 **`inputs.leak_list_parts`**(몫 정확히 다섯 · 몫마다 `items = expected` · 줄 셈과 같음 · **`list.json.rule = "leakprint-1b"`**(eval.md §52 ② — 옛 판 `"leakprint-1"` 목록 거부) · `list.json.near_dup` 이 있음(짧은 글 문턱의 출처)) · **`inputs.leak_list_no_text`**. 어기면 시작하지 않음(`input_invalid` — 「지문 목록이 없거나 몫이 빠졌거나 수가 모자라거나 글 칸이 있음 — eval leakprint 의 승인 판을 받아 같은 명령」).
- **학습 쪽 대조 단위**: `sft`·`sft-instruct-start`·`rl`·`near-allow` = 기록의 **모든 사용자 턴**(다턴 포함 — 턴마다 `ndb-text-1`) · `blend-relevance`·`blend` = 담금질·문답 기록의 질문(`meta.qa.question` — null 이면 `meta.qa.instruction`) — 단 **`qgen_verified_jsonl` 기록은 §54.1 추출 규칙**(질문 줄기 + `meta.gen.options` 정렬 보기 · O/X 는 지시 줄 뗀 진술 · 단답은 질문 — 「소비자 의무 — qgen 산출의 보기 복원」)으로 대조(〔161857Z〕). 원문 문서는 대상 아님(문서 쪽 겹침은 prep `cross` 의 `eval_overlap` 표시 — prep.md §17.7).
- **처분**: 적중 기록은 산출에서 뺌 — 사유는 지금 닫힌 목록의 **`blocklist`**(새 사유 이름 없음 · 근접 몫은 measure 로 가름).
- **대조 불가 기록의 처분**(081158Z 「빠진 것」): 대조할 글이 없는 기록(담금질 문답의 질문·지시 칸이 모두 없음 · 사용자 턴이 빈 기록)은 **넣지 않는다**(뺌 — 사유 `blocklist`, measure 칸 `unscannable`). 그래서 「잔여 적중 0」(54.4 사후 검사)은 산출에 든 학습 기록 **전부**에 대한 말이 된다. 대조 불가 몫이 담금질 문답 후보의 1% 를 넘으면 산출은 내되 사람 보고에 원천별 수를 적음(문답 생산자 칸 결함 신호 — 혼합을 보류할지는 사람 판단).

### 54.3 허용 기록 집합 `near-allow` — 교사 비교 두 갈래의 문항 구성을 같게(081158Z ③ · 리뷰어 대안 채택)

- **왜**: 생각 켬 갈래(`think31b_rp10`)에만 새 차단을 걸고 생각 끔 대조군(`full31b_rp10`)은 사후 집계만 하면, 걸린 기록이 하나라도 있을 때 두 학생의 점수 차에 「교사 응답 방식」과 「학습 문항 구성」이 섞인다.
- **무엇**: 새 mix 명령 **`near-allow`**(CPU · GPU 생성 전에 한 번) — 입력 `base`(두 갈래 공통 표본 혼합 — 지금 `sft-mix-qwen3-4b-pick5`) · `replay`(되새김 후보 — selfgen 다섯) · `leak_list` → 산출 역할 `allow_ids` · 새 타입 **`near_allow_ids`**(초안 — 구현 커밋에 types.toml): files `allow.json` · `ids/shard_{idx:06d}.jsonl.zst`(줄 `{id, from: base | replay}` — 글 없음). `allow.json` = `{rule: "ndb-1", list_content_id, inputs{base, replay[]}(content_id), counts{base_in, base_allowed, replay_in, replay_allowed, hits{by_part{<몫>: n}, exact, band}, unscannable}, allowed_ids_sha256}`.
- **두 overlay 가 함께 읽음**: `sft-overlay` 가 `allow_ids` 를 받으면 ⓐ base 줄 가운데 허용 밖 id 는 산출에서 뺌(덧씌움 여부와 무관 — 사용자 턴 판정이라 두 갈래 같은 줄이 빠짐) ⓑ 되새김 후보 가운데 허용 밖은 몫 채우기 전에 뺌(`excluded.blocklist` 칸) ⓒ `allow_ids` 의 `inputs.base`·`replay` content_id 가 이 run 의 `base`·`replay` 와 같아야 함(다르면 `input_invalid`) ⓓ measure `mix.near_block{list_content_id(allow.json 에서), allow_content_id, **final_pairs_ordered_sha256**, final_ids_sha256(보조)}` — 〔plan-reviewer 141636Z ①〕 **재사용·비교 근거 = `final_pairs_ordered_sha256`** = 산출 기록을 **학습 입력 순서**(산출 샤드 번호 순 · 샤드 안 줄 순 — sft 가 읽는 순서, sft 의 섞기는 이 순서와 씨앗으로 정해짐)대로 「`<from>:<id>`」(from = `base` | `replay` — 허용 단위와 같은 쌍)를 「\n」 으로 이은 UTF-8 의 sha256. **`final_ids_sha256`(id 만 정렬 — 순서·출처 무관 집합)은 보조 칸**으로만 두고 판정에 쓰지 않음(같은 id 집합이라도 순서·출처가 다르면 학습 노출이 달라짐 — §55.2 가 순서·저장점 노출을 가르는 것과 같은 까닭). 사후 검사 `mix.near_block_residual` = 산출 id ⊆ 허용 집합.
- **비교가 성립하는 조건**(data-engineer 가 확인 · 어긋나면 비교 무효로 보고): 두 overlay 산출의 `allow_content_id` 가 같고 **`final_pairs_ordered_sha256` 이 같음**(되새김 몫·씨앗·`on_fail = keep_original` 이 같으면 같아야 함 — 보조 `final_ids_sha256` 만 같은 것으로는 성립하지 않음). 교사 응답은 다시 만들지 않는다(허용 집합은 사용자 턴만 봄).
- **저장점까지 실제로 소비한 기록의 대조**(〔plan-reviewer 141912Z 조건 2〕 — 순서 해시가 같아도 두 갈래는 응답 길이가 달라 같은 학습 예산·같은 판정 저장점에서 소비한 기록이 다를 수 있음): §55.2 의 저장점별 노출 비교 절차(`gswap-exp-2` 의 셈 방식)를 재사용해, **첫 파일럿에서 두 갈래(생각 켬 `it_think31b` · 생각 끔 대조군)의 학습 run 을 각자의 판정 저장점과 함께 sft `trained-ids`(칸 정본 sft.md §42.32 — `lists/trained.json` · `records.jsonl.zst` 의 `trained_times`·`tokens`·`loss_tokens`)로 돌려** ⓐ 저장점까지 소비한 `(from, id)` 집합 ⓑ 기록별 반복 횟수(`trained_times`) ⓒ 실제 되새김 비율(소비한 `replay` 기록 ÷ 소비한 기록 — 건수·학습 토큰 둘 다)을 대조한다(data-engineer — 도구 밖 대조 · 결과는 수만). 셋 가운데 하나라도 다르면 **두 학생의 점수 차이에 교사 응답 방식뿐 아니라 학습 노출 차이도 들어 있다고 보고에 적음**(차이의 크기 — 집합 차 건수·반복 횟수가 다른 기록 수·되새김 비율 차 — 를 함께). 같을 때만 「생각 켬 효과」로 읽음. respgen.md §34.9 가 이 줄을 가리킴.
- **견줌 조건(레시피 실행 순서 주석 · §56.6 과 같은 문장 — plan-reviewer 155240Z ①)**: 기존 대조군 산출(`full31b_rp10`)의 모든 (출처, id) 쌍이 허용 집합 안이고 final_pairs_ordered_sha256 이 생각 켬 혼합(`think31b_rp10`)과 같을 때만 기존 점수(`it_full31b_*`)를 재사용하고, 어느 하나라도 어긋나면 `full31b_rp10_nb`(근접 차단 켠 대조군 — 같은 swap + allow_ids)를 새로 지어 학습·채점한다. 스위치: `sft.selfrw.near_allow_ready` 는 세 산출(eval_leakprint v1 · mix_near_allow pick5 · respgen pick5_think31b) 승인이 모두 확인된 뒤에만 켠다(둘만 승인된 때 켜지 않음). 판 번호: 지문 목록(eval-leak-fingerprints-v1)·허용 집합(sft-pick5-near-allow-v1)의 첫 승인 판이 v1 이 아니면 그것을 받는 참조(@v1 — mix_near_allow 의 leak_list · think31b_rp10 의 allow_ids · 새 mix run 초안)의 판 번호를 승인 판으로 함께 고친다.
- **생각 끔 대조군 `full31b_rp10` 의 처리**: 그 run 은 이미 배선돼 곧 돌거나 끝나므로 바꾸지 않는다(열쇠 보존). `near-allow` 산출이 나오면 ⓐ 그 산출의 기록 id 가 모두 허용 집합 안이고(= 걸린 기록이 그 산출에 없음) 같은 규칙으로 계산한(data-engineer — 그 산출을 학습 입력 순서대로 읽어) `final_pairs_ordered_sha256` 이 생각 켬 갈래와 같으면 **그대로 대조군**(재학습 없음) ⓑ 아니면 새 run **`full31b_rp10_nb`**(같은 swap + `allow_ids`)로 다시 섞고 파일럿·채점 다섯을 다시 돌려 그것을 대조군으로 함(CPU 섞기 + GPU 학습 — 교사 생성은 다시 하지 않음).
- **배선 자리(지금은 막아 둠)**: 도구에 `near-allow`·`allow_ids` 가 없어 레시피 로더가 거부하므로 이 회차는 배선하지 않는다. 대신 생각 켬 갈래의 overlay `think31b_rp10` 에 **`enabled_by: sft.selfrw.near_allow_ready`(false)** 를 걸어, 생성 스위치(`think_ready`)만 켜서는 overlay·학습으로 넘어가지 못하게 함 — MX-ndb 구현 + `eval-leak-fingerprints-v1`·`near-allow` 산출 승인 뒤 `allow_ids` 입력을 배선하고 켬. 레시피에 단계 초안(주석)을 둠.

### 54.4 남기는 곳 · 사후 검사

- measure **`mix.near_block`**(`near_block` 참이거나 `allow_ids` 를 받은 run): `{rule: "ndb-1", list_content_id(판 식별자), allow_content_id(overlay 만), parts{<몫>: items}, checked_records, checked_texts, unscannable, hits{by_part{<몫>: n}, exact, band}, dropped, by_source{<원천>: n}, train_text_len{p50, max}, hit_train_text_len{p50, max}, turn_scanned_no_struct{records, norm_len{p50, max}}(〔plan-reviewer 124946Z ⓑ〕 **구조 칸(`meta.qa.question` 등)이 없어 사용자 턴 전체로 대조한 기록의 수**와 그 대조 글의 **정규화 뒤 글자 수 중앙값·최댓값** — 새 길이 문턱 없음. **측정 정의**: 이 칸은 「지문이 붙은 채 대조됐을 수 있는 경로의 크기」이지 **누출 건수가 아니다** — 사용자 턴에 지문이 붙으면 길이 비 0.5 에 못 미쳐 같은 기출을 놓칠 수 있으므로, 이 경로에서는 「잔여 적중 0」(`mix.near_block_residual`)이 누출 없음을 뜻하지 않는다(eval.md §50.1). 보고에 그렇게 적음), final_pairs_ordered_sha256(overlay 만 — 학습 입력 순서의 (from, id) 쌍 해시 · 판정 근거) · final_ids_sha256(overlay 만 — 보조, 순서·출처 무관 · 판정에 쓰지 않음)}`. 평가 문항 id·글·`eval_ref` 별 목록은 남기지 않음. 몫별 겹침 건수의 정본은 이 measure(와 `near-allow` 의 `allow.json`) 하나.
- 사후 검사 **`mix.near_block_residual`**: 산출을 다시 읽어 같은 함수로 적중 0 · 대조 불가 0(뺐으므로) · overlay 는 산출 id ⊆ 허용 집합.
- 같은 판 묶기: 레시피의 모든 `leak_list` 참조(mix 의 S1·S2·S4 run · `near-allow` · rl · qgen)가 **같은 문자열 하나**(`art://eval/eval-leak-fingerprints-v1@v<N>`) — 폐포 시험(test-engineer).

### 54.5 판 · 구현 · 폐포

- 판 15(§52·§53 과 같은 판). `[compat]` 의 명령들이 판 14 산출을 덮음(`near_block` 거짓·`allow_ids` 없음이면 바이트 같음 — 골든). 새 명령 `near-allow`.
- 구현 회차 MX-ndb(tool-builder mix — 명세 한 단락): pbench `gen.near_human`·`near.compose`·`bands_of`·`skip_reason`·`exact_key`·`FN.compare_key` 공용 사본 · `ndb-text-1`(구조 칸 → 지시 떼기 → 보기 표지) · 입력 `leak_list`(네 명령)·`allow_ids`(overlay) · 새 명령 `near-allow` · 파라미터 `near_block` ·(짧은 글 문턱은 목록 머리 `near_dup` — 설정 잎을 따로 읽지 않음) · 시작 전 검사 둘 · 처분(`blocklist` 재사용 · 대조 불가 뺌) · measure · 사후 검사 · tool.toml. **시험**: 몫 하나 빠진 목록 · 수 모자람 · 글 칸 → input_invalid(음성 대조) · 가짜 객관식의 보기 순서·지시문을 바꿔도 같은 판정 · 밴드 2개 일치는 적중 아님·3개는 적중(길이 비 경계 0.5 포함) · 짧은 글은 완전 일치만 · 대조 불가 문답이 빠지고 셈 · 두 overlay 가 같은 `allow_ids` 로 같은 `final_pairs_ordered_sha256`(음성 대조: 같은 id 집합이라도 줄 순서나 출처를 바꾸면 값이 갈림 — 보조 `final_ids_sha256` 은 같음) · 거짓이면 판 14 골든 같음 · 공용 사본 sha. 어림 1~1.5 실작업일. 영향받는 도구: mix(코드) · eval(생산자 §48) · respgen(`leak_list_passthrough` 기록 — §34.9) · rl(소비 — 위 요청).
- 폐포: ① 새 게이트 없음 ② 소비 요구 `leak.parts_complete`·`leak.fields` ⊆ `eval_leak_fingerprints` checks · overlay 요구(allow.json 칸·`inputs` 대조) ⊆ `near_allow_ids` checks(초안: `layout.allow_shards` · `allow.fields` · `allow.ids_unique` · `allow.counts_recount`) ③ eval `leakprint` → mix `near-allow` → mix `sft-overlay`(두 갈래) → sft → eval · eval `leakprint` → mix `blend-relevance`·`rl`·`sft` → cpt·rl·sft — 끊긴 간선 없음.

### 54.6 계약 보완 — MX-ndb 구현 보고(§56.4) 처리 · 배선(2026-12-04 · contract-designer · MX-ndb 병합 D2-1087 뒤 · 이 절이 §54.1~§54.5 와 겹치면 이 절이 이김)

| # | §56.4 물음 | 결정 | 반영 |
|---|---|---|---|
| ① | 짧은 글 문턱 문안 | 「`exact_max_chars` 20 이하」는 공용 함수 분기에 없음 — **지움**(141636Z ② 회차에 §54.1 ② 를 이미 고침 ㉠). 실제 분기 = 학습 쪽 글에 `near.skip_reason` 이 사유를 내면 완전 일치(ⓐ)만, 아니면 밴드 판정(ⓑ)도 | §54.1 ② 그대로(확인) |
| ② | measure 이름 | 계약 이름 **`turn_scanned_no_struct{records, norm_len{p50, max}}`** 유지 — 지시서의 `long_turn_no_struct` 는 오기(확인만) | 변경 없음 |
| ③ | Jaccard 문턱 | 이 판정에는 **Jaccard 문턱이 없다 — 밴드 판정(일치 밴드 ≥ 3 · 길이 비 ≥ 0.5)과 완전 일치뿐**. §54.1 ③ 의 Jaccard 0.8 은 「글이 있는 쪽(pbench 색인 안 대조)의 사람 값과 밴드 판정의 관계」를 설명하는 글이지 이 판정의 문턱이 아님(구현·시험에 Jaccard 를 셈하는 곳 없음) | 이 줄 |
| ④ | blend 규칙 문답의 보기 | **(가) 지금대로** — 규칙 문답(trainset `cpt_qa_jsonl`)은 보기가 기록 최상위 `qa.options`(meta 밖)에 있으므로 그것을 `ndb-text-1` ① 의 「구조 칸 — 보기 칸」으로 읽음(질문만 대조하면 색인의 「줄기 + 정렬한 보기」와 길이 비가 갈려 놓침 — 보기까지 쓰는 쪽이 색인과 같은 대조 글) | §54.2 「학습 쪽 대조 단위」의 blend-relevance 줄: 질문 = `meta.qa.question`(없으면 `meta.qa.instruction`) · **보기 = `meta.qa.options[].text`(지시학습 기록) 또는 기록 `qa.options`(규칙 문답)** |
| ⑤ | 새 검사 이름 | 둘 다 계약에 수록: **`params.near_block_inputs`**(param_invalid — `leak_list` 를 주고 `near_block` 이 거짓, 또는 near_block 을 받지 않는 명령(blend)에 두 칸 — 〔162034Z〕 **이 「blend 거부」는 판 15 의 blend(qgen 문답을 받지 않는 blend)에만** 적용 · 판 16 에서 `qa` 에 `qgen_verified_jsonl` 입력이 있는 blend 는 §55.1 ③ 의 필수 규칙을 따르고 §54.2 소비 목록에 듦 — 〔162144Z〕 두 갈래: ⓐ `leak_list` 누락 또는 `near_block` 꺼짐 = `param_invalid`(검사 `params.near_block_inputs` — 파라미터를 고침) · ⓑ 둘 다 있으나 그 목록 판(content_id)이 qgen 입력 산출 머리의 목록 기록(qverify 산출 `leak.list_content_id` · qanswer 산출 `leak_list_passthrough.input_list_content_id`)과 다름 = `input_invalid`(검사 `inputs.qgen_leak_same` — 입력을 고침)) · **`inputs.allow_ids_match`**(input_invalid — `allow_ids` 의 `allow.json inputs.base·replay` content_id ≠ 이 overlay run 의 base·replay · §54.3 ⓒ 의 이름) | §54.2 · §54.3 ⓒ |
| ⑥ | `ndb-text-1` 이 떼는 「응답 꼴 지시」 범위 | 계약 상수 **`NDB_INSTRUCTIONS_V1`**(사본 — 각 글의 출처 sha 를 상수에 기록, 시험이 출처와 대조) = eval render-7 지시 `GEN_INST_V1` · 답 꼴 지시 `ANS_INST_V1`(ans-inst-1) · trainset 답 꼴 꼬리 넷(`doctasks.RL_TAIL` · `calctasks.RL_TAIL` · `qatasks.SET_RL_TAIL` · `qatasks.ISSUE_RL_TAIL`) + 같은 꼴 꼬리의 일반식(「마지막 줄에 「답: …」 꼴로 … 적으십시오」) 하나 · 「질문:」 머리. trainset 의 과제 틀 지시(「다음 글을 읽고 …」 등)는 **떼지 않음** — 그 기록은 구조 칸이 있어 ① 로 감. 더 뗄 글이 생기면 이 상수에 더함 — **판 규칙**(〔2026-12-04 contract-designer · MX-qg 미결 · D2-1105·D2-1122 — (가) 채택〕): ⓐ 그 표를 쓴 승인 산출이 없으면(파일럿 전) `V1` 안에 더함 ⓑ 승인 산출이 있으면 **더한 뒤 그 산출을 같은 입력으로 다시 세어 ① 판정(허용 id·적중 집계)·순서 해시·measure 가 같고 ② 산출 내용 파일(`allow.json` · `ids/` 목록 샤드 — 승인 산출의 manifest 에 든 내용 파일)의 바이트가 같음이 확인될 때만**(〔193042Z ①〕 `[compat]` 증거 — 바이트를 대조한 파일 목록과 결과를 구현 기록 §57.3 에 구현자가 적음 · 구현 후속) `V1` 안에 더함 ⓒ 하나라도 달라지면 `NDB_INSTRUCTIONS_V2` 로 판을 올림. ㉡ D2-1122: respgen O/X 지시 줄(D2-1105)을 V1 에 더함 — 승인된 near-allow v1 산출의 재셈은 허용 id 10,716 · 집계 · 순서 해시 · measure 일치(§57.3). **〔D2-1135 — 잠정 해제·확정〕 바이트 대조 완료**: 판 16 코드로 별도 출력 루트에서 다시 지은 산출 id 가 승인 산출과 같은 `62abaf6033ab` 이고 내용 파일 바이트가 같음 — `allow.json`(1,241 바이트 · sha256 앞 `8c717b4dca682178`) · `ids/shard_000000.jsonl.zst`(48,525 바이트 · `7bec76c3da84bddc` — `ids/` 샤드는 이 하나) · 덧붙여 `resolved_config.yaml`(`e8f9fc8ca4bd78db`) · manifest `files[]`·measure `mix.near_block` 같음(다른 것은 `derivation_key`·실행 시간 값뿐) → ⓑ 에 해당, `NDB_INSTRUCTIONS_V1` 유지 확정. 근거 = §57.3 「바이트 대조」 줄 | §54.1 「`ndb-text-1`」 ② |

- **배선**(이 회차 — 레시피): 단계 `eval_leakprint`(run `v1` — 실단계 · CPU · eval.md §50.2) · 단계 `mix_near_allow`(run `pick5` — 실단계 · `leak_list = eval-leak-fingerprints-v1@v1`, 첫 승인 판이 v1 이 아니면 모든 참조를 함께 고침) · overlay `think31b_rp10` 에 `allow_ids`(**`leak_list`·`near_block` 은 주지 않음** — `sft-overlay` 는 그 둘을 받지 않고 허용 집합만 받음 §54.2) · 스위치 `sft.selfrw.near_allow_ready` 는 false 유지(켤 조건 = `eval_leakprint` 승인 · `mix_near_allow` 승인 · 교사 생각 켬 생성 산출 승인 — 레시피 주석) · 새 mix run(sft·sft-instruct-start·blend-relevance·rl)의 `leak_list` + `near_block` 은 주석 초안(`near_block` 의 설정 잎 `mix.near_block` 은 mix 소유 접두라 `[config_reads.leaves]` 처분과 한 커밋 — 배선 회차). 흐름 `research` uses 에 두 단계.

## 55. 판 16 안건 문안 — respgen `qgen` 계열 산출 받기(계약 문안 2026-12-04 · contract-designer 3회차 · 생산자 계약 = respgen.md §35 — 구현 회차 MX-qg 대기, R-qg 병합 뒤)

> 근거: 사람 결정 D2-1007(CPT 담금질 문답을 청크별로 다양하게 · SFT/RL 문답 적극 생성) · D2-1013(용도 셋 기준) · respgen.md §35(생산자 — 특히 §35.13 지문 검사 책임 표 · §35.14 타입 · §35.17 확대 조건) · 이 문서 §52(`rsn-share-1`) · §54(`ndb-1`·`near-allow`) · plan-reviewer 리뷰 `work/codex/plan-review/20261204T084019Z/REPORT.md` 지적 1·「빠진 것」. 기존 run·기존 입력의 출력 규칙은 바꾸지 않는다(새 입력을 준 run 만 판 16).

### 55.1 담금질(`blend`·`blend-relevance`) — `qa` 역할이 `qgen_verified_jsonl` 을 받음

- 〔161735Z ②〕 지금 파일럿 담금질은 `blend-relevance` 이고, 본 혼합에서 `blend` 로 qgen 산출을 받으면 **`blend` 도 같은 의무**(§54.1 「소비자 의무 — qgen 산출의 보기 복원」 — 구조 칸에서 질문 + 정렬 보기를 복원해 `ndb-text-1` 과 같은 글로 지문 대조 · 아래 시작 전 검사 셋).

- **타입**: `qgen_verified_jsonl` 은 `synthetic_jsonl` 의 자식(respgen.md §35.14) — `qa` 역할이 하위 타입을 받으므로 선언 변경 없음. 대신 시작 전 검사 셋:
  1. `inputs.refiltered` 의 판정자를 타입별로: qagen 산출 = 지금 그대로(measure `qagen.answer_shape.checked`) · **qgen 산출 = measure `respgen.qverify.counts` 가 있고 타입 요구 `qgv.verified` 를 지난 기록**(그 판정자를 이 타입에 쓰지 않으면 모든 qgen 입력이 `input_not_refiltered` 로 막힘 ㉠ tool.toml 198줄).
  2. **새 `inputs.qgen_mode`**: qgen 입력의 산출 머리 `mode = cpt` 만(sft·rl 용도 산출은 `input_invalid` — 「한 문항은 한 용도에만」 respgen.md §35.4) · 참고 행 검증 산출(`reference: true`)도 거부.
  3. **qgen 입력이 하나라도 있으면 지문 차단 필수 — 두 갈래**(〔162144Z〕 §54.6 ⑤ · respgen.md §35.13 책임표와 같은 문장 — 「qgen 산출은 지문 차단 없이 섞을 수 없음」): ⓐ `leak_list` 누락 또는 `near_block` 꺼짐 = `param_invalid`(검사 `params.near_block_inputs` — 파라미터를 고침) · ⓑ 둘 다 있으나 그 목록 판(content_id)이 qgen 입력 산출 머리의 목록 기록(qverify 산출 `leak.list_content_id` · qanswer 산출 `leak_list_passthrough.input_list_content_id`)과 다름 = `input_invalid`(검사 `inputs.qgen_leak_same` — 입력을 고침). 입력 머리에 목록 기록이 없어도 ⓑ(`input_invalid`).
- **꼴 표지**: qgen 꼴 id(`QG_FORMS_V1` — respgen.md §35.7)의 flags 사본(`judged_task_like` · `structural_2hop` · **`model_generated = true`**) — 꼴 몫 상한(`cpt.qa_type_caps`)·꼴 묶음 상한이 같은 풀에서 셈. **`model_generated_max` 0.30(D2-0213)과의 충돌은 열린 결정 Q2-277** — 결정 전에는 qgen 입력 run 도 0.30 을 그대로 지킨다. **처분 둘을 나눔**(〔191015Z ④ · §57.4 ⑤ — 구현 규칙 그대로〕): ⓐ **상한에서 멈춤** — 규칙 문답을 뺀 갈래는 모델 생성 꼴 0.30 상한 때문에 qgen 문답을 붙일 수 없어 시작 전 검사가 `share_unmet` 으로 거부 → 그 학습 효과 갈래는 **Q2-277 결정까지 보류**(qgen 품질 결함이 아님 · 재실행 없음) ⓑ **허용 범위 안에서 덜 채움** — Q2-277 로 예외가 허용됐는데 qgen 공급이 목표 담금질 몫에 못 미침 → `share_unmet`(지금 규칙) 뒤 respgen §35.17 ⑤ 비용 상한 처분과 같이 **두 갈래 모두 같은 낮은 담금질 몫으로 맞춘 대조 run 을 새로 두거나** 생성을 더할지 사람이 정함(조용히 덜 섞어 학습하지 않음).
- **답 렌더**: `qa_answer_render`(지금 `span_sentence`)가 qgen 산출 머리의 `profile.answer_form` 과 같아야(다르면 `input_invalid`) — qgen 기록의 `meta.gen.answer{span, sentence, …}` 는 qagen 과 같은 칸. **〔191015Z ④ · §57.4 ④ (a)〕 qgen 4지(`mcq4_v`) 문답은 검증한 보기 순서를 학습 문답에도 보존**: 렌더 = 「물음: <줄기>」 + 보기 줄(`meta.gen.options` 를 qverify 산출의 순서 그대로 「A. …」 꼴) + 「답: <정답 글자>. <보기 글>」(+ 근거 문장) — 보기 없이 글자만 붙으면 보기 누락의 영향이 생성 문답의 효과에 섞임. qgen 입력이 있는 run 에만 이 렌더(판 16 — 기존 run 바이트 불변 · 구현 몫).
- **새 run(갈래 — 대조군 불변)**: `blend_pilot_relevance` 단계에 run **`gemma-4-12b-base-qgen`** — 지금 run `gemma-4-12b-base` 와 같은 참조·같은 설정 읽기, `rule_qa`·qagen `qa` 목록을 빼고 `qa` ← qgen 담금질 산출(원천별) · `leak_list` · `near_block` 참. 지금 run 은 그대로(규칙 변환 문답 대조군 — D2-1007 의 「대체」는 학습 효과 파일럿 뒤 사람 결정, Q2-273). 같은 학습 토큰 수·같은 담금질 몫이 되도록 `anneal_qa_share` 를 같은 잎에서 읽음(문답이 모자라면 시작 전 검사가 지금 규칙대로 거부 — 필요 문답 토큰은 지금 승인 산출의 `mix.qa_anneal` 로 정함).

### 55.2 지시학습 교체 갈래 — 새 명령 `swap-plan`·`swap-apply`·`swap-exposure`(〔5판 — 재검토 `work/codex/plan-review/20261204T093340Z/REPORT.md` ①~④·「빠진 것」 반영으로 이 절 전체를 다시 씀 · 처음 문안의 「덧붙임 역할」(090156Z ②)과 4판의 「overlay 새 역할 `gen_swap` + 대조군 새 overlay run」을 대체〕)

- **왜 교체인가**: 한 갈래에만 기록을 덧붙이면 학습 기록 수·학생 토큰·걸음 수·되새김 몫이 함께 달라져, 개발 점수 상승·감시 하락의 원인이 「문답 품질」과 「학습량」으로 섞인다. 그래서 두 갈래에 **같은 크기의 교체 몫**을 두고 그 몫을 채우는 기록만 다르게 한다(리뷰어 대안 — 되새김 몫 통제 근거: Google 권장 5~15% ㉡ `docs/research/2026-12-04_gemma-tuning-site-sections.md` · 우리 10% 실측).
- **왜 대조군 혼합을 새로 만들지 않나**(〔093340Z ①〕): 대조군은 **이미 학습한 혼합 그대로**(지금 `it_think31b` 가 학습한 overlay 산출 — 이하 「기준 혼합」)다. 4판처럼 대조군 overlay 를 새로 만들면 바이트·순서가 같아도 새 산출 식별자가 생겨 기존 학습의 `trained-ids`(`records_content_id` = 옛 혼합)와 이어지지 않는다. 그래서 **교체 계획을 별도 산출**(`swap-plan`)로 내고, 처리군 혼합만 그 계획으로 새로 짓는다(`swap-apply`). 기준 혼합은 바뀌지 않고 대조군 학습도 다시 하지 않는다.

**명령 셋**(모두 CPU · GPU 없음)

| 명령 | 입력 | 산출 | 하는 일 |
|---|---|---|---|
| **`swap-plan`** | `base`: mixed_training_jsonl(기준 혼합 — 승인 산출 하나) · `gen_swap`: qgen_sft_jsonl(many) · `leak_list`(필수) · `tokenizer`(학생 — 기준 혼합을 학습한 run 의 init 과 같은 판) | 역할 `plan` · 새 타입 **`mix_swap_plan`** | 교체 자리 고르기·짝 짓기·토큰 맞춤·학습 전 판정(규칙 `gswap-2`) |
| **`swap-apply`** | `base`(같은 참조) · **`swap_plan`**(swap-plan 산출 — 〔D2-1122 ① (b)〕 입력 역할 이름을 산출 역할 `plan` 과 갈라 선언 parents 에 실음 · 구현 후속) · `gen_swap`(같은 참조) · `tokenizer`(학생 — 풀이 몫 셈 · `plan.tokenizer_content_id` 와 같아야 — §57.2 ⑪) · **`control_trained`**(필수 — 기존 대조군 학습 run 을 판정 저장점과 함께 돌린 sft `trained-ids`, 시작 전 검사 `inputs.control_link`) | 역할 `mixed` · `mixed_training_jsonl`(처리군 혼합) | 계획의 짝대로 기준 혼합의 교체 자리 기록만 새 기록으로 바꿈 — 학습 전 판정이 `ok` 가 아니면 **산출을 내지 않음**(오류 `swap_not_comparable` · class human · exit 2) |
| **`swap-exposure`** | **`swap_plan`**(같은 까닭 — 구현 후속) · `control_trained`·`treatment_trained`(sft `trained-ids` — 칸 정본 sft.md §42.32) · `treatment`(swap-apply 산출) | 역할 `exposure` · 새 타입 **`mix_swap_exposure`** | 학습 뒤 층별 실제 노출량·비교 성립 판정(규칙 `gswap-exp-2`) |

**규칙 `gswap-2`(`swap-plan` — 계약 상수)**
1. **층** = (원천 갈래 × 꼴 묶음 {4지, O/X, 단답}) — 기준 혼합의 답 줄 기록(`srw-split-1`)과 qgen 기록을 같은 층 표로 나눔.
2. **qgen 후보 거름**: `gen_swap` 기록의 사용자 턴에 `ndb-1`(leak_list) — 적중은 후보에서 뺌(셈만) · 산출 머리 `leak_list_passthrough` 가 이 run 의 `leak_list` 와 다르면 `input_invalid`(§55.1 ③ 과 같은 검사 `inputs.qgen_leak_same`).
3. **교체 자리와 짝**: 층마다 n_s = min(round(`gen_swap_share` × 층 기준 답 줄 수), 층 qgen 후보 수) — 기준 혼합에서 `sha256("gswap:<seed>:<id>")` 순으로 **빠질 기록 n_s 개**(집합 S)를 고르고, 같은 층 qgen 후보를 `sha256` 순으로 붙여 **짝 (빠진 id, 들어간 id)** 을 지음(〔093340Z ②〕 — 짝 표가 있어 처리군 혼합만으로도 S 를 다시 셈).
4. **학습 전 토큰 맞춤**: 층마다 들어간 기록의 학생 렌더 토큰 합이 그 층 S 토큰 합의 ±`token_tol` 안에 들도록, 들어갈 후보를 `sha256` 순으로 바꿔 끼움(n_s 고정). `token_tol` ← 설정 **`sft.selfrw.gen_swap_token_tol`**(0.02 — **시범값**: 공식 권고·실측 근거 없음. 기준은 **총 렌더 토큰**. 품질 파일럿의 층별 길이 분포를 본 뒤, 학습 효과 채점을 열기 전에 조율자가 값을 장부에 사전등록하고 **설정 파일에 그 값을 그대로 둠** — 명령줄에서 같은 판정이 재현되게 · 〔093340Z ③〕).
5. **학습 전 판정 `pre_status`**(〔093340Z 「빠진 것」 · 094030Z ② · 191015Z ②〕 — 위에서부터 처음 걸린 값 하나): **`boundary_mismatch`**(〔191015Z ②〕 들어갈 qgen 기록의 계보 — `qgen_sft_jsonl` 산출(qanswer) → 부모 qverify 산출 — 의 resolved_config 에 적힌 **보존 단위 목록(registry)·차단목록(blocklist) content_id** 가 기준 혼합의 resolved_config 에 적힌 같은 두 목록과 다르거나, 계보에서 그 기록을 찾을 수 없음 — 판 불일치 수·계보 누락 수를 `plan.json` `boundary{registry_mismatch, blocklist_mismatch, lineage_missing}` 에 적고 하나라도 0 이 아니면 이 값 · §18·§54.3 보존 경계: 들어간 기록도 기준 혼합과 같은 판의 경계를 지났다는 연결) · `leak_list_mismatch`(**기준 혼합**의 measure `mix.near_block.list_content_id` 가 없거나 이 run 의 `leak_list` content_id 와 다름 — 그대로 복사되는 공통·되새김 기록에 이 목록 판의 보증이 없음) · `swap_none`(Σ n_s = 0 — 바꿀 것이 없음) · `tokens_mismatch`(빈 층을 뺀 어느 층이든 |Δ토큰| ÷ S 토큰 > `token_tol`) · `ok`. **`ok` 가 아니면 `swap-apply` 가 처리군 혼합을 내지 않으므로 처리군 학습이 시작될 수 없고**(입력 없음), 대조군은 기존 학습을 다시 쓰므로 **두 갈래 모두 GPU 를 배정하지 않음**. n_s = 0 인 층은 비교에서 빼고 수를 `strata_empty` 로.
6. **되새김**: 기준 혼합의 되새김 기록은 바꾸지 않음(처리군도 같은 id·같은 바이트) — 기록 수가 같아 `replay_share` 몫이 그대로.

**`mix_swap_plan` 산출**(〔193042Z ②〕 타입 사전 `[types.mix_swap_plan]` 과 같은 **최상위 15 칸** — 목록의 정본은 이 한 곳): `plan.json = {rule: "gswap-2", rules{groups, tokens, fit, ndb, ndb_text}, base{content_id, records, all_records_ordered_sha256(기준 혼합 **전체** 기록 줄 바이트를 학습 입력 순서(샤드·줄 순)로 이은 해시)}, gen_swap[content_id], leak_list_content_id, tokenizer_content_id, share, token_tol, seed, strata{<원천>|<꼴 묶음 mcq4|ox|short>: {base_answer_line, candidates, leak_dropped, n_s, s_tokens, in_tokens, delta_share | null}}, strata_empty, pre_status ∈ {boundary_mismatch, leak_list_mismatch, swap_none, tokens_mismatch, ok}, hashes{s_ids_sha256, in_ids_sha256, shared_ids_sha256, shared_bytes_sha256}, boundary{registry_mismatch, blocklist_mismatch, lineage_missing}, totals{strata, strata_empty, base_answer_line, candidates, leak_dropped, n_s}}`` · `pairs.jsonl.zst`(줄 `{stratum, out_id, in_id, out_tokens, in_tokens}` — 짝마다) · `map.jsonl.zst`(기준 혼합 기록마다 `{id, stratum | null, place ∈ {shared, s, replay}}` — **`shared` = 교체 자리 밖의 비되새김 기록**, `replay` = 되새김 · 글 없음). 사후 검사: 짝 수 = Σ n_s · S·in id 겹침 0 · map 줄 수 = 기준 기록 수 · 해시 다시 셈.

**학습 전 집계 보고**(〔191015Z 「빠진 것」〕 파일럿 절차): `swap-plan` 산출 뒤, `swap-apply`·처리군 학습 전에 `plan.json` 의 층(원천 갈래 × 꼴 묶음 — 답 꼴)마다 **기준 답 줄 수 · qgen 후보 수(지문 적중 뺀 뒤) · 교체 가능 수(n_s)** 와 합계, `pre_status`·`boundary` 를 사람 보고에 적음(층 이름이 맞지 않아 모든 층이 빈 층이 되는 경우 — §57.4 ⑦ — 를 학습 전에 드러냄).

**`swap-apply`**: 시작 전 `plan.json` 의 `boundary` 셈이 모두 0 인지 다시 대조(`inputs.boundary_same` — 〔191015Z ②〕 swap-apply 가 학습 전에 멈춤) · **분할 없음 확인 `inputs.control_no_split`**(〔191448Z ①〕 — sft `edges.split_same` 은 분할의 `records_content_id` = 그 군의 학습 혼합을 요구해, 교체로 혼합 id 가 바뀌면 같은 분할로 처리군을 시작할 수 없고 다른 분할로는 비교가 성립하지 않음 → **첫 파일럿은 두 군 모두 `split` 없이**: 대조군 `control_trained` 의 `ids.json.run.parents` 에 `split` 역할이 있으면 `input_invalid` · 처리군도 `split` 없이 학습. 분할을 쓰는 비교 — 분할의 기준 혼합을 기준 혼합 id 로 두고 두 군이 같은 분할을 공유하는 규칙(sft.md §42.31 `edges.split_same` 완화) — 은 **후속 설계 과제 · sft 설계자 몫**) · 입력에 **`control_trained`**(대조군 = 기존 학습 run 을 판정 저장점과 함께 돌린 sft `trained-ids` — 칸 정본 sft.md §42.32)를 더함. **시작 전 검사 `inputs.control_link`**(〔094030Z ③ — 리뷰어 대안 그대로: 이 회차는 직접 일치만〕): `control_trained` 의 `ids.json.records_content_id` = `plan.base.content_id` **그리고** `ids.json.checkpoint` 가 있고 역할이 판정 저장점 역할(아래 — 기본 `final`) — 어긋나면 `input_invalid` · 산출 없음 → **처리군 GPU 배정 전에** 불일치가 드러나고 CLI 판정이 하나로 정해짐. 통과하면 기준 혼합 기록을 **같은 순서**로 옮기되 S 의 기록만 짝의 qgen 기록으로 바꿔 씀(그 자리에) · `pre_status` 가 `ok` 가 아니면 산출 없음(`swap_not_comparable`) · measure `mix.gen_swap{plan_content_id, base_content_id, control_trained_content_id, swapped, records}` · 지금 overlay 의 사후 검사(경계·풀이 몫 `rsn-share-1` — `rationale_min_share` 를 주면 판정)와 같은 갈래를 돌림 · 사후 검사 `mix.swap_applied`(처리군 기록 = 기준 기록에서 짝만 바뀜 · 순서·나머지 바이트 같음).

**규칙 `gswap-exp-2`(`swap-exposure`)** — 셈은 `plan` 의 `map`·`pairs` 와 sft `trained-ids` 의 `lists/trained.json`·`records.jsonl.zst`(`tokens`·`loss_tokens`·`trained_times`)를 **id 로 이어서**만(sft 가 층 규칙을 다시 구현하지 않음).
- **입력 잇기**(어긋나면 `input_invalid`): ⓐ `control_trained` 가 `swap-apply` 가 받은 것과 같은 산출(content_id — 그 산출의 `mix.gen_swap.control_trained_content_id`)이고 `ids.json.records_content_id` = `plan.base.content_id`(직접 일치만 — 〔094030Z ③〕 바이트·순서 해시로 다른 산출을 잇는 길은 두지 않음) ⓑ `treatment_trained.records_content_id` = `treatment` content_id 이고 `treatment` 의 `mix.gen_swap.plan_content_id` = `plan` ⓒ 두 `trained-ids` 모두 `checkpoint` 가 있고 **같은 저장점 역할**(`checkpoint.role` 같음 — 비교 저장점 규칙은 아래 「판정 저장점」) ⓓ `init_content_id` 같음 · **부모를 역할별로 대조**(〔191015Z ①〕 sft.md §42.32 `ids.json.run.parents{<역할>: content_id}` — 두 학습 run 의 역할 집합이 같고, **`records` 역할만** content_id 차이를 허용(대조 = 기준 혼합 · 처리 = `treatment`), 나머지 역할(`init` · `chat_source` · `split` · 그 밖 모두)은 **있고 없음과 content_id 가 같아야** — sft.md §42.31 공통 분할 취지: 검증 몫 차이가 학습 효과에 섞이지 않게) · 학습 파라미터 본문 같음(trace 의 resolved params 본문에서 입력 칸만 빼고 견줌). 하나라도 어긋나면 `input_invalid`.
- **공통 기록 대조**(〔093340Z ② · 094030Z ① — `compare-ids` 정본대로 **양방향**〕): 공통 집합 C = `place ∈ {shared, replay}`(두 갈래 같은 id·같은 바이트). T0 = 대조 `lists/trained.json`, T1 = 처리 `lists/trained.json`. **`control_only` = |C ∩ T0 − T1|** · **`treatment_only` = |C ∩ T1 − T0|** 를 **각각** 기록·판정(두 집합 크기의 차이는 쓰지 않음 — 크기가 같아도 구성이 다를 수 있음). 허용: sft 는 기록 순서를 id 해시로 섞어 바퀴 끝 나머지(걸음당 기록 수에 못 미친 끝 몫)를 버리므로(sft.md §42.31 「trained 는 바퀴 끝 나머지만큼 갈릴 수 있음」), 한 갈래가 버린 공통 기록은 다른 갈래에서만 학습된 것으로 나타남 — `control_only` 는 처리군이 버린 몫, `treatment_only` 는 대조군이 버린 몫이므로 **두 방향 각각 ≤ 바퀴 수 × (`records_per_step` − 1)**. 셈은 두 `lists/trained.json` 과 계획의 `map`·`pairs` 로 **직접**(`compare-ids` 의 칸은 전체 집합 건수라 사후에 C 로 좁힐 수 없음 — 〔094524Z 조건 2〕 대안 채택). 그다음 맞춰 보기: `compare-ids` 전체 `both` = |C ∩ T0 ∩ T1|(교체 자리 id 는 한쪽에만 있으므로) · 전체 `left_only` = `control_only` + 대조군에서 실제 학습된 S 기록 수 · 전체 `right_only` = `treatment_only` + 처리군에서 실제 학습된 들어간 기록 수 — 하나라도 다르면 셈 오류로 `not_comparable`. 새 명령·재학습 없음.
- **층별 실제 노출량**: 대조군 = S 의 기록(`out_id`), 처리군 = 들어간 기록(`in_id`)에서 `tokens_exposed = Σ tokens × trained_times` · `loss_tokens_exposed = Σ loss_tokens × trained_times` · **`loss_delta_share` = (처리 − 대조) ÷ 대조(손실 토큰 — 층별 · 효과 보고 필수 칸, 판정 아님)**(〔094030Z 「빠진 것」〕 — 응답 전용 손실이라 총 렌더 토큰을 맞춰도 실제 학습 신호량은 다름). 그래서 효과 결과는 「**들어간 문답의 응답 길이 분포까지 포함한 문답 교체 효과**」로 해석해 보고한다(응답 길이를 통제한 효과라고 부르지 않음).
  - **0 처분**(〔093340Z ③〕 — 혼합 단계에서 교체가 있었어도 표집·길이 제외 뒤 실제 노출이 0 일 수 있음): 층에서 **양쪽 모두 0 → 그 층 제외**(`strata_unexposed` 수) · **한쪽만 0 → `not_comparable`** · **모든 층이 양쪽 0 → `exposure_none`**(효과 판정 보류).
  - 판정: 남은 모든 층에서 |처리 − 대조| ÷ 대조 ≤ `token_tol`(`plan.token_tol` 과 같은 값 — 설정 잎 하나).
- **걸음·되새김**: `steps.counted` 같음 · 되새김은 C 안이라 위 양방향 판정에 이미 듦(따로 칸 `replay{control_only, treatment_only}` 보고).
- **`status`** ∈ {`comparable`, `not_comparable`, `exposure_none`} + 사유 목록 — 〔191015Z ③〕 **세 경우는 배타**: 사유가 하나라도 있으면 `not_comparable` · 사유 없이 모든 층이 두 군 모두 실제 노출 0 이면 `exposure_none`(**유효한 산출로 남고 효과 비교에서만 빠짐**) · 사유 없이 노출이 있으면 `comparable`. 타입 사전 `mix_swap_exposure` 의 「comparable ↔ 사유 빈 목록」은 「comparable ↔ 사유 빈 목록 그리고 노출 있음」으로 고침(구현자 몫). `comparable` 이 아니면 **효과 판정 보류**(사람 보고) — **같은 입력·같은 설정으로 다시 학습하지 않음**(같은 실패가 되풀이됨). 고치려면 입력·규칙 값이 바뀌어야 하고 그 변경은 장부 기록 뒤 새 run. **GPU 배정 시점은 하나**: 학습 전 불성립(`pre_status` ≠ ok · `inputs.control_link` 실패)은 처리군 학습 전에 드러나 GPU 0 · 학습 뒤 불성립(`not_comparable`·`exposure_none`)은 처리군 학습 한 번 뒤 판정 보류(재학습 없음).
- **판정 저장점**(걸어 보기에서 찾은 공백 — 아래 ⑤): 두 갈래의 효과 비교는 **같은 저장점 역할끼리**(기본 `final` — 2바퀴 끝). 각 갈래의 `sftsel-1` 저장점 고르기(개발 299 로 바퀴를 고름)는 갈래별 보고에만 쓰고, 짝 비교에는 쓰지 않음(고른 바퀴가 갈래마다 다르면 학습량이 달라 「문답 교체 효과」가 아님). `trained-ids` 는 그 역할의 저장점과 함께 돌림.
- **`mix_swap_exposure` 산출(문안)**: `exposure.json = {rule: "gswap-exp-2", plan, control{trained, records_content_id, checkpoint{content_id, role, step}}, treatment{trained, records_content_id, checkpoint{…}}, steps{control, treatment}, shared{both, control_only, treatment_only(공통 집합 C 에서 두 `lists/trained.json` 과 짝 표로 직접 센 값 — 예 ⑦: 9,874·6·4), allowed_each, compare_ids{both, left_only, right_only}(`compare-ids` 산출 `trained` 의 **전체** 건수 그대로 — 예 ⑦: 9,874·116·114, 맞춰 보기 재료)}, replay{control_only, treatment_only}, strata{<층>: {n_s, control{trained_records, tokens_exposed, loss_tokens_exposed}, treatment{…}, delta_share | null, loss_delta_share | null, excluded}}, strata_unexposed, token_tol, status, reasons[]}`.

**구현이 정한 것 수록**(〔D2-1122 ② — §57.2 · §57.6b 의 설계 범위 결정을 계약에 반영〕): 꼴 묶음 가름 `gswap-group-1`(답 줄의 답 글이 보기 글자면 `mcq4` · O·X 면 `ox` · 그 밖 `short` — 기준·qgen 기록에 같은 함수) · 토큰 셈 `rnd-tok-1`(학생 토크나이저로 모든 턴 글의 합 — 학습 뒤 판정은 sft `trained-ids` 값으로만) · 바꿔 끼움 `gswap-fit-1`(sha 순 앞 n_s 에서 출발해 허용 밖이면 |Δ| 를 가장 줄이는 자리와 한 번씩 바꿈) · 경계 대조 단위 = **들어갈 기록**(후보 전체가 아님) · 보존 목록: 〔193042Z ③ — 「v0·v0.1 가운데 하나와 같으면 통과」를 강화〕 기준 혼합이 쓴 **모든** 보존 목록 판(v0·v0.1 둘을 썼으면 둘 다)과 들어갈 기록의 계보 목록이 일치하거나, 계보가 그 **합집합을 적용했음**을 증명해야 통과(아니면 `registry_mismatch`) — v0 만 일치하면 v0.1 이 더한 보존 단위를 뺐다는 근거가 없음 · 다섯 평가 몫 **지문 대조**(`ndb-1`)와 원천 단위 **보존 경계**(registry·blocklist)는 별개의 검사(한쪽 통과가 다른 쪽을 대신하지 않음) · 구현 후속(§57.6b ⓐ 의 「하나와 같으면」을 고침) · 새 검사 이름 `inputs.plan_link`·`inputs.plan_pre_status`·`inputs.exposure_link` · `swap-apply` 토크나이저 입력 · 경계 칸 이름의 정본 = 계약 본문 `boundary{registry_mismatch, blocklist_mismatch, lineage_missing}`(다른 이름은 쓰지 않음).

**다른 자리**
- **요구**(타입 `qgen_sft_jsonl` requires): `qga.answer_line_last` · `qga.leak_passthrough` · `split.*` · `record.lineage`. `swap-plan` 시작 전 `inputs.qgen_mode`(sft 만).
- `near-allow`·`sft-overlay` 는 이 갈래 때문에 바뀌지 않음(4판의 `gen_swap` 역할·`gen_swap_role`·`near-allow` 넓힘은 지움 — 지문 차단은 `swap-plan` ② 가 들어갈 기록에, 기준 혼합은 이미 overlay 가 검사).
- **풀이 몫**(`rsn-share-1` — §52): 처리군 혼합(`swap-apply`)에 같은 함수 · 보고 칸 `by_origin` 에 **`gen_swap`** 줄(경로 `teacher_correct`·`rewritten_with_answer` 는 `meta.qgen.answer.route` 에서 — 섞지 않음).
- **새 run**: 단계 셋(`mix_swap_plan_it5` · `mix_swap_apply_it5` · `mix_swap_exposure_it5`) 각 run 하나(`think31b_qg`) + 처리군 학습·채점 run(`it_think31b_qg` — `it_think31b` 와 입력 혼합만 다름) + 두 `trained-ids` run(sft — 같은 저장점 역할). 대조군 학습 run 은 새로 두지 않음(기존 `it_think31b` — `swap-apply` 의 `inputs.control_link` 가 직접 일치를 학습 전에 확인).
- 설정 잎(실키는 구현 커밋 — `sft.selfrw` 아래, cf1 한 키로 접힘): `gen_swap_share`(사람 값 — Q2-255·Q2-273) · `gen_swap_token_tol`(0.02 — 시범값, 사전등록 뒤 고정) · `gen_swap_seed`(설계 범위).

### 55.2.1 걸어 보기 — 기존 대조군 `it_think31b` + 되새김 포함 한 예(〔093340Z 「다음 리뷰 때 볼 것」〕 · 숫자는 흐름 확인용 **가상 값** — 실측 아님)

① **기준 혼합**: `it_think31b` 가 학습한 overlay 산출 M0(content_id c0) — 기록 10,000 = 답 줄 6,000 + 자유 글 3,000 + 되새김 1,000(10%). 층 둘만 있다고 가정 — A(법령 × 4지) 답 줄 1,000 · B(판례 × O/X) 답 줄 200.
② **`swap-plan`**(gen_swap_share 0.10 · qgen SFT 후보 A 150 · B 12, 지문 적중 B 2 → B 후보 10): n_A = min(100, 150) = 100 · n_B = min(20, 10) = 10 → 짝 110 줄(`out_id`, `in_id`). 토큰: A S 30,000 · 들어간 30,450(+1.5%) · B S 3,000 · 들어간 3,050(+1.7%) — `token_tol` 0.02 안 → `pre_status = ok`. map: shared 8,890(= 6,000 − 110 + 3,000) · s 110 · replay 1,000.
   - (갈래) B 에서 들어갈 후보로 맞출 수 없어 +3.4% 였다면 `tokens_mismatch` → `swap-apply` 가 산출을 내지 않음 → 처리군 학습이 시작되지 않고 대조군도 다시 학습하지 않음(GPU 0).
③ **대조군 `trained-ids` T0 먼저**(〔094524Z 조건 1〕): `it_think31b` 를 그 run 의 `final` 저장점과 함께 돌림(CPU) → T0(records c0 · checkpoint `final`). 그다음 **`swap-apply`**(입력 `control_trained` = T0): 시작 전 `inputs.control_link` — T0.records_content_id = c0 = plan.base · 저장점 역할 `final` = 판정 저장점 → 통과 → M1(content_id c1) — 기록 10,000, 순서 그대로, 110 자리만 바뀜. `rsn-share-1` 판정 통과(가정). 기준 혼합·저장점 역할이 어긋나면 여기서 멈추므로 처리군 GPU 배정 전임.
④ **처리군 학습** `it_think31b_qg`: M1 · 같은 init · 같은 파라미터 → 저장점 `epoch_point`(1바퀴)·`final`(2바퀴).
⑤ **판정 저장점**: 이 예를 걸으며 공백을 찾음 — 대조군의 `sftsel-1` 이 1바퀴를, 처리군이 2바퀴를 고르면 `steps.counted` 가 312 대 624 로 달라 비교가 성립하지 않는다. → 위 「판정 저장점」 규칙(두 갈래 모두 `final`)을 계약에 더함. 이 예에서는 둘 다 `final`(걸음 624 — 걸음당 32 · 2바퀴 가정).
⑥ **처리군 `trained-ids` T1**(④ 학습 뒤): `it_think31b_qg` 를 `final` 과 함께 → T1(records c1 · `final`). T0(③)·T1 둘 다 `checkpoint` 있음 · 역할 같음.
⑦ **`swap-exposure`**: 잇기 ⓐ T0.records_content_id = c0 = plan.base(이미 ③ 의 `swap-apply` 시작 전 검사 `inputs.control_link` 가 학습 전에 확인 — 대조군 재학습 없음) ⓑ T1.records = c1 · M1 의 plan = 이 plan ⓒ 역할 `final` 같음 ⓓ init·파라미터 본문(입력 칸 빼고) 같음.
   - 공통 집합 C(shared 8,890 + replay 1,000 = 9,890) ∩ trained: T0 9,880 · T1 9,878 · 양쪽 모두 9,874 → **`control_only` = 9,880 − 9,874 = 6 · `treatment_only` = 9,878 − 9,874 = 4**(한쪽에서만 학습된 공통 기록 10) — 각 방향 허용 2 × (32 − 1) = 62 이하 → 통과. 맞춰 보기: 실제 학습된 S 110 · 들어간 기록 110(가정) → `compare-ids` 전체 both 9,874 · left_only 6 + 110 = 116 · right_only 4 + 110 = 114 와 같아야 함 — 맞음.
   - 층 A: 대조 S 100 기록 × 2회 = 토큰 60,000 · 처리 60,900(+1.5% — 판정 통과) · 손실 토큰 대조 14,000 · 처리 15,200(**`loss_delta_share` +8.6%** — 보고 필수 칸: 들어간 문답의 응답이 더 길어 학습 신호량이 8.6% 많음 → 효과는 「응답 길이 분포까지 포함한 교체 효과」로 해석) / 층 B: 6,000 · 6,100(+1.67%) · 손실 토큰은 같은 방식으로 보고.
   - 걸음 624 = 624 · 되새김(C 안) 대조만 2 · 처리만 1(각 ≤ 62).
   - → `status = comparable`.
   - (갈래) 처리군 B 의 들어간 10 기록이 모두 학생 `seq_len` 을 넘어 학습에서 빠졌다면 B 처리 노출 0 · 대조 6,000 → 한쪽만 0 → `not_comparable` → 효과 판정 보류(같은 입력으로 다시 학습하지 않음 — 길이 거름을 `swap-plan` 에 넣는 규칙 변경을 장부에 적고 새 run 으로).
   - **다른 경우 1 — 공통 수는 같고 구성이 다름**(〔094030Z 「다음 리뷰 때 볼 것」〕): T0·T1 모두 C 안 9,820 이지만 양쪽 모두 9,750(합집합 9,890 = C 전부) → `control_only` 70 · `treatment_only` 70. 크기 차이 0 이어도 각 방향 70 > 62 → `not_comparable`(사유 「공통 기록 구성 다름 — 바퀴 끝 버림으로 설명 안 됨」) → **효과 판정 보류**. GPU: 처리군 학습 한 번은 이미 끝남(학습 뒤에만 알 수 있는 경우) · 같은 입력으로 다시 학습하지 않음 — 원인(예: 두 run 의 길이 거름이 다름)을 장부에 적고 입력·설정을 고친 새 run 만.
   - **다른 경우 2 — 지문 목록 판이 다름**: 기준 혼합 M0 의 `mix.near_block.list_content_id` = L1, 계획의 `leak_list` = L2(목록이 새 판으로 승인됨) → ② 에서 `pre_status = leak_list_mismatch` → ③ `swap-apply` 가 산출을 내지 않음 → **처리군 학습 시작 불가 · 대조군도 재학습 없음 → GPU 0**. 판정 「계획 보류」 하나. 비교하려면 L2 로 검사한 새 기준 혼합과 그 대조군 학습이 필요 — 새 run 둘(사람·조율자 결정).
   - **다른 경우 3 — 기존 학습 입력 식별자가 다름**: 대조군 trained-ids T0 의 `records_content_id` = c0′(it_think31b 가 실제로 학습한 혼합이 계획의 기준 c0 와 다른 산출 — 바이트·순서가 같아도) → ③ `swap-apply` 시작 전 검사 `inputs.control_link` 실패(`input_invalid`) → **처리군 혼합 없음 → GPU 0**. 판정 「잇기 실패」 하나(이 회차는 직접 일치만 — 다른 산출을 해시로 잇지 않음). 고치려면 계획의 `base` 를 c0′ 로 다시 지음(`swap-plan` 새 run).
⑧ **최종 판정**(respgen §35.17 ⑤): 같은 저장점 역할(`final`)의 두 점수로 개발 299 같은 문항 짝 비교 · 감시 넷 평균 — ㉯ 의 식(Q2-273 물음 3) · 새 갈래 자신의 61.9 초과 · ㉰ 과제 목표는 따로 보고. 이음이 모두 산출 식별자로 남아 있어(c0 → plan → c1 → T0·T1 → exposure) 명령줄로 같은 판정이 재현된다.

### 55.3 강화학습 혼합(`rl`)

- 받는 과제는 trainset `exam_rl` 산출(`exam_rl_tasks` — is_a `rl_tasks`, rl.md §3 (가))이라 **mix 선언 변경 없음**. 지문 차단은 지금 `near_block`(§54.2) 그대로 — qgen 계보 과제가 있으면(`meta.qgen` 칸) `near_block` 필수(55.1 ③ 과 같은 검사 `inputs.qgen_leak_same` — 과제 산출 머리의 전달 기록 대조).

### 55.4 판 · 구현 · 폐포

- 판 16(5판 기준): 새 명령 셋 `swap-plan`(규칙 `gswap-2` · 새 타입 `mix_swap_plan`) · `swap-apply`(처리군 혼합 · 오류 `swap_not_comparable`) · `swap-exposure`(규칙 `gswap-exp-2` · 새 타입 `mix_swap_exposure` — 소비 sft `sft_trained_ids`) · 파라미터 `gen_swap_share`·`gen_swap_token_tol`·`gen_swap_seed` · 시작 전 검사 `inputs.qgen_mode`·`qgen_leak_same` · measure `mix.gen_swap` · 칸 `by_origin.gen_swap`. `sft-overlay`·`near-allow` 는 이 갈래로 바뀌지 않음. `[compat]`: 기존 명령 출력은 판 15 그대로(골든).
- 구현 회차 MX-qg(tool-builder mix — 명세 한 단락): `refiltered` 타입별 판정자 · `inputs.qgen_mode`·`qgen_leak_same` · `QG_FORMS_V1` flags 사본(respgen 원본 sha) · 명령 셋(55.2) · tool.toml. **시험**: qgen sft 산출을 `qa` 에 주면 거부 · `near_block` 거짓 + qgen 입력 → param_invalid · 목록 content_id 다름 → input_invalid · `swap-plan`: 짝 수 = Σ n_s · 기준 혼합 `mix.near_block.list_content_id` 없음·다름 → `leak_list_mismatch` · 층 토큰 차 > tol → `tokens_mismatch` · Σ n_s = 0 → `swap_none` · 빈 층 제외 · 지문 적중 후보 빠짐 / `swap-apply`: `pre_status` ≠ ok → 산출 없음(`swap_not_comparable`) · 처리군 = 기준에서 짝만 바뀜(순서·나머지 바이트 같음 — 음성 대조: 순서 바꾼 사본은 `all_records_ordered_sha256` 갈림) / `swap-exposure`: 걸어 보기 55.2.1 을 고정물로(가짜 trained-ids 둘 — `comparable`) · 걸어 보기의 다른 경우 셋을 고정물로(구성만 다른 공통 → not_comparable · 기준 혼합 목록 판 다름 → `leak_list_mismatch`·산출 없음 · 대조 trained-ids 의 혼합 id 다름 → `swap-apply` 시작 전 `input_invalid`) · 저장점 역할 다름 → input_invalid · 양방향 각각 판정(크기 같고 구성 다른 음성 대조) · 한쪽만 노출 0 → not_comparable · 양쪽 0 층 제외 · 모든 층 0 → exposure_none · 판 15 골든 같음. 어림 2~2.5 실작업일. 선행: respgen R-qg(타입 넷 — types.toml) · sft `trained-ids`(§42.32 — `checkpoint` 입력).
- 폐포: ① 새 게이트 없음 ② `qa` 요구 ⊆ `qgen_verified_jsonl` checks(respgen.md §35.24 ②) · `gen_swap` 요구 ⊆ `qgen_sft_jsonl` checks · `swap-exposure` 의 `trained` 요구(`ids.json` 칸 · `checkpoint`) ⊆ sft `sft_trained_ids` checks(sft.md §42.32) ③ respgen `qverify` → mix `blend-relevance` → cpt · respgen `qanswer` → mix `swap-plan` → `swap-apply` → sft(처리군) → sft `trained-ids` ×2(대조군 = 기존 학습) → mix `swap-exposure` · eval — 끊긴 간선 없음.

## 56. 구현 절 — 판 15 회차 MX-ndb(§54 — `ndb-1` · `ndb-text-1` · `near-allow` · `allow_ids` · measure `mix.near_block`)(2026-12-04, tool-builder) — 계약 문안은 §54 그대로, 이 절은 구현이 정한 것과 남은 물음

### 56.1 계약 절 → 구현 자리

| 계약 | 구현 |
|---|---|
| §54.1 판정 함수 = pbench `gen.near_human` 그대로 · 공용 사본 + 출처 sha 대조 | `nearcopy/`(모듈 여섯 — norm·mhash·qaunits·near·final·gen, **생성된 파일**: `nearcopy.sync_copies()`·`copies_diff()` = `toolspec --sync-copies`·`--check`) · 판정 `ndb.Judge.verdict` = 사본 `gen.near_human`(human_keys 빈 집합) · 몫·꼴 셈 `Judge.explain`(같은 조건을 끝까지 — 판정과 어긋나면 내부 오류) |
| §54.1 짧은 글 문턱 = 목록 머리 `near_dup`(설정 잎 따로 읽지 않음) | `ndb.load_list` → `LeakList.near_dup`(`NearDup` — `near_human` 이 읽는 꼴) |
| §54.1 `ndb-text-1` ① 구조 칸 ② 지시 떼기·보기 표지 ③ 줄기만 | `ndb.record_texts`(mode `turns` = 지시학습·rl · `qa` = blend 문답) · `split_turn` · 계약 상수 `NDB_INSTRUCTIONS_V1`(+ sha 기록 `NDB_INSTRUCTIONS_SHA256_V1`) · `NDB_OPTION_MARKS_V1` · 「질문:」 머리 `QUESTION_HEAD` |
| §54.2 받는 명령·입력 `leak_list`·파라미터 `near_block` | `params` Sft·Blend·Rl 에 두 칸 · `ndbflow.param_findings`·`load`·`pop_off`(끈 run 은 두 칸이 본문에서 빠짐)·`contract_of`(켠 run 만 15) · tool.toml `[[consumes]] eval_leak_fingerprints` |
| §54.2 시작 전 검사 `inputs.leak_list_parts`·`inputs.leak_list_no_text` | `ndb.load_list`(몫 다섯·items = expected = 줄 셈·몫 안 eval_ref 유일·rule = leakprint-1b·near_dup 다섯 칸·**rules 판** · 줄 키 다섯·값 꼴) |
| §54.2 대조 단위(sft·sft-instruct-start·rl·near-allow = 모든 사용자 턴 · blend-relevance = 질문 → 지시) | sft `drop_reason`(차단목록 뒤·sq-1 앞) · rl `drop_reason`(과제·쌍을 산출 역할별 셈) · blend `read_qa`(차단목록 뒤 · 조각 잇기 앞) |
| §54.2 처분 = 사유 `blocklist` · 대조 불가 뺌 | 기록 `why = blocklist`·차단 출처 `near`(`sftmix.NEAR_FROM` — `mix.blocklist_dropped_by_source` 의 blocklist·add 밖) · 장부 닫힘에 measure `dropped` 를 더함(sft·rl `ledger_closure`, blend `bm_closure`) |
| §54.3 새 명령 `near-allow` · 타입 `near_allow_ids` | `nearallow.py`(`compute` — 실행·사후 검사가 같은 함수) · types.toml `[types.near_allow_ids]`(checks 넷) · tool.toml `[[produces]]` |
| §54.3 overlay ⓐ base 허용 밖 뺌 ⓑ 되새김 허용 밖 `excluded.blocklist` ⓒ 입력 대조 ⓓ measure | `ovmix.plan_overlay`(`dropped_by_allow`·`replay_dropped_by_allow`) · `_allow_findings`(시작 전 `inputs.allow_ids_match`) · `overlay_measures`(mix.near_block) · 사후 `mix.near_block_residual`(산출 id ⊆ 허용) |
| §54.4 measure `mix.near_block` · 사후 검사 `mix.near_block_residual` | `ndb.Tally.measure` · `ndbflow.residual_problems`(산출을 다시 읽어 같은 함수 — 적중 0·대조 불가 0 · measure 닫힘 · 끈 run 은 measure 가 없어야 함) |
| §54.5 `[compat]` · 끈 run 바이트 같음 | 본문에서 끈 두 칸·`allow_ids: null` 을 뺌 — 끈 run 의 본문·manifest 판은 sft·sft-instruct-start·rl 11 · blend-relevance 14 · sft-overlay 13(또는 하한 준 run 15) 그대로. 골든 `tests/test_mix_ndb_e2e.py`(기준 커밋 `4dc1931` 코드와 같은 바이트) |

### 56.2 설계 범위 안의 결정(구현이 정함 — contract-designer 확인 대기)

1. **짧은 글 판정 = 공용 함수의 실제 분기 그대로(별도 20자 문턱 없음 — plan-reviewer 141636Z ②)**. `near_human` 의 분기(사본 `nearcopy/gen.py`): ⓐ 언제나 — 줄기·보기 원글(틀을 떼지 않음)의 `compare_key`(보기 붙인 꼴·질문만 꼴 둘)가 목록 완전 일치 열쇠에 있으면 적중 ⓑ 학습 쪽 글이 `near.skip_reason` 에 걸리면(어절 0 · 어절 < `short_min_words` · 어절이 모두 `answer_token_vocab`(숫자 뺀 뒤)) **ⓐ 만**(틀 조각 뗀 변형의 완전 일치도·밴드도 보지 않음) ⓒ 걸리지 않으면 변형마다(원글·색인 틀 조각을 뗀 줄기 × 보기 붙임·없음) 완전 일치 열쇠, 그리고 밴드 일치 ≥ 3 이고 길이 비 ≥ 0.5. **`exact_max_chars` 는 판정에 쓰이지 않음** — 정규화 길이가 20 이하라도 어절이 하한 이상이면 밴드를 봄. 목록 쪽 줄이 짧은 글(생산자가 `bands = []` 로 적음)이면 그 줄은 밴드 색인에 없어 완전 일치로만 맞음. 시험 `test_short_text_branch_equals_pbench`(짧은 글 변형 21 — 사본 판정 = pbench 출처 판정, 세 갈래 exact·band·없음이 모두 나옴).
2. **목록 `rules` 판 대조**: `rules.norm`·`shingle`·`bands`·`rows`(+ `tmpl.rule`)가 사본의 판(norm-1 · 글자 5 · 16 × 4 · tmpl-1)과 다르면 `inputs.leak_list_parts` 로 거부 — 밴드 열쇠가 어긋나 적중이 조용히 0 이 되는 것을 막음(v1 blocklist.py 머리말 교훈).
3. **`near_block` ↔ `leak_list` 짝 검사 `params.near_block_inputs`**: 목록을 주고 끈 run 은 param_invalid(목록만 받고 거르지 않는 실행), 켜고 목록이 없으면 `inputs.leak_list_parts` input_invalid. **blend 명령**에 두 칸을 주면 `params.schema` param_invalid(§54.1 표 — 지금 blend-relevance 전용).
4. **measure 칸**(§54.4 목록 + 더한 것): `text_rule` · `unscannable_by_source`(대조 불가 1% 보고 재료 — blend-relevance 는 1% 를 넘으면 표준 오류에 알림 줄) · `by_source` = 뺀 기록(적중 + 대조 불가)의 원천별 수 · `hits.by_part` = 그 몫 목록 줄과 맞은 **기록** 수(한 기록이 여러 몫에 셀 수 있음) · `exact` = 완전 일치 열쇠가 하나라도 맞은 기록, `band` = 밴드로만 맞은 기록 · `p50` = 아래 중앙값, 값이 없으면 null. rl 은 산출 둘(과제·쌍) 각각에 그 쪽 기록만의 measure.
5. **`checked_records` 모집단** = 앞 거름(원천 제외·보존 목록·차단목록)을 지나 근접 대조에 닿은 기록(표본 실행이면 고른 기록).
6. **overlay N′**: 허용 밖으로 뺀 base 기록도 N′ 에서 뺌(N′ = 산출에 남는 base 쪽 기록 — `ovmix.n_prime`). 두 갈래가 같은 허용 집합이면 같은 N′·R.
7. **해시 — 근거는 (출처, id) 쌍의 학습 입력 순서(plan-reviewer 141636Z ①)**: allow.json `allowed_pairs_ordered_sha256`(근거) = 허용 (from, id) 를 학습 입력 순서(base 파일 순 → replay 입력 순·파일 순)대로 「`<from>:<id>`」 로 적어 「\n」 으로 이은 UTF-8 의 sha256 · `allowed_ids_sha256`(보조) = 같은 줄을 정렬해 이은 것. overlay measure `final_pairs_ordered_sha256`(근거) = 산출 기록의 (출처 base | replay, id) 를 산출 순서 그대로 같은 식 · `final_ids_sha256`(보조) = id 정렬 목록(출처를 보지 않음 — 근거로 쓰지 않음). 함수 `ndb.pairs_ordered_sha256`·`pairs_set_sha256`. **허용 판정·유일성·소비자 대조는 모두 (from, id) 단위**(141912Z): 같은 id 가 base·replay 에 함께 있으면 출처마다 따로 판정하고, overlay 는 base 쪽 줄을 `from = base` 로만·되새김을 `replay` 로만 대조(다른 출처로만 허용된 같은 id 는 통과하지 않음 — 시험 `test_overlay_allow_is_per_source`·`test_near_allow_judges_per_source`). 같은 id 가 되새김 입력 둘 이상에 있으면 모두 통과해야 허용.
8. **near-allow 의 재개**: 산출이 기록 id 뿐이라 부분 산출을 두지 않고 끝에 한 번에 씀(죽으면 처음부터 — CPU 대조만 다시). 권리 = 입력 권리 가운데 가장 좁은 것(산출에 글 없음 · parents 는 권리를 나르지 않음).
9. **respgen 이 꽂을 인터페이스**: `ndb.NdbRule(lst).hit(question, options)` → (exact | band, 첫 몫) | None(respgen `qvleak.NdbRule` 과 같은 꼴 — `lst` 는 rows·rules·near_dup(dict 가능)) · `ndb.ndb_rule(lst, text)` → (뺄 것인가, 사유 exact:<몫…> | band:<몫…> | no_text | miss). `ndb.py` 는 mix 의 다른 모듈에 기대지 않음(`nearcopy`·`shards.iter_shards` 만) — 사본을 떠 가기 쉽게.

### 56.3 증거(㉠ 2026-12-04, CPU · 합성 재료만 — 봉인·개발 기출 글은 읽지 않음)

- 새 시험 `tests/test_mix_ndb.py` 21 통과(141636Z·141912Z 조건 셋 포함 — 순서만 바꾼 쌍 → 다른 근거 해시·정렬 해시는 같음 · 같은 id 다른 출처 → 다른 값(id 정렬 해시는 같아 근거로 쓰지 않음 — 음성 대조) · near-allow 가 출처별로 판정 · 짧은 글 분기 = pbench): 사본 여섯 sha256 = pbench 출처(이름별 조각) · `copies_diff` 빈 목록 · 음성 대조(사본 한 줄 → near.py 잡힘) · **같은 입력 300 변형에서 pbench `gen.near_human` 과 판정 같음(적중 255 — 한쪽에 붙지 않음)** · 지시 표 여섯 = eval genscore·trainset doctasks·calctasks·qatasks 상수 · 표 sha 기록(음성 대조 포함) · 완전 일치·보기 순서·지시문 넷(render-7·「①」·「(가)」·trainset 꼬리)이 같은 판정 — 지시를 떼지 않으면 완전 일치가 아님(음성 대조) · 밴드 2 = 아님 / 3 = 적중 · 길이 비 0.5 정확히 = 적중, 미만 = 아님 · 짧은 글(어절 2)은 밴드 16 이 다 같아도 아님·완전 일치는 적중(어절 셋이면 밴드 적중 — 음성 대조) · 틀 조각 해시로 머리를 뗀 변형 완전 일치(틀 없는 색인이면 아님) · 꺼내기(구조 칸·다턴·선호 쌍·지시만 = 대조 불가·blend 문답 꼴) · measure 셈(합성 다섯 기록 — 손 셈과 같음, 닫힘 음성 대조) · 목록 거부 아홉 꼴(옛 판·몫 빠짐·줄 모자람·중복·글 칸·near_dup 없음·null·rules 판) · respgen 인터페이스.
- 새 시험 `tests/test_mix_ndb_e2e.py` 18 통과(명령 하위 프로세스 — allow.json 근거 해시 = 테스트가 입력 순서로 따로 센 값 · 두 overlay `final_pairs_ordered_sha256` 같음 · base id 하나를 replay 출처로만 적은 허용 집합 → 그 base 기록 빠짐): sft 심은 셋(구조 칸 완전 일치·구조 칸 밴드만·다턴 둘째 턴) + 대조 불가 하나 → 4 뺌 · measure 가 따로 센 값과 같음(`checked_records` = 장부 in − 앞 거름) · 산출을 pbench 출처 판정으로 다시 봐도 적중 0 · 판 15 표지·parents 에 목록 없음 · **음성 대조(끄면 장부 차단 4 적고 심은 셋이 산출에 든 것 확인)** · 사후 검사 음성 대조(measure 바꾸면 `mix.near_block_residual`) · 짝 검사 넷 · **일부러 죽였다 재개 = 같은 바이트** · 끈 run 골든. rl 끄면 심은 과제·쌍이 산출에(독립 판정) · 켜면 빠지고 산출 둘 각각 measure · 골든. blend-relevance 심은 둘(생성·규칙)과 그 근접(틀이 같은 fixture 문답)이 모두 빠짐 · 장부 차단 = 끈 run + 적중 · blend 명령 거부 · 골든. near-allow 허용 집합 = pbench 판정으로 센 기대와 같음 · 글 없음 · 같은 입력 다른 이름 = 같은 content_id·바이트 · 사후 검사 음성 대조(심은 id 되넣기 → `allow.counts_recount`·`mix.near_block_residual`) · **응답만 다른 두 overlay 가 같은 `final_ids_sha256`**(산출 바이트는 다름) · 입력 다른 허용 집합 거부 · 목록 없는 near-allow 거부 · overlay 골든.
- 기존 mix 시험: 56.5 참조.

### 56.4 계약과 다른 곳 · 미결(보고 — contract-designer · 고르지 않음)

1. **짧은 글 문턱의 문안**(56.2 ①): §54.1 ② 괄호 「`exact_max_chars` 20 이하」는 공용 함수 분기에 없는 조건 — 조율자 전달(plan-reviewer 141636Z ②)대로 구현은 실제 분기 그대로, 계약 문안은 설계자가 맞춤.
2. **measure 이름 차이**: 지시서의 `long_turn_no_struct{count, len_norm_median, len_norm_max}` 는 계약 §54.4 의 `turn_scanned_no_struct{records, norm_len{p50, max}}` 와 다름 — 구현은 계약 문안대로.
3. **blend 규칙 문답의 보기**: §54.2 는 blend-relevance 대조 단위를 `meta.qa.question → meta.qa.instruction` 만 적음. 규칙 문답(trainset cpt_qa_jsonl)은 보기가 기록 `qa.options`(meta 밖)에 있어 구현은 그것을 보기로 씀(① 「구조 칸 — 보기 칸」 해석). 선택지: (가) 그대로 (나) 질문만.
4. **새 시작 전 검사 이름 둘**: `params.near_block_inputs`(짝)·`inputs.allow_ids_match`(§54.3 ⓒ — 계약은 이름 없이 「input_invalid」). 계약 문안에 이름을 적을지.
5. **`trainset 응답 꼴 지시`의 범위**: 구현은 trainset 답 꼴 꼬리 넷(doctasks·calctasks RL_TAIL · qatasks SET_RL_TAIL·ISSUE_RL_TAIL) + 같은 꼴 꼬리 일반식. trainset 틀 지시(「다음 글을 읽고 …」 등)는 떼지 않음(그 기록은 구조 칸이 있어 ① 로 감). 더 뗄 글이 있으면 계약 상수에 더함.
6. **레시피 배선**(이 회차 밖 — 배선 회차): 아래 56.6.

### 56.5 기존 시험

- 기준선(㉠ HEAD `4dc1931` 사본 — `.git` 없음): 523 통과·6 실패·16 건너뜀(3 = git archive 불가 환경 · 1 = rsn 옛 판 골든(같은 까닭) · 2 = 아래 둘). 이 회차 뒤(㉠ 작업 사본 스냅숏 — `.git` 있음, 141636Z 조건 전): 574 통과·2 실패(아래 둘)·7 건너뜀 · 조건 반영 뒤 새 시험 두 파일 39 통과. **이 회차 전부터 실패**: `test_mix_ex.py::test_type_copies_match_types_toml`·`test_mix_v8.py::test_is_a_copy_matches_types_toml` — types.toml 에 respgen R-qg2(D2-1077)가 더한 `qgen_sft_jsonl`·`qgen_verified_jsonl` 의 is_a 가 mix 사본(`typechecks.IS_A`)에 없음(mix MX-qg 회차 몫 — 이 회차는 건드리지 않음).
- 갱신: `test_census.py::test_measure_names_declared_in_tool_toml` 의 이름 합집합에 `checks.NDB_MEASURES` 한 줄(새 measure 이름).

### 56.6 레시피 배선에 필요한 입력(배선 회차 — 이 회차는 레시피를 고치지 않음)

- 지문 목록: `leak_list: "art://eval/eval-leak-fingerprints-v1@v<N>"`(모든 참조가 같은 문자열 하나 — §54.4) + `near_block: true`. 대상 run: mix `sft`·`sft-instruct-start`(새 혼합부터) · `blend-relevance`(새 시범 run 부터 — 끝난 판 14 산출은 끈 채 그대로) · `rl`.
- 새 단계 `mix_near_allow`(command `near-allow` · base = `sft-mix-qwen3-4b-pick5` · replay = selfgen 다섯 · leak_list) → 산출 역할 `allow_ids` → overlay `think31b_rp10` 에 `allow_ids` 배선 + `sft.selfrw.near_allow_ready` true(레시피 17627 줄 주석 초안 그대로). 대조군 `full31b_rp10` 재사용 조건(141912Z — §54.3 문장을 이렇게 읽음): 그 산출의 (출처, id) 가 모두 허용 집합 안이고 **같은 식으로 센 `final_pairs_ordered_sha256` 이 생각 켬 갈래 overlay 의 measure 값과 같을 때만** 그대로 대조군 — 정렬 id 해시(`final_ids_sha256`)는 보조 칸이라 그것만 같아서는 재사용하지 않음. 아니면 `full31b_rp10_nb`.
- 끈 run(기존 단계)은 두 칸을 주지 않으면 본문·열쇠가 그대로(골든) — 끝난 산출이 낡지 않음.

- 〔2026-12-04 contract-designer — plan-reviewer 155240Z ① · §54.3 과 같은 문장〕 견줌 조건: 기존 대조군 산출(full31b_rp10)의 모든 (출처, id) 쌍이 허용 집합 안이고 final_pairs_ordered_sha256 이 생각 켬 혼합(think31b_rp10)과 같을 때만 기존 점수(it_full31b_*)를 재사용하고, 어느 하나라도 어긋나면 full31b_rp10_nb(근접 차단 켠 대조군 — 같은 swap + allow_ids)를 새로 지어 학습·채점한다. 스위치: sft.selfrw.near_allow_ready 는 세 산출(eval_leakprint v1 · mix_near_allow pick5 · respgen pick5_think31b) 승인이 모두 확인된 뒤에만 켠다(둘만 승인된 때 켜지 않음). 판 번호: 지문 목록(eval-leak-fingerprints-v1)·허용 집합(sft-pick5-near-allow-v1)의 첫 승인 판이 v1 이 아니면 그것을 받는 참조(@v1 — mix_near_allow 의 leak_list · think31b_rp10 의 allow_ids · 새 mix run 초안)의 판 번호를 승인 판으로 함께 고친다.

### 56.7 v1 에서 가져온 것 · 버린 것(D2-0054 — 재구축 계획 P3 「v1 참고」 `dsm_core/blocklist.py`·`contam_score.py` ㉡ 머리말·함수 목록을 읽음)

- 가져옴: ① 「같은 규칙을 쓰는 쪽과 읽는 쪽이 나눠 가지면 정규화 한 글자 차이로 차단이 조용히 0」 → 판정 함수를 한 출처(pbench)에서 기계로 옮기고(`nearcopy` 생성기) 소스 sha 를 시험·`toolspec --check` 가 대조 · 목록의 규칙 판(`rules`)이 사본 판과 다르면 시작 전 거부. ② 짧은 글은 따로(v1 D-0182 짧은 텍스트 항목) → `skip_reason` 에 걸린 글은 완전 일치만. ③ 읽는 쪽(v1 s06 decontam)이 산출을 다시 읽어 잔여 0 을 확인 → `mix.near_block_residual`.
- 버림: v1 의 연속 n 어절 슁글 층(받는 쪽 판정이 pbench 글자 5-그램 MinHash 밴드로 정해짐 — 13 어절 겹침은 §35 `ov-1` 이 따로 맡음) · v1 의 출처 id 층(`<prefix>:<id>` — 이 목록은 문항 id 를 싣지 않음) · 조문 인용 예외(D-0518 — 근접 판정은 문항 단위라 해당 없음) · `contam_score`(가중 보고 점수 — 판정만 함).

## 57. 구현 절 — 판 16 회차 MX-qg(§55 — qgen 산출 받기 · 교체 갈래 `swap-plan`·`swap-apply`·`swap-exposure` · §54.1 O/X 지시 글 D2-1105)(2026-12-04, tool-builder) — 계약 문안은 §54·§55 그대로, 이 절은 구현이 정한 것과 남은 물음

### 57.1 계약 절 → 구현 자리

| 계약 | 구현 |
|---|---|
| §55.1 `qa` 가 `qgen_verified_jsonl` 을 받음(하위 타입) | `blendmix._load` — `qa` 역할만 `type_is_a` 로 하위 타입 허용(다른 역할은 정확히 같은 타입 그대로) · `typechecks.IS_A` 에 `qgen_verified_jsonl → synthetic_jsonl`·`qgen_sft_jsonl → training_jsonl` |
| §55.1 ① `inputs.refiltered` 타입별 판정자 | `blendmix.read_qa` — qgen 입력 = measure `respgen.qverify.counts` 있음 + 기록마다 `meta.qgen.verify.outcome ∈ {pass, pass_split}` · `rule_ref = qv-1`(어기면 `input_not_refiltered`) |
| §55.1 ② `inputs.qgen_mode` · 「답 렌더」 | `blendmix.qgen_findings` — `qverify.json` 머리 `command = qverify`·`mode = cpt`·`verifier.reference` 참 거부·`teacher_vote` 거부·`profile.answer_form = qa_answer_render` |
| §55.1 ③ · §54.6 ⑤ 두 갈래 | 같은 함수 — ⓐ `leak_list` 없음·`near_block` 거짓 = `param_invalid`(`params.near_block_inputs`) · ⓑ 머리 `leak.list_content_id` ≠ 이 run 의 목록 = `input_invalid`(`inputs.qgen_leak_same`). qgen 입력이 있는 `blend` 는 판 15 의 「blend 거부」를 건너뜀 |
| §55.1 꼴 표지 | `blendmix.QG_FORMS_V1`(꼴 → 보기 수 · 판정 과제 꼴 · 2-hop) + `QG_FORMS_SOURCE_SHA256_V1`(respgen 원본 표의 정규 JSON sha256) · `model_generated` 는 생성 문답 갈래 그대로 |
| §54.1 소비자 의무(qgen 보기 복원) · §54.2 대조 단위 | `ndb.qgen_options` — `meta.qgen` 이 있는 기록만 `meta.gen.options[].text` 를 보기로(질문 = `meta.qa.question`) · `record_texts` 의 qa·turns 두 갈래 모두 |
| §54.1 O/X 지시 글 (가)(D2-1105) | `ndb.NDB_INSTRUCTIONS_V1["respgen:qvprompt.QV_OX_STEM_V1"]` + `NDB_INSTRUCTIONS_SHA256_V1` 갱신 · `split_turn` 이 「질문: 」 머리를 뗀 뒤에도 지시 줄이면 뗌(respgen O/X 턴은 「질문: <지시>」 한 줄) |
| §55.2 `swap-plan`(gswap-2 · `mix_swap_plan`) | `swapmix.compute_plan`(실행·사후 검사 같은 함수) · `plan.json`·`pairs.jsonl.zst`·`map.jsonl.zst` · 시작 전 `inputs.qgen_mode`·`inputs.qgen_leak_same`(머리·기록의 `leak_list_passthrough`)·`inputs.ids_disjoint` · measure `mix.near_block`(후보 사용자 턴 — 적중·대조 불가는 후보에서 뺌) |
| §55.2 `swap-apply` | (입력 역할 `swap_plan` — §57.8 ①) `swapmix._apply_precheck`·`treated_lines` · 시작 전 `inputs.plan_link`·`inputs.control_link`·`inputs.plan_pre_status`(오류 `swap_not_comparable` · class human · exit 2) · measure `mix.gen_swap`·`mix.overlay.rationale`(by_origin `gen_swap` 줄 + 경로별 `by_route`) · 사후 `mix.swap_applied`·`mix.rationale_share` |
| §55.2 `swap-exposure`(gswap-exp-2 · `mix_swap_exposure`) | `swapmix.link_findings`(ⓐ~ⓓ — `inputs.exposure_link`)·`compute_exposure` · `exposure.json` 칸은 §55.2 문안 그대로 |
| 새 타입 둘 | types.toml `mix_swap_plan`(checks `layout.swap_plan`·`plan.fields`·`plan.pairs_recount`·`plan.map_recount`·`plan.hashes_recount`·`plan.recount`) · `mix_swap_exposure`(`layout.swap_exposure`·`exposure.fields`·`exposure.recount`) |
| 판 | `pmodel_mix.CONTRACT_VERSION = 16`(새 명령 셋·qgen 입력 blend 계열) · `RULES_V15_CONTRACT_VERSION = 15`(sft-overlay 의 판 15 파라미터 run — 판 16 이 바꾸지 않음) · `[compat].commands` 에 `near-allow` |

### 57.2 설계 범위 안의 결정(구현이 정함 — contract-designer 확인 대기 · 장부 후보)

① **꼴 묶음 `gswap-group-1`**: 답 줄(`srw-split-1` = answer_line)의 답 글(answer-line-1)이 보기 글자 하나(A–E·①–⑤, 뒤 「.」「)」 허용)면 `mcq4`, O·X(○·×)면 `ox`, 그 밖 `short` — 기준 기록과 qgen 기록에 **같은 함수**(qgen `form` 이름을 따로 쓰지 않음 — 「같은 층 표로 나눔」). 원천 갈래 = `meta.source`. 층 이름 `<원천>|<묶음>`.
② **토큰 `rnd-tok-1`**: 학생 토크나이저로 기록의 모든 턴 글을 센 합(특수 토큰·대화 틀 밖) — 두 쪽을 같은 자로 잼. sft `trained-ids` 의 `tokens`(틀 포함)와 수가 다르므로 학습 뒤 판정은 sft 값으로만 함.
③ **바꿔 끼움 `gswap-fit-1`**: 후보 sha 순 앞 n_s 에서 출발 → |Δ| > tol × S 토큰이면 남은 후보를 sha 순으로 한 번 훑으며 「바꾸면 |Δ| 가 가장 작아지는 자리(같으면 앞 자리)」와 바꿈(|Δ| 가 줄 때만) · 허용 안에 들면 멈춤. 짝 = S(sha 순) ↔ 들어갈 기록(sha 순). 후보 순서 열쇠는 빠질 기록과 같은 `sha256("gswap:<seed>:<id>")`.
④ **들어간 기록의 `meta.mix`** = 빠진 기록의 `meta.mix`(몫 칸 bucket·police 등 그대로) + `generated: true` + `input: gen_swap[i]` — 혼합 기록 공통 칸(`mixrec.fields`)을 지키고 몫 셈을 바꾸지 않으려고. 기록 바이트는 qgen 기록을 정규 JSON 으로 다시 씀.
⑤ **처리군의 `record.order_by_id`** 는 지키지 않음(계약 「그 자리에」 — 순서가 기준과 같아야 함). 처리군 사후 검사는 `mix.swap_applied`(입력에서 줄을 다시 지어 한 줄씩 대조)가 그 몫을 함.
⑥ **판정 저장점 역할** = 상수 `JUDGE_ROLE = "final"`(파라미터 없음 — 계약 「기본 final」). `swap-exposure` ⓒ 는 두 역할이 같은지만 보고, 대조군이 final 인지는 `swap-apply` 의 `inputs.control_link` 가 이미 봄.
⑦ **ⓓ 「학습 파라미터 본문」** = 두 `trained-ids` 의 `run.trace_content_id` 로 출력 루트에서 sft trace 산출을 찾아(`artifacts.find_dir`) resolved params 를 견줌 — art 참조 꼴(`{ref, content_id, path}`)인 칸(입력)만 뺌. trace 를 찾지 못하면 `input_invalid`.
⑧ **compare-ids 값** 은 sft `compare-ids` 산출을 입력으로 받지 않고 같은 식(두 `lists/trained.json` 전체의 both·left_only·right_only)으로 직접 셈 — 계약 「새 명령·재학습 없음」·입력 표에 compare-ids 가 없음. 맞춰 보기 식이 어긋나면 사유 「셈 오류」로 `not_comparable`.
⑨ **status 우선**: 사유가 하나라도 있으면 `not_comparable` · 사유 없고 모든 층이 양쪽 0 이면 `exposure_none` · 아니면 `comparable`. 허용량 = 대조군 `steps.epochs_counted × (records_per_step − 1)`(두 학습의 값이 다르면 사유).
⑩ **새 검사 이름**(계약에 이름이 없던 자리): `inputs.plan_link`(계획의 기준·후보·토크나이저 = 이 run 입력 · 기준 혼합 전체 줄 해시 같음) · `inputs.plan_pre_status`(pre_status ≠ ok → `swap_not_comparable`) · `inputs.exposure_link`(ⓐ~ⓓ + `gen_swap_token_tol` = `plan.token_tol`) · 답 꼴 대조는 `inputs.qgen_mode` 에 묶음. 시작 전 「계획을 세우지 못함」(id 겹침·답 줄 아님)은 기존 이름 `inputs.ids_disjoint`.
⑪ **`swap-apply` 의 토크나이저 입력**: 계약 입력 표에 없으나 풀이 몫(`rsn-share-1`)을 학생 토큰으로 세야 해 받음(`plan.tokenizer_content_id` 와 같아야 함 — `inputs.plan_link`).
⑫ **`gen_swap_share` null** 은 `param_value_missing`(사람 값 — 기본값으로 대신하지 않음).

### 57.3 증거(㉠ 2026-12-04, CPU · 합성 재료만 — 봉인·개발 기출 글은 읽지 않음)

- 새 시험 `tests/test_mix_qg.py`(재료 `tests/qg_fixture.py`) 36건 통과: 걸어 보기 축소판(층 law|mcq4 n_s 2 · precedent|ox n_s 1(심은 후보 1 빠짐) · 빈 층 2 · map shared 37·s 3·replay 4 · 공통 양방향 2·3 ≤ 허용 6 · compare-ids both 36·left 5·right 6 · 층 A 노출 Δ +0.01 · 손실 Δ +0.333 → comparable) · 다른 경우 셋(구성 다름 7·7 → not_comparable, 한 방향만 넘어도 불성립, 음성 대조 3·0 → comparable / 목록 판 L2 → leak_list_mismatch → swap-apply swap_not_comparable·산출 없음 / c0′·역할 epoch_point·저장점 없음 → inputs.control_link) · pre_status 넷 · 노출 0 처분 셋 · 입력 잇기 다섯 · 음성 대조(순서 바꾼 기준 사본 → all_records_ordered_sha256 갈림·inputs.plan_link · 처리군 두 줄 바꾼 사본 → mix.swap_applied) · 결정성(새 출력 루트에서 같은 재료 → 계획 세 파일 바이트·content_id 같음) · qgen 담금질(심은 4지 문항이 「줄기 + 보기」로 빠짐 · 판 16 · 사후 검사 통과 · 음성 대조: 보기 복원을 끄면 같은 문항이 붙을 문답으로 남음) · 오류 여덟 갈래 · O/X 지시 줄(떼어 완전 일치 · 음성 대조: 표에서 빼면 놓침) · QG_FORMS_V1 사본 sha · 골든 둘(blend · near_block 켠 blend-relevance — HEAD(판 15) 코드와 산출 바이트·content_id 같음).
- 실산출 호환 **〔잠정 해제 — D2-1135 · contract-designer: 아래 「바이트 대조」 줄로 내용 파일 바이트가 같음이 확인됨 → `NDB_INSTRUCTIONS_V1` 유지 확정, §54.6 ⑥ ⓑ 에 근거 참조〕**: 판 16 코드의 `nearallow.compute` 를 승인 산출 `sft-pick5-near-allow-v1`(판 15)의 본문 params 로 다시 돌려(읽기만) ids 10,716·counts·순서 해시·measure 모두 같음 → `[compat].commands` 에 near-allow.
- **바이트 대조**(§54.6 ⑥ ⓑ ② · 193042Z ① — ㉠ 2026-12-04 후속 회차, tool-builder): 승인 산출 `output/mix/sft-pick5-near-allow-v1/62abaf6033ab` 의 본문 params(`resolved_config.yaml` 그대로 — 입력 base `fc296284adb4` · replay 다섯 · leak_list `6109c1a33ab1`)로 판 16 코드(D2-1122 의 O/X 지시 줄이 든 `NDB_INSTRUCTIONS_V1`)의 도구 진입점 `python -m pmodel_mix near-allow` 를 **별도 출력 루트**(작업 임시 디렉터리 — 입력·조상은 진짜 출력 루트의 도구 디렉터리에 심볼릭 링크, 쓰는 자리 `mix/sft-pick5-near-allow-v1/` 는 링크가 아닌 새 디렉터리 · 진짜 출력 루트는 쓰지 않음)에서 다시 돌림 — 끝 코드 0 · 사후 검사 통과 · 새 산출 id 도 `62abaf6033ab`(content_id 전체 같음). 대조 파일과 결과(`cmp` 바이트 같음 · sha256 앞 16자): ① `allow.json` 같음(`8c717b4dca682178` · 1,241 바이트) ② `ids/shard_000000.jsonl.zst` 같음(`7bec76c3da84bddc` · 48,525 바이트 — `ids/` 샤드는 이 하나뿐, 두 쪽 모두) ③ 덧붙여 `resolved_config.yaml` 같음(`e8f9fc8ca4bd78db`) · manifest `files[]` 목록 같음 · measure `mix.near_block` 같음 · measure 이름 집합 같음. 다른 것: manifest `derivation_key`(도구 소스 지문이 들어 소스가 바뀌면 달라지는 열쇠 — 내용 파일 아님) · `mix.wall_seconds`·`mix.peak_rss_mb`(실행 시간 값). **판정: 승인 산출 내용 파일의 바이트가 같음 — §54.6 ⑥ ⓑ 에 해당(V2 판 올림 불필요)**. 덧: 산출의 `re-run` 줄(`pmodel tool mix near-allow -c resolved_config.yaml`)을 그대로 내면 개발 실행이 산출 이름을 역할 이름 `allow_ids`(밑줄)로 정해 이름 규칙에서 멈춤(`internal_error`) — §57.8 ④ 보고. `pmodel status` 의 mix 낡음은 이 회차 전부터 있던 셋뿐(blend gemma 둘 — 상류 토크나이저 변경 · blend-relevance — 판 14 산출).

### 57.4 계약과 다른 곳 · 미결(보고 — contract-designer · 고르지 않음)

① **`sft_trained_ids` 타입 없음**: types.toml 에 sft 의 `sft_trained_ids` 블록이 아직 없어(sft S-full 미구현 — §55.4 「선행」) tool.toml 의 두 [[consumes]](`control_trained`·`treatment_trained`)와 그것을 가리키는 parent 항목을 **주석 초안**으로 둠(풀면 계약 시험 `test_tool_toml_shape[mix]` 가 멈춤). 코드는 두 입력을 받음 — 레시피 배선만 막힘. 선택지: (a) sft S-full 회차가 타입을 넣을 때 같은 커밋에서 주석을 풂 (b) contract-designer 가 §42.32 문안으로 타입 블록을 먼저 넣음 (c) mix 가 임시로 자기 접두 타입을 둠.
② **〔답: D2-1122 ① (b) — 입력 역할 이름 `swap_plan`, §57.8 ① 에서 구현〕 역할 `plan` 이 산출 역할이자 입력 역할**: 계약이 `swap-plan` 산출 역할과 `swap-apply`·`swap-exposure` 입력 역할을 같은 이름 `plan` 으로 둠 → spine 정적 계보 검사가 다른 명령의 산출 역할을 parent 로 가리키는 것을 막아, 처리군 혼합·노출 보고의 [[produces]] parents 에 `plan` 을 적지 못함(manifest.parents 에는 실음 — 권리 전파 표에서 빠진 역할은 「옮김」으로 셈). 선택지: (a) 그대로(주석으로 표시) (b) 입력 역할 이름을 `swap_plan` 으로 바꿈 (c) spine 규칙에 예외.
③ **판 16 의 `NDB_INSTRUCTIONS` 판 이름**: §54.6 ⑥ 은 「더 뗄 글이 생기면 상수에 더하고 판을 올림(V2)」인데 §54.1 (가)·D2-1105 는 「V1 에 한 줄」 — 후자를 따름(표 sha 는 바뀜). 받는 쪽이 판 이름으로 표를 가리는 곳은 없음.
④ **〔답: D2-1118 (a) — 57.6b 에서 구현〕 qgen 4지 담금질 렌더**: 렌더 코드는 계약대로 그대로라 qgen `mcq4_v` 문답은 「물음: <줄기>\n답: B. <보기 글>」 — 보기 줄 없이 글자가 붙음(`meta.qa.question` 이 줄기만이라 · qagen `mcq4` 는 답에 글자가 없어 문제 없었음). 선택지: (a) 렌더에 `meta.gen.options` 보기 줄을 더함(qgen 입력 run 만 판 16) (b) respgen 이 cpt 답을 글자 없이 (c) 그대로.
⑤ **〔답: D2-1118 — 지금 규칙 + 처분 둘 표시, 57.6b〕 `model_generated_max` 0.30**(Q2-277 결정 전): 지금 규칙은 규칙 문답이 없는 갈래에서 qgen 문답을 하나도 붙이지 못해 `share_unmet` — 계획 run `gemma-4-12b-base-qgen`(rule_qa 를 뺌)은 시작 전 검사에서 멈출 것(§55.1 「몫이 모자라면 share_unmet 아님, 보고」는 구현하지 않음 — 지금 규칙 그대로).
⑥ **〔답: D2-1118 — 새 입력 대신 계보 대조, 57.6b〕 `swap-apply` 경계 재검사**: 계약 「지금 overlay 의 사후 검사(경계·…)와 같은 갈래」인데 입력 표에 보존·차단 재료가 없어 들어간 기록의 경계(split·blocklist)는 생산자 요구(`split.no_registered_units`·`record.lineage`)와 `swap-plan` 의 ndb-1 만 믿음. 선택지: (a) 그대로 (b) swap-apply 입력에 registry·blocklist 를 더함.
⑦ **층 이름의 원천**: 기준 혼합 기록의 `meta.source`(trainset 원천 이름)와 qgen 기록의 `meta.source`(청크 원천 — law·precedent 등)가 같은 이름 체계인지 실데이터로 확인 전 — 다르면 모든 층이 빈 층(`swap_none`). data-engineer 확인 요청.
⑧ 재개(죽였다 다시): 세 명령은 CPU 수 초 규모라 조각 부분 산출·재개를 두지 않음(near-allow 와 같음).

### 57.5 기존 시험 · 선언 변경

- `tests/test_mix_ndb.py` 출처 표에 `respgen:qvprompt` 한 줄 · `tests/test_mix_ov2_contract.py::test_compat_declaration` 판 16·near-allow · `tests/test_census.py::test_measure_names_declared_in_tool_toml` 에 `checks.SWAP_ONLY_MEASURES` — 셋 다 test-engineer 확인 요청. `typechecks.IS_A` 갱신으로 `test_mix_ex::test_type_copies_match_types_toml`·`test_mix_v8::test_is_a_copy_matches_types_toml` 통과.

### 57.6 레시피 배선에 필요한 입력(배선 회차 — 이 회차는 레시피·설정을 고치지 않음)

- **담금질 갈래** `blend_pilot_relevance` run `gemma-4-12b-base-qgen`: `qa` ← qgen-cpt-<원천>.gpt-oss-120b(qverify mode cpt) · `leak_list` ← 그 qverify 가 쓴 같은 목록 판 · `near_block: true` · `qa_answer_render` = 그 qverify 의 `profile.answer_form`. ⑤ 때문에 `rule_qa` 를 빼면 멈춤.
- **교체 갈래 셋**(run `think31b_qg`): ① `mix_swap_plan_it5` — `base` ← `it_think31b` 가 학습한 overlay 산출(`think31b_rp10` — 지금 `near_allow_ready` 꺼짐으로 미실행) · `gen_swap` ← qgen-sft-<원천>-answered 들 · `leak_list` ← 그 overlay 의 `mix.near_block.list_content_id` 와 같은 판 · `tokenizer` ← gemma-4-12b-it tokenizer_line · 설정 잎 `sft.selfrw.gen_swap_share`(사람 값)·`gen_swap_token_tol`·`gen_swap_seed`(실키는 아직 주석 — `recipes/police/config/qgen.yaml`) ② sft `trained-ids`(대조 — `it_think31b` + final 저장점) ③ `mix_swap_apply_it5` — `base`·`swap_plan`(§57.8 ①)·`gen_swap`·`control_trained`·`tokenizer`·(선택)`rationale_min_share` ← `sft.selfrw.rationale_min_share` ④ sft 처리군 학습 `it_think31b_qg` ⑤ sft `trained-ids`(처리 — final) ⑥ `mix_swap_exposure_it5` — `swap_plan`·`control_trained`·`treatment_trained`·`treatment`·`gen_swap_token_tol`. ②⑤ 는 57.4 ① 이 풀려야 배선 가능.

### 57.6b 보강 — plan-reviewer 191015Z · D2-1118 · D2-1121 반영(2026-12-04, 같은 회차 · 계약 §55 확정 문안 그대로)

| 계약(D2-1118·1121) | 구현 |
|---|---|
| ① `swap-exposure` ⓓ 부모 역할별 대조 | `swapmix.link_findings` — 두 `ids.json.run.parents` 의 역할 집합 같음 · `records` 밖 역할(init·chat_source·split …) content_id 같음 · 어긋나면 `input_invalid`(`inputs.exposure_link` — 산출 없음). init_content_id·trace 파라미터 본문 대조는 그대로 둠 |
| ② `pre_status` `boundary_mismatch` · `plan.json boundary{registry_mismatch, blocklist_mismatch, lineage_missing}` · `inputs.boundary_same` | `swapmix.gen_boundary`·`boundary_counts` — 들어갈 기록마다 계보(qanswer 본문 `items` → 부모 qverify 산출 · 그 기록 id 가 부모에 있음)를 따라 qverify 본문 `registry`·`blocklist`(·qanswer 본문 `registry`)를 기준 혼합 본문의 `registry`·`registry_v01`(둘 중 하나)·`blocklist` 와 대조. 판정 순서 boundary_mismatch → leak_list_mismatch → swap_none → tokens_mismatch → ok. `swap-apply` 는 같은 함수로 다시 세어 계획과 같고 모두 0 인지(`inputs.boundary_same`, input_invalid) — 계획이 boundary_mismatch 면 `swap_not_comparable` 가 먼저. **새 입력 없음**(§57.4 ⑥ 답) |
| ③ status 세 경우 배타 | `compute_exposure` — exposure_none 에 사유를 붙이지 않음 · 사후 검사 `exposure.fields` = 「사유 있음 ↔ not_comparable · 사유 없음+노출 있음 ↔ comparable · 사유 없음+노출 없음 ↔ exposure_none」 · types 설명 갱신 |
| ④ qgen 4지 렌더 보기 순서 보존(§57.4 ④ (a)) | `blendmix._qa_text` — `meta.qgen` 기록만 「물음: <줄기>」 뒤에 `meta.gen.options` 를 검증 순서 그대로 「A. …」 줄로(답 「B. <보기 글>」 그대로) · qagen·규칙 문답 글 불변(골든 둘 통과) |
| ⑤ 처분 둘(§57.4 ⑤ — 지금 규칙 + 처분 표시) | qgen 입력 run 의 `share_unmet` 문구 머리 — 꼴 상한으로 하나도 못 붙임 = 「[qgen 처분 ⓐ 상한에서 멈춤 … Q2-277 까지 보류]」 · 담금질 목표 몫 미달(aqa-1) = 「[qgen 처분 ⓑ 목표 몫 미달 … 사람이 정함]」(산출이 없는 멈춤이라 measure 대신 status.json 의 실패 문구로 남음) |
| 학습 전 집계 | `plan.json totals{strata, strata_empty, base_answer_line, candidates, leak_dropped, n_s}`(층 합계 — 층별 값은 strata 칸: 기준 답 줄·후보(지문 적중 뺀 뒤)·교체 가능 수 n_s) · 사후 검사가 strata 합계와 대조 |
| D2-1121 `inputs.control_no_split` | `swap-apply` 시작 전 — 대조군 `ids.json.run.parents` 에 `split` 역할이 있으면 input_invalid |

- 설계 범위 안의 결정: ⓐ ~~경계 대조의 보존 목록은 기준 혼합의 v0·v0.1 가운데 하나와 같으면 통과(sft·overlay 는 둘 다 받고 qverify 는 v0.1 을 받음)~~ → **〔193042Z ③ · §55.2 「구현이 정한 것 수록」으로 강화 — §57.8 ②〕 계보 목록 각각이 기준 혼합이 쓴 판 가운데 하나이고, 기준 혼합이 쓴 모든 판(v0·v0.1)을 계보가 덮어야 통과**(덮음 = 같은 판이 계보에 있음 또는 계보 판의 `registry.json inputs` 에 그 판 · 단위 ⊇ 로 합집합 적용 증명) — v0 만 일치하면 `registry_mismatch` ⓑ 경계 셈의 단위 = **들어갈 기록**(후보 전체가 아님 — 교체 몫이 0 이면 셈도 0 이라 swap_none) ⓒ 부모 qverify 산출은 출력 루트에서 content_id 로 찾음(`artifacts.find_dir`).
- 조율자 메시지의 경계 칸 이름(`registry_same, blocklist_same, lineage_missing, mismatched`)과 계약 본문(`registry_mismatch, blocklist_mismatch, lineage_missing`)이 달라 **계약 본문**을 따름. 조율자 메시지는 부모 역할별 대조 실패를 not_comparable 로 적었으나 확정 문안(input_invalid)을 따름.
- 증거(㉠): `tests/test_mix_qg.py` 47 통과 — 더한 것: 학습 전 집계 합계(기준 35 · 후보 10 · 적중 1 · n_s 3) · 경계 넷(registry 판 다름 → registry_mismatch 3 · blocklist → 3 · 부모 없음 → lineage_missing 3 · 부모에 없는 id 둘 → 2 — 넷 다 boundary_mismatch 이고 swap-apply 는 swap_not_comparable + inputs.boundary_same) · 부모 역할 대조(한쪽에만 split · chat_source 다름 → input_invalid · 음성 대조: 같은 chat_source 면 comparable) · exposure_none 산출이 남음(사유 빈 목록 · 사후 검사 통과 · 음성 대조: 같은 산출에 comparable 을 적으면 exposure.fields) · control_no_split · 보기 순서 렌더 · 처분 ⓐ 문구.

### 57.8 후속 — 계약 보정 D2-1123·D2-1125(§54.6 ⑥ · §55.2) 반영(2026-12-04, tool-builder · 판 16 그대로 — 교체 갈래 실산출 없음)

| 계약 | 구현 |
|---|---|
| ① §55.2 입력 역할 이름 `swap_plan`(D2-1122 ① (b)) | `swapmix.PLAN_IN = "swap_plan"`(TYPES·ROLES·`ctx.one`) · `params.SwapApplyParams`·`SwapExposureParams` 칸 `swap_plan`(`toolspec --write` 로 `[parameters]` 다시 지음) · tool.toml `[[consumes]] mix_swap_plan` 역할 `swap_plan` · `[[produces]]` mixed parents 에 `{swap_plan, optional}` · exposure parents 에 `swap_plan`(옛 「같은 이름이라 적지 않음」 주석 지움). 산출 역할 `plan`·`exposure.json` 칸 `plan`·measure `mix.gen_swap.plan_content_id` 는 그대로 |
| ② §55.2 보존 목록 강화(193042Z ③) | `swapmix.registry_covered` — 계보 목록 L(qverify 본문 `registry` + qanswer 본문 `registry`)이 기준 혼합 판 B(`registry`·`registry_v01`)의 부분집합이고, B 의 판마다 L 에 같은 판이 있거나 L 의 어느 판의 `registry.json inputs` 에 그 판 content_id 가 있고 단위 id ⊇(보존 목록 산출은 출력 루트에서 content_id 로 찾아 `typechecks.registry_problems` 로 읽음 — 못 찾거나 검사에 걸리면 증명 없음) · 아니면 그 gen 입력의 들어갈 기록마다 `registry_mismatch` |
| ③ §54.6 ⑥ ⓑ ② 바이트 대조 | §57.3 「바이트 대조」 줄 — 같음 |
| ④ `mix_swap_plan` 15 칸 ↔ 타입 사전 | 최상위 15 칸은 이미 같았음 — 사후 검사 `plan.fields` 가 하위 칸 `rules`(다섯)·`base`(셋)·`gen_swap`(content_id 목록)를 보지 않던 것을 더함(`swapmix.RULES_KEYS`·`BASE_KEYS`) · types.toml `[types.mix_swap_plan]` 의 `plan.fields` 설명과 boundary 주석(보존 목록 덮음 규칙)만 고침(`mix_swap_exposure` 블록은 이미 맞아 그대로) |

- 증거(㉠): `tests/test_mix_qg.py` 52 통과(47 → 52) — 재료 `qg_fixture.SwapWorld` 의 보존 목록을 실물 산출로(v0 · v0.1(inputs 에 v0 · 단위 ⊇) · 증명 없는 v0.1(inputs 비움)) · 더한 것: `test_boundary_mismatch[v0_only]`(계보가 v0 하나 → registry_mismatch 3 · swap-apply swap_not_comparable) · `test_boundary_registry_cover`(v0.1 하나 → 0 · qverify v0.1 + qanswer v0 → 0 · 증명 없는 v0.1 → 3) · `test_plan_fields_subkeys`(하위 칸 넷을 하나씩 망가뜨리면 plan.fields) · 처리군·노출 manifest 부모 역할에 `swap_plan`. 음성 대조 둘(되돌림 확인): 덮음 검사를 옛 규칙(하나와 같으면 통과)으로 바꾸면 `v0_only`·`unproven` 둘이 실패 · 포함 증명을 끄면 `cover[v01]` 이 실패(걸어 보기 계획도 boundary_mismatch 로 멈춤). mix 전체 623 통과(기준선 618 + 5) · 판 15 골든(`test_mix_rsn`·`test_mix_rel`·`test_mix_qg` 골든 둘) 바이트 그대로.
- **보고 ④(spine — spine-builder 몫)**: 개발 실행 `pmodel tool <도구> <명령> -c <resolved_config.yaml>` 이 산출 이름을 역할 이름으로 정해(`runner.run_tool` — `{r: r for r in decl.roles_for(...)}`), 역할에 밑줄이 있는 산출(near-allow `allow_ids` 등)은 이름 규칙 `[a-z0-9][a-z0-9-]*` 에서 `internal_error` 로 멈춤 — 산출의 `re-run` 안내 줄이 동작하지 않음. 이 회차 재셈은 도구 진입점(`python -m pmodel_mix near-allow --params … --out <임시 루트>`)으로 함. 선택지: (a) 개발 실행이 역할 이름의 밑줄을 붙임표로 바꿈 (b) `-c` 로 받은 산출의 manifest `name` 을 씀 (c) 그대로(안내 줄을 고침).
- **보고 ⑤(기존 — 이 회차 변경 아님)**: `pmodel tool mix --params-table --check` 가 끝 코드 2 — `doc_sample_share.exclusive_minimum: 선언 0 ≠ 생성 None`(spine 생성기와 mix `toolspec` 생성기가 `exclusive_minimum` 처리에서 갈림 · tool.toml 의 그 줄은 이 회차가 건드리지 않음 · `python -m pmodel_mix toolspec --check` 는 0).

### 57.7 v1 에서 가져온 것 · 버린 것(D2-0054 — v1 `pipeline/stages/s06_assemble/run.py` 단위 8 `ablation_variants`(E8 합성 값어치 절제 변형, D-0516) ㉡ 읽음)

- 가져옴: ① 「변형은 같은 문서 묶음·순서·경계를 유지하고 다르게 하려는 것만 바꿈」 → 처리군은 기준 혼합 줄을 같은 순서로 옮기고 짝 자리만 바꿈 · 사후 검사가 한 줄씩 대조. ② 「변형에서 길이 거름을 다시 걸면 문서 82% 가 빠져 비교가 성립하지 않음」(v1 모래상자 실측) → 학습 뒤 층별 노출 0 처분(한쪽만 0 → not_comparable · 같은 입력으로 재학습 금지)과 공통 기록 양방향 판정.
- 버림: 토큰 예산을 바퀴 수로 맞추는 방식(s09 `g_ablation.token_budget_matched`) — 같은 크기 교체 몫 + 층별 토큰 맞춤(학습 전) + 실제 노출 대조(학습 뒤)로 바꿈 · 계약 파일(experiments.yaml)에 변형 부류를 두는 짜임(우리는 계획 산출이 정본).

## 대기 안건(다음 판 — 계약 미작성)

- **판례 분석 원천(115) 쟁점 근거 요약은 학습 분량 합산에서 뺌**(사람 결정 D2-0284 ②): QA 를 CPT 글로 펼 때 `evidence`(`summ_contxt`·`summ_pass` — 약 4,170만 자, 같은 사건 본문 되풀이 ㉢)를 예산 토큰에 세지 않음(`docs/tools/ingest.md` §22.6).
- ~~**v0.1 받기**(…) — 계약 문안은 pbench 계약 판 6 과 같은 회차, 아직 미작성~~ → **계약 문안 §18(판 6, 2026-11-12 — 구현 대기)**. 옛 안건 글: **v0.1 받기**(사람 결정 D2-0294 · **D2-0432 ③ 으로 방식이 정해짐: (가) 차단목록을 v0.1 에 매달고 mix 에 v0.1 선택 역할을 두며 v0.1 ⊇ v0 를 확인**. 그 전의 임시 우회는 §17): 시작 때 P3 pbench 의 id_registry v0.1 을 입력으로 받아 v0.1 에서 **더해진** 보존 단위(정제는 v0 만 썼으므로 정제 결과에 남아 있음)를 학습 재료에서 빼고, 중복 제거 대표 고르기에서 그 단위의 묶음을 지킴 — 뺀 수·토큰을 measure 로. 정제(prep)를 다시 돌리지 않음.

### D2-0436·D2-0437·D2-0438 — 생성 조각 잇기(다음 판 안건, 2026-11-11 — mix 계약 판은 올리지 않음)

> **2026-11-17: 계약 문안은 §19(판 7)로 옮김** — 아래는 안건 원문(이력). 재서술은 D2-0511 로 몫 0 이라 「바퀴와의 관계」(Q2-156)는 1단계에 해당 없음.

생성 도구 계약(`docs/tools/rephrase.md`·`docs/tools/qagen.md`·공통 `docs/design/generation-common.md`)이 mix 에 요구하는 것 — 다음 mix 판이 계약으로 지음.

- **잇는 단위 = 조각**(D2-0438 ②): 입력 `source_chunks`(조각 도구 산출 — 조각 id = 문서 id + 조각 번호, 생성 공통 §G2)를 받아, 생성 범위의 문서는 조각 순서대로 **원문 조각 → 그 조각의 다르게쓰기 변종(있으면) → 그 조각의 QA(있으면)** 로 이음. 다르게쓰기가 없는 조각은 원문 → QA, 둘 다 없으면 원문만 — **없는 조각은 건너뛰고 순서는 지킴**(D2-0437 ⑦). 조각을 이으면 원래 문서 글과 같으므로(`chunk.cover`) 생성 조각이 하나도 없는 문서도 같은 길로 원문만 나옴.
- **대조 열쇠**: 다르게쓰기·QA 레코드의 `gen.unit_id`·`gen.chunk_sha256` 가 받은 조각 산출의 레코드와 같아야 함(`gen.unit_lineage` — types requires). 다르면 그 레코드를 붙이지 않고 사유별로 셈(조용히 다른 조각에 붙지 않게).
- **차단목록으로 생성물 거르기**: 시작 때 받은 차단목록·보존 ID(v0.1·v1)로 다르게쓰기·QA 레코드를 다시 걸러 생성 단계를 낡게 하지 않음(D2-0436 끝 문장·D2-0214 ①). 걸린 몫은 손실 장부에.
- **유형 몫 상한의 셈**(생성 공통 §G1 ④): 붙일 QA 를 원천 갈래별 풀(derive + qagen 합)에서 고를 때 상한(D2-0213)을 지킴 — 셈 단위는 **건수**(D2-0523 — Q2-158 (가)). 같은 (원천 문서, 답 구간)이 두 도구에서 오면 qagen 쪽을 버림.
- **답 꼴 비교 갈래**(D2-0437 ⑥): QA 렌더를 「구절만」/「구절 + 원문 문장」 두 갈래로(레코드에 둘 다 있음 — 다시 생성하지 않음), 대리 모델 탐침.
- **바퀴와의 관계**: 조각 잇기와 D2-0212 ①(재서술이 원문 반복분의 절반을 대신, 문서마다 어느 바퀴를 재서술로 낼지 무작위)을 어떻게 맞출지 — 열린 결정 Q2-156. 「출력 쪽 오염 닮음」 표지(`eval_similar`)는 붙이되 셈해 보고(Q2-157).
- 문서 머리 BOS(판 5)·문서 표집(§16)·epoch 상한이 문서 단위라 조각 사이에 끼는 생성 조각이 문서 하나 안에 드는지(BOS 를 조각마다 두지 않음)를 그 판이 정함.

### H20 정제 표 수 경계 계약

정제 판 2 측정값 prep.tables_by_outcome_tables가 있으면 box_kept는 0 이상 정수여야 하고 실제 남은 괘선 표 블록 수와 정확히 같아야 합니다. 누락·음수·다른 값은 table.box_normalized로 거부합니다. 판 1의 prep.box_tables.kept도 계속 받습니다. 판 1은 기존 규칙을 유지합니다. pbench는 A1에서 기준 판으로 복구했으므로 이 수용은 H20 D의 판 올림과 함께 적용합니다. derive·mix도 사본만으로 판 2 수용 완료로 보지 않으며 D에서 marks·속성과 함께 정합합니다.


### H20 D 계약 판 3 — 표시 겹과 속성 view

`marks: ArtRef | null`은 clean_marks 제어 입력으로 권리를 전달하지 않는다. 기본 null은 resolved params에서 생략하고 parent도 만들지 않는다. prep 계약 판 2 clean에는 marks가 필수이며 marks.inputs가 받은 실제 content_id를 덮어야 한다. 판 1 무표시 경로는 기존 그대로다.

실제 토큰화와 사후 재검사가 함께 쓰는 dataset_items에서 속성 sidecar를 샤드/id로 검증·결합한다. table_digit_low·form_table·table_excluded·overlap_page·spacing_fail_page, clean의 page_roles_mark 역할 쪽, eval passage를 원래 Unicode 문자 좌표의 합집합으로 제거한다. 원본 artifact는 수정하지 않는다. 중복은 marks가 고른 대표만 남기고 of_reserved는 전부 제외한다. reserved_doc는 문서 제외지만 reserved_item만으로 CPT 문서 전체를 빼지 않는다. eval item/item_answer, hygiene_fail, 미대체 mask_tag 기록은 제외한다. labeler_instruction은 prompt.instruction만 제거하는 record helper를 제공한다. 현재 입력은 corpus와 derive training이므로 raw QA ingestion 완료를 뜻하지 않는다.

파생 기록의 원천 clean이 표시로 제외되거나 글 구간이 제거되었고 파생 기록에 원문 구간 좌표가 없으면 해당 파생 기록을 보수적으로 제외한다. 원천이 prep2인 파생 입력에도 marks coverage를 요구한다. 법원 가림·page_digit_low·think는 보존하고 ad/ad_strong도 문턱 검수 전에는 관측한다(D2-0323⑫·⑩·④). 광고 문턱을 새로 발명하지 않는다. `exclude_surrogate=false`가 기본이며 true인 비교 분기만 가상 값 문서 전체를 제외한다.

새 제외는 기존 ledger의 excluded_upstream으로 집계하고 상세 원인은 정체성 밖 logs/prep_view.json에 남긴다. 기존 blocklist·registry coherence·권리 검사는 유지한다. legacy 기본값은 params/parents에 추가하지 않고 실제 원본코드 대비 bin·idx·문서목록·blend 내용 bytes 및 params를 비교한다. 계약/소스에 따른 run_key 변화는 숨기지 않고, 새 출력규칙 전체를 호환이라고 선언하지 않는다.

### H21 정제 표시 수용 (2026-11-04)

정제의 새 `hygiene_mark`는 관측만 하고 `hygiene_fail`은 계속 학습 제외한다. `missing_answer`·`link_list`·`unpaired_title`·`code_damage`가 있는데 fail이 없으면 거부한다. 옛 fail(공백·기호 포함)의 뜻은 그대로 유지한다. 문서의 `pmodel__prep__figure_excluded`는 다른 제외 구간과 합친 학습 뷰에서만 제거하고 원본은 보존한다. derive와 mix의 prepview 사본은 바이트 동일. 근거와 검증 범위는 prep.md §17.29 및 work/prep-v2/h21/REPORT.md.

### H22 표·원천 학습 제외 (2026-11-04)

`excluded_sources`(config `mix.excluded_sources`)는 정제 문서의 source와 파생 레코드의 source/meta.source를 실제 거름에서 검사한다. 기본 목록이 비면 기존 실행 본문 파라미터에 넣지 않아 legacy 정체성은 유지한다. 한국어 웹 원천이 등록·과거 산출로 남아 있어도 학습 유입을 막는다. 원천 등록/ingest 스위치나 승인 별칭을 바꾸지 않는다.

`table_rules.cpt_by_outcome`이 명시된 새 clean에서 `table_cpt_excluded`는 학습 뷰에만 적용한다. 기존 form_table/table_excluded 관측 속성은 이 새 정책을 덮지 않고 실제 CPT 제외 속성을 따른다. 정책 없는 legacy 산출의 제외 규칙은 그대로다. 평가 뷰는 새 CPT 제외 속성으로 본문을 지우지 않는다. 원본과 속성은 보존한다.
