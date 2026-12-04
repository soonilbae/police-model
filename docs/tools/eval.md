# eval — 평가 하네스(`evaluate`) — 계약 판 1(세로 한 줄 몫)

> 설계 [`architecture.md`](../design/architecture.md) §4(eval 행)·§6.5(eval_results)·§7(봉인 평가 접근 장부)·§10, 결정 D2-0030(봉인 — 절차적)·D2-0047(nel results 상위호환)·D2-0099 ③⑥(정답 위치 균형·순환, MCQ 채점 두 형식)·D2-0125·D2-0177. 공통 규약 [`docs/design/vertical-slice.md`](../design/vertical-slice.md)(「공통 §A…」), 봉인 토큰 규약 `docs/tools/spine.md` §5.7.
>
> **정본의 갈래**: `tools/eval/tool.toml`(구현됨 — 처음 초안은 §8), types.toml `eval_results`·`eval_suite`(입력). 값은 config `bench.mcq_position`·`eval.bootstrap_n`. **상태(2026-10-23 계약 되돌림 3회차 뒤)**: 계약 판 1 — **구현됨**(`tools/eval/`, 이 문서 끝의 구현 절), 합성 fixture 시험 `tests/vslice/`, 실제 원천 표본 실행(파일럿) 전 — GPU 단계 환경 준비(vertical-slice §A2.1) 뒤. 바뀐 결정은 `docs/design/vertical-slice.md` §A12.1·§A12.2.

> **다음 계약 판 안건(2026-11-06, 사람 결정 D2-0383 ② · D2-0384 — 계약 문안만)**: 렌더를 모델 등록부 선언(채팅 틀·생각 끄는 법)에서 읽음 · 탐욕 1회 · 채점은 전부 규칙(LLM 심사 재현 항목 제거, KCL 서술형 제외) · 정답 BPB 연속 지표 · 망각은 우도 형식 · 묶음 bootstrap 주 검정 · 탐침은 참고 열 · 시점 분리 기준 = 모델 공개일 — §14. 사람 지시 D2-0385: 기출 포함·평가 문항 자동 생성은 상당한 주의(사람 저작 문항이 정본) — §14.8.

> **D2-0420(사람 결정 2026-11-10)**: 중단 규칙(판정 시험 `gate_once`·판정식·작동특성·오경보율)이 이 과제에서 빠졌습니다. eval 의 일(문항 단위 결과·묶음 id·구간·봉인 확인)은 그대로이고, §14 의 「판정·악화·1차 사전 등록·판정 몫 gate_once」 서술은 **결과 보고(효과 크기·신뢰구간)와 분석 계획 고정(시점: 학습 단계 시작 직전(늦어도 P7.5 pilot 시작 전))** 으로 읽습니다. `gate_once` tier 는 **D2-0428 로 `final_aux`(최종 보조 봉인 묶음 — 학습을 모두 마친 뒤 최종 평가 때 `final_heldout` 과 함께 한 번만)로 이름과 뜻이 바뀜**(`access.verify`·§1 ⑥ 봉인 확인은 두 봉인 tier 에 같은 규칙 — 정본 spine.md §5.7, 묶음·보고 규칙 pbench.md §18.13). 채점형 2과제는 봉인 유지(D2-0427). **같은 날 easy 의 렌더도 바뀜(D2-0428 ② — §3 ②·§15)**: 보기 목록 없는 `render-2`.

> **D2-0500 · D2-0489(2026-11-16, 계약 문안만 — 구현은 다음 회차)**: **문항 꼴 표지**(「사례 적용」 하위 점수와 기출 「유형」)가 §18 에 정해졌습니다 — 새 명령 `forms`·`formcheck`(반입 기록에서 id·표지만 내는 결정적 규칙 `cf-1`·`tm-1`, 사람 확인 시트는 열린 묶음에서만)와 `evaluate` 의 선택 입력 `forms`(없으면 바이트·키 그대로). 봉인 도구·묶음은 고치지 않음.

> **D2-0502 · D2-0506(2026-11-16)**: §20 — 문항 꼴 표지 단계 `eval_item_forms`·`eval_item_forms_check` 를 레시피에 배선(1판 기출 시트 100행까지 실행 가능, 평가 단계에는 잇지 않음) · **「실제 사건 적용」 하위 점수** 계약 문안(019 형사 보존 기록 288 → 기초사실 칸에서 죄명·적용 조문, `set-f1-1` 집합 F1, 새 명령 `cases`·`caseeval` — 구현은 다음 회차).

> **D2-0432 ⑤(2026-11-11, 계약 문안만 — 구현은 다음 회차)**: **few-shot(5샷) 조건과 기준점 측정 묶음**이 §16 에 정해졌습니다(예시 묶음 입력 `shots`·고르기 규칙 `fs-1`·겹침 금지 검사·학습 전후 짝). 닫힌 책 실행의 바이트·키는 안 바뀌고 `contract_version`·`harness_version` 도 그대로입니다.


> **판 2 일부(2026-10-25, H6 앞 정리 회차 — D2-0231, 계약 문안만 — 구현은 다음 회차)**: **외삽 고정 몫**만(§13). 규칙·산출물 바이트는 바뀌지 않으므로 `contract_version` 은 **1 그대로**(measures 만 바뀜). 겹치는 곳은 §13 이 이깁니다.

## 1. 하는 일 — 판 1 과 뒤로

| 판 1(지금) | 뒤로(설계의 나머지) |
|---|---|
| eval_suite(tier easy·main) 하나 × 체크포인트 하나(checkpoint_hf **또는** checkpoint_native 꼴 hf) → 엔진 **hf**(transformers 순전파, GPU 1장)로 **닫힌 책·0-shot** 채점: main = **보기 문자 우도**(letter likelihood) + 보기 **순환**(정답이 모든 자리를 한 번씩 — 순환 평균 주 지표·엄격 순환 보조), easy = **정답 BPB**. 문항별 기록(`results.jsonl` — nel 상위호환)·집계(`bundle.json` — 부트스트랩 95% CI)·trace. 봉인 tier 입력은 spine 토큰 없이는 거부(판 1 레시피는 봉인을 열지 않음) | 생성+파싱 채점(config `bench.mcq_scoring` 의 `generate_parse`)·vLLM 엔진·~~생성형 3시드~~ → 탐욕 1회·표집 과제만 시드(D2-0384 B2, §14.2), few-shot(고정 풀 `bench.fewshot` → **§16 에 계약 문안**, D2-0432 ⑤)·정답 근거 제공 조건(진단 — 근거 원문을 입력으로, 검색기 없음; RAG 조건·`retrieve` 엔진은 사람 결정 D2-0204 로 이 과제에서 짓지 않음), 「선택지만」 기준선, 짝 검정(~~McNemar·permutation~~ → 묶음 bootstrap 주·McNemar mid-p 민감도, D2-0384 A6)·SNR(보고만 — B5), 문항 단위 재개(`_partial`), ~~심사·`judge-repro`~~(D2-0384 — 채점은 전부 규칙, §14.3), 오염 탐침(`contam_canary` — 참고 열, A5), 안전 배터리, 다턴·도구 축, `eval serve`, 외부 API 기준점(입력은 질문 문자열만 — ingest.md §12.10.2), Brier·risk–coverage·인용 정밀도 |

**무엇을 재는가(판 1 과제의 성격 — 보고에 그대로 적음)**: 조문 번호 맞히기는 **학습한 원천 지식의 회상**입니다 — 법령 원문은 오염 차단 대상이 아니라 CPT 에 남으므로(D2-0125) 이 점수는 「원문을 보고 배운 것」을 묻고, 문항(질문+정답) 자체와 그 파생 학습 기록만 학습에서 막혀 있습니다. 판시사항 극성은 시점 분리 판례(원문째 학습에서 뺌)에서 나오므로 「보지 않은 사건」 쪽입니다. 판 1 의 easy·main 은 `purpose = wiring`(pbench.md §4.2) — 판정·논문 수치의 근거가 아니고, 무작위 초기화 tiny 모델의 점수는 우연 수준이 정상입니다(`eval.chance` 와 나란히 보고).

## 2. 입력과 출력

| 소비(역할: 타입) | 산출(역할: 타입) |
|---|---|
| `suite`: eval_suite, action `evaluate`, carries · `model`: checkpoint_hf(선택, carries) · `model_native`: checkpoint_native(선택, carries) — **`model`·`model_native` 가운데 정확히 하나**(precheck `inputs.one_model`; native 는 `format = "hf"` 만 — 판 1) | `results`: eval_results. parents = suite·model(또는 model_native), 모두 carries(결과에 문항 문자열 — 렌더한 프롬프트 — 이 들어가므로 문항의 권리가 내려감, 예: 외부 벤치 `distribute = deny`) |

- 간선: eval 은 서로 다른 tokenizer_line·chat_line 을 비교하는 것이 정상이라(설계 §6.4) suite 와 model 사이에 간선 검사가 없음. 모델 안 tokenizer 는 `tokenizer.probes_match`(공통 §A8)로만 확인.

## 3. 규칙(판 1)

1. **채점자 고르기**: `access.json.tier` = `main` → 보기 문자 우도, `easy` → 정답 BPB. 그 밖(final_aux·final_heldout)은 아래 ⑥ 의 봉인 확인을 지난 경우에만 main 과 같은 채점(판 1 레시피에서는 생기지 않음).
2. **렌더**(닫힌 책·0-shot — **tier 마다 하나, 이름 둘**): **`render-1`**(main — 보기 문자 우도): `질문: {question}\n{A. 보기1\nB. 보기2 …}\n답:`(보기 문자 = A, B, C, …). **`render-2`**(easy — 정답 BPB, **D2-0428 ② 로 새로 정함**): `질문: {question}\n답:` — **보기 목록 없음**(이어쓰기 = `" " + 정답 문자열`, ④). 옛 easy 는 render-1(보기 포함)을 썼고 그 산출은 낡음(§15). 번호는 **프롬프트 모양이 바뀔 때마다 올리고** 한 번호의 뜻은 바꾸지 않습니다(§14.1 의 채팅 틀 렌더는 구현 전이라 옛 문안의 이름 `render-2` 를 **`render-3`** 으로 옮김). easy 에는 보기 문자가 프롬프트에 없으므로 순환이 없습니다(문항당 한 줄 — ④ 그대로). prompt 문자열은 results 에 그대로 저장하고 `prompt_hash = sha256(prompt)`. **BOS 접두**(2026-11-10, D2-0418 — 판 1 의 고침): 모델 입력 `checkpoint.json` 의 `bos.prefix_ids`(ckpt 가 반입 때 잰 접두, ckpt.md 「BOS 규칙」)를 토큰화한 프롬프트 머리에 **한 번** 붙임(이어쓰기에는 안 붙임). Qwen3·Qwen3.5 = `[]`(변화 없음), Gemma 4 = `[BOS]`. 길이 초과 판정(⑧)도 접두 길이를 셈. 이전에는 붙이지 않아 Gemma 본 평가가 보기 A 쏠림·우연 이하로 나왔음(smoke-main 38e33a04c57b — 거절).
3. **보기 문자 우도**: 보기마다 이어쓰기 `" " + 문자` 의 로그 확률 합(프롬프트 토큰 id + 이어쓰기 토큰 id 를 따로 인코딩해 이음 — 공통 §A8, OLMES 꼴). 가장 큰 것이 고른 답(같으면 앞 자리). **순환**(config `bench.mcq_position = balanced_cyclic` 의 채점 몫): 보기 수 k 만큼 보기를 한 칸씩 돌린 k 번(r = 0…k−1, r = 0 은 suite 의 배치 그대로)을 모두 채점 — 문항 점수 = 맞힌 순환 비율(주 지표 `accuracy`), 모든 순환에서 맞힘 = `accuracy_strict`. results 한 줄 = (문항, 순환), `repeat = r`.
4. **정답 BPB**: 이어쓰기 `" " + 정답 문자열` 의 음의 로그 확률 합 ÷ (ln 2 × 이어쓰기 UTF-8 바이트 수). 문항마다 한 줄(`repeat = 0`, `reward` = BPB, `metadata.metric = "bpb"`).
5. **집계**: 과제별·**노출 표지별**(eval_suite `exposure.source_text` — `in_training` = 원천 지식 습득, `held_out` = 보지 않은 사건, `external` — D2-0125 ⑤, pbench.md §4.2)·전체 평균, 부트스트랩 95% CI(문항 단위 재표집, 반복 `bootstrap_n` = config `eval.bootstrap_n`, 시드 `ci_seed` — 결과에 기록). 우연 수준 `eval.chance` = 문항마다 1/k 의 평균.
6. **봉인**: suite tier ∈ {final_aux, final_heldout}(옛 이름 gate_once — D2-0428) 이면 실행 전 `access.verify(output_dir, env PMODEL_SEALED_TOKEN, tier, suite_content_id)`(`_vendor/access.py` 사본 — spine.md §5.7) — 실패하면 `sealed_access_denied`(human, 끝 코드 2, manifest 없음). `--precheck-only` 에서는 verify 를 부르지 않고 「봉인 확인은 실제 실행 때」 알림. easy·main 의 조회 횟수는 spine 이 장부에 셈(도구 몫 아님).
7. **결정 조건**(공통 §A6) — 순전파만이라도 같은 조건을 켬(배치 크기 고정 — 도구 상수 `BATCH_V1` 와 순서 = 문항 id 순) — **2026-11-11 엔진 줄 계획(D2-0435, 커밋 58f25ff)**: 같은 프롬프트(토큰 열)의 한 토큰 이어쓰기는 한 줄로 합쳐 마지막 위치 분포에서 읽고, 여러 토큰 이어쓰기(easy)는 요청마다 전체 줄. 줄을 (줄 길이, 첫 요청 번호)로 정렬해 `BATCH_V1` 줄씩 묶고 결과는 요청 순서로 돌려줌. 옛 줄 구성과는 fp32 마지막 자리 비트만 다름(합성 실측 상대 ≤ 1.1e-6, 고른 답 불변) — harness_version 은 eval-2 유지.
8. **길이 초과**: 렌더한 프롬프트 + 이어쓰기의 토큰 수가 모델 config 의 `max_position_embeddings` 를 넘는 문항은 **자르지 않고 채점하지 않음** — `bundle.json.dropped_items[{item_id, reason: "prompt_too_long"}]`·`eval.ledger.dropped.prompt_too_long` 에 셈(types `results.items_match_suite` 는 그만큼 뺀 집합과 대조, D2-0189 ⑲). 과제의 몇 % 가 빠지는지가 보고에 그대로 보임.
9. **결과 꼴**(types `eval_results`): `{problem_idx, repeat, reward, item_id, native_id(= 원천 문항 id 가 있으면 그것, 없으면 item_id), task, prompt, prompt_hash, chat_line: null, gen_config: {temperature: null, top_p: null, max_tokens: 0, seed: ci_seed}, condition: {mode: "closed"}, model_output: [{continuation, sum_logits, num_tokens, is_greedy}], expected_answer, extracted_answer, scoring_details: {judge: null, rotation: r}, metadata: {category: task, metric}}`. `bundle.json = {derivation_key, eval_suite_content_id, model_content_id, harness_version: "eval-2"(D2-0428 — 옛 `eval-1`), render: {id: "render-1"|"render-2"}(이 묶음의 렌더 — main = render-1, easy = render-2; §14.1 이 같은 칸에 채팅 틀 정보를 더함), seeds: [ci_seed], scores{<task>: {n, accuracy, accuracy_strict, ci_low, ci_high} | {n, bpb, ci_low, ci_high}}, chance}`. `eval_trace.jsonl` = `{_type: "meta", derivation_key}` 다음 문항마다 `{item_id, done: true}`(판 1 은 재개에 쓰지 않음 — 뒤로).

## 4. 파라미터(계약 판 1)

`pmodel_eval.params:EvalParams`.

| 이름 | 꼴 | 필수·기본 | 출처 | 뜻 |
|---|---|---|---|---|
| `suite` | `{ref, content_id, path}` | 필수 | spine | |
| `model` · `model_native` | `{ref, content_id, path}` \| null | null | spine | 정확히 하나 |
| `engine` | enum `hf`·`vllm` | `hf` | 도구 기본값 | 구현 값 `hf` |
| `scoring` | `[enum letter_likelihood·generate_parse]` | `["letter_likelihood"]` | 도구 기본값 | 구현 값 `letter_likelihood`. config `bench.mcq_scoring.measure`(둘 다)는 `generate_parse` 가 구현되는 판에서 레시피가 잇음 — 그 전에는 결과·보고에 「채점 형식 하나만(사전 등록 형식 중 우도)」을 적음 |
| `position` | enum `balanced_cyclic`·`random_once`·`pride` | 필수 | config `bench.mcq_position` | 구현 값 `balanced_cyclic`(채점 몫 = 순환) |
| `condition` | enum `closed`·`fewshot`·`rag` | `closed` | 도구 기본값 | 구현 값 `closed`(**다음 판: 레시피가 값을 줄 수 없으므로 `fewshot_k`·`shots` 가 정함 — §16.2**). `rag` 는 사람 결정 D2-0204 로 이 과제에서 쓰지 않음 — 다음 계약 판에서 정답 근거 제공 값을 더할 때 enum 에서 뺌(지금 판은 그대로) |
| `bootstrap_n` | int ≥ 100 | 필수 | config `eval.bootstrap_n` | §3 ⑤ |
| `ci_seed` | int ≥ 0 | 0 | 도구 기본값 | |
| `limit` | int ≥ 1 \| null | null | spine | 문항 id 순 앞 N(공통 §A3) |
| `log_level` | enum | `info` | — | cache_ignore |

## 5. precheck · postcheck

- precheck: 공통 §A5(입력 경계 검사 — eval_suite 의 `access.tier_present` 포함, 체크포인트의 `checkpoint.tokenizer_line_matches`) + `inputs.one_model` · `access.sealed_token`(§3 ⑥) · `tokenizer.probes_match` · `params.implemented` · `env.engine_present` · `env.gpu` · `env.memory_estimate`(추론: 매개변수 × 2바이트 + `max_prompt_tokens × batch × vocab × 4` 를 **장치의 실제 메모리**(`torch.cuda.get_device_properties`)와 견줌 — eval 은 config `compute.gpu_memory_gb` 를 파라미터로 받지 않음, D2-0189 ⑱ — D2-0429 도 같은 이유로 「이 서버 평가 장비」를 config 에 따로 선언하지 않음: 학습 장비 값만 `compute` 에 있고 인프라를 바꾸면 그 키를 고침, `docs/tools/cpt.md` §14.1) · `rights.evaluate_allowed`.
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
| EV-03 | **봉인**: fixture 로 만든 final_aux suite(옛 gate_once) → 토큰 없이 `sealed_access_denied`(manifest 없음), 쓴 토큰 재사용도 거부(VL-08) | `PMODEL_EVAL_BREAK=skip_access` → 결과가 생겨 시험이 잡음 |
| EV-04 | `model`·`model_native` 둘 다 / 둘 다 없음 → `inputs.one_model` 거부 | — |
| EV-05 | (gpu) 같은 기계에서 두 번 → content_id 같음(VL-07) | `PMODEL_EVAL_BREAK=nondeterministic` → 다름을 잡음 |
| EV-06 | evaluate = deny 인 suite → `rights_action_denied` | — |
| EV-07 | baseline(ckpt 산출)과 track(cpt 산출)의 bundle 이 같은 suite content_id·같은 문항 집합(VL-12) | — |
| EV-08 | workspace 환경에서 entry·checks·params import 됨, 실행 → `engine_missing` | — |
| EV-09 | **고정 몫 외삽(§13)**: 표본 실행의 `eval.extrapolated_full` 에 `fixed_seconds`·`fixed_rss_mb`, `wall_seconds = fixed + (표본 − fixed) × ratio`, 표본 시간보다 작지 않음. 가짜 엔진(EV-02)의 적재에 지연을 두면 `fixed_seconds` ≥ 그 지연 | 고정 몫을 비율에 곱하는 판 1 셈 대역 → 지연이 비율만큼 곱해져 기대보다 훨씬 크게 나와 잡힘 |
| EV-10 | **고정 끝 표지**: 고정 구간은 `S.score` 호출 **직전**에서 끝남 — 채점 쪽에 지연을 두면(가짜 엔진의 `score` 대역) `fixed_seconds` 에 안 들어가고 비율을 곱함 | 고정 끝을 `S.score` 뒤(집계 뒤)로 잡은 구현 → 채점 지연이 고정에 들어가 잡힘 |
| EV-11 | **문항 읽기는 고정이 아님(입력이 표본일 때)**: suite 가 표본 산출물이면 문항 읽기·거름 시간이 `fixed_seconds` 에서 빠지고 `inherited = true`, `basis.by` = 상류 `by`. suite 가 표본이 아니면(스스로 `limit`) 문항 읽기는 고정에 듦 | 문항 읽기를 늘 고정으로 넣은 구현 → 읽기에 둔 지연이 `fixed_seconds` 에 들어가 잡힘 |
| EV-12 | **정체성 불변**: 측정(시간·메모리)만 다르면 `content_id` 가 같음(소스가 달라 `derivation_key` 가 바뀌면 본문에 실린 키 때문에 달라짐 — §13 판 올림 문단), `contract_version = 1`(D2-0428 뒤에도 그대로 — §15 ③) | 산출물에 측정 값을 넣은 구현 → content_id 가 갈라져 잡힘 |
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
- **설계 범위 안의 결정**: ① 순환 r 의 j 번째 자리 = 원래 보기 (j − r) mod k(정답 c → (c + r) mod k) ② ~~easy(BPB)도 같은 render-1 프롬프트(보기 포함) 뒤 `" " + 정답 문자열`~~ → **개정(D2-0428 ②, 사람 결정 — Q2-150 닫힘): easy 는 보기 목록 없는 `render-2`(`질문: {question}\n답:`) 뒤 `" " + 정답 문자열`**(이유·compat §15; 옛 결정은 보기 형식을 따르는 정도가 BPB 에 섞여 형식을 잘 따르는 모델일수록 정답 문장 확률이 깎이는 것이 관찰되어 — open.md Q2-150, D2-0423) ③ 과제 BPB = 문항 BPB 평균 ④ 부트스트랩 = `random.Random(f"{ci_seed}:{과제}")`·`choices` 재표집·백분위(⌊0.025·(B−1)⌋, round(0.975·(B−1))) — 전체 `:__all__`, 노출 표지별 `:<과제>:<표지>` ⑤ 노출 표지별 점수는 `eval.by_task.<과제>.by_exposure`(bundle.scores 는 과제만 — `results.bundle` 수지가 과제 키로 셈) ⑥ 모델은 fp32 로 적재, 배치 BATCH_V1 = 8 오른쪽 채움(줄 구성은 §3 ⑦ — D2-0435) ⑦ `env.memory_estimate` 의 상한은 장치 실제 용량(eval 파라미터에 gpu_memory_gb 가 없음 — 계약 질문으로 올림) ⑧ `PMODEL_EVAL_BREAK=nondeterministic` 은 결정 조건을 끄고 산출물에 시각 파일을 넣음(순전파는 결정 조건 없이도 같은 값이 나와 그것만으로는 음성 대조가 서지 않음 — stub 선례) ⑩ `PMODEL_EVAL_BREAK` 실행(봉인 건너뜀·결정 조건 끔)은 캐시 포인터를 쓰지 않고 캐시를 재사용하지도 않음 ⑨ 프롬프트가 모델 max_position 을 넘어도 자르지 않음(판 1 문항은 짧음 — 계약 질문).
- **실측 ㉠(2026-10-23, A100 한 장, 합성 4지 6문항·easy 4문항)**: 무작위 초기화 init 과 cpt final 모두 main 정확도 0.25 = 우연 수준 0.25(엄격 순환 0) — 편향 모델이 한 문항 안에서 같은 자리를 고르면 순환 평균은 정확히 1/k, easy BPB 5.27, 결과 줄 24·4, 최대 GPU 1,668 MiB, 약 8초. 다른 출력 루트 두 번 → content_id 같음, 봉인 gate_once(옛 이름 — 지금 final_aux)를 토큰 없이 → `sealed_access_denied`(끝 코드 2, 산출물 없음), `skip_access` → 결과가 생김(음성 대조). **주의**: train-hf 에 zstandard 가 없어 `.jsonl.zst` 읽기만 미리 푼 사본으로 바꾼 시험 대역(scratch)으로 돌림.
- **v1 에서 가져온 것/버린 것**(`dsm/tools/harness/likelihood.py`·`perplexity.py`): 가져옴 — 동점이면 첫 후보, 보기 본문이 아니라 표기(문자) 우도, 문항별 기록(로그 확률까지), 부트스트랩 CI, BPB 분모 = UTF-8 바이트. 버림 — 후보 토큰 길이 불균일·절단을 「위반」으로 빼는 규칙(판 1 계약은 이어쓰기를 따로 인코딩하고 자르지 않음), 데이터에서 유도한 CI 시드(계약은 `ci_seed` 파라미터), 프롬프트 최적화·모델별 다른 틀.
- **2회차(2026-10-23, D2-0189 ⑬⑱⑲·D2-0191 ③)**: 시험 손잡이 `PMODEL_EVAL_ENGINE=fake`(`engines/fake.py` — 이어쓰기 토큰 로그 확률 = −1 − 9·u, u = sha256(canonical(앞 id 전부 + [토큰])) 앞 8바이트 ÷ 2⁶⁴, torch 없이 workspace 환경에서 cli 전 경로가 돎 — 가중치 이름·모양 대조와 GPU·메모리 검사만 건너뜀)·`PMODEL_EVAL_BREAK`, 둘 다 `knobs.py` 한 자리에서 읽고 켜지면 `eval.test_knobs`·캐시 포인터 안 씀; 길이 초과 = 순환·이어쓰기 가운데 하나라도 (프롬프트 + 이어쓰기 토큰) > `max_position_embeddings` 면 문항째 뺌 → `bundle.dropped_items[{item_id, reason: prompt_too_long}]`·`eval.ledger.dropped.prompt_too_long`(ledger out = 채점한 문항), `results.items_match_suite` = 묶음 − dropped; postcheck `eval.ledger_closure`(보존식 + dropped.prompt_too_long = dropped_items 수); `input_is_sample` 은 `--limit`. `tools/eval/README.md`.
- **3회차(2026-10-23, D2-0194 ③④⑤⑦)**: recovery 문안 — `sealed_access_denied` = §A5 문안, `engine_missing` = §A2.1 문안, `param_value_not_implemented` = §A5 꼴. 외삽 = `{basis{by: 문항, ratio = 묶음 문항 ÷ 표본 문항, inherited}, wall_seconds = 표본 시간 × ratio, peak_rss_mb(표본 peak), memory_rule: streaming, base_rss_mb}`, 비율 1 이고 입력이 표본이면 상류 비율 이어받음(없으면 null + `eval.sample.no_extrapolation`). 장부 `unit` = 「문항」. `--precheck-only` 실패 → `<run_dir>/precheck.json`.
- **EV-fix 회차(2026-11-30, D2-0831 — 사후 검사식 정정, 계약 판 그대로)**: `results.bundle` 의 기대 줄 수를 「`scores.n` × 과제에서 관측된 순환 번호 합집합 크기」에서 **「평가 묶음 − `dropped_items` 의 문항마다 기대 순환 수(main = 그 문항의 보기 수 k, easy = 1)의 합」**으로 고침(`checks.bundle_rows_problems`). 옛 식은 한 과제 안에서 보기 수가 섞이면(감시 kmmlu_pro 4·5지, mmlu_pro 3~10지) 최대 보기 수를 모든 문항에 곱해 과대계상했고 — 계약 문안(§3 ③ 「보기 수 k 만큼」·§12 ①)은 이미 문항별 k — 기준점 run 두 건이 8,050 ≠ 8,012 · 17,750 ≠ 16,821 로 manifest 없이 끝났음(진단 `work/gemma-repro/ev-diag/REPORT.md`). 과제별로 기대·실제를 대조하고 오류 문구에 과제별 「기대 a·실제 b」(최대 셋)를 적음. 입력 묶음이 없는 호출(시험용 — postcheck 는 늘 묶음을 읽음)은 결과 줄의 보기 수(`model_output` 길이)로 세고 과제별 결과 문항 수 = `scores.n` 을 봄. 문항 집합(`results.items_match_suite`)·문항마다 순환 번호(`eval.rotations_complete`)는 그대로 따로 봄. 생성 채점(`genflow`, 문항당 한 줄)은 손대지 않음. **재검 ㉠**: 실패 두 run 은 부분 산출이 남지 않아(실패 시 `_tmp-` 가 지워짐) 같은 승인 감시 묶음(`watch-suite-kmmlu-pro/011c4e8667b3`·`watch-suite-mmlu-pro/f486f3eecb75`)을 가짜 채점기로 `scoring.score` 해 결과를 다시 만듦 — 8,012·16,821 줄, 새 식 통과(옛 식 8,050·17,750 재현). 통과했던 두 run(`…-kmmlu-redux…/dd4acb5f51de` 10,296 줄 · `…-haerae…/821627fbd67a` 7,065 줄)은 `checks.postcheck` 전체 통과(읽기만 — 전후 파일 해시 12개 같음). 음성 대조(네 묶음 모두): 줄 하나 뺌 · 가장 드문 보기 수 문항(4지·3지·4지·5지) 하나의 순환 하나 뺌 → `results.bundle` 이 잡음. 자기 시험 `test_eval.py::test_results_bundle_mixed_k_*` 2건(4·3·5·3지가 섞인 과제 + 다른 과제, main·easy·dropped·입력 없는 경로) — 옛 식으로 되돌린 사본에서 둘 다 실패. 재검 스크립트 `work/gemma-repro/tmp/EV-fix/recheck.py`(git 제외). **낡음(전 = 주 작업 트리, 후 = 이 작업 트리 + 같은 output, 단계별 `pmodel status --stage`)**: `[compat]` 의 commands(evaluate·forms·formcheck·watchsuite·trainblock)가 덮어 `ev_gemma_lora_lr` 의 끝난 두 run(결정 대기)·`baseline_*`·`a0m_gen_watch_*`·`watch_suite`·`eval_trainblock` 은 그대로, 실패 두 run 은 「실행 가능」. 덮지 않는 명령 probe 의 `forgetting_probe_gemma` base run 이 「낡음: 코드 판 변경」이 됨(eval 소스가 바뀌면 늘 생기는 결과 — probe 를 호환 선언에 더하는 것은 D2-0523 선례대로 사람 결정이라 이 회차는 건드리지 않음). `eval_item_forms` 가 작업 트리에서 낡아 보이는 것은 고치기 전 코드로도 같아 이 변경과 무관.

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

## 14. 다음 계약 판(contract_version 2) 안건 — 등록부 렌더·지표·채점 원칙·통계 (사람 결정 D2-0383 ② · D2-0384, 계약 문안만 — 구현 없음)

> 근거: `docs/research/2026-11-06_p3-design-direction.md`(종합 §1 설계 방향 1~10 — D2-0384 로 채택)와 두 원 조사(`…_p3-eval-harness-baseline-screen.md` B, `…_p3-holdout-contamination-stats.md` A). 판 1(§1~§12)·§13 행동은 구현 회차 전까지 그대로이고, 겹치는 곳은 이 절이 이깁니다. **판 올림**: 결과 꼴(`chat_line` 채움·`harness_version`·새 measures)이 바뀌므로 `contract_version` 2 — 구현 회차에 tool.toml·types.toml(`eval_results`)·시험을 한 커밋으로.

### 14.1 렌더는 모델 등록부 선언에서 읽음(D2-0383 ② · 설계 방향 7)

- **원칙**: 렌더(채팅 틀을 쓸지·생각 모드를 어떻게 끌지)는 **모델 등록부의 선언**(config `base_model.models.<이름>` 의 `chat_template`·`thinking` — ckpt 가 checkpoint.json 에 실어 넘김, ckpt.md §12.1)에서 읽습니다. eval 코드는 모델 계열(qwen·gemma 등) 이름으로 분기하지 않습니다.
- **`chat_template` 의 뜻**: 그 체크포인트를 어떤 렌더로 재는지(모델 성격이 아님). base 모델과 cpt 체크포인트는 none, 공식 지시 모델은 from_tokenizer, **sft 가 낸 체크포인트는 sft 가 from_tokenizer 로 바꿔 실음**(ckpt.md §12.1 예외 — 나머지 선언은 이어받음).
- **`render-1`**(main, `chat_template = none` — base 모델·학습 중 체크포인트): 판 1 §3 ② 그대로(`질문 … 답:` 뒤 `" " + 문자`). **`render-2`**(easy, `chat_template = none`): D2-0428 ② — `질문: … 답:` 뒤 `" " + 정답 문자열`(보기 목록 없음, §3 ②). 렌더 번호는 프롬프트 모양마다 하나라 아래 채팅 틀 렌더의 이름은 `render-3`(옛 문안의 `render-2`).
- **easy 의 채팅 틀 렌더는 정하지 않음**(지시 모델·SFT 뒤 모델에 easy 가 필요해질 때 `render-4` 로 — 지금 easy 는 `chat_template = none` 의 `render-2` 만). **`render-3`**(main 의 `chat_template = from_tokenizer` — 지시 모델·SFT 뒤 모델): 체크포인트의 토크나이저 파일 안 틀로 `사용자 턴(지시 + 질문 + 보기) + 도움말 머리(+ 생각 끔 표지)` 를 프롬프트로 만들고, 이어쓰기 = 보기 문자(**앞 공백 없음**). few-shot 은 여러 턴으로. 같은 모델 안 비교(B1 − B0)는 같은 렌더만 씁니다.
- **생각 끄기**: 등록부 `thinking.off_method` 대로 — `template_kwarg` 면 틀 렌더 인자 `off_value` 에 거짓을 넣음(끔 값은 거짓으로 고정), `system_prompt` 면 `off_value` 표지를 시스템 턴에 둠, `none` 이면(생각 모드 없는 모델) 아무것도 하지 않음. **기준점은 모두 끔**(D2-0384 B1 · config `base_model.thinking_mode`). `thinking.default = on` 인데 `off_method = none`(끌 수 없음)이면 그 행을 **이유와 함께 거부** — 오류 `thinking_cannot_be_disabled`(human, 2; recovery 재료: 「`<이름>` 은 생각 모드가 기본으로 켜져 있고 끄는 법이 선언되지 않았습니다. 모델 카드에서 끄는 법을 찾아 `thinking.off_method`·`off_value` 를 적거나, 이 행을 `baseline.matrix` 에서 뺍니다」). 생각이 켜진 결과를 꺼진 행과 섞지 않음.
- **선언이 빠지면**: 먼저 ckpt import 가 거부함(ckpt.md §12.1 `model.declared_for_use` — 학습 전에 걸리게). eval 의 precheck `model.render_declared` 는 **안전망**(옛 체크포인트 등) — 실패하면 같은 오류 `model_declaration_missing`(human, 끝 코드 2). recovery 재료: 「`<이름>` 의 등록부 선언에서 빈 항목: `<항목 목록>`. config `base_model.models.<이름>` 에 적고 ckpt import 부터 다시 — 학습한 체크포인트라면 선언을 실은 init 으로 다시 학습해야 하므로 조율자에게 먼저 알립니다」. 기준점 행렬(config `baseline.matrix`)의 한 행이 이 이유로 거부돼도 다른 행은 돎(행 = 따로 실행).
- **결과에 남김**(재현 목록 — 조사 B §1.3 ②): results `chat_line` = 틀 문자열 해시와 출처(토크나이저 판) · `bundle.json.render = {id: render-1 | render-2 | render-3, chat_template_sha256, thinking: {method, value}}` · few-shot 문항 id 와 순서 · 디코딩 · 추출 규칙 판 · 엔진·판.

### 14.2 디코딩(D2-0384 B2)

- 생성형은 **탐욕 1회**. 표집이 꼭 필요한 과제(과제 카드에 `decoding = sampling` 표시 — 표시는 pbench 가 문항 묶음에 실음)만 config `eval.generation_seeds` 개 시드.
- 생성형 결과의 결정성은 「같은 기계·같은 배치 크기」에서만 주장하고 measures 에 그 조건을 적음(vLLM 배치 비결정성 — 조사 B §1.3 ①).

### 14.3 채점 원칙(설계 방향 8 · D2-0384 B6)

- **채점은 전부 규칙** — LLM 심사·`judge-repro`(심사 재현 일치율) 항목을 계약에서 **뺍니다**. results `scoring_details.judge` 는 늘 null(nel 상위호환 자리만 남김). config `eval.judge_family_exclude`·`judge_votes` 는 「쓰지 않음」 표시(다음 정리 때 삭제 — 지금 읽는 도구 없음).
- **KCL 은 다지선다만** 채점(서술형은 루브릭 LLM 판정이라 우리가 채점할 수 없음 — 보관만). pbench 외부 갈래가 `kind = choice` 만 받으므로(pbench.md §4.1) 서술형은 문항 묶음에 들어오지 않음.
- **생성형 답 추출**: 규칙 목록(한국어 답 꼴 — 「정답은 ③」·「3번」·「(다)」·「㉢」·영문자)을 판으로 고정(`extract-1`), 맨 끝 「정답」 문장 우선 → 없으면 첫 단독 보기 표기, 둘 이상이면 오답(추출 실패와 구분해 기록), 생각 구간은 지운 뒤 추출. 과제마다 measures 에 **추출 실패율·기권률·잘림 비율**. 기준점 실행 뒤 모델별 표본을 사람이 확인(표본 크기는 1차 사전 등록에서 — 사람 시간 예산 config `holdout.human_time_budget_person_days` 안).

### 14.4 지표(설계 방향 6·9 · D2-0384 B5)

- **정답 BPB 를 main 과제에도 함께 기록**(연속 지표). 작은 규모 판단 — 대리 모델·학습 초기 체크포인트·후보 선별(screen)·학습 곡선 추세 — 의 **주 지표 = 정답 BPB**. 판정 시험(gate)의 형식은 그대로(바꾸지 않음 — D2-0420: 판정 시험은 빠졌고 이 형식은 결과 보고의 채점 형식).
- **망각은 지식으로**: CPT·학습 곡선 체크포인트의 망각은 **우도 형식**(보기 문자 우도 + 정답 BPB)으로 재고, 생성형 망각은 SFT 뒤 모델에서만. 외부 벤치 점수는 저자 공개 점수와 **비교 불가**라고 보고에 적음(프로토콜이 다름). 제작사 카드 점수는 기준점 표에 옮기지 않음.
- **문항 신호 대 잡음비**: 「기준점 행렬 간 퍼짐 ÷ 문항 부트스트랩 표준오차」를 외부 벤치·하위 과목·main 과제마다 **보고만**(판정 묶음 구성 변경에 쓰지 않음 — B5). 체크포인트 잡음 신호 대 잡음비는 학습 곡선 지점이 생기는 P7.5 로. 이름을 「문항 SNR」·「체크포인트 SNR」로 나눔(선행 연구의 정의와 다름).
- **작은 표본 점수**(기출 과목별 하위 점수·감사 100·회차별)는 Wilson·베타 사후 구간(설계 방향 5) — 부트스트랩·정규 근사 구간을 쓰지 않음.

### 14.5 통계(D2-0384 A2·A6)

- **주 검정 = 묶음 bootstrap** — 묶음 = pbench 가 분할에 쓴 **연결 성분**(eval_suite 문항의 `group_id` — 분할과 같은 정의). 문항을 묶음째 재표집. **McNemar mid-p 는 민감도**(문항 독립을 가정하므로). 두 결과가 갈리면 주 검정을 따르고 둘 다 보고.
- ~~**「악화」 규칙 유지**~~(D2-0420: 판정이 없어져 「악화」 판정·오경보율 등록은 쓰지 않음 — 과제별 구간은 결과 보고에 그대로 적음, 옛 서술: 어느 과제든 구간 상한 < 0 — config `stop_rule.g1_any_task_negative`) + 효과가 모두 0 일 때의 오경보율을 **1차 사전 등록 문서에 숫자로**(값은 D2-0384 A2 행 — 여기 옮기지 않음). 감사 강등 규칙의 작동특성도 같은 문서에(A3 — pbench.md §18.5).
- (D2-0420: 판정 순서·작동특성은 빠짐 — 등록 검정 코드의 결과 보고용 재정의는 verdict 계약 회차) 판정 순서·작동특성 재계산은 등록 검정 코드(계획 P3 「고정 전 측정」의 T-12)가 갖춤 — eval 은 문항 단위 결과와 묶음 id 를 내는 쪽.

### 14.6 오염·시점 열과 후보 관문 지원(D2-0384 A4·A5·B4)

- **오염 탐침**(`contam_canary` — 완성 시험·Min-K%)은 **참고 열**: 결과·보고에 함께 싣되 판정·가중·제외에 쓰지 않음. 「탐침 양성 제외」 민감도의 **「양성」 = 학습 자료 겹침 대조 적중 + 모델 공개일 이전 문항**(겹침 적중은 pbench 의 대조 결과, 공개일은 체크포인트의 `released` 선언).
- **시점 분리 = 문항 시점 > 공개일**(체크포인트의 `released`). 모델 하나의 결과 열은 그 모델의 공개일로 가르고, **모델끼리 비교하는 표(기준점 행렬·B1 − B0)는 비교하는 행들의 공개일 가운데 가장 늦은 날** 이후 문항으로 공통 집합을 만듦(D2-0040 의 「비교 행의 max」 규칙 그대로 — D2-0384 A4 는 기준점을 컷오프에서 공개일로 바꿨을 뿐). 「전체 / 시점 분리 / 양성 제외」 세 열(가중은 그대로 — D2-0128 ③). 공통 집합은 보고 단계가 비교 행 목록으로 정하고 eval 은 문항별 결과와 문항 시점을 냄.
- **`released` 가 빈 경우**: 학습 후보·기준점 용도에서는 ckpt import 가 먼저 거부(ckpt.md §12.1 — 등록부 머리 주석의 용도별 필수). eval 의 안전망 precheck 는 렌더 선언(chat_template·thinking)만 거부하고, `released` 가 빈 체크포인트(배선용 tiny 등)는 시점 분리·양성 제외 열을 null(재지 않음)로 두고 measures 에 사유.
- **후보 관문 뒤 순위 재료**(screen — ckpt.md §12.2): main 우도 정확도(base 는 고정 few-shot) · 정답 BPB · 도메인 원문 BPB(정제 결과의 보존 표본) · 일반 능력 여유(망각 묶음의 기준점 점수). 짧은 CPT 탐침 없음. 순위 안정성(상위 집합에 드는 비율)을 묶음 bootstrap 으로 함께 보고.

### 14.7 구현 항목(구현 회차 — tool-builder · test-engineer 몫, 지금 하지 않음)

0. types.toml `chat_line` 의 kwargs 닫힌 키(지금 한 계열의 인자 이름)를 등록부 `thinking` 선언에서 온 키로 일반화 — ckpt.md §12.3 ② 와 같은 회차.
1. `render-3`(옛 문안 이름 render-2)·생각 끄기(등록부 선언 읽기)·`model.render_declared` precheck(안전망)·`model_declaration_missing`·`thinking_cannot_be_disabled` 오류.
2. 생성 엔진(vLLM)·탐욕 1회/표집 과제 시드·추출 규칙 `extract-1`·추출 실패율·기권률·잘림 measures.
3. main 에도 정답 BPB 기록 · 문항 SNR · Wilson·베타 구간 · 묶음 bootstrap(`group_id`)·McNemar mid-p 민감도.
4. 참고 열 `contam_canary` · 시점 분리·양성 제외 열(체크포인트 `released`·pbench 겹침 대조 결과 읽기).
5. `scoring_details.judge` null 고정 확인(postcheck) · `judge-repro` 를 뒤로 목록에서 지움.
6. 시험(EV 판 2): 가짜 틀 두 꼴(`template_kwarg`·`system_prompt`)로 같은 문항 렌더가 선언대로 갈림 · 선언 빠짐 → `model_declaration_missing` · 끌 수 없는 생각 모드 → 그 행 거부 · 도구 소스에 계열 이름 분기 없음 · 묶음 bootstrap 음성 대조(묶음을 무시한 재표집 대역 → 구간이 좁아져 잡힘).

### 14.8 과제 목록과 평가 문항 출처(사람 지시 D2-0385 ①②)

- **경찰시험 기출은 평가 시험에 포함**(D2-0385 ① — 지금 설계를 유지·명확히): **[D2-0420: 판정 과제가 아니라 「채점형 과제 목록」으로 읽음 — 기출 gate 분은 최종 보조 후보, 채점형 2과제는 D2-0427 로 최종 보조 후보 봉인 유지]** 판정 과제 목록의 정본은 config `stop_rule.g1_tasks`(기출 `polqa` + 지문 없는 사람 저작 채점형 2과제)와 `g1_aux_tasks`(판정 밖 보조). 기출은 tier final_aux(옛 gate_once — ~~판정 몫~~ D2-0420·D2-0428: 최종 보조 묶음, 묶음·보고 규칙 pbench.md §18.13)·final_heldout(최종 보존 몫 — config `holdout.polqa_split`)·main(tune 몫)에 들어가고, **과목별 하위 점수**(config `holdout.polqa_subject_subscores` — 원천이 적어 둔 과목 필드로)를 함께 냄. 과목별 점수는 작은 표본이라 Wilson·베타 구간(§14.4). 기출 렌더는 줄기 + 보기(보기 문자 우도 — 판정 형식 그대로), 2026 시행분 문항 원문은 결과 보고·로그 요약·논문 어디에도 싣지 않음(results 의 prompt 는 봉인 산출물 안에만).
- **평가 문항 자동 생성은 상당한 주의 대상**(D2-0385 ②): 치안 분야 벤치마크를 모델로 자동 생성하는 일은 별도 과제에서 몇 달째 목표 품질에 이르지 못하고 있음. eval 은 **사람 저작 문항(기출 등)을 정본**으로 재고, 모델이 만든 문항(provenance 등급이 human 이 아닌 문항 — pbench.md §18.10)은 판정·주 결과·사전 등록에 넣지 않음 — main 에 보조로 들어와도(모델 초안 + 전문가 검토, D2-0091 ①) 따로 집계하고 보고 표에 「모델 초안 문항 — 판정 밖」 표시. 구현 항목: precheck `suite.no_generated_in_gate`(final_aux·final_heldout 묶음에 생성 문항이 있으면 거부, 오류 `generated_items_in_gate` human 2 — recovery 재료: 「판정용 묶음에 모델이 만든 문항이 섞였습니다. pbench 의 묶음 구성을 확인합니다 — 판정은 사람 저작 문항만」).

### 14.9 참고 — v1 하네스에서 나중에 쓸 것 / 쓰지 않을 것, 판정 통계와의 접점(D2-0389 ① · D2-0390, 2026-11-06)

> 평가 프로그램의 구체화는 별도 과제(치안 분야 벤치 자동 생성) 진행을 보고 뒤로(D2-0389 ①) — 이 절은 **목록만**이고 계약이 아닙니다. 근거 `docs/research/2026-11-06_p3-v1-reuse-audit.md` §5·0.1 #10. v1 은 읽기만(import·실행 금지), 쓸 때는 복사·정리.

**나중에 쓸 것(그 회차가 대조·이식 재료로)**

| v1 위치 | 쓸 만한 점 | 주의 |
|---|---|---|
| `dsm/tools/harness/likelihood.py` | 보기 **문자** 우도 argmax(본문 우도는 부정형 발문에서 체계적으로 반대 — 머리말) · 동점은 첫 후보 · 후보 토큰 길이를 프롬프트에 이어 붙인 뒤 잼(:129-141) · 잘림·길이 불균일은 점수가 아니라 위반 · 예측 분포 기록 | v2 `scoring.py` 에 대부분 있음 — 대조용 |
| `dsm/tools/harness/generation.py:176-215` `extract_answer` | 생성형 답 추출 순서(표식 뒤 → 「정답은 X」 → 단독 보기 → 마지막 줄 → 보기 본문 일치), 생각 구간 지움, 본문 속 숫자 줍지 않음 | §14.3 `extract-1` 의 출발 재료 — 한국어 꼴(③·(다)·㉢)과 「둘 이상이면 오답」을 더함 |
| `dsm/tools/harness/generative_mcq.py` | 보기 순환 × 프롬프트 변형, 보기 밖 응답은 분모에서 빼고 비율 보고, KoBBQ 지표 | 서빙 끝점 의존 → 오프라인 엔진으로 |
| `dsm/tools/harness/perplexity.py` | 채널별 BPB 병기 | — |
| `dsm/tools/harness/selfcheck.py` | 모델 없이 도는 종단 시험(동점·잘림·불균일·알려진 정답률에서 구간) | EV 시험 음성 대조 아이디어 |
| `dsm/tools/harness/ifeval_ko/` | allganize/IFEval-Ko @54199e3 의 Apache-2.0 이식본(규칙 채점) | koifeval 채점에 쓸 때 원 저작권 머리말 유지 |
| `dsm/pipeline/stages/s04_evalset/run.py:557-700` `unit_fewshot` | few-shot 을 (시드 × 과목)마다 동결, 같은 발문 묶음의 예시 제외 | base 고정 few-shot(§14.6) 재료 |
| `dsm/pipeline/stages/s04_evalset/run.py:1454-1522` `body_ratio`·`ppl_exclude_rules` | 보존 PPL 문서를 한글 비율로 거름 | 도메인 BPB 표본 고르기 참고 |
| `dsm/tools/harness/model.py:170-211` | BOS 접두 = 빈 문자열 인코딩, 접두·첫 토큰 점수 제외 | 이미 ckpt.md §13.3 에 계약으로 — eval 은 같은 규칙(계열 분기 `:160` 은 버림) |

**쓰지 않음**: `rubric_judge.py`(LLM 심사 — §14.3 채점은 전부 규칙) · `agent_episode.py`(에이전트) · `proxy_sft.py`(등록만) · `generation.py` 의 OpenAI 호환·Vertex 클라이언트(네트워크·외부 API, 같은 파일 `_cred_from_bashrc` 는 셸 설정에서 자격 증명을 읽음 — 옮기지 않음) · `s04_evalset/run.py:2550-2710` `unit_frontier`(프론티어 외부 API — v2 는 선택 보고 단계뿐).

**판정 통계와의 접점(`docs/tools/verdict.md`)**: ① eval 다음 판은 판정 몫·학습 곡선 지점의 **문항 단위 점수 기록**(`{item_id, task, group_id, subject, stem_polarity, correct, seed, model_role}` — 문항 글 없음)을 따로 내야 판정 도구가 봉인 문항 글 없이 판정함(verdict.md §6) ② 지금 `scoring.py` `bootstrap_ci` 의 구간 색인(`int(0.025(n−1))`·`int(round(0.975(n−1)))`)은 n = 10,000 에서 양 꼬리 수가 249·250 으로 갈림(㉠ 2026-11-06 코드 읽기) — 다음 판에 판정 통계 라이브러리 사본(`ci-1`·`cb-1`·`wl-1`)으로 바꿈(§14.5·§14.7 ③ 의 구현 자리, 시험 VD-01 과 같은 대칭 시험) ③ §14.5 의 「판정 순서·작동특성 재계산은 등록 검정 코드가 갖춤」의 그 코드가 verdict 입니다(자리는 사람 결정 — verdict.md §10 ①).

## 15. D2-0428 ② — easy(정답 BPB)의 렌더를 보기 목록 없는 `render-2` 로(사람 결정 2026-11-11, 계약 문안만 — 구현은 다음 회차)

> 근거: 열린 결정 Q2-150(닫힘 — 수치·관찰은 `docs/decisions/open.md` 의 그 항목을 직접 확인; 여기 옮기지 않음) · 사람 결정 D2-0428 ②(「추천한 대로 진행해」). 구현 순서: 계약 문안(이 절) → spine 봉인 열기·eval render(구현) → P3 pbench holdout v0.1.

**① 바뀌는 것** — easy 의 프롬프트가 `질문: {question}\n답:`(보기 목록 없음, `render-2`)이고 이어쓰기는 그대로 `" " + 정답 문자열`, BPB 식(§3 ④)·부트스트랩·BOS 접두·길이 초과 판정은 그대로입니다. **main 은 그대로**(`render-1`·보기 문자 우도·순환 — 점수가 바이트까지 같아야 함, 아래 ④ 시험).

**② 왜** — 옛 easy 는 보기 글자가 있는 프롬프트 뒤에서 정답 문장 확률을 쟀기 때문에 「보기 형식을 따라 글자를 내려는 정도」가 정답 문장 확률에 섞였고, 형식을 잘 따르는 모델일수록 BPB 가 나빠질 수 있었습니다(D2-0423 관찰 — 지식 회상만의 척도가 아님). 보기 목록을 빼면 easy 는 「질문만 주고 정답 문장을 얼마나 높게 쳐 주나」(지식 회상)만 잽니다.

**③ 계약 판·정체성·compat** — `contract_version` 은 **1 그대로**: 입력·출력 타입·파라미터·오류·measures 이름이 안 바뀌고, 선례(D2-0418 BOS 접두 — 같은 판 1 안의 고침)와 같은 종류입니다(§14 의 판 올림은 그대로 따로). 바뀌는 칸은 둘: `bundle.json.harness_version` `eval-1` → **`eval-2`**, `bundle.json.render = {id}` 신설(§3 ⑨ — main `render-1`·easy `render-2`; §14.1 이 같은 칸을 넓힘). 그래서:
- **구현 커밋이 소스 지문(`tools/eval/src`)을 바꿔 eval 의 모든 run 이 「낡음」으로 보입니다**(spine 의 일반 규칙 — 계약 판을 안 올려도 같음). main 산출은 다시 돌리면 점수·결과 줄이 같게 재현되어야 하고(derivation_key 가 본문에 실려 content_id 만 새로 정해짐 — §13 판 올림 문단), **언제 다시 돌릴지는 사람이 정합니다**(GPU 시간). 옛 main 산출을 비교에 그대로 쓰는 것을 막지 않지만 낡음 표시는 남습니다.
- **옛 easy 산출은 낡음이 맞고 비교 대상이 아닙니다**: ㉠ 2026-11-11 `output/eval/` 의 easy 계열 이름 다섯 — `smoke-easy.{gemma-4-12b, qwen3-5-9b-base, qwen3-8b-base}` 셋(D2-0428 이 다시 돌리기로 한 것)과 배선용 `baseline-tiny-easy`·`track-tiny-easy` 둘(같은 이유로 낡음 — 다시 돌릴지는 사람, 값싼 배선 실행). **지우거나 철회하지 않고**(불변) 새 판을 같은 이름으로 만들어 별칭을 옮깁니다. 옛 점수(`eval-1`)와 새 점수(`eval-2`)를 한 표·한 비교에 섞지 않습니다 — 보고 쪽 규칙: 같은 `harness_version`·같은 `render.id` 인 행끼리만 한 표(report 계약 몫, 구현 목록).
- **되돌릴 수 있음**: 선언만 바꾸는 변경이 아니라 렌더 모양이라 되돌려도 새 번호(`render-N`)가 되고 옛 번호의 뜻은 안 바뀜 — 같은 번호 재사용 금지.

**④ 구현 항목(다음 회차 — tool-builder eval · test-engineer 몫, 지금 하지 않음)**

| 자리 | 바꿀 곳 |
|---|---|
| `tools/eval/src/pmodel_eval/scoring.py` | easy 렌더 함수(`질문: {question}\n답:` — `RENDER` 상수를 tier 별 둘로: main `render-1`·easy `render-2`)·`HARNESS_VERSION = "eval-2"`·문서 머리 설명 |
| `tools/eval/src/pmodel_eval/cli.py`·`checks.py` | bundle 에 `render: {id}` 를 쓰고 `results.bundle` 요구 키에 더함 |
| `tools/eval/src/pmodel_eval/checks.py` | 새 postcheck `eval.render_matches_tier`(easy 묶음의 모든 `prompt` 가 문항의 질문에서 다시 렌더한 `render-2` 와 같고 보기 줄을 담지 않음, main 은 `render-1` — 문항 글과 대조) + `tool.toml` 의 `[[produces]] postcheck` 목록에 이름 추가 |
| `tools/eval/tests/`·`tests/vslice/`·`EV-01` | easy fixture 의 프롬프트 기대값·`harness_version` 기대값 갱신, **main 불변 시험**(변경 전 코드 사본과 변경 후 코드로 같은 fixture 를 돌려 main 의 results 줄·점수가 같음 — cpt §13.6 의 증거 방식), easy 에 보기 줄이 없음을 보는 음성 대조 |
| `docs/tools/eval.md` §3 ②·§12 | 이미 이 문서가 정본(구현 뒤 §12 구현 기록에 실측만 더함) |
| 보고(report 계약) | 같은 `harness_version`·`render.id` 끼리만 한 표 — report 구현 회차 |
| 재실행(구현 뒤, 사람 승인) | 위 easy 다섯 — 도구 실행은 `pmodel run <단계>` 로만 |

**⑤ 해석 주의의 해제** — D2-0423 이 붙인 「easy BPB 는 모델 사이·BOS 전후 비교에 쓰지 않음」은 **옛 render-1 easy 산출에만** 해당합니다. `render-2` 산출은 그 비교에 쓸 수 있습니다(단 판 1 easy·main 은 `purpose = wiring` — 판정·논문 수치의 근거가 아니라는 §1 의 표시는 그대로).

## 16. few-shot 조건과 기준점 묶음 — eval 다음 판(사람 결정 D2-0432 ⑤, 2026-11-11, 계약 문안만 — 구현은 다음 회차)

> 근거: 사람 결정 D2-0432 ⑤(「기준점 = 3 base 모델 × 닫힌 책, few-shot(5샷) 포함」 — v1 은 5샷 우도로 2026 기출에서 모델 차이가 뚜렷했으나 v2 0샷은 찍기 근처라 학습 효과를 못 가림. 수치는 장부 D2-0432 와 `work/v1-results-analysis/REPORT.md` §2.1 을 직접 확인 — 여기 옮기지 않음). v1 5샷 방식의 읽은 곳은 §16.13. 설정값 한 곳 = config `bench.fewshot`(D2-0099 ④ 고정 큐레이션)·`eval.bootstrap_n`. 이 절은 §14·§15 와 겹치지 않는 몫(조건 `fewshot`)이고, 겹치는 곳은 이 절이 이긴다.

### 16.1 한 줄 요약

조건 `fewshot` = 시험 문항 프롬프트 앞에 **같은 과제의 풀이된 예시 k 개**(기본 5, config `bench.fewshot.mcq`)를 붙여 같은 채점(보기 문자 우도 / 정답 BPB)을 한다. 예시는 **별도 예시 묶음**(eval_suite 하나, 입력 역할 `shots`)에서만 오고, 예시 묶음은 시험 묶음과 문항·묶음·질문이 **겹치지 않으며 봉인 tier 가 아니어야** 한다(실행 전에 도구가 확인). 고르기·순서·보기 자리는 시드(`fewshot_seed`)와 해시로 정해져 **같은 입력이면 같은 프롬프트**다.

### 16.2 입력·파라미터 — 「`shots` 가 있으면 few-shot」

| 자리 | 꼴 | 기본 | 출처 | 뜻 |
|---|---|---|---|---|
| 소비 `shots` | eval_suite, 선택, action `evaluate`, `carries_rights = true`(예시 글이 results 의 prompt 에 들어감) | 없음 | spine(레시피 consumes) | 예시 묶음. 시험 묶음(`suite`)과 다른 산출물 |
| `fewshot_k` | int ≥ 1 \| null | null | config `bench.fewshot.mcq`(레시피 `params_from_config`) | 예시 수. null = 닫힌 책 |
| `fewshot_seed` | int ≥ 0 | 0 | config `bench.fewshot.seed`(**새 키 — 제안값 0**, 사람이 바꿈. §16.8) | 예시 고르기·순서·보기 자리의 시드 |
| `condition` | enum | 도구가 정함 | — | 레시피는 파라미터 값을 직접 줄 수 없고(`params_from_config` 만 — 값은 config 한 곳, D2-0049) 조건은 `fewshot_k`·`shots` 가 정한다: 둘 다 있으면 `fewshot`, 둘 다 없으면 `closed`, 한쪽만 있으면 `param_invalid`. 결과 줄의 `condition.mode` 와 bundle 에 도구가 적는다. 값 `rag` 는 D2-0204 로 계속 쓰지 않음 |

- **닫힌 책 실행의 바이트·키는 안 바뀐다**: `fewshot_k` 가 null 이면 세 칸(`fewshot_k`·`fewshot_seed`·`shots`)이 resolved params 본문·parents 에서 **빠진다**(mix `doc_sample_*` 선례 — mix.md §16.4). 닫힌 책 results 줄·bundle.json·점수는 이 판 전과 같다(구현 시험 「main 불변」 — §15 ④ 와 같은 증거 방식).
- `engine`·`scoring`·`position` 등 다른 파라미터는 그대로. `position = balanced_cyclic` 의 **시험 문항 보기 순환**은 예시와 무관하게 그대로다(순환 r 마다 같은 예시 덩어리 + 순환한 시험 보기).

### 16.3 예시 고르기 — 규칙 `fs-1`(과제마다 고정 덩어리 하나)

예시 덩어리(prefix)는 **과제(task)마다 하나**이고 그 과제의 모든 시험 문항·모든 순환이 같은 prefix 를 본다(v1 의 「시드 × 과목마다 prefix 하나」와 같음 — 같은 과제의 문항끼리 조건이 같고, 예시 글은 bundle 에 id 로 한 번만 적어 재현). 과목별 일치는 **`task` 가 과목을 담도록** pbench 가 묶음을 만드는 것으로 푼다 — eval_suite 문항에는 과목 칸이 없고(types `eval_suite.record` 를 늘리지 않음) 예시는 「같은 `task`」에서만 온다(pbench.md §19.2).

1. **후보**: 예시 묶음에서 시험 과제와 **같은 `task`** 인 문항 가운데 **정규화 질문(NFC → 유니코드 공백 전부 지움 — pbench.md §16.3 r2 의 N)이 시험 묶음의 같은 `task` 의 어느 질문과도 같지 않은 것**만 남기고(같은 질문이 예시로 먼저 보이면 그 시험 문항의 정답이 맥락에 새므로 후보에서 뺌 — 빼는 수는 measure 로 보고, 조용히 넘기지 않음), 묶음(`group_id`)마다 대표 하나(문항 id 가 가장 작은 것)로 줄인다 — 같은 묶음의 문항이 예시 둘이 되지 않음.
2. **고르기**: 묶음을 `sha256("fewshot-1:<seed>:<task>:<group_id>")` 16진 오름차순으로 놓고 앞 k 개. 묶음 수 < k 이면 `fewshot_pool_too_small`(조용히 줄이거나 다른 과제에서 채우지 않음 — v1 의 「모자라면 전체 풀로 완화」는 버림, §16.13). 정렬 기준이 묶음별 독립 해시라 풀에 문항이 더해져도 이미 뽑힌 묶음의 상대 순위가 바뀌지 않는다(v1 의 `random.sample` 은 풀 구성에 따라 전체가 흔들림).
3. **순서**: 고른 k 개를 `sha256("fewshot-1-order:<seed>:<task>:<item_id>")` 오름차순(난수 상태 없음 — 같은 입력이면 같은 순서).
4. **예시 보기 자리**(main·보기 문자 우도 — 정답 글자 쏠림 방지): j 번째(0부터) 예시의 정답 자리를 `(j + seed) mod K`(K = 그 예시의 보기 수)로 옮긴다 — 보기 순환 함수(§3 ③ `rotate`, 정답 자리 c → (c + r) mod K)에 r = (목표 − c) mod K 를 넣음. 예시 문장·보기 글은 안 바뀌고 순서만 돈다(key 보존). 예시 정답 글자 열이 한 글자로 쏠리지 않는다(K = 4, k = 5, 시드 0 이면 A·B·C·D·A).
5. **블록 꼴**: main = `render-1`(질문 + 보기 목록 + `답:`) 뒤에 ` ` + 정답 글자, easy = `render-2`(`질문: … 답:`) 뒤에 ` ` + 정답 문장 — 시험 문항 렌더와 **같은 함수**. 블록 사이는 `\n\n`, 마지막 예시 뒤에도 `\n\n` 한 번 뒤 시험 문항 프롬프트. 지시문 머리·구분선 없음(v1 의 머리 문장은 v2 `render-1` 에 없음). 이 덩어리 꼴의 판 이름 = **`fs-1`**(bundle `condition.form`).
6. **BOS 접두**(§3 ②): 전체 프롬프트의 맨 앞에 `bos.prefix_ids` 를 **한 번**(예시 사이마다 붙이지 않음), 이어쓰기에는 안 붙임. 길이 초과 판정(§3 ⑧)은 예시 덩어리를 포함한 전체 길이 — 넘으면 그 과제의 문항이 `prompt_too_long` 으로 빠지므로 `fewshot_k` 를 줄이는 것이 처방(예시를 자르지 않음).
7. **채팅 틀 렌더(`render-3`)와의 조합은 이 판 밖**: §14.1 이 「few-shot 은 여러 턴으로」라고 한 형태는 `fs-2` 로 예약(구현 때). `chat_template ≠ none` 체크포인트에 `shots` 를 주면 `param_value_not_implemented`.

### 16.4 겹침 금지와 정직성 검사 — 시험·예시가 같은 문항이 되지 않게

precheck(새 항목 — 전수 조사해 한 번에 보고):

| 항목 | 거부하는 경우 | 오류(끝 코드 2) |
|---|---|---|
| `fewshot.params_consistent` | `fewshot_k`·`shots` 한쪽만 있음 · `fewshot_seed` 가 있는데 닫힌 책 | `param_invalid` |
| `fewshot.pool_tier` | 예시 묶음 `access.json` 의 tier 가 `easy`·`main` 이 아님(봉인 tier `final_aux`·`final_heldout` 의 문항은 **예시로도 쓰지 않음** — 열기 토큰 규칙과 별개로 닫음) | `fewshot_pool_sealed` |
| `fewshot.pool_disjoint` | 예시 묶음과 시험 묶음에서 **문항 id 또는 `group_id`** 가 하나라도 겹침(수만 보고하고 글은 싣지 않음 — pbench 가 서로소로 만들었어야 하는 것이 깨짐). 정규화 질문만 같은 경우는 거부하지 않고 §16.3 ① 이 후보에서 뺌 | `fewshot_overlap` |
| `fewshot.pool_covers_tasks` | 시험 묶음의 과제 가운데 예시 묶음에 같은 `task` 의 서로 다른 묶음이 k 개 미만인 것이 있음 | `fewshot_pool_too_small` |
| `env.memory_estimate`(기존) | 추정에 **가장 긴 예시 덩어리 + 가장 긴 시험 문항**을 씀(§5) | `gpu_memory_insufficient` |

- 시험 묶음이 봉인 tier(최종 평가)여도 예시 묶음은 따로 개발용(easy·main)이어야 하고, 같은 content_id 를 시험·예시에 동시에 주는 것은 `fewshot_overlap` 으로 걸린다(자기 자신과 겹침).
- 질문 정규화 비교는 pbench 가 묶음을 가를 때의 묶음 정의(근접 중복 포함 — pbench.md §18.1)에 기대지 않는 **독립 확인**이다(v1 의 `shot_leakage` 게이트와 같은 정신 — 예시 줄기 ∩ 시험 줄기 = 0). 같은 줄기가 다른 보기로 다시 나오는 근접 중복은 pbench 몫(§18.1) — eval 은 정확 일치만 본다. 질문 일치를 거부가 아니라 후보 제외로 두는 까닭: 배선용 묶음처럼 서로 다른 사건·법령에서 같은 쟁점 문장이 되풀이되는 묶음에서도 기준점을 돌릴 수 있어야 하고, 제외 수가 measure 로 남아 숨지 않기 때문.

postcheck(새·확장 — 문항 글을 다시 읽어 **독립 재계산**):

- `eval.fewshot_recompute`: bundle `condition.examples` 를 예시 묶음·시험 묶음·시드·k 로 처음부터 다시 골라(§16.3 ①~④, 질문 일치 제외 포함) 같음 + 모든 results 줄의 `prompt` = prefix(과제) + 시험 렌더(`eval.render_matches_tier` 를 이 조건으로 확장 — 예시 덩어리 뒤 꼴이 render-1/2 와 같음) + **예시 문항 id 가 시험으로 채점된 줄이 없음**(예시 id ∩ results item_id = ∅).
- `eval.rescore`·`eval.rotations_complete`·`eval.ledger_closure` 는 그대로(예시는 시험 문항이 아니라 장부에 들지 않음 — 예시 묶음은 별도 입력).

### 16.5 결과 꼴 — 바뀌는 칸

- results 줄: `prompt` = 전체 프롬프트(예시 덩어리 + 시험 렌더), `prompt_hash` = 그 해시, `condition = {mode: "fewshot", k, seed, form: "fs-1"}`(닫힌 책은 지금처럼 `{mode: "closed"}`). 예시 id 는 줄마다 반복하지 않고 bundle 에 한 번.
- bundle.json: 닫힌 책은 **새 칸 없음**(바이트 불변). few-shot 이면 `condition = {mode: "fewshot", k, seed, form: "fs-1", shots_content_id, examples{<task>: [{item_id, group_id, rotation}]}}` 를 더한다. results manifest 의 parents = suite·model·**shots**, 모두 carries — 예시 글이 prompt 에 있으므로 예시 묶음의 권리가 결과로 내려간다(외부 벤치의 `distribute = deny` 포함). `harness_version`·`render.id` 는 그대로(렌더 번호는 질문 하나의 블록 모양이라 예시를 붙여도 안 올림 — 한 번호 한 뜻).
- measures: 새 `eval.fewshot` = `{k, seed, form, shots_content_id, tasks{<task>: {examples, example_tokens}}, overlap{items: 0, groups: 0, questions_excluded: n}}`(닫힌 책이면 null — 0 과 구분). 기존 `eval.ledger.dropped.prompt_too_long` 은 예시 길이를 포함한 판정으로 센다.

### 16.6 `contract_version`·`harness_version`·`[compat]`

- `contract_version` **1 그대로(설계 범위 안의 결정 — 조율자 확인 대상)**: 닫힌 책 출력 규칙이 안 바뀌고(§16.2 바이트 불변), 새 입력(`shots`)·파라미터·오류·measure·bundle 칸은 few-shot 에서만 나타나는 **추가**다. D2-0428 ② 의 선례(§15 ③ — 입력·타입·파라미터·오류·measures 이름이 안 바뀐 고침)보다 이 회차가 넓다는 점을 숨기지 않는다 — §14 머리의 「결과 꼴이 바뀌면 판 2」 와도 긴장. 그래도 1 을 유지하는 까닭: ① 판 2 는 §14 의 큰 판(등록부 렌더·`chat_line`·묶음 bootstrap 등)이 구현될 때 한 번에 올리도록 이미 예약돼 있고 ② 판을 올려도 소스 변경으로 모든 eval 산출이 이미 낡음이라 비용 차이가 없으며 ③ 닫힌 책 바이트 불변을 시험이 증명. **반대 안**: 지금 2 로 올리고 §14 항목을 3 으로 미룸 — 조율자가 원하면 이 문단만 바꿈. types.toml `eval_results` 의 record·checks·requires 는 이 회차에 바꾸지 않는다(bundle 칸 설명 주석만 — 구현 커밋이 checks 이름을 더할 때 types·tool.toml 을 한 커밋에).
- `harness_version` **`eval-2` 그대로**: 닫힌 책 규칙이 안 바뀌었으므로 옛 닫힌 책 산출과 같은 표에 둘 수 있다(올리면 규칙이 같은 main 0샷 산출까지 표에서 갈림). 대신 비교·표의 짝 열쇠에 **조건 요약**을 더한다 — 짝 열쇠의 정본은 §16.7(report 계약 몫, §16.11).
- `[compat]` **선언하지 않음**: ① D2-0431 이 낡음으로 남긴 옛 easy(`eval-1`)가 호환으로 둔갑하면 안 됨(compat 은 `commands` 로만 좁힐 수 있고 eval 은 명령이 하나) ② 소스 지문(`tools/eval/src`)이 바뀌어 **eval 의 모든 완료 run 이 「낡음」으로 보인다**(§15 ③ 과 같음 — 점수·줄은 다시 돌려도 같게 재현돼야 하고, 언제 다시 돌릴지는 사람이 정함. 닫힌 책 산출을 그대로 비교에 쓰는 것은 막지 않지만 낡음 표시는 남음). 영향: `model_smoke_main`·`model_smoke_easy`·`tiny_baseline`·`tiny_track` 의 완료 산출.

### 16.7 학습 전후 짝 — 「같은 방식으로」

D2-0432: 학습 전 기준점과 학습 후를 **같은 방식**으로 잰다. 짝의 정의 = 시험 묶음 content_id · 예시 묶음 content_id · `fewshot_k` · `fewshot_seed` · `form` · `harness_version` · `render.id` · `position` · `bootstrap_n` 이 모두 같음(모델 입력만 다름). 학습 전 기준점 단계(recipe.yaml 의 초안 블록)와 학습 뒤 단계는 **같은 `params_from_config` 를 읽으므로** config 한 곳(`bench.fewshot.*`·`bench.mcq_position`·`eval.bootstrap_n`)을 바꾸면 한쪽만 바뀌지 않고 둘 다 낡음이 된다 — 전후 짝이 조용히 갈릴 수 없다. 짝이 어긋난 행을 표에서 거부하는 일은 report 계약 몫(§16.11).

### 16.8 시드 — 한 run = 시드 하나

- 시드는 **예시 선택·순서·보기 자리**에만 쓰이고(순전파 자체는 결정적), 시험 보기 순환의 시드가 아니다. 한 run 이 시드 하나를 받으므로 results 줄·점수·`bundle.condition` 이 단순하다(`repeat` 는 보기 순환 그대로).
- **시드 여럿 평균 여부는 사람 값(Q2-152)**: v1 은 기출 5샷에 3 시드(예시 세트가 다름)를 평균해 보고했고 시드 간 퍼짐이 모델 하나의 95% 구간 폭보다 훨씬 작았다고 적었다(`work/v1-results-analysis/REPORT.md` §2.1 의 시드별 값 — 조율자 요약이라 원본 `dsm` 결과 파일을 직접 확인). 학습 전후는 **같은 시드·같은 예시**로 짝지으므로 예시 선택의 영향이 차에서 상쇄된다. 추천: **기본 1 시드(config `bench.fewshot.seed`)로 시작**하고, 기출 개발용 묶음의 5샷만 시드 3 개로 한 번 민감도를 재어 퍼짐이 효과 검출 한계의 1/3 이하면 1 시드를 유지. 시드를 더하는 법 = 같은 단계를 다른 시드 값으로 따로 돌림(단계 복제 방식은 구현 회차가 정함).
- 시드 평균·시드별 병기는 **보고 단계 몫**(같은 짝 열쇠에서 시드만 다른 run 을 묶음). eval 은 시드 평균을 내지 않는다.

### 16.9 기준점 측정 대상 묶음 — 세 묶음

세 묶음 모두 **3 기반 모델 × 0샷·5샷** 이고 닫힌 책·보기 문자 우도(main) 또는 정답 BPB(easy)다. 문항 수·분할 값은 config(`holdout.polqa_split`)와 ingest 산출물 measures 를 직접 확인 — 여기 옮기지 않는다.

| 묶음 | 시험 묶음(eval_suite) | 예시 묶음(`shots`) | 생산자 | 지금 | 쓰임 |
|---|---|---|---|---|---|
| (a) **기출 개발용(tune)** | 2022~2025 기출 중 tune 몫(config `holdout.polqa_split.tune`) — tier main, 과제 = 원천 과목 필드마다 | 같은 기출의 「예시 풀」(나머지 몫 — tune·봉인 묶음과 문항·묶음이 겹치지 않음, 같은 질문은 eval 이 후보에서 뺌) | **pbench 개발 묶음 run(새 — pbench.md §19)** | **생산자 없음**: 기출 분할을 tier 로 나누는 일이 pbench 에 계약도 코드도 없음(pbench.md §18 「계약만」) | 도메인 시험 정확도의 학습 전후. 2026 기출(최종 보존)·2022~2025 층화 1,000(최종 보조 후보)은 봉인이라 이 단계에서 열지 않음 |
| (b) **일반 능력(망각 감시)** | KMMLU-Redux(ingest `bench-kmmlu-redux-qa`) — tier main, 과제 = 원천 분야 필드마다 | 시험 묶음에서 과제마다 떼어 낸 예시 풀(pbench.md §19.3) | **pbench 개발 묶음 run(위와 같은 run)** | 입력 산출물은 있음(approved) — 묶음 생산 길이 없음: 외부 갈래는 과제를 파일 단위로만 이름 붙이고 예시 풀을 안 만듦 | 일반 능력 전후 변화(후보 선택 기준의 한 축 — D2-0432). KMMLU-Pro 는 같은 길로 나중에 더할 수 있음(사람 선택) |
| (c) **기존 main·easy** | `suite-main-v0` · `suite-easy-v0`(배선용 purpose — 연결·방식 확인과 법령·판례 원천 지식의 전후 비교) | main 의 예시 = easy 묶음, easy 의 예시 = main 묶음(묶음 단위 tier 분할이라 문항·묶음은 서로소 — pbench.md §4.2. **같은 질문 글은 서로 다른 묶음에 있을 수 있음**: ㉠ 2026-11-11 승인판 두 개를 정규화 비교한 결과 판례 극성 과제에 소수 있었음(수는 직접 확인) — 거부하지 않고 §16.3 ① 이 예시 후보에서 뺌) | 있음(pbench holdout v0) | 있음 | 0샷은 `model_smoke_main`·`model_smoke_easy` 가 이미 같은 묶음을 잼 |

- (a)·(b) 의 묶음·예시 풀은 **pbench 한 run 이 함께 낸다**(같은 `external` 갈래 확장 — 최소 변경, pbench.md §19). 그 run 이 승인되기 전에는 (a)(b) 의 기준점 단계를 풀 수 없다.
- 후보 선택 기준(D2-0432): 학습 전후 **시험 정확도(기출 개발용)** + **일반 능력 전후 변화**를 같이 본다. BPB·단일 시드만으로 고르지 않음 — 기준점 단계가 두 묶음의 정확도를 같은 방식으로 내므로 가능.
- 기준점 레시피 단계 6개의 선언 초안은 `recipes/police/recipe.yaml` 의 주석 블록(`baseline_tune_zero` … `baseline_easy_fs`) — 지금 풀면 안 되는 까닭(㉠㉡㉢)이 그 머리에 적혀 있다.

### 16.10 구현 항목(다음 구현 회차 — tool-builder eval · test-engineer 몫, 지금 하지 않음)

| 자리 | 바꿀 곳 |
|---|---|
| `tools/eval/src/pmodel_eval/params.py`·`tool.toml` | `fewshot_k`·`fewshot_seed`·`shots`(제어 입력 role, `[[consumes]]` eval_suite 선택 `carries_rights = true` action evaluate) · `condition` 은 도구가 정함(레시피가 값을 못 줌) · 닫힌 책에서 세 칸 본문 생략(기본값을 dump 에서 뺌) · `[parameters]` 생성물 재생성 |
| `scoring.py`(새 `fewshot.py` 도 가능) | `fs-1` 고르기·순서·보기 자리·덩어리 꼴(`render`·`render_easy`·`rotate` 재사용 — 새 렌더 함수를 짓지 않음) |
| `checks.py`·`tool.toml` `[precheck]`·`[[produces]]` postcheck | precheck 4(§16.4), postcheck `eval.fewshot_recompute`, `eval.render_matches_tier` 확장, 오류 3(`fewshot_pool_sealed`·`fewshot_overlap`·`fewshot_pool_too_small` — `errors.py` 사본과 tool.toml `[errors]` 한 커밋) |
| `cli.py` | 예시 묶음 읽기·prefix 를 과제마다 한 번 만들고 문항마다 붙임(길이 판정에 포함), bundle `condition`·measures `eval.fewshot` |
| 시험 | 닫힌 책 main·easy **바이트 불변**(변경 전 코드 사본 대조 — §15 ④ 방식) · 같은 입력 → 같은 prompt · 시드가 다르면 예시 집합·순서·글자 열이 갈림 · 예시 id ∩ 시험 id = ∅ 음성 대조(겹치게 만든 예시 묶음 → `fewshot_overlap`) · 봉인 tier 예시 → `fewshot_pool_sealed` · 묶음 수 모자람 → `fewshot_pool_too_small` · 예시 정답 글자 열 균형 · BOS 접두가 맨 앞 한 번 · 풀에 문항을 더해도 이미 뽑힌 묶음의 상대 순위가 안 바뀜 |
| `[compat]` | 선언하지 않음(§16.6) |
| spine·types | 변경 없음(타입 `eval_suite`·`eval_results` 재사용, `condition` 꼴은 도구 몫) |

### 16.11 영향받는 계약(구현 목록 — 이 회차는 문안만)

| 담당 | 항목 |
|---|---|
| report(계약 회차) | 표의 짝 열쇠(§16.6)·학습 전후 짝 불일치 행 거부(§16.7)·시드별 병기·평균 |
| pbench | §19(개발 묶음 run) — 기준점 (a)(b) 의 전제 |
| ckpt | 영향 없음(기준점 모델은 반입 산출을 그대로 읽음) |
| recipe | 기준점 단계 6개 주석 → 구현 뒤 풂(순서: pbench 개발 묶음 run → eval 다음 판 → config `bench.fewshot.seed` → 단계) |

### 16.12 사람이 정할 값(open.md Q2-152)

① 예시 시드 수(§16.8 — 추천 1 + 기출 5샷만 민감도 3) ② 예시 풀 크기(과제마다 시험에서 떼어 둘 묶음 수 — pbench.md §19.3) ③ 기출 개발용 분할을 봉인 묶음과 어떻게 맞출지(pbench.md §19.4 의 (가) 대 (나)). 값은 여기서 고르지 않는다.

### 16.13 v1 에서 가져온 것 · 버린 것(D2-0054)

- **읽은 곳**: `dsm/pipeline/stages/s04_evalset/run.py` `unit_fewshot`·`_block`·`_draw`·유출 점검(:557-700), `dsm/contracts/benchmarks.yaml` `polqa_pilot.fewshot`·`kmmlu.fewshot`·`mmlu_pro.fewshot`, `dsm/tools/harness/profiles.py` 의 시드 목록 읽기(모두 읽기만 — 실행·산출물 재사용 없음).
- **가져온 것**: ① 같은 과제(v1 은 과목)의 예시만 쓰고 **prefix 를 (시드 × 과제)마다 하나로 동결**(순서도 동결 대상) ② **예시 줄기가 시험 줄기와 겹치지 않음 — 0 이어야 한다**는 유출 점검(v1 `shot_leakage`)을 도구 precheck·postcheck 로 ③ 예시 수가 계약과 같은지 대조(v1 `fewshot_count`) — `eval.fewshot_recompute` ④ 「계약에 요구가 있어도 구현이 증발시킨다」(과목 일치 증발 — v1 D-0084·D-0093)를 막는 **조용한 완화 금지** ⑤ 공식 dev 예시를 쓰는 외부 벤치는 시드 무의미(official_fixed) — 이 판은 예시 풀을 pbench 가 떼어 주므로 풀이 k 와 같으면 시드는 순서·보기 자리에만 작용.
- **버린 것**: ① `composition`(SB_NEG 4 + SB_POS 1 — 원천 필드 `type1` 이 eval_suite 문항에 없어 v2 판에서는 쓰지 않음. 필요하면 pbench 가 그 필드를 suite 에 싣는 판에서 재검토) ② `on_subject_shortage: RELAX_TO_ANY`(모자라면 전체 풀로 완화) → 거부 ③ 후보 표기 ` 1`…` 4`(v1)·머리 지시문 → v2 는 `render-1` 의 보기 문자·머리 없음 ④ `random.Random(seed|과목).sample` — 풀 구성에 따라 전체가 바뀜 → 묶음마다 독립 해시 순위 ⑤ 시드 3 벌을 한 하네스가 평균 — v2 는 run 하나 = 시드 하나, 평균은 보고 몫.


## 17. 구현 기록(few-shot — 2026-11-11, D2-0432 ⑤ · D2-0433 ②, §16 구현)

> 계약 본문(§16)은 바꾸지 않았습니다. 아래는 설계 범위 안의 구현 결정과 시험입니다. spine·types·config·레시피는 건드리지 않음(레시피 배선은 메인 세션 몫).

- **자리**: `tools/eval/src/pmodel_eval/fewshot.py`(새 — 규칙 `fs-1`: 후보·고르기·순서·보기 자리·블록 꼴·`Selection`) · `scoring.py`(`score`·`too_long_ids` 가 과제별 예시 덩어리 글을 시험 렌더 **앞에 그대로** 붙임 — 시험 렌더 함수는 한 글자도 안 바뀜, 닫힌 책은 `fewshot_prefix = None`) · `params.py`(`shots`·`fewshot_k`·`fewshot_seed`, `condition` 구현 값에 `fewshot` 추가) · `checks.py`(precheck 4·postcheck `eval.fewshot_recompute`·`render_matches_tier` 확장·길이·메모리 추정) · `cli.py`(bundle `condition`·measure `eval.fewshot`·권리 최솟값에 shots) · `tool.toml`(consumes `shots`·parents `shots`·측정·오류 셋·postcheck·precheck — `[parameters]` 는 `toolspec --write` 로 재생성).
- **닫힌 책 불변의 증거**: `tests/test_eval_fewshot.py::test_closed_book_bytes_unchanged_vs_before_this_version` — 이 판 전 코드(HEAD 51740c1)로 같은 입력(합성 6문항·가짜 체크포인트·가짜 엔진, main·easy)을 돌려 잰 results.jsonl 해시·bundle.json 해시(derivation_key 만 뺌)·params_hash 와 같음, resolved params 본문 키 열 개(세 칸 없음)·parents 둘. **예외 하나**: `measures.json` 에 `eval.fewshot: null` 한 줄이 생김 — 선언된 측정 이름은 모두 있어야 하고(`artifact.measures_present`) 닫힌 책 값이 null 이라서(0 과 구분). measures.json 은 시각·메모리 칸이 있어 원래 바이트 비교 대상이 아님.
- **설계 범위 안의 결정**(장부 D2-0433 ②·§16 문안의 빈 곳):
  1. 질문 일치 제외는 시험 묶음 **전체**의 같은 과제 질문과 견줌(`limit` 로 앞 N 문항만 채점해도 prefix 가 같음 — 표본 실행이 본 실행의 프롬프트를 미리 보여 줌). 예시 고르기는 **채점하는 과제**(limit 뒤 문항의 과제)마다, 풀 크기 검사(`fewshot.pool_covers_tasks`)는 시험 묶음의 **모든 과제**마다(표본 실행이 본 실행의 거부를 미리 알리게).
  2. 「서로 다른 묶음 k 개 미만」은 질문 일치로 뺀 **뒤**의 묶음 수로 셈(뺀 뒤에 모자라면 어차피 실행 중 같은 오류) — 메시지에 뺀 뒤·빼기 전 수를 같이 적음.
  3. `eval.fewshot.overlap.questions_excluded` = 채점하는 과제 안에서 질문 일치로 후보에서 뺀 **예시 풀 문항** 수(묶음 수 아님). `items`·`groups` 는 통과한 실행이라 항상 0.
  4. `condition` 은 도구가 정함: resolved params 본문의 `condition` 값을 few-shot 이면 `fewshot`, 닫힌 책이면 `closed`(기본값). `condition = fewshot` 인데 `fewshot_k`·`shots` 가 없으면 `param_invalid`. `fewshot_seed` 는 **키가 있으면**(null 아님) 닫힌 책에서 `param_invalid`(기본값 0 과 구별하려고 raw params 의 키 유무를 봄).
  5. 오류 셋의 class = `input`, 끝 코드 2(precheck 거부 — manifest 없음). 봉인 tier 예시와 tier 없는 예시 묶음 둘 다 `fewshot_pool_sealed`(메시지가 「봉인 tier」·「tier 없음」을 구별).
  6. `chat_template ≠ none` 은 체크포인트 `checkpoint.json.declaration.chat_template` 로 판정(없으면 none 으로 봄) → `param_value_not_implemented`(fs-2 예약).
  7. postcheck `eval.fewshot_recompute` 는 입력 산출물(시험·예시 묶음)을 출력 루트에서 **처음부터 다시 읽어** 고름 — 표준 재검사(`postcheck <산출물>`)도 같음. 검사 범위: bundle `condition` 전체(k·시드·꼴·shots_content_id·예시 문항·순서·보기 자리), 모든 results 줄의 `condition`, 예시 id ∩ 채점된 item_id = ∅, `render_matches_tier`(줄 prompt = 다시 고른 예시 덩어리 + 시험 렌더), measure `eval.fewshot`(닫힌 책이면 null). 닫힌 책은 bundle 에 `condition` 칸이 없어야 하고 줄 condition 은 closed.
- **기존 시험 한 곳 고침**: `tests/test_eval_v2.py::test_ev10_negative_…` 의 사본 편집 기준 문자열이 `cli.py` 의 `S.score(` 호출 모양이라 호출에 인자 둘이 늘어난 모양으로 바꿈(시험 의도 불변 — test-engineer 확인 요청).
- **시험**(`tools/eval/tests/test_eval_fewshot.py` 36건 + `fewshot_support.py`): 같은 입력 → 같은 prompt·시드가 갈리면 예시 집합·순서·글자 열이 갈림 · 정답 글자 열 A·B·C·D·A(시드 0)·보기 순환이 key 를 보존 · 블록 = `render`/`render_easy` 그대로 · 묶음 대표 = 가장 작은 id · 질문 일치 제외(NFD·전각 공백 변형 포함)·다른 과제의 같은 질문은 안 뺌 · 모자라면 거부 · 풀이 커져도 이미 뽑힌 묶음의 상대 순위 불변 · BOS 맨 앞 한 번 · 길이 판정·메모리 추정이 예시 덩어리를 포함 · precheck 4 + 한 번에 전수 보고 · 오류 셋의 종료 코드 2·status·`--precheck-only` · 전 경로(가짜 엔진: main·easy·limit·권리 내려감·재현) · postcheck 음성 대조(프롬프트에서 예시 덩어리 삭제·예시 순서 뒤집음·condition 칸 삭제·예시 문항이 시험으로 채점됨·measure 변조·줄 condition 변조·시드 불일치·닫힌 책에 condition) — 복사본을 망가뜨려 잡히는지 보고 원본은 통과. 제품 소스를 일부러 깨는 음성 대조 열 건(질문 제외 끔·봉인 허용·겹침 검사 끔·정답 자리 순환 끔·대표 id 반대·모자람 거부 끔·예시 id 검사 끔·easy 에 덩어리 안 붙임·닫힌 책에 세 칸 남김·닫힌 책 bundle 에 condition)은 모두 시험이 잡았고 되돌린 뒤 통과(실행 증거는 이 회차 보고).
- **구현하지 않은 것**: 실제 GPU(`hf` 엔진)로 few-shot 을 돌려 보는 일 — 가짜 엔진 전 경로와 길이·메모리 함수 대체 시험까지만. GPU 로 한 번 재는 일은 레시피 배선 뒤 pilot 에서.

## 18. 문항 꼴 표지 — 「사례 적용」 하위 점수와 기출 「유형」(사람 결정 D2-0500 · D2-0489, 2026-11-16, 계약 문안만 — 구현은 다음 회차)

> 근거: 장부 D2-0500(사례 적용은 새 문항을 만들지 않고 사람 저작 사례형 문항에 표지를 붙여 하위 점수로 — 조사 `docs/research/2026-11-16_v1-casesynth-eval-quality.md` §4 [1] (나)) · D2-0489(기출 하위 점수에 문항 유형(기억/적용) 표지 — `docs/research/2026-11-15_v1-data-plan-comparison.md` §3 후보 H). 봉인 도구 pbench·봉인 묶음(holdout v0.1)은 고치지 않음(D2-0475·D2-0490). 2026 시행 기출 본문은 어디에도 옮기지 않음(수·id 만 — pbench.md §18.13). 사람이 정할 값은 open.md **Q2-173**(이 절에 숫자를 두지 않음).

### 18.1 한 줄 요약

eval 에 명령 둘을 더한다 — **`forms`**(반입 산출의 원천 기록을 읽어 문항마다 꼴 표지를 다는 결정적 규칙 — 글 없이 id·표지만 내고, 사람 확인용 시트는 **열린 묶음 문항으로만** 뽑음)와 **`formcheck`**(사람이 채운 시트로 표지 정밀도를 셈). `evaluate` 는 승인된 표지 산출을 **선택 입력**으로 받아 문항 결과에 표지를 싣고 하위 점수를 낸다(입력이 없으면 바이트·키 그대로). 비교 표의 열은 보고 단계(verdict 재정의 회차)가 그 결과를 묶는다. 표지는 두 축 — **사례 꼴**(기출·KBL·KCL, 규칙 `cf-1` + 과제표 `tm-1`)과 **기출 유형**(원천이 적어 둔 칸 — D2-0489 의 「기억/적용」 표지를 같은 산출에 합침).

### 18.2 자리 고르기 — 왜 eval 의 별도 표지 산출인가

| 후보 | 판단 |
|---|---|
| pbench 가 묶음 문항에 표지 칸을 실음 | **불가** — 봉인 도구·봉인 묶음을 고치지 않음(D2-0475·D2-0490) |
| `evaluate` 가 실행 중 묶음 본문에 정규식을 돌림 | **혼자서는 모자람** — 묶음 문항(types `eval_suite`)에는 원천 칸(기출 `type2`, KBL 하위 과제 이름)이 없어 유형 축과 KBL 과제표를 못 씀. 또 사람 확인 표본을 이 자리에서 뽑으면 봉인 묶음 글이 시트로 샘 |
| 봉인 묶음을 읽는 별도 표지 단계 | **불가** — 봉인 tier 를 여는 단계는 tier 마다 하나(최종 보고 단계 — spine.md §5.7)라 두 번째 열기가 됨 |
| **eval `forms` — 반입 산출(ingest `qa_jsonl`)에서 id·표지만 내는 산출 + `evaluate` 가 id 로 이음** | **채택** — 반입 산출은 봉인 대상이 아니고(pbench `final` 과 같은 입력), 묶음 문항 id = 원천 기록 id(㉠ `suite-tune-v0` 문항 id `qa:polqa_v1:…` 확인)라 이음이 결정적. 표지 산출에는 글이 없음. 사람 확인 시트는 열린 tier(easy·main) 묶음 문항만 받음 |

- 표지 재료가 묶음 본문이 아니라 원천 기록 글이라는 점을 결과에 적음(pbench 가 보기 순서를 돌려도 꼴 표지는 바뀌지 않음 — 보기 글의 집합이 같음).
- **원천 칸 먼저**(규칙 판정자 원칙): 「사례 꼴」을 적어 둔 원천 칸은 없음을 쟀다 — 기출 `metadata.src.type2` 는 출제 근거의 종류(판례·조문·학설·적용)이고 꼴이 아님(㉠ 2022~2025: `cf-1` 사례 꼴 231 가운데 판례 164·적용 54·조문 11·학설 2, 원천 「적용」 85 가운데 사례 꼴 54). 그래서 꼴 축은 규칙, 유형 축은 원천 칸으로 두 축을 따로 둔다.

### 18.3 규칙 — `cf-1`(사례 꼴)·`tm-1`(과제표)·원천 유형

**재료**: 원천 기록의 `prompt.question` 과 `prompt.options[].text` 를 줄바꿈(`\n`)으로 이은 글(반입이 이미 NFC). 정답·해설·근거 칸은 보지 않음.

**`cf-1`** — 아래 신호 가운데 하나라도 맞으면 `case`, 아니면 `other`. 맞은 신호 이름을 `signals` 에 적음(규칙 판의 바이트 정본 = 도구 안 규칙 파일, 그 sha256 을 산출 머리에):

| 신호 | 정규식(Python `re`) | 뜻 |
|---|---|---|
| `person_hanja` | `[甲乙丙丁戊己]` | 사례 인물 기호(줄기 또는 보기 — 기출은 보기에만 있는 경우가 많음 ㉠ 2022~2025 기호 적중의 대부분이 보기) |
| `person_latin` | `(?:경찰관\|사법경찰관\|사법경찰리\|피의자\|피고인\|공동피고인\|피해자\|고소인\|증인\|순경\|경장\|경사\|경위\|검사)\s?[A-ZＡ-Ｚ](?![A-Za-zＡ-Ｚａ-ｚ])` | 역할 + 로마자 익명 표지 |
| `case_phrase` | `(?:다음\|아래\|위\|<\|【\|\[\|〔)\s*\[?\s*(?:문제\s*)?(?:사례\|사안\|설문)` | 「다음 사례」·「[사안의 전제]」 꼴 |

- **재서 버린 신호**(규칙 개발 실측 ㉠, 2026-11-16): 한글 「갑·을·병·정 + 조사」 — 기호 없는 적중이 대부분 법률 관용구 「그 정(情)을 알면서」라 버림 · 맨 「사례·사안」 낱말 — KBL 사건 관련성 과제 전 문항에 일반 낱말로 들어 있어 꼴을 못 가름. 조사 문서의 셈(235, 기록 전체 JSON 에 정규식)과 `cf-1` 셈(231, 질문·보기만)은 재료가 달라 다름.
- **`cf-1` 적중 ㉠**(규칙 개발 실측 — 확인 전 값): 기출 2022~2025 231/1,810(그중 열린 개발 몫 ~~88/805~~ → **87/804** — 승인된 `suite-tune-v0`·`suite-tune-pool-v0` 문항 804(299 + 505) 기준으로 다시 셈 ㉠ 2026-11-16, §19·§20.1 ⑥) · KBL 변호사시험 1,156/2,585 · KCL 다지선다 138/283. 2026 시행분은 세지 않았음.

**`tm-1`** — 원천·하위 과제(반입이 원천 파일 경로에서 적은 `metadata.subset`)마다 표지 방법:

| 원천 | 하위 과제 | 방법 |
|---|---|---|
| 기출(2022~2025 반입·2026 반입) | 전부 | `cf-1` |
| KBL | `bar_exam/*` | `cf-1` |
| KBL | `reasoning/*`(추론 4과제)·`knowledge/kbl_offense_component_qa*`(구성요건) | 과제 전체 `case`(basis `task` — D2-0500 이 지목한 과제) |
| KBL | 그 밖 `knowledge/*` | 과제 전체 `other` |
| KCL | `kcl_mcqa*` | `cf-1` |
| KCL | `kcl_essay*` | `unmarked`(채점하지 않는 과제 — D2-0384 B6) |
| 그 밖 원천 | — | 입력으로 받지 않음(`forms_source_unmapped`) |

**원천 유형**(기출만): `src_type` = 원천 칸 `metadata.src.type2` 값 그대로(닫힌 목록 `PRECEDENT`·`STATUTE`·`DOCTRINE`·`APPLY` — 보고 이름 판례·조문·학설·적용, D2-0489 의 「기억/적용」 묶음 = 판례·조문·학설 / 적용). 칸이 비거나 목록 밖이면 `null` 이고 셈(조용히 묶지 않음). ㉠ 2022~2025 1,810 모두 채움, 2026 반입 420 모두 채움(값 분포는 세어 옮기지 않음). 「조문 인용 여부」(후보 H 의 둘째 표지)는 이 판에 넣지 않음 — 넣으면 새 규칙 판.

규칙을 바꾸면 이름을 올림(`cf-2`·`tm-2`) — 한 이름의 뜻은 바꾸지 않음(렌더 번호와 같은 규칙). 규칙 개발·고침은 열린 몫(기출 개발 몫·KBL·KCL)으로만 하고, 최종 보조 후보 1,000 과 2026 시행분의 글은 사람이 보지 않음.

### 18.4 새 명령·새 타입(초안 — types.toml·tool.toml 은 구현 회차에 시험과 한 커밋)

| 명령 | 소비(역할: 타입) | 산출(역할: 타입) |
|---|---|---|
| `forms` | `qa`: qa_jsonl(many — 기출 두 반입·KBL·KCL, 글은 읽기만) · `pool`: eval_suite(many, 선택 — **tier easy·main 만**, 시트 후보의 범위) | `item_forms`: **item_forms**(글 없음) · `form_sheet`: **form_sheet**(`pool` 이 있을 때만 — 시트 행의 글은 `pool` 묶음 문항에서) — 산출 역할 이름은 타입 이름과 같게(§19 ① — 입력 역할 `forms`·`sheet` 와 같은 이름이면 spec 이 거부) |
| `formcheck` | `forms`: item_forms · `sheet`: form_sheet | `form_check`: **form_check** |

- **item_forms** — files `forms.json`, `forms/shard_{idx:06d}.jsonl.zst` · record `{item_id, source, subset, case_form(case|other|unmarked), basis(rule|task|none), signals[], src_type|null}` · `forms.json = {rule: "cf-1", rule_sha256, task_map: "tm-1", inputs[{role, content_id, source, records}], counts{<source>: {case, other, unmarked, src_type{<값>|"null": {case, other}}}}, rows}`(구현 §19 ④ — `rows`·`inputs[].records` 더함, 유형 값 없음은 키 `"null"`) · checks `layout.forms_shards`·`jsonl.parse_utf8`·`entry.required_fields`(닫힌 목록 안)·`entry.order_by_id`·`forms.header`(counts 합 = 줄 수, 입력 qa 의 기록 수와 같음 — 표지는 **빽빽함**: 입력 기록마다 한 줄) · requires `forms.rule_known`(소비자 evaluate 가 아는 규칙 판)·`forms.covers_suite`(소비자: 묶음 문항 가운데 `source` 가 inputs 원천인 것은 모두 줄이 있음). 권리: 글이 없어 원천 권리를 내리지 않음(parents 는 기록, carries 아님).
- **form_sheet** — files `sheet.json`, `rows/shard_…`, `key/shard_…`, `form/judgments.tsv`(audit_sheet 와 같은 가름: 사람에게 보이는 칸과 정답 열쇠를 나눔) · rows = `{row_id, stratum, question, options[], src_type}`(정답·표지 없음 — `src_type` 은 「유형 맞음」을 보려고 보임, 열쇠 아님; `stratum` 은 원천 이름까지(과제 전체 층은 원천/하위 과제) — 표지가 사람에게 새지 않게; `row_id` = `r<순번 5자리>-<문항 id sha256 앞 6자>` — 순번만이면 시드가 다른 시트의 양식이 조용히 맞아 듦, 행 순서는 sha256 순으로 층이 섞임 — §19 ③) · key = `{row_id, item_id, source, subset, case_form, basis, layer, signals, src_type}` · 양식 줄 = `row_id`·`case_judgment`(빈 칸 — `사례`·`아님`·`모름`)·`type_agree`(기출 행만 — `맞음`·`아님`·`모름`)·`reviewer`·`note` · `sheet.json = {seed, strata{<층>: {pool, requested, drawn}}, forms_content_id, pool_content_ids[], guide, per_stratum, per_task, rows}`(§19 ④ — 정본은 types.toml `form_sheet`) · checks `sheet.fields`(rows·key·양식의 row_id 집합 같음, strata 합 = 행 수). 권리: 글을 실으므로 `pool` 의 권리를 내림(carries).
- **form_check** — files `check.json` · `{forms_content_id, sheet_content_id, judgments_sha256, reviewers[], precision{<source>: {n, yes, no, unsure, est, wilson[lo, hi]}, _pooled: {…}}, miss{<source>: {n, found, unsure, est, wilson[lo, hi]}}, task_map{<subset>: {n, yes, no, unsure}}, type_agree{<src_type>: {n, agree, disagree, unsure}}, criteria{…config 값 사본}|null, meets: true|false|null, judgments(메모 뺀 사본 — 다시 셈 재료), criteria_check, first_round(= config `polqa_first`), pooled_applied, meets_reason}`(뒤 다섯 칸 §19 ④) · checks `check.fields`(분모 = 행 수 − 모름, 다시 셈과 같음).

**표본 뽑기**(`forms` 의 시트 몫 — 결정적): 후보 = `pool` 묶음 문항 ∩ 표지 줄(그러므로 봉인 묶음·2026 시행분은 후보가 될 수 없음). 층 = (원천, 표지) — `cf-1` 원천은 `case`·`other` 두 층, `tm-1` 의 과제 전체 표지는 **과제 전체를 사례로 표시한 하위 과제(KBL 추론·구성요건 5과제)만** 하위 과제마다 한 층(과제 전체를 「그 밖」으로 표시한 지식 과제는 층을 두지 않음 — D2-0501 ② 의 합 325행 전제). 층 안 순서 = sha256(`<seed>|<item_id>`) 오름차순 앞 k 개(verdict `lr-1` 의 층 안 고르기와 같은 식). 층 크기는 config(Q2-173 — 키 이름 제안 `eval.item_forms.sheet_per_stratum{case, other}`·`sheet_per_task`), 층이 모자라면 있는 만큼 뽑고 `strata.drawn < 요청` 을 measure 로(조용히 채우지 않음). seed 는 도구 기본값 0(바꾸면 새 시트).

**사람 판정 기준**(시트 머리에 그대로 싣는 문구): 「줄기나 보기 가운데 하나 이상이 **특정 인물(기호·익명 표지 포함)이 나오는 구체적 사실관계**를 서술하고, 그 사실에 대한 법적 판단(범죄 성립·적법성·처분·결론)을 묻거나 고르게 하면 `사례`. 인물 없는 일반 명제(「~한 경우 ~이다」)·조문 글·학설 비교는 `아님`. 답을 외워서 푸는지 따져서 푸는지는 보지 않음(꼴만 봄). 망설여지면 `모름`.」 기출 행의 `type_agree` 는 원천 유형(시트에 함께 보임 — 열쇠 아님)이 문항과 맞는지만.

**들이기**(`formcheck`): 사람이 채운 양식의 자리·sha256 은 config(키 이름 제안 `eval.item_forms.judgments_path`·`judgments_sha256` — qagen `audit_dir`·`audit_pins` 선례, 작업 폴더 기준 상대 경로)로 받고 산출에 sha256 을 적음. 정밀도 = `사례` ÷ (`case` 행 − `모름`), 놓침 = `사례` ÷ (`other` 행 − `모름`), 구간 = Wilson(verdict `wl-1` 사본 — §14.7 ③ 의 Wilson 과 같은 사본). `meets` 는 config 기준(Q2-173)이 정해졌을 때만 참·거짓, 정해지지 않았으면 `null`(「기준 미정」).

### 18.5 정밀도 확인 — 순서와 사람 시간

1. **1판**(지금 가능): 기출 열린 개발 몫(`suite-tune-v0`·`suite-tune-pool-v0` — tier main, 최종 보조 후보 1,000 은 이 묶음에 없음)을 `pool` 로 → 층 `case`·`other` 에서 뽑고, 기출 행은 유형 맞음도 함께.
2. **2판**(KBL·KCL 열린 평가 묶음이 생긴 뒤 — 지금 없음 ㉠ `output/pbench` 에 KBL·KCL 묶음 0): KBL 변호사시험·KCL 다지선다 `case`·`other` 층 + `tm-1` 과제 전체 표지 하위 과제마다 몇 문항(과제표가 맞는지 눈으로 확인).
3. ~~두 판의 `form_check` 를 사람이 읽고 표지 산출을 승인(`pmodel decide` — 승인 전에는 `evaluate` 가 `@approved` 를 못 받으므로 하위 점수가 생기지 않음).~~ → **배선 뒤 순서(§20.1 ④)**: 표지·시트 산출을 먼저 승인(「확인 대상으로」 — `formcheck` 가 `@approved` 로 받음; spine 의 별칭은 `approved`·`gate_passed`·`v<N>` 뿐이고 표본도 판 번호를 받아 `v<N>` 고정은 표본 먼저 규칙과 부딪힘) → 시트 판정 → `form_check` 를 사람이 읽고 승인. 하위 점수를 내는 평가 배선(`evaluate` 의 `forms` 입력)은 **`form_check` 가 기준을 넘고 승인된 뒤에만** 함 — 미달이면 표지 승인을 물림(revoke). KBL·KCL 묶음이 늦으면 1판만으로 승인하고 KBL·KCL 하위 점수 칸에 「표지 확인 전」을 적는 길도 됨(Q2-173 ③).
4. **기준을 못 넘으면**: 틀린 행을 보고 규칙을 `cf-2` 로 올림(시트 행 = 개발 자료가 됨) → 새 seed 로 새 시트(앞 시트 행 제외)를 뽑아 다시 확인. 문항 하나하나를 손으로 고쳐 다는 일은 하지 않음(결정적 규칙만 — 같은 입력이면 누가 돌려도 같은 표지).
- **사람 시간**: 1건 약 30초(조사 문서 §6 의 우리 추정) × 시트 행 수 — 추천 크기(Q2-173)면 두 판 합 약 3~3.5시간으로 D2-0500 의 약 0.5인일 안.

### 18.6 `evaluate` 에 더하는 것(다음 구현 회차 — 입력이 없으면 바이트·키 그대로)

- **선택 입력** `forms`: item_forms(승인판). 없으면 지금과 같은 바이트(§16 few-shot 과 같은 방식 — `contract_version`·`harness_version` 그대로, 시험으로 증명).
- **precheck**: `forms.rule_known`(`cf-1`·`tm-1` 만 앎 — 아니면 `forms_rule_unknown`) · `forms.covers_suite`(묶음 문항 가운데 `source` 가 표지 inputs 원천인 문항은 모두 표지 줄이 있음 — 아니면 `forms_incomplete`; 표지 inputs 에 없는 원천의 문항은 표지 없음으로 둠 — 하위 점수에 들지 않음).
- **결과 줄**: `metadata.item_form = {case_form, src_type}`(표지가 있는 문항만 — 칸 이름 `metadata` 는 이미 record 에 있어 types record 문자열은 그대로).
- **bundle.json**: `forms{content_id, rule, task_map}` 와 `subscores{by_source{<source>: {case: 칸, other: 칸}}, by_task{<task>: {case: 칸, other: 칸}}, src_type{<source>: {<src_type>: {case: 칸, other: 칸}}}}`. 칸 = `{n, accuracy(순환 평균), accuracy_strict, strict_wilson[lo, hi], strict_jeffreys[lo, hi], chance}` — 보기 고르기 채점 과제만(정답 BPB 과제면 `{n, bpb}`). measures `eval.subscores` 같은 꼴, `eval.forms.unmarked_items`(표지 없는 문항 수) — 두 measure 는 **표지 입력이 있을 때만** 생김(없을 때 null 칸도 두지 않음 — 바이트 불변, §19 ⑤). 표지 명령의 measure 는 `eval.forms_counts`(forms)·`eval.sheet_strata`(시트)·`eval.formcheck_summary`(formcheck).
- **구간을 엄격 정오로 매는 이유**: 하위 점수는 작은 표본이라 Wilson·베타(§14.4 — 부트스트랩·정규 근사 안 씀)이고 Wilson 은 0/1 정오가 필요함. 순환 평균은 점 추정만 같은 칸에 둠. 문항 정오의 정의를 과목별 하위 점수와 맞추는 일은 verdict 재정의 회차 안건(verdict.md §12).
- types.toml `eval_results` 의 bundle 주석에 `forms`·`subscores` 를 선택 키로 적음(구현 회차, `results.bundle` 의 필수 키 목록에는 넣지 않음).

### 18.7 보고 형식

**하위 점수 표**(모델 하나 — eval bundle 에서 그대로): 원천마다 한 묶음, 원천을 가로지른 합산 점수는 내지 않음(보기 수·우연 수준·출제 주체가 다름).

| 원천(묶음) | 꼴 | 문항 수 | 순환 평균 | 엄격 정오 [Wilson 95%] | 우연 수준 |
|---|---|---|---|---|---|
| 기출 2026(최종 보존) | 사례 꼴 / 그 밖 | n / n | | | |
| 기출 2022~2025(최종 보조 — 보조 표에만, pbench.md §18.13 ③) | 사례 꼴 / 그 밖 | | | | |
| KBL · KCL(열린 묶음) | 사례 꼴(규칙·과제표 표시) / 그 밖 | | | | |

기출에는 덧붙여 **유형 × 꼴** 표(판례·조문·학설·적용 행 × 사례 꼴·그 밖 열 — 문항 수와 순환 평균)와 과목 × 꼴 표. 2026 의 사례 꼴 문항은 수십 개로 예상(2022~2025 비율로 친 추정 — 2026 은 세지 않음)이라 구간이 넓다는 것을 표 밑에 적음.

**모델 비교 표의 열**(보고 단계 — verdict 재정의 회차가 구현): 기존 열(전체·시점 분리·양성 제외 — §14.6) 옆에 원천마다 **「사례 적용」 열 묶음** = `n` · 행 모델마다 엄격 정오 [Wilson] · 짝 비교(B1 − B0 등)의 차이와 구간(`cb-1` 을 사례 꼴 문항에 한정 — 층 = 과제, 묶음 = `group_id`) · McNemar mid-p(`mn-1`, 민감도). 사례 열의 문항 집합 = 그 표의 같은 열(전체·시점 분리·양성 제외)의 문항 ∩ 사례 꼴 — 열마다 n 을 적음.

**표 밑 고정 문구**: ① 「사례 적용」은 **문항 꼴 표지**(구체적 사실관계를 주고 법적 판단을 묻는 꼴)이고 푸는 과정(외워 풂·따져 풂)을 가르지 않음 ② 표지 규칙 `cf-1`·`tm-1` 과 표지 정밀도(form_check 의 원천별 추정 [Wilson]) ③ 하위 점수는 순위·종합 점수·주 가설 검정에 쓰지 않음(보고) ④ 최종 보조 묶음은 보조 표 안에서만(pbench.md §18.13 ③) ⑤ 긴 여러 문서짜리 수사기록 읽기는 재지 않음(조사 문서 §5.1 — 한계).

### 18.8 오류(recovery 재료)

| 이름 | 꼴 · 끝 코드 | 재료 |
|---|---|---|
| `forms_source_unmapped` | input, 2 | 「이 원천은 문항 꼴 규칙표(tm-1)에 없습니다 — 표지 단계의 입력에서 빼거나, 원천을 더하는 규칙 판(tm-2)을 계약 회차에서 정합니다」 |
| `sheet_pool_sealed` | human, 2 | 「표지 확인 시트는 열린 묶음(easy·main)에서만 뽑습니다 — 봉인 묶음(최종 보존·최종 보조)을 pool 로 주지 않습니다」 |
| `forms_rule_unknown` | input, 2 | 「표지 산출의 규칙 판을 이 평가 도구가 모릅니다 — 같은 판의 eval 로 표지 단계를 다시 돌립니다」 |
| `forms_incomplete` | input, 2 | 「표지 산출이 이 평가 묶음의 문항을 다 덮지 않습니다(빠진 문항 수·예시 id) — 같은 반입 산출로 표지 단계를 다시 돌리고 승인합니다」 |
| `judgments_unfilled` | human, 2 | 「확인 양식에 빈 판정 칸이 있습니다(행 수) — 채우거나 `모름` 으로 적은 뒤 다시 들입니다」 |
| `judgments_mismatch` | input, 2 | (구현 §19 ⑥: 허용 값 밖 판정에도 씀 · 양식 자리 없음은 `param_invalid`, 양식 파일 없음은 `input_missing`) 「양식의 행이 시트와 다릅니다 — 이 시트(content_id 앞 12자)에서 나온 양식인지 확인합니다」 |
| `judgments_pin_mismatch` | human, 2 | 「양식 파일의 sha256 이 설정에 적은 값과 다릅니다 — 양식을 고쳤다면 설정의 값을 새 값(메시지에 적음)으로 바꿉니다」 |

### 18.9 수용 시험(EV-14~EV-21 — test-engineer 몫)

EV-14 `cf-1` 신호 셋의 양성·음성 합성 문항(보기에만 기호 → 사례 · 「그 정을 알면서」 → 아님 · 「다음 사례」 → 사례 · 「사례금」 → 아님) · EV-15 `tm-1` 하위 과제 대응(KBL 추론 → 과제 전체 사례, `kcl_essay` → unmarked, 모르는 원천 → `forms_source_unmapped`) · EV-16 같은 입력 → 같은 바이트(표지·시트), seed 를 바꾸면 시트만 달라짐 · EV-17 **봉인 tier 묶음을 pool 로 주면 거부**, 시트 행 후보 ⊆ pool 문항(2026 원천 기록은 표지 줄에는 있고 시트에는 없음) · EV-18 표지 산출에 글 칸이 없음(질문·보기 문자열이 어떤 칸에도 없음 — 합성 고유 문자열로 grep) · EV-19 `formcheck` 의 분모·Wilson 을 손계산 값과 대조, 빈 칸 → `judgments_unfilled` · EV-20 `evaluate` 에 `forms` 가 없으면 이 판 전 코드와 바이트 같음, 있으면 `subscores` 의 n 합 = 표지 있는 문항 수 · EV-21 음성 대조 — 표지 줄 하나를 지운 산출로 `forms_incomplete` 가 잡힘.

### 18.10 구현 회차와 영향받는 도구

| 회차 | 담당 | 할 일 |
|---|---|---|
| F1 | tool-builder eval · test-engineer | `forms`·`formcheck` 명령, 규칙 파일(`cf-1`·`tm-1`), 새 타입 셋(types.toml — tool.toml 과 한 커밋), Wilson·Jeffreys 사본(verdict `stats.py` 와 sha 같게), EV-14~19 |
| F2 | tool-builder eval · test-engineer | `evaluate` 선택 입력 `forms`·precheck 둘·결과 줄·bundle `subscores`, EV-20·21 |
| 배선 | contract-designer | **끝(2026-11-16, D2-0506 — §20.1)**: 레시피 단계 `eval_item_forms`(run `round1`)·`eval_item_forms_check`, 흐름 research 에 둘. 평가 단계의 `forms` 입력은 잇지 않음(§20.1 ⑤). 옛 문안: ~~config 키(Q2-173 값)~~ → **들어감**(2026-11-16, D2-0501 ② — `eval.item_forms`, §18.12) · 레시피 단계 `eval_item_forms`(입력: 기출 두 반입·KBL·KCL 반입, pool = 기출 개발 몫 묶음)·`eval_item_forms_check`·평가 단계들의 `forms` 입력 — 레시피는 아직 문안만(생성 시범 중이라 recipe.yaml 을 건드리지 않음) |
| 보고 | verdict 재정의 회차(Q2-149 ①) | 비교 표의 「사례 적용」 열 묶음·표 밑 문구(§18.7) — verdict.md §12 안건에 적음 |

- **영향받는 도구**: eval(명령 둘·선택 입력) · verdict(보고 표 열 — 재정의 회차) · pbench **영향 없음**(고치지 않음; KBL·KCL 열린 평가 묶음이 생기는 것은 기존 개발 묶음 명령과 config 의 일 — 이 절의 2판 전제) · ingest 영향 없음(이미 `metadata.subset`·`metadata.src.type2` 를 실음).
- **config 잔재**: `stop_rule.g3_caseqa`·`stop_rule.caseqa_gate_min`(v1 CaseQA 를 전제한 키 — D2-0500 으로 v1 CaseQA 를 쓰지 않음)은 verdict 재정의 때 `stop_rule.*` 정리(verdict.md §12)와 함께 지움. 지금은 값을 건드리지 않음.

### 18.11 v1 에서 가져온 것 · 버린 것(D2-0054)

- **읽은 곳**: `dsm/contracts/benchmarks.yaml:82-92`(2026 시범 300 문항을 「판례 기억 171 · 조문 기억 120 · 적용 4」로 나눈 기록 — 분류 방법은 문서에 없음 ㉡), `dsm/pipeline/stages/s04_evalset/run.py:204`(원천 칸 `type2` 를 평가 문항에 실어 나름).
- **가져온 것**: 원천 칸 `type2` 를 유형 표지로 쓰는 생각(v1 은 칸을 실어 날랐음).
- **버린 것**: 300 문항 분류 결과 자체(방법 미상·2026 봉인 문항에서 나옴 — 옮기지 않음) · 「도메인 축은 CaseQA 가 진다」(v1 합성 사건기록 평가 — D2-0500 으로 쓰지 않음).

### 18.12 사람이 정할 값(open.md Q2-173)

① 시트 크기(원천마다 `case`·`other` 층 크기, KBL 과제 전체 표지 하위 과제마다 행 수) ② 통과 기준(정밀도 하한·놓침 상한) ③ KBL·KCL 열린 묶음이 늦을 때 기출만으로 먼저 승인할지. 값과 추천은 open.md 에만 둠.

**닫힘(2026-11-16 사람 결정 D2-0501 ② — 추천대로)**: 값의 정본은 config `eval.item_forms`(eval.yaml) — 층 크기 `sheet_per_stratum.case`·`.other` · 과제마다 `sheet_per_task` · 통과 기준 `criteria.pooled_precision_wilson_lo_min`(세 원천 묶음 정밀도의 Wilson 하한)·`criteria.precision_min`(원천마다 정밀도)·`criteria.miss_max`(원천마다 놓침) · 기출 먼저 `polqa_first` · 양식 자리 `judgments_path`·`judgments_sha256`(사람이 적음, 배포 값 null). `form_check.criteria` 는 이 키들의 사본이고 `meets` = 셋 다 채움. **1판(기출만 — `polqa_first`)은 원천마다 기준(정밀도·놓침)만으로 판정**하고 묶음 기준(Wilson 하한)은 세 원천 시트가 다 있을 때(2판)만 봄 — 묶음 기준을 기출 50행에 걸면 틀린 표시 하나로 실패해(49/50 하한 ≈ 0.895) 사람이 승인한 허용 오류(150행 가운데 7)보다 엄격해지기 때문(설계 범위 안의 결정, 감사 DC1). 1판 승인 뒤 KBL·KCL 은 「표지 확인 전」. 이 이름으로 F1 이 읽음 — ~~키는 들어갔고 읽는 도구는 아직 없음~~ → 읽는 도구 `forms`·`formcheck`(§19), 레시피 배선 §20.1.

## 19. 구현 기록(문항 꼴 표지 — 2026-11-16, §18 의 F1·F2 구현 · tool-builder eval)

- **만든 것**(`tools/eval/src/pmodel_eval/`): `formrules.py`(규칙 `cf-1`·`tm-1` — 바이트 정본은 `rules/forms_rules.json`, sha256 이 표지 산출 머리에) · `forms.py`(표지 줄·시트 뽑기 — 순수 데이터 로직) · `formcheck.py`(정밀도·놓침·Wilson·`meets`) · `formsflow.py`(명령 `forms`·`formcheck`의 precheck·산출·종료 검사·명령 줄) · `subscores.py`(F2 하위 점수) · `stats.py`(verdict `stats.py` 와 **바이트 같은 사본** — sha256 시험) · 기존 `checks.py`·`cli.py`·`params.py`·`toolspec.py` 에 선택 입력 `forms` 갈래. `types.toml` 새 타입 `item_forms`·`form_sheet`·`form_check` 와 `eval_results` 주석(선택 키 `forms`·`subscores`·`metadata.item_form`)은 tool.toml 과 같은 커밋.
- **v1 에서 가져온 것·버린 것(D2-0054)**: §18.11 그대로 — `dsm/contracts/benchmarks.yaml:82-92`·`dsm/pipeline/stages/s04_evalset/run.py:204` 를 다시 읽고 확인(원천 칸 `type2` 를 문항에 실어 나름 — 가져옴, 300 문항 분류 결과는 방법 미상이라 버림). 규칙을 짜며 새로 안 것은 §18.3 에 이미 있음.
- **손으로 한 확인(㉠ 읽기만, 샌드박스 출력 루트에 심볼릭 링크 — `output/` 에 쓴 것 없음)**: `cf-1` 을 실제 반입에 돌려 §18.3 의 적중 수와 정확히 같음 — 기출 2022~2025 231/1,810(유형 × 꼴: 판례 164/861·조문 11/630·학설 2/57·적용 54/31), KBL 변호사시험 1,156/2,585(과제 전체 표지 포함 case 1,546·other 1,837), KCL 다지선다 138/283(서술형 169 는 `unmarked`). 2026 반입(`polqa_v1_heldout`)은 입력으로 주지 않았고 세지 않음. 같은 입력으로 두 번 돌려 `content_id` 같음. 표지 5,645 줄(기출 1,810 + KBL 3,383 + KCL 452)과 시트 100행을 11초에 만듦.
  - 열린 개발 몫 후보(승인된 `suite-tune-v0` 1579aab70f7e + `suite-tune-pool-v0` bb5d9661f6fa, 서로소): `case` 87 · `other` 717(합 804) — §18.3 의 「88/805」와 1건 어긋남. 옛 판(a09ffead03f0)은 표본 산출이고 새 pool 과 문항이 겹쳐 같은 방법으로 재현하지 못함 — 계약의 수가 옛 판 기준인지 확인 필요.
- **계약 초안(§18.4)과 달라진 곳 — 계약 문안 갱신은 contract-designer 몫**:
  ① 산출 역할 이름 `item_forms`·`form_sheet`·`form_check`(초안 `forms`·`sheet`·`check`) — 입력 역할 `forms`·`sheet` 와 같으면 spec 이 산출 쪽을 먼저 읽어 거부(pdf2md `md_in` 선례).
  ② `form_sheet` 는 `pool` 이 있을 때만 만드는데 `[[produces]].optional` 은 어댑터 조건뿐 — 평범한 선언, `pool` 이 없으면 도구가 시트를 만들지 않음(레시피 출력에 적은 역할만 spine 이 완료 조건으로 봄).
  ③ 시트 `row_id` = `r<순번 5자리>-<문항 id 지문 6자>` — 순번만 쓰면 시드가 다른 시트의 양식이 조용히 맞아 들어(실제로 시험이 잡음) `judgments_mismatch` 가 서지 않음. 행 순서는 층이 섞이게(sha256 순), 행의 `stratum` 은 원천(과제 전체 층은 원천/하위 과제)까지 — 표지(case·other)가 사람에게 새지 않음. rows 에 `src_type` 칸을 더함(「유형 맞음」을 보려면 시트에 보여야 함 — 열쇠 아님).
  ④ 머리 칸 추가 — `forms.json` 에 `rows`·`inputs[].records`, `sheet.json` 에 `strata.*.requested`·`guide`·`per_stratum`·`per_task`, `check.json` 에 `judgments`(메모 뺀 사본 — 다시 셈 재료)·`criteria_check`·`first_round`(= config `polqa_first`)·`pooled_applied`·`meets_reason`. `src_type` 값 없음은 키 `"null"`.
  ⑤ 새 measure 이름 `eval.forms_counts`·`eval.sheet_strata`·`eval.formcheck_summary`(계약 §18.6 의 `eval.subscores`·`eval.forms.unmarked_items` 는 글자 그대로). evaluate 의 새 measure 둘은 **표지 입력이 있을 때만** measures 에 생김(없을 때 null 칸도 없음 — 바이트 불변).
  ⑥ `judgments_mismatch` 를 허용 값 밖 판정에도 씀·`param_invalid` 를 `judgments_path` 없음에·`input_missing` 을 양식 파일 없음에 씀(§18.8 에 값 오류·경로 오류 전용 이름이 없음). 양식 자리·핀은 config 단일 값 — 1판·2판 두 시트를 맵으로 담을지(§18.12 의 「시트별 맵」)는 미정이라 판마다 값을 바꿔 돌림.
  ⑦ `suite`·`position`·`bootstrap_n` 이 모델상 선택이 됨(세 명령의 합집합 모델 — verdict·trainset 선례): evaluate precheck 가 필수로 검사하고 tool.toml 의 `required` 표시만 false 로 바뀜.
  ⑧ 표지 산출은 `qa`·`pool`·`forms`·`sheet`·`item_forms`·`forms_seed` 가 새 파라미터. `limit`: forms 는 qa 기록을 id 순 앞 N 개만 표시, formcheck 는 자르지 않고 표본 산출로만 표시(표본 사슬이 막히지 않게).
- **`pmodel status`·run_key 영향(㉠ 전후 `pmodel status` 를 직접 비교 — 전 = 주 작업 트리, 후 = 이 작업 트리 도구 + 같은 output·work)**: eval 소스 지문(`tools/eval/src`)이 바뀌므로 **eval 을 쓰는 `baseline_*` 여덟 단계(`tune_zero`·`tune_fs`·`tune_fs_s1`·`tune_fs_s2`·`general_zero`·`general_fs`·`main_fs`·`easy_fs`)가 「끝남」 → 「낡음: 코드 판 변경」** — §16.6 ② 와 같은 피할 수 없는 결과(F2 가 evaluate 코드를 고치므로). 점수·줄은 다시 돌려도 같게 재현됨(닫힌 책 골든 — results·bundle·params 본문 키 불변). ~~`[compat]` 는 선언하지 않음~~(→ D2-0506 ① 로 바뀜 — §20.1 ⑩)(§16.6 ① 의 이유가 그대로 — 낡음을 낮추는 선언은 사람 결정). 그 밖 단계 상태는 같음(작업 트리에 주 트리의 `config.local.yaml` 이 없어 `pilot_pdf` 한 단계가 달라 보인 것은 이 변경과 무관).
- **수용 시험(구현자 자기 시험 `tools/eval/tests/test_eval_forms.py` — 정식 판은 test-engineer)**: EV-14 `test_ev14_*` · EV-15 `test_ev15_*` · EV-16 `test_ev16_same_input_same_bytes_and_seed_changes_only_sheet` · EV-17 `test_ev17_sealed_tier_pool_is_rejected_and_nothing_written`(+ `test_sheet_candidates_subset_of_pool_and_no_mark_in_rows`) · EV-18 `test_ev18_forms_artifact_has_no_text_columns`(+ postcheck `eval.forms_no_text` 음성 대조) · EV-19 `test_ev19_*`(손계산 대조·빈 칸·핀·시트 불일치) · EV-20 `test_ev20_*`(표지 없음 → 닫힌 책 골든과 같은 바이트·measures 이름, 표지 있음 → `subscores` n 합) · EV-21 `test_ev21_dropping_one_form_line_is_caught_as_forms_incomplete`. 그 밖: postcheck 음성 대조(복사본을 망가뜨려 `eval.forms_recompute`·`forms.covers_suite`·`entry.required_fields`·`forms.rule_known`·`eval.forms_no_text`·`eval.sheet_pool_open`·`sheet.fields`·`eval.sheet_recompute`·`check.fields`·`eval.formcheck_recompute`·`eval.subscores_recompute` 가 잡음)·같은 열쇠 재사용·남은 임시 폴더·표본 실행·전수 조사(실패를 한 번에 모아 알림).
- **D2-0502 「실제 사건 적용」**: 계약 문안(§18)에 이 하위 점수의 정의가 없어 **구현하지 않음**(계약 안건). 실측(읽기만): id-registry-v01 승인판(a2c512702d56)의 019 보존 기록 752 = `case_reserve` 500 + `group_closure` 236 + `follows_doc` 16. 그중 형사(`src.caseField = 2`, 코드표 data-docs-2026-10-17 §338)는 **288**(`case_reserve` 153 + `group_closure` 126 + `follows_doc` 9, 사건 288개·모두 `caseNm`·`facts`(사실)·`disposalform`·`assrs` 있음, 참조조문 `relateLaword` 있음 282, 인용 선례 `qotatPrcdnt` 있음 138). 평가에 쓸 몫이 `case_reserve` 만인지(153) 세 사유 전부인지(288)는 계약이 정할 일.

## 20. 표지 배선(D2-0506) · 「실제 사건 적용」 하위 점수(사람 결정 D2-0502 · D2-0506 ②, 2026-11-16 — 배선은 끝, 실제 사건 적용은 계약 문안만·구현은 다음 회차)

> 근거: 장부 D2-0502(019 판결서 보존 몫의 형사 판결 → 죄명·적용 조문 집합 F1, 학습 T5·T8 과 같은 판정자) · D2-0506 ①(eval `[compat]` — 표지 입력이 없으면 evaluate 바이트 같음, 기준점 여덟 「끝남」 유지) · D2-0506 ②(019 형사 보존 기록 **288건 전부**). 봉인 도구 pbench·봉인 묶음은 고치지 않음(D2-0475·D2-0490). 2026 시행 기출 본문은 옮기지 않음. 이 절의 수치는 모두 ㉠(2026-11-16 이 절 작성자가 승인 산출물을 읽기만 해서 셈 — 스크립트는 남기지 않음, 같은 셈은 구현 회차의 measure 가 다시 냄).

### 20.1 표지 레시피 배선(§18·§19 — 끝, 실행은 사람)

**① 배선한 것**(`recipes/police/recipe.yaml`, 흐름 `flows/research.yaml` 의 uses 에 둘 다):

| 단계 · run | 명령 | 입력 | 설정 | 출력 |
|---|---|---|---|---|
| `eval_item_forms` · `round1` | `forms` | `qa` = 기출 2022~2025 반입·2026 반입·KBL·KCL 반입(`@approved` 넷) · `pool` = `suite-tune-v0`·`suite-tune-pool-v0`(`@approved`, tier main) | `item_forms` ← config `eval.item_forms` | `item_forms` → `item-forms-round1` · `form_sheet` → `form-sheet-round1` |
| `eval_item_forms_check` · `round1` | `formcheck` | `forms` = `item-forms-round1@approved` · `sheet` = `form-sheet-round1@approved` | `item_forms` ← config `eval.item_forms` | `form_check` → `form-check-round1` |

- 1판 시트 = 기출 열린 개발 몫(804 문항 ㉠ = 299 + 505 — 후보 사례 87 · 그 밖 717 ㉠, `cf-1` 을 도구 규칙 모듈로 다시 돌려 셈)에서 config `eval.item_forms.sheet_per_stratum` 의 층 크기대로(행 수는 산출 measure `eval.sheet_strata`). KBL·KCL 은 `pool` 에 문항이 없어 층이 생기지 않음(도구 `pool_candidates` — 원천에 후보가 하나라도 있어야 층). 표지 줄은 네 반입 전부(2026 반입 포함 — 최종 묶음 문항을 id 로 이어야 하므로; 산출에 글 없음).
- **2판**(KBL·KCL 열린 평가 묶음이 생긴 뒤): 같은 단계에 run `round2`(같은 `qa`, `pool` = KBL·KCL 열린 묶음 — 출력 `item-forms-round2`·`form-sheet-round2`)와 확인 단계 run `round2` 를 더함. 지금은 레시피 주석. 양식 자리·핀은 지금 config 값 하나(§19 ⑥) — **2판 전에 판별 키로 갈라야 함**(⑦ — 그대로 2판 값을 적으면 1판 결과가 「낡음」으로 남음).

**② 실행 명령**(사람 — `pmodel` 만):
1. `pmodel run eval_item_forms --limit 500` (표본 — 기록 id 순 앞 500 만 표시; 표본 먼저 규칙) → `pmodel show eval_item_forms` 로 measure `eval.forms_counts`·`eval.sheet_strata` 확인.
2. `pmodel run eval_item_forms` (전체 — 약 10초대 ㉢ §19) → `pmodel show eval_item_forms`.
3. `pmodel decide` — `item-forms-round1`·`form-sheet-round1` 승인(뜻: 「이 표지와 시트를 확인 대상으로 삼음」 — ④).
4. 시트 판정: `form-sheet-round1` 산출 폴더의 `rows/`(사람이 보는 칸)와 양식 `form/judgments.tsv` 를 작업 폴더로 복사해 `case_judgment`(사례·아님·모름)·`type_agree`(맞음·아님·모름)·`reviewer` 를 채움(사람 시간 — §18.5). 판정 기준 문구는 시트 머리(`sheet.json.guide`).
5. `config.local.yaml` 에 `eval.item_forms.judgments_path`(작업 폴더 기준 상대 경로)·`judgments_sha256`(채운 파일의 sha256) 를 적음.
6. `pmodel run eval_item_forms_check` → `pmodel show eval_item_forms_check`(`check.json` 의 `precision`·`miss`·`meets` — 1판은 원천별 기준만, §18.12).
7. `pmodel decide` — `form-check-round1` 승인. `meets` 가 거짓이면 표지 승인을 물리고(revoke) 규칙을 `cf-2` 로(§18.5 ④).

**③ 양식 자리를 적으면 표지 단계가 「설정 변경」으로 보일 수 있음** — spine 의 실행 정체(run_key)는 run 파라미터 전체로 보고 `item_forms` 는 config 한 덩이로 넘어가서, 5 의 값이 `eval_item_forms` 의 파라미터도 바꿈. 표지·시트 산출의 정체성(content_id)에는 양식 칸이 들지 않으므로(§19 — `formsflow.resolved_body` 가 역할별 칸만) 다시 돌리면 같은 산출이 나옴. **구현 안건(eval 다음 회차 또는 spine)**: `forms` 명령에 `item_forms` 의 시트 칸만 넘기는 길(예: 파라미터를 `sheet_sizes` 로 가름) — spine 의 `cache_ignore` 는 최상위 이름만 받아 점 경로로 뺄 수 없음(`recipe.py` run_key 파라미터 계산).

**④ 승인의 두 뜻(§18.5 ③ 고침)** — spine 별칭은 `approved`·`gate_passed`·`v<N>` 뿐이고, `v<N>` 은 표본 실행도 번호를 받아(㉠ `ingest/police-whitepaper-raw` v4 가 표본) 표본 먼저 규칙과 부딪힘. 그래서 확인 단계는 `@approved` 를 받고, 표지 승인은 「확인 대상으로」 뜻이 먼저 옴. **하위 점수를 내는 배선(evaluate 의 `forms` 입력)은 `form-check-round1` 이 기준을 넘고 승인된 뒤에만** 함(⑤).

**⑤ 평가 단계에는 잇지 않음** — `baseline_*` 여덟 단계에 `forms` 를 이으면 그 run 의 파라미터가 바뀌어 끝난 기준점이 「낡음」이 됨(`[compat]` 는 같은 파라미터의 코드 판만 덮음). 기준점의 하위 점수는 **결과 줄과 표지 산출을 문항 id 로 이어 다시 세는 일**이라(같은 `subscores.py` 함수 — 모델을 다시 돌릴 필요 없음) 보고 단계(verdict 재정의 회차 — verdict.md §12)가 맡는 것을 추천(안건 — 영향 목록 ⑨). 최종 평가 단계(아직 레시피에 없음)는 처음부터 `forms` 를 받게 짓음.

**⑥ §19 「계약 초안과 달라진 곳」 반영** — ①(산출 역할 이름)·③(row_id·층 이름·`src_type` 칸)·④(머리 칸)는 §18.4 문안에, ⑤(measure 이름·표지 입력이 있을 때만)는 §18.6 에, ⑥(오류 이름 쓰임)은 §18.8 표에 고쳐 적음. ②(시트는 `pool` 이 있을 때만 — `[[produces]]` 는 평범한 선언), ⑦(`suite`·`position`·`bootstrap_n` 은 모델상 선택, evaluate precheck 가 필수 검사), ⑧(새 파라미터 `qa`·`pool`·`forms`·`sheet`·`item_forms`·`forms_seed`, `limit` 의 뜻)은 tool.toml 이 정본(문안은 §19 를 가리킴). ⑨ 수 고침: 열린 개발 몫 후보 「88/805」 → **87/804**(§18.3). ⑩ §19 의 「`[compat]` 는 선언하지 않음 · 기준점 여덟 낡음」은 **D2-0506 ① 로 바뀜** — tool.toml `[compat] compatible_from = 1 · commands = ["evaluate"]`, 기준점 여덟 「끝남」 유지.

**⑦ 판별 양식 키(감사 EW1 — 2판 전 구현 안건, 1판 실행은 막지 않음)** — 확인 단계 run 이 config `eval.item_forms` 덩이 전체를 받으므로, 2판의 양식 자리·핀을 같은 두 칸에 덮어 적으면 1판 확인 단계가 「낡음: 설정 변경」이 되고 다시 돌려도 2판 양식을 읽어 `judgments_mismatch` 로 실패함(행 번호에 문항 지문 — 1판 재현 불가). 고칠 길(eval 구현 회차 + config 키 — 시험 `test_p1_close_te.py` 선언 집합 동반): 판마다 키 `eval.item_forms.judgments.<run>.{path, sha256}` 를 두고 레시피 run 마다 자기 판 키만 넘김 + 도구 파라미터를 「시트 칸」(forms)과 「판정 칸」(formcheck)으로 가름(③ 과 한 회차). 그 전까지는 1판만 돌림.

**⑧ 호환 선언 범위(감사 EW2 — 사람 결정 D2-0523 으로 정해짐)** — `[compat]` 의 commands 는 `evaluate` 뿐이라, 표지 두 단계를 돌린 뒤 eval 소스가 바뀌면(실제 사건 적용 구현 C1·C2 등) 두 단계가 「낡음: 코드 판 변경」이 됨. C1 병합 전에 `forms`·`formcheck` 를 호환 선언에 더할지 사람 결정(D2-0506 ① 선례 — 추천: 더함, 조건은 표지·시트 바이트 같음을 시험으로 증명). **→ 정해짐(2026-11-17 사람 결정 D2-0523 — 추천대로 더함)**: tool.toml `[compat] commands = ["evaluate", "forms", "formcheck"]`(`compatible_from = 1` 그대로). 조건: eval 소스를 바꾸는 회차(C1·C2 등)는 표지(`item_forms`)·시트(`form_sheet`)·확인(`form_check`) 산출이 고치기 전과 바이트 같음을 시험으로 보임 — 못 보이면 그 회차가 commands 에서 `forms`·`formcheck` 를 빼서 두 단계를 「낡음」으로 둠(`compatible_from` 은 evaluate 와 같이 쓰는 값이라 올리지 않음 — 올리면 기준점 여덟도 낡음, runner 는 `compatible_from` ≤ 옛 판 ≤ 지금 판이면 호환으로 봄).

**⑨ 남은 잠재 결함(기록)** — 시트 후보에서 오염 대조 산출(`contam-v01`)이 찾은 「봉인 성분과 충돌한 개발 문항」을 빼는 규칙이 없음(감사 EW15 — 1판 seed 0 에서 실제로 뽑히는 것 0 ㉢ 감사; 2판·새 seed 전에 forms 의 후보 거름에 더하는 것을 구현 안건으로) · `evaluate` 가 표지를 받을 때 `form_check` 통과를 기계로 확인하지 않음 — 승인을 물리는 사람 규율에 기댐(감사 EW16; 기계 확인은 evaluate 에 `form_check` 선택 입력을 더하는 다음 판 안건).

### 20.2 실제 사건 적용 — 한 줄 요약

> **〔2026-11-19 사람 결정 D2-0544 ① — §21 이 이김〕** 이 묶음은 **2차 결과(사전 등록)** 셋 가운데 하나가 됐습니다(옛 「판정 밖 보조·하위 점수」). 명령·타입 이름은 구현 전이라 §21 의 일반형으로 합칩니다 — `cases` → `heldsuite`(과제 `case`), `caseeval` → `heldeval`, `case_suite` → `held_suite`, `case_results` → `held_results`. 규칙 `rc-1`·재료·프롬프트·정답·노출 표시·두 열·통계(20.3~20.6)는 그대로입니다.

eval 에 명령 둘을 더한다 — **`cases`**(보존 레지스트리 + 019 반입 기록 → 실제 사건 문항 묶음 `case_suite`; 엔진 없음)와 **`caseeval`**(그 묶음을 모델에 생성형으로 물어 `set-f1-1` 로 채점 → `case_results`). 과제는 둘 — **죄명**(`case_charges`)·**적용 조문**(`case_articles`). 프롬프트는 원천이 적어 둔 **기초사실 칸**만. 정답 죄명·조문이 프롬프트에 그대로 있는 문항은 빼지 않고 표시해 **「전체」·「노출 제외」 두 열**로 보고. 보기 고르기 하위 점수(§18)와 섞지 않고 따로 한 묶음으로 보고.

### 20.3 재료와 선택 규칙 `rc-1`

| 항목 | 값 |
|---|---|
| 보존 레지스트리 | `art://pbench/id-registry-v01@v2`(= `a2c512702d56`, 승인 별칭과 같은 판 — 생성 도구 셋이 쓰는 판 고정과 같은 꼴; 레지스트리가 새로 승인돼도 이 묶음은 그대로) |
| 반입 기록(역할 `case_qa`) | `art://ingest/aihub-019-qa@approved`(= `b4891246465c` — 위 레지스트리를 지은 입력 `qa_domain` 과 같은 판 ㉠ manifest parents). 실행 때 레지스트리 parents 에 이 content_id 가 없으면 `cases_input_mismatch` |
| 고르기 | 레지스트리 단위 가운데 `source = aihub_019` (사유 `case_reserve`·`group_closure`·`follows_doc` 모두 — D2-0506 ②) ∧ 기록의 원천 칸 `metadata.src.caseField = "2"`(형사 — 코드표 data-docs-2026-10-17 §C1) |
| 셈 ㉠ | 019 보존 기록 752 = 500 + 236 + 16 → 형사 **288** = `case_reserve` 153 + `group_closure` 126 + `follows_doc` 9. 레지스트리 묶음(`group_id`) 251개(가장 큰 묶음 3 기록, 둘 이상인 묶음 36) |

- **원천 칸 먼저(규칙 판정자 원칙)**: 형사 여부·죄명·조문 모두 원천이 적어 둔 칸(`caseField`·`caseNm`·`relateLaword`)이고, 제목·본문 휴리스틱은 쓰지 않음.
- **학습 쪽 경계(확인 ㉠)**: 288 의 판결 원문 문서 287(나머지 1 은 반입 때 `doc_ref` 미해결)은 승인된 019 정제 산출(`aihub-019-clean` `1348dd71beb3`)에서 **문서 전체가 보존 표시**(`pmodel__prep__reserved_item` 이 [0, 문서 끝])라 학습 뷰에 없음 — 정제가 읽은 레지스트리 `id-registry-study-v0` 의 019 보존 752 가 v0.1 과 같은 기록이고 288 이 모두 그 안. 문항 기록 자체는 trainset 경계 B1 이 뺌. 그러므로 이 하위 점수는 **원문을 보지 않은 사건**에 대한 적용(문항 `exposure.source_text` 의 뜻으로 `held_out`, 미해결 1 은 `unknown`). 다른 원천(판례 원문·형사법 판례 문답)에 같은 사건이 있으면 레지스트리 묶음 닫기(`group_closure`)가 이미 끌어옴.

### 20.4 문항 — 프롬프트·정답·노출 표시

- **프롬프트(사실 칸)**: 원천 칸 `metadata.src.facts.bsisFacts`(기초사실 — 원천 설명서상 문장당 ≤245자 × 최대 20, data-docs §C1)의 문장들을 줄바꿈으로 이음(반입이 이미 NFC). 문서 머리·사건명 줄·주문·이유(법령의 적용 — 조문이 그대로 있음)는 칸에 없으므로 「사실 구간만」(trainset §5 T5)이 칸 선택으로 지켜짐. **판결 원문에서 구간을 잘라 내지 않음**(원문 경계 휴리스틱을 쓰지 않음 — 원문을 자르면 「법령의 적용」 구간이 섞일 위험). 길이 ㉠: 중앙값 약 750자, 최대 4,884자, 빈 칸 3.
- **정답**: 죄명 = `caseNm` 글 그대로를 `set-f1-1`(charge) 의 가름·정규화(`pmodel_verify.norms.item_keys` — 쉼표·읽점·쌍반점으로 가르고 공백을 뺀 열쇠)에 넘김 · 적용 조문 = `relateLaword` 목록을 `set-f1-1`(article) 의 `article-1` 열쇠로. 정답을 따로 고쳐 쓰지 않음 — **학습 T5·T8 과 같은 함수가 같은 정답을 만듦**(검증기 판 = 결과에 기록).
- **채점할 수 없는 것(셈 — 조용히 빼지 않음)** ㉠: `facts_missing` 3(두 과제 모두) · `articles_missing` 6(`relateLaword` 없음 — 죄명 과제는 채점) · `articles_unparsed` 1(열쇠 0). ⇒ 채점 문항 **죄명 285 · 적용 조문 278**. 사유별 수는 `case_suite.json.excluded` 와 measure 에.
- **노출 표시 `answer_in_prompt`**(trainset T5 의 규칙과 같은 꼴): 죄명 — 정답 열쇠 가운데 **하나라도** `key_norm(프롬프트)` 안에 그대로 있으면 참(죄명 수와 무관) · 조문 — 정답 조 열쇠와 `article_keys(프롬프트)` 가 하나라도 겹치면 참. 학습은 강화학습에서 빼지만 평가는 **빼지 않고** 표시만 하고 두 열로 셈(아래 20.6). ㉠ 죄명 76/285(26.7%) · 조문 3/278.
- **알려진 정답 잡음(고치지 않고 적음)** ㉠: `caseNm` 안 괄호 속 쉼표(「…위반(야간,공동협박)」 등) 22건은 가름 규칙이 괄호 안에서도 갈라 한 죄명이 두 열쇠가 됨 · 「(인정된죄명:…)」·「(예비적죄명:…)」 이 붙은 사건명 · 죄명이 아닌 항목(「부착명령」 10·「치료명령」 3·「보호관찰명령」 1·「배상명령」 꼴 — 「배상명령신청」 7 등 ㉢ 감사) · 조문 정답에 절차 조문이 흔함(가장 흔한 집합 = 「형사소송법 제364조」 30건). 모델 답과 정답이 같은 함수를 거치므로 채점은 일관되나, 고치려면 **검증기 새 판**(vf-n — 학습 보상도 같이 바뀜)이라 trainset·rl 계약 안건으로 넘김(영향 목록 ⑥).

### 20.5 렌더·디코딩(§14.1·§14.2 그대로 — 등록부 선언에서 읽음)

- **지시문**(규칙 파일에 바이트 고정 — `rules/case_rules.json`, sha256 을 묶음 머리에): 죄명 「다음은 형사 판결의 기초사실입니다. 이 사건에서 피고인에게 적용된 죄명을 모두 적으세요. 마지막 줄에 `답: <죄명>, <죄명>` 꼴로 씁니다.」 · 조문 「… 이 사건에 적용된 법령 조문을 모두 적으세요. 마지막 줄에 `답: <법령 이름> 제<n>조, …` 꼴로 씁니다.」 — 답 꼴은 검증기 `set-f1-1` 의 `ANSWER_FORMAT` 과 같음.
- **`render-5`**(`chat_template = none` — base·학습 중 체크포인트): `지시문 + "\n\n" + 기초사실 + "\n답:"` 를 이어쓰기 프롬프트로, 첫 줄바꿈까지 생성 → 채점 글 = `"답:" + 생성`. **`render-6`**(`from_tokenizer` — 지시 모델·SFT 뒤): 사용자 턴(지시문 + 기초사실) + 도움말 머리(+ 생각 끔 표지), 모델이 쓴 답 전체를 `answer-line-1`(마지막 `답:` 줄, 생각 구간 지움)로 읽음. 렌더 번호 4 는 easy 채팅 틀 몫으로 남김(§14.1).
- **디코딩**: 탐욕 1회(§14.2), 최대 생성 길이는 규칙 파일의 상수(구현자가 정답 줄 최장 길이를 재서 그 두 배 이상으로 — 세부 구현값이라 config 에 두지 않음). 잘림 비율·답 줄 없음 비율을 measure 로.
- **few-shot 없음**(이 판) — 예시를 보존 몫에서 떼면 시험 문항이 줄고, 학습 몫에서 가져오면 새 입력·겹침 검사가 필요. base 모델의 형식 실패(답 줄 없음)는 `format` 칸으로 따로 셈(정답률과 섞지 않음).

### 20.6 점수·통계·보고 형식

- **문항 점수** = `set-f1-1` 의 score(F1, 0~1) · **정확 일치** = match(F1 = 1). 답 줄 없음 = 0점이고 `no_answer_line` 으로 따로 셈.
- **과제마다 두 열**: 「전체」(채점 문항 전부)와 「노출 제외」(`answer_in_prompt` 거짓만). 보고 표는 두 열을 늘 함께 — 해석은 「노출 제외」를 앞에 둠(설계 범위 안의 결정: 학습 쪽이 강화학습에서 빼는 것과 뜻을 맞추면서, 문항을 버리지 않아 288 전부라는 결정(D2-0506 ②)을 지킴).
- **통계**: 평균 F1 — **묶음 붓스트랩**(묶음 = 레지스트리 `group_id` 251, 반복 수 config `eval.bootstrap_n`, 시드 `ci_seed`, 백분위 95%) · 정확 일치 비율 — Wilson 95%(verdict `wl-1` 사본 — §18.6 과 같은 `stats.py`). 평균 F1 은 0/1 이 아니라 Wilson 을 쓸 수 없어서 붓스트랩, 정확 일치는 0/1 이라 Wilson(§14.4 의 「작은 표본 비율은 Wilson·베타」와 같은 원칙).
- **우연 수준**: 「가장 흔한 정답 집합을 늘 답함」의 기대 F1(trainset 우연 정답률과 같은 식) — **분모 = 그 과제의 채점 문항**(묶음 안 값, `case_suite.json.chance`). 값은 measure 가 정본(최빈 집합 ㉠: 죄명 「사기」 18건 · 조문 「형사소송법 제364조」 30건 — 둘 다 0.1~0.25 사이). 보고 표의 열로.
- **하위 행**(참고 — 작은 표본): 사유(`case_reserve` / `group_closure`·`follows_doc`) · 심급(원천 칸 `trailField` 1심 120 / 2심 168 ㉠). 행마다 n 을 적고, 하위 행은 **정확 일치의 Wilson 구간과 평균 F1 점 추정만**(작은 표본에 붓스트랩을 쓰지 않음 — §14.4).
- **보고 표**(모델 하나 — `case_results` 에서 그대로):

| 원천 | 과제 | 열 | 문항 수 | 평균 F1 [묶음 붓스트랩 95%] | 정확 일치 [Wilson 95%] | 답 줄 없음 | 우연 수준 |
|---|---|---|---|---|---|---|---|
| 019 판결서(형사, 보존) | 죄명 | 전체 / 노출 제외 | 285 / 209 | | | | (measure) |
| 019 판결서(형사, 보존) | 적용 조문 | 전체 / 노출 제외 | 278 / 275 | | | | (measure) |

- **모델 비교 표의 열**(보고 단계 — verdict 재정의 회차): 「실제 사건 적용」 열 묶음 = 과제마다 평균 F1(노출 제외) · 짝 비교(B1 − B0)의 차이와 묶음 붓스트랩 구간(같은 문항·같은 렌더끼리만). §18.7 의 「사례 적용」(보기 고르기 꼴 표지) 열과 **합치지 않음** — 지표(F1 대 정답률)·과제(생성 대 고르기)가 다름.
- **표 밑 고정 문구**: ① 「실제 사건 적용」은 판결서의 기초사실(원천 칸)에서 죄명·적용 조문을 맞히는 생성형 과제이고, 정답은 원천의 사건명·참조조문 칸(원천 표기 잡음 포함 — 20.4) ② 판결 원문은 학습에서 문서째 뺐음(20.3) ③ 「노출 제외」 열은 프롬프트에 정답이 그대로 든 문항을 뺀 값 ④ ~~하위 점수는 판정·순위·종합 점수에 쓰지 않음(보고)~~ → 〔D2-0544 ①〕 2차 결과 — Holm 보정 대상 셋 가운데 하나, 종합 점수에는 쓰지 않음(§21.5) ⑤ 긴 여러 문서짜리 수사기록 읽기는 재지 않음(D2-0502 — 한계).

### 20.7 봉인 규칙과의 대조(pbench §18.12·§18.13 · spine §5.7)

| 물음 | 답 |
|---|---|
| 봉인 tier 를 여는가 | **아니오** — spine 은 입력 산출 폴더의 `access.json`(tier)으로 봉인을 가림(`recipe.py` 446행 `access.read_tier`). 입력 `id_registry`(`id-registry-v01/a2c512702d56` — `access.json` 없음 ㉠)·`qa_jsonl`(반입 산출 — 없음)은 tier 없는 산출이라 봉인 열기 결정(`opens_sealed`)이 걸리지 않음. `eval_suite` 는 받지 않음 |
| 019 보존 문항이 봉인 묶음에 들어 있는가 | **아니오** ㉠ — v0.1 묶음의 과제: `suite-final-heldout-v01` = 2026 기출 418(tier final_heldout) · `suite-final-aux-v01` = 기출 996(final_aux) · `suite-scored-v01` = 법령 조문번호 1,000(main). 019 과제는 어느 묶음에도 없음 |
| 봉인 묶음을 고치는가 | **아니오** — pbench·묶음 그대로. 새 묶음은 eval 이 짓는 별도 타입 `case_suite` |
| 이 묶음의 지위 | **열린 평가 묶음**(main 과 같은 지위 — 개발 중 반복 조회 가능). 레지스트리·반입 기록이 원래 열려 있어(trainset 도 읽음) 봉인할 수 없음. 그래서 결과는 ~~**판정 밖 보조**~~ 〔D2-0544 ①: 2차 결과(사전 등록) — §21.5〕이고 주 결과(~~2026 기출~~ 기출 1,414 — D2-0543 ①)에 합치지 않음(pbench §18.13 ③ 과 같은 규칙). 개발 중 쓰임은 **사람 결정 D2-0523(Q2-174 (가) 닫힘)** — **사용 규칙**: 이 묶음은 기준점(학습 전 모델)과 최종 후보(분석 계획 고정 때 적은 모델)에만 돌림. **후보 선택·설정 튜닝·체크포인트 고르기 등 「고르기」에는 쓰지 않음** — 고르기는 다른 열린 묶음(기출 개발 몫·main 등)으로. 봉인하지 못하는 묶음이라 도구가 막지 않고 규칙으로만 지킴(레시피에는 기준점·최종 평가 단계에만 이 묶음 run 을 둠 — 개발 평가 단계·탐침 단계에 두지 않음). 어긴 실행이 있으면 최종 보고의 이 하위 점수 옆에 「개발 중 조회됨」과 그 횟수를 적음. (나)(자유 사용)로는 언제든 바꿀 수 있으나 그 반대는 되돌릴 수 없음. 봉인이 필요하면 pbench 새 판이 019 보존을 봉인 tier 묶음으로 내야 함 — 지금 하지 않음(봉인 도구 수정 금지) |
| 2026 기출 | 쓰지 않음 |

### 20.8 새 명령·새 타입(초안 — types.toml·tool.toml 은 구현 회차에 시험과 한 커밋, §18.4 와 같은 방식)

| 명령 | 소비(역할: 타입) | 산출(역할: 타입) |
|---|---|---|
| `cases` | `registry`: id_registry · `case_qa`: qa_jsonl(019 반입 하나) | `case_suite`: **case_suite** |
| `caseeval` | `cases`: case_suite · `model`: checkpoint_hf 또는 `model_native`: checkpoint_native(정확히 하나) | `case_results`: **case_results** |

- 역할 이름: 입력 `cases` ≠ 산출 `case_suite`(§19 ① 의 규칙 — 같은 이름이면 spec 거부). 반입 입력은 새 역할 `case_qa`(하나) — 기존 `qa`(forms 의 여럿 입력, `many = true`)와 겹치면 [[consumes]] 역할 중복으로 거부되고 같이 쓰면 레시피가 목록을 요구함(감사 EW3). 레시피 consumes 의 역할 이름 = 파라미터 이름(spine).
- **case_suite** — files `case_suite.json`, `items/shard_{idx:06d}.jsonl.zst` · 줄 = `{id(= 반입 기록 id), task(case_charges|case_articles), group_id(레지스트리), reason(case_reserve|group_closure|follows_doc), prompt{facts}, expected[](원천 항목 목록), verifier{ref: "set-f1-1", args{item}, sha256}, answer_in_prompt: bool, src{trailField, judmnAdjuDe 연도}, exposure{source_text: held_out|unknown}}` · `case_suite.json = {rule: "rc-1", rule_sha256, verifier{ref, version, sha256}, inputs[{role, content_id}], counts{selected, by_reason{…}, scored{<과제>: n}, answer_in_prompt{<과제>: n}}, excluded[{id, task, reason}], chance{<과제>: {set, f1}}}` · checks `layout.case_shards`·`jsonl.parse_utf8`·`case.required_fields`·`case.order_by_id`(같은 id 는 task 순)·`case.header`(counts 합 = 줄 수 + excluded, 노출 표시 다시 셈과 같음) · requires `cases.verifier_known`(소비자 caseeval 이 아는 검증기 판·sha256 — precheck 와 같은 이름). 권리: 사실 글을 실으므로 `case_qa` 의 권리를 내림(carries); `registry` 는 기록(carries 아님).
- **case_results** — files `results.jsonl`, `bundle.json` · 줄 = `{item_id, task, prompt_hash, render, model_output, extracted, score, match, reason(null|no_answer_line|truncated), answer_in_prompt}` · `bundle.json = {derivation_key, case_suite_content_id, model_content_id, harness_version, render{id, chat_template_sha256, thinking}, decoding, verifier_version, scores{<과제>: {all: 칸, unexposed: 칸}}, rows{reason{…}, trail{…}}, chance, dropped_items[]}` · 칸 = `{n, mean_f1, mean_f1_ci[lo, hi], exact, exact_wilson[lo, hi], no_answer_line, truncated}` · checks `results.required_fields`·`results.order`·`case_results.items_match`(문항 id·과제 = 묶음 − dropped)·`case_results.bundle`(다시 셈과 같음).
- **precheck**: `inputs.registry_qa_lineage`(반입 기록 판이 레지스트리 parents 에 있음 — 아니면 `cases_input_mismatch`) · `inputs.registry_version`(`registry.json.version` 이 v0.1 이상 — 이름을 purpose 와 가름, 감사 EW5) · caseeval: `model.render_declared`(§14.1 안전망 그대로) · `cases.verifier_known`.
- **measures**: `eval.cases_counts`(고르기·사유별·채점·제외 사유·노출 표시 수) · `eval.case_scores`(과제 × 열 칸 사본) · `eval.case_format`(답 줄 없음·잘림 비율).
- **오류(recovery 재료)**:

| 이름 | 꼴 · 끝 코드 | 재료 |
|---|---|---|
| `cases_input_mismatch` | input, 2 | 「019 반입 기록의 판이 보존 레지스트리를 지은 판과 다릅니다(레지스트리 parents 의 content_id 앞 12자) — 레시피의 반입 기록 참조를 그 판으로 맞춥니다」 |
| `cases_empty` | input, 2 | 「보존 레지스트리에서 고른 형사 기록이 0 입니다 — 레지스트리 판과 원천 이름(aihub_019)을 확인합니다」 |
| `verifier_unknown` | input, 2 | 「묶음의 검증기 판을 이 평가 도구가 모릅니다 — 같은 판의 eval 로 묶음을 다시 짓습니다」 |

- `contract_version`: 새 명령 둘이라 evaluate 의 결과 바이트는 그대로 — `[compat]` 의 commands(`evaluate`·`forms`·`formcheck` — D2-0523)는 그대로 두고, 새 명령은 처음 판이라 호환 선언이 필요 없음. eval 소스 지문이 바뀌어 evaluate 를 쓰는 단계가 낡지 않는지 구현 회차에 전후 `pmodel status` 로 확인(D2-0506 ① 의 호환 선언이 덮는지).

### 20.9 레시피(구현 뒤 — 지금은 문안만)

> 〔2026-11-19 — §21.6 이 이김: 단계 이름 `eval_held_case`·`eval_held_baseline_case`, 명령 `heldsuite`·`heldeval`, 출력 `held-suite-case-v01`·`held-baseline-case`〕

`eval_cases`(명령 `cases`, run `v01`: `registry` = `art://pbench/id-registry-v01@v2`, `case_qa` = `art://ingest/aihub-019-qa@approved`, 출력 `case-suite-019-v01`) → 사람 승인 → `eval_case_baseline`(명령 `caseeval`, `each_model: {list: baseline.smoke_models, use: baseline}`, `cases` = `case-suite-019-v01@approved`, `model` = `art://ckpt/model-ckpt@gate_passed`, `bootstrap_n` ← `eval.bootstrap_n`, 출력 `case-baseline`). 표본 먼저: `pmodel run eval_cases --limit 50` → 전체. 새 config 키 없음(사람 값 없음 — 열의 선택·통계 방법은 이 절의 설계 범위 안 결정).

### 20.10 수용 시험(EV-22~EV-29 — test-engineer 몫)

> 〔2026-11-19 §21 보완 — 감사 S13〕 이 절의 옛 이름은 §21.11 머리의 대응대로 읽는다(`case_suite` → `held_suite`, `cases_input_mismatch` → `held_input_mismatch`). 새 시험은 EV-30~ (§21.11).

EV-22 고르기: 합성 레지스트리 + 합성 019 기록(형사·민사·행정, 사유 셋)에서 형사·019 만 뽑히고 사유가 실림 · EV-23 프롬프트 = `bsisFacts` 이음만(합성 기록의 `caseNm`·`relateLaword`·`dcss`·`disposalcontent` 고유 문자열이 프롬프트에 없음) · EV-24 정답 = 검증기 함수 결과와 같음(괄호 속 쉼표 합성 예 포함) · EV-25 노출 표시 양성(사실 칸에 죄명 하나) · 음성(없음) · 조문 열쇠 겹침 · EV-26 채점할 수 없는 셋(`facts_missing`·`articles_missing`·`articles_unparsed`)이 `excluded` 에 사유와 함께, 줄 수 + excluded = 고른 수 × 과제 · EV-27 `caseeval` — 가짜 모델 출력(정답 그대로·일부·답 줄 없음·생각 구간)으로 F1·match·`no_answer_line` 손계산 대조, 두 열의 n, 묶음 붓스트랩이 같은 시드에서 같은 바이트 · EV-28 반입 판이 레지스트리 parents 에 없으면 `cases_input_mismatch`, 아무것도 쓰지 않음 · EV-29 evaluate 바이트 불변(EV-20 과 같은 골든).

### 20.11 구현 회차와 영향받는 도구

| 회차 | 담당 | 할 일 |
|---|---|---|
| C1 | tool-builder eval · test-engineer | `cases`(규칙 파일 `rc-1`, 새 타입 `case_suite` — types.toml·tool.toml 한 커밋), EV-22~26·28. `[compat]` commands 에 `forms`·`formcheck` 를 더함은 D2-0523 으로 정해져 반영됨(§20.1 ⑧) — 이 회차는 표지·시트·확인 산출 바이트 같음 시험을 더함 |
| C2 | tool-builder eval · test-engineer | `caseeval`(렌더 `render-5`·`render-6`, 탐욕 생성 — hf 엔진, 검증기 `set-f1-1` 은 trainset·qagen 과 같은 방식으로 **`_vendor/pmodel_verify` 기계 사본**(설계 §2.3 규칙 1)을 쓰고 `verifier{ref, sha256}` 를 묶음·결과에 적어 학습 T5·T8 과 같은 함수임을 지문으로 보임 — 감사 EW4), `case_results`, 붓스트랩·Wilson, EV-27·29 |
| 배선 | contract-designer | 20.9 |
| 보고 | verdict 재정의 회차(Q2-149 ①) | 「실제 사건 적용」 열 묶음·표 밑 문구(20.6) |

**영향받는 도구 목록**: ① eval(명령 둘·타입 둘·규칙 파일) ② `pmodel-verify` — 고치지 않음(기계 사본만; 판·sha256 은 결과에 기록) ③ pbench — **영향 없음**(봉인 도구 그대로; 레지스트리를 읽기만) ④ ingest — 영향 없음(원천 칸을 이미 실음) ⑤ prep — 영향 없음(원문 보존 표시는 이미 됨 ㉠) ⑥ **trainset**(구현 회차 4 의 T5) — 프롬프트를 같은 원천 칸 `facts.bsisFacts` 로 짓기를 추천(계약 §5 T5 「사실 구간만」을 칸 선택으로 지킴 — 판결 원문 자르기는 「법령의 적용」 구간이 섞일 위험); 정답 잡음(20.4)을 고치는 검증기 새 판은 trainset·rl 계약 안건 ⑦ verdict(보고 표 열 — 재정의 회차) ⑧ spine — 영향 없음(새 별칭·새 tier 없음) ⑨ verdict 재정의 회차 — 기준점 하위 점수(§18)를 결과 줄 + 표지 산출로 다시 세는 일(20.1 ⑤).

### 20.12 v1 에서 가져온 것 · 버린 것(D2-0054)

- **읽은 곳**(㉠ 2026-11-16 grep — 읽기만): `dsm/` 에서 `caseNm`(019 사건명 칸)을 쓰는 곳 0 · 「죄명」은 `dsm/pipeline/stages/s03_augment/_s03lib/derive.py`(죄명표로 보기 오답을 짓는 일 — 282·394·606행)와 합성 사건기록 `casesynth.py` 뿐 — **판결 사실에서 죄명·조문을 맞히는 생성형 평가는 v1 에 없음**. D2-0502 의 「019 VL 형사 293」은 장부 원문 ㉡(원천 검증 분할).
- **가져온 것**: 없음(과제 꼴은 선행 연구 LawBench·LBOX OPEN 의 죄명·법령 예측과 같은 갈래 — trainset 계약의 선행 연구 표).
- **버린 것**: 원천 검증 분할(293)을 평가 몫으로 쓰는 것 — v2 는 사건 단위 보존 몫(레지스트리)을 씀(D2-0502). v1 합성 사건기록(CaseQA) 점수(D2-0500).

## 대기 안건 — 출처별 점수 보고(사람 결정 D2-0446 ①, 2026-11-12 — 계약 미작성)

최종 평가에 사람 저작 문항과 생성 문항(사람 전수 검수 통과분 — 별도 봉인 묶음)이 함께 들어감(D2-0445·D2-0446, 생산자 계약 `docs/tools/pbench.md` §20.3 ⑩·§20.4). eval·report 다음 판이 지을 것 — 목록의 정본은 pbench.md §20.18 「eval 쪽 안건」(여기 옮기지 않음): 표마다 **사람 저작만 · 생성만 · 혼합** 세 행을 늘 함께, 문항 `item_origin` 의 보고 갈래(`human`·`derived` = 사람 저작, `generated` = 생성), 생성 모델(판)별 하위 행, 묶음 bootstrap 의 묶음 = 문항 `group_id`, 개발 묶음 결과에서 봉인 성분과 충돌한 문항(`contam.dev_conflicts`)을 뺀 열.

## 21. 최종 평가 넓히기 — 학습 차단 목록 확장 · 떼어 둔 몫 평가 묶음 · 보고 체계(사람 결정 D2-0543 · D2-0544 · D2-0545~D2-0549, 계약 문안 2026-11-19 · 보완 회차 2026-11-19 — 구현 대기)

> 근거: 장부 D2-0543(기출 1,414 주 분석 · 「보조 1,000 포함 여부」 닫힘 · 새 갈래는 따로 추가하고 봉인 묶음은 그대로)·D2-0544 ①~⑦, 조사 문서 `docs/research/2026-11-19_final-eval-expansion.md`. 봉인 도구 pbench·derive 의 코드·tool.toml 은 고치지 않는다. 2026 기출 문항 내용은 옮기지 않는다. 수치 표기: ㉠ = 이 회차가 승인 산출물을 읽기만 해서 셈(2026-11-19 — 보존 목록 v0.1 `a2c512702d56` 단위, 차단 목록 v0.1 `c071258a33a6` 머리) · ㉡ = 조사 문서·계약 원문에서 읽음(구현 회차의 measure 가 다시 셈 — 다르면 measure 가 정본).
>
> **보완 회차(2026-11-19 — 감사 `docs/reviews/2026-11-19_eval-s21-audit.md` S1~S18 · 사람 결정 D2-0545~D2-0549 반영)**: 열린 결정 Q2-185~188 은 D2-0545 ① 로 추천대로 닫혔다(§21.10). 고친 곳 — 질문 칸 읽기와 원천별 0 금지(S2 → 21.2.3) · `meta.qa` 없는 학습 기록의 차단 재료(S3 → mix.md §26) · 기한 계산 판정 시트·학습 산출 두 역할·15 규칙(S4·S5·S7 → 21.3.2 ⑥) · 계보 검사 범위(S6 → 21.3.3) · 법령 근거 찾기 묶음 번호(S8) · 재료 판 고정(S9 → 21.3.1) · 흔한 질문 열쇠 줄임(S10) · 묶음 여섯 폐포 시험(S11) · 생성 평가 묶음 자리와 양방향 근접 대조(D2-0546 → 21.2.7) · 갈래별 짝 학습 데이터 열과 망각 감시 층(D2-0547·0548·0549 → 21.5) · 수용 시험 문안(S13 → 21.11). 구현 회차로 넘긴 것은 21.8 끝 목록(S14~S18).
>
> **재감사 후속(2026-11-19 — `docs/reviews/2026-11-19_eval-s21-reaudit.md` S19~S27 · 장부 D2-0550~D2-0552)**: 판 고정 검사 둘의 판정 재료를 입력 산출의 resolved_config 입력 참조로(S19 → 21.3.3·EV-37·38) · HAE-RAE 반입 대기(S20·D2-0552 → 21.2.1·21.2.5·21.5·21.6·21.8 H0) · 형식 제약 학습 자료 계약의 전제(S22 → 21.5 고정 문구) · 생성 평가 세 갈래와 짝 학습 데이터·백서(D2-0550·D2-0551 ① → 21.2.3·21.2.7·21.5·21.6) · `gennear` 두 시점 run(S27 → 21.6) · mix §26 이름 오기(S24 ①③). 나머지는 21.8 끝 표(S23~S27).

### 21.1 한 줄 요약

eval 에 명령 셋을 더한다 — **`trainblock`**(외부 벤치 문항과 새 평가 묶음 문항 → **덧붙는 학습 차단 목록**, 파생 층만) · **`heldsuite`**(이미 학습에서 빠진 몫 → 규칙 채점 생성형 평가 묶음 `held_suite`, 과제 여섯) · **`heldeval`**(묶음 → 모델 생성·규칙 채점 결과 `held_results`). §20 의 `cases`·`caseeval` 은 구현 전이라 이 둘로 합친다(§20.2 머리 표시). 〔보완 2026-11-19〕 넷째 명령 **`gennear`**(사람 결정 D2-0546 — 생성 평가 문항과 학습 문답의 근접 대조 → 근접한 학습 기록을 빼는 덧붙는 차단 목록, 21.2.7)를 더한다. 본 학습 혼합은 `blocklist_add` 목록에 새 차단 목록 둘을 더하고(mix.md §18.1), **`meta.qa` 가 없는 학습 기록도 대조되게 차단 재료 읽기를 넓힌다**(mix 판 8 문안 — mix.md §26, 감사 S3; 처음 문안의 「mix 는 고치지 않는다」를 이것으로 바꿈 — 본 학습 mix run 이 아직 배선 전이라 낡는 단계 없음).

### 21.2 학습 차단 목록 확장(D2-0544 ⑤)

#### 21.2.1 지금 상태

- 승인된 차단 목록 `blocklist-v01`(`c071258a33a6`)의 외부 입력은 기출 2022~2025 반입 · 기출 2026 반입 · KMMLU-Redux 반입 셋뿐이다 ㉠(`blocklist.json.inputs` 의 `external` 셋). 머리 ㉠: `norm-1`, 층 = id 98,331 · 파생 28,393.
- **문서·사람 저작 학습 문답 쪽**은 이미 대조된다: 정제 교차 단계(prep `cross` → `clean-marks`)의 평가 입력 `eval_qa` 가 기출 둘과 반입된 외부 벤치 7종(KBL·KCL·KoBBQ·kosimpleqa·KMMLU-Redux·KMMLU-Pro·koifeval)을 받아 평가 겹침 표시를 남기고(prep.md §17.7), mix 는 그 표시(뷰 원인 `eval_overlap`)로 문서를 뺀다 ㉡(레시피 prep cross run · mix.md 문서 거름).
- **비어 있는 곳**: 차단 목록 파생 층(질문 · 질문 + 정답 열쇠)은 **학습 기록**(생성 문답·규칙 문답·지시학습·강화학습 과제)을 거르는 자리인데, 7종 벤치와 새로 들일 벤치(HRM8K·MMLU-Pro·KITE·SNU Ko-IFEval · 〔재감사 S20 — D2-0552〕 HAE-RAE)의 열쇠가 없다(조사 §0-1 과 같은 사실). 새로 들일 벤치는 문서 쪽 대조에도 없다(→ 21.2.5).

#### 21.2.2 선택지와 낡음 영향

| | (a) pbench `final` 재실행 — `external` 에 벤치를 더함 | (a′) pbench `holdout_dev` 새 run — 평가 목록 + 벤치 | **(b) eval 새 명령 `trainblock` → mix `blocklist_add`** |
|---|---|---|---|
| 고치는 것 | 레시피 입력만(봉인 도구 코드 그대로) | 레시피 run 하나 | eval 명령 하나 · 레시피 단계 하나 |
| 막히는 까닭 | ① 실행 열쇠가 바뀌어 봉인 단계 `holdout_v01` 이 「낡음」 — 다시 돌리면 산출 일곱(보존 목록 v0.1 · 봉인 묶음 둘 · 채점형 묶음 · 차단 목록 · 겹침 보고 · 근접 색인)이 모두 새 판이 되어 봉인 묶음 계보가 바뀜(D2-0543 「봉인 묶음 그대로」와 충돌) ② `final` 은 외부 원천의 `metadata.subset` 에서 시행 연도를 읽을 수 있으면 2022~2025 기출 갈래로 보고 gate 목록을 다시 구한다(pbench.md §20.21) — `subset` 에 연도가 적힌 벤치(시행 연도가 붙은 시험 기반 벤치라면 — 원천마다 확인 필요)를 넣으면 고정 기록 대조(`inputs.gate_ids_fixed`)에서 시작 전 거부되고, 연도가 없는 원천도 근접 중복 성분에 섞여 봉인 묶음의 성분·겹침 보고가 달라질 수 있음 ③ 벤치를 새로 들일 때마다 봉인 단계를 다시 돌려야 함 ④ 새 판을 승인하면 `@approved` 로 받는 `holdout_v01_gen` 이 낡고, `@v2` 로 판을 고정한 trainset·생성 도구와 mix 가 받을 v0.1 이 서로 다른 실행이 되어 mix `inputs.blocklist_parent`(같은 final 실행)와 어긋남 | ① `holdout_dev` 의 차단 목록은 id 층이 있어 mix `inputs.blocklist_add_derived_only` 가 거부 ② 「holdout_dev 의 차단 목록은 학습 차단 정본이 아님」(2026-11-11 거부 기록 — pbench.md §19.5·§20.21) ③ 새 벤치는 평가 목록(`id-registry-eval-v0`)에 단위가 없어 `inputs.external_registered` 거부 ④ 쓰지 않을 개발 묶음 둘(`suite_main`·`suite_pool`)이 따라 나옴 | 막히는 것 없음 |
| 낡는 단계 | `holdout_v01` 과 그 하류 | (쓸 수 없음) | **없음** — 새 단계·새 출력 이름(`blocklist-ext-v01`). 본 학습 mix 단계는 아직 배선 전. eval 소스가 바뀌어도 `evaluate`·`forms`·`formcheck` 는 `[compat]` commands 로 「끝남」 유지(구현 회차가 전후 `pmodel status` 로 확인 — §20.8 과 같은 조건). 지금 도는 생성(qagen_bulk_core_kci · sftgen_bulk_core_*)·규칙 문답 표본(trainset_cpt_*)은 입력이 그대로라 영향 없음 — 그 산출은 본 혼합에서 걸러짐 |

**추천 = (b)**(사람 결정 D2-0545 ① 「학습 차단 확장 = eval 새 명령」로 확정). 봉인 산출을 하나도 건드리지 않고, 학습 자료가 반드시 지나는 본 혼합(blend·sft·rl — mix.md §19.4.4 에서 `blocklist_add` 는 이미 필수·여럿·파생 층만)에서 집행된다. 〔보완 — 감사 S3〕 「전부 집행」은 혼합이 학습 기록마다 열쇠를 지을 수 있어야 성립한다 — 지금 mix 구현은 `meta.qa` 가 있는 기록만 열쇠를 지어(rl 의 외부 쌍만 예외), 일반 지시학습·선호 자료처럼 `meta.qa` 가 없는 기록은 대조되지 않는다. 그래서 mix 판 8 문안(mix.md §26 — 규칙 `bm-1`)이 `meta.qa` 가 없으면 대화의 사용자 발화로 열쇠를 짓고, 열쇠를 못 지은 기록은 넣지 않고 거부한다. 생성 도구·trainset 의 차단 입력(`blocklist-v01@v2`)은 그대로 둔다(바꾸면 진행 중 단계가 낡음) — 그 산출이 외부 벤치 질문을 다시 내도 혼합이 뺀다.

#### 21.2.3 `trainblock` 계약(규칙 `tb-1`)

| 칸 | 값 |
|---|---|
| 소비 | `bench_qa`: qa_jsonl, **여럿, 필수(≥ 1)**, 권리 싣지 않음(산출에 글이 없음 — 해시만), 행위 evaluate · `suites`: held_suite, 여럿, 선택, 제어 · 〔§34.1 정리 — TB1〕 생성 평가 묶음(②③④ — `held_suite` 꼴, 21.2.7 (가))도 `suites` 로 받는다 — `gen_suites` 역할은 두지 않음(한 역할 한 타입, spine FL-04) |
| 산출 | `blocklist`: blocklist(기존 타입 — 생산자 하나 더), provenance derived, parents 모두 `carries_rights = false`. **id 층 0 줄**(샤드 0 개), 파생 층만 |

1. **열쇠**: pbench.md §4.3 의 `question`(sha256(norm(질문)))·`question_answer`(sha256(norm(질문) + "␞" + norm(정답 글))) 그대로, 정규화 `norm-1`. eval 은 그 함수의 **기계 사본**을 갖고, pbench·mix 사본과 결과가 같음을 시험이 본다(v1 교훈: 쓰는 쪽과 읽는 쪽의 정규화가 한 글자 갈리면 차단이 조용히 0 — `dsm/pipeline/dsm_core/blocklist.py` 머리말). `title_answer` 는 만들지 않는다(이 입력에는 생산자가 따로 적은 제목 칸이 없음) — `key_rule` 은 앞 두 열쇠 글만.
2. **벤치 문항**: 입력 반입 산출의 **모든 기록**(평가에 쓰는 표본만이 아니라 원천 전부 — 예 KoBBQ 는 평가 표본 2,280 이 아니라 반입 기록 전부 ㉡; 원천 제외 표시가 있는 기록도 넣음 — 보수 쪽). 정답 글 = 기록의 정답 칸(보기 꼴이면 정답 보기 글 — pbench `final` 이 외부 문항에서 파생 줄을 짓는 읽기와 같은 읽기). 정답 글이 없는 꼴(지시 따르기 등)은 `question` 열쇠만 짓고 `no_answer` 로 셈.
   - **질문 글 읽기(보완 — 감사 S2)**: 질문 글 = `prompt.question` 이 비지 않은 문자열이면 그것, 아니면 **`prompt.instruction`**(지시문 칸 — 지시 따르기 벤치처럼 `kind = prompt_only` 이고 질문 칸이 빈 기록; ㉡ 감사: 승인된 `bench-koifeval-qa` 342 기록 모두 질문 칸 null·글은 지시문 칸), `kind = dialogue` 는 첫 사용자 발화(mix.md §26 규칙 `bm-1` 과 같은 읽기). 둘 다 비면 열쇠 없이 셈 — 원천 제외 표시가 없는 기록은 `no_question`, 있는 기록은 `no_question_excluded`(qa_jsonl 규약상 제외 없는 기록은 둘 중 하나가 비지 않음 — types `qa_jsonl` 머리 주석). mix 쪽도 학습 기록의 같은 자리(사용자 발화)를 읽어야 대조가 성립한다 — mix.md §26.
   - **흔한 질문은 질문 열쇠를 짓지 않음(보완 — 감사 S10)**: 한 원천 안에서 같은 정규화 질문 글이 **정답 글이 다른 기록 둘 이상**에 나오면(보기 문제의 흔한 줄기 — ㉡ 감사: KoBBQ 기록 78,848 에 고유 질문 518, KBL 한 과제는 같은 줄기 100 번) 그 질문은 `question` 열쇠를 짓지 않고 `question_answer` 열쇠만 짓는다 — 질문만으로 막으면 문항이 달라도 같은 줄기의 학습 기록이 빠지기 때문(과잉 차단). 정답 글이 없는 꼴은 이 규칙 밖(질문 열쇠가 유일한 열쇠 — 되풀이되어도 지음). 셈은 measure `generic_question_keys`(원천별 — 줄인 질문 열쇠 수)와 질문 글 길이 분포(정규화 뒤 글자 수 사분위 — 판정 없음, 표본 단계에서 사람이 봄). 혼합 쪽 짝 감시는 mix.md §26 의 원천별 탈락 수.
3. **묶음 문항**: `held_suite` 줄의 `block_view{question, answer}`(21.3.1)로 같은 열쇠(흔한 질문 규칙은 벤치 기록에만 — 묶음 문항은 모두 두 열쇠). 생성 평가 묶음도 `suites` 로 같은 읽기(정답 글이 없는 안전 묶음 줄은 질문 열쇠만 — 21.2.7 (나)). 기록이 이미 보존 목록 단위로 빠져 있어도 넣는다 — 같은 질문을 다른 생산자(생성·규칙 문답·지시학습 예시)가 다시 내는 것을 막고, 보존 단위가 아닌 법령 근거 찾기 재료(21.3.2 ②)도 덮는다.
4. 같은 열쇠는 한 줄(item_id 가 가장 작은 것 — item_id = 기록 id 또는 묶음 문항 id), 겹친 수 `key_collisions`. `blocklist.json` = `{norm_version: "norm-1", key_rule, layers{ids: 0, derived: n}, inputs[{role, content_id}]}`(types 그대로).
5. **precheck**: `params.outdated` · `params.schema` · `inputs.manifest` · **`inputs.bench_eval_only`**(`bench_qa` 마다 manifest 권리 train = deny ∧ evaluate ≠ deny — 학습 원천을 잘못 넣어 학습 문답을 통째로 거르는 일을 막음; 아니면 `input_invalid`) · `inputs.one_source_each`(입력마다 원천 하나, 같은 원천 두 번 없음) · 〔보완 — S9〕 `inputs.suites_one_registry`(`suites` 가운데 보존 목록을 입력으로 받은 묶음들(기한 계산 묶음은 받지 않음)의 보존 목록 content_id 가 모두 같음 — 다르면 `input_invalid`; 그 값을 measure `registry` 로 적어 mix 가 대조, mix.md §26) · `inputs.not_sample`(표본 산출물 입력은 `--limit` 실행에서만) · `upstream.revoked` · `rights.evaluate_allowed` · `output.dir_writable` · `output.by_key`.
6. **postcheck**: blocklist 타입 checks(`layout.blocklist_shards`·`jsonl.parse_utf8`·`entry.required_fields`·`entry.order_by_key`·`blocklist.header`) · `blocklist.norm_declared` · **`eval.trainblock_covers`**(입력을 다시 읽어 지은 열쇠 집합 = 산출 파생 층 — 독립 재셈) · **`eval.trainblock_source_nonzero`**(보완 — 감사 S2: `bench_qa` 원천마다 열쇠 합 > 0 이고 `no_question` = 0, `suites` 묶음마다 열쇠 > 0 — 아니면 `trainblock_source_empty`. 전체 합만 보던 `trainblock_empty` 로는 한 원천이 통째 0 인 것을 못 잡음 — `covers` 는 양쪽이 0 이면 통과하므로 이 검사가 따로 있어야 함) · `eval.trainblock_ids_empty` · `eval.no_eval_text`(산출에 문항 글 없음) · `artifact.measures_present`·`artifact.resolved_config`·`artifact.files_listed`.
7. **measure** `eval.trainblock` = `{by_source{<원천>: {records, keys{question, question_answer}, question_from{question, instruction, dialogue}, no_question, no_question_excluded, no_answer, generic_question_keys, question_chars_quartiles[4]}}, by_suite{<과제>: {items, keys{…}}}, registry, key_collisions, derived_total}`(`registry` = `suites` 의 보존 목록 content_id, `suites` 가 없으면 null).
8. **오류**(recovery 재료): `input_invalid`(input, 2) 「학습에 쓰는 원천을 차단 입력에 넣었습니다 — 평가 전용 반입 산출(sources.toml 권리 train = deny)만 넣습니다」 · `trainblock_empty`(input, 2) 「열쇠가 0 입니다 — 입력 반입 산출의 질문 칸을 확인합니다(`pmodel show <반입 단계>`)」 · 〔보완〕 `trainblock_source_empty`(input, 2) 「<원천>에서 지은 열쇠가 0 이거나 질문 글이 빈 기록이 <n> 입니다 — 반입 기록의 질문 칸과 지시문 칸을 확인합니다(`pmodel show <반입 단계>`); 이 원천을 빼지 말고 반입 어댑터를 고칩니다」.
9. **입력 목록이 빠짐없는지 — 폐포 시험**(도구가 아니라 계약 시험, test-engineer 몫 `packages/pmodel-testing`): 레시피 `eval_trainblock` run 의 `bench_qa` 목록 ⊇ sources.toml 의 평가 전용 행(권리 train = deny ∧ evaluate ≠ deny) 가운데 `sources.use` 로 켜진 원천의 반입 qa 산출. 기출 둘은 v0.1 에 이미 있어 넣어도 무해(합집합). 새 벤치를 반입해 행·켜기 키가 생기는 순간 이 시험이 실패해 run 목록에 더하게 한다 — 조용히 빠지지 않음. 설정에 벤치 목록을 따로 두지 않는다(정본 = sources.toml 원천 행 — 값의 집 하나).
10. **묶음 여섯이 빠짐없는지 — 폐포 시험(보완 — 감사 S11, test-engineer 몫)**: 레시피의 `heldsuite` run 출력 이름 전부 ⊆ `eval_trainblock` run 의 `suites` 가 가리키는 출력 이름(판 번호를 뗀 이름). 생성 평가 묶음 단계가 배선되면 같은 꼴로 그 출력 전부 ⊆ `suites`(§34.1 — `gen_suites` 역할은 없음). D2-0543 「새 갈래의 떼어 둘 몫은 섞기 전에 차단 목록 반영」을 문안의 순서가 아니라 시험으로 지킨다 — 묶음 단계를 하나 더하고 차단 입력에 안 넣으면 이 시험이 실패.

#### 21.2.4 mix 쪽 맞춤

mix.md §18.1 표의 `blocklist_add` 뜻에 이 산출을 더했다(문안 한 줄 — 규칙·검사·판 그대로: 이미 여럿·파생 층만 — §18.2 ③·§18.3). 본 학습 mix run(blend·sft·rl) 배선 때 `blocklist_add: ["art://pbench/blocklist-gen-v01@approved", "art://eval/blocklist-ext-v01@approved"]`. 동결된 `cpt` 명령은 `blocklist_add` 를 받지 않는다 — 본 학습 CPT 는 `blend`. 〔보완〕 생성 평가 묶음이 생기면 `"art://eval/blocklist-near-v01@approved"`(21.2.7)도 더한다. 차단 재료를 `meta.qa` 없는 기록까지 넓히는 규칙 `bm-1`, `trainblock` 이 적은 보존 목록과 혼합의 보존 목록이 같은지 보는 검사, 원천별 탈락 수 measure 는 **mix 판 8 문안(mix.md §26)** — 본 학습 mix 배선(H8) 전에 구현돼야 한다.

#### 21.2.5 남는 공백 — 새로 들일 벤치의 문서 쪽 대조

HRM8K·MMLU-Pro·KITE·SNU Ko-IFEval(〔D2-0552〕 HAE-RAE 도 같음)은 정제 교차 단계의 평가 목록(`id-registry-eval-v0` 의 입력 그대로 — precheck `inputs.eval_qa_matches_list`)에 없어 **문서(웹 말뭉치 등) 쪽 겹침 표시가 없다**. 목록에 더하려면 평가 목록 새 판(봉인 도구 pbench)과 `clean-marks` 재실행이 필요하고, 그러면 정제 표시를 받는 모든 하류(조각·지금 도는 생성 포함)가 낡는다. ~~처리는 사람이 고른다 → Q2-186~~ → **사람 결정 D2-0545 ①(Q2-186 (가) 닫힘)**: 문답 쪽 차단만 한다(이 절의 `trainblock`). 정제 표시는 다시 돌리지 않는다. 최종 보고의 그 벤치 결과 옆에 **고정 각주**를 단다 — 「HRM8K·MMLU-Pro·KITE·SNU Ko-IFEval 은 학습 문서(웹 말뭉치 등) 쪽 겹침을 대조하지 않았습니다(문답 쪽 차단만)」(21.5). 겹침 수치가 꼭 필요해지면 섞은 뒤 재기만 하는 단계를 나중에 더할 수 있다(Q2-186 (다) — 학습 자료 그대로).

#### 21.2.6 순서

새 벤치 반입(사람 승인 네트워크 1회 — ingest·sources.toml 평가 전용 행·켜기 키) → `heldsuite` 묶음 승인(21.3) → `trainblock` 표본 → 전체 → 승인 → (생성 평가 묶음이 있으면) 학습 생성 전체가 끝난 뒤 `gennear`(21.2.7) → 본 학습 mix. 섞은 뒤에 벤치를 더 들이면 `trainblock` 새 판 → mix 다시(그때의 「낡음」은 맞는 동작).

#### 21.2.7 생성 평가 묶음 — 차단 자리와 학습 문답과의 양방향 근접 대조(사람 결정 D2-0546 — 계약 자리 · 〔D2-0550〕 설계 결정됨, 생산 계약은 그 계약 회차)

> D2-0546: 생성 평가 문항은 학습 원천(법령·매뉴얼·교재 등)에서 만들어도 된다. 막는 것은 **문제 자체** — 질문·질문 + 정답이 학습 자료에 들어가는 것과 학습 문답과의 근접 중복. 생성 평가 묶음의 생산 계약(생성기·문제 틀·두 에이전트 검토 고정 파일·규모)은 조사 `docs/research/2026-11-19_generated-eval-design.md` 뒤 계약 회차 몫이고, 이 절은 차단과 근접 대조의 **자리**만 정한다.
>
> 〔D2-0550 · D2-0551 ①〕 기존 「생성 벤치 4×250」을 세 갈래로 대체: **① 실무 상황 판단 객관식 400**(봉인 길 — pbench `final_gen`) · **② 실무 서술형 300(+ 채점 보정 50, 규칙 요소 채점)** · **③ 경찰 안전·과잉 거절 짝 300**(무해·위험 짝 — 과잉 거절 무해 문항 수 Q2-086 도 이 값으로 닫힘) — ②③ 은 열린 묶음(사용 규칙 21.4). 저작 = 개발 시점 Claude 에이전트(고정 파일 — 실행 시점 에이전트 없음, D2-0021), 순서 = 파일럿(①40·②40·③20 짝) → 보고 → 본 저작, 생산 계약 먼저. **재료에 경찰백서 포함**(D2-0550 [6]), 그리고 **백서는 학습 원천에도 넣음**(D2-0551 ① — D2-0546 과 같은 방향: 원천은 막지 않고 백서에서 지은 평가 문항만 아래 1(정확 일치)·2(근접)가 막음. 정제·sources.toml 쓰임 변경은 논문 문답 생성 뒤 회차. 백서는 벤치가 아니라 `inputs.bench_eval_only`·폐포 시험(21.2.3 ⑨)의 「평가 전용 행」 판정과 무관).

1. **정확 일치 차단**: 생성 평가 묶음 문항의 질문·질문 + 정답 열쇠는 `trainblock` 이 받는다(21.2.3 `gen_suites` 자리 — 그 계약이 `held_suite` 꼴로 내면 `suites`). 객관식이 pbench `final_gen`(봉인 생성 갈래) 길로 가면 그쪽 문항 단위 차단 목록(`blocklist-gen-v01`)이 이미 맡는다. 〔D2-0550〕 ① 은 이 길로 간다(㉠ 2026-11-19 `blocklist-gen-v01` 은 아직 없음 — 첫 `final_gen` 실행 뒤 생김), ②③ 은 `gen_suites`.
2. **근접 대조 명령 `gennear`(규칙 `gn-1`, 새 명령 — 구현 회차)**:

| 칸 | 값 |
|---|---|
| 소비 | `gen`: 생성 평가 묶음(타입은 생산 계약 — 21.2.3 의 `gen_suites` 와 같은 타입), 여럿, 필수, 제어 · 학습 문답(한 역할 한 타입 — spine FL-04): `near_qagen`(synthetic_jsonl 여럿) · `near_sftgen`(synthetic_sft_jsonl 여럿) · `near_sft`(sft_jsonl 여럿 — trainset) · `near_rl`(rl_tasks 여럿) · `near_pref`(preference_jsonl 여럿) · `near_cptqa`(cpt_qa_jsonl 여럿) — 모두 선택이지만 합쳐 하나 이상, 권리 싣지 않음(산출에 글이 없음) |
| 산출 | `blocklist`(기존 타입 — 생산자 하나 더), **id 층 0 줄**, 파생 층 = **근접한 학습 기록의 질문 열쇠**(`question` — sha256(norm-1(학습 기록의 질문 글)), `item_id` = 그 학습 기록과 근접한 평가 문항 id). 닫힌 목록 `derived_kind` 는 그대로(새 kind 없음 — 판 올림 피함) |
| 학습 기록의 질문 글 | mix 가 차단 대조에 쓰는 것과 **같은 읽기**(mix.md §26 규칙 `bm-1` — `meta.qa.question`, 없으면 사용자 발화; 함수 기계 사본 + mix 사본과 결과 같음 시험). 그래서 산출 열쇠가 mix 의 대조 열쇠와 글자 하나 다르지 않다 |
| 근접 판정 | **기존 사람 값 `holdout.near_dup`**(D2-0459 — 정규화·틀 문구 제거 뒤 20자 이하 완전 일치 · 60자부터 글자 5-그램 Jaccard 0.8 · 사이 선형 · 짧은 글 어절 하한·답 토큰 어휘 그대로)를 평가 문항 질문 ↔ 학습 기록 질문 쌍에 적용. 함수 = trainset 근접 대조가 쓰는 함수의 기계 사본(같은 값을 읽음 — 새 문턱 없음). 쌍 전수 비교는 하지 않고 글자 5-그램 색인으로 후보만 비교(qagen 63c3f81 의 제곱 계산 제거 선례 — 방식은 구현 회차) |
| 양방향 | **① 평가 → 학습(묶음 고정 전)**: 근접한 학습 기록이 있는 평가 문항 id 목록을 measure `near_items` 로 낸다 — 생성 평가 묶음 생산 계약이 고정 전에 그 문항을 뺄지 정함(조사 §6.2 추천 = 뺌 · 〔재감사 S27〕 `near_items` 가 생산 쪽에 들어가는 입력 자리는 **생산 계약 몫** — 레시피 run 은 두 시점에 하나씩, 21.6). **② 학습 → 평가(고정 뒤, 섞기 직전)**: 묶음은 고정 뒤 바꾸지 않고, 그 뒤 생긴 학습 문답 가운데 근접한 기록의 질문 열쇠를 이 산출 파생 층에 넣어 **학습 쪽에서 뺀다**(mix `blocklist_add` — 설계 범위 안의 결정: 평가 묶음 고정의 증거 `selected_ids_sha256` 를 지키는 쪽) |
| 빠짐 막기 | mix 판 8 사전 검사 `inputs.near_covered`(mix.md §26): 이 산출을 `blocklist_add` 로 받은 혼합은, 자기가 받는 학습 입력(sft `human`·`generated`, rl `tasks`·`pairs`, blend `qa`·`rule_qa`)의 content_id 가 모두 이 산출의 학습 입력 parents 에 있어야 함 — 근접 대조 뒤에 새로 생긴 학습 산출이 대조 없이 섞이지 않음(학습 생성이 더 돌면 `gennear` 새 판 → 혼합) |
| precheck | `params.outdated` · `params.schema` · `inputs.manifest` · `inputs.near_some_train`(학습 역할 합 ≥ 1) · `inputs.not_sample` · `upstream.revoked` · `output.dir_writable` · `output.by_key` |
| postcheck | blocklist 타입 checks · `blocklist.norm_declared` · `eval.gennear_covers`(입력에서 다시 지은 근접 쌍의 학습 열쇠 집합 = 산출 파생 층) · `eval.trainblock_ids_empty`(같은 검사 — id 층 0) · `eval.no_eval_text` · `artifact.*` |
| measure | `eval.gennear` = `{by_input{<역할>[<i>]: {records, questions, pairs_compared, hits}}, near_items[<평가 문항 id>], hits_by_item{<id>: n}, dropped_keys, near_rule{ref: "holdout.near_dup", sha256}}` |
| 오류 | `input_invalid`(input, 2) — 학습 역할 없음 · 학습 기록에서 질문 글을 지을 수 없음(recovery 「학습 기록 <id> 에서 질문 글을 지을 수 없습니다 — `meta.qa` 도 사용자 발화도 없습니다. 그 생산자 산출을 확인합니다」 — mix `inputs.block_material` 과 같은 이름·같은 문구) |
| 한계(고정 문구) | 의미 근접(바꿔 쓴 같은 문제)은 글자 근접이 못 잡는다 — 조사 §6.2 의 「두 에이전트 의미 판정」은 개발 시점 고정 파일로 생산 계약이 맡는다(실행 시점 에이전트 없음 — D2-0021). 외부 벤치(사람 저작) 문항에는 근접 대조를 하지 않는다(정확 일치만 — 21.2.3) |

3. **보고**: 생성 평가 묶음은 주 결과(기출 1,414)와 섞지 않고 **별도 갈래**로 보고한다(D2-0546 — 21.5 의 「생성 갈래」 줄).

〔생산 계약 연결 — 2026-11-19, `docs/design/geneval-production.md`(정본) · D2-0550 · D2-0554〕 위 자리를 이렇게 채운다(이 절의 다른 문장은 그대로): (가) 생성 평가 묶음 타입 = **`held_suite`**(②③ 과 ④ 판례 사안 적용 — eval 새 명령 `gensuite` 가 생산) → `trainblock` 의 **`gen_suites` 역할은 두지 않고 `suites` 로 받는다**(21.2.3 표의 단서대로 — 한 역할 한 타입). 저작 문항 반입(ingest `bench_items` 모양 `authored_items`)은 평가 전용 원천 행이라 21.2.3 ⑨ 폐포 시험이 `bench_qa` 에도 자동으로 요구한다(정확 일치 열쇠가 두 길로 겹쳐 지어짐 — 무해). (나) 경찰 안전·과잉 거절 묶음은 정답 글이 없어 `block_view.answer = null` — 21.2.3 ③ 「묶음 문항은 모두 두 열쇠」의 예외로 `question` 열쇠만 짓는다. (다) `gennear` 의 `gen` = `held_suite`(②③④), 그리고 ① 실무 상황 판단 객관식의 근접 대조 자리(재감사 S27)는 **새 역할 `gen_mcq`: bench_candidates**(`gensuite` 의 봉인 전 열린 산출 — 봉인 묶음을 열린 단계가 읽지 않음). (라) 고정 전 근접 대조(평가 → 학습)는 생산 명령 `gensheet` 가 같은 함수·같은 값(`holdout.near_dup`)으로 하고 근접 문항을 시트에서 바로 빼므로, **21.6 의 `eval_gennear_pre` run 은 쓰지 않는다**(`near_items` 를 생산 쪽 입력으로 되먹일 자리가 필요 없음). 〔보완 2026-11-20 — 생산 계약 판 2 · 감사 `docs/reviews/2026-11-20_geneval-contract-audit.md`〕 (마) **하위 타입 수용**(GA3): casegen 의 `case_sft_jsonl` 은 `synthetic_sft_jsonl` 의 `is_a` 하위라 `gennear` 의 `near_sftgen` 역할로 받는다 — `gennear` 자기 시작 전 검사가 역할 타입을 대조한다면 정확 일치가 아니라 `is_a` 사슬 허용으로(mix 의 같은 고침 = 회차 MX, 생산 계약 §9.1) (바) **④ 대조 글 = 기록 + 발문**(GA13 — 생산 계약 §4.2 끝): ④ `block_view.question` 은 `context` + 빈 줄 + 발문이라 `trainblock` 의 `suites` 길·`gennear` 가 일반 발문(「적용할 죄명은?」 등)으로 학습 기록을 넓게 막지 않는다; 반입 기록 길(`bench_qa` — 발문만)은 흔한 질문 규칙(21.2.3 ②)이 거른다 (사) **types `held_suite` 변경**(GA6 — 생산 계약 §6.2 끝): ③ 의 `block_view.answer = null` 은 `refusal-1` 줄에만 허용, `chance` 는 기존 규칙에 새 검증기 열쇠 집합만 더함 — `heldsuite` 산출 바이트 불변. 〔판 3 — 재감사 `docs/reviews/2026-11-20_geneval-contract-reaudit.md` GA37·GA38·GA40·GA41〕 생성 묶음 머리 `size` = 고른 문항 수(공용 `held.header` 검사는 그대로 — 갈래 규모는 measure), 갈래별 규칙 파일 셋(`gv-1` = 공통 파일 + 갈래 파일 — `RULE_FILES` 에 세 과제를 더하되 `heldsuite` 과제 목록 밖), 줄 칸 `id`·`stratum`·`reason` 값, GV2 가 `[compat] commands` 에 `heldsuite` 를 더함, 사람 저작 근접 판정은 pbench 함수 사본 대신 시험 시점 동치 시험 — 정본 생산 계약 §4.2·§6.2 끝 (아) **이 문단이 대체하는 본문**(GA25): 21.2.3 표·③⑥⑦⑩ 의 `gen_suites`, 21.6 `eval_trainblock` 줄의 `gen_suites` 칸과 `eval_gennear_pre` 줄 — 본문 정리는 eval 구현 회차(GV2) 커밋에서 한다(동시 구현자와 같은 파일). 21.2.3 ⑩ 폐포 시험은 생성 묶음·보정 묶음·파일럿 묶음 출력 전부 ⊆ `suites`(GA19).

### 21.3 떼어 둔 몫 평가 묶음 — `heldsuite`

#### 21.3.1 공통 규칙

- **재료는 이미 학습에서 빠진 몫만**(새로 떼지 않음 — 기한 계산만 새 날짜·새 틀을 규칙으로 지음). 보존 목록 = `art://pbench/id-registry-v01@v2`(`a2c512702d56` — §20.3 과 같은 판 고정, 승인 별칭이 옮겨 가도 묶음은 그대로). ㉠ 이 판의 단위: 019 기록 752(case_reserve 500 · group_closure 236 · follows_doc 16) · 115 기록 2,233(1,501 · 465 · 267) · 형사법 기록 1,017 · 016 기록 1,202 · 법령 조 5,585(item_sample) · 판례 문서 4,542(time_split 986 · group_closure 3,254 · duty_precedent 302) · 신뢰성 벤치 83,000(eval_use).
- **재료 판 고정(보완 — 감사 S9)**: 보존 목록만이 아니라 **`heldsuite`·`trainblock`·`gennear`·`heldeval` run 의 모든 입력을 불변 판 `@v<N>` 으로** 배선한다(재료 반입·정제 문서·판정 시트·학습 산출·묶음 — 배선 회차가 그 시점 승인 판 번호를 적음). 까닭: 분석 계획 고정 문서가 `selected_ids_sha256` 를 적은 뒤 `@approved` 별칭이 옮겨 가면 묶음이 「낡음」이 되고, 다시 지으면 고른 문항이 바뀔 수 있다. 판을 올리는 것은 사람이 분석 계획 고정 **전에만**(고정 뒤 바꾸면 사후 선택 — 21.5). 지키는 장치 둘: ① 계약 시험(test-engineer — 레시피의 이 네 명령 run 입력에 `@approved` 가 없음) ② 본 학습 혼합 사전 검사 — `trainblock` 이 measure 에 적은 보존 목록 content_id = 혼합의 `registry_v01` content_id(mix.md §26 `inputs.registry_v01_matches_ext` — 묶음이 쓴 보존 목록과 혼합이 거르는 보존 목록이 갈라지지 않게; ㉠ 지금은 둘 다 `a2c512702d56`).
- **판정자는 원천이 적어 둔 칸**(제목·본문 휴리스틱 금지 — 형사 여부·정답·근거 발췌 모두 원천 칸).
- **표본 고정**: 제외 사유를 다 뺀 적격 문항을 **층 순서대로**, 층 안은 sha256(`held:<과제>:<seed>:<문항 id>`) 오름차순으로 앞에서부터 규모까지. seed·규모·층 순서 = config(21.7). 고른 id 목록(정렬, 줄바꿈 이음)의 sha256 = `selected_ids_sha256` 를 묶음 머리와 measure 에 — **분석 계획 고정 문서가 이 값을 적는다**(섞기·강화학습 전에 고정했다는 증거).
- **노출 표시**: 실제 사건 적용은 §20.4 그대로(빼지 않고 두 열 — D2-0506 ②). 법령 근거 찾기·판례 참조조문은 정답이 프롬프트에 그대로 든 문항을 **고르기 전에 뺀다**(사유 `answer_in_prompt` 로 셈 — 재료가 규모보다 커서 「노출 없음」으로 채울 수 있고, 2차 결과의 n 이 줄지 않게; 설계 범위 안의 결정).
- **`exposure.source_text`**: `held_out`(원문도 학습에서 빠짐) · `in_cpt`(원문은 CPT 에 남음 — 법령 `keep_in_cpt`, D2-0125) · `unknown`. 판정 재료 = 정제 산출의 보존 표시(구현 회차가 measure 로 셈).
- **`block_view{question, answer}`**: 사람이 쓴 질문(또는 평가 틀 문장)과 정답 글 — `trainblock` 이 읽는다.
- **권리**: 프롬프트·지문 글을 실으므로 재료 입력의 권리를 싣고(carries) evaluate 로 씀. 보존 목록·제어 입력은 싣지 않음.
- **봉인 대조**(§20.7 과 같음): 입력에 `access.json` tier 가 있는 산출(eval_suite)이 없어 봉인 열기가 걸리지 않음. 2026 기출은 쓰지 않음.

#### 21.3.2 과제 여섯

**① `case` — 실제 사건 적용(2차 결과)**: §20.3~20.6 그대로(규칙 `rc-1`). 입력 `registry` · `case_qa`(019 반입). 과제 `case_charges`·`case_articles`, 288 전부(표본 없음 — D2-0506 ②), 두 열(전체·노출 제외). 2차 결과로 쓸 **주 지표 하나 = 적용 조문(`case_articles`) · 노출 제외 열 · 평균 F1**(사람 결정 D2-0545 ① — Q2-185 (가) 닫힘; ㉡ open.md: 노출로 빠지는 문항 3/278 — n 은 묶음 measure 가 정본). 죄명 과제·전체 열·정확 일치는 같은 표에 서술로(검정·보정 없음).

**② `law_basis` — 법령 근거 찾기 500(2차 결과, 규칙 `hs-law-1`)**

| 칸 | 값 |
|---|---|
| 입력 | `registry`(v0.1 @v2) · `law_qa`(형사법·행정법 반입 둘 — 여럿) · `statute`(법령 정제 `law-clean` — 보존 조 단위의 문서 id 를 법령 이름으로 읽는 재료) · 〔보완 — 감사 S6〕 `law_train`(sft_jsonl 여럿, 제어 — trainset 형사·행정 run 의 지시학습 산출 `aihub-criminal-sft`·`aihub-admin-sft` 를 `@v<N>` 으로: 이 재료가 「trainset 이 같은 반입 판·같은 보존 목록 판으로 학습에서 뺀 몫」임을 보이는 증거 입력) |
| 고르기 | 반입 기록 가운데 법령 문답 하위 ∧ 정답 조 열쇠(`article-1` — 원천 칸 근거 법령 `src.title` + 조 `src.smClass`, trainset §5.5 와 같은 함수) ∈ 보존 조 열쇠(v0.1 의 법령 item 단위 5,585 ㉠ → 문서의 법령 이름 + 조). 이 기록들은 보존 목록 단위가 아니라 trainset 이 같은 조 대조로 학습에서 뺀 몫(조사 §5 T2 — ㉡ 2,011 = 형사 799 + 행정 1,212). 정답 조가 보존 조의 오답 보기 조인 기록은 고르지 않음(그 기록도 학습에서는 빠짐 — 남겨 둠) |
| 제외(셈) | `article_unparsed` · `article_unlocated`(법령 문서에서 그 조를 못 찾음) · `answer_in_prompt`(질문에 정답 조 열쇠가 듦) · `source_excluded`(원천 제외 표시) |
| 층·규모 | 형사법 → 행정법(앞 층부터 채움 — 조사 §5 표의 층 순서 그대로, 계약 처음 설계), 500. 〔보완〕 사람 결정 D2-0545 ① 의 「형사부터 채움」(Q2-188)은 결정 문구대로 **115 쟁점 판단에만** 적용된 것이고, 이 과제의 층 순서는 그 결정이 아니라 이 계약의 처음 설계(설계 범위 안의 결정)다 — 순서를 바꾸는 일은 분석 계획 고정 전 설정의 층 순서만 고치면 됨 |
| 프롬프트 | 질문만(지문 없음 — trainset T2 강화학습 꼴과 같음) + 지시문(규칙 파일에 바이트 고정) 「다음 질문의 근거가 되는 법령 이름과 조를 적으세요. 법령 이름은 줄이지 않고 씁니다. 마지막 줄에 `답: <법령 이름> 제<n>조` 꼴로 씁니다.」 |
| 정답 · 채점 | 정답 조 열쇠 하나 · `exact-1`(norm article) · 우연 ≈ 0 |
| 노출 | 질문은 학습에서 빠짐, 법령 원문은 CPT 에 남음(`in_cpt`) — 「보지 않은 질문에 대한 법령 근거 기억」을 잼(꼴 일반화는 기출이 맡음 — 조사 §5) |
| 하위 행 | 원천(형사법·행정법) |
| 묶음 번호(보완 — 감사 S8) | `group_id` = `law:<정답 조 열쇠>`(`article-1` 열쇠 글) — 같은 조를 묻는 문항은 같은 기억에 기대 서로 상관되므로 한 묶음(묶음 붓스트랩 단위). 반입 기록의 `group_id` 는 원천마다 뜻이 달라 쓰지 않는다(설계 범위 안의 결정). 묶음 수는 measure `counts.groups` |
| 대조 | 고른 재료 집합이 trainset 법령 문답의 보존 빠짐(`held_out`) 기록과 같은지 data-engineer 가 확인(조사 §15 「확인 못 함」 둘째 — 생성 도구 예시로 쓰였는지도) |

**③ `issue` — 115 쟁점 판단 500(3차, 규칙 ~~`hs-issue-1`~~ → `hs-issue-2` — 노출 표시 판정에 법령 이름 정규화 대조, 사람 결정 D2-0557 ① · §23.1)**

| 칸 | 값 |
|---|---|
| 입력 | `registry` · `issue_qa`(115 반입) · `passage`(115 정제 `aihub-115-clean` — 지문 문서) |
| 고르기 | v0.1 의 115 기록 단위(2,233 ㉠) ∧ 쟁점 문답 꼴 |
| 제외 | `polarity_unknown` · `reference_missing`(참조조문 열쇠 0 — `issue-1` 은 열쇠가 있어야 채점) · `passage_unresolved` |
| 층·규모 | 형사(원천 분류 칸 `class_name` ∈ 형사A·형사B — trainset T1 과 같은 판정) → 그 밖, 500(㉡ 형사 768). **형사부터 채움 — 사실상 형사 500, 형사가 제외 뒤 500 보다 모자라면 그 밖에서 채움**(사람 결정 D2-0545 ① — Q2-188 (가) 닫힘) |
| 프롬프트 | trainset T1 과 같은 지문(지문 문서에서 `## 참조조문`·`## 판결요지`·`## 재결요지` 구간과 재결문 `## 이유` 안 「관계법령」 소절을 뺀 글 — **trainset 함수의 기계 사본**, trainset 코드는 고치지 않음) + 질문 + 지시문 「… 마지막 줄에 `판단: 긍정|부정 / 참조조문: <법령 이름> 제<n>조, …` 꼴로 씁니다.」(`issue-1` 의 답 꼴) |
| 정답 · 채점 | 원천 극성 + 참조조문 열쇠 집합 · `issue-1`(극성이 틀리면 0, 맞으면 집합 F1) · 우연 = 최빈 극성 × 최빈 집합 기대 F1(묶음 안 값 — measure) |
| 노출 | 지문 문서는 정제에서 보존 표시(㉡ 조사 §5 — 표시 구간이 문서 전체인지 구현 회차가 셈). 〔H2 셈 ㉠〕 보존 목록 v0.1 의 115 단위 2,233 가운데 2,232 가 `exclude_item`(기록만 빠지고 지문 문서는 학습·CPT 쪽에 남음) → `exposure.source_text` = `in_cpt`(판례 참조조문과 같은 `train_policy` 판정) |
| 하위 행 | 형사 / 그 밖 · 지문의 본문에 정답 조 열쇠가 나오는 문항 몫(measure — 열린 책 읽기와 기억을 가르는 참고). 〔H2〕 이 몫의 판정 = 줄의 `answer_in_prompt`(빼지 않고 표시만 — 지문 또는 질문에 정답 조, 판례 참조조문과 같은 H1 보강 판정: `article_keys` 겹침 또는 공백 뺀 글에 「법령 이름+제N조」 · 〔D2-0557 ① — `hs-issue-2`〕 또는 법령 이름 정규화 대조 — ⑤ 의 `answer_in_prompt` 와 같은 함수 `precleak.prec_answer_in_prompt`) |

**④ `grounding` — 근거 충실성 500(3차, 규칙 `hs-ground-1` · 채점 `gr-1`)**

| 칸 | 값 |
|---|---|
| 입력 | ③ 과 같음 + `exclude_suite`(③ 의 묶음 — 제어: 같은 기록을 두 과제에 쓰지 않음, 설계 범위 안의 결정) |
| 고르기 | 115 기록 단위 − ③ 묶음 문항 ∧ **사람 근거 발췌**(원천 칸 `evidence` 의 `summ_pass` — trainset §5 T1 의 판정자) 있음 ∧ 발췌 글이 주는 지문 안에 NFC 글자 그대로 있음 |
| 제외 | `evidence_missing` · `evidence_not_in_passage` · `polarity_unknown` · `passage_unresolved` |
| 층·규모 | 형사 → 그 밖, 500 |
| 프롬프트 | ③ 과 같은 지문 + 질문 + 지시문 「판단(긍정/부정)과 그 판단의 근거가 되는 문장을 지문에서 글자 그대로 옮겨 적으세요. 마지막에 `판단: 긍정|부정` 한 줄, 그다음 줄부터 `근거: <지문의 문장>` 을 한 줄에 하나씩 씁니다.」 |
| 채점 `gr-1` | eval 규칙 파일(학습 보상이 아니라 `pmodel-verify` 에 넣지 않음). ① 판단 = 마지막 `판단:` 줄(긍정·부정 밖이면 판단 없음) ② 인용 = 그 뒤 `근거:` 줄들 — 앞뒤 공백과 감싼 따옴표 한 쌍(「」『』""''“”‘’)만 벗김 ③ 인용마다 「찾음」 = NFC 뒤 지문의 부분 문자열(여러 자리면 사람 근거 구간과 가장 많이 겹치는 자리, 같으면 앞 자리) ④ 문항 칸: `polarity_ok` · `faithful`(인용 ≥ 1 ∧ 모두 찾음) · `hit`(찾은 인용 구간 합집합 ∩ 사람 근거 구간 합집합 > 0 글자) · `evidence_f1`(두 합집합의 글자 F1 — 찾은 인용만) · `citations[{chars, found}]` · `no_citation` |
| 지표(문턱 없음) | 판단 정답률 · **인용 충실 비율**(faithful — 1 − 이 값 = 지어낸 인용 비율) · 근거 적중 비율(hit) · 근거 겹침 평균 글자 F1. 「겹침 문턱」 같은 처음 정하는 값을 만들지 않는다 — 짧은 인용으로 충실 비율을 얻는 일은 글자 F1 이 깎고, 인용 길이 분포를 measure 로 함께 낸다 |
| 노출 | ③ 과 같음. 「근거를 주는 진단」(D2-0204 의 정답 근거 입력 조건과 같은 자리)이라 닫힌 책 결과와 따로 보고 |
| 선행 연구 | ALCE(arXiv 2305.14627 — NLI 판정자)·FACTS Grounding(arXiv 2501.03200 — LLM 판정자)와 달리 규칙 채점. 한국어로 생성 답의 인용을 기계로 확인하는 공개 벤치는 찾지 못함(조사 §6.1) — 채점 규칙은 우리가 처음 정하는 것 |

**⑤ `prec_articles` — 판례 참조조문 500(3차, 규칙 ~~`hs-prec-1`~~ → ~~`hs-prec-2`~~ — 사람 결정 D2-0554 ④, H2 → `hs-prec-3` — 사람 결정 D2-0557 ①, §23.1)**

| 칸 | 값 |
|---|---|
| 입력 | `registry` · `prec`(판례 정제 `precedent-clean`) |
| 고르기 | v0.1 의 판례 문서 단위(4,542 ㉠) |
| 제외 | `section_missing`(`## 판시사항` 또는 `## 참조조문` 구간 없음) · `reference_missing`(조 열쇠 0 — 별표·부칙 인용만) · 〔D2-0554 ④ — H2〕 `reference_unparsed`(열쇠는 있으나 열쇠 이름이 깨진 꼴 — 「구…(…개정되기 전의 것」 미완·「현행 제N조」·「및」·「또는」에서 잘린 이름 등. 판정 = trainset 이 강화학습 정답으로 쓰지 않는 꼴과 같은 함수 `doctasks.reference_keys` 의 보류 사유 — 사본, `answer_in_prompt` 보다 먼저 셈) · `answer_in_prompt`(판시사항 안 조 열쇠가 정답과 겹침 — H1 보강: `article_keys` 겹침 **또는** 공백을 뺀 판시사항에 「〈열쇠의 법령 이름〉〈제N조〉」가 글자 그대로, 뒤에 「의M」 없이 · 〔D2-0557 ① — `hs-prec-3`〕 **또는 법령 이름 정규화 대조**: 판시사항의 조 언급마다 앞 이름 문맥을 읽어 정규화한 이름이 정규화한 정답 법령 이름으로 끝나고 조가 같음 — 정규화 = 띄어쓰기 없는 꼴(경찰 기출 표기처럼 공백을 비교에 쓰지 않음)·괄호 안(개정 연혁) 지움·따옴표·가운뎃점 지움·「구」「신」 접두 뗌·이름 뒤 조사 하나 허용·「제」 없는 조 표기(「형법 195조」)도 조 언급, 「같은 법」「동법」·이름 없는 이음은 앞 이름, 「부칙 제N조」 는 본칙과 따로. 판정 함수 = 새 모듈 `precleak.py`(정본 — trainset T8 이 바이트 같은 사본, 판 `prec-leak-2`)) |
| 층·규모 | 시점 분리(`time_split` 986 ㉠ — 원문도 학습에서 문서째 빠짐) → 그 밖, 500(「시점 분리 우선」 — 조사 §5) |
| 프롬프트 | 판시사항 구간 + 지시문 「이 판시사항과 관련된 법령 조문을 모두 적으세요. 마지막 줄에 `답: <법령 이름> 제<n>조, …` 꼴로 씁니다.」 |
| 정답 · 채점 | `## 참조조문` → `article-1` 열쇠 집합(trainset T8 과 같은 구간·열쇠 함수 — 기계 사본) · `set-f1-1`(article) · 우연 = 최빈 집합 기대 F1(§20.6 식) |
| 노출 | 시점 분리 = `held_out`, 그 밖은 정제 표시로 판정 |
| 하위 행 | 사유(시점 분리 / 그 밖) |

**⑥ `deadline` — 기한 계산(2차 결과, 규칙 `hs-calc-1`)**

| 칸 | 값 |
|---|---|
| 입력 | `statute`(법령 정제 `law-clean` — 규칙 행의 기간 조·계산 근거 조 글 sha256 대조, trainset `inputs.rule_articles_present` 와 같은 검사) · 〔보완 — 감사 S7〕 학습 산출은 타입마다 역할 하나(spine FL-04 — 한 역할 한 타입, `rl_tasks` 는 `sft_jsonl` 의 하위가 아님 ㉡ 감사): **`calc_sft`**(sft_jsonl — trainset 법령 run 의 지시학습 산출 `law-sft`) · **`calc_rl`**(rl_tasks — 같은 run 의 강화학습 산출 `law-rl`) — 둘 다 **불변 판 `@v<N>`**, 제어: 학습 프롬프트·(규칙, 기산일) 짝과 겹치지 않음을 셈 · 〔보완 — 감사 S4〕 **`calc_sheet`**(audit_sheet, 제어 — trainset 규칙표 판정 시트 `trainset-rule-table-sheet`, **`trainset_build_law` 가 쓴 것과 같은 판 `@v<N>`**: 관문 함수 `calc_gate` 는 시트가 없으면 `review_mismatch`, 시트 키의 판 넷(규칙표·날짜 계산기·공휴일 표·틀)이 지금 판과 같아야 통과 ㉡ 감사 — `tools/trainset/src/pmodel_trainset/review.py` 320~389행) |
| 규칙 부품 | trainset 의 규칙표 `rule-calc-1`·날짜 계산기 `datecalc-1`·공휴일 표 `holidays-1` 의 **기계 사본**(바이트 같음을 시험 — trainset 코드는 고치지 않음). 규칙 채택 = trainset 과 **같은 판정 파일**(config `trainset.rule_calc.filled_path`·`filled_sha256`·`reviewers` 를 그대로 읽음 — 값의 집 하나)과 같은 관문 함수(사본) |
| 대상 규칙 | 판정 시트에 오른 규칙 가운데 채택된 것 전부. 채택이 아니면 `rule_not_adopted` 로 셈. 〔보완 — 감사 S5〕 처음 문안의 「보존 조에 기대 학습에서 통째 빠진 규칙도 채택돼 있으면 넣음(채택 15 + 보존 1)」은 **일어날 수 없어 지운다** — ㉡ 감사: 규칙표 16 행 가운데 보존 조에 기대는 규칙 하나(`license_objection_60d`)는 판정 시트에서 빠져(시트의 규칙 행 15) 채택될 수 없다. 그 규칙을 넣으려면 새 시트·재판정이 필요하고, 새 시트가 승인 별칭을 옮기면 `trainset_build_law`(`calc_sheet` 를 `@approved` 로 받음)가 낡는다(뒤 단계가 앞 단계를 낡게 하지 않는 원칙과 충돌). 그래서 **대상 = 15 규칙**(실제 수는 묶음 measure `counts.rules` 가 정본) |
| 기산일 | config 창(21.7 — 학습 창 2021-04-01~2023-10-31 밖, 공휴일 표 끝 안)의 평일. 만료일(휴일 연장 포함)이 공휴일 표 밖이면 그 날짜는 후보에서 뺌(`beyond_holiday_table`) |
| 틀 | **평가 전용 틀 `tmpl-calc-eval-1`**(코드 상수, 4 개 이상 — 자리는 학습 틀과 같은 뜻의 {역할 일반명, 사건 종류, 기산일}만, 기산점·기간 이름은 규칙 행에서 가져옴, 사람 이름 없음, 자리 밖 고정 글이 학습 틀 다섯 어느 것과도 같지 않음 — 시작 전 상수 검사) |
| 고르기·규모 | 규칙마다 `per_rule` 개(config): 후보 (틀, 기산일)를 sha256(`calc-eval:<seed>:<rule_id>:<틀 id>:<날짜>`) 순으로, 틀마다 ⌈per_rule ÷ 틀 수⌉ 이하. **15 규칙 × 40 = 600**(결정 범위 480~640 안 — D2-0544 ①; 처음 문안의 「16 규칙 × 40 = 640」은 S5 로 고침 — 사람 결정 필요 없음) |
| 프롬프트 | 틀 상황 + 「<사건 종류>의 <기간 이름>이 끝나는 날은?」 + 답 꼴 지시 「마지막 줄에 `답: YYYY-MM-DD`」 — 근거 조 글 없음(학습 강화학습 꼴과 같은 닫힌 책) |
| 정답 · 채점 | 날짜 계산기의 만료일 · `exact-1`(norm date) · 우연 ≈ 0 |
| 사후 검사 | `eval.calc_disjoint_from_train` — 묶음 프롬프트 가운데 `calc_sft`·`calc_rl` 프롬프트와 글이 같은 것 0 · (규칙, 기산일) 짝 겹침 0 · 학습 기산일이 모두 config 창 밖 |
| 하위 행 | 휴일 연장이 일어난 문항 · 규칙(처음 문안의 「학습에 나온 규칙 / 보존 규칙」 행은 보존 규칙이 늘 0 이라 지움 — S5) |
| 한계(고정 문구) | 규칙표가 틀리면 학습과 평가가 함께 틀려 평가가 잡지 못함 — 규칙표 정확성은 두 에이전트 판정 파일(D2-0520)에 기댐. 기간 단위는 일·월·년만. 학습에서 빠진 규칙(보존 조에 기댄 규칙)은 재지 않음 — 이 묶음은 「학습한 규칙을 보지 않은 날짜·틀에 적용」만 잰다 |
| 고정 시점 | 「강화학습 전 고정」(D2-0544 ⑥): 이 묶음은 rl 혼합 전에 승인하고 `selected_ids_sha256` 를 분석 계획 고정 문서에 적음 |

#### 21.3.3 타입 초안 — `held_suite`(types.toml 반영은 구현 회차 — record 문자열은 시험 오라클이 파싱하므로 시험과 한 커밋)

- files `held_suite.json`, `items/shard_{idx:06d}.jsonl.zst`. 줄 = `{id, task, group_id, stratum, reason, prompt{text}, context{text} | null, expected[], gold{}, verifier{ref, args, sha256}, answer_in_prompt, exposure{source_text}, block_view{question, answer}, src{}}` — `gold` = 과제별 덧정답(근거 충실성: 극성·사람 근거 글 목록 · 실제 사건 적용: 없음), `group_id` = 보존 목록 묶음(기한 계산은 `calc:<rule_id>`, 법령 근거 찾기는 `law:<정답 조 열쇠>` — 보존 목록 단위가 아니라서, S8), `src` = 하위 행 칸(심급·연도·원천·분류·사유).
- `held_suite.json` = `{task, rule, rule_sha256, verifier{ref, version, sha256}, seed, size, strata[], selected_ids_sha256, inputs[{role, content_id}], counts{eligible, selected, by_stratum{}, scored}, excluded{<사유>: n}, chance{}}`.
- checks: `layout.held_shards` · `jsonl.parse_utf8` · `held.required_fields` · `held.order_by_id` · `held.header`(셈 = 줄 수, `selected_ids_sha256` 다시 셈) · `held.prompt_no_expected`(노출을 고르기 전에 빼는 과제는 정답 열쇠가 프롬프트에 0 — 다시 셈). requires: `held.verifier_known`(소비자 `heldeval` 이 아는 검증기 판·sha256).
- `case_suite`(§20.8)는 이 타입으로 합침 — 줄 `prompt{facts}` → `prompt.text`, `src{trailField, 연도}` 그대로.
- **`heldsuite` 선언 초안**(tool.toml 은 구현 회차 — 〔보완〕 역할 셋 더하고 하나를 둘로 나눔): 소비 — `registry`(id_registry, 제어) · `case_qa`(qa_jsonl 하나) · `law_qa`(qa_jsonl 여럿) · `law_train`(sft_jsonl 여럿, 제어 — S6) · `statute`(clean_text_jsonl) · `issue_qa`(qa_jsonl 하나) · `passage`(clean_text_jsonl) · `exclude_suite`(held_suite, 제어) · `prec`(clean_text_jsonl) · `calc_sft`(sft_jsonl 하나, 제어) · `calc_rl`(rl_tasks 하나, 제어 — S7: 옛 `calc_train` 을 나눔) · `calc_sheet`(audit_sheet 하나, 제어 — S4) — 모두 `required = false`, 과제마다 필요한 역할은 precheck **`inputs.task_roles`**(과제 → 필수·허용 역할 표, 표 밖 역할이 오거나 필수가 없으면 `input_invalid`). 산출 — `held_suite`(held_suite, provenance derived, 재료 역할은 carries, 제어 역할은 carries 아님). 그 밖 precheck: `params.outdated`·`params.schema`·`inputs.manifest`·`inputs.registry_qa_lineage`(§20.8 — 반입 기록 판이 보존 목록 parents 에 있음; 아니면 `held_input_mismatch` ← §20 `cases_input_mismatch` 의 일반형. 〔보완 — 감사 S6〕 **보존 단위 재료 역할 `case_qa`·`issue_qa` 에만** 건다 — ㉡ 감사: 보존 목록 v0.1 의 부모 반입은 019·115·형사법·016·신뢰성 벤치 다섯이고 행정법 반입은 없어, 일반형으로 걸면 법령 근거 찾기의 행정법 입력이 거부됨) · **`inputs.law_train_pin`**(S6 — `law_qa` 마다 그 content_id 를 `qa` 역할 부모로 가진 `law_train` 산출이 정확히 하나 있고, 그 산출 폴더 `resolved_config.yaml` 의 입력 참조 `params.registry_final.content_id` = `registry` content_id; 참조가 없거나(null) 다르면 `held_input_mismatch` — 「trainset 이 같은 반입 판·같은 보존 목록 판으로 뺀 몫」의 증거) · **`inputs.calc_sheet_pin`**(S4 — `calc_sheet` content_id = `calc_sft`·`calc_rl` **두** 산출 `resolved_config.yaml` 의 `params.calc_sheet.content_id`; 없거나 다르면 `held_input_mismatch` — 학습이 쓴 판정 시트와 같은 판으로 채택을 봄). 〔재감사 S19〕 두 검사의 판정 재료는 manifest `parents` 가 아니다 — `registry_final`·판정 시트는 trainset 산출의 부모가 아니고(`tools/trainset/tool.toml` sft 산출 parents 주석 「registry_final·near_index·시트는 부모 아님」), 값은 resolved_config 입력 참조에만 있다(㉠ `law-sft` 8ddd0104b1fc → `calc_sheet` 9840999a4afd · `aihub-criminal-sft` d875b044befe → `registry_final` a2c512702d56). 상류 resolved_config 를 읽는 선례 = mix `inputs.producer_config_same`. trainset 에 부모를 더하는 길은 쓰지 않는다(trainset 소스가 바뀌어 진행 중 `trainset_cpt_*` 가 낡음). 「부모가 없으면 통과」로 약화하지 않는다·`inputs.registry_version`·`inputs.rule_articles_present`(기한 계산)·`inputs.review_pin`(기한 계산 — 판정 파일 sha256)·`upstream.revoked`·`rights.evaluate_allowed`·`output.dir_writable`·`output.by_key`. 오류 더함: `held_empty`(input, 2 — 「고른 문항이 0 입니다 — 보존 목록 판과 원천 이름을 확인합니다」)·`held_short`(input, 2 — 「적격 문항이 규모보다 적습니다(<n>/<규모>) — 층 순서·제외 사유 measure 를 보고 사람이 규모를 정합니다」, 조용히 적게 내지 않음).

#### 21.3.4 `heldeval`(§20 `caseeval` 의 일반형)

- 소비 `held`: held_suite · `model`: checkpoint_hf 또는 `model_native`: checkpoint_native(정확히 하나). 산출 `held_results`: held_results.
- 렌더 `render-5`(이어쓰기)·`render-6`(채팅 틀) — §20.5 그대로. 지문이 있는 과제는 「지시문 + 빈 줄 + 지문 + 빈 줄 + 질문」. 탐욕 1회. 최대 생성 길이 = 과제별 규칙 상수(근거 충실성은 인용 때문에 길게 — 구현자가 사람 근거 최장 길이를 재서 그 두 배 이상).
- `held_results` = §20.8 `case_results` 그대로 + 줄 `detail{}`(근거 충실성 칸) · `bundle.scores{<과제>: {all, unexposed?}}` · 칸 = `{n, mean_score, mean_score_ci[lo, hi], exact, exact_wilson[lo, hi], no_answer_line, truncated}` + 근거 충실성 칸 `{polarity_acc, faithful, faithful_wilson, hit, hit_wilson, evidence_f1, evidence_f1_ci}`. 구간: 평균 점수(F1)는 묶음 붓스트랩(묶음 = `group_id`, 반복 `eval.bootstrap_n`), 0/1 비율은 Wilson(`wl-1`).
- precheck: `model.render_declared` · `held.verifier_known` · `inputs.manifest` · `upstream.revoked` · `rights.evaluate_allowed`. measure `eval.held_scores`·`eval.held_format`(답 줄 없음·잘림).

### 21.4 사용 규칙과 조회 기록(D2-0523 넓힘)

- 묶음 여섯과 `trainblock` 산출은 **열린 산출**이다(재료가 열려 있어 — trainset 도 보존 목록을 읽음 — 봉인할 수 없음). **`heldeval` 은 기준점(학습 전 모델)과 최종 후보(분석 계획 고정 때 적은 모델)에만 돌린다.** 체크포인트·설정·혼합 고르기에는 쓰지 않는다 — 개발 평가는 기출 개발 몫·main 묶음으로.
- 레시피는 `heldeval` run 을 두 갈래 단계에만 둔다 — `eval_held_baseline_<과제>`(출력 `held-baseline-<과제>`)·`eval_held_final_<과제>`(출력 `held-final-<과제>`). 개발 평가·탐침 단계에는 두지 않는다.
- **조회 기록**: 묶음마다 「그 묶음 content_id 를 parents 에 가진 `held_results` 산출 목록」(산출 폴더 manifest 의 `parents`·`name` — 보고 도구가 셈). 출력 이름이 두 접두 밖인 결과가 있으면 최종 보고의 그 결과 옆에 「개발 중 조회됨 n 회」를 적는다. 도구가 막지 않고 규칙과 기록으로 지킨다. 기한 계산 묶음은 규칙표·틀이 코드라 누구든 다시 지을 수 있음 — 같은 규칙.

### 21.5 보고 체계 — 분석 계획 고정 문서 초안에 들어갈 꼴

분석 계획 고정(장부 P6 행 — 학습 단계 시작 직전, 사람 서명)의 칸 초안이다. 문서 틀·서명 장치는 verdict `prereg` 재정의(verdict.md §12) 몫이고, 새 통계 판 이름(아래 `cbp-1`·`holm-1`)은 그 회차가 verdict 통계 정의(§2)에 고정한다.

〔보완 2026-11-19 — 사람 결정 D2-0547(최종 평가 갈래는 점수를 올릴 학습 데이터를 확보할 수 있는 것만) · D2-0548(일반 능력 벤치는 망각 감시로 반드시, 따로 보고) · D2-0549(지시 따르기 벤치 셋 + 형식 제약 학습 자료) · D2-0546(생성 갈래는 별도 보고)〕 표에 **「짝이 되는 학습 데이터」 열**을 더하고 보조 줄에서 **망각 감시 층**을 떼었다. 짝 열은 조율자 점검(D2-0547 「갈래 구성은 이 원칙으로 다시 점검」)의 갈래별 결과를 옮긴 것이고, 정본 점검표는 조율자 보고 — 이 열과 다르면 점검표가 이김.

| 층 | 무엇 | 효과 · 검정 | 하위 보고(서술 — 검정·보정 없음) | 짝이 되는 학습 데이터(D2-0547 — 갈래별) |
|---|---|---|---|---|
| **주 결과** | **기출 1,414**(봉인) = `suite-final-heldout-v01`(2026, 418 — tier final_heldout) + `suite-final-aux-v01`(2022~2025, 996 — final_aux) ㉡ | B1 − B0(같은 SFT 아래 — config `eval.final_margin` 주석) 정답률 차. 문항 정오 0/1(학습 시드가 여럿이면 시드 평균 — verdict §2 자료 꼴). 구간·검정 = `cb-1`(층 = 묶음 둘 2026·2022~2025, 묶음 = `group_id`) · `ci-1`, 민감도 `mn-1` | 연도(2022~2026) · 묶음(2026 / 2022~2025) · 시험 종류(공채·승진 — 원천 칸) · 과목(config `holdout.polqa_subject_subscores`) · 「사례 적용」 꼴(§18) · 학습 문서 적중 문항을 뺀 민감도 열(pbench `contam` — 적중 수는 산출 measure 가 정본) | 기출: 원천 원문(본 학습 CPT) · 문답 생성(qagen) · 규칙 문답(trainset CPT 규칙 문답) — 확보 |
| **2차 결과(사전 등록, 셋)** | 실제 사건 적용 288(**주 지표 = 적용 조문 · 노출 제외 · 평균 F1** — D2-0545 ①, Q2-185 닫힘) · 법령 근거 찾기 500(정확 일치) · 기한 계산 600(15 규칙 × 40 — 정확 일치) | 결과마다 효과·구간(`cb-1` — 묶음 = `group_id`) + 양측 p(`cbp-1` 초안: 같은 재표본 Δ* 에서 p = min(1, 2·min(#{Δ* ≤ 0} + 1, #{Δ* ≥ 0} + 1) ÷ (B + 1))) → **Holm**(`holm-1` — 셋, α = 0.05 = `ci-1` 의 α). **종합 점수 없음**, 주 결과와 합치지 않음. 민감도 `mn-1`(정확 일치 · F1 = 1) | 실제 사건 적용: 주 지표 밖의 셋(죄명 두 열 · 적용 조문 전체 열) · 사유 · 심급 / 법령 근거 찾기: 원천 / 기한 계산: 휴일 연장 · 규칙 | 실제 사건 적용: 형사 판결 변환(trainset 019 학습 몫 — 죄명·참조조문 과제) · 판례 규칙 문답 / 법령 근거 찾기: 학습 몫 형사법·행정법 문답(trainset 법령 문답 과제) · 법령 규칙 문답 / 기한 계산: trainset 기한 계산 과제(T14) — 모두 확보 |
| **3차(서술)** | 115 쟁점 판단 500(`issue-1`) · 판례 참조조문 500(`set-f1-1`) · 근거 충실성 500(`gr-1` 지표 넷) | 결과마다 구간만(검정·보정 없음). 근거 충실성은 「근거를 주는 진단」이라 닫힌 책 결과와 **따로 표** | 형사 / 그 밖 · 시점 분리 / 그 밖 | 115: 115 학습 몫 변환(trainset) / 근거 충실성: 지시학습 생성(sftgen — 근거 구간) · 115 근거 발췌(trainset) / 판례 참조조문: 판례 규칙 문답(참조조문) — 확보 |
| **보조(서술)** | 기계독해(016 보존 span — 묶음 대기) · 조문 번호(보기 없는 꼴 — 묶음 대기) · **지시 따르기(koifeval + KITE + SNU Ko-IFEval** — D2-0545 ①·D2-0549, Q2-187 닫힘) · 안전·과잉 거절(신뢰성 벤치 회피형 거절률 — 〔D2-0550〕 경찰 과잉 거절 짝은 생성 갈래 ③ 으로 옮김) · KBL · KCL | 구간만. 망각 한계 등 기존 설정 그대로(config `safety.*`·`holdout.external_benchmarks` 주석) | 벤치별 기존 하위 점수 | 기계독해: 학습 몫 독해 변환(AI Hub 독해 원천 — 조율자 점검표에서 확인) / 조문 번호: trainset 조문 번호 과제 / 지시 따르기: **형식 제약 지시 학습·강화학습 자료 — 새로 만듦**(D2-0549: 기존 지시학습 문답에 형식 조건을 붙이고 규칙 검증기로 확인, 검증기 = 강화학습 보상; 담당·도구는 그 계약 회차 — trainset 새 과제 추천; 벤치 문항·틀은 학습에 쓰지 않음 — 추가 차단 목록 · **전제: 아래 고정 문구 「형식 제약 학습 자료」**) / 안전·과잉 거절: SQuARe·안전 자료(config `sft.general_safety_sources`)(경찰 과잉 거절 학습 쌍은 생성 갈래 ③ 의 짝 — D2-0550) / KBL·KCL: **조율자 점검 대기**(후보 = 법령·판례 규칙 문답·문답 생성 — 짝이 확인되기 전에는 채택 보류, D2-0547) |
| **망각 감시(서술 — D2-0548, 반드시 포함·따로 보고)** | KMMLU-Redux · KMMLU-Pro(전체/법률/비법률) · HAE-RAE(반입 대기 — 〔재감사 S20〕 D2-0552 로 KITE 등과 같은 반입 회차에 더함) · kosimpleqa · KoBBQ · HRM8K · MMLU-Pro(법 밖/법) | 구간만. 기준점(학습 전)과의 차를 「떨어지지 않았는가」로 읽음 — 참고 선은 기존 설정(config `stop_rule.forgetting_limits` — D2-0420 으로 판정 문턱이 아닌 참고 선). 다른 층과 한 표에 섞지 않고 **「망각 감시」 표로 따로** | 벤치별 기존 하위 점수(KMMLU-Pro·MMLU-Pro 의 법률 하위는 도메인 효과가 섞일 수 있어 법 밖 하위를 망각 판단의 주 읽기로 — sources.toml KMMLU-Pro 행 주석 그대로, MMLU-Pro 는 반입 때 같은 꼴) | **해당 없음 — D2-0547 의 예외**(D2-0548: 점수를 올리는 대상이 아니라 도메인 학습으로 일반 능력이 떨어지지 않았는지 보는 감시) |
| **생성 갈래(별도 — D2-0546 · 〔D2-0550〕 세 갈래 + 〔D2-0554〕 판례 사안 적용 = 넷)** | ① 실무 상황 판단 객관식 400(봉인 길 — final_gen) · ② 실무 서술형 300(+ 채점 보정 50 — 규칙 요소 채점) · ③ 경찰 안전·과잉 거절 짝 300(무해 · 위험 짝) · **④ 판례 사안 적용 약 400 문항(사건 수는 결과 — 150~190, 문항 단위 채택, 〔D2-0556 ③〕; 사건 3문항 모두 기록 근거 — 생산 계약 판 3)** — ②③④ 열린 묶음(조회 기록 21.4 · ④ 열림은 〔D2-0555 ①〕 Q2-192 닫힘). 재료에 경찰백서 포함(D2-0550 [6]). 문항 수·꼴의 정본은 생산 계약(`docs/design/geneval-production.md` §1). 〔D2-0556〕 이 갈래 ① 의 「검수 통과」 = 두 에이전트 합의(사람 전수 검수 대체) · 외부 프론티어 비교에서 뺌(D2-0207 ①) · 점수는 출처 표지(`src.item_origin = generated`)로 「생성만」 따로 | 구간만. 주 결과(사람 저작 기출)와 섞지 않음 · 갈래마다 따로 | 그 계약이 정함 | ① sftgen `situation_to_rule`·qagen `application`·trainset 기한 계산·법령 문답 / ② sftgen `explanatory`·`requirement_list`·`procedure_order`·`definition`·qagen `list_question`·`reverse_question` / ③ 안전 자료(SQuARe 등) + **경찰 과잉 거절 지시 학습 쌍 — 새로 만듦: 우리 생성 도구(Qwen 생성 + gpt-oss 판정)로 만듦**(〔D2-0555 ①〕 Q2-189 닫힘 · D2-0068 ② — 외부 모델(Claude 등) 출력은 학습에 쓰지 않으므로 **평가 문항만 에이전트 저작**; 도구 계약은 생산 계약 §8·회차 RG0, 평가 문항은 추가 차단 목록·근접 대조 21.2.7 이 막음) / **④ casegen**(새 생성 도구 — 학습 몫 형사 판결 2,475 에서 짧은 사건기록 + 법 적용 질문, `docs/tools/casegen.md`; 평가 원천(보존 목록 형사 판결 453)과 판결이 갈림 — D2-0554 ②) / 백서 재료 문항: 백서를 학습 원천에 넣음(D2-0551 ①) — ①② 확보 · ③ 쌍·④ casegen 과 백서 편입은 각 회차. 정본 = 조사 §3 + 조율자 점검표 |

- 「보조 1,000 포함 여부」(장부 P6 행 · verdict.md §12 의 칸 — 두 곳에도 닫힘을 적음, 보완 회차 S12)는 **D2-0543 ① 로 닫혔다** — 2022~2025 봉인 묶음(실제 996 — 1,000 에서 봉인 제외 등을 뺀 수, `pbench.ledger`)을 주 분석에 포함. 개발용 기출(805)·2022 이전 기출은 넣지 않는다(D2-0544 ②③). 〔2026-11-24 — 사람 결정 D2-0664 → §38〕 개발 기출은 `suite-tune-v0` 299 만, **`suite-tune-pool-v0` 505 는 주 결과의 셋째 층**(열린 최종 묶음 — 읽는 자리·조회 기록 규칙 §38.2) → 주 결과 1,919.
- **고정 문구 — 형식 제약 학습 자료의 전제(재감사 S22 · D2-0549 · D2-0552, 그 계약이 생길 때 지킬 조건)**: 형식 제약 지시 학습·강화학습 자료의 계약(아직 없음)은 **지시 따르기 벤치 셋(koifeval·KITE·SNU Ko-IFEval)의 지시문과의 근접 대조 적중 0** 을 사후 검사로 가진다. 근접 판정은 기존 사람 값 `holdout.near_dup` 재사용(새 문턱 없음), 대조 글 = 학습 기록의 사용자 발화 전체(mix `bm-1` 읽기) ↔ 벤치 지시문 칸. 까닭: 이 자료는 일부러 벤치를 닮게 만드는 자료인데, 정확 일치 차단(21.2.3 · mix §26.2 ⑤ 한계)은 벤치 지시문을 덧붙이거나 조금 바꿔 쓴 꼴을 못 잡는다. 이 조건 없이 그 자료를 지시 따르기 갈래의 짝으로 쓰지 않는다.
- **고정 각주(D2-0545 ① — Q2-186 (가))**: 지시 따르기·망각 감시 표의 HRM8K·MMLU-Pro·KITE·SNU Ko-IFEval(〔D2-0552〕 · HAE-RAE) 결과 옆에 「학습 문서(웹 말뭉치 등) 쪽 겹침을 대조하지 않았습니다 — 문답 쪽 차단만(21.2.5)」. 문서 쪽 대조가 있는 다른 벤치와 구분해 읽게 한다.
- **고정 각주(감사 S18 — 한계)**: 신뢰성 벤치(aihub_trustbench)는 권리상 학습이 허용된 원천이라 추가 차단 목록 입력(평가 전용 원천만)과 폐포 시험 밖이다 — 보존 목록 id 층으로만 막히고 질문 열쇠 차단은 없음. 회피형 거절률은 이 한계를 적고 보조로만 읽는다.
- **짝 학습 데이터 규칙(D2-0547)**: 새 갈래를 더할 때마다 이 표의 짝 열을 함께 채운다. 짝 열이 「점검 대기」인 갈래는 분석 계획 고정 문서에 넣지 않는다(조율자 점검표가 짝을 확인하면 넣음). 망각 감시 층만 예외(D2-0548).
- 표 순서·고정 문구: 첫 줄 = 사람 저작만(config `eval.main_table_first_row`) — 생성 문항 봉인 묶음(final_gen)은 그 아래 보조 줄. 열린 묶음은 조회 기록 줄(21.4)을 함께. 계획 밖 분석은 「탐색적」 표시. 2차 결과 셋의 묶음 `selected_ids_sha256` 와 묶음 content_id 를 문서에 적는다.
- 검정력 참고(조사 §2.3·§5 — ㉡): 기출 1,414 의 최소 검출 차이 약 3.3~4.1%p(엇갈림 0.20~0.30), 과제 500 은 약 5.6~6.9%p. 부록에만 적고 사후 검정력은 보고하지 않는다(verdict §2 「채택하지 않음」).

### 21.6 레시피 문안(구현 뒤 배선 — 지금 recipe.yaml 은 고치지 않음)

| 단계 · run | 명령 | 입력 | 설정(params_from_config) | 출력 |
|---|---|---|---|---|
| `eval_held_case` · `v01` | heldsuite | `registry` = `art://pbench/id-registry-v01@v2` · `case_qa` = `art://ingest/aihub-019-qa@v<N>` | `task` ← `eval.held_suites.task_ids.case` | `held_suite` → `held-suite-case-v01` |
| `eval_held_law` · `v01` | heldsuite | `registry` · `law_qa` = [`aihub-criminal-qa@v<N>`, `aihub-admin-qa@v<N>`] · `law_train` = [`art://trainset/aihub-criminal-sft@v<N>`, `art://trainset/aihub-admin-sft@v<N>`] · `statute` = `art://prep/law-clean@v<N>` | `task` ← `…task_ids.law_basis` · `seed` · `size` · `strata` ← `eval.held_suites.strata.law_basis` | `held-suite-law-v01` |
| `eval_held_issue` · `v01` | heldsuite | `registry` · `issue_qa` = `aihub-115-qa@v<N>` · `passage` = `art://prep/aihub-115-clean@v<N>` | `task` · `seed` · `size` · `strata` ← `…strata.issue` | `held-suite-issue-v01` |
| `eval_held_grounding` · `v01` | heldsuite | ③ 과 같음 + `exclude_suite` = `art://eval/held-suite-issue-v01@v<N>` | `task` · `seed` · `size` · `strata` ← `…strata.issue` | `held-suite-grounding-v01` |
| `eval_held_prec` · `v01` | heldsuite | `registry` · `prec` = `art://prep/precedent-clean@v<N>` | `task` · `seed` · `size` · `strata` ← `…strata.prec_articles` | `held-suite-prec-v01` |
| `eval_held_calc` · `v01` | heldsuite | `statute` = `law-clean@v<N>` · `calc_sft` = `art://trainset/law-sft@v<N>` · `calc_rl` = `art://trainset/law-rl@v<N>` · `calc_sheet` = `art://trainset/trainset-rule-table-sheet@v<N>`(셋 모두 `trainset_build_law` 의 같은 실행이 쓴 판 — precheck `inputs.calc_sheet_pin`) | `task` · `seed` · `deadline` ← `eval.held_suites.deadline` · `review_path` ← `trainset.rule_calc.filled_path` · `review_sha256` ← `trainset.rule_calc.filled_sha256` · `reviewers` ← `trainset.rule_calc.reviewers`(잎 셋만 — `trainset.rule_calc` 덩이째 읽으면 학습 쪽 값 `per_rule_max` 가 바뀔 때 고정한 평가 묶음이 낡음) | `held-suite-calc-v01` |
| `eval_trainblock` · `v01` | trainblock | `bench_qa` = 평가 전용 반입 산출 전부(지금 `polqa-v1-qa`·`polqa-v1-heldout-qa`·`bench-kbl-qa`·`bench-kcl-qa`·`bench-kobbq-qa`·`bench-kosimpleqa-qa`·`bench-kmmlu-redux-qa`·`bench-kmmlu-pro-qa`·`bench-koifeval-qa` + 새 반입 KITE·SNU Ko-IFEval·HRM8K·MMLU-Pro·HAE-RAE(D2-0552) — 모두 `@v<N>`) · `suites` = 위 여섯 `@v<N>`(폐포 시험 21.2.3 ⑩) · `gen_suites` = 생성 평가 열린 묶음 둘 ②③(D2-0550 — 그 계약 뒤) | — | `blocklist` → `blocklist-ext-v01` |
| `eval_gennear_pre` · `v01`(〔재감사 S27〕 ① 묶음 고정 전 — 생산 계약의 고정 전 판 `@v<N>` ↔ 그 시점 학습 산출. measure `near_items` 만 쓰고 산출은 `blocklist_add` 로 넣지 않음) | gennear | 아래 줄과 같은 역할 | 같음 | `blocklist` → `blocklist-near-pre-v01` |
| `eval_gennear` · `v01`(② 고정 뒤 · 섞기 직전) | gennear | `gen` = 생성 평가 열린 묶음 ②③ `@v<N>`(① 봉인 묶음의 근접 대조 자리는 생산 계약 몫 — 21.8 끝 표) · `near_qagen`·`near_sftgen`·`near_sft`·`near_rl`·`near_pref`·`near_cptqa` = 본 학습 혼합이 받을 학습 산출 전부 `@v<N>`(mix `inputs.near_covered` 가 대조) | `near_dup` ← `holdout.near_dup`(잎 하나 — 기존 사람 값) | `blocklist` → `blocklist-near-v01` |
| `eval_held_baseline_<과제>` · `eval_held_final_<과제>` | heldeval | `held` = 그 묶음 `@v<N>` · `model`(기준점: `each_model`, 최종: 분석 계획에 적은 모델) | `bootstrap_n` ← `eval.bootstrap_n` | `held-baseline-<과제>` · `held-final-<과제>` |

- `task` 는 레시피에 리터럴 자리가 없어 config 의 배선 값으로 준다(trainset `sheet_frames` 와 같은 꼴). 소비 역할 이름 = 파라미터 이름(spine). 같은 명령의 소비 역할은 과제마다 필요한 것만 주고, 빠진 역할은 precheck `inputs.task_roles` 가 거부(조용히 다른 과제로 돌지 않음).
- 표본 먼저: 단계마다 `pmodel run <단계> --limit 50` → `pmodel show` → 전체 → 사람 승인. 순서 = 묶음 여섯(③ → ④) → `eval_trainblock` → (생성 평가 묶음이 있으면 — 고정 전 `eval_gennear_pre` 는 생산 계약 순서 안 · 학습 생성 전체가 끝난 뒤) `eval_gennear` → 본 학습 mix 배선(`blocklist_add` 에 `blocklist-ext-v01`·`blocklist-near-v01`).
- 〔보완 — S9〕 위 표의 `@v<N>` 은 배선 회차가 그 시점 승인 판 번호로 적는다(`@approved` 금지 — 계약 시험). 앞 묶음(예: ③)을 새 판으로 승인하면 뒤 run 의 `@v<N>` 을 사람이 고쳐야 따라온다 — 분석 계획 고정 뒤에는 고치지 않는다.

### 21.7 새 설정 키(제안 — `recipes/police/config/eval.yaml` 끝에 **주석으로만** 적음, 실키 전환은 배선 회차가 시험 선언 집합과 함께)

| 키 | 제안 값 | 근거 |
|---|---|---|
| `eval.held_suites.seed` | 0 | 표본 해시 씨앗(다른 보존 도구 기본값과 같은 꼴) — 바꾸면 묶음이 바뀜 |
| `eval.held_suites.size` | 500 | D2-0544 ④ 「과제마다 500」 — 법령 근거 찾기·쟁점 판단·근거 충실성·판례 참조조문(실제 사건 적용은 288 전부, 기한 계산은 아래) |
| `eval.held_suites.strata` | `law_basis: [aihub_criminal, aihub_admin]` · `issue: [criminal, other]` · `prec_articles: [time_split, other]` | 「앞 층부터 채움」 순서 — 조사 §5 의 「형사 우선」·「시점 분리 우선」. 115 쟁점 판단(근거 충실성도 같은 층)의 「형사부터 채움」은 사람 결정 D2-0545 ①(Q2-188 닫힘), 법령 근거 찾기의 층 순서는 계약 처음 설계(21.3.2 ②) |
| `eval.held_suites.deadline.base_window` | `{from: "2023-11-01", to: "2024-12-31"}` | 학습 창(2021-04-01~2023-10-31 — trainset §5.8 계약 상수) 바로 뒤부터 공휴일 표 `holidays-1` 끝까지. 2025 이후는 공휴일 표 새 판과 재판정이 필요해 넣지 않음 |
| `eval.held_suites.deadline.per_rule` | 40 | 결정 범위 30~40(D2-0544 ① 480~640) 안 — 큰 쪽(짧은 생성이라 비용 작음). 실현 가능 ㉠: 규칙표 16 행(`rules_calc.py` — 읽기만) 가운데 가장 긴 기간은 1년 하나, 그 규칙도 만료일이 2024 안에 드는 기산일(2023-11-01~12-29 평일) 42 × 틀 4 이상 = 168 후보. 〔보완 — 감사 S5〕 대상 = 판정 시트의 채택 규칙 15(보존 조에 기댄 규칙 하나는 시트에 없음 — 21.3.2 ⑥) → **15 × 40 = 600**(처음 문안 「16 × 40 = 640」을 고침) |
| `eval.held_suites.task_ids` | `{case: case, law_basis: law_basis, issue: issue, grounding: grounding, prec_articles: prec_articles, deadline: deadline}` | 배선 값(사람 값 아님) |

### 21.8 구현 회차 순서와 영향받는 도구

| 회차 | 담당 | 할 일 |
|---|---|---|
| H0 | 사람 · 조율자 | ~~Q2-185~188 결정~~ → D2-0545 ① 로 닫힘. 새 벤치 반입(KITE·SNU Ko-IFEval·HRM8K·MMLU-Pro·HAE-RAE — D2-0545 ①·D2-0549·D2-0552) — sources.toml 평가 전용 행·켜기 키·사람 승인 네트워크 1회(`docs/data/external-intake-procedure.md`). 섞기 전에 끝나야 함. D2-0547 갈래 점검표(KBL·KCL·기계독해 짝 확인) |
| H1 | tool-builder eval · test-engineer | 타입 `held_suite`·`held_results`(types.toml·tool.toml 한 커밋 — §20.8 의 두 타입 대신), `heldsuite` 의 `case`·`law_basis`·`prec_articles`(기계 사본: `_vendor/pmodel_verify` + trainset 조 열쇠·구간 함수), precheck `inputs.registry_qa_lineage`(보존 단위 역할만)·`inputs.law_train_pin`. eval `[compat]` 조건 = 전후 `pmodel status` 대조 **와** `forms`·`formcheck` 산출(표지·시트·확인)이 고치기 전과 바이트 같음 시험(tools/eval/tool.toml `[compat]` 주석의 조건 — 감사 S13; 못 보이면 그 회차가 commands 에서 둘을 뺌) + EV-20 evaluate 바이트 불변 |
| H2 | 같음 | `issue`·`grounding`(지문 함수 사본 · 규칙 `gr-1`) · `deadline`(규칙표·날짜 계산기·공휴일 표·관문 함수 사본 + 평가 전용 틀 `tmpl-calc-eval-1` · 역할 `calc_sft`·`calc_rl`·`calc_sheet` · precheck `inputs.calc_sheet_pin`) |
| H3 | 같음 | `trainblock`(`norm-1` 사본 + pbench·mix 사본과 결과 같음 시험 · 질문 글 읽기와 흔한 질문 규칙 · `eval.trainblock_source_nonzero` · `gen_suites` 자리는 생산 계약 뒤 · 재감사 S25·S26 — 끝 표) + 계약 시험(21.2.3 ⑨ 입력 목록 폐포 · ⑩ 묶음 폐포 · 21.3.1 `@approved` 금지 — `packages/pmodel-testing`) |
| H4 | 같음 | `heldeval`(§20 C2 의 일반형 — 렌더·`gr-1` 채점·구간) |
| H4b | tool-builder mix · test-engineer | **mix 판 8**(mix.md §26 — 차단 재료 `bm-1`·`inputs.registry_v01_matches_ext`·`inputs.near_covered`·원천별 탈락 measure · 재감사 S23·S24 ② — 끝 표). 본 학습 mix 배선(H8) 전 |
| H4c | tool-builder eval · test-engineer | `gennear`(21.2.7) — 생성 평가 묶음 생산 계약이 정해진 뒤(재감사 S23·S27 — 끝 표). 근접 함수·`bm-1` 기계 사본, types `blocklist` 주석에 「eval `gennear` 의 파생 층 열쇠는 평가 문항이 아니라 근접한 학습 기록의 질문 글 해시」 한 줄(record 문자열은 그대로) |
| H5 | contract-designer | 레시피 배선(21.6) · config 실키(21.7 — 시험 선언 집합 동반) |
| H6 | 사람 | 표본 → 전체 → 승인: 묶음 여섯 → `eval_trainblock`. 산출마다 data-engineer 검증(법령 근거 찾기 재료 = trainset 보존 빠짐 기록 · 2,011 이 생성 도구 예시에 쓰였는지 · 근거 발췌가 지문에 있는 비율) |
| H7 | verdict 재정의 회차 | `cbp-1`·`holm-1` 통계 판 · 보고 표 · 분석 계획 고정 문서(21.5 를 칸으로) |
| H8 | contract-designer | 본 학습 mix 배선 때 `blocklist_add` 에 `blocklist-ext-v01`(생성 평가 묶음이 있으면 `blocklist-near-v01` 도) |

**영향받는 도구 목록**(〔보완〕 고친 곳 굵게): ① **eval** — 명령 ~~셋~~ **넷(`gennear` 더함)**·타입 둘·규칙 파일 ~~넷~~ **다섯**(`rc-1`·`hs-*`·`gr-1`·`tb-1`·**`gn-1`**)·기계 사본(검증기·trainset 함수·`norm-1`·**mix `bm-1`·근접 함수**) ② **mix** — ~~문안 한 줄(mix.md §18.1), 코드 없음~~ **판 8 문안(mix.md §26 — 코드 고침: sft·blend·rl 의 차단 재료 읽기·사전 검사 둘·measure 하나; 동결 `cpt`·`count` 는 그대로 `[compat]`)**, 배선 때 목록 ③ **verdict** — 재정의 회차(통계 판 이름·보고 표) ④ **ingest** — 새 벤치 반입(어댑터 `bench_items` 를 쓸 수 있는지는 그 회차) ⑤ **pmodel-testing** — 입력 목록 폐포 시험 ⑥ **trainset** — 영향 없음(코드·산출 그대로 — 사본만 떠 감, 원본이 바뀌면 eval 의 사본 시험이 실패해 알림) ⑦ **pbench·derive** — 영향 없음(봉인 그대로) ⑧ **prep** — 영향 없음(Q2-186 (나)를 고르면 그때) ⑨ **pmodel-verify** — 고치지 않음(`gr-1` 은 eval 규칙).

**구현 회차로 넘긴 것(보완 회차 — 감사 S14~S18, 문안만 정함)**:

| 감사 | 무엇 | 담당 · 회차 |
|---|---|---|
| S14 | 단계 격리 시험의 소유표 — `test_fx_stage_isolation_te.py` 의 `OWNER_STAGES["eval.yaml"]`: `eval.held_suites` 를 실키로 바꾸면 eval.yaml 이 (추가 차단 목록을 거쳐) 본 학습 mix 의 상류가 됨. 21.7 의 `test_p1_close_te.py` 선언 집합과 함께 고침 | test-engineer · H5 |
| S15 | 과제마다 `block_view.question` 의 정의 — 실제 사건 적용(사실 칸 이음 프롬프트에서 지시문을 뺀 글) · 판례 참조조문(판시사항 구간) · 기한 계산(틀 상황 + 물음 문장, 답 꼴 지시 뺌) · 법령 근거 찾기·쟁점 판단·근거 충실성(원천 질문 칸). 구현이 이 정의로 짓고 묶음 머리에 과제별 `block_view_rule` 문자열을 적음 | tool-builder eval · H1·H2 |
| S16 | 기한 계산 규칙 15 개가 평가 날짜 창(2023-11~2024-12)에 시행 중이었는지 — 규칙표에 시행일 칸이 없음 ㉡. data-engineer 가 근거 조 개정 이력을 확인해 measure 로 적고, 창 안 개정이 있는 규칙은 사람에게 보고. 묶음이 규칙 15 개라 규칙 묶음 붓스트랩 구간이 불안정할 수 있음 — verdict 재정의 회차(H7)가 구간 방식을 정함 | data-engineer · H6 / verdict · H7 |
| S17 | 조사 문서 `docs/research/2026-11-19_final-eval-expansion.md` 의 삭제된 「공개 14일 규칙」 잔존(192·364·386행) — 이 회차가 정정 표시를 붙임(본문은 그대로) | 끝남(보완 회차) |
| S18 | 신뢰성 벤치는 권리상 학습 허용이라 추가 차단 목록 밖 — 한계 각주로 둠(21.5) | 끝남(문안) |

**구현 회차로 넘긴 것(재감사 `docs/reviews/2026-11-19_eval-s21-reaudit.md` S23~S27 — 문안은 구현 회차가 그 계약과 함께 맞춤)**:

| 감사 | 무엇 | 담당 · 회차 |
|---|---|---|
| S23 | 근접 대조 빠짐 막기 대상 목록을 한 목록으로 — mix §26.3 `inputs.near_covered` 는 rl `pairs_external` 을 넣고 21.2.7 「빠짐 막기」는 뺌. 둘 다 blend `derived`(training_jsonl — ㉡ 재감사: mix tool.toml `derived` 는 지금 `commands = ["cpt","blend"]`)를 뺐고 `gennear` 에도 그 역할이 없다 → 한 목록으로 맞추고 「mix §23 구현 전에는 blend `derived` 입력 거부」 한 줄 | contract-designer + tool-builder mix · H4b(목록) / tool-builder eval · H4c(`gennear` 역할) |
| S24 | mix §26 `bm-1` 서술 — ① rl 과제 대화 = `messages`(고침 — mix §26.2) ② blend 적용 범위 = 문답 입력 `qa`·`rule_qa`·`derived` 만(`rephrase`·`corpus` 는 문서 거름) — `inputs.block_material` 이 문답 아닌 입력을 거부하지 않게 ③ blend 탈락 셈 = `mix.blend_ledger.qa.dropped.blocklist`(고침 — mix §26.4) | ②: tool-builder mix · H4b |
| S25 | `trainblock` 은 대화형 벤치에서 첫 사용자 발화만, mix `bm-1` 은 발화마다 — 「발화마다」로 맞춤(㉡ 재감사: 지금 평가 전용 원천에 대화형 0) | tool-builder eval · H3 |
| S26 | 흔한 질문 규칙이 실제로 줄이는 범위(㉡ 재감사 셈 — KoBBQ 518/518 등). 기출의 흔한 줄기는 v0.1 차단 목록(봉인)에 이미 질문 열쇠로 있어 과잉 차단 감시 measure 의 기출 몫은 이 규칙으로 줄지 않음 — 표본 단계에서 읽는 법 한 줄(measure 설명) | tool-builder eval · H3 / data-engineer · H6 |
| S27 | `gennear` 두 시점 — 레시피 문안은 고침(21.6 `eval_gennear_pre`·`eval_gennear`). ① 결과 `near_items` 가 생산에 들어가는 입력 자리와 ① 봉인 묶음(final_gen)의 근접 대조 자리(봉인 묶음을 열린 단계가 읽지 않는 길)는 생산 계약 몫 | 생성 평가 생산 계약 회차 · H4c 전 |

### 21.9 v1 에서 가져온 것 · 버린 것(D2-0054)

- 읽은 곳(읽기만): `dsm/pipeline/dsm_core/blocklist.py`(머리말 — 「쓰는 쪽과 읽는 쪽이 정규화를 나눠 가져 한 글자 갈리면 차단이 조용히 0」, 그래서 규칙을 한 곳에) · `dsm/pipeline/dsm_core/contam_score.py`(이름만).
- 가져온 것: 교훈 — 정규화 사본은 시험으로 묶고, 산출 열쇠는 입력에서 다시 지어 대조(`eval.trainblock_covers`).
- 버린 것: v1 의 n-어절 슁글 근접 대조 — v2 차단 목록은 정규화 문자열 일치만(근접 대조는 뒤로 — types `blocklist` 주석). 〔보완 — D2-0546〕 생성 평가 문항에 한해 근접 대조를 더하되 v1 슁글이 아니라 기존 사람 값 `holdout.near_dup`(길이 적응 글자 5-그램)을 쓰고, 결과는 학습 쪽 질문 열쇠로 정확 일치 차단에 얹는다(21.2.7 — 소비자 mix 의 대조 방식은 그대로). 생성 답의 인용 검사·Holm 은 v1 에 없음(새로 정함).

### 21.10 ~~사람이 정할 것 → `docs/decisions/open.md` Q2-185 ~ Q2-188~~ → 사람 결정 D2-0545 ① 로 넷 모두 추천대로 닫힘(2026-11-19)

- Q2-185 실제 사건 적용(2차 결과)의 주 지표 = **적용 조문 · 노출 제외 · 평균 F1**(21.3.2 ①·21.5).
- Q2-186 새로 들일 벤치의 문서 쪽 대조 = **문답 쪽 차단만 · 보고 각주**(21.2.5·21.5).
- Q2-187 SNU Ko-IFEval = **들임**(지시 따르기 보조 · 추가 차단 목록 입력 — 21.5·21.6).
- Q2-188 = **115 쟁점 판단은 형사부터 채움**(결정 문구 그대로 — 21.3.2 ③). 법령 근거 찾기의 층 순서는 이 결정이 아니라 계약 처음 설계(21.3.2 ②).
- 이 보완 회차가 새로 연 사람 결정은 없다. 생성 평가 묶음의 생산 계약·D2-0547 갈래 점검표(조율자)·형식 제약 학습 자료의 담당 도구(D2-0549)는 각 회차 몫.

### 21.11 수용 시험(EV-30 ~ EV-44 — test-engineer 몫, 감사 S13 · 문안)

§20.10 의 EV-22~29 는 이 절의 이름으로 읽는다(`case_suite` → `held_suite`, `cases_input_mismatch` → `held_input_mismatch`, `cases`·`caseeval` → `heldsuite`·`heldeval` — §21.1).

EV-30 `trainblock` 이 학습 원천(권리 train ≠ deny) 반입을 받으면 `input_invalid`, 아무것도 쓰지 않음(음성 대조) · EV-31 질문 칸이 빈 `prompt_only` 합성 기록 → 지시문 칸으로 열쇠가 지어짐 · 두 칸이 다 빈 비제외 기록이 있는 원천 → `trainblock_source_empty`(전체 합이 0 이 아니어도) · EV-32 같은 줄기가 정답이 다른 두 기록에 나오면 `question` 열쇠 없이 `question_answer` 만, `generic_question_keys` = 1 · 정답 없는 꼴은 되풀이돼도 `question` 열쇠 · EV-33 정규화 사본 셋(eval·pbench·mix)이 같은 합성 글 묶음(NFC·전각·공백·문장 부호 경계 사례)에서 같은 열쇠 · EV-34 `eval.trainblock_covers` — 산출에서 열쇠 하나를 지운 사본을 넣으면 실패 · EV-35 `suites` 의 보존 목록이 둘로 갈리면 `input_invalid` · EV-36 `heldsuite` 과제별 역할 표 — 과제 밖 역할이 오거나 필수 역할이 없으면 `input_invalid`(조용히 다른 과제로 돌지 않음) · EV-37 `inputs.registry_qa_lineage` 는 `case_qa`·`issue_qa` 에만 — 보존 목록 부모에 없는 행정법 반입을 `law_qa` 로 주면 통과, `issue_qa` 로 주면 `held_input_mismatch` · `law_train` 산출 resolved_config 의 `params.registry_final` 이 다른 판이거나 null 이면 `held_input_mismatch`(판정 재료는 manifest 부모가 아님 — 재감사 S19; 실제 승인 산출 `aihub-criminal-sft` 꼴의 부모 목록으로 통과해야 함) · EV-38 기한 계산 — `calc_sheet` 가 없거나 `calc_sft`·`calc_rl` 산출 resolved_config 의 `params.calc_sheet` 와 다르거나 그 참조가 null 이면 거부(실제 승인 산출 `law-sft` 꼴의 부모 목록 — 시트 없음 — 으로 통과해야 함) · 학습 프롬프트와 같은 글·같은 (규칙, 기산일) 짝을 심은 합성 학습 산출 → `eval.calc_disjoint_from_train` 실패 · 평가 전용 틀 상수가 학습 틀과 고정 글이 같으면 시작 전 거부 · EV-39 적격 문항 < 규모 → `held_short`(조용히 적게 내지 않음), 0 → `held_empty` · EV-40 `held.prompt_no_expected` — 정답 조 열쇠를 프롬프트에 심은 사본 → 실패, 노출을 고르기 전에 빼는 과제는 그 문항이 `answer_in_prompt` 로 셈 · EV-41 `selected_ids_sha256` 가 같은 입력·seed 에서 같은 바이트, seed 를 바꾸면 달라짐 · EV-42 `gennear` — 근접 문턱 경계(20자 완전 일치 · 60자 Jaccard 0.8) 합성 쌍으로 걸림/안 걸림, 산출 열쇠 = mix `bm-1` 으로 지은 학습 기록 열쇠(mix 사본과 같음) · EV-43 레시피 폐포 셋 — 평가 전용 켜진 원천 ⊆ `bench_qa`, `heldsuite` 출력 ⊆ `suites`, 네 명령 run 입력에 `@approved` 없음 — 각각 하나를 빼거나 바꾼 레시피 사본에서 실패 · EV-44 eval `[compat]` — `evaluate`(EV-20 골든)·`forms`·`formcheck` 산출(표지·시트·확인)이 고치기 전 코드와 바이트 같음, 전후 `pmodel status` 의 그 단계들 「끝남(호환)」.

## 22. 구현 기록(떼어 둔 몫 평가 묶음 회차 H1 — 2026-11-19, §21.3 의 `case`·`law_basis`·`prec_articles` · tool-builder eval)

- **만든 것**(`tools/eval/src/pmodel_eval/`): `heldsuite.py`(과제 셋 짓기·표본·셈·경계 검사 — 순수 함수) · `heldflow.py`(명령 `heldsuite` 의 시작 전 검사·산출·종료 검사·명령 줄) · 규칙 파일 셋 `rules/held_case.json`(`rc-1`)·`held_law_basis.json`(`hs-law-1`)·`held_prec_articles.json`(`hs-prec-1`) — 과제마다 파일 하나(그 sha256 = 묶음 머리 `rule_sha256`; H2 과제는 새 파일을 더해 앞 셋의 sha 를 바꾸지 않음) · 기계 사본 `heldsrc.py`(trainset `qatasks.py` 의 `article_key`·`StatuteIndex`·`_facts`·`charge_items`·`charge_in_prompt` 등)·`heldsrc_doc.py`(trainset `doctasks.py` 의 `section`·`reference_keys`·`render_keys`·`law_name` 등)·`articles.py`(trainset·pbench·derive 와 바이트 같은 사본)·`_vendor/pmodel_verify`(검증기 정본 vf-3 — `pmodel_gen.devtools vendor sync --package verify`). 타입 `held_suite`·`held_results`(types.toml — `held_results` 는 선언만, 생산자 `heldeval` 은 H4).
- **v1 에서 가져온 것·버린 것(D2-0054)**: §21.9·§20.12 그대로(이 회차가 새로 읽은 v1 모듈 없음 — 계약이 v1 참고를 이미 정리해 port-from-v1 은 생략). 과제 셋은 v1 에 없는 생성형 평가.
- **실제 원천 건조 실행(㉠ 2026-11-19, 읽기만 — 출력 루트는 작업 폴더 밖 샌드박스에 상류 폴더 심볼릭 링크, `output/` 에 쓴 것 없음)**: 입력 = 보존 목록 `a2c512702d56`(v0.1 @v2) · 019 반입 `b4891246465c` · 형사법·행정법 반입 `6e1e8df4a628`·`926dc93a912f` · trainset `d875b044befe`·`5fc85765543f` · 법령 정제 `5d7fc3014a2d` · 판례 정제 `202ba460530d`. 두 번 돌려 content_id·`selected_ids_sha256` 가 같음.
  - `case`: 형사 288(적격) → 줄 있는 문항 285 · 죄명 285 줄 / 조문 278 줄 · 제외 `facts_missing` 6(3 문항 × 줄 과제 둘)·`articles_missing` 6·`articles_unparsed` 1 · 노출 죄명 76 / 조문 3 → 노출 제외 열 209 / 275 · 묶음 249(최대 3) · 우연 F1 죄명 0.129(「사기」 18) / 조문 0.229(「형사소송법 제364조」 30) · `unknown` 노출 1 문항(doc_ref 안 풀림). 계약 §20.4 의 수와 같음. `counts.selected` 는 줄이 있는 문항 수(285)라 §20.3 의 「288」과 셈 단위가 다름(288 은 `eligible`).
  - `law_basis`: 법령 문답 75,118 기록 가운데 보존 조 적격 1,998(형사 795 · 행정 1,203) + 노출로 뺀 13 = 2,011(조사 §5 T2 의 「799 + 1,212」와 정확히 같음) · 제외 `article_unlocated` 1,202 · 앞 층(형사)이 500 을 넘어 **500 모두 형사** · 묶음(`law:<정답 조>`) 293(최대 6) · 우연 0.012.
  - `prec_articles`: 판례 보존 문서 4,542 → 적격 2,098(시점 분리 429 · 그 밖 1,669) · 제외 `section_missing` 1,479·`answer_in_prompt` 961·`reference_missing` 4 · **시점 분리 429 + 그 밖 71 = 500**(노출 `held_out` 430 · `in_cpt` 70) · 묶음 500 · 우연 0.030. 노출 판정은 data-engineer 점검이 처음 판의 구멍을 찾아 고침: `article_keys` 만 쓰면 줄글에서 조 앞 낱말이 법령 이름에 붙어(「위와같은기재는민사소송법|제402조의3」) 정답 조가 판시사항에 그대로 든 문항을 놓침(처음 판 고른 500 가운데 240) → 「공백을 뺀 판시사항에 〈열쇠의 법령 이름〉〈제N조〉가 글자 그대로(뒤에 「의M」 없이)」를 더함(제외 381 → 961). **주의(사람 결정 안건)**: 고른 500 가운데 221 이 trainset 이 강화학습 정답으로 쓰지 않는 참조조문 이름 꼴(`reference_unparsed` — 「구 개인정보 보호법(2016. 3. 29. 법률 제…호로 개정되기 전의 것) 제59조」가 열쇠 이름 「구개인정보보호법(2016.3.29.법률로개정되기전의것」으로 읽힘·「현행 제71조」·「및」 잘림 꼴). 계약 문안(제외 = 열쇠 0 만)대로 넣었음 — 실제 법령 이름으로 정확히 답해도 그 줄의 F1 상한이 낮아짐(data-engineer 셈: 처음 판 기준 평균 상한 약 0.80). 뺄지는 사람이 정함. → **사람 결정 D2-0554 ④(선택 b)로 닫힘 — H2 가 적격에서 뺌(규칙 `hs-prec-2`, §23)**.
- **계약 문안과 다른 곳·더한 곳(계약 문안 갱신은 contract-designer 몫)**: ① 입력 역할은 H1 과제가 쓰는 여섯만 선언 ② 묶음 머리에 `block_view_rule`(감사 S15) ③ 도구 고유 검사 `eval.held_recompute`(입력에서 다시 지어 줄·머리·measure 대조)·`eval.held_gold_passes`(정답을 한 줄 답으로 적으면 검증기가 만점 — 019 참조조문 항목 안 줄바꿈 1건을 이것이 잡아 「한 줄 답」으로 폄) ④ 제외 사유 더함: `charges_missing`(case — 0건)·`prompt_missing`(law_basis — 0건)·`doc_missing`(prec — 0건) ⑤ measure 이름 `eval.held_suite`(묶음 수 `counts.groups` — S8) ⑥ 노출 표시 판정 재료: case = doc_ref 풀림(§20.3 문장), prec = 보존 목록 단위의 `train_policy`(exclude_doc → held_out, exclude_item → in_cpt — 정제 산출에는 보존 표시 칸이 없고 표시는 따로 `clean_marks` 산출에 있음) ⑦ 지시문의 답 꼴은 계약의 역따옴표(마크다운 표기)를 빼고 글자만(「마지막 줄에 답: <죄명>, <죄명> 꼴로 씁니다.」 — H4 렌더 회차가 바꿀 수 있음, 바꾸면 규칙 파일 sha 가 바뀜) ⑧ 법령 문답의 노출 판정 함수는 trainset `_lawqa` 몸 안의 식이라 기계 사본이 아니라 같은 식으로 다시 씀(합성 양성·음성 시험).
- **호환(`[compat]`)**: commands 는 그대로(`evaluate`·`forms`·`formcheck`). 표지·시트·확인 산출이 고치기 전과 바이트 같음 = `tests/test_eval_held_compat.py`(골든은 고치기 전 커밋 dbdd4e6 에서 잼), evaluate = EV-20. evaluate·forms 의 정체성에서 heldsuite 칸을 뺌(`checks.HELD_ONLY_KEYS`·`formsflow.HELD_FOREIGN` — 값이 있으면 param_invalid).
- **구현자 자기 시험**: `tests/test_eval_heldsuite.py`(과제 셋·역할 표·판 고정 사전 검사·규모 부족·표본·postcheck 음성 대조·기계 사본 대조) · `tests/test_eval_held_compat.py`. 정식 EV-30~44 의 H1 해당분(EV-36·37·39·40·41·44)은 test-engineer 몫.

## 23. 구현 기록(떼어 둔 몫 평가 묶음 회차 H2 — 2026-11-19, §21.3.2 ③④⑥ · 사람 결정 D2-0554 ④ · tool-builder eval)

- **만든 것**(`tools/eval/src/pmodel_eval/`): `heldissue.py`(`issue`·`grounding` 짓기 — 순수 함수) · `heldcalc.py`(`deadline` 짓기 · 평가 전용 틀 `tmpl-calc-eval-1` 상수 넷과 시작 전 상수 검사 · 학습 산출 겹침 셈) · `grounding.py`(채점 `gr-1` — eval 규칙, 지문 sha256 = 줄·머리의 `verifier.sha256`) · 규칙 파일 셋 `rules/held_issue.json`(`hs-issue-1`)·`held_grounding.json`(`hs-ground-1`)·`held_deadline.json`(`hs-calc-1`) · 기계 사본: `heldsrc.py` 에 trainset `qatasks.py` 의 115 지문 구간 빼기(`cut_answer_sections` 와 부품)·`ISSUE_ANSWER` 더함 · `calctasks.py`(trainset `calctasks.py` 의 틀·법령 문서 색인·조 글 대조·시트 행 열쇠 — 모듈 이름이 같은 까닭은 관문 사본이 원본 글 그대로 `from . import calctasks` 를 부르기 때문) · `heldsrc_review.py`(trainset `review.py` 의 `calc_gate` 와 부품 — trainset 공용 틀의 네 이름·해석례 상수 둘만 받침) · `datecalc.py`·`holidays.py`·`rules_calc.py`(바이트 같은 사본). 시험이 ast 구간·바이트로 원본과 대조(`test_trainset_copies_identical`·`test_modules_byte_identical_with_trainset`).
- **판례 참조조문 고침(D2-0554 ④)**: `reference_keys` 사본이 보류 사유를 내는 문항(trainset 이 강화학습 정답으로 쓰지 않는 꼴)을 `reference_unparsed` 로 셈하고 뺌 — `answer_in_prompt` 보다 먼저. 규칙 이름 `hs-prec-1` → `hs-prec-2`(한 이름의 뜻은 바꾸지 않음 — types `held_suite` 주석).
- **실제 원천 건조 실행(㉠ 2026-11-19, 읽기만 — 출력은 작업 폴더 밖 샌드박스, 상류 폴더 심볼릭 링크, `output/` 에 쓴 것 없음, 같은 입력으로 두 번 돌려 content_id·`selected_ids_sha256`·파일 sha256 모두 같음)**. 입력: 보존 목록 `a2c512702d56`(v0.1 @v2) · 115 반입 `2369d81d2adc`(@v3) · 115 정제 `b98d47481e58`(@v2) · 판례 정제 `202ba460530d` · 법령 정제 `5d7fc3014a2d` · trainset `law-sft` `8ddd0104b1fc`(@v2)·`law-rl` `b577c5248826`(@v2)·판정 시트 `9840999a4afd`(@v1) · 판정 파일 `recipes/police/reviews/trainset/rule_table-9c7bc0ea2a72.jsonl`(config `trainset.rule_calc` 값 그대로).
  - `issue`(content `72eed1c82ec7`): 115 기록 2,233 → 적격 2,129(형사 745 · 그 밖 1,384) · 제외 `polarity_unknown` 66·`reference_missing` 37·`passage_unresolved` 1 · **고른 500 모두 형사** · 묶음 482(최대 2) · 극성 긍정 285 / 부정 215 · 우연(최빈 극성 몫 × 최빈 집합 기대 F1) 0.016 · **지문·질문에 정답 조가 든 문항 346/500**(노출 제외 열 n = 154 — 열린 책 읽기 몫이 큼) · 지문 길이 중앙값·최대는 measure `detail.context_chars_selected` · `exposure` 모두 `in_cpt`. **주의(사람 결정 안건 — 아래 「남은 것」 ①)**: 고른 500 가운데 136 이 판례 참조조문에서 D2-0554 ④ 로 뺀 것과 같은 깨진 이름 꼴(예: 「범죄수익은닉의 규제 및 처벌 등에 관한 법률」 → 열쇠 이름 「처벌등에관한법률」). 계약 문안(제외 = 열쇠 0 만)대로 넣고 measure `detail.reference_unparsed_selected` 로 셈만 함.
  - `grounding`: 쟁점 판단 묶음 500 을 뺀 1,733 기록 가운데 사람 근거가 지문(정답 구간을 뺀 글)에 글자 그대로 있는 적격 **388(형사 68 · 그 밖 320) < 규모 500 → `held_short` 로 멈춤**(조용히 적게 내지 않음 — 계약대로). 제외 `evidence_not_in_passage` 1,278 · `polarity_unknown` 66 · `passage_unresolved` 1 · `evidence_unscorable` 0. 원인 ㉠: `summ_pass` 는 원문을 다듬은 발췌라 정답 구간을 뺀 지문에 글자 그대로 있는 것이 지문이 풀리고 극성이 있는 115 기록 2,166 가운데 525(지문 전문에서는 찾지만 판결요지 구간이라 정답 구간 빼기로 사라지는 것 462 — 기록 전체 기준). 재현 확인용으로 규모 388 로 따로 돌린 산출(content `e0ce5f176057`, 형사 68 · 그 밖 320, 묶음 337, 판단 우연 0.660, 사람 근거 길이 43~612자 중앙값 180, 지문 최대 48,231자)은 사람 결정 전 시험값이다.
  - `deadline`(content `017c4db47e21`): 관문 사본 = trainset 과 같은 결과(passed · 시트 행 64 · 판정자 2 · **채택 15** · 시트에 없는 `license_objection_60d` 는 `rule_not_adopted` 1) · 평가 창 2023-11-01~2024-12-31 의 평일 288 · **15 규칙 × 40 = 600**(틀 넷 각 150) · 적격 (규칙, 틀, 기산일) 14,908 · `beyond_holiday_table` 593((규칙, 기산일) — 1년·180일 규칙의 늦은 기산일) · 말일 연장 문항 135 · 우연 0.015 · **학습 산출과 겹침 0**(학습 (규칙, 기산일) 1,394 · 같은 프롬프트 0 · 같은 짝 0 · 학습 기산일이 평가 창 안 0 — `eval.calc_disjoint_from_train`).
  - `prec_articles`(content `d41f5696e7f7`, 규칙 `hs-prec-2`): 판례 보존 문서 4,542 → 적격 **1,403(시점 분리 230 · 그 밖 1,173)** · 제외 `section_missing` 1,479 · `reference_unparsed` 1,029 · `answer_in_prompt` 627 · `reference_missing` 4 · **시점 분리 230 + 그 밖 270 = 500**(노출 `held_out` 230 · `in_cpt` 270) · 묶음 498 · 우연 0.032. H1(시점 분리 429 + 그 밖 71)보다 시점 분리 몫이 줄었다(시점 분리 문서의 깨진 이름 꼴이 많음 — 시점 분리 적격 429 → 230).
  - H1 과제 `case`·`law_basis` 는 이 회차 코드로 다시 지어도 content_id 가 H1 건조 실행과 같다(`5f3daa084e5c`·`1a7ff6a23834` — H2 칸은 값이 있을 때만 정체성에 듦).
- **계약 문안과 다른 곳·더한 곳(구현 회차 보고 — 계약 문안 갱신은 contract-designer 몫)**: ① precheck 더함 `inputs.exclude_suite_match`(grounding 의 제외 묶음 = 같은 보존 목록·115 반입으로 지은 issue 묶음)·`held.calc_templates`(평가 전용 틀 상수 — 어기면 `internal_error`) ② `inputs.review_pin` 실패 이름 = `held_input_mismatch`(관문 사본의 `review_mismatch` 메시지를 실음 — eval 에 그 오류 이름이 없어 일반형) ③ 제외 사유 더함: issue·grounding 의 `source_excluded`·`prompt_missing`(0건), grounding 의 `evidence_unscorable`(사람 근거를 정답 꼴로 적어도 `gr-1` 만점이 안 되는 문항 — 0건) ④ deadline 은 `seed` 만(규모 = 채택 규칙 수 × `deadline.per_rule`, `size`·`strata` 를 주면 `param_invalid`), 줄 `stratum` = 규칙 id, `reason` = `base_window`, 머리 `size` = null ⑤ 파라미터 `deadline{base_window{from, to}, per_rule}`(config `eval.held_suites.deadline`)·`rule_calc`(config `trainset.rule_calc` 통째 — `per_rule_max` 는 받기만 하고 정체성에서 뺌: trainset 학습 상한을 바꿔도 평가 묶음이 낡지 않게) ⑥ issue 의 우연 칸 = 계약 글자 그대로 「최빈 극성 몫 × 최빈 참조조문 집합 기대 F1」(상수 답 전략의 정확한 기대 점수와는 다를 수 있음 — `set`·`count` 는 참조조문 집합) ⑦ `gr-1` 의 글자 셈에서 공백 글자를 뺌(사람 근거가 줄바꿈을 품어도 줄마다 나눠 인용하면 만점이 되게 — 설계 범위 안의 결정), 빈 인용은 세지 않음 ⑧ grounding 줄 `gold` = `{polarity, evidence[], evidence_spans[[시작, 끝]]}`(지문 안 첫 자리, 코드포인트), `expected` = `[극성]`, `context.text` = 지문(NFC) ⑨ issue·grounding 의 지문은 정답 구간을 뺀 글의 NFC(trainset 학습 뷰 문서가 아니라 115 정제 문서에서 — 계약 「115 정제 `aihub-115-clean` — 지문 문서」) ⑩ 정답 한 줄 검사(`eval.held_gold_passes`)가 정답이 하나인 검증기(`exact-1`·`issue-1`)에 목록 대신 그 글을 넘기게 고침(H1 산출 바이트는 그대로 — `law_basis` content_id 같음).
- **v1 에서 가져온 것·버린 것(D2-0054)**: §21.9 그대로. 이 회차가 새로 읽은 v1 모듈 없음 — 기한 계산 부품은 trainset 사본이고 v1 `procedure.py` 와의 차이는 사본 `datecalc.py` 머리말에 이미 있음, 생성 답 인용 검사 `gr-1` 은 v1 에 없음.
- **호환(`[compat]`)**: commands 는 그대로(`evaluate`·`forms`·`formcheck`). 표지·시트·확인 산출 바이트 같음 시험(`tests/test_eval_held_compat.py`)·EV-20 통과, evaluate·forms 정체성에서 H2 칸을 뺌(`checks.HELD_ONLY_KEYS`·`formsflow.HELD_FOREIGN` 에 더함). 전후 `pmodel status`(읽기 전용 공간 — 기준 커밋 사본 대 이 회차 작업본)의 단계 상태 차이: **0**(116 단계 — `eval_item_forms`·`eval_item_forms_check`·기준점 `baseline_*` 「끝남(호환)」 그대로).
- **구현자 자기 시험**: `tests/test_eval_heldsuite_h2.py`(issue 층·지문 구간·노출 표시 · 혈통 불일치 · grounding 이 issue 와 겹치지 않음·근거 구간·제외 묶음 불일치·규모 부족 · `gr-1` 채점 규칙 · 판례 깨진 이름 제외 · 평가 틀 상수 검사·평가 창 · 기한 계산 짓기(틀 돌려 채우기·재현·seed·규모 부족·채택 0) · 학습 기록 읽기 · 하위 프로세스 종단(채택 13 = 시트 밖 1·「틀림」 1 뺌) · 시트 판 고정·판정 파일 sha·창·size 거부 · 학습 겹침 → postcheck 실패 · postcheck 음성 대조 둘). 시험 재료 `tests/held_support_h2.py`(기한 계산 조 글은 trainset 시험 fixture `trainset_calcfix.LAW_ARTS` 를 그 자리에서 읽음). 정식 EV-30~44 의 H2 해당분(EV-36·38·39·40·41)은 test-engineer 몫.
- **data-engineer 점검(2026-11-19 — 산출 넷 전수 재계산, 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/h2/de/`)**: 수지·적격 수·`selected_ids_sha256`·근거 구간 388/388·만료일 600/600(독립 계산)·학습 겹침 0·판례 깨진 이름 0 모두 통과. 어긋남 둘(모두 아래 ①과 같은 뿌리): issue 정답 열쇠 이름 깨진 줄(그쪽 느슨한 정의로 126/500) · issue `answer_in_prompt` 가 false 154 가운데 29 를 놓침(27 은 열쇠 이름이 깨져 글자 대조가 안 됨, 2 는 「형사소송법은 제161조의2」처럼 조사가 끼임 — 오탐 0). `gr-1` 음성 대조: 한 글자 인용도 `faithful`, 지문 통째 인용은 `hit` — 계약대로 글자 F1 이 이를 깎으므로 보고는 충실 비율을 글자 F1 과 함께 읽어야 함(지표 해석 주의 — 계약 문안 몫).
- **남은 것(사람·조율자)**: ① 115 쟁점 판단에도 깨진 이름 꼴 정답 제외(D2-0554 ④ 와 같은 판정)를 넣을지 — 넣어도 형사 적격 529 ≥ 500 이라 묶음은 그대로 형사 500(추천: 넣음 — 같은 F1 상한 문제) ② 근거 충실성 규모(적격 388 < 500 — 규모 388 로 줄임 / 「글자 그대로」를 문장 단위로 넓힘(계약·`gr-1` 고침) / 쟁점 판단이 근거 적격 기록을 먼저 피하게(설계 고침) — 추천: 규모를 적격 수로) ③ trainset 판례 참조조문 과제(T8)의 판시사항 노출 구멍 — 승인 강화학습 산출 `precedent-rl`(`15a33aeeb6e7`) 48,928 가운데 정답 조 하나 이상이 판시사항에 든 것 8,677(17.7%, `article_keys` 겹침만 보면 1,024), 정답 조 모두 든 것 453 · 지시학습 `precedent-sft`(`f2a03aab5625`) 69,735 가운데 16,030 — trainset 거름은 정답 목록 전체 글이 프롬프트에 그대로 있을 때만 뺌(`build.rl_leak`). trainset 코드는 고치지 않음(보고만) ④ 기한 계산 S16(규칙 15 개가 평가 창에 시행 중이었는지)·근거 충실성 지문 최대 48,231자(heldeval 렌더 길이 예산)는 H4·H6 몫.

### 23.1 판례 정답 노출 판정 넓힘 — 법령 이름 정규화(2026-11-20 — 사람 결정 D2-0557 ① · tool-builder trainset·eval 함께)

- **바꾼 것**: 판례 정답 노출 판정을 새 모듈 `pmodel_eval/precleak.py` 로 옮김(**정본** — trainset `pmodel_trainset/precleak.py` 가 바이트 같은 사본, trainset 시험 `test_trainset_t8_leak.py` 가 대조; `heldsuite.prec_answer_in_prompt` 는 이 모듈의 함수를 가져다 씀 — `heldissue` 의 쟁점 판단 노출 표시도 같은 함수). 판정 규칙 판 `prec-leak-2` = H1 의 ①(`article_keys` 겹침)·②(공백 뺀 글에 「법령 이름+제N조」) + **③ 정규화 대조**(§21.3.2 ⑤ 제외 칸 — 띄어쓰기 없는 꼴로 비교·괄호 개정 연혁 지움·따옴표 너머 이름·「구」「신」 뗌·이름 뒤 조사 하나·「같은 법」「동법」과 이름 없는 이음은 앞 이름·부칙은 본칙과 따로). 규칙 이름 `hs-prec-2` → **`hs-prec-3`** · `hs-issue-1` → **`hs-issue-2`**(규칙 파일 `doc`·`answer_in_prompt` 문안 갱신 — 한 이름의 뜻은 바꾸지 않음). 사람 지시의 「경찰 기출 표기」 확인 결과는 trainset.md §18.13(기출 2022~2025 시행분에서 공식 띄어쓰기 꼴 549 · 붙인 꼴 25 — 두 꼴이 섞이므로 비교에 공백을 쓰지 않음).
- **묶음 수 영향**(㉠ H2 와 같은 입력·params 로 건조 실행 — 출력은 작업 폴더 밖 `/home/knpu/.claude/jobs/e23e1d7f/tmp/t8b/evdry/`, 두 번 돌려 items 샤드 sha256 같음): `prec_articles`(content `36ec513daac4`, `hs-prec-3`) 적격 1,403 → **1,389**(시점 분리 230 → **228** · 그 밖 1,173 → 1,161) · 제외 `answer_in_prompt` 627 → **641**(+14 — 「같은 법」·띄어 쓴 이름·「제」 없는 조 표기) · 고른 500 = 시점 분리 228 + 그 밖 272(`selected_ids_sha256` 바뀜) · 묶음 498 · 우연 0.032 그대로. H2 의 고른 500 가운데 첫 판 판정이 노출로 보는 줄 3(data-engineer 원문 대조 — 모두 「같은 법 제N조」 진짜 노출), 최종 판(「제」 없는 조 표기 더함)은 「형법 195조」 꼴 2 를 더 뺌. `issue`(content `897d17f6986f`, `hs-issue-2`) 적격·고른 500·`selected_ids_sha256` 그대로, **노출 표시 346 → 387**(+41 — data-engineer 가 H2 에서 짚은 놓침 29 의 꼴: 깨진 열쇠 이름(괄호 연혁)·「형사소송법은 제161조의2」 조사). `case`·`law_basis`·`grounding`·`deadline` 은 이 판정을 쓰지 않음.
- **낡음**: heldsuite 산출은 아직 없음(실행 단계 배선 전) — 낡을 run 0. `evaluate`·`forms`·`formcheck` 경로 밖이라 `[compat]` 그대로(표지·시트·확인 산출 바이트 같음 시험 `test_eval_held_compat.py` 통과).
- **시험**: eval 시험 전체 156 통과(+ 느린·GPU 21 통과) · `toolspec --check` 통과 · `test_eval_heldsuite_h2.py` 의 규칙 이름 기대값 `hs-prec-3` 으로. 정규화 대조의 경계 시험은 trainset `test_trainset_t8_leak.py`(같은 모듈 바이트) — eval 수용 시험(EV-30~44)의 판정 경계 보강은 test-engineer 몫.
- **남은 것(조율자)**: 사람 결정 D2-0555 ②(115 쟁점 판단의 깨진 이름 정답 제외)는 이 회차 범위 밖 — 그 회차는 규칙 이름을 `hs-issue-3` 로 올려야 함(`hs-issue-2` = 이 회차의 노출 표시 판정).

## 24. 최종 평가 품질 확인 — 두 에이전트 확인 · 「제외 목록」(사람 결정 D2-0564 ①②③ · D2-0566 · D2-0567 · D2-0520 · D2-0571, 계약 문안 2026-11-20 — QC1·QC2·QC3 구현, 이름은 구현대로 갱신)

> **D2-0571 갱신(2026-11-20 — 구현 이름을 계약 이름으로)**: 산출 역할 `qc_sheet`·`qc_exclusions`(옛 문안 `sheet`·`qc`), qcapply 의 시트 입력 `judged_sheet`(옛 `sheet`), 씨앗 칸 `qc_seed`(옛 `seed`), bench 지문 입력 `bench_text`(새), 시트 머리 `ref_texts`(옛 `law_ref` 칸)·`pre_excluded_items`(새), 단위 원소 `subsets`(새), 사유 코드 `rule_sample_failed`(새), 도구 고유 종료 검사 `eval.qc_` 접두(옛 `qc.sheet_recheck`·`qc.covers_gate`·`qc.recheck`). 입력 역할 `law_ref` 는 그대로. **시트 rows 에 원 문항 id 없음**(② — row_id ↔ 문항 id 대응은 `key` 에만) · **신뢰성 벤치는 대상 아님**(①) · **KCL 현행 법령 대조**(④ — 규칙 판 `fq-2`). 아래 본문의 `fq-1` 은 채택 규칙의 문안 이름이고, 규칙 파일 판은 `fq-2`(= fq-1 + KCL `law_current`) — 채택 규칙 자체는 같다.

> 근거: 장부 D2-0564(① 최종 평가의 모든 문항은 기계 검증 또는 두 에이전트 독립 확인을 통과해야 포함 · 엇갈림은 제외 · 사람 판정 없음 · 판정 고정 파일 · 사람은 제외율·사유 요약만 ② 외부 벤치 품질 직접 점검 ③ 봉인 2026 기출 확인용 1회 열람 — 판정 파일엔 번호·판정만, 열람 사실 기록) · D2-0566(① 외부 벤치 포함 기준 = 결함률 95% 구간 상한 5%, 벤치당 두 번째 에이전트 표본 80 ② MMLU-Pro 층화 2,000 두 에이전트 통과분 ③ KITE 한국어 고유 100 전수 · KITE 일반 427 제외 ⑥ KBL 2019 이전 문항 현행 법령 대조) · D2-0567(수능 출처 하위 제외 — 반입 회차) · D2-0520(에이전트 판정은 고정 데이터 파일 — 실행 단계는 그 파일만 읽음). 조사 `docs/research/2026-11-20_external-bench-qc.md` §4(두 에이전트 본 확인 설계) · `docs/research/2026-11-19_final-eval-expansion.md`. 선례: trainset 판정 시트·판정 파일(`recipes/police/reviews/trainset/*.jsonl`, config `trainset.interp_polarity_gate`·`trainset.rule_calc` 의 `filled_path`·`filled_sha256`) · §18 의 `forms`→`formcheck`(사람이 채운 양식 고정) · 생성 갈래 판정 꼴 `gv-review-1`(`docs/design/geneval-production.md` §5). **봉인 도구 pbench·derive 의 코드·tool.toml·봉인 묶음은 고치지 않는다. 2026 기출 문항 내용은 이 문서에 옮기지 않는다.** 수치 표기: ㉠ 이 회차가 셈 · ㉡ 계약·설정·조사 원문에서 읽음.

### 24.1 한 줄 요약과 흐름

eval 에 명령 둘 — **`qcsheet`**(확인할 문항을 원천 칸 그대로 시트로: 정답 모르고 풀 칸 `rows` 와 정답 열쇠 `key` 를 가름) · **`qcapply`**(두 에이전트 판정 파일을 읽어 채택 규칙으로 가른 **글 없는 「제외 목록」** `qc_exclusions`) — 을 더하고, 이미 있는 채점 명령 `evaluate`·(구현 전) `heldeval` 이 그 목록을 **선택 입력 `qc`** 로 받아 제외 문항을 `dropped_items`(사유 `qc_excluded`·`qc_unchecked`)로 뺀다. **「통과 묶음」은 따로 만들지 않는다** — 봉인 묶음은 고칠 수 없고(D2-0475), 열린 묶음(`held_suite`)도 같은 길로 빼면 묶음의 `selected_ids_sha256`·`trainblock` 폐포(§21.2.3 ⑩)·`heldsuite` 산출이 그대로이고 봉인·열린 묶음이 한 장치를 쓴다(설계 범위 안의 결정).

```
[실행 시점 — pmodel 명령만]                                    [개발 시점 — 조율자가 에이전트로, 결과 파일만 들어감]
 반입 기출(열린 ingest 산출) ─┐                                 
 떼어 둔 몫 묶음(held_suite @v) ├─▶ eval qcsheet ─▶ qc_sheet ──▶ 판정자 A(opus)·B(sonnet), 세션마다 「행 열기 → 정답 모르고 풀어 굳힘 → 열쇠 열기 → 판정」
 외부 벤치 반입(평가 전용) ───┘    (rows | key | 지문 대조용 지문)       → recipes/police/reviews/finalqc/<범위>-<시트 12>.jsonl (+ .prompt.txt · .access.jsonl)
                                                                            → config eval.final_qc.review.<범위>{filled_path, filled_sha256, access_path, access_sha256}
                                   eval qcapply ◀────────────────────────────┘
                                     → qc_exclusions(글 없음: 문항 id · 통과/제외 · 사유 코드 · 벤치 단위 판정)
 evaluate(봉인 기출 — report 단계) · heldeval(열린 묶음) ◀── 선택 입력 qc → 제외 문항은 dropped_items, 점수는 통과분만
 분석 계획 고정 문서 ◀── qc_exclusions content_id · passed_ids_sha256 (품질 확인 → 고정 순서)
```

### 24.2 대상과 방식

| 범위(`scope`) | 대상 | 방식 | 문항 수 | 쓰는 쪽 |
|---|---|---|---|---|
| `polqa` | 기출 주 결과 1,414 ㉡(2026 `suite-final-heldout-v01` 418 + 2022~2025 `suite-final-aux-v01` 996) | (나) 두 에이전트 전수 + **현행 법령 대조** | 시트 = 2026 반입 기록 420 + 고정 gate 목록 1,000 = **1,420 행** ㉡(config `holdout.polqa_split`) — 봉인 묶음 ⊆ 시트(24.3) | `evaluate`(최종 평가 report 단계 둘) |
| `held:case` | 실제 사건 적용 288 ㉡ | (나) 전수 | 288 | `heldeval` |
| `held:law_basis` | 법령 근거 찾기 500 ㉡ | (나) 전수 + 현행 법령 대조 | 500 | `heldeval` |
| `held:issue` | 115 쟁점 판단 500 ㉡ | (나) 전수 + 현행 법령 대조 | 500 | `heldeval` |
| `held:prec_articles` | 판례 참조조문 500 ㉡ | (나) 전수 + 현행 법령 대조(참조 조가 지금도 같은 조인지) | 500 | `heldeval` |
| `held:grounding` | 근거 충실성 500 ㉡ | (나) 전수(판단 극성·사람 근거 발췌가 판단을 뒷받침) + **채점 보정**(24.9.3 — 미달이면 「근거 적중」 지표는 최종 결과에서 빠짐) | 500 | `heldeval` |
| `held:deadline` | 기한 계산 600 ㉡ | (가) 기계 검증 — 정답은 날짜 계산기가 계산, 규칙표는 이미 두 에이전트 판정(D2-0520 · `trainset.rule_calc.filled_path`) + 이 범위의 **규칙 시행 시점 확인**(규칙 15 행 — 평가 기산일 창(config `eval.held_suites.deadline.base_window` 주석 제안) 동안 그 기간·계산 근거가 시행 중이었나) + **문항 표본 30**(규칙마다 2 — 끝에서 끝까지 정답 모르고 계산) | 45 행 | `heldeval` |
| `bench:<벤치>` | 외부 벤치(보조·망각 감시 — D2-0548·D2-0566) | (나) 표본 — 판정 단위마다 80(D2-0566 ①), 결함률 Wilson 95% 상한 ≤ 기준(config) 이면 단위 포함 | 단위 14 × 80 = 1,120(24.12 — 신뢰성 벤치 빠지고(D2-0571 ①) KBL 연도 없는 하위 단위가 더해져(③) 단위 수 그대로) | `evaluate` |
| `bench:<벤치>` 전수 | MMLU-Pro 층화 2,000(D2-0566 ②) · KITE 한국어 고유 100(D2-0566 ③) | (나) 전수 — 통과분만 평가 | 2,100 | `evaluate` |
| 생성 갈래 ①~④ | 생성 평가(D2-0550·D2-0554) | **이 절 밖** — 이미 생산 계약의 두 에이전트 합의(`gv-review-1`)가 D2-0564 ① 「생성 갈래(설계대로)」를 채움. 다시 확인하지 않음(24.4.6) | — | 생산 계약 |

- **② 서술형·근거 충실성이 「빠질 수 있음」의 뜻**: 문항 확인을 통과해도 **채점이 보장되지 않으면 그 지표를 최종 결과에서 뺀다** — ② 서술형은 생산 계약 `gencalib`(`meets = true` 일 때만 보고 — `docs/design/geneval-production.md` §6.4 그대로), 근거 충실성은 같은 명령의 새 종류 `ground`(24.9.3). 판단 정답률·인용 충실 비율(지어낸 인용 비율)은 규칙 채점이 글자 그대로 확인하므로 보정 대상이 아니다.
- **외부 벤치 판정 단위(설계 범위 안의 결정 — 조사 §4.2)**: 표본 결함이 몰린 하위와 확인 항목이 다른 하위는 따로 80 — KBL(2019 이후 · **2019 이전**(현행 법령 대조 — D2-0566 ⑥)), KMMLU-Pro(비법률 — 망각 감시 주 읽기 · 법률 — 보조·현행 법령 대조), HRM8K(KSM 중 수능·경시 출처를 뺀 나머지(D2-0567) · 번역 수학). 나머지 하나씩: KCL·KMMLU-Redux·HAE-RAE 1.1(날짜 이해·가사 복원·수능 출처 하위는 반입에서 빠짐 — D2-0566·D2-0567)·KoSimpleQA·KoBBQ·koifeval·SNU Ko-IFEval(반입 뒤). **KITE 일반 427 은 대상 아님**(D2-0566 ③ 제외). **신뢰성 벤치(AI Hub — 학습 허용 원천)는 품질 확인·최종 평가 대상 아님**(D2-0571 ① — `inputs.bench_eval_only` 가 거부하는 원천과 같음). **KBL 연도 없는 지식·추론 하위(798 — §25 건조 실행)는 별도 단위**, KMMLU-Pro 법률/비법률은 분야 칸으로 가름(D2-0571 ③ — 하위 이름·단위 정의는 벤치 반입 회차).
- **조사 표본 30(한 에이전트)은 다시 쓰지 않는다**(설계 범위 안의 결정): 그 판정은 「불일치만 정답을 보고 판정」·점검 항목 없음·뽑는 규칙이 다른 선별용이었다(조사 §1·§4 ①). 같은 판정 파일 안에 두 절차가 섞이지 않게 두 판정자 모두 새 시트의 80 을 처음부터 판정한다 — 비용 증가는 단위당 opus 50 행 정도(24.12).

### 24.3 봉인 기출 — 봉인 묶음을 열지 않고 확인하는 길

1. **봉인 묶음(`final_heldout`·`final_aux` tier 의 eval_suite)은 입력으로 받지 않는다**: 받으면 spine §5.7 이 그 단계에 `opens_sealed` 를 요구하고, 그 tier 를 여는 단계는 레시피에 하나(`kind: report`)뿐이라 확인 단계가 최종 평가의 1회 열기를 써 버린다.
2. **대신 열린 반입 산출을 읽는다**: 2026 = `art://ingest/polqa-v1-heldout-qa@v<N>`(원천 `holdout.final_heldout_sources` — 전 기록 420 ㉡), 2022~2025 = `art://ingest/polqa-v1-qa@v<N>` 가운데 **고정 gate 목록 1,000**(pbench 개발 묶음이 고정한 id 목록 — 승인된 `suite-tune-v0` 의 measure `pbench.dev` 의 `exam_split.gate_ids`, sha256 = config `holdout.final_aux_gate_ids_sha256` 고정 기록과 같은지 시작 전 대조 — pbench `inputs.gate_ids_fixed` 와 같은 값의 집). 지문 문항은 반입 글 산출(`polqa-v1-text`·`polqa-v1-heldout-text`)의 지문을 행에 붙인다(봉인 생산 `holdout_v01` 의 `context` 와 같은 재료). 묶음 문항 id = 반입 기록 id 라(`qa:<원천>:<경로>:<n>`) 이음이 결정적이다. 시트(1,420) ⊇ 봉인 묶음(1,414 — 봉인 생산에서 빠진 6 은 판정은 받되 쓰이지 않음, `qc_exclusions` 에 `scope_extra` 로 셈).
3. **반입 산출은 원래 열린 산출**이라 시트가 새 노출 길을 만들지는 않는다(봉인은 묶음 tier·접근 장부의 일). 막을 것은 ① **저장소·로그에 글이 남는 것**(24.6) ② **열람이 기록 없이 되풀이되는 것**(24.5). D2-0564 ③ 의 「1회」 = **판정자마다 한 회차**(round 1 — 한 판정자가 여러 세션에 나눠 읽는 것은 같은 회차, 회차를 닫은 뒤 다시 여는 길 없음).
4. **2022~2025 gate 문항도 봉인(`final_aux`)이다** — D2-0564 ① 의 대상 「기출 1,414」에 들어 같은 확인을 받고, 열람 장부·글 금지 규칙을 2026 과 똑같이 적용한다(③ 은 2026 만 적었지만 같은 봉인이라 같은 규칙 — 설계 범위 안의 결정).
5. **봉인 범위의 표본 실행**: `qcsheet` 의 `polqa` 범위는 `--limit` 실행에서 **행·열쇠를 쓰지 않고 셈(`sheet.json` 의 단위 수)만** 낸다 — 시범(파일럿)은 열린 범위(`held:*`·`bench:kbl`)로 지시문을 굳힌 뒤 봉인 범위는 전체 한 번(사람 원칙 「파일럿 먼저」와 봉인 1회의 맞춤, 설계 범위 안의 결정).

### 24.4 판정 꼴 `fq-review-1` · 채택 규칙 `fq-1`

#### 24.4.1 자리

`recipes/police/reviews/finalqc/<범위>-<시트 content_id 앞 12>.jsonl`(범위의 `:` 은 `-` 로 — 예 `held-issue-…`) + 지시문 사본 `<같은 이름>.prompt.txt` + 열람 장부 `<같은 이름>.access.jsonl`. 저장소에 싣는다(D2-0528 ⑤ 선례). 설정 `eval.final_qc.review.<범위 키>`(24.13)가 경로·sha256 을 가리킨다 — **범위마다 키를 따로 두어** 한 범위의 판정을 적어도 다른 범위의 run 이 낡지 않는다.

#### 24.4.2 줄 꼴(닫힌 열쇠)

`{row_id, judge, model, session, judged_at, prompt_sha256, blind, gold_ok, checks, verdict, codes, basis}`

| 열쇠 | 값 |
|---|---|
| `judge` | `agent-A` · `agent-B` — 판정자마다 시트 **모든 행** 한 줄씩(두 판정자 = 행 × 2 줄, 한 파일) |
| `model` | A = `claude-opus-5-5` · B = `claude-sonnet-5-5`(D2-0524 선례 짝). 두 판정자의 모델은 달라야 함 |
| `session` | 판정 세션 표지 — **한 세션은 한 판정자만**(같은 세션이 A·B 줄을 함께 내면 거부), 두 판정자의 세션 집합은 서로소 |
| `prompt_sha256` | 지시문 사본 `.prompt.txt` 의 sha256(두 판정자 같은 지시문) |
| `blind` | 정답 모르고 푼 결과를 **열쇠를 연 뒤 판정자가 스스로 대조한 값**: `match`·`partial`(집합·단답 꼴만)·`mismatch`·`abstain`(풀지 못함) · 규칙 행은 `null`. **보기 자리·답 글은 싣지 않는다**(문항 id + 보기 자리 = 정답표 — 봉인 범위에서는 그 자체가 누출) |
| `gold_ok` | 열쇠를 본 뒤 「정답이 맞다」 판정 `true`·`false` |
| `checks` | 점검 항목 → `true`·`false`·`null`(그 행 꼴에 해당 없음 — 해당 항목은 null 금지). 항목 이름·꼴별 해당 표 = 규칙 파일(24.4.3) |
| `verdict` | `pass`·`fail` — **결정적 일관성**: `pass` ⇔ `gold_ok = true` ∧ 해당 점검 모두 `true`(어긋나면 `review_mismatch`) |
| `codes` | 닫힌 사유 코드 목록(24.4.4) — `fail` 이면 하나 이상, `pass` 이면 `self_error`(정답 모르고 틀렸으나 정답이 맞음)만 허용 |
| `basis` | **봉인 범위(`polqa`) = `null`**(자유 글 금지 — 코드만). 그 밖 = 200자 이하 한두 문장, 문항·열쇠 글과 20자 이상 연속 일치 0(24.6 ①) |

#### 24.4.3 행 꼴과 점검 항목(규칙 파일 `rules/finalqc.json` — 판 `fq-2`, 그 sha256 = 시트·목록 머리 `rule_sha256`)

| 꼴(`family`) | 대상 | 정답 모르고 풀기 | 해당 점검 |
|---|---|---|---|
| `mcq` | 기출 · KBL · KCL · KMMLU-Redux · KMMLU-Pro · HAE-RAE · KoBBQ · MMLU-Pro | 보기 하나 고름(작업 폴더 파일에만) | `single_answer` · `not_ambiguous` · `not_broken` · `law_current`(법 영역 단위만: 기출 · KBL · **KCL(민법 — D2-0571 ④)** · KMMLU-Pro 법률) · `translation_ok`(번역 벤치만: MMLU-Pro 제외 — 원문 영어) · `time_ok`(시점에 묶인 사실) |
| `short` | 법령 근거 찾기 · HRM8K · KoSimpleQA | 답 적음 | `single_answer` · `not_ambiguous` · `not_broken` · `law_current`(법령 근거 찾기) · `translation_ok`(HRM8K 번역분) · `time_ok`(KoSimpleQA) |
| `set` | 실제 사건 적용 · 115 쟁점 판단 · 판례 참조조문 | 집합(죄명·조·극성+조) 적음 | `answerable`(정답 원소 하나하나가 주어진 사실·판시사항·지문에서 도출됨 — 경합범·작량감경 같은 사실 밖 조가 정답에 있으면 false) · `law_current` · `not_broken` · `polarity_ok`(쟁점 판단만) |
| `grounding` | 근거 충실성 | 극성 | `evidence_supports`(사람 근거 발췌가 그 판단을 뒷받침) · `not_ambiguous` · `law_current` · `not_broken` |
| `ifeval` | koifeval · KITE 한국어 고유 · SNU Ko-IFEval | 지시문만 읽고 「검사돼야 할 제약·매개변수」 목록 적음 | `label_matches_instruction`(채점 표지 = 지시문이 요구하는 것) · `scorer_params_ok`(채점기가 받는 매개변수 꼴 — 조사 §0-1 의 KITE 결함 꼴) · `not_broken` · `translation_ok`(번역분) |
| `rule` | 기한 계산 규칙 15 | 없음(`blind = null`) | `in_force_window`(평가 기산일 창 동안 기간·기산점·계산 근거 조가 시행 중) · `computation_ok`(계산기 규칙 행이 그 조대로) |
| `calc` | 기한 계산 표본 30 | 만료일 계산 | `not_ambiguous`(상황이 규칙 하나로 정해짐) |

- **`law_current` 의 기준 = 시트 머리에 적힌 법령 정제 산출**(`law_ref` 입력 — `art://prep/law-clean@v<N>`(+ 판례 문항은 `precedent-clean`)의 content_id 와 수집일). 판정자는 그 산출의 조문 글로 대조하고, 그 안에서 확인할 수 없으면 `law_current = false` + 코드 `law_unverifiable`(「보장할 수 없으면 포함 안 함」 — D2-0564). 판례 변경은 같은 항목에 코드 `precedent_changed`.
- **정답을 고쳐 살리지 않는다**(v1 `benchgate.py` 의 「재라벨 금지」 그대로): 틀린 정답·개정으로 바뀐 정답은 제외만 한다.

#### 24.4.4 사유 코드(닫힌 목록 — 규칙 파일)

`gold_wrong` · `multi_answer` · `ambiguous` · `broken_text` · `law_changed` · `precedent_changed` · `law_unverifiable` · `time_bound` · `translation` · `not_answerable` · `evidence_weak` · `label_mismatch` · `scorer_params` · `rule_not_in_force` · `rule_wrong` · `self_error`(통과 행에만) — 그리고 `qcapply` 가 붙이는 것: `split`(두 판정자 엇갈림) · `scope_extra`(시트에만 있고 묶음에 없음 — 셈만) · `rule_sample_failed`(기한 계산 표본 문항이 제외돼 같은 규칙의 나머지 문항을 뺄 때 — 24.4.5 ③) · `pre_<검사>`(24.7 ③ 기계 선거름).

#### 24.4.5 채택 규칙 `fq-1`(결정적)

1. **행 통과** ⇔ 두 판정자 모두 `verdict = pass`. 한쪽이라도 `fail` 이면 제외 — 사유 = 두 판정자 코드의 합집합, 엇갈리면 `split` 을 더함. **세 번째 판정자로 뒤집지 않는다**(사람 판정 없음 — D2-0564 ①, `gv-1` 과 같음).
2. 결정 문구 「둘 다 정답과 같음 또는 둘 다 정답이 맞다고 판정」의 옮김: `blind = match` 인데 `gold_ok = false` 는 일관성 위반이 아니라 점검 항목의 결함(모호·정답 둘)이어야 하므로 그때는 `codes` 가 그 결함을 말해야 함(아니면 `review_mismatch`). `blind ≠ match` ∧ `gold_ok = true` 는 `self_error` 로 통과 가능 — **두 판정자가 모두 정답 모르고 틀리고도 열쇠를 본 뒤 맞다고 한 행**(열쇠에 끌림의 위험)은 막지 않고 measure `both_blind_miss` 로 셈·보고(결정 문구가 허용 — 사람은 요약을 봄).
3. **기한 계산**: 규칙 행이 통과하지 않으면 그 규칙의 **문항 전부** 제외(`rule_not_in_force`·`rule_wrong` — 규칙 단위 결함은 모든 문항에 닿음); 표본 문항이 하나라도 제외되면 그 규칙 전부 제외(규칙표·계산기·틀 가운데 어디가 틀렸는지 문항 하나로 가를 수 없음 — 설계 범위 안의 결정). 표본에 들지 않은 문항은 규칙이 통과하면 통과(기계 검증 (가)).
4. **외부 벤치 단위 판정**: 단위의 결함 수 = (24.16 의 Q2-203 이 정하는 셈법 — 추천 = 두 판정자가 모두 결함 코드로 `fail` 한 행), 표본 n = 단위 행 − 두 판정자 모두 `abstain` 인 행. **포함 ⇔ Wilson 95% 상한(결함, n) ≤ `eval.final_qc.bench.defect_upper_max`**(D2-0566 ① 값 0.05). 표본에서 제외된 문항은 단위가 포함돼도 개별로 뺀다. 표본 확대 단계는 Q2-204.
5. 단위·범위별 **정책**(`qc_exclusions` 의 `sources.<원천>.policy`): `checked_only` = 시트에서 통과한 문항만 남기고 확인하지 않은 문항도 뺌(`qc_unchecked`) — `polqa`·`held:*`·전수 벤치(MMLU-Pro 2,000·KITE 고유 100) · `drop_failed` = 표본에서 제외된 문항만 뺌 — 표본 벤치.

#### 24.4.6 생성 갈래 `gv-review-1` 과 통일할 수 있나 — **봉투만 같이, 꼴은 따로**

- 같이 쓰는 것(구현 회차가 eval 안 공용 함수 하나로): 봉투 열쇠(`row_id·judge·model·session·judged_at·prompt_sha256·verdict·basis`) · 맞물림 검사(경로·sha·판정자 수·행 집합·모델 다름·세션 서로소) · `review.no_item_text` · 「세 번째 판정자 없음」.
- 따로 두는 것과 이유: ① `gv-review-1` 의 `blind` 는 보기 자리(0~3)를 싣는다 — 저작 문항은 보기 글이 저장소에 없어 자리만으로는 정답이 드러나지 않지만, 기출은 시행 기관이 공개한 원 보기 순서가 있어 「문항 id + 자리」가 곧 정답표다 → 이 꼴은 `match`·`mismatch` 자기 대조만 ② `gv-review-1` 의 `near_same`(학습 문답과 같은 문제)·저작 점검(학습 틀 꼬리·근거 원문 일치)은 사람 저작 문항에 뜻이 없음 ③ 이 꼴의 `gold_ok`·`law_current` 는 저작 꼴에 없음(저작 문항은 저작 지시가 개정 시점을 이미 점검).
- **생성 갈래를 이 절차로 다시 판정하지 않는다** — D2-0564 ① 이 「생성 갈래(설계대로)」라 적었고, `gv-1` 채택(두 판정자 채택 ∧ 정답 모르고 푼 답 = 정답 ∧ 점검 전부 예)은 `fq-1` 보다 엄격하다. 「통일」은 위 공용 함수까지.

### 24.5 열람 장부와 「정답 모르고」의 기록

판정 세션은 조율자가 띄우는 에이전트이고(실행 시점 에이전트 없음 — D2-0021), 그 절차는 **열람 장부** `.access.jsonl` 의 사건으로 남는다(모든 범위 같은 꼴 — 봉인 범위는 이것이 D2-0564 ③ 의 「열람 사실 기록」).

| 사건 `event` | 칸 |
|---|---|
| `open_rows` | `{session, judge, model, at, rows: [첫 row_id, 끝 row_id]}` — 시트의 `rows` 만 염 |
| `commit_blind` | `{session, at, blind_sha256}` — 정답 모르고 푼 답 파일(`work/finalqc/<범위>/<judge>/<session>.blind.jsonl`, git 밖)의 sha256. **열쇠를 열기 전에** 적음 |
| `open_key` | `{session, at, rows}` — 같은 범위의 `key` 를 염 |
| `close_session` | `{session, at, judged}` |
| `close_round` | `{judge, at}` — 그 판정자의 회차 끝(봉인 범위에서는 이 뒤 같은 판정자의 사건이 있으면 거부 — 1회) |

- `qcapply` 시작 전 검사 `inputs.access_ledger`: 세션마다 `open_rows` < `commit_blind` < `open_key`(시각 순), 판정 줄의 모든 행이 그 세션의 `open_rows`·`open_key` 범위 안, 판정 줄 `session` ⊆ 장부 세션, 봉인 범위는 판정자마다 `close_round` 가 하나 있고 그 뒤 사건 없음 — 어기면 `review_mismatch`. 장부 sha256 은 config `access_sha256` 로 고정.
- 기계가 보는 것은 **순서와 범위**까지다. 판정자가 정말 열쇠를 안 보고 풀었는지는 개발 시점 절차(조율자 지시·세션 분리)가 맡는다 — 고정 문구로 보고에 적음.
- 봉인 범위 열람이 끝나면 조율자가 장부(D2)에 「봉인 기출 확인용 열람 — 시트 content_id · 판정자·세션 수 · 기간」을 적는다(D2-0564 ③).

### 24.6 글이 저장소·로그에 남지 않게 — 검사 다섯

1. **`review.no_item_text`**(`qcapply` 시작 전 — 판정 파일·지시문 사본·열람 장부 셋): 봉인 범위 `basis = null`, 그 밖 `basis` ≤ 200자. 세 파일 어디에도 시트 `rows`·`key` 글과 **NFC·공백 지운 20자 이상 연속 일치 0**(생산 계약 `review.no_item_text` 와 같은 함수 — 공용).
2. **`eval.no_eval_text`**(두 명령 종료 검사 — 기존 이름): `qc_exclusions` 의 모든 파일·measure·화면 출력에 문항 글 없음. `qcsheet` 은 measure·화면에 셈만(시트 파일 자체는 글을 싣지만 산출 자리 `output/` = git 밖).
3. **저장소 지문 검사 `scripts/ci/check_sealed_text.py`**(구현 회차 QC5 — test-engineer): 봉인 범위 `qc_sheet` 가 함께 내는 지문 파일 `leak/fingerprint.bin`(행·열쇠 글의 20자 창 해시 — 8바이트 접두, 정렬; **`law_ref` 법령 글에 같은 창이 있는 것은 뺌** — 기출 보기가 조문을 그대로 옮긴 경우 거짓 양성이 되므로)을 읽어 `git ls-files`(추적) + 색인(staged) + 무시되지 않은 새 파일을 훑는다 — `.claude/agent-memory/**`(저장소에 실림)·`docs/**`·`recipes/**`·커밋 메시지 초안 포함. 적중이면 끝 코드 1, 경로·줄만 출력(글은 내지 않음). 조율자가 품질 확인 기간의 **모든 커밋 전** 돌리고, 계약 시험이 지문 파일이 이 기계에 있을 때만 돌림(없으면 건너뜀 — CI 에는 산출이 없음).
4. **판정 세션 규칙**(지시문 사본에 고정 — `.prompt.txt`): 에이전트 기억(`.claude/agent-memory`)·문서·장부에 쓰지 않음, 작업 폴더 `work/finalqc/` 밖에 글을 두지 않음, 조율자에게는 셈·코드만 보고. 위반은 ③ 이 잡음.
5. **pmodel 로그**: `qcsheet` 은 시트 글을 표준 출력·실행 로그·사건 장부에 쓰지 않음(②). **한계(고정 문구)**: 판정 에이전트의 대화 기록(Claude Code 세션 파일 — 저장소 밖 사용자 폴더)에는 읽은 글이 남는다 — 처리 = Q2-207.

### 24.7 `qcsheet` 계약(규칙 `fq-1`)

| 칸 | 값 |
|---|---|
| 소비(범위별 — 모두 **불변 판 `@v<N>`**, §21.3.1 과 같은 이유) | `polqa`: `exam_qa`(qa_jsonl 여럿 — 기출 두 반입) · `exam_text`(text_jsonl 여럿 — 지문) · `law_ref`(clean_text_jsonl 여럿, 제어 — 법령·판례 정제) · `params_from_art.gate_ids` ← `${art:pbench/suite-tune-v0@v<N>,measures.pbench.dev}` · `held`: `held`(held_suite 하나) · `law_ref` · `bench`: `bench_qa`(qa_jsonl 하나 — 평가 전용 반입) · `bench_text`(text_jsonl 여럿, 선택 — 지문 문항의 지문; 지문이 필요한데 없으면 `inputs.context_present`) |
| 파라미터 | `scope`(`polqa`·`held`·`bench` — 배선 값) · `qc_seed`(글 — heldsuite 의 정수 `seed` 와 이름을 가름) · `gate_ids_sha256` ← `holdout.final_aux_gate_ids_sha256`(polqa) · `final_heldout_sources` ← `holdout.final_heldout_sources`(polqa) · `units` ← `eval.final_qc.bench.units.<벤치>`(bench) · `calc_sample_per_rule` ← `eval.final_qc.deadline.sample_per_rule`(held:deadline) |
| 산출 | `qc_sheet`: **qc_sheet**(새 타입 — 24.10), provenance derived, 재료 역할은 carries(글을 실음), 제어 역할(`law_ref`)은 기록만 |

1. **행 짓기**: 원천 칸 그대로 — 질문·보기·지문·지시문(`rows`), 정답 보기·정답 글·정답 집합·극성·사람 근거·채점 표지·날짜(`key`). 묶음 줄(`held_suite`)은 줄의 `prompt.text`·`context.text`·`expected`·`gold` 를 그대로(실제 사건 적용처럼 줄 과제가 둘인 문항은 한 행에 두 정답). 행 순서 = sha256(`fqc:<범위>:<seed>:<item_id>`) — 층이 섞이게. `row_id` = `r<5자리>-<item_id sha256 앞 6>`(trainset 시트 꼴). **`rows` 에는 원 문항 id 를 싣지 않는다**(D2-0571 ② — KoBBQ id 의 `-amb-`·`-dis-` 처럼 원천 id 가 정답을 드러냄; row_id 의 6자는 해시라 되풀 수 없음). row_id ↔ 문항 id 대응은 `key` 줄에만. 묶음 줄의 표지 `group_id`·`stratum` 도 `key.pre` 로(법령 근거 찾기의 `group_id` = `law:<정답 조>`, 기한 계산 = 규칙 id — 설계 범위 안의 결정, 같은 이유). rows 의 `meta` = 벤치 `{subset, kind}` · 묶음 `{line_tasks}` · 규칙 행 `{rule_id, base_window, items}`(규칙 행은 규칙 자체가 판정 재료).
2. **표본·전수**: `polqa`·`held:*`(기한 계산의 문항 몫 제외) = 전수. 기한 계산 = 규칙 행(묶음 머리·줄 `group_id = calc:<rule_id>` 로 규칙 목록, 규칙 글은 eval 이 가진 규칙표 사본 `rule-calc-1`) + 규칙마다 `calc_sample_per_rule` 문항(규칙 안 sha256 순). `bench` = 단위마다 `mode`(`sample` — 층 = 원천 하위 칸, 층마다 비례·나머지 큰 순, 층 안 sha256 순 앞 n · `full` — 단위 전부; MMLU-Pro 는 `full` 단위의 재료를 `stratified_n: 2000`(분야 칸 비례 — 법 포함)으로 먼저 고정해 그 2,000 이 전수 대상).
3. **기계 선거름**(제외만 — 문항을 살리는 규칙이 아니라 빼는 규칙이라 규칙 자체의 두 에이전트 판정은 두지 않음, 설계 범위 안의 결정; 뺀 수는 measure·목록에 `pre_<검사>`): `pre_dup_options`(정규화 뒤 같은 보기 둘 이상) · `pre_empty_option` · `pre_answer_outside`(정답이 보기 밖) · `pre_no_question`(질문·지시문 모두 빔). 표본 단위는 선거름 뒤 남은 문항에서 뽑고, 단위 결함률과 따로 **선거름 비율**을 보고. 판정자에게 도움이 되지만 정답을 드러내는 표시(MMLU-Pro 의 「정답 보기와 글자 근접한 보기」 쌍 — 조사 §4 ⑤)는 `rows` 가 아니라 `key.pre.near_option_pairs` 에(열쇠를 연 뒤에만 보임).
4. **precheck**: `params.outdated` · `params.schema` · `inputs.manifest` · `inputs.scope_roles`(범위 → 필수·허용 역할 표, `heldsuite` 의 `inputs.task_roles` 꼴) · `inputs.gate_ids_fixed`(polqa — 받은 gate 목록 sha256 = 파라미터, 아니면 `input_invalid`; 문구는 pbench 와 같음) · `inputs.heldout_source_present`(polqa — `final_heldout_sources` 원천이 `exam_qa` 에 있음) · `inputs.bench_eval_only`(bench — §21.2.3 ⑤ 와 같은 판정·문구) · `inputs.units_known`(bench — 단위의 원천·하위 이름이 입력에 있음, 없으면 `param_invalid`) · `inputs.not_sample` · `upstream.revoked` · `rights.evaluate_allowed` · `output.dir_writable` · `output.by_key`.
5. **postcheck**: qc_sheet 타입 checks · `eval.qc_sheet_recheck`(입력에서 행 집합·열쇠를 다시 지어 같음 — 행 순서·row_id 는 따로 다시 셈) · `eval.qc_covers_gate`(polqa — gate 1,000 + 2026 전 기록이 모두 행) · 하류 requires `qc.rule_known` · `eval.no_eval_text`(measure) · `eval.no_absolute_paths` · `artifact.*`. (도구 고유 검사 이름은 `eval.` 접두 — 계약 시험의 이름 규칙.)
6. **measure** `eval.qcsheet = {scope, rows, by_unit{<단위>: {pool, pre_excluded{<검사>: n}, mode, requested, drawn}}, by_family{}, rule_rows, calc_rows, law_ref{content_id, collected}, sealed(true|false), fingerprint_windows|null}`.
7. **오류**: `input_invalid`(input, 2) — gate 목록 불일치 · 학습 원천 · `param_invalid`(config, 2) 「<벤치> 단위의 하위 이름 <이름> 이 반입 산출에 없습니다 — 반입 하위 이름을 `pmodel show <반입 단계>` 로 보고 설정 `eval.final_qc.bench.units` 를 맞춥니다」.

### 24.8 `qcapply` 계약

| 칸 | 값 |
|---|---|
| 소비 | `judged_sheet`: qc_sheet 하나(**불변 판 `@v<N>`** — 판정한 시트와 바이트로 같아야 함; 역할 이름은 formcheck 입력 `sheet` 와 가름) · (held 범위) `held`: 그 시트를 지은 `held_suite`(같은 `@v<N>` — 목록이 묶음 id 와 맞물리는지 대조) |
| 파라미터 | `review{filled_path, filled_sha256, access_path, access_sha256, judges}` ← `eval.final_qc.review.<범위 키>` · `bench{defect_upper_max, defect_rule, stages}` ← `eval.final_qc.bench`(bench 범위만) |
| 산출 | `qc_exclusions`: **qc_exclusions**(새 타입 — 24.10), provenance derived, 글 없음(parents 기록만 — carries 아님; 역할 이름은 evaluate 입력 `qc` 와 가름) |

1. **precheck**: `params.outdated` · `params.schema` · `inputs.manifest` · **`inputs.review_matches`**(맞물림 — 경로·sha 한쪽만 · sha ≠ 파일 · 파일 이름의 12 ≠ 시트 content_id 앞 12 · 판정자 수 ≠ `judges` · 판정자마다 행 집합 ≠ 시트 · 두 모델 같음 · 세션이 두 판정자에 걸침 · 줄 열쇠·닫힌 이름·`verdict` 일관성 · `prompt_sha256` ≠ 사본 → `review_mismatch`, trainset §5.9·생산 계약 §6.5 와 같은 이름) · **`inputs.access_ledger`**(24.5) · **`review.no_item_text`**(24.6 ①) · `inputs.sheet_suite_match`(held — 시트 `inputs` 의 묶음 content_id = 이번 `held`) · `upstream.revoked` · `output.dir_writable` · `output.by_key`.
2. **고르기 없음**: 채택 규칙 `fq-1` 만 돌린다(고르기·채움 없음 — 제외된 문항 자리를 다른 문항으로 채우지 않음: Q2-206).
3. **postcheck**: qc_exclusions 타입 checks · **`eval.qc_recheck`**(판정 파일에서 채택·사유·단위 판정을 **따로 구현한 코드**로 다시 셈 — `pbench.exam_split_recheck` 의 독립 구현 규칙) · 하류 requires `qc.policy_known` · `eval.no_eval_text` · `eval.no_absolute_paths` · `artifact.*`.
4. **measure** `eval.qcapply = {scope, rows, passed, excluded, by_reason{<코드>: n}, by_unit{<단위>: {n, passed, defects, split, abstain_both, wilson_upper, threshold, meets, stage}}, agreement{verdict_rate, kappa}, judges{<judge>: {model, sessions, pass_rate, blind{match, partial, mismatch, abstain}, self_error}}, both_blind_miss, rules{adopted, excluded}|null, access{events, sessions, rounds_closed}, passed_ids_sha256}` — **사람이 보는 요약 = 이 measure 의 제외율·사유**(D2-0564 ① — `pmodel show` 끝 화면).
5. **오류**(recovery 재료): `review_mismatch`(config, 2) 「설정의 판정 파일(<경로>)이 시트(<12>)와 <항목> 에서 맞지 않습니다. 시트를 다시 만들었으면 새 시트로 두 판정을 다시 받고 경로·sha 를 설정에 적습니다(봉인 범위는 다시 열 수 없으니 시트 판을 바꾸지 않습니다)」 · `review_text_found`(config, 2) 「판정 파일·지시문 사본·열람 장부의 <파일> <줄> 에 문항 글과 같은 20자 이상이 있습니다 — 그 줄의 근거를 코드로 바꾸고 sha 를 다시 적습니다」 · `review_pending`(config, 2) 「판정 파일 경로가 비었습니다 — 판정 전에는 이 단계를 돌리지 않습니다」.

### 24.9 쓰는 쪽

#### 24.9.1 `evaluate` · `heldeval` 의 선택 입력 `qc`

- 소비 `qc`: qc_exclusions **여럿, 선택**(제어). 있으면 묶음 문항 가운데 그 목록 원천의 문항을 정책대로 뺀다 — `dropped_items[{item_id, reason}]`(기존 칸 — 사유 `qc_excluded`·`qc_unchecked`), 점수·구간은 남은 문항으로. `bundle.json` 에 선택 칸 `qc{content_ids[], dropped{excluded, unchecked}, units{<단위>: meets}}`(필수 키 목록 밖 — `forms` 선례). **없으면 결과·bundle·measure 가 고치기 전과 바이트 같음**(`[compat]` 의 `evaluate` 조건 — EV-20 과 같은 시험).
- 정책 적용(QC3 구현 — 줄은 문항 id 로 맞춤): `checked_only` = 목록의 제외 줄 → `qc_excluded`, 목록에 없는 문항 → `qc_unchecked` · `drop_failed` = 목록의 제외 줄만 `qc_excluded`(선거름 `pre_*` 줄 포함), 목록에 없는 문항은 둠 · 목록 원천에 없는 묶음 문항은 손대지 않음. 목록 적용은 표본 `limit` **앞**(남은 문항 id 순 앞 N). `dropped_items` 는 길이 초과(`prompt_too_long`)와 합쳐 문항 id 순.
- precheck `qc.related`: 목록 원천 ∩ 묶음 원천이 빈 목록을 받으면 `input_invalid`(엉뚱한 목록이 조용히 0 개를 빼지 않게) — 같은 원천·같은 판정 단위가 목록 둘에 걸쳐도, 묶음 문항의 원천이 목록 줄의 원천과 달라도 같은 이름으로 `input_invalid` · `qc.policy_known`(하류 requires — 목록 `rule`·`rule_sha256` = 이 도구의 규칙 파일, 아니면 `input_invalid`) · 목록 자체의 타입 checks 는 `inputs.boundary_recheck` · `qc.scope_matches`(polqa 목록은 봉인 묶음 문항 id 가 모두 목록의 확인 행 안 — 아니면 `qc_unchecked` 로 빼고 수를 셈; 0 이 아니면 measure 경보 `eval.qc.alerts = [polqa_unchecked]` — 멈추지 않음).
- 산출의 새 칸(목록이 있을 때만): measure `eval.qc = {content_ids[], dropped{excluded, unchecked}, units{<단위>: meets}, by_source{<원천>: {policy, items, kept, qc_excluded, qc_unchecked}}, alerts[]}` · 장부 `eval.ledger.dropped` 에 `qc_excluded`·`qc_unchecked`(in = out + Σ dropped 유지, `beyond_limit` = 목록 뒤 남은 문항 − 표본) · 표본이면 `eval.sample.units_in` = 목록 뒤 남은 문항. parents 에 역할 `qc`(권리 내리지 않음). 종료 검사 **`eval.qc_recompute`**(목록을 출력 루트에서 다시 읽어 다시 적용한 bundle.qc·qc 사유 문항·measure·장부 두 칸이 산출과 같음; 목록이 없으면 새 칸·사유가 하나도 없음) · `eval.ledger_closure` 는 사유마다 `dropped_items` 수와 대조.
- **`heldeval`(H4 — 아직 없음)**: 같은 선택 입력 `qc`·같은 정책·같은 bundle 칸·같은 검사 이름을 그 회차가 붙인다(이 절이 계약 자리 — 공용 함수 `qcuse.py`).
- 봉인 묶음의 최종 평가 report 단계 둘(§5.7 — `final_heldout`·`final_aux`)이 `qc: ["art://eval/qc-polqa-v01@v<N>"]` 를 받는다. 열린 묶음 `heldeval` 은 과제마다 그 과제의 목록. 외부 벤치 최종 평가 단계는 벤치 목록.
- 단위 판정 `meets = false` 인 벤치는 도구가 막지 않는다(D2-0048 — 다른 단계 상태를 바꾸지 않음) — **분석 계획 고정 문서가 `meets = true` 인 단위만 최종 표에 넣는다**(24.9.4).

#### 24.9.2 `trainblock` 과의 관계

바뀌지 않는다 — 차단은 확인 전 묶음 전부(§21.2.3)로 넓게 막는 쪽이 안전하고, 제외 목록은 묶음보다 작다. 시트·목록은 `trainblock` 폐포(§21.2.3 ⑩)의 대상이 아니다(묶음 출력이 아님).

#### 24.9.3 근거 충실성 채점 보정 — `gencalib` 새 종류 `ground`

- 무엇을 보정하나: 규칙 채점의 「근거 적중」(`hit` — 인용 구간이 사람 근거 구간과 겹침)이 「인용이 정말 판단을 뒷받침함」의 대리로 믿을 만한가. 「판단 정답률」·「인용 충실 비율」은 규칙이 글자 그대로 확인하므로 대상 아님.
- 재료: 품질 확인을 통과한 근거 충실성 문항에서 sha256 순으로 `eval.final_qc.ground_calib.items` 문항(Q2-205) — 기준점 모델 2~3 개의 `heldeval` 답(「기준점만」 사용 규칙 §21.4 안)의 인용마다 두 판정자가 `supports`·`not_supports` 독립 라벨(꼴 = 생산 계약 §6.4 의 `labels` 꼴 `{row_id, judge, model, session, judged_at, prompt_sha256, labels{supports}, basis}`).
- 기준·판정: `gencalib` 의 규칙 그대로 — 두 판정자 일치 라벨만 기준, 「근거 적중」의 정밀도·재현율 + 판정자 사이 κ, `meets` = 점추정 ≥ 기준(Q2-205 — 추천 = 생성 갈래 값 재사용 κ ≥ 0.70 · 정밀도·재현율 ≥ 0.90, config `eval.geneval.calib_criteria`). **`meets = false` 면 「근거 적중」·「근거 겹침 F1」을 최종 결과에서 뺀다**(판단 정답률·인용 충실 비율은 남김) — 분석 계획 고정 문서 규칙.
- 순서 문제 없음: 보정은 기준점 답으로만 하고, 묶음 문항이나 채점 규칙을 맞추지 않는다(규칙 `gr-1` 은 고정 — 측정만).

#### 24.9.4 분석 계획 고정과의 순서(품질 확인 → 고정)

1. `heldsuite` 묶음 여섯 승인(판 `@v<N>` 고정) → 2. `qcsheet`(열린 범위 시범 → 지시문 굳힘 → 전체) → 3. 두 판정 · 열람 장부 → 4. `qcapply` 표본(셈만) → 전체 → **사람이 제외율·사유 요약을 보고 승인**(D2-0564 ①) → 5. (근거 충실성) 기준점 `heldeval` → 보정 `gencalib ground` → 6. **분석 계획 고정** — 문서가 적는 것: 묶음마다 `selected_ids_sha256` + 그 묶음의 `qc_exclusions` content_id·`passed_ids_sha256`, 봉인 기출의 `qc_exclusions` content_id, 보고에 넣을 벤치 단위(`meets = true`)·지표(보정 `meets`). 고정 뒤 판정 파일·목록을 바꾸면 사후 선택이다(§21.5 와 같은 규칙).
- **외부 벤치 확인은 고정 뒤에 끝나도 된다**(설계 범위 안의 결정 — 확인이 모델 답을 보지 않음): 반입이 늦는 벤치(HAE-RAE·HRM8K·MMLU-Pro·KITE·SNU — D2-0552)는 고정 문서가 절차(`fq-1`·기준값·단위 정의)를 적고, 결과는 **최종 평가 전**에 들인다. 기출·2·3차 묶음은 고정 전에 끝낸다.

### 24.10 타입 초안(types.toml 반영은 구현 회차 — record 문자열은 시험 오라클이 파싱하므로 시험과 한 커밋)

- **`qc_sheet`**(생산자 eval `qcsheet`, provenance derived): files `sheet.json`, `rows/shard_{idx:06d}.jsonl.zst`, `key/shard_{idx:06d}.jsonl.zst`, `leak/fingerprint.bin`(봉인 범위만 — 그 밖 없음). `sheet.json = {scope, rule, rule_sha256, seed, sealed, ref_texts{content_ids[], collected[]}, units{<단위>: {source, mode, pool, pre_excluded{}, requested, drawn}}, pre_excluded_items[{item_id, source, unit, code}], rows, rule_rows, calc_rows, inputs[{role, content_id}]}` · rows 줄 = `{row_id, source, unit, family, checks[], prompt{question, options[], context, instruction}, meta{}}`(**원 문항 id·정답·표지 없음** — D2-0571 ②) · key 줄 = `{row_id, item_id, gold{}, pre{}}`(row_id ↔ 문항 id 대응은 여기에만; 묶음 행은 `pre{group_id, stratum}`). (단위 원소에 반입 하위 이름 `subsets` 는 파라미터 `units` 쪽 — 머리 units 칸은 위 여섯.) checks: `sheet.fields`(rows·key 같은 row_id 순서·집합, rows 에 문항 id·정답 칸 없음, rows.meta 열쇠가 닫힌 세 꼴 `{subset, kind}`·`{line_tasks}`·`{rule_id, base_window, items}` 중 하나, units 합 = 행 수) · `jsonl.parse_utf8` · `text.nfc`. requires: `qc.rule_known`(소비자 `qcapply`: rule·rule_sha256 이 자기 규칙 파일과 같음). 〔types.toml 의 record 문자열 rows 줄에서 `item_id` 를 빼는 것은 contract-designer 몫 — §26 보고.〕
- **`qc_exclusions`**(생산자 eval `qcapply`, provenance derived, 글 없음): files `qc.json`, `rows/shard_{idx:06d}.jsonl.zst`. `qc.json = {scope, rule, rule_sha256, sheet_content_id, review{path, sha256, access_path, access_sha256, prompt_sha256, judges[{judge, model}]}, sources{<원천>: {policy(checked_only|drop_failed), checked, passed, excluded}}, units{<단위>: {n, defects, wilson_upper, threshold, meets, stage}}|{}, checked_ids_sha256, passed_ids_sha256, counts{by_reason{}}}` · 줄 = `{item_id, source, unit, status(passed|excluded), reasons[], judges{agent-A: pass|fail, agent-B: pass|fail}}`(줄 순서 = item_id 코드포인트). checks: `qc.fields`(키·닫힌 이름·셈이 줄과 같음, 두 sha256 다시 셈) · `jsonl.parse_utf8` · `qc.no_text`(줄·머리에 64자 넘는 자유 글 칸 없음 — `reasons` 는 닫힌 코드). requires: `qc.policy_known`(소비자 `evaluate`·`heldeval`: rule·policy 를 앎).

### 24.11 낡음 — 기존 단계를 낡게 하지 않는 방식

- 새 명령 둘·새 단계·새 출력 이름(접두 `qc-`)뿐 — 기존 산출 이름의 승인 별칭을 옮기지 않는다.
- `evaluate` 에 선택 입력 하나 — 없으면 바이트 같음 → `[compat] commands` 그대로(기준점 여덟·표지 단계 「끝남(호환)」 유지). eval 소스가 바뀌므로 `forms`·`formcheck` 바이트 같음 시험(`test_eval_held_compat.py`)을 그 회차가 다시 보임 — 못 보이면 그 회차가 보고. `heldsuite` 는 GV2 가 `[compat]` 에 더하는 조건(생산 계약 §6.2 호환 선언)과 같은 시험.
- 입력은 모두 `@v<N>` — 반입·묶음 별칭이 옮겨 가도 시트가 낡지 않고, 시트 판이 바뀌지 않으니 판정이 그대로 맞물린다.
- config 는 새 덩이 `eval.final_qc`(24.13)만 — 기존 run 의 `params_from_config` 가 읽는 키에 닿지 않음. 범위마다 판정 키를 따로 둬서 한 범위를 적어도 다른 범위가 낡지 않음. **이 회차는 주석만**(실키 전환은 배선 회차가 시험 선언 집합과 함께 — `pmodel status` 바이트 같음).
- 봉인 단계 `holdout_v01`·`holdout_v01_gen`, 진행 중 생성·trainset 단계: 입력·코드·설정 모두 그대로.

### 24.12 규모·비용(가정을 밝힌 추정 ㉠ — 실제는 시범 뒤 measure 로)

| 범위 | 행 | 세션당 행(가정) | 세션(판정자 하나) |
|---|---|---|---|
| 기출 `polqa` | 1,420 | 40(법령 대조·지문) | 36 |
| 실제 사건 적용 | 288 | 30(사실관계 1~2천 자) | 10 |
| 법령 근거 찾기 | 500 | 60 | 9 |
| 115 쟁점 판단 | 500 | 25(지문 김) | 20 |
| 근거 충실성 | 500 | 25 | 20 |
| 판례 참조조문 | 500 | 50 | 10 |
| 기한 계산(규칙 15 + 표본 30) | 45 | 45 | 1 |
| 외부 벤치 표본(단위 14 × 80) | 1,120 | 80 | 14 |
| KITE 한국어 고유(전수) | 100 | 50 | 2 |
| MMLU-Pro 층화(전수) | 2,000 | 80 | 25 |
| **합** | **6,973** | | **147**(두 판정자 **294 세션 · 판정 13,946 줄**) |

- 토큰: 세션당 약 20만(읽기 + 풀이 + 판정 — 가정)이면 약 **5,900만 토큰**(opus·sonnet 반씩). 시간: 세션 25분(가정)이면 판정자마다 약 61 시간 — 동시 자식 ≤ 2(두 판정자 한 줄씩)면 **달력 약 1주**(하루 10 시간 운용). 분석 계획 고정 앞 몫(기출 + 2·3차) = 5,753 행 · 106 세션/판정자 ≈ 44 시간.
- 외부 벤치 표본 확대(Q2-204 (가))를 하면 최악 단위 14 × 202 = 2,828 행(+1,708 행 · 약 +22 세션/판정자).
- 조율자의 몫(실행 시점 아님): 세션 띄우기·열람 장부 쓰기·판정 파일 합치기·sha256 적기·지문 검사. 결과 파일만 파이프라인에 들어감(D2-0021).

### 24.13 설정(주석 제안 — `recipes/police/config/eval.yaml` 끝, 실키 전환은 배선 회차)

키 덩이 `eval.final_qc` — `seed` · `deadline.sample_per_rule`(2 — 설계 범위) · `bench.defect_upper_max`(0.05 — D2-0566 ①) · `bench.defect_rule`(Q2-203) · `bench.stages`(Q2-204) · `bench.units.<벤치>`(단위 목록 — 하위 이름은 반입 회차 뒤 채움) · `ground_calib.items`·`criteria_ref`(Q2-205) · `refill`(Q2-206 — 읽는 도구 없이 결정 기록용이면 넣지 않음) · `review.<범위 키>{filled_path, filled_sha256, access_path, access_sha256, judges}`. 문안은 그 파일의 주석이 정본.

### 24.14 레시피 문안(배선 회차 — 지금 recipe.yaml 은 고치지 않음)

```
eval_qc_sheet_polqa:  {tool: eval, command: qcsheet, runs: [{id: polqa, consumes: {exam_qa: [polqa-v1-qa@v<N>, polqa-v1-heldout-qa@v<N>], exam_text: [polqa-v1-text@v<N>, polqa-v1-heldout-text@v<N>], law_ref: [prep/law-clean@v<N>, prep/precedent-clean@v<N>]},
                       params_from_art: {gate_ids: "${art:pbench/suite-tune-v0@v<N>,measures.pbench.dev}"}, params_from_config: {scope: eval.final_qc.scope_ids.polqa, gate_ids_sha256: holdout.final_aux_gate_ids_sha256, final_heldout_sources: holdout.final_heldout_sources, seed: eval.final_qc.seed}, outputs: {sheet: qc-sheet-polqa-v01}}]}
eval_qc_sheet_held:   runs 여섯(case·law_basis·issue·grounding·prec_articles·deadline — held: held-<과제>-v01@v<N>, law_ref) → qc-sheet-<과제>-v01
eval_qc_sheet_bench:  run 벤치마다(bench_qa: [bench-<벤치>-qa@v<N>] — 한 원소 목록(역할 bench_qa 가 trainblock 과 같은 여럿 받는 역할 — §35 ④ (가)), units: eval.final_qc.bench.units.<벤치>) → qc-sheet-<벤치>-v01
eval_qc_apply_<같은 셋>: sheet: qc-sheet-…@v<N>, review: eval.final_qc.review.<범위 키> → qc-<범위>-v01
```
- `scope` 같은 배선 값은 레시피에 리터럴 자리가 없어 config 키(`eval.final_qc.scope_ids`)로(§20 의 `task_ids` 선례). `params_from_art` 로 eval_suite(main tier) 의 measure 를 읽을 때 spine 이 그 묶음 조회 사건을 남기는지는 배선 회차가 확인 — 남으면 「개발 조회 수」에 품질 확인 1 회가 섞이므로 그 수를 보고 각주로 가름.

### 24.15 구현 회차와 영향받는 도구(조율자가 구현자에게 통지)

| 회차 | 무엇 | 담당 | 닿는 것 |
|---|---|---|---|
| **QC1** | 규칙 파일 `rules/finalqc.json`(꼴·점검·코드·채택 `fq-1`) · types `qc_sheet`·`qc_exclusions`(시험과 한 커밋) · `qcsheet` 의 `held`·`bench` 범위 · 공용 판정 봉투 함수(`gv-review-1` 과 공유 — GV2 와 같은 파일이면 순서는 조율자) · tool.toml 명령 둘 | tool-builder eval · test-engineer | eval · types.toml |
| **QC2** | `qcsheet` `polqa` 범위(gate 목록 `params_from_art` · 표본 실행 셈만 · 지문 파일) · `qcapply`(맞물림·열람 장부·글 검사·채택·단위 판정·독립 재셈) | tool-builder eval | eval |
| **QC3** | `evaluate` 선택 입력 `qc`(바이트 같음 시험 · `[compat]`) · `heldeval`(H4)에 같은 입력 — H4 와 같은 회차면 함께 | tool-builder eval · test-engineer | eval(evaluate 경로) — **evaluate 끝(2026-11-20, §26)**, heldeval 은 H4 |
| **QC4** | `gencalib` 종류 `ground`(생산 계약 GV 회차 뒤) | tool-builder eval | eval |
| **QC5** | 저장소 지문 검사 스크립트 · 계약 시험(① 레시피의 `qcsheet`·`qcapply` run 입력에 `@approved` 없음 ② 규칙 파일 코드 목록 = 이 절 24.4.4 ③ 최종 평가 report 단계가 `qc` 를 받음 — 배선 뒤) | test-engineer | scripts/ci · packages/pmodel-testing |
| **QCW** | 레시피 배선 · config 실키(`test_p1_close_te.py` 선언 집합) | 조율자 · 배선 | recipe.yaml · config |
| (개발 시점) | 시범(열린 범위 `held:law_basis` 40 · `bench:kbl` 40 행) → 지시문 굳힘 → 전체 판정 → 열람 장부 → 장부 D2 기록 | 조율자(에이전트 띄움) | reviews/finalqc |

영향받는 도구: **eval**(새 명령 둘 · evaluate 선택 입력 · heldeval · gencalib) — 그 밖 도구(pbench·derive·ingest·trainset·mix) 코드 무변경. 평가 결과를 읽는 **verdict**(분석 계획 고정·최종 보고 — verdict.md §12 재정의 회차)는 「`qc` 통과분 점수 · 벤치 단위 `meets` · 보정 `meets`」를 고정 문서 칸으로 받는다(그 회차 몫).

### 24.16 사람이 정할 것 → `docs/decisions/open.md` Q2-203 ~ Q2-207

Q2-203(외부 벤치 「결함」 셈법) · Q2-204(표본 80 에서 결함 하나면 탈락 — 확대 단계) · Q2-205(근거 충실성 채점 보정 기준·규모) · Q2-206(제외된 자리를 채울지) · Q2-207(판정 대화 기록 처리). 문안·추천은 open.md 가 정본.

〔2026-11-20 — **다섯 모두 닫힘, 사람 결정 D2-0569 ①~⑤ 추천대로**: Q2-203 (가) 두 판정자 모두 결함인 문항만 · Q2-204 (가) 80→110→142→173→202 · Q2-205 (가) 100 문항·κ ≥0.70·정밀도·재현율 ≥0.90, 미달이면 뺌 · Q2-206 (가) 채우지 않음 · Q2-207 (가) 승인 뒤 세션 기록 지움·열람 장부에 기록. 위 본문의 「Q2-20n 이 정하는」·「추천 =」은 이 결정으로 읽음 — config `eval.final_qc.*` 주석의 「사람 확인 대기」 표시와 실키 전환은 eval 구현 회차.〕

### 24.17 폐포 검사(이 회차 — 선언 사이)

| 검사 | 결과 |
|---|---|
| ① 쓰는 쪽이 요구하는 것에 생산자가 있나 | `evaluate`·`heldeval` 의 `qc` ← `qcapply` · `qcapply` 의 `sheet` ← `qcsheet` · `qcsheet` 의 gate 목록 ← pbench `suite-tune-v0` measure(있음 ㉡ config 주석) · 법령 기준 ← prep `law-clean`·`precedent-clean`(있음) · 열린 묶음 ← `heldsuite`(구현됨, 산출 0 — 묶음 실행이 먼저) · 보정 기준점 답 ← `heldeval`(H4 구현 전 — QC4 는 그 뒤) |
| ② 요구 ⊆ 생산자 검사 | `qc.rule_known` ⊆ `qc_sheet` 머리(rule·rule_sha256) · `qc.policy_known` ⊆ `qc.fields` 의 닫힌 이름 · `held.verifier_known` 은 이 절과 무관(묶음 그대로) |
| ③ 레시피 그래프가 타입으로 이어지나 | 반입 qa_jsonl·held_suite → qc_sheet → qc_exclusions → evaluate(eval_suite + qc)·heldeval(held_suite + qc) — 끊김 없음. 봉인 tier 입력 없음(§5.7 열기 요구 없음) |
| ④ frozen 게이트가 요구하는 측정값 | 이 절은 게이트를 새로 두지 않는다(사람 승인 = 산출 승인 — 막는 게이트 없음, D2-0564 「사람은 요약만」) |
| ⑤ 판정자(원천 칸 먼저 — v1 교훈) | 정답·극성·근거·채점 표지 = 원천 칸 그대로(`key`), 판정은 두 에이전트 · 기계 선거름은 보기 글·정답 칸만 — 제목·내용 휴리스틱 없음 |

### 24.18 v1 에서 가져온 것 · 버린 것(D2-0054)

- 가져옴(`dsm/pipeline/stages/s03_augment/_s03lib/benchgate.py` 머리말): 결정론 검사가 먼저 · 판정은 만장일치(과반은 너그러운 판정자 하나가 통과시킴) · **재라벨 금지 — 정답을 고쳐 살리지 않음** · 표(판정)를 문항에 남김.
- 버림: 그 「에이전트 2차 평가」는 도구 안에서 표를 내고 결과를 사람이 옮겼다 — 여기서는 판정을 고정 파일로만 들이고(D2-0520) 도구는 그 파일만 읽는다(실행 시점 에이전트 없음). v1 의 3모델 패널(실행 시점 모델 호출)은 쓰지 않는다.

## 25. 구현 기록(최종 평가 품질 확인 회차 QC1·QC2 — 2026-11-20, §24 · 사람 결정 D2-0564 · D2-0566 · D2-0569 · tool-builder eval)

- **만든 것**(`tools/eval/src/pmodel_eval/`): 규칙 파일 `rules/finalqc.json`(`fq-1` — 꼴 일곱·꼴별 점검·단위별 더할 점검·사유 코드·선거름 순서·채택 규칙 문안, 그 sha256 = 시트·목록 `rule_sha256`) · `finalqc.py`(시트 짓기 순수 함수 — polqa·held·bench, 행 순서·row_id·선거름·지문 파일) · `qcreview.py`(공용 판정 봉투·맞물림·`fq-review-1` 줄 검사·근거 칸 규칙·글 누출 창 대조·열람 장부 — §24.4.6 의 「eval 안 공용 함수」 자리) · `qcadopt.py`(채택 `fq-1`·단위 Wilson·정책·measure) · `qcrecheck.py`(`qc.recheck` — qcadopt 를 import 하지 않는 따로 구현, Wilson 도 따로 셈) · `qcflow.py`(두 명령의 시작 전 검사·짓기·종료 검사·명령 줄). 파라미터 칸 열여섯(`params.py` — 전부 기본 null, `QC_ONLY_KEYS` 는 evaluate 정체성에서 빠지고 다른 명령은 주면 `param_invalid`). types `qc_sheet`·`qc_exclusions`(공용 타입 사전 분야 어휘 규칙을 지켜 기록 문자열에 분야 낱말 없음). tool.toml 명령 둘·입력 역할 일곱·산출 둘·시작 전 검사 열둘·measure 둘·오류 셋(`review_mismatch`·`review_text_found`·`review_pending`).
- **봉인 범위(polqa)**: 봉인 묶음은 입력이 아님 — `suite` 칸을 주면 `qc.params_consistent`(param_invalid), `exam_qa` 자리에 봉인 묶음을 주면 타입이 달라 `inputs.manifest` 에서 거부(합성 fixture 시험). gate 목록 = 파라미터 `gate_ids`(pbench `suite-tune-v0` 의 measure `pbench.dev` 통째)의 `exam_split.gate_ids`, sha256(정렬·개행 이음) ≠ `gate_ids_sha256` 이면 `inputs.gate_ids_fixed`(문구 pbench 와 같음). 이 기계의 승인 판 `1579aab70f7e` 의 gate 1,000 sha256 = config `holdout.final_aux_gate_ids_sha256`(`9008c0a7…`) 과 같음 ㉠(목록 id·셈만 읽음 — 글은 읽지 않음). 2026 원천 기록은 triage 와 무관하게 전부 행. `--limit` 실행은 행·열쇠 0 · units 의 drawn 0(셈만). 지문 파일 = 행·열쇠 글(NFC·공백 지움)의 20자 창 sha256 앞 8바이트, 정렬·중복 없음, `law_ref` 글에 같은 창이 있는 것은 뺌. **봉인 범위 실데이터 실행은 하지 않았다**(합성 fixture 만).
- **열린 범위 건조 실행(㉠ 2026-11-20 — 출력 `/home/knpu/.claude/jobs/e23e1d7f/tmp/qc1/dry/output`(상류 링크), `output/` 에 쓴 것 없음, seed `fqc-v01`)**: KBL 160 행(2019 이후·연도 없는 지식/추론 하위 = 풀 1,973 · 선거름 `pre_dup_options` 5 — 원천 보기 자체가 겹침(눈으로 확인) · 2019 이전 풀 1,410 — 단위마다 80) · KCL 80(객관식 283 에서 — 서술형 169 는 판정 꼴 없음으로 셈) · KMMLU-Redux 80(선거름 1) · KMMLU-Pro 80(선거름 2 — 단위 하나, 아래 ⑤) · KoBBQ 80(지문 붙음, 풀 78,848) · koifeval 80(`ifeval` 꼴) · KoSimpleQA 80(`short`) · 신뢰성 벤치는 `inputs.bench_eval_only` 로 거부(아래 ④). `held:case` = 실제 보존 목록·019 반입으로 heldsuite case 를 그림자 루트에 지은 묶음에서 **285 행**(줄 과제 둘 → 한 행 두 정답, 점검 `not_broken·law_current·answerable`). 같은 입력 두 번 = 같은 content_id(합성 시험).
- **계약 문안과 다른 곳·더한 곳(구현 회차 보고 — 계약 문안 갱신은 contract-designer 몫, tool.toml 머리 주석 ①~⑦ 과 같음)**: ① 산출 역할 `qc_sheet`·`qc_exclusions`, qcapply 의 시트 입력 역할 `judged_sheet`(계약 `sheet`·`qc` — formcheck 입력 `sheet`·QC3 의 evaluate 입력 `qc` 와 겹침) ② 씨앗 칸 `qc_seed`(글 — heldsuite 의 정수 `seed` 와 겹침) ③ bench 선택 입력 `bench_text`(KBL 288·KoBBQ 전부가 지문 문항 — 계약의 `bench_qa` 하나로는 지문이 빠짐; 지문이 필요한데 없으면 `inputs.context_present`) ④ 시트 머리 `ref_texts`(계약 `law_ref` — 공용 타입 사전 분야 어휘 규칙) · `pre_excluded_items`(선거름 문항 id — qcapply 가 `pre_<검사>` 줄을 내려면 필요) ⑤ `units` 원소에 `subsets`(단위에 드는 반입 하위 이름) ⑥ 사유 코드 `rule_sample_failed`(기한 계산 표본 하나가 빠져 같은 규칙 나머지를 뺄 때) ⑦ 기계 선거름은 bench 만(polqa 는 `qc.covers_gate` 가 전부를 요구, held 는 이미 고른 묶음) ⑧ 규칙 행의 정답 칸 `gold.rule` = 규칙표 사본 `rule-calc-1` 의 뜻 칸(`canonical`), 평가 기산일 창 = 묶음 measure `detail.base_window` ⑨ 누출 대조 재료에서 공백 없는 ASCII 한 토큰(규칙 id·날짜 등)은 뺌(목록·measure 의 id 와 거짓 양성). ⑩ 도구 고유 종료 검사 이름에 도구 접두 — `qc.sheet_recheck`·`qc.covers_gate`·`qc.recheck` → `eval.qc_sheet_recheck`·`eval.qc_covers_gate`·`eval.qc_recheck`(계약 시험의 이름 규칙: 타입 사전 이름·`eval.*`·`artifact.*` 만), 타입 requires 둘(`qc.rule_known`·`qc.policy_known`)을 생산자 종료 검사에도 넣음(requires ⊆ 생산자 postcheck 규칙).
- **계약·설정과 부딪힌 곳(사람·contract-designer 에게 — 선택지만)**: ① 신뢰성 벤치(`aihub-trustbench-qa`)의 권리가 train = allow 라 `inputs.bench_eval_only`(§21.2.3 ⑤ 와 같은 판정)가 거부 — (a) 신뢰성 벤치를 §24.2 대상에서 뺌 (b) 검사에 원천 이름 예외를 둠 (c) 반입 권리 정정 ② config `bench.units.kbl` 의 두 단위가 연도 없는 KBL 지식·추론 하위 798 의 자리를 말하지 않음 — 건조 실행은 2019 이후 쪽에 넣음 ③ KMMLU-Pro 법률·비법률 단위는 반입 하위 칸이 하나(`kmmlu_pro`)라 하위 이름으로 나눌 수 없음 — 다른 원천 칸으로 나누는 규칙이 필요하거나 단위 하나로 ④ 실제 사건 적용 행 수는 285(계약 288 은 적격 기록 수 — 줄 과제가 없는 3 은 묶음에 없음).
- **data-engineer 점검(2026-11-20 — 벤치 7종 640 행·held:case 285 행 전수 독립 재계산, 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/qc1/de/`)**: 수지·lr-1 배분·층 안 sha256 순서·row_id·정답 가림·지문·선거름(보기 완전 중복 8 — 원천 결함)·measure 모두 일치, seed 를 바꾼 음성 대조가 순서 차이를 잡음. 어긋남 셋: ① KoBBQ 문항 id 의 `-amb-`·`-dis-` 가 정답 단서(입력 78,848 전부 예외 없음) — rows 에 item_id 가 실려 「정답 모르고 풀기」가 무력해짐(계약 rows 칸 문안이 걸려 있어 보고) ② koifeval 채점기 매개변수(원천 `metadata.src.kwargs`)가 열쇠에 없음 → **고침**: key.gold 에 원천 칸 `src` 를 그대로 더함 ③ KCL(민법)이 `law_current` 대상 밖(계약 §24.4.3 표에 없음 — 보고).
- **v1 에서 가져온 것·버린 것(D2-0054)**: §24.18 그대로(가져옴: 결정론 검사 먼저 = 선거름 넷 · 만장일치 = 두 판정자 모두 통과 · 재라벨 금지 = 정답을 고쳐 살리는 칸 없음 · 판정을 문항에 남김 = 목록 줄의 `judges`. 버림: 도구 안 모델 판정·사람 옮겨 적기). v1 `benchgate.py` 의 근접 보기 표시는 MMLU-Pro 꼴(조사 §4 ⑤)로 `key.pre.near_option_pairs`(difflib 0.9 — 객관식 bench 행 전부)에.
- **호환**: `[compat]` 그대로. evaluate 정체성에서 QC 칸을 뺌(`checks.params_for_identity`), forms·formcheck·heldsuite 는 QC 칸을 받으면 `param_invalid`(산출 바이트는 그대로). `test_eval_held_compat`·EV-20 은 `tools/eval/tests` 전체 실행으로 확인(보고 참조). `pmodel status --json` 전후(읽기 전용 출력 루트) 비교는 보고 참조.
- **구현자 자기 시험** `tests/test_eval_qc.py`(합성만 — `qc_support.py`): bench 행·단위·선거름·결정성·지문 입력 없음·하위 이름 없음·학습 원천 거부 · qcapply 엇갈림 제외·선거름 줄·단독 사후 검사·결함 단위 · 음성 대조(열람 순서 위반·근거/지시문 글 누출·verdict 일관성·sha 불일치·판정 전·같은 모델) · held case·기한 계산(규칙 행 실패 → 그 규칙 전부, 표본 실패 → `rule_sample_failed`, 다른 묶음 거부) · polqa(gate·2026 전부, 지문 파일이 기준 규정 창을 뺌, gate sha 불일치, 봉인 묶음 입력 거부, 표본은 셈만, basis 금지·close_round 뒤 사건·close_round 없음) · QC 칸이 다른 명령 정체성에 없음. 제품 변이 음성 대조 둘(채택을 「한쪽만 통과」로 → `qc.recheck` 가 잡음 · 행 순서 식 → `qc.sheet_recheck` 가 잡음, 되돌림).
- **후속(사람 결정 D2-0571, 2026-11-20)**: 위 「계약 문안과 다른 곳」①~⑩ 은 구현대로 §24 본문(머리 갱신 글·24.7·24.8·24.10)에 반영 · 「부딪힌 곳」① → 신뢰성 벤치를 대상에서 뺌(①) · ② → KBL 연도 없는 하위는 별도 단위(③ — 반입 회차) · ③ → KMMLU-Pro 는 분야 칸으로 가름(③ — 반입 회차) · data-engineer 어긋남 ① → rows 에서 원 문항 id 를 뺌(②) · ③ → KCL `law_current`(④). 구현은 §26.

## 26. 구현 기록(품질 확인 회차 QC3 + 사람 결정 D2-0571 — 2026-11-20, §24.9.1 · tool-builder eval)

- **QC3 — `evaluate` 의 선택 입력 `qc`**(새 모듈 `qcuse.py` — 목록 읽기·정책 적용을 실행과 종료 검사가 같이 씀): 파라미터 `qc`(qc_exclusions 참조 여럿, 기본 null) · tool.toml 입력 역할 `qc`(여럿·선택·권리 내리지 않음)·산출 parents `qc`(optional)·종료 검사 `eval.qc_recompute`·시작 전 검사 `qc.policy_known`·`qc.related`·`qc.scope_matches`·measure `eval.qc`. 정책·칸은 §24.9.1 그대로 — 목록 적용은 표본 `limit` 앞, `dropped_items` 는 길이 초과와 합쳐 문항 id 순, 장부 `dropped` 에 `qc_excluded`·`qc_unchecked`(목록이 있을 때만), `eval.ledger_closure` 는 사유마다 `dropped_items` 수와 대조(목록이 없으면 이전과 같은 판정). 다른 명령(forms·formcheck·heldsuite·qcsheet·qcapply)은 `qc` 를 주면 `param_invalid`. **`heldeval` 은 아직 없음(H4)** — §24.9.1 이 계약 자리.
- **D2-0571 ②**: 시트 `rows` 줄에서 `item_id` 를 뺌(`finalqc.finish`) — 대응은 `key` 에만. 같은 이유로 떼어 둔 몫 행의 묶음 표지 `group_id`·`stratum` 을 `rows.meta` 에서 `key.pre` 로 옮김(설계 범위 안의 결정 — 법령 근거 찾기의 `group_id` = `law:<정답 조>` 가 rows 에 그대로 실려 있었음). `sheet_boundary` 는 rows·key 의 row_id 순서가 같을 때 key 의 `item_id` 를 이어 붙인 **메모리 보기**를 돌려줌(채택·재셈 코드 무변경), 디스크 꼴 대조만 그 칸을 뗌. `sheet.fields` 가 rows.meta 열쇠를 닫힌 세 꼴로 묶음(data-engineer 제안 — 입력 없이도 meta 안 누출을 잡음). **④**: 규칙 파일 `unit_extra_checks.kcl = [law_current]` — 규칙 파일의 「뜻을 바꾸면 이름을 올림」에 따라 `fq-1` → **`fq-2`**(산출·판정이 아직 없어 낡을 것 없음). **①**: config 주석에서 신뢰성 벤치 단위를 지움(실키 아님 — 주석) · 같은 주석의 Q2-203·204·205 「사람 확인 대기」 표시를 D2-0569 결정으로 바꿈.
- **실데이터 건조 실행(㉠ 2026-11-20 — 출력 `work/qc3/dry/output`(반입 읽기 전용 링크), `output/` 에 쓴 것 없음, seed `fqc-v01`)**: KoBBQ 80 행 — rows 에 `item_id` 칸 0 · rows 바이트에서 찾은 문항 id 0 · `-amb-`/`-dis-` 0(열쇠 쪽 id 80 개 모두 그 단서를 가짐 — 음성 대조의 재료가 실제로 있음) · KCL 80 행 — 모두 `law_current` 점검, 규칙 `fq-2`.
- **호환**: 입력이 없으면 결과·bundle·measures 가 고치기 전과 바이트 같음 — EV-20(`test_eval_forms`, 닫힌 책 골든) 통과 → `[compat] commands` 그대로. forms·formcheck 바이트 같음 EV-44(`test_eval_held_compat`) 통과. 산출 `logs/measures_meaning.json` 은 새 measure 문안 한 줄이 늘어 바이트가 바뀜(forms 회차 선례와 같음 — 골든 대상 밖).
- **계약·선언과 부딪힌 곳(contract-designer 에게 — 선택지만)**: ① 공용 타입 사전 `qc_sheet` record 의 rows 줄이 아직 `{row_id, item_id, …}` 이고 checks 주석이 「(row_id, item_id) 같은 순서」 — (a) rows 줄에서 `item_id` 를 빼고 「rows·key 같은 row_id 순서, rows 에 문항 id 없음」으로 (b) 그대로 두고 eval.md 만 정본으로. ② bench 범위는 `law_ref` 가 선택 입력이라, 법 단위(`law_current` — KBL·KCL·KMMLU-Pro 법률)가 있는 시트를 법령 기준 없이 지을 수 있음(판정자가 `law_unverifiable` 로 떨어뜨리게 됨) — (a) 그 단위가 있으면 `law_ref` 를 필수로 하는 시작 전 검사 (b) 배선 회차(QCW)가 레시피에서 늘 넣음 (c) 그대로.
- **구현자 자기 시험** `tests/test_eval_qc3.py`(합성만): qcsheet → qcapply(두 판정자 모두 fail 한 행) → evaluate 종단(제외·선거름 줄만 빠지고 목록 밖 문항은 남음, 단독 사후 검사 통과) · checked_only 의 `qc_unchecked`·polqa 경보 · 표본은 목록 뒤 앞 N · 시작 전 거부 다섯(엉뚱한 원천·옛 규칙 판·같은 원천 목록 둘·줄 원천 ≠ 문항 원천·같은 판정 단위 목록 둘) · checked_only 장부 수지 · 음성 대조(bundle 의 qc 사유 문항 하나를 지우면 `eval.qc_recompute`·`eval.ledger_closure` 가 잡고 되돌리면 통과) · rows 에 문항 id 없음(id 에 `-amb-` 를 넣은 합성 기록으로) · 묶음 표지가 key.pre 에만 · rows.meta 에 표지를 되돌려 넣으면 `sheet.fields` 가 잡음(되돌리면 통과) · 규칙 `fq-2` 의 KCL.
- **data-engineer 점검(2026-11-20 — KoBBQ·KCL 건조 시트 전수, 스크립트 `work/qc3/de/`)**: rows 바이트에 문항 id·id 조각(4자 이상)·`-amb-`/`-dis-` 0, rows·key row_id 순서 같음, key 로 되찾은 원천과 질문·보기·지시문·지문·정답 번호 불일치 0/80(두 벤치), meta = `{kind, subset}` 뿐(subset 은 원천 파일 이름 — 모호/명확 반반이라 단서 아님), KCL law_current 80/80·KoBBQ 0/80, 음성 대조(rows 에 item_id 되돌림 → `sheet.fields`, meta·질문에 넣음 → `eval.qc_sheet_recheck`) — 뒤의 것을 입력 없이도 잡게 meta 닫힘을 더함. 원천 성질로 남는 것(시트로 막을 수 없음): KoBBQ 는 지문 길이로 모호/명확이 갈림. 합성 묶음은 과제 안 보기 수를 같게(기존 `results.bundle` 의 「Σ n × 순환 수」가 과제마다 보기 수가 같다고 가정).

## 27. 학습 전 하네스 관문 · 생성 채점 정본 · 개발 기출 망각 문항 · 생각 끔 주 채점(사람 결정 D2-0579 [1]·[3]·[4]·[6], 계약 문안 2026-11-21 — 구현 대기)

> 근거: 장부 D2-0579 · 분석 `docs/research/2026-11-20_v1-final-results-analysis.md` §3.1·§6 ①③④⑤ · 갈래 설계 정본 `docs/design/two-lines-post-training.md`(§1.3 주 표 · §3 · §5). 값 = config `eval.validity`(새 키 — 읽는 도구는 아래 구현 회차). §14(판 2 안건 — 렌더·채점 원칙)는 그대로이고 이 절은 그 위에 더한다(겹치면 이 절이 이김). 2026 기출 내용은 싣지 않는다.

### 27.1 한 줄 요약

① 지시 모델·지시학습 뒤 모델의 **주 채점 = 채팅 틀 생성 + 마지막 `답:` 줄**(`render-7` · `extract-2`) — 생각 끔, 분모 = 채점 대상 전체(추출 실패 = 오답) ② 기준점(학습 전) 행마다 새 명령 **`validity`** 가 우연·위치 쏠림·렌더 차·분모를 기계로 확인하고, 실패한 기준점 행은 표에서 빠짐 ③ 공식 지시 모델의 공개 점수 재현은 **보고만** ④ 학습 중 망각 문항(`forgetting_probe`)에 **개발 기출** 부분을 더해 cpt 의 개발 기출 경보(cpt.md §15.8a)가 읽음 ⑤ 생각 켬 결과는 보조 표로만.

### 27.2 생성 채점 정본 — `render-7` · `extract-2` · 분모

- **`render-7`**(main 의 생성 채점 — `chat_template = from_tokenizer` 행: 공식 지시 모델·지시학습/강화학습 뒤 체크포인트): 체크포인트 토크나이저의 틀로 `사용자 턴(지시 + 질문 + 보기 「A. …」 + 답 꼴 지시 ans-inst-1) + 도움말 머리(+ 생각 끔 — 등록부 선언대로)`. 0샷. **탐욕 1회**, 출력 상한 = 계약 상수 `GEN_MAX_V1 = 2048` 토큰(v1: 512 에서 공식 지시 모델 MMLU-Pro 17.8% 잘림 → 2048 에서 3.2% ㉡ 분석 §3.1). 답 꼴 지시 `ans-inst-1` 은 trainset RL 사용자 턴의 「마지막 줄에 `답: …` 으로 적으세요」와 **같은 글**(정본 = trainset — 이 도구는 사본을 두고 시작 전 검사 `render.ans_inst_same` 이 대조; 다르면 `input_invalid`). 지시학습 자료의 답 꼴(갈래 설계 §2.1 — 「짧은 근거 + 마지막 줄 `답: <보기 문자>`」)과 같은 줄을 요구하는 렌더라 학습·평가·보상이 한 꼴.
- **`extract-2`**(판 고정): ① 생각 구간 지움 ② `answer-line-1`(`pmodel-verify` — 마지막 `답:` 줄)로 답 줄을 뽑아 그 안에서만 보기 표지를 읽음 — 글자(A~J)·「③」·「3」·「(다)」·「㉢」(§14.3 `extract-1` 의 한국어 꼴 표를 답 줄 안에 적용, 보기 순서로 글자에 맞춤), 표지가 하나면 그 보기 ③ 답 줄이 없으면 `extract-1`(§14.3)로 되돌아감 — `scoring_details.extract.path = fallback` ④ 표지 둘 이상 = 오답(`multi` — 추출 실패와 구분) · 아무것도 없음 = 추출 실패(`none`). measures(과제마다): `extract_fail_rate`·`fallback_rate`·`truncated_rate`·`abstain_rate`.
- **분모**(`eval.validity.denominator = all_items` — D2-0579 [3]): 정확도 = 맞힌 문항 ÷ **채점 대상 전체**(추출 실패·잘림 = 오답). 길이 초과로 채점하지 않은 문항(§3 ⑧ `prompt_too_long` — 모델 출력과 무관한 프롬프트 문제)만 따로 세어 보고. v1 은 추출 성공분만 분모로 삼아 실패가 많은 모델을 후하게 봤다(분석 §2.1·§3.1 — KMMLU 0.395 → 실패 = 오답이면 0.312 ㉠).
- **같은 표의 모든 행이 같은 렌더·같은 상한·같은 추출**(갈래 설계 §1.3 — A0·B0·B1·C). 기본 모델·CPT 지점은 이 렌더로 재지 않는다(답 줄 추출 실패 99.5~100% — 층 A `render-1` 표로만).
- 결과 꼴(판 올림 — 구현 회차): results `chat_line` · `gen_config{temperature: 0, max_tokens: 2048, seed}` · `extracted_answer` · `scoring_details.extract{path, reason}` · `bundle.json.render = {id: "render-7", chat_template_sha256, thinking, ans_inst_sha256}` · `extract_ref: "extract-2"`.

### 27.3 하네스 타당성 관문 — 명령 `validity`(D2-0579 [3])

- **언제**: 학습 전 기준점 측정마다(기준점 행렬 `baseline.matrix` 의 행, A0, 기본 모델) — 그리고 학습한 행에도 같은 검사를 돌려 표시만(아래 처리).
- **입력**(`consumes` — 같은 모델 하나의 결과 묶음들): `likelihood`(여럿 — 기본·CPT 는 `render-1`, 지시·지시학습 뒤는 `render-3`) · `generation`(여럿 — `render-7`, 지시 모델·지시학습 뒤만) — **큰 벤치** 각각. 큰 벤치 = 학습 중 망각 경보와 같은 객관식 묶음(cpt.md §15.8 — KMMLU-Redux · KMMLU-Pro 비법률 · HAE-RAE(제외 하위 뺌) · MMLU-Pro 통과분(법 밖)), 품질 확인(§24) 통과분만. 빠진 벤치는 빠졌다는 사실과 이유를 산출에 남기고 나머지로 판정.
- **검사**(값 = `eval.validity`):
  - (a) 벤치·채점 방식마다 정확도 95% 구간 하한(§3 ⑤ 부트스트랩 — 문항 단위, `eval.bootstrap_n`) **>** 우연 수준(`eval.chance` — 문항 1/k 의 평균) + `chance_margin_pp`.
  - (b) 벤치·채점 방식마다 **고른 보기 자리의 최대 몫 ≤ 정답 자리의 최대 몫 + `position_margin_pp`**. 우도 채점의 순환(`balanced_cyclic`)은 (문항, 순환) 줄마다 자리를 셈. 생성 채점의 추출 실패는 자리 분포에서 빼고 (d) 쪽에서 셈. v1 공식 지시 모델 KMMLU 의 「1번 쏠림 57%」(㉢ 분석 §3.1 — v1 메모)가 이 검사의 표적.
  - (c) 지시 모델(`chat_template = from_tokenizer`)만: 큰 벤치 평균에서 **|`render-3` 정확도 − `render-7` 정확도| ≤ `render_gap_pp`**. 넘으면 그 행은 생성 채점으로만 비교(우도 결과를 표에서 뺌).
  - (d) 생성 결과의 분모가 채점 대상 전체인지(결과 줄 수 = 묶음 문항 수 − 길이 초과) — 아니면 그 결과 묶음은 실패(옛 판 결과·추출 성공분만 센 결과를 거름).
- **처리**(판정은 이 산출의 measure 로만 — 다른 단계의 상태를 바꾸지 않음, D2-0048):
  - **기준점 행**(체크포인트 계보에 학습이 없음 — `checkpoint.json` 의 계보 칸): (a)·(b)·(d) 가운데 하나라도 실패 → `verdict = exclude_row`(모든 비교 표에서 빠지고 이유가 표 아래 각주로). (c) 만 실패 → `exclude_likelihood`(우도 결과만 빠짐).
  - **학습한 행**(계보에 cpt·sft·rl): 빼지 않는다 — `flag_trained`(「하네스 경보」와 실패한 검사를 그 행 옆에). 학습이 모델을 무너뜨린 것(예 v1 지시학습 모델의 추출 실패 21~25%)을 표에서 숨기지 않기 위해서다(설계 범위 안의 결정).
  - 표에서 빼고 각주를 다는 일은 보고 쪽(verdict.md §13)이 이 산출을 읽어 함.
- **산출**: `validity`: **`baseline_validity`**(새 타입 초안 — `{row, model_content_id, inputs[{role, content_id, render, suite}], checks{a{<bench>{<scoring>{ci_low, chance, margin, pass}}}, b{…{chosen_max, gold_max, pass}}, c{likelihood, generation, gap, pass} | null, d{…{n_rows, n_items, pass}}}, verdict: pass | exclude_row | exclude_likelihood | flag_trained, reasons[]}`) · measure `eval.validity{verdict, failed[]}`.
- precheck: `inputs.same_model`(입력 결과가 모두 같은 모델 content_id — 아니면 `validity_inputs_mismatch`, input · 2: 「관문 입력의 결과 묶음이 서로 다른 모델(<id 목록>)에서 왔습니다. 한 모델의 우도·생성 결과만 넣습니다」) · `inputs.render_fit`(기본 모델에 `render-7` 결과가 오면 거부 — 답 줄을 낼 수 없는 모델) · 공통 output.
- 레시피(배선 회차): 기준점 단계 뒤 모델마다 run 하나(each_model 은 단계당 배선 하나 — 우도·생성 결과 둘을 받는 별도 단계).

### 27.4 공식 지시 모델 공개 점수 재현 — 보고만

- `eval.validity.public_reference`(`{model, bench, value, condition, source}` 목록 — 원문(기술 보고서·카드)에서 직접 읽은 값 ㉡ 만, 채우는 일은 researcher)의 항목마다 **조건이 같은** 우리 결과(생각 끔·0샷·출력 상한 등 — 다르면 비교하지 않고 「조건 다름」)와의 차를 `validity` 보고에 적는다. |차| > 계약 상수 `PUBLIC_FLAG_PP_V1 = 5`%p 면 「재현 차 큼 — 렌더·생각 끄기·출력 상한 확인」 표시(설계 범위 — **표시만**, 관문 아님). 항목이 없으면 「비교 자료 없음」.
- 제작사 공개 점수는 기준점 표에 옮기지 않는다(§14.4 그대로) — 하네스 검산으로만(v1: 층 B 로 잰 공식 지시 모델 MMLU-Pro 0.755 대 카드 77.2%(조건 미기재) ㉡ 분석 §3.1).

### 27.5 개발 기출 망각 문항 — `forgetting_probe` 에 `domain_watch` 부분(cpt.md §15.8a 의 재료 — D2-0579 [4])

> 〔2026-11-24 — 사람 결정 D2-0664 → §38〕 아래 「804」는 이제 **`suite-tune-v0` 299** — 레시피 `forgetting_probe` 의 `dev` = 299 하나(505 는 최종 평가 몫, 학습 중에 읽지 않음).

- E-fp 의 `forgetting_probe` 산출에 부분 하나를 더한다: **개발 기출**(봉인 아닌 열린 개발 몫 — 승인된 `suite-tune-v0` + `suite-tune-pool-v0`, 804 ㉡ §19·§20.1 ⑥; 결정 문구의 「805」는 옛 판 수) 전부를 `render-1`(보기 문자 우도·순환)로 미리 렌더한 문항(프롬프트 토큰 id·보기 이어쓰기 토큰 id·정답 자리) + **init 으로 잰 문항별 기준 점수** + `group_id`(pbench 분할 연결 성분 — 짝 비교의 묶음 재표집 단위). 경보 벤치 부분과 같은 꼴, 부분 이름 `part = forgetting | domain_watch` 로 가름.
- 최종 보존(`final_heldout`)·최종 보조(`final_aux`) 기출은 넣지 않는다(봉인 — 학습 중에 열지 않음).
- 개발 기출을 학습 중 여러 번 보는 것은 평가일 뿐 학습 자료가 아니다(개발 묶음의 용도 그대로 — 조회 횟수는 spine 장부가 셈).

### 27.6 생각 모드 — 주 채점 끔(D2-0579 [6], D2-0565 ③ 갱신)

- 모든 주 표·지시학습 멈춤 기준(갈래 설계 §4)·하네스 관문 = **생각 끔**(등록부 선언대로 끔). 강화학습 효과 보고도 끔이 주(config `rl.report_thinking.main`).
- 생각 켬 결과(`rl.report_thinking.aux`)는 **보조 표** — 같은 `render-7`, 생각 켬, 출력 상한 = 계약 상수 `GEN_MAX_THINK_V1 = 4096`(v1 켬 측정과 같은 상한 ㉡ 분석 §2.3), 추출 실패율 병기, 주 결과와 섞지 않음(§14.1).

### 27.7 타입 · tool.toml · 판(초안 — 구현 회차에 시험과 한 커밋; types.toml record 문자열은 시험 오라클이 파싱)

- `eval_results` 칸 더함(`scoring_details.extract`·`gen_config.max_tokens` 실값) → `contract_version` 올림·`harness_version` `eval-3`. 옛 결과(판 2 — 우도)는 `[compat]` 로 그대로 읽힘(우도 렌더·채점 불변).
- 새 타입 `baseline_validity`(§27.3) · `forgetting_probe` 꼴에 `part`·`group_id`(E-fp 의 타입 초안에 더함).
- 새 명령 `validity` · 새 오류 `validity_inputs_mismatch` · 새 precheck `render.ans_inst_same`·`inputs.same_model`·`inputs.render_fit`.

### 27.8 구현 회차 · 영향(정본 목록 = 갈래 설계 §9)

V1(`render-7`·`extract-2`·분모·생각 켬 보조 표) → V2(`validity`·공개 점수 재현 보고) · E-fp+(개발 기출 부분). 영향: cpt(C5+ — 개발 기출 경보가 `domain_watch` 부분을 읽음) · verdict(표에서 빼기·각주·하네스 경보 표시) · trainset(코드 변경 없음 — 답 꼴 지시 글이 정본이 됨). 기존 기준점 산출(판 1 우도 — 기본 모델 셋)은 그대로(낡지 않음 — 우도 렌더·채점 불변).

### 27.9 v1 에서 가져온 것 · 버린 것(D2-0054 — 분석 문서 경유)

가져옴: 층 B(채팅 틀 + 생성 + 답 줄 추출 · 0샷 · 온도 0 · 생각 끔)의 짜임과 출력 상한 2048 · 연쇄 평가 로그의 「추출실패」 병기. 버림: 지시 모델을 채팅 틀 없는 보기 우도로 잰 표(우연 미만 0.192 ㉡) · 추출 성공분만 분모 · 기반과 지시 모델을 다른 하네스로 잰 비교 · 답 줄 표지 「[정답]: 보기번호」(우리는 학습·보상과 같은 `답:` 줄).

## 28. 구현 기록(생성 채점·하네스 관문 회차 V1·V2 — 2026-11-21, §27.2·§27.3·§27.4·§27.6 · tool-builder eval)

- **만든 것**(`tools/eval/src/pmodel_eval/`): `genscore.py`(render-7 사용자 턴 = 지시 `GEN_INST_V1` + `질문: …` + 보기 「A. …」 + `ans-inst-1` · 생각 끄기 선언 읽기 `thinking_plan` · 추출 `extract-2`(답 줄 = `_vendor/pmodel_verify` 의 `answer-line-1` vf-3) → 답 줄이 없으면 `extract-1` · 표지 읽기 `marks-1` · 결과 줄·비율) · `genflow.py`(evaluate 의 생성 갈래 — 시작 전 검사 몫·실행·종료 검사 몫) · `engines/vllmgen.py`(vLLM 작업 프로세스 — respgen 감싸개와 같은 짜임: 루프백만 있는 이름공간·오프라인 환경·탐욕·배치 고정·접두 캐시 끔·BOS 접두 중복 방지) · `engines/fakegen.py`(가짜 생성 엔진 — 시험 손잡이 `PMODEL_EVAL_FAKE_GEN`: follow·pos_a·wrong·hash, 답 줄 없음·「정답은 X」·multi·기권·생각 구간·잘림 몫, kill_after·chunk) · `validity.py`(관문 (a)~(d)·판정·공개 점수 재현 — 순수) · `validflow.py`(명령 `validity`).
- **evaluate 생성 갈래**: `scoring = ["generate_parse"]` + `engine = vllm`(실행 하나에 채점 하나). 우도 갈래 코드는 그대로 두고 `checks.precheck`·`cli.run_evaluate`·`checks.postcheck` 에서 갈라짐 — 우도 묶음은 바이트 그대로(기존 골든 EV-20·GOLD_CLOSED·test_eval_held_compat 통과). 새 파라미터 `thinking`(null·off = 끔 — resolved params 본문에서 빠짐, on = 보조 표·상한 4096). bundle = `harness_version eval-3`·`render{id: render-7, chat_template_sha256, thinking{mode, method, value}, ans_inst, ans_inst_sha256}`·`extract_ref`·`gen_config` · 줄 = `chat_line`(types chat_line 의 line 식 — 틀 ∥ kwargs ∥ 1)·`gen_config{temperature 0, max_tokens}`·`model_output[{continuation = 생성 글, sum_logits null, num_tokens, is_greedy true}]`·`scoring_details{extract{path, reason}, truncated}` · measure `eval.generation`(과제마다·전체 추출 실패·multi·기권·되돌림·잘림 비율, 엔진·배치·부분 산출 묶음 수).
- **설계 범위 안의 결정(장부 기록 요청)**: ① 생성 채점은 보기 순환 없음(문항당 한 줄 — suite 배치 그대로; 위치 쏠림은 관문 (b) 가 정답 자리 몫과 견줌) ② 길이 초과 = 프롬프트 토큰 + 출력 상한 > 모델 최대 길이 → 자르지 않고 빼서 `prompt_too_long` 으로 셈, 판정은 실행 때(채팅 틀 렌더가 엔진에 있음) ③ 표지 읽기 `marks-1`: 글자 표지가 있으면 글자만(「답: A. 3」의 3 은 보기 글), 답 글이 보기 하나의 글 그대로이거나 「표지(글자·숫자·원 숫자·괄호 가나다·원 한글) + 그 보기 글」이면 그 보기(보기 글 속 숫자를 표지로 읽지 않음 — data-engineer 음성 대조가 「답: 가상 보기 1」을 A 로 읽던 결함을 잡아 고침), 숫자 표지는 앞뒤가 글자·숫자가 아닐 때만(「제5조」의 5 는 표지 아님, 뒤 「번」 허용) ④ 기권 = 답 줄·「정답」 문장에 표지 없이 기권 낱말만(오답, 실패와 따로 셈) ⑤ `fallback_rate` = 답 줄이 없어 extract-1 로 간 줄의 몫(성공 여부 무관), 계약 넷에 `multi_rate` 를 더함 ⑥ 부분 산출 = 묶음(512 문항)마다 `<output>/_partial/<key>/generate/gen_{k:06d}.jsonl` 원자적 쓰기, 다시 돌리면 프롬프트 해시가 같은 묶음만 다시 씀, commit 뒤 지움 ⑦ 엔진 배치 `GEN_BATCH_V1 = 64`(소스 digest 로 열쇠에 듦) ⑧ 관문 (a) 의 구간 = evaluate 전체 구간과 같은 재표집(시드 `{ci_seed}:__all__`) ⑨ 관문 (b) 의 생성 쪽 정답 자리 몫은 표지를 읽은 같은 줄에서 셈 ⑩ 벤치 이름 = 결과 묶음 과제 이름 정렬 이음(같은 이름의 다른 묶음은 `@` + content_id 12자) ⑪ 기준점 행 = `checkpoint.json` `init.mode` ∈ {pretrained, random}, 그 밖(continued 등 — 병합 포함)은 학습한 행 ⑫ 공개 점수 항목의 조건 비교 = 항목 condition 의 키가 모두 우리 조건(`render`·`thinking`·`shots`·`max_tokens`)과 같을 때만, 모델 = 행 이름(파라미터 `row`, null 이면 체크포인트 산출물 이름).
- **계약 문안과 다른 곳(contract-designer 에게 — tool.toml 머리 주석 ①~⑥ 과 같음)**: ① `contract_version` 1 그대로(§27.7 은 올림) — 올리면 resolved_config 본문이 바뀌어 표지 사슬 바이트 같음 골든이 깨지고 우도 결과는 칸이 하나도 안 바뀜; `eval-3` 은 생성 묶음에만 ② `render.ans_inst_same` = 사본 글의 sha256 을 도구 안 고정 기록과 대조(실행 중 trainset 소스를 읽지 않음 — respgen 판 2 와 같은 방식), 세 도구 글 대조는 시험 `test_ans_inst_matches_trainset_and_respgen` ③ `validity` 는 `model`(checkpoint_hf)도 받음(행 판정·채팅 틀 선언) · 새 precheck `inputs.one_per_suite`·`validity.params_consistent` · 종료 검사 `validity.fields`·`eval.validity_recompute` ④ 산출 타입 `baseline_validity` 가 types.toml 에 없어 선언은 tool.toml 주석(cpt C3 선례) — 명령은 cli 로만 돎(spine 배선은 타입이 생긴 뒤) ⑤ 새 오류 다섯: `model_declaration_missing`·`thinking_cannot_be_disabled`(§14.1 이름)·`engine_version_mismatch`·`engine_network_open`(respgen 과 같은 이름)·`validity_inputs_mismatch`.
- **남은 것·보고(선택지만)**: ① **render-3(채팅 틀 보기 우도)이 아직 없음**(§14.7 ① — 지금 evaluate 는 채팅 틀 선언과 무관하게 render-1) → 관문 (c) 는 render-3 결과가 들어올 때만 재고, 지시 모델에 render-1 우도 결과가 오면 `inputs.render_fit` 이 거부함. 선택지: (a) 다음 eval 회차에 render-3 구현 (b) 지시 모델 관문은 생성 결과만으로 — (c) 를 뺀 채 운영 ② types.toml 갱신 필요(contract-designer — 이 회차는 고치지 않음): 새 타입 `baseline_validity`(record = `validity.json` 의 열쇠 `rule, row, model_content_id, lineage, baseline, chat_template, values, inputs, checks{a, b, c, d}, verdict, failed, reasons, public_reference`), `eval_results` 주석에 생성 묶음 칸(bundle `extract_ref`·`gen_config`·render 넓힘, 줄 `scoring_details.extract`·`truncated`) ③ E-fp+(`forgetting_probe` 의 `domain_watch`)는 이 회차 밖.
- **data-engineer 점검(2026-11-21 — 합성 산출 전수 독립 재계산, 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/v1v2/de/`)**: 생성 결과 줄·분모·추출·비율·관문 (a)~(d)·판정 모두 일치. 지은 답 글 82개 가운데 어긋남 셋 — ① 보기 글만 적은 답의 끝 숫자를 표지로 읽음(고침) ② 답 줄에 해설을 붙여 다른 글자가 들면 multi(보수적 해석 — 실모델 첫 측정의 multi_rate 로 판단) ③ 답 줄이 없을 때 단독 보기 줄을 받음(extract-1 그대로 — fallback_rate 로 감시). 전각 「Ｂ」는 표지 아님.
- **GPU 대기**: vLLM 실모델 1회 시험(작업 프로세스 렌더·토큰 수·생성·BOS 접두·배치 불변 모드 확인) — GPU·모델 금지 회차라 가짜 엔진으로만 종단 시험.
- **v1 에서 가져온 것·버린 것(D2-0054 — `dsm/tools/harness/generation.py` `extract_answer` 직접 읽음)**: 가져옴 — 생각 구간을 지운 뒤 추출 · 「정답(은/는) X」 문장 · 단독 보기 줄 · 본문 속 숫자를 줍지 않음(→ 숫자 표지의 앞뒤 경계) · 보기 본문으로 답한 경우(→ 「표지 + 그 보기 글」만 받음, 본문만으로는 고르지 않음). 버림 — 표식 `[정답]:`(우리는 학습·보상과 같은 `답:` 줄) · OpenAI 호환·외부 API 생성기 · 추출 실패를 분모에서 빼는 집계.

## 29. 계약 정리(2026-11-21 — contract-designer · §28 「계약 문안과 다른 곳」·「남은 것」의 처분, 이 절이 §14.7·§27 과 겹치면 이김)

**① 구현과 다르게 된 곳을 계약으로 받음**

| §28 | 계약(이 절이 정본) | 까닭 |
|---|---|---|
| ① 판 | **`contract_version` 1 그대로**(§27.7 의 「판 올림」을 대체). 생성 묶음은 `harness_version` `eval-3` 로 갈리고, 한 표·한 비교는 같은 `harness_version`·`render.id` 끼리(§15 규칙 그대로) | 우도 결과는 칸 하나도 안 바뀌고, 판을 올리면 resolved_config 본문이 바뀌어 이미 승인된 우도·표지 산출의 바이트 같음 증명이 깨짐. 생성 칸은 새 묶음에만 생기는 선택 칸이라 옛 묶음의 해석이 바뀌지 않음 |
| ② 답 꼴 지시 대조 | `render.ans_inst_same` = 도구 안 사본 글의 sha256 을 도구 안 고정 기록과 대조 · 세 도구(trainset 정본 · respgen · eval) 글이 같은지는 계약 시험 `test_ans_inst_matches_trainset_and_respgen` | 실행 중인 도구가 남의 도구 소스를 읽지 않게(respgen 계약 §5 와 같은 방식) |
| ③ `validity` 입력 | `validity` 는 결과 묶음(`likelihood`·`generation`) 말고 **`model`(checkpoint_hf — 부모, 권리 전파 없음)도 받음**: 기준점·학습한 행 판정(`checkpoint.json init.mode` — 기준점 = `pretrained`·`random`, 그 밖 = 학습한 행)과 채팅 틀 선언을 결과 묶음이 아니라 체크포인트에서 읽음. 새 precheck `inputs.one_per_suite`(같은 묶음의 결과가 둘 이상이면 거부)·`validity.params_consistent`(받지 않는 칸·빠진 칸) · 종료 검사 `validity.fields`(타입 검사 — types.toml `baseline_validity`)·`eval.validity_recompute`(입력에서 판정 다시 셈) · 표 행 이름 파라미터 `row` | 결과 묶음의 `model_content_id` 만으로는 계보(학습 여부)를 알 수 없음 |
| 설계 범위 ① | **생성 채점은 보기 순환 없음** — 문항당 한 줄(`repeat = 0`), suite 배치 그대로. 위치 쏠림은 관문 (b) 가 고른 자리 몫을 정답 자리 몫과 견주어 잡음 | 생성은 순환마다 한 번씩 생성해야 해 비용이 순환 수배이고, 쏠림은 (b) 로 따로 봄 |
| ⑤ 새 오류 다섯 | `model_declaration_missing`(human · 2)·`thinking_cannot_be_disabled`(human · 2 — §14.1 의 이름) · `engine_version_mismatch`(environment · 2)·`engine_network_open`(environment · 2 — respgen 과 같은 이름·같은 문안) · `validity_inputs_mismatch`(input · 2 — §27.3 문안). recovery 정본 = tool.toml `[errors]` | 같은 뜻은 도구 사이 같은 이름 |

**② render-3(채팅 틀 보기 우도) — 조율자 선택 (a): 다음 eval 회차에 구현.** 그때까지 지시 모델(`chat_template = from_tokenizer`)의 우도 결과는 만들지 않고(`inputs.render_fit` 이 render-1 우도를 거부 — 지금 동작 그대로), 관문 (c) 는 render-3 결과가 들어오는 회차부터 잰다. 그 회차의 할 일: evaluate 에 render-3(§14.7 ① — 채팅 틀로 감싼 보기 글자 우도, 순환 그대로) · validity 의 (c) 재료 · 우도 묶음 바이트 불변(render-1 골든 그대로). 그 전 지시 모델 관문은 생성 결과의 (a)·(b)·(d) 만으로 판정하고 `checks.c = null`(재지 않음 — 실패가 아님)으로 둔다.

**③ 타입**(types.toml — 이 회차가 더함): 새 타입 **`baseline_validity`**(`validity.json` 열세 칸 — `rule, row, model_content_id, lineage, baseline, chat_template, values, inputs, checks{a, b, c, d}, verdict, failed, reasons, public_reference` — types.toml 에는 판정 칸 이름을 자리표시로 적음(spine 어휘 시험), 검사 `validity.fields`, 닫힌 목록 `validity_result`) · `eval_results` 주석에 생성 묶음 칸(bundle `render` 넓힘·`extract_ref`·`gen_config`, 줄 `chat_line`·`gen_config`·`model_output`·`scoring_details{extract, truncated}`, 길이 초과 = `dropped_items` 사유 `prompt_too_long`) — 필수 키 목록·검사 이름은 바꾸지 않음(생성 묶음만의 선택 키). `forgetting_probe` 의 `part`·`group_id`(§27.7)는 같은 날 cpt 정리(cpt.md §15.22 ①)에서 타입에 들어감.

**④ 다음 eval 회차가 할 일**(배선 — 계약은 여기서 끝남): tool.toml 의 `validity` 주석 블록을 풀고 `[tool].commands` 에 `validity`, `checkpoint_hf` 소비 역할 `model` 의 `commands` 에 `validity` · render-3(②) · 레시피 배선(기준점 단계 뒤 모델마다 validity run — §27.3 「레시피」).

**⑤ 설계 범위 안의 결정**(장부 기록 요청): (가) 판 1 유지·생성 묶음만 `eval-3` (나) validity 의 `model` 입력과 새 검사 넷 (다) 생성 채점 순환 없음 (라) 오류 다섯을 다른 도구와 같은 이름으로 (마) render-3 전 지시 모델 관문은 (c) 를 null 로 두고 (a)·(b)·(d) 만 — (마)는 조율자 선택 (a) 의 귀결.

## 30. 구현 기록(망각 문항 · render-3 회차 E-fp/E-fp+ — 2026-11-21, cpt.md §15.8·§15.8a · §27.5 · §29 ②④ · 사람 결정 D2-0569 ⑦ · D2-0577 ④ · D2-0579 [4] · D2-0585 · tool-builder eval)

- **만든 것**(`tools/eval/src/pmodel_eval/`): `probe.py`(순수 — 규칙 `fp-1` 읽기·기본 거름·층화·제외 목록 적용·벤치 배정·줄 짓기·기준 정확도·꼴 검사·법 경계 다시 셈) · `probeflow.py`(명령 `probe` — 시작 전 검사·기준 점수 부분 산출/재개·산출·종료 검사) · `rules/probe.json`(규칙 `fp-1` — 바이트 정본, sha256 = measure `eval.probe.rule_sha256`) · `chatlik.py`(`render-3` — 채팅 틀 보기 우도). evaluate 는 `scoring.score(…, chat=)`·`checks`(precheck 의 render-3 갈래 `genflow.lik_chat_findings`, postcheck 의 `chat_expect`·`chat_render_problems`)·`cli`(bundle `render`·`harness_version`)만 고침.
- **명령 `probe`**: 입력 `model`(checkpoint_hf — 학습의 init) · `watch`(qa_jsonl 여럿 — 원천마다 하나) · `dev`(eval_suite 여럿 — 선택) · `qc`(qc_exclusions 여럿 — 선택, evaluate 와 같은 역할) · 파라미터 `qc_seed`(MMLU-Pro 층화 씨앗 — config `eval.final_qc.seed` 와 같은 값이어야 품질 확인 시트와 같은 2,000) · `engine`(hf 만) · `ci_seed`(엔진 씨앗) · `limit`(벤치마다 앞 N 문항). 산출 `forgetting_probe`(types.toml 그대로 — 줄 열한 칸, probe.json 일곱 칸) · measure `eval.probe`.
  - **줄** = (문항, 순환 r): `prompt_ids` = evaluate 우도 채점이 엔진에 넘기는 프롬프트 토큰과 같음(render-1 은 BOS 접두 + 「질문 … 답:」, render-3 은 틀 렌더 — 틀 글이 접두로 시작하면 다시 붙이지 않음) · `option_ids` = 보기 문자 이어쓰기(render-1 `" A"`, render-3 `"A"`) · `gold` = (원 정답 + r) mod k · `ref_logprobs` = init 의 보기별 로그 확률 합(hf 엔진 — evaluate 와 같은 단일 장·fp32·`BATCH_V1`) · `group_id` = 반입 기록의 group_id(일반 능력)·pbench 분할 연결 성분(개발 기출). 시험 `test_same_computation_as_evaluate` 가 evaluate 요청과 토큰이 같음을 봄.
  - **probe.json.batch** = 기준 점수를 잰 배치 구성(엔진 hf·fp32·단일 장·`rows_per_batch` 8·`chunk_lines` 2048 — 줄 id 순으로 2048 줄씩 한 묶음, 묶음 안은 evaluate 와 같은 순전파 줄 정렬). cpt ⑤b 가 같은 구성을 따름.
  - **부분 산출·재개**: 2048 줄마다 `<output>/_partial/<key>/probe/chunk_{k:06d}.jsonl`(줄 id·토큰 sha·보기 로그 확률) 원자적 쓰기, 다시 돌리면 id·sha 가 같은 묶음은 건너뜀, commit 뒤 지움. 시험 손잡이 `PMODEL_EVAL_BREAK=probe_kill:<n>,probe_chunk:<m>`(n 번째 새 묶음을 쓴 직후 정리 없이 끝 — 일부러 죽였다가 재개).
- **규칙 `fp-1`(설계 범위 안의 결정 — 장부 기록 요청)**: ① 「개발 부분집합」 = 벤치 조건을 지난 문항 **전부**(따로 줄이지 않음 — 큰 벤치라 경보 평균 하락의 95% 반폭이 2%p 보다 넉넉히 작고, 비용은 아래 실측) ② 법률 하위는 **따로 벤치**(`kmmlu_pro_law`·`mmlu_pro_law`, `in_alarm_avg = false`) — probe.json `benches` 의 열쇠가 (name, part) 라 한 벤치 안 하위로는 평균 밖 표시를 못 함 ③ KMMLU-Pro 「법」 과목이지만 자격 4종 밖(588)은 어느 벤치에도 넣지 않음(`unassigned` 로 셈 — D2-0577 ④ 가 그 몫을 평균에서 빼고 따로 보고하지도 않음) ④ MMLU-Pro 층화 = `finalqc.build_bench`(품질 확인 시트와 같은 함수·같은 단위 `{mmlu_pro, full, stratified_n 2000}`·같은 씨앗 → 같은 2,000) — 전수 정책(`checked_only`) 제외 목록이 오면 층화를 건너뛰고 목록 통과분 ⑤ 제외 목록 적용 = `qcuse.plan`(evaluate 와 같은 정책) · 품질 확인 단위 판정 `meets = false` 인 벤치는 `excluded_benches`(`qc_unit_failed`) ⑥ 문항이 하나도 안 남은 벤치·입력을 안 준 벤치는 `excluded_benches`(`no_items`·`input_not_given`) · HRM8K 는 늘 `excluded_benches`(`generation_scored_report_only`) ⑦ 렌더 = init 체크포인트 선언(none → render-1 · from_tokenizer → render-3) ⑧ 줄 id 순서 = 코드포인트(보기 10개까지라 순환 번호 한 자리).
- **render-3**(§29 ② 처분 (a)): 우도 채점(`letter_likelihood`)에서 체크포인트 등록부 선언이 `from_tokenizer` 이고 tier 가 easy 가 아니면 `render-3` — 틀 렌더(transformers `apply_chat_template` · add_generation_prompt · 생각 끄기 선언대로) 프롬프트 = 사용자 턴 `LIK_INST_V1`(「다음 문제를 읽고 보기 가운데 정답 하나를 고르십시오. 보기 문자 하나로만 답하십시오.」) + 「질문: …」 + 보기 줄, 이어쓰기 = 앞 공백 없는 보기 문자, 순환 그대로. bundle `harness_version` `eval-3` · `render{id: render-3, chat_template_sha256, thinking{mode, method, value}, inst_sha256}` · 줄 `chat_line`(types chat_line 식). 선언 none·없음 체크포인트는 render-1/2 **바이트 그대로**(EV-20·GOLD_CLOSED·표지 사슬 골든 통과). 채팅 틀 선언 체크포인트의 easy 는 `param_value_not_implemented`(render-4 미정 — §14.1). 종료 검사 `eval.render_matches_tier` 가 render-3 묶음을 체크포인트 틀 sha·생각 끄기·지시 글 sha·사용자 턴 글·chat_line·이어쓰기로 대조(틀 렌더 자체는 엔진 몫 — 표준 postcheck 는 transformers 없이 돎). 관문 (c) 는 이제 실제 evaluate 결과로 잼(시험 `test_validity_measures_render_gap_with_render3`).
- **validity 배선**(§29 ④): tool.toml 주석 블록을 풂 — `[tool].commands` 에 `validity`·`probe`, `checkpoint_hf` 역할 `model` 의 `commands` = evaluate·validity·probe, `qc` 의 `commands` 에 probe, 새 소비 역할 `watch`·`dev`, 산출 `baseline_validity`·`forgetting_probe`. 레시피 배선(기준점 단계 뒤 validity run·probe 단계)은 이 회차 밖.
- **계약 문안과 다른 곳·더한 곳(contract-designer 에게 — tool.toml 머리 주석 ①~④)**: ① 명령 이름 `probe`·역할 `watch`·`dev` — cpt.md §15.16 「eval 계약이 정함」인데 eval 계약 절이 없어 구현이 정함(이 절을 계약으로 받거나 이름을 정해 주기) ② §27.5 의 `part = forgetting | domain_watch` → types.toml 닫힌 값 `forgetting_watch | domain_watch` 를 따름 ③ 도구 고유 종료 검사 `eval.probe_recompute`·`eval.probe_law_outside_avg`, 새 precheck `probe.params_consistent`·`inputs.source_known`·`inputs.dev_open`·`inputs.dev_disjoint`·`probe.parts_present`(그리고 소비자 requires 이름 `probe.tokenizer_line_matches` 를 생산자 precheck·postcheck 에서도 씀) ④ 벤치별 init 기준 정확도는 measure `eval.probe.baseline`(probe.json 키는 types 그대로 일곱 — 칸을 더하지 않음).
- **실데이터 건조 실행 ㉠**(2026-11-21, 그림자 출력 루트 — 입력 = 진짜 output 승인판 심볼릭 링크, 가짜 엔진이라 ref_logprobs 는 가짜·줄·토큰·구성은 진짜, init = qwen3-8b-base `gate_passed`, render-1, 80.9초 · 표준 종료 검사 36초 통과): `kmmlu_redux` 2,587 문항(10,348 줄) · `kmmlu_pro_nonlaw` 1,648(8,200) · `kmmlu_pro_law` 586(2,930 — 평균 밖) · `haerae` 1,530(7,650) · `mmlu_pro_nonlaw` 1,806(17,131) · `mmlu_pro_law` 194(1,838 — 평균 밖) · `polqa_dev` 804(3,216 — domain_watch). 합 9,155 문항·51,313 줄·프롬프트 토큰 10,565,699(가장 긴 줄 1,484 토큰). 장부: 후보 20,517 = 9,155 + 빠짐(HAE-RAE 서술형 672 · MMLU-Pro 층화 밖 10,102 · KMMLU-Pro 「법」 과목 4종 밖 588). 길이 초과 0. records 샤드 셋 6.98 MB.
  - **비용 어림**(㉠ 토큰 수에서 — 실측 아님): 평가 지점마다 프롬프트 약 1,060만 토큰 순전파(보기 문자는 한 토큰이라 프롬프트마다 한 줄). 지점이 많으면(감쇠 구간 포함 10~20) 학습 중 감시 비용이 커서, 줄이고 싶으면 「벤치마다 문항 상한」을 규칙 판 올림(fp-2)으로 더할 수 있음 — 사람이 정할 값은 아님(설계 범위), 첫 파일럿의 지점당 시간을 보고 정함.
- **발견(보고 — 고치지 않음, 다른 회차 몫)**: 품질 확인 시트의 MMLU-Pro 층화(`finalqc.stratified`)는 층을 `metadata.subset`(파일 분할 test 12,032 · validation 70)으로 나눠 D2-0566 ② 의 「분야 칸 비례」가 아님 — 고른 2,000 = test 1,991 + validation 9, 분야 편차 최대 ±18(engineering 179 대 비례 161) ㉠. probe 는 품질 확인 통과분과 같은 집합이어야 해서 같은 함수를 씀(고치면 두 곳이 같이 바뀜). 선택지: (a) 품질 확인 단위 정의에 분야 층(subsets 칸 또는 층 칸 이름)을 더해 qcsheet·probe 를 함께 고침(qcsheet 산출이 아직 없어 낡을 것 없음) (b) 지금대로(파일 분할 층 — 분야 비례는 기대값으로만) (c) validation 9 만 빼는 조건을 규칙에.
- **data-engineer 점검(2026-11-21 — 건조 산출 전수 독립 재구성, 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/efp/de/`)**: 51,313 줄 전부 id·프롬프트 토큰·정답 자리·group_id 일치, 수지 in = out + Σ dropped 성립, 경보 평균 벤치에 법 문항 0(반대로 평균 밖 4,768 줄은 전부 법 문항) · 음성 대조 셋(법 문항을 비법률 벤치로 옮긴 사본 등) 모두 잡힘, 토큰 id 모두 어휘 안, 개발 기출은 봉인 묶음과 id·group_id 겹침 0. 사람이 볼 것(보고만 — 도구 결함 아님): ① HAE-RAE 1,530 문항은 원천 질문 글 안에 「### 선택지: (A)…」 가 이미 있어 render-1 보기 줄이 한 번 더 붙음(기준점·학습 중이 같은 렌더라 비교에는 영향 없음 — 추천 그대로) ② 정답 글이 다른 보기와 같은 문항 14(haerae 12·redux 1·pro 1 — 0.15% 이하) ③ 제외 목록이 있는 입력의 qc 경로(qc_excluded·qc_unchecked·qc_unit_failed·checked_only)는 실데이터로 못 봄(품질 확인 산출이 아직 없음 — 합성 시험도 이 회차엔 없음, test-engineer 몫).
- **GPU 대기**: 실모델 기준 점수 1회(hf 엔진 — 지점당 시간·메모리·결정성 두 번 해시) — GPU 금지 회차라 가짜 엔진으로만 종단 시험.
- **cpt C5 에 넘기는 것**: 줄 = 받는 쪽이 렌더하지 않고 `prompt_ids` 뒤 `option_ids[j]` 의 로그 확률 합만 셈 → 고른 보기 = 가장 큰 값(같으면 앞 자리 — `scoring.argmax_first`) → 문항 점수 = 맞힌 순환 비율 → 벤치 정확도 = 문항 평균 → 경보 평균 = `in_alarm_avg = true` 이고 `part = forgetting_watch` 인 벤치 정확도의 단순 평균(`eval.probe.baseline.forgetting_watch_avg` 와 같은 식) · 개발 기출 = `part = domain_watch` 줄, 짝 비교의 재표집 단위 `group_id` · ⑤b 대조 값 = 줄의 `ref_logprobs`(문항 단위 고른 보기 일치율 ≥ 0.99 · 경보 평균 차 ≤ 0.2%p) · 배치 = `probe.json.batch` · 토크나이저 대조 = `probeflow.tokenizer_line_problems`(probe.json.tokenizer_line = manifest = init manifest, init content_id, 모든 id < 어휘 크기 — cpt 는 남의 소스를 import 하지 않으므로 같은 식을 옮겨 둠).
- **v1 에서 가져온 것·버린 것**(D2-0054 — `dsm/pipeline/stages/s10_track/run.py` 직접 읽음): 가져옴 — 일반 회귀 = 벤치 목록 정확도 차의 **단순 평균**(목록은 계약·설정에서, 코드에 박지 않음 — v1 `measurements.yaml#general_regression_pp.suite`) · 기준점 대비(체크포인트 0) · 도메인 개발 정확도(`polqa_dev_acc`)를 같은 감시에 · 해시 모의 엔진으로 배선만 보는 시험(stub → 가짜 엔진). 버림 — 체크포인트 폴더를 따로 폴링하는 감시 데몬(v2 는 eval 이 미리 렌더하고 cpt 가 학습 안에서 셈) · 기준점을 다른 경로(s07 결과)에서 가져와 렌더가 다를 수 있던 것(v2 는 같은 산출 안에서 같은 렌더로 재고 ⑤b 가 대조) · 기준점이 없으면 「못 낸다」 로그만 남기고 경보 없이 진행(v2 는 probe 없으면 학습 run 이 시작하지 않음 — cpt.md §15.8) · 법률 과목 구분 없는 KMMLU 한 덩어리 하락(`kmmlu_drop`).

## 31. 구현 기록(망각 감시 생성 채점 묶음 회차 FW-gen + A0 배선 준비 — 2026-11-22, 4B 배선 계획 `docs/design/qwen3-4b-current-server.md` §5 FW-gen·A0-w · 사람 결정 D2-0579 [5] · D2-0597 Q2-225 · 조율자 기록 D2-0616·D2-0637 · tool-builder eval)

> 계약 문안 회차(contract-designer) 없이 조율자 지시로 구현했다 — 이 절의 명령·역할·산출 꼴·규칙은 **구현이 정한 것**이고, 계약으로 받을지·이름을 바꿀지는 아래 ⑥ 의 질문이다.

**① 왜**: sft 정식 멈춤 판정(sft.md §8.1 ② — `alarm_results`·`alarm_reference` = 벤치마다 eval 생성 채점 결과 묶음 하나)과 하네스 관문의 큰 벤치(§27.3)는 「eval `probe` 의 `in_alarm_avg` 벤치와 같은 문항」의 **생성 채점용 `eval_suite`** 를 읽는데, 그런 묶음은 KMMLU-Redux 의 `suite-general-v0`(pbench `holdout_dev` — 원천 칸 거름 없음) 하나뿐이었다(4B 계획 §8 ③ 「끊긴 곳 하나」). pbench 는 봉인 도구라 eval 새 명령으로 만든다.

**② 만든 것**(`tools/eval/src/pmodel_eval/`): `watchsuite.py`(순수 — 규칙 `ws-1` 읽기·문항 고르기·질문 다듬기·타입 거름·suite.json·measure) · `watchflow.py`(명령 `watchsuite` — 시작 전 검사·산출·종료 검사) · `rules/watchsuite.json`(규칙 `ws-1` — 바이트 정본, sha256 = suite.json `watch.rule_sha256`·measure) · `params.py`(`thinking` 에 참/거짓이 오면 따옴표 안내 오류 — 받는 값·스키마 불변) · 배선(`cli.py`·`checks.py` 종료 검사 갈래·`tool.toml`·`meaning.py`). 시험 `tests/test_eval_watchsuite.py`(14)·`tests/test_eval_a0_prep.py`(8).

**③ 명령 `watchsuite`**
- 입력: `watch`(qa_jsonl — **정확히 하나**, 원천 하나; probe 와 같은 역할) · `qc`(qc_exclusions 여럿 — 선택, evaluate·probe 와 같은 역할·같은 정책 `qcuse.plan`). 파라미터: `qc_seed`(MMLU-Pro 층화 씨앗 — 층화 원천이면 필수, probe·품질 확인 시트와 같은 값이어야 같은 2,000) · `limit`(표본 — 타입 거름 뒤 id 순 앞 N) · `log_level`. 받는 칸 밖이 오면 `param_invalid`(`watchsuite.params_consistent`).
- 산출 `watch_suite`(타입 `eval_suite` — 기존 타입 그대로): `access.json {tier: main}` · `suite.json` = 타입 다섯 칸(`tier`·`suite_rules_version = "ws-1"`·`seed = qc_seed`·`tasks{<벤치>: {n, scoring: choice, position_counts}}`·`inputs`) + 선택 칸 `purpose = forgetting_watch` · `watch{rule, rule_sha256, select_rule(fp-1), select_rule_sha256, source, bench, in_alarm_avg: true, subset_rule, option_order: source, item_origin{…}}` · `items/shard_{idx:06d}.jsonl.zst`(types eval_suite record 그대로 — id = 반입 기록 id = probe 줄의 item_id). 권리 = watch 반입의 권리(문항 글이 실림 — train deny 그대로 내려감).
- 시작 전 검사: `params.schema` · `watchsuite.params_consistent` · `inputs.manifest`·`inputs.not_sample` · `inputs.boundary_recheck` · `inputs.one_source_each` · `inputs.source_known`(fp-1 의 원천만) · `rights.evaluate_allowed` · `qc.related` · `watchsuite.items_present`(남은 문항 0 이면 멈춤 — fp-1 이 벤치를 뺀 사유 포함) · `upstream.revoked` · `output.dir_writable`·`output.by_key`.
- 종료 검사(통과해야 manifest): types eval_suite 의 checks ∪ requires 전부(`suitecheck.boundary_problems` — 소비자 evaluate 의 `inputs.boundary_recheck` 와 **같은 함수**: 샤드·utf-8·필수 칸·id 유일·id 순·NFC·닫힌 값·정답이 보기 안·같은 보기 없음·정답이 질문 안에 없음·suite.header·access.tier_present) + 도구 고유 `eval.watchsuite_recompute`(입력에서 문항·suite.json·measure 다시 짓기, 장부 닫힘, **묶음 문항 ⊆ fp-1 이 이 벤치에 배정한 문항**) · `eval.watchsuite_law_outside`(원천 기록을 다시 읽어 fp-1 `law_guard` 에 걸리는 문항이 없는지 — 배정 코드와 독립) · `eval.no_absolute_paths` · 공통 셋.
- measure `eval.watchsuite{rule, rule_sha256, select_rule, select_rule_sha256, source, bench, items, selected, question_cut, by_subset, item_origin, position_counts, options_per_item, ledger{unit 문항, in, out, dropped{13 사유}}, qc{content_ids, applied}}` — in = out + Σ dropped.

**④ 규칙 `ws-1` — 설계 범위 안의 결정(장부 기록 요청)**
- (가) **원천 하나 = run 하나 = 묶음 하나**: 레시피 run 에 리터럴 자리가 없으므로 어느 벤치인지는 **입력으로** 정함(sft 조각 끝을 입력으로 정한 선례) — 원천의 경보 평균 벤치(fp-1 에서 원천마다 정확히 하나: redux→`kmmlu_redux` · pro→`kmmlu_pro_nonlaw` · haerae→`haerae` · mmlu→`mmlu_pro_nonlaw`). 법률 하위(`kmmlu_pro_law`·`mmlu_pro_law` — 평균 밖)는 묶음을 만들지 않고 `other_bench` 로 셈.
- (나) **과제 하나 = 벤치 이름**(분야별 과제로 쪼개지 않음): sft `sft.alarm_check.by_bench`(과제 이름 + 묶음 id) · validity 벤치 이름(과제 이름 이음)이 probe 벤치 이름과 같아짐. 분야 분포는 measure `by_subset`.
- (다) **문항 = fp-1 이 그 벤치에 배정한 문항 전부**(따로 줄이지 않음 — probe 의 fp-1 ① 과 같은 까닭, 생성 비용은 ⑤ 실측) 에서 아래 (라)(마) 로 빠진 것만 뺌. 층화·제외 목록·벤치 배정은 `probe.build` 를 그대로 부름(같은 집합에서 출발 — 고치면 둘이 같이 바뀜).
- (라) **질문 다듬기**(`question_cut` — HAE-RAE 만): 반입 질문 글이 원천 질의 틀 그대로라 「### 선택지:」 아래에 보기 목록과 「### 정답:」 + 보기 목록(파이썬 목록 글)이 이미 들어 있음(§30 data-engineer ①). render-7 이 보기를 「A. …」 로 다시 붙이므로 표지 줄부터 끝까지 잘라 질문 머리만 남김. 표지 줄이 정확히 하나이고 잘린 쪽이 「(A) 보기0 (B) 보기1 …」(공백 정규화)로 시작할 때만 — 아니면 `stem_unparsed`. probe(render-1·3)는 원래 글 그대로(우도 렌더는 기준점·학습 중이 같은 렌더라 비교에 영향 없음 — §30 추천 그대로).
- (마) **타입 거름**(eval_suite checks — pbench holdout 의 외부 벤치 거름과 같은 조건): 보기 글이 같은 보기 둘 이상 → `duplicate_options` · 정답 글(공백 정규화)이 질문(다듬은 뒤) 안 → `answer_in_question` · 출처 표시가 `origin_map` 밖 → `origin_not_allowed`. 숨기지 않고 장부에 셈.
- (바) **보기 순서 = 원천 그대로**(정답 자리 균형 배치 없음): 공개 점수와 같은 조건(§27.4 재현 비교) · probe 순환 0 과 같은 순서 · 위치 쏠림은 관문 (b) 가 정답 자리 몫과 견줌. option `key` = 반입 `src_pos`(pbench 와 같은 칸).
- (사) **출처 표시**(`origin_map`): `human → human` · `llm_assisted → derived`. MMLU-Pro 반입은 전부 `llm_assisted`(원 MMLU 질문 + 모델이 늘린 오답 보기)라 `human` 으로 적지 않음 — `generated` 는 gen 기록이 있어야 해서 아님. `record_source` 는 늘 `human`. ⑥ (나) 질문.
- (아) tier `main`(열린 묶음 — 학습 중 여러 번 보는 평가) · `exposure{question: unknown, source_text: external}`(pbench 외부 벤치와 같은 값).

**⑤ 실데이터 건조 실행 ㉠**(2026-11-22, 그림자 출력 루트 — 입력 = 진짜 output 승인판 심볼릭 링크 `ingest/bench-*-qa@approved`, `qc_seed = "fqc-v01"`, 품질 확인 제외 목록 없음 — 산출 아직 없음; 진짜 output 에는 안 씀)

| 묶음(벤치) | 문항 | probe 같은 벤치 | 빠짐(사유) | 걸린 시간 |
|---|---|---|---|---|
| `kmmlu_redux` | **2,574** | 2,587 | answer_in_question 12 · duplicate_options 1 | 0.9초 |
| `kmmlu_pro_nonlaw` | **1,610** | 1,648 | answer_in_question 37 · duplicate_options 1 (+ 원천 안 other_bench 586 · unassigned 588) | 0.9초 |
| `haerae` | **1,413** | 1,530 | duplicate_options 108 · answer_in_question 9 (+ not_choice 672) · 다듬음 1,413 · stem_unparsed 0 | 0.8초 |
| `mmlu_pro_nonlaw` | **1,775**(item_origin derived) | 1,806 | answer_in_question 31 (+ not_stratified 10,102 · other_bench 194) | 10.0초 |
| 합 | **7,372** | 7,571 | | |

- 네 묶음 모두 종료 검사 통과 · 묶음 문항 ⊆ probe 의 같은 벤치 문항(같은 날 같은 입력으로 돌린 probe 건조 산출과 대조) · 두 번 돌려(다른 그림자 루트) content_id 넷 모두 같음(결정적). KMMLU-Redux 2,574 는 `suite-general-v0` main 2,504 + pool 70 과 같은 수(같은 거름 조건).
- HAE-RAE 의 같은 보기 둘 108(7.1%)은 자료 결함(예: 5 보기 가운데 두 보기의 글이 같음 — 정답 보기가 겹친 것 9) — 생성 답 「B」 와 「E」 가 같은 글이 되어 채점할 수 없어 뺌. 하위별: 낱말 뜻 맞추기 58 · 드문 낱말 22 · 표준 용어 15 · 외래어 10 · 역사 3.
- 비용 어림(㉠ 문항 수에서 — 실측 아님): 지점 평가 하나 = 7,372 문항 생성(탐욕 1회·출력 상한 2048). 4B 지시 모델 생각 끔이면 답이 짧아(「짧은 근거 + 답:」) 한 지점 수십 분 안쪽으로 봄 — 실측은 W2 의 vLLM 첫 실행(G1)에서.
- 사람이 볼 것(보고만): HAE-RAE 일반 상식 하위의 일부 질문 끝에 「### 참고:nan」(원천 판다스 빈 값 글)이 남아 있음 — 질문 머리 안이라 그대로 둠(뜻에 영향 없음).

**⑥ 계약 문안과 다른 곳·질문(contract-designer 에게 — 고르지 않음)** — 〔2026-11-22 처분: §32 ① (D2-0638 조율자 선택 (가)~(라) + (마) 실키)〕
- (가) 명령 `watchsuite`·산출 역할 `watch_suite`·입력 역할 `watch`·`qc` 재사용·규칙 `ws-1`·검사 이름 넷(`watchsuite.params_consistent`·`watchsuite.items_present`·`eval.watchsuite_recompute`·`eval.watchsuite_law_outside`)은 구현이 정함 — 이 절을 계약으로 받거나 이름을 정해 주기.
- (나) **MMLU-Pro 의 item_origin**: (a) `derived`(지금 — 사람 저작이라 적지 않되 생성 문항도 아님) (b) `human`(원 질문이 사람 저작 — 대신 suite.json 에 출처 표시 분포를 남김) (c) MMLU-Pro 를 생성 채점 경보에서 뺌(그러면 probe 경보 평균 벤치와 집합이 달라짐). 추천 (a) — 최종 보고 「사람 저작만」 첫 줄 규칙(config `eval.main_table_first_row`)이 이 묶음을 사람 저작으로 오인하지 않음.
- (다) **KMMLU-Redux 묶음 둘**: 기존 `suite-general-v0`(pbench — 정답 자리 균형 배치·과제 = 분야 14) 와 이 명령의 `kmmlu_redux`(원천 보기 순서·과제 하나)는 문항 집합이 같고 보기 배치가 다름. A0·학습 지점·sft 경보·관문 큰 벤치의 생성 채점은 한 묶음으로 통일해야 같은 표(§27.2 「같은 표의 모든 행이 같은 렌더·같은 추출」). 추천: 망각 감시 넷은 이 명령의 묶음으로 통일(probe 와 같은 문항·순서), `suite-general-v0` 은 이미 있는 기준점 우도 표에만.
- (라) types.toml `eval_suite` 주석: 생산자에 eval `watchsuite` 를 더하고 suite.json 선택 칸 `purpose`·`watch`(이 절 ③)를 적기 — 필수 키·검사 이름은 그대로(이 회차는 types 를 고치지 않음).
- (마) **config `eval.final_qc.seed` 가 주석(제안)뿐** — probe·watchsuite 의 `qc_seed` 를 받을 실키가 없음. 배선 회차가 실키로 풀거나 다른 키를 정해야 함(값은 품질 확인 시트와 같은 `"fqc-v01"` 이어야 같은 MMLU-Pro 2,000).

**⑦ A0 배선 준비 — 배선 회차(A0-w · contract-designer)에 넘기는 것**(레시피·config 는 이 회차에서 고치지 않음) — 〔2026-11-22 배선함: §32 ② — 단계 이름은 그 표가 정본〕

| 단계(제안) | 명령 | consumes | params_from_config(제안 키) | 비고 |
|---|---|---|---|---|
| 망각 감시 묶음 넷(`watch_suite_<원천>` — run 넷) | eval `watchsuite` | `watch`: `art://ingest/bench-{kmmlu-redux,kmmlu-pro,haerae,mmlu-pro}-qa@approved` | `qc_seed: eval.final_qc.seed`(⑥ (마)) | 산출 이름 제안 `watch-suite-kmmlu-redux` 등. 품질 확인 제외 목록이 생기면 `qc` 를 넣은 새 판(@v<N>) |
| A0 생성 채점(each_model `base_model.model_choice.instruct_candidates`, use baseline) — 개발 기출 tune·pool · 감시 넷 | eval `evaluate` | `suite` · `model` | `scoring: eval.generation.scoring` · `engine: eval.generation.engine` · `thinking: eval.generation.thinking` · `position: bench.mcq_position`(evaluate 필수 — 생성은 순환하지 않음) · `bootstrap_n: eval.bootstrap_n` | 새 잎 제안 `eval.generation: {scoring: [generate_parse], engine: vllm, thinking: "off"}` — **`"off"` 는 따옴표 필수**(YAML 1.1 safe_load 가 따옴표 없는 off 를 거짓으로 읽음 → 도구가 따옴표 안내 오류로 멈춤, 시험 `test_generation_leaves_as_spine_reads_them`). 묶음 하나 = run 하나(each_model 은 단계당 배선 하나) |
| 하네스 관문(모델마다) | eval `validity` | `model` · `likelihood`(render-3) · `generation`(render-7 결과 — 큰 벤치 = 감시 넷) | `validity: eval.validity`(지금 덩이 그대로 맞음 — 시험 `test_config_validity_block_fits_params`) | `row` 는 리터럴 자리가 없어 null(체크포인트 이름) |
| probe 둘(4B 기반·4B 지시) | eval `probe` | `model` · `watch`(반입 넷) · `dev`(`suite-tune-v0`·`suite-tune-pool-v0`) | `qc_seed: eval.final_qc.seed` | 엔진 hf(기본) · 감시 묶음과 같은 반입·같은 씨앗이어야 같은 문항 |

- 레시피 시험 후보(배선 회차): 감시 묶음 넷의 `watch` 원천 집합 = probe `watch` 원천 집합 · sft `alarm_results`·`alarm_reference` 의 묶음 = 감시 넷(sft.md §8.1 ① 「레시피 시험이 확인」) · 생성 채점 run 의 `thinking` 값이 문자열.

**⑧ 낡음**: 기존 eval 산출(evaluate·forms·formcheck 의 기준점·표지 37)은 `[compat]` 그대로(evaluate·forms·formcheck 경로와 그 산출 바이트 불변 — 이 회차는 evaluate 의 정체성 칸·렌더·채점을 건드리지 않음, `thinking` 검사기는 참/거짓만 막고 받는 값 그대로). `pmodel status --json` 전후 대조는 커밋 메시지.

**⑨ v1 에서 가져온 것 · 버린 것(D2-0054 — `dsm/pipeline/stages/s04_evalset/run.py` `_haerae_opts`·`_haerae_stem`·문항 단위 제외 직접 읽음)**: 가져옴 — HAE-RAE 반입 질문이 이미 완성 프롬프트(「### 선택지」 블록 + 「### 정답:」)라는 관찰(→ 질문 다듬기의 표지·검증 조건) · 자료 결함 문항을 숨기지 않고 사유를 남기는 문항 단위 제외(→ 장부 사유 셋). 버림 — 공식 query 를 그대로 프롬프트로 쓰기(v1 은 우도 층의 공식 프롬프트 유지가 목적이었으나 생성 채점 렌더는 보기를 다시 붙여 보기가 두 번 나옴) · 배터리마다 다른 답 표식(`[정답]:`·`### 정답:` — 우리는 모든 벤치가 render-7 의 `답:` 줄 하나).

**⑩ data-engineer 점검(2026-11-22 — 제품 코드 import 없이 반입에서 독립 재구성, 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/fwgen/de/`)**: 일곱 항목 모두 통과 — 수지·사유별 수·`selected` 일치, 묶음 문항 = probe 같은 벤치 − ws-1 사유(13·38·117·31), 문항 꼴 전수 일치(HAE-RAE 다듬은 질문에 「### 선택지」「### 정답」「(A)」 0), 평균 벤치에 법 문항 0, item_origin(MMLU-Pro 1,775 derived · 나머지 6,597 human), 음성 대조 21종 모두 잡힘. MMLU-Pro 층화 2,000 은 독립 재현하지 않고 probe 집합을 기준으로 삼음. 사람이 볼 것(보고만 — 도구 결함 아님): ① HAE-RAE 「### 참고:nan」 98 문항(6.9% — 참고 글이 빠진 원천 흔적, 같은 질문 글 반복 23종 62) — 추천 그대로 둠(경보 평균의 잡음, 문항은 풀 수 있음) ② MMLU-Pro 의 `answer_in_question` 31 가운데 19 는 정답이 한 글자(예 「P」)라 질문 속 부분 문자열로 걸림 — 타입 검사(item.answer_not_in_prompt)의 조건 그대로라 뺌 ③ measure `by_subset` 의 HAE-RAE 하위 이름이 parquet 파일 이름 꼴로 길게 나옴(반입 metadata.subset 그대로).

## 32. 배선 기록(A0-w — 2026-11-22, 4B 배선 계획 `docs/design/qwen3-4b-current-server.md` W2·W6 · §31 ⑥⑦ 받음 · 조율자 기록 D2-0638 · contract-designer)

> 레시피·config·이 절·types.toml 주석만 바꿨다 — 도구 코드·봉인 도구·진행 중 단계 불변. 2026 기출 내용 없음. 실행(`pmodel run`)·GPU·원격 호출 없음.

**① §31 ⑥ 처분(D2-0638 조율자 선택 그대로 — 이 절이 계약 문안)**
- (가) **구현대로 계약에 받음** — 명령 `watchsuite` · 입력 역할 `watch`(정확히 하나)·`qc`(재사용) · 산출 역할 `watch_suite`(타입 `eval_suite`) · 규칙 `ws-1` · 검사 이름 넷(`watchsuite.params_consistent`·`watchsuite.items_present`·`eval.watchsuite_recompute`·`eval.watchsuite_law_outside`) · measure `eval.watchsuite`. §31 ③④ 의 서술이 그대로 계약이다.
- (나) MMLU-Pro 문항 출처 = **`derived`**(§31 ④ (사) 그대로 — 주 표 첫 줄 「사람 저작만」(config `eval.main_table_first_row`)이 이 묶음을 사람 저작으로 오인하지 않음).
- (다) **생성 채점 묶음 통일** — A0 · 학습 지점 · sft 경보(`alarm_results`·`alarm_reference`) · 하네스 관문의 큰 벤치는 모두 이 명령의 네 묶음(`watch-suite-*`)으로 잰다. pbench `suite-general-v0` 은 이미 있는 기준점 **우도** 표(`baseline_general_*`)에만.
- (라) types.toml `eval_suite` 주석에 생산자 eval `watchsuite` 와 suite.json 선택 칸 `purpose`·`watch` 를 적음(필수 키·record·검사 이름 그대로 — 계약 판 올림 아님).
- (마) config **`eval.final_qc.seed: "fqc-v01"` 실키**(품질 확인 시트·probe·watchsuite 가 함께 읽는 씨앗 — 같은 MMLU-Pro 층화 2,000). `eval.final_qc` 의 나머지 잎(범위 이름·단위·판정 자리)은 주석 그대로(품질 확인 배선 회차 QCW). 생성 채점 잎 **`eval.generation: {scoring: [generate_parse], engine: vllm, thinking: "off"}`** 실키(`"off"` 따옴표 필수 — §31 ⑦).

**② 배선한 단계(recipes/police/recipe.yaml — 흐름 `research` uses 에도 넣음)**

| 단계 | 명령 | run(갈래) | 입력 | config 잎 | 산출 |
|---|---|---|---|---|---|
| `watch_suite` | `watchsuite` | `kmmlu_redux`·`kmmlu_pro`·`haerae`·`mmlu_pro`(원천 하나 = run 하나) | `watch` = `ingest/bench-<원천>-qa@approved` 하나 | `qc_seed: eval.final_qc.seed` | `watch-suite-{kmmlu-redux,kmmlu-pro,haerae,mmlu-pro}` |
| `a0_gen_tune` · `a0_gen_tune_pool` | `evaluate` | each_model `base_model.model_choice.instruct_candidates`(use baseline) | `suite` = `pbench/suite-tune-v0`·`suite-tune-pool-v0`@approved · `model` = `ckpt/model-ckpt@gate_passed`(갈래) | `scoring`·`engine`·`thinking` ← `eval.generation.*` · `position: bench.mcq_position` · `bootstrap_n: eval.bootstrap_n` | `a0-gen-tune.<갈래>` · `a0-gen-tune-pool.<갈래>` |
| `a0_gen_watch_{kmmlu_redux,kmmlu_pro,haerae,mmlu_pro}` | `evaluate` | 같은 목록 | `suite` = `eval/watch-suite-*@approved` · `model` | 같은 다섯 | `a0-gen-watch-*.<갈래>` |
| `a0_validity` | `validity` | 같은 목록 | `model` · `generation` = 같은 갈래의 `a0-gen-watch-*` 넷 @approved | `validity: eval.validity` · `bootstrap_n: eval.bootstrap_n` | `a0-validity.<갈래>` |
| `forgetting_probe` | `probe` | run `base` = each_model `base_model.primary`(use primary) · run `instruct` = each_model 지시 후보 목록 | `model` · `watch` = 반입 넷(watch_suite 와 같은 넷) · `dev` = `suite-tune-v0`·`suite-tune-pool-v0` | `qc_seed: eval.final_qc.seed` | `forgetting-probe.<갈래>` |

설계 범위 안의 결정(장부 기록 요청):
- (가) **묶음 하나 = 단계 하나**(A0 생성 채점 여섯) — each_model 은 단계 안에서 모델당 배선 하나(§16 기준점 선례). 감시 넷은 run 넷이 아니라 단계 넷이라 sft·관문이 묶음마다 결과 하나를 받는다.
- (나) **관문의 `likelihood`(render-3) 입력을 잇지 않음** → 검사 (c) 는 「재지 않음」(validity.py 가 이유를 남김). 주 표가 생성 채점 하나라(D2-0579 [1]) 지시 모델 행에 표로 낼 우도 결과가 없어 (c) 가 뺄 대상이 없다. 우도 결과가 필요해지면(예: 층 A 비교) render-3 단계를 더하고 `likelihood` 를 잇는다 — 그때 관문 run 이 새 열쇠.
- (다) **지시 모델 probe 는 후보 목록 셋**(4B·8B·14B) — 레시피는 짝 표 `instruct_pairs[primary]` 를 색인하지 못하고 `deploy_start` 는 사람 값(null)이며, 모델 이름을 레시피·새 키에 두지 않는다(config `model_choice` 주석 「바꾸는 자리는 이 블록·instruct_pairs·primary·deploy_start 뿐」). 이 서버에서 돌릴 것은 `qwen3-4b-base`·`qwen3-4b-instruct` 둘(계획 W6) — 8B·14B 지시 run 은 이전 뒤 그 크기의 C 갈래 때 `--run` 으로.
- (라) 감시 묶음 넷 모두 `qc_seed` 를 받음(층화 없는 원천도 — 같은 배선, suite.json `seed` 칸에 같은 값; §31 ⑤ 건조 실행과 같은 조건이라 같은 content_id 를 기대).
- (마) 하위 점수 표지(`forms`)·품질 확인 제외 목록(`qc`)은 잇지 않음 — 표지 확인·품질 확인 승인 뒤 새 판(@v<N>)과 함께(§20.1 ⑤ · §31 ③). 잇는 순간 그 run 이 새 열쇠다.

**③ 잇지 못한 것**
- **떼어 둔 몫 평가 묶음**(heldsuite — `held_suite` 타입): 레시피에 생산 단계가 없고(§21.7 config 주석 그대로) `evaluate` 의 `suite` 는 `eval_suite` 만 받는다(held_suite 는 is_a 가 아님 — 채점기·렌더는 §21 구현 대기). A0 에 넣으려면 heldsuite 배선 + evaluate 의 held_suite 채점 구현이 먼저(조율자 — 4B 최종 평가 묶음 질문 Q2-232 와 함께).
- **봉인 최종 묶음**(final_aux·final_heldout): 읽지 않음(D2-0428 — 열지는 Q2-232).

**④ 레시피 시험** `tools/eval/tests/test_eval_a0_wiring.py`(저장소 레시피·설정만 읽음): ① 감시 묶음의 반입 원천 집합 = probe run 마다의 `watch` 집합 ② A0 생성 채점의 감시 묶음 = watch_suite 산출 넷 전부, 관문 `generation` = 그 넷의 결과 ③ sft 의 `alarm_results`·`alarm_reference` 는 감시 넷 채점 결과만(지금은 sft 단계가 없어 빈 검사 — S5 가 단계를 더하면 걸림) ④ 생성 채점 run 의 `thinking` = 문자열 `"off"` · scoring·engine · evaluate 필수 두 칸 ⑤ probe·watchsuite 가 같은 씨앗 키(실키 문자열). 설정 나누기 시험(`test_p1_close_te.py`)의 선언 집합에 `eval.final_qc.seed`·`eval.generation` 을 더하고 읽는 잎을 `READ_NEW_KEYS` 에 적음.

**⑤ 실행 순서**(모두 `pmodel run` — 우회 실행 없음)
1. `pmodel run watch_suite`(CPU · 수 초~10초씩) → `pmodel decide` 로 네 묶음 승인.
2. 모델 반입(계획 W1 — 사람이 `base_model.fetch_enabled` 를 켜고 영수증 승인 → `model_import --run <갈래>` 자동 승격). 지금 반입 산출이 있는 모델 = 기반 `qwen3-8b-base`·`qwen3.5-9b-base`·`gemma-4-12b` 뿐(공식 지시 셋·4B 기반은 영수증 대기 ㉠ output/ckpt).
3. `pmodel run a0_gen_tune --run qwen3-4b-instruct`(GPU 한 장 — 다른 장에 `CUDA_VISIBLE_DEVICES=1 … --run qwen3-8b-instruct` 동시 가능) → 같은 꼴로 `a0_gen_tune_pool`·`a0_gen_watch_*` 넷 → 결과 승인(`pmodel decide`).
4. `pmodel run a0_validity --run <갈래>`(CPU) → 승인.
5. `pmodel run forgetting_probe --run qwen3-4b-base` · `--run qwen3-4b-instruct`(GPU — hf) → 승인(학습 단계는 판 고정 @v<N> 으로 받음).
- 표본 먼저(사람 지시 「파일럿 먼저」): 각 GPU 단계는 `--limit` 로 작은 표본을 먼저 돌려 시간·메모리를 본 뒤 전체.

**⑥ 낡음** ㉠: 새 단계만 더하고 기존 run 이 읽는 키·입력을 바꾸지 않음 — `pmodel status --json` 전후(`work/a0-wiring/status_{before,after}.json`) 기존 단계·run 417 항목 상태·이유 차이 0. 새 단계 9: `watch_suite` 실행 가능(run 넷), `a0_gen_tune`·`a0_gen_tune_pool`·`a0_validity`·`forgetting_probe` 는 「모델 반입 산출(@gate_passed) 없음」으로 막힘, `a0_gen_watch_*` 넷은 「감시 묶음 승인 없음」으로 막힘(모두 정상 — ⑤ 순서대로 풀림).

**⑦ 영향받는 도구**: 없음(코드 변경 없음). 뒤 배선 회차가 이 산출 이름을 씀 — S5(`alarm_reference` = `a0-gen-watch-*.<4B 지시>` · 학습 지점 경보 = 같은 감시 넷) · CP-w(`probe` = `forgetting-probe.<4B 기반>@v<N>`) · EV-w(학습 산출 평가 = 같은 여섯 묶음 · 같은 `eval.generation` 잎).

**⑧ 측정 전용 목록(2026-11-23 추가 — 사람 요청 「gemma-4-12b-it 도 함께 보여줘」·「qwen3.5 (instruction 모델)도 함께 측정해줘」 · contract-designer)**
- config `base_model.model_choice.measure_only`(지금 `gemma-4-12b-it`·`qwen3.5-9b`) — 같은 생성 채점으로 표에 함께 보이는 **측정 전용** 행. 모델 고르기 후보(`instruct_candidates` — D2-0587·D2-0593 그대로)·주 모델·짝 표·학습 갈래·`forgetting_probe` 에는 넣지 않음.
- 단계: `a0m_gen_tune`·`a0m_gen_tune_pool`·`a0m_gen_watch_{kmmlu_redux,kmmlu_pro,haerae,mmlu_pro}`·`a0m_validity` — ② 표의 A0 일곱과 **같은 배선·같은 config 잎·같은 산출 이름**(갈래 이름만 다름, 예 `a0-gen-tune.gemma-4-12b-it`). 반입은 `fetch_models`·`model_import` 의 run `meas`(같은 목록 — `baseline.matrix` 와 겹친 이름은 run 하나).
- 설계 범위 안의 결정(장부 기록 요청): (가) A0 단계에 run 을 더하지 않고 **단계를 따로** 둠 — 끝난 A0 단계에 끝나지 않은 run 이 생기지 않게(단계 상태 그대로) · 레시피 시험 `test_eval_a0_wiring` 의 「관문 run 하나」 전제 그대로. (나) 산출 이름을 A0 와 같게 둠 — 보고(verdict)가 한 이름 묶음에서 모든 지시 모델 행을 읽음. (다) 등록부 두 항목은 판 고정(이 기계 HF 캐시 refs/main ㉠ — config 주석) — 전에 끝난 run 이 없던 항목(Gemma 지시 = 「모델 미정」 막힘 · Qwen3.5 지시 = 어느 목록에도 없음).
- 엔진 위험(GPU 없이 코드·패키지로 확인 ㉠): Qwen3.5 지시 반입 산출 구조 `Qwen3_5ForCausalLM` 은 vLLM 0.28 고유 구현에 있음. Gemma 반입 산출 구조 `Gemma4UnifiedForCausalLM`(model_type `gemma4_unified_text` — 기반 반입 산출 ㉠)은 vLLM 0.28 고유 목록에 없고(있는 것은 합성 구조 `Gemma4UnifiedForConditionalGeneration`) transformers 5.19 대체 구현 경로(`is_backend_compatible` 참)로만 열림 — 실제로 열리는지·속도는 표본(`--limit`)으로 먼저 확인. 안 열리면 vllmgen 의 구조 처리(도구 코드)가 필요 — 조율자 몫.

## 33. 배선 기록(EV-w — 2026-11-22, 4B 배선 계획 `docs/design/qwen3-4b-current-server.md` §11 W12·W16 · sft.md §35 와 한 회차 · contract-designer)

> 레시피·이 절만 — 도구 코드·봉인 도구·진행 중 단계 불변. 2026 기출 내용 없음. 실행·GPU·원격 호출 없음.

**① 채점 꼴**
- **지시학습 산출**(sft `final`·`point` — 채팅 틀 선언 `from_tokenizer`): 생성 채점(render-7 · 생각 끔 · 탐욕 1회 · extract-2 · 분모 전체 — config `eval.generation` 세 잎, A0-w 와 같은 잎 · `model_native`).
- **사전학습 산출**(cpt `final`·`merged` — 채팅 틀 없음): 생성 채점을 받지 않는다(`render.fits_model` — genflow 가 거부, §27.2). **보기 문자 우도(render-1 — 층 A 표)** = evaluate 기본 채점(`scoring`·`engine` 을 싣지 않음 — `letter_likelihood`·hf). 조율자 지시의 「cpt 지점·merged 의 생성 채점」은 이 까닭으로 우도로 바꿈(§33 ④).
- **묶음** = A0-w 의 여섯 그대로: 개발 기출 둘(`suite-tune-v0`·`suite-tune-pool-v0` — 열린 개발 몫 804) + 망각 감시 넷(`watch-suite-*`). 봉인 최종 묶음은 읽지 않음(열지는 Q2-232 — 추천 (가) 열지 않음이면 이 여섯이 4B 「최종 평가」의 묶음).

**② 단계**(흐름 `research` uses 에 모두 · run = 모델 × 묶음, `--run <모델>_<묶음>` 으로 고름)

| 단계 | 명령 | 모델(입력 역할) | run 수 | 쓰임 |
|---|---|---|---|---|
| `ev_cpt_init` | evaluate(우도) | 4B 기반(`model`) | 6 | 사전학습 「0 지점」 |
| `ev_cpt_lr_probe` | evaluate(우도) | 학습률 탐침 셋 `final`(`model_native`) | 18 | 사람이 `cpt.training.lr_peak` 를 고름(D2-0563 ③) |
| `ev_cpt_floor` | evaluate(우도) | 바닥 탐침 셋 `merged` | 18 | 사람이 `cpt.decay_floor` 를 고름(D2-0563 ④) |
| `ev_cpt_pilot` | evaluate(우도) | 시범 전체 둘째 시드 · LoRA 시드 둘 `merged` | 18 | 시범 보고 |
| `ev_cpt_main` | evaluate(우도) | 본 CPT `merged` | 6 | B1 출발 모델 |
| `ev_cpt_validity` | validity(`likelihood` 넷) | 위 열하나 | 11 | 하네스 관문(기반 = 기준점 행 · 나머지 flag_trained) |
| `ev_c_seg1`~`3` | evaluate(생성) | C 조각 `point`(학습률 셋) | 12 × 3 | 다음 조각의 `alarm_results`(정식 멈춤 판정 — sft.md §8.1) |
| `ev_sft_short` | evaluate(생성) | 시범 짧은 지시학습 `final` 열(살아 있는 것 — 2×2 (1)(4) 첫 시드는 주석) | 60 | 시범 보고(W12 — 되새김 0 확정 규칙 · LoRA 비교 보고) |
| `ev_sft_c` | evaluate(생성) | C `final` 셋 | 18 | 사람이 C 학습률을 고름 · 배포 후보 고르기(B1 대 C) |
| `ev_sft_pilot5` | evaluate(생성) | 5% 파일럿 `final`(개발 기출 둘만) | 2 | 본 B1 의 `pilot_results` |
| `ev_sft_main` | evaluate(생성) | 본 B1 s1 `final`(s2·B0 는 Q2-233 주석) | 6 | 4B 최종 평가의 학습 행 |
| `ev_sft_validity` | validity(`generation` 넷) | 지시학습 `final` 열넷 | 14 | 하네스 관문(flag_trained 표시만) |

**③ 설계 범위 안의 결정**(장부 기록 요청)
- (가) **단계 = 학습 차례 하나, run = (모델 × 묶음)**: 학습 차례(탐침·바닥·시범·본)마다 사람 확인 지점이 달라 단계로 가르고, 묶음 여섯은 run 으로(정적 run — each_model 아님, 「묶음 하나 = 단계 하나」(§32 (가))는 each_model 의 단계당 배선 하나 제약 때문이었음).
- (나) **관문의 우도/생성 한쪽만**: 사전학습 행 = 우도 넷 · 지시학습 행 = 생성 넷((c) 「재지 않음」 — §32 (나) 와 같은 까닭). 학습한 행은 빼지 않고 `flag_trained`(§27.3).
- (다) **4B 기반 우도 행을 따로 둠**(`ev_cpt_init`): probe 의 eval 기준 점수와 같은 모델·같은 렌더지만 묶음(감시 넷의 품질 확인 거름)·분모가 evaluate 와 같아야 탐침·바닥 표의 「0 지점」이 같은 자.
- (라) ~~**C 지점 평가는 감시 넷만**(개발 기출은 C `final` 에서) — 정식 멈춤 기준이 일반 능력 2%p(D2-0579 [5])라 지점마다 개발 기출을 재지 않음.~~ 〔대체 — 사람 결정 D2-0867, 2026-12-01〕 **C 지점 평가 = 감시 넷 + 개발 기출 299**(같은 지점·같은 생성 채점 잎 — 지점 평가 단계마다 run `<lr>_tune`). 멈춤 판정 재료는 그대로 감시 넷만(sft `alarm_results`), 299 는 다음 조각이 「경찰 상승」으로 보고만(sft.md §8.1 ⑤). 조기 신호의 개발 기출(`domain_watch`)은 probe 가 학습 안에서 보고(그대로). 첫 실험 두 갈래(b0·loracpt)의 1바퀴 끝 저장점도 같은 다섯 묶음(단계 `ev_sft_point_gemma` — sft.md §42.22).

**④ 잇지 못한 것**
- **CPT 평가 지점(`points` — `checkpoint_series`)**: evaluate 의 모델 입력은 체크포인트 하나(`model`·`model_native`)라 지점 묶음을 받지 않음. 지점마다의 망각·개발 기출은 학습 중 probe 채점(cpt trace measure — cpt.md §15.8·§15.8a)이 이미 잼. 지점별 표가 꼭 필요하면 evaluate 에 지점 고르기(`point_tokens`)를 더하는 구현 회차(조율자 — 지금은 필요 없음 추천: 학습률·바닥 고르기는 `final`·`merged` 로 함).
- **사전학습 산출의 생성 채점**: 위 ① — 채팅 틀이 없는 모델은 답 줄을 낼 수 없음(하네스 관문 `inputs.render_fit` 와 같은 까닭).
- **학습 곡선 출발 자리**: sft.md §35 ④ — 지점 토큰이 정해진 뒤 단계(주석 초안)를 풀면 그 `final` 평가 run 을 `ev_sft_short` 에 더함.

**⑤ 낡음** ㉠: 새 단계만 더함 — `pmodel status --json` 전후(`work/s5-evw/status_{before,after}.json`) 기존 485 항목 상태·이유 차이 0. 새 평가 단계 14 모두 「막힘」(학습 산출 승인 없음 — `ev_cpt_init` 은 4B 기반 반입 없음). 막힘 표 = sft.md §35 ⑤.

**⑥ 영향받는 도구**: 없음(코드 변경 없음). A0-w 레시피 시험(`tools/eval/tests/test_eval_a0_wiring.py`)의 A0 단계 모으기를 each_model 단계로 좁힘(학습 산출 평가가 같은 감시 넷을 읽으므로 — 그쪽 대조는 `test_recipe_sft_evw_wiring.p_eval_cover`).

## 34. 외부 벤치 차단 목록 `trainblock` — 구현 준비 판(사람 결정 D2-0647 ⑦ — Q2-236 (가), 계약 문안 2026-11-23 — 구현 회차 TB1·TB2 대기)

> **근거**: D2-0647 ⑦(Q2-236 (가) — 외부 벤치 차단 목록을 먼저 구현해 본 학습 혼합의 「덧붙는 차단 목록」을 채우고, 생성 평가 봉인은 생성 평가 묶음을 실제로 쓰기로 할 때만 요구) · D2-0544 ⑤ · D2-0545 ①(학습 차단 확장 = eval 새 명령) · D2-0546(막는 것 = 문제 자체) · D2-0547·D2-0548(망각 감시 벤치는 반드시 포함) · D2-0448(생성 갈래 봉인 — 이 결정으로 조건이 좁혀짐) · D2-0572(벤치 반입). **계약 본문은 §21.2.3 이 정본**이고, 이 절은 ① 그 뒤 바뀐 사실 ② Q2-236 처분이 정한 것 ③ 구현 회차를 적는다(같은 뜻을 두 곳에 두지 않음 — 다르면 이 절이 이김). 수치 ㉠ = 이 회차가 승인 반입 산출 manifest 를 읽어 셈(2026-11-23).

### 34.1 그 뒤 바뀐 사실 — §21.2.3 의 어디가 낡았나

| §21.2.3 문안 | 지금 | 처분 |
|---|---|---|
| 소비 `gen_suites`(생성 평가 묶음 자리) | 생산 계약 연결(§21.2.7 (가))이 「`gen_suites` 를 두지 않고 `suites` 로 받음」으로 정함 | **`gen_suites` 역할을 만들지 않음**. 소비 = `bench_qa`(필수·여럿) · `suites`(held_suite, 선택·여럿) 둘. 21.2.3 ③⑥⑦⑩ 의 `gen_suites`·`by_gen_suite` 는 지움(본문 정리는 TB1 커밋에서 — 같은 파일) |
| 새 벤치는 반입 대기(HAE-RAE·HRM8K·MMLU-Pro·KITE) | 모두 반입·승인됨 ㉠(아래 34.2) | 그대로 `bench_qa` 에 |
| 생산 단계가 없어 혼합 넷이 막힘(qwen3-4b 배선 §9.4) | 혼합 넷(`sft_main`·`sft_instruct_start`·`blend_main`·`blend_pilot`)의 `blocklist_add` = `blocklist-gen-v01@approved` 하나 — 그 생산 단계(`holdout_v01_gen`)는 입력을 내는 단계가 없어 **영영 막힘** | 34.4 |
| `[compat] commands` 에 `forms`·`formcheck` 만(§20 ⑧) | 그 뒤 `watchsuite` 산출 넷(`watch-suite-{haerae, kmmlu-pro, kmmlu-redux, mmlu-pro}`)이 끝남 ㉠ `output/eval/` | 34.5 — 이 명령을 더하면 eval 소스 지문이 바뀌어 그 단계가 「낡음: 코드 판 변경」이 되므로 호환 선언이 필요 |

### 34.2 대상 벤치 — 정본은 sources.toml(값의 집 하나)

**`bench_qa` = sources.toml 의 평가 전용 행(권리 train = deny ∧ evaluate ≠ deny) 가운데 어댑터 `bench_items`(QA 산출이 있음) ∧ `sources.use` 로 켜진 원천의 반입 qa 산출** — 지금 열하나(㉠ 승인 판 · 기록 수 · 꼴):

| 벤치 | 기록 | 꼴 | 쓰는 곳(㉡) |
|---|---|---|---|
| KBL `bench-kbl-qa` | 3,383 | 객관식 | 최종 평가(법률) |
| KCL `bench-kcl-qa` | 452 | 객관식 283 · 지시만 169 | 최종 평가(법률) |
| KoBBQ `bench-kobbq-qa` | 78,848 | 객관식 | 망각 감시 |
| KoSimpleQA `bench-kosimpleqa-qa` | 1,938 | 단답 | 망각 감시 |
| KMMLU-Redux `bench-kmmlu-redux-qa` | 2,587 | 객관식 | 망각 감시 · 학습 중 망각 문항(probe) · 감시 생성 채점 묶음 |
| KMMLU-Pro `bench-kmmlu-pro-qa` | 2,822 | 객관식 | 최종 평가(법률 하위) · 망각 감시 · 감시 묶음 |
| IFEval-Ko `bench-koifeval-qa` | 342 | 지시만 | 망각 감시(형식) |
| HAE-RAE `bench-haerae-qa` | 2,202 | 객관식 1,530 · 단답 672 | 망각 감시 · 감시 묶음 |
| HRM8K `bench-hrm8k-qa` | 6,583 | 단답(수) | 망각 감시 |
| MMLU-Pro `bench-mmlu-pro-qa` | 12,102 | 객관식 | 망각 감시(층화 2,000 — 차단은 반입 전부) · 감시 묶음 |
| KITE `bench-kite-qa` | 100 | 지시만 | 망각 감시(형식) |

합 111,359 기록. **넣지 않는 것**: 기출 둘(`polqa_v1`·`polqa_v1_heldout`)은 이미 차단 목록 v0.1(`blocklist-v01`)의 외부 입력이고, 그 목록은 혼합 넷이 `blocklist` 로 반드시 받는다 — 새 단계가 2026 시행분 반입 기록을 다시 읽을 까닭이 없다. 경찰백서는 평가 전용 행이지만 QA 산출이 없다(어댑터 `police_pdf`). 신뢰성 벤치(`aihub_trustbench`)는 sources.toml 권리가 train 허용이라 이 판정 밖이고(평가 전용은 config `qa.trustbench_exception` 이 정함) 최종 평가·감시 목록에 없다. 아직 반입 전인 SNU Ko-IFEval(D2-0572 — 로그인 동의)은 반입 행이 생기는 순간 아래 폐포 시험이 실패해 더하게 한다.

### 34.3 대조 단위 — 문제 자체(D2-0546)

§21.2.3 ①②④ 그대로: 질문 열쇠 `question` = sha256(norm-1(질문 글)) · 질문 + 정답 열쇠 `question_answer` · 질문 글 읽기(질문 칸 → 지시문 칸) · 한 원천 안에서 정답이 다른 기록 둘 이상에 나오는 흔한 줄기는 질문 열쇠를 짓지 않음(KoBBQ 기록 78,848 에 고유 질문 518 ㉡ 감사 S10) · 정답 없는 꼴(지시만)은 질문 열쇠만. **정확 일치만**이고 외부 사람 저작 벤치에는 근접 대조를 하지 않는다(§21.2.7 한계 — 바꿔 쓴 같은 문제는 못 잡음). 원천의 문서(지문)는 막지 않는다(원천 지식은 오염 아님 — D2-0546). 집행은 혼합이 학습 기록마다 규칙 `bm-1`(mix §26.2 — 사용자 발화마다, 구현 끝 ㉠ `tools/mix/src/pmodel_mix/blockmat.py`)로 한다.

### 34.4 생성 평가 봉인 입력이 영영 막힌 문제의 처리(Q2-236 (가))

1. **본 학습 혼합 넷의 `blocklist_add` = `["art://eval/blocklist-ext-v01@approved"]`**(배선 회차 TB-w — 지금 레시피는 고치지 않음). `blocklist-gen-v01` 은 뺀다. mix 는 `blocklist_add` 를 「하나 이상 · 파생 층만」으로만 검사하고 생산자를 가리지 않아(㉠ `sftmix.py`·`checks.py` — 생성 갈래 이름을 요구하는 검사 없음) **mix 코드는 바뀌지 않는다**.
2. **D2-0448 의 조건을 좁힘**: 「생성 갈래 봉인은 본 학습 혼합 전 필수」 → **「생성 평가 묶음을 실제로 쓰기로 할 때만 필수」**. 이것을 문장이 아니라 **레시피 폐포 시험**으로 지킨다(TB2 — test-engineer): ① 레시피에 생성 갈래 봉인 단계(`holdout_v01_gen`)의 입력 `gen_items` 를 내는 생산 단계가 있으면(= 자리표시 `art://qagen/bench-gen-reviewed` 가 실제 출력 이름이 되면) 본 학습 혼합 넷의 `blocklist_add` 에 `blocklist-gen-v01` 이 있어야 함 ② 생성 평가 묶음(eval `gensuite` 출력 — `docs/design/geneval-production.md`)이 레시피에 배선되면 그 출력 전부 ⊆ `eval_trainblock` 의 `suites`(§21.2.3 ⑩) 이고 혼합 넷의 `blocklist_add` 에 근접 대조 산출(`blocklist-near-v01` — §21.2.7)이 있어야 함. 지금은 둘 다 없어 시험은 「해당 없음」으로 통과.
3. `holdout_v01_gen` 단계는 레시피에 그대로 둔다(「입력 없음 — 막힘이 정상」 주석 그대로). 하류가 그것을 받지 않으므로 그 막힘이 학습을 멈추지 않는다. 지우지 않는 까닭: 생성 평가를 쓰기로 하면 그대로 다시 이어 쓰는 자리이고, 봉인 도구 pbench 선언은 고치지 않는다.
4. 생성 도구·trainset 의 차단 입력(`blocklist-v01@v2`)은 그대로(바꾸면 진행 중 단계가 낡음 — §21.2.2) — 그 산출이 외부 벤치 질문을 다시 내도 혼합이 뺀다.

### 34.5 판 · 호환 · 낡음

- eval `commands` += `trainblock`, **`contract_version` 은 1 그대로**(새 명령만 — `heldsuite`·`watchsuite` 선례; 판을 올리면 기준점 run 들의 실행 열쇠가 바뀜). `[[consumes]]` 둘(`bench_qa` qa_jsonl 여럿 필수 · `suites` held_suite 여럿 선택 — 둘 다 `commands = ["trainblock"]`) · `[[produces]]` 역할 `blocklist`(타입 blocklist, parents 모두 `carries_rights = false`).
- **`[compat] commands` 에 끝난 run 이 있는 eval 명령을 모두 더함** — 지금 `watchsuite`(산출 넷) · 구현 시점에 `validity`·`probe`(A0 — 4B 반입 뒤 돌 수 있음)가 끝나 있으면 그것도. 조건(§20 ⑧ 과 같음): 그 명령들의 산출이 고치기 전 코드와 **바이트 같음**을 골든 시험으로 보임(`tools/eval/tests/` — 고치기 전 코드에서 잰 골든). 못 보이면 그 명령은 넣지 않고 그 단계가 낡는 것을 조율자에게 보고. 구현 회차가 커밋 전후 `pmodel status --json` 단계별 대조로 **기존 단계 낡음 0** 을 증명.
- **types.toml**: `blocklist` 타입은 그대로(생산자 하나 더 — 머리 주석에 eval `trainblock` 추가만, 시험 오라클 영향 없음). 새 검사 이름(`eval.trainblock_covers`·`eval.trainblock_source_nonzero`·`eval.trainblock_ids_empty`·`eval.no_eval_text`)은 도구 postcheck 이름(eval 접두 — 타입 checks 가 아님).

**구현 기록 — 회차 EV-compat(2026-11-30, 감사 SM1 · D2-0833, tool-builder eval)**: 이 절의 규칙대로 `[compat] commands` 에 `probe` 를 더함(`compatible_from = 1` 그대로 — 끝난 probe run 은 모두 계약 판 1). 까닭: EV-fix(d8237f0)는 `checks.results_problems` 의 줄 수 수지만 고쳤고 probe 경로(`cli` → `probeflow`, 종료 검사는 `checks.postcheck` 가 역할 `probe` 를 `probeflow.postcheck` 로 넘김)는 그 함수를 부르지 않지만, eval 소스 지문이 바뀌어 끝난 run 이 낡음이 됨. 근거 ㉠: (가) 끝난 run 의 실행 기록 소스 지문 — `forgetting_probe_gemma` base·it = `sha256:736fd294…` = EV-fix 직전 커밋(a3b4b75^1 = f8032d0)의 eval 소스 지문, `forgetting_probe` qwen 둘 = `sha256:5ab2c8c3…` = 912c31a 의 지문. (나) 골든 `tests/test_eval_probe_compat.py` — `probe_support.probe_chain`(합성 감시 넷 · 보기 수 4·5·6 혼합 · 개발 묶음 둘, 가짜 엔진 CPU, 기반 render-1 과 채팅 틀 선언 render-3 두 run)의 content_id + 내용 파일·measure `eval.probe` 지문을 f8032d0·912c31a·지금 코드에서 잼 — 셋 모두 같음, f8032d0 두 번 같음, `probeflow` 한 글자를 바꾼 사본은 두 run 모두 다름(음성 대조). (다) 실제 산출 두 폴더의 파일 해시 = manifest `files[]`(읽기만). 상태 전후(`pmodel status --stage`) — `forgetting_probe_gemma` base: 「낡음: 코드 판 변경」 → 「끝남(호환)」. it: 낡음 그대로 — 입력 `model`(gemma-4-12b-it 승격 체크포인트)과 params 가 실행 때와 달라 원래 「상류 판 변경」 낡음이고, spine 이 이유를 `source_digest` 부터 적어 화면에는 「코드 판 변경」으로 보임(이 회차와 무관 — 다시 돌릴지는 조율자 몫). 곁효과: `forgetting_probe` qwen3-4b-base·instruct 도 「낡음: 코드 판 변경」 → 「끝남(호환)」(912c31a 골든이 같아 맞는 동작). probe 산출을 바꾸는 회차는 `probe` 를 commands 에서 빼야 함(tool.toml 주석).

### 34.6 구현 회차와 어림

| 회차 | 맡음 | 내용 | 어림 |
|---|---|---|---|
| **TB1** | tool-builder eval | `trainblock`(§21.2.3 ①~⑧ — `gen_suites` 없음) · norm-1 기계 사본(pbench·mix 사본과 같은 결과 — 시험) · measure `eval.trainblock` · 오류 셋 · `[compat]` 골든 · 실데이터 건조 실행(열하나 전수 — 그림자 출력 루트, 원천별 열쇠 수·흔한 질문 줄임 수를 보고) · status 전후 대조 · §21.2.3 본문의 `gen_suites` 정리 | 1 실작업일 |
| **TB2** | test-engineer | 수용 시험 EV-30~EV-35 의 `trainblock` 몫(§21.11) · **폐포 시험 둘**(34.2 의 벤치 목록 ⊆ `bench_qa` · 34.4 ② 의 생성 갈래 조건) · 음성 대조(벤치 행 하나를 run 에서 빼면 실패) | 0.5 실작업일 |
| **TB-w** | contract-designer | 레시피 단계 `eval_trainblock`(run 하나, 출력 `blocklist-ext-v01`, `bench_qa` 열하나, `suites` 없음) · 혼합 넷 `blocklist_add` 교체 · 흐름 uses · 레시피 시험 · status 전후 대조 | 0.3 실작업일 |

합 약 2 실작업일. **실행 비용**: CPU 만 · 기록 11.1만의 정규화·해시 — 수 분. 표본 먼저: `pmodel run eval_trainblock --limit 1000` → 원천별 열쇠 수 보고 → 전체 → 승인 → 혼합 표본. **영향받는 도구**: eval(TB1 — 코드) · mix(없음 — 받는 쪽 검사·bm-1 은 판 8 에 이미 구현) · pbench(없음 — 봉인 도구, 선언 불변) · trainset·sftgen·qagen(없음).

### 34.7 사람에게 물을 것

없음 — 대상(평가 전용 벤치 전부 — D2-0544 ⑤·D2-0548)·대조 단위(문제 자체 — D2-0546)·생산 도구(eval — D2-0545 ①)·생성 갈래 처리(D2-0647 ⑦)가 모두 결정돼 있다. 벤치를 새로 들이면 폐포 시험이 run 목록에 더하게 하고, 섞은 뒤 더 들이면 `trainblock` 새 판 → 혼합 다시(그때의 낡음은 맞는 동작 — §21.2.6).

## 35. 구현 기록(외부 벤치 차단 목록 회차 TB1 — 2026-11-23, §21.2.3 ①~⑧ · §34 · 사람 결정 D2-0545 ① · D2-0546 · D2-0647 ⑦ · tool-builder eval)

**① 만든 것**(`tools/eval/src/pmodel_eval/`): `trainblock.py`(순수 — 규칙 `tb-1`: 질문·정답 글 읽기, 흔한 질문 규칙, 열쇠, 합치기, 종료 검사용 따로 적은 다시 셈 `recount`) · `tbflow.py`(명령 `trainblock` — 시작 전 검사·산출·종료 검사·blocklist 타입 검사) · `blocknorm.py`(pbench `norm.py` 의 **바이트 사본** — `norm-1`, 시험이 pbench 파일과 바이트·mix `norm.keys` 와 결과를 대조). 시험 `tests/test_eval_trainblock.py`·`tests/tb_support.py`(지어낸 글만).

**② 명령 `trainblock`** — §21.2.3 표 그대로(§34.1 처분대로 `gen_suites` 없음):
- 입력: `bench_qa`(qa_jsonl **하나 이상** — 반입마다 원천 하나, 같은 원천 두 번 없음) · `suites`(held_suite 여럿 — 선택). 파라미터: `limit`(표본 — 반입마다 기록 id 순 앞 N, 묶음마다 문항 id 순 앞 N; 흔한 질문 판정도 그 표본 안에서).
- 산출 `blocklist`(타입 blocklist — 생산자 하나 더): `blocklist.json{norm_version: norm-1, key_rule(pbench 와 같은 글), layers{ids: 0, derived: n}, inputs[{role, content_id}]}` · `derived/shard_*.jsonl.zst{key, kind, item_id}`(key 오름차순, 샤드 5만 줄) · **id 층 샤드 0 개**. 권리 = 모두 허용(열쇠 해시뿐 — parents 는 기록만, `carries_rights = false`). 이름 기본값 `blocklist-ext`(레시피 출력 `blocklist-ext-v01`).
- 시작 전 검사: `params.outdated` · `params.schema` · `trainblock.params_consistent`(받는 칸 `bench_qa`·`suites`·`limit` · bench_qa ≥ 1) · `inputs.manifest` · `inputs.not_sample` · `inputs.bench_eval_only` · `rights.evaluate_allowed` · `inputs.one_source_each`(반입마다 원천 하나·원천 두 번 없음·묶음 과제 두 번 없음) · `inputs.suites_one_registry` · `trainblock.keys_present`(원천·묶음마다 열쇠 > 0 이고 질문이 빈 비제외 기록 0 → 아니면 `trainblock_source_empty`, 전체 0 → `trainblock_empty`) · `upstream.revoked` · `output.dir_writable` · `output.by_key`.
- 종료 검사(통과해야 manifest): blocklist 타입 checks ∪ requires(`layout.blocklist_shards`·`jsonl.parse_utf8`·`entry.required_fields`·`entry.order_by_key`·`blocklist.header`·`blocklist.norm_declared` — eval 안에 따로 구현, 시험이 mix `typechecks.blocklist_problems` 로도 같은 산출을 통과시킴) · `eval.trainblock_covers`(입력을 다시 읽어 `build` 를 부르지 않는 `recount` 로 지은 {열쇠: (kind, item_id)} = 파생 층, 머리·measure 도 다시 셈) · `eval.trainblock_source_nonzero` · `eval.trainblock_ids_empty` · `eval.no_eval_text`(머리·measure·파생 층의 어느 값 문자열도 입력의 질문·지시·정답·보기 글과 같지 않음 — 도구 낱말 `question` 등은 뺌) · `artifact.*`.

**③ 실데이터 건조 실행 ㉠**(그림자 출력 루트 — 입력은 승인 반입 11종 심볼릭 링크, 진짜 `output/` 에 쓰지 않음; CPU 약 42초·최대 메모리 1.2 GB; 두 번 돌려 같은 content_id `c25258baee3f`, 쓰는 중 SIGKILL 뒤 다시 돌려도 같음):

| 원천 | 기록 | 질문 열쇠 | 질문+정답 열쇠 | 흔한 질문(줄인 질문 열쇠) | 정답 없음 | 질문 글 출처 |
|---|---|---|---|---|---|---|
| KBL | 3,383 | 2,607 | 3,095 | 139 | 0 | 질문 칸 |
| KCL | 452 | 444 | 283 | 4 | 169 | 질문 칸 |
| KoBBQ | 78,848 | **0** | 4,919 | **518**(고유 질문 전부) | 0 | 질문 칸 |
| KoSimpleQA | 1,938 | 989 | 1,011 | 11 | 0 | 질문 칸 |
| KMMLU-Redux | 2,587 | 2,585 | 2,587 | 1 | 0 | 질문 칸 |
| KMMLU-Pro | 2,822 | 2,804 | 2,822 | 8 | 0 | 질문 칸 |
| IFEval-Ko | 342 | 342 | 0 | 0 | 342 | 지시문 칸 |
| HAE-RAE | 2,202 | 2,202 | 2,202 | 0 | 0 | 질문 칸 |
| HRM8K | 6,583 | 6,580 | 6,582 | 1 | 0 | 질문 칸 |
| MMLU-Pro | 12,102 | 11,591 | 11,802 | 90 | 0 | 질문 칸 |
| KITE | 100 | 100 | 0 | 0 | 100 | 지시문 칸 |

합 111,359 기록 → 파생 층 **64,711 줄**(질문 29,841 · 질문+정답 34,870), 원천별 열쇠 합 65,547 중 836 은 원천 사이에 겹친 열쇠, 되풀이 수 77,557. 질문이 빈 기록 0, 제외 표시 기록 0. 독립 자: 승인 차단 목록 v0.1(pbench 가 지은 것) 파생 층과 겹치는 열쇠 5,146 이 모두 KMMLU-Redux(v0.1 의 외부 입력) — 같은 벤치를 두 도구가 같은 열쇠로 지음(나머지 26 은 pbench 가 외부 문항 거름에서 뺀 문항·흔한 질문 1). 원천별 질문 글 길이 사분위는 measure 에(판정 없음).

**④ 계약 문안과 다른 곳·더한 곳**(구현 회차 보고 — 계약 문안 갱신은 contract-designer 몫, tool.toml 머리 주석 TB1 ①~⑤ 와 같음):
- (가) **입력 역할 `bench_qa` 를 qcsheet 와 같은 역할 하나로**: spine 은 역할 이름으로 [[consumes]] 하나를 찾으므로(레시피 해석 `roles = {역할: 선언}`) 같은 이름을 둘 선언할 수 없음 → 기존 `bench_qa`(qcsheet — 하나)를 `many = true`·`commands = ["qcsheet", "trainblock"]` 로 바꿈. qcsheet bench 는 시작 전 검사 `inputs.scope_roles` 로 정확히 하나, 파라미터는 참조 하나도 한 원소 목록으로 받음. qcsheet 산출은 아직 없고 레시피 run 도 없어 낡을 것 없음 — 단 §24 의 레시피 문안(`bench_qa: bench-<벤치>-qa@v<N>`)은 배선 때 목록 꼴(`[bench-<벤치>-qa@v<N>]`)이어야 함.
- (나) 새 시작 전 검사 이름 `trainblock.params_consistent`·`trainblock.keys_present`(계약 오류 `trainblock_source_empty`·`trainblock_empty` 를 시작 전에 냄 — 종료 검사 `eval.trainblock_source_nonzero` 가 같은 조건을 다시 봄).
- (다) measure `eval.trainblock` 에 `rule`·`norm_version`·`by_kind`·`by_suite.<과제>.no_question` 을 더함. `question_chars_quartiles` = [25%, 50%, 75%, 최대](가까운 순위 정수, 질문이 없으면 null).
- (라) 설계 범위 안의 결정: 정규화 뒤 빈 질문 글은 질문 없음으로 셈(빈 글의 열쇠 sha256("") 은 문장 부호·공백뿐인 학습 발화를 모두 막음) · 정답 글이 비면 보기 꼴의 `options[choice_index].text` · 묶음의 같은 문항 id 여러 줄(줄 과제마다)은 한 번 · 묶음 과제가 둘 이상 같으면 거부.
- (마) `[compat] commands` += `watchsuite`(§34.5) — 골든 = 이 회차 전 코드(bc61187)로 `tb_support.watch_chain` 을 돌려 잰 content_id + 내용 파일·measure `eval.watchsuite` 지문(`measures.json` 의 걸린 시간·메모리 칸은 뺌 — content_id 에도 들지 않음). probe·validity·heldsuite·qcsheet·qcapply 는 끝난 산출이 없어 넣지 않음.

**⑤ 낡음 0 증명**: 커밋 전(bc61187 그대로)·후(이 회차 eval 사본) 트리에서 같은 그림자 출력 루트로 `pmodel status --json` 단계 190 을 대조 — 「끝남」 62·「낡음」 35 가 **같은 단계 이름 집합**(차이 0). 감시 묶음 `watch_suite`·기준점 `baseline_*` 여덟·표지 둘은 모두 「끝남」 그대로. 다른 22 단계의 상태 차이(모델 받기 「건너뜀」·`a0_gen_*` 「막힘 → 실행 가능」)는 두 스냅숏 사이에 다른 세션이 모델 반입·관문을 진행해 장부가 바뀐 것(이유 글이 모델 승격·설정 값 — eval 코드와 무관). 음성 대조: 호환 선언에서 watchsuite 를 뺀 사본 → 다른 단계는 그대로이고 `watch_suite` 만 「끝남 → 낡음: 코드 판 변경」(되돌린 작업 사본은 「끝남」 — 선언이 실제로 막고 있음).

**⑥ 시험**(`tests/test_eval_trainblock.py` — 구현자 최소 자기 시험, CPU 약 7초): 정규화 사본(pbench 바이트·mix 결과 — NFC·전각·결합 문자·ß·문장 부호 경계 11 글 × 11) · 손 셈 열쇠 10 줄(흔한 줄기·되풀이·지시문 칸·정답 폴백·묶음 두 줄) · mix `blocklist_problems` 가 산출을 받음 · 두 출력 루트 같은 content_id · 죽은 실행 흔적 뒤 같은 content_id · 표본 · 음성 대조(학습 원천 반입 → `inputs.bench_eval_only` 거부·산출 없음, 질문 빈 비제외 기록 → `trainblock_source_empty`, 보존 목록 갈림 · 같은 원천 둘 · bench_qa 0 → 거부, 파생 층 한 줄 지운 사본 → `eval.trainblock_covers`, 문항 글을 measure 에 심은 사본 → `eval.no_eval_text`) · 순수 규칙 단위(대화 꼴 첫 사용자 발화·빈 정규화 글·recount = build) · `suites` 가 evaluate 정체성 밖·evaluate 가 거부 · **수용**: mix 합성 혼합(sft)에 벤치 문항과 같은 글의 학습 기록을 넣고 이 산출을 `blocklist_add` 로 주면 그 기록이 「add」로 빠지고(빠진 수 +1), 빼고 돌리면 남음 · 감시 묶음 호환 골든. eval 도구 시험 전체 305 통과(GPU·네트워크 표시 6 제외 — 첫 회에 test_eval_te EV-05 가짜 엔진 재현이 한 번 갈렸으나 단독·파일·전체 재실행 모두 통과, 건조 실행과 동시에 돈 부하 탓으로 봄) · 계약 시험 1,369 통과·1 실패(`test_recipe_rw_mix_wiring::test_respgen_params_validate` — 기준 트리 bc61187 에서도 같은 실패, 이 회차와 무관).

**⑦ v1 에서 가져온 것 · 버린 것**(D2-0054): 가져온 것 — `dsm/pipeline/dsm_core/blocklist.py` 머리말의 교훈 「쓰는 쪽과 읽는 쪽의 정규화가 한 글자 갈리면 차단이 조용히 0」→ 정규화를 사본이 아니라 **바이트 사본**으로 두고 세 사본(eval·pbench·mix) 대조 시험, 판 이름 `norm-1` 을 머리에 적어 소비자가 모르는 판을 거부. 버린 것 — v1 의 n-그램 슁글·짧은 글 항목(근접 대조는 외부 사람 저작 벤치에 하지 않음 — §21.2.7 한계), v1 차단 색인 파일 꼴(v2 blocklist 타입).

**⑧ 배선(TB-w)에 넘길 것**: 레시피 단계 `eval_trainblock`(run 하나 — `bench_qa` = 34.2 의 열하나 `@v<N>` 목록, `suites` 없음, 출력 `blocklist: blocklist-ext-v01`) · 혼합 넷 `blocklist_add = ["art://eval/blocklist-ext-v01@approved"]` · 흐름 uses · 폐포 시험 둘(TB2) · §24 qcsheet bench 레시피 문안의 `bench_qa` 목록 꼴(④ (가)). 설정 키 필요 없음(파라미터는 `limit` 뿐).

**⑨ 남은 것 · 알릴 것**: data-engineer 독립 검증(2026-11-23, 스크립트 `tmp/tb1/de/` — 구현 코드를 쓰지 않고 다시 지음): 열쇠 64,711·kind·item_id 완전 일치, 원천별 셈 11 일치, 합치기 전 142,268 − 64,711 = 되풀이 77,557, dry·dry2 바이트 같음, 산출에 문항 글 0, v0.1 겹침 KMMLU-Redux 5,146(나머지 13 문항은 pbench 가 뺀 수식 문항). 벤치 기록 111,359 를 학습 꼴(사용자 = 질문 글, 도우미 = 정답 글)로 만들면 mix bm-1 이 **100%** 막음. 알릴 것: (가) **정확 일치의 한계가 큼** — 보기 목록을 사용자 발화에 붙인 객관식 학습 꼴로 만들면 보기 있는 기록 101,555(전체의 91%)에서 적중 0, KoBBQ 78,848 전부·KBL 288 은 지문(doc_ref)+발문 꼴이라 학습 기록에 지문이 함께 들면 안 걸림, HAE-RAE 1,530 은 원천 질의 틀째. 계약의 고정 한계 문구(§21.2.7·mix bm-1 ④)와 같은 현상 — 근접·부분 일치 대조를 더할지는 사람 결정 몫(계약 질문) (나) KoSimpleQA 1,938 = 원본 1,000 + 갱신판 938(같은 질문 두 번 — 정답 표기만 다른 11 쌍은 흔한 질문으로 질문 열쇠가 빠짐 — 계약 문안대로, 과소 차단 쪽) (다) 정규화 뒤 8자 이하 질문 열쇠 16(「무엇입니까?」 등 — 사용자 발화가 그것 하나뿐인 학습 기록만 막으므로 위험 낮음) (라) 이 건조 실행은 `suites` 없이(레시피 TB-w 와 같은 꼴) — 묶음 길·`inputs.suites_one_registry` 는 합성 시험만.

**⑩ 배선 기록(TB-w — 2026-11-23, 사람 결정 D2-0660 ① · contract-designer)**: 레시피 단계 `eval_trainblock`(run `ext` 하나 — `bench_qa` = 34.2 의 열하나, 2026-11-23 승인 판 고정 `@v<N>`(KBL·KCL·KoBBQ·KoSimpleQA·KMMLU 둘·IFEval-Ko = v3, HAE-RAE·HRM8K·MMLU-Pro·KITE = v2), `suites` 없음, 출력 `blocklist: blocklist-ext-v01`) · 흐름 research uses · 혼합 넷의 `blocklist_add` = `["art://eval/blocklist-ext-v01@approved"]`(34.4 ① 대로 `blocklist-gen-v01` 은 뺌 — 남기면 그 생산 단계가 영영 막혀 혼합도 막힘) · sft 두 단계의 `bench_qa`(같은 열하나·같은 판)·`bench_text`(지문 참조가 있는 반입 둘 `bench-kbl-text@v3`·`bench-kobbq-text@v3` — mix.md §35.5 ②) · §24 qcsheet 문안의 `bench_qa` 를 목록 꼴로(레시피 run 은 아직 없음). 폐포 시험 = `packages/pmodel-testing/tests/test_recipe_tbw_wiring.py`(34.2 벤치 목록 ⊆ 두 입력 · 혼합 넷의 차단 목록 · 34.4 ② 생성 갈래 조건 · 음성 대조 — TB2 의 폐포 몫). 실행 순서: `pmodel run eval_trainblock --limit 1000` → `pmodel run eval_trainblock` → 승인 → `pmodel run blend_main --limit 1000` → 전체 → 승인 → `blend_pilot`(D2-0660 ①).

## 36. 구현 기록(vLLM 생성 작업 프로세스의 체크포인트 경로·주고받기 통로 — 2026-11-23, 장부 D2-0650 ③ · tool-builder)

respgen 첫 GPU 실행(`pmodel run respgen_law`)이 `JSONDecodeError` 로 멈춘 결함이 생성 채점 render-7 의 `engines/vllmgen.py` 에도 같은 꼴로 있어 함께 고침(도구끼리 import 하지 않아 사본). 원인·규칙·CPU 확인의 자세한 글은 `docs/tools/respgen.md` §19 — 요약:
- 원인 둘 ㉠: (가) 반입 체크포인트의 `tokenizer/` 에 config.json 이 없는데 vLLM 0.28 은 토크나이저 경로에서도 `get_config` 를 부름 (나) vLLM 기록기의 기본 출력이 표준 출력이라 JSON 줄 통로에 섞여 부르는 쪽이 죽음(실제 사망 원인).
- 고침: `build_ckpt_view` — `model/`·`tokenizer/` 를 심볼릭 링크로 모은 임시 폴더 하나를 토크나이저·vLLM `model`·`tokenizer` 로(원본 불변; 모델 몫은 `model/` 에서만·바이트가 다른 겹침은 오류, 나머지 겹침은 `tokenizer/` 가 이김, `model/` 에만 있는 토크나이저 계열·채팅 틀은 뺌) · `_protocol_stream` — fd 1 을 표준 오류로 돌리고 사본을 통로로 · 부르는 쪽은 JSON 아닌 줄을 받으면 그 줄을 담은 오류 글(사용자에게 보이는 글).
- 두 파일의 규칙 부분은 글자 같음 — 시험 `tests/test_vllmgen_ckpt_view.py::test_same_rules_as_respgen` 이 대조.
- CPU 확인 ㉠(`envs/infer-vllm`, 진짜 4B 체크포인트 읽기만): 보기 폴더 `AutoConfig`·vLLM `get_config` = qwen3, 원래 경로 대 보기의 채팅 틀 렌더·토큰 id 같음, 고치기 전 경로는 `ValueError`.
- 시험 `tests/test_vllmgen_ckpt_view.py`(13 — respgen 시험을 옮긴 12 + 사본 대조 1).
- 판·호환: 판 이름·파라미터·산출 꼴 변화 없음. 소스 지문은 바뀌나 끝난 run 이 있는 명령은 이미 `[compat] commands`(evaluate·forms·formcheck·watchsuite) 안 — 이 회차가 바꾼 곳은 생성 갈래의 vLLM 작업 프로세스뿐이라 그 명령들의 산출 바이트에 닿지 않고, 호환 시험 EV-20(test_eval_forms)·test_eval_held_compat·test_eval_trainblock 통과 ㉠. `pmodel status --json` 전후 대조: 단계 190 의 상태가 모두 같음(끝남 60·막힘 52·낡음 37·준비 25·꺼짐 10·결정 대기 5·승인 대기 1 — 낡음 37 은 고치기 전부터 있던 것), 차이는 설정 파일·작업 폴더 경로 글자뿐 ㉠(기준 = git archive HEAD 사본, 후 = 같은 사본 + 이 회차 파일 넷, 같은 진짜 출력 루트를 읽기만).

### 36.1 이어 막힘 고침 — FlashInfer 표본기의 실행 중 빌드가 ninja 를 못 찾음(2026-11-23 · tool-builder)

`pmodel run a0_gen_tune --run qwen3-4b-instruct --limit 100` 과 respgen 이 같은 꼴로 `Engine core initialization failed`(조율자 알림 ㉢, respgen 로그는 직접 읽음 ㉠) — 원인·근거의 자세한 글은 `docs/tools/respgen.md` §19.1. 요약:
- 원인 ㉠: vLLM 기동 예열이 FlashInfer top-k/top-p 표본기를 실행 중 JIT 빌드하려다 `ninja` 를 못 찾음 — 작업 프로세스가 `envs/infer-vllm/bin/python` 으로만 떠서 PATH 에 그 bin 이 없음.
- 고침(`engines/vllmgen.py`, respgen 과 글자 같음): `worker_env` — PATH 맨 앞에 인터프리터 bin(가상환경 켜기와 같은 효과) · `ENGINE_ENV` `VLLM_USE_FLASHINFER_SAMPLER=0` — 생성 채점 요청은 온도 0·명시 씨앗이라 vLLM 이 실제 요청에 FlashInfer 표본기를 원래 쓰지 않음(예열에서만 불림) → 결과 같고 실행 중 빌드 없음(pdf2md 「실행 중 빌드 금지」와 같은 선택). CUDA_HOME·빌드 캐시 자리는 건드리지 않음(근거 respgen.md §19.1 ②).
- CPU 확인 ㉠(`envs/infer-vllm`, GPU 없음): 고친 환경에서 ninja 찾음·표본기 꺼짐 · 고치기 전 꼴은 ninja 없음·표본기 켬 · 표본기를 켜더라도 PATH 붙이기만으로 FlashInfer 표본기 JIT 빌드가 끝남(113초), PATH 를 빼면 같은 오류.
- 시험 `tests/test_vllmgen_worker_env.py`(6 — respgen 시험을 옮긴 5 + 환경 규칙 사본 대조 1). 음성 대조 ㉠(respgen 쪽에서): PATH 붙이기를 지우면 4건, 표본기 설정 적용을 지우면 2건 실패.
- 판·호환: 판 이름·파라미터·산출 꼴 변화 없음. 바꾼 곳은 생성 갈래의 vLLM 작업 프로세스 환경뿐이라 `[compat] commands`(evaluate·forms·formcheck·watchsuite)의 산출 바이트에 닿지 않음 — 호환 시험 EV-20(test_eval_forms)·test_eval_held_compat·test_eval_trainblock 통과 ㉠(respgen 시험 전체와 함께 190 통과). `pmodel status --json` 전후 대조 ㉠: 단계 190 의 상태·사유가 모두 같음(끝남 62·막힘 52·낡음 35·준비 26·꺼짐 10·결정 대기 5 — 낡음은 고치기 전부터), 사본 폴더 경로 글자를 맞추면 JSON 전체가 같음(기준 = git archive HEAD 사본, 후 = 같은 사본 + 이 회차 파일, 같은 진짜 출력 루트를 그림자 링크로 읽기만).

## 37. 추출 실패가 많은 생성 채점의 원 출력 20 — 사람이 보는 자리(사람 결정 D2-0662 ③ N5, 계약 문안 2026-11-23 · contract-designer — 구현 회차 EV-n5 대기)

> 근거: D2-0662 ③(「N5 추출 실패 5% 초과 시 원 출력 20 저장」) · D2-0661(분석 `docs/research/2026-11-23_v1-sft-deep-analysis.md` §3.1·§4.2 N5 — v1 은 KMMLU 추출 실패 21~25% 의 원인을 원 출력이 남지 않아 끝내 못 밝힘 ㉡) · D2-0584 ①(원 출력 20 규칙 — 병합 진단 전용이던 것, 갈래 설계 §6.1a) · D2-0595(문턱이 산출·measure 를 바꾸지 않게). 2026 기출 내용 없음.

**① v2 에서 이미 성립하는 것 — 「저장」**: 생성 채점(`scoring = generate_parse`)의 결과 줄은 문항마다 원 출력 전문을 싣는다 — `model_output[0].continuation`(생각 구간·잘림 그대로) · `scoring_details.extract`(추출 사유 `ok`·`multi`·`none`·`abstain`) · `scoring_details.truncated` ㉠(`tools/eval/src/pmodel_eval/genscore.py` 결과 줄 짓기). 그래서 v1 의 「원 출력이 없어 원인을 못 밝힘」은 구조로 되풀이되지 않는다 — 모든 문항의 원 출력이 불변 산출(`results.jsonl`)에 이미 있다. 이 절이 더하는 것은 **사람이 그 가운데 20 개를 바로 보게 하는 자리**뿐이고, 산출 바이트를 바꾸지 않는다.

**② 규칙 `raw20-2`(계약 상수 — 갈래 설계 §6.1a 의 `raw20` 을 모든 생성 채점으로)**:
- 대상: evaluate 생성 갈래의 과제(벤치)마다, 추출 실패율(measure `eval.generation.by_task.<과제>.extract_fail_rate` — 사유 `none`, 분모 = 채점 대상 전체)이 계약 상수 **`RAW20_FLAG_V1 = 0.05`** 를 넘는 과제.
- 고르기: 그 과제의 추출 실패 문항(사유 `none`)을 `sha256("raw20:<ci_seed>:<item_id>")` 오름차순으로 세워 앞 **20**(적으면 전부). 씨앗은 결과 묶음의 `ci_seed`(같은 묶음이면 같은 20).
- 쓰는 곳: **`logs/extract_fail_raw20.jsonl`**(실행 기록 쪽 — 산출 밖) — 줄 = `{task, item_id, extract_reason, truncated, num_tokens, output}`(`output` = `continuation` 원문) + 끝 화면 한 줄 「과제 <이름> 추출 실패 <x>%(기준 5%) — 원 출력 20 개: <logs 경로> · 전부는 `pmodel show <단계>` 의 results」.
- **봉인 묶음**(tier `final_aux`·`final_heldout`)은 `output` 칸을 비우고 `item_id`·사유만 적는다 — 봉인 문항 글이 실행 기록으로 새지 않게(원문은 봉인 산출의 `results.jsonl` 에만). 2026 시행분 문항이 든 묶음도 같은 처리.
- 우도 채점 묶음은 대상 아님(추출이 없음).

**③ 정체(D2-0595)**: 문턱·고르기 규칙은 계약 상수(소스 지문 안)이고 결과는 logs·끝 화면에만 — `results.jsonl`·`bundle.json`·measure 는 바이트 그대로. 그래서 measure 에 새 칸을 두지 않는다(추출 실패율은 이미 `eval.generation` 에 있음).

**④ 보고 쪽**: verdict(VD)가 주 표의 생성 채점 행마다 같은 규칙(`raw20-2` — 같은 상수·같은 순서 열쇠의 사본)으로 결과 묶음의 `results.jsonl` 에서 20 개를 다시 뽑아 싣는다(병합 진단 행 전용이던 규칙을 넓힘 — verdict.md §13.6). 봉인 묶음 행은 같은 이유로 id 만.

**⑤ 판 · 호환 · 시점**: 산출 꼴·파라미터 변화 없음 → `contract_version` 1 그대로 · `[compat] commands`(evaluate·forms·formcheck·watchsuite) 그대로 — **증거**: 기존 생성 채점 골든(가짜 엔진)의 산출 content_id 가 고치기 전·뒤 코드에서 같음 + `pmodel status --json` 단계별 전후 대조로 eval 단계 낡음 0. 소스 지문이 바뀌므로 **eval 생성 채점 run 이 실행 중일 때는 커밋하지 않는다**(A0 생성 채점 묶음 등 — 실행 중 열쇠가 바뀌지 않게).

**⑥ 구현 회차 EV-n5**(tool-builder eval · test-engineer — 약 0.3 실작업일): 끝 화면·logs 쓰기 · 시험: 실패 30 % 과제의 20 개가 순서 열쇠대로 · 실패 5 % 정확히 = 쓰지 않음(넘을 때만) · 봉인 tier 는 `output` 비움 · 산출 바이트 불변(골든) · 우도 묶음 해당 없음. **v1 에서 가져온 것**: 없음(v1 은 원 출력을 저장하지 않음 — 분석 §3.1 ㉡). **버린 것**: 추출 실패율만 기록하고 출력을 버린 흐름.

## 38. 개발 기출을 299 로 좁히고 505 를 최종 평가 주 결과로(사람 결정 D2-0664 — D2-0663 을 고침, 계약·배선 2026-11-24 · contract-designer — 레시피·레시피 시험·문서만, 도구 코드·tool.toml 불변)

> 근거: 장부 **D2-0664**(개발 기출 = `suite-tune-v0` 299 만 — 학습률·바닥 고르기, cpt 개발 기출 경보, sft 5% 파일럿 관문·갈래 비교 · **`suite-tune-pool-v0` 505 는 최종 평가로** — 주 결과 = 2026 418 + 2022~2025 996 + 505 = **1,919**(95% 약 ±2.2%p) ㉡). 이 절이 §21.5 의 「개발용 기출(805)은 넣지 않는다」(D2-0544 ②)·§27.5 의 「개발 기출 804」·§33 의 「개발 기출 둘」과 겹치면 이김.

### 38.1 개발 쪽 — 505 를 읽는 개발 단계 0

- 레시피에서 지운 run(㉠ 모두 산출 없음 — 낡음 0): `ev_cpt_init`·`ev_cpt_lr_probe`·`ev_cpt_floor`·`ev_cpt_pilot`·`ev_cpt_main`·`ev_sft_short`·`ev_sft_c`·`ev_sft_pilot5` 의 `*_tune_pool`(주석 run 포함) · `ev_sft_main` 의 `*_tune_pool`(본 학습 final 의 505 채점은 아래 최종 단계 `ev_final_pool` 로 옮김). 고친 참조: `forgetting_probe` 두 run 의 `dev` = `suite-tune-v0` 하나(개발 기출 경보 재료 299 — cpt.md §15.32 ③) · `sft_b1_main` 의 `pilot_results`·`reference_results` = 299 채점 하나씩.
- 학습 산출 평가 묶음 = **다섯**(개발 기출 299 + 망각 감시 넷 — 옛 여섯). 관문(validity)·경보 묶음(감시 넷)은 그대로.
- **그대로 둔 것 — 이미 끝난 산출(낡지 않게 레시피 run 을 바꾸지 않음)**: `holdout_dev`(505 를 만든 run — 생산자) · `a0_gen_tune_pool`(공식 지시 셋 4B·8B·14B — 학습 전 모델, ㉠ 승인 산출 셋) · `baseline_tune_fs`·`_s1`·`_s2`(기반 모델 셋 — 505 문항을 **소수 예시(shots) 재료**로 씀, 채점은 299) · `eval_item_forms`(사례 적용 꼴 시트 후보 풀). 이 넷은 **개발 결정에 다시 쓰지 않는다**(레시피 시험이 지금 레시피에서 505 를 읽는 단계를 이 목록 + 아래 둘로 묶음).
- **기준점 측정으로 남긴 것**: `a0m_gen_tune_pool`(측정 전용 두 모델 Gemma-4-12B-it·Qwen3.5-9B — 학습 전 모델, 아직 안 돎). 505 를 읽는 자리 규칙(§38.2 ①)의 「기준점」이라 그대로 두고 주석만 고침(사람 요청 「함께 보여줘」의 측정 — 지우면 최종 표의 비교 행이 빠짐). 산출 이름도 기준점 접두 `a0-gen-tune-pool` 그대로.

### 38.2 최종 쪽 — 505 를 주 결과에 넣는 꼴

- **층**: 주 결과 `cb-1` 의 층 = 묶음 **셋** — 2026(418, 봉인 `final_heldout`) · 2022~2025 봉인(996, `final_aux`) · **2022~2025 열린 최종(505, `suite-tune-pool-v0` — tier main)**. 효과·구간은 층을 합친 1,919 문항(묶음 = `group_id`) — 정본 통계 정의는 verdict(`cb-1` 층 정의에 셋째 층 — verdict 재정의 회차 몫), 층별 값은 하위 보고에 따로.
- **봉인 문제(계약 판단)**: 505 는 **봉인되지 않은 열린 묶음**이다(pbench `holdout_dev` 산출 · tier main). 지금 봉인으로 바꾸는 길은 없다 — 봉인은 pbench 의 봉인 단계가 문항을 처음 낼 때만 정해지고(봉인 도구 — 고치지 않음), 같은 문항으로 봉인 묶음을 새로 내면 이미 공식 지시 셋(A0)·기반 셋(소수 예시)이 본 문항이 「봉인 전 조회」로 남는다. 그래서 505 는 **떼어 둔 몫 평가 묶음(§21.4)과 같은 규칙**으로 지킨다:
  1. **읽는 자리 둘만** — 기준점(학습 전 모델) · 최종 후보(분석 계획 고정 때 적은 모델). 학습 중 경보·탐침·갈래 비교·학습률·바닥 고르기·파일럿 관문에는 쓰지 않음(§38.1).
  2. **조회 기록** — 묶음 content_id 를 parents 에 가진 `eval_results` 산출을 셈. 이름 접두 `a0-gen-tune-pool`(기준점 — 끝남) · `final-pool-`(최종 — 아래 단계) 밖이면 최종 보고의 505 층 옆에 「개발 중 조회됨 n 회」. 이미 남은 조회(정직하게 적을 것): ① 기반 모델 셋 비교(`baseline-tune-fs*` — 505 문항이 프롬프트의 소수 예시로 들어감, 채점 대상은 299) ② 사례 적용 꼴 시트(사람·에이전트가 문항 글을 봄 — 학습 자료 아님) ③ A0 공식 지시 셋(학습 전 모델 — 기준점 자리라 규칙 안). 어느 것도 **학습 자료에 들어간 적이 없다** — 최종 차단 목록 v0.1 의 파생 층이 「적격 외부 문항 전부(tune·풀 포함)」를 막음 ㉡ pbench.md §20 S1 구현 기록, 그리고 학습 중·학습 선택에 쓰인 적 없음(D2-0663 조율자 확인 ㉢ — 장부 D2-0663 직접 확인).
  3. **도구가 막지 않음** — 규칙·레시피 시험·조회 기록으로 지킴(§21.4 와 같음). 레시피 시험 `test_recipe_sft_evw_wiring` 이 「505 를 읽는 단계 ⊆ {`holdout_dev`, `a0_gen_tune_pool`, `a0m_gen_tune_pool`, `baseline_tune_fs*`, `eval_item_forms`, `ev_final_pool`}」을 확인.
- **4B 최종 평가 단계 `ev_final_pool`**(레시피 — 생성 채점, `eval.generation` 잎 · 묶음 `suite-tune-pool-v0` · 출력 `final-pool-<후보>-qwen3-4b`): run `b1_s1`(본 B1 첫 시드 final — 지금 레시피에 살아 있는 후보) — B1 둘째 시드·B0 는 `ev_sft_main` 과 같은 이유(열린 결정·사람 확인 대기)로 주석, **C 는 사람이 방식·학습률을 고른 뒤**(자리표 `<고른 C>` 주석 — LoRA 다섯 점·전체 셋(D2-0673) 모두를 505 로 재면 고르기에 505 가 섞임). 기준점 = 이미 승인된 `a0-gen-tune-pool.<4B 지시>`(같은 채점 설정 — A0-w 와 같은 잎). 봉인 묶음(418·996)은 4B 에서 열지 않음(D2-0647 ② — Q2-232) → **4B 의 「최종」 표는 505 층 하나 + 열린 2차 셋**, 1,919 전체는 봉인을 여는 최종 모델 때.
- 2차·3차·보조·망각 감시 층은 그대로(§21.5).

### 38.3 영향받는 도구 · 문서

- 도구: 없음(eval `evaluate` 가 그대로 받음 — 열린 묶음). verdict: `cb-1` 층 셋째(재정의 회차 몫 — 계약 안건으로 적음, 지금 verdict 산출 없음 ㉠).
- 문서: §21.5 표 주 결과 칸 · §27.5(804 → 299) · §33(묶음 여섯 → 다섯)은 이 절 표시로 읽음(본문은 역사로 둠).

## 39. 구현 기록(배치 불변 계산 모드를 지원하지 않는 모델 — 2026-11-24, 장부 D2-0668 · D2-0682 뒤 조율자 처분 · tool-builder eval)

`pmodel run a0m_gen_tune --run qwen3-5-9b --limit 50` 이 엔진 기동에서 멈춤 ㉠(`output/_runs/a0m_gen_tune/qwen3-5-9b/attempt_002/stdout.log`): vLLM 0.28 `vllm/v1/attention/selector.py` 가 `VLLM_BATCH_INVARIANT=1` 일 때 Qwen3.5 의 Gated DeltaNet 층(선형 주의 계산 경로 `GDN_ATTN`)에 `RuntimeError: VLLM batch_invariant mode is not supported for GDN_ATTN.` 을 냄. 그 글은 엔진 자식 프로세스의 기록에만 있고 작업 프로세스가 돌려준 오류는 `Engine core initialization failed` 뿐이었다. 조율자 처분: 배치 불변을 지원하지 않는 모델은 끄고 재며 결과에 「배치 불변 아님」을 남김 — **측정 전용 모델에만**, 학습·연구 갈래의 측정(Qwen3)은 지금처럼 반드시 켬.

**고른 방식 — (b) 파라미터 정책 + 좁은 재기동.** 새 파라미터 `batch_invariant ∈ {required(기본), best_effort}`. 단계마다 레시피가 정하고, 끄는 조건은 엔진이 「이 구조는 배치 불변 모드를 지원하지 않음」이라고 말한 경우 하나뿐.
- (a)(이 오류면 늘 자동으로 끄고 다시 띄움)를 버린 까닭: ① 처분이 「측정 전용 모델에만」인데 (a) 는 학습·연구 갈래 측정에서도 조용히 결정성 조건을 낮출 수 있음 — 앞으로 그 갈래에 같은 구조가 들어오면 사람 모르게 결과의 뜻이 바뀜 ② 정체성: 끈 실행과 켠 실행이 같은 파라미터·같은 derivation_key 를 가지면 결과의 결정성 주장(§14.2)이 run 마다 달라도 열쇠로 구분되지 않음. (b) 는 정책이 resolved params 에 들어 required 결과와 섞이지 않음.
- (b) 안에서도 재기동은 그 오류일 때만: 다른 기동 실패(메모리 부족 등)는 정책과 무관하게 그대로 실패 — 「끄면 됐다」로 다른 결함을 덮지 않음.

**고친 것**(`tools/eval/src/pmodel_eval/`):
- `engines/bipolicy.py`(새, 표준 라이브러리만): 정책 함수 `start(launch, policy)` — 켬으로 띄우고 엔진 미지원 예외(`BatchInvariantUnsupportedError`)면 required 는 올림·best_effort 는 끔으로 한 번 더 → 기록 `{batch_invariant, policy, reason}`. 미지원 글 찾기 `find_unsupported`(정규식 `batch_invariant mode is not supported for <경로>`).
- `engines/vllmgen.py`: 작업 프로세스를 부르는 쪽이 `VLLM_BATCH_INVARIANT` 를 1·0 으로 넣고 띄움, 작업 프로세스 표준 오류를 파이프로 받아 그대로 우리 표준 오류로 흘리면서(실행 기록 불변) 끝 400 줄과 미지원 글을 남김(`_StderrTee`) → init 실패 시 작업 프로세스가 끝나기를 기다려 미지원 글이 있으면 그 예외. 켬으로 떴는데 엔진이 배치 불변 모드를 모르면(옛 판) 같은 예외(required 면 멈춤 — 이 판 전에는 조용히 `ok = false` 로 진행했음). 결정 조건 `determinism` 은 required 면 이 판 전과 같은 칸, best_effort 면 `batch_invariant_policy`·`batch_invariant_reason` 이 더해짐. 시험용 `worker_command()`.
- `engines/fakegen.py`: 손잡이 `bi_unsupported=1`(켬으로 띄우면 미지원 흉내 — 출력을 바꾸지 않는 손잡이라 판 문자열에 붙지 않음), `launch`·`apply_bi`.
- `genflow.py`: `_engine` 이 정책대로 띄우고 required 미지원은 오류 `engine_batch_invariant_unsupported`(사람 몫 · 끝 코드 2 · 검사 이름 `engine.batch_invariant`)로. bundle.json 에 정책이 best_effort 일 때만 칸 `batch_invariant = {batch_invariant, policy, reason}`(기본이면 칸 없음 — 이 판 전과 같은 바이트). 시작 전 검사: 우도 채점에 best_effort 를 주면 `param_invalid`. 종료 검사 `eval.batch_invariant_recorded` — required 면 bundle 칸·measures 정책 칸이 없음, best_effort 면 bundle 칸 꼴·「껐으면 사유 있음 ⇔ 켰으면 null」·measures `eval.determinism` 의 세 칸이 bundle 과 같고 껐으면 `ok = false`.
- `params.py`·`checks.py`: 파라미터 `batch_invariant`(required 면 resolved params 본문에서 빠짐 — 끝난 산출의 정체성 불변). 다른 명령(validity·probe·watchsuite·trainblock 등)은 기본값이 아닌 칸을 이미 거부함.
- `errors.py`·`meaning.py`·`tool.toml`: 새 오류 하나, `eval.determinism` 뜻 글에 생성(vllm) 칸과 정책 칸, `[parameters]` 재생성.

**산출에서 보이는 자리**: bundle.json `batch_invariant.batch_invariant = false` · `reason = "VLLM batch_invariant mode is not supported for GDN_ATTN."` · measures `eval.determinism.ok = false`·`batch_invariant = false`·`batch_invariant_policy = "best_effort"`·`batch_invariant_reason`(같은 글). 결과 줄·gen_config 는 그대로(sft 짝 대조 `segment.view` 가 gen_config 를 비교하므로 넣지 않음).

**레시피 배선(조율자 몫 — 이 회차는 recipes/ 를 고치지 않음 · 〔2026-11-24 반영 — 아래 「배선」〕)**: 측정 전용 단계 여섯 `a0m_gen_tune`·`a0m_gen_tune_pool`·`a0m_gen_watch_{kmmlu_redux,kmmlu_pro,haerae,mmlu_pro}` 의 run 에 파라미터 `batch_invariant: best_effort` 한 줄(`a0m_validity` 는 생성 엔진을 띄우지 않아 불필요). 그 밖의 생성 채점 단계(a0_* · ev_* 등)는 기본 required 그대로. 같은 목록의 Gemma-4-12B-it 처럼 엔진이 배치 불변으로 띄울 수 있는 모델은 best_effort 여도 켬으로 뜨고 `batch_invariant = true`·`reason = null` 로 기록됨(끄는 것은 엔진이 미지원이라 말한 모델뿐).

**시험**: `tests/test_eval_batch_invariant.py`(14) — 정책 함수 규칙(재기동은 미지원일 때만·required 는 한 번만)·가짜 손잡이 판 불변·종단(best_effort 끔 기록·required 멈춤·best_effort 켬 기록·기본 정책 = 명시 required 와 content_id·derivation_key 같고 새 칸 없음·우도에 best_effort 거부)·종료 검사 음성 대조(bundle 칸을 「켬」으로 고침·칸을 지움 → 잡음)·실제 감싸개 + 가짜 작업 프로세스 `tests/fake_vllm_worker.py`(GDN 꼴: best_effort 면 켬→끔 두 번 기동·required 면 한 번 기동 뒤 예외, 메모리 부족 꼴: best_effort 여도 한 번 기동 뒤 원래 오류, 정상: 옛 칸 그대로, 엔진이 모드를 모름: required 멈춤·best_effort 끔). 음성 대조 ㉠: 정책 함수가 모든 예외에서 다시 띄우게·bundle 칸 쓰기를 지우게 바꾸면 5 건 실패.

**판·호환**: 판 이름·contract_version 그대로. 기본값이 칸을 남기지 않아 끝난 evaluate 산출의 정체성 불변. 소스 지문 변화: evaluate·forms·formcheck·watchsuite 는 기존 `[compat] commands` 가 덮고, TB1 뒤 끝난 run 이 생긴 **trainblock 을 `[compat] commands` 에 더함**(첫 status 전후 대조에서 `eval_trainblock` 이 「낡음: 코드 판 변경」으로 바뀐 것을 잡음 ㉠) — 산출 바이트 같음 골든 `tests/test_eval_trainblock.py::test_trainblock_bytes_unchanged_since_before_batch_invariant`(고치기 전 코드 f6f3e93 과 이 회차 코드에서 `tb_support.tb_chain` 의 content_id·내용 지문 같음 ㉠). 기존 시험: eval 전체 313 통과 중 실패 2 → 하나는 respgen 사본 대조(환경 규칙 덩어리 안에 새 상수를 넣었던 것 — 덩어리 밖으로 옮겨 통과), 하나는 `test_mix_sft_blocks_bench_question`(고치기 전 트리에서도 같은 실패 ㉠ — mix 시험 재료의 설정 보기 낡음, 이 회차 밖). 고친 뒤 eval 전체 315 통과·실패 1(그 mix 시험). `pmodel status --json` 전후 대조 ㉠(기준 = git archive HEAD 사본, 그림자 출력 루트): 단계 208, 낡음 35 → 35, `eval_trainblock` 끝남 유지. 차이는 측정 전용 여섯 단계 `a0m_gen_*` 의 실패 → 실행 가능(qwen3-5-9b — 실패한 시도가 옛 코드라 다시 돌 수 있음, gemma-4-12b-it — 두 실행 사이에 반입이 끝남)과 `model_import` 의 진행 중 → 끝남뿐. **GPU 대기**: 진짜 Qwen3.5-9B 로 끔 재기동·생성 1 회(이 회차는 GPU 금지). v1 대응 모듈 없음(v1 소스에 배치 불변 모드 사용 없음 ㉠ — 가져온 것·버린 것 없음).

**배선(2026-11-24 · contract-designer — 레시피·설정·시험·타입 주석만, 도구 코드 불변).** 레시피 run 에 리터럴 자리가 없어 설정 잎 `eval.measure_only.batch_invariant = best_effort`(config/eval.yaml — `eval.generation` 덩이에 넣지 않음: 그 잎은 A0·학습 산출 평가가 모두 읽음)를 두고, 측정 전용 생성 채점 여섯 `a0m_gen_*` 의 run `m` 이 `batch_invariant` 로 읽음. `a0m_validity`·`a0_*`·`ev_*` 는 그 파라미터가 없어 기본 required. 시험: `packages/pmodel-testing/tests/test_recipe_a0m_batch_invariant.py`(받는 run·읽는 run = 여섯뿐 · 값 best_effort · eval 파라미터 모델 통과 · 짝 A0 와 이 파라미터 하나만 다름 — 음성 대조 여섯), cf1 선언 집합에 새 잎 하나. types.toml `eval_results` 주석에 bundle 선택 칸 `batch_invariant` 한 줄. 정체성: 여섯 단계에 끝난 산출이 없음(실패한 qwen3-5-9b 시도뿐 ㉠) — 끝난 산출 낡음 없음.

## 40. 구현 기록(생성 채점의 채팅 틀 턴 끝 멈춤 토큰 — Gemma-4-12B-it 「thought」 꼬리 추출 실패, 2026-11-24 · tool-builder eval)

**증상 ㉠**: 측정 전용 `a0m_gen_tune` 의 Gemma-4-12B-it 산출(`output/eval/a0-gen-tune.gemma-4-12b-it/7160f8ff9b4a`, 299 문항)이 추출 실패(none) 39(13.0%). 출력 294/299 가 답 줄 바로 뒤에 `thought` 꼬리를 가짐 — 꼴 「답: X」 + `thought\n답: X__\n`(191) · `thought` 되풀이 · `</thought>` 되풀이(상한 2,048 토큰까지 46). 답은 냈는데 「답: X」 뒤에 글자가 붙어 추출이 읽지 못함. Qwen 계열 산출 23 개에는 이 꼴이 없음.

**원인 ㉠ — 생성이 턴 끝에서 멈추지 않음**:
- Gemma-4 의 턴 끝은 특수 토큰 `<turn|>`(id 106)이고 토크나이저 eos 는 `<eos>`(1). HF 원본 `generation_config.json` 의 eos 목록은 [1, 106, 50] — 원본은 여기서 `<turn|>` 에 멈추게 정함.
- vLLM 0.28 은 토크나이저 eos + 모델 폴더 `generation_config.json` 의 eos 목록(없으면 `config.json` 의 eos)에서만 멈춘다(`vllm/sampling_params.py` `update_from_generation_config`, `vllm/transformers_utils/config.py` `try_get_generation_config`). 반입 체크포인트 `model/` 에는 `generation_config.json` 이 없고(ckpt 반입이 옮기지 않음 — 봉인 도구) `config.json` eos = 1 → 멈춤 토큰은 `<eos>` 하나뿐. 이 도구의 요청(`SamplingParams`)도 멈춤 토큰을 따로 넘기지 않았음.
- 그래서 모델이 답 뒤에 `<turn|>` 를 내도 멈추지 않고 특수 토큰(출력 글에서는 지워짐 — `skip_special_tokens` 기본)과 생각 칸 표지 `<|channel>thought\n<channel|>` 의 보통 글자 부분 「thought」 를 이어 씀. 출력 토큰 수와 보이는 글의 토큰 수 차이가 흔한 꼴에서 17~19(숨은 특수 토큰).
- CPU 확인 ㉠(`envs/infer-vllm`, transformers 순전파, GPU 없음, 짧은 문항 1): 렌더된 프롬프트 + 보이는 출력의 첫 「답: B」 까지를 넣으면 다음 토큰 = `<turn|>` 확률 1.0, 이어 탐욕으로 `<turn|>`×3 → `thought` → `\n` → `<channel|>` → 보통 글.
- 생각 끔 렌더는 문제가 아님 ㉠: 프롬프트 끝은 틀대로 `<|turn>model\n<|channel>thought\n<channel|>`(빈 생각 칸).

**고친 자리 — 생성 쪽(`engines/vllmgen.py`)**: 함수 `turn_end_stop` — 작업 프로세스가 같은 토크나이저·같은 틀 인자(생각 끄기)로 [user, assistant(탐침 글)] 를 `add_generation_prompt` 없이 렌더해 탐침 바로 뒤 첫 토큰을 본다. 그 토큰이 특수 토큰이고 토크나이저 eos 와 **다를 때만** 요청 인자 `stop_token_ids` 에 더함(모델 틀이 정한 턴 끝). eos 와 같거나(Qwen 지시 모델 전부), 틀이 assistant 턴을 못 그리거나, 뒤가 특수 토큰이 아니면 더하지 않음 — 그때 요청 인자는 이 판 전과 글자 같음(`stop_token_ids` 칸 자체가 없음). 더했을 때만 measures `eval.determinism` 에 `turn_end_stop = {token, id}`(뜻 글 갱신 — tool.toml·meaning.py). 결과 줄·bundle·`gen_config` 칸은 그대로.
- 고르지 않은 것: (b) 추출 규칙을 넓히기(「답: X」 뒤 글자 허용) — 다른 모델 채점이 바뀔 수 있고, 답 뒤 꼬리(되풀이·상한 도달)로 생기는 잘림·토큰 낭비를 못 고침 · (c) 반입에 `generation_config.json` 을 옮기기 — ckpt 는 봉인 도구, 그리고 학습한 체크포인트에도 그 파일이 늘 있다는 보장이 없음(이 고침은 체크포인트의 채팅 틀만 봄).

**다른 모델 영향 0 근거 ㉠**:
- 반입 체크포인트 11 에 제품 함수를 진짜 토크나이저로 돌림: 끝난 생성 채점이 있는 Qwen 지시 모델 넷(qwen3-4b/8b/14b-instruct · qwen3-5-9b)은 턴 끝 `<|im_end|>` = 토크나이저 eos → 더한 것 없음(요청 인자 이 판 전과 같음 — 시험 `test_sampling_kwargs_unchanged_without_turn_end` 가 옛 인자 글자를 대조). 더해지는 것은 gemma-4-12b-it(`<turn|>`)과 기반 토크나이저를 쓰는 체크포인트(Qwen 기반 넷 — eos `<|endoftext|>`, 턴 끝 `<|im_end|>`: 생성 채점 끝난 산출 없음 — 뒤에 지시 학습 체크포인트를 생성 채점할 때 맞는 멈춤).
- 끝난 생성 채점(render-7) 24 산출 25,831 줄을 지금 트리의 extract-2 로 다시 읽음: 추출·reward 다름 0(추출 규칙은 바꾸지 않음).
- 판·호환: 판 이름·파라미터·산출 칸 변화 없음. 소스 지문만 바뀌고 evaluate 는 이미 `[compat] commands` 안. `pmodel status --json` 전후 대조 ㉠(기준 = git archive HEAD 사본, 후 = 작업 트리 사본, 같은 진짜 출력 루트를 그림자 링크로 읽기만): 단계 211 — 끝남 72·막힘 61·낡음 36·결정 대기 26·준비 8·꺼짐 5·실행 중 3 이 같고, 사본 폴더 경로 글자를 맞추면 JSON 전체가 바이트 같음(낡음 증가 0, 진행 중 단계 불변).

**Gemma 어림 ㉠(같은 탐욕·배치 불변이면 턴 끝 앞까지의 토큰은 같으므로, 출력에서 첫 숨은 턴 끝 뒤 꼬리 「thought」/「</thought」 앞까지로 자르고 extract-2)**: 299 문항 추출 실패 39(13.0%) → 11(3.7%), 정확도 0.548 → 0.619. 50 문항 시범(9e2e4b64c3a2): 2(4.0%) → 0, 0.500 → 0.540. 진짜 값은 다시 재야 앎.

**다시 재야 할 것**: Gemma-4-12B-it 의 생성 채점 산출 전부 — 끝난 `a0m_gen_tune`(7160f8ff9b4a)과 그때 진행 중이던 `a0m_gen_tune_pool`·뒤의 `a0m_gen_watch_*`(옛 코드로 돈 것). evaluate 가 `[compat]` 안이고 정체성 칸이 바뀌지 않아 **status 는 이들을 낡음으로 보이지 않음** — 다시 재려면 옛 산출을 은퇴(`pmodel_core.retire`, 지금 쓰는 산출이면 `--allow-current`)한 뒤 `pmodel run`(사람·조율자 몫). Qwen 산출은 다시 잴 필요 없음.

**시험**: `tests/test_vllmgen_turn_end.py`(9 — 합성 틀: Gemma 꼴 더함 · Qwen 지시 꼴 없음 · eos 다른 꼴 더함 · 틀 실패 넷은 없음 / 요청 인자: 없으면 옛 인자 글자 그대로 · 있으면 stop_token_ids · generate 가 넘김 / 가짜 작업 프로세스: 더했을 때만 결정 조건 칸, 옛 답·eos 같음은 옛 칸 그대로), `tests/fake_vllm_worker.py` 꼴 둘(turnend·turneos). 음성 대조 ㉠: eos 와 같아도 더함 · 요청에 늘 칸 · 결정 조건 칸 안 씀 · 요청에 안 넘김 → 각각 1·1·1·2 건 실패.

**남은 것(이 회차 밖 — 보고)**: respgen `engines/vllm.py` 도 같은 요청 꼴(멈춤 토큰 없음)이라 턴 끝이 eos 와 다른 모델을 쓰면 같은 결함 — 지금 respgen 모델(Qwen 지시)은 해당 없음. ckpt 반입이 `generation_config.json` 을 옮기지 않는 것은 봉인 도구의 일.

## 41. BOS 접두 출처가 채팅 틀 머리인 지시 모델(ckpt 봉인 예외 D2-0716 ② 의 확인 — 2026-11-28, contract-designer · 코드 변화 없음, 시험만)

ckpt 가 Gemma 지시 판의 `checkpoint.json bos.prefix_ids` 를 `[]` 에서 `[2]`(채팅 틀 머리의 `<bos>` — `source: "chat_template_head"`, ckpt.md §14.8)로 적게 된다. eval 은 그 값을 `engines/hf.bos_prefix` 로만 읽으므로(`source` 칸은 읽지 않음) **계약 문장으로 지금 동작을 못박고 시험을 더한다**:

1. **틀을 렌더하는 길에서는 접두를 겹쳐 붙이지 않는다.** render-3 우도(`chatlik.ChatLik.ids`)·render-7 생성(`engines/vllmgen` 작업 프로세스 `ids`)은 `apply_chat_template(..., tokenize=False)` 가 낸 글을 **`add_special_tokens=False`** 로 인코딩하고, 그 id 가 이미 `bos.prefix_ids` 로 시작하면 다시 붙이지 않으며, 시작하지 않을 때만 맨 앞에 한 번 붙인다. 생성은 `prompt_token_ids` 로 넘겨 vLLM 이 다시 토큰화하지 않는다(`llm.generate([{"prompt_token_ids": …}])`). 그래서 gemma-4-12b-it 의 기록이 `[]` → `[2]` 로 바뀌어도 프롬프트 id 는 바이트 같다(틀이 이미 `<bos>` 를 냄 — `[2, 2]` 없음).
2. **틀을 렌더하지 않는 길**(render-1·render-2 우도 `scoring.score`·few-shot·망각 문항 render-1 `probe.lines_of`·길이 초과 판정 `too_long_ids`)은 접두를 전체 맨 앞에 **한 번**(§3 ② 그대로) — 지시 판에서도 이제 `[2]` 가 붙어 기반 판과 같은 꼴이 된다(옛 `[]` 기록으로 잰 지시 판 render-1 결과가 있었다면 BOS 없이 잰 것 — ㉠ 2026-11-28 지금 output 의 gemma-4-12b-it eval 산출 9 벌은 모두 render-7 생성 채점이라 해당 없음).
3. **A0m 측정 행(gemma-4-12b-it 9 벌)**: ckpt 다시 반입으로 체크포인트 content_id 가 바뀌어 「낡음(상류 판 변경)」이 되고 D2-0716 에 따라 다시 잰다 — 위 1 에 따라 프롬프트 id 가 같으므로 **결과(추출·정답)가 같은지가 확인 항목**(요청 기록의 `bos_prefix` 칸만 `[2]` 로 달라짐). 다르면 1 이 깨진 것 — 시험보다 먼저 조율자에게.

**시험(test-engineer — 가짜 토크나이저, GPU 없음)**: ⓐ 후처리기 BOS 없음 + 틀 머리 `{{ bos_token }}` 인 가짜 지시 토크나이저에서 `bos.prefix_ids = [b]` 와 `[]` 두 체크포인트로 `chatlik` 와 `vllmgen` 의 `ids` 가 **같은 id 열**이고 첫 두 id 가 `[b, b]` 가 아님 · ⓑ 같은 토크나이저의 render-1 프롬프트는 `[b] + 본문`(접두 한 번) · ⓒ 음성 대조: 「늘 접두를 붙이는」 대역 `ids` → ⓐ 가 `[b, b]` 로 실패 · ⓓ `source` 칸이 있는 `checkpoint.json` 을 `hf.bos_prefix` 가 그대로 읽음(칸이 늘어도 거부하지 않음). 기존 `test_bos_prefix.py`(접두 한 번·길이 초과·체크포인트 읽기)는 그대로 통과해야 함.

## 42. 어댑터 비병합 채점(T3 — 2026-12-02 · contract-designer · 장부 D2-0899 · D2-0900 ⓑ · D2-0922 · 재설계 `docs/plan/2026-12-02_redesign-it-start.md` T3 — 계약 문안, 구현 회차 T3-E 대기 · 보내는 쪽 = sft.md §42.28 · 2026-12-03 병합 전 감사 D2-0930 반영 — 산출 역할 `adapter_eq` · config 의미 대조(D2-0925) · `derivation_key` 제외 · 실패 이름 · hf fp32 · (가-음) > 0 등, contract-designer · 구현 기록은 §42.9)

### 42.1 무엇을 하나

`evaluate` 가 병합본 대신 **기반 가중치 + LoRA 어댑터(+ 배율 α)** 를 받아 병합하지 않고 채점한다 — 채점 때 대상 선형마다 y = W x + α · (alpha ÷ r) · B (A x). 까닭(sft.md §42.28 ①): 병합본은 증분을 기반 bf16 에 더해 저장해 작은 증분(학습률 1e-5 이하 · α < 1)이 반올림에 잘리고(병합 왕복 `merge-rt-1` 보류 — D2-0899 · 0900), 그 때문에 지시 출발 길의 낮은 학습률과 연구안 C 의 α 0.75 · 0.5 평가가 막혀 있다. 새 명령 `adaptercheck` 는 이 경로가 같은 모델을 재는지 엔진 판 · 모델 구조 · 랭크마다 한 번 확인하고, `evaluate` 는 그 확인을 받아야 어댑터를 채점한다.

### 42.2 입력 꼴 · 시작 전 검사

| 꼴 | 입력 | 뜻 |
|---|---|---|
| (가) | `model`(checkpoint_hf) | 지금 그대로 |
| (나) | `model_native`(checkpoint_native) | 지금 그대로(병합본) |
| **(다)** | **`model_base`**(checkpoint_hf — is_a 로 checkpoint_native 도) + **`adapter`**(lora_adapter) + **`adapter_check`**(adapter_check) · 파라미터 `adapter_scale`(선택) | 비병합 |

- **왜 `model` 을 기반 자리로 다시 쓰지 않나**: 결과의 parents 역할 `model` · bundle `model_content_id` 는 하류가 「평가한 모델」로 읽는다(sft 이음 · 파일럿 짝 `segment.pair_problems` · 판정 스크립트 `scripts/ops/judge_gemma_repro.py` 가 체크포인트 content_id 와 견줌 ㉠ grep). 기반 + 어댑터 결과가 `model` = 지시 반입본을 달면 **기준점(A0m) 점수로 오인**된다. 그래서 새 역할 `model_base` · `adapter`(parents 에 두 역할 — 권리 실음)로 두고, bundle `model_content_id` = **어댑터 산출의 content_id**(기반 id 가 아님 — 42.4).
- `adapter_check` 는 제어 입력(parents 에 `carries_rights = false` · `forms`·`qc` 와 같은 꼴).
- 파라미터(새 · 생성 표는 구현 회차가 pydantic 에서): `model_base` · `adapter` · `adapter_check`(참조 객체 — spine 이 넣음) · **`adapter_scale`**(float | null · 0 < α ≤ 1 · null = 1.0 · null 이면 resolved params 본문에서 빠짐 — 레시피는 α = 1 run 에 키를 싣지 않음). α > 1(외삽)은 받지 않는다(계획에 없음 — 필요하면 다음 판).
- 시작 전 검사(새 항목 · `evaluate`):
  - **`inputs.one_model` 넓힘**: (가)(나)(다) 가운데 정확히 한 꼴 — 꼴이 없거나 둘 이상이면 **`input_invalid`**(이 판 전과 같은 이름 — 기존 시험이 봄 · D2-0930 TA9). 짝 규칙은 따로 **`inputs.adapter_pair`**: `model_base` ⇔ `adapter` ⇔ `adapter_check`(셋이 함께) · `adapter_scale` 은 (다)에서만 — 어기면 `param_invalid`. 두 문구 모두 세 꼴을 적음.
  - **`edges.adapter_base`**: 어댑터 `checkpoint.json init.from_content_id` = `model_base` content_id = `adapter/adapter_config.json` `base_model_name_or_path`(㉠ 실제 값 꼴 `merkle:sha256:<64자>` — 문자 그대로 대조) · 어댑터 `model/config.json` 과 기반 `model/config.json` 이 **같은 모델 설정** — JSON 값이 같으면(키 순서 무관) 그대로 통과, 다르면 **transformers 로 읽은 설정 dict(`AutoConfig` 꼴 · `to_dict`)에서 `_name_or_path` 만 빼고 의미 대조**(조율자 결정 D2-0925 ① (a) — 까닭: `export-adapter` 가 싣는 `lora_final` 의 config 는 학습 끝 `save_pretrained` 가 transformers 판으로 다시 쓴 꼴이라 init 의 것과 JSON 값이 갈리나 같은 모델 ㉡ sft.md §42.29 · `train-adapter` 는 init 의 바이트를 실어 JSON 단계에서 통과 — sft.md §42.28 ③④). 다르면 다른 칸 이름 목록. 의미 대조는 **지금 인터프리터의 transformers** 로 한다(다른 환경을 찾지 않음 — 어느 이미지로 뜰지는 spine 이 `engine` 으로 정함) — transformers 가 없어 대조를 못 한 것뿐이면 `engine_missing`(「의미 대조 불가 — 환경 없음」), 입력이 실제로 어긋난 문제가 하나라도 있으면 그쪽이 이겨 `input_invalid`. 입력이 어긋나면 `input_invalid` — 「어댑터는 학습한 init 위에서만 채점(다른 기반에 얹기는 이 판 밖 — sft.md §42.28 ⑤)」.
  - **`edges.adapter_check_same`**: 받은 점검의 `pass = true` · `engine_versions` = 지금 이미지 고정 판(`env.engine_pins` 가 읽는 값) · `arch`·`model_type` = 기반의 것 · `r` · `targets`(대상 규칙 글) = 어댑터의 것. 어기면 `input_invalid` — 「같은 엔진 판 · 구조 · 랭크로 `eval adaptercheck` 를 돌려 승인」. 「지금 이미지 고정 판」은 **infer-vllm 잠금 파일**(`containers/infer-vllm/uv.lock` 의 vllm · torch · transformers — 판 뒤 `+…` 꼬리는 떼고 견줌)이고, **hf 경로(보기 문자 우도 — train-hf 이미지로 뜸)에서도 같은 infer-vllm 고정 판과 견준다**(D2-0930 TA19 기록) — 점검이 그 이미지에서 잰 것이라 대조 기준이 하나다. hf 경로가 실제로 쓰는 train-hf 의 torch · transformers 판은 이 대조 밖(그 경로의 동일성은 점검 (가)가 infer-vllm 의 hf 로 잰 것을 믿음 — 두 이미지의 판이 갈라지면 hf 비병합 결과는 보고에 그 판을 적어 읽음).
  - **`adapter.engine_fit`**: 엔진 vllm 이면 r 이 엔진의 허용 랭크 목록 안(아래 ㉠ — 목록은 엔진에서 읽음, 상수 사본 아님) → `max_lora_rank` = r 이상 가장 작은 허용값. 밖이면 `input_invalid`.
  - 렌더 · 틀 · BOS · 생각 끔 항목(`model.render_declared` · `model.chat_template_present` · `model.thinking_off` · `tokenizer.probes_match` …)은 **어댑터 산출**의 `checkpoint.json declaration`·`bos`·`tokenizer/` 를 읽는다(채점한 모델의 것 — 기반 출발이면 기반 반입본에는 틀이 없음). 권리 · 철회 · 봉인 항목은 세 입력 모두에.

### 42.3 엔진

**vLLM(생성 채점 — render-7)** — 확인한 사실과 출처:
- ㉠ 이미지 `infer-vllm` 의 vLLM 0.28.0(`containers/infer-vllm/uv.lock`) — `max_lora_rank` 허용값 `Literal[1, 8, 16, 32, 64, 128, 256, 320, 512]`(`envs/infer-vllm/.../vllm/config/lora.py:27`) → **r 256 지원**(상한 512).
- ㉠ 우리 Gemma 반입본은 `architectures = Gemma4UnifiedForCausalLM`(`model_type gemma4_unified_text`) — vLLM 등록부에 없어 **Transformers 백엔드(`TransformersForCausalLM`)로 뜬다**(채점 로그 `output/_runs/ev_sft_pilot5_gemma/b0_tune/attempt_001/stdout.log` 「Resolved architecture: TransformersForCausalLM」 · gate+up 묶음 융합). 그 백엔드 `Base` 는 `SupportsLoRA` 를 선언하고 융합기가 묶은 모듈의 `packed_modules_mapping` 을 더한다(`vllm/model_executor/models/transformers/base.py:100 · 468`) — **선언상 지원 · 이 모델에서 실측 없음 ㉢** → `adaptercheck` 가 첫 확인.
- ㉠ 배율: vLLM 은 `scaling = lora_alpha ÷ r` 을 어댑터 설정에서 읽어 `lora_b` 에 곱한다(`vllm/lora/lora_weights.py:31-41`) → **α 는 임시 보기 폴더의 `adapter_config.json` 사본에 `lora_alpha` = alpha × α** 로 준다(safetensors 는 링크 · 산출 바이트 불변). 요청마다 `LoRARequest("adapter", 1, <보기 폴더>)`.
- 적재 인자: `enable_lora = True` · `max_loras = 1` · `max_cpu_loras = 1` · `max_lora_rank`(위 규칙) · `lora_dtype` 기본(bf16 — 어댑터 파일 자료형).
- 직렬화 환경 변수(D2-0930 TA11 기록): 적재 모듈 수를 엔진 코어에서 세려면 함수를 `collective_rpc` 로 넘겨야 하고 vLLM 0.28 은 그때 pickle 직렬화를 요구한다 → **LoRA 를 실을 때만**, 도구가 띄우는 **vLLM 작업 프로세스의 환경에만** `VLLM_ALLOW_INSECURE_SERIALIZATION=1` 을 넣는다(같은 기계 안 통로 · 네트워크 없음 · 병합본 · 어댑터 없는 생성 채점의 작업 프로세스 환경은 그대로). 어댑터는 첫 요청 때 실리므로 기동 직후 한 토큰 예열 요청 뒤 셈. 모델 보기 폴더(`build_ckpt_view` 규칙 그대로, 출처만 셋): 가중치 = `model_base` 의 `model/` · `config.json`·`generation_config.json` = 어댑터 산출 `model/` · 토크나이저 = 어댑터 산출 `tokenizer/`.
- ㉠ 모르는 모듈 이름이 든 어댑터는 vLLM 이 적재를 거부한다(`vllm/lora/lora_model.py` `check_unexpected_modules`) — 그러나 이름 대응(접두 바꿈 `model.language_model.` 등)이 어긋나 **붙지 않는 층은 조용히 빠질 수 있다**. 그래서 **적재 모듈 수 확인**: 엔진을 띄운 뒤 작업 프로세스에서 LoRA 가 붙은 모듈 수(`LLM.collective_rpc` 로 model runner 의 LoRA 관리자에서 셈)를 어댑터 파일 모듈 수(㉠ 지시 출발 어댑터 328)와 견줘 다르면 새 오류 **`engine_adapter_partial`** 로 멈춤. 엔진 판에 셀 길이 없으면 `modules_loaded = null`(사유 글)로 적고 `adaptercheck` 의 행동 판정(음성 대조 포함)이 대신한다.
- ㉠ 배치 불변: vLLM 0.28 LoRA 커널은 배치 불변 모드에서 `split_k = 1` 로 바꾸지만 `block_k` 가 묶음 < 128 에서 갈린다(`vllm/lora/ops/triton_ops/utils.py:219-228`) → LoRA 셈의 배치 불변은 **부분만**. 정책 `required` 에서 엔진이 거부하지 않으면 그대로 재고 `eval.determinism.adapter.lora_batch_invariant = "partial"` 을 적는다. 같은 기계 재실행 결정성은 `adaptercheck` (다)가 확인. 이 칸 때문에 **비병합 점수와 병합 점수는 같은 엔진 조건이 아니다** — 한 표의 α 곡선 · 학습률 비교는 비병합끼리(α = 1 비병합 점이 기준).
- 비용 어림 ㉢: r 256 어댑터 = 매개변수 약 10.5억(2.1GB ÷ 2바이트 ㉠) — 12B 대비 셈 약 +9% + LoRA 커널 부담 → 생성 시간 약 1.2~1.5배(`adaptercheck` 가 잼).
- **vLLM 이 이 모델에서 LoRA 를 못 띄우면(대안 — 추천 순서)**: ⓐ native 클래스로 강제(`hf_overrides` 로 `Gemma4ForConditionalGeneration` — `SupportsLoRA` 선언 · 그러나 반입본 텍스트 몸통 이름 꼴과 맞는지 미확인) ⓑ hf 엔진 생성(기반 bf16 + 도구 훅 · 탐욕 — 엔진이 기준점과 달라 비병합끼리만 견줌 · 느림 어림 5~10배) · 버림: vLLM 에 fp32 병합 보기(계산 자료형이 기준점 bf16 과 갈림 — 증분 보존은 되나 「같은 채점」이 아님).

**hf(보기 문자 우도 — letter_likelihood)**: **기존 hf 채점과 같은 조건 — 기반을 fp32 로 올린 `AutoModelForCausalLM`(HFScorer)** + 대상 선형마다 순전파 훅 `out + B(A x) · α · alpha ÷ r`(훅 셈도 fp32 · A · B = 파일의 bf16 값을 fp32 로 — D2-0930 TA10: 초안 「기반 bf16」 대신 병합본 · 기준점 우도 채점과 같은 엔진 조건을 지킴 · 대상 = 어댑터 열쇠에서 — sft 공용 엔진 `pmodel_train.lora._hook` 과 같은 셈). ㉠ peft 는 어느 이미지에도 없음 — 쓰지 않는다. 구현은 `pmodel_train/lora.py` 사본(sha 대조 시험) 또는 eval 자체 훅 + 공용 엔진과의 출력 대조 시험(구현 회차가 고름 — 장부에). 훅 단 모듈 수 = 어댑터 모듈 수(아니면 `engine_adapter_partial`).

### 42.4 산출 기록(어댑터 입력일 때만 — 없으면 이 판 전과 같은 바이트, 단 `derivation_key` 제외)

- **「같은 바이트」의 범위**(D2-0930 TA6): 어댑터 입력이 없는 `evaluate` · `probe` 등의 results · measures · resolved params 와 bundle.json 의 **`derivation_key` 를 뺀** 모든 칸이 이 판 전과 같다. `derivation_key` 는 spine 규칙상 소스 지문(`tools/eval/src` 나무)을 재료로 하므로 소스를 고치는 어느 구현에서도 바뀐다 — 끝난 run 은 `[compat]` 로 「끝남(호환)」(§42.6). 증거 시험은 그 칸을 빼고 견준다(§16 few-shot 「bundle.json 해시(derivation_key 만 뺌)」 선례).

- bundle.json 선택 칸 **`adapter`** = `{content_id, base_content_id, scale(α), alpha, r, effective_scale(α · alpha ÷ r), merged: false, check_content_id, engine{name, max_lora_rank, lora_dtype, modules_loaded, lora_batch_invariant}}`. `model_content_id` = 어댑터 산출 content_id. types.toml `eval_results` 의 `record` 문자열은 바꾸지 않는다(시험 오라클이 파싱 — 선택 칸은 주석으로만).
- **소비자 주의**: α 가 다른 결과도 `model_content_id` 가 같다 — 어댑터 결과를 읽는 소비자는 `adapter.scale` 까지 견줘야 한다. 지금 어댑터 결과를 받는 도구는 없다(sft 이음 · 파일럿 짝은 체크포인트 content_id 와 견줘 저절로 거부 — 닫힌 쪽). 판정 스크립트가 어댑터 갈래를 읽게 되면 그 회차가 이 칸을 대조한다.
- `derivation_key` 재료에 어댑터 · 기반 · α 를 더함(어댑터일 때만). measure: **`eval.determinism`** 에 `adapter` 칸(어댑터일 때만) · 새 measure **`eval.adapter`**(어댑터 입력이 있을 때만 이름이 생김 — `eval.subscores` 와 같은 조건부 이름 규칙) = bundle `adapter` 와 같은 값.

### 42.5 동일성 점검 — 새 명령 `adaptercheck`(규칙 `adapter-eq-2` · 산출 역할 **`adapter_eq`** · 타입 `adapter_check`)

- **산출 역할 이름**(D2-0930 TA2): `adapter_eq`. 타입 이름은 `adapter_check` 그대로 · `evaluate` 의 입력 역할도 `adapter_check` 그대로 — 산출 역할을 입력 역할과 같은 이름으로 두면 spine 이 산출 쪽을 먼저 읽어 거부한다(pdf2md `md_in` 선례). 레시피 `outputs` 키 = `adapter_eq`.
- **실행 환경**: adaptercheck 는 **infer-vllm 환경**에서 돈다 — 파라미터 `engine = vllm` 필수(spine 이 `engine` 으로 실행 이미지를 고름 · 빠지면 기본 hf → train-hf 로 떠 vLLM 이 없음 — D2-0930 TA1). 빠지거나 hf 면 `adaptercheck.params_consistent` → `param_invalid`. 받는 파라미터 = 입력 셋(`model_native` · `model_base` · `suite`) + `engine` — `thinking` · `position` 등 evaluate 채점 파라미터는 받지 않는다(렌더 · 생각 끔 · 표집은 모델 선언과 규칙 파일이 정함).

- **왜 eval 에**: 확인할 것이 eval 엔진의 LoRA 경로(vLLM · 훅)다 — sft 이미지에는 vLLM 이 없어 sft 병합 왕복을 넓혀서는 이 경로를 못 잰다. **왜 run 마다가 아니라 한 번**: 확인 대상은 엔진 판 × 모델 구조 × 랭크 × 대상 규칙 — 어댑터 값이 아니다. `evaluate`(다)는 같은 조건의 승인된 점검을 받아야 시작한다(42.2 `edges.adapter_check_same` — sft 점검 → 학습과 같은 꼴).
- **입력**: `model_native`(LoRA 병합 산출 — 병합 왕복을 통과했고 어댑터 효과가 큰 것 · 추천 = 지시 출발 5% 파일럿 `sft-pilot5-it-lora-gemma-4-12b/28ab30015714` ㉠ `adapter_effect` 2.70 · `loss_rel` 0.0052) · `model_base`(그 init — `edges.adapter_base` 와 같은 대조를 `model_native` 의 `adapter/` 에) · `suite`(열린 묶음 하나 — 추천 = 감시 묶음 `watch-suite-kmmlu-redux`: 공개 벤치라 기출 글을 쓰지 않음). 어댑터는 `model_native` 의 `adapter/` 를 직접 읽는다(sft `export-adapter` 없이 — 구현 순서가 sft 회차와 독립).
- **판정**(모두 통과 = `pass`):
  - (가) 우도(hf): 묶음 문항을 `sha256("adapter-eq:<item_id>")` 순으로 앞 200 · 렌더 = 모델 선언대로(지시 → render-3) · ⓜ 병합본 대 ⓤ 기반 + 어댑터(α = 1)의 보기 로그 확률. 「넓은 문항」 = ⓜ 의 1 · 2위 간격 ≥ 0.5 nats. **넓은 문항에서 고른 보기 일치 ≥ 0.99**(넓은 문항 ≥ 50 — 모자라면 「재료 부족」 실패) · 전체 일치 · 정답 보기 로그 확률 평균 절대 차는 보고. 근거: 병합본과 비병합은 같은 모델의 두 반올림이라 간격 작은 문항의 뒤집힘은 반올림이 낼 수 있고, 간격 큰 문항의 뒤집힘은 배선 결함이다(「완전 일치는 같은 자료형에서만 — bf16 은 간격 큰 줄 뒤집힘만 판정」 — sft §42.16 (나) · cpt §15.38 의 교훈). 요청된 「정답 일치율 ≥ 0.99」를 이 자리에 둔다 — 생성 추출 답 일치는 간격을 모르므로 판정이 아니라 보고.
  - (가-음) 음성 대조: ⓤ½(α = 0.5)가 (가)에 **걸려야** 한다(넓은 문항 일치 < 0.99 또는 **(평균 절대 차 > 0 이고 ≥ 3 × ⓤ 의 것)** — 「> 0」 은 ⓤ 의 차가 0 일 때 「≥ 3 × 0」 이 늘 참이 되어 배율을 빠뜨린 배선도 검출로 세는 것을 막음 · D2-0930 TA13). 걸리지 않으면 「검출력 없음」 실패 — 배율을 빠뜨려도 못 잡는 점검은 통과로 치지 않는다(`merge-rt-1` 음성 대조 ⓒ 선례). α 경로(설정 사본 `lora_alpha`)도 함께 시험된다.
  - (나) 생성(vLLM · render-7 · 생각 끔 · 탐욕 · `eval.generation` 설정): 같은 순서 앞 64 · ⓜ′ 병합본(vLLM 지금 경로) 대 ⓤ′ 기반 + LoRA(α = 1): 첫 생성 토큰 일치 ≥ 0.9 · 턴 끝 멈춤 수 ⓤ′ ≥ ⓜ′ − 1 · 빈 출력 ⓤ′ ≤ ⓜ′ · 길이 상한 닿음 ⓤ′ ≤ ⓜ′ + 1 · 추출 답 일치는 보고(sft §42.16 (나)와 같은 문턱 — 같은 까닭).
  - (다) 재실행 결정성: ⓤ′ 를 엔진을 다시 띄워 한 번 더 — 64 줄 생성 id 완전 같음(LoRA 배치 불변이 부분이라 따로 확인).
  - (라) 적재 모듈 수: vLLM · hf 모두 = 어댑터 파일 모듈 수(vLLM 에서 셀 길이 없으면 null — 판정은 (가)(가-음)(나)가 대신, 사유를 `reasons` 가 아니라 칸 옆 글로).
- 문턱(0.5 nats · 0.99 · 50 · 3배 · 0.9 · −1 · +1)은 **설계 범위의 검출 값**(사람 기준 아님) — 규칙 파일 `rules/adapter_eq_v1.json` 상수. 첫 GPU 실측이 걸리면 실측과 함께 장부에 올려 고친다(조용히 넓히지 않음 — sft §42.16 규칙).
- 산출 역할 `adapter_eq` · 타입 `adapter_check`(types.toml 정본 — `adapter_check.json` · `logs/rows.jsonl`, 문항 글 없음 · `model_type` 칸과 `modules.vllm` 이 null 일 때의 `modules.vllm_note` 포함) · measure **`eval.adapter_check`**(adaptercheck 만 — 같은 칸 요약).
- **점검 실패 산출**(D2-0930 TA12 기록): `pass = false` 여도 산출(사유 기록 — `adapter_check.json` · manifest)은 쓰고 명령은 `adapter_check_failed` 로 끝난다 — 다시 돌리지 않고 사유를 보게(v1 GPU 시간 교훈). 그러나 **재사용 색인(`output.by_key` 의 캐시 포인터)에는 올리지 않는다** — 같은 열쇠로 다시 돌리면 캐시 적중이 아니라 새로 잰다. 실패 산출은 승인 대상이 아니고 `evaluate` 는 `pass = true` 만 받는다(`edges.adapter_check_same`). 권리: 묶음 글을 산출에 싣지 않으므로 권리를 내리지 않는다(입력 권리 `evaluate` 허용만 확인).
- 비용 어림 ㉢: hf 12B 적재 둘(병합 · 기반) + 200 문항 × 셋(ⓜ · ⓤ · ⓤ½) · vLLM 엔진 시작 셋(병합 · LoRA · LoRA 다시) + 64 줄 × 셋 — 한 장 약 30~45분.
- 오류(새): `engine_adapter_partial`(recovery: 「엔진이 어댑터의 대상 층을 다 싣지 못함 — 엔진 판·모델 구조를 adaptercheck 로 확인, 안 되면 eval.md §42.3 대안」) · `adapter_check_failed`(recovery: 「adapter_check.json 의 reasons 를 보고 엔진 경로를 고침 — 문턱을 넓히지 않음」). recovery 문구는 `errors.py` 사본과 한 커밋(구현 회차).

### 42.6 판 · 호환 · 낡음

- **계약 판 1 그대로**(올리면 기준점 run 들까지 낡음 — tool.toml `[compat]` 주석). 새 명령 · 새 입력 역할 · 새 타입 · 조건부 bundle 칸 · 조건부 measure 만 더하고, 어댑터를 받지 않는 `evaluate`(그리고 `forms` · `formcheck` · `watchsuite` · `trainblock` · `probe`)의 산출 바이트는 그대로.
- 소스 지문: 구현 커밋이 `tools/eval/src` 를 바꿈 → `[compat].commands`(이미 evaluate · forms · formcheck · watchsuite · trainblock · probe)에 기대어 끝난 run 이 「끝남(호환)」. 증거 시험(구현 회차): 고치기 전 코드의 골든과 같은 바이트 — 우도(hf) 한 묶음 · 생성(vllm 가짜 엔진) 한 묶음 · probe 하나(EV-20 · `test_eval_probe_compat` 꼴). `validity` · `heldsuite` · `qcsheet` · `qcapply` 는 끝난 산출이 있으면 같은 꼴로 넣거나 그 회차 보고에 「끝난 산출 없음 ㉠」.
- **도는 run 보호**: 사슬 v29 · v31 의 채점 run 이 도는 동안 구현을 병합하지 않는다 — 병합 → `pmodel status --stage ev_sft_pilot5_it_gemma`(·`ev_sft_pilot_it_var_gemma` · `ev_gemma_sft_it`)로 「끝남(호환)」 확인.
- tool.toml 고칠 줄(구현 회차 T3-E — 지금은 `tools/eval/tool.toml` 끝 주석 초안): `commands` += `"adaptercheck"` · `[[consumes]]` 새 역할 `model_base`(checkpoint_hf · 선택 · 권리 실음 · `["evaluate", "adaptercheck"]`) · `adapter`(lora_adapter · 선택 · 권리 실음 · `["evaluate"]`) · `adapter_check`(adapter_check · 선택 · 권리 안 실음 · `["evaluate"]`) · 기존 `model_native`·`suite` 의 `commands` += `"adaptercheck"` · `[[produces]] results` parents += `model_base` · `adapter`(권리) · `adapter_check`(권리 아님) · 새 `[[produces]]` 타입 `adapter_check` · 역할 `adapter_eq`(`commands = ["adaptercheck"]` · parents = suite · model_native · model_base · postcheck = 타입 checks 둘 + `eval.no_absolute_paths` + `artifact.*` 셋) · `[precheck].items` += `inputs.adapter_pair`(= 넓힌 one_model 의 짝 규칙 — 이름을 따로 둠) · `edges.adapter_base` · `edges.adapter_check_same` · `adapter.engine_fit` · `adaptercheck.params_consistent` · `[measures]` += `eval.adapter` · `eval.adapter_check` · `[errors]` += 위 둘.

### 42.7 폐포 검사

① frozen 게이트 측정값 — 새 게이트 없음(비병합 점수는 보고 · 사람 판단 재료). ② consumes 요구 ⊆ 생산자 checks — `adapter`(lora_adapter)의 requires 셋은 sft `adapter` postcheck 에 있음(sft.md §42.28 ③④) · `model_base`(checkpoint_hf)는 ckpt `import`·cpt·sft 가 이미 `checkpoint.tokenizer_line_matches` 를 냄 · `adapter_check` 는 requires 없음. ③ 단계 그래프 — sft `train-adapter`|`export-adapter` → `lora_adapter` → eval `evaluate` · eval `adaptercheck`(역할 `adapter_eq`) → `adapter_check` → eval `evaluate`(역할 `adapter_check`) — types 로 이어짐. 레시피 배선은 주석 초안(recipe.yaml 「T3 — 어댑터 비병합」). 〔2026-12-03 풀림(contract-designer · D2-0927 N1·N2) — adaptercheck run it5 · α 채점 15(eval.adapter_scales 실키) · 어댑터 학습 둘의 채점 10, 모두 입력 adapter_check = adapter-check-gemma-4-12b-it@approved〕

### 42.8 설계 범위 안의 결정(장부 재료)

ⓐ 새 역할 `model_base`(기존 `model` 재사용 안 함 — 42.2) ⓑ `model_content_id` = 어댑터 산출 id ⓒ α 범위 (0, 1] · null = 1 ⓓ α 는 설정 사본 `lora_alpha` 로(텐서를 고치지 않음) ⓔ 동일성 점검은 엔진 조건마다 한 번 + evaluate 의 제어 입력으로 강제 ⓕ (가) 판정을 간격 걸린 우도 일치로(생성 추출 답은 보고) ⓖ 음성 대조 α = 0.5 를 판정에 넣음 ⓗ peft 를 들이지 않음.

### 42.9 구현 기록(T3-E — 2026-12-02 · tool-builder eval · 장부 D2-0923 · master 병합은 사슬 v29·v31 뒤 조율자)

**실측 먼저(GPU 한 장 · 약 6분 · ㉠ 이 회차가 잼)** — 지시 출발 5% 파일럿 final `sft-pilot5-it-lora-gemma-4-12b/28ab30015714`(r 256 · alpha 512) + 기반 `model-ckpt.gemma-4-12b-it/42dc1e07b726`, `envs/infer-vllm`(vllm 0.28.0 · torch 2.13.0+cu130 · transformers 5.19.0):

| 항목 | 값 |
|---|---|
| 해석된 구조 | `TransformersForCausalLM`(Transformers 백엔드) — `enable_lora`·`max_lora_rank = 256` 로 뜸, 대안 ⓐ(native 강제) 불필요 |
| 적재 모듈 수 | **328 = 어댑터 파일 모듈 수 328**(48 층 × 6 + v_proj 40 층 — Gemma 전역 층은 k = v 라 v_proj 없음). 셈 = 엔진 코어 `lora_manager._adapter_manager` 의 모듈마다 실린 몫(gate+up 묶음은 둘로) |
| α 가 실제로 적용되나 | 어댑터 없음 대 α 1: 8 줄 가운데 6 줄 생성이 다름(예: 첫 줄 첫 위치 2위 토큰 로그 확률 −12.2 → −4.8, α 0.5 는 −7.9 — 이 토큰에서만 사이에 듦, 줄마다 보면 단조롭지 않음 4/8) · α 0.5 생성은 α 1 대비 6/8 · 어댑터 없음 대비 5/8 다름 · α 1 재요청은 생성 id 완전 같음 |
| 병합본(vLLM 지금 경로) 대 비병합 α 1 | 첫 생성 토큰 8/8 같음 · 생성 전체 같음 6/8 · 첫 토큰 로그 확률 차 평균 0.003 · 최대 0.012 nats |
| 시간 | 기동 210초(LoRA 예열·Triton JIT 포함 — 병합본 64초) · 8 줄 생성 7.8초(병합본 3.9초) |

**구현(계약 §42.2~§42.6 그대로)**: `adapter.py`(경계 검사 lora_adapter checks ∪ requires · 짝 대조 · 엔진 허용 랭크를 vllm 소스에서 ast 로 읽음 · 보기 폴더 · hf 훅) · `adapterflow.py`(명령 adaptercheck — 규칙 `rules/adapter_eq_v1.json`) ·
`checks.py`(꼴 (다) 시작 전 검사 · bundle/measure 종료 검사) · `cli.py`·`genflow.py`(우도 훅 경로 · vLLM `LoRARequest` 경로 · 기록) · `engines/vllmgen.py`(config_dir·lora·return_ids — 없으면 요청 그대로) · `engines/fake.py`(가짜 어댑터 + 손잡이 `PMODEL_EVAL_FAKE_ADAPTER`).

**계약 문안과 다른 곳(설계 범위 안의 결정 — contract-designer 확인 요청)**:
1. 산출 역할 이름 `adapter_eq`(초안 `adapter_check`) — evaluate 입력 역할 `adapter_check` 와 같은 이름이면 spine 이 산출 쪽을 먼저 읽어 거부(pdf2md md_in 선례).
2. `inputs.one_model` 실패 이름은 `input_invalid` 그대로(계약 `param_invalid`) — 기존 시험이 input_invalid 를 봄. 짝 규칙 `inputs.adapter_pair` 만 `param_invalid`.
3. `adapter_check.json` 에 `model_type` 칸을 더함(`edges.adapter_check_same` 이 model_type 을 대조하는데 types record 주석에 칸이 없음) · `modules.vllm` 이 null 이면 `modules.vllm_note`.
4. (가-음) `detected` 에 「ⓤ½ 평균 절대 차 > 0」을 더함 — ⓤ 차가 0 이면 「≥ 3 × 0」이 늘 참이라 배율을 빠뜨린 배선도 검출로 셈(시험 `test_likelihood_summary_negative_zero_diff_not_detected`).
5. hf 우도 훅은 기존 HFScorer(기반을 fp32 로 올림) 위에서 fp32 로 셈 — 계약 「기반 bf16」 대신 병합본·기준점 우도 채점과 같은 엔진 조건(A·B 는 파일의 bf16 값). 공용 엔진 `pmodel_train.lora._hook` 과 같은 셈(입력을 A 자료형으로 · 결과는 out 자료형으로).
6. vLLM 적재 모듈 수 = `LLM.collective_rpc` — 함수를 엔진 코어로 넘기려면 vLLM 0.28 이 pickle 직렬화를 요구해 **LoRA 를 실을 때만** 작업 프로세스 환경에 `VLLM_ALLOW_INSECURE_SERIALIZATION=1`(같은 기계 안 통로). 어댑터는 첫 요청 때 실리므로 init 에서 한 토큰 예열 요청 뒤 셈.
7. adaptercheck 가 pass = false 면 산출(사유 기록)을 남기고 명령은 `adapter_check_failed`(캐시 포인터에 올리지 않음).
8. 가짜 엔진 adaptercheck 의 `engine_versions` = 잠금 파일 판(시험 손잡이가 붙어 승격 안 됨 — 점검 → evaluate 사슬 시험용).

**config 대조 규칙 변경**: 계약 §42 의 JSON 값 같음 → 의미 대조(_name_or_path 제외)로 조율자 결정 D2-0925 — `edges.adapter_base` 는 JSON 이 같으면 통과, 다르면 transformers 로 읽은 설정 dict 에서 `_name_or_path` 를 빼고 견줌(transformers 가 없으면 engine_missing). 파일럿 병합 산출 대 기반은 이제 통과(㉠ CPU 확인). 시험 `test_eval_adapter_hook.py::test_config_semantic_compare`(양성: 키 순서만 다름 · transformers 재기록 통과 / 음성: hidden_size 다르면 실패 · config 없으면 실패).

**막힘(보고 당시 — D2-0925 로 풂)**: 추천 입력(위 파일럿)으로 adaptercheck 를 돌리면 **`edges.adapter_base` 에서 멈춘다** — 병합 산출의 `model/config.json` 은 sft 가 transformers 5.19 로 다시 쓴 것(`per_layer_config` · `transformers_version`)이라 기반 반입본의 `config.json`(`global_head_dim` · `num_global_key_value_heads`)과 JSON 값이 다르다(㉠ AutoConfig 로 읽은 dict 는 `_name_or_path` 만 다름 — 같은 모델). 계약 문안(「JSON 값 같음」)을 글자 그대로 구현했다. 선택지는 보고 참고.

**v1 에서 가져온 것/버린 것**: v1 대응 모듈 없음(v1 은 LoRA 비병합 채점을 하지 않음 — ㉠ `/home/dsm` 의 .py 가운데 `LoRARequest`·`enable_lora` 는 설치된 vllm 패키지 안에만). 가져온 것 = v1 16.6 GPU-h 교훈(점검 실패도 산출로 남김 — 다시 돌리지 않고 사유를 봄). 버린 것 없음.

**시험(구현자 최소)**: `tests/test_eval_adapter.py` 18 + `tests/test_eval_adapter_hook.py` 1(train-hf 인터프리터로 CPU — eval 훅 = 공용 엔진 훅 · 배율 0.5 음성 대조 · 이름 어긋남이면 훅 0) — 대상 규칙 사본 대조 · α 범위 · 어댑터 없을 때 정체성 칸 없음 · 점검 → 우도·생성 evaluate 사슬 · 음성 대조 넷(손잡이 ignore_scale · drift · nondet · drop_module — 배율 무시 · 생성 갈림 · 재실행 갈림 · 모듈 빠짐) · 실패 점검 거부 · engine_adapter_partial · 짝 규칙·기반 다름·config 다름·층 빠짐 · pass 자기 인증 잡기. 어댑터 없는 evaluate·probe 바이트 불변은 기존 골든 시험(우도 EV-20 · probe_compat · held_compat · trainblock)이 그대로 통과 + 새 골든 생성 채점 한 묶음(`GOLD_GEN` — 고치기 전 HEAD 674afb8 보관 사본에서 잼: results·bundle·measures·params_hash 같음). eval 시험 전체 359 통과 · 실패 0. 구현 경로 GPU 확인(VllmGenerator lora): 허용 랭크를 엔진 소스에서 읽어 256 · 적재 모듈 328 · 배치 불변 켬 · 기동 93초.

**data-engineer 확인(2026-12-02)**: GPU 실측 기록(적재 328 = 파일 열쇠 656 ÷ 2 · α 효과 · 병합본 대 α 1 첫 토큰 8/8)과 가짜 사슬 산출(adapter_check.json 칸 · 문항 글 0 · pass·reasons 규칙 재계산 · bundle adapter · 결측과 0 구분) 모두 어긋남 없음. 위 표의 어림 표현 둘을 그 재계산 값으로 고침.

**독립 시험(시험자 가지 `tester-20261202T193441Z`·`tester-20261202T193753Z`) 실패 셋의 처분(2026-12-03 · tool-builder eval — 구현 고침 없음, 계약 질문 둘)**: 두 파일 17건 가운데 14 통과 · 3 실패. ㉠ 이 회차가 잼.
1. `test_legacy_bytes` · `test_generation_bytes_without_adapter`(어댑터 없는 생성 채점 bundle.json 전체 바이트 = 674afb8 지문): 674afb8 보관 사본에서 같은 fixture 로 두 기대 지문(5문항 `842208a7…` · 64문항 `68d403f6…`)이 그대로 재현됨. 지금 코드와의 차이는 **`derivation_key` 한 칸뿐**(칸 순서·다른 값·results·measures 같음 — 두 fixture 모두). 그 키는 spine 규칙상 `source_digest = tools/eval/src` 나무 지문을 재료로 하므로 eval 소스를 한 글자라도 바꾸면 바뀐다 — **음성 대조**: 674afb8 사본의 `knobs.py` 끝에 주석 한 줄만 더해도 두 지문이 모두 바뀜(`65080a02…` · `3387b4ae…`). 그래서 소스를 고치는 어느 구현도 이 두 시험을 통과할 수 없다. 이 문서의 앞선 증거 시험 선례(§16 few-shot 「bundle.json 해시(derivation_key 만 뺌)」 · §42.9 `GOLD_GEN`)와 §42.6(소스 지문이 바뀌어 `[compat]` 로 「끝남(호환)」)은 키를 뺀 바이트를 불변으로 본다. **계약 질문**: §42.4 머리 「없으면 이 판 전과 같은 바이트」에 「`derivation_key`(소스 지문 재료) 제외 — §42.6」을 적을지.
2. `test_adapter_scale_and_identity`: 시험자 fixture 의 기반(`gen_support.make_model`)은 `model.safetensors` 에 텐서가 하나도 없는데 어댑터는 `model.layers.0.self_attn.q_proj` A·B 를 싣는다. types.toml `lora_adapter` requires `checkpoint.lora_adapter_shape` 의 뜻(「adapter/ 열쇠 집합 = **기반 가중치에서** 대상 규칙으로 고른 층 × {A, B}」)으로는 고른 층 = ∅ ≠ 어댑터 열쇠 2개라 거부가 맞다 — 생산자 쪽 같은 함수(`pmodel_train.lora` 의 adapter shape 검사)도 「남음」으로 거부한다. 다른 시험자 파일(`test_adapter_equivalence_contract.py`)은 기반에 q_proj 32×32 를 실제로 두어 통과한다. 같은 시험 본문의 fixture 만 기반에 그 층을 두게 바꾼 사본(시험 파일은 고치지 않음)에서 이 시험과 `test_check_recomputes_pass` 여섯·`test_insufficient_items` 모두 통과(배율·유효 배율·정체성 칸·키 둘). 검사를 「기반에 가중치가 없으면 건너뜀」으로 넓히면 계약 밖 완화라 하지 않음. **시험 쪽 질문**: fixture 의 기반에 어댑터 대상 층을 두기.

**`edges.adapter_base` 의미 대조의 환경(2026-12-03 · 조율자 지시 · tool-builder eval)**: 자동 점검 `tester-20261203T030308Z` 의 `test_base_config_meaning` 실패(`…/integ-…/envs/train-hf/bin/python` 없음)는 **시험 쪽 해석기 경로**(`ckpt_fx.TRAIN_PY` = 저장소 뿌리 `envs/train-hf/bin/python`, 환경 변수 `PMODEL_TRAIN_HF_PYTHON` 로 바꿈)에서 하위 프로세스를 띄우다 난 것이다 — 제품 코드는 처음부터 다른 환경의 해석기를 찾지 않고 **지금 인터프리터의 transformers** 만 import 한다(spine 이 pmodel.toml `[images]` 로 어느 이미지 인터프리터로 띄울지 정함). ㉠ envs/ 없는 이 worktree 에서 같은 FileNotFoundError 재현 · `PMODEL_TRAIN_HF_PYTHON` 을 주면 그 오류는 사라짐. 고친 것: 판정·문구를 `adapter.edge_failure` 하나로 모음(evaluate·adaptercheck 공용) — ⓐ 입력이 실제로 어긋난 문제가 하나라도 있으면 `input_invalid`(전에는 환경 없음 표지가 섞이면 `engine_missing` 이 이겨 입력 잘못을 환경 탓으로 보일 수 있었음) ⓑ 의미 대조를 못 한 것뿐이면 `engine_missing` + 「의미 대조 불가 — 환경 없음: 지금 인터프리터(<경로>)에 transformers 가 없어 …」 + 「transformers 가 있는 엔진 이미지 인터프리터로 다시」(전에는 환경 오류에도 「어댑터는 학습한 init 위에서만」 꼬리가 붙었음) ⓒ JSON 이 같으면 transformers 없이 통과(그대로). 시험 `test_eval_adapter.py` 셋: 가짜 transformers 모듈로 지금 인터프리터 경로 · transformers 없음(import 막음)의 환경 오류와 입력 잘못 우선 · 명령 수준(transformers 없는 인터프리터의 evaluate 시작 전 검사 → precheck.json 실패 = `edges.adapter_base`/`engine_missing` 하나).

**adaptercheck 의 `engine` 칸(2026-12-03 · 감사 D2-0930 TA1 · tool-builder eval)**: 받는 칸에 `engine` 을 더하고 값은 `vllm` 만 — 빠지거나(기본 hf) `hf` 면 `adaptercheck.params_consistent`/`param_invalid`(「engine 은 vllm 만 받습니다(지금 빠짐(기본값 hf)|'hf') — 이 값으로 vLLM 이 든 실행 환경(infer-vllm)이 골라집니다」). 까닭: spine 이 파라미터 `engine` 으로 실행 이미지를 고르므로(`ToolDecl.image_for` → `[engines.vllm].image` = `pmodel/infer-vllm`) 빠지면 `[engines.hf]` 의 train-hf 로 떠 vLLM 이 없어 `env.engine_present`·`adapter.engine_fit` 의 `engine_missing` 으로 멈췄다(감사 재현). 우도(hf)는 infer-vllm 이미지 안의 transformers 로 셈(바뀐 것 없음). resolved params 에 `engine` 칸이 든다(adaptercheck 산출의 derivation_key 가 바뀜 — 승인된 adaptercheck 산출은 아직 없음). 시험 `test_eval_adapter.py::test_adaptercheck_engine_param`(빠짐·hf 거부 · vllm 통과 — 음성 대조: 검사를 끄면 빠짐·hf 둘이 실패) · `::test_adaptercheck_image_is_infer_vllm`(spine `image_for` 를 직접 불러 infer-vllm · engine 을 빼면 train-hf). 레시피 주석 초안 `ev_adapter_check_gemma` 는 params 에 `engine: vllm` 이 있어야 하고, 지금 넘기는 `thinking`·`position` 은 adaptercheck 의 받는 칸이 아니라 기본값이 아니면 거부된다(contract-designer 몫 — 보고).

## 43. 기준점 둘 — 12B-it 생각 켬 299 · 31B-it 참고 상한 행(2026-12-03 · contract-designer · 조사 D2-0942 즉시 ② · 열린 결정 Q2-249 머리 「즉시 할 것」 · 31B 반입은 Q2-250 대기 — 코드 변경 없음)

> 두 측정 모두 **보고용 참고 행**이다 — 어느 단계도 산출을 받지 않고, 관문·멈춤 기준·모델 고르기·학습에 쓰지 않는다(D2-0048). 계약 변경 없음: 지금 evaluate 의 생성 채점(§27 `render-7` · `extract-2` · 분모 전체)을 새 run 으로 부를 뿐이다. 수치 ㉠ = 이 회차가 잼.

### 43.1 ⓑ 12B-it 생각 켬 299 — 단계 `ev_ref_think_gemma` run `it_think_tune`(실단계)

- **지원 확인 ㉠(코드 읽기)**: 파라미터 `thinking = on` 은 계약 §27.6 의 보조 표 경로로 이미 구현돼 있다 — `genscore.thinking_plan`: 등록부 선언 `off_method = template_kwarg`·`off_value = enable_thinking` 이면 틀 인자 `enable_thinking = true` 로 켬(12B-it 선언이 이 꼴 ㉠ config) · 출력 상한 `GEN_MAX_THINK_V1 = 4096`(`genflow` — 끔은 2048) · `chat_line` 에 틀 인자가 들어가 끔 결과와 줄이 갈림(섞이지 않음).
- **입력·잎**: 모델 = `model-ckpt.gemma-4-12b-it@gate_passed`(A0m 과 같은 반입본) · 묶음 = `suite-tune-v0`(299) · `thinking` ← `rl.report_thinking.aux`(값 "on" — 사람 결정 D2-0579 [6] 「보조 = 생각 켬(따로 표)」, §27.6 이 보조 표의 값으로 가리키는 잎. 새 키를 두지 않음) · 나머지 잎은 A0m·학습 산출 채점과 같음(`eval.generation.scoring`·`engine`·`bench.mcq_position`·`eval.bootstrap_n`) · `batch_invariant` 는 주지 않음(기본 required — Gemma 는 지원 ㉡ 학습 산출 채점들이 같은 기본으로 돎). 견줌 = A0m `a0-gen-tune.gemma-4-12b-it`(생각 끔).
- **★ 해석 주의(계약 틈 — 보고)**: `extract-2` ① 「생각 구간 지움」의 규칙(`pmodel_verify.answer_line.strip_thinking`)은 `<think>…</think>` 쌍만 지운다 ㉠ — Gemma-4 의 생각 표지(`<|channel>thought … <channel|>` — config 등록부 주석)는 대상이 아니다. 엔진이 특수 토큰을 글에서 빼면 생각 글이 답 앞에 그대로 남는다. 답 줄 규칙이 **마지막** `답:` 줄이라 정상으로 끝난 응답은 영향이 없지만, 출력 상한에서 잘린 응답(생각 중 잘림)은 생각 안의 초안 `답:` 줄이 잡힐 수 있다. 그래서 이 행은 `eval.generation.overall.truncated_rate` 를 반드시 함께 보고하고, **표본 `--limit 20` 에서 원 출력(logs)의 표지 잔존·잘림을 먼저 확인**한다. 잘림 몫이 크면 이 행은 「상한 안에서 끝난 문항만의 참고」로만 읽는다(규칙을 Gemma 표지로 넓히는 일은 eval 판 올림 — 이 회차 밖, 필요하면 조율자에게).
- 어림: 생각 켬 출력이 끔(중앙 수십~수백 토큰)보다 길어 한 장 299 가 끔 약 12 분 ㉢(레시피 N3 머리 주석)의 몇 배 — 정본은 표본 measure.

### 43.2 ⓐ 31B-it 참고 상한 행 — 주석 초안(반입 도구 봉인 예외 대기)

> **〔2026-12-03 D2-0947 — 실단계로 풂(contract-designer)〕** 봉인 예외는 ckpt.md §14.9(구조 어댑터 `gemma4`), 등록부 항목 `base_model.models.gemma-4-31b-it` 은 실키, 레시피 `fetch_models`·`model_import` run `ref`(갈래 `gemma-4-31b-it`)와 단계 `ev_ref_upper_gemma` run 다섯은 실단계. 아래 막힘 ①②는 풀렸고 ③(사람 스위치 `base_model.fetch_enabled`)만 남음. 짝 기준점(Qwen3.5-122B-A10B — 끝점 채점)은 §44.

- **무엇**: Gemma-4-31B-it 의 개발 기출 299 + 감시 넷 생성 채점(A0m 과 같은 잎) — 교사 갈래(Q2-249 [1])의 자격 측정. 모델 목록 = 이미 있는 사람 값 `base_model.model_choice.reference_upper`(지금 `[gemma-4-31b-it]` — 「학습하지 않는 참고 상한 행(같은 생성 채점)」, D2-0716 ①). 반입 run 은 `fetch_models`·`model_import` 에 `meas` 와 같은 배선 run `ref`(each_model — 갈래 이름 `gemma-4-31b-it`), 채점은 새 단계 `ev_ref_upper_gemma` run 다섯(`upper_tune` · `upper_watch_<묶음>` → `ev-ref-upper-{tune,watch-<묶음>}-gemma-4-31b-it`). 측정 전용 목록(`measure_only`)에 넣지 않는 까닭: 그 목록은 `a0m_gen_tune_pool`(505 = 최종 평가 몫)·`a0m_validity` 까지 펼쳐 필요 밖의 run 을 만든다.
- **막힘 ㉠**: ① 31B-it 의 구조는 `gemma4`(`Gemma4ForConditionalGeneration` — 시각 타워 `model.vision_tower.*` 355 텐서 포함, 텍스트 60층) · 12B 의 `gemma4_unified` 와 다르다. 봉인한 반입 도구의 구조 어댑터 표(`tools/ckpt/src/pmodel_ckpt/adapters.py` — qwen3·qwen3_5·gemma4_unified)에 없어 `model_import` 가 거부한다 → 어댑터 한 줄(텍스트 몸통 `model.language_model.*` → `model.*` · 떼어 낼 것 `model.vision_tower.*`·`model.embed_vision.*` · 텍스트 클래스·참조 클래스 — 구현자가 transformers 이름으로 확인)을 더하는 일은 **봉인 예외**(사람 결정 — Q2-241 과 같은 꼴) → **열린 결정 Q2-250** ② 등록부 항목이 없다(config 주석 제안 — 판 842da379… 은 이 기계 HF 캐시·`envs/hf-home` 에 온전히 있음 ㉠ → fetch 는 내려받지 않고 sha256 만 셈) ③ fetch 는 사람 스위치 `base_model.fetch_enabled`(지금 false).
- **장비 ㉠/어림**: bf16 가중치 62.5 GB(색인 total_size 62,546,177,752) — eval 생성 엔진은 한 장·텐서 병렬 1(config `eval.generation.engine` 주석)이라 A100 80GB 한 장에 가중치는 들어가나 KV 여유가 작다(어림 수 GB) — 표본에서 기동·처리량 먼저. 여러 장 텐서 병렬은 eval 계약 밖(필요하면 판 올림 문안 — 조율자).
- **vLLM 지원**: 반입 산출의 텍스트 몸통 구조 이름(어댑터 회차가 정함)이 vLLM 0.28 등록부에 있는지 그 회차가 확인(12B 는 Transformers 백엔드로 뜸 ㉡ 기억 — T3 채점 로그).

### 43.3 폐포 검사

| 검사 | 결과 |
|---|---|
| ① frozen 게이트 측정값 생산자 | 새 게이트 없음 |
| ② consumes 요구 ⊆ 생산자 checks | `model`(checkpoint_hf — ckpt import 산출)·`suite`(pbench·eval) 요구는 기존 A0m 배선과 같음 |
| ③ 단계 그래프 | ⓑ ckpt import → eval evaluate(실단계) · ⓐ ckpt fetch → import → eval evaluate(〔2026-12-03 D2-0947〕 실단계 — ckpt gemma4 어댑터 구현 뒤 돎) |

## 44. 끝점 채점 — 우리 서버가 서빙하는 모델의 생성 채점(엔진 `openai_http` · render `render-7c`)(2026-12-03 · contract-designer · 사람 결정 D2-0947 교사 비교 기준점 ⓑ — 계약 문안, 구현 회차 EV-srv 대기)

> 근거: D2-0947(교사 능력 기준점 둘 — 31B-it 와 Qwen3.5-122B-A10B 의 개발 기출 299 + 감시 넷) · §27(생성 채점 render-7 · extract-2) · §43 · 생성 공통 `docs/design/generation-common.md` §G5(끝점 표·요청 꼴·전송) · D2-0048 · D2-0049. 수치 ㉠ = 이 회차가 잼.

### 44.1 왜 따로 있나

- Qwen3.5-122B-A10B 는 반입(ckpt import)할 수 없다 ㉠: 이 기계에 있는 판은 FP8 양자화 서빙 판(`envs/hf-home/hub/models--Qwen--Qwen3.5-122B-A10B-FP8`)이고 bf16 이면 약 244 GB 라 한 장(80 GB)에 들어가지 않으며, eval 생성 엔진은 한 장·텐서 병렬 1(§27)이다. 그런데 이 모델은 이미 **우리 서버 vLLM 끝점**(`pmodel.toml [endpoints."qwen3-5-122b-a10b"]` — sftgen·qagen 이 쓰는 기계 값, url 127.0.0.1)으로 서빙된다. 그래서 「끝점이 서빙하는 등록부 모델」을 채점하는 엔진을 evaluate 에 **더하기만** 한다(새 명령 없음 — 산출 타입 `eval_results`·보고 묶음 이름 꼴이 같아야 한 표에 참고 행으로 놓임).
- **참고 행 전용**: 이 경로의 결과는 어떤 단계도 받지 않는다(관문·멈춤·모델 고르기·학습 밖 — §43 머리와 같음). 렌더가 서버 쪽 채팅 틀이라 render id 가 다르다(`render-7c`) — 주 표의 행과 같은 줄에 섞지 않고 「끝점 참고」로 따로 적는다.

### 44.2 입력 · 파라미터

| 칸 | 값 |
|---|---|
| 입력 | `suite`(열린 묶음만 — 봉인 tier 는 `input_invalid`: 봉인 문항은 네트워크 단계로 보내지 않음) · 선택 `qc`·`forms`(지금과 같음). **`model`·`model_native`·`model_base`·`adapter`·`adapter_check`·`shots` 없음** — 하나라도 있으면 `input_invalid`(「끝점 채점은 체크포인트를 받지 않습니다 — consumes 의 모델 입력을 빼고 each_model 로 등록부 이름을 줍니다」) |
| `model` | **파라미터**(입력 아님) = 등록부 항목 + `name`·`use` — 레시피 `each_model: {list: <목록 키>, use: baseline}` 가 넣음. spine 은 이 `name` 과 같은 끝점 표가 있으면 env `PMODEL_ENDPOINT`(공개 칸 JSON)와 인증 변수 하나를 도구에 줌(runner `_endpoint_env` — 기계 값이라 열쇠·기록 밖, ㉠ 코드). 항목 필수 칸: `kind = instruct` · `thinking`(끄는 법) · `chat_template_kwargs` |
| `engine` | **`openai_http`**(새 값) ← config `eval.generation.engine_served`. 이 값이면 위 입력 꼴을 요구, 다른 값이면 지금 경로 그대로 |
| `scoring` | `[generate_parse]` 만(우도는 끝점이 보기 문자 로그 확률을 같은 렌더로 주지 않음 — 다른 값이면 `param_invalid`) |
| `thinking` | `off`(null) 만 — `on` 은 이 판 밖(`param_invalid`) |
| `position` · `bootstrap_n` · `limit` · `seed` | 지금과 같음. `batch_invariant`·`adapter_scale` 는 받지 않음(`param_invalid`) |

### 44.3 렌더 `render-7c` · 요청 · 추출

1. **사용자 턴 글 = render-7 이 채팅 틀에 넣는 messages 와 같은 목록**(문항 글·보기·답 꼴 지시 `ans_inst` — 시스템 턴 없음). 구현자는 render-7 의 messages 짓는 함수를 그대로 부르고 틀 렌더만 하지 않는다(같은 바이트 — 시험으로 고정).
2. 요청 = `POST <url>/chat/completions` `{model: <끝점 표 model>, messages, temperature: 0, max_tokens: GEN_MAX_V1(2048), seed: <seed>, n: 1, chat_template_kwargs: <등록부 chat_template_kwargs>, **<등록부 request_fields>}` — 서버가 **그 모델의** 채팅 틀로 렌더. 생각 끄기는 등록부 `thinking.off_method = template_kwarg` 이고 `chat_template_kwargs[off_value] == false` 일 때만 성립(아니면 지금 이름 `thinking_cannot_be_disabled`).
3. 응답 글 = `choices[0].message.content`. `reasoning_content`(서버의 추론 파서가 가른 칸)가 비지 않았으면 그 문항의 `scoring_details.think_leak = true`(답 추출은 content 만) · `finish_reason = "length"` 면 `truncated = true` · 토큰 수 = `usage.completion_tokens`.
4. 추출·채점 = §27 `extract-2`·분모 전체 그대로(추출 실패·기권은 오답). 보기 순환 없음(repeat 0).
5. **전송**: 동시 요청 = 끝점 표 `max_concurrency`(기계 값 — 열쇠 밖) · 전송 오류(연결·시간 초과·429·5xx)는 같은 요청을 다시(≤ 3, 대기 2^k 초) · 연속 실패 20 → `endpoint_unavailable`(끝 코드 1, 같은 명령으로 재개 — `eval_trace.jsonl` 의 끝난 문항은 다시 보내지 않음, 지금 재개 길) · 401/403 → `endpoint_auth_failed`. 결과 줄 순서는 응답 순서가 아니라 `(problem_idx, repeat)`.

### 44.4 산출 기록(엔진 `openai_http` 일 때만 — 다른 엔진은 이 판 전과 같은 바이트)

- `bundle.json`: `model_content_id = null`(부모 모델 없음) · `harness_version = eval-3` · `render = {id: "render-7c", chat_template_sha256: null, thinking{mode: off, method, value}, ans_inst, ans_inst_sha256}` · `extract_ref = extract-2` · `gen_config{temperature 0, max_tokens 2048, seed}` · **새 선택 칸 `served = {name, repo, revision, revision_verified: false, endpoint_model, max_len, engine_version}`**(`endpoint_model`·`max_len` = `/v1/models` 가 돌려준 값, `engine_version` = 서버가 알려 주면 그 값 아니면 null). **url·키·호스트 이름은 어디에도 적지 않음**(기계 값).
- 결과 줄: `chat_line = null` · `prompt` = 사용자 턴 글 · `prompt_hash` = 요청 messages 의 정렬 JSON sha256 · `model_output = [{continuation, sum_logits: null, num_tokens, is_greedy: true}]` · `scoring_details{extract{path, reason}, truncated, think_leak}`.
- measure 새 이름 **`eval.served`** = `{endpoint_model, calls, resent(전송 재요청 수), think_leak(문항 수), truncated_rate, latency_ms{p50, p90}}` — 다른 엔진은 null. 다른 생성 채점 measure 는 같은 셈.
- 사후 검사: `results.bundle` 은 `served` 칸이 있을 때 `model_content_id = null` 을 허용하고 parents 에 모델 역할이 없음을 봄 · 도구 범위 새 검사 **`eval.served_shape`**(`served` 칸 키 · render id `render-7c` · `chat_line` null · 결과 줄 `think_leak` 칸) — types.toml `eval_results` 주석에 한 줄(검사 목록·record 문자열은 그대로).

### 44.5 시작 전 검사(엔진 `openai_http` 에서 더해지는 것)

| 검사 | 내용 | 실패 이름 |
|---|---|---|
| `inputs.served_no_model` | 44.2 의 모델·shots 입력 없음 · `suite` 가 봉인 tier 아님 | `input_invalid` |
| `params.served` | `model` 파라미터가 `name` 있는 등록부 항목(kind instruct · thinking · chat_template_kwargs) · scoring·thinking·받지 않는 파라미터(44.2) | `param_invalid` · `model_declaration_missing` · `thinking_cannot_be_disabled` |
| `endpoint.declared` · `endpoint.key` | env `PMODEL_ENDPOINT` 가 있고 이름 = `model.name` · 인증 변수 있음 · 프록시 환경 변수 없음 | `endpoint_not_declared` · `endpoint_key_missing` · `endpoint_unavailable` |
| **`endpoint.local_only`**(새) | 끝점 url 의 호스트가 이 기계(`127.0.0.1`·`localhost`·`::1`) — **평가 문항을 이 기계 밖으로 보내지 않음** | **`endpoint_not_local`**(새) |
| `endpoint.models` | `GET /v1/models` 의 id 에 끝점 표 `model` 이 있고 그 `max_model_len` = `max_len` | `endpoint_model_mismatch` · 닿지 못하면 `endpoint_unavailable` · 401/403 `endpoint_auth_failed` |

오류 이름 다섯(`endpoint_not_declared`·`endpoint_key_missing`·`endpoint_unavailable`·`endpoint_auth_failed`·`endpoint_model_mismatch`)은 sftgen 과 같은 이름·같은 recovery 글(사본 — `toolspec --sync-copies`). 새 이름 하나: `endpoint_not_local = { class = "config", exit = 2, recovery = "끝점 표의 url 이 이 기계가 아닙니다 — 평가 문항은 이 기계 밖으로 보내지 않습니다. 이 서버에 그 모델을 띄우고 pmodel.toml 끝점 표의 url 을 127.0.0.1 로 고친 뒤 같은 명령(밖으로 보내야 하면 사람 결정)" }`.

### 44.6 레시피 · 설정(이 회차)

- 설정: `eval.generation.engine_served: openai_http`(설계 범위 — 엔진 이름) · `eval.generation.served_ready: false`(배선 스위치 — 구현 회차 EV-srv 커밋과 함께 true, 실행 열쇠 밖) · `base_model.model_choice.reference_served: [qwen3-5-122b-a10b]`(목록 — 「끝점 참고 행」. 사람 결정 D2-0947 의 기준점 ⓑ 를 옮긴 값).
- 단계 다섯(each_model 은 한 단계에 같은 모델 이름의 배선 하나라 묶음마다 단계 — A0m 선례): `ev_ref_served_tune` · `ev_ref_served_watch_kmmlu_redux` · `ev_ref_served_watch_kmmlu_pro` · `ev_ref_served_watch_haerae` · `ev_ref_served_watch_mmlu_pro` — 각 run 하나(`each_model: {list: base_model.model_choice.reference_served, use: baseline}` → run id `qwen3-5-122b-a10b`) · `enabled_by: eval.generation.served_ready` · 잎 = A0m 과 같음(`eval.generation.scoring`·`thinking`·`bench.mcq_position`·`eval.bootstrap_n`) + `engine ← eval.generation.engine_served` → 산출 `ev-ref-served-{tune, watch-<묶음>}.qwen3-5-122b-a10b`. 다섯 단계를 `compute.network_stages` 에 더함(우리 끝점만 — 생성·판정 단계 상시 승인의 범위로 읽음, 장부 기록).
- 31B-it(§43.2 ⓐ)는 체크포인트 반입본이라 지금 경로(엔진 vllm) 그대로 — 단계 `ev_ref_upper_gemma` 실단계.

### 44.7 판 · 호환 · 실행 시점

- **판 1 그대로(더하기)**: 엔진 값·입력 꼴·bundle 선택 칸·measure 이름·검사 이름 하나가 더해질 뿐 — 다른 엔진의 경로·산출 바이트 불변. `[compat] commands` 에는 evaluate 가 이미 있음 → **커밋 조건**: ⓐ evaluate 기존 골든(EV-20 · 생성 채점 골든 — 가짜 엔진)이 같은 바이트 ⓑ `pmodel status --stage` 로 A0m·학습 산출 채점 단계 몇 개 전후 낡음 0 ⓒ eval run 이 도는 동안 커밋 금지.
- `tool.toml`: `[commands.evaluate] network = true`(spine 은 그 단계가 `compute.network_stages` 에 있을 때만 오프라인 env 를 뺌 — 다른 evaluate 단계는 그대로 오프라인 ㉠ runner `_env`) · `[engines.openai_http] image = "pmodel/infer-vllm"`(HTTP 클라이언트는 그 환경에 있는 것 또는 표준 라이브러리 — 새 의존 금지, 구현자 확인) · `engine` enum·implemented 에 `openai_http` · 오류 여섯 · measure 한 이름.
- **실행 시점**: 이 끝점은 이 서버 GPU 0~3(텐서 병렬 4)에 띄우는 서빙이라(끝점 표 주석 ㉡ `pmodel.toml`) **8장 학습과 동시에 못 돎** — 2026-12-03 확인 ㉠ 지금 내려가 있음(`/v1/models` 응답 없음). 서빙을 올린 창에서 `pmodel run ev_ref_served_tune --limit 20`(표본 — 추출 실패·think_leak·잘림 먼저) → 전체 → 감시 넷 → 승인 다섯.
- 재현성: 서버 배치에 따라 비트가 갈릴 수 있음(비결정 — 참고 행). 같은 run 을 다시 돌리면 다른 content_id 가 나올 수 있다는 것을 보고에 적음.

### 44.8 구현 회차 EV-srv(tool-builder eval — 명세 한 단락)

`params`: `engine` 에 `openai_http` · `model` 이 등록부 항목 꼴(`name`·`use`·항목 칸)도 받게(엔진 openai_http 일 때만 — 다른 엔진은 지금 꼴 그대로) · `toolspec --write`. `checks.precheck` 에 44.5 다섯 항목(끝점 검사는 sftgen `pmodel_sftgen.gencore` 의 끝점 확인을 eval 사본으로 — 공용 코드 자리 규칙대로 사본, 계열 이름 분기 없음). `genscore` 에 엔진 `openai_http` 길: 44.3 의 요청·응답 처리(render-7 messages 함수 재사용 → `render-7c`), 결과 줄·bundle `served` 칸, measure `eval.served`. `checks.postcheck` 의 `results.bundle` 예외와 새 검사 `eval.served_shape`. `tool.toml`: 44.7. **시험**(test-engineer 분리): ⓐ 가짜 끝점(로컬 HTTP 대역 — 정해 둔 응답·`reasoning_content`·`finish_reason length`·429 한 번·401) 으로 evaluate 가 299 꼴 작은 묶음을 채점 — 결과 줄 순서·추출·think_leak·truncated·재요청·`endpoint_auth_failed` ⓑ 요청 messages 바이트 = render-7 messages 바이트(같은 문항) ⓒ 시작 전 검사 음성 — 모델 입력 함께 · 봉인 묶음 · 바깥 호스트 url(예 `http://10.0.0.1:8000/v1`) → `endpoint_not_local` · `/v1/models` 이름 다름 → `endpoint_model_mismatch` · scoring 우도 → `param_invalid` ⓓ bundle·결과에 url·키 글자 없음 ⓔ 기존 엔진 골든 바이트 같음(44.7 ⓐ) ⓕ 레시피 시험 예외: `tools/eval/tests/test_eval_a0_wiring.py::test_generation_runs_read_string_thinking` 의 「engine == vllm」 단언에 끝점 단계 다섯을 예외로(또는 `engine_served` 를 허용). 어림 0.5~1 실작업일. 영향받는 도구: eval(코드) · types.toml(주석 한 줄). 선행: 없음.

### 44.9 폐포 검사

| 검사 | 결과 |
|---|---|
| ① frozen 게이트 측정값 생산자 | 새 게이트 없음 — 참고 행 |
| ② consumes 요구 ⊆ 생산자 checks | `suite`(eval_suite — pbench·eval watchsuite) 요구는 지금 A0m 과 같음 · 모델 입력 없음(부모 = suite 하나) |
| ③ 단계 그래프 | pbench/eval → eval evaluate(엔진 openai_http, 끝점) — 하류 없음 |

## 45. 구현 기록 EV-srv — evaluate 끝점 채점(엔진 `openai_http` · `render-7c`)(2026-12-03 — tool-builder · 계약 §44 · 장부 D2-0947·0950 · 계약 본문 §44 는 바꾸지 않음)

- **구현한 것**(§44.8): `params` — `ServedModel`(등록부 항목 + `name`·`use` — 중첩까지 extra 금지) · `model` = `ArtRef | ServedModel | None` · `engine` 에 `openai_http`(implemented 에도) · `toolspec --write`. 새 모듈 `served.py`(respgen 과 **같은 바이트의 사본** — 표준 라이브러리 urllib 만, 새 의존 없음: 끝점 표 env · 시작 전 검사 다섯 · 요청 몸통 · 프록시 무시 · 429·5xx·연결 오류 재요청 ≤ 3(대기 2·4·8 초) · 연속 실패 20 → `endpoint_unavailable` · 401/403 → `endpoint_auth_failed` · 400 문맥 초과 → 그 문항 `prompt_too_long` · 서버 판 `GET /version`). 새 모듈 `servedflow.py`: 시작 전 검사(§44.5 — `inputs.served_no_model`(모델·shots 입력 · 봉인 tier — 봉인이면 문항을 읽지도 않음) · `params.served`(scoring·thinking·받지 않는 batch_invariant·adapter_scale·fewshot_k · 등록부 kind·thinking·chat_template_kwargs · 생각 끄기 = template_kwarg 이고 kwargs[off_value] == false · request_fields 예약 칸) · `endpoint.*` · 지금과 같은 suite·forms·qc 검사) · 실행(render-7 messages 함수 `genscore.messages` 그대로 → 요청 · 묶음(CHUNK_V1)마다 `_partial/<key>/served/srv_{k}.jsonl` 원자적 쓰기·재개 · 결과 줄 `chat_line null`·`prompt` = 사용자 턴 글·`prompt_hash` = 요청 messages 정렬 JSON sha256·`scoring_details.think_leak` · bundle `model_content_id null`·`render{id render-7c, chat_template_sha256 null, thinking, ans_inst, ans_inst_sha256}`·`served{…}` · measure `eval.served` · 부모 = suite(·forms·qc)) · 종료 검사(`results.*`·`eval.render_matches_tier`(사용자 턴 글 = render-7 사용자 턴)·`eval.rescore`·`eval.extract_recompute`·`results.bundle`(model_content_id null · manifest 부모에 모델 역할 없음)·도구 범위 `eval.served_shape`). `checks`: `IMPLEMENTED.engine` · `Plan.served` · 엔진 `openai_http` 면 precheck 를 servedflow 로 넘김(다른 엔진 경로는 그대로) · `parents_of` 끝점이면 모델 없음 · postcheck 갈래와 measure 요구(`eval.served` 는 끝점 묶음만). `cli.run_evaluate`: 끝점이면 캐시 확인 뒤 servedflow. `tool.toml`: 머리 주석 · `[commands.evaluate] network = true` · `[engines.openai_http]` · produces postcheck 에 `eval.served_shape` · 시작 전 항목 여섯 · measure 한 줄 · 오류 여섯 · 생성된 `[parameters]`.
- **types.toml**: 바꾸지 않음 — `eval_results` 주석에 계약 회차가 이미 「끝점 채점」 줄을 적어 둠(검사 목록·record 문자열 그대로).
- **설계 범위 안의 결정**(장부 기록 요청): (가) 길이 초과는 끝점의 HTTP 400(문맥 길이 초과 글)으로 판정 — 서버의 틀·토크나이저로 센 값이라 미리 세지 않음. 그 문항은 결과 줄 없이 `dropped_items`(사유 `prompt_too_long`)·`eval.ledger.dropped.prompt_too_long`(지역 엔진과 같은 칸) (나) 요청 하나가 재요청 셋을 다 쓰면 그 자리에서 `endpoint_unavailable`(끝 코드 1 — 다 쓴 묶음은 부분 산출에 남아 같은 명령이 이어 받음). v1 처럼 실패를 오답으로 섞지 않음 (다) `eval.determinism` = `{engine: openai_http, rule: 전송 판, ok: false, reason: 「끝점 서버 배치에 따라 비트가 갈릴 수 있음(비결정 — 참고 행)」}` · `eval.peak_gpu_mb` null (라) `eval.generation` 은 같은 셈에 `render` 칸만 `render-7c`(engine 칸 = {name, openai_http 판, server 판}) (마) `served.engine_version` = 서버 `GET /version`(url 끝 /v1 앞 뿌리)의 `version` — 닿지 못하면 null (바) 동시 요청 = 끝점 표 `max_concurrency`(기계 값 — 열쇠 밖) (사) 생성 상한은 생각 끔 `GEN_MAX_V1`(2048) 하나.
- **계약과 다를 수 있는 점**(contract-designer — 고르지 않음): ① §44.4 「measure `eval.served` — 다른 엔진은 null」은 따르지 않고 **다른 엔진의 measures 에는 이름이 없음**(eval.adapter 선례) — 시험 EV-20(`test_eval_forms::test_ev20_without_forms_bytes_unchanged_and_no_new_keys`)이 「새 measure 이름이 없음(null 칸도 없음)」을 단언하고, measures 를 바꾸면 기존 생성 채점 골든(`measures_sha`)도 갈림. 선택지 (a) 계약 문안을 「없음」으로 (b) null 을 넣고 EV-20·생성 골든 기대값을 바꿈 (c) 그대로 ② §44.5 `endpoint.declared` 의 「이름 = model.name」은 끝점 표 env 에 등록부 이름 칸이 없어 spine 이 그 이름의 env 만 넘기는 것으로 갈음 ③ 오류 `endpoint_not_local` 글이 respgen 에서도 「평가 문항은…」(respgen §28.6 이 「eval §44.5 와 같은 글」) — respgen.md §29 ① 과 같은 질문.
- **바이트 불변 증거**(§44.7 ⓐ ㉠): 기존 골든 그대로 — EV-20(우도 닫힌 책: results·bundle(derivation_key 뺌)·params_hash·measures 이름) · 생성 채점(`test_eval_adapter::test_generation_bytes_unchanged_without_adapter` — results·bundle(derivation_key 뺌)·measures(시간 뺌) 해시) · probe·held·trainblock 골든. 끝점 갈래는 엔진 값이 다를 때만 타므로 다른 엔진의 본문(`params_for_identity`)·parents·bundle·measures 는 그대로.
- **시험**(㉠ 2026-12-03 — 새 `tests/test_eval_served.py` 4): 종단(가짜 끝점 — 요청 messages 바이트 = render-7 messages · 모델·온도·상한·씨앗·n · chat_template_kwargs · 인증 머리 · 429 재요청 1 · reasoning_content → think_leak(답은 content 에서) · finish length → truncated · 400 → prompt_too_long 빠짐 · 결과 줄 순서 · bundle served·render-7c·model_content_id null · 부모 suite 하나 · 산출에 url·키 글자 없음 · 종료 검사 통과) · 종료 검사 음성 둘(think_leak 칸 지움 → eval.served_shape · model_content_id 채움 → results.bundle) · 시작 전 검사 음성 열하나(모델 입력 · 우도 scoring · thinking on · batch_invariant · 끌 수 없는 생각 · 키 없음 · 끝점 표 없음 · 바깥 주소(끝점 요청 0) · /v1/models 이름 다름 · 401 · 봉인 묶음(문항 요청 0)) · served.py 두 사본 바이트 같음. eval 전체: 아래 보고의 수.
- **실행 시점**(§44.7): 끝점(GPU 0~3 서빙)이 지금 내려가 있음 — 서빙을 올린 창에서 `pmodel run ev_ref_served_tune --limit 20` 이 첫 실측. 같은 run 을 다시 돌리면 서버 배치 탓에 다른 content_id 가 나올 수 있음(참고 행).
- **v1 에서 가져온 것/버린 것**(D2-0054 — v1 `tools/harness/generation.py` `OpenAIChatGen` ㉠): 가져옴 — 사용자 턴 하나를 user 메시지로 · `chat_template_kwargs` 를 다른 칸이 덮지 못하게(v1 D-0806) · 생각 칸으로 간 출력을 따로 셈(v1 D-0780 → `think_leak`) · `finish_reason length` 셈. 버림 — 전송 실패를 None(추출 실패 → 오답)으로 섞기 · 환경 프록시를 따르는 `urlopen` · 끝점 주소 제한 없음 · `chat_template_kwargs` 를 `enable_thinking` 기본값과 합치기(→ 등록부 값 그대로 — 끄기 조건은 시작 전 검사가 봄).

## 46. 구현 기록 EV-ctx — 지역 vLLM 엔진의 문맥 상한·동시 처리 수 파라미터(2026-12-03 — tool-builder · respgen 선례 RG-ctx respgen.md §31 · 장부 D2-0961~0963 · 계약 본문 §27·§42 는 바꾸지 않음 — **계약 보완 요청**: 아래 46.1 의 뜻·거부 조건을 contract-designer 가 계약 표에 확정)

### 46.1 파라미터(계약 보완 요청)

| 이름 | 꼴 | 뜻 |
|---|---|---|
| **`engine_max_model_len`**(새 · evaluate 생성 채점·adaptercheck · 선택) | int ≥ 1 · null | 지역 vLLM 엔진의 문맥 상한(`vllm.LLM(max_model_len=값)`). **null = 모델 config 값 그대로 — resolved params 본문에서 빠지고 엔진 init 요청에도 칸이 없음**(기존 run 의 열쇠·바이트 불변). ← config `eval.generation.reference_upper_engine.max_model_len`(31B 기준점 `ev_ref_upper_gemma` 다섯만) |
| **`engine_max_num_seqs`**(새 · 같은 자리 · 선택) | int ≥ 1 · null | 엔진 배치 = `vllm.LLM(max_num_seqs=값)` = 호출마다 넣는 문항 수(지금 규칙 「max_num_seqs = 배치」 그대로). **null = `GEN_BATCH_V1`(64) — 본문에서 빠짐**. 주면 결정 조건 `eval.determinism.batch`·`eval.generation.batch` 가 그 값(실제 엔진 배치). ← `…reference_upper_engine.max_num_seqs` |

- **시작 전 거부**(`param_invalid` — 새 검사 이름 없음): evaluate `params.schema` ① 우도 채점(engine hf)에 둘 중 하나라도 줌 ② `engine_max_model_len` < 출력 상한 + 1(생각 끔 2,049 · 켬 4,097). 끝점 채점(engine `openai_http`)은 `params.served`(서빙 쪽 값을 씀 — `batch_invariant`·`adapter_scale` 과 같은 목록). adaptercheck 는 `adaptercheck.params_consistent`(하한 2,049 — 받는 칸에 둘을 더함, 다른 명령은 지금처럼 「받지 않는 칸」).
- **생성 전 거부**(실행 중 `param_invalid` · item `params.schema`/`adaptercheck.params_consistent`): 렌더 프롬프트 토큰은 엔진의 토크나이저로만 셀 수 있으므로, 엔진을 띄워 렌더·셈한 뒤 **모델 config 상한으로 남긴 문항**(지금 규칙 `prompt_too_long` 그대로) 가운데 `프롬프트 + 출력 상한 > engine_max_model_len` 인 문항이 하나라도 있으면 생성 전에 멈춤(글에 필요한 토큰 수). 문항을 몰래 더 빼지 않음 — 상한을 주든 안 주든 결과 줄은 같거나 실행이 멈춘다.

### 46.2 바뀐 것

`params`(맨 끝 두 칸 · `toolspec --write`) · `checks.ENGINE_CTX_KEYS`·`params_for_identity`(null 빼기) · `genflow`(`ctx_findings` 시작 전 · `ctx_overflow` 생성 전 · `engine_batch` · `_engine` 두 갈래(병합·비병합 LoRA)에 전달 · `gen_measure.batch`) · `servedflow`(받지 않는 목록) · `adapterflow`(`OPT_KEYS` · `identity_params` 는 값이 있을 때만 · 하한 · 생성 갈래 전달과 생성 전 검사 — 우도 갈래 hf 는 그대로) · `engines/vllmgen.py`(`VllmGenerator(max_model_len=)` → init 요청 칸 · 작업 프로세스 `vllm.LLM(..., **lora_kw, **ctx_kwargs(req))` — 기존 인자 그대로, respgen 과 같은 이름·규칙의 `ctx_kwargs`) · `tool.toml`(머리 주석 · 생성된 `[parameters]` — [compat]·contract_version 그대로) · config `eval.generation.reference_upper_engine`(두 잎) · 레시피 `ev_ref_upper_gemma` 다섯 run 의 `params_from_config` 두 줄(다른 run 은 그대로) · pmodel-testing `test_p1_close_te.py` `READ_NEW_KEYS` 두 줄(`eval.generation` 이 선언 집합에서 한 키로 접혀 있어 RG-ctx 와 같은 자리).

### 46.3 증거(㉠ 2026-12-03, CPU)

- 시험: eval 전체 `-m "not gpu and not network"` 396 통과 · 27 건너뜀 · 실패 2(`test_eval_a0_wiring` 두 건 — 고치기 전 HEAD 사본에서도 같은 2건 실패, 386 통과: 이 회차와 무관한 기존 실패 — `ev_ref_think_gemma` 의 thinking "on"). 새 `tests/test_eval_ctx.py` 10 — `ctx_kwargs` · 작업 프로세스 `vllm.LLM` 인자 글 대조 · init 요청 칸 집합(없으면 이 판 전 여덟 칸 그대로 · 있으면 `max_model_len`·batch 32·결정 조건 batch 32) · 정체성 null 빼기(evaluate·adaptercheck) · `ctx_overflow` 경계 · 시작 전 거부(낮은 값 둘·우도 둘·0) · 끝점 거부 둘 · 가짜 엔진 종단(상한 100,000 이면 results·bundle(derivation_key 뺌)·measures 가 생성 골든과 같은 해시이고 params_hash 만 다름 · 배치 32 면 `eval.generation.batch` 32·results 같음 · 2,049 면 생성 전 param_invalid·산출 없음).
- **골든**: 생성 골든(`test_eval_adapter::test_generation_bytes_unchanged_without_adapter`)·EV-20(`test_eval_forms`)·probe·held·served 골든 그대로 통과. **음성 대조**(사본에서 — 모두 되돌림): ① 본문 null 빼기를 끊으면 생성 골든·EV-20·새 시험 둘이 깨짐 ② 작업 프로세스 `**ctx_kwargs(req)` 를 지우면 인자 글 대조가 깨짐 ③ 생성 전 검사를 끄면 종단 시험이 깨짐(가짜 엔진은 상한을 지키지 않아 조용히 생성됨 — 그래서 도구가 따로 봄) ④ 끝점 목록에서 빼면 끝점 거부 시험이 깨짐.
- **계획 대조**: 고치기 전 HEAD `git archive` 사본과 이 소스에서 레시피 eval 단계 run 784 의 계획 params 가 `ev_ref_upper_gemma` 다섯의 두 칸만 다름(run_key 는 소스 지문이 들어 계획이 서는 run 이 모두 바뀜 — [compat] 이 끝난 산출을 덮음). `pmodel status --stage … --json` 열 단계(`ev_ref_upper_gemma`·`ev_ref_think_gemma`·`a0_gen_tune`·`a0m_gen_tune`·`a0m_gen_watch_mmlu_pro`·`ev_adapter_check_gemma`·`ev_sft_pilot_it_adapter_gemma`·`ev_sft_alpha_it_gemma`·`ev_ref_served_tune`·`baseline_tune_zero`) 전후가 루트 경로 글자만 빼면 바이트 같음 — 새 낡음 0(`ev_adapter_check_gemma` 는 고치기 전에도 「낡음: 코드 판 변경」 — adaptercheck 는 [compat] 목록 밖이라 이전 회차부터 그대로).

### 46.4 31B 한 장 어림(㉠ 기록에서 읽음 · 셈)

- respgen 31B 교사 기록 `output/_runs/respgen_selfrw_gemma/pick5_rej31b/attempt_00N/stdout.log`(같은 모델·A100 80GB 한 장·vLLM): 요청 하나에 필요한 KV = 262,144 → 33.29GiB(여유 11.84) · 32,768 → 15.79(여유 13.15) · **16,384 → 13.76(여유 13.15 — 배치 256, attempt_003 / 여유 13.39 — 배치 32, attempt_004: 둘 다 실패, 필요량 같음)** · vLLM 어림 최대 길이 15,648~15,936 · **10,240 → 적재됨**(attempt_005 — KV 15,933 토큰, 10,240 요청 동시 1.56배). 곧 배치(max_num_seqs)는 요청 하나의 KV 필요량을 바꾸지 않았다 — 조율자 브리프의 「16,384·배치 32」 는 이 기록으로는 한 장에 들지 않는다.
- eval 이 담아야 할 길이: 12B-it 생성 채점 다섯 묶음(A0m — 같은 Gemma-4 계열)의 결과 줄 렌더 프롬프트를 31B 토크나이저로 센 최대(글은 보지 않고 수만) — tune 659 · HAE-RAE 636 · KMMLU-Pro 1,189 · KMMLU-Redux 436 · MMLU-Pro 1,509 토큰(+BOS 1 포함) → + 출력 상한 2,048 = 최대 3,557.
- 그래서 config 값은 **10,240**(적재 실측이 있는 값 · 필요 3,557 의 약 2.9배 여유)으로 둠 — 조율자 지시 16,384 와 다름(보고). 배치는 지시대로 32(적재에는 영향 없음 — KV 풀 약 1.6만 토큰이 동시 처리의 실제 한계라 처리량은 배치보다 KV 풀이 정함). 실엔진 적재는 GPU 회차에서 처음 확인.

### 46.5 설계 범위 안의 결정 · 남은 물음

- **결정(장부 기록 요청)**: (가) 거부는 새 검사 이름 없이 기존 항목(`params.schema`·`params.served`·`adaptercheck.params_consistent`) (나) 동시 처리 수는 새 엔진 인자가 아니라 **엔진 배치 자체**(max_num_seqs 와 호출 크기 둘 다) — 「max_num_seqs = 배치」 규칙과 결정 조건 기록(`batch`)을 그대로 지키려고 (다) 렌더 길이 하한은 시작 전에는 출력 상한 + 1 만, 실제 길이는 생성 전 검사(엔진 토크나이저로만 셀 수 있음) — 넘는 문항을 `prompt_too_long` 으로 빼지 않고 멈춤(상한이 결과를 바꾸지 않게) (라) 엔진 기록·bundle 에 새 칸 없음(값은 resolved params 에, 배치는 이미 기록됨) (마) adaptercheck 도 같은 두 칸(값이 있을 때만 본문) — 레시피 adaptercheck run 은 주지 않음.
- **계약 질문(contract-designer — 고르지 않음)**: ① 46.1 을 계약 표(§27.2 생성 채점·§42 adaptercheck)에 올릴지 ② 비병합 채점이 쓰는 `adapter_check` 산출이 같은 엔진 값(배치·문맥 상한)에서 지어졌는지 대조할지 — (a) 대조 안 함(지금 — 배치 불변 모드라 값이 결과를 바꾸지 않는다는 전제) (b) `edges` 에 대조 더함 (c) adaptercheck 에서는 받지 않음 ③ respgen 교사 모드처럼 「엔진 메모리 자기 어림」 시작 전 검사(D2-0963 안건)를 eval 에도 둘지.
- **v1 에서 가져온 것/버린 것**(D2-0054 — v1 `tools/harness/serve_local.py`·`tools/gate_reproducibility.py` ㉠): 가져옴 — 문맥 상한·동시 처리 수를 엔진에 명시하는 인자(`gate_reproducibility` 의 `max_model_len`·`max_num_seqs`). 버림 — 코드 안 숨은 기본값(`serve_local` 의 16,384) → null = 모델 config·도구 상수, 값은 config 잎.

### 44.9 사람 결정(2026-12-04, D2-0983) — `endpoint.local_only` 검사 폐지
사람 정정: 「평가 문항·학습 기록을 이 기계 밖으로 보내지 않는다」는 **GitHub 저장소에 올리지 않는다**는 뜻이며, 외부 추론 끝점 호출을 막는 규칙이 아니다. 따라서 §44.5 의 `endpoint.local_only`(오류 `endpoint_not_local`)는 검사하지 않는다(오류 이름은 호환을 위해 표에 남김). 끝점 표(`pmodel.toml`)의 url 은 외부 주소여도 되고, `max_len` 은 그 끝점의 값과 같아야 한다(precheck `endpoint_model_mismatch` 유지). 시험 `test_eval_served.py`·`test_served_scoring_contract.py` 의 바깥 주소 거부 경우는 제거.

## 47. 생각 켬 참고 채점 보완 — 출력 상한 파라미터 `think_max_new` · 생각 칸 분리 추출 `think-split-1`(2026-12-04 · contract-designer · 설계 정본 `docs/plan/2026-12-03_redesign-google-pipeline.md` §10.5 S5-2 · D2-0967 설계자 안건 · D2-0992 — 구현 회차 EV-think 대기 · 이 절이 §27.6 과 겹치면 `thinking = on` 일 때만 이 절이 이김)

> 근거: ㉡ D2-0967(12B-it 생각 켬 299 — 상한 4,096 에서 정확도 53.5% · 답 추출 실패 27.1% · 생성 잘림 34.4%, 형법 잘림 52.8%) · §43.1 「해석 주의」(㉠ `extract-2` 의 생각 지우기 `strip_thinking` 은 `<think>…</think>` 만 — Gemma-4 의 생각 칸 `<|channel>thought … <channel|>` 은 엔진이 특수 토큰을 글에서 빼면 생각 글이 답 앞에 그대로 남고, 생각 중 잘린 응답은 생각 안 초안 「답:」이 잡힐 수 있음) · 조사 §3(Gemma 생각 칸 꼴 ㉡) · respgen.md §34(같은 분리를 학습 자료 쪽이 씀). **참고 행 전용** — 평가 정본(생각 끔 · D2-0579 [6])·관문·멈춤 기준·모델 고르기는 그대로.

### 47.1 출력 상한 파라미터 `think_max_new`

- 꼴: int ≥ 1 · null(evaluate · 생성 채점). `thinking = on` 일 때만 받음(끔이면 `param_invalid`). **null = 지금(`GEN_MAX_THINK_V1 = 4,096` — resolved params 본문에서 빠짐, 끝난 `it_think_tune` 열쇠·바이트 불변)**. 값이 있으면 생성 요청 max_tokens = 값 · `bundle.gen_config.max_tokens` 에 실값.
- 문맥 대조: `engine_max_model_len` 을 준 run 은 §46 의 거부(남긴 문항의 렌더 프롬프트 + 출력 상한 > 값 → 생성 전 `param_invalid`)에서 출력 상한 = 이 값. 주지 않은 run 은 모델 config 문맥이 위 한계(12B 지시 모델은 충분 — 표본에서 기동 확인).
- 값(설정 — 기계 값, 참고 측정): **12B-it 16,384**(㉡ 4,096 에서 잘림 34.4% → 넷 배 — 표본 `--limit 20` 의 잘림 몫이 5% 넘으면 조율자에게 보고) · **31B-it 8,192**(㉠ 한 장 문맥 10,240(`eval.generation.reference_upper_engine.max_model_len`) − 렌더 프롬프트 최대 ㉠ 1,509(MMLU-Pro, §46 설정 주석) = 8,731 안 · 299 는 그보다 짧음).

### 47.2 생각 칸 분리 추출 `think-split-1`

1. `thinking = on` 인 생성에서 엔진은 출력 **토큰 id** 를 모델의 생각 칸 짝(토크나이저 선언 `tokenizer_config.json` 의 soc·eoc — Gemma-4 `<|channel>`·`<channel|>`)으로 가른 뒤 디코드한다(respgen `split_channel` 과 같은 규칙 — 공용 사본): 칸 밖 글 = **답 글**, 칸 안 글 = 생각 글.
2. 답 추출(`extract-2` → `extract-1` 대체 — §27.2 그대로)은 **답 글만** 읽는다. 닫히지 않은 생각 칸(상한에서 잘림)이면 답 글 = 칸 앞 글뿐(보통 빈 글) → 추출 실패(생각 안 초안 「답:」을 잡지 않음 — 이것이 고침의 뜻). 생각 칸이 둘 이상이면 칸 밖 글을 이어 답 글로(셈 `multi`). 짝 선언이 없는 모델(Qwen 꼴)은 지금처럼 글 안 `<think>` 지우기만.
3. **저장 범위**(〔plan-reviewer 재검토 20261204T075656Z ①〕 — 생각 글은 문항 글을 되풀이하기 쉬워 2026 기출 본문 기록 금지(AGENTS.md 보존 규칙)·봉인 읽기 금지(D2-0691·0692)와 부딪침):

   | 묶음 | 결과 줄 `model_output` | 생각 글 원문 | 남기는 것(생각 쪽) |
   |---|---|---|---|
   | **보호 대상 다섯** — 개발 299(`suite-tune-v0`) · 동결 개발 505(`suite-tune-pool-v0`) · 봉인 418(`suite-final-heldout-v01`) · 봉인 996(`suite-final-aux-v01`) · 보조 1,000(`suite-scored-v01`) | 답 글만(지금 생각 끔 결과와 같은 칸·같은 정책 — 이 절이 넓히지 않음) | **어디에도 저장하지 않음**(결과 줄 · `logs/` · `raw20-2` 원 출력 20(§37) · 오류 메시지 모두) | 결과 줄 `scoring_details.think{closed, unclosed, multi, thought_tokens, truncated, extract_reason}`(문항마다 — 수·참거짓·사유 이름만 · 생각 켬 run 에서만 칸이 생김, 생각 끔 결과 바이트 불변) |
   | 그 밖(감시 넷 등 공개 벤치) | 답 글만 | 저장하지 않음(같은 규칙 — 묶음마다 규칙을 갈라 실수할 길을 두지 않음) | 위와 같음 |

   생각 글은 메모리에서 토큰 수·닫힘을 센 뒤 버린다. `raw20-2` 의 원 출력 20 은 답 글만 담는다(생각 켬 run). 이 판정의 재료 = 묶음 `suite.json` 의 이름·tier(보호 대상 이름 목록은 계약 상수 `PROTECTED_SUITES_V1` — 위 다섯 · 봉인 tier 는 이름과 무관하게 언제나 보호).
4. **생각 끔 결과는 바이트 그대로** — 생각 끔 출력에는 생각 칸 토큰이 없다(빈 칸은 프롬프트 쪽 생성 머리에 있음 ㉠ 채팅 틀 384~386줄). 골든 시험이 증거.
- measure **`eval.generation.think`**(생각 켬 run 만 — 끔이면 이름 자체 없음): `{rule: "think-split-1", max_new, closed, unclosed, multi, thought_tokens{p50, p90, max}, answer_tokens{p50, p90, max}, extract_fail_unclosed(추출 실패 가운데 닫히지 않은 칸)}` · `thought_text_stored: false`(언제나 거짓 — 사후 검사 `think.no_thought_text` 가 결과 줄·logs·원 출력 20 에 생각 칸 글이 없음을 다시 봄: 엔진이 돌려준 생각 칸 토큰 열을 디코드한 글의 앞 64자 해시가 산출 어느 파일에도 없음 — 해시는 메모리에서만). 문턱 없음. `eval.generation.overall.truncated_rate` 는 그대로 병기.

### 47.2b 두 변경(상한 · 추출 규칙)의 기여 가르기 — 같은 생성의 접두 진단 `think-diag-1`(〔plan-reviewer 재리뷰 20261204T080351Z 「빠진 것」·대안 채택〕)

- **왜**: 끝난 `it_think_tune`(상한 4,096 · 옛 추출 — 잘림 34.4% · 추출 실패 27.1% ㉡ D2-0967)과 새 `it_think16k_tune`(상한 16,384 · `think-split-1`)을 견주면 상한과 추출 규칙이 함께 바뀌어 어느 쪽이 얼마를 바꿨는지 가를 수 없다.
- **방법**(추가 생성 없음): 긴 출력을 한 번만 생성하고, 같은 생성의 **처음 N 출력 토큰 접두**(N = 파라미터 `think_diag_prefix` — 4,096)를 메모리에서 잘라 「짧은 출력」으로 본다. 탐욕·배치 불변 생성이면 상한 4,096 으로 따로 돌린 출력과 그 접두가 같다(배치 불변이 꺼진 run 이면 이 진단을 하지 않고 measure 칸을 null — 「배치 불변 아님」).
- **세 판정**(문항마다 메모리에서): ⓐ 접두 + **옛 추출**(생각 칸 분리 없이 특수 토큰을 뺀 글에 지금 `extract-2` → `extract-1`) ⓑ 접두 + **새 추출**(`think-split-1`) ⓒ 긴 출력 + 새 추출(= 결과 줄의 판정).
- **measure `eval.generation.think_diag`**(이 파라미터를 준 run 만): `{rule: "think-diag-1", prefix_tokens, batch_invariant, rule_change{extract{ok→ok, ok→fail, fail→ok, fail→fail}, correct{…같은 넷}}(ⓐ→ⓑ — 추출 규칙만 바꾼 효과), cap_change{extract{넷}, correct{넷}}(ⓑ→ⓒ — 상한만 늘린 효과), prefix_unclosed(접두에서 생각 칸이 안 닫힌 수)}`. **건수만** — 원문·생각 글·문항 id 별 목록 없음(47.2 ③ 저장 범위 그대로).
- 파라미터 `think_diag_prefix`(int ≥ 1 · null — null 이면 본문에서 빠짐): `thinking = on` 이고 `think_max_new` > 값일 때만 받음(아니면 `param_invalid`). ← config `eval.generation.think_ref.diag_prefix_12b`(4,096 — 끝난 run 의 상한과 같은 값). 표본 `--limit 20` 에서도 같은 measure 가 나와 표본 단계에서 먼저 봄.

### 47.3 레시피 · 설정(이 회차 — 배선)

- 단계 `ev_ref_think_gemma` 에 새 run 둘(끝난 `it_think_tune` 은 그대로): **`it_think16k_tune`**(12B-it · `think_max_new` ← `eval.generation.think_ref.max_new_12b` · `think_diag_prefix` ← `eval.generation.think_ref.diag_prefix_12b`(47.2b) → `ev-ref-think16k-tune-gemma-4-12b-it`) · **`upper_think_tune`**(31B-it · `think_max_new` ← `eval.generation.think_ref.max_new_31b` · 문맥·동시 처리 수 = `reference_upper_engine` 잎 → `ev-ref-upper-think-tune-gemma-4-31b-it`). 둘 다 **`enabled_by: eval.generation.think_ref.ready`(false — EV-think 전에는 도구가 `think_max_new` 를 몰라 거부)**. 31B 생각 켬 299 는 교사 생각 켬 갈래(respgen.md §34)의 교사 자격 참고 행.
- 설정 새 잎 넷(`config/eval.yaml` `eval.generation.think_ref` — cf1 선언 `eval.generation` 한 키로 접힘): `max_new_12b: 16384` · `max_new_31b: 8192` · `diag_prefix_12b: 4096` · `ready: false`.

### 47.4 구현 회차 EV-think(tool-builder eval — 명세 한 단락)

파라미터 `think_max_new`(null 빼기 · 끔이면 거부) · `think_diag_prefix`(47.2b — 접두 진단 · 옛 추출 함수는 지금 함수 그대로 부름) · `genflow` 의 상한 자리(지금 `GEN_MAX_THINK_V1` 고정 두 곳 — 138·195줄 ㉠) · 문맥 대조 · 엔진 `vllmgen` 이 생각 켬일 때 토큰 id 를 돌려받아 `think-split-1` 로 가름(짝 = 토크나이저 선언 · 공용 사본) · `genscore` 추출이 답 글을 받음 · measure `eval.generation.think` · tool.toml(`[parameters]` · measure 한 줄) · `[compat]`(끔 결과·`think_max_new` 없는 켬 결과의 바이트 — 골든; 켬 결과는 `think-split-1` 로 추출이 바뀔 수 있어 끝난 `it_think_tune` 은 「참고 — 옛 추출」로 남기고 다시 돌리지 않음). **시험**(test-engineer 분리): 생각 글 저장 없음(가짜 생각 글에 표지 문자열을 넣고 산출·logs 전체를 훑어 0 건 — 음성 대조: 저장 손잡이를 켜면 사후 검사 실패) · 보호 대상 묶음 이름 표 · 가짜 엔진 — 닫힌 칸 + 답 글 「답: ③」 → ③ · 닫히지 않은 칸 안 「답: ②」 → 추출 실패(지금 규칙이면 ② 로 잡히던 음성 대조) · 칸 둘 → multi 셈 · 끔 골든 바이트 같음 · `think_max_new` 가 끔과 함께 오면 param_invalid · 문맥 대조 경계. 어림 반나절. 영향받는 도구: eval(코드).

### 47.5 폐포 검사

① 새 게이트 없음(참고 행) ② 입력 = 지금 기준점 run 과 같은 `suite`·`model`(요구 변경 없음) ③ ckpt import → eval evaluate(참고 행 — 받는 단계 없음).

## 48. 다섯 평가 몫 지문 목록 생산자 — 새 명령 `leakprint`(2026-12-04 · contract-designer · 설계 §10.1 S1-7 · §10.7 지적 1 · plan-reviewer 재리뷰 20261204T075656Z 「빠진 것」·20261204T080351Z ④ · 받는 쪽 = `docs/tools/mix.md` §54(mix 판 15 `ndb-1`) · `docs/tools/rl.md` §3.1 — 구현 회차 EV-leak 대기)

> 근거: 차단 대상 = 개발 299 · 동결 개발 505 · 봉인 418 · 봉인 996 · 보조 1,000(§10.7 지적 1 — S1 생성·S2 담금질·S4 프롬프트가 **같은 지문 목록**) · 봉인·개발 기출 글 읽기 금지(D2-0691·0692 — 에이전트가 읽지 않음, 도구도 글을 산출에 싣지 않음) · pbench 판 6 근접 색인 `overlap_index`(pbench.md §20.3 ⑨ — 봉인 셋의 해시 색인, 승인 산출 ㉠ `near-index-v01` v2 = `7c231ef9215f` · 항목 ㉠ final_heldout 418 · final_aux 996 · scored 1,000) · §21(trainblock — 열린 묶음 문항으로 차단 목록을 내는 선례). 이 명령이 있는 까닭: 봉인 셋은 이미 해시 색인이 있으나 **열린 개발 몫 둘(299·505)은 색인이 없고**, 봉인 도구 pbench 는 고치지 않는다 — 열린 묶음은 eval 이 읽을 수 있다(§21 선례).

### 48.1 입력 · 산출

- 입력: `near_index`(pbench `overlap_index` — 봉인 셋 · 제어 입력, 봉인 묶음을 열지 않음) · `suites`(열린 개발 묶음 둘 — `suite-tune-v0`(299) · `suite-tune-pool-v0`(505) · 봉인 tier 를 주면 `input_invalid`). 레시피는 셋 모두 **`@v<N>` 고정**(승인 판이 바뀌면 새 목록 판을 일부러 만듦).
- 산출 역할 `leak_list` · 새 타입 **`eval_leak_fingerprints`**(초안 — 구현 커밋에 types.toml·tool.toml): files `list.json` · `items/shard_{idx:06d}.jsonl.zst`. 줄 = `{part, eval_ref, len_norm, exact_key, bands[]}`(near_index 줄 꼴 + 몫 이름 — **글·보기·정답 칸 없음**). `list.json` = `{rule: "leakprint-1b"(〔§52 ② — 열린 몫 식별식·원 질문 길이 바뀌어 판을 올림 · 옛 값 "leakprint-1" 목록은 받는 쪽이 거부〕), rules{tmpl, norm, shingle, bands, rows}(near_index 의 index.json rules 와 바이트 같음), near_dup{…}(짧은 글 문턱 — **출처 = 그 near_index 를 지은 pbench 실행의 resolved_config `params.near_dup`** 그대로 · 받는 쪽 mix `ndb-1`·respgen `qverify`·rl 은 이 칸을 읽고 설정 잎을 따로 읽지 않음 — §50 ②·⑤), parts{<몫>: {suite, source_content_id, items, expected}}}`. **줄의 `eval_ref` = `sha256(item_unit_id(문항))` 앞 12자**(열린 몫 — 봉인 몫은 near_index 줄 그대로, 그 줄도 같은 함수로 지어짐).
- **타입 설명(문안 — types.toml 주석 고침은 EV-leak2 구현자 몫)**: `[types.eval_leak_fingerprints]` 주석의 「열린 몫 eval_ref = sha256(문항 id) 앞 12자」 → 「`sha256(item_unit_id(문항))` 앞 12자(pbench `final.item_unit_id` — 외부 문항 `record:` + id)」 · `leak.fields` 의 list.json 키 집합 `{rule, rules, parts}` → `{rule, rules, near_dup, parts}`(EV-leak2 가 검사·주석을 함께 고침).
- **몫 이름과 기대 수**(계약 상수 `LEAK_PARTS_V1` — 이름의 정본은 이 표, rl.md §3.1 이 가리킴): `dev_299` ← 열린 `suite-tune-v0` · `frozen_dev_505` ← 열린 `suite-tune-pool-v0` · `sealed_418` ← near_index `suite = final_heldout` · `sealed_996` ← `final_aux` · `aux_1000` ← `scored`. 기대 수 = 299 · 505 · 418 · 996 · 1,000(설계 §10.7 의 몫 크기 · 봉인 셋은 ㉠ 승인 색인 항목 수와 같음).
- **이 목록으로 하는 판정**은 받는 쪽 mix §54.1 의 `ndb-1` 하나(= 봉인 도구 `final_gen` 의 근접 판정 `gen.near_human` 공용 사본 — 완전 일치 열쇠, 또는 밴드 일치 ≥ 3 이고 길이 비 ≥ 0.5 · 짧은 글은 완전 일치만). 지문만으로는 정확 Jaccard 를 셀 수 없으므로 이 목록을 쓰는 어느 계약도 Jaccard 문턱을 판정으로 적지 않는다. 이 명령은 목록의 **완전성**만 보증하고(48.2 ③), 학습 기록 쪽 적중 0 은 그 학습 자료를 최종으로 짓는 mix 명령이 보증한다(mix §54.1 표).
- **판 식별자** = 이 산출의 `content_id`(spine). **칸 이름 `content_id` 와 몫별 `source_content_id`·`items`·`expected` 가 정본**(rl.md §3.1 등 받는 쪽이 이 이름을 따름 — 바꾸지 않음). **소비자(respgen 교사 문제 생성(`qgen` — 판 5) · mix `near-allow`(교사 응답 혼합의 허용 집합 — overlay 는 그 머리의 값을 이어 적음) · mix `blend-relevance`(담금질 문답) · mix `sft`·`sft-instruct-start` · mix `rl` · rl)는 받은 목록의 `content_id` 를 자기 산출 머리(manifest 의 resolved_config 입력 참조 + measure 의 `list_content_id`)에 적고, 한 학습 사슬(S1·S2·S4) 안의 모든 소비자 값이 서로 같아야 한다** — 같은지 보는 자리: rl 은 `edges.leak_list_same`(rl.md §3.1) · 나머지는 레시피 폐포 시험(모든 `leak_list` 참조가 같은 `@v<N>` 문자열 — mix.md §54.1 ⓒ).

### 48.2 규칙 `leakprint-1`

1. 열린 몫: 묶음의 **모든 문항**을 pbench `final` 이 near_index 를 지을 때와 **같은 대조 글**(줄기 + 정렬한 보기 — `near.compose` · 문항 열쇠 `FN.compare_key` 의 객관식 꼴)과 같은 규칙(`tmpl` 틀 문구 떼기 · `norm-1` · 글자 5-그램 · MinHash 밴드 16 × 4 — 값은 near_index `index.json` 에서 읽음)으로 `{eval_ref = sha256(item_unit_id(문항)) 앞 12자 — pbench `final.item_unit_id` 공용 사본(외부 문항 = `record:` + id · §50 ④ — §48.2 ③ 기대 집합과 같은 함수), len_norm, exact_key, bands}` 를 짓는다. 함수는 pbench 함수의 **공용 사본**(봉인 도구는 고치지 않고 읽기만 — 사본 sha 대조 시험). **정규화·틀 떼기·MinHash 의 정본 = pbench 소스**(`tools/pbench/src/pmodel_pbench/` norm·mhash·qaunits·near·gen·final) — eval `nearcopy/` 는 그 사본이고 소스 sha256 을 pbench 출처와 대조함(§49 · §50). 문항 글은 메모리에서만.
2. 봉인 몫: near_index 줄을 몫 이름만 붙여 그대로 옮김(다시 짓지 않음 — 봉인 묶음을 열지 않음).
3. **전수 집계 검사**(시작 전·종료 둘 다 · 실패면 산출 없음): 몫마다 ⓐ **`eval_ref` 집합 일치** — 입력 쪽 집합(열린 몫 = 묶음 문항마다 **`sha256(item_unit_id(문항))` 앞 12자** — pbench `final.item_unit_id` 공용 사본, 외부 문항 = `record:` + id · 〔§50 ④ — 출력 줄과 **같은 식별 규칙**: 기대 집합과 출력 집합을 같은 함수로 지어 대조〕 · 봉인 몫 = near_index 그 suite 줄의 `eval_ref`)과 출력 몫 줄의 `eval_ref` 집합이 같음 ⓑ **유일성** — 입력·출력 모두 몫 안 `eval_ref` 중복 없음(12자 충돌이 나면 멈춤 — 조용히 합치지 않음) ⓒ 수 = **`expected`**(상수). 「하나 빠지고 하나 중복」은 ⓐⓑ 가 잡음(줄 수만 맞추는 검사로는 통과 — plan-reviewer 재리뷰 20261204T080744Z ③). 셋 가운데 하나라도 어기면 `input_invalid`(「몫 <이름>: 빠짐 <a>·남음 <b>·중복 <c>·기대 <d> — 일부 문항이 빠진 목록은 내지 않습니다」 — 문항 본문·id 없이 수만). `rules` 가 near_index 와 다르면 `input_invalid`. 「항목 수 > 0」 만으로는 통과시키지 않음(plan-reviewer ④). 대조 재료는 식별자 해시뿐(문항 글 없음).
- 사후 검사: `layout.leak_shards` · `jsonl.parse_utf8` · `leak.fields`(줄 키가 정확히 다섯 — 글 칸이 있으면 거부) · **`leak.parts_complete`**(다섯 몫 모두 · items = expected · list.json 과 줄 셈 같음 · 몫 안 `eval_ref` 유일) · `leak.rules_same` · `entry.order_by_key`.
- measure **`eval.leakprint`** `{rule, list_parts{<몫>: {items, expected, source_content_id}}, near_index_content_id, rules_version}` — 수와 식별자만.

### 48.3 레시피 · 구현

- 단계 `eval_leakprint`(새) run `v1` → 산출 `eval-leak-fingerprints-v1`(입력 `near-index-v01@v2` · `suite-tune-v0@v<N>` · `suite-tune-pool-v0@v<N>` — 번호는 배선 회차가 `_versions.jsonl` 에서 확인). **이 회차는 배선하지 않음**(도구에 명령이 없어 레시피 로더가 거부) — EV-leak 구현 커밋과 함께.
- 구현 회차 EV-leak(tool-builder eval — 명세 한 단락): 명령 `leakprint` · pbench 근접 함수 공용 사본(`--sync-copies`) · 위 검사·measure · tool.toml(consumes·produces·`[parameters]`·`[compat]` 새 명령). **시험**: 가짜 묶음·가짜 색인 — 몫 하나 문항 하나 뺌 → input_invalid(음성 대조: 「> 0」 검사로 바꾸면 통과해 버림을 확인) · 하나 빼고 다른 하나 중복(줄 수 같음) → input_invalid(음성 대조: 수만 보는 검사면 통과) · 글 칸 섞임 → leak.fields 거부 · 같은 입력 두 번 같은 바이트 · 사본 sha. 어림 반나절~1일.
- 폐포: ① 새 게이트 없음 ② 받는 쪽(mix `ndb-1` · rl §3.1)의 요구 `leak.parts_complete`·`leak.fields` ⊆ 이 타입 checks ③ pbench `final`(near_index) · pbench(열린 묶음) → eval `leakprint` → mix(sft · sft-overlay · sft-instruct-start · blend-relevance · rl) → sft·cpt·rl.

## 49. 구현 기록 EV-leak — 다섯 평가 몫 지문 목록 `leakprint`(2026-12-04 — tool-builder eval · 계약 §48 · 계약 본문 §48 은 바꾸지 않음 — 아래 49.3 은 **계약 보완 요청**)

### 49.1 계약 절 → 구현 자리

| 계약 | 구현 |
|---|---|
| §48.1 입력 `near_index` · 열린 묶음 둘 | `params.EvalParams.near_index`(새 칸 · `LEAKPRINT_ONLY_KEYS` — evaluate 정체성에서 뺌) · 열린 묶음은 기존 칸 `dev`(49.3 ①) · `leakflow.read_near_index`·`read_dev` |
| §48.1 산출 `leak_list` · 타입 `eval_leak_fingerprints` · `list.json` · `items/shard_*` | `leakflow.run` · `leakprint.build` · types.toml `[types.eval_leak_fingerprints]` · tool.toml `[[produces]]` |
| §48.1 계약 상수 `LEAK_PARTS_V1`(이름·기대 수) | `leakprint.LEAK_PARTS_V1`(열린 몫은 묶음 산출 이름, 봉인 몫은 near_index 줄의 `suite` 로 가름) |
| §48.2 ① 열린 몫 지문(대조 글·틀 떼기·norm-1·5-그램·밴드 16×4) | `leakprint.open_row` — pbench `final` 의 외부 문항 노드(`near.build_node`)와 같은 순서. 함수 = 공용 사본 `nearcopy/`(norm·mhash·qaunits·near·gen·final — 모듈 이름을 출처와 같게 두어 함수 몸 바이트 그대로) |
| §48.2 ② 봉인 몫 = near_index 줄 그대로 | `leakprint.sealed_row` |
| §48.2 ③ 전수 집계 ⓐⓑⓒ(시작 전·종료) | `leakprint.part_problems` — 시작 전 `inputs.leak_parts`(input_invalid), 종료 `eval.leakprint_covers`. 메시지는 수만(문항 글·id 없음) |
| §48.2 사후 검사 여섯 | `leakflow.type_problems`(layout.leak_shards·jsonl.parse_utf8·leak.fields·leak.parts_complete·entry.order_by_key) · `leakflow.postcheck`(leak.rules_same — 입력 색인을 다시 읽음) |
| §48.2 measure `eval.leakprint` | `leakprint.measure` |
| §48.3 tool.toml(consumes·produces·parameters·compat) | `[tool].commands` · `[[consumes]] dev`(commands 에 leakprint) · 새 `[[consumes]] near_index`(overlap_index) · `[[produces]] leak_list` · `[precheck]` 셋 · `[measures]` 둘 · `[parameters]`(생성) · `[compat]` 그대로 |

### 49.2 받는 쪽이 이어받을 인터페이스

- 파일: `list.json` = `{rule: "leakprint-1", rules{…near_index index.json rules 와 같은 값}, parts{<몫>: {suite, source_content_id, items, expected}}}` · `items/shard_{idx:06d}.jsonl.zst` 줄 = `{part, eval_ref, len_norm, exact_key, bands[]}`(키 정확히 다섯 · bands 정수 16개 또는 빈 목록 — 빈 목록 = 짧은 글 규칙에 걸려 완전 일치로만 대조).
- 몫 이름: `dev_299` · `frozen_dev_505` · `sealed_418` · `sealed_996` · `aux_1000`. 줄 순서 = (part, eval_ref) 오름차순.
- 타입 checks(소비자 requires 가 가리킬 이름): `leak.parts_complete` · `leak.fields`(그 밖 `layout.leak_shards` · `jsonl.parse_utf8` · `leak.rules_same` · `entry.order_by_key`).
- 판 식별자 `list_content_id` = 이 산출 manifest 의 `content_id`(measure `eval.leakprint.near_index_content_id` 는 입력 색인의 것 — 혼동 주의).
- 판정 재료: `rules.tmpl.affixes`(틀 조각 해시)·`rules.bands`·`rules.rows` — 받는 쪽 `ndb-1` 의 변형 짓기(`gen_variants`)가 그대로 씀.

### 49.3 계약과 다른 곳(계약 보완 요청 — contract-designer · 고르지 않음)

1. **열린 묶음 입력의 역할 이름**: 계약 §48.1 은 `suites` 이나, 그 역할은 이미 trainblock 의 `held_suite` 입력이고 spine 은 `[[consumes]]` 역할 하나에 타입 하나만 받음(`spec.load_tool` — 「역할 중복」 거부 · `recipe` 가 입력 타입을 대조). 같은 뜻(열린 개발 기출 묶음 · 봉인 거부)의 기존 역할 **`dev`**(probe)를 함께 씀. 선택지: (가) `dev` 그대로 — 계약 문안을 고침 (나) 새 역할 이름(예: `open_suites`) (다) spine 이 명령별 타입을 받게 고침.
2. **짧은 글 규칙 값의 출처**: 계약은 「값은 near_index `index.json` 에서 읽음」이나 index.json 에는 `near_dup` 이 없음. 색인을 지은 pbench run 의 resolved params `near_dup` 에서 읽음(같은 값 보장 · 없으면 `inputs.near_rules_known` input_invalid).
3. **지문 몫의 대조 글과 「지문 접기」**: pbench 개발 묶음은 지문이 필요한 기출(`context_mode` ≠ none)의 질문 앞에 지문을 접어 둠(devsuite `fold_context` — 열린 묶음 산출의 measure `pbench.dev.context_attached` = 340 ㉡: 개발 run 전체(관문 몫 포함)의 수이고 열린 두 묶음 안의 수는 재지 않음 — 묶음 글을 열지 않으므로). 묶음 줄에는 접기 전 질문이 남지 않아, 이 도구는 **접힌 질문 그대로** 대조 글을 지음. 봉인 쪽 near_index 는 접기 전 질문으로 지었으므로, 열린 몫의 그 문항들은 학습 기록에 질문만 있으면 완전 일치·밴드 판정 모두 놓칠 수 있음(지문이 길면 길이 비 0.5 에도 못 미침). 선택지: (가) 지금대로(접힌 글 — 학습 쪽에도 지문이 붙은 기록만 잡힘) (나) 열린 묶음을 지은 pbench run 의 외부 반입(qa_jsonl)을 셋째 입력으로 받아 문항 id 로 원 질문을 찾음(계약 입력 변경) (다) 접힌 문항만 접힌 글·원 질문 두 줄(몫 안 eval_ref 유일 규칙과 충돌 — 줄 꼴 변경).
4. **eval_ref 의 재료**: 열린 몫은 계약대로 sha256(문항 id) 앞 12자. 봉인 쪽 near_index 는 외부 문항을 sha256(`record:` + id) 앞 12자로 지음(pbench `final.item_unit_id`) — 같은 문항이라도 두 쪽 eval_ref 가 다름. 몫 안 유일·집합 대조에는 영향 없음(몫 사이 대조를 하지 않음).
5. **더한 것**: measure `eval.leakprint_keys`(몫별 서로 다른 완전 일치 열쇠 수·열쇠를 나눠 가진 문항 수·밴드 없는 문항 수·두 몫 이상에 나오는 열쇠 수 — 수만) · `rules_version` = near_index rules 정규 JSON 의 sha256 · 도구 검사 `eval.leakprint_covers`(입력을 다시 읽어 줄·머리·measure 대조) · `eval.no_eval_text` · 표본 실행 없음(`limit` 을 주면 `leakprint.params_consistent` param_invalid — 목록의 완전성이 산출의 뜻).

### 49.4 증거(㉠ 2026-12-04, CPU)

> 〔2026-12-04 contract-designer — §50 ④ 뒤 표기〕 아래 합성 검증은 **식별 규칙 변경(`sha256(id)` → `sha256(item_unit_id)`) 전** 구현의 결과다. EV-leak2 가 같은 시험을 새 규칙으로 다시 돌려 증거를 바꿔 적는다(§50.1 시험 요건).

> 〔2026-12-04 EV-leak2〕 새 규칙의 증거는 **§51.3**(같은 시험 22 + 새 시험 15를 새 식별식·원 질문 길로 다시 돌림 — 아래 줄 수·음성 대조는 새 규칙에서도 그대로 성립).


- 새 시험 `tests/test_leakprint.py`(22) + 재료 `tests/leak_support.py`(합성 — 몫 크기는 상수 그대로 299·505·418·996·1,000): 사본 소스 sha256 = pbench 출처(모듈 여섯) · 사본 한 글자 바꾸면 잡힘(음성) · 열린 몫 줄 = pbench `build_node` 의 길이·열쇠·밴드(틀 뗀 문항·짧은 글 포함) · 공백·문장부호·대소문자·보기 순서·틀 머리만 다르면 같은 지문, 글자 하나 다르면 다른 열쇠(음성) · 같은 입력 두 번(다른 출력 루트) 같은 content_id·같은 바이트 · 산출 내용 파일에 합성 문항 글·문항 id 없음(심으면 잡힘 — 음성) · 열린 몫 하나 빠짐 → input_invalid(「> 0」 은 통과 — 음성) · 봉인 몫 하나 빼고 하나 중복(줄 수 418 그대로) → input_invalid 「중복 2」(줄 수 검사는 통과 — 음성) · 봉인 tier dev 거부 · 묶음 하나만 · 규칙 판 다름 · limit 거부 · 글 칸 섞인 줄 → leak.fields · 몫 하나 뺀 목록 → leak.parts_complete · rules 바꾼 목록 → leak.rules_same · evaluate 정체성에 near_index 없음.
- 레시피 배선은 하지 않음(§48.3 — 배선 회차가 `_versions.jsonl` 의 판 번호로).

### 49.5 v1 에서 가져온 것 · 버린 것(D2-0054 — 재구축 계획 v1 참고 `dsm_core/blocklist.py`·`contam_score.py` ㉡ 머리말을 읽음)

- 가져옴: ① 「같은 규칙을 쓰는 쪽과 읽는 쪽이 나눠 가지면 정규화 한 글자 차이로 차단이 조용히 0」(v1 blocklist.py 머리) → 규칙 함수를 한 출처(pbench)에서 옮기고 소스 sha256 으로 대조, 규칙 표(`rules`)를 산출에 그대로 적어 받는 쪽이 같은 판인지 봄. ② 짧은 글은 따로(v1 D-0182 짧은 텍스트 항목) → 짧은 글 규칙에 걸린 문항은 밴드 없이 완전 일치 열쇠만. ③ 「항목 수 > 0」 이 아닌 등식 집계(plan-reviewer ④).
- 버림: v1 의 연속 13어절 슁글 층 — 받는 쪽 판정 `ndb-1` 이 pbench 의 글자 5-그램 MinHash 밴드로 정해져 있어 그 규칙을 따름. v1 의 출처 id 층(`<prefix>:<id>`) — 이 목록은 문항 id 를 싣지 않고 eval_ref(해시 12자)만. `contam_score`(IDF 가중 보고 점수)는 이 명령의 일이 아님(판정은 받는 쪽).

## 50. 계약 보완 — §49.3 구현 보고 ①~⑤ 처리(2026-12-04 · contract-designer · EV-leak 병합 D2-1053 뒤 · 이 절이 §48 과 겹치면 이 절이 이김 — ③④ 는 구현 회차 EV-leak2 대기)

| # | §49.3 물음 | 결정 | 계약에서 바뀌는 것 |
|---|---|---|---|
| ① | 열린 묶음 입력 역할 `suites`(trainblock `held_suite` 가 쥠 · spine 은 역할당 타입 하나) | **(가) 기존 역할 `dev`**(eval_suite · 봉인 tier 거부 `inputs.dev_open` — probe 와 같은 뜻) | §48.1 「입력 `suites`」 → **`dev`**(여럿 · 열린 개발 묶음 둘). 새 역할·spine 변경 없음 |
| ② | 짧은 글 규칙 값의 출처(index.json 에 `near_dup` 없음) | 구현대로 — **색인을 지은 pbench run 의 resolved params `near_dup`** 에서 읽음(같은 값 보장 · 없으면 `inputs.near_rules_known` input_invalid) | §48.2 ① 의 「값은 near_index `index.json` 에서 읽음」 → 「규칙 표(`tmpl`·`norm`·`shingle`·`bands`·`rows`)는 index.json, 짧은 글 문턱(`near_dup`)은 그 색인 산출의 resolved_config `params.near_dup`」. 받는 쪽(mix `ndb-1` · respgen `qverify` · rl)은 목록 `list.json` 의 **`near_dup` 칸**(출처 = 색인을 지은 pbench 실행의 `params.near_dup` — §48.1)을 씀(아래 ⑤) |
| ③ | 지문이 접힌 기출(열린 개발 묶음은 지문 필요 문항의 질문 앞에 지문을 접어 둠) | **(나) 원 반입을 셋째 입력으로 — 접기 전 질문으로 지문화**(아래 50.1) | 입력 `qa`(qa_jsonl · 여럿 — 지금 forms 의 역할, `commands` 에 leakprint 를 더함) · 대응·계보 검사 · measure 칸 |
| ④ | `eval_ref` 재료 불일치(봉인 = sha256(`record:`+id) · 열린 = sha256(id)) | **통일 — pbench `final.item_unit_id` 규칙(외부 문항 = `record:` + id)** 으로 열린 몫도 지음(공용 사본) | §48.1 「`eval_ref = sha256(문항 id) 앞 12자`」 → 「`eval_ref = sha256(item_unit_id(문항)) 앞 12자` — pbench `final` 과 같은 함수」. 몫 안 판정은 같고, 같은 기출이 열린·봉인 몫에 함께 있는지 셈(`eval.leakprint_keys` 의 몫 사이 칸)이 열쇠로도 맞게 됨. 승인 산출이 아직 없어(레시피 미배선) 바이트 변경 비용 없음 |
| ⑤ | 계약 없이 더한 것 | **모두 계약에 수록**(설계 범위 안의 결정) | measure **`eval.leakprint_keys`**(몫별 서로 다른 완전 일치 열쇠 수 · 열쇠를 나눠 가진 문항 수 · 밴드 없는(짧은 글) 문항 수 — 수만) · **몫 사이 집계는 두 칸으로 가름**(〔plan-reviewer 124946Z ⓐ〕 뜻이 다름): `cross_part.same_eval_ref`(두 몫 이상에 나오는 **식별자** 수 — 같은 문항이 두 몫에 함께 든 것, 식별 규칙 통일(④) 뒤에만 뜻이 있음) · `cross_part.same_exact_key`(두 몫 이상에 나오는 **정규화 글 열쇠** 수 — 서로 다른 문항이라도 정규화 뒤 글이 같은 것, 예: 반복 출제) · 둘을 합치거나 서로 갈음해 읽지 않음 · **`rules_version`** = near_index rules 정규 JSON(키 정렬·공백 없음 UTF-8)의 sha256 · 도구 검사 **`eval.leakprint_covers`**(입력을 다시 읽어 줄·머리·measure 대조) · **`eval.no_eval_text`**(산출 내용 파일에 문항 글·문항 id 없음) · **표본 실행 없음**(`limit` → `leakprint.params_consistent` param_invalid — 목록의 완전성이 산출의 뜻) · `list.json` 머리에 **`near_dup`**(② 의 값 — 출처 = 색인 생성 실행의 `params.near_dup` · §48.1 list.json 설명과 같은 칸)을 더함 |

### 50.1 ③ 지문 접기 — 판단과 규칙 `leakprint-1b`

- **확인 ㉠(코드 읽기 — 문항 글은 읽지 않음)**: 봉인 몫의 `near_index` 는 **접기 전 질문**으로 지었다 — pbench `final` 은 외부 문항을 읽을 때 원 질문을 `_orig_q` 로 남기고(`final.py` 213줄), 근접 색인 줄(`_near_row`, 569~590줄)은 근접 단계 노드(원 반입 기록으로 지은 것) 또는 `_orig_q` 로 짓는다. 지문 접기(`fold_context`, 846~871줄)는 그 뒤 묶음 줄에만 한다. 그러니 열린 몫을 접힌 글로 지으면 **같은 목록 안에서 몫마다 대조 글이 다르다**(봉인 = 질문만 · 열린 = 지문 + 질문).
- **판단**: (가)(지금대로)는 학습 쪽에 같은 기출의 질문만 있는 기록(가장 흔한 누출 꼴 — 지시학습 문답은 지문 없이 질문만 싣는 일이 많음)을 놓친다 — 지문이 길면 길이 비 0.5 에도 못 미침. (다)(접힌 글·질문 두 줄)는 몫 안 `eval_ref` 유일 규칙과 줄 꼴을 바꾸고, 봉인 몫과 꼴이 또 갈린다. **(나)** 는 줄 꼴·유일 규칙을 그대로 두고 다섯 몫의 대조 글을 「접기 전 질문 + 정렬한 보기」 하나로 맞춘다 → **(나) 채택**(설계 범위 — 사람 값 없음). 학습 쪽에 지문까지 붙은 기록은 받는 쪽 `ndb-text-1` 이 구조 칸(`meta.qa.question`)에서 질문만 꺼내므로 같은 대조 글이 됨(mix §54.1 — 구조 칸이 없고 사용자 턴에 지문이 붙은 기록은 놓칠 수 있음: 받는 쪽 measure `unscannable` 과 따로 `turn_scanned_no_struct`(구조 칸이 없어 사용자 턴으로 대조한 기록의 수·길이 — 새 문턱 없음, 누출 건수 아님) 를 세어 보고 — mix §54.4 에 한 칸).
- **규칙 `leakprint-1b`**(열린 몫만): ① 입력 `qa` = 열린 묶음을 지은 pbench run 의 외부 반입(지금 ㉠ 두 묶음 모두 `suite.json` inputs 의 `external` = `ingest/polqa-v1-qa` content `1305b40a97ad` = **v3**) ② **계보 검사 `inputs.dev_qa_lineage`**: 받은 `qa` 의 content_id 집합 = 각 `dev` 묶음 `suite.json` inputs 의 `external` content_id 집합(다르면 input_invalid — 다른 판 반입으로 원 질문을 찾지 않게) ③ 묶음 문항마다 원 반입 기록을 **문항 id**(묶음 줄의 원 반입 id 칸 — pbench devsuite 가 적는 칸, 구현이 확인)로 찾아, 그 기록의 `prompt.question`(접기 전)과 묶음 줄의 보기로 대조 글을 지음 — 접히지 않은 문항도 같은 길(묶음 질문 = 원 질문이어야 함 — 다르면 **`inputs.dev_qa_lineage` input_invalid**(끝 코드 2 · 메시지에 「묶음과 반입이 어긋남 — 도구 결함일 수 있음」과 수만) · §52 ③) ④ 원 기록을 못 찾으면 input_invalid(「몫 <이름> 원 반입에서 못 찾은 문항 <n>」 — 수만) ⑤ measure `eval.leakprint_keys.unfolded{dev_299, frozen_dev_505}` = 접힌 문항을 원 질문으로 지은 수(지금은 재지 않은 수 — 첫 실행이 잼).
- **권리**: `qa` 는 열린 개발 묶음이 이미 실은 같은 반입의 글을 메모리에서만 읽음 — 산출에 글 없음(`eval.no_eval_text`), 권리 전파는 제어 입력(parents 밖)으로.
- **구현 회차 EV-leak2**(tool-builder eval — 작게): ③ 원 질문 길 · ④ `item_unit_id` 사본(출력 줄 **과 §48.2 ③ 기대 집합 둘 다**) · ② `near_dup` 머리 칸 · `cross_part` 두 칸 · tool.toml `qa` 의 commands 에 leakprint · 시험(접힌 가짜 문항이 원 질문 지문과 같은 열쇠 · 다른 판 반입 → input_invalid · 못 찾은 문항 → input_invalid · eval_ref 가 pbench `final` 과 같은 값 · 기대 집합도 같은 규칙(옛 `sha256(id)` 로 되돌린 사본에서 집합 불일치로 멈춤 — 음성 대조) · **열린 몫 밖 본문 미처리**(〔124946Z 빠진 것〕 계보가 같은 반입에는 열린 몫에 들지 않는 기록도 있다 — 합성 반입에 열린 몫 밖 기록을 섞고 그 본문에 표지 문자열을 심은 뒤, ⓐ 지문 줄 수·열쇠 집합이 섞기 전과 같고 ⓑ 산출·logs·오류 메시지·measure 어디에도 표지가 없으며 ⓒ 도구가 원 질문을 찾는 대상이 묶음 문항 id 집합뿐임(몫 밖 기록은 열쇠 계산 함수에 넘어가지 않음 — 호출 횟수 = 묶음 문항 수)을 확인. 계보 일치(`inputs.dev_qa_lineage`)는 「같은 판」만 보증하고 「몫 안만 처리」는 이 시험이 보증)) · 승인 산출 전 「§49.4 증거」를 새 규칙 결과로 바꿔 적음. 어림 반나절. 승인 산출이 없으므로 `[compat]` 증거 불필요(새 명령의 판 안 고침).

### 50.2 배선 초안(레시피 주석 — EV-leak2 병합 뒤 실단계)

단계 `eval_leakprint` run `v1` → `eval-leak-fingerprints-v1` · 입력 `near_index` = `art://pbench/near-index-v01@v2`(㉠ content `7c231ef9215f` — 418·996·1,000) · `dev` = `art://pbench/suite-tune-v0@v2`(㉠ 승인 `1579aab70f7e`) · `art://pbench/suite-tune-pool-v0@v2`(㉠ 승인 `bb5d9661f6fa`) · `qa` = `art://ingest/polqa-v1-qa@v3`(㉠ `1305b40a97ad` — 두 묶음 계보). 모두 `@v<N>` 고정(승인 판이 바뀌면 새 목록 판을 일부러). 레시피 `eval_trainblock` 앞에 주석으로 둠.

## 51. 구현 기록 EV-leak2 — `leakprint` 를 계약 보완 §50 에 맞춤(2026-12-04 — tool-builder eval · 계약 §48·§50 · 계약 본문은 바꾸지 않음)

### 51.1 계약 절 → 구현 자리

| 계약 | 구현 |
|---|---|
| §50 ④ eval_ref = `sha256(item_unit_id(문항))` 앞 12자 — 출력 줄·§48.2 ③ 기대 집합 둘 다 | `leakprint.open_ref`(공용 사본 `nearcopy/final.py` 의 `eval_ref`·`item_unit_id` — 외부 문항 `_role_kind = external`) · `open_row` 와 `input_refs` 가 같은 함수 |
| §50 ② · §48.1 list.json `near_dup`(색인 run resolved `params.near_dup` 그대로) | `leakprint.near_dup_of`(다섯 칸 꼴 검사 → 없거나 틀리면 `inputs.near_rules_known`) · `build` 가 `list.json.near_dup` 에 옮김 · `leak.fields` = `list_problems` + `near_dup_problems`(키 다섯 정확히·null 없음·범위) |
| §50.1 ① 입력 `qa`(qa_jsonl 여럿) | `params.qa`(forms 와 같은 칸) · `leakflow.KEYS` · tool.toml `[[consumes]] qa` commands 에 leakprint · 제어 입력 — manifest parents 밖, params(실행 열쇠) 안, 철회 검사 대상 |
| §50.1 ② 계보 `inputs.dev_qa_lineage` | `leakflow.read_dev`(묶음 `suite.json` inputs 의 `external` 집합) · `read_qa`(각 묶음 집합 = qa 집합이 아니면 원 질문을 찾지 않고 input_invalid) |
| §50.1 ③ 문항 id 로 원 기록 → `prompt.question`(접기 전) + 묶음 보기 | `read_qa`(묶음 문항 id 집합에 든 기록만 질문을 담음 — 몫 밖 기록은 id 만 보고 건너뜀) · `leakprint.fold_state`(같음 = plain · `지문 + CONTEXT_SEP + 원 질문` = folded · 그 밖 = 어긋남) · `unfold` · `unfolded_items` |
| §50.1 ③ 「묶음 질문 = 원 질문이어야 — 다르면 멈춤」 · ④ 못 찾은 문항 | `leakflow.assemble` — 둘 다 `inputs.dev_qa_lineage` input_invalid(「몫 <이름> 원 반입에서 못 찾은 문항 <n>」·「… 다른 문항 <n>」 — 수만) |
| §50 ⑤ · §50.1 ⑤ measure | `leakprint.keys_measure` — `by_part` 그대로 · `cross_part{same_eval_ref, same_exact_key}`(옛 `cross_part_exact_shared` 를 둘로 가름) · `unfolded{dev_299, frozen_dev_505}` |
| `devsuite.CONTEXT_SEP` | 새 사본 `nearcopy/devsuite.py`(상수 하나 — `COPIED` 에 더해 출처 sha 대조 시험이 함께 봄) |
| types.toml `[types.eval_leak_fingerprints]` 주석(§48.1 「타입 설명」) | 열린 몫 eval_ref 식 · leakprint-1b · list.json `near_dup` · `leak.fields` 설명 고침(checks 이름 불변) |

### 51.2 받는 쪽 인터페이스(§49.2 를 갈음)

- `list.json` = `{rule: "leakprint-1b"(〔EV-leak3 · D2-1063 ②〕 — 옛 값 "leakprint-1" 목록은 `leak.fields` 가 거부), rules{…}, near_dup{exact_max_chars, jaccard_from_chars, jaccard, short_min_words, answer_token_vocab}, parts{<몫>: {suite, source_content_id, items, expected}}}` · 줄 = `{part, eval_ref, len_norm, exact_key, bands[]}`(키 다섯 — **`variant` 같은 칸 없음**: §50.1 이 (다)「두 줄」을 버리고 (나)를 골라 한 문항 한 줄, 대조 글만 원 질문으로).
- 열린 몫·봉인 몫 eval_ref 가 같은 식 → 몫 사이 대조가 식별자로도 맞음(`cross_part.same_eval_ref`).
- 판 식별자 `list_content_id` = 이 산출 manifest `content_id`(그대로).

### 51.3 증거(㉠ 2026-12-04, CPU · 합성 재료만)

- `tests/test_leakprint.py` 23 통과(옛 22 + 사본 모듈 devsuite 하나 더 — 재료를 원 반입·접힌 문항 꼴로 바꿈) · 새 `tests/test_leakprint2.py` 15 통과: eval_ref = pbench `final.eval_ref(item_unit_id)` 값 · 몫마다 출력 집합 = 기대 집합(새 식, 옛 식 값과 겹침 0) · **음성 대조** 출력 줄만 옛 식 → 시작 전 「빠짐 299·남음 299」(505 도) 멈춤, 기대 집합까지 옛 식이면 통과(같은 함수라는 증거) · 옛 식으로 고친 목록 → 사후 `eval.leakprint_covers` 거부(원본은 통과) · `near_dup` 빠짐·null·남는 칸 → `leak.fields`(원본은 통과) · 색인에 near_dup 없음 → `inputs.near_rules_known` · 접힌 문항 줄 = 원 질문 지문(접힌 글로 지으면 다른 열쇠 — 음성) · `unfolded` = 합성 접힘 수 · `cross_part` 두 칸이 다른 값을 내는 합성 · 다른 판 반입 → `inputs.dev_qa_lineage` · 기록 하나 빠짐 → 「못 찾은 문항 1」(id·글 없음) · 질문 어긋남 → 「다른 문항 1」 · qa 없음 → `leakprint.params_consistent` · **열린 몫 밖 기록**(표지를 질문·보기·정답·id 에 심음 30건): 지문 줄 바이트·`eval.leakprint_keys` 가 섞기 전과 같음 · 산출(logs 포함)·status·표준 출력/오류에 표지 없음(심으면 찾음 — 음성) · 실패 실행(시작 전·본 실행)의 오류 글에도 없음 · 지문 함수 호출 = 804(= 299 + 505), 넘어간 id = 묶음 문항 id 집합, 원 질문 표에 몫 밖 id 없음.
- 결정성: 같은 입력 두 출력 루트 → 같은 content_id·같은 바이트(`test_deterministic_same_bytes`).

### 51.4 계약과 다른 곳 · 미결(보고 — contract-designer)

1. **list.json `rule` 값**: §48.1 은 `"leakprint-1"`, §50.1 은 열린 몫 규칙 이름 `leakprint-1b` 를 둠. 구현은 문안대로 `"leakprint-1"` 을 그대로 씀(승인 산출이 없어 옛 판과 섞일 일 없음). 선택지: (가) 그대로 (나) `"leakprint-1b"` 로 올림 (다) `rule` 과 따로 `open_rule` 칸.
2. **「묶음 질문 ≠ 원 질문」의 오류 갈래**: §50.1 ③ 은 「도구 결함으로 멈춤」. 구현은 `inputs.dev_qa_lineage` input_invalid(끝 코드 2 — 메시지에 도구 결함 가능을 적음). 선택지: (가) 그대로 (나) internal_error 갈래 (다) 새 검사 이름.
〔EV-leak3 2026-12-04〕 `rule` = `"leakprint-1b"`(D2-1063 ② — 옛 값 목록은 `leak.fields`·`eval.leakprint_covers` 거부, 시험 `test_old_rule_list_rejected`) · `eval.no_eval_text` 예외를 `near_dup.answer_token_vocab`(입력 색인 값과 같을 때만)로 좁힘 — `rules`·`near_dup` 다른 하위 칸은 검사(plan-reviewer 131115Z 조건 2 · 시험 `test_no_eval_text_exception_only_answer_vocab`).
3. 받는 쪽 respgen `qvleak.load_leak_list` 는 아직 list.json `near_dup` 을 읽지 않음(§50 ② — 받는 쪽은 이 칸을 씀). 그 회차 몫.

## 52. 계약 보완 — §51.4 처리 · 설계 범위 결정 수록(2026-12-04 · contract-designer · EV-leak2 병합 D2-1062 뒤 · 이 절이 §48·§50 과 겹치면 이 절이 이김)

| # | 항목 | 결정 | 반영 |
|---|---|---|---|
| ① | 줄 꼴(확인만) | §51.2 ㉠ 「한 문항 한 줄 · `variant` 칸 없음 · `unfolded` 셈 하나」 = §50.1 판단 (나)(줄 꼴·유일 규칙 그대로, 대조 글만 원 질문) 와 같음 — 어긋남 없음 | 변경 없음 |
| ② | `list.json.rule` 값 | **(나) `"leakprint-1b"` 로 올림** — 열린 몫 식별식(`item_unit_id`)과 대조 글(접기 전 원 질문)이 바뀐 목록이 옛 판(`"leakprint-1"`)과 섞이지 않게. 승인 산출이 아직 없어 비용 없음 | §48.1 list.json 설명 · 구현 회차 EV-leak3(작게 — 값 한 곳 + 시험 기대값 + types.toml 주석) · **받는 쪽 대조**: mix §54.2 `inputs.leak_list_parts` 에 「`rule = "leakprint-1b"` 아니면 input_invalid」 · respgen §35.13 ③ 같은 대조 · rl §3.1 은 다른 설계자 절 — 같은 값 대조 요청 |
| ③ | 「묶음 질문 ≠ 원 질문」 오류 갈래 | **(가) 구현대로 `inputs.dev_qa_lineage` input_invalid**(끝 코드 2) — 사람이 할 행동이 「묶음·반입 판을 맞춰 다시」로 계보 어긋남과 같고, 도구 결함 가능성은 메시지에 적음 | §50.1 ③ 문구 고침 |
| ④ | `near_dup.answer_token_vocab` 의 거짓 경보 | **설계 범위 결정 수록**(〔2026-12-04 EV-leak3 D2-1065 구현대로 좁힘 · plan-reviewer 131115Z 조건 2〕): `answer_token_vocab`(「ㄱ」 등 짧은 답 표지 낱말)은 짧은 보기 글과 같은 글자라 `eval.no_eval_text`(산출에 문항 글 없음)가 거짓 경보를 냄 → **예외는 `list.json.near_dup.answer_token_vocab` 한 칸뿐이고, 그 값이 출처(입력 색인을 지은 실행의 `params.near_dup.answer_token_vocab`)와 바이트 같을 때만** 검사에서 뺌(다르면 예외 없이 검사). `rules` 와 `near_dup` 의 **다른 하위 칸은 모두 `eval.no_eval_text` 검사 대상**(합성 표지를 심으면 잡힘 — 시험). `eval.leakprint_covers` 는 **입력과 같음만 보증**한다 — 옮긴 값이 입력 색인·색인 생성 실행의 값과 일치함을 볼 뿐, 그 값 안에 문항 글이 없음을 보증하지 않음(그것은 `eval.no_eval_text` 몫). 줄(`items/`)과 measure 는 그대로 검사 | 이 절(구현 ㉠ EV-leak3 — D2-1065) |

- **§50.2 배선 초안**: `qa` = `art://ingest/polqa-v1-qa@v3`(두 묶음 `suite.json` 의 `external` 과 같은 판 ㉠ `1305b40a97ad`) — 이미 §50.2 문안과 레시피 주석 초안(`eval_leakprint` — `eval_trainblock` 앞)에 있음, 확인.
- **받는 쪽 미반영(다음 회차 표시)**: respgen `qverify`(§35.13 ③)는 아직 `list.json.near_dup` 을 읽지 않음 ㉠ §51.4 ③ — 다음 respgen 회차가 짧은 글 문턱을 이 칸에서 읽고 `rule = "leakprint-1b"` 를 대조(respgen.md §35.13 ③ 에 표시).
