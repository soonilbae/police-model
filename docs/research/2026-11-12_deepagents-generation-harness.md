# 생성 도구의 deep agents 하네스 — 구조·비용·결정성, 에이전트를 둘 칸, 두 원격 생성 모델의 권리·수치 (2026-11-12 조사)

> **박제 문서.** 이 날짜 기준 조사다. 값이 달라지면 새 문서로 정정한다.

- 작성: 2026-11-12(한국 시각, 조회는 서버 시계 2026-11-11 UTC) · 조사 역할(횡단). 요청: 사람 결정 D2-0441(생성 모델 = 원격 두 곳, 실행 = HTTP 끝점, 설계 = `deepagents` 기반, 흐름 = 생성 → 1차 결정적 검증 → 1차 재시도(필요 시) → 2차 다른 계열 판정)을 구현하기 전에 하네스·모델을 조사.
- 먼저 본 저장소 문서(다시 검색하지 않음): 장부 D2-0441 행, `docs/design/generation-common.md` §G3~G6, `docs/tools/rephrase.md`·`qagen.md`(필요 절), `docs/research/2026-10-30_datagen-external-solutions.md`(외부 생성 프레임워크 — distilabel 정체, 원격 수집, 2주 규칙), `2026-11-11_rephrase-tool-deep-review.md`(판정 자기 선호 — Panickssery 2404.13076), `2026-11-11_cpt-qa-generation-deep-review.md`, v1 `dsm/pipeline/stages/s03_augment/_s03lib/serving.py`(읽기만), `recipes/police/config.yaml` 의 `base_model.training_licenses`.
- **수치 표기**: ㉠ = 이번에 내가 잰·조회한 값(PyPI JSON·휠 소스·HF API·HF 파일, 2026-11-11 UTC) · ㉡ = 원문(논문 초록·공식 문서·모델 카드)에서 읽은 값 · ㉢ = 남이 계산한 값(옮기지 않고 「직접 확인」으로 둠).
- 내려받은 것(읽기만, 실행 안 함, 저장소 밖 임시 영역): `deepagents-0.7.35` 휠(sha256 `ea78e532…`), `langchain-1.5.0`·`langchain-openai-1.7.4`·`langsmith-0.14.17` 휠, Solar·Qwen 의 `LICENSE`·`README.md`·`chat_template.jinja`·`generation_config.json`. 의존성 닫힘은 `uv pip compile`(해석만, 설치 안 함)로 셈.
- 기출 본문은 이 문서에 없다.
- **작성 중 받은 전제 변경 — 사람 결정 D2-0442**(조율자 전달 ㉢, 장부 행을 직접 확인): 한 실행 안에서는 **한 모델이 생성·재시도·2차 검증(LLM 판정)을 모두** 맡고 모델을 섞지 않음(D2-0441 의 「다른 계열 판정」 폐기). 파일럿은 모델별 갈래 전체를 비교. 이 문서의 추천은 이 전제를 따른다(§2.5·§2.9). 조율자 접속 확인 ㉢: 서빙 모델 id `upstage/Solar-Open-100B`(최대 길이 131072)·`Qwen3.5-122B-A10B`(262144), 둘 다 vLLM, `chat_template_kwargs: {enable_thinking: false}` 로 생각 끄기가 동작.

---

## 0. 맨 위 — 우리 계획을 바꿔야 할 것

1. **Solar-Open-100B 의 생성물로 우리 모델을 학습하면 배포 모델 이름이 「Solar」로 시작해야 할 수 있다 — 이미 정한 허용 라이선스 목록(D2-0388)과 부딪친다.** 라이선스는 Apache-2.0 이 아니라 자체 약관 「Upstage Solar License」(HF 태그 `license:other`, `license_name: upstage-solar-license` ㉠)다. §4(e)는 「the Work 를 써서 created, trained, fine-tuned, or otherwise improved 된 AI 모델(Derivative AI Model)」을 배포·공개하면 ① 이름이 「Solar」로 시작 ② 「Built with Solar」 표시 ③ 라이선스 사본 동봉을 요구한다 ㉡원문. 생성물(출력)이 「the Work 를 써서」에 드는지는 원문에 명시가 없다(해석 갈림 — §2.6). config 의 `base_model.training_licenses` 는 「자체 약관(표기 의무·규모 조건)은 넣지 않음」(D2-0388)이고, 생성 공통 §G6 은 생성 모델에도 같은 목록을 precheck(`generator.license_allowed`)로 건다 → **지금 설계대로면 Solar 는 생성 모델로 precheck 를 통과하지 못한다.** 저장소 10-30 조사도 같은 이유(출력 학습 모델 이름 의무)로 Kanana-2·HyperCLOVA X SEED 를 기각했다. D2-0442(한 실행 = 한 모델)로 「Solar 는 판정만」이라는 우회도 없어졌다 — Solar 갈래는 곧 Solar 생성 갈래다. → 사람이 정할 것 [1].
1-2. **(D2-0442 뒤 가장 큰 영향) 자기 판정 통과율로 두 모델 갈래를 비교하면 안 된다.** 갈래마다 판정기가 그 갈래의 생성기 자신이므로, 판정이 관대한 모델이 「통과율」에서 이긴다(LLM 평가자는 자기 출력을 알아보고 높게 친다 — Panickssery 2404.13076, 저장소 11-11 조사 인용 ㉡검색 요약). 갈래 비교의 주 지표는 ① 모델과 무관한 **결정적 검사 통과율** ② 두 갈래에 **같은 기준으로 매긴 사람 감사 정확도**(판정이 통과시킨 것 중 실제로 맞는 몫)여야 하고, 자기 판정 통과율은 보조로만 본다. 생성 공통 §G6 의 「사실 보존 통과율(검사기 통과 몫)로 비교」 문구를 이 뜻으로 좁혀야 한다. → §2.9, 사람이 정할 것 [4].
2. **두 모델 모두 생각(추론) 모드가 기본으로 켜져 있고, HF 에 공개된 틀 기준으로는 끄는 열쇠가 서로 다르다.** Qwen3.5 = `chat_template_kwargs: {"enable_thinking": false}` ㉡카드 ㉠틀. Solar 의 HF 틀(rev `1f591439…`)은 `enable_thinking` 변수를 읽지 않고 `reasoning_effort`(기본 `"high"`)만 읽는다 — `"low"`·`"minimal"` 일 때만 빈 생각 블록을 넣는다 ㉠틀. 그런데 조율자는 Solar 끝점에서도 `enable_thinking: false` 로 꺼짐을 확인했다 ㉢ → **끝점 서버가 HF 틀과 다른 틀·처리(Upstage 포크 vLLM 등)를 쓰고 있을 가능성**이 있고, 그렇다면 아래 ③(날짜 줄)도 서버 틀 기준으로 다시 봐야 한다. 둘 다 넣는 것(`enable_thinking: false` + `reasoning_effort: "minimal"`)이 안전하다 — 모르는 틀 변수는 Jinja 에서 무시된다. v1 의 원격 엔진 코드는 모든 모델에 `enable_thinking: False` 만 넣었다 ㉠읽음. 게다가 `ChatOpenAI`(LangChain)는 vLLM 이 따로 돌려주는 `reasoning_content` 를 **버린다** ㉠소스 — 생각이 새도 응답 글에서는 안 보인다. 등록부의 `thinking.off_method/off_value` 를 모델마다 따로 적고, 파일럿 첫 검사로 「완성 토큰 수 ≫ 글 길이」를 잡아야 한다.
3. **Solar 의 (HF 공개) 채팅 틀은 기본으로 「오늘 날짜」를 시스템 프롬프트에 넣는다** ㉠틀(끝점 서버 틀이 같은지는 미확인 — ② 참고): `default_system_prompt`(기본 true) → 「… The current date is {strftime_now}」. 같은 요청이 날마다 다른 프롬프트가 되어 ① 접두 캐시가 날마다 깨지고 ② 요청 열쇠(§G4)가 같아도 실제 입력이 다르다. `chat_template_kwargs: {"default_system_prompt": false}` 를 고정값으로 넣어야 한다.
4. **에이전트가 들어오면 「요청 열쇠」가 단위가 아니라 모델 호출 차례마다 필요하다.** §G4 의 `request_key` 는 단위(조각·문항 자리)마다 하나다. 에이전트는 한 단위에서 모델을 여러 번 부르고(도구 호출 → 결과 → 다음 호출), 그 수가 응답에 따라 달라진다. 재실행을 캐시로 같게 하려면 LangChain 의 `wrap_model_call` 미들웨어 자리에서 **차례마다 열쇠(정규화한 메시지·도구 스키마·샘플링·시드)로 캐시 조회 → 없으면 호출 → 기록**해야 한다 ㉠API 확인(`ModelRequest.model_settings` 로 차례별 시드도 이 자리에서 넣음). 도구가 결정적이면 캐시 재생으로 같은 궤적이 나온다. 메시지 id·실행 id 같은 무작위 값은 열쇠에서 뺀다.
5. **에이전트 안에서 검사기를 도구로 부르게 하면 그것이 곧 「재시도」다.** 우리 흐름은 1차 검증 탈락분에 재시도 1회로 묶었다(D2-0441 ④). 생성 에이전트가 검사기 도구를 여러 번 부르며 고치면 「검사기가 못 잡는 오류 쪽으로 쏠림」(§G3 의 원래 걱정)이 루프 안에서 일어난다. deepagents 는 `recursion_limit` 을 9,999 로 둔다 ㉠소스 — 상한을 우리가 걸어야 한다(`ModelCallLimitMiddleware` ㉠존재 확인). → 사람이 정할 것 [2].
6. **deepagents 는 판이 매우 자주 바뀐다 — 2주 규칙으로 판을 고정해야 한다.** 첫 판 2025-07-29 이후 정식 판 110개 ㉠(PyPI), 최신 0.7.35 = 2026-11-09. 0.7 에서 기본 시스템 프롬프트를 없앴고(`BASE_AGENT_PROMPT` 폐기 → 0.9 에서 제거) 계획(todo) 도구를 기본에서 뺐다 ㉠소스 ㉡문서. 2주 규칙(경계 2026-10-28)을 지키는 조합: deepagents 0.7.32 · langchain 1.4.7 · langchain-core 1.7.1 · langgraph 1.2.18 · langchain-openai 1.7.3 · langsmith 0.14.14 ㉠. 필수 의존에 `langchain-anthropic`·`langchain-google-genai`·`langsmith` 가 들어 있어 우리가 안 쓰는 SDK(anthropic·google-genai)까지 들어온다 — 닫힘 60개 꾸러미 ㉠(0.7.35 + langchain-openai 기준).

## 1. 요약 — 반영 사항 (각 근거)

| # | 반영 사항 | 근거(확인 수준) |
|---|---|---|
| 1 | Solar 갈래(생성·판정 모두 Solar — D2-0442)를 학습 산출로 넘기기 전에 사람 결정 필요(§0 ①). 파일럿은 측정용으로만 돌리는 안을 추천 | Solar LICENSE §4(e) ㉡원문, config `training_licenses` 주석(D2-0388) ㉠읽음 |
| 2 | Qwen 의 정식 이름은 **Qwen/Qwen3.5-122B-A10B**(rev `dc4d3484…`, Apache-2.0 원문 그대로, 출력 사용 제한 조항 없음). 이미지-텍스트 모델이라 텍스트로만 씀 | HF API ㉠, LICENSE 원문 ㉠ |
| 3 | 생각 모드 끄기: 두 모델 모두 `enable_thinking=false`(끝점에서 동작 — 조율자 확인 ㉢), Solar 는 HF 틀 기준 `reasoning_effort="minimal"` + `default_system_prompt=false` 도 함께 넣음 | 두 채팅 틀 ㉠, Qwen 카드 ㉡ |
| 4 | 끝점 연결은 `ChatOpenAI(base_url=…, use_responses_api=False, extra_body={chat_template_kwargs…})` — Responses API 자동 전환을 끔. `reasoning_content` 는 버려지므로 원응답은 `http_client`(httpx 훅)로 따로 기록 | langchain-openai 1.7.4 소스·독스트링 ㉠ |
| 5 | 에이전트는 **생성 칸에만**, 그것도 기본 도구를 거의 다 뺀 꼴로. 1차 검증 = 코드, 2차 검증 = 같은 모델의 **단일 호출 판정**(새 대화·출처 가림·근거 구간 인용 — 에이전트 아님) | §2.5 비용 분석 ㉠, SkillsBench(스스로 지은 skill 은 평균 이득 없음) ㉡초록, D2-0442 |
| 5-2 | 자기 판정의 위험을 줄이는 묶음: 판정 앞 결정적 검사 강화, 판정 프롬프트 분리·맹검·인용 강제, 망가뜨린 표본으로 판정기 재현율 확인, 사람 감사로 갈래별 판정 정밀도 보정. 갈래 비교는 자기 판정 통과율이 아니라 결정적 통과율 + 사람 감사 정확도로 | §2.9, Panickssery 2404.13076(저장소 인용) |
| 6 | skill 은 deepagents 의 「점진 공개」(이름·설명만 시스템 프롬프트, 본문은 `read_file` 로 읽음) 대신 **우리 코드가 판 고정 SKILL.md 본문을 시스템 프롬프트에 직접 넣는 쪽**을 기본으로. 한 단위당 호출 한 번이 줄고 결정적 | skills 미들웨어 소스·문서 ㉠㉡ |
| 7 | 모든 모델 호출을 `wrap_model_call` 미들웨어 하나로 감싸 ① 차례 열쇠 캐시 ② 차례별 시드 ③ 로컬 기록(JSONL)을 한 자리에서 | langchain 1.5 미들웨어 API ㉠ |
| 8 | LangSmith 는 끈 채(환경 변수 `LANGSMITH_TRACING`·`LANGCHAIN_TRACING_V2` 가 `"true"` 일 때만 켜짐) — 실행 환경에서 이 둘을 명시적으로 비움 | langsmith `tracing_is_enabled` 소스 ㉠ |
| 9 | 원격 vLLM 은 같은 시드여도 같은 출력을 보장하지 않음 → 재현성은 캐시·기록으로(§G4 방침 유지). 서버 판(`/version`)·모델 목록을 실행마다 기록 | vLLM 재현성 문서 ㉡ |
| 10 | skill·도구 최적화는 **최적화 셋 / 확인 셋을 나눈 짝 비교**(같은 조각·같은 시드로 판 A·B), 지표 = 1차 통과율·2차 통과율·채택 1건당 토큰·사람 감사 정밀도. 자동 최적화기(GEPA 등)는 파일럿 2회차 이후 선택 | GEPA·ACE·SkillsBench ㉡초록, §2.4 |
| 11 | 끝점 두 곳의 **도구 호출 지원 여부(서버 기동 인자)가 미확인** — deepagents 는 도구 호출이 되는 모델만 씀. 파일럿 0번 검사 | deepagents README ㉡, 두 카드의 vLLM 기동 인자 ㉡ |

## 2. 상세

### 2.1 deepagents 의 구조 (0.7.35 휠 소스 ㉠ · 공식 문서 ㉡)

- **판·라이선스**: PyPI 최신 0.7.35(2026-11-09 23:40 UTC), MIT(휠 LICENSE 「Copyright (c) LangChain, Inc.」 ㉠), Python ≥3.11 ㉠. 정식 판 110개, 첫 판 0.0.1 = 2025-07-29 ㉠.
- **필수 의존(0.7.35)** ㉠: `langchain>=1.4.9,<2` · `langchain-core>=1.7.6,<2` · `langchain-anthropic>=1.7.10,<2` · `langchain-google-genai>=4.4.3,<5` · `langsmith>=0.14.17` · `packaging` · `wcmatch`. **OpenAI 호환 끝점에 필요한 `langchain-openai` 는 필수 의존이 아님**(따로 넣음). langchain 1.5.0 → `langgraph>=1.2.12,<1.3` ㉠. 해석한 닫힘(Python 3.12, deepagents 0.7.35 + langchain-openai 1.7.4) = 60개 ㉠ — anthropic·google-genai·google-auth·cryptography·opentelemetry-api·websockets 등 우리가 쓰지 않을 것 포함. 주요 꾸러미 라이선스: langchain·langchain-core·langgraph·langchain-openai·langsmith·langchain-anthropic·langchain-google-genai = MIT, openai = Apache-2.0 ㉠PyPI. 닫힘 전체의 라이선스 대조는 반입 회차에서 한다(Apache-2.0 호환 확인 — D2-0024).
- **`create_deep_agent(model, tools, *, system_prompt, middleware, subagents, skills, memory, permissions, backend, interrupt_on, response_format, state_schema, context_schema, checkpointer, store, debug, name, cache)`** ㉠. 결과는 LangGraph 컴파일 그래프이며 `recursion_limit=9_999` 로 설정된다 ㉠.
- **기본 도구**: 파일 도구 `ls`·`read_file`·`write_file`·`edit_file`·`delete`·`glob`·`grep`, `execute`(샌드박스 백엔드가 아니면 오류를 돌려줌), 하위 에이전트 호출 `task` ㉠. `tools=` 로 넘긴 도구는 **더해질 뿐 기본 도구를 빼지 않는다** — 빼려면 `HarnessProfile(excluded_tools=…)` 를 등록하거나 `FilesystemMiddleware(tools=[…])` 를 직접 넘김 ㉠독스트링.
- **계획(todo) 도구**: 0.7 부터 기본에서 빠짐(「Starting in v0.7 task planning is opt-in only」 ㉡문서). 필요하면 `TodoListMiddleware`(`write_todos`)를 직접 넣음 ㉠.
- **시스템 프롬프트**: 0.7 부터 하네스가 쓰는 기본 프롬프트 없음 — 조립 = 호출자 `system_prompt` → 프로필 `base_system_prompt` → 프로필 `suffix` ㉠. 미들웨어가 붙이는 글(도구 설명, skills 목록)은 따로 붙음.
- **하위 에이전트**: `subagents=[SubAgent{name, description, system_prompt, tools, model, middleware, skills, …}]` 또는 컴파일된 그래프. 지정하지 않으면 `general-purpose` 하위 에이전트가 자동으로 붙고 `task` 도구가 노출됨 — 끄려면 프로필 `general_purpose_subagent=GeneralPurposeSubagentProfile(enabled=False)` ㉠.
- **백엔드**: `StateBackend`(기본 — 그래프 상태 안의 가상 파일, 호출 때 `files=` 로 넣음) · `StoreBackend` · `FilesystemBackend(root_dir, virtual_mode=True)`(디스크 — 소스 경고: 「Web 서버·API 에는 부적합, 비밀(.env)을 읽을 수 있음」) · `LocalShellBackend`(샌드박스 없는 셸 — 쓰지 않음) ㉠. README 의 보안 모델은 「trust the LLM — 경계는 도구·샌드박스에서 강제」 ㉡.
- **skills**: 디렉터리마다 `SKILL.md`(YAML 머리 `name`(소문자·하이픈, 1~64자, 디렉터리 이름과 같아야 함)·`description`(≤1,024자) 필수, `license`·`compatibility`·`metadata`·`allowed-tools` 선택) + 선택 `scripts/`·`references/`·`assets/` — Agent Skills 규격(agentskills.io) ㉡문서. **로딩 = 점진 공개**: 시작 때 이름·설명만 시스템 프롬프트에 넣고, 본문은 모델이 `read_file` 로 읽을 때 들어감 ㉠소스(SKILLS_SYSTEM_PROMPT 1,857자 — 「`read_file` 에 limit=1000 을 넘겨 읽어라」). 같은 이름은 뒤 소스가 이김. 문서 권고: 본문 5,000 토큰 이하 ㉡.
- **미들웨어 순서**(main) ㉠: Filesystem → SubAgent(있으면) → Summarization → PatchToolCalls → (AsyncSubAgent) → **사용자 미들웨어** → 프로필 extra → Skills → Anthropic/Bedrock/Fireworks 프롬프트 캐시(해당 모델 아니면 아무 일 안 함) → Memory → HITL → UnsupportedContent → ModelRefusal → ToolExclusion. langchain 1.5 기본 제공 미들웨어에 `ModelRetryMiddleware`·`ToolRetryMiddleware`·`ModelCallLimitMiddleware`·`ToolCallLimitMiddleware`·`ModelFallbackMiddleware` 가 있음 ㉠.
- **`RubricMiddleware`**(deepagents) ㉠: 에이전트가 끝내려 할 때마다 별도 채점 하위 에이전트가 기록을 보고 「고쳐라」면 루프를 다시 돌림(최대 회수까지). 우리 흐름(2차 판정은 바깥에서 한 번, 탈락 결정)과 겹치고 「통과할 때까지 다시」 꼴이라 **쓰지 않음**.
- **모델 연결**: `model=` 에 `"provider:model"` 문자열 또는 `BaseChatModel` 인스턴스 ㉡문서. OpenAI 호환 끝점은 `langchain_openai.ChatOpenAI(base_url=…, api_key=…, model=…, temperature=…, top_p=…, max_tokens=…, seed=…, max_retries=…, timeout=…, extra_body={…}, use_responses_api=False, http_client=…)` ㉠소스. 주의 ㉠독스트링: ① 「모델 이름으로 Responses API 로 갈 수 있으니 OpenAI 호환 공급자에서는 `use_responses_api` 를 명시하라」 ② 「`reasoning_content` 같은 비표준 응답 칸은 추출·보존하지 않는다」 ③ vLLM 고유 인자는 `extra_body` 로.

### 2.2 대량 배치에서 쓸 때 — 비용·동시성·재시도·결정성·기록

- **요청당 고정 부담(도구 설명)**: 기본 도구 설명 원문 길이 합 ≈ 6,400자(영어 — ls 206 · read_file 987 · write 322 · edit 366 · delete 363 · glob 809 · grep 575+422+329 · execute 651 · task 1,072 · general-purpose 설명 346) ㉠소스 문자열 길이. 매개변수 JSON 스키마는 따로 붙음. 토큰으로는 대략 1.5천 이상(영어 4자/토큰 가정 — **추정, 실측 아님**). skills 를 켜면 SKILLS_SYSTEM_PROMPT 1,857자 + 목록이 더해짐 ㉠. 도구 목록이 매 요청 같으면 vLLM 접두 캐시가 이 몫의 프리필을 대부분 덮지만, **Solar 틀의 날짜 줄**(§0 ③)과 **도구 목록이 틀 안의 시스템 블록에 들어가는 위치**(Solar 틀은 시스템 블록 안에 도구 JSON 을 넣음 ㉠)에 따라 접두가 달라진다.
- **호출 수가 진짜 비용**: 단일 호출 생성은 단위당 1회. deepagents 의 점진 공개 skill 은 「skill 읽기 1회 + 생성 1회」로 최소 2회, 검사기 도구를 부르면 3~4회. 매 차례가 대화 전체를 다시 보내므로 프리필이 차례마다 누적된다(접두 캐시는 앞 차례 부분을 덮을 수 있음). **단위당 호출 수가 응답에 따라 달라져 처리량·예산 예측이 흔들린다** — 파일럿에서 「단위당 호출 수 분포·채택 1건당 입출력 토큰」을 재야 한다(지금 값 없음).
- **동시성**: 에이전트 하나 = LangGraph 실행 하나. 여러 단위는 `agent.abatch(inputs, config={"max_concurrency": N})` 또는 asyncio 세마포어로 돌림(LangChain Runnable 표준). `checkpointer=None`(기본)이면 상태 저장 없음 — 우리 재개는 spine 샤드 규약(§G4)이 맡으므로 그대로 둠. 끝점 하나의 적정 동시 요청 수는 서버 설정(배치 크기·GPU 수)에 달려 미확인 — 파일럿에서 잰다.
- **재시도(전송 계층)**: `ChatOpenAI(max_retries=…)` 가 openai 클라이언트의 백오프 재시도를 씀(연결 오류·429·5xx). 이것은 **전송 재시도**이고 §G3 의 「gen_failed 는 다음 시드로 다시」·D2-0441 의 「1차 검증 탈락분 재시도 1회」와 다른 층이다 — 기록에 층을 나눠 남겨야 한다(전송 재시도는 같은 열쇠, 내용 재시도는 `attempt` 가 바뀐 새 열쇠).
- **결정성**: `temperature`·`top_p`·`seed` 는 `ChatOpenAI` 칸 ㉠. 차례마다 다른 시드는 `wrap_model_call` 에서 `request.model_settings["seed"]` 로 ㉠. vLLM 은 「기본으로 재현성을 보장하지 않음」, 온라인 서빙에서 켤 수 있는 것은 batch invariance 뿐, 그것도 같은 하드웨어·같은 vLLM 판에서만 ㉡문서. 끝점 서버는 우리 통제 밖(Solar 는 Upstage 포크 vLLM 0.12.0 권장 ㉡카드) → **같은 요청 = 같은 출력은 캐시로만** 보장(§G4 「바이트 같은 재생성은 목표 아님」과 일치). deepagents·langchain 이 메시지에 붙이는 id 는 무작위이므로 열쇠에서 뺌.
- **추적·기록(LangSmith 없이)**: ① langsmith 는 필수 의존이지만 추적은 `LANGSMITH_TRACING`/`LANGCHAIN_TRACING_V2` 가 `"true"` 일 때만 켜짐 ㉠소스 — 실행 환경에서 비움(네트워크 단계라도 끝점 외 송신 금지). ② 차례 기록 = `wrap_model_call` 미들웨어에서 요청(메시지·도구 스키마 해시·샘플링·시드)·응답(글·도구 호출·finish_reason·usage)을 JSONL 로. ③ 원응답(HTTP 본문, `reasoning_content` 포함)은 `ChatOpenAI(http_client=httpx.Client(event_hooks=…))` 로 따로 — **Authorization 머리는 기록에서 지움**(D2-0441 ② 키를 로그에 쓰지 않음). 패키지 소스에서 원격 수집(posthog·telemetry) 문자열은 찾지 못함 ㉠grep(정적 확인일 뿐 — 파일럿에서 끝점 외 송신 차단 시험 필요).
- **구조화 출력**: `response_format=` 은 모델 프로필에 따라 공급자 JSON 스키마 또는 「도구 호출로 흉내」 전략이 됨(후자면 호출·토큰이 더 듦). 끝점에서 어느 쪽이 되는지는 미확인 — 파일럿 확인 항목.

### 2.3 대량 데이터 생성에 에이전트 하네스 — 장단점과 대안

| 길 | 장점 | 단점(우리 조건) | 판단 |
|---|---|---|---|
| **에이전트 하네스(deepagents)** | 도구로 원문 조회·검사기 자체 확인, skill 파일을 판으로 관리, 미들웨어로 캐시·기록·호출 상한을 한 자리에 | 요청당 고정 부담·가변 호출 수(§2.2), 판 변화가 잦음(§0 ⑥), 「trust the LLM」 보안 모델, 루프 안 재시도가 흐름 고정과 부딪침(§0 ⑤) | **사람 결정(D2-0441 ③)으로 채택된 틀 — 생성 칸에만, 최소 꼴로**(§2.5) |
| **단순 프롬프트 파이프라인 + 검사기**(우리 계약 판 1, v1 방식) | 단위당 호출 1회, 예측 가능, 캐시 열쇠 단순 | 도구·자체 확인 없음 | **파일럿의 대조 갈래로 반드시 둠** — 에이전트가 사 오는 몫을 재는 기준선 |
| **DSPy 3.5.0**(MIT, 2026-11-10 ㉠) + GEPA | 프롬프트(=skill 본문) 자동 최적화. GEPA 는 6과제에서 GRPO 보다 평균 6%·최대 20% 높고 롤아웃 최대 35배 적음, MIPROv2 보다 10% 넘게 높음 ㉡초록(arXiv:2507.19457 v2) | 지표가 LLM 판정이면 판정기에 맞춘 과적합(굿하트). DSPy 는 litellm 을 선택 의존으로 둠 — litellm 은 2026-03-24 PyPI 판 1.82.7·1.82.8 이 악성으로 바뀐 공급망 사고가 있었음 ㉡보안 보고 | **실행 의존으로 들이지 않음**. 최적화 착상(반성적 지시 개선 + 확인 셋)만 빌림. 독립 `gepa` 0.1.4(MIT, 2026-07-15 ㉠)는 2회차 이후 선택지 |
| **ACE**(Agentic Context Engineering, arXiv:2510.04618) | 「플레이북」을 실행 피드백으로 고쳐 감 — 에이전트 +10.6%, 금융 +8.6%, 정답 표지 없이도 적응 ㉡초록. 반복 재작성으로 세부가 지워지는 「context collapse」·짧게 줄이며 도메인 지식이 빠지는 「brevity bias」 경고 | 대상이 에이전트 과제·금융 — 우리(사실 보존 재서술·문답)와 조건 다름 | skill 개정 때 「통째로 다시 쓰지 말고 항목 단위로 더하고 고친다」는 원칙만 빌림 |
| **AgentInstruct**(arXiv:2407.03502) | 에이전트 흐름으로 2,500만 쌍 생성 → Mistral-7B 후속 학습(Orca-3)에서 AGIEval +40%·MMLU +19%·GSM8K +54% 등(Mistral-7b-Instruct 대비) ㉡초록 | **다양성·난도**가 목적인 후속 학습 데이터 — 뜻 보존이 목적인 CPT 재서술과 조건이 다름 | 에이전트 생성의 선행 사례로만 인용 |
| **distilabel**(Apache-2.0) | 생성·AI 피드백 파이프라인 | 마지막 판 1.5.3 = 2025-01-28 ㉠ — 정체(저장소 10-30 조사와 같음) | 채택 안 함 |
| **Bespoke Curator**(Apache-2.0, 0.1.31 = 2026-10-25 ㉠) · **NeMo Data Designer**(Apache-2.0, 0.10.0 = 2026-11-02 ㉠) | 캐시·배치 생성 틀 | 10-30 조사: Data Designer 는 원격 수집 기본 켜짐 ㉠(그때 소스). 하네스를 이미 deepagents 로 정함 | 채택 안 함(새 근거 없음 — 10-30 판단 유지) |

**SkillsBench**(arXiv:2602.12670) ㉡초록: 큐레이션한 skill 은 평균 통과율 33.9% → 50.5%(+16.6%p), 구성별 +4.1~+25.7%p, 영역별 편차 큼(v1 초록: 소프트웨어 +4.5%p ~ 의료 +51.9%p, 84과제 중 16과제는 오히려 하락), **모델이 스스로 지은 skill 은 평균 이득 없음**(v1), 모듈 3개 이하의 좁은 skill 이 방대한 묶음보다 나음. 조건: 결정적 검증기가 있는 에이전트 과제(코드·데이터 처리 등), 18개 모델-하네스 구성 — 한국어 재서술·문답 생성은 없음. → 우리 값이 아니다. 다만 「skill 은 짧고 좁게, 사람이 다듬은 것, 효과는 과제마다 재야 함, 일부는 해롭다」는 방향은 그대로 옮길 만함.

### 2.4 skill·도구 최적화를 파일럿에서 체계적으로

선행 연구에서 「CPT 생성 skill 최적화 절차」를 그대로 다룬 것은 찾지 못했다 — **아래 절차는 우리가 처음 정하는 것**이다(GEPA·DSPy 의 학습/검증 셋 분리, SkillsBench 의 짝 비교, ACE 의 항목 단위 개정에서 착상만 빌림).

1. **판 관리**: skill = 저장소 파일 `…/skills/<원천·유형>/SKILL.md`, 머리 `metadata.version` + 본문 sha256. 도구(원문 조회·검사기)는 코드 판(도구 `contract_version`). 생성 요청 기록·열쇠에 `{skill: {name, version, sha256}, tools: [{name, schema_sha256}]}` 를 넣음(§G4 의 `prompt{id, sha256}` 자리를 넓힘).
2. **셋 나눔**: 파일럿 조각을 해시로 「최적화 셋」과 「확인 셋」으로 미리 나눔(원천·유형 층화). 고치는 동안은 최적화 셋만 보고, 채택 판정은 확인 셋으로 한 번. 확인 셋의 사람 감사 표본은 Q2-154(감사 표본) 규칙을 따름.
3. **짝 비교**: 판 A·B 를 같은 조각·같은 시드·같은 모델로 돌려 단위별 짝 차이로 비교(부트스트랩 신뢰구간). 대조 갈래 = 단일 호출(에이전트 없음, 같은 skill 본문을 프롬프트로).
4. **지표**(모두 단위 장부에서 셈): ① 1차(결정적) 통과율 ② 2차 판정 통과율 ③ 사람 감사로 본 판정 정밀도(판정이 통과시킨 것 중 실제 맞는 몫 — 판정에 맞춘 과적합을 잡는 유일한 장치) ④ 채택 1건당 입출력 토큰·단위당 호출 수 ⑤ 다양성(재서술 — rephrase.md 의 다양성 measure) ⑥ 거절·빈 양식 몫. ①②만 오르고 ③이 떨어지면 기각.
5. **회차 상한**: 고치는 회차 수를 미리 정함(무한 조정 = 확인 셋 오염). → 사람이 정할 것 [3].
6. **개정 방식**: 실패 사례를 보고 skill 에 항목을 더하거나 고침(통째로 다시 쓰지 않음 — ACE 의 context collapse 경고). 모델이 스스로 skill 을 다시 쓰게 하는 자동 최적화는 1회차에 쓰지 않음(SkillsBench: 스스로 지은 skill 평균 이득 없음).

### 2.5 흐름의 어느 칸에 에이전트를 두나 — 추천

| 칸 | 추천 | 이유 |
|---|---|---|
| 생성 | **에이전트(최소 꼴)**: deepagents 의 기본 파일 도구·`task`·general-purpose 하위 에이전트를 끄고, skill 본문은 우리 코드가 시스템 프롬프트에 직접 넣음(점진 공개 안 씀). 도구는 둘만 — ① 원문 조회(같은 문서의 앞뒤 조각 읽기, 읽기 전용) ② 결정적 검사기 자체 확인. 모델 호출 상한을 미들웨어로(사람이 정할 것 [2]) | 사람 결정 D2-0441 ③ 을 지키면서 호출 수·고정 부담·보안 면을 최소로. 「생성 칸만 에이전트」가 에이전트의 이점(도구로 자체 확인)이 실제로 있는 유일한 칸 |
| 1차 검증 | **코드**(결정적 검사기 — 계약 판 1 그대로) | 결정적·무료·재실행 같음. 에이전트에 맡길 이유 없음 |
| 1차 재시도 | **코드가 정함**: 1차 탈락 단위에 한 번, 새 `attempt` 열쇠로 생성 칸(에이전트)을 다시 부름. 탈락 이유(검사 id)를 다음 요청에 넣을지는 파일럿 비교 | 흐름 고정(D2-0441 ④) |
| 2차 검증 | **같은 모델의 단일 호출 판정**(D2-0442 — 생성과 같은 모델, 고정 프롬프트 판, `temperature=0`, 예/아니오 꼴 구조 출력) — 에이전트 아님. 생성 대화와 **분리된 새 대화**로 부름(skill·생성 지시·도구 기록을 넣지 않음) | 판정은 감사·재현이 쉬워야 하고(호출 1회 = 열쇠 1개), 판정기에 도구·루프를 주면 비용이 늘고 판정 분산이 커짐. 같은 모델이라 자기 선호 위험이 있으므로 §2.9 의 완화 묶음을 함께 |

- **대안(채택 안 함)**: ⓪ 다른 계열 판정 — D2-0442 로 폐기됨(측정용 교차 판정만 사람이 정할 것 [4]로 물음). ⓐ 생성·판정 모두 에이전트 — 판정 비용·분산 증가, 이득 근거 없음. ⓑ 하위 에이전트로 「생성 에이전트가 판정 하위 에이전트를 부름」 — 2차 판정이 루프 안으로 들어가 「탈락 결정」이 아니라 「통과할 때까지 다시」가 됨(흐름 위반). ⓒ `RubricMiddleware` — 같은 이유.
- **에이전트가 단일 호출보다 낫다는 근거는 아직 없다**(우리 과제에서). 파일럿 대조 갈래(§2.4 ③)가 그 근거를 만든다. 대조 갈래가 같거나 낫다면 「생성 칸도 단일 호출 + skill 파일」로 줄이는 것을 사람에게 다시 묻는다.

### 2.6 Solar-Open-100B 라이선스 (HF rev `1f591439…`, LICENSE sha256 `de031be8…` ㉠)

- **이름**: 「Upstage Solar License」(HF 카드 `license: other`, `license_name: upstage-solar-license` ㉠). 2026-01-16 커밋 「Update LICENSE」 전에는 「Solar-Apache License, Version 2.0」이라는 이름이었고 §4(e) 조항은 같음 ㉠(옛 판 대조). ScanCode 라이선스 DB 는 `LicenseRef-scancode-upstage-solar-2026-01-16`, 분류 「Permissive」 ㉠.
- **구조**: Apache-2.0 조항을 「기본적으로 모두 채택」하고 §4(e) 를 더함 ㉡원문 전문.
- **상업 사용**: 허용(전문: 「including the principle of allowing commercial use」) ㉡.
- **§4(e) 원문 요지** ㉡: 「If You distribute or make available a Derivative Work that is an artificial intelligence model created, trained, fine-tuned, or otherwise improved using the Work (the "Derivative AI Model")」 → (i) 이름이 「Solar」로 시작(예 Solar-MyModel-v1) (ii) 관련 웹사이트·UI·문서에 「Built with Solar」를 눈에 띄게 (iii) 라이선스 사본·원 저작권 고지·NOTICE 동봉. §6: Solar 이름 사용이 Upstage 의 후원·보증을 암시하면 안 됨.
- **생성물로 다른 모델을 학습하는 것**: 원문은 **출력(output)을 직접 언급하지 않는다** ㉠(전문에 output 조항 없음). 해석 둘: ⓐ 좁게 — Work = 가중치·코드이고 생성 글은 Work 가 아니므로, 생성 글로 학습한 모델은 Work 의 「Derivative Work」(Apache 정의: Work 에 「based on (or derived from)」)가 아님 → 의무 없음. ⓑ 넓게 — 「created, trained … **using the Work**」가 「Work 로 만든 데이터로 학습」까지 덮음 → 이름·표시 의무. **어느 쪽인지 원문·카드·검색으로 확정하지 못함(미확인)**. 업스테이지 공식 해석·FAQ 도 찾지 못함.
- **판정(2차 검증)에만 쓸 때**: Solar 의 출력은 「예/아니오」로 탈락만 정하고 학습 글에 들어가지 않는다. 넓은 해석 ⓑ 의 「otherwise improved using the Work」가 걸러 낸 데이터까지 덮는다고 보기는 더 멀다 — 그래도 **법적 확인은 아님**.
- **기술 보고서**: arXiv:2601.07022(Solar Open Technical Report). 카드: 102.6B 전체·12B 활성 MoE, 사전학습 19.7T 토큰, 128k, 최소 A100 80GB × 4 ㉡카드.

### 2.7 Qwen3.5-122B-A10B 라이선스

- 정식 이름 `Qwen/Qwen3.5-122B-A10B`(생성 2026-02-24, 마지막 수정 2026-04-24, rev `dc4d3484…` ㉠). FP8·GPTQ-Int4 판이 따로 있음 ㉠. `pipeline_tag: image-text-to-text`(시각-언어 모델) ㉠ — 텍스트로만 씀(카드의 vLLM `--language-model-only` 선택지 ㉡).
- 라이선스 Apache-2.0 — LICENSE 원문은 Apache 2.0 표준 글 + 「Copyright 2026 Alibaba Cloud」, **출력 사용·이름 의무 같은 추가 조항 없음** ㉠(grep 「output」「Derivative AI」 없음). 생성물로 다른 모델 학습 허용(Apache-2.0 은 출력에 조건을 달지 않음), 상업 제한 없음. config `training_licenses` 에 듦.

### 2.8 두 모델의 공개 수치와 생각 모드 끄기

**공개 수치(모두 개발사 자체 보고 — 측정 조건이 우리와 다름, 우리 값 아님)**

| 모델 | 한국어 | 지시 따르기 | 조건 |
|---|---|---|---|
| Solar-Open-100B | KMMLU 73.0 · KMMLU-Pro 64.0 · CLIcK 78.9 · HAE-RAE v1.1 73.3 · KoBALT 44.3 · **KBL(법) 65.5** · KorMedMCQA 84.4 · Ko Arena Hard v2 79.9(자체) ㉡카드 | **Ko-IFEval 87.5** · IFEval 88.0 · IFBench 53.7 ㉡카드 | 비교 대상 gpt-oss-120b(high/medium)·GLM-4.5-Air. 생각 수준(reasoning_effort) 표기 없음 — 기본 high 로 보이나 **미확인** |
| Qwen3.5-122B-A10B | 한국어 단독 수치 **없음**. 다국어: MMMLU 86.7 · MMLU-ProX(29개 언어 평균) 82.2 · INCLUDE 82.8 · NOVA-63 58.6 · WMT24++(55개 언어) 78.3 ㉡카드 | IFEval 93.4 · IFBench 76.1 · MultiChallenge 61.5 · MAXIFE(영어+다국어 23설정) 87.9 ㉡카드 | 생각 모드 여부 표기 없음 — 기본 생각 모드로 보이나 **미확인** |

- 두 모델을 같은 조건에서 잰 한국어 비교는 공식 자료에서 찾지 못함. 제3자 집계 사이트(llmbase.ai)에 두 모델 비교가 있으나 측정 조건 불명 — 수치를 옮기지 않음 ㉢.
- **두 표의 IFEval·IFBench 는 같은 이름이지만 측정 설정이 같다는 보장이 없어 직접 비교하지 않는다.** 생각 모드를 끄면 수치가 달라질 수 있다(우리는 끄고 씀). → 우리 과제 파일럿(사실 보존 통과율)이 유일한 비교 근거.

**생각 모드 끄기(OpenAI 호환 요청)**

| 모델 | 끄는 법 | 근거 | 주의 |
|---|---|---|---|
| Qwen3.5-122B-A10B | `extra_body={"chat_template_kwargs": {"enable_thinking": False}}` → 틀이 `<think>\n\n</think>\n\n` 을 미리 넣음 | 카드 「Instruct (or Non-Thinking) Mode」 ㉡, 틀 ㉠. 카드: Qwen3 의 `/think`·`/nothink` 소프트 스위치는 공식 지원 안 함 ㉡ | 카드 권장 샘플링(비생각·일반): temperature 0.7, top_p 0.8, top_k 20, min_p 0, presence_penalty 1.5 ㉡ — presence_penalty 를 높이면 「언어 섞임」이 생길 수 있다고 카드가 경고 ㉡ → 한국어 생성에서는 파일럿으로 확인 |
| Solar-Open-100B | `extra_body={"chat_template_kwargs": {"reasoning_effort": "minimal", "default_system_prompt": False}}` → 틀이 `<\|begin\|>assistant<\|think\|><\|end\|>` 빈 생각 블록을 넣음(`"low"` 도 같음) | 틀 ㉠(카드에는 끄는 법 설명 없음) | 기본값 `reasoning_effort="high"` ㉠. 카드 권장 샘플링 temperature 0.8, top_p 0.95, top_k 50 ㉡(생각 모드 기준인지 표기 없음). 서버가 Upstage 포크 vLLM + 자체 logits processor 로 떠 있으면 틀 처리가 다를 수 있음 — **끝점에서 실제로 꺼지는지 미확인** |

- 공통: vLLM 서버가 `--reasoning-parser` 로 떠 있으면 생각 글은 `reasoning_content` 칸으로 가고 `ChatOpenAI` 는 그것을 버림 ㉠ → 꺼졌는지 응답 글만 보고는 모름. 파일럿 0번 검사: 원응답 기록에서 `reasoning_content` 비었는지 + `usage.completion_tokens` 가 글 길이와 맞는지.
- 도구 호출: Solar 는 `--enable-auto-tool-choice --tool-call-parser solar_open`(Upstage 포크) ㉡카드, Qwen3.5 는 `--enable-auto-tool-choice --tool-call-parser qwen3_coder` ㉡카드. **두 끝점이 이 인자로 떠 있는지 미확인** — 아니면 에이전트(도구 호출)가 안 됨.

### 2.9 같은 모델이 판정할 때 — 자기 판정 위험을 줄이는 방법(D2-0442 전제)

위험: 같은 모델은 자기 출력을 알아보고 높게 칠 수 있고(Panickssery 2404.13076 — 자기 인식 능력과 자기 선호가 함께 커진다는 보고, 저장소 11-11 조사의 검색 요약 ㉡), 생성 때 놓친 오류(같은 지식 공백·같은 오독)를 판정 때도 놓친다(오류의 상관). 우리 과제 조건(한국어 법령·판례 재서술, 같은 모델 판정)에서 잰 값은 없다 — **선행 연구 없음, 파일럿이 처음 재는 값**.

| 방법 | 무엇을 줄이나 | 비용 | 추천 |
|---|---|---|---|
| ① **결정적 검사를 판정 앞에 두껍게**: 숫자·날짜·법조문 번호·사건번호·기관명·부정어(「아니한다」 등)의 보존을 코드로 대조, 판정은 코드가 못 보는 뜻 보존만 맡김 | 판정기가 놓칠 수 있는 오류 중 기계로 잡히는 몫 전부(모델과 무관) | 낮음(계약 판 1 검사기 확장) | **채택** — 갈래 비교의 공정한 주 지표도 됨 |
| ② **판정 대화 분리·출처 가림**: 생성 대화 이력·skill·도구 기록을 넣지 않은 새 대화, 「네가 쓴 글」이라고 밝히지 않음, 원문·후보의 자리 표시를 고정(「글 A·글 B」) | 자기 출력 맥락에서 오는 확증 경향(자기 인식 자체는 문체로도 일어나 다 막지는 못함) | 거의 없음 | **채택** |
| ③ **판정을 쪼개고 근거를 인용시킴**: 양방향 함의(rephrase `rj-1`)를 유지하되 「후보 글의 주장마다 원문 근거 구간을 그대로 인용」을 요구 → 인용이 원문에 실제로 있는지 코드로 대조, 인용 못 한 주장이 있으면 탈락 | 「대충 맞다」식 관대 판정 — 판정 출력의 일부를 결정적으로 검증 가능하게 만듦 | 판정 출력 토큰 증가 | **채택**(qagen 은 질문→답 구간 왕복이 같은 구실) |
| ④ **망가뜨린 표본으로 판정기 재현율 확인**: 원문에서 사실 하나를 바꾼 후보(숫자·부정·주체 바꿈)를 코드로 지어 섞고, 판정이 몇 %를 잡는지 갈래마다 잼(config 에 이미 `synth.run_guards.calibration_corrupted` 자리 ㉠) | 「판정이 다 통과시키는」 판정기를 대량 생성 전에 걸러냄 | 낮음(생성 호출 없음 — 판정 호출만) | **채택** — 갈래마다 따로(판정기가 갈래마다 다르므로) |
| ⑤ **사람 감사로 판정기 보정**: 갈래마다 같은 규칙으로 뽑은 표본(Q2-154)을 사람이 맞음/틀림으로 매겨 판정 정밀도(통과시킨 것 중 맞는 몫)·재현율을 잼. 갈래 선택·대량 생성 승인 기준은 이 값 | 자기 선호가 남긴 최종 오류율을 직접 잼 | 사람 시간(갈래 수 × 표본) | **채택** — 갈래 비교의 주 지표 |
| ⑥ 판정을 여러 번(다른 시드·다른 프롬프트 판) 돌려 만장일치만 통과 | 우연 통과 | 판정 호출 ×k | 보류 — ④⑤ 결과가 판정 재현율 부족을 보일 때만 |
| ⑦ 측정용 교차 판정: 파일럿 표본만 상대 모델로도 판정해 「자기 판정 통과 − 교차 판정 통과」로 자기 선호 크기를 잼(채택 결정에는 쓰지 않음) | 자기 선호의 크기를 숫자로 — 논문의 한계 절 근거 | 표본 판정 호출만 | 사람이 정할 것 [4] — 「모델 섞지 않음」의 범위 문제 |

## 3. 채택하지 않은 것(이유)

- **deepagents 의 점진 공개 skill 로딩을 그대로 쓰기** — 단위당 호출 +1, 모델이 skill 을 안 읽거나 일부만 읽을 수 있음(비결정). skill 파일 형식(SKILL.md·머리)은 그대로 쓰되 로딩은 우리 코드가.
- **`FilesystemBackend`·`LocalShellBackend`** — 디스크·셸 노출(소스 경고), `.env` 키를 읽을 수 있음. `StateBackend`(가상) 또는 도구 직접 정의.
- **`write_todos`(계획)·`general-purpose` 하위 에이전트·`SummarizationMiddleware` 기본값** — 단위 하나가 짧은 일이라 계획·위임·요약이 필요 없고 호출만 늘림. 요약은 모델 호출을 부르는 미들웨어라 켜지면 비용·비결정이 생김(문맥이 길어질 때 작동 — 상한으로 막을 일).
- **`RubricMiddleware`·하위 에이전트 판정** — 2차 판정을 루프 안으로 넣음(흐름 위반, §2.5).
- **다른 계열 판정** — D2-0442 로 폐기(측정용 교차 판정만 [4]로 물음).
- **DSPy·litellm·distilabel·Curator·Data Designer 를 실행 의존으로** — §2.3.
- **최신 판(0.7.35·langchain 1.5.0)** — 공개 14일 미만(2주 규칙).
- **제3자 집계 사이트 수치** — 측정 조건 불명 ㉢.

## 4. 사람이 정할 것 (Q2 등록 제안 — 번호는 조율자가 매김, 지금 마지막 = Q2-160; Q2-159 「다른 계열 검사를 얼마나」는 D2-0442 로 전제가 바뀌어 다시 써야 함)

```
── 사람이 정할 것 [1] ──
  변수      : 「Solar-Open-100B 갈래의 생성물을 학습 데이터로 넘길지」(D2-0442 로 Solar 갈래 = 생성·재시도·판정 모두 Solar)
  지금 값   : D2-0441·0442 — 두 모델 갈래를 파일럿에서 전체 비교해 고름. 그러나 config base_model.training_licenses(D2-0388) =
              Apache-2.0·MIT·BSD 만, 생성 공통 §G6 precheck 가 생성 모델에도 같은 목록 → Solar(license: other)는 지금 설계로 통과 못 함
  후보      : (가) Solar 갈래를 파일럿에서 뺌 — Qwen3.5-122B-A10B 갈래만. 권리 문제 없음, 그러나 사람이 정한 「모델별 갈래 비교」가 사라짐
              (나) Solar 갈래도 파일럿·대량 생성 후보 — 고르면 배포 모델 이름 「Solar…」·「Built with Solar」 표시를 감수하고 D2-0388 을 고침
              (다) Solar 갈래는 파일럿에서 **측정용으로만** 돌림(산출을 CPT 학습·mix 에 넘기지 않음 — precheck 예외를 파일럿 범위로 한정)
                  + Upstage 에 출력 학습 해석을 서면으로 물음. 대량 생성에 Solar 를 고르는 일은 답을 받은 뒤
  선행 연구 : 저장소 안 docs/research/2026-10-30_datagen-external-solutions.md(Kanana-2·HyperCLOVA X SEED 를 같은 이유로 기각),
              config training_licenses 주석 / 저장소 밖 Solar LICENSE §4(e)(출력 언급 없음 — 해석 갈림, 공식 해석 못 찾음)
  영향      : 논문·배포 모델 이름, 허용 라이선스 기준, 파일럿 갈래 수, 파일럿 산출의 쓰임
  추천      : (다) — 사람이 정한 갈래 비교를 지키면서 권리 위험을 학습 산출 밖에 둠(측정만으로는 「Derivative AI Model 배포」가 생기지 않음)
  되돌리기  : 가능 — 측정용 산출은 학습에 안 들어가므로 무를 것이 없음. 대량 생성 뒤 (나)로 가면 그 산출을 섞은 학습 결과 전체가 이름 의무를 짐
```

```
── 사람이 정할 것 [2] ──
  변수      : 「생성 에이전트가 루프 안에서 검사기를 스스로 돌려 고치는 것을 허용할지, 허용하면 단위당 모델 호출 상한」
  지금 값   : 정하지 않음. 흐름(D2-0441 ④)은 「1차 탈락분 재시도 1회」. deepagents 기본 recursion_limit = 9,999 ㉠
  후보      : (가) 루프 안 검사기 금지 — 생성 칸 = 원문 조회 도구만, 단위당 호출 상한 2(조회 1 + 답 1). 재시도는 바깥 1회뿐
              (나) 루프 안 검사기 허용, 단위당 호출 상한 3 — 루프 안 자체 확인을 「1차 재시도 1회」로 셈(바깥 재시도 없음)
              (다) 루프 안 검사기 허용(상한 3) + 바깥 재시도 1회 별도 — 실질 재시도 최대 2회
  선행 연구 : 저장소 안 generation-common.md §G3(검사 통과까지 다시 뽑으면 검사기가 못 잡는 오류 쪽으로 쏠림) /
              저장소 밖 선행 연구 없음 — 우리가 처음 정하는 값
  영향      : 2차 판정이 잡아야 할 오류 분포, 단위당 비용 예측, 「재시도 1회」 기준의 뜻
  추천      : (나) — 에이전트를 쓰는 이유(도구로 자체 확인)를 살리면서 재시도 총량을 지금 기준(1회)에 묶음
  되돌리기  : 가능 — 미들웨어 설정값, 캐시는 열쇠가 달라 섞이지 않음
```

```
── 사람이 정할 것 [3] ──
  변수      : 「skill·도구를 파일럿에서 몇 회차까지 고치고, 무엇을 넘으면 새 판을 채택할지」
  지금 값   : 정하지 않음
  후보      : (가) 최대 2회차, 채택 = 확인 셋에서 2차 판정 통과율이 오르고(짝 비교 신뢰구간이 0 위) 사람 감사 정밀도가 떨어지지 않음
              (나) 최대 3회차, 같은 채택 기준
              (다) 회차 제한 없이 확인 셋 통과율이 멈출 때까지 — 확인 셋에 맞춘 과적합 위험
  선행 연구 : 저장소 밖 GEPA(arXiv:2507.19457 — 학습/검증 셋 분리, 적은 롤아웃), SkillsBench(2602.12670 — skill 효과는 과제마다
              다르고 일부는 해로움). 우리 값은 선행 연구 없음 — 우리가 처음 정하는 값
  영향      : 파일럿 일정(회차마다 생성 + 감사 사람 시간), 대량 생성 시작 시점
  추천      : (가) — 사람 감사 시간이 회차마다 들고(Q2-154), 2회차면 「대조 갈래 대비 이득이 있나」를 판정하기에 충분
  되돌리기  : 가능 — 회차를 늘리는 것은 언제든, 채택한 판은 판 번호로 되돌림
```

```
── 사람이 정할 것 [4] ──
  변수      : 「파일럿에서 자기 판정의 치우침을 재려고, 표본만 상대 모델로 교차 판정해도 되나」(채택 결정에는 쓰지 않는 측정)
  지금 값   : D2-0442 — 한 실행 안에서 모델 섞지 않음. 측정용 교차 판정의 허용 여부는 정하지 않음
  후보      : (가) 하지 않음 — D2-0442 를 글자 그대로. 자기 선호 크기는 사람 감사(§2.9 ⑤)로만 간접 추정
              (나) 파일럿 표본(감사 표본과 같은 것)만 상대 모델로 판정 — 별도 측정 실행(생성 실행과 분리, 탈락 결정에 안 씀)
              (다) 대량 생성에서도 일부 표본을 상시 교차 판정 — 감시 지표로
  선행 연구 : 저장소 밖 Panickssery 2404.13076(자기 선호 존재). 우리 조건에서 크기를 잰 연구는 없음 — 우리가 처음 재는 값
  영향      : 논문의 한계 절 근거(같은 모델 판정의 치우침 크기), 갈래 선택의 해석, 원격 끝점 호출 수(표본만이라 작음)
  추천      : (나) — 실행 안의 결정은 한 모델(D2-0442)로 두면서, 그 결정의 치우침을 적은 비용으로 숫자로 남김
  되돌리기  : 가능 — 측정 실행은 생성 산출에 영향 없음
```

## 5. 미결

0. Solar 끝점이 HF 공개 틀(rev `1f591439…`)과 같은 틀을 쓰는지 — `enable_thinking` 이 동작한다는 조율자 확인 ㉢은 HF 틀과 맞지 않음. 렌더된 프롬프트 토큰 수(`usage.prompt_tokens`)로 날짜 줄·기본 시스템 프롬프트가 들어가는지 확인.
1. 두 끝점의 서버 기동 인자(도구 호출 파서·생각 파서·`chat_template_kwargs` 허용·기본 틀 인자)와 vLLM 판 — 인증 키가 들어온 뒤 파일럿 0번 검사(`/v1/models`, `/version`, 도구 호출 1건, 생각 끔 1건).
2. 끝점별 적정 동시 요청 수·처리량(채택 1억 토큰당 시간) — 파일럿에서 잼. 끝점이 다른 사용자와 공유되는지 미확인(자원 조율 필요 여부).
3. Solar 출력 학습의 라이선스 해석 — 미확인(§2.6). 법무·Upstage 확인 대상.
4. 두 모델 공개 수치의 생각 모드 설정 — 미확인(§2.8).
5. langchain·deepagents 의 끝점 외 송신 없음 — 정적 grep 만 함. 파일럿에서 끝점만 열고 나머지 송신을 막은 채 실행해 확인.
6. 구조화 출력이 끝점에서 JSON 스키마 강제(guided decoding)로 되는지, 도구 흉내로 되는지.
7. 2주 규칙 조합(deepagents 0.7.32 + langchain 1.4.7 …)의 실제 해석·동작 — 반입 회차에서 잠금 파일·해시로 확인. 닫힘 60개 꾸러미의 라이선스 일괄 대조도 그때.

## 6. 참고문헌(확인 수준)

- deepagents — PyPI JSON https://pypi.org/pypi/deepagents/json (㉠ 2026-11-11), 휠 0.7.35 소스 `graph.py`·`middleware/skills.py`·`middleware/filesystem.py`·`middleware/subagents.py`·`middleware/rubric.py`·`backends/filesystem.py`·`profiles/harness/harness_profiles.py` (㉠ 읽음), README(휠 METADATA ㉠), 문서 https://docs.langchain.com/oss/python/deepagents/overview · /skills · /models (㉡ 2026-11-11 조회), 저장소 https://github.com/langchain-ai/deepagents
- langchain 1.5.0 휠 `agents/middleware/*`(㉠), langchain-openai 1.7.4 휠 `chat_models/base.py`(㉠), langsmith 0.14.17 휠 `utils.py`(㉠), 각 PyPI JSON(㉠ — 판·날짜·라이선스·의존)
- Agent Skills 규격 https://agentskills.io/specification (deepagents 문서가 가리킴 — 직접 열어 보지 않음)
- vLLM 재현성 https://docs.vllm.ai/en/latest/usage/reproducibility.html (㉡ 2026-11-11)
- Solar-Open-100B — HF API https://huggingface.co/api/models/upstage/Solar-Open-100B (㉠), LICENSE·README·chat_template.jinja·generation_config.json @ `1f591439b14055004d1a5d1a975608953a022fea` (㉠ 원문), 옛 LICENSE @ `c03acaddff`(㉠ 대조), 커밋 기록 API(㉠), ScanCode LicenseDB https://scancode-licensedb.aboutcode.org/upstage-solar-2026-01-16.json (㉠), Solar Open Technical Report arXiv:2601.07022(본문 읽지 않음 — 카드가 인용)
- Qwen3.5-122B-A10B — HF API https://huggingface.co/api/models/Qwen/Qwen3.5-122B-A10B (㉠), LICENSE·README·chat_template.jinja·generation_config.json @ `dc4d348443bc740c68e2d77492492c11606384d5` (㉠ 원문)
- SkillsBench, arXiv:2602.12670 (v1·최신 초록 ㉡) · GEPA, arXiv:2507.19457 v2 (초록 ㉡) · ACE, arXiv:2510.04618 (초록 ㉡) · AgentInstruct, arXiv:2407.03502 (초록 ㉡) · Panickssery et al., arXiv:2404.13076 (저장소 11-11 조사 인용)
- DSPy 3.5.0·gepa 0.1.4·distilabel 1.5.3·bespokelabs-curator 0.1.31·data-designer 0.10.0 — 각 PyPI JSON (㉠)
- litellm 공급망 사고(2026-03-24, 1.82.7·1.82.8) — https://snyk.io/articles/poisoned-security-scanner-backdooring-litellm · https://research.jfrog.com/post/litellm-compromised-teampcp/ (㉡ 검색 요약 — 본문 정독 안 함)
- 제3자 모델 비교(옮기지 않음 ㉢): https://llmbase.ai/compare/qwen3-5-122b-a10b-non-reasoning,solar-open-100b-reasoning/
- 저장소 안: `docs/plan/rebuild-plan.md` D2-0441·D2-0388 · `docs/design/generation-common.md` §G3~G6 · `docs/research/2026-10-30_datagen-external-solutions.md` · `docs/research/2026-11-11_rephrase-tool-deep-review.md` · `recipes/police/config.yaml`(`base_model.training_licenses`) · v1 `dsm/pipeline/stages/s03_augment/_s03lib/serving.py`(읽기만 — 원격 엔진이 모든 모델에 `enable_thinking: False`)
- 생성 규모(수억 토큰)의 정본: `docs/plan/compute-budget.md` 를 직접 확인(이 문서에 옮기지 않음)
