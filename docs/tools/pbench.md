# pbench — 보존 ID 선고정(`ids`)·평가 묶음과 차단목록(`holdout`) — 지금 계약 판 2(구현됨), 판 3(§16 — 평가 전용 원천의 문항) 문안

> 설계 [`architecture.md`](../design/architecture.md) §4(pbench 행)·§5.1·§8·§10, 결정 D2-0030(봉인 평가)·D2-0031(보존 ID 선고정·split-aware)·D2-0038(판 v0/v0.1/v1)·D2-0061 ②(QA 는 문서·사건 단위로 다시 배정)·D2-0099 ②③(재분할 묶음·정답 위치 균형)·D2-0116 ⑥(판정용 법령 QA 표집 틀)·D2-0125(원천 문서는 막지 않음)·D2-0177(이 회차). 공통 규약은 [`docs/design/vertical-slice.md`](../design/vertical-slice.md)(이하 「공통 §A…」).
>
> **약칭**: ㉠ 직접 잰 것 · ㉡ 원문에서 읽은 것 · ㉢ 남에게 들은 것(옮기지 않고 출처를 적음). **단위** = 보존 쪽으로 배정하는 것 하나(문서 전체 또는 문서 안 항목). **묶음** = 같은 쪽으로 가야 하는 단위들의 연결 성분.
>
> **정본의 갈래**: 기계용 정본은 `tools/pbench/tool.toml`(구현됨 — 처음 초안은 §11)과 types.toml `id_registry`·`eval_suite`·`blocklist`. 값은 config(`holdout.*`·`bench.*`).
>
> **판 2 초안(2026-10-24, spine 정리 회차 — D2-0224)**: §4.3.1 `title_answer`·§10 고정 몫 외삽과 비율 단위·§8 `pbench.blocklist` 갈래·PB-16~22. 구현 회차에 contract_version 2 로 올림(지금 tool.toml 은 판 1 — 올리면 `test_contract_version_matches_code_constant` 가 구현 전까지 1건 실패).
>
> **판 2 마감(2026-10-25, H6 앞 정리 회차 — D2-0230·D2-0231)**: pbench 쪽 구현은 끝났고(tool.toml 판 2), 이 회차는 **소비자 쪽 문안**을 확정합니다 — derive 가 싣는 `title`(derive.md §14.1)·mix 가 받는 `title_answer` 줄(mix.md §13.1)·types.toml `blocklist.enums.derived_kind` 와 `bench_candidates` 의 `title?` 선언(이 회차에 올림). pbench 문안의 바뀐 곳은 §4.3.1 마지막 두 항목·§10 의 `by` 항목과 마지막 항목·PB-23 입니다. pbench **산출물의 내용은 바뀌지 않고**(content_id 불변), 코드는 공유 `_frame.py` 의 선택 인자 하나와 holdout 호출 한 곳만 바뀝니다(§10 `by` 항목).
>
> **상태(2026-10-23 계약 되돌림 3회차 뒤)**: 계약 판 1 — **구현됨**(`tools/pbench/`, 이 문서 끝의 구현 절), 합성 fixture 시험 `tests/vslice/`, 실제 원천 표본 실행(파일럿) 전. 바뀐 결정은 `docs/design/vertical-slice.md` §A12.1·§A12.2.

## 1. 하는 일 — 세로 한 줄 몫(판 1)과 뒤로

| | 판 1(지금) | 뒤로(설계의 나머지) |
|---|---|---|
| `ids` | ingest 법령·판례 문서의 메타데이터·헤딩 구조로 보존 단위를 고르고(시점 분리 판례 · 법령마다 조문 항목 표집), 묶음 키(법원+사건번호·원심 연결·같은 본문 해시)로 이은 연결 성분을 닫아 **id_registry v0** | QA 입력(`qa_jsonl` 의 원천 문항 id·doc_ref·질문 근접중복·지문 해시 — D2-0061 ②·D2-0099 ②), 기출 회차·참조조문 ID 보존분, 직무 판례(참조조문 ID 로) 층, 1-hop 역링크(시점 분리분만 — D2-0125) |
| `holdout` | derive 의 평가 후보를 받아 tier **easy·main** 두 평가 묶음으로 나누고 정답 위치를 균형 배치, **차단목록 v0**(id 층 + 파생 층 = 정규화 문자열 해시) | 본문 의존 보존분(**id_registry v0.1**, v0.1 ⊇ v0 단조 검사), tier **gate_once·final_heldout**(기출 원천 행·census 없으면 봉인 거부 — ingest.md §12.10.2), 경찰시험 기출·사람 저작 QA·외부 벤치 7종의 묶음, few-shot 고정 풀(config `bench.fewshot`), 「선택지만」 기준선, 표본 감사(config `holdout.audit_*`)·문항 카드·Wilson 구간, 파생 층 n-gram·근접 대조(decon), 긴맥락 BPB 셋, `release`(bench_candidates → CaseQA·id_registry v1·차단목록 최종), 거대 성분 경보(Q2-097), `contam_report` |

## 2. 입력과 출력

| 명령 | 소비(역할: 타입) | 산출(역할: 타입) |
|---|---|---|
| `ids` | `text`: text_jsonl, **여럿**(S2 — 판 1 레시피는 ingest `law-text`·`precedent-text`·`admrul-text` — 행정규칙은 보존 규칙이 없어 단위 0 이지만 `registry.json.sources` 에 들어가 그 원천의 정제가 이 판을 받을 수 있게), carries_rights = false(ID·열쇠만 씀) | `id_registry`: id_registry(산출 역할 이름을 소비 역할 `registry` 와 다르게 — 한 도구 안 같은 역할 이름은 spine `load_tool` 이 parent 를 잘못 풂) |
| `holdout` | `candidates`: bench_candidates, 여럿, action `evaluate`, carries_rights = true · `registry`: id_registry(제어, false) · `external`: qa_jsonl, 여럿, 선택, action `evaluate`, true | `suite_easy`·`suite_main`: eval_suite(각 tier 하나 — `access.json`) · `blocklist`: blocklist |

- `id_registry`(ids 산출)의 manifest parents = 입력 text 들(carries_rights = false) → rights = 행위 10개 모두 allow(담긴 것이 ID·열쇠뿐 — 제어 산출물. spine `ceiling_problems` 는 carries_rights 인 parent 가 없으므로 통과).
- `suite_*`·`blocklist` 의 parents = candidates·external(carries) + registry(제어).

## 3. `ids` — 보존 단위 고르기(판 1)

### 3.1 단위와 열쇠

공통 §A7 표. 도구 안 **단위 규칙 표**(`UNIT_RULES`, doc_kind → 단위 열쇠 필드 — doc_kind 이름은 ingest 계약 `docs/tools/ingest.md` §4 의 출력값): `law_main`·`law_addenda`·`law_annex` → `metadata.src.법령키` · `precedent` → `metadata.src.판례정보일련번호`. 표에 없는 doc_kind 의 문서는 단위가 아님(장부 `dropped.not_a_unit_kind`). 필드가 비면 `input_invalid`(ingest 요구 `metadata.source_identity` 가 이미 막는 경우).

### 3.2 보존 규칙(고르는 규칙 — 메타데이터·헤딩 구조만)

| 규칙(reason) | 대상 | 고르는 법 | train_policy |
|---|---|---|---|
| `time_split` | 판례 | `metadata.src.선고일자`(YYYYMMDD 정수)를 먼저 서기로 바꿈 — **연도가 4000 이상이면 단기 연호**로 보고 2333 을 뺌(옛 판례 45건이 4284~4293 년으로 적혀 있음 ㉠ contract-auditor 2026-10-23, 사실표 §1), 바꾼 날짜 ≥ 파라미터 `time_split_after`(config `holdout.recent_precedent_after` = `YYYY-MM` → 그 달 1일). 선고일자가 null 이면 고르지 않고 `pbench.undated` 에, 바꾼 수는 `pbench.dangi_converted` 에 셈. 바꾼 뒤에도 연도가 1900 미만·2100 이상이면 `pbench.date_out_of_range` 에 세고 고르지 않음 | `exclude_doc`(문서째 학습에서 뺌 — D2-0125 의 유일한 문서 단위 제거) |
| `item_sample` | 법령 본문(`law_main`) | 문서의 **적격 조문**(derive.md §3.1 의 `article_eligible` — 같은 판정을 쓰고 두 구현의 결과 동일을 시험 PB-09 가 봄) 가운데 `sha256("holdout:<seed>:<법령키>#<item_key>")` 오름차순 앞 k 개. k = `item_sampling.per_statute`(config `holdout.statute_qa_sampling.per_statute`), **경찰 소관 묶음**의 법령은 k = `item_sampling.police_statute_max`. 경찰 소관 = `metadata.src.소관부처` 를 쉼표로 나눈 값에 `item_sampling.police_ministries`(config `holdout.statute_qa_sampling.police_ministries` — 사람 값, Q2-114, 추천 경찰청만)의 하나가 있음 | `exclude_item`(법령 원문은 학습 쪽에 남음 — 그 조문에서 파생한 학습·평가 기록만 막음) |
| `group_closure` | 위 둘이 고른 단위의 묶음에 함께 든 단위 | §3.3 의 연결 성분 | 고른 단위의 정책을 따름(문서 단위는 `exclude_doc`) |

- 「선택」에는 본문 내용을 쓰지 않습니다 — 조문 목록은 렌더러가 원천 조문 필드로 쓴 헤딩(`## 제N조(…)` 꼴, 변형 포함 — 사실표 `work/research/2026-10-23_vslice_baseline/REPORT.md` §2.1·§2.3)에서 읽는 구조이고, 판시사항 문장은 읽지 않습니다(판시사항 항목은 문서 단위 시점 분리에 딸려 감 — derive 가 그 문서의 항목으로 문항을 지음).
- 시드 `seed`(파라미터, 기본 0 — 도구 기본값이고 resolved_config 에 남음. 보존 집합을 바꾸는 손잡이라 1차 사전 등록에 적힘).
- 원천 문서 정책 `source_doc_policy`(config `holdout.source_doc_policy`, D2-0125): 구현 값 `keep_in_cpt` 만 — 항목 단위는 `exclude_item`, 문서째 빼는 것은 시점 분리 묶음뿐. `remove_held_out`(옛 설계)은 `param_value_not_implemented`.
- 구조 판정(헤딩·「삭제」로 시작하는 조 본문)은 메타데이터 단계(v0, D2-0038)의 「선택은 메타데이터로만」과 같은 층으로 봅니다 — 렌더러가 원천 조문 필드(조 번호·제목·삭제 표시)로 쓴 구조를 읽을 뿐 문장 뜻을 판정하지 않음(조 본문의 「삭제」는 원천의 삭제 조문 표기 그대로).

### 3.3 묶음(연결 성분) — config `holdout.regroup_unit` 의 판 1 해석

간선(같은 묶음으로 잇는 것):
1. `doc_id` — 같은 단위 열쇠의 문서들(법령 본문·부칙·별표는 법령키로 한 단위).
2. `case_key` — 판례끼리: **법원명 + 정규화 사건번호**가 같음(사건번호 문자열을 쉼표로 나눠 각각; 정규화 = NFC·공백 제거). 원심판결 구간(렌더 `### 원심판결`)의 「법원 + 사건번호」가 코퍼스의 다른 판례와 **법원까지 같을 때만** 이음(같은 번호 다른 법원은 거름 — 사실표 §3). 연관판결 사슬(「법원,사건번호,N심-…」)도 같은 규칙. 구간·사슬의 파싱 규칙은 사실표의 측정 스크립트(`scripts/research/2026-10-23_vslice/` — 사실표 §7 이 가리키는 자리)를 직접 확인하고 도구 안 정규식으로 고정, 실패 꼴은 measure(`pbench.case_links{linked, court_mismatch, not_in_corpus, unparsed}`).
3. `context_hash` — 문서끼리: ingest 가 적은 `metadata.triage.dup_group`(제목 줄을 뺀 본문 해시)이 같음. 별표 사본이 서로 다른 법령에 걸침(사실표 §3 — 제목 포함 해시로 세면 거짓 0).
4. `question_near_dup` — QA 입력이 있을 때만(판 1 해당 없음).

- 묶음은 **문서 단위끼리만** 잇습니다. 항목 단위(`item:<doc>#<조>`)는 자기 하나가 묶음이고 문서 묶음으로 번지지 않음 — 번지면 항목 보존이 법령 원문 전체를 보존 쪽으로 끌고 감(D2-0125 위반). 판 1 에서 법령 문서는 `time_split` 대상이 아니므로 문서 간선 3(별표 사본)은 판례끼리에만 실제로 작동하고, 법령 쪽은 measure 로만 셉니다(`pbench.groups.context_hash_edges`).
- 성분 id = 성분 안 **단위 열쇠 값**(공통 §A7 — 법령키·판례정보일련번호 그대로, 문서 id·`doc:` 접두가 아님)의 코드포인트 최솟값 `group:<열쇠>`(예 `group:990001` — 파생, 순번 없음, D2-0189 ②). 원천 사이 단위 열쇠가 겹치면 묶음 이름이 섞이므로 precheck `inputs.unit_keys_disjoint`(`input_invalid`)가 막음(지금 원천은 자릿수가 달라 겹치지 않음). 성분 크기 분포를 `pbench.groups.size_hist` 로.

### 3.4 출력 꼴

types.toml `id_registry`. `registry.json.version = "v0"`, `purpose = "wiring"`(세로 한 줄 배선 판 — 사전 등록할 판정용 v0 가 아님. 판정용 판은 사람이 보존 규칙을 확정한 뒤 `purpose = "study"` 로 새로 냄), `rules_version = 1`, `regroup_keys` = 실제로 쓴 키(판 1: `doc_id`·`case_key`·`context_hash`), `sources` = 입력 문서의 source 값 전부(단위 0 인 원천 포함), `counts` = reason 별 단위 수.

## 4. `holdout` — 평가 묶음과 차단목록(판 1)

### 4.1 문항 받기

- 후보 문항마다 `item.units_registered`(registry 의 단위·묶음과 맞음)를 다시 봄(입력 경계 검사). 같은 문항 id 가 두 입력에 있으면 `input_invalid`.
- `external`(선택): ingest `qa_jsonl` 가운데 `kind = choice`·`exclude_reason = null`·provenance 등급 `human`(qa_jsonl `metadata.origin_method = human` — K8, D2-0084·0089)인 레코드만. 그 밖(kind·exclude·origin)은 `dropped.<사유>` 로 셈. 지문이 있는 문항(`context_mode ≠ none`)은 판 1 렌더가 지문을 붙이지 않으므로 그 입력 전체를 `input_invalid` 로 거부(지문 없는 벤치 산출물만 이 갈래 — D2-0189 ⑪). 외부 문항은 **tier main 에만**, 보기 순서는 원천 그대로(`position_rule = source` — 공개 배치를 바꾸지 않음; 위치 편향은 eval 의 보기 순환이 다룸).

### 4.2 tier 나누기와 정답 위치

- **판 1 tier 는 easy·main 둘뿐**(파라미터 `tiers` 의 구현 값). gate_once·final_heldout 을 주면 `param_value_not_implemented`(공통 §A12 VL-08) — 판정용 시험의 구성은 사람 결정(D2-0096·0102)이고 기출 원천 행·census 가 먼저.
- 묶음(group_id)마다 `sha256("tier:<seed>:<group_id>")` 의 첫 바이트 < 256 × `easy_share` 이면 easy, 아니면 main(같은 묶음은 같은 tier). `easy_share` = 도구 기본값 0.5(세부 구현값 — 판 1 의 easy 는 「정답 BPB」 채점이라 main 의 정확도와 문항을 나눠 씀).
- **정답 위치 균형**(config `bench.mcq_position = balanced_cyclic` 의 배치 몫, D2-0099 ③): tier·과제마다 문항을 id 순으로 놓고 i 번째 문항의 정답 자리를 `i mod k`(k = 보기 수)로 옮김 — 정답 보기만 그 자리로 옮기고 나머지 보기는 상대 순서를 지킴(`key` = 섞기 전 자리 표지는 보존). 「순환」 채점은 eval 몫.
- **노출 표지**(D2-0125 ⑤ — 문항마다 질문 노출·근거 원문 노출): `exposure = {question: "blocked", source_text: …}` — 조문 번호 맞히기 = `in_training`(법령 원문은 CPT 에 있음 → 「원천 지식 습득」), 판시사항 극성 = `held_out`(시점 분리 묶음 문서라 원문째 학습 밖 → 「보지 않은 사건」), 외부 문항 = `external`(question = `unknown` — 외부 공개 문항이라 베이스 모델 노출은 모름). 규칙: 단위 train_policy 가 exclude_doc 이면 held_out, exclude_item 이면 in_training. eval 이 이 표지별로 나눠 집계함(eval.md §3 ⑤).
- 문항 `reviewed_by` = null(판 1 — 규칙 파생, 사람 검수 전). 「사람이 검수하기 전의 라벨은 평가셋으로 쓰지 않음」(설계 §5.3 `pmodel label`)은 **판정용**(gate_once) 이야기이고, 판 1 의 easy·main 은 배선 시험용 개발 평가입니다 — suite.json 에 `purpose = "wiring"` 을 적어 보고서가 판정 근거로 쓰지 못하게 함.

### 4.3 차단목록 v0

- **id 층**: registry 의 단위 전부 `{unit_id, doc_id, item_key, train_policy}`.
- **파생 층**: 두 tier·외부 문항 전부에 대해 `kind = question` 열쇠 `sha256(norm(question))` 와 `kind = question_answer` 열쇠 `sha256(norm(question) + "␞" + norm(answer.text))`.
- **정규화 `norm` 판 1**(`norm_version = "norm-1"`): NFC → `str.casefold()` → 유니코드 공백(`str.isspace`) 전부 지움 → 유니코드 범주 P*(문장부호) 글자 지움. 소비자(mix)는 같은 함수의 사본을 갖고(두 사본의 결과 동일은 시험 PB-10), 모르는 `norm_version` 이면 거부(types `blocklist.norm_declared`).
- 막는 것은 **학습 기록(평문화한 과제)** 입니다. 원천 문서(법령·판례 원문)는 파생 층으로 막지 않습니다(D2-0125) — 문서째 막는 것은 id 층의 `exclude_doc` 뿐.

#### 4.3.1 판 2 — 제목 + 정답 열쇠 `title_answer`(평행 법령 누출, 공통 §A14.1 V2-09 · D2-0224)

- **왜**: 보존 조문 문항과 **다른 법령**의 학습 기록이 「조문 제목 → 정답 조 번호」가 같은 경우가 있습니다(예: 경찰수사규칙 ↔ 해양경찰수사규칙, 정형 공단법들 — 파일럿 D7, `work/research/2026-10-23_vslice_pilot/sibling_*.json`). `question`·`question_answer` 열쇠는 질문 문자열 전체(법령 이름이 든 틀)를 해시하므로 법령 이름 하나만 달라도 열쇠가 갈려 못 잡습니다.
- **열쇠**: 파생 층에 `kind = title_answer` 줄을 더함 — `key = "sha256:" + sha256("title_answer" + "␞" + norm(title) + "␞" + norm(answer.text))`(UTF-8). `norm` 은 위 `norm-1` 그대로(정규화 함수를 바꾸지 않으므로 `norm_version` 은 `norm-1` 유지). 앞머리 `"title_answer␞"` 는 같은 문자열을 해시하는 다른 kind 열쇠와 섞이지 않게 하는 갈래 표지입니다.
- **법령 이름을 빼는 법 = 구조로**: 열쇠 재료에 **질문 문자열을 쓰지 않습니다.** `title` 은 생산자(derive)가 문항을 지을 때 쓴 조문 제목을 **따로 적은 필드**에서 읽습니다(법령 이름은 그 필드에 처음부터 없음). 질문 틀(「…」에서 「…」을(를) 정한 조문은 무엇입니까?)에서 「」 조각을 떼는 정규식은 쓰지 않습니다 — 틀이 바뀌면 조용히 0 이 되는 휴리스틱이라(v1 교훈 — 정규화 한 글자가 쓰는 쪽과 읽는 쪽에서 갈리면 차단이 0, 판정자는 원천·생산자가 적은 필드를 먼저). 입력 자리: `bench_candidates` 문항의 선택 필드 `title`(**확정 2026-10-25 — D2-0230**: 비지 않은 NFC 문자열, 제목이 정답의 단서인 과제 = 조문 번호 맞히기만 값을 가지고 나머지 과제는 **키 자체가 없음** — null·빈 글을 쓰지 않음). 정의는 derive.md §14.1, 선언은 types.toml `bench_candidates.record` 의 `title?`. pbench 는 키가 없거나 빈 글이면 「제목 없음」(아래 `without_title`)으로 셈 — 이 처리는 이미 구현되어 있음.
- **어느 문항에**: 두 tier·외부 문항 중 `title` 이 비지 않은 문항만. `title` 이 없거나 null 인 문항은 이 열쇠를 만들지 않고 `pbench.blocklist.without_title{<task>: n}` 에 셈(조용히 0 이 되지 않게 — 과제별 수를 보고서가 봄).
- **같은 열쇠**: 지금 규칙 그대로 — 같은 열쇠는 한 줄(가장 작은 item_id), 겹친 수는 `key_collisions`. 평행 법령의 두 평가 문항이 같은 제목·정답이면 열쇠 한 줄로 모임(정상).
- **`blocklist.json.key_rule`**: `title_answer` 줄이 하나 이상이면 지금 글 뒤에 ` | sha256('title_answer␞' + norm(title) + '␞' + norm(answer.text))` 를 붙이고, 없으면 **지금 글 그대로**.
- **기존 열쇠를 바꾸지 않음(추가만)**: `norm-1` 함수·`question`·`question_answer` 열쇠의 계산은 그대로이고, `title` 이 없는 입력(판 1 derive 의 후보 — 지금 모두)에서는 `title_answer` 줄이 0 이고 `key_rule` 도 그대로라 **차단목록의 내용 파일(`blocklist.json`·`ids/`·`derived/`) 바이트가 판 1 과 같습니다**(PB-19). 다만 **content_id 는 바뀝니다** — content_id 에 드는 resolved_config 본문에 `contract_version` 이 적히므로(판 2), pbench 산출물 넷(registry·suite 둘·blocklist — ㉠ 2026-10-24 output/pbench 4)이 한 번 새 content_id 가 되고 하류(derive_bench·mix·cpt·eval)가 한 번 낡음이 됩니다(spine 키 규칙은 그대로 — spine.md §5.18.0).
- **생산자 검사의 kind 목록은 이 판에서 넓힘**: pbench 자기 사후 검사도 파생 층 kind 를 닫힌 목록으로 봅니다(㉠ `tools/pbench/src/pmodel_pbench/typechecks.py:165` `DERIVED_KINDS`, 954행). 판 2 는 이 목록에 `title_answer` 를 더하고, 이 파일은 derive 와 **바이트 같은 공유 사본**이라(시험 `tools/pbench/tests/test_pbench_unit.py:34-38`) derive 사본도 같은 회차에 같게 고침(derive 는 차단목록을 읽지 않으므로 행동 무변경, 소스 digest 만 바뀌어 derive 단계가 한 번 다시 돎 — 내용·contract_version 이 같아 content_id 같음).
- **소비자 쪽 문안(확정 2026-10-25, D2-0230)**: mix 가 이 열쇠로 학습 기록을 빼는 일은 mix.md §13.1, 그 재료인 학습 기록 `meta.qa.title` 은 derive.md §14.1, 닫힌 목록은 types.toml `blocklist.enums.derived_kind`(= `question`·`question_answer`·`title_answer`). 지금 mix 는 `kind ∉ {question, question_answer}` 인 줄을 경계 검사 실패로 거부합니다(㉠ `tools/mix/src/pmodel_mix/typechecks.py:594-598`) — mix 판 2 가 이 거부를 풉니다.
- **순서 제약(구현 회차가 지킬 것 — 어기면 사슬이 한 번 깨짐)**: ① **닫힌 목록 세 사본과 types.toml 은 한 커밋**: pbench·derive 공유 `typechecks.py` 의 `DERIVED_KINDS`(이 판에서 이미 세 값 — 바이트 같은 공유 사본), mix `typechecks.py` 의 같은 목록(지금 두 값), types.toml `blocklist.enums.derived_kind`(이 회차에 올림). 사본이 표와 다르면 시험 PB-23(pbench·derive)·MX-10(mix)이 잡음. ② **mix 판 2 가 derive 판 2 보다 먼저 또는 같은 커밋**: derive 판 2 의 후보가 `title` 을 싣는 순간부터 pbench holdout 이 `title_answer` 줄을 만들고, 판 1 mix 는 그 차단목록을 입력 경계 검사에서 거부함. 지금 사슬은 derive 판 1 후보(제목 없음)라 줄 0 이므로 먼저 들어간 pbench 판 2 는 안전함. ③ **사슬 다시 돌리는 순서**: `derive_bench`(판 2) → `holdout` → `derive_train`(판 2) → `tiny_mix`(판 2) → 이하 GPU 단계. 이전 산출물은 content_id 가 달라져 다시 만들어짐 — 표본 산출물뿐이라 허용(사람 지시). ④ pbench 의 `contract_version`·tool.toml 은 이 회차에 바뀌지 않음(산출물 내용 불변 — 코드는 §10 `by` 항목의 한 줄만).

### 4.4 외부 벤치 갈래 — ingest 어댑터 안건(조율자 회차 결정 대기, 공통 §A14 ③)

추천 어댑터 `bench_kbl`(ingest 판 8 후보 — 지금 ingest src 동결): sources.toml `bench_kbl` 행의 `location` 중 지식 7과제 파일(판 1 표본은 `kbl_legal_concept_qa_v0.1.json` 5지·`kbl_statute_hallucination_qa_v0.1.json` 4지 — 사실표 §4 추천을 직접 확인)을 읽어:

| 원천 필드 | qa_jsonl |
|---|---|
| `question` | `prompt.question`(NFC — 원천에 NFC 위반 문항이 있음 ㉢ 사실표 §4) |
| `A`…`E`(있는 것만, 순서대로) | `prompt.options[{text, src_pos}]` |
| `label`(지식·추론) / `gt`(변호사시험) | `answer.choice_index`·`answer.text`. 「정답없음」 등 보기 밖 값은 `triage.flags = [answer_not_in_options]`, exclude |
| `doc-id`(`doc_id` 도) | `metadata.src_item_id` |
| 파일 이름 줄기 | `metadata.subset` |
| — | `kind = choice`, `context_mode = none`, `doc_ref = null`, `metadata.origin_method = human`(행 값), rights = 행 값(evaluate·store allow, train deny) |

> **2026-10-30 갱신(D2-0264)**: 어댑터는 원천 이름 없는 `bench_items` 하나로 바뀜(ingest 계약 판 13 문안 — `docs/tools/ingest.md` §18). 위 표와 달라지는 것: `metadata.subset` = 파일 경로(확장자 뺌, 「파일 이름 줄기」 아님), `src_item_id` = `<경로>:<위치>`, 변호사시험 정답 열 `gt`·지식 `label` 같은 대응, 추론 4과제는 지문 문서가 있어 이 갈래의 「지문 있는 입력 전체 거부」에 걸림(문항 Q 꼴 회차에서 기록 단위 처리로). 보존 ID 쪽은 §16.

KCL MCQA 는 KBL 변호사시험과 질문·보기가 겹쳐(사실표 §4 — 283/283) 같이 쓰면 이중 집계라 판 1 갈래에 넣지 않습니다. 어댑터가 생기면 레시피 `holdout` run 에 `external: ["art://ingest/bench-kbl-qa@approved"]` 를 더하고, 외부 문항은 `suite_main` 에 들어갑니다(사람 저작·평가 전용 — tier main 만).

## 5. 파라미터(계약 판 1)

pydantic `pmodel_pbench.params:IdsParams`·`HoldoutParams`(명령마다 모델 하나 — 하나의 `params_model` 은 명령으로 갈래하는 판별 합집합 `PbenchParams` 로 둠, 필드 `command` 없이 키 집합으로 가름. 구현자가 고름 — 생성 표는 합집합의 표).

| 이름 | 명령 | 꼴 | 필수·기본 | 출처 | 뜻 |
|---|---|---|---|---|---|
| `text` | ids | `[{ref, content_id, path}]` ≥ 1 | 필수 | spine(consumes, S2) | §2 |
| `time_split_after` | ids | `YYYY-MM` 문자열 | 필수 | config `holdout.recent_precedent_after` | §3.2 |
| `item_sampling` | ids | `{per_statute: int ≥ 0, police_statute_max: int ≥ 0, police_ministries: [str]}` | 필수 | config `holdout.statute_qa_sampling` | §3.2 |
| `source_doc_policy` | ids | enum `keep_in_cpt`·`remove_held_out` | 필수 | config `holdout.source_doc_policy` | 구현 값 `keep_in_cpt`(§3.2) |
| `regroup_keys` | ids | `[enum doc_id·case_key·context_hash·question_near_dup]` | 필수 | config `holdout.regroup_unit` | §3.3. 구현 값 = 앞 셋(넷째는 QA 입력이 없으면 해당 없음으로 통과, QA 입력이 있으면 `param_value_not_implemented`) |
| `seed` | 둘 다 | int ≥ 0 | 0 | 도구 기본값 | §3.2·§4.2 |
| `candidates` | holdout | `[{ref, content_id, path}]` ≥ 1 | 필수 | spine | §2 |
| `registry` | holdout | `{ref, content_id, path}` | 필수 | spine | |
| `external` | holdout | `[{ref, content_id, path}]` | `[]` | spine | §4.4 |
| `tiers` | holdout | `[enum easy·main·gate_once·final_heldout]` | `["easy", "main"]` | 도구 기본값 | 구현 값 easy·main |
| `easy_share` | holdout | 0 ≤ float ≤ 1 | 0.5 | 도구 기본값 | §4.2 |
| `position` | holdout | enum `balanced_cyclic`·`random_once`·`pride` | 필수 | config `bench.mcq_position` | 구현 값 `balanced_cyclic`(배치 몫) |
| `limit` | 둘 다 | int ≥ 1 \| null | null | spine(`--limit`) | 공통 §A3 |
| `log_level` | 둘 다 | enum | `info` | — | cache_ignore |

## 6. 시작 전 검사(precheck)

공통 §A5 + 아래. `inputs.boundary_recheck` 는 text_jsonl·bench_candidates·id_registry·qa_jsonl 의 checks ∪ requires 전수.

| 항목 | 명령 | 내용 | 오류 |
|---|---|---|---|
| `inputs.one_source_each` | ids | 입력마다 문서의 `source` 가 하나(원천을 섞은 산출물 거부)이고 입력끼리 원천이 겹치지 않음 | `input_invalid` |
| `inputs.unit_fields` | ids | 단위 규칙 표의 필드가 모든 해당 문서에 있음 | `input_invalid` |
| `inputs.registry_version` | holdout | registry 가 v0 이고 candidates 의 parents 에 같은 registry content_id | `input_invalid`(「평가 후보가 다른 보존 ID 판으로 만들어짐」) |
| `params.unit_rules_match_sources` | ids | 단위 규칙 표의 필드가 입력 문서의 `metadata.src` 에 있고(필드 이름의 정본은 sources.toml `id_fields` — 같은 이름인지는 대조 시험 PB-13), 표에 없는 doc_kind 는 장부에 셈 | `input_invalid` |
| `inputs.external_kind` | holdout | external 이 qa_jsonl 이고 그 원천 행의 권리가 evaluate ≠ deny | `rights_action_denied`·`input_invalid` |
| `params.tiers_implemented` | holdout | tiers ⊆ {easy, main} | `param_value_not_implemented` |
| `edges.none` | — | 해당 없음(토크나이저 무관) | — |

## 7. 사후 검사(postcheck)

- `id_registry`: types `id_registry` checks 전부 + `pbench.selection_recheck`(resolved_config 와 입력으로 고르기를 다시 해 단위 집합이 같음) · `pbench.groups_recheck`(연결 성분을 다시 이어 같음) · `pbench.ledger_closure` · `pbench.no_absolute_paths` · 공통 셋.
- `suite_easy`·`suite_main`: types `eval_suite` checks ∪ requires + `pbench.tier_split_recheck`(묶음 → tier 다시 계산) · `pbench.position_balance`(tier·과제마다 정답 자리별 수의 최대−최소 ≤ 1, 외부 문항 제외) · `pbench.items_from_candidates`(문항 = 후보 ∪ 외부 − 셈한 제외, 정답 동일) · `pbench.ledger_closure` · 공통 셋.
- `blocklist`: types `blocklist` checks ∪ requires + `pbench.blocklist_covers`(파생 층 = 두 묶음 문항 수 × 2 열쇠 + 제목이 있는 문항 수(판 2 `title_answer` — §4.3.1) − 겹친 열쇠, id 층 = registry 단위 수) · 공통 셋.

## 8. measures 와 손실 장부

| measure | 명령 | 뜻 |
|---|---|---|
| `pbench.units` | ids | `{by_reason{<reason>: n}, by_source{<source>: n}, by_policy{…}}` |
| `pbench.undated` | ids | 선고일자 null 이라 시점 판정을 못 한 판례 수 |
| `pbench.dangi_converted` · `pbench.date_out_of_range` | ids | 단기 연호로 보고 서기로 바꾼 수 · 바꾼 뒤에도 범위 밖이라 고르지 않은 수(§3.2) |
| `pbench.police_stratum` | ids | `{statutes, items}` — 경찰 소관 묶음 법령 수·고른 항목 수 |
| `pbench.case_links` | ids | §3.3 의 연결 결과 |
| `pbench.groups` | ids | `{components, multi_unit, size_hist{1, 2, 3–5, 6–10, >10}, context_hash_edges}` |
| `pbench.suite` | holdout | tier·과제별 `{n, position_counts[]}` |
| `pbench.blocklist` | holdout | `{ids, derived, key_collisions}` — 판 2 에 `by_kind{question, question_answer, title_answer}`·`without_title{<task>: n}`(§4.3.1) |
| `pbench.ledger` | 둘 다 | 공통 §A4 — ids 단위 = 문서(`in` 문서 → `out` 보존 단위에 든 문서 + `dropped{not_a_unit_kind, not_selected}`), holdout 단위 = 문항(`dropped{external_not_choice, external_not_human, external_excluded, duplicate_id}`) |
| `pbench.sample` · `pbench.extrapolated_full` · `pbench.wall_seconds` · `pbench.peak_rss_mb` | 둘 다 | 공통 §A3(ids 의 sample 에 `floor_added`) |

## 9. 오류

공통 §A5 + `param_value_not_implemented`(tiers·regroup_keys·QA 입력). recovery 예: `input_invalid`(registry_version) = 「평가 후보를 지금 보존 ID 판(id-registry-v0)으로 다시 만듭니다 — `pmodel run derive_bench`」.

## 10. 표본 실행

**판 2 — 외삽의 고정 몫과 비율의 단위(공통 §A14.1 V2-03·V2-04 의 pbench 몫, D2-0224)**: 판 1 의 외삽은 표본 크기와 무관한 몫(입력 전체 읽기·단위 열쇠 뽑기·묶음 그래프)까지 비율로 곱해 부풀었습니다(㉡ `work/vslice/pilot/final1/output/pbench/id-registry-v0/01e4626a3367/measures.json` — 도구 시간 131.843초를 ratio 973.89 로 곱해 128,400.5초·메모리 577,356.1 MB; `work/research/2026-10-23_vslice_pilot/scale_fit.json` `points.ids` — 표본 단위 154·1,501·6,001 에서 도구 시간 132.6·132.5·132.9초). 원인은 도구 셈입니다(spine 은 셈하지 않음 — spine.md §5.18.4). 판 2:

- **고정 몫을 따로 잼**: `extrapolated_full` 에 `fixed_seconds`(프로세스 시작부터 **표본을 고른 직후**까지 — ids: 입력 전체 읽기·단위 열쇠·묶음 그래프·`take_sample` 끝; holdout: 입력 읽기 끝. 입력이 표본이라 비율을 이어받는 실행(`inherited = true`)은 입력을 읽기 시작하기 전까지 — 입력 읽기도 표본 크기에 비례하므로)와 `fixed_rss_mb`(그 시점의 프로세스 최대 메모리)를 더함.
- **셈**: `wall_seconds = fixed_seconds + (표본 시간 − fixed_seconds) × ratio`. 메모리(holds_units) = `fixed_rss_mb + (표본 peak − fixed_rss_mb) × ratio` — 판 1 의 `base_rss_mb` 자리를 `fixed_rss_mb` 가 대신하고 `base_rss_mb` 는 기록만. 어느 값도 표본에서 잰 값보다 작지 않음.
- **비율의 단위(V2-04)**: ids 의 `ratio` = 입력 가운데 **ids 가 고르는 단위 종류**(법령키·판례정보일련번호 — §3.1)의 전체 수 ÷ 표본에 든 그 단위 수. 단위가 아닌 종류의 문서(판 1 의 행정규칙 — `not_a_unit_kind`)는 분자에 넣지 않음. `basis.by` = `"단위"`(ratio 의 셈 단위 — 공통 §A3 동결 구현 표의 두 칸을 하나로). holdout 은 스스로 고른 비율이면 지금 그대로 `by = "후보 묶음"`, **비율을 이어받는 실행(`inherited = true` — 표본 사슬의 보통 경우)이면 `by` 도 상류의 `by` 를 이어받음**(2026-10-25 보강, D2-0231 — 이어받은 비율은 상류 단위의 비율인데 이름만 「후보 묶음」이면 하류(mix·eval)가 그 이름을 그대로 베껴 화면에 틀린 단위가 보임. 파일럿 ㉡ `output/eval/*/measures.json` 에서 `by: 문항` 에 ratio 2296 — 그 ratio 는 문서 수의 비율). 구현은 공유 `_frame.sample_measures` 의 선택 인자 `by_from_upstream`(기본 꺼짐)을 holdout 호출만 켜는 것 — ids 는 상류가 없어 해당 없음(PB-16~22 는 그대로 통과해야 하고, 이어받는 holdout 의 `basis.by` 단언 PB-24 를 더함).
- **공유 사본**: 이 셈이 있는 `_frame.py` 는 derive 와 바이트 같은 사본입니다(시험 `tools/pbench/tests/test_pbench_unit.py:34-38`). 그래서 두 사본을 같은 회차에 같게 고치되, 고정 몫 시각은 **선택 인자**(주지 않으면 판 1 셈 그대로)로 두어 derive 의 외삽 행동은 바뀌지 않게 합니다 — derive 는 소스 digest 만 바뀌어 한 번 다시 돎(내용·contract_version 같아 content_id 같음). derive·prep·mix·eval 의 고정 몫 적용은 각 도구 계약(derive.md §14.2·prep.md §16·mix.md §13.2·eval.md §13)과 공통 §A3 판 2 에 확정(2026-10-25, D2-0231) — 시작 시각 기준은 이 도구와 같은 꼴(도구 `main()` 첫 줄의 단조 시계 = `<도구>.wall_seconds` 의 t0).

공통 §A3. ids 의 표본은 입력마다 단위 해시 순 앞 N + **보존 바닥**(시점 분리·항목 표집 규칙마다 ≥ 1 단위). 경찰 소관 묶음을 표본에서도 지나게 하려면 `item_sample` 의 바닥이 경찰 소관 법령 하나도 더함(바닥 규칙의 「규칙마다」에 「경찰 소관 묶음」을 한 갈래로 셈 — 사실표 §5 의 「법령@20 에 경찰 소관 0」).

## 11. tool.toml 초안(구현자가 패키지와 함께 만듦)

```toml
[tool]
name = "pbench"
version = "0.1.0"
contract_version = 1
determinism = "deterministic"
seeded = false
image = "pmodel/data-cpu"
entry = "pmodel_pbench.cli:main"
precheck = "pmodel_pbench.checks:precheck"
postcheck = "pmodel_pbench.checks:postcheck"
params_model = "pmodel_pbench.params:PbenchParams"
commands = ["ids", "holdout"]          # ids = 설계의 `holdout --ids-only`, holdout = 본 holdout(판 1 은 tier easy·main) — D2-0177 ③
dev_commands = ["postcheck", "toolspec"]
network = false
cache_ignore = ["log_level"]

[run]
protocol = 1

[source]
include = ["tools/pbench/src"]

[engines.builtin]
image = "pmodel/data-cpu"

[[consumes]]
type = "text_jsonl"
role = "text"
required = true
commands = ["ids"]                    # 명령별 consumes(spine 요구 S4 — 구현됨, D2-0189 ⑤)
many = true                           # spine 요구 S2
carries_rights = false

[[consumes]]
type = "bench_candidates"
role = "candidates"
required = true
commands = ["holdout"]
many = true
carries_rights = true
action = "evaluate"

[[consumes]]
type = "id_registry"
role = "registry"
required = true
commands = ["holdout"]
carries_rights = false

[[consumes]]
type = "qa_jsonl"
role = "external"
required = false
commands = ["holdout"]
many = true
carries_rights = true
action = "evaluate"

[[produces]]
type = "id_registry"
role = "id_registry"
commands = ["ids"]
provenance_class = "derived"
parents = [{ role = "text", from = "text", carries_rights = false }]
postcheck = ["layout.unit_shards", "jsonl.parse_utf8", "unit.required_fields", "unit.id_unique", "unit.order_by_id", "unit.enums",
             "registry.header", "group.closed", "pbench.selection_recheck", "pbench.groups_recheck", "pbench.ledger_closure",
             "pbench.no_absolute_paths", "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[[produces]]
type = "eval_suite"
role = "suite_easy"
commands = ["holdout"]
provenance_class = "derived"
parents = [{ role = "candidates", from = "candidates", carries_rights = true },
           { role = "external", from = "external", carries_rights = true, optional = true },
           { role = "registry", from = "registry", carries_rights = false }]
postcheck = ["layout.item_shards", "jsonl.parse_utf8", "item.required_fields", "item.id_unique", "item.order_by_id", "text.nfc",
             "item.enums", "item.answer_in_options", "item.answer_not_in_prompt", "suite.header", "access.tier_present",
             "pbench.tier_split_recheck", "pbench.position_balance", "pbench.items_from_candidates", "pbench.ledger_closure",
             "pbench.no_absolute_paths", "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[[produces]]
type = "eval_suite"
role = "suite_main"
commands = ["holdout"]
provenance_class = "derived"
parents = [{ role = "candidates", from = "candidates", carries_rights = true },
           { role = "external", from = "external", carries_rights = true, optional = true },
           { role = "registry", from = "registry", carries_rights = false }]
postcheck = ["layout.item_shards", "jsonl.parse_utf8", "item.required_fields", "item.id_unique", "item.order_by_id", "text.nfc",
             "item.enums", "item.answer_in_options", "item.answer_not_in_prompt", "suite.header", "access.tier_present",
             "pbench.tier_split_recheck", "pbench.position_balance", "pbench.items_from_candidates", "pbench.ledger_closure",
             "pbench.no_absolute_paths", "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[[produces]]
type = "blocklist"
role = "blocklist"
commands = ["holdout"]
provenance_class = "derived"
parents = [{ role = "candidates", from = "candidates", carries_rights = true },
           { role = "external", from = "external", carries_rights = true, optional = true },
           { role = "registry", from = "registry", carries_rights = false }]
postcheck = ["layout.blocklist_shards", "jsonl.parse_utf8", "entry.required_fields", "entry.order_by_key", "blocklist.header",
             "blocklist.norm_declared", "pbench.blocklist_covers", "pbench.no_absolute_paths",
             "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[precheck]
items = ["params.outdated", "params.schema", "params.implemented", "params.tiers_implemented", "inputs.manifest", "inputs.not_sample",
         "inputs.boundary_recheck", "inputs.one_source_each", "inputs.unit_fields", "params.unit_rules_match_sources", "inputs.registry_version", "inputs.external_kind",
         "upstream.revoked", "rights.evaluate_allowed", "output.dir_writable", "output.by_key"]

[measures]
names = ["pbench.units", "pbench.undated", "pbench.dangi_converted", "pbench.date_out_of_range", "pbench.police_stratum", "pbench.case_links", "pbench.groups", "pbench.suite",
         "pbench.blocklist", "pbench.ledger", "pbench.sample", "pbench.extrapolated_full", "pbench.wall_seconds", "pbench.peak_rss_mb"]
# 명령마다 해당 없는 measure 는 null(재지 않음)

[errors]   # 공통 §A5 의 이름 + param_value_not_implemented — 문구는 이 문서 §9

[smoke]
max_seconds = 30
network = false
```

- `[parameters]` 는 생성물(§5 표가 문안).
- 명령별 필수 입력은 `[[consumes]].commands`(spine 요구 S4 — 구현됨)로 선언 — 처음 초안의 「required = false 로 두고 precheck 가 봄」 우회를 대체(D2-0189 ⑤).

## 12. 레시피 배선

`recipes/police/recipe.yaml` 블록 「세로 한 줄」의 `holdout_ids`·`holdout`(공통 §A10).

## 13. 수용 시험(PB)

| # | 시험 | 음성 대조 |
|---|---|---|
| PB-01 | fixture: 기준일 이후 판례 2 → `time_split` 단위 2, 그 원심(같은 법원)·같은 본문 해시 판례 → `group_closure`, 같은 번호 **다른 법원** 판례는 묶이지 않음 | 법원 대조를 끈 구현(시험 분기) → 다른 법원 판례가 묶여 시험이 잡음 |
| PB-02 | 법령마다 `per_statute` 항목, 경찰 소관(소관부처 = 경찰청) 법령은 `police_statute_max` 항목 | 소관부처를 「해양경찰청」으로 바꾼 fixture → 그 법령은 per_statute 만(Q2-114 잠정) |
| PB-03 | 항목 단위가 문서 묶음으로 번지지 않음 — 보존 항목이 있는 법령의 본문 문서는 registry 에 `exclude_doc` 으로 없음 | 별표 사본(같은 dup_group)을 가진 두 법령 → 둘 다 exclude_doc 이 되지 않음 |
| PB-04 | 같은 입력 두 번 → registry·suite·blocklist content_id 같음, seed 를 바꾸면 항목 표집이 달라짐 | — |
| PB-05 | tier 분할: 같은 group_id 의 문항은 같은 tier, easy ∩ main = ∅ | 묶음 하나를 두 tier 에 걸치게 고친 suite → `pbench.tier_split_recheck` 실패 |
| PB-06 | 정답 위치 균형: tier·과제마다 자리별 수 차 ≤ 1, `key` 보존 | 위치를 모두 A 로 둔 suite → `pbench.position_balance` 실패 |
| PB-07 | `tiers = [gate_once]` → `param_value_not_implemented`(끝 코드 2, manifest 없음) | — |
| PB-08 | evaluate = deny 인 후보 → `rights_action_denied`, spine plan 도 실행 전 거부 | allow 로 되돌리면 통과 |
| PB-09 | 적격 조문 판정 `article_eligible` 의 pbench 구현과 derive 구현이 fixture 전 조문에서 같은 답 | 한쪽만 범용 제목 목록을 바꾼 사본 → 시험이 차이를 잡음 |
| PB-10 | `norm-1` 정규화의 pbench 사본과 mix 사본이 fixture 문자열(공백·전각 문장부호·NFD 입력 포함)에서 같은 열쇠 | 한쪽만 casefold 를 뺀 사본 → 차이를 잡음 |
| PB-11 | 표본(`--limit 1`)에서도 시점 분리·항목 표집·경찰 소관 갈래가 각각 ≥ 1(보존 바닥), `floor_added` 에 셈 | 바닥 규칙을 끈 구현 → 시점 분리 0 을 잡음 |
| PB-12 | registry v0 와 다른 registry 로 만든 후보 → holdout `inputs.registry_version` 거부 | — |
| PB-13 | 단위 규칙 표(`UNIT_RULES`)의 doc_kind → 필드가 sources.toml 의 그 원천 `id_fields` 에 있는 이름(두 사본 대조) | 표의 필드 이름을 바꾼 사본 → 시험이 잡음 |
| PB-14 | 단기 연호 판례(선고일자 4290xxxx) → 서기 1957 로 바뀌어 시점 분리 아님, `dangi_converted` = 1 | 바꾸기를 끈 구현 → 옛 판례가 time_split 으로 잡혀 시험이 잡음 |
| PB-15 | 노출 표지: 조문 문항 `in_training`, 극성 문항 `held_out`, 외부 문항 `external` | — |
| PB-16 | **(판 2)** `title_answer` 양성: 「경찰수사규칙」·「해양경찰수사규칙」의 두 후보가 `title` 「수사의 개시」·정답 「제18조」가 같으면 `title_answer` 열쇠가 같고(질문 문자열은 법령 이름이 달라 `question`·`question_answer` 는 다름), 파생 층에 그 열쇠가 한 줄(`key_collisions` += 1) | 질문 문자열에서 열쇠를 지은 대역(법령 이름 포함) → 두 열쇠가 달라 잡음 |
| PB-17 | **(판 2)** `title_answer` 음성: `title` 이 다르면(「수사의 개시」 ↔ 「수사의 종결」, 정답 같음) 다른 열쇠, 정답이 다르면(제목 같음) 다른 열쇠, 같은 문항의 `title_answer` ≠ `question_answer`(갈래 표지) | 갈래 표지를 뺀 대역에 `norm(title)+"␞"+norm(answer)` 와 같은 질문·정답을 주면 두 kind 의 열쇠가 겹쳐 잡음 |
| PB-18 | **(판 2)** `title` 이 null·없는 문항 → `title_answer` 줄 없음, `pbench.blocklist.without_title` 에 과제별로 셈 | 없는 제목을 빈 글로 해시하는 대역 → `sha256('title_answer␞␞…')` 꼴 줄이 생겨 잡음 |
| PB-19 | **(판 2) 추가만**: `title` 이 없는 판 1 후보로 만든 차단목록 → 내용 파일(`blocklist.json`·`ids/`·`derived/`)이 판 1 구현 산출물과 **파일마다 바이트 같음**(content_id 비교가 아님 — 판 올림으로 resolved_config 가 달라 content_id 는 다름), `norm_version = norm-1` | `title` 이 없어도 `key_rule` 을 늘 바꾸는 대역 → `blocklist.json` 바이트가 달라 잡음 |
| PB-20 | **(판 2) 고정 몫 외삽**: 시계를 주입한 단위 시험 — `fixed_seconds = 100`, 표본 시간 101, ratio 1000 → `wall_seconds = 1100`; 메모리 `fixed_rss_mb = 500`, 표본 peak 501 → 1,500 | 판 1 셈(표본 시간 × ratio = 101,000) → 단언이 잡음 |
| PB-21 | **(판 2) 비율 단위**: 행정규칙 문서(단위 아님)가 든 입력 → `units_in`·ratio 의 분자에 행정규칙이 없고 `basis.by = "단위"` | 행정규칙을 분자에 센 대역 → ratio 가 달라 잡음 |
| PB-22 | **(판 2, 파일럿 — data-engineer, CI 밖)** 실제 원천에서 `--limit 50` 과 `--limit 2000` 의 외삽 시간이 서로 2배 안(판 1 은 ㉡ 129,106.6초 대 3,320.8초 — `scale_fit.json`) | — |
| PB-23 | **(판 2 소비자 사본)** 파생 층 kind 닫힌 목록의 pbench·derive 공유 사본(`DERIVED_KINDS`)이 types.toml `blocklist.enums.derived_kind` 와 같은 값·같은 순서(mix 사본은 MX-10) | 사본에서 `title_answer` 를 뺀 대역(또는 types 에 없는 kind 를 더한 대역) → 시험이 차이를 잡음 |
| PB-24 | **(판 2 보강)** 입력이 표본이라 비율을 이어받는 holdout 의 `holdout.extrapolated_full.basis.by` = 상류 산출물의 `basis.by`(여러 입력이면 최대 비율을 낸 입력의 것), 스스로 고른 비율이면 `"후보 묶음"` | `by` 를 늘 `"후보 묶음"` 으로 쓰는 판 1 대역 → 상류가 `"문서"` 일 때 잡힘 |

## 14. 선행 연구 비교

가장 가까운 것: Lewis et al.(EACL 2021 — 시험 질문의 근접 패러프레이즈 겹침)·Sainz et al.(Findings EMNLP 2023 — 지침·원문·주석 오염 구분), 시점 분리는 LiveBench(ICLR 2025). 같은 점: 통제 단위를 원천 문서가 아니라 「문항과 그 변형」으로(D2-0125), 시점 분리. 다른 점: 묶음을 법원+사건번호·원심 연결·본문 해시의 연결 성분으로 닫고, 문항 보존(원문은 학습)과 문서 보존(시점 분리)을 한 장부의 두 정책으로 둠. 판 1 은 정규화 문자열 일치만이라 근접 패러프레이즈 차단(decon·n-gram)은 주장하지 않음. 정본 `docs/research/2026-10-22_related-work-by-stage.md` §2.

## 15. 구현 지시(tool-builder)

- 자리 `tools/pbench/`(공통 §A1 꼴), 이미지 data-cpu, 의존 pydantic·zstandard. 명령 `ids`·`holdout`. 루트 workspace members 에 추가.
- v1 선독(D2-0054): `dsm/pipeline/stages/s04_evalset/`·`dsm/pipeline/dsm_core/blocklist.py`(읽기만) — 가져올 것은 차단목록 2층 꼴, 버릴 것은 「제목 휴리스틱으로 보존분 고르기」.
- 원심판결·연관판결 파싱은 사실표 측정 스크립트의 꼴을 직접 확인해 정규식 상수로(실패 꼴 measure).
- `article_eligible`·`norm` 은 derive·mix 와 같은 문안 — 대조 시험 PB-09·PB-10(test-engineer).
- fixture: 공통 §A12 의 vslice fixture.

## 16. 계약 판 3 — 평가 전용 원천의 문항을 보존 ID 로(`ids` 의 `qa` 입력, 문안 2026-10-30 — 구현 대기)

> 근거: 사람 결정 D2-0263, 문안 D2-0264(설계 범위 안 — 새 사람 값 없음). 계획 P1 「보존 ID 선고정 … QA 도 입력」(`docs/plan/rebuild-plan.md` P1 표)의 평가 전용 원천 몫. 학습 허용 QA 원천(115·019·MRC 등)의 보존 규칙은 이 판 밖(다음 판 — 그 원천의 문서·사건 단위 배정).
> **이 목록이 「평가용 목록 고정」입니다**: 승인된 `id-registry-eval-v0` 하나가 평가 문항 전부(경찰시험 기출 두 행 + 외부 벤치 7행)의 id·원천·묶음을 고정하고, `registry.json.inputs` 가 그 문항을 담은 ingest qa 산출물의 content_id 를 고정합니다. AI Hub 17종·경찰 문서 반입(나 — 백서·죄명 예규·학술지 3종, DOAJ 는 이번 묶음 밖)의 전체 실행 전에 승인하고, 학습 자료와의 겹침 검사(정제 단계 — open.md Q2-132 ①)가 이것을 입력으로 받습니다.

### 16.1 누가·어떤 꼴로 — 이미 정해진 것을 따름

- **생산자 = pbench `ids`**(계획의 `holdout --ids-only` — D2-0177 ③), **꼴 = types.toml `id_registry`**(설계 §6.9 R 꼴). ingest 가 아님 — ingest 는 원천마다 따로 돌고(권리가 산출물 단위), 원천을 넘는 묶음(같은 문항이 두 벤치에 — KCL MCQA 283 이 KBL 변호사시험과 겹침 ㉡ §4.4)은 여러 원천을 함께 보는 쪽만 지을 수 있음.
- **배선 판과 따로 냄**: 레시피 `holdout_ids` 에 run `eval` 을 더해 출력 `id-registry-eval-v0`. 지금의 `id-registry-v0`(법령·판례 — 배선 판)과 섞지 않는 까닭: 그 판을 받는 prep·derive·mix 의 보존 ID 사본(닫힌 목록 — pbench 사본까지 넷)이 새 kind 를 모름 — 섞으면 세 도구가 실행 전에 거부. 사람이 법령·판례 보존 규칙(Q2-114 등)을 확정해 판정용(`purpose = study`) 판을 낼 때 text·qa 를 한 run 으로 모으고, 이 판의 단위는 그대로 들어감(단조 — v0.1 ⊇ v0 와 같은 규칙).

### 16.2 입력과 단위

- **새 consumes**: `qa` — `qa_jsonl`, 여럿(S2), 선택, 명령 `ids`, `carries_rights = false`(산출에 문항 글이 없음 — id·묶음만). `text` 도 선택으로 바꾸고 「`text`·`qa` 가운데 하나 이상」을 precheck 가 봄.
- **평가 전용만**: qa 입력마다 manifest 권리 `train = deny` 이고 `evaluate ∈ {allow, poc_only}` 여야 함(새 precheck `inputs.qa_eval_only` → 아니면 `input_invalid` 「학습 허용 QA 원천의 보존 규칙은 다음 판」). 원천 이름이 아니라 권리로 가름.
- **단위**: 입력 기록 **전부**(`exclude_reason` 이 있는 것도 — 학습 자료에 그 글이 들면 똑같이 겹침) → `kind = record`, `unit_id = "record:<기록 id>"`, `doc_id` = 기록 id, `item_key = null`, `source` = 기록 원천, `train_policy = exclude_item`(그 문항과 같은 글·그 문항에서 파생한 기록을 막음 — 원천은 원래 학습 금지).
- **선언한 제외**(ingest 판 15 — `docs/tools/ingest.md` §21, 사람 결정 D2-0273): 원천 행 `record_exclusions` 로 뺀 기록은 qa 산출물에 없으므로 단위가 되지 않음(따로 거르지 않음 — 「입력 기록 전부」 그대로). 목록이 바뀌면 KBL qa 산출물이 새로 생기고 이 목록도 새 판으로 다시 승인.
- **사유**: `final_reserve` = 원천이 파라미터 `final_heldout_sources`(config `holdout.final_heldout_sources` — 사람 결정 D2-0116 ③·D2-0199 ①·D2-0208 의 옮김: 경찰시험 2026 시행분)에 듦, 그 밖 `eval_source`. 문항 단위 tier(gate·tune·few-shot 풀 — config `holdout.polqa_split`)는 `holdout` 이 나눔(이 판 아님).

### 16.3 묶음(평가 문항끼리)

- **네 묶음 키(config `holdout.regroup_unit`)를 기록에 어떻게** — 평가 전용 원천의 기록은 모두 보존 쪽이라 네 키가 지키려는 「같은 묶음은 같은 쪽」은 이미 지켜짐. 그래서 판 3 은 성분을 **기록으로 남기는 데까지**만 하고, 평가 안 분할(gate·tune)에 네 키를 모두 적용하는 일은 tier 를 실제로 나누는 `holdout` 판(v0.1)에서 함. 키마다: `doc_id`(config 뜻 = 원천 문서 id) → 기록의 지문 문서(`doc_ref.doc_id`)가 같은 기록끼리 — 판 13 산출은 기록마다 자기 지문이라 간선 0 · `case_key` → 기록에 사건 키가 없어 적용 안 함 · `context_hash` → 판 3 은 적용 안 함(지문 본문은 qa 의 parent 인 text 산출물에 있고, 같은 원천 안에서 쓰면 템플릿 벤치의 공유 지문으로 다른 문항이 뭉침 — KoBBQ; v0.1 에서 원천 사이만으로) · `question_near_dup` → 아래 r1·r2. 적용하지 않은 키는 measure `pbench.qa_units.keys_not_applied` 에 적음.
- 간선 r1 = 같은 원천 안 같은 `group_id`(ingest 가 지은 묶음 — 질문 + 지문 + 보기의 정확 일치, ingest.md §18.3 ⑩). `question_near_dup` 의 「같은 원천 안 정확 일치」 층.
- 간선 r2 = **원천이 다른** 두 기록의 문항 열쇠가 같음: `sha256(N(질문 또는 지시) + "\x1e" + "\x1f".join(정렬한 N(보기 글)))`, N = NFC → 유니코드 공백 전부 지움. 질문·지시가 빈 기록은 열쇠 없음. 같은 원천 안에는 r2 를 쓰지 않음(템플릿 벤치 — 줄기·보기가 같고 지문만 다른 문항이 원천 안에 많음; 원천 안 묶음은 r1). `question_near_dup` 의 「원천 사이 정규화 일치」 층. **MinHash 근접(D2-0117 ⑤ 「밴드·행·임계 등록」)은 holdout v0.1** — 까닭은 위(평가 안 분할에만 영향).
- 기록 단위는 법령·판례 문서 단위와 잇지 않음(이 판). 성분 id 규칙은 §3.3 그대로(`group:<단위 열쇠 최솟값>` — 기록이면 기록 id).

### 16.4 registry.json·measure·검사

- `registry.json`: `sources` += qa 입력 원천, `inputs` += `{role: "qa", content_id}`, `counts` += `eval_source`·`final_reserve`. **`purpose`: qa 만 입력인 run(이 `eval` run) = `study`** — 단위가 사람이 정한 권리·쓰임(평가 전용 행 — D2-0169 ①·D2-0199 ①·D2-0208)만으로 정해져 1차 사전 등록의 평가 문항 목록이 될 수 있음. text 가 입력에 있으면 지금처럼 `wiring`(text 쪽 보존 규칙은 사람 확정 전 — Q2-114 등). `registry.header` 검사는 그대로(purpose 닫힌 목록 안).
- measure: `pbench.units` 에 `by_kind{doc, item, record}`·by_reason 두 값, 새 `pbench.qa_units` = `{by_source{<원천>: {records, excluded}}, cross_source_edges, multi_source_components, largest_component, keys_not_applied[]}`(ids — qa 입력이 없으면 null). `pbench.ledger` ids 단위에 기록 몫(`in` 기록 = `out` 단위 — 버리는 기록 없음).
- precheck: `inputs.qa_eval_only`(위), `inputs.final_sources_wired`(`final_heldout_sources` ⊆ qa 입력 원천 — 아니면 `input_missing` 「최종 보존 후보 원천의 qa 산출물이 입력에 없음」), `inputs.one_source_each`·`inputs.unit_keys_disjoint`·`inputs.boundary_recheck` 는 qa 입력에도. text 쪽 필수 파라미터(`time_split_after`·`item_sampling`·`source_doc_policy`)는 「text 입력이 있을 때 필수」로.
- postcheck: `pbench.selection_recheck`·`pbench.groups_recheck` 가 qa 몫까지 다시 지어 같음, 새 `pbench.records_cover_inputs`(입력 기록 id 마다 단위 정확히 하나).
- 표본: `--limit N` 은 qa 입력에도 「입력마다 단위 열쇠 해시 순 앞 N + 묶음 바닥」(§10). 입력이 표본이면 표본으로만(공통 §A3).

### 16.5 선언 변경 — 파일별

| 파일 | 언제 | 무엇 |
|---|---|---|
| types.toml `id_registry` | **구현 커밋**(사본 넷과 같은 커밋 — 지금 바꾸면 사본 대조 시험이 깨짐, 2026-10-30 감사 RP37 로 되돌림) | `enums.kind` += `record`, `enums.reason` += `eval_source`·`final_reserve`, 주석(kind = record 의 필드 규칙, `unit.required_fields` 의 「kind ∈ {doc, record} ⇔ item_key = null」) |
| config `holdout.final_heldout_sources` | **지금 적용** | `[polqa_v1_heldout]` — 읽는 도구 없음(이 판 구현 대기) |
| `recipes/police/recipe.yaml` | 지금은 주석 블록 · 구현 커밋이 풂 | `holdout_ids` 에 run `eval`(consumes `qa` = 9행 qa 산출물 `@approved`, params `final_heldout_sources`·`regroup_keys`, outputs `id_registry: id-registry-eval-v0`, `enabled_by: sources.use.polqa_v1`) |
| `tools/pbench/tool.toml` | 구현 커밋 | `contract_version` 2 → 3, `[[consumes]]` qa(위 16.2) · text `required = false`, `[parameters]` `qa`·`final_heldout_sources`(생성물), precheck 둘, postcheck 하나, measure 하나·주석 |
| 공유 경계 검사 `typechecks.py` 의 `_check_qa`(사본 넷 — pbench·derive·prep·mix, 바이트 같음 시험) | 구현 커밋((가) 구현 회차 — D2-0272) | qa 입력의 경계 재검사(`inputs.boundary_recheck`)가 판 13 기록을 받게: ① `qa.doc_ref_resolves`·`qa.embedded_context_role` 은 **그 qa 산출물의 manifest parents 중 role text 산출물**의 문서로 풂(평가 기록의 지문 문서 — pbench 는 그 text 를 consumes 로 선언하지 않고 경계 검사에서만 읽음, 산출에 싣지 않음) ② `qa.source_identity` 는 resolved_config 의 `qa_id_fields` 를 **하위(subset)별로**(subset = all 만 보던 것을 넓힘 — 하위 하나에만 ID 열이 있는 원천, ingest.md §18.3 ⑤). 없으면 지문 있는 평가 기록(기출·KBL 추론·KoBBQ)과 하위별 ID 원천(KoSimpleQA)이 실행 전에 거부됨 |
| 보존 ID 사본 넷 | 구현 커밋(types.toml 과 같은 커밋) | `tools/pbench/src/pmodel_pbench/typechecks.py`·`tools/derive/src/pmodel_derive/typechecks.py`(바이트 같은 사본)·`tools/prep/src/pmodel_prep/typechecks.py`·`tools/mix/src/pmodel_mix/typechecks.py` 의 `UNIT_KINDS`·`UNIT_REASONS` |

- **기존 산출물**: 배선 판 `id-registry-v0` 은 바이트가 같지만 계약 판이 바뀌어 다시 셈(세로 한 줄 표본 — CPU 분 단위). 하류 승인은 그대로 쓰임(`requires` 불변).
- **시험(test-engineer)**: PB-30 qa 만 입력·text 만 입력·둘 다(배선 판 바이트 불변) · PB-31 `train = allow` qa 입력 → `input_invalid` · PB-32 원천 사이 같은 문항 → 한 성분, 같은 원천 템플릿 문항 → 따로 · PB-33 `final_heldout_sources` 원천 기록 = `final_reserve`, 입력에 없으면 `input_missing` · PB-34 제외 기록도 단위 · PB-35 사본 넷이 types.toml 과 같음 · PB-36 실데이터: 단위 수 = 9행 기록 합(ingest.md §18.1), KCL MCQA ↔ KBL 변호사시험 성분 수 보고.
- **영향받는 도구**: pbench(위), derive·prep·mix(사본만 — 새 kind 를 받는 일은 각 도구가 이 판을 소비할 때), spine 없음.
