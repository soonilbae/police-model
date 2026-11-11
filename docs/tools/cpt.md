# cpt — 추가 사전학습(`train`) — 계약 판 1(세로 한 줄 몫: tiny CPT)

> 설계 [`architecture.md`](../design/architecture.md) §4(cpt 행)·§6.2(tool.toml 예시)·§6.4·§9·§9.x·§11, 결정 D2-0029(예산 단위 = 토큰)·D2-0031(비결정 도구는 시드 필수)·D2-0127(모델은 config, 전체 파라미터 학습만)·D2-0147·D2-0171(이 서버 GPU, 이 과제 전용)·D2-0172·Q2-110(본 학습 인프라 미정)·D2-0177. 공통 규약 [`docs/design/vertical-slice.md`](../design/vertical-slice.md)(「공통 §A…」).
>
> **정본의 갈래**: `tools/cpt/tool.toml`(구현됨 — 처음 초안은 §8), types.toml `checkpoint_native`·`train_trace`(판 1)·`binidx`(입력 요구). 값은 config `cpt.tiny_wiring`(배선용 tiny 값 — 사람 결정 값 아님)·`compute.*`·`base_model.training_method`. **상태(2026-10-23 계약 되돌림 3회차 뒤)**: 계약 판 1 — **구현됨**(`tools/cpt/`, 이 문서 끝의 구현 절), 합성 fixture 시험 `tests/vslice/`, 실제 원천 표본 실행(파일럿) 전 — GPU 단계 환경 준비(vertical-slice §A2.1) 뒤. 바뀐 결정은 `docs/design/vertical-slice.md` §A12.1·§A12.2.

## 1. 하는 일 — 판 1 과 뒤로

| 판 1(지금) | 뒤로(설계의 나머지) |
|---|---|
| binidx(mix) + checkpoint_hf(ckpt — 판 1 은 무작위 초기화 tiny) → 엔진 **hf**(transformers + torch, GPU 1장, 단일 프로세스)로 짧은 학습: 고정 순서 시드로 문서를 섞어 이은 토큰열을 seq_len 조각으로, 선형 예열 → 선형 감쇠(0까지), 토큰 상한 = `budget_tokens`. 결정 조건(공통 §A6)을 언제나 켬. 최종 체크포인트(checkpoint_native, 꼴 hf) + 학습 기록(train_trace — 스텝 손실·데이터 순서) | phase `anneal`·`stable`·`lc`(재워밍·감쇠 바닥 probe — config `cpt.decay_floor`; **구간별 QA 밀도(처음 80% 와 학습률 감쇠 구간 20% 의 붙는 글 1,000 토큰당 양 — `cpt.instruction_mix_per_1k_source_tokens`, D2-0212 ③)가 성립하려면 순서 섞기를 구간 안에서만 함** — 판 1 처럼 전체 문서를 한꺼번에 섞으면 구간 경계가 무너짐; 다음 판 안건, 계획 점검 2차 C20), **원문 뒤에 붙인 QA 묶음 보존**(사람 결정 D2-0210 ②·D2-0211 — mix 가 「원문+QA」를 한 문서로 내면 §3 의 문서 단위 순서 섞기가 둘을 떼지 않음; 다음 판에서 시험으로 확인, 붙이는 일 자체는 mix 안건), 중간 체크포인트(`intermediate`, many)와 track, 문서 간 attention 마스킹·packing, 다중 GPU(FSDP2 — **§13 에서 구현됨**, D2-0425·D2-0426)·Automodel·Megatron 엔진, 재개(체크포인트 조각 단위), Easy-BPB·MFU measure, 본 예산(`cpt.budget_tokens` — 사람 결정 대기), 학습 장소와 `cross_border_process` 대조(국외 실행기면 거부 — ingest.md §12.10.2 train·spine 안건), 주 모델 크기 메모리 실측(D2-0172 로 취소 — Q2-110 뒤) |

## 2. 입력과 출력

| 소비(역할: 타입) | 산출(역할: 타입) |
|---|---|
| `train`: binidx, action `train`, carries · `init`: checkpoint_hf, carries | `final`: checkpoint_native(`checkpoint.json.format = "hf"`, `init = {mode: continued, from_content_id: <init>}`) · `trace`: train_trace. 둘 다 parents = train·init(carries) — rights = 두 입력의 최솟값(예: 법령·판례·행정규칙의 `release_weights = deny` 가 그대로 내려옴). **`init` 는 `checkpoint_hf` 또는 그 `is_a` 하위**(D2-0244 — `checkpoint_native` 가 `is_a checkpoint_hf` 이므로 이전 산출로 이어 학습하는 길이 열림. 코드 판은 그대로, spine 타입 대조가 받음) |

- **간선**: `binidx.blend_json.tokenizer_line` = `init` 의 tokenizer_line(precheck `edges.tokenizer_line` — 설계 §6.4) · `seq_len` ≤ init `dims.max_seq`(`edges.seq_len`) · **판 2(D2-0419)**: `binidx.blend_json.bos_prefix_ids`(칸이 없으면 `[]`) = `init` 의 `checkpoint.json bos.prefix_ids`(`bos` 칸이 없으면 `[]`)(precheck `edges.bos_prefix` — 문서 머리 BOS 접두, mix.md §15).

## 3. 규칙(판 1)

1. **데이터 순서**: blend 의 데이터셋·문서(docs.jsonl.zst 순서)마다 열쇠 `<dataset>:<index>` 를 `sha256("order:<seed>:<열쇠>")` 오름차순으로 놓고 그 순서로 토큰을 이어 붙인 열(문서마다 문서 구분 토큰으로 끝남 — binidx 요구. precheck `edges.doc_sep` 가 blend.json 의 `doc_sep_id` = init 의 tokenizer audit `doc_sep_id` 인지 봄 — 실패 오류 이름은 `edges_tokenizer_mismatch` 를 같이 씀(메시지가 doc_sep 을 적음), D2-0189 ⑩·D2-0194 ⑧)을 `seq_len` 조각으로 자름(마지막 모자란 조각은 버림 — `cpt.tail_tokens_dropped`). 데이터셋 무게는 판 1 에서 순서에 쓰지 않음(blend_rule natural = 자연 몫 그대로). 스텝 수 = `floor(budget_tokens / (seq_len × micro_batch × grad_accum))`, 열이 모자라면 그만큼만(`cpt.data_exhausted = true`, 반복 epoch 없음 — epoch 상한은 뒤로). `limit` 이면 스텝 수 = min(위, limit).
2. **학습**: init 가중치를 fp32 로 읽어 bf16 autocast(`dtype`), AdamW(β 0.9·0.95, ε 1e-8, 가중치 감쇠 0.1 — 도구 상수 `OPT_V1`), 기울기 자르기 1.0, 예열 `warmup_steps` 선형 → `decay = linear_to_zero`. 레이블 = 입력을 한 칸 민 것(조각 안), 문서 경계 마스킹 없음(판 1 — 뒤로).
3. **결정 조건**(공통 §A6 ①~⑤) — 도구 `__main__` 첫 줄에서 `CUBLAS_WORKSPACE_CONFIG` 를 env 에 넣고 그 뒤 torch import. `cpt.determinism = {cublas_workspace, deterministic_algorithms, cudnn_deterministic, cudnn_benchmark_off, single_device: true, ok}`.
4. **장소**: 도구는 파라미터의 `<output>/…` 자리표시를 env `PMODEL_OUTPUT` 의 루트로 바꿔 읽을 뿐 기계 경로를 알지 않음 — 실행기 local·ssh(spine)와 config `compute` 값만으로 장소가 바뀜(Q2-110). GPU 는 `CUDA_VISIBLE_DEVICES` 의 첫 장(spine·운영자 env — 파라미터 아님, 정체성 밖). `compute.gpus` 는 `gpus` 파라미터(장비 선언 — `num_gpus` 의 상한 검사)로만 읽음. 몇 장으로 학습하는지는 `num_gpus`(기본 1 = 한 장만 씀, ≥ 2 는 §13).
5. **메모리 사전 검사**(설계 §9.x): 필요 ≈ 매개변수 수 × 16바이트 + 활성값 여유(판 1 식 = `seq_len × micro_batch × vocab_size × 4바이트 × 3`(로짓·소프트맥스·기울기) + `seq_len × micro_batch × hidden × layers × 34바이트`) — 그 값이 `gpu_memory_gb × (1 − headroom_share)` 를 넘으면(`headroom_share` 기본 0.10 = 옛 「90%」 — **D2-0429 로 상수가 파라미터가 됨, §14**) `gpu_memory_insufficient`(「micro_batch 나 seq_len 을 줄입니다 — config cpt.tiny_wiring, 또는 모델을 바꿉니다」). 실측 대조: 조율자 측정(hidden 512·층 4·어휘 248,128·seq 512 × 배치 8 에서 할당 14,098 MiB — `work/research/2026-10-23_vslice_env/` 를 직접 확인)에 식이 ±30% 안인지 시험 CP-06(감사 재계산은 1% 안 ㉢).
6. **산출**: `final/model/`(save_pretrained, bf16 safetensors)·`tokenizer/`·`tokenizer-audit.json`(init 에서 바이트 그대로)·`checkpoint.json{step, tokens_seen, …}`, `trace/trace.jsonl`·`data_order.json{seed, order_rule: "sha256-doc-1", sequences, first_sha256(첫 조각 토큰 바이트), order_sha256(열쇠 순서 전체)}`.

## 4. 파라미터(계약 판 1)

`pmodel_cpt.params:TrainParams`.

| 이름 | 꼴 | 필수·기본 | 출처 | 뜻 |
|---|---|---|---|---|
| `train` · `init` | `{ref, content_id, path}` | 필수 | spine | §2 |
| `engine` | enum `hf`·`automodel`·`megatron` | `hf` | 도구 기본값 | 구현 값 `hf` |
| `schedule` | `{budget_tokens: int ≥ 1, seq_len: int ≥ 8, micro_batch: int ≥ 1, grad_accum: int ≥ 1, lr_peak: float > 0, warmup_steps: int ≥ 0, decay: enum linear_to_zero, seed: int ≥ 0, dtype: enum bf16·fp32}` | 필수 | config `cpt.tiny_wiring`(본 CPT 는 그 회차에 본 키로) | §3 |
| `training_method` | enum `full`·`lora` | 필수 | config `base_model.training_method` | 구현 값 `full`(D2-0127) |

- config `base_model.primary` 가 null 이어도 판 1 은 돔: init 체크포인트의 `checkpoint.json.init.mode = random`(등록부 `kind = random_init`)이면 배선 시험으로 보고 primary 를 보지 않음(config 주석·D2-0177 ⑫). init 이 사전학습 가중치(`pretrained`)면 primary·revision 규칙대로 거부(뒤로 — 그 판에서 precheck `params.model_registered`).
| `gpus` · `gpu_memory_gb` | int ≥ 1 · int ≥ 1 | 필수 | config `compute.gpus`·`compute.gpu_memory_gb` | §3 ⑤ |
| `headroom_share` | float, 0 이상 1 미만 | 0.10 | config `compute.train_memory_headroom_share` | **§14**(D2-0429, **구현 전** — 지금 코드는 상수 `MEMORY_SHARE = 0.9`): 메모리 사전 검사가 장당 메모리에서 활성값·조각 여유로 남기는 몫(= 옛 0.9 의 자리). `cache_ignore` — 값이 정체·실행 키에 들지 않음 |
| `num_gpus` | int ≥ 1 | 1 | 레시피에서 config `compute.gpus` 를 실을 수 있음(`params_from_config: num_gpus: compute.gpus`) | **§13**: 1 = 한 장(지금 경로 그대로), ≥ 2 = FSDP2 분할 학습. `gpus`(장비 선언) 이하이고 `micro_batch × grad_accum` 이 나누어떨어져야 함. 기본값이면 params 해시에서 빠짐 |
| `activation_checkpointing` | bool | false | — | **§13**: 활성값 체크포인팅(메모리 ↓·속도 ↓). 기본값이면 params 해시에서 빠짐 |
| `limit` | int ≥ 1 \| null | null | spine | 최대 스텝(공통 §A3) |
| `log_level` | enum | `info` | — | cache_ignore. `num_workers` 는 비결정 도구라 두지 않음(설계 §6.2) |

## 5. precheck · postcheck

- precheck: 공통 §A5(입력 경계 검사는 binidx·checkpoint_hf 의 checks ∪ requires — `binidx.exclusions_applied`·`checkpoint.tokenizer_line_matches` 포함) + `edges.tokenizer_line` · `edges.bos_prefix`(판 2 — blend 의 문서 머리 BOS 접두 ≠ init 체크포인트 `bos.prefix_ids` 이면 `edges_tokenizer_mismatch`; 칸이 없으면 둘 다 `[]` 로 읽음) · `edges.seq_len` · `tokenizer.probes_match` · `params.implemented`(engine·training_method) · `env.engine_present` · `env.gpu`(torch.cuda 가 보이고 장치 ≥ 1 — `gpu_unavailable`) · `env.memory_estimate`(§3 ⑤) · `rights.train_allowed`.
- postcheck `final`: types `checkpoint_native` checks ∪ requires + `cpt.trace_matches`(checkpoint.json 의 step·tokens_seen = trace 마지막 줄) · `cpt.ledger_closure`(토큰 장부 `in = out + Σ dropped` — §6, D2-0191 ③) · `cpt.finite_weights`(가중치에 NaN·inf 없음) · `cpt.no_absolute_paths` · 공통 셋. `trace`: types `train_trace` checks + `cpt.order_recompute`(binidx 에서 순서를 다시 계산해 `order_sha256`·`first_sha256` 같음) · 공통 셋.

## 6. measures

`cpt.tokens_seen`·`cpt.steps`·`cpt.loss_first`·`cpt.loss_final`·`cpt.data_exhausted`·`cpt.tail_tokens_dropped`·`cpt.memory_estimate_gb`·`cpt.peak_gpu_mb`·`cpt.determinism`·`cpt.ledger`(단위 = 토큰: `in` = binidx 토큰, `out` = 학습한 토큰, `dropped{beyond_budget, tail}`)·공통 §A3 넷(`cpt.extrapolated_full` 의 기준 = 스텝 선형). 설계 §6.2 예시의 `cpt.easy_bpb`·`cpt.mfu`·`cpt.wall_hours` 는 뒤로(`wall_seconds` 로 대신).

## 7. 오류

공통 §A5 + `engine_missing`·`gpu_unavailable`·`gpu_memory_insufficient` + `oom`(resource, 실행 1 — 「micro_batch 를 절반으로 — config cpt.tiny_wiring.micro_batch」) · `nan_loss`(data, 1 — 「손실이 NaN — 같은 명령을 `--limit 1` 로 돌려 첫 조각을 봅니다(trace 의 first_sha256)」) · `edges_tokenizer_mismatch`(input, 2).

## 8. tool.toml 초안

```toml
[tool]
name = "cpt"
version = "0.1.0"
contract_version = 1
determinism = "nondeterministic"       # 다른 GPU·드라이버에서는 비트가 갈릴 수 있음. 같은 기계·이미지에서는 결정 조건으로 content_id 같음(공통 §A6)
seeded = true
image = "pmodel/train-hf"
entry = "pmodel_cpt.cli:main"
precheck = "pmodel_cpt.checks:precheck"
postcheck = "pmodel_cpt.checks:postcheck"
params_model = "pmodel_cpt.params:TrainParams"
commands = ["train"]
dev_commands = ["postcheck", "toolspec"]
network = false
cache_ignore = ["log_level"]

[run]
protocol = 1

[source]
include = ["tools/cpt/src"]

[engines.hf]
image = "pmodel/train-hf"

[resources]
gpus = 1

[[consumes]]
type = "binidx"
role = "train"
required = true
carries_rights = true
action = "train"

[[consumes]]
type = "checkpoint_hf"
role = "init"
required = true
carries_rights = true

[[produces]]
type = "checkpoint_native"
role = "final"
provenance_class = "derived"
parents = [{ role = "train", from = "train", carries_rights = true }, { role = "init", from = "init", carries_rights = true }]
postcheck = ["checkpoint.files_present", "checkpoint.meta_shape", "checkpoint.tokenizer_line_matches", "cpt.trace_matches", "cpt.ledger_closure",
             "cpt.finite_weights", "cpt.no_absolute_paths", "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[[produces]]
type = "train_trace"
role = "trace"
provenance_class = "derived"
parents = [{ role = "train", from = "train", carries_rights = true }, { role = "init", from = "init", carries_rights = true }]
postcheck = ["trace.shape", "trace.data_order", "cpt.order_recompute", "cpt.no_absolute_paths",
             "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[precheck]
items = ["params.outdated", "params.schema", "params.implemented", "inputs.manifest", "inputs.not_sample", "inputs.boundary_recheck",
         "edges.tokenizer_line", "edges.bos_prefix", "edges.seq_len", "tokenizer.probes_match", "upstream.revoked", "rights.train_allowed",
         "env.engine_present", "env.gpu", "env.memory_estimate", "output.dir_writable", "output.by_key"]

[measures]
names = ["cpt.tokens_seen", "cpt.steps", "cpt.loss_first", "cpt.loss_final", "cpt.data_exhausted", "cpt.tail_tokens_dropped",
         "cpt.memory_estimate_gb", "cpt.peak_gpu_mb", "cpt.determinism", "cpt.ledger", "cpt.sample", "cpt.extrapolated_full",
         "cpt.wall_seconds", "cpt.peak_rss_mb"]

[errors]   # 공통 §A5 + §7

[smoke]
max_seconds = 60                       # smoke = CPU·합성 binidx·dims 최소 등록부(hidden 32·layers 1), torch 있는 환경에서만 — 없으면 건너뜀 표시(gpu 표지 시험은 nightly)
network = false
```

- `[resources].gpus = 1` 은 실행기의 「GPU 단계」 표시(spine `compute.gpu_sharing` 점검 안건)에 쓰임. 단위 수준 실행 줄 구분은 v1 교훈(단위 gpu 는 상속 안 됨)을 따라 spine 이 이 값을 그대로 봄.
- 엔진 import 는 `engines/hf.py` 함수 안(공통 §A2).

## 9. 수용 시험(CP)

| # | 시험 | 음성 대조 |
|---|---|---|
| CP-01 | (gpu) fixture binidx + tiny init 으로 `limit` 없이 수십 스텝 → 두 산출물, loss_final < loss_first(배선 확인일 뿐 품질 주장 아님) | — |
| CP-02 | (gpu) **재현성**: 같은 기계에서 두 번 → `final`·`trace` content_id 같음(VL-07) | `PMODEL_CPT_BREAK=nondeterministic` → 가중치 sha256 이 달라 시험이 잡음 |
| CP-03 | tokenizer_line 이 다른 init → `edges_tokenizer_mismatch`(GPU 없이 precheck 만으로) | — |
| CP-04 | `binidx.exclusions_applied` 를 어긴 binidx(blocklist parent 없음) → 입력 경계 검사 거부(VL-04) | — |
| CP-05 | rights.train = deny 인 binidx → `rights_action_denied` | — |
| CP-06 | 메모리 식이 조율자 실측(14,098 MiB)에 ±30% 안, `gpu_memory_gb` 를 작게 준 실행 → `gpu_memory_insufficient`(GPU 없이) | — |
| CP-07 | workspace 환경(torch 없음)에서 entry·checks·params import 됨, 실행 → `engine_missing` | 엔진을 최상위 import 한 사본 → 계약 시험 실패 |
| CP-08 | `cpt.order_recompute`: data_order 의 순서를 바꾼 trace → 실패 | — |
| CP-09 | 표본(`--limit 3`) → 3 스텝, status.sample.json, 승격 거부 | — |

## 10. 선행 연구 비교

가장 가까운 것: SaulLM·Mix-CPT·Chen et al.(ACML 2025)의 법률 CPT(정본 `docs/research/2026-10-22_related-work-by-stage.md` §7). 판 1 은 무작위 초기화 tiny 모델의 **배선 시험**이라 이들과 비교할 주장이 없음 — 주장 범위: 「CPT 산출물이 데이터 순서·시드·권리·계보와 함께 재현 가능하게 기록됨」. 결정 조건(cuBLAS 작업 공간·결정 알고리즘)은 PyTorch 재현성 문서의 표준 절차.

## 11. 구현 지시(tool-builder)

- 자리 `tools/cpt/`, 이미지 train-hf(`envs/train-hf` — spine 요구 S3), workspace 멤버(의존 pydantic·zstandard 만), torch·transformers 는 `engines/hf.py` 함수 안 import(`# noqa: PLC0415`).
- v1 선독: `dsm/pipeline/stages/s09_pretrain/`(학습 고리·기록 — 가져옴; 외부 GPU·ssh 가정 — 버림).
- 결정 조건은 조율자 탐침 스크립트 `scripts/research/2026-10-23_vslice/env_probe_train.py` 를 직접 확인해 같은 순서로.
- `containers/train-hf` lock 에 zstandard 추가(공통 §A2 — 구현 몫).

## 12. 구현 기록(판 1 — 2026-10-23, 게시판 27번 구현 C)

> 계약 본문은 바꾸지 않았습니다. 아래는 설계 범위 안의 구현 결정과 실측입니다.

- **자리**: `tools/cpt/` — `binidx`(MMIDIDX 읽기·경계 검사·데이터 순서, 순수 파이썬)·`ckcheck`(체크포인트 경계 검사 사본)·`engines/hf`(학습)·`checks`·`cli`.
- **설계 범위 안의 결정**: ① 학습률 = 스텝 s(1부터)에서 s ≤ warmup 이면 peak·s/warmup, 그 뒤 peak·(T−s)/(T−warmup) — 마지막 스텝에서 0, `limit` 실행도 전체 T 의 앞 N 스텝(같은 설정의 앞부분) ② trace 줄의 `tokens` = 그 스텝까지 누적 학습 토큰(→ `cpt.trace_matches`) ③ `first_sha256` = 첫 조각 토큰을 int32 little-endian 으로 쓴 바이트의 sha256, `order_sha256` = 열쇠 `<dataset>:<index>` 를 순서대로 `\n` 으로 이은 UTF-8 의 sha256 ④ 손실 장부 `dropped.beyond_budget` 은 예산·limit 밖 둘 다(닫힌 사유 목록이 둘뿐) ⑤ 가중치 감쇠는 모든 매개변수에 0.1(OPT_V1) ⑥ binidx 의 `datasets[].path` 는 Megatron 접두(`data/<이름>`)로 읽음 — 확장자를 붙여 적어도 접두로 ⑦ `binidx.doc_role_allowed` 의 허용 목록은 binidx resolved_config 의 `context_to_cpt`(true 면 qa_context 추가) ⑧ `binidx.exclusions_applied` 의 남은 적중 measure 이름 = `<binidx 생산 도구>.blocklist_residual` ⑨ 표본 외삽 = 고정 몫(적재·검사·저장) + 첫 스텝 초 + (전체 − 1) ÷ 둘째 스텝부터의 초당 스텝(3 스텝 표본 → 48.9초, 실제 전체 48.8초 ㉠ — 옛 「학습 초 × 비례」 식은 첫 스텝 예열을 불려 1,191.9초였음, data-engineer 지적) ⑪ `PMODEL_CPT_BREAK` 실행은 캐시 포인터를 쓰지 않고 캐시를 재사용하지도 않음(정상 실행이 음성 대조 산출물을 재사용하지 않게) ⑫ 가중치 파일 권한을 다른 파일과 같게(umask 기준 — save_pretrained 가 600 으로 남김) ⑩ 메모리 사전 검사의 GB = 10⁹ 바이트.
- **실측 ㉠(2026-10-23, A100 80GB 한 장)**: tiny-wiring init(1.41억) + 합성 binidx(2,175,186 토큰, 7,000 문서) · seq 512 × 배치 8 · 예산 2,000,000 → 488 스텝, 11.8 스텝/초(결정 조건 끔 12.7 — 약 7% 비용), 최대 GPU 할당 14,158 MiB(사전 추정 14.729 GB = 14,047 MiB, −0.8%), 손실 12.52 → 6.04, 벽시계 49초. 다른 출력 루트 두 번 → final·trace content_id 같음. `PMODEL_CPT_BREAK=nondeterministic` 두 번 → 가중치 sha256 서로 다름(음성 대조). **주의**: 이 실측은 train-hf 에 zstandard 가 없어 `.jsonl.zst` 읽기만 미리 푼 사본으로 바꾼 시험 대역(scratch, 제품 아님)으로 돌렸음.
- **v1 에서 가져온 것/버린 것**(`dsm/pipeline/stages/s09_pretrain/`, `dsm/tools/train/`): 가져옴 — fp32 마스터 + bf16 autocast, 토큰 회계는 실제 id 수로. 버림 — 외부 GPU·ssh 가정, 계약에서 값을 읽어 오는 고리(값은 spine 파라미터만), stub 엔진.
- **2회차(2026-10-23, D2-0189 ⑩⑬·D2-0191 ③)**: precheck `edges.doc_sep`(blend.json `doc_sep_id` = init audit `doc_sep_id`, 다르면 `edges_tokenizer_mismatch`), binidx 의 EOS 종결 검사도 `doc_sep_id` 로; postcheck `cpt.ledger_closure`; 시험 손잡이는 `knobs.py` 한 자리에서 읽고 켜지면 `cpt.test_knobs = {env: 값}`(꺼지면 null)·캐시 포인터 안 씀·캐시 재사용 안 함; `input_is_sample` 문구·회복은 `--limit`. `tools/cpt/README.md`.
- **3회차(2026-10-23, D2-0194 ①③④⑤⑦)**: `scripts/setup/train_hf_env.sh`(파이썬 3.12 → envs/train-hf 오프라인 동기화 → 확인; 캐시에 없는 휠이 있으면 `uv sync --dry-run` 의 「Would download」로 미리 알고 환경을 건드리지 않은 채 목록과 「사람 승인 필요」를 알리고 끝 코드 4 — 이 기계는 zstandard 0.25.0 하나로 4 ㉠). recovery 문안: `engine_missing` = §A2.1 문안 + 확인 의존 목록(zstandard 포함), `gpu_memory_insufficient`·`oom` = 「config.local.yaml 에 `cpt.tiny_wiring.micro_batch: <값>`」, `param_value_not_implemented` = §A5 꼴. 외삽 = `{basis{by: 토큰, ratio = 전체 ÷ 표본 스텝, inherited}, wall_seconds, peak_rss_mb, memory_rule: streaming, base_rss_mb}` — 스스로 고른 비율이면 시간은 고정 몫 + 첫 스텝 + 나머지 ÷ 초당 스텝(3 스텝 표본 → 48.9초 ㉠, 단순 비례면 첫 스텝 예열이 162배로 불어남), 비율 1 이고 입력이 표본이면 상류 비율 이어받음. 장부 `unit` = 「토큰」, 뜻 문구는 「단위 = 토큰」으로 시작. `--precheck-only` 실패 → `<run_dir>/precheck.json`.
- **판 2(2026-11-10, D2-0419 — 문서 머리 BOS 접두, mix 판 5 의 짝)**: ① precheck `edges.bos_prefix` — blend.json `bos_prefix_ids`(없으면 `[]`) ≠ init `checkpoint.json bos.prefix_ids`(없으면 `[]`)이면 `edges_tokenizer_mismatch`(학습 데이터와 체크포인트가 기대하는 접두가 다른 채 시작하지 못함; `bos` 칸이 없고 blend 접두도 비면 통과 — 기존 tiny 산출물). ② binidx 경계 재검사에 `binidx.bos_prefixed` — blend 접두 칸의 꼴과 모든 문서가 그 접두로 시작함(types.toml requires). ③ **산출 `checkpoint.json` 이 init 의 `declaration`·`bos` 를 값 그대로 이어 적음**(init 에 없으면 칸도 없음 — 감사 F1: 전에는 9개 키만 새로 써서 둘이 탈락했음) — 학습 뒤 체크포인트를 읽는 eval 이 같은 접두를 프롬프트 머리에 붙이고(이어 적지 않으면 CPT 한 Gemma 가 BOS 없이 평가됨 — D2-0418 의 반대편), 산출을 다시 init 으로 쓰는 다음 학습의 precheck `edges.bos_prefix` 가 접두를 읽을 수 있게(ckpt.md §12.1 「cpt 가 낸 체크포인트는 init 의 선언을 그대로 이어받음」). **이어 싣지 않는 칸**: `source`·`text_body`·`roundtrip` — 반입 때의 출처·측정이라 학습한 가중치에는 낡은 주장이 됨(계보는 `init.from_content_id`). ④ 종료 검사 **`cpt.declaration_inherited`**(ckpt.md §12.1·§13 이 `checkpoint.declaration_inherited` 라는 이름으로 적은 간선 검사 — 코드에 없었음. 타입 사전·공통 범위 밖 이름은 도구 접두를 써야 하는 계약 시험 규칙(`test_postcheck_covers_type_boundary_checks`)에 맞춰 `cpt.` 접두로 지음 — ckpt.md 의 이름 정리는 contract-designer 몫) — final 의 `declaration`·`bos` = init 의 값(init 에 없으면 산출에도 없음), 입력 init 을 출력 루트에서 못 찾으면 실패. 학습(토큰 순서·손실·가중치)은 그대로. **미결(측정 뒤 결정 — 파일럿, 이번에 정하지 않음)**: cpt 는 문서를 이어 붙인 뒤 `seq_len` 으로 자르므로 **학습 시퀀스 대부분의 첫 토큰은 BOS 가 아님**(접두는 문서 머리에만). 시퀀스 첫 위치의 BOS 규칙(청크 경계를 문서 시작에 맞춤 / 청크마다 BOS 강제 / 현상 유지)은 base Gemma 에서 「문서 중간부터 시작하는 시퀀스」의 앞 k 토큰 손실을 BOS 유무로 비교한 뒤 정함(원칙 10 — 감사 F2-4, 근거 work/p3-gemma-audit/REPORT.md). 판 올림 1 → 2, `[compat] compatible_from = 1` 유지 — 근거: 접두가 같은 입력의 산출은 판 1 과 바이트 같고, 전제는 「`bos`·`declaration` 이 기록된 init 으로 만든 옛 cpt 산출물이 output/ 에 없음」(있으면 그 산출물은 두 칸이 탈락한 채 호환으로 재사용됨)(조율자 확인 — 지금 cpt 산출물은 tiny-init 뿐, 그 checkpoint.json 에 bos·declaration 없음 ㉠ output/cpt·output/ckpt/tiny-init). **v1 에서**: `train/run.py` 의 BOS 주석(후속으로 미룸)을 이어받아 결정(mix.md §15.6).


## 13. 분할 학습 — GPU 여러 장(FSDP2), `num_gpus ≥ 2`(2026-11-11, 사람 결정 D2-0425·D2-0426)

> 계약 판은 올리지 않았습니다(`contract_version = 2`, `[compat] compatible_from = 1` 유지 — §13.6). 새 파라미터 두 개와 엔진 분기를 더했고, 기본값에서는 산출이 바뀌지 않습니다. 코드: `engines/fsdp.py`(분할 학습)·`engines/hf.py`(분기)·`checks.py`(메모리 식)·`params.py`. 시험: `tools/cpt/tests/test_cpt_fsdp.py`.

**왜**: 본 학습·후보 비교 학습은 H200 141GB × 2 에서 8B·9B·12B 전체 파라미터 추가 사전학습을 한다(D2-0425·D2-0426). 지금 경로(`hf.py` 단일 프로세스)는 파라미터당 약 16 B(fp32 가중치 4 + 기울기 4 + AdamW 두 상태 8)가 한 장에 다 들어가야 해서 약 4.5B 가 한계다.

### 13.1 구조 — 도구는 여전히 한 프로세스로 불린다

1. `num_gpus = 1`(기본): 지금 경로 그대로(`hf.train` 의 단일 프로세스, `cuda:0`). 코드 줄·산출 바이트가 판 변경 전과 같다(§13.6 의 대조). `activation_checkpointing = true` 일 때만 이 경로에서도 `gradient_checkpointing_enable(use_reentrant=False)` 를 켠다.
2. `num_gpus ≥ 2`: 도구 프로세스(부모)가 순위 프로세스 `num_gpus` 개를 `python -P -m pmodel_cpt.engines.fsdp <spec.json>` 으로 띄운다(`torch.multiprocessing.spawn` 이 아닌 자체 띄우기). 이유: spawn 은 부모의 `__main__`(= `python -m pmodel_cpt` 최상위)을 순위마다 다시 실행하고, 부모가 죽으면 GPU 를 쥔 고아가 남는다(v1 의 일꾼 고아 사고와 같은 모양). 여기서는 ① 순위 프로세스에 `PR_SET_PDEATHSIG(SIGKILL)` — 부모가 죽으면 같이 죽음 ② 한 순위가 비정상 종료하면 나머지를 즉시 정리(집합 연산에서 멎어 있을 것) ③ `-P` 로 작업 디렉터리의 같은 이름 파일이 표준 모듈을 가로채지 못하게 한다.
3. 순위 r 은 `cuda:r`(부모의 `CUDA_VISIBLE_DEVICES` 안의 r 번째 장), 백엔드 nccl, 만남은 파일(`file://<임시>/rendezvous` — 포트 경쟁 없음). 부모는 토큰열 `stream[: steps_run × micro_batch × grad_accum × seq_len]` 을 int32 임시 파일로 내리고 순위가 mmap 으로 읽는다(순위마다 열 전체를 메모리에 올리지 않음). 임시 자리는 출력 루트의 `_tmp-fsdp-<uuid>/`(ArtifactWriter 임시와 같은 접두 — 산출물 목록·색인에서 빠짐)이고 끝나면(실패해도) 지운다.
4. **순위 0 만** 가중치·결과 JSON(`result.json`)을 쓴다. trace·`data_order.json`·`checkpoint.json`·manifest·measures 는 지금처럼 부모(도구)가 쓴다 — 도구는 다른 단계 상태를 바꾸지 않고 postcheck 를 통과해야 manifest 를 쓴다(D2-0048).
5. 실패: OOM → 계약 오류 `oom`, 손실 NaN → `nan_loss`(전 순위가 같은 값을 보므로 같은 스텝에 모두 던짐), 그 밖 → `internal_error`(원인 순위의 트레이스백을 앞에, 「상대가 끊김」류 2차 오류는 뒤에). 순위 프로세스는 남지 않는다.

### 13.2 데이터·손실 — 한 걸음의 전체 토큰 수·순서는 num_gpus 와 무관

- 한 걸음의 전체 시퀀스 = `micro_batch × grad_accum`(= G). 순서대로 놓고 순위 r 이 **연속한 G ÷ num_gpus 개**를 맡는다. G 가 num_gpus 로 나누어떨어져야 한다(`params.schema` 검사 — 어긋나면 `param_invalid`). 또 `num_gpus ≤ gpus`.
- 장은 자기 몫을 **최대 `micro_batch` 시퀀스씩** 잘라 돌린다(`chunk = min(micro_batch, G ÷ num_gpus)`) — 장당 활성값은 한 장 학습 때와 같거나 작다. 몫이 `micro_batch` 로 안 나뉘면(예: 몫 3, micro_batch 2 → 2 + 1) 마지막 조각이 작아지므로 **시퀀스 수로 가중**해 `Σ (조각 손실 × 조각 시퀀스 수 ÷ 몫)` 로 역전파한다. FSDP 가 순위 사이 기울기를 평균(reduce-scatter, fp32)하므로 결과 = 한 걸음 G 시퀀스의 전역 토큰 평균 손실의 기울기. 기록하는 손실도 순위 사이 평균(trace 의 `loss`)이다.
- 기울기 누적: 조각마다 reduce-scatter 해 **분할된 fp32 기울기에 누적**한다(통신 ↑, 메모리 ↓ — 12B 에서 모은 전체 기울기를 들고 있지 않으려는 선택. `set_requires_gradient_sync(False)` 로 조각 사이 통신을 건너뛰면 모은(전체) 기울기가 메모리에 쌓임).
- 기울기 클리핑 1.0 은 전역 노름(분할 텐서 전체)으로, AdamW·학습률 일정·`betas`/`eps`/`weight_decay` 는 지금 경로와 같은 값(`OPT_V1`·`lr_at`).
- 데이터 순서(`data_order.json`)·`trace.jsonl` 의 `step`·`tokens`·`lr` 은 num_gpus 와 무관하게 같다(`tokens` = 스텝 × G × seq_len).

### 13.3 혼합 정밀·묶음·저장

- **정밀도**: `schedule.dtype = bf16` → `MixedPrecisionPolicy(param_dtype=bf16, reduce_dtype=fp32)` — 주 가중치·기울기 몫·Adam 상태는 fp32(모델을 **fp32 로 적재**, v1 D-0519 의 「bf16 로 적재하면 옵티마이저까지 bf16」 함정을 피함), 모은 가중치와 계산은 bf16. 지금 경로의 「fp32 주 가중치 + bf16 autocast」와 같은 뜻이되 정확히 같은 연산은 아니다(RMSNorm 등 작은 가중치도 모을 때 bf16 으로 내려간다 — 한 순위 FSDP 와 지금 경로의 손실 곡선이 상대 5e-3 이내로 같음을 GPU 시험이 본다). `fp32` → 혼합 없음.
- **묶음 단위**: HF 모델이 `_no_split_modules` 로 선언한 층(디코더 층, 다중모달 래퍼는 비전·오디오 블록 포함)마다 `fully_shard`, 그 밖(임베딩·lm_head·마지막 노름 — 묶인 가중치는 한 번)은 뿌리 묶음. 선언이 없으면 가장 긴 `ModuleList` 의 원소.
- **저장**: 분할 상태를 **bf16 으로 낮춘 뒤** 모든 순위가 같은 순서로 `full_tensor()` 에 참여해 모으고(`get_model_state_dict(full_state_dict=True, cpu_offload=True)` 와 같은 뜻 — fp32 통짜를 만들지 않음) 순위 0 이 CPU 로 받아, init 에서 다시 적재한 bf16 모델에 `load_state_dict(strict=True)` 한 뒤 `save_pretrained`(지금과 같은 호출)한다 → 파일 목록·텐서 이름·모양·dtype·`config.json`·`generation_config.json` 이 지금 경로와 같다(시험이 대조). 저장 버퍼(gemma `layer_scalar`)·묶인 가중치도 그대로.
- **Gemma 4 주의**: ① 로짓 소프트캡(`final_logit_softcapping`)은 모델 `forward` 안에서 손실 계산 앞에 적용된다(transformers 5.19 `modeling_gemma4.py` 의 `Gemma4ForCausalLM`·`Gemma4ForConditionalGeneration` — 직접 확인) — 엔진은 그 `forward` 를 그대로 부르고 `labels` 를 넘기므로 따로 처리하지 않는다. ② `AutoModelForCausalLM` 이 다중모달 래퍼를 고르고, 글자만 학습하면 비전 타워 가중치는 한 번도 안 불린다 — FSDP 묶음이 안 쓰여도 학습·저장이 된다(시험 `gemma4_wrap`: 타워 가중치도 그대로 저장). ③ v1(D-0561)에서 래퍼가 아니라 텍스트 클래스로 열면 **오류 없이 가중치가 난수 초기화**되는 사고가 있었다 → 적재할 때 `missing_keys` 가 있으면 순위 0 이 「체크포인트에 없는 가중치 N개는 난수 초기화됨」 경고를 크게 낸다(막지는 않음 — 실모델 오탐 가능성을 H200 실측 전에는 알 수 없어서). ④ BOS 접두·선언 이어받기(D2-0418·D2-0419)는 학습이 아니라 입력 검사(`edges.bos_prefix`)·`checkpoint.json` 이어쓰기라 그대로다.
- **활성값 체크포인팅**(`activation_checkpointing`): `gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})` — 두 경로 모두. 같은 값을 다시 계산할 뿐이라 손실은 같다(시험).

### 13.4 메모리 사전 검사 — 장당 추정

`checks.memory_estimate_bytes(…, num_gpus, activation_checkpointing, tie_embeddings, bf16)` — **GPU 한 장**의 필요 바이트. 판정은 `추정 > (1 − headroom_share) × gpu_memory_gb × 10⁹` 이면 `gpu_memory_insufficient`(**D2-0429: 옛 상수 `MEMORY_SHARE` 0.9 는 파라미터 `headroom_share` 가 됨 — config `compute.train_memory_headroom_share` 를 레시피가 실음, §14. 후보 관문 ⑤(ckpt)가 같은 키를 읽음**).

| num_gpus | 식 |
|---|---|
| 1, 체크포인팅 끔 | 판 1 식 그대로 — 매개변수 × 16 + seq × 배치 × 어휘 × 12 + seq × 배치 × hidden × 층 × 34 |
| 그 밖 | ① 분할 상태 `매개변수 × 16 ÷ num_gpus` + ② 모은 매개변수 순간 몫 `(뿌리 묶음 + 층 2개) × (모은 가중치 2\|4 + 모은 기울기 4)` + ③ 로짓 `seq × 배치 × 어휘 × 12` + ④ 활성값 `seq × 배치 × hidden × 층 × 34`(체크포인팅이면 `seq × 배치 × hidden × (층 × 2 + 34)`) |

- 뿌리 묶음 = `어휘 × hidden × (묶였으면 1, 아니면 2)`(`tie_word_embeddings`), 층 하나 = `(매개변수 − 뿌리 묶음) ÷ 층 수`, 층 2개 = 지금 층 + 미리 모으는 다음 층. 배치 = `min(micro_batch, G ÷ num_gpus)`(장이 한 번에 돌리는 시퀀스 수). config 가 다중모달 래퍼면 `text_config` 안의 값을 읽는다(`checks.text_config`).
- 예시(㉠ 이 식으로 내가 계산한 값 — **실측이 아니다**, 모양 가정: 8B = 8.19B 매개변수·hidden 4096·36층·어휘 151,936·안 묶임, 12B = 12B·hidden 5120·40층·어휘 262,144·묶임, seq 4096, H200 141GB(검토 중인 후보 장비 — 확정 아님, Q2-110)의 90%(`headroom_share` 0.10) = 126.9GB):

| 모델 | 장 수 | 장당 시퀀스 | 체크포인팅 | 장당 추정 | 판정 |
|---|---|---|---|---|---|
| 8B | 1 | 1 | 끔 | 159.0 GB | 거부 |
| 8B | 2 | 1 | 끔 | 103.3 GB | 통과 |
| 8B | 2 | 2 | 끔 | 131.3 GB | 거부 |
| 8B | 2 | 2 | 켬 | 93.8 GB | 통과 |
| 12B | 2 | 1 | 끔 | 148.7 GB | 거부 |
| 12B | 2 | 1 | 켬 | 122.5 GB | 통과(여유 4.4GB — 조각화까지 보면 빠듯함, §13.8) |
| 12B | 2 | 2 | 켬 | 137.8 GB | 거부 |

- `cpt.memory_estimate_gb` measure = 이 장당 값. `cpt.peak_gpu_mb` = 순위 사이 최댓값(`torch.cuda.max_memory_allocated`).
- 시작 전 검사 `env.gpu` 도 `num_gpus` 만큼 GPU 가 보이는지 본다(`gpu_unavailable`).

### 13.5 결정성 범위 — 바이트 결정성 대신 허용오차 동등

- `num_gpus = 1`: 지금과 같다 — 결정 조건 ①~⑤ 로 같은 기계·이미지에서 content_id 같음.
- `num_gpus ≥ 2`: **바이트 결정성을 약속하지 않는다**. 모으기·reduce-scatter 의 합산 순서와 장 수에 따른 부분합 차이로 비트가 갈린다. 약속하는 것은 ① 같은 데이터·순서·일정에서 손실 곡선이 허용오차 안에서 같다(시험: CPU gloo 두·세 순위 vs 한 순위 — fp32 상대 1e-4, bf16 정책 2e-3; GPU 한 장 FSDP vs 지금 경로 5e-3) ② 저장 이름·모양·dtype·config 가 같다. `cpt.determinism.single_device = false`·`ok = false` 로 적는다(`ok` 를 postcheck 가 요구하지 않음). 결정 조건 ②~④(`use_deterministic_algorithms` 등)는 순위 프로세스에도 켠다.
- 이 도구의 `determinism = "nondeterministic"` 선언과 `seed` 필수는 그대로다.

### 13.6 계약 판·`[compat]` 근거

- `num_gpus`·`activation_checkpointing` 은 **더하기만**: 기본값(1·false)이면 `checks.params_for_identity` 가 둘을 params 해시·`resolved_config.json` 에서 뺀다(ingest 의 `ADDED_PARAMS_OMIT_IF_DEFAULT` 와 같은 장치 — `params.py` 에 목록). 그래서 기본값 run 의 params 해시·resolved_config 가 변경 전과 같고, 학습 경로가 같아 산출 바이트도 같다. 기본값 밖이면 params 해시가 달라져 키가 갈린다 — 옛 산출을 재사용하지 않음. (D2-0429: `headroom_share` 는 이 장치가 아니라 `cache_ignore` — §14.2.)
- 증거(㉠ 내가 잰 것, 2026-11-11, GPU 1번): 변경 전 코드(저장소 직전 판의 `tools/cpt/src` 사본)와 변경 후 코드로 같은 합성 상류(`tests/vslice` 의 사슬)를 학습 — final·trace 모두 `params_hash` 같음 · 파일 바이트(가중치·tokenizer·checkpoint.json·resolved_config·trace.jsonl·data_order.json — final 10개·trace 3개) 같음 · measures(시간·메모리 칸 제외) 같음 · `content_id` 같음, 다른 것은 `derivation_key` 뿐(소스 지문이 들어가므로 — spine 이 `[compat]` 로 호환 처리하는 부분). 단위 시험 `test_added_params_default_keeps_identity` 가 정체 입력의 옛 모양을 매번 대조한다.
- `[resources] gpus = 1` 은 기본 경로 기준 선언 그대로다(spine 이 읽지 않음 — 선언만). 레시피에서 `num_gpus: compute.gpus` 를 싣는 것은 레시피 쪽 결정(`contract-designer`)이다.

### 13.7 v1 에서 가져온 것/버린 것(`dsm/tools/train/run.py`, D-0519·D-0561)

가져옴: 모델을 fp32 로 적재하고 계산만 bf16 — 「bf16 로 적재하면 FSDP 가 옵티마이저까지 bf16」 함정(D-0519), 활성값 체크포인팅 손잡이, 다중모달 래퍼 모델이 오류 없이 난수 초기화되는 사고의 감시(D-0561 → 위 경고), 비전·오디오 타워는 안 쓰임. 버림: HF `Trainer`+`accelerate` 위임(스텝·손실·순서를 도구가 직접 쥐어야 trace·데이터 순서·한 걸음 토큰 수 계약이 지켜짐), `torchrun` 재실행(도구가 한 프로세스로 불린다는 실행 규약과 맞지 않음), 타워 동결(지금 경로가 타워를 따로 다루지 않음 — 안 쓰이면 기울기가 없어 갱신되지 않음).

### 13.8 남은 위험 — H200 실측 전에 확인할 것

1. NCCL 두 장 경로는 이 기계에서 돌려 보지 못했다(GPU 0 은 외부 서비스가 72GB 사용). 한 장 FSDP(nccl, 같은 코드)와 CPU gloo 두·세 순위로만 시험했다. 시험 `test_gpu_two_ranks_nccl_matches_one` 은 `PMODEL_CPT_TEST_2GPU=1` 일 때만 돈다 — H200 에서 먼저 돌린다.
2. 메모리 식은 실측과 대조하지 못했다(§13.4 예시는 계산값). 특히 12B 는 체크포인팅 + 장당 1 시퀀스에서도 추정 122.5GB(한계 126.9GB)라 조각화·NCCL 버퍼에서 OOM 이 날 수 있다 — 작은 `limit` 실행(스텝 2~3)으로 `cpt.peak_gpu_mb` 를 보고 식을 대조한다.
3. 각 순위가 init 체크포인트를 CPU 에 fp32 로 전체 적재한다(12B ≈ 48GB × 순위 수) — 호스트 메모리 여유를 확인한다(이 기계 503GB 중 가용 약 490GB).
4. 결정 조건(`use_deterministic_algorithms`)을 켠 채 NCCL 경로가 돌지(오류 없이) 한 장 FSDP 로만 확인했다.
5. 처리량: 조각마다 reduce-scatter 하므로 `grad_accum` 이 크면 통신이 많다. 속도가 문제면 장당 `micro_batch` 를 키우는 쪽이 먼저다.
6. 래퍼 모델(gemma4·qwen3_5)의 `missing_keys` 경고가 정상 모델에서 오탐을 내는지는 실모델로만 알 수 있다.
7. 파라미터 `gpus`(장비 선언)가 이미 레시피에서 `compute.gpus` 로 실리고 있어 `num_gpus` 는 따로 둔다 — 레시피가 `num_gpus: compute.gpus` 를 싣기 전에는 모든 run 이 한 장 경로다.

## 14. 장비 값은 config 한 곳 — 인프라를 언제든 바꿀 수 있게(2026-11-11, 사람 지시 D2-0429 — 계약 문안만, 구현은 다음 회차)

> 사람 지시(D2-0429): 「H200 2장도 최종 결정된 것은 아니야 — 언제든지 인프라는 변경할 수 있도록 config 에서 지원」. D2-0426 의 H200×2 는 **검토 중인 후보일 뿐 확정이 아님**(Q2-110 열림). 장비(GPU 수·한 장 메모리·여유 몫)는 코드 상수·레시피 숫자·도구 기본값이 아니라 **config `compute` 의 값으로만** 정하고, 도구는 그 값을 받습니다. 인프라를 바꾸면 config 값만 고칩니다(사람 값은 `config.local.yaml` 에 같은 키로).

### 14.1 cpt 가 받는 장비 값 — 키 하나 = 파라미터 하나

| cpt 파라미터 | config 키 | 뜻 | 지금 |
|---|---|---|---|
| `gpus` | `compute.gpus` | 장비의 GPU 장 수 선언(`num_gpus` 의 상한 검사) | 배선됨(`tiny_cpt`) |
| `gpu_memory_gb` | `compute.gpu_memory_gb` | 한 장 메모리(GB, 10⁹ 바이트) | 배선됨(`tiny_cpt`) |
| **`headroom_share`**(신설) | `compute.train_memory_headroom_share` | 활성값·조각 여유 몫(0 이상 1 미만) — 옛 상수 `MEMORY_SHARE = 0.9` 의 자리 | 파라미터·배선 모두 이 회차 뒤 |
| `num_gpus` | `compute.gpus` | 학습에 쓸 장 수. **본 CPT 단계는 장비 전부를 씀**(`num_gpus: compute.gpus`) — 더 적게 쓰려면 `compute.gpus` 를 낮춤(후보 관문 ⑤ 용량도 같이 낮아져 일관) | 본 CPT 단계가 레시피에 없음(아래 14.4) |

- **장비 값을 따로 선언하지 않는 곳**: eval 은 실행 때 장치에서 메모리를 직접 읽고(`torch.cuda.get_device_properties` — eval.md §5), 자료 처리 단계는 GPU 를 쓰지 않습니다. 그래서 「이 서버 평가·자료 처리 장비」를 따로 적는 키는 **두지 않습니다**(읽는 쪽이 없는 키를 만들지 않음). `compute.gpus`·`gpu_memory_gb`·`train_memory_headroom_share` 는 **학습 장비 값**으로 읽습니다 — 지금은 학습 장소가 이 서버라 이 서버의 값과 같고, 학습 기계가 정해져 이 서버와 달라지면(Q2-110) 이 값들을 학습 기계 기준으로 바꾸고 `compute.main_training_site`·`compute.external_gpu` 를 함께 채웁니다.
- `activation_checkpointing` 은 장비 값이 아니라 학습 방식이라 이번에 config 키를 새로 만들지 않습니다(기본 false 유지). 큰 모델이 메모리 식에서 거부될 때의 선택지로 켤지는 **본 CPT 단계를 레시피에 풀 때의 안건**(§14.4).

### 14.2 `headroom_share` 계약(더하기만 · 정체·실행 키 밖 — 기본값이 아니라 **cache_ignore** 로 산출 불변)

- **판정**: 장당 필요 추정(§13.4) `>` `(1 − headroom_share) × gpu_memory_gb × 10⁹` 이면 `gpu_memory_insufficient`. 범위 검사 `params.schema`: `0 ≤ headroom_share < 1`(후보 관문 ⑤ 의 같은 범위 검사 — ckpt.md §13.4 — 와 같은 규칙).
- **정체·실행 키 밖**(감사 FA3 — 장비 값은 사전 검사에만 쓰이고 산출 바이트를 바꾸지 않으므로): `headroom_share` 는 도구 `cache_ignore` 에 넣습니다(`tool.toml` `cache_ignore = ["log_level", "headroom_share"]` + `checks.CACHE_IGNORE`). 그러면 `params_for_identity` 가 이미 빼는 길(`log_level` 과 같은 장치)로 params 해시·`resolved_config.json`·`derivation_key`·spine `run_key` 모두에 들지 않습니다 — **값(0.10·0.20 등)을 바꿔도, 레시피에 처음 실어도 옛 산출·run 기록이 그대로 이어지고 다시 돌 일이 없습니다**(옛 초안의 `ADDED_PARAMS_OMIT_IF_DEFAULT` 갈래는 쓰지 않음 — 값을 바꾸면 키가 갈리는 약점이 있었음). 같은 이유로 인프라를 바꿔도 cpt 산출이 새 키가 되지 않아야 하므로 **`gpus`·`gpu_memory_gb` 도 `cache_ignore` 로 옮기는 것을 추천**합니다 — 단 이 둘은 지금 승인된 `cpt-tiny` 의 정체에 들어 있어 옮기면 그 한 산출이 새 정체가 됩니다(배선용 tiny 한 번 다시 돌림): 구현 회차가 §13.6 과 같은 방식의 호환 증거(변경 전·후 코드로 같은 합성 상류 학습 → 파일 바이트·content_id 대조)와 함께 정하고 장부에 기록합니다. `num_gpus`·`activation_checkpointing` 은 계산 경로를 바꾸므로 정체에 남김.
- **도구 기본값 0.10 은 예외 한 줄**: 장비 값의 정본은 config 이고 도구 기본값에서 정하지 않지만, `headroom_share` 의 기본값 0.10 은 **직접 호출·옛 run 이 옛 상수(0.9)와 같은 판정을 하게 하는 호환용**일 뿐입니다(ckpt 의 `headroom_share` 는 기본값이 없어 비면 「기준 미정」으로 판단 불가 — 학습 자체를 막지 않는 관문과 막는 사전 검사의 차이). 레시피 run 은 언제나 config 값을 실어(§14.3 폐포 시험) 기본값이 쓰이지 않음.
- **기본값(0.10)에서 판정이 변하지 않는 조건**(구현이 지키고 시험이 대조): ① 임계가 옛 `0.9 × gpu_memory_gb × 10⁹` 와 **같은 부동소수 값**(㉠ 80·141 GB 등에서 `(1 − 0.10) × gb × 10⁹ == 0.9 × gb × 10⁹` 참 — 시험이 여러 장비 값으로 비교) ② 메시지의 「N%」 는 `round((1 − headroom_share) × 100)` — 기본값에서 옛 「90%」 와 같은 글자.
- **오류 문안(`gpu_memory_insufficient`) 갱신**(구현 회차 — `errors.py` 사본과 `tool.toml` `[errors]` recovery 를 **같은 커밋**으로, 시험 `test_toolspec_and_copies_match_declaration`(`tools/cpt/tests/test_cpt.py`)): 옛 문구의 **다음 행동을 그대로 두고** 수치만 일반화합니다 — 「장당 필요 메모리 추정이 GPU 한 장 메모리에서 여유 몫을 뺀 값(지금 gpu_memory_gb 의 {N}%)을 넘습니다. config.local.yaml 에 `cpt.tiny_wiring.micro_batch: <더 작은 값>`(또는 `cpt.tiny_wiring.seq_len: <더 작은 값>`)을 적고 같은 명령을 --precheck-only 로 다시 돌립니다 — 여러 장이 있으면 num_gpus 를 늘리거나 activation_checkpointing 을 켜도 장당 메모리가 줄어듭니다. 여유 몫(`compute.train_memory_headroom_share`)은 사람이 정한 값이라 이 오류를 피하려고 낮추지 말고, 바꾸려면 먼저 결정을 받습니다. config.yaml 의 추천값은 바꾸지 않습니다」.

### 14.3 레시피 배선 — 장비 값은 `params_from_config` 로만

- **원칙**: cpt 를 부르는 모든 run 은 장비 값(`gpus`·`gpu_memory_gb`·`headroom_share`, 본 CPT 단계는 `num_gpus` 도)을 `params_from_config` 의 `compute.*` 에서 받고, 레시피에 숫자 리터럴을 두지 않습니다(레시피 문법상 `params_from_config` 는 점 경로 값만 받음 — spine `recipe.py` 의 `cfg_get`).
- **`tiny_cpt`(배선용 tiny 모델) 의 판단**: ① `gpus`·`gpu_memory_gb` 는 이미 `compute.*` 에서 받음(그대로) ② **`num_gpus` 는 싣지 않음(= 1, 한 장)** — 배선 시험이 분할 학습 경로까지 건드릴 이유가 없고, 싣는 순간 그 run 의 `run_key` 가 바뀜(spine 은 레시피가 준 params 로 키를 셈 — `recipe.py` `key_params`) ③ **`headroom_share: compute.train_memory_headroom_share` 는 파라미터가 생긴 뒤에 싣습니다** — 파라미터가 없는 지금 싣으면 도구의 파라미터 검사(`extra = forbid`)가 그 run 을 거부함(spine 은 레시피 단계에서 이름을 대조하지 않음 — ㉠ `recipe.py` 읽음, 따라서 `pmodel status` 로는 안 보이고 실행 때 걸림). `cache_ignore` 이므로 싣는 순간에도 `run_key` 가 바뀌지 않음(`key_params` 가 `cache_ignore` 를 뺌) — 그래서 전후 `plan_stage` 대조에서 같아야 하고(시험), 승인된 `cpt-tiny` 가 다시 돌 일이 없습니다. 줄은 `recipes/police/recipe.yaml` 의 `tiny_cpt` 주석 블록에 준비해 둠(구현 회차가 풂).
- **폐포 시험(시험 담당 — 지금 장비 값을 읽는 곳이 새로 생길 때마다 갈라지지 않게)**: ㉮ 레시피의 `tool: cpt` run 마다 `params_from_config` 에 `gpus`·`gpu_memory_gb`·`headroom_share` 가 있고 값이 `compute.` 로 시작 ㉯ `tool: ckpt command: gate` run 은 `gpus`·`gpu_memory_gb`·`headroom_share`·`optimizer_memory_saving` 이 `compute.` 로 시작(지금 배선됨) ㉰ 도구 소스(`tools/*/src`)에 장비 이름·메모리 숫자 리터럴이 없음(`A100`·`H200`·`80 GB`·`141` — 지금 grep 0건).

### 14.4 본 CPT 단계를 레시피에 풀 때(P7.5·P8 — 이번 회차 밖) 붙일 배선

```yaml
        params_from_config:      # 본 CPT 단계의 run 마다 — 장비 값은 config 한 곳
          gpus: compute.gpus
          gpu_memory_gb: compute.gpu_memory_gb
          headroom_share: compute.train_memory_headroom_share
          num_gpus: compute.gpus            # 장비 전부로 분할 학습. 1 장이면 기본 경로 그대로(num_gpus 1 = 기본값 — params 해시에서 빠짐)
```

그 회차의 안건: ① `activation_checkpointing` 을 config 키로 둘지(장비가 바뀔 때 같이 바뀌는 값이라 `compute` 쪽이 후보 — 값은 사람 몫이라 이번에 만들지 않음) ② `num_gpus` 가 `micro_batch × grad_accum` 을 나누지 못하면 `params.schema` 가 거부하므로(§13.2) 장비를 바꿀 때 `cpt` 본 CPT 값(`grad_accum` 등)의 짝을 확인.

### 14.5 설계 선택 — 장비 프로필 목록 + 선택(안 A) 대 평평한 키(안 B)

**고른 것: 안 B(평평한 키 — 지금의 `compute.gpus`·`gpu_memory_gb`·`train_memory_headroom_share` 를 그대로 학습 장비 값으로)**, `compute` 머리 주석에 「인프라 바꿀 때 고칠 키 목록」을 둠.

| | 안 A: `compute.profiles.<이름>` + `compute.train_profile`·`eval_profile` 로 선택 | 안 B: 평평한 키 + 고칠 키 목록(고름) |
|---|---|---|
| spine 변경 | **필요** — `params_from_config` 는 점 경로 하나를 `cfg_get` 으로 읽을 뿐 간접 참조를 못 함(㉠ `packages/pmodel-core/src/pmodel_core/recipe.py` 의 `params_from_config` 루프·`config.leaf_values` 읽음). 「`profiles[<선택 키의 값>]`」 같은 해석을 더하면 run 키·값 출처 기록(origin)·`pmodel show config`·기준 커밋 잎 경로 대조 시험(cf1)이 모두 새 경로를 알아야 함 | 없음 |
| 읽는 쪽 둘이냐 | 단계 묶음별 선택의 이득은 **장비를 선언으로 읽는 묶음이 둘 이상**일 때 — 지금 학습 쪽(cpt·ckpt gate)뿐이고 eval 은 장치에서 직접 읽음(§14.1). `eval_profile` 은 읽는 도구가 없는 키 | 읽는 쪽이 있는 키만 있음 |
| 바꾸는 일 | 선택 키 하나(`train_profile`) — 단 프로필 값 자체가 config 에 두 벌 이상 있어 한쪽을 고치다 다른 쪽을 놓칠 수 있음. 후보 장비 값을 **확정 전에 config 데이터로 두게 됨**(Q2-110 이 열려 있음 — 확정 아닌 숫자가 정본 파일에 들어감) | 키 서너 개를 `config.local.yaml` 에 적음(목록이 주석에 있음). 후보 장비의 값은 주석 예시로만(확정 전엔 데이터가 아님) |
| 키 이름 | 새 키·옛 키 대체 → 기준 커밋 잎 경로 대조(cf1) 시험 갱신 + `compute.gpus` 등 읽는 레시피·도구 문서 전부 이름 변경 | 이름 그대로 — cf1·status·run_key 불변 |

**근거**: (1) 안 A 가 얻는 것(단계 묶음별 다른 장비)을 쓸 읽는 쪽이 아직 없고, (2) spine 의 해석 규칙을 늘려야 해서(spine 규모 상한·run 키·시험이 함께 움직임) 값 세 개를 위해 치르기엔 큼, (3) 후보(H200×2)가 확정이 아니라 확정되지 않은 숫자를 정본 config 에 데이터로 올리지 않는 편이 안전. **승급 경로**: 학습 장비와 이 서버 장비를 선언으로 읽는 단계 묶음이 둘 이상 생기면(예: 학습은 H200, eval 도 선언 메모리로 사전 검사) 그때 spine 에 「선택 키로 점 경로를 고르는 `params_from_config`」(예: `compute.profiles.${compute.train_profile}.gpus`)를 더하고 프로필 이름 아래로 옮김 — 도구 파라미터 이름은 그대로라 도구·run_key 는 불변, config 의 키 경로만 바뀜(그때 cf1 시험 기준 갱신).

### 14.6 구현 항목(구현 회차 — tool-builder cpt · test-engineer 몫, 지금 하지 않음 — 이 절이 목록의 정본)

| 자리 | 바꿀 곳 |
|---|---|
| `tools/cpt/src/pmodel_cpt/params.py` | `headroom_share: float = Field(default=0.10, ge=0, lt=1, doc=…)` — `ADDED_PARAMS_OMIT_IF_DEFAULT` 는 건드리지 않음(§14.2 — cache_ignore 갈래) |
| `tools/cpt/src/pmodel_cpt/checks.py` | `CACHE_IGNORE` 에 `headroom_share`(+ 추천한 `gpus`·`gpu_memory_gb` 는 §14.2 호환 증거 뒤), `MEMORY_SHARE` 상수(75행)·사용처(441·445행) → `(1 - p.headroom_share)`·메시지 「N%」 계산 |
| `tools/cpt/src/pmodel_cpt/errors.py` + `tools/cpt/tool.toml` | `gpu_memory_insufficient` recovery 사본 갱신(같은 커밋 — §14.2 문안), `cache_ignore` 선언 갱신, `[parameters]` 는 pydantic 에서 재생성(`toolspec --write`), `[compat]` 주석의 「더하기만」 목록(headroom_share 는 cache_ignore 라 목록에 넣지 않고 한 줄 설명) — `contract_version` 은 올리지 않음 |
| `tools/cpt/README.md` | 7행의 「90%」 고정 서술 |
| `tools/cpt/tests/` | CP-06 갱신: 임계 부동소수 동일(여러 `gpu_memory_gb` 에서 0.10 ↔ 옛 0.9)·`headroom_share = 0.20` 에서 같은 추정이 거부로 갈림·값이 달라도 `params_hash`·`resolved_config`·`derivation_key` 가 같음·범위 밖(−0.1·1.0) → `param_invalid`·메시지 「90%」 글자 같음 |
| `docs/tools/cpt.md` §13.6 | 「더하기만」 문단에 `headroom_share`(cache_ignore) 한 줄 |
| `recipes/police/recipe.yaml` | `tiny_cpt` 의 `params_from_config` 에 `headroom_share: compute.train_memory_headroom_share` 를 풂(주석 블록 준비됨) + 전후 `plan_stage` 의 `run_key` 같음 대조 |
| `packages/pmodel-testing/tests/` | §14.3 폐포 시험 ㉮㉯㉰ |
