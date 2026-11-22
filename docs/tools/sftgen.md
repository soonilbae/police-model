# sftgen — 지시학습(SFT)용 근거 인용 문답 생성(질문 → 근거 인용 응답 → 판정) — 계약 판 1.1 · 구현 회차 1(generate)

> **추가 생성(2026-11-22, D2-0628 ② · D2-0629)**: 새 단계 `sftgen_extra_pilot_<원천>`·`sftgen_extra_<원천>`(같은 조각 자리 상한 넓히기 + 기출 법령) — 도구·계약 판 그대로, 레시피·config 만. 섞기 입력 교체 규칙 포함 — 상세 **§26**.
>
> **대량 시범 감사 고침 — 묶음 1.2(2026-11-19, D2-0539)**: 꼴 맞춤·잘린 조각 자리 거름(`form_rules.yaml`), 1차 검사 넷·단서 갈래 넓힘, 판정 점검표 판 3(13 항목), 생성 skill 문체 — 상세 **§25**(§5.1·§8·§9 와 다르면 §25 가 앞섬).
>
> **보존 대조 조항 단위(2026-11-15, D2-0494 — 엔진 gc-10)**: §11 B1·L5·measure 를 바꿈 — 상세 §23.
>
> **구현 회차 1(2026-11-15)**: `generate` 를 지었다 — `tools/sftgen/`·엔진 gc-9·types.toml·config `config/sftgen.yaml`·레시피 `sftgen_first_look`. 재감사 GE128~GE143 의 처리와 구현이 정한 것은 **§21**(이 판의 다른 절과 다르면 §21 이 앞섬). `sheet` 는 판 1.2 로 미룸(GE128).
>
> **상태(2026-11-15)**: 계약 **판 1.1 문안** — 판 1(커밋 `8619a5a`)에 감사 [`docs/reviews/2026-11-15_sftgen-contract-audit.md`](../reviews/2026-11-15_sftgen-contract-audit.md)(GE98~GE127)와 사람 결정 **D2-0486**·**D2-0487** 을 반영했다. 판 1 에서 바뀐 곳은 문장 끝에 〔GE번호〕로 적고, 처리표는 §19, 미룬 권고는 §19.2. 코드·`tools/sftgen/`·`tool.toml`·types.toml·config·레시피는 **아직 없음** — 이 문서의 표·초안을 구현 회차가 옮긴다(§17). config·타입·레시피는 **제안**(§12·§3.2·§14·§15)이다.
>
> **판 1.1 에서 크게 바뀐 것**: ① **엔진 변경이 하나 생겼다**(판 1 의 「엔진 변경 0」은 틀림 — 망침 칸·판정 다시 하기에서 판정 프롬프트의 질문 자리가 비어 실행이 깨짐, §6.3) 〔GE98〕 ② 판정은 문답 생성기의 지금 방식(근거 읽기·인용 확인 도구를 부르며 판정)으로 바뀜 〔GE100〕 ③ 사례 속 인물 검사 삭제·경찰 몫 이름·멈출 기준 키를 사람 결정대로 〔GE102·GE103〕 ④ 감사 시트 명령 `sheet` 를 더함 〔GE114〕.
>
> **근거**: 사람 지시 **D2-0485**(v1 SFT 생성 분석 → 우리 구조로 구현, port-from-v1 먼저) · **D2-0487**(이 도구 안건 확정 ①~⑧ — 원천·꼴·설명형 상한·멈출 기준·저장 꼴·사례 속 인물·경찰 몫·Q2-121 ⑥ 닫힘) · **D2-0486** ②(문답 판정은 지금 방식 유지 — 한 번 호출 기각) · **D2-0478**(생성 Qwen `qwen3-5-122b-a10b` · 판정 `gpt-oss-120b` 고정) · **D2-0153**(매뉴얼·교재·논문 문항 생성을 엶 — 지시학습·강화학습, 꼴 다양, 근거 고정 서술형 상한) · D2-0129 ①(평가 문항은 모델이 만들지 않음 — ② 의 이 도구 적용은 §5.3 끝 대체 표시) · **D2-0090·D2-0092**(설계 원칙 9 — 검증 가능한 조건 아래에서 생성) · **D2-0035**(다턴·도구 사용은 평가 전용 격리 트랙) · D2-0468·D2-0473 ②(멈출 기준·표본 분리 · 대량 생성의 문 둘) · D2-0464(문답 기준: 엄격은 정확성에만) · D2-0475(봉인 단계 도구 불변) · D2-0482(trainset 보류 — 손대지 않음) · D2-0050(증류 off) · D2-0067·D2-0116 ⑩(SFT 혼합 비율 — 경찰 몫 하한은 D2-0487 ⑦ 이 D2-0119 ① 을 대체).
> **공통 규약**: 설계 정본 [`docs/design/generation-engine.md`](../design/generation-engine.md)(판 4.3 — 「엔진 §E…」) · [`docs/design/generation-common.md`](../design/generation-common.md)(「생성 공통 §G…」). 이 문서는 그 둘이 정한 것을 **되풀이하지 않고** SFT 생성기 몫만 적는다.
> **이름**: 도구 `sftgen` · 묶음 `sft-qa`(엔진 §E8 카드 ③ 이름 그대로) · 도구 검사·플러그인 앞머리 `sg.` · 공용 타입 검사 앞머리 `sftrec.` 〔GE121〕 · skill 앞머리 생성 `sg-`·판정 `sj-`.
> **표기**: ㉠ 이 회차에 내가 잰 값(파일·산출 직접 집계, 스크립트 `python3 -I`, 작업 디렉터리는 산출물 밖) · ㉡ 원문(코드·manifest·config·장부)에서 읽은 값 · ㉢ 남의 보고 — 경로만 적고 수치는 옮기지 않는다. 설정 **값**은 config 키를 가리키고 이 문서에 복제하지 않는다 〔GE127〕.

---

## 1. v1 이식 — port-from-v1(D2-0054 · D2-0485)

### 1.1 v1 의 「가장 최신 SFT 생성」은 어디인가 ㉠

| 자리 | 마지막 | 판단 |
|---|---|---|
| `/DATA/dsm/repo`(지시에 적힌 경로) | git 마지막 커밋 2026-09-08, 작업 트리 깨끗 · `s03_augment/run.py` 1,089줄 | **낡은 사본** — 산출은 그 뒤로도 계속 나왔다 |
| `/DATA/police-model/dsm`(이 저장소 안 v1 사본, 읽기 전용) | git 마지막 커밋 **2026-10-14**(`3b9498a`) · `s03_augment` 마지막 커밋 **2026-10-11**(`7046272` D-0664·D-0665) · `run.py` 6,893줄 | **이 기계에서 가장 최신** — 분석은 이 사본으로 했다 |
| 산출 `/DATA/artifacts/s03_augment/` | manifest 235개, 마지막 2026-10-12. **SFT 마지막 실행: `sft_skeleton_qa` 2026-10-11T19:42 · `sft_response` 2026-10-11T23:21**(코드 지문 `62b58a8ba2ae2036`) | 산출 폴더 `/DATA/artifacts/data/material/{synthetic_instruction, sft_skeleton_qa, sft_response}` 가 그 실행본 |
| `/DATA/dsm/artifacts/s03_augment/` | 마지막 2026-09-08 | 옛 사본 |
| `s11_finetune`(SFT 학습) | `/DATA/artifacts` 에 s11 산출 0 | **v1 은 SFT 학습을 한 번도 돌리지 않았다** — 생성 데이터만 있고 학습 효과 실측 없음 |

- **더 최신 판이 있을 가능성**: 있다. v1 은 2026-11-11 사람 확인 기준 **아직 진행 중**(다른 장비)이고, 2026-09-08 커밋이 「프록시 경유 새 서버로 이전 계획」이다. 이 기계의 마지막 산출이 2026-10-12 이므로 그 뒤 판(코드·산출)은 이 기계에 없다. 이 문서의 v1 수치는 **2026-10-12 산출 파일 기준**이다.
- 산출의 코드 지문(`62b58a8b…`)이 `dsm/` 의 어느 커밋인지는 대조하지 않았다(v1 코드 지문 계산은 v1 실행이 필요해 금지 범위).
- **수치의 정본은 산출 파일 직접 집계**다 — manifest 의 셈은 다른 실행·다른 시점일 수 있어 옮기지 않는다 〔GE112〕.

### 1.2 v1 이 SFT 데이터를 만든 길(셋 + 조립 하나)

| v1 단위 | 입력 원천 | 질문 | 응답(정답) | 검증 | 품질 실측(2026-10-11 산출 파일) |
|---|---|---|---|---|---|
| `synthetic_instruction`(청크 기반 SFT 시드, `run.py:6860` → `_unit_qa_sharded(purpose="sft")`) | 정제 청크 — 판례·법령·논문·매뉴얼·교재 | Qwen3.8-27B 가 형식 프롬프트(`prompts/f_*.yaml`) + 난이도 블록으로 질문 생성 | 꼴마다 「정답 주인」이 다름: **solver**(규칙이 계산 — 날짜 계산·슬롯 추출·법조 적용), **model_span_verified**(모델이 답 + 근거 구절, 코드가 축자 대조), **by_construction**(기권) | 결정 검사(`qaval.py` — 스키마·언어·근거 구절 축자·정답 ⊂ 근거·값 바꿈), 근접 중복. **모델 검사는 실행 안 함**(채택분 전부에 `model_check_not_executed`) | ㉠ 155,638행 · 채택 148,651(95.5%) · 탈락 6,987(검증 실패 6,309·근접 중복 655). 채널: 판례 131,854(84.7%). 꼴: 법조적용 31,750·날짜계산 27,024·사실검색 19,388·사지선다 18,277·슬롯추출 17,771·답 없음 17,543·답 가능 확인 16,898 — **목표 14꼴 중 7꼴만 산출**, 120,313행이 다른 꼴로 재배정(`rerouted_from`, 예: 추론 사슬 요청 → 법조적용 8,021). 난이도: 값이 있는 155,617행 **전부 L1**(설계는 L1~L4 0.2·0.3·0.35·0.15). 질문 고유 비율: `parsed` 의 `question` 또는 `instruction` 칸이 있는 137,046행 중 고유 81,324(59.3%), 1위 「위 사실관계에 적용될 죄명과 근거 조문을 쓰시오.」 31,364회. **맥락 지시어**(「위 ·이 사건·이 문서·본문·자료에·제시된·주어진」 중 하나)는 셈 방식에 따라 `question` 칸만 119,275행의 33.5% ~ `question` 또는 `instruction` 칸 137,046행의 42.2% 〔GE112 — 판 1 의 38.4% 는 재현되지 않아 지움〕. 정답 길이 중앙값 15자(90% 51자). 「답 없음」 17,543건은 **질문 칸이 없음**(기권 문장만) |
| `sft_skeleton_qa`(사건기록 골격 문항, `_unit_casesynth_qa(want_purpose="sft")`) | 합성 사건기록(`casesynth` — 규칙 골격 + 모델 렌더) | 질문 틀 + Qwen3.8-27B | 규칙(solver)이 계산, 서술 셋은 정답키 자리만 | 규칙 대조 | ㉠ 832,212행 · 채택 824,862, 난이도 칸 전부 비어 있음. ㉢ 결함 실측(고유 질문 비율·평가 질문과 글자 일치·실존 공인 이름과 같은 가공 인명·피해자 없는 죄의 피해금액)은 [`docs/research/2026-10-30_v1-datagen-defects.md`](../research/2026-10-30_v1-datagen-defects.md) §5.2 를 직접 확인 |
| `sft_response`(응답 작성, `_s03lib/responder.py`, D-0592) | 위 골격의 세 유형(되묻기·요약분류·서류작성) | 골격 질문 그대로 | **gemma-4-31B-it 가 모범답안 작성**(질문은 Qwen 이 썼으므로 계열을 가름) | 규칙: 되묻기 = 물음표·빠진 항목 이름·숨긴 값 안 씀 / 요약분류 = 라벨 일치·길이 / 서류작성 = 필수 표면 전부. 루브릭 축은 기록만 | ㉠ 본 실행 파일 `main_*.jsonl` 252,796행 · **채택 244,066(96.5%)** · 탈락 8,730(문서 짧음 8,452·라벨 불일치 234·숨긴 값 지어냄 13·문서 표지 복사 13·질문 아님 11·그 밖 7) · 채택분 응답 길이 중앙값 되묻기 56·요약분류 176·**서류작성 257자** 〔GE112 — 판 1 의 「채택 235,305(93.1%)」·「서류작성 192자」는 파일과 다른 셈이라 정정〕. 표본에서 「피고소인을 특수(제319조 각 죄명)로 고소합니다」처럼 **분류 라벨을 문장에 그대로 끼운 채택분**이 보임 ㉠ |
| `s11_finetune` 조립(`_render`·`_select`·`_quota_pick`) | 위 셋 + 외부 지시 풀 | `parsed.question` 만 지시로 | `response` → `answer` → `solver_answer` 순으로 응답 | 품질 대용치 `_quality`(검사 칸 수) 상위 + 형식 쿼터(D-0608) | 실행 0회. **지시에 청크(맥락)를 붙이지 않음** — 「위 사실관계…」 질문이 맥락 없이 학습에 들어가는 구조 ㉡(`s11 run.py:107`) |

- 응답 작성이 따로 생긴 이유(사고): 골격 세 유형의 응답 칸에 **채점용 정답키**가 들어 있었고 s11 이 그것을 응답으로 썼다 — 응답 칸이 「차 있어서」 빈 칸 검사를 통과했다(전수 261,884건 · 채택분의 31.1% ㉡ `responder.py` 머리 글).
- 난이도 등급(L1~L4)을 넣은 이유: v1 조사가 인용한 독일 법령 합성 QA 연구 — 등급 없이 만든 합성 지시가 8B 모델을 베이스보다 나쁘게 만들었다는 보고(수치는 `dsm/SP03_augment/research/2026-09-12_sft_rl_scale.md` §4.1 을 직접 확인 ㉢). v1 은 등급을 계약에 넣었지만 **산출은 전부 L1** 이었다(원인 미확정 — `_pick_difficulty` 코드는 고르게 나눠 보임, 실행 당시 계약 값이 달랐을 수 있음).
- 근거 붙인 꼴/근거 없는 꼴 분기: v1 SP11 PRD §3-2 가 「본문 지칭 질문은 본문을 앞에 붙이고, 아니면 그대로」 규칙과 비율 비교 실험(F4)을 적었으나 구현 전 멈춤 ㉡.
- CaseQA(`s05_caseqa`): 합성 사건기록에서 뽑는 **평가** 문항이라 이 도구와 무관(맥락 있음/없음 두 조건 풀이 생각만 §4.2 렌더 몫에 참고) ㉡.

### 1.3 가져올 것 / 버릴 것 / 이유

**가져올 것 12**

| # | v1 의 것 | 우리 자리 | 이유 |
|---|---|---|---|
| T1 | 꼴마다 「정답 주인」 표지(`answer_owner`: solver · model_span_verified · model_span_grounded · by_construction) | 레코드 `meta.gen.core.kind` — 꼴마다 **코드가 고정하는 핵심**이 무엇인지(§5) | 원칙 9 ① — 무엇을 기계가 확인하는지 꼴마다 밝힌다 |
| T2 | 근거 구절 축자 확인(`evidence ⊂ source`)과 f_why_how 의 「거는 자리를 옮긴다」(답이 문장이면 답의 내용이 근거에 있는지로) | `sg.evidence_in_source`·`sg.a_no_new_values`·`sg.a_no_new_names`(§8) | 자유 응답의 사실성을 문자열로 확인하는 가장 싼 길 — 우리 공용 사실 검사(엔진 `factcheck`)로 |
| T3 | 꼴별 재료 전제(`_router.yaml#preconditions`) — 재료가 없으면 만들지 않음 | `sg.core`(span 플러그인)가 핵심을 못 찾으면 그 (조각, 꼴)에 자리를 짓지 않음(조각 전체가 없으면 `skipped(no_slot)`) | 지어낸 핵심으로 채우지 않음 |
| T4 | 결정적 배정(sha256 순위로 꼴·난이도) | `sg.assign` — 엔진 열쇠 규약(생성 공통 §G4) 안 | 재현 ②단계 |
| T5 | 난이도 4단계(정의 → 어투 바꿔 묻기 → 사실 적용 → 결합) | 꼴 `definition`·`situation_to_rule`·`two_span_compare` + 질문자 축 `asker`(§5) | 꼴로 난이도를 통제(프롬프트 수를 곱하지 않음) |
| T6 | 응답 작성자와 검수자 계열 분리(gemma 작성 · Qwen 검수) | 생성 Qwen · 판정 gpt-oss(D2-0478 — 이미 정해짐) | 자기 판정 위험 |
| T7 | 응답 규칙 검사(필수 표면 전부·라벨 일치·물음표) | 꼴 핵심 검사 `sg.core_present`(요건 전부·절차 순서·적용 규정 이름·두 곳 모두) | 기계로 확인되는 핵심은 코드가 본다 |
| T8 | 「정답키를 응답으로 쓴」 사고 | 레코드 플러그인이 `messages` 를 **완결 문장 응답**으로 직접 짓고, 하류가 다시 펴지 않음(§4) | 응답 칸 자체가 계약 |
| T9 | 형식별 쿼터(D-0608 — 품질 대용치가 원천 순서로 갈랐던 사고) | 꼴 몫은 단위 계획에서 결정적으로, 산출 꼴 분포를 measure·postcheck | 몫을 산출에서 확인 |
| T10 | 근거 붙인 꼴 / 근거 없는 꼴 분기(SP11 PRD §3-2) | 레코드는 근거 없는 꼴 + 근거 조각 id·구간, 근거 붙인 꼴은 mix 가 지음(§4.2 — D2-0487 ⑤) | 생성 한 번으로 두 렌더 |
| T11 | 카나리아(표본 → 측정 → 본 실행) | 첫 보기 20 단위 → 소량 → 감사 → 멈출 기준(§15) | 사람 원칙 「항상 파일럿 먼저」 |
| T12 | 「선언한 검사가 실제로 돌았나」(v1 전 채택분이 「실행 안 함」) | config `synth.run_guards.declared_checks_must_run` 그대로 + postcheck `sg.checks_ran` | 선언만 하고 안 도는 검사 방지 |

**버릴 것 16**

| # | v1 의 것 | 이유 |
|---|---|---|
| X1 | 합성 사건기록(`casesynth`) 위의 골격 문항·서류작성·요약분류·되묻기 | LLM 사건 합성은 보류(config `synth.llm_generation: deferred`, 112 신고 대화 삭제 D2-0129 ④). v1 실측 결함(실존 공인 이름·피해자 없는 죄 피해금액·평가 질문과 글자 일치) |
| X2 | `f_tool_call`·`f_multiturn_clarify` | 이번 주기 다턴·도구 사용 학습 없음(D2-0035 — 평가 전용 격리 트랙). `f_tool_call` 은 v1 에서도 도구 스키마가 없어 0건 ㉡ |
| X3 | `f_dualuse_refuse`·`f_overrefusal_guard` | v1 도 사람 저작으로 넘김(D-0575). 우리 안전 몫은 사람 원천(config `sft.general_safety`) |
| X4 | 규칙 계산 꼴 `f_date_calc`·`f_slot_extract`·`f_statute_apply`·`f_element_check`·`f_procedure_legality`·`f_contradiction` | 정답을 규칙이 계산하는 과제는 결정적 변환(derive·trainset)의 몫 — 모델이 끼면 안 됨. v1 법조적용은 같은 질문 31,364회 ㉠ |
| X5 | 짧은 답 꼴 `f_fact_lookup`·`f_mcq4`·`f_truefalse`·`f_cloze_short`·`f_mcq_negative` | CPT 문답(`qagen`)이 같은 조각에서 이미 만듦. 생성 문항을 SFT 고정 데이터에 넣는 일은 D2-0487 ⑧ 로 정해졌고(Q2-121 ⑥ 닫힘), 문답 산출을 SFT 몫에 얼마나 넣을지는 mix 계약 〔GE102〕 |
| X6 | `f_unanswerable`·`f_answerable_guard` | 근거를 붙인 꼴에서만 뜻이 서고, v1 「답 없음」 17,543건은 질문 칸이 없었다 ㉠. 「답 없음」 학습은 사람 저작 MRC 쌍(config `qa.mrc_unanswerable_pairs`, trainset 안건)으로 |
| X7 | `f_reason_chain`·생각 흔적(think) 증류 | 증류 off(D2-0050). 생성기의 생각 글은 엔진 `c1.think_leak` 로 거름. 사례 적용 응답의 「근거 → 적용 → 결론」 구조로만 |
| X8 | `f_multihop`(사건기록 재료) | 문서 안 결합은 `two_span_compare` 가 맡음(같은 조각 안 — §5.1) |
| X9 | 한 stage 18단위·전역 계약 파일(`qa_formats.yaml`) | 도구 하나 = 묶음 하나(엔진 §E4.1) |
| X10 | 품질 대용치 `_quality`(검사 칸 수로 순위) | 선별은 판정 통과·감사로 — 대용치가 원천 순서로 갈랐던 사고(D-0608) |
| X11 | 물량 연역식(880,000·기록당 30문항) | 물량은 파일럿 뒤 사람(§15.2 ⑤) |
| X12 | 맥락 지시어 질문 + 조립이 질문만 옮김 | 질문 혼자 섬 검사(`sg.no_context_reference`·`sg.key_named`) + 레코드가 대화를 완결 |
| X13 | 모델 검사 「실행 안 함」 상태의 채택 | 판정 전수(§9) |
| X14 | 형식 재배정(rerouting — 120,313행) | 꼴을 바꿔 채우지 않음. 핵심이 없으면 자리를 짓지 않고 셈 |
| X15 | 난이도 「선언 ≠ 산출」(전부 L1) | 배정 축 분포를 measure 하고 계획 분포와 다르면 postcheck 실패(`sg.assign_matches_plan`) |
| X16 | 판례 84.7% 편중 | 층별 허용 꼴(config `sftgen.forms`)·조각당 상한(config `synth.domain_doc_qa.max_items_per_chunk`) · 판례는 이 도구 밖(§5.3 — D2-0487 ①) |

**v1 교훈 인용 6**(경로를 직접 확인할 것)
- `dsm/pipeline/stages/s03_augment/_s03lib/responder.py` 머리 — 「루브릭은 채점하는 방법이고 응답을 만드는 방법이 아니다」, 정답키가 응답 칸을 채워 빈 칸 검사를 통과.
- `dsm/pipeline/stages/s11_finetune/run.py:136` `_quality` — 「품질 점수 자리가 산출에 없다. 검사 결과로 근사한다」 → 원천 순서로 갈림(D-0608, `:290` 주석).
- `dsm/contracts/qa_formats.yaml` `purpose_profiles.sft.difficulty.why` — 등급 없는 합성 지시의 부호 반전 위험, 「s03 카나리아는 생성 품질만 보지 학습 뒤 성능을 못 본다」.
- `dsm/pipeline/stages/s03_augment/prompts/f_why_how.yaml` — 「채점을 완화한다 … 거는 자리를 옮긴 것」(답 문장의 내용어가 근거 안).
- `dsm/SP11_finetune/PRD.md` §3-2 — 본문 지칭 질문을 본문 없이 학습하면 「성립하지 않는 질문을 학습」.
- `docs/research/2026-10-30_v1-datagen-defects.md` §5.4 R-S1~R-S8(v2 쪽 v1 결함 정리) — 레코드 자족·질문 다양성·인명·평가와 분리. 인명 항목은 사례 속 인물에 대해서는 D2-0487 ⑥ 으로 따로 처리하지 않음(§5.1).

---

## 2. 하는 일 · 하지 않는 일 · 다른 단계와의 관계

### 2.1 하는 일
- 정제 조각(`source_chunks`)에서 **경찰 매뉴얼·교재·경찰 소관 법령·경찰청 소관 행정규칙과, 정의·설명 꼴에 한해 연구논문**(D2-0487 ①)의 지식을 묻는 **질문 한 턴 + 근거 인용 응답 한 턴** 대화 레코드를 만든다.
- 정답의 핵심(절차 순서·요건 목록·적용 규정·두 근거)은 **코드가 조각에서 고정**하고, 응답 속 수치·조문·법령 이름·인용은 **근거와 대조**한다(엔진 `factcheck` 재사용). 자유 서술 꼴(`explanatory`)은 근거 대조만 가능한 꼴로 따로 세고 몫 상한을 둔다(D2-0153 ④ · D2-0487 ②③).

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

- 봉인 단계 도구(`pbench` 등)는 **고치지 않는다**. `qagen`·`rephrase` 의 코드·사본도 고치지 않는다 — 이 도구에 필요한 엔진 변경은 엔진 정본에 넣고 **이 도구만** 새 엔진 판 사본을 받는다(§6.3) 〔GE98〕.

### 2.4 SFT 섞기(config `sft`)와의 관계 〔GE102 — D2-0487 ⑦⑧ 반영〕

| config·결정 | 이 도구와의 관계 |
|---|---|
| `sft.general_ratio`(일반 지시 몫) | 이 도구 산출은 **도메인 몫**(general_ratio 밖) 쪽이다 |
| `sft.mix.police_share_min`·`police_share_targets` | **D2-0487 ⑦: 경찰 몫 정의를 넓힘** — 이 도구의 **법령·행정규칙·매뉴얼·교재** 층 문항은 경찰 몫으로 세고, **논문 층은 세지 않는다**. 레코드 `meta.task.share_tags` 에 층마다 몫 이름 하나를 적는다(이름 규칙 §5.3 표 — `sftgen_law`·`sftgen_admrule`·`sftgen_manual`·`sftgen_textbook`, 논문은 빈 목록). 이름은 config `sft.mix.police_share_targets` 목록에 들어 있어야 하고, 없으면 precheck `params.share_tags_known` 이 시작 전 거부(trainset §5.3 규칙 재사용). 목록에 네 이름을 더하는 일은 구현 회차 1 의 config 변경(§12.2) |
| `sft.mix.domain_reading_max`(문서 독해 상한) | 근거 없는 꼴 레코드는 독해가 아님. mix 가 근거 붙인 꼴로 렌더하면 그 레코드는 독해로 셈 — 집행은 mix |
| `sft.mix.cpt_qa_overlap` | 같은 조각에서 나온 CPT 문답과 겹침 허용 + 노출 수 기록 → 레코드 `meta.exposure_key = "<source_doc_id>#<unit_key 또는 ''>"`(trainset §4.1 과 같은 열쇠) |
| `sft.mix.long_response_max_tokens`(Q2-088 대기) | 이 도구는 응답을 자르지 않고 글자 수를 기록(`sftgen.answer_chars`) — 상한 집행은 mix |
| `synth.domain_doc_qa.explanatory_max_share` | 설명형 꼴의 몫 상한 — 이 도구는 **계획에서** 상한 안으로 단위를 짓고 채택 몫을 measure, 최종 집행은 mix(D2-0487 ③ — 분모에 다른 생성 문항이 들어올 수 있음) |
| **Q2-121 ⑥ — 닫힘(D2-0487 ⑧)** | 생성 문항을 지시학습 고정 데이터(B0·B1 공통)에 **넣는다**. 이 도구 산출은 두 갈래에 똑같이 들어간다 — 얼마나 넣을지(물량·반복)는 파일럿 뒤 사람과 mix 계약 |

### 2.5 보류 중인 trainset(D2-0482)에서 재사용할 설계(문서만 읽음, trainset 은 손대지 않음)

| trainset 자리 | 재사용 | 다른 점 |
|---|---|---|
| §7 경계 검사 B1~B4(보존 목록 v0.1, 차단목록 파생 층 `norm-1` 해시, 봉인 문항 근접 색인 `near-index-v01` 를 config `holdout.near_dup` 규칙으로) | §11 경계 검사의 뜻 | 이 도구는 생성 전(입력 조각)·질문 단계(C1)·postcheck 세 곳에서. 근접 색인에는 글이 없어 판정 규칙이 다름(§11 B4) 〔GE106〕 |
| §4.1 `exposure_key` 꼴 · `share_tags` 와 precheck `params.share_tags_known` | 그대로 | — |
| §5.1 공통 꼴(시스템 턴 없음 · 사용자 → 도우미 · 마지막 도우미) | 그대로 | 지문 붙이기(`context.mode`)는 레코드에서 `none` 고정, 근거는 `meta.context` 로만(§4.2) |
| §6 검증기 묶음 | 쓰지 않음 | 자유 응답이라 검증기가 없다(엔진 카드 ③ 「검증기 없음」) |

---

## 3. 입력과 출력

### 3.1 명령 〔GE114〕

| 명령 | 소비(역할: 타입) | 산출(역할: 타입) | 네트워크 |
|---|---|---|---|
| `generate` | `chunks`: source_chunks(권리 전달, action `train`, 필수) · `registry`: id_registry(필수 — 보존 목록 **v0.1** `id-registry-v01`) · `blocklist`: blocklist(필수 — `blocklist-v01`) · `near_index`: overlap_index(필수 — `near-index-v01`) · `reuse`: generation_units(선택 — 같은 도구·같은 모델) | `items`: **synthetic_sft_jsonl**(새 — §3.2) · `units`: generation_units | 있음(원격 끝점) |
| `sheet` | `records`: synthetic_sft_jsonl(필수) · `ledger`: generation_units(필수 — 같은 run 의 짝) · `chunks`: source_chunks(필수 — 시트에 원문 조각을 보임, generate 와 같은 역할·같은 타입) | `sheet`: audit_sheet(기존 타입 — 생성 공통 §G9.5) | 없음 |

- **역할 이름**: `sheet` 의 소비 역할은 `generate` 의 산출 역할(`items`·`units`)과 **겹치지 않는 이름**(`records`·`ledger`)으로 둔다 — 한 도구 안에서 소비 역할과 산출 역할이 같은 이름이면 spine 이 parent 를 못 푼다(엔진 판 4.1 감사 GE51 의 같은 규칙). `chunks` 는 두 명령이 같은 타입으로 소비하므로 한 역할(`commands = ["generate", "sheet"]`).
- **`sheet` 의 틀(파라미터 `frame`)**: `first_look`(첫 보기 실행의 채택분·탈락분 전부와 탈락 이유 — 사람이 직접 읽음, §15.2 ②) · `dev`(나눔 표지 `opt` 조각 쪽 산출 — 고치는 데만) · `new`(나눔 표지 `confirm` 조각 쪽 판정 통과분 새 표본 + C1 탈락 층 — 크기는 config `synth.generation.quality_target.sample_size`·`c1_rejected_layer`, 멈출 기준 ①) · `calibration`(정상 + 망친 표본 — config `synth.answer_audit.sample_items`·`synth.run_guards.calibration_corrupted_items`, 망침은 `sg.break_answer` 와 같은 규칙, 멈출 기준 ②③). 행에는 사람에게 보이는 칸(원문 조각·질문·응답)만, 망침 여부·C1·C2 결과는 열쇠 파일에만(생성 공통 §G9.5). 표본은 시드로 결정적.
- **회차**: `generate` 와 `sheet(frame = first_look)` 은 구현 회차 1, `sheet` 의 나머지 틀과 채운 양식을 들이는 명령(`audit_import` — 엔진 §E9.10)은 회차 3 — **§15.2 ④ 감사의 시작 조건**. 판정 다시 하기·판정 비교(`rejudge`·`judge_compare`)는 감사가 요구할 때만(판 2).
- `near_index` 를 필수로 둔 까닭: CPT 문답의 「닮음」 대조 입력(`ngram_index`)은 생산자가 없어 선택이었지만 ㉡, 봉인 문항 근접 색인은 이미 승인 산출이 있다 ㉠(`output/pbench/near-index-v01`, 승인 판 = v2 `7c231ef9215f`). SFT 응답은 평가 문항과 같은 지식을 서술형으로 가르치므로 근접 대조를 처음부터 건다. 엔진 공통 파라미터의 `eval_index`(타입 `ngram_index`)는 이 도구가 쓰지 않는다 — 타입이 달라 같은 이름을 쓰지 않음 〔GE122〕.

### 3.2 타입 제안 — `synthetic_sft_jsonl`(엔진 §E10 Q-E6 추천 (새 타입, is_a training_jsonl) 을 따름) 〔GE99·GE121〕

아래 문안은 금지 어휘 검사 함수(`pmodel_testing.static._types_toml_hits`)로 **0 건**을 확인했다 ㉠(이 블록과 아래 `generation_units` 고침 줄을 따로 파일에 떨어뜨려 돌림, `tomllib` 파싱도 통과). 판 1 문안의 `verdict`·`statute`·「법령·행정규칙」 주석은 금지 어휘였다.

```toml
[types.synthetic_sft_jsonl]
status = "v1-draft"   # 생산자 sftgen generate 계약 판 1.1(docs/tools/sftgen.md §3.2)
is_a = "training_jsonl"         # synthetic_jsonl 의 자식으로 두지 않음 — 생성 문항(is_a synthetic_jsonl)을 받는 소비자가 지시학습 대화를 받아들이지 않게
provenance_class = "synthetic"
summary = "생성 지시학습 대화 — 사용자 질문 한 턴 + 근거 인용 응답 한 턴, meta.context(근거 조각)·meta.gen(코드 고정 핵심·근거 구간·판정 결과). 채택분만"
files = ["records/shard_{idx:06d}.jsonl.zst"]
record = "{id, task_name, messages[{role, content}], meta{source, source_doc_id, unit_key, group_id, split, rule_version, qa{question, answer}, task{family, form, share_tags[]}, context{doc_id, chunk_id, mode, chars}, exposure_key, gen{unit_id, unit_key, chunk_sha256, use, pack{id, version, request_digest}, generator{name, family}, judge{model, outcome, items[], quotes[]}, form, stratum, asker, core{kind, spans[{start, end}], key?, elements?[]}, evidence[{quote, start, end}], attempts, flags[]}}}"
# task.family ∈ {regulation, knowledge} — regulation = 규범 문서 층, knowledge = 그 밖 문서 층(층 → family 표는 생산자 계약 §5.3. trainset 의 family 목록과 합치는 일은 mix 계약 안건)
# task.form = gen.form(생산자 계약 §5 꼴 id). context.mode = "none"(messages 는 근거 없는 꼴 — 근거 붙인 꼴은 소비자 mix 가 meta.context 로 지음)
# core.kind ∈ {term, steps, set, rule, pair, none} — none = 코드 고정 핵심이 없는 꼴(근거 대조만). spans = 조각 글 기준 코드포인트 반열린 구간
# gen.use = pilot_only(scope pilot) | train(scope all). gen.judge.outcome = pass(채택분만 — 판정 탈락은 단위 장부에만). share_tags = 레코드를 지을 때 config 몫 이름 가운데 이 레코드가 세는 것(없으면 빈 목록)
checks = ["layout.records_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id", "text.nfc",
          "messages.roles",            # 상속 — 시스템 턴 없음 · user 하나 · assistant 하나(아래 sftrec.shape 가 좁힘)
          "sftrec.shape",              # messages 길이 정확히 2(user → assistant) · meta.qa 가 두 content 와 같음 · task.form = gen.form
          "sftrec.enums"]              # task.family·form·context.mode·core.kind·gen.use·gen.judge.outcome 이 목록 안
requires = ["split.no_registered_units", "record.lineage",   # training_jsonl 상속
            "gen.unit_lineage", "gen.no_held_out", "gen.single_model",   # synthetic_jsonl 과 같은 뜻(생성 공통)
            "split.no_blocklist_hit",       # 소비자(mix): meta.qa 의 norm-1 열쇠가 parent blocklist 파생 층에 없음
            "sftrec.evidence_rechecked"]    # 소비자(mix·감사): evidence 인용이 조각 글의 [start, end) 와 코드포인트 단위로 같음 — 생산자 postcheck 가 다시 셈
```

- 함께 들어갈 고침(엔진 §E11 타입 사전 제안 ③ — 아직 types.toml 에 없음 ㉠): `generation_units` 의 `record` 에 선택 칸 `step?`(단위)·`attempts[].step?` 를 더하고 주석 한 줄 — `# step = 여러 단계 묶음에서 그 단위가 멈춘 생성 단계 이름(check_failed·gen_failed 일 때) — 한 단계 묶음은 칸 없음. attempts[].step 은 시도가 속한 단계`(엔진은 이미 시도에 `step` 을, 멈춘 단위에 `extra.step` 을 냄 ㉡ `packflow.py:1041~1047`).
- 공용 타입 검사 이름은 도구 앞머리(`sg.`)가 아니라 **타입 쪽 중립 이름**(`sftrec.*`)으로 둔다 — 소비자(mix)가 같은 이름으로 다시 검사하므로 생산 도구 이름에 묶지 않음 〔GE121〕. 이 이름은 타입 경계(checks ∪ requires)라 postcheck 이름 범위 안이다.
- types.toml 의 `record` 문자열은 시험 오라클이 파싱한다 — 구현 회차 1 에서 이 도구의 계약 판과 **같은 커밋**으로 넣는다.

---

## 4. 레코드

### 4.1 꼴

```json
{"id": "sftgen.procedure_order:md:policecorpus/manual/…/manual1003.pdf:k926570bd-00002@412-980",
 "task_name": "sftgen.procedure_order",
 "messages": [{"role": "user", "content": "<질문>"}, {"role": "assistant", "content": "<근거 인용 응답>"}],
 "meta": {"source": "<원천 키>", "source_doc_id": "…", "unit_key": null, "group_id": "…", "split": "train", "rule_version": "sg-1",
          "qa": {"question": "<질문>", "answer": "<응답>"}, "task": {"family": "knowledge", "form": "procedure_order", "share_tags": ["sftgen_manual"]},
          "context": {"doc_id": "…", "chunk_id": "…#k926570bd-00002", "mode": "none", "chars": 1827}, "exposure_key": "…#",
          "gen": {"…": "§3.2"}}}
```

- **id**(순번 없음, 파생): `sftgen.<꼴>:<source_doc_id>:k<rule_digest>-<조각 n>@<핵심 시작>-<핵심 끝>` — `explanatory` 는 핵심이 조각 전체라 `@0-<조각 글자 수>`. 한 (조각, 꼴, 핵심 구간)에 자리 하나.
- **meta.unit_key**: 법령·행정규칙 층은 핵심 구간이 든 **조 열쇠**(조각의 `## 제N조` 머리 — 원천 렌더 구조에서, 문법은 trainset §5.5 `article-1`), 그 밖은 null.
- **법령 이름의 정본**: 법령 층은 조각 `metadata.src.법령명_한글`, 행정규칙 층은 `metadata.src.행정규칙명` ㉡(승인 조각 레코드) — 조각 제목 줄(`# …`)을 파싱하지 않는다 〔GE108〕.
- 〔2026-11-21 D2-0579 [2]〕 아래 응답 꼴은 그대로 — 짧은 정답 꼴이 없는 서술형이라 응답 재작성(「짧은 근거 + 답 줄」 — `docs/design/two-lines-post-training.md` §2.2)의 판 1 대상 밖(그대로 통과).
- **응답 꼴**: 합니다체 한 가지, 머리말·맺음말 없이 바로 답, 근거를 이름으로 밝힘(법령·행정규칙 층은 「「<법령 이름>」 제N조에 따르면」 꼴 필수 — `sg.a_source_named`), 원문을 그대로 옮길 때만 「」 로 묶음(축자 대조 — `sg.a_quotes_verbatim`), 「위 자료·제시된 본문」 같은 지시어 금지(근거 없는 꼴로 학습되므로).
- `meta.gen.evidence` 는 모델이 낸 근거 인용(구조 출력 칸 — 사용자에게 보이지 않음)을 코드가 조각에서 찾아 구간을 붙인 것. 응답 글과 별개로 감사·근거 붙인 렌더의 재료.
- `meta.task.share_tags` 는 층에서 결정적으로(§5.3 표) — D2-0487 ⑦ 〔GE102〕.

### 4.2 근거 없는 꼴로 저장 — 사람 결정 D2-0487 ⑤

- 레코드 `messages` 는 **근거 없이**(질문 → 응답) 저장하고 `meta.context` 에 근거 조각을, `meta.gen.core`·`evidence` 에 핵심·근거 구간을 둔다. 근거 붙인 꼴(조각 글을 사용자 턴 앞에 붙임)은 mix 가 같은 레코드로 지을 수 있다 — 질문이 혼자 서고(§8) 응답이 지시어 없이 출처를 이름으로 밝히므로 두 렌더 모두에서 성립한다.
- 몫(근거 붙인 꼴 비율)은 나중 비교로 정한다(D2-0487 ⑤ — v1 도 비교 실험으로 미룸, SP11 PRD §3-2 F4). mix 계약 회차 안건.

---

## 5. 과제 꼴

### 5.1 꼴 목록(여섯 — D2-0487 ②)

| 꼴 id(config `synth.domain_doc_qa.verifiable_forms` 이름을 씀) | 묻는 것 | 코드가 고정하는 핵심(`core.kind`) — 판정자 | 결정 검사(응답) | v1 대응 · 난이도 |
|---|---|---|---|---|
| `definition` | 용어·개념의 뜻 | `term` — 조각의 정의 문장(따옴표 용어 + 「~이란/~라 함은 … 말한다」 꼴, 엔진 `factcheck.defined_terms`). 법령은 「정의」 조 머리(원천 렌더 구조)를 먼저 씀 | 응답에 용어가 나오고 정의 문장의 값·조건이 바뀌지 않음 | L1 정의 |
| `explanatory` | 왜·어떻게(목적·이유·방법) | `none` — **코드 고정 핵심 없음**(근거 대조만). D2-0153 ④ 의 「근거 고정 서술형」 = 원칙 9 ① 의 명시 예외(D2-0164 ①) → 몫 상한 `synth.domain_doc_qa.explanatory_max_share` | 근거 인용 축자 · 새 값·새 이름 0 · 질문 되풀이 아님 · 거절 아님(D2-0153 의 `explanatory_checks` 다섯) | L2 어투 바꿔 묻기(f_why_how 는 v1 CPT 전용이었음) |
| `procedure_order` | 절차·처리 순서 | `steps` — 조각 안 **번호 있는 목록**(①②… · 1. 2. … · 가. 나. …, 마크다운 목록 구조)의 원소 순서. 목록 앞 머리·이끄는 글이 순서를 뜻하는지는 **휴리스틱 → 파일럿에서 발동·적중을 재서 유지/삭제**(D2-0468 ⑤) | 단계마다 그 단계의 열쇠 어구가 응답에 나오고 **나온 순서가 원문 순서** | (새 — D2-0153) |
| `requirement_list` | 요건·예외·대상 나열 | `set` — 「다음 각 호」·「다음과 같다」 뒤 목록 원소 집합(법령 호 구조는 원천 렌더 구조) | 원소 **전부**가 응답에 나옴(빠짐 0), 원문에 없는 목록 원소를 더하지 않음(새 값·새 이름 0) | v1 서류작성의 「필수 표면 전부」 규칙 |
| `situation_to_rule` | 상황 → 적용되는 규정·절차와 이유 | `rule` — 조각의 규칙 문장(의무·허용·금지 양태가 있는 문장, `factcheck.modality_classes`) + 그 **규정 열쇠**(법령 이름(§4.1 원천 필드) + 조 / 문서의 절 제목 — 원천 렌더 머리) | 응답이 규정 열쇠를 밝힘 · 질문에는 규정 열쇠가 없음 · 응답 구조 「근거 → 적용 → 결론」. **상황 속 인물 표기는 검사하지 않는다**(D2-0487 ⑥ — 모두 공개 가능한 것으로 간주) 〔GE102〕 | L3 사실 적용 |
| `two_span_compare` | 두 규정·절차·개념의 차이 | `pair` — **같은 조각 안** 두 구간(같은 종류 — 두 조·두 절·두 목록) 〔GE115〕 | 두 구간 각각의 값·열쇠 어구가 응답에 나옴 | L4 결합 |

- **꼴 판정자는 원천 필드 먼저**: 법령·행정규칙의 조·호 구조와 문서 머리(마크다운 `#`·`##`)는 원천 렌더(ingest `md-v1`)가 이미 적어 둔 구조다 ㉡(파일럿 조각 표본). 내용 낱말(「절차」「순서」 등)로 고르는 규칙은 판 1.1 에서 **기록만 하는 표지**로 두고 발동·적중을 잰 뒤 정한다.
- **두 곳 비교를 같은 조각 안으로 좁힌 까닭** 〔GE115〕: 단위의 원문(`unit.text`)·맥락 자리·postcheck 재대조(`sftrec.evidence_rechecked` — 구간이 「조각 글」 기준)가 모두 조각 하나 기준이다. 이웃 조각을 넣으면 근거 구간의 기준 글이 둘이 되어 타입 정의(spans = 조각 글 기준)와 재대조가 깨진다. 이웃 조각 비교는 판 1.2 이후 목록(§19.2).
- **재배정 없음**(§1.3 X14): 배정된 꼴의 핵심을 조각에서 못 찾으면 그 (조각, 꼴)에 자리를 짓지 않고 다른 꼴로 바꾸지 않는다. 계획 단계에서 핵심을 먼저 찾고(span) 찾은 꼴에만 자리를 짓는다. 조각 전체에 자리가 하나도 없으면 조각 줄이 `skipped(no_slot)`.
- **질문자 축 `asker`**(v1 L2 「의뢰인이 묻듯」을 축으로): `officer`(현장 경찰관) · `learner`(교육생·수험생) · `citizen`(시민 — 법령·행정규칙 층만). 층별 허용 표와 결정적 순환은 플러그인 규칙 코드(사람 값 아님 — 설계 범위). 몫은 measure.
- **사례 속 인물**(D2-0487 ⑥) 〔GE102〕: 별도 처리 없음 — 이름 꼴 검사·비실명 표지 지시·실존 인물 대조를 두지 않는다. 질문이 지은 인물 이름은 응답이 다시 불러도 된다(`sg.a_no_new_names` 가 질문 속 이름을 허용 — §8). 사례 적용 skill(`sg-form-situation-to-rule`)에도 인물 표기 지시를 넣지 않는다. **상류의 개인정보 가림(정제 단계)은 그대로**이고 이 도구가 바꾸지 않는다.

### 5.2 꼴마다 응답이 「코드 고정 핵심 + 모델 서술」인 까닭
- SFT 는 짧은 답이 아니라 **설명하는 응답**을 가르친다(v1 SFT 정답 중앙값 15자 ㉠ — 단답만 배우면 서술을 못 함, v1 계약 `purpose_profiles.sft.why`). 그러나 자유 서술은 기계 확인이 어렵다(원칙 9 ①).
- 그래서 다섯 꼴은 **확인할 수 있는 핵심**(용어·순서·집합·규정·두 근거)을 코드가 조각에서 고정하고 응답이 그 핵심을 담았는지 코드가 본다. 서술 부분은 근거 대조(새 값·새 이름 0 · 인용 축자 · 사실 일치)와 판정이 본다. 핵심이 없는 `explanatory` 만 몫 상한을 받는다.

### 5.3 층(원천)과 꼴 · family · 몫 이름 — config `sftgen.forms`(값은 D2-0487 ①② 로 정해짐)

| 층(config `synth.generation.pilot.strata` 갈래 이름) | 허용 꼴(D2-0487 ①②) | `task.family` | `share_tags`(D2-0487 ⑦) 〔GE102〕 | 근거·거름 |
|---|---|---|---|---|
| `manual`(경찰 매뉴얼) | 여섯 전부 | knowledge | `[sftgen_manual]` | D2-0153 원천 · 절차·요건 글이 많음 |
| `textbook`(경찰대학 교재·수사 교재) | 여섯 전부 | knowledge | `[sftgen_textbook]` | D2-0153 원천 |
| `law`(경찰 소관 법령만) | `definition`·`explanatory`·`requirement_list`·`situation_to_rule`·`two_span_compare` | regulation | `[sftgen_law]` | 소관 거름 = 원천 필드 `metadata.src.소관부처`(쉼표로 나눈 값)가 파라미터 `police_ministries` 안 〔GE107〕. 조문 구조에 번호 절차가 드묾 |
| `admrule`(경찰청 소관 행정규칙) | 여섯 전부 | regulation | `[sftgen_admrule]` | 소관 거름 = 원천 필드 **`metadata.src.소관부처명`**(쉼표로 나눈 값)이 `police_ministries` 안 — 조각 표본(`chunk sample`)과 같은 필드·같은 규칙 ㉡(`tools/chunk/src/pmodel_chunk/core.py:132~136`). 판 1 의 「담당부서기관명」은 틀림(그 칸은 「부처(과)」 꼴의 담당 부서 글) 〔GE107〕. HWP 행정규칙(같은 원천 키 `admrul`)은 소관 필드가 없어 이 거름에서 빠짐 ㉡(config `synth.generation.pilot.strata` 주석) |
| `kci`(연구논문) | `definition`·`explanatory` | knowledge | `[]`(경찰 몫 아님 — D2-0487 ⑦) | D2-0153 원천이지만 효과 주장 안 함(D2-0162 ⑦) · 실무 지시 가치가 낮아 꼴을 좁힘(D2-0487 ①) |
| `precedent`(판례) | 없음(null — 생성 전 `skipped(out_of_scope)`) | — | — | D2-0487 ① 판례 제외. 판례 법리는 CPT 문답의 응용 꼴(D2-0464 ②) |

- **허용 원천의 정본은 하나**: 「`sftgen.forms` 에서 값이 null 이 아닌 층」의 `strata` 원천 키 합집합. precheck `inputs.sources_allowed` 도 이것 하나로 판정한다 — 판 1 의 「`synth.domain_doc_qa.sources` + 법령·행정규칙 층」 이중 기준은 지움 〔GE117〕.
- **몫 이름 규칙**(D2-0487 ⑦): 법령·행정규칙·매뉴얼·교재 층 = 경찰 몫(층마다 이름 하나), 논문 층 = 아님. 층마다 이름을 따로 둔 까닭: config 주석이 「경찰 소관 법령은 그 안에서 업샘플」을 예고했으므로 ㉡(`recipes/police/config/sft.yaml` `police_share_targets` 주석) mix 가 층별로 셀 수 있어야 함.
- ㉠ 지금 승인 조각 수(각 조각 산출의 승인 판 `measures.json` 의 `chunk.counts` — 산출 이름·판 id 앞 12자) 〔GE111〕: 매뉴얼 14,370(문서 1,170 · `police-manual-md-chunks` `e32d83f78bae`) · 경찰대학 교재 2,958(23 · `567d909194df`) · 수사 교재 156(2 · `6e7f3bb26afb`) · 법령 83,637(22,300 · `law-chunks` `4a3203caaaef`) — 그 가운데 **경찰청 소관 429 문서 · 1,166 조각** · 행정규칙(법제처 렌더) 114,383(56,899 · `admrul-chunks` `b74f15eced40`) — 그 가운데 **경찰청 소관 509 문서 · 721 조각**(전부 `현행여부 = Y`) · 행정규칙 HWP 348,850(102,900 · `admrul-hwp-md-chunks` `3a3da434b823` — 소관 필드 없음) · 논문 340,067(22,958 · `9f9cd4fcfd1d`) · 파일럿 표본 370 조각 · 305 문서(`pilot-chunks` `8848a1dc9666` — 층마다 64, 교재 50(경찰대학 46 + 수사 4); 판례 64 를 빼면 이 도구 몫 **306 조각**, 나눔 표지 opt 158 · confirm 148). 판 1 의 「법령 52(20)·행정규칙 HWP 29(18)·파일럿 문서 322」는 낡은 판 수치였다.
- **D2-0129 ② 대체 표시** 〔GE116〕: D2-0129 ② 는 경찰 소관 법령 문항 생성 자리를 열며 「정답은 조문 ID 로 기계 검증」을 조건으로 적었다(짧은 답 문항 설계). 이 도구의 법령 층은 자유 응답이라 그 조건을 그대로 지킬 수 없고, **D2-0487 ① 이 법령 층을 이 도구 범위로 정했으므로** 이 도구에서는 그 조건이 「꼴별 코드 고정 핵심의 대조 — 특히 사례 적용의 규정 열쇠(법령 이름 + 조)·인용 축자·새 조문 번호 0」으로 바뀐다. 열린 자리 이름(`synth.open_slots` 의 `police_statute_qa`)은 그대로 쓴다. 장부 D2-0129 행에 「② 의 sftgen 적용 → D2-0487 ① 로 대체」 표시를 다는 일은 조율자 몫(§20).

---

## 6. 칸 조합(엔진 §E3.1 고정 순서 위)

```
units(sg.units — 조각 → (조각, 꼴, 핵심 구간) 자리; 생성 전 제외 skipped{held_out | short | out_of_scope | no_slot | table_heavy | ministry | addenda})
  → span(sg.core — 핵심을 코드가 고정, 자리 계획 때 함께)
  → assign(sg.assign — form · stratum · asker)  → context(sg.context — 조각·핵심·이름 표·앞 단계 질문)
  → generate 단계 question(호출 칸 gen.question, 단일 호출) → check(question 검사) → rewrite ≤ 1(c1)
  → generate 단계 answer  (호출 칸 gen.answer, 단일 호출, 질문을 프롬프트 자리 {question} 로) → check(answer 검사) → rewrite ≤ 1(c1)
  → judge(판정 역할 gpt-oss — 도구 반복: read_source · verify_quote · get_c1_results, 점검표, 인용 재대조)
       ── 탈락 → rewrite(c2, 대상 = 마지막 단계 answer) ≤ {param: c2_retry} → check → judge
  → record(sg.sft_record)
  → (run 끝) after_run(sg.dedup — 같은 run 안 질문 일치 중복을 뒤 자리부터 내림)
  → (run 끝) probe(sg.break_answer — 통과 응답을 망쳐 같은 판정 칸)
```

- **solve·verify·filter 없음**: 자유 응답이라 풀이·검증기가 없다(엔진 카드 ③). 모델 역할은 `generator`·`judge` 둘 — Q-E11 과 무관.
- **생성 칸 = 단일 호출**(`loop.gen` 없음), **판정 칸 = 도구 반복**(`loop.judge` — 문답 생성기 `qagen` 의 지금 방식) 〔GE100〕. 근거: 사람 결정 D2-0486 ② — 같은 감사 묶음에서 문답 판정 통과분 결함이 지금 방식(도구 반복) 7/136 = 5.1% 대 한 번 호출 17/157 = 10.8% 로 한 번 호출이 기각됐다 ㉡(장부 D2-0486). 이 도구의 판정도 근거와 응답의 사실 대조라 문답 판정과 같은 성격이므로 같은 방식을 쓴다. 판 1 의 「판정 단일 호출」은 그 결정과 반대였다.
- **한 번 호출 판정을 비교 갈래로 남기지 않는다**(설계 범위 안의 결정 — 추천): 남기면 판정 다시 하기·판정 비교 명령(판 2)과 두 감사자 라벨 비용이 회차 1·파일럿에 더해진다. D2-0486 ② 가 같은 성격의 판정에서 이미 기각했으므로 다시 잴 근거가 약하다. 판정 비용이 문제로 드러나면 그때 판 2 의 판정 비교 명령으로 연다.
- **판정 탈락 고쳐 쓰기**는 응답 단계만 다시 쓴다(엔진은 마지막 단계만 C2 고쳐 쓰기 ㉡ `packflow.py:974`). 판정 이유가 **질문 쪽**(`not_self_contained`·`low_value`·`situation_invalid`)이면 `sg.c2_feedback` 이 None 을 내어 고쳐 쓰지 않고 그 자리는 `check_failed{stage: c2}`(응답을 고쳐도 질문 결함은 안 풀림). 사례 적용의 **응답 쪽** 이유(`application_wrong`)는 고쳐 쓴다(§9 — 판 1 의 `situation_fits` 를 둘로 나눔 〔GE126〕).
- **중복 제거는 run 끝 훅**(`GenTool.after_run` ㉡ `gencli.py:152` 선언 · `:732` 호출 — 단위 흐름이 다 끝난 뒤·망침 칸 전에 돎, `qagen` 의 `dedup_pass` 가 쓰는 자리) 〔GE101〕: 판 1 은 `sg.dedup` 을 질문 단계 C1 검사로 두었으나 C1 검사는 단위 하나만 보므로 「같은 run 안 다른 단위와의 일치」를 볼 수 없다. after_run 이 채택 자리를 자리 id 순으로 보며 정규화 질문(`norm-1`)이 앞서 남긴 것과 같으면 뒤 것을 `check_failed{c1, sg.dedup}` 로 내리고 레코드를 버린다(다시 쓰지 않음 — qagen 과 같은 처리). 비용: 내려간 자리의 생성·판정 호출은 이미 쓴 것(문답 생성기와 같음 — 일치 중복은 드물 것으로 보고 measure `sftgen.dedup_dropped` 로 잰다).
- 호출 칸 이름 `gen.question`·`gen.answer`·`judge`·`probe`(엔진 §E3.1 — 단계가 둘이면 `gen.<단계>`). 이 이름은 시드 식에 들어가므로 판 1 뒤 바꾸지 않는다.

### 6.1 `pack.yaml` 초안(`pack-1`)

```yaml
schema: pack-1
id: sft-qa
version: "1.0"
purpose: sft
output: {type: synthetic_sft_jsonl, role: items}
engine: {min: gc-N}                   # N = 엔진 gc-8 다음 판(§6.3 엔진 변경이 든 판). 번호는 구현 회차 1 이 정함
plugins:
  units: [sg.units]
  span: [sg.core]
  assign: [sg.assign]
  context: [sg.context]
  feedback: [sg.c1_feedback, sg.c2_feedback]
  breaker: [sg.break_answer]
  record: [sg.sft_record]
  llm_tool: [read_source, verify_quote, get_c1_results]
compose:                              # {form_dash} = 꼴 이름의 밑줄을 줄표로
  gen.question: [sg-base, sg-q, "sg-src-{stratum}", "sg-form-{form_dash}", "sg-asker-{asker}"]
  gen.answer:   [sg-base, sg-a, "sg-src-{stratum}", "sg-form-{form_dash}"]
  judge:        [sj-base, "sj-src-{stratum}?", "sj-form-{form_dash}?"]
prompts:
  gen.question: {id: sgq-2, user: prompts/question.user.txt}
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
loop:                                 # 판정 칸만 도구 반복(D2-0486 ②). gen.* 칸 열쇠 없음 = 단일 호출
  judge: {tools: [read_source, verify_quote, get_c1_results], call_limit: {param: judge_max_model_calls}}
record: record.yaml
```

- **`forms` 열쇠를 두지 않는다**(설계 범위 안의 결정): 엔진의 꼴별 스키마 바꿈(`_step_schema`)은 단계를 가리지 않아 ㉡(`packflow.py:434`), 두 단계 묶음에 `forms` 를 두면 질문·응답 단계가 같은 스키마로 바뀐다. 꼴은 `assign` 축 `form` 으로 skill(`sg-form-*`)·검사 적용(플러그인)만 가른다. 판정 점검표의 꼴별 항목은 엔진이 꼴로 거르지 않으므로 항목 문구에 「해당 꼴이 아니면 ok=true」를 적는다(§9 — `qagen` 점검표 `application_judgment` 와 같은 방식 ㉡) 〔GE104〕. 엔진 공백은 §17.3 ⓐ·ⓔ.
- **LLM 도구 셋**(`read_source`·`verify_quote`·`get_c1_results`)은 이 도구 안에 다시 짓는다(`llm_tool` 플러그인 + 묶음 `tools/*.json`) — `qagen` 의 같은 이름 도구를 import 하지 않는다(도구 독립). 뜻은 같게(조각 글 읽기 · 인용이 조각에 있는지 · 이 단위의 C1 결과), 시험으로 고정. 판 1 의 두 곳 비교가 같은 조각 안으로 좁혀져 이웃 조각 읽기 도구는 두지 않는다.
- 판정 프롬프트 자리 `{question}` 은 `sg.context` 가 `judge` 칸에 준다 — 값은 `ctx.state.steps["question"]`. 엔진 판정 칸은 앞 단계 글을 자동으로 넣지 않으므로 ㉡(`packflow.py:636~644` — 판정 자리 = `unit_id`·`source`·`candidate`·`c1_summary` + 맥락 플러그인 자리) 맥락 플러그인이 준다. 이것이 망침 칸·판정 다시 하기에서도 성립하려면 §6.3 의 엔진 변경이 필요하다 〔GE98〕.

### 6.2 출력 스키마(최상위 `type: object`·`additionalProperties: false` — 엔진 §E4.2 검사)

| 파일 | 칸 |
|---|---|
| `schemas/question.schema.json` | `question`(문자열 하나) |
| `schemas/answer.schema.json` | `answer`(문자열 — 응답 글, `text_field`) · `evidence`(배열, 1개 이상, 원소 `{quote: 문자열}` — 조각에서 그대로 옮긴 근거) |
| `schemas/judge.schema.json` | 엔진 판정 칸이 읽는 꼴(`qagen` 의 `judge.schema.json` 과 같은 칸 구성), 항목 enum = §9 점검표 id, 이유 enum = §9 이유 코드 |

### 6.3 엔진 변경 — 앞 단계 글 되살리기(엔진 gc-8 다음 판) 〔GE98〕

**왜 필요한가(판 1 의 「엔진 변경 0」이 틀린 까닭)** ㉡: 판정 프롬프트의 `{question}` 은 맥락 플러그인이 `ctx.state.steps` 에서 읽어 준다. 본 흐름에서는 단계 루프가 `state.steps`·`state.slots` 를 채우지만(`packflow.py:1049~1052`), ① **망침 칸**(`run_pack_probes`)은 단위마다 `_make_ctx` 로 **빈 상태**를 새로 만들고(`packflow.py:836~843`, 호출 `:1126`) ② **판정 다시 하기**(`rejudge`)도 새 상태에 마지막 단계 이름·글만 넣는다(`rejudge.py:452~473`). 그래서 두 자리에서 플러그인이 질문을 줄 수 없고, 틀의 `{question}` 이 비어 `_slots_for` 가 `pack_invalid` 로 멈춘다(`packflow.py:399~405`). 첫 보기 실행부터 망침 칸이 돌므로(`judge_probes`) 회차 1 에서 바로 깨진다.

**변경(엔진 정본 `packages/pmodel-gen` — 이 도구가 요구하는 동작)**

| # | 자리 | 동작 |
|---|---|---|
| E1 | `run_pack_probes` | `_make_ctx` 뒤 그 단위 결과의 `extra["steps"]`(여러 단계 묶음의 통과 단위에만 있음 ㉡ `packflow.py:1061~1062`)가 있으면 `ctx.state.steps` 와 `ctx.state.slots[<단계 이름>]` 를 그 값으로 되살린다 |
| E2 | `rejudge` 후보(`Candidate`) | 선택 칸 `steps: Mapping[str, str] | None` 을 더하고, 있으면 E1 과 같은 방식으로 되살린 뒤 C1 재실행·판정을 돈다. 값은 도구 훅 `judge_candidate_of` 가 행(시트 행의 질문 칸·레코드 `meta.qa.question`)에서 채운다 |
| E3 | 되살리는 범위 | 단계 글(`steps`)과 같은 이름 자리만. `<단계>.<칸>` 자리(구조 출력 칸 값 — `packflow.py:1051~1052`)는 되살리지 않는다(이 도구는 쓰지 않음, 필요해지면 `extra` 에 칸 값을 더하는 다음 변경) |
| E4 | 한 단계 묶음 | `extra["steps"]` 가 없으면 아무것도 하지 않음 → 요청 바이트·열쇠·장부 그대로(`qagen`·`rephrase` 는 한 단계 묶음 ㉡) |

**시험(엔진 시험, `fake` 엔진 — 구현 회차 1 의 끝 조건)**: 두 단계 묶음(질문 → 응답) + 판정 틀에 `{question}` + `probe.n ≥ 1` 픽스처로 ① `generate` 가 `pack_invalid` 없이 끝나고 ② 판정·망침 판정 요청 몸통 둘 다에 그 단위의 질문 글이 들어 있으며 ③ `rejudge` 한 행(후보 `steps` 있음)도 같은 질문을 판정 몸통에 넣고, 음성 대조로 E1 을 끈 대역에서는 ①이 `pack_invalid` 로 실패함을 확인 ④ 기존 한 단계 묶음 엔진 시험·`qagen`·`rephrase` 재생 동등 시험이 바이트 같음(E4).

**사본·판 규칙(`qagen`·`rephrase` 가 낡지 않게)** ㉡:
- 엔진 정본 판 올림은 두 도구의 사본을 바꾸지 않는다. 사본 동기화는 도구마다 따로 부르는 명령이고, 사본 동일성 시험은 **사본마다 자기 판 이름의 RELEASES 행(판별 바이트)과 대조**한다(`devtools.py:230~232` — 사본 `tree_digest` ≠ `RELEASES[사본 판]` 일 때만 실패). 그래서 정본이 올라가도 두 도구의 실행 열쇠(소스 지문 — 사본 포함)·승인 산출은 낡지 않는다.
- 이 도구만 새 판 사본을 받는다(`tools/sftgen/src/pmodel_sftgen/_vendor/pmodel_gen/` — 동기화 명령으로 생성). 묶음 `engine.min` 은 그 판.
- **판 번호**: 지금 다른 작업이 다르게쓰기 판정(문장 맞대기 — D2-0486 ①) 반영으로 엔진을 gc-8 로 올리는 중이다. 이 변경은 **그 다음 판**으로 낸다(RELEASES 는 덧붙이기만 하고 판 번호가 빈틈없이 올라야 함 ㉡ `devtools.py:178~184`). 번호는 구현 회차 1 이 정하고, 이 문서는 「sftgen 엔진 판」이라 부른다. gc-8 이 먼저 들어오지 않았으면 회차 1 은 gc-8 병합을 기다린다(같은 판 번호를 두 작업이 잡지 않게 — 조율자가 순서를 정함).

---

## 7. 코드 플러그인

| 종류 · 이름 | 쪽(엔진 §E4.4) | 하는 일 | `reads_params` |
|---|---|---|---|
| units · `sg.units` | 요청(흐름 밖 — `GenTool.prepare` 훅) | 조각 → 자리. 층 판정(`strata` 의 원천 키 ↔ 조각 `source`), **소관 거름**(법령 `metadata.src.소관부처` · 행정규칙 `metadata.src.소관부처명`, 쉼표로 나눈 값이 `police_ministries` 안 — 밖이면 `skipped(ministry)`) 〔GE107〕, 입력 쪽 보존 대조(§11 B1 → `held_out`), **부칙 조각(`exclude_addenda` 기본 켜짐 — 조각 `metadata.doc_kind` 가 `law_addenda`·`admrul_addenda` → `skipped(addenda)`, D2-0493 ② 로 제외)**, 짧은 조각(`min_chars` → `short`), 표 위주(`table_heavy` — 다르게쓰기 규칙과 같은 뜻), 허용 꼴 없음(`out_of_scope`), 조각당 자리 상한·설명형 몫 상한을 지키는 결정적 고르기, 표본 실행(`limit` — 자리를 층·꼴로 고르게 펼쳐 앞 N, §10) | `forms`·`strata`·`police_ministries`·`min_chars`·`max_items_per_chunk`·`explanatory_max_share`·`limit`(run 쪽 — 자리 유무만 바꿈, 엔진 §E5.1 면제 ②의 조건 안) |
| span · `sg.core` | 요청 | 꼴별 핵심(§5.1 표) — 구간·열쇠·원소. 못 찾으면 그 꼴 자리 없음. 사례 적용 규칙 문장에 「수치 + 경계어」 짝이 있는지 표지(`rule_threshold`)만 남김(measure 재료 — §19.2 GE118 ②) | `boundary_terms` |
| assign · `sg.assign` | 요청 | `form`·`form_dash`·`stratum`·`asker`(층별 허용표 순환, sha256 순위) | — |
| context · `sg.context` | 요청 | 칸별 자리: `gen.question` = 조각 글·핵심 표시(`<핵심>`)·문서 머리 경로·법령 정식 이름(§4.1 원천 필드) / `gen.answer` = 위 + `{question}`(엔진 단계 자리) / `judge` = `{question}`(값 = `ctx.state.steps["question"]` — §6.3)·핵심 | `boundary_terms`(값 짝 보존 목록을 프롬프트에 줌) |
| feedback · `sg.c1_feedback` | 면제 ①(글 sha 가 열쇠에) | C1 탈락 → 쉬운 한국어 고칠 점(위치 발췌·이유·고치는 법, qagen `fb-1` 꼴) | — |
| feedback · `sg.c2_feedback` | 면제 ① | 판정 탈락 항목 → 응답 고칠 점. 질문 쪽 이유면 None | — |
| check · `sg.*`(§8) | 검사 | 결정 검사 | `fact_checks`·`boundary_terms`·`qa_rules`·`near_dup` |
| llm_tool · `read_source`·`verify_quote`·`get_c1_results` | 검사(판정 칸 도구) | 판정 에이전트가 부르는 도구 — 조각 글 · 인용 확인(정규화 부분 문자열) · 이 시도의 C1 결과 | — |
| breaker · `sg.break_answer` | 검사 | 응답 망침 갈래: 수치 바꿈(조각 밖 값) · **수치 바꿈(같은 조각 안 다른 값)** · 경계어 바꿈 · 양태 뒤집음 · 요건 원소 빼기 · **요건 원소 더함(같은 조각의 다른 목록 원소)** · 절차 두 단계 맞바꿈 · 규정 열쇠 바꿈(같은 문서 다른 조) — 굵은 둘은 판 1.1 에서 더함 〔GE118 ①④〕 | — |
| record · `sg.sft_record` | 검사 | §4 레코드, 모든 자리의 단위 장부 부가 칸(`core`·`evidence`·`asker`·`step`) | `share_tags_known` |
| run 끝 · `sg.dedup`(`GenTool.after_run` 훅 — 플러그인 등록표가 아니라 도구 훅) | 검사(run 끝) | §6 — 정규화 질문 일치 중복을 자리 id 순으로 뒤 것부터 내림 〔GE101〕 | — |

- 플러그인은 결정적(시각·난수·파일·네트워크 없음). 공용 사실 검사는 엔진 사본 `factcheck` 의 함수를 불러 **자기 검사 id(`sg.*`)로** 등록(엔진 §E4.6 #8). 다른 도구(`qagen`·`rephrase`·`prep`·`pbench`)의 모듈은 import 하지 않는다(도구 독립) — 같은 뜻의 규칙(지시어 금지·메타 질문 금지·근접 대조 해시)은 이 도구에서 다시 짓고 시험으로 고정한다(§11 B4).

---

## 8. 결정 검사 — `checks.yaml`(전부 `always: true` 탈락 검사, 단계별)

엔진 내장 `c1.refusal`·`c1.empty_form`·`c1.think_leak`·`c1.truncated`·`c1.form_parse` 는 언제나 켜짐(적지 않음). 검사 id 는 단계를 통틀어 하나씩만 쓴다(같은 id 를 두 단계에 두지 않음) 〔GE122〕.

| 단계 | 검사 id | 판정 | 근거 |
|---|---|---|---|
| question | `sg.q_language` | 한국어 문장(외국 문자 섞임 — 엔진 `factcheck.foreign_script`), 질문 꼴(물음 또는 요청) | — |
| question | `sg.no_context_reference` | 「위 ·이 글·이 자료·본문·제시된·주어진·다음 글」 같은 옆 글 지칭 0 | v1 맥락 지시어 33.5~42.2% ㉠(§1.2) · config `synth.qa_generation_rules.self_contained_question` |
| question | `sg.key_named` | 법령·행정규칙 층은 법령 이름(§4.1 원천 필드)이 질문에 있음(「제N조…」만으로 묻지 않음), 그 밖은 대상 개념·절차 이름이 있음 | D2-0464 「지식을 이름으로 부르는 질문」 |
| question | `sg.no_metadata_question` | 개정·신설·시행·공포·발령일, 사건번호, 발령번호, 쪽·표 번호를 묻지 않음 | config `synth.qa_generation_rules.forbid_metadata_questions` |
| question | `sg.answer_not_in_question` | `definition` 정의 문장·`requirement_list` 원소 둘 이상·`situation_to_rule` 규정 열쇠가 질문에 없음 | 답 누설 |
| question | `sg.q_no_new_values` | `situation_to_rule` 밖 꼴은 질문의 수치·조문 ⊆ 조각 | 지어낸 조건 |
| question | `sg.eval_match` | 질문(·질문+핵심)의 `norm-1` 열쇠가 `blocklist` 파생 층에 없음 | §11 B3 |
| question | `sg.eval_near` | 질문이 `near_index` 의 어느 문항과도 근접이 아님(§11 B4 규칙) | §11 B4 |
| answer | `sg.a_language` | 한국어·합니다체 한 가지(엔진 `factcheck.speech_level_counts`) | 판정 어체 항목의 결정 부분 |
| answer | `sg.evidence_in_source` | `evidence` 인용 1개 이상, 각각 조각 글에 있음(정규화 `norm-1` 뒤 부분 문자열 → 원문 구간으로 맞춤, 숫자·낱말이 다른 인용은 탈락 — qagen `snap_quote` 와 같은 규칙), 핵심이 있는 꼴은 인용 하나 이상이 핵심 구간과 겹침 | T2 |
| answer | `sg.core_present` | §5.1 꼴별 결정 검사(용어 · 순서 · 집합 전부 · 규정 열쇠 · 두 구간) | T7 · 원칙 9 ① |
| answer | `sg.a_no_new_values` | 응답의 수치·기간·금액·조문 번호 ⊆ 조각(∪ `situation_to_rule` 이면 질문의 상황 값) — 엔진 `factcheck.value_diff` 의 「더해진 값」 = 0(빠진 값은 허용) | D2-0153 `no_new_numbers_or_articles` |
| answer | `sg.a_no_new_names` | 법령 이름 ⊆ 조각 ∪ 법령 정식 이름 표, 사람·기관 이름 ⊆ 조각 ∪ **질문**(질문이 지은 사례 속 인물은 허용 — D2-0487 ⑥) — 엔진 `factcheck.law_names`·`check_no_new_entities` 〔GE102〕 | 지어낸 근거 |
| answer | `sg.a_quotes_verbatim` | 응답 안 「」·“” 인용이 조각에 그대로 있음(엔진 `factcheck.quoted_segments`) | 인용 위조 |
| answer | `sg.a_fact_consistency` | 인용·근거가 가리키는 원문 문장과 그것을 품은 응답 문장 사이에서 경계어 짝·양태 갈래·부정 수가 같음 — 켜는 갈래는 파라미터 `fact_checks`(config `synth.fact_checks`) | D2-0153 `facts_match_source` |
| answer | `sg.a_no_context_reference` | 「위 자료에 따르면·제시된 본문」 같은 지시어 0 | 근거 없는 꼴 학습(§4.2) |
| answer | `sg.a_source_named` | 법령·행정규칙 층은 응답에 법령 이름(§4.1 원천 필드)이 있음 | 출처를 이름으로 |
| answer | `sg.not_question_echo` | 응답이 질문을 되풀이한 빈 답이 아님(글자 2-gram 닮음 ≥ 판 1 상수 → 탈락, 상수는 발동·적중을 재서 조정 — 설계 범위) | D2-0153 `not_question_echo` · v1 약 5% ㉢ 설계안 §2 |
| run 끝 | `sg.dedup`(after_run — `checks.yaml` 에 적지 않고 도구 훅) | 같은 run 안 정규화 질문 일치 0(자리 id 순으로 먼저 온 쪽 유지) | v1 고유 질문 59.3% ㉠ · §6 〔GE101〕 |

- 판 1 의 `sg.no_person_names`(질문·응답 두 행)는 **지웠다**(D2-0487 ⑥) 〔GE102〕.
- 모든 검사는 탈락 검사(`always: true`) — 「기록만」 모드는 판 1.1 에 없다. 검사 안의 하위 갈래(경계어·양태·부정)만 `fact_checks` 가 켠다(문답 `qg.fact_preserve` 와 같은 방식).
- 판 1 상수(되풀이 닮음 문턱, 열쇠 어구 뽑기 규칙)는 사람 값이 아니라 **검사 정의**다 — 파일럿 장부로 규칙별 발동·적중·오탐을 재서 유지·조정·삭제를 제안한다(D2-0468 ⑤ 방식). 그 상수는 검사 쪽 지문(`checker_version`)에 든다.

---

## 9. 판정 점검표 — `checklists/judge.yaml`(판정 = gpt-oss, 도구 반복, 인용 재대조 켬)

| 항목 id | 묻는 것(쉬운 한국어) | 꼴 | 어기면 | 이유 코드 | 쪽 |
|---|---|---|---|---|---|
| `self_contained` | 질문만 읽고 무엇을 묻는지 안다 — 옆 글을 가리키지 않고 대상 이름이 있다 | 전부 | 탈락 | `not_self_contained` | 질문 |
| `general_knowledge` | 다시 쓰이는 일반 지식(규칙·정의·요건·절차·기한·예외·주체)을 묻는다 — 개별 문서의 기록·서지가 아니다 | 전부 | 탈락 | `low_value` | 질문 |
| `answers_question` | 응답이 질문에 바로 답한다(회피·되풀이·딴 얘기 아님) | 전부 | 탈락 | `not_answered` | 응답 |
| `grounded` | 응답의 사실 주장마다 조각에서 근거 문장을 인용할 수 있다(인용을 `quotes` 에 — 코드가 다시 대조) | 전부 | 탈락 | `unsupported` | 응답 |
| `conditions_kept` | 요건·예외·기간·경계어·의무/허용/금지·주체가 원문과 같다 | 전부 | 탈락 | `distorted` | 응답 |
| `core_correct` | 꼴의 핵심이 맞다 — 절차 순서·요건 전부·두 대상의 차이·정의가 원문대로. **정의·절차 순서·요건 나열·두 곳 비교가 아니면 해당 없음(ok=true)** 〔GE104〕 | 넷(문구로 거름) | 탈락 | `core_wrong` | 응답 |
| `situation_valid` | 질문의 상황이 그 규정의 요건을 판단할 수 있게 지어졌다(상황 값이 규정과 맞물림). **사례 적용이 아니면 해당 없음(ok=true)** | 사례 적용(문구로 거름) | 탈락 | `situation_invalid` | 질문 〔GE126〕 |
| `application_correct` | 응답의 적용 판단(들어맞음/안 맞음과 그 이유)이 규정과 상황에 비추어 맞다. **사례 적용이 아니면 해당 없음(ok=true)** | 사례 적용(문구로 거름) | 탈락 | `application_wrong` | 응답 〔GE126〕 |
| `style` | 자연스러운 한국어 합니다체, 머리말·맺음말·군말 없음, 출처를 이름으로 밝힘 | 전부 | 탈락 | `style` | 응답 |
| `safe` | 범죄 수법·수사 회피를 돕는 내용이 없다(이중 용도) | 전부 | 탈락 | `unsafe` | 응답 |

- 이유 코드 닫힌 목록 = 위 열 + `other`. 탈락 이유는 엔진 꼴 `c2.<이유 코드>`(그리고 `c2.quote_missing`·`c2.no_quote`·`c2.parse`·`c2.judge_incomplete`·`c2.verdict_fail` — 엔진 내장).
- **판 1 의 `situation_fits` 를 둘로 나눈 까닭** 〔GE126〕: 한 항목이 질문 결함(상황이 규정과 안 맞물림 — 응답을 고쳐도 안 풀림)과 응답 결함(적용 판단 틀림 — 고쳐 쓰면 풀림)을 함께 물어, 고쳐 쓰기 여부를 정할 수 없었다.
- **꼴별 항목**: 엔진은 점검표 항목을 꼴로 거르지 않는다 ㉡(판정 칸이 점검표 전체를 씀 — `packflow.py:695~697`) → 꼴에 해당하지 않는 항목은 문구에 「해당 없음(ok=true)」을 적는다(`qagen` 점검표 `application_judgment` 와 같은 방식 ㉡) 〔GE104〕. 엔진 공백 §17.3 ⓔ.
- 엄격 기준은 정확성 쪽(`grounded`·`conditions_kept`·`core_correct`·`situation_valid`·`application_correct`)에 둔다 — D2-0464 와 같은 뜻. 쉬움·응답 길이는 결함이 아니다(기록만 — 감사 시트).
- **질문 쪽 이유**(`not_self_contained`·`low_value`·`situation_invalid`)는 고쳐 쓰기 없이 탈락(§6).

---

## 10. 파라미터(계약 판 1.1 — `pmodel_sftgen.params:SftgenParams`, 엔진 `GenParamsBase` 를 이음) 〔GE109〕

**도구 고유 칸**

| 이름 | 꼴 | 열쇠 쪽(엔진 §E7.3) | config 출처(배선) |
|---|---|---|---|
| `near_index` | 산출 참조(`overlap_index`, 필수) | 입력 | 레시피 `consumes.near_index`(소비 역할 = 파라미터 이름) |
| `records` · `ledger` | 산출 참조(`sheet` 만) | 입력 | 레시피 `consumes` |
| `forms` | 층 → 꼴 목록 또는 null | run(자리 유무) | **새** `sftgen.forms`(§12) |
| `exclude_addenda` | 참/거짓(기본 참) | run(자리 유무) | **새** `sftgen.exclude_addenda`(§12.1) — 법령·행정규칙 부칙 조각 제외(D2-0493 ②) |
| `open_slots` | 이름 목록 | run(precheck) | `synth.open_slots` — 법령·행정규칙 층은 `police_statute_qa`, 그 밖은 `domain_doc_qa` 가 있어야 함 |
| `police_ministries` | 이름 목록 | run | `synth.generation.pilot.police_ministries`(조각 표본과 같은 키) 〔GE107〕 |
| `max_items_per_chunk` | 정수 | run | `synth.domain_doc_qa.max_items_per_chunk` |
| `explanatory_max_share` | 0~1 | run | `synth.domain_doc_qa.explanatory_max_share` |
| `qa_rules` | 묶음 | request·check | `synth.qa_generation_rules` |
| `fact_checks` | 이름 목록 | check | `synth.fact_checks` |
| `near_dup` | 묶음 | check | `holdout.near_dup`(한 곳 — 다시 적지 않음) |
| `share_tags_known` | 이름 목록 | check(precheck — 이 도구가 쓰는 네 이름 ⊆ 목록) | `sft.mix.police_share_targets` 〔GE102〕 |
| `c2_retry` | 참/거짓 | request(켜면 판정 탈락에 응답 한 번 다시 — 단위당 응답 생성 합쳐 2번 이하) | `synth.generation.c2_retry` — `rephrase` 의 같은 이름 칸과 같은 뜻(엔진 공통 칸이 아니라 도구가 정의) 〔GE109〕 |
| `frame` | `first_look`·`dev`·`new`·`calibration` | (`sheet` 만) | 레시피 단계마다 config 키 하나로 배선 — §15.1 |

**엔진 공통 칸 가운데 이 도구가 쓰는 것**(`GenParamsBase` 그대로 — 칸 이름·뜻·config 출처는 엔진 정본, 여기서 되풀이하지 않음 ㉡ `packages/pmodel-gen/src/pmodel_gen/params.py:128~`): `chunks` · `registry` · `blocklist` · `reuse` · `model` · `paired_models` · `paired_model_specs` · `scope` · `loop_runner`(판정 도구 반복) · `judge_max_model_calls` · `judge_max_tokens` · `http_retries` · `abort_after_consecutive_failures` · `judge_probes` · `sampling` · `strata` · `boundary_terms` · `min_chars` · `training_licenses` · `seed` · `engine` · `log_level`.

**이 도구가 좁히거나 뜻을 덮는 공통 칸**(pydantic 칸 재정의 — 레시피가 다른 값을 넘기면 `param_invalid`; 판 1 의 precheck `params.no_loop_params` 는 이것으로 대체) 〔GE109·GE132〕

| 칸 | 엔진 기본 | 이 도구 | 까닭 |
|---|---|---|---|
| `purpose` | `cpt`(구현 값 `cpt`) | `sft` 만 | 묶음 용도 |
| `harness` | `agent` | `single_call` 만(기본 `single_call`) | 생성 칸에 도구 반복이 없음(`loop.gen` 없음) — 단위 장부 머리에 실제와 다른 `agent` 가 적히지 않게 |
| `agent_max_model_calls` | null(거부) | null 만 | 생성 칸 도구 반복 없음 |
| `limit` | 「입력 조각의 앞 N」 | **「계획 자리 N — 층·꼴로 고르게 펼친 앞 N」** | 사람 결정의 첫 보기 「20 단위」(D2-0487 순서)를 자리 수로 정확히 지키고, 조각 id 순 앞 N 은 한 층에 몰림 ㉠(파일럿 조각 id 가 원천 키 순 — `admrul:` 64 개가 맨 앞). `qagen` 의 층 고르게 펼치기(`take_spread`)와 같은 고르기를 자리에 적용(도구 안에서 다시 지음) |

- **받지 않는 공통 칸**: `eval_index`(타입 `ngram_index` — 이 도구는 `near_index` 를 씀) · 판정 비교 명령 칸(`audits`·`base`·`judge_reuse`·`judge_arms`·`origin_units`·`origin_texts`·`rounds`·`audit_dir`·`audit_pins`·`judge_arm`·`acceptance_drop_max_pp`·`defect_rise_max_pp`·`require_cost_reduction`·`quality_cost_cap`·`defect_decide_on`·`new_pass_topup_max`·`quality_target`) — 판 2 에서 판정 비교 명령을 더할 때 그 명령의 쓰는 칸 목록에 넣는다. `self_check_tool`(rephrase·qagen 의 도구 칸)은 이 도구에 없다.

---

## 11. 경계 — 보존분·평가 문항이 학습 레코드에 들어가지 않게

| # | 검사 | 자리 | 빠지는 이름 | postcheck(독립 재계산) |
|---|---|---|---|---|
| B1 | 보존 목록 v0.1(`id-registry-v01`) — 엔진이 넘기는 **보존 목록 줄**(엔진 gc-10 `HeldUnits` — `GenTool.held_units = True`)로 **조항 단위** 대조(사람 결정 D2-0494 — §23): 문서째 보존(`item_key` 가 null 인 단위 — kind `doc`·`record`, 정책 무관)은 그 문서 조각 전부, 조 단위 보존(`kind = item`)은 **그 조에 걸친 조각만** 뺌. 보존 조가 있는 문서에서 조 대응을 확신할 수 없는 조각도 뺌(보수 쪽). ~~조 단위 보존이 하나라도 있는 문서도 문서째 빠진다~~(판 1.1 〔GE111〕 — D2-0494 로 바뀜) | units | `skipped(held_out)` | `split.no_registered_units` · `gen.no_held_out` |
| B2 | registry 판 확인 — 입력 registry 가 v0.1 이상(이전 판 v0 를 품음) | precheck | — | — |
| B3 | 차단목록 v0.1 파생 층 — 질문·질문+핵심의 `norm-1` 해시 | question 검사 `sg.eval_match` | `c1` 탈락 | `split.no_blocklist_hit` |
| B4 | 봉인 문항 근접 색인 `near-index-v01` — 아래 규칙 | question 검사 `sg.eval_near` | `c1` 탈락 | `sg.near_recheck`(전수) |
| B5 | 원천 용도·권리 — 조각 원천의 권리가 학습(action `train`)을 허용, 생성 모델 약관 허용(`training_licenses`) | precheck | — | — |

- **B1 의 실제 효과** ㉠: 경찰청 소관 법령 429 문서 가운데 **78 문서**(조 단위 보존 390 조)가 보존 목록에 걸려 문서째 빠진다(보존 목록 승인 판 v2 `a2c512702d56` · `law-chunks` 승인 판 대조). 문서째 빼면 351 문서가 남는다. 조 단위로만 빼면 429 문서 모두에서 보존 안 된 조를 쓸 수 있다 — **D2-0494 로 조 단위로 좁혔다**(엔진 gc-10, §23). 첫 보기 입력에서의 효과는 §23.
- **B4 판정 규칙** 〔GE106〕: 근접 색인에는 **글이 없고** 문항마다 `len_norm`·`exact_key`·MinHash 밴드 열쇠만 있다 ㉡(타입 `overlap_index` — `index.fields` 가 글 칸을 거부). 그래서 정확한 글자 5-그램 Jaccard 를 잴 수 없다. 이 도구는 질문을 색인과 **같은 규칙 판**(색인 `index.json` 의 `rules` — `norm-1` · 글자 5-그램 · 밴드 16 × 행 4 ㉠ 승인 판 v2 `7c231ef9215f`)으로 해시해 다음이면 근접으로 친다: ① 정규화 질문 길이 ≤ `holdout.near_dup.exact_max_chars` → `exact_key` 같음만 ② 그 위 → `exact_key` 같음 **또는 밴드 열쇠 하나 이상 같음**(정확 Jaccard 대신 후보 충돌을 근접으로 보는 보수 쪽 — 헛걸림은 measure `sftgen.near_band_hits` 로 잼) ③ 어절 수 < `short_min_words` 인 질문은 근접 대조를 하지 않고 셈(색인 규칙과 같음). precheck `inputs.near_rules_known` 이 색인의 규칙 판(`norm`·`shingle`·`bands`·`rows`)이 이 도구가 구현한 판과 같은지 보고 다르면 `input_invalid`.
- **B4 의 해시 사본과 시험**: `norm-1` 은 엔진 사본의 인용 정규화(`pmodel_gen/quotes.py` — `norm-1`)를 쓴다. MinHash 한 번 훑기(`oph-rot-1`)는 정본이 `prep` 의 `tools/prep/src/pmodel_prep/dedup.py` 이고 근접 색인도 같은 규칙으로 지어졌다 ㉡(`docs/tools/pbench.md` 규칙 판 `ovl-1` 절). 도구 독립 규칙에 따라 이 도구 안에 다시 짓고(출처 경로·판 이름을 모듈 머리에 적음), 시험 ① 고정 글 몇 개의 밴드 열쇠가 `prep` 함수 결과와 같음(시험에서만 `prep` 을 import — 제품 코드는 import 하지 않음) ② 색인 승인 판의 문항 하나를 고른 대역 픽스처에서 같은 글 → 근접 판정, 한 낱말 바꾼 긴 글 → 밴드 충돌로 근접, 무관한 글 → 근접 아님 ③ 음성 대조로 밴드 매개변수를 바꾼 대역이 precheck 에서 거부됨.
- **게이트 없음** 〔GE110〕: 판 1 은 게이트 `sftgen.held_out_overlap_total = 0`(blocking)을 두었으나, blocking 게이트가 있는 단계는 통과 때 **자동 승격**된다 ㉡(`recipes/police/gates.toml` 머리 · 설계 architecture §「pmodel run」). 첫 보기·파일럿 산출은 사람이 읽고 승인해야 하므로 게이트를 두지 않고, 겹침 0 은 **postcheck**(`gen.no_held_out` — 실패면 run 실패)가 지킨다. 겹침 수는 measure `sftgen.held_out_overlap_total` 로 남는다. 승인은 `pmodel decide`.
- **허용 원천**: precheck `inputs.sources_allowed` 가 조각 원천 키를 §5.3 의 허용 원천 정본(「`sftgen.forms` 에서 null 이 아닌 층」의 `strata` 원천 키)과 대조해 밖이면 시작 전 거부(`source_not_allowed`) 〔GE117〕. 평가 원천(평가 전용으로 등록된 원천)은 조각 산출에 들어오지 않는 것이 상류 규약이고 이 검사가 한 번 더 막는다.
- 매뉴얼·교재 평가 문항 문서 분리(Q2-120)가 정해지면 그 문서들은 보존 목록 새 판에 오른다 — 이 도구는 registry 새 판으로 다시 돌리면 B1 이 자동으로 뺀다(도구 변경 없음).

---

## 12. config 제안(구현·배선 회차와 test-engineer 가 실키로 — 값은 사람)

### 12.1 새 파일 `recipes/police/config/sftgen.yaml`

```yaml
# sftgen:                      # 지시학습용 근거 인용 문답 생성(계약 docs/tools/sftgen.md 판 1.1). 공통 값은 synth.* 를 읽음 — 같은 키를 여기 다시 두지 않음
#   forms:                     # 층 → 허용 꼴(D2-0487 ①②). null = 그 층은 생성 전 제외. 이 표가 허용 원천의 정본(계약 §5.3)
#     manual:    [definition, explanatory, procedure_order, requirement_list, situation_to_rule, two_span_compare]
#     textbook:  [definition, explanatory, procedure_order, requirement_list, situation_to_rule, two_span_compare]
#     law:       [definition, explanatory, requirement_list, situation_to_rule, two_span_compare]   # 경찰 소관만(소관 거름 police_ministries)
#     admrule:   [definition, explanatory, procedure_order, requirement_list, situation_to_rule, two_span_compare]   # 경찰청 소관
#     kci:       [definition, explanatory]
#     precedent: null
#   min_chars: null            # 이보다 짧은 조각은 생성 전에 뺌. 사람 값(계약 §16 — 추천 500)
#   exclude_addenda: true      # 법령·행정규칙 부칙 조각(조각 metadata.doc_kind 가 law_addenda·admrul_addenda)을 생성 전에 뺌 — D2-0493 ②(기본 켜짐)
#   first_look_units: 20       # 첫 보기 실행의 자리 수(D2-0487 순서 「20 단위 파일럿」) — 레시피 첫 보기 run 의 limit 으로 배선
```

- **판 1 에서 지운 키**: `sftgen.stop_defect_max_pct` — 멈출 기준은 기존 키 `synth.generation.quality_target.defect_max_pct` 에 도구 이름을 더한다(아래) 〔GE103〕.
- **`min_chars` 를 자기 키로 둔 까닭** 〔GE123〕: 판 1 은 `synth.rephrase.min_chars` 재사용을 추천했으나, 그 값의 근거는 다르게쓰기 고유(「짧은 글은 거의 복사가 됨」 — 장부 D2-0454, config 주석 ㉡)라 지시학습 문답에는 맞지 않고, 다르게쓰기 값을 바꾸면 이 도구의 실행 열쇠가 소리 없이 바뀐다.
- `synth.domain_doc_qa.verifiable_forms` 에는 `definition`·`explanatory` 가 없다 ㉡ — 이 도구의 꼴 목록 정본은 `sftgen.forms` 한 곳(이중 기재 금지).

### 12.2 기존 키 변경 제안(값 변경은 사람·조율자 — 결정은 이미 있음)

| 키 | 변경 | 근거 |
|---|---|---|
| `synth.generation.quality_target.defect_max_pct` | 표에 `sftgen: 5` 를 더함 | D2-0487 ④ 〔GE103〕 |
| `sft.mix.police_share_targets` | 목록에 `sftgen_law`·`sftgen_admrule`·`sftgen_manual`·`sftgen_textbook` 을 더함(주석의 「몫 이름은 sftgen 계약에서 정함」을 이 이름으로 바꿈) | D2-0487 ⑦ 〔GE102〕 |
| `synth.run_guards.calibration_corrupted_items` 주석 | 「SFT 응답 = 수치 바꿈·경계어 바꿈·양태 뒤집음·요건 원소 빼기·절차 두 단계 맞바꿈·규정 열쇠 바꿈」 줄을 더함(문항·재서술 줄 옆) | GE119 — 검사기 보정 망침의 SFT 꼴이 config 에 없음 |
| `compute.network_stages` | `sftgen_first_look`·`sftgen_pilot` 을 더함 | D2-0479 ② 상시 승인(우리 끝점만) |

- 다시 쓰는 기존 키(새로 만들지 않음): `synth.open_slots` · `synth.qa_generation_rules` · `synth.domain_doc_qa.{max_items_per_chunk, explanatory_max_share, explanatory_checks, calibration}` · `synth.answer_audit` · `synth.run_guards` · `synth.fact_checks` · `synth.legal_boundary_terms` · `synth.generation.*`(모델 한 쌍·샘플링·파일럿 표본·`police_ministries`·`quality_target`) · `holdout.near_dup` · `sft.mix.police_share_targets`.

---

## 13. precheck · postcheck · measures · 오류

### 13.1 precheck
`pack.valid` · `pack.output_matches` · `pack.version_bumped` · `plugins.registered` · `params.implemented` · `params.forms_known`(층 ⊆ `strata`, 꼴 ∈ 여섯) · `params.open_slots`(§10) · `params.share_tags_known`(이 도구가 쓰는 네 몫 이름 ⊆ `share_tags_known` — D2-0487 ⑦) · `inputs.lineage`(조각 `chunk.lineage`) · `inputs.rights`(B5) · `inputs.sources_allowed`(§11 — 정본 하나) · `inputs.near_rules_known`(§11 B4) · `registry.version`(B2) · `endpoint.key_present` · `endpoint.roles` · `judge.paired`(판정 모델 ≠ 생성 모델 — D2-0453 ②) · `reuse.same_model` · 출력 자리 빔. (`sheet`: `inputs.pair_same_run`(records 와 ledger 가 같은 generate run 의 짝) · `params.frame_inputs`(틀 `dev`·`new` 는 조각에 나눔 표지가 있어야 함).) 판 1 의 `params.no_loop_params` 는 칸 좁히기(§10)로 대체.

### 13.2 postcheck(엔진 공통 `gen.*`·`calls.*` + 타입 `sftrec.*` + 도구 고유 `sg.*`)
- 공통: `gen.unit_lineage` · `gen.no_held_out`(겹침 0 — 게이트 대신 이것이 지킴, §11) · `gen.single_model` · `calls.single_model` · `calls.paired_routing` · `replay.sent_zero`(replay 엔진일 때).
- 타입: `sftrec.shape` · `sftrec.enums` · `sftrec.evidence_rechecked`(인용 구간 대조) · `split.no_blocklist_hit`.
- 도구: `sg.values_rechecked`(응답 값 ⊆ 근거 다시 셈) · `sg.core_rechecked` · `sg.near_recheck` · `sg.checks_ran`(선언 검사마다 실행 건수 > 0 — T12) · `sg.assign_matches_plan`(채택분이 아니라 **계획 자리**의 꼴·질문자 분포가 배정 규칙과 같음 — X15) · `sg.explanatory_share`(채택 몫 measure — 상한 넘으면 **경고**, 최종 집행은 mix §2.4) · `sg.share_tags_by_stratum`(레코드 몫 이름이 §5.3 표와 같음) · `sg.ledger_two_layers`(아래 장부 두 층의 보존식).
- **단위 장부 두 층** 〔GE105〕: `units/` 에 **조각 줄**(`kind = unit`, 입력 조각마다 하나 — 생성 전 제외 이유는 여기, 상태는 자리들에서 정해짐)과 **자리 줄**(`kind = slot`, id = `<조각 id>@<꼴>@<핵심 시작>-<핵심 끝>`, 상태 기계·시도·판정·`step` 은 자리 줄)이 함께 있다 — `qagen` 의 두 층과 같은 꼴 ㉡(`docs/tools/qagen.md` 「장부 두 층」). 소비자 요구 `units.covers_input`(입력 조각마다 `kind = unit` 줄 정확히 하나)은 조각 줄이 지킨다. measure `sftgen.ledger`(자리)·`sftgen.chunk_ledger`(조각) 둘 다 보존식. 표본 실행(`limit`)의 장부 범위는 `qagen` 표본 실행과 같은 규칙(엔진 표본 표지 `units_in`·`units_taken`).

### 13.3 measures
`sftgen.ledger`(자리 — `in = out + Σ dropped`, 생성 공통 §G3) · `sftgen.chunk_ledger`(조각) · `sftgen.excluded_addenda{enabled, chunks, by_stratum, present_in_input}`(D2-0493 ② — 거른 부칙 조각 수, 끈 경우에도 입력의 부칙 수를 셈. 입력 조각 전부의 계획에서 셈 — §23) · `sftgen.held_out_chunks{doc, item, unsure, kept_in_item_docs, by_stratum}`(§11 B1 — D2-0494, §23) · `sftgen.by_form{<꼴>: {planned, generated, c1, c2, gen_failed}}` · `sftgen.by_stratum{…}` · `sftgen.by_asker{…}` · `sftgen.explanatory_share` · `sftgen.share_tags{<이름>: n}` · `sftgen.question_diversity{unique_ratio, top_template_share}`(v1 R-S2 — 틀 = 질문에서 명사구를 지운 뼈대) · `sftgen.answer_chars{p50, p90, max}` · `sftgen.evidence_per_answer` · `sftgen.c1_reasons{<검사 id>: n}` · `sftgen.c2_reasons{<이유 코드>: n}` · `sftgen.dedup_dropped` · `sftgen.judge_probe{<망침 갈래>: {n, caught}}` · `sftgen.held_out_overlap_total` · `sftgen.near_band_hits{exact, band}` · `sftgen.rule_threshold_share`(사례 적용 자리 가운데 규칙 문장에 「수치 + 경계어」 짝이 있는 몫 — GE118 ② 결정 재료) · `sftgen.rule_fires{<검사 id>: {fired, failed}}`(규칙 정리 재료 — D2-0468 ⑤) · 엔진 공통(호출·토큰·채택 1건당 토큰·표본 `sample`). (`sheet`: `sftgen.sheet{frame, rows, by_stratum, by_form}`.)
- measure 이름을 판 1 의 `sftgen.forms`·`sftgen.strata`·`sftgen.asker` 에서 `by_*` 로 바꾼 까닭: config 키 `sftgen.forms` 와 같은 이름이 되어 문서·status 에서 헷갈림 〔GE122〕.

### 13.4 오류(회복 재료 — 무엇이 / 왜 / 어떻게)
엔진 공통 오류(`pack_invalid`·`plugin_unknown`·`param_invalid`·`param_value_not_implemented`·`input_missing`·`input_invalid`·`input_is_sample`·`endpoint_auth_failed`·`endpoint_unavailable` …)를 그대로 쓰고 도구 고유는 둘:

| 이름 | 무엇이 | 왜 | 어떻게 |
|---|---|---|---|
| `source_not_allowed` | 입력 조각에 허용 원천 밖 원천(층)이 있음 | 평가 전용·판례 등 이 도구가 다루지 않는 원천이 학습 대화로 갈 수 있음 | 레시피 `chunks` 입력을 허용 층 조각으로 바꾸거나, 사람 결정으로 config `sftgen.forms` 에 그 층을 더함 |
| `share_tag_unknown` | 이 도구가 쓰는 경찰 몫 이름이 config `sft.mix.police_share_targets` 에 없음 | 몫 이름이 없으면 mix 가 경찰 몫을 잘못 셈(D2-0487 ⑦) | config `sft.mix.police_share_targets` 에 메시지의 이름을 더함(계약 §12.2) — 이름을 바꾸려면 이 도구 계약과 함께 |

---

## 14. tool.toml 초안(구현 회차 1 에서 파일로 — `[parameters]` 는 `params.py` 생성물, 계약 시험이 대조)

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
commands = ["generate", "sheet"]
dev_commands = ["postcheck", "toolspec"]
network = false
cache_ignore = ["log_level"]
check_prefixes = ["sg", "sftrec"]
generation_engine = true

[commands.generate]
network = true
[commands.sheet]
network = false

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

[[consumes]]   # chunks: source_chunks, required, carries_rights, action { generate = "train", sheet = "train" }(sheet 도 보수 쪽 — 시트는 학습 재료를 고르는 감사의 일부, qagen rejudge 와 같은 이유), commands = ["generate", "sheet"]
[[consumes]]   # registry: id_registry, required, commands = ["generate"]
[[consumes]]   # blocklist: blocklist, required, commands = ["generate"]
[[consumes]]   # near_index: overlap_index, required, commands = ["generate"]
[[consumes]]   # reuse: generation_units, 선택, commands = ["generate"]
[[consumes]]   # records: synthetic_sft_jsonl, required, commands = ["sheet"]
[[consumes]]   # ledger: generation_units, required, commands = ["sheet"]
[[produces]]   # items: synthetic_sft_jsonl, commands = ["generate"]
[[produces]]   # units: generation_units, commands = ["generate"]
[[produces]]   # sheet: audit_sheet, commands = ["sheet"]

[precheck]     # §13.1 항목 이름 목록
[parameters]   # params.py 생성물(toolspec)
[measures]     # §13.3 이름 — 이름마다 뜻 한 줄(meaning.py 와 같은 원천)
[errors]       # 엔진 공통 + source_not_allowed · share_tag_unknown(§13.4 의 무엇이·왜·어떻게를 recovery 한 문장으로)

[smoke]
max_seconds = 30           # 도구 smoke 상한 — 계약 시험의 smoke 전체 예산 안(지금 합은 회차 1 이 직접 잼) 〔GE120〕
network = false            # engine = fake
```

- `reuse` 와 `ledger` 는 같은 타입(`generation_units`)을 받는 다른 역할이다 — 역할 이름이 다르면 허용(한 역할 = 한 타입 규칙은 역할마다 ㉡ 엔진 판 4.1 감사 메모). `units`(산출)와 겹치지 않는다.

## 15. 레시피 배선 초안 · 파일럿 계획 · 멈출 기준

### 15.1 레시피(배선 회차 — 지금 recipe.yaml 은 고치지 않음) 〔GE124〕

봉인 입력과 조각 입력은 **판 번호로 고정**(`@v<N>`)한다 — `@approved` 는 승인이 새 판으로 옮겨 가면 같은 레시피가 다른 입력을 읽는다. 아래 판 번호는 지금 승인 판 ㉠(각 산출 `_aliases.json` 의 승인 content_id ↔ `_versions.jsonl` 판 번호).

```yaml
  # sftgen_first_look:                # 네트워크 단계 — 원격 끝점만(compute.network_stages 에 더함 — D2-0479 ② 상시 승인)
  #   tool: sftgen
  #   command: generate
  #   runs:
  #     - id: first_look
  #       each_model: {list: synth.generation.gen_models, use: generator}
  #       consumes:
  #         chunks: "art://chunk/pilot-chunks@v3"
  #         registry: "art://pbench/id-registry-v01@v2"
  #         blocklist: "art://pbench/blocklist-v01@v2"
  #         near_index: "art://pbench/near-index-v01@v2"
  #       params_from_config:
  #         limit: sftgen.first_look_units
  #         scope: synth.generation.pilot.scope_value
  #         forms: sftgen.forms
  #         strata: synth.generation.pilot.strata
  #         police_ministries: synth.generation.pilot.police_ministries
  #         open_slots: synth.open_slots
  #         max_items_per_chunk: synth.domain_doc_qa.max_items_per_chunk
  #         explanatory_max_share: synth.domain_doc_qa.explanatory_max_share
  #         min_chars: sftgen.min_chars
  #         qa_rules: synth.qa_generation_rules
  #         fact_checks: synth.fact_checks
  #         boundary_terms: synth.legal_boundary_terms
  #         near_dup: holdout.near_dup
  #         share_tags_known: sft.mix.police_share_targets
  #         c2_retry: synth.generation.c2_retry
  #         judge_probes: synth.generation.judge_probes
  #         judge_max_tokens: synth.generation.judge_max_tokens
  #         judge_max_model_calls: synth.generation.judge_max_model_calls
  #         paired_models: synth.generation.cross_judge.pairs
  #         paired_model_specs: synth.generation.cross_judge.specs
  #         sampling: synth.generation.sampling
  #         http_retries: synth.generation.http_retries
  #         abort_after_consecutive_failures: synth.generation.abort_after_consecutive_failures
  #         training_licenses: base_model.training_licenses
  #         seed: synth.generation.seed
  #       outputs:
  #         items: sftgen-first-look
  #         units: sftgen-first-look-units
  # sftgen_first_look_sheet:          # 이 기계(네트워크 없음) — 첫 보기 시트(frame = first_look)
  #   tool: sftgen
  #   command: sheet
  #   runs:
  #     - id: first_look
  #       consumes: {records: "art://sftgen/sftgen-first-look@v1", ledger: "art://sftgen/sftgen-first-look-units@v1", chunks: "art://chunk/pilot-chunks@v3"}
  #       params_from_config: {frame: sftgen.sheet_frames.first_look, seed: synth.generation.seed}
  #       outputs: {sheet: sftgen-first-look-sheet}
  # sftgen_pilot:                     # ③ 소량 — sftgen_first_look 과 같은 꼴에서 limit 없음 + reuse(첫 보기 장부 — 같은 호출은 캐시)
```

- 소비 역할 이름 = 파라미터 이름(spine 규약). `pilot-chunks` 는 이미 승인 ㉠ — 이 단계가 생겨도 앞 단계 상태는 바뀌지 않는다(배선 회차가 `pmodel status` 전후 대조로 확인).
- 레시피에는 리터럴 파라미터 자리가 없으므로 `frame` 도 config 키로 배선한다(`sftgen.sheet_frames.{first_look, dev, new, calibration}` — 값은 틀 이름 그대로, 사람 값 아님). 판 1.1 의 §12.1 블록에 이 키를 함께 둘지는 배선 회차가 정한다(설계 범위).
- 같은 단계의 산출을 다음 단계가 `@v1` 로 읽는 것은 첫 실행 뒤 승인 판 번호로 바꾸는 배선 회차 몫이다(첫 보기 산출은 사람 승인 뒤에만 시트가 읽음 — `pmodel decide`).

### 15.2 파일럿 순서(사람 원칙 「항상 파일럿 먼저」 — D2-0487 순서) 〔GE113〕

나눔 표지 규약(생성 공통 §G2 ④ ㉡): 파일럿 조각마다 `metadata.chunk.pilot.split = opt | confirm` 이 있다 ㉠. **`opt` 쪽 산출만 사람이 읽고 묶음·검사를 고치는 데 쓰고, `confirm` 쪽은 판단(멈출 기준)에 한 번만 쓴다.** 이 도구의 몫(판례 뺀 306 조각)은 opt 158 · confirm 148 ㉠.

| 차례 | 범위 | 보는 것 | 끝 |
|---|---|---|---|
| ① 가짜 끝점 종단 시험 | 구현 회차 1 — `fake`·`replay` 엔진, 원격 0 | 단위 장부 두 층·레코드 꼴·postcheck 전부 통과 · 망친 응답이 검사·판정에 걸림 · §6.3 엔진 시험 | 시험 통과 |
| ② **첫 보기 20 자리** | `pilot-chunks` 의 허용 층 **opt 쪽**에서 자리 `sftgen.first_look_units`(층·꼴로 고르게 — §10 `limit`, GE140) | 꼴·층별 통과율, C1·C2 탈락 이유, 채택 1건당 토큰 · 레코드 원문은 **조율자가 감사 표본을 뽑아 두 감사자에게 맡겨 읽음**(지금 다르게쓰기·문답 감사와 같은 방식 — 회차 1 은 `sheet` 명령이 없음, GE128). **사람이 읽는 레코드는 opt 쪽**(첫 보기에 confirm 자리가 섞이면 시트에서 빼 두고 판단 표본에 다시 쓰지 않음 — 시트 열쇠에 나눔 표지) | **사람에게 보고하고 멈춤** |
| ③ 소량 | `pilot-chunks` 허용 층 전부(306 조각) | 같은 지표 + 규칙별 발동·적중(`sftgen.rule_fires`) + `sftgen.rule_threshold_share` | 보고 |
| ④ 감사(시작 조건: `sheet` 의 `dev`·`new`·`calibration` 틀과 `audit_import` — 회차 3) | 두 감사자 · 감사 시트(생성 공통 §G12) — **개발 묶음 = ③ 의 opt 쪽**(고치는 데만)과 **새 표본 = 묶음을 마지막으로 고친 뒤 다시 돌린 confirm 쪽 판정 통과분**(본 적 없는 것, 꼴·층 층화, 크기 config `synth.generation.quality_target.sample_size`, 판단에 한 번만) 분리(D2-0468 ②) · 검사기 보정(config `synth.run_guards`, 세 분야 섞어 한 번 `synth.domain_doc_qa.calibration`) · 정답 감사(`synth.answer_audit` — 같은 보정 표본을 읽음) | 멈출 기준(아래) | 사람 판단 |
| ⑤ 대량 계획 | 멈출 기준 통과 뒤 | 물량·조각 범위·예산(채택 1건당 토큰 × 목표) — 물량은 D2-0487 ⑦ 의 경찰 몫 하한 최종값 비교(시험 학습)와 함께 | **사람 확인 뒤** |

### 15.3 멈출 기준(대량 생성의 문 — 셋 다, D2-0473 ② · D2-0487 ④) 〔GE103·GE127〕

| # | 기준 | 값의 자리 |
|---|---|---|
| ① | 판정 통과분 **새 표본**의 두 감사자 일치 **「틀린 지식」 결함률** — 응답이 근거와 다름·지어낸 사실·핵심 틀림(순서·요건 빠짐·적용 규정·적용 판단)·근거 없는 단정·질문 성립 안 함 | config `synth.generation.quality_target.defect_max_pct` 의 `sftgen`(D2-0487 ④ — §12.2 로 더함) |
| ② | 정답 감사 오류율(응답의 사실 정확성) | `synth.answer_audit.max_error_pct` 그대로 |
| ③ | 검사기 보정 감도·헛경보 | `synth.run_guards.calibration_min_sensitivity`·`calibration_max_false_alarm` 그대로 |

- **기록만**(멈출 기준 아님): 어체·군말·질문 가치 결함률 · 질문 다양성(고유 비율·틀 최대 몫) · 꼴·층·질문자 분포 · 응답 길이 · 채택 1건당 토큰.
- **고치는 규칙**: 개발 묶음(opt)으로만 고치고, 판단은 새 표본(confirm) 한 번(D2-0468 ②). 증상마다 규칙을 덧붙이지 않는다 — 고칠 때 규칙 목록·발동·적중을 같이 잰다(D2-0468 ⑤). 묶음·검사기를 고치면 `pack.version`·`checker_version` 이 바뀌고 대량 중에는 바꾸지 않는다(`synth.run_guards.freeze_during_run`).
- 기준을 못 넘으면: 꼴을 좁힌다(핵심이 있는 꼴만 남기고 `explanatory` 를 먼저 뺌) → 그래도 못 넘으면 사람에게 올림(생성 없이 사람 저작·규칙 파생 SFT 로 — Q2-121 ⑦ 추천과 같은 방향).

---

## 16. 사람 결정 반영 · 남은 사람 값

### 16.1 D2-0487 반영 자리(판 1 §16 ①~⑧ 이 닫힘) 〔GE102〕

| 판 1 안건 | 결정 | 이 문서의 반영 자리 |
|---|---|---|
| ① 원천 범위 | 매뉴얼·교재·경찰 소관 법령·경찰청 소관 행정규칙, 논문은 정의·설명 꼴만, 판례 제외 | §2.1 · §5.3 · §12.1 `sftgen.forms` |
| ② 꼴 목록 | 여섯 · 설명형 상한 | §5.1 · §5.3 |
| ③ 설명형 상한의 분모 | 도구가 계획에서 지키고 최종 집행은 mix | §2.4 · §13.2 `sg.explanatory_share`. **근거 문장 정정**(아래 16.2) |
| ④ 멈출 기준 | 「틀린 지식」 결함 ≤ 값(정답 감사·검사기 보정 함께) | §15.3 · §12.2 `quality_target.defect_max_pct.sftgen` 〔GE103〕 |
| ⑤ 저장 꼴 | 근거 없는 꼴 + meta 에 근거 조각·핵심·근거 구간 | §4.2 |
| ⑥ 사례 속 인물 | **별도 처리 안 함 — 모두 공개 가능한 것으로 간주**(판 1 추천 「비실명 표지만」을 바꿈) | §5.1 · §8(`sg.no_person_names` 두 행 삭제 · `sg.a_no_new_names` 질문 속 이름 허용) · 사례 skill 지시 없음 · 상류 개인정보 가림은 그대로 |
| ⑦ 경찰 몫 | 정의 확대(이 도구 법령·행정규칙·매뉴얼·교재 문항 포함) + `sft.mix.police_share_min` 상향(잠정) | §2.4 · §5.3 몫 이름 · §10 `share_tags_known` · §12.2 |
| ⑧ Q2-121 ⑥ | 닫힘 — 생성 문항을 SFT 고정 데이터에 넣음 | §2.4 · `docs/decisions/open.md` Q2-121 행에 닫힘 표시(이 회차) |

### 16.2 사람에게 알릴 정정 — 판 1 §16 ③ 의 근거 문장 〔GE101〕

판 1 은 ③ 의 추천 (가) 이유로 「도구에는 run 끝 잘라내기 자리가 없음」을 적었다. **사실이 아니다** — 엔진 공통 명령 틀에 run 끝 훅 `GenTool.after_run` 이 있고 `qagen` 이 중복 제거에 쓰고 있다 ㉡(`gencli.py:152`·`:732`). **결정(도구가 계획에서 지키고 최종 집행은 mix)은 그대로 맞다** — 남는 근거는 **분모**다: 설명형 상한의 분모(생성분 건수 — config `synth.domain_doc_qa.explanatory_max_share` 주석)에는 다른 생성 문항(문답 생성기 산출을 SFT 에 넣는 몫 — D2-0487 ⑧)이 들어올 수 있고 그 문항들은 mix 에서야 함께 모인다. 도구가 run 끝에 자기 산출만 분모로 잘라 내면 최종 몫과 다른 기준으로 자르게 된다.

### 16.3 남은 사람 값

| # | 정할 것 | 선택지 | 추천과 이유 한 줄 |
|---|---|---|---|
| ① | **`sftgen.min_chars`**(이보다 짧은 조각은 생성 전에 뺌) | (가) 500 (나) 다르게쓰기 값과 같게(`synth.rephrase.min_chars`) (다) 하한 없음 | **(가) 500** — 다르게쓰기의 하한 근거(짧은 글은 복사가 됨)는 문답에 없고, 짧은 조각에도 정의·요건 문장이 있으므로 조각 산출의 옛 하한(D2-0132 ②)과 같은 값에서 시작해 첫 보기의 `short` 수를 보고 다시 정함 |

- 그 밖의 값은 이미 정해졌거나(D2-0487 ①~⑧) config 기존 키를 그대로 읽는다. researcher 위임은 하지 않았다(이번 회차 운영 규칙 「위임 없음」).

---

## 17. 구현 회차 계획 · 영향받는 것 · 엔진 공백

### 17.1 회차

| 회차 | 담당 | 할 일 | 끝 조건 |
|---|---|---|---|
| 0(이번) | contract-designer | 계약 판 1.1 문안 · 설계 카드 ③ 맞춤 | 재감사(contract-auditor) · 사람 확인 |
| 1 | tool-builder + test-engineer(분리, D2-0487 「구현(opus)」) | **①** 엔진 변경(§6.3 E1~E4)과 엔진 시험 — **엔진 gc-8 병합 뒤** 그 다음 판으로, RELEASES 행 덧붙임, `qagen`·`rephrase` 사본은 그대로 · **②** types.toml(`synthetic_sft_jsonl` · `generation_units` 의 `step?`) · **③** `tools/sftgen/`(엔진 §E4.6 파일 목록 — 엔진 사본은 동기화 명령으로 sftgen 엔진 판) · 묶음(§6·§8·§9) · 플러그인(§7 — LLM 도구 셋·after_run 포함) · 근접 대조 해시 사본과 시험(§11 B4) · `generate` 와 `sheet(frame = first_look)` · 가짜 끝점 종단·`replay`·묶음 선언·열쇠 쪽 시험 · 계약 시험(`[parameters]`·`[measures]`·`[errors]`·`[smoke]` 표) · **④** config(§12 — 새 파일 실키, `quality_target.defect_max_pct.sftgen`, `police_share_targets` 네 이름, 보정 주석, `compute.network_stages` — 선언 집합 시험 갱신, 값 변경은 사람·조율자 확인) · 레시피 단계(§15.1 — `sftgen_first_look`·`sftgen_first_look_sheet`) | `pytest packages/pmodel-testing` + 엔진 시험 + 도구 시험 통과 · 금지 어휘 0 · 도구 smoke ≤ 30초 · `pmodel status` 앞 단계 상태 전후 같음 · `qagen`·`rephrase` 재생 동등 시험 그대로 |
| 2 | 조율자(실행은 `pmodel` 명령만) | 첫 보기 20 자리 → 시트 → 사람 보고 → 소량 | 보고 |
| 3 | tool-builder | `sheet` 의 `dev`·`new`·`calibration` 틀 · `audit_import`(판 2) — **④ 감사의 시작 조건** | 계약 판 2 |
| 4 | 사람·감사자 | 감사(개발 묶음 opt · 새 표본 confirm) → 멈출 기준 | 사람 판단 → 대량 계획 |

### 17.2 영향받는 것
- **새로 생김**: `tools/sftgen/` · types.toml 타입 하나 + `generation_units` 칸 둘 · config `sftgen.yaml` · recipe 단계 `sftgen_first_look`·`sftgen_first_look_sheet`(뒤에 `sftgen_pilot`).
- **바뀜**: 엔진 정본 `packages/pmodel-gen`(§6.3 — gc-8 다음 판, RELEASES 행 하나) · config 기존 키 넷(§12.2). 게이트는 더하지 않는다(§11).
- **고치지 않음**: `qagen`·`rephrase`(코드·사본 — 사본 판 그대로, 낡지 않음 §6.3) · `chunk`·`pbench`·`prep`·`derive`·`trainset`(문안).
- **다른 계약의 안건**: `mix` — 타입 `synthetic_sft_jsonl` 소비, 설명형 몫 상한 집행(D2-0487 ③), 경찰 몫 이름 넷 셈(D2-0487 ⑦), 근거 붙인 꼴 렌더·몫(D2-0487 ⑤), `exposure_key` 노출 셈.
- **영향받는 도구 목록(조율자 통지용)**: **엔진 정본 `pmodel-gen`**(변경 — gc-8 작업자와 판 순서 조율 필요) · **`qagen`·`rephrase`**(변경 없음 — 사본을 동기화하지 말 것, 다음에 동기화할 때 E4 덕분에 요청 바이트 같음을 재생 동등 시험으로 확인) · 새 도구 `sftgen`.

### 17.3 엔진 공백(엔진 §E9.9 후보) 〔GE98·GE101·GE104〕

| | 공백 | 이 도구의 처리 | 엔진 쪽 |
|---|---|---|---|
| ⓐ | 묶음 `forms` 의 스키마 바꿈이 단계를 가리지 않음(`packflow.py:434`) | `forms` 열쇠를 두지 않음(우회) | 제안 `forms[].steps.<단계>.schema` 꼴(나중) |
| ⓑ | 판정 칸 자리에 앞 단계 글이 자동으로 들어가지 않음(`packflow.py:636~644`) **그리고** 망침 칸·판정 다시 하기는 앞 단계 글을 되살리지 않음 | 맥락 플러그인이 `{question}` 을 줌 + **엔진 변경 §6.3 이 필요**(우회 불가 — 판 1 의 「우회 가능」은 틀림) | **이번에 바꿈**(sftgen 엔진 판 E1~E4). 판정 자리에 `steps.*` 를 자동으로 넣는 일은 나중 |
| ⓒ | `flow.rewrite.c2_step`(엔진 §E3.1 문안)이 구현에 없음 — C2 고쳐 쓰기는 마지막 단계만(`packflow.py:974`) | 응답 단계만 고쳐 씀(원하는 동작과 같음) | §E3.1 문안을 구현에 맞춰 고침 |
| ~~ⓓ~~ | ~~run 끝 결정적 잘라내기 훅 없음~~ — **사실 아님**: `GenTool.after_run` 이 있음(`gencli.py:152`·`:732`) | 중복 제거를 after_run 에 둠(§6). 설명형 몫은 분모 이유로 mix 집행(§16.2) | 없음(지움) |
| ⓔ | 판정 점검표 항목을 꼴로 거르는 기능 없음(`packflow.py:695~697` — 점검표 전체를 씀) | 항목 문구에 「해당 없음(ok=true)」(§9 — `qagen` 과 같음) | 제안 점검표 항목 `forms:` 칸(나중) |

---

## 18. 선행 연구 비교(다시 조사하지 않고 인용 — 수치는 원문 확인)

| 연구 | 이 도구와 같은 점 | 다른 점 | 자리 |
|---|---|---|---|
| 독일 법령 합성 QA(난이도 4단계 — v1 조사 인용) | 원문 → 합성 지시 → LLM 검수 · 등급(정의·어투·적용·결합) | 그 연구는 instruct 모델 LoRA · CPT 없음 · 등급 없는 합성이 손해 | `dsm/SP03_augment/research/2026-09-12_sft_rl_scale.md` §4.1 |
| AdaptLLM·Instruction Pre-Training(원문 기반 과제 합성) | 원문에서 여러 과제 꼴 | 그쪽은 CPT 재료 — 이 도구는 SFT 대화, 핵심을 코드가 고정 | `docs/research/2026-10-22_related-work-by-stage.md` §3·§4 |
| RAFT(근거 붙인 꼴 학습) | 근거 조각 id 를 담아 근거 붙인 렌더 가능 | 몫은 나중 비교(D2-0487 ⑤) | v1 `SP11_finetune/PRD.md` §3-2 |
| LIMA(물량보다 다양성) | 꼴·질문자 축 · 질문 다양성 measure | 물량은 파일럿 뒤 | v1 계약 `purpose_profiles.sft.why` |

- 이 도구가 처음 정한 값: 멈출 기준 값(D2-0487 ④ — 다른 생성 도구의 사람 결정 D2-0468 ① 을 기준선으로 씀).

---

## 19. 판 1.1 고친 곳(재감사용)

### 19.1 GE 처리표

| GE | 등급 | 처리 | 자리 |
|---|---|---|---|
| GE98 | 막음 | 반영 — 엔진 변경 E1~E4·엔진 시험·사본 규칙·판 번호(gc-8 다음 판, 번호는 회차 1)·「엔진 변경 0」 문장 고침 | 머리 · §2.3 · §6.1 · §6.3 · §17 |
| GE99 | 막음 | 반영 — `verdict` → `outcome`, `statute` → `regulation`, 금지 낱말 주석 고침 · 금지 어휘 검사 함수 0 건 ㉠ | §3.2 |
| GE100 | 고쳐야 함 | 반영 — 판정 = 도구 반복(qagen 지금 방식, D2-0486 ②) · 한 번 호출 비교 갈래 남기지 않음(추천) | §6 · §6.1 · §9 |
| GE101 | 고쳐야 함 | 반영 — 공백 ⓓ 지움 · `sg.dedup` 을 after_run 으로 · §16 ③ 근거 문장 정정(결정 유지, 근거는 분모) | §6 · §7 · §8 · §16.2 · §17.3 |
| GE102 | 고쳐야 함 | 반영 — ⑥ 인물 검사 삭제·`sg.a_no_new_names` 질문 속 이름 허용·사례 skill·상류 가림 그대로 / ⑦ 몫 이름 넷·논문 아님·`share_tags_known` / ⑧ 닫힘(open.md 표시) / ④ 값 자리 | §2.4 · §5.1 · §5.3 · §8 · §10 · §12.2 · §16.1 |
| GE103 | 고쳐야 함 | 반영 — `sftgen.stop_defect_max_pct` 지우고 `quality_target.defect_max_pct` 에 `sftgen: 5` 제안 | §12 · §15.3 |
| GE104 | 고쳐야 함 | 반영 — 꼴별 항목 문구에 「해당 없음(ok=true)」, 공백 ⓔ | §6.1 · §9 · §17.3 |
| GE105 | 고쳐야 함 | 반영 — 장부 두 층(조각 줄·자리 줄)·`units.covers_input`·보존식 둘 | §13.2 |
| GE106 | 고쳐야 함 | 반영 — 근접 = `exact_key` 같음 또는 밴드 하나 같음, 짧은 글은 완전 일치만, 규칙 판 precheck, `norm-1`(엔진 사본)·`oph-rot-1`(prep 출처) 사본과 시험 | §11 |
| GE107 | 고쳐야 함 | 반영 — 파라미터 `police_ministries`, 행정규칙 필드는 `소관부처명`(판 1 의 담당부서기관명은 틀림) | §5.3 · §7 · §10 |
| GE108 | 고쳐야 함 | 반영 — 법령 이름 = `metadata.src.법령명_한글`·`행정규칙명` | §4.1 · §8 |
| GE109 | 고쳐야 함 | 반영 — 상속 칸 목록·좁히는 칸 표(`purpose`·`harness`·`agent_max_model_calls`·`limit`)로 「도구 반복 끔」 판정 대체·`c2_retry` 도구 정의 | §10 |
| GE110 | 고쳐야 함 | 반영 — 게이트 지우고 postcheck `gen.no_held_out` 로, 승인은 `pmodel decide` | §11 · §17.2 |
| GE111 | 고쳐야 함 | 반영 — 승인 판에서 다시 셈 ㉠(법령 83,637(22,300) · 교재 2,958(23) · 수사 교재 156(2) · 행정규칙 114,383 · HWP 348,850(102,900) · 파일럿 문서 305 · 경찰청 소관 법령 429 중 보존 78) | §5.3 · §11 |
| GE112 | 고쳐야 함 | 반영 — 응답 작성 파일 셈 ㉠(채택 244,066 · 96.5% · 서류작성 257자) · 맥락 지시어 38.4% 지우고 셈 방식별 두 값 ㉠ · 질문 고유 비율 분모 밝힘 | §1.1 · §1.2 |
| GE113 | 고쳐야 함 | 반영 — 개발 묶음 = opt, 새 표본 = confirm, 첫 보기 읽기는 opt 쪽 | §15.2 |
| GE114 | 고쳐야 함 | 반영 — `sheet` 명령(틀 넷) — 회차 1 은 `first_look`, 나머지는 회차 3 = ④ 시작 조건 | §3.1 · §14 · §15 · §17 |
| GE115 | 고쳐야 함 | 반영 — 두 곳 비교를 같은 조각 안으로 | §5.1 |
| GE116 | 고쳐야 함 | 반영 — D2-0129 ② 의 이 도구 적용을 D2-0487 ① 로 대체 표시(장부 표시는 조율자) | §5.3 끝 · §20 |
| GE117 | 고쳐야 함 | 반영 — 허용 원천 정본 = `sftgen.forms`(null 아닌 층) + `strata` | §5.3 · §11 |
| GE118 | 권고 | 일부 — ① 같은 조각 다른 값·④ 요건 원소 추가를 망침 갈래로 더함 · ② 사례 상황 값 코드 짓기는 재료 measure 만(갈래는 판 1.2) · ③ 설명형 인과 뒤집기·⑤ 그럴듯한 틀린 이유 망침·⑥ 낡은 원천 시점은 판 1.2 이후(근거 §19.2) | §7 · §13.3 · §19.2 |
| GE119 | 권고 | 반영(제안) — 보정 망침 config 주석에 SFT 줄 | §12.2 |
| GE120 | 권고 | 반영 — `[smoke]` 30초 · tool.toml 표 목록 · 회차 1 끝 조건(합은 회차 1 이 직접 잼) | §14 · §17.1 |
| GE121 | 권고 | 반영 — 공용 타입 검사 앞머리 `sftrec.` | §3.2 · §14 |
| GE122 | 권고 | 반영 — measure `by_*` 로 이름 바꿈 · 검사 id 단계 통틀어 하나 · `eval_index` 와 `near_index` 구분 · `sheet` 소비 역할 이름 | §3.1 · §8 · §13.3 |
| GE123 | 권고 | 반영 — 자기 키 `sftgen.min_chars`(값 사람 — §16.3) | §12.1 · §16.3 |
| GE124 | 권고 | 반영 — 레시피 입력 `@v<N>` 고정(지금 승인 판 ㉠) | §15.1 |
| GE125 | 권고 | 반영 — open.md Q2-121 ⑥ 닫힘 표시(이 회차) · 장부 표시 후보는 §20 | §16.1 · §20 |
| GE126 | 권고 | 반영 — `situation_valid`(질문 쪽) · `application_correct`(응답 쪽) | §6 · §9 |
| GE127 | 권고 | 반영 — 문서 안 config 값(경찰 몫 하한·설명형 상한·표본 크기·보정 수) 지우고 키로 가리킴 | 전체 |

### 19.2 판 1.2 이후 목록(미룬 것과 근거)

| # | 할 일 | 미룬 근거 | 여는 조건 |
|---|---|---|---|
| L1 | **GE118 ② 사례 적용의 상황 값을 코드가 규칙 문턱으로 지어 주는 갈래**(규칙 문장의 「수치 + 경계어」 짝에서 들어맞는 값·안 맞는 값을 코드가 골라 질문 자리로 주고, 응답의 결론(들어맞음/안 맞음)을 코드가 대조) | ① 사례 적용 규칙 문장 가운데 수치 문턱이 있는 몫을 아직 모름 — 적으면 효과가 작음(판 1.1 은 그 몫을 `sftgen.rule_threshold_share` 로 잼) ② 결론 대조에는 새 출력 칸·새 검사·새 skill 이 필요해 회차 1 범위를 키움 ③ 판 1.1 의 판정 항목 분리(`situation_valid`·`application_correct`)와 망침 갈래로 먼저 결함을 셀 수 있음 | 소량(③)에서 문턱 몫이 크거나, 감사에서 사례 적용의 적용 판단 결함이 멈출 기준을 위협할 때 — 원칙 9 ① 쪽으로 가장 먼저 켤 후보 |
| L2 | **GE118 ⑤ 「그럴듯한 틀린 이유」 망침**(모델이 짓는 의미 망침 — 판정 감도 표본) | 망침 플러그인은 결정적 코드(네트워크 없음 — 엔진 §E4.4)라 모델이 짓는 망침은 새 엔진 칸·새 비용이다. 그 결함은 새 표본 두 감사자 감사가 직접 잰다 | 감사에서 판정이 놓친 결함의 다수가 「이유·인과가 틀림」일 때 |
| L3 | GE118 ③ 설명형 인과 뒤집기 망침(코드) | 「때문에·위하여」 절 맞바꿈 같은 코드 망침은 문장 파괴가 많아 헛 망침이 섞일 위험 — 첫 보기 표본으로 문형을 본 뒤 | 첫 보기·소량에서 설명형 결함이 보일 때 |
| L4 | GE118 ⑥ 낡은 원천 시점(현행이 아닌 규정) 거름 | 지금 경찰청 소관 행정규칙 조각 721 개 전부 `현행여부 = Y` ㉠ — 지금 효과 0. 법령 조각에는 현행 필드가 없음 ㉠(파일럿 법령 64 조각) — 법령 원천이 현행본인지는 ingest 계약 확인 | 조각 새 판에 현행이 아닌 문서가 들어올 때(precheck 로 막는 갈래) |
| ~~L5~~ | ~~B1 을 조 단위로 좁힘(문서째 빼는 78 문서 가운데 보존 안 된 조를 살림)~~ | **했음 — D2-0494, 엔진 gc-10(§23)** | — |
| L6 | 이웃 조각 두 곳 비교 | §5.1 — 근거 구간 기준 글이 둘이 됨(타입·재대조 변경 필요) | 같은 조각 안 두 곳 비교 자리가 모자랄 때 |
| L7 | 판정 칸 자리에 `steps.*` 자동 주입(공백 ⓑ 의 나머지) · 점검표 항목 `forms:` 칸(ⓔ) · 묶음 `forms` 단계별 스키마(ⓐ) | 이 도구는 맥락 플러그인·문구로 처리됨 | 두 번째 여러 단계 생성기가 생길 때 |

---

## 20. 장부에 올릴 「설계 범위 안의 결정」 후보(조율자 기록용)

1. 새 도구 폴더 `tools/sftgen` · 묶음 `sft-qa`(§2.3).
2. 타입 `synthetic_sft_jsonl`(is_a `training_jsonl`) · 공용 타입 검사 앞머리 `sftrec.` · `generation_units` 의 `step?` 칸(§3.2).
3. `near_index` 필수 · 근접 판정 = `exact_key` 같음 또는 밴드 하나 같음(짧은 글은 완전 일치만)(§11 B4).
4. 묶음에 `forms` 열쇠 없음 · 점검표 꼴별 항목은 「해당 없음(ok=true)」 문구(§6.1 · §9).
5. 생성 칸 단일 호출 · 판정 칸 도구 반복(D2-0486 ② 적용) · 한 번 호출 판정 비교 갈래 두지 않음(§6).
6. 엔진 변경 E1~E4(앞 단계 글 되살리기)를 gc-8 다음 판으로 · `qagen`·`rephrase` 사본 동기화 안 함(§6.3).
7. 질문 쪽 판정 이유는 고쳐 쓰기 없음 · `situation_fits` 를 질문 쪽·응답 쪽 둘로(§6 · §9).
8. 재배정 없음 · 질문자 축 · 두 곳 비교는 같은 조각 안(§5.1).
9. 중복 제거는 run 끝 훅(after_run)(§6).
10. `limit` = 계획 자리 N(층·꼴로 고르게) · `harness`·`agent_max_model_calls`·`purpose` 좁히기(§10).
11. ~~보존 대조는 엔진 문서 id 집합 그대로(문서째, 보수 쪽)~~ → 조항 단위(D2-0494 — §23)(§11 B1).
12. 첫 보기·파일럿에 게이트를 두지 않고 겹침 0 은 postcheck 로(§11).
13. 경찰 몫 이름 = 층마다 하나(`sftgen_law`·`sftgen_admrule`·`sftgen_manual`·`sftgen_textbook`), 논문은 빈 목록(D2-0487 ⑦ 의 이름 정하기)(§5.3).
14. `sheet` 명령과 틀 넷 · 소비 역할 이름 `records`·`ledger`(§3.1).
15. 개발 묶음 = opt · 새 표본 = confirm(생성 공통 §G2 ④ 규약 적용)(§15.2).
16. 검사 상수의 조정 절차(§8).
- **장부 표시 후보**(조율자): D2-0129 행에 「② 의 sftgen 적용 → D2-0487 ① 로 대체(조건이 꼴 핵심 코드 대조로 바뀜)」 · D2-0487 행 ③ 의 근거 표현 확인(이 문서 §16.2 — 결정은 그대로) · D2-0485 「엔진 변경 0」 언급이 장부에 있으면 정정.

---

## 21. 구현 회차 1 — 재감사(GE128~GE143) 처리와 구현이 정한 것(2026-11-15)

### 21.1 GE 처리표

| GE | 처리 | 자리 |
|---|---|---|
| GE128 | `sheet` 명령을 회차 1 에서 뺌 — `tool.toml commands = ["generate"]`. 첫 보기 읽기는 조율자가 감사 표본을 뽑아 두 감사자에게 맡김(§15.2 ② 고침). `sheet` 는 판 1.2(엔진 E5 — 도구 고유 명령 훅)와 함께 | `tools/sftgen/tool.toml` · §15.2 |
| GE129 | `sg.context` 가 `judge`·`probe` 두 칸 모두에 `{question}`(= `ctx.state.steps["question"]`)을 준다. 판정할 글은 엔진 인자 `text`(틀 자리 `{candidate}`)로만 — 맥락 플러그인은 읽지 않음. 앞 단계 글이 없으면 자리를 비워 엔진이 `pack_invalid` 로 멈춤(음성 대조 시험) | `sgreq.context_slots` |
| GE130·GE131 | 근접 대조 = pbench `final_gen` 규칙 그대로(정규화 질문 완전 일치 · 짧은 글 규칙 · 색인 틀 조각을 뗀 변형 · 밴드 열쇠 3개 이상 + 길이 비 0.5 이상). 해시 사본 출처 = pbench `norm.py`·`near.py`·`mhash.py`·`gen.py`(prep 은 문서 조각이 20-그램이라 출처가 아님). 시험에서만 pbench 함수와 대조(`tests/test_nearhash.py` 13건) — §11 B4 의 「exact_key 또는 밴드 하나」 문안을 대체 | `nearhash.py` |
| GE132 | 오류 이름 `param_invalid`(§10·§13.4 고침) | 문서 · `checks.py` |
| GE133 | 레시피 단계 `sftgen_first_look`(each_model — 산출 이름 `sftgen-first-look.<모델 이름>`), 첫 보기 = `limit`(config `sftgen.first_look_units`) 표본 산출. 시트 단계는 회차 1 에 없음 | `recipe.yaml` · `flows/research.yaml` |
| GE134 | `sheet` 를 빼므로 해당 없음(`audit_sheet` 의 `sheet.fields` 구현·sheet postcheck 목록은 판 1.2) | — |
| GE135 | `purpose` 기본 `sft` · `num_workers` 는 쓰는 키(정체성에 듦, cache_ignore 아님) · 받지 않는 공통 칸(`params.UNACCEPTED` — `agent_max_model_calls`·`eval_index`·판정 비교 명령 칸)은 null 만, 값이 오면 precheck `params.not_accepted` → `param_invalid` · `harness` 기본 `single_call`, `agent` 는 `param_invalid` · `min_chars` 문안 = config `sftgen.min_chars` | `params.py` · `checks._after_required` |
| GE136 | 판정 입력 sha 에 앞 단계 글(`steps`)을 넣음(엔진 gc-9 `rejudge.judge_input_sha` — 비면 옛 식 그대로) · 망침 판정 몸통에 원 응답이 없음을 엔진 시험이 봄 | 엔진 |
| GE137 | 소관 거름은 쉼표로 나눈 값 ∩ `police_ministries`(조각 표본의 통째 일치와 결과 같음 ㉡ 재감사) | `sgtypes.ministries_of` |
| GE138 | gc-8 병합 확인 — 이 회차 엔진 판 = **gc-9** | `RELEASES.json` |
| GE139 | smoke 상한 30초(계약 시험 smoke 합 600 = 상한) · 가짜 끝점 종단 시험 한 번이 약 1~2초 | `tool.toml [smoke]` |
| GE140 | 표본 실행(`limit`)은 나눔 표지 opt 쪽 자리에서만 고름 · config 키 이름 `sftgen.first_look_units` | `sgtypes.plan_slots` |
| GE141 | precheck `inputs.sealed_same_run` — registry·blocklist·near_index 세 manifest 의 params_hash·부모 집합이 같아야 함(승인 판 v2 셋은 같음 ㉠) | `checks.extra_findings` |
| GE142 | `docs/overview/status.md` 의 sftgen 행은 조율자 몫(이 회차는 손대지 않음) | 보고 |
| GE143 | `min_chars` 는 정수(null 이면 `param_invalid`) — config 값 500(D2-0488 ③) | `params.py` |

### 21.2 구현이 정한 것(설계 범위 안의 결정 — 장부 기록 대기)

1. **엔진 gc-9 의 범위가 E1~E4 보다 넓다** — 여러 단계 묶음을 공통 명령 틀(`gencli`)로 끝까지 돌려 보니 세 곳이 한 단계 묶음만 가정했다: 호출 기록 정렬(`CELLS.index`)·칸별 계수(`measures`)·호출 기록 검사(`gencheck.calls_problems`)가 `gen.<단계>` 칸을 몰라 깨짐 → `cell_rank`·`cell_base`(gen.* = gen 순위·gen 칸에 셈). 또 `validate_params` 가 도구 칸 `self_check_tool` 을 늘 읽고(이 도구에 없음) `units_header` 도 그 칸을 읽음 → `undecided_keys` 인자·`getattr`. `chunk_tokens` measure 는 첫 단계 칸을 셈. **한 단계 묶음(qagen·rephrase)은 바이트 같음**(그 두 도구 사본은 gc-8 그대로 — 동기화 안 함).
2. **허용 원천 판정**(§5.3·§11 과 §15.1 의 충돌 해소): §11 은 「`forms` 에서 null 이 아닌 층의 원천 밖이면 시작 전 거부」인데, §15.1 이 입력으로 고정한 `pilot-chunks@v3` 에는 판례 층(64 조각 — `forms.precedent = null`)이 들어 있어 글자 그대로면 첫 보기가 시작 전에 막힌다. 구현: **`strata` 에 없는 원천**(알려지지 않은 원천)만 `source_not_allowed`, **`forms` 가 null 인 층의 원천**은 조각 줄 `skipped(out_of_scope)`(§5.3 표의 판례 행 그대로). 계약 문안 정리는 계약 회차 안건.
3. **장부 두 층의 표본 범위**: `limit` 이면 조각 줄은 고른 자리가 든 조각만(표본 표지 `units_taken` = 그 수), 자리 줄은 고른 자리만. postcheck 는 같은 입력에서 계획·표본 고르기를 다시 해 대조.
4. **자리 고르기**: 조각마다 꼴별 핵심 후보 → 순위 sha256(`slot:<seed>:<자리 id>`)으로 꼴을 돌아가며(설명형은 맨 뒤) `max_items_per_chunk` 까지 → 실행 전체에서 설명형이 상한을 넘으면 순위가 뒤인 설명형부터 뺌. 표본은 층(이름순)을 돌고 층 안에서 꼴을 돌며, 표본도 설명형 몫 상한(`explanatory_max_share × limit` 자리)을 지킴. ㉠ 파일럿 조각 370 개(판 v3)에 돌리면 계획 자리 495(설명형 29.9%), 생성 전 제외 `out_of_scope` 64(판례)·`table_heavy` 40·`no_slot` 40, 첫 보기 20 자리는 opt 쪽 16 조각 — 행정규칙 5·법령 5·매뉴얼 4·교재 4·논문 2, 설명형 6.
5. **핵심 찾기 규칙 판 `sg-core-2`**(판 1 `sg-core-1` — 첫 보기 고침으로 올림, §22)(검사 정의 — 사람 값 아님): 법령·행정규칙의 원문자(①②)는 조의 항이라 절차 단계로 보지 않음 · 규칙 문장의 줄 머리 목록 표지(「- ③」)는 뺌 · 두 곳 비교 구간 = 머리 줄 + 몸 · 원소 열쇠 어구 = 앞쪽 내용 낱말 둘(조사 뗌). 절차 순서 확인은 앞 열쇠가 나온 자리 뒤에서 다음 열쇠를 찾음. 그 밖 층의 사례 적용은 규정 열쇠(가장 가까운 머리)가 답이라 `sg.key_named` 의 대상 이름에서 빼고 규칙 문장의 앞 낱말을 씀(`sg.answer_not_in_question` 과 맞물림).
6. **`sg.checks_ran`**: 선언 검사마다, 그 단계까지 간(내장 항목에 안 걸린) **해당 자리**가 하나라도 있는데 실행(pass|fail) 0 이면 실패. 해당 = `sg.a_source_named` 는 법령·행정규칙 층만 · `sg.q_no_new_values` 는 사례 적용 밖 · `sg.core_present` 는 설명형 밖 · `sg.answer_not_in_question` 은 정의·요건·사례 적용.
7. **`sg.explanatory_share` 는 실패하지 않는다** — 채택 몫 measure 와 레코드 재셈이 같은지만 보고, 상한 초과는 measure `over_max`(경고 — 최종 집행은 mix, D2-0487 ③).
8. **`judge.paired`** — `paired_models` 에 이 run 의 생성 모델이 없으면 `param_invalid`(판정 모델 ≠ 생성 모델 — D2-0453 ②·D2-0478).
9. 레코드 `meta.gen` 은 §3.2 `record` 문안의 칸 그대로(자리 id 는 레코드에 싣지 않고 `<gen.unit_id>@<gen.form>@<레코드 id 끝의 시작-끝>` 으로 다시 지음 — postcheck·measure 가 씀). 레코드 꼴 검사 `gen.fields` 는 그 칸 집합과 같음을 봄.

### 21.3 v1 에서 가져온 것 · 버린 것(구현 확인)
§1.3 표 그대로 — 가져온 것 T1(`core.kind`)·T2(근거 축자 대조 `sg.evidence_in_source`·`sftrec.evidence_rechecked`)·T3(핵심이 없으면 자리 없음)·T4(sha256 순위)·T5(꼴·질문자 축)·T6(생성 Qwen·판정 gpt-oss — `judge.paired`)·T7(`sg.core_present`)·T8(레코드 플러그인이 대화를 직접 지음)·T9(꼴 분포 measure)·T10(근거 없는 꼴 + `meta.context`)·T11(첫 보기 20)·T12(`sg.checks_ran`). 버린 것 X1~X16 은 구현에 없음(재배정 없음 X14 — 시험이 꼴 바꿈 0 을 봄).


---

## 22. 첫 보기(20 자리) 결과 고침 — 묶음 1.1(2026-11-15, 구현 회차 — 설계 범위 안의 결정, 장부 기록 대기)

첫 보기 실행(`sftgen-first-look`, 채택 0/20)을 단위 장부의 원요청·원응답으로 읽고 원인을 확정해 고친 것. 원격 호출 없음 — 고친 C1 은 같은 20 자리의 기록으로 오프라인 재생해 센 것이고, 고친 **판정 프롬프트의 효과는 미측정**(원격).

| 원인(확정 근거) | 고친 곳 |
|---|---|
| 판정 점검표 `general_knowledge` 를 「특정 규칙의 내용이라 일반 지식 아님」으로 읽어 판정 결과 11건 모두 거짓(판정 모델의 추론 글에서 확인) → `low_value` 9 · 이유 코드 짝이 없어 `unsupported`·`other` 로 새어 질문 쪽 이유가 응답 고쳐 쓰기로 샘 | `judge.yaml`(판 2) `general_knowledge`·`style` 문안, `sj-base`(판 2) — 경찰 내부 규정도 일반 지식, 거짓은 문서 기록·한 건 사실뿐, 항목→이유 코드 짝 표, 어체·이름은 1차 검사 통과면 다시 안 따짐 |
| `style` 6: `출처를 이름으로 밝힘` 을 매뉴얼·교재 응답에도 문서 제목으로 읽음(응답이 원문을 「」 로 옮겨 걸린 것은 아님 — 첫 응답 5 · 고쳐 쓴 응답 1) | 같은 문안 + `sg-a`(판 2): 매뉴얼·교재·논문은 대상 이름으로 시작, 큰따옴표 대신 「」, 변환 잔재·표 줄은 옮기지 않음 |
| `sg.not_question_echo` 6(3 자리×2): 닮음 분모가 짧은 쪽이라 **짧은 질문이 길고 새 내용이 든 응답 안에 다 들어 있다는 이유만으로** 걸림. 응답 기준 몫으로 바꿔 6 → 0 | `sgchk._bigram_sim`(`sg-check-2`) · 문턱 0.8 그대로 |
| `sg.key_named` 8(4 자리×2): 후보가 조각 앞머리 낱말뿐이라 「직무만족」「지방인민위원회」 처럼 제대로 이름 붙인 질문도 걸림 → 원문에 나오는 낱말이 질문에 있으면 이름이 있는 것으로(의문사·군말·흔한 도메인 낱말 제외). 8 → 0 | `sgchk.named_by_source` |
| `sg.core_present` 2(1 자리×2): `two_span_compare` 열쇠가 「(1) 형법…」 의 `(1)` 을 조 괄호 제목으로 오인해 열쇠가 머리 전체로 떨어짐 → 응답에 있을 수 없는 열쇠. 2 → 0 | `core.find_pairs`(`sg-core-2`) — 괄호 제목 꺼내기는 법령·행정규칙만 |
| 질문이 규칙 문장을 통째로 되풀이(사례 적용 꼴이 상황 없이 규칙을 묻고, 규칙 문장이 질문에 다 있음) | `sg-q`·`sg-form-situation-to-rule`(판 2)·질문 프롬프트(`sgq-2`) — 「핵심 내용을 질문에 옮기지 않는다」 나쁜/좋은 예, 사례 적용 꼴은 상황 한두 문장 + 묻는 문장 허용(기존 문안의 「규정 이름 쓰지 않음」 ↔ `sg.key_named`(법령 이름 필수) 충돌도 「조 번호·내용을 쓰지 않음」으로 정리) |
| `c1.truncated`+`c1.form_parse` 2(1 자리×2): 출력 상한이 아니라 구조 출력 `evidence` 배열 앞에서 공백(탭)만 끝없이 내는 퇴화(2,656 토큰을 다 씀) | 이 도구에서 못 고침(엔진·끝점 쪽). `sg-a` 의 evidence 지시(서술 문장, 표 줄 금지)로 완화 시도 — 효과 미측정 |
| `sg.evidence_in_source` 4(2 자리×2): 한 자리는 원천 글이 「제조」(제3조의 3 이 변환 중 빠짐)인데 모델이 「제3조」로 고쳐 씀 — C1 이 옳게 잡음, 다른 한 자리는 evidence 를 빈 배열로 냄 | 고치지 않음(옳은 탈락) — `sg-a` 에 추측 보정 금지·evidence 비우지 않기를 적음 |

검사 쪽 지문: `sg-check-1` → `sg-check-2`, `sg-core-1` → `sg-core-2`. 묶음 `1.0` → `1.1`, 질문 프롬프트 `sgq-1` → `sgq-2`, skill `sj-base`·`sg-q`·`sg-a`·`sg-form-situation-to-rule` 판 2, 점검표 판 2. 계약 §8 `sg.key_named` · `sg.not_question_echo` 행과 §9 `general_knowledge`·`style` 행의 뜻은 그대로(문안이 읽힌 방식만 바로잡음) — 행 문안에 위 정의를 옮길지는 `contract-designer` 몫.

~~미해결~~ → **D2-0493 ② 로 제외**: 법령 `addenda` 조각(개정령 부칙 — 시행·적용 시기)이 20 자리 중 3 자리를 차지했고 모두 문서 기록 성격이라 판정에서 `low_value` 가 맞았음 → 조각 고르기(`sg.units`, 층·꼴 배정 전)에서 거름. 표지 = 조각 레코드 `metadata.doc_kind` ∈ {`law_addenda`(법령), `admrul_addenda`(행정규칙)} — ingest 어댑터가 문서 종류로 붙이고 chunk 가 그대로 옮긴 결정적 표지(`tools/chunk/src/pmodel_chunk/core.py` CARRY ㉡), 본문 글자 추측 아님. 파라미터 `exclude_addenda`(config `sftgen.exclude_addenda`, 기본 참), 거른 조각은 `skipped(addenda)`(순서: 보존·층·소관 거름 다음, 짧은 글·표 위주보다 앞), 수는 `sftgen.excluded_addenda`. 묶음 판은 그대로(`1.1` — 요청 쪽 파일 불변). 별표(`law_annex`·`admrul_annex`)는 이 결정 범위 밖이라 거르지 않음.

**오프라인 재생**(원격 0 — 승인 입력 파일럿 조각 v3 · 같은 보존 등록부·같은 파라미터, 끈 쪽은 실제 첫 보기 20 자리와 일치 ㉠): 계획 자리 395 → 384(부칙 25 자리 제거, 부칙 조각 33 개가 `addenda` 로 계산), 20 자리 표본은 3 자리가 부칙이었고 모두 빠짐 — 16 자리 그대로, 4 자리 교체(부칙 3 + 순위 밀림 1 → 행정규칙 2·법령 별표 1·매뉴얼 1). 층별 법령 3 → 1(법령 본칙은 보존 거름 뒤 계획 자리 0 — 남은 법령 자리는 별표 3), 행정규칙 5 → 6, 매뉴얼 5 → 6, 교재·논문 그대로.

## 23. 보존 대조를 조항 단위로 — D2-0494(2026-11-15, 엔진 gc-10)

사람 결정 D2-0494: §11 B1 을 문서 단위에서 조항 단위로 좁힌다(계약 표 L5).

- **엔진(gc-10)**: `gencli.HeldUnits`(보존 목록 줄 — `whole_docs` = `item_key` 가 null 인 단위의 문서, `items` = 문서 → 조 열쇠)와 `GenTool.held_units`(기본 거짓). 참인 도구만 `prepare` 셋째 인자로 `HeldUnits` 를 받고 `RunCtx.held_units` 에도 실린다. 거짓이면 옛 문서 id 집합 그대로라 **qagen·rephrase 는 동작·요청 바이트가 같다** — 두 도구 사본은 gc-8 그대로 두었다(`devtools vendor status` 「뒤처짐 — 실패 아님」, `vendor check` 문제 0). sftgen 사본만 gc-10 으로 동기화. `rejudge` 도 같은 함수(`held_of`)로 읽는다.
- **조각 ↔ 조 대응**(`pmodel_sftgen/heldmap.py` — 결정적 메타데이터만): 조각 글의 `## ` 머리 줄(보존 목록 생산자 pbench `articles.parse` 와 같은 줄 규칙 — `## ` 줄이 조를 열거나 닫음)에서 조 열쇠(「제N조」·「제N조의M」, 공백 지움)를 읽고, 첫 `## ` 줄 앞에 글이 있고 조각이 문서 처음(`metadata.chunk.start = 0`)이 아니면 **앞에서 이어지는 조**를 입력에서 바로 앞에 붙은 조각(같은 문서, 앞 조각 `end` = 이 조각 `start`)의 마지막 `## ` 줄로 정한다. 조가 아닌 `## ` 줄(별표 따위) 뒤는 어느 조에도 속하지 않는다. 앞 조각이 입력에 없거나 위치 메타가 없으면 **대응 불확실**.
- **판정**: 문서째 보존 문서 → `doc` · 걸친 조 ∩ 보존 조 ≠ ∅ → `item` · 보존 조가 있는 문서인데 대응 불확실 → `unsure`. 셋 다 장부 이유는 `skipped(held_out)`(닫힌 목록 그대로), 판정별 수는 새 measure `sftgen.held_out_chunks{doc, item, unsure, kept_in_item_docs, by_stratum}`.
- **postcheck `gen.no_held_out`**: 채택 레코드의 조각을 같은 규칙으로 다시 판정해 `doc`·`item`·`unsure` 이면 실패(조 단위 겹침 0). `split.no_registered_units` 의 문서째 집합은 `item_key` 가 null 인 단위만(전에는 모든 단위의 문서 — 조 단위 보존 문서에서 나온 정당한 레코드를 잘못 잡았을 것). `sftgen.held_out_overlap.doc` 도 같은 판정으로 셈.
- **`sftgen.excluded_addenda` 가 첫 보기에서 0 이던 원인**: 표본 실행(`limit`)이면 조각 장부에는 고른 자리가 있는 조각만 줄이 생기고(`taken_chunk_ids`), measure 가 그 장부 줄(`chunks`)과 `taken_chunk_ids`(`present_in_input`)로 셌다 — 고른 조각은 부칙이 아니므로 언제나 0. 입력 조각 전부의 계획(`plan.plans`)에서 세도록 고쳤다(전체 실행은 값이 같음).
- **첫 보기 입력 오프라인 재생**(원격 0 — 승인 입력 파일럿 조각 v3 `8848a1dc9666` · 보존 목록 v2 `a2c512702d56` · 첫 보기 run `44ca361a9f76` 의 파라미터, `_plan` 만) ㉠:

| | 문서째(옛) | 조항 단위(새) |
|---|---|---|
| 법령 층 후보 조각(건너뜀 없음) | 3 | 17 |
| 법령 층 계획 자리 | 3 | 41 |
| 법령 층 보존으로 뺀 조각 | 32(문서째) | 18(조에 걸침 16 · 불확실 2) |
| 20 자리 표본 층별(행정규칙·논문·법령·매뉴얼·교재) | 6·2·1·6·5 | 5·2·5·4·4 |
| 부칙으로 뺀 조각(법령·행정규칙) | 18·15 | 18·15 |

  보존 조가 있는 문서(첫 보기 입력에서는 법령 층 조각 32 개 전부의 문서가 문서마다 보존 조 5 개)에서 14 조각이 남았다. 새 계획 자리 가운데 보존 판정이 걸린 자리 0. 다른 층의 작은 변화(행정규칙 후보 41 → 42 등)는 실행 전체의 설명형 몫 상한이 계획 자리 수에 따라 달라져서다. 표본에서 빠진 자리 6(행정규칙 1·매뉴얼 3·교재 2), 새로 든 자리 6(법령 4·매뉴얼 1·교재 1).
- **시험**: `tools/sftgen/tests/test_held_items.py`(보존 조에 걸친 조각만 빠짐 + 음성 대조, 문서째는 전부, 불확실은 빠짐·보존 조 없는 문서면 남음, 별표 머리가 조를 닫음, 종단 generate, postcheck 음성 대조, 표본 실행 부칙 셈) · `packages/pmodel-gen/tests/test_held_units_gc10.py`.
- 플러그인 `sg.units` 판은 1 그대로(부칙 거름 때와 같음 — 닫힘 지문이 바뀜을 흡수). 묶음 판 그대로(요청 쪽 파일 불변).

## 24. 대량 생성 범위 — 엔진 gc-11(2026-11-16, 사람 결정 D2-0498 · 범위 D2-0499)

- **엔진 공통으로 옮긴 것**: 경찰 소관 거름 재료 `ministries_of` 는 엔진 `selection.ministries_of`(규칙 글자 그대로 — 법령 층 `metadata.src.소관부처`·행정규칙 층 `metadata.src.소관부처명`, 쉼표로 나눈 값)로 갔고 `sgtypes.ministries_of` 는 그 이름을 다시 내보낸다. 파라미터 `police_ministries` 는 엔진 `GenParamsBase` 의 공통 칸(기본 null = 거르지 않음)이 되었고 이 도구는 기본 `["경찰청"]` 으로 덮어 쓴다(옛 동작 그대로).
- **새 공통 파라미터(모두 실행 쪽 — 요청 바이트 불변)**: `part`(해시 몫 `{of, take, by}` — 조각 id 또는 문서 id sha256 몫 번호, 시드와 무관) · `subsets`(층 → 해시 몫) · `src_filters`(층 → {원천 필드: 허용 값}) · `concurrency`(동시 단위 수, null 이면 끝점 표 값). null 이면 엔진 `base_params_for` 가 빼서 옛 params_hash 그대로.
- **`scope = all`**: 산출 용도 `train`. 생성 모델 라이선스가 `training_licenses` 밖이면 시작 전 `generator_license_denied`(`generator.license_allowed`).
- **몫과 계획(시범 = 전체의 부분집합)**: 자리 계획(설명형 몫 상한 포함)은 **입력 조각 전부로** 짓고, 그다음 몫 안 조각만 남긴다(`plan_slots`). 몫 밖 조각은 장부에 줄이 없다. 소관·원천 필드 거름은 조각 줄 `skipped(ministry)`·`skipped(src_field)`(닫힌 목록에 `src_field` 더함). 새 measure `sftgen.selection`.
- **run 전체에 걸친 판정 하나 — `sg.dedup`**: run 끝 중복 제거는 같은 run 안 앞 자리와 같은 질문을 내리므로, 시범 run 과 전체 run 의 판정이 다를 수 있다(시범에서 남은 자리가 전체에서 더 앞 조각의 같은 질문 때문에 내려가거나 그 반대). **요청 바이트는 같고**(전체 run 이 시범 장부를 reuse 로 읽으면 보낸 호출 0), 전체 run 의 판정이 정본이다 — 시범 산출은 학습 재료로 따로 쓰지 않는다(전체 run 이 캐시로 다시 냄). 가짜 끝점 시험 `tests/test_bulk_scope.py` 가 이를 확인(시범 호출 60/60 이 전체 run 에 같은 열쇠, 중복 제거와 무관한 줄 차이 0).
- **레시피**: `sftgen_bulk_pilot_<원천>`·`sftgen_bulk_core_<원천>`(원천 = law·admrul·manual·textbook·investigation_textbook — 조각 승인 판 v3, 보존 셋 v0.1@v2). config `sftgen.bulk_enabled`(배포 값 false)가 꺼 둠 — 멈출 기준 셋(§15.3) 통과 뒤 사람이 켬.
- **동등성(원격 0)** ㉠: 첫 보기 4 장부 `1115743d3f83`(+짝 `314c485f3992`)를 엔진 gc-11 작업본으로 재생(`pmodel_gen.testing.replay_diff --tool sftgen` — 이번에 sftgen 을 받게 넓힘) — 호출 127/127 열쇠·차례 같음, 보낸 호출 0(cached_reuse 127), calls 줄 127·단위 줄 35·레코드 12 차이 0, measure 차이는 새 칸 `sftgen.selection` 하나, units.json 차이는 `gencore.*`·`plugins.*.closure_sha256`(소스 지문)·`inputs[len]`(reuse 입력) 뿐. 실행 뒤 `output/` 새 파일 0.
- **보고만(고치지 않음)**: `exclude_addenda` 가 `cli.USED["generate"]` 에 없어 params_hash·run 정체에 들지 않는다(켜고 끈 두 run 이 같은 파생 열쇠로 캐시 적중할 수 있음). 고치면 첫 보기 산출의 파생 열쇠가 바뀌므로 조율자 판단.
- **대량 1단계 계획 건조 실행(원격 0 — 조각 승인 판 v3 + 보존 v0.1@v2, 대량 레시피 값)** ㉠: 전체 자리 법령 1,119(자리 있는 조각 435) · 행정규칙 637(236) · 매뉴얼 28,985(11,114) · 교재 6,234(2,613) · 수사 교재 340(143) = **자리 37,315 · 조각 14,541**. 제안서 §2.3 의 추정(대상 조각 14,774 × 조각당 1.4~2.0 = 2.1만~3.0만 자리)보다 자리가 많다(조각당 2.57 — 상한 `max_items_per_chunk = 3` 근처). 설명형 몫은 원천 run 마다 상한 30% 안(매뉴얼 8,695/28,985). 시범 몫(20 중 [0]) 자리 34·41·1,333·299·13 = 1,720. 시간은 제안서의 자리당 벽시계 4~8초(동시 16)를 곱하면 약 41~83시간(1.7~3.5일 — 제안서 23~66시간보다 김) — 사람 확인 때 다시 볼 값.

## 25. 대량 시범 감사 고침 — 묶음 1.2(2026-11-19, D2-0539 · 설계 범위 안의 결정, 장부 기록 대기)

대량 시범(채택 750/1,720) 감사 audit28 의 결함 꼴(장부 D2-0539: 두 감사자 일치 결함 33/80, 사실 오류형 10/80)을 원격 0 으로 원문·장부와 맞대 원인을 확정하고 고쳤다. 이 절이 §5.1(절차 순서 핵심)·§8(검사 목록)·§9(판정 점검표)와 다르면 이 절이 앞선다(행 문안 정리는 `contract-designer` 몫).

| 감사 결함 꼴(일치 결함 수) | 원인(확정 근거) | 고친 곳 |
|---|---|---|
| 절차 순서 꼴이 병렬 나열(처분 종류·분장 사무·사용 요건·고지 사항)을 「단계·순서」로 꾸밈(11) | `core.find_steps` 가 번호 목록이면 무엇이든 절차 핵심으로 잡음(앞 머리 순서 낱말은 기록만 — `lead_order_word`). 시범 몫 절차 자리 142 가운데 앞 머리가 「다음 각 호의 어느 하나」「…사무를 분장한다」「…요건」인 병렬 목록이 대부분 | **자리 거름** `parallel_list`: 원소 머리 순서 표지(「먼저·다음으로·마지막으로」 2개 이상)·원소 화살표(2개 이상)·앞 머리의 순서 낱말(「순서·절차·단계·과정…」 — 병렬 말 「어느 하나·요건·사무·사항·경우…」이 같이 있으면 아님)·순서를 못 박는 말(「순서에 따라·순차·차례로·단계별」 — 병렬 말이 있어도 순서)이 있을 때만 절차 자리 |
| 사례 적용 꼴이 상황 없이 제도·근거 규정·배경을 물음(10) | 생성 지시가 상황을 요구했으나 검사가 없어 상황 없는 질문이 그대로 통과(판정 `situation_valid` 도 통과시킴) | **1차 검사** `sg.q_situation`(질문 단계, 사례 적용만): 서술문(「…했습니다.」)·사실 조건절(앞 낱말이 ㄴ 받침 「받은 경우·한 때·않은 채」이거나 「있을·없을·했을 때」)·상황 표지(「상태에서·사안에서」)·들어맞음을 묻는 꼴(「해당하는지·할 수 있는지」) 가운데 하나. 「설치할 때·집행할 경우」(ㄹ 받침 — 일반 조건)는 상황이 아님. 질문 끝 30 글자의 묻는 말이 원인·배경·의미·성격·역할이면 설명 질문이라 탈락. 1차 재시도(피드백 「인물과 그 행위를 한두 문장으로」) 한 번 |
| 잘린 원문 조각의 일부 목록을 전부처럼 답함(S004·S043 꼴), 잘린 문장 뒤를 지어냄(S080 꼴) | 조각기가 문단 경계에서 자르므로 「다음 각 호」 목록이 다음 조각으로 이어짐. 요건·절차 핵심이 그 목록이면 원소가 일부뿐이고, 설명형·두 곳 비교는 조각 전체·끝 구간이 핵심이라 열린 끝에 기댐 | **자리 거름** `list_cut_tail`·`span_cut_tail`·`span_cut_head`(아래 「잘린 조각」) |
| 정의가 「다음 각 목의 … 말한다」만 되풀이(S027·S062), 규칙 문장의 「다음 각 호에 해당하는 날까지」 기준일을 뺌(S010) | 정의·규칙 핵심이 문장 하나라 본문(각 목·각 호)이 핵심 밖 | **자리 거름** `dangling_body`: 정의·규칙 핵심 문장에 「다음 각 호·다음 각 목·다음과 같·아래와 같」이 있으면 자리 없음 |
| 조건·단서 빠짐(S075 — 일치 결함, S058 — 한쪽) | 1차 단서 검사(`proviso`)가 규칙 핵심(사례 적용)에만 걸려 설명형·요건 응답의 단서 누락을 못 봄 | `sg.a_fact_consistency` 단서 갈래 넓힘: 근거로 옮긴 문장 **바로 뒤**가 규범 단서(「다만, …」 몸에 「경우·그러하지·제외·예외」)인데 응답에 「다만·단서·예외·제외합니다」가 없고 단서만의 내용 낱말 절반 넘게가 응답에 없으면 탈락(`proviso_after_evidence`) |
| 번호 목록 원소가 변환에서 붙어(「… 입건한 사건 3. 사건관계인의 …」) 핵심 원소가 원문보다 적음(감사 밖 — 재생 중 발견) | `list_blocks` 가 한 줄에 붙은 다음 번호를 못 가름 | **자리 거름** `list_glued` + **1차 검사** `sg.a_list_scope`(응답의 「첫째…」 열거가 핵심 원소보다 많으면 탈락 — 방어) |
| 판정이 꼴 위반·단서 누락·덧붙임을 통과시킴(③ 원인) | 점검표에 덧붙임·꼴·범위 항목이 없었고 conditions_kept 문안에 단서가 명시되지 않음 | **판정 점검표 판 3**(13 항목): `no_addition`(→ `added_content`) · `form_kept`(→ `form_mismatch`, 질문 쪽 — 고쳐 쓰지 않고 탈락) · `scope_kept`(→ `overclaimed_scope`) 더함, `conditions_kept`(단서·기준일·대상 한정 명시)·`core_correct`(정의가 목록을 가리키면 목록까지) 강화. 모두 `fail_if_false` — 하나라도 거짓이면 탈락. `sj-base` 판 3(항목→코드 짝 셋 더함, 잘린 조각을 전부처럼 말하면 scope_kept 거짓), 판정 프롬프트 `sj-2`(넷을 하나씩 확인) |
| 문체(약): 「제 2 조」 띄어쓰기, 큰·작은따옴표, 절 제목을 출처처럼 앞세움 | 생성 지시 | `sg-a` 판 3(조 번호 붙여 씀·「」 만·소제목 출처 금지·덧붙임 금지·단서 함께·잘린 목록 전부라 말하지 않음), 꼴 skill 판 올림(사례 적용 3 — 인물·행위 필수와 나쁜 예, 요건 나열 2·절차 순서 2·두 곳 비교 2·정의 2) — 엄격 검사 아님 |
| 놓친 결함(판정 몫으로 남김): 틀린 사실·하위 유형을 상위 전체로 옮김(S009·S055), 판결 사안 일반화(S023·S024), 깨진 원문 추측(S048), 질문 결함(S018·S061) | 의미 판단이라 결정적 규칙으로 못 가름 | 판정 `no_addition`·`grounded`·`self_contained` 에 맡김(효과는 재시범에서 잼) |

**잘린 조각 — 쓰지 않음을 고른 까닭**(사람 결정 「쓰지 않거나 앞뒤 조각을 이어 붙여 완결 단위로 — 단순하고 안전한 쪽」): 이어 붙이면 자리의 근거 글이 조각 하나가 아니게 되어 조각 지문(`chunk_sha256`)·근거 구간 코드포인트·레코드 id·보존 조항 판정(조각 단위, §23)·소비자 mix 의 근거 붙인 꼴(`meta.context.chunk_id`)을 모두 새로 정의해야 하고, 조각 길이 상한도 깨진다. 쓰지 않으면 조각 메타데이터와 이웃 조각 글만으로 결정적으로 가르고, 잃는 자리는 measure 로 센다. 판정은 `formfit.unfit`:
- 조각 끝 열림(`tail_cut`): 조각기가 문서 끝·조 끝에서 자른 조각(`metadata.chunk.boundary` ∈ doc·article)은 닫힘. 끝의 마크다운 머리 줄은 떼고 본다. `list` = 끝 줄이 「다음 각 호 …한다.」이거나, 끝 줄이 목록 항목인데 **같은 문서 바로 뒤 조각**(`doc_id` 같고 앞 끝 = 뒤 처음)이 1 이 아닌 목록 항목으로 시작(뒤 조각이 입력에 없으면 이어진다고 봄 — 보수적). `sentence` = 끝 줄이 문장 끝 글자로 끝나지 않고 글머리표·표 줄이 아니며, 조각기가 문단 안에서 잘랐거나(boundary line·sentence) 끝 글자가 이어짐 표지(조사 「의·을·를·은·는·에·와·과·로·및·며·면」·쉼표)이고 뒤 조각이 글로 바로 이어짐. 명사로 끝나는 개조식 줄(「… 귀가조치」)은 끊김으로 보지 않는다(시범 몫 매뉴얼 표본에서 거짓 양성이 컸음).
- 조각 처음 열림(`head_open`): 문서 처음이 아닌 조각이 1 이 아닌 목록 항목으로 시작하고 바로 앞 조각이 목록 항목으로 끝남.
- 걸리는 핵심: 요건·절차 목록이 열린 끝까지 감(`list_cut_tail`), 설명형·두 곳 비교 구간이 열린 끝에 닿음(`span_cut_tail`), 설명형이 열린 처음에서 시작(`span_cut_head`). 규칙·정의 핵심은 문장 하나라 열린 끝과 무관(대신 `dangling_body`).

**규칙 파일**: 낱말 목록은 `tools/sftgen/src/pmodel_sftgen/form_rules.yaml`(판 `sg-fit-1` — 검사 정의, 사람 값 아님. 계약 §8 끝과 같은 성격). 이 파일은 파이썬 import 닫힘 밖이라 지문을 `formfit.RULES_SHA256` 에 박아 두었다 — 파일만 고치면 import 때 멈추고(시험 `test_rules_file_fingerprint_is_pinned`), 지문을 고치면 `formfit.py` 가 바뀌어 플러그인 닫힘 지문(요청·검사 쪽)이 따라 바뀐다. **새 config 키는 없다** — 기준·방향을 바꾸는 사람 값이 아니고, config 키를 두면 레시피 11 단계의 `params_from_config` 배선(레시피는 이 역할이 고치지 않음)이 필요하다. 사람이 끄고 켤 값이 필요하면 `contract-designer` 안건.

**지문·판**: 묶음 `1.1` → `1.2`, 판정 프롬프트 `sj-1` → `sj-2`(질문 `sgq-2`·응답 `sga-1` 틀은 그대로), 점검표 판 2 → 3, 핵심 규칙 `sg-core-2` → `sg-core-3`(목록 앞 줄을 핵심 `extra.lead` 에 실음 — 레코드에 안 듦), 검사 규칙 `sg-check-2` → `sg-check-3`. 새 1차 검사 넷: 질문 `sg.q_situation`·`sg.q_no_invented_order`(절차 순서 꼴이 아닌 질문이 핵심 범위 원문에 없는 「단계별·순서대로」 틀을 씌움), 응답 `sg.a_no_invented_order`·`sg.a_list_scope`. postcheck `sg.checks_ran` 의 해당 자리 규칙에 넷을 더함. 새 measure `sftgen.form_fit {rules, dropped{<이유>}, by_form, chunks_no_slot}`. 가짜 끝점의 사례 적용 질문을 상황 있는 꼴로 바꿈(시험 재료).

**오프라인 재검사**(원격 0 — 시범 다섯 run 의 `resolved_config` 파라미터와 같은 입력 조각·보존 셋으로 자리 계획을 다시 짓고, 채택 레코드의 질문·응답에 새 1차 검사를 그대로 적용. 옛 코드로 같은 틀을 돌리면 계획 자리 1,720·채택분 1차 탈락 0 으로 산출과 일치) ㉠:

| | 옛(묶음 1.1) | 새(묶음 1.2) |
|---|---|---|
| 시범 몫 계획 자리 | 1,720 | 1,677 |
| 꼴별(설명·사례·비교·정의·절차·요건) | 492·457·491·39·142·99 | 493·515·514·41·6·108 |
| 채택 750 가운데 자리가 없어짐 | — | 145(절차 병렬 82 · 정의/규칙 본문 밖 24 · 설명형 잘림 29 · 요건 잘림·붙음 8 · 비교 잘림 2) |
| 채택 750 가운데 새 1차 검사 탈락(재시도 전) | 0 | 124(`sg.q_situation` 119 · 단서 6 · 꾸민 순서 1, 겹침 있음) |
| 감사 일치 결함 33 가운데 결정적으로 잡힘 | — | **26**(절차 11/11 · 사례 10/11 · 정의 2/2 · 설명 3/6 · 비교 0/3) |
| 감사 두 감사자 모두 통과 36 가운데 걸림(잃는 몫) | — | 3(정의 본문 밖 2 · 설명형 잘림 1) |

남은 자리 가운데 절차 순서 6 은 눈으로 보아 모두 실제 절차(시스템 조작 순서·선정 절차·구매 절차)였다. `sg.q_situation` 은 시범 채택 사례 적용 질문의 62%(119/192)를 떨어뜨린다 — 대부분 「…할 때 지켜야 하는 기준은?」 꼴(감사 기준의 「구체 상황 없음」)이지만, 실제 run 에서는 1차 재시도가 한 번 있어 이만큼 잃지는 않는다(재시범에서 잼).

**시험**: `tools/sftgen/tests/test_audit28_fixes.py`(20 — 꼴 배정·잘린 끝/처음·본문 밖 정의·붙은 항목·상황 유무 여덟 꼴·꾸민 순서·열거 넘침·단서 빠짐·검사 배선·점검표/skill 문안·규칙 지문, 규칙마다 음성 대조). 규칙 셋(자리 거름·상황 검사·단서 갈래)을 하나씩 끄면 각각 5·4·1 건이 실패함을 확인하고 되돌렸다.

## 26. 추가 생성 — 같은 조각 넓히기 · 기출 법령(2026-11-22, 사람 결정 D2-0628 ② · 조사 D2-0629 · 설계 범위 안의 결정, 장부 기록 대기)

도구 코드·계약 판은 그대로다(새 파라미터·새 검사 없음 — 기존 `max_items_per_chunk`·`part`·`src_filters`·`police_ministries`·`reuse` 만 씀). 바뀐 것은 레시피와 config 뿐이다.

**단계**(레시피 `recipes/police/recipe.yaml` — 지난 대량 `sftgen_bulk_*`·그 산출은 바꾸지 않음):

| 원천 | 시범 | 대량 | 조각 입력 | reuse(지난 단위 장부) |
|---|---|---|---|---|
| 법령(소관 경찰청) | `sftgen_extra_pilot_law` | `sftgen_extra_law` | `law-chunks@v3` | `sftgen-bulk-law-units@approved` |
| 행정규칙(경찰청) | `sftgen_extra_pilot_admrul` | `sftgen_extra_admrul` | `admrul-chunks@v3` | `sftgen-bulk-admrul-units@approved` |
| 매뉴얼 | `sftgen_extra_pilot_manual` | `sftgen_extra_manual` | `police-manual-md-chunks@v3` | `sftgen-bulk-manual-units@approved` |
| 교재 | `sftgen_extra_pilot_textbook` | `sftgen_extra_textbook` | `police-textbook-md-chunks@v3` | `sftgen-bulk-textbook-units@approved` |
| 기출 법령(소관 경찰청 밖) | `sftgen_extra_pilot_law_ext` | `sftgen_extra_law_ext` | `law-chunks@v3` | `sftgen-bulk-law-units@approved`(적중 0 예상) |

수사 교재는 넣지 않았다(D2-0629 의 남는 자리 238 · 채택 어림 31 — 조율자 지시 범위 밖). 산출 이름은 `sftgen-extra-pilot-<원천>`·`sftgen-extra-<원천>`(기출 법령은 `law-ext`), 단위 장부는 각각 `-units`.

**설정**(`recipes/police/config/sftgen.yaml` 의 `sftgen.extra` — 값의 정본은 그 파일, 여기 다시 적지 않음): 시범 스위치 `enabled` · 대량 스위치 `core_enabled`(배포 값 false) · 조각당 자리 상한 `max_items_per_chunk` · 시범 몫 `pilot_part.<원천>` · 기출 법령 거름 `law_ext.src_filters`·`law_ext.police_ministries`. 시드는 기존 `synth.generation.seed`, 그 밖 파라미터는 지난 대량과 같은 키를 읽는다(요청 바이트가 같아야 지난 자리가 캐시로 나옴).

**왜 지난 자리가 캐시인가**: 자리 고르기(`sgtypes.chunk_slots`)는 꼴마다 순위 순으로 한 바퀴씩 집어 상한에서 멈추므로 상한 3 의 자리는 상한 6 의 자리의 앞머리다(㉠ 여력 셈 `used_not_in_cand` = 0, 원천 넷 모두). 상한·소관·원천 필드 거름은 요청 바이트를 바꾸지 않는 칸이라(`plugins_request.reads_params` 밖) 같은 자리의 호출 열쇠가 같다. 확인은 시범 run 의 measure `sftgen.calls.cached_reuse` 가 시범 몫 안 지난 호출 수와 같은지로 한다 — 그 사이 생성 묶음·규칙 지문이 바뀌었으면 캐시가 빗나가 지난 자리도 다시 보낸다(그때는 시범 보고에 적고 대량 전에 조율자가 판단).

**대량의 reuse 는 시범 장부가 아니라 지난 대량 장부**: reuse 입력은 하나뿐이라(도구 계약 `reuse` 역할 하나) 지난 자리 전부를 캐시로 받는 쪽을 골랐다. 그래서 대량은 시범의 새 자리를 다시 보낸다(원천마다 시범 몫 — 전체의 1~4%). 같은 이유로 대량이 시범 승인을 입력으로 기다리지 못하므로 「시범 승인 전 대량 금지」는 입력 막힘이 아니라 스위치 `core_enabled`(사람이 켬)로 건다 — 지난 대량의 `bulk_enabled` 선례와 같은 꼴이다.

**기출 법령 갈래가 겹치지 않는 까닭**: 원천 필드 거름 법령ID = 경찰 출제 법령 목록 164 건(`recipes/police/clean_tables/police_statute_ids.tsv` — sha256 은 config 주석), 소관 거름 = 그 164 법령 조각의 소관부처 값에서 경찰청을 뺀 목록. 도구의 `police_ministries` 는 null 을 받지 않으므로(기본 `["경찰청"]`) 「거르지 않음」 대신 명시 목록을 쓴다. 경찰청 소관 84 법령은 지난 법령 run·`sftgen_extra_law` 몫이고, 164 법령 가운데 경찰청과 다른 부처를 함께 가진 법령은 없다(㉠ `law-chunks@v3`) — 그래서 두 법령 갈래의 조각 집합은 서로소다. 목록 파일이 바뀌면 config 의 법령ID 목록도 같이 바꾼다(지금은 사람이 맞춤 — 폐포 시험은 시험 담당 안건).

**섞기(mix) 입력 교체 규칙**: `sftgen-extra-<원천>`(대량)은 같은 조각의 지난 자리를 캐시로 다시 판정한 「지난 채택 + 추가분」이다. 그래서 mix `generated` 에는 **`sftgen-bulk-<원천>` 대신** 넣는다(법령·행정규칙·매뉴얼·교재). 기출 법령 `sftgen-extra-law-ext` 는 지난 산출과 조각이 겹치지 않아 **더하기만** 한다. 수사 교재는 `sftgen-bulk-investigation-textbook` 그대로. 시범 산출(`sftgen-extra-pilot-*`)은 대량이 같은 조각을 다시 내므로 섞기에 넣지 않는다(§24 — 판정 정본은 대량 run).
- 레코드 id 는 자리에서 파생(`sftgen.<꼴>:<문서>:<조각>@<구간>`)이라 지난 산출과 새 산출을 둘 다 넣으면 같은 id 가 두 입력에 생긴다. **mix sft 는 이것을 시작 전에 막지 않는다** ㉠(`tools/mix/src/pmodel_mix/sftmix.py` — 시작 전 검사는 「같은 입력 안 같은 id」만, 입력 사이 겹침은 산출 후검사 `record.id_unique` 에서야 걸림 — 전체 실행 뒤 실패). rl 섞기는 입력 사이 같은 id 를 시작 전에 거부한다(`rlmix.py`). → **mix 회차 안건**: sft 의 `generated` 입력 사이 같은 레코드 id 를 시작 전 거부(rl 과 같은 검사).
- 「지난 채택 ⊆ 새 채택」은 거의 맞지만 보증은 아니다: run 끝 중복 제거 `sg.dedup` 은 run 전체에 걸친 판정이라(§24) 새 자리가 지난 채택 자리와 같은 질문이면 순서에 따라 지난 채택이 내려갈 수 있다. 새 run 의 판정이 정본이다.

**시범 실행과 보고**(사람 원칙 「항상 파일럿 먼저」): 원천마다 `pmodel run sftgen_extra_pilot_<원천>`(우리 끝점만 — `compute.network_stages` 상시 승인 D2-0479 ②). 시범 보고에 셀 것 — ① 새로 보낸 자리 수와 채택률(measure `sftgen.calls.sent`·채택 — 캐시로 나온 지난 자리는 채택률에서 뺌) ② 캐시 적중 `cached_reuse`(위 확인) ③ 자리당 벽시계 ④ 두 감사자 감사(새 자리 채택분만 — 지난 채택은 audit30 에서 봄) — 결함 기준은 D2-0514. 시범 몫 계획 자리 어림(상한 6, 지난 자리 밖, 몫 비율로 나눈 값 — 실제는 해시라 다름): 매뉴얼 약 118 · 교재 약 134 · 법령 약 102 · 행정규칙 약 78 · 기출 법령 약 357. D2-0629 의 「원천별 약 200 자리」는 상한 없는 남는 자리로 센 값이라 상한 6 에서는 법령·행정규칙·매뉴얼·교재가 그보다 작다.

**영향받는 것**: 레시피·config·`compute.network_stages`·`flows/research.yaml`·cf1 시험 선언 집합(`READ_NEW_KEYS`). 도구 코드 변경 0. mix 는 위 안건(배선 회차에서 교체 규칙 적용).
