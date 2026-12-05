# 생성 도구 공통 규약 — 조각(`chunk`)·다르게쓰기(`rephrase`)·CPT 문답 생성(`qagen`) 계약 판 2 의 공통 절 §G

> **일부 대체됨(2026-11-14, 사람 결정 D2-0470)** — 생성 엔진·하네스·공용 코드 자리의 정본은 [`generation-engine.md`](generation-engine.md)(설계 판 2 — 2026-11-14 감사 반영)로 옮겼습니다. **대체된 곳**: §G1 ③ 의 `gencore.py`·`factcheck.py` 행과 「패키지로 두지 않는 이유」 · §G3 그림의 「에이전트」 낱말(칸 실행 방식만 — 상태의 뜻은 그대로) · §G4.3 의 「LangChain `wrap_model_call` 미들웨어」 표현 · §G5.1 의 `chat_model()` · §G6.1 전체(deepagents 최소 꼴) · §G6.2 ①·③(에이전트 짓기·판정 도구 목록) · §G6.4 의 잠금 내용(deepagents·langchain*) · §G6.5 의 skill 자리. 각 절 머리에 같은 표시가 있습니다. §G6.3 「한 run = 한 모델」의 지금 뜻(생성 모델 하나 + 교차 판정 짝 하나, 칸마다 모델 하나)은 새 문서 §E3.6 이 정리합니다. **나머지 절은 그대로 정본**이며, 거기 적힌 일을 어느 코드가 하는지만 새 문서가 정합니다. 아래 옛 문단은 이력으로 남깁니다.

> **상태(2026-11-12)**: 계약 **판 2** 문안 — 코드·`tool.toml` 실파일·레시피 단계·types.toml·gates.toml·config 실키는 **아직 바꾸지 않음**(아래 초안을 구현·배선 회차가 옮김). 판 1(2026-11-11)과 달라진 곳은 절마다 「판 2」로 표시. 세 도구 계약: [`docs/tools/rephrase.md`](../tools/rephrase.md) · [`docs/tools/qagen.md`](../tools/qagen.md) · 조각 도구는 이 문서 §G2.
>
> **근거 결정**: D2-0436(두 생성 도구는 서로 독립 · CPT 용 QA 는 SFT·벤치 QA 와 목표가 다름) · D2-0437 ①~⑧ · D2-0438 · D2-0439(판 1 설계 범위) · **D2-0441**(생성 = 원격 OpenAI 호환 HTTP 끝점 두 곳 · ssh 원격 실행 대체 · deepagents 기반 · skill·도구를 파일럿으로 최적화 · 바깥 흐름은 코드 고정: 생성 → 1차 결정적 검증 → 1차 탈락분만 재시도 1회 → 2차 LLM 판정이 탈락 결정) · **D2-0442**(한 실행 = 한 모델 — 생성·재시도·2차 판정·왕복 검사 모두 같은 모델, 모델 섞지 않음 · 파일럿은 모델별 갈래 전체 비교 · 자기 판정 위험 보완) · D2-0266 · D2-0268 · D2-0214 ①② · D2-0132 · D2-0092 · D2-0094 ① · D2-0388(허용 라이선스).
> 조사: **`docs/research/2026-11-12_deepagents-generation-harness.md`**(판 2 의 하네스·결정성·생각 끄기·라이선스 — 「하네스 조사 §…」로 부름) · `2026-11-11_rephrase-tool-deep-review.md` · `2026-11-11_cpt-qa-generation-deep-review.md` · `2026-10-24_cpt-qa-type-design.md` · `2026-10-30_rephrase-diversity.md`.
> 표기: 「공통 §A…」 = [`vertical-slice.md`](vertical-slice.md) 의 공통 규약. 이 문서의 절은 「생성 공통 §G…」.

## G0. 무엇이 공통이고 무엇이 따로인가

| | 조각 `chunk` | 다르게쓰기 `rephrase` | CPT 문답 `qagen` |
|---|---|---|---|
| 하는 일 | 정제 문서의 학습 쪽 글을 **조각**으로 나눠 id 를 매김(`split`) · 파일럿 층화 표본(`sample`) — 결정적, CPU | 조각마다 뜻을 지킨 다른 글(변종) | 조각마다 **질문 문장만** 모델이 쓰고 정답·오답은 코드가 원문에서 고정 |
| 모델 | 없음 | 원격 끝점 하나(run 마다 한 모델) | 원격 끝점 하나(run 마다 한 모델) |
| 네트워크 | 없음 | `generate` 만(끝점 하나 — §G5.4) | `generate` 만 |
| 판 올림·파라미터·검사 | 따로 | 따로 | 따로(D2-0436 ①) |
| 공통으로 지키는 것 | 조각 id 의 정본(§G2) | §G3~§G9 | §G3~§G9 |

두 생성 도구는 **서로의 산출을 읽지 않습니다**. 셋을 잇는 것은 mix(다음 판)이고, 잇는 열쇠는 조각 id 하나입니다(D2-0437 ⑦·D2-0438 ②).

**판 2 에서 바뀐 큰 줄기**(판 1 대비 — 장부 기록 후보 §G16):
1. 엔진 = 원격 **OpenAI 호환 HTTP**(`openai_http`) + 시험용 `fake`. 로컬 vLLM·ssh 원격 실행·모델 영수증 입력을 뺌(D2-0441 ②).
2. 단위 흐름 = **코드가 고정한 상태 기계**(§G3): 생성(에이전트) → 1차(결정적) → 1차 탈락분만 재시도 1회 → 2차(같은 모델의 **판정 에이전트** — 생성과 분리된 새 에이전트, 탈락 결정; 사람 지시 2026-11-12). 판 1 의 「검사 탈락은 다시 요청하지 않음」(D2-0439 ②)을 대체.
3. **한 run = 한 모델**(D2-0442): 판정·왕복 모델 입력(`judge`·`crosscheck`)과 「다른 계열」 precheck 를 지움.
4. 캐시·시드·기록의 단위 = **모델 호출 한 번**(에이전트는 단위당 호출 수가 가변이라 단위 열쇠 하나로는 재현 못 함 — 하네스 조사 §0 ④).
5. 파일럿 비교의 **주 지표 = 결정적 검사 통과율 + 같은 기준의 사람 감사 정확도**. 자기 판정(2차) 통과율은 보조 열(하네스 조사 §0 1-2). 두 모델 갈래는 **같은 표본·같은 skill 판·같은 검사로 동시에(병렬)** 돌고, 비교표는 **한 명령**(`compare`)이 냄(사람 지시 2026-11-12 — §G15).
6. 허용 목록 밖 라이선스 모델(Solar-Open-100B — Upstage Solar License §4(e))의 갈래도 **파일럿은 막지 않음** — 비교표에 「최종 선택 때 고려 사항」으로 적고, 산출이 대량 생성·mix 로 넘어가는 길만 막음(§G6.3, 사람 결정 대기 Q2-161).

## G1. derive 와의 경계, 공용 코드의 자리

1. **질문 문장을 누가 쓰나로 가름**(D2-0437 ⑧): 틀이 쓰면 derive, 모델이 쓰면 qagen. 답·오답·거짓 진술은 두 도구 모두 **코드**가 만듦. 빈칸은 derive 몫.
2. derive 가 규칙으로 못 가른 것을 qagen 으로 넘기지 않음(D2-0092 ①).
3. **공용 코드 = 바이트 같은 사본**(`test_shared_modules_identical` 이 대조 — `articles.py`·`typechecks.py`·`prepview.py` 선례):

| 모듈 | 내용 | 정본 자리 | 사본 |
|---|---|---|---|
| `qakit.py` | 원문 구간·문장 경계, 오답 고르기(`sha256` 순위), 참거짓 값 바꾸기 + 「바꾼 값이 근거에 있으면 버림」, 숫자 표기 원문 맞춤, `verify_item` | `tools/qagen/src/pmodel_qagen/qakit.py` | derive(다음 판) |
| `factcheck.py` | 사실 보존 결정적 검사(숫자·날짜·기간 — 판 2 `numnorm-1` §G7.2, 「수치 + 경계어」 짝, 양태, 극성, 단서, 원문에 없는 수·조문·사람 이름) | `tools/rephrase/src/pmodel_rephrase/factcheck.py` | qagen |
| `gencore.py` | **판 2**: 엔진(`openai_http`·`fake`, §G5) · 호출 장부 미들웨어(열쇠·시드·캐시·기록, §G4) · 단위 상태 기계(§G3) · 생성 하네스 조립(§G6) · 정리 규칙 `clean-gen-1`(§G7.1) · 출력 쪽 오염 대조 · 판정 망침 표본 · 감사 시트 · 거절·빈 양식·생각 샘 탐지 | `tools/rephrase/src/pmodel_rephrase/gencore.py` | qagen |
| `prepview.py`(기존) | 정제 판 2 의 학습 쪽 보기 | 기존 정본 | chunk |

   - 패키지로 두지 않는 이유(판 1 그대로): 공유 패키지를 고치면 담은 모든 도구의 실행 열쇠가 한꺼번에 바뀜.
   - **대체됨(2026-11-14, D2-0470)**: 위 표의 `gencore.py`·`factcheck.py` 행과 이 「이유」는 [`generation-engine.md`](generation-engine.md) §E2·§E7 로 대체 — 정본 `packages/pmodel-gen`(+ 검증기 `packages/pmodel-verify`) + 도구 안 **기계 사본**(`_vendor/`, 동기화 명령 + 동일성 시험). 같은 이유(한 도구만 열쇠가 바뀜)는 「동기화한 도구만 열쇠가 바뀜」으로 지킴. `qakit.py`·`prepview.py` 행은 그대로.
4. **유형 몫 상한은 두 도구 합, 셈의 자리 = mix**(판 1 그대로 — 셈 단위 = 건수, 사람 결정 D2-0523 — Q2-158 (가)).
5. 같은 (원천 문서, 답 구간)이 두 도구에서 나오지 않게 qagen 은 derive 가 덮은 구간을 뒤로 미룸(qagen.md §4).
6. qagen·rephrase 는 `bench` 를 내지 않음(D2-0094 ①).

## G2. 조각 — 정본 자리 = 별도 산출물 `source_chunks`(조각 도구 `chunk`)

왜 별도 산출물인가·왜 새 도구인가는 판 1 그대로(조각을 쓰는 곳이 셋 · 기존 도구에 넣으면 승인 산출이 다시 돎).

### G2.1 명령과 입출력

| 명령 | 소비(역할: 타입) | 산출(역할: 타입) |
|---|---|---|
| `chunk split` | `clean`: clean_text_jsonl(원천 하나, 권리 전달, action `train`) · `marks`: clean_marks(제어 — 정제 판 2 이면 필수) | `chunks`: `source_chunks` |
| `chunk sample` **(판 2 새 명령 — 파일럿 층화 표본)** | `chunks`: source_chunks(**여럿 — `many = true`**, 원천마다 하나, 권리 전달) | `chunks`: `source_chunks`(표본 — 레코드는 입력 조각을 바이트 그대로 옮기고 `metadata.chunk.pilot{stratum, split}` 를 더함) |

- 글 = 학습 쪽 보기(`prepview` 사본). 제외 라벨·`hygiene_fail` 문서는 조각이 없음.
- **표본을 산출물로 두는 이유**: 두 도구 × 두 모델 = 네 갈래가 **같은 조각**을 보아야 짝 비교가 됨(하네스 조사 §2.4 ③). 표본이 산출물이면 `pmodel show` 로 보이고, 네 갈래의 입력 content_id 가 같음을 manifest 로 증명.
- 권리: `sample` 은 입력 여럿의 권리를 최솟값으로 전달(spine 규칙 그대로). 표본은 파일럿 전용이라 학습 산출로 이어지지 않으므로 최솟값 전파의 비용이 없음.

### G2.2 조각 규칙 `chunk-1`(판 1 그대로)

경계(법령·행정규칙 = 조 헤딩 → 항 → 줄 / 판례·교재·매뉴얼·KCI = 문단 묶기, 표·코드 블록은 쪼개지 않음) · 크기(하한 `synth.rephrase.min_chars` 500 — 못 채우면 `short` 표시, 상한 `chunk.max_chars` 글자) · id `<doc_id>#k<규칙 지문 8자>-<n:05d>` · 빈틈·겹침 없이 덮음(`chunk.cover`). 상한 토큰은 파일럿이 끝점 응답의 `usage.prompt_tokens` 로 잰 분포를 보고 조율자가 `chunk.max_chars` 를 다시 정함(D2-0438 ② — 판 2: 토크나이저를 이 기계에 받지 않으므로 끝점이 돌려준 토큰 수가 자, measure `<도구>.chunk_tokens{p50, p90, max}`).

### G2.3 파일럿 표본 규칙 `chunk-sample-1`(판 2 새)

1. **층(stratum) = 원천 갈래**: config `synth.generation.pilot.strata`(§G15.2 — 갈래 이름 → 원천 run 이름 목록). 입력 산출물의 `metadata.source` 로 갈래를 정함 — 목록에 없는 원천의 조각은 표본에 넣지 않음(measure `chunk.sample.unmapped`).
2. **자격**: `short` 가 아닌 조각만(다르게쓰기·문답 둘 다 쓸 수 있는 것). 법령·행정규칙 갈래는 원천이 적어 둔 소관 필드(`metadata.src.소관부처명`) 값이 config `synth.generation.pilot.police_ministries` 안인 문서만(D2-0129 「경찰 소관」 — 제목으로 고르지 않음).
3. **뽑기**: 층마다 자격 조각을 `sha256("pilot:<seed>:<chunk id>")` 오름차순으로 늘어놓고 앞 `synth.generation.pilot.chunks_per_stratum` 개. 한 문서에서 `max_chunks_per_doc`(설계 상수 2) 넘게 뽑지 않음(긴 문서 한두 개가 층을 채우지 않게).
4. **나눔**(하네스 조사 §2.4 ②): 뽑힌 조각마다 `split = opt | confirm` — `sha256("split:<seed>:<chunk id>")` 의 첫 바이트 < 256 × `confirm_share` 이면 confirm. skill 을 고치는 회차는 `opt` 만 보고, 채택 판정은 `confirm` 으로 한 번(Q2-163). 1회차(이번 구현)는 둘 다 돌리고 표지만 남김.
5. 층의 자격 조각이 모자라면 있는 만큼 — measure `chunk.sample.short_strata{<층>: 뽑힌 수}`(막지 않음).
6. **제외 둘**(〔2026-12-05 R-qg-crit 문안 — `docs/tools/respgen.md` §35.27 ④·§35.30 ② · 판 안 보강〕 — **준 run 에만**, 주지 않으면 resolved params 본문에서 칸이 빠져 지금 출력 바이트 그대로 → chunk `[compat].commands` 에 `sample` 을 더함(골든 증거)): ⓐ 소비 역할 **`exclude_chunks`**(source_chunks · 선택 · **제어 입력** — 〔R-qg-crit-fix CR10〕 `carries_rights = false` · 산출의 부모가 아님(`[[produces]] parents` 에 넣지 않음): 조각 id 집합만 읽고 글을 산출로 흘리지 않으므로 권리·노출은 `chunks` 역할의 원천에서만 옴 · content_id 는 실행 열쇠·머리 입력 목록에 남음) — 그 산출의 조각 id 를 뽑기 **전에** 자격에서 뺌(확인 표본이 개발 표본과 겹치지 않게 — 사후 검사 `chunk.sample_recompute` 가 제외까지 다시 셈) ⓑ 파라미터 **`exclude_doc_kinds`**(목록 · 선택) — `metadata.doc_kind` 가 목록 안인 조각을 자격에서 뺌(부칙 조각 `law_addenda`·`admrul_addenda` — D2-0496 출제 제외를 표본 단계로). 셈은 measure `chunk.pilot_sample` 하위 칸 `excluded{chunks, doc_kinds}`(준 run 만) · 손실 장부 `chunk.ledger` 의 sample `dropped` 에 `excluded_chunk`·`excluded_doc_kind`(준 run 만).

### G2.4 measures·검사·tool.toml 초안(판 2 — `sample` 명령 추가)

- measures(`split`): `chunk.counts{docs, chunks, short, oversize_block, by_boundary{…}}` · `chunk.chars{p50, p90, max}` · `chunk.ledger` · 공통 §A3 넷. (`sample`): `chunk.sample{per_stratum{<층>: {eligible, picked, opt, confirm}}, unmapped, short_strata}`.
- postcheck: types `source_chunks` checks ∪ requires + `chunk.recompute` · `chunk.cover`(split 만) · `chunk.ledger_closure` · `chunk.no_absolute_paths` · `chunk.sample_recompute`(sample 만 — 입력에서 다시 뽑아 같은 id 집합·같은 split) · 공통 셋.

```toml
[tool]
name = "chunk"
version = "0.1.0"
contract_version = 1
determinism = "deterministic"
seeded = true                     # sample 의 해시 순서 시드(split 은 시드를 읽지 않음)
image = "pmodel/data-cpu"
entry = "pmodel_chunk.cli:main"
precheck = "pmodel_chunk.checks:precheck"
postcheck = "pmodel_chunk.checks:postcheck"
params_model = "pmodel_chunk.params:ChunkParams"
commands = ["split", "sample"]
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
commands = ["split"]
required = true
carries_rights = true
action = { split = "train" }

[[consumes]]
type = "clean_marks"
role = "marks"
commands = ["split"]
required = false          # 정제 판 2 의 clean 이면 precheck inputs.marks_required 가 요구(derive 판 3 과 같은 규칙)
carries_rights = false

[[consumes]]
type = "source_chunks"
role = "chunks"
commands = ["sample"]
required = true
many = true               # 원천마다 split 산출 하나씩(spine spec.ConsumeDecl.many — prep cross 의 cleans 선례)
carries_rights = true
action = { sample = "train" }

[[produces]]
type = "source_chunks"
role = "out"              # 소비 역할 chunks 와 이름이 겹치면 spine 이 parent 를 못 풂(prep cross 선례) — 산출 역할은 out
commands = ["split", "sample"]
provenance_class = "derived"
parents = [{ role = "clean", from = "clean", carries_rights = true }, { role = "marks", from = "marks", carries_rights = false },
           { role = "chunks", from = "chunks", carries_rights = true }]
postcheck = ["layout.documents_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id",
             "text.nfc", "text.nonempty", "metadata.render", "metadata.triage_if_present", "metadata.doc_role_enum", "metadata.origin_if_present",
             "metadata.source_identity", "dialect.md_v1_syntax",          # is_a text_jsonl 상속
             "chunk.fields", "chunk.lineage",
             "chunk.recompute", "chunk.cover", "chunk.sample_recompute", "chunk.ledger_closure", "chunk.no_absolute_paths",
             "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[precheck]
items = ["params.outdated", "params.schema", "params.implemented", "inputs.manifest", "inputs.not_sample", "inputs.boundary_recheck",
         "inputs.marks_required", "inputs.same_rule_digest", "upstream.revoked", "rights.train_allowed", "output.dir_writable", "output.by_key"]

[measures]
names = ["chunk.counts", "chunk.chars", "chunk.ledger", "chunk.sample", "chunk.extrapolated_full", "chunk.wall_seconds", "chunk.peak_rss_mb"]
# 주의: 표본 실행 measure 이름 관례 `chunk.sample`(공통 §A3)과 sample 명령 measure 가 겹침 → 구현 때 명령 measure 를 `chunk.pilot_sample` 로(구현자 확정, 이 문서의 이름은 뜻만)
```

파라미터: `clean`·`marks`·`chunks`(spine) · `min_chars`(config `synth.rephrase.min_chars`) · `max_chars`(config `chunk.max_chars`) · `strata`·`police_ministries`·`chunks_per_stratum`·`confirm_share`·`seed`(config `synth.generation.pilot.*` — sample 만) · `limit` · `log_level`·`num_workers`(cache_ignore). [parameters] 표는 `pmodel toolspec` 생성물(구현 때). precheck `inputs.same_rule_digest`(sample — 입력 조각 산출들의 규칙 지문이 모두 같음; 다르면 `input_invalid`). 수용 시험 CK-01~05(판 1) + **CK-06**(sample: 같은 입력 두 번 → 같은 id 집합·split; 음성 대조: 시드를 무시하는 대역 → `chunk.sample_recompute` 가 시드 바꾼 재계산과 맞지 않아 잡음) · **CK-07**(소관 필드 밖 법령 문서는 표본 0; 음성 대조: 제목에 「경찰」이 든 다른 부처 법령을 넣은 fixture → 표본에 없음).

### G2.5 목록 고르기 `select` — 규칙 `chunk-select-1` · 샤드 `shard-1`(판 안 보강 문안 2026-12-05 QG-mass 회차 · `docs/tools/respgen.md` §35.35 — 구현 회차 R-qg-mass-a 대기)

- **왜 새 명령인가(설계 범위 안의 결정)**: `sample` 은 층마다 N 개 표본(문서당 2 · `short` 제외 · 소관부처 거름 `police_ministries`)이다. 담금질 문답 대량 생산은 ⓐ 등급에 드는 조각 **전부**(짧은 조각 포함 — 혼합에 원문으로 들어가는 것 전부) ⓑ 그 목록의 **샤드** ⓒ 자격 판정자 = mix 와 같은 과목 관련성 등급 rel-1(원천이 적어 둔 칸 — 법령 이름 · 소관 부처 · 사건 종류 · 문서 꼴)이 필요하다. `sample` 에 넣으면 끝난 파일럿 · 확인 표본 run 의 규칙 글과 골든 대조가 얽히므로 새 명령으로 둔다. 계약 판 1 그대로(새 명령 — `sample` · `split` 출력 바이트 그대로, `[compat].commands` 유지 · 골든 증거).
- **입출력**: 소비 `chunks`(source_chunks **여럿** · 권리 전달 · action `train` — `sample` 과 같은 역할 선언에 명령 `select` 를 더함) · **`exclude_sets`**(source_chunks **여럿** · 선택 · **제어 입력** — `carries_rights = false` · 산출의 부모 아님 · 조각 id 집합만 읽음 · 〔CR10〕과 같은 규칙. 기존 `exclude_chunks` 는 `sample` 의 하나짜리 역할이라 그대로 둠) → 산출 `out`: `source_chunks`(레코드는 입력 조각 바이트 그대로 + `metadata.chunk.select`).
- **파라미터(select 만 · 주지 않으면 본문에서 빠짐)**: `relevance`(object — config `cpt.relevance_pilot.relevance` 덩이 통째: classes · lists · rules · source_default) · `classes`(object — 층 이름 → rel-1 등급 이름 목록) · `per_stratum`(int ≥ 1 | null) · `shard_size`(int ≥ 1 | null) · `shard_index`(int ≥ 0 | null). 기존 이름 재사용: `strata` · `exclude_doc_kinds` · `doc_head` · `seed` · `limit`.
- **꼴 ⓐ 고르기**(입력 조각에 `select` 칸이 없음 — split 산출을 받음): ① 층 = `strata`(레코드 `source` → 층, 목록 밖 = `unmapped`) ② 등급 = rel-1 판정(`Grader.grade(레코드, source)` — 규칙 위에서부터 첫 맞음, 없으면 원천 기본 등급) → 그 층의 `classes` 목록 안이어야 자격(`not_in_class`) ③ `exclude_sets` 의 id 빼기(`excluded_chunk`) ④ `exclude_doc_kinds` 빼기(`excluded_doc_kind`) ⑤ `per_stratum` null = 자격 전부 · 수 = 층마다 sha256(`pilot:<seed>:<id>`) 오름차순 앞 N · 문서당 `MAX_CHUNKS_PER_DOC`(2 — §G2.3 ③ 과 같은 뽑기 · `not_picked`). `short` 는 빼지 않음(§G2.3 ② 와 다른 점 — 표시는 그대로 남음).
- **꼴 ⓑ 샤드**(`shard_size` · `shard_index` 를 **둘 다** 줌 — 입력 = ⓐ 산출 하나): 거름 파라미터(`relevance` · `classes` · `per_stratum` · `exclude_*` · `doc_head`)를 함께 주면 `param_invalid` · 입력 조각이 모두 `select` 칸을 가져야 함(아니면 `input_invalid`). 목록 조각을 sha256(`shard:<seed>:<id>`) 오름차순으로 세워 `[i·S, (i+1)·S)` · `of` = ⌈N ÷ S⌉ · `i ≥ of` 면 `param_invalid`(`shard_out_of_range`). 레코드는 바이트 그대로 두고 `select.shard` 칸만 채움(층 · 등급은 목록 값 그대로 — 다시 판정하지 않음).
- **기록 칸**: `metadata.chunk.select = {rule: "chunk-select-1", stratum, class, shard: null | {rule: "shard-1", index, size, of}}` — `pilot` 칸은 두지 않음(respgen qgen 은 `strata` 파라미터로 층을 찾음 ㉠ `qgplan.stratum_of`). `doc_head` = `sample` 과 같은 규칙 `dochead-1`(준 run 만). 출력 순서 = id 순(`record.order_by_id`).
- **chunks.json**: 기존 칸 + `select{strata, classes, relevance_sha256(덩이 정규 JSON 의 sha256), per_stratum, seed, shard?{index, size, of}, total}`.
- **measure** `chunk.select`(select 만 — 다른 명령 null): `{per_stratum{<층>: {eligible, picked, by_class{<등급>: n}, short}}, total = 목록 크기(샤드 run 은 입력 목록 전체), shard?{index, size, of, chunks}, excluded{set, doc_kind}}` · 손실 장부 `chunk.ledger` 에 select 사유 `{unmapped, not_in_class, excluded_chunk, excluded_doc_kind, not_picked, other_shard}`(in = out + Σdropped).
- **사후 검사**: types `source_chunks` checks ∪ requires + 새 `chunk.select_recompute`(입력에서 다시 골라 같은 id 집합 · 같은 stratum · class · shard) · `chunk.ledger_closure` · `chunk.fields`(`select` 칸은 `chunks.json.command = select` 일 때만 · `pilot` 과 함께 있으면 실패) · 공통 셋.
- **판정기 사본**: mix `pmodel_mix/relmix.py` 의 `squash` · `field_value` · `Grader` 를 chunk 쪽 공용 사본으로(함수 단위 · 출처 대조 시험 — `toolspec --sync-copies` 선례) — 판정이 혼합과 갈라지지 않게. 등급 이름이 `relevance.classes` 에 없으면 `param_invalid`.
- **tool.toml 초안(바뀌는 줄만)**: `commands = ["split", "sample", "select"]` · `[[consumes]] chunks` 의 `commands` 에 `select`(+ `action` 에 `select = "train"`) · 새 `[[consumes]] {type = "source_chunks", role = "exclude_sets", commands = ["select"], required = false, many = true, carries_rights = false}` · `[[produces]] out` 의 `commands` 에 `select` · postcheck 목록에 `chunk.select_recompute` · `[measures] names` 에 `chunk.select` · `[compat].commands = ["split", "sample"]` 그대로(골든).
- **types.toml 문안**(구현 회차가 test-engineer 와 한 커밋 — record 문자열은 시험 오라클이 파싱): `source_chunks` record 의 `chunk{…}` 에 `select?{rule, stratum, class, shard?{rule, index, size, of}}` · 주석 「select = select 산출에만(pilot 과 배타)」 · `chunks.json` 주석에 `select?{…}`.
- **쓰임**(respgen.md §35.35 ④⑤⑥): 1:1 소표본 `chunk_qgen_qty`(꼴 ⓐ · `per_stratum` 6 · `exclude_sets` 둘) · 파동 목록 `chunk_qgen_mass_w<n>`(꼴 ⓐ · 전부) · 샤드 `chunk_qgen_mass_w<n>_shards`(꼴 ⓑ · run 마다 `shard_index` ← 설정 잎 표).

## G3. 단위 흐름 — 코드가 고정한 상태 기계(판 2 — D2-0441 ④·D2-0442)

단위 = 조각(rephrase 는 조각 × 변종, qagen 은 문항 자리). 모든 단위는 아래 상태 기계 하나를 지나며, **모델을 부르는 칸은 모두 그 run 의 한 모델**입니다.

```
S0 접수 ──(생성 전 제외)──▶ skipped{held_out | short | generated_input | out_of_scope | covered | no_slot}
 │
 ▼
S1 생성 attempt 0 ── 생성 칸(에이전트 §G6.1, 모델 호출 ≤ agent_max_model_calls)
 │   전송 오류(연결·시간 초과·429·5xx) → 같은 호출을 그대로 재요청(≤ http_retries, 대기 2^k 초) — attempt 아님
 │   전송 오류 소진·4xx(401/403 제외) → gen_failed{transport | http_4xx} ── 끝(다음 실행의 `_retry` 가 reuse 로 이음)
 ▼
정리 clean-gen-1(§G7.1) → C1 1차 검증(결정적, 코드 — 꼴 해석·거절·빈 양식·생각 샘·길이 잘림·사실 보존·도구별 검사·출력 쪽 「같음」)
 │ 통과 ───────────────────────────────────────────────┐
 │ 탈락                                                 │
 ▼                                                      │
S2 재시도 attempt 1(1회뿐) ── 생성 칸, 요청에 「탈락 검사 id + 걸린 구간」 피드백 │
 │   → 정리 → C1 ── 탈락 → check_failed{stage: c1, reasons}  ── 끝            │
 │               └─ 통과 ───────────────────────────────┤
 ▼                                                      ▼
                                S3 2차 검증 ── 같은 모델의 판정 에이전트(§G6.2, 모델 호출 ≤ judge_max_model_calls)
                                   (qagen 은 그 앞에 왕복 답 단일 호출) — 재시도분도 반드시 거침
                                   판정 pass ∧ 코드 인용 재대조 통과 → generated(조각 산출에 실림)
                                   판정 fail · 인용 불일치 · 판정 미완(호출 상한) → check_failed{stage: c2, reasons} ── 끝(2차 탈락은 재시도 없음 — 판 2.9 선택 `c2_retry` 만 예외, 문서 끝의 「판 2.9」 문단)
```

> **일부 대체됨(2026-11-14, D2-0470·D2-0453)**: 그림의 「생성 칸(에이전트 §G6.1…)」·「같은 모델의 판정 에이전트」는 옛 표현입니다 — 칸 실행은 엔진 단일 호출이 기본이고 도구를 붙이는 길은 묶음 `loop`(반복 구현 `own`), 판정 칸 모델은 교차 판정 짝입니다([`generation-engine.md`](generation-engine.md) §E3.1·§E3.4·§E3.6). 후보 여럿(판 2.11 `n_candidates`)은 첫 바퀴에서 C1 을 모두 돌려 하나를 고른 뒤 그 하나만 재시도·판정으로 갑니다(같은 문서 §E3.1). 상태·이유·재시도 횟수의 뜻은 이 절 그대로입니다. **판 3 동작 변화(2026-11-14, 엔진 gc-5 — 커밋 `0f61be3`)**: 판정 칸(교차 판정 짝)과 풀이 칸(qagen 왕복)의 전송 결함(재요청 소진·4xx)은 이제 단위 `check_failed{stage: c2, reasons: [c2.judge_incomplete]}` 로 내려가고 run 을 세우지 않습니다(옛 다르게쓰기는 이 예외가 run 전체로 올라갔음 — 「데이터 실패는 파이프라인을 세우지 않는다」). 생성 칸의 전송 결함은 그대로 `gen_failed{transport | http_4xx}`, 401/403·연속 전송 실패 상한(`endpoint_unavailable`)은 그대로 run 을 멈춥니다(같은 문서 §E3.1).

- **재시도 1회의 뜻**(D2-0441 ④): 바깥 재시도는 C1 탈락분에 **한 번**(attempt 1)뿐. 거절·빈 양식·길이 잘림(`finish_reason = length`)·꼴 해석 실패·생각 샘도 C1 탈락이라 같은 한 번을 받음(판 1 의 `max_attempts`·「결함은 다음 시드로」 규칙을 이 한 줄로 대체). **생성 칸 안의 자기 점검**(에이전트가 검사기 도구를 부르는 것, §G6.1)은 재시도로 세지 않고 생성 칸의 모델 호출 상한으로만 묶음 — 둘의 관계와 상한 값은 사람 결정 대기 **Q2-162**(하네스 조사 [2]: (가) 루프 안 검사기 없음 (나) 루프 안 점검이 곧 재시도 — 바깥 재시도 없음 (다) 루프 안 점검 + 바깥 1회). 판 2 기본 꼴은 (다)(D2-0441 ④ 글자 그대로 + 조율자 지시 「상한 3」) — Q2-162 이 (가)·(나)를 고르면 설정 둘(`self_check_tool`, 바깥 재시도 유무 상수)만 바뀜.
- **결함과 정책 폐기를 다른 통으로**(판 1 원칙 유지): `gen_failed`(전송 결함)는 단위 상태로 남기고 run 은 실패하지 않음 — 이어 하기는 `<도구>_retry` 단계(입력 `reuse`)가 그 단위만 다시 보냄. `check_failed` 는 어떤 단계로도 다시 보내지 않음.
- **run 전체를 멈추는 경우**(단위 상태가 아니라 오류): 401/403 → `endpoint_auth_failed` · 연속 전송 실패 `synth.generation.abort_after_consecutive_failures` 회 → `endpoint_unavailable`(끝 코드 **1** — 실행 중 실패. 판 2.1 에서 3 → 1: 계약 시험이 오류의 끝 코드를 {1, 2}(시작 전 검사 2·실행·postcheck 1)만 허용함. 같은 명령으로 재개, §G4.4).
- **상태 닫힌 목록**(`status`): `generated` · `check_failed` · `gen_failed` · `skipped`. 판 1 의 `refused`·`empty_form` 은 상태가 아니라 C1 이유(`c1.refusal`·`c1.empty_form`)로 내림 — 재시도 규칙이 같아졌기 때문(measure 는 이유별로 그대로 셈).
- **산출은 둘**(판 1 그대로): 조각 산출(채택분만 — mix 가 읽음) · 단위 장부 `generation_units`(전부 + 모든 모델 호출 기록 §G4.3). 「없는 조각」은 조각 산출에 줄이 없는 것.
- **손실 장부**: `<도구>.ledger = {in, out: generated, dropped{c1_<첫 이유>, c2, gen_failed, skipped_<이유>}}`, 보존식 `in = out + Σ dropped`. 조각 하나가 실패해도 같은 문서의 다른 조각은 그대로(D2-0438 ②).

## G4. 열쇠 · 시드 · 캐시 · 기록 — 모델 호출 한 번이 단위(판 2)

### G4.1 두 열쇠

| 열쇠 | 무엇을 가리킴 | 식(`sha256` of canonical JSON) |
|---|---|---|
| `unit_key` | 단위의 한 시도(attempt) — 레코드·장부의 이름표 | `{tool, model: {name, repo, revision, served_model}, harness: {kind, version}, skills: [{name, version, sha256}], tools: [{name, schema_sha256}], judge_skills: [{name, version, sha256}], judge_tools: [{name, schema_sha256}], prompt: {id, sha256}, sampling, base_seed, input: {unit_id, chunk_sha256}, assignment, attempt, feedback_sha256?}` |
| `call_key` | **모델 호출 한 번** — 캐시·기록의 열쇠 | `{served_model, model_name, request_body_normalized}` — 요청 본문(messages·tools·response_format·sampling·seed·`chat_template_kwargs` 등 `extra_body`)에서 **무작위 값(메시지 id·실행 id·tool_call id 의 난수 부분)을 지우고** 키 순서를 정렬한 것. 인증 머리·끝점 주소는 넣지 않음 |

- **검사기 코드·기준은 두 열쇠 어디에도 넣지 않음**(판 1 원칙 — 검사만 바꾼 재실행은 생성을 다시 하지 않음). 예외: attempt 1 의 피드백 글은 C1 결과에서 나오므로 `feedback_sha256` 이 열쇠에 들어감 — 검사기가 바뀌어 피드백이 달라지면 재시도 호출만 새로 감(올바른 동작).
- **「검사기」의 범위**(2026-11-14 보탬 — [`generation-engine.md`](generation-engine.md) 판 2, 감사 GE19): 위 원칙의 「검사기」 = 결정 검사(C1)·후보 고르기·판정 응답 처리(구조 해석·인용 재대조)·풀이 대조(verify)·거름(filter)·망침 — **마지막 요청이 나간 뒤 판정·기록만 바꾸는 코드**. 판정·풀이 칸의 **요청 바이트**(점검표 글·판정 skill·스키마·샘플링)와, 검사 결과를 요청에 넣는 코드(피드백 글·자기 점검 도구·켠 검사에 따라 바뀌는 맥락)는 검사기가 아니라 **요청 쪽**이다 — 지문 경계는 새 문서 §E4.4.
- 끝점 주소·동시성·시간 초과는 열쇠·run_key 밖(기계 값 — `pmodel.toml`). 서빙 모델 id(`served_model`)는 열쇠 안(다른 모델이 같은 이름 자리에 오면 캐시가 맞지 않게).

### G4.2 시드

`seed(call) = int(sha256("gen:<도구>:<base_seed>:<unit_id>:<assignment>:<attempt>:<cell>:<turn>")[:8], 16)` — cell ∈ {gen, judge, roundtrip, probe}, turn = 그 칸 안 모델 호출 차례(0부터). 호출 장부 미들웨어(§G4.3)가 요청에 넣음(vLLM 요청별 `seed`). **원격 vLLM 은 같은 시드여도 같은 출력을 보장하지 않음**(배치 구성·서버 판 — 하네스 조사 §1 ⑨) → 재현성은 시드가 아니라 **기록·캐시 재생**으로(D2-0266 ② 그대로).

### G4.3 호출 장부 미들웨어 — 한 자리에서 열쇠·시드·캐시·기록

> **일부 대체됨(2026-11-14, D2-0470)**: 「LangChain `wrap_model_call` 미들웨어」는 엔진 `ledger.CallLedger.call` 하나로 대체([`generation-engine.md`](generation-engine.md) §E2.3) — 모든 칸(단일 호출·도구 반복)이 같은 통로를 지남. 기록 줄 꼴·캐시 순서·비밀 규칙은 그대로.

`gencore.CallLedger` = LangChain `wrap_model_call` 미들웨어 하나(에이전트 생성 칸) + 같은 함수를 단일 호출 칸(판정·왕복·망침 표본)도 지남. 차례마다:
1. 요청 본문을 정규화해 `call_key` 를 셈 → 시드를 넣음.
2. **캐시 조회**: ① 이 run 의 부분 산출(`_partial/<derivation_key>/calls/`) ② 명시 입력 `reuse`(앞선 같은 도구·같은 모델 run 의 단위 장부)의 호출 기록. 있으면 끝점에 보내지 않고 기록된 원응답을 돌려줌(`cached: true`).
3. 없으면 끝점 호출(§G5) → **원응답 그대로** 기록(`reasoning_content`·`usage`·`finish_reason`·`system_fingerprint` 포함 — `ChatOpenAI` 는 `reasoning_content` 를 버리므로 httpx 응답 훅에서 원문 JSON 을 잡음, 하네스 조사 §1 ④).
- 도구(§G6.1)가 결정적이므로 **캐시가 모든 차례를 덮으면 같은 궤적·같은 산출**(수용 시험 GN-04 — 판 1 의 「reuse 가 덮으면 같은 content_id」를 호출 단위로 확장).
- 작업 영역(`work/`)에 숨은 캐시를 두지 않음(판 1 원칙 — 재사용은 계보에 남는 명시 입력 `reuse` 로만).

**호출 기록 줄**(단위 장부 `calls/shard_*.jsonl.zst`, 한 줄 = 호출 한 번): `{call_key, unit_key, unit_id, attempt, cell, turn, request{model, messages, tools?, response_format?, sampling, seed, extra_body}, response{raw}, http{status, tries, latency_ms[]}, t_start, cached}`. **인증 값·끝점 주소는 적지 않음**(postcheck `gen.no_secrets` — 산출 전체에서 인증 머리 꼴·키 환경 변수 값의 앞 6자 해시 대조, 주소 문자열 없음). LangSmith 추적은 끔: 도구가 시작할 때 `LANGSMITH_TRACING`·`LANGCHAIN_TRACING_V2`·`LANGSMITH_API_KEY` 를 env 에서 지우고 precheck `env.no_tracing` 이 확인(하네스 조사 §1 ⑧). ~~precheck `env.no_tracing`~~ **— 계약 판 2(2026-11-14, 생성 엔진 단계 2)에서 지움**: LangChain·LangSmith 가 생성 환경에서 빠져 추적 송신 경로 자체가 없습니다([`generation-engine.md`](generation-engine.md) §E9.7).

### G4.4 재개 · 재사용

- **재개(실행 안)**: spine 부분 산출 규약 — 샤드 단위 receipt + 호출 기록. 같은 명령 다시 → 끝난 샤드 건너뜀, 반쯤 한 샤드는 호출 캐시로 재생.
- **재사용(실행 사이)**: 선택 입력 `reuse`(generation_units) — precheck `reuse.same_tool`·`reuse.same_model`(D2-0442 — 다른 모델의 기록은 받지 않음). measure `<도구>.calls{sent, cached_partial, cached_reuse}`.
- **결정성 선언**: `determinism = "nondeterministic"`, `seeded = true`.

## G5. 엔진 — `gencore.Engine`(판 2)

### G5.1 경계

> **대체됨(2026-11-14, D2-0470)**: 엔진 경계는 [`generation-engine.md`](generation-engine.md) §E2(`transport`·`ledger`·`request`) — `chat_model()`(LangChain 모델)은 없어지고, 칸 실행기는 `ModelCall`(장부 통로) 하나로만 모델에 닿음. 엔진 이름 `openai_http`·`fake` 와 그 뜻은 그대로.

도구 코드는 엔진을 `gencore.Engine` 하나로만 부름: `open(endpoint, model, opts) → Engine` · `chat(request) → RawResponse`(비동기, 단일 호출) · `chat_model() → BaseChatModel`(에이전트 하네스에 줄 LangChain 모델 — 같은 전송·같은 CallLedger 를 지남) · `probe() → EndpointFacts` · `close()`. 엔진 고유 객체는 감싸개 밖으로 나오지 않음.

| 엔진 | 쓰임 | 이미지 |
|---|---|---|
| `openai_http` | 원격 OpenAI 호환 끝점(`/v1/chat/completions`) — `langchain_openai.ChatOpenAI(base_url=…, use_responses_api=False, extra_body=…)` + 단일 호출은 같은 httpx 클라이언트로 직접 | `pmodel/gen-agent` |
| `fake` | 시험 — 응답 = `call_key` 의 sha256 에서 결정적으로 지은 글(도구 호출·구조 출력·거절·길이 잘림·전송 오류를 손잡이로 흉내). 시험 손잡이 `PMODEL_<도구>_ENGINE=fake`(eval 선례) | `pmodel/gen-agent` |

판 1 의 `vllm`(로컬)은 뺌 — 생성은 끝점에서만(D2-0441 ②). 엔진 이름·판은 레코드·manifest 에 기록.

### G5.2 끝점 — `pmodel.toml` 의 끝점 표(기계 값)

끝점은 **등록부 이름과 같은 이름**의 `pmodel.toml [endpoints."<등록부 이름>"]` 표가 가리킴(등록부에 새 키를 더하지 않음 — 같은 이름이 열쇠). 키:

| 키 | 뜻 | 필수 |
|---|---|---|
| `url` | OpenAI 호환 기본 주소(`…/v1`) | 예 |
| `key_env` | 인증 키가 든 **환경 변수 이름**(값이 아님) | 예 |
| `model` | 끝점이 서빙하는 모델 id(요청의 `model` 칸) — precheck 가 `/v1/models` 와 대조 | 예 |
| `max_len` | 서버 최대 길이 — precheck 가 `/v1/models` 의 `max_model_len` 과 대조, 도구가 `max_tokens` 를 정할 때 씀 | 예 |
| `max_concurrency` | 이 기계가 그 끝점에 동시에 보내는 요청 상한(기본 8) | 아니오 |
| `timeout_s` | 요청 하나의 시간 초과(기본 300) | 아니오 |

> 〔VX-auth-fix 2026-12-05〕 인증 꼴 키 `auth`·`credentials_env`·`stands_for`·`tools`·`serves_repo`·`list_models` 를 더하고 `key_env` 는 `auth = bearer_env`(기본)에서만 필수가 됨. gcp 표는 새 이름으로 두고 `stands_for`(대신하는 등록부 이름)·`tools`(받는 도구)로 spine 이 길을 고름 — 「같은 이름이 열쇠」 규칙은 bearer 표에만. 정본 §G5.5.

그리고 최상위 `env_file`(선택): 인증 파일 경로. 없으면 pmodel.toml 옆 `.env`(없어도 오류 아님 ㉠ `config.py` `ENV_FILE_DEFAULT` · `.env` 는 git 제외 ㉠ `.gitignore`). spine 은 그 파일에서 끝점 표가 이름 댄 비밀 변수(`key_env` 또는 gcp 의 `credentials_env`) **하나**만 읽어 도구 env 에 넣음(다른 줄은 읽지 않음, 값은 어디에도 쓰지 않음). 〔VX-auth-fix — 감사 VA12 정정〕 판 1 의 「파일이 저장소 안이면 거부」는 구현(기본 `.env` 가 저장소 루트)과 어긋났음 → 규칙: `env_file` 이 저장소 루트(pmodel.toml 디렉터리) 안이면 **파일 이름이 `.env` 일 때만** 허용(git 이 제외하는 이름), 다른 이름이 저장소 안이면 거부(spine.md §5.24). gcp 의 **자격 증명 파일 자체**는 저장소·산출·작업·코퍼스 폴더 밖이어야 함(§G5.5 ②).

`pmodel.toml.example` 에 더할 예시(문안 — 이 회차에 파일을 고치지 않음, 배선 회차가 넣음):

```toml
# 생성 전용 이미지(다르게쓰기·문답 생성 — docs/design/generation-common.md §G5)
# [images."pmodel/gen-agent"]
# python = "envs/gen-agent/bin/python"

# 생성 끝점(선택) — 이름 = config 등록부(base_model.models)의 이름. 인증 키 값은 여기에 쓰지 않고 변수 이름만.
# env_file = "/home/<사용자>/.config/pmodel/keys.env"   # 저장소 밖. 이 파일의 key_env 변수만 도구에 넘김
# [endpoints."qwen3-5-122b-a10b"]
# url = "http://<주소>:8000/v1"
# key_env = "PMODEL_KEY_QWEN"
# model = "<서빙 모델 id — /v1/models 에 보이는 이름>"
# max_len = 262144
# max_concurrency = 8
# timeout_s = 300
# [endpoints."solar-open-100b"]
# url = "http://<주소>:8000/v1"
# key_env = "PMODEL_KEY_SOLAR"
# model = "upstage/Solar-Open-100B"
# max_len = 131072
```

실제 주소·서빙 id 는 장부 D2-0441 행과 조율자 확인값을 사람이 이 기계의 `pmodel.toml` 에 적음(이 회차는 쓰지 않음).

### G5.3 요청 꼴 · 생각 끄기 · 샘플링

- **생각 끄기**: 등록부 항목의 `chat_template_kwargs`(판 2 새 키 — 아래 config 제안)를 모든 요청의 `extra_body.chat_template_kwargs` 로 그대로 보냄. 값(하네스 조사 §2.8): Qwen3.5-122B-A10B = `{enable_thinking: false}` · Solar-Open-100B = `{enable_thinking: false, reasoning_effort: minimal, default_system_prompt: false}`(끝점에서 `enable_thinking` 이 동작함은 조율자 확인 ㉢, HF 틀은 `reasoning_effort` 만 읽음 — 둘 다 넣는 것이 안전, 모르는 틀 변수는 무시됨. `default_system_prompt: false` 는 Solar HF 틀이 시스템 프롬프트에 **오늘 날짜**를 넣는 것을 막음 — 넣으면 같은 요청이 날마다 다른 입력이 되어 캐시 열쇠와 실제 입력이 어긋남).
- **생각 샘 탐지**(C1 `c1.think_leak`): 원응답의 `reasoning_content`(또는 `reasoning`) 칸이 비어 있지 않음 · 응답 글에 `<think>`·`<|think|>` 꼴 · `usage.completion_tokens` 가 글 길이에 비해 지나치게 큼(계약 상수 — 완성 토큰 > 1.5 × 글 코드포인트 수 + 64, 파일럿 분포로 다음 판 조정). 하나라도 걸리면 탈락(재시도 대상).
- **샘플링**: 생성 칸 = config `synth.generation.sampling.<등록부 이름>`(temperature·top_p·top_k·presence_penalty·max_tokens_ratio — 시작 값은 모델 카드 권장, 파일럿이 고침: 설계 범위). 판정·왕복·망침 표본 칸 = 계약 상수 `temperature 0, top_p 1, max_tokens 1024`. `max_tokens` = min(`max_tokens_ratio` × 입력 조각 토큰 어림 + 256, `max_len` − 프롬프트 토큰 어림).
- **구조 출력**: 판정·왕복과 생성 칸의 최종 답은 `response_format = {type: json_schema, …}`(vLLM 구조 출력). 끝점이 JSON 스키마 강제를 못 하면(파일럿 0번 검사 §G15.4) 꼴 해석 실패가 C1 탈락으로 셈 — 강제 여부는 manifest `endpoint.json_schema` 에 기록.

### G5.4 전송 · 동시성 · 시간 초과 · 네트워크

- 비동기 클라이언트 하나, 끝점마다 세마포어 `max_concurrency`. 시간 초과 `timeout_s`. 재요청(같은 호출 그대로): 연결 오류·시간 초과·429·500~504 → 최대 `synth.generation.http_retries`(제안 3), 대기 2·4·8 초. 400·404·422 → 재요청 없이 그 단위 `gen_failed{http_4xx}`(예: 문맥 길이 초과). 401·403 → run 중단(`endpoint_auth_failed`).
- 〔VX-auth-fix〕 `auth = gcp_service_account` 끝점은 생성 엔진(이 절의 전송)에 넘어가지 않음 — respgen `qverify`·`qanswer` 만(§G5.5 ②⑨). 이 절의 전송 규칙은 그대로.
- **네트워크 단계**: 생성 단계 이름을 config `compute.network_stages` 에 더하고(§G15.5 제안), tool.toml 에 `[commands.generate] network = true`(spine 규칙 — 둘 다 있을 때만 오프라인 env 를 벗음, spine.md §5.22 ③). 생성 도구가 닿는 곳은 **끝점 하나**: precheck `network.endpoint_only` — `HTTP(S)_PROXY` 없음 확인, LangSmith 끔(§G4.3), 도구 코드가 끝점 밖 주소로 요청하지 않음(시험 GN-07: `fake` 엔진 + 소켓 감시로 끝점 밖 연결 0 — 하네스 조사 §5 ⑤ 「끝점 외 송신 없음」의 기계 확인).

### G5.5 끝점 인증 꼴 — `bearer_env`(지금) · `gcp_service_account`(새) 〔판 2 — VX-auth-fix 회차 2026-12-05 · contract-designer · 사람 결정 D2-1243 · 실측 D2-1240 · 리뷰 081506Z ①~⑤ · 감사 VA1~VA13 · 보정 방향 D2-1252 — 구현 회차 R-vx 대기〕

> 이 절이 끝점 인증의 **정본**이다. spine(`docs/tools/spine.md` §5.24) · respgen(`docs/tools/respgen.md` §35.34)은 자기 몫만 적고 여기를 가리킨다. 끝점 값(주소·동시 상한·시간 한도)의 정본은 이 기계의 `pmodel.toml` — 이 문서는 수치를 옮기지 않는다.
>
> **판 1 과 달라진 것**(VX-auth-fix): ⓐ 받는 도구는 **respgen 의 `qverify`·`qanswer` 하나뿐** — 생성 엔진 판 `gc-17` 은 하지 않음(generation-engine.md §E7.7 「하지 않음」) ⓑ 새 꼴 끝점은 **새 끝점 이름**의 표로 두고, spine 이 「이 표는 등록부 이름 X 를 respgen 에서만 대신함」 선언(`stands_for`·`tools`)으로 길을 고름 — 기존 `[endpoints."gpt-oss-120b"]`(생성 도구 다섯의 교차 판정 짝)는 그대로 ⓒ 서명은 표준 라이브러리 자체 구현이 아니라 **`google-auth` 를 respgen 실행 이미지에 고정**(③ 비교) ⓓ 목적지 허용 목록·재지정 거부·오류 기록은 상태 코드와 닫힌 사유만(⑤·⑧) ⓔ 재개 장부에 비밀 없는 끝점 표지 — 다르면 이어 받지 않음(⑦) ⓕ 산출 비밀 검사를 respgen 사후 검사에(⑤).

**① 끝점 표 키(§G5.2 에 더함 — 모르는 키·조합은 pmodel.toml 을 읽을 때 거부)**

| 키 | 뜻 | 필수 |
|---|---|---|
| `auth` | 닫힌 목록 `bearer_env` · `gcp_service_account`. 없으면 `bearer_env`(지금 동작 그대로) | 아니오 |
| `key_env` | `bearer_env` 에서만 — 지금 뜻 그대로. gcp 표에 적으면 거부 | bearer 에서 예 |
| `credentials_env` | gcp 에서만 — 인증 파일(`env_file`)에 든 **변수 이름**. 그 변수의 값 = 서비스 계정 자격 증명 파일의 **절대 경로**(경로도 pmodel.toml 에 쓰지 않음). bearer 에 적으면 거부 | gcp 에서 예 |
| `stands_for` | gcp 에서만 — 이 표가 **대신하는 등록부 이름**(예 `gpt-oss-120b`). 표 이름(예 `gpt-oss-120b-vertex`)과 달라야 함. bearer 에 적으면 거부 | gcp 에서 예 |
| `tools` | gcp 에서만 — 이 표를 받는 도구. 닫힌 목록 ⊆ `GCP_AUTH_TOOLS = ("respgen",)`(spine 계약 상수 — 이 꼴을 구현한 도구만). bearer 에 적으면 거부 | gcp 에서 예 |
| `serves_repo` | 끝점의 모델 id 가 등록부 `repo` 와 다른 이름일 때(관리형 접미 `-maas` 등) 「등록부 repo 와 같은 가중치」라는 이 기계의 선언. 도구가 끝점 모델을 등록부 repo 와 대조하는 자리(respgen 형식 점검 ①)는 이 값으로, 없으면 `model` 로 대조 | 아니오 |
| `list_models` | 불리언. bearer 기본 true(지금 동작). **gcp 는 false 만**(안 적으면 false · true 면 거부) — 도구가 `GET <url>/models`·`/version` 을 부르지 않고 표의 `model`·`max_len` 을 **선언값**으로 씀(관리형 끝점은 목록 API 가 없음 ㉢ D2-1240 이 재지 않음) | 아니오 |

- **gcp `url` 허용 목록**(spine 이 시작 전에 거부 — 정규식 정본은 spine.md §5.24): 호스트 = 전역 `aiplatform.googleapis.com` 또는 지역 `<지역>-aiplatform.googleapis.com` · 경로 = `/v1/projects/{project_id}/locations/<지역>/endpoints/openapi` · `https` · 포트·계정 정보(`user@`)·질의·조각·`..` 없음. 자리표는 `{project_id}` 하나 — 도구가 자격 증명 파일의 `project_id` 로 채움(계정 식별자를 pmodel.toml 에 적지 않음). 채울 값은 GCP 프로젝트 id 꼴 `^[a-z][a-z0-9-]{4,28}[a-z0-9]$` 만(경로를 바꾸는 글자가 들어가지 않게 — 어기면 `endpoint_credentials_invalid`). 도구는 채운 주소에 `chat/completions` 만 붙임. 지역은 `global` 추천(D2-1240 에서 `global`·`us-central1` 모두 200 ㉡ 장부 · 공식 모델 문서의 문맥 상한 131,072 는 `global` 기준 ㉡ 리뷰 081506Z ⑤ 가 인용한 구글 관리형 gpt-oss-120b 사양 쪽 — 값의 정본은 이 기계 pmodel.toml `max_len` · 국외 처리 제한은 이 과제에 적용하지 않음 D2-0557 ③). bearer 의 url 에서 `{`·`}` 는 거부.

**② spine 몫(pmodel-core — 상세 spine.md §5.24)**
- 위 키·조합·url 허용 목록 검사.
- **길 고르기**: 각 run 의 끝점 env 는 (등록부 이름 N = 파라미터 `model.name` 또는 `paired_models` 의 짝, 도구 T)로 고른다 — `stands_for = N` 이고 `tools` 에 T 가 든 gcp 표가 있으면 그 표, 없으면 지금처럼 `[endpoints."N"]`(bearer). 같은 (N, T)에 gcp 표가 둘 이상이면 pmodel.toml 을 읽을 때 거부. gcp 표는 **이름으로 직접 잡히지 않음**(그 표 이름을 등록부 이름으로 쓰는 run 이 있어도 넘기지 않음). 결과: 생성 도구 다섯·eval 은 gcp 표를 **받을 길이 없음** — 교차 판정 짝 `gpt-oss-120b` 는 그대로 기존 bearer 표.
- `PMODEL_ENDPOINT`(JSON): bearer 는 **지금 바이트 그대로**(적지 않은 새 키는 넣지 않음). gcp 는 `endpoint_name`(표 이름)·`url`(자리표 그대로)·`model`·`max_len`·`max_concurrency`·`timeout_s`·`auth`·`credentials_env`·`list_models`(false)(+ 적었으면 `serves_repo`)를 넣고 **`key_env` 칸을 넣지 않음** — 길 고르기가 막지만, 혹시 이 꼴을 모르는 사본에 닿아도 `endpoint_from_env` 가 `key_env` 를 못 찾아 시작 전 `endpoint_not_declared` 로 멈춤(두 겹 — 안전 쪽 실패). `stands_for`·`tools` 는 넘기지 않음.
- local 실행기는 `env_file` 에서 `credentials_env` 변수 **하나만** 읽어 도구 env 에 넣고(지금 key_env 와 같은 길), 자격 증명 파일 자체는 **열지 않음**. 값 검사: 절대 경로 · 저장소 루트(pmodel.toml 디렉터리)·`output_dir`·`work_dir`·`corpus_dir` 밖(심볼릭 링크는 푼 뒤) — 어기면 attempt 를 만들기 전에 멈춤(메시지에 경로 값을 쓰지 않고 변수 이름만). ssh 실행기는 지금처럼 비밀을 싣지 않음(원격에 자격 증명 없음 → 도구 `endpoint_key_missing`).

**③ 토큰 — respgen 모듈 `gcp_auth.py`(`tools/respgen/src/pmodel_respgen/` 하나뿐 · 사본 없음)**
- **서명 의존성(설계 범위 안의 결정 — 판 1 의 (가) 를 뒤집음)**:

| | (가) 표준 라이브러리 자체 구현(판 1) | (나) `google-auth` 를 respgen 실행 이미지에 고정 — **추천** |
|---|---|---|
| 구글 권고 | 어긋남 — 서비스 계정 OAuth 지침은 서명을 라이브러리에 맡기라고 권함(리뷰 081506Z ③ ㉡) | 따름 |
| 개인 키 처리 | 우리 DER 해석기 + 내장 `pow`(어림 150줄) — 알려진 답 시험은 정확성만 보고 해석기 결함·유지 비용은 못 봄 | 라이브러리(`google.auth.crypt` — 이미 이미지에 있는 `cryptography` 로 서명) |
| 이미지 | 그대로 | `containers/infer-vllm` 잠금에 **새 꾸러미 셋**(`google-auth`·`pyasn1-modules`·`pyasn1`) — `cryptography` 는 이미 vLLM 의 간접 의존으로 있음(㉠ `envs/infer-vllm` 에 50.0.2). 공급망 규칙(공개 2주 미만 판 금지)은 잠금 회차가 확인 |
| 지문·열쇠 | 영향 없음 | **영향 없음** ㉠: respgen·eval 이 잠금에서 대조하는 판은 vllm·torch·transformers 셋뿐(`respgen/inputs.py`·`eval/genflow.py` `lock_versions`) · manifest `image_digest` 는 두 도구 모두 null · 도구 소스 지문은 잠금 파일을 담지 않음. eval 은 같은 이미지지만 import 하지 않음 |
| 오프라인 원칙 | 지킴 | 지킴 — import 는 네트워크를 쓰지 않고, 발급은 우리 전송 어댑터(아래)로만 · 네트워크 단계 안에서만 |

  이미지는 eval 과 공유(`pmodel/infer-vllm` — respgen 의 끝점 엔진은 학생 토크나이저 때문에 transformers 가 있는 이 이미지가 필요 ㉠ tool.toml)라 「respgen 환경에만」은 「respgen 만 import」 뜻이다. 새 이미지를 따로 짓는 안은 transformers 까지 다시 묶어야 해 이득보다 비용이 큼. respgen 시작 전 검사는 gcp 끝점일 때만 `google-auth` 설치 판 = 잠금 판을 확인(아니면 `engine_missing` 과 같은 길의 환경 오류 — 메시지에 판만) · 그 판은 gcp 산출 머리에만 적음(`served.auth_lib`) — derivation_key 재료(`engine_versions`)에는 넣지 않음(bearer 산출·열쇠 불변).
- **자격 증명 읽기** `load(path)`(라이브러리에 넘기기 전 우리 검사): 파일 권한에 그룹·기타 비트가 있으면 거부(600 안내) · JSON · `type == "service_account"` · 칸 `project_id`·`private_key`·`private_key_id`·`client_email`·`token_uri` · `token_uri` ∈ 계약 상수 `TOKEN_URIS = ("https://oauth2.googleapis.com/token",)`(다른 주소면 서명문이 그곳으로 나가므로 거부) · `universe_domain` 칸이 있으면 `googleapis.com` 만 · `project_id` 꼴(①). 통과하면 `service_account.Credentials.from_service_account_info(…, scopes=["https://www.googleapis.com/auth/cloud-platform"])`. 실패 → `endpoint_credentials_invalid`(닫힌 사유 여덟: 파일 없음 · 읽기 권한 없음 · 권한이 너무 넓음 · JSON 아님 · 꼴이 다름 · 토큰 주소 허용 밖 · 프로젝트 id 꼴 아님 · 개인 키 해석 실패).
- **전송 어댑터**(라이브러리의 `google.auth.transport.Request` 자리 — `requests` 의존을 들이지 않음): 표준 라이브러리 urllib · 프록시 무시 · **재지정(3xx)을 따르지 않음**(상태 코드만 들고 실패) · 주소가 `TOKEN_URIS` 밖이면 보내지 않고 실패 · 시간 한도 30초. 라이브러리 안쪽 재시도와 겹치지 않게 일시 오류는 어댑터 바깥 한 곳에서만 셈(구현 몫 — 시험 ⓑ 가 총 시도 수로 확인).
- **발급·갱신**: 발급 = 라이브러리 `refresh(어댑터)` · 수명은 응답 값(3600 을 가정하지 않음) · 남은 수명이 계약 상수 `REFRESH_MARGIN_S = 300` 초 아래면 다음 요청을 보내기 전에 새로 발급(라이브러리 기본 여유값을 쓰지 않고 이 값으로 판단).
- **동시 호출 공유**: 프로세스당 토큰 하나 · 잠금 안 한 번만 발급(single-flight — 한 스레드가 발급하는 동안 다른 요청은 기다렸다 같은 토큰을 씀) · **메모리에만**(디스크·프로세스 사이 공유 없음 — run 마다 새 발급).
- **본 요청의 401**: 쥔 토큰을 버리고 한 번 새로 발급해 같은 요청을 한 번 다시 보냄(전송 재요청 횟수에 세지 않음) → 또 401 이면 `endpoint_auth_failed`. **403** 은 갱신으로 풀리지 않으므로(권한·모델 사용 동의) 바로 `endpoint_auth_failed`.
- **토큰 끝점 응답**: 400·401·403 → `endpoint_token_failed`(재요청 없음) · 연결 오류·시간 초과·429·5xx → 2·4·8 초 대기로 3번 다시 보낸 뒤(총 시도 4) `endpoint_unavailable`(항목 `endpoint.token` — 「토큰 끝점에 닿지 못함」) · 3xx → `endpoint_unavailable`(재지정 거부).
- **시험 손잡이 금지**: `TOKEN_URIS`·시계·url 허용 목록을 바꾸는 **환경 변수·파라미터를 두지 않음** — 시험은 같은 프로세스 안에서 모듈 상수를 바꾸거나 시계 함수를 주입(실행 중 바꿀 길이 있으면 서명문을 아무 주소로 보낼 수 있음).

**④ 오류 이름 — respgen `[errors]` 에만 새 둘(생성 엔진 정본 `errors.ERRORS` 는 건드리지 않음)**
- `endpoint_credentials_invalid`(class environment · exit 2) — 「끝점 자격 증명 파일을 쓸 수 없습니다(<닫힌 사유>) — 인증 파일의 그 변수에 서비스 계정 키 파일의 절대 경로를 적고 파일 권한을 600 으로 둔 뒤 같은 명령. 파일 내용·경로는 화면·로그에 쓰지 않습니다」
- `endpoint_token_failed`(class environment · exit 2) — 「구글 인증 서버가 접근 토큰 발급을 거부했습니다(<닫힌 사유>) — invalid_grant 면 이 기계 시계가 맞는지(UTC 동기)와 서비스 계정 키가 폐기되지 않았는지 확인한 뒤 같은 명령」. 닫힌 사유 = OAuth 오류 칸 `error` 가 `invalid_grant`·`invalid_client`·`unauthorized_client`·`invalid_scope`·`access_denied`·`invalid_request` 중 하나면 그 값, 아니면 `other`(`error_description` 과 응답 글은 쓰지 않음).
- 지금 이름 재사용(오류 표의 recovery 글은 그대로 — 메시지에서 gcp 를 말함): `endpoint_key_missing` — `credentials_env` 변수가 빔 · `endpoint_auth_failed` — 본 요청 401 두 번·403(gcp 메시지: 「서비스 계정에 Vertex AI 사용 권한(`roles/aiplatform.user`)과 그 모델의 사용 동의가 있는지 확인」) · `endpoint_unavailable` — 토큰 끝점에 닿지 못함·본 요청 전송 실패·재지정 · `endpoint_not_declared` — gcp 표를 `qverify`·`qanswer` 말고 다른 명령(selfrw 끝점 교사 등)이 받음(「Vertex 인증 끝점은 검증 호출에만 — 끝점 교사는 bearer_env 끝점」).

**⑤ 비밀 취급**
- 비밀 다섯 = 개인 키 · `private_key_id` · 접근 토큰 · JWT 서명문 · 자격 증명 파일 경로. 준비밀 둘(같이 쓰지 않음) = `client_email` · `project_id`(채운 url 포함).
- 쓰지 않는 곳: 산출(레코드·보고·manifest·measures) · 호출 장부(요청 몸통에 머리·url 없음 — 지금 그대로) · 부분 산출 · 실행 기록(`run_context.json`·`params.json`·`status.json`·로그·표준 출력) · 오류 글 · 예외 문자열.
- **오류 기록 = 상태 코드 + 닫힌 사유만**(gcp 끝점의 모든 실패 — 본 요청·토큰): 응답 글을 메시지·로그·장부에 **한 글자도 넣지 않음**(가림으로 지우는 판 1 방식은 버림 — 오류 글에 요청 원문이 되비치면 가림으로 못 막음). 본 요청의 닫힌 사유 = 구글 API 오류 꼴 `error.status` 가 표준 상태 이름(`INVALID_ARGUMENT`·`FAILED_PRECONDITION`·`OUT_OF_RANGE`·`UNAUTHENTICATED`·`PERMISSION_DENIED`·`NOT_FOUND`·`ALREADY_EXISTS`·`ABORTED`·`RESOURCE_EXHAUSTED`·`CANCELLED`·`DATA_LOSS`·`UNKNOWN`·`INTERNAL`·`UNIMPLEMENTED`·`UNAVAILABLE`·`DEADLINE_EXCEEDED`) 중 하나면 그 값, 아니면 `other`. bearer 끝점의 지금 규칙(「글 앞 200자」 — `served.py`)은 바꾸지 않음(eval 사본 바이트 불변 — 이 회차 범위 밖).
- 장치: 비밀을 쥔 객체는 `repr` 에 비밀 칸을 넣지 않음 · 하위 예외(urllib·google-auth — url·머리·응답 글을 담을 수 있음)를 감쌀 때 원인 사슬을 끊고(`from None`) 만든 메시지만 올림 · spine 은 자격 증명 파일을 열지 않고 경로 값을 어떤 메시지에도 쓰지 않음.
- **산출 비밀 검사(respgen 사후 검사 — 새 검사 `respgen.no_endpoint_secrets`, gcp run 에서만)**: 도구가 메모리에 쥔 실제 값(발급한 모든 토큰 · `private_key_id` · PEM 본문 줄 각각 · 자격 증명 경로 · `client_email` · `project_id`)이 새 산출 폴더(압축 샤드는 풀어서)와 그 run 의 로그 파일에 한 번이라도 나오면 실패(`postcheck_failed` — 메시지에는 어느 파일인지와 비밀 종류만) · 이 검사가 실패하면 `_tmp-…` 폴더를 남기지 않고 지움(비밀이 디스크에 남지 않게). 생성 엔진의 `gen.no_secrets` 는 gcp 표를 받지 않으므로 해당 없음.

**⑥ 시험(test-engineer 분리 — 실제 자격 증명·실제 구글 주소를 쓰지 않음)**
- ⓐ **서명 유효**: 시험이 `openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048` 로 임시 키를 만들어(저장소에 키 파일을 두지 않음) 가짜 토큰 끝점이 받은 JWT 의 머리(`alg RS256`·`kid`)·본문(`iss`·`scope`·`aud = token_uri`·`iat`·`exp`)이 맞고 서명이 `openssl dgst -sha256 -verify`(공개 키)를 통과함.
- ⓑ **가짜 토큰 끝점 + 가짜 끝점**(로컬 HTTP · `TOKEN_URIS`·허용 목록은 시험 프로세스 안에서만 바꿈 · 시계 주입): 첫 요청 전 발급 1회 · 동시 64 요청에 발급 1회 · 만료 299초 전 → 다음 요청 전 갱신 1회 · 401 한 번 → 갱신 1회 뒤 성공 · 401 두 번 → `endpoint_auth_failed` · 403 → 갱신 없이 `endpoint_auth_failed` · 토큰 400 `invalid_grant` → `endpoint_token_failed`(사유 `invalid_grant`) · 토큰 400 에 모르는 `error` → 사유 `other` · 토큰 503 넷 → `endpoint_unavailable`(`endpoint.token`) 이고 가짜 토큰 끝점이 받은 요청 = 4 · 토큰·본 요청 302(다른 로컬 포트로) → 따라가지 않고 `endpoint_unavailable`, 재지정 목적지가 받은 요청 0 · 본 요청·형식 점검에서 `/models`·`/version` 요청 0.
- ⓒ 자격 증명 거부 사유 여덟이 각각 `endpoint_credentials_invalid`(`project_id` 에 `/`·`..` 를 넣은 변형 포함).
- ⓓ **비밀·되비침 음성 대조**: 고유 표지를 박은 가짜 자격 증명(`client_email`·`project_id`·`private_key_id`·발급 토큰 문자열)과 **고유 표지를 박은 합성 요청 원문**(청크·질문 글)으로 성공 run 하나와 실패 run 다섯(본 요청 401 두 번 · 토큰 거부 · 파일 권한 644 · 본 요청 400 의 응답 글이 요청 몸통 전체와 `project_id` 를 되비춤 · 토큰 400 의 `error_description` 이 서명문을 되비춤)을 돌린 뒤, 산출 폴더 · `_runs` 실행 기록 · 로그 · 표준 출력·오류의 **모든 바이트**에서 비밀 다섯 + 준비밀 둘 + PEM 본문 64자 조각의 출현 0, **실패 run 의 기록에서 합성 원문 표지 출현 0**(성공 run 의 산출에는 원문이 정상으로 있음). 검사기가 살아 있음을 보이는 대조: 일부러 경로·응답 글을 메시지에 넣은 변형을 돌리면 같은 검사기와 `respgen.no_endpoint_secrets` 가 잡음.
- ⓔ **spine**: 거부 조합(gcp + `key_env` · bearer + `credentials_env`·`stands_for`·`tools` · 모르는 `auth` · gcp 에 `stands_for`·`tools` 빠짐 · `stands_for` = 표 이름 · `tools` 에 `respgen` 밖 이름 · 같은 (이름, 도구)에 gcp 표 둘 · gcp `list_models = true` · bearer 의 자리표 · 허용 목록 밖 url(다른 호스트 · `http` · 포트 · `user@` · 질의 · `..` · 다른 경로) · 경로가 저장소 안 · 상대 경로) · bearer 표의 `PMODEL_ENDPOINT` 바이트가 지금과 같음 · 길 고르기: 같은 등록부 이름으로 respgen run 은 gcp 표, rephrase·qagen 의 `paired_models` 짝과 eval 은 bearer 표 · gcp 표 JSON 에 `key_env` 칸 없음 · **지금 사본 전부**가 gcp JSON 을 `endpoint_not_declared` 로 거부 — 다섯 도구 각자의 엔진 사본 `endpoint.endpoint_from_env`(판 gc-11 ~ gc-16 의 서로 다른 바이트마다 하나) · eval·respgen `served.endpoint_from_env`.
- ⓕ 네트워크(§G5.4 GN-07 넓힘): 소켓 감시로 연결 목적지 = 끝점 호스트 + 토큰 호스트 둘뿐.

**⑦ 열쇠 · 호환 · 재개**
- `auth`·`credentials_env`·`stands_for`·`tools`·`serves_repo`·`list_models`·`url` 은 기계 값(run_key·params 밖 — §G5.2 그대로) → 끝난 산출(qverify 포함)은 끝점을 옮겨도 낡지 않음. 판정자 이름(등록부 이름 · each_model run id · 산출 이름 꼬리 · 레코드 `verifier.name`)은 `gpt-oss-120b` 그대로이고, 무엇으로 판정했는지는 내용 칸(`verifier.served_model`·머리 `served`)이 적음 — 이름과 끝점을 가른 이유는 respgen.md §35.34 ②.
- 끝점 표 `model` 이 바뀌어도 respgen 열쇠는 그대로 — qverify·qanswer 의 장부 재료(요청 몸통에서 서빙 이름을 뺀 칸)에 모델 이름이 없음. 생성 엔진(pmodel-gen)은 호출 열쇠에 서빙 이름을 담으므로(감사 VA2) 그쪽 끝점 표를 바꾸면 장부 재사용이 무너짐 — 그래서 길 고르기로 생성 도구에는 gcp 표가 닿지 않게 함.
- **재개 장부의 끝점 표지**(리뷰 081506Z ②): 도구가 끝점 표지 `endpoint_fp` = sha256(정규 JSON `{auth, url(자리표를 채우기 전 그대로), model, serves_repo, max_len}`) 앞 16자를 셈(비밀·준비밀 없음 — 프로젝트 id 는 넣지 않으므로 자격 증명만 바꾸면 표지는 같음). 덩이 부분 산출 폴더(명령마다)에 `endpoint.json` 으로 첫 덩이를 보내기 전에 씀. 시작할 때 그 폴더가 이미 있고 표지가 **다르거나 없으면**(이 규칙 전의 부분 산출 포함) 그 폴더의 덩이를 **하나도 이어 받지 않고** 비운 뒤 처음부터(로그 한 줄 「끝점 표지가 달라 이어 받지 않음 — 앞 12자 <옛> → <새>」) — 한 산출 안에 두 끝점의 판정이 섞이지 않음. bearer 도 같은 규칙(산출 바이트 불변 — 표지는 부분 산출에만). gcp 산출 머리 `served` 에는 표지도 적음(`endpoint_fp` — 새 run 만).
- 기존 승인 산출과 호출 장부 재생은 그대로 — 엔진 `replay`·`fake`·respgen 재생 검사는 끝점 env 와 자격 증명을 읽지 않음.
- `list_models` false 의 끝점 사실: `models_sha256` = 목록 API 와 **같은 식**에 행 하나(`sha(canon([[model, max_len]]))`) · 칸 `models_source: "declared"` 를 **그때만** 더함(목록 API 가 그 한 줄만 돌려준 bearer 산출과 지문 값이 같을 수 있으므로 출처는 이 칸이 가름 · bearer 산출 바이트 불변).
- `max_len`: 목록 API 가 없으면 서버와 대조할 수 없는 선언값. 정본 = 이 기계 pmodel.toml. qverify 요청은 짧아(형식 점검 ⑤ 의 출력 상한이 지배) 실질 영향이 작음.

**⑧ 네트워크 목적지** — §G5.4 「끝점 하나」를 gcp 에서는 **끝점 호스트(① 허용 목록) + 토큰 호스트(`oauth2.googleapis.com`) 둘**로 넓힘 · 재지정은 따르지 않음. 청크 원문이 구글 클라우드로 나가는 것은 외부 끝점 허용(D2-0983 · D2-1022) 범위 안.

**⑨ 이 꼴을 받는 도구** — **respgen `qverify`·`qanswer` 만**(spine 길 고르기 `tools = ["respgen"]` + respgen 감싸개가 명령을 다시 거름). 받지 않음: eval(`served.py` 사본 불변 — 소스 지문 불변) · 생성 도구 다섯(엔진 사본을 쓰는 rephrase gc-11 · qagen gc-12 · sftgen gc-12 · casegen gc-13 · examgen gc-16 ㉠ `VENDORED.json` — 교차 판정 짝을 쓰는 도구 전부, 감사 VA6) · respgen selfrw 끝점 교사. 생성 엔진 정본 `pmodel-gen` 은 판을 올리지 않음(generation-engine.md §E7.7). 생성 도구 다섯이 쓰는 `gpt-oss-120b` 짝은 기존 bearer 표(외부 서버)가 그대로 맡음 — 그 서버를 내리면 그 도구들의 교차 판정이 끝점 없음으로 멈추는 것은 지금과 같음(그때 엔진 판을 올릴지는 따로 정함).

## G6. 하네스 — 어느 칸에 에이전트를 두나(판 2 — D2-0441 ③, 하네스 조사 §2.5)

「런타임에 에이전트 없음」은 운영(사람 대신 판단하는 바깥 에이전트) 금지입니다. 아래 에이전트는 **`pmodel run` 이 부르는 도구 안의 부품**이고, 바깥 흐름(§G3)은 코드가 고정하며, skill·도구·모델·프롬프트 판과 모든 호출이 기록·캐시됩니다.

| 칸 | 꼴 | 이유 |
|---|---|---|
| 생성(S1·S2) | **deepagents 최소 꼴**(§G6.1) — `config synth.generation.harness = agent`. 대조 꼴 `single_call`(같은 skill 본문을 프롬프트로, 도구 없음)도 같은 코드 길에 둠 | D2-0441 ③. 에이전트의 이점(도구로 원문 앞뒤 조회·자기 점검)이 실제로 있는 유일한 칸 |
| 1차 검증(C1) | **코드**(결정적 검사기) | 결정적·무료·재실행 같음 |
| 1차 재시도 | **코드가 정함** — C1 탈락분에 한 번, 생성 칸을 attempt 1 로 다시 부름 | D2-0441 ④ |
| 2차 판정(C2) | **같은 모델의 판정 에이전트**(deepagents 최소 꼴 — 생성 대화와 분리된 새 에이전트, 작성자 가림, 판정 skill·판정 도구, 구조 출력 → 코드가 인용 재대조 — §G6.2) | **사람 지시 2026-11-12** — 하네스 조사 §2.5 의 「판정은 단일 호출」 추천(ⓐ 기각안)을 대체. 그 조사가 든 위험(판정 비용·분산 증가, 루프가 「통과할 때까지」로 변질)은 ① 판정 에이전트에 생성·수정 도구가 없고(판정만 함) ② 호출 상한 ③ 판정 호출을 measure 로 따로 셈 ④ 최종 판정을 코드가 다시 대조하는 것으로 막음 |
| 왕복 답(qagen C2 앞) | **같은 모델 단일 호출**(구조 출력, temperature 0) — 에이전트 아님 | 답하는 쪽이 코드 정답·C1 결과를 보면 왕복이 무의미 — 조각 글 + 질문만 주는 「눈 가린 답」이라 도구가 필요 없음 |

### G6.1 생성 칸 — deepagents 최소 꼴

> **대체됨(2026-11-14, D2-0470)**: deepagents 를 뺌. 생성 칸은 엔진 `generate` 칸의 단일 호출이 기본이고, 도구를 붙이는 길은 생성기 묶음 `loop` 선언 + 반복 구현 `own` 하나([`generation-engine.md`](generation-engine.md) §E3.4·§E5.3). 이 절의 도구 목록·호출 상한·「판 2.1 마지막 호출」 규칙은 이행하는 두 묶음이 **동작 그대로** 가져감(재생 동등성 — 같은 문서 §E9).

- `create_deep_agent(model=engine.chat_model(), tools=[…아래 도구…], system_prompt=<코드가 조립>, response_format=<도구별 출력 스키마>, backend=StateBackend(), middleware=[CallLedger, ModelCallLimitMiddleware(run_limit = agent_max_model_calls)])` + 하네스 판(`HarnessProfile`)으로 **기본 도구를 모두 뺌**(`ls`·`read_file`·`write_file`·`edit_file`·`glob`·`grep`·`execute`·`write_todos`) · general-purpose 하위 에이전트와 `task` 끔 · 요약 미들웨어 뺌 · `skills=` 를 주지 않음(점진 공개 안 씀). 판 고정 목록 §G6.4. 정확한 API 꼴은 하네스 조사 §2.1(0.7.35 휠 소스 ㉠)을 따르고, 고정 판(0.7.32)에서 다르면 구현자가 고정 판 소스를 보고 맞춤.
- **skill 본문은 코드가 넣음**(하네스 조사 §1 ⑥): 단위의 (원천 갈래, 문체·꼴)로 skill 을 결정적으로 고르고(아래 자리 규칙), 정해진 순서(base → source → style/form)로 이어 시스템 프롬프트에 넣음. 모델이 skill 을 고르지 않음.
- **에이전트에 주는 도구**(모두 결정적·읽기 전용·이 단위 범위 안 — 판 2 목록, 추가는 계약 판 올림):

| 도구 | 하는 일 | rephrase | qagen |
|---|---|---|---|
| `read_neighbor(which: prev\|next)` | 같은 문서의 바로 앞·뒤 조각 글(학습 쪽 보기)을 돌려줌 — 지시어·생략 주어를 풀 때. 단위당 각 1회 | ○ | ○ |
| `check_draft(text)` | C1 결정적 검사를 그 글에 돌려 `{passed, failed[{check, detail}]}` — C1 과 **같은 함수**(`factcheck`·도구별 검사), 출력 쪽 오염 대조는 빼고 | ○ | — |
| `check_question(question)` | qagen C1 질문 검사(혼자 섬·문맥 귀속·서지·정답 노출·사실 보존) | — | ○ |
| `law_full_name(abbr)` | 법령 약칭 → 정식 이름(정제 산출의 법령 이름 표에서 — 사전에 없으면 null) | ○(법령·행정규칙) | ○ |

  `check_draft`·`check_question` 의 허용 여부는 Q2-162(설정 `synth.generation.self_check_tool`) — 끄면 표에서 빠짐(`tools` 지문이 바뀌어 열쇠가 갈림).
- **모델 호출 상한** `synth.generation.agent_max_model_calls`(Q2-162 — 조율자 제안 3): 생성 칸 attempt 하나 안의 모델 호출 수. 넘으면 그 attempt 는 `c1.call_limit` 로 C1 탈락(→ 재시도 1회 규칙을 그대로 받음). deepagents 기본 `recursion_limit` 9,999 를 믿지 않음(하네스 조사 §0 ⑤).
- 생성 칸의 최종 답 = 구조 출력(rephrase `{text}` / qagen `{question}` 또는 참거짓 `{statement}`). 도구 호출 없이 바로 답해도 됨.

**판 2.1 호출 상한의 마지막 호출(2026-11-12, 6조각 파일럿 뒤 — 사람 결정 「추천대로」)**: 생성·판정 에이전트 모두 ① 상한의 마지막 호출에는 최종 답 도구만 붙이고 `tool_choice` 로 그 도구를 지정 ② 모델이 도구 없이 글로만 답하면(남은 호출이 있을 때) 최종 답 도구를 지정해 한 번 더 부름. 근거: Qwen 은 자기 검사만 되풀이하다 상한(생성 절반), 판정은 도구를 하나씩 불러 4번에 미완 / Solar 는 판정을 글로 답해 해석 실패. 강제된 답이 형식에 안 맞으면 `c1.form_parse`·`c2.parse`, 마지막 호출에 이르고도 답이 없으면 그대로 `call_limit`. 판정 호출 상한 4 → 5(생성 3 유지). 구현 `gencore.make_chat_model(final_name, call_limit)` — 두 도구의 바이트 같은 사본. 같은 날 이어서: 판정 출력 상한 `JUDGE_SAMPLING.max_tokens` 1024 → 2048(인용 여럿으로 잘림) · 판정 skill(rj-base·qj-base 판 2) 「인용 1~3개, 각 한 문장 200자 안」 · 다르게쓰기 C1 의 극성은 config `rephrase.fact_checks` 에서 빼 「기록만」(끈 검사의 실패 내용은 skip 상세에 남아 판정이 봄) · 법령 인용 skill(rp-law-quoted-explain 판 2) 조문마다 「인용」+풀이 꼴과 꾸민 예시 · 한 글자 수사 + 항·호(「사항」) 는 수 아님.

### G6.2 2차 검증 — 같은 모델의 판정 에이전트(사람 지시 2026-11-12 · 자기 판정 위험 보완 D2-0442 ③ · 하네스 조사 §2.9)

> **일부 대체됨(2026-11-14, D2-0470)**: ① 의 「`create_deep_agent` 다시」와 ③ 의 판정 도구 목록은 엔진 `judge` 칸 + 묶음 `loop.judge`·`tools/`([`generation-engine.md`](generation-engine.md) §E3.2·§E4) 로. 작성자 가림·출력 구조·이유 코드·인용 재대조·호출 상한·왕복 답·망침 표본·판정 비용 셈(②④~⑪)은 그대로 — 이유 코드·점검표 글은 묶음 `checklists/` 로 자리만 옮김. 판정 칸을 단일 호출로 바꿀지는 같은 문서 Q-E1.

1. **새 에이전트·작성자 가림**: 생성 칸과 같은 모델(D2-0442)이지만 **따로 지은 에이전트**(`create_deep_agent` 다시 — 생성 대화·생성 skill·생성 도구 기록을 넣지 않음). 「네가 쓴 글」이라고 밝히지 않고 「글 A(원문)·글 B(후보)」(qagen: 「원문·질문·정답 구절」)로 부름. 하네스 최소 꼴은 §G6.1 과 같음(기본 도구·하위 에이전트·요약 끔, StateBackend, CallLedger, `ModelCallLimitMiddleware`).
2. **판정 skill**(코드가 골라 시스템 프롬프트에 넣음 — §G6.5): rephrase `rj-base` + `rj-src-<원천 갈래>`(+ 법령 `rj-law-verbatim`) / qagen `qj-base` + `qj-src-<원천 갈래>` + `qj-form-<꼴>`. 판(`metadata.version`·sha256)이 `unit_key.judge_skills[]` 와 판정 호출의 `call_key` 에 듦.
3. **판정 도구**(결정적·읽기 전용·이 단위 범위 안):

| 도구 | 하는 일 | rephrase | qagen |
|---|---|---|---|
| `read_source(start?, end?)` | 원문 조각 글(또는 그 구간)을 돌려줌 — 프롬프트에 이미 있는 원문을 구간으로 다시 볼 때 | ○ | ○ |
| `read_neighbor(which: prev\|next)` | 같은 문서 앞·뒤 조각(지시어·생략 주어 확인) — 각 1회 | ○ | ○ |
| `verify_quote(quote)` | 인용 글이 원문(NFC·공백 정규화)에 있는지와 위치 `{found, start, end}` — 최종 판정의 인용 재대조와 **같은 함수**(rephrase 는 판 2.4 부터 `verify_quote(quotes: [..])` — 인용 여럿을 한 호출로, 인용마다 `{found, start, end}`) | ○ | ○ |
| `get_c1_results()` | 이 후보의 C1 결정적 검사 결과(검사 id 별 pass/skip·잡은 값 쌍 — 예: 숫자 다중집합) — 기계가 이미 본 것을 다시 보지 않고 뜻 보존에 집중하게(rephrase 는 판 2.4 부터 **도구 없이** 판정 사용자 메시지의 「기계 검사」 요약으로) | — | ○ |
| `answer_span()` | 코드 정답 구간과 그 원문 문장 | — | ○ |

4. **최종 판정 = 구조 출력**: rephrase `{verdict: pass|fail, reasons: [<이유 코드>], quotes: [{claim, quote}]}` · qagen `{verdict, reasons, quotes}`(qagen 의 quote = 질문 조건·정답의 원문 근거). 이유 코드 닫힌 목록 — rephrase `RJ_REASONS_V1 = {meaning_changed, fact_added, fact_dropped, condition_changed, scope_changed, law_text_altered, unsupported_claim, other}` · qagen `QJ_REASONS_V1 = {not_answerable, multiple_answers, condition_changed, context_dependent, answer_leak, wrong_answer, other}`. `verdict = pass` 면 `reasons = []`, `fail` 이면 하나 이상.
5. **코드가 인용을 다시 대조**: 최종 판정의 `quotes` 를 `verify_quote` 와 같은 함수로 다시 확인 — 못 찾은 인용이 하나라도 있으면 판정이 pass 여도 `c2.quote_missing` 로 탈락(판정의 「통과」를 그대로 믿지 않음). `verdict = pass` 인데 `quotes` 가 비면 `c2.no_quote` 탈락(후보의 주장마다 근거를 대게 하는 규칙).
6. **판정 호출 상한** `synth.generation.judge_max_model_calls`(사람 결정 대기 Q2-162 ② — 제안 4: 원문 다시 보기·인용 확인 두 번·최종 답). 넘으면 `c2.judge_incomplete` 로 탈락(보수 쪽 — 판정 못 한 것을 통과시키지 않음). 판정 에이전트에는 글을 고치거나 다시 쓰는 도구가 없음 — 판정만 함(루프가 「통과할 때까지 고치기」로 변질하지 않게).
7. **qagen 왕복 답**: 판정 에이전트 앞에 같은 모델 단일 호출(조각 글 + 질문만, 객관식은 보기도 — 프롬프트 판 `qx-2`) → 코드가 정규화해 코드 정답과 대조(구절 꼴은 포함 관계 허용 — 계약 상수). 불일치면 `c2.roundtrip_mismatch` 로 탈락하고 판정 에이전트를 부르지 않음(비용 절약).
8. **판정 망침 표본**(판정 감도 — 갈래마다 따로): C2 를 통과한 후보 가운데 `sha256("probe:<seed>:<unit_id>")` 순 앞 `synth.generation.judge_probes`(제안 64) 개를 코드로 사실 하나 바꿔(숫자·경계어·극성·주체 — 보정 표본과 같은 망침 함수) **같은 판정 에이전트(새 대화)로 한 번 더** 판정 → 잡은 몫 = measure `<도구>.judge_probe{n, caught, sensitivity}`. 망침 표본은 산출에 들어가지 않음(호출 기록 `cell = probe`).
9. **2차 결과는 탈락 결정에만**. 파일럿 갈래 비교에서 2차 통과율은 **보조 열**(자기 판정은 관대한 모델이 이김 — 하네스 조사 §0 1-2). 주 지표 = C1 통과율 + 사람 감사 정확도(§G8).
10. **판정 비용은 따로 셈**: measure `<도구>.calls{gen, judge, roundtrip, probe}`·`tokens_by_cell{gen, judge, roundtrip, probe}{in, out}`·`judge_calls_per_unit{p50, p90, max}` — 판정 에이전트가 늘린 호출 수를 파일럿 비교표에 따로 보임.
11. ~~측정용 교차 판정(상대 모델로 표본을 판정)은 두지 않음~~ — **판 2.5(2026-11-12 사람 결정)로 뒤집음**: 같은 모델 판정은 결함을 통과시키므로 교차 판정(`paired_models`)을 둔다(§G15 판 2.5 문단). 기본(`paired_models` 없음)은 이전과 같은 모델 판정.

### G6.3 단일 모델 규칙 · 라이선스 · 파일럿 전용 갈래

> **뜻 정리(2026-11-14 — [`generation-engine.md`](generation-engine.md) §E3.6, 감사 GE11)**: 아래 「한 run = 한 모델」은 지금 「산출의 생성 모델 하나(`gen.single_model`) + 칸마다 모델 하나로 정해짐(섞지 않음) + 판정 칸은 교차 판정 짝(D2-0453 ②)」으로 읽습니다. 풀이 칸만 여러 모델을 허용할지는 사람 결정 대기(같은 문서 Q-E11).

- **한 run = 한 모델**(D2-0442): 파라미터 `model`(each_model 이 넣는 등록부 항목) 하나. 모든 호출 기록의 `request.model` = 그 끝점의 `model`, postcheck `gen.single_model`(산출·장부·호출 기록 전체에서 모델이 하나)(**판 2.5: 선택 파라미터 `paired_models` 가 이 모델을 가리키면 호출 기록의 모델이 둘 — 생성 칸 = 생성 모델, 2차 판정·왕복·망침 표본 칸 = 판정 모델. 생성된 조각·문항의 `generator` 는 여전히 하나. 문서 끝의 「판 2.5」 문단**). 판 1 의 입력 `judge`·`crosscheck` 와 precheck `judge.family_differs`·`crosscheck.family_differs` 는 지움.
- **모델 영수증 입력을 뺌**(D2-0439 ④ 대체): 가중치를 이 기계에 받지 않으므로 `model_receipt` 를 소비하지 않음. 대신 ① 등록부 항목(repo·revision·family·license·`chat_template_kwargs`)이 파라미터로 run_key 에 듦 ② precheck `endpoint.*`(§G15.4)가 `/v1/models`·`/version` 을 읽어 서빙 모델 id·최대 길이를 대조하고 manifest `endpoint{served_model, max_model_len, server_version, models_sha256}` 에 기록. 끝점이 실제로 어떤 revision 을 서빙하는지는 검증할 수 없음 — 등록부 `revision` 은 「사람이 확인한 서빙 판」(모르면 null, 레코드에 `revision_verified: false`).
- **라이선스**: precheck `generator.license_allowed` = 등록부 `license` ∈ `base_model.training_licenses`(D2-0388 — 생성물이 학습 자료가 되므로 학습 후보와 같은 목록). **판 2: 이 검사는 `scope = all`(대량)에서만 막고, 파일럿에서는 결과를 기록만**. 파일럿 산출은 모두 레코드 `gen.use = pilot_only` 로 나가고, 대량 생성(`scope = all`)만 `train` 을 씀 — mix(다음 판)는 `pilot_only` 를 받지 않음(mix 다음 판 precheck 안건), 대량 생성은 허용 목록 밖 모델이면 시작 전 거부. 그래서 Solar-Open-100B(「Upstage Solar License」 §4(e) — 그 생성물로 학습한 모델 배포 시 이름·표기 의무 해석이 갈림, 하네스 조사 §2.6)의 갈래도 **파일럿은 막지 않고**(사람 지시 2026-11-12 — 두 갈래 동시 파일럿) 비교표의 「최종 선택 때 고려 사항」 칸에 라이선스·허용 목록 안/밖을 적음(§G15.7). 산출은 학습 데이터로 넘어가지 않음(`pilot_only` + 대량 precheck). 대량 생성에 Solar 를 쓸지는 사람 결정 **Q2-161**.
- 레코드마다 `generator{name, family, repo, revision, revision_verified, served_model}`·`engine{name, version}`·`harness{kind, version}`·`skills[]`·`tools[]`·`prompt{id, sha256}`·`sampling`·`unit_key` 를 적음(D2-0437 ① — 모델별로 나눠 분석).

### G6.4 생성 전용 환경 — 이미지 `pmodel/gen-agent`

> **일부 대체됨(2026-11-14, D2-0470)**: 이미지 이름·자리는 그대로, 잠금 내용에서 deepagents·langchain* 를 뺌 — 엔진 의존은 [`generation-engine.md`](generation-engine.md) §E1 ①·§E9.7.

- 이미지 이름 `pmodel/gen-agent`, 인터프리터 = `pmodel.toml [images."pmodel/gen-agent"] python = "envs/gen-agent/bin/python"`(§G5.2 예시 — `pmodel/train-hf` 와 같은 꼴, spine 이 그 인터프리터로 도구를 띄움). 도구는 이 환경에서 import 가능한 것만 씀(pydantic·zstandard·httpx 포함 — 판 고정 목록에 명시).
- **판 고정 목록 자리**: `containers/gen-agent/{pyproject.toml, requirements.lock.txt, uv.lock}`(`containers/train-hf` 와 같은 꼴 — `[tool.uv] exclude-newer` 로 2주 규칙). 고정 판(조율자 전달 2026-11-12, 하네스 조사 §0 ⑥ ㉠): **deepagents 0.7.32 · langchain 1.4.7 · langchain-core 1.7.1 · langgraph 1.2.18 · langchain-openai 1.7.3**(langsmith 등 간접 의존은 잠금 파일이 정함 — 이 문서에 판을 복제하지 않음). 지금 `envs/gen-agent` 에 깔린 판(deepagents 0.7.35 등)은 조율자가 이 판으로 다시 설치함 — 구현은 잠금 파일의 판을 기준으로.
- 필수 의존에 쓰지 않는 SDK(anthropic·google-genai 등)가 딸려 옴 — 도구 코드는 import 하지 않음, 라이선스 일괄 대조는 반입 회차(하네스 조사 §5 ⑦).

### G6.5 skill 파일 자리와 판

> **일부 대체됨(2026-11-14, D2-0470)**: skill 자리는 생성기 묶음 `tools/<도구>/pack/skills/<이름>/`(이름 그대로), 고르는 규칙은 묶음 `compose`, 판 규칙에 묶음 단위 `pack.version_bumped` 가 더해짐([`generation-engine.md`](generation-engine.md) §E4). skill 단위 판 규칙·고치는 절차는 그대로.

- 자리: `tools/<도구>/skills/<이름>/SKILL.md`(Agent Skills 꼴 — YAML 머리 `name`·`description`·`metadata.version`, 본문 = 지시). 도구 `[source].include` 에 `tools/<도구>/skills` 를 넣음 → skill 을 고치면 그 도구의 run_key 가 바뀜(새 산출 — 옛 산출은 낡지 않고 그대로).
- 이름 규칙: `<도구 약어>-<층>-<값>` — 생성: rephrase `rp-base` · `rp-src-{law, admrule, precedent, manual, textbook, kci}` · `rp-style-{explanatory, plain-language, structured-summary}` · `rp-law-quoted-explain`; qagen `qg-base` · `qg-src-{…같은 여섯}` · `qg-form-{span-question, truefalse, mcq4, value-question, list-question}`. **판정**(§G6.2): rephrase `rj-base` · `rj-src-{…여섯}` · `rj-law-verbatim`; qagen `qj-base` · `qj-src-{…여섯}` · `qj-form-{…다섯}`. 고르는 규칙은 도구 계약(rephrase.md §3.1·§3.4, qagen.md §4.2·§5).
- 판: 머리 `metadata.version`(정수, 고칠 때 올림) + 파일 바이트 sha256 — 둘 다 `unit_key.skills[]` 에 듦. `version` 을 안 올리고 본문만 고치면 postcheck 가 아니라 **precheck `skills.version_bumped`**(직전 승인 산출의 같은 이름 skill 과 sha256 이 다른데 version 이 같으면 거부 — 판 번호로 되돌릴 수 있게).
- **고치는 절차**(하네스 조사 §2.4 — 「우리가 처음 정하는 절차」): `opt` 조각만 보고 실패 사례를 보고 항목을 더하거나 고침(통째로 다시 쓰지 않음) → 같은 조각·같은 시드·같은 모델로 판 A·B 짝 비교 → 채택 판정은 `confirm` 으로 한 번. 지표 = C1 통과율·2차 통과율·채택 1건당 토큰·호출 수·다양성·거절률 + 사람 감사 정밀도(①②만 오르고 감사 정밀도가 떨어지면 기각). 회차 상한·채택 기준은 사람 결정 **Q2-163**. 모델이 스스로 skill 을 다시 쓰는 자동 최적화는 쓰지 않음(1회차).

## G7. 정리 · 숫자 표기 · 출력 쪽 오염

### G7.1 정리 규칙 `clean-gen-1`(판 2 — C1 앞, 결정적)

1. **머리·꼬리 상투어**: 응답 첫 줄이 `BOILERPLATE_HEADS_V1`(「다음은 … 다시 쓴 글입니다」 류) · 끝 줄이 `BOILERPLATE_TAILS_V1`(「이상입니다」「위와 같이 … 작성하였습니다」 류)에 맞으면 걷음. 응답 전체를 감싼 따옴표·코드 울타리·굵게 표지 걷음.
2. **덧붙인 설명(생성기 주석) 제거**: 줄 머리(공백 뒤)가 `ANNOTATION_MARKS_V1` — `※` · `참고:` · `[참고]` · `(참고` · `주:` · `주)` · `* 참고` · `Note:` · `(설명:` · `(편집자` · `(생성` · `(원문에` — 인 줄, 그리고 글 안 괄호 묶음 `(※ …)`·`[※ …]` 를 걷되, **그 줄·묶음의 정규화 글이 원문 조각에 있으면 남김**(원문의 ※ 각주·「주:」 표를 지우지 않게). 판 1 의 「정리 규칙」(rephrase.md §3.2)을 넓힌 것.
3. 걷은 것은 단위 장부 `cleanup[{kind ∈ head|tail|annotation|wrapper, sha256, chars}]`(글은 호출 기록의 원응답에 있음), measure `<도구>.cleanup{head, tail, annotation, wrapper}` — 모델별로 주석을 얼마나 붙이는지 비교 재료.
4. 걷은 뒤 비면 `c1.empty_form`. 정리 규칙 판은 C1 검사기 판에 듦(열쇠 밖).

### G7.2 숫자 표기 정규화 `numnorm-1`(판 2 — `factcheck.py`)

**비교용**(C1 `numbers`·`boundary_pairs`·`proviso`·`no_new_entities` 가 씀 — 원문·출력 모두 같은 함수로 값 다중집합을 만듦): ① NFKC 로 전각 숫자·`％`·`～` 를 반각으로 ② 천 단위 쉼표 제거(`1,000` → 1000) ③ 숫자 + 한글 단위 묶음(`1만 2천` → 12000, `3억원` → 300000000원, `1천만원` → 10000000원) ④ 한글·한자 수사는 **닫힌 단위어 앞에서만** 값으로(`삼십일`·`三十日` + {년·개월·월·일·시간·분·명·회·원·조·항·호·세}) — 그 밖의 한글 수사는 숫자로 보지 않음(「일반」「이상」 오인 방지) ⑤ `N분의 M` ↔ `M/N` · `퍼센트`·`프로` ↔ `%` ⑥ 날짜 `2024. 3. 1.` · `2024년 3월 1일` · `2024-03-01` → 같은 날짜 값 ⑦ 구간 `3~5년`·`3년 내지 5년` → {3년, 5년} + 경계어 짝 규칙은 판 1 그대로.
**출력 글 고침**은 ①(전각 → 반각)만 — 표기 차이(1,000 대 1천)는 값이 같으면 통과로 두고 글을 바꾸지 않음(다양성 보존). qagen 의 보기·거짓 진술 값은 판 1 대로 원문 표기에 맞춤(`qakit.normalize_number_format`). 수용 시험 GN-08(일곱 꼴 쌍이 같은 값, 「일반적으로」「이상」 은 숫자 아님; 음성 대조: ④ 를 단위어 없이 적용한 대역 → 「일반」에서 1 이 생겨 원문 대조가 깨져 잡음).

**판 2.1 `numnorm-2`(2026-11-12, 4·6조각 파일럿 뒤 — 사람 결정 「추천대로」)**: 두 모델 모두 표기 차이로만 대량 탈락(① ↔ 「1항」, 글 안 목록 「23.」 ↔ 「제23호」, 「2이상」 ↔ 「두 개 이상」)해 다음을 더함. ⑧ **구조 번호는 값이 아님** — 동그라미 수(NFKC 가 맨 숫자로 바꾸므로 원문 글에서 찾음), `(제)N항·호·목`, 글 안에 붙은 목록 번호(`다.1. 관련`, 소수 `3.1` 은 제외)를 값 비교에서 빼고, **출력에 원문에 없는 구조 번호가 새로 생길 때만** `rp.numbers` 실패(「새 구조 번호」) ⑨ 고유어 수사 + 닫힌 단위어(`한·두·세·네·다섯…열` + {개·명·건·가지·번·곳·군데·차례·사람}) → 값 ⑩ 단위 없는 수와 같은 수의 단위 붙은 값은 짝지어 지움(「2이상」 ↔ 「2개 이상」) ⑫ 줄머리 제목 번호(`### 5.`)와 표 첫 칸 행 번호(`| 1 |`)도 구조 번호(다른 칸의 수는 값) ⑪ ④ 의 한글 수사는 두 글자 이상이면 단위어 앞 한 칸 띄움 허용(「백만 원」; 한 글자 + 띄움은 「이 일」 오인 때문에 보지 않음). 값(기간·금액·횟수·비율)이 바뀌거나 빠지면 전과 같이 실패. 검사기 판 `fc-2`. 수용 시험 `test_numnorm2_structure_numbers_and_native_numerals`(음성 대조: 새 항 번호·바뀐 명 수·소수·횟수는 잡힘).

**판 2.2 자연스러움(2026-11-12, 모델 둘 약 450 출력 파일럿 뒤)**: 사실은 지키는데 한국어가 어색한 출력이 남음 — 한 글 안 「~한다」·「~합니다」 혼용 2.5–6.8% · 한다체 원문을 합니다체로 바꿈 2–11% · 원문에 없는 문장 되풀이 약 3% · 원문에 없는 외국 문자(새 한자·가나) 약 1% · 원문에 없는 영문 낱말 약 3%(정당한 용어가 많아 기록만). 세 겹으로 막음. **(1) C1 `rp.fluency`**(검사기 판 `fc-3`, 다르게쓰기 — config `rephrase.fact_checks` 에 `fluency` 를 넣어 켬, 독자별 기대 어체는 `rephrase.speech_levels{독자: handa|hamnida}`; 있으면 사용자 메시지에 「어체: 한다체(…다.)」·「어체: 합니다체(…니다.)」 줄이 들어가고 열쇠에도 듦): ⓐ 출력의 한자(U+4E00–9FFF)가 원문보다 많거나 원문에 없는 가나(U+3040–30FF) ⓑ 「…」 인용·표 줄·코드를 뺀 문장 중 합니다체(니다·니까·세요·요 + 문장부호)와 한다체(다 + 문장부호, 니다 제외)가 함께 있고 소수 ≥ 2 문장이며 소수 몫 ≥ 0.2 ⓒ 기대 어체가 정해졌고 분류된 문장 ≥ 3 인데 다수가 다른 어체 ⓓ 20자 이상(공백 정규화) 문장이 출력에 ≥ 2번인데 원문에는 < 2번(예외: 원문에 되풀이되는 10자 이상 문장과 글자 2-그램 자카드 ≥ 0.5 로 닮으면 옮긴 반복 — 부칙 「이 규칙은 발령한 날부터 시행한다.」 가 5번 나오는 원문을 표현만 조금 바꿔 옮긴 3건이 처음 규칙의 오탐이었음). 이미 채택된 파일럿 qwen 122건에 돌리면 2건(가나 「これまでの」 삽입, 풀이만 합니다체로 쓴 법령 변종)이 걸림 — 둘 다 진짜 결함. 하나라도 걸리면 탈락(상세에 신호 이름), 분류된 문장 < 2 이고 ⓐ·ⓓ 가 없으면 skip. 새 영문 낱말(3자 이상)은 measure 기록 전용. measure `rephrase.fluency{n, n_level, foreign_script, mixed_level, wrong_level, repeated, new_latin_words}`(마지막 시도 글 기준, 검사를 꺼도 잼). qagen 은 ⓐ 만 기존 `qg.language_purity` 에 합침(문항 한 줄이라 어체·반복은 안 봄). **(2) C2 이유 코드 `unnatural_korean`**(비문·어색한 어순·번역투·어체 혼용·되풀이·끼어든 외국 낱말) — 두 도구 판정 skill(rj-base·qj-base 판 3)이 「학습에 해로울 만큼 부자연스러우면 fail, 문체 취향만으로는 아님」으로 쓰고 `RJ_REASONS_V1`·`QJ_REASONS_V1` 에 더함. **(3) 말뭉치 단위 퍼플렉서티 비교(계획 — 이번 회차 구현 안 함, 기록 전용)**: 생성 산출과 원문 조각을 같은 국어 기준 모델(로컬)로 재어 분포를 비교(산출이 원문보다 뚜렷이 높으면 어색함의 단서). GPU 가 비면 별도 CLI 명령으로 — 탈락 규칙이 아니라 비교표의 열. 문턱(위 숫자)은 계약 상수이며 파일럿 분포로 다음 판 조정.

**판 2.3 다르게쓰기 성공률 최적화(2026-11-12, 370조각 Qwen 파일럿 뒤 — 사실 보존 기준은 낮추지 않고 오탐·지시·피드백만 고침)**: 생성 대상 332 단위 중 122(36.7%) 채택, 재시도 회복 51/223(23%). 1차 탈락 주범은 숫자(표 값이 빠지거나 문장으로 풀림)·양태·새 개체. 검사기 판 `fc-5`·프롬프트 판 `rp-3`·skill 판 올림으로 일곱 가지를 함. **(1) 검사 오탐 고침**: ⓐ 금지 표지 「하여서는·해서는」 는 뒤에 부정(아니·안·못·결코·절대)이 이어질 때만 — 「~에 대해서는」「~에 한해서는」 은 주제 표지 ⓑ 간주는 「(것)으로 본다·봄」 과 「간주」·「추정」 한 갈래(서로 바꿔도 변화 아님; 「것으로 보아」 는 근거 표지가 대부분이라 뺌, 「~로 봄이 상당하다」 판단 문형도 뺌) ⓒ 사람 이름 꼴은 흔한 성(복성 포함)으로 시작하는 2~4 음절 낱말이 **직함(씨·경위·경사·경장·순경·경감·경정·총경·변호사·검사·판사) 바로 앞**이거나 **피고인·원고·피해자·피의자·고소인 + 공백 바로 뒤**(3 음절, 복성이면 4)일 때만, 성 뒤 글자가 모두 흔한 이름 글자이고 조사·용언 어미로 끝나지 않으며 일반어 목록(공무원·경우·경찰관·신고 …)에 없을 것 — 외자 이름(2 음절)은 「씨」 앞에서만. **(2) 문체별 길이 구간** `LENGTH_RATIO_BY_STYLE`: 구조 요약만 하한 0.35(나머지 0.5, 상한 2.0), 표를 검사기 지문(`checks_digest`)에 넣음. **(3) 표 위주 조각 건너뜀**: 마크다운 표 줄(`|` 로 시작, 줄바꿈 포함)이 글자의 50% 를 넘으면 생성 전에 `skipped(table_heavy)`(상수 `TABLE_HEAVY_SHARE`, 학습은 원문을 되풀이) — 손실 장부 `dropped.skipped_table_heavy`. **(4) 쉬운 말 피드백**: 되돌림 피드백과 `check_draft` 결과가 검사 id 대신 위치가 있는 한국어 문장 — 숫자(원문의 「…앞뒤 12자…」에 있는 값 X 가 초안에 없음 / 초안에 원문에 없는 값), 수치+경계어 짝, 양태(어느 갈래가 사라졌거나 생겼는지와 앞뒤 글), 단서, 새 조문·법령·이름, 법령 인용(글자가 다른 인용과 가장 가까운 원문 문장), 길이(현재 비율과 목표 범위·글자 수), 자연스러움(섞인 어체 문장·되풀이 문장). 검사마다 번갈아 가며 ≤ 8 줄 · ≤ 1,500 자. 재시도 피드백에는 지난 초안(`<지난초안>`)을 넣고 「아래 지난 초안에서 지적된 곳만 고쳐 다시 내십시오(나머지는 그대로)」(형식 탈락 — 잘림·거절·빈 양식·구조 출력 실패 — 은 초안 없이 「처음부터 다시」). **(5) 보존 목록**: 원문에서 결정적으로(수치+경계어 짝·값·조문 번호 합쳐 ≤ 30 개·중복 없음·표 안 값 제외 / 양태 갈래·단서·부정 수·표 줄 수) 뽑아 사용자 메시지의 `<보존 목록>` 으로 줌(`preservation_checklist`, 열쇠에 경계어 목록이 듦). **(6) skill 정리**: rp-base 판 4(복사 권유 문장 삭제 — 값·경계어·양태·표·인용은 「바꾸는 대상이 아니라 그대로 옮기는 대상」, 길이 0.5~2배·구조 요약 0.35~2배, 풀이에서 새 양태 표현 금지, 「할 수 있다」 를 명사형으로 줄이지 말 것, 보존 목록·지난 초안 사용법) · 문체 셋과 원천 여섯 판 2(문체마다 꾸민 예시 하나, 시험이 예시를 C1 로 돌려 통과를 확인) · 법령 인용+풀이 판 3(풀이에 새 수·조문 금지, 표 통째로 옮김). **오프라인 재생**(저장된 Qwen 1차 시도 332 글을 옛 `fc-4` 와 새 `fc-5` 로 다시 검사, 생성 새로 안 함): 전부 통과 120 → 125(자연스러움 포함 113 → 117), 새 개체 탈락 29 → 13, 길이 26 → 24, 양태는 해소 12·새로 걸림 12(옛 오탐이 원문·출력 양쪽에서 서로 상쇄하던 것이 풀려 진짜 차이가 드러난 것 — 순효과 0), 숫자 148 은 그대로(주범 — 아래 (3)·(5)·skill 의 새 생성 시험으로만 잴 수 있음), 표 위주 41 단위(12%, 1차 탈락 32·최종 채택 5)가 건너뛰어짐. 새 생성이 필요한 효과(피드백·보존 목록·skill·표 건너뜀의 분모 효과)는 다음 파일럿에서 잼. 수용 시험 `tools/rephrase/tests/test_success_pure.py`·`test_success_gen.py`(음성 대조: 옛 정규식·거름 끈 대역이 오탐을 냄).

**판 2.4 판정 호출 절감·갈래별 문체·판정 감도 갈래(2026-11-12, 370조각 Qwen 파일럿 뒤)**: 판정 칸이 판정 하나에 평균 약 4호출(`get_c1_results` 160 = 판정마다 꼭 한 번 · `verify_quote` 464 = 판정당 약 3 · 최종 답 160)이었고, 통과율은 갈래별로 판례 48%·법령 43%·행정규칙 41%·교재 40%·논문 28%·매뉴얼 25%, 문체별로 풀이 41·쉬운 말 39·설명 33·구조 요약 32% 였음. 사실 보존 기준은 낮추지 않고 세 가지를 함. **(1) 판정 호출 절감(rephrase, 프롬프트 판 `rj-3`·skill `rj-base` 판 4, 목표 판정당 약 2호출 = 인용 확인 한 번 + 최종 답)**: ⓐ 기계 1차 검사 결과를 도구가 아니라 판정 **사용자 메시지**의 `<기계 검사>` 칸에 쉬운 한국어로 넣음(통과·해당 없음·탈락·기록만 — 검사 id 대신 「숫자」「의무·허용·금지·간주」 같은 이름, 700자 상한, 망침 표본처럼 1차 결과가 없으면 「결과가 없습니다」) — `get_c1_results` 도구는 rephrase 에서 없앰(qagen 은 그대로) ⓑ `verify_quote` 가 `quotes: [..]` 를 받아 인용마다 `{found, start, end}` 를 한 호출로 돌려줌(한 번에 8개까지, `quote` 하나로 불러도 풀어 줌). **최종 재대조(`check_judge` — 못 찾은 인용이 하나라도 있으면 탈락)는 그대로** 같은 `verify_quote` 함수. 판정 호출 상한 `judge_max_model_calls` 의 뜻은 그대로(상한은 도구 호출이 모자라게 줄지 않고 넉넉해짐). 공용 구현 = `gencore.verify_quotes_tool`·`c1_summary_text`(qagen 이 쓰려면 판정 프롬프트에 칸을 넣고 `judge_tools` 의 두 도구를 바꾸면 됨 — 공용 사본 바이트 동일은 유지). **(2) 갈래별 문체 배정**: 매뉴얼·논문은 구조 요약이 항목 줄이기에서 사실을 잃기 쉬워(구조 요약 32%, 갈래 25·28%) 파라미터 `styles_by_stratum{갈래: [문체…]}`(기본 null = 모든 갈래가 `styles`)로 갈래마다 허용 문체를 따로 정함 — 법령·행정규칙은 `quoted_explain` 고정이라 키로 못 씀, 구현 안 된 문체는 시작 전 거부. 배정은 그대로 `sha256("assign:…")` 순이라 표가 없는 갈래·표가 null 인 run 의 배정은 바뀌지 않음. skill `rp-src-manual`·`rp-src-kci` 판 3: 목록·단계 번호(새 번호 금지)·각주 표지(「판례38)」는 붙은 자리 그대로)·문헌·쪽수·날짜 표기·통계 수치 전부·표 줄·논문의 길이 0.8~1.3배·새 법령 이름 금지를 구체적으로 적음. **(3) 판정 감도 갈래**: 망침 표본이 숫자 하나 바꾸기뿐이라 감도(Qwen 0.73·Solar 0.56)가 숫자에만 편향됐음 — 코드가 후보에서 사실 하나를 결정적으로 바꾸는 갈래를 다섯으로 넓힘: `number`(숫자 +1) · `boundary`(수치 뒤 이상↔초과·이하↔미만) · `modality`(「서는 아니 된다→도 된다」 금지 제거 → 「하여야 한다→할 수 있다」 → 「할 수 있다→하여야 한다」) · `negation`(「하지 아니한다→한다」, 없으면 「한다→하지 아니한다」) · `proviso`(「다만 …」 한 문장 삭제). 후보에서 바꿀 자리가 없는 갈래는 건너뛰고, 후보마다 **바꿀 수 있는 갈래 중 지금까지 가장 적게 쓴 것**을 골라(같으면 위 순서) 희귀 갈래가 숫자에 묻히지 않게 하며, 모든 갈래가 판정을 통과한 후보를 어떻게 잡는지 갈래별로 봄 — measure `rephrase.judge_probe` 의 `by_kind`(갈래별 만든 수)·`caught_by_kind`(갈래별 잡은 수). 각 망침은 같은 갈래의 결정적 검사(`rp.numbers`·`rp.boundary_pairs`·`rp.modality`·`rp.polarity`·`rp.proviso`)가 잡는 진짜 변경임을 시험으로 고정(판정 감도 표본은 C1 을 거치지 않으므로 판정만 잼).

### G7.3 출력 쪽 오염 대조 · 「생성 산출 ∩ 평가 보존 단위 = 0」(판 1 그대로)

입력 쪽(학습 쪽 보기 + registry 재대조 → `skipped(held_out)`) · 출력 쪽 「같음」 → C1 탈락 `c1.eval_match`(차단목록 파생 층 열쇠) · 「닮음」 → 표지 `eval_similar`(평가 대조 색인 `ngram_index` — pbench 안건, 없으면 measure `null`, 문턱 Q2-157) · 게이트 `<도구>.held_out_overlap_total = 0`(structural, blocking, frozen — 파일럿에도). postcheck `gen.no_held_out` 이 산출물에서 처음부터 다시 셈.

## G8. 감사와 검사기 보정 — 파일럿 갈래 비교의 주 지표(판 2 보완)

판 1 의 흐름(시트 → 사람 판정 → 감사 판정식 2단계 → PASS 면 대량)·표본 틀(Q2-154)·감도 두 묶음·2단계 판정식(D2-0437 ②)은 그대로. 판 2 에서 바뀌는 것:

- **감사는 모델 갈래마다 한 벌**(D2-0442 ③ⓑ — 2차 판정기가 갈래마다 다르므로 판정기의 감도·헛경보도 갈래마다 잼). 시트 명령은 each_model 로 갈래마다 run.
- **표본 틀의 「검사 전 생성분」 = 단위 장부의 모든 최종 시도**(`generated` + `check_failed{c1, c2}`) — 사람 판정으로 ① 감사 오류율(학습에 들어갈 것 = `generated` 의 오류) ② C1 헛경보 ③ **C2 정밀도·재현율**(2차가 통과시킨 것 중 맞는 몫, 사람이 「틀림」으로 본 것 중 2차가 버린 몫) ④ 실제 오류 묶음을 함께 셈.
- **파일럿 비교표의 열**(하네스 조사 §0 1-2·D2-0442 ③ⓒ): 주 = `c1_pass_first`(첫 시도 C1 통과율)·`accept_rate` 와 **사람 감사 정확도**(같은 기준) / 보조 = `c2_pass`(자기 판정 통과율)·`judge_probe.sensitivity` · 비용 = 토큰/초·채택 1건당 토큰·지연. 「2차 통과율」과 「사람 감사 오류율」을 나란히 둠.
- **이번 구현 회차(파일럿 세로 한 줄)는 시트를 파일로 내보내기까지만**(§G15) — 들여오기(`pmodel label import`, S-G2)·`audit` 명령·판정식 게이트는 다음 회차.

## G9. 타입 추가안(types.toml — 확정 문안, 이 회차에 쓰지 않음)

### G9.1 `source_chunks`(새)

```toml
[types.source_chunks]
status = "v1-draft"   # 생산자 chunk split·sample 계약 판 1(docs/design/generation-common.md §G2)
is_a = "text_jsonl"
provenance_class = "derived"
summary = "정제 문서의 학습 쪽 보기를 조각으로 — 레코드 하나 = 조각 하나(id = 조각 id). 다르게쓰기·문답 생성·혼합이 잇는 열쇠. sample 산출은 파일럿 층화 표본"
files = ["documents/shard_{idx:06d}.jsonl.zst", "chunks.json"]
record = "text_jsonl + metadata{chunk{rule, rule_digest, doc_id, n, start, end, sha256, chars, boundary, short, pilot?{stratum, split}}, source_doc_id}"
# id = "<doc_id>#k<rule_digest>-<n:05d>". start·end = 그 문서 학습 쪽 보기 글의 코드포인트 반열린 구간. sha256 = 조각 글(NFC) 해시.
# pilot = sample 산출에만(split ∈ opt|confirm). chunks.json = {command, rule, rule_digest, settings{…}, view{prepview_rules, marks_content_id}, inputs[{role, content_id}], counts{…}, sample?{strata, seed, per_stratum}}
checks = ["chunk.fields"]          # metadata.chunk 의 키·boundary 닫힌 값·id 가 doc_id·rule_digest·n 과 맞음·pilot 은 chunks.json.command = sample 일 때만
requires = ["chunk.lineage"]       # 소비자(rephrase·qagen·mix): source_doc_id 가 조상 clean 의 문서이고 exclude_reason null, (split 산출) 문서마다 n 이 1 부터 빈칸 없음
```

### G9.2 `synthetic_text_jsonl`(자리표시 → 채움 — rephrase 의 조각 산출)

```toml
[types.synthetic_text_jsonl]
status = "v1-draft"   # 생산자 rephrase generate 계약 판 2
is_a = "text_jsonl"
provenance_class = "synthetic"
summary = "다르게쓰기 글 — 레코드 하나 = 조각 하나의 변종 하나(채택분만). 모든 레코드에 원천 조각 id·생성 모델·쓰임(pilot_only|train)"
files = ["documents/shard_{idx:06d}.jsonl.zst"]
record = "text_jsonl + metadata{origin_method = llm_permitted, origin_model, doc_role = corpus, gen{unit_id, unit_key, source_doc_id, chunk_sha256, variant, style, audience, use, attempt, generator{name, family, repo, revision, revision_verified, served_model}, engine{name, version}, harness{kind, version}, skills[{name, version, sha256}], tools[{name, schema_sha256}], prompt{id, sha256}, sampling, checks{<검사 id>: pass|skip}, judge{verdict, reasons[], quotes_ok, calls}, cleanup[], flags[], eval_refs[]}}"
# id = "<unit_id>~r<variant:02d>". use = pilot_only(scope pilot 산출 전부) | train(scope all). attempt ∈ {0, 1}.
checks = ["gen.fields"]            # metadata.gen 의 키가 모두 있고 checks 값 ∈ {pass, skip}, use 닫힌 값, flags ⊆ {eval_similar, diversity_high}
requires = ["gen.unit_lineage",    # 소비자(mix): gen.unit_id 가 조상 source_chunks 의 레코드이고 chunk_sha256 이 같음
            "gen.no_held_out",     # 소비자(mix): §G7.3 게이트와 같은 셈이 0
            "gen.single_model"]    # 소비자(mix·감사): 한 산출물 안 generator 가 하나(D2-0442)
```

### G9.3 `synthetic_jsonl`(자리표시 → 채움 — qagen 의 문항 산출, is_a training_jsonl 그대로)

`training_jsonl` 의 꼴(messages·meta.qa)을 이어받고 meta 에 `gen{…}`(위와 같은 칸 − variant·style·audience + `form`·`slot_rule`·`answer{span, start, end, sentence, sentence_start, sentence_end}`·`options?`·`truth?`·`roundtrip{answer, match}`·`bm25{rank, k}`)를 더함 — 정의는 qagen.md §3. requires 에 `gen.unit_lineage`·`gen.no_held_out`·`gen.single_model` 을 더하고 상속 requires(`split.no_registered_units`·`record.lineage`)는 그대로.

### G9.4 `generation_units`(새 — 단위 장부 + 호출 기록)

```toml
[types.generation_units]
status = "v1-draft"   # 생산자 rephrase·qagen generate 계약 판 2
provenance_class = "synthetic"
summary = "생성 단위 장부 — 입력 조각(qagen 은 문항 자리도) 전부의 상태·이유·시도, 그리고 모든 모델 호출의 요청·원응답(캐시·재사용·감사 재료). 조각 산출의 소비자는 읽지 않음"
files = ["units.json", "units/shard_{idx:06d}.jsonl.zst", "calls/shard_{idx:06d}.jsonl.zst"]
record = "units: {id, kind, unit_id, status, stage?, reasons[], attempts[{attempt, unit_key, call_keys[], c1{<검사 id>: pass|fail|skip}, cleanup[]}], c2?{verdict, reasons[], quotes[{claim, quote, found}], quotes_ok, call_keys[], judge_skills[]}, piece_ids[], split?} · calls: §G4.3 호출 기록 줄"
# kind = unit(조각) | slot(qagen 문항 자리). status = generated | check_failed | gen_failed | skipped. stage = c1 | c2(check_failed 일 때).
# units.json = {tool, contract_version, scope, use, model{name, family, served_model, license, license_allowed}, endpoint{served_model, max_model_len, server_version, models_sha256, json_schema, tool_calls}, harness, skills[], prompt_ids[], checker_version, inputs[{role, content_id}], counts{<status>: n}}
checks = ["units.fields", "units.header", "units.order_by_id", "calls.fields", "calls.keys_resolve"]   # calls.keys_resolve: units 의 call_keys 가 모두 calls 에 있음
requires = ["units.covers_input",  # 소비자(sheet·reuse): 입력 source_chunks 의 조각마다 kind = unit 줄이 정확히 하나
            "gen.no_secrets"]      # 소비자(누구든): 인증 값·끝점 주소가 없음
```

### G9.5 `audit_sheet` · `audit_judgments` · `gen_audit`(판 1 그대로 — `audit_sheet` 만 이번 회차에 씀)

- `audit_sheet`: `sheet.json{stage, seed, frame, model, counts{accepted, rejected_c1, rejected_c2, corrupted}}` + `rows/`(사람에게 보이는 칸만 — 원문 조각, 생성 글 또는 문항) + `key/`(망침 여부·C1·C2 결과 — 시트 화면에 내지 않음) + **`form/judgments.tsv`**(줄마다 `row_id` · 빈 `verdict`·`error_kind`·`reviewer` 칸 — 사람이 채울 양식). 원문이 평가 보존 단위가 아니므로 봉인 글이 들어가지 않음.
- `audit_judgments`·`gen_audit`: 판 1 문안 그대로(다음 회차 — S-G2).
- 〔2026-11-14 대체 표시 — 생성 엔진 설계 판 4 §E9.10 (가)〕 **`gen_audit` 의 뜻이 바뀜(제안)**: 판 1 의 「감사 결과 요약(`audit.json{stage, n_accepted, errors, verdict, sensitivity…, setup}`)」은 구현·등록된 적이 없고, 이 이름은 **개발 묶음**(고정한 생성 글·출처 조각·감사자별 라벨·층·원본 계보 — 도구 명령 `audit_import`)의 타입으로 쓴다. 판 1 뜻(대량 생성 정답 감사 결과 — precheck `audit.same_setup` 이 읽는 `setup`)은 그 회차에서 다른 이름(가칭 `gen_audit_result`)으로 다시 짓는다. `audit_sheet`·`audit_judgments`·반입 길 S-G2 는 앞으로의 새 감사 길로 그대로.

## G10. gates.toml 초안(배선 회차가 옮김 — 옛 `synth.*` 넷은 그때 지움)

| 게이트(초안 이름) | stage · role | measure | 판정 | 성격 | 이번 회차 |
|---|---|---|---|---|---|
| `<도구>.held_out_overlap` | `<도구>_pilot`·`<도구>` · pieces/items | `<도구>.held_out_overlap_total` | = 0(structural, frozen, basis D2-0214 ①·D2-0437 ④) | blocking | **넣음**(파일럿 산출이 이 게이트 통과로 자동 승격 → 시트가 `@gate_passed` 로 읽음) |
| `<도구>.single_model` | 같음 | `<도구>.models_used` | = 1(structural, basis D2-0442) | blocking | **넣음** |
| `<도구>.calibration_sensitivity`·`.calibration_false_alarm`·`.audit_pass` | `<도구>_audit` · audit | 판 1 그대로 | 판 1 그대로 | blocking | 다음 회차 |
| `<도구>.loss_alert` | `<도구>` 대량 | `<도구>.status_pct{…}` | ≤ Q2-153 | advisory | 다음 회차 |

판 1 의 `rephrase.fact_check`(파일럿 blocking)는 **뺌** — 파일럿은 측정이 목적이고(통과율이 낮아도 시트·비교가 필요), 「사실 보존 실패율 2% 초과 시 대량 생성 금지」(`synth.fact_check_fail_max_pct`)는 대량 생성 precheck `pilot.fact_check_within`(고른 모델의 파일럿 measure 를 읽음)로 옮김.

## G11. 실행 장소와 spine 안건(판 2)

- 도구는 **이 기계**에서 돌고 생성만 끝점에 요청(D2-0441 ②). `compute.external_gpu` 는 쓰지 않음(enabled false 그대로) — 판 1 의 「원격 ssh」 문안 폐기.
- spine 안건(적기만 — 이 회차에 spine 계약을 고치지 않음):
  - ~~S-G1 공유 마운트 없는 원격 보내기·받기~~ — **닫힘**(D2-0441 ② 로 ssh 원격 실행이 필요 없어짐).
  - **S-G2** 사람 판정 파일 반입 `pmodel label import` — 그대로(다음 회차의 전제, 이번 파일럿은 내보내기까지).
  - **S-G3** 실행 중 몫 알림 — 그대로(대량 생성 전).
  - **S-G4** 도구가 주는 「다음 할 일」 — 그대로.
  - ~~S-G5 같은 타입 입력 여럿을 한 역할로~~ — **닫힘**: 이미 있음(`spec.ConsumeDecl.many`, prep cross 의 `cleans` 선례). 시트는 `many = true` 역할로 받음.
  - **S-G6(새) 끝점 표와 인증 파일**: `pmodel.toml` 이 최상위 `endpoints`(표 — 키 §G5.2)와 `env_file` 을 받게(지금 `config.OTHER_KEYS = {recipe, hosts, images}` 라 모르는 키로 거부됨). 펼친 run 의 모델 이름과 같은 끝점 표를 env `PMODEL_ENDPOINT`(JSON — url·key_env·model·max_len·max_concurrency·timeout_s, **키 값 없음**)로 넘기고 `env_file` 에서 그 `key_env` 변수 하나만 넣음. env 는 run_key·params 밖(spine.md 규칙 그대로) — 기계를 옮겨도 열쇠 불변. 끝점 표가 없으면 도구 precheck `endpoint.declared` 가 거부(spine 은 모름 — 분야 중립).
  - **S-G7(새) each_model 의 쓰임 `generator`**: `eachmodel.USES` 에 `generator` 를 더함(지금 candidate·baseline·primary). 생성 run 의 `model.use = generator` — 다른 쓰임과 같은 이름이 한 단계에 겹치지 않음(생성 단계는 생성 목록만 펼침).
- 이 두 새 안건(S-G6·S-G7)이 **파일럿 세로 한 줄의 spine 전제**입니다(§G15.6).

## G12. 운영자 명령 순서표 — 판 2(전체 줄. 이번 회차 범위는 §G15)

| # | 명령 | 하는 일 | 사람 몫 | 이번 회차 |
|---|---|---|---|---|
| 0 | (사람) 기계 값·설정 값 | `pmodel.toml` 끝점 표·`env_file`·이미지 / config.local `synth.generation.gen_models`·Q2-161·162 값 | 값 적기 | ○ |
| 1 | `pmodel run chunk` | 원천마다 조각(`split`) | 승인(`pmodel decide`) | ○ |
| 2 | `pmodel run chunk_pilot` | 층화 표본(`sample`) | 승인 | ○ |
| 3 | `pmodel run rephrase_pilot` · `pmodel run qagen_pilot` | 모델 갈래마다 run(each_model) — 상태 기계 전부(생성·C1·재시도·C2·망침 표본·오염 대조) | — | ○ |
| 4 | `pmodel run rephrase_pilot_sheet` · `qagen_pilot_sheet` | 갈래마다 감사 시트 + 양식 파일 내보내기 | 시트 읽기·양식 채우기 | ○(내보내기까지) |
| 4′ | `pmodel run gen_pilot_compare` | 두 도구 × 두 모델 갈래의 **파일럿 비교표 한 벌**(§G15.7) | 표 읽기 | ○(사람 감사 칸은 비움) |
| 5 | `pmodel label import …` → `pmodel run <도구>_audit` | 판정 반입·감사 판정식 | — | 다음 회차 |
| 6 | (사람) 대량 생성 모델 고르기 | config `synth.generation.bulk_model`(Q2-155·161) | 값 | 다음 회차 |
| 7 | `pmodel run <도구>` · `<도구>_retry` | 대량 생성(`scope = all`, `use = train`) · 전송 실패분 이어 하기 | — | 다음 회차 |
| 8 | `pmodel run mix …`(다음 판) | 조각마다 원문 → 다르게쓰기 → QA | — | 다음 회차 |

끊기면 같은 명령을 다시(§G4.4). 실행 안의 재요청·재시도는 도구가 스스로 함 — 에이전트·수작업 스크립트 없음.

## G13. 영향받는 선언·도구(구현·배선 회차에 통지)

types.toml(§G9·§G15.7 — `source_chunks`·`generation_units`·`audit_sheet`·`gen_compare` 새, `synthetic_text_jsonl`·`synthetic_jsonl` 채움; `audit_judgments`·`gen_audit` 은 다음 회차) · gates.toml(§G10 이번 둘) · config(§G15.5 제안 — 실키로 옮길 때 `test_p1_close_te.py` 선언 집합 갱신, cf1 시험 — test-engineer) · recipe.yaml(§G15.3) · `pmodel.toml.example`(§G5.2) · `containers/gen-agent/`(잠금 파일 — 조율자) · spine(S-G6·S-G7) · mix(다음 판 — `gen.use = pilot_only` 거부) · derive(다음 판 `qakit`) · pbench(`ngram_index`) · `scripts/ci/check_structure.py`(새 도구 디렉터리 셋).

## G14. 수용 시험 공통(GN — 두 도구 같은 꼴, 판 2)

| # | 시험 | 음성 대조 |
|---|---|---|
| GN-01 | 열쇠에 검사기 판이 들지 않음 — 검사 기준만 바꾼 재실행에서 attempt 0 호출 `sent = 0`(재시도 피드백이 바뀐 단위만 새로) | 검사기 판을 `call_key` 에 넣은 대역 → sent > 0 으로 잡힘 |
| GN-02 | 재개 — 샤드 중간에 죽인 뒤 같은 명령 → 끝난 샤드·끝난 호출 재요청 0 | — |
| GN-03 | 레코드마다 생성 모델·하네스·skill 판·프롬프트 판·`unit_key` | — |
| GN-04 | `reuse` 가 모든 호출을 덮으면(fake 엔진을 끈 채) 같은 content_id — 에이전트 궤적이 캐시 재생으로 같음 | 메시지 id 난수를 `call_key` 에 남긴 대역 → 캐시 적중 0 으로 잡힘 |
| GN-05 | `ngram_index` 없음 → `eval.index = null`(0 아님) | — |
| GN-06 | 상태 기계: C1 탈락 → 재시도 정확히 1회 → 다시 탈락이면 `check_failed{c1}`; C2 탈락은 재시도 없음; 재시도 통과분도 C2 를 거침; 전송 오류는 같은 `call_key` 로 재요청되고 attempt 가 늘지 않음 | C2 탈락에도 재시도하는 대역 · 재시도분이 C2 를 건너뛰는 대역 → 호출 기록의 cell 차례로 잡힘 |
| GN-07 | 끝점 밖 연결 0(소켓 감시) · LangSmith env 없음 · 산출 전체에 인증 값·주소 없음(`gen.no_secrets`) | 키를 호출 기록 머리에 남긴 대역 → postcheck 실패 |
| GN-08 | `numnorm-1` 일곱 꼴(§G7.2) | §G7.2 |
| GN-09 | 정리 `clean-gen-1`: 원문에 없는 `※` 줄은 걷고 원문에 있는 `※` 줄은 남김 | 원문 대조 없이 모두 걷는 대역 → 원문 ※ 각주가 사라져 사실 보존 검사에서 잡힘 |
| GN-10 | 단일 모델: 한 run 의 호출 기록 모델이 하나, 다른 모델의 `reuse` 는 precheck 거부 | 판정만 다른 모델로 보내는 대역 → `gen.single_model` 실패 |
| GN-11 | 생각 샘: `reasoning_content` 가 찬 fake 응답 → `c1.think_leak` → 재시도 | — |
| GN-12 | 판정 근거 인용: 원문에 없는 인용 → `c2.quote_missing` 탈락 / 망침 표본은 산출에 없음 | 인용 대조를 끈 대역 → 망친 인용이 통과해 잡힘 |
| GN-13 | `use`: scope pilot 산출은 모두 `pilot_only`(허용 목록 밖 라이선스 모델도 파일럿은 돎), 허용 목록 밖 라이선스 모델로 scope all → `generator_license_denied` | 파일럿에서도 라이선스로 막는 대역 → Solar 갈래 fixture 가 돌지 못해 잡힘 |
| GN-14 | 판정 에이전트: 판정 호출의 메시지에 생성 대화·생성 skill·생성 도구 기록이 없음(작성자 가림) · 판정 도구에 글을 고치는 도구 없음 · 판정 호출 상한 초과 → `c2.judge_incomplete` 탈락 · pass 판정이어도 인용 하나가 원문에 없으면 `c2.quote_missing` | 생성 대화를 이어 판정하는 대역 → 판정 요청에 생성 시스템 프롬프트 sha 가 보여 잡힘 |
| GN-15 | `compare`: 갈래끼리 skill 판이 다르면 `compare_setup_mismatch` · 표의 수치를 장부에서 다시 셈(`compare.recompute`) · 사람 감사 칸은 입력 없으면 null | 장부 measure 를 그대로 옮기는 대역 → 장부 한 줄을 바꾼 fixture 에서 재계산과 갈려 잡힘 |

## G15. 파일럿 세로 한 줄 — 구현 1회차의 범위(판 2 새)

**목표**: 두 생성 도구가 두 모델 갈래에서 끝까지(조각 → 표본 → 상태 기계 → 산출·장부·호출 기록 → 비교 measure → 감사 시트 내보내기) 돌고, 사람이 비교표와 시트를 받는 것. 대량 생성의 문은 열지 않음.

### G15.1 범위

| 넣음 | 빼는 것(다음 회차 이후) |
|---|---|
| `chunk split`·`chunk sample` · `rephrase generate --scope pilot` · `qagen generate --scope pilot`(두 모델 갈래 **병렬**) · `rephrase sheet`·`qagen sheet`(1단계, 내보내기) · **`compare`(파일럿 비교표 — §G15.7)** · 게이트 둘(§G10) · 하네스(생성 에이전트 + 판정 에이전트 + 왕복 단일 호출 + 망침 표본) · 호출 장부·캐시·기록 · `fake` 엔진 시험 전부 | **대량 생성**(`scope = all`)·`_retry` 단계 · **`pmodel label import`**(S-G2)·`audit`·`sheet2`·`audit2`·감사 게이트·`pilot.fact_check_within` · **mix 잇기**(다음 판) · **pbench `ngram_index`**(「닮음」 대조는 `null`) · derive `qakit` 사본 · skill 최적화 2회차 이후·대조 꼴 `single_call` 갈래(코드 길은 두되 레시피 run 은 다음 회차 — 추천 2회차) · KCI 대량 범위(Q2-160) · 실행 중 몫 알림(S-G3) · 판정 결과의 자동 다음 단계 안내(S-G4) |

### G15.2 표본 크기와 근거(설계 범위 — config 제안 값)

- **층 = 원천 갈래 여섯**: `law`(law) · `admrule`(admrul, admrul_hwp_md) · `precedent`(precedent) · `manual`(police_manual_md) · `textbook`(police_textbook_md, police_investigation_textbook_md) · `kci`(kci_md). 법령·행정규칙은 소관 필드가 `[경찰청, 해양경찰청]` 인 문서만(§G2.3 ②).
- **층마다 64 조각 → 384 조각**(opt/confirm 반반 — `confirm_share 0.5`). 두 도구 × 두 모델이 **같은 384 조각**을 봄.
- 근거(㉠ 내가 셈 — 이항 근사 95% 구간, p = 0.5 최악): ① 갈래 전체 통과율 구간 ±5.0%p(n = 384) — 두 모델 갈래 차이 10%p 를 가를 수 있는 크기 ② 층별 ±12%p(n = 64) — 한 원천에서 크게 무너지는지 보기에 충분 ③ 1단계 감사 200 건(D2-0437 ②)이 한 갈래에서 나오려면 채택률 ≥ 52% 필요(rephrase 변종 1 기준) — 모자라면 시트가 있는 만큼 내고 `short_of_frame` 을 measure 로 알림, qagen 은 조각당 자리 ≤ 3 이라 문항 자리 ≤ 1,152 로 충분 ④ 비용 어림(가정을 밝힌 어림 — 실측은 파일럿): 조각 ≈ 2,000자, 생성 칸 호출 ≤ 3 × (입력 ≈ 3~5천 토큰) + 판정 1 + 재시도 몫 → 단위당 입력 ≈ 1~2만 토큰, 384 × 2 도구 × 2 모델 ≈ 1.5~3천만 입력 토큰. 판 1 의 `chunks_per_source: 1000`(원천마다, 6천 조각)은 2주 안 한 회차로 무겁고 짝 비교에 필요 이상 — 대체.
- 늘릴 때: 사람 감사 정확도 비교가 구간이 넓어 결론이 안 나면(감사는 갈래당 200) 다음 회차에 층마다 128 로(설계 범위 — 조율자).

### G15.3 레시피 단계 초안(recipe.yaml 에 넣을 텍스트 — 조율자가 넣음)

```yaml
  # ══ 단계 4 — 생성 도구 파일럿 세로 한 줄(생성 공통 §G15, 사람 결정 D2-0441·D2-0442) ══
  # 조각(원천마다) → 층화 표본 하나 → 모델 갈래마다 다르게쓰기·문답 파일럿(끝점 — compute.network_stages) → 갈래마다 감사 시트 내보내기.
  # 파일럿 산출은 모두 gen.use = pilot_only — 학습·mix 로 넘어가지 않음(허용 목록 밖 라이선스 모델 갈래 포함, Q2-161).
  chunk:
    tool: chunk
    command: split
    runs:                                   # 원천마다 하나 — 여덟(id = 정제 run 이름)
      - id: law
        enabled_by: sources.use.law
        consumes:
          clean: "art://prep/law-clean@approved"
          marks: "art://prep/clean-marks@approved"
        params_from_config:
          min_chars: synth.rephrase.min_chars
          max_chars: chunk.max_chars
        outputs:
          out: law-chunks
      # precedent · admrul · admrul_hwp_md · police_manual_md · police_textbook_md · police_investigation_textbook_md · kci_md — 같은 꼴
      #   (enabled_by = 그 원천의 sources.use 키, clean = art://prep/<정제 산출 이름>@approved, out = <원천>-chunks)

  chunk_pilot:
    tool: chunk
    command: sample
    runs:
      - id: pilot
        consumes:
          chunks:
            - "art://chunk/law-chunks@approved"
            - "art://chunk/precedent-chunks@approved"
            - "art://chunk/admrul-chunks@approved"
            - "art://chunk/admrul-hwp-md-chunks@approved"
            - "art://chunk/police-manual-md-chunks@approved"
            - "art://chunk/police-textbook-md-chunks@approved"
            - "art://chunk/police-investigation-textbook-md-chunks@approved"
            - "art://chunk/kci-md-chunks@approved"
        params_from_config:
          strata: synth.generation.pilot.strata
          police_ministries: synth.generation.pilot.police_ministries
          chunks_per_stratum: synth.generation.pilot.chunks_per_stratum
          confirm_share: synth.generation.pilot.confirm_share
          seed: synth.generation.seed
        outputs:
          out: pilot-chunks

  rephrase_pilot:                           # 네트워크 단계(compute.network_stages) — 끝점만
    tool: rephrase
    command: generate
    runs:
      - id: pilot
        each_model: {list: synth.generation.gen_models, use: generator}   # spine 안건 S-G7(use generator)
        consumes:
          chunks: "art://chunk/pilot-chunks@approved"
          registry: "art://pbench/id-registry-v0@approved"
          blocklist: "art://pbench/blocklist-v0@approved"            # 이름은 배선 회차가 현행 차단목록 산출 이름으로 확인
        params_from_config:
          scope: synth.generation.pilot.scope_value                   # 리터럴 자리가 없어 config 배선 키(값 pilot) — 레시피 관례
          harness: synth.generation.harness
          agent_max_model_calls: synth.generation.agent_max_model_calls
          self_check_tool: synth.generation.self_check_tool
          http_retries: synth.generation.http_retries
          abort_after_consecutive_failures: synth.generation.abort_after_consecutive_failures
          judge_probes: synth.generation.judge_probes
          sampling: synth.generation.sampling
          variants: rephrase.variants_per_chunk
          styles: rephrase.styles
          audiences: rephrase.audiences
          law_variant_kinds: rephrase.law_variant_kinds
          fact_checks: synth.fact_checks
          boundary_terms: synth.legal_boundary_terms
          min_chars: synth.rephrase.min_chars
          training_licenses: base_model.training_licenses
          seed: synth.generation.seed
        outputs:
          pieces: rephrase-pilot
          units: rephrase-pilot-units

  qagen_pilot:                              # 네트워크 단계 — 끝점만
    tool: qagen
    command: generate
    runs:
      - id: pilot
        each_model: {list: synth.generation.gen_models, use: generator}
        consumes:
          chunks: "art://chunk/pilot-chunks@approved"
          registry: "art://pbench/id-registry-v0@approved"
          blocklist: "art://pbench/blocklist-v0@approved"
          covered:                                                      # 선택(many) — 덮음 표지. derive_train 이 낡음이면 승인 판 그대로 읽음
            - "art://derive/law-train@approved"
            - "art://derive/precedent-train@approved"
        params_from_config:
          scope: synth.generation.pilot.scope_value
          harness: synth.generation.harness
          agent_max_model_calls: synth.generation.agent_max_model_calls
          self_check_tool: synth.generation.self_check_tool
          http_retries: synth.generation.http_retries
          abort_after_consecutive_failures: synth.generation.abort_after_consecutive_failures
          judge_probes: synth.generation.judge_probes
          sampling: synth.generation.sampling
          forms: qagen.forms
          max_items_per_chunk: synth.domain_doc_qa.max_items_per_chunk
          bm25_k: qagen.bm25_k
          qa_rules: synth.qa_generation_rules
          fact_checks: synth.fact_checks
          boundary_terms: synth.legal_boundary_terms
          training_licenses: base_model.training_licenses
          seed: synth.generation.seed
        outputs:
          items: qagen-pilot
          units: qagen-pilot-units

  rephrase_pilot_sheet:                     # 이 기계(네트워크 없음) — 갈래마다 감사 시트·양식 파일 내보내기
    tool: rephrase
    command: sheet
    runs:
      - id: pilot
        each_model: {list: synth.generation.gen_models, use: generator}   # 펼친 상류 산출을 이름만으로 가리키면 같은 갈래를 읽음(spine each_model)
        consumes:
          arms: "art://rephrase/rephrase-pilot-units@gate_passed"     # 소비 역할 arms(산출 역할 units 와 겹치지 않게 — rephrase.md §9)
          pieces: "art://rephrase/rephrase-pilot@gate_passed"
        params_from_config:
          stage1_items: synth.answer_audit.sample_items
          corrupted_items: synth.run_guards.calibration_corrupted_items
          frame: synth.answer_audit.frame                              # Q2-154 — null 이면 precheck 거부
          seed: synth.generation.seed
        outputs:
          sheet: rephrase-pilot-sheet

  qagen_pilot_sheet:                        # 같은 꼴(tool qagen, arms·items = qagen-pilot-units·qagen-pilot @gate_passed, sheet = qagen-pilot-sheet)

  gen_pilot_compare:                        # 이 기계 — 두 도구 × 두 모델 갈래의 파일럿 비교표 한 벌(§G15.7). 펼치지 않음(갈래를 모두 읽음)
    tool: rephrase                          # compare 는 공용 gencore 코드 — 단위 장부 타입(generation_units)만 읽으므로 qagen 장부도 받음(도구 코드를 서로 import 하지 않음)
    command: compare
    runs:
      - id: pilot
        consumes:
          arms:                             # many — 갈래 이름은 등록부 이름(config synth.generation.gen_models 와 같게 — 목록을 바꾸면 이 줄도)
            - "art://rephrase/rephrase-pilot-units.solar-open-100b@gate_passed"
            - "art://rephrase/rephrase-pilot-units.qwen3-5-122b-a10b@gate_passed"
            - "art://qagen/qagen-pilot-units.solar-open-100b@gate_passed"
            - "art://qagen/qagen-pilot-units.qwen3-5-122b-a10b@gate_passed"
        params_from_config:
          training_licenses: base_model.training_licenses           # 라이선스 칸(「최종 선택 때 고려 사항」) — 모델 라이선스는 각 장부 units.json.model.license 에서 읽음
        outputs:
          report: gen-pilot-compare
```

- 게이트(§G10): `rephrase_pilot`·`qagen_pilot` 의 held_out_overlap·single_model — 통과하면 `@gate_passed` 자동 승격. `chunk`·`chunk_pilot` 은 게이트가 없어 `pmodel decide` 승인.
- 흐름 파일: `flows/research.yaml` 의 uses 에 여섯 단계를 더함(조율자 — decide·show 가 흐름에 든 단계만 훑음, D2-0395 선례).
- 펼친 run 이름 = 등록부 이름(`solar-open-100b`·`qwen3-5-122b-a10b`), 산출 이름 = `rephrase-pilot.<갈래>` 등(spine 이 붙임). 한 모델만: `pmodel run rephrase_pilot --run qwen3-5-122b-a10b`.

### G15.4 명령 순서와 파일럿 0번 검사

1. (사람) `pmodel.toml` 끝점 표·`env_file`·`[images."pmodel/gen-agent"]` · config.local `synth.generation.gen_models` · Q2-161·162(·154 — 시트 전) 값. `pmodel show config` 로 확인.
2. `pmodel run chunk` → `pmodel decide`(원천 여덟).
3. `pmodel run chunk_pilot` → `pmodel decide`.
4. `pmodel run rephrase_pilot --limit 4 --jobs 2`(표본 실행 — 공통 §A3, 두 갈래 동시) → 화면의 0번 검사 결과 확인 → **`pmodel run rephrase_pilot --jobs 2`**(두 모델 갈래 병렬 — 끝점이 서로 달라 겹치지 않음, 동시성 상한은 끝점 표마다 따로 `max_concurrency`). 이어서 `pmodel run qagen_pilot --jobs 2`. 두 도구를 한꺼번에 돌려도 되지만 그러면 끝점 하나에 두 run 의 동시 요청이 겹침(상한이 run 마다라 합이 2배) — 기본 순서는 「도구는 차례로, 모델은 병렬」(설계 범위).
5. `pmodel run rephrase_pilot_sheet --jobs 2` · `pmodel run qagen_pilot_sheet --jobs 2` → 화면에 양식 파일 경로(`form/judgments.tsv`). 채운 양식을 들이는 명령은 다음 회차.
6. **`pmodel run gen_pilot_compare`** → 비교표 한 벌(§G15.7) — `pmodel show gen_pilot_compare` 또는 산출물 안 `compare.md`·`compare.tsv`.

**파일럿 0번 검사**(generate precheck `endpoint.*` — 실패하면 생성 전 멈춤, 결과는 manifest `endpoint` 블록): `endpoint.declared`(끝점 표 있음) · `endpoint.key_present`(키 변수가 비어 있지 않음 — 변수 이름만 출력) · `endpoint.reachable`(`/v1/models`·`/version` 200) · `endpoint.model_matches`(서빙 id = 끝점 표 `model`, `max_model_len` = `max_len`) · `endpoint.think_off`(고정 짧은 요청 1회 — `reasoning_content` 빔·완성 토큰이 글 길이와 맞음) · `endpoint.tool_calls`(도구 하나를 주고 부르게 하는 고정 요청 1회 — 도구 호출이 오는지; `harness = agent` 인데 안 되면 `endpoint_no_tool_calls` 로 거부) · `endpoint.json_schema`(구조 출력 강제 여부 — 기록만) · `endpoint.fixed_prompt_tokens`(같은 고정 요청의 `usage.prompt_tokens` 를 기록 — 실행 사이에 달라지면 틀이 날짜 등을 넣는 것: Solar 날짜 줄 확인 항목, 하네스 조사 §0 ③, measure 로 알림). 이 고정 요청들도 호출 기록에 `cell = probe`·`unit_id = null` 로 남음.

### G15.5 measures(파일럿 — 갈래 비교 재료, 두 도구 같은 이름 꼴 `<도구>.…`)

| measure | 뜻 |
|---|---|
| `c1_pass_first` | 첫 시도 C1 통과율(**주**) |
| `retry_recovery` | C1 탈락 가운데 재시도로 C1 을 통과한 몫 |
| `c2_pass` | C2 에 들어간 것 가운데 통과 몫(**보조** — 자기 판정) |
| `accept_rate` | 단위 가운데 `generated` 몫 |
| `reasons{c1{<검사 id>: n}, c2{verdict_no, quote_missing, parse}, gen_failed{transport, http_4xx}}` | 탈락 이유 분포 |
| `refusal_empty_rate` · `think_leak_rate` · `call_limit_rate` | 거절·빈 양식 / 생각 샘 / 호출 상한 몫 |
| `throughput{out_tokens_per_s, in_tokens_per_s}` | 실행 벽시계 기준(동시성 `max_concurrency` 를 함께 기록) |
| `latency_ms{p50, p90, p99}` · `calls_per_unit{p50, p90, max}` · `self_check_calls{p50, max}` | 요청당 지연(전송 재요청 포함 한 호출) · 단위당 호출 수 |
| `tokens{in, out, per_accepted}` · `tokens_by_cell{gen, judge, roundtrip, probe}` · `calls{gen, judge, roundtrip, probe}` · `judge_calls_per_unit{p50, p90, max}` | 끝점 `usage` 합 — 판정 에이전트 비용을 칸별로 따로(§G6.2 ⑩) |
| `diversity` | rephrase: 원문에 없는 글자 2-그램 몫(p50·p90, 문체별) · qagen: 질문 distinct-2·같은 틀 비율 |
| `judge_probe{n, caught, sensitivity}` | 판정 망침 표본 감도 |
| `chunk_tokens{p50, p90, max}` | 조각 토큰(끝점 `prompt_tokens` − 고정 틀 토큰) — `chunk.max_chars` 다시 정하기 |
| `cleanup{…}` · `calls{sent, cached_partial, cached_reuse}` · `models_used` · `held_out_overlap_total` · `ledger` · `endpoint{…}` | §G7.1·§G4·§G6.3·§G7.3·§G3·§G15.4 |

사람 감사 정확도 열은 다음 회차(반입 뒤 `audit`)에 채워짐 — 이번 비교표는 그 자리를 비워 둠(「재지 않음」).

### G15.7 파일럿 비교표 — `compare` 명령 하나(사람 지시 2026-11-12)

- 명령 `<도구> compare`(공용 `gencore.compare` — rephrase·qagen 모두 같은 코드 사본, 레시피는 rephrase 의 것을 씀): 입력 `arms`(generation_units, **many**) · 선택 `audits`(gen_audit, many — 다음 회차에 사람 감사 칸을 채움) → 산출 `report`: 새 타입 `gen_compare`(`compare.json` + 사람용 `compare.md`·`compare.tsv`). 엔진·네트워크 없음.
- **같은 조건 확인**(precheck `compare.same_setup`): 같은 도구의 갈래끼리 ① 입력 조각 content_id ② skill·판정 skill 이름·판·sha256 ③ 도구 지문(tools·judge_tools) ④ 프롬프트 판 ⑤ C1 검사기 판 ⑥ 하네스 판·호출 상한·재시도 규칙 ⑦ 파라미터(모델·샘플링 제외)가 모두 같음 — 다르면 `compare_setup_mismatch`(무엇이 다른지 칸 이름으로). 샘플링은 모델마다 카드 권장에서 시작하므로 다를 수 있음 — 표의 「조건」 줄에 그대로 적음. 각 장부가 `scope = pilot` 이 아니면 거부.
- **표의 줄 = 도구 × 모델 갈래**, 열(두 도구 같은 순서):

| 묶음 | 열 |
|---|---|
| 주 지표 | 결정적 검사 첫 시도 통과율(`c1_pass_first`, 95% 구간) · 채택률(`accept_rate`) · **사람 감사 정확도**(이번 회차 빈칸 「재지 않음」) |
| 흐름 | 재시도 회복률(`retry_recovery`) · 2차 판정 통과율(**보조** — 자기 판정, 열 머리에 표시) · 판정 망침 표본 감도 · 탈락 이유 상위 5(C1·C2 따로) |
| 결함 | 거절·빈 양식률 · **생각 샘 탐지율**(`think_leak_rate`) · 호출 상한 도달률(생성·판정 따로) · 전송 실패율 |
| 비용·속도 | 요청당 지연 p50·p90 · 처리량(출력 토큰/초) · 채택 1건당 토큰 · 단위당 호출 수(생성·판정 따로) · 판정 에이전트 토큰 몫 |
| 글 | 다양성 · 덧붙인 설명(주석) 제거 수 · 조각 토큰 p90 |
| 최종 선택 때 고려 사항 | 모델 라이선스 · 학습 허용 목록(`base_model.training_licenses`) 안/밖 · 밖이면 「파일럿 측정용 — 대량·mix 로 넘기지 않음(Q2-161 결정 대기)」 · 등록부 `revision_verified` · 끝점 0번 검사(도구 호출·구조 출력 강제·고정 요청 토큰의 실행 간 변화) |

- 두 갈래 차이 열: 주 지표마다 「Qwen − Solar」 차이와 짝 부트스트랩 95% 구간(같은 단위끼리 짝 — 같은 표본이라 가능, 반복 `compare.bootstrap_n` 계약 상수 2,000, 시드 고정). **고르는 일은 사람** — 표는 추천을 내지 않음(설계 원칙: 도구는 판정하지 않고 재료를 냄).
- measures: `rephrase.compare.rows`·`rephrase.compare.setup`·`rephrase.compare.diff{<지표>: {est, lo, hi}}`. postcheck `compare.recompute`(장부에서 다시 셈 — 자기 인증 금지) · 공통 셋. 타입 추가안:

```toml
[types.gen_compare]
status = "v1-draft"   # 생산자 rephrase/qagen compare 계약 판 2(docs/design/generation-common.md §G15.7)
provenance_class = "derived"
summary = "생성 파일럿 비교표 — 도구 × 모델 갈래마다 주 지표·흐름·결함·비용·고려 사항. 사람이 모델을 고르는 재료(추천 없음)"
files = ["compare.json", "compare.md", "compare.tsv"]
record = "compare.json = {rows[{tool, model, license, license_allowed, metrics{…§G15.7 열}, audit_accuracy|null}], diff[{tool, metric, est, lo, hi}], setup{…같은 조건 칸}, inputs[{role, content_id}]}"
checks = ["compare.fields"]
requires = []
```

### G15.6 이번 회차의 전제(구현 전에 있어야 할 것)

① spine S-G6(끝점 표·`env_file`)·S-G7(`use: generator`) — 두 갈래 병렬은 기존 `pmodel run --jobs N`(spine.md §5.20 ④)으로 됨, 새 spine 일 없음 ② `containers/gen-agent` 잠금 파일과 그 판으로 다시 깐 `envs/gen-agent`(조율자) ③ config 실키(§G15.5 아래 제안)·등록부 두 항목 ④ types·gates 문안 옮기기 ⑤ 사람 값 Q2-162(생성·판정 호출 상한·자기 점검) — 없으면 파일럿 precheck 가 거부(`params.decided`), Q2-154(표본 틀) — 없으면 시트만 거부. Q2-161(Solar 대량 사용)은 파일럿을 막지 않음.

config 제안(문안 — `recipes/police/config/synth.yaml` 끝 주석 블록에 적어 둠, 실키 이동은 배선 회차): `synth.generation{gen_models, bulk_model, seed, harness, agent_max_model_calls, judge_max_model_calls, self_check_tool, http_retries, abort_after_consecutive_failures, judge_probes, sampling.<모델>, pilot{strata, police_ministries, chunks_per_stratum, confirm_share, scope_value}, skill_rounds_max}` · 등록부 두 항목(`recipes/police/config.yaml` base_model.models 끝 주석) · `compute.network_stages` 추가(같은 파일 compute 절 주석).

**판 2.3 문답 생성 성공률 최적화(2026-11-12, qagen 370 조각·492 자리 × 두 모델 파일럿 뒤 — 설계 범위 안의 결정, 정확성 기준은 낮추지 않음)**: 채택 Qwen 323/492(65.7%)·Solar 178/492(36.2%)를 저장 산출(단위 장부·호출 기록)에서 직접 되감아 원인을 가르고 qagen 쪽 파일만 고침(공용 `gencore.py`·`factcheck.py` 는 손대지 않음 — 아래 「공용 파일에 바랄 것」). **진단(㉠ 내가 잰 것)**: ① **왕복 불일치**(Qwen 67·Solar 153)의 큰 몫은 모델이 아니라 **코드가 고른 정답 구간이 조각·서지**인 자리였다(Qwen 51·Solar 83): 주체 구가 문장 앞 접속사·지시어·서술 어미에서 잘린 것(「회피하려」「이는 최근 많」「또한 차량 뒷유리」「정당하지 않」「원래 허용목적을 넘어서」), 정의 용어에 어미 「이」가 딸려 온 것(「불심검문이」), 사건번호·각주 표지·인용 연도·전화번호·「<112>부터 <382>까지」·판례 인용 속 날짜 등 값이 아닌 숫자. 이런 자리는 채택돼도 정답이 조각난 글이라 **채택분 쪽 정확성 결함**이기도 했다(Qwen 채택 중 거른 자리 98건). 표기·정규화 차이로 인한 불일치는 거의 없음(정답을 포함한 긴 구절 되풀이 4·24 — 주로 Solar 가 문장 통째 되풀이, 부분 일치 1·0, 참거짓 라벨 3·7, 솔버 답이 원문에 없음 1·5, 질문이 정답 하나로 안 좁혀져 다른 구절을 답함 7·34) → **왕복 대조 규칙은 느슨하게 하지 않고** 솔버 프롬프트만 손봄. ② **quote_missing**(34·21): Qwen 누락 인용 34 중 33 이 공백·따옴표 종류만 다름(원문이 PDF 줄바꿈으로 「생각하여문제를」꼴로 붙거나 「과수  사센터」로 갈라지고 모델이 ‘ ’·“ ”·'·" 를 섞음 — 글자 자체는 같음), Solar 24 중 7 이 같은 꼴, 나머지는 「참」·「7일」 같은 라벨·낱말만 인용(12자 미만)이거나 숫자가 바뀐 인용(「14일」→「15일」 — 진짜 지어냄). ③ **Solar 구절 질문** 채택 19/158: 질문 틀 「…은(는) 무엇입니까?」의 「…」를 정답 구절로 읽어 정답을 질문에 씀(`answer_not_in_question` 137), 한 턴에 `check_question` 을 병렬로 여러 번 불러 `think_leak` 오탐 20(reasoning 필드·<think> 표지는 없고 19건이 도구 인수 토큰), 참거짓 진술에서 날짜·숫자를 다른 표기(「1997. 7. 10」→「1997년 7월 10일」)로 바꿔 쓰는 `form_parse`(42), 빈 최종 답 4. ④ **Solar 판정**이 거짓 라벨 진술 79건 중 28건(35%)을 「진술이 원문과 다름」(`condition_changed`·`wrong_answer`·`answer_leak`)으로 탈락시킴(Qwen 0/94, 참 라벨은 Solar 0/91) — 의도된 값 차이를 결함으로 읽는 판정 문안 문제. ⑤ `fact_preserve`(조율자 수치 Qwen 81·Solar 85 — 종류별은 내가 센 것: 수치 47·41 · 극성 25·28 · 양태 15·31 · 경계 짝 7·2): 수치는 정답 문장 밖의 숫자(공포일·호 번호·다른 문장의 수치)를 질문에 끌어온 진짜 결함이 대부분이고(그리고 서지·각주 숫자를 정답으로 삼은 자리에서 모델이 없는 사실을 꾸밈), 양태는 공용 `factcheck` 오탐이 섞임(대해서는·사람 이름 — 다른 작업이 고침, 여기서 오탐 수는 세지 않음).

**고친 것(qagen 전용 파일)**: (1) **후보 거름 `qk-2`**(`qakit.py`): 주체 구는 명사구만(`subject_phrase_ok` — 접속·지시 첫 낱말·한 글자 첫 낱말·끝의 서술/부사어 꼴·구 안의 목적어·부사어 조사·관형절 거절), 정의 용어는 따옴표 용어 또는 문장 맨 앞 한두 낱말만 + 「이」가 딸려 오는 탐욕적 정규식 수정(`definition_term_span`), 숫자는 서지·각주·부호 번호·사건번호·판례 인용·인용 연도·전화번호·영 시작 번호·숫자 목록 거절(`number_noise`) + 끝의 공백·쉼표 걷기. 파일럿 492 자리에 되감으면 62%(305)가 남고 거른 187 자리의 옛 채택은 Qwen 52%·Solar 28% — 남은 자리의 채택률은 Qwen 73.8%·Solar 41.3%. 후보 수는 조각당 8.6 → 5.9, 후보가 모두 사라지는 조각 14%(28/198 — `skipped(no_slot)` 이 늘고 자리 수가 줄어듦: **채택률 비교는 분모가 같지 않음에 주의, 조각당·문서당 채택 수도 함께 볼 것**). (2) **빈칸 문장**(프롬프트 `qg-3`): 정답 문장에서 정답 구간을 〔?〕 로 비운 `<빈칸 문장>` 을 주고 「그 자리를 의문사로 묻되 정답·〔?〕 를 질문에 남기지 말라」고 못박음(구절·수치·객관식 꼴) + 질문·진술 구조 출력 칸에 쓰는 법 설명, 질문에 남은 빈칸·`[정답]` 표지는 `c1.form_parse` 탈락. (3) **쉬운 말 재시도 피드백·`check_question` 출력**(`feedback.py`, `fb-1`): 검사 id 가 아니라 「질문 「…」 에 정답 구절 「…」 이 그대로 들어 있습니다 — 정답 구절을 빼고 그 자리를 의문사로 바꿔 물으십시오」 꼴의 문장(위치 발췌 · 이유 · 고치는 법), 지난 시도의 글을 함께 보여 「지적된 부분만 고치라」, 항 ≤ 6·항 240자·전체 1300자. (4) **판정 인용 맞춤**(`units.snap_quote`): 정확 일치에 실패한 인용이 `norm1`(공백·부호·따옴표 무시) 뒤 부분 문자열로 원문에 있으면(≥ 6자) 원문의 실제 글로 바꿔 공용 재대조(`G.check_judge`)에 넘김 — 글자(낱말·숫자)가 다른 인용은 그대로 탈락, 장부 인용에 `snapped_from` 을 남기고, 판정 도구 `verify_quote` 도 `close_match.quote_to_use` 를 알려 줌. 되감기: quote_missing 탈락 Qwen 33/34·Solar 7/21 복구, 숫자·낱말을 바꾼 인용 612건(384+228)을 넣은 음성 대조는 0건이 통과. (5) **생각 샘 보정**(`units.think_leak_tool_aware`): reasoning 필드·think 표지는 그대로 잡고 완성 토큰 비 규칙만 도구 인수·본문 글자 수를 분모에 넣어 다시 잼 — 되감기 Solar 20 중 19 해제. (6) **솔버(왕복) 프롬프트 `qx-3`**: 「가장 짧은 구절(30자 안팎), 문장 전체를 옮기지 말라」 + 꾸민 예 + 구조 출력 칸 설명. (7) **거짓 라벨 판정 후보 문안**: 후보에 「이 진술은 정답이 거짓인 문항 — 코드가 값 A 를 B 로 일부러 바꿨으니 그 차이는 결함이 아님」(참 라벨은 「원문에서 도출되어야 함」)을 한 줄 더하고 `qj-form-truefalse` 판 2 가 라벨별 판정 순서와 인용 대상(원래 값이 든 원문 구절)을 적음. (8) skill 판을 올림: `qg-base`·`qg-form-{span-question,truefalse,value-question,mcq4}`·`qg-src-{law,precedent}` 2 · `qj-base` 4(인용 12자 이상·복사 요령·`close_match`) · `qj-form-truefalse` 2 — 나머지 1. 모델별 프롬프트는 두지 않음(공용 한 벌).

**되감기로 잰 것과 재실행이 필요한 것**: 되감기(모델 재호출 없이) = 후보 거름 + 인용 맞춤 → 남는 자리 기준 Qwen 73.8% → 82.6%, Solar 41.3% → 43.6%(인용 맞춤 포함, 전체 분모 492 기준으로는 Qwen 65.7% → 72.4% 가 인용 맞춤만의 효과). 빈칸 문장·쉬운 말 피드백·솔버 프롬프트·거짓 라벨 판정 문안·생각 샘 해제의 효과는 모델 호출이 필요해 **재실행으로만** 잼(예상 방향: Solar 구절 질문 `answer_not_in_question`·거짓 라벨 판정 탈락·`think_leak` 감소). 같은 방식으로 두 모델을 다시 돌려 `compare` 로 비교하고, 채택률뿐 아니라 감사 200 정확성(오류 ≤ 2%)을 함께 봄.

**공용 파일에 바랄 것(이 회차에 고치지 않음)**: ① `gencore.think_leak` 의 토큰 비 규칙은 병렬 도구 호출 턴을 샘으로 셈 — qagen 은 `units.think_leak_tool_aware` 래퍼로 보정, 다르게쓰기도 같은 노출이 있으면 공용으로 올릴 것. ② `gencore.verify_quote` 는 정확 일치(공백만 정규화) — 같은 인용 결함이 다르게쓰기 판정에도 있을 수 있으니 `snap_quote` 꼴(norm1 부분 일치 → 원문 실제 글)을 공용 판정 재대조 앞에 둘 수 있음. ③ 같은 모델 왕복 불일치에 재시도를 주는 안(C2 탈락도 쉬운 말 피드백으로 한 번 더 — 계약 「C2 탈락은 재시도 없음」 변경)은 선택지로만 남김(계약 소관).

## G16. 장부 기록 후보(판 2 설계 범위 — 조율자가 장부에 올림)

1. 엔진 = `openai_http`(+ `fake`), 로컬 vLLM·ssh·`model_receipt` 입력 뺌 — 생성 모델 신원 = 등록부 항목 + 끝점 0번 검사 기록(D2-0439 ④ 의 영수증 부분 대체).
2. 끝점 표 이름 = 등록부 이름(새 등록부 키 없음), 끝점 값·인증 파일은 `pmodel.toml`(기계 값 — run_key 밖). spine 안건 S-G6·S-G7, S-G1·S-G5 닫힘.
3. 상태 기계(§G3) — 거절·빈 양식·길이 잘림·생각 샘을 C1 이유로 내려 재시도 1회 규칙 하나로 묶음, 상태 닫힌 목록을 넷으로.
4. 열쇠 둘(`unit_key`·`call_key`), 캐시·시드·기록은 호출 단위 한 미들웨어, 재사용은 명시 입력 `reuse` 만.
5. 하네스 배치(생성 칸 = 에이전트 최소 꼴, skill 본문 코드 주입, 도구 넷 · **2차 판정 = 같은 모델의 새 판정 에이전트**(사람 지시 2026-11-12 — 판정 skill·판정 도구 다섯·구조 출력 + 코드 인용 재대조·호출 상한) · qagen 왕복 = 단일 호출) · 판정 망침 표본 64 · 판정 비용 칸별 measure · 측정용 교차 판정 없음.
6. 파일럿 산출 `gen.use = pilot_only`, 라이선스 검사는 대량에서만 막음(Solar 갈래도 파일럿은 돎 — 비교표 「최종 선택 때 고려 사항」, 대량은 Q2-161).
6-2. 두 모델 갈래 병렬 파일럿(`--jobs 2`, 끝점별 동시성 상한 따로) · 비교표 한 명령 `compare`(새 타입 `gen_compare`, 같은 조건 precheck, 짝 부트스트랩 차이, 추천 없음).
7. 정리 `clean-gen-1`(원문 대조 주석 제거)·숫자 `numnorm-1`.
8. 파일럿 표본 = `chunk sample` 산출(여섯 층 × 64, opt/confirm 반반), 판 1 의 원천당 1000 대체. 파일럿 blocking 게이트는 held_out·single_model 둘, 판 1 의 파일럿 fact_check 게이트는 대량 precheck 로 옮김.
9. 이미지 `pmodel/gen-agent`·잠금 파일 자리 `containers/gen-agent/`.

**판 2.5 교차 판정·gpt-oss·판정 점검 목록(2026-11-12 — 사람 결정 (a)(b)(c), 구현: tool-builder 2.5 회차)**: 독립 blind 감사에서 같은 모델이 판정한 통과분의 결함이 다르게쓰기 33~47%(빠진 사실·조건어, 조건 바꿈, 덧붙은 결론, 양태 바꿈, 어색한 한국어, 글자 그대로의 `\n`·`<rewritten>`)·문답 47~87%(「동법」「이러한 의무」「위 …」「제3항에 따라」로 시작하는 혼자 못 서는 질문, 변론종결일·판독일·심사일자 같은 낮은 가치 정답, 조각난 정답, 형식 깨짐)였고 좋은 문항을 버리는 몫은 대부분 `c2.quote_missing`(공백·따옴표 차이)이었다. 그래서 §G6.3 의 「한 모델이 생성·검증 모두」를 되돌리고 세 가지를 한다(공용 `gencore.py`·`factcheck.py` 는 바이트 같은 사본 유지).

**(1) 서빙 모델 교체와 모델 항목의 새 칸.** 218 서버는 `openai/gpt-oss-120b`(Solar 대체). 등록부 항목이 새 선택 키를 가질 수 있다 — `request_fields: {…}`(요청 몸통의 **최상위** 칸으로 그대로 — gpt-oss 는 `chat_template_kwargs` 길이 안 통해 `{reasoning_effort: low}` 만 통함, 호출 열쇠의 `extra_body` 에 들어감. `model`·`messages`·`seed`·`tools`·`tool_choice`·`response_format`·샘플링·`max_tokens`·`chat_template_kwargs` 는 못 덮음) · `thinking.off_method: none` + `reasoning_channel: separate`(또는 항목 최상위 `reasoning_channel: separate`) = 「생각을 끌 수 없고 추론을 응답의 따로 칸(`reasoning`/`reasoning_content`)에 내는 모델」. 이 선언이 있으면 `c1.think_leak` 는 그 칸이 차 있는 것을 샘으로 보지 않고(본문·최종 글의 `<think>` 꼴은 그대로 샘), 완성 토큰 비는 `usage.completion_tokens_details.reasoning_tokens` 를 빼고 재며 그 값을 안 주는 끝점에서는 이 비 규칙을 재지 않는다. 같은 판에서 비 규칙을 **도구 호출 인지**로 공용화했다(마지막 응답의 눈에 보인 글자 = 본문 + 도구 호출의 이름·인수 + 호출마다 12, 상한 `1.5 × max(보인 글자, 최종 글) + 64` — 판 2.3 에 qagen 에만 있던 보정). 끝점 0번 검사: 따로 칸 모델은 `think_off = null`(해당 없음)·`reasoning_channel = separate` 를 기록하고 답 토큰 상한을 넉넉히(1024) 잡는다. 새 칸이 없으면 모든 요청·열쇠가 옛 바이트 그대로(`params_hash` 입력에서도 빠짐).

**(2) 교차 판정.** 새 선택 파라미터 `paired_models: {생성 모델 등록부 이름: 판정 모델 등록부 이름}`·`paired_model_specs: {판정 모델 이름: 등록부 항목}`(두 도구 공통). 이 run 의 모델 이름이 `paired_models` 의 열쇠이면 **2차 판정 에이전트·qagen 왕복 답·판정 망침 표본 전부(C2 칸 전부)**가 판정 모델 끝점으로 가고(자기 호출 장부·동시성·샘플링 상수는 그대로, 요청 칸은 `paired_model_specs` 의 그 모델 항목), 생성 칸과 C1 재시도는 생성 모델에 남는다. 끝점은 spine 이 `PMODEL_ENDPOINT` 와 같은 JSON 꼴로 넘기는 env `PMODEL_PAIRED_ENDPOINT`(키 값 없음, 그 끝점의 `key_env` 변수만 따로). precheck: `paired_models` 가 이 모델을 가리키는데 그 env 가 없으면 `endpoint_not_declared`(항목 `endpoint.paired_declared`), 키 변수가 비면 `endpoint_key_missing`(`endpoint.paired_key_present`), `/v1/models` 의 서빙 모델·최대 길이가 표와 다르면 `endpoint_model_mismatch`(`endpoint.paired_model_matches`). 기록: 단위 줄 `c2.judge_model{name, repo, revision, served_model, request_fields}`(교차일 때만) · 단위 장부 머리 `judge_model{…, endpoint}` · measure `<도구>.judge_model{paired, name, served_model}`(항상 — 같은 모델 판정이면 paired = false) · `<도구>.models_used` 는 교차이면 2. **열쇠**: 판정 칸 호출 열쇠는 원래 서빙 모델·모델 이름이 들어 있어 같은 모델 판정과 겹치지 않고, `unit_key` 에도 `judge_model` 이 들어간다(교차가 아니면 옛 열쇠 그대로). postcheck: 호출 기록이 두 모델을 가질 수 있고(`calls.single_model`), 칸별 경로(생성 칸 = 생성 모델, 판정·왕복·망침 표본 = 판정 모델 — `calls.paired_routing`)를 본다. 판정 칸 출력 토큰 상한은 선택 파라미터 `judge_max_tokens: int | null`(256~32768, 기본 null = 계약 상수 `JUDGE_SAMPLING.max_tokens` 2048)로 바꿀 수 있고 — null 이면 정체성·요청 몸통·호출 열쇠·단위 열쇠가 옛 바이트 그대로, 값을 주면 C2 칸 전부(2차 판정·qagen 왕복·망침 표본)의 요청 `max_tokens`·호출 열쇠·단위 열쇠에 들어가며 생성 칸과 끝점 0번 검사는 그대로다(추론 몫이 큰 판정 모델용).

**(3) 판정 점검 목록.** `rj-base`(판 5)·`qj-base`(판 5)와 판정 프롬프트(`rj-4`·`qj-3`)를 고정 점검 목록 판정으로 바꿨다. 구조 출력에 `checklist: [{item, ok}]` 를 **verdict 앞에** 두어(생각을 끈 모델도 판정 전에 항목마다 원문에 대 보는 칸이 생김) 모든 항목을 채우게 하고, 코드(`check_judge`)가 ① 항목 이름이 고정 목록 안이고 하나도 빠지지 않았는지(빠지면 `c2.parse` — 어려운 항목만 건너뛴 목록으로 통과 못 함) ② `ok = false` 가 하나라도 있는데 `verdict = pass` 이면 pass 로 두지 않고 fail(이유 `other`, 단위 줄에 `c2.checklist_override`)로 내림. 다르게쓰기 열 항목 `RJ_CHECKLIST_V1` = facts_kept·conditions·list_items·modality·negation·proviso·numbers·nothing_added·natural_korean·no_format_artifacts(조건·한정어 구절 목록 — 필요한 때·~하기 위하여·~한 경우·~에 한하여·~인 경우를 제외하고·인근 — 과 목록·표 항목 수·의무/허용/금지/간주의 세기·부정·단서·숫자·덧붙은 결론/제목·한국어 자연스러움·형식 찌꺼기를 항목마다 원문에 대 봄). 문답 일곱 항목 `QJ_CHECKLIST_V1` = self_contained(풀리지 않은 지시어 — 동법·이러한·위·해당·이 사건·법령 이름 없는 제N항에 따라 …)·single_answer·answer_correct·answer_whole(조각난 정답 아님)·worth_learning(사건 절차 날짜·쪽/각주/사건 번호·익명 개인 정보 아님)·natural_form·conditions_kept. 닫힌 이유 코드 목록 `RJ_REASONS_V1`·`QJ_REASONS_V1` 은 그대로(항목 → 이유 매핑은 skill 에). 판정 skill·꼴/갈래 skill 판 올림(rephrase: rj-base 5·rj-src-precedent 2·rj-src-kci 2 / qagen: qj-base 5·qj-src-* 2·qj-form-* 2(참거짓 3)). **인용 맞춤을 공용화**: qagen 판 2.3 의 `snap_quote`·`snap_judge_quotes`(`norm1` — NFC·소문자·공백·문장부호 제거 — 부분일치 ≥ 6자 → 원문 실제 글로 바꾸고 `snapped_from` 기록, 낱말·숫자가 다른 인용은 그대로 탈락)를 `gencore` 로 옮겨 두 도구가 같은 `check_judge_snapped` 를 쓰고 `verify_quote` 도구도 못 찾은 인용에 `close_match.quote_to_use` 를 알려 준다. 공용 코어 판 `gc-2`.

**(4) C1 새 검사(검사기 `fc-6`).** 다르게쓰기: ⓐ `rp.conditions` — 조건·요건 구절 갈래 일곱(필요한 때 · 동사 목적 「~하기 위하여」 · 「~한 경우·~할 때·~라면」 · 「~에 한하여」 · 「제외」 · 「인근·부근·근처·인접」 · 「~없는 한·사유 없이」)의 갈래별 수가 보존되는지(갈래 안 표현 바꿈은 같음 — 「필요한 때」 ↔ 「필요하다고 인정하는 때」, 「경우」 ↔ 「때」 ↔ 「~다면」; 줄어든 것은 모두 탈락, 늘어난 것은 한정·예외·전제·필요한 때 갈래만 탈락, 「경우·때」 갈래는 문장을 합칠 수 있어 원문 수 // 5 개까지 감소 허용). config `rephrase.fact_checks` 에 `conditions` 를 넣어야 켜짐(끄면 기록만 — 판정 요약의 「기록만」 줄로 판정이 봄). ⓑ `rp.table_rows` — 마크다운 표의 내용 줄 수(구분줄·빈 칸 줄 제외)가 원문과 같음(`table_rows` 로 켬). ⓒ `rp.format_artifacts` — 글자 그대로의 `\n`·`\t`, `<rewritten>`·`</text>` 꼴 꼬리표, `<원문>` 같은 프롬프트 꼬리표, `[정답]` 같은 라벨, JSON 껍데기가 원문에 없는데 출력에 생김(**항상 켬** — `rp.no_new_entities` 와 같은 취급, 원문에 같은 표지가 있으면 그 수만큼 허용). 문답(qakit `qk-3`): ⓓ `qg.self_contained` 에 풀리지 않은 지시어 검사(동법·이러한·이와 같은/관련·다음과 같은·위 ~·해당 사건·이 사건·본 발명/논문/연구·이 논문·본법·이점을 이용·문두 「해당」·법령 이름 없이 제N조/항으로 시작 — 가리키는 말이 글 안에 앞서 적혀 있으면 풀린 것으로 봄, 「이러한」 류는 글머리 20자 안에서만) ⓔ `qg.language_purity` 에 형식 검사(원문 각주 번호 누출 「피의자13)」·빈칸 표시 「2016. ?」·글자 그대로의 `\n`·꼬리표·연결 어미/쉼표로 끝난 진술·의문사가 주제어인 「무엇은 …」) ⓕ 후보 거르기에 배울 가치 낮은 정답 — 판례의 날짜·연도(사건 사실), 판례 밖 갈래의 절차 날짜 문장(변론종결·판독·심사일자·접수일 …)의 날짜, 익명 표지(○○·甲·乙)가 있는 문장의 날짜·시점, 「피의자」「원고」「전문가들」「본법」 같은 역할·지시어 주체, 「2015. 7.경」 의 「2015」 같은 날짜 일부. 실측(㉠ 내가 잰 것, 독립 감사 라벨 대조·저장된 파일럿 산출 리플레이)은 `tools/rephrase/README.md`·`tools/qagen/README.md` 의 2.5 절.

**(5) 배선 메모(조율자).** `pmodel.toml [endpoints."openai/gpt-oss-120b"…]`(이름 = 등록부 이름), 등록부 항목에 `thinking: {default: "on", off_method: none, reasoning_channel: separate}`·`chat_template_kwargs: {}`·`request_fields: {reasoning_effort: low}`, 레시피 params `paired_models`(양방향: Qwen → gpt-oss, gpt-oss → Qwen)·`paired_model_specs`(두 항목), spine 은 `paired_models` 가 이 run 의 모델을 가리킬 때 `PMODEL_PAIRED_ENDPOINT` + 그 끝점의 키 변수를 도구 env 에 넣고(기계 값 — 열쇠 밖), config `rephrase.fact_checks` 에 `conditions`·`table_rows` 를 넣을지는 리플레이 수치(도구 README)를 보고 결정. gpt-oss 는 추론 토큰이 `max_tokens` 를 먹으므로 샘플링 `max_tokens_ratio` 를 넉넉히(판정 칸 상수 2048 도 추론 몫을 고려해 파일럿으로 확인).

**판 2.6 문항 대상 고르기(2026-11-13 — 독립 blind 감사 판 3 이후, 구현: tool-builder, qagen 만).** 감사자 둘(합의 34/38)이 gpt-oss 판정 통과 문답을 다시 보니 약 70% 가 결함이었고, 원인은 판정 뒤가 아니라 **앞단** — 무엇을 문항 대상으로 고르나(사건 처리 결과·공문 번호·인용 쪽수·이용허락 판본·그림표 연도·「경찰관」처럼 뻔한 정답), 질문이 혼자 서나(법령 이름 없는 「제8조의2 제1항」·「법 제78조」, 「이로부터」·「본건」·「이를」, 조건을 지운 일반화), 거짓 값이 그럴듯한가(「36월」·「21월」·「1년→11년」)에 있었다. 그래서 판정을 더 세게 하는 대신 앞단 세 곳을 코드로 고친다 — 판정 에이전트는 못 본 것을 코드가 먼저 거른다(원칙: 모델이 아니라 코드가 대상을 고른다, D2-0437 ⑥). **(1) 후보 거르기 `qk-4`**: 문장째 거름 — 사건 처리 결과(주문·상고/항소 기각·원심 파기·환송·소송비용·패소자·선고 형량·사건 금액; 법령 갈래는 「기각한다」가 규정이라 제외), 내부 공문 번호(「○○과-666」), 이용허락(저작자표시·CC·라이선스)·저작권 표기, 그림·표 이름 줄·「자료:」 줄; 값 단위 거름 — 인용 쪽수(「1999: 163」「30쪽」)·공문 번호·연도 목록(문장에 서로 다른 연도 3 개 이상)·연도 범위/기간(「2000년부터 2004년까지 5년간」; 법령 갈래 제외)·판례의 사건 금액; 정답 거름 — 일반 역할어(경찰관·경찰·공무원·사람·대상자; 법령 갈래는 거르지 않고 순위만 낮춤)·판례 결론 중 당사자·원심·상고를 말하는 문장(법리 결론은 둠). 검사·판사·법원 같은 직위는 구분이 내용일 수 있어 거르지 않고 **순위 벌점**(정답 문장에 풀리지 않은 지시어·법령 밖 갈래의 이름 없는 조항 번호도 같음)만 준다. **(2) 법령 이름 잇기**: C1 `qg.self_contained` 가 질문·진술 어디에든 쓴 「제N조·항·호·목」 바로 앞이 법령·조례·규칙 이름이 아니면 탈락(조각의 법령 이름이 글에 그대로 있으면 풀린 것; 「법」·「조례」 한 낱말·「이 법」·「같은 법」·「동법」은 이름이 아님; 「법률 제6565호」 같은 법률 번호는 조항이 아님). 생성 프롬프트에는 정답 문장에 이름 없는 조항 번호가 있을 때 「법령 이름을 함께 쓰거나 번호를 쓰지 말고 내용을 풀어 쓰라」와 조각 글에서 찾은 법령 이름 목록을 더한다(템플릿 `qg-3` 은 그대로 — 안내는 `note` 칸). 지시어 표를 「이로부터·본건·동인·본 계획·보고서·동 조항·위/아래/다음/상기 표·그림·상기·전술·글머리 「이를」(앞에 주어·목적어 없음)」까지 넓힘. 생성 skill(`qg-base` 3 등)에 「조항 번호엔 법령 이름」「가리키는 말 남기지 않기」「조건·맥락 지우지 않기(예: 「성폭력 사건에서」를 빼면 일반 규정이 됨)」「온전한 한 문장」을 더함. 형식 검사(`qg.language_purity`)에는 닫히지 않은 괄호·개조식 진술(「…다」로 안 끝남)·의문형이 아닌 질문·두 문장 이상을 더함. **(3) 값 바꾸기 개연성**: 코드가 거짓 진술용 값을 바꿀 때 달 1~12·달의 일수(윤년 포함)·퍼센트 ≤ 100·시 ≤ 24·연도는 원래 값 ±10 이내(원래 값이 과거면 올해 이하)·그 밖의 수는 같은 자릿수(1 이상 max(3n, n+3))로 제한하고, 문장에 다른 연도나 「N년간」이 함께 있는 연도는 바꾸지 않는다. **(4) 판정 skill 보강**: `qj-base` 6 에 점검 항목별 fail 예시(법령 이름 없는 조항·가리키는 말·한정 누락, 사건 처리 결과·번호·판본·뻔한 역할어·한눈에 틀린 바꾼 값 — 지어낸 예시)를 더함(`qj-form-truefalse` 4 등 일곱 skill 판 올림). 판정 skill 보강의 효과는 오프라인으로 못 재므로(모델 호출 필요) 다음 파일럿에서 측정한다. 실측(㉠ 내가 잰 것 — 감사 파일 재생·파일럿 조각 370 개 `pilot-chunks` 에 새·옛 `qakit` 를 돌림): `tools/qagen/README.md` 2.6 절.

**판 2.7 다르게쓰기 판정 보강(2026-11-13 — 독립 blind 감사 2인 일치 53/60, 구현: tool-builder 2.7 회차)**: 교차 판정(gpt-oss ↔ Qwen)이 통과시킨 다르게쓰기 출력에서 감사 2인이 일치해 찾은 결함이 기존 C1·판정 점검 목록으로는 안 잡혔다 — ⓐ 정도어·완곡 표현(다소·아주·전혀·일부·대체로·상당히·거의·주로, 「~것으로 알려진다/보인다/추정된다」「~경우가 많다」「~할 수 있다」)이 빠져 조심스러운 주장이 단정으로 바뀜 ⓑ 개정·시행 문언(「…로 한다」→「변경한다·바꾼다·교체한다」, 「시행한다」→「효력을 발휘한다」, 「폐지한다」→「대체한다」)과 법률 용어(지급제시→제시, 손괴→손상, 사회안전상→사회안전성)·정의된 용어(「언어적 통제」→「말로」)가 바뀜 ⓒ 원문에 없는 소제목·글머리표(`- `)·「가. 나.」→「a. b.」 ⓓ 깨진 글자·오타(「싞은」). 검사기 `fc-7`(공용 `factcheck.py`, qagen 은 바이트 같은 사본 — 문답 쪽은 이 검사를 부르지 않음) 에 C1 넷과 판정 점검 목록 세 항목을 더했다. 사실 보존 기준은 낮추지 않고 **판정이 놓친 갈래를 기계로 먼저 거른다**(생성 공통 §G3 — C1 탈락 → 재시도 1회, 설명은 쉬운 말).

**(1) `rp.hedges`(config `rephrase.fact_checks` 의 `hedges` 로 켬).** 갈래 열다섯 — 정도·빈도 낱말 열두(다소≈약간≈어느 정도 · 매우≈아주≈극히 · 상당히 · 전혀≈결코 · 거의 · 대체로≈대개≈대부분 · 주로 · 일부 · 비교적≈상대적으로 · 때로≈가끔≈간혹 · 아마≈어쩌면 · 흔히≈종종≈자주)와 구절 셋(「~경우가 많다·~경향이 있다」 · 「~것으로 알려진다/보인다/추정된다/생각된다」 · 「~가능성이 있다·~할 여지」). 갈래 안 표현은 같음, **원문 갈래 수보다 출력이 적으면 탈락**(문장을 합쳐도 얼버무림은 남김), 「~것으로 보인다」·「가능성이 있다」 류가 원문에 없는데 생겨도 탈락(단정↔완곡 바꿈). 「~ㄹ 수 있다」(받침 ㄹ + 수 있)는 수가 **절반 미만**으로 줄면 탈락(허용 양태는 `rp.modality` 가 갈래 유무만 봐서 수를 따로 봄). 낱말 앞은 한글이 아니어야 함(「송달일부터」 속 「일부」 제외, 「시행규칙 일부를 다음과 같이 개정」 제외, 「것으로 보아」 는 근거 표지라 제외).

**(2) `rp.legal_terms`(`legal_terms` 로 켬).** ⓐ 개정·시행 문언 어간 여섯(개정·폐지·신설·삭제·시행·준용 + 하/한/함/되/된/됨 — 능동↔피동은 같음)의 수가 줄면 탈락, 법령·행정규칙 층은 글 전체, 그 밖의 갈래는 **원문에서 조문 번호·「법령」 이름이 든 문장**의 어간만 셈(일반 문장의 「정책을 시행하면서」 는 바뀌어도 됨). 법령·행정규칙 층은 추가로 「"A"를 "B"로 한다」·「다음과 같이 한다」 개정 문언 수가 줄면 탈락. ⓑ 바꿔 말하면 안 되는 법률 용어 목록(지급제시·손괴·대위변제·물상대위·방해배제청구권·수인(受忍)·정당행위류·공범 종류·업무상과실치사상·구성요건류·공소·재판 용어·강제수사 용어·불복 절차 용어·몰수류·석명·사회안전상 — `LEGAL_TERMS`)는 공백을 지운 글에서 원문 수보다 출력이 적으면 탈락(고의·처분·피해자·수사 같은 일반어는 감사 통과분에서도 바뀌어 넣지 않음). ⓒ 원문이 정의한 용어(「"X"란」·「"X"라 한다」·「이하 "X"」)는 출력에 이름이 남아야 함.

**(3) `rp.structure_added`(항상 켬, 구조 요약 문체는 건너뜀).** 출력에 원문에 없는 제목 — `#` 줄(원문의 어느 줄과도 글자 2-그램 일치 0.5 미만, 줄 중간에 붙어 있던 `### ` 제목·긴 제목이 원문에 통째로 있는 경우·고쳐 쓴 같은 제목은 제외) 또는 30자 이하·끝맺음 없는 제목형 줄(번호·가나다 목록 줄은 제외) — 과 원문에 하나도 없던 글머리표(`-`·`•`)·원문보다 늘어난 영문자 목록(a. b.)·「1)」 목록, 원문 「가. 나.」 가 줄고 영문자 목록이 늘어난 경우를 탈락시킨다(표 줄 제외).

**(4) `rp.broken_chars`(항상 켬).** 원문에 없는데 출력에 있는 한글 음절이 승인된 chunk 산출 9종(1,260,967 조각·약 22.4억 자)에서 **20개 미만의 조각에만** 나오면(`BROKEN_MIN_DOCF`, 「싞」 은 1조각 4번) OCR·오타 꼴로 탈락. 대체 문자·사용자 정의 영역·제어 문자·폭 없는 문자·낱자모(가운뎃점 아래아 U+318D 제외)가 원문보다 늘어도 탈락. 한계: 글자는 정상인 오타(「수사심지관」·「물가가 오라」)는 못 잡음 — 판정 점검 `natural_korean` 몫.

**(5) 판정 점검 목록 열세 항목(`RJ_CHECKLIST_V2`, skill `rj-base` 6 · 프롬프트 `rj-5`).** 기존 열 항목에 `hedges_kept`(정도어·완곡 표현이 빠지거나 새로 생기지 않음) · `legal_terms_kept`(개정·시행 문언·법률 용어·정의어·인용 문구가 안 바뀜) · `no_added_structure`(새 소제목·글머리표·목록 표지 없음)를 더했다(`natural_korean` 은 오타·깨진 글자를 명시). 코드(`check_judge`)는 열세 항목이 모두 있어야 받고(열 항목 옛 목록은 `c2.parse`) 한 항목이라도 false 인데 pass 면 fail 로 내린다. qagen 은 `RJ_CHECKLIST_V1`·`QJ_CHECKLIST_V1` 을 계속 씀.

**(6) 실측(㉠ 내가 잰 것 — `work/p3-baseline/audit{2,3,4}` 라벨과 저장된 출력 리플레이, 감사자 일치분).** 감사4(60건: 일치 결함 36·일치 통과 17): `rp.hedges` 14/36 · `rp.legal_terms` 8/36 · `rp.structure_added` 6/36 · `rp.broken_chars` 1/36 · 합집합 24/36, **일치 통과 17건 중 새로 탈락 0**. 감사3 일치 통과 23건·감사2 일치 통과 34건 중 새 탈락은 감사2 의 6건뿐인데 모두 눈으로 본 실제 결함(정도어·완곡 표현 탈락 3, 개정 문언 줄어듦 2, 새 소제목 1 — 단일 감사자 통과분). 저장된 판정 입력 1,483 쌍 가운데 새 검사가 건 비율 hedges 19%·legal_terms 8%·structure_added 11%(구조 요약 문체 면제 전)·broken_chars 0.1%, 어느 하나라도 33%(감사가 본 결함률 33~47% 안). 원문을 그대로 출력으로 준 대조 636회 중 탈락 0, 다른 글의 출력을 붙인 대조 477회 중 337회 탈락.

**판 2.8 문답 — 판례 사실 제외·거짓 값 타당성(2026-11-13 — 독립 blind 감사 판 5, 감사자 둘, 구현: tool-builder, qagen 만; 사람 결정 D2-0460 ②).** gpt-oss·Qwen 판정을 통과한 문답의 60~69% 가 결함이었고(판 5 시트의 qagen 60건 — 감사 둘 다 결함 45·둘 다 정상 12·갈림 3; 판정 통과 18건 중 둘 다 결함), 놓친 결함은 판 2.6 의 앞단 거름이 못 닿은 네 갈래였다. **(1) 개별 사건의 사실을 문항 대상으로 삼음** — 피고인·망인·원고·「소외 1」·피해자, 한 사건의 경위(날짜·금액·횟수·근무일수), 한 연구의 참여자·표본·결과, 교재의 사례·연습문제 수치를 지식처럼 묻는 문항. 원문 없이는 누구 이야기인지 모르고 배울 일반 지식도 아니다. **(2) 그럴듯하지 않은 거짓 값** — 뒤집힌 범위(「60~35%」), 같은 문장의 다른 수와의 모순(「2개 제작」인데 「그 중 하나·나머지 하나」, 수축기 < 이완기), 뜻이 그대로인 경계어 바꿈(「1개월 이내 → 미만」), 겹치는 범주(「19세 이하」와 「19세 미만」이 나란히), 알려진 사건보다 이른 연도(「코로나19 유행(2010년)」). **(3) 조각 정답·갈리는 답** — 「신뢰관계자라 함」「소매치기라」「아직 전동킥보드」「다음의 각 사실」, 원문에 같은 꼴의 값이 둘(「500,000원·200,000원」「112 … 119」). **(4) 풀리지 않은 「다음 각 목의 법률」·「이 중에서」.** 원칙은 판 2.6 그대로 — 모델이 아니라 코드가 대상을 고르고(D2-0437 ⑥), 의심스러우면 문항을 만들지 않고 자리를 건너뛴다.

**고친 것(`qakit` `qk-5`, qagen 전용 — 공용 `gencore.py`·`factcheck.py` 는 손대지 않음).**

*(a) 판례는 법리 구간·법리 문장에서만 후보를 뽑는다*(`precedent_sections`·`case_fact_reason`). 조각 글을 줄 단위로 훑어 머리글(`## 판시사항`·`판결요지`·`참조조문` → 법리 `principle` / `원고`·`피고`·`원심`·`주문`·`사실관계`·`주장` → 사실 `fact` / `이유`·`판단` 및 머리글 없는 조각 → `reason`)과 서술어로 안 끝나는 짧은 번호 줄(「1. 사실관계」「가. 원심의 판단」)로 구간을 나눈다. 사실 구간은 문장째 뺀다. 법리 구간은 당사자·「이 사건」·원심·사건 판단(「수긍이 간다」「본 것은」「…한 사례」)·사건 날짜가 든 문장만 빼고 둔다. **이유 본문(`reason`)은 어느 표지에도 안 걸리고, 과거 서술(「…하였다」)이 아니고, 서술어로 끝나는 문장(법리 서술)만 남긴다** — 표지는 ⓐ 당사자·익명(소외 N·망인·갑/을·「이재○」·○○·甲·「망(亡) 000」) ⓑ 「이 사건」·원심·제1심·상고이유·논지 ⓒ 민사 당사자(원고·피고·청구인…) ⓓ 사실 인정·증거·감정 문장(「증거에 의하면」「소견」「사료된다」「기록에 의하면」「~라고 주장한다」) ⓔ 사건 연도·연월일(판례 인용 「대법원 … 선고 … 판결 참조」와 법령 개정 표시 「(2001. 2. 3. 법률 제6411호로 개정되기 전의 것)」는 뺀 글에서 잼) ⓕ 닫히지 않은 따옴표(남의 말의 일부). 「피고인」「피해자」 같은 역할어는 법리에도 쓰여 **역할어 + 과거 서술·날짜·금액**일 때만 사건 표지로 본다(그래서 판시사항·법리 문장의 「피고인이 부인하는 이상 증거능력을 인정할 수 없다」는 둠). 판례 밖 갈래(교재·논문·매뉴얼)는 구간 없이 같은 문장 특징만 쓴다: 당사자·익명(ⓐ)·「이 사건」·원심(ⓑ, 「제1심」류는 판례에서만)·역할어 + 과거 서술·날짜·금액·연구 참여자(「연구참여자」「면담 대상」「사례 1은」). 법령·행정규칙은 대상 밖(「피고인은 …할 수 있다」가 규정). 값 단위로도: 연구의 표본·결과(「본 연구」「분석 결과」「표본」「응답자」…)가 든 문장의 수치·교재의 연습문제·예제(「구하는 문제」「d 는 30m」「예를 들어」) 수치·`·` 로 나열된 값(「15년·18년·20년」「112·119」)·판례 밖 갈래의 선고·보도자료·회신·발표 날짜와 제목·인용 줄의 연월일(서술 문장의 역사 날짜 「경찰청은 2018. 8. 23. 추진단을 설치하였다」는 둠)·서지 인용 꼴(「Cogent Education, 6(1), 1628409」)·「’21년」의 「21년」 조각·「만일」·「경비과 - 2047」 공문 번호는 후보가 아니다.

*(b) 조각 정답*(`answer_fragment`). 주체·정의·결론 정답이 「…라 함」「…라는」「…라」(`신뢰관계자라 함`·`소매치기라`)·「…하는/하여/하고」 같은 서술·연결 어미로 끝나거나(결론은 온전한 절이라 제외), 「아직」「다음의 각」「또한」 같은 부사·지시어로 시작하면 후보가 아니다. 정의 용어의 정의가 「다음 각 목의 …」 목록에 있으면(`definition_by_list`) 질문만으로 풀 수 없어 후보가 아니다.

*(c) 갈리는 답*(`ambiguous_values`). 같은 문장에서 같은 단위 꼴의 값이 「,」「및」「또는」으로 나란히 서거나, 200자 안에 같은 자릿수 맨숫자(「112」「119」)가 둘 이상이면 구절·값 질문 꼴에서 그 자리를 뺀다(참거짓은 영향 없음 — 한 값만 바꿔도 거짓이 선다).

*(d) 거짓 값 타당성*(`slot_swap_blocked`·`alt_inconsistent`·`sibling_boundary`; `alt_numbers`·`alt_values`·`pick_alt` 가 `at`(구절의 문장 안 위치)·`legal` 을 받음). ① 비율·혈압의 「A/B」와 개수를 나눠 말한 문장(「그 중 하나는 …, 나머지 하나는 …」)의 개수는 바꾸지 않는다. ② 범위(`~`·`-`·`부터`·`내지`, 「N 이상 … M 미만」 두 경계)가 뒤집히거나 「A 중 B」의 크기 순서가 깨지거나 문장의 다른 수와 같아지는(「30일 이내·60일 이내」의 30 → 60) 값은 안 만든다. ③ 알려진 사건·정부의 시작 연도 하한 표(코로나19 2019·메르스 2015·세월호 2014·천안함 2010·이태원 참사 2022·스마트폰 2007·문재인 정부 2017 …)보다 이른 연도는 안 만든다 — 널리 알려진 사실만, 정확한 연도가 아니라 「이보다 이르면 불가능」한 하한. ④ 「’20.12월」 같은 줄임 연도도 문장의 다른 연도로 센다. ⑤ **경계어 바꿈**: 「이내 → 미만」은 경계 한 점 차이라 일상 글에서 같은 뜻으로 읽혀 모든 갈래에서 뺀다. 경계 한 점만 다른 바꿈(이상↔초과·이하↔미만)은 규정이 바로 그 경계인 법령·행정규칙에서만 하고, 그 밖의 갈래는 방향이 반대인 바꿈(이상→미만·이하, 이하→초과·이상 …)만 한다. 같은 문장에 같은 수의 다른 경계 표현이 있거나(「19세 이상 … 19세 미만」) 가까이 다른 경계 표현이 있으면(「10일 이상 30일 미만」) 경계어를 바꾸지 않는다(범주가 겹치거나 빈다).

*(e) 질문·진술 글 검사*(C1 `qg.self_contained`, 법령·행정규칙 제외). 「소외 1」·망인·갑/을·익명(○○)·원고·피고·청구인 등 개별 사건 인물 표지(`individual_case_reference`)와 글에 없는 목록 「다음 각 호·목」(`list_reference`)이 질문·진술에 있으면 탈락. 지시어 표(`unresolved_deixis`)에 「이 중에서·이 가운데」를 더함. 정답 문장에 「다음 각 호·목」이 있으면 `cand_penalty` 순위 벌점 1. 객관식 오답은 정답과 숫자 자릿수가 같은 값만(「2030년·2019년·21년」 섞임 방지). 쉬운 말 피드백에 개별 사건 인물 안내를 더함.

*(f) skill 판 올림.* 판정: `qj-base` 7(자기 완결 fail 예시 — 개별 사건의 사실·연구 참여자·사례·연습문제·「다음 각 목」「이 중에서」; 배울 가치 fail — 선고·보도·회신 날짜·연습문제 수치; 바꾼 값 fail 여섯 꼴; 조각 정답 어미·머리; 같은 꼴 값 둘이면 정답 하나 아님) · `qj-src-precedent` 4(사실관계·원심 사실 인정·당사자 주장은 대상 아님) · `qj-src-kci` 4 · `qj-src-manual` 4 · `qj-src-textbook` 3 · `qj-form-truefalse` 5 · `qj-form-value-question` 4 · `qj-form-span-question` 3. 생성: `qg-base` 4(개별 사건·사례를 묻지 않기·목록 가리키는 말 남기지 않기)·`qg-src-precedent` 4. 판정 프롬프트 `qj-3` 은 그대로. 판정 skill 의 효과는 오프라인으로 못 재므로(모델 호출 필요) 다음 파일럿에서 측정한다.

**실측(㉠ 내가 잰 것 — 감사 파일 재생·파일럿 조각 `pilot-chunks`(승인본)에 옛 `qk-4`·새 `qk-5` 를 돌림, 원격 호출 없음; 재생 시험은 `tools/qagen/tests/test_case_facts.py` 가 감사 판 5 시트로 다시 돌림).** 감사 판 5 qagen 60건 재생(후보 단계·값 바꾸기·갈리는 값·질문 글 검사만 — 판정 skill 몫은 못 잼): **판정 통과·감사 둘 다 결함 18건 중 15건을 새 규칙이 막음**(못 막은 3건 = 질문의 서술어가 정답의 실제 역할과 다른 역할 혼동 1·질문이 정답 하나로 안 좁혀짐 1·「’21년 한 해 동안」 기간 맥락 누락 1 — skill 몫); 판정 탈락·감사 둘 다 결함 27건 중 24건; **감사 둘 다 정상 12건 중 새로 버린 것 0건**; 감사 갈림 3건 중 2건. 이전 감사 보정 재생(보류 시험): 판 3 qagen 둘 다 결함 20/26·둘 다 정상 0/8 새로 버림, 판 4 둘 다 결함 27/38·둘 다 정상 2/18 새로 버림(둘 모두 판 2.6 의 「다른 연도가 같은 문장에 있으면 연도를 안 바꾼다」 규칙(인용 연도 「(정책브리핑, 2025)」)과 판례 조각 속 라벨 줄 「2.전문기술석사학위과정: 2년 이상」(서술어로 안 끝나는 줄)이 걸린 것). **규칙은 판 5 시트를 보며 다듬었으므로(㉠) 위 15/18 은 상한에 가깝다 — 새 파일럿 감사로 다시 재야 한다.** 후보 수(파일럿 조각 370 개 중 500자 이상, 시드 0·조각당 3문항·`DEFAULT_FORMS` 꼴 — 행정규칙은 법령 꼴): 판례 164→23(−86%)·논문 178→150(−16%)·매뉴얼 359→252(−30%)·교재 271→198(−27%)·법령 184→181(−2% — 정의가 「다음 각 목」 목록인 3건)·행정규칙 186→185. 문항 자리: 판례 70→20(자리가 서는 조각 36→15/64)·논문 75→67·매뉴얼 115→99·교재 105→89·법령 88→88·행정규칙 94→94. 판례 후보는 법리 서술(판결요지·법리 문장) 위주로 남는다.
**판 2.9 다르게쓰기 통과율 개선(2026-11-13 — 통과율 44%(297 조각 중 131), 최근 독립 blind 감사에서 판정 통과분의 결함 8%·판정 탈락은 모두 진짜 결함이라 사실 보존 기준은 낮추지 않음, 구현: tool-builder 판 2.9 회차).** 저장된 파일럿(`rephrase-pilot-units.qwen3-5-122b-a10b/cf4bcc1c9530`)의 원인을 가른 뒤 여섯 가지를 한 번에 고침. 진단: 문체별 통과 설명 55·인용+풀이 46·쉬운 말 43·구조 요약 21%, 2차 탈락 94(점검 항목별 사실 빠짐 25·덧붙임 20+구조 덧붙임 22·완곡 18·법률 용어 16), 1차 탈락 주범 숫자 97·조건 41·양태 31·자연스러움 29, 재시도(1차만)가 회복 27%, 2차 탈락은 재시도 없음. **(1) 문체를 아는 판정(프롬프트 `rj-6`·skill `rj-base` 7)**: 판정 사용자 메시지에 `문체:` 줄을 넣고 skill 의 「문체별 허용」 절이 점검 항목 둘(`nothing_added`·`no_added_structure`)에만 허용 범위를 줌 — 구조 요약은 글머리표(`- `)·짧은 소제목이 형식 지시이므로 위반이 아니고 소제목은 원문이 다루는 주제 이름일 때만 덧붙임이 아님(번호 목록을 새로 매기거나 소제목·항목에 원문에 없는 해석·결론·평가·사실이 실리면 그대로 탈락, C1 `rp.structure_added` 가 이 문체를 면제하던 것과 같은 범위), 인용+풀이는 풀이가 인용한 조문을 쉬운 말로 다시 말하기만 하면 덧붙임이 아님(새 조건·예·결론·평가·세기 바뀜은 탈락) — 나머지 열한 항목은 문체와 무관하게 똑같이 엄격. 법령 판정 skill `rj-law-verbatim` 2. **(2) 법령 변종 틀 바꿈(skill `rp-law-quoted-explain` 4)**: 「제N조(제목)는 「…」라고 정한다. 풀이: …」 기계 틀을 버리고 「제N조(제목) 「원문 그대로 인용」 쉽게 말하면 …라는 뜻이다」 꼴로 — 인용은 글자 그대로(`rp.law_verbatim` 불변)·풀이는 인용을 쉬운 말로 다시 말하는 한 문장(새 조건·예·결론 금지)·원문 제목·번호 구조 유지·어체는 원문 한다체. 독립 감사가 이 틀(「라고 정한다」·「풀이:」)을 덧붙인 형식이라 지적한 것을 줄임. **(3) 판정 탈락 되돌림 재시도(파라미터 `c2_retry: bool`, 기본 false)**: `true` 이면 첫 시도가 C1 을 통과하고 2차 판정이 **판정 탈락**(`outcome = fail` — 해석 실패·인용 없음·호출 상한은 글의 결함이 아니므로 제외)이며 그 단위가 아직 재시도를 안 썼으면, 판정이 어긋났다고 낸 점검 항목·이유 코드마다 쉬운 말 고칠 방향(문체별 문안)·판정이 근거로 든 원문 문장(앞에서 N% 지점)·지난 초안·「지적된 곳만 고쳐」를 담은 피드백으로 **한 번** 다시 생성. 재시도 글은 C1 과 **새 2차 판정**(앞 판정을 못 봄)을 거치고, 단위당 생성은 합쳐 2번(C1 재시도를 이미 썼으면 C2 재시도 없음). 재시도 글이 C1 에서 떨어지면 `check_failed{c1}`, 새 판정이 떨어지면 `check_failed{c2}`. 장부: 둘째 시도 줄 `retry_trigger`(c1|c2, 켠 run 만), C2 로 재시도한 단위는 첫 시도 줄에 `c2`(그때의 판정 — 점검 목록 포함, postcheck 가 호출 열쇠까지 확인), measure `rephrase.c2_retry{n, c1_pass, recovered, rate, by_trigger}`(꺼 두면 null), 단위 장부 머리 `harness.retry = "c1_once+c2_once"`. 꺼 두면 정체성(params_hash)·단위 열쇠·장부 바이트가 옛 그대로(`params_for` 가 false 면 키를 지우고 `unit_key` 에도 켠 run 만 `c2_retry` 가 듦). 상태 기계는 공용 `gencore.run_state_machine` 의 선택 인수 `c2_feedback`(None 이면 옛 동작 — qagen 은 안 씀). **(4) 보존 목록(예방)**: `preservation_checklist(extras=True)` 가 원문에서 `rp.hedges`·`rp.legal_terms`·`rp.conditions` 와 **같은 탐지기**로 정도어·완곡 표현·개정·시행 문언·법률 용어·정의한 용어·조건 구절을 뽑아 사용자 메시지의 `<보존 목록>` 에 더함(갈래당 ≤ 8 · 줄당 ≤ 260자 · ≤ 6 줄, 결정적). 머리말에 「목록의 값은 하나도 빠짐없이 글에 쓰고, 목록에 없는 개수·값을 새로 세어 쓰지 않습니다」. 생성 프롬프트 `rp-4`·skill `rp-base` 5(보존 목록 값 빠짐없이·개수 세어 새 수 쓰지 않기·각주·증거 번호·날짜 보존)·구조 요약 skill 3. **(5) 숫자 탈락 분류와 오탐 고침(검사기 `fc-8`)**: 저장된 시도 396개를 옛/새 검사기로 재검사(생성 새로 안 함, 옛 검사기 재현 198/297 = 저장값과 일치) — `rp.numbers` 탈락 97 시도 가운데 **법령 인용+풀이에서 같은 값이 원문보다 더 자주 나오는 것 29**(허용: 원문에 있는 값의 초과분은 새 값이 아님, 원문에 없는 값·빠진 값은 그대로 탈락 · 같은 이유로 `rp.conditions` 의 「both」 갈래는 법령 변종에서 원문의 2배까지 허용), **탐지기 오탐 6**(「2005년 9.8%」를 날짜로 읽음·월·일 범위 밖 날짜·원천의 「2016.?8.?17.」·개정 이력 주석이 40자를 넘음·동그라미 수가 ⑩ 이상이 든 글에서 통째로 값으로 셈·「1)○○동」·「[1] 판시」 번호) 고침, 남은 것은 진짜 결함(원천 번호 작은 수 빠짐 26 · 개수를 세어 새 수를 씀 15 · 날짜·금액 빠짐 9 · 새 구조 번호 4 · 기타 9) — 생성 지침(보존 목록 값 빠짐없이·개수 세지 않기·번호 보존)으로만 줄일 수 있음. 표 위주 조각(`TABLE_HEAVY_SHARE` 0.5)은 숫자 탈락 97 시도 중 4(표 몫 > 0.3)·9(표 > 0) 뿐이라 **문턱은 바꾸지 않음**. **(6) 실측과 효과 추정**: ㉠ 저장된 1차 시도 297개 재검사 — 1차 통과 198 → 207(66.7 → 69.7%), 단위 최종 1차 통과 226 → 242, 새로 탈락하는 시도 0, 숫자 탈락 52 → 37·조건 26 → 22. 예상 채택(옛 문체별 2차 통과율 × 새로 통과한 단위): +약 11(131 → 약 142, 44 → 약 48%). ㉡ 문체를 아는 판정의 상한: 판정 탈락 84 단위 중 점검 항목이 `nothing_added`·`no_added_structure` 뿐인 것 16(구조 요약 12 · 인용+풀이 4) — 구조 요약의 2차 통과율 27% 가 최대 약 64%, 실제는 판정이 허용 범위를 어떻게 읽는지에 달려 새 파일럿으로 잼. ㉢ 되돌림 재시도·새 법령 틀은 새 생성이 필요해 오프라인으로 못 잼(가정: 판정 탈락 약 68 단위의 회복 20~35% → +14~24). 합치면 통과율 약 56~59%(추정, 새 파일럿에서 확인). 형식 변환만으로 본 새 법령 틀의 C1(저장된 인용+풀이 24건의 「풀이:」 를 이어 쓰기로 바꿔 재검사)은 45 → 45 로 같음. 사실 보존 기준(숫자·조건·양태·완곡·법률 용어·인용)은 어느 항목도 느슨해지지 않음 — 느슨해진 곳은 법령 변종의 되풀이 허용(새 값·빠진 값은 그대로 탈락)과 문체가 지시한 형식 허용뿐이며, 둘 다 음성 대조 시험이 진짜 결함이 여전히 탈락함을 고정. 위험: 문체를 아는 판정은 효과를 오프라인으로 못 재므로 **새 파일럿 뒤 독립 blind 감사로 판정 통과분의 결함률(8%)이 오르지 않았는지 확인**(구조 요약 통과분을 따로 표본). 배선(조율자): config `synth.generation.c2_retry: true` → recipe 의 rephrase 단계 params `c2_retry`.

**판 2.10 다르게쓰기 품질 보정(2026-11-13 — 독립 blind 감사 2인이 판 2.9 파일럿의 판정 통과 40건을 다시 읽어 일치 결함 11건(27.5%)을 찾음 — 구조 요약 5/10·법령 인용+풀이 3/10·판정 재시도 회복 1/10·그 밖 2/10, 감사 시트 `work/p3-baseline/audit7`, 구현: tool-builder 판 2.10 회차, 검사기 `fc-8` → `fc-9`).** 판정(2차)이 못 잡은 것을 코드로 막아 「통과 = 사실 보존」을 지키는 회차이고 **기준을 낮춘 것은 없음**(통과율은 내려갈 수 있음). *(a) 구조 요약의 허용을 좁힘.* 전에는 「소제목·항목으로 구조화」였는데 실제로는 문장을 다시 쓰고(「아무런」·「이와 달리 보아」 탈락, 비문)·원문에 없는 해석 소제목(「좌측 공격 대응」)을 달고·단계 표지가 깨지고(「- ### 04」)·개정 이력 표지와 항 번호(⑦~⑫)를 지워 「제7항에 따른」 이 풀리지 않는 글이 통과했다. 이제 **문장은 그대로 두고(순서 바꿈·소제목 아래로 묶기만 허용)** 소제목은 원문의 제목·낱말로만, 이력 표지(`<개정 …>`·`<신설 …>`·`[전문개정 …]`·`[제목개정 …]`)·항 번호(①~)·단계 표지는 지우지 않는다. 결정적 검사 `rp.structured_keep`(항상 켬, 구조 요약 문체만 판정): ① 원문 글자 4-gram(한글·영숫자만)의 94% 이상이 출력에 남음(감사 40건에서 통과 5건 최저 0.969, 다시 쓴 결함 0.47·0.84·0.87·0.92) ② 소제목 낱말이 원문에 있음(낱말 머리 두 글자까지 줄여 찾음·중립 낱말 및·등·관련·사항·내용 허용) ③ 글머리표 뒤에 붙은 제목 표지(「- ### 04」)와 단계 표지 수 줄어듦 ④ 이력 표지·항 번호 수 줄어듦. 판정 skill `rj-base` 8·생성 skill `rp-style-structured-summary` 4 가 같은 말로 고쳐짐. *결과: 이 문체는 사실상 「소제목을 단 원문 복사」에 가깝다* — 저장 파일럿 채택 28건 중 16건이 새로 탈락(57%). 구조 요약을 유지할지는 **결정 대기**. *(b) 법률 용어 갈래(`rp.legal_terms` 확장).* 인용+풀이 꼴은 인용에 원문 낱말이 그대로 남아 글 전체 수로는 바꿈이 안 보이므로 **새로 붙인 「 」 인용 하나 + 그 풀이 한 문장** 짝마다 따로 본다(원문에 이미 있던 「 」 = 법령 이름은 짝 아님): 서로 바꿔 쓰면 안 되는 갈래 — 위촉·임명·선임(·해촉·해임) / 발령·공포·시행 / 경찰청장·시·도경찰청장·그냥 청장 / 지체 없이·즉시 — 의 낱말이 풀이에서 인용에 없는 다른 낱말로 바뀌면 탈락, 글 전체 수로도 원문 낱말이 줄거나 원문에 없던 갈래 낱말이 생기면 탈락(모든 문체). 풀이의 기간이 인용과 다른 단위(30일 이내 → 한 달 안에, 6개월 → 반년, 1년 ↔ 12개월)면 탈락(날짜는 기간이 아님). 법령 인용+풀이는 추가로 ① 인용이 「다만」 단서 바로 앞에서 끝나 단서가 풀이로 나간 것 ② 원문의 개정 이력 표지·항 번호 줄어듦 탈락. *(c) 정도어.* `rp.hedges` 의 「~경우가 많다」 갈래에 「많은 경우에」(대체로와 다른 갈래), 새 갈래 「급작스럽게·급격히·갑자기·급증」(`sudden`)·「점차·서서히·점점」(`gradual`)·「아무런」(`anyneg`). *(d) 전문 용어.* 원문이 ‘ ’·「 」·“ ” 로 묶은 짧은 명사구(2~14자 — 말하는 문장 「…자」·「…다」 꼴은 뺌)는 출력에 남아야 하고, 목록(`TECH_TERMS` — 가시성·억제이론·일상활동이론 …)의 경찰학 전문 용어는 **수**가 줄면 탈락(「경찰의 가시성」→「경찰의 모습」). 목록은 감사에서 찾는 만큼 늘린다. *(e) 측정(㉠ 내가 잰 것).* 오프라인 재생(감사 40건): **일치 결함 11건 중 0건 → 11건** 포착(구조 요약 5/5·법령 인용 3/3·그 밖 3/3), 일치 통과 26건 중 새 탈락 2건(구조 요약 소제목 낱말 규칙 — 「원고의 진료 이력」·「사실관계 및 쟁점」, 설계상 탈락), 의견 갈린 3건 중 1건(P017 — 항 번호·단서) 추가 포착. 저장 파일럿 `rephrase-pilot-units.qwen3-5-122b-a10b/f1fa70958d4f`(채택 185/297 = 62.3%)에 옛 `fc-8` 과 새 `fc-9` 를 같은 입력으로 돌려 **새로 탈락 28건**(구조 요약 16/28 · 법령 인용+풀이 8/32 · 쉬운 말 3/55 · 설명 1/70) — 재시도 없이 보면 채택 157/297 = 52.9%(−9.4%p). 재시도 피드백(`c2_retry`·C1 되돌림)이 일부를 되살리는 몫은 원격 호출 없이는 못 재어 **추정 아님·미측정**. *(f) 시험.* `tools/rephrase/tests/test_fc9.py`(합성 fixture 갈래별 탈락 + 고친 글 통과 음성 대조). 같은 `factcheck.py` 를 qagen 이 바이트 같은 사본으로 가짐(qagen 시험 통과). 남은 한계: 「위 부품을 사용하여 작업하는」 같은 한정어 탈락·「이와 달리 보아」 같은 접속 표현 탈락(구조 요약 밖)·풀이가 인용 조건을 줄이는 것(「하였거나」 줄임)은 결정적 검사가 못 잡고 판정에 맡김.

**판 3.0 CPT 문답 기준 재정의(2026-11-13 — 사람 결정 D2-0464 「모두 추천대로」 + 같은 회차 추가 범위(감사 판 6), 구현: tool-builder, qagen 만; 공용 `gencore.py`·`factcheck.py` 는 손대지 않음).** 근거 [`docs/research/2026-11-13_cpt-qa-strategy-reset.md`](../research/2026-11-13_cpt-qa-strategy-reset.md): 문답의 목적은 **지식 주입·꺼내 쓰기·응용 연습**이지 어려운 문제가 아니다(Physics 3.1 의 지식 추출 — 같은 사실을 여러 꼴로 보고 이름으로 불러 꺼내는 연습). 기준을 둘로 나눈다.

*(a) 엄격 유지 — 틀린 지식을 가르치지 않는다.* 정답 틀림 · 원문에서 도출 불가 · 조건 왜곡 · 참/거짓 표지 오류 · 성립 불가 거짓 값 · 깨진 글은 C1·왕복 답·판정 모두에서 그대로 탈락. *(b) 바꾼 것.* ① 「혼자 서는 질문」→ **「지식을 이름으로 부르는 질문」(`key_named`)**: 법령·행정규칙은 법령 이름 + 조문 번호(조각 글의 `## 제N조` 제목 줄이 있을 때), 그 밖의 갈래는 개념·용어·기관·절차 이름. 이유는 「독자가 못 알아들어서」가 아니라 옆 글을 베끼는 지름길(WRAP++·PIT 위치 결과)을 막고 이름으로 꺼내는 연습이 되게 하려는 것. C1 `qg.key_named`(새 검사 — 법령 이름 몫은 옛 `qg.self_contained` 에서 옮김, 조문 번호·역방향 핵심어 추가)와 판정 점검 항목 `key_named`. ② 「배울 가치」→ **「다시 쓰이는 일반 지식인가」(`general_knowledge`)**: 규칙·정의·요건·절차·기한·예외·주체·기관을 우선하고 개별 사건·문서의 기록(날짜·금액·당사자·번호·쪽수·연구 표본)은 뺌(판 2.6·2.8 의 후보 거름 그대로). 「정답이 뻔한 역할어」는 더 이상 판정 탈락 사유가 아님(쉬움은 결함 아님 — 코드의 순위 벌점만 남김). ③ **모호함(정답이 둘로 읽힘)은 탈락이 아니라 기록**: 판정 점검 목록에서 `single_answer` 를 빼고 판정 출력의 필수 칸 `ambiguous`(기록만)로, 이유 코드 `multiple_answers` 는 qagen 판정 이유 목록(`QJ_REASONS_V3`)에서 뺌(공용 목록은 그대로). 코드 쪽 `ambiguous_values` 도 후보를 거르지 않고 `slot.extra["ambiguous_value"]` 로 표시 → measure `qagen.ambiguous_recorded`. 정답이 맞는지는 왕복 답·판정이 지킴. ④ 어려움·오답 보기의 질은 기준이 아님.

*꼴 — 같은 사실의 묶음(`forms_per_span`, 기본 2, 1~4).* 코드가 고른 사실(정답 구간) 하나마다 문항을 최대 `forms_per_span` 개: 첫 문항 = 옛 꼴 순환이 고른 정방향 꼴, 동반 = ① **역방향 질문**(`reverse_question` — 정의 ↔ 용어: 「…이란 무엇인가」의 답 = 코드가 자른 정의 본문, 주체 ↔ 할 일: 답 = 주체가 하여야 하는 일; 답 구간 상한 60자, 질문에 핵심어를 원문 그대로 써야 함) ② **참거짓**(수치·경계어는 옛 값 바꾸기, 주체·정의 용어는 같은 문서 다른 조각의 같은 종류 값으로 바꿈 — 같은 조각에 이미 있는 값은 안 씀) ③ **응용**(`application`). 동반은 사실의 종류에 맞는 것만 `sha256("comp:<시드>:<사실 id>:<꼴>")` 순으로. 한 사실의 문항은 사실 id(`gen.fact_id` = 첫 문항의 자리 id `<조각 id>@<시작>-<끝>`)와 묶음 순번(`gen.bundle{index,size}`)을 공유하고, 동반 문항의 자리 id 는 `…~<꼴>`. 같은 사실의 서로 다른 꼴은 근접 중복(`qg.dedup`)으로 보지 않음(일부러 같은 사실을 다시 말하므로). `max_items_per_chunk` 의 뜻은 「조각당 **사실** 수 상한」(문항 자리 수 상한 = 그 × `forms_per_span`). 같은 입력·시드로 결정적이고 `forms_per_span = 1` 이면 사실 선정·자리 id 가 옛 동작과 같다.

*응용 꼴(`application`).* 규칙·정의·요건 문장(서술문으로 끝나고 풀리지 않은 지시어·「다음 각 호」가 없는 것 — 판례는 후보가 이미 판시사항·판결요지·법리 문장뿐)에서 모델이 **짧은 상황 두세 문장 + 질문 한 문장**을 씀(일반 인물 「경찰관 A」「운전자」 — 날짜·금액·고유 이름 없이, 규칙을 뒤집거나 보태지 않음). 정답은 코드가 규칙 문장에서 자른 구간(수치·기간·정의 용어·판례 결론, 주체 사실은 「주체가 해야 하는 일」)이고, 판정(`qj-form-application`)은 정답이 **상황이 아니라 규칙에서** 나오는지·상황이 규칙을 뒤집거나 더하지 않는지(`grounded`)를 엄격히 봄. C1 `qg.application_ok`: 두 문장 이상·너무 길지 않음·근거 문장에 없는 날짜·금액·사람 이름(「홍길동 씨」)·원고/피고/망인/소외 없음. 판례의 「법리 → 사실 적용」 응용은 허용(사건 고유값 없이). 법령은 질문에 법령 이름 + 조문 번호(`qg.key_named`).

*지표(통과율은 보조).* `qagen.coverage` 에 사실 덮음 {facts = 생성이 열린 조각의 후보 구간 수, facts_planned, facts_touched, planned_fraction, touched_fraction, touched_of_planned} · `qagen.forms_per_fact`(사실당 꼴 수 분포·여러 꼴이 채택된 사실 수) · `qagen.form_mix`(채택 문항의 꼴 분포) · `qagen.ambiguous_recorded`(판정 `ambiguous`·값 표시, 판정 기록 없음은 따로) · `qagen.candidate_drops`(후보 거름 이유별 수). 순수 계산은 `factmeasure.py`.

*추가 범위 — 감사 판 6 재채점(두 감사자 일치 118/120 → 합의 해로움 24·정상 94, 감사 시트 `work/p3-baseline/audit{4,5}` + 라벨 `audit6`).* 해로운 결함의 큰 몫이 ① 원문 추출이 깨진 문장을 정답·진술 재료로 쓴 것(`broken_text` 13) ② 값이 둘·범위인데 한쪽만 정답으로 고른 것(`wrong_answer`·`fact_distorted`) ③ 모순되는 거짓 값·조각 정답(2.8 이 이미 겨냥) ④ 법령 밖 뜻이 같은 경계어 바꿈. 코드로 막은 것: **(a) 원문 글 품질 문** `qakit.garbled_reason` — 숫자·부호가 흩어짐(`scattered_digits`·`punct_run`)·빈 조문 번호(「제 조의」)·깨진 천 단위(「490,5000원」)·숫자 없는 단위(「약 센티미터」)·한 글자 낱말 줄·떠돌이 자모·여는 괄호만 있는 잘린 문장·접속어로 끝난 문장·개정 이력 꼬리표를 후보 추출에서 문장째 뺌(참거짓 진술도 같은 문장에서 나오므로 함께). 참거짓은 추가로 근거 문장이 **끝맺은 글**이어야 함(`statement_source_ok` — 마침표 없이 잘린 영문 문장 등). **(b) 값 묶음 완전성** `qakit.merge_value_sets` — 같은 문장의 범위(「15~20명」 — 한두 자리 맨숫자라 후보에서 빠진 반대쪽 끝도 글에서 붙임, 「3년 이상 5년 이하」)·나열(「500,000원 또는 200,000원」)은 한 정답(`value_set`)으로 묶고(구간 질문·응용만 받음, 참거짓·4지 제외), 묶은 길이가 30자를 넘으면 구성원 전부를 뺌(옛 「·」 나열 거름은 그대로) — 한쪽만 정답이 되는 일이 없음. **(c)(d)** 2.8 의 거짓 값 타당성·조각 정답·법령 밖 경계어 바꿈은 감사 사례로 다시 확인(시험 `test_cpt_criteria.py`), 새로 새는 것 없음.

*실측(㉠ 내가 잰 것 — 원격 호출 없음; 옛 = 워크트리 시작 커밋 `qk-5`, 새 = `qk-6`).* ① 감사 판 6 재생(합의 24·94): 옛 파이프라인(후보 거름 + C1 + 거짓 값 가드)이 이미 막는 해로운 항목 22/24 → 새 24/24(새로 막는 것: 영문 잘린 진술 Q054·숫자 흩어진 심문 문장 V057), **합의 정상 항목의 새 탈락 0**(옛·새 모두 94 중 53 이 이미 후보·C1·거짓 값 가드에서 빠짐 — 감사 시트는 더 옛 판의 산출이라). 새 두 문을 다른 거름과 따로 감사 문장에 돌리면 (a) 해로운 `broken_text` 13 중 6 을 직접 잡고(정상 쪽 2 — 판례 인용 줄·논문 머리글, 둘 다 연성 결함 있음), (b) 값 묶음에 닿는 해로운 4(V047·Q053·V033·Q046)·정상 2(둘 다 연성 결함). 2.8 의 옛 후보 거름이 가려 이 항목들은 판 2.8 코드로도 이미 후보에서 빠졌음(중복 방어). 연성 결함(지식 이름 없음·일반 지식 아님) 정상 46 중 옛 파이프라인이 이미 39 를 막아(7 남음) 새 판의 오프라인 증분은 0 — `key_named`·`general_knowledge` 의 효과는 판정 skill 이라 파일럿(원격)에서만 잼. ② 파일럿 조각 370(`pilot-chunks` 승인본) 층별 후보·문항 자리 수(`max_items_per_chunk` 3, 현 `qagen.forms`): 후보 804 → 759(−5.6%: 깨진 문장 154 문장·6,051 중 2.5%, 값 묶음 9 건), 문항 자리 363 → 354(층별 kci 67→63·law 88→87·manual 99→97·precedent 20→19·textbook 89→88). `forms_per_span` 2 + 새 꼴(역방향·응용)을 열면 747(kci 72·law 167·manual 169·precedent 25·textbook 143, 행정규칙을 열면 +171), 3 이면 907 — 한 조각 평균 약 2.0·2.5 문항(옛 1.0). 역방향은 정의·주체 사실에만 있어 적음(law 1·manual 8·textbook 9·kci 9). 사실 덮음(`planned_fraction`)은 사실 상한(`max_items_per_chunk` 3)이 낮아 약 47%(354/759) — 올리면 올라감(문항 수도 비례).

**판 2.11 다르게쓰기 다양성(2026-11-13 — 사람 결정 D2-0466, 근거 `docs/research/2026-11-13_rephrase-diversity-for-pretraining.md`, 구현: tool-builder 판 2.11 회차, 검사기 `fc-9` → `fc-10`).** 문제: 파일럿 채택 185건 가운데 공백만 다른 완전 복사가 36건(19.5%)이고 새 2-그램 몫(v1 자) 중앙값이 0.023 이라, 채택되는 재서술의 상당수가 학습 관점에서 원문 반복과 구별되지 않았다(통과율을 올리는 판 개선이 복사를 골라냈다). **(1) 최소 다양성 검사 `rp.diversity`**(다르게쓰기 전용 모듈 `diversity.py`, `fact_checks` 에 `diversity` 를 넣어 켬 — 끄면 c1 표·정체성은 옛 그대로이고 측정·장부 기록만): 재는 글은 **자유 글**(출력에서 「」 인용·마크다운 표 줄·제목 줄·보존 목록 값 어절(숫자·번호·개정 이력 표지·경계어)을 뺀 것). 탈락 = 완전 복사(공백 무시) · 새 2-그램 몫(공백 제거 2-그램 **다중집합 차**, v1 자) < 문체별 하한(설명형·쉬운 말 **0.10** · 구조 요약 **0.08** · 인용 풀이는 인용 밖 풀이 글 **0.15**, 파라미터 `diversity_floor`) · 자유 글과 원문의 어절 5-그램 자카드 > **0.5**(`jaccard_max`). 자유 글이 80자(공백 제외) 미만이면 재지 못함 = `not_applicable`(skip — 탈락도 유효 채택도 아님, 표만 있는 별표 조각). 재시도 되먹임은 원문과 20자 이상 똑같은 구간 상위 3개를 보이고 「문장 구조부터 새로 쓰라」고 하며, 완전 복사는 처음부터 다시 쓰라고 한다(사실 규칙 탈락은 지금처럼 그곳만 고침). **(2) 프롬프트·skill**: `rp-base` 6 에서 「확신이 없는 문장은 원문 가까이」를 지우고 「보존 대상은 글자 그대로·그 밖의 문장은 원문 문장을 그대로 두지 않는다(주어 자리·문장 나눔과 합침·절의 순서·접속어 가운데 하나 이상 바꿈, 20자 이상 이어진 복사는 보존 대상 안에서만)」로 바꿈. 문체를 **하는 일로** 정의: 설명형 = 주제 문장 + 이음말·재배열로 자기 말로 풀기, 쉬운 말 = 더 쉬운 낱말·짧은 문장(독자 목적 문장에 맞춰), 구조 요약 = 소제목(원문 낱말) 아래 도입 문장 + 요건 → 효과 → 예외 → 절차 순 항목, 인용 풀이 = 인용 + 자기 말 풀이 1~3문장. 독자는 라벨이 아니라 **목적 문장**(`독자의 목적:` 줄 — 현장 경찰관 = 현장에서 적용할 때 확인할 순서 / 수험생 = 요건과 예외를 구별해 정리 / 시민 = 자신에게 생기는 일, 새 의무·허용·사실을 만들지 않는다는 금지를 함께)으로 넘김(프롬프트 `rp-5`). few-shot 예시를 새로 써서 **예시 답 자신이 하한을 넘고 모든 C1 을 통과**하도록 하고 시험이 고정(`test_diversity.py`). **(3) n-best(`n_candidates`, 기본 1 → 옛 동작·옛 바이트, 권장 3)**: 단위의 첫 생성 바퀴에서 독립 시드(후보 j 의 호출 배정 글에 `#c{j}`)로 후보를 만들어 C1 을 전부 돌리고, **모든 검사를 통과한 것 가운데 자유 글 새 2-그램 몫이 가장 높은 것**(같으면 자카드가 낮은 것)만 C2 로 보냄. 통과한 후보가 없으면 탈락 검사가 가장 적은 후보가 재시도 피드백이 가리키는 지난 초안. 재시도 논리는 그대로(후보 묶음 = 생성 한 바퀴, 재시도는 단일 생성, 단위당 생성 바퀴 ≤ 2). 장부: 첫 시도 줄의 호출 열쇠에 모든 후보의 호출(고른 후보가 앞)이 들어가 postcheck `calls.keys_resolve` 가 풀고, 단위 줄 `nbest{n, picked, candidates[{cand, call_keys, n_calls, text_sha256, c1_failed, diversity}]}`. **(4) measure**: `rephrase.diversity`(옛 칸 그대로 + 문체별 `free{n, novel_bigram{p10,p50,p90}, jaccard5{…}, exact_copy, floor_met, below_floor, not_applicable}`)·**`rephrase.effective_accept_rate`**(채택이면서 하한 통과 ÷ 생성이 돈 단위 — **판 비교의 주 지표**, 채택률은 보조)·`rephrase.nbest`(후보 0 대 고른 후보의 다양성·C1 통과 단위·후보 전체 호출·출력 토큰·비용 배수). **(5) 하한 미달 장부**: 끝내 하한을 못 넘은 단위는 `check_failed{c1}` + `reasons = ["rp.diversity"]` + 단위 줄 `below_floor: true`, 마지막 시도 글의 측정은 모든 단위 줄 `diversity{status, free_chars, novel, jaccard, exact, floor, jaccard_max, reasons}`(status ∈ ok·below_floor·exact_copy·not_applicable). **mix 는 나중에 배선** — `below_floor` 와 `diversity.status = not_applicable` 단위는 법령·행정규칙은 「틀만 다른 원문 반복」으로, 그 밖은 원문으로 채움(지금은 기록만, 조각 레코드 `flags` 는 types.toml 닫힌 목록이라 그대로).

*실측(㉠ 내가 잰 것, 오프라인 재생 — 원격 호출 없음).* 저장 파일럿 채택분(`rephrase-pilot.qwen3-5-122b-a10b/9195c33b55d8`, 185건/297)을 새 검사로 재면 **하한을 넘는 채택 34건 = 유효 채택률 11.4%**(채택률 62.3% — 조사 문서의 약 10% 와 같은 규모). 문체별(채택 n · 하한 통과 · 하한 미달 · 완전 복사, 새 2-그램 몫 p10/p50/p90, 자카드 p50): 설명형 70·7·52·11, 0/0.022/0.102 · 0.42 / 쉬운 말 55·9·35·11, 0/0.016/0.132 · 0.48 / 구조 요약 28·4·20·4, 0/0.009/0.095 · 0.52 / 인용 풀이 32·14·8·10, 0/0.066/0.325 · 0.22. 완전 복사 36건(19.5%), 재지 못함 0. 원천별 하한 통과: 행정규칙 11/25·법령 3/7·매뉴얼 9/36·KCI 5/37·판례 4/45·교재 2/35. **n=3 의 기대 비용**: 같은 파일럿의 호출 장부에서 첫 시도 생성 칸 토큰 3.35M(전체 13.16M — 판정 6.4M·망침 표본 1.3M 포함)이라 후보 둘을 더하면 **+6.70M 토큰(전체 ×1.51)**, 판정 호출은 단위당 그대로(고른 하나만). 채택 1건당 토큰은 지금 7.1만이라 채택이 같으면 약 10.7만이 되지만 하한을 켜면 분모(유효 채택)가 11% 로 줄므로 **비용 효율은 유효 채택당 토큰으로 봐야 한다** — 새 파일럿에서 잼. 다양성 효과는 프롬프트·예시·되먹임(재생성이 필요해 오프라인으로 못 잼)에 달려 있어 **유효 채택률 개선 폭은 미측정**(조사 문서의 어림: 현재 프롬프트 분포에서 n=3 이면 유효 한 시도 확률 0.06 → 0.17, 프롬프트를 올려야 의미 있음).

**구조 요약의 절충(보고 — 기준은 낮추지 않음).** 판 2.10 `rp.structured_keep`(원문 글자 4-gram 94% 보존)은 문장 경계에 걸친 4-gram 도 세므로 **줄·항목 앞에 라벨을 붙이거나 문장 순서를 크게 바꾸면 경계마다 약 3개씩 줄어** 짧은 글에서 94% 밑으로 떨어진다(예: 「- (요건) …」 라벨을 항목마다 붙이면 0.885, 순서를 바꾸면 0.92). 반면 **소제목 아래 한 줄 도입 문장**(원문 사실만)은 경계 한 곳만 건드려 0.96 을 지키면서 새 2-그램 몫 0.28 을 만든다 — 그래서 skill 은 「구조(묶음·순서)와 도입 문장은 새로, 문장 안의 말은 그대로」로 정의하고 순서 바꿈은 조·항 단위로 한정한다. 하한 0.08 이 **불가능하지는 않다**(예시가 둘 다 통과, 시험으로 고정)고 보지만, 긴 조각에서 기능 순서 재배열을 많이 하면 94% 에 걸린다. 선택지(고르지 않음): (a) 지금대로 둠 — 구조 요약의 유효 채택은 낮고 skill 이 안내하는 도입 문장·조 단위 묶음으로만 달성(추천: 파일럿에서 먼저 재 봄) (b) 94% 를 문장 경계를 빼고 세도록(문장 안 4-gram 만) — 재배열이 자유로워지지만 감사 시트 `audit7` 의 결함 P004(0.865 → 0.948)가 이 검사로는 안 잡힘 — 다른 검사가 못 잡으면 결함 통과 (c) 구조 요약의 하한만 0.05 로 낮춤(사람 결정).

*검사 오탐 보정(`fc-10`, 같은 회차 — 독립 blind 감사 `work/p3-baseline/audit8`).* C1 이 탈락시킨 시도 40건을 사람이 눈가림으로 읽어 **18건이 괜찮은 재서술(거짓 경보)**, 22건이 결함이었다(`labels_A`). 탈락 이유별(검사 · 오탐/진짜): 숫자 8/6 · 자연스러움 7/6 · 인용 문언 2/6 · 조건 2/4 · 양태 1/2 · 법률 용어 1/0 · 덧붙은 구조 1/0 · 정도어 1/0. 거짓 경보 항목마다 검사 상세를 다시 계산해 과한 규칙을 찾았다: **`rp.numbers`** — ① 「구분」(한자 수사 구 + 분)을 9분으로 읽음(구조 요약 소제목 두 건) ② 구조 요약의 소제목이 항목의 날짜를 되풀이(「## 2018년 4월 …」 아래 「- 2018년 4월 …」) ③ 판결문이 같은 금액·기간을 서너 번 되풀이하는데 풀어 쓰며 한두 번 합침 ④ PDF 표를 펴며 칸 사이 공백이 사라진 「956843863691644」를 출력이 칸마다 쓴 「956, 843, …」 → 각각 고침(되풀이 손실 허용은 원문에서 3번 이상 나온 값이 출력에 남고 잃은 수가 절반 이하일 때만 — 두 번 나온 값의 한 번 손실·완전히 사라진 값은 그대로 탈락). **`rp.fluency`** — ① 원문 자체가 두 어체를 섞은 글(면담 기록)을 출력이 따라 섞음 ② 부칙마다 되풀이되는 시행일 조항을 인용+풀이로 옮기며 풀이도 되풀이됨(공백 차이로 원문 되풀이를 못 알아본 것 포함). **덧붙은 구조** — 원문이 앞 문장에 이어 붙인 「### 1) …」 를 출력이 줄로 나눔. **정도어** — 원문이 「정당행위로 판단, 불기소」 로 능동 결론을 말했는데 출력이 「판단되어」. 고치지 않은 것(보고): `rp.fluency` c(기대 어체와 다수가 다름 — 설정 `speech_levels` 위반이라 규칙이 맞음, 인용 풀이가 합니다체로 일관된 두 건) · F004(출력이 원문에 없는 문장을 글 안에서 그대로 두 번 씀 — 감사자가 놓친 진짜 반복으로 판단) · F014(부칙 두 판이 되풀이된 원문의 풀이 중 한 문장이 원문 되풀이 문장과 안 이어짐) · 숫자 F019·F023(날짜 되풀이 한 번 손실·부칙 날짜 표기 바꿈) · 판 2.10 규칙(구조 요약 소제목 낱말 4건·정도어 「아무런」 3→1·법령 인용 문언·조건)은 이번 범위 밖. **감사 재생(검사별 오탐/유지, 같은 입력·옛 코드 대 새 코드)**: 숫자 오탐 8 → 2, 결함 6 → 3(해소된 3건은 숫자 말고도 다른 검사가 여전히 탈락시킴 — 아래), 자연스러움 오탐 7 → 4, 결함 6 → 6, 덧붙은 구조 1 → 0, 정도어 1 → 0. **결함 22건은 모두 여전히 탈락**(음성 대조), 괜찮은 18건 중 7건이 이제 모든 검사를 통과(F002·F011·F020·F025·F031·F034·F040). 판 2.10 통과분 감사 `audit7`(결함 11/11 포착, 의견 갈림 3건): 이번 변경 뒤에도 **11/11** 포착(통과로 바뀐 결함 0). 시험 `tests/test_fc10.py`.
