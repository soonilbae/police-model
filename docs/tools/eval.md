# eval — 평가 하네스(`evaluate`) — 계약 판 1(세로 한 줄 몫)

> 설계 [`architecture.md`](../design/architecture.md) §4(eval 행)·§6.5(eval_results)·§7(봉인 평가 접근 장부)·§10, 결정 D2-0030(봉인 — 절차적)·D2-0047(nel results 상위호환)·D2-0099 ③⑥(정답 위치 균형·순환, MCQ 채점 두 형식)·D2-0125·D2-0177. 공통 규약 [`docs/design/vertical-slice.md`](../design/vertical-slice.md)(「공통 §A…」), 봉인 토큰 규약 `docs/tools/spine.md` §5.7.
>
> **정본의 갈래**: `tools/eval/tool.toml`(구현됨 — 처음 초안은 §8), types.toml `eval_results`·`eval_suite`(입력). 값은 config `bench.mcq_position`·`eval.bootstrap_n`. **상태(2026-10-23 계약 되돌림 3회차 뒤)**: 계약 판 1 — **구현됨**(`tools/eval/`, 이 문서 끝의 구현 절), 합성 fixture 시험 `tests/vslice/`, 실제 원천 표본 실행(파일럿) 전 — GPU 단계 환경 준비(vertical-slice §A2.1) 뒤. 바뀐 결정은 `docs/design/vertical-slice.md` §A12.1·§A12.2.

> **판 2 일부(2026-10-25, H6 앞 정리 회차 — D2-0231, 계약 문안만 — 구현은 다음 회차)**: **외삽 고정 몫**만(§13). 규칙·산출물 바이트는 바뀌지 않으므로 `contract_version` 은 **1 그대로**(measures 만 바뀜). 겹치는 곳은 §13 이 이깁니다.

## 1. 하는 일 — 판 1 과 뒤로

| 판 1(지금) | 뒤로(설계의 나머지) |
|---|---|
| eval_suite(tier easy·main) 하나 × 체크포인트 하나(checkpoint_hf **또는** checkpoint_native 꼴 hf) → 엔진 **hf**(transformers 순전파, GPU 1장)로 **닫힌 책·0-shot** 채점: main = **보기 문자 우도**(letter likelihood) + 보기 **순환**(정답이 모든 자리를 한 번씩 — 순환 평균 주 지표·엄격 순환 보조), easy = **정답 BPB**. 문항별 기록(`results.jsonl` — nel 상위호환)·집계(`bundle.json` — 부트스트랩 95% CI)·trace. 봉인 tier 입력은 spine 토큰 없이는 거부(판 1 레시피는 봉인을 열지 않음) | 생성+파싱 채점(config `bench.mcq_scoring` 의 `generate_parse`)·vLLM 엔진·생성형 3시드, few-shot(고정 풀 `bench.fewshot`)·정답 근거 제공 조건(진단 — 근거 원문을 입력으로, 검색기 없음; RAG 조건·`retrieve` 엔진은 사람 결정 D2-0204 로 이 과제에서 짓지 않음), 「선택지만」 기준선, 짝 검정(McNemar·permutation)·SNR, 문항 단위 재개(`_partial`), 심사·`judge-repro`, 오염 탐침(`contam_canary`), 안전 배터리, 다턴·도구 축, `eval serve`, 외부 API 기준점(입력은 질문 문자열만 — ingest.md §12.10.2), Brier·risk–coverage·인용 정밀도 |

**무엇을 재는가(판 1 과제의 성격 — 보고에 그대로 적음)**: 조문 번호 맞히기는 **학습한 원천 지식의 회상**입니다 — 법령 원문은 오염 차단 대상이 아니라 CPT 에 남으므로(D2-0125) 이 점수는 「원문을 보고 배운 것」을 묻고, 문항(질문+정답) 자체와 그 파생 학습 기록만 학습에서 막혀 있습니다. 판시사항 극성은 시점 분리 판례(원문째 학습에서 뺌)에서 나오므로 「보지 않은 사건」 쪽입니다. 판 1 의 easy·main 은 `purpose = wiring`(pbench.md §4.2) — 판정·논문 수치의 근거가 아니고, 무작위 초기화 tiny 모델의 점수는 우연 수준이 정상입니다(`eval.chance` 와 나란히 보고).

## 2. 입력과 출력

| 소비(역할: 타입) | 산출(역할: 타입) |
|---|---|
| `suite`: eval_suite, action `evaluate`, carries · `model`: checkpoint_hf(선택, carries) · `model_native`: checkpoint_native(선택, carries) — **`model`·`model_native` 가운데 정확히 하나**(precheck `inputs.one_model`; native 는 `format = "hf"` 만 — 판 1) | `results`: eval_results. parents = suite·model(또는 model_native), 모두 carries(결과에 문항 문자열 — 렌더한 프롬프트 — 이 들어가므로 문항의 권리가 내려감, 예: 외부 벤치 `distribute = deny`) |

- 간선: eval 은 서로 다른 tokenizer_line·chat_line 을 비교하는 것이 정상이라(설계 §6.4) suite 와 model 사이에 간선 검사가 없음. 모델 안 tokenizer 는 `tokenizer.probes_match`(공통 §A8)로만 확인.

## 3. 규칙(판 1)

1. **채점자 고르기**: `access.json.tier` = `main` → 보기 문자 우도, `easy` → 정답 BPB. 그 밖(gate_once·final_heldout)은 아래 ⑥ 의 봉인 확인을 지난 경우에만 main 과 같은 채점(판 1 레시피에서는 생기지 않음).
2. **렌더**(`render-1`, 닫힌 책·0-shot): `질문: {question}\n{A. 보기1\nB. 보기2 …}\n답:`(보기 문자 = A, B, C, …). prompt 문자열은 results 에 그대로 저장하고 `prompt_hash = sha256(prompt)`.
3. **보기 문자 우도**: 보기마다 이어쓰기 `" " + 문자` 의 로그 확률 합(프롬프트 토큰 id + 이어쓰기 토큰 id 를 따로 인코딩해 이음 — 공통 §A8, OLMES 꼴). 가장 큰 것이 고른 답(같으면 앞 자리). **순환**(config `bench.mcq_position = balanced_cyclic` 의 채점 몫): 보기 수 k 만큼 보기를 한 칸씩 돌린 k 번(r = 0…k−1, r = 0 은 suite 의 배치 그대로)을 모두 채점 — 문항 점수 = 맞힌 순환 비율(주 지표 `accuracy`), 모든 순환에서 맞힘 = `accuracy_strict`. results 한 줄 = (문항, 순환), `repeat = r`.
4. **정답 BPB**: 이어쓰기 `" " + 정답 문자열` 의 음의 로그 확률 합 ÷ (ln 2 × 이어쓰기 UTF-8 바이트 수). 문항마다 한 줄(`repeat = 0`, `reward` = BPB, `metadata.metric = "bpb"`).
5. **집계**: 과제별·**노출 표지별**(eval_suite `exposure.source_text` — `in_training` = 원천 지식 습득, `held_out` = 보지 않은 사건, `external` — D2-0125 ⑤, pbench.md §4.2)·전체 평균, 부트스트랩 95% CI(문항 단위 재표집, 반복 `bootstrap_n` = config `eval.bootstrap_n`, 시드 `ci_seed` — 결과에 기록). 우연 수준 `eval.chance` = 문항마다 1/k 의 평균.
6. **봉인**: suite tier ∈ {gate_once, final_heldout} 이면 실행 전 `access.verify(output_dir, env PMODEL_SEALED_TOKEN, tier, suite_content_id)`(`_vendor/access.py` 사본 — spine.md §5.7) — 실패하면 `sealed_access_denied`(human, 끝 코드 2, manifest 없음). `--precheck-only` 에서는 verify 를 부르지 않고 「봉인 확인은 실제 실행 때」 알림. easy·main 의 조회 횟수는 spine 이 장부에 셈(도구 몫 아님).
7. **결정 조건**(공통 §A6) — 순전파만이라도 같은 조건을 켬(배치 크기 고정 — 도구 상수 `BATCH_V1` 와 순서 = 문항 id 순).
8. **길이 초과**: 렌더한 프롬프트 + 이어쓰기의 토큰 수가 모델 config 의 `max_position_embeddings` 를 넘는 문항은 **자르지 않고 채점하지 않음** — `bundle.json.dropped_items[{item_id, reason: "prompt_too_long"}]`·`eval.ledger.dropped.prompt_too_long` 에 셈(types `results.items_match_suite` 는 그만큼 뺀 집합과 대조, D2-0189 ⑲). 과제의 몇 % 가 빠지는지가 보고에 그대로 보임.
9. **결과 꼴**(types `eval_results`): `{problem_idx, repeat, reward, item_id, native_id(= 원천 문항 id 가 있으면 그것, 없으면 item_id), task, prompt, prompt_hash, chat_line: null, gen_config: {temperature: null, top_p: null, max_tokens: 0, seed: ci_seed}, condition: {mode: "closed"}, model_output: [{continuation, sum_logits, num_tokens, is_greedy}], expected_answer, extracted_answer, scoring_details: {judge: null, rotation: r}, metadata: {category: task, metric}}`. `bundle.json = {derivation_key, eval_suite_content_id, model_content_id, harness_version: "eval-1", seeds: [ci_seed], scores{<task>: {n, accuracy, accuracy_strict, ci_low, ci_high} | {n, bpb, ci_low, ci_high}}, chance}`. `eval_trace.jsonl` = `{_type: "meta", derivation_key}` 다음 문항마다 `{item_id, done: true}`(판 1 은 재개에 쓰지 않음 — 뒤로).

## 4. 파라미터(계약 판 1)

`pmodel_eval.params:EvalParams`.

| 이름 | 꼴 | 필수·기본 | 출처 | 뜻 |
|---|---|---|---|---|
| `suite` | `{ref, content_id, path}` | 필수 | spine | |
| `model` · `model_native` | `{ref, content_id, path}` \| null | null | spine | 정확히 하나 |
| `engine` | enum `hf`·`vllm` | `hf` | 도구 기본값 | 구현 값 `hf` |
| `scoring` | `[enum letter_likelihood·generate_parse]` | `["letter_likelihood"]` | 도구 기본값 | 구현 값 `letter_likelihood`. config `bench.mcq_scoring.measure`(둘 다)는 `generate_parse` 가 구현되는 판에서 레시피가 잇음 — 그 전에는 결과·보고에 「채점 형식 하나만(사전 등록 형식 중 우도)」을 적음 |
| `position` | enum `balanced_cyclic`·`random_once`·`pride` | 필수 | config `bench.mcq_position` | 구현 값 `balanced_cyclic`(채점 몫 = 순환) |
| `condition` | enum `closed`·`fewshot`·`rag` | `closed` | 도구 기본값 | 구현 값 `closed`. `rag` 는 사람 결정 D2-0204 로 이 과제에서 쓰지 않음 — 다음 계약 판에서 정답 근거 제공 값을 더할 때 enum 에서 뺌(지금 판은 그대로) |
| `bootstrap_n` | int ≥ 100 | 필수 | config `eval.bootstrap_n` | §3 ⑤ |
| `ci_seed` | int ≥ 0 | 0 | 도구 기본값 | |
| `limit` | int ≥ 1 \| null | null | spine | 문항 id 순 앞 N(공통 §A3) |
| `log_level` | enum | `info` | — | cache_ignore |

## 5. precheck · postcheck

- precheck: 공통 §A5(입력 경계 검사 — eval_suite 의 `access.tier_present` 포함, 체크포인트의 `checkpoint.tokenizer_line_matches`) + `inputs.one_model` · `access.sealed_token`(§3 ⑥) · `tokenizer.probes_match` · `params.implemented` · `env.engine_present` · `env.gpu` · `env.memory_estimate`(추론: 매개변수 × 2바이트 + `max_prompt_tokens × batch × vocab × 4` 를 **장치의 실제 메모리**(`torch.cuda.get_device_properties`)와 견줌 — eval 은 config `compute.gpu_memory_gb` 를 파라미터로 받지 않음, D2-0189 ⑱) · `rights.evaluate_allowed`.
- postcheck: types `eval_results` checks(`results.items_match_suite` 는 parent suite 를 읽음 — limit 이면 앞 N) + `eval.ledger_closure`(문항 장부 — `dropped{beyond_limit, prompt_too_long}` 가 생겨 뜻이 있음, D2-0191 ③) · `eval.rescore`(results 의 sum_logits 로 고른 답·reward·집계를 다시 계산해 bundle 과 같음) · `eval.rotations_complete`(main 문항마다 순환 k 줄) · `eval.no_absolute_paths` · 공통 셋.

## 6. measures

`eval.n`·`eval.accuracy`·`eval.accuracy_strict`·`eval.accuracy_ci_low`·`eval.accuracy_ci_high`(main — easy 면 null)·`eval.bpb`·`eval.bpb_ci_low`·`eval.bpb_ci_high`(easy — main 이면 null)·`eval.by_task`·`eval.chance`·`eval.determinism`·`eval.peak_gpu_mb`·`eval.ledger`(단위 = 문항: `in` = suite 문항, `out` = 채점한 문항, `dropped{beyond_limit, prompt_too_long}`)·`eval.test_knobs`(공통 §A6 — 보통 null)·공통 §A3 넷. gates 에 쓸 이름은 판 2 에서 gates.toml 과 함께(지금 게이트 없음).

## 7. 오류

공통 §A5 + `sealed_access_denied`(human, 2 — 문구는 stub-b 선례: 「봉인 평가 문항은 spine(`pmodel run <단계> --open-sealed <결정>`)을 거쳐서만 엽니다」) · `engine_missing`·`gpu_unavailable`·`gpu_memory_insufficient` · `oom`(resource, 1 — 「같은 명령을 다시 — 배치는 도구가 절반으로 줄여 다시 하지 않음(자동 재시도 없음, D2-0043); 문항이 너무 긴 과제는 limit 로 먼저 확인」).

## 8. tool.toml 초안

```toml
[tool]
name = "eval"
version = "0.1.0"
contract_version = 1
determinism = "nondeterministic"       # 같은 기계·이미지에서는 결정 조건으로 content_id 같음(공통 §A6)
seeded = true
image = "pmodel/train-hf"              # 설계 §11 은 vllm 이미지 — 판 1 은 transformers 순전파만이라 train-hf(vLLM 엔진은 뒤로)
entry = "pmodel_eval.cli:main"
precheck = "pmodel_eval.checks:precheck"
postcheck = "pmodel_eval.checks:postcheck"
params_model = "pmodel_eval.params:EvalParams"
commands = ["evaluate"]                # serve·retrieve 등은 뒤로
dev_commands = ["postcheck", "toolspec"]
network = false
cache_ignore = ["log_level"]

[run]
protocol = 1

[source]
include = ["tools/eval/src"]

[engines.hf]
image = "pmodel/train-hf"

[resources]
gpus = 1

[[consumes]]
type = "eval_suite"
role = "suite"
required = true
carries_rights = true
action = "evaluate"

[[consumes]]
type = "checkpoint_hf"
role = "model"
required = false
carries_rights = true

[[consumes]]
type = "checkpoint_native"
role = "model_native"
required = false
carries_rights = true

[[produces]]
type = "eval_results"
role = "results"
provenance_class = "derived"
parents = [{ role = "suite", from = "suite", carries_rights = true },
           { role = "model", from = "model", carries_rights = true, optional = true },
           { role = "model_native", from = "model_native", carries_rights = true, optional = true }]
postcheck = ["jsonl.parse_utf8", "results.required_fields", "results.order", "results.items_match_suite", "results.bundle",
             "eval.rescore", "eval.rotations_complete", "eval.ledger_closure", "eval.no_absolute_paths",
             "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[precheck]
items = ["params.outdated", "params.schema", "params.implemented", "inputs.manifest", "inputs.not_sample", "inputs.boundary_recheck",
         "inputs.one_model", "access.sealed_token", "tokenizer.probes_match", "upstream.revoked", "rights.evaluate_allowed",
         "env.engine_present", "env.gpu", "env.memory_estimate", "output.dir_writable", "output.by_key"]

[measures]
names = ["eval.n", "eval.accuracy", "eval.accuracy_strict", "eval.accuracy_ci_low", "eval.accuracy_ci_high", "eval.bpb",
         "eval.bpb_ci_low", "eval.bpb_ci_high", "eval.by_task", "eval.chance", "eval.determinism", "eval.peak_gpu_mb", "eval.ledger",
         "eval.sample", "eval.extrapolated_full", "eval.wall_seconds", "eval.peak_rss_mb"]

[errors]   # 공통 §A5 + §7

[smoke]
max_seconds = 60
network = false
```

- 선택 parent 둘(`model`·`model_native`)은 `optional = true` — 그 run 이 받은 쪽만 parents 에 적힘.

## 9. 수용 시험(EV)

| # | 시험 | 음성 대조 |
|---|---|---|
| EV-01 | (gpu) fixture suite(main 4지 6문항·easy 4문항) × tiny init → results 줄 수 = 6×4 + 4, bundle 의 accuracy = results 에서 다시 센 값 | bundle 의 accuracy 를 바꾼 산출물 → `eval.rescore` 실패 |
| EV-02 | CPU 에서 도는 가짜 엔진(시험용 env `PMODEL_EVAL_ENGINE=fake` — 등록 엔진 표의 `fake`, 공통 §A6 「시험 손잡이」·D2-0189 ⑬; 그 산출물은 `eval.test_knobs` 가 있어 승격·하류 해석 거부)으로 순환·엄격 순환·BPB 식을 손계산과 대조(정답이 늘 A 인 편향 모델은 순환 평균이 1/k) | 순환을 끈 채점 → 편향 모델이 정확도 1 을 받아 시험이 잡음 |
| EV-03 | **봉인**: fixture 로 만든 gate_once suite → 토큰 없이 `sealed_access_denied`(manifest 없음), 쓴 토큰 재사용도 거부(VL-08) | `PMODEL_EVAL_BREAK=skip_access` → 결과가 생겨 시험이 잡음 |
| EV-04 | `model`·`model_native` 둘 다 / 둘 다 없음 → `inputs.one_model` 거부 | — |
| EV-05 | (gpu) 같은 기계에서 두 번 → content_id 같음(VL-07) | `PMODEL_EVAL_BREAK=nondeterministic` → 다름을 잡음 |
| EV-06 | evaluate = deny 인 suite → `rights_action_denied` | — |
| EV-07 | baseline(ckpt 산출)과 track(cpt 산출)의 bundle 이 같은 suite content_id·같은 문항 집합(VL-12) | — |
| EV-08 | workspace 환경에서 entry·checks·params import 됨, 실행 → `engine_missing` | — |
| EV-09 | **고정 몫 외삽(§13)**: 표본 실행의 `eval.extrapolated_full` 에 `fixed_seconds`·`fixed_rss_mb`, `wall_seconds = fixed + (표본 − fixed) × ratio`, 표본 시간보다 작지 않음. 가짜 엔진(EV-02)의 적재에 지연을 두면 `fixed_seconds` ≥ 그 지연 | 고정 몫을 비율에 곱하는 판 1 셈 대역 → 지연이 비율만큼 곱해져 기대보다 훨씬 크게 나와 잡힘 |
| EV-10 | **고정 끝 표지**: 고정 구간은 `S.score` 호출 **직전**에서 끝남 — 채점 쪽에 지연을 두면(가짜 엔진의 `score` 대역) `fixed_seconds` 에 안 들어가고 비율을 곱함 | 고정 끝을 `S.score` 뒤(집계 뒤)로 잡은 구현 → 채점 지연이 고정에 들어가 잡힘 |
| EV-11 | **문항 읽기는 고정이 아님(입력이 표본일 때)**: suite 가 표본 산출물이면 문항 읽기·거름 시간이 `fixed_seconds` 에서 빠지고 `inherited = true`, `basis.by` = 상류 `by`. suite 가 표본이 아니면(스스로 `limit`) 문항 읽기는 고정에 듦 | 문항 읽기를 늘 고정으로 넣은 구현 → 읽기에 둔 지연이 `fixed_seconds` 에 들어가 잡힘 |
| EV-12 | **정체성 불변**: 측정(시간·메모리)만 다르면 `content_id` 가 같음(소스가 달라 `derivation_key` 가 바뀌면 본문에 실린 키 때문에 달라짐 — §13 판 올림 문단), `contract_version = 1` | 산출물에 측정 값을 넣은 구현 → content_id 가 갈라져 잡힘 |
| EV-13 | **재기록 금지**: `fixed_seconds`·`fixed_rss_mb` 는 `extrapolated_full` 안에만 있고 params·resolved_config 에 없음 | 정체성 쪽에 넣은 구현 → `artifact.resolved_config` 검사가 잡음 |

## 10. 선행 연구 비교

가장 가까운 것: OLMES(Findings NAACL 2025 — 문자 우도·형식 고정), Biderman et al.(2024 — 평가 재현성), 보기 순환 평균은 위치 편향 보정의 표준 관행(D2-0099 ③). 같은 점: 문항 단위 기록·형식 고정·nel 결과 꼴. 다른 점: 결과에 suite·모델 content_id 와 권리를 계보로 묶어 봉인 접근 장부와 함께 남김. 주장 범위: 판 1 은 배선 — 점수로 무엇도 주장하지 않음(정본 `docs/research/2026-10-22_related-work-by-stage.md` §11).

## 11. 구현 지시(tool-builder)

- 자리 `tools/eval/`, 이미지 train-hf(spine 요구 S3), workspace 멤버(의존 pydantic·zstandard), `_vendor/{manifest,keyindex,access}.py`(사본 규약 — 계약 시험 `pmodel_testing.vendor` 가 access.py 도 보게 넓힘: test-engineer).
- v1 선독: `dsm/tools/harness/likelihood.py`·`perplexity.py`·`generative_mcq.py`(우도·BPB 계산 — 가져옴; 프롬프트 최적화·모델별 다른 틀 — 버림).
- 엔진 import 는 `engines/hf.py` 함수 안. fixture: 공통 §A12 + 가짜 엔진(EV-02).

## 12. 구현 기록(판 1 — 2026-10-23, 게시판 27번 구현 C)

> 계약 본문은 바꾸지 않았습니다. 아래는 설계 범위 안의 구현 결정과 실측입니다.

- **자리**: `tools/eval/` — `scoring`(렌더·순환·우도·BPB·집계, 순수 파이썬 — 가짜 엔진 주입)·`suitecheck`(eval_suite 경계 검사)·`engines/hf`(HFScorer)·`ckcheck`·`checks`·`cli`·`_vendor/access.py`(봉인 확인 사본).
- **설계 범위 안의 결정**: ① 순환 r 의 j 번째 자리 = 원래 보기 (j − r) mod k(정답 c → (c + r) mod k) ② easy(BPB)도 같은 render-1 프롬프트(보기 포함) 뒤 `" " + 정답 문자열` ③ 과제 BPB = 문항 BPB 평균 ④ 부트스트랩 = `random.Random(f"{ci_seed}:{과제}")`·`choices` 재표집·백분위(⌊0.025·(B−1)⌋, round(0.975·(B−1))) — 전체 `:__all__`, 노출 표지별 `:<과제>:<표지>` ⑤ 노출 표지별 점수는 `eval.by_task.<과제>.by_exposure`(bundle.scores 는 과제만 — `results.bundle` 수지가 과제 키로 셈) ⑥ 모델은 fp32 로 적재, 배치 BATCH_V1 = 8 오른쪽 채움 ⑦ `env.memory_estimate` 의 상한은 장치 실제 용량(eval 파라미터에 gpu_memory_gb 가 없음 — 계약 질문으로 올림) ⑧ `PMODEL_EVAL_BREAK=nondeterministic` 은 결정 조건을 끄고 산출물에 시각 파일을 넣음(순전파는 결정 조건 없이도 같은 값이 나와 그것만으로는 음성 대조가 서지 않음 — stub 선례) ⑩ `PMODEL_EVAL_BREAK` 실행(봉인 건너뜀·결정 조건 끔)은 캐시 포인터를 쓰지 않고 캐시를 재사용하지도 않음 ⑨ 프롬프트가 모델 max_position 을 넘어도 자르지 않음(판 1 문항은 짧음 — 계약 질문).
- **실측 ㉠(2026-10-23, A100 한 장, 합성 4지 6문항·easy 4문항)**: 무작위 초기화 init 과 cpt final 모두 main 정확도 0.25 = 우연 수준 0.25(엄격 순환 0) — 편향 모델이 한 문항 안에서 같은 자리를 고르면 순환 평균은 정확히 1/k, easy BPB 5.27, 결과 줄 24·4, 최대 GPU 1,668 MiB, 약 8초. 다른 출력 루트 두 번 → content_id 같음, 봉인 gate_once 를 토큰 없이 → `sealed_access_denied`(끝 코드 2, 산출물 없음), `skip_access` → 결과가 생김(음성 대조). **주의**: train-hf 에 zstandard 가 없어 `.jsonl.zst` 읽기만 미리 푼 사본으로 바꾼 시험 대역(scratch)으로 돌림.
- **v1 에서 가져온 것/버린 것**(`dsm/tools/harness/likelihood.py`·`perplexity.py`): 가져옴 — 동점이면 첫 후보, 보기 본문이 아니라 표기(문자) 우도, 문항별 기록(로그 확률까지), 부트스트랩 CI, BPB 분모 = UTF-8 바이트. 버림 — 후보 토큰 길이 불균일·절단을 「위반」으로 빼는 규칙(판 1 계약은 이어쓰기를 따로 인코딩하고 자르지 않음), 데이터에서 유도한 CI 시드(계약은 `ci_seed` 파라미터), 프롬프트 최적화·모델별 다른 틀.
- **2회차(2026-10-23, D2-0189 ⑬⑱⑲·D2-0191 ③)**: 시험 손잡이 `PMODEL_EVAL_ENGINE=fake`(`engines/fake.py` — 이어쓰기 토큰 로그 확률 = −1 − 9·u, u = sha256(canonical(앞 id 전부 + [토큰])) 앞 8바이트 ÷ 2⁶⁴, torch 없이 workspace 환경에서 cli 전 경로가 돎 — 가중치 이름·모양 대조와 GPU·메모리 검사만 건너뜀)·`PMODEL_EVAL_BREAK`, 둘 다 `knobs.py` 한 자리에서 읽고 켜지면 `eval.test_knobs`·캐시 포인터 안 씀; 길이 초과 = 순환·이어쓰기 가운데 하나라도 (프롬프트 + 이어쓰기 토큰) > `max_position_embeddings` 면 문항째 뺌 → `bundle.dropped_items[{item_id, reason: prompt_too_long}]`·`eval.ledger.dropped.prompt_too_long`(ledger out = 채점한 문항), `results.items_match_suite` = 묶음 − dropped; postcheck `eval.ledger_closure`(보존식 + dropped.prompt_too_long = dropped_items 수); `input_is_sample` 은 `--limit`. `tools/eval/README.md`.
- **3회차(2026-10-23, D2-0194 ③④⑤⑦)**: recovery 문안 — `sealed_access_denied` = §A5 문안, `engine_missing` = §A2.1 문안, `param_value_not_implemented` = §A5 꼴. 외삽 = `{basis{by: 문항, ratio = 묶음 문항 ÷ 표본 문항, inherited}, wall_seconds = 표본 시간 × ratio, peak_rss_mb(표본 peak), memory_rule: streaming, base_rss_mb}`, 비율 1 이고 입력이 표본이면 상류 비율 이어받음(없으면 null + `eval.sample.no_extrapolation`). 장부 `unit` = 「문항」. `--precheck-only` 실패 → `<run_dir>/precheck.json`.

## 13. 판 2 — 외삽 고정 몫(2026-10-25, D2-0231)

공통 §A3 판 2(고정 몫 셈·`by`·재기록 금지)를 따릅니다. **왜**: 판 1 은 파이썬·torch import 와 모델·토크나이저 적재 몫까지 비율로 곱했습니다. 표본(문항 20~31 개)의 도구 시간이 8.1~9.5 초뿐이라 그 대부분이 고정 몫인데 ratio 2296 을 곱해 18,674~21,714 초(≈ 5.2~6.0 시간)가 나왔습니다(㉡ `output/eval/*/*/measures.json` 네 줄).

**셈**:
- **`fixed_seconds`** = t0(= `main()` 첫 줄 — `eval.wall_seconds` 의 t0) → **`S.score` 호출 직전**(㉡ `cli.run_evaluate` 의 `S.score(...)` 줄 — precheck·봉인 확인·엔진 import·모델 적재·토크나이저 적재까지)에서 **문항 읽기·거름 시간을 뺀 값**. 단 suite 가 표본 산출물이 아니면(스스로 `limit` 으로 앞 N 문항을 고르는 실행 — suite 전체를 읽음) 문항 읽기도 고정에 들어감(표본 크기와 무관하게 전체를 읽으므로). 문항 읽기 둘레는 `checks.precheck` 안에서 재서 돌려줌(산출물에는 쓰지 않음).
- 채점(`S.score`)·집계(`S.aggregate` — 부트스트랩이 문항 수에 비례)는 비율을 곱하는 쪽. 사후 검사는 표본 시간에 들지 않음(판 1 과 같은 자리 — `eval.wall_seconds` 는 사후 검사 앞까지, 알려진 한계는 공통 §A3 판 2).
- **`fixed_rss_mb`** = `S.score` 직전의 프로세스 메모리(모델·토크나이저를 올린 뒤). `memory_rule` 은 판 1 그대로 `streaming`(기록만). GPU 쪽은 `eval.peak_gpu_mb` 그대로이고 외삽하지 않음.
- **`by`**: 스스로 고른 비율이면 `"문항"`, 이어받으면 상류 `by`(㉡ 파일럿에서 `by = 문항`, ratio 2296 은 문서 수의 비율 — 이름만 문항이라 사람이 틀리게 읽음. 이어받으면 이 문제가 풀림. 비율을 곱하는 문서/문항의 어긋남 자체(V2-02 와 이어짐)는 이 회차 밖).
- 이 도구의 `extrap.py` 는 prep·mix 와 함수 꼴이 같은 별개 사본(prep.md §16 구현 지시) — 같은 셈을 넣음.

**알려진 효과**(㉠ 거친 산수 — 고정을 6~7 초로 가정하면 표본 시간 8.1~9.5 초 가운데 채점이 약 1~3.5 초뿐이고, 그에 ratio 2296 을 곱하면 외삽 시간이 대략 0.7~2.3 시간. 표본이 20~31 문항이라 기울기를 믿을 수 없으므로 **확정 값이 아님** — 파일럿 재실행에서 data-engineer 가 새 외삽과 실측을 대조).

**판 올림**: 없음(`contract_version = 1`). measures 만 바뀌고 `measures.json` 은 content_id 에서 빠집니다(EV-12). 소스가 바뀌어 `derivation_key` 의 소스 digest 가 바뀌면 캐시가 한 번 빗나가고, `bundle.json`·`eval_trace.jsonl` 이 `derivation_key` 를 본문에 싣기 때문에(§2 9번) content_id 도 달라집니다(허용 — 소스가 다르면 같은 입력이어도 다른 산출물로 봄. 측정만 달라지는 경우는 같은 content_id). [정정 2026-10-25: 처음 문안 「같은 content_id」는 9번과 어긋났음 — 시험 EV-12 가 발견]

**구현 지시(다음 회차 tool-builder)**:

| 자리 | 바꿀 곳 |
|---|---|
| `tools/eval/src/pmodel_eval/extrap.py` | `extrapolate(…, fixed_seconds, fixed_rss_mb, upstream_by)`·`upstream_basis`(prep.md §16 과 같은 셈). |
| `tools/eval/src/pmodel_eval/checks.py` | `precheck` 가 문항 읽기·거름 둘레 시간을 `plan` 에 담아 돌려줌. |
| `tools/eval/src/pmodel_eval/cli.py` | `run_evaluate`: `S.score` 직전의 시각·메모리를 재서 `extrapolate` 에 넘김. 지금 `wall` 은 196행 근처에서 한 번 잼. |
| 시험 | `tools/eval/tests/` 에 EV-09~EV-13 과 음성 대조(가짜 엔진 — GPU 없이). |
