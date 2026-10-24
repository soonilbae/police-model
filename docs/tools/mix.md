# mix — CPT 학습 데이터 조립(`cpt` → binidx) — 계약 판 1(세로 한 줄 최소 몫)

> 설계 [`architecture.md`](../design/architecture.md) §4(mix 행)·§6.1(binidx 요구)·§6.4·§8 ②③, 결정 D2-0029(예산 단위 = 토큰)·D2-0052(Q·A 문자열은 평문화로만)·D2-0061 ④(CPT 에는 doc_role corpus 만)·D2-0125(원천 문서는 막지 않음)·D2-0177 ②(세로 한 줄의 여섯째·일곱째 최소 도구 가운데 하나). 공통 규약 [`docs/design/vertical-slice.md`](../design/vertical-slice.md)(「공통 §A…」).
>
> **왜 지금 있나**: cpt 의 입력 타입이 `binidx`(mix 산출)이고, 차단목록·보존 ID 를 학습 데이터에 적용하는 자리가 mix 입니다(설계 §8). 판 1 은 그 두 일만 합니다.
>
> **정본의 갈래**: `tools/mix/tool.toml`(구현됨 — 처음 초안은 §8), types.toml `binidx`(판 1 이 checks 를 채움). **상태(2026-10-23 계약 되돌림 3회차 뒤)**: 계약 판 1 — **구현됨**(`tools/mix/`, 이 문서 끝의 구현 절), 합성 fixture 시험 `tests/vslice/`, 실제 원천 표본 실행(파일럿) 전. 바뀐 결정은 `docs/design/vertical-slice.md` §A12.1·§A12.2.

## 1. 하는 일 — 판 1 과 뒤로

| 판 1(지금) | 뒤로(설계의 나머지) |
|---|---|
| 정제 문서(여럿)와 파생 학습 과제(여럿)를 받아 ① 문서: 제외 라벨·doc_role(기본 corpus 만)·시점 분리 보존 문서(`exclude_doc`)를 거름 ② 과제: 평문화(특수 토큰 없음) + blocklist 파생 층 대조 + 보존 단위 재검사 ③ 토큰화(공통 §A8)·EOS 종결 ④ Megatron 색인 데이터(bin/idx) + `blend.json` + 문서 목록 — **한 단계(phase) 하나, 무게 = 실제 토큰 몫** | 토큰 예산·phase 별 blend(학습률 감쇠 구간 config `cpt.anneal_share`), **CPT QA 를 원문 바로 뒤에 붙이기 — 다음 mix 판 안건**(사람 결정 D2-0210 ②·D2-0211·D2-0212: 학습 전 구간에서 도메인 원문·재서술(문서 또는 조각)이 나올 때마다 그 원문의 QA — 규칙 파생 유형(시작 세트 D2-0213) + 정답 감사를 통과한 생성 QA — 를 붙여 한 문서로 냄, 나올 때마다 그 원문 QA 풀의 다른 문항(`cpt.instruction_mix_distinct_per_occurrence`)·모자라면 같은 문항 ≤ `cpt.instruction_mix_max_repeats`, 양 = 붙는 글 1,000 토큰당 구간별 `cpt.instruction_mix_per_1k_source_tokens`(처음 80% 200·학습률 감쇠 구간 400, 잠정), 늘어난 QA 토큰은 CPT 예산 안에서 맞춤(replay·반복 조정), 일반 replay 에는 붙이지 않음; 어느 바퀴를 재서술로 낼지 문서마다 무작위(`synth.rephrase_epoch_assignment`·`rephrase_min_original_occurrences`); 배치 `cpt.instruction_mix_placement` 와 비교 갈래 `anneal_only`; 원문↔QA 대응 열쇠·문항 고르기 결정성·질문 노출 표지(`sft.mix.cpt_qa_overlap` 의 「같은 조문·사건」 정의가 바뀜)를 함께 정함 — 지금 판 1 은 과제를 따로 된 문서로 평문화), 재서술 입력(synth `synthetic_text_jsonl` — 원문 반복분 대체 `synth.rephrase_replace_repeat_share`, D2-0210 ④), **붙이기 전 재서술·QA 의 평가 보존 단위 재검사 — 「생성 산출 ∩ 평가 보존 단위 = 0」 게이트를 다음 판 안건으로 둠**(평가 보존 단위에서는 재서술·QA 를 만들지 않음 — D2-0210 ⑤·D2-0212 ⑤; 지금 이를 막는 곳은 derive 의 보존 단위 서로소 검사뿐; 값·설계는 그 판 계약에서 — 계획 점검 2차 C3), 갈래별 혼합(`experiments.arm_changes`), replay 채널·장르 상한, epoch 상한(config `cpt.epochs_max`), 관련성 등급 거름(admrul A 만 — config `screening.admrul.cpt_tiers`; 판 1 입력은 등급이 `U` 라 거름을 켤 수 없음 — types `labels.relevance_tier` 주석), 문서 길이 상한·긴 문서 비율, 2차 의미 오염 검사(K6), packing·`packed_parquet`, `mixed_*`(SFT·RL), `mix longctx`, 시점 분리 보존분의 1-hop 역링크 제거 |

## 2. 입력과 출력

| 소비(역할: 타입) | 산출(역할: 타입) |
|---|---|
| `corpus`: clean_text_jsonl, **여럿**(S2), action `train`, carries · `derived`: training_jsonl, 여럿, 선택, action `train`, carries · `registry`: id_registry(제어) · `blocklist`: blocklist(제어) · `tokenizer`: tokenizer_line(제어) | `binidx`: binidx. manifest `tokenizer_line` = tokenizer 의 line. parents = 모든 입력(제어는 carries_rights = false) |

- 입력 corpus·derived 의 registry 가 이 실행의 registry 와 같고(precheck `inputs.registry_same`), blocklist 의 parents 에도 같은 registry(같은 보존 판).

## 3. 규칙(판 1)

1. **문서 거름**(corpus): `labels.exclude_reason ≠ null` → `dropped.excluded_upstream` · `metadata.doc_role`(없으면 corpus) ∉ `doc_roles_allowed` → `dropped.doc_role` · 문서 id 가 registry 의 `exclude_doc` 단위 → `dropped.exclude_doc`. **항목 단위(`exclude_item`)의 문서는 넣음**(D2-0125 keep_in_cpt).
2. **과제 평문화**(derived): `messages` 의 content 를 차례로 `\n` 으로 이은 글(역할 표지·특수 토큰 없음 — 설계 §6.4 `plain_render`, 렌더 판 `plain-1`). doc_role 은 corpus(판 1 과제는 corpus 문서에서만 나옴 — 다르면 `binidx.doc_role_allowed` 규칙대로 물려받음).
3. **차단목록 대조**(derived): 레코드 `meta.qa` 의 질문·정답으로 `norm-1`(pbench.md §4.3 사본) 열쇠 `question`·`question_answer` 를 만들어 blocklist 파생 층과 대조 — 적중하면 넣지 않고 `dropped.blocklist` 와 `mix.blocklist_dropped` 에 셈(조용히 넣지 않음). 다 넣은 뒤 산출물의 학습 레코드 전부를 다시 대조한 **남은** 적중 수 `mix.blocklist_residual` 은 0 이어야 함(types `binidx.exclusions_applied` — cpt 가 읽는 값은 이것). 레코드의 (source_doc_id, unit_key) 가 registry 단위면 `dropped.registered_unit`(derive 가 이미 막았어야 함 — 0 이 아니면 경고 measure, VL-03).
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

`mix.datasets{<이름>: {docs, tokens, chars, weight}}` · `mix.tokens_total` · `mix.tokens_per_char{<이름>: x}` · `mix.blocklist_dropped`(뺀 수) · `mix.blocklist_residual`(남은 적중 — 0) · `mix.exclusions{exclude_doc, registered_unit}` · `mix.ledger`(단위 둘 — 문서: `in = out + Σ dropped{excluded_upstream, doc_role, exclude_doc, blocklist, registered_unit}`, 토큰: `out` 만, 「계획·적격·실현」 토큰은 뒤로) · 공통 §A3 넷.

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
