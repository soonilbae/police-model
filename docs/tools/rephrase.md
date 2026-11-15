# rephrase — 다르게쓰기(조각마다 뜻을 지킨 다른 글) — 계약 판 2(문안만, 구현 전)

> **상태(2026-11-12)**: 계약 **판 2** 문안 — 코드·`tools/rephrase/tool.toml`·레시피 단계·types.toml·gates.toml 은 아직 없음(아래 초안을 구현·배선 회차가 옮김). 공통 규약은 [`docs/design/generation-common.md`](../design/generation-common.md)(「생성 공통 §G…」) — 조각·상태 기계·열쇠·캐시·엔진·끝점·하네스(생성·판정 에이전트)·단일 모델·정리·숫자 표기·오염 대조·감사·타입·게이트·파일럿 세로 한 줄(§G15)이 거기 한 벌로 있고, 이 문서는 다르게쓰기 고유의 것만 적습니다. 판 1(2026-11-11)과 달라진 곳은 「판 2」로 표시.
>
> **근거**: D2-0436 ①③ · D2-0437 ①~④·⑦ · D2-0438 · D2-0439 · **D2-0441**(원격 HTTP 끝점 · deepagents · 흐름 고정) · **D2-0442**(한 run = 한 모델) · 사람 지시 2026-11-12(두 갈래 병렬 파일럿·비교표 한 명령 · 판정에도 deep agents) · D2-0268 · D2-0266 ③ · D2-0132 ①②⑤ · D2-0130 ③·D2-0210 ④·D2-0212 ① · D2-0092 ②. 조사 `docs/research/2026-11-12_deepagents-generation-harness.md` · `2026-11-11_rephrase-tool-deep-review.md` · `2026-10-30_rephrase-diversity.md`.
>
> **이름**: `rephrase`(판 1 그대로).

## 1. 하는 일 · 하지 않는 일

| 함 | 하지 않음(누가 하나) |
|---|---|
| `source_chunks` 의 조각마다 **변종**(문체 × 독자)을 그 run 의 **한 모델**로 생성하고, 생성 공통 §G3 상태 기계(생성 에이전트 → 1차 결정적 검사 → 1차 탈락분 재시도 1회 → 같은 모델 판정 에이전트)를 통과한 것만 냄. 모든 단위의 상태·모든 모델 호출을 장부에 적음 | 원문을 얼마나·어느 바퀴에 대신할지, 원문 → 다르게쓰기 → QA 잇기(mix) · 문답(qagen) · 평가 문항(만들지 않음) |
| 법령·행정규칙은 **문언 고정 변종만**(§3.3) | 법률 낱말 바꾸기·쉬운 말·항호 순서 섞기(D2-0268 ③ 금지) |
| 감사 시트 내보내기(`sheet`) · 파일럿 비교표(`compare`) · (다음 회차) 감사 판정(`audit`) | 사람 판정 자체 · 모델 고르기(사람) |

- **재서술의 재서술 금지**: 입력 조각의 원천 문서가 생성물이면 `skipped(generated_input)`.
- 조각 하나가 실패해도 그 문서의 다른 조각 변종은 그대로 씀(D2-0438 ②).

## 2. 입력과 출력(판 2)

| 명령 | 소비(역할: 타입) | 산출(역할: 타입) |
|---|---|---|
| `generate` | `chunks`: source_chunks(권리 전달, action `train`) · `registry`: id_registry · `blocklist`: blocklist · `eval_index`: ngram_index(선택) · `reuse`: generation_units(선택 — 같은 도구·**같은 모델**) · `audit`: gen_audit(`scope = all` 에서 필수, `pilot` 에서 금지) | `pieces`: synthetic_text_jsonl(채택분만) · `units`: generation_units(전부 + 호출 기록) |
| `sheet` | `arms`: generation_units·`pieces`(한 갈래의 파일럿 산출) · `prior`: gen_audit(선택 — 2단계, 다음 회차) | `sheet`: audit_sheet(양식 파일 포함) |
| `compare` | `arms`: generation_units(**many** — 갈래 여럿, qagen 장부도 받음) · `audits`: gen_audit(many, 선택) | `report`: gen_compare(생성 공통 §G15.7) |
| `audit`(다음 회차) | `sheet` · `judgments`: audit_judgments · `prior` | `audit`: gen_audit |

- 판 1 의 `generator`·`judge`(model_receipt) 입력은 **지움** — 모델은 each_model 이 넣는 파라미터 `model`(등록부 항목) 하나, 끝점은 `pmodel.toml` 끝점 표(생성 공통 §G5.2·§G6.3).
- 원천: 판 1 의 「원천 하나 = run 하나」는 대량 생성(`scope = all`)에 그대로. 파일럿은 층화 표본 산출 하나(`chunk sample`)를 모델 갈래마다 한 run 으로 읽음. KCI 대량 범위 = config `rephrase.source_scope.kci`(Q2-160).

## 3. 규칙

### 3.1 변종 배정 · skill 고르기

- 조각마다 변종 수 `variants`(config `rephrase.variants_per_chunk`, 제안 1 — Q2-156 뒤 다시). 변종 j 의 (문체, 독자) = 허용 조합을 `sha256("assign:<seed>:<unit_id>:<조합>")` 순으로 늘어놓은 j 번째(판 1 그대로).
- 문체 = `explanatory`·`plain_language`·`structured_summary`(물음 이끔 없음 — D2-0268 ①; config `synth.rephrase.styles` 의 `question_led` 는 배선 회차에 지움). 독자 = `officer`·`examinee`·`citizen`.
- **자료가 있는 곳(단계 2)**: skill·프롬프트 틀·출력 스키마·LLM 도구 정의·판정 점검표·결정 검사 목록·레코드 꼴은 **`tools/rephrase/pack/`**(생성기 묶음 `cpt-rephrase`, 선언 `pack.yaml` `pack-1` — [`docs/design/generation-engine.md`](../design/generation-engine.md) §E4)의 **파일**이다. skill 폴더 이름(`rp-base`·`rj-src-kci` …)은 그대로. 코드가 아는 것은 이름뿐(코드 플러그인 — `rpreq`(요청 쪽)·`rpchk`(검사 쪽), 등록 `plugins*.py`). 아래 skill 이어 붙이기 규칙은 `pack.yaml compose` 가 정본이다.
- **생성 skill(판 2)**: `rp-base` + `rp-src-<원천 갈래>` + `rp-style-<문체>`(법령 `quoted_explain` 이면 `rp-law-quoted-explain`) — 이 순서로 코드가 이어 시스템 프롬프트에 넣음. 독자는 skill 이 아니라 사용자 메시지의 변수. 원천 갈래 = 조각의 원천을 config `synth.generation.pilot.strata` 표로 갈래 이름에 맞춘 것(대량에서도 같은 표). 자리 `tools/rephrase/skills/<이름>/SKILL.md`(생성 공통 §G6.5). 판 1 의 프롬프트 판 `rp-1/*.txt` 를 대체 — 사용자 메시지 틀은 `prompts/rp-2/user.txt`(조각 글·독자·변종 지시 자리), 해시가 `unit_key.prompt` 에 듦.
- **생성 칸 도구**: `read_neighbor` · `check_draft`(Q2-162 로 끄면 빠짐) · `law_full_name`(법령·행정규칙 조각만) — 생성 공통 §G6.1. 최종 답 = 구조 출력 `{text}`.

### 3.2 정리(검사 전)

생성 공통 §G7.1 `clean-gen-1`(머리·꼬리 상투어, 원문에 없는 `※`·「참고:」 류 덧붙인 설명 제거, 감싼 따옴표·울타리). 판 1 §3.2 의 규칙을 넓힌 것.

### 3.3 법령·행정규칙 — 문언 고정(판 1 그대로)

변종 종류 `name_expand`(규칙)·`frame`(규칙)·`quoted_explain`(모델) · 검사 `rp.law_verbatim` · 쉬운 말 문체는 법령에 배정하지 않음. 규칙 변종(GPU·끝점 없음)도 C1 을 거치고, **C2 판정 에이전트도 거침**(한 run 의 같은 모델 — 규칙 코드 결함을 판정이 보는 몫은 measure `rephrase.rule_variant_c2_fail` 로 따로).

### 3.4 검사 — C1 결정적(전수) + C2 같은 모델 판정 에이전트(전수)

C1(생성 공통 §G3 — 하나라도 실패하면 C1 탈락 → 재시도 1회):

| 검사 id | 뜻(정본 = `factcheck.py`·`gencore.py`) |
|---|---|
| `c1.form_parse` | 구조 출력 `{text}` 해석 |
| `c1.refusal` · `c1.empty_form` | 거절문·빈 양식(정리 뒤 빔 포함) |
| `c1.think_leak` | 생각 샘(생성 공통 §G5.3 — 판 2.5: 추론을 따로 칸에 내는 모델은 그 칸을 샘으로 세지 않고 추론 토큰을 빼 재며, 도구 호출의 이름·인수를 보인 글자로 셈) |
| `c1.truncated` | `finish_reason = length` |
| `c1.call_limit` | 생성 칸 모델 호출 상한 도달 |
| `rp.numbers` | 숫자·날짜·기간 값 다중집합이 같음(`numnorm-1` — 생성 공통 §G7.2). **판 2.9(`fc-8`)**: 법령·행정규칙 `quoted_explain` 은 원문에 있는 값이 인용+풀이로 원문보다 더 자주 나오는 것을 허용(원문에 없는 값·빠진 값은 그대로 탈락, `rp.conditions` 의 「both」 갈래도 원문의 2배까지), 날짜·개정 이력 주석·목록 번호 탐지기 오탐 고침 |
| ~~`rp.boundary_pairs`~~ | 「수치 + 경계어」 짝 보존(`synth.legal_boundary_terms`) — **판 2.13: `rp.numbers` 의 한 갈래로 합침**(c1 표 줄 없음, 경계어 목록이 비면 그 갈래만 기록만) |
| `rp.modality` · `rp.polarity` | 양태·극성 대응(극성은 config 에서 빼 기록만) |
| ~~`rp.proviso`~~ | 「다만」 단서 대응 — **판 2.13: `rp.conditions` 의 한 갈래로 합침** |
| `rp.no_new_entities` | 원문에 없는 수·조문·법령 이름·사람 이름 꼴 없음 |
| `rp.law_verbatim` | §3.3(법령·행정규칙만) |
| `rp.length_ratio` | 출력 ÷ 원문 글자 수 0.5~2.0(계약 상수 — 파일럿 분포로 다음 판 조정) |
| `rp.hedges` | **판 2.7** 정도어·완곡 표현(다소·아주·전혀·일부·대체로·「~것으로 알려진다/보인다」·「~경우가 많다」·「~할 수 있다」 — **판 2.10**: 「많은 경우에」·「급작스럽게·급격히·점차·서서히」·「아무런」 갈래 더함)의 갈래별 수가 줄거나, 원문에 없던 「~것으로 보인다」·「가능성이 있다」 가 생기면 탈락(`fact_checks` 의 `hedges` 로 켬 — 끄면 기록만) |
| `rp.legal_terms` | **판 2.7** 개정·시행 문언(…로 한다·시행한다·폐지한다·신설한다·삭제한다·준용한다 — 법령·행정규칙 층은 글 전체, 그 밖은 조문이 든 문장)·바꿔 말하면 안 되는 법률 용어(지급제시·손괴·대위변제 …)의 수가 줄거나 원문이 정의한 용어(「…」란 / 라 한다 / 이하 「…」)가 출력에 없으면 탈락(`legal_terms` 로 켬). **판 2.10**: ① 서로 바꿔 쓰면 안 되는 낱말 갈래(위촉·임명·선임 / 발령·공포·시행 / 경찰청장·시·도경찰청장·청장 / 지체 없이·즉시)가 글 전체 수나 인용+풀이 짝의 풀이에서 바뀜 ② 풀이의 기간 단위 바뀜(30일 이내 → 한 달 안에) ③ (법령 인용+풀이) 인용이 「다만」 단서 앞에서 끝남·개정 이력 표지·항 번호 줄어듦 ④ 원문이 ‘ ’·「 」 로 묶은 짧은 명사구가 사라지거나 전문 용어 목록(가시성 …)의 수가 줆 |
| `rp.structured_keep` | **판 2.10** 구조 요약 문체만: 원문 글자 4-gram 94% 이상이 출력에 남음(문장을 다시 쓰면 탈락) · 소제목 낱말이 원문에 있음 · 글머리표 뒤 제목 표지(「- ### 04」)·단계 표지 수 줄어듦 · 개정 이력 표지(`<개정>`·`<신설>`·`[전문개정]`·`[제목개정]`)·항 번호(①~) 수 줄어듦 탈락(항상 켬 — 그 밖의 문체는 skip) |
| `rp.diversity` | **판 2.11**(D2-0466 — `fact_checks` 의 `diversity` 로 켬, 끄면 c1 표에 안 나오고 측정·장부 기록만) 다르게 쓴 글로 인정할 **최소 다양성**. 자유 글 = 출력에서 「」 인용·마크다운 표 줄·제목 줄·값 어절(숫자·번호·개정 이력 표지·경계어)을 뺀 글. 탈락: 완전 복사(공백 무시) · 자유 글 **새 2-그램 몫**(공백 제거 2-그램 다중집합 차 — v1 자) < 문체별 `diversity_floor`(설명형·쉬운 말 0.10 · 구조 요약 0.08 · 인용 풀이는 인용 밖 풀이 글 0.15) · 원문과의 **어절 5-그램 자카드** > `jaccard_max`(0.5). 자유 글이 80자(공백 제외) 미만이면 재지 못함(`not_applicable` — skip, 탈락도 유효 채택도 아님). 재시도 되먹임은 원문과 20자 이상 똑같은 구간(상위 3개)을 보이고 「문장 구조부터 새로 쓰라」고 안내 |
| ~~`rp.truncation`~~ | **판 2.13: `rp.fluency` 로 합침 — 줄 끝 「…」(U1)만 탈락, 글 끝 끝맺지 못함·이어지다 만 문단은 지움.** 판 2.12(D2-0467 — `fact_checks` 의 `truncation` 으로 켬, 끄면 c1 표에 안 나옴) 끊긴 문장: 원문에 없던 줄 끝 「…」(수가 원문보다 많음) · 글 끝 줄(40자 이상)이 연결어미·조사로 끝났는데 원문 끝은 끝맺음 · 그렇게 끝난 문단이 원문보다 많음(마지막 어절이 한 글자 조사이거나 명사로 끝나면 아님) |
| ~~`rp.joined_words`~~ | **판 2.13: `rp.fluency` 로 합침.** 판 2.12(`joined_words`) 원문에 없는 붙여 쓰기 비문: 「대한기대」(「에 대한/위한/관한/의한/통한」+뒤 낱말 — 정식 이름 「대한민국」 등·활용 「의한다」 제외, 원문에 같은 붙임이 있어도 **앞낱말까지 같을 때만** 허용) · 「확인하려면도」(「~려면」+조사) · 조사 겹침(「을을」) · 「실시2한다」(번호 숫자에 어미) · 「책무성의 대한」 |
| ~~`rp.qualifiers`~~ | **판 2.13: `rp.hedges` 로 합침 — 권장·완곡(W1)과 인용 뒤 풀이의 권장·완곡어 대조(W8)만 탈락, 급·대상이 된·오직·최소한·병렬 항목·편집 표지 풀이는 기록만.** 판 2.12(`qualifiers`) 한정어·권장어 탈락: 권장·완곡(가급적·되도록·원칙(적으로)·권장한다·바람직하다 — 「이 되도록 하며」의 되도록은 아님) · 「급」(급핸들·급제동 …) · 「대상이 된」 · 오직·단지 · 최소한·최대한·적어도 의 **수가 원문보다 줄면**(비슷한 말 허용) 탈락, 「주·정차」→「주차」(한 글자 앞 항목 줄임꼴의 뒤 항목 탈락). quoted_explain 은 글 전체 수가 아니라 **인용마다** 인용 속 권장어·급·대상이 된 이 바로 뒤 풀이에 이어지는지(법령명 「」 가 낀 바깥 인용 하나로 셈), 원문 이름 붙은 편집 표지 「<단서 생략>」 뒤에 「생략된다·삭제한다」 가 이어진 풀이 탈락. 켜면 생성 프롬프트 보존 목록에 한정어 줄이 더해짐 |
| `rp.structure_added` | **판 2.7** 원문에 없는 제목(`#`·제목형 짧은 줄)·글머리표(`-`·`•`)·영문자 목록(a. b.)·「1)」 목록이 생기거나 가. 나. 가 a. b. 로 바뀌면 탈락(항상 켬 — 구조 요약 문체는 건너뜀) |
| `rp.broken_chars` | **판 2.7** 원문에 없는 희귀 한글 음절(corpus 조각 20개 미만 — 「싞」 류)·대체 문자·제어 문자·낱자모가 출력에 생기면 탈락(항상 켬) |
| `rp.eval_match` | 출력 쪽 「같음」(생성 공통 §G7.3) |

C2(생성 공통 §G6.2 — 재시도분도 반드시 거침, 탈락이면 재시도 없음 — **판 2.9 선택 `c2_retry`**: 켜면 판정 탈락(`fail`)도 단위가 재시도를 안 썼을 때 한 번 되돌림, 단위당 생성 ≤ 2. 프롬프트 `rj-6` 는 사용자 메시지에 `문체:` 줄을 넣고 skill `rj-base` 7 의 「문체별 허용」이 `nothing_added`·`no_added_structure` 의 허용 범위를 문체별로 정함):

| 검사 id | 뜻 |
|---|---|
| `rp.judge` | **같은 모델의 판정 에이전트**(새 에이전트·작성자 가림): 판정 skill `rj-base` + `rj-src-<원천 갈래>`(+ 법령 `rj-law-verbatim`), 판정 도구 `read_source`·`read_neighbor`·`verify_quote`·`get_c1_results`. 최종 구조 출력 `{verdict, reasons ⊆ RJ_REASONS_V1, quotes[{claim, quote}]}` — 판정 지시는 「원문 ⇒ 후보, 후보 ⇒ 원문 양방향으로 빠짐·더함·조건 바뀜이 없는가, 후보의 주장마다 원문 근거 인용」. 판정 호출 상한 `synth.generation.judge_max_model_calls`(Q2-162). 사용자 메시지 틀 `prompts/rj-2/user.txt`(판 2.5 이후 `rj-4`, **판 2.7 `rj-5`**). **판 2.7: skill `rj-base` 6 — 구조 출력 `checklist` 가 verdict 앞에 열세 항목(`RJ_CHECKLIST_V2`: 열 항목 + `hedges_kept`·`legal_terms_kept`·`no_added_structure`)을 모두 채우고, 코드가 항목 빠짐(`c2.parse`)·false 인데 pass(→ fail)를 막음** |
| `c2.quote_missing` · `c2.no_quote` | 코드가 인용을 다시 대조(생성 공통 §G6.2 ⑤) |
| `c2.judge_incomplete` | 판정 호출 상한 도달 — 탈락 |

- 판 1 의 `judge_share`(표본 판정)는 **지움** — D2-0441 ④ 「재시도분도 2차 검증을 반드시 거침」이 전수를 뜻함(Q2-159 의 다르게쓰기 몫이 이것으로 닫힘 — 조율자 확인 항목).
- `rp.eval_similar` 는 C2 가 아니라 표지(생성 공통 §G7.3, 색인 없으면 null).
- **다양성은 measure**(판 2.11 확장): `rephrase.diversity{<문체>: {novel_bigram_p50, p90, n}(판 1 자 그대로) + free{n, novel_bigram{p10,p50,p90}, jaccard5{…}, exact_copy, floor_met, below_floor, not_applicable}}` · 판 비교의 주 지표 `rephrase.effective_accept_rate`(채택이면서 다양성 하한 통과 ÷ 생성이 돈 단위) · 0.80 초과 변종 표지 `diversity_high`(조각 레코드 `flags` 는 types.toml 의 닫힌 목록이라 그대로 — 하한 미달 표지는 단위 장부 줄의 `diversity`·`below_floor`).
- 원칙 9 ② 여섯 항목 대응(판 1 그대로).

### 3.5 결정성·순서

입력 조각 id 순 → 변종 순으로 단위를 만들고(요청은 동시성 상한 안에서 병렬), 산출 줄 = id 오름차순. 시드·배정은 생성 공통 §G4.2 규칙만. `determinism = "nondeterministic"`.

## 4. 파라미터(계약 판 2, `pmodel_rephrase.params:RephraseParams`)

| 이름 | 꼴 | 출처 | 뜻 |
|---|---|---|---|
| 입력 역할들 | `{ref, content_id, path}`(many 역할은 목록) | spine | §2 |
| `model` | 등록부 항목 + `name`·`use = generator` | spine(each_model — S-G7) | 생성 공통 §G6.3. 등록부 항목의 `chat_template_kwargs`·`license`·`family`·`revision` 을 읽음. **판 2.5 새 선택 칸**: `request_fields`(요청 몸통 최상위 칸으로 그대로 — 예 gpt-oss `{reasoning_effort: low}`, 예약 칸(`model`·`messages`·`seed`·`tools`·`tool_choice`·`response_format`·샘플링·`max_tokens`·`chat_template_kwargs`)은 못 덮음)·`reasoning_channel`(`separate` = 추론을 따로 칸에 내는 모델 — `thinking.reasoning_channel: separate` 와 같은 뜻, `thinking.off_method: none`)·없으면 옛 동작 |
| `paired_models` | `{생성 모델 이름: 판정 모델 이름}` \| null | 레시피 params(기본 null) | **판 2.5 교차 판정** — 이 run 의 모델이 열쇠이면 2차 판정·망침 표본 칸 전부를 판정 모델 끝점(env `PMODEL_PAIRED_ENDPOINT`, spine 이 `PMODEL_ENDPOINT` 와 같은 JSON 꼴로 넘김)으로. 없으면 같은 모델이 판정(옛 동작). 생성 공통 §G15 판 2.5 |
| `paired_model_specs` | `{판정 모델 이름: 등록부 항목}` \| null | 레시피 params | `paired_models` 가 가리키는 판정 모델의 등록부 항목(`model` 과 같은 꼴, `name`·`use` 는 생략 가능, 틀 변수 `chat_template_kwargs` 도 생략 가능). `paired_models` 의 모든 값이 여기 있어야 함(모델 검증) |
| `scope` | enum `pilot`·`all` | config 배선 키(`synth.generation.pilot.scope_value` 등 — 리터럴 자리가 없어서) | 파일럿 = 입력 표본 조각 전부, 대량 = 원천 조각 전부 |
| `harness` | enum `agent`·`single_call` | config `synth.generation.harness` | 생성 칸 꼴(판정 칸은 언제나 에이전트) |
| `agent_max_model_calls` · `judge_max_model_calls` | int 1~10 \| null | config `synth.generation.*` | Q2-162 — null 이면 precheck `params.decided` 거부 |
| `judge_max_tokens` | int 256~32768 \| null | (배선 없음 — 사람이 필요할 때만 config 에 연결) | 2차 판정·망침 표본 칸(C2)의 요청 `max_tokens` — null 이면 계약 상수 2048(정체성·열쇠 옛 바이트 그대로), 값을 주면 요청·호출 열쇠·단위 열쇠에 들어감(생성 칸·끝점 검사 그대로) |
| `c2_retry` | bool(기본 false) | config `synth.generation.c2_retry`(**판 2.9 — 배선은 조율자**) | 2차 판정 탈락(`fail`, 해석 실패·인용 없음 제외)을 점검 항목·이유·근거 인용의 쉬운 말 피드백으로 단위당 한 번 다시 생성(C1 재시도를 이미 썼으면 안 함, 재시도 글은 C1 과 새 판정을 거침). false 면 정체성·열쇠·장부가 옛 바이트 그대로. 둘째 시도 줄 `retry_trigger`(c1\|c2), 첫 시도 줄 `c2`, measure `rephrase.c2_retry` |
| `n_candidates` | int 1~8(기본 1, 권장 3) | config `rephrase.n_candidates`(**판 2.11 — 배선은 조율자**) | n-best — 단위의 **첫 생성 바퀴**에서 독립 시드로 이만큼 후보를 만들어 C1 을 전부 돌리고, 모든 검사를 통과한 것 가운데 다양성이 가장 높은 것(같으면 자카드가 낮은 것) **하나만** C2 에 보냄. 통과한 후보가 없으면 탈락 검사가 가장 적은 후보가 재시도 피드백의 지난 초안. 재시도는 단일 생성(단위당 생성 바퀴 ≤ 2). 1 이면 정체성·열쇠·장부가 옛 바이트 그대로 |
| `diversity_floor` · `jaccard_max` | `{문체: 0~1}`(기본 `{explanatory 0.10, plain_language 0.10, structured_summary 0.08, quoted_explain 0.15}`) · float (0,1](기본 0.5) | config `rephrase.diversity_floor`·`rephrase.jaccard_max`(**판 2.11 — 배선은 조율자**) | `rp.diversity` 의 문체별 새 2-그램 몫 하한과 5-그램 자카드 상한. `diversity` 검사를 안 켜도 measure·장부의 「하한 통과」 기준으로 씀(기본값이고 검사를 안 켰으면 정체성에서 빠짐) |
| `self_check_tool` | bool \| null | config `synth.generation.self_check_tool` | Q2-162 |
| `http_retries` · `abort_after_consecutive_failures` | int | config `synth.generation.*` | 생성 공통 §G5.4 |
| `judge_probes` | int ≥ 0 | config `synth.generation.judge_probes` | 생성 공통 §G6.2 ⑧ |
| `sampling` | `{<등록부 이름>: {temperature, top_p, top_k, presence_penalty, max_tokens_ratio}}` | config `synth.generation.sampling` | 생성 칸만(판정·왕복은 계약 상수). 도구는 `model.name` 의 항목을 씀 — 없으면 `params.decided` 거부 |
| `variants` · `styles` · `audiences` · `law_variant_kinds` · `law_rule_share` | | config `rephrase.*` | §3.1·§3.3 |
| `diversity_mode` | enum `enforce`(기본 — 옛 동작)·`record` | config `rephrase.diversity_mode`(판 2.13 새 키) | `fact_checks` 에 `diversity` 가 있을 때만 뜻이 있음. record = **완전 복사만 탈락**, 새 2-그램 몫 하한·자카드 상한 미달은 탈락시키지 않고 기록만(단위 줄 `diversity`·`below_floor`, measure `effective_accept_rate.floor_mode`). 기본값이면 `params_hash`·열쇠가 옛 바이트 그대로 |
| `fact_checks` · `boundary_terms` · `min_chars` | `fact_checks` ⊂ {numbers, polarity, modality, proviso, fluency, **conditions, table_rows**(판 2.5), **hedges, legal_terms**(판 2.7), **diversity**(판 2.11), **truncation, joined_words, qualifiers**(판 2.12 — **판 2.13 부터 합친 검사의 별칭**: proviso→conditions · truncation·joined_words→fluency · qualifiers→hedges. 옛 config 를 안 고쳐도 돌며 별칭이 든 검사를 켬)} | config `synth.*`(기존) | §3.4. `conditions`(rp.conditions)·`table_rows`(rp.table_rows)는 켜야 탈락 판정(끄면 기록만), `rp.format_artifacts` 는 항상 켬. `hedges`(rp.hedges)·`legal_terms`(rp.legal_terms)도 켜야 탈락 판정(끄면 기록만), `rp.structure_added`·`rp.broken_chars`·`rp.structured_keep`(판 2.10) 은 항상 켬 |
| `training_licenses` | 문자열 목록 | config `base_model.training_licenses` | 생성 공통 §G6.3(scope all 에서만 막음) |
| `source_scope` | `{all}` \| `{fraction: p}` \| null | config `rephrase.source_scope.<원천>` | KCI(scope all) |
| `part` · `subsets` | `{of, take, by: chunk\|doc}` \| null · `{층: 같은 꼴}` \| null | config `synth.generation.bulk.pilot_part.rephrase`(시범 단계만) · (2단계 보류 — 키 없음) | **엔진 gc-11 공통** — 해시 몫(시범 = 몫 일부, 전체 = null)·원천별 부분 몫(위 `source_scope` 의 구현 꼴 — 논문 10% = `{kci: {of: 10, take: [0]}}`, 형사 판례 문서 절반 = `{precedent: {of: 2, take: [0], by: doc}}`). 실행 쪽 — 요청 바이트 불변 |
| `police_ministries` · `src_filters` | 문자열 목록 \| null · `{층: {원천 필드: 값 목록}}` \| null | config `synth.generation.pilot.police_ministries` · (보류) | **엔진 gc-11 공통** — 경찰 소관 거름(법령 `소관부처`·행정규칙 `소관부처명`)·원천 필드 거름(판례 `사건종류명` 등). 빠진 조각은 `skipped(ministry)`·`skipped(src_field)` |
| `concurrency` | int \| null | config `synth.generation.bulk.concurrency` | 엔진 gc-11 — 동시 단위 수(null = 끝점 표 `max_concurrency`) |
| `exclude_addenda` | bool(기본 false = 옛 동작) | config `rephrase.exclude_addenda`(대량 단계만) | D2-0498 ② — 법령·행정규칙 부칙 조각(`metadata.doc_kind` ∈ {law_addenda, admrul_addenda}) `skipped(addenda)`. sftgen·qagen 과 같은 뜻(기본값만 다름 — 지난 장부 재생을 그대로 두려고) |
| `held_granularity` | enum `doc`(기본 — 옛 동작)·`item` | config `rephrase.held_granularity`(대량 단계만) | D2-0498 ② — `item` 이면 sftgen 과 같은 조항 대응(`heldmap.py` 복사)으로 보존 조항에 걸친 조각만 뺌(문서째 보존은 문서째) |
| `seed` | int ≥ 0 | config `synth.generation.seed` | 생성 공통 §G4.2 |
| `engine` | enum `openai_http`·`fake`·`replay` | 도구 기본 `openai_http` | 생성 공통 §G5.1 · **`replay` = 장부 재생(엔진 설계 §E2.5) — `reuse` 필수, 끝점 사실은 기준 장부 units.json, 모델·네트워크 호출 0, env 로 엔진을 덮어쓰지 않음(판 2.1)** |
| `limit` | int \| null | spine | 공통 §A3 |
| `log_level` · `num_workers` | | — | log_level 만 cache_ignore(num_workers 는 비결정 도구라 cache_ignore 아님 — D2-0031, 판 2.1) |

`sheet`: `seed` · `stage1_items`(`synth.answer_audit.sample_items`) · `corrupted_items`(`synth.run_guards.calibration_corrupted_items`) · `frame`(`synth.answer_audit.frame` — Q2-154). `compare`: `training_licenses`. 판 1 의 `pilot_chunks`·`generator`·`judge`·`judge_share`·`max_attempts` 는 지움. `[parameters]` 표는 `pmodel toolspec` 생성물(구현 때).

## 5. precheck · postcheck

- precheck(`generate`): 공통 §A5 + `inputs.chunks_lineage` · `params.decided`(Q2-162 값·샘플링 항목) · `params.style_allowed` · `model.served`(등록부 항목에 `chat_template_kwargs` 있음) · **끝점 0번 검사** `endpoint.declared`·`endpoint.key_present`·`endpoint.reachable`·`endpoint.model_matches`·`endpoint.think_off`·`endpoint.tool_calls`·`endpoint.json_schema`·`endpoint.fixed_prompt_tokens`(생성 공통 §G15.4) · `network.endpoint_only`·`env.no_tracing` · `skills.present`(고른 skill 파일이 모두 있고 머리 꼴이 맞음)·`skills.version_bumped` · `generator.license_allowed`(**scope all 에서만 막음**, pilot 은 기록) · `scope.decided`(KCI) · `audit.passed`·`audit.same_setup`·`pilot.fact_check_within`(scope all — 다음 회차) · `audit.forbidden_in_pilot` · `reuse.same_tool`·`reuse.same_model` · `rights.train_allowed`.
  - 〔2026-11-14 — 생성 엔진 판 2·3(gc-4~gc-6)이 더한 엔진 공통 항목, 구현 = 엔진 `gencheck.COMMON_PRECHECK`(엔진 설계 §E2.3)〕 `pack.valid`·`pack.version_bumped`·`pack.output_matches`(묶음 선언·판 올림·산출 꼴) · `plugins.registered`(묶음이 부르는 플러그인 이름이 등록됨 — 오류 `plugin_unknown`) · `replay.reuse_present`(`engine = replay` 이면 `reuse` 입력 필수 — 오류 `replay_needs_reuse`) · **`endpoint.roles`**(모델 역할 한도 — 생성 모델 하나·판정 모델 하나, 넘으면 오류 `role_model_not_allowed`; `--precheck-only` 로 잡힘 — 엔진 설계 §E3.6·§E9.9 ②). 위 목록의 `env.no_tracing` 은 단계 2 에서 지웠다(추적 변수는 `gencli.main` 이 지움 — 엔진 설계 §E9.7). 공통 §A5 항목(`params.*`·`inputs.manifest`·`inputs.not_sample`·`inputs.boundary_recheck`·`upstream.revoked`·`output.dir_writable`·`output.by_key`)의 이름 목록 정본은 `tool.toml [precheck] items`.
- precheck(`compare`): `compare.same_setup` · `compare.pilot_only`(모든 장부 scope pilot).
- postcheck `pieces`: types `synthetic_text_jsonl` checks ∪ requires(`gen.unit_lineage`·`gen.no_held_out`·`gen.single_model`) + `rp.recheck`(C1 결정적 검사를 산출에서 처음부터 다시 — 생성 모듈과 따로 import) · `rp.quotes_recheck`(C2 인용을 장부에서 다시 대조) · `rp.units_agree` · `gen.use_matches_scope` · `rephrase.ledger_closure` · `rephrase.no_absolute_paths` · 공통 셋.
- postcheck `units`: types `generation_units` checks ∪ requires(`units.covers_input`·`gen.no_secrets`) + `rephrase.ledger_closure` · `calls.single_model`.
- postcheck `sheet`: types 검사 + `audit.frame_recompute`. `report`: `compare.recompute`.

## 6. measures 와 손실 장부(판 2)

`rephrase.status{generated, check_failed{c1, c2}, gen_failed{transport, http_4xx}, skipped{held_out, short, generated_input, out_of_scope}}` · 생성 공통 §G15.5 의 파일럿 measure 전부(접두 `rephrase.` — `c1_pass_first`·`retry_recovery`·`c2_pass`·`accept_rate`·`reasons`·`refusal_empty_rate`·`think_leak_rate`·`call_limit_rate`·`throughput`·`latency_ms`·`calls_per_unit`·`self_check_calls`·`tokens`·`tokens_by_cell`·`calls`·`judge_calls_per_unit`·`judge_probe`·`diversity`·`chunk_tokens`·`cleanup`·`models_used`·`endpoint`) · `rephrase.rule_variant_c2_fail` · `rephrase.checks{<검사 id>: {run, failed}}`(선언한 검사마다 run > 0 — `synth.run_guards.declared_checks_must_run`) · `rephrase.eval{match_dropped, similar_flagged, index}` · `rephrase.held_out_overlap{…}`·`rephrase.held_out_overlap_total` · `rephrase.ledger` · 공통 §A3 넷. 판 1 의 `rephrase.judge{sampled, failed}`·`gpu_seconds_per_accepted_mtok`·`by_family` 는 지움(전수 판정·끝점이라 GPU 초를 모름 — 대신 `tokens.per_accepted`·`throughput`, 갈래 비교는 `compare`). 감사 measure 는 판 1 그대로(다음 회차).

## 7. 오류(recovery 재료)

공통 §A5 + 다음. 문구 꼴 = 무엇이/왜/어떻게.

| 이름 | class | recovery |
|---|---|---|
| `endpoint_not_declared` | config | 「이 모델의 끝점 표가 이 기계 설정에 없습니다 — `pmodel.toml` 에 `[endpoints."<등록부 이름>"]`(url·key_env·model·max_len)를 적은 뒤 같은 명령」 |
| `endpoint_key_missing` | environment | 「인증 키 변수 <변수 이름> 이 비어 있습니다 — 저장소 밖 인증 파일(`pmodel.toml` 의 env_file)에 그 변수를 적은 뒤 같은 명령. 키 값은 화면·로그에 쓰지 않습니다」 |
| `endpoint_unavailable` | environment | 「끝점에 닿지 못했거나 연속 실패가 상한을 넘었습니다 — 서버가 떠 있는지 확인한 뒤 같은 명령(끝난 호출은 다시 보내지 않고 이어 합니다)」 |
| `endpoint_auth_failed` | environment | 「끝점이 인증을 거부했습니다(401/403) — 인증 파일의 키를 확인한 뒤 같은 명령」 |
| `endpoint_model_mismatch` | config | 「끝점이 서빙하는 모델(/v1/models)이 끝점 표의 model·max_len 과 다릅니다 — 끝점 표를 서버에 맞추거나 서버를 확인」 |
| `endpoint_no_tool_calls` | environment | 「끝점이 도구 호출을 돌려주지 않습니다(서버가 도구 호출 파서 없이 뜸) — 서버 기동 인자를 확인하거나, 대조 꼴로 돌리려면 config.local.yaml `synth.generation.harness: single_call`」 |
| `thinking_not_off` | config | 「생각 끄기 요청에도 끝점이 추론 글을 돌려줍니다 — 등록부 항목의 chat_template_kwargs 를 모델 카드·서버 틀에 맞게 고친 뒤 같은 명령」 |
| `params_undecided` | human | 「사람이 정할 값이 비어 있습니다(<키> — 열린 결정 Q2-162 등) — config.local.yaml 에 값을 적은 뒤 같은 명령」 |
| `skill_version_not_bumped` | config | 「skill <이름> 의 본문이 바뀌었는데 metadata.version 이 그대로입니다 — 판 번호를 올린 뒤 같은 명령」 |
| `generator_license_denied` | rights | 「이 생성 모델의 라이선스가 학습 허용 목록 밖입니다 — 파일럿(측정)만 되고 대량 생성은 안 됩니다. 다른 모델을 고르거나 사람 결정(Q2-161)」 |
| `compare_setup_mismatch` | input | 「비교할 갈래끼리 <칸> 이 다릅니다 — 같은 표본·skill 판·검사기로 갈래를 다시 돌린 뒤 비교」 |
| `replay_needs_reuse` | input | 「장부 재생(engine = replay)에는 재생할 기준 단위 장부(reuse)가 필요하고, 그 units.json 에 끝점 사실이 있어야 합니다 — reuse 에 이 판 이후로 만든 장부를 넣은 뒤 같은 명령」(판 2.1 — 엔진 설계 §E2.5, 추가만이라 계약 판 1 유지) |
| `replay_miss` | contract | 「재생 중 기준 장부에 없는 호출이 나왔습니다(보낸 호출은 0) — 메시지의 call_key·칸·단위·차례가 첫 차이」(끝 코드 1) |
| `audit_not_passed` · `audit_setup_changed` · `scope_undecided` · `sheet_stage_mismatch` · `judgments_incomplete` | | 판 1 문구 그대로(다음 회차 명령) |

판 1 의 `generator_receipt_mismatch`·`model_files_missing`·`judge_same_family`·`engine_unavailable` 은 지움. 단위 하나의 전송 오류·거절·검사 탈락은 **오류가 아니라 단위 상태**.

## 8. 표본 실행

공통 §A3 — `--limit N` 은 입력 조각의 앞 N(id 순). 표본 산출은 승격하지 않음 — 그래서 파일럿은 `scope = pilot` 의 정식 실행. 파일럿 0번 검사를 보려고 `--limit 4` 를 먼저(생성 공통 §G15.4). 외삽 `rephrase.extrapolated_full` 은 고정 몫(0번 검사·하네스 조립)을 뺀 비율 식.

## 9. tool.toml 초안(판 2)

```toml
[tool]
name = "rephrase"
version = "0.1.0"
contract_version = 1                 # 첫 구현 판(문서 판 2 는 계약 문안의 판 — 구현 전이라 tool.toml 은 1 에서 시작)
determinism = "nondeterministic"     # 원격 생성 — 재현은 호출 기록·캐시 재생으로(GN-04)
seeded = true
image = "pmodel/gen-agent"
entry = "pmodel_rephrase.cli:main"
precheck = "pmodel_rephrase.checks:precheck"
postcheck = "pmodel_rephrase.checks:postcheck"
params_model = "pmodel_rephrase.params:RephraseParams"
commands = ["generate", "sheet", "compare"]          # audit 는 다음 회차(S-G2 뒤) — 미리 넣지 않음
dev_commands = ["postcheck", "toolspec"]
network = false
cache_ignore = ["log_level"]

[commands.generate]
network = true                       # 끝점만(생성 공통 §G5.4) — 단계가 compute.network_stages 에 있을 때만 오프라인 env 를 벗음
[commands.sheet]
network = false
[commands.compare]
network = false

[run]
protocol = 1

[source]
include = ["tools/rephrase/src", "tools/rephrase/skills"]   # skill 을 고치면 run_key 가 바뀜(생성 공통 §G6.5)

[engines.openai_http]
image = "pmodel/gen-agent"
[engines.fake]
image = "pmodel/gen-agent"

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
type = "generation_units"
role = "reuse"
commands = ["generate"]
required = false          # 같은 도구·같은 모델(precheck reuse.same_model)
carries_rights = false

[[consumes]]
type = "gen_audit"
role = "audit"
commands = ["generate"]
required = false          # scope = all 에서 precheck audit.passed 가 요구, pilot 에서 금지(다음 회차)
carries_rights = false

[[consumes]]
type = "generation_units"
role = "arms"             # 산출 역할 units 와 이름이 겹치면 spine 이 parent 를 못 풂(prep cross 선례) — 소비 쪽을 arms 로
commands = ["sheet", "compare"]
required = true
many = true               # sheet 는 한 갈래 하나(precheck sheet.one_arm), compare 는 갈래 여럿
carries_rights = false

[[consumes]]
type = "synthetic_text_jsonl"
role = "pieces"
commands = ["sheet"]
required = true
carries_rights = false

[[consumes]]
type = "gen_audit"
role = "audits"
commands = ["compare"]
required = false
many = true               # 다음 회차 — 사람 감사 정확도 칸
carries_rights = false

[[produces]]
type = "synthetic_text_jsonl"
role = "pieces"
commands = ["generate"]
provenance_class = "synthetic"
parents = [{ role = "chunks", from = "chunks", carries_rights = true }, { role = "registry", from = "registry", carries_rights = false },
           { role = "blocklist", from = "blocklist", carries_rights = false }, { role = "reuse", from = "reuse", carries_rights = false }]
postcheck = ["layout.documents_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id",
             "text.nfc", "text.nonempty", "metadata.render", "metadata.triage_if_present", "metadata.origin_if_present", "metadata.doc_role_enum",
             "metadata.source_identity", "dialect.md_v1_syntax",          # is_a text_jsonl 상속
             "gen.fields", "gen.unit_lineage", "gen.no_held_out", "gen.single_model", "gen.use_matches_scope",
             "rp.recheck", "rp.quotes_recheck", "rp.units_agree", "rephrase.ledger_closure", "rephrase.no_absolute_paths",
             "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[[produces]]
type = "generation_units"
role = "units"
commands = ["generate"]
provenance_class = "synthetic"
parents = [{ role = "chunks", from = "chunks", carries_rights = true }]
postcheck = ["units.fields", "units.header", "units.order_by_id", "calls.fields", "calls.keys_resolve", "units.covers_input", "gen.no_secrets",
             "calls.single_model", "rephrase.ledger_closure", "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[[produces]]
type = "audit_sheet"
role = "sheet"
commands = ["sheet"]
provenance_class = "derived"
postcheck = ["sheet.fields", "audit.frame_recompute", "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[[produces]]
type = "gen_compare"
role = "report"
commands = ["compare"]
provenance_class = "derived"
postcheck = ["compare.fields", "compare.recompute", "artifact.measures_present", "artifact.resolved_config", "artifact.files_listed"]

[precheck]
items = ["params.outdated", "params.schema", "params.implemented", "params.decided", "params.style_allowed", "inputs.manifest", "inputs.not_sample",
         "inputs.boundary_recheck", "inputs.chunks_lineage", "upstream.revoked", "rights.train_allowed", "model.served",
         "endpoint.declared", "endpoint.key_present", "endpoint.reachable", "endpoint.model_matches", "endpoint.think_off", "endpoint.tool_calls",
         "endpoint.json_schema", "endpoint.fixed_prompt_tokens", "network.endpoint_only", "env.no_tracing", "skills.present", "skills.version_bumped",
         "generator.license_allowed", "scope.decided", "audit.forbidden_in_pilot", "reuse.same_tool", "reuse.same_model",
         "sheet.one_arm", "sheet.frame_decided", "compare.same_setup", "compare.pilot_only", "output.dir_writable", "output.by_key"]
# audit.passed·audit.same_setup·pilot.fact_check_within·judgments.complete·sheet.stage_matches 는 scope all·audit 명령과 함께 다음 회차에 더함(미리 넣지 않음)

[measures]
names = ["rephrase.status", "rephrase.c1_pass_first", "rephrase.retry_recovery", "rephrase.c2_pass", "rephrase.accept_rate", "rephrase.reasons",
         "rephrase.refusal_empty_rate", "rephrase.think_leak_rate", "rephrase.call_limit_rate", "rephrase.throughput", "rephrase.latency_ms",
         "rephrase.calls_per_unit", "rephrase.self_check_calls", "rephrase.tokens", "rephrase.tokens_by_cell", "rephrase.calls",
         "rephrase.judge_calls_per_unit", "rephrase.judge_probe", "rephrase.diversity", "rephrase.effective_accept_rate", "rephrase.nbest", "rephrase.chunk_tokens", "rephrase.cleanup",
         "rephrase.models_used", "rephrase.endpoint", "rephrase.rule_variant_c2_fail", "rephrase.checks", "rephrase.eval",
         "rephrase.held_out_overlap", "rephrase.held_out_overlap_total", "rephrase.ledger",
         "rephrase.compare.rows", "rephrase.compare.setup", "rephrase.compare.diff",
         "rephrase.sample", "rephrase.extrapolated_full", "rephrase.wall_seconds", "rephrase.peak_rss_mb"]

[errors]   # 공통 §A5 + §7 표(다음 회차 몫 제외)

[smoke]
max_seconds = 60
network = false            # engine = fake
```

`[compat]`: 없음 — 첫 구현 판.

## 10. 레시피 배선(초안)

파일럿 세로 한 줄 단계 `rephrase_pilot`(each_model `synth.generation.gen_models`, use generator — 두 갈래 병렬 `--jobs 2`) · `rephrase_pilot_sheet`(each_model) · `gen_pilot_compare`(이 도구의 `compare`, 두 도구 장부) — 텍스트는 생성 공통 §G15.3. `compute.network_stages` 에 `rephrase_pilot` 를 더함(대량 단계는 다음 회차). 판 1 의 `compute.external_gpu.stages` 문안은 폐기.

## 11. 수용 시험(RP — 번호는 구현 회차가 확정)

| # | 시험 | 음성 대조 |
|---|---|---|
| RP-01 | 결정적 검사 다섯(숫자·경계어 짝·양태·극성·단서)이 fixture 쌍에서 기대대로 | 각 검사를 끈 대역 → 망친 변종이 남아 `rp.recheck` 가 잡음 |
| RP-02 | 법령: `quoted_explain` 이 조문 문장을 바꾸면 `rp.law_verbatim` 실패, 쉬운 말은 법령에 배정 안 됨 | 공백만 다른 인용은 통과 |
| RP-03 | **생략**: 조각 셋 중 하나가 전송 실패(fake 손잡이) → 실행 completed, 그 조각 `gen_failed{transport}`, 나머지 변종은 산출에 있음, 장부 보존식 | 실패 조각 하나로 실행 전체를 실패시키는 대역 |
| RP-04 | 상태 기계(생성 공통 GN-06)를 rephrase 단위로 — 거절 → 재시도 1회 → 통과 → C2; C2 탈락 → 재시도 없음(**판 2.9**: `c2_retry` 를 켜면 판정 탈락 → 되돌림 1회 → 새 판정, 둘째 판정 탈락은 끝·셋째 생성 없음 — `test_pass_rate_gen.py`·`test_pass_rate_pure.py`) | 판 1 처럼 「검사 탈락은 재시도 없음」 대역 → 재시도 0 이라 잡힘 |
| RP-05 | 보존 단위 → `skipped(held_out)`, `held_out_overlap_total = 0`; 차단목록 열쇠와 같은 변종 → `rp.eval_match` | 보존 단위 대조를 끈 대역 → `gen.no_held_out` 실패 |
| RP-06 | 물음 이끔 문체 → `param_value_not_implemented` | — |
| RP-07 | 판정 에이전트 구조 출력이 pass 여도 인용이 원문에 없으면 탈락 · 이유 코드가 닫힌 목록 밖이면 `c2.parse` | 인용 재대조를 끈 대역 |
| RP-08 | skill 고르기: (법령, quoted_explain) → `rp-base`+`rp-src-law`+`rp-law-quoted-explain` 순서, 판정 skill 은 `rj-base`+`rj-src-law`+`rj-law-verbatim` · skill 본문만 바꾸고 version 그대로 → `skill_version_not_bumped` | — |
| RP-09 | `compare`: 두 갈래 fixture 장부 → 표 열이 §G15.7 대로, Solar 갈래 라이선스 칸 「허용 목록 밖 — 파일럿 측정용」 | skill 판이 다른 장부 → `compare_setup_mismatch` |
| RP-10 | **파일 사본**(`_frame.py`·`_vendor/manifest.py`·`keyindex.py`)은 원본·짝 사본과 바이트 같음 · **판 고정 패키지 사본**(`_vendor/pmodel_gen/` — 사실 검사 `factcheck.py` 는 이 안으로 옮겨 옴)은 자기 판의 `RELEASES.json` 행과 같음(`test_contract_gen_vendor.py`; 정의: spine.md §3 사본 두 갈래, 엔진 설계 §E7.1 〔GE9〕) | 한 줄 바꾼 파일 사본 → 실패 · 손댄 엔진 사본·판을 안 올린 정본 → 실패 |

공통 시험 GN-01~15(생성 공통 §G14).

## 12. 선행 연구 비교

판 1 그대로(WRAP·Nemotron-CC·MGA·Active Reading — 선행 대규모 재서술은 사실 보존을 거의 검사하지 않음). 판 2 에서 더한 다른 점: 생성·판정 모두 **같은 모델의 에이전트**이되 판정은 새 대화·작성자 가림·근거 인용을 코드가 재대조·망침 표본으로 판정 감도를 갈래마다 잼(자기 판정 보완 — 하네스 조사 §2.9). 같은 모델 판정의 치우침 크기를 우리 과제에서 잰 선행 연구는 없음 — 사람 감사가 처음 재는 값.

## 13. 구현 지시(tool-builder — 파일럿 세로 한 줄 회차)

- 자리 `tools/rephrase/`, 이미지 `pmodel/gen-agent`(`containers/gen-agent` 잠금 판 — 생성 공통 §G6.4). 공용 사본 정본 `factcheck.py`·`gencore.py` 를 여기 둠. skill 첫 판(`version: 1`)은 판 1 의 지시문 원칙(「뜻·용어 보존 엄격」 — MGA)과 문체·독자 정의로 지음.
- **v1 선독(D2-0054)**: `dsm/pipeline/stages/s03_augment/_s03lib/serving.py`(원격 엔진 — 모든 모델에 `enable_thinking: False` 만 넣었음 → 판 2 는 등록부 kwargs 로), `promptbuild.py`, `metrics.py`, `shards.py`, `qarecheck.py`. 코드는 import 하지 않고 고쳐서 복사.
- deepagents API 는 고정 판(0.7.32) 소스로 확인 — 하네스 조사 §2.1 은 0.7.35 기준.

## 14. 판정 방식 비교 명령 셋 — 계약 문안(회차 1, 2026-11-15 D2-0481)

정본 설계 = `docs/design/generation-engine.md` 판 4.1 §E9.10. 이 절은 그 설계를 이 도구의 계약 말로 옮긴 것이다(수치·표는 설계 한 곳 — 여기 복제하지 않음). **상태**: 타입 셋(`gen_audit`·`judge_rerun`·`judge_compare`)은 `types.toml` 에 들어감(회차 1). `tool.toml` 선언은 **회차 2 에서 파라미터 모델과 같은 커밋**으로 넣는다(GE73 — 소비 역할마다 같은 이름 파라미터가 있어야 계약 시험이 통과). 〔회차 2, 2026-11-15〕 **구현됨** — 엔진 `gc-7`(`audit.py`·`rejudge.py`·`judgecmp.py`·`packflow` 판정 탭·`pack` 판정 변형 폴더·`errors.ERRORS`), `tool.toml` 선언과 파라미터 모델을 같은 커밋으로, 레시피 실행 단계·config 실키. 판정 변형 `pack/judge_variants/aligned/`·`rp.align`(`rpalign.py`·`plugins_judge.py`). 실행(원격)은 회차 3. 엔진 공통 범위(`scope.py`)는 고치지 않는다 — 새 postcheck 이름은 모두 타입 checks·requires 다(GE52). 계약 판 2 유지(추가만 — 엔진 설계 §E7.5). 명령 셋 모두 엔진 `gencli` 공통 명령(깃발 `audit_enabled`·`rejudge_enabled`, 도구 훅 `audit_rows`·`judge_candidate_of`).

판정 모델은 모든 갈래에서 짝 판정 모델 하나(`synth.generation.cross_judge.pairs` — D2-0478 ①). 갈래는 판정 **방식**만 다르다: `current`(지금 — 판정 에이전트 반복, 기준) · `single`(한 번 호출 — 비용 절감) · `aligned`(문장 맞대기 — 품질 개선, **이 도구만**).

### 14.1 명령·네트워크

| 명령 | 하는 일 | 네트워크 |
|---|---|---|
| `audit_import` | 지난 감사 폴더(판 목록)를 개발 묶음 산출 하나로 고정 — 글·출처·판정 요청 재구성 칸·감사자별 라벨·층·표집·원본 계보 | `false`(원격 0) |
| `rejudge` | 기준 단위 장부를 `replay` 로 다시 돌며 판정 입력을 뽑고(판정 탭), 그 글과 개발 묶음 글을 **고정한 채 판정 칸만** 갈래 하나로 다시 판정 | `true`(판정 끝점만) |
| `judge_compare` | 갈래 장부들을 단위로 짝 비교해 채택 규칙(D2-0471 ②·D2-0478 ②④·D2-0479 ①)으로 채택·기각·라벨 더 필요를 적은 표 | `false`(원격 0) |

### 14.2 입력·산출 역할(GE51 — 소비 역할 이름은 명령이 달라도 한 번만, 산출 역할과 겹치지 않음)

| 명령 | 역할 | 타입 | 개수·필수 | 권리 |
|---|---|---|---|---|
| `audit_import` | `origin_units` | generation_units | many·선택 | `carries_rights = false` |
| `audit_import` | `origin_texts` | synthetic_text_jsonl | many·선택 | false |
| `rejudge` | `base` | generation_units | 하나·필수(`judge_compare` 와 한 항목) | false |
| `rejudge` | `chunks`·`registry`·`blocklist` | source_chunks·id_registry·blocklist | 하나·필수 — **기존 항목에 `commands` 만 더함** | `chunks` 만 true. **`chunks` 의 `action` 에 `rejudge = "train"`**(GE78 — 판정 비교 결과가 학습 재료를 고르는 규칙이 되고 원문을 `generate` 와 같은 끝점에 보냄) |
| `rejudge`·`judge_compare`·`compare` | `audits` | gen_audit | many·선택 — 한 항목(`commands` 셋) | false |
| `rejudge` | `judge_reuse` | judge_rerun | 하나·선택(갈래 사이 캐시 — `current` 의 왕복·망침 결과) | false |
| `judge_compare` | `judge_arms` | judge_rerun | many·필수 | false |
| 산출 | `dev_audit`(audit_import) | gen_audit | — | synthetic, parents `origin_units`·`origin_texts`(둘 다 optional, false — 감사 글은 학습으로 넘어가지 않음) |
| 산출 | `rerun`(rejudge) | judge_rerun | — | synthetic, parents `base`(false)·`chunks`(**true** — 원문 조각 권리를 이음)·`registry`·`blocklist`(false)·`audits`·`judge_reuse`(false, optional) |
| 산출 | `judge_report`(judge_compare) | judge_compare | — | derived, parents `judge_arms`·`audits`·`base`(모두 false) |

`audits` 는 이 도구의 비어 있던 `audits` 파라미터를 되돌린다(tool.toml 의 「타입이 등록되는 회차에 되돌린다」 주석의 약속 — 회차 2). `audit_import`·`judge_compare` 는 원문 조각을 읽지 않는다.

### 14.3 파라미터(회차 2 의 파라미터 모델 = tool.toml `[parameters]`)

- 소비 역할과 같은 이름: `base`·`audits`·`judge_reuse`·`judge_arms`·`origin_units`·`origin_texts`(spine 이 레시피 입력 역할을 같은 이름 파라미터로 넘김 — `recipe.py`).
- `audit_import`: `rounds`(config `synth.generation.dev_bundle.rephrase`) · `audit_dir` · `audit_pins`(`{<판>: {<파일 이름>: sha256}}` — 파라미터라 run_key 에 듦). 두 기계 값의 자리는 설계 Q-E19(spine 이 기계 값을 넘기는 길이 있으면 `pmodel.toml`, 없으면 config `dev_bundle.dir`·`pins`) — 회차 2 가 spine 규칙을 보고 고름.
- `rejudge`: `judge_arm`(config `synth.generation.judge_compare.arms.<이름>` 의 `{mode, kind, tools?}` — 열쇠 쪽 표지 request) · `limit` · `engine`(`openai_http`·`fake`·`replay` — **판정 칸만**, 기준 재생은 언제나 `replay`) · `model`(레시피 `each_model` 이 넣음) · `paired_models`·`paired_model_specs`. 생성 쪽 값(문체·검사 켬 목록·후보 수·판정 칸 상한·시드)은 파라미터가 아니라 **기준 장부의 `resolved_config` 에서** 읽는다(GE55).
- `judge_compare`: 채택 기준 칸 `acceptance_drop_max_pp`·`defect_rise_max_pp`·`require_cost_reduction`·`quality_cost_cap`(사람 결정 D2-0483 — Q2-168 닫힘, 값은 config 한 곳)·`defect_decide_on`·`new_pass_topup_max`·`quality_target`. 값 정본 = config `synth.generation.judge_compare`·`quality_target`(지금 주석 제안 블록 — 실키 전환은 회차 2 배선).

### 14.4 precheck · postcheck

- `audit_import` precheck: 공통(`params.*`·`inputs.manifest`·`upstream.revoked`·`output.*`) + `devaudit.dir_readable`(폴더·파일 이름 꼴 — 14.6) · `devaudit.rounds_declared`(판 목록이 비지 않고 이름이 폴더와 맞음) · `devaudit.files_pinned`(고정 목록 sha 를 다시 계산해 대조 — 다르거나 목록 밖 파일·목록의 파일 없음이면 `audit_source_changed`). postcheck: 타입 checks 넷(`devaudit.fields`·`devaudit.labels_join`·`devaudit.text_sha`·`devaudit.origin_matches`) + `gen.no_secrets` + `artifact.*`.
- `rejudge` precheck: 공통(`params.*`·`inputs.manifest`·`upstream.revoked`·`endpoint.*`(판정 역할만)·`endpoint.roles`·`network.endpoint_only`·`pack.valid`·`plugins.registered`·`replay.reuse_present`·`output.*`) + `rejudge.base_same_tool` · `rejudge.base_same_inputs`(`chunks`·`registry`·`blocklist` 가 기준 장부 입력과 같은 content_id) · `rejudge.base_params_match`(기준 장부의 생성 모델 열쇠 한 항목의 짝 판정 모델·요청 칸, 그리고 `model.name` = 기준 장부 생성 모델) · `rejudge.cross_model`(판정 모델 ≠ 기준 장부 생성 모델) · `rejudge.variant_declared`(`mode = aligned` 이면 묶음 `judge_variants` 선언·폴더·플러그인 등록) · `rejudge.arm_allowed`(갈래 `tools` 에 이 도구가 있음) · `judge_reuse` 가 있으면 `reuse.same_tool`. **실행 첫 단계 검사 `rejudge.base_replays`**: 기준 장부 재생의 단위 상태·탈락 이유 = 장부 단위 줄, `replay_miss` 0 — 판정 호출 전에 멈춤(`checker_version` 문자열 대조가 아니라 결과 대조 — 엔진 사본 지문이 판마다 바뀜). postcheck: 타입 checks(`rejudge.fields`·`rejudge.items_order`·`calls.fields`·`calls.keys_resolve`·`calls.single_model`) + requires 셋(`rejudge.no_gen_calls`·`rejudge.base_judge_covered`·`rejudge.current_matches_base`) + `gen.no_secrets` + `artifact.*`. `rejudge.base_judge_covered` 가 보는 호출 칸 이름(이 도구 = `judge`·`probe`)은 호출 장부의 `cell` 값 그대로 — 회차 2 가 기준 장부에서 확인(GE79).
- `judge_compare` precheck: 공통 + `judge_compare.same_items`(갈래들의 `items_digest` 같음) · `judge_compare.same_base`(모든 갈래의 `base.content_id` = `base` 입력) · `judge_compare.same_setup`(검사기 판·묶음 지문의 판정 밖 부분 같음) · `judge_compare.no_rewrite` · `judge_compare.no_limit`(`limit` 이 걸린 산출을 받지 않음) · `judge_compare.has_reference`(`kind = reference` 갈래가 정확히 하나) · `params.decided`(채택 기준 값이 비지 않음 — 품질 갈래가 있으면 `quality_cost_cap` 포함). postcheck: 타입 checks(`judge_compare.fields`·`judge_compare.recompute`) + `artifact.*`.
- 이 도구의 감사 입력 금지 검사(`audit.forbidden_in_pilot`)는 **`generate` 명령에만** 적용한다(GE81 — `rejudge`·`judge_compare` 는 `audits` 를 받아야 함; 고치는 것은 회차 2 코드). 검사 이름 앞머리를 `devaudit.*` 로 둔 까닭이 이 검사와의 구별(GE52).

### 14.5 오류 일곱(recovery 재료 — 문구 꼴 = 무엇이/왜/어떻게, 끝 코드는 class 규칙 — 공통 §A5)

| 이름 | 명령 | class | recovery |
|---|---|---|---|
| `audit_source_unreadable` | audit_import | input | 「감사 폴더 <경로> 의 <파일> 을 읽지 못했습니다: <이유>. 폴더가 지워졌으면 이미 저장한 개발 묶음 산출을 쓰고, 꼴이 다르면 도구 계약 문서의 「감사 시트 꼴」 절을 보고 파일 이름을 맞춘 뒤 같은 명령을 다시」 |
| `audit_join_failed` | audit_import | input | 「<판> 의 라벨 <n> 줄이 시트 행과 이어지지 않습니다(id 가 시트에 없음). 감사 폴더의 key·labels 짝을 확인하고, 라벨만 있는 판이면 붙을 앞 판을 config 판 목록에 함께 적은 뒤 다시」 |
| `audit_source_changed` | audit_import | config | 「감사 폴더 <판> 의 파일이 고정 목록과 다릅니다(<파일>: 고정 <sha 앞 12> → 지금 <sha 앞 12>, 또는 목록 밖 파일 <이름>). 감사를 고친 것이면 새 판 이름으로 적고 고정 목록을 새로 옮겨 적은 뒤 다시. 고정 목록이 비어 있으면 아래 목록을 그대로 옮겨 적으세요: <목록>」 |
| `rejudge_base_mismatch` | rejudge | input | 「기준 장부 <id> 를 지금 코드로 재생했더니 단위 <n> 개의 상태·탈락 이유가 장부와 다릅니다(첫 차이 <단위>: <장부> → <지금>). 검사 규칙이 기준 장부 뒤에 바뀐 것입니다. 바뀌기 전 코드로 돌리거나, 지금 코드로 파일럿을 다시 만든 뒤 그 장부를 base 로」 |
| `rejudge_params_mismatch` | rejudge | config | 「기준 장부 <id> 는 생성 모델 <이름> 의 판정을 <판정 모델>(<요청 칸>)로 했는데 지금 설정은 <판정 모델>(<요청 칸>)입니다. 판정 조건이 달라 기준 갈래가 캐시에 맞지 않습니다. config 의 교차 판정 짝·판정 모델 요청 칸을 기준 장부 때 값으로 맞춘 뒤 다시」 |
| `judge_self_judging` | rejudge | config | 「판정 모델 <이름> 이 기준 장부의 생성 모델과 같습니다(교차 판정 — D2-0453·D2-0478). config 의 교차 판정 짝 표를 「생성 Qwen → 판정 gpt-oss」로 맞춘 뒤 다시」 |
| `judge_compare_setup_mismatch` | judge_compare | input | 「갈래 <a>·<b> 의 판정 대상 글(items_digest)이나 기준 장부가 다르거나, 갈래 <a> 가 limit 이 걸린 파일럿 산출입니다. 같은 base·같은 개발 묶음으로 limit 없이 rejudge 를 다시 돌린 뒤」 |

개발 묶음 행 가운데 생성 모델이 판정 모델과 같은 행(audit4·5 의 gpt-oss 생성분)은 오류가 아니라 `buildable = false`(`self_judged`)로 빼고 센다. 재구성 불가 행·C1 재실행 탈락 행도 이유별로 세고 뺄 뿐 오류가 아니다.

### 14.6 감사 시트 꼴(audit_import 가 읽는 파일 — GE66, ㉠ `ls work/p3-baseline/audit*` 2026-11-15)

- 파일 이름: `sheet[<n>|_<몫>].jsonl` · `key[_<몫>].jsonl` · `labels[_<몫>]_<감사자>.jsonl`. `<n>` = 시트 나눔(audit14 의 `sheet1~3.jsonl`). `<몫>` = 두 도구가 섞인 폴더의 도구 몫 표지 — `rp` 가 이 도구(audit4 의 `sheet_rp.jsonl`·`labels_rp_A.jsonl`). 몫 표지 없이 섞인 폴더(audit5)는 열쇠 파일의 `task` 칸으로 이 도구 몫을 가른다(GE80). 라벨만 있는 판(sheet·key 없음)은 받아서 `superseded` 로 앞 판 행에 붙인다(이 도구 판 목록엔 없음).
- 시트 칸: 지금 꼴 `{id, source, original, rewrite, style, audience}`(㉠ audit12) · 옛 꼴 `{id, task, prompt_seen_by_judge}`(㉠ audit5 — 판정 프롬프트 안 글에서 원문·생성 글을 가름). 열쇠: `{id, piece_id, attempt, novel, …}`(㉠ audit12). 라벨: `{id, sheet, verdict, reasons, note, notes}`(㉠ audit12) — 원 라벨 값은 `raw_label` 로 옮기고 결함 여부는 라벨 꼴 대응표(아래)로 정함.
- 라벨 꼴별 결함(산출 머리 `schemes` — 설계 범위): `rp-v1`·`rp-v2` = 원 라벨 값 fail · `rp-v1b` = defective. 판 목록·감사별 구성(줄 수·층·원본 산출)은 설계 §E9.10 (가) 구성표가 정본.

### 14.7 계보·쓰임 메모

- `rejudge` 의 판정 대상 = 기준 장부 판정 입력 ∪ 개발 묶음 행(`buildable = true` 이고 지금 검사기로 C1 을 다시 돌려 통과). 고쳐 쓰기·후보 고르기는 하지 않는다 — D2-0471 ② 「고쳐 쓰기 횟수·후보 수 양쪽 같게」를 모든 갈래가 같은 고정 글을 한 번씩 판정하는 것으로 지킨다.
- `aligned` 의 판정 변형은 묶음 `pack/judge_variants/aligned/`(허용 파일 넷) + 요청 쪽 `context` 플러그인 `rp.align`(**새 모듈**·새 등록 모듈) — `generate` 요청 지문 밖, `rejudge` 열쇠에만 `variant_digest` 로 든다(GE68). 채택되면 `flow.judge` 로 옮기는 것이 묶음 판 올림(회차 4).
- 레시피 단계 초안(주석) = `recipes/police/recipe.yaml` 의 「판정 방식 비교(단계 3) 단계 초안」 — `rephrase_dev_audit` → `rephrase_rejudge_current`·`_single`·`_aligned`(each_model) → `rephrase_judge_compare`. 기준 장부는 `@v26` 판 고정.

## 대기 안건(다음 판)

- 조각 상한 토큰·법령 규칙 : 모델 비율·샘플링·독자 목록·`rp.length_ratio` 구간·생각 샘 상수 — 파일럿 뒤(설계 범위).
- 다양성 하한 — 파일럿 분포 뒤 사람.
- `synth.rephrase.styles` 의 `question_led` 지움 — 배선 회차.
- 대량 생성·`_retry`·`audit`·감사 게이트·`pilot.fact_check_within` — 다음 회차.

## 구현 회차 메모(2026-11-12, 파일럿 세로 한 줄 1회차 — tool-builder)

구현: `tools/rephrase/`(generate scope=pilot·compare) + 공용 `gencore.py`·`factcheck.py`(qagen 이 바이트 같은 사본을 둘 정본) + skill 19 + 프롬프트 `rp-2`·`rj-2`. 계약과 다르게 한 곳·v1 에서 가져온 것/버린 것·시험 나눔은 `tools/rephrase/README.md`.

- **용도(purpose) 등록표**(조율자 지시): 상태 기계·엔진·호출 장부·캐시·기록·판정 에이전트 틀은 용도 무관. 용도마다 바뀌는 것(skill 묶음·1차 검사 목록·판정 기준·레코드 builder·산출 타입·정답 엄밀성·대화 틀·사람 감사 요구)은 `gencore.PurposeSpec` 하나로 `register_purpose` 에 꽂음. 이름은 닫힌 목록(`cpt` 열림, `sft`·`rl`·`bench` 는 예약 — `purpose_not_open`). 레코드·`units.json` 에 `purpose` 를 적음(rephrase = `cpt`). 새 용도를 열려면 ① gencore `PURPOSES_OPEN` 에 이름 ② 도구가 `PurposeSpec` 등록 ③ 계약 판 올림.
- 열린 안건(구현 중 발견): `read_neighbor` 는 파일럿 표본이 조각 일부뿐이라 대부분 `found=false` — 표본에 이웃 조각을 싣거나 도구가 split 산출을 읽게 할지 계약 결정 필요.

## 판 2.5 회차 메모(2026-11-12 — 교차 판정·판정 점검 목록·새 C1 검사, tool-builder)

변경: 공용 `gencore.py`(gc-2)·`factcheck.py`(fc-6) 사본 갱신 · 파라미터 `paired_models`·`paired_model_specs` · 모델 항목 `request_fields`·`reasoning_channel` · 판정 프롬프트 `rj-4`·skill `rj-base` 5(고정 점검 목록 열 항목, 구조 출력 `checklist` 가 verdict 앞) · 인용 맞춤 공용화 · C1 `rp.conditions`·`rp.table_rows`(fact_checks 로 켬)·`rp.format_artifacts`(항상 켬) · measure `rephrase.judge_model`. 설계 정본은 생성 공통 §G15 「판 2.5」 문단, 실측(리플레이 TP/FP)은 `tools/rephrase/README.md` 2.5 절. **하지 않은 것**: 활성 config·레시피·pmodel.toml(조율자 배선), 실제 끝점 호출.

## 판 2.7 회차 메모(2026-11-13 — 판정 보강: 얼버무림·법령 용어·구조 덧붙임·깨진 글자, tool-builder)

변경: 공용 `factcheck.py`(`fc-6` → `fc-7`)·`gencore.py`(`RJ_CHECKLIST_V2` 추가, 버전 상수 그대로) 사본 갱신 · C1 `rp.hedges`·`rp.legal_terms`(fact_checks 로 켬)·`rp.structure_added`·`rp.broken_chars`(항상 켬 — 구조 요약 문체는 structure_added 건너뜀) · 파라미터 `fact_checks` 에 `hedges`·`legal_terms` · 판정 프롬프트 `rj-5`·skill `rj-base` 6(점검 목록 열세 항목) · 되돌림 피드백(`explain_failure`)에 네 검사의 쉬운 말 설명. 설계 정본·문턱·실측은 생성 공통 §G16 「판 2.7」 문단과 `tools/rephrase/README.md` 2.7 절. **필요한 배선(조율자)**: config `rephrase.fact_checks` 에 `hedges`·`legal_terms` 추가(리플레이에서 감사 일치 통과분 오탐 0 — 감사3·4). **하지 않은 것**: 활성 config·레시피·pmodel.toml, 실제 끝점 호출, 생성 프롬프트(`rp-3`)·보존 목록 변경(되돌림 피드백으로만 안내 — 필요하면 다음 판 후보).

## 판 2.9 회차 메모(2026-11-13 — 다르게쓰기 통과율 개선, tool-builder)

변경: 공용 `factcheck.py`(`fc-7` → `fc-8`)·`gencore.py`(`run_state_machine(c2_feedback=…)`·`c2_dict`·`FakeEngine` 의 판정 attempt 대역) 사본 갱신(qagen 시험 통과) · 파라미터 `c2_retry`(기본 false) · 프롬프트 `rp-4`·`rj-6`(판정에 `문체:` 줄) · skill `rj-base` 7(문체별 허용)·`rj-law-verbatim` 2(인용 뒤 풀이의 허용 범위)·`rp-law-quoted-explain` 4(기계 틀을 버리고 인용 뒤에 이어 쓴 풀이)·`rp-base` 5(보존 목록 값 빠짐없이·개수 세지 않기)·`rp-style-structured-summary` 3 · 보존 목록 더하기(`preservation_extras`) · 판정 탈락 피드백(`units.c2_feedback_of`) · measure `rephrase.c2_retry` · postcheck 가 C2 재시도 줄(첫 시도 줄 `c2`, `retry_trigger`)과 그 호출 열쇠를 읽음. 설계 정본·실측(숫자 탈락 분류, 오프라인 재생)·효과 추정은 생성 공통 「판 2.9」 문단. **필요한 배선(조율자)**: config `synth.generation.c2_retry: true`(→ recipe rephrase 단계 params `c2_retry`) — 새 파일럿 뒤 독립 blind 감사로 판정 통과분 결함률(8%)이 오르지 않았는지 확인. **하지 않은 것**: 활성 config·레시피·pmodel.toml, 실제 끝점 호출, `TABLE_HEAVY_SHARE` 조정(숫자 탈락 중 표 위주는 4% 뿐이라 근거 없음).

## 판 2.10 회차 메모(2026-11-13 — 다르게쓰기 품질 보정, tool-builder)

변경: 공용 `factcheck.py`(`fc-8` → `fc-9`) 사본 갱신(qagen 시험 통과, `gencore.py` 는 그대로) · C1 `rp.structured_keep` 새로(항상 켬 — config 변경 없음) · `rp.hedges`(많은 경우에·급작스럽게/점차·아무런)·`rp.legal_terms`(낱말 갈래·기간 단위·단서 인용 안·이력 표지·항 번호·따옴표/전문 용어) 확장 · 보존 목록에 표지된 용어·전문 용어·(법령 인용+풀이·구조 요약) 항 번호·이력 표지 줄 · skill `rj-base` 8·`rj-law-verbatim` 3·`rp-style-structured-summary` 4·`rp-law-quoted-explain` 5 · 프롬프트 `rp-4`·`rj-6` 그대로. 근거·측정은 [생성 공통 판 2.10](../design/generation-common.md).

v1 에서 가져온 것/버린 것(D2-0054): v1 `s03_augment` 의 슬롯 검증기 구조(탐지기마다 원문 대조) 그대로 — 새 검사도 「원문에 있으면 출력에 남아야」 한 방향만 본다. 버린 것: v1 의 점수화(통과/탈락만).

감사에서 찾았으나 결정적 검사로 못 막은 것(판정에 맡김, 다음 판 후보): 한정어 「위 부품을 사용하여 작업하는」 탈락 · 접속 표현(「이와 같이」·「이와 달리 보아」) 탈락 · 풀이가 인용 조건 나열(「하였거나」)을 줄임 · 구조 요약 소제목에서 원문에 없는 중립 낱말(「쟁점」) — 후자는 규칙대로 탈락시킴.

대기 안건: **구조 요약 문체를 유지할지**(이제 소제목 단 원문 복사에 가깝고 파일럿 채택의 57% 가 새로 탈락) — 추천: 이번 회차 실측 통과율을 보고 정함, 급하지 않으면 유지(허용 문장 그대로라 학습에 해롭진 않음).

## 판 2.11 회차 메모(2026-11-13 — 다르게쓰기 다양성, tool-builder, D2-0466)

변경: 새 모듈 `diversity.py`(자유 글 지표·`rp.diversity`·복사 구간 되먹임 — 다르게쓰기 전용이라 공용 `factcheck.py` 에 넣지 않음) · 파라미터 `n_candidates`·`diversity_floor`·`jaccard_max`·`fact_checks` 에 `diversity` · n-best(`units.gen_nbest`) · 프롬프트 `rp-5`(독자를 이름이 아니라 **목적 문장**으로 — `units.AUDIENCE_PURPOSE`)·skill `rp-base` 6(「확신이 없는 문장은 원문 가까이」 삭제, 문장마다 구조를 바꾸라·20자 이상 이어진 복사 금지, 사실 규칙 재시도는 그곳만·다양성 재시도는 새로 씀)·`rp-style-explanatory`·`rp-style-plain-language` 3 · `rp-style-structured-summary` 5 · `rp-law-quoted-explain` 6(풀이 1~3문장·자기 말) · few-shot 예시를 하한을 넘고 모든 C1 을 통과하게 새로 씀(시험이 고정) · measure `rephrase.diversity`(자유 글 분포·완전 복사 수)·`rephrase.effective_accept_rate`·`rephrase.nbest` · 단위 장부 줄 `diversity`(마지막 시도 글)·`below_floor`·`nbest`(후보별 호출 열쇠·C1 탈락·다양성) · 공용 `gencore.py`(`FakeEngine` 의 `diverse`·`diverse_seed` 대역)·`factcheck.py`(`fc-9` → `fc-10`, 아래) 사본 갱신(qagen 시험 통과). 설계·실측은 [생성 공통 판 2.11](../design/generation-common.md).

**검사 오탐 보정(`fc-10`, 같은 회차 — 독립 blind 감사 `work/p3-baseline/audit8`: C1 이 탈락시킨 40건 중 18건이 괜찮은 재서술)**: `rp.numbers` — ① 한 글자 한자 수사 + 「분」 을 값으로 읽지 않음(「구분」 = 9분 오인) ② 구조 요약은 소제목이 항목의 값을 되풀이하므로 원문에 있는 값의 초과분은 새 값이 아님(법령 인용+풀이와 같은 허용) ③ 원문에서 3번 이상 되풀이된 값이 출력에 1번 이상 남고 잃은 수가 절반 이하면 손실이 아님(두 번만 나온 값의 손실·완전히 사라진 값은 그대로 탈락) ④ PDF 표를 펴며 이어 붙은 긴 숫자열이 칸마다 나뉜 값들과 같으면 같은 값. `rp.fluency` — ① 원문이 두 어체를 섞은 글이면 출력의 어체 혼용은 결함이 아님 ② 되풀이 문장: 원문에 거의 같은 문장이 있으면 원문에서 나온 횟수만큼만 허용, 풀이 문장은 원문의 되풀이 문장(공백 차이 무시)을 포함·재서술한 것이고 그 횟수 이상이면 허용(부칙마다 같은 시행일 조항). `rp.structure_added` — 원문이 앞 문장에 줄바꿈 없이 이어 붙인 「### 1) …」 를 출력이 줄로 나눈 것은 새 번호 목록이 아님. `rp.hedges` — 원문이 「판단,」 처럼 능동·명사형으로 결론을 말한 수만큼은 피동 「판단되어」 가 새 완곡 표현이 아님. 합성 시험 `tests/test_fc10.py`(고친 갈래마다 진짜 결함이 여전히 탈락하는 음성 대조). 결과는 생성 공통 판 2.11.

**필요한 배선(조율자)**: config `rephrase.fact_checks` 에 `diversity` 더하기 · `rephrase.n_candidates`(권장 3) · `rephrase.diversity_floor`·`rephrase.jaccard_max`(기본값이 D2-0466 값 — 바꿀 때만) → recipe 의 rephrase 단계 params. **하지 않은 것**: 활성 config·레시피·pmodel.toml, 실제 끝점 호출, 구조 요약 문장 보존 94% 문턱 조정(생성 공통 판 2.11 의 절충 항목), mix 의 「틀만 다른 원문 반복」 채움 배선(장부에 기록만 — 단위 줄 `below_floor`·`diversity.status`).

## 판 2.12 회차 메모(2026-11-13 — 다르게쓰기 결함 검사·판정 점검표 강화, tool-builder, D2-0467)

변경: 새 모듈 `sentcheck.py`(`sc-1` — C1 `rp.truncation`·`rp.joined_words`·`rp.qualifiers`·쓰기 되돌림 설명·보존 목록 줄. 다르게쓰기 전용이라 공용 `factcheck.py`·`gencore.py` 에 **넣지 않음** — 두 파일은 qagen 사본과 바이트 같음, `FC.CHECKER_VERSION` 은 `fc-10` 그대로) · `fact_checks` 에 세 이름(`params.FACT_CHECKS`·tool.toml 재생성) · c1 표·사후 재검사·되돌림 피드백·판정 요약 라벨·유도 열쇠(`sentcheck` — 켠 run 만, 끄면 옛 열쇠 그대로)·단위 장부 머리 `checker_version`(켠 run 만 `+해시`) 배선 · 프롬프트 `rp-5`→`rp-6`(권장어·한정어·문장 끝맺음 한 줄)·`rj-6`→`rj-7`(판정 마지막 지시에 한정어·인용 뒤 풀이·끊김/붙임 대조) · skill `rj-base` 8→9(한정어·수식어 탈락·권장 완곡어·끊긴 문장·붙여 쓰기·인용 뒤 풀이 대조)·`rj-law-verbatim` 3→4(인용마다 풀이 대조·조건 거꾸로·편집 표지)·`rp-style-plain-language` 3→4·`rp-style-explanatory` 3→4(쉽게 바꿔도 한정어·조건·권장어는 남김 + 꾸민 「나쁜 답/좋은 답」 예 — 다양성 하한을 지키는 첫 예시는 그대로)·`rp-law-quoted-explain` 6→7·`rp-base` 6→7.

**오프라인 재생(결과는 원문·생성 글을 옮기지 않고 id 로만)** — 감사 시트 `work/p3-baseline/audit10`(채택 40, 두 감사자)·`audit7`(판 2.9 40)·`audit8`(C1 탈락 시도 40, 한 감사자):
- audit10 일치 결함 11개 중 새 C1 이 건 것 **6개**(R015 대상이 된 · R017 급 · R019 가급적 · R020 「지속적…」 · R025 대한기대 · R027 하려면도), 한쪽만 결함 5개 중 **2개**(R010 실시2한다+주·정차 · R031 「단서 생략」 풀이). **정상 24개(두 감사자 ok) 중 새로 떨어진 것 0.** 못 건 일치 결함 5개(R003 풀이 오해 · R005 추정→단정 · R006 내용 탈락·목적어 빠진 비문 · R023 「볼 것이다」→「볼 수 있다」 · R039 「내지능」 붙임)는 의미 판단이라 결정적 규칙으로 옮기지 않음(판정 점검표 몫 — **판정 skill 변경 효과는 원격 호출 금지라 미측정**).
- audit7: 새 검사 걸림 0건(정상 26 → 새 오탐 0, 일치 결함 11개는 옛 검사를 모두 켜면 11개 모두 걸리던 그대로 — 포착 유지). audit8: 결함 22개 옛 검사 22/22 그대로(새 검사 +1 중복), 괜찮은 18개 새 오탐 0 — 공용 검사는 한 줄도 바뀌지 않아 옛 결과는 비트 단위로 같음.
- 저장 파일럿 시도 1,483건(`output/rephrase/rephrase-pilot-units.*` 호출 장부에서 복원한 서로 다른 (원문, 글) 쌍)에서 새 검사가 건 수: truncation 3 · joined_words 8 · qualifiers 26(인용 풀이 쪽 한정어·권장어가 대부분) — 훑어 본 범위에서 오탐으로 판단한 것은 개발 중 규칙을 고쳐 없앰(「이 되도록 하며」·「부서」 로 끝난 문단·「의한다」 활용·이름 붙은 표지만 풀이로 셈·「시설·인사」→「시설과 인물」). 남은 건의 전수 눈검사는 data-engineer 몫.
- 넣지 않은 것: 「할 수 있다」(canmod) 개수가 원문보다 늘면 탈락 — 인용 풀이는 인용과 풀이 양쪽에 같은 말이 나와 정상 글도 늘어 변별 못 함(audit10 정상 글 여럿이 걸림).

**필요한 배선(조율자)**: config `rephrase.fact_checks` 에 `truncation`·`joined_words`·`qualifiers` 더하기(없으면 새 검사는 꺼져 옛 동작 그대로). 새 설정 키는 없음. **하지 않은 것**: 활성 config·레시피·pmodel.toml, 실제 끝점 호출(판정 skill 효과 미측정), 공용 파일 수정.

v1 에서 가져온 것/버린 것(D2-0054): 새 검사도 v1 처럼 원문과 대조하는 방향(원문에 있던 붙임·줄임·한정어는 출력에 남거나 허용). 버린 것: v1 의 점수화.

시험: `tests/test_v212.py`(22 — 검사마다 정상 글 통과 + 결함 글 탈락 + 옛 `factcheck` 가 결함을 통과시킴을 확인하는 음성 대조·params·c1 표·프롬프트/skill 판·종단 fake 엔진(끊긴 글 탈락 → 피드백 → 사후 검사 통과)). 판 번호를 박아 둔 옛 시험 열 곳은 새 판으로 갱신.

## 판 2.13 회차 메모(2026-11-14 — 다르게쓰기 규칙 정리, tool-builder, D2-0468·D2-0469 ①②⑤, 정리안 `docs/research/2026-11-14_rephrase-rule-consolidation.md`)

변경: 새 모듈 `rpcheck.py`(`rc-1` — C1 정리 층. 공용 `factcheck.py`(`fc-10`)·`gencore.py` 는 **한 글자도 안 바꿈**(qagen 사본과 바이트 같음, qagen 이 쓰는 함수 동작 불변) — 정리는 rephrase 전용 층에서 공용 함수를 불러 합치고 기록만으로 돌림) · `sentcheck.py` `sc-2`(truncation U1 만, qualifiers 탈락/기록만 분리) · `diversity.py`(`check(res, mode)`) · `params.diversity_mode` · 판정 점검표 `units.RJ_CHECKLIST_V3`(rephrase 전용 — 공용 V2 열세 항목은 그대로) · 프롬프트 `rj-7`→`rj-8` · skill `rj-base` 10 · `rj-law-verbatim` 5 · `rj-src-kci` 3 · `rj-src-precedent` 3 · 법령 약칭 표 키 고침.

**검사 id 결정(장부·측정 호환)**: c1 표는 **합친 id 만** 낸다 — 28 → 23(`c1.*` 6 + 합친 15 + `rp.eval_match` + `rp.diversity`). 옛 id(`rp.boundary_pairs`·`rp.proviso`·`rp.truncation`·`rp.joined_words`·`rp.qualifiers`)는 새 장부·measure(`rephrase.checks`)에 나오지 않는다(옛 파일럿 장부는 불변이라 옛 id 그대로 남음 — 둘을 가로질러 읽는 도구는 없음: 다른 도구는 c1 id 를 읽지 않고, compare 는 id 를 안 봄). 별칭은 **config `fact_checks` 이름 층에만** 둔다 — `params.canonical_fact_checks`·`units.CHECK_SHORT` 가 옛 이름을 합친 검사로 보냄. 그래서 **config 를 안 고쳐도 돌고** 같은 12개 이름이 켜 놓은 범위(조건=단서 포함·자연스러움=끊김·붙여 쓰기 포함·정도어=한정어 포함)가 그대로다. 유도 열쇠에는 `checks_rev`(`rc-1`)가 항상 들어가 판이 달라지면 옛 캐시를 재사용하지 않고, 단위 장부 머리 `checker_version` 은 `fc 지문+rc 지문`. 한 가지 달라진 점: 합친 `rp.fluency` 는 끊김·붙여 쓰기 부분이 늘 pass 를 내므로 짧은 글에서도 skip 이 아니라 pass.

| 정리 | 내용 | 구현 |
|---|---|---|
| 통합 5쌍 | boundary_pairs→numbers · proviso→conditions · truncation·joined_words→fluency · qualifiers→hedges | `rpcheck.run_parts`→`merge`(탈락 이유 이어 붙임, 켜지 않은 부분은 「기록만(config 에서 끔)」, 되돌림 설명은 탈락한 부분마다 줄머리 — `[수치+경계어]`·`[단서]`·`[끊긴 문장]`·`[붙여 쓴 비문]`·`[한정어·권장어]`) |
| 다양성 하한 | `diversity_mode: record` — 완전 복사 탈락 유지, D2·D3 기록만. n-best 고르기(가장 다양한 C1 통과 후보)·`below_floor` 기록·measure 유지(record 에서 채택됐지만 하한 미달인 단위에도 `below_floor` 표지) | `diversity.check`·`units.recorded_below_floor`·`checks._diversity_problems` |
| 기록만 | 기대 어체와 다름(fluency c)·새 사람 이름(E3)·한정어 W2~W7(급·대상이 된·오직·최소한·병렬 항목·편집 표지 풀이)·개정 이력 표지/항 번호 소실(G7) | 판정 요약의 「참고(기록만)」 + 되돌림에는 안 나옴. 구조 요약 소제목 낱말(Q2)은 기록도 안 함 |
| 삭제 | 조건 인근·부근(C6) · 구조 요약 소제목 낱말(Q2) · 끝맺지 못함(U2)·이어지다 만 문단(U3) | `rpcheck.CONDITION_FAMILIES`·`structured_findings`·`sentcheck.truncation_findings` |
| 판정 skill | rj-base 13→7항목(facts_kept·conditions·strength·numbers·legal_terms_kept·nothing_added·natural_korean) · rj-law-verbatim 8→3줄 · rj-src-law·admrule·manual·textbook 삭제(kci 서지·precedent 주장 주체 한 줄씩만) · 틀린 지식 점검(사실·세기·조건·법률 용어·인용 뒤 풀이·한정어)은 그대로 | `skills/` · 시험 `test_v213` 이 문구를 고정 |

**수(정리 전→후)**: C1 검사 28→23(통합 5, 삭제 0, 기록만 1 = 극성 그대로) · 하위 규칙 삭제 4(C6·Q2·U2·U3)·기록만 11(E3·fluency c·W2~W7 여섯·G7·D2·D3 — 정리안의 「12」는 이미 꺼진 극성을 더한 수) · 판정 점검 13→7 · 법령 풀이 8→3줄 · 판정 원천 skill 6→2. **하지 않은 것(동작 불변이라 코드를 안 바꿈)**: 하위 규칙의 표현상 통합(숫자 예외 N3~N8을 셋으로·법률 용어 G2~G4·G5~G6·구조 덧붙임 S4~S6 — 모두 공용 `factcheck.py` 안이라 qagen 사본을 건드리게 됨, 계산 결과가 같아 보류) · 지침의 「예외 규칙 원칙화」(fluency d 예외 둘 · conditions 법령 인용 2배).

**오프라인 재생(개발 묶음 값은 낙관적 — 같은 표본으로 고치고 같은 표본으로 잼)** — `work/p3-baseline/audit4·7·8·10·12` 220건(결함 98·정상 105) 과 판 2.12 파일럿 단위 장부(`output/rephrase/rephrase-pilot-units.qwen3-5-122b-a10b/fad795e02731`, 호출 장부에서 원문·마지막 시도 글 551건을 복원해 지금 코드로 재판정 — 옛 코드는 장부의 c1 탈락 기록과 551/551 같음으로 재생 검증):

| 표본(결함/정상) | 옛 코드 적중·오탐 | 정리 후 enforce | 정리 후 record |
|---|---|---|---|
| DEV(audit7·10·12, 40/70) | 17·25 | 15·25 | 15·9 |
| audit8(C1 탈락 시도, 22/18) | 22·15 | 22·14 | 22·7 |
| audit4(옛 판, 36/17) | 30·13 | 30·13 | 25·10 |
| 합계 | 69·53 | 67·52 | 62·26 |
| 파일럿 판 2.12 최종 C1 탈락 단위(149) | 149 | 145 | 82 |

정리안 예상(적중 62~67·오탐 26~52·파일럿 82~145)과 일치. 적중 2건 감소는 audit10 R015(대상이 된)·R017(급) — 그 규칙을 만든 바로 그 표본. record 에서 audit4 결함 5건을 잃음(옛 판의 복사 수준 글). 정상이 풀린 것은 audit8 F027 등 기대 어체·이력 표지만 걸리던 글.

**필요한 배선(조율자 — 이 회차는 config·레시피 값을 안 고침)**: ① config `rephrase.diversity_mode: record`(D2-0469 ① — 없으면 옛 동작 enforce) → recipe 의 rephrase 단계 params. ② `rephrase.fact_checks` 는 **그대로 둬도 돎**(옛 이름은 별칭). 이름을 정리하려면 `[numbers, modality, fluency, conditions, table_rows, hedges, legal_terms, diversity]` 8개로 줄여도 같은 범위(proviso·truncation·joined_words·qualifiers 삭제). ③ 새 판이라 옛 파일럿 장부의 `reuse` 캐시는 맞지 않음(열쇠 `checks_rev`·프롬프트 `rj-8`·skill 판이 달라짐) — 새 파일럿을 돌릴 때 `reuse` 를 비움. **하지 않은 것**: 활성 config·레시피·pmodel.toml, 실제 끝점 호출(판정 skill 7항목의 통과율·결함율 효과는 원격 호출 금지라 미측정 — 새 표본 파일럿 비교로 확인), 공용 파일(`factcheck.py`·`gencore.py`) 수정, qagen.

v1 에서 가져온 것/버린 것(D2-0054): 규칙을 줄일 때도 v1 처럼 원문과 대조하는 방향·정상 글을 구하는 예외는 남김. 버린 것: 개발 묶음 한 표본에서 만든 땜질 규칙(그 표본 밖 적중 0).

시험: `tests/test_v213.py`(19 — 통합·별칭 id 표, 합친 갈래마다 옛 검사가 걸고 새 검사가 합쳐 거는지 · 기록만 갈래 음성 대조 · 삭제 확인 · 되돌림에 기록만 줄이 없음 · record 모드 종단(근접 복사 채택·below_floor 표지·완전 복사 탈락·옛 해시 불변)·점검표 7항목·skill 판·약칭 표 키). 판 번호를 박아 둔 옛 시험 갱신, 지운 규칙의 시험(U2·U3·급·대상이 된 탈락 등)은 「기록만·삭제」 시험으로 바꿈. 음성 대조: fluency c 를 다시 탈락으로·record 를 enforce 로 일부러 되돌리면 시험 5건이 깨짐(되돌려 통과 확인).

## 생성 엔진 이행 단계 2 회차 메모(2026-11-14 — 묶음·플러그인·검증기 정본·열쇠 식 판 2, 도구 계약 판 2, tool-builder)

- **하네스·skill 자리 절의 새 정본**: 설계 [`generation-engine.md`](../design/generation-engine.md) §E3~§E7. 이 문서의 「skill 고르기」·「하네스」 서술은 **동작이 같은 채** 위치만 옮겼다 — skill·프롬프트·스키마·점검표·검사 목록은 `pack/`(파일), 변종 배정·맥락·고쳐 쓰기 피드백·검사·고르기·망침·레코드는 이름 등록 플러그인. 모델 호출 바이트(호출 열쇠 3,203/3,203)·단위 상태·탈락 이유·레코드 글은 기준 장부와 **같다**(재생 동등성 — 허용 차이만 §E9.5).
- **도구 계약 판 2**(`contract_version = 2`, 소스 지문 범위 `[src, pack]`): precheck 항목 `pack.valid`·`pack.version_bumped`·`pack.output_matches`·`plugins.registered` 를 더하고 `env.no_tracing` 을 지웠다(LangSmith 없음). 오류 `pack_invalid`·`pack_version_not_bumped`·`plugin_unknown` 을 더하고 `purpose_not_open` 을 지웠다(용도는 엔진 **어휘**일 뿐 「열림」 상수가 없고, 이 도구는 묶음 용도 `cpt` 만 허용 — 어휘 밖은 `param_invalid`, 어휘 안 다른 값은 `param_value_not_implemented`). measure `rephrase.pack`(묶음 id·판·요청/검사 지문)을 더했다. measure·오류·나머지 precheck 이름은 그대로.
- **열쇠 식 판 2**: `unit_key` = `{tool, pack{id, version, request_digest}, plugins[요청 쪽 기술자], gencore{version, tree_digest}, harness{kind, runner, version}, roles, params{요청 쪽 파라미터}, base_seed, input, assignment, attempt, feedback_sha256?}`, `checker_version` = `ck-` + sha256(엔진 사본 tree_digest · 묶음 검사 쪽 지문 · 검사 쪽 플러그인 기술자 · 검사 쪽 파라미터 · 검증기)[:16]. 플러그인 지문 = **import 닫힘**(그 함수를 정의한 모듈에서 같은 도구 패키지 안 상대 import 를 따라 닿는 모든 파일의 sha256). 파라미터마다 열쇠 쪽 표지는 `params.py` 의 `KEY_SIDE`(공통 칸은 엔진 `keys.COMMON_KEY_SIDE`) — **분류 기준 한 줄(GE38)**: 요청 본문 바이트를 직접 지으면 요청 쪽, 재요청 여부·후보 수·고르기·탈락만 바꾸면 검사 쪽(`c2_retry`·`n_candidates`·`diversity_*` 는 검사 쪽 — 옛 열쇠에는 들어 있었으나 이제 `checker_version` 이 가름), 요청도 결과도 안 바꾸면 실행 쪽. 요청 쪽 플러그인이 읽는 검사 쪽 칸(`fact_checks` — 보존 목록 맥락·`check_draft`)은 `reads_params` 로 요청 쪽에도 든다. 시험 `test_pack_plugins_keys.py`: 요청 쪽 칸을 하나씩 바꾸면 `unit_key` 가 바뀌고, 검사 쪽 칸은 `checker_version` 만, 실행 쪽은 둘 다 그대로다.
- **후보 고르기 `select`**(GE32): 후보 n 개 고르기의 순위는 엔진 규칙 (탈락 검사 수 ↑, select 정렬 열쇠 ↑, 후보 번호 ↑) — `rp.most_diverse` 는 열쇠 `(-다양성, 자카드)`(소수 6자리, 자카드 None = 1.0)만 낸다. 순위 결과는 옛 코드와 같다.
- **요청 쪽·검사 쪽 모듈 분리**(GE47): 옛 `units.py` 의 규칙 코드를 `rpreq.py`(배정·사용자 메시지·LLM 도구·피드백 — 요청 쪽)·`rpchk.py`(C1 검사·다양성·고르기·망침·레코드 — 검사 쪽)·`rptypes.py`(공용 타입)로 갈랐다. 검사 쪽 닫힘에 `rpreq` 가 없고(시험 `test_request_and_check_modules_are_split_by_import_closure`) 요청 쪽 `check_draft`/피드백 닫힘에는 검사 코드가 있다(의도). `units.py` 는 엔진 칸·상태 기계에 잇는 접착이고 옛 이름을 다시 내보낸다(시험 호환).
- **지운 것**: 공용 사실 검사 `factcheck.py` 두 사본(정본은 엔진 `pmodel_gen/factcheck.py` 한 곳 — Q-E5 (가)) · 엔진의 `RJ_*`·`QJ_*` 점검표 상수와 용도 등록표(`PurposeSpec`·`register_purpose` — 점검표는 `pack/checklists/judge.yaml`, 용도는 묶음 `purpose`) · 코드 안 스키마·도구 문안·프롬프트 파일(→ `pack/`). 시험 옮김: `RJ_CHECKLIST_V1/V2`·`QJ_REASONS_V1`(옛 판 박제)은 `tests/rephrase_testlib.py` 로, 용도 열림 시험은 어휘·묶음 용도 시험으로, `c2_retry`·`diversity_mode` 가 열쇠를 바꾼다던 시험 둘은 「검사 쪽 — 열쇠 그대로·`checker_version` 이 갈림」으로 고침.
- **타입 사전 제안(수정 금지 — 계약 회차 몫)**: ① 레코드 `meta.gen` 에 `pack{id, version, request_digest}`·`gencore{version, tree}`·`harness.runner` 칸(지금 postcheck `gen.fields` 가 허용) ② `generation_units` `units.json` 머리에 `pack{…, check_digest}`·`plugins{request, check}`·`gencore`(·`replayed_from`) ③ `generation_units.stage` 닫힌 목록에 `filter`·`check_failed.step` 선택 칸(이 도구는 쓰지 않음) ④ 엔진 설계 §E9.5 의 허용 차이 표에 `gen.harness.runner` 한 줄.


## 생성 엔진 이행 단계 2 보완 회차 메모(2026-11-14 — 공통 흐름을 엔진으로, tool-builder)

사람 지시의 뜻은 「공통 부분은 코드(엔진), 생성기별 역할은 묶음(skill 자료)·플러그인」이다. 이 회차에 **단위 흐름 코드가 도구에서 엔진으로 갔다**(엔진 판 gc-5, `packages/pmodel-gen/src/pmodel_gen/packflow.py`).

- **옮긴 것**: 옛 `units.py` 의 `process_unit`·`gen_attempt`·`gen_nbest`·`judge_text`·`run_probes`(상태 기계 접착)는 지웠다. 이제 `cli.py` 가 `units.runtime_of(env)` 로 `PackRuntime` 을 만들고 엔진 `run_pack_unit`·`run_pack_probes` 를 부른다. 흐름의 순서·재시도 합계 2·후보 고르기 규칙·요청 본문 짓기·단일 호출/도구 반복·판정 인용 재대조는 엔진이 묶음 선언(`pack.yaml flow·loop`)과 플러그인 **이름**으로 돌린다. `check`·`assign`·`context`·`select`·`feedback`·`llm_tool`·`breaker`·`record`·`units` 모두 이름으로 골라 부른다(전엔 등록만).
- **플러그인 꼴이 바뀜**: 모든 플러그인이 첫 인자로 `PluginCtx`(읽기 전용 자료 — `params`·`shared`(= `RunEnv`)·`unit`·`axes`·`state`)를 받는다. 구현 코드(`axes_for`·`preserve_list_context`·피드백·검사)는 그대로이고 `rpreq`(요청 쪽)·`rpchk`(검사 쪽)에 엔진 호출 꼴 얇은 감싸기만 더했다: `assign_axes`·`context_slots`(생성·판정·망침 칸 자리 값)·`c1_feedback`·`c2_feedback`·`tool_*`(None 을 내면 그 단위에 안 붙음 — 법령 층 도구·자기 점검 도구) · `check_by_name`(합쳐 돌리는 검사 15개와 다양성을 같은 글에서 한 번만 돌려 이름으로 골라 줌)·`select_keys`(`Scored` — 정렬 열쇠 + 후보 장부의 다양성)·`break_fact`·`record_unit`(모든 단위의 장부 부가 칸 + 채택분 조각 레코드).
- **묶음 파일**: `pack/checks.yaml` 의 검사 순서를 옛 지적 순서(합친 검사 15개 → 다양성 → 차단목록)에 맞췄고 다양성에 `table_when_enabled: true` 를 붙였다(켠 run 에서만 c1 표에 오름). `pack.yaml` 은 `engine.min` 만 `gc-5` 로 올림(요청 쪽 지문에 안 드는 칸이라 묶음 판 2.13 그대로).
- **새 파라미터** `loop_runner`(닫힌 목록 `own` 하나 — 요청 쪽 표지, 이름·판이 열쇠의 `harness` 에 듦)·오류 `role_model_not_allowed`(`runtime_of` 가 시작 전에 모델 역할 한도 — 생성 1·판정 1 — 를 봄).
- **바뀌는 동작 한 가지(재생에는 안 걸림)**: 판정 칸 전송 결함이 이제 단위 `c2.judge_incomplete`(문답과 같음)로 내려가고 run 을 세우지 않는다(옛 다르게쓰기는 예외가 run 전체로 올라갔음 — 「데이터 실패는 파이프라인을 세우지 않는다」).
- **동등성(원격 0)**: `replay_diff` 로 기준 장부 `e948c598febc`(+짝 `e73261bd7a58`)를 다시 돌려 호출 3,203/3,203 열쇠·차례 같음, 보낸 호출 0, 단위 줄 370·조각 줄 127·calls 줄 3,203 차이 0, measure 차이 0(units.json 머리 새 칸 `pack`·`plugins`·`gencore`·`replayed_from` 만).


## 생성 엔진 이행 단계 3 회차 메모(2026-11-14 — 공통 명령 틀 `gencli`·compare 이전, 엔진 gc-6, tool-builder)

- **옮긴 것**: `cli.py` 의 `_run_generate`·`_endpoint_probes`·`_units_json`·measure 공통 조립과 `checks.py` 의 공통 precheck/postcheck(끝점·묶음·skill·재생·프록시·입력 읽기·호출 기록·비밀·단위 장부 머리)가 엔진 `gencli`·`gencheck` 로 갔다.
  `params.py` 의 공통 칸·등록부 항목 꼴은 엔진 `params.GenParamsBase`(43칸 가운데 28칸 — 칸별 정의가 옛 모델과 같음을 덤프 대조로 확인), `units.RunEnv` 의 공통 몫은 엔진 `runenv.RunEnvMixin` 이다. `compare.py`(709줄)는 **엔진 `compare.py`** 로 옮겼다 — 이름·인자·표 꼴·measure 이름(`rephrase.compare.rows|setup|diff`)·오류 이름은 그대로(도구 이름만 `GenTool.name` 에서 받음). 도구 `compare.py` 는 지웠고 시험 `test_compare.py` 는 엔진 `compare.post_report(GENTOOL, …)` 를 부른다.
- **남은 것(도구 고유)**: `cli.py` = 명령별 파라미터 키·`params_for` 의 옛 키 지움·단위 나누기 호출·단위 장부 줄·다양성/n-best/유창성/2차 판정 재시도 measure·`GenTool` 등록(`GENTOOL`). `checks.py` = 도구 고유 파라미터 검사(variants·styles·law_variant_kinds·audits)·`rp.*` 조각 산출 재검사·다양성/상태 기계 줄 검사·`postcheck` 개발 명령.
- **`units.py` 다시 내보내기 삭제**: 옛 `U.xxx` 다시 내보내기(요청 쪽 `rpreq`·검사 쪽 `rpchk`·타입 `rptypes` 에서 온 것)를 지웠다 — 시험이 그 모듈을 직접 import 한다. `units.py` 는 묶음에서 읽는 점검표·스키마·프롬프트 이름·skill 이름·`RunEnv`·열쇠 접착만 남음(374→156줄).
- **플러그인 꼴**: `units` 플러그인 `rp.units` 의 첫 인자가 엔진 꼴 `PluginCtx`(`PluginCtx.for_build(params)` — 입력을 읽은 직후라 호출 장부가 없어 `params` 만 있음)가 됐다(설계 판 3 §E9.9 ⑥).
- **시작 전 검사 한 항목 추가**: `endpoint.roles`(모델 역할 한도 — 생성 1·판정 1, 오류 `role_model_not_allowed`)를 `tool.toml [precheck] items` 에 더했다(추가만 — 계약 판 유지). `--precheck-only` 에서 잡힌다(설계 판 3 §E9.9 ②).
- **시험 하나 추가**: `test_plugin_reads_params`(엔진 `pmodel_gen/testing/params_spy.py` 로 플러그인 호출 동안 `ctx.params` 읽기를 기록 — 선언한 `reads_params`·같은 열쇠 쪽 표지 밖이면 실패). rephrase 에서는 위반이 없었고, `feedback`(피드백 글 sha 가 시도 열쇠에 듦)·`units`(실행 쪽 칸은 단위 목록만 바꿈)는 구조상 면제(근거는 `params_spy.py` 머리 글).
- **동등성(원격 0)**: 기준 장부 `e948c598febc`(+짝 `e73261bd7a58`) 재생 — 호출 3,203/3,203 열쇠 같음, 보낸 호출 0(cached_reuse 3,203), calls 줄·단위 줄 370·조각 줄 127 차이 0, measure 차이 0, units.json 차이는 허용 칸(`inputs[len]` — reuse 입력 하나 더)뿐. 실행 전후 `output/rephrase`·`output/qagen` 파일 목록·크기·시각 변경 0.
- **줄 수**: `cli.py` 1,019→416 · `checks.py` 1,066→605 · `params.py` 523→251 · `units.py` 374→156 · `compare.py` 709→0(엔진으로).

## 판정 방식 비교 회차 2 구현 메모(2026-11-15 — 엔진 gc-7, tool-builder)

- **명령 셋 구현**: `audit_import`·`rejudge`·`judge_compare` 는 엔진 공통 명령(`GenTool` 깃발 `audit_enabled`·`rejudge_enabled`). 도구 몫은 시트 꼴 훅(`auditsheet.py` — `AuditHooks`)과 개발 묶음 행 → 판정 입력 훅(`rjcand.py` — `judge_candidate_of`) 둘뿐이다.
- **판정 탭 검증(원격 0, 기준 장부 재생)** ㉠: `current` 갈래를 `replay` 로 돌리면 다르게쓰기 — 판정 항목 366·통과 127(기준 채택 127)·탭 열쇠 1,027/1,027(판정 883 + 망침 144)·보낸 호출 0, `rejudge.current_matches_base`·`rejudge.base_judge_covered` 통과.
- **`rejudge.current_matches_base` 의 범위(GE93)**: **기준 장부 항목에 대해서만** 장부 판정과 100% 같고 그 항목의 호출 열쇠가 모두 기준 장부에 있어야(보낸 호출 0) 한다. 개발 묶음 전용 항목(원격)은 대상이 아니다.
- **기준 재생 음성 대조**: 검사 하나를 뺀 도구 사본으로 돌리면 기준에 없는 요청이 나와 판정 전에 `rejudge_base_mismatch`(`rejudge.base_replays`, 끝 코드 2)로 멈춘다(문답 사본 ㉠).
- **감사 입력 금지(GE81)**: `audit.forbidden_in_pilot` 은 엔진 `gencheck.audit_forbidden_findings` 로 옮겨 `generate` 명령에만 적용한다(`audits` 칸은 공통 파라미터 — rejudge·judge_compare·compare 가 받음).
- v1 에서 가져온 것·버린 것: 해당 없음(v1 에 판정 방식 비교 명령이 없음 — 개발 묶음 감사 폴더 꼴만 v2 파일럿 회차들의 산물).

## 판정 방식 비교 회차 4 메모(2026-11-15 — 묶음 판 2.14·엔진 gc-8, tool-builder, D2-0486)

- **판 2.14 = 판정 칸이 문장 맞대기(D2-0486 ①)**: 판정 변형 `judge_variants/aligned` 를 판정 칸으로 옮김 — `prompts/judge.user.txt`(id `rj-9`)·`schemas/judge.schema.json` 은 회차 3 변형 `prompt.md`·`schema.json` 과 **바이트 같은 복사**, `plugins.context` 끝에 `rp.align`, `loop.judge` 삭제(판정·망침 칸은 도구 없는 한 번 호출 — rejudge 의 `_arm_loop` 와 같은 효과, `loop.*.on` 자리에는 값을 직접 못 적어 열쇠를 지움). 점검표(`checklists/judge.yaml`)는 변형 `checklist.md` 머리와 항목·이유 코드가 같아 그대로. 변형 폴더·`judge_variants` 선언은 지움(이 묶음으로는 rejudge 의 `aligned` 갈래를 더 못 씀 — `rejudge.variant_declared` 가 막음). 생성 칸·검사 묶음은 그대로.
- **판정 요청 열쇠 일치(원격 0)** ㉠: 기준 장부 `e948c598febc` 를 판 2.14 로 관대 재생(캐시 = 기준 장부 ∪ aligned 재판정 기록 `1cd4a63014f5`, 캐시에 없는 호출은 보내지 않고 전송 결함으로 돌림 — 개발 확인 스크립트, 제품 아님) → 판정 칸 호출 249/249 가 aligned 기록에 있음, aligned 기준 장부 항목 가운데 새 run 이 닿은 249 항목의 판정 열쇠 249/249 같음, 망침 칸은 같은 단위·같은 망친 글 11/11 같음(나머지 망침은 채택 집합이 달라 다른 단위·다른 글). 생성 칸: 바뀐 판정에 기대지 않는 기준 장부 생성 호출(첫 시도 + 1차 검사 뒤 고쳐 쓰기) 1,894/1,894 가 새 run 에 같은 열쇠로 있음, 새 run 의 생성 호출 2,057 가운데 캐시 밖 156 은 모두 앞 시도가 문장 맞대기 판정에서 탈락한 뒤의 고쳐 쓰기(피드백이 달라짐 — 의도된 차이).
- **피드백·결정 검사**: `rp.c2_feedback` 은 점검표 어긋난 항목·이유 코드·인용만 쓰므로 새 스키마(`pairs` + 같은 점검표)와 맞음 — 고치지 않음. aligned 기록 판정 439건 진단 ㉠: 「어긋난 짝이 있는데 pass」 0건, 「짝이 짚은 항목을 점검표가 ok」 13건(모두 다른 항목으로 fail), 「fail 인데 어긋난 짝 없음」 24건 — 엔진 `check_judge`(점검표 기준) 그대로 둠(비교 때 잰 판정과 같게).
- **남는 것**: 판정 도구(`read_source`·`verify_quote`)는 `plugins.llm_tool` 에 남았으나 부르는 칸이 없음, 파라미터 `judge_max_model_calls` 는 다르게쓰기 묶음이 더 가리키지 않음(문답은 씀) — 다음 정리 회차 후보. 판정 틀의 「한정어·권장어 강조」 문장(rj-8)은 aligned 틀에 없음(점검 항목 `conditions`·`strength` 가 같은 몫).
- **가짜 엔진(gc-8)**: 한 번 호출 판정(도구 없음 — `response_format` 구조 출력)에도 점검 목록을 스키마에서 채움(시험 대역 — 옛 시험 `checklist` 칸 단언이 그대로 돎).
- **개발 묶음 새 통과분 꼴(audit16)**: 시트 `{id, source(원천 이름), original, candidate}` + 열쇠 `{id, item_id, arms, unit_id}` → 층위 `new_pass`, 행 `origin.item_id` = 판정 항목 id(엔진 `audit._row`). judge_compare 가 이 값으로 라벨을 rejudge 항목에 붙임(rejudge 다시 돌리지 않음).
- 시험 고침(판 2.14 꼴 — test-engineer 검토 요청): `test_rpalign`(변형 → 판정 칸) · `test_judge_cost`(판정 1회 호출) · `test_generate`·`test_cross_judge`·`test_pack_plugins_keys`(스키마 속성 순서 `pairs` 먼저·묶음 판 2.14·`judge_max_model_calls` 참조 없음) · `test_fc7`·`test_pass_rate_pure`·`test_v212`(틀 id `rj-9`) · `test_audit_import`(새 통과분 꼴).
- v1 에서 가져온 것·버린 것: 해당 없음(v1 에 판정 방식 비교·문장 맞대기 판정 없음).


## 대량 생성 범위 회차 메모(2026-11-16 — 엔진 gc-11, tool-builder, 사람 결정 D2-0498 · 범위 D2-0499)

- **엔진 gc-11(공통)**: `scope = all` 구현(산출 용도 `train` — 생성 모델 라이선스가 `training_licenses` 밖이면 시작 전 `generator_license_denied`) · 생성 범위 고르기 `selection.py`(해시 몫 `part`·원천별 부분 몫 `subsets`·경찰 소관 거름 `police_ministries`·원천 필드 거름 `src_filters`) · 동시 단위 수 `concurrency`. 모두 실행 쪽 칸이라 단위 열쇠·호출 시드에 들지 않는다 — **시범 몫 run 의 자리 = 전체 run 의 같은 자리 = 같은 요청 바이트**. 설계 정본은 [`generation-engine.md`](../design/generation-engine.md) 머리 「엔진 gc-11」.
- **이 도구에서 바뀐 것**: ① 보존 거름 `held_granularity`(기본 `doc` = 옛 동작 · `item` = sftgen `heldmap.py` 복사로 조항 대응 — 문서째 보존은 문서째, 보존 조항에 걸친 조각만 `skipped(held_out)`, 장부 줄에 `held: doc|item|unsure`) · ② 부칙 제외 `exclude_addenda`(기본 false = 옛 동작, sftgen·qagen 과 같은 표지·measure 꼴 `rephrase.excluded_addenda`) · ③ 공통 소관·원천 필드 거름(`skipped(ministry)`·`skipped(src_field)` — 검사 순서: 생성 입력 → 짧음 → 보존 → 범위 밖 → 소관·원천 필드 → 부칙 → 표 위주) · ④ 해시 몫은 단위 나누기 앞(`rpreq.run_rows` — id 순 → 몫 → 표본 `limit`, 멱등), **보존 판정 색인·이웃 조각·법령 이름 표는 몫으로 거르기 전 입력 전부로**(시범과 전체의 요청이 같게) · ⑤ 사후 검사 `gen.no_held_out`·`units.covers_input` 이 같은 규칙(조항 단위 run 은 heldmap, 몫은 `run_rows`) · ⑥ measure `rephrase.selection`(엔진이 채움)·`rephrase.excluded_addenda`, `rephrase.held_out_overlap.doc` 은 단위 나누기와 같은 판정. 기본값이면 `params_for` 가 새 키를 지워 옛 params_hash 그대로.
- **기본값을 옛 동작으로 둔 까닭(설계 범위 안의 결정)**: 지난 파일럿·확인·판정 비교 단계(`rephrase_pilot`·`rephrase_confirm`·`rephrase_rejudge_*` — rejudge 는 기준 장부를 그 장부의 파라미터로 재생)가 같은 단위 집합을 다시 지어야 하므로. 새 값은 대량 단계만 config `rephrase.exclude_addenda: true`·`rephrase.held_granularity: item` 으로 읽는다.
- **동등성(원격 0)** ㉠:
  - 엄격 재생 — 같은 묶음 판(2.14)의 최신 장부 `rephrase_confirm` 판 2(units `8cdd1b4dbd6e` + 짝 `e2ac66580302`): 호출 2,637/2,637 열쇠·차례 같음, 보낸 호출 0(cached_reuse 2,637), calls 줄·단위 줄 370·조각 줄 88 차이 0. measure 차이는 새 칸 둘(`rephrase.selection` — 입력 370·몫 없음, `rephrase.excluded_addenda` — 꺼짐, 입력의 부칙 조각 39)뿐, units.json 차이는 `gencore.*`·`plugins.*.closure_sha256`·`inputs[len]` 뿐.
  - 관대 재생 — 기준 장부 `e948c598febc`(+짝 `e73261bd7a58`, 묶음 2.13): 판 2.14 로 바뀐 판정 칸 때문에 엄격 재생이 안 되어 회차 4 와 같은 방법(캐시 = 기준 장부 ∪ aligned 재판정 기록 `1cd4a63014f5`, 캐시 밖 호출은 보내지 않고 전송 결함으로)으로 **HEAD 소스와 작업본 소스를 각각** 돌려 맞댐 — 두 판의 호출 2,375 건 (단위, 시도, 칸, 차례, 열쇠) 집합이 같음, 단위 줄 370 은 허용 칸(`unit_key`·`checker_version`)을 뺀 뒤 차이 0, 조각 63 글 같음. 칸별 (캐시 적중, 밖): 생성 1,901·156 · 판정 249·0 · 망침 17·52 — 회차 4 기록(판정 249/249, 생성 2,057 가운데 캐시 밖 156)과 같음. 기준 장부 첫 시도 생성 호출 1,774/1,774 가 새 run 에 같은 열쇠로 있음.
  - 실행 전후 `output/` 새 파일 0(샌드박스는 `pmodel_gen.testing.replay_diff.sandbox`).
- **시범 ⊂ 전체(가짜 끝점)**: `tests/test_bulk_scope.py` — 12 조각에서 몫 1/3 시범(단위 3)을 돌린 뒤 몫 없는 전체 run 이 시범 장부를 reuse 로 읽음: 시범 단위 줄 3/3 이 전체 run 의 같은 줄과 바이트 같음, 시범 조각 줄 ⊂ 전체, 시범의 망침 밖 호출 6/6 이 전체에 같은 열쇠, 전체 run cached_reuse 9. 다르게쓰기에는 run 끝 중복 제거가 없어 차이 0(sftgen 은 `sg.dedup` 몫만 다를 수 있음 — sftgen.md §24).
- **대량 1단계 계획 건조 실행(원격 0 — 조각 승인 판 v3 + 보존 v0.1@v2, 대량 레시피 값)** ㉠: 전체 단위 법령 406(소관 거름 64,739 · 보존 조항 5,224 · 부칙 228 · 짧음 12,985) · 행정규칙 213(소관 71,301 · 부칙 89) · 매뉴얼 10,854 · 교재 2,750 · 수사 교재 153 = **14,376**(제안서 §1.3 「제안」 열과 같음). 시범 몫(20 중 [0, 1]) 단위 34·23·1,031·258·19 = 1,365. 한글 파일 행정규칙(34.9만 조각)은 원천 필드가 없어 단계를 두지 않음.
- **레시피**: `rephrase_bulk_pilot_<원천>`·`rephrase_bulk_core_<원천>`(원천 = law·admrul·manual·textbook·investigation_textbook). each_model 이 단계 안 run 을 모델 이름으로 합치므로 원천마다 단계 하나. 전체 단계는 `reuse: art://rephrase/rephrase-bulk-pilot-<원천>-units@approved` — 시범 승인 전엔 「막힘」.
- v1 에서 가져온 것/버린 것(D2-0054): 이 회차에 대응하는 v1 모듈(해시 몫·시범 재사용)은 확인하지 못함 — v1 사고 목록의 「중간 산출을 메모리에만 둬 16.6 GPU-h 손실」만 해당하며, 엔진은 호출마다 `_partial` 디스크 기록·같은 명령으로 이어 함(gc-3 부터)이고 이번 회차는 거기에 「시범 장부 = 전체 run 의 캐시」를 더함.
