# cpt — 추가 사전학습(`train`) — 계약 판 1(세로 한 줄 몫: tiny CPT)

> 설계 [`architecture.md`](../design/architecture.md) §4(cpt 행)·§6.2(tool.toml 예시)·§6.4·§9·§9.x·§11, 결정 D2-0029(예산 단위 = 토큰)·D2-0031(비결정 도구는 시드 필수)·D2-0127(모델은 config, 전체 파라미터 학습만)·D2-0147·D2-0171(이 서버 GPU, 이 과제 전용)·D2-0172·Q2-110(본 학습 인프라 미정)·D2-0177. 공통 규약 [`docs/design/vertical-slice.md`](../design/vertical-slice.md)(「공통 §A…」).
>
> **정본의 갈래**: `tools/cpt/tool.toml`(구현됨 — 처음 초안은 §8), types.toml `checkpoint_native`·`train_trace`(판 1)·`binidx`(입력 요구). 값은 config `cpt.tiny_wiring`(배선용 tiny 값 — 사람 결정 값 아님)·`compute.*`·`base_model.training_method`. **상태(2026-10-23 계약 되돌림 3회차 뒤)**: 계약 판 1 — **구현됨**(`tools/cpt/`, 이 문서 끝의 구현 절), 합성 fixture 시험 `tests/vslice/`, 실제 원천 표본 실행(파일럿) 전 — GPU 단계 환경 준비(vertical-slice §A2.1) 뒤. 바뀐 결정은 `docs/design/vertical-slice.md` §A12.1·§A12.2.

## 1. 하는 일 — 판 1 과 뒤로

| 판 1(지금) | 뒤로(설계의 나머지) |
|---|---|
| binidx(mix) + checkpoint_hf(ckpt — 판 1 은 무작위 초기화 tiny) → 엔진 **hf**(transformers + torch, GPU 1장, 단일 프로세스)로 짧은 학습: 고정 순서 시드로 문서를 섞어 이은 토큰열을 seq_len 조각으로, 선형 예열 → 선형 감쇠(0까지), 토큰 상한 = `budget_tokens`. 결정 조건(공통 §A6)을 언제나 켬. 최종 체크포인트(checkpoint_native, 꼴 hf) + 학습 기록(train_trace — 스텝 손실·데이터 순서) | phase `anneal`·`stable`·`lc`(재워밍·감쇠 바닥 probe — config `cpt.decay_floor`; **구간별 QA 밀도(처음 80% 와 학습률 감쇠 구간 20% 의 붙는 글 1,000 토큰당 양 — `cpt.instruction_mix_per_1k_source_tokens`, D2-0212 ③)가 성립하려면 순서 섞기를 구간 안에서만 함** — 판 1 처럼 전체 문서를 한꺼번에 섞으면 구간 경계가 무너짐; 다음 판 안건, 계획 점검 2차 C20), **원문 뒤에 붙인 QA 묶음 보존**(사람 결정 D2-0210 ②·D2-0211 — mix 가 「원문+QA」를 한 문서로 내면 §3 의 문서 단위 순서 섞기가 둘을 떼지 않음; 다음 판에서 시험으로 확인, 붙이는 일 자체는 mix 안건), 중간 체크포인트(`intermediate`, many)와 track, 문서 간 attention 마스킹·packing, 다중 GPU(FSDP2)·Automodel·Megatron 엔진, 재개(체크포인트 조각 단위), Easy-BPB·MFU measure, 본 예산(`cpt.budget_tokens` — 사람 결정 대기), 학습 장소와 `cross_border_process` 대조(국외 실행기면 거부 — ingest.md §12.10.2 train·spine 안건), 주 모델 크기 메모리 실측(D2-0172 로 취소 — Q2-110 뒤) |

## 2. 입력과 출력

| 소비(역할: 타입) | 산출(역할: 타입) |
|---|---|
| `train`: binidx, action `train`, carries · `init`: checkpoint_hf, carries | `final`: checkpoint_native(`checkpoint.json.format = "hf"`, `init = {mode: continued, from_content_id: <init>}`) · `trace`: train_trace. 둘 다 parents = train·init(carries) — rights = 두 입력의 최솟값(예: 법령·판례·행정규칙의 `release_weights = deny` 가 그대로 내려옴). **`init` 는 `checkpoint_hf` 또는 그 `is_a` 하위**(D2-0244 — `checkpoint_native` 가 `is_a checkpoint_hf` 이므로 이전 산출로 이어 학습하는 길이 열림. 코드 판은 그대로, spine 타입 대조가 받음) |

- **간선**: `binidx.blend_json.tokenizer_line` = `init` 의 tokenizer_line(precheck `edges.tokenizer_line` — 설계 §6.4) · `seq_len` ≤ init `dims.max_seq`(`edges.seq_len`) · **판 2(D2-0419)**: `binidx.blend_json.bos_prefix_ids`(칸이 없으면 `[]`) = `init` 의 `checkpoint.json bos.prefix_ids`(`bos` 칸이 없으면 `[]`)(precheck `edges.bos_prefix` — 문서 머리 BOS 접두, mix.md §15).

## 3. 규칙(판 1)

1. **데이터 순서**: blend 의 데이터셋·문서(docs.jsonl.zst 순서)마다 열쇠 `<dataset>:<index>` 를 `sha256("order:<seed>:<열쇠>")` 오름차순으로 놓고 그 순서로 토큰을 이어 붙인 열(문서마다 문서 구분 토큰으로 끝남 — binidx 요구. precheck `edges.doc_sep` 가 blend.json 의 `doc_sep_id` = init 의 tokenizer audit `doc_sep_id` 인지 봄 — 실패 오류 이름은 `edges_tokenizer_mismatch` 를 같이 씀(메시지가 doc_sep 을 적음), D2-0189 ⑩·D2-0194 ⑧)을 `seq_len` 조각으로 자름(마지막 모자란 조각은 버림 — `cpt.tail_tokens_dropped`). 데이터셋 무게는 판 1 에서 순서에 쓰지 않음(blend_rule natural = 자연 몫 그대로). 스텝 수 = `floor(budget_tokens / (seq_len × micro_batch × grad_accum))`, 열이 모자라면 그만큼만(`cpt.data_exhausted = true`, 반복 epoch 없음 — epoch 상한은 뒤로). `limit` 이면 스텝 수 = min(위, limit).
2. **학습**: init 가중치를 fp32 로 읽어 bf16 autocast(`dtype`), AdamW(β 0.9·0.95, ε 1e-8, 가중치 감쇠 0.1 — 도구 상수 `OPT_V1`), 기울기 자르기 1.0, 예열 `warmup_steps` 선형 → `decay = linear_to_zero`. 레이블 = 입력을 한 칸 민 것(조각 안), 문서 경계 마스킹 없음(판 1 — 뒤로).
3. **결정 조건**(공통 §A6 ①~⑤) — 도구 `__main__` 첫 줄에서 `CUBLAS_WORKSPACE_CONFIG` 를 env 에 넣고 그 뒤 torch import. `cpt.determinism = {cublas_workspace, deterministic_algorithms, cudnn_deterministic, cudnn_benchmark_off, single_device: true, ok}`.
4. **장소**: 도구는 파라미터의 `<output>/…` 자리표시를 env `PMODEL_OUTPUT` 의 루트로 바꿔 읽을 뿐 기계 경로를 알지 않음 — 실행기 local·ssh(spine)와 config `compute` 값만으로 장소가 바뀜(Q2-110). GPU 는 `CUDA_VISIBLE_DEVICES` 의 첫 장(spine·운영자 env — 파라미터 아님, 정체성 밖). `compute.gpus` 는 메모리 검사의 상한으로만 읽음(판 1 은 1장만 씀).
5. **메모리 사전 검사**(설계 §9.x): 필요 ≈ 매개변수 수 × 16바이트 + 활성값 여유(판 1 식 = `seq_len × micro_batch × vocab_size × 4바이트 × 3`(로짓·소프트맥스·기울기) + `seq_len × micro_batch × hidden × layers × 34바이트`) — 그 값이 `gpu_memory_gb` 의 90% 를 넘으면 `gpu_memory_insufficient`(「micro_batch 나 seq_len 을 줄입니다 — config cpt.tiny_wiring, 또는 모델을 바꿉니다」). 실측 대조: 조율자 측정(hidden 512·층 4·어휘 248,128·seq 512 × 배치 8 에서 할당 14,098 MiB — `work/research/2026-10-23_vslice_env/` 를 직접 확인)에 식이 ±30% 안인지 시험 CP-06(감사 재계산은 1% 안 ㉢).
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
