# mix — CPT 학습 데이터 조립(`cpt` → binidx) — 계약 판 1(세로 한 줄 최소 몫)

> **정제 판 2 수용은 H20 단계 D의 계약·도구 판 올림 회차에서 완료합니다(D2-0335).** 사본 13값만으로 수용 조건이 충족된 것은 아닙니다.

> 설계 [`architecture.md`](../design/architecture.md) §4(mix 행)·§6.1(binidx 요구)·§6.4·§8 ②③, 결정 D2-0029(예산 단위 = 토큰)·D2-0052(Q·A 문자열은 평문화로만)·D2-0061 ④(CPT 에는 doc_role corpus 만)·D2-0125(원천 문서는 막지 않음)·D2-0177 ②(세로 한 줄의 여섯째·일곱째 최소 도구 가운데 하나). 공통 규약 [`docs/design/vertical-slice.md`](../design/vertical-slice.md)(「공통 §A…」).
>
> **왜 지금 있나**: cpt 의 입력 타입이 `binidx`(mix 산출)이고, 차단목록·보존 ID 를 학습 데이터에 적용하는 자리가 mix 입니다(설계 §8). 판 1 은 그 두 일만 합니다.
>
> **정본의 갈래**: `tools/mix/tool.toml`(구현됨 — 처음 초안은 §8), types.toml `binidx`(판 1 이 checks 를 채움). **상태(2026-10-23 계약 되돌림 3회차 뒤)**: 계약 판 1 — **구현됨**(`tools/mix/`, 이 문서 끝의 구현 절), 합성 fixture 시험 `tests/vslice/`, 실제 원천 표본 실행(파일럿) 전. 바뀐 결정은 `docs/design/vertical-slice.md` §A12.1·§A12.2.

> **판 2(2026-10-25, H6 앞 정리 회차 — D2-0230·D2-0231, 계약 문안만 — 구현은 다음 회차)**: ① 차단목록 파생 층의 **`title_answer` 줄을 받고**, 학습 기록의 `meta.qa.title` 로 같은 열쇠를 지어 대조함(§13.1 — 평행 법령 차단) ② **외삽 고정 몫**(§13.2). 판 올림 = 1 → **2**(§13.3). 겹치는 곳은 §13 이 이깁니다.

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
4. **토큰화**: 공통 §A8 — 문서마다 `encode(text, add_special_tokens=False) + [doc_sep_id]`(tokenizer audit 의 문서 구분 토큰 — 공통 §A8, D2-0189 ⑩). dtype = int32(어휘가 65,535 를 넘음 — 블렌드에 적음).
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
| `limit` | int ≥ 1 \| null | null | spine | 공통 §A3 |
| `log_level` · `num_workers` | | | — | cache_ignore |

## 5. precheck · postcheck

- precheck: 공통 §A5 + `inputs.registry_same` · `inputs.blocklist_norm`(blocklist `norm_version` 이 아는 판 — types `blocklist.norm_declared`) · `tokenizer.probes_match`(공통 §A8) · `rights.train_allowed`(corpus·derived 마다) · `params.implemented`.
- postcheck: types `binidx` checks ∪ requires(`binidx.layout`·`binidx.index_consistent`·`binidx.docs_listed`·`binidx.blend_json`·`binidx.tokenizer_line`·`binidx.eos_terminated`·`manifest.files_sha256`·`binidx.doc_role_allowed`·`binidx.exclusions_applied`) + `mix.retokenize`(데이터셋마다 첫·끝·해시 순 표본 문서 32 개를 다시 토큰화해 bin 과 같음) · `mix.ledger_closure` · `mix.no_absolute_paths` · 공통 셋.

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

## 대기 안건(다음 판 — 계약 미작성)

- **판례 분석 원천(115) 쟁점 근거 요약은 학습 분량 합산에서 뺌**(사람 결정 D2-0284 ②): QA 를 CPT 글로 펼 때 `evidence`(`summ_contxt`·`summ_pass` — 약 4,170만 자, 같은 사건 본문 되풀이 ㉢)를 예산 토큰에 세지 않음(`docs/tools/ingest.md` §22.6).
- **v0.1 받기**(사람 결정 D2-0294): 시작 때 P3 pbench 의 id_registry v0.1 을 입력으로 받아 v0.1 에서 **더해진** 보존 단위(정제는 v0 만 썼으므로 정제 결과에 남아 있음)를 학습 재료에서 빼고, 중복 제거 대표 고르기에서 그 단위의 묶음을 지킴 — 뺀 수·토큰을 measure 로. 정제(prep)를 다시 돌리지 않음.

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
