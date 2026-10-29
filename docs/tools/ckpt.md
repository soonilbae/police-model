# ckpt — 체크포인트 가져오기(`import`) — 계약 판 1(세로 한 줄 최소 몫: 무작위 초기화만)

> 설계 [`architecture.md`](../design/architecture.md) §4(ckpt 행)·§6.4(tokenizer_line·chat_line)·§9.x(모델은 config 등록부에서, D2-0127)·§11, 결정 D2-0045(tokenizer_line 이식)·D2-0127·D2-0171(GPU 이 과제 전용)·D2-0177 ②⑧. 공통 규약 [`docs/design/vertical-slice.md`](../design/vertical-slice.md)(「공통 §A…」).
>
> **왜 지금 있나**: cpt 의 `init` 입력 타입이 `checkpoint_hf` 이고, mix·cpt·eval 이 같은 값을 써야 하는 `tokenizer_line` 의 생산자가 ckpt import 입니다(설계 §6.4). 이 기계에는 작은 공개 가중치가 없으므로(HF 캐시: Qwen3.5-9B·Qwen3.8-27B·gemma-4-31B — 조율자 확인 ㉢, 디렉터리는 ㉠ 2026-10-23) 판 1 은 **무작위 초기화 tiny 모델**만 만들고, 토크나이저는 기존 스냅숏의 **토크나이저 파일만** 읽습니다(가중치·모델 config 를 읽지 않음, 내려받지 않음).
>
> **정본의 갈래**: `tools/ckpt/tool.toml`(구현됨 — 처음 초안은 §7), types.toml `checkpoint_hf`·`tokenizer_line`. 값은 config `base_model.models.tiny-wiring`(배선용 tiny 값). **상태(2026-10-23 계약 되돌림 3회차 뒤)**: 계약 판 1 — **구현됨**(`tools/ckpt/`, 이 문서 끝의 구현 절), 합성 fixture 시험 `tests/vslice/`, 실제 원천 표본 실행(파일럿) 전 — GPU 단계 환경 준비(vertical-slice §A2.1) 뒤. 바뀐 결정은 `docs/design/vertical-slice.md` §A12.1·§A12.2.

## 1. 하는 일 — 판 1 과 뒤로

| 판 1(지금) | 뒤로(설계의 나머지) |
|---|---|
| 등록부 항목(`kind = random_init`) 하나로 ① 토크나이저 파일을 HF 캐시(오프라인, repo·revision 고정)에서 복사하고 `tokenizer-audit.json`·tokenizer_line 계산 ② 등록된 구조 이름(`arch = qwen3`)과 크기(`dims`)로 CPU 에서 시드 무작위 초기화 → safetensors | 사전학습 가중치 가져오기(`kind` 가 base·instruct — revision 고정 필수, 모델 원천의 권리 자리가 먼저), chat_line, fertility 측정, model_family 를 HF config 에서 결정적으로, `merge`(last-k 평균 등), `convert`(원래 형식↔HF, logits 대조), 번들 manifest 해시 대조(`pmodel check`) |

## 2. 입력과 출력

- 소비: 없음(입력 산출물 없음 — 파라미터 `model` 이 config 등록부 항목).
- 산출: `tokenizer`: tokenizer_line · `checkpoint`: checkpoint_hf(parents = 같은 실행의 tokenizer, carries_rights = false). 둘 다 provenance `derived`, rights = 행위 10개 모두 allow(공통 §A9 — 내용 없는 난수 가중치 + Apache-2.0 토크나이저 파일, `tokenizer/LICENSE` 동봉).

## 3. 규칙(판 1)

1. **토크나이저 파일 찾기**: `huggingface_hub.try_to_load_from_cache(repo, filename, revision=<고정 revision>)`(오프라인 env — spine 이 `HF_HUB_OFFLINE=1` 주입). 필수 `tokenizer.json`·`tokenizer_config.json`, 있으면 함께 `vocab.json`·`merges.txt`·`chat_template.jinja`·`special_tokens_map.json`·`LICENSE`. 캐시 위치(HF_HOME 등)는 env 이고 파라미터·산출물에 들지 않음. 찾은 파일 바이트를 `tokenizer/` 로 복사하고 sha256 을 audit `source.files` 에.
2. **audit 와 line**(설계 §6.4 — OLMo-core `nn/hf/tokenizer.py` 의 `PROBES`·`_semantics` 이식, 판 `tokline-1`): `semantics_sha256` = tokenizer.json 을 파싱해 키 정렬·공백 없는 JSON 으로 다시 쓴 바이트의 sha256 · `special_token_ids` = added_tokens 가운데 special = true 의 `{content: id}` · `eos_id` = tokenizer_config.json 의 `eos_token` 의 id(대화 끝 — `<|im_end|>`) · `doc_sep_id` = 파라미터 `model.tokenizer.doc_sep_token`(config 등록부 — Qwen 계열 `<|endoftext|>`)의 id, 어휘에 없으면 `param_invalid`(사전학습 문서 구분 — mix·cpt 가 씀, D2-0189 ⑩. 이 토크나이저에서는 pad 와 같은 토큰이지만 판 1 은 패딩을 쓰지 않음) · `probes` = 도구 상수 `PROBES_V1`(한글 문장·한자·전각 구두점·이모지·영문·숫자·혼합 — 원천 발췌 없음) 마다 `tokenizers` 로 인코딩한 id 목록의 sha256 · `line = "sha256:" + sha256(semantics_sha256 ∥ "\n" ∥ canonical_json(special_token_ids) ∥ "\n" ∥ "\n".join(probe ids_sha256))`. 인코딩 규칙은 공통 §A8.
3. **무작위 초기화**: 등록 구조 표 `ARCHS = {"qwen3": (Qwen3Config, Qwen3ForCausalLM)}`(지연 import — 공통 §A2). config = `vocab_size`(tokenizer.json 의 추가 토큰을 포함한 어휘에서 **가장 큰 id + 1** — 이 기계 Qwen3.5-9B 스냅숏으로 248,070 ㉠ 2026-10-23 `tokenizers` 0.23.2. 조율자 실측의 248,128 은 원 모델 config 의 패딩된 어휘이고 판 1 은 패딩하지 않음 — 매개변수 수·메모리 식은 이 값으로 다시 잼), `hidden_size`·`num_hidden_layers`·`num_attention_heads`·`num_key_value_heads`·`intermediate_size`·`max_position_embeddings` = `dims`, `tie_word_embeddings = true`, `eos_token_id` = eos_id. `torch.manual_seed(init_seed)` 뒤 **CPU 에서** 모델을 만들고 bf16 으로 `save_pretrained(safe_serialization=True)` → `model/`. 같은 시드·같은 판 → 같은 바이트(공통 §A6).
4. **checkpoint.json**: `{format: "hf", arch, model_family: <등록부 family>, params: <매개변수 수>, dtype: "bf16", init: {mode: "random", seed}, tokenizer_line, step: 0, tokens_seen: 0}`. tokenizer/ 와 tokenizer-audit.json 을 checkpoint 안에도 복사(types `checkpoint_hf` files).

## 4. 파라미터(계약 판 1)

`pmodel_ckpt.params:ImportParams`.

| 이름 | 꼴 | 필수·기본 | 출처 | 뜻 |
|---|---|---|---|---|
| `model` | `{repo, revision, kind, params_b, family, instruct_pair, arch, dims{hidden, layers, heads, kv_heads, intermediate, max_seq}, init_seed, tokenizer{repo, revision, doc_sep_token}}` | 필수 | config `base_model.models.tiny-wiring` | 등록부 항목 그대로(이름은 산출물 이름이 가짐). `kind` 구현 값 = `random_init`, `arch` 구현 값 = `qwen3` |
| `log_level` | enum | `info` | — | cache_ignore |

- `limit`·`sample` 없음(입력이 없어 표본의 뜻이 없음 — 공통 §A3).
- `tokenizer.revision` 이 null 이면 `param_invalid`(「revision 을 고정합니다 — 이 기계 HF 캐시의 refs/main 값」). 사전학습 가중치(뒤로)는 `revision` 이 null 이면 실행 전 거부(설계 §9.x).

## 5. precheck · postcheck

- precheck: `params.outdated` · `params.schema` · `params.implemented`(kind·arch) · `env.engine_present`(torch·transformers·safetensors·huggingface_hub·tokenizers 가 있고 판이 이미지 lock 과 같음 — 공통 §A2) · `env.offline` · `env.tokenizer_files`(1 의 필수 파일이 캐시에 그 revision 으로 있음 — 없으면 `model_files_missing`) · `output.dir_writable` · `output.by_key`.
- postcheck `tokenizer`: types `tokenizer_line` checks + `ckpt.license_present` · `ckpt.no_absolute_paths` · 공통 셋.
- postcheck `checkpoint`: types `checkpoint_hf` checks ∪ requires + `ckpt.reinit_matches`(같은 시드로 다시 만들어 가중치 sha256 같음 — 작은 모델이라 전수) · `ckpt.no_absolute_paths` · 공통 셋.

## 6. measures

`ckpt.params`(매개변수 수)·`ckpt.vocab_size`·`ckpt.embedding_share`(임베딩 매개변수 비율)·`ckpt.tokenizer_line`·`ckpt.wall_seconds`·`ckpt.peak_rss_mb`. 오류: 공통 §A5 의 해당분 + `engine_missing`·`model_files_missing`(environment — recovery 「모델 조달은 네트워크 단계에서 따로 합니다(설계 §11) — 판 1 은 이 기계 HF 캐시에 이미 있는 스냅숏만 씀」).

## 7. tool.toml 초안

```toml
[tool]
name = "ckpt"
version = "0.1.0"
contract_version = 1
determinism = "deterministic"          # CPU 시드 초기화·파일 복사만(GPU 를 쓰지 않음)
seeded = false                         # 시드는 등록부 항목의 init_seed(파라미터)
image = "pmodel/train-hf"
entry = "pmodel_ckpt.cli:main"
precheck = "pmodel_ckpt.checks:precheck"
postcheck = "pmodel_ckpt.checks:postcheck"
params_model = "pmodel_ckpt.params:ImportParams"
commands = ["import"]                  # merge·convert 는 뒤로
dev_commands = ["postcheck", "toolspec"]
network = false
cache_ignore = ["log_level"]

[run]
protocol = 1

[source]
include = ["tools/ckpt/src"]

[engines.hf]
image = "pmodel/train-hf"

[resources]
gpus = 0

[[produces]]
type = "tokenizer_line"
role = "tokenizer"
provenance_class = "derived"
parents = []
postcheck = ["tokenizer.files_present", "tokenizer.audit_shape", "tokenizer.line_recomputes", "ckpt.license_present",
             "ckpt.no_absolute_paths", "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[[produces]]
type = "checkpoint_hf"
role = "checkpoint"
provenance_class = "derived"
parents = [{ role = "tokenizer", from = "tokenizer", carries_rights = false }]
postcheck = ["checkpoint.files_present", "checkpoint.meta_shape", "checkpoint.tokenizer_line_matches", "ckpt.reinit_matches",
             "ckpt.no_absolute_paths", "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[precheck]
items = ["params.outdated", "params.schema", "params.implemented", "env.engine_present", "env.offline", "env.tokenizer_files",
         "output.dir_writable", "output.by_key"]

[measures]
names = ["ckpt.params", "ckpt.vocab_size", "ckpt.embedding_share", "ckpt.tokenizer_line", "ckpt.wall_seconds", "ckpt.peak_rss_mb"]

[errors]   # 공통 §A5 해당분 + engine_missing·model_files_missing

[smoke]
max_seconds = 30                       # smoke 는 dims 를 더 줄인 fixture 등록부(hidden 32·layers 1)와 시험용 작은 토크나이저 fixture
network = false
```

## 8. 수용 시험(CK)

| # | 시험 | 음성 대조 |
|---|---|---|
| CK-01 | fixture 토크나이저(시험용 작은 tokenizer.json — 원천 발췌 없음)와 HF 캐시 꼴의 임시 디렉터리로 두 산출물이 나오고 tokenizer_line 이 셋(manifest·audit·checkpoint.json)에서 같음 | audit 의 line 을 바꾼 산출물 → `tokenizer.line_recomputes` 실패 |
| CK-02 | 같은 등록부 두 번 → 두 산출물 content_id 같음, init_seed 를 바꾸면 checkpoint 만 달라짐 — 그래서 **tokenizer 산출물의 resolved_config 본문 params 는 `model.tokenizer` 만**(그 산출물 내용이 기대는 값만 — 같은 실행의 두 산출물이 서로 다른 본문을 가짐). tokenizer 산출물을 다시 만드는 길은 checkpoint 산출물의 resolved_config(둘을 함께 다시 냄)이고, 그 안내는 tokenizer 산출물 `logs/run_context.json` 의 `re_run` 에 적음 — resolved_config 머리 줄은 manifest.py 공용 형식이라 바꾸지 않음(D2-0189 ①, 자리 추인 D2-0194 ⑧) | — |
| CK-03 | `kind = base`(사전학습) → `param_value_not_implemented`, `tokenizer.revision = null` → `param_invalid` | — |
| CK-04 | 캐시에 파일이 없음 → `model_files_missing`, 네트워크 접근 시도 없음(pytest-socket) | — |
| CK-05 | workspace 환경(torch 없음)에서 `cli`·`checks`·`params` import 가 됨(계약 시험), 엔진 없이 실행 → `engine_missing` | 엔진 모듈을 모듈 최상위에서 import 하게 바꾼 사본 → 계약 시험 `test_declared_entrypoints_importable` 실패 |

## 9. 선행 연구 비교 · 구현 지시

- 선행: OLMo-core 의 tokenizer export audit(그대로 이식 — D2-0045), HF `from_config` 무작위 초기화(배선 시험의 흔한 관행). 주장 없음(배선용).
- 구현(tool-builder): 자리 `tools/ckpt/`, 이미지 train-hf(인터프리터 = spine 요구 S3), workspace 멤버(의존 pydantic·zstandard 만 — 공통 §A2). 엔진 import 는 `engines/hf.py` 함수 안. v1 선독 `dsm/tools/b0_fertility.py`(fertility — 뒤로 몫, 읽기만).
- **모델 원천의 권리 자리**: 판 2(§11, D2-0244) — 등록부 항목의 선택 키 `actions`(행위 10). 없으면 evaluate·store 만 allow.

## 10. 구현 기록(판 1 — 2026-10-23, 게시판 27번 구현 C)

> 계약 본문(§1~§9)은 바꾸지 않았습니다. 아래는 설계 범위 안의 구현 결정과 실측입니다.

- **자리**: `tools/ckpt/`(src·tool.toml·tests). 모듈: `cli`·`params`·`checks`·`errors`·`meaning`·`toolspec`·`runtime`(공통 실행 사본)·`tokline`(줄 계산)·`engines/hf`(torch·transformers 는 함수 안 import)·`_vendor/{manifest,keyindex}`.
- **tokenizer_line 판 `tokline-1` 의 정확한 정의**(cpt·eval·mix 가 사본을 둘 때 그대로 따름): semantics_sha256 = tokenizer.json 값을 `json.dumps(sort_keys=True, separators=(",", ":"), ensure_ascii=False)` 로 쓴 UTF-8 바이트의 sha256 · ids_sha256 = probe 인코딩 id 목록을 같은 canonical JSON(`[1,2,3]`)으로 쓴 바이트의 sha256 · line = `"sha256:" + sha256(semantics ∥ "\n" ∥ canonical(special_token_ids) ∥ "\n" ∥ "\n".join(ids_sha256))`. probe 문자열 7개는 `pmodel_ckpt.tokline.PROBES_V1`.
- **설계 범위 안의 결정**: ① `head_dim = hidden ÷ heads`(transformers Qwen3Config 기본 128 을 쓰지 않음 — 나눠떨어지지 않으면 `param_invalid`) ② 주의 구현 `sdpa`(결정 조건 실측과 같은 값) ③ tokenizer 산출물의 정체성 파라미터는 `model.tokenizer` 만(구조·시드를 넣으면 시드만 바꿔도 토크나이저 산출물이 달라져 CK-02 「checkpoint 만 달라짐」을 어김) — 그 resolved_config 는 재실행용 전체 파라미터가 아님(checkpoint 산출물의 resolved_config 가 전체) ④ env.offline 은 도구 `__main__` 이 HF_HUB_OFFLINE=1 을 import 전에 강제하고 precheck 는 그 값만 확인(network = false 도구라 끄는 길을 두지 않음) ⑤ `ckpt.no_absolute_paths` 는 이 기계 경로 중 두 조각 이상(`/home/<사용자>`·저장소 루트·PMODEL_* 루트)만 봄 — 한 조각(`/tmp`)은 어휘 파일의 정상 토큰과 겹쳐 오탐(실측) ⑥ `ckpt.reinit_matches` = 같은 시드로 다시 만든 bf16 가중치의 (이름·dtype·모양·바이트) sha256 이 저장본과 같음.
- **실측 ㉠(2026-10-23, 이 기계)**: tiny-wiring 등록부(hidden 512·층 4·heads 8·kv 8·intermediate 1536) + Qwen3.5-9B 토크나이저 파일 → 매개변수 140,648,448(임베딩 0.903), 어휘 248,070, eos_id 248,046, 실행 약 18초(재초기화 대조 포함), 최대 RSS 1,716 MB. 다른 출력 루트 두 번 → 두 산출물 content_id 같음, 같은 루트 재실행 → 둘 다 재사용.
- **v1 에서 가져온 것/버린 것**: v1 `dsm/tools/b0_fertility.py`(fertility)는 뒤로 몫이라 이번에 가져온 것 없음 — 판 1 은 fertility 를 재지 않음. v1 의 「모델 경로·리비전을 코드가 고름」은 버림(등록부 파라미터만).
- **2회차(2026-10-23, D2-0189 ①⑩)**: 파라미터 `model.tokenizer.doc_sep_token`(필수) → audit `doc_sep_id`(어휘에 없으면 `param_invalid`) — tokline.py 확정 09:27 UTC(sha256 69e565ec2dd6…, cpt·eval 사본과 바이트 같음; line 계산은 그대로). tiny-wiring 실측: `<|endoftext|>` = 248,044, eos(`<|im_end|>`) = 248,046. tokenizer 산출물의 「다시 만들기」 안내는 `logs/run_context.json` 의 `re_run`(「같은 실행의 checkpoint 산출물의 resolved_config 로」). resolved_config.yaml 머리의 re-run 줄은 spine `manifest.py` 가 본문 tool·command 로 고정 렌더하고 다른 줄을 거부하므로(바이트 불변 사본) 도구가 바꾸지 못함 — 계약 질문으로 올림. `tools/ckpt/README.md`.
- **3회차(2026-10-23, D2-0194 ①⑤⑦)**: `engine_missing` = §A2.1 문안(확인 의존 목록에 zstandard 포함 — ckpt 자체는 zstandard 를 쓰지 않아 검사하지 않음), `param_value_not_implemented` = §A5 꼴, `--precheck-only` 실패 → `<run_dir>/precheck.json`. 환경 준비 스크립트 `scripts/setup/train_hf_env.sh`(cpt.md §12 3회차).

## 11. 판 2 계약 — 공개 기반·Instruct 들여오기 (H4, D2-0244)

> 판 1(§1~§10) 행동은 그대로입니다. 이 절이 판 2에서 더하는 것입니다. 구현은 tool-builder. 도구 판 `0.2.0`, `contract_version` 2. `tool.toml` 의 `[parameters]` 는 구현이 `toolspec --write` 로 맞춥니다(지금 파일은 판 1 구현 값 — 코드를 올리기 전에 바꾸지 않음).

### 11.1 더하는 일

| 판 1 | 판 2 |
|---|---|
| `kind = random_init` 만. 가중치는 시드 난수. `chat_line` 없음. fertility 없음 | `kind = random_init \| base \| instruct`. `base`·`instruct` 는 HF 캐시에 있는 가중치·config 를 **복사만**(내려받지 않음, `network = false`). Instruct 는 `chat_line` 도 냄. fertility 는 파라미터 |

- **`base`·`instruct`**: 필수 `model.repo`·`model.revision`(null 이면 `param_invalid`). 캐시에서 `model/*.safetensors`·`config.json`·토크나이저 파일을 찾아 `model/`·`tokenizer/` 로 복사. `checkpoint.json.init = {mode: pretrained, repo, revision}`. `model_family` 는 HF `config.json` 에서 결정적으로(등록부 `family` 와 다르면 `param_invalid` — 등록부를 고침). `ckpt.reinit_matches` 는 `random_init` 에만(사전학습 가중치를 다시 만들지 않음).
- **`instruct`**: 위 + `chat_line` 산출(역할 `chat`). 템플릿 = 캐시의 `chat_template.jinja` 또는 `tokenizer_config.json` 의 `chat_template`. 없으면 `param_invalid`. 계산은 types `chat_line` 주석. `base`·`random_init` 은 이 역할이 없음(`[[produces]] commands` 또는 kind 조건 — 구현이 tool.toml 에 적음).
- **`fertility`**: enum `skip` · `probes` · `full`, 기본 `skip`. `skip` = 안 잼(판 1 과 같음). `probes` = tokenizer_line 의 probe 7개 길이만 measure `ckpt.fertility_probes`. `full` = 본문 표본 BPB 용 전수 — GPU 예산표 확정 전에만, 기본 경로 아님. 값은 cache_ignore 가 아님(`probes`/`full` 이 content 에 들 수 있게 measure 만).
- **권리**: 등록부 항목의 선택 키 `actions`(sources.toml 과 같은 행위 10). 없으면 evaluate·store 만 allow, 나머지 deny. 학습에 쓰려면 등록부에 `train: allow` 를 적음. LICENSE 파일이 캐시에 있으면 `tokenizer/LICENSE` 로 복사(판 1 과 같음).
- **merge·convert 명령은 여전히 없음.**

### 11.2 수용 시험(CK 판 2)

| # | 시험 | 음성 대조 |
|---|---|---|
| CK-06 | fixture 작은 HF 스냅숏(`kind = base`, 캐시 꼴) → checkpoint_hf + tokenizer_line, `init.mode = pretrained`, 네트워크 접근 0 | revision null → `param_invalid` |
| CK-07 | 같은 스냅숏 `kind = instruct` + 템플릿 → chat_line 세 값(manifest·chat-line.json·재계산) 같음 | 템플릿 없음 → `param_invalid` |
| CK-08 | `kind = random_init` 는 판 1 과 같은 content_id(판 2 기본 `fertility = skip`) | fertility 기본을 `probes` 로 바꾼 대역 → 판 1 id 와 달라 잡음 |
| CK-09 | 캐시에 가중치 없음 → `model_files_missing`, 내려받기 시도 없음 | — |

### 11.3 선행

HF `snapshot_download` 를 실행 경로에 두지 않음(원칙 7 — 조달은 네트워크 단계). 가중치 정체는 revision + 파일 sha256(audit `source.files`).
