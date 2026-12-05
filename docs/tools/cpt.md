# cpt — 추가 사전학습(`train`) — 계약 판 1(세로 한 줄 몫: tiny CPT)·판 2(§12)·분할 학습(§13)·장비 값(§14)·**판 3 문안 — 본 크기 학습(§15 — 사람 결정 D2-0562·D2-0563·D2-0569 ⑦, 감사 PT1~PT16 보완 2026-11-20, 구현 대기)** · 〔2026-11-21 D2-0587·D2-0590〕 시범 2×2 의 LoRA 학습 경로(§15.24 — 구현 C-lora 됨) · 〔2026-11-22〕 C-lora 계약 질문 처분 · 공용 엔진 옮겨 타기 회차 C6(§15.27)

> 설계 [`architecture.md`](../design/architecture.md) §4(cpt 행)·§6.2(tool.toml 예시)·§6.4·§9·§9.x·§11, 결정 D2-0029(예산 단위 = 토큰)·D2-0031(비결정 도구는 시드 필수)·D2-0127(모델은 config, 전체 파라미터 학습만)·D2-0147·D2-0171(이 서버 GPU, 이 과제 전용)·D2-0172·Q2-110(본 학습 인프라 미정)·D2-0177. 공통 규약 [`docs/design/vertical-slice.md`](../design/vertical-slice.md)(「공통 §A…」).
>
> **정본의 갈래**: `tools/cpt/tool.toml`(구현됨 — 처음 초안은 §8), types.toml `checkpoint_native`·`train_trace`(판 1)·`binidx`(입력 요구). 값은 config `cpt.tiny_wiring`(배선용 tiny 값 — 사람 결정 값 아님)·`compute.*`·`base_model.training_method`. **상태(2026-10-23 계약 되돌림 3회차 뒤)**: 계약 판 1 — **구현됨**(`tools/cpt/`, 이 문서 끝의 구현 절), 합성 fixture 시험 `tests/vslice/`, 실제 원천 표본 실행(파일럿) 전 — GPU 단계 환경 준비(vertical-slice §A2.1) 뒤. 바뀐 결정은 `docs/design/vertical-slice.md` §A12.1·§A12.2.

## 1. 하는 일 — 판 1 과 뒤로

> 〔2026-11-20 — §15〕 아래 「뒤로」 칸의 phase(감쇠·바닥 탐침)·구간 안 섞기·중간 체크포인트·문서 간 마스킹·재개·본 예산은 **§15 판 3 문안**이 정한다(겹치면 §15 가 이김). Automodel·Megatron 엔진·Easy-BPB measure·국외 실행기 대조는 그대로 뒤로.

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
| `schedule` | `{budget_tokens: int ≥ 1, seq_len: int ≥ 8, micro_batch: int ≥ 1, grad_accum: int ≥ 1, lr_peak: float > 0, warmup_steps: int ≥ 0, decay: enum linear_to_zero, seed: int ≥ 0, dtype: enum bf16·fp32}` 〔판 3 — §15.12 가 넓힘: `budget_tokens` null 허용(구간 있는 binidx 만)·`lr_peak` 선택(본 크기는 독립 파라미터 `lr_peak`)·`decay` 에 `wsd`·`warmup_stable`·새 칸 `warmup_share`·`warmup_min_steps`. 판 1 값은 뜻 그대로 — 감사 PT13〕 | 필수 | config `cpt.tiny_wiring`(본 크기는 `cpt.training.schedule` — §15.12) | §3 |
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
- `num_gpus ≥ 2`: **바이트 결정성을 약속하지 않는다**. 모으기·reduce-scatter 의 합산 순서와 장 수에 따른 부분합 차이로 비트가 갈린다. 약속하는 것은 ① 같은 데이터·순서·일정에서 손실 곡선이 허용오차 안에서 같다(시험: CPU gloo 두·세 순위 vs 한 순위 — fp32 상대 1e-4, bf16 정책 2e-3; GPU 한 장 FSDP vs 지금 경로 5e-3) ② 저장 이름·모양·dtype·config 가 같다. `cpt.determinism.single_device = false`·`ok = false` 로 적는다(`ok` 를 postcheck 가 요구하지 않음). 결정 조건 ②~④(`use_deterministic_algorithms` 등)는 ~~순위 프로세스에도 켠다~~ → 〔2026-11-29 정정 — §15.40 이 이김〕 파라미터 `kernel_determinism` 이 정한다: `bitwise`(기본 — 지금 동작, 순위 프로세스에도 켬) | `tolerance`(끔). **어느 값이든 여러 장의 약속은 위 ①② 그대로**다 — 켜 두어도 합산 순서 때문에 비트가 같지 않으므로, ②~④ 는 여러 장에서 보장을 사지 않고 걸음 시간만 늘린다(㉠ Gemma-4-12B LoRA 8장 점검 ⑥: 켬 183.7초 · 끔 89.6초 = 2.05배 — `output/cpt/cpt-preflight-lora-base-gemma-4-12b/d3226b57f3de/measures.json` 의 `cpt.preflight.detail.⑥.determinism_cost`). 한 장(`num_gpus = 1`)은 `bitwise` 만 받는다(위 첫 줄의 약속 — `tolerance` 면 `param_invalid`). 시험 손잡이 `PMODEL_CPT_BREAK=nondeterministic`(음성 대조 — CP-02)은 이 파라미터와 별개로 그대로다.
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
| `gpus` | `compute.gpus` | 장비의 GPU 장 수 선언(`num_gpus` 의 상한 검사) — 〔R-M1 §14.7〕 cache_ignore | 배선됨(`tiny_cpt`) |
| `gpu_memory_gb` | `compute.gpu_memory_gb` | 한 장 메모리(GB, 10⁹ 바이트) — 〔R-M1 §14.7〕 cache_ignore | 배선됨(`tiny_cpt`) |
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

### 14.7 구현 기록 R-M1 — `gpus`·`gpu_memory_gb` 를 cache_ignore 로(2026-11-24 · tool-builder — 이전 설계 `docs/design/server-migration.md` §5.3·§6 R-M1 · 장부 D2-0685 · 감사 QW3 — 계약 본문은 바꾸지 않음)

§14.2 의 추천(「인프라를 바꿔도 cpt 산출이 새 키가 되지 않게 `gpus`·`gpu_memory_gb` 도 cache_ignore 로」)을 구현했다. 그때 막던 까닭(승인된 `cpt-tiny` 의 정체)은 지금 그 단계가 꺼져(`project.vertical_slice: false`) 비용이 없다.

1. **옮긴 것**: `checks.CACHE_IGNORE`·`tool.toml` `[tool].cache_ignore` 에 `gpus`(장비의 장 수 선언 — `num_gpus ≤ gpus` 상한 검사에만)·`gpu_memory_gb`(한 장 메모리 — 사전 메모리 검사 `gpu_memory_insufficient` 에만). 두 값은 params 해시·`resolved_config` 본문·`derivation_key`·spine `run_key`(`key_params`)·이어 학습 대조 열쇠(`params_digest` — 학습 상태 `state.json`·점검 `report.json`)에서 빠지고, `logs/run_context.json` 의 `params_ignored` 에 실린다(`headroom_share` 와 같은 길).
2. **열쇠 안에 남긴 것**: `num_gpus`(분할 학습 경로·축약 순서를 바꿈 — §13) · `gpu_peak_tflops`(preflight 만 · 점검 ⑥ MFU 측정값과 학습 관문 `edges.preflight_mfu` 가 기댐 — §15.30 ②, 감사 TT3). ckpt 후보 관문의 `gpus`·`gpu_memory_gb` 는 판정이 장비 값의 함수라 ckpt 쪽 열쇠 안 그대로(이 회차 밖).
3. **측정값이 두 값에 기대지 않음 ㉠**(D2-0595 원칙): 소스에서 두 이름을 읽는 곳은 `params.TrainParams._num_gpus_fits`(상한 검사)·`checks.memory_threshold_bytes`·`gpu_memory_insufficient` 문구뿐 — measure(`cpt.memory_estimate_gb` 는 모델·일정에서 셈)·`report.json`(점검표 `equipment` 칸은 `PREFLIGHT_EQUIPMENT` 목록 — 두 값 없음)·`plan.json` 어디에도 들지 않는다. 사전 검사 결과(통과/거부)만 바뀌고 산출 바이트는 바뀌지 않는다.
4. **바이트 증거**: C1·C2 골든(`tests/fixtures/c1_legacy_golden.json`·`c2_v3path_golden.json`)의 학습 산출 파일 다섯 칸(checkpoint.json·config.json·model.safetensors·data_order.json·trace.jsonl) 같음, `params_hash` 두 칸만 바뀜 — 새 `resolved_config` params 에 fixture 장비 값 `{gpus: 1, gpu_memory_gb: 80}` 을 다시 넣어 셈한 해시가 옛 값과 같음(두 칸 말고 다른 차이 없음). 골든 파일에 옛 값(`params_hash_before_r_m1`)과 근거(`r_m1`)를 남김. 구현 전후 CPU 골든(train·stable·pretrain·LoRA·preflight, 한 장·분할 15 run 976 파일): 학습·가중치·trace·checkpoint.json·data_order·series 바이트 같음, 차이는 시간 칸(measures·점검 ⑥⑦ 걸음 시간)·manifest·resolved_config(두 칸 빠짐·`params_hash_excludes`)·run_context·`params_digest`(state.json·report.json)·progress.json `sig`·이은 run 의 `resume_from` content_id 뿐.
4a. **단독 재검사**(dev 명령 `postcheck <산출>`): 지금까지 resolved_config 본문 params 만으로 파라미터 모델을 다시 세웠는데, 두 값은 기본값 없는 필수 파라미터라 본문에서 빠지면 모델 검사가 거부한다(전체 시험이 잡음 — CPU 종단 10 건). 새 `checks.params_of_artifact` 가 본문 params 에 `logs/run_context.json` 의 `params_ignored`(cache_ignore 이름만 · 본문에 없는 것만)를 더해 되살린다. 시험 도우미 `test_cpt_c2._params_of` 도 같은 함수로. 실행 문맥은 content_id 밖이지만 산출 폴더에 늘 쓰인다(`write_run_context`).
5. **낡음**: 끝난 cpt 산출은 `tiny_cpt` 의 train 산출뿐(`output/cpt/cpt-tiny`·`cpt-tiny-trace` 각 둘 ㉠ 2026-11-24). 옛 실행 기록의 열쇠 성분 params 에 `gpus: 2`·`gpu_memory_gb: 80` 이 들어 있어 ㉠(`output/_runs/tiny_cpt/tiny/attempt_*/plan.json`), spine 호환 판정(`[compat]` — 소스·판 성분만 건너뛰고 params 는 비교)으로는 「끝남(호환)」이 되지 않는다 — 그 단계가 켜지면 한 번 다시 돈다. 지금은 꺼져 낡음으로 세지 않는다(`pmodel status --json` 전후 ㉠: cpt·sft·model_gate 단계 차이 0 — 다른 차이 여섯은 두 스냅샷 사이(21분)에 실제로 돌던 eval·mix·trainset run 의 진행). 끝난 학습 run 은 없다.
6. **시험**: `tests/test_cpt_rm1.py`(두 값만 바꾼 run 의 정체·resolved_config·derivation_key(명령·역할 전부)·대조 열쇠·spine `key_params` 같음 · 음성 대조 `num_gpus` 를 바꾸면 갈림 · 사전 검사는 그대로 값을 씀 — 추정은 같고 1 GB 면 거부 · CPU 종단: 장비 선언만 바꾼(gpus 1→8 · gpu_memory_gb 80→141) 두 학습의 산출 폴더(content_id)·학습 파일 바이트 같음, 단독 재검사가 각 run 의 장비 값을 되살려 통과) · 기존 시험 넷의 「옛 정체 모양」 목록 갱신(`test_cpt.py` 선언 목록·`headroom_share` 시험의 음성 대조를 `num_gpus` 로 · `test_cpt_c1.py` 정체 칸 집합 · `test_cpt_fsdp.py` 옛 모양). 음성 대조: 코드 목록에서 두 이름을 빼면 새 시험이 정체 비교 줄에서 실패.

## 15. 판 3 문안 — 본 크기 학습: 학습률 일정·문서 경계·재개·망각 경보·출발 전 점검(사람 결정 D2-0562·D2-0563, 계약 문안 2026-11-20 — 구현 대기)

> **왜**: 판 1·2 는 tiny 배선용이다 — 일정은 선형 감쇠 하나, 중간 체크포인트·재개·문서 경계 마스킹이 없고, 학습 자료의 구간(mix `blend` 의 main·anneal — mix.md §19.4.1 ⑤)을 읽지 않는다. 사람이 사전학습 계획 초안(`docs/plan/2026-11-20_cpt-plan-draft.md` — 이하 「계획 초안」)의 값을 추천대로 정했으므로(D2-0563) 그 값을 지키는 학습 계약을 짓는다. 근거 분석은 `docs/research/2026-11-20_v1-cpt-analysis.md`(이하 「분석」).
> **범위**: 이 회차는 문안만. `tools/cpt/tool.toml`(판 2 그대로 — `contract_version` 은 실행 열쇠에 들어 지금 올리면 승인된 `cpt-tiny` 가 「낡음」이 됨)·types.toml·레시피는 구현 회차(§15.15). 값은 config `cpt.training.*`·`cpt.lr_peak_candidates`·`cpt.decay_floor`·`cpt.merge*`·`compute.*` 한 곳(D2-0049) — 이 절은 키 이름만 적는다. 배선용 tiny(`cpt.tiny_wiring`)의 길은 바꾸지 않는다(§15.13 호환).
> **겹치면 이 절이 이김**: §1 「뒤로」 칸의 phase·중간 체크포인트·문서 간 마스킹·재개, §4 표의 `schedule` 꼴(〔PT13〕), §12 판 2 의 「시퀀스 첫 BOS 미결」.
> **보완(2026-11-20 — 감사 `docs/reviews/2026-11-20_cpt-mix-plan-audit.md` PT1~PT16 · 사람 결정 D2-0569 ⑦)**: 감쇠 바닥 탐침의 순환을 끊음(새 명령 `stable` · `pretrain` 의 `resume_from` — §15.2·§15.7·§15.10, PT1·PT14) · 학습률 탐침 일정 꼴 `warmup_stable`(§15.4·§15.10, PT2) · 학습 중 망각 경보 벤치 = 객관식 큰 벤치(HRM8K 는 평가 지점 보고만 — §15.8, PT3) · 출발 점검 ⑤ 를 둘로 나누고 입력·선후를 맞춤(§15.9·§15.17, PT4·PT5·PT11) · 감쇠 구간 몫 대조를 mix 기록값으로 한 곳에(§15.4, PT6) · 참고 예산이 사전 등록 두 단계를 바꾸는 문제(§15.16, PT7) · MFU 문턱 두 뜻 분리(§15.9·§15.11, PT9) · 앞 1% 창 허용에 표본 흔들림(§15.9, PT12) · 일정표(§15.17). 본문 안 〔PTn〕 표시가 고친 자리.

### 15.1 결정 → 계약 대응

| 결정 | 내용 | 계약 자리 | config |
|---|---|---|---|
| D2-0562 | 예산은 고정 상한 아님 — 필요 토큰을 계산하고 적정성을 점검해 사람이 확인 | 학습 자료 쪽 점검표는 mix `blend`(mix.md §27), **장비 쪽(소요 시간·메모리·처리량)은 이 도구의 출발 전 점검 `preflight`**(§15.9) — 둘 다 산출을 사람이 `pmodel decide` 로 승인해야 다음 단계가 읽음. 학습은 승인된 자료를 **한 바퀴 전부** 학습(`budget_tokens: null`) | `cpt.budget_tokens`(null — 고정 상한 아님) · `cpt.training.schedule.budget_tokens`(null) |
| D2-0563 ② | 학습 길이 8,192 + 문서 경계 마스킹, 처리량 손실 10% 초과면 마스킹 없음 | §15.5 · 점검 ⑦(§15.9) | `cpt.training.schedule.seq_len` · `cpt.training.doc_boundary_mask` · `cpt.training.preflight.doc_mask_max_throughput_loss` |
| D2-0563 ③ | 학습률 탐침 [2e-5, 5e-5, 1e-4] — 도메인 이득·망각을 함께 보고 사람이 고름 | §15.10(일정 꼴 `warmup_stable` — §15.4 〔PT2〕) | `cpt.lr_peak_candidates` · `cpt.training.lr_probe_tokens` · `cpt.training.lr_peak`(null — 탐침 뒤 사람) |
| D2-0563 ④ | 예열 → 일정 유지 → 마지막 20% 감쇠, 0 까지 내린 뒤 다시 올리지 않음 | §15.4(`decay = wsd`, 재가열 금지 검사) · 감쇠 바닥 탐침 = 파일럿 첫 시드의 일정 유지 끝 상태에서 바닥 후보마다 감쇠 구간 전부(§15.10 〔PT1〕) | `cpt.training.schedule.decay` · `cpt.anneal_share`(학습 자료 구간과 같은 값 — 학습은 구간 경계를 자료에서 읽음) · `cpt.decay_floor` |
| D2-0563 ⑤ · D2-0569 ⑦ | 첫 0.1B 이후 일반 능력 2%p 초과 하락이면 멈추고 사람 확인 — **학습 중 경보 = 객관식 벤치**(KMMLU 류·HAE-RAE·MMLU-Pro 층화 통과분), HRM8K 는 평가 지점 보고만 | §15.8 〔PT3〕 | `cpt.training.forgetting_alarm.*` |
| D2-0563 ⑥ | 정확 계산 메모리 절감(융합 손실·활성값 재계산)은 금지에서 뺌 — 시험으로 동일성 확인 | §15.6 · 점검 ①(§15.9) | `cpt.training.memory.*` · `compute.optimizer_memory_saving`(none 그대로 — 근사·내리기 금지는 유지) |
| D2-0563 ⑦ | 기한(2026-12-04)까지 더 좋은 장비가 없으면 A100 ×2 + Qwen3-8B | §15.11(도구 규칙 아님 — 값 자리만) | `compute.*`·`base_model.primary`(기한에 조율자가 적음 — open.md Q2-110) |
| D2-0563 ⑧ | Gemma 는 손실 고친 상태로 학습률 다시 재고 MFU 25% 이상일 때만 비교 학습 | §15.11 · 점검 ⑥(〔PT9〕 일반 경로의 「보고」 문턱과 Gemma 조건을 다른 키로) | `cpt.training.preflight.mfu_report_below`(일반 경로 — 보고) · `cpt.training.gemma_compare_mfu_min`(Gemma 조건) |
| D2-0563 (함께) | 되새김은 첫 걸음부터 섞음 · 감쇠 구간 체크포인트 3개 평균 | §15.3 · §15.7 | `cpt.merge`·`cpt.merge_k` |
| 계획 초안 §2.7 | 출발 전 1/50 점검 여섯 항목 | §15.9 | `cpt.training.preflight.*` |
| 계획 초안 §2.2 끝 | 「파일럿을 본 학습으로 이을지는 파일럿 보고 뒤 사람」 | §15.7 〔PT14〕 — 이 계약은 같은 학습 자료 안에서만 잇는 길(`stable` → `pretrain` + `resume_from`)을 둠. 파일럿 자료는 본 자료의 문서 표집이라 이으면 같은 문서를 반복 상한 넘게 다시 봄 — 잇기를 원하면 파일럿 보고 뒤 새 결정 | — |

### 15.2 명령 · 입력 · 출력

명령 넷 — `train`(넓힘: 산출 역할은 판 2 그대로), **`stable`**(새 〔PT1〕: 예열 → 일정 유지 구간 끝(감쇠 시작 직전)까지 학습하고 멈춤 — 평가 지점·재개 상태를 냄), **`pretrain`**(새: 파일럿·본 CPT — 처음부터 끝까지, 또는 `stable` 의 상태에서 감쇠 구간만 이어 — 평가 지점·병합을 함께 냄), **`preflight`**(새: 출발 전 점검). 넷 다 같은 엔진·같은 파라미터 꼴을 쓴다(점검은 「본 학습과 같은 설정으로 짧게」라야 뜻이 있으므로).

| 명령 | 쓰임 | 입력(역할: 타입) | 산출(역할: 타입) |
|---|---|---|---|
| `train` | tiny 배선(판 1·2 그대로) · 학습률 탐침(§15.10) · 대리 크기 학습 | `train`: binidx · `init`: checkpoint_hf(is_a 하위 포함) · **`preflight`: cpt_preflight**(선택 — 주면 대조, 학습률 탐침은 배선으로 필수) | `final`: checkpoint_native · `trace`: train_trace(**판 2 와 같은 두 역할**) |
| **`stable`** | 파일럿 첫 시드의 앞부분(감쇠 바닥 탐침의 출발점 — §15.10) · 본 CPT 를 둘로 나눠 돌릴 때의 앞부분 | `train` · `init` · **`preflight`**(필수) · **`probe`: forgetting_probe**(필수 — 망각 경보 계기) | `trace` · **`points`: checkpoint_series**(평가 지점 — 감쇠 시작 직전 지점 포함) · **`state`: cpt_train_state**(감쇠 시작 직전 A − 1 끝의 재개 상태 하나) |
| `pretrain` | 파일럿(P7.5)·감쇠 바닥 탐침(§15.10)·본 CPT(P8) | `train` · `init` · **`preflight`**(필수) · **`probe`**(필수) · **`resume_from`: cpt_train_state**(선택 〔PT1·PT14〕 — 주면 그 상태(A − 1 끝)에서 감쇠 구간 A…T 만 학습) | `final` · `trace` · **`points`**(평가 지점 — 이어 학습이면 감쇠 구간 지점만) · **`merged`: checkpoint_native**(감쇠 구간 k 평균) |
| `preflight` | 출발 전 점검(1/50)·학습 계획 — **학습 자료(binidx)마다 하나**(본 자료·파일럿 자료 각각) | `train` · `init` · **`probe`**(선택 〔PT5〕 — 주면 점검 ⑤b 를 여기서도 함) | `report`: cpt_preflight(점검 + 측정 + 학습 계획 — §15.9) |

- **명령을 나눈 까닭**: spine 의 선택 산출은 `when = {adapter_in = …}`(어댑터 이름) 하나뿐이라(㉠ `packages/pmodel-core/src/pmodel_core/spec.py` 의 `when` 검사) 「파라미터가 켤 때만 내는 역할」을 선언할 수 없다. 대신 명령별 산출(`[[produces]].commands` — 이미 있음)로 가른다: `train` 의 역할 집합을 판 2 그대로 두어 승인된 `tiny_cpt` 의 레시피 `outputs`·상태가 바뀌지 않게 하고, 새 역할은 새 명령에서 **언제나** 낸다. 그래서 `pretrain` 은 감쇠 구간이 있는 `wsd` 와 `merge = last_k_average` 만 받고(아니면 `param_invalid`), 「일정 유지 끝에서 멈추고 상태를 냄」은 파라미터가 아니라 따로 된 명령 `stable` 이다(〔PT1〕 처음 문안은 `pretrain` 이 언제나 `state` 를 냈는데, 그러면 상태를 얻으려면 바닥 값이 있어야 해서 바닥 탐침이 시작할 수 없었다 — `stable` 은 감쇠 구간에 닿지 않으므로 `decay_floor` 를 받지 않는다(받으면 `param_invalid` — 실행 열쇠에 바닥이 들지 않아 바닥을 나중에 정해도 `stable` 산출이 낡지 않음)).
- **`preflight` 입력이 필수인 경우**: `stable`·`pretrain` 은 언제나. `train` 은 선택 — 주면 같은 대조를 함(처음 문안의 「구간 있는 binidx 이고 `limit` 이 없으면 필수」는 대리 크기 학습(1.7B — 갈래마다 다른 학습 자료)까지 갈래마다 승인된 점검을 요구하게 되어 바꿈; 도구는 모델 크기를 모르므로 「본 크기인가」는 배선이 정함 — **학습률 탐침 단계는 본 자료의 승인된 점검을 받게 배선**하고 레시피 시험이 그 배선을 확인, 대리 크기 학습은 받지 않음). 그 점검 산출이 **같은 binidx·같은 init·같은 장비 쪽 설정**으로 만들어졌는지 precheck `edges.preflight_same`(다르면 `preflight_mismatch`). 대조하는 칸 = `seq_len`·`micro_batch`·`grad_accum`·`num_gpus`·`doc_mask`·`seq_start_bos`·`fused_loss`·`activation_checkpointing`·`dtype`. **일정 칸(`decay`·예열·`lr_peak`·`budget_tokens`·`decay_floor`)은 대조하지 않는다**〔PT2〕 — 점검이 증명하는 것(첫 걸음 손실·처리량·메모리·재개·실현 몫)은 일정의 꼴에 달리지 않고, 일정이 계약대로인지는 run 마다 자기 사후 검사 `cpt.schedule_recompute` 가 다시 셈. 그래서 학습률 탐침(`warmup_stable`)·바닥 탐침이 본 학습용 점검 하나로 돈다. **승인된(사람이 확인한) 점검 없이는 본 크기 학습이 시작하지 않는다** — D2-0562 「사람 확인」의 장비 쪽 자리.
- **점검은 학습 자료마다**: 파일럿 자료(본 자료의 문서 표집 — mix.md §27.10)는 다른 binidx 라 파일럿 run 은 파일럿 자료로 만든 점검을 받음(1/50 이 작아 짧음 — §15.17 표). 본 자료 점검의 승인이 D2-0562 의 「필요 토큰 × 장비 시간」 확인 자리다.
- 산출 parents·권리: 새 산출은 `final` 과 같은 parents(train·init, carries) — 권리 최솟값 전파 그대로. `preflight`·`probe` 는 제어·재료 입력이라 권리 전파에서 뺌. `resume_from` 은 학습 상태라 parents 에 넣음(이어 학습한 가중치의 조상).

### 15.3 데이터 순서 — 구간별 섞기, 한 바퀴

1. 구간이 있는 binidx: 구간마다(`main` 다음 `anneal`) 열쇠 `<구간>:<dataset>:<index>` 를 `sha256("order:<seed>:<열쇠>")` 오름차순으로 놓고 이어 붙인 열을 구간마다 `seq_len` 으로 자른다(구간 끝 모자란 조각은 버림 — `cpt.tail_tokens_dropped` 에 구간별로). `order_rule = "sha256-doc-phase-1"`. 구간이 없는 binidx(판 1·2·동결 mix `cpt` 산출)는 판 1 규칙 그대로(`sha256-doc-1`).
2. **되새김은 첫 걸음부터 섞인다**: blend 가 되새김을 두 구간에 같은 비율로 나누고(mix.md §19.4.1 ⑤) 이 도구가 구간 안에서 문서 단위로 섞으므로 별도 규칙이 필요 없다 — 대신 **점검 ③**(§15.9)이 앞 1% 걸음의 되새김 몫을 재서 구간 몫과 대조한다(v1 은 되새김 0.1% 로 첫 0.27억 토큰에서 일반 BPB 가 +0.10 튐 — 분석 §5.3).
3. **한 바퀴**: `budget_tokens = null` 이면 걸음 수 = 구간별 `floor(구간 토큰 ÷ 걸음 토큰)` 의 합(걸음 토큰 = `seq_len × micro_batch × grad_accum`). 반복은 blend 가 이미 등장으로 펼쳤으므로(mix.md §19.4.1 ②) 학습은 자료를 한 번 지난다. 정수 값이면 판 1 처럼 앞에서부터 그 토큰까지(탐침·출발 점검). `null` 은 구간 있는 binidx 에서만 받음(아니면 `param_invalid`).
4. 데이터 순서 기록 `data_order.json` 에 `phases[{name, sequences, first_step, steps, first_sha256}]` 를 더함(판 1 칸은 그대로).
5. 〔2026-11-24 — 사람 결정 D2-0672 → §15.33(판 4 문안)〕 받는 binidx 가 닫힌 책 문답 문서를 담으면(`blend.json.closed_book.rule = "cb-1"`) ① 의 순서에서 **문답 문서만 자기 첫 원문 뒤로** 옮김(`sha256-doc-phase-after-1` — 규칙 전문 mix.md §38.3).

### 15.4 학습률 일정 — `decay = wsd`(D2-0563 ④) · 탐침 꼴 `warmup_stable`(〔PT2〕)

- 걸음 s(1부터), 전체 T, 예열 W = `max(warmup_min_steps, round(warmup_share × T))`, 감쇠 시작 A = main 구간 걸음 수 + 1(= anneal 구간 첫 걸음), 바닥 `lr_floor = lr_peak × {zero: 0, hundredth: 0.01, tenth: 0.1}`(파라미터 `decay_floor` ← config `cpt.decay_floor`).
  - s ≤ W: `lr_peak × s ÷ W` · W < s < A: `lr_peak`(일정 유지) · A ≤ s ≤ T: `lr_floor + (lr_peak − lr_floor) × (T − s) ÷ (T − A)` — s = A 에서 정점, s = T 에서 바닥. 감쇠 꼴은 선형(설계 범위 — Hägele et al. 의 (1−√) 꼴은 고르지 않음: 사람 결정이 꼴을 정하지 않았고 판 1 엔진과 같은 꼴이 시험·비교가 쉬움. 바꾸려면 enum 값을 더하는 판 올림).
  - 조건(`params.schema`): `W < A − 1`, `T − A ≥ 2`. T·A 는 학습 자료가 정한다(`budget_tokens = null` — 한 바퀴, §15.3 ③). `stable` 은 같은 T·W·A 로 일정을 세우고 A − 1 걸음 끝에서 멈춤(그래서 `stable` 과 이어 받는 `pretrain` 의 걸음별 학습률은 끊지 않은 `pretrain` 과 같음 — 시험).
  - **감쇠 구간 길이는 학습 자료가 정한다**〔PT6〕 — 이 도구는 `cpt.anneal_share` 를 따로 받지 않고 허용 오차도 따로 두지 않는다(같은 값·같은 식이 두 곳에서 갈라지지 않게). precheck `edges.anneal_phase`: binidx 의 `.idx` 에서 구간별 토큰을 다시 세어 감쇠 구간 토큰 몫이 입력 manifest 의 `mix.shares.anneal_tokens.realized` 와 **같고** 그 행의 `ok = true` 인지(허용 = mix 가 그 행에 적은 `tolerance` — mix.md §21.2 ⑤ 의 「max(`share_abs`, 가장 큰 등장 한 개의 토큰 몫)」, 토큰으로 잰 값). 어긋나면 `input_invalid`. 걸음으로 바꿀 때 생기는 차(구간 끝 모자란 조각 버림 — 구간마다 한 걸음 미만)는 대조하지 않고 measure `cpt.phases` 에 `{tokens, steps, tail_dropped}` 로 보임. 처음 문안의 「한 걸음 + 가장 큰 등장 한 개」(mix 와 다른 식 — mix 가 받아 낸 정상 산출을 거부할 수 있었음)는 지움.
  - **`decay_floor` 를 받는 명령**〔PT1〕: 감쇠 구간에 닿는 run — `pretrain`(처음부터든 이어서든)과 `train` 의 `wsd`(대리 크기 학습 — 바닥 값은 그 배선 계약이 정함, §15.17 남은 일 표) — 만. `stable`·`preflight`(앞 1/50 은 예열·일정 유지 안 — 감쇠에 닿지 않음)·`warmup_stable` 은 받지 않음(받으면 `param_invalid` — 실행 열쇠에 바닥이 들지 않게). 받는 run 에서 `probe` 값이면 `param_value_missing`(사람·탐침이 정할 값을 기본값으로 대신하지 않음 — 바닥 탐침 run 은 갈래 덮어쓰기로 후보 값 하나씩을 받으므로 `probe` 를 보지 않음).
- **탐침 꼴 `warmup_stable`**〔PT2〕(`train` 만 — 학습률 탐침): 예열 → 일정 유지, 감쇠·바닥 없음. T = 이 run 의 걸음(정수 `budget_tokens` 를 걸음 토큰으로 나눈 몫 — 구간 있는 binidx 면 main 구간 앞에서부터), W = `max(warmup_min_steps, round(warmup_share × T))` 를 **이 run 의 T 로** 셈(설계 범위 — 감사 추천 「본 학습 T 기준」을 고르지 않은 까닭: 본 학습 T 기준이면 W ≈ 80~99 걸음(㉠ 본 자료 약 42~52억 토큰 ÷ 524,288 의 1%)으로 탐침 95 걸음(㉠ 50M ÷ 524,288)의 대부분이 예열이 되어 세 정점이 거의 갈리지 않음. 이 run 의 T 기준이면 W = 20(최소 걸음) — 75 걸음을 정점에서 돌아 「정점의 효과」를 잼). 조건 `W < T`. `checkpoint.json.schedule.phase_at_end = stable`(감쇠 없이 끝남 — 재가열 금지에 걸리지 않음). 탐침 평가는 `final` 을 eval 이 읽음(`train` 은 평가 지점을 내지 않음 — 0 지점은 init).
- **재가열 금지**(「0 까지 내린 뒤 다시 올리지 않음」 — v1 의 2단계 파일럿이 이것으로 2단계 토큰 27% 를 되찾는 데 씀, 분석 §5.2·§5.3): 산출 `checkpoint.json` 에 `schedule{decay, phase_at_end: warmup | stable | anneal, lr_end, steps, tokens_seen}` 를 적고, 다음 학습의 precheck `params.no_rewarm` 이 init 의 `phase_at_end = anneal` 인데 이 run 이 예열(`W > 0`)로 시작하면 `rewarm_forbidden`(config · 2). 이어 학습은 `stable` 의 상태(`state` — §15.7)에서 `pretrain` + `resume_from` 으로만 갈라 감(상태의 `phase_at_end = stable`, 예열 없이 A 에서 시작).
- `linear_to_zero` 는 그대로(판 1 식 — tiny). trace 줄 `lr` 는 판 1 그대로 걸음마다.

### 15.5 문서 경계 마스킹 · 시퀀스 첫 BOS(D2-0563 ②)

- **단위 = binidx 의 문서 하나**. blend 산출에서 문서 하나는 등장 하나(원문 조각들 + 그 조각에 붙은 문답 — mix.md §19.4.1 ③·§27.3)라 문답은 자기 원문 조각을 보고, 되새김의 짧은 문서끼리는 서로 보지 않는다. 경계는 `.idx` 의 문서 색인(Megatron 꼴)과 문서 끝 구분 토큰(`doc_sep_id`)에서 읽는다 — 새 칸 없음(precheck: 색인의 문서 수 = `docs.jsonl.zst` 줄 수, 문서마다 구분 토큰으로 끝남 — 기존 `binidx.eos_terminated` 와 같은 사실을 구간별로).
- `doc_mask = true` 이면 ① 한 시퀀스 안에서 문서마다 따로 인과 마스크(블록 대각 — 구현은 길이 목록을 받는 어텐션 경로) ② 위치 번호를 문서 머리에서 0 으로 다시 셈(추론 때 문서가 0 에서 시작하는 것과 같게 — 설계 범위) ③ 문서 경계를 넘는 표지(앞 문서 끝 구분 토큰 → 다음 문서 첫 토큰)는 손실에서 뺌(앞 문서를 못 보는데 다음 문서 첫 토큰을 맞히라는 표지라 뜻이 없음). 뺀 표지 수를 `cpt.ledger.dropped.doc_boundary_labels`(토큰 장부 사유 — 닫힌 목록에 더함)로.
- `doc_mask = false` 이면 판 1 그대로(구분 토큰만).
- **끄는 규칙**(사람 값 `cpt.training.preflight.doc_mask_max_throughput_loss`): 출발 전 점검이 같은 걸음을 마스킹 켬·끔으로 재서 손실 몫 `1 − (켬 tok/s ÷ 끔 tok/s)` 를 내고(점검 ⑦), 이 값이 문턱을 넘는데 `doc_mask = true` 면 점검이 실패한다(`preflight_check_failed` — 회복 = config.local.yaml 에 `cpt.training.doc_boundary_mask: false`). **도구가 학습 설정을 스스로 바꾸지 않는다** — 사람이 정한 규칙의 결과를 사람이 설정에 적는다(값이 실행 열쇠에 남아 무엇으로 학습했는지가 산출에서 보임).
- **시퀀스 첫 BOS**(판 2 의 미결 — 설계 범위로 닫는 자리): 마스킹을 켜면 문서 머리 시퀀스는 이미 문서 접두(`bos.prefix_ids`)로 시작하므로 물음이 「문서 중간에서 잘려 시작하는 시퀀스」로 줄어든다. 파라미터 `seq_start_bos`: `none`(판 1 그대로) | `doc_prefix`(문서 중간에서 시작하는 시퀀스 머리에 접두를 한 번 붙이고 그만큼 뒤를 밀어 `seq_len` 을 지킴). **init 의 접두가 비면(Qwen 계열) 값과 무관하게 `none` 으로 동작**하고 기록도 `none`. 접두가 있는 모델(Gemma)에서 값이 null 이면 `param_value_missing`. 정하는 법: 점검 ⑧(§15.9)이 init 모델로 「중간 시작 시퀀스」 표본의 앞 32 토큰 손실을 접두 유무로 짝지어 재고(묶음 bootstrap 95% 구간), **구간이 0 을 덮지 않고 접두 쪽이 낮으면 `doc_prefix`, 아니면 `none`** — 조율자가 그 결과를 config 에 적고 장부에 「설계 범위 안의 결정」으로 남김(도구는 추천만 냄).

### 15.6 메모리 — 정확 계산 절감만(D2-0563 ⑥)

- 허용: **융합 손실**(`fused_loss` — 로짓을 전부 만들지 않고 조각마다 손실·기울기를 계산; Gemma 의 로짓 소프트캡 `final_logit_softcapping` 을 조각 안에서 같은 식으로 적용) · **활성값 재계산**(`activation_checkpointing` — 판 2 §13.3 그대로). 둘 다 같은 값을 다른 순서·시점에 계산할 뿐이다.
- 금지 그대로: 옵티마이저 상태 8비트·CPU 내리기 등 근사·내리기(`compute.optimizer_memory_saving: none` — D2-0167 ②). 〔2026-11-21〕 시범 2×2 의 LoRA 학습(D2-0587 ③·D2-0590)도 이 금지를 지킴 — LoRA 는 학습할 매개변수를 고르는 방식이라 이 금지의 대상이 아니고, 전체 매개변수 원칙(D2-0127 ②)의 예외는 LoRA 를 쓰는 학습뿐(§15.24 ①).
- **동일성 조건**(쓰기 전 통과해야 함): ① 단위 시험(CPU·작은 모델, fp32) — 융합 손실과 일반 손실의 손실·기울기 상대 차 ≤ 1e-5, 소프트캡 있는 모델 꼴 포함, 음성 대조(소프트캡을 빼먹은 사본 → 잡힘 — v1 사고) ② 점검 ①(§15.9) — 대상 모델·대상 장비에서 첫 걸음 손실이 융합/일반 사이 상대 2e-3(bf16) 안, 그리고 base 모델의 같은 글 손실(학습 전 순전파)과 같은 값. 하나라도 실패면 `fused_loss = true` 인 run 은 시작하지 않음(`preflight_check_failed`).
- 메모리 사전 검사 식(§13.4)은 `fused_loss = true` 일 때 ③ 로짓 몫을 「조각 크기 × 어휘 × 12」로 바꿈(조각 크기 = 설계 범위 상수, 구현 회차가 실측해 적음). 후보 관문(ckpt gate ⑤)의 식은 바꾸지 않음 — 그쪽이 더 보수적이라 안전한 쪽(영향 도구 §15.16).

### 15.7 체크포인트 · 재개 · 내보내기 · 병합

- **재개 상태**(학습 안 — 산출 아님): 약 `resume_every_tokens`(config `cpt.training.resume_every_tokens` — 2026-11-21 `checkpoints` 덩이 밖으로, §15.22 ②) 마다 모델·옵티마이저·난수·데이터 위치 전체(분할 상태 그대로)를 부분 산출 폴더(`_partial/<열쇠>/state/`, 최근 둘만)에 쓴다. 같은 명령을 다시 돌리면 마지막 상태에서 이어 간다(spine 의 「끊고 재개」와 같은 자리 — 실행 열쇠가 같아야 이어 감). **재개 동일성**: 한 장 경로는 끊고 이은 학습의 가중치가 끊지 않은 학습과 바이트 같음, 여러 장은 손실 곡선 허용오차(§13.5) — 점검 ④·시험.
- **평가 지점 내보내기**(`points` — checkpoint_series, `stable`·`pretrain`): 토큰 위치 `checkpoints.eval_points_tokens` 의 각 점, 그 뒤 `eval_every_tokens_after` 마다, 감쇠 시작 걸음(A − 1 끝), 마지막 걸음의 HF 가중치(`stable` 은 A − 1 끝까지의 지점, `resume_from` 으로 이은 `pretrain` 은 A 뒤 지점만 — 같은 학습의 두 산출을 이어 읽으면 끊지 않은 `pretrain` 의 지점 목록과 같음)(bf16, `final` 과 같은 꼴 — 각 점에 `checkpoint.json` 의 `schedule`·`tokens_seen`)를 한 산출 안의 하위 폴더 `points/<tokens_seen>/` 로. 0 지점은 init 그대로라 내보내지 않음(평가는 init 을 직접 읽음). 개발 평가·망각 감시는 이 산출을 eval 이 읽는다(eval 계약 안건 — §15.16).
- **병합**(`merged` — `pretrain`, `cpt.merge = last_k_average`, `cpt.merge_k` = 3): 감쇠 구간 안 같은 간격의 k 지점 — 감쇠 구간 길이 L = T − A + 1 에서 걸음 `A − 1 + round(L × i ÷ k)`(i = 1…k, 마지막은 T) — 의 가중치를 fp32 로 산술 평균해 bf16 으로 저장. 병합 지점은 `points` 에도 들어감(병합 전후를 같은 개발 평가로 보고 — 계획 초안 §2.5). `pretrain` 은 `merge = none` 을 받지 않음(역할이 언제나 생기므로 — 병합 없는 학습이 필요하면 `train`). 어느 쪽을 SFT 로 넘길지는 평가 보고 뒤 사람(이 도구는 둘 다 냄).
- **`state`**(cpt_train_state — `stable` 이 언제나 냄 〔PT1〕): 감쇠 시작 직전(A − 1 끝)의 재개 상태를 산출로 냄(감쇠 바닥 탐침의 출발점 · 본 CPT 를 둘로 나눠 돌릴 때의 이음 자리). `phase_at_end = stable` 이라 재가열 금지에 걸리지 않음.
- **이어 학습**(`pretrain` + `resume_from` 〔PT1·PT14〕): precheck `edges.resume_same` — 상태의 `state.json{binidx, init, params_digest}` 가 이 run 과 같은지(대조 칸 = 실행 열쇠에 드는 파라미터 가운데 감쇠 구간에서만 쓰는 것(`decay_floor`·`merge`·`merge_k`)과 cache_ignore 를 뺀 전부 — 정점 학습률·데이터 순서 시드·장비 쪽 설정 포함), `phase_at_end = stable`, `step = A − 1`(이 run 이 자료에서 다시 센 A). 다르면 `input_invalid`. 같은 `num_gpus` 로만(§15.14). 이으면 걸음별 학습률·데이터 위치는 끊지 않은 `pretrain` 과 같고, 가중치는 한 장 경로 바이트 같음·여러 장 §13.5 허용오차(재개 동일성과 같은 주장 — 시험). **다른 학습 자료(binidx)로 잇는 길은 두지 않는다** — 파일럿 자료는 본 자료의 문서 표집이라 파일럿 상태에서 본 자료로 이으면 같은 문서를 반복 상한 넘게 다시 봄(D2-0563 ① 등 사람이 정한 반복 상한과 어긋남). 계획 초안 §2.2 끝의 「파일럿을 본 학습으로 이을지」는 그래서 이 계약 밖 — 파일럿 보고 뒤 사람이 원하면 새 결정(그때 Q2).
- 디스크: 8B 전체 상태 약 131GB(계획 초안 §2.5 ㉢ — 실측은 점검 ⑥) × (재개 둘 + `state` 하나) + 내보내기 지점 × 약 16GB. precheck `env.disk_free`(출력 루트의 여유가 그 어림의 1.2배 미만이면 `disk_insufficient` — resource · 2).
- **병합 진단 `chatvec`**(사람 결정 D2-0584 ① — 학습 없음, 파일럿 B1 체크포인트 + 지시판 − 기반의 채팅 벡터, 계수 0.5·1.0, fp32 계산 · 지시판 토크나이저·틀·생성 설정 · 끝 토큰 검사 · 병합 전 층별 변화 크기 기록): 이 도구의 **새 명령**(CPU — 기존 명령·산출 불변, `[compat] commands`). 계약 정본 `docs/design/two-lines-post-training.md` §6.1a, 값 config `cpt.chatvec`, 구현 회차 **C-mg**(C3·C5+ 뒤 — §15.17 표 밖에 따로 둠).

### 15.8 망각 경보(D2-0563 ⑤ — 계획 초안 [6] (나) 그대로 · 벤치 = D2-0569 ⑦ 〔PT3〕)

- **경보 벤치**(사람 결정 D2-0569 ⑦ — D2-0566 ⑥ 「망각 경보는 큰 벤치에서만 읽음」을 학습 중 경보에 맞춰 좁힘): **객관식 벤치만** — KMMLU-Redux · KMMLU-Pro **비법률**(법률 하위는 도메인 학습 효과가 섞여 경보 평균에서 뺌 — 사람 결정 D2-0215·D2-0217, config `holdout.external_benchmarks` 주석) · HAE-RAE 1.1(수능 출처 `csat_*` 하위 — 법과 정치 포함 — 제외: D2-0567, 날짜 이해·가사 복원 제외: D2-0566 ⑥) · MMLU-Pro(층화 2,000 가운데 두 에이전트 확인 통과분 — D2-0566 ②, 법(law) 하위는 경보 평균에서 뺌 — `holdout.external_benchmarks` 주석의 「법 밖 몫만」). 모두 **외부 벤치 품질 확인(eval.md §24 — D2-0564 ②)을 통과한 벤치·문항만**(통과 못 한 벤치는 경보 묶음에서 빠지고, 빠졌다는 사실이 `probe.json.benches` 에 남음). **HRM8K 는 학습 중 경보에서 뺌** — 수치 답을 생성해 채점하는 벤치라 보기 우도로 셀 수 없고(학습 중 생성 채점은 비용·결정성 부담), 평가 지점(`points`)을 eval 이 잴 때 보고에만 넣음(D2-0569 ⑦). 경보 묶음을 정하는 일은 생산자(eval `forgetting_probe` — §15.16)이고 이 도구는 받은 묶음을 셀 뿐(벤치 이름을 코드에 두지 않음).
- **계기**: 평가 지점마다 `probe` 입력(forgetting_probe — eval 이 위 벤치의 「망각 감시 개발 부분집합」을 미리 렌더한 보기 문자 우도 문항: 문항·순환마다 프롬프트 토큰 id·보기 문자 이어쓰기 토큰 id·정답 자리, 그리고 **eval 이 init 으로 잰 문항별 기준 점수** 〔PT5〕)을 지금 가중치로 채점한다. 채점은 eval main 의 보기 문자 우도·순환 평균(eval.md §3 ③)과 **같은 계산**이고 렌더는 eval 이 이미 했으므로 이 도구는 로그 확률 합만 셈 — 렌더 규칙을 두 도구에 두지 않음. 0 지점(init)의 점수도 같은 run 안에서 같은 코드로 잼(기준점) — 그리고 그 값을 probe 안 eval 기준 점수와 대조함(점검 ⑤b — §15.9; 어긋나면 첫 걸음 전에 멈춤). 〔2026-11-28 PT5-fix — §15.38〕 **자료형**: 기준 점수의 자료형은 probe 가 이미 적어 둠(`probe.json.batch.dtype` — 지금 `float32`, eval 쪽 변경 없음). 학습 중 지점 채점과 0 지점 기준점은 학습 경로 자료형(bf16 몸통 · 머리 fp32)이라 eval 기준 점수와 자료형 잡음만큼 다르다(§15.37·§15.38 ③). **경보 판정은 같은 자료형끼리의 차**(이 run 이 같은 경로로 잰 기준점 대 지점)라 그 차이의 치우침이 판정에 들지 않고, 잡음은 짝 재표집 구간을 넓힐 뿐이다. 그래서 학습 중 곡선의 값은 eval 이 같은 지점을 잰 값과 소수 %p 다를 수 있음 — 사람이 둘을 맞댈 때는 eval 값이 정본. measure 두 개에 `score_dtype` 칸을 더함(§15.38 ⑥).
- **판정**: 지점의 토큰이 `forgetting_alarm.after_tokens` 를 **넘는** 지점부터(0.1B 지점 자체는 보고만 — 「이후」, 설계 범위), 묶음 평균(경보 벤치별 정확도의 단순 평균 — 법률 하위를 뺀 몫) 하락 = 기준점 − 지금이 `drop_pp` 를 넘고, `ci_excludes_zero = true` 이면 문항 단위 짝 bootstrap 95% 구간(벤치 안에서 문항을 다시 뽑아 평균 — 반복 1,000·seed 고정, 설계 범위)이 0 을 덮지 않을 때 **경보**. 법률 하위 점수는 `by_bench` 에 따로 보임(판정 밖).
- **경보 때 행동**: 그 지점까지의 재개 상태를 부분 산출 폴더에 쓰고 학습을 멈춤 → 오류 **`forgetting_alarm`**(class human · exit 2): 메시지에 지점·기준점·지금·하락·구간·벤치별 값. 사람이 보고 ① 계속: config.local.yaml 에 `cpt.training.forgetting_alarm.acknowledged_until_tokens: <그 지점 토큰>` 을 적고 같은 명령을 다시 돌림 — 그 지점까지는 경보를 다시 내지 않고 이어 감(다음 지점부터 다시 판정) ② 멈춤: 설정(학습률·되새김 등)을 바꿔 새 학습. **기계가 스스로 학습을 끝내거나 설정을 바꾸지 않는다**(D2-0420 — 판정은 사람).
- **정체 밖**: `forgetting_alarm` 파라미터 전체는 `cache_ignore` — 경보는 학습을 멈출 뿐 산출 바이트를 바꾸지 않으므로(경보 없이 끝까지 간 학습과 「인정 뒤 이어 간」 학습의 산출이 같음 — 재개 동일성), 인정 값을 적어도 실행 열쇠가 그대로여서 부분 산출에서 이어 간다. 지점별 점수는 measure `cpt.forgetting_watch{points[{tokens, avg, drop_pp, ci, by_bench}], baseline}`(경보 여부와 무관하게 같은 값), 인정 기록은 logs 에만(measure 를 같게 두려고).
- 경보는 `stable`·`pretrain` 에만 있다(`probe` 필수 입력 — 비었으면 `input_invalid`). `resume_from` 으로 이은 `pretrain` 은 기준점(0 지점)을 init 으로 다시 재서(같은 코드 — 점검 ⑤b 를 다시 지남) 감쇠 구간 지점을 판정. 탐침(`train`)은 망각을 eval 로 재서 보고할 뿐 멈추지 않음(§15.10).

### 15.8a 개발 기출 경보(사람 결정 D2-0579 [4], 계약 문안 2026-11-21 — 구현 C5+)

> 근거: 분석 `docs/research/2026-11-20_v1-final-results-analysis.md` §2.5·§9 [4] — v1 은 일반 능력뿐 아니라 경찰 기출까지 첫 측정점(20억 토큰) 전에 떨어졌고(이전 기출 −6.9%p ㉡) 그 뒤 회복이 없었다. §15.8 의 경보는 일반 능력 벤치만 봐 「도메인 이득이 없음」을 못 잡는다. 값 = config `cpt.training.domain_alarm`. 갈래 설계 `docs/design/two-lines-post-training.md` §0.

- **재료**: `probe` 입력(forgetting_probe)의 `part = domain_watch` 부분 — 개발 기출(봉인 아닌 열린 개발 몫, 승인 묶음 804 ㉡ — eval.md §27.5 · 〔2026-11-24 D2-0664 — §15.32 ③〕 이제 `suite-tune-v0` 299 만)을 eval 이 `render-1`(보기 문자 우도·순환)로 미리 렌더한 문항 + init 으로 잰 문항별 기준 점수 + `group_id`. 채점은 §15.8 과 같은 계산(로그 확률 합 — 렌더 규칙을 이 도구에 두지 않음), 0 지점에서 같은 코드로 다시 잰 값과 eval 기준 점수를 대조하는 일도 같음(점검 ⑤b 가 `domain_watch` 부분까지 봄).
- **「뚜렷이 낮음」의 통계 정의**(설계 범위 — D2-0579 의 「뚜렷이」): 평가 지점마다 문항 점수(순환 평균 — 맞힌 순환 비율)의 **기반 대비 짝지은 차** d_i = 지금 − init 의 평균 Δ 와, 그 평균의 **묶음 bootstrap 95% 구간**(묶음 = `group_id` — eval 주 검정과 같은 단위, eval.md §14.5; 반복 1,000 · seed 고정 — §15.8 과 같은 설계 범위 값). **구간 상한 < 0** 이면 그 지점은 「뚜렷이 낮음」. 고정 %p 문턱(일반 경보의 2%p)을 쓰지 않는 까닭: 804 문항의 흔들림(한 모델 정확도 95% 구간 반폭 약 ±3.5%p — 분석 §9 [4] (가) ㉡; 짝 차이는 그보다 좁음)이 2%p 보다 커서 오경보가 많음. `ci_level` 0.95.
- **판정**: 지점의 토큰이 `after_tokens`(0.3B)를 **넘는** 지점만 판정(0.3B 이하 지점 — 지금 꼴이면 0.025·0.05·0.1·0.25B — 은 값만 보고). 판정 지점을 토큰 순으로 늘어놓아 **연속 `consecutive`(2) 지점이 모두 「뚜렷이 낮음」** 이면 경보. 지금 평가 지점 꼴(`checkpoints.eval_points_tokens` + 0.5B 간격)이면 첫 판정 지점이 0.5B·1.0B 라 **가장 이른 경보 = 1.0B**(v1 첫 측정점 20억의 절반 아래). 초반 하락 뒤 회복(안정성 격차 — 분석 §9 [4] 선행 연구)은 연속 두 지점 규칙이 거름.
- **경보 때 행동**(§15.8 과 같은 짜임): 그 지점까지의 재개 상태를 쓰고 멈춤 → 오류 **`domain_alarm`**(class human · exit 2) — recovery 재료: 「<토큰> 지점에서 개발 기출 정확도가 학습 전보다 뚜렷이 낮은 지점이 연속 <n> 번 나왔습니다(지점별 차 <Δ>%p, 95% 구간 [<lo>, <hi>]). 사람이 보고 ① 계속: config.local.yaml 에 `cpt.training.domain_alarm.acknowledged_until_tokens: <토큰>` 을 적고 같은 명령 ② 멈춤: 학습률·되새김 비율 등을 바꿔 새 학습」. **기계가 학습을 끝내거나 설정을 바꾸지 않는다**(D2-0420·D2-0048). 인정 뒤에는 그 지점까지 경보를 다시 내지 않고, 연속 셈은 인정 지점 뒤부터 새로 셈.
- **정체 밖**: `domain_alarm` 덩이 전체 cache_ignore(경보는 산출 바이트를 바꾸지 않음 — §15.8 과 같은 까닭). 지점별 값은 measure **`cpt.domain_watch{points[{tokens, acc, diff_pp, ci, judged, low}], baseline, alarm_at}`**(경보 여부와 무관하게 같은 값 — 인정 기록은 logs 에만). 〔2026-11-21 조율자 선택 D2-0595 — 처분 (b), 감사 TC12〕 **판정 칸(`judged`·`low`·`alarm_at`)은 measure 에서 빼고 logs 로** — 실행 열쇠 밖 설정(`domain_alarm` — `after_tokens`·`consecutive`·`ci_level`)이 같은 실행 열쇠 산출의 measures 를 바꾸지 않게. measure 꼴 = `cpt.domain_watch{points[{tokens, acc, diff_pp, ci95}], baseline}`(구간은 계약 상수 95% 로 늘 같은 수준 — `ci_level` 은 판정에만). C5 구현(지금 코드 — 판정 칸 있음)은 다음 cpt 회차가 이 꼴로 고침(산출 바이트·가중치 불변, measures 꼴만 — 그 회차가 판 올림·`[compat]` 를 정함).
- `stable`·`pretrain` 에만(§15.8 과 같음). 탐침(`train`)은 값만 eval 로 보고. `probe` 에 `domain_watch` 부분이 없으면(E-fp+ 전 판) `domain_alarm.enabled = true` 인 학습 run 은 시작하지 않음(`input_invalid` — 「망각 문항에 개발 기출 부분이 없습니다. eval forgetting_probe 를 새 판으로 다시 내고 승인합니다」).
- 최종 보존·보조 기출(봉인)은 쓰지 않는다 — 학습 중 경보는 열린 개발 몫만.
- 〔2026-12-01 — 사람 결정 D2-0867 과 부합, 변경 없음〕 「일반 능력 하락을 재는 곳마다 경찰 능력 상승도 함께 잰다」는 사전학습에서 이미 성립한다 — 평가 지점마다 같은 `probe` 로 감시 넷 우도(§15.8 `cpt.forgetting_watch`)와 개발 기출 299 우도(이 절 `cpt.domain_watch`)를 함께 셈. 지시학습 쪽 적용은 sft.md §8.1 ⑤·§42.22.

### 15.8b 내보내기 끝 토큰 검사(D2-0579 그 밖 추천 — 분석 §6 ⑨, 설계 범위)

- `final`·`points`·`merged` 의 `generation_config.json` 끝 토큰 목록(`eos_token_id`)이 **init 의 목록을 모두 포함**하는지 사후 검사 `checkpoint.eos_preserved`(types.toml `checkpoint_hf` 쪽 — 구현 회차에 시험과 한 커밋; sft 도 같은 검사 + 채팅 틀의 턴 끝 토큰). 어긋나면 산출을 내지 않음(`postcheck_failed`). v1 지시학습 저장에서 생성 설정의 끝 토큰을 토크나이저 값으로 덮어쓴 경고가 있었다 ㉡(분석 §3.5 — KMMLU 추출 실패 21~25% 의 한 후보).

### 15.9 출발 전 점검 `preflight`(계획 초안 §2.7 — 「하나라도 어긋나면 출발하지 않는다」) — 장비 쪽 적정성 점검표

대상 장비에서 본 학습과 **같은 파라미터**(장 수·길이·마스킹·메모리·일정의 앞부분)로 `preflight.share` × 전체 걸음(약 1/50)을 실제로 학습하고(가중치는 산출하지 않음 — 측정용), 아래를 재서 `report`(cpt_preflight)를 낸다. 정점 학습률은 아직 고르기 전이라 `preflight.lr_peak`(탐침 격자 가운데)로 돈다 — 일정의 꼴·걸음 위치만 본 학습과 같다. 앞 1/50 은 예열·일정 유지 안이라 감쇠 바닥을 받지 않는다(§15.4 〔PT1〕). **학습 자료마다 하나**(§15.2).

| # | 점검 | 통과 조건 | 실패 때 |
|---|---|---|---|
| ① | 첫 걸음 손실 = base 모델의 같은 글 손실(소프트캡·BOS·래퍼), 융합 손실이면 일반 손실과 허용오차 안(§15.6 ②) | 상대 2e-3(bf16) | 시작 안 함 |
| ② | 학습률이 계약 일정대로(trace 의 걸음별 `lr` = §15.4 식, 본 학습 T 기준 앞부분) | 걸음마다 상대 1e-6 | 〃 |
| ③ | 실현 몫(되새김·문답·반복)이 blend 보고(`mix.shares`·`mix.adequacy`)와 같음 — **앞 1% 걸음의 되새김 토큰 몫** 포함 | 앞 1% 되새김 몫과 main 구간 되새김 몫의 차 ≤ max(`early_window_tolerance`, 3σ̂) — `early_window_tolerance` ← `mix.share_tolerance.share_abs`(Q2-177 의 같은 「몫 절대 오차」), σ̂ = 그 창의 실제 문서 길이로 잰 표본 흔들림 어림 `√((1 − r)² Σ_되새김 t_d² + r² Σ_도메인 t_d²) ÷ W_창`(t_d = 창 안 문서 토큰, 창 가장자리에서 잘린 문서는 창 안 몫, r = main 구간 되새김 몫) 〔PT12 — 창 약 4,200만 토큰에서 긴 도메인 문서 때문에 흔들림만으로 0.4~0.75%p(감사 ㉠ 어림)라 0.01 고정이면 순서 결함이 없어도 떨어질 수 있음; 순서 결함(v1 — 되새김 0.1%)은 수십 σ 밖이라 그대로 잡힘. σ̂·창 크기는 보고에〕, 나머지는 같은 값 | 〃 |
| ④ | 저장 → 재개 → 같은 손실(§15.7), 최종 저장에 토크나이저·선언(`declaration`·`bos`) 포함 | 한 장 바이트 같음 · 여러 장 §13.5 허용오차 | 〃 |
| ⑤a | 평가 배선 꼴 — 내보낸 지점(작업 폴더에 하나 — 산출 아님)이 `checkpoint_series` 의 checks(`checkpoint.files_present`·`checkpoint.meta_shape` — eval 이 읽는 꼴, `checkpoint.json`·렌더 선언 이어받음 — §12 판 2 ③)를 지나는지 | 꼴 검사 통과 | 〃 |
| ⑤b | **망각 채점 = eval 채점**〔PT4·PT5·PT11〕 — init 으로 `probe` 를 이 도구가 채점한 값과 probe 안 eval 기준 점수(§15.8) 대조. `probe` 를 받은 점검이면 여기서, **언제나 `stable`·`pretrain` 의 0 지점에서 첫 걸음 전에** 다시 함(그래서 망각 문항이 나오기 전에도 점검은 돌고 승인될 수 있음 — 학습률 탐침은 `probe` 를 쓰지 않음). **〔2026-11-28 PT5-fix — §15.38 이 이김〕 두 겹으로 나눔**: **(ⅰ) eval 동형 채점** — init 을 `probe.json.batch` 가 적은 자료형·장치 꼴(지금 `float32` · `single` — eval 이 기준 점수를 잰 꼴)로 따로 올려 채점, 기준 점수와 대조. `probe` 를 받은 점검에서 하고, 학습 run 은 받은 점검(`preflight@approved`)이 **같은 probe · 같은 init** 으로 (ⅰ) 을 통과했으면 건너뜀(그렇지 않으면 0 지점에서 첫 걸음 전에 함). **(ⅱ) 학습 경로 채점 건전성** — 같은 init 을 학습 경로 자료형(bf16 몸통 · 머리 fp32 — §15.38 ④)으로 채점한 값(= 경보 기준점)을 같은 기준 점수와 대조. 점검(probe 를 받았으면)과 학습 run 0 지점에서 **언제나** 함 | ~~문항 단위 정답 판정(보기 우도 최대) 일치율 ≥ 0.99 · 경보 묶음 평균 차 ≤ 0.2%p(경보 문턱 `drop_pp` 2%p 의 10분의 1) — [설계 범위] 처음 문안 「점수 차 0(같은 계산)」은 eval(단일 장·고정 배치 `BATCH_V1` — eval.md §3 ⑦) 과 이 도구(FSDP 두 장 bf16)의 합산 순서가 달라 성립 보장이 없었음; 이 도구도 eval 의 배치 구성(문항 순서·배치 크기)을 따름. 동점(우도 차 < 1e-6) 문항 수는 보고~~ 〔2026-11-28 — bf16 학습 경로로는 닿을 수 없는 문턱이었음(실측 0.94 · 머리 fp32 0.975~0.984 — §15.37); 「합산 순서 차」만 허용하는 문턱은 같은 자료형에서만 뜻이 있음〕 **(ⅰ)** 부분마다 줄 단위 일치율 ≥ 0.99 · 경보 묶음 평균 차 ≤ 0.2%p · 개발 기출 정확도 차 ≤ 0.2%p(값·뜻 그대로 — 같은 자료형의 합산 순서 차만 허용, 실측 1.0 · 0 ㉡ §15.37 A) · 이 도구도 eval 의 배치 구성을 따름 · 동점(우도 차 < 1e-6) 줄 수는 보고. **(ⅱ)** 부분마다 일치율 ≥ 0.90 · 기준 쪽 1·2 위 간격 ≥ 1.0 nat 인 줄 가운데 고른 보기가 뒤집힌 줄 ≤ max(1, 그 부분 줄의 0.1%) — 평균 차 · 뒤집힘 비율 · 뒤집힘 균형(맞음→틀림 대 틀림→맞음)은 **보고만**(자료형 잡음이라 판정 재료가 아님 — §15.38 ③). 문턱은 계약 상수(§15.38 ⑤) | `probe` 없는 점검은 「보고 — 학습 run 에서 함」, 있으면 시작 안 함. 학습 run 에서 어긋나면 첫 걸음 전에 `preflight_check_failed`(⑤b) — 메시지가 (ⅰ)(평가 조건 불일치: 망각 문항의 init · 배치 구성 · 자료형)과 (ⅱ)(학습 경로 채점 결함: 분할 · 혼합 정밀 · LoRA 감쌈 — 도구 결함으로 보고)를 가름 |
| ⑥ | MFU · 장당 최대 메모리 · 결정 조건의 속도 비용(켬/끔 같은 걸음 시간 비) · 디스크 | 메모리는 사전 검사 식과 ±30% · **MFU 는 판정이 아니라 보고**〔PT9〕: MFU(= 6 × 매개변수 × tok/s ÷ (장 수 × `compute.gpu_peak_bf16_tflops` × 10¹²) — 분석 §5.4 와 같은 근사)가 `preflight.mfu_report_below` 미만이면 보고에 「원인 확인 필요」 표시(산출은 냄 — 사람이 승인 화면에서 원인을 보고 승인하거나 거절; 계획 초안 §2.7 ⑥ 「원인 확인 뒤 출발」) | 메모리 어긋남은 시작 안 함. MFU 는 산출을 막지 않음 — **Gemma 비교 학습 조건(D2-0563 ⑧)은 다른 키·다른 검사**(§15.11). 결정성 비용은 보고만(크면 사람에게 — 계획 초안 §2.3) · 〔2026-11-29 §15.40 ②〕 비교 run = 본 run 의 반대 조건(`kernel_determinism`) |
| ⑦ | 문서 경계 마스킹 처리량 손실(§15.5) | 손실 ≤ `preflight.doc_mask_max_throughput_loss` 이거나 `doc_mask = false` | `cpt.training.doc_boundary_mask: false` 로 |
| ⑧ | 시퀀스 첫 BOS 측정(§15.5) — 접두 있는 모델만 | 보고(추천 값) — `seq_start_bos` 가 null 이면 ⑧ 결과를 보고 적을 때까지 학습 run 은 `param_value_missing` | — |

- **처리량은 학습 경로의 걸음 시간으로만**(평가·저장 시간을 뺀 걸음 시간의 중앙값 — v1 은 기록 칸이 실제의 1.42배였음, 분석 §5.4). trace 줄에 `step_seconds`·`grad_norm`·`clipped`(자르기 걸림)·`eval_seconds`·`save_seconds` 를 더함(판 3 trace — 판 1 칸은 그대로).
- **학습 계획**(같은 산출 `plan.json` — 〔§15.30 ②〕 재개 저장 간격·예상 장비 시간·⑥ 디스크 어림은 실행 열쇠 밖 `resume_every_tokens` 에 기대므로 plan.json·measure 가 아니라 `logs/plan_device_time.json`): 전체 걸음 T·구간별 걸음·예열 W·감쇠 시작 A·평가 지점·병합 지점·재개 저장 간격·마스킹·`seq_start_bos`(바닥은 적지 않음 — 이 점검이 받지 않으므로; 바닥은 `pretrain` 의 measure `cpt.schedule`), 그리고 **예상 장비 시간** = 전체 학습 토큰 ÷ 실측 tok/s × (1 + 실측 평가·저장 몫) — 시간·일로. 학습 자료 쪽 점검표(blend `mix.adequacy` — 필요 토큰·원천 몫·반복·망각 위험 지표)를 요약해 같은 보고에 옮겨 적어 사람이 **한 화면**에서 「필요 토큰 × 장비 시간」을 보게 함(옮기는 값은 입력 manifest 의 값 그대로 — 다시 계산하지 않음).
- 사람 확인: `report` 를 `pmodel decide` 로 승인 → 본 크기 `train`·`stable`·`pretrain` run 이 `preflight@approved` 를 받아야 시작(§15.2). 장비·모델·설정이 바뀌면 점검을 다시(입력 정체가 달라 `preflight_mismatch`). 장비 기한(2026-12-04) 뒤 더 좋은 장비가 오면 그 장비에서 점검만 다시 돌림(짧음 — §15.17 표).
- 오류: 점검 실패는 **`preflight_check_failed`**(class human · exit 2 — 회복 = 메시지의 점검 번호별 행동, 위 표 끝 칸). 산출을 내지 않음(실패한 점검이 승인될 길이 없게). 「보고」 항목(⑤b 미실행·⑥ MFU·⑧)은 산출을 막지 않음.

### 15.10 학습률 탐침 · 감쇠 바닥 탐침 · 파일럿 자료(D2-0563 ③ · config `cpt.decay_floor` — 〔PT1·PT2〕 순서를 하나로)

- **학습률**(〔PT2〕): `cpt.lr_peak_candidates` 의 점마다 `train` 한 run — **본 학습 자료**(승인된 본 blend 산출)의 main 구간 앞 `lr_probe_tokens` 토큰(정수 `budget_tokens`), 일정 = **`warmup_stable`**(§15.4 — 예열 W 는 이 run 의 T 로, 감쇠 없음, 바닥 없음), 입력 `preflight` = 본 자료의 승인된 점검(일정 칸은 대조 밖 — §15.2). 탐침 평가 = `final` 을 eval 이 읽어 도메인 개발 평가·망각 감시(경보 벤치 + HRM8K 보고)로 잼(0 지점 = init). 고르는 일은 사람(「도메인 이득·망각 함께 보고 선택」) → config `cpt.training.lr_peak`. 레시피에 리터럴을 둘 수 없으므로 점마다 갈래 덮어쓰기 자리(`experiments.arm_params.lr_probe_<n>.lr_peak` — mix.md §19.3 ⑤ 와 같은 장치)로 넘기고〔배선 CP-w — 자리는 `cpt.training.arms.lr_probe_<n>.lr_peak`·덩이 `cpt.training.arms.lr_probe_schedule`, §15.31 ② (가)〕, 일정은 탐침 셋이 같은 덩이 하나(`budget_tokens` = `cpt.training.lr_probe_tokens` 의 값, `decay = warmup_stable`, 나머지 칸은 `cpt.training.schedule` 과 같음)를 받음 — 레시피는 덩이에 잎을 끼우지 못하므로(spine `cfg_get`) 덩이를 통째로 두는 자리 이름은 배선 회차가 정함(그 덩이와 `cpt.training.schedule` 의 같은 칸이 갈라지지 않는지 배선 시험). 한계: v1 은 이득 절반·망각 정점이 첫 0.027B 에 있었는데(분석 §5.3) 탐침은 끝(약 0.05B) 하나만 잼 — 이른 지점은 파일럿의 `points`(0.025B·0.05B·0.1B…)가 보임.
- **모델마다 같은 격자·같은 기준**(분석 §6 — v1 은 학습률 8배 차가 모델 비교에 섞였음): 비교 학습 후보마다 같은 세 점. **Gemma** 는 판 3 엔진(소프트캡을 지키는 손실 — 점검 ①)으로 다시 잰 값만 씀(D2-0563 ⑧).
- **감쇠 바닥**(`decay_floor = probe` → 0·1%·10% — 〔PT1〕 순환을 끊은 순서): 본 크기·실제 감쇠 길이에서 정한다(D2-0029 「LR·감쇠는 본 크기에서」).
  1. 파일럿 B1 **첫 시드**를 `stable` 로 일정 유지 구간 끝(A − 1)까지 — 바닥을 받지 않으므로 바닥이 정해지기 전에 돈다. 산출 `state`.
  2. 바닥 후보마다 `pretrain` + `resume_from: <그 state>` — **파일럿 자료의 감쇠 구간 전부**(A…T)를 그 바닥으로(갈래 덮어쓰기 ~~`experiments.arm_params.floor_<zero|hundredth|tenth>.decay_floor`~~ → 〔배선 CP-w〕 `cpt.training.arms.floor_<…>.decay_floor` — §15.31). 탐침 길이에 새 키 없음 — 감쇠 길이는 학습 자료가 정함(§15.4). 셋 다 `final`·`merged`·`points` 를 내고 eval 이 같은 개발 평가로 잼.
  3. 사람이 고름 → config `cpt.decay_floor`. **고른 후보의 산출이 곧 파일럿 B1 첫 시드의 결과**(같은 학습 — 탐침을 버리지 않음). B1 둘째 시드와 본 CPT 는 고른 바닥으로 `pretrain`(처음부터 끝까지).
  - 잠정 바닥값은 **두지 않는다**: 바닥을 쓰는 첫 run 이 위 2 의 탐침 자체이고, 그 앞 run(출발 점검·학습률 탐침·`stable`)은 바닥을 받지 않으므로 기다릴 값이 없다. 비용 = 감쇠 구간 둘을 더 돎(㉠ 어림 — 파일럿 약 10.5~13억 토큰의 20% × 2 = 약 4.2~5.2억 토큰, 계획 초안 §2.4 의 A100 ×2 8B 추정 처리량 약 4,400 tok/s 로 약 1.1~1.4일; 파일럿 크기는 아래 식, 필요 토큰은 분석 §11 안 B 38.3억~47.4억 × Qwen3-8B 1.10배). 짧은 감쇠(예 0.05B)로 재면 약 0.7일 덜 들지만 실제보다 가파른 감쇠에서 고른 값을 늘려 써야 해서 고르지 않음(설계 범위).
  - 처음 문안·옛 서술과의 관계: 계획 본문 P8 「짧은 재워밍 → 감쇠 바닥은 P6 probe 결과」(재가열은 D2-0563 ④ 로 금지, P6 대리 탐침은 혼합 순위만 — D2-0029)와 계획 초안 §2.6·§4 의 「3주차 본 크기 바닥 탐침」은 이 순서로 대체(3주차 본 크기 탐침 = 학습률만). rebuild-plan.md P8·P7.5 본문을 같은 커밋에서 고침.
- **파일럿 자료**(P7.5 — 감쇠 구간이 있어야 `wsd` 파일럿이 됨): 본 blend 와 같은 레시피를 줄인 모양 = blend 의 **문서 표집 갈래**(mix.md §27.10 — 도메인 문서를 표집하고 되새김은 비율로 따라옴, 구간·문답 밀도·반복은 같음). 표집 몫 = max(`stop_rule.pilot_tokens` ÷ 필요 토큰, `stop_rule.pilot_budget_share`)(사람 결정 D2-0102 ② 의 파일럿 크기 식을 D2-0562 뒤 「본 예산 = 승인된 본 blend 의 필요 토큰 `mix.adequacy.required_tokens.total`」로 읽은 것 — §15.16 verdict 줄과 같은 읽기). 값은 조율자가 승인된 본 blend 의 measure 로 계산해 갈래 덮어쓰기 자리에 적음(배선 회차). 본 자료의 앞부분을 잘라 쓰지 않는 까닭: 앞부분은 main 구간뿐이라 감쇠 구간(문답을 더 붙이는 구간 — D2-0212 ③)이 파일럿에 없게 됨.

### 15.11 장비 기한 · 기본 경로 · Gemma 조건(D2-0563 ⑦⑧ — 도구 규칙이 아니라 값 자리)

- 이 도구는 장비를 가정하지 않는다(§14 — `compute.*` 만 읽음). D2-0563 ⑦ 의 기본 경로(A100 ×2 + Qwen3-8B)는 config 값(`compute.gpus`·`gpu_memory_gb`·`gpu_peak_bf16_tflops`·`base_model.primary`)으로만 실현되고, 기한(2026-12-04)에 그 값을 적는 일은 조율자(open.md Q2-110 의 기한 항목). 이 서버 A100 ×2 에서 8B·8,192 가 메모리 사전 검사를 통과하려면 융합 손실·활성값 재계산이 필요할 수 있다(계획 초안 §2.1 — 추정, 점검 ⑥ 이 실측).
- **Gemma 비교 학습 조건**(D2-0563 ⑧ — 〔PT9〕 일반 경로의 MFU 보고 문턱과 다른 키): ① 판 3 엔진으로 학습률 탐침을 다시 함(§15.10) ② 대상 장비 점검 ⑥ 의 실측 MFU ≥ `cpt.training.gemma_compare_mfu_min`(0.25 — 사람 값 「25% 이상」). ② 는 학습 run 의 파라미터 **`mfu_min_required`**(float \| null, 기본 null = 검사 없음)로 집행: 값이 있으면 precheck `edges.preflight_mfu` 가 받은 승인 점검의 measure `cpt.throughput.mfu` 와 대조해 미달이면 **`mfu_below_required`**(config · 2 — 「이 학습은 출발 점검의 MFU 가 <값> 이상일 때만 돕니다(실측 <MFU>). 사람 결정의 조건이므로 기준을 낮추려면 먼저 결정을 받습니다」). 비교 학습 배선 회차가 Gemma run 에만 `params_from_config: mfu_min_required: cpt.training.gemma_compare_mfu_min` 을 실음 — 이 도구는 모델 이름을 모름. 처음 문안은 한 키(`preflight.mfu_min`)로 두 뜻을 다뤄, 기본 경로(Qwen3-8B)가 MFU 24% 면 결정 없이는 못 떠나고 문턱을 낮추면 Gemma 조건도 같이 풀렸다.

### 15.11a 장비 후보 둘 — A100 80GB ×8 · H200 ×2(사람 결정 D2-0580, 2026-11-21 — 확정 전) 다시 계산

> D2-0580: 본 학습 장비 = **A100 80GB ×8 또는 H200 ×2**(어느 쪽인지 확정 전) · 「하드웨어 제한은 생각하지 마」. §15.11 의 기본 경로(12-04 까지 없으면 A100 ×2 + Qwen3-8B — D2-0563 ⑦)는 **대체**. 장비 값의 자리는 그대로 `compute.*` 평평한 키(§14.5 안 B) — 확정 전이라 두 후보의 값은 config `compute` 머리 주석에 예시로만 두고(데이터 아님), 확정되면 조율자가 `compute.gpus`·`gpu_memory_gb`·`gpu_peak_bf16_tflops` 셋을 적는다(그 값을 읽는 run — 후보 관문 ⑤ 등 — 이 그때 다시 돎). 아래 수는 모두 이 절의 식으로 내가 계산한 어림 ㉠ 이고 **실측이 아니다** — 정본은 확정 장비의 출발 전 점검(§15.9 ⑥·`plan.json`).

> 〔사람 결정 D2-0635·D2-0636(2026-11-22)〕 **Qwen3-4B 전 과정은 지금 이 서버(A100 80GB PCIe ×2 · NVLink)** — 장비 값은 config `compute` 지금 값 그대로(바꾸지 않음), 4B 전체·LoRA 메모리(2장 FSDP2 · 1장)와 처리량·일정의 다시 셈은 `docs/design/qwen3-4b-current-server.md` §3·§4 가 정본(이 절의 두 후보 장비 표는 서버 이전 뒤 8B·14B 의 기록). 8B 전체 학습은 이 서버 식에 들어가지 않음(같은 식 — 그 문서 §3).

**장비 값(확정 때 적을 셋)**

| 후보 | `compute.gpus` | `gpu_memory_gb` | `gpu_peak_bf16_tflops` | 장당 쓸 수 있는 메모리(× (1 − `train_memory_headroom_share` 0.10)) |
|---|---|---|---|---|
| A100 80GB ×8 | 8 | 80 | 312(지금 값 그대로 — A100) | 72 GB |
| H200 ×2 | 2 | 141 | 989(제조사 표기 bf16 밀집 — 확정 때 사람이 카드 사양으로 확인 ㉢) | 126.9 GB |

**병렬화**: 둘 다 한 기계 안 FSDP2 완전 분할(§13 — 다중 노드 없음). 걸음당 64 시퀀스(`cpt.training.schedule.grad_accum` 64)는 8·2 로 나누어짐(§13.2 조건) — A100 ×8 은 장마다 8 시퀀스(장당 `micro_batch` 1 × 누적 8), H200 ×2 는 32. 한 걸음의 전체 토큰·순서는 장 수와 무관(§13.2)이라 **같은 학습 자료·같은 정점 학습률이면 두 장비의 학습이 같은 학습**(허용오차 §13.5) — 장비가 바뀌어도 탐침·파일럿을 다시 하지 않고 출발 전 점검만 다시(§15.9).

**메모리 — §13.4 식(체크포인팅 켬, seq 8,192, 장당 시퀀스 1)**: 장당 = ① `P × 16 ÷ N` + ② `(뿌리 + 층 2개) × 6` + ③ 로짓 `seq × 어휘 × 12` + ④ `seq × hidden × (층 × 2 + 34)`. ③ 은 융합 손실을 끈 식이다 — `cpt.training.memory.fused_loss: true`(§15.6)면 로짓을 조각으로 셈해 ③ 이 거의 사라지므로 **「③ 뺀 값」을 융합 손실 켬의 하한 어림**으로 함께 적음(정확한 ③′ = 조각 길이 × 어휘 × 12 — 조각 길이는 C2 가 구현값을 계약 상수로 고정하고 이 식에 넣음 〔설계 범위 — C2 회차 몫〕). 모양 = 고정한 판의 config.json ㉠(2026-11-21 이 기계 캐시) · 매개변수 = ckpt 반입 실측 몸통 ㉡(ckpt.md §14.3) 또는 safetensors 전체 크기 ÷ 2(시각 탑 포함 — 보수 쪽).

| 모델(등록부 이름 / 판) | 매개변수 P · hidden · 층 · 어휘(묶임) | A100 ×8: 장당(③ 뺀 값) → 판정(72) | H200 ×2: 장당(③ 뺀 값) → 판정(126.9) |
|---|---|---|---|
| `qwen3-8b-base`·`qwen3-8b-instruct` | 8.19B · 4096 · 36 · 151,936(안 묶임) | 44.7(29.7) → **통과** | 93.8(78.9) → **통과** |
| `qwen3.5-9b-base` | 8.95B(몸통) · 4096 · 32 · 248,320(안 묶임 가정) | 60.4(36.0) → **통과** | 114.1(89.7) → **통과** |
| `gemma-4-12b`(·`-it`) | 11.91B(몸통) · 3840 · 48 · 262,144(묶임) | 62.4(36.7) → **통과** | 133.9(108.1) → **융합 손실 켬이면 통과** |
| Qwen3.8-27B(캐시 판 `1d4bf0f…` — 기반/지시 구분 미확인) | 27.8B(전체) · 5120 · 64 · 248,320 | 106.8(82.3) → **거부** | 273.4 → **거부** |
| Gemma-4-31B(지시 `gemma-4-31B-it` 캐시 판 `842da37…`, 기반 `google/gemma-4-31B` 미반입) | 31.3B(전체) · 5376 · 60 · 262,144(묶임) | 109.5(83.8) → **거부** | 297.2 → **거부** |

- 〔2026-11-21 사람 결정 D2-0587 ①〕 **Qwen3.5 는 모델 후보에서 빠짐**(~~후보 = Qwen3-8B · Gemma-4-12B~~ → 〔D2-0593 로 대체〕 후보 = Qwen3-4B · 8B · 14B — 아래 줄 · config `base_model.model_choice`) — 위 표의 `qwen3.5-9b-base` 줄은 계산 기록으로 남김. LoRA 갈래의 메모리는 §15.24 ⑧(Qwen3-8B 장당 A100 ×8 약 25GB · H200 ×2 약 36GB).
- 〔2026-11-21 사람 결정 D2-0593〕 **이번 주기 후보 = Qwen3-4B · Qwen3-8B · Qwen3-14B**(기본·공식 지시 짝 — Gemma-4-12B 도 빠짐, 값의 정본 config `base_model.model_choice`·`instruct_pairs` — 이 도구는 모델 이름을 모르고 `compute.*`·입력 체크포인트의 모양만 읽음). 세 크기 모두 **같은 Qwen 토크나이저**라 필요 토큰 어림(약 32.1억 ㉡ D2-0578)을 그대로 쓴다. 아래는 이 절의 식으로 낸 어림 ㉠ — ~~4B·14B 는 이 기계 HF 캐시에 없어 모양을 공개 모델 카드 값으로 넣었다 ㉢~~ → 〔2026-11-21 사람 결정 D2-0597 — 사람이 내려받은 판 고정(4B 기반 906bfd4b…·지시 1cfa9a72… · 14B 기반 0b0bd373…·지시 40c06982…)〕 **고정 판 config.json 으로 다시 셈 ㉠**: 14B hidden 5,120 · 층 40 · MLP 17,408 · KV 8 × 128 = 1,024 · 어휘 151,936 안 묶임 · safetensors 전체 29,549,721,600 바이트 ÷ 2 → P 약 14.77B · 4B hidden 2,560 · 층 36 · MLP 9,728 · 묶임 · 8,045,591,552 ÷ 2 → P 약 4.02B — 카드 값과 같아 아래 표의 수는 그대로(다시 계산 ㉠: 4B ① 8.04 + ② (뿌리 0.389 + 층 2 × 0.101) × 6 = 3.55 + ③ 14.94 + ④ 2.22 = 28.75 · 14B 29.55 + 13.30 + 14.94 + 4.78 = 62.57 · H200 ×2 각 52.9 · 151.2). 정본은 그 장비의 출발 전 점검.

| 모델 | 전체 사전학습 장당(③ 뺀 값) A100 ×8 → 판정(72) | H200 ×2 → 판정(126.9) | 전체 지시학습 장당(길이 4,096 가정) A100 ×8 / H200 ×2 | tok/s(MFU 35%) A100 ×8 / H200 ×2 | 본 CPT(32.1억) | 파일럿 한 벌(8.0억) |
|---|---|---|---|---|---|---|
| Qwen3-4B | 28.7(13.8) → 통과 | 52.9(37.9) → 통과 | 넉넉함 / 넉넉함 | 약 36,200 / 28,700 | 약 1.1일 / 1.4일 | 약 0.27일 / 0.34일 |
| Qwen3-8B | 44.7(29.7) → 통과 | 93.8(78.9) → 통과 | 넉넉함 / 넉넉함 | 약 17,800 / 14,100 | 약 2.2일 / 2.8일 | 약 0.55일 / 0.69일 |
| **Qwen3-14B** | **62.6(47.6) → 통과** | **151.2(136.2) → 거부**(융합 손실을 켜도 하한 136.2 > 126.9) | 52.7 → 통과 / **141.3 → 거부** | 약 9,900 / (7,800) | **약 4.0일** / (들어가지 않음) | 약 1.0일 / — |

- **14B 는 H200 ×2 에서 전체 매개변수 학습(사전학습·지시학습 모두)이 메모리 식에 들어가지 않는다** — 분할 상태만 장당 118GB(14.77B × 16 ÷ 2). 지금 규칙(전체 매개변수 D2-0127 ② · 옵티마이저 메모리 절감 금지 D2-0167 ②)에서 14B 를 학습하려면 A100 80GB ×8(장당 62.6GB) 또는 H200 ×4(장당 92.1GB — 걸음당 64 시퀀스를 4 가 나눔) 이상이 필요하다. 14B 를 후보로 두고 장비를 H200 ×2 로 정하면 14B 는 측정(추론)만 하고 학습 후보에서 빠진다 — 어느 쪽인지는 열린 결정 Q2-223.
- 14B 를 주 모델로 고르면 시범 2×2 의 사전학습 4.4벌은 A100 ×8 약 4.4일(8B 약 2.4일), 지시학습 1억 토큰당 약 2.8시간(8B 약 1.6시간 · 4B 약 0.8시간 — 같은 식). LoRA 사전학습(§15.24 ⑧ 식)은 14B 도 두 장비 모두 들어간다(H200 ×2 장당 약 47GB 어림 — 동결 bf16 14.8GB + 어댑터(r 256 · 모든 선형 — 약 1.03B) 상태 8.2GB + 모은 몫 4.4GB + 로짓 14.9GB + 활성값 4.8GB).
- **30B 급 전체 파라미터 학습은 두 후보 모두에서 들어가지 않는다** — ① 분할 상태(`P × 16 ÷ N`)만으로 A100 ×8 에서 31B 가 62.5GB, ② 모은 몫 14.4GB 를 더하면 72GB 를 넘음. 들어가려면 장비가 더 크거나(31B 기준 A100 80GB ×16 또는 H200 ×8 어림 ㉠ — 같은 식) 옵티마이저 8비트·CPU 내리기(사람 결정 D2-0167 ② 로 금지) 또는 부분 파라미터 학습(D2-0127 로 금지 — 모델 간 비교가 깨짐)이 필요하다. 그래서 30B 급은 지금 규칙에서 **기준점(추론 — A0 쪽 비교 행)** 으로만 쓸 수 있고, 학습 갈래 모델로 쓸지는 사람 결정(열린 결정 Q2-214 — 갈래 설계 `docs/design/two-lines-post-training.md` §1.5).
- 「A100 ×2 메모리 불가」로 미뤘던 판단(D2-0580 문구 — Qwen3.5·Gemma)은 위 표로 다시 본다: A100 ×8 에서 Qwen3.5-9B·Gemma-4-12B 모두 융합 손실 없이도 들어감, H200 ×2 에서는 Gemma-4-12B 만 융합 손실이 필요. Gemma 비교 학습 조건(D2-0563 ⑧ — 손실 고친 엔진으로 학습률 다시 · MFU ≥ `gemma_compare_mfu_min`)은 그대로이고, MFU 는 확정 장비의 출발 전 점검으로 잰다.

**처리량·일정 어림**(가정: MFU 35% — 계획 초안 §2.4 와 같은 가정 ㉡, tok/s = 0.35 × N × 최대치 ÷ (6 × P); 필요 토큰 = 장부 D2-0578 의 어림 약 32.1억(행정규칙 첨부 제외 — Qwen 토크나이저 기준 ㉡; 다른 토크나이저 모델은 그 토크나이저로 다시 셈) · 파일럿 = 그 25%(약 8.0억 — 몫 식 §15.10) · 평가·저장 5% 더함)

| 장비 | 8B tok/s | 본 CPT(32.1억) | 파일럿 한 벌(8.0억) | 파일럿 전체(B1 첫 시드 80% + 바닥 셋 각 20% + 둘째 시드 = 2.4벌) | + 되새김 0 갈래(1벌) | 12B(Gemma) 배수 |
|---|---|---|---|---|---|---|
| A100 80GB ×2(옛 기본 — 비교) | 약 4,440 | 약 8.8일 | 약 2.2일 | 약 5.3일 | +약 2.2일 | × 약 1.45 |
| **A100 80GB ×8** | 약 17,800 | **약 2.2일** | 약 0.55일 | 약 1.3일 | +약 0.55일 | × 약 1.45 |
| **H200 ×2** | 약 14,100 | **약 2.8일** | 약 0.69일 | 약 1.7일 | +약 0.69일 | × 약 1.45 |

- 〔2026-11-21 사람 결정 D2-0603 ①③〕 **본 CPT 기본 되새김 0.25 → 0.0** 이라 위 표의 「본 CPT 32.1억」은 되새김 0.25 기준이다. 되새김 0 이면 필요 토큰 ≈ 도메인 원문 24.07억 + 문답 0.78억 = **약 24.9억(≈ 25억)**(D2-0578 내역 ㉡ 에서 되새김 7.25억을 뺀 계산 ㉠ — 도메인 반복 상한 `cpt.epochs_max` 는 그대로, 억지 반복 없음) → 같은 가정으로 **A100 ×8 약 1.7일 · H200 ×2 약 2.2일**(옛 A100 ×2 약 6.8일), 파일럿 한 벌(25% — 약 6.2억) A100 ×8 약 0.43일 · H200 ×2 약 0.54일. 정본은 승인된 본 blend 의 `mix.adequacy.required_tokens`(KCI 승인 뒤 다시 셈 — D2-0603 ③). 되새김 값이 0 이 아닌 쪽으로 확정되는 경우(시범 일반 하락 > 5%p — 0.05·0.10)는 필요 토큰이 약 26.2억·27.6억(도메인 ÷ (1 − r) 어림 — 빈 코드 채널 회계 전)으로 는다. 시범 2×2 와 「+ 되새김 0 갈래」 열은 원래 되새김 0 이라 그대로.
- 여러 장에서 MFU 가 35% 보다 낮을 수 있음(장 사이 통신 — 한 기계 안 NVLink 라 크게 떨어지지 않는다고 보지만 실측 전) — 일정은 출발 전 점검 `plan.json` 의 예상 장비 시간이 대체.
- 학습률 탐침 3점(각 5,000만 토큰): A100 ×8 약 2.3시간 · H200 ×2 약 3.0시간(옛 A100 ×2 약 9.5시간). 대리 탐침(1.7B)은 장비가 크면 여러 run 을 장마다 나눠 동시에 돌릴 수 있어(한 run = 1~2장) 약 4배 빨라짐(어림 — 옛 9회 3.0~3.7일 ㉡ → A100 ×8 약 0.8~1.0일).
- **일정 영향**(§15.17 일정표 대체 — 장비 확정·반입 날짜는 아직 모름): GPU 줄이 약 3~4배 짧아져 본 CPT 끝이 장비 반입 뒤 약 1주 안쪽(대리 탐침 약 1일 → 본 blend 승인 → 출발 점검 → 학습률 탐침 반나절 → 파일럿 약 2일 → 보고 → 본 CPT 약 2~3일). **임계 경로는 GPU 가 아니라 구현 회차(C2~C5·E-fp·eval V1·V2·응답 재작성)와 사람 확인**으로 옮겨 간다. 장비 반입 날짜가 정해지면 조율자가 장부 행으로 일정을 다시 적는다(D2-0570 의 12-04 기한·「12-24~01-08 본 CPT」는 대체).

### 15.12 파라미터(계약 판 3 — 판 2 이름·뜻 그대로 + 더하기, 그리고 넓히기 둘: `schedule.budget_tokens` null 허용 · `schedule.lr_peak` 선택 — 〔PT13〕 처음 「더하기만」은 부정확)

| 이름 | 꼴 | 기본 | 출처(config) | 정체 |
|---|---|---|---|---|
| `schedule.budget_tokens` | int ≥ 1 \| null | (필수 칸) | `cpt.training.schedule.budget_tokens` | 안 — null = 한 바퀴(구간 있는 binidx 만) |
| `schedule.decay` | enum `linear_to_zero`·**`wsd`**·**`warmup_stable`**(〔PT2〕 `train` 만) | — | `cpt.training.schedule.decay`(탐침은 탐침 일정 덩이 — §15.10) | 안 |
| `schedule.warmup_share` · `warmup_min_steps` | float(0, 0.5) · int ≥ 0 | 칸 없음(`wsd`·`warmup_stable` 에서 필수 — `warmup_steps` 와 함께 주면 `param_invalid`) | `cpt.training.schedule.*` | 안 |
| `decay_floor` | enum `zero`·`hundredth`·`tenth`·`probe` | 없음 — `pretrain`·`train`+`wsd` 에서 필수(값이 `probe` 면 `param_value_missing`), `stable`·`preflight`·`warmup_stable` 은 받지 않음(`param_invalid` — §15.4 〔PT1〕) | `cpt.decay_floor`(바닥 탐침은 갈래 덮어쓰기) | 안 |
| `doc_mask` | bool | false | `cpt.training.doc_boundary_mask` | 안 |
| `seq_start_bos` | enum `none`·`doc_prefix` \| null | `none` | `cpt.training.seq_start_bos` | 안 |
| `fused_loss` | bool | false | `cpt.training.memory.fused_loss` | 안 |
| `activation_checkpointing` | bool | false(판 2) | `cpt.training.memory.activation_checkpointing` | 안(판 2) |
| `checkpoints` | `{resume_every_tokens, eval_points_tokens[], eval_every_tokens_after}` \| null | null(= 재개 저장·내보내기 없음 — 판 2 동작). `pretrain` 은 필수, `train` 은 `eval_points_*` 를 받지 않음(재개 간격만) | `cpt.training.checkpoints` | `resume_every_tokens` 만 **cache_ignore 꼴로 뺌**(재개 간격은 산출 바이트를 바꾸지 않음), 나머지 안 |
| `merge` · `merge_k` | enum `last_k_average`·`none` · int ≥ 2 | `none` · 3 | `cpt.merge` · `cpt.merge_k` | 안 — `pretrain` 은 `last_k_average` 만, `stable` 은 받지 않음 |
| `forgetting_alarm` | `{enabled, after_tokens, drop_pp, ci_excludes_zero, acknowledged_until_tokens}` \| null | null(= 끔) — `stable`·`pretrain` 에서만 받음 | `cpt.training.forgetting_alarm` | **cache_ignore**(§15.8) |
| `domain_alarm` 〔감사 TC12 — D2-0595 「§15.12 표에 행 추가」〕 | `{enabled, after_tokens, consecutive, ci_level, acknowledged_until_tokens}` \| null | null(= 끔) — `stable`·`pretrain` 에서만 받음(§15.8a) | `cpt.training.domain_alarm` | **cache_ignore**(§15.8a) — 그래서 판정 칸(`judged`·`low`·`alarm_at`)은 measure 에서 빼고 logs 로(D2-0595 처분 (b) — 다음 cpt 회차가 코드에 옮김, §15.25 계약 질문 ①) |
| `lr_peak` | float > 0 \| null | 칸 없음(구 판은 `schedule.lr_peak`) | `cpt.training.lr_peak` | 안 — 아래 둘째 줄 |
| `preflight` | `{share, lr_peak, mfu_report_below, doc_mask_max_throughput_loss}`(〔PT9〕 처음 `mfu_min` 을 `mfu_report_below` 로 — 뜻 = 보고 문턱) | — | `cpt.training.preflight` | `preflight` 명령에서만 받음(다른 명령이 받으면 `param_invalid`) |
| `mfu_min_required` | float(0, 1) \| null | null(= 검사 없음 — 기본값이면 해시에서 빠짐) | 비교 학습 배선이 Gemma run 에만 `cpt.training.gemma_compare_mfu_min` | 안 — `train`·`stable`·`pretrain`(§15.11 〔PT9〕) |
| `early_window_tolerance` | float ≥ 0 | — | `mix.share_tolerance.share_abs` | `preflight` 명령에서만 — 점검 ③(허용 = max(이 값, 3σ̂) — §15.9 〔PT12〕) |
| `gpu_peak_tflops` | float > 0 | — | `compute.gpu_peak_bf16_tflops` | ~~**cache_ignore**(장비 값 — §14.2 와 같은 이유; `preflight` 의 MFU 계산에만)~~ 〔§15.30 ② — 감사 TT3〕 **실행 열쇠 안**(`preflight` 만 받음 · 기본 null 이면 params 해시에서 빠짐 — MFU 측정값과 학습 관문 `edges.preflight_mfu` 가 이 값에 기댐) |

- **판 2 산출 정체 보존**: 새 파라미터가 기본값이면 params 해시·resolved_config 에서 뺌(§13.6 의 `ADDED_PARAMS_OMIT_IF_DEFAULT` 목록에 더함). `schedule` 객체의 새 칸(`warmup_share`·`warmup_min_steps`)도 **없으면 없는 대로** 해시에 듦(pydantic 기본값을 채워 넣지 않음) — tiny run 의 `schedule`(config `cpt.tiny_wiring` 그대로)은 판 2 와 같은 해시. 구현 회차가 §13.6 과 같은 방식의 전/후 대조로 증명.
- **정점 학습률 자리 둘**: 판 1 의 `schedule.lr_peak`(tiny — config `cpt.tiny_wiring.lr_peak`)와 판 3 의 독립 파라미터 `lr_peak`(본 크기 — `cpt.training.lr_peak`, 탐침 갈래는 덮어쓰기 자리). 본 크기 값을 `schedule` 안에 둘 수 없는 까닭: 레시피 `params_from_config` 는 덩이를 통째로 싣거나 잎 하나를 싣을 뿐 덩이에 잎을 끼워 넣지 못함(spine `cfg_get`), 그리고 탐침 갈래는 학습률만 바꿔야 함. 그래서 `schedule.lr_peak` 는 선택 칸이 되고, **둘 다 오거나 둘 다 없으면 `param_invalid`**(같은 값이 두 곳에 있지 않게). `cpt.training.schedule` 에는 `lr_peak` 칸을 두지 않음. 〔PT13〕 이 규칙은 `train`·`stable`·`pretrain` 에만 — **`preflight` 명령은 `lr_peak`·`schedule.lr_peak` 를 둘 다 받지 않고**(오면 `param_invalid`) `preflight.lr_peak` 로만 돈다(정점을 고르기 전의 점검이라 정점 자리가 둘이 되지 않게).

### 15.13 precheck · postcheck · measures · 오류(더함)

- precheck: `edges.anneal_phase`(§15.4 — mix 기록값 대조 〔PT6〕) · `edges.preflight_same`(§15.2 — 장비 쪽 칸만 〔PT2〕) · `edges.preflight_mfu`(§15.11 — `mfu_min_required` 가 있을 때만 〔PT9〕) · `edges.resume_same`(§15.7 — `resume_from` 이 있을 때 〔PT1〕) · `edges.doc_index`(§15.5) · `params.no_rewarm`(§15.4) · `params.values_present`(lr_peak·decay_floor·seq_start_bos 가 필요한 run 에서 null·probe 면 거부) · `params.command_fit`(명령별로 받지 않는 파라미터 — `stable` 의 바닥·병합, `preflight` 의 정점 학습률, `warmup_stable` 의 바닥 — 가 오면 `param_invalid`) · `inputs.probe_shape`(망각 문항의 토큰 id 가 init 토크나이저 안, `probe.json.init` = 받은 init 의 content_id 〔PT5〕, 기준 묶음 이름·문항 수 기록) · `env.disk_free`(§15.7). 점검 ⑤b(§15.9)는 precheck 가 아니라 `stable`·`pretrain` 의 첫 걸음 전 단계(모델을 올려야 잴 수 있음 — 실패하면 쓰기 전이라 산출 없음).
- postcheck: `final`·`merged` = 판 2 그대로 + `cpt.schedule_recompute`(trace 의 걸음별 lr = §15.4 식 다시 계산) · `cpt.merge_recompute`(병합 지점 목록·평균 식 재계산 — 가중치 sha 대조는 비용 때문에 첫 텐서 하나) · `points` = `cpt.points_listed`(지점 목록 = 계획 · 지점마다 `checkpoint.json` 의 tokens_seen — `stable` 은 A − 1 끝 지점 포함, 이은 `pretrain` 은 A 뒤만) · `state` = `cpt.state_shape`(`state.json` 의 step = A − 1·`phase_at_end = stable`·params_digest) · `report` = `cpt.preflight_recompute`(표의 통과 판정을 측정값에서 다시 냄).
- measures(더함): `cpt.phases{main, anneal: {steps, tokens, tail_dropped}}` · `cpt.schedule{decay, warmup_steps, anneal_start_step, floor, lr_end}` · `cpt.early_replay_share{window_steps, replay_share, phase_share}` · `cpt.forgetting_watch`(§15.8) · `cpt.throughput{step_seconds_median, tokens_per_s, mfu, mfu_below_report}` · `cpt.preflight{checks{①…④, ⑤a, ⑤b, ⑥…⑧: pass|fail|report}, early_window{window_tokens, diff, sigma_hat, bound}, probe_vs_eval{agree_share, avg_diff_pp, ties}, …}`(preflight 만 — `probe_vs_eval` 은 `stable`·`pretrain` 의 `cpt.forgetting_watch.baseline` 에도) · `cpt.plan{…}`(preflight 만).
- 오류(새): `rewarm_forbidden`(config · 2 — 「init 체크포인트는 학습률을 바닥까지 내린 뒤의 것입니다(phase_at_end = anneal). 다시 예열해 올리면 이득을 잃습니다(D2-0563 ④). 일정 유지 구간의 상태(state)에서 갈라 이어 가거나 처음부터 학습합니다」) · `preflight_mismatch`(input · 2 — 「승인된 출발 점검이 이 학습과 다른 자료·모델·설정으로 만들어졌습니다(메시지의 다른 칸). 같은 설정으로 `preflight` 를 다시 돌려 승인한 뒤 실행합니다」) · `preflight_check_failed`(human · 2 — 「출발 전 점검 <번호> 가 통과하지 못했습니다: <내용>. §15.9 표의 행동을 따르고 점검을 다시 돌립니다. 기준값을 바꾸려면 먼저 결정을 받습니다」) · `forgetting_alarm`(human · 2 — §15.8 문안) · `disk_insufficient`(resource · 2 — 「출력 자리의 여유 디스크가 재개 상태·내보내기 어림의 1.2배보다 적습니다(<필요>·<여유>). 자리를 비우거나 config `cpt.training.checkpoints` 의 내보내기 지점을 줄입니다(지점을 줄이는 것은 설계 범위 — 장부에 적음)」) · `param_value_missing`(config · 2 — 사람·탐침이 정할 값(정점 학습률·감쇠 바닥·시퀀스 첫 BOS)이 비었음, 기본값으로 대신하지 않음) · `mfu_below_required`(config · 2 — §15.11 문안 〔PT9〕). `preflight_check_failed` 는 학습 run 의 첫 걸음 전 ⑤b 실패에도 씀(「학습 시작 전 망각 채점이 eval 의 기준 점수와 맞지 않습니다(일치 <값>·평균 차 <값>). 망각 문항(forgetting_probe)이 이 init 으로 만들어졌는지, 두 도구의 배치 구성이 같은지 확인합니다」). 판 2 오류의 recovery 가운데 `cpt.tiny_wiring.micro_batch` 를 가리키는 둘(`gpu_memory_insufficient`·`oom`)은 「본 크기 run 이면 `cpt.training.schedule.micro_batch`」를 덧붙임(사본 `errors.py` 와 같은 커밋).

### 15.14 타입 — types.toml 제안(구현 회차에 test-engineer 와 함께 — record 문자열은 시험 오라클이 파싱하므로 이 회차에 쓰지 않음)

> 〔2026-11-21〕 아래 제안은 **§15.22 ① 에서 types.toml 에 확정**(달라진 점은 그 표). 끝 토큰 검사 자리(§15.8b 의 「checkpoint_hf 쪽」)도 §15.22 ① 이 이김.

- `cpt_preflight`(뿌리 타입): `report.json{checks, measures, plan, inputs{train, init}, params_digest}` · checks `layout.files_present`·`cpt.preflight_shape` · requires 없음(소비자 `train` 이 `edges.preflight_same` 로 대조).
- `checkpoint_series`(뿌리 타입 — `checkpoint_hf` 의 is_a 자식으로 두지 않음: 자식이면 spine 타입 대조가 하나짜리 체크포인트 자리에 묶음을 통과시킴): `points/<tokens_seen>/{model/, tokenizer/, tokenizer-audit.json, checkpoint.json}` + `series.json{points[{tokens_seen, step, phase, merged_member}]}` · checks = 지점마다 `checkpoint.files_present`·`checkpoint.meta_shape` + `series.listed`.
- `cpt_train_state`(뿌리 타입 — 생산 `stable`, 소비 `pretrain` 의 `resume_from`): 분할 상태(모델·옵티마이저·난수·데이터 위치) + `state.json{step, tokens_seen, phase_at_end, schedule, num_gpus, binidx, init, params_digest}` — 같은 `num_gpus` 로만 이어 감(다르면 `param_invalid`). checks `cpt.state_shape`.
- `forgetting_probe`(생산자 eval — eval 계약 안건 〔PT3·PT5〕): 문항·순환 줄 `{bench, subset, item_id, rotation, prompt_ids, option_ids[], gold, ref_logprobs[]}`(`ref_logprobs` = eval main 이 init 으로 잰 보기별 로그 확률 — 점검 ⑤b 의 대조 값) + `probe.json{benches[{name, subset_rule, items, in_alarm_avg, qc_ref}], excluded_benches[{name, reason}], tokenizer_line, render, init, items}`(`in_alarm_avg = false` = 법률 하위 — 보고만; `qc_ref` = 그 벤치가 지난 품질 확인 산출). requires `tokenizer.line_present`.
- `checkpoint_native` 의 `checkpoint.json` 에 `schedule` 칸(§15.4) — 없으면(판 1·2 산출) 재가열 검사는 「알 수 없음 → 통과」(옛 tiny 산출은 감쇠 끝이지만 배선 시험 전용).
- `binidx`: 새 칸 없음(구간·문서 색인은 mix 판 7 · mix.md §27.3 의 `doc_unit` 표시만 읽음).

### 15.15 판 · 호환 · 레시피(구현 회차가 함)

- `contract_version` 2 → **3**(〔PT1〕 `stable` 을 더해도 같은 판 — 구현 전 문안), `[compat] compatible_from = 1` 유지 — 근거: 구간 없는 binidx + `linear_to_zero` + 새 파라미터 기본값이면 학습 경로·산출 바이트가 판 2 와 같음(§15.12 첫 줄의 증명). 승인된 `cpt-tiny`·`cpt-tiny-trace` 는 「끝남(호환)」으로 남아야 함 — 구현 커밋 전후 `plan_stage` run_key 와 `pmodel status --json` 의 `tiny_cpt` 상태 대조(시험).
- tool.toml: `commands = ["train", "stable", "pretrain", "preflight"]`, `[[consumes]]` 셋(`preflight` — `["train", "stable", "pretrain"]`·`probe` — `["stable", "pretrain", "preflight"]`(preflight 는 선택)·`resume_from` — `["pretrain"]` 〔PT1〕; 기존 `train`·`init` 은 네 명령 모두), `[[produces]]` — 기존 `final` 에 `commands = ["train", "pretrain"]`, `trace` 에 `["train", "stable", "pretrain"]`, 새 `points`(`["stable", "pretrain"]`)·`merged`(`["pretrain"]`)·`state`(`["stable"]`)·`report`(`["preflight"]`), `cache_ignore` 에 `forgetting_alarm`·`gpu_peak_tflops`(+ `checkpoints.resume_every_tokens` 는 객체 안 칸이라 `params_for_identity` 가 뺌 — 계약 시험 「cache_ignore 는 최상위 이름」과 맞는지 구현 회차가 확인, 안 맞으면 `resume_every_tokens` 를 최상위 파라미터로 올림), `[measures]`·`[errors]` 더함, `[parameters]` 는 pydantic 에서 재생성.
- 레시피(배선 회차 — 지금 없음 〔PT1·PT2〕 순서를 하나로): `blend_main`(→ 사람 승인 — 필요 토큰 점검표) → `preflight_main`(본 자료 — → 사람 승인 — 장비 시간) → `lr_probe_<n>` ×3(`train`, `warmup_stable`) → (사람이 `cpt.training.lr_peak`) → `blend_pilot`(문서 표집 갈래 — mix.md §27.10) → `preflight_pilot`(→ 승인) → `pilot_b1_s1_stable`(`stable`) → `pilot_b1_s1_floor_<바닥>` ×3(`pretrain` + `resume_from`) → (사람이 `cpt.decay_floor` — 고른 갈래가 B1 첫 시드 결과) → `pilot_b1_s2`(`pretrain`) → … → `cpt_main`(`pretrain` — 또는 `stable` + `pretrain` 이어서). 장비 값 배선은 §14.4 그대로. eval 단계는 `points`·`final`·`merged` 를 읽는 갈래로(eval 계약). 망각 문항 `probe` 는 init 마다 eval 이 만든 산출을 `@v<N>` 으로 고정해 받음(같은 init 의 학습 셋이 같은 문항·같은 기준 점수를 씀).

### 15.16 영향받는 도구 · 문서

- **mix** — blend 의 필요 토큰·적정성 점검표(mix.md §27 — 이 도구 `preflight` 가 요약을 옮겨 적음), 문서 단위 표시(`blend.json.doc_unit`). 〔PT6〕 감쇠 구간 몫은 mix 가 `mix.shares.anneal_tokens` 에 적은 값·허용을 이 도구가 읽음(한 곳). 파일럿 자료 = blend 문서 표집 갈래(mix.md §27.10 — M4 범위).
- **eval** — `forgetting_probe` 를 만드는 명령(〔PT3〕 경보 벤치 = §15.8 의 객관식 넷 — 품질 확인 통과분만, KMMLU-Pro·MMLU-Pro 법률 하위는 보고만, HRM8K 는 넣지 않음; 개발 부분집합을 나누는 규칙과 크기는 eval 계약 — 경보 묶음 평균 하락의 95% 반폭이 `drop_pp`(2%p)보다 넉넉히 작게; 렌더 = 그 모델 렌더; init 으로 잰 문항별 기준 로그 확률 `ref_logprobs` 를 함께 — 점검 ⑤b), `checkpoint_series` 의 지점을 평가하는 길(HRM8K 등 생성 채점 벤치의 평가 지점 보고 포함), 학습률·바닥 탐침의 `final`·`merged` 평가. eval 계약 회차 — 선행: 벤치 반입(eval.md §21.8 H0)·품질 확인(eval.md §24). **지금 eval 구현 회차와 겹치지 않게 그 회차 뒤**(§15.17 표).
- **ckpt** — 산출 `checkpoint.json` 의 새 `schedule` 칸을 이어 적지 않음(학습 산출만 씀 — ckpt import 는 무관). 후보 관문 ⑤ 메모리 식은 그대로(보수적).
- **verdict·파일럿(P7.5)** — 파일럿 크기 식의 「본 예산」(`stop_rule.pilot_budget_share` × 예산)은 고정 상한이 없어졌으므로(D2-0562) **승인된 blend 산출의 필요 토큰**(`mix.adequacy.required_tokens.total`)으로 읽음 — verdict 재정의 회차가 그 자리를 consumes 로 바꿈. 〔PT7〕 **지금 그 값을 읽는 곳은 verdict 도구가 아니라 레시피 단계 둘** — `prereg_oc`(run `v1`)·`prereg`(run `v1`)가 `params_from_config: cpt_budget_tokens: cpt.budget_tokens` 를 받고 `tools/verdict/src/pmodel_verdict/prereg.py` 의 파일럿 크기 식(`pilot_size_formula`)이 값이 있으면 max(`pilot_tokens`, 값 × `pilot_budget_share`)를 사전 등록 문서에 적음(㉠ recipe.yaml·prereg.py). 그래서 **`cpt.budget_tokens` 에 값을 적지 않는다** — mix 에는 「참고값」(mix.md §27.1)이지만 이 두 단계에서는 파일럿 크기를 조용히 바꾸고 두 단계를 실행 열쇠 변경으로 낡게 함(지금은 `stop_rule.prereg_enabled = false` 라 꺼져 있어 낡을 것 없음). verdict 재정의 회차가 이 두 단계의 `cpt_budget_tokens` 를 「승인된 본 blend 산출의 필요 토큰」 입력으로 바꾸고 config 주석의 경고를 지움. 영향받는 도구 목록에 **verdict(`prereg_oc`·`prereg` 두 단계)**.
- **spine** — 바꿀 것 없음(명령별 선택 산출·many 아닌 묶음 산출·cache_ignore 객체 파라미터는 기존 규칙). 확인 항목: `pmodel decide` 화면이 blend `mix.adequacy`·cpt `cpt.plan` 요약을 보여 주는지(없으면 `pmodel show` 로 읽음 — ux 안건).
- **문서** — `docs/plan/compute-budget.md`(장비 소요 시간의 정본을 점검 보고로) · `docs/plan/rebuild-plan.md` P6~P8(조율자).

### 15.17 구현 회차 · 선후 · 일정표(tool-builder cpt · test-engineer 분리 — 이 회차는 코드 없음 · 〔PT4·PT5〕 2026-11-20 다시 짬)

| 회차 | 내용 | 선행(실제 의존) | 어림 |
|---|---|---|---|
| **C1** | 구간별 데이터 순서·한 바퀴(§15.3) · `wsd`·`warmup_stable` 일정·바닥·재가열 금지·`checkpoint.json.schedule`(§15.4) · `edges.anneal_phase`(mix 기록값 대조) · `params.command_fit` · trace 새 칸(걸음 시간·기울기 노름·자르기) · 판 2 호환 증명 | mix M4(구간 있는 실산출 — 없으면 fixture) | 1 실작업일 |
| **C2** | 엔진: 문서 경계 마스킹(블록 대각·위치 다시 셈·경계 표지 뺌) · 융합 손실(소프트캡 포함, 동일성 시험·음성 대조) · `seq_start_bos` · 메모리 식 고침 — 한 장·FSDP 두 경로 모두 | C1 | 1.5 실작업일 |
| **C3** | `stable`·`pretrain` 명령 · 재개 상태(부분 산출)·재개 동일성 · `points` 내보내기 · `merged`(감쇠 구간 k 평균) · `state`(`stable`) · `resume_from`(`pretrain`)·`edges.resume_same` · `env.disk_free` | C1 | 1.5 실작업일 |
| **C4** | `preflight` 명령 — 점검 ①~④·⑤a·⑥~⑧·측정·`plan.json`(장비 시간 + blend 점검표 요약) · ⑤b 는 `probe` 를 받으면(없으면 「보고」) · `edges.preflight_same`(장비 쪽 칸) · `mfu_min_required`·`edges.preflight_mfu` | C1~C3(④ 저장 → 재개가 C3) · mix M4 | 1.5 실작업일 |
| **E-fp**(eval 계약·구현) | eval `forgetting_probe` 명령(§15.16) — 경보 벤치 넷·법률 하위 표시·`ref_logprobs` | **지금 진행 중인 eval 구현 회차 뒤** · 벤치 반입(eval.md §21.8 H0 — HAE-RAE·MMLU-Pro 등, 사람 승인 네트워크 1회) · 품질 확인(eval.md §24 — 경보 벤치 넷의 표본 확인, MMLU-Pro 층화 2,000 두 에이전트 확인) | 계약 0.5 + 구현 1 실작업일(품질 확인 실행 시간은 eval.md §24 비용 표 — 직접 확인) |
| **C5** | 망각 경보(`probe` 채점·⑤b(학습 run 첫 걸음 전)·판정·멈춤·인정 이어 가기) | C3 · E-fp | 1 실작업일 |

- 〔2026-11-21 D2-0587 ③·D2-0590〕 **C-lora**(시범 2×2 의 LoRA 사전학습 경로 — §15.24 ⑪): C3·C4 뒤 어느 때든(C5 와 독립 — 경보는 같은 규칙), 파일럿 배선 전. 약 1.5 실작업일.
- **순서**: **mix M4 → C1 → C2 → C3 → C4 → E-fp → C5**(처음 문안·장부 D2-0568 의 「C1 → C2 → C4 → C3 → C5」는 C4 의 점검 ④ 가 C3 을, 점검 ⑤ 가 eval 망각 문항을 요구해 성립하지 않았음 — D2-0569 조율자 정정과 같은 결론). 점검 ⑤ 를 ⑤a(꼴 — C4 안에서 끝남)와 ⑤b(망각 채점 대조 — 학습 run 첫 걸음 전에 언제나)로 나눠 **본 자료 출발 점검·학습률 탐침이 망각 문항(E-fp·C5)을 기다리지 않게** 했다. 망각 문항이 필요한 첫 run 은 파일럿 `stable`.
- **선행 데이터 일**(구현이 아니라 실행 — 일정표의 가정): 생성 문답·규칙 문답 승인(계획 초안 §4 1주차 ㉢) · 외부 벤치 반입(H0) → eval `trainblock`(외부 벤치 차단 재료 — 본 blend 의 `blocklist_add`, mix §26) · 품질 확인(eval §24 — 경보 벤치 넷 먼저).

**일정표**(추정 — 한국 시간. 가정: 구현 팀은 한 번에 하나(회차마다 감사 고리 2회 안), GPU 는 이 서버 A100 ×2 한 벌을 순서대로(생성 작업과 겹치지 않음), 장비 기한 2026-12-04 에 더 좋은 장비가 없어 기본 경로 Qwen3-8B. GPU 시간은 계획 초안 §2.4 의 추정 처리량 약 4,400 tok/s(MFU 35% 가정 ㉡)·필요 토큰 약 42~52억(분석 §11 안 B 38.3억~47.4억 ㉡ × Qwen3-8B 1.10배 ㉡)으로 ㉠ 계산 — 실제 값은 본 자료 출발 점검의 `plan.json` 이 대체)

| 주(시작) | 일 | 선행 | GPU(A100 ×2) |
|---|---|---|---|
| 11-20 | 이 계약 보완 → 감사 | — | — |
| 11-21~11-27 | mix M4(판 8 — §26 + §27 + 문서 표집, 약 2일) → C1(1) → C2(1.5) → C3(1.5) · 병행(실행): 생성 문답 승인 · 외부 벤치 반입(H0, 사람 승인) → `trainblock` | 계약 감사 통과 | 짧은 시험만 |
| 11-28~12-03 | C4(1.5) · 본 blend 실규모(잠정 B1 레시피)·대리 갈래 blend · eval 구현 회차 끝 → E-fp(1.5) → C5(1) · 병행: 품질 확인(경보 벤치 넷) | M4·C1~C3 · `trainblock` · eval 회차 | — |
| **12-04** | **장비 기한** — 기본 경로 기록(open.md Q2-110). 대상 장비의 첫 GPU 작업은 아래 대리 탐침(이 서버)·본 출발 점검(12-08 경)이라 **기한은 첫 대상 장비 작업보다 며칠 앞** — 기한 뒤 장비가 바뀌어도 출발 점검만 다시(짧음) | — | — |
| 12-04~12-08 | 대리 탐침 9회(1.7B — `docs/plan/compute-budget.md` §3 의 3.0~3.7일 ㉡, 대리 일정 값 자리는 아래 남은 일 ①) → 사람: 레시피 값(되새김·문답 양 — 잠정 값 확정) | C1·C2 · 대리 갈래 blend | 대리 탐침 약 3.0~3.7일 |
| 12-08~12-10 | 본 blend 확정 run → 사람 승인(필요 토큰 점검표 — D2-0562) → 본 출발 점검(1/50 — 약 0.8~1.0억 토큰, 약 0.22~0.27일 ㉠) → 사람 승인(장비 시간) → 학습률 탐침 3점(3 × 5,000만 토큰 — 약 9.5시간 ㉠) + 개발 평가 → 사람: 정점 학습률 | C4 · 대리 결과 | 약 0.7일 + 평가 |
| 12-10~12-11 | 분석 계획 고정·서명(계획 초안 §3.2 — 파일럿 시작 전) · 파일럿 blend(표집 — 몫 0.25 ㉠: 필요 토큰이 20억을 넘으면 max 의 둘째 항) → 파일럿 출발 점검(약 1.3~1.7시간 ㉠) → 승인 | 정점 학습률 · C5 · E-fp | 약 0.1일 |
| 12-11~12-20 | 파일럿: B1 첫 시드 `stable`(파일럿 약 10.5~13억 토큰의 80%) → 바닥 후보 셋 감쇠(각 20%) → 사람: 바닥 → B1 둘째 시드 `pretrain` — CPT 합 약 7.0~8.6일 ㉠(평가·저장 5% 포함) | 파일럿 점검 승인 | 약 7.0~8.6일 |
| 12-20~12-24 | 고정 짧은 SFT(B0·B1·학습 곡선 지점)·개발 평가 → 파일럿 보고 → 사람: 본 CPT 진행 | SFT 도구 판 | SFT 크기 미정(compute-budget §3) |
| 12-24~01-08 | 본 CPT `pretrain`(약 11.6~14.4일 ㉠ — 평가·저장 5% 포함) → 병합 → 개발 평가·망각 감시 → SFT 로 | 사람 진행 결정 | 약 11.6~14.4일 |

- **12-04 기한과의 관계**: 구현이 끝나는 때(C5 — 약 12-03)와 기한이 거의 같고, 대상 장비가 실제로 필요한 첫 작업(본 출발 점검)은 대리 탐침 뒤 약 12-08 이다. 계획 초안 §4 의 「3주차(12-04~)에 점검·본 크기 탐침」은 구현 선후(위 순서)와 대리 탐침이 혼합 값을 먼저 정해야 하는 점(본 blend 승인 전)을 넣으면 약 4~5일 늦다. 본 CPT 끝은 약 01-08(계획 초안 §4 의 01-15 보다 앞이지만 **여유 0** — 감사 고리·사람 확인 대기·GPU 겹침을 넣으면 1~2주 늦어질 수 있음).
- **바닥 탐침의 위치**(〔PT1〕): 계획 초안 §4 의 3주차가 아니라 **파일럿 안**(12-11~12-20 칸). 본 출발 점검·학습률 탐침·`stable` 은 바닥을 받지 않아 기다리지 않음.

**남은 일·감사 후속**(이 회차에 계약으로 닫지 못한 것 — 담당과 시점)

| # | 무엇 | 담당 · 시점 |
|---|---|---|
| ① | 대리 크기 학습(1.7B — `train` + `wsd`)의 정점 학습률·감쇠 바닥 자리: config 에 없음. 갈래 사이 같은 값이면 순위 비교에는 족하나 값의 근거(대리 모델로도 학습률 3점을 잴지)는 대리 탐침 배선 계약에서 | contract-designer · 대리 탐침 배선 회차(12-04 전) |
| ② | eval `forgetting_probe` 계약(경보 벤치 넷·개발 부분집합 크기·`ref_logprobs`) — eval.md 는 지금 다른 회차가 구현 중이라 이 회차에 쓰지 않음 | contract-designer · eval 구현 회차 뒤(E-fp) |
| ③ | 〔PT12〕 점검 ③ 의 σ̂ 를 M4 건조 실행 자료로 미리 계산해 「창 약 4,200만 토큰 · 오탐 확률」 확인(식은 §15.9 에 고정) | data-engineer · M4 건조 실행 |
| ④ | 〔PT15〕 `docs/overview/config-summary.md` 재생성 — 이 회차에 계획 정합 검사 오류(Q2-131 겹침)를 open.md 머리말 꼴로 풀고 재생성함(커밋 참조) | 끝남 |
| ⑤ | `pmodel decide` 화면이 blend `mix.adequacy`·cpt `cpt.plan` 요약을 보이는지(§15.16 spine 줄) | ux-manager · 배선 회차 |
| ⑥ | config `stop_rule.pilot_tokens`·`pilot_budget_share` 주석의 「`cpt.budget_tokens` × 이 값」을 「승인된 본 blend 의 필요 토큰 × 이 값」으로(decision.yaml — 이 회차 범위 밖) | verdict 재정의 회차 |
| ⑦ | 장부 D2-0568 의 구현 순서·일정 문구는 결정 행이라 고치지 않음 — D2-0569(조율자 정정)와 이 절이 정본 | 조율자 · 다음 장부 행 |

- 시험(회차마다 test-engineer): 일정 식 재계산(음성 대조 — 감쇠 시작을 한 걸음 미룬 사본) · `warmup_stable` 의 W 가 이 run T 기준(본 학습 T 로 센 사본 → 잡힘) · `stable` 이 바닥을 받으면 거부 · `stable` + 이은 `pretrain` 의 걸음별 학습률·지점 목록 = 끊지 않은 `pretrain` · 다른 binidx 의 상태로 이으면 거부 · 재가열 거부 · `edges.anneal_phase` 가 mix 의 정상 산출(허용 안 몫)을 받음(처음 문안 식 → 거부되던 사본을 음성 대조로) · 마스킹 켬에서 앞 문서 토큰을 바꿔도 뒤 문서 손실이 같음(끔에서는 달라짐 — 음성 대조) · 융합/일반 동일(소프트캡 뺀 사본 → 잡힘) · 끊고 이음 = 끊지 않음 · 병합 지점 목록 · ⑤b 가 다른 init 의 probe 를 거부·배치 구성을 바꾼 사본에서도 허용 안 · 경보가 0.1B 지점에서는 안 울림 · 경보 평균에 법률 하위가 안 듦 · 인정 값으로 이어 가면 산출 정체 같음 · MFU 미달이 일반 run 의 점검 산출을 막지 않음·`mfu_min_required` 가 있으면 거부 · 판 2 산출 바이트 불변.

### 15.18 v1 에서 가져온 것 · 버린 것(D2-0054 — 분석 §8·§13·§15 경유, v1 코드 `dsm/pipeline/stages/s08_select/cpt_pilot.py`·`s09_pretrain/` 는 구현 회차가 직접 읽음)

- 가져온 것: 기울기 자르기 1.0·예열·전체 매개변수(9억 토큰 발산 없이 완주 — 분석 §13) · 체크포인트를 held-out 으로 다시 재는 구조(→ `points` + eval) · 융합 손실(Liger — 단 소프트캡 포함을 시험으로 강제) · 52걸음마다 저장(→ 재개 간격).
- 버린 것: 코사인 두 번(1단계 감쇠 → 2단계 재가열 — C2, 분석 §5.2) → `wsd` + 재가열 금지 · 「안정 상한의 절반」 학습률 규칙(분석 §15) → 이득·망각으로 사람이 고름 · 누적 토큰 ÷ 단계 시간 처리량(1.42배 과대 — C4) → 걸음 시간 중앙값 · 문서 경계 마스킹 없음(C5) → 켬(처리량 규칙 안에서) · 학습 중 BPB 를 채널당 8문서로(C6) → 개발 평가 지점은 eval 이, 경보는 망각 감시 부분집합 전체로 · 투입본 실측 없이 출발 → blend 점검표 + 출발 전 점검 승인.

### 15.19 구현 기록 C1(2026-11-20 — tool-builder · 계약 본문은 바꾸지 않음)

- **구현한 것**(`tools/cpt` — 새 모듈 `schedule.py`): 구간 있는 binidx 읽기(`blend.json.phases` · `qa_items`·`exposure` 파일 허용 · docs 줄 `phase` 대조) · 구간별 순서 `sha256-doc-phase-1`·한 바퀴(`binidx.assemble_phased` — 구간마다 걸음 단위로 맞춰 이어 붙여 걸음이 두 구간에 걸치지 않음, A = main 걸음 + 1) · 일정 `wsd`·`warmup_stable`·감쇠 바닥 · precheck `params.command_fit`·`params.values_present`·`edges.anneal_phase`(mix 기록 `mix.shares.anneal_tokens` 대조)·`params.no_rewarm` · 일정 조건(W < A − 1 · T − A ≥ 2 · W < T)과 정점 자리 둘·바닥 필수·`budget_tokens: null` 은 구간 있는 자료만을 `params.schema` 로 · postcheck `cpt.schedule_recompute`(trace lr 재계산 + 꼴별 불변식 + `checkpoint.json.schedule` 대조) · 산출 `checkpoint.json.schedule` · trace `step_seconds`·`clipped` · `data_order.json.phases` · measures `cpt.phases`·`cpt.schedule` · 오류 `rewarm_forbidden`·`param_value_missing` · `contract_version` 3(`compatible_from = 1` 유지).
- **설계 범위 안의 결정**: ① 「판 2 경로」 = 구간 없는 binidx + `linear_to_zero` — 이 경로만 trace 판 3 칸·`checkpoint.json.schedule`·`data_order.phases` 를 쓰지 않음(판 2 바이트 보존), 엔진에는 걸음별 학습률 목록 대신 판 1 식 그대로(`lrs = None`) ② W 의 반올림은 파이썬 `round`(짝수 반올림) ③ `decay_floor` 는 `train` 에서 `wsd` 만 받고 `linear_to_zero` 도 거부(바닥이 쓰이지 않는 값이 실행 열쇠에 들지 않게 — 계약은 warmup_stable 만 적음) ④ 구간 끝에서 한 걸음을 못 채운 시퀀스는 학습하지 않음 — 토큰 장부 `beyond_budget`(판 1 의 「걸음 밖」과 같은 뜻), 구간별로는 `cpt.phases.<구간>.tail_dropped` ⑤ `cpt.tail_tokens_dropped` 는 구간 있는 자료면 `{main, anneal}`(§15.3 ① 글자 그대로 — 판 2 경로는 정수) ⑥ `data_order.phases[].steps·sequences` 는 이 run 이 실제로 돈 몫(표본 limit 이면 앞부분), `first_step` 은 계획 자리 ⑦ `clipped` = 자르기 전 전체 기울기 노름 > 1.0, `step_seconds` = 걸음 시작부터 옵티마이저 걸음 뒤 동기화까지(평가·저장은 C3 에서 따로) ⑧ `init` 은 `checkpoint_hf` 와 is_a 하위 `checkpoint_native` 를 받음(§15.2 표 — 판 2 코드는 `checkpoint_hf` 만 받아 앞 학습 산출에서 잇지 못했음, 재가열 검사가 뜻을 가지는 자리) ⑨ 재계산 허용 상대 1e-12.
- **판 2 호환 증거**(㉠ 2026-11-20, GPU 없이): CPU 구동기(`tests/cpu_cli_driver.py` — 엔진 두 자리만 CPU 분할 학습 경로로 바꿔 cli 전 경로를 돎)로 같은 합성 입력(구간 없는 binidx + tiny 일정 꼴)을 판 2 코드(커밋 2a00908 의 `tools/cpt/src`)와 판 3 코드로 학습 — 가중치·`config.json`·`checkpoint.json`·`trace.jsonl`·`data_order.json` sha256 과 params 해시가 같음(옛 코드 두 번도 같음), 산출 파일 목록 같음, `resolved_config.yaml` 은 `contract_version` 2→3 한 줄만 다름, measures 는 새 칸 둘(`cpt.phases` null·`cpt.schedule`)만 더해짐. 골든 `tests/fixtures/c1_legacy_golden.json`, 시험 `test_cpu_legacy_path_bytes_equal_v2_code_golden`.
- **GPU 시험 대기**: 한 장 경로(`engines/hf.py` 단일 프로세스)의 `lrs`·판 3 trace 칸은 GPU 를 쓰지 말라는 회차 지시로 실행하지 않음(CPU 로는 같은 배선의 분할 학습 경로만 돎). 다음 GPU 창에서 `test_cpt.py::test_train_twice_same_content_ids` 와 같은 꼴로 wsd 한 번.
- **v1 에서 가져온 것/버린 것**(읽은 v1: `dsm/tools/train/run.py` — HF Trainer `lr_scheduler_type = cosine`·`warmup_steps`·`max_grad_norm`, `dsm/pipeline/stages/s08_select/cpt_pilot.py` — 같은 꼴 2단계): 가져옴 — 기울기 자르기 1.0(→ 걸음마다 `clipped` 기록), 예열 걸음. 버림 — 단계마다 일정을 처음부터 다시 세워 예열을 되풀이하던 구조(2단계 재가열) → `checkpoint.json.schedule` + `params.no_rewarm`, Trainer 내장 일정 이름에 맡기던 것 → 식을 도구 안에 두고 사후 검사가 다시 셈.

### 15.20 구현 기록 C2(2026-11-21 — tool-builder · 계약 본문은 바꾸지 않음)

- **구현한 것**(`tools/cpt` — 새 모듈 `engines/lossfn.py`): 파라미터 `doc_mask`·`seq_start_bos`·`fused_loss`(셋 다 기본값이면 params 해시에서 빠짐) · 문서 경계 마스킹(위치 번호를 문서 머리에서 0 부터 다시 셈 → transformers 의 묶인 시퀀스 블록 대각 인과 마스크, 경계 표지 −100, 학습 전 자기 점검) · 시퀀스 첫 BOS `doc_prefix`(`binidx.pack_layout`·`pack_stream` — 문서 길이만으로 정해지는 짜기, 접두가 비면 `none` 으로 동작·기록) · 융합 손실(몸통 마지막 은닉 상태만 만들고 조각마다 lm_head·소프트캡·교차 엔트로피를 활성값 재계산으로 감쌈) · 한 장 경로(`hf.train`)와 분할 경로(`fsdp._worker`)가 같은 손실 함수를 부름(분할 경로는 감싼 모듈을 FSDP 뿌리 묶음으로) · 메모리 식 ③ 융합 손실 몫 · precheck `edges.doc_index`(마스킹 단위 `doc_unit = occurrence` · 데이터셋마다 색인 문서 수 = docs 줄 수)·`params.values_present`(접두 있는 자료에서 `seq_start_bos` null → `param_value_missing`)·`params.implemented`(융합 손실은 시험한 구조만) · postcheck `cpt.doc_mask_recount`(색인만으로 경계 수를 다시 세어 measure·엔진·장부 대조) · 장부 사유 `doc_boundary_labels` · measures `cpt.throughput`·`cpt.doc_mask`·`cpt.loss_path` · 걸음 시간을 trace 에서 빼 trace 산출의 `logs/step_seconds.json` 으로(D2-0576 ②).
- **설계 범위 안의 결정**: ① 판 3 손실 경로(마스킹 또는 융합 손실 켬)의 걸음 손실 = 표지 손실 합 ÷ 그 걸음 유효 표지 수 — 마스킹을 켜면 시퀀스마다 유효 표지 수가 달라 「조각 평균의 평균」이 장 수·조각 크기에 따라 달라지므로(§13.2 위반). 둘 다 끔이면 transformers 평균 손실 경로 그대로(바이트 보존) ② 마스킹은 위치 번호가 0 으로 돌아가면 블록 대각 마스크를 만드는 transformers 경로(5.19 `masking_utils.find_packed_sequence_indices`)를 씀 — 계약의 「길이 목록을 받는 어텐션 경로」와 같은 결과(시험: 앞 문서를 바꿔도 뒤 문서 손실 차 0, 뒤 문서를 따로 계산한 손실과 상대 1e-7). **캐시가 켜지면 조용히 꺼지므로**(㉠ 실측 — eval 모드 기본값에서 마스킹 안 걸림) 모든 순전파에 `use_cache=False` 를 주고, 학습 전 자기 점검(앞 문서 토큰을 바꿨을 때 뒤 문서 은닉 상태 변화가 마스킹 끔 변화의 0.001 배 이하)을 통과해야 학습함 — 못 하면 `param_value_not_implemented` ③ 융합 손실 조각 = 1,024 토큰(`FUSED_LOSS_CHUNK_TOKENS` — 잠정, 실측은 GPU 시험 대기) · 받는 구조 = `qwen3`·`gemma4`·`gemma4_text`(동일성 시험을 통과한 것만 — 다른 구조는 precheck 거부) ④ 마스킹 켬은 학습 자료가 `doc_unit = occurrence` 를 선언해야 받음(판 1 mix cpt binidx 처럼 칸이 없으면 거부 — 단위가 선언되지 않은 경계로 마스킹하지 않게) ⑤ 장부: out = 학습한 시퀀스가 덮은 **원 열** 토큰(시퀀스 첫 BOS 로 붙인 접두는 원 열 밖 — `cpt.doc_mask.prefix_tokens_inserted` 로 따로) − 손실에서 뺀 경계 표지(마스킹 켬 — 사유 `doc_boundary_labels`). 그래서 in = out + Σ dropped 가 닫히고, 마스킹·접두 둘 다 없으면 판 1 장부와 같은 값 ⑥ 접두를 붙인 시퀀스가 문서 접두 한가운데서 시작하면 원 열은 머리 + 접두 길이부터 읽음(접두 토큰이 두 번 들지 않게) ⑦ 판 2 경로 정의(`is_legacy`)에 「`doc_mask`·`fused_loss` 끔이고 접두가 실제로 붙지 않음」을 더함 — 셋 중 하나라도 켜면 판 3 산출 꼴(trace `clipped`·`checkpoint.json.schedule`) ⑧ 자기 점검은 eval 모드·기울기 없음(난수 소비 없음 — 학습 결정성에 영향 없음), 분할 경로는 모든 순위가 같은 입력으로 ⑨ `hf.train` 에 시험용 `device`(기본 cuda) — 한 장 경로를 CPU 로 돌려 두 경로를 GPU 없이 대조(CPU 구동기 `PMODEL_CPT_TEST_ENGINE_PATH = single|fsdp|fsdp_n`).
- **동일성 시험**(㉠ 2026-11-21, CPU·fp32·작은 가짜 모델, `tests/test_cpt_c2.py`): 융합/일반 손실·기울기 상대 차 — qwen3(묶임·안 묶임)·gemma4(소프트캡 3.0)·gemma4 다중모달 래퍼 모두 ≤ 4e-7(문턱 1e-5). 음성 대조 — 소프트캡을 빼먹은 융합 손실 사본은 손실 상대 0.60·기울기 1.06(잡힘). 활성값 재계산 켬/끔 — 손실·기울기 차 0, 층 순전파 1 → 2 회(재계산이 실제로 걸림). 마스킹 — 앞 문서를 바꿔도 뒤 문서 손실 차 0(끔 0.30·2.79·0.89), 뒤 문서 단독 계산과 상대 ≤ 1.1e-7, 경계 표지 1개·위치 번호 다시 셈. 음성 대조 — 캐시를 켠 사본은 자기 점검 실패. 두 엔진 경로 — 한 장·분할 1 순위·2 순위가 마스킹 + 융합 손실에서 fp32 손실 곡선 상대 1e-5 안·뺀 표지 수 같음, 융합 끔과도 같음, 마스킹 끔과는 다름. cli 전 경로(CPU 구동기) — 마스킹 + 융합 + 재계산 run 이 세 경로 모두 사후 검사(경계 수지 포함) 통과·뺀 표지 135 = 다시 센 경계 135 = 엔진 135 = 장부.
- **호환 증거**(㉠): 판 2 경로 골든(`c1_legacy_golden.json` — 판 2 코드 2a00908) 그대로 통과. C1 판 3 경로(구간 + wsd, C2 손잡이 기본값)는 C1 병합 뒤 코드(b4f13e8 `tools/cpt/src`)와 가중치·`config.json`·`checkpoint.json`·`data_order.json`·params 해시 sha256 같음, trace 는 걸음 시간 칸만 빠짐(옛 코드 두 번 같음·새 코드 같음 — 골든 `tests/fixtures/c2_v3path_golden.json`). `pmodel status --json` 전후(기준 b4f13e8 대 이 회차, 같은 출력 루트 읽기 전용 그림자): 117 단계 상태·사유 모두 같음(다른 단계 0, 낡음 35 전후 같음). 데이터 검증(data-engineer, 독립 구현): 경계 수·뺀 표지·장부·짜기 규칙·순서 해시 120 대조 전부 일치, 걸음 1 손실을 문서마다 따로 순전파해 trace 와 일치(켬 5.52317 대 5.52316), 음성 대조(위치 0 머리까지 세는 자) 21 대조 어긋남.
- **GPU 시험 대기**: ① 출발 전 점검 ①(대상 모델·장비 bf16 첫 걸음 손실 융합/일반 상대 2e-3 · base 손실과 같음 — C4) ② 융합 손실 조각 크기 실측(처리량·메모리 — 1,024 는 잠정) ③ 마스킹 처리량 손실(점검 ⑦ — sdpa 가 마스크 있는 경로로 바뀌는 비용, 문턱 0.10) ④ 한 장 경로 GPU 실행(CPU 로는 같은 코드가 돎 — cuda 동기화·최대 메모리 칸만 GPU 몫) ⑤ 8장 FSDP(D2-0580 A100 ×8 — CPU 는 2 순위까지).
- **알아낸 것(사람·계약에 올림)**: Qwen3.5(선형 주의 섞인 구조 — 작은 가짜 모델 `qwen3_5_text`)는 위치 번호로 문서를 끊지 못해 마스킹 자기 점검이 실패한다(㉠ 켬 변화 0.22 · 끔 0.33) — `qwen3.5-9b-base` 로 `doc_mask = true` 학습은 지금 엔진이 거부함(선형 주의 층에 문서 길이 목록을 넘기는 경로가 따로 필요). 융합 손실 동일성은 그 구조에서도 0 이나 시험한 꼴이 글자 모델뿐이라 받는 구조에 넣지 않음.
- **v1 에서 가져온 것/버린 것**(읽은 v1: `dsm/tools/train/data.py`·`spec.py`(`boundary_masking: false` — 마스크 열 없음)·`run.py`(`gradient_checkpointing_enable`), Liger 융합 손실과 소프트캡 누락 사고는 분석 문서 §3·§6 경유): 가져옴 — 융합 손실·기울기 체크포인팅(시험으로 동일성 강제), Gemma 소프트캡 30 을 융합 손실 안에서 같은 순서로. 버림 — 문서 경계 마스킹 없음(→ 켬 + 자기 점검), 외부 융합 커널에 머리 처리를 맡기던 것(→ 머리 처리를 모델 정의 그대로 따라 쓰고 구조 허용 목록 · 소프트캡 뺀 사본 음성 대조).

### 15.21 구현 기록 C3(2026-11-21 — tool-builder · 계약 본문은 바꾸지 않음)

- **구현한 것**(`tools/cpt` — 새 모듈 `series.py`(평가 지점·병합 지점·걸음 범위·이어 학습 대조 열쇠·디스크 어림 — precheck·엔진·postcheck 가 같은 함수) · `engines/state.py`(재개 상태 저장·불러오기·평가 지점 내보내기 — 한 장·분할 두 경로가 같은 `Checkpointer`) · `merge.py`(병합·끝 토큰 검사)): 명령 `stable`·`pretrain`(cli 하위 명령 — 명령별 산출 역할 `train` = final·trace 그대로 / `stable` = trace·points·state / `pretrain` = final·trace·points·merged) · 파라미터 `preflight`·`probe`·`resume_from`·`checkpoints{eval_points_tokens, eval_every_tokens_after}`·`merge`·`merge_k`(기본값이면 params 해시에서 빠짐)·`resume_every_tokens`(cache_ignore) · 재개 상태(부분 산출 `_partial/<trace 열쇠>/state/step-<9자리>/` — 파일 fsync 뒤 마지막에 progress.json, 최근 둘) · 같은 명령을 다시 돌리면 마지막 상태에서 이어 감 · 평가 지점 내보내기(`_partial/…/points/<tokens_seen>/model` 에 먼저 쓰고 commit 때 하드 링크) · 병합(지점 bf16 → fp32 합 ÷ k → bf16) · `state`(감쇠 시작 직전 A − 1 끝의 재개 상태 + state.json) · `resume_from`(그 상태에서 A…T) · precheck `edges.resume_same`·`env.disk_free`·`params.command_fit` 명령별 · 제어 입력 `preflight`·`probe` 있음·타입 확인(내용 대조는 C4·C5) · postcheck `cpt.points_listed`·`cpt.merge_recompute`·`cpt.state_shape`·`cpt.eos_preserved`(final·points·merged) · measures `cpt.points`·`cpt.merge`·`cpt.disk` · 오류 `disk_insufficient` · 구간 있는 학습 자료의 학습 열을 **파일로 흘려 쓰고 엔진이 mmap 으로 읽음**(`binidx.assemble_phased_file` — `.bin` 은 mmap 으로 문서 조각만, 문서 목록은 배열) · 경계 검사 EOS·접두 확인도 mmap(문서 끝·머리 토큰만) · 사후 검사 `cpt.order_recompute` 는 쓰지 않고 다시 셈 · 경로 검사(`cpt.no_absolute_paths`)는 큰 파일을 덩이로 읽음(재개 상태 131GB 를 통째로 올리지 않게).
- **선언은 주석으로 둠(보고)**: 산출 타입 `checkpoint_series`·`cpt_train_state`, 제어 입력 타입 `cpt_preflight`·`forgetting_probe` 가 types.toml 에 없어 `load_tool(strict)` 가 거부하므로 tool.toml 의 `stable`·`pretrain` 선언(consumes 셋·produces 셋·`commands`)은 주석 블록으로 두었다 — spine 은 아직 두 명령을 부르지 못함(제품 코드·CPU 시험은 있음). §15.8b 의 검사 이름 `checkpoint.eos_preserved` 는 types.toml 에 없어 도구 범위 이름 `cpt.eos_preserved` 로 씀 → contract-designer 가 타입 넷과 그 검사를 types.toml 에 더하면 주석을 풀고 이름을 옮김.
- **설계 범위 안의 결정**: ① `resume_every_tokens` 를 최상위 파라미터로 올림(§15.15 「계약 시험 cache_ignore 는 최상위 이름 — 안 맞으면 올림」: spine `key_params` 가 최상위 이름만 뺌) — `checkpoints` 객체는 두 칸. config `cpt.training.checkpoints` 덩이에는 세 칸이 함께 있어 배선 때 덩이를 통째로 실을 수 없음(보고) ② 평가 지점 = 목록의 각 토큰 위치·**목록 마지막보다 큰 `eval_every_tokens_after` 의 배수**(0.5B·1.0B… — §15.8a 의 「첫 판정 지점 0.5B·1.0B」와 같은 읽기)·A − 1·T(pretrain)·병합 지점(pretrain), 각 위치를 처음 넘는 걸음 끝(ceil), 디렉터리 이름 = 그 걸음의 tokens_seen. 표본(limit) run 은 마지막 걸음도 지점 ③ 병합 재료 = 내보낸 bf16 지점(학습 중 fp32 주 가중치가 아님 — 산출만으로 다시 셀 수 있게), 더하는 순서 = 걸음 오름차순, 파일 꼴 = 마지막 지점의 model/ 그대로. 병합 지점 반올림 = 파이썬 round(C1 결정 ② 와 같음), 겹치면 한 번. 표본이 감쇠 지점에 못 닿으면 닿은 것만, 없으면 마지막 걸음 하나(표본 산출은 하류가 받지 않음) ④ 재개 상태 꼴 = 한 장 `torch.save`(model.pt·optim.pt·rng_rank0.pt), 분할 = DCP 분할 파일 + 순위별 난수(같은 장 수로만) · 데이터 위치 = 걸음 번호(학습 열은 결정적으로 다시 짬) · 그때까지의 trace 줄·걸음 시간·뺀 경계 표지를 progress.json 에 · 서명 = trace 열쇠 + 첫·마지막 걸음(코드·파라미터가 바뀌면 옛 부분 상태를 쓰지 않음) ⑤ 이어 학습한 pretrain 의 trace·장부·`cpt.doc_mask` 는 **같은 학습의 누적(1…T)** — 상태의 trace 줄·뺀 표지를 이어 받아 끊지 않은 pretrain 과 같은 trace 바이트. `cpt.steps` 는 이번에 돈 걸음(T − A + 1) ⑥ 이어 학습 대조 열쇠 `params_digest` = 정체 파라미터(cache_ignore 뺀 덤프)에서 `decay_floor`·`merge`·`merge_k`·`resume_from` 을 뺀 정렬 JSON 의 sha256 — `limit`·평가 지점·제어 입력 포함 ⑦ 재개 이력(이어 받은 걸음·저장한 걸음·내보낸 걸음)은 trace 산출의 `logs/resume.json` 과 manifest `resumed_from`(정체 밖) — 끊겼다 이은 run 과 끊지 않은 run 의 산출 정체가 같게 ⑧ 디스크 어림 = 매개변수 × (16 바이트 × 재개 상태 수(저장하면 최근 둘 + 쓰는 중 하나, stable 은 + state) + 2 바이트 × 내보내기 수(지점·final·merged)) × 1.2 와 여유 대조 — 8B 상태 131GB(계획 초안)와 같은 크기 ⑨ `stable` 도 `checkpoints` 필수(지점을 내므로) · `train`·`stable` 이 `merge`·`merge_k` 를 받으면 거부(값이 기본이어도 준 것이면) · `train` 이 `preflight` 를 받으면 C4 전까지 `param_value_not_implemented` ⑪ 학습 열 파일·분할 학습 자리·마지막 가중치는 부분 산출 폴더(`scratch/`·`final_model/`)에 쓰고 학습이 끝난 뒤에 산출 쓰기 자리를 만듦(final 은 하드 링크) — 죽은 run 의 찌꺼기가 출력 루트 `_tmp-` 로 남지 않고, 같은 열쇠로 다시 돌리면 처음에 비우며, commit 뒤 폴더째 지움(데이터 검증 지적 ⑧ 을 받아 고침) ⑩ 시험 손잡이 둘 — `PMODEL_CPT_BREAK=kill_after_state:<걸음>`(그 걸음 상태를 쓴 뒤 도구 프로세스를 SIGKILL — 분할 경로는 순위 0 이 부모를 죽이고 PDEATHSIG 로 함께) · `drop_eos`(내보낸 생성 설정의 끝 토큰을 비움).
- **시험**(㉠ 2026-11-21, CPU·작은 가짜 모델, `tests/test_cpt_c3.py`): 빠른 묶음 8(지점·병합 계획, stable 지점 + 이은 pretrain 지점 = 끊지 않은 pretrain 지점, 명령별 거부 5종, 제어 입력 없으면 `input_missing`, 스트리밍 조립 = 메모리 조립 — 파일 바이트·기록값·문서 머리(접두 없음·있음), 이어 학습 상태 변조 거부 — 대조 열쇠·걸음·학습 자료·마디·progress 없음·정점 학습률 바꿈은 `input_invalid`, 장 수는 `param_invalid`, 부분 상태 서명 다르거나 미완성이면 안 받음) · CPU 묶음 9: **stable → pretrain(resume_from) = 끊지 않은 pretrain**(한 장·분할 1 순위 — final·merged 가중치 sha256·trace.jsonl 바이트·지점마다 가중치 같음, 단독 재검사 `postcheck` 통과, 부분 산출 정리) · **일부러 죽였다가 재개**(걸음 20 상태를 쓴 직후 SIGKILL → 같은 명령 → 걸음 20 에서 이어 받음, 죽기 전 낸 지점 2·5·10·20 은 부분 산출에서 그대로) — 한 장·분할 1 순위·**분할 2 순위 모두 trace 바이트·final 가중치 sha256 이 끊지 않은 run 과 같음**(2 순위도 CPU 에서는 바이트 같음 — 계약 허용은 손실 곡선 허용오차) · 병합본 모든 텐서 = 지점 셋의 fp32 평균(bf16) 바이트 같음, 음성 대조(첫 텐서를 바꾼 사본) `cpt.merge_recompute` 가 잡음 · 끝 토큰을 비운 저장(`drop_eos`) → `postcheck_failed`(cpt.eos_preserved) · 바닥까지 내린 final 에서 pretrain 처음부터 → `rewarm_forbidden`. **음성 대조**(사본에서 옵티마이저 상태 불러오기를 뺌): 재개 시험이 걸음 22 부터 trace 가 갈려 실패 — 시험이 재개 결함을 잡음.
- **메모리**(㉠ 합성 구간 있는 binidx, train-hf, 익명 메모리 최대치 `RssAnon` — 파일로 매핑한 쪽은 운영체제가 되찾는 페이지라 뺌): 학습 열 조립 — 2,500만 토큰(문서 31,308)·1억 토큰(문서 125,304): 파일 조립 113.6 → 134.8 MB, 메모리 조립 237.2 → 1,140.1 MB(같은 order_sha256·first_sha256). 파일 조립의 증가분은 문서 수 몫(약 225 바이트/문서 — 정렬 열쇠)이라 토큰 수와 무관 — 실규모 약 32억 토큰을 문서 약 500만으로 치면 약 1.1 GB 어림(메모리 조립은 토큰당 약 12 바이트로 약 38 GB). 엔진 쪽 `torch.from_file(shared=False)` 는 지연 매핑(4억 바이트 열을 만든 뒤에도 익명 메모리 변화 없음 ㉠).
- **호환**: 판 2 경로 골든(`c1_legacy_golden.json`)·C1 판 3 경로 골든(`c2_v3path_golden.json` — 구간 있는 학습 자료가 이제 스트리밍 조립·mmap 을 지나는데도 가중치·trace 바이트 같음) 통과. `train` 의 역할·학습 경로 그대로, 새 파라미터 기본값이면 params 해시 그대로(`resume_every_tokens` 를 cache_ignore 에 더해 resolved_config 의 `params_hash_excludes` 한 줄은 달라짐 — content_id 는 [compat] 가 덮음). `pmodel status --json` 전후(기준 b938c49 대 이 회차 tools/cpt, 같은 출력 루트의 읽기 전용 그림자): 117 단계 상태·사유 모두 같음(다른 단계 0, 낡음 35 전후 같음 ㉠).
- **데이터 검증**(data-engineer, 독립 구현 81항목 — 제품 코드 import 없이 `.idx` 에서 계약 문장대로 다시 셈 ㉡ 그 보고): 일정·걸음(A 50·T 61·lr 바이트 같음)·평가 지점 목록(「배수」 해석은 §15.8a 의 0.5B·1.0B 와만 맞음 — 다른 해석이면 산출과 갈림)·병합 지점 [53, 57, 61]·병합 텐서 13개 바이트 같음(음성 대조 넷 모두 잡음)·이어 학습/재개 동일성(세 경로 바이트 같음)·state.json 아홉 칸·끝 토큰 36 파일·장부 닫힘·manifest 대 디스크 1,068 파일 수지 통과. 실패 1종 = 죽인 run 의 `_tmp-` 찌꺼기(학습 열 파일 포함) → 위 ⑪ 로 고치고 재개 시험에 「`_tmp-` 없음」 단정을 더함. 지적(계약·ux 로 올림): 이은 pretrain 의 measures 에 누적(tokens_seen·장부·throughput)과 이번 실행 몫(steps·loss_first·wall)이 섞임 — 뜻 글을 밝혔으나(tool.toml measures 주석) 통일할지는 계약 결정 · stable 의 `beyond_budget` 에 아직 안 돈 감쇠 구간이 듦(이름이 오해를 부름) · `logs/resume.json` 의 `resume_from`(이은 상태)과 `resumed_from_step`(중간 재시작) 이름이 비슷 · 지점마다 생긴 까닭 칸 없음 · 시험 빈틈(평가 지점 위치가 모두 걸음 토큰의 정수배라 올림 경로 미시험, 이은 학습 2 순위 미시험, 끝 토큰 목록이 하나뿐인 init).
- **GPU 시험 대기**: ① 한 장 경로·분할 경로의 재개 동일성을 GPU(bf16·cuda 난수)에서 — CPU 로는 같은 코드가 바이트 같음 ② 8B 재개 상태 저장·불러오기 시간·크기 실측(디스크 어림 16 바이트/매개변수의 근거 — 점검 ⑥) ③ 8장 FSDP 의 DCP 저장(CPU 는 2 순위까지) ④ 평가 지점 내보내기 시간(8B bf16 16GB × 지점 수 — 걸음 시간 밖, 처리량 측정에서 빠지는지).
- **v1 에서 가져온 것/버린 것**(읽은 v1: `dsm/tools/train/run.py` — `CheckpointKeeper`(본 토큰 수로 저장·마일스톤은 개수 제한 밖)·HF Trainer `save_steps`·`save_total_limit`, `trainer.train()` 을 재개 인자 없이 부름): 가져옴 — 저장 시점을 걸음이 아니라 **본 토큰 수**로 정함(평가 지점·재개 간격 모두 토큰 단위 파라미터), 마일스톤(평가 지점)은 개수 제한 밖에 두고 재개 상태만 최근 둘. 버림 — 재개 인자 없는 학습 호출(중간 저장은 있었으나 끊기면 처음부터 — v1 16.6 GPU-h 손실의 구조) → 같은 명령을 다시 돌리면 부분 산출 상태에서 이어 가고 그 동일성을 일부러 죽였다 잇는 시험으로 강제, 출력 폴더 안 manifest 없는 체크포인트 디렉터리 → 부분 산출(정체 밖)과 commit 한 산출(points·state)을 가름, 토크나이저를 체크포인트에 다시 저장하던 것(끝 토큰 덮어씀 경고의 자리) → init 토크나이저 파일을 바이트 그대로 복사 + `cpt.eos_preserved`.

### 15.22 계약 정리(2026-11-21 — contract-designer · C1~C3 보고의 처분, 이 절이 §15.7·§15.13·§15.14 와 겹치면 이김)

**① 타입 넷 확정**(types.toml — 정본은 그쪽, 여기는 §15.14 제안과 달라진 점만)

| 타입 | 확정 꼴 | §15.14 제안과 다른 점 · 까닭 |
|---|---|---|
| `checkpoint_series` | `series.json{step_tokens, points[{tokens_seen, step, phase, merged_member, why[]}]}` + 지점마다 `points/<tokens_seen>/` · checks `series.listed`·`checkpoint.files_present`·`checkpoint.meta_shape` · requires `checkpoint.tokenizer_line_matches`·`checkpoint.eos_preserved` | `why[]`(지점이 생긴 까닭 — 닫힌 목록 `series_point_why`)를 더함: 데이터 검증 지적 「지점마다 까닭 칸 없음」, eval 이 감쇠 시작 직전·병합 재료를 phase 로 짐작하지 않게. 지점 고르기 규칙(파라미터 함수)은 타입 검사가 아니라 도구 고유 `cpt.points_listed` 에 남김 |
| `cpt_train_state` | `state.json` 아홉 칸(C3 그대로) + `state/progress.json`(완료 표지) · checks `state.shape` | 제안의 `cpt.state_shape` 는 도구 범위 이름이라 타입 검사로 쓰지 않음 — 파일만으로 서는 것(키·닫힌 값·progress 걸음 = state 걸음·장 수·난수 파일)을 `state.shape` 로, 「A − 1 다시 셈」은 `cpt.state_shape` 에 남김 |
| `cpt_preflight` | `report.json{checks{번호: pass\|report}, measures, inputs{train, init}, params_digest, equipment}` + `plan.json` · checks `preflight.shape` | `plan.json` 을 파일 목록에(§15.9 「학습 계획(같은 산출 plan.json)」), checks 값에 fail 없음(실패하면 산출을 내지 않으므로 — §15.9 오류). `layout.files_present` 는 타입 사전에 없는 이름이라 `preflight.shape` 하나로 |
| `forgetting_probe` | `records/` 샤드 줄 `{id, part, bench, subset, item_id, group_id, rotation, prompt_ids, option_ids, gold, ref_logprobs}` + `probe.json{benches[{…, part}], excluded_benches, tokenizer_line, render, init, batch, items}` · requires `probe.tokenizer_line_matches` | `part`(일반 능력 감시 `forgetting_watch` · 개발 묶음 감시 `domain_watch` — §15.8a)·`group_id`(묶음 bootstrap 단위)·`batch`(점검 ⑤b 의 배치 구성)를 더함. 제안의 `tokenizer.line_present` 는 없는 이름이라 새 요구 이름으로. 생산자(eval)의 명령·이름은 eval 계약(E-fp)이 정함 — eval.md 는 이 회차에 쓰지 않음 |

- **끝 토큰 검사 이름 `checkpoint.eos_preserved`**(§15.8b): `checkpoint_series` 의 requires 에 지금 넣고, `checkpoint_native` 의 requires 줄은 **주석으로 확정**(cpt 가 도구 범위 이름 `cpt.eos_preserved` 를 옮기는 커밋에서 그 주석을 함께 풂 — 먼저 풀면 생산자 시험 「requires ⊆ postcheck」가 깨짐). §15.8b 의 「`checkpoint_hf` 쪽」은 따르지 않음: `checkpoint_hf` 의 생산자 ckpt import 는 이어 학습한 앞 체크포인트가 없어 대조 대상이 없고, 봉인 단계 도구라 postcheck 를 고칠 수 없다. 뜻: 산출 `model/generation_config.json` 의 `eos_token_id` 목록 ⊇ 앞 체크포인트(`checkpoint.json init.from_content_id` = 부모 init)의 목록, 앞에 생성 설정이 없으면 통과.
- **구현 회차 C4 가 할 일**(선언 배선 — 계약은 여기서 끝남): tool.toml 주석 블록을 풀고 `[tool].commands` 에 `stable`·`pretrain` · `points` postcheck 에 `series.listed`·`checkpoint.files_present`·`checkpoint.meta_shape`·`checkpoint.tokenizer_line_matches`·`checkpoint.eos_preserved`(지점마다 — `cpt.points_listed` 는 계획 대조로 남김) · `state` postcheck 에 `state.shape` · `final`·`merged` 의 `cpt.eos_preserved` → `checkpoint.eos_preserved` + types.toml `checkpoint_native` 의 주석 줄 풀기(한 커밋) · `series.json` 의 `why` 칸 · `checks.py` 의 「타입이 아직 없음」 주석 정리.

**② 재개 간격 키 자리**(C3 보고 — 설정 덩이 충돌): config `cpt.training.checkpoints.resume_every_tokens` → **`cpt.training.resume_every_tokens`**(덩이 밖, 값 그대로 1억). 도구는 `resume_every_tokens` 를 최상위 파라미터(cache_ignore — spine 은 최상위 이름만 정체에서 뺌)로, `checkpoints` 를 두 칸 객체로 받으므로 배선은 `checkpoints: cpt.training.checkpoints`(덩이째) + `resume_every_tokens: cpt.training.resume_every_tokens`. 지금 이 키를 읽는 run 이 없어 실행 열쇠·단계 상태 불변(㉠ `pmodel status --json` 전후), 설정 나누기 시험은 `cpt.training` 한 키로 접혀 선언 집합 변경 없음. 옛 값은 `work/backup/2026-11-21_contract/cpt.yaml.bak`. tool.toml `[parameters]`·`params.py` 의 doc 글(옛 키 경로)은 C4 가 고침.

**③ 이은 `pretrain`(`resume_from`)의 measures 뜻**(C3 보고 — 데이터 검증 추천 그대로): **장부와 학습 위치는 같은 학습의 누적(1…T), 나머지는 이번 실행**. 「이번 실행」 = 이 run 이 맡은 걸음 범위(이은 `pretrain` 은 A…T) — 같은 run 이 끊겼다 같은 명령으로 이어 간 것은 한 실행(산출 정체가 끊지 않은 run 과 같아야 하므로).

| 묶음 | measures | 이은 `pretrain` 에서 |
|---|---|---|
| 누적(1…T) | `cpt.tokens_seen` · `cpt.ledger` · `cpt.doc_mask`(뺀 경계 표지가 장부의 한 칸이라 장부와 같은 범위) · trace 파일·`data_order.json` | 끊지 않은 `pretrain` 과 같은 값 |
| 계획 값(실행과 무관) | `cpt.phases` · `cpt.tail_tokens_dropped` · `cpt.data_exhausted` · `cpt.schedule`(`lr_end` = 마지막 걸음) | 같은 값 |
| 이번 실행 | `cpt.steps`(T − A + 1) · `cpt.loss_first`(걸음 A) · `cpt.loss_final` · **`cpt.throughput`(이번 실행이 잰 걸음 시간만 — 이어 받은 앞 run 의 걸음 시간은 다른 실행에서 잰 값이라 섞지 않음)** · `cpt.wall_seconds` · `cpt.peak_rss_mb` · `cpt.peak_gpu_mb` · `cpt.memory_estimate_gb` · `cpt.determinism` · `cpt.sample` · `cpt.extrapolated_full` · `cpt.points`·`cpt.merge`(이 run 범위의 지점) · `cpt.disk` · `cpt.test_knobs` · `cpt.forgetting_watch`·`cpt.domain_watch`(§15.8 — 기준점은 init 으로 다시 잼) | 이번 실행 몫 |

- C3 와 다른 곳 하나: `cpt.throughput` — 지금 코드는 상태에서 이어 받은 앞 run 의 걸음 시간까지 넣어 중앙값을 셈 → C4 가 이번 실행 걸음만으로(`logs/step_seconds.json` 은 trace 와 줄을 맞춘 1…T 그대로 두어도 됨). 나머지는 C3 가 이미 위 뜻(tool.toml measures 주석).
- **`stable` 의 장부**: 지금 `beyond_budget` 에 이 명령이 맡지 않는 감쇠 구간 토큰이 듦(데이터 검증 지적 — 이름이 「예산 밖」을 뜻해 오해). 닫힌 사유에 **`deferred_anneal`**(전체 `stable` run 에서 감쇠 구간 토큰 — 이은 `pretrain` 의 장부가 셈)을 더하고 `beyond_budget` 은 예산·`limit` 밖만(C4 — `cpt.ledger_closure` 의 닫힌 목록과 tool.toml 주석).
- `logs/resume.json` 이름(정체 밖 — 판 영향 없음): `resume_from`(이은 상태 산출) → `resumed_from_state`, `resumed_from_step`(끊긴 같은 run 재시작) → `restarted_at_step` 으로(C4 — 두 이름이 비슷해 읽는 사람이 헷갈림).

**④ 설계 범위 안의 결정**(장부 기록 요청): (가) 끝 토큰 검사를 `checkpoint_hf` 가 아니라 `checkpoint_native`·`checkpoint_series` 의 요구로 (나) 타입 검사 이름은 타입 범위(`series.*`·`state.*`·`preflight.*`·`probe.*`), 파라미터를 다시 세는 검사는 도구 범위(`cpt.*`)로 가름 (다) 지점 까닭 칸 `why[]` (라) `resume_every_tokens` 설정 자리 이동 (마) 이은 학습 measures 의 세 묶음 (바) `stable` 장부 사유 `deferred_anneal` · `logs/resume.json` 이름.

### 15.23 구현 기록 C4(2026-11-21 — tool-builder · 계약 본문은 바꾸지 않음)

- **구현한 것**(`tools/cpt` — 새 모듈 `preflight.py`): 명령 `preflight`(산출 `report` — cpt_preflight: `report.json` + `plan.json`) · 점검 ①~④·⑤a·⑥~⑧ 과 학습 계획(예상 장비 시간 · blend 점검표 요약 — 값 그대로) · 판정은 `preflight.judge` 한 곳(실행과 사후 검사 `cpt.preflight_recompute` 가 같은 함수로 measure 에서 다시 냄) · 실패한 점검이 있으면 산출 없이 `preflight_check_failed`(점검마다 한 줄) · 파라미터 `preflight_check{share, lr_peak, mfu_report_below, doc_mask_max_throughput_loss}`·`early_window_tolerance`·`gpu_peak_tflops`(cache_ignore — D2-0580 후보 A100 312 · H200 989 를 config `compute.gpu_peak_bf16_tflops` 에서 받음)·`mfu_min_required` · precheck `edges.preflight_same`(점검 report.json 의 inputs{train, init}·장비 쪽 칸 아홉 대조 — 일정 칸은 대조하지 않음)·`edges.preflight_mfu`(`mfu_below_required`) · `train` 의 선택 입력 `preflight`(C3 의 「C4 전 거부」를 풂) · 오류 `preflight_mismatch`·`preflight_check_failed`·`mfu_below_required` · measures `cpt.preflight`·`cpt.plan`(학습 명령은 null). 엔진: 첫 걸음 전 모델 자신의 손실(`lossfn.ref_loss_sums` — 한 장·분할 두 경로, 분할은 감싼 모듈의 `ref` 갈래로 FSDP 뿌리 훅을 지남) · 결정 조건 끄기(`hf.determinism_off` — 한 장 경로의 ⑥ 비용 측정만) · 저장·내보내기 벽시계 초(`Checkpointer.save_seconds`·`export_seconds`) · ⑧ 접두 손실 탐침(`hf.prefix_probe`).
- **계약 정리 후속(§15.22)**: tool.toml 의 `stable`·`pretrain` 선언 주석을 풀고 `commands` 넷 · `points` postcheck 에 `series.listed`·`checkpoint.files_present`·`checkpoint.meta_shape`·`checkpoint.tokenizer_line_matches`·`checkpoint.eos_preserved` · 상태 postcheck 에 `state.shape` · `report` postcheck `preflight.shape`·`cpt.preflight_recompute` · `final`·`merged` 의 `cpt.eos_preserved` → `checkpoint.eos_preserved` 와 types.toml `checkpoint_native` requires 주석 줄 풀기(한 커밋) · `series.json` 의 `why[]`(`series.point_whys` — 닫힌 목록 순서, `merged_member` ⇔ `merge`) · 이은 `pretrain` 의 `cpt.throughput` 은 이번 실행 걸음(A…T)만 · `stable` 장부 사유 `deferred_anneal`(beyond_budget 은 예산·limit·점검 몫 밖만) · `logs/resume.json` 의 `resume_from` → `resumed_from_state`, `resumed_from_step` → `restarted_at_step` · params·tool.toml 의 옛 키 경로를 `cpt.training.resume_every_tokens` 로.
- **계약 질문(보고 — 그동안의 구현 이름)**: ① §15.12 의 점검 설정 파라미터 이름 `preflight` 는 train·stable·pretrain 의 제어 입력 역할 `preflight`(spine 이 역할 이름으로 파라미터를 넣음 — recipe.py `params[role]`)과 같은 파라미터 꼴에서 겹쳐 둘 수 없음 → `preflight_check` 로 받음(config 자리 `cpt.training.preflight` 는 그대로 — 배선이 `preflight_check: cpt.training.preflight`) ② §15.2·§15.15 의 상태 산출 역할 이름 `state` 는 spine status.json 예약 키(`state`)와 겹쳐 `load_tool` 이 레시피 전체를 거부함 → `train_state`(같은 겹침 때문에 C3 의 stable `status.json` 은 `state: completed` 가 산출 경로로 덮였음 — 이 이름 바꿈으로 함께 고쳐짐) ③ types.toml `cpt_train_state` 의 「params_digest 16진 64자」에 맞춰 C3 의 `sha256:` 머리를 뺌(이어 학습 대조는 같은 함수라 결과 불변) ④ `gpu_peak_tflops` 는 preflight 만 받고 다른 명령은 `param_invalid`(문안은 「MFU 계산에만」 — 다른 명령의 처리 미기재) ⑤ preflight 의 `probe` 입력(⑤b)은 C5 전까지 `param_value_not_implemented` — 없으면 ⑤b = 「보고 — 학습 run 첫 걸음 전에 함」.
- **설계 범위 안의 결정**: (가) 점검 걸음 n = ceil(share × T) — 2 걸음 이상(실제 최소 3: ④ 저장 → 재개와 처리량 중앙값) · A − 1 이하(감쇠 바닥을 받지 않음), 아니면 `param_invalid` (나) 엔진 네 번 — 1 회 1…n(① 기준 손실 · 걸음 k = n − min(3, n − 1) 재개 상태 · 걸음 n 내보냄), 2 회 상태 k 에서 k+1…n(④ — 한 장 바이트 같음, 여러 장 §13.5 허용), 3 회 같은 걸음 결정 조건 끔(⑥ 비용 — 보고), 4 회 같은 걸음 마스킹 끔(⑦ — `doc_mask` 켬일 때만) — ⑥·⑦ 의 걸음 시간은 재개 첫 걸음(적재 몫이 섞임)을 뺀 k+2…n 의 중앙값(데이터 검증 지적 — 처음 구현은 비교 2 걸음이라 재개 직후 흔들림이 섞였음) (다) ① 의 기준 = 학습 전 모델 자신의 손실(transformers 순전파 + labels — 머리 처리·소프트캡 그대로, 융합 손실을 거치지 않음, 학습과 같은 표지·위치 번호) (라) ⑥ 메모리는 GPU 장치에서만 판정(CPU 시험 구동기는 「실측 없음 — 보고」), 디스크는 본 학습 어림과 여유를 보고만 (마) ③ 앞 창 = ceil(0.01 × T) 걸음(main 안), 대조 칸 = `mix.adequacy.required_tokens` 다섯 · `mix.shares.replay`·`anneal_tokens` 의 realized · `repeats.groups[*].occurrences_max` (바) ⑧ 표본 = 학습 열 앞 n 걸음의 문서 중간 시작 시퀀스 최대 64 · 앞 32 토큰 · 시퀀스 단위 bootstrap 1000 회(씨앗 = 데이터 순서 씨앗) (사) 예상 장비 시간의 평가·저장 몫 = (재개 저장 수 × 실측 저장 초 + 내보내기 수 × 실측 내보내기 초) ÷ (T × 걸음 시간 중앙값) — 망각 경보 채점 시간은 C5 뒤 더함 (아) preflight 는 `decay = wsd` 만, `checkpoints`·`merge`·`resume_every_tokens` 는 학습 계획의 재료로 선택 (자) 시험 손잡이 `skip_optim_resume`(재개에서 옵티마이저 상태를 불러오지 않음 — ④·재개 시험 음성 대조).
- **시험**(㉠ 2026-11-21, CPU·작은 가짜 모델, `tests/test_cpt_c4.py` — GPU 0 MiB): 빠른 묶음 22(판정 점검별 실패·보고 13 · 지점 까닭·types.toml 닫힌 목록 대조 · series.listed 음성 5 · state.shape 음성 5 · preflight 파라미터 음성 8 + 점검 설정을 다른 명령이 받으면 거부 · 점검 대조 — 다른 자료·장비 칸 다섯·MFU 하한·일정 칸은 대조 안 함 · ③ 다시 셈·앞 창, 되새김 몫을 틀리게 적은 blend 를 잡음) · CPU 묶음 3: **preflight 전 경로**(분할·한 장 — report 산출·단독 재검사 통과, ①~④·⑤a·⑦·⑧ pass, ⑤b·⑥ report, 그 점검으로 같은 자료의 train 시작 전 검사 통과 · 다른 자료면 `preflight_mismatch`) · **음성 대조**(옵티마이저 상태를 안 불러오는 재개 → ④ 가 잡아 `preflight_check_failed`, 산출 없음 — 그 뒤 손잡이 없이 같은 명령을 다시 돌리면 남은 부분 산출 자리에서 산출을 냄) · **일부러 죽였다가 재개**(1 회의 재개 상태를 쓴 직후 SIGKILL → 같은 명령 → 이어 가서 ①·④ pass). 수동 음성 대조(소스 사본): 융합 손실 합을 1% 키운 사본 → ① 상대 0.0100 > 0.002 로 실패·산출 없음(로짓을 5% 키운 사본은 무작위 작은 모델에서 손실 변화가 상대 2e-4 라 못 잡음 — 시험 모델의 한계, 학습된 모델에서는 큼). ③ 은 **진짜 mix blend 산출**(mix 시험 재료 World + run_blend)로도 대조 — 다시 센 열 칸 모두 일치. C3 시험 고침: 점검 대역(`_ctrl`)이 report.json 에 inputs·equipment 를 적음(edges.preflight_same 이 읽음 — 분할 순위 둘 재개 시험은 장 수 2 대역), 산출물 이름의 밑줄(역할 train_state) 바꿈, 바뀐 이름(restarted_at_step·checkpoint.eos_preserved·16진 대조 열쇠).
- **데이터 검증**(data-engineer, 독립 구현 120항목 — 제품 코드 import 없이 ㉡ 그 보고): 119 통과 · 실패 1(④ 비교 걸음 수가 기록 문안 3 대 코드 2 — 위 (나) 로 고침). 지적(계약·ux 로 올림): 장부 `beyond_budget` 에 예산·limit 이 없어도 한 걸음을 못 채운 구간 끝 시퀀스가 듦(C1 결정 — 「예산·limit 밖」 뜻과 어긋남) · 시험 크기에서는 ③ 창이 32 토큰이라 허용이 커 순서 결함 판정력이 없음(본 크기 판정력은 GPU 시험 대기) · stable 의 마지막 지점(A − 1)에 why last 를 붙일지 미정 · 점검 까닭 문구에 회차·시험 용어(「회차 C5」「GPU 시험 대기」)가 섞여 승인 화면 문구로 부적절 · `cpt.phases.tail_dropped` 와 `cpt.tail_tokens_dropped` 의 뜻 차이.
- **호환**: 판 2 경로 골든(`c1_legacy_golden.json`)·C1 판 3 경로 골든(`c2_v3path_golden.json`) 통과. `train` 의 학습 경로·산출 바이트 그대로(새 파라미터 기본값이면 params 해시 그대로, `gpu_peak_tflops` 를 cache_ignore 에 더해 resolved_config 의 `params_hash_excludes` 한 줄과 measures.json 의 null 두 칸이 달라짐 — content_id 는 판·호환 선언이 덮음).
- **GPU 시험 대기**: ① 대상 모델·장비 bf16 의 첫 걸음 손실(융합/일반 상대 2e-3 — CPU 는 0) ② ⑥ 장당 최대 메모리 실측 대 사전 검사 식 ±30%·MFU(A100 ×8 · H200 ×2 확정 장비에서) ③ ⑥ 결정 조건 속도 비용(cuBLAS 작업 공간은 프로세스 시작 때 정해져 끔 쪽에서도 켜짐 — 한계) ④ ⑦ 마스킹 처리량 손실(sdpa 마스크 경로 비용 — CPU 에서는 음수도 나옴) ⑤ ⑧ Gemma(접두 있는 모델) 추천 ⑥ 8장 FSDP 의 ④ 허용오차 대조(CPU 는 2 순위까지).
- **v1 에서 가져온 것/버린 것**(읽은 v1: `dsm/tools/train/run.py` — `tokens_per_s = 걸음 × 걸음 토큰 ÷ 벽시계`, `dsm/pipeline/stages/s08_select/cpt_pilot.py`·`run.py` — 「tokens/s·MFU(진단)」 칸, 출발 전 점검 없음): 가져옴 — 처리량·MFU 를 사람이 보는 진단 칸으로 두는 것(→ ⑥ 보고). 버림 — 평가·저장 시간이 섞인 누적 토큰 ÷ 벽시계(1.42배 과대 — 분석 §5.4) → 학습 경로 걸음 시간 중앙값, 투입본 실측 없이 출발 → 같은 설정의 앞 몫을 실제로 학습한 점검 + 사람 승인 전 시작 안 함(`edges.preflight_same`).

### 15.24 LoRA 학습 경로 — 시범 학습 방식 비교 2×2 의 LoRA 사전학습(사람 결정 D2-0587 ③·D2-0590, 계약 문안 2026-11-21 — 구현 회차 C-lora 대기)

> **근거**: 장부 D2-0587 ③(사람 사전 파일럿이 LoRA 였으므로 대리·파일럿 비교에 LoRA 갈래를 더함 — 사전 파일럿 최고 설정 출발, 시드 둘 이상) · D2-0590(「좋아. 4가지로 하자」 — 두 갈래로 줄인 D2-0591 을 철회한 D2-0592 로 다시 확정 — D2-0588 의 비교 셋을 대체: **2×2 네 갈래** (1) 전체 CPT + 전체 SFT (2) LoRA CPT + LoRA SFT(사람 파일럿 재현) (3) LoRA CPT + 전체 SFT (4) 전체 CPT + LoRA SFT, 되새김 모두 0, 시드 둘 이상, 비교 행 B0·A0, C 갈래 지시학습은 LoRA 고정) · 사전 파일럿 표 `docs/research/2026-11-21_user-pilot-qwen3-4b-lora.md`(실제 실행 최고 R16-4 — LoRA alpha 512 · r 256 · CPT 배치 16 · 1바퀴 · 학습률 1e-4). 값 = config `cpt.lora_arm`(config/cpt.yaml — 갈래 (2)(3) 이 같은 LoRA CPT 산출을 씀) · 갈래 = `experiments.arms.lora_cpt_lora_sft_replay0`·`lora_cpt_full_sft_replay0` · 갈래 설계 `docs/design/two-lines-post-training.md` §7.1a · **지시학습 쪽 LoRA 경로는 같은 문서 §7.1b**(sft 도구 계약 S0 가 옮김 — 이 절과 같은 꼴).
> **범위**: 계약 문안만. 코드·tool.toml·types.toml·레시피는 구현 회차 C-lora 와 파일럿·대리 배선 회차. 이 절은 판 3 안의 더하기다(새 파라미터 기본값이면 기존 산출 정체 불변 — ⑩).

**① 결정과 원칙의 관계**

| 원칙 | 이 갈래에서 | 까닭 |
|---|---|---|
| 전체 매개변수만 — LoRA 쓰지 않음(D2-0127 ②, config `base_model.training_method: full`) | **LoRA 를 쓰는 학습만 예외** — 사전학습은 2×2 의 (2)(3) 이 함께 쓰는 LoRA CPT(이 절), 지시학습은 (2)(4) 와 C 갈래(설계 §7.1b). config 값 `full` 은 그대로이고, 그 run 만 `cpt.lora_arm.training_method` 를 받는다. 본 CPT·연구 갈래 B0·B1 은 전체 매개변수 | 사람 결정 D2-0587 ③ — 사람의 사전 성공 사례가 LoRA 라 「우리 설정에서 전체 학습이 LoRA 보다 나은가」를 같은 모델 안에서 재야 함. D2-0127 의 까닭(학습 방식이 섞이면 **모델 사이** 비교가 깨짐)은 같은 모델 안 방법 비교에는 해당하지 않음. 결과로 본 학습 방식을 바꿀지는 새 사람 결정(열린 결정 Q2-219) |
| 옵티마이저 메모리 절감 금지(D2-0167 ② — 8비트·CPU 내리기) | **그대로 지킴** — 어댑터의 주 가중치·기울기·Adam 상태 fp32, 8비트·내리기 없음 | LoRA 는 학습할 매개변수를 고르는 방식이지 옵티마이저 상태를 근사·내리는 방식이 아님. 동결 기반 가중치는 bf16(반입 체크포인트 그대로 — 학습하지 않으므로 손실 없음) |
| 정확 계산 절감(D2-0563 ⑥ — 융합 손실·활성값 재계산) | 함께 쓸 수 있음(동일성 조건 §15.6 그대로) | 계산 순서만 바꿈 |
| 30B 급 | **열지 않음** — LoRA 로는 메모리 식에 들어가지만(⑧ 식으로 31B 동결 bf16 은 A100 ×8 장당 약 7.8GB) 이 결정은 같은 모델 안 방법 비교뿐 | 30B 급 LoRA 학습 갈래는 새 사람 결정(D2-0584 ⑧ 의 「참고 상한 행 — 학습 안 함」 그대로) |

**② 파라미터(판 3 안 더하기)**

| 이름 | 꼴 | 기본 | 출처(config) | 정체 |
|---|---|---|---|---|
| `training_method` | enum `full`·`lora`(이미 있음 — 판 3 은 `full` 만 구현, C-lora 가 `lora` 구현) | — | 전체 학습 run 은 `base_model.training_method`, LoRA 갈래 run 은 `cpt.lora_arm.training_method` | 안 |
| `lora` | `{r: int ≥ 1, alpha: float > 0, targets: enum all_linear·attention·qv, dropout: float [0, 1)}` \| null | null(= 칸 없음 — `ADDED_PARAMS_OMIT_IF_DEFAULT` 에 더해 옛 run 정체 보존) | `cpt.lora_arm.adapter` | 안 |

- `training_method = lora` ⇔ `lora` 가 있음 — 어긋나면 `param_invalid`. `targets`: `all_linear` = 각 층의 주의 q·k·v·o + MLP gate·up·down(임베딩·출력 머리·정규화 제외) · `attention` = q·k·v·o · `qv` = q·v. C-lora 는 열린 결정 Q2-218 ② 의 답 값을 먼저 구현하고 나머지는 `param_value_not_implemented` 로 둬도 된다.
- 정점 학습률은 기존 독립 파라미터 `lr_peak`(§15.12) ← `cpt.lora_arm.lr_peak`(1e-4). 일정 덩이는 `cpt.training.schedule` 과 같고 `grad_accum` 만 `cpt.lora_arm.grad_accum` — 레시피는 덩이에 잎을 끼우지 못하므로(spine `cfg_get`) 배선 회차가 학습률 탐침 일정 덩이(§15.10)와 같은 방식으로 LoRA 갈래 일정 덩이 자리를 정하고〔배선 CP-w — `cpt.training.arms.lora_seed_<k>_schedule`, §15.31〕, 「`grad_accum` 밖 칸이 `cpt.training.schedule` 과 같다」를 배선 시험으로 묶는다(값이 두 곳에서 갈라지지 않게).
- 네 명령(`train`·`stable`·`pretrain`·`preflight`) 모두 받는다.

**③ 걸음 크기 — 사전 파일럿 「배치 16」을 우리 토큰 걸음으로 환산**

- 식: 걸음 토큰 목표 B* = 16 × L_p(L_p = 사전 파일럿의 시퀀스 길이 — 사람만 앎, 열린 결정 Q2-218 ①). 우리 시퀀스 길이 S = `cpt.training.schedule.seq_len`(8,192 — 갈래 사이 고정 항목 `max_input_tokens`)는 바꾸지 않고, `micro_batch` 1 에서 `grad_accum` = ⌈B* ÷ S ÷ G⌉ × G(G = `compute.gpus` — §13.2 의 「장 수가 걸음 시퀀스 수를 나눔」 조건). 실제 걸음 토큰이 B* 와 다르면 학습 계획(`plan.json`)에 「환산 비 = 실제 ÷ B*」를 적는다. **학습률은 1e-4 그대로**(걸음 크기에 맞춰 학습률을 늘리거나 줄이는 규칙을 쓰지 않음 — 「출발 설정 그대로」가 결정).
- 예(㉠ 계산): L_p = 2,048 → B* 32,768 토큰 = 4 시퀀스 → H200 ×2 는 4(같음), A100 ×8 은 8 로 올림(65,536 — 환산 비 2) · L_p = 4,096 → 65,536 = 8 시퀀스(두 장비 같음) · L_p 를 모르면 64(전체 학습 갈래와 같은 걸음 524,288 토큰 — Q2-218 ① 의 (나)).
- 걸음 토큰을 맞추는 까닭: 학습률은 그 걸음 크기와 함께 고른 값이라 걸음 토큰이 같아야 「출발 설정 그대로」에 가장 가깝다. 시퀀스 길이가 사전 파일럿보다 길어도 문서 경계 마스킹(§15.5)이 켜져 있어 한 시퀀스 안 다른 문서끼리는 주의가 없다.
- 걸음 수가 전체 학습 갈래와 달라도 예열(전체 걸음의 1% · 최소 20)·감쇠 시작·평가 지점(토큰 위치)·병합 지점은 **이 run 의 T** 로 같은 식(§15.4·§15.7)을 쓴다. 1바퀴 = 승인된 학습 자료 한 바퀴(`budget_tokens: null`) — 전체 학습 갈래와 같다.
- 데이터 순서: 학습 자료 = 네 갈래 공통의 「되새김 0」 blend 산출이고 같은 `seed` 면 전체 CPT((1)(4))와 **시퀀스 순서가 같다**(걸음으로 묶는 크기만 다름) — 사전학습 방식 비교가 짝 설계가 된다(`experiments.arm_changes` — (3) 대 (1) 의 바꾸는 요인 `cpt_method` 하나).

**④ 학습 경로 — 어댑터만 학습**

- 대상 층의 동결 선형 W 마다 ΔW = (alpha ÷ r) · B · A(A: r × d_in, B: d_out × r). 초기값: A = 시드로 정한 kaiming 균등(PEFT 기본과 같은 분포 — 시드는 `schedule.seed` 에서 데이터 순서와 다른 흐름으로 파생), **B = 0** → 첫 걸음 전 모델은 기반 모델 그대로(점검 ① 이 같은 값을 봄). dropout p 는 A 앞 입력에(0 이면 없음 — 결정적).
- 학습 대상 = A·B 뿐. 임베딩·출력 머리·정규화·편향은 동결. 계산 bf16, 어댑터 주 가중치·기울기·Adam 상태 fp32(§13.3 꼴), 기울기 자르기 노름은 어댑터 기울기로.
- 〔2026-11-22 §15.30 ① — D2-0611 · 감사 TT1〕 옵티마이저 = AdamW(β·ε·자르기는 `OPT_V1` 그대로) · **어댑터 가중치 감쇠(weight_decay) 0** — 사람 사전 파일럿이 쓴 HF 기본값과 맞춰 2×2 의 LoRA 갈래를 파일럿과 견줄 수 있게. 전체 학습 경로는 `OPT_V1` 의 0.1 그대로(sft LoRA 도 0 — `SFT_OPT_V1`).
- 구현 꼴: ~~이 도구 안의 감싼 선형(추천 — FSDP2 분할·결정성을 이 도구가 쥠) 또는 판 고정 PEFT~~ → 〔2026-11-21 사람 결정 D2-0597 의 조율자 선택(감사 TC5)〕 **공용 학습 엔진 `packages/pmodel-train` 의 LoRA 모듈 한 벌**(감싼 선형 · 병합 · 어댑터 저장 — cpt·sft 가 함께 씀, 도구는 `_vendor/` 기계 사본으로 실음 — sft.md §17). C-lora 와 sft S-lora(S3) 가운데 먼저 오는 회차가 그 패키지에 짓고 다른 쪽은 사본(같은 코드 두 벌 금지 — 병합 배율·결정성 규칙이 갈라지지 않게). FSDP2 분할·결정성 규칙은 모듈이 쥐고 이 도구는 부름. cpt 가 사본을 실으면 소스 sha 가 바뀌므로 끝난 cpt run 이 있으면 `[compat]` 선언(C-lora 몫). 어댑터 저장 꼴은 PEFT 와 같은 `adapter_config.json`·`adapter_model.safetensors`(외부 도구로도 읽히게).
- 분할 학습(§13): 층 단위 FSDP2 그대로 — 한 묶음 안에 동결·학습 매개변수가 섞임(FSDP2 는 매개변수마다 분할이라 허용, 동결 가중치는 기울기·옵티마이저 상태 없음). 같은 `num_gpus` 로만 이어 감(§15.14 그대로).
- 지시학습 쪽(D2-0590 — 사람 파일럿은 지시학습도 LoRA, 확인됨): LoRA 지시학습 경로의 정본은 설계 §7.1b — 어댑터 초기값·학습 대상·병합 내보내기·병합 동일성 점검이 이 절 ④⑤⑦ 과 같은 규칙이고, 차이는 입력(지시학습 기록)·손실(응답 토큰만)·걸음 단위(기록 수)뿐. sft 도구 계약 S0 가 그대로 옮긴다.

**⑤ 저장 · 재개 · 내보내기 · 병합**

- **재개 상태**(`_partial/<열쇠>/state/`): 어댑터 A·B(fp32)·어댑터 옵티마이저 상태·난수·데이터 위치. 기반 가중치는 저장하지 않는다(입력 `init` 의 content_id 로 대조 — `state.json.init`). 어림 ㉠ Qwen3-8B·r 256·all_linear: 어댑터 약 0.70B × 16 바이트 ≈ 11GB(전체 학습 상태 약 131GB 대비).
- **`train_state`**(cpt_train_state — `stable`): 같은 내용 + `state.json.training_method`·`lora`. 둘 다 이미 `params_digest` 에 들므로 `edges.resume_same` 이 다른 방식·다른 어댑터 모양의 상태를 그대로 거부한다(새 검사 없음).
- **`final`·`points`·`merged` = 병합한 전체 가중치**: W + (alpha ÷ r) · B · A 를 fp32 로 계산해 bf16 으로 저장 — 하류(eval·sft·`chatvec`)가 읽는 타입·꼴 그대로(`checkpoint_native`·`checkpoint_series`). 같은 폴더에 `adapter/`(어댑터 파일 — 출처·다시 병합용)와 `checkpoint.json.training = {method: "lora", lora{r, alpha, targets, dropout, scale}, adapter_sha256}`. 전체 학습 산출에는 이 칸이 없다(판 2·3 산출 바이트 불변).
- **병합(`merged` — `last_k_average`)**: 지점마다 **병합된 전체 가중치**를 fp32 로 평균한다. 어댑터 A·B 를 따로 평균하지 않는다(B·A 의 평균 ≠ 평균 B × 평균 A). 결과는 전체 가중치만(`training.adapter_sha256 = null` · `merged_from_adapters: true`).
- 디스크(`env.disk_free` 어림을 방식별로): 지점마다 전체 가중치 약 16GB + 어댑터 약 1.4GB(bf16) · 재개 상태 둘 + `train_state` 하나 × 약 11GB.

**⑥ 평가 지점 · 경보**

- 평가 지점 내보내기(§15.7)·망각 경보(§15.8)·개발 기출 경보(§15.8a)·끝 토큰 검사(§15.8b)는 규칙 그대로. 지점 = 병합 가중치, 학습 중 경보 채점은 어댑터를 단 현재 모델(같은 채점 함수 — 병합 가중치와의 수치 차는 bf16 반올림 안이고 점검 ⑨ 가 그 차를 잼).
- 점검 ⑤b(init 으로 망각 채점 대조)는 B = 0 이라 전체 학습과 같은 값. 〔2026-11-22 §15.27 ④〕 계산 자료형 fp32 에서만 같은 값 — bf16 이면 동결 기반을 bf16 으로 저장한 반올림만큼 근사(같은 run 의 init 채점과는 같은 경로).

**⑦ 출발 전 점검(`preflight`)과의 관계**

- LoRA 갈래는 **자기 점검 하나**가 필요하다: `edges.preflight_same` 의 대조 칸(지금 장비 쪽 아홉)에 `training_method`·`lora` 둘을 더함(메모리·처리량이 방식에 달림). 전체 학습 갈래의 승인 점검으로 LoRA run 을 출발시키면 `preflight_mismatch`. 같은 파일럿 자료의 1/50 이라 짧다(⑧ 처리량 기준 A100 ×8 약 15분 어림).
- 점검 ①: B = 0 이라 첫 걸음 손실 = 기반 손실(허용 같음 — 실제 차 0 기대) · ② 이 run 의 T 로 일정 · ③ 같음 · ④ 어댑터 상태로 저장 → 재개 → 같은 손실(한 장 바이트 같음) · ⑤a 내보낸 지점이 병합 가중치 꼴로 checks 통과 · ⑥ 메모리 = 아래 LoRA 식과 ±30%, MFU = 아래 LoRA 근사식(보고에 「LoRA 근사」 표시) · ⑦·⑧ 같음.
- **새 점검 ⑨(LoRA 만) — 병합 동일성**: 점검 마지막 걸음에서 (가) 어댑터를 단 모델의 한 묶음 손실과 (나) 내보낸 병합 가중치를 새로 올린 모델의 같은 묶음 손실이 상대 2e-3(bf16) 안. 실패 = `preflight_check_failed`(⑨ — 회복: 병합 배율 alpha ÷ r 와 대상 층 목록 확인). 음성 대조: 배율을 빼먹은 병합 사본 → 잡힘.

**⑧ 메모리 식 · 처리량**

- 장당(§13.4 꼴 — 체크포인팅 켬, S = 8,192, 장당 시퀀스 1): ①′ `(P × 2 + P_a × 16) ÷ N`(동결 bf16 + 어댑터 fp32 주 가중치·기울기·Adam 둘) + ②′ `(뿌리 + 층 2개) × 2`(모은 동결 몫 — 기울기 없음; 어댑터 모은 몫은 무시할 만큼 작음) + ③ 로짓(같음 — 융합 손실 켬이면 조각) + ④ 활성값(같음) + ⑤ 어댑터 활성값 `S × r × 대상 수 × 2`(재계산 켬이면 층 하나 몫 — 작음).
- P_a(all_linear) = 층 수 × r × Σ 대상(d_in + d_out). 계산 ㉠(모양 = 이 기계 HF 캐시 config.json; Qwen3-1.7B 는 캐시에 없어 공개 카드 값 ㉢ — 등록부 판 고정 때 다시 확인): **Qwen3-8B 0.698B**(36 층 × 256 × (8,192 + 5,120 × 2 + 8,192 + 16,384 × 3) — 기반의 8.5%) · Gemma-4-12B 약 1.05B(전역 주의 층의 모양 차는 무시한 어림) · Qwen3-1.7B 약 0.279B(16%).
- 장당 어림 ㉠(Qwen3-8B · r 256 · all_linear, 뿌리 1.245B·층 0.193B — 전체 학습 식이 §15.11a 의 44.7 을 다시 내는지 먼저 맞춰 봄): **A100 ×8 약 25.2GB**(③ 뺀 값 10.3 — 전체 학습 44.7) · **H200 ×2 약 35.5GB**(20.6 — 전체 학습 93.8). 두 장비 모두 넉넉하다.
- 처리량: 토큰당 계산 ≈ 4P + 6P_a(동결 가중치의 기울기를 셈하지 않음 — 전체 학습의 6P 근사와 같은 꼴) → MFU = (4P + 6P_a) × tok/s ÷ (장 수 × 최대치). 이상적 속도비 6P ÷ (4P + 6P_a) ≈ 1.33(8B) 이지만 r 256 의 추가 행렬곱·작은 커널 몫으로 실제는 그보다 낮을 수 있어, **일정 어림은 전체 학습과 같은 시간으로 둔다**(보수 쪽 — 정본은 그 갈래 점검의 `plan.json`).

**⑨ precheck · postcheck · measures · 오류(더함)**

- precheck `params.lora_fit`: `training_method` ↔ `lora` 짝 · r ≤ 대상 층의 min(d_in, d_out) · `targets` 구현 여부 → `param_invalid`·`param_value_not_implemented`. `edges.preflight_same` 대조 칸 둘 더함. `edges.resume_same` 은 그대로(params_digest 가 덮음).
- postcheck `checkpoint.lora_merged`(지점·`final` 마다 ~~표본 층 셋에서~~ 〔§15.30 ③ — 감사 TT4〕 **대상 층 전부에서** 저장된 병합 가중치 = 기반 + 배율 · B · A 를 다시 계산한 값과 bf16 반올림 안, **대상 밖 텐서(임베딩·출력 머리·정규화 등 동결) = init 을 병합본 자료형으로 바꾼 값과 바이트 같음**, 어댑터 파일 sha256 = `checkpoint.json.training.adapter_sha256`) · `cpt.lora_adapter_shape`(어댑터 파일의 층·모양 = `lora` 파라미터). 〔2026-11-22 §15.27 ①〕 둘 다 타입 사전 이름 **`checkpoint.lora_merged`·`checkpoint.lora_adapter_shape`**(`checkpoint_native`·`checkpoint_series` 의 requires — types.toml 에 주석으로 확정, sft 와 같은 이름)로 옮기고 파라미터 ↔ `training` 대조는 `cpt.lora_meta` 로 남김 — 회차 LN(지금 구현은 도구 범위 `cpt.lora_merged`·`cpt.lora_adapter_shape`).
- measures `cpt.lora{r, alpha, targets, dropout, trainable_params, trainable_share}`(전체 학습이면 null — 「재지 않음」). 〔2026-11-22 §15.27 ③〕 구현이 더한 `scale`(alpha ÷ r)·`target_layers`(대상 선형 층 수)를 계약 꼴에 넣음 — 여덟 칸(sft `sft.lora` 도 같은 여덟 칸으로).
- 새 오류 이름 없음(`param_invalid`·`param_value_not_implemented`·`preflight_check_failed`·postcheck 공통 실패).

**⑩ 판 · 호환 · 타입**

- `contract_version` 은 **3 그대로**(판 3 안 더하기). 새 파라미터 `lora` 가 기본값 null 이면 params 해시·resolved_config 에서 빠져 `cpt-tiny` 등 끝난 run 의 정체가 같다 — `contract_version` 을 올리면 실행 열쇠가 바뀌므로 올리지 않는다. C-lora 가 구현 전후 `plan_stage` run_key·`pmodel status --json` 대조로 증명.
- types.toml(C-lora 가 test-engineer 와 함께 — record 문자열은 시험 오라클이 파싱하므로 이 회차에 쓰지 않음): `checkpoint_native`·`checkpoint_series` 의 `checkpoint.json` 에 선택 칸 `training`, 선택 폴더 `adapter/` · `cpt_train_state` 의 `state.json` 에 `training_method`·`lora`(없으면 `full`). 하류 requires 는 바뀌지 않는다(eval·sft 는 병합 가중치만 읽음).

**⑪ 구현 회차 C-lora · 배선**

| 회차 | 담당 | 내용 | 선행 | 어림 |
|---|---|---|---|---|
| **C-lora** | tool-builder cpt · test-engineer | `training_method = lora` 구현 · 파라미터 `lora` · 〔D2-0597〕 `packages/pmodel-train` LoRA 모듈(먼저 오면 짓고, sft S3 가 먼저면 사본) · 어댑터 저장·재개·`train_state` · 병합 내보내기·병합 평균 · 점검 ⑨·⑥ LoRA 식·MFU 근사 · `edges.preflight_same` 칸 둘 · `checkpoint.lora_merged`·`cpt.lora_adapter_shape` · types.toml 선택 칸 · 판 3 정체 보존 증명 | C3·C4(끝) · ~~Q2-218 ②~~ 〔D2-0597 로 닫힘 — `all_linear` · dropout 0〕 | 1.5 실작업일 |
| 배선(파일럿) | contract-designer(문안) → 조율자 | 파일럿 `preflight_pilot_lora` → `pilot_cpt_lora_s1·s2`(`pretrain` — 바닥 = 고른 `cpt.decay_floor`, 전체 CPT 첫 시드의 바닥 탐침을 다시 하지 않음) · 학습 자료 = 네 갈래 공통의 되새김 0 blend(새 blend 없음) · LoRA CPT 산출 하나를 (2)·(3) 의 지시학습 두 갈래가 함께 받음 · **대리 탐침에는 LoRA 를 두지 않음**(D2-0590 은 시범 = 주 모델 크기 파일럿 — 대리는 혼합 순위용, D2-0029 · 해석 — 사람 확인 권장) | C-lora · Q2-218 ① | 0.5일 |

- 시험(test-engineer): B = 0 첫 걸음 손실 = 기반(전체 학습 사본과 같은 값 — 〔2026-11-22 §15.27 ④〕 바이트 같음은 계산 자료형 fp32 에서만, bf16 은 같은 run 의 기반 손실과 같고 전체 학습 run 과는 동결 저장 반올림만큼 다름) · 어댑터만 기울기(동결 가중치 기울기 None·바이트 불변) · 끊고 이음 = 끊지 않음(한 장 바이트 같음) · 다른 `lora` 의 상태로 이으면 거부 · 병합 내보낸 가중치 = 기반 + 배율 · B · A(배율 빠진 사본 → ⑨·`checkpoint.lora_merged` 가 잡음) · 병합 평균 = 병합 가중치 평균(A·B 따로 평균한 사본 → 잡힘) · `training_method = lora` 인데 `lora` 없음 → `param_invalid` · 전체 학습 점검으로 LoRA run 출발 → `preflight_mismatch` · 판 3 경로 골든(`c2_v3path_golden.json`)·판 2 골든 바이트 불변 · 걸음 환산 식(G 의 배수로 올림) 재계산.
- 영향받는 도구: **cpt**(C-lora) · eval·`chatvec` 과 sft 의 입력 쪽은 병합 가중치를 받으므로 변경 없음 · mix 변경 없음(네 갈래 공통 되새김 0 blend) · spine 변경 없음 · sft(S0·S-lora — LoRA 지시학습, 설계 §7.1b) · verdict(VD — 2×2 표, 결과의 쓰임은 Q2-219).

### 15.25 구현 기록 C5(2026-11-21 — tool-builder · 계약 본문은 바꾸지 않음)

- **구현한 것**(`tools/cpt` — 새 모듈 `forget.py`(순수 — 망각 문항 읽기·꼴·배치 구성·점수·재표집 구간·두 경보 판정·점검 ⑤b·measures, torch 없음) · `engines/watch.py`(학습 안 채점 — 한 장·분할 두 경로가 같은 `Watcher`)): `stable`·`pretrain` 이 **첫 걸음 전**(재개 상태를 불러오기 전 — init 가중치)에 망각 문항을 채점해 기준점을 잡고 점검 ⑤b(probe 의 `ref_logprobs` 대조)를 함 — 어긋나면 첫 걸음 전에 `preflight_check_failed`(산출·재개 상태·내보낸 지점 없음) · 평가 지점(`points` 와 같은 걸음)마다 채점 → 판정 → 경보면 **그 걸음 재개 상태를 쓰고**(`Checkpointer.save_now`) 오류 `forgetting_alarm`·`domain_alarm`(human · 2)으로 멈춤 · 사람이 `acknowledged_until_tokens` 를 적고 같은 명령을 다시 돌리면 같은 실행 열쇠로 그 상태에서 이어 감(인정 없이 다시 돌리면 학습 없이 그대로 멈춤) · 파라미터 `forgetting_alarm`·`domain_alarm`(config 덩이째 — stable·pretrain 만, cache_ignore) · precheck `inputs.probe_shape` · `preflight` 의 `probe` 입력(점검 ⑤b — C4 의 `param_value_not_implemented` 를 풂, 판정 pass·fail, 학습 계획 예상 장비 시간에 채점 시간을 더함) · measures `cpt.forgetting_watch`·`cpt.domain_watch`(train·preflight 는 null) · 시험 손잡이 `watch_flip:<part>:<lo>:<hi>`. 엔진: 채점 순전파는 학습과 같은 뿌리 모듈·같은 자료형(한 장 = autocast bf16 · 분할 = FSDP 혼합 정밀), 캐시를 끈 호출(`lossfn._forward_kw`), 감싼 모듈(`LossLM`)에 로짓 갈래(`logits=True, keep=`)를 더해 FSDP 뿌리 훅을 지남 · 분할이면 묶음을 순위마다 나눠 돌리고(모자란 순위는 버리는 순전파로 횟수를 맞춤) 결과를 모음, 판정은 순위 0 이 하고 모든 순위에 알림(모두 같이 멈춤).
- **채점 식**(eval.md §30 「cpt C5 에 넘기는 것」 그대로): `prompt_ids` 뒤 `option_ids[j]` 의 로그 확률 합 → 가장 큰 보기(같으면 앞 자리) → 문항 점수 = 맞힌 순환 비율 → 벤치 정확도 = 문항 평균 → 경보 평균 = `part = forgetting_watch` · `in_alarm_avg = true` 벤치의 단순 평균 · 개발 기출 = `part = domain_watch` 줄(벤치가 여럿이면 문항을 모아 평균), 짝 비교 재표집 단위 `group_id`. 배치 구성 = `probe.json.batch` 의 `rows_per_batch`·`chunk_lines` 를 따르고 줄 짜기는 eval `engines/hf.plan_rows` 의 **사본**(`forget.plan_rows`), 토크나이저 대조는 eval `probeflow.tokenizer_line_problems`·`probe.vocab_problems` 의 사본 — 도구끼리 import 하지 않으므로 시험이 두 결과를 대조(`test_plan_rows_same_as_eval`·`test_tokenizer_line_problems_same_as_eval`).
- **설계 범위 안의 결정**(장부 기록 요청): (가) ⑤b 의 「문항 단위 정답 판정 일치율」은 **줄(문항 · 순환) 단위**로 셈(eval 기준 점수도 줄마다 있음 — 더 엄격), 부분(`forgetting_watch`·`domain_watch`)마다 ≥ 0.99, 평균 차는 경보 평균과 **개발 기출 정확도 둘 다** ≤ 0.2%p(§15.8a 「⑤b 가 domain_watch 부분까지 봄」), 동점 = 어느 한쪽의 1·2 위 우도 차 < 1e-6 인 줄 수(보고) (나) 재표집 = 표준 라이브러리 `random.Random` 의 `choices`, 씨앗 = sha256(「cpt-watch-1|<부분>|<토큰>」) 앞 8바이트(지점마다 다름 · 실행마다 같음), 구간 = eval stats `ci-1` 꼴(아래·위 k 번째, k = ⌊(α/2)(B+1)⌋ — B = 1,000 이면 25) (다) 일반 경보 구간 「0 을 덮지 않음」 = 하한 > 0 또는 상한 < 0 · 구간 수준 0.95 고정, 개발 기출 구간 수준 = `domain_alarm.ci_level`(설정이 없으면 0.95) (라) 판정은 지점마다 독립(일반) · 연속 셈은 판정 지점(토큰 > `after_tokens`)만 토큰 순으로, 인정 지점 이하는 셈에서 뺌(개발 기출) — 같은 지점에서 둘이 울리면 일반 능력 경보 먼저 (마) 채점 결과(기준점·지점마다 고른 보기만 — 로그 확률은 남기지 않음)를 부분 산출 폴더 `probe/` 에 순위 0 이 원자적으로 쓰고 같은 서명(trace 열쇠 | probe content_id)이면 재사용 — 끊긴 run·인정하고 이어 간 run 이 앞 지점을 다시 채점하지 않음, measures 는 이 결과에서 다시 셈(경보 여부·인정과 무관하게 같은 값) (바) 마지막 걸음 상태에서도 이어 감(`Checkpointer.restore` 조건 `≤ last_step` — 마지막 지점에서 울린 경보를 인정하면 학습할 걸음 없이 산출로) (사) 채점 계획(묶음·이은 토큰 int32·판정 칸)은 도구 프로세스가 미리 짜서 부분 산출 폴더 `probe_plan/` 에 파일로 넘김(순위마다 51,313 줄을 다시 파싱하지 않음) (아) 시험 손잡이 `watch_flip` 은 지점 고른 보기를 **기준점 그대로** 적되 정한 토큰 범위에서만 한 부분을 오답으로 — 작은 무작위 모델은 lr 3e-3 학습에서 실제로 크게 흔들려(첫 시도 160 토큰 지점에서 경보 평균 29%p 하락 ㉠ — 경보가 실제로 울림) 손잡이 없이는 「한 지점만 낮음」 같은 판정 시험을 결정적으로 짤 수 없음 (자) 인정 기록은 trace 산출 `logs/alarm_ack.json`, 채점 시간·재사용 여부는 `logs/watch.json`(둘 다 정체 밖) (차) `inputs.probe_shape` 오류 이름: 토크나이저 계보·어휘 밖 = `edges_tokenizer_mismatch`, 다른 init·꼴·배치 구성·켠 경보에 필요한 부분 없음 = `input_invalid`(망각 경보를 켰는데 평균에 드는 일반 능력 벤치가 없을 때도 거부 — 개발 기출 경보 문안과 같은 짜임). (카) 불러온 재개 상태의 걸음이 평가 지점인데 채점 결과가 없으면(상태를 쓴 직후·채점 전에 끊김 — 끊고 재개 시험이 잡음) 이어 가기 전에 그 가중치로 채점 (타) `preflight` 의 ⑤b 도 1 회 첫 걸음 전에 판정해 어긋나면 짧은 학습 없이 `preflight_check_failed`(점검 번호 ⑤b — 데이터 검증 지적: 처음 구현은 학습을 끝낸 뒤 거부해 실모델에서 1/50 학습을 버림) (파) 사람이 판단할 멈춤(점검·경보) 메시지에는 분할 경로의 「순위 r:」 머리를 붙이지 않음(모든 순위가 같은 판정) · ⑤b 메시지의 수는 일치율 4자리·%p 2자리, 부분 이름은 「일반 능력 감시·개발 기출 감시」 · 개발 기출 메시지의 구간 수준은 `ci_level` 값.
- **계약 질문(보고)**: 〔처분 — 2026-11-21 조율자 선택 D2-0595: ① 은 (b) — §15.8a·§15.12 본문에 옮김(감사 TC12), 코드는 다음 cpt 회차〕 ① measure `cpt.domain_watch` 의 `judged`·`low`·`alarm_at`·`ci`(수준)는 경보 설정(`domain_alarm` — cache_ignore)으로 셈 → 같은 실행 열쇠에서 설정만 바꾼 두 run 의 measures 가 다를 수 있음(§15.8a 가 칸을 measure 에 두라고 함 — 산출 바이트·가중치는 같음). 선택지: (a) 지금대로(설정은 정체 밖, measure 는 그 run 의 설정으로 셈 — 인정 값만 안 봄) (b) 판정 칸을 measure 에서 빼고 logs 로 (c) `ci_level`·`after_tokens`·`consecutive` 만 정체 안으로(인정 값·enabled 만 cache_ignore — 지금 spine 은 최상위 이름만 뺌이라 덩이를 나눠야 함) ② §15.12 표에 `domain_alarm` 파라미터 행이 없음(§15.8a 본문만) — 구현은 §15.8a 대로 최상위 `domain_alarm{enabled, after_tokens, consecutive, ci_level, acknowledged_until_tokens}`(config `cpt.training.domain_alarm` 덩이째).
- **시험**(㉠ 2026-11-21, CPU·작은 가짜 모델, `tests/test_cpt_c5.py` — GPU 0 MiB): 빠른 묶음 10(eval 사본 대조 둘 · 묶음 계획 · 점수·구간·씨앗 고정 · 일반 경보(after_tokens 지점 자체는 보고만 · 법률 하위만 떨어지면 안 울림 · 한 문항 1.67%p 는 문턱 아래 · 인정 뒤 다음 지점에서 다시) · 개발 기출 경보(한 지점만 낮음 = 안 멈춤 · 낮음·보통·낮음·낮음 → 넷째에서 · 인정 뒤 새로 셈 · 설정 없으면 판정 칸 null) · 개발 기출 부분 없는 probe 의 measure · ⑤b(줄 3% 어긋남 → 거부 · 동점 셈) · 시작 전 검사 음성 6(다른 init·다른 토크나이저 계보·어휘 밖·배치 엔진·합침 안 함·정답 자리 밖) + 개발 기출 부분 없음·평균 벤치 없음 · 경보 파라미터는 실행 열쇠 밖·train 은 거부·음수 문턱 거부) · CPU 묶음 8: **묶음 채점 = 독립 구현**(보기마다 채움 없이 따로 돈 `tests/probe_ref.py`, fp32 — 최대 차 1e-4 안·고른 보기 같음) · **stable 전 경로**(분할·한 장 — ⑤b 일치 1.0·평균 차 0, 평가 지점 6 모두 채점, 개발 기출 24 문항·8 묶음) · **⑤b 어긋난 probe**(줄 5% 의 기준 점수를 다른 보기로) → 첫 걸음 전 `preflight_check_failed`, 산출·상태·지점 없음 · **망각 하락 주입**(640 토큰 지점) → exit 2 `forgetting_alarm`·그 걸음 상태 있음·다음 지점 안 감 → 인정 없이 다시 = 그대로 멈춤 → 인정 640 → 걸음 20 에서 이어 감 = **경보를 끈 run 과 trace·지점 파일 바이트·망각 감시 measures 같음** · after_tokens(320) 이하 하락(160·320 지점)은 무시하고 끝까지 · **개발 기출 한 지점만 낮음 = 끝까지 · 연속 둘(640·1280) = 1280 에서 `domain_alarm`** · **preflight ⑤b**(통과 — 융합 손실·마스킹 켬의 감싼 모듈 경로 · 어긋난 probe 는 첫 걸음 전 `preflight.⑤b` 실패·산출·재개 상태 없음). 기존 끊고 재개 시험(C3 — 평가 지점 걸음 20 의 상태를 쓴 직후 SIGKILL)이 처음엔 「지점 640 채점 결과 없음」으로 실패해 (카) 를 더함. C3·C4 시험 고침: 망각 문항 대역을 합성 probe 로(C3 CPU 묶음은 init 으로 잰 기준 점수 — ⑤b 통과), C4 의 「preflight probe 미구현」 기대를 타입 검사 거부로, cache_ignore 목록 두 곳.
- **데이터 검증**(data-engineer, 제품 코드 import 없는 독립 구현 ㉡ 그 보고): 정상 run 둘의 모든 지점 — 경보 평균(법률 하위 밖)·하락·구간(계약 씨앗·`ci-1` 으로 다시 재 소수점 끝까지 일치)·개발 기출 차·묶음 구간·판정 칸 일치 · 내보낸 지점 가중치를 보기마다 따로 채점한 값이 분할 경로 6 지점 모두 measure 와 같음(한 장 경로 64 토큰 지점 1 줄만 다름 — 우도 차 1e-3 미만 동점 근처, 내보낸 bf16 과 학습 중 값의 반올림 차) · ⑤b 재현(일치 1.0, 어긋난 probe 0.9451·5.21%p·6.25%p 가 메시지와 같음) · 경보 멈춤·인정·경보 끈 run 과 바이트 같음 · 「없음」 null 구분 통과. 지적 반영: preflight ⑤b 조기 멈춤 (타) · 문구 (파). 남긴 것: `by_bench.diff_pp`(지금 − 기준, 음수 = 하락)와 `drop_pp`(양수 = 하락)의 부호 방향이 다름(계약 칸 이름 그대로 — ux 확인 요청) · 재사용한 앞 지점은 `logs/watch.json` 에 시간이 없음(정체 밖) · 2 순위 이상 분할 채점·nccl 은 GPU 대기.
- **호환**: train 의 학습 경로·산출 바이트 그대로(C1 판 2 골든 `c1_legacy_golden.json`·C2 판 3 경로 골든 `c2_v3path_golden.json` 통과 — measures.json 에 null 두 칸, cache_ignore 두 이름으로 resolved_config 의 `params_hash_excludes` 한 줄이 달라짐, content_id 는 판·호환 선언이 덮음). stable·pretrain 의 가중치·trace 는 채점이 끼어도 같음(채점은 eval 모드·기울기 없음·난수 소비 없음 — C3 의 끊지 않은 대조·끊고 재개 대조 통과).
- **GPU 시험 대기**: ① 실모델(Qwen3-8B)·bf16 두 장 이상의 ⑤b 실측(eval 단일 장 fp32 와의 일치율·평균 차 — CPU 가짜 모델은 bf16 이어도 1.0·0) ② 지점당 채점 시간·메모리(실데이터 51,313 줄·프롬프트 약 1,060만 토큰 ㉡ eval.md §30 — 지점 수 × 채점 시간이 장비 시간에 드는 몫, 첫 파일럿 실측 뒤 벤치당 상한 fp-2 검토 · D2-0589) ③ 8 장 분할의 채점 묶음 나눔(버리는 순전파 비용) ④ nccl 에서 `all_gather_object`·`broadcast_object_list`(CPU 는 gloo 로만 봄).
- **v1 에서 가져온 것/버린 것**(읽은 v1: `dsm/pipeline/stages/s10_track/run.py` · `s09_pretrain/stage.yaml` — 「g_pretrain 은 s10_track 이 진다」): 가져옴 — 일반 회귀 = 벤치 정확도 차의 **단순 평균**(벤치 목록은 생산자가 정하고 코드에 박지 않음) · 기준점(학습 전) 대비 · 도메인 개발 정확도를 같은 감시에. 버림 — 학습이 끝난 뒤 체크포인트 폴더를 따로 훑는 감시(경보가 학습을 멈출 수 없었음) → 학습 안 평가 지점에서 채점하고 그 걸음 상태를 쓰고 멈춤 · 기준점이 없으면 「못 낸다」 기록만 남기고 진행 → probe 없으면 시작하지 않고, 기준점은 같은 run 이 같은 코드로 재고 ⑤b 로 eval 값과 대조 · 하락 문턱만의 판정(흔들림 무시) → 짝 재표집 구간 · 개발 기출은 연속 두 지점 규칙.

### 15.26 구현 기록 C-lora(2026-11-21 — tool-builder · 계약 본문은 바꾸지 않음)

- **구현한 것**: 〔D2-0597 TC5〕 공용 엔진 `packages/pmodel-train` 에 LoRA 모듈 `lora.py` 한 벌(판 tr-3 — 대상 층 이름 규칙 · 달기(A = kaiming 균등 a = √5 · B = 0 · 기반 동결) · 동결 자료형 · 병합(fp32 로 셈해 bf16) · 분할 모으기 · 어댑터 저장(PEFT 꼴 `adapter_config.json`·`adapter_model.safetensors`) · 어댑터 모양·병합 동일성 검사 · 메모리 몫 식). cpt 는 이 판부터 기계 사본 `_vendor/pmodel_train/` 을 실음(sft 사본은 tr-2 그대로 — S3 가 맞춤, 뒤처짐은 보고만). cpt: `training_method = lora` 구현 · 파라미터 `lora{r, alpha, targets, dropout}`(기본 null — `ADDED_PARAMS_OMIT_IF_DEFAULT`) · 네 명령 모두 · 한 장·분할 엔진에 어댑터 달기(분할은 `fully_shard` 전 — 모든 순위 같은 A) · 옵티마이저 = 어댑터만(AdamW fp32 상태 — D2-0167 ② 그대로) · 재개 상태 = 어댑터 A·B(fp32)·그 옵티마이저 상태·난수(한 장 model.pt 에 A·B 만 · 분할 DCP `ignore_frozen_params`) · `final`·지점 = 병합 가중치 `model/` + `adapter/` + `checkpoint.json.training{method, lora{…, scale}, adapter_sha256}` · `merged` = 병합 가중치끼리의 평균(`training.adapter_sha256 = null · merged_from_adapters = true`, adapter/ 없음) · `train_state` state.json `training_method`·`lora`(LoRA 만) · precheck `params.lora_fit`(짝 · dropout · init 가중치 머리에서 고른 대상 층 · r ≤ min(in, out)) · `edges.preflight_same` 대조 칸 둘(칸 없는 옛 점검 = full·null) · 메모리 식 LoRA(①′②′⑤ — §15.24 ⑧) · 디스크 어림 LoRA · postcheck `cpt.lora_merged`·`cpt.lora_adapter_shape` · `cpt.merge_recompute` 가 LoRA 면 대상 층 텐서 하나 더 · 점검 ⑨(병합 동일성)·⑥ LoRA 근사 MFU(4P + 6P_a) · measures `cpt.lora` · 걸음 환산 함수 `schedule.lora_step_conversion`(계약 ③ — D2-0597 로 쓰지 않음, 배선용) · 시험 손잡이 `lora_break:no_scale|adapter_sha`. 〔D2-0595〕 measure `cpt.domain_watch` 지점 = `{tokens, acc, diff_pp, ci95}`(구간 수준 계약 상수 95%) — 판정 칸(judged·low·alarm_at + ci_level·after_tokens·consecutive)은 trace `logs/domain_judgment.json`.
- **설계 범위 안의 결정**(장부 기록 요청): (가) 대상 층 = 이름 규칙 하나 `…layers.<번호>.(self_attn|mlp).<잎>` 의 선형(시각·음성 탑 뺌 — 이름에 vision·visual·audio) — adapter_config.json `target_modules` 에 같은 정규식 문자열(PEFT 는 문자열이면 fullmatch). 선형 주의 층(Qwen3.5 `linear_attn.*`)은 규칙 밖 (나) A 초기값 난수 = `sha256("pmodel-train-lora-1|A-init|<seed>")` 앞 8바이트의 CPU 생성기, 대상 층 이름순 — 전역 난수를 쓰지 않음(데이터·드롭아웃 흐름 불변, 장치·장 수와 무관하게 같은 A) (다) 동결 기반 자료형 = schedule.dtype(bf16 이면 bf16 — §15.24 ① 글자 그대로, 버퍼는 그대로) — 그래서 **bf16 의 첫 걸음 손실은 이 run 의 기반 손실과 같지만(① 차 0) 전체 학습 run 의 첫 걸음 손실과는 bf16 저장 반올림만큼 다름**, fp32 면 바이트 같음(시험) (라) 순전파 훅 = PEFT 와 같은 꼴(입력을 A 자료형으로, 결과를 출력 자료형으로) — autocast 안에서는 값이 같고 autocast 밖(마스킹 자기 점검)에서도 돎 (마) 어댑터 파일 bf16(§15.24 ⑤ 「약 1.4GB(bf16)」) — `cpt.lora_merged` 허용 = 2⁻⁸·|다시 셈| + 2⁻⁷·1.01·배율·(|B|@|A|) + 1e-6·max (병합본·어댑터 bf16 반올림 + fp32 누적), 표본 층 = 이름순 첫·가운데·끝 (바) 옵티마이저 상수 OPT_V1 그대로(weight_decay 0.1 이 어댑터에도 — 계약에 따로 없음, 계약 질문 ③) 〔→ D2-0611 조율자 선택: 어댑터 감쇠 0 — §15.24 ④·§15.30 ① 에서 고침〕 (사) ⑨ 묶음 = 1 회 마지막 걸음의 첫 시퀀스(한 장 micro_batch · 분할 장당 몫), 손실 = 모델 자신의 손실(`lossfn.ref_loss_sums` — 마스킹 없음), (나) 쪽 모델 = 내보낸 병합 가중치를 fp32 로 읽어 bf16 이면 매개변수를 bf16 으로 + autocast(학습 쪽 동결 bf16 + autocast 와 같은 꼴) (아′) 분할 재개 상태는 `ignore_frozen_params` 뒤에 A·B 열쇠만 다시 거름 — torch 가 named_parameters(묶인 가중치는 한 번)로 걸러 묶인 임베딩의 둘째 이름 `lm_head.weight`(동결 bf16)가 남던 것(데이터 검증 지적 — 기반 가중치는 저장하지 않음)을 막음, 불러올 때는 strict 끔 (아) 엔진이 단 어댑터 매개변수 수 ≠ 시작 전 검사가 init 가중치 머리에서 센 P_a 면 `internal_error`(대상 층 고르기가 두 자리에서 같은지) (자) 전체 학습 점검의 checks 열쇠는 그대로(⑨ 없음), LoRA 점검만 ⑨ — preflight.shape 는 equipment.training_method 로 기대 열쇠를 고름 (차) D2-0595 의 measure 꼴에 `part_present`·`boot_reps` 를 남김(경보 설정과 무관한 칸 — 계약 꼴 `{points, baseline}` 보다 둘 많음, 계약 질문 ④).
- **계약 질문(보고)**: ① 계약 이름 `checkpoint.lora_merged` 가 types.toml 에 없어 `postcheck_coverage` 를 지나려고 도구 범위 `cpt.lora_merged` 로 둠 — 선택지 (a) 지금대로 (b) types.toml checkpoint_native 의 선택 검사로 올려 sft S3 와 같은 이름 (c) `[tool].check_prefixes` 로 허용 ② types.toml checkpoint_hf 주석의 `training` 꼴은 sft 의 `{kind: "sft", …}` — cpt 는 §15.24 ⑤ 글자대로 `kind` 없이 `{method, lora, adapter_sha256}` — 선택지 (a) 주석에 cpt 꼴 더함 (b) cpt 에 `kind: "cpt"` 를 더함(산출 꼴 변경) ③ 어댑터에도 weight_decay 0.1(OPT_V1) — 사람 사전 파일럿(HF Trainer 기본은 0)과 다를 수 있음: (a) 그대로 (b) LoRA 만 0(파라미터·계약 변경) ④ domain_watch measure 의 `part_present`·`boot_reps`, measure `cpt.lora` 의 `scale`·`target_layers`(계약 ⑨ 꼴보다 둘 많음)를 계약 꼴에 적을지 뺄지 ⑤ 계약 시험 문안 「B = 0 첫 걸음 손실 = 기반(전체 학습 사본과 같은 값)」은 fp32 에서만 바이트 같음(bf16 은 동결 저장 반올림만큼 다름 — (다)), 점검 ⑤b 의 「B = 0 이라 전체 학습과 같은 값」도 bf16 이면 같은 까닭으로 근사 — CPU 가짜 모델 ⑤b 통과.
- **시험**(㉠ 2026-11-21, CPU·작은 가짜 모델, `tests/test_cpt_clora.py` + 보조 `tests/clora_probe.py` — GPU 0): 빠른 묶음 7(대상 층 규칙 · P_a 0.698B·메모리 식 25.2/10.3·35.5/20.6·전체 44.7 · 걸음 환산 · params.lora_fit 넷 + 대상 없음 · 정체(lora 없음 = 판 3) · preflight_same(전체 점검 → LoRA 거부 · 다른 r 거부 · 옛 점검 = full) · 판정 ⑨) · 모듈 단위 1(B = 0 → 기반 로짓 바이트 같음 · 전역 난수 소비 없음 · 같은 씨앗 같은 A·다른 씨앗 다름 · 기울기는 A·B 뿐 · 병합 손실 상대 차 <1e-4 · 배율 빠진 병합 → merged_problems · 다른 r → 모양 검사) · CPU 종단 10: train 한 장·분할 1순위(final = 병합 + adapter/ · sha 일치 · 대상 밖 텐서 = init bf16 그대로 · 대상 7 은 바뀜 · cpt.lora 2,048 · 단독 재검사) · fp32 첫 걸음 손실 = 전체 학습 첫 걸음 손실(바이트) · 손잡이 no_scale·adapter_sha → postcheck_failed(cpt.lora_merged) · 끊고 재개(한 장) = 끊지 않음(final·어댑터·trace 바이트, 재개 상태 = A·B fp32 만) · preflight ⑨ 통과(상대 차 1.8e-5 ㉠ · ①·④ 통과 · LoRA 근사 MFU)·no_scale → ⑨(상대 1.05e-2 > 2e-3)·⑤a(cpt.lora_merged) 실패 산출 없음 · stable → pretrain 이음 = 끊지 않은 pretrain(한 장·분할 — final·merged·지점 병합 가중치·어댑터 바이트, ⑤b 통과) · 분할 순위 둘 끊고 재개(DCP 어댑터만 — 손실 곡선 허용오차 안).
- **데이터 검증**(data-engineer, 제품 코드 import 없는 독립 구현 ㉡ 그 보고): 어댑터가 있는 51 폴더의 대상 층 **전부**를 init + 8 · B · A 로 다시 셈 — 최대 차 1.38e-3, 허용 대비 최대 0.887(넘은 곳 0) · 대상 밖 텐서 51 곳 모두 init 과 바이트 같음 · 어댑터 열쇠·모양·sha 51 곳 일치 · merged 전 텐서 = 병합 지점 병합 가중치 fp32 평균(비트 일치 — A·B 따로 평균하면 최대 1.95e-3 다름) · 이음(한 장·분할·두 순위) 바이트 같음 · fp32 첫 걸음 손실 같음(5.521174430847168) · cpt.lora 다시 셈 일치·전체 학습은 null · domain_watch 지점 칸 넷 · ⑨ 다시 셈 1.8224e-5. 지적 반영: 분할 상태의 묶인 lm_head(아′). 남긴 것: ⑨ 는 거의 균등한 가짜 모델에서 둔감(임의 토큰이면 배율 1 대 8 손실 상대 차 4e-4 < 2e-3 — 시험의 1.05e-2 는 그 묶음에서 커진 것) → 실제 방어선은 ⑤a·postcheck 의 가중치 다시 셈, ⑨ 감도는 실모델 GPU 시험에서 다시 봄 · 「병합」 낱말 두 뜻(어댑터 병합 대 지점 평균 merged — `merged_from_adapters` 칸 이름, ux 확인 요청).
- **기존 시험**: cpt 전체 176 통과 · 6 건너뜀(GPU·자산 표지 — 이전과 같음) · 23분 33초 ㉠, 계약 시험(pmodel-testing tools·negative·p0) 193 통과, 사본 시험 37 통과. C5 시험 하나(개발 기출 한 지점만 낮음)는 판정 칸을 logs/domain_judgment.json 에서 읽도록 고침(D2-0595).
- **호환**: 전체 학습 경로(training_method = full · lora 없음)는 학습·가중치·trace·checkpoint.json·state.json 바이트 그대로 — C1 판 2 골든·C2 판 3 경로 골든 통과 · measures.json 에 `cpt.lora: null` 한 칸 · stable·pretrain 의 `cpt.domain_watch` 꼴 변경(끝난 stable·pretrain 산출 없음) · 소스 지문 변경은 tool.toml `[compat]` 주석(compatible_from = 1 그대로) — 구현 전후 `pmodel status --json` 대조(기준 = git archive HEAD 사본, 같은 그림자 출력 루트): 다른 칸은 paths.origin 글자 셋뿐 · 단계 실행 상태 변화 0 ㉠(레시피의 tiny_cpt 단계는 status 목록에 없음 — output/cpt 의 train 산출 둘은 `[compat]` 로 덮임).
- **GPU 시험 대기**: ① 실모델(Qwen3-8B r 256 all_linear) 장당 메모리 실측 대 LoRA 식(±30% — 점검 ⑥) ② 처리량·MFU(4P + 6P_a 근사의 실제 — 일정 어림은 전체 학습과 같은 시간으로 둠) ③ ⑨ 실측 차(bf16 실모델) ④ nccl 분할에서 동결 bf16 + 어댑터 fp32 한 묶음(FSDP2 혼합 자료형 — CPU gloo 로만 봄)·DCP `ignore_frozen_params` 재개 ⑤ 실모델 ⑤b(동결 bf16 기반의 망각 채점 대 eval 기준 점수).
- **v1 에서 가져온 것/버린 것**: v1 에는 LoRA 학습 경로가 없었음(`dsm/pipeline/stages/s08_select/stage.yaml` — D-0259[7]·D-0265 로 G-lora 갈래를 빼고 전체 CPT 셋) — 가져올 동작·골든 없음. 버린 것 없음. 이 경로의 출발 설정은 사람 사전 파일럿(docs/research/2026-11-21_user-pilot-qwen3-4b-lora.md)에서 옴.

### 15.27 계약 정리(2026-11-22 — contract-designer · C-lora 계약 질문 ①②④⑤ 와 sft S3·S4 질문 가운데 cpt 몫의 처분 — 이 절이 §15.24 와 겹치면 이김, 함께 본 정리는 `docs/tools/sft.md` §30)

**① LoRA 검사 이름**(질문 ① — 추천 (b)): 타입 사전 이름 **`checkpoint.lora_merged`**(저장된 병합 가중치 = init + (alpha ÷ r) · B · A, ~~표본 층 셋~~ 〔§15.30 ③〕 대상 층 전부 + 대상 밖 텐서 = init 바이트 · 공용 엔진 `lora.merged_problems` 허용식 — §15.26 (마)) · **`checkpoint.lora_adapter_shape`**(어댑터 파일 열쇠·모양 = init 가중치에서 고른 대상 × {A, B} · `r` · 어댑터 sha256 = `training.adapter_sha256`). 둘 다 init 가중치와 대조하는 검사라 `checkpoint_native`·`checkpoint_series` 의 **requires**(`checkpoint.eos_preserved` 와 같은 자리 · `checkpoint_hf` 에는 두지 않음 — 봉인 생산자 ckpt import 가 깨짐). 전체 학습 산출(`training` 없음 또는 `method = full`)은 `adapter/` 가 없는지만, 병합 평균(`merged_from_adapters = true`)은 `adapter/` 가 없는지만 본다. 받은 `lora` 파라미터 ↔ `training` 칸 대조(파라미터 함수)는 도구 범위 **`cpt.lora_meta`** 로 남김. types.toml 에는 **주석으로 확정**했고, 줄을 푸는 것과 cpt·sft 의 이름 옮김은 회차 **LN** 한 커밋(따로 하면 계약 시험 「requires ⊆ 모든 생산자 postcheck」 또는 「타입에 없는 postcheck 이름 거부」가 깨짐).

**② `checkpoint.json.training` 꼴**(질문 ② — 추천 (a)): 두 꼴 그대로(cpt `{method, lora{…, scale}, adapter_sha256}` + 병합 평균 `merged_from_adapters` · 전체 학습은 칸 없음 / sft `{kind: "sft", method, lora, scale, adapter_sha256, …}`). cpt 에 `kind` 를 더하지 않는다(끝난 산출 꼴 불변 · 읽는 하류 없음). 하류가 읽어도 되는 공통 칸과 「배율은 `alpha ÷ r` 로 다시 셈」은 types.toml `checkpoint_hf` 주석이 정본.

**③ 계약 꼴보다 많은 measure 칸**(질문 ④ — 넣음): `cpt.domain_watch` 의 `part_present`·`boot_reps`(판정과 무관한 측정 칸 — 끝난 산출 꼴 보존)와 `cpt.lora` 의 `scale`·`target_layers` 를 계약 꼴에 넣는다(§15.24 ⑨ 고침). sft `sft.lora` 도 같은 여덟 칸으로(sft S4b).

**④ B = 0 손실 문안**(질문 ⑤): 「B = 0 첫 걸음 손실 = 기반(전체 학습 사본과 같은 값)」과 ⑤b 「전체 학습과 같은 값」은 **계산 자료형 fp32 에서만 바이트 같음** — bf16 이면 같은 run 의 기반 손실과는 같고 전체 학습 run 과는 동결 저장 반올림만큼 다름(§15.24 ⑦·⑨ 시험 문안 고침). 그리고 점검 ⑨ 는 **손실 경로 대조**다 — 덜 배운 어댑터·거의 균등한 모델에서는 배율을 빠뜨린 병합도 2e-3 안에 들 수 있어(§15.26 데이터 검증 ㉡) 가중치 대조의 방어선은 ⑤a·사후 검사의 `checkpoint.lora_merged` 다.

**⑤ 회차 C6 — 공용 엔진으로 옮겨 타기 · 결정성 · 경계 여유**(sft S3 질문 5 · S4 질문 7·8 의 cpt 몫)

| 회차 | 담당 | 내용 | 선행 | 어림 |
|---|---|---|---|---|
| **C6** | tool-builder cpt · test-engineer | ① cpt 를 공용 `packages/pmodel-train` **tr-5** 사본으로(지금 tr-3) — `engines/state.py` 의 재개 상태·내보내기·LoRA 칸 규칙을 공용 `state.Checkpointer` 로 옮기고 cpt 쪽 두 벌을 지움 ② 학습 상태 산출(`stable` 의 `train_state`)의 비결정 둘을 tr-5 로 함께 고침 — 완료 표지 `progress.json` 의 걸음 시간 칸을 뺌 · 엔진 시드에 파이썬 `random` 을 더함(학습 계산은 쓰지 않음 — 학습 바이트 불변, rng 파일만 결정적) ③ 경보 문턱 비교 — 공용 엔진 tr-5 의 `forgetting_alarmed` 가 이미 `drop_pp > drop_pp 문턱` 을 공용 `forget.over`(부동소수 여유 1e-9 %p)로 비교하므로 C6 은 사본을 tr-5 로 맞춰 그 판정을 따르기만 한다(cpt 쪽에서 따로 고치는 코드 없음 — sft 와 같은 경계 읽기: 하락 2.0 정확히 = 통과)〔2026-11-22 D2-0621 ③ — 문안을 tr-5 실제에 맞춤〕 ④ `preflight` 가 `probe` 를 받을 때 경보 평균 벤치가 없는 probe 를 거부하는지 확인(학습 명령은 §15.25 (차) 로 이미 거부 — sft §13 과 같은 짜임) ⑤ 회차 LN 을 함께(이름 옮김 · `cpt.lora_meta`) | sft S4b(tr-5) | 약 1 실작업일 |

- **호환**: 소스 지문이 바뀌므로 C6 은 전체 학습 경로 바이트 그대로(C1 판 2 골든 · C2 판 3 경로 골든 · C-lora 전체 학습 경로)를 증명하고 `[compat]` 주석을 넓혀 `compatible_from` 을 지킨다 — 끝난 cpt 산출은 `output/cpt` 의 `cpt-tiny`·`cpt-tiny-trace` 넷(`train` 명령 ㉠ 2026-11-22 — `train_state` 산출 없음)이라 ② 의 학습 상태 바이트 변화가 닿는 끝난 산출이 없다. `contract_version` 3 그대로(정체 불변). 구현 전후 `pmodel status --json` 단계별 상태 차이 0 으로 확인.
- ③ 은 판정만 바꾸고(판정은 logs — D2-0595) measure 바이트는 그대로. 경계 정확히 2.0%p 에서만 결과가 달라짐(시험: 하락 2.0 정확히 = 통과).
- 영향받는 도구: cpt(C6) · `packages/pmodel-train`(tr-5 는 sft S4b 가 냄 — C6 은 사본만) · sft(LN 을 C6 과 함께 하면 sft 사후 검사 이름도 같은 커밋) · eval·spine·레시피 변경 없음.

### 15.28 구현 기록 C6 + LN(2026-11-22 — tool-builder · 계약 본문은 바꾸지 않음)

- **구현한 것**(§15.27 ⑤ 표 ①~⑤ · ① LN): ① 공용 엔진 사본을 tr-3 → **tr-5**(`pmodel_gen.devtools vendor sync --tool cpt --package train` — 정본은 고치지 않음)로 올리고 cpt 쪽 두 벌 **`engines/state.py`·`forget.py` 를 지움** — 재개 상태·내보내기·LoRA 칸은 사본 `state.Checkpointer`(엔진 `hf.checkpointer` 가 시험 손잡이 둘을 칸으로 넘김: `skip_optim_resume` → `ck.skip_optim_resume` · `lora_break:no_scale` → `lora.break_no_scale`, 진행 문구 머리 「cpt」), 채점·경보·⑤b 는 사본 `forget`(도구 runtime 에 기대는 `read_probe` 만 `checks` 로 옮김) ② 엔진 시드 = 사본 `determinism.seed_all`(torch CPU → 파이썬 `random` → CUDA — 한 장·분할 모두) · 완료 표지 `progress.json` 에 걸음 시간 없음(부분 산출 `logs/step_seconds/` — tr-5) ③ `forgetting_alarmed` 의 하락 비교 = 사본 `forget.over`(1e-9 %p) ④ `preflight` 가 경보 평균 벤치(part = forgetting_watch · in_alarm_avg = true) 없는 probe 를 받으면 `inputs.probe_shape` `input_invalid`(학습 명령은 §15.25 (차) 그대로 — 망각 경보를 켰을 때) ⑤ **LN**: postcheck `cpt.lora_merged`·`cpt.lora_adapter_shape` → 타입 사전 **`checkpoint.lora_merged`·`checkpoint.lora_adapter_shape`**(`training` 의 공통 칸만 읽음 — types.toml `checkpoint_hf` 주석) + 도구 범위 **`cpt.lora_meta`**(받은 `lora` 파라미터 ↔ `training` 칸) · `final`·`points`·`merged` 모두(`merged` 에 없던 `lora_adapter_shape` 를 더함 — requires) · types.toml 두 타입의 주석 확정 줄을 풂 · sft 이름 옮김을 같은 커밋에(sft.md §32).
- **설계 범위 안의 결정**(장부 기록 요청): (가) **이번 run 걸음 시간 = 엔진 목록의 끝 (last − first + 1) 개**(`checks.run_steps`) — tr-5 는 이어 받는 run(이은 `pretrain` · 점검 2~4 회)의 목록이 그 run 첫 걸음부터라, 옛 자르기 `[first − 1 : last]`·`[k + 1 : n]` 를 그대로 두면 이은 pretrain 의 `cpt.throughput` 이 빈 목록(steps_measured 0)이 되고 점검 ⑥ 결정 비용·⑦ 마스킹 비용이 null 이 됨(옛 엔진 목록에도 같은 결과 — 끝은 같은 걸음) (나) trace `logs/step_seconds.json` 은 이은 pretrain 이면 이번 run 걸음만(㉠ 전 61 → 후 12 — logs 는 정체 밖) (다) 「두 벌」에 cpt `forget.py` 도 넣어 지움 — 공용 정본과 `read_probe` 빼고 같은 본문이었고 판 차이는 `over` 뿐. sft 시험 `test_forget_copy_matches_cpt` 를 「cpt 사본 = sft 사본 = 정본 · cpt forget.py 없음 · 경계 2.0 = 넘지 않음」으로 바꿈 (라) LoRA 타입 검사의 문제 이름 — adapter/ 있음·없음·sha 불일치·열쇠·모양·설정 = `checkpoint.lora_adapter_shape`, 병합 가중치 다시 셈·`training.lora` 꼴·`method` 닫힌 값·init 못 찾음 = `checkpoint.lora_merged`, `training` ↔ 파라미터 = `cpt.lora_meta`(같은 결함이 두 이름에 함께 걸릴 수 있음 — 손잡이 `adapter_sha` 는 `cpt.lora_meta` + `checkpoint.lora_adapter_shape`) (마) 타입 검사 함수는 도구마다 한 벌(cpt·sft 같은 본문) — 공용 엔진 tr-6 을 내지 않음(C6 은 사본만 — §15.27 ⑤ 영향 줄).
- **sft §31.5 질문 2·3 의 cpt 몫**: 2 — 공용 판이 `forgetting_alarmed` 를 이미 `over` 로 바꿨으므로 C6 은 사본을 tr-5 로 맞춘 것뿐(코드 변경 없음, 문안 질문은 contract-designer 몫). 3 — `cpt.throughput` 의 범위는 **그대로 「이번 실행 걸음만」**(§15.22 ③ · 이은 pretrain = A…T): 바뀐 것은 엔진 목록 꼴뿐이라 (가) 로 맞춤 — 측정값 범위·칸 이름 불변, logs 의 걸음 시간 목록만 이번 run 몫이 됨.
- **골든 전후**(㉠ 2026-11-22, 기준 = `git archive HEAD`(84e516c) 의 tools·packages, 작업 = 이 회차 트리, 같은 fixture · CPU 작은 가짜 모델 · 한 장·분할 1 순위): 15 run(경로마다 train · stable · 이은 pretrain · 끊지 않은 pretrain · LoRA train · LoRA stable · LoRA 이은 pretrain, 그리고 preflight + probe) 산출 975 파일 — 상태(exit·오류) 같음, **가중치·adapter/·checkpoint.json·trace.jsonl·data_order.json·series.json·생성 설정·토크나이저 바이트 같음**(C1 판 2 경로 골든·C2 판 3 경로 골든 시험도 통과). 다른 것 = 예정된 차이뿐: manifest(소스 지문)·logs/run_context·measures(시간 칸과 `cpt.disk.free_bytes` — 시간 아닌 칸 차이는 그것뿐)·trace logs(resume·watch·step_seconds)·preflight report/plan 의 시간 칸 · `train_state` 의 `state/progress.json`(`step_seconds` 칸 없음 — `sig` 는 같은 칸이 소스 지문이 들어 바뀜)·`state/rng_rank0.pt`(파이썬 난수 시드) · 이은 run 4 역할의 `resolved_config.yaml`(`resume_from` content_id 한 줄) · 분할 `state/.metadata`(아래 발견). 이은 pretrain `cpt.throughput.steps_measured` 전후 11 = 11, preflight ⑥·⑦ 전후 모두 값 있음(timed_steps [15, 16]).
- **반복 결정성**(㉠): 같은 `stable` 을 두 번 → 한 장 `train_state` 전 파일 바이트·content_id 같음(`07a1bfcf…` — 골든 작업 run 과도 같음), 분할은 `state/.metadata` 만 다름. 음성 대조(엔진 시드에서 파이썬 `random` 을 뺀 트리 사본) → `rng_rank0.pt` 다름. preflight 거부 음성 대조(조건을 일부러 끔) → 시험 실패.
- **발견(보고 — 공용 엔진 몫)**: 분할 경로 `train_state` 의 DCP `state/.metadata` 에 torch 가 `storage_meta`(무작위 `save_id` UUID · 부분 산출 **절대 경로** `checkpoint_id`)를 pickle 로 넣음 → 분할 `stable` 의 `train_state` 는 실행마다 content_id 가 다르고 산출 안에 절대 경로가 남음(텍스트 검사 `cpt.no_absolute_paths` 는 pickle 을 보지 못함). 기존 동작(tr-3 에서도 같음 — 상태 사전·저장 자료 칸은 같음 ㉠). 선택지 (a) 공용 엔진 tr-6 에서 `dcp.save` 뒤 `storage_meta` 를 고정·제거 (b) 그대로(분할 이음은 같은 num_gpus 로만 — 바이트 같음 요구 없음) (c) 타입 검사가 `.metadata` 를 정체 밖으로. 추천 (a) — 재개 상태도 다른 산출처럼 결정적·경로 없음.
- **시험**(㉠ CPU · GPU 0): 새 `tests/test_cpt_c6.py` 빠른 6(사본 tr-5·두 벌 없음·손잡이 칸 · 경계 2.0 · `run_steps` · preflight probe 거부 · LoRA 타입 검사 공통 칸(cpt 꼴·sft 꼴·병합 평균·꼴 어긋남) · `cpt.lora_meta`) · 기존 시험 고침 넷: C3 import(`state` → 사본) · C5 import(`forget` → 사본) · C-lora 음성 손잡이 기대 이름(`no_scale` → `checkpoint.lora_merged` · `adapter_sha` → `checkpoint.lora_adapter_shape`)·주석 · sft S2 forget 대조 · sft S3 음성 손잡이 이름. 전체: cpt 182 통과·6 건너뜀(GPU·자산 표지 — 이전과 같음, 23분 52초) · sft 100 통과(21분 58초) · 계약 시험(packages/pmodel-testing 전체) 1,313 통과·19 건너뜀·3 실패 — 실패 셋(`test_fx3_later_stages_consumption_requirements_do_not_move_earlier_keys[ckpt·mix]`·`test_rights_status_screen_says_blocked_rights`)은 기준 커밋 84e516c 의 전체 사본에서도 같게 실패(이 회차와 무관 — 조율자 확인 요청) · 사본 검사(`vendor check --package train` — cpt·sft 모두 tr-5) 문제 0 · `toolspec --check` 두 도구 일치 · `pmodel status --json` 구현 전후(그림자 출력 루트 · 두 트리 사본) 단계 120 가운데 다른 단계 0.
- **데이터 검증**(data-engineer, 제품 코드 import 없는 독립 구현 ㉡ 그 보고): A 골든 전후 975 파일 가운데 다른 197 파일이 모두 예정된 범위(가중치류 차이 0 · rng 는 파이썬 random 상태만 다르고 torch 상태 같음 — 마지막 트리로 다시 돌린 골든도 같은 결과) · B 이은 run 넷 `steps_measured` 11 = 11, logs 걸음 시간 12(이번 run 50~61) · C 한 장 반복 바이트·content_id 같음, 분할은 `.metadata` 의 storage_meta 만, 음성 대조가 구분 · D LoRA 76 폴더 전수 재검(어댑터 sha·열쇠·모양·병합 허용 대비 최대 0.885·병합 평균·전체 학습 adapter/ 없음) 문제 0, 변조 사본 10종이 이름대로 잡힘. 남긴 지적: ① `progress.json` 의 `sig`(trace derivation_key:첫:끝)도 소스 지문으로 바뀜(위 골든 줄에 적음) ② `checkpoint.lora_merged` 는 계약대로 표본 층 셋만 다시 셈 — 이 fixture 의 대상 7 가운데 gate·up·o·q 를 오염시키면 통과(실모델은 약 250 가운데 3) → 계약 질문 ③ ⑦ 의 `loss` 칸은 처리량 손실(1 − 끔/켬)인데 학습 손실처럼 읽힘(ux 확인 요청) ④ 분할 `.metadata` 절대 경로(위 발견).
- **계약 질문(contract-designer 몫)**: ① `checkpoint.lora_merged` 표본 층 수 — 선택지 (a) 대상 층 전부 다시 셈(B·A 곱은 r × d 크기라 싸다) (b) 층 분포를 고르게 본 표본(층마다 하나 등) (c) 지금대로 셋. 추천 (a) — 실제로 놓치는 결함이 재현됐고 비용이 작음(사람 값이 아니라 검사 정의 — types.toml 주석·§15.26 (마)) ② 분할 `.metadata`(위 발견 (a)~(c)) ③ §15.27 ⑤ C6 ③ 문안 「`forgetting_alarmed` 를 고침」 — 공용 tr-5 가 이미 고쳐 C6 은 사본만 맞춤(sft §31.5 질문 2 와 같은 처리).
- **호환**: tool.toml `[compat]` 에 C6 줄(compatible_from = 1 · `contract_version` 3 그대로). 전체 학습 경로 바이트 그대로(위 골든) · 끝난 cpt 산출(`output/cpt` 의 `cpt-tiny`·`cpt-tiny-trace` — `train` 명령)은 `train_state`·LoRA 칸이 없어 닿지 않음.
- **v1 에서 가져온 것/버린 것**(D2-0054 — 다시 읽은 v1: `dsm/tools/train/run.py` — v1 의 사전학습·지시학습이 함께 쓰던 학습 모듈): 가져옴 — 두 학습 단계가 **한 학습 모듈**을 함께 씀(v1 `dsm/tools/train` → 이 판의 공용 엔진 사본 하나 — cpt 쪽 두 벌을 지움) · 시드가 파이썬 `random` 까지 덮음(v1 `TrainingArguments(seed=)` → HF `set_seed` 와 같은 범위, numpy 는 엔진이 쓰지 않아 뺌). 버림 — 중간 체크포인트를 HF `save_steps` 에 맡겨 재개 상태의 바이트 결정성·완료 표지를 따로 보지 않던 것 → 완료 표지 `progress.json` 에서 실행마다 다른 칸(걸음 시간)을 빼고 반복 실행 바이트 대조를 시험으로.

### 15.29 구현 기록 공용 엔진 tr-6(2026-11-22 — tool-builder · D2-0621 조율자 선택 ①②③ · 계약 본문은 ③ 한 구절만)

- **구현한 것**: ① **`checkpoint.lora_merged` 가 대상 층 전부를 다시 셈**(공용 `lora.merged_problems` — 표본 층 셋(이름순 첫·가운데·끝)이던 것) — 대상 층 = 어댑터 파일의 `lora_A` 열쇠 전부(열쇠 집합 = init 에서 고른 대상 × {A, B} 는 `checkpoint.lora_adapter_shape` 가 먼저 봄), 층마다 허용식은 §15.26 (마) 그대로. 파일은 한 번씩만 열고 층마다 텐서 넷(기반·병합·A·B)만 메모리에 둠. cpt `final`·`points`·`merged` 와 sft `final`·`point` 의 같은 본문(`checks.lora_type_problems`)이 이 함수를 부름 ② **분할 경로 `train_state` 의 DCP `state/.metadata` 고정**(공용 `state.dcp_writer`) — torch 기본 `FileSystemWriter` 와 같은 꼴(순위마다 파일 하나 · fsync · 스레드 하나)에 `storage_meta()` 만 None. 기본 쓰개가 넣던 무작위 `save_id`(UUID)와 부분 산출 `_tmp-` 디렉터리의 **절대 경로**가 빠져 같은 학습이면 분할 상태도 같은 바이트. 불러오기는 그 칸을 쓰지 않음(`FileSystemReader` 가 None 이면 빈 칸으로 채움 — tr-5 까지 쓴 상태도 그대로 읽힘) — 저장 뒤 pickle 을 고쳐 쓰는 방법 대신 쓰개를 바꿈(쓰는 순서·fsync·이름 바꾸기 규약을 건드리지 않음) ③ §15.27 ⑤ 표 C6 ③ 문안을 tr-5 실제(공용 `forgetting_alarmed` 가 이미 `forget.over` 사용 — C6 은 사본을 맞춘 것뿐)에 맞춤. 판: `packages/pmodel-train` **tr-6**(`vendor release`) → cpt·sft 사본 모두 tr-6(`vendor sync` · `vendor check` 문제 0).
- **설계 범위 안의 결정**(장부 기록 요청): (가) 문제 줄 = 어긋난 층 이름순 **앞 다섯**(`lora.MERGED_REPORT_MAX`) + 「그 밖 N 층도 다름(대상 층 M 가운데 K 층)」 한 줄 — 8B 는 대상 약 250 층이라 전부 적으면 status.json 이 수백 줄 · 층이 빠진 병합본은 「대상 층 N 개가 없음」 한 줄(앞 다섯 이름) (나) 표본 고르기 함수 `sample_targets` 를 지움(쓰는 곳이 이 검사뿐) (다) 분할 상태 고정은 쓰개 바꾸기 — 「저장 뒤 metadata 정규화」는 pickle 을 다시 써야 해 torch 판이 바뀌면 칸 꼴이 어긋날 수 있고, 같은 바이트를 바로 쓰는 쪽이 원자적 쓰기 규약(_tmp- → fsync → 이름 바꾸기)을 그대로 둠.
- **비용 어림(㉠ 2026-11-22 · CPU · Qwen3-8B 한 디코더 층 모양 — hidden 4096 · intermediate 12288 · kv 8×128 · r 256 · 대상 7 · 페이지 캐시 안)**: 한 층(대상 7) **1.4초(56 스레드) · 1.8초(8) · 4.7초(2)** → 36 층(대상 252) **약 52초 · 65초 · 170초**. 읽는 양 = 기반·병합본 bf16 각 약 13.3GB(대상 층 몫 — 층당 369MB) + 어댑터 1.37GB(층당 38MB) → 차가운 디스크면 1~2 GB/s 에서 15~30초 더함. 곧 **8B r256 체크포인트 하나당 약 1~3분**(표본 셋일 때 약 1초 — 3/252). cpt 는 지점·`final`·`merged` 마다, sft 는 `point`·`final` 마다 한 번 — 지점 수 × 1~3분이 학습 끝 검사에 더해짐(GPU 학습 시간 대비 작음). 메모리 = 가장 큰 층(12288×4096) fp32 텐서 몇 장 — 약 1.2GB.
- **골든 전후**(㉠, 기준 = `git archive HEAD`(159219e)의 tools·packages, 작업 = 이 회차 트리, 같은 fixture · CPU 작은 가짜 모델): **cpt** 15 run(C6 골든 그대로 — 한 장·분할 1 순위 × train · stable · 이은 pretrain · 끊지 않은 pretrain · LoRA train · LoRA stable · LoRA 이은 pretrain, 그리고 preflight + probe) 975 파일 — 상태 같음, **가중치·adapter/·checkpoint.json·trace.jsonl·data_order.json·series.json·rng·생성 설정·토크나이저 바이트 같음**, 다른 193 파일 = 예정된 차이뿐(manifest · logs(run_context·resume·watch·step_seconds) · measures 의 시간 칸과 `cpt.disk.free_bytes` · preflight report/plan 의 시간 칸 · 이은 run 의 `resolved_config.yaml`(`resume_from` content_id) · `train_state` 의 `progress.json` `sig`(소스 지문) · 분할 `state/.metadata` 둘). **sft** 8 run(전체 train · LoRA train · train-part 조각 1 전체·LoRA 한 장 · 전체 분할 2 순위 · 기반 출발 전체·LoRA train · preflight) 220 파일 — 상태 같음, 가중치·adapter/·checkpoint.json·trace·data_order·rng 같음, 다른 71 파일 = 같은 종류(시간·logs·manifest·`progress.json` `sig`·분할 `.metadata` 하나). 분할 `.metadata` 셋(cpt 전체·LoRA · sft 전체)은 **`storage_meta` 만 다름**(기준 = 절대 경로 + UUID, 작업 = None) — `state_dict_metadata`·`storage_data`·`planner_data` 같음. LoRA run 모두(cpt 6 · sft 3) 대상 층 전부 다시 셈에서 통과(표본 셋에서 통과하던 산출이 더 엄한 검사도 통과).
- **반복 결정성**(㉠): 같은 `stable` 을 두 번(다른 출력 뿌리) → `train_state` 의 `state/` 전 파일 바이트·**content_id 같음** — 한 장(`cf19fe3e…`)·**분할 1 순위(`02e9db38…`)** 모두(골든 작업 run 과도 같은 content_id). 다른 파일은 manifest 의 `created` 시각·measures 시간·run_context 뿐. 음성 대조 — 기준 트리(tr-5)로 같은 반복: 한 장은 같고 **분할은 `state/.metadata` 가 달라 content_id 다름**(`e0292de4…` ≠ `7f2c3ed0…`).
- **음성 대조**(㉠): ① 대상 14 층(두 층 × 일곱 잎)을 **하나씩** 오염(+0.25) — tr-6 은 14/14 를 그 층 이름 한 줄로 잡음, **tr-5 사본(기준 트리)으로 같은 탐침은 3/14**(표본 셋 밖 11 층 모두 놓침 — data-engineer 재현과 같은 결함) · 일곱 층 오염 = 다섯 줄 + 「그 밖 2 층」 · 층 하나 뺀 병합본 = 「없음」 한 줄 ② 분할 상태(FSDP2 · gloo 1 순위)를 두 뿌리에 저장 — tr-6 = 전 파일 바이트 같음 · `.metadata` 에 경로 조각 없음 · 다시 불러온 가중치·옵티마이저 상태 같음, **tr-5 사본 = `.metadata` 다름 · 경로 조각 있음**(torch 기본 쓰개 두 번 저장도 같은 결과 — 시험이 차이를 잼).
- **데이터 검증**(data-engineer, 제품 코드 import 없는 독립 구현 ㉡ 그 보고): A 골든 전후 — 상태 같음, 가중치·adapter/·checkpoint.json·trace·data_order·series·rng 차이 0, 다른 파일은 모두 예정 범위(시간·logs·manifest·이은 run 의 resume_from·progress.json sig·분할 .metadata) · B 분할 `.metadata` — 작업 storage_meta None·경로 조각 0, 상태 사전·저장 자료·planner_data 기준과 같음, 반복 4 쌍(cpt 한 장·분할 · sft 분할 전체·LoRA) content_id·state/ 바이트 같음, 기준 코드 반복은 분할 3 쌍이 갈림 · C LoRA 산출 27(cpt 24 · sft 3) 대상 층 전부 다시 셈 위반 0(허용 대비 최대 0.948 — sft LoRA 지점, 배율 2.0), 한 층씩 오염 21 사례를 독립 구현·tr-6 공용 함수 모두 21/21 잡음, 기준 사본은 표본 셋 안 5 만(밖 16 놓침), 허용 약 1.6 배 경계 오염도 잡음, 오탐 0 · D 문제 줄 읽을 만함. 남긴 지적: ① 병합본의 **대상 밖 텐서**(임베딩 등) 오염은 tr-5·tr-6 모두 이 검사가 보지 않음(범위가 대상 층) — 별도 검사 여부는 계약 질문 ② derivation_key·by-key 이름이 소스 지문으로 바뀌는 것(content_id 같은 산출도) — 지난 회차들과 같은 기존 동작, ux 설명 확인 요청 ③ 최대 비율 0.948 은 허용식 여유가 작음(가짜 모델 — 실모델은 GPU 회차에서 잼).
- **시험**(㉠ CPU · GPU 0): 새 `tests/test_cpt_tr6.py` 셋(사본 tr-6 = 정본 바이트(lora·state) · 대상 층 전부 다시 셈 + 오염 층 하나씩 · 분할 상태 두 번 저장 바이트 같음 + 불러오기 + 음성 대조 — 보조 `tests/tr6_probe.py`, train-hf 하위 프로세스) · 판 고정 시험 둘 고침(cpt C6 `tr-5` → `tr-6` · sft S3 같은 줄). 전체: cpt 185 통과·6 건너뜀(GPU·자산 표지 — 이전과 같음, 24분 21초) · sft 100 통과(22분 10초) · 계약 시험(packages/pmodel-testing 전체) 1,313 통과·19 건너뜀·3 실패 — 실패 셋은 C6 회차와 같은 기존 실패(`test_fx3_…[ckpt·mix]`·`test_rights_status_screen_says_blocked_rights` — 기준 커밋에서도 실패, 이 회차와 무관) · `vendor check --package train` 문제 0 · ruff 바꾼 파일 통과.
- **호환**: tool.toml `[compat]` 에 tr-6 줄(compatible_from = 1 · `contract_version` 3 그대로). 전체 학습 경로 바이트 그대로(위 골든) · 끝난 cpt 산출(`output/cpt` 의 `cpt-tiny`·`cpt-tiny-trace` — `train` 명령)은 `train_state`·LoRA 칸이 없어 닿지 않음. `pmodel status --json` 구현 전후(그림자 출력 루트 · 기준 트리와 작업 트리 사본) **단계 120 가운데 다른 단계 0**(낡음 35 = 35 — 모두 이 회차와 무관한 기존 낡음), `pmodel show --json cpt/cpt-tiny`·`cpt/cpt-tiny-trace` 전후 바이트 같음.
- **계약 문안 갱신 요청(contract-designer 몫 — 이 회차는 고치지 않음)**: 검사 정의가 「표본 층 셋」에서 「대상 층 전부」로 바뀌어 아래 문안이 구현보다 좁음 — types.toml `checkpoint_native` 의 `checkpoint.lora_merged` 주석(「표본 층 셋(대상 층 이름순 첫·가운데·끝)」) · 이 문서 §15.24 ⑨(「표본 층 셋에서」) · §15.27 ①(「표본 층 셋」)(§15.26 (마)는 그때의 구현 기록이라 그대로 둠) · sft.md §10 6(「표본 층 셋을 init + 배율 · B · A 로 다시 셈」) · §11 ⑧ 줄(「표본 층 다시 셈」). 뜻만 넓어짐(더 엄함) — 이름·requires 목록 그대로.
- **v1 에서 가져온 것/버린 것**(D2-0054 — 다시 읽은 v1 `dsm/tools/train/run.py`): v1 학습 모듈은 LoRA 가 없었고(병합본 검사 없음) 중간 체크포인트를 HF `save_steps`·`save_total_limit` 에 맡겨 재개 상태 바이트를 따로 보지 않았음 — 가져올 동작·골든 없음. 버림 — 재개 상태를 라이브러리 기본 저장 꼴 그대로 두던 것 → 실행마다 달라지는 칸(무작위 식별자·절대 경로)을 쓰지 않는 쓰개 + 두 번 저장 바이트 대조 시험.

### 15.30 학습 도구 감사 고침(2026-11-22 — tool-builder · 감사 `docs/reviews/2026-11-22_training-tools-audit.md` TT1·TT3·TT4, D2-0611·D2-0624 — ①②③ 은 계약 문안, 나머지는 구현 기록)

**① LoRA 어댑터 가중치 감쇠 0**(TT1 — D2-0611 조율자 선택): LoRA 경로(`training_method = lora`)의 AdamW 는 어댑터 A·B 에 **weight_decay 0**(β·ε·기울기 자르기는 `OPT_V1` 그대로). 전체 학습 경로는 `OPT_V1` 의 0.1 그대로. 까닭 = 사람 사전 파일럿(HF 기본값 0)과 2×2 의 LoRA 갈래를 견줄 수 있게 · sft LoRA(`SFT_OPT_V1` 0)와 같은 값. 본문 자리 §15.24 ④(줄 더함)·§15.26 (바)(처분 표시).

**② 실행 열쇠 밖 값과 출발 점검**(TT3 — sft.md §30 원칙 ⓐ 「실행 열쇠 밖 설정이 측정값·산출 바이트를 바꾸지 않음」에 맞춤)

| 값 | 처분 | 까닭 |
|---|---|---|
| `gpu_peak_tflops`(봉우리 연산 성능) | **cache_ignore → 실행 열쇠 안**. `preflight` 만 받고(그대로) 기본 null 이면 params 해시에서 빠짐(`ADDED_PARAMS_OMIT_IF_DEFAULT`) — 학습 명령·끝난 run 의 정체 불변 | 점검 ⑥ MFU 측정값(`cpt.throughput.mfu`·report.json)과 학습 관문 `edges.preflight_mfu`(D2-0563 ⑧ Gemma 비교 조건)가 이 값에 기댐 — 관문이 꼭 필요하므로 원시 측정만 남기는 쪽이 아니라 값을 열쇠 안으로. 장비 값을 고치면 출발 점검을 다시 돈다(카드 사양 확정 때 한 번 — 드문 일) |
| `resume_every_tokens`(재개 간격) | **cache_ignore 그대로** · 출발 점검 산출에서 이 값에 기대는 칸 — plan.json·measure `cpt.plan` 의 `resume_every_tokens`·`device_time`(저장 수·평가·저장 몫·예상 시간), ⑥ 의 `disk`(재개 상태 유무가 드는 디스크 어림·여유) — 을 **`logs/plan_device_time.json`** 으로 옮김(측정값·plan.json 밖) | 학습 명령에서는 간격만 바꿔 다시 돌지 않아야 함(재개는 운용 값). 파생 계획은 logs — 사람이 보는 예상 시간은 그 파일에 그대로 |

- 남은 것(계약 질문 — 이번에 고치지 않음): 학습 명령의 measure `cpt.disk.estimate_bytes` 도 `resume_every_tokens` 유무(재개 상태 저장 여부)를 반영한다. 같은 칸의 `free_bytes` 가 장비 상태라 원래 실행마다 다른 사전 검사 기록이지만, 원칙 ⓐ 를 글자대로 읽으면 이 칸도 logs 로 옮길 대상 — 선택지 (a) 그대로(사전 검사 기록은 측정값 예외로 적음) (b) `cpt.disk` 를 logs 로(measure 이름 하나 뺌) (c) 추정은 재개 상태를 늘 넣어 셈(값 뜻 바뀜). 추천 (a) — 학습 바이트와 무관한 환경 기록(sft 는 디스크 어림을 측정값에 싣지 않고 사전 검사 판정에만 씀 — 고르면 (b) 가 sft 와 같은 꼴).

**③ 「표본 층 셋」 → 「대상 층 전부」 · 대상 밖 텐서**(TT4 — D2-0623 의 남은 계약 문안): `checkpoint.lora_merged` = 지점·`final` 마다 **대상 층 전부**의 병합 가중치 = init + (alpha ÷ r) · B · A(허용식 §15.26 (마)) **그리고 대상 밖 텐서(임베딩·출력 머리·정규화·대상 밖 선형 — 동결) = init 을 병합본 자료형으로 바꾼 값과 바이트 같음**(init 에 없는 텐서도 문제). 동결 텐서라 학습이 바꿀 수 없으므로 다르면 내보내기·병합의 오염 — 값싸고 결정적. 같은 postcheck 안에서(새 검사 이름 없음). 공용 엔진 tr-7. 본문 자리 §15.24 ⑨·§15.27 ① · types.toml `checkpoint_native` 주석 · tool.toml 두 곳(cpt·sft).

- **구현한 것**: `engines/hf.py` 상수 `LORA_WEIGHT_DECAY = 0.0`·함수 `weight_decay_for(lspec)`(한 장·분할 엔진이 같은 함수) · `checks.CACHE_IGNORE` 에서 `gpu_peak_tflops` 를 빼고 `params.ADDED_PARAMS_OMIT_IF_DEFAULT` 에 더함(tool.toml `cache_ignore` 같은 목록) · `preflight.py` 의 `PLAN_LOG_KEYS`(plan.json 에서 떼어 `logs/plan_device_time.json` 에 — `{scope, resume_every_tokens, device_time, disk}`) · 공용 엔진 `packages/pmodel-train` **tr-7**(`lora.merged_problems` 에 대상 밖 텐서 대조 — 문제 줄 = 어긋난 텐서 이름순 앞 5 + 나머지 수, init 에 없는 텐서 한 줄) · cpt·sft 사본 tr-7(`vendor release --package train` → `vendor sync` 둘 → `vendor check` 11건 문제 0 ㉠).
- **설계 범위 안의 결정**(장부 기록 요청): (가) 봉우리 연산 성능은 정체 안(관문 때문) · 재개 간격은 정체 밖 그대로 + 파생 계획 칸 logs (나) 대상 밖 텐서 대조 = 병합본 쪽 열쇠만(init 에만 있는 열쇠 — 묶인 출력 머리 등 — 는 보지 않음: 파일 꼴 검사 `checkpoint.files_present` 몫) · 비교 = init 을 병합본 자료형으로 바꾼 값과 `torch.equal`(init 이 fp32 여도 내보내기는 bf16) (다) 학습 명령의 `cpt.disk` 는 그대로(위 남은 것).
- **시험**(㉠ 2026-11-22, CPU·작은 가짜 모델, GPU 0): 새 `test_weight_decay_lora_zero_full_unchanged`(상수) · `test_cpu_lora_state_optimizer_weight_decay_zero[single·fsdp]`(LoRA `stable` 재개 상태의 옵티마이저 param_groups weight_decay = 0 — 한 장 `optim.pt`·분할 DCP) · `test_lora_module_unit` 에 대상 밖 음성 대조(병합본 임베딩만 +0.25 → 「대상 밖 텐서 model.embed_tokens.weight 가 init 과 다름」 한 줄, 대상 층 줄 없음). 고친 시험: cache_ignore 목록 둘(`test_cpt`·`test_cpt_fsdp`) · 점검 정체 칸(`test_cpt_c4` — `gpu_peak_tflops` 가 정체 안) · 계획 칸 자리(`test_cpt_c4`·`test_cpt_c5` — logs 파일에서 읽음) · 판 고정 줄 둘(`tr-6` → `tr-7`).
- **음성 대조**(㉠): 같은 대상 밖 오염 탐침을 **기준 트리(tr-6) 사본**으로 돌리면 못 잡음(`outside_caught` 거짓 · 정상 병합본 통과는 둘 다 같음).
- **호환**(㉠ 같은 fixture 골든 — 기준 커밋 b7ef927 트리 대 작업 트리, CPU): 전체 학습 경로(train·stable·pretrain·이은 pretrain × 한 장·분할) 데이터 파일 430/430 바이트 같음 — 차이는 메타(logs·manifest·measures·resolved_config 의 `params_hash_excludes` 한 줄·progress.json 의 sig)뿐 · LoRA 갈래는 가중치·어댑터·trace·옵티마이저 상태가 감쇠 0 으로 예정대로 바뀜 · 점검은 plan.json·report.json·measures 가 바뀌고 logs 파일이 새로 생김. tool.toml `[compat]` 에 줄(compatible_from = 1 · `contract_version` 3 그대로) — 끝난 cpt 산출은 `train` 명령 둘(전체 학습 — LoRA·점검 산출 없음 ㉠). `pmodel status --json` 전후(그림자 출력 루트) 단계 120 · 다른 단계 0. 시험 cpt 188 통과·6 건너뜀, sft 100 통과.
- **데이터 검증**(data-engineer, 제품 코드 import 없는 독립 구현 ㉡ 그 보고): 6 항 통과 — 전체 경로 430/430 · LoRA 재개 상태 weight_decay 작업 0.0 / 기준 0.1(한 장 optim.pt·분할 DCP), 전체 학습 상태 0.1 둘 다 · 병합본 26곳 대상 밖 텐서 156 개 init 과 같음·대상 층 182 개 모두 다름 · 임베딩·`model.norm`·`layers.0.input_layernorm` 오염을 작업 트리는 그 이름으로 잡고 기준 트리는 놓침 · 점검 plan.json = measure, 재개 칸·disk 는 logs 에만, 점검 resolved_config params 에 `gpu_peak_tflops` 듦·학습 명령엔 없음 · sft 97/97 같음.
- **v1 에서 가져온 것/버린 것**: §15.29 와 같음(v1 학습 모듈엔 LoRA·출발 점검이 없었음 — 가져올 동작 없음).

### 15.31 배선 기록 CP-w(2026-11-22 — contract-designer · 4B 계획 `docs/design/qwen3-4b-current-server.md` §10 W7·W8·W9·W14 · 레시피·설정·흐름·레시피 시험만, 도구 코드·tool.toml 불변 — 이 절이 §15.10·§15.24 ⑪ 의 「배선 회차가 정함」 자리를 채움)

**① 단계**(흐름 `research` uses 에 모두 · 출발 = `model-ckpt.<base_model.primary>@gate_passed` · 망각 문항 = A0-w `forgetting_probe` base run 산출 `forgetting-probe.<primary>@v1`(판 고정 — §15.15) · 산출 이름 끝 `-qwen3-4b`)

| 단계(run) | 명령 | 학습 자료 · 점검 입력 | 갈래 값(config) |
|---|---|---|---|
| `cpt_preflight_main` | `preflight` | 본 blend · (probe — ⑤b) | 본 일정 `cpt.training.schedule` · 점검 설정 셋 |
| `cpt_lr_probe`(`lr_probe_1`~`3`) | `train` | 본 blend · `cpt-preflight-main-qwen3-4b@approved` | 일정 `cpt.training.arms.lr_probe_schedule` · 정점 `cpt.training.arms.lr_probe_<n>.lr_peak` |
| `cpt_preflight_pilot` | `preflight` | 시범 blend · (probe) | 본 일정 |
| `cpt_preflight_pilot_lora` | `preflight` | 시범 blend · (probe) | `…arms.lora_seed_1_schedule` · `cpt.lora_arm.{training_method, adapter}` · 한 장 |
| `cpt_pilot_full_s1_stable` | `stable` | 시범 · 점검 pilot | 본 일정 · `cpt.training.lr_peak` · 경보 둘 |
| `cpt_pilot_full_s1_floor`(`zero`·`hundredth`·`tenth`) | `pretrain` + `resume_from` = stable `train_state@approved` | 시범 · 점검 pilot | stable 과 같음 + `…arms.floor_<x>.decay_floor` · 병합 |
| `cpt_pilot_full_s2` | `pretrain` | 시범 · 점검 pilot | `…arms.full_seed_2_schedule` · `cpt.decay_floor` |
| `cpt_pilot_lora`(`s1`·`s2`) | `pretrain` | 시범 · 점검 pilot-lora | `…arms.lora_seed_<k>_schedule` · `cpt.lora_arm.lr_peak` · `cpt.decay_floor` · 한 장 |
| `cpt_main` | `pretrain` | 본 · 점검 main | 본 일정 · `cpt.training.lr_peak` · `cpt.decay_floor` |

공통 실음: 장비 `gpus`·`gpu_memory_gb`·`headroom_share` ← `compute.*`(§14.3) · 전체 학습 `num_gpus` ← `compute.gpus`(FSDP2 두 장 — §14.4) · `activation_checkpointing`·`fused_loss` ← `cpt.training.memory.*` · `doc_mask` · `seq_start_bos` · `resume_every_tokens` · (stable·pretrain·점검) `checkpoints` · (pretrain·점검) `merge`·`merge_k` · (점검) `preflight_check` ← `cpt.training.preflight` · `early_window_tolerance` ← `mix.share_tolerance.share_abs` · `gpu_peak_tflops` ← `compute.gpu_peak_bf16_tflops`(실행 열쇠 안 — §15.30 ②) · (stable·pretrain) `forgetting_alarm`·`domain_alarm` ← `cpt.training.*`(인정 = `config.local.yaml` 의 `acknowledged_until_tokens` — cache_ignore).

**② 설계 범위 안의 결정**(장부 기록 요청)

- (가) **갈래 덮어쓰기 자리 = `cpt.training.arms`**(§15.10 의 처음 문안 「`experiments.arm_params.lr_probe_<n>`·`floor_<x>`」를 바꿈): mix 의 `experiments.arm_params` 는 「혼합 파라미터 덮어쓰기 — `arm_changes` 요인 안이어야 함」 제한이 붙은 자리라(mix.md §19.3 ⑤) 갈래가 아닌 탐침(학습률·바닥)을 섞으면 뜻이 흐려지고, 값의 정본(`cpt.lr_peak_candidates`·`cpt.training.schedule`·`cpt.lora_arm`)과 같은 파일(config/cpt.yaml)에 두어야 고칠 때 함께 보인다. `cpt.training` 은 cf1 에 덩이로 선언돼 새 잎 선언이 필요 없다. 사본 = 탐침 일정 1 · 탐침 점 3 · 바닥 3 · 둘째 시드 일정 1 · LoRA 일정 2(시드 둘) — 정본과 같은지 레시피 시험 `test_recipe_cpt_wiring.p_arms_copies` 가 묶음(다르면 실패).
- (나) **학습률 탐침 = 한 단계 안 run 셋**(계획 §2 W8 의 「점마다 단계」를 바꿈): 세 점은 입력이 같아 막힘도 같고, `pmodel run cpt_lr_probe` 한 번으로 셋을 차례로·`--run lr_probe_<n>` 으로 하나씩. 바닥 탐침(run 셋)·LoRA(run 둘)도 같은 이유.
- (다) **본 자료 점검을 학습률 탐침 앞으로**: §15.10 대로 탐침은 본 자료(승인된 본 blend)·본 자료의 승인된 점검을 받는다 → `cpt_preflight_main` 이 W8 앞에 돎(계획 §4 표는 본 크기 점검을 본 CPT 줄에 넣었음 — 같은 산출을 본 CPT 가 다시 받으므로 GPU 합은 그대로).
- (라) **LoRA = 한 장**(조율자 지시 — 계획 §3 「G1 실측 뒤 조율자가 고름」을 이번에 고름): LoRA 점검·run 둘은 `num_gpus` 를 싣지 않음(기본 1 — 해시 밖). 시드 둘을 `CUDA_VISIBLE_DEVICES=0/1` 로 동시에. 장 수는 점검 대조 칸이라 두 장으로 바꾸면 점검부터 다시.
- (마) **둘째 시드 값 = 1**(첫 시드 `cpt.training.schedule.seed` 0 과 다르기만 하면 됨). LoRA 시드는 전체와 짝(s1 = 0 · s2 = 1 — 같은 시퀀스 순서, §15.24 ③).
- (바) **일정 유지 끝 상태는 승인 뒤 이어 받음**(`train_state@approved`): 바닥 탐침 셋(감쇠 구간 셋 ≈ 시범의 60%)을 돌리기 전에 사람이 앞부분 평가 지점·경보를 한 번 봄. 판 고정이 아니라 승인 별칭인 까닭 = stable 은 한 번만 돌고(같은 열쇠면 캐시) 같은 이름 자기 입력 고리가 없음.
- (사) **망각 문항 = 판 고정 `@v<N>`**(A0-w eval.md §32 ⑦): 아직 산출이 없어 `@v1` 을 적음. 표본(`--limit` — 파일럿 먼저 규칙)을 먼저 돌리면 표본이 v1 이 되고 표본 입력은 학습이 `input_is_sample` 로 거부하므로, 전체 probe 를 승인한 뒤 그 판 번호로 참조 11 곳을 한꺼번에 고침(레시피 머리 주석 · 레시피 시험이 11 곳이 같은지 봄 · 그때까지 돈 cpt run 이 없어 낡음 없음).
- (아) **점검에도 probe**(선택 입력): 점검 ⑤b 를 학습 전에 한 번 보게. 학습 run 은 그대로 첫 걸음 전에 다시 함.

**③ 막힘**(㉠ `pmodel status --json` — 이 회차 뒤, 새 단계 9 모두 「막힘」 · 기존 468 항목 상태·이유 차이 0): 화면의 첫 미해결 참조 = 본/시범 blend 승인(KCI 문답 승인 11-23~ · Q2-236 차단 목록) — 그 뒤에 4B 기반 반입(`model-ckpt.qwen3-4b-base@gate_passed` — W1 영수증 승인 대기)·`forgetting-probe` 판 없음이 함께 막음. 재료가 다 와도 실행에서 사람 값 둘이 막음(설계대로 — D2-0563 ③④): 정점 학습률 `cpt.training.lr_peak` = null → stable·바닥·둘째 시드·본 CPT 가 `param_value_missing`(점검·탐침·LoRA 는 기다리지 않음 — LoRA 정점은 `cpt.lora_arm.lr_peak`), 바닥 `cpt.decay_floor` = probe → 둘째 시드·LoRA·본 CPT 가 `param_value_missing`.

**④ 남은 것(다음 회차)**: 바닥을 고른 뒤 시범 첫 시드의 「모델」은 고른 바닥 run 의 `merged`(감쇠 구간 k 평균 — D2-0563) — 그 산출을 받는 지시학습 배선은 S5 가 사람 선택 뒤 이름으로 잇는다(레시피는 입력을 설정으로 고르지 못함). 학습률 탐침·바닥 탐침·시범 사전학습 산출의 개발 평가 단계는 EV-w.

**⑤ 영향받는 도구**: 없음(코드·tool.toml 불변). 레시피 시험 `packages/pmodel-testing/tests/test_recipe_cpt_wiring.py`(test-engineer 검토 요청).

### 15.32 계약 정리 — 초반 평가 지점 · 되새김 확정 규칙의 영어 조항 · 개발 기출 경보 재료 299(사람 결정 D2-0671 ③④ · D2-0664, 2026-11-24 — contract-designer · 설정·레시피·문서만, 도구 코드·tool.toml 불변)

> 근거: 장부 **D2-0671**(1차 Gemma 결과 교훈 — ③ 되새김 0 시범에서 영어(MMLU-Pro) 하락 > 5%p 면 영어 포함 되새김 5% · ④ 시범 초반 평가 지점을 촘촘히, 본 학습 길이는 곡선으로) · **D2-0664**(개발 기출 = `suite-tune-v0` 299 만 · `suite-tune-pool-v0` 505 는 최종 평가로). 이 절이 §15.7(평가 지점)·§15.8a(재료 804)·§15.10 과 겹치면 이김.

**① 초반 평가 지점(D2-0671 ④)** — 값 `cpt.training.checkpoints.eval_points_tokens`: `[25M, 50M, 100M, 250M]` → **`[10M, 20M, 40M, 80M, 160M, 320M]`**(0.1·0.2·0.4·0.8·1.6·3.2억 — 두 배 간격), `eval_every_tokens_after` 5억 그대로. 시범 한 벌(약 6.2억 ㉡ 설계 `docs/design/qwen3-4b-current-server.md` §4 — 정본은 승인된 시범 blend)의 지점 = 0.1·0.2·0.4·0.8·1.6·3.2·5.0억 + 감쇠 시작(A − 1 끝) + 끝 + 병합 지점(§15.7 — 겹치면 하나). 지점마다 학습 중 probe 채점(일반 망각 넷 + 개발 기출 `domain_watch`)이 measure `cpt.forgetting_watch`·`cpt.domain_watch` 에 남으므로 **그 두 measure 의 지점 줄이 곧 학습 곡선**(별도 eval run 없음 — 지점 산출 `points` 는 evaluate 가 받지 않음, eval.md §33). 본 CPT 도 같은 덩이를 받음 — 앞부분 촘촘 + 5억 간격이라 본 학습 길이를 곡선으로 정하는 재료가 같은 꼴로 남음.
- 도구 쪽 제약 ㉠(`tools/cpt/src/pmodel_cpt/params.py` — 1 이상·엄격히 오름차순): 만족. 지점 = 「그 위치를 처음 넘는 걸음 끝」(걸음 524,288 토큰 — 0.1억 지점 = 20걸음째 끝, 약 1,049만 토큰).
- 디스크: 시범 run 하나의 내보내기 지점이 옛 꼴보다 **2 더**(목록 4 → 6) → 4B bf16 약 8GB × 2 ≈ 16GB 더(precheck `env.disk_free` 가 어림에 넣음 — 장비 쪽은 출발 전 점검 ⑥).
- **경보 판정 지점이 앞당겨짐**(`after_tokens` 값은 그대로 — D2-0563 ⑤·D2-0579 [4] 의 값): 망각 경보(0.1B 이후) 첫 판정 지점 0.25B → **0.16B** · 개발 기출 경보(0.3B 이후, 연속 둘) 판정 지점 0.32B·0.5B → **가장 이른 경보 1.0B → 0.5B**. 판정 지점이 늘어 경보가 더 자주 판정됨(여러 번 보기) — 개발 기출 경보는 연속 두 지점 규칙이 일시 하락을 거름(§15.8a 그대로).
- 실행 열쇠: `checkpoints` 는 실행 열쇠 안 — 읽는 run = 출발 전 점검 셋(`cpt_preflight_main`·`_pilot`·`_pilot_lora`) · `cpt_pilot_full_s1_stable` · 바닥 탐침 셋 · `cpt_pilot_full_s2` · `cpt_pilot_lora` 둘 · `cpt_main`. ㉠ 2026-11-24 `output/cpt/` = `cpt-tiny`·`cpt-tiny-trace` 뿐(4B run 산출 0) → 낡는 산출 0.

**② 되새김 확정 규칙 — 영어 조항(D2-0671 ③)** — 사람이 값 `cpt.replay_ratio` 를 정하는 규칙(기계가 값을 바꾸지 않음 — D2-0420·D2-0048). D2-0603 ① · Q2-222(D2-0597 (가))·Q2-229(D2-0608 (가)) 의 규칙에 한 줄을 더한 전문:
1. 재료 = 시범 2×2 의 (1)(전체 CPT · 되새김 0)의 일반 능력 하락(망각 감시 평균 — `experiments.selection.forgetting_max_pp` 5%p 와 같은 재기, 기준 = 같은 하네스의 학습 전).
2. 일반 평균 하락 ≤ 5%p **이고** 영어 하락 ≤ 5%p → **0**(확인된 값).
3. **〔D2-0671 ③〕 영어 하락 > 5%p**(일반 평균은 5%p 안이어도) → **0.05**, 영어 채널을 뺄 수 없음(지금 채널 비율 `replay.channel_ratio` 그대로 — 영어 몫 25%, 코드 채널 빈 몫은 `replay.empty_channel` 대로 총량을 줄임). 영어 하락 = 같은 결과 가운데 **MMLU-Pro 망각 감시 묶음(법 밖 — 경보 평균에 넣는 몫, §15.8)** 의 학습 전 대비 하락(1차: 영어 되새김 0 → 영어 −10.9%p ㉡ D2-0671).
4. 일반 평균 하락 > 5%p → 0.05·0.10 가운데 대리 탐침(1.7B — `cpt.replay_ratio_probe` 주석)에서 일반 능력이 덜 떨어지는 쪽(D2-0608 Q2-229 (가)). 둘 다 영어 채널을 포함하므로 3 이 함께 걸려도 따로 할 일 없음.
5. 학습 중 망각 경보(§15.8 — 2%p, 멈추고 사람 확인)가 안전장치 — 그대로.
- 값 자리: config `cpt.replay_ratio` 주석(규칙 전문)·설계 `docs/design/two-lines-post-training.md` §7.1. 새 키 없음(영어 문턱은 같은 5%p — `experiments.selection.forgetting_max_pp` 를 함께 씀; 따로 두면 두 값이 갈라질 수 있음).

**③ 개발 기출 경보 재료 = 299(D2-0664)** — §15.8a 의 「804」 → **`suite-tune-v0` 299 문항**. 레시피 `forgetting_probe` 두 run 의 `dev` = `suite-tune-v0` 하나(㉠ 산출 없음 — 낡음 0). 통계 규칙(짝지은 차의 묶음 bootstrap 구간 상한 < 0, 연속 둘)은 그대로 — 문항이 줄어 구간이 넓어지므로(한 모델 정확도 95% 반폭 약 ±5.6%p ㉡ D2-0664 — 짝 차이는 그보다 좁음) 같은 규칙이 덜 민감해질 뿐 오경보는 늘지 않음. `suite-tune-pool-v0` 505 는 학습 중에 읽지 않는다(최종 평가 몫 — eval.md §38).

**④ 영향받는 도구**: 없음(코드·tool.toml 불변 — 값·레시피·문서). 레시피 시험 `test_recipe_cpt_wiring.py` 는 그대로 통과해야 함(덩이째 읽기라 run 배선 불변).

### 15.33 판 4 문안 — 닫힌 책 문답의 학습 순서 `sha256-doc-phase-after-1`(사람 결정 D2-0672, 계약 문안 2026-11-24 · contract-designer — 구현 회차 C-cb 대기)

> 규칙 전문(blend 쪽 문서 나누기와 이 도구의 순서 규칙·검사·measure)은 **`docs/tools/mix.md` §38**(§38.3 이 이 도구 몫) — 두 도구가 한 규칙을 읽게 한 곳에 둠. 이 절은 cpt 쪽 판·명령·오류·호환만.

- **왜 이 도구인가**: blend 의 bin 순서는 학습 순서가 아니고(§15.3 ① — 구간 안 문서를 `sha256("order:<seed>:…")` 로 다시 섞음, 둘째 시드 갈래가 바로 이 순서 시드), 「문답은 자기 원문을 본 뒤에만」(D2-0672)은 학습 순서의 조건이므로 순서를 정하는 이 도구가 지킨다.
- **명령**: `stable`·`pretrain`·`train`(학습률 탐침 — 앞부분 열)·`preflight`(계획 plan.json 의 순서) — binidx 를 받는 모든 명령. 받는 binidx 의 `blend.json.closed_book.rule = "cb-1"` 일 때만 새 규칙, 아니면 `sha256-doc-phase-1` 그대로.
- **§15.3 ① 의 고침**: 「구간마다 열쇠를 sha256 오름차순으로 놓고」 → 닫힌 책 binidx 면 **문답 문서만 자기 첫 원문 뒤로 옮긴 순서**(mix.md §38.3 ②~⑥). 원문 문서의 순서는 바뀌지 않음.
- **검사·measure·오류**: 학습 전 검사 `data.closed_book_after_source`(먼저 나온 문답 문서 0 — 순서를 정하는 즉시, GPU 첫 걸음 전) · 같은 이름의 사후 재셈 · measure `cpt.closed_book_order`(거리 분포 — 문턱 없음) · 구간 조건을 어긴 자료 `input_invalid`(recovery: 「학습 자료(blend)의 문답 문서 <n> 개가 자기 원문 문서와 같은 구간이나 앞 구간에 없습니다. 이 학습 자료는 순서 규칙을 지킬 수 없으니 blend 를 다시 내고 승인합니다 — 자료 쪽 결함(mix.md §38.5 ②)」).
- **판·호환**: `contract_version` +1(판 4 — 구현 회차 C-cb). `[compat]`: 닫힌 책 표지 없는 binidx 의 순서·산출 바이트는 판 3 과 같음(증거 시험 C-cb3). 실행 열쇠: 새 파라미터 없음(규칙 선택은 입력 binidx 의 칸) — 도구 판만 바뀜. ㉠ 2026-11-24 4B cpt 산출 0 → 낡음 0.
- **출발 전 점검 ③ 과의 관계**: 구간 앞부분일수록 문답 문서가 덜 놓임(본 원문이 적음). 점검 ③ 의 앞 1% 창 대조는 되새김 몫만이라 걸리지 않음 — 창의 문답 몫은 점검표에 보고만 한 줄(C-cb 가 더함).
- **영향**: 학습 곡선의 앞부분(초반 평가 지점 §15.32 ① — 0.1·0.2억)은 문답 비중이 구간 평균보다 낮은 자리 — 곡선을 읽을 때 `cpt.closed_book_order` 와 함께 봄(보고 문구는 verdict 몫).

### 15.34 구현 기록 C-cb(2026-11-24 — tool-builder · 계약 본문은 바꾸지 않음)

- **구현한 것**(§15.33 · mix.md §38.3): ① 순서 규칙 `sha256-doc-phase-after-1` — `binidx._phase_entries`(흘려 읽기·줄 목록 두 길이 한 함수) → `_after_order`. 받는 binidx 의 `blend.json.closed_book.rule = "cb-1"` 일 때만(`closed_book_rule` — 칸 없음·null 이면 옛 `sha256-doc-phase-1` 그대로, 모르는 규칙·모르는 `order_rule`·구간 없는 binidx 에 칸이 있으면 거부). 문답 문서 = docs 줄 `closed_book: true`(칸 없으면 원문), 「자기 원문」 = 같은 `doc_id`. 원문 문서는 움직이지 않음 ② 명령 넷 모두(`train`·`stable`·`pretrain` = `assemble_phased_file`, `preflight` = 같은 함수 + 점검 ③ 의 `early_window`) — 구간 있는 학습 자료의 모든 순서 길(`assemble_phased`·`_ordered_lengths`·`index_doc_starts`·`phase_seq_counts`)이 같은 함수를 씀 ③ precheck **`inputs.closed_book_source`**(구간 조건 — 시드와 무관, `input_invalid` · 메시지는 §15.33 의 회복 문구 그대로) ④ 학습 전 검사 **`data.closed_book_after_source`**(`checks.closed_book_gate` — 순서를 정한 즉시·엔진 첫 걸음 전, 옮김 규칙과 따로 처음부터 훑어 「아직 원문이 안 나온 문답」을 셈 → 0 이 아니면 `postcheck_failed`) · 같은 이름의 사후 재셈(`closed_book_recount_problems` — trace 는 `data_order.json`, report 는 `cpt.preflight.steps.run` + 입력 docs 줄·`.idx` 길이만 읽어 규칙 순서의 order_sha256·먼저 나온 문답 0·구간별 옮긴 수·measure 를 다시 셈) ⑤ measure **`cpt.closed_book_order`**(닫힌 책 아니면 null) ⑥ `data_order.json` `order_rule`·`phases[].moved`(닫힌 책만 — 옛 규칙은 칸 없음) ⑦ 점검 ③ 의 `early_window.qa_share`(닫힌 책만 — 보고, 판정 밖) ⑧ 시험 손잡이 `PMODEL_CPT_BREAK=cb_no_move`(옮기지 않음 — 학습 전 검사 음성 대조) ⑨ 판 올림 `contract_version` 3 → **4** · tool.toml `check_prefixes = ["data"]`(계약 이름 그대로의 검사 이름) · `[compat]` 판 4 줄(compatible_from = 1 유지).
- **설계 범위 안의 결정**(장부 기록 요청): (가) 옮김 열쇠 r_f + 0.5 + (N − 1 − r_f) × U 를 **정수로 정확히**(× 2 × 2^256) 셈 — 부동소수 반올림이 동점·순서를 바꾸지 않게(시험 오라클은 분수로 따로 셈) (나) 바탕 순서와 옮긴 문답을 합칠 때 옮기지 않은 문서는 열쇠 2r × 2^256 — 열쇠가 같으면 바탕 digest 로 가름(§38.3 ④) (다) precheck 이름 `inputs.closed_book_source`(계약이 이름을 정하지 않음) — 학습 전 검사(도구 결함, 끝 코드 1)와 자료 결함(끝 코드 2)을 이름으로도 가름 (라) 거리의 자리 = **원 열 좌표**(구간별 규칙 순서로 이은 원 열을 main 다음 anneal 로 이음 — 시퀀스 첫 BOS 접두·구간 끝 버림 전, §38.3 ⑥ 「문서 시작 자리로 셈」과 같은 뜻) · 셈 대상 = 이 run 이 학습한 앞부분(구간별로 걸음 1…steps_run 이 덮은 원 열 앞) 안에서 시작하는 문답 문서 — `train`(앞부분)·`preflight`(앞 n 걸음)·`stable`(main)·`pretrain`(1…T)이 같은 정의 · `moved` 도 같은 범위(`data_order.json phases[].moved` 는 구간 전체) (마) 분위 = 가장 가까운 순위(정렬 값의 ⌈p × n⌉ 번째) · 문답 0 이면 분위 칸 null(0 이 아님) · 그룹 = docs 줄 `group` (바) 점검 ③ 다시 셈(`blend_recount`)의 반복 수에서 문답 문서를 뺌 — 같은 `doc_id` 라도 원문 등장이 아님(§38.2 ⑤ · 진행 중 MX-cb 의 사후 검사와 같은 셈) (사) `preflight` 의 사후 검사에 입력 binidx 경로를 넘김(부분 산출 자리에서 입력을 못 찾던 것 — report 사후 검사가 처음으로 입력을 읽게 되어 생긴 배선).
- **골든 전후**(㉠ 2026-11-24, 기준 = `git archive HEAD`(2958fbd)의 tools·packages, 작업 = 이 회차 트리, 같은 fixture — C6 골든 스크립트 그대로 · CPU 작은 가짜 모델 · 한 장·분할 1 순위): 15 run(경로마다 train · stable · 이은 pretrain · 끊지 않은 pretrain · LoRA train · LoRA stable · LoRA 이은 pretrain, 그리고 preflight + probe) 산출 976 파일 — 상태 같음, **가중치·adapter/·checkpoint.json·trace.jsonl·data_order.json·series.json·state 텐서·생성 설정·토크나이저 바이트 같음**. 다른 265 파일 = 예정된 차이뿐: manifest(판·소스 지문)·logs·measures(시간 칸 + 새 칸 `cpt.closed_book_order: null` 45 산출)·`resolved_config.yaml`(`contract_version` 3 → 4 한 줄, 이은 run 4 역할은 그로 바뀐 `resume_from` content_id 줄 더)·`train_state` 의 `state/progress.json`(`sig` 의 소스 지문)·preflight report 의 시간 칸(점검 ③ `early_window` 칸 그대로 — `qa_share` 없음). C1 판 2 경로·C2 판 3 경로 골든 시험도 통과(아래 시험).
- **닫힌 책 결정성**(㉠ — 닫힌 책 fixture: main 120·anneal 30 문서, 문답 = main 넷째마다·anneal 여덟째마다 둘(원 문서가 main·anneal), 원문 두 등장 섞음): train·stable × 한 장·분할을 두 번 → 모든 역할 content_id 같음, measures 차이는 시간·디스크 칸뿐. data_order `order_rule = sha256-doc-phase-after-1` · `phases[].moved` main 7·anneal 3 · measure 문답 train 35(옮김 10)·stable 28(옮김 7 — main 만 학습) · 먼저 나온 문답 0.
- **데이터 검증**(data-engineer — 제품 코드 import 없는 독립 구현, 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/ccb/de/` ㉡ 그 보고): ① 닫힌 책 run 8 trace 의 order_sha256·`phases[].moved`·먼저 나온 문답 0·원문 113 건 순서 = 옛 규칙 · measure 24 파일 값까지 일치(분위는 가장 가까운 순위에서만 맞음 — 반올림 방식이면 stable 에서 어긋남) · a/b 바이트(가중치·trace·data_order·series·state) 같음 ② 골든 976 파일 디스크에서 다시 해시 — 학습 결과류 646 가운데 다른 것은 `progress.json` `sig` 넷뿐, 나머지 차이도 예정된 칸 ③ 진짜 MX-cb 켬 자료(문답 28 — main 23·anneal 5) 시드 0·1 먼저 나온 문답 0(규칙 없으면 3·9) ④ 음성 대조 여섯(문답 하나를 원문 앞으로·원문 맞바꿈·시드 틀림·원문 줄 지움·원문을 뒤 구간에만·옛 순서로 measure)을 모두 잡음. 남긴 지적: (ㄱ) measure `moved`(학습한 앞부분)와 `data_order.json phases[].moved`(구간 전체)가 같은 이름에 범위가 다름 — 위 (라)에 적음, 이름 구분은 계약 질문 ① (ㄴ) 학습 전 검사가 돌았는지는 산출에 남지 않음(시험이 손잡이 `cb_no_move` 로 봄).
- **진짜 생산자 산출 대조**(㉠ — 진행 중 MX-cb 작업 공간의 mix 사본을 임시 저장소 사본에 넣고 그 시험 재료 `World` 로 blend 켬/끔을 돌림, 진짜 mix 코드): 끔 → `closed_book` null·옛 규칙·measure null. 켬 → 경계 검사 문제 0 · 구간 조건 문제 0 · 줄 789(문답 28) · 점검 ③ 다시 셈 통과 · 시드 0/1 옮김 main 3/9 · 먼저 나온 문답 0 · 거리 p50 75,557/43,375 토큰. MX-cb 가 확정되면 test-engineer 가 그 골든으로 다시 대조(C-cb5).
- **시험**(㉠ CPU · GPU 0): 새 `tests/test_cpt_ccb.py` 7(규칙 고르기·옛 순서 그대로 · 순서 조건과 분수 독립 오라클(시드 둘) · 원문 순서 = 옛 순서 · 흘려 쓴 열 = 메모리 열 · 손잡이 `cb_no_move` → 학습 전 검사 `postcheck_failed` · 구간 조건 위반 → precheck `inputs.closed_book_source` `input_invalid` · 거리 measure 손 계산 · CPU 종단: train 전 경로·단독 재검사·`phases[].moved` 변조 사본 음성 대조·손잡이 run 은 끝 코드 1·산출 없음·위반 자료 끝 코드 2·preflight `qa_share`·단독 재검사) · 기존 시험 고침: 판 숫자 고정 두 줄(C1·fsdp 3 → 4) · C4 재료 함수 `make_blend_binidx` 에 `blend_extra`·`row_fn`(기본 None — 그대로). 전체: cpt 195 통과·6 건너뜀(GPU·자산 표지, 25분) · 계약 시험(packages/pmodel-testing 전체 1,425 — 한 번에 90분 시간 상한에 걸려 둘로 나눠 돎: 앞 약 860 실패 0, 나머지 728 통과·18 건너뜀·2 실패) — 실패 둘(`test_p1_screen_te.py` 의 `test_ux2_…`·`test_ux3_…`)은 진짜 레시피로 `pmodel next`·`status` 를 부르는 시험의 300초 시간 초과(같은 때 다른 status 셋과 실제 run 셋이 돌던 부하 — 이 회차 status 한 번이 약 1시간), cpt 와 무관한 시간 초과로 봄(조율자 확인 요청) · `toolspec --check` 일치 · ruff 통과.
- **status**(㉠ `pmodel status --json` — 그림자 출력 루트, 구현 전 = 이 회차 시작 때 워크트리 사본 · 후 = 이 회차 트리 사본): 단계 208 가운데 다른 단계 0.
- **호환**: 닫힌 책 표지 없는 binidx 는 순서·학습·가중치·trace·checkpoint.json·data_order·series 바이트가 판 3 과 같음(위 골든) — 판 올림으로 manifest 판·소스 지문·measures 에 null 한 칸(`cpt.closed_book_order`)만 다름. 끝난 cpt 산출 = tiny 넷(train 명령 — 닫힌 책 binidx 없음 ㉠ 2026-11-24 `output/cpt`) — compatible_from = 1 유지.
- **v1 에서 가져온 것/버린 것**(D2-0054 — 다시 읽은 v1: `dsm/pipeline/stages/s09_pretrain/run.py`·`stage.yaml`): 가져옴 — 없음(v1 은 문서 순서를 학습 엔진의 무작위 섞기에 맡겼고 문답·원문 선후 조건이 없음 — 문답은 원문 뒤 같은 시퀀스, mix.md §38.10). 버림 — 순서를 엔진에 맡기는 꼴(이 판은 순서를 도구가 정하고 학습 전에 검사함).
- **계약 질문(contract-designer 몫)**: ① measure `cpt.closed_book_order.moved` 와 `data_order.json phases[].moved` 의 범위가 다름 — 선택지 (a) measure 칸 이름을 `moved_in_trained` 로 (b) 그대로 두고 §38.3 ⑧ 에 범위를 적음 (c) measure 도 구간 전체로. 추천 (b) — 계약 모양을 바꾸지 않고 뜻만 밝힘 ② 분위 정의(가장 가까운 순위)를 §38.3 ⑧ 에 적을지.
- **보고(조율자·mix 몫)**: ① blend 점검표 `mix.adequacy.required_tokens.domain_text` 에 문답 문서의 접두·EOS(토큰 − 문답 토큰)가 들어감 — 진행 중 MX-cb 의 셈과 이 도구의 다시 셈이 같은 식(Σ(tokens − qa_tokens))이라 대조는 통과하나, 「도메인 원문」 이름과 뜻이 조금 다름(mix 계약 문안 확인 요청 — 칸 이름·뜻만, 수 차이는 `mix.closed_book.extra_tokens`) ② 배선(`blend_main`·`blend_pilot` 의 `closed_book_qa`)은 contract-designer 몫 — 이 회차는 cpt 쪽 읽기만.

### 15.35 배선 기록 — Gemma-4-12B LoRA 탐색(사람 결정 D2-0710 ① · 2026-11-27 contract-designer — 레시피·설정만, 도구 코드·tool.toml 불변)

- 단계·값·막힘의 정본 = 설계 `docs/design/qwen3-4b-current-server.md` §14. 이 도구 쪽: `cpt_preflight_gemma_lora`·`cpt_pilot_lora_gemma`(run `base` · `it` — `it` 은 `enabled_by: experiments.gemma_lora.it_start` false).
- **§15.5 의 순서 공백**: 접두 있는 학습 자료(Gemma)는 `seq_start_bos` 가 null 이면 **점검(preflight)부터** `param_value_missing`(`params.values_present` 가 명령을 가리지 않음 ㉠ `checks.py`) — 「점검 ⑧ 이 재고 그 뒤 적음」이 그대로는 안 됨. 배선은 잠정 값(`cpt.gemma_lora.seq_start_bos = doc_prefix`)으로 점검을 돌리고 ⑧ 추천이 다르면 값을 고쳐 점검을 다시(대조 칸). 계약 문장을 「점검은 잠정 값으로 돌고 ⑧ 이 확정을 추천」으로 고칠지는 다음 계약 회차.
- **지시 판 init 의 BOS**: 지시 판 반입은 `bos.prefix_ids = []`(후처리기에 BOS 없음 — 채팅 틀만 `<bos>`) → `edges.bos_prefix` 는 BOS 없는 섞기와 짝지어 통과하지만 BOS 없는 순전파가 무너짐(반입 손실 비율 1.510 ㉠). 점검 ①(첫 걸음 손실 = init 의 같은 글 손실)은 둘 다 무너진 값이라 잡지 못함 — 그래서 스위치로 끔(설계 §14.3 ①, Q2-241). **〔2026-11-28 D2-0716 ② — Q2-241 (가)〕** ckpt 봉인 예외 2(ckpt.md §14.8)로 지시 판 반입의 접두가 채팅 틀 머리의 `<bos>` → `[2]`, 지시 판 섞기도 같은 두 단계 규칙(mix.md §15.8)으로 `[2]` 가 됨(다시 반입·다시 섞기 뒤). **cpt 계약·코드는 변화 없음** — `edges.bos_prefix`·`binidx.bos_prefixed`·`seq_start_bos`·`INHERITED_KEYS` 는 기록된 값만 읽음. 바뀌는 사실 하나: 접두가 생기므로 지시 출발 run 도 `params.values_present` 가 `seq_start_bos` 값을 요구(값은 config — 이 절 밖).
- 영향받는 도구: 없음(이 회차). 열린 코드 안건은 설계 §14.3.

### 15.36 구현 기록 CPT-fused(2026-11-28 — tool-builder · D2-0769 ① · 계약 본문은 바꾸지 않음)

- **무엇을**: 융합 손실을 받는 구조(§15.20 ③ 의 `FUSED_LOSS_MODEL_TYPES`)에 `gemma4_unified_text` 를 더함 — ckpt 가 google/gemma-4-12b(최상위 `gemma4_unified`)에서 떼어 낸 글자 모델(`Gemma4UnifiedForCausalLM`)의 `config.json` 최상위 model_type. 이 값이 목록에 없어 `cpt_preflight_gemma_lora` base 시도 1 이 precheck `param_value_not_implemented` 로 멈췄음.
- **머리 경로 대조**(㉡ transformers 5.19 `models/gemma4_unified/modeling_gemma4_unified.py` · `models/gemma4/modeling_gemma4.py`): `Gemma4UnifiedForCausalLM.forward` = 몸통(`Gemma4UnifiedTextModel` — 마지막 층 뒤 `self.norm`) 의 `last_hidden_state` → `lm_head` → `final_logit_softcapping` 나누기·tanh·곱하기 → `loss_function`. `Gemma4ForCausalLM` 과 같은 순서·같은 연산이고, 로짓 배율 같은 다른 머리 처리 없음. 소프트캡 값은 글자 설정이 가짐(`get_text_config()` 가 자기 자신) — `softcap_of` 가 그대로 읽음. **차이 없음 → 융합 손실 코드 불변**(목록만 넓힘).
- **동일성 시험**(§15.6 ① — CPU·fp32·작은 무작위 모델, `tests/c2_driver.py` 의 `gemma4_unified_text` 꼴: 전역 층 키=값 공유·전역 머리 폭 16·전역 KV 머리 1·미끄럼 창 16 < 시퀀스 40·마지막 층 전역·소프트캡 3.0 — 실제 12b `text_config` 의 갈래를 작게 따름) ㉠: 묶음 머리 켬 — 손실 상대 6.6e-8 · 기울기 상대 1.1e-7, 끔 — 손실 0 · 기울기 2.7e-7(문턱 1e-5). 음성 대조(소프트캡 빼먹은 사본) — 손실 상대 0.709 · 기울기 상대 0.933 으로 잡힘. 활성값 재계산 켬/끔 차 0(층 재계산 실제로 걸림), 문서 경계 마스킹 — 앞 문서를 바꿔도 뒤 문서 손실 차 0 · 따로 계산한 손실과 차 0 · 자기 점검 통과. 실제 가중치 확인(§15.6 ②)은 점검 ①(preflight)이 대상 장비에서 함 — 이 회차는 8장이 모두 쓰이고 있어 GPU 시험 없음.
- precheck 문구는 목록에서 만들어지므로 따로 고치지 않음(「구현: qwen3, gemma4, gemma4_text, gemma4_unified_text — …」). 공용 학습 엔진 사본(`packages/pmodel-train` · `tools/cpt/src/pmodel_cpt/_vendor/pmodel_train`)의 같은 목록은 이 회차 범위 밖이라 그대로(sft 쪽에서 쓰려면 사본 동기화가 따로 필요).
- 실행 키: `source_digest`(`tools/cpt/src`)가 바뀌어 cpt 모든 run 의 실행 키가 바뀌지만, `[compat] compatible_from = 1` 이라 코드 판만 다른 끝난 run 은 「끝남(호환)」으로 남고 낡음이 되지 않음(spine `runner._compat_why`).
- 시험(㉠ 2026-11-28, `-m "not gpu and not network"`): cpt 시험 193 통과 · 7 건너뜀 · 9 실패 — 실패 9(바이트 골든 둘 `test_cpu_legacy_path_bytes_equal_v2_code_golden`·`test_cpu_v3_path_bytes_equal_c1_code_golden` 과 `test_cpt_c5.py` 일곱 — `cpt_fx.ref` 의 `read_manifest` 가 None)는 이 회차 전 HEAD(babc919) 사본에서도 똑같이 실패해 이 변경과 무관(서버 이전 뒤 환경 — 별도 안건). 빠른 묶음 150 통과 · `toolspec --check` 일치.

### 15.37 구현 기록 — 점검 ⑤b 불일치 진단(2026-11-28 — tool-builder · D2-0770 · 코드·계약 본문은 바꾸지 않음)

- **계기**: `cpt_preflight_gemma_lora` base 시도 2(분할 8장 · bf16 · LoRA · 융합 손실 끔)가 ⑤b 에서 멈춤 — 일반 능력 감시 정답 판정 일치율 0.9386 · 개발 기출 감시 0.9515(< 0.99), 경보 평균 차 −0.31%p · 개발 기출 차 0.33%p(> 0.2%p). 회복 문구의 두 질문(「망각 문항이 이 init 으로 만들어졌는지, 두 도구의 배치 구성이 같은지」)에 대한 답: **둘 다 그렇다 — 원인은 계산 자료형(bf16)뿐**.
- **재현**(㉠ GPU 한 장 · 실제 가중치 · probe 의 묶음 2개 = 4,096 줄(일반 능력 3,041 · 개발 기출 1,055, 전체 49,293 줄) · 이 도구의 채점 코드 `Watcher._score` 를 그대로 부름 · 숫자만 기록, 산출 `work/gemma-repro/tmp/CPT-fused/r5b/`): probe 프롬프트 첫 토큰이 모두 BOS(2) 한 번 = init `bos.prefix_ids [2]`(두 번 붙은 줄 0), 보기 이어쓰기는 모두 한 토큰, init 저장 가중치 666 텐서 모두 bf16.

| 갈래 | 일치율(일반 · 개발) | 경보 평균 차 | 개발 기출 차 | 보기 우도 차 중앙값 · 99% |
|---|---|---|---|---|
| A fp32 가중치 · autocast 끔(eval 과 같은 자료형) | 1.0 · 1.0 | 0.00%p | 0.00%p | 0 · 0(비트 같음) |
| B fp32 가중치 · autocast bf16(한 장 경로) | 0.9428 · 0.9526 | −0.54%p | 1.42%p | 0.038 · 0.151 |
| C bf16 가중치(분할 경로 FSDP `param_dtype=bf16` 과 같은 산술) | 0.9378 · 0.9498 | −0.46%p | 0.85%p | 0.041 · 0.177 |
| D = C 의 몸통 + 머리(lm_head·소프트캡)만 fp32 | 0.9747 · 0.9810 | −0.03%p | 0.19%p | 0.015 · 0.138 |
| E = B 의 몸통 + 머리만 fp32 | 0.9836 · 0.9886 | 0.32%p | 0.19%p | 0.010 · 0.084 |

- **읽는 법**: A 가 기준 점수와 비트까지 같으므로 문항 순서·묶음 구성·오른쪽 채움·BOS·정답 자리(한 칸 밀림 없음)·소프트캡 경로는 eval 과 같다. C 는 실제 8장 결과(0.9386 · 0.9515)를 한 장에서 거의 그대로 재현 — 분할·LoRA(B = 0 이라 더하는 값 0)·장 수는 원인이 아님. 뒤집힌 줄의 기준 쪽 1·2 위 우도 간격은 중앙값 0.037(C) — 근접 동점이 bf16 오차로 갈림. 그 가운데 큰 몫은 **bf16 로짓 반올림**(소프트캡 30 의 로짓 값 16~32 구간에서 bf16 간격 0.125 — 보기 문자 우도 차가 그 간격에 양자화)이고, 머리만 fp32 로 돌리면 불일치가 6% → 2.4%(D)로 줄지만 몸통 bf16 오차가 남아 0.99 에는 못 미침.
- **고치지 않은 까닭**: 지시(코드 원인이면 고침 · 수치 오차뿐이면 계약 질문)에 따라 — 이 도구의 계산은 정의대로이고 어긋남은 bf16 자료형에서 온다. 머리 fp32(D)는 코드로 할 수 있으나 그것만으로 문턱을 넘지 못해 문턱·자료형 결정이 먼저.
- **계약 질문(설계자 몫)**: 「일치율 ≥ 0.99 · 평균 차 ≤ 0.2%p」는 bf16 채점에서 이 모델(Gemma-4-12B, 소프트캡 30)로는 달성되지 않는다(가중치 bf16 그대로 0.94, 머리 fp32 0.976~0.984). 선택지 — (가) 채점을 fp32 로(eval 과 같은 자료형 → 일치 1.0 기대; 비용 ㉠ 한 장 4,096 줄 fp32 1,588초 vs bf16 182초 — 약 8.7배, 전체 49,293 줄을 8장에서 지점마다 약 40분 vs 5분, 분할 경로는 FSDP 혼합 정밀 밖 별도 fp32 순전파가 필요) · (나) 머리만 fp32(코드 소폭) + 일치율 문턱을 bf16 실측에 맞춰 낮춤(D 기준 0.97 안팎 — 평균 차 문턱 0.2%p 는 D 에서 경계) · (다) 자료형 그대로 두고 ⑤b 를 「같은 도구 bf16 채점끼리의 재현」으로 바꾸고 eval 대조는 평균 차만(평균 차도 C 에서 −0.46%p·0.85%p 라 문턱 재설정 필요). 경보 자체(기준점·지점 모두 이 도구 bf16 채점)는 같은 자료형끼리의 비교라 이 어긋남이 그대로 들어가지 않음.

### 15.38 계약 정정 — 점검 ⑤b 의 채점 자료형과 문턱(2026-11-28 — contract-designer 회차 PT5-fix · D2-0770 · D2-0773 ② · 이 절이 §15.8 · §15.9 ⑤b 와 겹치면 이김 — 계약 문안, 구현 회차 대기)

> 근거: 진단 §15.37(실제 가중치 · probe 4,096 줄) · 숫자 `work/gemma-repro/tmp/CPT-fused/r5b/analysis_{ABC,ED}.json`(㉡) · 같은 폴더 `lps*.json` 을 내가 다시 센 뒤집힘 균형 · 간격 분포 · 음성 대조(㉠ — 숫자만, 문항 글 안 읽음). 수치 ㉠ 내가 잰 것 · ㉡ 원문에서 읽은 것.

**① 목적 다시 적기.** ⑤b 가 막는 것은 1차 실패 「평가 조건 불일치」(설계 `docs/design/qwen3-4b-current-server.md` §16.1 위험 4 · 5 — 학습 중 감시 채점이 최종 평가 채점과 다른 계산인 줄 모르고 곡선을 믿은 일)다. 그 「다른 계산」은 구조의 차이(렌더 · BOS · 정답 자리 · 한 칸 밀림 · 채움 · 배치 구성 · 소프트캡 · init 짝)이고, 구조가 같다는 것은 **eval 과 같은 자료형에서 완전 일치**로 증명된다(§15.37 A — fp32 에서 비트까지 같음). 다른 자료형(bf16)에서는 완전 일치가 정의상 나오지 않고(근접 동점 줄이 반올림으로 갈림), 「체계적 차이 없음」도 표본 잡음 때문에 판정 재료로 약하다(③). 그래서 목적을 둘로 나눈다 — **평가 조건 일치는 eval 자료형에서 한 번 완전 일치로**((ⅰ)), **학습 경로(bf16)는 같은 코드의 자료형 갈래이므로 큰 결함만 거른다**((ⅱ)). 경보는 이 run 이 같은 경로로 잰 기준점 대 지점의 차라 자료형 차이의 치우침이 들지 않는다(§15.8).

**② 네 길 비교.** 시간 기준 ㉠: 한 장 4,096 줄 fp32 1,587.7초 · bf16 181.0초 · 머리 fp32 186.2초 ㉡(analysis) → 전체 49,293 줄을 8장에서(묶음 25개 = 2,048 줄 24개 + 141 줄 1개, 순위마다 묶음 셋) fp32 **약 40분** · bf16 **약 4.5분**. 시범 사전학습(6.8억 한 바퀴)의 채점 횟수 = 0 지점 + 지점 11(목록 6 · 5억 1 · 감쇠 시작 직전 1 · 병합 3(끝 포함) — `series.point_steps` 규칙 · `cpt.merge_k` 3) = **12**. 학습 시간 11.8~16.3시간 ㉡(설계 §16.3).

| 길 | 더해지는 시간(이 실험) | 방어력 | 구현 변경 | 낡음 |
|---|---|---|---|---|
| (가) 모든 채점 fp32 | 12 × 약 35.5분 ≈ **7.1시간**(학습의 +44~60%) + SFT 의 probe run 마다 지점 수 × 35분 | 가장 높음 — 지점 값 = eval 값, 경보 잡음 0 | **큼** — 지점 가중치는 학습 중 분할 모델이라 init 처럼 따로 올릴 수 없어 FSDP 혼합 정밀 밖 fp32 순전파 길이 필요 | 없음 |
| (나) 머리만 fp32 + 문턱 0.97 · 평균 차 다시 정함 | 0 | **약함** — ⓐ 0.97 은 한 모델 · 4,096 줄 실측에 맞춘 값이라 근접 동점 비율이 다른 모델·판으로 옮길 근거 없음 ⓑ 개발 기출 평균 차는 뒤집힘 잡음만으로 표준편차 약 0.40%p(머리 fp32 뒤집힘 1.9% × 1,196 줄 → √23 ≈ 4.8 줄 ㉠)라 0.2%p 문턱은 정상 run 도 자주 떨어지고, 넉넉히 올리면 경보 문턱 2%p 에 가까운 결함도 지남 ⓒ 잡음과 결함을 한 수에 섞어 평가 조건 일치를 증명하지 못함 | 작음 | 없음 |
| (다) 같은 도구 bf16 재현 + eval 과는 평균 차 · 순위 상관 | 0~4.5분 | **가장 약함** — bf16 끼리 재현은 결정성만 증명 · 평균 차는 (나)ⓑ 와 같은 잡음 · 「체계적 차이 없음」을 뒤집힘 균형으로 재면 bf16 갈래 B 의 개발 기출이 z = 2.79(맞음→틀림 7 · 틀림→맞음 22 ㉠)로 1% 수준에서 떨어짐 · 순위 상관은 일부 줄 결함에 둔함 | 작음 | 없음 |
| **(라) 혼합 — 추천** | **약 40분 한 번**(점검에서 — 학습 run 은 같은 probe · init 이면 건너뜀) ≈ 학습의 +4~6% | 평가 조건 일치를 **원래 문턱 그대로** eval 자료형에서 증명(실측 1.0 · 0) · 학습 경로는 (ⅱ) 가 큰 결함을 거름(⑤ 음성 대조) · 경보는 같은 자료형 차 · 머리 fp32 로 경보 잡음(뒤집힘)이 약 6% → 1.6~2.5% | 중간(④) | 없음(⑦) |

추천 = (라). 까닭 한 줄: 「eval 과 같은 계산」을 증명하는 유일한 길은 같은 자료형의 완전 일치이고 그것은 init 에서 한 번이면 되며, 지점마다 fp32 로 재는 (가)는 7시간을 들여 경보 판정(같은 자료형 차)에 보태는 것이 거의 없다.

**③ bf16 에서 평균 차 · 뒤집힘 균형을 판정에 쓰지 않는 까닭**(㉠ `lps*.json` 에서 셈 — 부분마다 뒤집힌 줄 · 맞음→틀림/틀림→맞음 · 균형 z · 기준 간격 ≥ 0.5 nat 에서 뒤집힘):

| 갈래 | 일반 능력 감시(3,041 줄) | 개발 기출 감시(1,055 줄) |
|---|---|---|
| B fp32 가중치 · autocast bf16 | 174(5.7%) · 44/29 · z −1.76 · 0 | 50(4.7%) · 7/22 · **z 2.79** · 1(최대 간격 0.537) |
| C bf16 가중치(분할 산술) | 189(6.2%) · 49/34 · z −1.65 · 0 | 53(5.0%) · 11/20 · z 1.62 · 0 |
| D = C + 머리 fp32 | 77(2.5%) · 21/22 · z 0.15 · 0 | 20(1.9%) · 5/7 · z 0.58 · 0 |
| E = B + 머리 fp32 | 50(1.6%) · 8/18 · z 1.96 · 0 | 12(1.1%) · 2/4 · z 0.82 · 0 |

- 뒤집힘은 모두 기준 간격이 작은 줄(최대 0.537 nat)에서만 일어나고 방향이 고르지 않을 수 있다(B 개발 기출 z 2.79). 평균 차는 뒤집힌 줄 수의 제곱근만큼 흔들리므로(개발 기출 1,196 줄에서 머리 fp32 라도 표준편차 약 0.4%p) 0.2%p 문턱은 잡음과 결함을 가르지 못한다. 그래서 (ⅱ) 는 평균 차 · 균형 · 뒤집힘 비율을 **보고만** 하고, 판정은 「뒤집힘이 간격 작은 줄에 갇혀 있는가」로 한다.

**④ 구현자 할 일**(tool-builder cpt + 공용 엔진 사본 · 시험은 test-engineer — 이 회차는 코드 없음):
1. **(ⅰ) eval 동형 채점 갈래** — init 을 학습 모델을 세우기 **전에** HF 로 따로 올려 채점하고 내려놓은 뒤 학습 모델을 세움(분할 학습 모델의 혼합 정밀 정책을 건드리지 않음). 자료형 · 장치 꼴 = `probe.json.batch.{dtype, device}`(지금 `float32` · `single` — 원천(eval)이 이미 적은 칸을 판정자로 씀; 이 도구가 모르는 값이면 `input_invalid`). 주의 구현(eval `engines/hf.py` 의 `ATTN_IMPLEMENTATION`) · fp32 행렬곱 정밀도(TF32 끔) · 결정성 설정을 eval 과 같게 — eval 사본 대조 시험(기존 `test_plan_rows_same_as_eval` 꼴). 분할 run 이면 **묶음(`chunk_lines`)을 통째로** 순위마다 나눔(묶음 안 배치 구성이 eval 과 같아야 비트가 같으므로 묶음을 쪼개지 않음). 메모리 ㉠: Gemma-4-12B fp32 통째 약 47.6GB(약 119억 ㉡ × 4바이트) — 학습 모델 · 옵티마이저 상태가 없을 때라 A100 80GB 에 들어감.
2. **(ⅱ) 학습 경로 채점에 머리 fp32** — 마지막 정규화 뒤 숨은 상태(bf16)를 보기 자리(`keep`)만 뽑아 fp32 로 올리고, 머리 가중치를 그 순간 fp32 온전한 텐서로 모아 로짓 · 소프트캡 · log_softmax 를 fp32 로 셈. **가능 여부 확인**: Gemma 는 머리가 입력 임베딩과 묶여 있어(`tie_word_embeddings = true` ㉠ init config.json) FSDP2 의 모듈별 정밀 정책으로 머리만 fp32 로 돌릴 수 없다(같은 매개변수가 임베딩 모듈에 있음) → **정책이 아니라 채점 갈래 안의 명시 계산**으로 함(eval 모드 · 기울기 없음이라 학습 상태 불변). 모은 머리는 어휘 262,144 × 3,840 → fp32 약 4.0GB ㉠ 한때. §15.37 D · E 가 바로 이 계산(한 장 실측). 소프트캡이 없는 모델(Qwen)은 소프트캡만 빠짐. 학습 손실 경로(융합 손실 포함)는 바꾸지 않음.
3. **판정 함수** — 공용 엔진 `forget.check_5b` 를 (ⅰ) · (ⅱ) 둘로(이름은 구현자). 지금 상수 `AGREE_MIN` 0.99 · `AVG_DIFF_MAX_PP` 0.2 · `TIE_EPS` 1e-6 은 (ⅰ) 에 그대로, 새 상수 셋은 ⑤. 사본 셋(`packages/pmodel-train` · `tools/cpt/src/pmodel_cpt/_vendor/pmodel_train` · `tools/sft/src/pmodel_sft/_vendor/pmodel_train`) 같이.
4. **보고 꼴** — measure `cpt.preflight.probe_vs_eval` 의 **지금 칸 이름 · 뜻 = (ⅰ)**(지금 시험의 0.99 · 0.2 대조가 그대로 맞게) + `dtype`(probe 가 적은 자료형) + `probe`(probe content_id — 학습 run 의 건너뜀 대조용) + 새 하위 칸 `train_path{dtype, by_part{<부분>: {lines, agree_share, flips, flips_big_gap, right_to_wrong, wrong_to_right}}, avg_diff_pp, domain_diff_pp, pass}`. report.json 의 `inputs{train, init}` 은 그대로(types.toml `cpt_preflight` · `preflight.shape` 가 두 키를 묶음 — probe id 는 measures 에). 사후 검사 `cpt.preflight_recompute` 가 두 판정을 기록한 수에서 다시 냄. tool.toml measures 주석 갱신.
5. **학습 run 의 (ⅰ) 건너뜀** — 받은 `preflight` report 의 (ⅰ) 이 통과이고 그 `probe` = 이 run 의 probe content_id 이면(init 은 `edges.preflight_same` 이 이미 대조) (ⅰ) 을 건너뛰고 logs 에 「점검 <content_id> 에서 함」. 아니면(점검이 probe 없이 돌았음 · 다른 probe) 0 지점에서 첫 걸음 전에 (ⅰ). (ⅱ) 는 언제나(경보 기준점과 같은 채점이라 더하는 시간 없음).
6. **학습 계획** — 점검 run 의 예상 장비 시간에 (ⅰ) 시간을 더함(학습 run 은 건너뜀 여부에 따라).
7. **오류 문구** — `check_5b_message` 를 둘로: (ⅰ) 「eval 과 같은 자료형으로 잰 값이 기준 점수와 다릅니다 — 망각 문항이 이 init 으로 만들어졌는지, 배치 구성 · 자료형이 같은지 확인합니다」 · (ⅱ) 「학습 경로 채점이 기준 간격이 큰 줄에서 갈립니다(자료형 잡음이 아님) — 분할 · 혼합 정밀 · LoRA 감쌈 경로의 채점 결함이라 도구 결함으로 보고합니다」. tool.toml `preflight_check_failed` 회복 문구는 「§15.9 표의 그 번호 행동」을 가리키므로 그대로.
8. **measures** `cpt.forgetting_watch` · `cpt.domain_watch` 에 `score_dtype`(예 「bf16 · 머리 fp32」 — 값 꼴은 구현자) 칸.
9. **sft** — 같은 공용 함수를 쓰는 sft 점검 ⑨ 와 걸음 0 대조도 같은 두 겹(`docs/tools/sft.md` ⑨ 행 〔2026-11-28〕). sft 채점(`probescore`)에도 머리 fp32 와 (ⅰ) 갈래.

**⑤ 계약 상수와 근거**(코드 상수 — config 아님: D2-0049 「세부 구현값은 config 에 두지 않음」, 지금 `AGREE_MIN` 과 같은 자리. ~~바꾸면 계약 판 올림~~ 〔2026-12-02 — §15.43 ③〕 조여서 통과하던 산출이 떨어지게 하는 변경만 판 올림 · 넓히는 변경은 판 안 정정):

| 상수(이름은 구현자) | 값 | 근거 ㉠ |
|---|---|---|
| (ⅰ) 일치율 · 평균 차 · 개발 기출 차 | 0.99 · 0.2%p · 0.2%p(그대로) | 같은 자료형의 합산 순서 차만 허용하는 원래 뜻 — 실측 1.0 · 0(§15.37 A) |
| (ⅱ) 부분별 일치율 하한 | **0.90** | bf16 네 갈래 최저 0.9378(C 일반) — 큰 결함(배치 어긋남 · 순전파 훅 빠짐 · 순위 모음 자리 어긋남)은 수십 % 로 떨어짐 |
| (ⅱ) 큰 간격 문턱 | **1.0 nat** | bf16 네 갈래에서 뒤집힌 줄의 기준 간격 최대 0.537 — 4,096 줄 표본이라 전체에서 꼬리가 길어질 몫을 넉넉히(약 2배) |
| (ⅱ) 큰 간격 뒤집힘 허용 | ~~**max(1 줄, 부분 줄의 0.1%)**~~ 〔2026-12-02 — §15.43 (가) 가 이김: **max(1 줄, 부분 줄의 2%)** — 다음 구현 회차에 (다) 비트 대조로 바뀜〕 | bf16 네 갈래 0. 음성 대조(C 에 일부러 결함): 정답 보기 로그 확률 −2 를 줄 5% → 일반 10 줄(0.33%) · 개발 3 줄(0.28%) = 잡힘 · 보기 한 칸 밀림 줄 2% → 11(0.36%) · 7(0.66%) = 잡힘 · 보기 0 에 고른 +0.3 치우침 → 0 · 0 = (ⅱ) 로는 못 잡음 — 작고 고른 치우침은 (ⅰ) 의 몫(같은 렌더 · 배치 코드를 지나므로) |

**⑥ 보고 꼴 정리** — ④-4 · ④-8. `forgetting_probe` 타입 · eval 계약은 불변(기준 점수의 자료형은 이미 `probe.json.batch.dtype` 에 있음 ㉠ eval `probeflow.batch_doc`).

**⑦ 영향.**
- **Qwen**: 실모델 ⑤b 실측 기록이 없다 ㉠(§15.25 「GPU 시험 대기 ①」 그대로 · `output/cpt` 에 tiny 둘뿐 · 장부에 실측 행 없음). bf16 로짓 반올림 간격은 로짓 크기에 달려 있어(16~32 구간 0.125) 소프트캡 유무만으로 갈리지 않으므로 Qwen 도 옛 문턱에 걸렸을 수 있다 — 새 규칙은 모델과 무관하게 같다. 끝난 Qwen cpt · sft 학습 run 없음 → 낡음 없음. 한 장 경로(Qwen LoRA 한 장 배선)는 (ⅰ) 을 나눠 돌 순위가 없어 오래 걸린다(Gemma-12B 라면 1,587.7초 × 49,293 ÷ 4,096 ≈ 5.3시간 ㉠ · 4B 는 그보다 짧음, 실측 없음) — 한 장 경로가 다시 쓰일 때 모든 벤치를 덮는 묶음 일부만 쓰는 길을 다음 계약 회차에서.
- **재현 실험 성공 판정**(505 ≥ it × 1.10 · 감시 넷 ≥ it × 0.90 — `experiments.gemma_repro.success`)은 eval 이 지점 · 최종 모델을 eval 자료형으로 재는 값이라 ⑤b · 학습 중 곡선과 무관하다. SFT 후보 규칙(`cpt.gemma_lora.sft_candidate_rule`)의 ⓐ 보조 재료 `cpt.domain_watch` 는 bf16 곡선이라 지점 사이 차에 자료형 잡음이 섞인다(개발 기출 한 지점의 잡음 표준편차 어림 0.4%p(머리 fp32) — 문턱 1.0%p 와 같은 자릿수) — 정본 재료는 eval 생성 채점(ⓑ)이므로 규칙은 그대로, ⓐ 는 보조로만 읽음.
- **영향받는 도구**: cpt(④) · sft(같은 공용 함수 — ⑨ · 걸음 0) · 공용 엔진 `packages/pmodel-train`. eval · types.toml · 레시피 · config 불변.
- **다시 돌릴 것**: 구현 뒤 `cpt_preflight_gemma_lora --run base`(D2-0770 — 실패라 산출 · 승인 대기 없음).

**⑧ 설계 시험 갱신 목록.**
- `packages/pmodel-testing` 계약 시험은 ⑤b 문턱을 고정하지 않음 ㉠(검색 0).
- 그대로 맞는 것(칸 이름 · 뜻을 (ⅰ) 에 남기므로): `tools/cpt/tests/test_unified_fused_contract.py`(0.98 · −0.21 거부) · `tools/cpt/tests/test_cpt_c5.py`(≥ 0.99 단언 둘) · `tools/sft/tests/test_sft_s2.py`(⑨ 0.99 · 0.2 단언 둘).
- 손볼 것: `test_cpt_c5.py` 의 「줄 3% 뒤집기 → 거부」(시험 손잡이 `watch_flip`) — 손잡이가 어느 겹을 뒤집는지 정해 (ⅰ) 을 겨누게(학습 경로 겹을 뒤집으면 0.97 ≥ 0.90 이라 통과해 버림).
- 새로: (ⅱ) 양성(간격 작은 줄만 뒤집힘 → 통과) · 음성(간격 큰 줄 뒤집힘 → 거부 · 일치율 0.85 → 거부) · (ⅰ) 이 `probe.json.batch.dtype` 을 따름(모르는 값 → `input_invalid`) · 학습 run 건너뜀(같은 probe → 건너뜀 / 점검에 probe 없음 → 0 지점에서 함) · 사후 검사가 두 판정을 기록한 수에서 다시 냄 · 머리 fp32 채점 = 독립 fp32 계산(작은 모델 CPU) · GPU: Gemma 8장 (ⅰ) 일치 1.0 · (ⅱ) 통과 실측.

### 15.39 구현 기록 PT5-impl — 점검 ⑤b 두 겹(2026-11-28 — tool-builder · D2-0776 · 계약 본문은 바꾸지 않음)

- **무엇을**(§15.38 ④ 1~9): 공용 엔진 tr-8(`packages/pmodel-train` → cpt·sft 사본, `vendor sync`·`RELEASES.json`) — `forget.check_5b`(= (ⅰ), 문턱 그대로) 옆에 `check_5b_train`·`check_5b_train_pass`·`check_5b_both_pass`·`eval_form_of`·문구 둘(`check_5b_message` (ⅰ) · `check_5b_train_message` (ⅱ)) · `build_batches` 의 `batch_chunk` · `probescore.score(head_fp32)`(머리 입력을 앞 훅으로 받아 fp32 머리 · 소프트캡 — 분할이면 `DTensor.full_tensor`, 정책이 아닌 명시 계산) · `probescore.score_eval_form`(init 을 fp32 · sdpa · 결정 조건 · TF32 끔으로 따로 올려 묶음을 통째로 순위에 나눔, 결정 조건 · TF32 · 난수 상태를 되돌림). cpt `Watcher.pre_model`(학습 모델을 세우기 전 (ⅰ) — 한 장 `hf.train` · 분할 `fsdp._worker` 둘 다) · `baseline`((ⅱ) = 경보 기준점) · 지점 채점도 머리 fp32 · 시작 전 검사 `inputs.probe_shape` 가 모르는 `batch.dtype`·`device` 를 `input_invalid` · 학습 run 의 (ⅰ) 건너뜀(`cli.preflight_eval_skip` — 받은 점검 report.json `measures.cpt.preflight.probe_vs_eval` 의 status run · probe = 이 run 의 probe · (ⅰ) 통과) · measure `probe_vs_eval` = (ⅰ) 칸 그대로 + `pass`·`problems`·`dtype`·`probe`·`status`·`from_preflight`·`train_path` · `score_dtype`(「bf16 · 머리 fp32」 | 「fp32」) · 시간은 measure 밖(logs/watch.json `baseline.eval`) · 학습 계획 `device_time.eval_save_basis.eval_dtype_check`(점검에서 잰 (ⅰ) 시간 · 학습 run 은 건너뛰어 0, probe 없는 점검이면 null). sft 는 같은 공용 함수로 ⑨ · 걸음 0 대조 두 겹(`engine._eval_form_check` · `probe.preflight_eval_skip`).
- **설계 범위 안의 결정**: ① (ⅱ) 기록이 없는 ⑤b(옛 꼴)는 통과가 아님(없음 ≠ 통과) — 그래서 §15.38 ⑧ 이 「그대로 맞는 것」으로 든 `test_unified_fused_contract.py`·`test_sft_s2.py` 의 통과 쪽 고정물에 (ⅱ) 기록을 더함(거부 쪽 단언은 그대로). ② (ⅰ) 이 어긋나면 학습 모델을 세우기 전에 멈춤(cpt 점검 · 학습 run, sft 학습 run). sft 점검은 지금처럼 끝에 판정. ③ 시험 고정물의 기준 점수를 eval 과 같은 fp32 로(cpt c3·c5·clora · sft — 옛 bf16 은 학습 경로 자료형에 맞춘 값이었음) · sft 시험 probe 의 `batch.dtype` 을 eval 이 실제로 적는 float32 로. ④ `test_cpt_c5` 의 「3% 뒤집기 → 거부」는 기준 점수를 뒤집는 나쁜 probe 라 (ⅰ) 이 먼저 잡음(뒤집힌 줄의 기준 간격이 2.0 nat 이라 (ⅱ) 도 잡음) — 손잡이 `watch_flip` 은 지점 경보 주입이라 ⑤b 와 무관.
- **실가중치 확인**(㉠ GPU 0·1 · probe 59989851502f 의 묶음 0·23 = 4,096 줄(일반 3,041 · 개발 1,055) · 이 도구의 `pre_model`·`baseline` 그대로 · (ⅱ) 는 fsdp 작업자와 같은 짜임(LoRA r256 · 동결 bf16 · `make_lm` 융합 끔 · FSDP2 혼합 정밀 bf16) · 숫자만): (ⅰ) 비트 같은 줄 4,096/4,096(최대 차 0) · 일치율 1.0 · 평균 차 0.00%p · 개발 기출 차 0.00%p · 순위당 977.7초(묶음 하나 2,048 줄) · 장당 최대 47.6GB. (ⅱ) 일반 일치 0.9720(뒤집힘 85 · 간격 ≥ 1.0 nat 0 · 맞음→틀림 24 · 틀림→맞음 20) · 개발 0.9820(19 · 0 · 5 · 6) · 평균 차 −0.12%p · 개발 기출 차 0.09%p · 우도 차 중앙값 0.014 · 99% 0.107 → 두 겹 통과 · 135.0초. 전체 49,293 줄은 다시 돌릴 `cpt_preflight_gemma_lora --run base`(8장)가 같은 코드로 잼.
- **기존 c5 일곱 실패(D2-0773)의 원인**: 시험 도우미가 이름 디렉터리 첫 항목(`next(iterdir())`)을 완성본으로 썼는데 새 서버 파일 시스템은 `_versions.jsonl` 이 먼저 나와 `read_manifest` 가 None — `cpt_fx.art_dir`(manifest.json 이 있는 <id>/ 하나)로 고침(c3·c5). 환경 문제였고 도구 결함 아님.

### 15.40 계약 문안 TP-contract — 처리량 손잡이 둘(결정 조건 파라미터 · 배치 4×16 준비) · MFU 조건 자리 · 주의 커널 조사 안건(2026-11-29 — contract-designer · D2-0810 · D2-0811 · 사람 질문 ⓜ 답 전 준비 — 구현 회차 대기 · 이 절이 §13.5 · §15.9 ⑥ 과 겹치면 이김)

수치 출처: ㉠ 원문·산출에서 읽음(경로) · ㉣ 어림(실측 아님 — `work/gemma-repro/THROUGHPUT-triage.md` §2·§3).

**① 파라미터 `kernel_determinism`**(string, enum `bitwise | tolerance`, 기본 `bitwise`, 받는 명령 `train`·`stable`·`pretrain`·`preflight` 넷 — 같은 파라미터 꼴 · config `cpt.training.kernel_determinism`).
- `bitwise` = 지금 동작: 결정 조건 ①~⑤ 를 켬(여러 장이면 순위 프로세스에도).
- `tolerance` = 결정 조건 ②~④(`use_deterministic_algorithms` · cuDNN 결정 · cuDNN 벤치마크 끔)를 켜지 않음. ①(cuBLAS 작업 공간 — 프로세스 시작 때 정해짐)·⑤ 는 그대로. **약속은 §13.5 의 여러 장 약속(손실 곡선 허용오차 · 저장 꼴) 그대로이고 새로 잃는 보장이 없다** — 여러 장은 켜 두어도 합산 순서로 비트가 갈리기 때문(§13.5). 걸음 시간: ㉠ 8장 Gemma-4-12B LoRA 점검 ⑥ 켬 183.7초 · 끔 89.6초(2.05배 — `output/cpt/cpt-preflight-lora-base-gemma-4-12b/d3226b57f3de/measures.json`).
- **한 장(`num_gpus = 1`) + `tolerance` → `param_invalid`**(파라미터 검사 — 문구 「한 장 학습은 같은 기계에서 비트까지 같음을 약속합니다(cpt.md §13.5) — kernel_determinism: tolerance 는 여러 장(num_gpus ≥ 2)에서만 받습니다. 이 run 에 싣지 않거나 config cpt.training.kernel_determinism 을 bitwise 로 두세요」). 「받고 보고만」을 고르지 않은 까닭: 한 장 재현성(CP-02 · VL-07)이 계약 시험이고, 받아 주면 같은 실행 열쇠의 다시 돌림이 다른 바이트를 내도 잡는 자리가 없다.
- 시험 손잡이와 분리: 실제 결정 조건 = `kernel_determinism == "bitwise"` **그리고** `PMODEL_CPT_BREAK ≠ nondeterministic`. 손잡이는 음성 대조(CP-02) 그대로이고, 본 학습을 손잡이로 돌리지 않는다(환경 변수는 실행 열쇠 밖).
- 정체: `params.ADDED_PARAMS_OMIT_IF_DEFAULT` 에 더함 → `bitwise` 면 params 해시·`resolved_config.json` 에서 빠짐(§13.6 장치). `contract_version`·`[compat]` 은 올리지 않음(더하기만 — 올리면 모든 cpt 실행 열쇠가 바뀜).
- **사람 답 전에 병합해도 모든 동작·실행 열쇠가 그대로다**: (가) 도구 기본값 = 지금 경로 (나) 이 회차는 레시피에 싣지 않음(배선은 ④ — 답 뒤) (다) config 키는 읽는 run 이 없고, `cpt.training` 덩이를 통째로 읽는 run 도 없어(잎만 읽음 ㉠ grep) 어느 run 의 열쇠도 안 바뀜 · 설정 나누기 시험(cf1)은 `cpt.training` 접두 선언으로 통과(㉠ 3 통과) (라) 도구 소스 변경은 `derivation_key` 의 소스 지문만 바꾸고 `[compat]` 로 호환(§13.6 선례). 구현 병합 시점은 지금 도는 Gemma 학습률 탐침이 끝난 뒤가 안전(조율자 판단).

**② 점검 ⑥ 결정성 비용**(칸 이름 그대로 — `determinism_cost{det_step_seconds, nondet_step_seconds, ratio, timed_steps, note}`). 비교 run(점검 3 회)은 **본 run 의 반대 조건**: `bitwise` 점검 → 끔(지금 그대로) · `tolerance` 점검 → 켬(순위 프로세스가 새로 뜨므로 되돌림 불필요). `ratio` = 켬 ÷ 끔 뜻 그대로. 새 measure 칸을 더하지 않음(기본값 점검 산출 바이트 불변) — `note` 문구만 `tolerance` 일 때 「본 run = 끔, 켬 쪽이 비교」로 다름. 보고만(판정 아님)도 그대로.

**③ 다른 점검·허용오차는 새로 정하지 않음**: ① 첫 걸음 손실(상대 2e-3) · ② 학습률(상대 1e-6 — 식으로 셈, 커널과 무관) · ④ 재개(`exact = num_gpus == 1 and 결정 조건` — `tolerance` 는 여러 장뿐이라 판정식 불변, 여러 장 §13.5 허용오차) 〔2026-12-01 — sft.md §42.24〕 sft 점검 ⑤ 는 `tolerance` 판 허용오차를 두 겹(재개 첫 걸음 손실 상대 1e-4 = 순전파 결정성 · 모든 비교 걸음 토큰 수 같음·학습률 상대 1e-6 · 이후 걸음 손실 상대 1e-2 = 역전파 비결정 몫)으로 바꿈. cpt ④ 는 지금 바꾸지 않음 — 승인된 점검이 2e-3 으로 통과(1.6e-3 ㉡ `cpt-preflight-lora-base-gemma-4-12b/8c75e4c36fa4`)·걸음당 토큰이 많아 비결정 몫이 작고, 코드를 바꾸면 소스 지문·`[compat]` 이 따라옴. **cpt ④ 가 다음에 2e-3 에 걸리거나 cpt 점검 코드를 여는 회차가 오면 같은 두 겹으로 옮긴다**(판정식만 — 점검 산출에만 닿고 승인된 점검은 그대로) · ⑤b (ⅰ) eval 동형(단일 장치 float32 — 무관) · (ⅱ) 학습 경로(이미 간격 판정 — §15.38) 그대로. **`edges.preflight_same` 장비 쪽 칸에 `kernel_determinism` 을 더함** — 점검 `report.json` 의 equipment 에 **기본값이 아닐 때만** 적고(기본 점검 바이트 불변), 대조에서 칸 없음 = `bitwise`. 다르면 `preflight_mismatch`. 까닭: 점검 ⑥ 걸음 시간·`plan.json` 예상 장비 시간이 이 값에 달림.

**④ 배선(사람 ⓜ ① 답 뒤 — 그 회차)**: 「끈다」 → config 값 `tolerance` + 여러 장 Gemma 사슬 run(점검 · 학습률 탐침 · 사전학습 — `num_gpus: compute.gpus` 를 싣는 `*_gemma*` 단계)에 `params_from_config: kernel_determinism: cpt.training.kernel_determinism`(점검·탐침·학습이 같은 잎 — `preflight_same`). 한 장 run(Qwen LoRA 등 `num_gpus` 를 싣지 않는 run)에는 싣지 않음(실으면 `param_invalid`). 레시피 시험의 장비 칸 목록(`test_recipe_gemma_v1fail_wiring.py` `DEVICE`)에 더함. 결과 = 그 run 들 새 실행 열쇠 → 출발 전 점검 다시 · 승인 → 탐침 → 본 학습(끝난 cpt 학습 run 없음). 「안 끈다」 → 배선 없음, 키는 `bitwise` 로 남음. `cpt.training` 아래 값 변경은 cf1 새 키 접두 안이라 선언 집합 갱신 불필요.

**⑤ 배치 4×16 준비(설계 범위 — 값은 아직 안 바꿈)**: 걸음당 시퀀스 수 G = `micro_batch × grad_accum`(§13.2). 사람 결정 D2-0597 「걸음 = 64 시퀀스」의 자리는 `cpt.lora_arm.grad_accum`(64 — 뜻 = 걸음당 시퀀스 수)로 그대로. 8장이면 장당 몫 8 시퀀스 — `micro_batch` 4 면 조각 2(지금 조각 8), 걸음 토큰 524,288 · 학습률 일정 · 데이터 순서 불변, bf16 합산 순서만 다름(기대 1.05~1.15배 ㉣, 장당 메모리 약 30GB ㉣ — 지금 실측 14.9GB ㉠ · 점검 ⑥ 이 실측).
- 이 회차: 레시피 시험 두 곳의 대조를 「`grad_accum` = 64」에서 「`micro_batch × grad_accum` = `cpt.lora_arm.grad_accum`, 나머지 칸 = 본 일정」으로(`test_recipe_gemma_v1fail_wiring.py` 탐침 걸음 · `test_recipe_cpt_wiring.py` LoRA 일정 사본 둘). ㉠ 양성 대조(다섯 사본 4·16) 통과 · 음성 대조(4·64) 실패 3 · 지금 값 26 통과. config 다섯 사본(`cpt.training.schedule` · `arms.lr_probe_schedule` · `arms.full_seed_2_schedule` · `arms.lora_seed_1_schedule` · `arms.lora_seed_2_schedule`)에 「4×16 준비」 주석.
- 값을 지금 안 바꾸는 까닭: 지금 도는 Gemma 학습률 탐침(`cpt_lr_probe_gemma_lora`)이 `arms.lr_probe_schedule` 을 읽어, 바꾸면 그 run 의 열쇠가 바뀌어 도는 결과가 낡음. ④ 배선이 같은 run 들의 열쇠를 어차피 바꾸므로 **④ 와 한 커밋**이면 점검 재실행이 한 번. 사람 값이 아니므로 사람 답을 기다릴 필요는 없음 — 「안 끈다」여도 탐침이 끝난 뒤 따로 바꿀 수 있음(조율자가 시점). 바꿀 때 영향: 다섯 사본이 Qwen 갈래(전체 CPT · Qwen LoRA 한 장)와 공유라 그 run 들도 새 열쇠(끝난 학습 없음 — 점검만 다시) · 한 장 Qwen LoRA 는 활성값 4배 → 점검 ⑥ 메모리 실측.

**⑥ MFU 조건 자리(사람 ⓜ ② — 바꿀 키)**: 두 자리로 이미 나뉘어 있다(〔PT9〕).
- 일반 보고 문턱 `cpt.training.preflight.mfu_report_below`(0.25) → 점검 ⑥ `mfu_below_report` — **보고만**(산출을 막지 않음, 승인 화면 「원인 확인 필요」). ㉠ 지금 Gemma 점검 MFU 0.0616(LoRA 근사식 — `cpt.throughput.mfu_rule`) → 표시 켜짐.
- Gemma 조건(D2-0563 ⑧) `cpt.training.gemma_compare_mfu_min`(0.25) → 파라미터 `mfu_min_required` → precheck `edges.preflight_mfu` — **막음**(`mfu_below_required`, config · exit 2). ㉠ 싣는 run = `cpt_pilot_lora_gemma`(base·it) · `cpt_pilot_full_gemma`(base·it) · `cpt_main_gemma`(base·it). 점검·학습률 탐침에는 안 실음 → 지금 탐침은 막히지 않지만 **탐침 뒤 Gemma 사전학습은 지금(6.2% ㉠)도 ① 뒤(약 12.6% ㉣)도 막힘**.
- 답 「주 모델 학습에는 적용하지 않고 보고만」 → config `cpt.training.gemma_compare_mfu_min: null`(사람 값 한 자리 — 파라미터 null = 검사 없음; 보고 문턱은 남아 보고는 계속). 레시피 여섯 줄을 지우는 길은 고르지 않음(결정 흔적이 config 한 곳에 남는 쪽). 「그대로」 → 바꿀 것 없음(25% 를 넘을 때까지 막힘). 「문턱을 바꿈」 → 같은 키의 값.

**⑦ 조사 안건 E — 주의 계산 커널(구현 전 · 이번 일정 밖, 둘째 단계 후보 · 기대 1.2~1.4배 ㉣ 불확실)**: 지금 주의 구현 = `sdpa`(공용 엔진 `determinism.ATTN_IMPLEMENTATION`, ㉠ torch 2.13.0 · transformers 5.19.0 — 점검 manifest). Gemma-4-12B = 48층 중 창 1,024 층 40(head_dim 256 · KV 머리 8) + 전역 층 8(head_dim 512 · KV 머리 1 · k=v)(㉠ `output/ckpt/model-ckpt.gemma-4-12b/ac00b06aee70/model/config.json`). 문서 경계 마스킹이 켜져 있어 마스크 = 인과 ∧ 창 ∧ 같은 문서 — 명시 마스크 SDPA 는 flash 커널을 못 쓰고 창 밖·문서 밖 칸까지 8,192² 를 다 셈. 주의: SDPA 에는 창 길이 인자가 없어 「`is_causal` + 창 길이 전달」은 SDPA 만으로는 안 되고(`is_causal` 은 전체 인과 · 문서 마스크도 못 담음), 길은 셋 — (ㄱ) 창 층을 torch `flex_attention` + 블록 마스크(인과·창·문서 `mask_mod` — 블록 건너뛰기, A100 · head_dim 256 · 역전파 결정 경로 확인) (ㄴ) flash-attn 2 의 varlen(문서 경계 = `cu_seqlens`) + `window_size=(1023, 0)` — head_dim 256 지원, 바깥 의존성(엔진 판이 `derivation_key` 입력) · `deterministic` 역전파 옵션 확인 (ㄷ) 전역 층 head_dim 512 는 flash-attn 2 상한(256) 밖 → `flex_attention` 이 A100 공유 메모리 안에서 되는지 재고, 안 되면 지금 SDPA 메모리 효율 경로 유지. **동등 재확인**: ⓐ 단위 — 같은 묶음의 로짓·손실·LoRA 기울기를 지금 경로와 bf16 허용오차(§13.5 의 GPU 5e-3 자)로 대조 + 음성 대조(앞 문서 토큰을 바꿔도 경계 뒤 로짓 불변 · 창 밖 토큰을 바꿔도 창 층 출력 불변) ⓑ 점검 ① 첫 걸음 손실 = base(상대 2e-3) ⓒ ⑤b (ⅱ) ⓓ ⑥ 걸음 시간 ⓔ `bitwise` 에서 `use_deterministic_algorithms` 와 같이 도는지(결정 경로가 없으면 `tolerance` 에서만). 계약 자리는 안건을 정하는 회차가 정함(예: 더하기만 파라미터 `attention_kernel` 기본 `sdpa` — 공용 엔진이라 sft 사본과 함께).

**⑧ 구현자 할 일(tool-builder — 계약 판 올림 없음 · 영향 도구 = cpt 하나)**:
1. `params.py` — `TrainParams.kernel_determinism`(Literal 둘, 기본 `bitwise`) · `ADDED_PARAMS_OMIT_IF_DEFAULT` 에 더함 · 파라미터 검사(`num_gpus == 1` 이고 `tolerance` → `param_invalid`, ① 문구) → `tool.toml [parameters]` 생성물 갱신.
2. `cli.py`(지금 415줄 `deterministic = not knobs.nondeterministic()`) → `p.kernel_determinism == "bitwise" and not knobs.nondeterministic()`.
3. `preflight.py`(564줄 같은 식) · 비교 run(683~690줄 — 지금 `deterministic=False, undo_determinism=True`)을 본 run 의 반대 조건으로 · `note` 문구 · 재개 판정식(800줄)은 그대로.
4. `checks.py` — equipment(797줄)·`preflight_same_problems`(815줄)에 칸(기본값이면 안 적음 · 없음 = `bitwise`).
5. `engines/fsdp.py` — 바꿀 것 없음(spec `deterministic` 그대로 받음) — 확인만. 공용 엔진 `determinism.py`(사본) 불변.
6. 시험(test-engineer): 기본값 정체 불변(`test_added_params_default_keeps_identity` 류에 칸) · 한 장 `tolerance` 거부 · `tolerance` 점검의 ⑥ 비교 run 이 켬 쪽 · `preflight_same` 불일치 → `preflight_mismatch` · CP-02 손잡이 음성 대조 그대로. 계약 시험(`packages/pmodel-testing`)은 이 파라미터를 고정하지 않음 ㉠(검색 0) — 레시피 시험 두 곳은 이 회차에 고침.

**구현 기록(회차 TP-impl — 2026-11-29 · tool-builder · D2-0812)**: ① `params.py` — `TrainParams.kernel_determinism`(Literal 둘, 기본 `bitwise`) · `ADDED_PARAMS_OMIT_IF_DEFAULT` 에 더함 · `_num_gpus_fits` 가 `num_gpus == 1` ∧ `tolerance` 를 ① 문구(`KERNEL_TOLERANCE_ONE_GPU`)로 거부(→ `params.schema` `param_invalid`) · `tool.toml [parameters]` 생성물 갱신 · `[compat]` 기록 한 줄(compatible_from = 1 유지). ② `checks.kernel_deterministic(p)`(= `bitwise` ∧ 손잡이 꺼짐 — `cli.run_train`·`preflight.run_preflight` 둘 다 이 식) · `checks.determinism_compare(p)`(점검 ⑥ 3 회 run: `bitwise` → 끔 + 되돌림(지금 그대로 — 손잡이를 켜도 같음) · `tolerance` → 켬·되돌림 없음, 손잡이가 켜져 있으면 켜지 않음) · `preflight.determinism_cost`(켬/끔 쪽을 파라미터로 가름 — `ratio` = 켬 ÷ 끔, `note` 는 `tolerance` 일 때만 「본 run = 끔 …」 — 기본 문구 글자 그대로). **함께 고친 결합**: 점검 ⑦(마스킹 처리량)이 ⑥ 의 켬 쪽 시간을 빌려 「마스킹 켬」 시간으로 썼음 → 본 run(2 회) 시간을 직접 읽음(`bitwise` 에서 같은 값 — `tolerance` 에서만 달라짐 · CPU 두 순위 종단 시험이 잡음). ③ `checks.equipment_of` — 기본값이면 칸 없음 · `PREFLIGHT_EQUIPMENT`·`PREFLIGHT_EQUIPMENT_DEFAULTS`(없음 = `bitwise`)에 더함 · 불일치 글에 기본값을 채워 보임. `engines/fsdp.py` 무변경(확인 — 순위 프로세스는 부모 env 의 cuBLAS 작업 공간을 물려받아 `tolerance` 에서도 ① 켜짐 ㉠ CPU 시험 `cpt.determinism.cublas_workspace = true`·`deterministic_algorithms = false`), 공용 엔진 `determinism.py`·sft 사본 무변경(영향 도구 cpt 하나). **불변 ㉠**: 실제 run 파라미터 5건(탐침 base_lr1 · 점검 attempt 4건)과 세 단계(점검·탐침·사전학습 LoRA Gemma) 열쇠 성분 6건의 params_hash·resolved_config 본문·equipment 를 HEAD 3e6b363 코드와 이 코드로 셈 → 파일 바이트 같음(점검 attempt 4 = 산출 manifest `params_hash` `sha256:69aa7cae…`) · spine `plan_stage` 성분은 소스 지문 밖 모두 같음 → 끝난 점검 run 은 「끝남(호환 — 계약 판 4)」, 지금 도는 탐침은 성분 그대로(실행 열쇠는 소스 지문만 갈림 — 끝나면 같은 호환). 시험: 새 `tests/test_cpt_tp.py`(빠른 5 + CPU 두 순위 tolerance 점검 1) · 음성 대조 셋(목록에서 빼기·비교 조건 고정·켬 쪽 고정 → 3 실패, 되돌려 통과).

### 15.41 Gemma 기반 LoRA 정점 학습률 자동 선택 규칙 `lrsel-1`(2026-11-29 — contract-designer 회차 LR-select · 사람 결정 D2-0820 「학습률은 추천 규칙대로 자동 선택해서 진행해」 · 규칙 원문 D2-0757 ⓖ · 이 절이 §15.10 「사람이 고름」 과 설계 §16 의 「탐침 뒤 사람」 을 Gemma 기반 LoRA(`cpt.gemma_lora.lr_peak`)에 한해 대신함)

**① 입력(읽기만 — 승인 여부 무관, 끝난 산출).** 단계 `ev_gemma_lora_lr`(eval `evaluate` · 보기 우도 · render-1)의 결과 스무 개 = 점 넷(run `base_lr1`~`base_lr4` = 탐침 `cpt_lr_probe_gemma_lora` 의 final, 정점은 그 탐침 산출 `resolved_config` 의 `params.lr_peak` — 지금 설정으로 1e-5·2e-5·5e-5·1e-4) × 묶음 다섯. 산출 이름 = `ev-cpt-lora-lr-base-lr<i>-<묶음>-gemma-4-12b`, 묶음 = `tune`(개발 기출 299 — `pbench/suite-tune-v0`) · `watch-kmmlu-redux` · `watch-kmmlu-pro`(법 밖) · `watch-haerae` · `watch-mmlu-pro`(법 밖). 쓰는 칸 = 각 산출 measures 의 **`eval.accuracy`**(문항마다 맞힌 순환 비율의 평균 — `eval.accuracy_strict` 아님). 이름마다 승인판이 있으면 그것, 없으면 `manifest.json` 이 있는 가장 늦은 산출.

**② 기준점(기반 모델 gemma-4-12b — 같은 묶음·같은 셈).** 묶음마다 기반 모델(`art://ckpt/model-ckpt.gemma-4-12b@gate_passed` — 탐침의 출발점과 같은 content_id)을 같은 `evaluate`·같은 묶음 content_id·같은 하네스 판·같은 렌더·같은 문항 수·같은 `position`·`scoring`·`engine`·`condition` 으로 잰 결과. 개발 기출은 **이미 있음**: `eval/baseline-tune-zero.gemma-4-12b/43cc8ac7bf02`(승인판 · `eval.accuracy` 0.4540 · `eval.n` 299 · 묶음 `1579aab70f7e` = suite-tune-v0 승인판 · `balanced_cyclic` · render-1 · eval-2 ㉠). 감시 넷은 **없음** — 기반 모델을 감시 묶음 넷에 `evaluate` 로 잰 run 이 레시피에 없다. 망각 문항 기준 점수(`eval/forgetting-probe-gemma-4-12b/59989851502f` 의 `eval.probe.baseline.by_bench`)는 **같은 셈이 아니라서 쓰지 않는다**: 문항 집합이 감시 묶음보다 큼(kmmlu_redux 2,587 대 2,574 · kmmlu_pro_nonlaw 1,648 대 1,610 · haerae 1,530 대 1,413 · mmlu_pro_nonlaw 1,806 대 1,775 ㉠ — 감시 묶음 규칙 ws-1 이 정답이 질문 안에 든 문항·같은 보기 문항을 빼고 HAE-RAE 질문 글의 보기 목록을 잘라 냄, eval.md §31 ③) — 감시 평균 2%p 경계를 가르는 데 이 차이가 끼면 안 된다(개발 기출 299 는 두 산출이 0.4540 으로 같음 ㉠). 그래서 기준점 run 넷을 `ev_gemma_lora_lr` 에 더한다(배선 — 이 회차 밖, 조율자가 순서를 정함):
```yaml
      - id: base_lr0_watch_kmmlu_redux      # 기준점 — 기반 모델 · 같은 묶음 · 같은 셈(cpt.md §15.41 ②). 나머지 셋(kmmlu_pro · haerae · mmlu_pro)도 같은 꼴
        consumes:
          suite: "art://eval/watch-suite-kmmlu-redux@approved"
          model: "art://ckpt/model-ckpt.gemma-4-12b@gate_passed"
        params_from_config:
          position: bench.mcq_position
          bootstrap_n: eval.bootstrap_n
        outputs:
          results: ev-cpt-lora-lr-base-lr0-watch-kmmlu-redux-gemma-4-12b
```
   탐침 승인을 기다리지 않는 run 이라 지금 돌 수 있다(기반 모델·감시 묶음 모두 승인판). 비용 어림 ㉠: 망각 문항 한 run 8,650 문항 12,390초(㉡ 그 산출 `eval.wall_seconds`) → 감시 넷 7,372 문항 약 3 GPU·시간, 네 장 나눠 약 1~1.5시간. 개발 기출 기준점 이름은 `ev-cpt-lora-lr-base-lr0-tune-gemma-4-12b` 가 있으면 그것, 없으면 `baseline-tune-zero.gemma-4-12b`(같은 셈 — 새 run 불필요).

**③ 셈(닫힌 규칙 — 판 `lrsel-1`).**
1. 점마다 감시 평균 = 감시 넷 `eval.accuracy` 의 **단순 평균**(묶음마다 한 값, 문항 수로 가중하지 않음 — 망각 경보 `forgetting_watch_avg`·D2-0756 의 「감시 넷 평균」 과 같은 식). 기준 감시 평균 = 기준점 넷의 같은 평균.
2. 감시 조건: 하락 = 기준 감시 평균 − 점의 감시 평균 ≤ **0.02**(2%p 「넘게 떨어지지 않은」 — 정확히 2%p 는 통과). 오르면 통과.
3. 통과한 점 가운데 개발 기출 `eval.accuracy` 최고값 B.
4. 통과한 점 가운데 개발 기출 ≥ B − **0.02**(「2%p 안」 — 경계 포함)인 점의 **가장 낮은 학습률**을 고른다(B 를 낸 점 자신도 후보).
5. 부동소수 경계는 1e-12 를 더해 비교(경계 값이 표현 오차로 갈리지 않게).
- 문턱 둘(2%p · 2%p)은 사람 결정 D2-0820 의 값이라 config 에 두지 않고 규칙 판에 묶는다(바꾸면 규칙 판 `lrsel-2` + 장부).

**④ 멈춤.**
- **중지(끝 코드 2 — 사람에게)**: 네 점 모두 감시 조건을 못 넘음(D2-0820). 설정 그대로.
- **자동 선택 못 함(끝 코드 3 — 조율자·사람에게)**: 점 넷 × 묶음 다섯 또는 기준점 다섯 가운데 하나라도 없음 · 표본(`eval.sample`)·시험 손잡이 산출 · `evaluate` 전체 run 이 아님 · 점과 기준점의 같은 셈 대조(②의 칸) 불일치 · 점 넷의 학습률이 서로 같음 · 출발점이 다름. 탐침 한 점이 끝나지 않은 경우(발산 멈춤 등)도 여기 — 남은 점으로 고르지 않는다(규칙이 「점 넷」 을 전제 — 설계 범위 안의 결정, 바꾸려면 사람).
- **쓰기 거부(끝 코드 4)**: `cpt.gemma_lora.lr_peak` 가 이미 다른 값(덮어쓰지 않음) · 줄을 하나로 못 찾음 · 쓴 뒤 YAML 대조(그 잎 밖 모든 잎 같음)가 어긋남. 이미 같은 값이면 바꾸지 않고 0.

**⑤ 출력.** 한국어 표(정점 × 묶음 다섯 정답률 · 감시 평균 · 기준 대비 · 감시 조건 · 개발 기출 기준 대비 — 기준점 줄 포함) · 기준점 산출 id · 선택 값과 근거 한 줄 · 장부 문안(수치 포함) · 참고 칸(망각 문항 기준 점수 — 셈에 안 씀). `--json <파일>` 이면 같은 내용을 JSON 으로. 설정 꼴 = config 와 같은 소수 한 자리 지수 표기(`1.0e-5` · `2.0e-5` · `5.0e-5` · `1.0e-4` — 한 자리로 되돌아오지 않는 값은 자리를 늘림).

**⑥ 적용(운영 — 도구 코드 아님).** `scripts/ops/select_lr_gemma.py`(표준 라이브러리 + yaml · `python3 -I`). `--write` 이면 `recipes/police/config/cpt.yaml` 의 `cpt.gemma_lora` 덩이 안 `lr_peak:` 줄의 값 한 칸만 바꿈(주석 보존 · 백업 `work/bl-config/cpt.yaml.bak-<UTC>-lrselect` · 임시 파일 뒤 원자적 교체). 자기 시험 `--selftest`(가짜 산출 넷: 정상 선택 · 2%p 안 → 낮은 쪽 · 중지 · 기준점 없음). 조율자 사슬(GPU 일은 pmodel 명령으로만):
1. 탐침 넷 끝 → 탐침 final 넷 승인(`ev_gemma_lora_lr` 이 `art://cpt/cpt-lr-probe-lora-<i>-base-gemma-4-12b@approved` 를 읽음 — 승인 없이는 그 run 이 막힘).
2. `pmodel run ev_gemma_lora_lr`(한 장씩 — `CUDA_VISIBLE_DEVICES=<n> pmodel run ev_gemma_lora_lr --run <id>`) — ② 의 기준점 run 넷이 배선돼 있으면 함께(탐침과 무관하게 먼저 돌려도 됨).
3. ev 결과 승인은 **선택의 전제가 아님** — `cpt_pilot_lora_gemma` 는 ev 산출을 소비하지 않는다(입력 = 섞기·init·점검·망각 문항). 단계 끝 점검(결정 대기 0)을 위해 나중에 승인.
4. `python3 -I scripts/ops/select_lr_gemma.py --write --json work/gemma-repro/lr_select.json` → 끝 코드 0 이면 계속, 2·3·4 면 멈추고 사람·조율자.
5. `pytest packages/pmodel-testing/tests/test_p1_close_te.py -k cf1`(값 변경 확인 — `cpt.gemma_lora` 는 새 키 덩이로 선언돼 값이 자유 ㉡ 그 시험 307줄) · 장부 행(⑤ 문안) · 커밋(`recipes/police/config/cpt.yaml` + 장부).
6. `pmodel run cpt_pilot_lora_gemma --run base`.
- **실행 열쇠 영향**: `cpt.gemma_lora.lr_peak` 를 읽는 run 은 `cpt_pilot_lora_gemma` base·it 둘뿐(레시피 grep ㉠ — it 은 `experiments.gemma_lora.it_start` 꺼짐). 둘 다 아직 안 돌았으므로(null → `param_value_missing`) 값이 생기면 새 run 열쇠가 생길 뿐 낡는 산출은 없다. 탐침·평가·점검 run 은 이 키를 읽지 않는다.
- 규칙이 고른 값과 근거는 장부에 「조율자 기록 — 학습률 자동 선택(D2-0820)」 으로 남긴다(사람 대기 없음 — D2-0820).

### 15.42 공용 엔진 tr-9 — 융합 손실 구조 목록 하나로(2026-11-29 — contract-designer 회차 SFT-contract · 감사 D2-0825 ③ · D2-0773 ① 의 sft 쪽 동기화 안건 · 구현 회차 A 대기)

수치 출처: ㉠ 이 회차가 셈(파일 대조) · ㉡ 장부.

- **틈 ㉠**: 융합 손실이 받는 구조 목록 `FUSED_LOSS_MODEL_TYPES` 가 네 곳에 있다 — 정본 `packages/pmodel-train/src/pmodel_train/lossfn.py`(`qwen3`·`gemma4`·`gemma4_text`) · cpt 엔진 `tools/cpt/src/pmodel_cpt/engines/lossfn.py`(+ `gemma4_unified_text` — D2-0773 ①) · cpt 사본 `_vendor/pmodel_train/lossfn.py` · sft 사본(둘 다 tr-8 = 정본과 같음). 사본 대조(`VENDORED.json` tree_digest ↔ `RELEASES.json`)는 사본 ↔ 정본만 보므로 cpt 엔진에만 더한 이름을 못 잡았다 → sft 가 Gemma 통합 글자 모델(`gemma4_unified_text` — ckpt 가 떼어 낸 꼴)에서 `fused_loss: true` 면 `params.implemented` 로 멈춤.
- **tr-9(공용 엔진 판 올림)**: ① 정본 `lossfn.FUSED_LOSS_MODEL_TYPES` 에 `gemma4_unified_text`(cpt 엔진의 주석 세 줄을 함께 — 머리 경로가 `gemma4_text` 와 같음, transformers 5.19 소스 대조 ㉡ D2-0773 ①) → `RELEASES.json` 에 `tr-9` 행 · cpt·sft `_vendor/pmodel_train` 사본 동기(VENDORED.json 판·digest). ② **동일성 시험을 공용으로**: cpt 의 `tests/test_unified_fused_contract.py`·`test_cpt_c2.py::test_fused_loss_identity` 꼴(CPU fp32 작은 모델 · 12b 글자 설정 갈래 · 손실 상대 ≤ 1e-5 · 기울기 상대 ≤ 1e-5 · 소프트캡 빠뜨린 음성 대조)을 정본 함수 대상으로 한 벌 더 두고(`packages/pmodel-train` 쪽 시험 — 위치는 test-engineer), `FUSED_LOSS_MODEL_TYPES` 의 **모든 이름**에 대해 돈다(이름을 더하면 시험이 저절로 그 구조를 짓게 — 지을 수 없는 이름은 실패). ③ **목록 대조 시험(새)**: 위 네 곳의 `FUSED_LOSS_MODEL_TYPES` 를 AST 로 읽어(import 없이) 같은 집합인지 — cpt 엔진 목록이 정본과 갈리면 실패(음성 대조: 한 곳에서 이름 하나를 빼면 실패).
- **cpt 영향**: 바뀌는 cpt 소스는 `_vendor/pmodel_train/`(lossfn·VENDORED.json) 뿐 — cpt 는 손실 경로로 자기 `engines/lossfn.py` 를 쓰고 그 목록은 이미 같음 ㉠ → 학습·점검 산출 바이트 불변, 소스 지문만 바뀜 → `[compat] compatible_from = 1` 유지(tool.toml 기록 한 줄 — §15.40 TP-impl 선례). `contract_version` 그대로. 병합 시점 = 도는 cpt run(점검·탐침)이 끝난 뒤(도는 run 의 열쇠와 갈리지 않게 — §15.40 ① (라)).
- **sft 영향**: sft.md §42.9 — 사본 tr-9 · 끝난 sft run 없음.
- 고르지 않은 것: cpt 엔진 `engines/lossfn.py` 가 사본을 import 하게 바꾸기(중복 제거) — cpt 학습 경로 코드를 건드려 바이트 골든·[compat] 증거가 커짐. ③ 대조 시험으로 갈림만 막는다.

### 15.43 계약 정정 — 점검 ⑤b (ⅱ) 허용값 (가) 임시 2% · (다) 「평문 bf16 비트 대조」 명세(2026-12-02 — contract-designer · 진단 D2-0915 · 사람 결정 D2-0914 의 「(ⅱ) 해결 뒤 첫 일」 · 이 절이 §15.38 ⑤ (ⅱ) 행 · `docs/tools/sft.md` ⑨ 행과 겹치면 이김)

> 수치 출처: ㉡ 진단 `work/tool-builder/2026-12-02_probe5b/REPORT.md`(tool-builder 가 잰 것 — 문항 글 없이 점수·집계만) · ㉡ §15.38 ⑤ 음성 대조 · ㉠ 이 회차가 그 수로 셈(비율·배수).

**① 무엇이 틀렸나.** §15.38 ⑤ 의 (ⅱ) 허용 「큰 간격(≥ 1.0 nat) 뒤집힘 ≤ max(1 줄, 부분 줄의 0.1%)」은 Gemma-4-12B **기초** 모델 4,096 줄 실측(뒤집힌 줄 간격 최대 0.537 nat · 큰 간격 뒤집힘 0)에 맞춘 값이다. 지시 모델(재반입본 42dc1e07)은 같은 bf16 산술에서 꼬리가 훨씬 두껍다 — 뒤집힌 줄 기준 간격 최대 8.39 nat, 전체 49,293 줄에서 큰 간격 뒤집힘 일반 155 · 개발 5(실패 run 메시지와 같은 수) ㉡. 학습 경로 코드는 fp32 몸통에서 기준과 비트까지 같고(ⓐ'), LoRA 감쌈(B=0) · FSDP 분할 · 머리 모음은 평문 bf16 과 비트까지 같다(ⓒ = ⓓ = ⓔ = b16) ㉡ → **결함이 아니라 bf16 잡음**이고, 구조 차이가 0 인 bf16 두 벌끼리도 큰 간격 뒤집힘이 줄의 0.20~0.67% ㉡ — 허용 0.1% 가 이 모델의 잡음 바닥 아래다.

**② (가) 임시 허용값 — 지금 적용(상수 변경은 tool-builder · 사본 셋).**

| 상수 | 옛 값 | 새 값 | 근거 |
|---|---|---|---|
| `TRAIN_BIG_FLIP_SHARE` | 0.001 | **0.02** | 지시 모델 실측(㉡ 학습 경로 대 기준): 일반 155/48,097 = 0.32% · 개발 5/1,196 = 0.42% · bf16 끼리 최대 0.67%(개발 b16→b16s 8 줄) · 한 벌 개발 최대 0.84%(b16s 10 줄). 2% 면 허용 일반 961.9 줄 · 개발 23.9 줄 ㉠ → 실측의 약 6.2배 · 4.8배 여유. 1% 는 개발 1,196 줄의 포아송 흔들림(평균 5 줄 수준)에 비해 얇음(진단 §5) |
| `TRAIN_BIG_FLIP_MIN` · `TRAIN_BIG_GAP_NAT` · 부분별 일치율 하한 0.90 | 1 줄 · 1.0 nat · 0.90 | 그대로 | (나) 간격 문턱 올림은 꼬리가 두꺼워(8.39 nat) 모델마다 다시 재야 해 고르지 않음(진단 §5) |

- **잃는 것(정직하게 적음)**: §15.38 ⑤ 의 음성 대조 가운데 **줄 몇 %에만 걸린 결함**(정답 보기 −2 를 줄 5% · 보기 한 칸 밀림 줄 2% → 큰 간격 뒤집힘 0.28~0.66% ㉡)은 2% 아래라 (ⅱ) 가 더는 잡지 못한다. 전체 구조 결함(배율 · 머리 · LoRA B≠0 · 모든 줄 한 칸 밀림)은 대부분 줄을 뒤집어 그대로 잡히고, 렌더 · 배치 코드의 결함은 같은 코드를 지나는 (ⅰ)(fp32 · 원래 문턱)이 잡는다. 남는 틈 = **학습 경로에만 있는 부분 결함**(예: 순위 하나의 머리 모음 자리 어긋남 — 묶음 25개 가운데 하나면 줄의 약 4%). 그래서 (가)는 임시이고 (다)가 이 틈을 닫는다.
- 보고 칸 `big_flip_rule` 글은 새 산출에서 「부분 줄의 2%」로 바뀐다(옛 산출 그대로).

**③ 계약 판 — 올리지 않음(판 안 정정).** 까닭: ⓐ 허용을 넓히는 변경이라 0.1% 로 통과한 옛 점검 · 학습 산출은 새 규칙으로도 통과한다(사후 검사가 기록한 수에서 다시 내도 같음) — 판 올림이 지키려는 「옛 산출의 뜻이 바뀜」이 없다. ⓑ `contract_version` 은 run 열쇠에 들어 올리면 끝난 cpt · sft run 이 모두 낡음으로 바뀐다(이번 변경으로 다시 돌릴 까닭이 없음). ⓒ 사본 셋(`packages/pmodel-train` · cpt · sft `_vendor`)이 바뀌어 소스 지문은 바뀐다 — tool-builder 가 `[compat]`(cpt · sft)이 끝난 산출이 있는 명령을 모두 덮는지 확인하고, `pmodel status` 전후로 끝난 run 의 낡음 0 을 확인한다. §15.38 ⑤ 머리의 「바꾸면 계약 판 올림」은 「조여서 통과하던 산출이 떨어지게 하는 변경」으로 좁혔다.

**④ (다) 다음 구현 회차 명세 — (ⅱ) 를 「학습 경로 대 같은 init 의 평문 bf16 채점」 비트 대조로.**

- **비교 상대**: 같은 순위 · 같은 묶음(`chunk_batches(plan, rank, world)` — 묶음을 쪼개지 않음) · 같은 배치 구성으로, **학습 모델을 세우기 전에** init 을 학습 경로와 같은 bf16 꼴(동결 매개변수 bf16 — `cast_frozen` 과 같음 · autocast bf16 · 머리 fp32 명시 계산 · 소프트캡 — 진단의 b16)로 올려 **LoRA 감쌈 · FSDP 분할 없이** 같은 채점 함수(`probescore.score(head_fp32)`)로 잰 줄별 보기 점수. 잰 뒤 내려놓고 학습 모델을 세운다((ⅰ) 의 `score_eval_form` 과 같은 자리 · 같은 「되돌림」 규칙 — 결정 조건 · TF32 · 난수 상태). 한 장 경로(`num_gpus` 1)도 같은 규칙(감쌈 전 모델로 재도 됨 — B=0 감쌈은 비트를 바꾸지 않음 ㉡ ⓒ).
- **판정 꼴**: 부분(일반 · 개발)마다 **모든 줄의 보기 점수가 비트까지 같음**(최대 절대 차 0) = (ⅱ) 통과. 한 줄이라도 다르면 실패 — 같은 자료형 · 같은 배치 구성끼리라 잡음이 없다(진단에서 c = d = e = b16 비트 같음 ㉡). 기준 점수(eval fp32) 대 학습 경로의 일치율 · 뒤집힘 · 큰 간격 뒤집힘 · 평균 차는 **보고만**(그것은 자료형 잡음의 크기라 판정하면 (가)처럼 모델마다 문턱이 갈림). (ⅰ) 은 그대로.
- **보고 칸**: measure `cpt.preflight.probe_vs_eval.train_path`(sft 는 같은 공용 꼴)에 `rule`(`"flip-share-1"` = (가) · `"plain-bf16-bits-1"` = (다) — 칸 없음 = 옛 0.1% 규칙) · `vs_plain{lines, bit_equal_lines, max_abs_diff, flips, seconds}` 를 더하고 `pass` 는 `rule` 이 가리키는 판정. 사후 검사(`cpt.preflight_recompute` · sft 짝)는 **기록된 `rule` 로** 다시 낸다(옛 산출을 새 규칙으로 떨어뜨리지 않음 — 없음 ≠ 통과 원칙은 `rule` 칸이 있을 때 `vs_plain` 없음에만).
- **시간**: 평문 bf16 한 벌 — 한 장 6,285 줄 246초 ㉡ → 8장 분담이면 순위당 최대 약 6,285 줄(묶음 4개 · 순위 0) ≈ 4~5분 + 적재 ㉠ 어림. 점검과 학습 run 이 **각각** 한 번(학습 run 의 (ⅱ) 는 그 run 의 학습 경로를 재는 것이라 점검에서 건너뛸 수 없음). 메모리: bf16 12B 약 24GB(학습 모델 · 옵티마이저 상태가 없을 때) ㉠.
- **실패 문구**: 「학습 경로 채점이 같은 init 을 평문 bf16 으로 잰 값과 비트로 다릅니다(같은 자료형 · 같은 배치 구성끼리라 자료형 잡음이 아님) — 분할 · LoRA 감쌈 · 머리 모음 경로의 채점 결함이라 도구 결함으로 보고합니다」. tool.toml `preflight_check_failed` 회복 문구는 그대로(§15.38 ④-7 과 같음).
- **첫 GPU 실측 규칙**: 구현 뒤 첫 8장 실가중치(지시 반입본 · probe v2)에서 비트 같지 않은 줄이 나오면 판정식을 넓히지 말고 원인(커널 비결정 · 묶음 배정 차이)을 실측과 함께 장부에 올린다(§42.16 「조용히 넓히지 않음」과 같은 규칙).
- **판**: (가)와 같은 까닭으로 판 안 정정(판정이 새 산출에만 걸리고 `rule` 칸이 옛 산출의 뜻을 지킴). 다른 길(점검이 평문 bf16 점수를 산출에 남겨 학습 run 이 다시 재지 않게)은 `sft_preflight` · `cpt_preflight` 타입에 파일이 늘어 types.toml 변경이 필요해 고르지 않음(4~5분 절약뿐).
- **시험(test-engineer)**: 양성(학습 경로 = 평문 → 통과) · 음성(학습 경로 줄 하나의 점수에 1 ulp → 거부 · 순위 하나의 묶음 배정 어긋남 → 거부) · `rule` 칸 없는 옛 report 를 사후 검사가 옛 규칙으로 통과시킴 · (가) 상수 대조(0.02).
- **영향받는 도구**: 공용 엔진 `packages/pmodel-train`(forget · probescore) · cpt · sft 사본. types.toml · 레시피 · config 불변.

### 15.44 계약 문안 — 명령 `graft`(어댑터 이식 — R2 지식 이식 탐침)(2026-12-02 — contract-designer · 사람 결정 D2-0914(D2-0911 Q3 「R2 병행」 · 도구 T4) · 구현 §15.45 · 계약 질문 처리와 레시피 실단계 §15.46)

**① 왜 새 명령인가 ㉠(tool.toml 대조).** 「어떤 init 에서 학습한 LoRA 어댑터를 **다른** init 에 얹는」 명령이 없다: cpt(`train` · `stable` · `pretrain` · `preflight`)와 sft(`train` · `train-part` · `train-keep` · `preflight`)는 학습하면서 자기 init 에 병합하고, 어댑터를 입력으로 받는 역할이 없다 · ckpt(`fetch` · `import` · `gate`)는 봉인 단계 도구 · eval 은 병합 가중치만 읽는다(`model` · `model_native` — 어댑터 적재 길 없음, D2-0900). 그래서 R2 는 계약 변경 없이는 배선할 수 없다.

**② 자리 = cpt(최소 변경).** ⓐ 어댑터가 cpt 산출(`cpt-pilot-lora-base-gemma-4-12b` final — `adapter/` · checkpoint.json `training` 이 cpt 꼴)이라 산출의 `training` 칸을 그대로 이어 쓸 수 있다(types.toml `checkpoint_hf` 주석 — `training` 두 꼴: sft 꼴은 `kind` 를 요구해 sft 가 내면 꼴이 갈림) ⓑ 병합 함수(`pmodel_train.lora.merge_weight` — fp32 로 더해 bf16 저장)와 사후 검사(`checkpoint.lora_merged` · `checkpoint.lora_adapter_shape`)가 이미 있다 ⓒ **types.toml 변경 없음**: 산출의 checkpoint.json `init.from_content_id` = 얹을 init(지시)이면 `checkpoint.lora_merged`(병합본 = init + (alpha ÷ r)·B·A · 대상 밖 텐서 = init 바이트)가 그대로 뜻이 맞는다. 고르지 않은 길: eval 어댑터 적재(T3 — vLLM 의 Gemma-4 LoRA r256 지원 조사 · 두 엔진 · 타입 변경이 필요해 한 회차 이상) · sft 새 명령(`training` 꼴이 갈림) · ckpt(봉인).

**③ tool.toml 선언(구현자가 옮김 — 이 회차는 tool.toml 을 고치지 않음).**
- `[tool].commands` 에 `graft` 를 더함. 새 `[[consumes]]` 역할 `adapter`(타입 `checkpoint_native` · `commands = ["graft"]` · 권리 전파 · parents 역할 `adapter`). 기존 역할 `init`(`checkpoint_hf`)과 산출 `final`(`checkpoint_native`)의 `commands` 에 `graft` 를 더함. 파라미터 없음(설정 키 없음 — 저장 자료형은 init 의 `dtype` 을 따르는 계약 상수).
- **판**: 더하기만(기존 명령의 출력 규칙 · 바이트 불변) → 판 4 보강, `contract_version` 그대로 · `[compat]` 이 기존 명령의 끝난 산출을 덮는지 확인(소스 지문 변경 — §15.43 ③ 과 같은 확인).

**④ precheck(전수).**

| 이름(구현자가 다듬음) | 검사 | 실패 |
|---|---|---|
| `inputs.adapter_present` | `adapter` 의 checkpoint.json `training.method = lora` · `adapter_sha256` 있음 · `adapter/adapter_model.safetensors` 의 sha256 = 그 값 · `adapter_config.json` 이 PEFT 꼴. 병합 평균(`merged` — `adapter_sha256` null) · 전체 학습 산출은 거부 | `input_invalid` → 〔§15.46 ②〕 `graft_input_invalid` |
| `edges.graft_fit` | 두 checkpoint.json 의 `arch` · `model_family` · `params` 같음 · 어댑터 열쇠 집합 = init 가중치에서 `training.lora.targets` 로 고른 층 × {A, B} · 모양 (r, d_in) · (d_out, r)(`checkpoint.lora_adapter_shape` 와 같은 함수를 init 에 대고) · **토큰 id 표 같음** = 두 `tokenizer/tokenizer.json` 의 `model.vocab` 과 `added_tokens` 의 (id, 글) 집합이 같음(병합 규칙 · 후처리 · 대화 틀은 달라도 됨 — 차이 수는 measure) · 〔§15.46 ①〕 **모델 config 값 같음** = 어댑터를 학습한 init(출력 루트에서 `init.from_content_id` 로 찾음)과 이 init 의 `model/config.json` 을 JSON 값으로 대조(`_name_or_path` · `transformers_version` 뺌 — 못 찾으면 판정 없이 measure null + 알림) | `input_invalid` → 〔§15.46 ②〕 `graft_input_invalid` |
| `edges.graft_other_init` | `adapter` 의 `init.from_content_id` ≠ `init` 의 content_id(같으면 그 산출의 `model/` 이 이미 병합본) | `input_invalid` → 〔§15.46 ②〕 `graft_input_invalid` |
| 권리 · 철회 | 두 입력 모두 권리 전파(spine 공통) | 공통 |
| `env.disk_free` | 출력 자리에 init `model/` 크기 × 1.1 이상(Gemma-12B 약 24GB ㉠ — `model-ckpt.gemma-4-12b-it` 샤드 다섯) | 공통 |
| 출력 자리 | 공통(불변 산출 자리 · manifest 마지막) | 공통 |

- 지금 재료 ㉠: 기반 CPT final 토크나이저(= 기반 반입본)와 지시 반입본은 어휘 262,144 · added 24 가 같고, 병합 규칙이 한 줄 다름(기반에만 1개 — 514,668 대 514,667) · 후처리 다름(기반은 BOS 를 붙임 — 지시는 틀이 붙임) · `model/config.json` sha256 은 지시 반입본 = 기반 반입본(0e619b45…)이고 CPT 내보내기와는 다름(§42.25 의 Gemma 재저장 차이) → 위 검사는 통과하고 config 는 init 것을 쓴다.

**⑤ 처리.** 대상 층마다 `bf16(fp32(W_init) + (alpha ÷ r) · fp32(B) @ fp32(A))`(cpt 병합과 같은 함수 · 층마다 흘려 써 한때 메모리 = 층 몇 개), 대상 밖 텐서는 init 바이트 그대로. init 의 `model/config.json` · (있으면) `model/generation_config.json` · `tokenizer/`(대화 틀 포함) · `tokenizer-audit.json` 을 **바이트 그대로** 복사, `adapter/` 는 `adapter` 산출에서 바이트 그대로. checkpoint.json = init 의 `format` · `arch` · `model_family` · `params` · `dtype` · `tokenizer_line` · `declaration` · `bos` + `init{mode: "continued", from_content_id: <init>}` · `step` · `tokens_seen` = 어댑터 산출의 값(증분이 배운 양) · `training` = 어댑터 산출의 `training`(cpt 꼴 그대로) + 생산자 고유 칸 `graft{adapter_from: <adapter content_id>, adapter_init: <adapter 의 init.from_content_id>}`. manifest `tokenizer_line`(·있으면 `chat_line`) = init 의 값. 그래서 eval 은 A0m(지시 반입본)과 같은 토크나이저 · 틀 · BOS · 생성 설정으로 잰다(`docs/tools/sft.md` §42.17 `evcond-1` 짝 성립).

**⑥ postcheck.** 타입 검사 `checkpoint.files_present` · `checkpoint.meta_shape` + 하류 요구 `checkpoint.tokenizer_line_matches` · `checkpoint.eos_preserved` · `checkpoint.lora_merged`(init = 지시) · `checkpoint.lora_adapter_shape` — 모두 지금 정의 그대로 맞음 · 도구 범위 `cpt.graft_carry`(복사한 파일 바이트 = init · `adapter/` 바이트 = 어댑터 산출 · `declaration` · `bos` = init).

**⑦ measure `cpt.graft`(보고)**: `{adapter_from, adapter_init, init, targets, tensors_merged, tensors_copied, tokenizer{vocab_same, added_same, merges_only_adapter_init, merges_only_init, post_processor_same}, delta_kept{median, min}, seconds}` — `delta_kept` = 층마다 ‖bf16(W + Δ) − W‖ ÷ ‖Δ‖(bf16 저장에서 증분이 얼마나 남았나 — D2-0899 의 「작은 증분이 bf16 저장에서 잘림」을 이식에서도 보이게). 판정 없음.

**⑧ 오류 · 회복 문구.** 〔§15.46 ② — 전용 이름 `graft_input_invalid` 로 대체〕 `input_invalid`: 「어댑터가 없는 산출(병합 평균 · 전체 학습)이거나, init 과 모양 · 토큰 id 표가 다르거나, 어댑터를 학습한 init 과 같은 init 입니다 — 어댑터를 가진 final 산출과 같은 계열 · 같은 어휘의 다른 init 을 줍니다」. `postcheck_failed`: 기존 문구.

**⑨ 레시피(주석 초안 — 구현 뒤 풂).** `cpt_graft_it_gemma` run `base_on_it`(adapter `cpt-pilot-lora-base-gemma-4-12b@approved` · init `model-ckpt.gemma-4-12b-it@gate_passed` → final `cpt-adapter-on-it-gemma-4-12b`) → `ev_cptit_transfer_gemma` run `transfer_tune` · `transfer_watch_{kmmlu_redux,kmmlu_pro,haerae,mmlu_pro}`(→ `ev-cptit-transfer-tune-gemma-4-12b` · `ev-cptit-transfer-watch-<묶음>-gemma-4-12b` — `ev_sft_pilot5_it_gemma` 와 같은 묶음 · 잎, 견줌 = A0m). 흐름 research 에도 주석 두 줄. 풀 때 레시피 시험(산출 이름 · 생성 잎 = A0m 과 같음 · 모델 = 이식본) 대조를 test-engineer 가 더함.

**⑩ 해석 주의(판정 밖).** 증분은 기반 가중치에 대해 배운 것이라 지시 가중치 위에서는 지시 후처리 증분과 겹친다(같은 기반에서 갈라진 두 모델의 증분 더하기 가정). 299 가 A0m 보다 오르면 「사전학습 지식이 지시 모델로 옮겨짐」(R3 쪽 근거), 같거나 떨어지면 「지식 없음」과 「간섭」이 섞여 가르지 못한다 — 감시 넷이 함께 크게 떨어지면 간섭 쪽. 문턱은 두지 않음(보고 — 판단 사람).

**⑪ 시험(test-engineer).** tiny 두 init(같은 구조 · 다른 가중치)과 한쪽에서 학습한 어댑터: 병합본 = 다른 init + 배율 · B · A(CPU 독립 계산) · 대상 밖 · 복사 파일 바이트 · 음성(병합 평균 입력 · 어휘 다름 · 모양 다름 · 같은 init → `input_invalid`) · measure 칸. 영향받는 도구: cpt(새 명령) · 공용 엔진 없음(병합 함수 재사용).

### 15.45 구현 기록 R2-graft(2026-12-03 — tool-builder · 사람 결정 D2-0940 ① · 계약 본문 §15.44 는 바꾸지 않음)

- **구현한 것**(§15.44 ③~⑦): 명령 `graft` — `graft.py`(시작 전 검사 · 샤드 흘려 쓰기 병합 · checkpoint.json · 종료 검사) · `params.py`(입력 `adapter` · 학습 파라미터 다섯 `train`·`schedule`·`training_method`·`gpus`·`gpu_memory_gb` 를 **명령별 필수**로 — pydantic 검증 문맥 `{"command": …}`, 문맥 없음 = 학습 명령이라 거부·통과 집합 불변, sft `export-adapter` 와 같은 장치) · `checks.py`(산출 역할 `graft → final` · parents = init · adapter · 정체에서 null 학습 칸을 뺌 · 단독 재검사가 resolved_config 의 명령으로 갈래) · `cli.py`(명령 줄) · `knobs.py`(손잡이 `graft_break:no_scale|carry|kill_after_shard:<N>`) · `tool.toml`(명령 · 입력 `adapter` · 입력 `train` 에 학습 넷 `commands` · `final` parents 의 train/adapter 선택 · `cpt.graft_carry` · precheck 셋 · measure `cpt.graft` · 생성 표).
- **병합 방식**: init 의 safetensors 샤드마다 **머리 바이트를 그대로** 쓰고 텐서를 자료 위치 순서로 흘려 씀 — 대상 층(어댑터 lora_A 가 있는 모듈의 `.weight`)은 공용 엔진 `lora.merge_weight`(fp32 가산 → bf16 — cpt·sft 병합과 같은 함수), 나머지는 바이트 그대로. 그래서 샤드 이름·색인(`model.safetensors.index.json`)·대상 밖 텐서가 init 과 바이트 같고, 한때 메모리 = 텐서 몇 개. CPU 만 씀(같은 기계 두 번 = 같은 바이트 — tiny 시험 · 실물은 한 번만 잼).
- **설계 범위 안의 결정**(장부 기록 요청): (가) init 의 `model/` 안 safetensors 밖 파일은 **모두** 바이트 그대로(계약 ⑤ 의 config · generation_config 에 샤드 색인이 더해짐 — 없으면 샤드 다섯을 읽지 못함) (나) 저장 자료형은 bf16 대상 층만 구현(merge_weight 가 bf16 을 냄 — 다른 자료형 대상 층은 `edges.graft_fit` input_invalid) (다) measure `cpt.graft` 는 graft 산출에만 — 학습 명령 measures.json 에는 칸을 더하지 않음(끝난 산출의 단독 재검사 `artifact.measures_present` 불변) · graft 산출은 학습 measure 이름을 모두 null 로 싣되 `cpt.wall_seconds`·`cpt.peak_rss_mb`·`cpt.test_knobs` 는 채움 (라) `cpt.graft` 에 계약 ⑦ 밖 칸 셋 — `tokenizer.vocab_size{adapter_init, init}` · `config{same, diff_keys, ignored}`(아래 ⑥) · `delta_kept.zero_delta_layers`(Δ = 0 층 수 — 비율에서 뺌) · `seconds` = 병합(대상 층 셈 + 바이트 복사) 벽시계 초 (마) `env.disk_free` 어림 = init `model/` + 어댑터 + 토크나이저 바이트 × 1.1 (바) graft 의 시드 = 없음(derivation_key seed null — 학습 없음).
- **계약과 다른 점 · 계약 질문**(contract-designer 몫 — 고르지 않음): ① 조율 지시의 「모델 config 의미 대조(`_name_or_path` 제외)」는 계약 ④ 에 없음 — 구현은 `edges.graft_fit` 안에서 **어댑터를 학습한 init**(출력 루트에서 `init.from_content_id` 로 찾음)의 `model/config.json` 과 이 init 의 것을 JSON 값으로 대조(`_name_or_path`·`transformers_version` 뺌), 다르면 input_invalid · 못 찾으면 판정하지 않고 measure null + 알림. 어댑터 산출 자신의 config.json 은 학습 도구가 다시 저장해 꼴이 달라(Gemma `per_layer_config` 대 `global_head_dim` — §42.25) 대조 재료로 쓰지 않음. 선택지 (a) 계약 ④ 에 이 대조를 적음 (b) 대조를 빼고 measure 만 (c) 못 찾음도 거부. 추천 (a) — 지금 재료에서 통과(값 같음 ㉠)하고 다른 계열 config 를 막는 마지막 자리. ② 메타 칸 이름: 계약 ⑤ 그대로 `training.graft{adapter_from, adapter_init}`(조율 지시의 `grafted_from` 이름은 쓰지 않음). ③ 오류 ⑧ 문구: `input_invalid` 의 회복 문구는 모든 명령이 함께 써서 바꾸지 않고, graft 안내를 메시지 꼬리에 붙임 — 화면의 「다음:」 줄은 여전히 공용 문구(「차단 적용 계보·EOS 종결…」)라 graft 에는 어긋남. 선택지 (a) `[errors]` 에 graft 전용 오류 이름(`graft_input_invalid` 류)을 더함 (b) 공용 문구를 넓힘 (c) 그대로. ④ checkpoint.json 에 어댑터 산출의 `schedule`(`phase_at_end = anneal`) 칸을 싣지 않음(계약 ⑤ 목록 그대로) — 이 산출을 다른 cpt 학습의 init 으로 쓰면 `params.no_rewarm` 이 볼 칸이 없음(지금 그런 배선 없음 — 보고만).
- **실측**(㉠ 2026-12-03, 그림자 출력 루트 `work/graft/shadow/output` — 입력 셋은 링크, 진짜 output 에 쓰지 않음): 입력 adapter = `cpt-pilot-lora-base-gemma-4-12b` 8fb02d56e4a7(r256 · alpha 512 · all_linear), init = `model-ckpt.gemma-4-12b-it` 42dc1e07b726 → 산출 4ede691b59aa. 시작 전 검사 통과(토큰 id 표 같음 · 병합 규칙 어댑터 쪽에만 1 · 후처리 다름 · config 값 같음). 대상 층 328 병합 · 그대로 338 · 샤드 5 · 병합 159.6초 · 산출까지 벽시계 322초(종료 검사 — 대상 층 전부 다시 셈 · 파일 해시 — 와 manifest 포함) · 최대 상주 메모리: 병합까지 4.2 GB, 종료 검사 포함 49.4 GB(safetensors 매핑 페이지 포함 — 한 프로세스) · 사용자 CPU 5,539초. `delta_kept` 중앙값 1.011 · 최소 1.001(증분이 bf16 저장에서 잘리지 않음 — 1 을 조금 넘는 것은 반올림 잡음). 음성: 어댑터를 학습한 init(기반 반입본)에 다시 얹으면 `edges.graft_other_init` 로 멈춤. vLLM 0.28(GPU 한 장 · 적재 68초): 이식본이 뜨고 네 질문 모두 턴 끝에서 멈춤(지시 반입본과 같은 끝 토큰 1·106), 답이 말이 됨 — 짧은 글 셋의 토큰당 NLL 이식본 8.34·6.73·5.69 대 지시 반입본 8.60·6.62·5.51(손으로 쓴 세 문장 — 판단 재료 아님, 보고만).
- **시험**(㉠): 새 `tests/test_cpt_graft.py` — 빠른 7(학습 명령 정체 골든 넷 = HEAD 코드 값 · 명령별 필수 · graft 의 학습 파라미터 거부 · tool.toml 배선 · 토큰 id 표 · 대상 층 없음/모양 다름/arch/자료형 · checkpoint.json 칸) · CPU 5(이식 전 경로 — 병합본 = merge_weight 비트 같음 · 독립 셈 bf16 한 칸 안 · 대상 밖 = init · 복사 파일 바이트 · measure · 단독 재검사 / 두 번 = 같은 content_id · 샤드 쓴 뒤 SIGKILL → 다시 = 같은 content_id / 음성 넷 같은 init · 전체 학습 final · 어휘 다름 · 모양 다름 + 학습 파라미터 / 손잡이 no_scale → `checkpoint.lora_merged` · carry → `cpt.graft_carry`). 기존 cpt 빠른 묶음 전후 같음(217 → 224 통과, 새 7).
- **호환**: 학습 명령의 params 해시 · resolved_config 바이트 · measures.json 이 그대로(위 골든 — 소스 지문만 바뀜) → `[compat]` compatible_from = 1 유지. 산출 골든(㉠ `work/graft/compat_golden.py` — 같은 fixture 의 train 전체·LoRA 를 `git archive HEAD`(0604311) src 와 이 회차 src 로): final·trace content_id 넷 모두 같음. cpt 느린 묶음 57 통과 · 실패 2(`test_cpt_c1` legacy · `test_cpt_c2` v3 바이트 골든 — HEAD 사본에서도 같은 실패, 환경 몫).
- **데이터 검증**(data-engineer — 제품 코드 import 없는 독립 구현, 스크립트 `work/graft/de/`): 실물 산출 4ede691b59aa 전 항목 통과 — manifest 15 파일 수지 · 복사 파일·샤드 머리 바이트 = init · adapter/ = 어댑터 산출 · 대상 층 328 전수 다시 셈 불일치 0 · 대상 밖 338 전수 바이트 같음 · 음성(지시 그대로 아님 · 기반 + 증분과 다름) · checkpoint.json·parents · delta_kept 소수 끝자리까지 같음 · 저장 변화와 Δ 의 코사인 중앙 0.988(최소 0.951 — 반올림 잡음). 참고: 산출 rights.evaluate = poc_only(어댑터 쪽이 poc_only — 둘 중 엄격한 쪽).
- **v1 에서 가져온 것/버린 것**(D2-0054 — 다시 읽은 v1: `/home/dsm/repo/tools/eval/chat_vector.py`, 분석 `docs/research/2026-11-21_v1-merge-analysis.md`): 가져옴 — v1 `cv10`(사전학습 + (지시 − 기반) = 지시 + (사전학습 − 기반))과 같은 식(이 명령은 사전학습 − 기반 = LoRA 증분) · 서빙 설정(config · 생성 설정 · 토크나이저 · 틀)을 **지시 쪽 것**으로(v1 주석 「base 것을 쓰면 안 멈춘다」) · fp32 로 셈해 bf16. 버림 — 세 모델 전체 텐서를 메모리에 올려 한 파일로 저장 → 샤드 흘려 쓰기 · 산출 폴더를 생성 설정 없이 바로 서빙(v1 병합 셋 추출 실패 76~100% 의 원인 후보) → init 의 파일 바이트 복사 + `cpt.graft_carry` + 끝 토큰 검사 · 텐서마다 노름비 배율(`scaled` — 정의 불명, v1 에서 추출 실패 99.7%) → 계약 식 그대로, 희석은 `delta_kept` 로 보고만.

### 15.46 계약 질문 처리 — graft 구현 보고 §15.45 ①~④ · 레시피 R2 실단계(2026-12-03 — contract-designer · 사람 결정 D2-0940 ① · 조율자 지시 「R2 이식 배선 풀기」 · 이 절이 §15.44 와 겹치면 이 절이 이김)

**① 모델 config 의미 대조 → (a) 계약에 올림.** §15.44 ④ 표의 `edges.graft_fit` 에 다음을 더한다(구현 그대로 — 코드 변경 없음): **어댑터를 학습한 init**(출력 루트에서 `adapter` 의 `init.from_content_id` 로 찾은 산출)의 `model/config.json` 과 이 `init` 의 `model/config.json` 을 JSON 값으로 대조한다 — 뺄 칸 `_name_or_path` · `transformers_version`(저장 도구 꼬리표). 다르면 `input_invalid`(새 이름 — 아래 ②의 `graft_input_invalid`), 어댑터의 init 을 출력 루트에서 못 찾으면 판정하지 않고 measure `cpt.graft.config = null` + 알림 한 줄(그 init 이 다른 기계에서 왔을 수 있음 — 거부하면 재현이 막힘). 어댑터 산출 **자신**의 `model/config.json` 은 대조 재료가 아니다(학습 도구가 다시 저장해 꼴이 다름 — §42.25 의 Gemma `per_layer_config` 대 `global_head_dim`). 까닭: 지금 재료에서 통과(값 같음 ㉡ §15.45 실측)하고, 토큰 id 표·모양이 같아도 구조 설정(층 종류·소프트캡·rope)이 다른 init 에 얹는 일을 막는 마지막 자리다.

**② graft 전용 오류 이름 → (a) `graft_input_invalid` 를 더함.** 공용 `input_invalid` 의 회복 문구(「차단 적용 계보·EOS 종결…」)는 학습 자료 입력의 뜻이라 graft 화면의 「다음:」 줄이 어긋난다. `[errors]` 에 한 줄을 더하고 graft 의 시작 전 검사 셋(`inputs.adapter_present` · `edges.graft_fit`(①의 config 대조 포함) · `edges.graft_other_init`)이 이 이름으로 실패한다. 학습 명령의 오류 이름·문구는 그대로(산출 바이트 무관 — 오류는 manifest 밖).
```toml
graft_input_invalid = { class = "input", exit = 2, recovery = "graft 의 두 입력이 맞지 않습니다. adapter 는 어댑터(adapter/)를 가진 LoRA final 산출이어야 하고(병합 평균 merged·전체 학습 산출은 안 됨), init 은 그 어댑터를 학습한 init 과 다른 체크포인트이면서 구조(arch·params·config 값)·대상 층 모양·토큰 id 표가 같아야 합니다. 메시지의 검사 이름(어댑터 없음·모양·토큰 표·config·같은 init)을 보고 레시피 cpt_graft_* 의 consumes 를 고칩니다" }
```
- 코드 몫(tool-builder cpt — 짧은 회차): `errors.py` 사본 · 세 검사의 오류 이름 · `toolspec --sync-copies` · 시험(음성 넷이 `graft_input_invalid` 로 멈춤 — 지금 `input_invalid` 를 단언하는 `tests/test_cpt_graft.py` 기대값을 같은 커밋에). 판 4 보강 그대로(`contract_version` · `[compat]` 불변 — 학습 명령 산출 바이트 무관). **graft run 이 돌고 있지 않을 때 커밋**(소스 지문 — `[compat]` 은 `compatible_from = 1` 이 도구 전체라 graft 산출도 「끝남(호환)」으로 남음 ㉠ tool.toml `[compat]` 에 `commands` 없음).
- 이 회차의 레시피 실단계(③)는 지금 이름(`input_invalid`)으로도 돈다 — 오류 이름은 열쇠 밖.

**③ checkpoint.json 의 `schedule` 칸 → 싣지 않음 유지(계약 ⑤ 그대로).** graft 산출은 「어댑터 학습 일정의 이어가기」가 아니라 다른 init 위의 새 조합이다 — init(지시 반입본) 가중치는 이 파이프라인에서 바닥까지 내린 적이 없고, `params.no_rewarm` 의 뜻(바닥까지 내린 가중치를 다시 예열하지 않음 — §15.4)이 그대로 옮겨지지 않는다. 그래서 이 산출을 다른 cpt 학습의 init 으로 쓰면 `rewarm_problem` 이 「schedule 칸 없음 → 알 수 없음 → 통과」(§15.14 와 같은 길)로 둔다. 지금 그런 배선은 없다(R3 출발은 지시 반입본 — D2-0940 ①). R3 가 graft 산출에서 출발하게 되면 그때 init 일정 규칙을 계약으로 정한다(보고만).

**④ measure `cpt.graft` 의 계약 밖 칸 → 계약으로 올림.** §15.44 ⑦ 의 칸에 구현의 셋을 더한 꼴이 정본: `tokenizer.vocab_size{adapter_init, init}` · `config{same, diff_keys, ignored}`(①의 대조 — 못 찾으면 null) · `delta_kept.zero_delta_layers`(Δ = 0 층 수 — 비율에서 뺌) · `seconds` = 병합(대상 층 셈 + 바이트 복사) 벽시계 초. tool.toml measure 줄(㉠ 278행)이 이미 이 꼴 — 문서만 맞춤. 판정 없음.

**⑤ 레시피 실단계(§15.44 ⑨ 의 주석 초안을 풂).** `cpt_graft_it_gemma` run `base_on_it`(adapter `cpt-pilot-lora-base-gemma-4-12b@approved` — 지금 8fb02d56e4a7 · init `model-ckpt.gemma-4-12b-it@gate_passed` — 지금 42dc1e07b726 → final `cpt-adapter-on-it-gemma-4-12b`) · `ev_cptit_transfer_gemma` run 다섯(`transfer_tune` · `transfer_watch_{kmmlu_redux,kmmlu_pro,haerae,mmlu_pro}` → `ev-cptit-transfer-tune-gemma-4-12b` · `ev-cptit-transfer-watch-<묶음>-gemma-4-12b` — `ev_sft_pilot5_it_gemma` 와 같은 묶음·잎, 견줌 = A0m `a0-gen-tune.gemma-4-12b-it` · `a0-gen-watch-<묶음>.gemma-4-12b-it`) · 흐름 research 에 두 단계. 파라미터 없음 — config 를 읽지 않음(열쇠 = 두 입력 content_id + 도구 판). 어느 학습 단계도 이 산출을 받지 않음(보고용 — R3 판단 재료).
- **권리**: 산출 `rights.evaluate = poc_only` ㉠(data-engineer 보고 — 어댑터 쪽 `cpt-pilot-lora-base-gemma-4-12b` 의 evaluate = poc_only ㉠ manifest, init 쪽은 allow, 둘 중 엄격한 쪽). 평가 단계에서 걸리지 않는다: eval 의 `rights.evaluate_allowed` 는 **deny 만** 막고(㉠ `tools/eval/src/pmodel_eval/checks.py` — 평가 묶음·예시·비병합 기반/어댑터의 evaluate = deny 일 때), spine 목적 검사(`rights.purpose_problems` — 입력 `[[consumes]].action = "evaluate"`)는 **배포 목적(deploy)에서만** poc_only 를 막는다. 지금 `project.purpose = poc`(config — D2-0002) → 통과. 선례: 같은 어댑터의 병합본 `cpt-pilot-lora-base-merged-gemma-4-12b`(같은 poc_only 계보)를 이미 생성 채점했다(레시피 `ev_*` 의 `model_native` 다섯 ㉠). 목적을 deploy 로 바꾸면 이 채점 다섯이 `rights_purpose_blocked` 로 멈추는 것이 계약상 바른 결과다(배포 목적에서는 시범 전용 권리를 쓴 가중치를 재지 않음) — 산출 결과(eval_results)도 poc_only 를 물려받아 배포 보고에 오르지 않는다.
- 실행 순서: `pmodel run cpt_graft_it_gemma`(CPU 약 6 분 · 최대 상주 메모리 약 50 GB · 디스크 약 26 GB ㉡ §15.45 실측 — GPU 를 쓰지 않으므로 GPU 사슬과 겹쳐 돌 수 있음. 단 cpt 소스를 바꾸는 커밋(②)과는 겹치지 않게) → `pmodel decide` 승인 → `pmodel run ev_cptit_transfer_gemma --run transfer_tune`(299 먼저 — 한 장 약 12 분 ㉢ 레시피 N3 머리 주석) → 감시 넷(장마다 하나 — 가장 긴 kmmlu_redux 약 63 분 ㉢ 같은 곳) → 승인 다섯.
- 해석은 §15.44 ⑩ 그대로(문턱 없음 — 사람이 R3 판단).

### 15.47 구현 기록 — graft 전용 오류 이름 `graft_input_invalid`(2026-12-03 — tool-builder · §15.46 ②)

- `tool.toml [errors]` 에 `graft_input_invalid`(회복 문구 = §15.46 ② 문안 그대로) · `errors.py` 사본(`toolspec.sync_copies` — `toolspec --check` 일치). graft 의 시작 전 검사 셋(`inputs.adapter_present` · `edges.graft_fit`(config 대조·토큰 표·모양·자료형 포함) · `edges.graft_other_init`)이 이 이름으로 실패. `inputs.boundary_recheck`(init 의 checkpoint_hf 경계 검사 — 학습 명령과 같은 함수)는 `input_invalid` 그대로.
- **설계 범위 안의 결정**: 실행 중 대상 층 대조 둘(대상 층 자료형 ≠ BF16 · 어댑터 대상 층 일부만 찾음 — 시작 전 검사 뒤에는 닿지 않는 지킴)도 `graft_input_invalid`(회복 문구가 graft 뜻) · init 샤드의 텐서 자리 끊김(파일 손상)은 `input_invalid` 그대로. 메시지 꼬리 `GRAFT_HINT` 는 그대로 둠(어느 입력을 바꿀지 메시지가 직접 말함 — 회복 문구와 겹치면 ux 검토로 지울 수 있음).
- 판·`[compat]` 그대로(오류는 manifest 밖). 시험 `tests/test_cpt_graft.py` 음성 넷의 기대 이름을 바꿈 — 빠른 7 · CPU 5(train-hf 인터프리터로) 모두 통과 ㉠.

### 15.48 계약 문안 — `graft` 차이 꼴(전체 가중치 차이 이식 — 사전학습 자료 재배합 시범)(2026-12-03 — contract-designer 배선 회차 CPR-w · 사람 결정 D2-0948 「기반 모델에 전체 파라미터 → 가중치 차이(사전학습 뒤 − 기반)를 공식 지시 모델에 이식」 · 구현 회차 C-delta 대기 · 이 절이 §15.44·§15.46 과 겹치면 이 절이 이김)

**① 왜 넓히나 ㉠.** 지금 `graft` 는 어댑터(`adapter/` 가 있는 LoRA final)만 받는다(§15.44 ④ `inputs.adapter_present`). 사람 결정 D2-0948 은 기반 모델을 **전체 파라미터**로 사전학습(LoRA 아님 — 지식 주입 용량)한 뒤 그 차이를 지시 모델에 얹는다 — 전체 학습 산출에는 어댑터가 없다. 같은 명령에 **입력으로 가르는 둘째 꼴**을 더한다(파라미터 없음 — 끝난 어댑터 이식 run `base_on_it` 의 열쇠·바이트 그대로). 고르지 않은 길: 새 명령(같은 처리·같은 산출 꼴인데 이름만 갈림) · sft·eval(§15.44 ② 와 같은 까닭).

**② 입력 — 셋(꼴은 입력 집합이 정함).**

| 역할 | 타입 | 뜻 |
|---|---|---|
| `trained`(새 · `commands = ["graft"]` · 선택 · 권리 전파) | `checkpoint_native` | 전체 파라미터 사전학습 산출(〔§15.50 ①〕 `training` 칸 없음 또는 `training.method = full` — types.toml `checkpoint_hf` 「공통 칸」) — 시범은 `final`(R2 대조가 어댑터 `final` 을 이식한 것과 짝 · `merged` 는 다음 갈래 후보) |
| `base`(새 · `commands = ["graft"]` · 선택 · 권리 전파) | `checkpoint_hf` | `trained` 를 학습한 init(= `trained` 의 checkpoint.json `init.from_content_id`) |
| `init`(기존) | `checkpoint_hf` | 차이를 얹을 체크포인트(지시 반입본) — 토크나이저·틀·생성 설정·config 는 이 init 의 바이트 그대로(§15.44 ⑤ 와 같음) |

- 꼴 가름: `adapter` 만 있으면 어댑터 꼴(지금 그대로) · `trained` 와 `base` 가 둘 다 있으면 **차이 꼴** · 그 밖(셋 다 · `trained` 만 · 아무것도 없음)은 `graft_input_invalid`.

**③ 처리(차이 꼴).** `init` 의 safetensors 샤드마다 머리 바이트를 그대로 쓰고 텐서를 자료 위치 순서로 흘려 씀(§15.45 와 같은 길): 부동소수 텐서마다 **`bf16(fp32(W_init) + (fp32(W_trained) − fp32(W_base)))`** — 차이는 fp32 로 셈하고(bf16 두 값의 차는 fp32 에서 정확 — 같은 자릿수 근처 두 값), 더한 뒤 **한 번만** bf16 으로 반올림(가까운 짝수). 대상 = 세 체크포인트에 같은 이름·같은 모양·bf16 으로 있는 텐서 전부(임베딩 포함 — 세 쪽 토큰 id 표가 같음을 ④ 가 확인). 부동소수가 아닌 텐서·버퍼는 init 바이트 그대로. 산출 꼴·복사 파일·checkpoint.json 은 §15.44 ⑤ 그대로이되 `step`·`tokens_seen`·`training` = `trained` 의 값(cpt 꼴 그대로 — `method = full`) + `training.graft{mode: "delta", trained_from: <trained content_id>, base: <base content_id>}` 〔§15.50 ② — `trained` 에 칸이 없으면 `{method: "full", graft{…}}` · `adapter_init` 칸 없음(값 = `base`)〕(어댑터 꼴의 `graft{adapter_from, adapter_init}` 와 같은 자리 — 어댑터 꼴은 `mode` 칸을 싣지 않아 바이트 그대로). `adapter/` 없음.

**④ precheck(차이 꼴 — 전수).**

| 이름 | 검사 | 실패 |
|---|---|---|
| `inputs.trained_full` | `trained` 의 checkpoint.json `training.method = full` 〔§15.50 ① — `training` 칸 없음 또는 `method = full`(공통 칸 규칙 · cpt 전체 학습 final 은 칸 자체가 없음)〕 · `adapter/` 없음(LoRA 산출은 어댑터 꼴로) | `graft_input_invalid` |
| `edges.delta_base_is_trained_init` | `trained` 의 `init.from_content_id` = `base` 의 content_id | `graft_input_invalid` |
| `edges.graft_other_init` | `init` ≠ `base`(같으면 차이를 자기 자신에 더함 = `trained` 의 bf16 사본) | `graft_input_invalid` |
| `edges.delta_fit` | 세 쪽의 `arch` · `model_family` · `params` 같음 · `model/` 텐서 이름 집합 · 모양 · 자료형이 셋 다 같음(㉠ 2026-12-03 지금 재료: 기반 반입본 · 지시 반입본 · 기반 LoRA 사전학습 내보내기 — 이름 666 개 셋 다 같음) · 토큰 id 표 같음(§15.44 ④ 와 같은 함수 — `base`·`init` 짝과 `trained`·`init` 짝) · 모델 config 값 같음 = `base` 와 `init` 의 `model/config.json` 을 JSON 값으로(§15.46 ① 과 같은 뺄 칸 — 이번엔 `base` 가 입력이라 출력 루트를 찾지 않음) | `graft_input_invalid` |
| 권리 · 철회 · `env.disk_free`(init `model/` × 1.1) · 출력 자리 | 공통(§15.44 ④ 와 같음) | 공통 |

**⑤ postcheck.** 타입 검사·하류 요구 그대로(`checkpoint.files_present` · `checkpoint.meta_shape` · `checkpoint.tokenizer_line_matches` · `checkpoint.eos_preserved` · `checkpoint.lora_merged` — `method = full` 이라 「해당 없음」 · `checkpoint.lora_adapter_shape` — 해당 없음) + 도구 범위 `cpt.graft_carry`(복사 바이트 = init — 차이 꼴은 `adapter/` 대조 대신 `adapter/` 없음) + 새 **`cpt.delta_merged`**(대상 텐서 전부를 세 입력에서 다시 셈 — 산출 = ③ 식 비트 같음 · 대상 밖 = init 바이트) + 새 **`cpt.delta_identity`**(양성 대조: 대상 텐서마다 `bf16(fp32(W_base) + (fp32(W_trained) − fp32(W_base)))` = `W_trained` 비트 같음 — 식과 자료형 처리가 맞는지의 자기 대조, 어긋난 텐서 수 0 이어야. 산출을 쓰지 않고 셈만).

**⑥ measure `cpt.graft`(차이 꼴 칸 — 어댑터 꼴 산출에는 이 칸들이 없음).** `{mode: "delta", trained_from, base, init, tensors_merged, tensors_copied, tokenizer{…§15.44 ⑦ 그대로}, config{same, diff_keys, ignored}, delta{zero_share, lost_share, kept{median, min}, norm_ratio{median, max}}, identity_mismatch, seconds}`(〔§15.50 ④〕 `delta` 에 `ratio_tensors` · `by_layer` · `worst` 를 더함 · 해석 주의의 「fp32 사본」 안건은 `zero_share` 쪽만) — `zero_share` = 대상 원소 가운데 `W_trained = W_base`(사전학습 산출의 bf16 저장에서 이미 사라진 갱신 — 전체 학습은 fp32 주 가중치를 **bf16 으로 낮춰 저장** ㉡ §13 저장 규칙) 몫 · `lost_share` = Δ ≠ 0 인데 산출 = `W_init` 인 원소 몫(이식의 bf16 반올림에서 사라짐) · `kept` = 텐서마다 ‖산출 − W_init‖ ÷ ‖Δ‖(§15.44 ⑦ `delta_kept` 와 같은 정의) · `norm_ratio` = ‖Δ‖ ÷ ‖W_base‖. **판정 없음**(보고) — 해석 주의: `zero_share`·`lost_share` 가 크면 「지식 없음」이 아니라 「정밀도로 잘림」일 수 있음(D2-0899 와 같은 현상의 전체 학습 쪽) → 보고에 함께 적고, 크면 다음 갈래(사전학습 산출의 fp32 사본 내보내기 — cpt 계약 다음 판 안건, 이 회차는 문안 없음)를 사람에게 올림.

**⑦ 오류.** 새 이름 없음 — `graft_input_invalid` 의 회복 문구에 한 문장 덧붙임(문구만 — 오류는 manifest 밖): 「차이 꼴(trained·base)은 전체 학습 final 과 그 학습의 init 을 함께 주고, init 은 그와 같은 구조·텐서 이름·토큰 id 표의 다른 체크포인트여야 합니다」.

**⑧ 판 · 호환.** 더하기만(입력 둘 · 검사 셋 · measure 칸) → **판 4 보강**(`contract_version` 그대로) — 어댑터 꼴과 학습 명령의 params 해시 · resolved_config · measures.json · 산출 바이트 불변(골든: `tests/test_cpt_graft.py` 의 어댑터 꼴 산출 content_id 가 HEAD 사본과 같음 + 학습 명령 골든 넷). `[compat]` compatible_from = 1 그대로. 커밋 조건: cpt run(특히 `cpt_graft_it_gemma`·사전학습)이 돌고 있지 않을 때 · `pmodel status` cpt 단계 전후 낡음 0.

**⑨ 구현 회차 C-delta(tool-builder cpt + test-engineer 분리 — 명세).** `tool.toml`: 새 `[[consumes]]` `trained`(`checkpoint_native`)·`base`(`checkpoint_hf`) — 둘 다 `commands = ["graft"]` · `required = false` · 권리 전파, 기존 `adapter` 를 `required = false` 로(꼴 가름은 시작 전 검사), `final` parents 에 `trained`·`base` 선택, precheck 넷 · postcheck 둘(`cpt.delta_merged`·`cpt.delta_identity` — 도구 범위) · measure `cpt.graft` 줄 · `graft_input_invalid` 문구. `params.py`: 입력 참조 두 칸(spine 이 넣음 · 없으면 dump 에서 빠짐 — 어댑터 꼴 열쇠 불변). `graft.py`: 꼴 가름 · 세 샤드 묶음을 같은 이름으로 흘려 읽기(샤드 나눔이 달라도 이름으로 찾음 — 한때 메모리 = 텐서 셋) · ③ 식(공용 엔진에 `delta_weight(w_init, w_trained, w_base)` — fp32 셈 → bf16 한 번) · measure 셈. **시험**(test-engineer): ⓐ tiny 세 체크포인트(같은 구조 — base 에서 전체 학습한 trained · 다른 가중치 init): 산출 = 독립 셈(CPU numpy fp32 → bf16 반올림) 비트 같음 · 대상 밖 · 복사 파일 바이트 · `cpt.delta_identity` 통과 ⓑ 음성 — trained 가 LoRA final · trained 의 init ≠ base · init = base · 텐서 이름 하나 다름 · 모양 다름 · 토큰 표 다름 · config 값 다름 → `graft_input_invalid` · 손잡이로 Δ 를 0.5 배 → `cpt.delta_merged` 실패 ⓒ `zero_share`·`lost_share` 를 손으로 만든 텐서로 확인(Δ 가 W_init 의 반 ulp 보다 작은 원소) ⓓ 어댑터 꼴 골든 불변 · 같은 입력 두 번 = 같은 content_id · 샤드 쓴 뒤 SIGKILL → 다시 = 같은 content_id ⓔ 실물 그림자(진짜 루트에 쓰지 않음): 사전학습 산출이 생기기 전에는 `trained` 대신 기반 LoRA 사전학습 `final`(전체 가중치가 병합돼 있음)을 손잡이로 「전체 학습 산출」처럼 넣어 세 쪽 이름·모양·자료형·시간·메모리를 잼(실 run 은 ④ 가 LoRA 를 거부 — 그림자 전용 손잡이). 어림 1 실작업일. 영향받는 도구: cpt(코드) · eval(코드 없음 — 산출 꼴이 어댑터 이식본과 같음) · types.toml 무변경.

**⑩ 레시피(이 회차 — 주석 초안 · 구현 뒤 조율자가 풂).** `cpt_graft_delta_it_gemma` run `relevance_on_it`(trained `cpt-pilot-full-relevance-gemma-4-12b@approved` · base `model-ckpt.gemma-4-12b@gate_passed` · init `model-ckpt.gemma-4-12b-it@gate_passed` → final **`cpt-delta-on-it-relevance-gemma-4-12b`**) — 레시피 로더가 consumes 역할을 tool.toml 과 대조해(새 역할 `trained`·`base`) 지금은 실단계로 못 둠. 하류 `ev_cptit_delta_gemma` run 다섯(`delta_tune` · `delta_watch_{kmmlu_redux,kmmlu_pro,haerae,mmlu_pro}` → `ev-cptit-delta-tune-gemma-4-12b` · `ev-cptit-delta-watch-<묶음>-gemma-4-12b`)은 실단계(입력 승인 전 막힘) — `ev_cptit_transfer_gemma`(R2 — 대조) 와 같은 묶음·잎. 판정(사람 결정 D2-0948 성공 문턱: 같은 문항 짝 비교 개선 > 0 · 한쪽 유의수준 0.1 · 감시 평균 −1%p 안)은 두 결과를 견주는 보고(조율자 — 판정 도구 배선 없음).


### 15.49 구현 기록 C-delta — `graft` 차이 꼴(2026-12-03 — tool-builder · 사람 결정 D2-0948 · 계약 본문 §15.48 은 바꾸지 않음)

- **구현한 것**(§15.48 ②~⑦·⑨): `params.py` — 입력 참조 `trained`·`base`(받지 않으면 dump 에서 빠짐 — `ADDED_PARAMS_OMIT_IF_DEFAULT`) · `TrainParams.graft_mode()`(adapter 만 = 어댑터 꼴 · trained·base 둘 = 차이 꼴 · 그 밖 = None). `checks.py` — `parents_of` 차이 꼴 = init·trained·base(선언 순서) · 학습 명령이 trained·base 를 받으면 `params.command_fit`. `graft.py` — 꼴 가름(`params.command_fit` · `graft_input_invalid`) · `precheck_delta`(④ 넷 + 공통) · `merge_delta_shards`(init 샤드 머리 바이트 그대로 · 자료 위치 순서로 흘려 씀 · trained·base 는 **이름으로** 찾음 · 큰 텐서는 1,677만 원소 조각으로 — 한때 메모리 = 조각 몇 개) · `graft_meta_delta` · `delta_postcheck`·`delta_merged_problems`(`cpt.delta_merged`·`cpt.delta_identity` 한 번 훑기로 둘 다) · `run_delta`. 공용 엔진 `pmodel_train.lora.delta_weight(w_init, w_trained, w_base)` = `bf16(fp32(W_init) + (fp32(W_trained) − fp32(W_base)))`(원소마다 셈이라 조각을 나눠도 바이트 같음) — 엔진 판 **tr-9 → tr-10**(`vendor release`·`sync` cpt·sft — 사본 셋 머리 두 줄 빼고 같음). `tool.toml` — `[[consumes]]` trained·base(graft 만 · 선택 · 권리 전파) · adapter `required = false` · final parents 에 trained·base(선택) · precheck 셋 · postcheck 둘 · measure `cpt.graft` 차이 꼴 칸 · `graft_input_invalid` 회복 문구 한 문장(§15.48 ⑦ 글 그대로) — `[parameters]` 는 `toolspec --write` 생성, errors.py·meaning.py 사본 맞춤. 시험 손잡이 `graft_break:delta_half`(Δ 를 0.5 배 — `cpt.delta_merged` 음성 대조) · `graft_break:shadow_lora_trained`(⑨ ⓔ 실물 그림자 전용 — trained 에 LoRA final 을 받고 산출 training 칸을 싣지 않음, 손잡이는 `cpt.test_knobs` 에 남고 열쇠 색인에 안 씀).
- **설계 범위 안의 결정**(장부 기록 요청): (가) `inputs.trained_full` 은 「training 칸 **없음** 또는 method = full」로 읽음 — types.toml checkpoint_hf 「하류가 읽어도 되는 공통 칸」(cpt 의 전체 학습 산출은 training 칸 자체가 없음 ㉠ `cli._lora_extra`). 글자 그대로(`method = full` 만)면 cpt 전체 학습 final 을 모두 거부함 (나) 산출 `training` = trained 의 training 칸이 있으면 그대로, 없으면 `{method: "full"}` + `graft{mode, trained_from, base}` — `checkpoint.lora_merged` 가 method 없는 dict 를 「full·lora 가 아님」으로 거부하므로 method 를 적음 (다) 대상 = 세 쪽 같은 이름·모양·**BF16** 텐서(그 밖은 init 바이트) · 대상이 하나도 없으면 `edges.delta_fit`·실행 중 `graft_input_invalid` (라) `lost_share` 의 분모 = 대상 원소 전부(`zero_share` 와 같은 분모 — 둘을 더하면 「이식에서 바뀌지 않은 원소 몫」) (마) measure `tokenizer` 는 base·init 짝(§15.44 ⑦ 꼴 그대로 — 열쇠 이름 `adapter_init` 도 그대로), trained·init 짝은 검사만 (바) `identity_mismatch` = 어긋난 **텐서** 수(⑤ 「어긋난 텐서 수 0」) (사) `env.disk_free` = init `model/` 바이트 × 1.1(④ 글 그대로 — 토크나이저 바이트 뺌) (아) 꼴을 못 가르는 입력 집합(아무것도 없음 포함)은 `params.command_fit` · `graft_input_invalid`(§15.48 ② 가 §15.44 를 이김 — 전에는 `param_invalid`, 기존 자기 시험 기대값을 같은 커밋에서 고침).
- **계약 질문**(contract-designer 몫 — 고르지 않음): ① §15.48 ② 표·④ `inputs.trained_full` 의 「`training.method = full`」 글 → 「training 칸 없음 또는 method = full」로 고칠지(구현은 후자 — 위 (가)) ② ③ 「`training` = trained 의 값(cpt 꼴 그대로 — method = full)」 — cpt 꼴 그대로면 칸이 없어 graft 칸을 달 자리가 없음 → 구현은 `{method: full, graft{…}}`(위 (나)) — types.toml cpt 꼴 주석(「전체 학습 산출은 training 칸 자체가 없음」)에 「graft 차이 꼴 산출은 {method: full, graft}」 한 줄을 더할지 ③ 조율 지시서의 `training.graft` 칸 목록에 `adapter_init` 이 있었으나 ③ 글(`{mode, trained_from, base}`)을 따름 — 넣을지(넣으면 값 = base 와 같음, 중복).
- **실측**(㉠ 2026-12-03, 그림자 출력 루트 `work/shadow-delta/root` — 입력 셋은 링크, 진짜 output 에 쓰지 않음 · 손잡이 `shadow_lora_trained`): trained = `cpt-pilot-lora-base-gemma-4-12b` 8fb02d56e4a7(LoRA r256 병합 가중치 — 「전체 학습 산출」 대역) · base = `model-ckpt.gemma-4-12b` ac00b06aee70 · init = `model-ckpt.gemma-4-12b-it` 42dc1e07b726 → 세 쪽 텐서 이름 666 개·모양·자료형 같음(시작 전 검사 통과) · 대상 666 · 그대로 0 · 샤드 5 · **병합 400초 · 전체 628초**(시작 전 검사 약 14초 + 병합 + 종료 검사 약 210초 — 네 벌 전수 다시 셈) · **최대 PSS 1.46 GB · 최대 RSS 1.57 GB**(조각 흘려 셈 — 어댑터 꼴 실측 4.2 GB 보다 작음) · `zero_share` 0.184 · `lost_share` 0.092 · kept 중앙 1.013(최소 1.001) · norm_ratio 중앙 0.0148(최대 0.0316) · identity_mismatch 0. 대역이 LoRA 라 `zero_share` 는 임베딩·정규화 등 LoRA 밖 텐서(Δ = 0)의 몫이고 전체 학습의 값이 아님. **`lost_share` 0.092 는 Δ ≠ 0 원소의 약 11%(0.092 ÷ 0.816)가 지시 반입본 위 bf16 반올림에서 사라진다는 뜻** — 전체 학습 실물에서도 같은 크기면 보고에 함께 올림(⑥ 해석 주의). 독립 대조(`tests/delta_probe.py check` — numpy 비트 연산, torch 안 씀): 대상 666 전부 산출 = 독립 셈 비트 같음 · 양성 대조 어긋남 0 · 텐서 이름 같음 · zero_share·lost_share 가 measure 와 같은 값 · init 과 바이트가 다른 텐서 328(LoRA 대상 층 수와 같음 — 나머지 338 은 Δ = 0 이라 init 바이트 그대로).
- **시험**(㉠): `tests/test_cpt_graft.py` 에 더함 — 빠른 5(어댑터 꼴 정체 골든 = HEAD 4aa3d37 코드 값 · 꼴 가름 일곱 갈래 · tool.toml 배선 · trained_full·메타 칸 · 가짜 safetensors 머리로 이름·모양·arch 다름) · CPU 6(`tests/delta_probe.py` 독립 셈 — 손으로 만든 텐서의 zero 1·lost 1(256 + 2⁻⁷ = 256)·공용 엔진 = 독립 셈·조각 나눔 같음 / tiny 세 체크포인트 산출 = 독립 셈 비트 같음·대상 밖·복사 파일·measure 의 zero_share·lost_share 가 독립 값과 같음·단독 재검사 / init = base 로 함수 직접 병합 = trained 바이트 / 두 번 = 같은 content_id · 샤드 쓴 뒤 SIGKILL → 다시 = 같은 content_id / 음성 다섯(LoRA final · base ≠ trained 의 init · init = base · 모양 다름 · 토큰 표 다름) / 손잡이 둘 `delta_half` → `cpt.delta_merged`, `carry` → `cpt.graft_carry`). cpt 빠른 묶음 229 통과·3 건너뜀, graft 묶음 24 통과(느린 포함, 151초). 계약·골든·음성 확장(config 값 다름·텐서 이름 하나 다름 실물 꼴 등)은 test-engineer 몫.
- **호환·골든**: 어댑터 꼴과 학습 명령의 params 해시 · resolved_config 바이트 불변(시험 `IDENTITY_GOLDEN`·`GRAFT_ADAPTER_IDENTITY`). 어댑터 꼴 산출 골든(㉠ scratch — 같은 fixture 에서 HEAD 사본 소스와 새 소스로 graft): content_id 같음 `8c3b2c94f435…` · 파일 11 개 sha256 같음 · measure `cpt.graft` 같음(seconds 뺌). 엔진 판 tr-10 은 학습 경로 바이트를 바꾸지 않음(delta_weight 더함 + forget.py 는 머리 sha256 만 — 본문은 D2-0916 의 손 고침 그대로) → `[compat]` compatible_from = 1 유지. sft 사본도 tr-10(소스 지문 바뀜 — sft `[compat]` 로 덮이는지 조율자가 `pmodel status` 로 확인).
- **v1 에서 가져온 것/버린 것**(D2-0054 — 다시 읽은 v1 `/home/dsm/repo/tools/eval/chat_vector.py`): 가져옴 — `cv10` 과 같은 식(사전학습 + (지시 − 기반) = 지시 + (사전학습 − 기반) · fp32 셈 → bf16) · 세 모델 텐서 이름 전수 대조(v1 도 이름 다르면 멈춤) · 설정·토크나이저는 지시 쪽 바이트(v1 「eos_token_id 가 다르다 — base 것을 쓰면 생성이 안 멈춘다」 → §15.44 ⑤ 그대로 init 의 파일). 버림 — 모델 전체를 메모리에 올려 한 번에 저장(v1 `save_file(tensors)`) → 샤드·조각 흘려 쓰기 · 덧셈 순서 `cpt + (it − base)`(이 명령은 계약 ③ 순서 `init + (trained − base)` — fp32 에서 순서가 다르면 비트가 갈릴 수 있음) · `cv05`·`scaled`(배율 — 계약 밖) · 산출 머리 `_merge.json`·절대 경로(→ checkpoint.json `training.graft`·manifest).
- **데이터 검증**(data-engineer — 제품 코드 import 없는 독립 구현, 스크립트 `work/shadow-delta/de/`): 그림자 산출 ca643a85d34a 다섯 항목 통과 — manifest 13 파일 수지 · 샤드 다섯 머리 바이트 = init · 복사 파일 = init · adapter/ 없음 · checkpoint.json 칸 · 666 텐서 전수(119억 원소) 산출 = 독립 셈 비트 같음 · 양성 대조 어긋남 0 · measure 넷 독립 재셈과 같음. 걱정 둘(보고): ① `lost_share` 는 층 번호로 갈림 — 16 층(0·1·6·7·12·13…)은 1.6~2.6%, 나머지 32 층은 9.6~20.3%(최악 layers.14.mlp.down_proj 33%) · 원인은 init(지시)이 base 에서 크게 벗어난 층(rms 비 3~4배)에서 bf16 칸 간격이 커져 같은 Δ 가 먹힘 → 한 숫자 요약이 층별 붕괴를 가림(층별 분해 칸은 계약 안건) ② `kept`·`norm_ratio` 의 중앙값·극값은 ‖Δ‖ > 0 인 텐서만(Δ = 0 텐서는 비율이 정의되지 않음 — 어댑터 꼴 `delta_kept` 와 같은 처리, 이 그림자에서 328/666) — measure 에 그 수를 싣는 칸은 없음(계약 ⑥ 칸 목록 그대로). kept > 1 은 bf16 반올림 잡음.
- **보고에 넘김**: 어댑터 꼴 `precheck_graft` 의 `target_dtype_problems` 호출이 `for` 안 `if not plan.failures` 아래(바로 앞에서 실패를 적어 늘 거짓) — 죽은 갈래(대상 층 BF16 아님은 실행 중 `merge_shards` 가 `graft_input_invalid` 로 잡음). 이 회차 범위 밖이라 고치지 않음(어댑터 꼴 바이트·열쇠 불변 유지).


### 15.50 계약 질문 처리 — graft 차이 꼴 구현 보고 §15.49 ①~③ · 층별 소실 칸 · 어댑터 꼴 자료형 검사(2026-12-03 — contract-designer · 사람 결정 D2-0948 · 배선 D2-0954 · 병합 D2-0957 · 이 절이 §15.48·§15.44 와 겹치면 이 절이 이김)

**① `inputs.trained_full` 의 글 — 「`training` 칸 없음 또는 `method = full`」로 확정(구현 §15.49 (가) 그대로).** 정본은 types.toml `checkpoint_hf` 주석의 「하류가 읽어도 되는 공통 칸」(training 없음 또는 method = full → 전체 학습)이고, cpt 의 전체 학습 final 은 `training` 칸 자체가 없다(㉡ 같은 주석 · ㉠ §15.49 `cli._lora_extra`). §15.48 의 「`method = full`」 글자 그대로면 D2-0948 이 넣을 `cpt-pilot-full-relevance-gemma-4-12b` 를 거부하므로 계약 글의 잘못이다. 거부 = `method` 가 `full` 이 아닌 값(`lora` → 어댑터 꼴로) · `adapter/` 있음. §15.48 ② 표·④ 표에 〔§15.50 ①〕 표시. tool.toml 의 `trained` 역할 주석은 이미 이 글(바꿀 것 없음).

**② 산출 `training` 칸 — `trained` 에 칸이 있으면 그대로 + `graft`, 없으면 `{method: "full", graft{mode: "delta", trained_from, base}}` 로 확정(구현 (나) 그대로).** 까닭: `graft` 칸을 달 자리가 필요하고, `checkpoint.lora_merged` 는 공통 칸만 읽어 `method` 없는 dict 를 거부한다 — `method = full` 은 공통 칸 규칙상 「칸 없음」과 같은 뜻이라 하류 판정이 바뀌지 않는다. types.toml `checkpoint_hf` 의 training 주석에 cpt graft 꼴 한 줄(어댑터 꼴 · 차이 꼴)과 이력 한 줄을 더함(주석만 — checks·requires 이름·뜻 그대로). `graft` 칸은 생산자 고유 — 하류(eval·sft)는 읽지 않는다(㉠ 2026-12-03 `tools/eval/src`·`tools/sft/src`·`packages/*/src` 에 `training.graft` 읽기 없음).

**③ `adapter_init` 칸 — 차이 꼴에는 넣지 않음으로 확정(§15.48 ③ 글 그대로 · 구현 그대로).** 값이 `base` 와 같다(`edges.delta_base_is_trained_init` 가 같음을 보장) — 같은 값을 두 칸에 적지 않는다. 조율 지시서(D2-0954 배선 회차)의 `training.graft` 칸 목록에 있던 `adapter_init` 은 이 글로 대체. `cpt.graft_carry` 의 차이 꼴 대조도 `{mode, trained_from, base}`(구현 그대로). 어댑터 꼴의 `graft{adapter_from, adapter_init}` 는 바이트 그대로.

**④ measure `cpt.graft.delta` 에 층별 분해 셋을 더함(추천 — 넣음).** 까닭 ㉠(§15.49 데이터 검증 — 그림자 실측): 전체 `lost_share` 0.092 가 층마다 1.6%~33% 로 갈림(지시 모델 가중치가 기반보다 큰 층에서 bf16 칸 간격이 커져 같은 Δ 가 먹힘) — 한 숫자가 「몇 층은 차이가 거의 안 얹혔다」를 가려 사람이 이식 결과를 잘못 읽을 수 있다. 판정 없음(보고) 그대로. 더하는 칸(차이 꼴 산출에만 — 어댑터 꼴·학습 명령 measures.json 불변):

| 칸 | 뜻 |
|---|---|
| `delta.ratio_tensors` | ‖Δ‖ > 0 인 대상 텐서 수 = `kept`·`norm_ratio` 의 중앙값·극값을 모은 텐서 수(Δ = 0 텐서는 비율이 정의되지 않아 뺌 — 어댑터 꼴 `delta_kept.zero_delta_layers` 와 같은 처리 · 뺀 수 = `tensors_merged − ratio_tensors`) |
| `delta.by_layer` | 묶음 목록 `[{group, tensors, elements, zero_share, lost_share, init_scale}]` — 묶음 = 텐서 이름에서 첫 `.layers.<n>` 까지의 앞부분이 같은 대상 텐서(㉠ Gemma-4-12B: `model.layers.0`~`model.layers.47` 48 묶음 · 664 텐서), 그런 앞부분이 없는 대상 텐서(㉠ 임베딩 · 마지막 정규화 — 2 개)는 `group = null` 한 묶음. 순서 = 앞부분 글자에서 층 번호 앞까지 → 층 번호(정수) → `null` 묶음 마지막. `zero_share`·`lost_share` 는 전체 칸과 같은 정의이되 분모 = 그 묶음의 대상 원소(묶음 `elements` 가중 합 = 전체 값 — 시험이 확인). `init_scale` = √(Σ W_init²) ÷ √(Σ W_base²)(묶음 안 대상 원소 — fp64 제곱합, 소실 원인을 같은 줄에서 보이게) |
| `delta.worst` | `lost_share`(분모 = 그 텐서 원소) 큰 대상 텐서 다섯 `[{name, lost_share, zero_share}]` — 같으면 이름 글자 순 · 대상이 다섯보다 적으면 있는 만큼 |

- 고르지 않은 길: 텐서 666 개 전부(measure 가 커지고 읽기 어려움 — 층 묶음과 최악 다섯이면 원인 층이 보임) · 분위만(어느 층인지 사라짐) · 층 번호만으로 묶기(다른 모델 계열에 비전 탑 등 `layers.<n>` 가 둘이면 섞임 — 그래서 앞부분째로 묶음).
- **해석 주의 고침(§15.48 ⑥).** `lost_share` 는 산출을 bf16 으로 두는 한 이식 식과 무관하게 남는 손실(Δ 가 W_init 칸 간격의 반보다 작은 원소) — `trained` 의 fp32 사본(§15.48 ⑥ 의 다음 갈래 안건)은 `zero_share` 만 줄이고 `lost_share` 는 줄이지 않는다. 그래서 그 안건은 `zero_share` 가 클 때만 올리고, `lost_share` 가 크면 숫자와 `by_layer`·`worst` 를 채점 결과와 함께 보고만 한다(배율로 Δ 를 키우는 길은 계약 밖 — §15.49 v1 `scaled` 를 버린 까닭).
- **tool.toml 선언 문안**(tool-builder 가 `[measures]` 의 `cpt.graft` 줄 차이 꼴 괄호 안 `delta{…}` 에 덧붙임): `ratio_tensors(‖Δ‖ > 0 인 대상 텐서 수 — kept·norm_ratio 를 모은 수), by_layer[{group(이름의 첫 .layers.<n> 까지 — 없으면 null), tensors, elements, zero_share, lost_share(분모 = 묶음 대상 원소), init_scale(‖W_init‖ ÷ ‖W_base‖)}](§15.50 ④ — 층 번호 순, null 마지막), worst[{name, lost_share, zero_share}](lost_share 큰 대상 텐서 다섯)`.

**⑤ 어댑터 꼴 `target_dtype_problems` — 시작 전 검사 요구가 맞음 → 후속 범위에 넣음.** 근거 ㉡: §15.45 설계 범위 (나) 「다른 자료형 대상 층은 `edges.graft_fit`」(시작 전 검사로 받아들인 결정) · §15.47 「실행 중 대상 층 대조 둘은 시작 전 검사 뒤에는 닿지 않는 지킴」 — 실행 중 `merge_shards` 의 대조는 지킴이고, 무거운 병합 전에 멈추는 것은 시작 전 검사의 몫이다. 지금 코드는 호출이 `graft_fit_problems` 의 `for` 안 `if not plan.failures` 아래라 닿지 않는다(㉠ `tools/cpt/src/pmodel_cpt/graft.py` `precheck_graft`). 고침 = 호출을 그 `for` 밖으로(어댑터가 있고 `graft_fit_problems` 가 비었을 때 한 번). 계약 글 바꿀 것 없음(§15.44 ④ `edges.graft_fit` 에 자료형을 적는 것은 §15.45 (나) 로 이미 확정 — 표에는 〔§15.50 ⑤〕 없이 둠). 결과 바이트·열쇠 불변(시작 전 검사만 — 통과하는 입력은 같은 길). 차이 꼴은 `delta_fit_problems` 가 자료형을 바로 대조해 같은 결함 없음(㉠ 같은 파일).

**⑥ 판 · 호환.** 모두 판 4 보강(`contract_version` 그대로 · `[compat]` compatible_from = 1 그대로). 차이 꼴 산출은 아직 진짜 출력 루트에 없음(㉠ 2026-12-03 `output/cpt/` 에 `cpt-delta-*` 없음 · 레시피 `cpt_graft_delta_it_gemma` 주석) → measure 칸 추가로 낡는 산출 없음. 어댑터 꼴(`cpt-adapter-on-it-gemma-4-12b`)·학습 명령의 params 해시 · resolved_config · measures.json · 산출 바이트 불변. 커밋 조건: cpt run 이 돌고 있지 않을 때 · `pmodel status` cpt 단계 전후 낡음 0. **`cpt_graft_delta_it_gemma` 첫 실행 전에** 병합해야 첫 산출에 층별 칸이 실린다.

**⑦ 후속 구현 범위 C-delta2(tool-builder cpt + test-engineer 분리 — 어림 0.5 실작업일).** (ㄱ) `graft.py`: 조각 통계에 텐서 이름별 zero·lost·원소 수와 W_init 제곱합을 모아 ④ 셋을 셈 · `graft_meta_delta`(차이 꼴 measure) 에 넣음 · tool.toml `[measures]` `cpt.graft` 줄에 ④ 문안 · `tests/delta_probe.py` 독립 셈에 같은 셋. (ㄴ) `precheck_graft` 의 `target_dtype_problems` 호출을 ⑤ 대로 옮김. (ㄷ) 시험(test-engineer): tiny 세 체크포인트 이름에 `.layers.<n>` 둘 이상 + 층 밖 텐서 하나 — `by_layer` 순서 · 묶음 가중 합 = 전체 `zero_share`·`lost_share` · `worst` 정렬·다섯 자르기 · `ratio_tensors` = Δ ≠ 0 텐서 수 · 독립 셈과 같은 값 / 어댑터 꼴 음성: init 대상 층을 F16(또는 F32)으로 둔 fixture → **시작 전 검사** `edges.graft_fit` 실패(산출 자리 없음 · 병합 시작 전 — 지금은 실행 중에 멈춤) / 골든: 어댑터 꼴 산출 content_id(`8c3b2c94f435…` — §15.49 골든과 같은 fixture)와 학습 명령 골든 넷 불변. (ㄹ) 그림자 실측 다시 잼(§15.49 그림자 루트 — 진짜 루트에 쓰지 않음): `by_layer` 가 데이터 검증의 층별 값(1.6~2.6% · 9.6~20.3% · 최악 `layers.14.mlp.down_proj` 33%)과 같은 쪽인지, 늘어난 시간. 영향받는 도구: cpt(코드) · eval·sft 없음(칸을 읽지 않음) · types.toml 주석만.

### 15.51 구현 기록 C-delta2 — `graft` 차이 꼴 층별 분해 · 어댑터 꼴 자료형 검사 위치(2026-12-03 — tool-builder · §15.50 ④⑤⑦ · 계약 본문은 바꾸지 않음)

- **구현한 것**: `graft.py` — `_delta_chunk` 통계에 `ss_init`(W_init fp64 제곱합) · `merge_delta_shards` 가 대상 텐서마다 `{name, elements, zero, lost, ss_init, ss_base}` 를 모아 돌려줌(`per_tensor` — 자료 위치 순서) · `layer_group`(정규식 `\.layers\.(\d+)(?=\.|$)` 의 첫 자리까지 — 계약 글 「`.layers.<n>`」 그대로라 이름이 `layers.` 로 시작하면 층 밖) · `delta_breakdown`(by_layer 순서 = 앞부분 글자 → 층 번호 정수 → null 마지막 · worst = 텐서 lost_share 큰 순, 같으면 이름 글자 순 다섯) · `run_delta` measure `delta` 에 `ratio_tensors`(= kept 를 모은 수) · `by_layer` · `worst`. `precheck_graft` — `target_dtype_problems` 를 `graft_fit_problems` 의 `for` 밖으로(어댑터가 있고 메타·모양 문제가 없을 때 한 번 · 머리 읽기 실패도 `edges.graft_fit`). `tool.toml` `[measures]` `cpt.graft` 줄에 §15.50 ④ 문안 그대로 · `meaning.py` 는 `toolspec --write` 로 맞춤. `tests/delta_probe.py` — `check` 에 같은 셋(점으로 쪼개 묶는 따로 짠 셈) · 새 `layers`(이름을 골라 지은 BF16 safetensors 세 벌에 병합·분해와 독립 셈).
- **설계 범위 안의 결정**(장부 기록 요청): (가) 시험 fixture — 작은 모델은 층이 하나(`ckpt_fx.TINY_DIMS layers = 1`)라 종단 fixture 로는 「`.layers.<n>` 둘 이상」을 못 만들고, 층을 늘리면 어댑터 꼴 골든 fixture 가 바뀐다 → 합성 safetensors(층 0·1·2·3·5·10 · `model.vision.layers.0` · 층 밖 셋 · Δ = 0 둘 · 소실 같은 셋)로 따로 시험, 종단 fixture 는 `model.layers.0` + null 두 묶음 대조만. (나) 묶음·텐서 원소가 0 이면 몫은 null(대상 텐서에 0 원소는 실물에 없음). (다) `init_scale` 은 묶음 기반 제곱합이 0 이면 null.
- **시험**(㉠ 2026-12-03): 빠른 2(`test_layer_group_names` 이름 여덟 꼴 · `test_delta_breakdown_order_sums_worst` 순서·가중 합 = 전체·init_scale·같은 값 이름순·다섯 자르기·빈 목록) · CPU 2 새로(`test_delta_layers_named` — 묶음 여덟 순서 · 가중 합 · ratio_tensors 10 · worst 같은 값 셋 이름순 · 독립 셈과 상대 1e-9 · `test_cpu_graft_target_dtype_precheck` — init 대상 층 머리 dtype 을 F16 으로 적은 fixture 가 시작 전 검사 `edges.graft_fit`「BF16 이 아님」에서 멈추고 실행도 산출 자리 없이 `graft_input_invalid`) · `test_cpu_delta_ok` 에 셋 대조 더함. 음성 대조: 자료형 검사 호출을 옛 자리(닿지 않는 갈래)로 되돌리면 새 시험이 실패(시작 전 검사 rc 0 — 「디스크 어림 47697 바이트 … 통과」) → 되돌림. cpt 빠른 묶음 전부 통과 · `test_cpt_graft.py` 느린 것 포함 28 통과(162초).
- **호환·골든**(㉠ scratch — 같은 fixture 에서 HEAD 9cda2b2 사본 소스와 새 소스로 어댑터 꼴 graft): content_id 같음 `8c3b2c94f43512cd…` · 파일 11 개 sha256 같음(manifest.json·measures.json 은 시각·벽시계로 늘 달라 뺌) · measure `cpt.graft` 같음(seconds 뺌). 학습 명령 골든 넷(`IDENTITY_GOLDEN`)·`GRAFT_ADAPTER_IDENTITY` 통과. 공용 엔진 사본 손대지 않음(tr-10 · `vendor check` 12건 문제 0). `[compat]` compatible_from = 1 그대로.
- **그림자 다시 잼**(㉠ 2026-12-03, 이 worktree `work/shadow-delta/root` — 입력 셋은 링크 · §15.49 와 같은 세 입력·손잡이): 산출 content_id 같음 ca643a85d34a(measure 는 content_id 밖) · 병합 443.4초(앞 400.3초 · 서버 부하 다름) · 전체 612.6초(앞 625.7초) · 최대 PSS 1.39 GB(앞 1.46 GB) — 늘어난 셈은 조각마다 fp64 제곱합 하나라 시간 차이는 부하 흔들림 안. 칸 대조: data-engineer 독립 셈(§15.49 `de/c2_results.json` 텐서마다 원소·zero·lost)으로 묶은 49 묶음 전부 같음 · worst 다섯 같음 · ratio_tensors 328 = Δ ≠ 0 텐서 수.
  - 층 48 묶음 lost_share: 최소 0.0159 · 1사분위 0.0246 · 중앙 0.1078 · 3사분위 0.1536 · 최대 0.2026 — 16 층(0·1·6·7·12·13·18·19·24·25·30·31·36·37·42·43)이 0.0159~0.0255, 나머지 32 층이 0.0963~0.2026(데이터 검증의 1.6~2.6% · 9.6~20.3% 와 같음). null 묶음(임베딩·마지막 정규화 2 텐서) zero_share 1.0 · lost_share 0(LoRA 대역이라 Δ = 0).
  - worst: `layers.14.mlp.down_proj` 0.3324 · `layers.16.mlp.down_proj` 0.3231 · `layers.9.mlp.down_proj` 0.3188 · `layers.15.mlp.down_proj` 0.3180 · `layers.17.mlp.down_proj` 0.3124(zero_share 0.13~0.14).
  - **init_scale 은 원인을 보이지 못함**: 층 48 묶음 최소 0.9995 · 중앙 1.0029 · 최대 1.7897(층 10) — 소실이 큰 층 14 도 1.001. 까닭 ㉠: 묶음 제곱합을 정규화 가중치 두 개(층 14 `pre_feedforward_layernorm`·`input_layernorm` — 3,840 원소씩, 기반 제곱합의 99.97%)가 차지함. 텐서 하나로 재면 원인이 보임(㉠ 같은 날 numpy 읽기: `down_proj` ‖W_init‖ ÷ ‖W_base‖ 층 14 4.16 · 15 4.11 · 2 3.46 · 26 3.20 대 소실 작은 층 1 1.18 · 7 1.10 · 30 1.13 · 31 1.13). → 계약 질문 ①.
- **데이터 검증**(data-engineer — 제품 코드 import 없는 독립 구현, 스크립트 이 worktree `work/shadow-delta/de2/`): 세 칸 독립 재셈 PASS — 49 묶음 순서·텐서·원소 같음 · 몫·init_scale 상대차 최대 4.4e-16 · ratio_tensors 328 · worst 다섯 같음(6~8 위 0.2955·0.2950·0.2851 로 경계 흔들림 없음) · 같은 값 정렬은 실물에 해당 쌍이 없어 합성 시험에만 기댐. 구현자 발견 PASS 이되 넓힘: 묶음 제곱합을 지배하는 것은 정규화 두 개만이 아니라 층마다 1 차원 텐서 일곱(정규화·`layer_scalar` — 기반 제곱합 몫 최소 0.873 · 중앙 0.996). 2 차원 이상 텐서만 쓴 묶음 비는 층 48 개 1.034~2.42 · lost_share 와 피어슨 0.935(지금 init_scale 0.168) · 소실 작은 16 층 1.034~1.071 대 나머지 32 층 1.900~2.423 으로 겹침 없이 가름. 표본 눈: 이름만으로 뜻이 읽힘(층 47 은 13 텐서 — 실물 구조).
- **계약 질문**(contract-designer 몫 — 고르지 않음): ① `by_layer.init_scale` 의 정의(묶음 fp64 제곱합 비)가 정규화 가중치에 지배돼 「소실 원인을 같은 줄에서 보이게」 하는 목적을 이루지 못함(위 실측). 선택지: (a) 글 그대로 두고 해석 주의에 「정규화 가중치에 지배됨」을 적음 (b) init_scale 을 묶음 안 2 차원 이상 텐서만으로 셈(정규화·바이어스 뺌)(data-engineer 추천 — 칸 구조 그대로 두 무리를 겹침 없이 가름 · 2 차원 텐서가 없는 묶음은 null 규칙 필요) (c) 묶음 값 대신 텐서마다 비의 원소 가중 중앙값 (d) `worst` 줄에 텐서 init_scale 을 더함(묶음 칸은 그대로). 어느 쪽이든 차이 꼴 산출은 아직 진짜 루트에 없어 낡는 산출 없음 · 어댑터 꼴·학습 명령 불변.
- **v1 에서 가져온 것/버린 것**(D2-0054 — 다시 읽은 v1 `/home/dsm/repo/tools/eval/chat_vector.py` 머리글·`_merge_tensor`): v1 에는 층별 소실 칸이 없음. 가져옴 — v1 실측 글(㉡ 「모든 LayerNorm·q_norm·k_norm·layer_scalar 는 base 와 it 이 같다 · down_proj 노름비 중간값 3.36배」)이 이번 그림자와 같은 쪽: 묶음 init_scale 이 1 근처인 까닭(정규화 가중치가 제곱합을 차지하고 그 값이 base = it)을 뒷받침하고, v1 은 비를 **텐서마다**(λ_t = ‖it_t‖ ÷ ‖base_t‖) 셈 → 계약 질문 ① (c)·(d) 의 선례. 버림 — `scaled`(λ_t 배율로 Δ 를 키움 — §15.49·§15.50 ④ 그대로 계약 밖).


### 15.52 구현 기록 — 점검 ④ 재개 대조 두 겹으로 옮김(2026-12-03 — tool-builder · 장부 D2-0975 · §15.40 ③ 이 미리 적은 옮김 · 계약 본문은 바꾸지 않음)

- **계기**(㉡ `output/_runs/cpt_preflight_relevance_gemma/base/attempt_001/stdout.log`): 전체 파라미터 8장 점검(`tolerance`, n = 6 · k = 3)의 ④ 가 옛 한 문턱(§13.5 bf16 2e-3)에 걸림 — 걸음 6 끊지 않음 1.2865 · 재개 1.2942(상대 0.596%). 같은 상태 3 에서 이은 2 회(결정 조건 끔)와 3 회(⑥ 비교 · 켬)는 걸음 4 가 같고(1.4745) 걸음 6 이 1.2942 · 1.3163 으로 **1.7%** 갈림 — 복원이 같은 짝의 역전파 수치 차가 ④ 의 차보다 큼. 웜업 첫 여섯 걸음의 기울기 노름 38–678 이 모두 자르기(1.0)에 걸려 Adam 이 좌표마다 ±lr 로 미는 구간이라 잡음이 커짐. 상태 꼴(㉠ DCP `.metadata`): fp32 주 가중치(묶인 lm_head 중복 4.03 GB 포함 51.66 GB) · 학습 매개변수 618 개 모두 Adam m·v fp32 + step · 순위별 난수 — 누락 없음.
- **판정식**(`preflight.py` `_resume_check` — sft `_resume_check` 와 같은 몸): 바이트 대조(한 장 `bitwise` · 손잡이 꺼짐)는 그대로. 그 밖은 (ㄱ) 재개 첫 걸음 k+1 손실 상대 ≤ 1e-4 · (ㄴ) 모든 비교 걸음 토큰 수 같음 · 학습률 상대 ≤ 1e-6 · (ㄷ) 이후 걸음 k+2…n 손실 상대 ≤ 1e-2. trace 줄·`tokens` 칸 없음 = 통과 아님. 옛 상수 `RESUME_REL_TOL{fp32, bf16}` 를 지우고 `RESUME_FIRST_STEP_TOL`·`RESUME_LR_TOL`·`RESUME_LATER_TOL`.
- **보고 칸**(④ detail — 판정에 안 씀): `first_step_rel` · `judged_by` · `per_step{걸음: loss_run, loss_resumed, rel, grad_norm_rel, lr_same, lr_rel, tokens_same}` · `tolerance{first_step, later_steps, lr}` · **`same_state_noise`**(같은 상태 k 에서 이은 2 회 대 3 회의 걸음별 손실 상대 차 · `max_rel` · `first_step_rel` · `judged: false` — 잡음 기준. 한 걸음이라도 없으면 `max_rel` null, 없음 ≠ 0) · `run_restarted_at_step`(1 회가 부분 산출 상태에서 이어 왔으면 그 걸음 — 아래 남은 위험).
- **실패해도 재료를 남김**: 판정이 실패면 산출 대신 부분 산출 `logs/preflight_failed.json`(checks · why · detail · 1~4 회 trace 전부)을 쓰고 `preflight_check_failed`. 성공하면 부분 산출째 지워짐(지금과 같음). 쓰기 실패는 삼킴(점검 실패 보고를 가리지 않게).
- **`[compat]`·판**: 계약 판 4 안 정정 — `contract_version`·`compatible_from` 그대로(`tool.toml` 주석 한 묶음). 학습 명령의 경로·산출 바이트 불변 · 승인된 점검은 그대로(§15.40 ③). LoRA 승인 점검 ㉡: `d3226b57f3de`(`bitwise` 8장, ④ max 0.0 → 세 겹 통과) · `8c75e4c36fa4`(`tolerance` 8장, ④ max 1.6057e-3 → (ㄷ) 통과 · (ㄱ) 은 걸음별 값이 기록에 없어 확인 못 함).
- **시험**(`tests/test_cpt_resume_two_layer.py` — 구현자 최소, sft G-16 꼴): 합성 trace ⓐ 첫 걸음 1e-3 → `first_step` · ⓑ 이후 걸음 2e-3(옛 문턱이면 실패) → 통과 · ⓒ 2e-2 → `later_steps` · ⓓ 토큰 수 다름 · 학습률 1e-5 다름 · ⓕ `tokens` 없음 · 줄 빠짐 → 통과 아님 · 바이트 대조 그대로 · 기록 대조(D2-0975 · LoRA 둘) · 잡음 기준 칸 · 실패 재료 쓰기. CPU 두 순위(gloo, slow): 정상 → 통과(첫 걸음 0) · ⓔ `skip_optim_resume` → ④ `later_steps` 실패 + `logs/preflight_failed.json`.
- **검출 범위(㉠ 이 픽스처)**: 점검 학습률 정점 3e-3(c4 픽스처 기본)에서는 옵티마이저 상태를 잃은 효과가 이후 걸음 손실 상대 1.4e-3 뿐(기울기 노름은 20%·69% 갈림) — 1e-2 도 옛 2e-3 도 못 잡음. 정점 3e-2 에서 1.4e-2·2.1e-2 로 잡힘. (ㄷ) 은 최적화기 복원의 큰 결함만 거른다(§42.24 ② 의 뜻 그대로).
- **남은 위험(보고 — 계약 질문)**: ① 점검이 ④ 에서 실패한 뒤 **같은 열쇠로 다시 돌리면** 1 회가 부분 산출의 상태 k 에서 이어 와(같은 서명) ④ 가 같은 상태의 두 재개를 대조하게 된다 — 복원 결함이 있어도 양쪽에 같이 들어 통과할 수 있음(`test_cpt_c4.py::test_cpu_preflight_resume_defect_refused_and_kill_resume` 의 「손잡이 없이 다시 → 통과」가 이 꼴). 이번 회차는 `run_restarted_at_step` 보고 칸만 두었고 판정은 바꾸지 않음. ② 이후 걸음 1e-2 의 여유: 전체 파라미터 웜업 앞에서는 같은 결정 조건 짝 0.6% 대 1e-2(1.7배) — 반대 조건 짝은 1.7% 라 넘음. ③ 최적화기 복원 결함의 검출력은 학습률·걸음에 달림(위 검출 범위) — 손실 대신 저장·불러온 상태 지문 대조가 잡음 없는 길.
- **보강(같은 날 — Codex 독립 시험 `tests/test_resume_two_layer_contract.py::test_postcheck_recomputes_forged_pass`)**: `judge` 의 ④ 가 보고 칸 `ok` 만 믿지 않고 `_resume_recheck` 로 detail 의 `per_step`(손실 둘에서 상대 차를 다시 셈 · `tokens_same` · `lr_rel` · `steps_compared`·`resume_step`)에서 두 겹을 다시 센다 — 사후 검사 `cpt.preflight_recompute` 가 같은 `judge` 를 부르므로 위조·손 편집된 통과를 잡음. `per_step` 이 없는 detail(바이트 대조 · 두 겹 전 옛 산출)은 다시 세지 않음 — ㉠ LoRA 승인 점검 둘(`d3226b57f3de`·`8c75e4c36fa4`)의 postcheck 는 고치기 전 사본과 같이 문제 0.

### 15.53 계약 문안 — 전체 파라미터 경로: 임베딩·출력 헤드 차등 학습률 `embed_lr_ratio` · 퍼플렉서티 조각 둘 · 학습률·예열 재제안의 자리(2026-12-04 — contract-designer · 설계 정본 `docs/plan/2026-12-03_redesign-google-pipeline.md` §10.2 S2-2 · S2-3 · S2-7 · D2-0992 — 구현 회차 C-elr 대기 · 이 절이 §15.4 · §15.9 ② 와 겹치면 `embed_lr_ratio`·`ppl_slices` 가 있을 때만 이 절이 이김)

> 근거: Google 추가 사전학습 안내 ㉡(조사 `docs/research/2026-12-04_gemma-tuning-site-sections.md` §2.2 · §4 — 「임베딩·출력 헤드를 함께 풀면 임베딩 학습률을 2~5배 낮게」 · 「검증 집합 둘(도메인·일반) 퍼플렉서티」 · 전체 사전학습 lr 1e-5 · 예열 5~10%) · 점검 ④ 진단(D2-0976 ㉡ — 웜업 맨 앞 기울기 노름 38~678 전부 잘림) · Q2-252(재제안 1e-5) · mix.md §53(조각 `pplx-1`). 「사람 값」은 ③ 의 학습률·예열뿐이고 나머지는 설계 범위.

**① 차등 학습률 `embed_lr_ratio`**(`train`·`preflight` · 전체 파라미터 경로만 — LoRA 경로는 임베딩이 이미 동결이라 주면 `param_invalid`)

- 꼴: float (0, 1] · null. **null = 지금(단일 학습률 — resolved params 본문에서 빠짐, 기존 run 열쇠·바이트 불변)**. 값이 있으면 옵티마이저 매개변수 묶음을 둘로: **「임베딩·출력 헤드」 묶음** = 이름이 `embed_tokens` 로 끝나는 모든 임베딩 표(층별 임베딩 표가 있으면 포함) + 임베딩과 묶이지 않은 `lm_head`(묶여 있으면 같은 텐서 하나 — 두 번 세지 않음), **「몸통」 묶음** = 나머지. 걸음마다 임베딩 묶음의 학습률 = 몸통 학습률(§15.4 식) × 비 — 같은 일정 꼴·같은 예열·같은 바닥 비. 옵티마이저(fp32 AdamW · betas · eps · 감쇠)는 두 묶음 같음.
- 실제 묶음 구성은 measure **`cpt.param_groups`** `{embed_lr_ratio, embed{names[], params}, body{params}, tied_lm_head(bool)}` 로 기록(이름은 텐서 이름 — 문항 글 없음). 임베딩 묶음이 비면(이름 규칙에 맞는 텐서 없음) 시작 전 `param_invalid`(조용히 단일 학습률로 돌지 않음).
- **점검 ②(학습률 표)와의 관계**: trace 줄에 새 칸 **`lr_embed`**(값이 있을 때만 — 없으면 칸 없음, 판 3 trace 바이트 그대로). ② 의 판정은 두 칸 모두 — 걸음마다 `lr` = §15.4 식(상대 1e-6, 지금 그대로) **그리고** `lr_embed` = `lr` × 비(상대 1e-6). 점검은 본 학습과 같은 비로 돌아야 하므로 `embed_lr_ratio` 는 점검·학습 대조 열쇠(`edges.preflight_same`)에 든다(다르면 `preflight_mismatch` — 지금 이름).
- 설정 자리: **`cpt.training.embed_lr_ratio`**(이 회차 실키 · 값 null — 읽는 run 없음. cf1 선언 `cpt.training` 한 키로 접힘 · mix 소유 접두 밖). 추천 값 **0.2**(Google 예: 주 5e-5 · 임베딩 1e-5 = 1/5 ㉡ · 권고 범위 1/2~1/5 의 보수 끝 — 우리 점검 ④ 에서 웜업 맨 앞 기울기가 모두 잘려 큰 첫 갱신이 관찰됨) — 설계 범위 값이나 재배합 다음 run 배선(아래 ④)과 한 커밋에 넣어 점검을 한 번만 다시 돌림(값만 먼저 바꿔도 읽는 run 이 없어 무해하지만, 학습률 결정 Q2-252 와 함께 사람 보고에 한 줄로 올림).

**② 퍼플렉서티 둘**(`train` · 전체 파라미터 경로 — LoRA 경로도 받되 지금 배선은 전체 파라미터만)

- 새 선택 입력 **`ppl_slices`**(타입 `ppl_text_slices` — mix.md §53.2 · 제어 입력: 손실만 재고 학습에 쓰지 않음 — 권리 전파·parents 밖 · 대조 열쇠 밖, 실행 열쇠에는 듦). 받는 요구: `ppl.disjoint_from_blend`(같은 섞기 실행의 산출인지 — 입력 `blended` 와 `ppl_slices` 의 생산 run 이 같음, 아니면 `input_invalid`) · `split.no_registered_docs` · `split.no_blocklist_hit` · `record.lineage`.
- 규칙 `pplx-eval-1`(계약 상수): 조각마다 문서를 학습과 같은 렌더(BOS·문서 끝 표지·패킹 길이 = 학습 `seq_len`, 문서 경계 마스킹은 학습 값 그대로)로 잇고, **앞으로 계산만**(기울기 없음 · 학습과 같은 자료형) 토큰 평균 음의 로그 우도 → `ppl = exp(평균)`. 잴 때 = **첫 걸음 전(init)** · 전체 걸음의 10% 마다(`PPL_POINTS_V1` — 걸음 ⌈k × T ÷ 10⌉, k = 1…10) · 끝 걸음. 순서·자료형이 고정이라 재실행이면 같은 값(여러 장 허용오차는 §13.5).
- 기록: 학습 trace 산출에 **새 파일 `ppl.jsonl`**(입력이 있을 때만) — 줄 `{step, tokens, domain{nll, ppl, tokens}, general{nll, ppl, tokens}}`. trace.jsonl 줄은 바꾸지 않음(걸음마다 빈틈없는 `trace.shape` 를 지킴). types.toml `train_trace` 의 files 에 「`ppl.jsonl` — 입력 `ppl_slices` 가 있을 때만」을 더하고 검사 **`trace.ppl_shape`**(줄의 step 이 위 지점과 같고 수가 유한)를 둠 — 구현 커밋과 같은 커밋(record 꼴은 시험이 읽음).
- measure **`cpt.ppl`** `{rule: "pplx-eval-1", domain{init, final, min, min_step, tokens}, general{init, final, min, min_step, tokens}, points}` — **판정 없음**(보고 · 관문·경보·저장점 고르기에 쓰지 않음 — 저장점 정본은 기출 299 생성 채점, §10.2 S2-7). 시간 ㉢ 어림: 조각 둘 약 200만 토큰 × 지점 12 = 2,400만 토큰 앞 계산 — 학습 1.6억 토큰의 약 5% 의 앞 계산(앞 계산만이라 학습 시간의 약 2% 어림).

**③ 학습률·예열 재제안(S2-2 — 사람 값 Q2-252 · 설정은 이 회차에 건드리지 않음)**

- 재제안: 정점 **1e-5**(지금 `cpt.relevance_pilot.lr_peak` 2e-5) · 예열 **5~10%**. ㉠ 지금 재배합 시범 학습 run 은 `cpt.training.schedule` 덩이를 통째 읽고, 그 덩이의 예열은 `warmup_share 0.01`(최소 `warmup_min_steps 20`) — 실제 예열 = max(⌈0.01 × T⌉, 20) 걸음이다(설계 문서 §10.2 의 「지금 예열 3%」는 sft 일정 값이라 이 경로와 다름 — T 는 승인된 점검의 `plan.json` 에서 직접 확인).
- 예열을 이 시범에서만 바꾸는 자리: `cpt.training.schedule` 은 다른 학습 run 들이 덩이째 읽어 값을 바꾸면 그 run 들이 모두 새 열쇠가 됨 → **새 덩이 `cpt.training.schedule_relevance`**(같은 꼴 · `warmup_share` 만 다름)를 사람 답 뒤 새 run 에만 배선. 학습률은 `cpt.relevance_pilot.lr_peak` 그대로(값만 사람이 바꿈 — mix 소유 접두 안이지만 이미 처분 있는 잎).

**④′ 일반 글 0%·5% 두 갈래를 견줄 때의 고정 조건**(〔plan-reviewer 재검토 20261204T075656Z ③〕 — mix.md §53.2 「두 갈래 비교 조건」과 한 짝): 두 학습 run 이 **같은 설정 잎**을 읽는다 — `lr_peak`(`cpt.relevance_pilot.lr_peak`) · 일정(같은 예열 덩이) · `decay_floor` · `embed_lr_ratio` · `cpt.training.schedule` 의 길이·걸음 크기·시드 · 같은 init. 학습 토큰은 섞기 산출 한 바퀴 전부(`budget_tokens` null)라 섞기 총 토큰이 같으면(±share_abs) 학습 토큰도 같다. 퍼플렉서티 조각은 두 갈래 섞기의 `ppl_slices` content_id 가 같아야 하고(같은 글), 다르면 퍼플렉서티 비교를 하지 않는다(보고에 「조각 다름 — 비교 무효」). 도구는 다른 run 을 보지 않으므로(D2-0048) 이 대조는 data-engineer 가 두 run 의 resolved_config·입력 content_id 로 함.

**④ 배선(사람 답 뒤 — 이 회차는 문안만)**: blend 판 15 새 run(mix.md §53.3) → 점검 새 run(같은 `embed_lr_ratio` · 새 예열 덩이) → 학습 새 run(`lr_peak` · `embed_lr_ratio` · `schedule` ← 새 덩이 · `ppl_slices` ← 같은 섞기 run 의 `ppl_slices`) → `graft` → eval. 끝난 `cpt_preflight_relevance_gemma`·`cpt_pilot_full_relevance_gemma` run 의 열쇠는 그대로(새 run).

**⑤ 구현 회차 C-elr(tool-builder cpt — 명세 한 단락)**: 파라미터 `embed_lr_ratio`(null 빼기 · LoRA 경로 거부) · 옵티마이저 묶음 둘(이름 규칙 · 묶인 헤드 한 번) · trace `lr_embed` · 점검 ② 두 칸 판정 · `edges.preflight_same` 대조 열쇠에 비 · measure `cpt.param_groups` · 입력 `ppl_slices`(선택 · 제어) · `pplx-eval-1` · `ppl.jsonl` · measure `cpt.ppl` · tool.toml(consumes·[parameters]·measure 셋·postcheck `trace.ppl_shape`) · `[compat]`(두 칸이 없으면 판 3 산출 바이트 같음 — 골든). **시험**(test-engineer 분리): 작은 가짜 모델에서 비 0.2 → 임베딩 묶음 lr = 몸통 × 0.2(걸음마다) · 묶인 헤드 한 번 · 이름 규칙에 맞는 텐서 없음 → param_invalid · 점검 ② 음성 대조(lr_embed 를 일부러 틀리면 실패) · 비 null → 지금 골든 바이트 같음 · ppl 지점 수·결정성(두 번 같은 값) · 조각과 섞기의 생산 run 이 다르면 input_invalid · CPU 2순위 끊고 재개에서 ppl.jsonl 이어 쓰기 같음. 어림 1 실작업일. 영향받는 도구: cpt(코드) · mix(판 15 — 조각 생산자) · types.toml(train_trace files · 새 타입 `ppl_text_slices`).

**⑥ 폐포 검사**: ① 새 게이트 없음(보고만) ② cpt `ppl_slices` 요구 ⊆ `ppl_text_slices` checks(mix.md §53.2) ③ mix `blend-relevance` → cpt `preflight`·`train` → `graft` → eval — 끊긴 간선 없음.

### 15.54 계약 개정 — 점검 ④(재개 대조)의 판정을 **상태 지문 대조**로 · 이후 걸음 손실은 보고만(2026-12-05 · contract-designer · 진단·결정 D2-1157 처방 (라) · D2-0979 계약 질문 ①③ · §15.52 남은 위험 ①③ · 구현 회차 C-fp 대기 · 이 절이 §15.9 ④ · §15.40 ③ · §15.52 의 판정식과 겹치면 이 절이 이김)

> 근거 ㉡(D2-1157 — tool-builder 진단, 코드 변경 없음): 전체 파라미터 8장 점검 ④ 가 이후 걸음 손실 상대 차 2.17% > 1e-2 로 실패했으나 복원 결함 증거가 없다 — 같은 상태에서 이은 두 재개가 2.76% 로 판정 짝보다 더 갈리고, 재개 없는 run 도 시도마다 2.9% 퍼지며, 재개 차가 시도별 0.60·0.48·2.17%(통과는 운). 증폭 기제 = 웜업 앞 모든 걸음의 기울기 노름 17~662 가 자르기 1.0 에 걸려 자르기 배율 차가 Adam 모멘트로 번짐. §15.52 검출 범위: 옵티마이저 상태를 통째 잃어도 이후 걸음 손실 차가 1.4e-3 뿐(점검 학습률 3e-3) — **이 설정에서 손실 대조는 복원 결함 검출력이 없다**. 그래서 판정을 잡음 없는 대상(저장한 상태와 되살린 상태가 같은가)으로 옮긴다.

**① 판정 겹 — 상태 지문 대조 `state-fp-1`(바이트 일치 · 문턱 없음)**

- **언제·무엇을**: 점검 ④ 가 상태 k 를 **저장한 직후**(저장한 run 이 `_save` 에서 `get_state_dict` 로 받은 바로 그 사전으로)와, 재개 run 이 상태 k 를 **되살린 직후**(`_load` 의 `set_state_dict`·`rng_set` 을 마친 뒤, 걸음 k+1 의 순전파 전 — 같은 `get_state_dict` 로 다시 받은 사전으로) 같은 함수로 지문을 지어, **순위마다** 두 지문이 바이트 같아야 통과.
- **지문 대상(순위마다 — 그 순위가 가진 몫만)**:
  1. **가중치**: `get_state_dict` 모델 사전의 학습 대상 열쇠 전부(`_trainable_only` 뒤 — 저장과 같은 집합). 열쇠마다 `(열쇠 이름, dtype, 그 순위 몫의 모양, 전역 모양, 몫의 전역 시작 좌표(DTensor 의 샤드 위치 — 샤드가 아니면 0), 몫 바이트)`.
  2. **Adam 상태**: 옵티마이저 사전 `state` 의 매개변수마다 `exp_avg`(m) · `exp_avg_sq`(v) · `step`(같은 꼴의 몫 바이트) + `param_groups` 의 하이퍼(학습률·betas·eps·weight_decay — `params` 색인 목록은 빼고 이름 순 정규 JSON).
  3. **난수 상태**: `rng_get` 의 셋 — torch CPU 생성기 상태 바이트 · cuda 생성기 상태 바이트(있으면) · python `random.getstate()` 의 `pickle.dumps(…, protocol=4)` 바이트.
  4. **자료 위치**: `{step: k, sequences_consumed: k × 걸음당 시퀀스 수, order_sha256(이 run 의 data_order — 학습 순서 열쇠의 해시), labels_dropped, trace_len}`(정규 JSON — 재개가 이 값들로 다음 묶음을 고름).
- **지문 짓기**: 항목마다 sha256(위 머리 정규 JSON + 「\x1e」 + 몫 바이트) → 순위 지문 = `{weights, optim, optim_hparams, rng, data, n_tensors{weights, optim}}`(각 값 = 그 항목 해시들을 열쇠 이름 순으로 이은 sha256). GPU 텐서는 정해진 크기(예: 256 MiB) 조각으로 CPU 에 옮겨 해시에 흘림(메모리 상한 — 구현이 정함). 해시 함수·순서·정규화는 공용 엔진 상수 `STATE_FP_V1`.
- **모음·비교**: 순위마다 지문을 쓰고(아래 자리) 순위 0 이 모두 모아 비교 — ⓐ **순위 수 같음**(저장 쪽 world = 되살린 쪽 world — 서명이 이미 보지만 다시 봄) ⓑ 순위마다 항목별 해시 같음 ⓒ `n_tensors` 같음. 하나라도 다르면 ④ 실패 — 실패 문구는 **어긋난 순위·항목 이름·텐서 열쇠 이름(최대 셋)·수**만(값·바이트 없음). 이 비교에는 문턱이 없다(같거나 다름).
- **자리**: 지문 파일은 **상태 디렉터리 밖** — 재개 상태 뿌리의 형제 `logs/state_fp/step_<k>/{saved,restored}/rank<r>.json`(tr-5 의 걸음 시간 자리와 같은 꼴: 상태 디렉터리 바이트는 다음 산출(`stable` 의 `state`)로 넘어갈 수 있으므로 거기에 쓰지 않음). 지문 짓기는 **`ck.fingerprint` 가 참일 때만**(점검 ④ 의 두 run) — 학습 명령(`train`·`stable`·`pretrain`)의 상태 저장·시간·산출 바이트는 그대로.
- **§15.52 남은 위험 ① 과의 관계**: 실패 뒤 같은 열쇠로 다시 돌려 1 회가 부분 산출 상태 k 에서 이어 와도, 이 판정은 「저장 직후 지문(그 상태를 쓴 프로세스가 남김)」 대 「되살린 직후 지문」이라 복원 결함이 양쪽에 함께 들어 가려지지 않는다. 부분 산출 상태에 저장 쪽 지문이 없으면(옛 판에서 남은 상태) ④ 는 판정하지 않고 실패(「저장 쪽 지문 없음 — 부분 산출을 지우고 다시」).

**② 손실·학습률 겹의 지위**

- **(ㄱ) 재개 첫 걸음 손실 — 판정 유지**(한 장 `bitwise` = 바이트 같음 · 그 밖 = 상대 ≤ 1e-4 — §15.52 그대로). 까닭: 되살린 가중치로 같은 묶음을 순전파한 값이라 지문 대상 밖의 복원 결함(상태 사전에 없는 버퍼·자료 고르기 길)을 잡는 값싼 보완이고, 이번 실패들에서도 바이트 같았다 ㉡(D2-1157 「재개 첫 걸음 바이트 동일」).
- **(ㄴ) 토큰 수 같음·학습률 상대 ≤ 1e-6 — 판정 유지**(일정 식으로 셈 — 잡음 없음).
- **(ㄷ) 이후 걸음(k+2 … n) 손실 — 체제별 판정표 `resume-later-1`(〔리뷰 235626Z ②〕 이 표가 정본 — 일괄 「보고만」 문장을 대체 · sft.md §42.36 이 이 표를 가리킴)**:

  | 체제 | 이후 걸음 판정 | 근거 |
  |---|---|---|
  | **8장(여러 장) 전체 파라미터 CPT** | **보고만**(판정 아님 — 칸 `per_step.rel`·`tolerance.later_steps`·`same_state_noise` 그대로, 머리 `later_steps_judged: false`·「잡음 크기 참고」) + 지문 겹 ①·(ㄱ)·(ㄴ) | 실측 잡음 2~3%(D2-1157 ㉡) — 손실 대조에 검출력 없음 |
  | **한 장 `bitwise`**(시험 손잡이 꺼짐) | **바이트 같음 판정**(손실·기울기 노름·학습률 원값) + 지문 겹 | 이 조건의 잡음 0 — §15.52 바이트 대조 그대로(⑦-ⓑ) |
  | **여러 장 LoRA CPT · 지시학습 sft(LoRA·전체)** | **이후 걸음 손실 상대 ≤ 1e-2 판정 유지**(§15.52 (ㄷ) · sft §42.24 ② (ㄷ)) + 지문 겹 | 그 체제의 같은 저장점 두 재개 잡음 미실측 — 실측(두 번 이상)이 1e-2 를 넘으면 장부 결정으로 「보고만」 으로(값을 넓히지 않음) |

  판정 겹 이름(`judged_by`)의 값: `state_fp | first_step | tokens | lr | later_steps`(`later_steps` 는 위 표에서 판정인 체제에서만 나옴). 사후 재셈 `_resume_recheck` 은 이 표대로 다시 셈(지문 파일 둘 + report.json 원값).
- 판정 겹 이름(`judged_by`)의 값: `state_fp | first_step | tokens | lr`(옛 `later_steps` 는 판정 이름에서 빠짐).

**③ 실패·보고 문구 정정**(D2-1156·D2-1157 — 「학습률 0.0」을 학습률 값으로 오독한 사고)
- 걸음별 문구의 `학습률 {lr_rel}` → **`학습률 차 {lr_rel}`**, `기울기 노름 {grad_norm_rel}` → **`기울기 노름 차 {grad_norm_rel}`**(둘 다 두 run 사이 상대 차임을 글자로). 머리에 「값은 모두 두 run 사이 상대 차」 한 줄. 판정 이름·칸 이름은 그대로(문구만).

**④ sft 점검과의 관계 — 같은 판정을 동시에**
- sft 점검의 재개 대조(sft.md §42.24 — sft 쪽 번호 **⑤**, 지시서의 「⑨」는 sft 의 망각 문항 점검이라 다름)는 같은 몸의 `_resume_check` 와 같은 공용 엔진 `Checkpointer`(`packages/pmodel-train` — 두 도구의 `_vendor` 사본)를 쓴다 → **지문 함수는 공용 엔진에 한 번(tr 판 올림 — 다음 번호 `tr-10`)**, 두 도구의 점검 판정(cpt ④ · sft ⑤)을 **한 회차에 함께** 이 절의 ①②③ 으로 바꾼다(sft.md §42.36 이 이 절을 가리킴). 한쪽만 바꾸면 사본 대조 시험(`VENDORED.json` sha)이 두 도구 사본의 갈림을 잡음.
- 이미 승인된 점검(cpt LoRA 둘 `d3226b57f3de`·`8c75e4c36fa4` · sft 점검들)은 **다시 판정하지 않음**(점검 산출만 새 판정 — 끝난 산출 보존).

**⑤ 구현 회차 C-fp(tool-builder cpt + sft · 공용 엔진 tr-10 — 명세 한 단락)**: 공용 엔진 `state.py` 에 `state_fingerprint(model, opt, cuda, data_pos)`(`STATE_FP_V1`) · `Checkpointer` 의 `ck.fingerprint` 손잡이(저장 직후·되살린 직후 지문 쓰기 — 자리 ① 끝) · `--sync-copies` 로 두 도구 사본 · cpt `preflight.py`·sft `preflight.py` 의 `_resume_check` 에 지문 비교 겹 · (ㄷ) 보고만 · 문구 ③ · `_resume_recheck` 갈래 · tool.toml measures 주석. **시험**(test-engineer 분리 · CPU 두 순위 gloo): 정상 끊고 재개 → 지문 같음·④ 통과 · **음성 대조** ⓐ 되살린 뒤 Adam `exp_avg` 한 원소를 바꾸면 `optim` 항목 실패(그 순위만) ⓑ 자료 위치(`sequences_consumed` 또는 `order_sha256`)를 바꾸면 `data` 실패 ⓒ `skip_optim_resume` → 실패(옛 손실 겹은 이 픽스처에서 놓쳤음 — §15.52 검출 범위) ⓓ 난수 상태 하나 바꾸면 `rng` 실패 ⓔ 가중치 한 원소 → `weights` 실패 · 저장 쪽 지문 없는 부분 상태 → 실패 · 학습 명령은 지문을 쓰지 않음(상태 디렉터리 바이트·시간 그대로) · 두 사본 sha 같음 · 문구 ③. 어림 1 실작업일.
- **`[compat]`·판**: 학습 명령(`train`·`stable`·`pretrain`·sft `train*`)의 경로·산출 바이트 불변(지문은 점검에서만) → 판 그대로. **점검 산출(`cpt_preflight`·`sft_preflight`)은 바뀜**(④ detail 칸 · 판정) — 끝난 점검은 재판정하지 않고, 새 점검 run 만 새 판정. 소스 지문이 바뀌어 점검 run 열쇠가 바뀌므로 지금 실패한 재배합 점검(`cpt_preflight_relevance_gemma`)은 새 열쇠로 처음부터 — **GPU 재실행 ≈ 75 분**(8장 — D2-1157 어림 ㉢).
- 폐포: 새 게이트·하류 consumes 없음(점검 detail 칸만) · `edges.preflight_same` 대조 재료 불변.

**⑥ 곁 소견 — 안건 한 줄**: 12B 사전학습판의 웜업 앞 모든 걸음 기울기 노름 17~662 가 전부 자르기 1.0 에 걸림 ㉡(D2-1157) → 학습 건강 신호. §15.53 ①·③(임베딩·헤드 차등 학습률 0.2 · 정점 1e-5 · 예열 5~10% 재제안 — Q2-252)과 묶어, **매개변수 묶음별 기울기 노름 분해**(임베딩·헤드 / 주의 / MLP / 정규화 — 첫 20 걸음, GPU 수 분 진단 과제)로 큰 노름이 어디서 오는지 먼저 본다(설계 범위 진단 — 결과는 Q2-252 판단 재료).

**⑦ 리뷰 235301Z 반영(2026-12-05 · contract-designer — 이 ⑦ 이 ①~⑤ 와 겹치면 ⑦ 이 이김 · sft.md §42.36 에 같은 문장)**

| # | 조건 | 계약 |
|---|---|---|
| 1 | 첫 걸음 대조 기준 | 재개 첫 걸음 손실(②(ㄱ))의 **대조값 = 상태 k 를 저장한 프로세스가 중단 없이 계산한 걸음 k+1 손실**이다. 점검 ④ 의 1 회(끊지 않는 run)는 **부분 산출 상태에서 잇지 않고 언제나 처음부터** 돈다(재개 손잡이를 끔 — 같은 열쇠 재시도에서 양쪽이 같은 저장점에서 이어 지문 밖 결함이 함께 들어가는 길을 막음). 그 값을 점검 산출 내용 파일에 `reference_first_step{step: k+1, loss, saved_by: "uninterrupted", attempt}` 로 보존. 1 회가 이어 온 흔적이 있으면(`run_restarted_at_step` 값 있음) 대조값이 없는 것으로 보고 ④ 실패 — 「중단 없는 대조값 없음 — 부분 산출을 지우고 새 대조 실행」 |
| 2 | 증거 보존 | 점검 산출 **내용 파일**(새 파일 `state_fp.json` — content_id 안)에 `{rule: "state-fp-1", step: k, world, saved{rank<r>: 지문}, restored{rank<r>: 지문}, reference_first_step}` 를 보존 — 부분 산출이 정리돼도 명령줄 사후 재판정(`_resume_recheck`·`cpt.preflight_recompute`)이 이 파일만으로 같은 비교를 다시 함. 새 판정에서 한쪽 증거(saved 또는 restored, 순위 하나라도)가 없으면 **실패**(없음 ≠ 같음). `logs/state_fp/` 는 작업 중 자리일 뿐 정본은 이 파일 |
| 3 | param_groups 소속 | `optim_hparams` 를 **묶음마다 `{정렬한 매개변수 정규 이름(FQN) 목록, 하이퍼(lr·betas·eps·weight_decay)}`** 로 지문화(묶음 순서는 그대로 — 차등 학습률 두 묶음(§15.53 ①) 에서 「임베딩이 몸통 묶음으로 옮겨 감」 같은 소속 오류를 잡음). 음성 대조: 하이퍼는 그대로 두고 매개변수 하나의 소속만 다른 묶음으로 옮김 → `optim_groups` 실패 |
| 4 | 자료 위치 | 계산값(`k × 걸음당 수`) 대신 **순위마다 자료 선택기가 실제로 가리키는 다음 묶음의 순서 열쇠 목록**(다음 걸음 k+1 에 그 순위가 쓸 시퀀스의 순서 열쇠 `<구간>:<dataset>:<index>` — 정렬하지 않은 실제 순서)을 지문화: 저장 쪽 = 저장 직전 선택기에서 다음 묶음을 **꺼내지 않고 들여다봄**, 되살린 쪽 = 복원 직후 같은 방식. 계산값 `{step, sequences_consumed, order_sha256, labels_dropped}` 는 보조로 함께. 음성 대조: 걸음 수·전체 순서 해시는 그대로 두고 다음 묶음만 한 칸 밈 → `data_next` 실패 |
| ⓐ | 이름별 해시 | 지문은 **항목 합산 해시와 함께 열쇠(텐서 이름)별 해시를 모두 보존**(가중치·m·v·step 은 열쇠마다, 난수는 생성기마다, 묶음은 묶음마다) — 실패 문구·보고에 어긋난 순위·항목·**텐서 이름(최대 셋 + 총 수)** 을 적음(값·바이트 없음). 크기: 매개변수 618 × 4 칸 × 64자 ≈ 수백 KB/순위 — 내용 파일에 둠 |
| ⓑ | 한 장 `bitwise` | **한 장 + `bitwise`(+ 시험 손잡이 꺼짐) 조건에서는 이후 걸음(k+2 … n) 손실·기울기 노름·학습률의 바이트 같음 판정을 그대로 유지**(§15.52 바이트 대조 — 이 조건은 실측 잡음 0). 이후 걸음 손실을 「보고만」으로 낮추는 완화(②(ㄷ))는 **여러 장 또는 비결정(`tolerance` · 손잡이 `nondeterministic`) 조건에만** — 완화의 실측 근거(D2-1157)가 8장 전체 파라미터 조건뿐이므로 |

- 구현 회차 C-fp 시험에 더함: 1 — 1 회를 부분 상태에서 이어 오게 한 재시도 → 실패 · 2 — 부분 산출 정리 뒤 사후 재판정 통과 · `state_fp.json` 의 restored 한 순위를 지우면 실패 · 3·4 — 위 음성 대조 둘 · ⓐ — 실패 문구에 텐서 이름 · ⓑ — 한 장 `bitwise` 에서 이후 걸음 손실을 1e-9 만 바꿔도 실패.

- **⑦ 보완 — 리뷰 235504Z(2026-12-05 · contract-designer · cpt.md §15.54 ⑦ 과 sft.md §42.36 에 같은 문장)**:
  - **재판정 범위**: `state_fp.json` 하나만으로 다시 할 수 있는 것은 **저장 쪽·복원 쪽 지문 비교(①·⑦-3·⑦-4·⑦-ⓐ)뿐**이다. 첫 걸음 손실 대조(②(ㄱ)·⑦-1)와 한 장 `bitwise` 의 이후 걸음 바이트 대조(⑦-ⓑ)까지 포함한 **전체 재판정**에는 같은 점검 산출의 `report.json` 에 실린 두 run 의 걸음별 **원값**(중단 없는 run 과 재개 run 각각의 걸음 k+1 … n 마다 손실 · **기울기 노름**(자르기 전 원값) · 학습률 · 토큰 수 — 상대 차가 아니라 값 자체를 실어 바이트 재대조가 되게 · 〔리뷰 235626Z ①〕)이 함께 필요하다 — 두 파일은 **같은 점검 산출 안**(둘 다 content_id 재료)이며, 사후 재판정은 둘 가운데 하나라도 없으면 실패.
  - **이후 걸음 손실 판정 완화의 적용 범위 — 8장 전체 파라미터 CPT 체제로 한정**(실측 근거 D2-1157 이 그 체제뿐). 그 밖의 여러 장 체제(**LoRA CPT · 지시학습 sft 의 LoRA·전체**)는 그 체제에서 **같은 저장점 두 재개의 잡음**(`same_state_noise`)을 실측하기 전까지 **이후 걸음 판정을 유지**한다 — 옛 두 겹 문턱(cpt §15.52 (ㄷ) · sft §42.24 ② (ㄷ) — 상대 ≤ 1e-2)을 상태 지문 대조와 **함께** 판정. 실측(그 체제의 점검 산출 `same_state_noise.max_rel` 두 번 이상)이 1e-2 를 넘으면 그 체제도 장부 결정으로 완화한다(설계 범위 — 값을 넓히지 않고 「보고만」 으로). 한 장 `bitwise` 는 ⑦-ⓑ 대로 바이트 판정 유지.

### 15.55 구현 기록 C-fp — 점검 ④ 상태 지문 대조 `state-fp-1`(2026-12-05 — tool-builder · §15.54 ①~⑦ · ⑦ 보완 · 조율자 규칙 D2-1162 ②③ · D2-1166 ①②(D2-1162 ① 정정) · 장부 D2-1157·1158 · 계약 본문은 바꾸지 않음 · sft 쪽 sft.md §42.37)

**계약 절 → 구현 위치**
- **① 지문**(공용 엔진 `packages/pmodel-train` **tr-10 → tr-11** — §15.54 ④ 의 「다음 번호 tr-10」은 C-delta 가 이미 씀 ㉠ `RELEASES.json`): `state.py` — `STATE_FP_ID = "state-fp-1"` · `STATE_FP_V1`(sha256 · 머리 정규 JSON + `\x1e` + 몫 바이트 · 조각 256 MiB · python 난수 pickle 4 · 항목 여섯) · `state_fingerprint(msd, osd, rng, data_pos, *, data_next, param_names)` — ①「저장한 바로 그 사전」을 받으려고 인자를 사전으로(§15.54 ⑤ 의 `(model, opt, cuda, data_pos)` 와 이름이 다름) · DTensor 는 `to_local` 몫 + `compute_local_shape_and_global_offset` 시작 좌표 · 한 장 경로의 옵티마이저 정수 색인은 매개변수 이름으로 바꿔 적음 · `compare_state_fp`(문턱 없음 · 순위 수·규칙 이름·항목 지문·텐서 수 · 문구 = 순위·항목·열쇠 최대 셋 + 수) · `read_state_fp`. `Checkpointer` — ck 칸 `fingerprint{dir}`(점검 ④ 의 1·2 회만 켬): `_save` 가 상태 파일을 쓴 뒤·`progress.json` 전에 `saved` 지문(죽기 전에 남음) · `restore` 두 길(부분 산출·이어 받을 상태) 모두 `_after_load` 에서 `restored` 지문 · 엔진이 다는 `data_selector` · 시험 손잡이 `fp_break`.
- **②·⑦-ⓑ·⑦ 보완 판정**: 새 모듈 `resumecheck.py`(cpt ④·sft ⑤ 한 몸 — 두 사본 sha 대조가 갈림을 막음): `regime_of`(체제 셋 — `bytes` = 한 장 결정 조건 · `later_report` = **전체 파라미터 8장**의 사전학습 점검(`LATER_REPORT_GPUS = 8` — D2-1166 ①) · `later_judged` = 그 밖(2·4장 전체 · 여러 장 LoRA · 한 장 + `nondeterministic` · sft 전부)) · `resume_check` · `resume_recheck` · `collect_state_fp` · `reference_first_step`. 도구 `preflight._resume_check` 는 얇은 감쌈(문턱은 도구 별칭 상수를 부를 때마다 넘김 — 규칙을 끈 사본 시험이 계속 닿게).
- **판정 겹**(`judged_by` 값): `state_fp`(모든 체제) · `bytes`(한 장 결정 조건 — 비교 걸음 전부 손실·기울기 노름·학습률 16진 같음, **새 값**) · `first_step` · `tokens` · `lr` · `later_steps`(**판정 체제에서만** — `later_report` 에서는 사유 목록에 넣지 않고 `later_steps_note` 「잡음 크기 참고(판정 아님)」 · `later_steps_judged: false` — D2-1162 ②).
- **⑦-1**: 1 회 앞에서 이 열쇠의 부분 산출 `state/`·`points/`·`logs/state_fp/` 를 지워 언제나 처음부터(재개 손잡이 끔과 같은 효과 — 공용 엔진 변경 없이) · 대조값 `reference_first_step{step, loss, loss_hex, saved_by: uninterrupted | resumed, restarted_at_step, attempt}`(attempt = `--run-dir` 의 마지막 이름 — spine 은 `attempt_NNN`) · 1 회가 이어 온 흔적이 있거나 값이 없으면 `first_step` 실패 「중단 없는 대조값 없음 — … 부분 산출을 지우고 새 대조 실행」.
- **⑦-2(D2-1166 ②)**: 점검 산출에 **별도 내용 파일 `state_fp.json`** = `{rule, step, world, saved{rank<r>: 지문(항목별·열쇠별 해시 포함)}, restored{…}, reference_first_step}`(정규 JSON — 열쇠 정렬 · `resumecheck.state_fp_bytes`). report.json(·measures.json) 의 ④ detail `state_fp` 는 그 파일을 **가리킴** `{rule, file: "state_fp.json", sha256, step, world, problems, ok}`. 도구 판정(`judge(detail, state_fp_doc=…)` — 실행 중엔 부분 산출 `logs/state_fp.json` 작업 사본)과 사후 재판정(`cpt.preflight_recompute` — 산출의 `state_fp.json` 을 읽음 `load_state_fp`)이 같은 문서를 읽음 · 파일이 없거나 sha256 이 참조와 다르면 재판정 실패(`fields:state_fp.json` · `state_fp_ref`). 부분 산출 `logs/state_fp/step_<k>/{saved,restored}/rank<r>.json` 은 순위별 작업 자리. `preflight.shape` 는 공통 파일 밖으로 `report.json`·`plan.json`·`state_fp.json` 을 받고 **조건부 필수**로 가름(`state_fp_presence` — ④ detail 에 `state_fp` 참조가 있으면 `state_fp.json` 필수 · 참조 없는 옛 산출(C-fp 전 — 옛 두 겹 재셈 `_resume_recheck` 로 읽고 재판정하지 않음)에 그 파일이 있으면 실패 — 아래 어긋남 ①).
- **⑦-3**: 항목 `optim_groups` = 묶음마다 `{params: 정렬한 매개변수 이름, hyper: params 밖 칸 전부}`(lr·betas·eps·weight_decay 에 amsgrad·foreach 등 torch 칸까지 — 상위 집합).
- **⑦-4**: 항목 `data_next` = 엔진 자료 선택기(`engines/hf.py`·`fsdp.py` 의 `batch_of` — 학습 고리와 같은 함수)가 걸음 k+1 에 그 순위에 줄 묶음의 순서 열쇠 `seq:<전역 시퀀스 번호>`(실제 순서) + 그 토큰 바이트 sha256 · 항목 `data` = 계산값 `{step, sequences_consumed, order_sha256(학습 열 전체), labels_dropped, trace_len}`(보조).
- **⑦-ⓐ**: 항목별·열쇠별 해시를 내용 꼴에 모두. **⑦ 보완 재판정**: `resume_recheck` 필수 칸 `state_fp(rule·saved·restored·reference_first_step) · per_step(두 run 원값 — 손실·자르기 전 기울기 노름·학습률·토큰 수 · float64 16진 `float.hex` · dtype 이름) · judged_by · regime · first_step_uninterrupted · resume_step · steps_compared` — 하나라도 없으면 `fields:<칸>` 실패 · 16진 원값에서 겹을 다시 냄 · 10진·파생 칸이 원값에서 다시 센 값과 다르면 `per_step` · 체제 이름이 학습 방식·장 수와 안 맞으면 `regime` · 다시 낸 겹 ≠ 기록 `judged_by` 면 `judged_by`. `judge` 는 `state_fp` 칸이 있는 detail 만 이 길(옛 산출은 옛 `_resume_recheck` — 재판정 없음).
- **③ 문구**: 「값은 모두 두 run 사이 상대 차」 머리 · 「학습률 차」·「기울기 노름 차」 · 판정 조건 앞에 「판정 조건 —」.
- 도구 시험 손잡이 `PMODEL_CPT_BREAK=fp_break:<weights|optim|rng|data|groups>`(마지막 순위만 · data 는 선택기가 실제로 한 시퀀스 밈) · tool.toml 주석 한 묶음.

**설계 범위 안의 결정(장부 재료)**: ① 엔진 판 이름 tr-11 ② 지문 함수 인자 = 사전(저장한 바로 그 사전) ③ 판정 몸을 공용 엔진 한 모듈로(두 도구 사본 sha 대조로 갈림 차단) ④ 한 장 결정 조건 실패 겹 이름 `bytes` ⑤ 「1 회 처음부터」 = 도구가 부분 산출 세 자리를 지움 ⑥ `data_next` 열쇠 꼴 `seq:<번호>`(cpt 시퀀스는 문서·자료를 가로질러 잘려 「구간:자료:번호」 꼴이 없음) ⑦ 체제 `later_report` = 전체 파라미터 **8장만**(D2-1166 ① — D2-1162 ① 의 「장 수 ≥ 2」 를 정정: 2·4장은 실측 없음 → ≤ 1e-2 판정 + 지문) ⑧ 지문 쓰기 = 원자적(`.tmp` → 이름 바꿈) · 되살린 쪽은 2 회 앞에서 옛 파일을 지움.

**시험**(㉠ 2026-12-05 · CPU · `PMODEL_TRAIN_HF_PYTHON=envs/train-hf`): 자기 시험 `tests/test_cpt_cfp.py` — 빠른 8(체제 · 2% 이후 걸음: LoRA 8장·전체 4장 실패 / 전체 8장 보고만 · 첫 걸음 끊지 않은 값 없음 → 실패 · 지문 겹 · 지문 없음 → 실패 · 바이트 체제 1e-12 → 실패 · 16진 원값·파생 칸·체제 위조·필수 칸 · `state_fp.json` 없음·순위 빠짐·한쪽 손 편집·대조값 위조 → 재판정 실패 · `judge` 가 문서 없이 실패) + 느린 8(두 순위 gloo 전체 파라미터: 정상 통과·`state_fp.json` sha256 = 참조·부분 산출 정리 뒤 사후 검사 문제 0·파일 빼면 `preflight.shape`·④ 실패 · 음성 대조 여섯 · 끊고 다시). 바뀐 기존 시험(계약 변경 따라 최소): `test_cpt_resume_two_layer.py`·`test_resume_two_layer_contract.py`·`test_resume_recompute_contract.py`(합성 「같은 지문」을 넘김 · 바이트 detail 꼴 · 고정물에 `state_fp.json`) · `test_cpt_c4.py`(다시 돌리면 이어 가지 않음) · `test_cpt_c6.py`·`test_cpt_tr6.py`(엔진 판 tr-11). 빠른 묶음 기준선(HEAD 사본) 588 통과·0 실패. 전체(느린 포함, GPU·네트워크 제외) cpt+공용 엔진: 기준 사본 380 통과·실패 2 / 새 코드 399 통과·실패 4 — 실패 둘(`test_cpt_c1::…v2_code_golden`·`test_cpt_c2::…c1_code_golden`)은 기준 사본에서도 같음(기존), 둘(`test_cpt_fsdp::test_negative_control_wrong_split_is_caught` — 소스 글자를 바꿔 끼우는 음성 대조가 선택기 정리로 빗나감 → 선택기 안에 같은 줄을 둠 · 제 끊고 재개 시험이 옛 자리를 읽음)은 고친 뒤 관련 묶음 다시: 103 통과·1 건너뜀·**1 xpass**(`test_resume_two_layer_contract::test_cpu_trace_evidence[True]` — 「옵티마이저 누락은 (ㄷ) 검출 범위 밖」 xfail 이 이제 지문 겹으로 잡힘 → 표지 정리는 시험자 몫).

**음성 대조**(㉠ 두 순위 gloo · 점검 학습률 3e-3 — §15.52 의 손실 겹이 놓치던 설정): `fp_break:optim` → 「순위 1 항목 optim 다름」 · `fp_break:data` → 「순위 1 항목 data_next 다름 — 열쇠 ['keys', 'tokens_sha256']」(계산값 `data` 는 같음) · `fp_break:rng` → `rng` · `fp_break:weights` → `weights` · `fp_break:groups` → 「순위 1 항목 optim_groups 다름 — 열쇠 ['group000', 'group001']」(손실은 걸음마다 0 차 — 손실 겹으로는 못 잡는 꼴) · `skip_optim_resume` → 두 순위 모두 `optim` 다름(손실 차 걸음 16 1.39e-3 — 옛 겹이면 통과) · 시험 손잡이는 마지막 순위만이라 순위 0 은 같음.

**`[compat]`·판**: 계약 판 4 그대로 · compatible_from = 1. 학습 명령 바이트 대조(㉠ 재현 `work/cfp/golden/golden_cpt.py` — 같은 fixture 를 HEAD 사본(`git archive df3a0a3`)과 새 소스로 · 한 장·두 순위 각각 pretrain(a)·stable(b)·b 상태에서 이은 pretrain(c), 재개 간격 10 걸음 — 파일 458 개): 가중치·trace·평가 지점·병합 파일과 a·b 의 산출 content_id 12 개 같음(예 두 순위 a final `bb0ec9f89174` · 한 장 a trace `42eccbb5db4a`). 다른 것은 stable 의 `train_state/state/progress.json` 의 `sig`(실행 열쇠 — 소스 지문을 품어 어떤 소스 변경에도 바뀌는 기존 성질)와 그 상태를 입력으로 받은 c 의 `resolved_config.yaml` 입력 참조뿐(c 의 가중치·trace 파일은 같음). `pmodel status --json` 끝 코드 0 · cpt·sft 끝난 학습 단계는 모두 「끝남(호환)」 · 낡음 47 단계는 다른 도구(qagen·sftgen·rephrase·blend·eval 등 — 기존). `toolspec --check` cpt·sft 일치 · `vendor check` 12건 문제 0.

**어긋남·계약 질문(설계자 몫)**: ① **타입 선언** — types.toml `cpt_preflight`·`sft_preflight` 의 `files` 가 `["report.json", "plan.json"]` · 검사 주석 「두 파일만」 그대로인데 §15.54 ⑦-2·D2-1166 ② 는 새 내용 파일 `state_fp.json` 을 요구. spine 은 `files` 를 강제하지 않고 도구 `preflight.shape` 만 검사하므로 구현은 도구 쪽에서 조건부 필수로 받음 — 타입에 「state-fp-1 산출이면 `state_fp.json` 필수 · 옛 산출(④·⑤ detail 에 `state_fp` 참조 없음)은 두 파일 그대로 — 옛 두 겹 재셈으로 읽음」 을 명시하는 일은 설계자 몫. ② §15.54 ④⑤ 의 「다음 번호 tr-10」 → 실제 tr-11. ③ `state_fingerprint` 인자 이름(①「바로 그 사전」을 따름). ④ ⑦-4 의 열쇠 꼴 `<구간>:<dataset>:<index>` 는 cpt 학습 열에 없음(시퀀스가 문서·자료를 가로질러 잘림) → `seq:<전역 번호>` + 토큰 해시 · sft 는 기록 id. ⑤ ⑦-3 은 실패 이름 `optim_groups`, ① 은 항목 `optim_hparams` — `optim_groups` 하나로(① 의 이름은 쓰지 않음). ⑥ 한 장 결정 조건 실패 겹 `bytes`(①②의 `judged_by` 값 목록 밖 — 새 값). ⑦ 「보고만」 = 전체 파라미터 8장만(D2-1166 ①) — 다시 확인 요청(리뷰 013648Z 지적 3): 근거 ㉡ D2-1157 은 8장 실측뿐이라 맞음, 2·4장은 `same_state_noise` 실측 전까지 ≤ 1e-2 판정 + 지문.

**GPU 재실행**: `pmodel run cpt_preflight_relevance_gemma`(8장 · 새 소스 지문 → 새 열쇠로 처음부터 — 부분 산출 `_partial/8cd59c03…` 은 옛 열쇠라 건드리지 않음) — ≈ 75 분(D2-1157 어림 ㉢) + 지문 비용 ㉠ 어림: 순위당 상태 약 19 GB(137 GiB ÷ 8 ㉡ 진단 기억) ÷ sha256 1.5 GB/s(이 서버 CPU 실측) ≈ 13 초 × 두 쪽(순위끼리 나란히) — 1 분 안쪽.
