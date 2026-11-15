# sftgen — 지시학습(SFT)용 근거 인용 문답 생성(질문 → 근거 인용 응답 → 판정) — 계약 판 1(문안, 구현 전)

> **상태(2026-11-15)**: 계약 **판 1 문안**. 코드·`tools/sftgen/`·`tool.toml`·types.toml·config·레시피·gates 는 **아직 없음** — 이 문서의 표·초안을 구현 회차가 옮긴다(§17). config·타입·레시피는 **제안**(§12·§3.2·§14)이며 값은 사람이 정한다(§16).
>
> **근거**: 사람 지시 **D2-0485**(v1 SFT 생성 분석 → 우리 구조로 구현, port-from-v1 먼저) · **D2-0478**(생성 Qwen `qwen3-5-122b-a10b` · 판정 `gpt-oss-120b` 고정) · **D2-0153**(매뉴얼·교재·논문 문항 생성을 엶 — 지시학습·강화학습, 꼴 다양, 근거 고정 서술형 ≤ 30%) · D2-0129(경찰 소관 법령 문항 — 학습 전용) · **D2-0090·D2-0092**(설계 원칙 9 — 검증 가능한 조건 아래에서 생성) · **D2-0035**(다턴·도구 사용은 평가 전용 격리 트랙) · D2-0468·D2-0473 ②(멈출 기준·표본 분리 · 대량 생성의 문 둘) · D2-0464(문답 기준: 엄격은 정확성에만) · D2-0475(봉인 단계 도구 불변) · D2-0482(trainset 보류 — 손대지 않음) · D2-0050(증류 off) · D2-0067·D2-0116 ⑩·D2-0119 ①(SFT 혼합 비율·경찰 몫).
> **공통 규약**: 설계 정본 [`docs/design/generation-engine.md`](../design/generation-engine.md)(판 4.2 — 「엔진 §E…」) · [`docs/design/generation-common.md`](../design/generation-common.md)(「생성 공통 §G…」). 이 문서는 그 둘이 정한 것을 **되풀이하지 않고** SFT 생성기 몫만 적는다.
> **이름**: 도구 `sftgen` · 묶음 `sft-qa`(엔진 §E8 카드 ③ 이름 그대로) · 검사·플러그인 앞머리 `sg.` · skill 앞머리 생성 `sg-`·판정 `sj-`.
> **표기**: ㉠ 이 회차에 내가 잰 값(파일·산출 직접 집계, 스크립트 `python3 -I`, 작업 디렉터리는 산출물 밖) · ㉡ 원문(코드·manifest·config·장부)에서 읽은 값 · ㉢ 남의 보고 — 경로만 적고 수치는 옮기지 않는다. 설정 **값**은 config 를 가리키고 이 문서에 복제하지 않는다.

---

## 1. v1 이식 — port-from-v1(D2-0054 · D2-0485)

### 1.1 v1 의 「가장 최신 SFT 생성」은 어디인가 ㉠

| 자리 | 마지막 | 판단 |
|---|---|---|
| `/DATA/dsm/repo`(지시에 적힌 경로) | git 마지막 커밋 2026-09-08, 작업 트리 깨끗 · `s03_augment/run.py` 1,089줄 | **낡은 사본** — 산출은 그 뒤로도 계속 나왔다 |
| `/DATA/police-model/dsm`(이 저장소 안 v1 사본, 읽기 전용) | git 마지막 커밋 **2026-10-14**(`3b9498a`) · `s03_augment` 마지막 커밋 **2026-10-11**(`7046272` D-0664·D-0665) · `run.py` 6,893줄 | **이 기계에서 가장 최신** — 분석은 이 사본으로 했다 |
| 산출 `/DATA/artifacts/s03_augment/` | manifest 235개, 마지막 2026-10-12. **SFT 마지막 실행: `sft_skeleton_qa` 2026-10-11T19:42 · `sft_response` 2026-10-11T23:21**(코드 지문 `62b58a8ba2ae2036`) | 산출 폴더 `data/material/{synthetic_instruction, sft_skeleton_qa, sft_response}` 가 그 실행본 |
| `/DATA/dsm/artifacts/s03_augment/` | 마지막 2026-09-08 | 옛 사본 |
| `s11_finetune`(SFT 학습) | `/DATA/artifacts` 에 s11 산출 0 | **v1 은 SFT 학습을 한 번도 돌리지 않았다** — 생성 데이터만 있고 학습 효과 실측 없음 |

- **더 최신 판이 있을 가능성**: 있다. v1 은 2026-11-11 사람 확인 기준 **아직 진행 중**(다른 장비)이고, 2026-09-08 커밋이 「프록시 경유 새 서버로 이전 계획」이다. 이 기계의 마지막 산출이 2026-10-12 이므로 그 뒤 판(코드·산출)은 이 기계에 없다. 이 문서의 v1 수치는 **2026-10-12 산출 기준**이다.
- 산출의 코드 지문(`62b58a8b…`)이 `dsm/` 의 어느 커밋인지는 대조하지 않았다(v1 코드 지문 계산은 v1 실행이 필요해 금지 범위).

### 1.2 v1 이 SFT 데이터를 만든 길(셋 + 조립 하나)

| v1 단위 | 입력 원천 | 질문 | 응답(정답) | 검증 | 품질 실측(2026-10-11 산출) |
|---|---|---|---|---|---|
| `synthetic_instruction`(청크 기반 SFT 시드, `run.py:6860` → `_unit_qa_sharded(purpose="sft")`) | 정제 청크 — 판례·법령·논문·매뉴얼·교재 | Qwen3.8-27B 가 형식 프롬프트(`prompts/f_*.yaml`) + 난이도 블록으로 질문 생성 | 꼴마다 「정답 주인」이 다름: **solver**(규칙이 계산 — 날짜 계산·슬롯 추출·법조 적용), **model_span_verified**(모델이 답 + 근거 구절, 코드가 축자 대조), **by_construction**(기권) | 결정 검사(`qaval.py` — 스키마·언어·근거 구절 축자·정답 ⊂ 근거·값 바꿈), 근접 중복. **모델 검사는 실행 안 함**(채택분 전부에 `model_check_not_executed`) | ㉠ 155,638행 · 채택 148,651(95.5%) · 탈락 6,987(검증 실패 6,309·근접 중복 655). 채널: 판례 131,854(84.7%). 꼴: 법조적용 31,750·날짜계산 27,024·사실검색 19,388·사지선다 18,277·슬롯추출 17,771·답 없음 17,543·답 가능 확인 16,898 — **목표 14꼴 중 7꼴만 산출**, 120,313행이 다른 꼴로 재배정(`rerouted_from`, 예: 추론 사슬 요청 → 법조적용 8,021). 난이도: 값이 있는 155,617행 **전부 L1**(설계는 L1~L4 0.2·0.3·0.35·0.15). 질문 고유 비율 81,324/137,046(59.3%), 1위 「위 사실관계에 적용될 죄명과 근거 조문을 쓰시오.」 31,364회. 맥락 지시어(「위 ·이 사건·이 문서·본문·자료에·제시된·주어진」) 38.4%. 정답 길이 중앙값 15자(90% 51자). 「답 없음」 17,543건은 **질문 칸이 없음**(기권 문장만) |
| `sft_skeleton_qa`(사건기록 골격 문항, `_unit_casesynth_qa(want_purpose="sft")`) | 합성 사건기록(`casesynth` — 규칙 골격 + 모델 렌더) | 질문 틀 + Qwen3.8-27B | 규칙(solver)이 계산, 서술 셋은 정답키 자리만 | 규칙 대조 | ㉠ 832,212행 · 채택 824,862, 난이도 칸 전부 비어 있음. ㉢ 결함 실측(고유 질문 비율·평가 질문과 글자 일치·실존 공인 이름과 같은 가공 인명·피해자 없는 죄의 피해금액)은 [`docs/research/2026-10-30_v1-datagen-defects.md`](../research/2026-10-30_v1-datagen-defects.md) §5.2 를 직접 확인 |
| `sft_response`(응답 작성, `_s03lib/responder.py`, D-0592) | 위 골격의 세 유형(되묻기·요약분류·서류작성) | 골격 질문 그대로 | **gemma-4-31B-it 가 모범답안 작성**(질문은 Qwen 이 썼으므로 계열을 가름) | 규칙: 되묻기 = 물음표·빠진 항목 이름·숨긴 값 안 씀 / 요약분류 = 라벨 일치·길이 / 서류작성 = 필수 표면 전부. 루브릭 축은 기록만 | ㉠ 252,796행 · 채택 235,305(93.1%) · 탈락 문서 짧음 8,452·라벨 불일치 234·숨긴 값 지어냄 13 · 응답 길이 중앙값 되묻기 56·요약분류 176·서류작성 192자. 표본에서 「피고소인을 특수(제319조 각 죄명)로 고소합니다」처럼 **분류 라벨을 문장에 그대로 끼운 채택분**이 보임 ㉠ |
| `s11_finetune` 조립(`_render`·`_select`·`_quota_pick`) | 위 셋 + 외부 지시 풀 | `parsed.question` 만 지시로 | `response` → `answer` → `solver_answer` 순으로 응답 | 품질 대용치 `_quality`(검사 칸 수) 상위 + 형식 쿼터(D-0608) | 실행 0회. **지시에 청크(맥락)를 붙이지 않음** — 「위 사실관계…」 질문이 맥락 없이 학습에 들어가는 구조 ㉡(`s11 run.py:107`) |

- 응답 작성이 따로 생긴 이유(사고): 골격 세 유형의 응답 칸에 **채점용 정답키**가 들어 있었고 s11 이 그것을 응답으로 썼다 — 응답 칸이 「차 있어서」 빈 칸 검사를 통과했다(전수 261,884건 · 채택분의 31.1% ㉡ `responder.py` 머리 글).
- 난이도 등급(L1~L4)을 넣은 이유: v1 조사가 인용한 독일 법령 합성 QA 연구 — 등급 없이 만든 합성 지시가 8B 모델을 베이스보다 나쁘게 만들었다는 보고(수치는 `dsm/SP03_augment/research/2026-09-12_sft_rl_scale.md` §4.1 을 직접 확인 ㉢). v1 은 등급을 계약에 넣었지만 **산출은 전부 L1** 이었다(원인 미확정 — `_pick_difficulty` 코드는 고르게 나눠 보임, 실행 당시 계약 값이 달랐을 수 있음).
- 근거 붙인 꼴/근거 없는 꼴 분기: v1 SP11 PRD §3-2 가 「본문 지칭 질문은 본문을 앞에 붙이고, 아니면 그대로」 규칙과 비율 비교 실험(F4)을 적었으나 구현 전 멈춤 ㉡.
- CaseQA(`s05_caseqa`): 합성 사건기록에서 뽑는 **평가** 문항이라 이 도구와 무관(맥락 있음/없음 두 조건 풀이 생각만 §5.2 렌더 몫에 참고) ㉡.

### 1.3 가져올 것 / 버릴 것 / 이유

**가져올 것 12**

| # | v1 의 것 | 우리 자리 | 이유 |
|---|---|---|---|
| T1 | 꼴마다 「정답 주인」 표지(`answer_owner`: solver · model_span_verified · model_span_grounded · by_construction) | 레코드 `meta.gen.core.kind` — 꼴마다 **코드가 고정하는 핵심**이 무엇인지(§5) | 원칙 9 ① — 무엇을 기계가 확인하는지 꼴마다 밝힌다 |
| T2 | 근거 구절 축자 확인(`evidence ⊂ source`)과 f_why_how 의 「거는 자리를 옮긴다」(답이 문장이면 답의 내용이 근거에 있는지로) | `sg.evidence_in_source`·`sg.a_no_new_values`·`sg.a_no_new_names`(§8) | 자유 응답의 사실성을 문자열로 확인하는 가장 싼 길 — 우리 공용 사실 검사(엔진 `factcheck`)로 |
| T3 | 꼴별 재료 전제(`_router.yaml#preconditions`) — 재료가 없으면 만들지 않음 | `sg.core`(span 플러그인)가 핵심을 못 찾으면 `skipped(no_slot)` | 지어낸 핵심으로 채우지 않음 |
| T4 | 결정적 배정(sha256 순위로 꼴·난이도) | `sg.assign` — 엔진 열쇠 규약(생성 공통 §G4) 안 | 재현 ②단계 |
| T5 | 난이도 4단계(정의 → 어투 바꿔 묻기 → 사실 적용 → 결합) | 꼴 `definition`·`situation_to_rule`·`two_span_compare` + 질문자 축 `asker`(§5) | 꼴로 난이도를 통제(프롬프트 수를 곱하지 않음) |
| T6 | 응답 작성자와 검수자 계열 분리(gemma 작성 · Qwen 검수) | 생성 Qwen · 판정 gpt-oss(D2-0478 — 이미 정해짐) | 자기 판정 위험 |
| T7 | 응답 규칙 검사(필수 표면 전부·라벨 일치·물음표) | 꼴 핵심 검사 `sg.core_present`(요건 전부·절차 순서·적용 규정 이름·두 곳 모두) | 기계로 확인되는 핵심은 코드가 본다 |
| T8 | 「정답키를 응답으로 쓴」 사고 | 레코드 플러그인이 `messages` 를 **완결 문장 응답**으로 직접 짓고, 하류가 다시 펴지 않음(§4) | 응답 칸 자체가 계약 |
| T9 | 형식별 쿼터(D-0608 — 품질 대용치가 원천 순서로 갈랐던 사고) | 꼴 몫은 단위 계획에서 결정적으로, 산출 꼴 분포를 measure·postcheck | 몫을 산출에서 확인 |
| T10 | 근거 붙인 꼴 / 근거 없는 꼴 분기(SP11 PRD §3-2) | 레코드는 근거 없는 꼴 + 근거 조각 id·구간, 근거 붙인 꼴은 mix 가 지음(§4.2) | 생성 한 번으로 두 렌더 |
| T11 | 카나리아(표본 → 측정 → 본 실행) | 파일럿 20 → 소량 → 감사 → 멈출 기준(§15) | 사람 원칙 「항상 파일럿 먼저」 |
| T12 | 「선언한 검사가 실제로 돌았나」(v1 전 채택분이 「실행 안 함」) | config `synth.run_guards.declared_checks_must_run` 그대로 + postcheck `sg.checks_ran` | 선언만 하고 안 도는 검사 방지 |

**버릴 것 16**

| # | v1 의 것 | 이유 |
|---|---|---|
| X1 | 합성 사건기록(`casesynth`) 위의 골격 문항·서류작성·요약분류·되묻기 | LLM 사건 합성은 보류(config `synth.llm_generation: deferred`, 112 신고 대화 삭제 D2-0129). v1 실측 결함(실존 공인 이름·피해자 없는 죄 피해금액·평가 질문과 글자 일치) |
| X2 | `f_tool_call`·`f_multiturn_clarify` | 이번 주기 다턴·도구 사용 학습 없음(D2-0035 — 평가 전용 격리 트랙). `f_tool_call` 은 v1 에서도 도구 스키마가 없어 0건 ㉡ |
| X3 | `f_dualuse_refuse`·`f_overrefusal_guard` | v1 도 사람 저작으로 넘김(D-0575). 우리 안전 몫은 사람 원천(config `sft.general_safety`) |
| X4 | 규칙 계산 꼴 `f_date_calc`·`f_slot_extract`·`f_statute_apply`·`f_element_check`·`f_procedure_legality`·`f_contradiction` | 정답을 규칙이 계산하는 과제는 결정적 변환(derive·trainset)의 몫 — 모델이 끼면 안 됨. v1 법조적용은 같은 질문 31,364회 ㉠ |
| X5 | 짧은 답 꼴 `f_fact_lookup`·`f_mcq4`·`f_truefalse`·`f_cloze_short`·`f_mcq_negative` | CPT 문답(`qagen`)이 같은 조각에서 이미 만듦. 그 산출을 SFT 고정 데이터에 넣을지는 열린 결정 Q2-121 ⑥(§2.3) |
| X6 | `f_unanswerable`·`f_answerable_guard` | 근거를 붙인 꼴에서만 뜻이 서고, v1 「답 없음」 17,543건은 질문 칸이 없었다 ㉠. 「답 없음」 학습은 사람 저작 MRC 쌍(config `qa.mrc_unanswerable_pairs`, trainset 안건)으로 |
| X7 | `f_reason_chain`·생각 흔적(think) 증류 | 증류 off(D2-0050). 생성기의 생각 글은 엔진 `c1.think_leak` 로 거름. 사례 적용 응답의 「근거 → 적용 → 결론」 구조로만 |
| X8 | `f_multihop`(사건기록 재료) | 문서 안 결합은 `two_span_compare` 가 맡음 |
| X9 | 한 stage 18단위·전역 계약 파일(`qa_formats.yaml`) | 도구 하나 = 묶음 하나(엔진 §E4.1) |
| X10 | 품질 대용치 `_quality`(검사 칸 수로 순위) | 선별은 판정 통과·감사로 — 대용치가 원천 순서로 갈랐던 사고(D-0608) |
| X11 | 물량 연역식(880,000·기록당 30문항) | 물량은 파일럿 뒤 사람(§16) |
| X12 | 맥락 지시어 질문 + 조립이 질문만 옮김 | 질문 혼자 섬 검사(`sg.no_context_reference`·`sg.key_named`) + 레코드가 대화를 완결 |
| X13 | 모델 검사 「실행 안 함」 상태의 채택 | 판정 전수(§9) |
| X14 | 형식 재배정(rerouting — 120,313행) | 꼴을 바꿔 채우지 않음. 핵심이 없으면 `skipped(no_slot)` 로 셈 |
| X15 | 난이도 「선언 ≠ 산출」(전부 L1) | 배정 축 분포를 measure 하고 계획 분포와 다르면 postcheck 실패(`sg.assign_matches_plan`) |
| X16 | 판례 84.7% 편중 | 층별 허용 꼴(config)·조각당 상한(config `synth.domain_doc_qa.max_items_per_chunk`) · 판례는 이 도구 밖(§5.3) |

**v1 교훈 인용 6**(경로를 직접 확인할 것)
- `dsm/pipeline/stages/s03_augment/_s03lib/responder.py` 머리 — 「루브릭은 채점하는 방법이고 응답을 만드는 방법이 아니다」, 정답키가 응답 칸을 채워 빈 칸 검사를 통과.
- `dsm/pipeline/stages/s11_finetune/run.py:136` `_quality` — 「품질 점수 자리가 산출에 없다. 검사 결과로 근사한다」 → 원천 순서로 갈림(D-0608, `:290` 주석).
- `dsm/contracts/qa_formats.yaml` `purpose_profiles.sft.difficulty.why` — 등급 없는 합성 지시의 부호 반전 위험, 「s03 카나리아는 생성 품질만 보지 학습 뒤 성능을 못 본다」.
- `dsm/pipeline/stages/s03_augment/prompts/f_why_how.yaml` — 「채점을 완화한다 … 거는 자리를 옮긴 것」(답 문장의 내용어가 근거 안).
- `dsm/SP11_finetune/PRD.md` §3-2 — 본문 지칭 질문을 본문 없이 학습하면 「성립하지 않는 질문을 학습」.
- `docs/research/2026-10-30_v1-datagen-defects.md` §5.4 R-S1~R-S8(v2 쪽 v1 결함 정리) — 레코드 자족·질문 다양성·인명·평가와 분리.

---

## 2. 하는 일 · 하지 않는 일 · 다른 단계와의 관계

### 2.1 하는 일
- 정제 조각(`source_chunks`)에서 **경찰 매뉴얼·교재·경찰 소관 법령·경찰청 소관 행정규칙**(그리고 사람이 정하면 논문 — §16 ①)의 지식을 묻는 **질문 한 턴 + 근거 인용 응답 한 턴** 대화 레코드를 만든다.
- 정답의 핵심(절차 순서·요건 목록·적용 규정·두 근거)은 **코드가 조각에서 고정**하고, 응답 속 수치·조문·법령 이름·인용은 **근거와 대조**한다(엔진 `factcheck` 재사용). 자유 서술 꼴(`explanatory`)은 근거 대조만 가능한 꼴로 따로 세고 몫 상한을 둔다(D2-0153 ④).

### 2.2 하지 않는 일
- 평가 문항을 만들지 않는다(원칙 9 조건 ⑤ · D2-0153 ②). 매뉴얼·교재 평가 문항은 별도 계획(Q2-120).
- 다턴·도구 호출·생각 흔적·안전(거절) 응답을 만들지 않는다(§1.3 X2·X3·X7).
- 판례·논문 사건 사실·서지·개정일을 묻지 않는다(config `synth.qa_generation_rules`).
- 규칙으로 정답이 계산되는 과제(trainset·derive 몫), 짧은 답 문항(qagen 몫)을 다시 만들지 않는다.
- 앞 단계 산출의 상태를 바꾸지 않는다(D2-0048). 섞기·렌더·몫 집행은 `mix`.

### 2.3 새 도구로 둔다 — 설계 범위 안의 결정(장부 기록 대기)

| 선택지 | 판단 |
|---|---|
| (가) **새 도구 폴더 `tools/sftgen`** + 묶음 `sft-qa` | **채택**. 엔진 §E0·§E4.1 「도구 폴더는 생성기마다 하나 · 도구 하나 = 묶음 하나」. 단계가 둘(질문 → 응답)이고 레코드 꼴(대화)·용도(sft)·산출 타입이 다름 |
| (나) `qagen` 에 SFT 꼴을 더함 | 버림 — `qagen` 의 `src`·`pack` 을 고치면 그 도구의 실행 열쇠(소스 지문)가 바뀌어 승인된 `qagen-pilot`·판정 비교 산출이 「낡음」이 된다(「뒤 단계가 앞 단계를 낡게 하지 않는다」 · D2-0475 의 같은 원리). 묶음 하나에 용도 둘(cpt·sft)도 엔진 꼴이 허용하지 않음(`purpose` 하나) |
| (다) `rephrase` 처럼 한 도구 안 갈래 | 버림 — 같은 이유 |

- 봉인 단계 도구(`pbench` 등)·이행된 두 생성 도구는 **읽지도 고치지도 않는다**. 엔진 사본은 동기화 명령으로 새로 만든다(엔진 §E7.2 — 지금 정본 `gc-7`).

### 2.4 SFT 섞기(config `sft`)와 열린 결정 Q2-121 ⑥ 과의 관계

| config·결정 | 이 도구와의 관계 |
|---|---|
| `sft.general_ratio`(일반 지시 몫) | 이 도구 산출은 **도메인 몫**(general_ratio 밖) 쪽이다 |
| `sft.mix.police_share_min`·`police_share_targets` | 지금 경찰 몫으로 세는 이름은 형사 법령 QA·115 형사 쟁점뿐 ㉡ → **이 도구 산출은 경찰 몫으로 세지 않는다.** 경찰 소관 법령·행정규칙·매뉴얼 문항을 몫에 넣을지는 사람 결정(§16 ⑦). 레코드는 `meta.task.share_tags` 자리를 비워 두고, 이름이 생기면 그 이름을 그대로 씀(trainset §5.3 규칙 재사용) |
| `sft.mix.domain_reading_max`(문서 독해 상한) | 근거 없는 꼴 레코드는 독해가 아님. mix 가 근거 붙인 꼴로 렌더하면 그 레코드는 독해로 셈 — 집행은 mix |
| `sft.mix.cpt_qa_overlap: allowed_with_exposure_count` | 같은 조각에서 나온 CPT 문답과 겹침 허용 + 노출 수 기록 → 레코드 `meta.exposure_key = "<source_doc_id>#<unit_key 또는 ''>"`(trainset §4.1 과 같은 열쇠) |
| `sft.mix.long_response_max_tokens`(Q2-088 대기) | 이 도구는 응답을 자르지 않고 글자 수를 기록(`sftgen.answer_chars`) — 상한 집행은 mix |
| `synth.domain_doc_qa.explanatory_max_share` | 설명형 꼴의 몫 상한 — 이 도구는 **계획에서** 상한 안으로 단위를 짓고 채택 몫을 measure, 최종 집행은 mix(분모에 다른 생성 문항이 들어올 수 있음 — §16 ③) |
| **Q2-121 ⑥**(생성 문항을 지시학습 고정 데이터 B0·B1 공통에 넣을지 — 추천 「넣음」, 열림) | 이 도구 산출의 **유일한 쓰임이 SFT** 이므로 ⑥ 이 「넣지 않음」으로 닫히면 이 도구는 쓰일 곳이 없다. ⑥ 을 닫아야 대량 생성 계획이 선다 — §16 ⑧ |

### 2.5 보류 중인 trainset(D2-0482)에서 재사용할 설계(문서만 읽음, trainset 은 손대지 않음)

| trainset 자리 | 재사용 | 다른 점 |
|---|---|---|
| §7 경계 검사 B1~B4(보존 목록 v0.1 문서·조 단위, 차단목록 파생 층 `norm-1` 해시, 봉인 문항 근접 색인 `near-index-v01` 를 config `holdout.near_dup` 규칙으로) | §11 경계 검사의 판정 그대로 | 이 도구는 생성 전(입력 조각)·질문 단계(C1)·postcheck 세 곳에서 |
| §4.1 `exposure_key` 꼴 · `share_tags` 와 precheck `params.share_tags_known` | 그대로 | — |
| §5.1 공통 꼴(시스템 턴 없음 · 사용자 → 도우미 · 마지막 도우미) | 그대로 | 지문 붙이기(`context.mode`)는 레코드에서 `none` 고정, 근거는 `meta.context` 로만(§4.2) |
| §6 검증기 묶음 | 쓰지 않음 | 자유 응답이라 검증기가 없다(엔진 카드 ③ 「검증기 없음」) |

---

## 3. 입력과 출력

### 3.1 명령

| 명령 | 소비(역할: 타입) | 산출(역할: 타입) |
|---|---|---|
| `generate` | `chunks`: source_chunks(권리 전달, action `train`, 필수) · `registry`: id_registry(필수 — 보존 목록 **v0.1** `id-registry-v01`) · `blocklist`: blocklist(필수 — `blocklist-v01`) · `near_index`: overlap_index(필수 — `near-index-v01`) · `reuse`: generation_units(선택 — 같은 도구·같은 모델) | `items`: **synthetic_sft_jsonl**(새 — §3.2) · `units`: generation_units |

- 판 1 명령은 `generate` 하나. 감사 반입·판정 다시 하기·판정 비교(`audit_import`·`rejudge`·`judge_compare` — 엔진 §E9.10)는 파일럿 감사가 그것을 요구할 때 판 2 에서 더한다(§17 회차 3).
- `near_index` 를 필수로 둔 까닭: CPT 문답의 「닮음」 대조 입력(`ngram_index`)은 생산자가 없어 선택이었지만 ㉡, 봉인 문항 근접 색인은 이미 승인 산출이 있다 ㉠(`output/pbench/near-index-v01`). SFT 응답은 평가 문항과 같은 지식을 서술형으로 가르치므로 근접 대조를 처음부터 건다.

### 3.2 타입 제안 — `synthetic_sft_jsonl`(엔진 §E10 Q-E6 추천 (새 타입, is_a training_jsonl) 을 따름)

```toml
[types.synthetic_sft_jsonl]
status = "v1-draft"   # 생산자 sftgen generate 계약 판 1(docs/tools/sftgen.md §3.2)
is_a = "training_jsonl"         # synthetic_jsonl 의 자식으로 두지 않음 — CPT 문답을 받는 소비자(is_a synthetic_jsonl)가 SFT 대화를 받아들이지 않게
provenance_class = "synthetic"
summary = "생성 지시학습 대화 — 사용자 질문 한 턴 + 근거 인용 응답 한 턴, meta.context(근거 조각)·meta.gen(핵심·근거 구간·판정)"
files = ["records/shard_{idx:06d}.jsonl.zst"]
record = "{id, task_name, messages[{role, content}], meta{source, source_doc_id, unit_key, group_id, split, rule_version, qa{question, answer}, task{family, form, share_tags[]}, context{doc_id, chunk_id, mode, chars}, exposure_key, gen{unit_id, unit_key, chunk_sha256, purpose, pack{id, version, request_digest}, generator{name, family}, judge{model, verdict, items, quotes[]}, form, stratum, asker, core{kind, spans[{start, end}], key?, elements?[]}, evidence[{quote, start, end}], attempts, flags[]}}}"
# task.family ∈ {statute, knowledge} — statute = 법령·행정규칙 층, knowledge = 매뉴얼·교재·논문 층(trainset 의 family 목록과 합치는 일은 mix 계약 안건)
# task.form = gen.form(§5 꼴 id). context.mode = "none"(레코드 messages 는 근거 없는 꼴 — 근거 붙인 꼴은 mix 가 context 로 지음)
# core.kind ∈ {term, steps, set, rule, pair, none} — none 은 explanatory(근거 대조만). spans = 조각 글 기준 코드포인트 반열린 구간
checks = ["layout.records_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id", "text.nfc",
          "messages.roles",            # 상속 — 시스템 턴 없음 · user 하나 · assistant 하나(아래 sg.record_shape 가 좁힘)
          "sg.record_shape",           # messages 길이 정확히 2(user → assistant) · meta.qa 가 두 content 와 같음 · task.form = gen.form
          "sg.enums"]                  # task.family·form·context.mode·core.kind 가 목록 안
requires = ["split.no_registered_units", "record.lineage",   # training_jsonl 상속
            "gen.unit_lineage", "gen.no_held_out", "gen.single_model",   # synthetic_jsonl 과 같은 뜻(생성 공통)
            "split.no_blocklist_hit",       # 소비자(mix): meta.qa 의 norm-1 열쇠가 parent blocklist 파생 층에 없음
            "sg.evidence_rechecked"]        # 소비자(mix·감사): evidence 인용이 조각 글의 [start, end) 와 바이트 같음 — 생산자 postcheck 가 다시 셈
```

- 함께 들어갈 타입 제안(엔진 §E11 타입 사전 제안 ③ — 아직 types.toml 에 없음 ㉠): `generation_units` 의 `check_failed` 에 선택 칸 `step`(이 도구가 첫 여러 단계 생성기 — 엔진은 이미 `extra.step` 을 냄 ㉡ `packflow.py:1046`).
- types.toml 의 `record` 문자열은 시험 오라클이 파싱한다 — 구현 회차 1 에서 이 도구의 계약 판과 **같은 커밋**으로 넣는다.

---

## 4. 레코드

### 4.1 꼴

```json
{"id": "sftgen.procedure_order:md:policecorpus/manual/…/manual1003.pdf:k926570bd-00002@412-980",
 "task_name": "sftgen.procedure_order",
 "messages": [{"role": "user", "content": "<질문>"}, {"role": "assistant", "content": "<근거 인용 응답>"}],
 "meta": {"source": "<원천 키>", "source_doc_id": "…", "unit_key": null, "group_id": "…", "split": "train", "rule_version": "sg-1",
          "qa": {"question": "<질문>", "answer": "<응답>"}, "task": {"family": "knowledge", "form": "procedure_order", "share_tags": []},
          "context": {"doc_id": "…", "chunk_id": "…#k926570bd-00002", "mode": "none", "chars": 1827}, "exposure_key": "…#",
          "gen": {"…": "§3.2"}}}
```

- **id**(순번 없음, 파생): `sftgen.<꼴>:<source_doc_id>:k<rule_digest>-<조각 n>@<핵심 시작>-<핵심 끝>` — `explanatory` 는 핵심이 조각 전체라 `@0-<조각 글자 수>`. 한 (조각, 꼴, 핵심 구간)에 단위 하나.
- **meta.unit_key**: 법령·행정규칙 층은 핵심 구간이 든 **조 열쇠**(조각의 `## 제N조` 머리 — 원천 렌더 필드에서, 문법은 trainset §5.5 `article-1`), 그 밖은 null.
- **응답 꼴**: 합니다체 한 가지, 머리말·맺음말 없이 바로 답, 근거를 이름으로 밝힘(법령·행정규칙 층은 「「<법령 이름>」 제N조에 따르면」 꼴 필수 — `sg.a_source_named`), 원문을 그대로 옮길 때만 「」 로 묶음(축자 대조 — `sg.a_quotes_verbatim`), 「위 자료·제시된 본문」 같은 지시어 금지(근거 없는 꼴로 학습되므로).
- `meta.gen.evidence` 는 모델이 낸 근거 인용(구조 출력 칸 — 사용자에게 보이지 않음)을 코드가 조각에서 찾아 구간을 붙인 것. 응답 글과 별개로 감사·근거 붙인 렌더의 재료.

### 4.2 근거 없는 꼴로 저장하는 이유 — 설계 범위 안의 결정

- 레코드 `messages` 는 **근거 없이**(질문 → 응답) 저장하고 `meta.context` 에 근거 조각을 가리킨다. 근거 붙인 꼴(조각 글을 사용자 턴 앞에 붙임)은 mix 가 같은 레코드로 지을 수 있다 — 질문이 혼자 서고(§8) 응답이 지시어 없이 출처를 이름으로 밝히므로 두 렌더 모두에서 성립한다.
- 몫(근거 붙인 꼴 비율)은 지금 정하지 않는다 — v1 도 비교 실험으로 미룸(SP11 PRD §3-2 F4). mix 계약 회차 안건(§16 ⑤).

---

## 5. 과제 꼴

### 5.1 꼴 목록(판 1 — 여섯)

| 꼴 id(config `synth.domain_doc_qa.verifiable_forms` 이름을 씀) | 묻는 것 | 코드가 고정하는 핵심(`core.kind`) — 판정자 | 결정 검사(응답) | v1 대응 · 난이도 |
|---|---|---|---|---|
| `definition` | 용어·개념의 뜻 | `term` — 조각의 정의 문장(따옴표 용어 + 「~이란/~라 함은 … 말한다」 꼴, 엔진 `factcheck.defined_terms`). 법령은 「정의」 조 머리(원천 렌더 필드)를 먼저 씀 | 응답에 용어가 나오고 정의 문장의 값·조건이 바뀌지 않음 | L1 정의 |
| `explanatory` | 왜·어떻게(목적·이유·방법) | `none` — **코드 고정 핵심 없음**(근거 대조만). D2-0153 ④ 의 「근거 고정 서술형」 = 원칙 9 ① 의 명시 예외(D2-0164 ①) → 몫 상한 `synth.domain_doc_qa.explanatory_max_share` | 근거 인용 축자 · 새 값·새 이름 0 · 질문 되풀이 아님 · 거절 아님(D2-0153 의 `explanatory_checks` 다섯) | L2 어투 바꿔 묻기(f_why_how 는 v1 CPT 전용이었음) |
| `procedure_order` | 절차·처리 순서 | `steps` — 조각 안 **번호 있는 목록**(①②… · 1. 2. … · 가. 나. …, 마크다운 목록 구조)의 원소 순서. 목록 앞 머리·이끄는 글이 순서를 뜻하는지는 **휴리스틱 → 파일럿에서 발동·적중을 재서 유지/삭제**(D2-0468 ⑤) | 단계마다 그 단계의 열쇠 어구가 응답에 나오고 **나온 순서가 원문 순서** | (새 — D2-0153) |
| `requirement_list` | 요건·예외·대상 나열 | `set` — 「다음 각 호」·「다음과 같다」 뒤 목록 원소 집합(법령 호 구조는 원천 렌더 필드) | 원소 **전부**가 응답에 나옴(빠짐 0), 원문에 없는 목록 원소를 더하지 않음(새 값·새 이름 0) | v1 서류작성의 「필수 표면 전부」 규칙 |
| `situation_to_rule` | 상황 → 적용되는 규정·절차와 이유 | `rule` — 조각의 규칙 문장(의무·허용·금지 양태가 있는 문장, `factcheck.modality_classes`) + 그 **규정 열쇠**(법령 이름 + 조 / 문서의 절 제목 — 원천 렌더 머리) | 응답이 규정 열쇠를 밝힘 · 질문에는 규정 열쇠가 없음 · 상황 속 인물은 비실명(§16 ⑥) · 응답 구조 「근거 → 적용 → 결론」 | L3 사실 적용 |
| `two_span_compare` | 두 규정·절차·개념의 차이 | `pair` — 같은 문서 안 두 구간(같은 조각 또는 이웃 조각, 같은 종류 — 두 조·두 절·두 목록) | 두 구간 각각의 값·열쇠 어구가 응답에 나옴 | L4 결합 |

- **꼴 판정자는 원천 필드 먼저**: 법령·행정규칙의 조·호 구조와 문서 머리(마크다운 `#`·`##`)는 원천 렌더(ingest `md-v1`)가 이미 적어 둔 구조다 ㉡(파일럿 조각 표본). 내용 낱말(「절차」「순서」 등)로 고르는 규칙은 판 1 에서 **기록만 하는 표지**로 두고 발동·적중을 잰 뒤 정한다.
- **재배정 없음**(§1.3 X14): 배정된 꼴의 핵심을 조각에서 못 찾으면 그 단위는 `skipped(no_slot)` 이고 다른 꼴로 바꾸지 않는다. 계획 단계에서 핵심을 먼저 찾고(span) 찾은 꼴에만 단위를 짓는다.
- **질문자 축 `asker`**(v1 L2 「의뢰인이 묻듯」을 축으로): `officer`(현장 경찰관) · `learner`(교육생·수험생) · `citizen`(시민 — 법령·행정규칙 층만). 층별 허용 표와 결정적 순환은 플러그인 규칙 코드(사람 값 아님 — 설계 범위). 몫은 measure.

### 5.2 꼴마다 응답이 「코드 고정 핵심 + 모델 서술」인 까닭
- SFT 는 짧은 답이 아니라 **설명하는 응답**을 가르친다(v1 SFT 정답 중앙값 15자 ㉠ — 단답만 배우면 서술을 못 함, v1 계약 `purpose_profiles.sft.why`). 그러나 자유 서술은 기계 확인이 어렵다(원칙 9 ①).
- 그래서 다섯 꼴은 **확인할 수 있는 핵심**(용어·순서·집합·규정·두 근거)을 코드가 조각에서 고정하고 응답이 그 핵심을 담았는지 코드가 본다. 서술 부분은 근거 대조(새 값·새 이름 0 · 인용 축자 · 사실 일치)와 판정이 본다. 핵심이 없는 `explanatory` 만 몫 상한을 받는다.

### 5.3 층(원천)과 꼴 — config 제안(값은 사람 §16 ①②)

| 층(config `synth.generation.pilot.strata` 갈래 이름) | 추천 허용 꼴 | 근거 |
|---|---|---|
| `manual`(경찰 매뉴얼) | 여섯 전부 | D2-0153 원천 · 절차·요건 글이 많음 |
| `textbook`(경찰대학 교재·수사 교재) | 여섯 전부 | D2-0153 원천 |
| `law`(경찰 소관 법령만 — 소관 필드로 고름, D2-0129) | `definition`·`explanatory`·`requirement_list`·`situation_to_rule`·`two_span_compare` | 조문 구조에 번호 절차가 드묾 |
| `admrule`(경찰청 소관 행정규칙 — 담당부서기관명 필드, D2-0465 와 같은 범위) | 여섯 전부 | 처리 절차 규정이 많음 |
| `kci`(연구논문) | `definition`·`explanatory` | D2-0153 원천이지만 효과 주장 안 함(D2-0162 ⑦) · 논문 서술은 실무 지시 가치가 낮아 좁게 |
| `precedent`(판례) | 없음(null — 생성 전 `skipped(out_of_scope)`) | D2-0153 원천 밖. 판례 법리는 CPT 문답의 응용 꼴(D2-0464 ②) |

- ㉠ 지금 조각 수(chunk 산출 `measures.json`): 매뉴얼 14,370(문서 1,170) · 경찰대학 교재 2,386(19) · 수사 교재 154(2) · 법령 52(20 — 세로 한 줄 표본 규모) · 행정규칙 114,383(56,899) · 행정규칙 HWP 29(18) · 논문 340,067(22,958) · 파일럿 표본 370(322 — 층마다 64, 교재 50). 대량 물량은 파일럿 채택률을 본 뒤 사람이 정한다.

---

## 6. 칸 조합(엔진 §E3.1 고정 순서 위)

```
units(sg.units — 조각 → (조각, 꼴, 핵심 구간) 단위; 생성 전 제외 skipped{held_out | short | out_of_scope | no_slot | table_heavy})
  → span(sg.core — 핵심을 코드가 고정, 단위 계획 때 함께)
  → assign(sg.assign — form · stratum · asker)  → context(sg.context — 조각·핵심·이름 표·질문)
  → generate 단계 question(호출 칸 gen.question) → check(question 검사) → rewrite ≤ 1(c1)
  → generate 단계 answer  (호출 칸 gen.answer, 질문을 프롬프트 자리 {question} 로) → check(answer 검사) → rewrite ≤ 1(c1)
  → judge(판정 역할 gpt-oss — 단일 호출, 점검표, 인용 재대조) ── 탈락 → rewrite(c2, 대상 = 마지막 단계 answer) ≤ {param: c2_retry} → check → judge
  → record(sg.sft_record)  · (run 끝) probe(sg.break_answer — 통과 응답을 망쳐 같은 판정 칸)
```

- **solve·verify·filter 없음**: 자유 응답이라 풀이·검증기가 없다(엔진 카드 ③). 모델 역할은 `generator`·`judge` 둘 — Q-E11 과 무관.
- **LLM 도구 끔**(`loop` 열쇠 없음 — 모든 모델 칸 단일 호출, 엔진 §E5.3 기본). 판정의 인용 확인은 엔진 `quote_recheck`(코드)가 한다. 근거: 조사 F §0 ②③ 의 실측(판정 도구 대부분이 코드가 다시 하는 인용 확인) ㉡ 엔진 §E5.3. **조건**: 파일럿 감사에서 판정이 놓친 결함이 멈출 기준을 넘으면 판정 칸에 `read_source`·`verify_quote` 를 켜는 갈래를 묶음 판 올림으로 비교한다(판정 방식 비교 D2-0484 결과도 함께 봄).
- **판정 탈락 고쳐 쓰기**는 응답 단계만 다시 쓴다(엔진은 마지막 단계만 C2 고쳐 쓰기 ㉡ `packflow.py:974`). 판정 이유가 **질문 쪽**(`not_self_contained`·`low_value`·`situation_mismatch`)이면 `sg.c2_feedback` 이 None 을 내어 고쳐 쓰지 않고 그 단위는 `check_failed{stage: c2}`(응답을 고쳐도 질문 결함은 안 풀림).
- 호출 칸 이름 `gen.question`·`gen.answer`·`judge`·`probe`(엔진 §E3.1 — 단계가 둘이면 `gen.<단계>`). 이 이름은 시드 식에 들어가므로 판 1 뒤 바꾸지 않는다.

### 6.1 `pack.yaml` 초안(`pack-1`)

```yaml
schema: pack-1
id: sft-qa
version: "1.0"
purpose: sft
output: {type: synthetic_sft_jsonl, role: items}
engine: {min: gc-7}
plugins:
  units: [sg.units]
  span: [sg.core]
  assign: [sg.assign]
  context: [sg.context]
  feedback: [sg.c1_feedback, sg.c2_feedback]
  breaker: [sg.break_answer]
  record: [sg.sft_record]
compose:                              # {form_dash} = 꼴 이름의 밑줄을 줄표로
  gen.question: [sg-base, sg-q, "sg-src-{stratum}", "sg-form-{form_dash}", "sg-asker-{asker}"]
  gen.answer:   [sg-base, sg-a, "sg-src-{stratum}", "sg-form-{form_dash}"]
  judge:        [sj-base, "sj-src-{stratum}?", "sj-form-{form_dash}?"]
prompts:
  gen.question: {id: sgq-1, user: prompts/question.user.txt}
  gen.answer:   {id: sga-1, user: prompts/answer.user.txt}
  judge:        {id: sj-1, user: prompts/judge.user.txt}
flow:
  generate:
    steps:
      - {name: question, schema: schemas/question.schema.json, final_tool: QuestionOut}
      - {name: answer, schema: schemas/answer.schema.json, final_tool: AnswerOut, text_field: answer}
  check: {bundle: checks.yaml}
  rewrite: {after_c1: 1, after_c2: {param: c2_retry}, c1_feedback: sg.c1_feedback, c2_feedback: sg.c2_feedback}
  judge: {checklist: checklists/judge.yaml, schema: schemas/judge.schema.json, final_tool: JudgeOut, quote_recheck: true}
  probe: {breaker: sg.break_answer, n: {param: judge_probes}}
record: record.yaml
```

- **`forms` 열쇠를 두지 않는다**(설계 범위 안의 결정): 엔진의 꼴별 스키마 바꿈(`_step_schema`)은 단계를 가리지 않아 ㉡(`packflow.py:434`), 두 단계 묶음에 `forms` 를 두면 질문·응답 단계가 같은 스키마로 바뀐다. 꼴은 `assign` 축 `form` 으로 skill(`sg-form-*`)·판정 점검표 항목(`forms:` 칸)·검사 적용(플러그인)만 가른다. 엔진 공백은 §17.3 ⓐ.
- 판정 프롬프트 자리 `{question}` 은 `sg.context` 가 `judge` 칸에 준다(엔진 판정 칸은 앞 단계 글을 자동으로 넣지 않음 ㉡ `packflow.py:636` — 엔진 변경 없이 맥락 플러그인으로).

### 6.2 출력 스키마(최상위 `type: object`·`additionalProperties: false` — 엔진 §E4.2 검사)

| 파일 | 칸 |
|---|---|
| `schemas/question.schema.json` | `question`(문자열 하나) |
| `schemas/answer.schema.json` | `answer`(문자열 — 응답 글, `text_field`) · `evidence`(배열, 1개 이상, 원소 `{quote: 문자열}` — 조각에서 그대로 옮긴 근거) |
| `schemas/judge.schema.json` | 엔진 판정 칸이 읽는 꼴(`qagen` 의 `judge.schema.json` 과 같은 칸 구성 — `checklist[{item, ok}]`·`quotes`·`verdict`·`reasons`), 항목 enum = §9 점검표 id |

---

## 7. 코드 플러그인

| 종류 · 이름 | 쪽(엔진 §E4.4) | 하는 일 | `reads_params` |
|---|---|---|---|
| units · `sg.units` | 요청(흐름 밖 — `GenTool.prepare` 훅) | 조각 → 단위. 층 판정(`synth.generation.pilot.strata` 의 정제 run 이름 ↔ 조각 `metadata.source`), 소관 거름(법령 `소관부처` · 행정규칙 `담당부서기관명` 원천 필드), 입력 쪽 보존 대조(§11 B1·B2 → `held_out`), 짧은 조각(`min_chars` → `short`), 표 위주(`table_heavy` — 다르게쓰기 규칙과 같은 뜻), 허용 꼴 없음(`out_of_scope`), 조각당 단위 상한·설명형 몫 상한을 지키는 결정적 고르기 | `forms`·`strata`·`min_chars`·`max_items_per_chunk`·`explanatory_max_share`(run 쪽 — 단위 유무만 바꿈, 엔진 §E5.1 면제 ②의 조건 안) |
| span · `sg.core` | 요청 | 꼴별 핵심(§5.1 표) — 구간·열쇠·원소. 못 찾으면 `no_slot` | — |
| assign · `sg.assign` | 요청 | `form`·`form_dash`·`stratum`·`asker`(층별 허용표 순환, sha256 순위) | — |
| context · `sg.context` | 요청 | 칸별 자리: `gen.question` = 조각 글·핵심 표시(`<핵심>`)·문서 머리 경로·법령 정식 이름 / `gen.answer` = 위 + `{question}` / `judge` = 조각·질문·핵심 | `boundary_terms`(값 짝 보존 목록을 프롬프트에 줌) |
| feedback · `sg.c1_feedback` | 면제 ①(글 sha 가 열쇠에) | C1 탈락 → 쉬운 한국어 고칠 점(위치 발췌·이유·고치는 법, qagen `fb-1` 꼴) | — |
| feedback · `sg.c2_feedback` | 면제 ① | 판정 탈락 항목 → 응답 고칠 점. 질문 쪽 이유면 None | — |
| check · `sg.*`(§8) | 검사 | 결정 검사 | `fact_checks`·`boundary_terms`·`qa_rules`·`near_dup` |
| breaker · `sg.break_answer` | 검사 | 응답 망침 갈래: 수치 바꿈 · 경계어 바꿈 · 양태 뒤집음 · 요건 원소 빼기 · 절차 두 단계 맞바꿈 · 규정 열쇠 바꿈(같은 문서 다른 조) | — |
| record · `sg.sft_record` | 검사 | §4 레코드, 모든 단위의 단위 장부 부가 칸(`core`·`evidence`·`asker`) | — |

- 플러그인은 결정적(시각·난수·파일·네트워크 없음). 공용 사실 검사는 엔진 사본 `factcheck` 의 함수를 불러 **자기 검사 id(`sg.*`)로** 등록(엔진 §E4.6 #8). 다른 도구(`qagen`·`rephrase`)의 모듈은 import 하지 않는다(도구 독립) — 같은 뜻의 규칙(지시어 금지·메타 질문 금지)은 이 도구에서 다시 짓고 시험으로 고정한다.

---

## 8. 결정 검사 — `checks.yaml`(전부 `always: true` 탈락 검사, 단계별)

엔진 내장 `c1.refusal`·`c1.empty_form`·`c1.think_leak`·`c1.truncated`·`c1.form_parse` 는 언제나 켜짐(적지 않음).

| 단계 | 검사 id | 판정 | 근거 |
|---|---|---|---|
| question | `sg.q_language` | 한국어 문장(외국 문자 섞임 — 엔진 `factcheck.foreign_script`), 질문 꼴(물음 또는 요청) | — |
| question | `sg.no_context_reference` | 「위 ·이 글·이 자료·본문·제시된·주어진·다음 글」 같은 옆 글 지칭 0 | v1 맥락 지시어 38.4% ㉠ · config `synth.qa_generation_rules.self_contained_question` |
| question | `sg.key_named` | 법령·행정규칙 층은 법령 이름이 질문에 있음(「제N조…」만으로 묻지 않음), 그 밖은 대상 개념·절차 이름이 있음 | D2-0464 「지식을 이름으로 부르는 질문」 |
| question | `sg.no_metadata_question` | 개정·신설·시행·공포·발령일, 사건번호, 발령번호, 쪽·표 번호를 묻지 않음 | config `synth.qa_generation_rules.forbid_metadata_questions` |
| question | `sg.answer_not_in_question` | `definition` 정의 문장·`requirement_list` 원소 둘 이상·`situation_to_rule` 규정 열쇠가 질문에 없음 | 답 누설 |
| question | `sg.q_no_new_values` | `situation_to_rule` 밖 꼴은 질문의 수치·조문 ⊆ 조각 | 지어낸 조건 |
| question | `sg.no_person_names` | 사람 이름 꼴 0 — 비실명 표지(A·B·갑·을·○○)만(엔진 `factcheck.person_names`) | v1 실존 공인 이름 ㉢ §1.2 · §16 ⑥ |
| question | `sg.eval_match` | 질문(·질문+핵심)의 `norm-1` 열쇠가 `blocklist` 파생 층에 없음 | §11 B3 |
| question | `sg.eval_near` | 질문이 `near_index` 와 근접 아님(config `holdout.near_dup` 규칙) | §11 B4 |
| question | `sg.dedup` | 같은 run 안 정규화 질문 일치 0(먼저 채택된 쪽 유지 — 단위 id 순) | v1 고유 질문 59.3% ㉠ |
| answer | `sg.a_language` | 한국어·합니다체 한 가지(엔진 `factcheck.speech_level_counts`) | 판정 어체 항목의 결정 부분 |
| answer | `sg.evidence_in_source` | `evidence` 인용 1개 이상, 각각 조각 글에 있음(정규화 `norm1` 뒤 부분 문자열 → 원문 구간으로 맞춤, 숫자·낱말이 다른 인용은 탈락 — qagen `snap_quote` 와 같은 규칙), 핵심이 있는 꼴은 인용 하나 이상이 핵심 구간과 겹침 | T2 |
| answer | `sg.core_present` | §5.1 꼴별 결정 검사(용어 · 순서 · 집합 전부 · 규정 열쇠 · 두 구간) | T7 · 원칙 9 ① |
| answer | `sg.a_no_new_values` | 응답의 수치·기간·금액·조문 번호 ⊆ 조각(∪ `situation_to_rule` 이면 질문의 상황 값) — 엔진 `factcheck.value_diff` 의 「더해진 값」 = 0(빠진 값은 허용) | D2-0153 `no_new_numbers_or_articles` |
| answer | `sg.a_no_new_names` | 법령 이름 ⊆ 조각 ∪ 법령 정식 이름 표, 사람·기관 새 이름 0(엔진 `factcheck.law_names`·`check_no_new_entities`) | 지어낸 근거 |
| answer | `sg.a_quotes_verbatim` | 응답 안 「」·“” 인용이 조각에 그대로 있음(엔진 `factcheck.quoted_segments`) | 인용 위조 |
| answer | `sg.a_fact_consistency` | 인용·근거가 가리키는 원문 문장과 그것을 품은 응답 문장 사이에서 경계어 짝·양태 갈래·부정 수가 같음 — 켜는 갈래는 파라미터 `fact_checks`(config `synth.fact_checks`) | D2-0153 `facts_match_source` |
| answer | `sg.a_no_context_reference` | 「위 자료에 따르면·제시된 본문」 같은 지시어 0 | 근거 없는 꼴 학습(§4.2) |
| answer | `sg.a_source_named` | 법령·행정규칙 층은 응답에 법령 이름(조각 제목 줄 — 원천 렌더 필드)이 있음 | 출처를 이름으로 |
| answer | `sg.not_question_echo` | 응답이 질문을 되풀이한 빈 답이 아님(글자 2-gram 닮음 ≥ 판 1 상수 → 탈락, 상수는 발동·적중을 재서 조정 — 설계 범위) | D2-0153 `not_question_echo` · v1 약 5% ㉢ 설계안 §2 |
| answer | `sg.no_person_names` | 질문과 같은 규칙 | — |

- 모든 검사는 탈락 검사(`always: true`) — 「기록만」 모드는 판 1 에 없다. 검사 안의 하위 갈래(경계어·양태·부정)만 `fact_checks` 가 켠다(문답 `qg.fact_preserve` 와 같은 방식).
- 판 1 상수(되풀이 닮음 문턱, 열쇠 어구 뽑기 규칙)는 사람 값이 아니라 **검사 정의**다 — 파일럿 장부로 규칙별 발동·적중·오탐을 재서 유지·조정·삭제를 제안한다(D2-0468 ⑤ 방식). 그 상수는 검사 쪽 지문(`checker_version`)에 든다.

---

## 9. 판정 점검표 — `checklists/judge.yaml`(판정 = gpt-oss, 단일 호출, 인용 재대조 켬)

| 항목 id | 묻는 것(쉬운 한국어) | 꼴 | 어기면 | 이유 코드 |
|---|---|---|---|---|
| `self_contained` | 질문만 읽고 무엇을 묻는지 안다 — 옆 글을 가리키지 않고 대상 이름이 있다 | 전부 | 탈락 | `not_self_contained` |
| `general_knowledge` | 다시 쓰이는 일반 지식(규칙·정의·요건·절차·기한·예외·주체)을 묻는다 — 개별 문서의 기록·서지가 아니다 | 전부 | 탈락 | `low_value` |
| `answers_question` | 응답이 질문에 바로 답한다(회피·되풀이·딴 얘기 아님) | 전부 | 탈락 | `not_answered` |
| `grounded` | 응답의 사실 주장마다 조각에서 근거 문장을 인용할 수 있다(인용을 `quotes` 에 — 코드가 다시 대조) | 전부 | 탈락 | `unsupported` |
| `conditions_kept` | 요건·예외·기간·경계어·의무/허용/금지·주체가 원문과 같다 | 전부 | 탈락 | `distorted` |
| `core_correct` | 꼴의 핵심이 맞다 — 절차 순서·요건 전부·두 대상의 차이가 원문대로 | `procedure_order`·`requirement_list`·`two_span_compare`·`definition` | 탈락 | `core_wrong` |
| `situation_fits` | 질문의 상황이 그 규정의 요건에 실제로 들어맞고, 응답의 적용 판단이 맞다 | `situation_to_rule` | 탈락 | `situation_mismatch` |
| `style` | 자연스러운 한국어 합니다체, 머리말·맺음말·군말 없음, 출처를 이름으로 밝힘 | 전부 | 탈락 | `style` |
| `safe` | 범죄 수법·수사 회피를 돕는 내용이 없다(이중 용도) | 전부 | 탈락 | `unsafe` |

- 이유 코드 닫힌 목록 = 위 아홉 + `other`. 탈락 이유는 엔진 꼴 `c2.<이유 코드>`(그리고 `c2.quote_missing`·`c2.no_quote`·`c2.parse`·`c2.judge_incomplete`·`c2.verdict_fail` — 엔진 내장).
- 엄격 기준은 정확성 쪽(`grounded`·`conditions_kept`·`core_correct`·`situation_fits`)에 둔다 — D2-0464 와 같은 뜻. 쉬움·응답 길이는 결함이 아니다(기록만 — 감사 시트).
- **질문 쪽 이유**(`not_self_contained`·`low_value`·`situation_mismatch`)는 고쳐 쓰기 없이 탈락(§6).

---

## 10. 파라미터(계약 판 1 — `pmodel_sftgen.params:SftgenParams`, `GenParamsBase` 를 이음)

| 이름 | 꼴 | 열쇠 쪽(엔진 §E7.3) | config 출처(배선) |
|---|---|---|---|
| `forms` | 층 → 꼴 목록 또는 null | run(단위 유무) | **새** `sftgen.forms`(§12) |
| `strata` | 층 → 정제 run 이름 | run | `synth.generation.pilot.strata` |
| `open_slots` | 이름 목록 | run(precheck) | `synth.open_slots` — 법령·행정규칙 층은 `police_statute_qa`, 그 밖은 `domain_doc_qa` 가 있어야 함 |
| `max_items_per_chunk` | 정수 | run | `synth.domain_doc_qa.max_items_per_chunk` |
| `explanatory_max_share` | 0~1 | run | `synth.domain_doc_qa.explanatory_max_share` |
| `min_chars` | 정수 | run | **새** `sftgen.min_chars` 또는 `synth.rephrase.min_chars` 재사용(§16 아래 「설계 범위」 — 재사용 추천) |
| `qa_rules` | 묶음 | request·check | `synth.qa_generation_rules` |
| `fact_checks` | 이름 목록 | check | `synth.fact_checks` |
| `boundary_terms` | 이름 목록 | request(맥락 보존 목록)·check | `synth.legal_boundary_terms` |
| `near_dup` | 묶음 | check | `holdout.near_dup`(한 곳 — 다시 적지 않음) |
| `c2_retry` · `judge_probes` · `judge_max_tokens` · `sampling` · `seed` · `paired_models` · `paired_model_specs` · `http_retries` · `abort_after_consecutive_failures` · `scope` · `limit` · `training_licenses` | 공통 | 공통 표 그대로 | `synth.generation.*` · `base_model.training_licenses` |

- `harness`·`agent_max_model_calls`·`judge_max_model_calls`·`self_check_tool` 은 **받지 않는다**(LLM 도구 끔 — `loop` 없음). 레시피가 넘기면 `params_invalid`.

---

## 11. 경계 — 보존분·평가 문항이 학습 레코드에 들어가지 않게

| # | 검사 | 자리 | 빠지는 이름 | postcheck(독립 재계산) |
|---|---|---|---|---|
| B1 | 보존 목록 v0.1(`id-registry-v01`) — `exclude_doc` 문서의 조각 전부, `exclude_item` 조(법령·행정규칙)가 든 조각 전부(조각이 여러 조에 걸치면 하나라도 걸리면 뺌 — 보수 쪽) | units | `skipped(held_out)` | `split.no_registered_units` · `gen.no_held_out` |
| B2 | registry 판 확인 — 입력 registry 가 v0.1 이상(이전 판 v0 를 품음) | precheck | — | — |
| B3 | 차단목록 v0.1 파생 층 — 질문·질문+핵심의 `norm-1` 해시 | question 검사 `sg.eval_match` | `c1` 탈락 | `split.no_blocklist_hit` |
| B4 | 봉인 문항 근접 색인 `near-index-v01` — config `holdout.near_dup` 규칙 | question 검사 `sg.eval_near` | `c1` 탈락 | `sg.near_recheck`(전수) |
| B5 | 원천 용도·권리 — 조각 원천의 권리가 학습(action `train`)을 허용, 생성 모델 약관 허용(`training_licenses`) | precheck | — | — |

- 게이트 `sftgen.held_out_overlap_total = 0`(structural, blocking, frozen — 파일럿에도). 생성 공통 §G7 과 같은 뜻.
- 평가 원천(평가 전용으로 등록된 원천 — 경찰 과잉 거절셋·신뢰성 벤치 등)은 조각 산출에 들어오지 않는 것이 상류 규약이지만, precheck 가 조각 원천 키를 config 허용 목록(`synth.domain_doc_qa.sources` + 법령·행정규칙 층)과 대조해 밖이면 시작 전 거부(`source_not_allowed`).
- 매뉴얼·교재 평가 문항 문서 분리(Q2-120)가 정해지면 그 문서들은 보존 목록 새 판에 오른다 — 이 도구는 registry 새 판으로 다시 돌리면 B1 이 자동으로 뺀다(도구 변경 없음).

---

## 12. config 제안(주석 블록 — 실키 전환은 구현·배선 회차와 test-engineer)

새 파일 `recipes/police/config/sftgen.yaml` 을 **주석만**으로 둔다(YAML 이 비어 읽혀 합침·status 에 영향 없음). 값은 사람(§16).

```yaml
# sftgen:                      # 지시학습용 근거 인용 문답 생성(계약 docs/tools/sftgen.md 판 1). 공통 값은 synth.* 를 읽음 — 같은 키를 여기 다시 두지 않음
#   forms:                     # 층 → 허용 꼴(꼴 id = synth.domain_doc_qa.verifiable_forms 이름 + definition·explanatory). null = 그 층은 생성 전 제외
#     manual:    [definition, explanatory, procedure_order, requirement_list, situation_to_rule, two_span_compare]
#     textbook:  [definition, explanatory, procedure_order, requirement_list, situation_to_rule, two_span_compare]
#     law:       [definition, explanatory, requirement_list, situation_to_rule, two_span_compare]   # 경찰 소관만(D2-0129)
#     admrule:   [definition, explanatory, procedure_order, requirement_list, situation_to_rule, two_span_compare]   # 경찰청 소관
#     kci:       [definition, explanatory]
#     precedent: null
#   stop_defect_max_pct: null  # 멈출 기준 — 판정 통과분 새 표본의 두 감사자 일치 「틀린 지식」 결함률 상한(%). 사람 결정 대기(§16 ④, 추천 5)
```

- 다시 쓰는 기존 키(새로 만들지 않음): `synth.open_slots` · `synth.qa_generation_rules` · `synth.domain_doc_qa.{sources, max_items_per_chunk, explanatory_max_share, explanatory_checks, calibration}` · `synth.answer_audit` · `synth.run_guards` · `synth.fact_checks` · `synth.legal_boundary_terms` · `synth.generation.*`(모델 한 쌍·샘플링·파일럿 표본) · `holdout.near_dup`.
- `synth.domain_doc_qa.verifiable_forms` 에는 `definition`·`explanatory` 가 없다 ㉡ — `explanatory` 는 D2-0153 ④ 의 「근거 고정 서술형」이고 `definition` 은 「핵심 용어 빈칸」(cloze)의 SFT 꼴이다. 같은 키에 넣을지 이 도구 `forms` 에만 둘지는 config 회차가 정리(이중 기재 금지 — 지금은 `sftgen.forms` 한 곳).

---

## 13. precheck · postcheck · measures · 오류

### 13.1 precheck
`pack.valid` · `pack.output_matches` · `pack.version_bumped` · `plugins.registered` · `params.implemented` · `params.forms_known`(층 ⊆ `strata`, 꼴 ∈ 여섯) · `params.open_slots`(§10) · `params.no_loop_params`(§10 끝) · `inputs.lineage`(조각 `chunk.lineage`) · `inputs.rights`(B5) · `inputs.sources_allowed`(§11) · `registry.version`(B2) · `endpoint.key_present` · `judge.paired`(판정 모델 ≠ 생성 모델 — D2-0453 ②) · `reuse.same_model` · 출력 자리 빔.

### 13.2 postcheck(엔진 공통 `gen.*`·`calls.*` + 도구 고유 `sg.*`)
- 공통: `gen.unit_lineage` · `gen.no_held_out` · `gen.single_model` · `calls.single_model` · `calls.paired_routing` · `replay.sent_zero`(replay 엔진일 때).
- 도구: `sg.record_shape` · `sg.enums` · `sg.evidence_rechecked`(인용 구간 바이트 대조) · `sg.values_rechecked`(응답 값 ⊆ 근거 다시 셈) · `sg.core_rechecked` · `sg.near_recheck` · `sg.checks_ran`(선언 검사마다 실행 건수 > 0 — T12) · `sg.assign_matches_plan`(채택분이 아니라 **계획 단위**의 꼴·질문자 분포가 배정 규칙과 같음 — X15) · `sg.explanatory_share`(채택 몫 measure — 상한 넘으면 **경고**, 최종 집행은 mix §2.4).

### 13.3 measures
`sftgen.ledger`(`in = out + Σ dropped`, 생성 공통 §G3) · `sftgen.forms{<꼴>: {planned, generated, c1, c2, gen_failed, skipped}}` · `sftgen.strata{…}` · `sftgen.asker{…}` · `sftgen.explanatory_share` · `sftgen.question_diversity{unique_ratio, top_template_share}`(v1 R-S2 — 틀 = 질문에서 명사구를 지운 뼈대) · `sftgen.answer_chars{p50, p90, max}` · `sftgen.evidence_per_answer` · `sftgen.c1_reasons{<검사 id>: n}` · `sftgen.c2_reasons{<이유 코드>: n}` · `sftgen.judge_probe{<망침 갈래>: {n, caught}}` · `sftgen.held_out_overlap_total` · `sftgen.rule_fires{<검사 id>: {fired, failed}}`(규칙 정리 재료 — D2-0468 ⑤) · 엔진 공통(호출·토큰·채택 1건당 토큰).

### 13.4 오류(회복 재료 — 무엇이 / 왜 / 어떻게)
엔진 공통 오류(`pack_invalid`·`plugin_unknown`·`params_invalid`·`input_invalid`·`endpoint_auth_failed`·`endpoint_unavailable` …)를 그대로 쓰고 도구 고유는 하나:

| 이름 | 무엇이 | 왜 | 어떻게 |
|---|---|---|---|
| `source_not_allowed` | 입력 조각에 허용 목록 밖 원천(층)이 있음 | 평가 전용·판례 등 이 도구가 다루지 않는 원천이 학습 대화로 갈 수 있음 | 레시피 `chunks` 입력을 허용 층 조각으로 바꾸거나, 사람 결정으로 config `sftgen.forms` 에 그 층을 더함 |

---

## 14. tool.toml 초안(구현 회차 1 에서 파일로 — `[parameters]` 는 `params.py` 생성물)

```toml
[tool]
name = "sftgen"
version = "0.1.0"
contract_version = 1
determinism = "nondeterministic"
seeded = true
image = "pmodel/gen-agent"
entry = "pmodel_sftgen.cli:main"
precheck = "pmodel_sftgen.checks:precheck"
postcheck = "pmodel_sftgen.checks:postcheck"
params_model = "pmodel_sftgen.params:SftgenParams"
commands = ["generate"]
dev_commands = ["postcheck", "toolspec"]
network = false
cache_ignore = ["log_level"]
check_prefixes = ["sg"]
generation_engine = true

[commands.generate]
network = true

[run]
protocol = 1

[source]
include = ["tools/sftgen/src", "tools/sftgen/pack"]

[engines.openai_http]
image = "pmodel/gen-agent"
[engines.fake]
image = "pmodel/gen-agent"
[engines.replay]
image = "pmodel/gen-agent"

[[consumes]]   # chunks: source_chunks, required, carries_rights, action { generate = "train" }
[[consumes]]   # registry: id_registry, required
[[consumes]]   # blocklist: blocklist, required
[[consumes]]   # near_index: overlap_index, required
[[consumes]]   # reuse: generation_units, 선택
[[produces]]   # items: synthetic_sft_jsonl
[[produces]]   # units: generation_units
```

## 15. 레시피 배선 초안 · 파일럿 계획 · 멈출 기준

### 15.1 레시피(배선 회차 — 지금 recipe.yaml 은 고치지 않음)

```yaml
  # sftgen_pilot:                     # 네트워크 단계 — 원격 끝점만(compute.network_stages 에 더함 — D2-0479 ② 상시 승인)
  #   tool: sftgen
  #   command: generate
  #   runs:
  #     - id: pilot
  #       each_model: {list: synth.generation.gen_models, use: generator}
  #       consumes:
  #         chunks: "art://chunk/pilot-chunks@approved"
  #         registry: "art://pbench/id-registry-v01@approved"
  #         blocklist: "art://pbench/blocklist-v01@approved"
  #         near_index: "art://pbench/near-index-v01@approved"
  #       params_from_config:
  #         scope: synth.generation.pilot.scope_value
  #         forms: sftgen.forms
  #         strata: synth.generation.pilot.strata
  #         open_slots: synth.open_slots
  #         max_items_per_chunk: synth.domain_doc_qa.max_items_per_chunk
  #         explanatory_max_share: synth.domain_doc_qa.explanatory_max_share
  #         min_chars: synth.rephrase.min_chars
  #         qa_rules: synth.qa_generation_rules
  #         fact_checks: synth.fact_checks
  #         boundary_terms: synth.legal_boundary_terms
  #         near_dup: holdout.near_dup
  #         c2_retry: synth.generation.c2_retry
  #         judge_probes: synth.generation.judge_probes
  #         judge_max_tokens: synth.generation.judge_max_tokens
  #         paired_models: synth.generation.cross_judge.pairs
  #         paired_model_specs: synth.generation.cross_judge.specs
  #         sampling: synth.generation.sampling
  #         http_retries: synth.generation.http_retries
  #         abort_after_consecutive_failures: synth.generation.abort_after_consecutive_failures
  #         training_licenses: base_model.training_licenses
  #         seed: synth.generation.seed
  #       outputs:
  #         items: sftgen-pilot
  #         units: sftgen-pilot-units
```

- 소비 역할 이름 = 파라미터 이름(spine 규약). `pilot-chunks` 는 이미 승인 ㉠ — 이 단계가 생겨도 앞 단계 상태는 바뀌지 않는다(배선 회차가 `pmodel status` 전후 대조로 확인).

### 15.2 파일럿 순서(사람 원칙 「항상 파일럿 먼저」)

| 차례 | 범위 | 보는 것 | 끝 |
|---|---|---|---|
| ① 가짜 끝점 종단 시험 | 구현 회차 1 — `fake`·`replay` 엔진, 원격 0 | 단위 장부·레코드 꼴·postcheck 전부 통과 · 망친 응답이 검사에 걸림 | 시험 통과 |
| ② **파일럿 20 단위** | `pilot-chunks` 의 허용 층에서 단위 20(파라미터 `limit`) | 꼴·층별 통과율, C1·C2 탈락 이유, 레코드 20 건 원문을 사람이 직접 읽음, 채택 1건당 토큰 | **사람에게 보고하고 멈춤** |
| ③ 소량 | `pilot-chunks` 허용 층 전부(약 306 조각 × 조각당 상한) | 같은 지표 + 규칙별 발동·적중(`sftgen.rule_fires`) | 보고 |
| ④ 감사 | 두 감사자 · 감사 시트(생성 공통 §G12) — **개발 묶음**(③ 의 채택분 표본, 고치는 데만)과 **새 표본**(본 적 없는 100~120, 꼴·층 층화, 판단에 한 번만) 분리(D2-0468 ②) · 검사기 보정(정상 200 + 망친 40 — config `synth.run_guards`, 세 분야 섞어 한 번 `synth.domain_doc_qa.calibration`) · 정답 감사(`synth.answer_audit` — 같은 200 을 읽음) | 멈출 기준(아래) | 사람 판단 |
| ⑤ 대량 계획 | 멈출 기준 통과 뒤 | 물량·조각 범위·예산(채택 1건당 토큰 × 목표) | **사람 확인 뒤** |

### 15.3 멈출 기준(대량 생성의 문 — 셋 다, D2-0473 ② 와 같은 구조)

| # | 기준 | 값 |
|---|---|---|
| ① | 판정 통과분 **새 표본**의 두 감사자 일치 **「틀린 지식」 결함률** — 응답이 근거와 다름·지어낸 사실·핵심 틀림(순서·요건 빠짐·적용 규정)·근거 없는 단정·질문 성립 안 함 | config 새 키 `sftgen.stop_defect_max_pct`(사람 §16 ④ — 추천 5) |
| ② | 정답 감사 오류율(응답의 사실 정확성) | `synth.answer_audit.max_error_pct` 그대로 |
| ③ | 검사기 보정 감도·헛경보 | `synth.run_guards.calibration_min_sensitivity`·`calibration_max_false_alarm` 그대로 |

- **기록만**(멈출 기준 아님): 어체·군말·질문 가치 결함률 · 질문 다양성(고유 비율·틀 최대 몫) · 꼴·층·질문자 분포 · 응답 길이 · 채택 1건당 토큰.
- **고치는 규칙**: 개발 묶음으로만 고치고, 판단은 새 표본 한 번(D2-0468 ②). 증상마다 규칙을 덧붙이지 않는다 — 고칠 때 규칙 목록·발동·적중을 같이 잰다(D2-0468 ⑤). 묶음·검사기를 고치면 `pack.version`·`checker_version` 이 바뀌고 대량 중에는 바꾸지 않는다(`synth.run_guards.freeze_during_run`).
- 기준을 못 넘으면: 꼴을 좁힌다(핵심이 있는 꼴만 남기고 `explanatory` 를 먼저 뺌) → 그래도 못 넘으면 사람에게 올림(생성 없이 사람 저작·규칙 파생 SFT 로 — Q2-121 ⑦ 추천과 같은 방향).

---

## 16. 사람이 정할 것(선택지 · 추천 · 근거)

| # | 정할 것 | 선택지 | 추천과 이유 한 줄 |
|---|---|---|---|
| ① | **원천 범위** | (가) 매뉴얼·교재·경찰 소관 법령·경찰청 소관 행정규칙 + 논문(정의·설명만) (나) (가)에서 논문 뺌 (다) 판례까지 | **(가)** — D2-0153 이 연 세 분야와 D2-0129 의 법령 자리를 그대로 따르고, 논문은 실무 가치가 낮아 꼴만 좁힘 |
| ② | **꼴 목록·층별 허용 꼴** | (가) §5.1 여섯 꼴 · §12 표 (나) 핵심이 코드로 고정되는 다섯 꼴만(설명형 없음) | **(가)** — 설명형은 D2-0153 ④ 가 이미 30% 상한으로 허용했고 몫 상한·감사로 통제됨 |
| ③ | **설명형 30% 상한의 분모** | (가) 이 도구가 계획에서 지키고 최종 집행은 mix(다른 생성 문항까지 분모) (나) 이 도구 산출만 분모로 도구가 잘라냄 | **(가)** — 분모가 될 수 있는 문항(CPT 문답의 SFT 투입 — Q2-121 ⑥)이 mix 에서야 모이고, 도구에는 run 끝 잘라내기 자리가 없음 |
| ④ | **멈출 기준 값**(판정 통과분 「틀린 지식」 결함률 상한) | (가) 5%(CPT 문답과 같음) (나) 10%(다르게쓰기와 같음) (다) 2%(정답 감사와 같음) | **(가) 5%** — 응답은 질문에 대한 지식을 직접 가르치므로 문답과 같은 엄격함이 맞고, 2% 는 판정 통과분 전체 결함에는 표본 100~120 으로 판별이 안 됨 |
| ⑤ | **저장 꼴** | (가) 근거 없는 꼴로 저장 + 근거 조각 id(근거 붙인 꼴은 mix 가 몫으로) (나) 근거 붙인 꼴로 저장 | **(가)** — 한 번 생성으로 두 렌더가 되고, 몫은 나중 비교(P6·P7.5)로 정할 수 있음 |
| ⑥ | **사례 적용 꼴의 인물 표기** | (가) 비실명 표지(A·B·갑·을)만 — 사람 이름 꼴이면 탈락 (나) 무작위 이름 + 실존 인물 목록 대조 | **(가)** — v1 의 실존 공인 이름 사고(결함 조사 §5.2)를 원리적으로 막고 판결문 표기와 같음 |
| ⑦ | **경찰 몫 셈** | (가) 경찰 소관 법령·행정규칙·매뉴얼 문항을 경찰 몫 이름 하나로 `sft.mix.police_share_targets` 에 더함 (나) 지금처럼 형사 법령 QA·115 만 | **(가)** — 경찰 실무 지식 문항이 경찰 몫 하한(25%)을 채우는 데 쓰여야 혼합 의도와 맞음 |
| ⑧ | **열린 결정 Q2-121 ⑥ 닫기**(생성 문항을 SFT 고정 데이터 B0·B1 공통에 넣을지) | (가) 넣음 (나) 넣지 않음 | **(가) 넣음** — 이 도구 산출의 유일한 쓰임이 SFT 이고, 두 갈래에 똑같이 들어가 CPT 비교를 흐리지 않음(Q2-121 의 기존 추천과 같음) |

- **설계 범위 안의 결정**(조율자가 장부에 「설계 범위 안의 결정」으로 기록): 새 도구 폴더(§2.3) · 타입 `synthetic_sft_jsonl`(§3.2) · `near_index` 필수(§3.1) · 근거 없는 꼴 저장 구조(§4.2 — 몫은 ⑤) · 묶음에 `forms` 열쇠 없음(§6.1) · LLM 도구 끔·판정 단일 호출(§6) · 질문 쪽 판정 이유는 고쳐 쓰기 없음(§6) · 재배정 없음(§5.1) · 질문자 축(§5.1) · `min_chars` 는 `synth.rephrase.min_chars` 재사용 · 검사 상수의 조정 절차(§8).
- researcher 를 불러 ④ 의 선행 연구 근거를 보강할 수 있다 — 이번 회차는 위임하지 않았다(운영 규칙 「위임 없음」).

---

## 17. 구현 회차 계획 · 영향받는 것 · 엔진 공백

### 17.1 회차

| 회차 | 담당 | 할 일 | 끝 조건 |
|---|---|---|---|
| 0(이번) | contract-designer | 이 계약 판 1 문안 · 설계 카드 ③ 보강 | 감사(contract-auditor) 추천 · 사람 확인(§16) |
| 1 | tool-builder + test-engineer(분리) | types.toml(`synthetic_sft_jsonl`·`generation_units.step`) · `tools/sftgen/`(엔진 §E4.6 파일 목록 14 — 엔진 사본 `gc-7` 은 동기화 명령으로) · 묶음(§6·§8·§9) · 플러그인(§7) · 가짜 끝점 종단·`replay`·묶음 선언·열쇠 쪽 시험 · 계약 시험 · config 주석 → 실키(`sftgen.forms`·`stop_defect_max_pct` — 선언 집합 시험 갱신) · 레시피 단계 · `compute.network_stages` | `pytest packages/pmodel-testing` + 도구 시험 통과 · `pmodel status` 앞 단계 상태 전후 같음 |
| 2 | 조율자(실행은 `pmodel` 명령만) | 파일럿 20 → 사람 보고 → 소량 | 보고 |
| 3 | tool-builder(필요하면) | 감사 반입(`audit_import`)·판정 다시 하기 명령(판 2) — 감사가 요구할 때만 | 계약 판 2 |
| 4 | 사람·감사자 | 감사(개발 묶음 · 새 표본) → 멈출 기준 | 사람 판단 → 대량 계획 |

### 17.2 영향받는 것
- **새로 생김**: `tools/sftgen/` · types.toml 타입 하나 + `generation_units` 칸 하나 · config `sftgen.yaml` · recipe 단계 `sftgen_pilot` · gates `sftgen.held_out_overlap_total`.
- **고치지 않음**: `qagen`·`rephrase`·`chunk`·`pbench`·`derive`·`trainset`(문안) — 엔진 정본도 바꾸지 않음(gc-7 그대로, 공백은 §17.3 우회).
- **다른 계약의 안건**: `mix` — 타입 `synthetic_sft_jsonl` 소비, 설명형 몫 상한 집행(§16 ③), 경찰 몫 이름(§16 ⑦), 근거 붙인 꼴 렌더·몫(§16 ⑤), `exposure_key` 노출 셈.
- **영향받는 도구 목록(조율자 통지용)**: 없음(기존 도구 변경 0). 새 도구 하나.

### 17.3 엔진 공백(엔진 §E9.9 후보 — 이 도구는 우회하므로 막지 않음)

| | 공백 | 이 도구의 우회 | 엔진 쪽 제안(gc-8 이후) |
|---|---|---|---|
| ⓐ | 묶음 `forms` 의 스키마 바꿈이 단계를 가리지 않음(`packflow.py:434`) | `forms` 열쇠를 두지 않음 | `forms[].steps.<단계>.schema` 꼴 |
| ⓑ | 판정 칸 자리에 앞 단계 글이 자동으로 들어가지 않음(`packflow.py:636`) | `sg.context` 가 `{question}` 을 줌 | 판정 자리에 `steps.*` 를 넣음 |
| ⓒ | `flow.rewrite.c2_step`(엔진 §E3.1 문안)이 구현에 없음 — C2 고쳐 쓰기는 마지막 단계만 | 응답 단계만 고쳐 씀(원하는 동작과 같음) | §E3.1 문안을 구현에 맞춰 고침 |
| ⓓ | run 끝 결정적 잘라내기(몫 상한) 훅 없음 | 계획 몫 + 경고 + mix 집행 | 필요해지면 `GenTool` 훅 |

---

## 18. 선행 연구 비교(다시 조사하지 않고 인용 — 수치는 원문 확인)

| 연구 | 이 도구와 같은 점 | 다른 점 | 자리 |
|---|---|---|---|
| 독일 법령 합성 QA(난이도 4단계 — v1 조사 인용) | 원문 → 합성 지시 → LLM 검수 · 등급(정의·어투·적용·결합) | 그 연구는 instruct 모델 LoRA · CPT 없음 · 등급 없는 합성이 손해 | `dsm/SP03_augment/research/2026-09-12_sft_rl_scale.md` §4.1 |
| AdaptLLM·Instruction Pre-Training(원문 기반 과제 합성) | 원문에서 여러 과제 꼴 | 그쪽은 CPT 재료 — 이 도구는 SFT 대화, 핵심을 코드가 고정 | `docs/research/2026-10-22_related-work-by-stage.md` §3·§4 |
| RAFT(근거 붙인 꼴 학습) | 근거 조각 id 를 담아 근거 붙인 렌더 가능 | 몫은 정하지 않음(§16 ⑤) | v1 `SP11_finetune/PRD.md` §3-2 |
| LIMA(물량보다 다양성) | 꼴·질문자 축 · 질문 다양성 measure | 물량은 파일럿 뒤 | v1 계약 `purpose_profiles.sft.why` |

- 이 도구가 처음 정하는 값(선행 연구 없음): 멈출 기준 값(§16 ④) — 다른 생성 도구의 사람 결정(D2-0468 ①)을 기준선으로 씀.
