# 생성 도구 공통 규약 — 조각(`chunk`)·다르게쓰기(`rephrase`)·CPT 문답 생성(`qagen`) 계약 판 1 의 공통 절 §G

> **상태(2026-11-11)**: 계약 문안만 — 코드·`tool.toml` 실파일·레시피 단계·types.toml·gates.toml 은 **아직 바꾸지 않음**(아래 초안을 구현·배선 회차가 옮김). 세 도구 계약: [`docs/tools/rephrase.md`](../tools/rephrase.md) · [`docs/tools/qagen.md`](../tools/qagen.md) · 조각 도구는 이 문서 §G2(작은 도구라 따로 문서를 두지 않음).
>
> **근거 결정**: D2-0436(두 생성 도구는 서로 독립 · CPT 용 QA 는 SFT·벤치 QA 와 목표가 다름 · 생성 실행은 원격 서버) · D2-0437 ①~⑧ · D2-0438(①~④ 를 다르게쓰기에도 · **잇는 단위 = 조각** · KCI 범위는 파일럿 뒤) · D2-0266(독립 도구·모델 역할 둘·바이트 동일 재생성은 목표 아님) · D2-0268(문언 고정·나올 때마다 다른 변종) · D2-0214 ①②(생성 ∩ 보존 = 0 게이트·학습 QA 의 평가 근접 중복은 학습 쪽에서 버림) · D2-0132(생성 품질 규칙) · D2-0092(원칙 9) · D2-0094 ①(평가 문항을 만들지 않음).
> 조사: `docs/research/2026-11-11_rephrase-tool-deep-review.md` · `docs/research/2026-11-11_cpt-qa-generation-deep-review.md` · `docs/research/2026-10-24_cpt-qa-type-design.md` · `docs/research/2026-10-30_rephrase-diversity.md`.
> 표기: 「공통 §A…」 = [`vertical-slice.md`](vertical-slice.md) 의 공통 규약(표본 실행·손실 장부·공통 precheck·결정성). 이 문서의 절은 「생성 공통 §G…」로 부릅니다.

## G0. 무엇이 공통이고 무엇이 따로인가

| | 조각 `chunk` | 다르게쓰기 `rephrase` | CPT 문답 `qagen` |
|---|---|---|---|
| 하는 일 | 정제 문서의 학습 쪽 글을 **조각**으로 나눠 조각 id 를 매김(결정적, CPU) | 조각마다 뜻을 지킨 다른 글(변종)을 생성 | 조각마다 **질문 문장만** 모델이 쓰고 정답·오답은 코드가 원문에서 고정한 문답을 생성 |
| GPU | 없음 | 있음(원격) | 있음(원격) |
| 판 올림·파라미터·검사 | 따로 | 따로 | 따로(D2-0436 ①) |
| 공통으로 지키는 것 | 조각 id 의 정본(§G2) | §G3~§G9 | §G3~§G9 |

두 생성 도구는 **서로의 산출을 읽지 않습니다**(QA 는 원문 조각에서 지음 — 다르게쓰기 글에서 문답을 짓지 않음). 셋을 잇는 것은 mix 이고, 잇는 열쇠는 조각 id 하나입니다(D2-0437 ⑦·D2-0438 ②).

## G1. derive 와의 경계, 공용 코드의 자리

1. **질문 문장을 누가 쓰나로 가름**(D2-0437 ⑧): 틀(템플릿)이 쓰면 derive, 모델이 쓰면 qagen. 답·오답·거짓 진술은 두 도구 모두 **코드**가 만듦. 원문 문장을 그대로 두고 한 낱말을 지운 빈칸은 틀이 쓴 것이라 derive 몫(매뉴얼·교재·KCI 원천을 derive 에 더하는 일은 다음 derive 판 안건).
2. derive 가 규칙으로 못 가른 것을 qagen 으로 넘기지 않음(D2-0092 ①).
3. **공용 코드 = 바이트 같은 사본**(이 저장소의 기존 방식 — `articles.py`·`typechecks.py`·`prepview.py` 선례: 도구끼리 import 하지 않고, 각 도구 단위 시험 `test_shared_modules_identical` 이 바이트 대조). 새 공용 모듈 셋:

| 모듈(파일 이름) | 내용 | 정본 자리 | 사본 |
|---|---|---|---|
| `qakit.py` | 원문 구간 찾기·잘라 내기(코드포인트), 같은 문서·같은 꼴 값으로 오답 고르기(`sha256` 순위 — derive 의 오답 규칙과 같은 꼴), 참거짓의 값 바꾸기 + 「바꾼 값이 근거에 있으면 버림」, 숫자 표기 원문 맞춤, 문항 검증기 `verify_item` | `tools/qagen/src/pmodel_qagen/qakit.py` | derive(다음 판 — 규칙 QA 유형 확장 H5 와 같은 회차에 받음) |
| `factcheck.py` | 사실 보존 결정적 검사(숫자·날짜·기간, 「수치 + 경계어」 짝, 의무·가능 양태, 긍정·부정, 「다만」 단서, 원문에 없는 수·조문·사람 이름) | `tools/rephrase/src/pmodel_rephrase/factcheck.py` | qagen(질문 문장 검사) |
| `gencore.py` | 생성 엔진 감싸개 경계(§G5), 요청 열쇠(§G4), 단위 상태 장부 쓰기(§G3), 출력 쪽 오염 대조(§G7), 감사 시트·판정식(§G8), 거절·빈 양식 탐지 | `tools/rephrase/src/pmodel_rephrase/gencore.py` | qagen |
| `prepview.py`(기존) | 정제 판 2 의 학습 쪽 보기(표시 겹 적용) | 기존 정본 그대로(derive·mix 사본과 바이트 같음 — H21) | chunk |

- **패키지로 두지 않는 이유**: 도구의 `[source].include` 는 자기 디렉터리만 담고(원천 지문 = 실행 열쇠), 공유 패키지를 넣으면 그 패키지를 고칠 때 그것을 담은 모든 도구의 실행 열쇠가 한꺼번에 바뀜 — 사본이면 각 도구가 받는 시점을 자기 판 올림으로 고름(derive 가 지금 `qakit` 을 받으면 derive 의 승인 산출물이 모두 다시 돌아야 하므로 다음 derive 판까지 받지 않음).
4. **유형 몫 상한은 두 도구 합**(D2-0437 ⑧·D2-0213 — 한 유형 ≤25%·판정 과제와 같은 꼴 ≤15%·구조 2-hop 합 ≤15%·모델 생성 ≤30%). **셈의 자리 = mix**(붙일 문답을 원천 갈래별 풀에서 고를 때) — 두 도구의 산출이 처음 한곳에 모이는 자리이기 때문. qagen 은 입력으로 받은 derive 학습 산출과 자기 산출을 합쳐 **미리 셈한 몫을 measure 로 알림만**(막지 않음). 셈 단위(건수/토큰)는 Q2-158.
5. 같은 (원천 문서, 답 구간)이 두 도구에서 나오지 않게 qagen 은 derive 가 덮은 구간을 답 후보에서 먼저 뺌(qagen.md §4). mix 는 붙이기 전에 같은 열쇠로 한 번 더 셈(교차 중복 — 걸리면 qagen 쪽을 버림).
6. qagen·rephrase 는 `bench` 를 내지 않음(D2-0094 ①).

## G2. 조각 — 정본 자리 = 별도 산출물 `source_chunks`(조각 도구 `chunk`)

**왜 별도 산출물인가**(D2-0438 ② 「조각 나누기의 정본 자리를 정할 것」): 조각을 쓰는 곳이 셋(rephrase·qagen·mix)이고 조각 크기는 도구 설정(config)입니다. 공용 코드 사본으로 하면 세 도구가 **같은 설정 값**을 따로 받아야 하고, 그 사이 설정이 바뀌면 같은 조각 번호가 다른 글을 가리킵니다(순번 id 의 함정). 산출물 하나로 두면 ① 조각 경계가 한 번만 정해지고 ② 설정이 바뀌면 새 content_id 가 생겨 세 소비자가 모두 새 입력을 받으며(조용한 어긋남 대신 「낡음」) ③ 사람이 `pmodel show` 로 조각을 직접 봄. 대안(사본 + mix 가 다시 셈해 대조)은 시끄러운 실패는 되지만 정본이 셋이 됨 — 채택 안 함.

**자리(제안 — 장부 기록 후보)**: 새 작은 도구 `chunk`(data-cpu, 결정적, GPU 없음). 기존 도구(prep·derive·mix)의 명령으로 넣지 않는 이유: 그 도구의 원천 지문이 바뀌어 **승인된 정제·파생·혼합 산출이 모두 다시 돌게 됨**(앞 단계를 낡게 하지 않는다 — 설계 원칙). rephrase 의 명령으로 두는 안은 qagen·mix 가 다르게쓰기 도구에 기대게 되어 버림.

### G2.1 입력과 출력

| 명령 | 소비(역할: 타입) | 산출(역할: 타입) |
|---|---|---|
| `chunk split` | `clean`: clean_text_jsonl(원천 하나, 권리 전달, action `train`) · `marks`: clean_marks(제어 — 정제 판 2 이면 필수, derive 와 같은 규칙) | `chunks`: `source_chunks`(is_a text_jsonl — 아래 §G9.1) |

- **글 = 학습 쪽 보기**(`prepview` 사본 — derive·mix 와 같은 함수): 중복 비대표·보존 문서·평가 겹침 구간·표 제외 등이 이미 빠진 글. 생성은 학습에 들어갈 글에서만 함.
- 제외 라벨(`labels.exclude_reason ≠ null`) 문서·`hygiene_fail` 은 조각이 없음(손실 장부 `dropped.excluded_upstream`).

### G2.2 조각 규칙 `chunk-1`

1. **경계**: 법령·행정규칙 = 조 헤딩(`## 제N조…` — derive §3.1 의 헤딩 정규식과 같은 것, 공용 사본 `articles.py`) — 한 조 = 한 조각, 조가 상한을 넘으면 항(①②…·줄 머리 번호) 경계, 그래도 넘으면 줄 경계. 판례·교재·매뉴얼·KCI = 헤딩(`#`)과 빈 줄로 가른 **문단**을 앞에서부터 차례로 묶음(D2-0438 ②). 표·코드 울타리 블록은 쪼개지 않음(한 블록이 상한을 넘으면 그 블록 하나가 조각 — `boundary = oversize_block`).
2. **크기**(도구 설정 — config, D2-0438 ②): 하한 = `synth.rephrase.min_chars`(500자, D2-0132 ② — 이웃 문단과 합쳐도 못 채우면 그 조각은 짧은 채로 두고 표시 `short`; 다르게쓰기는 이 조각을 건너뛰고 qagen 은 씀), 상한 = `chunk.max_chars`(글자 — 아래). **상한 토큰은 파일럿에서**(D2-0438 ②): 조각 도구는 토크나이저에 기대지 않고 글자(코드포인트)로만 자르고(같은 입력 → 같은 조각, 생성 모델 계열이 둘이어도 조각은 하나), 원격 파일럿이 생성 모델 토크나이저로 잰 조각 토큰 분포를 보고 목표 토큰 `chunk.max_tokens_target` 을 넘는 조각이 거의 없게 `chunk.max_chars` 를 다시 정함(설계 범위 — 사람 값 아님. 바꾸면 새 조각 산출물 → 하류가 새 입력을 받음).
3. **조각 id = 문서 id + 조각 번호**(D2-0437 ⑦): `<doc_id>#k<규칙 지문 8자>-<n:05d>`. `n` 은 문서 안 1 부터, `규칙 지문` = `sha256("chunk-1" + 정렬한 크기 설정 JSON)` 의 앞 8자(16진). 지문을 id 에 넣는 이유: 크기 설정이 바뀌면 **같은 번호가 다른 글**이 되는데, 그때 id 자체가 달라져 옛 생성 조각이 새 조각에 잘못 붙지 못함(식별자 설계 — 순번만으로 신원을 삼지 않음).
4. 조각은 문서 글을 빈틈·겹침 없이 덮음(`chunk.cover` — 조각들을 이으면 학습 쪽 보기 글과 같음). 그래서 mix 는 생성 조각이 하나도 없는 문서도 조각 순서대로 원문을 이어 원래 문서와 같은 글을 얻음.

### G2.3 measures·검사·tool.toml 초안

- measures: `chunk.counts{docs, chunks, short, oversize_block, by_boundary{article, clause, line, paragraph}}` · `chunk.chars{p50, p90, max}` · `chunk.ledger`(단위 = 문서, `in = out + Σ dropped{excluded_upstream, empty_view}`) · 공통 §A3 넷.
- postcheck: types `source_chunks` checks ∪ requires + `chunk.recompute`(입력에서 다시 잘라 같은 조각·같은 id) · `chunk.cover` · `chunk.ledger_closure` · `chunk.no_absolute_paths` · 공통 셋.

```toml
[tool]
name = "chunk"
version = "0.1.0"
contract_version = 1
determinism = "deterministic"
seeded = false
image = "pmodel/data-cpu"
entry = "pmodel_chunk.cli:main"
precheck = "pmodel_chunk.checks:precheck"
postcheck = "pmodel_chunk.checks:postcheck"
params_model = "pmodel_chunk.params:ChunkParams"
commands = ["split"]
dev_commands = ["postcheck", "toolspec"]
network = false
cache_ignore = ["log_level", "num_workers"]

[run]
protocol = 1

[source]
include = ["tools/chunk/src"]

[[consumes]]
type = "clean_text_jsonl"
role = "clean"
required = true
carries_rights = true
action = { split = "train" }

[[consumes]]
type = "clean_marks"
role = "marks"
required = false          # 정제 판 2 의 clean 이면 precheck inputs.marks_required 가 요구(derive 판 3 과 같은 규칙)
carries_rights = false

[[produces]]
type = "source_chunks"
role = "chunks"
commands = ["split"]
provenance_class = "derived"
parents = [{ role = "clean", from = "clean", carries_rights = true }, { role = "marks", from = "marks", carries_rights = false }]
postcheck = ["layout.documents_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id",
             "text.nfc", "text.nonempty", "metadata.render", "metadata.triage_if_present", "metadata.doc_role_enum", "metadata.origin_if_present",
             "metadata.source_identity", "dialect.md_v1_syntax",          # is_a text_jsonl 에서 상속한 checks ∪ requires
             "chunk.fields", "chunk.lineage",
             "chunk.recompute", "chunk.cover", "chunk.ledger_closure", "chunk.no_absolute_paths",
             "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[precheck]
items = ["params.outdated", "params.schema", "params.implemented", "inputs.manifest", "inputs.not_sample", "inputs.boundary_recheck",
         "inputs.marks_required", "upstream.revoked", "rights.train_allowed", "output.dir_writable", "output.by_key"]

[measures]
names = ["chunk.counts", "chunk.chars", "chunk.ledger", "chunk.sample", "chunk.extrapolated_full", "chunk.wall_seconds", "chunk.peak_rss_mb"]
```

파라미터(`pmodel_chunk.params:ChunkParams`): `clean`·`marks`(spine) · `min_chars`(config `synth.rephrase.min_chars`) · `max_chars`(config `chunk.max_chars`) · `limit`(공통 §A3) · `log_level`·`num_workers`(cache_ignore). 오류: 공통 §A5 + `input_invalid`(marks 가 clean 을 덮지 않음 — recovery 「정제 가로지름(`pmodel run clean_cross`)을 이 정제 산출로 다시 돌린 뒤 이 단계를 다시 돌립니다」). 수용 시험 CK-01(조 헤딩 넷 꼴·항 경계·줄 경계) · CK-02(문단 묶기 하한·상한, 표 블록 안 쪼갬) · CK-03(`chunk.cover` — 조각을 이으면 보기 글과 같음; 음성 대조: 조각 하나를 한 글자 줄인 산출 → 실패) · CK-04(크기 설정을 바꾸면 모든 조각 id 의 지문이 바뀜; 음성 대조: 지문을 빼고 번호만 쓴 대역 → 옛 생성 조각이 새 조각 id 와 맞아떨어져 시험이 잡음) · CK-05(같은 입력 두 번 → 같은 content_id).

## G3. 단위 상태 기록 — 생략할 수 있게(D2-0437 ⑦·D2-0438 ②)

두 생성 도구는 **조각마다(qagen 은 조각 안 문항 자리마다도) 상태를 산출에 적습니다.** 일부 단위가 실패해도 실행은 실패하지 않습니다 — 실패 몫은 measures·손실 장부로 세고, 몫이 상한을 넘으면 **알림**(advisory 게이트, 막지 않음 — 상한 값 Q2-153).

- 산출은 둘로 나눔: ① **조각 산출**(rephrase `pieces` — synthetic_text_jsonl / qagen `items` — synthetic_jsonl): **채택된 것만** ② **단위 장부** `units`(새 타입 `generation_units`): 입력 조각 **전부**의 상태·이유·요청 열쇠·모델 응답(감사·재사용 재료). **소비자(mix)는 조각 산출만 읽습니다** — 장부는 감사(`sheet`)·재사용(`reuse`)·사람이 읽음. 「없는 조각」은 조각 산출에 줄이 없는 것으로 나타나고, 그 이유는 장부에 있음.
- **상태 닫힌 목록**(`status`): `generated`(생성되어 검사 통과 — 조각 산출에 있음) · `check_failed`(검사 탈락 — `reasons` = 걸린 검사 id) · `gen_failed`(생성 실패 — 엔진 오류·시간 초과·길이 잘림 `finish_reason = length`·출력 꼴 해석 실패) · `refused`(거절) · `empty_form`(빈 양식·질문 되풀이 빈 답) · `skipped`(생성 전 제외 — `reasons` ∈ `held_out`(보존 단위) · `short`(하한 미만) · `generated_input`(입력이 생성물 — 재서술의 재서술 금지) · `covered`(qagen — 답 후보가 모두 derive 가 덮은 구간) · `no_slot`(qagen — 답 후보 없음) · `out_of_scope`(이 실행이 맡지 않은 원천·범위, KCI 표본 범위 등 — D2-0438 ③)).
- **결함과 정책 폐기를 다른 통으로**: `gen_failed`·`refused`·`empty_form` 은 다음 시드로 다시 요청(최대 `synth.generation.max_attempts` — config 제안 기본 2, 시도마다 시드 = §G4 식의 `attempt` 칸). **`check_failed` 는 다시 요청하지 않음** — 검사를 통과할 때까지 다시 뽑으면 검사기가 못 잡는 오류가 남는 쪽으로 쏠리기 때문(설계 범위 안의 결정 — 장부 기록 후보). `skipped` 는 요청을 보내지 않음.
- **손실 장부**(공통 §A4 꼴): `<도구>.ledger = {in: 조각 수, out: generated 수, dropped{check_failed, gen_failed, refused, empty_form, skipped_<이유>}}`, 보존식 `in = out + Σ dropped`. qagen 은 단위 = 문항 자리(조각 장부와 문항 장부 둘, §qagen.md §8).
- 조각 하나가 실패해도 **같은 문서의 다른 조각은 그대로 씀**(D2-0438 ② — 「조각 하나 실패 시 문서 전체 폐기」 안은 채택하지 않음).

## G4. 요청 열쇠 · 재사용 · 재개 · 결정성

- **요청 열쇠** `request_key = "sha256:" + sha256(canonical JSON({model: {repo, revision, receipt_content_id}, engine: {name, version}, prompt: {id, sha256}, sampling: {temperature, top_p, max_tokens, ...}, seed, input: {unit_id, chunk_sha256}, assignment: <도구별 배정 — 변종 번호·문체·독자 / 답 구간·꼴>, attempt}))`. **검사기 코드·검사 기준은 넣지 않음** — 검사만 바뀌면 생성을 다시 하지 않고 재사용(v1 교훈: 검증 파일이 생성 지문에 들어가 고칠 때마다 캐시가 깨짐 — `dsm/pipeline/stages/s03_augment/_s03lib/qarecheck.py` 머리말 ㉠ 읽음).
- **시드**: `seed = int(sha256("gen:<도구>:<base seed>:<unit_id>:<배정>:<attempt>")[:8], 16)` — 요청마다 따로(vLLM 의 요청별 시드).
- **재사용(실행 사이)**: 선택 입력 `reuse`(generation_units — 앞선 같은 도구 실행의 장부)를 주면 같은 `request_key` 의 응답을 장부에서 읽고 엔진에 보내지 않음. 파일럿 → 대량 생성, 검사기만 바꾼 재실행이 이 길. measure `<도구>.requests{generated, reused}` — manifest 에 「재사용 / 새 실행」이 갈려 보임(조사 §3.9 DataDreamer 착상). 재사용은 **명시 입력**이라 계보(parents)에 남음 — 작업 영역(`work/`)에 숨은 캐시를 두지 않음.
- **재개(실행 안)**: spine 의 부분 산출 규약(spine.md §5.4 「쓰기 규약」 `_partial/<derivation_key>/`) — 샤드(조각 묶음) 단위 receipt, 같은 명령 다시 → 끝난 샤드를 건너뜀.
- **결정성 선언**: `determinism = "nondeterministic"`, `seeded = true`. 바이트 같은 재생성은 목표가 아님(D2-0266 ② — 생성 산출은 불변 보관·기록으로 재현성을 보장). 다만 **같은 `reuse` 입력이 모든 요청을 덮으면 같은 content_id**(엔진을 부르지 않으므로) — 수용 시험 GN-04.

## G5. 생성 엔진 감싸개 경계

- 도구 코드는 엔진을 `gencore.Engine` 하나로만 부름: `open(model_dir, decl, opts) → Engine` · `generate(requests: list[Request]) → list[Response]` · `close()`. `Request = {request_key, messages[{role, content}], sampling, seed}`, `Response = {request_key, text, finish_reason ∈ {stop, length, error}, tokens_in, tokens_out, error?}`. 엔진 고유 객체(vLLM `LLM`·`SamplingParams`)는 감싸개 밖으로 나오지 않음.
- 엔진 표(`[engines.*]`): `vllm`(이미지 `pmodel/vllm` — 설계 §11, 오프라인 env, 접두 캐시 켬, 텐서 병렬 = 그 기계 GPU 수 — 장비 값을 선언으로 읽지 않고 실행 때 장치에서 읽음, eval 과 같은 방침) · `fake`(CPU 가짜 — 응답 = 요청 열쇠의 sha256 에서 결정적으로 지은 글·시험 손잡이 `PMODEL_<도구>_ENGINE=fake`, eval 선례). 엔진 이름·판은 레코드와 manifest 에 기록.
- **틀**: 생성 모델은 지시 모델이라 그 토크나이저의 채팅 틀로 프롬프트를 렌더(생성 쪽 일 — CPT 산출 글에는 채팅 틀이 없음). 생각 모드는 등록부 선언 `thinking`(off_method·off_value)대로 **끔**(기준점 선례 D2-0384 B1).
- 배치 불변 모드는 쓰지 않음(D2-0266 ② — 실측 안 함).

## G6. 생성 모델 — 등록부 이름만, 레코드마다 계열·판

- 모델은 config 등록부 `base_model.models` 의 **이름**으로만 부름(D2-0383 ②). 쓰는 절: `synth.generator_model`(공통 기본 — 지금 값 그대로), 도구별 덮어쓰기와 파일럿 비교 목록은 config 제안(rephrase.yaml·qagen.yaml).
- **입력 = `model_receipt`**(ckpt fetch 산출 — 고정 revision·파일 sha256). 추론 전용이라 ckpt import(반입·구조 어댑터)를 거치지 않음 — 30B MoE 처럼 학습 어댑터가 없는 구조도 생성에는 씀. precheck `generator.receipt_matches`(영수증 repo·revision = 등록부 항목) · `generator.files_present`(실행하는 기계의 HF 캐시에 영수증 파일이 sha256 까지 같음 — 원격이면 원격 캐시) · `generator.license_allowed`(영수증 카드 license ∈ `base_model.training_licenses` — 생성물이 학습 자료가 되므로 학습 후보와 같은 허용 목록, D2-0388 을 생성 모델에 넓혀 읽음 — **장부 기록 후보**, 조율자 확인).
- **판정 모델(rephrase)·왕복 검사 모델(qagen)은 생성 모델과 다른 계열**(`family` 비교 — D2-0035 를 판정에도 넓힘, 조사 §④). precheck `judge.family_differs`.
- **두 계열 파일럿 비교**(D2-0437 ①·D2-0438 ①): 파일럿 범위(`scope = pilot`) 생성을 등록부 이름 목록의 모델마다 한 run 씩(spine `each_model` — config 목록에서 run 을 펼침) 돌려 **사실 보존 통과율**(검사기 통과 몫)·채택 토큰당 GPU 시간·다양성을 비교. 고르는 일은 사람(config 값을 고침). 대량 생성에 하나만 쓸지 둘을 나눠 쓸지는 Q2-155.
- 레코드마다 `generator{name, family, repo, revision}`·`engine{name, version}`·`prompt{id, sha256}`·`sampling`·`seed`·`request_key` 를 적음 — 계열별로 나눠 분석할 수 있게(D2-0437 ①).

## G7. 출력 쪽 오염 대조 · 「생성 산출 ∩ 평가 보존 단위 = 0」

- **입력 쪽**(이미 있음): 학습 쪽 보기(§G2.1)가 보존 문서·평가 겹침 구간을 뺌. 생성 도구는 `registry`(id_registry)를 다시 대조해 보존 단위 조각은 `skipped(held_out)`(이중 안전장치).
- **출력 쪽**(D2-0437 ④·D2-0438 ①): 생성 글(재서술 글·질문·정답·진술)을 평가 문항(봉인·개발 기출 — 줄기 + 정렬 보기)과 대조.
  - **같음** → 버림(`check_failed`, 이유 `eval_match`): 차단목록 `blocklist` 파생 층(정규화 `norm-1` 해시 — question·question_answer·title_answer)과 같은 규칙으로 지은 열쇠가 일치. 차단목록은 봉인 문항의 글을 담지 않으므로 봉인 1회 규칙에 닿지 않음.
  - **애매하게 닮음** → 채택하되 표지 `flags: ["eval_similar"]` + 닮은 평가 문항 id(`eval_refs`)를 레코드에 남김 → 평가 보고를 「닮은 학습 조각 있음/없음」으로 나눔(eval·보고 쪽 일). 재료 = **평가 대조 색인**(타입 `ngram_index` — 지금 자리표시. 평가 문항의 글자 5-그램 MinHash 서명·짧은 글 전체 일치 해시만 담고 글은 담지 않음, 생산자 pbench — **types·pbench 안건**). 색인이 아직 없으면 이 대조는 돌지 않고 measure 를 `null`(「재지 않음」 — 0 이 아님)로 둠. 문턱은 Q2-157.
  - 학습 QA 와 평가 문항의 **질문 근접 중복은 학습 쪽에서 버림**(D2-0214 ②)은 「같음」 층이 맡고, pbench 의 길이 적응형 근접 중복 기준(pbench.md §18.1)과 같은 함수를 씀(색인이 생길 때).
- **게이트 「생성 산출 ∩ 평가 보존 단위 = 0」**(D2-0214 ①·D2-0437 ④): 각 생성 도구 measure `<도구>.held_out_overlap{registry_units, blocklist_ids, eval_match_kept}` — 조각 산출 레코드 가운데 ① 원천 조각이 registry 단위(문서·항목)에 속하는 수 ② 차단목록 id 층에 걸리는 수 ③ 「같음」인데 남은 수, 합이 **0**. postcheck `gen.no_held_out`(같은 것을 산출물에서 처음부터 다시 셈 — 자기 인증 금지, PB-69 교훈)으로 막고, gates.toml 에 구조 게이트(threshold 0, structural, blocking, frozen)로도 둠(초안 §G10). mix 는 붙이기 전에 v0.1·v1 차단목록으로 다시 걸러 생성 단계를 낡게 하지 않음(D2-0436 끝 문장·mix.md 다음 판 안건).

## G8. 검사기 보정과 감사 — 어느 명령·어느 사람 자리에서 도나

흐름(두 도구 같음 — 감사 대상의 뜻만 다름: rephrase = 뜻 보존, qagen = 정답 정확성):

```
generate --scope pilot (모델마다 한 run)          … 기계 측정: 통과율·처리량 → 사람이 생성 모델을 고름(config)
   │ pieces/items + units
   ▼
sheet --stage 1   → audit_sheet (사람용 시트: 표본 + 코드로 망친 표본, 가림)
   │                     ▲ 사람이 읽고 판정을 적음 → audit_judgments (반입 길 = spine 안건 S-G2)
   ▼                     │
audit --stage 1   → gen_audit (감사·보정 판정 measures) → 게이트(blocking) ── PASS → 승격
   │  판정 「더 봄」(1~4건)                                               FAIL → 대량 생성 금지(사람에게)
   ▼
sheet --stage 2 (300건 더) → 사람 → audit --stage 2 → gen_audit(누적 500)
   ▼ PASS 로 승격된 gen_audit 만
generate --scope all (대량)  … precheck audit.passed · audit.same_setup(동결 — 생성 모델·프롬프트 판·검사기 판·파라미터가 감사한 파일럿과 같음)
```

- **표본 틀**(제안 — 사람 값은 Q2-154): 파일럿 장부의 **검사 전 생성분**(`generated` + `check_failed` — 검사기가 버린 것도)에서 `sha256("audit:<seed>:<unit_id>…")` 순서로 차례로 뽑아 **검사 통과분이 200 건이 될 때까지** 뽑음(1단계). 그래서 ① 감사 오류율 = 검사 통과분 200 가운데 사람이 「틀림」으로 본 수(학습에 들어갈 것의 오류율) ② 헛경보 = 뽑힌 것 가운데 사람이 「맞음」으로 본 것을 검사기가 버린 몫(치우침 없는 추정 — 같은 순서로 뽑았으므로) ③ **실제 오류 묶음** = 뽑힌 것 가운데 사람이 「틀림」으로 본 것 전부(검사기가 잡은 것·놓친 것) ④ **합성 오류 묶음** = 검사 통과분에서 코드로 망친 40(재서술: 수치 바꿈·경계어 바꿈·극성 뒤집음·조건 한 구절 빼기 / 문항: 정답 조문 바꿈·수치 바꿈·극성 뒤집음 — config `synth.run_guards.calibration_corrupted_items`). 합성 오류도 사람 시트에 **가려 섞음** — 사람이 그것을 놓친 몫이 감사 자체의 질(사람 놓침률)로 남음.
- **감도는 두 묶음 따로 보고하고 둘 다 기준**(D2-0437 ③): `calibration_sensitivity_synthetic` ≥ `synth.run_guards.calibration_min_sensitivity` 그리고 `calibration_sensitivity_real` ≥ 같은 값 — 실제 오류 수가 최소 수(Q2-154 ②) 미만이면 실제 묶음 감도는 보고만 하고 판정에서 뺌(measure 값은 두되 판정용 칸 `null`). 헛경보 ≤ `calibration_max_false_alarm`.
- **2단계 판정식**(D2-0437 ② — 값의 자리 config `synth.answer_audit` 제안 키 넷): 1단계 200 건 중 오류 0 → 통과 · 5 이상 → 불통과 · 1~4 → 300 건 더 봐서 500 건 중 4 이하 통과. 도구가 measure `<도구>.audit_pass` 를 `1`(통과)·`0`(불통과)·`null`(더 봄 — 게이트가 「판단 불가」로 사람을 부름)로 냄 → 게이트는 spine 의 3값 판정 그대로(새 판정 규칙 불필요). 판정식은 `gencore.audit_verdict` 한 곳(정본 식) + postcheck 재계산.
- **사람 자리**: ① 시트를 읽고 판정을 적음(사람 시간 — 데이터 계획 2판 §4.14 표, `people.data_work_person_days` 안. 1단계 사람 읽기 = 200 ÷ 검사 통과율 + 40 건) ② 「더 봄」이면 2단계 시트 ③ 파일럿 비교 뒤 생성 모델을 고름(config 값) ④ 게이트 불통과 시 다음 행동(프롬프트·모델을 바꿔 파일럿을 다시 — 자동 재실행 없음). 승인 명령(`pmodel decide`)은 판정 「판단 불가」·불통과일 때만 올라옴(PASS 는 blocking 게이트 통과로 자동 승격).

## G9. 타입 추가안(types.toml — 이 회차에 쓰지 않음, 구현 회차가 옮김)

### G9.1 `source_chunks`(새)

```toml
[types.source_chunks]
status = "v1-draft"   # 생산자 chunk split 계약 판 1(docs/design/generation-common.md §G2)
is_a = "text_jsonl"
provenance_class = "derived"
summary = "정제 문서의 학습 쪽 보기를 조각으로 — 레코드 하나 = 조각 하나(id = 조각 id). 다르게쓰기·문답 생성·혼합이 잇는 열쇠"
files = ["documents/shard_{idx:06d}.jsonl.zst", "chunks.json"]
record = "text_jsonl + metadata{chunk{rule, rule_digest, doc_id, n, start, end, sha256, chars, boundary, short}, source_doc_id}"
# id = "<doc_id>#k<rule_digest>-<n:05d>". start·end = 그 문서 학습 쪽 보기 글의 코드포인트 반열린 구간. sha256 = 조각 글(NFC) 해시.
# chunks.json = {rule, rule_digest, settings{min_chars, max_chars}, view{prepview_rules, marks_content_id}, inputs[{role, content_id}], counts{docs, chunks}}
checks = ["chunk.fields"]          # metadata.chunk 의 키·boundary 닫힌 값(article·clause·line·paragraph·oversize_block)·id 가 doc_id·rule_digest·n 과 맞음
requires = ["chunk.lineage"]       # 소비자(rephrase·qagen·mix): metadata.source_doc_id 가 parent clean 의 문서이고 exclude_reason 이 null, 문서마다 n 이 1 부터 빈칸 없음
```

### G9.2 `synthetic_text_jsonl`(자리표시 → 채움 — rephrase 의 조각 산출)

```toml
[types.synthetic_text_jsonl]
status = "v1-draft"   # 생산자 rephrase generate 계약 판 1
is_a = "text_jsonl"
provenance_class = "synthetic"
summary = "다르게쓰기 글 — 레코드 하나 = 조각 하나의 변종 하나(채택분만). 모든 레코드에 원천 조각 id"
files = ["documents/shard_{idx:06d}.jsonl.zst"]
record = "text_jsonl + metadata{origin_method = llm_permitted, origin_model, doc_role = corpus, gen{unit_id, source_doc_id, chunk_sha256, variant, style, audience, generator{name, family, repo, revision}, engine{name, version}, prompt{id, sha256}, sampling, seed, request_key, checks{<검사 id>: pass|skip}, judge?, flags[], eval_refs[]}}"
# id = "<unit_id>~r<variant:02d>". 문서 순서 = id 오름차순(조각 id 순 → 변종 순).
checks = ["gen.fields"]            # metadata.gen 의 키가 모두 있고 checks 값 ∈ {pass, skip}(fail 인 레코드는 이 산출에 없음), flags ⊆ {eval_similar}
requires = ["gen.unit_lineage",    # 소비자(mix): gen.unit_id 가 parent source_chunks 의 레코드이고 chunk_sha256 이 같음
            "gen.no_held_out"]     # 소비자(mix): §G7 게이트와 같은 셈이 0
```

### G9.3 `synthetic_jsonl`(자리표시 → 채움 — qagen 의 문항 산출, is_a training_jsonl 그대로)

`training_jsonl` 의 꼴(messages·meta.qa)을 그대로 이어받고(mix 의 차단목록 파생 층 대조가 `meta.qa` 로 같은 코드 길을 씀), meta 에 `gen{…}`(위와 같은 칸 + `form`·`answer{span, start, end, sentence, sentence_start, sentence_end}`·`options?`·`truth?`)를 더함 — 정의는 qagen.md §3. **messages 는 구조 칸일 뿐 CPT 글의 채팅 틀이 아님** — mix 가 평문 틀로 렌더(D2-0052·`training_jsonl.plain`). requires 에 `gen.unit_lineage`·`gen.no_held_out` 를 더하고 상속 requires(`split.no_registered_units`·`record.lineage`)는 그대로.

### G9.4 `generation_units`(새 — 단위 장부)

```toml
[types.generation_units]
status = "v1-draft"   # 생산자 rephrase·qagen generate 계약 판 1
provenance_class = "synthetic"
summary = "생성 단위 장부 — 입력 조각(qagen 은 문항 자리도) 전부의 상태·이유·요청·응답. 조각 산출의 소비자는 읽지 않음"
files = ["units.json", "units/shard_{idx:06d}.jsonl.zst"]
record = "{id, kind, unit_id, status, reasons[], attempts, requests[{request_key, seed, attempt, finish_reason, tokens_in, tokens_out, response_sha256, response?}], piece_ids[], checks{<검사 id>: pass|fail|skip}}"
# kind = unit(조각) | slot(qagen 문항 자리). status = §G3 닫힌 목록. response = 모델 응답 글(재사용·감사 재료 — generated·check_failed·refused·empty_form 에만).
# units.json = {tool, contract_version, scope, generator{name, family, revision}, prompt{id, sha256}, checker_version, inputs[{role, content_id}], counts{<status>: n}}
checks = ["units.fields", "units.header", "units.order_by_id"]
requires = ["units.covers_input"]  # 소비자(sheet·reuse): 입력 source_chunks 의 조각마다 kind = unit 줄이 정확히 하나
```

### G9.5 `audit_sheet` · `audit_judgments` · `gen_audit`(새 — 감사)

- `audit_sheet`: `sheet.json{stage, seed, frame, counts{accepted, rejected, corrupted}}` + `rows/`(줄 = `{row_id, unit_id?, shown{원문 조각, 생성 글 또는 문항}, ...}` — 사람에게 보이는 칸만, 망침 여부·검사기 결과는 `key/` 에 따로 — 시트 화면에 내지 않음). 원문이 평가 보존 단위가 아니므로(§G7) 봉인 글이 들어가지 않음.
- `audit_judgments`: `{row_id, verdict ∈ {correct, wrong, unsure}, error_kind?, reviewer}` — **생산자 = 사람**(반입 길 = spine 안건 S-G2). `unsure` 는 「틀림」으로 셈(보수 쪽 — 설계 범위).
- `gen_audit`: `audit.json{stage, n_accepted, errors, verdict, sensitivity{synthetic, real, real_n}, false_alarm, reviewer_miss, setup{generator, prompt, checker_version, params_sha256, pilot_units_content_id}}` — 대량 생성 precheck `audit.same_setup` 이 `setup` 을 읽음.

## G10. gates.toml 초안(배선 회차가 옮김 — 지금 파일의 `synth.*` 게이트 넷은 stage `synth` 이름이라 그때 두 도구로 갈라 옮기고 지움)

| 게이트(초안 이름) | stage · role | measure | 판정 | 성격 |
|---|---|---|---|---|
| `<도구>.calibration_sensitivity` | `<도구>_audit` · audit | `<도구>.calibration_sensitivity_min`(두 묶음 중 판정 칸의 작은 값) | ≥ `synth.run_guards.calibration_min_sensitivity` | blocking(D2-0132 ⑤) |
| `<도구>.calibration_false_alarm` | 같음 | `<도구>.calibration_false_alarm` | ≤ `synth.run_guards.calibration_max_false_alarm` | blocking |
| `<도구>.audit_pass` | 같음 | `<도구>.audit_pass`(1/0/null) | ≥ 1(structural — 판정식은 도구가 config 값으로 셈, basis D2-0437 ②) | blocking |
| `<도구>.fact_check`(rephrase 만) | `<도구>_pilot` · pieces | `rephrase.check_failed_pct` | ≤ `synth.fact_check_fail_max_pct` | blocking — **파일럿에만**(대량 생성에서는 알림 게이트로) |
| `<도구>.held_out_overlap` | `<도구>`(파일럿·대량 모두) | `<도구>.held_out_overlap_total` | = 0(structural, frozen, basis D2-0214 ①·D2-0437 ④) | blocking |
| `<도구>.loss_alert` | `<도구>` 대량 | `<도구>.status_pct{gen_failed, refused_empty, check_failed}` | ≤ Q2-153 의 값 | **advisory**(알림만 — D2-0437 ⑦) |

## G11. 원격 실행 전제와 spine 안건

- 두 생성 도구의 실행(생성)은 원격 서버(D2-0436 ③): 주소가 오면 `pmodel.toml [hosts.<이름>]`·config `compute.external_gpu`(enabled·host·stages = 생성 단계 이름들)에 적음 — 그 전까지 enabled = false 그대로(지금은 이 기계에서 `fake`·작은 모델로만 배선 시험). 조각 도구·감사 명령(`sheet`·`audit`)은 GPU 가 없어 이 기계에서 돎(단계를 나눠 `external_gpu.stages` 에 생성 단계만).
- 지금 ssh 실행기는 원격이 **같은 출력 디스크**를 본다고 전제(spine.md §5.4 — 탐침 실패면 `executor_unavailable`). 원격 HF 캐시에도 생성·판정 모델 파일이 영수증과 같아야 함(§G6 precheck).

**spine 안건(적기만 — 이 회차에 spine 계약을 고치지 않음)**:
- **S-G1 공유 마운트가 안 될 때의 보내기·받기**: 원격이 출력 디스크를 못 보면 ① 입력 산출물(조각·차단목록·registry·영수증 — content_id 로 지정)을 원격에 보내고 해시 검증 ② 원격 run 디렉터리의 status·stdout·산출을 받아 와 manifest 재해시 검증 뒤 이 기계 출력 루트에 넣기(ArtifactWriter 의 「manifest 마지막」 규칙 유지) ③ 원격 모델 파일 위치(HF 캐시)는 `[hosts.*]` 의 선택 키. 옛 미룸(Q2-102 → D2-0147 로 닫힘)을 다시 엶 — 주소를 받을 때 확인.
- **S-G2 사람 판정 파일을 산출물로 들이는 길**(감사 `audit_judgments`): 가칭 `pmodel label import <시트 산출물> <파일>` — 시트 산출물 id·`row_id` 집합이 맞는지 보고 불변 산출물(manifest, 생산자 = human)로 기록. 이 길이 없으면 감사 명령이 돌 수 없어 **대량 생성이 막힘**(계획 P5 의 `pmodel label` 과 같은 길로 묶을 수 있음).
- **S-G3 실행 중 몫 알림**: 대량 생성은 길어서(채택 1억 토큰당 약 90~180 GPU-h 어림 — D2-0437 ⑧, 파일럿 실측으로 바꿈) 끝난 뒤 알림 게이트만으로는 늦음(v1 교훈: 다 만든 뒤 판정하면 통째로 버림 — `dsm/pipeline/stages/s03_augment/_s03lib/shards.py` 머리말 ㉠). 도구가 샤드마다 `logs/progress.json`(상태별 누적 몫)을 쓰고, spine 이 `extrapolation_exceeded` 처럼 기다리는 동안 그 몫이 알림 상한을 넘으면 알림 한 번(막지 않음 — 운영자가 `--cancel`). 그 전까지는 stdout 진행 줄로만.

- **S-G5 같은 타입 입력 여럿을 한 역할로**: 감사 시트는 원천마다 하나인 파일럿 산출 여럿을 한꺼번에 받아 층화해 뽑아야 하는데, 지금 레시피는 역할당 참조 하나. 판 1 은 원천 갈래 이름의 고정 선택 역할(`law`·`admrule`·`precedent`·`manual`·`textbook`·`kci`)로 받음(도구 쪽 이름 — spine 은 분야 중립 그대로). 목록 역할이 생기면 그것으로 바꿈.
- **S-G4 도구가 주는 「다음 할 일」**: 감사 1단계가 「더 봄」(measure `audit_pass = null`)이면 게이트가 「판단 불가」로 결정 대기에 올라가는데, 이때 할 일은 승인이 아니라 2단계 시트입니다. spine 이 산출 measure `<도구>.next{stage, reason}`(도구가 적는 다음 단계 이름 — 레시피에 있는 단계만)를 읽어 `pmodel next`·`pmodel decide` 화면에 그 단계를 먼저 보이게(지금은 결정 항목 문구로만 안내). 도구가 다른 단계의 상태를 바꾸지 않는 원칙은 그대로 — 안내만.

## G12. 운영자 명령 순서표 — 에이전트 없이 `pmodel` 명령만으로(사람 지시 — 상시 원칙 재확인, 2026-11-11)

모든 일은 레시피 단계 하나 = 도구 명령 하나로 돌고, 사람 몫은 **명령이 내보낸 양식 파일에 적고 명령으로 들여오는** 꼴입니다. LLM 판정·왕복 검사는 에이전트가 아니라 **도구 안의 엔진 단계**(모델 이름·판·프롬프트 판·시드를 레코드에 기록)입니다. 아래 단계 이름은 배선 회차가 recipe.yaml 에 넣을 초안이고(지금 레시피에는 없음), `<도구>` = `rephrase` 또는 `qagen`.

| # | 명령 | 하는 일(도구 명령) | 사람 몫 | 다음을 정하는 것 |
|---|---|---|---|---|
| 0 | (사람) config.local.yaml 에 원격 주소·생성 모델 이름 | `compute.external_gpu`·`pmodel.toml [hosts.*]`·`<도구>.pilot_generators` | 값 적기 | `pmodel show config` |
| 1 | `pmodel run model_fetch`(기존 ckpt fetch 단계에 생성·판정 모델 이름을 더함) | 영수증 `model_receipt` | — | 승인(`pmodel decide` — 기존 반입 사슬 규칙) |
| 2 | `pmodel run chunk` | `chunk split` — 원천마다 조각 산출 | — | 게이트 없음 → `pmodel decide` 승인 |
| 3 | `pmodel run <도구>_pilot` (원격 ssh) | `<도구> generate --scope pilot`, 모델마다 run(each_model) — 결정적 검사·다른 계열 판정/왕복 검사·출력 쪽 오염 대조 전부 이 안 | — | measure 비교표(`pmodel show <도구>_pilot`) |
| 4 | (사람) 생성 모델 고르기 | — | config.local.yaml `<도구>.bulk_generators` 에 이름(Q2-155) | — |
| 5 | `pmodel run <도구>_sheet` | `<도구> sheet` — 고른 모델의 파일럿에서 1단계 표본 뽑기 + 코드로 망친 표본 섞기 → 시트 산출물 안에 **양식 파일**(`form/judgments.tsv` — 줄마다 row_id·빈 판정 칸) | — | 화면에 양식 경로와 다음 명령 |
| 6 | (사람) 양식 채우기 → `pmodel label import <시트 산출물> <채운 파일>` | 판정 반입(`audit_judgments` — spine 안건 S-G2) | 시트 읽고 판정 적기 | — |
| 7 | `pmodel run <도구>_audit` | `<도구> audit` — 감사 오류·감도(두 묶음)·헛경보·2단계 판정 | — | PASS → 자동 승격, FAIL → 결정 대기(프롬프트·모델 바꿔 3 부터), 「더 봄」 → 화면이 8 을 안내(S-G4) |
| 8 | `pmodel run <도구>_sheet2` → 6 과 같은 반입 → `pmodel run <도구>_audit2` | 2단계(300 건 더) 시트·판정(누적 500) — 1단계가 「더 봄」이 아니면 precheck 가 거부(입력 감사 산출의 판정으로 조건을 가름) | 시트 읽기 | PASS 면 같은 출력 이름의 감사 산출이 승격 |
| 9 | `pmodel run <도구>` (원격 ssh) | `<도구> generate --scope all` — precheck `audit.passed`·`audit.same_setup`, 파일럿 응답 재사용 | — | 알림 게이트(실패 몫)만 — 막지 않음 |
| 10 | `pmodel run <도구>_retry` | 같은 명령 + 입력 `reuse` = 9 의 장부: 성공 요청은 재사용, `gen_failed`·`refused`·`empty_form` 만 다음 시도 번호로 다시(검사 탈락은 다시 안 함 — §G3). 같은 출력 이름이라 승인하면 하류가 새 판을 읽음 | — | `pmodel next` |
| 11 | `pmodel run mix …`(mix 다음 판) | 조각마다 원문 → 다르게쓰기 → QA, 없는 조각 건너뜀 | — | — |

- 실행 중 끊기면 **같은 명령을 다시**(spine 재개 — 끝난 샤드 건너뜀, §G4). 실행 안의 재시도(`max_attempts`)는 도구가 스스로 함 — 에이전트·수작업 스크립트 없음.
- `pmodel status/next` 가 다음 명령을 안내할 재료: 단계마다 산출 measure(`<도구>.audit_pass`·`<도구>.next`)와 게이트 판정 — 단계 그래프가 types 로 이어져(조각 → 생성 → 시트 → 판정 → 감사 → 대량) 승인 전 입력이면 「막힘(앞 단계가 먼저)」으로 보임.

## G13. 영향받는 선언·도구(구현·배선 회차에 통지)

types.toml(§G9 다섯) · gates.toml(§G10, 옛 `synth.*` 넷 대체) · config(제안 블록 — `recipes/police/config/rephrase.yaml`·`qagen.yaml`·`synth.yaml` 끝, 지금은 주석만이라 읽는 도구 없음; 실키로 옮길 때 `packages/pmodel-testing/tests/test_p1_close_te.py` 의 선언 집합 갱신 — test-engineer) · recipe.yaml(새 단계: chunk·rephrase 파일럿/감사/대량·qagen 같음 — 지금 추가 안 함) · mix(다음 판 — mix.md 대기 안건) · derive(다음 판에 `qakit` 사본) · pbench(평가 대조 색인 `ngram_index`) · spine(S-G1~S-G3) · `scripts/ci/check_structure.py`(새 도구 디렉터리 셋 — 구현 때).
