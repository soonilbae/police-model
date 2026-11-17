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
- **표 밑 고정 문구**: ① 「실제 사건 적용」은 판결서의 기초사실(원천 칸)에서 죄명·적용 조문을 맞히는 생성형 과제이고, 정답은 원천의 사건명·참조조문 칸(원천 표기 잡음 포함 — 20.4) ② 판결 원문은 학습에서 문서째 뺐음(20.3) ③ 「노출 제외」 열은 프롬프트에 정답이 그대로 든 문항을 뺀 값 ④ 하위 점수는 판정·순위·종합 점수에 쓰지 않음(보고) ⑤ 긴 여러 문서짜리 수사기록 읽기는 재지 않음(D2-0502 — 한계).

### 20.7 봉인 규칙과의 대조(pbench §18.12·§18.13 · spine §5.7)

| 물음 | 답 |
|---|---|
| 봉인 tier 를 여는가 | **아니오** — spine 은 입력 산출 폴더의 `access.json`(tier)으로 봉인을 가림(`recipe.py` 446행 `access.read_tier`). 입력 `id_registry`(`id-registry-v01/a2c512702d56` — `access.json` 없음 ㉠)·`qa_jsonl`(반입 산출 — 없음)은 tier 없는 산출이라 봉인 열기 결정(`opens_sealed`)이 걸리지 않음. `eval_suite` 는 받지 않음 |
| 019 보존 문항이 봉인 묶음에 들어 있는가 | **아니오** ㉠ — v0.1 묶음의 과제: `suite-final-heldout-v01` = 2026 기출 418(tier final_heldout) · `suite-final-aux-v01` = 기출 996(final_aux) · `suite-scored-v01` = 법령 조문번호 1,000(main). 019 과제는 어느 묶음에도 없음 |
| 봉인 묶음을 고치는가 | **아니오** — pbench·묶음 그대로. 새 묶음은 eval 이 짓는 별도 타입 `case_suite` |
| 이 묶음의 지위 | **열린 평가 묶음**(main 과 같은 지위 — 개발 중 반복 조회 가능). 레지스트리·반입 기록이 원래 열려 있어(trainset 도 읽음) 봉인할 수 없음. 그래서 결과는 **판정 밖 보조**이고 주 결과(2026 기출)에 합치지 않음(pbench §18.13 ③ 과 같은 규칙). 개발 중 쓰임은 **사람 결정 D2-0523(Q2-174 (가) 닫힘)** — **사용 규칙**: 이 묶음은 기준점(학습 전 모델)과 최종 후보(분석 계획 고정 때 적은 모델)에만 돌림. **후보 선택·설정 튜닝·체크포인트 고르기 등 「고르기」에는 쓰지 않음** — 고르기는 다른 열린 묶음(기출 개발 몫·main 등)으로. 봉인하지 못하는 묶음이라 도구가 막지 않고 규칙으로만 지킴(레시피에는 기준점·최종 평가 단계에만 이 묶음 run 을 둠 — 개발 평가 단계·탐침 단계에 두지 않음). 어긴 실행이 있으면 최종 보고의 이 하위 점수 옆에 「개발 중 조회됨」과 그 횟수를 적음. (나)(자유 사용)로는 언제든 바꿀 수 있으나 그 반대는 되돌릴 수 없음. 봉인이 필요하면 pbench 새 판이 019 보존을 봉인 tier 묶음으로 내야 함 — 지금 하지 않음(봉인 도구 수정 금지) |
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

`eval_cases`(명령 `cases`, run `v01`: `registry` = `art://pbench/id-registry-v01@v2`, `case_qa` = `art://ingest/aihub-019-qa@approved`, 출력 `case-suite-019-v01`) → 사람 승인 → `eval_case_baseline`(명령 `caseeval`, `each_model: {list: baseline.smoke_models, use: baseline}`, `cases` = `case-suite-019-v01@approved`, `model` = `art://ckpt/model-ckpt@gate_passed`, `bootstrap_n` ← `eval.bootstrap_n`, 출력 `case-baseline`). 표본 먼저: `pmodel run eval_cases --limit 50` → 전체. 새 config 키 없음(사람 값 없음 — 열의 선택·통계 방법은 이 절의 설계 범위 안 결정).

### 20.10 수용 시험(EV-22~EV-29 — test-engineer 몫)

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
