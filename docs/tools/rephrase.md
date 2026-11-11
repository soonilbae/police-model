# rephrase — 다르게쓰기(조각마다 뜻을 지킨 다른 글) — 계약 판 1(문안만, 구현 전)

> **상태(2026-11-11)**: 계약 판 1 **문안만** — 코드·`tools/rephrase/tool.toml`·레시피 단계·types.toml·gates.toml 은 아직 없음(아래 초안을 구현·배선 회차가 옮김). 공통 규약은 [`docs/design/generation-common.md`](../design/generation-common.md)(「생성 공통 §G…」) — 조각·단위 상태·요청 열쇠·엔진·모델·오염 대조·감사·타입·게이트·원격·운영자 명령 순서표가 거기 한 벌로 있고 이 문서는 다르게쓰기 고유의 것만 적습니다.
>
> **근거**: D2-0436 ①③(QA 생성과 독립된 도구·원격 생성) · D2-0437 ①~④·⑦ · **D2-0438**(①~④ 를 다르게쓰기에도 · 잇는 단위 = 조각 · 조각 하나 실패해도 문서 전체를 버리지 않음 · KCI 범위는 원격 파일럿 뒤) · D2-0268(문체에서 물음 이끔 제거 · 나올 때마다 다른 변종 · 법령·행정규칙 문언 고정 · 매뉴얼·교재·KCI 포함) · D2-0266 ③(다르게쓰기에 문답 꼴 없음) · D2-0132 ①②⑤(법률 경계어 · 500자 하한 · 보정) · D2-0130 ③·D2-0210 ④·D2-0212 ①(반복분 대체 — 배치는 mix) · D2-0092 ②(사실 보존 검사 통과분만). 조사 `docs/research/2026-11-11_rephrase-tool-deep-review.md`·`docs/research/2026-10-30_rephrase-diversity.md`.
>
> **이름**: `rephrase` — 하는 일을 이름으로(기존 관례 `derive`·`ingest` 처럼 동사형 한 낱말). 옛 `synth` 의 한 몫이 독립 도구가 됨(D2-0436 ①).

## 1. 하는 일 · 하지 않는 일

| 함 | 하지 않음(누가 하나) |
|---|---|
| `source_chunks` 의 조각마다 **변종**(문체 × 독자)을 생성하고, 결정적 사실 보존 검사 + 다른 계열 LLM 표본 판정 + 출력 쪽 오염 대조를 통과한 것만 냄. 모든 조각의 상태를 장부에 적음(§G3) | 원문을 얼마나·어느 바퀴에 대신할지, 원문 → 다르게쓰기 → QA 잇기(mix) · 문답(qagen — 다르게쓰기 글에는 문답 꼴을 넣지 않음, D2-0266 ③) · 평가 문항(만들지 않음) |
| 법령·행정규칙은 **문언 고정 변종만**(§3.3) | 법률 낱말 바꾸기·쉬운 말·항호 순서 섞기(D2-0268 ③ 금지) |
| 감사 시트·감사 판정(`sheet`·`audit`) | 사람 판정 자체(사람 — 반입 명령, §G8·§G11 S-G2) |

- **재서술의 재서술 금지**: 입력 조각의 원천 문서가 생성물(`metadata.origin_method ≠ human`, 없음 = human)이면 `skipped(generated_input)`.
- **조각 하나가 실패해도 그 문서의 다른 조각 변종은 그대로 씀**(D2-0438 ② — 조사의 「문서 전체 폐기」 안은 채택하지 않음). mix 는 변종이 없는 조각을 원문 → QA(또는 원문만)로 이음.

## 2. 입력과 출력

| 명령 | 소비(역할: 타입) | 산출(역할: 타입) |
|---|---|---|
| `generate` | `chunks`: source_chunks(원천 하나, 권리 전달, action `train`) · `registry`: id_registry(제어) · `blocklist`: blocklist(제어 — 출력 쪽 「같음」 대조와 id 층) · `eval_index`: ngram_index(제어, **선택** — 「닮음」 대조, 생산자 pbench 안건; 없으면 그 대조 `null`) · `generator`: model_receipt(제어) · `judge`: model_receipt(제어 — 다른 계열) · `reuse`: generation_units(제어, 선택 — §G4) · `audit`: gen_audit(제어 — `scope = all` 에서 필수, `pilot` 에서 금지) | `pieces`: synthetic_text_jsonl(채택분만) · `units`: generation_units(전부) |
| `sheet` | `units`·`pieces`(파일럿 산출 — 원천마다 고정 역할 `law`·`admrule`·`precedent`·`manual`·`textbook`·`kci` 의 선택 입력, §9 spine 안건 S-G5) · `prior`: gen_audit(선택 — 있으면 2단계) | `sheet`: audit_sheet(양식 파일 포함) |
| `audit` | `sheet`: audit_sheet · `judgments`: audit_judgments(사람 — 반입 S-G2) · `prior`: gen_audit(선택 — 2단계 누적) | `audit`: gen_audit |

- 권리: 조각 산출은 `chunks` 의 권리를 이어받음(carries_rights). `registry`·`blocklist`·`eval_index`·모델 영수증·감사는 권리를 전달하지 않음. 생성 모델 라이선스는 precheck `generator.license_allowed`(§G6).
- 원천 하나 = run 하나(derive 와 같은 꼴). KCI 의 대량 생성 범위는 config `rephrase.source_scope.kci`(값 미정 — D2-0438 ③, Q2-160): `null` 이면 KCI 의 `scope = all` 실행은 precheck `scope.decided` 가 거부(파일럿은 됨).

## 3. 규칙

### 3.1 변종 배정 — 나올 때마다 다른 변종(D2-0268 ②)

- 조각마다 변종 수 `variants`(config `rephrase.variants_per_chunk`, 제안 기본 1 — 몇 번 나와야 하는지는 mix 의 배치 규칙이 정함, Q2-156). 변종 j 의 (문체, 독자) = 허용 조합을 `sha256("assign:<seed>:<unit_id>:<조합>")` 오름차순으로 늘어놓은 j 번째 — 한 조각 안에서 같은 조합이 되풀이되지 않음.
- 문체 = `explanatory`(설명형)·`plain_language`(쉬운 말)·`structured_summary`(구조 요약) — **물음 이끔 `question_led` 는 구현 값에 없음**(D2-0268 ①. config `synth.rephrase.styles` 에 아직 남아 있어 배선 회차에 그 값을 지워야 함 — 지금 값을 넘기면 `param_value_not_implemented`). 독자 = `officer`(현장 경찰관)·`examinee`(수험생)·`citizen`(시민)(조사 §①10 — 목록은 파일럿 뒤 확정, 설계 범위).
- 지시문은 「뜻·용어 보존 엄격」 꼴(느슨한 지시는 붕괴 — MGA). 프롬프트 판 `rp-1`(문체·독자·원천 갈래별 틀 — 정본 파일 `tools/rephrase/src/pmodel_rephrase/prompts/rp-1/*.txt`, 해시가 요청 열쇠에 듦).

### 3.2 출력 정리(검사 전)

모델 응답에서 상투 머리말(「다음은 … 다시 쓴 글입니다:」 류 — 사전 `BOILERPLATE_HEADS_V1` 계약 상수), 응답 전체를 감싼 따옴표·강조 표지를 걷음(Nemotron-CC 후처리의 한국어판). 걷은 뒤 비면 `empty_form`. 정리 규칙 판은 검사기 판에 듦(요청 열쇠에는 안 듦).

### 3.3 법령·행정규칙 — 문언 고정(D2-0268 ③)

- 변종 종류(`law_variant_kinds`): `name_expand`(규칙 — 법령 약칭·「같은 법」을 정식 이름으로 풀어씀, GPU 없음) · `frame`(규칙 — 조문 글은 그대로 두고 앞뒤 틀만 바꿈 「… 은 ○○법 제N조 제M항이 정한 내용이다」) · `quoted_explain`(모델 — 조문 글을 따옴표로 그대로 인용하고 그 앞뒤에 설명을 씀). 규칙 : 모델 비율은 파일럿 뒤(D2-0268 끝 문장 — 설계 범위 값으로 config 제안).
- 검사 `rp.law_verbatim`: 원문 조각의 조문 문장마다(헤딩 제외) NFC·공백 정규화 뒤 **바이트 그대로** 출력에 있음. 인용 밖 글에서 원문에 없는 수·경계어 짝·조문 번호가 나오면 실패. 규칙 변종도 같은 검사를 거침(규칙 코드의 결함을 잡음).
- 쉬운 말 문체는 법령 조각에 배정하지 않음.

### 3.4 검사 — 결정적 1차(전수) + 다른 계열 LLM 2차(표본)

| 검사 id | 뜻(정본 = 공용 `factcheck.py` 사본 — §G1) | config |
|---|---|---|
| `rp.numbers` | 원문 조각과 출력의 숫자·날짜·기간 표현 다중집합(표기 정규화 뒤)이 같음 — 빠짐·더함·바뀜 모두 실패 | `synth.fact_checks` 의 numbers |
| `rp.boundary_pairs` | 원문의 「수치 + 경계어」 짝마다 출력에서 같은 수치에 같은 경계어(위치·어순 안 봄, 「및·또는」은 기록만) | `synth.legal_boundary_terms` |
| `rp.modality` | 의무(「하여야」)·가능(「할 수 있다」)·금지 표현의 문장별 대응이 같음 | modality |
| `rp.polarity` | 긍정·부정(「아니한다」「없다」) 대응이 같음 | polarity |
| `rp.proviso` | 「다만」·「단서」 구절의 수가 같고 단서 안 수치·경계어가 보존 | proviso |
| `rp.no_new_entities` | 원문에 없는 수·조문 번호·법령 이름·사람 이름 꼴이 출력에 없음(가공 인명은 판결문 꼴만 — D2-0266 ⑥) | — |
| `rp.law_verbatim` | §3.3 | 법령·행정규칙만 |
| `rp.length_ratio` | 출력 글자 수 ÷ 원문 글자 수가 계약 상수 구간 안(판 1 시작 값 0.5~2.0 — 파일럿 분포로 다음 판에서 조정, 설계 범위) | — |
| `rp.refusal` · `rp.empty_form` | 거절문·빈 양식 탐지(사전 + 꼴 규칙 — 공용 `gencore`) | `synth.refusal_detector` |
| `rp.eval_match` · `rp.eval_similar` | 출력 쪽 오염(§G7 — 같음 버림 · 닮음 표지) | Q2-157 |
| `rp.judge_entail` | **다른 계열 판정 모델**이 원문 ⇒ 출력, 출력 ⇒ 원문 양방향 함의를 각각 「예/아니오」로 답(프롬프트 판 `rj-1`, 시드·모델 기록). 하나라도 「아니오」면 실패. 대상 = 결정적 검사를 통과한 변종 가운데 `sha256("judge:<seed>:<piece id>")` 순 앞쪽 `judge_share` 몫(Q2-159) | `rephrase.judge_share` |

- **다양성은 검사가 아니라 measure**: `rephrase.diversity{<문체>: {novel_bigram_p50, p90}}`(원문에 없는 글자 2-gram 몫, config `synth.rephrase.diversity_metric`). 하한 `synth.rephrase.diversity_min_median` 은 사람 값(지금 null — 기록만). 0.80 을 넘는 변종은 표지 `diversity_high`(내용 창작 의심 — 조사 10-30, 버리지 않음).
- `fact_checks` 목록과 원칙 9 ② 의 여섯 항목(인명·숫자·날짜·조문·법령명·극성)을 맞추는 일(ingest.md §12.10.2 안건)은 이 표가 닫음: 인명·조문·법령명은 `rp.no_new_entities`·`rp.law_verbatim`, 숫자·날짜는 `rp.numbers`, 극성은 `rp.polarity`, 양태·단서는 더함(장부 기록 후보).

### 3.5 결정성·순서

입력 조각 id 순 → 변종 순으로 요청을 만들고, 산출 줄 = id 오름차순. 시드·배정은 §G4 의 sha256 규칙만. `determinism = "nondeterministic"`(§G4).

## 4. 파라미터(계약 판 1, `pmodel_rephrase.params:RephraseParams`)

| 이름 | 꼴 | 출처 | 뜻 |
|---|---|---|---|
| 입력 역할들 | `{ref, content_id, path}` | spine | §2 |
| `scope` | enum `pilot`·`all` | 레시피(단계마다 다른 config 배선 키 — 리터럴 자리가 없어서, memory 관례) | 파일럿 = 조각 산출에서 `sha256("pilot:<seed>:<unit_id>")` 순 앞 `pilot_chunks` 개만 |
| `pilot_chunks` | int ≥ 1 | config `rephrase.pilot.chunks_per_source` | 파일럿 크기 |
| `generator` · `judge` | `{name, family, repo, revision}` | config 등록부(`rephrase.generators`·`rephrase.judge_model`) | §G6 |
| `variants` | int ≥ 1 | config `rephrase.variants_per_chunk` | §3.1 |
| `styles` · `audiences` · `law_variant_kinds` | enum 목록 | config | §3.1·§3.3 |
| `law_rule_share` | 0~1 | config `rephrase.law_rule_variant_share` | 법령 변종 중 규칙 몫(파일럿 뒤) |
| `judge_share` | 0~1 | config `rephrase.judge_share` | §3.4 |
| `fact_checks` · `boundary_terms` · `min_chars` | | config `synth.*`(기존 키) | §3.4 |
| `sampling` | `{temperature, top_p, max_tokens}` | config `rephrase.sampling` | 원천 갈래별 온도는 파일럿(조사 — 미결) |
| `max_attempts` | int 1~5 | config `synth.generation.max_attempts` | §G3 |
| `source_scope` | `{all}` \| `{fraction: p}` \| null | config `rephrase.source_scope.<원천>` | KCI 범위(D2-0438 ③) |
| `seed` | int ≥ 0 | config `rephrase.seed` | §3.1·§G4 |
| `engine` | enum `vllm`·`fake` | 도구 기본 `vllm` | §G5 |
| `limit` | int \| null | spine | 공통 §A3 |
| `log_level` · `num_workers` · `engine_batch` | | — | cache_ignore |

`sheet`·`audit` 의 파라미터: `seed`(config `rephrase.seed`) · `stage1_items`·`stage2_items`·판정 문턱(config `synth.answer_audit.*` 제안 키) · `corrupted_items`(config `synth.run_guards.calibration_corrupted_items`) · 기준(`synth.run_guards.*`).

## 5. precheck · postcheck

- precheck(`generate`): 공통 §A5 + `inputs.chunks_lineage`(조각 산출의 parent clean 의 registry 판 = 이 실행의 `registry` 판 — derive 의 `inputs.registry_same` 과 같은 뜻) · `generator.receipt_matches` · `generator.files_present` · `generator.license_allowed` · `judge.family_differs` · `params.style_allowed`(물음 이끔 거부) · `scope.decided`(KCI) · `audit.passed`·`audit.same_setup`(scope all) · `audit.forbidden_in_pilot` · `reuse.same_tool`(reuse 장부의 도구 = rephrase) · `engine.available`(vLLM 이미지·GPU — 원격이면 원격에서) · `rights.train_allowed`.
- postcheck `pieces`: types `synthetic_text_jsonl` checks ∪ requires(`gen.unit_lineage`·`gen.no_held_out` 포함) + `rp.recheck`(산출 변종마다 결정적 검사를 처음부터 다시 돌려 모두 통과 — 검사 코드를 생성 모듈과 따로 import, PB-69 교훈) · `rp.units_agree`(조각 산출 id 집합 = 장부의 `generated` 의 piece_ids) · `rephrase.ledger_closure` · `rephrase.no_absolute_paths` · 공통 셋.
- postcheck `units`: types `generation_units` checks ∪ requires + `rephrase.ledger_closure`.
- postcheck `sheet`/`audit`: types 검사 + `audit.verdict_recompute`(판정식을 measure 에서 다시 셈) · `audit.frame_recompute`(표본 순서를 다시 지어 같음).

## 6. measures 와 손실 장부

`rephrase.status{generated, check_failed, gen_failed, refused, empty_form, skipped{held_out, short, generated_input, out_of_scope}}` · `rephrase.status_pct{gen_failed, refused_empty, check_failed}`(알림 게이트용) · `rephrase.checks{<검사 id>: {run, failed}}`(선언한 검사마다 run > 0 — `synth.run_guards.declared_checks_must_run`) · `rephrase.check_failed_pct` · `rephrase.judge{sampled, failed}` · `rephrase.diversity` · `rephrase.eval{match_dropped, similar_flagged, index: present|null}` · `rephrase.held_out_overlap{registry_units, blocklist_ids, eval_match_kept}`·`rephrase.held_out_overlap_total`(게이트 — §G7) · `rephrase.requests{generated, reused}` · `rephrase.tokens{in, out, accepted_out}`(생성 모델 토크나이저) · `rephrase.gpu_seconds_per_accepted_mtok`(파일럿 비교 — 예산표 교체 재료) · `rephrase.by_family`(파일럿 비교 줄) · `rephrase.ledger`(§G3 꼴) · 공통 §A3 넷. 감사: `rephrase.audit_items`·`rephrase.audit_errors`·`rephrase.audit_pass`·`rephrase.calibration_sensitivity_{synthetic,real,min}`·`rephrase.calibration_false_alarm`·`rephrase.reviewer_miss`·`rephrase.next`.

## 7. 오류(recovery 재료)

공통 §A5 + 다음. 문구 꼴 = 무엇이/왜/어떻게(공통 §A5 규약).

| 이름 | class | recovery |
|---|---|---|
| `generator_receipt_mismatch` | config | 「등록부의 repo·revision 과 영수증이 다릅니다 — `pmodel run model_fetch` 를 그 이름으로 다시 돌린 뒤 이 단계를 다시 돌립니다」 |
| `model_files_missing` | environment | 「이 기계(원격이면 원격)의 HF 캐시에 영수증 파일이 없거나 해시가 다릅니다 — 그 기계에서 같은 revision 을 내려받은 뒤 같은 명령」 |
| `generator_license_denied` | rights | 「생성 모델 라이선스가 학습 허용 목록 밖입니다 — config.local.yaml 에서 다른 생성 모델 이름을 고릅니다」 |
| `judge_same_family` | config | 「판정 모델이 생성 모델과 같은 계열입니다 — config.local.yaml `rephrase.judge_model` 에 다른 계열 이름」 |
| `audit_not_passed` | human | 「대량 생성은 감사를 통과한 뒤에만 돕니다 — `pmodel next` 가 가리키는 감사 단계를 먼저」 |
| `audit_setup_changed` | human | 「감사한 파일럿과 생성 모델·프롬프트 판·검사기 판·파라미터가 다릅니다(동결 — `synth.run_guards.freeze_during_run`). 바꾼 설정으로 파일럿부터 다시 돌립니다」 |
| `scope_undecided` | human | 「KCI 대량 범위가 정해지지 않았습니다(열린 결정 Q2-160) — 정해지면 config.local.yaml `rephrase.source_scope.kci`」 |
| `engine_unavailable` | environment | 「vLLM 엔진을 띄우지 못했습니다(이미지·GPU) — 실행 기계의 vllm 환경을 확인(설치 절차는 구현 회차 문서) 뒤 같은 명령」 |
| `sheet_stage_mismatch` | human | 「1단계 감사가 『더 봄』이 아닙니다 — 2단계 시트를 만들 까닭이 없습니다(`pmodel show <도구>_audit`)」 |
| `judgments_incomplete` | human | 「판정 양식의 빈 칸이 N 개 남았습니다 — 양식을 채워 `pmodel label import` 를 다시」 |

단위 하나의 엔진 오류·거절·검사 탈락은 **오류가 아니라 단위 상태**(§G3)입니다 — 실행은 실패하지 않음.

## 8. 표본 실행

공통 §A3 — `--limit N` 은 조각 산출의 앞 N 조각(id 순). 표본 산출은 승격하지 않으므로 감사·대량의 입력이 되지 않음 — 그래서 **파일럿은 표본 실행이 아니라 `scope = pilot` 의 정식 실행**(감사의 입력이 되어야 하므로). 외삽 `rephrase.extrapolated_full` 은 고정 몫(엔진 적재 시간)을 뺀 비율 식(공통 §A3 판 2).

## 9. tool.toml 초안

```toml
[tool]
name = "rephrase"
version = "0.1.0"
contract_version = 1
determinism = "nondeterministic"     # 생성 엔진 — 바이트 같은 재생성은 목표 아님(D2-0266 ②). reuse 가 모든 요청을 덮으면 같은 content_id(GN-04)
seeded = true
image = "pmodel/vllm"
entry = "pmodel_rephrase.cli:main"
precheck = "pmodel_rephrase.checks:precheck"
postcheck = "pmodel_rephrase.checks:postcheck"
params_model = "pmodel_rephrase.params:RephraseParams"
commands = ["generate", "sheet", "audit"]
dev_commands = ["postcheck", "toolspec"]
network = false
cache_ignore = ["log_level", "num_workers", "engine_batch"]

[run]
protocol = 1

[source]
include = ["tools/rephrase/src"]

[engines.vllm]
image = "pmodel/vllm"
[engines.fake]
image = "pmodel/data-cpu"

[[consumes]]
type = "source_chunks"
role = "chunks"
commands = ["generate"]
required = true
carries_rights = true
action = { generate = "train" }

[[consumes]]
type = "id_registry"
role = "registry"
commands = ["generate"]
required = true
carries_rights = false

[[consumes]]
type = "blocklist"
role = "blocklist"
commands = ["generate"]
required = true
carries_rights = false

[[consumes]]
type = "ngram_index"
role = "eval_index"
commands = ["generate"]
required = false          # 생산자(pbench) 안건 — 없으면 「닮음」 대조 null
carries_rights = false

[[consumes]]
type = "model_receipt"
role = "generator"
commands = ["generate"]
required = true
carries_rights = false

[[consumes]]
type = "model_receipt"
role = "judge"
commands = ["generate"]
required = true
carries_rights = false

[[consumes]]
type = "generation_units"
role = "reuse"
commands = ["generate"]
required = false
carries_rights = false

[[consumes]]
type = "gen_audit"
role = "audit"
commands = ["generate"]
required = false          # scope = all 에서 precheck audit.passed 가 요구, pilot 에서 금지
carries_rights = false

# sheet: 원천마다 고정 역할(선택) — 같은 타입 여럿을 한 역할로 받는 길은 spine 안건 S-G5
# [[consumes]] type = "generation_units" role = "law" | "admrule" | "precedent" | "manual" | "textbook" | "kci"  (commands = ["sheet"], required = false)
# [[consumes]] type = "synthetic_text_jsonl" role = "law_pieces" … (같은 여섯)
# [[consumes]] type = "gen_audit" role = "prior" (commands = ["sheet", "audit"], required = false)
# [[consumes]] type = "audit_sheet" role = "sheet" (commands = ["audit"]) · type = "audit_judgments" role = "judgments" (commands = ["audit"])

[[produces]]
type = "synthetic_text_jsonl"
role = "pieces"
commands = ["generate"]
provenance_class = "synthetic"
parents = [{ role = "chunks", from = "chunks", carries_rights = true }, { role = "registry", from = "registry", carries_rights = false },
           { role = "blocklist", from = "blocklist", carries_rights = false }, { role = "generator", from = "generator", carries_rights = false },
           { role = "judge", from = "judge", carries_rights = false }]
postcheck = ["layout.documents_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id",
             "text.nfc", "text.nonempty", "metadata.render", "metadata.triage_if_present", "metadata.origin_if_present", "metadata.doc_role_enum",
             "metadata.source_identity", "dialect.md_v1_syntax",          # is_a text_jsonl 상속
             "gen.fields", "gen.unit_lineage", "gen.no_held_out",
             "rp.recheck", "rp.units_agree", "rephrase.ledger_closure", "rephrase.no_absolute_paths",
             "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[[produces]]
type = "generation_units"
role = "units"
commands = ["generate"]
provenance_class = "synthetic"
parents = [{ role = "chunks", from = "chunks", carries_rights = true }]
postcheck = ["units.fields", "units.header", "units.order_by_id", "units.covers_input", "rephrase.ledger_closure",
             "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[[produces]]
type = "audit_sheet"
role = "sheet"
commands = ["sheet"]
provenance_class = "derived"
postcheck = ["sheet.fields", "audit.frame_recompute", "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[[produces]]
type = "gen_audit"
role = "audit"
commands = ["audit"]
provenance_class = "derived"
postcheck = ["audit.fields", "audit.verdict_recompute", "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[precheck]
items = ["params.outdated", "params.schema", "params.implemented", "params.style_allowed", "inputs.manifest", "inputs.not_sample",
         "inputs.boundary_recheck", "inputs.chunks_lineage", "upstream.revoked", "rights.train_allowed",
         "generator.receipt_matches", "generator.files_present", "generator.license_allowed", "judge.family_differs",
         "scope.decided", "audit.passed", "audit.same_setup", "audit.forbidden_in_pilot", "reuse.same_tool", "engine.available",
         "sheet.stage_matches", "judgments.complete", "output.dir_writable", "output.by_key"]

[measures]
names = ["rephrase.status", "rephrase.status_pct", "rephrase.checks", "rephrase.check_failed_pct", "rephrase.judge", "rephrase.diversity",
         "rephrase.eval", "rephrase.held_out_overlap", "rephrase.held_out_overlap_total", "rephrase.requests", "rephrase.tokens",
         "rephrase.gpu_seconds_per_accepted_mtok", "rephrase.by_family", "rephrase.ledger", "rephrase.audit_items", "rephrase.audit_errors",
         "rephrase.audit_pass", "rephrase.calibration_sensitivity_synthetic", "rephrase.calibration_sensitivity_real",
         "rephrase.calibration_sensitivity_min", "rephrase.calibration_false_alarm", "rephrase.reviewer_miss", "rephrase.next",
         "rephrase.sample", "rephrase.extrapolated_full", "rephrase.wall_seconds", "rephrase.peak_rss_mb"]

[errors]   # 공통 §A5 + §7 표

[smoke]
max_seconds = 60
network = false            # engine = fake
```

`[compat]`: 없음 — 판 1(앞 판이 없음). 옛 `synth` 산출물은 만든 적이 없음(㉠ `output/synth` 없음 — 2026-11-11 ls 로 확인할 것: 구현 회차).

## 10. 레시피 배선(초안 — recipe.yaml 에 이 회차에 넣지 않음)

단계 이름 `rephrase_pilot`(each_model: `rephrase.pilot_generators`) · `rephrase_sheet`·`rephrase_audit`·`rephrase_sheet2`·`rephrase_audit2` · `rephrase`(대량, 원천마다 run) · `rephrase_retry` — 운영자 순서는 생성 공통 §G12. `compute.external_gpu.stages` 에는 `rephrase_pilot`·`rephrase`·`rephrase_retry` 만(시트·감사는 이 기계). 게이트 초안은 §G10.

## 11. 수용 시험(RP — 번호는 구현 회차가 확정)

| # | 시험 | 음성 대조 |
|---|---|---|
| RP-01 | 결정적 검사 다섯(숫자·경계어 짝·양태·극성·단서)이 fixture 원문·변종 쌍에서 기대대로 통과·실패 | 각 검사를 끈 대역 → 그 꼴의 망친 변종이 산출에 남아 `rp.recheck` 가 잡음 |
| RP-02 | 법령 조각: `quoted_explain` 이 조문 문장을 하나 바꾸면 `rp.law_verbatim` 실패, 쉬운 말 문체는 법령에 배정되지 않음 | 공백만 다른 인용은 통과(정규화) |
| RP-03 | **생략**: 조각 셋 중 하나가 엔진 오류(fake 엔진 손잡이) → 실행은 completed, 그 조각은 `gen_failed`, 나머지 둘의 변종은 산출에 있음, 장부 보존식 성립 | 실패 조각 하나로 실행 전체를 실패시키는 대역 → 시험이 잡음 |
| RP-04 | `check_failed` 는 다시 요청하지 않고 `refused` 는 `max_attempts` 까지 다음 시드로 다시 요청 | 탈락을 다시 뽑는 대역 → 요청 수가 늘어 잡힘 |
| RP-05 | 보존 단위 조각 → `skipped(held_out)`, `held_out_overlap_total = 0`; 차단목록 열쇠와 같은 변종 → `eval_match` 로 버림 | 보존 단위 대조를 끈 대역 → `gen.no_held_out` postcheck 실패 |
| RP-06 | 물음 이끔 문체 → `param_value_not_implemented` | — |
| RP-07 | 판정 모델 계열 = 생성 계열 → `judge_same_family` | — |
| RP-08 | 2단계 판정식: 오류 0/200 → 1, 5/200 → 0, 2/200 → null, 2단계 누적 4/500 → 1, 5/500 → 0 | 점추정(≤4/200 통과) 대역 → 2/200 에서 1 을 내 잡힘 |
| RP-09 | 대량 실행이 감사의 생성 모델·프롬프트·검사기 판과 다르면 `audit_setup_changed` | — |
| RP-10 | 공용 사본(`factcheck.py`·`gencore.py`) 바이트 같음(qagen 사본과) | 한 줄 바꾼 사본 → 실패 |

공통 시험(GN — 두 도구 같은 꼴, 생성 공통 §G): GN-01 요청 열쇠에 검사기 판이 들지 않음(검사 기준만 바꾼 재실행이 `requests.generated = 0`) · GN-02 재개(샤드 중간에 죽인 뒤 같은 명령 → 끝난 샤드 재요청 0) · GN-03 레코드마다 생성 모델 계열·판·프롬프트 판·시드 · GN-04 `reuse` 가 모든 요청을 덮으면 같은 content_id · GN-05 `ngram_index` 없음 → `eval.index = null`, 「닮음」 measure null(0 아님).

## 12. 선행 연구 비교

가장 가까운 것: WRAP(문체 지정 재서술 + 원문 혼합)·Nemotron-CC(완전한 줄 단위 조각·후처리·「검증하지 않았다」고 명시)·MGA(장르 × 독자 다양화, LLM 심사 3점 이상 통과)·Active Reading(재서술 단독은 빨리 정체). 같은 점: 조각 단위 생성·문체 × 독자 배정·원문과 섞음. 다른 점: **결정적 사실 보존 검사(숫자·법률 경계어·양태·극성·단서) + 다른 계열 양방향 함의 표본 + 실제 오류를 넣은 검사기 보정 + 2단계 감사 판정식 + 출력 쪽 오염 대조 + 법령 문언 고정** — 선행 대규모 재서술은 사실 보존을 거의 검사하지 않음(조사 발견 셋 ②). 문턱 값은 「선행 연구 없음 — 우리가 처음 정하는 값」.

## 13. 구현 지시(tool-builder — 다음 회차)

- 자리 `tools/rephrase/`, 이미지 vllm(검사·감사 명령은 엔진 없이 돎). 공용 사본 정본 `factcheck.py`·`gencore.py` 를 여기 둠(§G1).
- **v1 선독(D2-0054)**: `dsm/pipeline/stages/s03_augment/_s03lib/serving.py`(엔진 추상화 — 셋을 한 인터페이스로: 가져올 생각), `promptbuild.py`(PT 프롬프트 뼈대 — 문체 지정 없던 것은 버림), `metrics.py`(자를 손 계산과 대조하는 자기 시험 — 가져옴), `shards.py`(카나리아 — 실행 중 알림, S-G3 와 맞대), `qarecheck.py`(검사를 생성 지문에서 떼어 둔 교훈 — §G4). 코드는 import 하지 않고 고쳐서 복사.

## 대기 안건(다음 판 — 계약 미작성)

- 조각 상한 토큰(D2-0438 ②)·법령 규칙 : 모델 비율·원천 갈래별 온도·독자 목록 — 원격 파일럿 뒤(설계 범위, config 제안 값 갱신).
- 다양성 하한(`synth.rephrase.diversity_min_median`) — 파일럿 분포 뒤 사람.
- `synth.rephrase.styles` 의 `question_led` 지움(D2-0268 ①) — 배선 회차(config 값 + 시험 기준선).
