# pbench — 보존 ID 선고정(`ids`)·평가 묶음과 차단목록(`holdout`) — 지금 계약 판은 [`tools/pbench/tool.toml`](../../tools/pbench/tool.toml) 의 `contract_version` 이 정본(판 3 = §16 평가 전용 원천의 문항, 판 4 = §17 연구용 보존 목록 — 둘 다 구현됨)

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
> **계약 판 6 문안(2026-11-12 — 구현 대기, §20)**: 봉인 시험 묶음 0.1판 — 명령 `overlap`(근접 중복 실측 표)·`final`(사람 저작 봉인 묶음 셋 + id_registry v0.1 + 차단목록 v0.1 + 겹침 보고)·`final_gen`(생성 갈래 봉인 묶음 + 문항 단위 차단목록, 사람 저작 봉인과 시점 분리), 사람 표본 감사 없음(D2-0447), 생성 문항 혼합(D2-0445·D2-0446). 지금 tool.toml 은 판 5 그대로.
>
> **P3 계약 안건(2026-11-06, 사람 결정 D2-0384)**: 길이 적응 근접 중복·기출 줄기 + 보기·시점 기준 = 모델 공개일·탐침은 참고 열·작동특성 등록·누출 통제 무작위 배정·새 오염 경로 둘 — §18(문안만, 구현 대기). 사람 지시 D2-0385: 기출 포함·평가 문항 자동 생성은 상당한 주의 — §18.10.
>
> **상태(2026-10-23 계약 되돌림 3회차 뒤)**: 계약 판 1 — **구현됨**(`tools/pbench/`, 이 문서 끝의 구현 절), 합성 fixture 시험 `tests/vslice/`, 실제 원천 표본 실행(파일럿) 전. 바뀐 결정은 `docs/design/vertical-slice.md` §A12.1·§A12.2.

## 1. 하는 일 — 세로 한 줄 몫(판 1)과 뒤로

| | 판 1(지금) | 뒤로(설계의 나머지) |
|---|---|---|
| `ids` | ingest 법령·판례 문서의 메타데이터·헤딩 구조로 보존 단위를 고르고(시점 분리 판례 · 법령마다 조문 항목 표집), 묶음 키(법원+사건번호·원심 연결·같은 본문 해시)로 이은 연결 성분을 닫아 **id_registry v0** | QA 입력(`qa_jsonl` 의 원천 문항 id·doc_ref·질문 근접중복·지문 해시 — D2-0061 ②·D2-0099 ②), 기출 회차·참조조문 ID 보존분, 직무 판례(참조조문 ID 로) 층, 1-hop 역링크(시점 분리분만 — D2-0125) |
| `holdout` | derive 의 평가 후보를 받아 tier **easy·main** 두 평가 묶음으로 나누고 정답 위치를 균형 배치, **차단목록 v0**(id 층 + 파생 층 = 정규화 문자열 해시) | 본문 의존 보존분(**id_registry v0.1**, v0.1 ⊇ v0 단조 검사), tier **final_aux·final_heldout**(기출 원천 행·census 없으면 봉인 거부 — ingest.md §12.10.2; **D2-0428: 옛 이름 gate_once → final_aux(최종 보조 묶음) — §18.13**), 경찰시험 기출·사람 저작 QA·외부 벤치 7종의 묶음, few-shot 고정 풀(config `bench.fewshot`), 「선택지만」 기준선, 표본 감사(config `holdout.audit_*`)·문항 카드·Wilson 구간, 파생 층 n-gram·근접 대조(decon), 긴맥락 BPB 셋, `release`(bench_candidates → CaseQA·id_registry v1·차단목록 최종), 거대 성분 경보(Q2-097), `contam_report` |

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

- **판 1 tier 는 easy·main 둘뿐**(파라미터 `tiers` 의 구현 값). final_aux(옛 gate_once, D2-0428)·final_heldout 을 주면 `param_value_not_implemented`(공통 §A12 VL-08) — 봉인 묶음의 구성은 §18.13 이고 기출 원천 행·census 가 먼저.
- 묶음(group_id)마다 `sha256("tier:<seed>:<group_id>")` 의 첫 바이트 < 256 × `easy_share` 이면 easy, 아니면 main(같은 묶음은 같은 tier). `easy_share` = 도구 기본값 0.5(세부 구현값 — 판 1 의 easy 는 「정답 BPB」 채점이라 main 의 정확도와 문항을 나눠 씀).
- **정답 위치 균형**(config `bench.mcq_position = balanced_cyclic` 의 배치 몫, D2-0099 ③): tier·과제마다 문항을 id 순으로 놓고 i 번째 문항의 정답 자리를 `i mod k`(k = 보기 수)로 옮김 — 정답 보기만 그 자리로 옮기고 나머지 보기는 상대 순서를 지킴(`key` = 섞기 전 자리 표지는 보존). 「순환」 채점은 eval 몫.
- **노출 표지**(D2-0125 ⑤ — 문항마다 질문 노출·근거 원문 노출): `exposure = {question: "blocked", source_text: …}` — 조문 번호 맞히기 = `in_training`(법령 원문은 CPT 에 있음 → 「원천 지식 습득」), 판시사항 극성 = `held_out`(시점 분리 묶음 문서라 원문째 학습 밖 → 「보지 않은 사건」), 외부 문항 = `external`(question = `unknown` — 외부 공개 문항이라 베이스 모델 노출은 모름). 규칙: 단위 train_policy 가 exclude_doc 이면 held_out, exclude_item 이면 in_training. eval 이 이 표지별로 나눠 집계함(eval.md §3 ⑤).
- 문항 `reviewed_by` = null(판 1 — 규칙 파생, 사람 검수 전). 「사람이 검수하기 전의 라벨은 평가셋으로 쓰지 않음」(설계 §5.3 `pmodel label`)은 **봉인 평가**(final_aux·final_heldout — 옛 판정용 gate_once 포함) 이야기이고, 판 1 의 easy·main 은 배선 시험용 개발 평가입니다 — suite.json 에 `purpose = "wiring"` 을 적어 보고서가 판정 근거로 쓰지 못하게 함.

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
| `tiers` | holdout | `[enum easy·main·final_aux·final_heldout]`(D2-0428 — 옛 값 gate_once. 이 표의 정본은 pydantic 에서 생성하는 tool.toml 이라 구현 회차가 모델 `Literal` 을 고쳐 재생성) | `["easy", "main"]` | 도구 기본값 | 구현 값 easy·main |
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

**후보 비교 학습 자료 묶기의 임시 우회(D2-0432 ① — 코드 변경 없음)**: 단계 `holdout_study` 가 `holdout` 판 1 을 **연구용 보존 목록 `id-registry-study-v0`** 에 대해 새 출력 이름(`suite-easy-study-v0`·`suite-main-study-v0`·`blocklist-study-v0`)으로 돎. `holdout` 은 registry 의 `purpose` 를 보지 않고 `registry.json.version = v0` 만 요구하므로(㉠ `tools/pbench/src/pmodel_pbench/checks.py` `inputs.registry_version`) 연구용(study) 판을 그대로 받음 — 산출 suite 의 `purpose` 는 여전히 `wiring` 이고 평가에 쓰지 않는 부산물(차단목록만 mix 로 감). 정본 `docs/tools/mix.md` §17. **기준점용 개발 묶음(기출 tune·일반 능력·예시 풀)은 §19.**

## 13. 수용 시험(PB)

| # | 시험 | 음성 대조 |
|---|---|---|
| PB-01 | fixture: 기준일 이후 판례 2 → `time_split` 단위 2, 그 원심(같은 법원)·같은 본문 해시 판례 → `group_closure`, 같은 번호 **다른 법원** 판례는 묶이지 않음 | 법원 대조를 끈 구현(시험 분기) → 다른 법원 판례가 묶여 시험이 잡음 |
| PB-02 | 법령마다 `per_statute` 항목, 경찰 소관(소관부처 = 경찰청) 법령은 `police_statute_max` 항목 | 소관부처를 「해양경찰청」으로 바꾼 fixture → 그 법령은 per_statute 만(Q2-114 잠정) |
| PB-03 | 항목 단위가 문서 묶음으로 번지지 않음 — 보존 항목이 있는 법령의 본문 문서는 registry 에 `exclude_doc` 으로 없음 | 별표 사본(같은 dup_group)을 가진 두 법령 → 둘 다 exclude_doc 이 되지 않음 |
| PB-04 | 같은 입력 두 번 → registry·suite·blocklist content_id 같음, seed 를 바꾸면 항목 표집이 달라짐 | — |
| PB-05 | tier 분할: 같은 group_id 의 문항은 같은 tier, easy ∩ main = ∅ | 묶음 하나를 두 tier 에 걸치게 고친 suite → `pbench.tier_split_recheck` 실패 |
| PB-06 | 정답 위치 균형: tier·과제마다 자리별 수 차 ≤ 1, `key` 보존 | 위치를 모두 A 로 둔 suite → `pbench.position_balance` 실패 |
| PB-07 | `tiers = [final_aux]`(옛 gate_once) → `param_value_not_implemented`(끝 코드 2, manifest 없음) | — |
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


---

## 입력·출력 양식(D2-0282 ③ — ingest.md §22.8 틀, 2026-10-31)

> 처음 보는 사람이 산출물을 열어 보고 검사하는 길. 예시 줄은 이 도구의 **합성 fixture**(지어낸 글 — 실제 원천·평가 글 아님)를 돌린 산출물의 한 줄이고, 긴 값은 `…` 로 줄였습니다.

### 산출물 디렉터리 그림

```
output/pbench/id-registry-<판>/<id 12자>/        (명령 ids — 같은 모양으로 eval-suite·blocklist 도 manifest·measures·logs 를 가짐)
├── manifest.json        (마지막에 씀)
├── measures.json
├── resolved_config.yaml
├── registry.json        (규칙 판·시드·입력 content_id·분할 키 — 문항·문서 글 없음)
├── units/shard_000000.jsonl.zst   (한 줄 = 고정 단위 하나)
└── logs/ {run_context.json, measures_meaning.json}
<run_dir>/status.json — 산출물 경로는 출력 루트 기준 상대경로 pbench/id-registry-<판>/<id 12자>
```

### 산출물 종류마다 예시 한 줄

**`id_registry` 의 `registry.json`(요약 — 입력 산출물은 content_id 로만 가리킴)**

```json
{"counts": {"group_closure": 1, "item_sample": 11, "time_split": 2}, "inputs": [{"content_id": "merkle:sha256:823f68c1e8cdb786b337ab65c270b4a544b4aa7ae40344…", "role": "text"}, {"content_id": "merkle:sha256:85514f0cdd5036b46d47392baae008907e7c9bd90d0f55…", "role": "text"}], "purpose": "wiring", "regroup_keys": ["doc_id", "case_key"], "rules_version": 1, "seed": 0, "sources": ["admrul", "law"], "version": "v0"}
```

**`id_registry` 의 `units/shard_*.jsonl.zst` 한 줄 — 고정 단위(문서 단위 재분할·시간 분할 판정, 글 없음)**

```json
{"doc_id": "prec:990001", "group_id": "group:990001", "item_key": null, "kind": "doc", "reason": "time_split", "source": "precedent", "train_policy": "exclude_doc", "unit_id": "doc:prec:990001"}
```

### 검사 명령

```
uv run --offline python -m pmodel_pbench postcheck <산출물 디렉터리> [--out <output_dir>]   # 산출물 단독 재검사
pmodel show <산출물>                                                                           # 산출물 요약(spine)
```

### 표본 꼴 표

pbench 는 표본 실행이 아니라 `limit`(문항·문서 상한) 꼴을 씁니다 — 꼴과 운영 순서는 tools/pbench/README.md 와 이 문서의 명령 절을 따릅니다.

> **2026-11-01 갱신(D2-0294 — §16 의 판 3·D2-0293 ① 「P1 최종 확정」 대체)**: 본문 의존 보존 판정(사건·지문·근접 중복 묶음, 본문 tier 셋)은 **P3 `holdout` 이 P2 정제 결과를 입력으로** 하여 v0.1 을 **자기 산출물로** 냄 — P1 의 v0(배선 판·평가 판)은 바꾸지 않고, 정제는 v0.1 때문에 다시 돌지 않음. 판정 규칙(근접 문턱 추천 Jaccard 0.8 — 사람 값, 거대 성분 경보 Q2-097)과 measure(v0.1 추가분 수·정제 문서 중 비중)는 P3 계약 안건. §16.3 의 「MinHash 근접은 holdout v0.1 에서」는 이 뜻으로 읽음.

## 17. 계약 판 4 — 연구용 보존 목록 v0(`ids` 의 도메인 QA 입력, 문안 2026-11-01 — 구현됨(§17.10), 계약 확정 §17.11 — 구현됨, 원천 사이 같은 사건·같은 지문 간선과 신뢰성 벤치 배선 §17.12 — 구현 대기, 조율자 결정 D2-0301)

> 근거: 계획 P1 「보존 ID 선고정」(D2-0031·D2-0038·D2-0061 ②), D2-0294(본문 의존 tier 는 P3 v0.1 — 이 판 밖), D2-0292(뒷단계는 앞단계를 낡게 하지 않음). **2026 기출의 문항 글은 이 판의 어떤 산출·보고에도 싣지 않음**(id·해시·셈만).

### 17.1 무엇을 내나 — 새 이름, 옛 두 판은 그대로

- **새 산출물 `id-registry-study-v0`**(새 run `holdout_ids.study`): `registry.json version = "v0"`, **`purpose = "study"`**, `rules_version = 2`. 하류(정제·파생·혼합)는 **자기 다음 실행에서** 이 판을 고름(레시피의 그 run consumes 를 바꾸는 것은 그 하류 단계의 변경 — 앞단계를 낡게 하지 않음).
- **옛 판 둘은 철회하지 않음**:
  - `id-registry-v0`(배선 판, `purpose = wiring` — 정제 산출 `law/admrul/precedent-clean` 의 부모)은 세로 한 줄 전용으로 남습니다. 승인 그대로이고, 새 정제 실행은 쓰지 않습니다.
  - `id-registry-eval-v0`(평가 전용 9원천)은 **그 9원천의 정본**입니다. 새 판은 그 원천들을 입력으로 받지 않습니다(중복 배정 없음 — 17.2).
- **옛 판 처리 초안(승인 뒤 할 일)**:
  1. 새 판을 승인합니다.
  2. 레시피의 `clean`·`derive_*`·`mix` run 이 `art://pbench/id-registry-study-v0@approved` 를 받게 바꿉니다(각 단계 자신의 변경 — 자기 새 판이 생김).
  3. 배선 판은 「세로 한 줄 배선 전용」 표시만 남깁니다. 은퇴(`retire`)는 세로 한 줄을 새 판으로 다시 돌린 뒤에 조율자가 정합니다.

### 17.2 입력과 원천 나눔

| 역할 | 타입 | 원천 | 비고 |
|---|---|---|---|
| `text`(있던 것) | text_jsonl, 여럿 | 법령·판례·행정규칙(지금 배선 판과 **같은 산출물**) | 메타데이터 tier — 지금 규칙 그대로 |
| **`qa_domain`(새)** | qa_jsonl, 여럿, `carries_rights = false` | 학습에도 쓰는 도메인 QA — 115(쟁점·질의회신)·016·019·형사법·행정법·민사법·신뢰성 벤치(+ 필요하면 뉴스 독해·151). **확정(§17.11): 레시피 run 은 보존 몫이 있는 넷(115·016·019·형사법)만 받음 — §17.12 ⑪ 에서 신뢰성 벤치(쓰임이 평가 전용 — 기록 전부 `eval_use`)를 더해 다섯** | 그 qa 의 parent text(지문 문서)는 판 3 처럼 경계 검사·묶음에서만 manifest parents 로 읽음 |
| `qa`(판 3) | — | 평가 전용 9원천 | **이 run 은 받지 않음** — precheck `inputs.qa_domain_not_eval_only`: `qa_domain` 입력의 권리가 `train = deny` 이고 `evaluate` 허용이면(평가 전용) `input_invalid`(「평가 전용 원천은 평가 목록이 정본」) |

- **정본 규칙**: 한 원천은 한 목록에만 들어갑니다 — 평가 전용(권리 train deny)이면 평가 목록, 그 밖은 이 판. 원천 집합이 겹치지 않으므로 충돌 판정이 필요 없고, postcheck `pbench.sources_disjoint_from(eval 목록 — 선택 control parent)` 가 확인합니다.

### 17.3 단위 규칙(메타데이터·구조만 — 본문 의존은 P3)

| 규칙(reason) | 대상 | 고르는 법 | train_policy |
|---|---|---|---|
| `time_split`·`item_sample`·`group_closure` | 법령·판례 | **판 2 그대로**(같은 시드·같은 config 값) | 그대로 |
| **`duty_precedent`(새)** | 판례 | 원천 `참조조문` 필드가 config `holdout.duty_precedent_articles`(사람 값 — 17.5)의 조문을 인용한 판례 중 `sha256("duty:<seed>:<판례일련번호>")` 순 앞 `duty_precedent_max` 개(사람 값) | `exclude_item`(문서는 CPT 에 남음 — D2-0125 `keep_in_cpt`; 그 판례에서 파생한 학습·평가 기록만 막음) |
| **`case_reserve`(새)** | 사건 단위 QA(115 쟁점·019 판결·형사법 판례 QA) | 사건 열쇠 = 법원 + 정규화 사건번호(원천 필드 — `caseNo`·`precedId` 등, 어댑터가 적은 `metadata.src`), `sha256("case:<seed>:<원천>:<사건>")` 순으로 사건을 골라 **그 사건의 문항 수 합이 config 목표(`holdout.qa_reserve.<원천>.target_items`)에 닿을 때까지** — 사건의 문항은 모두 같은 쪽. 원천 공식 split 은 쓰지 않음(D2-0061 ②) | `exclude_item` |
| **`doc_reserve`(새)** | 문서 단위 QA(016·151 등 독해) | 지문 문서 열쇠(원천 `doc_id`)로 같은 해시 순 — 목표 문항 수까지, 같은 문서의 문항은 모두 같은 쪽 | `exclude_item` |
| **`eval_use`(새)** | 쓰임이 평가 전용인 학습 허용 원천(신뢰성 벤치 — 사람 결정 D2-0095, 처음 문안의 config `holdout.eval_use_sources` 는 만들지 않음 — 정본은 ingest 설정 `qa.trustbench_exception.sources`, §17.12 ⑪) | 기록 전부 | `exclude_item` |
| **`follows_doc`(새)** | QA 기록이 `doc_ref`·사건 열쇠로 이미 보존된 문서(시점 분리 판례 등)를 가리킴 | 그 문서의 묶음에 함께(묶음 닫기와 같은 셈) | 문서의 정책 |

- **묶음**: 판 2 의 문서 간선(doc_id·case_key·context_hash)에 더해 QA ↔ 문서 간선 셋(`doc_ref.doc_id`, 사건 열쇠 = 판례 원천의 법원 + 사건번호, 지문 본문 해시 `dup_group`). `question_near_dup`(MinHash)은 P3 v0.1(본문 의존 — D2-0294). **§17.12: 도메인 문답 기록끼리 같은 사건(법원 + 사건번호)·같은 지문(지문 본문 해시)으로 잇는 간선을 더함 — 원천이 달라도**(판례 원문이 코퍼스에 없어도 같은 사건의 문항이 갈리지 않게).
- **단위 kind**: QA 는 판 3 의 `record`(kind·reason enum 은 types.toml `id_registry` — 새 reason 다섯을 구현 커밋에서 사본 넷과 함께).

### 17.4 옛 배선 판을 그대로 품음 — 단조 검사

- 새 run 은 **같은 `text` 입력·같은 시드·같은 법령·판례 규칙 값**을 씁니다(레시피에서 같은 config 키).
- 파라미터 `registry_prior`(새, 선택 — control parent 역할 이름과 같음 = 배선 판 `@approved`. 첫 문안의 이름 `contains`·평가 목록 쪽 `disjoint_from` 은 §17.11 ⑥-1 에서 역할 이름 `registry_prior`·`registry_eval` 로 바꿈 — 구현됨)가 있으면 postcheck **`pbench.contains_prior`**: 옛 판의 단위마다 새 판에 같은 `unit_id`·`reason`·`train_policy` 가 있음(빠지거나 정책이 바뀌면 실패).
  - `group_id` 는 QA 간선으로 옛 묶음 둘이 합쳐질 때만 달라질 수 있습니다 — 합쳐진 수를 measure `pbench.prior_groups_merged` 로 보고하고, 같은 쪽(보존)이라 실패가 아닙니다.
- 평가 목록과는 원천이 겹치지 않으므로 「품음」이 아니라 「겹치지 않음」을 봅니다(17.2).

### 17.5 사람 값(open.md Q2-140 — 추천)

> **닫힘 2026-11-01 — 사람 결정 D2-0306**(019·형사법은 아래 추천과 다른 값, 115 는 국민권익위원회 심결례를 셈에서 뺌, 직무 조문에 옛 음주 조문 더함). 값의 정본은 config `holdout.qa_reserve`·`duty_precedent_articles`·`duty_precedent_max` — 아래 표는 제안 당시 기록입니다. `eval_use_sources` 는 §17.11 「값」에서 주지 않기로 했다가 §17.12 ⑪ 에서 ingest 설정 `qa.trustbench_exception.sources`(정본 한 곳)로 받게 바꿈.

| 값 | 추천 | 이유 |
|---|---|---|
| `holdout.qa_reserve.<원천>.target_items` | 115 쟁점 **1,500** · 016 독해 **1,200** · 019 판결 **1,000** · 형사법 판례 QA **1,000** · 그 밖(행정·민사·뉴스·151) **0**(학습만) | 판정 과제 최소 1,000(config `min_items_per_task`) + 표본 감사 100 + 묶음 손실·쉬움/주 tier 여유. 판정·보조 과제가 없는 원천은 학습에 남김 |
| `holdout.duty_precedent_articles` | 형사소송법 제200조의3·제211조, 도로교통법 제44조(계획 P1 표의 예) + 경찰관 직무집행법 전 조문 | 직무 판례 평가의 재료. 목록은 원천 `참조조문` 표기 그대로 대조 |
| `holdout.duty_precedent_max` | **500** | 직무 판례의 학습 파생을 너무 많이 막지 않게(문서는 CPT 에 남음) |
| `holdout.eval_use_sources` | `[aihub_trustbench]` | 사람 결정 D2-0095 의 옮김(새 값 아님) |

### 17.6 판 번호·호환·표본

- pbench **판 4**, `[compat] compatible_from = 3`(새로 둠 — 더하기만: 새 역할·새 파라미터는 기본 없음이라 기존 두 run 의 params·산출 바이트 불변). 증거 = 회귀 시험(배선 판·평가 판 fixture 산출 파일 바이트 같음). 기존 두 판은 「끝남(호환)」.
- **표본 먼저**: `pmodel run holdout_ids --run study --limit <N>`(공통 §A3 — 입력마다 단위 해시 순 앞 N + 보존 바닥, 판 2 와 같은 꼴) → 데이터 점검 보고(원천별 보존 문항 수·사건 수·묶음 크기 분포·옛 판 품음·평가 목록과 겹침 0 — 2026 기출 글 없음) → 사람 「진행」 → 전체 → 승인.

### 17.7 구현 단위(tool-builder — pbench 만)

`tools/pbench/src/**`(units·groups·checks·params·cli), `tools/pbench/tool.toml`(판 4·`[[consumes]]` qa_domain·registry_prior·`[parameters]`·precheck·postcheck·measure·`[compat]`), recipe 의 `holdout_ids.study` run(주석 블록 → 사람 값 뒤 풂), config `holdout.qa_reserve`·`duty_precedent_*`·`eval_use_sources`(사람 값 확정 뒤 — contract-designer). types.toml `id_registry.enums.reason` 다섯 추가와 사본 넷(pbench·derive·prep·mix typechecks)은 **같은 구현 커밋**.

### 17.8 시험 기준

PB-40 배선 판 품음(같은 단위·정책, 빠지면 실패 — 음성 대조) · PB-41 평가 전용 원천을 `qa_domain` 으로 주면 `input_invalid` · PB-42 사건 단위: 같은 사건의 문항이 모두 같은 쪽, 목표 문항 수에서 멈춤(결정적 — 두 번 같은 바이트) · PB-43 문서 단위 재분할(016) · PB-44 `follows_doc`: 시점 분리 판례를 가리키는 QA 가 그 묶음에 · PB-45 `duty_precedent` 조문 대조(표기 그대로)·상한 · PB-46 원천 공식 split 을 읽지 않음(split 을 바꾼 합성 입력 → 같은 단위) · PB-47 `[compat]` — 기존 두 판 상태 「끝남(호환)」, 산출 파일 바이트 같음 · PB-48 출력·measure 에 기록 글이 없음(id·해시·셈만) · PB-49 표본 보존 바닥.

### 17.9 예상 소요

계약 0.5일(이 절 + 사람 값 확인) · 구현 2~3일 · 시험 1일 · 실행: 표본 수 분, 전체 — 도메인 QA 기록 수백만 ㉢ 각 원천 census 의 합, 메타데이터·해시만이라 **1시간 안팎**(추정) · 사람 확인 3번(사람 값 · 표본 보고 뒤 「진행」 · 승인).

### 17.10 구현 메모(tool-builder, 2026-11-01, pbench 판 4)

- **입력·파라미터**: 새 역할 `qa_domain`(qa_jsonl, 여럿)·제어 parent `registry_prior`·`registry_eval`(파라미터 이름도 같음 — 처음 구현의 `contains`·`disjoint_from` 은 §17.11 ⑥-1 로 바꿈). 새 파라미터 `qa_reserve`·`duty_precedent_articles`·`duty_precedent_max`·`eval_use_sources` — 모두 기본이 없음/빈 값이고 **기본이면 params 해시·resolved_config 에서 뺌**(`params.dump` — 판 3 이하 run 의 params·단위·registry.json 바이트 불변). `qa` 와 `qa_domain` 은 한 run 에서 함께 받지 않음(`params.schema`).
- **precheck 둘**: `inputs.qa_domain_not_eval_only`(권리 train = deny 이고 evaluate 허용이면 `input_invalid`), `inputs.qa_domain_sources_wired`(`eval_use_sources`·`qa_reserve` 의 원천이 `qa_domain` 입력에 없으면 `input_missing` — 계약에 없던 항목, 오타 방지용). **postcheck 둘**: `pbench.contains_prior`(전체 실행에서만 — 표본은 옛 단위를 다 못 만듦), `pbench.sources_disjoint_from`.
- **측정**: 새 이름 `pbench.prior_groups_merged`(contains 가 있는 전체 실행만 값, 아니면 null) — 단독 재검사는 이 이름을 **판 4 부터** 요구(`MEASURE_SINCE`, ingest 의 measure since 와 같은 장치). `pbench.qa_units` 는 도메인 입력이면 원천마다 `{records, excluded, reserved_records, reserved_units, by_reason}`.
- **계약 해석(문안이 열어 둔 곳 — 조율자·계약 담당 확인)**:
  1. 사건 열쇠 = `metadata.src` 의 `caseNo`(없으면 `precedId`) + `courtNm`(정규화), 사건 열쇠가 없으면 `doc_ref.src_value`(없으면 doc_id)의 문서 단위, 둘 다 없으면 기록 하나가 단위(사유 `doc_reserve`). 어느 갈래인지는 원천 설정이 아니라 **기록마다** 정함 — 그래서 목표가 있는 원천은 사건 QA 와 문서 QA 가 섞여 고름(실데이터 형사법 표본: 사건 362·문서 638 문항). 「형사법 판례 QA 만 1,000」이면 갈래를 가르는 설정이 필요(계약 질문).
  2. 목표 문항 수는 제외된 기록(`exclude_reason`)을 세지 않음(단위에는 들어감).
  3. `duty_precedent` 후보에서 시점 분리·묶음 닫기로 이미 보존된 판례는 뺀 뒤 상한을 적용(상한이 새로 막는 수를 뜻하게). 후보와 정렬은 `sha256("duty:<seed>:<판례일련번호>")`.
  4. `follows_doc` 은 보존 규칙이 직접 고르지 않은 기록에만(고른 기록은 자기 사유 — 정책은 묶음을 따름).
  5. **한 묶음 안 `train_policy` 는 하나**(types.toml `group.closed`)라서, 묶음에 시점 분리(exclude_doc) 문서가 하나라도 있으면 그 묶음의 직무 판례·QA 기록 단위도 exclude_doc — 계약 17.3 표의 `duty_precedent = exclude_item`·`follows_doc = 문서의 정책` 과 맞추려면 이 해석이 필요. 시점 분리 문서가 없는 묶음은 exclude_item(문서는 CPT 에 남음). 이를 위해 공유 검사(`typechecks.py` — pbench·derive 바이트 같은 사본)의 두 줄을 풀었음: 기록 단위가 문서 단위와 한 묶음에 섞일 수 있음, 기록 단위의 exclude_doc 는 묶음에 문서 단위가 있을 때만 허용.
  6. 묶음 간선: 판 2 문서 간선 + QA ↔ 문서 셋(`doc_ref.doc_id`·사건 열쇠(법원+사건번호가 같을 때만)·지문 본문 해시 dup_group) + 같은 원천 안 같은 group_id. 원천 사이 질문 근접(r2)·MinHash 는 적용하지 않고 `keys_not_applied` 에 `question_near_dup` 를 적음.
  7. 표본(`--limit N`)의 qa_domain 은 입력마다 `sha256("sample:"+단위 열쇠)` 앞 N 단위(사건·문서는 통째), text 쪽은 판 2 와 같고 직무 판례 후보 하나는 바닥으로 보장.
- **공유 선언**: types.toml `id_registry.enums.reason` 에 다섯 추가, 사본 넷(`pbench`·`derive` 는 같은 파일, `prep`·`mix` 는 `UNIT_REASONS` 만). **prep·mix 의 경계 검사는 kind `record` 의 unit_id(`record:<id>`)를 아직 모릅니다**(`want` 파생이 doc·item 만) — 이 판을 소비하는 쪽의 변경이라 이번에는 건드리지 않음.
- **호환**: `[compat] compatible_from = 3`. 평가 판 `id-registry-eval-v0`(판 3 산출)는 `pmodel status` 에서 「끝남(호환 — 계약 판 3 산출물, 지금 판 4…)」. 배선 판 run `v0` 는 마지막 전체 실행이 계약 판 2 라 범위 밖 — 판 3 때부터 이미 「낡음: 코드 판 변경」이며 그대로(compatible_from = 2 로 하려면 판 3 의 text 전용 출력 불변을 증거로 계약 담당이 정해야 함).
- **실데이터 표본(scratch `work/pbench-v4/out`, 진짜 output 은 읽기만 — 입력은 심볼릭 링크)**: 추천값(Q2-140 확정 전 시험값 — 저장소 레시피에는 넣지 않음)으로 전체 실행 한 번 11분(㉠ 벽시계 10분 59초 — postcheck 의 다시 짓기 포함), 최대 상주 메모리 4.1 GB. 도메인 QA 입력 아홉 원천 기록 합 1,535,462(㉠ `pbench.qa_units.by_source.records` 합). 옛 배선 판 `1407d7d087c2` 단위 전부를 같은 id·사유·정책으로 품고(`contains_prior` 통과, 합쳐진 옛 묶음 0), 평가 목록 `001fb62dd3b3` 과 원천이 겹치지 않음(`sources_disjoint_from` 통과).

### 17.11 계약 확정(2026-11-01 — 사람 값 D2-0306 · 조율자 결정 D2-0307 · 설계 범위 D2-0308) — 구현됨(2026-11-01)

> 시험 담당이 찾은 모호점 여섯과 §17.10 의 구현 해석을 문안으로 닫고, 사람 값을 config 에 넣고, 레시피 run `holdout_ids.study` 를 풀었습니다. 아래 「⑥ 구현자에게」는 구현되었고(표본 `8c70cffb3318`·전체 `21570010458a` 가 이 규칙으로 나옴), 그 뒤의 고침은 §17.12 입니다. 판 번호는 **판 4 그대로**(정식 산출물이 아직 없음 — scratch 만), `[compat] compatible_from = 3` 그대로.

**값** — 정본은 config `holdout.qa_reserve`·`duty_precedent_articles`·`duty_precedent_max`(사람 값)·`study_sample_limit`(표본 크기 — 설계 범위)·`study_full_run_approval`(사람이 config.local.yaml 에 적는 승인, 배포 값 null). 수치는 config 에만 둡니다. 신뢰성 벤치의 「평가 전용」은 ingest 설정 `qa.trustbench_exception`(사람 결정 D2-0095)이 정본이라 이 run 에 `eval_use_sources` 를 주지 않습니다(같은 결정을 두 곳에 적지 않음 — 파라미터는 남겨 둠). **→ §17.12 ⑪ 에서 바꿈**: 이렇게 두면 신뢰성 벤치가 어느 보존 목록에도 들지 않아(평가 목록은 권리 train deny 원천만), 정본 키 안에 대상 원천 `sources` 를 적고 그 키를 `eval_use_sources` 로 받습니다(여전히 한 곳).

#### ① 셈 조건 — `qa_reserve.<원천>.count_where`·`count_except`(새 키, D2-0306 ③·D2-0307 ①)

- **키 꼴**: `subset`(= 기록의 `metadata.subset`, 어댑터가 원천 구조에서 적은 하위셋 이름) 또는 `src.<필드>`(= `metadata.src.<필드>`, 원천 필드) → **원천 문자열 그대로의 목록**. 다른 키 꼴은 `params.schema`(`param_invalid`).
- **셈 대상 기록** = 제외 표시(`triage.exclude_reason`) 없음 ∧ `count_where` 의 키마다 기록 값이 목록에 있음 ∧ `count_except` 의 어느 키에도 맞지 않음. 기록에 그 키가 없으면 「맞지 않음」. 두 키가 없으면 지금처럼 모든 기록이 셈 대상.
- **고르기**: 단위(사건·문서·기록 — §17.10 해석 1)의 셈 = 그 단위의 셈 대상 기록 수. 해시 순(§17.3)으로 **셈이 1 이상인 단위만** 고르고 셈 합이 `target_items` 에 닿으면 멈춤. 고른 단위의 기록은 셈 대상이 아니어도 **모두 같은 사유·같은 쪽**(형사법 요약 문항은 같은 판례의 사건 단위에 들어 자기 사건을 따라감 — D2-0307 ①). 셈 대상이 없는 단위는 열지 않고, 묶음 닫기로만 보존 쪽에 갑니다.
- **오타 막기**: 한 원천 입력에서 `count_where`·`count_except` 의 값 하나가 어느 기록에도 맞지 않으면 실행이 `input_invalid`(어느 원천·키·값인지 — 쓰기 전에). precheck 이름 `inputs.count_values_match`(구현자가 붙임 — §17.12 ⑧ 에서 승인).
- **measure**: `pbench.qa_units.by_source.<원천>` 에 `counted_records`(셈 대상 기록 수)·`counted_reserved`(보존된 셈 대상 수 — 1차 몫에 묶음 닫기·문서 따름으로 끌려온 셈 대상까지 더한 값이라 목표보다 클 수 있음) 칸을 더함(새 measure 이름 없음). **목표와 대조하는 값은 1차 몫 셈 `counted_primary`(§17.12 ⑥)** — 이 줄의 첫 문안(「counted_reserved = 목표와 대조하는 값」)은 닫기 몫을 포함하는 실제 셈과 달라 고침(데이터 점검 지적, 2026-11-01).
- **판정자 실측 ㉠**(2026-11-01, 이 절 작성자가 잼): 115(`ingest/aihub-115-qa/2369d81d2adc`) 쟁점 문항 63,998 가운데 `src.courtNm` = 국민권익위원회 15,306 — 모두 `src.courtType` = 심결례. `courtType` 심결례는 15,343 으로, 차 37 은 공정거래위원회·국가보훈처 심결례. 결정 글귀(「국민권익위원회 심결례」)대로 **`src.courtNm` 으로 가름**(37 건은 셈에 남음). 질의회신 문항(`subset` other_qa) 20,160 은 결정의 「판례 분석 쟁점」 밖이라 `count_where subset: [issue_qa]` 로 셈에서 뺌. 형사법(`ingest/aihub-criminal-qa/6e1e8df4a628`) 90,000 = prec_qa 7,903 · prec_sum 31,087 · 법령·결정례·해석례 문답과 요약 51,010 — 셈은 prec_qa 만.

#### ② 참조조문 읽는 법 — `duty_precedent`(지금 구현의 대조를 바꿈)

지금 구현(쉼표 조각이 config 항목 글자로 시작하는가)은 법령 이름을 이어받지 못해 「형사소송법 제211조, 제212조」의 뒤 조, 「[1] …」·「가. …」 머리표, 「구 도로교통법(… 개정되기 전의 것) 제41조」를 놓칩니다 — ㉠ 판례 원문(`ingest/precedent-text/2309819ac5cb`)에서 **지금 구현 159 건, 아래 규칙 305 건**(앞 159 건은 모두 뒤에 포함). 사람 결정 D2-0306 ② 의 셈은 아래 규칙의 값입니다. 규칙(데이터 점검 셈 스크립트 `work/holdout-study/de/ref_parse.py` 와 같은 결과 — 시험 오라클로 씀):

1. **지움**: `[현행 …]` 꼬리표, 괄호 `( … )` 안(4겹까지 — 개정 이력 등). `[n]`·`［n］` 표시는 구분자로 바꿈.
2. **나눔**: `/`·`,`·`;`·줄바꿈·앞뒤 공백이 있는 ` · `.
3. **조각마다**: 「제N항·호·목」 또는 「가목」 꼴로 시작하면 건너뜀(앞 조의 하위). 「제N조[의M]」 로 시작하면 **앞 조각의 법령 이름**의 조. 「<이름> 제N조[의M]」 이면 이름 = 공백을 지우고 앞머리 「가.」·「나.」… 표시와 「구」를 지운 것; 이름이 「같은법·동법·같은법률」이면 앞 이름을 이어받음. 조가 없는 조각은 그 법령 이름 자체(전 조문 인용) — 「같은법·동법」이면 버림. 「제200조의 3」 처럼 「의」 뒤 공백은 지움.
4. **대조**: config 항목 「<이름>」 → 그 이름의 어떤 인용이든; 「<이름> 제N조[의M]」 → (이름, N[의M]) 이 **같은** 인용(항·호는 보지 않음). 이름은 공백을 지운 문자열이 같아야 함.

알려진 한계: 「구」를 지우므로 옛 판·현행 판의 같은 조 번호를 가리지 않습니다(조 번호의 뜻이 판마다 다를 수 있음). 사람 결정의 셈이 이 규칙의 값이라 그대로 두고, 표본 보고에서 조문별 건수를 보입니다.

#### ③ 모호점 여섯 — 결정

| # | 물음 | 결정 | 이유 |
|---|---|---|---|
| 1 | 법령 이름만 적으면 | **그 법 전 조문.** config 표기 = 법령 이름만(「경찰관 직무집행법」). 시행령·시행규칙은 이름이 달라 걸리지 않음 | 사람 결정 「경찰관 직무집행법 전 조문」의 가장 짧은 표기 — 조 번호를 늘어놓으면 개정 때 빠짐 |
| 2 | 「제44조」와 「제44조의2」 | **걸리지 않음**(조 번호 완전 일치 — 제440조도 아님) | 의N 조는 다른 조문(②-4) |
| 3 | 이미 보존된 판례와 상한 | 시점 분리·묶음 닫기로 이미 보존된 판례는 **직무 후보에서 빼고** 상한 적용 — 구현 그대로 | 상한이 「직무 판례 규칙이 새로 막는 수」를 뜻하게 |
| 4 | 제외 표시 기록과 목표 | **목표 문항 수에 세지 않음** — 구현 그대로(①의 셈 대상 정의) | 제외 기록은 평가에도 못 씀 — 세면 쓸 문항이 목표보다 모자람 |
| 5 | 지문 해시(dup_group) 간선 | **유지.** 조건 둘: 제외 표시가 있는 문서는 이 간선을 만들지 않음 · `pbench.qa_units` 에 `qa_doc_edges`(간선 열쇠별 수 `{doc_ref, case_key, dup_group, group_id}`) 칸을 더해 표본 보고에서 봄 | 사람이 정한 묶음 키(지문 해시 — config `holdout.regroup_unit`)이고, 공백 정규화 본문 sha256 의 정확 일치라 거짓 양성 길은 빈·틀 본문뿐 — 그 길만 막고 셈으로 확인 |
| 6 | 도메인 문답 입력 없는 실행에 직무·보존 몫 설정 | **거부** — `params.schema`(`param_invalid`): 「qa_reserve·duty_precedent_*·eval_use_sources 는 도메인 문답 입력(qa_domain — 레시피 run study)이 있을 때만 씁니다」 | 지금은 판례 문서만 있으면 통과시키고 무시함(단위는 같고 params 해시만 달라짐 — 조용한 무시) |

#### ④ 구현자 해석(§17.10) — 승인·고침

- **한 묶음 정책 하나, 시점 분리 문서가 있으면 exclude_doc** — 승인. 묶음 닫힘(types.toml `group.closed`)의 뜻 그대로이고, 직무 판례가 시점 분리 판례와 같은 사건이면 원문도 빠지는 것은 같은 사건의 누출 길이라 맞음.
- **사건 열쇠가 있으면 사건 단위, 없으면 문서 단위(기록마다)** — 승인. 원천 안에서 갈래를 가르는 설정(§17.10 의 계약 질문)은 ①의 셈 조건이 대신합니다. **고침 하나**: 사건 열쇠 칸 — 형사법 원천은 `courtName`·`caseNum` 이라 지금 구현(`courtNm`·`caseNo`, 없으면 `precedId`)은 판례 원문과 사건번호로 잇지 못함. 칸 순서: 법원 = `courtNm` | `courtName`, 사건번호 = `caseNo` | `caseNum`, 둘 다 없으면 `precedId`(단위만 — 판례 원문과 잇지 않음).
- **공유 검사 두 줄 완화**(기록 단위가 문서 단위 묶음에 섞일 수 있음 · 기록 단위의 exclude_doc 은 묶음에 문서 단위가 있을 때만) — 승인. 사본(pbench·derive) 바이트 같음 유지.
- **precheck `inputs.qa_domain_sources_wired`** — 승인(오타 막기). `qa_reserve` 의 원천이 입력에 없으면 `input_missing`.
- **`question_near_dup` 미적용 · `keys_not_applied`** — 승인(본문 의존 — P3 v0.1, D2-0294).

#### ⑤ 레시피 배선 — `holdout_ids.study`(recipe.yaml)

- `consumes`: `text` = run v0 와 같은 세 산출물 · `qa_domain` = 115·016·019·형사법 문답 `@approved` · `registry_prior` = `id-registry-v0@approved`(= 1407d7d087c2) · `registry_eval` = `id-registry-eval-v0@approved`(= 760412bba16d — 공용 실행 새 판; 옛 001fb62dd3b3 은 승인 별칭이 아니라 걸리지 않음, 옛 폴더는 그대로 — D2-0307 ④).
- `params_from_config`: run v0 와 같은 네 키 + `qa_reserve`·`duty_precedent_articles`·`duty_precedent_max`·`full_run_approval`(= `holdout.study_full_run_approval`). `sample_from_config: holdout.study_sample_limit`. 출력 `id-registry-study-v0`.
- 상태: 네 문답 산출물이 승인되기 전에는 `pmodel status` 에서 단계 `holdout_ids` 가 「막힘(앞 단계가 먼저)」으로 보임(run v0 의 「낡음 — 코드 판 변경」은 그대로이고, `--run v0` 로 따로 돌 수 있음 — D2-0307 ⑤). 정제·혼합이 이 판을 받는 일은 그 단계의 판 올림(P2 — D2-0307 ②).

#### ⑥ 구현자에게(pbench — 판 4 안에서 고침)

1. **제어 입력 파라미터 이름 = 역할 이름**: `contains` → `registry_prior`, `disjoint_from` → `registry_eval`. spine 은 레시피 consumes 의 역할 이름을 그대로 파라미터 이름으로 넣음(`recipe.py` plan_stage `params[role]`) — 지금 이름이면 `IdsParams` 가 `registry_prior` 를 모르는 키로 거부(㉠ 2026-11-01 확인). postcheck 이름 `pbench.contains_prior`·`pbench.sources_disjoint_from` 은 그대로.
2. **셈 조건**(①): `QaReserve` 에 `count_where`·`count_except`, 단위 고르기·셈, 값 오타 `input_invalid`, measure 칸 둘.
3. **참조조문 읽기**(②): `cites()` 를 규칙 1~4 로. 시험 오라클 = `ref_parse.py` 의 예 넷 + 실데이터 305(전체 실행 데이터 점검에서).
4. **study 전용 파라미터 거부**(③-6): `params.schema` 조건을 「qa_domain 없음」으로(지금은 「qa_domain·text 둘 다 없음」).
5. **전체 실행 승인**: 새 파라미터 `full_run_approval`(str `^D2-[0-9]{4}@[0-9a-f]{12}$` | null, 기본 null, `cache_ignore`) + precheck `params.full_run_approved` + 오류 `full_run_not_approved`(human). qa_domain 이 있는 실행이 `--limit` 없이 돌 때 — 값이 null 이거나, 같은 이름(`id-registry-study-v0`) 아래 그 id 의 **표본** 산출물이 없거나, 그 표본의 params(`limit`·cache_ignore 밖)·입력 content_id·도구 판(`tool_version`·`contract_version`)·도구 소스(표본 manifest 의 `derivation_key` 를 지금 도구로 다시 셈한 값 — 판이 같아도 코드가 바뀌면 다름)가 지금 실행과 다르면 거부(한글 문서 변환 hwp2md.md §0 과 같은 대조). text·qa 만인 run(v0·eval)에는 걸지 않음(그 run 들의 params·산출 바이트 불변). recovery: 「표본을 먼저 돌려(pmodel run holdout_ids --run study --limit <config holdout.study_sample_limit>) 사람에게 보고하고, 승인 결정 번호와 그 표본 산출물 id 앞 12자를 config.local.yaml 의 holdout.study_full_run_approval 에 D2-NNNN@<12자> 로 적은 뒤 같은 명령」.
6. **사건 열쇠 칸**(④): 형사법 `courtName`·`caseNum`.
7. **지문 해시 간선**(③-5): 제외 표시 문서 거름 + `qa_doc_edges` 칸.
8. `[parameters]` 다시 생성(`toolspec --write`)·오류·measure 사본 동기화(`--sync-copies`).

#### ⑦ 시험 더함(PB)

PB-50 셈 조건: 115 의 국민권익위원회·질의회신 문항은 단위를 열지 않음, 형사법 요약 문항은 고른 사건에 함께 들되 셈 밖, 없는 값 → `input_invalid` · PB-51 참조조문: 이어받기·`[n]`·「가.」·「구」·괄호·「같은 법」 양성, 「제44조의2」·「제440조」·「도로교통법시행령」 음성 · PB-52 qa_domain 없는 실행 + study 전용 파라미터 → `param_invalid` · PB-53 `full_run_not_approved`(null·표본 없음·params 다름) 와 v0·eval 바이트 불변 · PB-54 저장소 레시피 run study 가 spine 계획을 통과(역할 이름 = 파라미터 이름) · 저장소 시험 `test_p1_close_te.py` 의 `NEW_KEYS_SINCE_HEAD` 에 새 config 키 다섯(`holdout.qa_reserve`·`holdout.duty_precedent_articles`·`holdout.duty_precedent_max`·`holdout.study_sample_limit`·`holdout.study_full_run_approval` — run study 가 읽음).

#### ⑧ 남은 한계

- 입력 밖 원천(행정·민사·뉴스 독해 등)의 문항이 시점 분리·직무 판례를 가리켜도 이 판은 보지 않습니다 — 정제의 경계 검사 몫(문항 단위 표기 수용은 P2 — D2-0307 ②).

### 17.12 원천 사이 같은 사건·같은 지문 — 문항 ↔ 문항 간선, 신뢰성 벤치 배선(2026-11-01 — 데이터 점검 실측·감사 지적 · 설계 범위 결정 D2-0313) — 구현 대기

> **왜**: 전체 실행 산출 `id-registry-study-v0/21570010458a` 에서 법원과 사건번호가 같은데 한쪽 문항만 보존된 쌍이 16(019↔115 4 · 019↔형사법 12 — 데이터 점검 실측, 이 절 작성자가 같은 규칙으로 다시 세어 16 ㉠). 판례 원문이 코퍼스에 없으면 문항 ↔ 문서 간선이 생기지 않고, §17.3 의 간선 셋에는 문항끼리 잇는 길이 없기 때문입니다. 같은 판결의 문항이 학습과 보존 양쪽에 갈리면 그 판결 사실이 학습으로 샙니다. 같은 까닭으로 같은 지문(지문 본문 해시)의 문항끼리도 잇습니다(③ — 사람 결정 D2-0099 ② 「네 키로 이은 연결 성분」). 그리고 신뢰성 벤치가 어느 보존 목록에도 들지 않던 빈틈을 배선으로 막습니다(⑪). 판 4 의 다른 규칙(1차 몫·직무 판례·문서 따름)은 그대로입니다.

#### ① 사건 간선 — 언제·무엇을

- **언제**: `qa_domain` 입력이 있고 `regroup_keys` 에 `case_key` 가 있을 때만(레시피 run `study`). text 전용(run `v0`)·qa 전용(run `eval`)은 이 길을 타지 않습니다.
- **무엇을**: 도메인 문답 기록 둘의 **이음 열쇠(법원, 사건번호)** 가 하나라도 같으면 같은 묶음 — 원천이 같든 다르든, 단위(§17.10 해석 1)가 다르든. 표본 실행(`--limit`)에서는 표본에 든 기록끼리만.
- **제외 표시 기록도 잇습니다** — 사건 열쇠는 본문이 아니라 원천 필드라 지문 해시 간선(§17.11 ③-5)의 「빈·틀 본문」 거짓 양성 길이 없습니다.
- 사건번호 칸 없이 `precedId` 만 있는 기록(§17.11 ④ 「단위만」)은 잇지 않습니다.

#### ② 이음 열쇠 정규화

1. **법원** = 원천 칸 `courtNm` | `courtName` 의 첫 비지 않은 값 → NFC → 모든 공백 지움 → 약칭 넷 풀기(`고법`→`고등법원` · `지법`→`지방법원` · `행법`→`행정법원` · `가법`→`가정법원`) → 괄호 문자 `(`·`)` 지움 → 끝의 `재판부` 지움(원외재판부 표기 「부산고등법원(창원)」·「부산고등법원창원」·「부산고등법원창원재판부」가 하나로). **빈 값이면 열쇠 없음** — 빈 법원끼리도 잇지 않습니다.
2. **사건번호** = `caseNo` | `caseNum` 의 첫 비지 않은 값 → NFC → 모든 공백 지움 → 사건번호 꼴(판 2 문서 쪽과 같은 정규식 — `units.py` `CASE_NO`)을 **전부** 찾음. 병합·본소/반소·참가처럼 쉼표로 여럿이면 **찾은 번호마다 열쇠 하나**(그 기록은 열쇠가 여럿 — 어느 하나가 같으면 이음). 꼴에 맞는 번호가 없으면(심결례 「…호」 등) 열쇠 없음.
3. **같은 열쇠** = 법원 문자열과 사건번호 문자열이 둘 다 같음. 법원 없이 번호만으로는 잇지 않습니다.
- 문항 ↔ 판례 문서의 사건 간선(§17.3)도 run `study` 안에서는 이 열쇠로 찾습니다(문서 쪽 법원도 1단계를 거침). 판 2 문서 ↔ 문서 간선의 법원 정규화는 **그대로**(배선 판 바이트 불변).
- **단위 열쇠(1차 몫 해시 순의 재료 `<법원>|<사건번호 원문 정규화>`)는 지금 그대로** — 약칭 풀기를 단위 열쇠에 넣으면 해시 순서가 바뀌어 1차 몫이 바뀝니다.
- **실측 ㉠**(2026-11-01, 이 절 작성자 — `21570010458a` 의 도메인 입력 넷, 읽기만): 사건번호 칸이 있는 기록 115 63,998 · 019 9,000 · 형사법 50,595(016 없음). 형사법 11,605 건은 법원 칸이 비어 잇지 않음. 같은 번호인데 법원 문자열이 다른 경우 412 가운데 약칭 차이(「서울행법」·「서울가법」·「부산가법」 등)가 120, 나머지는 실제로 다른 법원(예: 대구지방법원·울산지방법원) — **번호만으로 이으면 거짓 양성**이라 법원을 열쇠에 둡니다. 판 2 정규화(약칭 둘)로는 원천 사이에 걸친 열쇠 2,557 · 갈라진 열쇠 16(데이터 점검과 같음), 위 규칙으로는 2,685 · 36(019↔115 24 · 019↔형사법 12). 끌려올 기록 어림 39(115 15 · 019 12 · 형사법 12), 보존과 닿는 가장 큰 묶음 6 기록 — 문서 간선을 뺀 어림이라 실제 값은 새 표본·전체 실행의 measure 로 봅니다.
- **알려진 한계**: 법원 오타·끝 잘림(「서울고등법웝」·「서울중앙지방법」 등, 실측 열 건 안팎)은 풀지 않습니다(맞춤 표를 두면 원천 이름 의존이 생김).

#### ③ 같은 지문 간선(문항 ↔ 문항) — 적용

- **판단: 적용.** 지금 구현은 지문 해시를 「문항 ↔ text 입력 문서」에만 쓰고(text 입력의 해시와 겹칠 때만 기록에 해시를 채움), 같은 지문을 가진 **문항끼리**는 잇지 않습니다. 그런데 `keys_not_applied` 에는 `question_near_dup` 만 있어 이 빠짐이 드러나지 않았습니다(감사 지적). 묶음 키는 사람이 정한 「네 키로 이은 연결 성분」(config `holdout.regroup_unit`, D2-0099 ②)이라 빼는 쪽이 결정에서 벗어납니다. 비용은 이미 훑는 parent 지문 문서를 거름 없이 한 번 훑는 몫뿐입니다.
- **무엇을**: 도메인 문답 기록의 parent 지문 문서(`doc_ref` 가 resolved 인 문서)의 `metadata.triage.dup_group` 이 같으면 같은 묶음 — 원천이 같든 다르든. 값은 공백 정규화 본문의 sha256(`"sha256:…"` — types.toml `metadata.triage_if_present`)이라 원천 사이에도 같은 뜻입니다. **제외 표시가 있는 지문 문서는 잇지 않음**(§17.11 ③-5 와 같은 조건). 언제: `qa_domain` 입력이 있고 `regroup_keys` 에 `context_hash` 가 있을 때만.
- 문항 ↔ text 입력 문서의 지문 해시 간선(§17.11 ③-5)은 그대로입니다. 이 고침 뒤 run `study` 의 `keys_not_applied` 는 `question_near_dup` 하나(그대로) — `context_hash` 는 문항 사이에도 적용되므로 적지 않습니다. run `eval`(판 3) 의 `keys_not_applied` 는 그대로.
- **실측 ㉠**(같은 입력 넷): parent 지문 문서 가운데 해시를 가진 것 115 431 · 016 44,382 · 019 2 · 형사법 129. 지문 해시 하나가 문서 둘 이상에 걸친 것 18,761(016 18,685). 그러나 `21570010458a` 에서 이 해시로 갈라진 묶음은 **0** — 지금 입력에서 보존 단위·쪽은 바뀌지 않고 묶음 이름(`group_id`)만 바뀔 수 있습니다(실측: 016 163개 — 장부 D2-0316, 근거 `work/holdout-study/de4/`). 새 원천(뉴스 독해·151 등)이 들어올 때를 막는 고침입니다.
- **알려진 한계(D2-0313)**: 수집(ingest)은 `dup_group` 을 **한 산출물 안에서**, 본문이 같은 문서가 2개 이상일 때만 답니다(ingest.md §5 `dup_group` 행, `tools/ingest` `qaflow.py` 의 묶음 크기 ≥ 2 조건). 그래서 서로 다른 부모 산출물에 하나씩 있는 같은 본문 지문은 둘 다 값이 비어 **지문 간선이 생기지 않습니다** — 위 「원천 사이에도 같은 뜻」은 값이 있을 때의 이야기입니다. 산출물 사이로 넓히는 일은 P2 로 넘깁니다(조율자 결정). 이 절은 그 범위를 고치지 않습니다.

#### ④ 끌려온 기록의 사유 — `group_closure` 그대로(새 이름 없음)

- 이 간선들로 보존 쪽에 온 기록의 사유는 지금처럼: 1차 몫이 고른 기록은 자기 사유(`case_reserve`·`doc_reserve`), 보존된 문서를 가리키면 `follows_doc`, 그 밖은 `group_closure`.
- 이유: 뜻(같은 묶음이라 함께 보존)이 `group_closure` 와 같습니다. 새 이름이면 types.toml `id_registry` 사유 값과 사본 넷(pbench·derive 같은 파일, prep·mix `UNIT_REASONS`)이 함께 바뀌어 **정제·파생·혼합 도구의 소스가 바뀌고 그 단계 산출이 모두 낡음**이 됩니다. 「어느 간선으로 끌려왔나」는 ⑥ 의 셈으로 충분합니다. **types.toml 변경 없음.**

#### ⑤ 1차 몫·정책은 그대로

- 원천마다 해시 순으로 단위를 열고 셈 합이 목표에 닿으면 멈추는 규칙(§17.11 ①)은 바뀌지 않습니다. 간선은 고른 **뒤** 묶음 닫기에서만 작용합니다(증거 = ⑥ `counted_primary` 와 1차 몫 기록 집합이 이전 전체 실행과 같음 — 신뢰성 벤치는 목표가 없어 1차 몫과 무관).
- 정책은 §17.11 ④ 그대로(묶음에 시점 분리 문서가 있으면 exclude_doc). 이 간선이 옛 묶음 둘을 이으면 `pbench.prior_groups_merged` 에 셈이 오르고, 정책이 다른 옛 묶음을 이으면 `group.closed` 가 실패해 **산출 없이 멈춥니다**(조용히 고치지 않음 — 사람에게 보고).

#### ⑥ measure — `pbench.qa_units` 의 칸(새 measure 이름 없음)

| 칸 | 뜻 |
|---|---|
| `by_source.<원천>.counted_primary`(새) | 1차 몫(사유 `case_reserve`·`doc_reserve` 로 연 단위)의 셈 대상 기록 수. **목표와 대조하는 값** — 원천의 셈 대상이 모자라지 않으면 `counted_primary ≥ target_items` 이고, 마지막으로 연 단위의 셈을 빼면 `target_items` 미만. 목표가 없는 원천은 0(잰 값 — 연 단위 없음) |
| `by_source.<원천>.counted_reserved`(뜻 고침) | 보존된 셈 대상 기록 수 = 1차 몫 + 묶음 닫기·문서 따름으로 끌려온 셈 대상. 목표보다 클 수 있음(예: `21570010458a` 의 019 — 직접 확인) |
| `cross_source_case_edges`(새) | 원천 사이 사건 간선 수 = Σ_열쇠 (그 열쇠의 기록이 걸친 원천 수 − 1). 합집합 순서와 무관한 셈 |
| `same_source_case_edges`(새) | 같은 원천 안 다른 단위를 잇는 사건 간선 수 = Σ_열쇠 Σ_원천 (그 원천 안에서 그 열쇠의 기록이 걸친 단위 수 − 1) |
| `passage_record_edges`(새) | 같은 지문으로 다른 단위를 잇는 간선 수 = Σ_지문 해시 (그 해시의 기록이 걸친 (원천, 단위) 수 − 1) |
| `cross_source_edges`(값 고침) | 판 3 의 「원천 사이 질문 + 보기 일치」 — 도메인 입력 run 에서는 재지 않으므로 **null**(지금 구현은 0 을 박음 — `tool.toml` `[measures]` 머리 규칙 「해당 없는 measure 는 null, 0 은 재어 보니 0」 위반, 감사 지적) |

- **재지 않은 칸은 null(D2-0313)**: 새 칸 셋 중 `cross_source_case_edges`·`same_source_case_edges` 는 `regroup_keys` 에 `case_key` 가 없는 실행에서, `passage_record_edges` 는 `context_hash` 가 없는 실행에서 **0 이 아니라 null** 입니다 — 그 간선을 찾지 않았으므로 「재어 보니 0」이 아닙니다(`tools/pbench/tool.toml` `[measures]` 머리 규칙 「해당 없는 measure 는 null」). 도메인 입력 자체가 없는 run 은 아래처럼 칸을 만들지 않습니다.
- **비슷한 두 칸의 뜻 차이**: `multi_source_components` 는 원천이 둘 이상 섞인 묶음 수이고 **텍스트 원천(법령·판례·행정규칙 문서)도 원천으로 셉니다**(문항 ↔ 문서 간선으로 생긴 묶음 포함). `cross_source_case_edges` 는 **문답 기록끼리만** 같은 사건으로 이은 원천 사이 간선 수입니다(문서 단위는 세지 않음). 그래서 앞의 값이 커도 뒤의 값은 작을 수 있습니다.
- 열쇠별 셈 `qa_doc_edges`(§17.11 ③-5)의 칸 집합 `{doc_ref, case_key, dup_group, group_id}` 은 그대로입니다(그 `case_key`·`dup_group` 은 문항 ↔ 문서).
- 도메인 입력이 없는 run(v0·eval)의 `pbench.qa_units` 꼴과 값은 그대로(새 칸 없음, eval 의 `cross_source_edges` 는 잰 값 그대로).

#### ⑦ postcheck 하나 더 — `pbench.record_links_one_side`

- 도메인 입력이 있을 때: 이음 열쇠(① 의 사건 열쇠 — `case_key` 를 쓸 때, ③ 의 지문 해시 — `context_hash` 를 쓸 때)가 같은 도메인 기록은 **모두 보존 단위가 있거나 모두 없음**. 아니면 `postcheck_failed`(갈라진 열쇠 수·열쇠 종류·원천 쌍만 — 문항 글·사건번호 원문·해시 값은 싣지 않음). `pbench.groups_recheck`(같은 코드로 다시 짓기)와 달리 간선 빠짐 자체를 직접 봅니다.

#### ⑧ precheck 목록(run `study`) — §17.10 「둘」의 갱신

- 도메인 입력 쪽 precheck = `inputs.qa_domain_not_eval_only` · `inputs.qa_domain_sources_wired`(⑪ 의 `eval_use_sources` 원천도 여기서 봄) · **`inputs.count_values_match`**(§17.11 ① 오타 막기 — 구현자가 이름 붙여 더한 것, 승인) · `params.full_run_approved`(§17.11 ⑥-5). 나머지 공통 항목과 순서는 `tools/pbench/tool.toml` `[precheck].items` 가 정본입니다. 이 절은 precheck 를 더하지 않습니다.

#### ⑨ 판 번호·호환·승인 — 표본부터 다시

- **판 4 그대로, `[compat] compatible_from = 3` 그대로**. 이유: 판 4 의 연구용 목록 산출 둘(표본 `8c70cffb3318` · 전체 `21570010458a`)은 승인 전이라 승인된 판 4 연구용 산출이 없습니다(§17.11 과 같은 상황). 배선 판·평가 판은 이 길을 타지 않아 params·산출 바이트·기존 실행 키가 바뀌지 않습니다(증거 = PB-47·PB-58). 새 파라미터가 없어 `[parameters]` 도 그대로입니다.
- **전체 `21570010458a` 는 승인하지 않습니다** — 새 코드의 단독 재검사에서는 다시 고른 단위가 달라 `pbench.selection_recheck` 로 걸립니다(정상). 폴더는 그대로 둡니다(불변).
- **표본 먼저 — 새 코드로 표본을 다시 돌리고, 그 표본 id 로 전체 실행 승인을 다시 받습니다.** 옛 승인(표본 `8c70cffb3318`)은 새 코드의 전체 실행을 열지 못합니다: 도구가 승인 값의 표본 manifest 의 `derivation_key` 를 지금 도구로 다시 셈해 도구 소스가 바뀌었음을 잡고(`full_run_not_approved` — 「도구 소스가 다름」, §17.11 ⑥-5), ⑪ 로 입력(신뢰성 벤치)·파라미터(`eval_use_sources`)도 달라집니다. 사람이 `config.local.yaml` 의 `holdout.study_full_run_approval` 을 새 결정 번호@새 표본 id 로 고쳐 적습니다.
- **새 표본 점검에 더할 것**: 갈라진 사건 열쇠·지문 해시 0(⑦), 1차 몫 기록 집합과 `counted_primary` 가 같은 크기의 옛 표본 `8c70cffb3318` 과 같음(신뢰성 벤치 몫 밖), 신뢰성 벤치 기록이 모두 사유 `eval_use`·정책 exclude_item, 원천 사이 간선 셈. 전체 실행 점검에는 끌려온 기록 수가 ② 의 어림(39)과 크게 다르면 원인 보고를 더합니다.

#### ⑩ 승인 대기 줄 — `[run].approval_param`

- `tools/pbench/tool.toml` `[run]` 에 `approval_param = "full_run_approval"` 를 선언합니다(이 회차에 적음 — tool.toml 은 도구 소스 digest 밖이고, 이 키는 실행 키에 들지 않음). 효과: run `study` 의 전체 실행 승인 값이 비면 `pmodel status` 가 「사람 입력 필요」 줄에 config 키 `holdout.study_full_run_approval` 을 보이고 전체 실행을 띄우지 않습니다(spine.md §5.18.5). run `v0`·`eval` 은 레시피가 이 파라미터를 싣지 않아 해당 없음.
- **이 범위 밖(보고만)**: `tools/pdf2md/tool.toml`·`tools/hwp2md/tool.toml` 도 `full_run_approval` 을 `cache_ignore` 에 두고 precheck 로 판정하지만 `[run].approval_param` 이 없어, spine 의 승인 대기 줄에 잡히지 않습니다 — 그 도구 계약 회차에서.

#### ⑪ 신뢰성 벤치 배선 — 정본 한 곳에서 받기

- **빈틈**: 신뢰성 벤치는 권리가 train allow(평가 전용은 권리가 아니라 사용 결정 D2-0095)라 평가 목록(권리 train deny 원천만 — §17.2)에 들지 않고, §17.11 「값」에서 이 run 에도 `eval_use_sources` 를 주지 않아 **어느 보존 목록에도 없었습니다**(감사 지적). 그러면 하류가 보존 목록만 보고는 그 문항을 학습에서 막지 못합니다.
- **배선**: 사람 결정의 정본 키 `qa.trustbench_exception`(ingest 설정) 안에 그 예외가 덮는 원천을 `sources: [aihub_trustbench]` 로 적고(키 이름과 D2-0095 가 이미 정한 대상을 기계가 읽게 적은 것 — 새 기준 아님), 레시피 run `study` 가 `params_from_config: eval_use_sources: qa.trustbench_exception.sources` 로 받습니다. `holdout` 쪽에는 다시 적지 않습니다(한 곳).
- **입력**: `qa_domain` 에 `art://ingest/aihub-trustbench-qa@approved` 를 더합니다(precheck `inputs.qa_domain_sources_wired` 가 요구). **그 승인 판이 필요합니다** — 지금 `ingest/aihub-trustbench-qa` 에는 승인 별칭이 없습니다(산출 `afbe75513aa6` 하나, `pmodel status` 의 register 줄 「결정 대기(승인)」). 승인 전에는 run `study` 가 「앞 단계가 먼저」로 막힙니다 — 데이터 점검 → 승인이 새 표본보다 먼저입니다.
- **결과**: 신뢰성 벤치 기록 전부가 사유 `eval_use`·정책 exclude_item 단위로 이 목록에 들어갑니다(§17.3 표 — 구현됨). 사건·지문 열쇠가 없어 ①·③ 간선과는 닿지 않습니다.

#### ⑫ 구현자에게(pbench — 판 4 안에서 고침)

1. `study.py`: 이음 법원 정규화 함수(② 1 — `units.norm_court` 결과에 약칭 둘·괄호·끝 `재판부` 를 더함). 기록 요약(`DRec`)에 이음 열쇠(이음 법원, 정규화 사건번호들) 칸을 두고, **단위 열쇠(`unit_key`)와 그 재료는 바꾸지 않음**. 문서 쪽 사건 색인(`by_case`)의 열쇠도 이음 법원으로(run study 안 — `units.link` 는 손대지 않음).
2. `study.py` `read_inputs`: `context_hash` 를 쓰면 resolved `doc_ref` 의 parent 지문 문서 해시를 **거름 없이**(text 입력 해시와 겹치는지와 무관하게) 기록에 채움 — 제외 표시 문서는 채우지 않음. 문항 ↔ text 문서 간선은 지금처럼 text 쪽 색인에 있을 때만.
3. `study.py` `build()`: 도메인 입력일 때 기록 노드끼리 사건 이음 열쇠 간선(`case_key`)·지문 해시 간선(`context_hash`). 사유 배정 순서는 그대로(④).
4. measure 칸(⑥): `counted_primary`(원천별)·`cross_source_case_edges`·`same_source_case_edges`·`passage_record_edges`, 도메인 입력 run 의 `cross_source_edges` = null(지금 `study.py` 의 `"cross_source_edges": 0`). 도메인 입력이 없으면 새 칸을 만들지 않음.
5. postcheck `pbench.record_links_one_side`(⑦) — `checks.py` `post_ids` 와 `tool.toml` 의 ids run `postcheck` 목록(`pbench.groups_recheck` 뒤).
6. 문안 사본: `tool.toml` `[measures]` 의 `pbench.qa_units` 주석과 `meaning.py` 의 같은 문구 — `counted_reserved` 의 「목표와 대조하는 값」을 「1차 몫에 끌려온 셈 대상까지 — 목표보다 클 수 있음」으로, 새 칸 뜻·`cross_source_edges` null 조건을 더함. 사본 동기화(`--sync-copies`).
7. 파라미터 `eval_use_sources` 의 doc 문구(`params.py` → `[parameters]` 다시 생성): 「config holdout.eval_use_sources」를 「config qa.trustbench_exception.sources(ingest 설정 — 정본 한 곳)」로. 값의 꼴·기본은 그대로.
8. 하지 않을 것: types.toml·derive·prep·mix 사본(사유 이름 그대로), 새 파라미터(없음), `contract_version`·`[compat]`, `units.py` 의 판 2 정규화. `[run].approval_param`·레시피·config 는 이 회차 계약 담당이 적음(⑩·⑪).

#### ⑬ 시험 더함(PB)

- **PB-55 원천 사이 같은 사건(16쌍 꼴 — 음성 대조)**: 합성 도메인 입력 둘 — 원천 A(019 꼴 `courtNm` 「서울고등법원」·`caseNo` 「2019나1234,2019나5678(병합)」)와 원천 B(형사법 꼴 `courtName` 「서울고등법원」·`caseNum` 「2019나5678」), 판례 원문 없음. A 의 사건이 1차 몫에 들면 B 의 기록도 보존·같은 `group_id`·사유 `group_closure`. 음성: 이음 간선을 끈 빌드(monkeypatch)의 산출은 `pbench.record_links_one_side` 로 실패.
- **PB-56 정규화 양성·음성**: 양성 — 공백 섞인 번호(「2019 나 1234」)·NFD 입력·약칭(「서울행법」↔「서울행정법원」·「서울가법」·「고법」·「지법」)·원외재판부 표기 셋. 음성 — 같은 번호·다른 법원(대구지방법원·울산지방법원), 법원 빈 값 둘, `precedId` 만 있는 기록, 사건번호 꼴이 없는 번호(「…호」).
- **PB-57 1차 몫 불변**: 같은 입력에 간선이 있는 빌드와 없는 빌드의 1차 몫 기록 집합·`counted_primary` 가 같음. 약칭 법원 단위의 해시 순서(단위 열쇠)가 지금 구현과 같음.
- **PB-58 옛 판 불변**: run v0(text 전용)·eval(qa 전용) fixture 의 산출 파일 바이트·`params_hash`·`pbench.qa_units` 꼴과 값(eval 의 `cross_source_edges`·`keys_not_applied` 포함)이 이 고침 전과 같음(PB-47 의 연장).
- **PB-59 measure 값**: 열쇠 하나에 원천 셋 → `cross_source_case_edges` 2, 같은 원천 두 단위 → `same_source_case_edges` 1, 같은 지문 문서 둘(다른 원천) → `passage_record_edges` 1. `counted_primary ≤ counted_reserved`, 목표에 닿고 마지막 단위를 빼면 목표 미만(셈 대상이 모자라지 않는 합성). 도메인 입력 run 의 `cross_source_edges` 가 null(0 이면 실패 — 음성).
- **PB-60 제외 표시**: 한쪽 기록이 `triage.exclude_reason` 을 가져도 사건 간선으로 같은 묶음(셈에는 들지 않음 — §17.11 ③-4). 제외 표시가 있는 지문 문서는 지문 간선을 만들지 않음.
- **PB-61 같은 지문 간선**: 서로 다른 원천·다른 문서 id 의 지문 문서가 같은 `dup_group` 이면 그 문항들이 같은 쪽 — text 입력에 그 해시가 없어도. `keys_not_applied` = `["question_near_dup"]`.
- **PB-62 결정성**: 두 번 실행 바이트 같음. 도메인 입력 순서를 바꿔도 단위·`group_id` 같음.
- **PB-63 postcheck 음성 대조**: 산출 units 에서 끌려온 기록 하나를 빼면 `pbench.record_links_one_side` 실패(메시지에 문항 글·사건번호 원문·해시 값 없음 — PB-48 의 연장).
- **PB-64 precheck 목록 정합**: `inputs.count_values_match` 가 `tool.toml` `[precheck].items` 에 있고 값 오타에서 `input_invalid`(PB-50 의 이름 고정).
- **PB-65 신뢰성 벤치 배선**: 저장소 레시피 run study 의 spine 계획에 `eval_use_sources = ["aihub_trustbench"]`(config `qa.trustbench_exception.sources` 에서)와 `qa_domain` 다섯이 실리고, 합성 실행에서 그 원천 기록 전부가 `eval_use`·exclude_item. `qa_domain` 에서 그 입력을 빼면 `inputs.qa_domain_sources_wired` → `input_missing`.
- **PB-66 승인 대기 줄**: `[run].approval_param` 선언 뒤 run study(승인 값 null)는 `pmodel status` 에서 「사람 입력 필요」(`holdout.study_full_run_approval`), run v0·eval 의 run_key·상태는 선언 전과 같음. 옛 표본(도구 소스가 다른) 승인 값 → `full_run_not_approved`.
- 저장소 시험 `test_p1_close_te.py` 의 `NEW_KEYS_SINCE_HEAD` 에 새 config 키 `qa.trustbench_exception.sources`.

### H20 정제 표 수 경계 계약

정제 판 2 측정값 prep.tables_by_outcome_tables가 있으면 box_kept는 0 이상 정수여야 하고 실제 남은 괘선 표 블록 수와 정확히 같아야 합니다. 누락·음수·다른 값은 table.box_normalized로 거부합니다. 판 1의 prep.box_tables.kept도 계속 받습니다. 판 1은 기존 규칙을 유지합니다. pbench는 A1에서 기준 판으로 복구했으므로 이 수용은 H20 D의 판 올림과 함께 적용합니다. derive·mix도 사본만으로 판 2 수용 완료로 보지 않으며 D에서 marks·속성과 함께 정합합니다.


### H20 D 계약 판 5 — 정제 판 2 경계 수용

prep2 제외 사유 13값과 엄격한 표 잔존수 경계를 derive와 바이트 동일 typechecks 사본으로 함께 수용한다. mix의 사본 집합도 맞춘다. 현재 ids의 평가/연구 목록은 정제 입력을 받지 않으므로 원천·params·보존 선택·registry/units 생성 규칙은 바꾸지 않는다. holdout의 정제 parent 경계는 새 값과 표 수지를 수용한다. compatible_from=3은 ids 내용 규칙 불변의 기존 근거를 유지한다. 판5/소스 변화로 run_key는 바뀐다.

D2-0337에 따라 새 코드의 연구·평가 표본→허용된 전체를 재생성하고 registry.json·units 샤드의 경로 집합과 압축 bytes를 옛 승인 판과 대조한다. resolved_config의 판·measures·실행 metadata 변화는 내용 변화와 분리한다. 새 study 전체 승인값이 필요하면 실행/승인 자리 초안만 기록한다. 실제 승인·철회·config.local 변경은 하지 않는다. 내용이 같을 때만 새 판 승인+옛 판 철회 명령 초안을 준비하며 옛 폴더를 보존한다. 내용 차이가 나면 해당 교체 작업을 중단한다.

## 18. P3 계약 안건 — v0.1 묶음 규칙·오염 대조·문항 카드 (사람 결정 D2-0384 · D2-0383 ②, 계약 문안만 — 구현 없음, 2026-11-06)

> 근거: `docs/research/2026-11-06_p3-design-direction.md`(종합 — 설계 방향 1~10 채택)와 조사 A(`…_p3-holdout-contamination-stats.md`). 지금 구현(판 5)은 바뀌지 않습니다. 이 절은 P3 의 `holdout`(id_registry **v0.1**·eval_suite·차단목록) 계약 판을 올릴 때의 문안이고, 판 번호·tool.toml·types.toml·시험은 구현 회차에 함께 정합니다. 2026 시험 문항 원문은 이 문서·measure·보고 어디에도 싣지 않습니다(봉인 문항 평문 금지 — 논문 부록 포함).

### 18.1 질문 근접 중복 = 길이 적응형(D2-0384 A1 · 설계 방향 2)

- config `holdout.regroup_unit` 의 `question_near_dup` 을 **길이 적응 문턱**으로: 틀 문구를 지운 뒤 길이가 짧은 질문은 **완전 일치 쪽**(정규화 뒤 같은 문자열), 긴 글은 **Jaccard 0.8**(글자 5-그램 MinHash·LSH), 사이는 선형. 이유: 글자 5-그램에서 한 글자 치환의 Jaccard 는 (L−9)/(L+1) 이라 짧은 질문에서는 고정 0.8 이 한 글자 차이도 놓침(조사 A §0 ② ㉠).
- **경찰시험 기출은 줄기 + 정렬한 보기**를 함께 대조(보기 순서만 섞은 중복도 잡히게 — 조사 A §1.3; 줄기만으로는 대부분이 짧은 쪽 — 조사 A §1.4 ㉠ 실측 분포는 그 문서를 직접 확인). 재료는 판 3 의 기출 묶음 열쇠와 같은 필드(원천이 적어 둔 줄기·보기 — 제목·본문 휴리스틱으로 줄기를 떼지 않음).
- **구간 끝값**(완전 일치 쪽 길이·0.8 시작 길이)은 이 계약 회차가 **표본 정밀도**(사람 확인 표본)로 맞춰 config 에 새 키로 등록하고 근거를 이 절에 적음(조사 A 의 예시 구간은 출발점). 값을 고르는 일은 그 회차의 사람 확인 몫.
- measure: 길이 구간별 묶인 쌍 수·성분 크기 분포(지금 `pbench.groups` 칸에 구간 열 더함). 거대 성분 경보 문턱은 Q2-097(선행 연구 없음 — 우리가 처음 정하는 값).

### 18.2 묶음 = 분할 연결 성분, eval 이 그대로 씀(D2-0384 A6)

- eval_suite 문항의 `group_id` 가 분할에 쓴 **연결 성분**과 같은 정의임을 계약으로 고정(이미 그 값 — 이 절은 「eval 의 묶음 bootstrap 이 이것을 묶음으로 씀」을 소비자 요구로 적음). postcheck 한 줄 더: `suite.group_matches_registry`(문항 group_id = registry 의 그 단위 묶음).

### 18.3 시점 분리 기준점 = 모델 공개일(D2-0384 A4)

- 「모델별 공개 컷오프 등록」(D2-0040, 계획 P3 완료 조건)은 **모델 공개일**로 — 정본은 config 모델 등록부 `base_model.models.<이름>.released`(D2-0383 ②; 모델 이름·날짜를 pbench 에 따로 두지 않음).
- pbench 는 문항마다 **문항 시점**(시행일·선고일 — 원천이 적어 둔 필드)을 문항 묶음에 싣고, 모델마다 「시점 분리」 몫을 가르는 일은 eval(eval.md §14.6)이 체크포인트의 `released` 와 대조해 함. config `holdout.recent_precedent_after`(시점 분리 판례의 전역 절단)는 그대로이고 모델별 재절단의 기준만 공개일로.
- 2026 최종 보존분보다 뒤에 공개된 기준점 모델이 있으면 그 모델의 `final_heldout` 결과에 「노출 가능」 표지(조사 A §0 ④).

### 18.4 오염 판단은 학습 자료와의 실제 겹침으로(D2-0384 A5 · 설계 방향 1)

- 이름 정리: `contam_report` 의 생산자는 pbench — **학습 자료와의 겹침 대조 결과**(문항별 적중 표지). 회원 추론 탐침 결과는 eval 의 `contam_canary` 참고 열(설계 §4 eval 행의 「contam_canary → contam_report」 문안은 이 뜻으로 읽음).
- 회원 추론 탐침(완성 시험·Min-K%)은 **참고 열**. 연도별 탐침 비교(설계 §8-7 의 옛 문안)는 분포 이동과 섞여 증거가 못 되므로 쓰지 않음.
- 「탐침 양성 제외」 민감도의 **「양성」 = 학습 자료 겹침 대조 적중 + 모델 공개일 이전 문항**. 겹침 대조 적중은 pbench `contam_report`(뒤로 목록 — 학습 자료 쪽 대조 결과)의 문항별 표지, 공개일 조건은 eval 이 붙임. config `holdout.contamination_probe_policy` 값 이름은 그대로(내용만 바뀜).

### 18.5 판정 규칙의 작동특성 사전 등록(D2-0384 A2·A3 · 설계 방향 5)

> **D2-0447(2026-11-12)**: 사람 표본 감사 단계가 빠짐 — 아래 「감사 강등 규칙의 작동특성·오류 유형·감사 100 의 Wilson 구간」은 P3 에서 쓰지 않음(역사 기록). 봉인 승인은 기계 검사와 수치로(§20.7).

> **D2-0420(2026-11-10)**: 중단 규칙이 빠져 「악화 규칙의 오경보율 등록」은 필요 없음(역사 기록). **감사 강등 규칙의 작동특성·오류 유형 구분·Wilson 구간**은 문항 카드의 품질 보고에 그대로 쓰이므로 유지하되 「사전 등록」은 분석 계획 고정 문서(학습 단계 시작 직전(늦어도 P7.5 pilot 시작 전))에 적는 것으로 읽음.

- 「악화」 규칙(config `stop_rule.g1_any_task_negative`)은 그대로 두고 오경보율을 1차 사전 등록 문서에 숫자로(값은 D2-0384 A2 행).
- **감사 강등 규칙**(config `holdout.audit_sample_per_task`·`audit_max_error_rate`)은 그대로 두고 작동특성(참 오류율별 강등 확률 — 조사 A §0 ⑤ ㉠ 표)을 사전 등록에 · 문항 카드의 감사 결과에 **오류 유형을 나눠** 셈 — 최소 셋: 정답 열쇠 오류 · 문항 자체 결함(보기·지문) · **시점 지남**(법령 개정 전 열쇠 — 개정 법령을 배운 모델을 깎음). 법령 문항에는 기준 시점 필드를 실음.
- 소표본 점수(기출 과목별 하위 점수·감사 100)의 구간은 Wilson·베타 사후(카드의 Wilson 95% 는 계획 P3 완료 조건 그대로).

### 18.6 누출 통제 실험 = 무작위 배정 실험(설계 방향 3)

- 계획 P3 「고정 전 측정」의 의도적 누출 통제 실험(A/B/C/D + sham)을 **무작위 배정 실험으로 등록**: 문항을 갈래에 무작위로 나눔 · 주입 위치 = mix 의 실제 배치(전 구간 + 감쇠 구간) · 반복 1회와 k회 · 같은 분포의 비문항 글을 넣는 sham 갈래. 이 실험이 의미 층 재현율과 파생 층 임계(Q2-006)의 라벨을 줌. pbench 는 갈래 배정 목록(문항 id → 갈래, 시드)을 내는 쪽 — 실험 실행은 mix·cpt·eval.

### 18.7 새 오염 경로 둘 — P3 할 일(D2-0384)

1. **KMMLU 의 경찰 관련 시험 출처 문항**(KBL 논문 서술 — KMMLU 원문 미확인): 외부 벤치 KMMLU-Redux·KMMLU-Pro(이미 반입 — config `holdout.external_benchmarks`)와 **경찰시험 기출 보존분**(gate·reserve)의 겹침 대조 — 18.1 과 같은 길이 적응 규칙, 기출은 줄기 + 보기. 적중은 문항 카드와 contam_report 에 표지(어느 쪽에서 뺄지는 적중 수를 보고 사람 결정).
2. **경찰간부후보 시험을 포함한 공개 시험 리더보드**(미확인): 존재·공개 범위를 확인해 기출 보존분이 공개 평가에 쓰였는지 기록(확인 결과는 조사 문서로 박제 — 원천 반입이 아니면 도구 입력 아님).
- 둘 다 ~~1차 사전 등록 전~~ 평가 묶음 봉인 전(D2-0420 시점 정리: P3 완료 조건)에 끝냄(결과가 보존분 구성을 바꿀 수 있음).

### 18.8 그 밖(D2-0384 B5·B6)

- KCL 은 다지선다만 문항 묶음에(§4.1 외부 갈래가 `kind = choice` 만 받으므로 지금 규칙으로 충족 — 서술형은 ingest 산출에 보관만).
- 문항 SNR 은 eval 이 재서 **보고만** — 판정 묶음 구성(과제 넣고 빼기)에 쓰지 않음. 낮은 과제는 표본 감사 우선 대상 표시만.

### 18.9 영향받는 선언·구현 항목(구현 회차)

- `tools/pbench`: 길이 적응 근접 중복 · 기출 줄기 + 보기 대조 · 문항 시점 필드 · 감사 오류 유형 · `suite.group_matches_registry` · 누출 통제 갈래 배정 목록 · KMMLU ↔ 기출 겹침 대조.
- types.toml `eval_suite`(문항 시점·과제 카드의 `decoding` 표시)·`id_registry`(근접 중복 구간 정보) — record 키 추가는 판 올림.
- config 새 키(구간 끝값) — 이 계약 회차가 등록할 때 `test_p1_close_te.py` 의 선언 집합도 함께.

### 18.10 평가 문항 출처 — 기출 포함, 자동 생성은 상당한 주의(사람 지시 D2-0385 ①②)

- **경찰시험 기출은 평가 시험에 포함**(D2-0385 ①): 지금 설계 그대로 — 기출은 ~~판정 몫~~(D2-0420: 판정 시험이 빠져 **최종 평가 보조 후보 몫 — §18.12**)(final_aux — 옛 gate_once, config `holdout.polqa_split` 의 gate)·최종 보존 몫(reserve → final_heldout)·tune 으로 나뉘어 묶음에 들어가고(18.1 줄기 + 보기 대조로 묶음), 과목 필드(원천이 적어 둔 값)를 문항에 실어 eval 이 과목별 하위 점수를 냄(eval.md §14.8). 기출 원천 행·census 가 없으면 final_aux 를 봉인하지 않음(계획 P3 완료 조건 그대로).
> **D2-0445·D2-0446(2026-11-12) 갱신**: 아래 ①(「final_aux·final_heldout 에 사람 저작 문항만 · 생성 문항은 판정 밖 보조 묶음으로만」)은 **사람 저작 묶음 셋에 한해** 그대로이고, 최종 평가에는 사람 전수 검수를 통과한 생성 문항이 **별도 봉인 묶음(생성 갈래, tier `final_heldout`)** 으로 더해집니다 — 출처 표지·출처별 보고·문항 단위 학습 차단. 정본 §20.3 ⑩·§20.4. ②③ 의 「품질 근거를 문항 카드에 · 목표 품질 미달이면 비워 둠」은 사람 전수 검수(D2-0446 ③)로 대체.

- **평가 문항 자동 생성은 상당한 주의 대상**(D2-0385 ②): 모델로 치안 분야 벤치를 자동 생성하는 일은 별도 과제에서 몇 달째 목표 품질에 이르지 못해 시험을 되풀이하고 있음. 그래서 pbench 는 ① final_aux·final_heldout 묶음에 **사람 저작 문항만** 넣음(지금 규칙 그대로 — types.toml `bench_candidates` 주석: provenance 등급 human 만, 모델 초안 + 전문가 검토 문항은 main 안 따로 묶은 보조로만, D2-0089·0091 ①·0094 ①; 우리 파이프라인이 생성한 문항은 판정·최종 보존에 들어가지 않음) ② 이미 정해진 생성 평가 자리(경찰백서·매뉴얼·교재 평가 문항 생성 계획 — Q2-120·D2-0232, CaseSynth 평가용 골격 — D2-0118 ③)도 판정 밖 보조 묶음으로만 받고, 받기 전에 품질 근거(사람 확인 표본의 정답·근거 오류율 — 표본 감사와 같은 꼴)를 문항 카드에 실음 ③ 목표 품질에 못 미치면 그 보조 묶음을 비워 두는 것이 기본(대체 생성으로 채우지 않음).
- 구현 항목: postcheck `suite.gate_human_authored_only`(final_aux·final_heldout 문항이 모두 provenance 등급 human — 지금 거름을 산출 쪽에서 한 번 더 확인) — 음성 대조 = 모델 초안 문항 하나를 섞은 fixture.

### 18.11 v1 재사용 반영 — 보존·차단목록·오염 대조(영역 3, D2-0390 · D2-0389 ②, 계약 문안만 — 구현 없음, 2026-11-06)

> 근거: `docs/research/2026-11-06_p3-v1-reuse-audit.md` 영역 3(판정 표 3-1~3-15)·§0.2 교훈 7. v1 코드는 import 하지 않고 **복사·정리**(D2-0001·0007). 줄 번호는 v1 원본을 읽어 확인(㉠ 2026-11-06 — 감사 표기와 다르면 아래가 맞음). 18.1~18.10 의 규칙을 바꾸지 않고 「무엇으로 짓나」만 더합니다.

**① 고쳐서 가져올 것(구현 지시 — 구현 회차 tool-builder)**

| v1 출처(줄) | 가져올 것 | 고칠 점 · v2 자리 |
|---|---|---|
| `dsm/pipeline/dsm_core/blocklist.py:20-79` `norm_tokens`·`hash16`·`shingles`·`short_text_entry`(3-1) | 어절 슁글 해시(blake2b-64) · 짧은 글 전체 일치 항목 `w<어절 수>:<해시>` | 정규화는 v1 `norm_tokens` 가 아니라 **v2 `norm.py` 의 `norm-1`** 하나로(쓰는 쪽·읽는 쪽이 같은 함수 — 이미 그 머리말의 교훈) · 단위(어절/글자)와 n 은 18.1 의 구간 끝값과 같은 회차에 **표본 정밀도로** 정해 config 새 키로(v1 의 13 은 끝까지 측정 미정 — 교훈 4) · 전역 캐시(`_STATUTE_CACHE`, :57)는 인스턴스로 · 규칙 판 이름(`ovl-1`) · 조문 슁글 빼기(`statute_shingles`)는 쓰지 않음 — 원천 문서는 파생 층으로 막지 않음(D2-0125), 조문 인용 문항은 18.4 민감도 열의 표시로만. 자리: 18.4 학습 자료 겹침 대조(`contam_report`)·18.7 ① 의 긴 글 쪽 |
| `dsm/pipeline/stages/s04_evalset/run.py:1713-1782` `blocklist_short_text*`·`blocklist_answer_token_vocab`·`is_answer_token_only`·`short_entry`(3-2) | 짧은 글은 전체 일치로 등재하되 **최소 어절 미만**과 **「내용 없는 답 토큰」만으로 된 글**(O/X·갑을 개수 꼴)은 등재하지 않고 버린 것을 사유별로 셈 | 어휘는 config 새 키로(18.1 구간 끝값과 같은 회차·같은 축 — 어절 수만으로는 안 갈린다는 v1 실측 주석 :1741-1744) · **어휘 대조를 정규화 전에**(정규화가 `○`·`×` 를 지우는 경우 — v1 머리 경고) · 버린 수 measure `pbench.overlap_skipped_by_reason`. 자리: 18.1 짧은 질문 완전 일치 쪽 |
| `dsm/pipeline/stages/s04_evalset/run.py:1868-1879`(3-3) | 기출 한 문항을 표면형 넷으로 등재: 원순서(발문 + 지문 + 보기) · **보기 정렬**(:1876) · 보기 단독(:1877) · 발문 단독 | 보기 단독·발문 단독은 위 짧은 글 규칙을 거쳐서만(짧은 보기 오탐) · 18.1 「기출은 줄기 + 정렬한 보기」의 직접 선례 — 대조 열쇠는 원천이 적어 둔 줄기·보기 필드(제목·본문 휴리스틱 금지). 자리: 18.1·18.7 ① |
| `dsm/pipeline/stages/s04_evalset/run.py:143-145` `stem_key` · `:397-476` `unit_stem_link`(3-4) | 발문 NFC + 공백 전부 제거 → 완전 일치로 해마다 되풀이 출제를 한 묶음으로, few-shot 예시 풀에서 뺌 | 범위를 「줄기 + 정렬 보기」로 넓힘 · 정규화는 `norm-1`(NFC·casefold·공백·문장부호 제거)로 하고, v1 규칙과 표본에서 묶음 수를 맞대 차이를 기록(괄호 주석 제거 여부는 표본으로 — v1 실측 비교는 `SP04_evalset/research/2026-08-23_first_real_run.md` §1.1 직접 확인). 자리: 18.1 짧은 쪽 끝 · 기출 묶음 열쇠 |
| `dsm/pipeline/stages/s03_augment/_s03lib/benchgate.py:727-787`(파일 끝) `blind_baselines`(3-8) | 찍기 기준선 둘(균등 1/보기 수 · 다수 정답 비율)과 하위 칸의 한쪽 쏠림 표시 | 열쇠를 v1 문항 꼴(`_ask_key`)이 아니라 **과제 카드 필드**(과제·정답 꼴·보기 수)로. 자리: 문항 카드 「우연 정답률·선택지만 기준선」(D2-0128 ③) |
| v2 `tools/prep/src/pmodel_prep/dedup.py` `oph_signature`·`band_keys`·`shingle_set64`·`jaccard`·`candidate_prob`·`UnionFind`(감사 「v1 에 없어 새로」) | 한 번 훑기 MinHash·LSH 밴드·정확 Jaccard·연결 성분(결정적 crc32) — 질문 근접 중복의 긴 쪽(Jaccard 0.8) | v1 평가 쪽에는 MinHash·연결 성분이 없음 → **v2 prep 의 함수를 pbench 로 사본**(도구 간 import 금지). 사본 함수는 정본과 소스가 같아야 함(계약 시험이 함수 소스 조각을 대조). 셈 단위·n 은 pbench 상수(글자 5-그램 — 18.1)로 — prep 의 문서 단위 `SHINGLE_N = 20` 을 쓰지 않음 |

**② 참고(설계 재료만)**: 3-5 차단목록 산출 머리말의 원천별 통계·「빠진 원천」 기록 꼴 → `blocklist` measures 에 같은 꼴(없는 것을 적음, 버린 것도 고유 수로) · 3-6 조문 인용 이중 점수 → 18.4 민감도 열과 같은 꼴(eval) · 3-7 IDF 가중 보조 점수(`dsm_core/contam_score.py`) → 참고 열 후보, 우선순위 낮음(v1 본 실행에서 새로 잡은 문항 0 — 교훈 L8) · 3-9 `tools/decontam_audit.py`·`suspect_audit.py` 머리말의 「산출물에서 처음부터 다시 센다」 → 아래 ④ 시험 · 3-10 `tools/blocklist_impact.py` → v0.1 의 「빠지는 토큰 표」(계획 P3 고정 전 측정 B11) · 3-11 `no_context_probe.py`·`context_gain.py` → 문항 카드 「문맥 없이 풀기」는 eval 이 오프라인 순전파로(뒤로) · 3-15 합성 기록 단위 분할 → 선례일 뿐(v2 는 연결 성분).

**③ 쓰지 않음(불가)**: 3-12 삼중 따옴표 JSON 복구(이미 `tools/ingest/.../adapters/benchitems.py`) · 3-13 실행 중 HF 내려받기(v2 는 P1 ingest 에서 판·해시 고정 — D2-0162 ⑥) · 3-14 **조립 단계에서만 거는 차단**(v1 `contracts/corpora.yaml:104` `blocklist_required: s06#decontam` — 차단목록을 혼합에서만 적용).

**④ 수용 시험(PB 판 다음 — 교훈을 시험으로)**

| # | 시험 | 음성 대조 |
|---|---|---|
| PB-67 | 보기 순서만 섞은 기출 쌍 → 「보기 정렬」 표면형으로 같은 묶음 · 대조 열쇠가 원천 필드(줄기·보기)에서 옴 | 원순서만 등재하는 대역 → 못 묶어 잡힘 |
| PB-68 | 「내용 없는 답 토큰」(O/X 꼴)만인 보기·짧은 발문 → 차단·대조 항목으로 등재 안 됨, 사유별 수 measure · 정규화가 지우는 기호(`○`·`×`)도 어휘로 걸림 | 짧은 글 규칙을 끈 대역 → 오탐 항목 생겨 잡힘 · 정규화 뒤에 어휘를 대조하는 대역 → 기호 꼴을 놓쳐 잡힘 |
| PB-69 | **postcheck 독립 재셈**(v1 L10 — 자기 인증 금지): 묶음·겹침 적중·차단목록 항목 수를 산출물에서 처음부터 다시 셈 — 재셈 모듈은 산출 모듈을 import 하지 않음(정적 시험) | 산출 measures 의 수를 하나 틀리게 쓴 산출물 → postcheck 가 잡음 · 재셈이 산출 함수를 부르는 대역 → 못 잡아 시험이 잡음 |
| PB-70 | **차단은 생산 도구마다**(v1 3-14 의 반대): 보존 문항 하나를 심은 파생 산출(derive·synth fixture) → 그 생산 도구의 postcheck 가 차단목록 v0 대조로 잡음 — 혼합(mix)까지 가지 않음 | 생산 도구 postcheck 에서 대조를 뺀 대역 → mix 에 가서야 걸려 시험이 잡음. (같은 꼴의 시험을 derive·synth·mix 계약 회차가 각 도구에 둠 — 번호는 그 회차가 정함, 지금은 이 문서에만) |
| PB-71 | 찍기 기준선: 정답 80% 가 한 자리인 fixture 과제 → 카드에 다수 기준선 0.8 과 쏠림 표시, 열쇠가 과제 카드 필드 | v1 `_ask_key` 꼴 열쇠 대역 → 과제가 바뀌면 칸이 비어 잡힘 |
| PB-72 | 근접 중복 함수 사본: pbench 사본 함수의 소스 = prep 정본 · 같은 입력에서 같은 연결 성분 | 사본 한 줄을 바꾼 대역 → 대조 실패 |
| PB-73 | KMMLU ↔ 기출(18.7 ①)이 18.1 과 **같은 규칙·같은 코드 경로**로 대조됨(fixture: KMMLU 꼴 문항이 기출 줄기 + 정렬 보기와 같음 → 적중) | 다른 정규화를 쓰는 대역 → 적중 수가 달라 잡힘 |

- ~~표본 감사 표집·감사 카드 Wilson 구간은 판정 통계 라이브러리의 사본으로(`docs/tools/verdict.md` §1 — `lr-1`·`wl-1`, v1 `s04_evalset/run.py:858-909`·`s03_augment/_s03lib/shards.py:917-932` 에서 고쳐서).~~ — D2-0447: 사람 표본 감사를 P3 에서 뺌(§20).
- config 새 키(짧은 글 최소 어절·답 토큰 어휘·겹침 단위와 n)는 18.1 구간 끝값과 같은 계약 회차에 함께 등록(`test_p1_close_te.py` 선언 집합 포함) — 지금 두지 않음.

### 18.12 D2-0420 — 판정 시험 제외, gate_once 의 지위, 최종 평가 보조 묶음 후보(2026-11-10, 계약 문안만 — 코드 변경 없음)

> **D2-0428 갱신(2026-11-11)**: 아래 ②(`gate_once` 지위 — 「확정 뒤 새 이름」 추천)·④ 의 (2)(3)(4)(7)·⑤(키 이름)는 **§18.13 이 확정했습니다** — 이름 `final_aux`, 열기·보고 규칙, 영구 봉인. ③(채점형 2과제)은 D2-0427 로 봉인 유지가 정해짐. 나머지(18.12 ① 표·④ 의 (1)(5)(6)(8))는 그대로이고 겹치는 곳은 §18.13 이 이깁니다.

> 근거: 사람 결정 D2-0420(장부 `docs/plan/rebuild-plan.md` §10 정본) · 사람 확인 2026-11-10(시점). 이 절은 18.1~18.11 의 판정 관련 서술 중 어긋나는 것을 **역사 기록으로 내리고** 현행을 적습니다. 2026 시험 문항·기출 본문은 이 문서 어디에도 싣지 않음(수·id·해시만).

**① 현행** — 판정 시험(`gate_once` 1회 열기·판정식·작동특성)은 이 과제에서 빠졌습니다. pbench 가 나누는 평가 묶음의 역할:

| 묶음 | 지위 | 비고 |
|---|---|---|
| `final_reserve`(2026 기출 420, config `holdout.polqa_split.reserve`) | **최종 보존 — 주 결과**(그대로) | P12 에서만 엶 |
| 2022~2025 층화 1,000(config `holdout.polqa_split.gate`) | **최종 평가 보조 묶음 후보 — 확정 아님**, 확정 전까지 봉인 유지(학습·few-shot·튜닝·개발 평가에 쓰지 않음) | 공개일 이전 시행이라 모델이 보았을 수 있어 시점 분리 보고 |
| 채점형 2과제(115 쟁점 극성·법령 QA 조문번호) 1,000씩 | **용도 사람 결정 대기**(main 또는 최종 보조 후보) — 추천 아래 ③ | |
| 나머지(tune 300·few-shot 풀) | 개발 평가(main)·few-shot | 그대로 |

**② `gate_once` tier 의 지위(추천)** — 이번 회차는 어휘에서 지우지 않습니다(`types.toml` `eval_suite` tier·pbench `tiers` enum·spine `TIERS`/`SEALED`·eval `access` 가 모두 읽어 한 번에 바꾸면 계약 시험·생성물이 깨짐). 문안에 **「쓰지 않음(D2-0420)」**을 표시하고, 지금 이 tier 에 봉인된 문항은 최종 보조 후보 보관으로 읽습니다(열지 않음). **보조 묶음이 확정되면 새 이름(가칭 `final_aux`)으로 한 계약 회차에 함께 바꾸는 것을 추천**합니다 — 이유: 「gate_once」는 「판정에서 1회」라는 옛 뜻이 이름에 박혀 있어 읽는 사람이 판정이 남아 있다고 오해하고, 열 때 필요한 `preregistration` 번호(spine §5.7)의 뜻도 「분석 계획 고정 결정」으로 읽어야 해서 이름과 뜻이 갈립니다. 확정 전에 이름을 바꾸면 쓰지 않을 수도 있는 것을 위해 spine·types·eval·pbench 를 건드리게 되므로 확정 뒤로 미룸.

**③ 채점형 2과제 1,000씩의 추천 용도 — 최종 보조 후보(봉인 유지)** (사람 결정 대기)
- 이유 ㉠: 둘은 **원천 지식 습득 시험**(판결·법령 원문이 CPT 에 있음, D2-0125)이라 가설 H-a 를 재는 가장 큰 표본인데, 최종 보존 2026 기출 420 은 「보지 않은 시험」 축이라 이 축이 최종 묶음에 없음. main 에 두면 probe·select·학습 곡선 추적에서 반복 조회돼 개발 결정이 닿고 최종 효과 보고가 낙관 편향(설계 R7 「평가를 보지 않고 결정한다」).
- 이유 ㉡: **봉인→main 은 되돌릴 수 있으나 main→봉인은 불가**(본 것은 다시 못 봉인) — 봉인 유지가 안전한 쪽.
- 이유 ㉢: 표본 감사 300·문항 카드가 이미 이 과제들을 전제로 설계돼 용도가 그대로면 추가 사람 시간이 없음.
- 대가: 개발 중 이 축의 곡선 추적이 안 됨 → 필요하면 분할 때 개발 추적용 소표본을 따로 떼어 main 에 두는 안(규모는 사람 결정; 값을 여기서 고르지 않음).

**④ 2022~2025 1,000 을 최종 보조로 확정할 때 필요한 결정 항목**: (1) 확정 여부 자체(포함/미포함 — 시점은 분석 계획 고정 때, 학습 단계 시작 직전, 늦어도 P7.5 pilot 시작 전; 어느 쪽이든 학습에서 빠져 학습 자료는 안 낡음) (2) tier 이름·`gate_once` 정리(②) (3) 열 시점·횟수(P12 에서 `final_heldout` 과 함께 1회인지 별도 결정 번호인지) (4) 시점 분리 보고 기준(모델 공개일 `base_model.models.<이름>.released` 이전/이후)과 「주 결과(2026) vs 보조(2022~2025)」 문장 규칙, 보조를 주 가설 검정에 합산하지 않음 (5) 오염 탐침 민감도 세 갈래(전체/시점 분리/탐침 양성 제외)를 보조에도 적용할지 (6) 연도 분할 값(gate 1,000·tune 300)을 반입 census 뒤 확정하는 기존 절차 유지 여부 (7) 미확정·미포함으로 가면 이 1,000 의 용도(영구 봉인 폐기 / tune·few-shot 풀 편입 — 편입하면 봉인이 풀려 되돌릴 수 없음) (8) 권리: 기출은 저장·평가만(D2-0116 ⑬), 보고서에 문항 본문을 싣지 않음.

**⑤ 키 이름 정리 영향(제안만)** — config `holdout.polqa_split.gate` → 가칭 `final_aux_candidate`: 읽는 쪽 = verdict(`params.py` PolqaSplit·`tool.toml` `polqa_split` 필드·`checks.py` 분할 대조·`recheck.py`)와 시험(`tools/verdict/tests`·`test_p1_close_te.py` 선언 집합). verdict 재정의 회차와 함께 한 번에(이번 회차는 주석만).

### 18.13 D2-0428 — 최종 보조 묶음 `final_aux` 의 이름·열기·보고 규칙(사람 결정 2026-11-11, 계약 문안만 — 코드는 다음 구현 회차)

> 근거: 사람 결정 D2-0428 ①(「추천한 대로 진행해」) · D2-0427(채점형 2과제 봉인 유지) · D2-0420. 열기 규칙의 **정본은 `docs/tools/spine.md` §5.7**(여기 옮기지 않음 — 이 절은 요점과 pbench 몫만). 2026 시험 문항 본문은 어디에도 싣지 않음(수·id·해시만).

**① 이름과 뜻** — tier **`final_aux`**(최종 보조; 옛 이름 `gate_once` — 「판정에서 한 번」이라는 옛 뜻이 이름에 박혀 있어 판정이 남은 줄로 읽혔음). 봉인 묶음이며, 들어가는 것: ㉮ 2022~2025 기출 층화 1,000(config `holdout.polqa_split.gate`) ㉯ 채점형 2과제(115 쟁점 극성·법령 QA 조문번호) 1,000씩(D2-0427). 다른 tier 와 같이 **문항 산출물 하나 = tier 하나**이고 `access.json` = `{"tier": "final_aux"}` 입니다. pbench 는 이 tier 의 묶음에도 **사람 저작 문항만** 넣습니다(§18.10 — 규칙 그대로).

**② 열기(요점 — 정본 spine.md §5.7)** — 학습을 **모두 마친 뒤 최종 평가 때** `final_heldout`(2026 기출 420)과 **함께 한 번만**. 같은 최종 평가 `report` 단계 계열에서, `final_heldout` 의 열기 결정이 먼저 있어야 `final_aux` 열기 결정을 받습니다(개발 중·학습 중에는 열 길이가 없음). **「판정용 frozen blocking 게이트」 요구는 삭제**(판정이 없으므로 — 구현: `sealed.py:70-79`). 한 번 열면 모델·설정이 바뀌어도 다시 열 수 없음(spine §5.7 ③ 그대로).

**③ 보고 규칙** — 보고 단계(report 계약)와 eval 의 점수 기록이 지킬 것:
- **주 결과에 합치지 않음**: 주 결과 = `final_heldout`(2026 기출 420 — 보지 않은 시험). `final_aux` 결과는 **보조**로 따로 표·문장을 두고, 주 가설 검정·효과 크기 표·종합 점수·순위에 합산(가중 평균·메타 합산 포함)하지 않습니다. 보조가 주와 다른 방향이면 둘 다 그대로 보고(주가 이김 — 결과를 보고 합산 방식을 고르지 않음).
- **시점 분리(연도별) 보고**: 문항에 **시점 칸이 있는 묶음**은 연도별 행으로 가름 — 기출 ㉮ 는 시행 회차의 연도(원천이 적어 둔 회차 이름 `경찰공채-YY-N`·`경찰승진-YY` 의 연도 — 제목·내용 휴리스틱 금지; 2022·2023·2024·2025 네 행), 시점 칸이 없는 묶음(법령 QA)은 과제 전체 한 행(칸을 새로 짓지 않음). 연도별 행마다 **그 모델의 공개일**(체크포인트 `released`, eval.md §14.6)보다 앞선 시행인지 뒤인지 표시 — 공개일 이전 시행 문항은 모델이 보았을 수 있어 「지식 회상」 해석, 이후 시행은 시점 분리(보지 않은 시험) 해석. 연도별 행은 작은 표본이라 Wilson·베타 구간(eval.md §14.4).
- 오염 탐침 민감도(전체 / 시점 분리 / 탐침 양성 제외)를 보조에도 적용할지는 **분석 계획 고정 때**(Q2-148 ② 와 같은 시점 — 이번에 정하지 않음).

**④ 포함 여부와 영구 봉인** — 보조 묶음을 최종 평가에 넣을지는 분석 계획 고정 때(학습 단계 시작 직전, 늦어도 P7.5 pilot 시작 전 — Q2-148 ②, 어느 쪽이든 학습에서 빠져 학습 자료는 안 낡음). **넣지 않기로 하면 영구 봉인** — 이 tier 를 여는 단계를 레시피에 두지 않고, tune·few-shot·main 등 개발용으로 풀지 않습니다(옛 18.12 ④ (7) 의 「편입」 갈래는 닫힘). 개발 추적용 소표본은 따로 떼어 main 에 두는 안으로만(규모는 사람 값 — 여기서 정하지 않음).

**⑤ 키 이름** — config `holdout.polqa_split.gate` 의 이름은 **지금 바꾸지 않습니다**: 읽는 쪽이 verdict(`params.py`·`tool.toml`·`checks.py`·`recheck.py`)와 그 시험이고, verdict 의 재정의·`stop_rule.*` 정리(Q2-149 ①④)가 열려 있어 한 번에 정리하는 편이 낫습니다(키 이름 변경은 기준 커밋 잎 경로 대조 시험 `test_p1_close_te.py` 도 함께 고침). 값·분할 수는 그대로. 가칭 `final_aux_candidate` 제안은 Q2-149 ④ 가 이어받음.

**⑥ 호환(이름 바꿈)** — 옛 이름 `gate_once` 를 단 산출물이 없으므로(㉠ 2026-11-11 `output/` 전수 grep 0건) 별칭·읽기 호환을 두지 않습니다 — 새 tier 로만 만들고, 옛 이름을 만나면 모르는 tier 로 거부(spine §5.7 ③). `suite-easy-v0`·`suite-main-v0`·보존 ID 산출물은 tier 가 easy·main 이라 영향 없음.

**⑦ 구현 항목(구현 회차 — 이 절이 영향 목록의 정본)**

| 담당 | 자리 | 바꿀 곳 |
|---|---|---|
| spine-builder | `access.py`(`TIERS`·`SEALED`)·`tools/*/src/_vendor/access.py` 사본 | `gate_once` → `final_aux` |
| spine-builder | `sealed.py:70-79`·`runner.py`(봉인 열기 항목 `pre` 계산·`opening_ok` 호출) | frozen 게이트 요구·`sealed_gates_not_frozen` 삭제, `final_aux` 는 `preregistration` 필수 = 같은 장부의 현행(대체되지 않은) `final_heldout` 열기 결정(decide·issue 가 같은 함수 하나로 대조 — `gates.opening_ok` 자리를 이어받음, 번호 미리 채움·메시지 재료는 spine §5.7 ②); `decisions.py:78` 은 지금 코드가 이미 「`final_heldout` 이 아닌 tier 는 번호 필수」라 필수 여부는 고칠 것 없고 값 대조만 새로 |
| spine-builder | `recipe.py:203-206` · `gates.py` 의 `opening_gates`·`opening_ok`(삭제 — spine.md §5.22 ④ 표시) | `final_aux` 도 `kind: report` 단계만 엶 · frozen 열기 함수 삭제 |
| spine-builder | `cli_ko.toml` `[name.tier]`(키 `final_aux`·이름 「최종 보조 봉인 시험(최종 평가 때 한 번만)」)·`sealed_gates_not_frozen` 문안 삭제·`cli.py:41` 끝 코드 표의 같은 이름 삭제·decide 의 번호 입력 문구(`cli_ko.toml` 598행 근처 「판정 기준을 고정한 결정 번호」)와 `--preregistration`·`--open-sealed` 도움말(627·671행 근처 「판정 시험」)을 새 뜻(「함께 여는 최종 보고용 열기 결정 번호」)으로·`decision_invalid` 의 final_aux 갈래 문안(spine §5.7 ②)·`sealed_stage_mismatch` 안내를 봉인 tier 입력일 때 「레시피를 고치지 말 것」으로 가름(spine §5.7 ⑤) | 코드 닫힌 목록과 같은 커밋(시험 `test_d_name_table_keys_equal_code_closed_list`) |
| spine-builder + test-engineer | stub(`stub-a`·`stub-b`·`stub-c` 의 tier 이름·`recipe-tiny` 의 `pilot` 단계 → `kind: report` + frozen 게이트 제거)·시험 A11·A28·`test_p0_cli_screen`·`test_p0_sealed`·`test_p0_d2_0146`·`test_sealed_impl`·`test_stage3_spine`·`test_p0_acceptance_units`·`test_recipe_impl`·`sc00/expected_keys.json`·`packages/pmodel-testing/stubs/recipe-tiny/config.yaml`·`tests/vslice/test_vslice_chain.py`(VL-08)·`tools/eval/tests/`(`test_eval.py`·`test_eval_te.py`)·`tools/pbench/tests/`(`test_pbench_unit.py`·`test_pbench_te.py` PB-07) | 이름·열기 조건에 맞춤(A28 ① 삭제, 「함께 열기」 시험 추가) |
| tool-builder pbench | `params.py`(`TIERS`·`tiers` Literal 둘)·`typechecks.py`·`errors.py` 의 recovery 사본·`tool.toml`(생성 `[parameters]` 와 `param_value_not_implemented` recovery) | `gate_once` → `final_aux`(recovery 사본과 tool.toml 은 한 커밋 — 시험 `test_toolspec_parameters_and_copies`(`tools/pbench/tests/test_pbench_unit.py`)) |
| tool-builder derive | `typechecks.py` `TIERS` | 같음 |
| tool-builder eval | `_vendor/access.py`·`cli.py` 머리 주석·`tools/eval/README.md` | 같음 + eval.md §15 |
| tool-builder verdict | `holdout.py`·`prereg.py`·`checks.py`·`recheck.py`·`cli.py` 의 `gate_once` 키·`TEST_ID` | **이번에 바꾸지 않음** — verdict 재정의(Q2-149 ①) 회차. 판정 몫 개념이라 tier 이름 변경의 대상이 아님(`holdout_id_lists` 의 `gate_once` 키는 옛 판정 시험 몫의 이름) |

시험 구성 메모: `final_aux` 문항 생성은 P3 pbench holdout v0.1 의 몫이고(D2-0428 구현 순서: 계약 문안 → spine 봉인 열기·eval render → pbench holdout v0.1·차단목록), 그 전에는 `tiers = [final_aux]` 가 `param_value_not_implemented`(PB-07)입니다.

## 19. 기준점용 개발 묶음 — 최소 생산 길(사람 결정 D2-0432 ⑤, 2026-11-11, 제안·계약 문안 — 구현은 다음 회차)

> 근거: 사람 결정 D2-0432 ⑤(기준점 = 3 기반 모델 × 닫힌 책 × 0샷·5샷, **기출 개발용(tune)·일반 능력(KMMLU 류)을 학습 전후 같은 방식으로**)와 eval.md §16(few-shot 조건·`shots` 입력·겹침 금지). **왜 pbench 인가**: eval 이 시험 묶음과 예시 묶음을 **서로 다른 산출물로** 받아 문항·묶음·질문 겹침을 실행 전에 막으므로(eval.md §16.4), 둘을 같은 규칙으로 나눠 내는 곳은 평가 묶음을 만드는 pbench 하나다. 2026 시험 문항·기출 문항 본문은 이 문서 어디에도 싣지 않는다(수·id·해시만). 봉인 묶음(`final_heldout`·`final_aux`)은 이 절의 어느 산출물에도 들어가지 않는다.

> **구현 갱신(2026-11-11)**: 구현됨 — 단 **명령 이름은 `holdout_dev`**(아래 「새 명령 없이」는 spine 의 레시피 outputs 규칙(R1) 때문에 지켜지지 않음 — §19.10 에 까닭·달라진 곳·`[compat]` 판단). 레시피 run 은 `command: holdout_dev`, 입력 `external`·`registry`, 출력 `suite_main`·`suite_pool`·`blocklist`.

### 19.1 지금 없는 것과 가장 짧은 길

- 지금 pbench `holdout` 의 `external` 갈래는 ① `candidates` 가 있어야 돌고(`min_length = 1`) ② 외부 문항의 `task` 를 **파일(하위셋) 이름** 으로만 붙이며(`external:<subset>` — 기출은 회차 파일마다, KMMLU-Redux 는 하나) ③ 예시 풀을 내지 않고 ④ 기출을 gate·tune·풀로 나누는 규칙이 없다(§18 「계약만」). 그래서 기출 개발용(tune)·일반 능력 묶음을 지금 코드로는 만들 수 없다 — 외부 입력에 기출 qa 를 그대로 주면 **봉인 후보 1,000 이 main 으로 새고**, 일반 능력은 분야 구분이 사라진다.
- **가장 짧은 길 = 새 도구·새 명령 없이 `holdout` 의 `external` 갈래 하나를 확장**한다(이름: 「개발 묶음 run」). 변경 넷: ㉠ `candidates` 를 선택으로(외부만 입력으로 돌 수 있음) ㉡ 외부 문항 `task` 를 **원천이 적어 둔 필드 값**으로 세분(§19.2) ㉢ 예시 풀을 낸다(§19.3 — 새 출력 역할 `suite_pool`, 타입은 같은 `eval_suite`) ㉣ 기출 분할 규칙(§19.4). 새 입력 역할은 없다(`external` 그대로) — 새 타입도 없다(types.toml 변경 없음).
- 한 run 이 한 묶음을 만든다: run `tune`(입력 = 기출 qa `polqa-v1-qa`)·run `general`(입력 = `bench-kmmlu-redux-qa`). 보존 ID 입력 `registry` 는 평가용 목록 `id-registry-eval-v0`(단위 = 평가 문항 전부 — §16)로, 새 precheck `inputs.external_registered`(입력 기록 id 마다 그 목록에 `record` 단위가 있음 — 목록에 고정되지 않은 문항은 개발 묶음이 되지 않음).

### 19.2 `task` 가 과목·분야를 담는다 — 예시 일치 단위

- 새 파라미터 `external_dev`(`{task_by: <기록의 원천 필드 이름>, pool_per_task: int ≥ 0 | null}` — run 하나가 원천 하나를 받으므로 객체 하나, config `holdout.dev_suites.<원천 키>` 를 `params_from_config` 로) 의 `task_by` — 문항 `task` = `external:<원천 키>:<그 필드 값>`(원천 키 = 기록의 `source`, 하위셋 이름은 쓰지 않음). 값은 원천이 적어 둔 필드(기출 `Subject`, KMMLU-Redux `category` — ㉠ 2026-11-11 ingest 산출 `records` 의 `metadata.src` 키 직접 확인; **제목·본문 휴리스틱 금지**)이고 필드가 비면 거부(`input_invalid`, 조용히 `기타` 로 묶지 않음). 이 `task` 가 eval 의 「같은 과제 예시」 일치 단위가 된다(eval.md §16.3).
- config 새 키 제안 `holdout.dev_suites.<원천 키>.task_by`(값은 필드 이름 — 사람이 정하는 값이 아니라 원천 구조라 추천 그대로): `polqa_v1: Subject`, `bench_kmmlu_redux: category`. 키 이름 충돌 없음(㉠ `holdout`·`bench` 절 grep — `dev_suites` 없음). 레시피 `params_from_config` 로만 읽는다.
- 과제 이름이 바뀌어도 문항 `id`·`group_id`·정답은 그대로(eval 의 문항 단위 결과 짝에 영향 없음 — 같은 묶음 content_id 안에서만 짝).

### 19.3 예시 풀 — 일반 능력

- `external_dev.pool_per_task`(config `holdout.dev_suites.<원천 키>.pool_per_task`, **사람 값 Q2-152 ②**): 과제마다 **묶음 n 개**를 시험에서 떼어 예시 풀 묶음(`suite_pool`, tier main)에 둔다. 고르는 법: 과제 안의 묶음을 `sha256("pool:<seed>:<task>:<group_id>")` 16진 오름차순으로 놓고 앞 n 개 — 묶음 단위(같은 묶음의 문항은 모두 풀 쪽)이고 결정적이다. 시험 묶음에는 풀 문항이 없다(문항 id 가 시험·풀 어느 한쪽). 묶음 = 입력 기록의 `group_id` ∪ 같은 원천 안에서 줄기 + 정렬한 보기 열쇠(§16.3 r2)가 같은 문항 — 풀과 시험에 **같은 질문이 갈라지지 않게**(§19.4 ② 와 같은 묶음 정의를 일반 능력 묶음에도 씀).
- 풀 상한: 과제의 묶음 수의 **절반**을 넘지 않는다(`min(n, ⌊묶음 수 ÷ 2⌋)` — 문항이 적은 분야가 풀에 거의 다 빨려 시험이 비는 것을 막음. 분야가 매우 작아 상한이 k 미만이면 그 과제는 eval 의 `fewshot_pool_too_small` 로 걸리므로 measure 로 미리 보고). 추천 n = **분야마다 10**(config 값은 사람): 예시 수 k = `bench.fewshot.mcq`(5) 가 풀 크기와 같으면 시드가 순서·보기 자리에만 작용하고(공식 dev 5 행을 쓰는 v1 과 같음), 10 이면 시드가 **어떤 5 개를 쓰는가**도 바꿔 민감도 점검(eval.md §16.8)이 의미를 갖는다. 비용 = 시험 문항의 약 5%(분야 수 × 10 — 문항 수는 sources.toml `bench_kmmlu_redux` 행·ingest 산출 measures 를 직접 확인).
- 이 길은 KMMLU-Pro(법률·비법률 하위 점수 — D2-0217) 등 다른 외부 벤치에도 같은 파라미터로 더할 수 있다(이번 묶음은 KMMLU-Redux 하나 — 일반 분야 망각 감시 용도, sources.toml 행의 쓰임).

### 19.4 기출 개발용(tune)·예시 풀 — 분할이 봉인 묶음을 건드리지 않게

원칙: **봉인 후보(`final_aux` — 수는 config `holdout.polqa_split.gate`)의 배정을 먼저 정하고, tune·풀은 그 밖에서만 나온다**. 개발 묶음 run 은 gate 문항을 **어느 산출물에도 싣지 않고 셈만** 한다(봉인 문항이 개발 묶음 run 의 입력 안에 있어도 나가지 않음). 같은 배정 함수를 나중의 `final_aux` 생산(§18.13 — v0.1)이 그대로 쓰므로 둘이 어긋날 수 없다.

1. **입력 제한**: `holdout.final_heldout_sources` 의 원천(2026 시행분)이 이 run 의 입력에 있으면 `input_invalid`(`inputs.dev_no_final_sources`) — 최종 보존 원천은 개발 묶음 run 에 들어오지 못한다. 입력은 2022~2025 기출 qa(`polqa-v1-qa`)뿐.
2. **묶음**(같은 쪽에 가야 하는 문항): ingest 가 지은 같은 원천 안 `group_id`(질문 + 지문 + 보기 정확 일치) ∪ 같은 원천 안에서 **줄기 + 정렬한 보기** 열쇠(§16.3 r2 — 이 run 에서는 같은 원천 안에도 씀)가 같은 문항의 연결 성분. 발문이 같은 문항이 연도를 건너 되풀이되는 것(v1 에서 시험 문항의 4분의 1 이 과거 기출과 발문이 같았다고 적음 — `work/v1-results-analysis/REPORT.md` §5(c) 를 직접 확인)을 gate 와 tune 사이에 걸치지 않게 하는 최소 규칙이다. 근접 중복(§18.1 — 줄기가 거의 같고 보기가 다른 문항)은 v0.1 몫이라 이 run 의 묶음은 v0.1 묶음의 **부분 분할**이다.
3. **연도**: 원천이 적어 둔 회차 이름(`metadata.subset` 의 `경찰공채-YY-N`·`경찰승진-YY`)의 YY(§18.13 ③ 과 같은 필드 — 제목·본문 휴리스틱 금지). 한 묶음이 여러 연도에 걸치면 가장 이른 연도.
4. **gate 배정**(문항 글은 어느 산출에도 싣지 않고, **배정 결과 = 문항 id 목록과 그 sha256 을 measure `pbench.dev.exam_split.gate_ids` 로 고정**한다 — v0.1·`final_aux` 생산은 이 목록을 **그대로 받아** 묶음 합침으로 줄이기만 하고 새로 계산해 바꾸지 않음. 묶음 정의가 v0.1 에서 바뀌어도 gate 가 흔들리지 않게): 연도별 몫 = 총수 `holdout.polqa_split.gate` 를 연도별 문항 수에 비례(최대 잔여법으로 정수화). 연도 안 묶음을 `sha256("exam-split:<seed>:<group_id>")` 오름차순으로 놓고 담은 문항 수가 몫에 **닿을 때까지** 담는다(마지막 묶음이 몫을 넘어도 담음 — 합계는 몫 이상, 초과분은 measure).
5. **tune 배정**: gate 에 들지 않은 묶음을 한 줄로 같은 해시 순에 놓고 `holdout.polqa_split.tune` 에 닿을 때까지(층화 없음 — D2-0116 ③ 은 gate 만 연도 층화).
6. **풀**: 나머지 전부(`task` 가 풀 크기를 정하는 것이 아님 — 과제마다 k 묶음 미만이면 eval 이 `fewshot_pool_too_small`).
7. **단조 보호**: v0.1 이 근접 중복으로 묶음을 더 합쳐 **gate 와 한 성분이 되는 tune·풀 문항은 비교·보고에서 뺀다** — 산출물은 불변이라 개발 묶음을 새로 만들지 않고 data-engineer 가 낸 **제외 문항 id 목록**을 보고 단계가 적용(D2-0432 ① ㉣ 와 같은 절차: v0.1 이 나올 때 교집합 재셈). gate 의 구성은 ④ 의 고정 목록이라 안 바뀜 — 이미 잰 기준점에 그 문항이 들어 있었다는 사실은 그 보고에 적힘(개발에서 본 문항이 봉인 묶음에 섞이는 것 자체는 막지 못하고 줄일 뿐이라는 잔여 위험).
- **택일(Q2-152 ③, 사람 값)**: (나) 위 규칙으로 **지금** 개발 묶음을 만든다(추천 — 기준점은 비교 학습 전에 필요하고 v0.1 근접 중복 구현·사람 감사를 기다리지 않음, 단조 보호 ⑦ 로 위험을 한정) 대 (가) v0.1 의 근접 중복 묶음을 기다려 처음부터 만든다(위험 없음 — 그러나 pbench S1·S2·표본 감사 뒤에야 기준점이 가능해 비교 학습이 그만큼 늦어짐).

### 19.5 입력·출력·파라미터·검사 — 표

| 자리 | 변경 |
|---|---|
| consumes | `candidates` 선택(외부 입력이 있으면 0 개 허용) · `registry` 는 개발 묶음 run 에서 `id-registry-eval-v0`(precheck `inputs.external_registered`) · `external` 그대로 |
| produces | 새 역할 `suite_pool`(eval_suite — `access.json` tier = main, 예시 전용 문항. 외부만 입력이면 `suite_easy` 는 내지 않음) — types 변경 없음 |
| 파라미터 | 새 `external_dev`·`exam_split`(= config `holdout.polqa_split` — 도구는 gate·tune 만 읽음; 해시 시드 = 기존 `seed` 파라미터, 도구 기본값 0)·`final_heldout_sources`(holdout 명령에도 허용 — config `holdout.final_heldout_sources`)가 모두 **없으면 지금과 같음**(기본에서 본문에서 빠짐 — mix `doc_sample_*` 선례) |
| precheck | `inputs.external_registered` · `inputs.dev_no_final_sources`(§19.4 ①) · `params.dev_fields`(task_by 필드가 모든 기록에 있음) |
| postcheck | `pbench.pool_disjoint`(풀·시험 묶음의 문항 id·`group_id` 가 서로 겹치지 않음 — eval 의 precheck 와 같은 정의의 생산자 쪽 확인. 정규화 질문만 같은 경우는 거부하지 않음 — eval 이 예시 후보에서 뺌, eval.md §16.3 ①. 이 run 의 묶음 정의 자체가 질문 열쇠를 이으므로 개발 묶음 안에서는 같은 질문이 갈라지지 않음) · `pbench.exam_split_recheck`(입력에서 배정을 처음부터 다시 셈해 gate 합계·tune·풀이 같음, gate 문항이 어느 산출에도 없음) · 기존 `pbench.position_balance` 는 외부 문항에 적용 안 함(보기 원천 순서 — eval 의 보기 순환이 다룸) |
| measures | 새 칸 `pbench.dev` = `{tasks{<task>: {suite, pool}}, exam_split{gate_by_year, gate_total, gate_overshoot, tune, pool, dev_dropped_by_merge}}`(개발 묶음 run 이 아니면 null) |
| 오류 | 기존 `input_invalid`·`param_invalid`·`rights_action_denied` 로 충분(새 오류 이름 없음) |
| 레시피 | §19.6 |

- **판 올림 없음(제안)**: 새 입력 역할·타입·기본값 변화가 없고 새 파라미터·출력 역할·measure 는 개발 묶음 run 에서만 나타나므로 `contract_version` 5 와 `[compat] compatible_from = 3` 은 그대로 — 기존 run(ids·holdout v0 등)의 산출 바이트·params·키가 변하지 않음을 시험으로 증명(mix.md §16.4 와 같은 방식, 변경 전 코드 사본 대조). 증명이 안 되면 그 때 판을 올리고 `commands = ["holdout"]` 로 compat 을 좁힌다.
- **blocklist 는 쓰지 않는다**: 개발 묶음 run 도 출력 역할 `blocklist` 를 내지만(도구의 산출 목록) 학습 차단의 정본은 v0.1·최종 차단목록이다 — 이 run 의 차단목록을 mix 에 연결하지 않음(레시피 주석에 명시).

### 19.6 레시피 — 단계 `holdout_dev`(초안, 구현 뒤 풂)

레시피 `recipe.yaml` 의 기준점 주석 블록 머리에 두 run 의 초안이 있다(주석 — 출력 역할 `suite_pool`·파라미터가 tool.toml 에 생기기 전에 풀면 레시피 로드가 거부됨): run `tune`(출력 `suite-tune-v0`·`suite-tune-pool-v0`)·run `general`(출력 `suite-general-v0`·`suite-general-pool-v0`). 이름이 `-study` 도 `-v0.1` 도 아닌 까닭: 개발 묶음은 평가용 목록(`id-registry-eval-v0`)의 판에 매달려 v0 그대로이고, v0.1 의 묶음·차단목록이 나와도 이 개발 묶음은 **다시 만들지 않고** §19.4 ⑦ 의 제외 목록으로 비교에서 빼기만 한다(이름이 같은 새 판을 내면 `@approved` 가 옮겨 기준점 짝이 깨짐 — 새 이름이 필요하면 `-v1` 로 따로).

### 19.7 구현 항목(구현 회차 — tool-builder pbench · test-engineer 몫, 지금 하지 않음)

| 자리 | 바꿀 곳 |
|---|---|
| `params.py`·`tool.toml` | `candidates` 선택·새 파라미터 셋·`suite_pool` 역할(`[[produces]]`)·precheck 셋·postcheck 둘·measure 칸(생성물 `[parameters]` 재생성, `errors.py` 사본 해당 없음) |
| `holdout.py`·`cli.py` | `external_item` 의 task 세분(원천 필드)·풀 떼기(§19.3)·기출 분할(§19.4 — 배정 함수를 `final_aux` 생산이 재사용하도록 함수 하나로)·gate 문항을 어느 산출에도 싣지 않음 |
| `checks.py`·`typechecks.py` | 새 precheck·postcheck(위 표). `post_suite` 의 `tier_split_recheck` 는 외부 문항을 main 으로 보는 기존 규칙 그대로 |
| 시험 | 기본 입력에서 기존 run 바이트·키 불변 · gate 문항이 산출에 없음(음성 대조: gate 가 새게 만든 변형 → 잡힘) · 풀·시험 묶음 서로소(음성 대조) · 같은 입력 → 같은 배정(시드·순서·일꾼 무관) · 최종 보존 원천이 입력에 있으면 거부 · 연도별 gate 몫 합이 총수 이상·초과 measure · 필드가 빈 기록 거부 |
| 실데이터(실행 단계) | 표본 먼저(`--limit`) → 전체. 연도별 문항 수·과목별 tune·풀 크기를 data-engineer 가 확인(과제마다 풀 묶음 ≥ k) |

### 19.8 v1 에서 가져온 것 · 버린 것(D2-0054)

- **읽은 곳**: `dsm/pipeline/stages/s04_evalset/run.py`(`unit_fewshot` — 풀 = 2022~2025 정규화본에서 2026 줄기와 겹치는 예시 id 를 뺌(`fewshot_excluded_ids`), 과목별 풀) · `dsm/contracts/benchmarks.yaml`(`polqa_pilot.fewshot.source`, `kmmlu.fewshot.source: official_dev` — 과목당 5 행) · 위 `REPORT.md` §5(c). 읽기만.
- **가져온 것**: 예시 풀을 **평가 문항과 줄기가 겹치지 않게** 따로 두는 것(v1 의 banned id) — v2 는 묶음 단위로 구조화 · 과목마다 풀 크기를 센다(v1 「8 과목 모두 4+1 을 채운다」 실측 → 풀 ≥ k 확인) · 공식 dev 가 있는 벤치는 그것을 풀로 — KMMLU-Redux 에는 공식 dev 가 없어(ingest 산출은 test 한 파일) **시험 묶음에서 떼어 냄**.
- **버린 것**: 정규화본 사본(`polqa_raw_normalized.jsonl` — 반입하지 않음, sources.toml basis_note) · 풀을 코드 안 상수 `fewshot_excluded_ids.json` 파일로 두는 것(v2 는 풀이 산출물이고 id 목록이 bundle 에 남음) · 과목 일치 풀 완화(`RELAX_TO_ANY` — eval.md §16.13).

### 19.9 사람이 정할 값(open.md Q2-152)

① 예시 시드 수(eval.md §16.8) ② 예시 풀 크기 n(일반 능력 — 추천 분야마다 10) ③ 기출 분할을 지금 만들지(나 — 추천) v0.1 을 기다릴지(가). 번호는 open.md Q2-152 와 같다. 값은 여기서 고르지 않는다. config 새 키(`holdout.dev_suites.*`·`bench.fewshot.seed`)는 구현 회차가 읽는 도구와 함께 config 에 더한다(지금 읽는 도구가 없는 키를 먼저 두지 않음 — config 머리 규칙).

### 19.10 구현 메모(tool-builder pbench, 2026-11-11 — 구현됨, 계약 문안을 고치지 않고 구현 쪽 결정만 적음)

- **명령 이름 `holdout_dev`(§19.1 의 「새 명령 없이」와 다른 점 — 보고함)**: spine 은 레시피 run 의 `outputs` 키 집합이 그 run 에서 생기는 역할 집합과 같아야 하고(`config.check_run_outputs`, R1), 선택 산출물을 가르는 `[[produces]].when` 은 어댑터 이름(`adapter_in`)만 받는다. `holdout` 한 명령에서 `suite_pool` 을 내면 기존 run(`v0`·`study`)의 outputs 에 `suite_pool` 이 더해져야 하고, 개발 묶음 run 은 `suite_easy` 를 반드시 적어야 한다 — §19.6 의 초안(suite_main·suite_pool·blocklist 만)이 로드되지 않는다. 그래서 개발 묶음은 **명령 `holdout_dev`**(생산 역할 `suite_main`·`suite_pool`·`blocklist`, mix 의 `cpt`·`count` 선례)로 두었다. 기존 `ids`·`holdout` 의 파라미터 모델·산출은 이 코드를 거치지 않는다. (대안: spine 이 `when` 에 파라미터 존재 조건을 받게 하면 한 명령으로 돌아갈 수 있으나 spine 변경이다.)
- **§19.5 표와 달라진 곳**: ① `candidates` 선택화는 선언 쪽만 — `[[produces]]` 의 `candidates` parent 를 `optional` 로(후보가 없는 `holdout_dev` 의 parent 계산용). `holdout` 의 파라미터 스키마는 그대로 후보 ≥ 1 이고 `holdout_dev` 는 `candidates` 를 받지 않는다(`param_invalid`, 「그 키는 holdout 명령의 것」). ② `external_dev`·`exam_split`·`final_heldout_sources` 는 `holdout_dev` 만 받는다(`holdout` 이 받으면 `param_invalid`) — 그래서 「없으면 params 해시에서 빠짐」 처리가 필요 없다. ③ precheck 를 하나 더함: `params.exam_split_feasible`(전체 실행에서 적격 문항 < gate + tune 이면 `input_invalid` — 봉인 후보 수에 못 닿은 채 조용히 만들지 않음. 표본 실행은 닿지 못해도 측정으로 보고). ④ `inputs.dev_no_final_sources` 는 파라미터 목록뿐 아니라 보존 ID 목록이 사유 `final_reserve` 로 적은 기록도 거부(레시피가 목록을 안 실어도 봉인 원천이 새지 않게 — 두 번째 줄 방어).
- **`exam_split` 과 `pool_per_task` 는 함께 줄 수 없음**(`param_invalid`): 예시 풀이 기출 분할의 나머지이거나 과제마다 뗀 묶음이거나 둘 중 하나. 둘 다 없으면 풀은 비고(0 문항 `eval_suite`) 시험 묶음이 전부.
- **묶음 id·해시 순서**: 묶음(연결 성분) id = `group:<성분 안 문항 id 의 최솟값>`(§3.3 규칙), 모든 해시 순서는 이 id 로 — `sha256("exam-split:<seed>:<묶음 id>")`(gate·tune)·`sha256("pool:<seed>:<과제>:<묶음 id>")`(풀), 같은 해시면 묶음 id 순. 문항의 `group_id` 필드는 ingest 가 적은 값 그대로(다시 쓰지 않음). 묶음이 여러 과제에 걸치면 한 과제에서라도 풀로 뽑힌 묶음은 문항 전부가 풀.
- **gate 문항 id 목록의 sha256** = 정렬한 id 를 개행으로 이은 글(끝 개행 없음)의 UTF-8 sha256(16진 64자, 접두 없음). measure `pbench.dev.exam_split.gate_ids`(정렬한 목록)·`gate_ids_sha256`, 그리고 두 산출물의 `suite.json` 의 `dev.gate_ids_sha256`(content_id 에 들어 해시는 불변으로 묶임). 목록은 **어느 산출물 파일에도 없고**(measures.json 은 content_id 밖) v0.1·`final_aux` 생산이 이 목록을 그대로 받아 묶음 합침으로 줄이기만 한다 — 새로 계산해 바꾸지 않음. `dev_dropped_by_merge` 는 이 산출을 만들 때 모르므로 null(0 이 아님).
- **시행 연도** = `metadata.subset`(ingest 판 13: 파일 경로에서 확장자를 뗀 것 — 예 `경찰공채-22-1/…`)에서 `경찰공채-YY[-N]`·`경찰승진-YY` 의 두 자리 → 20YY. 못 읽으면(exam_split 일 때) `params.dev_fields` 거부. 연도별 몫은 최대 잔여법(잔여가 같으면 작은 연도 먼저)이고 묶음의 연도는 문항 연도의 최솟값.
- **측정 칸 `pbench.dev`**: §19.5 의 `tasks`·`exam_split{gate_by_year, gate_total, gate_overshoot, tune, pool, dev_dropped_by_merge}` 에 자기 뜻을 밝히는 옆칸을 더함 — `gate_requested`·`tune_requested`·`gate_by_task`·`gate_ids`·`gate_ids_sha256`·`components`·`rules_version`·`seed`, `pool_per_task{n, by_task{groups, pool_groups}}`, `context_items`(지문이 필요한 — `prompt.context_mode ≠ none` — 적격 외부 문항 수, 봉인 후보 포함. **이 값이 0 이 아닌데 지문 입력 `context` 가 없으면 실행이 거부된다 — 아래 「지문 접기」**)·`context_attached`·`context_missing`·`context_docs`·`context_dropped_answer_in_prompt`(아래 「지문 접기」), `gate_withheld`. 다른 명령의 measures.json 에는 `pbench.dev: null` 이 더해진다(content_id 밖). 장부 `pbench.ledger.dropped` 에 `gate_withheld`(산출에 싣지 않고 센 봉인 후보)가 더해져 in = out + Σdropped 가 닫힌다.

- **지문 접기(2026-11-11 추가 — 정본, 사람 결정 D2-0432 ⑤ 의 기준점용 기출 묶음이 지문 없이 질문만 싣던 문제)**: 기출 qa 레코드 가운데 `prompt.context_mode = embedded` 인 문항은 지문이 qa 가 아니라 **같은 반입의 text 산출물**(`doc_role = qa_context` 문서 — types.toml `qa_jsonl` 「필드 규약」·`qa.doc_ref_shape`)에 있고 qa 는 `doc_ref.doc_id` 로 가리킨다. 지문 없이 질문만 실린 문항은 시험이 성립하지 않으므로(실데이터 표본 실행: 지문 문항 `context_items` 329 / 1,750 — ㉠ 조율자가 보고한 표본 실행의 measure 값, 이 문서가 직접 잰 것이 아님 — 산출물 `measures.json` 의 `pbench.dev.context_items` 를 직접 확인) 지문을 질문 앞에 접어 싣는다.
  - **입력**: 선택 입력 역할 `context`(`text_jsonl`, **여럿 가능** — 지문 문서가 text 산출물 여럿에 나뉠 수 있어 `many`; 권리 carries·evaluate; 산출물의 parent 역할 `context`, `suite.json` 의 `inputs` 에도 `{role: context, content_id}` 가 남음). 파라미터 키 `context`(기본 `[]` — 기본이면 params 해시·`resolved_config` 에서 빠지므로 지문 문항이 없는 입력의 실행은 이 키가 생기기 전과 **한 바이트도 같다**). 레시피는 `consumes.context: ["art://ingest/polqa-v1-text@approved"]` 한 줄(기출 run `tune` 에만 — KMMLU-Redux 는 지문 문항이 없어 안 줌).
  - **대상**: 적격 외부 문항(`external_item` 통과 — kind = choice · 사람 저작 · 제외 표시 없음 · …) 가운데 `prompt.context_mode` 가 `none` 이 아닌 것(`embedded`·`ref` 둘 다 — 계약 문안 그대로. 기출은 `embedded` 만 있음). 적격이 아니라 빠지는 기록은 지문이 필요 없다.
  - **꼴(정본)**: `prompt.question` = `{지문}` + 빈 줄 하나(`\n\n`) + `{질문}`. **지문** = `doc_ref.doc_id` 문서의 `text`(이미 방언·NFC 인 산출 그대로)를 NFC 로 하고 **앞뒤 공백(유니코드 공백 전부)만 뗀 것** — 문서 안쪽(문단 사이 빈 줄·표·줄바꿈)은 한 글자도 바꾸지 않는다. **질문**은 한 글자도 바꾸지 않는다(앞뒤 공백도 그대로). 질문이 빈 문자열이면 지문만(구분 줄 없음). 보기·정답은 그대로. 지문 문항이 아닌 문항의 `question` 은 입력 기록과 바이트 같다. 이 규칙은 접는 곳이 `devsuite.fold_context` 하나다.
  - **못 얻으면 거부**: 지문이 필요한 적격 문항이 ㉠ `context` 입력이 없거나 ㉡ `doc_ref` 가 풀리지 않았거나(`resolved ≠ true`·`doc_id` 없음) ㉢ 그 문서가 `context` 입력에 없거나 ㉣ 문서 글이 비었거나 ㉤ 같은 문서 id 가 두 `context` 입력에 **다른 글로** 있으면(어느 글을 접을지 모름) precheck **`inputs.context_docs`** 가 `input_invalid` — 산출은 하나도 남지 않고, 조용히 지문 없이 싣지 않는다. 메시지에는 기록 id·문서 id 만 있고 지문·문항 글은 없다. `context` 입력의 권리에서 evaluate 가 deny 이면 `rights_action_denied`(`rights.evaluate_allowed`). 지문이 필요한 문항이 없으면 `context` 입력은 없어도·있어도(안 쓰여도) 된다.
  - **배정은 지문과 무관(불변 조건)**: 줄기+보기 열쇠(`_qkey` — §16.3 r2)는 **접기 전** 기록에서 구하고 묶음·gate·tune·풀 배정은 `group_id`·열쇠·연도·해시만 쓰므로 지문 글의 유무·내용에 닿지 않는다(같은 줄기를 서로 다른 지문에 붙인 쌍도 한 묶음). 그래서 gate 문항 id 목록·sha256 은 지문 입력이 있든 없든(옛 코드·지문 글을 모두 바꾼 실행 포함) 같다 — 시험 PB-93·PB-96 이 문안 오라클·옛 소스 사슬과 대조해 증명. 지문 접기는 배정이 **끝난 뒤** 산출 문항의 `question` 에만 닿는다.
  - **정답 글이 지문에 든 문항**: 타입 검사 `item.answer_not_in_prompt`(공백 무시 부분 문자열)가 접은 `question` 에 걸리는 문항은 **배정 뒤에 싣지 않고 센다**(검사를 낮추지 않음 · gate 에는 닿지 않음 — gate 는 어차피 싣지 않음). 장부 `pbench.ledger.dropped.context_answer_in_prompt`·`pbench.dev.context_dropped_answer_in_prompt` 에 같은 수가 남고, `exam_split.tune`·`pool` 은 **배정한 수**(이 제외를 빼기 전)이며 실제 산출 문항 수는 `pbench.suite`·`pbench.dev.tasks` 가 보여 준다. 실데이터에서 이 수가 0 이 아니면 data-engineer 가 어떤 문항이 빠지는지 id 로 본다(글은 보지 않음 — 지문 때문에 시험 묶음이 줄어드는 정도가 사람 판단거리일 수 있음).
  - **새 measure**: `pbench.dev.context_attached`(지문을 접은 문항 수 — 못 접으면 거부이므로 `context_items` 와 같음)·`context_missing`(지문이 필요한데 못 접은 수 — 0 이어야 하며 0 이 아니면 거부됐을 것·postcheck 도 0 을 요구)·`context_docs`(읽은 지문 문서 수 — 필요한 문서만 읽음, `context` 입력이 없으면 null)·`context_dropped_answer_in_prompt`.
  - **postcheck `pbench.context_attached_recheck`**(suite_main·suite_pool): 입력(qa·`context`)에서 접기를 **따로 구현한 코드**(`checks.indep_context` — `devsuite` 의 접기·지문 검사 함수를 부르지 않음)로 다시 만들어 산출 문항 `question` 이 모두 같고, 지문을 못 얻은 문항이 없고, measure 의 `context_items`·`context_attached`·`context_missing` 이 다시 센 값과 같음을 본다(지문 칸이 생기기 전 판의 산출은 지문 문항이 없을 때만 칸 대조를 건너뜀). 음성 대조(PB-95): 구분 줄 변이·접지 않는 변이·정답 포함 문항을 거르지 않는 변이가 모두 FAIL, PB-93: 줄기 열쇠를 접은 글에서 구하는 변이는 gate 가 문안 오라클과 달라져 잡힘.
  - **차단목록**: 이 run 의 차단목록(쓰지 않음)의 파생 층은 산출 문항의 `question`(접은 글)으로 짓는다 — 학습 차단의 정본이 아니므로 바꾸지 않음(v0.1·최종 차단목록은 원문 질문으로 지음).
  - **판 올림·`[compat]`**: 올리지 않음. 기존 두 명령은 이 코드를 거치지 않고, `holdout_dev` 도 지문이 필요한 문항이 없는 입력이면 params·`content_id`·`suite.json`·`items`·`access.json`·`blocklist` 바이트가 옛 구현(`3b47177`)과 같다(시험 PB-96 — `measures.json` 에만 새 칸 `context_*`·장부 사유 `context_answer_in_prompt`(0)가 더해짐, content_id 밖). 지문 입력이 있는 run 은 옛 구현에선 아예 만들 수 없던 것(지문 없이 실려 잘못된 문항이 됨)이라 대조 대상이 아님.
  - **재개·샤드**: 기존과 같이 없음(입력 수천 건·메모리 안의 일, 쓰기는 원자적). 지문 문서는 필요한 것만 메모리에 올린다.
  - **v1 에서 가져온 것·버린 것(D2-0054)**: ㉡ 읽은 곳 `dsm/pipeline/stages/s04_evalset/run.py`(`_block` — 문항 블록 = 과목 줄·질문 줄·**지문 줄(있을 때만)**·보기 줄들·정답 줄; 지문·질문 모두 `nfc(...).strip()`). 가져온 것: 지문이 있는 문항은 지문을 문항 입력에 **함께 싣는다**는 동작, 지문·질문을 NFC 하고 앞뒤 공백을 떼는 규칙(v2 는 지문만 뗌 — 질문은 ingest 가 이미 정돈한 글이라 한 글자도 안 바꾸는 쪽이 줄기 열쇠·정답 포함 검사와 어긋나지 않음). 버린 것: 지문을 질문 **뒤** 별도 줄로 두던 자리(v1 은 질문→지문→보기; v2 는 호출 쪽 결정으로 `{지문}\n\n{질문}` — 지문이 길어 질문을 맨 끝에 두는 꼴), 지문을 문항 레코드에 복사해 두던 정규화 사본(v2 는 지문을 text 산출물 한 벌로 두고 `doc_ref` 로 가리킴).
  - **시험**: `tools/pbench/tests/test_pbench_dev_context.py`(PB-92~97 — 접은 글 정확히·measure·정답 포함 제외·gate 불변(문안 오라클·지문 글 교체·옛 소스)·입력 없음/문서 없음/모호/권리 거부(음성 대조)·postcheck 음성 대조 셋·지문 없는 입력의 바이트 골든·선언).
- **postcheck `pbench.exam_split_recheck`** 는 입력에서 배정을 **따로 구현한 코드**(`checks.indep_split` — 묶음은 BFS, 몫은 분수 연산; `devsuite` 의 연결 성분·몫 나눔·고르기를 부르지 않음)로 다시 셈해 시험·풀 문항 집합·measure 의 gate 목록·sha256 이 같음과 gate 문항이 이 산출에 없음을 본다. 음성 대조(시험 PB-87): gate 가 새는 변이·같은 줄기 묶음을 안 잇는 변이·시험과 풀이 겹치는 변이·연도 몫을 균등으로 바꾼 변이가 모두 FAIL.
- **판 올림·`[compat]`(D2-0422) 판단**: 판 올림 없음(`contract_version` 5 유지), `[compat]` 는 그대로(`compatible_from = 3`, `commands` 제한 없음). 근거: 기존 두 명령의 파라미터 모델·산출은 이 구현이 건드리지 않는다 — 시험 PB-91 이 기준 커밋(`51740c1`)의 소스로 만든 사슬(ids → derive → holdout v0)과 지금 소스의 사슬을 비교해 **registry·suite 둘·blocklist 의 content_id·params 해시·산출 파일 바이트가 같고**, 옛 소스 산출물을 지금 코드의 단독 재검사가 통과시키며(필수 measure 이름에서 `pbench.dev` 를 holdout_dev 밖은 뺌), spine `_compat_why` 가 소스 지문만 다른 옛·새 성분을 「끝남(호환)」으로 본다. 소스 지문은 `run_key` 성분이라 소스를 고치면 바뀌는 것이 정상이고 호환 판정이 그 성분을 건너뛴다. 판을 올렸다면 기존 `ids`·`holdout` 의 완료 산출(승인판 포함)이 「낡음」으로 보이지 않도록 `[compat] commands = ["ids", "holdout"]` 가 필요했을 것이다(D2-0422 — 호환은 도구 하나에 하나). 올리지 않으므로 필요 없고, 새 명령 `holdout_dev` 의 run 은 처음부터 새 run 이다. 변경한 명령의 출력 규칙이 달라지면(예 holdout 의 외부 문항 task 를 세분하도록 바꾸는 경우) 그때 올리고 `commands = ["ids"]` 로 좁힌다(prep 의 D2-0422 선례).
- **재개·샤드**: 개발 묶음은 입력 기록 수천 건·메모리 안의 일이라 중간 산출 샤드·재개를 두지 않는다(`holdout` 과 같음 — 쓰기는 원자적이고 실패하면 `_tmp-*` 만 남음, manifest 는 postcheck 통과 뒤에만).
- 시험: `tools/pbench/tests/test_pbench_dev_suite.py`(PB-80~91), 지문 접기 `tools/pbench/tests/test_pbench_dev_context.py`(PB-92~97).

## 20. 계약 판 6 — 봉인 시험 묶음 0.1판(holdout v0.1)·최종 차단목록·생성 갈래 (계약 문안 2026-11-12 — 구현 대기)

> 근거: 사람 결정 D2-0294(본문 의존 보존은 P3 가 정제된 글로 — v0.1 은 pbench 자기 산출)·D2-0420(최종 보존 = 2026 기출 420, 2022~2025 기출 1,000 = 최종 보조 후보·봉인 유지)·D2-0427(채점형 2과제 봉인 유지 — 재검토 Q2-165)·D2-0428(`final_aux` 이름·열기)·D2-0432 ③④(mix 의 v0.1 받기 = (가), 봉인 승인 전 필수 검사)·D2-0434 ③(gate 목록 먼저 고정)·D2-0435 ②(지문 접기를 봉인 묶음에도)·D2-0445·D2-0446(최종 평가에 생성 문항 혼합 — 원문 제한 없음, 문항 자체의 학습만 막음, 생성 문항도 봉인, 출처 표지·출처별 보고, 사람 전수 검수 통과분만)·D2-0447(사람 표본 감사 단계를 뺌 — 봉인 승인은 기계 검사와 수치로)와 2026-11-12 사람 지시(조율자 전달: 최종 평가는 기출 외에 **생성 문항을 추가로 넣는 것을 전제** — 생성 갈래는 정식 갈래, 갈래별 봉인 시점 분리). 계획 요약 `work/p3-holdout-plan/REPORT.md`(A1 단계). 이 절은 §18(규칙 안건)·§18.13(`final_aux`)·§19(개발 묶음)을 **계약으로 묶는 판**이고, 겹치는 곳은 이 절이 이깁니다. 2026 기출·2022~2025 기출 문항의 본문은 이 문서·measure·로그·보고 어디에도 싣지 않습니다(수·id·해시만).

### 20.0 이 판이 하는 일과 하지 않는 일

| 한다 | 하지 않는다(어디로) |
|---|---|
| ① **사람 저작 봉인 묶음 셋**: `final_heldout`(2026 기출 420) · `final_aux`(2022~2025 기출 gate 1,000 — D2-0440 ① 고정 목록) · 채점형 2과제 묶음(tier = 사람 값, 지금 `final_aux` — D2-0427) | 사람 표본 감사·감사 표집·Wilson 구간(D2-0447 ① — P3 밖) |
| ② **id_registry v0.1** = 연구용 v0(`id-registry-study-v0`) + 본문 의존 추가분(근접 중복·같은 지문으로 봉인·평가 문항과 한 성분이 된 학습 쪽 기록), v0.1 ⊇ v0 단조 검사 | 정제(prep) 다시 돌리기(D2-0294 — 정제는 v0 만 씀) |
| ③ **차단목록 v0.1**(이 run 의 모든 묶음 + 개발 묶음 차단목록의 파생 층을 합친 학습 차단의 정본) | 누출 통제 실험(§18.6 — 본 학습 전, P3 밖 D2-0432 ④) |
| ④ **겹침 보고 `contam_report`**(학습 자료 겹침 적중 — prep `cross` 표시 겹에서 문항별로 모음 · KMMLU-Redux ↔ 기출 · 개발 묶음 ↔ 봉인 성분 충돌 목록) | 회원 추론 탐침(eval `contam_canary` 참고 열) |
| ⑤ **근접 중복 실측 표**(새 명령 `overlap`) — 사람 값 H-a·H-b 의 재료 | 경계값 고르기(사람 — Q2-164·Q2-097) |
| ⑥ **생성 갈래**(새 명령 `final_gen`) — 사람 전수 검수 통과 표지가 있는 생성 문항을 받아 봉인 묶음 하나와 **문항 단위 차단목록**을 따로 냄(사람 저작 묶음 봉인과 시점 분리) | 생성 자체·검수 시트·검수 결과 기록(생성 도구 — §20.18 「생성 도구 쪽 안건」) |
| ⑦ 출처 표지 `item_origin` 의 보고용 갈래(사람 저작 / 생성)와 출처별 집계 measure | 출처별 점수 표(eval·report — §20.18 「eval 쪽 안건」) |
| — | 본문 tier 셋(전원합의체 층·조문 지식 겹침·법령 시점 — 계획 P3)·1-hop 역링크 표·`release`·긴맥락 BPB 셋 — 다음 판 안건으로 남김(지금 봉인·차단목록에 닿지 않음) |

### 20.1 명령 — 셋을 더하고 기존 셋은 그대로

| 명령 | 하는 일 | 왜 따로인가 |
|---|---|---|
| `overlap`(새) | 근접 중복 **실측 표**만 냄 — 길이 구간 × 유사도 띠별 쌍 수, 후보 경계값마다 합쳐지는 문항·성분 크기·거대 성분 몫, 원천 쌍별(기출↔기출·기출↔KMMLU-Redux·평가↔학습 QA) 표. 문항 글 없음 | 사람 값(H-a·H-b)이 없어도 돌아야 함 — 값이 필요한 `final` 과 가름. 레시피 run 의 outputs = 생산 역할(spine R1) |
| `final`(새) | 사람 저작 봉인 묶음 셋 + v0.1 + 차단목록 v0.1 + 겹침 보고 + 봉인 문항 근접 색인 | 산출 역할 집합이 `holdout` 과 다름 |
| `final_gen`(새) | 생성 갈래 봉인 묶음 + 문항 단위 차단목록 | 생성 문항이 **늦게** 들어와도 사람 저작 묶음의 content_id·승인이 흔들리지 않게(사람 지시 ③) |
| `ids`·`holdout`·`holdout_dev` | 그대로(출력 규칙 불변 — §20.12 `[compat]`) | |

### 20.2 입력과 출력

| 명령 | 소비(역할: 타입) | 산출(역할: 타입) |
|---|---|---|
| `overlap` | `external`: qa_jsonl, 여럿(기출 두 산출 + `bench-kmmlu-redux-qa`), evaluate, carries · `qa_domain`: qa_jsonl, 여럿, 선택(학습 쪽 도메인 QA — `holdout_ids --run study` 와 같은 다섯), carries = false(글은 메모리에서만, 산출에 싣지 않음) · `candidates`: bench_candidates, 여럿, 선택, evaluate, carries · `registry`: id_registry(연구용 v0, 제어) · `registry_eval`: id_registry(평가 목록, 제어) | `profile`: **overlap_profile**(새 타입 — §20.13) |
| `final` | `registry`: id_registry(연구용 v0 = `id-registry-study-v0`, 제어 — v0.1 이 품을 판) · `registry_eval`: id_registry(`id-registry-eval-v0`, 제어) · `external`: qa_jsonl, 여럿(`polqa-v1-qa`·`polqa-v1-heldout-qa` — 기출 / `bench-kmmlu-redux-qa` — 대조만), evaluate, carries · `context`: text_jsonl, 여럿, 선택(`polqa-v1-text` — 지문 접기, D2-0435 ②), evaluate, carries · `candidates`: bench_candidates, 여럿(채점형 2과제 — `law-bench-candidates-study` 의 조문 번호 + 115 쟁점 극성 후보, Q2-165), evaluate, carries · `qa_domain`: qa_jsonl, 여럿(학습 쪽 도메인 QA — 근접 중복 간선의 상대), carries = false · `marks`: clean_marks(제어 — prep `cross` 의 평가 겹침 표시) · `blocklist_other`: blocklist, 여럿, 선택(제어 — 개발 묶음 차단목록: `blocklist-study-v0`·`blocklist-tune-v0`·`blocklist-general-v0`) | `id_registry`: id_registry(v0.1) · `suite_final_heldout`: eval_suite(tier `final_heldout`) · `suite_final_aux`: eval_suite(tier `final_aux`) · `suite_scored`: eval_suite(tier = 파라미터 `scored_tier`) · `blocklist`: blocklist(v0.1) · `contam`: contam_report · `near_index`: **overlap_index**(새 타입 — 봉인 문항의 근접 색인, 글 없음) |
| `final_gen` | `gen_items`: bench_candidates, 여럿(생성 도구의 벤치 용도 산출 — `item_origin = generated` + 검수 통과 표지), evaluate, carries · `registry`: id_registry(**v0.1** — `final` 의 산출, 제어) · `near_index`: overlap_index(`final` 의 산출, 제어 — 사람 저작 봉인 문항과의 근접 대조를 **봉인 묶음을 열지 않고** 하는 길) · `blocklist_human`: blocklist(v0.1, 제어 — 열쇠 겹침 대조) · `gen_prior`: blocklist, 선택(제어 — 직전 생성 차단목록의 불변 판 `@v<N>`, 누적 검사 — §20.11 주의) | `suite_final_gen`: eval_suite(tier `final_heldout`, 문항 전부 `item_origin = generated`) · `blocklist`: blocklist(파생 층만 — id 층 0줄) |

- **봉인 묶음을 입력으로 받는 명령은 없습니다** — 입력에 봉인 tier 의 eval_suite 가 있으면 spine 이 열기 결정을 요구하므로(spine §5.7) `final_gen`·mix·생성 도구는 봉인 문항 대신 `near_index`(MinHash 밴드 열쇠·정규화 열쇠 해시만)와 차단목록(해시만)을 받습니다. 개발 묶음(easy·main)도 `final` 이 읽지 않고 그 run 들이 낸 **차단목록**(`blocklist_other`)을 받음 — main 묶음을 읽으면 spine 이 조회 사건을 남기기 때문(§5.7 「easy·main 조회 횟수」 — 차단목록 짓기는 조회가 아님).
- **원천 문서(정제 corpus)를 다시 훑지 않습니다**: 학습 자료 ↔ 평가 문항 겹침은 prep `cross` 가 이미 같은 평가 목록으로 재 표시 겹(`clean_marks` 의 `eval.eval_refs`)에 남겼으므로(prep.md §17.7), `final` 은 그 표시를 문항별로 모아 겹침 보고를 지을 뿐입니다. 생성 갈래 문항은 원문에서 만든 것이라 원문과 겹치는 것이 정상이고(D2-0446 ② — 원천 지식은 오염이 아님) 막는 것은 문항 자체의 학습뿐 — 문항 단위 차단목록이 그 일을 함.
- **권리**: 봉인 묶음의 parents = external·context·candidates(carries) + 제어 입력. `qa_domain` 은 글을 산출에 싣지 않으므로 carries = false(§17.2 와 같은 근거). 기출은 저장·평가만(D2-0116 ⑬).

### 20.3 규칙

**① 문항 모으기 — 갈래별**

| 갈래 | 출처 | 묶음(산출) | 수의 정본 |
|---|---|---|---|
| 최종 보존 | `holdout.final_heldout_sources`(2026 기출) 원천의 적격 문항 전부 | `suite_final_heldout` | config `holdout.polqa_split.reserve` |
| 최종 보조(기출) | 2022~2025 기출 중 §19.4 ①~④ **같은 함수**로 다시 구한 gate 문항 — 다시 구한 목록의 sha256 이 고정 기록 config `holdout.final_aux_gate_ids_sha256`(D2-0440 ① 값)과 다르면 시작 전 거부 | `suite_final_aux` | `holdout.polqa_split.gate` |
| 채점형 2과제 | `candidates` 의 조문 번호 맞히기 + 115 쟁점 극성(Q2-165 ① — 생산자는 derive 다음 판) 각 과제에서 묶음 해시 순으로 과제당 `holdout.min_items_per_task` 에 닿을 때까지(§19.4 ④ 의 「닿을 때까지 담음」 규칙) | `suite_scored`(tier = `scored_tier`) | `holdout.min_items_per_task` |
| 생성 | `final_gen` 의 입력 전부(검수 통과분) | `suite_final_gen` | 생성 도구 쪽(Q2-166) |

- 적격(기출): §4.1 의 외부 문항 조건(kind = choice · 사람 저작 · 제외 표시 없음) 그대로. **기출 문항은 tier 를 둘 이상 가지지 않음**(2026 은 `final_heldout` 만, gate 는 `final_aux` 만, tune·풀은 이 명령이 싣지 않음).
- **보기 순서**: 기출·외부는 원천 그대로(`position_rule = source` — §4.1), 채점형·생성 문항은 §4.2 정답 위치 균형 배치(`bench.mcq_position`).
- 노출 표지(§4.2): 기출 = `{question: blocked, source_text: external}`, 조문 번호 = `in_training`, 115 쟁점 극성 = 그 문서 단위의 train_policy 로(§4.2 규칙), 생성 = `{question: blocked, source_text: in_training}`(원문 제한 없음 — D2-0446 ②, 원문 문서가 v0.1 의 `exclude_doc` 단위면 `held_out`).

**② 지문 접기(D2-0435 ② 를 봉인 묶음에도)** — §19.10 의 규칙 그대로(`question = {지문}\n\n{질문}`, 못 얻으면 거부, 묶음·배정은 접기 **전** 기록으로). 접은 질문에 정답 글이 들어가 `item.answer_not_in_prompt` 에 걸리는 문항은 **싣지 않고 셈**(`pbench.final.context_answer_in_prompt{<묶음>: n}`) — 봉인 묶음의 수가 config 값보다 줄면 그 수를 그대로 보고하고 대체 문항을 채우지 않음(봉인 문항 집합을 결과를 보고 바꾸지 않음). 표본 실행에서 이 수가 0 이 아니면 전체 실행 전에 조율자에게 올림(D2-0435 ② 「많으면 계약 질문」).

**③ 질문 근접 중복(§18.1 확정)** — 대조 글과 판정:
- **대조 글**: 기출 = 줄기 + 정렬한 보기(§16.3 r2 의 열쇠 재료와 같은 필드 — 원천이 적어 둔 줄기·보기; 제목·본문 휴리스틱 금지), 그 밖 = 질문(지시) 글. 정규화 = `norm-1`(§4.3). **틀 문구 제거**(`tmpl-1`, 규칙 상수): 입력 산출물(원천)마다 정규화한 질문의 머리·꼬리 조각 가운데 그 원천 문항의 1% 이상·20문항 이상에 되풀이되는 가장 긴 조각을 떼고 잼 — 뗀 조각의 수·길이는 measure(`pbench.overlap.template_affixes{<원천>: {n, chars_max}}`)로만(조각 글은 싣지 않음). 판단: 원천이 적어 둔 필드가 아니라 빈도로 고르는 규칙이라 `overlap` 표가 「뗀 경우 / 안 뗀 경우」 두 열을 나란히 내고, 사람이 H-a 를 고를 때 함께 봄(뗀 쪽이 성분을 더 키우면 보수 쪽).
- **판정**: 길이 L(틀 제거·정규화 뒤 글자 수) ≤ `near_dup.exact_max_chars` → 정규화 글 완전 일치만 · L ≥ `near_dup.jaccard_from_chars` → 글자 5-그램 Jaccard ≥ `near_dup.jaccard`(0.8 — D2-0384 A1) · 사이 → 문턱을 1.0 에서 0.8 로 선형(두 글 중 짧은 쪽 길이 기준). 후보 쌍은 MinHash·LSH(§18.11 의 prep `dedup.py` 사본 — `oph_signature`·`band_keys`·`jaccard`·`UnionFind`), 판정은 **정확 Jaccard** 로 다시 셈(밴드 적중만으로 잇지 않음). 짧은 글 규칙(§18.11 3-2): `near_dup.short_min_words` 어절 미만이거나 `near_dup.answer_token_vocab` 만으로 된 글은 근접 간선을 만들지 않고 사유별로 셈(`pbench.overlap_skipped_by_reason`) — 어휘 대조는 정규화 **전**.
- **값의 자리**: `exact_max_chars`·`jaccard_from_chars`·`short_min_words`·`answer_token_vocab` 는 사람 값(Q2-164 — `overlap` 실측 표 뒤). 값이 하나라도 null 이면 `final` 은 표본·전체 모두 시작 전 거부(`param_value_missing` — 값 없이 봉인 묶음을 만들지 않음). 출발점(조사 A §0 ② 의 decon 선례 — 「합친 길이 20 토큰 이하 완전 일치, 50 토큰 이상 0.8」 ㉡)은 Q2-164 의 추천 재료.

**④ 묶음 = 연결 성분과 쪽 배정** — 간선 = 연구용 v0 의 묶음(§3.3·§17) ∪ 평가 목록의 묶음(§16.3) ∪ ③ 의 근접 간선(평가 문항끼리 · 평가 문항 ↔ 학습 쪽 도메인 QA 기록) ∪ 같은 지문 간선(§17.12 ③ 규칙 그대로). 한 성분에 여러 쪽이 걸리면 **강한 쪽이 이김**: 봉인(`final_heldout` > `final_aux` > 채점형) > 개발(tune·풀·main·easy) > 학습. 결과:
  - 학습 쪽 기록이 평가·봉인 문항과 한 성분 → v0.1 에 단위로 더함(사유 `group_closure` 그대로 — 새 사유 이름 없음, 정책 `exclude_item`; 그 기록이 가리키는 지문 문서는 문서 단위로 번지지 않음 — §3.3 「항목은 문서 묶음으로 번지지 않음」과 같은 이유, D2-0125).
  - 개발 묶음 문항이 봉인 문항과 한 성분 → 봉인 쪽은 그대로, 그 개발 문항 id 를 `contam` 의 `dev_conflicts` 에 적음(§19.4 ⑦ 의 「제외 문항 id 목록」을 사람·에이전트가 아니라 이 명령이 냄). 개발 묶음 산출은 불변이고, 보고 단계와 다음 개발 묶음 run 이 이 목록을 받음(§20.18).
  - 봉인 문항끼리 다른 tier 가 한 성분 → 그대로 두고 셈(`pbench.final.cross_tier_components`) — 둘 다 학습에서 빠지므로 누출이 아니고, 출처별·tier 별 보고의 독립성 참고 값.
  - **gate 목록은 바뀌지 않음**(§19.4 ④ — 묶음이 합쳐져도 고정 목록으로 줄이기만): gate 문항이 2026 문항과 한 성분이면 gate 에서 빼지 않고 셈만.

**⑤ id_registry v0.1** — `registry.json.version = "v0.1"`, `purpose = "study"`, `rules_version` 새 값, `regroup_keys` = 네 키(근접 중복 포함), `sources` = v0 의 원천 ∪ `qa_domain` 의 원천. 단위 = v0 단위 전부(같은 id·사유·정책 — 묶음 id 는 합쳐지면 바뀜) + ④ 의 추가 기록. 단조: postcheck `pbench.contains_prior`(§17.4 와 **같은 검사 이름·같은 판정**, 대조 대상만 `registry` 입력). 추가분 보고(D2-0294 「추가분 수·비중」): `pbench.v01_added{units, by_source{…}, by_reason{…}, records_with_derived}`.

**⑥ 기출 대조와 KMMLU-Redux ↔ 기출(§18.7 ①)** — ③ 과 **같은 함수·같은 코드 길**(PB-73)로 KMMLU-Redux 문항과 기출 전부(2022~2026)를 대조해 적중을 `contam.kmmlu_hits` 에(양쪽 문항 id 의 해시 꼴 `eval_ref` — prep §17.7 과 같은 sha256(unit_id) 앞 12자, 글 없음). 어느 쪽에서 뺄지는 사람 값(Q2-167 ①) — 이 명령은 봉인 기출을 빼지 않음(봉인 집합을 결과로 바꾸지 않음).

**⑦ 차단목록 v0.1(학습 차단의 정본)** — id 층 = v0.1 단위 전부. 파생 층 = 이 run 의 세 묶음 문항의 `question`·`question_answer`·`title_answer`(§4.3·§4.3.1 그대로 — **접기 전 원문 질문**으로, §19.10 끝 항목) ∪ `blocklist_other` 의 파생 층 줄(같은 열쇠는 한 줄 — 가장 작은 item_id). `blocklist_other` 의 id 층은 복사하지 않고 v0.1 ∪ 평가 목록 단위 안에 있는지만 봄(precheck `inputs.other_blocklists_covered`). kind 목록·`norm-1` 은 그대로라 **types `blocklist` enums·세 사본 무변경**.

**⑧ 겹침 보고 `contam`** — 문항(봉인·채점형)마다 `{eval_ref, suite, origin, train_hits{item, item_answer, passage, citation}, kmmlu_hit, cross_tier}` + `dev_conflicts[{eval_ref, dev_suite}]`(개발 쪽 id 는 그 개발 묶음 산출의 문항 id 그대로 — 개발 문항 id 는 봉인 글이 아님). `train_hits` 는 `marks` 의 `eval.eval_refs` 를 모은 것(재지 않음 — marks 를 만든 평가 목록이 `registry_eval` 과 같은 content_id 인지 precheck `inputs.marks_eval_list_same`). **학습 쪽 적중 문서·기록의 처리**: 표시 겹의 `item`·`item_answer` 는 mix 가 이미 그 표시대로 다룸(prep·mix 계약) — 이 명령은 셈해 보고만. 적중이 남은 봉인 문항(학습 쪽에 문항+정답이 그대로 있는데 표시가 원천 인용으로 넘어간 경우 등)의 처리는 Q2-167 ②.

**⑨ 근접 색인 `near_index`** — 봉인·채점형 문항마다 `{eval_ref, suite, len_norm, exact_key, bands[]}`(정규화 글 해시와 MinHash 밴드 열쇠 — `tmpl-1`·`norm-1`·밴드 매개변수 판을 `index.json` 에). 글·보기·정답 없음 — 차단목록과 같은 층의 정보(해시)만. 소비자: `final_gen`(생성 ↔ 사람 저작 근접), 생성 도구(학습용 생성물 ↔ 봉인 문항 근접 — §20.18), mix(선택, 다음 판).

**⑩ 생성 갈래(`final_gen`)** — 사람 지시 ①~③·D2-0446:
- **받는 문항**: `item_origin = generated` 이고 `gen.purpose = bench` · `gen.review.status = passed`(사람 전수 검수 통과 — D2-0446 ③)인 문항만. 하나라도 아니면 입력째 거부(`input_invalid` — 「검수 통과 표지가 없는 생성 문항」, 조용히 거르지 않음: 전수 검수가 규칙이라 빠진 것은 생성 도구 쪽 사고). 검수 시트·판정 기록 자체는 받지 않음(생성 도구의 감사 시트·검수 결과 산출이 정본 — `gen.review.sheet_content_id` 로 가리킴).
  - 〔문서 주석 2026-11-20 — 도구 파일은 고치지 않음〕 **생성 평가 ① 실무 상황 판단 갈래**(eval `gensuite` 가 내는 문항 — `docs/design/geneval-production.md`)에서는 `gen.review.status = passed` = **두 에이전트 합의 판정 통과**(D2-0520 — 사람 결정 D2-0550 [1][2]) — 이 갈래에 한해 「사람 전수 검수」(D2-0446 ③)를 대체한다(조율자 기록 D2-0556). 문항의 `gen.review.reviewers` 에 두 판정 모델이 적혀 있어 구분된다. 받는 조건·코드 동작은 그대로.
- **원문 제한 없음**(D2-0446 ②): 문항의 `source_doc_id` 는 학습 문서여도 됨 → 이 갈래에는 types `item.units_registered`(문항의 단위가 registry 에 있어야 함)를 적용하지 않음(§20.13 — requires 를 `item_origin ≠ generated` 로 좁힘).
- **근접 대조**: ③ 규칙으로 생성 문항끼리 묶고(묶음 = 연결 성분 — 묶음 bootstrap 의 단위), `near_index` 와 대조해 사람 저작 봉인 문항과 한 성분이 되는 생성 문항은 **싣지 않고 셈**(`pbench.gen.dropped.near_human_sealed`) — 출처별 점수(생성만 vs 사람만)가 같은 문항을 두 번 세지 않게. `blocklist_human` 열쇠와 완전 일치도 같은 사유.
- **봉인과 tier**: 산출 묶음 하나, tier `final_heldout`(최종 평가 때 사람 저작 `final_heldout` 과 같은 열기 결정의 `eval_suites` 목록에 함께 들어감 — spine §5.7 그대로, tier 닫힌 목록 무변경). 새 tier(가칭 `final_gen`)를 두지 않은 까닭: 열기 규칙이 같고, 닫힌 목록을 바꾸면 spine·types·eval·cli 문구 사본이 함께 바뀜(§18.13 ⑦ 의 규모) — 출처 구분은 tier 가 아니라 문항 `item_origin`·`suite.json.origins` 로.
- **문항 단위 차단목록**: 파생 층 = 생성 문항마다 `question`·`question_answer`(그리고 `title` 이 있으면 `title_answer`) — kind 무변경. id 층 0줄(원문 단위를 막지 않음 — D2-0446 ②). 이 차단목록이 학습용 생성물(qagen·rephrase)과 mix 의 학습 기록을 문항 단위로 거름(§20.18).
- **시점 분리(사람 지시 ③)**: 사람 저작 묶음(`final`)은 생성 갈래를 기다리지 않고 봉인 승인. 생성 갈래는 **본 학습 자료(mix 의 본 학습 run) 확정 전**까지 승인돼 그 차단목록이 mix 에 들어가면 됨. 여러 번 들어오면 `gen_items` 를 누적해 다시 돌림(같은 출력 이름 — 새 판이 승인되면 별칭이 옮겨 감) — 새 판은 옛 판 문항을 **모두 품어야** 함(precheck `inputs.gen_prior_contained` — 레시피의 `gen_prior` 입력이 있을 때; 봉인 문항을 빼는 것은 결과를 보고 고르는 일이 될 수 있어 금지). 본 학습 mix 뒤에 생성 문항이 더해지면 그 mix 는 입력이 바뀌어 「낡음」(정상 — 학습 자료가 그 문항을 거르지 않았으므로).

### 20.4 출처 표지 — `item_origin` 과 보고 갈래

- 문항의 `item_origin`(types 닫힌 목록 `human`·`derived`·`generated` — 이미 있음)을 보고 갈래 둘로 읽음: **사람 저작 = `human` ∪ `derived`**(모델이 만들지 않음 — 원천 사람 저작 문항 또는 원천 구조에서 코드가 결정적으로 지은 문항), **생성 = `generated`**(모델 생성 + 사람 전수 검수). D2-0446 ① 의 「human | generated」를 이 두 갈래로 놓는 것은 설계 범위의 해석(장부 기록 후보) — 규칙 파생(`derived`)을 생성으로 세면 「모델이 만든 문항의 효과」를 가르려는 결정 취지가 흐려짐.
- **생성 모델·skill 판**(D2-0446 ①): 생성 문항에 선택 키 `gen{model, family, revision, served_model, skills[{name, version, sha256}], prompt_sha256, purpose, review{status, reviewers, sheet_content_id}}`(types `bench_candidates`·`eval_suite` record 의 선택 키 — §20.13, 사람 저작 문항에는 키 없음 → 옛 산출 바이트 불변). 칸 이름은 생성 공통 규약의 `metadata.gen` 과 같게(generation-common.md §G9 — 그쪽이 정본, 다르면 그쪽을 따름).
- **`suite.json.origins`**: `{human: n, generated: n, generated_by_model{<모델 판>: n}}` — 묶음마다(사람 저작 묶음은 `generated: 0`).
- measure `pbench.final.origins{<묶음>: {human, derived, generated}}`·`pbench.gen.origins{by_model{…}, by_area{<gen.area>: n}}`(영역 칸은 생성 도구가 적은 값 — Q2-166).

### 20.5 파라미터(판 6 — 새 명령 셋)

pydantic `OverlapParams`·`FinalParams`·`FinalGenParams`(기존 판별 합집합 `PbenchParams` 에 더함 — 키 집합으로 가름, §5 규칙).

| 이름 | 명령 | 꼴 | 필수·기본 | 출처 | 뜻 |
|---|---|---|---|---|---|
| 역할 이름과 같은 입력 파라미터(`external`·`qa_domain`·`candidates`·`registry`·`registry_eval`·`context`·`marks`·`blocklist_other`·`gen_items`·`near_index`·`blocklist_human`·`gen_prior`) | 해당 명령 | `{ref, content_id, path}` 또는 그 목록 | §20.2 | spine | 역할 이름 = 파라미터 이름(spine) |
| `regroup_keys` | overlap·final | 네 키 | 필수 | config `holdout.regroup_unit` | 네 키 모두 구현 값(판 6 부터 `question_near_dup` 구현) |
| `near_dup` | final·final_gen | `{exact_max_chars: int ≥ 0, jaccard_from_chars: int > exact_max_chars, jaccard: 0 < float ≤ 1, short_min_words: int ≥ 1, answer_token_vocab: [str]}` | 필수(값 null 이면 `param_value_missing`) | config `holdout.near_dup`(새 키 — Q2-164) | ③ |
| `giant_component_max_share` | final | 0 < float ≤ 1 \| null | 필수(null 이면 전체 실행 거부, 표본은 셈만) | config `holdout.giant_component_max_share`(새 키 — Q2-097) | 한 성분이 한 과제 문항의 이 몫을 넘으면 postcheck 실패(사람 decide 로 — §20.7) |
| `exam_split` | final | config 꼴 그대로 | 필수 | config `holdout.polqa_split` | gate·reserve 수(tune 은 읽지 않음) |
| `final_heldout_sources` | final | `[str]` | 필수 | config `holdout.final_heldout_sources` | 최종 보존 원천 |
| `gate_ids_sha256` | final | 64자리 16진 | 필수 | config `holdout.final_aux_gate_ids_sha256`(새 키 — 사람 값이 아닌 **고정 기록**, D2-0440 ①) | ① 의 대조 |
| `scored_tier` | final | enum `final_aux`·`main` | 필수 | config `holdout.scored_tasks_tier`(새 키 — 지금 값 `final_aux` = D2-0427, 재검토 Q2-165) | 채점형 묶음의 tier |
| `scored_min_items` | final | int ≥ 1 | 필수 | config `holdout.min_items_per_task` | 과제당 문항 수 |
| `position` | final·final_gen | §5 그대로 | 필수 | config `bench.mcq_position` | |
| `grid` | overlap | 도구 상수(파라미터 아님) | — | — | 후보 경계값 격자(완전 일치 끝 0~60자·0.8 시작 30~120자, 10자 간격) — 규칙 판 `ovl-grid-1` 에 고정 |
| `full_run_approval` | final·final_gen | `D2-NNNN@<표본 id 12자>` \| null | spine(`[run].approval_param`) | config `holdout.final_full_run_approval`·`holdout.final_gen_full_run_approval`(새 키 — 사람이 적는 승인 값, 배포 값 null) | 표본 먼저(§17.12 ⑩ 장치 그대로) |
| `seed`·`limit`·`log_level` | 셋 다 | §5 | | | `seed` 는 기존 기본 0 — gate 재계산이 §19 와 같은 시드여야 함 |

### 20.6 시작 전 검사(precheck)

공통 §A5 + `inputs.boundary_recheck`(받는 타입마다 checks ∪ requires) + 아래.

| 항목 | 명령 | 내용 | 오류 |
|---|---|---|---|
| `inputs.registry_version_v0` | overlap·final | `registry` 의 `version = v0`·`purpose = study` | `input_invalid` |
| `inputs.registry_v01` | final_gen | `registry` 의 `version = v0.1`, `near_index`·`blocklist_human` 의 parents 에 같은 registry | `input_invalid` |
| `inputs.candidates_registry_same` | final | candidates 의 parents 에 같은 `registry`(연구용 v0) content_id | `input_invalid`(recovery: 「채점형 후보를 연구용 보존 목록으로 다시 만듭니다 — `pmodel run derive_bench_study`」) |
| `inputs.final_sources_present` | final | `final_heldout_sources` 의 원천이 `external` 에 있음(없으면 최종 보존 묶음이 빔) | `input_invalid` |
| `inputs.gate_ids_fixed` | final | §19.4 ①~④ 로 다시 구한 gate 목록 sha256 = `gate_ids_sha256` | `input_invalid`(「gate 목록이 기준점 때 고정한 것과 다릅니다 — 입력 기출 산출물·시드·분할 값이 바뀌었는지 `pmodel show holdout_dev` 와 대조」) |
| `inputs.marks_eval_list_same` | final | `marks` 의 `marks.json.inputs` 에 든 평가 목록 content_id = `registry_eval` | `input_invalid` |
| `inputs.other_blocklists_covered` | final | `blocklist_other` 의 id 층 단위 ⊆ v0.1 단위 ∪ `registry_eval` 단위, `norm_version` 이 아는 판 | `input_invalid` |
| `inputs.gen_reviewed` | final_gen | 모든 문항이 `item_origin = generated`·`gen.purpose = bench`·`gen.review.status = passed` | `input_invalid` |
| `inputs.gen_prior_contained` | final_gen | `gen_prior` 입력이 있으면 그 차단목록 파생 줄의 `item_id` 집합 ⊆ 이번 입력 문항 id | `input_invalid` |
| `params.near_dup_set` | final·final_gen | `near_dup` 의 값이 모두 있음 | `param_value_missing` |
| `params.full_run_approved` | final·final_gen | §17.12 ⑩ 그대로 | `human_input_needed` |
| `inputs.external_kind`·`edges.none` | 해당 | §6 그대로 | |

### 20.7 사후 검사(postcheck) — 봉인 승인의 기계 검사(D2-0447)

| 산출 | 검사 |
|---|---|
| `id_registry`(v0.1) | types `id_registry` 전부 + `pbench.contains_prior`(v0 단조) · `pbench.groups_recheck`(근접 간선 포함 — **독립 재셈**, PB-69) · `pbench.ledger_closure` · 공통 셋 |
| 봉인·채점형 묶음 | types `eval_suite` 전부 + `suite.group_matches_registry`(§18.2) · `pbench.position_balance`(채점형·생성만) · `pbench.final_split_recheck`(갈래 배정·gate 목록·접기를 **산출 함수를 부르지 않는 코드**로 다시 셈 — §19 의 `indep_split`·`indep_context` 사본 규칙) · `suite.gate_human_authored_only`(§18.10 — **사람 저작 묶음 셋**에서 `item_origin ∈ {human, derived}`) · `pbench.no_cross_tier_items`(한 문항 id 가 두 묶음에 없음) · `pbench.giant_component`(값이 있을 때 — 넘으면 실패, measure 는 늘 냄) |
| `suite_final_gen` | types 전부 + `suite.gen_only_reviewed`(문항 전부 생성·검수 통과) · `pbench.gen_not_near_human`(near_index·blocklist_human 대조 독립 재셈 = 0) |
| `blocklist`(v0.1·생성) | types `blocklist` 전부 + `pbench.blocklist_covers`(파생 층 = 이 run 묶음 문항 × 열쇠 + `blocklist_other` 파생 줄 − 겹침 — §7 식의 확장) |
| `contam`·`near_index`·`profile` | 새 타입 checks(§20.13) + `pbench.no_eval_text`(prep `no_eval_text` 와 같은 꼴 — 봉인·기출 정규화 글의 20자 창이 산출 어느 파일에도 없음) |

- **봉인 승인 조건**(D2-0447 ① — 사람 표본 감사 없음, 승인 명령은 사람이 `pmodel decide` 로): 위 postcheck 통과(통과하지 못하면 산출물이 생기지 않음) + measure 확인 다섯 — ⓐ v0.1 ⊇ v0(`contains_prior`) ⓑ 학습 자료 겹침 적중 중 처리 안 된 봉인 문항 0 또는 Q2-167 ② 처리대로 ⓒ KMMLU-Redux ↔ 기출 적중 수(Q2-167 ①) ⓓ 거대 성분 경보 통과(Q2-097) ⓔ 기출 원천 행·반입 직후 census 있음(계획 P3 완료 행 — 원천 행 `polqa_v1`·`polqa_v1_heldout` 과 ingest census). 사람이 정한 값이 필요한 ⓑⓒⓓ 는 gates.toml 초안(advisory, `pending_tool` — 주석)으로 화면에 보임.

### 20.8 measures

`pbench.overlap.pairs{<원천 쌍>: {<길이 구간>: {<유사도 띠>: n}}}`·`pbench.overlap.grid{<exact_max>/<jaccard_from>: {merged_items, components, max_component_share, by_pair{…}}}`·`pbench.overlap.template_affixes`·`pbench.overlap_skipped_by_reason`(overlap) · `pbench.final.suites{<묶음>: {n, by_task, by_year?, position_counts}}`·`pbench.final.gate_ids_sha256`·`pbench.final.context_answer_in_prompt`·`pbench.final.cross_tier_components`·`pbench.final.origins`·`pbench.v01_added`·`pbench.groups`(§8 에 길이 구간 열 — §18.1)·`pbench.giant_component{max_share, task, n}`·`pbench.contam{train_hit_items{<묶음>: n}, kmmlu_hits, dev_conflicts}`·`pbench.blocklist`(§8 + `from_other`)(final) · `pbench.gen{items, dropped{near_human_sealed, key_collision}, origins}`(final_gen) · 공통 `pbench.ledger`·`sample`·`extrapolated_full`·`wall_seconds`·`peak_rss_mb`. **재지 않는 칸은 null**(§17.12 ⑥ 규칙 — 0 을 박지 않음). 문항 글·보기 글은 어느 measure 에도 없음.

### 20.9 오류와 recovery 재료

공통 §A5 + 아래(이름은 기존 이름만 — 새 오류 이름 없음; `param_value_missing`·`human_input_needed` 는 이미 있는 이름).

| 상황 | 오류 | recovery 문안(구현 회차가 errors.py 사본과 한 커밋) |
|---|---|---|
| 근접 중복 경계값 없음 | `param_value_missing` | 「근접 중복 경계값(config holdout.near_dup)이 비었습니다 — `pmodel run holdout_overlap` 의 실측 표(`pmodel show holdout_overlap`)를 보고 사람이 값을 적은 뒤 다시 실행합니다」 |
| gate 목록 불일치 | `input_invalid` | §20.6 |
| 검수 통과 표지 없는 생성 문항 | `input_invalid` | 「사람 전수 검수를 통과한 생성 문항만 받습니다 — 생성 도구의 검수 결과 반영 단계를 먼저 실행합니다」 |
| 거대 성분 초과 | 사후 검사 실패 | 「한 묶음이 과제 문항의 기준 몫을 넘습니다 — 실측 표를 보고 경계값(holdout.near_dup) 또는 경보 값(holdout.giant_component_max_share)을 사람이 다시 정합니다」 |

### 20.10 표본 실행

공통 §A3. `overlap` = 원천마다 묶음 해시 순 앞 N(봉인 원천도 표본에 듦 — 산출에 글이 없으므로). `final` 표본 = `holdout.study_sample_limit` 꼴의 앞 N 묶음 + **봉인 갈래마다 바닥 1 묶음**(2026·gate·채점형 각 과제) — 단 gate 목록 대조(`inputs.gate_ids_fixed`)는 표본에서도 전체 목록으로(목록은 기출 전체에서 구해야 뜻이 있음 — 표본은 싣는 문항만 줄임). 표본 산출은 승격 불가(spine). 승인 잠금: 전체 실행은 `full_run_approval` = 승인한 표본 id(§17.12 ⑩ — derivation_key 대조, 코드를 바꾸면 표본부터 다시). 외삽 = §10 판 2 셈.

### 20.11 tool.toml 초안(구현 회차가 옮김 — 지금 `tools/pbench/tool.toml` 은 고치지 않음)

```toml
[tool]
contract_version = 6   # 판 6(pbench.md §20): 명령 overlap·final·final_gen, id_registry v0.1, 봉인 묶음 셋, 차단목록 v0.1, contam_report·overlap_index·overlap_profile
commands = ["ids", "holdout", "holdout_dev", "overlap", "final", "final_gen"]

[compat]
compatible_from = 3
commands = ["ids", "holdout", "holdout_dev"]   # 판 6 은 기존 세 명령의 params·산출 바이트를 바꾸지 않음(증거 = 회귀 시험 PB-98). 새 명령 셋은 옛 산출이 없음 — 목록에 넣지 않아 다음 판에서 호환이 잘못 번지지 않게

# [[consumes]] — 새 역할(기존 역할은 commands 만 넓힘)
#   registry(id_registry): commands += ["overlap", "final", "final_gen"]
#   external(qa_jsonl): commands += ["overlap", "final"] · context(text_jsonl): commands += ["final"]
#   candidates(bench_candidates): commands += ["overlap", "final"] · qa_domain(qa_jsonl, carries=false): commands += ["overlap", "final"]
#   registry_eval(id_registry): commands += ["overlap", "final"]
#   새: marks(clean_marks, 제어, final) · blocklist_other(blocklist, many, 선택, 제어, final) · gen_items(bench_candidates, many, evaluate, carries, final_gen)
#        near_index(overlap_index, 제어, final_gen) · blocklist_human(blocklist, 제어, final_gen) · gen_prior(blocklist, 선택, 제어, final_gen — 아래 주의)
# [[produces]] — 새 역할
#   id_registry: commands += ["final"] · blocklist: commands += ["final", "final_gen"]
#   suite_final_heldout·suite_final_aux·suite_scored(eval_suite, final) · contam(contam_report, final) · near_index(overlap_index, final)
#   suite_final_gen(eval_suite, final_gen) · profile(overlap_profile, overlap)
# [run] approval_param = "full_run_approval" 그대로(final·final_gen 의 run 만 레시피가 실음)
# [measures].names += §20.8 의 새 이름 · [errors] 새 이름 없음(recovery 문안만 — errors.py 사본과 한 커밋)
```

- **주의 — `gen_prior`**: 옛 생성 묶음은 봉인 tier(`final_heldout`)라 eval_suite 로 받으면 spine 이 열기를 요구함 → `gen_prior` 는 **옛 생성 차단목록(blocklist)** 으로 받고 「옛 판 문항 id ⊆ 이번 문항 id」 를 차단목록 파생 줄의 `item_id` 로 봄. 참조는 **불변 판 번호 `art://pbench/blocklist-gen-v01@v<N>`**(spine 참조 문법 — `@approved` 로 걸면 새 판이 승인되는 순간 입력이 자기 자신으로 바뀌어 그 run 이 늘 「낡음」이 되는 고리가 생김). 첫 갈래에는 이 입력을 두지 않고, 갈래를 더할 때 레시피의 `<N>` 을 직전 승인 판 번호로 적음(`pmodel show pbench/blocklist-gen-v01` 의 판 목록).
- 역할 이름 `id_registry`(산출)와 소비 `registry` 는 다름(§2 규칙 — spine `load_tool` 의 parent 풀이).

### 20.12 `[compat]` — 판 변경이 보존 ID·정제·census 를 낡게 보이지 않게

- `contract_version` 5 → 6 은 pbench 모든 run 의 run_key 를 바꿈(spine — tool.toml 의 판이 키에 듦). `compatible_from = 3` + **`commands = ["ids", "holdout", "holdout_dev"]`**(D2-0422 장치)로 기존 run(`holdout_ids` v0·eval·study, `holdout` v0, `holdout_study`, `holdout_dev` tune·general)은 「끝남(호환)」 — 다시 돌지 않고 content_id 그대로라 하류(정제 `clean`·`clean_cross`·derive·mix `count`(census)·eval 기준점)가 낡지 않음(하류의 정체는 상류 run_key 가 아니라 입력 content_id 에 듦).
- **증거 요구(구현 회차)**: 회귀 시험 PB-98 — 판 5 fixture 의 세 명령 산출 파일 바이트(measures 의 새 null 칸 제외)가 판 6 코드와 같음. 그리고 실제 저장소에서 `pmodel status --json` 의 pbench·하류 단계 줄이 구현 커밋 전후로 같음(무관한 앞단계를 낡게 하지 않음 — AGENTS.md). 바뀌면 그 줄을 되돌리고 계약으로 다시 올림.
- 기존 명령의 공유 모듈(`_frame.py`·`typechecks.py`·`norm.py`)을 고치면 derive 사본도 같이 바뀌어 derive 단계 소스 지문이 바뀜 — derive 도 `[compat]`(그쪽 판 그대로면 compatible_from 만으로 「끝남(호환)」)이 있는지 구현 회차가 확인(지금 derive tool.toml 에 `[compat]` 없음 → **공유 사본을 고치지 않는 쪽으로 구현**하거나 derive 판 올림과 함께 `[compat]` 을 둠 — §20.17).

### 20.13 types.toml 묶음(구현 회차 — 지금 types.toml 은 주석 한 줄만)

record 문자열은 시험 오라클이 파싱하므로(키 추가 = 생산자 판 올림 + fixture 갱신) 구현 회차가 test-engineer 와 한 커밋으로:
1. **새 타입 `overlap_profile`**(생산 pbench overlap): `files = ["profile.json"]`, record = `{rules{tmpl, norm, shingle, grid}, inputs[{role, content_id}], pairs{…}, grid{…}, template_affixes{…}, skipped{…}}`, checks `profile.fields`·`profile.no_text`.
2. **새 타입 `overlap_index`**(생산 pbench final): `files = ["index.json", "items/shard_{idx:06d}.jsonl.zst"]`, record = `{eval_ref, suite, len_norm, exact_key, bands[]}`, index.json = `{rules{tmpl, norm, shingle, bands, rows}, inputs[…]}`, checks `index.fields`·`entry.order_by_key`.
3. **`contam_report` 자리표시 → v1-draft**(생산 pbench final): `files = ["contam.json", "items/shard_{idx:06d}.jsonl.zst"]`, record = `{eval_ref, suite, origin, train_hits{item, item_answer, passage, citation}, kmmlu_hit, cross_tier}` + contam.json `{dev_conflicts[{item_id, dev_suite}], kmmlu_hits[…], inputs[…]}`.
4. **`bench_candidates`·`eval_suite` record 에 선택 키 `gen?{…}`**(§20.4) — `item.required_fields` 주석에 「item_origin = generated ⇔ gen 이 있음」(새 검사 이름 없이).
5. **`bench_candidates` requires `item.units_registered` 를 `item_origin ≠ generated` 로 좁힘**(D2-0446 ② — 생성 문항은 원문 제한 없음) + 머리 주석의 「final_heldout·final_aux 에서 생성 문항 제외(D2-0089·0091 ①·0035)」를 D2-0446 으로 대체 표시.
6. `eval_suite` `suite.header` 주석에 `origins`(§20.4) — suite.json 키 추가.
7. 영향: pbench 판 6, derive(record 선택 키만 — 판 영향 없음, 생성 키를 만들지 않음), 생성 도구(벤치 용도 산출의 타입 = bench_candidates — 생성 도구 쪽 안건), eval(`gen` 칸을 읽어 출처별 보고 — eval 쪽 안건). 옛 산출물 무효 아님(선택 키·새 타입·좁힌 requires).

### 20.14 레시피 배선 초안

`recipes/police/recipe.yaml` 의 주석 블록 `holdout_overlap`·`holdout_v01`·`holdout_v01_gen`(구현 뒤 풂 — 지금 풀면 없는 명령·없는 config 키·없는 산출 이름 때문에 레시피 로드가 깨짐). 출력 이름: `overlap-profile-v01` · `id-registry-v01` · `suite-final-heldout-v01` · `suite-final-aux-v01` · `suite-scored-v01` · `blocklist-v01` · `contam-v01` · `near-index-v01` · `suite-final-gen-v01` · `blocklist-gen-v01` — 모두 **새 이름**(기존 승인 별칭을 옮기지 않음 — @approved 별칭 이동으로 하류가 저절로 새 판을 읽는 일 방지).

### 20.15 gates.toml 초안(주석)

`recipes/police/gates.toml` 끝의 주석 블록 — `holdout_v01.giant_component`(advisory, `threshold_ref = holdout.giant_component_max_share`)·`holdout_v01.unhandled_train_hits`(structural 0 — Q2-167 ② 결정 뒤 기준이 정해짐)·`holdout_v01.kmmlu_hits`(advisory, 기준 없음 — 보고). 모두 `pending_tool`(도구 measure 가 생기는 구현 회차가 active 로). 봉인 승인을 자동 승격(게이트 통과)으로 하지 않음 — **사람의 `pmodel decide` 승인**으로(봉인은 되돌릴 수 없는 행위라 사람 명령; 근거 수치는 기계).

### 20.16 수용 시험(PB-98~)

| # | 시험 | 음성 대조 |
|---|---|---|
| PB-98 | [compat] 회귀: 판 5 fixture 의 `ids`·`holdout`·`holdout_dev` 산출 바이트 = 판 6 | 기존 명령 규칙 하나를 바꾼 대역 → 바이트가 달라 잡힘 |
| PB-99 | 길이 적응 판정: 짧은 질문 한 글자 차이 = 다른 묶음, 긴 글 Jaccard 0.8 이상 = 같은 묶음, 사이 선형 | 고정 0.8 대역 → 짧은 쪽에서 틀려 잡힘 |
| PB-100 | gate 목록 고정: §19 와 같은 입력에서 sha256 같음 · 근접 간선이 gate↔tune 을 이어도 gate 불변, tune 문항이 `dev_conflicts` 에 | gate 를 다시 배정하는 대역 → sha 달라 잡힘 |
| PB-101 | v0.1 단조: v0 단위 전부 같은 id·사유·정책, 추가분은 `group_closure`·`exclude_item` | v0 단위 하나를 뺀 산출 → `contains_prior` 실패 |
| PB-102 | 봉인 묶음 사람 저작만: 생성 문항 하나를 `candidates` 에 섞은 fixture → `suite.gate_human_authored_only` 실패 | — |
| PB-103 | 생성 갈래: 검수 표지 없는 문항 하나 → 입력째 거부 · 사람 저작 봉인 문항의 근접 변형 → 싣지 않고 셈 · 차단목록 id 층 0 · 원문이 학습 문서여도 받음 | `units_registered` 를 생성에도 거는 대역 → 받아야 할 문항을 거부해 잡힘 |
| PB-104 | 봉인 글 비노출: 산출 디렉터리 전부에서 봉인 문항 20자 창 0(`no_eval_text`) | measure 에 질문 머리 글을 적는 대역 → 잡힘 |
| PB-105 | 개발 묶음 차단목록 합치기: `blocklist_other` 의 파생 줄이 모두 v0.1 차단목록에 · id 층은 복사 안 됨 | 파생 줄 하나를 빠뜨린 대역 → `blocklist_covers` 실패 |
| PB-106 | 지문 접기: 봉인 묶음의 접은 질문 = §19.10 꼴, 정답 든 문항은 싣지 않고 셈 | — |
| PB-107 | `overlap` 표: 격자 칸마다 합쳐지는 문항 수 = 같은 경계값으로 `final` 을 돌린 성분과 같음(같은 함수) | 다른 정규화 대역 → 수가 달라 잡힘 |
| PB-67~73(§18.11 ④) | 이 판에서 실제 시험으로 | |

### 20.17 구현 회차 범위·순서(에이전트 없이 돌 수 있게 — 모두 `pmodel` 명령으로 실행)

| 회차 | 담당 | 범위 | 어림(실작업일) |
|---|---|---|---|
| S1 | tool-builder pbench + test-engineer | `final`(근접 중복 제외 — 간선은 v0 묶음·평가 목록 묶음·r2 만, `near_dup` 값 요구는 S2 에서 켬)·v0.1·봉인 묶음 셋·차단목록 v0.1·`contam`(marks 모음·dev_conflicts)·`final_gen`·types 묶음 1~7·`[compat]`·PB-98·100~106 | 3 |
| S2 | tool-builder pbench + test-engineer | `overlap` 명령·길이 적응 근접 중복·틀 제거·짧은 글 규칙·`near_index`·KMMLU↔기출·거대 성분·PB-67~73·99·107 | 2 |
| D | tool-builder derive + test-engineer | 115 쟁점 극성 과제(Q2-165 ① 결정 뒤 — 입력 `qa`: aihub-115-qa, 연구용 v0 의 `case_reserve` 단위만 평가 후보) · derive_train 의 연구용 v0 + marks run(본 학습 과제 — mix 본 학습의 전제) · 공유 사본 처리(§20.12 끝) | 1.5 |
| M | tool-builder mix + test-engineer | mix 판 6(`docs/tools/mix.md` §18) | 1 |
| spine | spine-builder | §18.13 ⑦ 의 `final_aux` 이름·열기(이미 계약 — 구현 대기 상태면 같은 시기) | (§18.13) |

순서: S1 → S2 → (D 는 S1 과 병행 가능) → M. S1 만으로는 `final` 이 `near_dup` 없이 돌아 v0.1 에 근접 추가분이 없음 → **봉인 승인은 S2 뒤**. 합계 약 7.5 실작업일 + 실행(아래).

**실행 순서표(구현 뒤 — 승인·사람 값 자리는 사람)**

| # | 명령 | 다음으로 가는 조건 |
|---|---|---|
| 1 | `pmodel status --json`(앞뒤 대조용 저장) | — |
| 2 | `pmodel run derive_bench_issue --limit N` → `pmodel run derive_bench_issue` → `pmodel decide`(승인) — 새 단계(기존 `derive_bench_study` 에 run 을 더하지 않음: 별칭 이동·단계 막힘 방지, D2-0433 ① 선례) | Q2-165 결정 · 115 후보 수 ≥ `holdout.min_items_per_task` |
| 3 | `pmodel run holdout_overlap --limit N`(표본) → `pmodel run holdout_overlap`(전체 — 글 없는 표만이라 승인 잠금 없음) → `pmodel show holdout_overlap` | 실측 표 |
| 4 | 사람: config `holdout.near_dup`(Q2-164)·`holdout.giant_component_max_share`(Q2-097) 값 | 값 있음 |
| 5 | `pmodel run holdout_v01 --run final --limit <holdout.study_sample_limit>`(표본) → `pmodel show holdout_v01` | 표본 postcheck 통과·`context_answer_in_prompt` 확인 |
| 6 | 사람: 표본 승인 값을 `config.local.yaml` 의 `holdout.final_full_run_approval` 에 → `pmodel run holdout_v01 --run final`(전체) | 전체 postcheck 통과 |
| 7 | `pmodel show holdout_v01`(§20.7 ⓐ~ⓔ 수치) → 사람: `pmodel decide <산출 id> --choose approve --by <이름> --evidence <측정 근거>`(v0.1·차단목록·봉인 묶음 셋·contam·near_index 각각) = **사람 저작 갈래 봉인 승인** | 승인 대기 0(`pmodel decide` 목록) |
| 8 | `pmodel status --json` 을 1 과 대조(무관한 단계 줄 불변) | |
| 9 | (생성 갈래 — 생성 도구가 검수 통과 산출을 낸 뒤) `pmodel run holdout_v01_gen --run gen --limit N` → 승인 값 → `pmodel run holdout_v01_gen --run gen` → `pmodel decide … approve` | **본 학습 mix 전** |
| 10 | mix 본 학습 run(mix 판 6 — `registry_v01`·`blocklist`(v0.1)·`blocklist_add`(생성)) | P5·P6 |

### 20.18 다른 도구 쪽 안건(이 회차는 그 문서를 고치지 않음)

- **생성 도구 쪽 안건**(generation-common.md·qagen.md 담당 회차): ① 벤치 용도(`purpose = bench`)를 열 때 출력 타입 = `bench_candidates`(§20.13 ④ 의 `gen` 칸 — `metadata.gen` 칸 이름과 맞춤), 문항 꼴 = choice(보기·정답 — eval 채점 형식) ② 사람 전수 검수의 결과를 문항에 `gen.review{status, reviewers, sheet_content_id}` 로 반영하는 단계(감사 시트 `audit_sheet` → 판정 양식 → 통과분만 내는 명령) — 검수 통과분만 pbench `final_gen` 이 받음 ③ 학습용 생성과 벤치용 생성의 기록·산출 분리(D2-0446 ④ — 출력 이름·단계를 따로) ④ **학습용 생성물(qagen·rephrase) ↔ 벤치 문항 대조**: 생성 산출 postcheck 가 `blocklist-v01`·`blocklist-gen-v01`(열쇠 완전 일치 → 거부·셈)과 `near-index-v01`(근접 → `eval_similar` 표지 — Q2-157 과 같은 자리)로 거름(PB-70 꼴 「차단은 생산 도구마다」) ⑤ 영역 표지 `gen.area`(Q2-166 의 영역 이름 — 생성 도구가 적고 pbench 가 셈만).
- **eval 쪽 안건**(eval 다음 판·report): ① 출처별 점수 — 한 비교의 표마다 **사람 저작만 · 생성만 · 혼합** 세 행을 늘 함께(D2-0446 ①), 문항 `item_origin` 의 보고 갈래(§20.4)로 가름 ② 생성만 행은 생성 모델(판)별 하위 행도 ③ 혼합 = 같은 최종 평가 열기 결정에서 연 사람 저작 `final_heldout` + 생성 묶음의 문항 합(가중 없음 — 문항 수 비례), 「주 결과」 지정과 합산 규칙은 분석 계획 고정 때(§18.13 ③ 의 「보조를 주에 합치지 않음」은 `final_aux` 에만) ④ 묶음 bootstrap 의 묶음 = 문항 `group_id`(생성 문항은 생성 묶음 안 성분) ⑤ 보고 단계가 `contam.dev_conflicts` 를 받아 개발 묶음 결과에서 그 문항을 뺀 열을 함께 보임(§19.4 ⑦).
- **derive 쪽 안건**: `docs/tools/derive.md` 대기 안건(115 쟁점 극성 — Q2-165).
- **mix 쪽**: `docs/tools/mix.md` §18(이 회차 문안).

### 20.19 사람이 정할 값(open.md — 추천은 그쪽)

H-a 근접 중복 경계값 → **Q2-164**(실측 표 뒤) · H-b 거대 성분 경보 → **Q2-097**(그대로, 실측 명령이 생김) · 채점형 2과제의 자리와 115 생산자 → **Q2-165** · 생성 갈래 영역·규모·배분 → **Q2-166** · 겹침 적중의 처리(KMMLU↔기출·처리 안 된 학습 쪽 적중) → **Q2-167**. 사람 표본 감사 관련 값(config `holdout.audit_*`·사람 시간 예산의 감사 몫)은 D2-0447 로 P3 에서 쓰지 않음(값 그대로·주석 표시).

### 20.20 구현 메모 — S1(tool-builder pbench, 2026-11-12 — 구현됨, 계약 문안은 고치지 않고 구현 쪽 결정·달라진 곳만 적음)

- **범위(§20.17 S1)**: `final`(봉인 묶음 셋 셋 + id_registry v0.1 + 차단목록 v0.1 + contam + near_index)·`final_gen`(생성 갈래 묶음 + 문항 단위 차단목록)·`[compat]`·`contract_version` 6. **S2 로 남김**: `overlap` 명령·길이 적응 근접 중복(MinHash)·틀 제거·짧은 글 규칙·같은 지문 간선·KMMLU ↔ 기출(`contam.kmmlu_hits`·`kmmlu_hit` = null — 재지 않음, 0 아님)·`near_dup` 값 요구. 그래서 **S1 의 `final` 은 근접 중복 간선 없이** 돌고(measure `pbench.v01_added.near_dup_applied = false`) 봉인 승인은 S2 뒤(§20.17 그대로). `near_dup` 에 값이 있으면 `param_value_not_implemented` — 값을 조용히 무시하지 않음.
- **간선(S1)** = 연구용 v0 묶음 ∪ 평가 목록 묶음 ∪ 줄기+정렬 보기 열쇠 r2(평가 문항끼리·평가 문항 ↔ 학습 쪽 도메인 QA `qa_domain`, 같은 원천 안도 씀). 성분 id = 구성 묶음 id 의 사전순 최소(합쳐지지 않은 v0 묶음의 id 는 그대로 — v0 ⊆ v0.1 에서 묶음 id 만 합친 쪽이 바뀜). 평가 문항과 한 성분이 된 **학습 쪽 기록**은 v0.1 에 단위로 더함(사유 `group_closure`, 정책은 묶음에 문서 단위 `exclude_doc` 가 있으면 그것을 따르고 아니면 `exclude_item` — types `group.closed` 가 한 묶음 정책 하나를 요구하므로). v0 의 서로 다른 정책 두 묶음이 한 평가 성분으로 합쳐지는 경우는 `pbench.v01_added.policy_conflicts` 에 세고 types 검사(`group.closed`)가 거부 — 사람이 볼 사건(실데이터에서 0 이어야 함).
- **외부 입력의 갈래**: `final_heldout_sources` 원천 = 최종 보존, 그 밖에서 **모든 기록의 `metadata.subset` 에서 시행 연도를 읽을 수 있는 원천** = 2022~2025 기출(gate 목록의 재료 — `holdout_dev` 와 같은 함수 `devsuite.components`·`assign_exam`), 연도를 못 읽는 원천 = 대조만(KMMLU-Redux 등 — S1 은 묶음에 싣지 않고 `not_sealed` 로 셈). 한 원천에 둘이 섞이면 `inputs.external_roles` 로 거부. **gate 목록은 다시 구한 sha256 이 고정 기록(`gate_ids_sha256`)과 다르면 시작 전 거부**(`inputs.gate_ids_fixed`); 입력 기출이 표본 산출물이면 전체 목록이 아니므로 대조하지 않음. 전체 실행은 최종 보존 원천의 적격 문항 수가 `exam_split.reserve` 와 같아야 함(`params.exam_split_feasible`).
- **계약 문안과 다른 곳**: ① 승인 없는 전체 실행의 오류 이름은 `full_run_not_approved`(§17.12 ⑩ 「그대로」 — §20.6 표의 `human_input_needed` 가 아님; 기존 `ids` 의 같은 검사와 한 이름) ② `inputs.registry_v01`: `near_index`·`blocklist_human` 은 `registry`(v0.1)와 **같은 final 실행의 형제 산출물**이라 parents 에 v0.1 을 가질 수 없음 → 세 산출물이 적은 `inputs`(registry.json·index.json·blocklist.json)가 같은지로 같은 실행임을 봄 ③ 기출 task 세분 선택 파라미터 `task_by`(기본 null → `external:<원천>`; `holdout.dev_suites.<원천>.task_by` 와 같은 뜻 — §20.5 에 없는 키) ④ 새 검사 이름: precheck `inputs.external_roles`·`params.giant_share_set`, postcheck `pbench.contam_recheck` ⑤ `giant_component_max_share` 경보는 **전체 실행에서만 실패**하고 표본은 셈만(표본의 성분 몫은 전체 분포가 아님) ⑥ 채점형 후보 문항의 `eval_ref` = sha256(문항 id) 앞 12자(평가 목록 밖이라 단위가 따로 없음 — 같은 unit 에서 과제가 둘 나와도 겹치지 않음), 그 `train_hits` = null(표시 겹은 평가 목록 문항만 가리킴) ⑦ `contam.train_hits.citation`·`v01_added.records_with_derived` 는 뜻·재료가 계약에 없어 null(재지 않음) ⑧ `suite_final_heldout`·`suite_final_aux` 의 `eval_ref`·근접 열쇠는 §20.3 ③ 의 「기출 = 줄기 + 정렬 보기」, 그 밖 = 질문(정규화 `norm-1`).
- **tool.toml**: `near_index` 역할(타입 `overlap_index`)은 types.toml 에 타입이 없어(`load_tool` 이 사전에 없다고 거부) **주석으로 두고** 도구 코드는 이미 그 산출물을 냄 — 배선 때 풀 것(아래 보고). `contam` 은 types 의 `contam_report`(자리표시)를 씀. `[[produces]] id_registry·blocklist` 의 parent 는 명령마다 달라 optional 로 넓힘(`ids` 의 산출 바이트·parents 불변).
- **`[compat]` 증거(PB-98)**: 판 6 은 `contract_version` 을 resolved_config 에 적으므로 같은 입력이라도 **registry 의 content_id 는 바뀜**(5 → 6) — 그래서 증거는 content_id 가 아니라 ① 내용 파일 바이트·params 해시 같음 ② resolved_config 가 `contract_version` 한 줄만 다름 ③ spine `_compat_why` 가 옛 판 `ids`·`holdout`·`holdout_dev` 산출을 「끝남(호환)」으로, `final`·`final_gen` 은 호환 아님으로 봄. 그 때문에 옛 시험의 「content_id 같음·판 5」 단정(PB-47·PB-88·PB-91·PB-96 계열)을 같은 근거로 갱신함. 공유 사본(`_frame.py`·`typechecks.py`·`toolspec.py`·`articles.py` — derive 와 같은 소스)은 **고치지 않음**(§20.12 — 새 타입 `contam_report`·`overlap_index` 의 경계 검사는 `finalchecks.py` 에 둠), `norm.py` 도 그대로.
- **v1 에서 가져온 것·버린 것(D2-0054)**: S1 은 v1 의 근접 중복·짧은 글 규칙(§18.11 ① 표)을 쓰지 않는 회차라 **v1 코드를 이번에 읽지 않음** — 그 표의 v1 이식은 S2 몫. 이 회차에서 쓴 v1 유래 동작은 계약이 이미 옮긴 것(줄기+정렬 보기 열쇠 r2·gate 목록 고정·지문 접기 규칙)뿐이고 코드는 v2 의 `qaunits`·`devsuite` 를 그대로 부름.
- **시험**: `tools/pbench/tests/test_pbench_final_s1.py` — PB-98(호환 선언·바이트, 음성 대조 포함)·PB-100(gate 고정·성분 합쳐도 gate 불변·`dev_conflicts`·gate 재배정 음성 대조)·PB-101(v0.1 단조, 음성 대조)·PB-102·PB-103(생성 갈래, 음성 대조)·PB-104(비노출, 음성 대조)·PB-105(차단목록 합치기, 음성 대조)·PB-106(지문 접기)·precheck·표본·재실행.
- **재개·샤드**: `holdout`·`holdout_dev` 와 같이 입력 기록 수천 건·메모리 안의 일이라 중간 산출 샤드를 두지 않음(쓰기는 원자적, 실패하면 `_tmp-*` 만 남음). 학습 쪽 도메인 QA 는 줄기+보기 열쇠만 흘려 읽음(글을 담지 않음).

### 20.21 구현 메모 — S2(tool-builder pbench, 2026-11-13 — 구현됨, 계약 문안은 고치지 않고 구현 쪽 결정·달라진 곳·v1 이식만 적음)

- **범위(§20.17 S2)**: 새 명령 `overlap`(근접 중복 실측 표 — 새 타입 `overlap_profile`)·길이 적응 근접 중복(MinHash·LSH + 정확 Jaccard)·틀 문구 제거(`tmpl-1`)·짧은 글 규칙·`near_index` 의 밴드 열쇠·같은 지문 간선·KMMLU-Redux ↔ 기출(`contam.kmmlu_hits`·`kmmlu_hit`)·`final` 의 `near_dup` 값 받기(없거나 한 칸이라도 null 이면 표본·전체 모두 시작 전 `param_value_missing` — 이름 `params.near_dup_set`)·`final_gen` 의 근접 대조·게이트용 수 하나짜리 measure 둘. `contract_version` 은 6 그대로(§20.11 이 이미 6 — S1 이 올림), `[compat]` 도 그대로(`commands = [ids, holdout, holdout_dev]` — 새 명령 `overlap` 은 목록에 넣지 않음). 파일: `near.py`(규칙·판정·훑기·칸 측정 — `final` 과 `overlap` 이 같은 함수), `mhash.py`(prep `dedup.py` 의 소스 같은 사본 다섯), `overlap.py`(표·postcheck), `final.py`·`finalchecks.py`·`finalpost.py`·`gen.py` 수정. 공유 사본(`_frame.py`·`typechecks.py`·`toolspec.py`·`articles.py`·`norm.py`)은 고치지 않음.
- **규칙 상수(규칙 판 `ovl-1`)**: 조각 = 정규화(`norm-1`)한 글의 글자 5-그램, MinHash = prep 와 같은 한 번 훑기(`oph-rot-1`) 64칸 = 밴드 16 × 행 4(`candidate_prob(0.8) ≈ 0.9998`), 정확 Jaccard 하한 0.5(그 아래는 후보로 적지 않음 — 경계값 `jaccard` 가 0.5 보다 낮으면 그 값까지), 틀 제거 = 원천(후보는 과제)마다 정규화한 질문을 정렬해 **⌈1%⌉(최소 20)개 연속 창이 공유하는 가장 긴 머리·꼬리**(정수 셈 — 부동소수 ⌈0.01·n⌉ 은 100 의 배수 근처에서 한 칸 어긋남), 남는 글이 없으면 그 문항은 떼지 않음. **대조 글**: 보기가 있는 기록(기출·KMMLU·학습 쪽 객관식 QA) = 줄기 + `\x1e` + 정렬한 보기, 그 밖(채점형 후보·보기 없는 QA) = 질문(지시) — 같은 종류끼리만 판정. **L** = 줄기·보기 정규화 글자 수의 합(구분 글자 제외), 짧은 쪽 L 로 판정(`≤ exact_max_chars` 는 대조 글 문자열 완전 일치, `≥ jaccard_from_chars` 는 Jaccard ≥ `jaccard`, 사이는 문턱 `1 − (1 − jaccard)·(L − e)/(f − e)`). 격자 `ovl-grid-1` = 완전 일치 끝 0~60 × 0.8 시작 30~120 (10자 간격, 시작 > 끝인 칸만), Jaccard 0.8 고정.
- **계약 문안과 다른 곳**: ① `near_dup` 안의 칸을 null 로 둘 수 있게(`NearDup` 칸이 nullable + `missing()`) — §20.5 의 「값이 하나라도 null 이면 `param_value_missing`」를 글자 그대로 구현하려면 config 가 칸 단위 null 을 줄 수 있어야 해서. config 값은 이 회차가 바꾸지 않음(`holdout.near_dup: null`). ② **같은 지문 간선**은 새 입력 역할 없이 **평가 문항 기록의 parent 지문 문서**(`ids study` 가 읽는 길 — `inp.manifest.parents[role=text]` → `metadata.triage.dup_group`, 제외 표시 문서·미해결 `doc_ref` 는 뺌)로, 평가 문항 쪽만 읽음. 학습 쪽 도메인 QA 의 지문 간선은 v0(study 가 §17.12 ③ 을 이미 적용)에 들어 있고, 평가 지문 ↔ 학습 지문의 `dup_group` 은 산출물 안에서만 달려(알려진 한계 D2-0313) 생길 수 없어 다시 읽지 않음 — 그래서 `overlap` 에도 `context` 입력을 더하지 않았고 측정 `pbench.groups.context_hash_edges` 는 `context_hash` 키가 있을 때 합친 횟수, 없으면 null. ③ `overlap` 의 짧은 글 재료(`pbench.overlap_skipped_by_reason`)는 값(`short_min_words`·`answer_token_vocab`)이 사람 몫이라 **어절 수 분포**(`fewer_than_words{k: 원천별 수}`)와 `no_text` 만, 답 토큰 어휘 대조 칸은 null(재지 않음). ④ `near_index` 의 틀 조각은 글이 아니라 **(글자 수, sha256)** 만 `index.json.rules.tmpl.affixes` 에 — `final_gen` 이 같은 조각을 자기 글에서 떼 볼 수 있게(조각 글은 어디에도 없음). ⑤ `final_gen` 근접: 색인에는 글이 없어 정확 Jaccard 를 낼 수 없으므로 **같은 틀을 뗀 글의 완전 일치 열쇠 + 밴드 열쇠가 `GEN_MIN_BAND_HITS`(3)개 이상 겹치고 길이 비 ≥ `GEN_LEN_RATIO`(0.5)** 로 갈음(근사 — 겹침 3/16 ≈ Jaccard 0.65~0.8 부근에서 정밀도보다 재현율 쪽). 생성 문항끼리의 묶음은 틀 제거 없이 정확 Jaccard 로(`near.scan`). ⑥ `contam.json.kmmlu_hits` 줄 = `{kmmlu, exam, exam_suite ∈ 봉인 묶음 이름 | not_sealed, match ∈ exact | near}`(양쪽 `eval_ref`), 문항 줄 `kmmlu_hit` 는 기출(외부 문항) 줄만 불리언, 대조만 하는 원천(시행 연도를 못 읽는 원천)이 입력에 없으면 `kmmlu_hits`·`kmmlu_hit` 모두 null. 이 명령은 어느 쪽에서도 빼지 않음(Q2-167 ①). ⑦ 간선에 **KMMLU 문항도 포함**(평가 문항끼리 — 같은 성분이면 기출 성분이 KMMLU 문항을 품고, 근접한 학습 쪽 기록은 v0.1 에 더해짐). ⑧ `overlap` 칸의 `max_component_share` 는 **적격 외부 문항 전부**(과제 = `external:<원천>`)와 채점형 후보 기준이고, `final` 의 `pbench.giant_component` 는 **봉인 묶음 문항** 기준이라 값이 다를 수 있음 — 같은 경계값에서 `merged_items`·`components`·`max_component_share`(전자 기준)·`domain_records`·`by_pair` 는 `final` 의 `pbench.final.near_dup` 과 같은 함수로 재서 같음(PB-107).
- **산출·선언**: `overlap` 의 산출 역할 `profile`(`overlap_profile`, `profile.json` 하나) — 길이 구간 × 유사도 띠별 쌍 수(`{tmpl, no_tmpl}` 나란히)·격자 칸마다 `{tmpl, no_tmpl}` 각각의 측정·뗀 틀 조각 수·길이·짧은 글 재료. 새 measure: `pbench.overlap.pairs`·`pbench.overlap.grid`·`pbench.overlap.template_affixes`·`pbench.overlap_skipped_by_reason`(overlap) · `pbench.final.near_dup`(final — 규칙·값·받아들인 간선 수·길이 구간별 쌍 수·칸 측정·틀 조각·사유별 건너뜀) · **게이트용 수 하나** `pbench.final.giant_max_share`(= `giant_component.max_share`)·`pbench.final.unhandled_train_hit_items`. 후자의 뜻: 봉인 묶음(`final_heldout`·`final_aux`)의 외부 문항 가운데 prep cross 표시 겹에 **문제(`item`) 또는 문제+정답(`item_answer`)** 이 학습 쪽에 있다고 표시된 문항 수(지문(`passage`)·원천 인용은 세지 않음 — D2-0446 ②). **표시가 있었던 문항 수이지, mix 가 그 표시대로 뺀 뒤 남은 수가 아님**(그것은 mix 쪽 검사 몫) — 게이트 이름(`unhandled_train_hits`)보다 보수적인 어림. 게이트 둘은 `recipes/police/gates.toml` 에서 `pending_tool` → `active`(여전히 advisory — 봉인 승인은 사람 `pmodel decide`). 새 postcheck·precheck 이름: `params.near_dup_set`(precheck)·`pbench.contam_recheck` 가 KMMLU 적중·near_index 밴드까지 재셈·`profile.fields`·`profile.no_text`(types).
- **S1 의 선언 결함 하나를 같이 고침**: `contam`·`near_index` 산출의 `[[produces]]` parents 가 `external`·`context`·`candidates` 를 `carries_rights = true` 로 두었는데 산출은 해시·id 만이라 권리를 `allow`(모두)로 씀 — spine 승인(promote)의 「산출 권리 ≤ 권리를 나르는 parent 의 최솟값」 검사에 걸려 **사람이 `pmodel decide` 로 승인하려 할 때 거부될 모양**이었음(`registry.promotion_problems` → `rights.ceiling_problems`). 두 산출과 새 `profile` 의 parents 는 모두 `carries_rights = false`(`id_registry` 와 같은 꼴)로 바꿈. 산출 바이트·content_id 는 같음(선언만).
- **postcheck 독립 재셈(PB-69) 범위**: `finalchecks.indep_near`·`indep_passage`·`indep_groups` 가 근접 간선·같은 지문·묶음을 `near.py` 의 판정 함수(`accepts`·`scan`·`Index`·`fit_affixes`)를 부르지 않고 따로 구현한다(틀 제거·짧은 글 규칙·문턱 식·BFS 성분을 다른 코드로). **공유하는 것**: MinHash 원시 함수(`mhash` — prep 정본의 소스 사본이라 PB-72 가 따로 대조)와 상수(조각 크기·밴드·틀 규칙 수치). LSH 후보 생성 자체(재현율)는 재셈이 같은 알고리즘이라 독립이 아님 — 낮은 Jaccard 띠에서 후보를 놓치는 것은 두 쪽이 같이 놓침(실측 표의 낮은 띠는 일부만이라는 표기와 같은 한계).
- **개발 쪽 차단목록 의존 해소(`blocklist_other`)**: `holdout_v01` 이 받던 `blocklist-tune-v0`·`blocklist-general-v0` 는 2026-11-11 에 **거부됨**(`recipes/police/ledger/decisions.jsonl` — 「holdout_dev 의 blocklist 는 쓰지 않음 — 차단목록 정본은 v0.1」, 거부는 되살릴 수 없음)이라 `holdout_v01` 이 영원히 「막힘」이었다. S1 의 `final` 은 gate 문항(`final_aux` 묶음)·2026 문항·채점형 문항의 파생 줄은 **직접** 짓지만, 2022~2025 기출 중 gate 가 아닌 개발 쪽(tune·풀)과 대조만 하는 원천(KMMLU-Redux)의 줄은 그 두 입력으로만 받았다 → 입력을 그냥 빼면 그 줄이 v0.1 에서 빠졌을 것. 그래서 **입력을 빼고 `final` 이 같은 일을 직접 한다**: 파생 층 = 봉인·채점형 묶음 문항 ∪ **적격 외부 문항 전부**(`H.external_item` 통과 — tune·풀·KMMLU-Redux·지문 때문에 싣지 못한 봉인 문항 포함, **접기 전 원문 질문**으로) ∪ `blocklist_other` 의 파생 줄. 이는 계약 §20.3 ⑦(「이 run 의 세 묶음 문항 ∪ `blocklist_other`」)의 확장(안전 쪽 — 더 많이 막음)이고, 개발 묶음 run 의 차단목록이 「쓰지 않음」이던 §19.5·§19.10 과 맞다. `blocklist_other` 는 연구용 `blocklist-study-v0` 하나만 받음(레시피 한 줄). **차이**: 거부된 두 차단목록의 파생 줄 가운데 지문 문항은 **접은 글**(`{지문}\n\n{질문}`)로 짓던 줄이었는데 v0.1 은 원문 질문(§19.10 끝 항목)이라 접은 글 열쇠는 실리지 않음(학습 글이 지문+질문을 한 줄로 이은 형태일 때만 닿는 열쇠). 증거: `test_pbench_final_s2.py::test_blocklist_v01_contains_every_dev_and_gate_item_without_other_dev_blocklists`(두 `holdout_dev` 차단목록을 실제로 만들어 v0.1 이 `blocklist_other` 없이도 모든 줄을 품음 + 봉인 문항 줄 전부) · 음성 대조 `test_neg_blocklist_without_the_external_layer_is_caught`. 새 measure 칸 `pbench.blocklist.from_external_not_in_suite`.
- **v1 에서 가져온 것·버린 것(D2-0054 — 읽은 곳 ㉡ 2026-11-13 `dsm/pipeline/dsm_core/blocklist.py`·`dsm/pipeline/stages/s04_evalset/run.py:143-145·1713-1782·1868-1879`)**:

  | v1 | 가져온 것(동작 → v2 자리) | 버린 것·이유 |
  |---|---|---|
  | `is_answer_token_only`(`run.py:1760-`) | **토큰에서 숫자를 뺀 뒤 어휘와 대조**하고, 숫자만으로 된 토큰(빼면 빈 글)은 「내용 있음」으로 보는 문면 그대로의 해석 → `near.skip_reason` 의 `answer_token_only`(`甲 1개 乙 2개` 꼴을 잡음). v1 머리 실측: 어절 수만으로는 안 갈리고(3~4어절 28건 중 22건이 O/X·갑을 개수 꼴) 어휘가 필요 | v1 은 정규화(`norm_tokens` — 문장부호를 공백으로) **뒤** 토큰으로 대조 — v2 는 계약대로 **정규화 전** 어절로(`※`·`○` 같은 기호가 정규화에서 지워지는 것을 어휘로 잡으려고, 시험 PB-68 음성 대조). 어휘 값은 코드에 두지 않고 config(사람 값) |
  | `short_entry`(`run.py:1744-`) | 사유 갈래(`empty`·`below_min`·`answer_token`)와 **버린 것은 전부 사유별로 센다**는 규칙 → `near.SKIP_REASONS`·`pbench.final.near_dup.skipped_by_reason`·`overlap_skipped_by_reason` | v1 은 n 어절 미만(`not_short` 아래)일 때만 짧은 글 규칙을 적용하고 등재 항목은 `w<어절>:<해시>` — v2 는 길이 적응 판정이 짧은 글의 대조를 맡으므로 어절 수 하한·어휘만 건너뜀 규칙으로 쓰고 항목 형식은 쓰지 않음 |
  | `blocklist.py:20-79`(`norm_tokens`·`shingles`·`hash16`·`short_text_entry`) | 「쓰는 쪽과 읽는 쪽이 같은 규칙 파일을 쓴다」는 머리말의 교훈 → `final`·`overlap`·`final_gen` 이 모두 `near.py` 한 곳 + 색인에 규칙 판·틀 조각 해시를 적음 | 어절 n-gram 슁글 해시(blake2b-64)·`w<어절수>:<해시>` 항목·`statute_shingles` 조문 슁글 빼기(원천 문서는 파생 층으로 막지 않음 — D2-0125)·전역 캐시 `_STATUTE_CACHE`(v2 는 인스턴스·함수 인자) — v2 는 글자 5-그램 Jaccard 와 정규화 글 해시를 씀 |
  | `run.py:1868-1879`(기출을 표면형 넷으로 등재) | 보기 정렬 표면형(`보기 순서만 섞은 기출 쌍` — 계약 §18.11 ③ 3-3 의 「보기 정렬」)만 → `near.compose`(보기를 정렬해 잇는 대조 글, PB-67) | 원순서·보기 단독·발문 단독 표면형 — 줄기 + 정렬 보기 하나로 충분하고 보기 단독·발문 단독은 짧은 글 오탐 길(계약 3-3 「짧은 글 규칙을 거쳐서만」)이라 이번 회차에 만들지 않음 |
  | `stem_key`(`run.py:143-145` NFC + 공백 제거 완전 일치) | 해마다 되풀이되는 발문을 **완전 일치로 한 묶음**으로 → 길이 적응 판정의 `L ≤ exact_max_chars` 쪽(정규화 글 완전 일치)과 `ids` 의 r2 열쇠(이미 있음) | v1 의 정규화(NFC + 공백만)는 쓰지 않음 — `norm-1`(NFC·casefold·공백·문장부호 제거) 하나. 표본에서 두 정규화의 묶음 수 차이는 실데이터 점검 몫(이 회차는 합성만) |

  경계값(`exact_max_chars`·`jaccard_from_chars`·`short_min_words`·어휘)은 v1 에 측정된 값이 없어(v1 의 13 은 끝까지 측정 미정 — 계약 §18.11 ① 교훈 4) 레시피 기본값 후보를 만들지 않고 사람 값(Q2-164)으로 남김.
- **시험**: `tools/pbench/tests/test_pbench_final_s2.py`(PB-67·68·72·73·99·107 + 틀 제거·KMMLU·같은 지문·개발 쪽 차단목록·`overlap` 표·`final_gen` 근접·선언, 음성 대조 `neg_*` 포함) + S1 시험 파일의 `near_dup` 값·새 판정(`NEAR_EXACT_ONLY`)·`V6_NEW_MEASURES`(7칸 추가). 합성 입력만 — 2026·2022~2025 기출 글은 어떤 시험·로그·보고에도 없음.
- **재개·샤드**: `final` 과 같이 입력 기록 수천~수십만 건·메모리 안의 일이라 중간 산출 샤드를 두지 않음(쓰기는 원자적, 실패하면 `_tmp-*` 만 남음). 학습 쪽 도메인 QA 는 글을 담지 않고 흘려 읽음(틀 구하기 + 훑기 + r2 열쇠 = 세 번 읽음 — 실측 전이라 시간은 모름: 기록당 조각 해시·MinHash 수십~수백 마이크로초 어림은 ㉠ 합성 입력에서 본 감, 실데이터 표본 실행의 `extrapolated_full` 을 직접 확인).
- **실행 순서(실데이터 — 승인·사람 값 자리는 사람)**: `pmodel run holdout_overlap --limit <holdout.study_sample_limit>` → `pmodel run holdout_overlap` → `pmodel show holdout_overlap`(표) → 사람이 `holdout.near_dup`·`holdout.giant_component_max_share` → `pmodel run holdout_v01 --run final --limit <N>` → 승인 값 → `pmodel run holdout_v01 --run final`(전체) — 나머지는 §20.17 표 그대로.
- **실데이터 표본 사고 고침(2026-11-13, `pmodel run holdout_v01 --run final --limit 300` — postcheck `group.closed` 「항목 단위 묶음에 단위가 2개」)**:
  - **원인**: 채점형 후보(`law-bench-candidates-study` 의 `article_number` 등)의 그래프 노드는 그 후보의 연구용 v0 묶음 `v0|group:<법령키>#제N조`(항목 단위 하나뿐인 묶음)다. S2 의 근접 중복 간선(§20.3 ③·④ — 후보 ↔ 후보, 후보 ↔ 학습 쪽 기록)이 서로 다른 두 법령의 같은 꼴 조문 후보(예: 정의 조항이 거의 같은 두 법의 제2조) 사이에 받아들여지면 두 항목 묶음이 한 성분이 되어 항목 단위 둘이 한 묶음이 됐다(실표본 넷: `…#제7조의3`·`…#제79조`·`…#제18조`·`…#제2조`). 합성 재현: 후보 둘의 질문을 같은 글로 두면 같은 실패가 남(`test_pbench_final_item_near.py`).
  - **계약 근거**: §3.3 「항목 단위는 자기 하나가 묶음이고 문서 묶음으로 번지지 않음(D2-0125)」· §20.3 ④ 「그 기록이 가리키는 지문 문서는 문서 단위로 번지지 않음 — §3.3 「항목은 문서 묶음으로 번지지 않음」과 같은 이유」· types `group.closed`(항목 단위 묶음은 단위 하나, 항목과 문서·기록 단위가 한 묶음에 섞이지 않음). 즉 **검사가 맞고 생산자가 어긋난 것** — 검사·types 는 고치지 않음. 같은 조문 후보끼리 문서 단위 묶음(`exclude_doc`)으로 올리는 길은 항목 보존이 법령 원문 전체를 보존 쪽으로 끌고 가는 D2-0125 위반이라 택하지 않음.
  - **고침(생산자)**: 근접 간선이 **항목 단위만으로 된 v0 묶음**(`final.item_only_nodes`)에 닿으면 받아들인 간선으로는 세되 **묶음을 합치지 않음** — 후보 ↔ 후보, 후보 ↔ 학습 쪽 기록(v0 안 기록이면 문서 묶음으로 번지는 길도 같이 막힘) 모두. 문서·기록 묶음끼리의 합치기(근접 쌍, 평가 문항 ↔ 학습 쪽 기록, 같은 지문 등)는 그대로. 적용 자리 셋이 같은 규칙: `final.build_graph`(산출)·`near.cell_metrics`(`final` 의 `pbench.final.near_dup` 와 `overlap` 격자 — PB-107 의 같은 함수)·`finalchecks.indep_groups`(postcheck 의 독립 재셈 — 따로 구현). 새 칸: `pbench.final.near_dup.accepted_edges.item_edges_not_merged`·`pbench.groups.edges.near_dup_item_edges_not_merged`(받아들였지만 합치지 않은 간선 수 — 조용히 없애지 않음). `domain_records`(근접해서 v0.1 에 더해진 학습 쪽 기록)는 합쳐진 것만 셈. `ids`·`holdout`·`holdout_dev` 의 산출 바이트는 불변(근접 단계가 없음), `final` 도 항목 간선이 없던 입력이면 registry·묶음·차단목록은 같고 measure 에 새 칸 둘(0)만 더해짐.
  - **남는 점(계약 질문 후보 — 고르지 않음)**: 서로 근접한 채점형 후보 둘이 같은 `suite_scored` 에 함께 담길 수 있다(묶음 bootstrap 이 둘을 독립으로 봄). a) 그대로 두고 보고만(추천 — 실데이터에서 `item_edges_not_merged` 와 한 묶음에 담긴 쌍 수를 먼저 보고, 많으면) b) 채점형 갈래에서 근접 쌍 중 하나를 싣지 않고 셈(`pbench.final.scored_near_dropped`) c) 후보 쪽 근접을 묶음이 아니라 묶음 해시 순 선택 때 같은 성분으로 따로 셈(registry·`suite.group_matches_registry` 와 분리된 선택용 성분). 계약 문안(§20.3 ④) 수정은 contract-designer 몫.
