# ckpt — 체크포인트 가져오기(`import`) — 계약 판 1(세로 한 줄 최소 몫: 무작위 초기화만)

> 설계 [`architecture.md`](../design/architecture.md) §4(ckpt 행)·§6.4(tokenizer_line·chat_line)·§9.x(모델은 config 등록부에서, D2-0127)·§11, 결정 D2-0045(tokenizer_line 이식)·D2-0127·D2-0171(GPU 이 과제 전용)·D2-0177 ②⑧. 공통 규약 [`docs/design/vertical-slice.md`](../design/vertical-slice.md)(「공통 §A…」).
>
> **왜 지금 있나**: cpt 의 `init` 입력 타입이 `checkpoint_hf` 이고, mix·cpt·eval 이 같은 값을 써야 하는 `tokenizer_line` 의 생산자가 ckpt import 입니다(설계 §6.4). 이 기계에는 작은 공개 가중치가 없으므로(HF 캐시: Qwen3.5-9B·Qwen3.8-27B·gemma-4-31B — 조율자 확인 ㉢, 디렉터리는 ㉠ 2026-10-23) 판 1 은 **무작위 초기화 tiny 모델**만 만들고, 토크나이저는 기존 스냅숏의 **토크나이저 파일만** 읽습니다(가중치·모델 config 를 읽지 않음, 내려받지 않음).
>
> **정본의 갈래**: `tools/ckpt/tool.toml`(구현됨 — 처음 초안은 §7), types.toml `checkpoint_hf`·`tokenizer_line`. 값은 config `base_model.models.tiny-wiring`(배선용 tiny 값). **상태(2026-10-23 계약 되돌림 3회차 뒤)**: 계약 판 1 — **구현됨**(`tools/ckpt/`, 이 문서 끝의 구현 절), 합성 fixture 시험 `tests/vslice/`, 실제 원천 표본 실행(파일럿) 전 — GPU 단계 환경 준비(vertical-slice §A2.1) 뒤. 바뀐 결정은 `docs/design/vertical-slice.md` §A12.1·§A12.2.
>
> **구현 상태(2026-11-06)**: 판 2·3 합침 — `fetch`·`import`(base·instruct 포함)·`gate` 구현됨, 도구 판 0.2.0·`contract_version` 2. 구현 기록·계약과 다른 곳·v1 에서 가져온 것/버린 것은 **§14**.

## 1. 하는 일 — 판 1 과 뒤로

| 판 1(지금) | 뒤로(설계의 나머지) |
|---|---|
| 등록부 항목(`kind = random_init`) 하나로 ① 토크나이저 파일을 HF 캐시(오프라인, repo·revision 고정)에서 복사하고 `tokenizer-audit.json`·tokenizer_line 계산 ② 등록된 구조 이름(`arch = qwen3`)과 크기(`dims`)로 CPU 에서 시드 무작위 초기화 → safetensors | 사전학습 가중치 가져오기(`kind` 가 base·instruct — revision 고정 필수, 모델 원천의 권리 자리가 먼저), chat_line(구현은 뒤로 — §14.2 5), fertility 측정, `merge`(last-k 평균 등), `convert`(원래 형식↔HF, logits 대조), 번들 manifest 해시 대조(`pmodel check`) |

## 2. 입력과 출력

- 소비: 없음(입력 산출물 없음 — 파라미터 `model` 이 config 등록부 항목).
- 산출: `tokenizer`: tokenizer_line · `checkpoint`: checkpoint_hf(parents = 같은 실행의 tokenizer, carries_rights = false). 둘 다 provenance `derived`, rights = 행위 10개 모두 allow(공통 §A9 — 내용 없는 난수 가중치 + Apache-2.0 토크나이저 파일, `tokenizer/LICENSE` 동봉).

## 3. 규칙(판 1)

1. **토크나이저 파일 찾기**: `huggingface_hub.try_to_load_from_cache(repo, filename, revision=<고정 revision>)`(오프라인 env — spine 이 `HF_HUB_OFFLINE=1` 주입). 필수 `tokenizer.json`·`tokenizer_config.json`, 있으면 함께 `vocab.json`·`merges.txt`·`chat_template.jinja`·`special_tokens_map.json`·`LICENSE`. 캐시 위치(HF_HOME 등)는 env 이고 파라미터·산출물에 들지 않음. 찾은 파일 바이트를 `tokenizer/` 로 복사하고 sha256 을 audit `source.files` 에.
2. **audit 와 line**(설계 §6.4 — OLMo-core `nn/hf/tokenizer.py` 의 `PROBES`·`_semantics` 이식, 판 `tokline-1`): `semantics_sha256` = tokenizer.json 을 파싱해 키 정렬·공백 없는 JSON 으로 다시 쓴 바이트의 sha256 · `special_token_ids` = added_tokens 가운데 special = true 의 `{content: id}` · `eos_id` = tokenizer_config.json 의 `eos_token` 의 id(대화 끝 — `<|im_end|>`) · `doc_sep_id` = 파라미터 `model.tokenizer.doc_sep_token`(config 등록부 — Qwen 계열 `<|endoftext|>`)의 id, 어휘에 없으면 `param_invalid`(사전학습 문서 구분 — mix·cpt 가 씀, D2-0189 ⑩. 이 토크나이저에서는 pad 와 같은 토큰이지만 판 1 은 패딩을 쓰지 않음) · `probes` = 도구 상수 `PROBES_V1`(한글 문장·한자·전각 구두점·이모지·영문·숫자·혼합 — 원천 발췌 없음) 마다 `tokenizers` 로 인코딩한 id 목록의 sha256 · `line = "sha256:" + sha256(semantics_sha256 ∥ "\n" ∥ canonical_json(special_token_ids) ∥ "\n" ∥ "\n".join(probe ids_sha256))`. 인코딩 규칙은 공통 §A8.
3. **무작위 초기화**: 등록 구조 표 `ARCHS = {"qwen3": (Qwen3Config, Qwen3ForCausalLM)}`(지연 import — 공통 §A2. 「구조 하나」는 판 1 의 구현 범위이지 설계 가정이 아님 — 등록부가 선언한 구조를 어댑터로 받는 설계는 §12, D2-0383 ②). config = `vocab_size`(tokenizer.json 의 추가 토큰을 포함한 어휘에서 **가장 큰 id + 1** — 이 기계 Qwen3.5-9B 스냅숏으로 248,070 ㉠ 2026-10-23 `tokenizers` 0.23.2. 조율자 실측의 248,128 은 원 모델 config 의 패딩된 어휘이고 판 1 은 패딩하지 않음 — 매개변수 수·메모리 식은 이 값으로 다시 잼), `hidden_size`·`num_hidden_layers`·`num_attention_heads`·`num_key_value_heads`·`intermediate_size`·`max_position_embeddings` = `dims`, `tie_word_embeddings = true`, `eos_token_id` = eos_id. `torch.manual_seed(init_seed)` 뒤 **CPU 에서** 모델을 만들고 bf16 으로 `save_pretrained(safe_serialization=True)` → `model/`. 같은 시드·같은 판 → 같은 바이트(공통 §A6).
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

- **`base`·`instruct`**: 필수 `model.repo`·`model.revision`(null 이면 `param_invalid`). 캐시에서 `model/*.safetensors`·`config.json`·토크나이저 파일을 찾아 `model/`·`tokenizer/` 로 복사. `checkpoint.json.init = {mode: pretrained, repo, revision}`. `model_family` 는 **등록부 `family` 를 그대로**(D2-0398 — 학습 후보·주 모델의 필수 선언이고, 비면 어댑터 이름으로 채우지 않고 `model_declaration_missing`. HF `config.json` 에서 계열을 결정해 대조하는 일은 계열 이름 분기를 요구하므로 하지 않음 — CK-18, §14.2 6). `ckpt.reinit_matches` 는 `random_init` 에만(사전학습 가중치를 다시 만들지 않음).
- **`instruct`**: 위 + `chat_line` 산출(역할 `chat`). 템플릿 = 캐시의 `chat_template.jinja` 또는 `tokenizer_config.json` 의 `chat_template`. 없으면 `param_invalid`. 계산은 types `chat_line` 주석. `base`·`random_init` 은 이 역할이 없음(`[[produces]] commands` 또는 kind 조건 — 구현이 tool.toml 에 적음). **구현은 뒤로**(2026-11-06 판 2·3 합침 — §14.2 5): `chat` 산출 역할은 아직 없고, 시작 조건은 둘 다 ① spine 의 선택 산출 조건(`[[produces]]` `optional` + `when`)이 등록부 선언(`chat_template = from_tokenizer`)으로 갈리는 산출을 선언할 수 있을 것 ② `chat_line` 을 읽는 하류(eval 2판 — D2-0389 로 뒤)가 생길 것. 그때까지는 선언 확인(`chat_template_missing`)과 checkpoint.json `declaration` 에 싣는 일까지만 합니다.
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

## 12. 다음 계약 판 안건 — 등록부가 선언한 구조를 어댑터로, 반입 왕복 관문 (사람 결정 D2-0383 ② · D2-0384 설계 방향 10, 계약 문안만 — 구현 없음)

> **2026-11-06 구체화**: 이 절의 안건을 구현 가능한 계약 문안으로 옮긴 것이 **§13**(D2-0389 ①·D2-0390 — v1 재사용 점검 반영). 겹치는 곳은 §13 이 이깁니다 — 특히 ③ 순전파·④ 왕복은 eval 이 아니라 ckpt import 가 하고(eval 은 D2-0389 로 뒤로), 칸 ⑤⑥ 은 새 명령 `ckpt gate` 가 합니다.
>
> 판 1(§1~§10)·판 2(§11 — 아직 구현 전) 행동은 그대로입니다. 판 번호는 구현 회차가 정함(§11 과 함께 구현하면 판 2 에 합침, 따로면 판 3). 이 절은 **설계 수정**이고 구현 항목만 적습니다(코드·tool.toml·types.toml 은 구현 회차에 함께 — 지금 바꾸지 않음). 겹치는 곳은 이 절이 이깁니다.

### 12.1 무엇이 바뀌나 — 「qwen3 하나」에서 「등록부가 선언한 구조」로

| 지금(판 1·2) | 바뀐 설계 |
|---|---|
| 구조 표 `ARCHS = {"qwen3": …}` 하나(§3 ③). 다른 구조는 받을 길이 없음 | **등록부 `base_model.models.<이름>.arch` 가 구조 이름을 선언**하고, ckpt 는 그 이름으로 **구조 어댑터 표**에서 어댑터를 고름. 어댑터는 도구 안의 등록 항목(코드 참조가 아니라 등록 이름 — 설계 §6.6)이고, 계열(qwen·gemma 등) 이름으로 코드가 분기하지 않음 |
| 채팅 틀은 캐시 파일에서 찾음(§11.1 `instruct`) | 등록부 `chat_template`(from_tokenizer · none)이 **어디서 읽을지**를 정함. ckpt 는 그 선언대로 틀을 찾아 chat_line 을 내고, 선언은 from_tokenizer 인데 토크나이저 파일에 틀이 없으면 실행 전 거부 — 오류 `chat_template_missing`(human, 2; recovery 재료: 「`<이름>` 은 from_tokenizer 로 선언됐지만 고정한 revision 의 토크나이저 파일에 채팅 틀이 없습니다. 틀 없이 재려면 none 으로 고칩니다(base 모델), 지시 모델이면 revision 을 확인합니다」). `chat_template` 의 뜻은 「이 체크포인트를 어떤 렌더로 재는지」(모델 성격이 아님 — base 는 틀이 있어도 none) |
| 생각 모드·공개일·라이선스는 ckpt 와 무관 | 등록부 `thinking`·`released`·`license` 선언을 **checkpoint.json 에 그대로 실어 하류(cpt·sft·eval)로 넘김** — eval 의 렌더(eval.md §14.1)와 시점 분리(pbench.md §18.3)가 config 를 다시 읽지 않고 체크포인트에서 읽게. cpt 가 낸 체크포인트는 init 의 선언을 그대로 이어받음. **sft 만 예외** — 지시 학습에 쓴 틀로 재야 하므로 `chat_template` 을 from_tokenizer 로 바꿔 싣고(그 틀의 해시를 chat_line 으로), 나머지(arch·thinking·released·license)는 그대로 |

- **어댑터가 하는 일**(구조마다 하나): ① HF `config.json` 의 구조 표지와 등록부 `arch` 가 맞는지 확인 ② **텍스트 몸통 꺼내기** — 이미지·음성 인코더, 다중 토큰 예측 층 같은 텍스트 학습에 쓰지 않는 부분을 어떻게 다룰지(떼어 낼지·그대로 둘지)를 어댑터가 정하고 떼어 낸 텐서 이름 목록·매개변수 수를 audit 에 남김(조사 B §0 ⑧ — 다중모달 체크포인트가 후보에 있음) ③ 순전파·저장·다시 적재에 쓸 모델 클래스 ④ 매개변수 수 셈(전체·텍스트 몸통 — 메모리 관문 계산용, **상한 판정이 아님**).
- **선언 빠짐은 가장 이른 도구에서**: ckpt import 의 precheck `model.declared_for_use` 가 용도별 필수 항목(config 등록부 머리 주석의 표 — 학습 후보·주 모델 = repo·revision·**family**·arch·chat_template·thinking·released·license, 여기에 **문서 구분 토큰 `tokenizer.doc_sep_token`**(학습 후보·주 모델(용도 없음 포함 — 기준점은 kind 와 무관하게 면제, D2-0407)일 때 — D2-0189 ⑩, D2-0398) · 기준점 chat_template·thinking·released(kind = base 인 기준점은 문서 구분 토큰도) · 배선용 arch)을 보고, 빈 항목을 **모두 한 번에** 알리고 거부 — 오류 `model_declaration_missing`(human, 2; eval.md §14.1 과 같은 이름 — eval 쪽은 안전망). recovery 재료: 「`<이름>` 의 등록부 선언에서 빈 항목: `<항목 목록>`. config `base_model.models.<이름>` 에 적습니다 — 항목마다 확인할 곳은 그 절 머리 주석에 있습니다」. 학습을 마친 뒤 평가에서 처음 걸리는 일이 없게(CPT·SFT 를 다시 하지 않도록).
- **지원하지 않는 구조**: 등록부 `arch` 가 null 이거나 어댑터 표에 없는 이름이면 **실행 전 거부** — 새 오류 이름 `arch_not_supported`(human, 끝 코드 2). recovery 문안 재료: 「등록부 `base_model.models.<이름>.arch` 의 값 `<값>` 은 이 도구가 받는 구조가 아닙니다. 받는 구조: `<어댑터 표 이름 목록>`. 다른 후보를 고르거나, 이 구조의 어댑터를 더하는 개발 안건으로 올립니다」. `arch` 가 null 이면 「`arch` 를 적습니다 — 모델 카드·config.json 의 구조 이름을 확인」.
- **크기 상한 없음**(D2-0383 ①): ckpt 는 매개변수 수로 거부하지 않습니다. 학습할 수 있는지는 학습 도구(cpt·sft)의 메모리 사전 검사가 **그때의 config 장비 값**(`compute.gpus`·`gpu_memory_gb`·`train_memory_headroom_share` — 학습 장비 값, 인프라를 바꾸면 이 키만 고침: D2-0429, `docs/tools/cpt.md` §14)으로 판단하고, 후보 선별에서는 아래 왕복 관문의 한 칸으로 미리 계산해 보고합니다.

### 12.2 반입 왕복 시험 — 후보 관문의 첫 칸(D2-0384 B4 · 설계 방향 10)

screen 은 점수보다 **관문**을 먼저 봅니다. 후보(config `base_model.candidates` 의 이름)마다 아래를 차례로 하고, 하나라도 실패하면 그 후보는 **이유와 함께 탈락**(점수를 재지 않음). 결과는 후보마다 한 줄(`{name, step, ok, reason}`)로 screen 보고에 실립니다.

| 칸 | 무엇을 | 실패 이유(예) |
|---|---|---|
| ① 선언 | 등록부 선언 항목(`repo`·`revision`·`arch`·`chat_template`·`thinking`·`released`·`license`)이 다 적혔나 | `model_declaration_missing` — 빈 항목을 모두 보이고 적을 곳(config `base_model.models.<이름>`)·확인할 곳(그 절 머리 주석)을 알림 |
| ② 반입 | `ckpt import`(`kind = base`)가 어댑터로 텍스트 몸통을 꺼내 checkpoint_hf 를 냄 | `arch_not_supported` · `model_files_missing` |
| ③ 순전파 | ~~eval 이~~ → **ckpt import 가**(§13.3 — eval 은 D2-0389 로 뒤로) 고정 확인 문장 몇 개의 로그 확률을 냄 | 「이 도구 판에서는 이 후보를 쓸 수 없습니다(평가 엔진이 이 체크포인트를 올리지 못함). 다른 후보를 고르거나 개발 안건으로 올립니다(조율자 게시판)」 — 개발자용 원인(어댑터 모델 클래스 불일치)은 로그에 |
| ④ 왕복 | 저장 → 다시 적재 → ③ 의 로그 확률이 같음(결정 조건) | ③ 과 같은 운영자 문구 — 원인(다시 적재한 값이 다름, 떼어 낸 층이 순전파에 쓰였음 등)은 로그에 |
| ⑤ 장비 | 전체 파라미터 학습 메모리 식(config `compute.external_gpu` 주석의 식 — 이 칸이 그 식의 읽는 곳)을 **지금 config 장비 값**으로 계산해 들어가나. 세는 매개변수 = **어댑터가 꺼낸 텍스트 몸통**(실제로 학습에 올리는 텐서 — 떼어 낸 시각·음성·다중 토큰 예측 층은 빼고 셈; 설계 범위 결정, 옛 사람 결정 후보 「9B 세는 법」은 D2-0383 ① 로 없어져 상한이 아닌 메모리 계산에만 씀) | 「지금 장비(`compute.gpus` × `gpu_memory_gb`)로는 전체 파라미터 학습이 들어가지 않습니다 — 학습 없이 기준점으로만 쓰려면 이름을 `base_model.candidates` 에서 `baseline.matrix` 로 옮기고, 아니면 장비 값을 바꾼 뒤 다시」 |
| ⑥ 라이선스 | 등록부 `license` 가 학습 후보로 허용되는 라이선스인가(허용 범위 = config `base_model.training_licenses` — 사람 결정 D2-0388) | 「`<라이선스>` 는 학습 후보로 허용된 라이선스가 아닙니다(허용 범위: config `base_model.training_licenses`). 학습 없이 기준점으로만 쓰려면 이름을 `base_model.candidates` 에서 `baseline.matrix` 로 옮깁니다」 |

- 관문 통과 후보만 eval 로 **우도 정확도·정답 BPB·도메인 BPB·일반 능력 여유**를 재 순위를 냅니다(짧은 CPT 탐침 없음 — D2-0384 B4). 점수 쪽 계약은 eval.md §14.6.
- 왕복 시험은 **실행 때 도구가 하는 일**입니다(개발 시점 에이전트가 손으로 하는 확인이 아님 — D2-0021). ~~어느 도구·명령이 칸 ①~⑥ 을 묶어 부르는지는 구현 회차가 정함~~ → **§13.1 이 정함**(세 단계 사슬 fetch_models → model_import → model_gate).

### 12.3 구현 항목(구현 회차 — tool-builder · spine-builder · test-engineer 몫, 지금 하지 않음)

1. `tools/ckpt`: 구조 어댑터 표(지금 `qwen3` 를 첫 항목으로 옮김) · 어댑터 접점(구조 표지 확인·텍스트 몸통 꺼내기·모델 클래스·매개변수 셈) · `arch_not_supported` 오류와 recovery · `checkpoint.json` 에 등록부 선언(`arch`·`chat_template`·`thinking`·`released`·`license`)을 싣기 · `[parameters]` 의 `model` 꼴에 선언 항목 더함(`toolspec --write`).
2. `types.toml` `chat_line`: 「kwargs 닫힌 키 = enable_thinking(bool)」(한 계열의 틀 인자 이름)을 **등록부 `thinking` 선언에서 온 키**로 일반화 — kwargs = {등록부 `off_value`(인자 이름): false}(template_kwarg 일 때) 또는 시스템 표지 문자열을 렌더 규칙 쪽에. 판 올림(chat_line 값이 바뀜). 지금 types.toml 은 손대지 않음 — spine 파일이라 정제 실행 중 캐시 열쇠에 닿을 수 있어 구현 회차에.
2-1. `types.toml` `checkpoint_hf`: checkpoint.json 키 추가는 **계약 판 올림** — 시험 오라클이 record 문자열을 파싱하므로 fixture 가 함께 바뀜(구현 회차에 한 커밋으로).
3. `tools/cpt`: init 체크포인트의 선언을 그대로 이어 싣기 — 간선 검사 하나(`checkpoint.declaration_inherited`). (이후) `tools/sft`: `chat_template` 만 from_tokenizer 로 바꿔 싣고 나머지는 이어받음(§12.1 예외). ckpt precheck `model.declared_for_use`·오류 `model_declaration_missing`·`chat_template_missing`.
4. ~~후보 관문 ①~⑥ 의 실행 자리와 보고 꼴~~ → §13.1·§13.4 가 정함(레시피 단계는 spine `each_model` 뒤 — §13.8).
5. 시험(CK 판 다음): 가짜 구조 둘(같은 꼴의 작은 fixture — 하나는 어댑터 있음, 하나는 없음)로 ② 통과·`arch_not_supported` 거부 · 텍스트 몸통 꺼내기 뒤 왕복 로그 확률 같음 · 음성 대조 = 어댑터가 떼어 낸 층을 순전파에 넣는 대역 → ④ 가 잡음 · **코드에 계열 이름 분기 없음**(도구 소스에서 `qwen`·`gemma` 같은 계열 문자열을 분기 조건으로 쓰지 않음 — 어댑터 표의 등록 이름만).
6. tiny-wiring(배선 시험)은 지금 그대로(`arch: qwen3` — 이 등록 이름이 어댑터 표의 첫 항목). 바꾸면 tiny 사슬의 run_key 가 바뀜.

### 12.4 남은 질문(사람 — 구현 전)

- ~~학습 후보로 허용하는 모델 라이선스 범위 — 열린 결정 Q2-147~~ → **닫힘: 사람 결정 D2-0388**(Apache-2.0·MIT·BSD-2/3-Clause). 값은 config `base_model.training_licenses` 한 곳(§13.4 ⑥).
- **장비 칸의 활성값 여유 몫**(**닫힘 — 사람 결정 D2-0392 ③: 0.10**; 옛: 열린 결정 후보 2026-11-06 보고): config `compute.train_memory_headroom_share`(지금 null → 칸 ⑤ 판단 불가). (가) 0.10(추천: config 주석이 이미 「9B ≈ 144GB 경계」로 본 선과 같고, 조사 B §4.4 의 꺼낸 텍스트 몸통(그 문서 직접 확인)이 그 선 안에 듦) · (나) 0 — 상태만 비교(활성값을 못 봄) · (다) 0.20 — 긴 문맥·큰 어휘에 안전하나 8~9B 후보가 2 × 80GB 장비에서 빠짐.

## 13. 반입 관문 계약 문안 — §12 구체화 (D2-0383 · D2-0384 B4 · D2-0388 · D2-0389 ① · D2-0390, 2026-11-06 — 계약 문안만, 구현 없음)

> 근거: §12(안건) · v1 재사용 점검 `docs/research/2026-11-06_p3-v1-reuse-audit.md` 영역 1·4(판정 「고쳐서」·「참고」·「불가」와 교훈 L1~L6·L13 — 이 절의 v1 출처·줄은 그 문서와 v1 원본을 읽어 확인 ㉠ 2026-11-06) · 조사 B `2026-11-06_p3-eval-harness-baseline-screen.md` §0 ⑧·§4.3·§4.4. 판 1·판 2 행동은 구현 회차 전까지 그대로이고, 겹치는 곳은 이 절이 이깁니다. **판 올림**: `import` 의 소비(영수증)·checkpoint.json 키·새 명령 둘(`fetch`·`gate`)이 바뀌므로 계약 판 3(판 2 와 한 회차에 구현하면 판 2 에 합침 — §12 머리 규칙 그대로). tool.toml·types.toml·코드·시험은 구현 회차에 한 커밋으로. v1 코드는 import 하지 않고 **복사·정리**합니다(D2-0001·0007).

### 13.1 명령 셋과 단계 사슬 — 「명령 하나」가 아니라 「세 단계 사슬」

| 단계(레시피 이름) | 명령 | 하는 일 | 네트워크 | GPU | 산출 |
|---|---|---|---|---|---|
| `fetch_models` | `ckpt fetch` | 등록부가 고정한 revision 의 파일을 HF 캐시로 내려받고 파일마다 sha256 을 영수증에 적음 | **이 단계만**(config `compute.network_stages` 에 이미 `fetch_models`) | 없음 | `receipt`: `model_receipt`(새 타입) |
| `model_import` | `ckpt import` | 칸 ① 선언 · ② 반입(어댑터로 텍스트 몸통 꺼내기) · ③ 순전파 · ④ 왕복을 하고, 통과한 것만 체크포인트로 냄 | 없음(오프라인) | 없음(CPU fp32 — 결정 조건) | `checkpoint`·`tokenizer`(·`chat`) |
| `model_gate` | `ckpt gate` | 칸 ⑤ 장비 · ⑥ 라이선스를 그때의 config 값으로 계산하고 ①~⑥ 한 줄씩을 관문 기록으로 냄 | 없음 | 없음 | `gate`: `model_gate`(새 타입) |

**사슬로 나눈 이유**(설계 범위 안의 결정): ① 네트워크는 승인한 한 단계에만 둔다(설계 §11 「항상 오프라인, 네트워크 단계만 해제」 — spine 은 단계 이름으로 오프라인 env 를 뺌) ② ⑤⑥ 은 **장비·허용 목록이 바뀌면 다시 계산**해야 하는데, 그것을 `import` 파라미터에 넣으면 장비만 바꿔도 수십 GB 복사가 다시 돎 — `gate` 는 체크포인트를 읽기만 하는 가벼운 명령이라 장비 값이 바뀌면 그 단계만 다시 돎 ③ ③④ 는 **산출물이 옳은지**(조용한 난수 적재 — v1 L1)의 확인이라 `import` 의 실행과 postcheck 에 둠(기준점 모델도 같은 확인을 받음 — 기준점이 난수로 열려도 v1 처럼 아무도 모름) ④ v1 L5 — 칸마다 결과를 남기고 다음 칸·다음 후보로 넘어감: 모델 하나 = run 하나라 한 후보의 실패가 다른 후보를 멈추지 않음.

**사람이 따라 할 명령 순서**(세 단계는 2026-11-06 레시피에 연결됨 — D2-0395, 정본은 recipe.yaml 의 단계 3 머리 주석. 연구 흐름(`flows/research.yaml`)의 단계 목록에 넣었으므로 `pmodel status`·`pmodel decide`·`pmodel show <단계>` 에 뜸. 입력이 승인되지 않은 모델이 하나라도 있으면 `--run` 없이는 단계 전체가 「막힘」이니 import·gate 는 `--run <모델 갈래 이름>` 으로 승인된 모델만 고름). 네트워크가 열린 기계를 전제로 합니다 — 폐쇄망에서 다른 기계의 캐시를 옮겨 오는 길은 이 판에 없음(§13.2 의 디스크·큰 파일 대조가 허브 목록을 씀 — 뒤로).

0. **사람 값 먼저**: config `compute.train_memory_headroom_share`(비어 있으면 ⑤ 장비 칸이 「기준 미정」으로 판단 불가 — 값 목록·추천은 그 키 주석, 열린 결정 후보 §12.4)와 `base_model.training_licenses`(D2-0388 값이 들어 있음)를 확인합니다.
1. **후보 적기 — `config.yaml` 에**: `base_model.models.<이름>` 항목에 `repo`·`revision`·`kind`·`arch`·`chat_template`·`thinking`·`released`·`license` 를 적고 이름을 `base_model.candidates` 에 둡니다. **config.local.yaml 에는 새 이름·새 칸을 적을 수 없음**(그 파일은 config.yaml 에 이미 있는 키만 덮음 — 없는 키는 `config_unknown_key` 로 거부; 지금 등록부에서 선언 칸이 다 있는 자리는 `cross-family-1` 하나). `revision` 은 HF 모델 페이지의 「Files and versions」 → 커밋 기록에서 고른 커밋의 40자리 해시(이름 `main` 이 아님). 값을 어디서 확인하는지는 config 그 절 머리 주석.
2. config.local.yaml 에 `base_model.fetch_enabled: true`(네트워크 승인 — false 면 spine 이 그 단계를 건너뛰어 사전 점검도 돌지 않음).
3. `pmodel run fetch_models --run <갈래 이름> --precheck-only`(갈래 이름 = 등록부 이름의 `.` 을 `-` 로 바꾼 것 — 예 qwen3.5-9b-base → qwen3-5-9b-base; `--run` 없이 돌리면 후보 다섯과 기준점 목록(config/eval.yaml `baseline.matrix`) 전부를 받음. 빈 선언·고정 안 된 revision·출력 자리를 **네트워크 없이** 모두 알림) → `pmodel run fetch_models --run <갈래 이름>`(받음 — 디스크 여유는 받기 전에 봄) → `pmodel show ckpt/model-receipt.<갈래 이름>` 으로 **영수증**(받은 파일 목록과 파일마다 sha256 기록 + 사람이 볼 사본 `card/README.md`·`card/LICENSE*`·`card/config.json`)을 봄 → **사람 승인**: `pmodel decide`(라이선스 파일을 보고 승인 — `decide`·`show` 는 흐름에 든 단계만 훑으므로 세 단계를 연구 흐름 목록에 넣음, D2-0395). 다 받으면 `fetch_enabled` 를 false 로 되돌림(이미 받은 영수증·승인과 4·5 에는 영향 없음 — 다시 받을 때만 다시 켬).
4. `pmodel run model_import --run <갈래 이름>` — **자동**: ③ 순전파·④ 왕복을 통과하면 게이트로 자동 승격(사람 승인 없음). 실패한 후보는 `pmodel status --stage model_import` 가 run(후보 이름)마다 이유를 보임.
5. `pmodel run model_gate --run <갈래 이름>` → `pmodel status --stage model_gate`(산출 `ckpt/model-gate.<갈래 이름>` 은 `pmodel show` 로) — 후보마다 칸 ①~⑥(§12.2 표: 선언·반입·순전파·왕복·장비·라이선스)의 통과·탈락 이유. **자동**: 모두 통과하면 승격, 판단 불가(빈 사람 값)면 `pmodel decide` 가 보임 — 값을 적고 5 만 다시. 장비 값을 바꿔도 5 만 다시. **지금은 여기까지** — 통과 후보의 순위 측정(eval)은 D2-0389 로 뒤로 미뤄져 아직 갈 단계가 없음.

**spine 에 필요했던 것(구현·연결됨 — 2026-11-06, `eachmodel.py`·D2-0395)**: 레시피 run 은 이름을 하나씩 적는 정적 목록이라(`recipe.py RUN_KEYS`; 단계 키 `variants`·`seeds` 는 선언만 있고 구현 없음), 후보를 config 에 더해도 run 이 생기지 않음 — D2-0383 ② 「모델은 config 에서 자유롭게」와 맞지 않음. **버린 길**: run 하나가 `base_model.models`·`candidates` 를 통째로 받아 도구 안에서 후보를 도는 꼴 — 한 후보의 실패가 전체를 멈추고(v1 L5), 후보 하나만 더해도 run_key 가 바뀌어 전부 다시 복사하며, 산출 역할이 고정이라 후보마다 체크포인트를 낼 수 없음. 그래서 ⓐ **등록부 이름 펼치기 = 설계 §6.6 `variants` 를 config 목록에서 만드는 장치**(새 개념이 아님 — 갈래 이름 규칙 `<name>.<variant>` 그대로): run 키 `each_model: {list: <config 목록 키>, use: candidate | baseline}` — spine 이 목록의 이름마다 갈래 하나를 만들고(run id·산출물 갈래 이름 = 이름의 `.` 을 `-` 로 바꾼 것, 바꾼 이름이 겹치면 레시피 로드 오류), 파라미터 `model` 에 `base_model.models.<이름>` 항목과 `name`·`use` 를 넣음. 한 단계 안의 여러 목록에 같은 이름이 있으면 run 하나. 펼친 단계가 다른 펼친 단계의 산출을 이름만으로 가리키면 **같은 이름의 갈래**를 읽음. ⓑ **이름 간접 참조**: 주 모델처럼 「config 키에 등록부 이름이 적힌」 자리(`base_model.primary`)에서 그 항목을 파라미터로 넣는 길(`each_model` 의 목록 하나짜리 꼴로 같은 장치). 설계 §5.0.5 ⑫.

### 13.2 `ckpt fetch` — 승인한 네트워크 단계 1회

- **파라미터**: `model`(등록부 항목 + `name`·`use` — spine 이 넣음) · `log_level`(cache_ignore). `enabled_by: base_model.fetch_enabled`(사람 승인 스위치 — 배포 값 false).
- **규칙**: ① `revision` 은 **40자리 16진 커밋 해시만**(`main` 같은 이름·null → `param_invalid`, recovery 「HF 저장소의 커밋 해시를 적습니다 — 이름은 시간이 지나면 다른 파일을 가리킴」) ② 받는 파일 = 허용 꼴만: `*.safetensors`·`model.safetensors.index.json`·`config.json`·`generation_config.json`·토크나이저 파일(§3 ① 목록)·`chat_template.jinja`·`README.md`·`LICENSE*`·`NOTICE*`. **pickle 가중치(`*.bin`·`*.pt`·`*.pth`·`*.pkl`)와 실행 코드(`*.py`)는 받지 않음** — 저장소에 safetensors 가 없으면 `weights_format_unsupported`(human, 2 — 「이 저장소의 가중치는 열 때 코드가 실행될 수 있는 형식(pickle)뿐이라 받지 않습니다. safetensors 판이 있는 다른 저장소·revision 을 고릅니다」) ③ 받은 뒤 파일마다 sha256 을 다시 세고, 큰 파일(LFS)은 허브가 알려 준 sha256 과 맞대 다르면 `download_corrupt`(environment, 끝 코드 1) ④ `config.json` 에 `auto_map`(저장소 안 코드로 모델을 짓는 꼴)이 있으면 영수증에 `custom_code: true` 를 적음 — import 가 거부(§13.3 — `trust_remote_code` 는 어디서도 켜지 않음) ⑤ 지정 revision 이 이미 캐시에 온전히 있으면 받지 않고 sha256 만 다시 셈(같은 run_key 면 spine 이 재사용 — 「1회」).
- **산출 `model_receipt`**(새 타입, 권리 내용 없음 — rights evaluate·store 만 allow): `receipt.json` = `{repo, revision, files: [{path, size, sha256, lfs_sha256}], card: {license, license_name, base_model}(README 머리 YAML 의 칸 — 없으면 null), license_files: [{path, sha256}], config: {model_type, architectures, custom_code, text_config_present}, dtype_bytes_total}` + 사람이 보는 사본 `card/README.md`·`card/LICENSE*`·`card/config.json`(작은 파일만). 가중치는 HF 캐시(env `HF_HOME`)에만 — 산출물에 복사하지 않음(import 가 복사).
- **precheck**: `params.outdated`·`params.schema`·`params.implemented` · `model.declared_for_use`(§12.1 — 빈 선언을 **모두** 알림, `model_declaration_missing`) · `model.revision_pinned` · `env.engine_present`(huggingface_hub) · `output.dir_writable`·`output.by_key` — **precheck 는 네트워크를 쓰지 않음**. 디스크 여유(허브 목록의 크기 합 × 1.1)는 실행 시작 때 내려받기 전에 봄(`insufficient_disk`, environment — 받은 것 없이 멈춤).
- **postcheck**: types `model_receipt` checks + 도구 검사 `ckpt.receipt_files_recount`(캐시의 그 revision 디렉터리에서 sha256 을 **처음부터 다시** 셈 — 실행이 적은 값을 읽지 않음, v1 L10) · `ckpt.receipt_no_pickle_no_code` · `ckpt.receipt_card_copied`(타입 사전에 없는 postcheck 이름은 `<도구>.*` 범위여야 한다는 `postcheck_coverage` 규칙 — 이름 정본은 tool.toml).
- **오류**: 위 셋 + `insufficient_disk`(environment, 2 — 받기 전에 멈춤) + `network_unavailable`(environment, 끝 코드 1 — 「네트워크 단계는 fetch_models 뿐입니다. 이 기계에서 허브에 닿는지 확인」).
- **tool.toml**: 명령별 네트워크 표기 `[commands.fetch].network = true`(다른 명령은 false) — ingest tool.toml 머리 주석이 예고한 꼴. 도구 `__main__` 이 HF_HUB_OFFLINE 을 강제하는 판 1 규칙(§10 ④)은 `fetch` 에서만 풀고, 나머지 명령은 그대로.

### 13.3 `ckpt import`(판 다음) — 텍스트 몸통·③ 순전파·④ 왕복

**소비**: `kind = base | instruct` 는 `approved_receipt: art://ckpt/<영수증>@approved`(승인한 영수증 — 소비 역할 이름은 `approved_receipt`, §14.2 ①) — precheck `model.receipt_matches` 두 갈래: ⓐ 캐시에 `snapshots/<revision>/` 디렉터리가 **정확히 그 revision 으로** 없으면 `model_files_missing`(§6 — 다른 스냅숏으로 대체하지 않음, v1 L6 `s07_screen/run.py:236-238`·`chat_vector_check.py:22-27` 의 「가장 최근 스냅숏」 대체 결함) ⓑ 디렉터리는 있는데 영수증의 파일이 빠졌거나 sha256 이 다르면 `model_files_changed`(human, 2 — 「승인한 영수증 뒤에 캐시 파일이 바뀌었거나 빠졌습니다. config.local.yaml 의 base_model.fetch_enabled 를 true 로 켜고 fetch_models 를 다시 돌려 새 영수증을 승인합니다」). 영수증 `custom_code: true` → `arch_not_supported`. `random_init`(tiny-wiring)은 지금처럼 소비 없음.

**구조 어댑터 표**(도구 안 등록 이름 → 어댑터, 설계 §6.6 「코드 참조 금지」): 어댑터 하나 = `{name, model_types, text_config_key, text_class, reference_class, rename, drop}` —

| 칸 | 뜻 |
|---|---|
| `model_types` | 받는 `config.json` 의 `model_type` 값(구조 표지). 등록부 `arch` 의 어댑터가 받는 값이 아니면 `arch_declaration_mismatch`(human, 2 — 「등록부 arch 는 `<값>` 인데 고정한 revision 의 config.json(`pmodel show fetch_models --run <이름>` 의 card/config.json)의 model_type 은 `<model_type>` 입니다. 그 구조의 어댑터가 있으면(받는 구조: `<어댑터 표 이름 목록>`) arch 를 그 이름으로 고치고, 없으면 이 도구 판에서는 쓸 수 없습니다 — 다른 후보를 고릅니다」) |
| `text_config_key` | 합성 설정(이미지-텍스트 등)에서 텍스트 설정이 있는 자리(null = 설정 전체가 텍스트) |
| `text_class` · `reference_class` | 텍스트 몸통을 올릴 클래스 · 원 스냅숏을 통째로 올릴 클래스(③-a 대조용). 엔진 모듈 안 지연 import 이름 |
| `rename` | 텐서 이름 접두 바꾸기 목록(예 `model.language_model.` → `model.`) — v1 L1 의 「접두 불일치로 키 겹침 0 → 오류 없이 난수」를 막는 자리 |
| `drop` | 떼어 낼 텐서 이름 꼴(시각·음성 인코더, 다중 토큰 예측 층 등) — 텍스트 학습에 쓰지 않는 것 |

첫 항목 `qwen3`(지금 `ARCHS` 를 옮김: model_types `["qwen3"]`, text = reference = `Qwen3ForCausalLM`, rename·drop 없음). 둘째 `qwen3_5`(§14.3 ㉠)·셋째 `gemma4_unified`(아래 — D2-0408 ③)·넷째 `gemma4`(봉인 예외 D2-0947 — §14.9)가 더해져 **지금 받는 구조는 `gemma4`·`gemma4_unified`·`qwen3`·`qwen3_5`**(`adapters.names()` — `tool.toml` 의 `implemented.arch` 와 `config.yaml` 등록부 머리 주석이 같은 목록을 가리킴). 다른 구조(선형 주의 층이 섞인 구조 등 — 조사 B §0 ⑧ 의 후보들)는 **어댑터를 더하는 개발 안건**이고, 어댑터가 없으면 `arch_not_supported`(§12.1). 코드는 계열 이름으로 분기하지 않음(v1 `tools/harness/model.py:160` 의 `model_type.startswith("gemma4")` 분기는 가져오지 않음 — 그 자리를 어댑터 표가 대신함).

**`gemma4_unified`**(D2-0408 ③ — v1 이 같은 저장소로 CPT 를 정상 수행한 구조): model_types `["gemma4_unified"]` · `text_config_key = "text_config"`(텍스트 설정 model_type `gemma4_unified_text` — `final_logit_softcapping`·층별 `layer_types`(sliding·full attention 혼합)·`per_layer_config`(full 층의 head_dim 이 다름)는 텍스트 설정이 가짐) · `text_class = Gemma4UnifiedForCausalLM` · `reference_class = Gemma4UnifiedForConditionalGeneration` · `rename = model.language_model. → model.` · `drop` = `model.vision_embedder.*`·`model.embed_vision.*`·`model.embed_audio.*`. 이 구조는 **시각·음성 인코더(타워) 없이 입력 임베더만** 붙어 있어(transformers 5.19 `Gemma4UnifiedModel` 문서·클래스 확인 ㉡) 타워 접두는 표에 적지 않음 — 있다면 「남는 키」로 ③-a·적재 보고가 잡음. 출력층은 임베딩과 **묶임**(텍스트 설정 `tie_word_embeddings` 기본 true)이라 체크포인트에 `lm_head` 가 없고 텍스트 클래스도 만들지 않음(기대 키 집합이 같은 규칙으로 맞음). 저장 이름(`vision_embedder`)과 모델 안 이름(`embed_vision`)은 transformers 의 변환표로 이어지므로 래퍼(`reference_class`)로 올릴 때 적재 보고가 0·0 이 됨. 실제 체크포인트의 텐서 이름 꼴(조율자 읽기 확인 ㉡ — 이 회차는 실제 파일을 읽지 않음): 텍스트 층 `model.language_model.layers.*` 664개·`embed_tokens`·`norm`, `model.vision_embedder.{patch_dense,patch_ln1,patch_ln2,pos_norm,pos_embedding}`·`model.embed_vision.embedding_projection`·`model.embed_audio.embedding_projection`, 모두 bf16.
- **BOS**: Gemma base 토크나이저는 문서 머리 BOS 를 기대함 — 위 「BOS 규칙(계열 무관)」이 그대로 맞음(빈 문자열의 특수 토큰 포함 인코딩 = `[BOS]` 접두 한 번, `add_bos_token` 과 대조). 시험은 BOS 를 후처리기로 붙이는 토크나이저로 접두 `[258]`·`conflict` false 확인. **패킹된 학습 시퀀스에 BOS 를 넣는 일은 import 가 아니라 mix·cpt 의 몫**(v1 `train/run.py` 주석이 같은 점을 후속으로 미룸 — 이 도구는 접두 id 만 기록). Gemma **지시** 판은 후처리기가 BOS 를 붙이지 않고 채팅 틀만 `<bos>` 를 씀 — 봉인 예외 D2-0716 ②(§14.8)로 틀 머리에서 접두를 얻음.
- **v1 함정 D-0561**(`train/run.py load_base_model`): gemma-4 래퍼 체크포인트를 텍스트 클래스·`AutoModelForCausalLM` 으로 곧바로 열면 **오류 없이** 가중치가 난수 초기화(실측 손실 13~14). 이 transformers 판(5.19)에서는 `Gemma4UnifiedForCausalLM.from_pretrained(래퍼)` 가 예외 없이 키 전부 빠짐(빠진 87·남는 97 — 시험 fixture 실측 ㉠)으로 올라오고, `AutoModelForCausalLM` 은 래퍼 클래스를 골라 줌(판마다 다름 — 이 도구는 Auto 클래스를 쓰지 않고 어댑터가 적은 이름만 씀). 막는 길 셋: ⓐ rename 으로 쓰기 전 기대 키 대조(빠진 키 → `model_roundtrip_failed`) ⓑ 적재 보고 0·0·0 ⓒ ③-a 참조 대조(래퍼 순전파 ↔ 몸통 순전파) + 기준 손실 비율. **ⓐⓑ 를 통과하는 조용한 난수 적재 대역(적재 보고를 깨끗하게 거짓말하는 클래스)도 ⓒ 가 잡음**(③-a 최대 차이 6.1 nats·손실 비율 1.004) — `tests/test_ckpt_gemma4.py`. 융합 커널이 gemma4_unified 를 몰라 조용히 무효가 되는 v1 D-0685 는 학습 쪽 문제라 ckpt 가 아니라 cpt 의 검사 몫(D2-0408 ③).
- **저장 버퍼**: 이 구조의 층마다 `layer_scalar`(매개변수가 아닌 저장 버퍼, 원소 1개)가 `state_dict` 에 있음 — 기대 키 집합·모양 대조(`checkpoint.files_present`)가 **매개변수만** 보던 것을 저장 버퍼 포함으로 고침(D2-0408 ③ 구현 회차의 발견 — qwen3·qwen3_5 에는 저장 버퍼가 없어 드러나지 않았음. 실행 쪽 `expected_keys` 는 이미 포함하고 있었고 종료 검사 쪽 `verify_hf.expected_shapes` 만 빠졌음).

**텍스트 몸통 꺼내기**(가중치를 쓰기 전, torch 없이): 스냅숏 safetensors **머리만** 읽어(앞 8바이트 = 머리 길이(리틀엔디언 u64), 그다음 JSON 머리 — v1 `tools/chat_vector_check.py:29-45` `shapes_local` 을 고쳐서: 파일 목록은 `model.safetensors.index.json` 의 `weight_map` 이 정본이고 디렉터리 glob 결과와 같아야 함 · 머리 길이 상한 검사 · `__metadata__` 건너뜀 · 모양과 함께 `dtype` 도 읽음) 텐서 이름을 **남김 ⊎ 떼어 냄** 으로 정확히 나눔 — 떼어 낸 이름은 모두 `drop` 꼴에 맞고, 남긴 이름에 `rename` 을 적용한 집합 = `text_class` 를 meta 장치로 지어 얻은 기대 키 집합(남는 키·빠진 키 0). 다르면 쓰기 전에 `model_roundtrip_failed`. 그다음 남긴 텐서만 bf16 그대로 `model/` 에 sharded safetensors 로, 텍스트 설정을 `model/config.json` 으로.

**매개변수 셈**(머리에서 — torch 없이, 상한 판정이 아님): `params_total`(스냅숏 전체) · `params_text`(남긴 텐서의 원소 수 합 — **저장 텐서** 기준: 층별 임베딩 같은 조회표 포함, 묶인 임베딩은 한 번만. 조사 v1 1-7 「메모리는 저장 매개변수를 따름」) · `params_dropped` · 묶음별(임베딩·출력층·몸통) — §13.4 ⑤ 의 입력.

**BOS 규칙(계열 무관)**: 접두 = 토크나이저로 **빈 문자열**을 특수 토큰 포함으로 인코딩한 id 목록(v1 `tools/harness/model.py:170-173` 의 규칙을 고쳐서 — 같은 파일의 계열 분기는 버림). 확인 문장 앞에 **한 번만** 붙이고 점수에서는 접두와 첫 토큰을 뺌(v1 같은 파일 `:203-211`). audit `bos: {prefix_ids, add_bos_token(토크나이저 설정 값), conflict}` — 설정은 BOS 를 붙인다는데 접두가 비었거나 그 반대면 `conflict: true`(알림 — v1 L2: 지시판 토크나이저가 BOS 를 붙이지 않은 사례). **〔D2-0716 ② — 두 단계로 넓힘, §14.8〕** 빈 문자열 인코딩이 비고 지시 모델(kind instruct·chat_template from_tokenizer)·`bos_token` 이 있는 토크나이저면 채팅 틀 머리의 BOS 연속을 접두로 하고 `bos.source = "chat_template_head"` 를 적음(그때만 — 그 밖은 위 규칙 그대로). `conflict` 는 설정 ↔ 빈 문자열 인코딩의 어긋남 그대로(틀이 붙이는 표지는 비교 밖).

**③ 순전파 · ④ 왕복**(실행과 postcheck 둘 다 — postcheck 는 실행이 적은 값을 읽지 않고 산출물과 원 스냅숏을 **다시 올려** 셈, v1 L10):
- 확인 문장 = 도구 상수 `FORWARD_PROBES_V1`(한국어 일반 문장 셋 · 영어 둘 · 숫자 섞인 서술 하나 — **원천 발췌·시험 문항 없음**, 문장당 수십 토큰). 결정 조건: CPU · fp32(저장 dtype 에서 올림) · `torch.use_deterministic_algorithms(True)` · 스레드 수 도구 상수 · 문장마다 배치 1 · 채움 없음. 메모리: 모델 fp32 크기 × 2 남짓을 차례로(동시에 올리지 않음) — precheck `env.memory`(부족하면 `insufficient_memory`, environment).
- **③-a 참조 대조**: 원 스냅숏을 `reference_class` 로 올림(적재 보고 `output_loading_info`: **빠진 키 0**, 남는 키 ⊆ `drop` 꼴) → 토큰별 로그 확률 L_ref. 꺼낸 몸통을 `text_class` 로 올림(적재 보고 **빠진 키·남는 키·모양 불일치 모두 0**) → L_text. `max|L_ref − L_text| ≤ TOL_REF`(도구 상수 — 출발값 1e-3 nats, 구현 회차가 qwen3 fixture·첫 실제 모델로 실측해 고정하고 이 절에 적음; 가중치가 틀리면 차이는 nats 단위라 갈림).
- **④ 왕복**: `model/` 을 새로 올린 L_reload 가 L_text 와 **비트까지 같음**(같은 클래스·같은 결정 조건).
- **기준 손실 범위**: 확인 문장의 토큰당 평균 음의 로그 확률(접두·첫 토큰 제외) ÷ ln(어휘 크기 = 임베딩 행 수 — 설정 이름이 아니라 텐서에서, v1 1-4) **< 0.8**(도구 상수). 난수 적재는 균일 분포 근처나 그보다 나쁨(v1 실측 ㉡ 조사 1-6: 난수 14.4·균일 12.48·정상 5.72 — 그 문서 직접 확인). `random_init` 은 이 칸·③-a 를 하지 않고 ④ 만.
  - **봉인 예외(D2-0675, 2026-11-24 사람 결정)**: 등록부 kind = `instruct` 이고 ③-a 원본 대조를 **실제로 해 통과**(최대 차이 ≤ `TOL_REF`)했으면 이 범위는 **판정에 쓰지 않고 기록만** 한다 — 지시 모델은 채팅 형식 밖 평범한 글에 손실이 높아 거짓 경보가 나고(Gemma-4-12B-it 1.510 ㉡ `output/_runs/model_import/gemma-4-12b-it/status.json` 직접 확인), 난수 적재는 ③-a 가 잡는다. 판정을 실제로 바꾼 때(손실 비율 ≥ 0.8)만 checkpoint.json `roundtrip.nll_ratio_not_gated` 에 사유 글(도구 상수)을 적음. ③-a 를 안 했거나(스냅숏 없음·무작위 초기화) 실패했거나 기반 모델이면 그대로. 자세한 것 §14.7.
- 실패 → 산출물 없음, 오류 `model_roundtrip_failed`(human, 2) — recovery: 「이 도구 판에서는 이 후보를 쓸 수 없습니다(체크포인트를 올렸을 때 원래 모델과 같은 답을 내지 못함). 다른 후보를 고르거나, 저장소 이슈로 이 구조를 올립니다 — 원인은 `<run 디렉터리>/logs` 에」(§12.2 ③ 의 「조율자 게시판」은 외부 기관에 없어 이 문구로), 개발자용 원인(빠진 키 목록 앞 20개·최대 차이·손실 비율)은 로그와 `precheck.json`/postcheck 보고에.

**checkpoint.json 더함**: `declaration: {arch, chat_template, thinking, released, license}`(§12.1) · `source: {repo, revision, receipt}`(영수증 content_id) · `text_body: {adapter, params_total, params_text, params_dropped, dropped_patterns, renamed}` · `bos`(+ 선택 칸 `source` — 봉인 예외 D2-0716 ② 로 채팅 틀 머리에서 접두를 얻은 때만, §14.8) · `roundtrip: {probes: "fwd-1", tol_ref, max_ref_diff, reload_exact, nll_ratio}`(+ 선택 칸 `nll_ratio_not_gated` — 봉인 예외 D2-0675 로 기준 손실 범위를 판정에서 뺀 때만). types `checkpoint_hf` record 키 추가 = 계약 판 올림(§12.3 2-1 — 시험 오라클이 record 문자열을 파싱).

**measures 더함**: `ckpt.params_total`·`ckpt.params_text`·`ckpt.params_dropped`·`ckpt.max_ref_diff`·`ckpt.reload_exact`·`ckpt.nll_ratio`·`ckpt.load_missing_keys`·`ckpt.load_unexpected_keys`(둘 다 0 이어야 통과 — 기록은 수로). gates.toml(구현 회차): `model_import.roundtrip`(measure `ckpt.reload_exact`, `==` true, structural, blocking) — (레시피 연결 D2-0395: 같은 단계의 토크나이저 산출에도 판정 기록이 있어야 자동 승격되므로 `model_import.tokenizer_roundtrip`(역할 tokenizer, 같은 `ckpt.reload_exact` == true, structural, blocking)을 짝으로 둠) — 통과하면 자동 승격되어(별칭 `gate_passed`) `model_gate` 가 `@gate_passed` 로 읽음(`@approved` 는 사람 승인 별칭이라 자동 사슬에 쓰지 않음 — spine.md §5.5).

### 13.4 `ckpt gate` — 칸 ⑤ 장비 · ⑥ 라이선스와 관문 기록

- **소비**: `imported_checkpoint`(위 import 산출 `@gate_passed` — 자동 승격 별칭) · `approved_receipt`(같은 이름의 영수증 `@approved` — 모델 카드 라이선스). 역할 이름은 §14.2 ①. **파라미터**(params_from_config): 평평한 키 `gpus ← compute.gpus`·`gpu_memory_gb ← compute.gpu_memory_gb`·`headroom_share ← compute.train_memory_headroom_share`(§14.2 ②) · `optimizer_memory_saving ← compute.optimizer_memory_saving` · `allowed_licenses ← base_model.training_licenses` · `model`·`use`(spine 이 넣음 — `use = candidate` 만 받음, 기준점은 이 단계를 거치지 않음).
- **칸 기록**(후보마다 `gate.json` 한 벌, 칸마다 `{cell, ok: true | false | null, reason, values}` — null = 「기준 미정·잴 수 없음」이며 실패와 구분, v1 L5): ① 선언 · ② 반입 · ③ 순전파 · ④ 왕복 은 체크포인트의 `declaration`·`text_body`·`roundtrip` 을 옮김(import 가 통과시킨 것만 여기 오므로 ok = true — 실패한 후보는 import run 의 실패 기록이 그 칸의 이유).
- **⑤ 장비**(장비 값 `gpus`·`gpu_memory_gb`·`headroom_share` 는 레시피 `model_gate` 가 config `compute` 의 **학습 장비 값**에서 받음 — H200 2장 등 후보 장비는 확정 전이라 값은 config 에서 바꿈, D2-0429·`docs/tools/cpt.md` §14. **식의 정본은 이 칸** — config `compute.external_gpu` 주석·`train_memory_headroom_share` 주석은 여기를 가리킴; 식이 판정하고 카드 한 장·옵티마이저 없는 실측으로 판정하지 않음, v1 L4 · `s07_screen/run.py:597-726` 은 판정용 불가): 학습 상태 = `params_text × 16 바이트`(16비트 가중치·기울기 2+2 + FP32 마스터 4 + Adam 두 상태 8 — `optimizer_memory_saving = none` 일 때; 다른 값이면 `param_value_not_implemented`) · 용량 = `gpus × gpu_memory_gb × (1 − headroom_share)`(단위는 config 의 GB 를 10⁹ 바이트로 — 실제 카드보다 작게 잡히는 보수 쪽). 상태 ≤ 용량 → ok. `headroom_share` 가 null → ok = null, reason 「기준 미정 — config compute.train_memory_headroom_share」. values = `{state_gb, capacity_gb, margin_gb}`. **실측은 보조**: 실측을 하는 명령(뒤로)이 생겨도 OOM 은 오류로 멈추지 않고 「측정 결과」로 기록하며(v1 L5 — 같은 OOM 을 한 곳은 기록, 다른 곳은 예외로 멈춰 앞서 잰 값을 잃음), 판정은 식이 함.
- **⑥ 라이선스**: 읽는 곳은 **체크포인트의 `declaration.license`**(반입한 그 선언 — 파라미터 `model` 은 이름·용도만 씀; 두 값이 다르면 `param_invalid` 「등록부 선언이 반입 뒤에 바뀌었습니다 — model_import 부터 다시」). 그 값(SPDX 이름 **하나** — `OR`·`AND`·`WITH` 식이면 ok = false, reason 「라이선스 식은 사람 확인 — 단일 이름으로 적거나 이 후보를 뺌」)를 대소문자 무시로 `allowed_licenses` 와 대조 · 그리고 **모델 카드와 대조**(판정자는 원천이 적어 둔 필드 먼저 — 영수증 `card.license`; 허브 표기 `apache-2.0`·`mit`·`bsd-3-clause` 는 대소문자 무시로 SPDX 와 같고, `other` 는 허용 목록 밖): 다르면 ok = false 「등록부 선언(`<값>`)과 고정한 revision 의 모델 카드(`<값>`)가 다릅니다 — 카드를 확인해 선언을 고칩니다」; 카드가 `other` 이거나 SPDX 밖 표기면 선언을 고쳐도 통과할 수 없으므로 문구를 갈라 「모델 카드의 라이선스가 허용 목록 밖입니다 — 학습 후보로 쓸 수 없습니다. 기준점으로만 쓰려면 이름을 `base_model.candidates` 에서 `baseline.matrix` 로 옮깁니다」, 카드에 칸이 없으면 선언으로 판정하고 reason 에 「카드에 라이선스 칸 없음」(알림).
- **판정**: measure `ckpt.gate_pass` = 모든 칸 ok 이면 true, 하나라도 false 면 false, false 없이 null 이 있으면 null. gates.toml(구현 회차): `model_gate.pass`(`==` true, structural, blocking) — null 은 spine 의 「미측정」(INDETERMINATE)으로 사람에게. 탈락 후보의 다음 길(운영자 문구 — §12.2 표 그대로): ⑤⑥ 실패면 「학습 없이 기준점으로만 쓰려면 이름을 `base_model.candidates` 에서 `baseline.matrix` 로 옮깁니다」.
- **measures**: `ckpt.gate_pass`·`ckpt.train_state_gb`·`ckpt.train_capacity_gb`·`ckpt.license_allowed`·`ckpt.license_card_matches`. 오류: `param_invalid`·`param_value_not_implemented`·`input_missing`. postcheck: types `model_gate` checks + `ckpt.gate_recompute`(gate.json 의 ⑤⑥ 을 체크포인트·영수증·파라미터에서 **다른 함수로 다시** 계산해 같음).

### 13.5 후보 선별(screen) 설계 — v1 영역 4 반영(D2-0390)

- **순서 = 이진 관문 먼저**(v1 s07 설계 §2 「실패하면 그 후보 경로가 통째로 사라진다」 — 참고 4-1): `model_gate` 를 통과한 후보만 순위 측정. 순위 측정(우도 정확도·정답 BPB·도메인 BPB·일반 능력 여유 — eval.md §14.6)은 eval 2판이 D2-0389 로 뒤로 갔으므로 계약은 그때. 지금 정해 두는 **측정 조건 통제**(참고 4-2 — 그 회차의 수용 시험 재료): 후보 사이 같은 최대 길이 · 잘림이 하나라도 있으면 그 과제 점수 무효(점수가 아니라 위반) · base 는 우도 형식, 지시판은 생성 형식 — 섞지 않음 · few-shot 예시 동결 · revision 고정 · 렌더는 등록부 선언대로.
- **토크나이저가 다른 후보**(참고 4-4 — v1 SP08 §6.1~6.2: 작은 어휘 쪽 id 는 큰 쪽 표에서도 유효해 **조용히** 돌아감): 후보 비교의 도메인 BPB 는 후보마다 **자기 토크나이저**로 재고 분모는 바이트, 표본은 글자 수로 자름(토큰 수로 자르지 않음). 한 후보의 토크나이저로 만든 id 를 다른 후보에 먹이는 경로를 두지 않음(tokenizer_line 간선 검사 — 설계 §6.4).
- **결과표 꼴**(참고 4-9): 후보마다 한 줄 = 관문 ①~⑥ 의 ok/이유 → 통과 후보의 점수와 묶음 bootstrap 구간 → 순위 안정성(상위 집합에 드는 비율). **사람 선정 기록이 완료 조건**(v1 L13 — 선정이 끝내 기록되지 않음): 상위 2~3 고르기는 `pmodel decide` 로 장부에 남고, `base_model.primary` 를 적는 일까지가 screen 의 끝.
- **쓰지 않음(불가)**: 짧은 전체 CPT 비교 파일럿(v1 s08 `cpt_pilot.py`·`run_arm` — D2-0384 B4, v1 비용의 대부분이고 결론에 이르지 못함) · 에이전트 대리·서빙 처리량(s07 `b4_agent_proxy`·`b5_serving` — 배포 비교층 없음 D2-0204, 실행 때 에이전트 없음 D2-0021) · chat vector 관문(s07 `b1_chatvector` — 관문 ①~⑥ 밖; 키·모양 대조 생각만 §13.3 머리 읽기로) · 생각 모드 관찰 E1~E5(기준점은 생각 끔 B1) · 카드 한 장·옵티마이저 없는 학습 가능성 실측 판정(§13.4 ⑤) · 환경 변수로 GPU 측정을 켜는 스위치(`DSM_S07_LOAD_MODELS` — v2 는 설정 파일·레시피 run) · 생성 서버에 계열 인자 이름을 박은 클라이언트(`tools/harness/generation.py:66-162` — 네트워크·외부 API, 렌더는 등록부 선언).

### 13.6 수용 시험(CK 판 다음)

| # | 시험 | 음성 대조 |
|---|---|---|
| CK-10 | fixture 캐시(가짜 HF 꼴 — 지정 revision 디렉터리 하나)와 그 캐시로 만든 **승인된 영수증 fixture**(네트워크 없음)로 import 가 그 revision 만 읽음 | 지정 revision 은 없고 다른 revision 만 있는 캐시 → `model_files_missing`(가장 최근 스냅숏으로 대체하는 대역이면 통과해 버림 → 시험이 잡음 — v1 L6) · 영수증과 sha256 이 다른 파일 하나 → `model_files_changed` |
| CK-11 | 작은 가짜 「이미지-텍스트」 구조 fixture(텍스트 텐서가 `model.language_model.*` 접두, 시각 텐서 따로)와 그 어댑터(rename·drop) → 남김 ⊎ 떼어 냄 정확, 적재 보고 0·0·0, ③-a 차이 ≤ TOL_REF, ④ 비트 같음, 손실 비율 < 0.8. **fixture 가중치는 난수가 아니라** 시험 준비에서 `FORWARD_PROBES_V1` 을 CPU 로 고정 시드·고정 걸음만큼 외우게 학습한 작은 모델(정상 적재면 손실이 낮음 — 난수 fixture 로는 정상 경우도 손실 칸에서 실패) | **rename 을 뺀 어댑터 대역** → 적재 보고의 빠진 키 ≠ 0 으로 먼저 `model_roundtrip_failed` · 같은 fixture 의 가중치를 난수로 바꾼 대역(키는 맞음) → 손실 비율 ≥ 0.8 로 잡힘(v1 L1 의 「오류 없이 난수」를 두 길로) |
| CK-12 | 떼어 낸 층을 순전파에 쓰는 대역 구조 → ③-a 차이가 커서 실패 | — (CK-11 과 짝) |
| CK-13 | 머리 읽기 매개변수 셈 = torch 로 올린 매개변수 수(fixture 셋 — 묶인 임베딩·안 묶인 출력층·조회표 층) | index.json 에 없는 shard 파일을 둔 대역 → 목록 불일치 오류 |
| CK-14 | BOS: 빈 문자열이 접두를 내는 토크나이저와 내지 않는 토크나이저 fixture — 접두 한 번, 점수에서 접두·첫 토큰 제외 | 접두를 확인 문장마다 두 번 붙이는 대역 → 기록 id 와 달라 잡힘 · 〔D2-0716 ②〕 채팅 틀 머리 접두(두 단계 규칙)의 양성·음성·규칙 끈 대역은 §14.8 |
| CK-15 | fetch: 허용 꼴만 받음 · sha256 재셈 · pickle 만 있는 저장소 → `weights_format_unsupported` · `auto_map` 있음 → 영수증 표시 후 import `arch_not_supported` · 네트워크는 fetch 명령에서만(다른 명령은 pytest-socket 으로 접근 0) | 받은 파일 하나를 바꾼 캐시 → import precheck `model_files_changed` |
| CK-16 | gate ⑤: 시험용 장비 값(gpus 2·gpu_memory_gb 80·headroom 0.10 — fixture 값이며 config 값이 아님)에서 params_text 8.0e9 → 통과, 9.5e9 → 탈락, headroom null → ok null(판단 불가) · 장비 값만 바꾸면 gate 만 다시 돌고 import run_key 는 같음 | headroom 을 import 파라미터에 넣은 대역 → import run_key 가 바뀌어 잡힘 |
| CK-17 | gate ⑥: Apache-2.0 + 카드 apache-2.0 → 통과 · LicenseRef-x → 탈락 · 선언 MIT·카드 apache-2.0 → 탈락 · `Apache-2.0 OR MIT` → 탈락(사람 확인) · 카드 칸 없음 → 선언으로 판정 + 알림 | — |
| CK-18 | 도구 소스에 계열 이름 분기 없음(§12.3 5 — `qwen`·`gemma`·`llama` 등을 분기 조건 문자열로 쓰지 않음, 어댑터 표의 등록 이름만) | 분기를 하나 넣은 사본 → 정적 시험 실패 |
| CK-19 | postcheck 독립성: 실행이 기록한 L_text·state_gb 를 일부러 틀리게 쓴 산출물 → postcheck(다시 올려 셈)가 잡음(v1 L10 — 자기 인증 금지) | — |
| CK-20(D2-0398) | 필수 선언: 학습 후보·주 모델은 `family`, 그리고 학습 후보·주 모델(용도 없음 포함 — 기준점은 kind 와 무관하게 면제, D2-0407)이면 `tokenizer.doc_sep_token` 이 비면 fetch·import 모두 `model_declaration_missing`(빈 항목 목록에 함께) · 공식 지시 모델 기준점만 문서 구분 토큰 없이 eos 로 열리고 audit `doc_sep_from = eos_token` | 같은 항목을 후보 용도로 바꾸면 eos 로 조용히 대신하지 않고 거부 · `family` 를 비우면 어댑터 이름으로 채우지 않고 거부 |

### 13.7 구현 지시 — v1 에서 가져올 것(읽기만, 복사·정리)

| v1 출처(줄) | 가져올 것 | 고칠 점 |
|---|---|---|
| `dsm/tools/chat_vector_check.py:29-45` `shapes_local` | safetensors 머리 읽기(8바이트 길이 + JSON) | 파일 목록 = index.json `weight_map`(glob 와 대조) · dtype 도 읽음 · 머리 길이 상한 · 같은 파일 `local_snapshot`(:22-27)의 최신 스냅숏 대체는 **가져오지 않음** · 원격 `shapes()`·`vocab()` 은 불가 |
| `dsm/tools/harness/model.py:170-173`·`:203-211` | BOS 접두 = 빈 문자열 인코딩, 접두·첫 토큰 점수 제외 | `:160` 계열 분기 버림 → 어댑터 표 · 후보마다 순전파를 따로 하는 구조는 쓰지 않음(확인 문장만) |
| `dsm/pipeline/stages/s07_screen/run.py:227-269` `_hf_snapshot`·`_has_weights`·`availability` | 캐시에서 스냅숏·가중치·토크나이저 유무와 「미획득」 사유 | `:236-238` 대체 제거 → 정확 일치만 · `*.bin` 을 가중치로 치지 않음 |
| `dsm/pipeline/stages/s07_screen/run.py:643-668` `_vocab_size` | 어휘 크기를 실제 임베딩 행 수로(원칙) | 규칙만 — 코드는 머리 읽기 결과에서 |
| `dsm/research/2026-10-01_gemma4_base_eligibility.md` §2.1·§3.1~3.4·§4.4 | 함정 목록(접두 불일치 → 난수, BOS, 저장 대 활성 매개변수) | 시험 CK-11·CK-14·⑤ 의 셈 기준으로만 — 수치는 옮기지 않음 |
| `dsm/tools/b0_fertility.py` | fertility(글자/토큰) | §11.1 `fertility = full` 회차에 입력을 `clean_text_jsonl` 표본으로 — 이번 범위 밖 |
| 쓰지 않음 | `s07_screen/run.py:597-726`(카드 한 장 실측 판정) · `tools/harness/generation.py:66-162`(계열 인자 하드코딩·외부 API) · `contracts/models.yaml` 의 `thinking.control`(한 계열 인자 이름) | — |

### 13.8 영향받는 선언·구현 항목(구현 회차 — 지금 하지 않음)

- `tools/ckpt`: 명령 `fetch`·`gate`, import 의 영수증 소비·어댑터 표·몸통 꺼내기·③④·BOS·measures, `[commands.fetch].network`, `[parameters]`(`toolspec --write`), 오류 `weights_format_unsupported`·`download_corrupt`·`insufficient_disk`·`network_unavailable`·`model_files_changed`·`arch_declaration_mismatch`·`model_roundtrip_failed`·`insufficient_memory`(+ §12 의 `arch_not_supported`·`model_declaration_missing`·`chat_template_missing`).
- types.toml: 새 타입 `model_receipt`·`model_gate`, `checkpoint_hf` record 키(판 올림 — fixture 함께).
- recipe.yaml: 단계 `fetch_models`·`model_import`·`model_gate` — **연결됨 2026-11-06(D2-0395)**(spine `each_model` 뒤. 기준점은 fetch·import 만, gate 는 후보만). gates.toml: `model_import.roundtrip`·`model_gate.pass` 와 짝 `model_import.tokenizer_roundtrip` — **연결됨**(폐포 검사 통과).
- spine: §13.1 ⓐⓑ(설계 §5.0.5 ⑫) · 명령별 network 표기 읽기.
- config: `base_model.training_licenses`(D2-0388 값)·`base_model.fetch_enabled`(false)·`compute.train_memory_headroom_share`(0.10 — D2-0392) — 2026-11-06 자리 둠, 같은 날 레시피 단계 `model_gate`·`fetch_models` 가 읽게 됨(D2-0395; `test_p1_close_te.py` 의 「안 읽는 새 키」 집합은 그 시험 소유자가 갱신).


### 13.9 정체성 — 무엇이 content_id·run_key 에 드는가(D2-0398 — 구현이 정하고 §14.2 8 로만 적혀 있던 규칙을 계약으로)

| 산출 역할(명령) | 정체성에 드는 것 | 뺀 것 |
|---|---|---|
| `receipt`(fetch) | `model.repo`·`model.revision` | 그 밖의 등록부 항목 전부(영수증 내용은 revision 의 함수) · `log_level` |
| `tokenizer`(import, 무작위 초기화) | `model.tokenizer`(repo·revision·doc_sep_token) | 구조·시드·크기(CK-02 — 시드가 바뀌어도 토크나이저 산출은 같음) |
| `tokenizer`(import, 가중치 반입) | `approved_receipt`(content_id) + `model.tokenizer.doc_sep_token` | 그 밖의 등록부 항목 |
| `checkpoint`(import) | 등록부 선언 전체(`family`·`arch`·`chat_template`·`thinking`·`released`·`license`·`tokenizer`·`dims`·`init_seed`·`actions` 등) + 반입이면 `approved_receipt` | **`name`·`use`**(후보 ↔ 기준점으로 옮겨도 같은 반입 내용은 같은 키로 재사용 — 수십 GB 복사를 다시 하지 않음) · `log_level` |
| `gate`(gate) | `model.name`·`model.use`·`imported_checkpoint`·`approved_receipt`·장비 값(`gpus`·`gpu_memory_gb`·`headroom_share`·`optimizer_memory_saving`)·`allowed_licenses` | `log_level` — 장비 값은 gate 에만 들고 import 에는 들지 않음(CK-16) |

규칙: ① `name`·`use` 가 정체성에서 빠진 대신 **용도에 따라 필수 선언이 달라지는 판정**(§12.1 — 학습 후보·주 모델의 `family`·문서 구분 토큰)은 precheck 의 선언 검사가 맡고, 그 검사는 키 재사용(`output.by_key`) 확인보다 **앞**에서 합니다 — 기준점으로 열린 항목이 같은 선언인 채 후보로 옮겨져도 재사용으로 선언 검사를 건너뛰지 않음. ② 정체성에 드는 선언 값이 하나라도 바뀌면(예: 문서 구분 토큰을 새로 적음) 체크포인트·토크나이저 산출은 새 키로 다시 만들어집니다 — 이미 낸 산출물은 고치지 않음(불변). ③ `gate` 는 `use` 가 정체성에 듭니다(기준점은 gate 를 거치지 않으므로 — §13.4 — 용도가 바뀌면 판정 대상이 달라짐).

## 14. 구현 기록 — 판 2·3 합침(2026-11-06, 단계 3 구현 2회차 — tool-builder)

> §11(판 2)·§13(판 3)을 **한 회차에 구현해 판 2 에 합쳤습니다**(§12 머리 규칙). 도구 판 `0.2.0`·`contract_version` 2. 구현 범위 = §13.1 세 단계 사슬(`fetch`·`import`·`gate`) 전부 + §11.1 의 `kind = base | instruct` 반입. **뒤로 둔 것**: `fertility`(§11.1 — §13.7 이 이번 범위 밖으로 둠)·`chat_line` 산출 역할(아래 5)·`merge`·`convert`·`model_family` 를 HF config 에서 결정하는 일(아래 6). 아래는 설계 범위 안의 구현 결정과, 구현이 계약 문안과 어긋났던 곳의 처리입니다 — 어긋남 가운데 문안 쪽이 낡았던 것은 **D2-0398(2026-11-06) 로 계약 본문(§1·§11·§12.1·§13.2·§13.4)을 고쳐** 맞췄고(아래 표 「처리」 칸), 계약 본문이 아직 이기는 곳은 없습니다.

### 14.1 자리

| 모듈(`tools/ckpt/src/pmodel_ckpt/`) | 하는 일 |
|---|---|
| `adapters.py` | 구조 어댑터 표(`qwen3` 첫 항목·`qwen3_5` 둘째·`gemma4_unified` 셋째 — model_types·text_config_key·text_class·reference_class·rename·drop). 계열 이름 분기 없음 |
| `hubfetch.py` | `fetch` 알맹이 — 허용 꼴만 받기·sha256 재셈·영수증. 네트워크는 `HfHub` 한 클래스뿐(시험은 같은 접점 `Hub` 의 로컬 가짜) |
| `stfile.py` | safetensors 머리 읽기(torch 없이)·텍스트 몸통 나누기·샤드 쓰기(변환 없이 바이트 그대로, 이름 정렬, 같은 입력 → 같은 바이트) |
| `engines/hf.py` | 무작위 초기화·텍스트 설정·기대 키 집합(meta 장치)·③ 순전파·④ 왕복(CPU fp32, 결정 조건) |
| `gate.py` | 칸 ⑤⑥ 과 gate.json — torch 없이 JSON 만 읽음 |
| `verify.py` · `engines/verify_hf.py` | **종료 검사의 독립 재셈** — 산출 쪽 모듈을 import 하지 않고 영수증·캐시·safetensors 머리·원 스냅숏을 처음부터 다시 셈(v1 L10) |
| `probes.py` | 확인 문장 `FORWARD_PROBES_V1`(한국어 3·영어 2·숫자 서술 1, 원천 발췌 없음)과 도구 상수(`TOL_REF`·`NLL_RATIO_MAX`·`FORWARD_THREADS`) |
| `params.py`·`checks.py`·`cli.py` | 파라미터 하나(`CkptParams`)가 세 명령의 합집합, precheck 는 명령마다, postcheck 는 역할마다 |

### 14.2 구현이 계약 문안과 달랐던 곳과 처리(이유와 함께)

1. **입력 역할 이름**(처리: §13.3·§13.4 가 이미 이 이름으로 고쳐져 있음 — 이 항목은 이유만 남김): 소비 역할을 `approved_receipt`·`imported_checkpoint` 로 함(§13.4 의 `receipt`·`checkpoint`). 산출 역할 `receipt`(fetch)·`checkpoint`(import)와 이름이 같으면 `[[produces]].parents` 의 `from` 이 같은 이름의 산출 역할을 먼저 가리켜 다른 명령의 역할을 parent 로 삼는다는 로드 문제(`spec._check_lineage`)가 남. 레시피 `consumes` 의 키도 이 이름.
2. **장비 파라미터는 평평한 키**(처리: §13.4 가 이미 평평한 키로 고쳐져 있음): `equipment{gpus, gpu_memory_gb, headroom_share}` 대신 `gpus`·`gpu_memory_gb`·`headroom_share`·`optimizer_memory_saving`·`allowed_licenses` — 레시피 `params_from_config` 는 config 점 경로 하나를 파라미터 하나로만 넣을 수 있고(중첩 파라미터를 못 만듦) 값이 같은 의미.
3. **오류 끝 코드**(처리: §13.2 를 끝 코드 1 로 고침 — D2-0398): `download_corrupt`·`network_unavailable` = 1(옛 §13.2 는 4). 계약 시험(`pmodel_testing.toolspec`)이 `[errors].exit ∈ {1, 2}` 만 받음. `insufficient_disk` = 2(받기 전에 멈춤).
4. **postcheck 이름**(처리: §13.2·§13.4 를 `ckpt.*` 꼴로 고침 — D2-0398): `ckpt.receipt_files_recount`·`ckpt.receipt_no_pickle_no_code`·`ckpt.receipt_card_copied`·`ckpt.gate_recompute`(옛 문안은 `receipt.files_recount` 꼴). 타입 사전에 없는 postcheck 이름은 `<도구>.*` 범위여야 한다는 `postcheck_coverage` 규칙. 타입 사전 이름(`receipt.shape`·`receipt.revision_pinned`·`receipt.consumer_fields`·`gate.shape`·`gate.pass_consistent`)은 그대로. 도구 검사를 셋 더함: `ckpt.params_recount`(머리에서 전체·몸통·뗀 수와 남김 ⊎ 떼어 냄을 다시 셈)·`ckpt.weights_bytes_equal`(텐서마다 스냅숏과 sha256)·`ckpt.forward_recomputes`(산출물·스냅숏을 다시 올려 ③-a·④·기준 손실·BOS 접두를 다시 셈).
5. **`chat` 산출 역할 없음 — 뒤로**(처리: §11.1 에 「구현은 뒤로」와 시작 조건 두 가지를 적음 — D2-0398. §11.1 `instruct` 의 chat_line): `[[produces]]` 의 선택 산출 조건(`optional` + `when`)이 어댑터 목록(`when.adapter_in`)뿐이라, 등록부 선언(`chat_template = from_tokenizer`)으로 갈리는 산출을 선언할 수 없음 — **spine 선언 문법 안건**. 하는 것: 선언 확인(`chat_template` ∈ from_tokenizer·none)과 틀 존재 확인(`chat_template_missing`), checkpoint.json `declaration` 에 싣기.
6. **`model_family`**(D2-0398 K6 로 바뀜): 등록부 `family` 를 그대로 — 학습 후보·주 모델은 `family` 가 **필수 선언**이라 비면 `model_declaration_missing`(fetch·import precheck, 어댑터 이름으로 채우지 않음). 기준점은 필수 칸이 아니라 비면 checkpoint.json 의 `model_family` 가 null(어댑터 이름으로 채우던 옛 동작은 없앰). §11.1 의 「HF config 에서 결정적으로 — 다르면 param_invalid」는 계열 이름 분기를 요구하므로 하지 않음(CK-18 과 충돌) — §11.1 문안을 그렇게 고침.
7. **문서 구분 토큰**(D2-0398 K7 로 바뀜): `tokenizer.doc_sep_token`(D2-0189 ⑩ — 사전학습 문서 끝 표지, 대화 끝 eos 와 따로)은 **학습 후보·주 모델(용도 없음 포함 — 기준점은 kind 와 무관하게 면제, D2-0407) 용도**에서 필수 선언이고(§12.1 의 빈 선언 목록에 함께 알림 — fetch 가 가장 이른 거부), 비어 있다고 eos 로 조용히 대신하지 않음. 필수가 아닌 것은 공식 지시 모델(kind = instruct)의 **기준점**뿐 — 학습·문서 묶기에 쓰이지 않으므로 이때만 토크나이저의 eos 토큰을 쓰고 audit 의 `doc_sep_from = "eos_token"`(선언이면 `param`)에 출처를 적음. 그 audit 의 `doc_sep_id` 를 읽는 하류(mix·cpt)는 기준점을 입력으로 받지 않음.
8. **정체성에서 `name`·`use` 를 뺌**(처리: 규칙을 §13.9 로 계약에 올림 — D2-0398): 후보 ↔ 기준점으로 옮겨도(config 이름 목록만 바뀜) 같은 반입 내용은 같은 키로 재사용(수십 GB 복사를 다시 하지 않음). 정체성에 드는 것 = 등록부 선언 전체 + 영수증 참조(`approved_receipt`). 단 `use` 는 **필수 선언 판정**(위 6·7)에는 쓰이므로 정체성에 안 들어도 precheck 가 키 재사용보다 먼저 선언 검사를 함.
9. **`tokenizer/LICENSE`**: 가중치를 들일 때 영수증의 `LICENSE*` 첫째(이름순)를 `tokenizer/LICENSE` 로 복사, 없으면 audit `license_file = "absent"`(라이선스는 영수증 card·gate 칸 ⑥ 이 봄). 무작위 초기화는 LICENSE 가 없으면 여전히 postcheck 실패.
10. **기록 값 반올림**: checkpoint.json `roundtrip` 의 `max_ref_diff` 9자리·`nll_ratio` 6자리(실행 사이 마지막 비트 차이가 content_id 를 가르지 않게). 재셈과의 허용 = 절대 1e-4(`RECOMPUTE_ABS`).
11. **④ 의 의미**: `model/` 을 처음 올린 값(L_text)과 새로 올린 값(L_reload)이 비트까지 같음 — 키가 빠지면 transformers 가 난수로 채워 두 번 올린 값이 보통 갈리는 것을 잡음. 바이트는 변환 없이 복사(`save_pretrained` 를 거치지 않음)해 저장 → 적재 왕복의 손실이 없음을 `ckpt.weights_bytes_equal` 이 따로 봄.
12. **순서**: ③④ 를 통과한 뒤에만 어떤 산출물도 commit(토크나이저 산출물도 그 뒤) — 실패하면 `_tmp-*` 만 남고 manifest 가 없음(읽는 쪽에는 없는 것).

### 14.3 실측 ㉠(2026-11-06, 이 기계) — 시험용 작은 모델의 실측과, 규칙 밖에서 한 번 한 실제 모델 확인

- 외우게 학습한 fixture(qwen3 묶인 임베딩 9.1만·가짜 이미지-텍스트 10.8만 매개변수, 임베딩 행 264 > 토크나이저 어휘 258): ③-a 최대 차이 = **0.0**(비트 같음), 기준 손실 비율 ≈ 0.0006. 난수 가중치(키는 맞음) = 1.000 → `model_roundtrip_failed`. 떼어 낸 층이 순전파에 섞이는 대역 = 차이 > 허용 오차로 실패.
- **`TOL_REF = 1e-3` 은 출발값 그대로**(§13.3) — fixture·실제 모델 모두 ③-a 차이가 0.0 이라 더 좁힐 근거가 없음(같은 클래스·같은 fp32 경로라 비트까지 같게 나옴). 다른 구조(어댑터가 참조 클래스를 따로 두는 경우)에서 0 이 아닌 값이 나오면 그 구조의 첫 실측으로 다시 판단.
- 반입 한 번(작은 fixture) 약 5초(torch 불러오기 포함), 최대 상주 메모리 약 0.7 GB.
- **실제 모델 확인 ㉠(2026-11-06 — 일회성, 이 회차의 규칙 「시험은 아주 작은 가짜 모델로만」 밖에서 한 것)** — 아래 수치는 그 한 번의 기록이고 시험이 다시 만들 수 없으며(시험은 작은 가짜 모델만 씀) 계약·상수의 근거로 쓰지 않음(`TOL_REF` 도 위 항목대로 출발값 그대로). 첫 실제 반입의 확인은 사람이 켠 `fetch_models` 뒤 같은 관문(③④)이 다시 함. 이 기계 HF 캐시에 이미 있는 `Qwen/Qwen3.5-9B` 스냅숏(c20223623576, 내려받기 없음·캐시 읽기만·산출은 scratchpad)으로 `fetch`(로컬 캐시를 허브 접점으로 꽂음)→`import` 를 끝까지 돌림: 구조 표지 `qwen3_5`(합성 설정 `text_config`·텍스트 설정 model_type `qwen3_5_text`)·텐서 775개 = 텍스트 `model.language_model.*` 426·시각 `model.visual.*` 333·`mtp.*` 15·`lm_head.weight` 1(묶이지 않음)·dtype 이 bf16 727 + fp32 48 로 섞임. 결과: 텍스트 몸통 **8,953,803,264**(전체 9,653,104,368 − 떼어 낸 699,301,104)·적재 보고 빠진 0·남는 0·③-a 최대 차이 0.0·④ 비트 같음·기준 손실 비율 **0.17**(< 0.8)·BOS 접두 없음(`add_bos_token` false). fetch 76초(sha256 19GB, 단일 스레드)·import 약 216초(CPU, 8 스레드)·최대 상주 메모리 약 54.7 GB(fp32 올리기 — 메모리 사전 점검 식 `params_total × 4 × 2` = 77 GB 안). 이 확인으로 어댑터 `qwen3_5` 를 표의 둘째 항목으로 더함. 같은 구조의 `Qwen/Qwen3.5-9B-Base`(등록부 후보)는 이 기계에 스냅숏이 없어 첫 `fetch_models` 뒤 같은 관문(③④)을 받는다. 같은 캐시의 `Qwen3.8-27B` 도 `model_type = qwen3_5`·같은 텐서 접두(`model.language_model`·`model.visual`·`mtp`)임을 머리에서 확인(적재는 안 함). 이 확인으로 어댑터 표에 `qwen3_5` 를 더했으므로 그 항목은 이 한 번의 실측이 근거 — 어댑터 시험은 가짜 이미지-텍스트 fixture(`fx_vl.py`)로만 함.

- **gemma4_unified 가짜 모델 ㉠(2026-11-07, D2-0408 ③ — 실제 가중치·캐시 스냅숏 없음, CPU 만)**: 층 6(sliding 5 + full 1, head_dim 16·32)·임베딩 행 264·sliding 창 16(확인 문장 최대 118 토큰)·softcapping 30·묶인 출력층·임베더 셋(시각·음성)을 붙인 래퍼를 외우게 학습해 실제 체크포인트와 같은 이름 꼴로 저장(86 + 떼어 낼 11 = 97 텐서, 총 255,190 = 몸통 252,198 + 떼어 냄 2,992). import: ③-a 최대 차이 **0.0**·④ 비트 같음·기준 손실 비율 **0.0011**·BOS 접두 `[258]`. 음성 대조: 조용한 난수 몸통 대역 → ③-a 6.11 nats 로 실패 · rename 없는 어댑터 → 빠진 키 86 · 가중치 전부 난수(키는 맞음) → 손실 비율 1.002. 실제 12B 값(메모리·시간)은 이 회차에 재지 않았고 첫 `fetch_models`→`import` 뒤 기록.

- **첫 실제 사슬 ㉠(2026-11-10, CLI `pmodel run fetch_models/model_import/model_gate --run <이름>`, D2-0411)** — 세 모델 모두 통과. 받기는 캐시에 이미 있어 확인만(모델당 약 1분, 네트워크는 그동안만 켬).

  | 모델 | 몸통/전체 매개변수 | ③-a 최대 차이 | ④ | 기준 손실 비율 | BOS 접두 | 문서 구분 id(출처) | 반입 벽시계(도구/전체) | 최대 상주 | ⑤ 상태/용량(여유) |
  |---|---|---|---|---|---|---|---|---|---|
  | qwen3-8b-base | 8,190,735,360 / 같음 | 0.0 | 비트 같음 | 0.157 | 없음 | 151643 `<|endoftext|>`(param) | 88 s / 3 m 24 s | 49 GB | 131.05 / 144 GB (12.9) |
  | qwen3-5-9b-base | 8,953,803,264 / 9,653,104,368 | 0.0 | 비트 같음 | 0.170 | 없음 | 248044 `<|endoftext|>`(param) | 100 s / 3 m 46 s | 55 GB | 143.26 / 144 GB (**0.74**) |
  | gemma-4-12b(기준점) | 11,907,350,320 / 11,959,730,224 | 0.0 | 비트 같음 | 0.163 | `[2]` | 1 `<eos>`(eos_token) | 136 s / 5 m 12 s | 72 GB | — (관문 대상 아님) |

  `TOL_REF` 는 세 구조 모두 차이 0.0 이라 출발값 그대로. 메모리 사전 점검 식(fp32 × 2)은 실측보다 보수 쪽. 관찰: ⓐ qwen3-5-9b-base 는 장비 식을 0.74 GB 차로 통과 — 식은 활성값을 여유 몫 10% 로만 잡으므로 실제 전체 파라미터 학습이 들어가는지는 첫 GPU 창 실측(config `compute.first_window_measure`)이 판단 ⓑ 후보 목록에 선언이 빈 자리(qwen3-4b-base·korean-strong-1·cross-family-1)가 있어 `pmodel status` 가 반입·관문 단계를 「막힘」으로만 보임(선언된 세 모델이 끝났는데도) — 모델별 상태 표시는 spine 개선 안건 ⓒ qwen3-8b-base·gemma-4-12b 저장소에 LICENSE 파일이 없음 — 라이선스는 카드 칸으로 확인(칸 ⑥).

### 14.4 v1 에서 가져온 것 / 버린 것(D2-0054 — v1 은 읽기만, 복사·정리)

| v1 출처 | 가져온 것(동작 → 시험 / 사고 → 자동 검사 / 경계값 → 상수) | 버린 것 |
|---|---|---|
| `dsm/tools/chat_vector_check.py:29-45` `shapes_local` | safetensors 머리 읽기(앞 8바이트 + JSON) → `stfile.read_header`. 파일 목록 = index.json `weight_map`·디렉터리 glob 대조, 머리 길이 상한, dtype 읽음(CK-13) | 「가장 최근 스냅숏」(`local_snapshot` :22-27)·원격 `shapes()`·`vocab()`·chat vector 호환 확인 자체(관문 밖) |
| `dsm/tools/harness/model.py:170-173`·`:203-211` | BOS 접두 = 빈 문자열의 특수 토큰 포함 인코딩, 접두·첫 토큰 점수 제외 → `engines/hf.encode`·`logprobs`(CK-14) | `:160` 의 `startswith("gemma4")` 계열 분기(어댑터 표가 대신 — CK-18 이 정적으로 감시), 후보마다 순전파를 따로 하는 구조 |
| `dsm/pipeline/stages/s07_screen/run.py:227-269` | 캐시에서 스냅숏·가중치·토크나이저 유무와 「미획득」 사유 → `model.receipt_matches`(정확한 revision 만, `*.bin` 은 가중치로 치지 않음) | `:236-238` 최신 스냅숏 대체(CK-10 음성 대조가 잡음) |
| `s07_screen/run.py:643-668` `_vocab_size` | 어휘 크기 = 실제 임베딩 행 수(설정 이름이 아니라) → `ln(rows)` 로 기준 손실 비율 | 코드는 가져오지 않음(규칙만) |
| `dsm/research/2026-10-01_gemma4_base_eligibility.md` | 접두 불일치 → 난수, BOS, 저장 대 활성 매개변수 → CK-11 음성 대조·CK-14·⑤ 셈(저장 매개변수 × 16 바이트) | 수치는 옮기지 않음 |
| `dsm/tools/train/run.py` `load_base_model`(D-0561·D-0684) | gemma4 래퍼는 래퍼 클래스로 열고 텍스트만 쓴다 · base 토크나이저는 문서 머리 BOS 를 기대 · 비텍스트 몫이 작음(12B 0.4%) → `gemma4_unified` 어댑터의 rename·drop·`reference_class`, 난수 적재 음성 대조(`tests/test_ckpt_gemma4.py`) | `model_type.startswith("gemma4")` 계열 분기(어댑터 표가 대신), 타워 동결·`AutoModelForMultimodalLM` 로 학습용으로 여는 길(cpt 의 몫), liger 융합 커널 검사(D-0685 — cpt 몫) |
| 사고 L1(오류 없이 난수 적재 — 손실 13~14) | 쓰기 전 기대 키 대조 + 적재 보고 0·0·0 + 기준 손실 비율 < 0.8 + 두 번 올려 비트 같음 | — |
| 사고 L10(자기 인증) | postcheck 는 실행이 적은 값을 읽지 않고 입력에서 다시 셈(CK-19) | — |
| 사고 L5(OOM 을 한 곳은 기록·한 곳은 예외) | 칸마다 `{ok: true|false|null, reason}` 로 남기고 한 후보의 실패가 다른 후보를 멈추지 않음(모델 하나 = run 하나) | `s07_screen/run.py:597-726` 카드 한 장 실측 판정, `tools/harness/generation.py:66-162`, `DSM_S07_LOAD_MODELS` 환경 변수 스위치 |
| 16.6 GPU-h 사고(중간 산출을 메모리에만) | 반입은 임시 디렉터리에 쓰고 마지막에 commit — 일부러 죽였다 재개하는 시험(`test_import_killed_midway…`)·받다가 끊긴 fetch 재개 시험 | — |

### 14.5 시험

- 빠른 묶음(workspace 환경, torch 없음) `tools/ckpt/tests/test_ckpt_gate_unit.py` — CK-13(머리 셈·샤드)·CK-16(장비 칸)·CK-17(라이선스 칸)·CK-18(계열 이름 분기 없음 — AST 로 비교·문자열 메서드·인덱스만 봄)·선언 빈 항목·정체성.
- 느린 묶음 `tools/ckpt/tests/test_ckpt_chain.py`(`-m slow`, train-hf 하위 프로세스·소켓 막음) — CK-10~12·14·15·19·16/17 의 실행 부분·끊었다 재개. 재료 `fx_models.py`(외우게 학습한 작은 모델 셋)·`fx_vl.py`(가짜 이미지-텍스트 구조와 음성 대조 대역)·`gate_fx.py`(로컬 가짜 허브)·`fx_bos_check.py`.
- CK-03(판 1 의 「kind = base → param_value_not_implemented」)은 base 가 구현되어 갱신(선언 없이 열면 `model_declaration_missing`).
- CK-20(D2-0398): 빈 선언 목록에 `family`·`tokenizer.doc_sep_token` 이 함께 뜨는지(단위 — fetch·import) · 기준점 지시 모델만 eos 로 열리고 후보 용도로 바꾸면 거부되는지(느린 묶음 `test_k7_…`).
- toolspec 검사기 두 곳(`pmodel_testing.toolspec` 의 `[commands]` 검증 · `pmodel_core.spec._network_commands`)이 같은 입력에서 같은 판정을 내는지 맞대는 시험(`packages/pmodel-testing/tests/test_contract_tools.py`).

### 14.5b 조율자 결정 D2-0407 — 기준점의 문서 구분 토큰·family

- **기준점(`use = baseline`)은 kind 와 상관없이 `tokenizer.doc_sep_token` 을 요구하지 않는다** — kind = base 인 기준점도(코드: `checks.needs_doc_sep` 이 용도만 봄. 비면 토크나이저의 eos 로 대신하고 audit `doc_sep_from = "eos_token"` 에 적음). 학습 후보·주 모델(용도 없음 = 후보)은 kind 와 상관없이 필수 그대로. 위 §12.1·§14.2 7·CK-20 에서 「kind = base 이거나」로 적힌 문장은 이 결정으로 「학습 후보·주 모델일 때」로 읽는다.
- **기준점의 `family` 는 비워도 된다**(필수는 학습 후보·주 모델뿐 — 이미 그렇게 동작, 비면 checkpoint.json `model_family` = null). 시험: `test_ckpt_gate_unit.py::test_declared_for_use_lists_all_empties_at_once`(단위)·`test_ckpt_chain.py::test_d2_0407_baseline_kind_base_needs_neither_doc_sep_nor_family`(종단 + 후보 용도 음성 대조).

### 14.6 남은 일

- ~~레시피 단계 `fetch_models`·`model_import`·`model_gate` 와 gates.toml 은 contract-designer 몫~~ → 2026-11-06 연결 끝(D2-0395). 남은 계약 질문: 기준점 import 가 큰 모델(예: 30B)에서 `env.memory`(fp32 × 2)에 걸리는지는 첫 실제 실행의 몫.
- `chat` 산출 역할의 선언 조건(위 5)·`cpt` 의 `checkpoint.declaration_inherited` 간선 검사·`TOL_REF` 실측 고정(첫 실제 모델)·`fertility`(§11.1)는 뒤로.

### 14.7 봉인 예외 D2-0675 — 지시 모델의 기준 손실 범위는 기록만(2026-11-24)

- **증상**: `pmodel run model_import --run gemma-4-12b-it` → `model_roundtrip_failed` 「기준 손실 범위: … = 1.510 ≥ 0.8(난수 적재 의심)」 — 이유는 이것 하나, ③-a 원본 대조는 통과(㉡ `output/_runs/model_import/gemma-4-12b-it/status.json` 직접 확인). 같은 구조의 기반 모델 gemma-4-12b 는 0.163(㉠ `output/ckpt/model-ckpt.gemma-4-12b/*/checkpoint.json`).
- **고친 범위(이것만)**: 지시 모델(등록부 kind = `instruct`) + ③-a 를 실제로 해 통과 → 손실 범위 판정 제외, `nll_ratio` 는 그대로 기록(measure `ckpt.nll_ratio` 도). 규칙은 한 함수 `probes.nll_exempt(kind, max_ref_diff, tol_ref)` 로, 생산자·재셈·관문이 같은 규칙을 읽는다.
- **고친 줄**:
  - `probes.py` — 상수 `NLL_EXEMPT_KEY = "nll_ratio_not_gated"`·`NLL_EXEMPT_REASON`(사유 글) · 함수 `nll_exempt`.
  - `engines/hf.py` `forward_report` — 인자 `kind`(기본 None) · `res["nll_exempt"]` = 사유 글(gate_nll 이고 ③-a 를 했고 `nll_exempt` 참이고 손실 비율 ≥ 0.8 일 때) 아니면 None · 손실 범위 이유는 `nll_exempt` 가 None 일 때만 더함.
  - `cli.py` — import 가 `kind=m.kind` 를 넘김(무작위 초기화 경로는 그대로 `gate_nll=False`) · `_roundtrip_record` 는 사유가 있을 때만 칸을 더함 · gate 가 `build_gate(kind=m.kind)`.
  - `verify.py` — `checkpoint.meta_shape`: roundtrip 선택 칸 허용(사유 글 = 도구 상수 · ③-a 통과 · 손실 비율 ≥ 0.8 일 때만) · `ckpt.forward_recomputes`: 다시 센 값으로 예외를 다시 풀어(params 의 kind) 손실 범위 판정·사유 칸 유무를 맞대어 봄 · `ckpt.gate_recompute`: 사유 칸이 있으면 kind·③-a 기록이 조건인지, 왕복 칸 ok 를 같은 규칙으로 다시 풂.
  - `gate.py` — 왕복 칸: 사유 칸이 있고 kind = instruct 이고 ③-a 기록 통과면 손실 범위 없이 판정, 칸 값에 사유를 옮김(없으면 칸 값 꼴 그대로).
  - `meaning.py`·`tool.toml` measure `ckpt.nll_ratio` 줄 주석(사본 둘 같게) · `tool.toml` `[compat] compatible_from = 2`(계약 판 2 그대로).
- **판정을 바꾸지 않는 곳(산출 바이트 그대로)**: 손실 비율 < 0.8 인 모든 반입(옛 산출 전부 — `output/ckpt` 의 10 체크포인트 0.157~0.195 ㉠) · 기반 모델 · 무작위 초기화(스냅숏 없음, ③-a 안 함) · ③-a 실패. 그래서 옛 산출은 낡지 않음 — 증명: 기준 커밋과 고친 코드로 ckpt 시험 전체를 돌려 같은 가짜 모델 산출(checkpoint.json·model/·tokenizer/·gate.json)의 바이트 대조, `pmodel status --json` 전후 대조(아래 시험).
- **시험**(GPU 없음, 가짜 작은 모델): 단위 `test_ckpt_gate_unit.py::test_d2_0675_*`(규칙 함수·관문 왕복 칸·meta_shape 선택 칸과 음성) · 느린 묶음 `test_ckpt_gemma4.py::TestGemma4Import::test_d2_0675_*` — ① 지시 모델 + 가중치 전부 난수(원본도 같은 난수라 ③-a 비트 같음, 손실 비율 ≈ 1.0) → import 통과(postcheck 포함)·사유 칸·gate 왕복 칸 통과, 같은 체크포인트를 gate 의 kind = base 로 → 왕복 칸 실패 ② 지시 모델 + ③-a 실패(조용한 난수 몸통 대역) → 실패 그대로 ③ 기반 모델 높은 손실 → 실패 그대로 ④ 범위 안(good) 산출에 사유 칸 없음.
- **확인 ㉠(2026-11-24)**: ckpt 시험 전체 기준 커밋 80 통과·5 건너뜀 → 고친 코드 86 통과·5 건너뜀(새 6). 같은 시험이 만든 공통 산출 46개(파일 248) 바이트·content_id·measures(벽시계·메모리 빼고) 모두 같음 — 다른 것은 새 시험의 산출 3개뿐. 음성 대조: 규칙 함수를 늘 거짓으로 바꾸면 새 시험 4개 실패(종단 시험은 원래 증상 「기준 손실 범위 … 1.002 ≥ 0.8」로 실패)·「여전히 실패」 시험 2개는 통과. `pmodel status --json` 전후(읽기 전용 그림자 출력 루트): 208 단계 중 상태가 바뀐 run 은 model_import 의 gemma-4-12b-it(실패 → 실행 가능) 하나, 끝난 반입 8·관문 3 은 「끝남(호환 — 계약 판 2 …)」로 그대로, 낡음 0(그 밖 sftgen 단계 하나는 두 실행 사이에 실제 실행이 끝난 차이).
- 다시 봉인: 이 절 밖 ckpt 코드는 바꾸지 않았다.


### 14.8 봉인 예외 D2-0716 ② — 지시 모델의 BOS 접두 = 채팅 틀 머리의 시작 표지(2026-11-28, 계약 문안 — 구현 대기)

사람 결정 D2-0716 ②(Q2-241 (가)). 선례 §14.7(D2-0675)과 같은 꼴 — **범위 최소 · 계약 판 2 그대로 · 옛 산출 낡음 0 · 고친 뒤 다시 봉인**. 구현 지시 초안 `work/gemma-primary/GB-impl-brief.md`.

**증상(㉠ 2026-11-28 직접 확인)**: `output/ckpt/model-ckpt.gemma-4-12b-it/752abff3019c/checkpoint.json` 의 `bos = {prefix_ids: [], add_bos_token: null, conflict: false}`. 그 토크나이저는 `tokenizer_config.json bos_token = "<bos>"`(id 2)인데 `tokenizer.json` 후처리기가 BOS 를 붙이지 않아 빈 문자열 인코딩이 `[]` 이고, 채팅 틀(`tokenizer/chat_template.jinja` 188행 `{{- bos_token -}}`)은 조건 없이 글머리에 `<bos>` 를 씀. 같은 구조의 기반 판은 후처리기가 붙여 `[2]`. 그래서 지시 판 반입의 ③ 확인 문장·지시 판 섞기(mix)가 BOS 없는 입력이 됨(반입 손실 비율 지시 1.510 대 기반 0.163 — 이 차이의 원인이 BOS 라는 것은 조율자 진단 D2-0712 ①, 다시 반입이 확인함).

**접두 규칙(닫힌 꼴 — 지금의 「BOS 규칙(계열 무관)」 §13.3 을 두 단계로)**. 입력 = 반입 산출 `tokenizer/` 의 파일 + 등록부 선언 `kind`·`chat_template`. 계열 이름 분기 없음(CK-18 그대로).

- **ⓐ**(지금 규칙 그대로) `E = Tokenizer.from_file(tokenizer.json).encode("", add_special_tokens=True).ids`. **E 가 비지 않으면 접두 = E**(출처 `empty_string`) — 틀을 보지 않음.
- **ⓑ** E 가 비고, **그리고** 등록부 `kind = instruct`, **그리고** `chat_template = from_tokenizer`, **그리고** `tokenizer_config.json` 의 `bos_token`(문자열, 또는 `{content: …}` 꼴의 `content`)이 비지 않은 글이고 `token_to_id` 로 한 id `b` 가 될 때만:
  1. 틀 글 = `tokenizer/chat_template.jinja`(있고 비지 않으면), 아니면 `tokenizer_config.json` 의 `chat_template`(목록 꼴이면 `name = "default"` 항목) — `verify.has_chat_template` 와 같은 출처 순서.
  2. 렌더 `R = AutoTokenizer.from_pretrained(<산출 tokenizer/>).apply_chat_template(CONV_BOS_V1, tokenize=False, add_generation_prompt=False)` — **틀 인자는 넘기지 않음**(생각 끄기 등 없음 — 틀의 기본값). `CONV_BOS_V1 = [{"role": "user", "content": ""}]`(도구 상수 — 사용자 한 턴·빈 내용. 대화가 없는 렌더는 Qwen3 틀이 `messages[0]` 에서 예외를 내 닫힌 꼴이 못 됨 ㉠). eval·vLLM 이 쓰는 렌더(transformers `apply_chat_template`)와 같은 렌더러를 씀.
  3. `ids = encode(R, add_special_tokens=False).ids`, `k` = `ids` 머리에서 `b` 가 잇달아 나오는 수. **k ≥ 1 이면 접두 = `[b] × k`(출처 `chat_template_head`)**, k = 0 이면 `[]`(출처 `empty_string`).
  4. 렌더가 예외를 내면 반입 실패 `model_roundtrip_failed`(원인 글 「채팅 틀 머리 렌더 실패: <예외>」 — 오류 이름·recovery 새로 없음). **빈 접두로 조용히 넘어가지 않는다**(그것이 이번 결함의 꼴).
- **ⓒ** 그 밖(기반·`random_init`·`chat_template = none`·`bos_token` 없음) → ⓐ 그대로.
- 실측 ㉠(`work/gemma-primary/tmp/GB-c/render_head.py` — 반입 산출 tokenizer 11 벌, train-hf 환경 jinja2 3.1.6·transformers 5.19.0): gemma-4-12b-it R 머리 `<bos><|turn>user\n<turn|>\n` → ids `[2, 105, 2364, 107]` → k = 1 → `[2]`(transformers `apply_chat_template` 결과와 머리 같음) · Qwen3·Qwen3.5 지시·기반 일곱 벌은 `bos_token` 이 null 이라 ⓑ 조건 밖(렌더해 보아도 머리 `<|im_start|>` — k = 0) · gemma-4-12b(기반) 은 E = `[2]` 로 ⓐ 에서 끝남.

**결과가 바뀌지 않아야 하는 경우(시험 조건 — 기록 바이트 같음)**: ① E 가 비지 않은 토크나이저(후처리기가 BOS 를 붙임 — Gemma 기반·CK 시험의 `[258]` fixture) — 틀을 렌더하지 않음 ② `kind = base`·`random_init`·`chat_template = none` — 렌더하지 않음 ③ `bos_token` 없음·null(Qwen3·Qwen3.5 전부) — 렌더하지 않음 ④ `bos_token` 은 있으나 틀 머리에 BOS 가 없는 지시 토크나이저 — 렌더하되 k = 0 → `[]`·출처 칸 없음. 지금 `output/ckpt` 의 반입 산출은 gemma-4-12b-it 하나를 빼고 모두 ①~③ 에 듦(아래 영향 표).

**checkpoint.json `bos`**: `{prefix_ids, add_bos_token, conflict}` + **선택 칸 `source: "chat_template_head"`** — ⓑ 로 접두가 정해졌을 때만 칸이 생기고, 칸이 없으면 출처 = `empty_string`(옛 산출 전부·ⓐ·ⓒ). `empty_string` 을 값으로 적지 않는 까닭: 적으면 모든 새 반입의 바이트가 판 2 와 달라져 「옛 산출과 같은 출력 규칙」 증명(골든 바이트 대조)이 깨짐 — §14.7 `nll_ratio_not_gated` 와 같은 꼴.
- **`conflict` 의 뜻을 못박음(식은 그대로)**: 「토크나이저 설정 `add_bos_token` ↔ 토크나이저 자체 인코딩 E 의 어긋남」 = `add_bos_token is not None and add_bos_token != bool(E)`. 옛 식의 `prefix_ids` 는 늘 E 였으므로 옛 산출의 값이 같음. **틀이 붙이는 표지는 이 비교에 들지 않음** — `add_bos_token` 은 인코딩 후처리 설정이고 틀 글의 표지는 다른 층이라 「설정은 안 붙인다는데 틀이 붙임」은 어긋남이 아니라 `source` 칸이 적는 사실. `conflict` 는 지금처럼 알림(실패 아님). gemma-4-12b-it 은 `add_bos_token` 칸이 없어(null) false.
- **tokenizer-audit.json(체크포인트·토크나이저 두 산출 모두)**: 출처가 `chat_template_head` 일 때만 선택 칸 **`bos_prefix: {prefix_ids, source: "chat_template_head"}`**. 하류 mix 는 체크포인트가 아니라 토크나이저 산출(`model-tokenizer.*`)을 받고 등록부 kind 를 모르므로 이 칸이 ⓑ 조건의 기록이 됨(mix.md §15.8). `AUDIT_KEYS`(필수 키 — `tokline.py` 사본 다섯)는 그대로 — 선택 칸은 그 밖(`doc_sep_from`·`license_file` 과 같은 자리). `tokenizer_line` 은 바뀌지 않음(line = tokenizer.json·특수 id·probe 의 해시 — audit 칸 밖) → cpt `edges.tokenizer_line` 그대로. 이 칸 때문에 gemma-4-12b-it 의 **토크나이저 산출 content_id 가 바뀌고**, 그것이 하류 섞기의 낡음을 드러내는 길(아래 처분).

**③ 순전파 확인 문장**: 문장 앞에 **한 번** 붙이는 접두 = 위 규칙의 접두(③-a 참조·몸통·④ 다시 올림 모두 같은 접두, 점수에서 접두와 첫 토큰을 빼는 것 그대로). 접두 셈은 토크나이저 파일·선언만으로 되므로 실행이 **토크나이저 산출을 쓰기 전에** 한 번 정해 `forward_report` 에 넘김(지금은 `engines/hf.encode` 가 ⓐ 만 셈). gemma-4-12b-it 은 `[2] + 문장`이 됨. **D2-0675 예외와의 관계**: 이 예외는 손실 관문의 판정 규칙을 바꾸지 않음(입력을 고침) — 접두가 맞으면 지시 판의 거짓 경보 원인이 사라져 손실 비율이 0.8 아래로 내려올 것으로 기대(측정 아님 — 다시 반입이 재고 §14.3 표에 적음); 그래도 0.8 이상이면 D2-0675 규칙(③-a 통과 지시 모델 → 기록만)이 그대로 적용. 두 예외는 독립.

**postcheck**:
- `checkpoint.meta_shape`: `bos` 키 집합 ∈ {`{prefix_ids, add_bos_token, conflict}`, 그 셋 + `source`} · `source` 가 있으면 값 = `"chat_template_head"` 이고 `prefix_ids` 가 비지 않음.
- `ckpt.forward_recomputes`: 「기록된 BOS 접두 ≠ 빈 문자열 인코딩 → 실패」(verify.py 527행)를 **「기록된 `prefix_ids`·`source` 칸 유무 ≠ 같은 두 단계 규칙으로 다시 센 값(산출 `tokenizer/` 파일 + params 의 kind·chat_template) → 실패」**로. 체크포인트 산출의 `tokenizer-audit.json bos_prefix` 칸 유무·값도 같은 값과 대조. 규칙은 **함수 하나**를 생산자·재셈이 같이 부름(D2-0682 `probes.nll_exempt` 와 같은 짜임 — 이름은 구현자).
- 토크나이저 산출 postcheck(`_write_tokenizer` 의 `checks.postcheck(..., "tokenizer")`): `bos_prefix` 칸 유무·값 = 다시 센 값.
- `ckpt.gate_recompute`·gate 칸은 `bos` 를 읽지 않음 — 그대로.

**하류(바뀌는 것과 안 바뀌는 것)**:
- **mix** — `bos_prefix_ids` 를 같은 두 단계로(mix.md §15.8). blend·census·`binidx.bos_prefixed` 의 대조가 ckpt 기록과 같아야 하므로 **ckpt 와 함께 바뀌어야 함**(한쪽만 바뀌면 cpt `edges.bos_prefix` 가 `[2] ≠ []` 로 막음 — 조용히 틀리지는 않음).
- **cpt — 변화 없음**: `edges.bos_prefix`(blend `bos_prefix_ids` = init `checkpoint.json bos.prefix_ids`)·`binidx.bos_prefixed` 경계 재검사·`seq_start_bos` 모두 기록된 값만 읽음. 산출 체크포인트는 init 의 `bos` 를 칸째 이어 적어(`INHERITED_KEYS`) `source` 칸도 그대로 따라감. 주의 하나: 지시 판 섞기가 접두 `[2]` 를 가지면 지시 출발 run 도 `params.values_present` 가 `seq_start_bos` 값을 요구(값은 config — 다른 회차).
- **sft — 변화 없음**: 산출이 init 의 `bos` 를 통째로 옮기고 `sft.template_carried` 가 같음을 봄(`source` 칸 포함 그대로).
- **eval — 코드 변화 없음, 시험만**(eval.md §41): 채팅 틀을 렌더하는 길(render-3 `chatlik`·render-7 `engines/vllmgen`)은 틀 글을 `add_special_tokens=False` 로 인코딩하고 **글이 이미 접두로 시작하면 다시 붙이지 않음** → gemma-4-12b-it 의 기록이 `[]` 에서 `[2]` 로 바뀌어도 프롬프트 id 가 같음(틀이 이미 `<bos>` 를 냄) — 겹침 `[2, 2]` 없음. 틀을 렌더하지 않는 길(render-1·render-2·few-shot·망각 문항 render-1)은 접두를 맨 앞에 한 번 — 지시 판에서도 이제 `[2]` 가 붙음(기반 판과 같은 꼴).

**호환 선언 문안(구현자가 `tools/ckpt/tool.toml [compat]` 주석에 — 값 `compatible_from = 2` 그대로)**: 「봉인 예외 D2-0716 ②: 계약 판 2 그대로. 바뀐 것은 import 의 BOS 접두 셈 하나 — 빈 문자열 인코딩이 비고 지시 모델(kind instruct)·chat_template from_tokenizer·bos_token 이 있는 토크나이저에서만 채팅 틀 머리의 BOS 연속을 접두로(checkpoint.json bos 에 source 칸, tokenizer-audit.json 에 bos_prefix 칸 — 그때만). 그 밖(빈 문자열 인코딩이 비지 않음·기반·무작위 초기화·bos_token 없음·틀 머리에 BOS 없음)은 판정·산출 바이트가 판 2 와 같음(골든 대조 — ckpt.md §14.8). 옛 산출 가운데 규칙이 갈리는 것은 gemma-4-12b-it 하나 — 조율자가 --rebuild-compatible 로 다시 반입(§14.8 처분). fetch·gate 는 코드 경로 그대로」.

**영향받는 기존 반입 산출(㉠ 2026-11-28 — `recipes/police/config.yaml base_model.models` 와 `output/ckpt/*/*/checkpoint.json` 을 읽음)**:

| 반입 산출 | 등록부 kind · 틀 | 기록 접두 | bos_token | 규칙 |
|---|---|---|---|---|
| **model-ckpt.gemma-4-12b-it/752abff3019c** (+ 짝 model-tokenizer.gemma-4-12b-it/098baa7d8d2e) | instruct · from_tokenizer | `[]` | `<bos>`(2) · 틀 머리 BOS 있음 | **ⓑ → `[2]` — 다시 반입** |
| qwen3-4b-instruct · qwen3-8b-instruct · qwen3-14b-instruct · qwen3-5-9b(4 벌) | instruct · from_tokenizer | `[]` | null | ⓒ — 그대로 |
| qwen3-4b-base · qwen3-8b-base · qwen3-5-9b-base(2 판) · gemma-4-12b(2 판, `[2]`) · tiny-init | base · none / random_init | 그대로 | — | ⓐ·ⓒ — 그대로 |

등록부의 나머지 instruct 항목(qwen3.5-text·qwen3-30b-a3b-instruct 는 「모델 미정」 막힘, qwen3-5-122b-a10b·solar-open-100b·gpt-oss-120b 는 반입 산출 없음)은 반입할 때 이 규칙을 따름. gemma-4-12b-it 반입 산출을 부모로 쓰는 하류(㉠ `output/**/manifest.json` 1,449 개 전수 — 체크포인트·토크나이저 content_id 로 grep): **mix 3** — `blend-main-gemma-4-12b`(73d8481d3126·c313d41d3011)·`blend-pilot-gemma-4-12b`(05a0a6478e08), 셋 다 `bos_prefix_ids = []` · **eval 9** — A0m 측정 행 `a0-gen-tune`(3 판)·`a0-gen-tune-pool`(2 판)·`a0-gen-watch-{mmlu-pro, haerae, kmmlu-redux, kmmlu-pro}`.gemma-4-12b-it(모두 채팅 틀 생성 채점 — 위 eval 줄대로 프롬프트 id 는 기록 접두와 무관). 그 밖 없음(token-census·compare-binidx 의 gemma-4-12b 는 기반 토크나이저 571af59e6113).

**처분(추천 하나 — 조율자 몫, 구현·다시 봉인 뒤)**: **(가) `pmodel run model_import --run gemma-4-12b-it --rebuild-compatible`**(spine.md §5.20 ② — 호환 완료만 다시 실행). 새 판 체크포인트·토크나이저가 관문(`model_import.roundtrip`·`tokenizer_roundtrip`)으로 자동 승격(`gate_passed`)되면 `@gate_passed` 로 읽는 하류가 「낡음(상류 판 변경)」으로 저절로 드러남 — `blend_main`·`blend_pilot` 의 `gemma-4-12b` run(토크나이저 산출 content_id 가 audit 칸으로 바뀜), A0m 측정 행(체크포인트 content_id 가 `bos` 로 바뀜). 그다음 섞기 둘 다시 → 사람 승인(`pmodel decide`) → A0m 다시 잼(D2-0716 「기준점 재측정」 — 프롬프트 id 가 같으므로 결과가 같은지가 확인 항목). (나) 승인 철회는 쓰지 않음 — 반입은 사람 승인이 아니라 관문 자동 승격이라 철회할 승인이 없고, 철회는 하류를 「막힘」으로 만들 뿐 새 판을 만들지 않음. **틈**: 구현 커밋 뒤 다시 반입 전까지 gemma-4-12b-it 반입은 「끝남(호환)」(옛 `[]` 산출이 별칭에 남음)으로 보임 — 그 사이 지시 출발 CPT 는 스위치(`experiments.gemma_lora.it_start = false`)로 꺼져 있고, 켜더라도 새 규칙의 섞기와 옛 체크포인트의 짝은 `edges.bos_prefix` 가 막음.

**시험(구현 회차 — 가짜 작은 모델·토크나이저, GPU 없음 · 목록은 구현 지시 초안)**: 양성(후처리기 BOS 없는 + 틀 머리 `{{ bos_token }}` 지시 토크나이저 fixture → 접두 `[b]`·`source`·audit 칸·③ 문장 앞 한 번) · 음성(불변 조건 ①~④ fixture 의 checkpoint.json·tokenizer-audit.json 바이트가 기준 커밋과 같음) · 규칙을 끈 대역(ⓑ 를 늘 건너뜀)이면 양성 시험이 실패 · 기록 접두를 `[]` 로 고쳐 쓴 산출 → `ckpt.forward_recomputes` 가 잡음(자기 인증 금지 v1 L10) · `source` 칸만 지운 산출 → 잡음 · 렌더 예외 틀 → `model_roundtrip_failed` · CK-14(접두 한 번)·CK-18(계열 이름 분기 없음) 그대로 통과.

**남은 선언 문구(이 회차 범위 밖 — types.toml 은 손대지 않음)**: `packages/pmodel-core/src/pmodel_core/spec/types.toml` 주석 두 곳 — 1397행 checkpoint_hf `bos{prefix_ids, add_bos_token, conflict}` 에 「+ 선택 source(chat_template_head 일 때만)」, 929행 `binidx.bos_prefixed` 의 「ckpt 와 같은 규칙(빈 문자열을 특수 토큰 포함으로 인코딩한 id)」을 「ckpt 와 같은 두 단계 규칙(ckpt.md §14.8)」으로. 둘 다 주석이라 시험 오라클(record 문자열 파싱)에 걸리지 않음.

- 다시 봉인: 이 절 밖 ckpt 코드는 바꾸지 않는다.

**구현 기록(2026-11-28, 회차 GB-1 — 봉인 예외 2 구현·다시 봉인)**:
- 바뀐 함수(이것만): `probes.py` 상수 `CONV_BOS_V1`·`BOS_SOURCE_TEMPLATE`·`BOS_PREFIX_KEY`·예외 `BosRenderError`·함수 `bos_prefix_rule(tok_dir, kind, chat_template) -> (prefix_ids, source | None)`(ⓐⓑⓒ — 생산자·재셈이 같이 부름, ⓑ 렌더는 `transformers.AutoTokenizer.from_pretrained(tok_dir, local_files_only=True).apply_chat_template(CONV_BOS_V1, tokenize=False, add_generation_prompt=False)` — eval `chatlik` 과 같은 적재 인자) · `engines/hf.py` `encode`(인자 `prefix`)·`forward_report`(인자 `prefix_ids`) · `engines/verify_hf.py` `recompute`(인자 `prefix` — 재셈의 ③-a·몸통·④ 도 같은 접두여야 기록 손실 비율과 맞음, 지시 초안 표에 없던 자리) · `cli.py` `run_import`(가중치를 들이는 경로만 — 쓰기 전 `_bos_rule` 이 산출 `tokenizer/` 와 같은 파일을 `<작업 디렉터리>/tokenizer/` 에 먼저 두고 규칙을 부름, 틀 머리면 audit 칸)·새 `_bos_rule`(렌더 실패 → `model_roundtrip_failed`, item `model.bos_prefix`)·`_bos_record`(키워드 `source` — 틀 머리면 E = [] 로 conflict)·`_build_pretrained`(키워드 `bos`) · `verify.py` `optional_key_problems`(meta_shape — bos 선택 칸 source)·`_forward_problems`(규칙을 다시 풀어 재셈에 넘기고 기록 prefix·source·체크포인트 audit 칸 대조 — ⓐ 의 어긋남 문구는 판 2 그대로)·새 `bos_audit_problems`·`tokenizer_bos_problems`·`_kind_template` · `checks.py` `postcheck`(토크나이저 산출 — 다른 검사가 통과하면 `tokenizer_bos_problems`, 검사 이름은 선언된 `tokenizer.audit_shape` 를 씀) · `tool.toml [compat]` 주석. 무작위 초기화 경로(`_build_random`)·gate·fetch·errors.py·README·meaning.py·`tokline.py`·`AUDIT_KEYS` 는 그대로.
- 「이 절 밖 산출 불변」 증명 ㉠: 기준 커밋 a06cf1b 의 git archive 사본과 고친 코드로 ckpt 시험 전체를 각각 `--basetemp` 로 돌림(둘 다 train-hf 인터프리터 있음 — 건너뜀 없음): 기준 91 통과 → 고친 코드 93 통과(새 2). 같은 시험이 만든 공통 산출 56개(파일 317)의 파일 sha·content_id·measures(벽시계·메모리 빼고) 모두 같음 — 다른 것은 새 시험의 산출 3개뿐(지시 판 Gemma 꼴 가짜 토크나이저 ⓑ 양성).
- 실 토크나이저 ㉠(파일만 읽음 — 모델 적재·GPU 없음): `output/ckpt/model-ckpt.*` 11 벌의 `tokenizer/` 와 짝 토크나이저 산출에 규칙 함수(등록부 kind·chat_template 은 각 resolved_config 의 정체성 params) — gemma-4-12b-it 만 `[2]`·`chat_template_head`(기록 `[]`), 나머지 열 벌(gemma-4-12b 두 판 `[2]` ⓐ · Qwen3·Qwen3.5 지시·기반 여덟 벌 `[]`)은 기록 값 그대로·출처 없음.
- `pmodel status --stage` 11 단계 전후(기준선 GB-c): run 44개 중 상태가 바뀐 run 0. 이유 글만 셋이 「끝남」 → 「끝남(호환 — 계약 판 2 …)」(model_import gemma-4-12b-it)·「끝남(호환 — 계약 판 11 …)」(blend_main·blend_pilot 의 gemma-4-12b — mix 짝 규칙 커밋 뒤). model_gate qwen3 셋 「낡음: 코드 판 변경」은 전후 같음.
- 시험(구현자 몫 최소): `tests/test_ckpt_bos_template.py`(빠른 1 — `_bos_record` source 칸 · 느린 1 — 가짜 지시 토크나이저 fetch → import: 접두 `[258]`·source·두 audit 칸·import 안 postcheck·단독 postcheck 둘 통과) · 재료 `tests/fx_bos_template.py`(`make_repo(src_snap, dst_snap, *, post_bos, bos_token, head_bos, head_runs, raise_in_template)` — 불변 조건 ①③④·k = 2·렌더 실패 갈래). 음성 대조·대역은 시험자(GB-T) 몫.
- 알려진 한계: 토크나이저 산출의 **단독** 재검사(dev `postcheck <tok>`)는 정체성 params 에 kind 가 없어, 칸이 있을 때만 ⓑ 조건(instruct·from_tokenizer)으로 다시 셈 — 칸을 지운 토크나이저 사본은 단독 재검사로는 못 잡음(import 안 postcheck 와 체크포인트 쪽 `ckpt.forward_recomputes` 가 잡음).
- 다시 봉인: 이 절 밖 ckpt 코드는 바꾸지 않았다.


### 14.9 봉인 예외 D2-0947 — 구조 어댑터 `gemma4`(시각 타워가 붙은 합성 구조, 텍스트 몸통만 들임)(2026-12-03, 계약 문안 — contract-designer · 구현 tool-builder)

사람 결정 D2-0947(교사 비교 실험 — 조율자가 Q2-250 (가) 승인으로 읽음). 선례 §14.7·§14.8 과 같은 꼴 — **범위 최소 · 계약 판 2 그대로 · 옛 산출 낡음 0 · 고친 뒤 다시 봉인**. 쓰는 곳: 31B 지시 모델 참고 상한 행(eval.md §43.2)과 교사 거부 표집(respgen.md §28).

**사실 ㉠(2026-12-03 이 기계 HF 캐시 `google/gemma-4-31B-it` 판 842da3794eaa0b77d5f08bae87a17459d91ff475 — config·색인·safetensors 머리만 읽음, `envs/hf-home` 과 `~/.cache` 두 캐시에 같은 아홉 파일)**:
- config `model_type = gemma4` · `architectures = [Gemma4ForConditionalGeneration]` · `text_config.model_type = gemma4_text`(60층 — 미끄럼 창 50·전체 주의 10, hidden 5,376, 어휘 262,144, 임베딩 묶임, 로짓 소프트캡 30) · `vision_config.model_type = gemma4_vision` · `audio_config = null`.
- 저장 텐서 1,188(모두 bf16): `model.language_model.*` 832(61,394,690,680 바이트) · `model.vision_tower.*` 355 + `model.embed_vision.*` 1(합 1,151,487,072 바이트) · `lm_head` 없음(묶임).
- 채팅 틀 `chat_template.jinja` sha256 = 12B 지시 모델과 같음(ae53464bf3be2580…) · `tokenizer_config.json bos_token = "<bos>"` · `tokenizer.json` 은 12B 와 다른 파일(어휘 크기 같음).
- transformers 5.19.0(train-hf)에 `Gemma4ForCausalLM`(설정 클래스 `Gemma4TextConfig` · 몸통 접두 `model` · `lm_head` ← `model.embed_tokens` 묶임)·`Gemma4ForConditionalGeneration` 이 있고, vLLM 0.28.0(infer-vllm) 등록부에 `Gemma4ForCausalLM` 이 고유 구현으로 있음(Transformers 대체 경로 아님 — 12B 의 `Gemma4UnifiedForCausalLM` 과 다른 점).

**어댑터 행(구조 표 `adapters.ADAPTERS` 에 한 항목 — 다른 세 행·함수는 그대로)**:

| 칸 | 값 |
|---|---|
| name · 등록부 `arch` | `gemma4` |
| model_types | `("gemma4",)` |
| text_config_key | `text_config` |
| text_class · reference_class | `Gemma4ForCausalLM` · `Gemma4ForConditionalGeneration` |
| rename | `model.language_model.` → `model.`(gemma4_unified 와 같음) |
| drop | `model.vision_tower.` · `model.embed_vision.` · `model.audio_tower.` · `model.embed_audio.`(음성 두 접두는 `audio_config` 가 있는 같은 구조의 판에만 있음 — 없으면 걸리는 텐서 0) |

**텍스트 전용 적재 규칙**: 지금 import 의 일반 규칙 그대로(§13.3) — 텍스트 설정(`text_config`)으로 텍스트 클래스를 짓고, rename 한 몸통 텐서만 올리며, drop 꼴은 셈에서 빼고 「떼어 낸 텐서」로 기록(`checkpoint.json` 의 adapter 기록 `dropped_patterns`), **남는 키·빠진 키·모양 불일치가 하나라도 있으면 실패**(조용한 난수 적재 금지 v1 L1). 시각 가중치는 읽지 않고 산출에 쓰지 않음. 산출 `model/config.json` 은 텍스트 설정(architectures `Gemma4ForCausalLM`) — 하류(eval·respgen·sft·cpt)는 이 체크포인트를 텍스트 모델로만 본다.

**BOS·틀**: §14.8 접두 규칙 그대로 — 지시 판(kind instruct)·`chat_template = from_tokenizer`·`bos_token` 있음·틀 머리 `<bos>` → ⓑ 로 접두 `[2]`(출처 `chat_template_head`) — 12B 지시 판과 같은 결과가 기대값(틀 바이트가 같음 ㉠). 손실 범위는 §14.7(지시 판 + ③-a 통과면 기록만) 그대로.

**반입 왕복 검사 그대로**: ③-a(래퍼 참조 `Gemma4ForConditionalGeneration` 과 텍스트 몸통의 순전파 대조 — fp32 CPU · ≤ TOL_REF) · ③ 확인 문장 · ④ 다시 올려 비트 같음 · 관문 칸. 새 검사·새 오류 이름 없음(구조가 표에 없으면 지금처럼 `arch_not_supported`, 등록부 arch ↔ config model_type 어긋남은 `arch_declaration_mismatch`).

**자원 어림(실측 아님)**: CPU fp32 로 래퍼 참조(약 326.8억 파라미터 × 4 바이트 ≈ 131 GB)와 텍스트 몸통(약 307억 × 4 ≈ 123 GB)을 함께 올리면 최대 상주 메모리 약 250~300 GB — 이 기계 2 TB ㉠(`free -g`). 12B 지시 반입 실측 최대 상주 72.9 GB·벽시계 135~206 초 ㉠(`output/ckpt/model-ckpt.gemma-4-12b-it/*/measures.json`) → 31B 는 그 약 2.6~4 배 어림. 산출 디스크 약 61.4 GB(bf16 텍스트 몸통).

**호환 선언 문안(`tools/ckpt/tool.toml [compat]` 주석 — 값 `compatible_from = 2` 그대로)**: 「봉인 예외 D2-0947: 계약 판 2 그대로. 바뀐 것은 구조 어댑터 표에 gemma4 한 항목 — 받는 arch 목록(`[parameters] model.implemented.arch`)이 넓어질 뿐, 기존 세 구조와 무작위 초기화의 판정·산출 바이트는 판 2 와 같음(고치기 전·뒤 사본으로 같은 fixture 산출 파일 sha256 대조). 낡음 없음」.

**커밋 조건(구현 회차)**: ⓐ 기존 ckpt 시험 전체 + 고치기 전 커밋의 `git archive` 사본과 고친 코드로 같은 fixture 를 돌려 공통 산출의 파일 sha·content_id·measures(벽시계·메모리 빼고) 같음 ⓑ 새 시험(가짜 작은 gemma4 꼴 — 타워 텐서를 붙인 합성 체크포인트): 양성(텍스트 몸통만 들어오고 `dropped_patterns` 에 타워 접두 · ③-a 통과) · 음성(rename 을 뺀 대역 → 기대 키 겹침 0 으로 거부 · 타워 텐서 하나를 drop 에서 빼면 「남는 키」로 거부) ⓒ `pmodel status --stage model_import/model_gate/fetch_models` 전후 낡음 0 ⓓ ckpt run 이 도는 동안 커밋 금지.

**레시피·설정(이 회차 contract-designer)**: 등록부 항목 `base_model.models.gemma-4-31b-it`(arch `gemma4` — 실키) · `fetch_models`·`model_import` 에 each_model run `ref`(목록 `base_model.model_choice.reference_upper` — 갈래 이름 `gemma-4-31b-it`). 받기는 사람 스위치 `base_model.fetch_enabled`(config.local.yaml)가 켜질 때만 — 캐시에 판의 파일이 온전히 있으면 받는 바이트 0(허브 목록 조회 한 번은 네트워크 — `fetch` 는 허브 파일 목록과 sha256 을 영수증에 적음, ㉠ 코드 `cli.run_fetch`: 캐시에 있는 파일은 `todo` 에서 빠짐 · 선례 12B 지시 영수증 `ckpt.fetch_downloaded_bytes = 0` ㉠). 캐시에 없고 허브 목록에만 있는 작은 파일(예: README)은 받을 수 있음 — 받은 바이트는 그 measure 로 확인.

- 영향받는 도구: ckpt(코드 — 어댑터 한 항목·tool.toml 주석·`[parameters]` 생성). 하류 코드 변화 없음(eval·respgen 은 체크포인트의 텍스트 설정만 읽음).
- 다시 봉인: 이 절 밖 ckpt 코드는 바꾸지 않는다.
### 14.9 봉인 예외 D2-0947(Q2-250 (가)) — 구조 어댑터 `gemma4`(시각 타워가 붙은 합성 구조, 2026-12-03 구현)

사람 결정 D2-0947(교사 비교 실험 — 조율자가 Q2-250 (가) 승인으로 읽음). 선례 §14.7·§14.8 과 같은 꼴 — **범위 최소 · 계약 판 2 그대로 · 옛 산출 낡음 0 · 고친 뒤 다시 봉인**. 목적: Gemma-4-31B-it(참고 상한·교사 후보 — eval.md §43.2)를 반입.

- **바뀐 것(이것만)**: `adapters.py` 표에 항목 하나 — `gemma4` = model_types `["gemma4"]` · `text_config_key = "text_config"`(텍스트 설정 model_type `gemma4_text`) · `text_class = Gemma4ForCausalLM` · `reference_class = Gemma4ForConditionalGeneration` · `rename = model.language_model. → model.`(gemma4_unified 와 같음) · `drop` = `model.vision_tower.*`(타워)·`model.embed_vision.*`(프로젝터)·`model.audio_tower.*`·`model.embed_audio.*`(같은 구조의 음성 갈래 — audio_config 가 있는 판에만 있음). 그 밖 코드(엔진·검사·postcheck·관문)는 한 줄도 바꾸지 않음 — 어댑터 표를 읽는 일반 경로가 그대로 받음. `tool.toml` 은 `implemented.arch` 재생성(`toolspec --write`)과 `[compat]` 주석 한 단락(`compatible_from = 2` 그대로).
- **`gemma4_unified` 와 다른 점 ㉠**(이 기계 HF 캐시 `google/gemma-4-31B-it` 판 842da379… 의 config·safetensors 머리만 읽음): 구조 표지 `gemma4`(`Gemma4ForConditionalGeneration`, transformers 5.5 로 저장) — 12B 의 `gemma4_unified` 는 입력 임베더만 붙은 통합형, 31B 는 **시각 타워**(`model.vision_tower.*` 355 텐서 — 27층 인코더·patch_embedder·std_bias/scale)와 프로젝터(`model.embed_vision.embedding_projection` 1)가 붙음. 저장 이름 = 모델 안 이름(변환표 없음 — 12B 의 vision_embedder→embed_vision 같은 바꾸기 없음). 텍스트 60층(sliding 50·full 10), full 층은 `attention_k_eq_v` 라 v_proj 가 없음(텍스트 텐서 832 = 층 텐서 830 + embed_tokens + norm), 층마다 `layer_scalar` 저장 버퍼, 출력층 묶임(lm_head 없음), 모두 bf16.
- **키 겹침(조용한 난수 적재 확인) ㉠**: 텍스트 클래스를 meta 장치로 지은 기대 키(필수 832·허용 833 — 묶인 lm_head 별칭) 대 rename 뒤 남긴 이름 — 겹침 832·빠짐 0·남음 0·모양 다름 0. rename 없이는 겹침 **0**(v1 `dsm/research/2026-10-01_gemma4_base_eligibility.md` 표의 31B-it 「그대로 0 · 뗀 뒤 832」와 같음 — 따로 잼). 작은 fixture 에서 텍스트 클래스로 래퍼를 곧바로 열면 예외 없이 빠진 86·남는 184(함정 재현).
- **토크나이저 ㉠(31B-it 대 12B-it 43c9d014)**: 어휘 262,144 같음(vocab 사전 같음) · 추가 토큰 24 개(모두 special) id·내용 같음 · 후처리기 같음(BOS 를 붙이지 않음 — 둘 다 지시 판) · `chat_template.jinja` 바이트 같음(sha256 ae53464b…) · `tokenizer_config.json` 은 `processor_class` 하나만 다름 · **병합 규칙은 31B 가 239 개 더 많음**(514,906 대 514,667 — 12B 의 병합은 모두 31B 에 같은 순서로 있고, 더 있는 것은 `MakeRect`+`InCM` 같은 코드 식별자 조각) → 드문 문자열은 두 토크나이저가 다르게 자를 수 있음(같은 id 공간이라 섞어 써도 id 범위는 같으나 **토크나이저 줄(tokenizer_line)은 다름** — 31B 반입 산출 `sha256:153206fa…`). BOS: 빈 문자열 인코딩이 비고 지시 모델이라 §14.8 규칙 ⓑ 로 틀 머리에서 `[2]`(12B-it 와 같음).
- **기존 세 구조 산출 바이트 불변 ㉠**: 기준 커밋 9a5dc9e 의 git archive 사본과 고친 코드로 ckpt 시험 전체를 같은 `--basetemp` 로 차례로 돌림 — 기준 95 통과·5 건너뜀 → 고친 코드 104 통과·5 건너뜀(새 9). 같은 시험이 만든 공통 산출 92 디렉터리(파일 506 — qwen3 fixture·가짜 이미지-텍스트 어댑터·gemma4_unified fixture·무작위 초기화·영수증·관문) 가운데 **content_id 모두 같음**, 다른 파일은 manifest 49(칸 `created`·`derivation_key` 만 — 소스 지문)·measures 49(칸 `ckpt.wall_seconds`·`ckpt.peak_rss_mb` 만). 단위 시험 `test_existing_three_adapters_unchanged` 가 세 항목 값을 글자로 고정.
- **실제 31B-it 반입 왕복 ㉠(그림자 루트 — 진짜 output 에 쓰지 않음, CPU)**: 영수증은 캐시 스냅숏을 허브 목록으로 삼는 시험용 허브(내려받기를 부르면 실패)로 — `ckpt.fetch_downloaded_bytes` 0 · 8 파일 62,578,654,714 바이트 sha256 다시 셈 112 s. import(제품 명령 그대로, 오프라인 env): **통과** — ③-a 최대 차이 **0.0** · ④ 비트 같음 · 손실 비율 **0.426**(< 0.8 — 지시 모델이지만 D2-0675 예외 없이 판정 통과, 사유 칸 없음) · 적재 보고 빠진·남는 키 0 · 몸통 30,697,345,340 / 전체 31,273,088,876(떼어 냄 575,743,536 = 1.84%) · 몸통 58 GB(13 샤드). 시간: 실행 550 s + import 안 postcheck(원본·몸통 다시 올려 다시 셈) = 전체 1,180 s(약 20 분). 메모리: 프로세스 나무 PSS 최대 154 GB(측정 `ckpt.peak_rss_mb` 180,018 MB — 최대 RSS) — 사전 점검 식(fp32 × 2 ≈ 250 GB)보다 작음. 산출 텍스트 설정 `model_type = gemma4_text`·`architectures = ["Gemma4ForCausalLM"]` — vLLM 0.28 등록부에 이 이름이 있음 ㉠(`infer-vllm` 환경 `_VLLM_MODELS["Gemma4ForCausalLM"] = ("gemma4", …)`; 실제 기동·`attention_k_eq_v` 처리는 eval 회차의 확인 몫).
- **시험**(GPU 없음 — `tests/test_ckpt_gemma4_tower.py` · 재료 `tests/fx_gemma4_tower.py`): 빠른 2(어댑터 값 ↔ 31B 머리 이름 꼴 · 기존 세 항목 글자 고정) · 느린 7(가짜 gemma4 — 시각·음성 타워·프로젝터, sliding·full 혼합, full 층 v_proj 없음, 묶인 출력층, 확인 문장을 외운 몸통: 함정 재현 · 몸통 꺼내기(떼어 낸 네 접두·매개변수 수 = torch 셈) · 텍스트 설정·③④·기준 손실 · 음성 넷 — ① 텍스트 텐서 하나를 뺀 스냅숏 → 쓰기 전 「빠진 키 1개」 거부 ② rename 없음 → 빠진 키 ③ 타워를 떼지 않는 대역 → 남는 키 ④ 텍스트 몸통이 오류 없이 난수로 올라오는 대역 → ③-a). 시험의 음성 대조 ㉠: 사본에서 drop 의 `vision_tower` 꼴을 지우고 qwen3_5 drop 의 `mtp` 를 지우면 빠른 시험 둘 다 실패.
- **남은 것(이 회차 밖)**: `recipes/police/config.yaml` 등록부 머리 주석(338행 「지금 받는 값은 qwen3·qwen3_5·gemma4_unified」)과 31B-it 항목 초안의 arch 주석 — contract-designer 몫(실키 이동과 함께). fetch 는 캐시에 파일이 다 있어도 허브 목록 조회(네트워크 1회)를 하고 내려받기만 건너뜀 — 사람 스위치 `base_model.fetch_enabled` 가 거짓이면 영수증이 생기지 않아 import 가 막힘(설계 그대로).
- 다시 봉인: 이 절 밖 ckpt 코드는 바꾸지 않았다.
