# casegen — 판례 사안 적용 학습 자료 생성 도구 계약 (판 1 문안 2026-11-19 · 보완·보완 2 2026-11-20 · 구현 CG1·CG2 · 배선 CG3 2026-11-21 — §18~§20)

> 근거: 장부 D2-0554 ①(합성 수사기록 → 「판례 사안 적용」 갈래, 학습용 = pmodel 새 생성 도구(가칭 casegen) — 학습 몫 형사 판결 2,475 에서 뼈대, Qwen 서류·질문, 결정적 검사, gpt-oss 판정, 파일럿 20 → 감사 → 본 생산; 대량 전 규칙 넷)·③(실존 인물 차단 목록은 이 갈래만)·D2-0553(시범 감사 — 틀린 지식 0, 공통 약점 넷)·D2-0551 ②·D2-0547(평가 갈래의 짝 학습 데이터)·D2-0546. 조사 `docs/research/2026-11-19_casesynth-v2-trial.md`(이하 「시범 조사」), 시범 검사기 `work/casesynth-trial/check.py`(git 밖 — 읽기만, 이 계약이 검사 항목을 옮김). 생성 엔진 `docs/design/generation-engine.md`(이하 「엔진」)·생성 공통 `docs/design/generation-common.md` — 꼴은 기존 생성 도구 sftgen(`docs/tools/sftgen.md`)을 따른다. 평가 쪽 짝(에이전트 저작 ④ 판례 사안 적용 평가)은 `docs/design/geneval-production.md`.
>
> **보완(2026-11-20)**: 감사 `docs/reviews/2026-11-20_geneval-contract-audit.md`(GA3·GA13~GA16·GA18·GA23)와 사람 결정 **D2-0555**(Q2-190·191 닫힘 — 기준값 넷·차단 목록 출처)·**D2-0556**(멈출 기준 5)을 반영 — 바뀐 자리에 〔보완 — GA<n>〕, 끝 §16 고침 목록.
>
> **보완 2(2026-11-20)**: 재감사 `docs/reviews/2026-11-20_geneval-contract-reaudit.md`(GA35·GA39·GA47)와 사람 결정 **D2-0557 ②**(casegen 학습 레코드는 경찰 몫 — 기존 `sft.mix.police_share_targets` 는 그대로 두고 mix·casegen 만 읽는 덧붙임 키, Q2-193 닫힘)를 반영 — 바뀐 자리에 〔보완 2 — GA<n>〕, 끝 §17 고침 목록.
>
> 이 문서는 **계약 문안**이다. tool.toml·`[parameters]`·코드·묶음(`pack/`)·types.toml·레시피·config 실키는 구현·배선 회차가 한 커밋씩 넣는다(§14). 수치: ㉠ = 이 회차가 셈 · ㉡ = 조사·계약 원문에서 읽음(구현 회차 measure 가 정본).

---

## 0. 한 줄 요약

학습 몫 형사 판결(보존 목록 밖 — 「범죄사실」·「법령의 적용」이 있는 것 2,475 ㉡, 그중 범죄사실 250자 이상 1,800 ㉡)마다 **결정적 뼈대**(죄명·조문·죄수·소추조건·무죄 부분 + 죄명 표 대조 + 도구가 먼저 정한 가상 이름·지명·날짜 이동)를 짓고, **Qwen3.5-122B 가 짧은 사건기록(서류 3~5)과 질문 3~5 를 쓰고**(근거는 문장 번호로만 받고 인용 글은 도구가 자름), **결정적 검사**(시범 검사기 K0~K7 이식 + D2-0554 ① 규칙 넷 + 현행 법령 시점 + 실존 인물 차단) → **gpt-oss 판정** → 지시학습 레코드(근거 인용 풀이 + 답 줄)와, 단답·집합형만 골라 강화학습 과제로 바꾼다.

---

## 1. 새 도구로 둔다 — sftgen 새 꼴과 비교(설계 범위 안의 결정 · D2-0554 ① 이 「새 생성 도구」로 적음)

| 축 | (가) sftgen 에 꼴 하나 더함 | **(나) 새 도구 `tools/casegen`** + 묶음 `sft-case` |
|---|---|---|
| 앞 결정 | **D2-0487 ① 「판례 제외」와 충돌** — 예외 결정이 따로 필요 | 충돌 없음 — D2-0554 ① 이 새 도구로 정함 |
| 낡음 | sftgen 의 `src`·`pack` 을 고치면 실행 열쇠(소스 지문)가 바뀌어 **지금 도는 대량 단계(`sftgen_bulk_core_*`)와 승인 산출이 「낡음」**(뒤 단계가 앞 단계를 낡게 하지 않는다 — sftgen.md §2.3 과 같은 원리) | 없음 |
| 입력 단위 | 정제 조각(`source_chunks`) — 조각 경계가 판결의 「범죄사실」·「법령의 적용」 절을 자름 | 판결 **문서** 단위(정제 문서에서 절을 찾음 — eval `heldsuite` 판례 과제와 같은 읽기) |
| 출력 꼴 | 질문 한 턴 + 근거 인용 응답 한 턴, 근거 = 조각 하나 | 사건기록(서류 묶음) + 질문 여럿, 근거 = 판결·현행 법령·기록 **세 원천**, 가상화 표 |
| 검사 | 조각 대조·사실 검사 | 위 + 사건 정합(죄명–피해·체포 요건)·실존 인물·법 시점·바꾼 사실 |
| 하지 않는 일과의 관계 | sftgen §2.2 「판례·논문 사건 사실을 묻지 않는다」를 뒤집음 | — |
| 비용 | 꼴 하나(코드 적음) | 새 도구 폴더(엔진 §E4.6 의 14 파일 — 엔진 사본·`_frame` 등은 동기화 명령으로) |

**추천 (나)** — 이유 한 줄: (가) 는 사람 결정 D2-0487 ① 의 예외와 지금 도는 대량 생성의 「낡음」 둘을 함께 부르고, 입력 단위·출력 꼴·검사가 sftgen 과 거의 겹치지 않는다. 엔진 원칙 「생성기마다 도구 폴더 하나 · 도구 하나 = 묶음 하나」(엔진 §E0·§E4.1)와도 맞다. 봉인 단계 도구·`qagen`·`sftgen`·`rephrase` 의 코드·사본은 고치지 않는다.

---

## 2. 하는 일 · 하지 않는 일

- **하는 일**: 학습 몫 형사 판결 → 짧은 사건기록 + 법 적용 질문(꼴 목록 — 시범 19꼴 ㉡ 시범 조사 §3.3) → 지시학습 레코드(`generate`) · 단답·집합형 질문 → 강화학습 과제(`rl`) · 감사 시트(`sheet`).
- **하지 않는 일**: 평가 문항을 만들지 않는다(평가용 ④ 는 에이전트 저작 — geneval-production.md). 보존 목록 판결·판결 묶음을 쓰지 않는다. 긴 수사기록(서류 6 이상)을 만들지 않는다(시범 조사 §5 「긴 기록 읽기는 이 갈래로 재지 않음」). 판결이 인정하지 않은(무죄) 사실을 쓰지 않는다. 앞 단계 산출의 상태를 바꾸지 않는다(D2-0048). 섞기·몫 집행은 mix.

---

## 3. 명령 · 입출력

| 명령 | 소비(역할: 타입) | 산출(역할: 타입) | 네트워크 |
|---|---|---|---|
| `generate` | `prec`: clean_text_jsonl(판례 정제 — 권리 전달, action `train`, 필수) · `statute`: clean_text_jsonl(법령 정제 — 현행 조문·법정형 확인, 권리 전달, 필수) · `registry`: id_registry(필수 — 보존 목록 v0.1 `id-registry-v01`) · `blocklist`: blocklist(필수 — `blocklist-v01`) · `near_index`: overlap_index(필수 — `near-index-v01`) · `reuse`: generation_units(선택 — 같은 도구·같은 모델) | `items`: **case_sft_jsonl**(새 — §8.1) · `units`: generation_units | 있음(우리 끝점) |
| `sheet` | `records`: case_sft_jsonl · `ledger`: generation_units · `prec`·`statute`(같은 역할) | `sheet`: audit_sheet(기존 타입) | 없음 |
| `rl` | `records`: case_sft_jsonl(여럿 — 판정 통과분) · `verifier`: verifier(검증기 묶음) | `tasks`: rl_tasks(기존 타입) | 없음 |
| `sheet --frame offense_table` | `statute` | `sheet`: audit_sheet — 죄명 표 행마다 근거 조 글(§4.3) | 없음 |

- 역할 이름: 산출 역할(`items`·`units`·`sheet`·`tasks`)과 소비 역할(`records`·`ledger`·`prec`·`statute`·…)을 겹치지 않게 둔다(spine 은 부모를 산출 역할부터 찾음 — sftgen §3.1 과 같은 규칙).
- `sheet` 틀: `first_look`(첫 보기 — 채택·탈락 전부와 탈락 이유) · `new`(판정 통과분 새 표본 + C1 탈락 층 — 멈출 기준 ①, sftgen §3.1 과 같은 크기 키) · `calibration` · `offense_table`.
- 〔CG3 — 계약 질문 L〕 **명령마다 필수가 다른 소비 역할은 tool.toml 에서 `required = false` 로 두고 시작 전 검사가 명령별로 집행한다**(설계 범위 안의 결정 — 지금 구현 그대로): `prec`(generate 필수 · sheet 는 `first_look` 틀만) · `records`(rl 필수 · sheet 는 `first_look` 틀만, 하나) · `ledger`(sheet `first_look` 틀만). 집행 = precheck `params.schema`(명령별 필수 칸 — `checks.validate` 의 `need`)·`inputs.same_run`. 까닭: tool.toml `[[consumes]]` 의 `required` 는 명령·틀을 가리지 않는 한 값이라 「generate 에선 필수·sheet 에선 선택」을 적을 칸이 없음 — spine 쪽 공백(명령별 필수 표지)으로 보고만 하고(엔진 §E9.9·spine 요구 후보), 이 도구는 고치지 않음.

---

## 4. 자리와 뼈대(결정적 — 모델 없음)

### 4.1 자리 고르기 `cg.units`(엔진 `prepare` 훅)

판결 문서 하나 = 자리 하나. 생성 전 제외(`skipped{…}` — measure 로 셈):

| 사유 | 판정(원천 칸·절 — 제목·본문 휴리스틱 아님) |
|---|---|
| `not_criminal` | 판례 원천의 사건 종류 칸 `metadata.src.사건종류명` = 「형사」(시범 `scan.py` 가 쓴 칸 ㉡ — 원천이 적어 둔 칸이 판정자, 제목·본문 휴리스틱 아님. 조인 칸 `사건종류코드` 와 어긋나는 문서 수는 구현 회차 measure) |
| `held_out` | 보존 목록 v0.1 의 판례 문서 단위(문서째 — `item_key` 가 null 인 단위는 정책과 무관하게 문서째) 또는 그 판결 묶음(`group_closure`) |
| `facts_missing` · `facts_short` | `범죄사실` 절 없음 · 250자 미만(설정 `casegen.min_facts_chars` — 시범 조사 §4.4 ④ 의 후보 규칙) |
| `facts_by_reference` | 범죄사실 절이 「원심판결 기재와 같으므로 이를 인용한다」류만(항소심 — 시범 조사 §4.4 ④) |
| `application_missing` | `법령의 적용` 절 없음 |
| `old_law_only` | 적용 조문이 모두 「구 ○○법(… 개정되기 전의 것)」 꼴(§5.4) |
| `offense_unknown` · `offense_not_adopted` | 판결 죄명이 죄명 표(§4.3)에 없음 · 표에 있으나 두 에이전트 판정에서 채택되지 않음 |

### 4.2 뼈대 `cg.skeleton`(엔진 `span` 자리 — 정답 재료를 코드가 고정)

- 판결에서 뽑음: 죄명 목록 · 적용 조문 목록(`article-1` 열쇠 — trainset 함수의 기계 사본) · 죄수(상상적·실체적 경합 표지) · 소추조건 표지(반의사불벌·친고) · 무죄·공소기각 부분(쓰지 않을 사실) · 범죄사실 안 날짜·금액(값 집합).
- 죄명 표 대조로 붙임: 피해자 종류(개인·법인·국가·없음)·재산범죄 여부·법정형 장기(현행 조문 본문에서 다시 확인한 구절)·결론 민감 칸(§5.3).
- **가상화를 도구가 먼저 정함**(모델은 고르지 않음): 인물 = 정제 가상 이름 표(`recipes/police/clean_tables/surrogate_names.tsv`)의 성·이름 조합을 sha256(`cg:<seed>:<doc_id>:<역할>`) 순으로 고르되 **실존 인물 차단 목록**(설정 `synth.case_application.name_blocklist` — D2-0554 ③, 출처 D2-0555 ①: 역대 국회의원 공공데이터 + 위키데이터(CC0) 한국 유명 인물 — 지명표와 맞대 지명 제외·3 글자 이름만, 받은 파일 sha256 고정)·원천 판결에 나오는 이름·같은 사건 안 겹침을 건넘. 원천의 「공소외 1」·「피고인 2」는 역할 표지로 읽음. 장소 = 가상 지명 표(`surrogate_regions.tsv`)에서 원천과 다른 시·군·구 + 업종 일반명(도로명·번지 없음), 기관은 없는 이름. 날짜 = 사건 안 간격을 지키는 **해 단위 이동**(결과가 2023~2025 안 — 시범 조사 §3.2).
- 꼴 배정 `cg.assign`: 꼴 목록(`cg-forms-1` — §6.2)에서 사건마다 서로 다른 꼴 3~5(설정 `casegen.questions_per_case`), 「기록 한 줄 찾기」 꼴 ≤ 1, **기록이 있어야 풀리는 꼴 ≥ 올림(그 사건 문항 수 × 2/3)**(설정 `synth.case_application.record_evidence_min = {min: 2, of: 3}` — D2-0554 ①·D2-0555 ① 「3 중 2」; 〔보완 — GA15〕 절대 수 2 로 두면 5문항 사건에서 40% 가 되어 결정의 「비율」과 어긋남 → 3문항 2 · 4문항 3 · 5문항 4), 뼈대에 재료가 없는 꼴은 배정하지 않음(예: 소추조건 표지 없음 → 소추조건 꼴 없음, 구법·개정 뒤 조문 → 법정형 꼴 없음 §5.4). 순환·sha256 순위로 결정적.

### 4.3 죄명 표 `offense-1`(계약 상수 + 두 에이전트 판정 — trainset 규칙표 선례 D2-0520 ①·D2-0524)

- 도구 안 데이터 모듈(`src/pmodel_casegen/offense_table.py` — 엔진 사본 규칙상 `.py` 만 지문에 듦). 행 = `{offense, victims[], property, max_years|null, law_doc, article, phrase, sensitive_slots[]}`(시범 `check.py` 의 15 행 ㉡ 을 출발점으로, 구현 회차가 2,475 판결의 죄명 빈도를 세어 상위부터 넓힘 — 덮는 몫을 measure `casegen.offense_coverage` 로).
- `sheet --frame offense_table` → 두 에이전트가 현행 조문 원문과 행마다 대조(D2-0520 ①) → 판정 파일 `recipes/police/reviews/casegen/offense_table-<시트 12>.jsonl`(trainset 판정 파일 꼴 — 열쇠 일곱) → 설정 `casegen.offense_table_review{filled_path, filled_sha256, judges}`. 두 판정자 모두 「맞음」인 행만 채택(틀림 허용 0 — 규칙표 선례). 판정 파일이 없으면 `generate` 는 `review_mismatch` 없이 **전부 `offense_not_adopted`** 로 셈하고 멈추지 않는다(표본 실행이 시트를 지을 수 있게 — trainset 관문과 같은 꼴).
- `phrase` 는 현행 조문 본문에 글자 그대로 있어야 함(시작 전 검사 `inputs.offense_phrases_present` — 법정형이 바뀌면 시작 전에 멈춤, 시범 K3).

---

## 5. 결정적 검사 — 시범 검사기 이식 + D2-0554 ① 규칙 넷(전부 탈락 검사)

검사 모듈 정본 = 이 도구 `src/pmodel_casegen/casecheck.py`(순수 함수). eval `gensheet` ④ 가 **기계 사본**을 받고 바이트 같음을 시험으로 고정한다(eval 이 trainset 함수를 사본으로 받는 선례). 같은 함수를 학습 생성과 평가 저작 검사가 함께 쓰므로 두 쪽 기준이 갈리지 않는다. 〔보완 — GA18〕 **사본의 경계**: `casecheck.py` 의 함수는 **좌표 꼴 입력**(`CaseView` = 서류 `{name, text}` 목록 · 근거 `{source(judgment|law|record), doc_id, start, end, quote}` · 뼈대 표지 · 바꾼 사실 목록)만 받는다. 이 도구는 모델이 낸 문장 번호를 좌표로 바꾼 **뒤**(`record` 쪽 플러그인 — 사본 밖) 부르고, eval 은 저작 줄에서 `CaseView` 를 짓는 자기 어댑터를 둔다. K3 가 읽는 죄명 표 데이터 모듈 `offense_table.py` 도 같은 사본 묶음에 들고, 채택 행은 두 도구 모두 같은 설정 잎 `casegen.offense_table_review` 의 판정 파일로 정한다.

### 5.1 사건 층(`render` 단계 뒤 — 서류를 본 뒤)

| 검사 id | 판정 | 시범 항목 |
|---|---|---|
| `cg.k0_shape` | 서류 3~5 · 서류마다 이름·본문 · 「적용법조」·「죄명:」 칸 없음 | K0 · K3 끝 |
| `cg.k1_names` | 기록 속 사람 이름 ⊆ 뼈대가 정한 가상 이름(+ 역할명) · 실존 인물 차단 목록 이름 0 · 원천 판결에 나오는 이름 0 · 판사·검사·변호인 이름 0 | K1 |
| `cg.k2_source_ids` | 사건번호·원천 지명·원천 상호·도로명·번지 0 | K2 |
| `cg.k2_copy` | **판결 범죄사실 절과 기록의 가장 긴 공통 부분 문자열(공백 정규화) ≤ 30자** — 설정 `synth.case_application.copy_max_chars`(D2-0554 ① 「판결 문장 옮김 길이 상한」, 값 D2-0555 ① = 30). 〔보완 — GA14〕 기준 글 = **범죄사실 절**(30자의 근거가 범죄사실 대비 실측 — 시범 최대 34자 C08 이 감사자 한 명에게 걸림, 나머지 14~20자 ㉡). 판결 전문 대비 값은 상투 문구가 섞여 measure `casegen.copy_max_seen_full` 로 보고만 | K2 · D2-0553 |
| `cg.k3_consistency` | 죄명–피해 일관성: 피해금액은 재산범죄만 · 고소장은 살아 있는 개인·법인 피해자만 · 피해자 없는 죄에 피해자 인물·고소장 없음 · 사망 피해자 진술·고소 없음 · 긴급체포는 법정형 장기 3년 이상만(현행 조문 구절) | K3 |
| `cg.k8_changes` | **바꾼 사실 목록 필수와 결론 영향**(§5.3) | D2-0554 ① |
| `cg.no_meta_phrase` | 「가상의」·「예시」·「(가명)」 같은 꾸밈 표지 0 | D2-0553 C09 |

### 5.2 문항 층(`questions` 단계 뒤)

| 검사 id | 판정 | 시범 항목 |
|---|---|---|
| `cg.k5_basis` | 근거 문장 번호가 모두 실제 문장(판결 절·현행 조문·기록 서류)을 가리키고, 정답 근거 ≥ 1. 인용 글은 **도구가 그 문장을 잘라 붙임**(모델이 옮겨 적지 않음 — 시범 조사 §4.4 ①) | K5 |
| `cg.k5_old_law` | 판결의 「구 ○○법」 문장·개정 뒤 바뀐 조문을 법정형·소추조건·구성요건의 근거로 쓰지 않음(§5.4) | K5 |
| `cg.k5_held_article` | 근거 조문이 보존 목록의 법령 조 단위(`item_sample`)가 아님(학습이 보존 조를 가르치면 법령 근거 찾기 2차 결과가 오염 — eval.md §21.3.2 ②) | K5 |
| `cg.k6_leak` | 법 적용 꼴 정답의 죄명 핵심·조문 번호가 기록에 없음 · 모든 꼴에서 정답 글이 질문·기록에 그대로 없음 | K6 |
| `cg.options` | 객관식 보기 4·서로 다름·포함 관계 없음·정답 한 번 · 「모두 옳다」·부정 발문 금지 | K5 객관식 |
| `cg.record_needed` | 배정에서 「기록 필요」로 표시한 꼴은 정답 근거에 기록 문장이 ≥ 1 · 사건의 **채택 문항** 가운데 기록 근거 문항 ≥ 올림(채택 문항 수 × 2/3)(문항이 탈락해 비율이 깨지면 그 사건의 나머지도 탈락 — `dropped{record_ratio}`) | D2-0554 ① · D2-0555 ① |
| `cg.forms_distinct` | 사건 안 꼴 겹침 0 · 기록 찾기 꼴 ≤ 1 | K4 |
| `cg.eval_match` · `cg.eval_near` | 질문·질문+정답 `norm-1` 열쇠가 `blocklist` 파생 층에 없음 · `near_index` 근접 아님(sftgen `sg.eval_match`·`sg.eval_near` 와 같은 규칙 — 함수는 이 도구에서 다시 짓고 시험으로 고정, 다른 도구 import 금지) | 외부 겹침 |
| `cg.dedup`(run 끝 `after_run` 훅) | 같은 run 안 정규화 질문 같음 0 · 숫자·이름 가린 틀 같음 0 | K4 |
| `cg.length_balance`(run 끝 `after_run` 훅) | **보기 길이 맞춤**: 채택된 객관식 가운데 정답이 가장 긴 보기인 몫 ≤ 상한(설정 `synth.generated_mcq.longest_option_max` — eval 생성 평가와 같은 잎, 값 D2-0555 ① = 0.30). 넘으면 정답이 가장 긴 문항을 자리 id 의 sha256 역순으로 내려(`dropped{length_balance}`) 상한 안으로 — 결정적. 정답 위치는 레코드를 지을 때 seed 로 섞음(〔CG3 — 계약 질문 K〕 보기 순서 = sha256(`cg-pos:<seed>:<사건>:<문항>:<보기>`) 순, 풀이의 ①~④ 를 근거 번호를 풀기 전에 함께 옮김 — 도구가 자른 법령 인용 속 항 번호는 그대로. 풀이가 숫자·순서 낱말로 보기를 가리키면(「보기 2」·「3번」·「두 번째」·「(N)」·「제N조①」) 섞지 않음. **섞기 정합 재계산**: generate 사후 검사 `cg.recheck` 가 장부 마지막 문항 시도의 모델 응답에서 섞기·근거 풀이·답 줄까지 다시 지어 레코드 user·assistant 글·`meta.case.options`·`answer` 와 대조 — 정답 보기 글 맞바꿈·답 줄 원문자 바꿈을 잡음 ㉡ §19.2 11) | D2-0554 ① · D2-0553 「정답이 가장 긴 보기 20/28」 |

### 5.3 바꾼 사실 목록과 결론 영향(`cg.k8_changes`)

- 이름·지명·기관·날짜 이동은 **도구가 정했으므로 도구가 목록에 넣는다**. 모델은 `render` 출력에 그 밖에 바꾸거나 더한 사실만 `facts_changed[{kind, what, from, to, affects_conclusion, why}]`·`additions[]` 로 낸다 — 칸이 없으면 탈락(필수).
- `kind` 닫힌 목록: `name`·`place`·`org`·`date_shift`(도구 몫) · `narrative`(신고·출동·조사 경위 보강 — 결론과 무관한 서술) · 그 밖(`amount`·`age`·`time_of_day`·`relation`·`count`·`injury`·`weapon`·`status`).
- 결정적 판정: ① `narrative` 밖 모델 몫 바꿈은 `affects_conclusion = false` 여야 하고, **죄명 표 행의 결론 민감 칸**(`sensitive_slots` — 예: 사기 이득액의 가중처벌 경계, 상해 정도, 야간·흉기·주거, 피해자 나이·친족·공무원 신분)에 닿으면 탈락(`fact_change_sensitive`) ② **선언하지 않은 바꿈 탐지** — 기록의 금액·날짜 값 집합 ⊆ (판결 범죄사실 값 집합 + 날짜 이동) ∪ 목록의 `to` ∪ `additions` 값(엔진 `factcheck.value_diff` 의 「더해진 값」 = 0) — 아니면 `undeclared_change`(시범 C07 「원천과 다른 사실 변경 미표시」) ③ 날짜 이동은 모든 날짜에 같은 해 수(간격 보존).
- 판정 칸(§7)이 「바꾼 사실이 결론(죄명·죄수·소추조건·체포 요건)을 바꾸지 않는가」를 한 번 더 본다.

### 5.4 현행 법령 시점(`cg.k9_law_time` — 뼈대와 검사가 함께)

- 판결의 「구 ○○법(…개정되기 전의 것)」 적용 조문은 뼈대에 `old_law` 표지 → 그 조문을 묻는 법정형·소추조건·구성요건 꼴을 배정하지 않음, 모든 적용 조문이 그러면 `old_law_only` 로 자리 제외.
- 현행 조문 본문의 개정 꼬리표(`<개정 YYYY. M. D.>` 꼴 — 법령 정제 문서의 원천 표기)가 **판결 선고일보다 뒤**면 `revised_since` 표지 → 그 조문의 법정형·소추조건 꼴 배정 안 함(시범 조사 §3.5 — 형법 제347조·제328조 실례 ㉡).
- 법령 근거 인용은 `statute` 입력(현행 판) 문장에서만 자름. 판결 당시 법정형을 정답으로 쓰지 않음.

### 5.5 음성 시험(test-engineer)

시범의 음성 사례 8종(피해자 없는 죄에 피해금액·고소장, 기록에 적용법조 줄, 실존 정치인 이름, 조작한 근거 인용, 폭행에 긴급체포, 사망 피해자가 고소인, 원천 지명·사건번호 노출 — 시범 조사 §4.3 ㉡ 8/8) + 이 판의 넷(정답이 가장 긴 보기만 모은 run · 기록 근거 없는 기록 필요 꼴 · 선언 없는 금액 바꿈 · 판결 문장 상한 넘는 옮김) + 구법·개정 뒤 조문 법정형 꼴 배정 시도를 **모두 잡는지** 확인(검사기 시험 자료로 시범 35문항 사용 가능 — 평가에 쓰지 않는 노출분, D2-0553).

---

## 6. 칸 조합(엔진 §E3.1 고정 순서 위)

```
units(cg.units) → span(cg.skeleton) → assign(cg.assign) → context(cg.context — 뼈대·가상화 표·꼴 계획·번호 붙인 원천 문장)
  → generate 단계 render(호출 칸 gen.render — 서류 3~5 · facts_changed · additions) → check(§5.1) → rewrite ≤ 1(c1)
  → generate 단계 questions(호출 칸 gen.questions — 질문·보기·정답·근거 문장 번호·풀이; 앞 단계 서류를 {render} 자리로) → check(§5.2) → rewrite ≤ 1(c1)
  → judge(판정 역할 gpt-oss — 도구 반복: read_source · verify_quote · get_c1_results, 점검표 §7)
       ── 탈락 → rewrite(c2, 대상 = 마지막 단계 questions) ≤ {param: c2_retry} → check → judge
  → record(cg.record — 문항마다 레코드 하나)
  → (run 끝) after_run(cg.dedup → cg.length_balance)
  → (run 끝) probe(cg.break_answer — 통과 문항의 정답·근거를 망쳐 같은 판정 칸)
```

- 모델 역할 `generator`(Qwen3.5-122B)·`judge`(gpt-oss) 둘 — solve·verify 칸 없음(엔진 Q-E11 과 무관).
- **인용 좌표**: `context` 가 판결 절(**법령의 적용·판단** — 〔CG3 · 사람 결정 D2-0602〕 범죄사실 절 문장에는 번호를 주지 않음)·현행 조문·(questions 단계에서) 서류의 문장마다 번호(`[J12]`·`[L3-2]`·`[R2-5]`)를 붙여 주고, 모델은 번호만 낸다. **판결 범죄사실은 응답에 인용하지 않는다** — 사실 근거는 가상화한 기록 `[R…]` 로만(계약 질문 A: 범죄사실 문장을 `[J…]` 로 인용하면 원천 날짜·지명·「공소외 1 주식회사」가 가상화한 기록 옆에 실려 가상화가 무너짐 ㉡ §18.4 A·§19.4 A). 범죄사실 절은 뼈대 읽기(§4)·원천 조각 검사(`cg.k2_*`)·옮김 상한의 기준 글·서류 단계 프롬프트(가상화 지시와 함께)로만 쓴다. 집행 = 번호를 주지 않는 것(구조) + `cg.k5_basis` 가 근거 `source = judgment` 의 문장이 범죄사실 절이면 탈락(검사 — 회차 CG4). 파라미터로 두지 않는다(사람이 확정한 규칙 — 갈래 없음). 도구가 번호 → 문장 글·코드포인트 구간으로 바꿔 `evidence` 를 짓는다(D2-0554 ① 지시 「근거는 원천 위치로 받고 인용은 도구가 자름」).
- **판정 탈락이 서류 쪽 이유**(`record_invalid`·`fact_change_affects`·`statement_missing`)면 고쳐 쓰지 않고 `check_failed{stage: c2}` — 엔진의 C2 고쳐 쓰기는 마지막 단계만(sftgen §6 과 같은 처리).
- 호출 칸 이름 `gen.render`·`gen.questions`·`judge`·`probe` 는 시드 식에 들어가므로 판 1 뒤 바꾸지 않는다.
- 생성 칸은 단일 호출, 판정 칸은 도구 반복(D2-0486 ② — sftgen §6 과 같은 근거).

### 6.1 응답(지시학습 레코드의 assistant)

> 〔2026-11-21 사람 결정 D2-0579 [2] — 이 도구는 바뀌지 않음〕 이 도구의 응답은 그대로 내고, 응답 재작성 단계(`docs/design/two-lines-post-training.md` §2.2·§2.5)가 출발 모델로 「짧은 근거 + 마지막 줄 `답: …`」로 다시 쓴다(정답 일치분만). 객관식의 보기 표지 `①~④` 는 그 단계가 「답: 문자」 통일(A~)에 맞춰 사용자 턴·답 줄을 함께 바꿈.

`풀이`(모델 글 — 사실·법리 판단) 안의 인용은 도구가 자른 근거 글을 「」로 넣고, 마지막 줄 `답: <보기 번호 | 단답 | 조문 목록>`. 응답 속 수치·조문·법령 이름은 근거 ∪ 기록 ∪ 질문 안에서만(엔진 `factcheck` — `cg.a_no_new_values`·`cg.a_no_new_names`, sftgen §8 같은 규칙을 자기 id 로 등록).

### 6.2 꼴 목록 `cg-forms-1`(닫힌 목록 — 시범 19꼴 ㉡ 시범 조사 §3.3 을 옮김)

법 적용(죄명 고르기·조문 고르기) · 소추조건 · 체포 요건 · 누범 날짜 계산 · 죄수 · 구성요건 요소 ↔ 기록 사실 · 증거 평가 · 금액 계산 · 금액의 뜻 · 주장에 대한 판단 · 몰수·추징 · 자백 감면 특례 · 피해자 특정 · 미수 · 공동정범 · 인과·결과 귀속 · 사고 후 조치 의무 · 금액 찾기(기록 찾기 꼴 — 사건당 ≤ 1). 꼴마다 `record_needed`(기록이 있어야 풀림)·`answer_kind`(choice·short·set·date·amount)·〔보완 — GA23〕 **`answer_fixed_by`** 표지 — 정본은 도구 데이터 모듈. `answer_fixed_by` = `skeleton`(정답을 **코드가 뼈대에서 계산** — 죄명·조문 고르기·소추조건·체포 요건(법정형 구절)·누범 날짜 계산·금액 계산·금액 찾기·몰수·추징 대상 조문) · `judgment`(정답을 모델이 쓰고 판정 칸만 확인 — 증거 평가·주장에 대한 판단·인과·결과 귀속·구성요건 요소 ↔ 기록 사실·공동정범·미수·피해자 특정·자백 감면 특례·사고 후 조치 의무). `skeleton` 꼴은 레코드를 지을 때 정답 = 뼈대 계산값인지 결정적으로 확인(`cg.answer_from_skeleton` — 다르면 탈락), `judgment` 꼴은 지시학습에만 쓰고 measure `casegen.forms_by_fixed{}` 로 몫을 보고(원칙 9 ① — 정답이 규칙·원문으로 고정되는 꼴이 기본, `judgment` 꼴은 판정 칸 통과분만). 평가 저작(④)은 같은 꼴 목록을 쓰되 문장은 따로(D2-0547 「같은 능력, 다른 틀」 — 문항 틀 겹침은 eval `gennear`·`trainblock` 이 막음).

---

## 7. 판정 점검표 — `checklists/judge.yaml`(gpt-oss, 도구 반복, 인용 재대조 켬)

사건이 법적으로 성립(피해자·고소·체포 요건) · 정답이 하나 · 오답이 원천으로 틀림(상식만으로 안 풀림) · **바꾼 사실이 결론을 바꾸지 않음** · 기록에서 진술 핵심이 빠지지 않음(시범 C04 — 정답 둘) · 판결 표기를 정답으로 옮겨 생긴 오류 없음(시범 조사 §4.4 ⑤ 「□□군청」 → 법적 주체) · 풀이가 근거와 맞음 · 꾸밈 표지 없음 · 〔CG3 — 계약 질문 H〕 「기록 필요」 문항이 질문·보기만으로 풀리지 않음(점검 항목 `record_used` — 묶음 `sft-case` 판 2, 시범 약점 B5 「기록 없이 풀림」의 뜻 쪽 확인. 형식 쪽은 결정 검사 `cg.record_needed`). 탈락 이유 닫힌 목록 = `record_invalid`·`answer_not_unique`·`distractor_unfounded`·`fact_change_affects`·`statement_missing`·`label_misread`·`rationale_wrong`·`meta_phrase`·`record_not_needed`(서류 쪽 = `record_invalid`·`fact_change_affects`·`statement_missing` — 고쳐 쓰지 않음. `record_not_needed` 는 문항 쪽이라 C2 고쳐 쓰기 대상).

---

## 8. 레코드

### 8.1 타입 제안 — `case_sft_jsonl`(types.toml 반영은 구현 회차 1 — 시험과 한 커밋)

- `is_a = "synthetic_sft_jsonl"` — spine 입력 타입 대조(FL-04 — consumes 타입 또는 그 `is_a` 하위, `pmodel_core/flows.py`)는 하위 타입을 받는다. **그러나 mix 는 자기 시작 전 검사에서 역할 타입을 정확 일치로 다시 대조한다**(`tools/mix/src/pmodel_mix/sftmix.py` 의 `m.get("type") != TYPES[role]`, `TYPES["generated"] = "synthetic_sft_jsonl"` ㉡) — 그대로면 `case_sft_jsonl` 은 `input_missing` 으로 거부된다. 〔보완 — GA3 — 판 1 의 「mix 코드 무변경」은 틀림〕 → **mix 고침이 필요**: 역할 타입 대조를 「같은 타입 또는 타입 사전의 `is_a` 사슬 하위」로(작은 코드 변경 + 기존 산출 바이트 같음 시험 — mix 호환 선언 범위 `cpt`·`count` 밖인 `sft`·`rl` 명령에 닿으므로 판 올림과 호환 선언을 함께). 회차 = geneval-production.md §9.1 **MX**(casegen 산출을 처음 섞기 전). eval `gennear` 의 `near_sftgen` 역할도 같은 하위 타입 수용을 계약에 둔다(eval.md §21.2.7 연결 문단 — 회차 GV3).
- 레코드 = 부모 꼴 그대로(`messages` 두 턴 — user = `<기록>` + 빈 줄 + 질문(+ 보기 `①~④`) + 답 꼴 지시 한 줄, assistant = §6.1) + 덧칸 `meta.case{case_id, source_doc_id, form, answer_kind, answer_fixed_by, record_needed, record_chars, facts_changed[], additions[], evidence[{source(judgment|law|record), doc_id, start, end, quote}], offense[], old_law[], revised_since[], documents[], answer, options[], gold}`.
  〔CG3 — 계약 질문 I: 칸 목록을 구현(CG1·CG2 — `tools/casegen/src/pmodel_casegen/checks.py` `CASE_KEYS`, 검사 `case.shape`)에 맞춤 — types.toml `case_sft_jsonl` 은 「칸 목록의 정본 = 이 절」이라 타입 사전은 고치지 않음〕 더한 칸의 뜻: `answer_fixed_by`(꼴 표지 `skeleton`·`judgment` — §6.2 〔GA23〕, 레코드마다 사본 — 하류 `rl` 이 이 칸으로 대상을 고름) · `additions[]`(서류 단계가 판결에 없는 사실을 더한 목록 — 모델 몫, `cg.k8_changes` 가 결론 영향과 함께 셈) · `documents[]`(기록 서류 3~5 의 `{name, text}` — `evidence` 의 기록 좌표 `doc_id = "record:<k>"` 는 `documents[k-1].text` 기준, types 주석과 같음) · `answer`(모델 답 — 보기 번호·단답·조문 목록, 정답 위치 섞기 뒤) · `options[]`(객관식 보기 4 — 섞은 뒤 순서, 객관식이 아니면 빈 목록) · `gold`(`skeleton` 꼴 = 자리 계획의 뼈대 계산 정답 `{kind, …}` — `rl` 의 보상 정답 재료, `judgment` 꼴 = null; generate 사후 검사 `cg.recheck` 가 입력에서 다시 지은 값과 대조).
- 부모 칸의 뜻 고정: `meta.task.family = "case"`(types 부모 주석의 닫힌 목록 `{regulation, knowledge}` 에 `case` 를 더하는 주석 한 줄. 〔보완 — GA3〕 그 닫힌 목록을 코드로 쥔 곳은 sftgen 의 `FAMILIES`(`checks.py`·`sgtypes.py`) 뿐이고 sftgen 은 casegen 레코드를 읽지 않으므로 그대로 둔다 ㉠ grep — mix 는 지시학습 family 를 검사하지 않음, 강화학습 쪽은 과제 bucket 이 `task.family` 라 `case` bucket 이 새로 생김 → MX 회차가 rl 몫 설정에 `case` 를 받는지 확인) · `meta.task.share_tags = ["casegen"]`(〔보완 2 — D2-0557 ②〕 경찰 몫으로 셈 — 이름은 기존 목록이 아니라 덧붙임 키 `sft.mix.police_share_extra_targets` 에 둠, §10.1) · **`meta.context = {doc_id: null, chunk_id: null, mode: "none", chars: 0}`** — 판결 원문을 근거로 붙이면 정답(판결 결론)이 프롬프트에 새므로 mix 가 근거를 붙이지 못하게 비움 · `meta.gen.evidence = []`(근거는 `meta.case.evidence` — 세 원천이라 조각 구간 꼴이 아님). 〔보완 — GA3〕 부모 requires `sftrec.evidence_rechecked` 는 상속되므로 이 도구 postcheck 가 **같은 id 로** 집행하되 뜻을 `family = case` 에 맞춰 정한다: 「`meta.gen.evidence` 는 빈 목록이어야 하고, `meta.case.evidence` 가 비지 않으며 원소마다 원천 `[start, end)` = `quote`」(types `synthetic_sft_jsonl` 의 그 check 주석에 「family = case 는 `meta.case.evidence` 로 대신」 한 줄 — 구현 회차 1, types 커밋). sftgen 구현(`checks.py` — 빈 근거를 실패로 셈)은 자기 레코드만 보므로 바꾸지 않는다 · `exposure_key = "case:<source_doc_id>"`(같은 판결의 문항 여럿을 mix 가 한 노출 단위로 셈) · `group_id` = 판례 정제 문서의 묶음.
- checks(부모 상속 + 새): `case.shape`(user 글이 기록 + 질문 꼴, `meta.case` 칸·닫힌 목록) · requires 새: `case.evidence_rechecked`(소비자 감사: `meta.case.evidence` 글 = 원천 `[start, end)` — 생산자 postcheck 가 다시 셈).

### 8.2 강화학습 과제(`rl` — 기존 타입 `rl_tasks`)

- 대상: `answer_kind ∈ {short, set, date, amount}` **∧ `answer_fixed_by = skeleton`**(〔보완 — GA23〕 정답을 코드가 뼈대에서 계산한 문항만 — 모델이 쓴 날짜·금액을 보상 정답으로 쓰지 않음) 문항만(객관식 4지는 우연 정답률 0.25 가 mix 강화학습 문턱 「< 0.25」에 걸려 지시학습만 — mix `tasks` 주석 · D2-0520 ④ 와 같은 셈법).
- 프롬프트 = user 턴 그대로, `meta.reward = {verifier_ref, verifier_sha256, family, expected, args}` — 조문 집합 `set-f1-1`(article) · 날짜 `exact-1`(date) · 금액 `exact-1`(norm amount) · 단답 `exact-1`(검증기 묶음의 정규화 — 죄명 단답은 표기 흔들림이 커서 넣지 않고 지시학습만; 설계 범위 안의 결정, 첫 run 의 셈으로 다시 봄). `task.chance` = 최선 상수 전략 기대 보상(규칙으로 셈 — trainset §6.3 식의 기계 사본), `task.family = "case"`.
- postcheck `reward.gold_passes`(정답을 답 꼴로 렌더한 글이 그 검증기에서 맞음)·`reward.verifier_in_bundle`(rl_tasks requires 그대로) · `cg.rl_gold_from_skeleton`(〔보완 — GA23〕 `expected` = 뼈대에서 다시 계산한 값 — `gold_passes` 는 렌더만 보므로 따로).
- 〔CG3 — 계약 질문 K: 구현(CG2 §19.2 5~8)이 정한 규칙을 계약으로 올림〕 **빼는 규칙 셋**(measure `casegen.rl.dropped{<꼴>: {<사유>: n}}`): ① `chance_too_high` — 우연 정답률 `task.chance` ≥ 0.25 인 과제(조문 집합은 꼴째, 날짜·금액은 과제마다). 근거: mix 가 강화학습 문턱 「< 0.25」를 넘는 과제를 입력 결함으로 거부(`rlmix.RL_CHANCE_MAX`)하므로 생산자가 먼저 뺌 · ② `verifier_law_name` — 법령 이름에 「및」·「또는」이 든 조문 집합 과제. 근거: 검증기 `article-1` 이 띄어 쓴 법령 이름을 「및」에서 잘라 맞는 답도 F1 0.5 ㉡ §19.2 7(검증기 한계 — 검증기를 고치면 이 규칙을 걷음) · ③ **날짜·금액의 `task.chance` = 기록 베끼기 확률**(정답 값이 기록에 있으면 1 ÷ 기록 속 서로 다른 그 꼴 값 수, 없으면 0) — 위 「최선 상수 전략 기대 보상」의 이 도구 판. 근거: 날짜·금액은 상수 전략 몫이 0(trainset `CHANCE_OPEN`)이지만 기록에 후보가 한둘이면 베끼기만으로 보상을 받으므로 더 보수 쪽으로 셈(조문 집합은 상수 전략 그대로 — trainset `set_chance` 의 기계 사본).
- 〔CG3 — 계약 질문 J〕 **`rl` 의 보존 목록·차단목록은 소비 역할로 두지 않는다**(설계 범위 안의 결정 — 지금 구현 그대로). `rl_tasks` requires 의 `split.*` 재셈 재료 = 입력 `records` 의 parent(그 generate 가 받은 `registry`·`blocklist`)를 출력 루트에서 찾아 씀. 이유: 레코드가 이미 그 보존 목록·차단목록으로 걸러졌으므로 같은 판으로 다시 세는 것이 맞고, 역할로 따로 받으면 다른 판을 넣을 자리가 생겨 「generate 가 본 목록 ≠ rl 이 센 목록」이 가능해짐. 판을 바꾸려면 generate 부터 다시(앞 단계 상태를 바꾸지 않음 — D2-0048). 차단목록 대조는 질문 줄기와 사용자 턴 전체 둘 다.
- 시범분 막기: 입력 레코드가 `gen.use = pilot_only` 면 `rl` 도 표본(`--limit`)으로만(시작 전 `inputs.records_use`) — 표본 산출은 전체 실행의 입력이 못 되므로 시범분이 혼합 강화학습으로 넘어가지 않음(D2-0561 — 쓰임 결정 전).

---

## 9. 파라미터 · 설정 제안(구현 회차 1 — 지금은 `recipes/police/config/casegen.yaml` 에 **주석으로만**)

| 파라미터 | 값의 자리 | 비고 |
|---|---|---|
| 엔진 공통(`GenParamsBase`) | 생성 공통 키 그대로(`synth.generation.*`·끝점·판정·`c2_retry` 등) | sftgen §10 과 같음 |
| `min_facts_chars` | `casegen.min_facts_chars` = 250 | 시범 조사 §4.4 ④(250자 이상 1,800 ㉡) |
| `questions_per_case` | `casegen.questions_per_case` = `{min: 3, max: 5}` | 시범 조사 §3 |
| `forms` | `casegen.forms`(꼴 켬·끔 표 — 기본 전부 켬) | §6.2 |
| `offense_table_review` | `casegen.offense_table_review = {filled_path: null, filled_sha256: null, judges: 2}` | §4.3 |
| `name_blocklist` | `synth.case_application.name_blocklist = {path, sha256}` — **eval `gensheet` ④ 와 같은 잎** | D2-0554 ③ · 출처 D2-0555 ①(Q2-191 닫힘) |
| `copy_max_chars` · `record_evidence_min` | `synth.case_application.*` = **30 · `{min: 2, of: 3}`** — eval ④ 와 같은 잎 | D2-0554 ① · D2-0555 ①(Q2-190 ②③ 닫힘) |
| `longest_option_max` | `synth.generated_mcq.longest_option_max` = **0.30** — eval ①④ 와 같은 잎 | D2-0554 ① · D2-0555 ①(Q2-190 ① 닫힘) |
| 멈출 기준 ① | `casegen.defect_max_pct` = **5**(casegen 자기 잎) | D2-0556 ② · 〔보완 2 — GA39〕 공용 객체 `synth.generation.quality_target.defect_max_pct`(지금 `{qagen: 5, rephrase: 10, sftgen: 5}`)에 칸을 더하지 않는다 — 그 객체를 통째 파라미터로 받는 끝난 판정 비교 두 단계(`qagen_judge_compare`·`rephrase_judge_compare` — cache_ignore 아님 ㉡ 재감사)가 「낡음: 설정 변경」이 됨. 값 5 는 그대로. 이 값을 읽는 casegen 명령은 지금 계약에 없음(멈출 기준은 감사 보고가 적용 — sftgen 과 같은 사람 절차) → 읽는 명령이 생기기 전까지는 `config/casegen.yaml` 의 **주석 결정값**(`synth.generation.judge_compare` 의 「읽는 도구가 없는 결정 값은 실키로 두지 않음」 선례 GE95 — 설계 범위 안의 결정), casegen 에 판정 비교 같은 명령이 생기면 그 명령이 이 잎을 실키로 읽음. 어느 쪽이든 공용 객체는 그대로 |
| `police_share_extra` | `sft.mix.police_share_extra_targets` = `[casegen]`(〔보완 2 — D2-0557 ②〕 mix·casegen 만 읽는 덧붙임 키 — §10.1) | Q2-193 닫힘 |
| `surrogate_tables` | `{names: {path, sha256}, regions: {path, sha256}}` — 정제 가상 표 | 정제와 같은 파일(바꾸지 않음) |
| `first_look_units` · `bulk_enabled` | `casegen.first_look_units` = 20 · `casegen.bulk_enabled` = false | D2-0554 ① 「파일럿 20」 · 대량은 감사 통과 뒤 사람 |
| `sheet_frames` | `casegen.sheet_frames` = `{offense_table: offense_table, first_look: first_look}` | 배선 값 — 레시피 run 에 리터럴 자리가 없어 `sheet` 의 `frame` 을 키로 읽음(trainset `sheet_frames` 선례) |
| `full_run_approval` | spine 잠금 규약 | 표본 먼저 |

---

## 10. 시작 전 · 종료 검사 · measure · 오류

- **precheck**: 엔진 공통(`params.*`·`inputs.manifest`·`upstream.revoked`·`rights.train_allowed`·`output.*`) · `inputs.registry_v01`(보존 목록 판 v0.1) · `inputs.offense_phrases_present`(§4.3) · `inputs.offense_review`(경로·sha 맞물림 — 한쪽만이면 `review_mismatch`) · `params.name_blocklist_set`(비면 `param_value_missing` — D2-0554 ③) · `params.share_tags_known`(〔보완 2 — D2-0557 ②〕 레코드의 몫 이름 `casegen` 이 파라미터 `police_share_extra`(← 덧붙임 키 `sft.mix.police_share_extra_targets`)에 있어야 함 — 없으면 `share_tag_unknown`. 기존 목록 `sft.mix.police_share_targets` 는 **받지 않는다**(§10.1). 판 1 보완의 「Q2-193 — CG3 전 닫아야 함」은 D2-0557 ② 로 닫힘) · `inputs.not_sample`.
- **postcheck**: 엔진 공통 `gen.*`·`calls.*` · 타입 checks(`case.shape` 포함) · `cg.recheck`(채택 레코드마다 §5 검사 다시 셈) · `case.evidence_rechecked` · `cg.no_held`(source_doc_id ∉ 보존 목록 문서·묶음 — 독립 재셈) · `rl`: `reward.gold_passes`·`reward.verifier_in_bundle`.
- **measure**: `casegen.skipped{<사유>: n}` · `casegen.offense_coverage{candidates, covered, by_offense{}}` · `casegen.forms{<꼴>: n}`·`top_form_share` · `casegen.checks{<검사>: {fired, failed}}`(검사별 발동·탈락 — 상수 조정 재료, D2-0468 ⑤ 방식) · `casegen.longest_option_share`(균형 전·후) · `casegen.record_needed_share` · `casegen.facts_changed{<kind>: n}` · `casegen.copy_max_seen` · `casegen.judge{pass, fail{<이유>: n}}` · `casegen.answer_position{}` · `rl`: `casegen.rl{tasks, by_kind{}, chance{}}`.
- **오류**(recovery 재료 — 무엇이 / 왜 / 어떻게): `share_tag_unknown`(config, 2) 「이 도구의 경찰 몫 이름 `casegen` 이 config `sft.mix.police_share_extra_targets`(경찰 몫 덧붙임 목록)에 없습니다 — 이름이 없으면 혼합 단계가 이 레코드를 경찰 몫으로 세지 않습니다(사람 결정 D2-0557 ②). 그 목록에 `casegen` 을 적습니다. 기존 목록 `sft.mix.police_share_targets` 에 넣지 않습니다(그 목록을 받는 끝난 생성·변환 단계가 낡음)」 · `review_mismatch`(config, 2) 「죄명 표 판정 파일(<경로>)이 시트와 <항목> 에서 맞지 않습니다 — 시트를 다시 지었으면 새 시트로 두 판정을 받고 경로·sha 를 설정에 적습니다」 · `param_value_missing`(config, 2) 「실존 인물 차단 목록이 비었습니다 — 이 도구는 목록 없이 돌지 않습니다(사람 결정 D2-0554 ③)」 · `offense_phrase_missing`(input, 2) 「죄명 표 <죄명> 의 법정형 구절이 현행 <법령> <조> 본문에 없습니다 — 법이 바뀌었을 수 있습니다. 표 행을 고쳐 다시 판정받습니다」 · 엔진 공통 오류 그대로.


### 10.1 경찰 몫 덧붙임 키 — 설계(〔보완 2 — 재감사 GA35 · 사람 결정 D2-0557 ②〕)

**결정**: casegen 지시학습 레코드(몫 이름 `casegen`)를 지시학습 도메인 몫 안 **경찰 몫**으로 센다. 단 기존 목록 `sft.mix.police_share_targets` 는 그대로 둔다.

| 칸 | 값 |
|---|---|
| 키(이름·자리) | **`sft.mix.police_share_extra_targets`** — `recipes/police/config/sft.yaml` 의 `sft.mix` 덩이, 기존 `police_share_targets` 바로 아래. 값 `[casegen]`. 뜻: 「경찰 몫으로 **더** 세는 몫 이름(기존 목록을 받는 단계에 닿지 않게 따로 둔 목록)」. 이름이 기존 잎 이름의 앞머리가 되거나 앞머리를 갖지 않게 고름(`police_share_targets` ↔ `police_share_extra_targets` — 서로 접두 아님) |
| 읽는 도구 | **mix 와 casegen 둘뿐**. mix = 경찰 판정 집합 = 기존 목록 ∪ 덧붙임 목록(레코드 `task.share_tags` 와 교집합이 있으면 경찰). casegen = 시작 전 검사 `params.share_tags_known` 이 `casegen` ∈ 덧붙임 목록을 확인 |
| 기존 단계 실행 키에 들지 않는 근거 | ① 지금 레시피에서 경찰 몫 목록을 받는 단계는 21 개(sftgen 11 · trainset 10 ㉡ 재감사 GA35)이고 모두 **잎 하나** `share_tags_known: sft.mix.police_share_targets` 로 받는다 ㉠ `grep` — 레시피 `params_from_config` 는 「파라미터 이름 → config 점 경로 하나」라 같은 덩이에 형제 잎을 더해도 그 파라미터 값(목록)은 그대로 → 실행 키(`recipe.key_params`) 불변. ② 레시피에 `sft` 나 `sft.mix` 덩이를 통째로 받는 단계가 없다 ㉠ `grep`(`: sft`·`: sft.mix` 0 건). ③ mix 는 `sft` 덩이를 보기 파라미터 `cfg_sft` 로 통째 받지만 보기 파라미터는 모두 `cache_ignore` ㉡ `tools/mix/tool.toml` `[config_reads] views` 주석 — 그리고 지금 mix `sft`·`rl` 산출은 0(재감사 GA47)이라 낡을 것도 없다. ④ 기존 목록에 `casegen` 을 넣는 길(옛 Q2-193 (가))은 ① 의 21 단계 파라미터를 바꿔 「낡음: 설정 변경」을 부른다 — 그래서 쓰지 않음 |
| mix 쪽(회차 MX — geneval-production.md §9.1) | ⓐ `[config_reads.leaves]` 에 `"sft.mix.police_share_extra_targets" = { read = "sft:police_share_extra" }`(rl 혼합이 경찰 몫을 세면 `rl` 도) — mix 는 `sft.mix` 를 **소유 접두**로 쥐어, 처분 없는 잎이 생기면 시작 전 검사 `config.owned_keys_read` 가 `config_key_unread` 로 모든 mix run 을 막는다 ㉡ `configreads.py` → **실키는 이 잎 표 선언과 같은 커밋이나 그 뒤에만** 넣는다 ⓑ 파라미터 `police_share_extra: list[str]`(기본 `[]`) ⓒ 경찰 판정(`sftmix.py` 의 계획 쪽 `police=` 와 사후 독립 재셈 두 곳)을 합집합으로 ⓓ 시작 전 검사 새 id `params.police_share_lists_disjoint`(두 목록 겹침 0 — 같은 이름이 두 집에 있으면 `param_invalid`; 값의 집 하나 원칙 D2-0049) ⓔ 생산자 기록값 대조(`inputs.producer_config_same`)에 짝 `("police_share_extra", "sft.mix.police_share_extra_targets", p.police_share_extra)` 를 더함 — casegen 산출의 resolved_config 에 이 파라미터가 있으므로 대조되고, sftgen·trainset 산출에는 없어 건너뜀(기존 짝 `share_tags_known` ↔ 기존 목록 대조는 그대로 — casegen 은 `share_tags_known` 파라미터를 두지 않아 그 짝에 걸리지 않음) ⓕ mix 계약 `docs/tools/mix.md` 설정 표 C7a 행 |
| casegen 쪽(CG1·CG3) | 파라미터 이름 **`police_share_extra`**(sftgen·trainset 의 `share_tags_known` 과 다른 이름 — 위 ⓔ 의 기존 짝이 이 도구 산출을 기존 목록과 대조하지 않게). 레시피 `police_share_extra: sft.mix.police_share_extra_targets` |
| 몫 상한 | 모델 생성분이라 도메인 안 생성분 상한(config `sft.mix.generated_share_max`)과 경찰 몫 하한(`sft.mix.police_share_min`)의 셈이 그대로 걸린다 — 사람 저작이 먼저 채우는 규칙(D2-0501 ①)은 mix 가 그대로 집행 |
| 실키 넣는 때 | MX(mix 잎 표) 와 같은 커밋 또는 그 뒤 · CG3 전. 설정 나누기 시험의 새 키 선언 집합(`test_p1_close_te.py` NEW_KEYS)에 함께 |
| 되돌리기 | casegen 을 경찰 몫에서 빼려면 덧붙임 목록과 이 도구의 몫 이름 검사(계약)를 함께 바꿈 — mix·casegen 만 다시(목록만 바꾸면 casegen 은 `share_tag_unknown`, mix 는 casegen 산출의 기록값과 달라 `producer_config_mismatch` 로 알림). 기존 생성·변환 21 단계는 어느 쪽이든 닿지 않음 |

---

## 11. 경계 — 보존분·평가 문항이 학습 레코드에 들어가지 않게

| # | 막는 것 | 장치 |
|---|---|---|
| B1 | 보존 목록 판결(평가 ④ 의 원천 453 ㉡ 포함)·그 묶음 | `cg.units` `held_out` + postcheck `cg.no_held` + 타입 requires `split.no_registered_units`·`gen.no_held_out`(상속) |
| B2 | 보존 목록 법령 조를 근거로 가르침 | `cg.k5_held_article` |
| B3 | 봉인 사람 저작 문항(기출 포함)과 같은 질문 | `cg.eval_match`·`cg.eval_near` |
| B4 | 생성 평가 문항(① ~ ④)과 근접 | 〔보완 — GA13〕 ④ 평가 문항의 대조 글 = **기록 + 발문**(geneval-production.md §4.2 끝) — 이 도구 레코드의 대조 글(mix `bm-1` — 사용자 발화 = 기록 + 질문)과 같은 꼴이라 근접 대조가 뜻을 가진다(판 1 처럼 발문만 대조하면 사실상 0). 생성 시점엔 평가 묶음이 아직 없을 수 있음 → **eval `gennear`**(고정 뒤 학습 → 평가 — `case_sft_jsonl` 은 `synthetic_sft_jsonl` 의 하위라 `near_sftgen` 역할로, `rl_tasks` 는 `near_rl` 로 들어감)가 근접 학습 기록의 질문 열쇠를 덧붙는 차단 목록에 넣고 mix 가 뺀다. 평가 저작 때(고정 전)는 eval `gensheet` `gv.near_train` 이 그 시점 casegen 산출을 대조 |
| B5 | 학습 ↔ 평가 같은 틀 | 원천 판결이 갈림(학습 몫 ↔ 보존 목록 — D2-0554 ②) · 꼴은 같되 문장은 따로 · 위 B4 |

---

## 12. 레시피 배선 · 파일럿 · 멈출 기준(〔CG3 2026-11-21〕 시범 셋만 배선 — 대량·`rl` 은 주석 초안, D2-0561 · 회차 절 §20)

| 단계 | 명령 | 입력 | 출력 |
|---|---|---|---|
| `casegen_offense_sheet`(배선) | `sheet`(틀 `offense_table` — 키 `casegen.sheet_frames.offense_table`) | `statute` = `law-clean@v14` | `casegen-offense-sheet` |
| `casegen_first_look`(배선 — 네트워크) | `generate`(파라미터 `limit` = `casegen.first_look_units` 20 — 설정으로 고정) | `prec` = `precedent-clean@v13` · `statute` = `law-clean@v14` · `registry` = `id-registry-v01@v2` · `blocklist` = `blocklist-v01@v2` · `near_index` = `near-index-v01@v2` | `casegen-first-look.<모델>` · `casegen-first-look-units.<모델>` |
| `casegen_first_look_sheet`(배선) | `sheet`(틀 `first_look`) — **`--limit` 을 붙여 실행**(표본 산출을 읽는 표본 소비자 — §20.2 ③) | `records` = [`casegen-first-look.<모델>@v1`](목록 — 역할 many) · `ledger` = `casegen-first-look-units.<모델>@v1` · `prec`·`statute`(같은 판) | `casegen-first-look-sheet` |
| `casegen_bulk`(주석 초안 — D2-0561) | `generate`(enabled_by `casegen.bulk_enabled`) | 같음 | `casegen-records` |
| `casegen_rl`(주석 초안 — D2-0561) | `rl` | `records` = `casegen-records@v<N>` · `verifier` | `casegen-rl-tasks` |

- `compute.network_stages` 에 `casegen_first_look`(〔CG3〕 넣음) — 우리 끝점만 쓰는 생성·판정 단계라 사람 상시 승인 범위(2026-11-14)이고 장부 기록은 조율자. `casegen_bulk` 는 대량 배선(쓰임 결정 뒤) 때 넣음. 시트 두 단계는 오프라인.
- **파일럿 순서**(D2-0554 ①): 죄명 표 시트 → 두 에이전트 판정 → `casegen_first_look`(20 사건) → 사람이 첫 보기 시트를 읽음 → 고침 → 두 감사자 판정(새 표본 — 시범 조사 §7 점검 항목) → 보고 → 사람 결정 → 대량.
- **멈출 기준**(대량 생성의 문 — sftgen §15.3 과 같은 셋, D2-0473 ②): ① 판정 통과분 새 표본 두 감사자 일치 「틀린 지식」 결함 ≤ **5%**(사람 결정 D2-0556 ② — 〔보완 2 — GA39〕 값 자리 = casegen 자기 잎 `casegen.defect_max_pct`(§9), 공용 객체 `synth.generation.quality_target.defect_max_pct` 에는 더하지 않음 — 끝난 판정 비교 두 단계 보호) ② 정답 감사 ③ 검사기 보정(망침 탐지). 이 갈래 덧붙임(보고만 — 새 문턱 아님): 「모호(정답 둘·기록 부족)」 일치 몫, 정답 최장 보기 몫, 기록 필요 꼴 몫.

---

## 13. 사람이 정할 것(열린 결정 `docs/decisions/open.md`)

- ~~Q2-190~~ 닫힘(D2-0555 ①) — 정답 최장 보기 몫 ≤ 0.30 · 기록 근거 문항 「3 중 2」 · 판결 문장 옮김 ≤ 30자(④ 평가 보정 기준은 평가 쪽).
- ~~Q2-191~~ 닫힘(D2-0555 ①) — 역대 국회의원 공공데이터 + 위키데이터(CC0) 한국 유명 인물.
- 멈출 기준 ① 값 = 5(D2-0556 ②).
- ~~Q2-193~~ 닫힘(〔보완 2〕 D2-0557 ②) — 이 도구 지시학습 레코드는 **경찰 몫**으로 셈. 방법 = 기존 목록 `sft.mix.police_share_targets` 는 그대로, mix·casegen 만 읽는 덧붙임 키 `sft.mix.police_share_extra_targets`(설계 §10.1 — 재감사 GA35: 기존 목록에 넣으면 끝난·진행 중 생성·변환 21 단계가 낡음).
- 나머지(꼴 목록·뼈대 규칙·가상화 방법·판정 점검표·검사 상수)는 설계 범위 안의 결정 — 파일럿 장부로 발동·적중을 재서 조정.

---

## 14. 구현 회차 · 영향받는 것 · 엔진 공백

### 14.1 회차

| 회차 | 담당 | 내용 |
|---|---|---|
| CG0 | contract-designer(이 회차) | 이 문안 |
| CG1 | tool-builder casegen(opus) + test-engineer | 도구 폴더(엔진 §E4.6 14 파일)·`units`·`skeleton`·`assign`·검사 모듈 `casecheck`(§5 — 좌표 꼴 `CaseView` 입력, GA18)·죄명 표·`sheet --frame offense_table`·타입 `case_sft_jsonl`(types.toml + 시험 한 커밋)·`synthetic_sft_jsonl` 주석 둘(family 에 `case` · `sftrec.evidence_rechecked` 의 `family = case` 뜻 — GA3)·꼴 표지 `answer_fixed_by`(GA23)·가짜 끝점 종단 시험·음성 시험(§5.5 — 범죄사실 절 기준 옮김·비율 기록 근거 넷 포함) |
| CG2 | 같음 | `generate` 두 단계 묶음·판정 점검표·`after_run` 둘·`sheet --frame first_look`·`rl`(`answer_fixed_by = skeleton` 만 · `cg.rl_gold_from_skeleton` — GA23) |
| CG3(2026-11-21 — §20) | contract-designer | 배선(§12) · config 실키(`casegen.*`·`synth.case_application.*`·`synth.generated_mcq.*` — eval GV4 와 같은 잎이므로 먼저 오는 쪽이 넣음 · 멈출 기준 5 는 casegen 자기 잎 `casegen.defect_max_pct`(〔보완 2 — GA39〕 공용 객체 `synth.generation.quality_target` 은 건드리지 않음 — §9) · 〔보완 2 — D2-0557 ②〕 덧붙임 키 `sft.mix.police_share_extra_targets: [casegen]`(MX 의 mix 잎 표 선언과 같은 커밋 또는 그 뒤 — §10.1; 기존 `sft.mix.police_share_targets` 는 그대로) · sources 변경 없음(원천은 기존 판례·법령 정제) |
| CG4(작은 회차 — 시범 전) | tool-builder casegen + test-engineer | 〔CG3 · 사람 결정 D2-0602〕 판결 범죄사실 인용 막기(§6 인용 좌표): `context` 가 범죄사실 절 문장에 `[J…]` 번호를 주지 않음 · `cg.k5_basis` 가 범죄사실 절 `judgment` 근거를 탈락으로 · 범죄사실을 근거로 쓰던 꼴(증거 평가·구성요건 요소 ↔ 기록 사실 등)의 문항 skill 지시를 기록 인용으로 · 묶음 `sft-case`·skill 판 올림(run_key 바뀜 — 아직 산출 없음) · 음성 시험(범죄사실 번호 인용 → 탈락) · 가짜 끝점 건조 실행 20 에서 응답 속 원천 날짜·지명 0 ㉠ 확인 |
| MX | tool-builder mix + test-engineer | mix 역할 타입 대조의 하위 타입 허용(§8.1 — GA3) · 호환 시험 · rl `case` bucket 확인 · 〔보완 2 — D2-0557 ②〕 덧붙임 키 읽기(§10.1 mix 쪽 ⓐ~ⓕ) — 회차 정의는 geneval-production.md §9.1. 〔보완 2 — GA47〕 때 = **첫 지시학습 혼합 전**(지금 mix `sft`·`rl` 산출 0 — 그 전이면 호환 선언 없이 끝남) |
| BL | 조율자 | 실존 인물 차단 목록 파일(D2-0555 ① 출처) 짓기·sha 고정 — 첫 보기 전 |
| — | 사람·조율자 | 죄명 표 판정 → 파일럿 20 → 감사 → 대량 |

### 14.2 영향받는 것

- **types.toml**: 새 타입 `case_sft_jsonl` · `synthetic_sft_jsonl` 주석(family 에 `case`) — 구현 회차 1.
- **eval**: `gensheet` ④ 가 `casecheck` 의 기계 사본을 받음(geneval-production.md §4.2) · `gennear` 는 `near_sftgen`(하위 타입)·`near_rl` 로 이 도구 산출을 받음(역할 그대로 — FL-04 확인 시험).
- **mix**: 〔보완 — GA3〕 **코드 고침 필요**(회차 MX) — `sft`·`rl` 의 역할 타입 대조가 정확 일치라 하위 타입 `case_sft_jsonl` 을 거부함 ㉡ `sftmix.py`. 고친 뒤 `meta.context` 가 빈 꼴(`mode: none`)인 레코드에 근거를 붙이지 않는지 종단 시험. 몫 이름 `casegen` 은 〔보완 2 — D2-0557 ②〕 덧붙임 키로 경찰 몫(§10.1 — mix 가 새 잎을 읽음).
- **sftgen·qagen·rephrase·trainset·pbench**: 바꾸지 않음.

### 14.3 엔진 공백(구현 회차가 확인 — 엔진 §E9.9 후보)

① 자리가 조각이 아니라 **문서**(정제 문서 → 자리; `gen.chunk_sha256` 칸에 판결 본문 sha256) ② 두 생성 단계 + 앞 단계 글을 뒤 단계·판정 프롬프트로(sftgen §6.3 의 엔진 판 「앞 단계 글 되살리기」를 받음) ③ 문장 번호 → 인용 자르기(새 플러그인 — `record` 쪽) ④ 도구가 정한 가상화 표를 프롬프트로(`context` 플러그인) ⑤ run 끝 잘라내기(`after_run` 훅 — sftgen `sg.dedup` 이 쓰는 자리) ⑥ C2 고쳐 쓰기는 마지막 단계만(엔진 그대로 — 서류 쪽 판정 탈락은 고쳐 쓰지 않음) ⑦ 두 단계 묶음은 `forms` 열쇠를 두지 않음(엔진 공백 gc-7 ⓐ).

---

## 15. v1 · 선행 연구

- **v1(읽기만 — 시범 조사 §2·§12 가 읽은 자리)**: `dsm/pipeline/stages/s03_augment/_s03lib/casesynth.py`(슬롯 독립 생성·무작위 경합 33~48, 116~188 행대 ㉡) · 프롬프트 `f_statute_apply.yaml`·`f_fact_lookup.yaml`·`f_multihop.yaml`·`f_procedure_legality.yaml`. 가져온 것: 꼴 이름 일부(법 적용·절차 적법성), 「기록에 법조 칸」 결함을 뒤집은 정답 노출 검사. 버린 것: 사실을 지어내는 슬롯 합성(결함 73% ㉡ 시범 조사 §5)·무작위 경합·학습/평가 같은 틀·이름 무작위 조합(실존 공인 이름 11,202 ㉡).
- **선행 연구**(시범 조사 §8 인용 — 다시 조사하지 않음): CaseGen(arXiv 2502.17943 — 실제 판결 500건·전문가 주석, 문서 생성 과제) · LBOX OPEN(arXiv 2206.05224 — 실제 사실관계 → 법령 예측). 판결을 뼈대로 한 한국어 합성 기록의 결함률은 선행 연구 없음 — 이 도구의 멈출 기준 감사가 처음 잰다.

---

## 16. 보완 고침 목록(2026-11-20)

| 지적·결정 | 처리 | 절 |
|---|---|---|
| GA2 · D2-0555 | Q2-190·191 닫힘 — 값 30%·「3 중 2」·30자·차단 목록 출처 | §4.2·§5·§9·§13 |
| GA3 | mix 무변경 주장 바로잡음(회차 MX) · 빈 `meta.gen.evidence` 와 상속 requires 의 뜻 · family `case` 를 코드로 쥔 곳 | §8.1·§14 |
| GA13 | ④ 평가 대조 글 = 기록 + 발문 → B4 근접이 뜻을 가짐 | §11 |
| GA14 | 옮김 상한 기준 글 = 범죄사실 절 | §5.1 |
| GA15 | 기록 근거 하한 = 올림(문항 수 × 2/3) | §4.2·§5.2 |
| GA16 · D2-0556 ② | 멈출 기준 5 · 몫 이름 순서 → Q2-193 | §9·§10·§12·§13 |
| GA18 | 검사 사본 경계 `CaseView` · 죄명 표 사본·같은 판정 잎 | §5 |
| GA23 | 꼴 표지 `answer_fixed_by` · 강화학습은 코드 계산 정답만 | §6.2·§8.2 |

## 17. 보완 2 고침 목록(2026-11-20 — 재감사 GA35·GA39·GA47 · D2-0557 ②)

| 지적·결정 | 처리 | 절 |
|---|---|---|
| GA35 · D2-0557 ② | 경찰 몫 = 덧붙임 키 `sft.mix.police_share_extra_targets`(기존 목록 그대로 — 21 단계 낡음 없음), casegen 파라미터 `police_share_extra`, mix 쪽 ⓐ~ⓕ, Q2-193 닫힘 | §8.1·§9·§10·§10.1·§13·§14 |
| GA39 | 멈출 기준 5 의 집 = `casegen.defect_max_pct`(공용 객체에 칸을 더하지 않음 — 끝난 판정 비교 두 단계 보호) | §9·§12·§14 |
| GA47 | MX = 첫 지시학습 혼합 전 | §14.1 |

---

## 18. 구현 회차 CG1 — 구현 절(2026-11-20, tool-builder · 설계 범위 안의 결정은 장부 기록 대기)

> 이 절은 구현이 정한 것과 구현이 찾은 계약 질문만 적는다(계약 §1~§17 문안은 고치지 않음 — 질문은 아래 §18.4 로 보고). 수치: ㉠ = 이 회차가 잼.
>
> **사람 결정 D2-0561(2026-11-20)**: 이 갈래의 학습용·평가용 쓰임은 아직 정하지 않았다 — 구현 → 시범 생성(20 사건) → 평가 뒤 사람이 정한다. 그래서 이 회차는 구현과 시범 생성 준비까지만 하고,
> 계약에 있는 섞기 편입 자리(경찰 몫 덧붙임 키 §10.1·몫 이름 `casegen`·대량 `casegen_bulk`·`rl`)는 「결정 전」으로 읽는다: 시작 전 검사 `params.share_tags_known` 은 대량(`scope = all`)에서만 요구하고 시범(`pilot_only`)은 막지 않음,
> 레코드 꼴의 `share_tags` 칸은 계약 꼴 그대로 두되 시범 산출은 `gen.use = pilot_only` 라 섞기로 넘어가지 않음.

### 18.1 만든 것

- 도구 폴더 `tools/casegen`(엔진 §E4.6 의 파일): `pyproject.toml`·`README.md`·`tool.toml`(계약 판 1 — `generate`·`sheet`) · `src/pmodel_casegen/` — `params`(pydantic, `extra=forbid` 중첩까지 · `[parameters]` 는 `toolspec --write` 생성) · `judgment`(판결 절·해당 법조 `article-1`·값) ·
  `statute`(현행 조·개정 꼬리표) · `offense_table`(죄명 표 `offense-1` 40 행 — 데이터 모듈) · `forms`(`cg-forms-1` 19꼴 · `record_needed`·`answer_kind`·`answer_fixed_by`·`lookup`·`needs`) ·
  `skeleton`(자리 고르기 §4.1 · 뼈대 §4.2 · 가상화 · 꼴 배정) · `casecheck`(검사 모듈 정본 — 표준 라이브러리 + `offense_table` 만, eval 사본 경계 〔GA18〕) · `cgview`(모델 출력 → `CaseView` 어댑터 — 사본 밖) ·
  `cgtypes`·`plan`(자리·문장 번호·코드 정답) · `cgreq`·`cgchk`·`plugins*`(엔진 플러그인) · `review`(죄명 표 판정 관문) · `sheet`(`--frame offense_table`) · `checks`(precheck·postcheck) · `cli`·`units`·`fakecg`·`nearhash`·`reccheck` ·
  `_vendor/pmodel_gen`(엔진 **gc-13** 사본)·`_vendor/pmodel_verify`(vf-3)·`_vendor/manifest`·`keyindex` · `pack/`(묶음 `sft-case` 판 1 — 두 단계 render·questions + 판정 점검표 여덟 항목).
- 타입: `types.toml` 새 타입 `case_sft_jsonl`(is_a `synthetic_sft_jsonl` — checks `case.shape`, requires `case.evidence_rechecked`) · `synthetic_sft_jsonl` 주석 두 줄(family `case` · `sftrec.evidence_rechecked` 의 family = case 뜻 — 〔GA3〕).
- 엔진 gc-13(`packages/pmodel-gen` — 계약 §14.3 엔진 공백 ①·② 의 확인 결과): `GenTool.main_input`·`main_lineage`·`input_label`(주 입력이 조각이 아닌 문서 — 기본값이면 옛 동작) ·
  `steps[].text_json`(구조 출력의 글 칸이 목록·객체면 JSON 글로 — 선언한 단계만). `RELEASES.json` gc-13 행. 다른 도구 사본(qagen·sftgen gc-12, rephrase gc-11)은 건드리지 않음(뒤처짐 — 실패 아님).
- 저장소 배선(도구 등록): 루트 `pyproject.toml` 작업 공간 구성원 · `uv.lock`(새 구성원 행만 — 오프라인 잠금 제안본 그대로) · `frozen_sources.json`(manifest·keyindex 사본 해시) · `scripts/ci/ci.toml`(사본 머리·포맷 예외).
  config 실키·레시피 단계는 CG3(이 회차 밖).

### 18.2 설계 범위 안의 결정(장부 기록 대기)

1. **판결 죄명 = 원천 칸 `사건명`** 을 괄호 밖 「·」로 나눈 낱말 — 낱말마다 죄명 표 행(`case_names`)이 있고 그 행의 조가 해당 법조(`article-1` 열쇠)에 있어야 표에 있는 판결(`offense_unknown` 판정). 「부착명령」·「배상명령신청」 같은 부수 신청 낱말은 뺌.
2. **해당 법조 읽기**: 「범죄사실에 대한 해당법조」 머리(머리 줄에 이어 적은 조 포함)부터 양형·처분 머리(경합범가중·누범가중·몰수 …) 앞까지. 경합(제37조·제40조)·누범(제35조)·몰수 조는 「법령의 적용」 전체에서.
   법령 이름은 법령 정제의 이름 표로 풀고(「각형법」→형법, 검증기가 「및」에서 자른 「정보보호등에관한법률」→ 꼬리가 하나뿐인 정식 이름, 「경합범이므로 같은 법」→ 앞 법령), 「구 ○○법」·「(…개정되기 전의 것)」이 붙은 법령은 그 판결 안에서 구법.
3. **개정 꼬리표 = 법령 정제 문서의 `metadata.amend_tags`**(정제가 본문에서 떼어 메타로 옮긴 원천 표기 — ㉠ law-clean 5d7fc3014a2d 형법 355 줄. 본문 `<개정 …>` 은 정제 뒤 0 개). 조 열쇠 = anchor 첫 낱말. 부칙 문서(`doc_kind` `*_addenda`)는 조 글의 정본에서 뺌.
4. **소추조건 표지는 죄명 표 행의 `prosecution` 칸**(종류·조·현행 조문 구절 — 구절은 시작 전 검사가 현행 본문에서 확인). 판결 글에서 「반의사불벌」을 찾는 휴리스틱 대신 표 행과 현행 조문으로(§18.4 C).
5. **꼴 표지**: 계약 §6.2 의 고정 갈래 목록에 없는 두 꼴 — 죄수 = skeleton(법령의 적용 경합 표지로 계산), 금액의 뜻 = judgment. `record_needed` 는 기록 사실이 정답을 정하는 13꼴 참, 법 분류 6꼴(죄명·조문·소추조건·체포 요건·죄수·몰수) 거짓.
6. **꼴 배정**: 꼴 수 n = sha256 순 [3, 5], 재료가 모자라면 줄임(최소 3). 기록 필요 꼴 ≥ 올림(n × 2/3) 을 먼저 고르고 나머지를 sha256 순으로, 기록 찾기 꼴 ≤ 1. 배정할 꼴이 없으면(죄명 조가 모두 구법·현행에 없음) `old_law_only` 로 셈.
7. **법정형 장기**: 채택 행 모두의 `max_years` 가 있고 그 조가 구법·개정 뒤가 아닐 때만(가장 큰 값과 그 구절). 항마다 장기가 달라 하나로 못 정하는 행(명예훼손·음주운전 등)은 null — 체포 요건 꼴 없음, 기록의 「긴급체포」는 확인 못 함으로 탈락.
8. **가상화**: 역할 = 범죄사실의 「피고인」·「피고인 N」·「공소외 N」·「피해자」 + 덧 인물 둘(담당 경찰관·참고인). 이름 후보에서 차단 목록·원천 판결에 나오는 글(성명·이름 두 글자)·같은 사건 이름을 건넘.
   장소 = 가상 지명 표에서 원천 글에 시·도·시·군·구 이름이 나오지 않는 것. 날짜 폭이 2년을 넘으면(전과·앞선 경위) **가장 늦은 날짜를 2025 로**(미래 날짜 없음 — measure `casegen.date_span_over`).
9. **원천 조각(K2)**: 가상 지명 표의 행정구역 이름과 그 뒤에 이어 적힌 하위 구역·도로 · 기관·시설 이름(경찰서·법원·역·병원 …) · 「주식회사 ○○」 · 사건번호. 시범 검사기의 멈춤 낱말 목록 대신 표에 기댐(「따르면」·「살펴보면」 오탐 0 — ㉠ 건조 실행).
   판결 관여자 이름 = 판사 서명 줄 + 검사·변호인 절의 세 글자(첫 글자가 흔한 성). 판사 서명 줄은 모델에게 주는 원천 문장에서 뺌.
10. **기록 속 사람 이름 탐지(K1)**: 「성명:」·「이름:」 칸 + 가상 이름 표의 성 + 이름 꼴. 역할 낱말 뒤 아무 낱말을 이름으로 보지 않음(오탐).
11. **문항 단계 = 한 번 호출에 문항 전부**(구조 출력 목록 — 엔진 gc-13 `text_json`), 판정 = 사건 단위 한 번. 문항 층 검사에 하나라도 걸리면 사건 전체가 C1 고쳐 쓰기(한 번) — 문항 단위로 내리는 것은 run 끝(`cg.dedup`·`cg.length_balance`) 뿐이고, 그 뒤 기록 근거 비율이 깨지면 사건의 나머지도 내림(`cg.record_ratio`).
12. **금액 계산 꼴이면 합계 금액을 기록에 쓰지 않게 지시**(정답 노출 K6 — 가짜 엔진 종단에서 잡힘).
13. **설정 파일 경로 기준 = 실행 위치**(가상 표·차단 목록·죄명 표 판정 파일 — trainset 판정 파일·eval formcheck 양식과 같은 규칙, `pmodel` 은 저장소 뿌리에서 돎). sha256 은 `sha256:<16진>`(정제 대응표 꼴), 판정 파일 sha 는 16진만(trainset 꼴).
14. **가상 표 파라미터 두 칸**(`surrogate_names`·`surrogate_regions` — 계약 §9 의 `surrogate_tables{names, regions}`): 공용 `toolspec` 생성기가 객체 안 객체를 표로 못 씀 → 펼침(뜻 같음).
15. **표본(`limit`)** = 자리 id sha256(`cg-limit:<seed>:<id>`) 순 앞 N(법원·연도 몰림 방지). 장부는 표본이면 고른 자리만, 전체면 입력 판결 전부.
16. **measure `casegen.checks`** 는 엔진 공통 셈 `{run, failed}`(계약 §10 의 fired = run). 엔진 공통 measure 가 tool 훅 뒤에 덮어 써 도구가 이름을 바꾸지 못함.

### 18.2a data-engineer 건조 실행 검증 뒤 고친 것(같은 회차)

자리 200 전수 기계 대조 + 표본 20 눈 대조(data-engineer — 스크립트 `scripts/research/2026-11-20_casegen_cg1/`, 출력 `work/research/2026-11-20_casegen_cg1/`)에서 나온 지적 가운데 1~7 을 반영:
① 누범 기준일 — 해를 생략한 「같은 해 M. D.」는 앞 날짜의 해, 가석방기간 경과·잔형기 면제도 종료, 구속취소·보석 석방은 아님, 여러 건이면 가장 늦은 날(17 가운데 3 틀림) ·
② 「원심 판시와 같으므로 인용」을 범죄사실 절 전체에서(첫 400자 제한이 절 끝 인용 11/200 을 놓침) · ③ 구법 표지는 「구 ○○법(…) 제N조」로 직접 인용된 조만, 괄호에 「이하 같다」면 그 법령 전체(형법 다른 조까지 빼던 것 6/10) ·
④ 합계 금액은 앞선 금액 2~6개의 부분합과 같을 때만(42/66 이 기록으로 안 풀리는 합계) · ⑤ 금액 규칙 — 「N원인 것처럼」·천억·백억 단위(판결·검사 모듈 같은 규칙) ·
⑥ 원천 조각 — 흔한 낱말(…내역·…용역·조사 꼬리·일반 명사·일반 기관) 빼고 광역 약칭(「서울 마포구」의 서울)·본문의 사건번호(병합·1심) 더함 · ⑦ 관여자 이름은 「…주장에 대한 판단」 절을 보지 않음.
반영 뒤 ㉠: 인용만 160 → 244 · 구법만 75 → 26 · 표에 없는 죄 1,354 → 1,329 · **자리 200 → 190** · 합계 금액 재료 66 → 26 · 누범 재료 13 → 12.
남은 지적(이 회차에서 안 고침 — 다음 회차 후보): 2음절·4음절 관여자 이름 놓침 10 · 「공소외 회사·정당」을 사람 역할로 잡음 21 자리 · 피해자 종류 우선순위(개인 > 법인)로 회사 피해자 27 자리가 개인 ·
범죄사실 날짜에 전과·인용 판례 날짜가 섞임(해 이동 폭) · 범위꼴 날짜(「2009. 2-3월」) · `forms.LAW_TIME_FORMS` 상수는 문서용(배정은 재료 표지로 막음).

### 18.3 v1 에서 가져온 것 · 버린 것(port-from-v1 — `dsm/pipeline/stages/s03_augment/_s03lib/casesynth.py` 읽기만)

- 가져온 것: `verify()` 의 「서류가 아닌 것」 거름 둘 — 거절문(엔진 내장 `c1.refusal`)·「미기재」 3곳 이상 빈 서식(`cg.k0_shape`, v1 D-0650 실측 12.26%) · 송치 서류의 「적용법조」 칸이 정답을 흘린 사고(D-0661 — `cg.k0_shape`·`cg.k6_leak`) · 「정답이 먼저」 원칙은 코드 정답(`answer_fixed_by = skeleton`)으로.
- 버린 것: 죄명과 따로 뽑는 슬롯·무작위 경합(결함 원인 1·2) · 순우리말 이름 조합(실존 인명 대조 없음 — 원인 5) · 렌더 검사가 슬롯 표면형만 보던 자기 확인(원인 3) · 학습·평가 공유 틀(원인 4) · 장부 상태 전이.
- 시범 검사기(`work/casesynth-trial/check.py`, 읽기만)에서 옮김: K0~K7 → §5 검사 id. 바꾼 것: K2 연속 일치 상한 80 → 30(D2-0555 ①)·기준 글 범죄사실 절(〔GA14〕) · 원천 지명 멈춤 낱말 목록 → 지명 표 · 근거 인용을 글 대조에서 좌표 대조로(도구가 자름).

### 18.4 계약 질문(보고 — 고치지 않음)

- **A. 풀이 인용이 판결 범죄사실 원문을 학습 레코드에 그대로 넣음**: 근거 번호 J 가 범죄사실 문장을 가리키면 도우미 턴에 원천 날짜·지명(「2015. 3. 2. 서울특별시 서초구 …」)이 가상화된 기록 옆에 그대로 실린다 ㉠ 가짜 엔진 종단 표본. K2(원천 조각)·옮김 상한(30자)은 「기록」만 본다(§5.1). 선택지: (가) J 번호를 법령의 적용·판단 절에만 붙이고 범죄사실은 기록(R)으로만 인용 (나) K2·옮김 상한을 도우미 턴에도 적용 (다) 지금대로.
- **B. 죄명 표 행 꼴에 칸 둘을 더함**(`case_names`·`prosecution` — §4.3 행 꼴 밖). 판결 죄명 대조와 소추조건 구절 확인에 필요. 계약 문안에 더할지.
- **C. 소추조건 표지의 출처**: §4.2 는 「판결에서 뽑음」인데 판결이 처벌불원을 적는 일은 드물어 표 행·현행 조문으로 정함(§18.2 4).
- **D. 꼴 둘(죄수·금액의 뜻)의 `answer_fixed_by`** 가 §6.2 목록에 없음 — §18.2 5 로 정함.
- **E. 죄명 표 덮음**: 첫 판 40 행이 후보 1,555 판결 가운데 201(12.9%) ㉠ 만 덮음(성범죄·선거·조세·증권·아동은 넣지 않음). 사건명 낱말이 하나라도 표 밖이면 그 판결 전체를 뺌. 표를 넓힐 범위는 두 에이전트 판정 회차와 함께.
- **F. 개정 뒤 조문**: 형법 조 대부분에 2020-12-08 일부개정(한글화) 꼬리표가 있어 그 전 선고 판결의 형법 조는 `revised_since` — 법정형·소추조건 꼴이 거의 배정되지 않음. 계약 문안 그대로 집행(보수 쪽) — ㉠ 자리 190 가운데 96 이 개정 뒤 조를 가짐, 배정된 체포 요건 꼴 19·소추조건 꼴 3. 꼬리표의 개정 종류(전문·제목·자구)를 가릴지.
- **G. 2026 기준 날짜**: 해 이동 목표 2023~2025(시범 조사 §3.2) — 오늘(2026-11) 기준 「최근 3년」이면 2024~2026 이 맞을 수 있음.

### 18.5 시험 · 건조 실행(㉠)

- 도구 시험 76 건 통과(`tools/casegen/tests` — 검사 모듈 음성 대조 27 · 가짜 끝점 종단 24 · 시트·뼈대 16 · 묶음 선언·파라미터 읽기 감시 7 · 근접 대조 규칙 고정 2). 음성 대조: 시범 8종 8/8 · 이 판의 넷과 구법·개정 뒤·정답 노출·보기 규칙 등 15/15 를 해당 검사 id 가 잡음, 깨끗한 사건은 모든 검사 통과(양성 대조).
  종단: 서류·문항 결함 손잡이 12 개마다 그 단위만 그 검사로 탈락 · 정답이 늘 가장 긴 보기인 run 을 상한 안으로 내림 · 서류 쪽 판정 탈락은 고쳐 쓰지 않음 · 판정 파일 없음 → 전부 미채택(멈추지 않음) · 시작 전 거부 6 갈래 · 일부러 죽였다 이어 하기(부분 산출 캐시).
- 엔진 시험 177 통과(gc-13 새 시험 4 포함 — 목록 글 칸 없이는 옛 동작대로 `c1.form_parse`). 느린 재생 동등성 시험 qagen 1 건 실패는 이 회차와 무관(qagen 코드·사본 무변경 — 기준 장부와 지금 판정 판 차이).
- 건조 실행(실데이터 읽기만 — 판례 정제 202ba460530d·법령 정제 5d7fc3014a2d·보존 목록 a2c512702d56·차단목록 c071258a33a6·근접 색인 7c231ef9215f, 그림자 출력 루트, 원격 0):
  입력 판결 121,708 → 형사 아님 100,608 · 범죄사실 없음 16,643 · 보존 1,923 · 짧음 703 · 인용 244 · 법령의 적용 없음 42 · 구법만 26 · 표에 없는 죄 1,329 → **자리 190**(죄명 표 「전부 채택」 흉내 — 실제 채택은 두 판정 회차; §18.2a 고침 뒤).
  자리당 꼴 3·4·5 = 72·63·55, 꼴 19 모두 배정됨(증거 평가 119 … 자백 감면 1). `generate --limit 20`(가짜 엔진, §18.2a 고침·약칭 시·도 회피 뒤): 20 가운데 19 채택(1 은 가짜 응답의 보기 포함 관계로 `cg.options`), 레코드 75, 사후 검사 통과, 생성 약 50 초·최대 메모리 약 300 MB(자리 계획에 판례 정제 전부를 한 번 흘려 읽음 — 사후 검사가 산출 둘에서 다시 지어 전체 약 160 초). 고치는 중 건조 실행이 잡은 결함 하나: 원천이 「서울 마포구」처럼 약칭으로 적으면 가상 지명에 서울특별시가 골라져 K2 에 걸림 → 약칭 시·도 회피.


---

## 19. 구현 회차 CG2 — 구현 절(2026-11-21, tool-builder · 설계 범위 안의 결정은 장부 기록 대기)

> 계약 §1~§17 문안은 고치지 않는다(질문은 §19.4). 사람 결정 D2-0561 그대로 — 이 회차는 구현만, 대량 생산·섞기 편입 없음. 수치: ㉠ = 이 회차가 잼.

### 19.1 만든 것

- **`sheet --frame first_look`**(`src/pmodel_casegen/firstlook.py`·`sheet.py`): 입력 `records`(generate 산출 하나)·`ledger`(같은 run 단위 장부)·`prec`·`statute`. 행 종류 넷 — `accepted`(채택 문항 = 레코드 하나)·`dropped`(판정 통과 뒤 run 끝에 내린 문항 — `cg.dedup`·`cg.length_balance`·`cg.record_ratio`)·`rejected_c1`·`rejected_c2`(사건째 탈락). 행마다 판결 범죄사실·법령의 적용 원문(판사 서명 줄 뺌)·기록·질문·응답·바꾼 사실(도구 몫·모델 몫)·탈락 이유. 열쇠(`key`)는 단위 상태·마지막 시도 C1·판정 결과·뼈대 정답·모델 정답. 양식은 죄명 표 시트와 같은 판정 줄(열쇠 일곱).
- **`rl`**(`src/pmodel_casegen/rltasks.py`): 판정 통과 레코드(여럿) → `rl_tasks`. 대상 = `answer_fixed_by = skeleton` ∧ 답 꼴 short·set·date·amount(지금 꼴 목록에선 조문 집합 둘·날짜 하나·금액 둘). postcheck = 타입 checks·requires 전수 + `cg.rl_gold_from_skeleton`·`cg.rl_chance_below`·`cg.rl_from_records`.
- **판정 점검표 판 2**(묶음 `sft-case` 판 2 · `cj-base` skill 판 2): 아홉째 항목 `record_used`(「기록 필요」 문항이 질문·보기만으로 풀리면 거짓) + 이유 코드 `record_not_needed`(문항 쪽 — C2 고쳐 쓰기 대상). 판정 칸 문항 보기에 「(기록 필요)」 표지.
- **정답 위치 섞기**(`cgchk.shuffle_choice` — 계약 §5.2 `cg.length_balance` 행 「정답 위치는 레코드를 지을 때 seed 로 섞음」이 CG1 에서 빠져 있었음): 객관식 4지의 보기 순서를 sha256(`cg-pos:<seed>:<사건>:<문항>:<보기>`) 순으로, 풀이의 원문자 ①~④ 를 **번호를 풀기 전** 모델 글에서 옮긴 뒤 근거 번호를 다시 품(도구가 자른 법령 인용 속 항 번호 ①② 는 그대로). 풀이가 「보기 2」·「3번」·「제N조①」처럼 숫자로 보기를 가리키면 섞지 않음. 문항 skill(`cg-questions` 판 2)에 「보기는 ①~④ 로만 가리킴」 지시.
- **레코드 칸 `meta.case.gold`**: skeleton 꼴 = 자리 계획의 뼈대 정답(`{kind, …}`), judgment 꼴 = null. generate 사후 검사 `cg.recheck` 가 입력에서 다시 지은 뼈대 정답과 대조.
- tool.toml: 명령 `rl` · 소비 역할 `records`(many)·`ledger`·`verifier` · 산출 역할 `tasks`(rl_tasks) · 시트 parents 에 `records`·`ledger`·`prec`(선택) · precheck 항목 넷(`inputs.same_run`·`inputs.ledger_plan`·`inputs.verifier_bundle`·`inputs.records_use`) · measure `casegen.rl` · check_prefixes `reward`.

### 19.2 설계 범위 안의 결정(장부 기록 대기)

1. **첫 보기 행 단위**: 채택·내림은 문항마다, 사건째 탈락은 사건마다 한 행. `counts` 대응 — accepted → accepted, dropped·rejected_c1 → rejected_c1(결정 검사 몫), rejected_c2 → rejected_c2, corrupted = 0. 생성 실패(gen_failed — 글 없음)·건너뜀 자리는 행 없이 measure `casegen.sheet_rows{gen_failed, skipped}` 로 셈.
2. **탈락 사건의 글** = 장부 그 단계 마지막 시도의 호출 기록 응답(구조 출력 `record`·`questions` 칸)에서 다시 읽음. **자리**(뼈대·문장 번호)는 records 의 resolved_config(그 generate 파라미터)로 장부의 판결만 다시 지어 장부 배정 지문(`assignment_sha256`)과 맞춤 — 다르면 `inputs.ledger_plan`(설정 파일·입력이 그 run 과 다름).
3. **한 run 맞물림** `inputs.same_run`: prec·statute content_id = records 의 parent · ledger 의 prec parent 같음 · ledger 이름 = records 이름 + 「-units」(엔진 형제 장부 규칙) · 장부 generated piece_ids = 레코드 id. 보존 목록은 역할을 더하지 않고 records 의 parent 를 출력 루트에서 찾음.
   - 〔2026-11-22 고침〕 이름 같음 규칙이 레시피 each_model 이름(`casegen-first-look.<모델>` · `casegen-first-look-units.<모델>` — 「-units」가 모델 접미 앞)을 거부해 실제 첫 보기 쌍이 시작 전에 막혔다(`input_invalid`). 형제 판정을 manifest 로 바꿈(`firstlook.sibling_mismatch`): 두 산출의 `params_hash`(비면 거부)·`producer`(도구·엔진 판 전부)가 같고, 장부 이름은 records 이름 끝 또는 모델 접미(`.`) 앞에 「-units」를 붙인 꼴. run 마다 다른 증거는 위 piece_ids 대조가 그대로 맡음. 실제 쌍(records `23ead06d7fb5` · ledger `ac58b2be1548`)으로 그림자 출력 루트에서 시트 생성 확인 ㉠(행 41 — accepted 17 · dropped 12 · rejected_c1 10 · rejected_c2 2), 다른 run 장부 짝은 거부(시험).
4. **시트의 `limit`** = 표본 표지(행을 줄이지 않음 — 표본 generate 산출을 읽으려면 붙임, offense_table 틀은 CG1 그대로 limit 을 정체성에 넣지 않음).
5. **rl 보상 정답** `expected` = `meta.case.gold` 를 검증기 꼴로 — 조문 집합 `set-f1-1{item: article}`(「법령 이름 제N조」 목록) · 날짜 `exact-1{norm: date}`(ISO) · 금액 `exact-1{norm: number}`(「N원」 — 단위 없는 「1,500,000」은 검증기가 다르게 읽음 ㉠). 모델 답(`meta.case.answer`)은 쓰지 않음.
6. **우연 정답률**: 조문 집합 = 「가장 흔한 집합을 늘 답함」 기대 F1(trainset `set_chance` 의 기계 사본 — 꼴마다 한 값), 날짜·금액 = **기록 베끼기 확률**(과제마다 — 정답 값이 기록에 있으면 1 ÷ 기록 속 서로 다른 그 꼴 값 수, 없으면 0. 상수 전략 몫은 trainset `CHANCE_OPEN` = 0 이지만 금액 찾기처럼 기록에 후보가 한둘뿐이면 베끼기만으로 맞음 — data-engineer 검증 ★3). **chance ≥ 0.25 면 뺌**(`dropped{chance_too_high}` — 조문 집합은 꼴째, 날짜·금액은 과제마다) — mix 는 넘는 과제를 입력 결함으로 거부(`rlmix.RL_CHANCE_MAX`)하므로.
7. **법령 이름에 「및」·「또는」이 든 조문 집합 과제는 뺌**(`dropped{verifier_law_name}`) — 검증기 `article-1` 이 띄어 쓴 「정보통신망 이용촉진 및 정보보호 …」를 「및」에서 잘라 맞게 답해도 F1 0.5 ㉠.
8. **시범분 막기** `inputs.records_use`: 레코드가 `gen.use = pilot_only` 면 rl 도 `--limit`(표본)으로만 — 표본 산출은 전체 실행의 입력이 못 되므로 시범분이 혼합 강화학습으로 넘어가지 않음. rl `limit` = 대상 과제 sha256(`cg-rl:<seed>:<id>`) 순 앞 N.
9. **rl 의 split.* 재셈 재료** = records 의 parent 보존 목록·차단목록(출력 루트에서 찾음 — 역할을 더하지 않음). 차단목록 대조는 질문 줄기와 사용자 턴 전체 둘 다.
10. **정답 위치 섞기·판정 항목 record_used** — §19.1. 섞지 않는 풀이 = 「보기 N」·「N번」·순서 낱말(「두 번째」·「둘째」·「마지막 보기」)·「(N)」·「제N조①」(data-engineer 검증 ★2 로 순서 낱말·괄호 숫자를 더함).
11. **섞기 정합 사후 검사**(data-engineer 검증 ★1 — 정답 보기 글 맞바꿈·답 줄 원문자 바꿈이 content_id 를 맞춘 사본에서 통과했음): `cg.recheck` 가 장부 마지막 문항 시도의 모델 응답(보기·정답 번호·풀이)에서 정답 위치 섞기·근거 풀이·답 줄까지 다시 지어 레코드 user·assistant 글·`meta.case.options`·`answer` 와 대조. 두 변조 모두 이제 FAIL ㉠.

### 19.3 v1 결함·시범 약점 반영 확인(시범 조사 §2·§4.4·§7 대조)

| 결함·약점 | 장치(결정 검사 · 판정) | 상태 |
|---|---|---|
| v1 ① 슬롯 독립(재산범죄 아닌 피해금액·피해자 없는 고소장·요건 안 되는 긴급체포) | `cg.k3_consistency` · 판정 `legal_valid` | CG1 |
| v1 ② 무작위 경합 | 뼈대 죄수 = 판결 「법령의 적용」 · 꼴 `concurrence` 정답 skeleton | CG1 |
| v1 ③ 지어낸 사실·자기 확인 | 근거 = 원천 좌표(도구가 자름) `cg.k5_basis` · `cg.k8_changes` · 판정 `rationale_ok` | CG1 |
| v1 ④ 학습·평가 틀 공유 | `cg.forms_distinct`·`cg.dedup`·`cg.eval_match`·`cg.eval_near` · 원천 판결 가름 | CG1 |
| v1 ⑤ 실존 인명 | 차단 목록 `cg.k1_names`(BL 회차 파일) | CG1 |
| v1 덧 적용법조 칸 | `cg.k0_shape`·`cg.k6_leak` | CG1 |
| 시범 「정답이 가장 긴 보기」 20/28 | `cg.length_balance`(≤ 0.30) + **정답 위치 섞기**(CG1 에서 빠짐 → 이 회차) | CG2 보완 |
| 시범 「기록 없이 풀림」(B5) | `cg.record_needed`(근거에 기록 문장 — 형식) + **판정 `record_used`**(뜻 — 이 회차) | CG2 보완 |
| 시범 「원천과 다른 사실 변경 미표시」(C07) | `cg.k8_changes` 선언 없는 값 바꿈 · 판정 `changes_harmless` | CG1 |

### 19.4 계약 질문(보고 — 고치지 않음)

- **H.** §7 판정 이유 닫힌 목록에 `record_not_needed`(점검 항목 `record_used`)를 더함 — 계약 문안에 반영할지.
- **I.** §8.1 `meta.case` 칸 목록 밖 칸: 이 회차 `gold`, CG1 의 `answer_fixed_by`·`additions`·`documents`·`answer`·`options`. 계약 목록을 구현 칸에 맞출지.
- **J.** §3 `rl` 의 소비 역할에 보존 목록·차단목록이 없어 rl_tasks requires(`split.*`)를 records 의 parent 에서 찾아 셈 — 역할로 둘지.
- **K.** §8.2 에 없는 규칙 셋: chance ≥ 0.25 빼기(mix 문턱), 「및」 법령 이름 빼기(검증기 한계), 날짜·금액 chance = 기록 베끼기 확률(§8.2 는 「최선 상수 전략」 — 베끼기는 상수 전략이 아니나 보상 문턱을 피하는 구멍이라 더 보수 쪽으로 셈). 계약 §5.2 에 섞기 정합 재계산 규칙이 없음(19.2 11).
- **L.** tool.toml `prec`·`records` 는 `required = false`(명령마다 필수가 달라 precheck 가 집행) — 소비 선언에 명령별 필수 표지가 없음.
- 〔CG3 처리: H~L 은 §20.2 8 · A 는 사람 결정 D2-0602 로 (가) 확정 — §6 인용 좌표·회차 CG4〕
- **A(CG1 질문 그대로 — 더 무거워짐).** 풀이 인용이 판결 범죄사실 원문(원천 날짜·지명·「공소외 1 주식회사」)을 학습 레코드 응답에 그대로 싣는다 ㉠ 건조 실행 표본. 첫 보기 전에 정할 것을 추천 — 추천 (가) J 번호를 법령의 적용·판단 절에만 붙이고 범죄사실은 기록(R)으로만 인용(이유: 가상화한 기록과 실명 원천이 한 레코드에 같이 실리면 가상화가 무너짐).

### 19.5 죄명 표 확장 제안(제안만 — 표는 고치지 않음 · 스크립트 `scripts/research/2026-11-21_casegen_cg2/offense_expand.py`, 출력 `work/research/2026-11-21_casegen_cg2/`)

㉠ 판례 정제 202ba460530d · 법령 정제 5d7fc3014a2d · 보존 목록 a2c512702d56, CG1 자리 고르기와 같은 함수:
- 후보 판결 1,521(형사·보존 아님·범죄사실 250자 이상·인용만 아님·법령의 적용 있음·구법만 아님) 가운데 **지금 표 40 행이 덮는 판결 192(12.6%)**. 죄명 낱말이 둘 이상인 판결이 844(55%) — 판결의 모든 낱말이 표에 있어야 덮이므로 행을 늘려도 덮음이 천천히 오름.
- 탐욕 확장(제외 범주 유지): +10 행 255 · +20 행 293 · +40 행 346 · +60 행 385(25.3%). 제외 범주 해제: +40 행 389 · +60 행 435(28.6%). 제외 범주 표 밖 낱말 빈도: 성범죄 195 · 선거 110 · 조세 108 · 증권 70 · 아동 60.
- **시범 20 사건의 다양성**(자리 id sha256 순 앞 20 — generate `--limit` 규칙 흉내): 지금 표 = 죄명 낱말 22 · 조 18 · 최다 「사기」 5/20 · 재산범죄 몫 0.60. 경찰 실무 16 행 더함 = 24 · 20 · 4/20 · 0.55. +40 행 = 25 · 21 · 3/20 · 0.50. **지금 표로도 20 사건의 다양성은 충분**하고, 넓힘의 이득은 대량 생산의 자리 수(192 → 258~346)에 있음.
- 사본 시트 `offense_table_proposal.jsonl` — 탐욕 순서 앞 40 행(제외 범주 유지): 죄명·제안 조(그 낱말 하나만 있는 판결에서 가장 흔한 해당 조 — 「X법위반」은 X법 조만, 형법 죄명은 각칙 조만)·현행 조 글·법정형 구절 후보(「N년 이하의 징역」 첫 구절 — 18 행은 후보 없음, 6 행은 현행 조를 못 찾음)·빈도·새로 덮는 수·tier(A = 경찰 실무 16 행). 피해자 종류·재산범죄·결론 민감 칸·소추조건은 비움(두 판정자가 현행 조문과 대조해 채움).

### 19.6 시험 · 건조 실행(㉠)

- data-engineer 독립 검증(스크립트 `scripts/research/2026-11-21_casegen_cg2/de_*.py`, 출력 `work/research/2026-11-21_casegen_cg2/de/`): 첫 보기 대사·탈락 행·서명 줄·섞기 순열(62/62 독립 재계산 일치)·rl 수지(75 = 과제 6 + 뺀 69) PASS, 음성 대조 13 가운데 11 FAIL 포착 → 못 잡은 둘(섞기 정합)은 19.2 11 로 고쳐 FAIL ㉠. 못 본 것: dropped·rejected_c2·gen_failed 경로(건조 실행에 없음 — 가짜 끝점 시험으로만).
- 도구 시험 85 통과(CG1 76 + 이 회차 9 — 첫 보기 종단·내림 행·run 맞물림 거부·rl 종단과 음성 대조(expected 를 바꾸면 `cg.rl_gold_from_skeleton`·`cg.rl_from_records`)·시범분 rl 거부·우연 정답률/법령 이름 빼기·정답 위치 섞기·판정 `record_not_needed` 고쳐 쓰기 갈래). CG1 시험 하나(`frame = first_look` 이 미구현이라던 시험)는 `new` 틀로 바꿈. 계약 시험(도구·타입·구조) 164 통과.
- 건조 실행(실데이터 읽기만 — 그림자 출력 루트, 가짜 엔진, 원격 0, 차단 목록은 지어낸 이름 둘·죄명 표 판정은 「전부 채택」 흉내): `generate --limit 20` 142 초 → 채택 19 사건·레코드 75 · `sheet --frame first_look` 20 초 → 행 76(accepted 75 · rejected_c1 1) · `rl --limit` 3 초 → 과제 3(금액 찾기 2 · 누범 날짜 1). 조문 집합 꼴 apply_article 7 과제는 chance 0.357 ≥ 0.25 로 빠짐(사기 조가 몰림), 금액 찾기 5 가운데 3 은 기록 속 금액이 1~2 개라 베끼기 확률 ≥ 0.25 로 빠짐(19.2 6 — 고치기 전엔 6 과제). 정답 위치 분포 ①20 ②17 ③15 ④10(가짜 엔진 응답 위에서).


---

## 20. 배선 회차 CG3 — 계약 절(2026-11-21, contract-designer · 설계 범위 안의 결정은 장부 기록 대기)

> 사람 결정 D2-0561 그대로 — **시범 20 사건만** 배선한다. 대량(`casegen_bulk`)·강화학습 과제(`casegen_rl`)·섞기 편입(경찰 몫 덧붙임 키 `sft.mix.police_share_extra_targets` 실키)은 쓰임 결정 뒤(레시피 주석 초안만). 사람 결정 **D2-0602**: 계약 질문 A 는 추천안으로 확정(풀이의 판결 근거 인용은 법령의 적용·판단 절에만, 범죄사실은 가상화한 기록으로만 — §6 인용 좌표, 구현 = 회차 CG4) · 죄명 표는 시범에 지금 40 행, 대량 전 경찰 실무 16 행을 두 판정(§19.5 사본 시트 — 표는 이 회차가 고치지 않음). 수치: ㉠ = 이 회차가 잼.

### 20.1 배선한 것

- **레시피 세 단계**(§12 표): `casegen_offense_sheet`(sheet — 틀 `offense_table`) · `casegen_first_look`(generate — `limit` = `casegen.first_look_units`, each_model `synth.generation.gen_models`, 네트워크) · `casegen_first_look_sheet`(sheet — 틀 `first_look`). 대량·rl 은 주석 초안.
- **config 실키**: `casegen.{min_facts_chars, questions_per_case, forms, offense_table_review, first_look_units, sheet_frames}`(`config/casegen.yaml`) · `synth.case_application.{name_blocklist, copy_max_chars, record_evidence_min}` · `synth.generated_mcq.longest_option_max`(`config/synth.yaml` — eval `gensheet` ④ 와 같은 잎, 「먼저 오는 쪽이 넣음」에 따라 이 회차가 넣음). 값은 계약 §9 그대로(사람 결정 D2-0555 ① — 0.30 · 「3 중 2」 · 30자). `name_blocklist` = `{path: null, sha256: null}`(BL 회차가 파일·sha 를 적음 — 그 전에는 첫 보기가 시작 전 거부) · `offense_table_review` = `{filled_path: null, filled_sha256: null, judges: 2}`(두 판정 파일 자리 — 지금 40 행 시트로 판정).
- 주석 결정값 그대로(읽는 run 없음 — GE95 선례): `casegen.bulk_enabled`·`casegen.defect_max_pct`. 덧붙임 키 `sft.mix.police_share_extra_targets` 도 주석 그대로(D2-0561 — mix 잎 표 C7a 는 이미 선언, 키가 없으면 빈 목록).
- `compute.network_stages` 에 `casegen_first_look`(우리 끝점만 — 상시 승인 2026-11-14).
- 흐름 `recipes/police/flows/research.yaml` 에 세 단계(sftgen_first_look 뒤 — `pmodel decide`·`show` 가 흐름 단계만 훑음).
- 설정 나누기 시험의 선언 집합(`packages/pmodel-testing/tests/test_p1_close_te.py` `NEW_KEYS_SINCE_BASE`)에 새 키 셋 줄(`casegen`·`synth.case_application`·`synth.generated_mcq` — 잎은 키 하나로 접힘).

### 20.2 설계 범위 안의 결정(장부 기록 대기)

1. **첫 보기를 단계 둘로 나눔**(`generate` 단계 + `sheet` 단계) — spine 단계 = 명령 하나(레시피 `command` 는 단계 칸, run 칸 아님)라 §12 초안의 「generate + sheet 한 단계」는 쓸 수 없음.
2. **첫 보기 generate 의 `limit` 은 설정으로 고정**(`--limit` 없이 돌려도 20) — 자리 190 ㉡ §18.5 전부를 실수로 생성하지 않게. sftgen_first_look 선례. 산출은 `gen.use = pilot_only`(표본).
3. **첫 보기 시트는 `pmodel run casegen_first_look_sheet --limit 20` 으로**: 입력이 표본 산출이고 spine 은 명령 줄 표본 인자(`--limit`)가 있을 때만 run 을 표본 소비자로 본다(`recipe.plan_stage` `consumer_is_sample`) — 설정의 `limit` 으로는 안 됨. 시트의 `limit` 은 표본 표지(행을 줄이지 않음 — §19.2 4). `--limit` 없이 계획하면 `input_is_sample` 로 막힘(옳은 거부).
4. **입력 판 고정**: `precedent-clean@v13`·`law-clean@v14`(지금 승인 판 ㉠ `_aliases.json` — CG1·CG2 건조 실행과 같은 판) · 보존 셋 v0.1 `@v2` 셋(sftgen·trainset 과 같은 판). 첫 보기 시트의 `records`·`ledger` = `casegen-first-look(-units).qwen3-5-122b-a10b@v1` — 표본 산출은 승인 별칭이 없어 판 번호로 고정(첫 산출 = v1). 첫 보기를 다시 돌리면 두 판 번호를 함께 고친다.
5. **시트 틀은 키로**(`casegen.sheet_frames`) — 레시피 run 에 리터럴 자리가 없음(trainset `sheet_frames` 선례).
6. **`police_share_extra` 는 배선하지 않음** — 키가 없고(D2-0561), 시범(`scope = pilot`)은 시작 전 검사 `params.share_tags_known` 이 요구하지 않음(§18 머리).
7. **계약 질문 A 는 파라미터로 두지 않음** — 사람이 확정한 규칙(D2-0602)이라 갈래가 없음. 첫 보기는 CG4 가 들어온 뒤 돌린다(CG4 전 도구는 범죄사실에도 번호를 줌).
8. **계약 질문 H~L 처리**: H → §7 닫힌 목록에 `record_not_needed`(점검 항목 `record_used`) 더함 · I → §8.1 `meta.case` 칸 목록을 구현에 맞춤(types.toml 은 「정본 = §8.1」이라 고치지 않음) · J → `rl` 의 보존 목록·차단목록은 역할로 두지 않음(records 의 parent — 같은 판으로 다시 셈, §8.2) · K → §8.2 빼는 규칙 셋·날짜·금액 우연 정답률 = 기록 베끼기 확률, §5.2 섞기 정합 재계산 · L → 명령별 필수 역할은 `required = false` + 시작 전 검사 집행(§3 — spine 의 명령별 필수 표지 공백은 보고만).

### 20.3 시범 실행 전 남은 것(차례)

1. **CG4**(casegen 작은 회차 — §14.1): 범죄사실 인용 막기(D2-0602).
2. **BL**(조율자): 실존 인물 차단 목록 파일(D2-0555 ① 출처) → `synth.case_application.name_blocklist` 경로·sha 를 config.local.yaml 에.
3. `pmodel run casegen_offense_sheet` → 승인 → 두 에이전트 판정(40 행) → `casegen.offense_table_review` 경로·sha 를 config.local.yaml 에.
4. `pmodel run casegen_first_look`(우리 끝점 — 20 사건) → `pmodel run casegen_first_look_sheet --limit 20` → 사람이 첫 보기 시트를 읽음 → 두 감사자 → 보고 → 쓰임 결정(D2-0561).
5. 대량 전(쓰임이 학습이면): 경찰 실무 16 행 두 판정(D2-0602) · `casegen_bulk`·`casegen_rl` 배선 · 덧붙임 키 실키 · `network_stages` 에 `casegen_bulk`.

### 20.4 영향받는 도구

- **casegen**: CG4(위). README 명령 표의 `casegen_first_look` 한 줄(「generate + 첫 보기 시트」)을 단계 둘(`casegen_first_look` · `casegen_first_look_sheet --limit 20`)로 고칠 것 — 도구 폴더라 이 회차가 고치지 않음.
- **eval**(GV4): `synth.case_application`·`synth.generated_mcq` 실키가 이미 있음 — eval 배선은 같은 잎을 읽기만(새로 넣지 않음).
- spine·mix·sftgen·qagen·rephrase·trainset: 바꾸지 않음.

---

## 21. 구현 회차 CG4 — 구현 절(2026-11-21, tool-builder · 사람 결정 D2-0602 · 설계 범위 안의 결정은 장부 기록 대기)

> 계약 §1~§20 문안은 고치지 않는다(질문은 21.4). 시범 전 작은 회차 — 판결 범죄사실 인용 막기(§6 인용 좌표). 수치: ㉠ = 이 회차가 잼.

### 21.1 만든 것

- **구조**(`cgtypes.judgment_sents`): `[J…]` 번호를 판결의 **법령의 적용·판단** 절 문장에만 준다. 범죄사실 절 문장은 번호가 없고, 판단 절이 범죄사실 절과 겹쳐 잡혀도 겹친 문장은 뺀다. 자리에 범죄사실 절 구간(`CaseUnit.facts_span`)을 둔다.
- **검사**(`cg.k5_basis`): 근거 `source = judgment` 의 구간이 범죄사실 절과 한 글자라도 겹치면 탈락(「판결 범죄사실 절 문장을 근거로 씀 — 사실 근거는 기록 문장 R… 로만」). 표지는 `marks.facts_span`(`cgview.marks_of`) — 생성 중 C1 과 generate 사후 검사 `cg.recheck`(레코드에서 다시 지은 뷰) 둘 다 같은 순수 함수로 잡는다. 파라미터 없음(사람이 확정한 규칙).
- **판정 칸**: 범죄사실을 번호 없는 `<판결 범죄사실>` 블록으로 따로 보인다(바꾼 사실·판결 표기 대조용 — 점검 항목 4·6). 인용 재대조 원천(`CaseUnit.text`)은 범죄사실 + 번호 붙는 문장.
- **판정 인용 거름**(data-engineer 검증이 잡음 — 처음 판은 「판정 quotes 는 레코드에 실리지 않음」이라 적었으나 사실과 달랐음: 레코드 `meta.gen.judge.quotes` 가 판정 quotes 를 그대로 실음, 회차 전 산출 첫 레코드는 범죄사실 첫 문장 전체 ㉡ data-engineer): 레코드를 지을 때 범죄사실 절 글 안에 드는 판정 인용(공백 정규화 — `cgtypes.quote_in_facts`)은 `meta.gen.judge.quotes` 에서 뺀다. 사후 검사 `cg.recheck` 가 레코드의 판정 인용에 범죄사실 글이 있으면 실패. 가짜 엔진 판정 손잡이 `pass_quote_facts`(통과 + 범죄사실 첫 줄 인용)로 시험.
- **묶음 `sft-case` 판 3**: skill `cg-base` 판 2(범죄사실 인용 금지 — 사실은 기록 R 번호로만) · `cg-questions` 판 3(사실을 근거로 삼는 꼴 — 구성요건 요소 ↔ 기록 사실·증거 평가·주장에 대한 판단·인과·미수·공동정범·피해자 특정·자백 감면·사고 후 조치·금액 — 은 사실 근거를 R 로만, J 는 법리 근거로만) · `cj-base` 판 3 · 프롬프트 `cgq-2`(J 번호의 뜻)·`cj-2`(범죄사실 블록) · C1 고침말 `cg.k5_basis` 에 「사건의 사실은 기록 문장으로만」. run_key 가 바뀜(산출 없음 ㉠ `output/casegen` 없음).
- README 명령 표: `casegen_first_look`(generate — 20 고정) · `casegen_first_look_sheet --limit 20`(첫 보기 시트) 두 줄로(§20.4 지적). 도우미 턴 설명에 「범죄사실은 인용하지 않음」.

### 21.2 설계 범위 안의 결정(장부 기록 대기)

1. **판정 칸은 범죄사실을 계속 본다**(번호 없이) — 점검 항목 「바꾼 사실이 결론을 바꾸지 않음」·「판결 표기 오류 없음」은 범죄사실 없이 판정할 수 없다. 그래서 `CaseUnit.text` 에 범죄사실을 남기고(자리 지문이 바뀜 — 산출 없음), 판정 인용 가운데 범죄사실 글은 레코드 meta 로 옮기지 않는다(21.1 판정 인용 거름 — 판정 칸 안의 판단 재료와 레코드에 실리는 글을 가름).
4. **판정 인용 거름 기준 = 인용 글 전체가 범죄사실 글 안에 있음**(공백 정규화). 판정 인용은 문장 단위라 일부만 걸친 경우는 드묾 — 첫 보기에서 남은 원천 날짜를 셈.
2. **겹침 기준 = 한 글자라도** — 범죄사실 절 끝에 걸친 문장도 탈락(경계를 넘는 인용으로 우회하지 못하게).
3. **꼴 목록·꼴 계획 글은 바꾸지 않음** — 기록 근거가 필요한 꼴의 「근거에 기록 문장(R…) 필수」 표지는 CG1 그대로이고, 지시는 skill·프롬프트 층에서만 바꿈.

### 21.3 v1 에서 가져온 것 · 버린 것

- 가져온 것: v1 `casesynth.py`(읽기만)의 「근거 범위 = 기록」(`evidence_locus: record`) — 사실 근거는 기록 안에서 찾는다. v1 은 판결 원문 인용 좌표가 없어 이 사고(실명 원천과 가상 기록이 한 레코드에)가 날 자리가 없었음.
- 버린 것: 없음(새 장치).

### 21.4 계약 질문(보고 — 고치지 않음)

- **M.** 판단 절도 사실을 다시 적는다 — 건조 실행 19 사건의 J 문장 492 가운데 범죄사실의 원천 날짜를 담은 문장 19(3 사건) ㉠. data-engineer 독립 재측정(㉡ — `tmp/cg4/de/mq.py`·`scale2.py` 를 직접 확인): 같은 19 사건에서 날짜·연월·지명·기관명 합집합 34 문장(5 사건), 「공소외 N」 표기 129 문장(26%); 판례 정제 전체 선정 가능 형사 문서 2,038 건의 J 문장 61,329 가운데 원천 날짜 4,139(6.7%)·문서 441(22%). 지금 규칙(D2-0602 「법령의 적용·판단 절에만」)대로면 진짜 모델이 그 판단 문장을 인용할 때 원천 날짜·기관명이 응답에 실린다(가짜 끝점은 첫 J 문장만 인용해 0). 선택지: (a) 범죄사실의 원천 날짜·원천 지명 조각(`marks.source_tokens`·`fact_dates`)을 담은 J 문장에는 번호를 주지 않음(구조) · (b) 그런 J 문장을 근거로 쓰면 `cg.k5_basis` 탈락(검사) · (c) 그대로 두고 첫 보기에서 셈. (data-engineer 추천은 (b) — (a) 는 J 근거를 더 줄임.)
- **N.** 범죄사실을 뺀 뒤 자리 20 가운데 8(레코드 24/75)은 25 자 이상 실질 J 문장이 0 — 머리 줄(「1. 범죄사실에 대한 해당법조」)·조문 줄뿐 ㉡ data-engineer. 진짜 모델이 판결 근거로 머리 줄만 고르는 문항이 늘 수 있음 — 첫 보기에서 셀 것.
- **O.**(경미) skill `cg-base` 첫 두 줄(「범죄사실을 뼈대로」·「사실은 판결이 인정한 범죄사실을 따름」)은 서류 칸 뜻이라 문항 칸(범죄사실을 보지 않음)과 문맥이 어긋남 — 첫 보기 뒤 skill 고칠 때 같이.

### 21.5 시험 · 건조 실행(㉠)

- 도구 시험 90 통과(이 회차 새 5 — `tests/test_cg4.py`: 판정 인용 거름(가짜 판정이 범죄사실을 인용해도 레코드 meta 에 0, 끼워 넣으면 `cg.recheck` 실패 — 거름을 끄면 generate 자체 사후 검사가 멈춤 ㉠) · 범죄사실 문장에 번호 없음 · `cg.k5_basis` 음성 대조(범죄사실 문장·경계 걸친 구간 → 탈락)·양성 대조(법령의 적용 문장·표지 없는 뷰·다른 문서 → 통과) · 가짜 끝점 종단 레코드 근거에 범죄사실 0 + 레코드 근거를 범죄사실 첫 문장으로 바꿔치면 사후 검사 `cg.recheck` 가 `cg.k5_basis` 로 잡음 · 판정 칸 원천엔 있고 문항 칸 원천엔 없음). 구조를 옛 동작(범죄사실에도 번호)으로 되돌리면 새 시험 4 모두 실패(음성 대조 — 되돌림 확인).
- 건조 실행(실데이터 읽기만 — 판례 정제 202ba460530d·법령 정제 5d7fc3014a2d·보존 셋 v0.1, 그림자 출력 루트, 가짜 엔진, 원격 0, CG2 와 같은 틀) `generate --limit 20` 143 초 → 채택 19 사건·레코드 75. 레코드 근거 가운데 범죄사실 구간 **0/75**, 응답 속 범죄사실 원천 날짜 **0**·원천 지명 **0**. 같은 입력·같은 가짜 엔진으로 회차 전 코드(git HEAD 사본): 범죄사실 구간 75/75 · 원천 날짜 109 · 지명 조각 114(자 대조 — 훑기 스크립트가 옛 사고를 잡음).

## 22. 차단 목록 BL · 계약 질문 M (b) — 구현 절(2026-11-21, tool-builder · 조율자 선택 D2-0609 · 설계 범위 안의 결정은 장부 기록 대기)

> 계약 §1~§21 문안은 고치지 않는다(질문은 22.4). 시범 20 사건 준비. 수치: ㉠ = 이 회차가 잼.

### 22.1 만든 것 — 실존 인물 차단 목록(BL, D2-0555 ①·D2-0572)

- **파일** `recipes/police/clean_tables/name_blocklist.txt`(규칙 `name-blocklist-1`, sha256 `3ec45e35e23cff8b4e72e89d8bed9909a69165ec3610761e60c1cda1e3e560f9`) + 옆 `name_blocklist.txt.provenance.json`(원천 sha·셈·겹침). 꼴 = `#` 머리 줄(출처·라이선스·sha·셈) + 한 줄에 이름 하나 — casegen `SurrogateTables.parse`·시작 전 검사 `params.name_blocklist_set` 이 읽는 꼴 그대로. config `synth.case_application.name_blocklist` 경로·sha 는 **이 회차가 적지 않음**(조율자가 config.local).
- **원천(한 번 받음 — D2-0572, 원본은 git 밖 `work/blocklist/raw/` + `SHA256SUMS`)** ㉠:
  - 열린국회정보 「역대 국회의원 인적사항」(국회사무처, 데이터셋 OBL7NF0011935G18076 — 화면의 전체 데이터 내려받기, 인증키 없음) zip(xlsx) `a87222d4…a0ca` · 5,761 행(대마다 한 행 — 제헌~제21대, **제22대는 22 행뿐**: 재직 의원이 이 표에 거의 없음) · 공공누리 제1유형(출처표시).
  - 위키데이터 SPARQL(CC0) — 사람 ∧ 국적 대한민국·조선민주주의인민공화국 ∧ 한국어 위키백과 문서 있음(유명도 대리 기준), 한국어 이름표 · TSV `8293e265…3ad9` · 44,396 행. 질의 `scripts/data/blocklist/wikidata_korean_people.rq`.
  - 라이선스 원문 동봉: CC0 1.0 법률 문안 · 공공누리 제1유형 안내.
- **짓기**(오프라인 · 결정적 — 두 번 돌려 바이트 같음 ㉠): `python3 -I scripts/data/blocklist/build_name_blocklist.py work/blocklist/raw .` — 원천 sha 가 고정값과 다르면 멈춤. 받기 기록 `fetch_name_blocklist_sources.sh`(다시 받으면 새 판). XML 은 표준 라이브러리 파서로만.
- **셈** ㉠: 이름 **29,242** = 국회 2,933 · 위키데이터 29,198 · 둘 다 2,889(국회만 44 · 위키데이터만 26,309). 뺀 것: 3 글자가 아님 국회 134 행·위키데이터 3,678 행, 지명표와 같음 위키데이터 2(「강남구」·「강동구」 이름표 인물). **가상 이름 조합 6,210(성 30 × 이름 207) 가운데 2,308(37.2%)이 목록에 있음** — 뼈대가 고를 수 있는 조합은 3,902 로 줆(사건당 역할 수보다 훨씬 많음).

### 22.2 만든 것 — 계약 질문 M (b): 원천 날짜·지명·기관명을 다시 적은 판결 문장 근거 막기

- **검사**(`cg.k5_basis`): 근거 `source = judgment` 의 인용 글에 범죄사실의 원천 날짜(`marks.fact_dates` — 이동 전, 연월만 맞아도) 또는 원천 지명·기관명(`marks.source_places`)이 있으면 탈락(「판결 문장이 원천 사실 조각 […] 을 다시 적음 — 이 문장은 근거로 쓰지 않음」). 순수 함수 `casecheck.source_fact_leak` — 생성 중 C1 과 generate 사후 검사 `cg.recheck`(레코드에서 다시 지은 뷰 → `cgview.marks_of`)가 같은 함수를 씀.
- **지명·기관명 범위**(`skeleton.place_org_tokens` → 표지 `source_places`): 원천 조각(`source_tokens`) 가운데 가상 지명 표의 시·도·시·군·구 이름 · 시·도 약칭 · 기관·시설 이름 꼴(경찰서·법원·검찰청·은행·병원·역 …) · 지명 뒤 하위 구역(3 글자 이상). **상호 꼴·사건번호는 뺌**.
- **묶음 `sft-case` 판 4**: skill `cg-questions` 판 4(날짜·지명·기관 이름을 다시 적은 J 는 근거로 고르지 않음) · C1 고침말 `cg.k5_basis` 에 같은 말. run_key 가 바뀜(산출 없음).

### 22.3 설계 범위 안의 결정(장부 기록 대기)

1. **차단 목록 「한국 유명 인물」 = 위키데이터 국적 대한민국·북한 ∧ 한국어 위키백과 문서 있음** — 장부(D2-0555 ①)는 「위키데이터(CC0) 한국 유명 인물」까지만 정함. 한국어 위키백과 문서 유무를 유명도 대리 기준으로(받은 TSV 의 고유 인물 44,316 명 ㉠ — 받기 직전 세기 질의는 44,318). 이름은 이름표(@ko)만, 별칭은 받지 않음. **이름표 끝의 풀이 괄호(「강기태 (화가)」)는 떼고 3 글자를 셈** — 이 규칙으로만 들어온 이름 490(data-engineer ㉡).
2. **두 원천 합집합 · 가상 이름 조합과 겹쳐도 목록에서 빼지 않음** — 뼈대가 차단 목록을 건너 고르므로 겹침은 고를 수 있는 조합이 줄 뿐(22.1 셈).
3. **M (b) 의 기관명 범위에서 상호 꼴을 뺌** — 원천 조각의 상호 꼴(`(주)` 뒤 낱말)에는 「주식」·「자금」·「회사」·「유상증자」 같은 일반 낱말이 섞여(㉠ 형사 2,000 건 J 문장에서 「주식」 1,249·「자금」 243 …) 그대로 쓰면 법리 문장이 대거 탈락. 지명 꼴인데 일반 낱말인 「방면으로」·「선거구」·「남부권역」·「피해은행」 등도 뺌(같은 측정의 상위). 뺀 뒤 상위 50 조각은 모두 실재 지명·기관(서울·수원지방법원·신한은행·종로구 …) ㉠.
4. **선례 사건번호는 범위 밖** — 판단 절이 인용하는 「대법원 2004도7977 판결」은 법리 근거(D2-0609 범위 = 날짜·기관명).

### 22.4 계약 질문(보고 — 고치지 않음)

- **P. 차단 목록의 일반 낱말 오탐** — `cg.k1_names` 는 차단 목록 이름을 기록 글의 **부분 문자열**로 찾는다(`b in rec`). 위키데이터 인물 이름 가운데 「이용하」·「이상의」·「유지하」·「이동하」·「아이디」·「최대한」·「정해진」·「이미지」·「정치인」·「휘발유」 같은 낱말 조각이 있어, 판례 범죄사실 절(이름이 가려진 글) 2,995 건 가운데 **951 건(31.8%)에 목록 이름이 하나 이상** 나온다 ㉠(상위는 「이용하」 593 건 — 「이용하여」). 어절 경계(앞 비한글 · 뒤 비한글 또는 조사)로만 찾으면 **359 건(12.0%)** 으로 주나(data-engineer 독립 재측정 31.7%·12.7% ㉡ — 오탐 상위 100 개를 빼면 4.7%, 200 개면 2.3%) 「이상의」·「아이디」·「최대한」 같은 명사·관형 꼴과 실재 인물(김일성·이명박 …)이 남음 ㉠. 가짜 끝점 건조 실행(20 사건)은 서식 글이라 0/75 — 진짜 모델 기록에서는 `cg.k1_names` 탈락·재시도가 크게 늘 것으로 보임. 선택지: (a) 검사를 어절 경계 일치로(코드) (b) (a) + 목록에서 「일반 낱말인 이름」을 빼는 표(측정한 충돌 후보 → 두 에이전트 판정, 죄명 표 선례) (c) 그대로 두고 첫 보기에서 셈. 추천 (b) — 경계만으로는 명사 꼴 오탐이 남고, 낱말 표는 실재 인물(김일성 등)을 남기도록 사람이 아닌 두 판정이 가를 수 있음.
- **Q.**(경미) 원천 조각의 상호 꼴에 일반 낱말이 섞이는 것(22.3-3)은 `cg.k2_source_ids`(기록 글에 원천 조각 0)에도 같은 영향 — 금융·회사 사건 기록에 「주식」·「자금」을 쓰면 탈락할 수 있음. 첫 보기에서 `cg.k2_source_ids` 탈락 사유를 셀 것.
- **R.**(경미) 국회 표에 재직 제22대 의원이 22 명뿐 — 재직 의원은 위키데이터 쪽(한국어 위키백과 문서)에 기대고 있음. 재직 의원 표(열린국회정보 「국회의원 인적사항」)는 인증키가 있어야 전체를 받음.

- **S.**(data-engineer 독립 검증 — 두 항목 PASS) M (b) 의 남은 결: 지명 일치에 오른쪽 경계가 없어 「강원랜드」의 강원·「대구경」의 대구·「예비역」의 역 같은 오탐이 J 전체의 1% 미만, 판례 인용 문장의 연월이 우연히 범죄사실 날짜와 같은 날짜 오탐 2.2%(날짜 걸림 가운데), 놓침은 「같은 해 11. 9.」 꼴 상대 날짜 0.27%·연도만 1.0%·상호 0.2% ㉡. 실사용 모집단(범죄사실 250자↑·J 있음 2,124 건)에서는 탈락 대상 10.8%, J 가 둘 이하로 주는 판결 98(4.6%)·모두 없어지는 판결 4 ㉡. 첫 보기에서 세고, 필요하면 오른쪽 경계·상대 날짜 규칙을 더함. 위키데이터 이름표 오염 사례 하나(제22대 의원 이름표가 「비리대장…」) — 사람이 편집하는 원천이라 판 고정 뒤에도 소수 샘.

### 22.5 v1 에서 가져온 것 · 버린 것

- 가져온 것: 시범(`docs/research/2026-11-19_casesynth-v2-trial.md` §5)의 「차단 목록 오염 — 지명이 이름으로 섞임」 사고 → 지명표 대조 규칙(위키데이터 「강남구」·「강동구」 둘을 실제로 뺌 ㉠). v1(`casesynth.py`)은 실존 인명 막기가 없었음(시범 조사 v1 ⑤).
- 버린 것: 시범 차단 목록(위키백과 링크 + 손으로 고른 366 명) — 출처를 정한 원천 두 개로 새로 지음.

### 22.6 시험 · 건조 실행(㉠)

- 도구 시험 전부 통과(이 회차 새 4 — `tests/test_cg_m.py`: `source_fact_leak` 날짜·연월·지명·기관 음성 대조와 다른 날짜·선례 번호·낱말 꼬리·법리 문장 양성 대조 · `place_org_tokens` 가 상호 꼴·일반 낱말을 뺌 · `cg.k5_basis` 가 원천 날짜 J 근거를 탈락·법리 J·기록 근거는 통과 · 가짜 끝점 종단(판단 절 둘째 문장에 원천 날짜를 넣은 판결) 레코드 근거에 그 문장 0 + 레코드 근거를 그 문장으로 바꿔치면 사후 검사 `cg.recheck` 가 `cg.k5_basis` 로 잡음). 검사를 끄면 새 시험 2 가 실패(바꿔치기는 내용 지문으로만 걸림 — 음성 대조 되돌림 확인).
- 규모(도구 함수로 다시 지음 — J 문장·범죄사실 날짜·원천 조각): 건조 실행 자리 20 의 J 500 가운데 탈락 대상 29(날짜 20 · 지명·기관 15) · 판례 정제 앞쪽 형사 2,000 건 J 53,376 가운데 5,032(**9.4%** — 날짜 4,114 · 지명·기관 1,436; 날짜 셈은 data-engineer 독립 재측정 4,139 와 거의 같음).
- 건조 실행(가짜 엔진 · 원격 0 · CG4 와 같은 틀) `generate --limit 20`: 채택 19 사건·레코드 75(CG4 와 같음 — 가짜 끝점은 첫 J 만 인용). **실제 차단 목록을 넣은 건조 실행**도 19 사건·75 레코드, 기록 글 속 목록 이름 0/75(뼈대가 목록 이름을 건너 고름 — 시험 차단 목록으로 돌린 산출에는 가상 이름 23 종이 목록과 겹쳐 60/75).

## 23. 계약 질문 P (b) — 차단 목록 오탐 줄이기(2026-11-21, tool-builder · 조율자 선택 D2-0610 · 설계 범위 안의 결정은 장부 기록 대기)

> 계약 §1~§22 문안은 고치지 않는다. 수치: ㉠ = 이 회차가 잼(판례 정제 v13 `202ba460530d` · id 등록부 v01 `a2c512702d56` · 법령 정제 v14 `5d7fc3014a2d`).

### 23.1 만든 것

- **어절 경계 찾기**(`casecheck.blocklist_names_in` — `cg.k1_names` 가 씀, 검사 규칙 `cg-check-2`): 한글 덩이(`[가-힣]+` — 앞 글자가 한글이 아님)가 차단 이름으로 시작하고, 이름 뒤가 덩이 끝이거나 **조사 꼬리**(`NAME_TAILS` 조각 1~3 개를 이은 것)일 때만 이름으로 센다. 꼬리 = 호칭·의존 명사(씨·님·군·양·측·등) · 격조사(이·가·께서·을·를·의·에·에게·에게서·한테·께·에서·로·으로·로서·로부터·와·과·하고·랑·보다·처럼 …) · 보조사(은·는·도·만·까지·부터·조차·마저·나·이나·라도·야·요·마다·뿐 …) · 이름 뒤 서술격·인용(이다·이고·이며·인·이라는·라는·이라고·라고·이란·란·이라·입니다·이지만) · 서술격 과거·연결 이- 꼴(이었다·이었고·이었으며·이었던·이었는데·이어서·이면·이므로·이든·일·인지·이지·이기 — data-engineer 독립 검증이 놓침으로 잡아 더함). **용언 어미(-고·-며·-다·-여·-였다)는 넣지 않음**(모음 끝 이름의 「홍길수였다」는 놓침을 받아들임) — 목록에 「이용하」·「유지하」 같은 어간 꼴 이름이 있어 「이용하여」·「유지하였다」가 잡히므로. 잡음: 「홍길순」·「홍길순이」·「홍길순씨에게는」·「(홍길순)」·「A홍길순」 / 안 잡음: 「김홍길순」(앞이 한글)·「홍길순장」(조사 아닌 꼬리)·「이용하여」.
- **일반 낱말인 이름 빼기 표** `recipes/police/clean_tables/name_blocklist_common_words.tsv`(97 이름, sha256 `0ea9d832c929e8fc47158284c1f9905eaa465efab5eed17b804107ef9b93f8ec`) — 짓는 스크립트가 두 원천 합집합에서 뺌(규칙 `name-blocklist-2`). 표의 이름이 합집합에 없으면 짓기가 멈춤(다른 판 목록을 보고 지은 표).
- **새 목록** `recipes/police/clean_tables/name_blocklist.txt` sha256 `3469c78173490ecec1f906f3927110a66cb6bca775d1c2de5c4d8c2a6ed22e32` · 이름 **29,145**(합집합 29,242 − 97) ㉠ — 두 번 지어 바이트 같음(목록·provenance) ㉠. provenance 에 빼기 표 경로·sha·수(`exclusion_table`)와 `union_before_exclusion` 을 더함. 가상 이름 조합 겹침 2,308 → 2,307. config `synth.case_application.name_blocklist` 는 이 회차가 적지 않음(조율자).
- **후보 뽑기** `scripts/data/blocklist/common_word_candidates.py`(오프라인 · 결정적 — 검사와 같은 함수로 셈): 후보 221 = 학습 몫 범죄사실 절에서 걸린 이름 전부 119 ∪ 법령 정제 본문 51,584 문서 중 3 문서 이상 걸린 이름 102. 후보표·판정 원본은 `docs/research/2026-11-21_name-blocklist-common-words/`.

### 23.2 판정(두 에이전트 독립 — opus · sonnet, 서로 결과를 보지 않음)

- 기준: **빼기** = 기록·판결문에서 일반 낱말·용언 활용 꼴·지명·물건 이름으로 읽힘이 압도적 ∧ 널리 알려진 인물 아님 / **남김** = 그 밖(김일성처럼 실재 인물로 읽힐 이름 · 보통 이름 꼴 · 확신 없음). **둘 다 빼기일 때만 표에 듦 — 엇갈리면 남김.**
- 결과 ㉠: 일치 **184/221(83.3%)** · opus 빼기 101 · sonnet 빼기 130 · 둘 다 빼기 **97**. 엇갈린 37 은 남김(opus 만 빼기 4 — 유일한·주요한·이동경·이용제, sonnet 만 빼기 33 — 대부분 법령에서만 드물게 보이는 사람 이름 꼴).

### 23.3 오탐 전후 ㉠(범죄사실 절 — 이름이 가려진 글에서 차단 이름이 하나 이상 걸린 판결 비율)

| 모집단 | 판결 | 부분 문자열(옛 검사·옛 목록) | 어절 경계·옛 목록 | **어절 경계·새 목록** |
|---|---|---|---|---|
| 학습 몫(형사 ∧ 보존 목록 밖 ∧ 범죄사실 250자↑ ∧ 별지 기재 아님) | 1,587 | 746 (47.0%) | 294 (18.5%) | **72 (4.5%)** |
| 형사 ∧ 범죄사실 절 있음(data-engineer 측정 틀) | 2,992 | 948 (31.7%) | 366 (12.2%) | **94 (3.1%)** |

- 학습 몫 남은 72 가운데 65(4.1%)는 두 판정 모두 남김인 이름 — 대부분 범죄사실에 실명으로 나오는 공인(김일성 13·김정일 12·이명박 11·박근혜 6·노무현 5 …, 국가보안법·선거 사건)이라 **오탐이 아니라 막아야 할 실명**. 엇갈려 남긴 이름(유일한 9·주요한 3 …)만 걸린 판결 7.
- 건조 실행(가짜 엔진 · 원격 0 · CG4 틀, 새 목록 sha `3469c781…` 를 넣음) `generate --limit 20`: rc 0, 레코드 75(전 회차와 같음), 레코드 글 속 목록 이름(어절 경계) 0/75. 가짜 끝점은 서식 글이라 오탐을 재지 못함 — 위 범죄사실 표가 실글 측정.

### 23.4 설계 범위 안의 결정(장부 기록 대기)

1. 조사 꼬리 목록과 「용언 어미 제외」(23.1) — 「홍길순이」 꼴을 잡으면서 어간 꼴 이름의 활용형 오탐을 막는 선.
2. 후보에 법령 정제 본문(3 문서 이상)을 더함 — 이름이 가려진 범죄사실 1,587 건만으로는 낱말 폭이 좁아, 기록 서류에 나올 일반 낱말(「전세권」·「유해성」·「멧돼지」 …)을 미리 잡으려고. 판례 전문은 대법관 이름이 상위를 채워 쓰지 않음.
3. 검사 규칙 판을 `cg-check-1` → `cg-check-2` 로 올림(엔진 판 표의 `cg_check` — casegen 산출은 아직 없어 낡음 0).

### 23.5 남은 것(보고)

- data-engineer 독립 검증 ㉡: 목록 = 옛 판 − 빼기 표 정확히 같음 · 빼기 표 = 두 판정 교집합 정확히 같음 · 97 에 유명 인물 없음 · 오탐 재현 18.5%→4.5%(학습 몫 1,589 — 절 자르기 경계 2 건 차이)·12.2%→3.1%. 꼬리 놓침(이었다 꼴)은 더한 뒤 재측정 — 수치 그대로 ㉠.
- 다음 빼기 판정 후보(data-engineer ㉡): 남은 걸림의 판사 서명 이름(안승훈·최문수·이정아)·회사 이름 「한아름」·이름 꼴 「조경이」·「루이스」, 엇갈려 남긴 「유일한」·「주요한」.
- 어절 경계라서 띄어 쓰지 않은 「피해자홍길순」·「홍길순에대한」 꼴, 호격 「홍길순아」, 직함 붙임 「홍길순대표」는 못 잡음(앞이 한글이거나 조사 아닌 꼬리). 진짜 모델 기록의 첫 보기에서 `cg.k1_names` 탈락 사유와 함께 셀 것.
- eval `gensheet` ④ 가 `casecheck.py` 를 기계 사본으로 받을 때 이 판(어절 경계)을 받는다(사본은 아직 없음).
- 시험: `tests/test_cg_bl.py` 새 30(꼬리 규칙 양성·음성 · 꼬리 조각 수 상한 · `cg.k1_names` 가 「이용하여」를 통과 · 빼기 표 적용·낡은 표 거부 · 올린 목록 = 빼기 표 ∩ 0 · provenance sha 일치 · 김일성 등 남음). 도구 시험 전부 통과. 계약·골든·음성 대조 전수는 test-engineer 몫.

## 24. 시범 실생성 채택 0/20 고침 — 구현 절(2026-11-21, tool-builder · 검사 판 `cg-check-3` · 뼈대 판 `cg-skeleton-2` · 묶음 판 5 · 설계 범위 안의 결정은 장부 기록 대기)

> 계약 §1~§23 문안은 고치지 않는다. 수치 ㉠ = 이 회차가 잼 — 시범 run(`casegen_first_look`, 생성 Qwen3.5-122B-A10B · 판정 gpt-oss-120b) 단위 장부 `casegen-first-look-units.qwen3-5-122b-a10b/42e533b0adc7` 의 호출 기록 57 건(생성 47 · 판정 4 · 망침 6)을 **읽기만** 하고, 같은 20 사건의 실제 모델 응답에 지금 검사를 오프라인으로 다시 돌림(원격 0). 재생 틀은 기준 소스로 돌리면 장부와 검사 결과가 44/44 시도 같고, 자리 글(assignment) 해시가 20/20 같다(같은 자리 계획을 다시 지은 것 — 고친 뼈대는 시범 때 등장인물로 되돌려 잼).

### 24.1 무엇이 어긋났나 — 검사별 진짜 결함 · 오탐(시도 단위, 생성 응답 44 — 해석 실패 3 제외)

| 검사(탈락 시도) | 오탐 | 진짜 결함 | 꼴 |
|---|---|---|---|
| `cg.k8_changes` (27) | 16 | 11 | 오탐: 모델이 **도구 몫**(공소외·피해자를 등장인물 이름으로, 날짜 +N년, 지명)을 `relation`·`time_of_day`·`status` 로 목록에 되풀이 → 결론 민감 칸 탈락(민감 지적 33 건 가운데 진짜 바꿈은 2 — 금액 값 바꿈·「장인→장모」). 16 가운데 9 는 검사로 가림, 7 은 설명 글이 섞여(「회사명 유지, 대표이사는 …」) 결정적으로 못 가림 — 지시문 몫. 진짜: 옮기기 전 원래 날짜를 기록에 남김 5 · 범죄사실에 없는 합계·바뀐 금액 2 · 민감 사실 실제 바꿈 2 · 연도 없는 날짜 추정·덧붙인 날짜를 additions 에 안 적음 2 |
| `cg.k2_source_ids` (13) | 2 | 11 | 오탐: 「명목으로 16,000,000원」 을 도로명 주소(「…로 16,」)로 읽음(지적 6, 그 가운데 2 시도는 이것뿐). 진짜: 범죄사실의 지명(시·구·동·읍)·법원·은행 이름을 그대로 옮김(번지까지 옮긴 사례 1) |
| `cg.k2_copy` (5) | 0 | 5 | 31~52자 — 원래 날짜·지명이 든 구절째 옮김 |
| `cg.a_no_new_values` (5) | 2 | 3 | 오탐: 풀이의 「제268조」·「제3조」 — 근거 조문 문장 본문에는 자기 조 번호가 없음(모델은 번호 붙은 원천의 조 머리로 봄). 진짜: 근거에 없는 「제54조」 · 서류가 바꾼 금액(135억 → 135억 5,000만)과 정답 값이 어긋남 |
| `cg.answer_from_skeleton` (2) | 0 | 2 | 금액 답을 「13500000000」(원 없음)으로 씀 — 답 꼴 결함(지시문 보강) |
| `cg.k6_leak` (4) | — | 2 | 진짜: 수사보고 의견에 「교통사고처리특례법 위반」. 나머지 2 = **피해자 특정 꼴의 정답(피해자 이름)이 기록에 있음** — 계약 문안(「모든 꼴에서 정답 글이 기록에 그대로 없음」)과 꼴 성격(기록에서 피해자가 드러나야 함)이 맞섬 → 계약 질문(24.4) |
| `cg.options` (4) | — | 4 | 「과실치상죄」 ⊂ 「업무상과실치상죄」 — 글자 포함 규칙대로면 결함, 법적으로는 흔한 오답 짝 → 지시문으로 피하게 함 · 계약 질문(24.4) |
| `c1.truncated`·`c1.form_parse` (3) | — | — | 세 건 모두 JSON 구조 출력 뒤 **공백·탭 되풀이**로 토큰 상한까지(내용은 3~11천 자에서 끝남) — 엔진·끝점의 구조 출력 공백 제한 몫(엔진 §E9.9 후보, 도구가 못 고침) |

- 뿌리 셋 ㉠: ① 서류 칸에 원문 날짜·지명을 보여 주고 모델이 옮기게 함(원래 날짜 남김 5·지명 옮김 8 시도) ② 뼈대가 「피해자 공소외 1」 판결에도 따로 「피해자」 인물을 지어 등장인물에 넣음(20 사건 가운데 14 — 없는 피해자 이름이 기록에 따로 사람으로 섞이고 모델이 그 대응을 relation 으로 적음) ③ 재시도 안내가 「판결과 다르게 쓴 사실은 모두 적으라」 여서 도구 몫을 다시 적게 함.
- 단 하나 판정을 통과한 사건(prec:606117)은 run 끝 보기 길이 맞춤(채택 객관식 1 개 중 정답이 가장 긴 보기 1 = 100% > 30%)으로 한 문항이 내려가고, 기록 근거 비율(2 중 1 < 2)로 나머지가 따라 내려감 — 채택이 아주 적을 때 두 run 끝 규칙이 사건째 지움(24.5).

### 24.2 고친 것

- **검사 `cg-check-3`**(`casecheck.py` — 사본 경계 안, 순수 함수):
  - `restates_tool_change` — 바꾼 사실 항목에서 도구가 정한 것(등장인물·원천 이름, 「공소외 N」, 번호 붙은 역할, 원천 지명·기관, 정해 준 시·군·구, from 의 날짜는 해 이동을 더해)과 설명 낱말(「판결상」·「미상」·「등장인물 지정」·「관할」 …)을 지운 뒤 **from·to 의 내용 낱말(값·관계·신분·나이 낱말, 금액은 값, 날짜는 연월일)이 같고** to 의 역할 낱말이 from 에 있으면(from 이 비면 도구가 정한 등장인물 역할만) 도구 몫 되풀이로 보고 결론 민감 판정에서 뺌. `narrative` 는 늘 모델 몫. 값 하나라도 다르거나·빠지거나·더해지면 그대로 모델 몫(음성 시험 8 꼴). marks 에 `cast_roles`·`region_tokens` 를 더함(eval 저작 어댑터는 없으면 빈 목록 — 더 엄격).
  - 도로명 번호 뒤 쉼표는 숫자가 이어지지 않을 때만(「…로 16,000,000원」 제외).
  - `cg.a_no_new_values` 의 바탕에 법령 근거의 조 열쇠(`Evidence.key` 의 「제N조」)를 더함.
  - `cg.k2_copy` 가 원문 범죄사실 · 날짜 옮긴 범죄사실 · 서류 칸에 보인 범죄사실(아래) 셋과 대 가장 긴 쪽을 씀(보인 글을 옮겨도 같은 30자 상한 — 느슨해지지 않음). measure `casegen.copy_max_seen` 도 같은 셋의 최댓값.
- **서류 칸 틀**(`cgview.shifted_facts`·`shown_facts`, `cgreq`): 범죄사실 글의 날짜를 도구가 해 이동해 보이고(2월 29일은 뼈대 `shift_iso` 처럼 28일), 원천 지명·기관 이름(`place_org_tokens` — 「…로」·「…길」 꼴 조각은 「공동명의로」 같은 일반 낱말이 섞여 뺌)을 「○○」 로 가림. 사건 요약의 날짜 줄은 옮긴 날짜만 보임(옮기기 전 날짜를 다시 보이지 않음). 판정 칸은 원문 범죄사실 그대로(인용 재대조 원천).
- **뼈대 `cg-skeleton-2`**: 범죄사실이 「피해자 공소외 N」·「피해자 공소외인」 으로 적은 판결은 따로 「피해자」 역할을 두지 않음(`victim_aliases`). 등장인물 줄에 「공소외 1(피해자): …」 표시.
- **판정 칸**: 「바꾼 사실」 자리에 도구가 정한 바꿈(이름 대응·장소·해 이동)을 먼저 보임(모델이 목록에서 빼도 판정이 원문과 기록의 차이를 모델 몫으로 오인하지 않게 — 계약 §5.3 「도구가 목록에 넣는다」).
- **재시도 안내**: 지적 갈래별(`FIX_DETAIL`) — 결론 민감 칸 → 「이름·장소·날짜 이동은 적지 마십시오 …」, 선언 없는 바꿈 → 「원래 연도를 쓰지 말고, 없는 합계를 만들지 말고 …」, 원천 지명 → 「은행·회사·법원·경찰서 이름 없이」.
- **묶음 판 5**: 서류 프롬프트 `cgr-2`·skill `cg-render` 판 2(도구 몫을 facts_changed 에 적지 않음 · 없으면 [] · kind 뜻 · 지명·은행·법원 가림 · 수사보고 의견에 죄명·법령 이름 금지 · 없는 합계 금지) · `cg-questions` 판 5(보기 글 포함 예시 · 금액 답 「N원」 · 풀이 조문은 basis 조문만).
- 가짜 끝점: 새 사건 요약 날짜 줄을 읽음 · `r:place` 손잡이는 가려진 지명 대신 fixture 원천 지명(`FAKE_SOURCE_PLACE`)을 심음.

### 24.3 오프라인 재판정 전후 ㉠(같은 20 사건 · 시범 때 등장인물 · 지금 검사)

| | 시범 장부 | 지금 검사 |
|---|---|---|
| 서류 단계 시도 통과 | 5/35 | **9/35** |
| 서류 단계 통과 사건 | 5/20 | **8/20** |
| 첫 시도 서류 통과 사건 | 2/20 | 5/20 |
| `cg.k8_changes` · `cg.k2_source_ids` · `cg.a_no_new_values` 탈락 시도 | 27 · 13 · 5 | **18 · 11 · 3** |
| `cg.k2_copy` · `cg.k6_leak` · `cg.options` · `cg.answer_from_skeleton` | 5 · 4 · 4 · 2 | 5 · 4 · 4 · 2(그대로 — 진짜 결함·계약 질문) |
| 문항 단계 통과 사건 | 1 | 1(문항 응답은 서류 통과 사건에만 있어 새로 통과한 서류의 문항은 오프라인으로 못 잼) |

- 지시문·틀(날짜 옮김·지명 가림·등장인물·재시도 안내)의 효과는 저장된 응답으로 잴 수 없다 — 다시 돌린 시범으로만(조율자). 남은 서류 탈락 26 시도(해석된 응답 35 가운데) = 진짜 결함이 있는 시도 21(원래 날짜 남김 · 지명·기관 옮김 · 구절 옮김 · 없는 합계 · 민감 사실 바꿈 — 겹침 있음, 앞의 셋은 이번 틀이 겨눔) + 설명 글 섞인 도구 몫 되풀이**만** 있는 시도 5(지시문 「적지 않음」 이 겨눔). 해석 실패 3 은 따로.
- 고친 뼈대로 다시 지으면 등장인물이 바뀌어(14 사건의 따로 「피해자」 이름이 빠짐) 시범 응답이 그 이름을 써서 `cg.k1_names` 21 시도가 걸림 — 새 뼈대는 새 생성에만 뜻이 있음(재판정 수에 넣지 않음).

### 24.4 계약 질문(보고 — 고치지 않음)

- **Q-피해자 특정 꼴과 `cg.k6_leak`**: 「모든 꼴에서 정답 글이 기록에 그대로 없음」 이 피해자 특정 꼴(기록에서 피해자가 드러나야 함 — `_NEEDS`)과 맞섬. (a) 피해자 특정 꼴은 기록 찾기 꼴처럼 「기록에 그대로」 를 면제(질문 속 노출은 그대로 막음) (b) 그대로 두고 보기를 설명 꼴로 쓰게 함 (c) 꼴을 학습 생성에서 뺌. 추천 (a) — 보기 넷이 모두 기록 속 인물·기관이라 정답만 기록에 있는 것이 아니고, 풀이의 법리(누구의 법익인가)가 문항의 값. → **조율자 선택 (a)(D2-0617) — 검사 `cg-check-4` 로 반영(§24.8).**
- **Q-보기 「포함 관계」**: 글자 포함(지금 구현)인가 뜻의 포함인가. 「과실치상죄」·「업무상과실치상죄」 는 글자로는 포함, 법적으로는 다른 조의 흔한 오답 짝. (a) 글자 포함 유지(지시문으로 피함 — 이번 회차) (b) 앞뒤가 한글로 붙은 포함은 빼고 「A」·「A 및 B」 같은 어절 포함만. 추천 (a) 유지 후 다시 돌린 시범에서 이 탈락이 남으면 (b). → **조율자 선택 (a) 유지(D2-0617) — 재실행에서도 남으면 어절 단위로. 이번 회차 바꾸지 않음.**

### 24.5 남은 위험(보고)

- 구조 출력 공백 되풀이(3/47 생성 호출)는 도구가 못 고침 — 엔진·끝점 몫(구조 출력 공백 제한 선택지).
- 채택이 아주 적은 run 에서는 run 끝 보기 길이 맞춤 + 기록 근거 비율이 사건째 지움(시범 1 사건). 대량에서는 분포 규칙이라 덜하지만 시범 판단 때 「판정 통과 뒤 run 끝 탈락」 을 따로 볼 것.
- `cg.k2_source_ids` 가 못 잡는 원천 조각: 따옴표 속 상호(「‘미스리음악홀’」 — 원천 조각에 안 듦)·리 단위 지명 일부(「칠성리」)·차량 번호(「07도 3188호」) — 서류 칸에서도 가려지지 않음. 시범 응답 1 건이 상호를 그대로 옮김(같은 시도는 다른 지명으로 이미 탈락).
- 원천 조각 「공동명의로」(도로명 꼴 오탐)는 가리지 않지만 `cg.k2_source_ids` 는 여전히 그 낱말을 잡을 수 있음(시범에서는 0).
- 금액 바꿈을 `affects_conclusion: false` 로 선언한 비재산죄 사건(업무방해 135억 → 135억 5,000만)은 검사가 통과시킴(민감 칸 밖) — 판정 칸 몫.

### 24.6 설계 범위 안의 결정(장부 기록 대기)

1. 도구 몫 되풀이를 결정적으로 가리는 규칙(24.2 — 내용 낱말 같음 + 역할 부분집합)과 설명 낱말 목록. 가리지 못한 7 시도는 검사를 더 넓히지 않고 지시문으로.
2. 서류 칸 범죄사실을 도구가 고쳐 보임(날짜 해 이동 · 원천 지명·기관 「○○」) — 날짜 이동·가상 지명은 도구 몫(§5.3)이라 도구가 적용. 옮김 상한은 원문·고친 글 모두에 대어 느슨해지지 않게.
3. 뼈대 등장인물에서 「피해자 공소외 N」 판결의 따로 「피해자」 를 뺌(뼈대 판 2).
4. 검사 판 `cg-check-2` → `cg-check-3`, 뼈대 판 `cg-skeleton-1` → `cg-skeleton-2`, 묶음 판 4 → 5(서류 프롬프트 `cgr-1` → `cgr-2`).
5. `tool.toml` 에 `[compat] compatible_from = 1 · commands = ["sheet"]` — 소스 지문이 바뀌어도 끝난 죄명 표 시트(`casegen_offense_sheet`, 판정 D2-0613 의 바탕)를 낡음으로 만들지 않음. 증거 ㉠: 같은 fixture 로 기준 커밋 소스와 이 회차 소스의 `sheet --frame offense_table` 산출 id 같음(`ab37b19a7112`)·파일 바이트 같음(경로가 든 run_context 만 다름). `pmodel status` 전후(기준 트리 git archive vs 작업 트리, 같은 그림자 출력 루트) 120 단계 상태 차이 0 — 고치기 전에는 `casegen_offense_sheet` 이 끝남 → 낡음이었음.

### 24.7 시험

- `tests/test_cg5.py` 새 11(도구 몫 되풀이 양성 10 꼴·모델 몫 음성 8 꼴 · narrative · 원래 날짜 남김 음성 · 도로명/금액 쉼표 · 근거 조 열쇠 양성·다른 조 음성 · 날짜 옮김·윤년·지명 가림 · 보인 글 옮김 상한 · 따로 피해자 빼기 · 등장인물 피해자 표시 · 재시도 안내 갈래). `test_casecheck.py` 의 「결론 민감 칸 바꿈」 음성 자료를 값이 같은 항목(1,500,000원 → 1,500,000원 — 이제 바꿈이 아님)에서 실제로 바꾼 값(→ 1,700,000원)으로 고침. 도구 시험 135 전부 통과. 계약·골든·음성 대조 전수는 test-engineer 몫.

### 24.8 피해자 특정 꼴 `cg.k6_leak` 조건부 면제 — 검사 판 `cg-check-4`(2026-11-22, tool-builder · 조율자 선택 D2-0617 · 설계 범위 안의 결정은 장부 기록 대기)

- **고친 것**(`casecheck.py` — 사본 경계 안, 순수 함수): 피해자 특정 꼴(`victim_identify`, 상수 `RECORD_CHOICE_FORMS`)은 「정답 글이 기록에 그대로 없음」 을 **보기 넷이 모두 기록 속 인물·기관일 때만** 면제. 그 조건은 같은 검사 안에서 `options_all_in_record` 로 결정적으로 판별 — 객관식 · 보기 넷 · 서로 다름 · 넷 모두 공백 정규화 뒤 기록 글에 그대로 나옴. 조건이 깨지면 면제 없음 → 정답 글이 기록에 있으면 그대로 탈락(지적 「피해자 특정 꼴 — 정답 글이 기록에 그대로 있는데 보기 넷이 모두 기록에 나오지 않음」). 질문 속 노출(「정답 글이 질문에 그대로 있음」)은 이 꼴도 그대로 막음. 다른 꼴·법 적용 꼴의 죄명 핵심·조문 번호 검사·기록 찾기 꼴은 그대로.
- 조건은 면제의 전제일 뿐 새 탈락 규칙이 아님: 정답이 기록에 없으면(또는 정답 글이 6자 미만이라 이 검사가 대지 않으면) 보기가 기록 밖이어도 이 검사로는 탈락하지 않음(전과 같음).
- 재시도 안내(`cgreq.FIX_DETAIL`)에 이 갈래를 더함: 「보기 넷을 모두 기록에 나오는 인물·기관 이름 그대로(직함·설명 덧붙임 없이) 쓰십시오 — 정답만 기록에 있으면 정답이 드러납니다」.
- 보기 「포함 관계」 는 글자 포함 그대로(조율자 선택 — 바꾸지 않음, 시험으로 고정).
- 묶음(pack)·프롬프트·뼈대·자리 계획은 바꾸지 않음(묶음 판 5 그대로). 검사 판 `cg-check-3` → `cg-check-4`.
- **죄명 표 시트가 낡지 않음**: `[compat] commands = ["sheet"]` 범위 그대로(주석만 더함). 같은 fixture 로 기준 커밋 소스와 이 회차 소스의 `sheet --frame offense_table` 산출 id 같음(`ab37b19a7112`) · 산출 파일 바이트 같음(실행 시간·메모리 measure 와 경로가 든 run_context 만 다름) ㉠.

**오프라인 재판정 전후 ㉠**(§24.3 과 같은 틀 — 시범 장부 응답 · 시범 때 등장인물 · 자리 글 해시 20/20 같음, 원격 0)

| | 고치기 전(`cg-check-3`) | 고친 뒤(`cg-check-4`) |
|---|---|---|
| `cg.k6_leak` 탈락 시도 | 4 | **3** |
| 그 가운데 피해자 특정 꼴 「기록에 그대로」 | 2(prec:149548 시도 0·1) | 1(시도 0 — 보기 「…조합원」·「…시청」 이 기록에 없어 면제 조건 깨짐 → 그대로 탈락) |
| 문항 단계 통과 시도 | 1/9 | 1/9(면제된 시도 1 은 `cg.a_no_new_values`·`cg.answer_from_skeleton` 으로 여전히 탈락) |
| 다른 검사 지적 | — | 차이 0 |

- 시범 응답의 다른 피해자 특정 문항 시도 3(prec:606117·607215)은 정답(「공소외 1」·「백슬기」)이 6자 미만이라 처음부터 이 검사 밖 — 보기 「미상」·「영양군 소재 센터장」 이 기록 밖이어도 영향 없음. 남은 k6 2 시도(prec:607215 법 적용 꼴 「교통사고처리특례법」 기록 노출)는 진짜 결함 그대로.
- 시험: `tests/test_cg6.py` 새 9(면제 양성 · 보기 하나 기록 밖·보기 셋·겹친 보기 음성 · 정답이 기록에 없으면 영향 없음 · 질문 노출 그대로 탈락 · 다른 꼴 면제 없음 · 보기 글자 포함 그대로 · 재시도 안내 갈래). 음성 대조 ㉠: 면제 꼴 목록을 비우면 양성 자료가 「정답 글이 기록에 그대로 있음」 으로 탈락. 도구 시험 144 전부 통과. 계약·골든·음성 대조 전수는 test-engineer 몫.
- 설계 범위 안의 결정(장부 기록 대기): ① 「기록 속 인물·기관」 을 「보기 글이 기록에 그대로 나옴」 으로 판별(인물·기관인지 낱말 종류는 결정적으로 못 가림 — 기관은 등장인물 목록 밖이라 등장인물 이름 대조는 쓰지 않음) ② 조건이 깨졌을 때는 면제만 없애고 새 탈락은 만들지 않음 ③ 검사 판 `cg-check-4`.

---

## 25. 시범 재실행 문항 단계 집중 고침 — 구현 절(2026-11-22, tool-builder · 사람 결정 D2-0625 ④ 「마지막 시도」 · 검사 판 `cg-check-5` · 묶음 판 6 · 설계 범위 안의 결정은 장부 기록 대기)

> 계약 §1~§24 문안은 고치지 않는다. 수치 ㉠ = 이 회차가 잼 — 두 번째 실생성(units `casegen-first-look-units.qwen3-5-122b-a10b/516ea92adfd9`, 호출 60)의 장부를 **읽기만** 하고 같은 20 사건 응답에 검사를 오프라인으로 다시 돌림(원격 0). 재생 틀은 기준 소스(b00fb06)로 돌리면 해석된 시도 46/46 이 장부와 같고 자리 글(assignment) 해시가 20/20 같다. 원문은 옮기지 않고 꼴만 적는다.

### 25.1 문항 단계 — 검사별 진짜 결함 · 오탐(시도 18 가운데 탈락 14, 지적은 시도 단위로 셈)

| 검사(탈락 시도) | 오탐 | 진짜 결함 | 꼴 |
|---|---|---|---|
| `cg.options` (8) | 2(+1 일부) | 6 | 오탐: 「과실치상죄」 ⊂ 「업무상과실치상죄」·「과실치사죄」 ⊂ 「업무상과실치사죄」 글자 포함만 걸린 시도 2(D2-0617 「재실행에서도 남으면 어절 단위로」 갈래). 진짜: 모델이 쓴 긴급체포 보기의 낱말째 포함(「할 수 있다」 ⊂ 「…경우에만 … 할 수 있다」) 2 · 객관식 꼴을 단답 글로 씀 2(재시도에서 꼴을 바꿈 포함) · 부정 발문(증거 평가 꼴 「적절하지 않은 것」) 2(재시도에도 되풀이) |
| `cg.k6_leak` (7) | 0 | 7 | 법 적용 꼴 정답 「상해」 가 수사보고 의견(「상해 결과를 초래」·「상해 혐의」)에 있음 4 — **서류가 이미 정해진 문항 단계라 재시도로 못 고치는 구조 결함**(두 사건 × 두 시도 모두 같은 지적) · 정답 보기가 기록 글 그대로 2 · 누범 꼴에 집행 종료일(틀린 답)을 씀 1 · 피해자 보기에 설명 덧붙임 1(겹침 있음) |
| `cg.answer_from_skeleton` (6) | 0 | 6 | 긴급체포 4(오답이 정답 표지 「가능」·「할 수 있」 을 담거나 정답이 표지를 빠뜨림 — 「정답 보기만 표지를 담음」 틀을 모델이 지키기 어려움) · 여러 죄명 판결의 죄명 고르기 2(판결 죄명 셋을 모두 보기로 둬 정답이 여럿) · 누범 날짜 뜻 잘못 1(겹침) |
| `cg.a_no_new_values` (1) | 1 | 0 | 누범 꼴 풀이의 계산 날짜(뼈대 정답 — 기록에 없도록 만든 값)를 「근거·기록에 없는 값」 으로 읽음 |
| `cg.k5_basis` (1) | 0 | 1 | 원천 날짜를 다시 적은 판결 문장(J)을 근거로 씀 — 그 문장에 번호를 주고 쓰면 탈락시키던 **틀 결함** |

- 묶어 보면 문항 단계 지적 23 가운데 오탐 3, 진짜 20 — 진짜 가운데 틀이 부른 것 13(긴급체포 보기 6 · 여러 죄명 2 · 기록 쪽 노출 4 · 번호 준 문장 1), 모델 꼴 결함 7(단답·부정 발문·기록 글 옮김·설명 덧붙임).
- 문항 단계 C1 통과 시도는 4(모두 첫 시도) — 한 시도의 문항 3~5 가운데 하나만 걸려도 시도 전체가 탈락하고 재시도는 한 번뿐.

### 25.2 판정 탈락 4 — 갈래

| 갈래 | 수 | 판정 |
|---|---|---|
| `c2.quote_missing` — 점검 9 항목 **모두 참·verdict pass** 인데 인용 칸에 기록·문항·「도구가 정한 바꿈」 글을 넣어 인용 재대조(원천 = 판결 글)가 못 찾음 | 3 | 판정 칸 지시 결함(판정자가 항목마다 인용 하나씩 — 기록·문항 글). 셋 모두 원천에서 찾은 인용이 하나 이상 있음 → 원천 인용만 냈으면 통과 |
| `fail{fact_change_affects}` — 「원래 날짜와 달라 공소시효에 닿을 수 있다」 | 1 | 판정자 오판 — 도구의 해 이동(모든 날짜 같은 해 수)을 모델 몫 바꿈으로 봄 |

### 25.3 서류 단계(참고 — 채택을 막는 앞 단계)

- `cg.k2_copy` 9: 계약 자로 모두 진짜. 다만 넷(163·52·64·64자)은 **날짜·금액 나열·「공소외 N」 나열** — 기록이 값을 그대로 가져야 하는 규칙(`cg.k8_changes`)과 맞물림 → 계약 질문(25.7). 나머지 다섯(33~68자)은 기망 문구·날짜 붙은 구절을 통째로 옮김. 재시도가 같은 64자를 되풀이한 사례 1.
- `cg.k8_changes` 10: 모두 진짜 — 없는 합계·나눈 금액 5 · 범죄사실에 없는 배경 날짜 2 · 조사·회보 날짜를 additions 에 안 적음 2 · 옮긴 날짜를 하루 틀림 2(겹침).
- `cg.k2_source_ids` 1: 오탐 — 「관할 경찰서로 112 신고」 를 도로명 주소로 읽음(같은 시도는 다른 지적으로도 탈락). `cg.k3_consistency` 3·`cg.k1_names` 1 은 진짜.

### 25.4 고친 것

- **검사 `cg-check-5`**(`casecheck.py` — 사본 경계 안, 순수 함수):
  - 보기 포함을 **어절 단위**로(`word_in` — 앞뒤 글자가 한글이 아닌 자리에서만 포함). D2-0617 조율자 선택의 재실행 뒤 갈래. 낱말째 포함(「할 수 있다」 ⊂ 「… 할 수 있다」)은 그대로 탈락.
  - 뼈대 계산 꼴(날짜·금액)의 **뼈대 정답 값**을 `cg.a_no_new_values` 바탕에 더함(`gold_value_texts` — 다른 값·판단 꼴은 그대로).
  - `cg.k6_leak` 의 기록 쪽(`k6_record` — 법 적용 꼴 정답에 들 죄명 핵심·조문 번호 `marks.answer_cores` 가 기록에 있음)을 **서류 단계에서도** 돌림(checks.yaml 에서 `cg.k6_leak` 의 단계를 비움 = 두 단계). 판정 규칙은 문항 층과 같고 새 기준이 아님 — 서류 재시도가 고치게 앞당김. 표지가 없으면(eval 저작 어댑터) 검사하지 않음.
  - 옮김 지적에 옮긴 구절을 붙임(`common_piece`) · 도로명 번호 뒤 「신고」 는 주소가 아님.
- **틀 — 묶음 판 6**(`cgreq`·`cgview`·프롬프트·skill):
  - **긴급체포 보기 넷을 도구가 씀**(`arrest_options` — 정답 = 뼈대 법정형 장기로 가능·불가, 법정형 구절은 징역 쪽만, 오답 = 장기 반대 하나 + 법으로 분명히 틀린 이유 둘을 사건마다 sha256 순으로 고름). 정답 보기가 늘 가장 긴 보기가 되지 않게 오답 글 길이를 맞춤(시험으로 고정).
  - **죄명 고르기 정답 보기 글을 도구가 정함**(`apply_answer` — 판결 죄명 순 첫 죄명) · 다른 보기 셋은 이 사건의 판결 죄명 글자를 담지 않게(정답이 둘이 되지 않게).
  - 꼴 계획에 꼴마다 「객관식 — 보기 4개·정답 번호」/「단답 — 보기 없음·답 글 꼴」 을 칸 글로 · 누범 꼴은 「집행을 마친 날부터 3년이 되는 날」 을 묻는다고 적고 답 글 「YYYY. M. D.」 · 금액 답 글 「N원」 · 피해자 보기는 기록 이름 그대로 · 사실을 보기로 쓰는 꼴은 정답 보기를 바꿔 씀 · 증거 평가는 「가장 적절한 것」 · 오답 하나 이상을 정답보다 길게 · 보기 글 앞 번호 금지.
  - 문항 칸 원천에서 **원천 사실을 다시 적은 판결 문장을 뺌**(`leaky_judgment_labels` — `cg.k5_basis` 가 탈락시키는 문장, 남은 번호는 그대로). 20 사건 가운데 3 사건에서 한 문장씩.
  - 서류 칸: **기록 작성 날짜(신고·조사·회보)를 도구가 정함**(`record_dates` — 옮긴 범죄사실 날짜 가운데 가장 늦은 날의 7·14·21일 뒤, `cg.k8_changes` 허용 날짜에 듦 — 날짜 이동·누범 날짜처럼 도구 몫) · 금액 줄 「이 밖의 금액·합계·총액·나눈 금액은 쓰지 않음」 · 값 나열은 표(순번 | 일시 | 금액)로, 「공소외 N」 긴 나열은 수로 · 법 적용 꼴이 있으면 정답 글자(예: 「상해」)를 기록 어디에도 쓰지 않음.
  - 재시도 안내: 갈래 머리를 정규식으로 · **문항 지적의 「Q3: 」 를 떼고 대 봄**(cg-check-4 의 피해자 특정 꼴 갈래가 문항 지적에서는 맞지 않던 결함) · 부정 발문·객관식을 단답으로·낱말째 포함·뼈대 정답 다름·기록 글 옮김·서류 단계 법 적용 노출 갈래 · 옮김 지적은 옮긴 구절을 그대로 보임.
  - **판정 칸**: 인용은 판결·현행 조문 문장 1~3개만(항목마다 적지 않음, 기록·문항·바꾼 사실 글을 넣으면 판정 전체가 무효가 된다고 밝힘) · 「도구가 정한 바꿈」 은 `changes_harmless` 판단 대상이 아님(점검표 판 3·cj-base 판 4·프롬프트 cj-3).
  - 가짜 끝점: 죄명 정답 보기 글(「정답 보기 글: 「…」」)과 피할 글자 목록을 읽음.
- 자리 계획·뼈대·뼈대 정답(gold)은 바꾸지 않음 → 자리 글 해시 그대로(오프라인 재생이 같은 자리로 잼).

### 25.5 오프라인 재판정 전후 ㉠(같은 20 사건 · 저장된 응답 · 원격 0)

| | 기준 소스(장부와 같음) | 이 회차 검사 |
|---|---|---|
| 서류 단계 통과 사건 | 11/20 | 10/20(한 사건이 수사보고 의견의 「상해」 로 서류 단계에서 잡힘 — 다시 돌리면 서류 재시도가 고칠 몫) |
| 문항 단계 C1 통과 사건 | 4 | **6**(글자 포함만 걸렸던 두 사건이 통과) |
| `cg.options` · `cg.a_no_new_values` · `cg.k2_source_ids` 탈락 시도 | 8 · 1 · 1 | 6 · 0 · 0 |
| `cg.k6_leak` 탈락 시도 | 7 | 9(서류 단계 기록 쪽 2 더함 — 문항 단계에서 어차피 걸릴 것을 앞당김) |
| 판정 통과(인용만 원천으로 냈다면) | 0/4 | 3/4 추정(판정 칸 지시 효과 — 저장된 판정 응답에서 원천 인용이 셋 모두 하나 이상, 재호출 없이 잴 수 없음) |

- 틀 효과(긴급체포·죄명 보기 글을 도구가 씀 4+2 시도, 기록 작성 날짜 2 시도, 원천 문장 빼기 1, 서류 단계 노출 앞당김 4, 판정 인용 3)는 저장된 응답으로 잴 수 없다 — 다시 돌린 시범으로만(조율자).

### 25.6 재실행 기대 · 남은 위험(보고)

- 문항 단계 지적 23 의 갈래별 처리: 검사 오탐 고침 3 · 구조로 막음 13(도구가 보기·정답 글을 씀 8 · 쓰면 탈락시키던 문장에 번호를 안 줌 1 · 기록 쪽 노출을 서류 단계로 앞당김 4) · 지시·재시도 안내만 7(단답·부정 발문·기록 글 옮김·설명 덧붙임·누범 뜻).
- 기대(추정 — 측정 아님): 서류 단계 통과 10~12/20 · 문항 단계 C1 통과는 서류 통과분의 60~70% · 판정은 인용 갈래가 풀리면 3/4 꼴 → C1·판정 뒤 6~7 사건. 여기서 run 끝 규칙이 빼는 것까지 치면 채택은 **4~6/20 — 멈출 기준(5/20) 언저리**.
- **run 끝 보기 길이 맞춤이 큰 위험**: 이 run 의 객관식 63 가운데 정답이 유일하게 가장 긴 보기 29(46%, 상한 0.30). 오프라인 통과 다섯 사건만 보면 15 가운데 7 → 넷을 내리고 기록 근거 비율 재셈이 사건째 지울 수 있음. 이 회차는 지시(오답 하나 이상을 더 길게)와 도구가 쓰는 긴급체포 보기 길이만 겨눔.
- 구조 출력 공백 되풀이로 잘림 3/49(엔진·끝점 몫, §24.5 와 같음).
- 서류 단계 진짜 결함(없는 합계·옮김·배경 날짜)은 지시·재시도 안내로만 겨눔 — 효과는 재실행으로만.

### 25.7 계약 질문(보고 — 고치지 않음)

- **Q-값 나열 옮김과 `cg.k2_copy`**: 옮김 상한 30자가 날짜·금액·「공소외 N」 나열에도 걸림(서류 옮김 9 가운데 4). 기록은 그 값을 그대로 가져야 하므로(`cg.k8_changes`) 나열 꼴만 바꿔야 피함. (a) 그대로(이 회차는 표로 쓰라는 지시만) (b) 공통 부분 문자열에서 숫자·날짜·금액 낱말을 빼고 잼 (c) 나열 꼴(값 사이 쉼표뿐인 구간)은 옮김에서 뺌. 추천 (a) 를 재실행으로 본 뒤 남으면 (b) — 계약 자를 바꾸는 일이라 사람·조율자 몫.
- **Q-run 끝 보기 길이 맞춤과 시범 크기**: 채택이 적은 시범에서 상한 0.30 이 문항을 내리고 기록 근거 비율이 사건째 지움(§24.5 에 이어). (a) 그대로 (b) 정답이 유일하게 가장 긴 보기를 C1 재시도 사유로 앞당김(안내로 고치게 — 다만 시도 단위 탈락이 늘어남) (c) 시범 판단 때 run 끝 탈락을 따로 셈. 추천 (c) — 계약 규칙은 그대로 두고 판단 자료만 나눔.

### 25.8 설계 범위 안의 결정(장부 기록 대기)

1. 긴급체포 보기 넷·죄명 고르기 정답 보기 글을 도구가 씀(뼈대 정답 규칙 그대로 — `cg.answer_from_skeleton` 이 대조). 오답 이유 목록과 사건별 고르기(sha256 순).
2. 여러 죄명 판결의 죄명 고르기 정답 = 판결 죄명 순 첫 죄명, 다른 판결 죄명은 오답 보기로 두지 않음.
3. 보기 포함 = 어절 단위(D2-0617 조율자 선택의 재실행 뒤 갈래를 이 회차가 적용).
4. `cg.k6_leak` 기록 쪽을 서류 단계에서도 돌림(같은 규칙 · 앞당김) — checks.yaml 의 단계 비움.
5. 뼈대 계산 꼴의 뼈대 정답 값은 풀이에 써도 됨.
6. 기록 작성 날짜(신고·조사·회보)를 도구가 정해 허용 날짜에 넣음(7·14·21일 뒤).
7. 원천 사실을 다시 적은 판결 문장을 문항 칸에서 뺌(번호는 그대로).
8. 「…로 112 신고」 를 도로명 주소에서 뺌.
9. 판정 칸 인용 지시(원천 1~3개)·도구 몫 바꿈은 판정 대상 아님 — 점검표 문안 판 3.
10. 검사 판 `cg-check-4` → `cg-check-5`, 묶음 판 5 → 6(프롬프트 `cgr-3`·`cgq-3`·`cj-3`, skill `cg-render` 3·`cg-questions` 6·`cj-base` 4).
11. `[compat] commands = ["sheet"]` 유지 — 같은 fixture 로 기준 커밋(b00fb06)과 sheet 산출 id 같음(`ab37b19a7112`, 실행 시간·메모리 measure·경로가 든 run_context 만 다름) ㉠. first_look 시트 산출은 여전히 0.

### 25.9 시험

- `tests/test_cg7.py` 새 10(어절 포함 양성·음성 · 뼈대 정답 값 허용과 다른 값·판단 꼴 음성 · 서류 단계 법 적용 노출과 표지 없음 · 옮긴 구절 지적·안내 · 문항 번호 떼기·부정 발문·단답 갈래 · 긴급체포 보기 넷이 뼈대 정답·보기 규칙·길이를 지킴(가능·불가 × 세 사건) · 여러 죄명 정답 보기 글·핵심 · 기록 작성 날짜 허용과 그 밖 날짜 음성 · 원천 문장 빼기 · 「112 신고」 도로명 음성). `test_cg6.py` 의 「보기 포함 글자 그대로」 를 어절 단위로, 「정답 글이 기록에 그대로」 일반 안내 기대를 갈래 안내로 고침(뜻 바뀜 — 이 회차 결정). 음성 대조 ㉠: 다섯 규칙을 옛 동작으로 되돌리면 새 시험이 깨짐. 도구 시험 154 전부 통과. 계약·골든·음성 대조 전수는 test-engineer 몫.
