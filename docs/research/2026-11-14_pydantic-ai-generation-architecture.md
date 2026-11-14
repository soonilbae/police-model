# Pydantic AI 로 바꿀까 — 심층 재검증과, 공통 엔진 + 생성기 묶음(skill·도구)으로 짜는 확장 가능한 생성 도구 구조 (2026-11-14 조사)

> **박제 문서.** 이 날짜 기준 조사다. 값이 달라지면 새 문서로 정정한다.

- 작성: 2026-11-14(한국 시각) · 조사 역할(횡단).
- 요청: 사람 지시 「소프트웨어 아키텍처를 정리하자. 프레임워크를 Pydantic AI 로 바꾸는 안을 심층 분석하고, 프레임워크를 기반으로 앞으로 확장성을 지원하는 생성 도구 구조를 수립하자.」 + 같은 날 사람 추가 지시(조율자 전달) 「다르게쓰기, CPT 문답, SFT 문답, RL 문답, 최종 평가 문답 등의 공통 부분은 코드로 구현하고, 각각의 개별 역할은 skill·도구 형태로 지원하도록 구조를 바꾸는 방안을 검토하라.」 — §3 이 이 방향을 중심으로 쓰였다.
- **먼저 읽고 인용만 한 저장소 문서(다시 조사하지 않음)**: `docs/research/2026-11-14_generation-framework-architecture.md`(이하 「앞선 검토」 — 자체 경량 추천, Pydantic AI 는 「판 변동·어댑터 필요」로 낮게 봄), `2026-11-12_deepagents-generation-harness.md`(이하 「하네스 조사」), `docs/design/generation-common.md`(§G1·G3·G4·G5·G6), `docs/tools/rephrase.md`·`qagen.md`, 장부 D2-0442·0443·0453·0464·0466~0469, `docs/design/architecture.md`(rl·verifier 줄), `recipes/police/config/{synth,rephrase,qagen,rl}.yaml`.
- **수치 표기**: ㉠ = 이번에 내가 잰 값(코드·장부·PyPI JSON·`uv pip compile`·실험) · ㉡ = 원문(공식 문서·변경 기록·설계 문서)에서 읽은 값 · ㉢ = 남이 계산한 값(옮기지 않고 「직접 확인」 경로만) · **[추론]** = 측정 아님.
- **한 것과 안 한 것**: `pmodel run`·원격 모델 호출 없음. 저장소 파일은 이 문서 하나만 새로 씀(다른 파일 수정·커밋 없음). 프로젝트 `.venv`·`envs`·`uv.lock`·`pyproject` 를 건드리지 않음. 실험은 저장소 밖 임시 폴더 `/home/knpu/.claude/jobs/e23e1d7f/tmp/pydai/`(이하 「실험 폴더」)의 임시 가상환경(`venv/`, Python 3.12.15, `pydantic-ai-slim[openai]==2.68.0`·`pydantic-evals==2.68.0`)에서만, 가짜 OpenAI 호환 끝점(`httpx2.MockTransport`)과 **지난 파일럿 호출 장부 재생**으로 했다. 네트워크를 끊은 이름공간(`unshare -rn`)에서도 실험이 그대로 돎을 확인했다 ㉠.
- 2026 경찰시험 기출 문항 본문은 이 문서에 없다.

---

## 0. 맨 위 — 우리 계획을 바꿔야 할 것

1. **「Pydantic AI 로 바꾸면 장부 어댑터를 또 짜야 하고 그 비용이 크다」는 앞선 검토의 판단은 절반만 맞다.** 어댑터는 필요하지만 작다: Pydantic AI 의 공개 확장점(사용자 정의 모델 — 실험에서는 `FunctionModel`)에 **요청 본문을 우리가 짓는 60줄 남짓**(메시지 변환 26줄 + 응답 변환 14줄 + 호출부)을 넣으니, 지난 파일럿 장부 두 벌(다르게쓰기 판 2.12·문답 판 3.3)의 도구 쓰는 에이전트 호출 **4,756차례 전부가 `call_key` 까지 같게** 재현됐다 ㉠(§2.5). 그러나 **같은 일을 하는 자체 반복은 36줄**이고 같은 4,756차례를 똑같이 재현했다 ㉠ — Pydantic AI 가 이 칸에서 덜어 주는 코드는 거의 없다.
2. **Pydantic AI 를 「그대로」(내장 OpenAI 모델 꼴로) 쓰면 지난 장부와 요청이 한 차례도 같지 않고, 동작도 바뀐다.** 기본 설정에서 비교 90차례 중 같은 본문 0 ㉠. 차이는 `max_tokens`→`max_completion_tokens`, `stream:false` 추가, 도구 `strict:true` 추가, 최종 답 스키마에 `title` 추가 ㉠ 같은 꼴 차이뿐 아니라 **동작 차이**: ① gpt-oss 판정에 `tool_choice` 를 `"required"` 대신 `"auto"` 로 보냄(Pydantic AI 의 vLLM 프로필이 「vLLM 이 gpt-oss 에 required 를 무시한다」며 끔 ㉡코드 주석·vLLM 이슈 #44216) ㉠ ② 앞 차례의 생각(reasoning)을 다음 요청에 되돌려 보냄 ㉠ ③ 구조 출력을 JSON 스키마 응답 꼴(NativeOutput)·프롬프트 꼴로 받으면 **시스템 프롬프트 끝에 영어 문장 「Always respond with a JSON object that's compatible with this schema:」와 스키마 전문을 덧붙임** ㉠ ④ 최종 답 인수가 스키마에 안 맞으면 pydantic 의 **영어 오류 JSON**(`"Field required"`)을 모델에게 되돌림 ㉠. 프로필 손잡이 셋으로 ①②의 일부와 꼴 차이 대부분은 끌 수 있지만 `stream:false` 와 강제 차례 꼴은 남았다 ㉠(§2.4). → **Pydantic AI 를 쓰더라도 요청 본문·전송·장부는 우리 코드가 쥐어야 한다**(이것이 프레임워크를 한 층에 가두는 방법이기도 하다 — §3.8).
3. **이번 주기의 생성기 다섯에서 Pydantic AI 가 고유하게 주는 것은 작고, 비용은 크다.** 얻는 것 = 도구 반복·도구 인수 검증·출력 검증 재시도·메시지 타입(우리가 이미 36줄 반복과 장부로 가진 것). 내는 것 = 의존 13 → 19꾸러미(어댑터 꼴, `openai` SDK 없이) ㉠ · 판 변화 **2.x 줄만 90일 43판**(평균 1.8일에 한 판), 최근 마이너 7판 모두 「호환성 영향」 주의 문단 ㉠PyPI·㉡GitHub releases · 다음 주판(3.0)은 「2.0 뒤 3개월 이후」= **2026-09-23 이후 언제든** 가능 ㉡판 정책 · 파이썬 20만 줄(17MB) 꾸러미 ㉠. 출력 검증 재시도(`output_validator`+`ModelRetry`)는 **대화를 이어 붙이는** 재시도라 우리 상태 기계의 「새 요청으로 고쳐 쓰기(attempt 1)」와 뜻이 다르다(§1.3). → 추천은 **자체 경량 엔진 + 칸 실행기 어댑터 자리**(Pydantic AI 는 다음 주기 도구 사용 생성기가 생길 때 그 자리에 꽂아 볼 선택 구현) — §4.
4. **진짜 중복은 프레임워크가 아니라 우리 코드다.** 두 도구에 바이트 같은 사본이 4벌(`gencore` 2,487줄·`factcheck` 2,702줄·`_frame` 813줄·`toolspec` 200줄 = 6,202줄 × 2) ㉠이고, 사본이 아닌 모듈도 줄 단위로 크게 겹친다: `cli.py` 64% · `params.py` 62~77% · `checks.py` 49~55% · `errors.py` 91~95% · `units.py` 30~44% ㉠(difflib 같은 줄 비율). 판정 점검표(`RJ_CHECKLIST_V1·V2`·`QJ_CHECKLIST_V1`)처럼 **생성기 고유 자료가 공용 모듈 안에** 들어가 있다 ㉠. 생성기를 셋 더 늘리기 전에 「공통 엔진 하나 + 생성기 묶음」으로 나누는 것이 사람 추가 지시와도, 실측과도 맞다(§3).
5. **공용 코드를 패키지로 옮길 때 재현성 규약 하나를 먼저 정해야 한다.** 지금 각 도구의 실행 열쇠는 **도구 `src` 트리 digest** 를 담는다(`_frame.py` 571행 `source_digest=M.tree_digest([SRC_DIR], ROOT)`) ㉠. 엔진을 `packages/` 아래 패키지로 두고 import 만 하면 **엔진 코드가 바뀌어도 열쇠가 그대로**인 구멍이 생긴다. 설계 §G1 ③ 이 「패키지로 두지 않는 이유」로 든 것이 바로 이것이다 ㉡. → 정본은 `packages/pmodel-gen/` 한 곳, 도구에는 **기계 복사(`_vendor/`) + 동일성 시험**(지금 `manifest.py` 와 같은 방식 — `test_contract_vendor.py` ㉠)으로 두는 것을 추천한다(사람이 정할 것 [2]).
6. **지금 진행 순서(판 2.13·3.4 새 파일럿 → 새 표본 감사 → D2-0468 ① 기준 판단)는 그대로 둔다.** 구조 이행은 그 뒤에, 첫 단계는 **원격 호출 0 의 재생 동등성**(지난 장부 `reuse` 로 보낸 호출 0·산출 같음)으로 확인한다. 이번 실험이 그 시험 틀(사슬 묶기·오라클 도구·본문 대조)을 이미 만들었다(§2.6).

## 0.1 가장 중요한 발견 셋

- **요청 본문을 우리가 지으면, 반복을 누가 돌리든(자체 36줄 · Pydantic AI 어댑터) 지난 장부 4,756차례가 `call_key` 까지 100% 같다** ㉠. 즉 프레임워크 선택은 재현성·캐시 재생과 분리할 수 있다 — 바꿔도 지난 호출 기록으로 원격 호출 없이 동등성을 확인할 수 있다.
- **Pydantic AI 내장 OpenAI 모델을 쓰면 우리 끝점(vLLM·gpt-oss·Qwen thinking off)에서 동작이 조용히 바뀐다**: gpt-oss 최종 답 강제가 `auto` 로 풀림, 생각 되돌려 보냄, 영어 출력 지시 덧붙임, 영어 검증 오류 되먹임 ㉠. 이것은 앞선 검토가 「추론」으로만 적은 위험(「출력 지시·재질문 문구가 영어」)을 실측으로 확인한 것이고, 앞선 검토가 몰랐던 위험(gpt-oss `tool_choice`, 생각 되돌림)을 새로 찾은 것이다.
- **생성기 다섯의 차이는 거의 전부 「자료」로 적을 수 있다**: skill 본문·출력 스키마·꼴 목록·판정 점검표·검사 이름 목록·레코드 꼴. 코드가 꼭 필요한 것은 단위 나누기·정답 구간 고르기·결정 검사·검증기·레코드 짓기 다섯 갈래뿐이고, 이미 `PurposeSpec`(용도 등록표, `gencore.py` 45행)이 그 씨앗이다 ㉠. LLM 이 부르는 도구(이웃 조각·법령 이름·인용 확인)는 측정상 거의 안 쓰이거나 코드가 다시 하는 일이므로 **기본 끔**이 맞다(§3.4).

---

## 1. Pydantic AI 심층 분석

### 1.1 판·안정성·라이선스·유지 주체

| 항목 | 값 | 출처 |
|---|---|---|
| 최신 판 | `pydantic-ai-slim` **2.68.0** (2026-11-12 02:30 UTC) · 같은 날 `pydantic-graph`·`pydantic-evals` 2.68.0 | ㉠ PyPI JSON |
| 판 이력 | 첫 판 0.0.6a1 (2024-11-25) → 1.0.0 (2025-09-05) → 2.0.0 정식 (2026-06-23, 베타 b1~b7 2026-05-20~06-10) · 전체 355판 | ㉠ PyPI · ㉡ 업그레이드 안내 |
| 내는 주기 | 최근 90일 48판(2.x 43 + 1.x 보안판 5), 2.0.0 → 2.68.0 141일에 정식 78판 = 평균 **1.8일에 한 판** | ㉠ PyPI |
| 1.x 지원 | 1.107.10 (2026-11-04, 보안 수정만). 정책: V2 정식 뒤 최소 6개월 V1 보안 수정 | ㉠ PyPI · ㉡ 판 정책 |
| 안정성 약속 | 「마이너 판에서 의도적으로 깨는 변경을 하지 않음」, 사용 중단 표시된 기능은 다음 주판까지 남김, **다음 주판은 V2.0 뒤 3개월 이후**(= 2026-09-23 이후 언제든) | ㉡ 판 정책 |
| 약속 밖(마이너에서 바뀔 수 있음) | 문서화 안 된 동작에 기댄 코드, **새 메시지 부품·스트림 이벤트·선택 칸 추가**, OpenTelemetry span 속성·계측 기본 판, `__repr__`, 알려진 모델 이름 목록. `beta` 모듈 API. `pydantic_graph` 안정성은 정책에 언급 없음 | ㉡ 판 정책 |
| 깨는 변경 실례(2.0) | `openai:` 접두가 Responses API 로 바뀜(Chat Completions 는 `openai-chat:`), `end_strategy` 기본 `early`→`graceful`, 재시도 메시지 부품 바뀜(`RetryPromptPart` → `ToolReturnPart(outcome='retried')`·`RetryFeedbackPart`, 「Fix the errors and try again.」 꼬리말 삭제), `ModelProfile` 이 TypedDict 로, `pydantic_graph.persistence` 삭제 | ㉡ 업그레이드 안내 |
| 최근 마이너의 호환성 주의 | 2.62~2.68 일곱 판 **모두** 「compatibility impact」 문단(예: 2.64 전송 오류 재시도 예외 꼴, 2.62 생각 정도 변경을 새 메시지 부품으로 기록) | ㉡ GitHub releases(2026-11-14 조회) |
| 라이선스 | MIT(`pydantic-ai-slim`·`pydantic-graph`·`pydantic-evals`). 닫힘의 다른 꾸러미도 허용형(MIT·BSD·Apache-2.0·ISC·PSF), `certifi` 만 MPL-2.0(파일 단위 약한 복제 조건 — 지금 환경에도 있음). GPL·AGPL 없음 | ㉠ 설치 메타데이터 |
| 유지 주체 | Pydantic 사(`pydantic` GitHub 조직). PyPI 작성자 7명(Samuel Colvin·Douwe Maan 등, `@pydantic.dev`) | ㉠ PyPI · ㉡ GitHub |
| HTTP 계층 | 2.x 는 **`httpx2`**(Pydantic 이 2026-05 에 시작한 httpx 갈래, BSD-3, 2.16.0) 에 기댐. `openai` SDK 3.51 도 `httpx2` 를 씀 — 닫힘에 `httpx` 없음 ㉠. 원조 `httpx` 는 정식 0.28.1(2024-12) 뒤 1.0.dev6(2026-08-31)까지 개발판만 ㉠ | ㉠ PyPI · ㉡ httpx2 이행 안내 |

- **해석**: 판 정책 자체는 성실하다(사용 중단 경고 → 주판에서 삭제). 그러나 ① 「새 메시지 부품 추가」가 약속 밖이라 메시지 기록을 직렬화해 쓰는 쪽(우리 장부)은 마이너 판에서도 영향을 받을 수 있고 ② 1.8일 주기라 2주 규칙(설계 §G6.4)으로 고정해도 따라잡을 판이 쌓인다 ③ 3.0 이 이미 가능한 시기다.

### 1.2 의존 묶음 실측 ㉠(`uv pip compile --python-version 3.12`, 2026-11-14 최신 판, 해석만)

| 묶음 | 꾸러미 수 | 비고 |
|---|---:|---|
| 자체 경량(httpx + zstandard + pyyaml) | 9 | 앞선 검토와 같음 |
| 자체 경량 + pydantic(도구들이 이미 의존) | **13** | 공정 비교 기준 |
| `pydantic-graph` 만 | 9 | |
| `pydantic-ai-slim` + zstandard + pyyaml (**어댑터 꼴** — `openai` SDK 없이 우리 전송) | **19** | `genai-prices`·`griffelib`·`logfire-api`·`opentelemetry-api`·`pydantic-graph`·`httpx2`·`httpcore2`·`truststore` 가 늚 |
| 같은 것 + httpx(지금 우리 전송을 그대로 두면) | 22 | `httpx` 와 `httpx2` 가 함께 들어옴 |
| `pydantic-ai-slim[openai]` + zstandard + pyyaml (내장 OpenAI 모델 꼴) | 28 | `openai` 3.51·`tiktoken`·`regex`·`requests`·`jiter` 등 |
| `pydantic-evals` | 23 | `rich` 등 |
| `pydantic-ai`(전부) | 95 | `logfire`·`mcp`·`anthropic`·`google-genai`·`starlette`·`uvicorn` … |
| 지금(deepagents 0.7.32 + langchain-openai 1.7.3) | 60 | 앞선 검토 ㉠ |

- 설치 크기: 임시 환경 `lib` 95MB, 그중 `pydantic_ai` 17MB·파이썬 **203,410줄**, `openai` 19MB ㉠.

### 1.3 우리 칸에 대응시키기

| 우리 칸(설계 §G3·§G6) | Pydantic AI 대응 | 맞는가 | 근거 |
|---|---|---|---|
| **생성 칸**(도구 없이 단일 호출, `json_schema` strict) | `Agent(output_type=NativeOutput(...))` 또는 `StructuredDict` | △ vLLM 프로필이 `native_output_requires_schema_in_instructions=True` 라 **시스템 프롬프트에 영어 지시 + 스키마 전문을 덧붙임**(프로필로 끌 수 있음). 프롬프트 꼴(PromptedOutput)은 `json_object` + 같은 영어 지시 — 강제 아님 | ㉠ 실험 (d) · ㉡ 코드 주석(이슈 #3490) |
| **생성 칸**(도구 반복, 최종 답 = 도구 호출) | `ToolOutput(name=..., description=...)`(기본 꼴) | ○ Qwen 에는 `tool_choice:"required"`. **gpt-oss 에는 `"auto"`**(프로필 `supports_forced_tool_choice=False`) — 우리 파일럿은 gpt-oss 판정에도 `required` 를 보냄(868차례) ㉠ | ㉠ 실험 (d)·장부 |
| 최종 답 꼴 셋 중 vLLM 과 맞는 것 | ToolOutput(도구 반복 칸) · NativeOutput(단일 호출 칸, 단 스키마 지시 덧붙임을 끈 뒤) · PromptedOutput(쓰지 않음 — 강제 아님) | | |
| **C1 결정 검사 → 고칠 곳 되먹임** | `@agent.output_validator` 에서 `ModelRetry("…")` | △ 되먹임 글은 **우리 한국어 그대로** 도구 결과 칸에 `{"error": "…"}` 로 실림 ㉠. 그러나 **대화를 이어 붙이는 재시도**(앞 초안·되먹임이 쌓임)라, 우리 attempt 1(원래 지시 + 지난 글 + 피드백으로 **새 요청**, `feedback_sha256` 이 열쇠에)과 요청 꼴이 다름. 우리 뜻을 지키려면 C1 은 상태 기계에 두고 고쳐 쓰기는 새 `run` 으로 | ㉠ 실험 (a) · ㉡ 설계 §G3·§G4.1 |
| 재시도 횟수 제어 | `retries={'output': N}` · `ToolOutput(max_retries=N)` — 실험에서 N=2 면 모델 호출 3번, 검사기는 `(ctx.retry, ctx.max_retries)` = (0,2)(1,2)(2,2) 를 봄 ㉠ | ○ | ㉠ (a) · ㉡ 출력 문서 |
| 마지막 시도 처리 | 소진 시 `UnexpectedModelBehavior: Exceeded maximum output retries (2)` 예외 ㉠. 「마지막에는 다시 묻지 않고 받아서 코드가 탈락 처리」는 검사기 안에서 `ctx.retry >= ctx.max_retries` 면 그대로 돌려주면 됨 ㉠ | ○(우리 코드로) | ㉠ (a) `accept_last` |
| 마지막 **호출**에 최종 답 도구 강제(판 2.1) | 내장 기능 없음. 단계마다 `tool_choice` 를 바꾸려면 capability 의 `get_model_settings` 가 호출 가능한 값을 돌려주거나, 모델 감싸개에서 설정을 고침. 정적으로 `required` 를 주면 `UserError` | △ 어댑터 몫 | ㉡ `settings.py` 문서 문자열 · ㉠ 실험 |
| 호출 상한 | `UsageLimits(request_limit=N)` — 넘으면 **예외**(우리는 `call_limit` 상태로 끝내야 함 → 어댑터가 잡음) | △ | ㉡ 문서 |
| **판정 칸**(점검표 → verdict → 인용, 구조 출력) | ToolOutput 또는 NativeOutput 에 점검표 스키마 | ○ 세 꼴 모두 같은 구조 출력을 냄 ㉠. 코드 인용 재대조는 우리 몫 그대로 | ㉠ 실험 (d) |
| **선택 도구 칸**(이웃 조각·법령 이름·인용 확인) | `Tool.from_schema(fn, name, description, json_schema)`, `deps`(단위 맥락) | ○ 다만 인수 검증 실패 되먹임이 영어 JSON ㉠ | ㉠ 실험 (e) |
| **상태 기계**(S0~S3, 재시도 1회, c2_retry) | `pydantic_graph`(2.0 에서 영속화 삭제 ㉡) 또는 평범한 코드 | 평범한 코드가 맞음 — 우리 상태 기계는 80줄(`run_state_machine`) ㉠, 그래프 시각화·영속은 쓸 데 없음(재개는 spine 샤드 규약) | ㉠·㉡ |
| **왕복 풀이·탐침**(qagen 왕복 448 단일 호출, 망침 표본) | 단일 호출 Agent 또는 `pydantic_ai.direct.model_request` | ○ 하지만 단일 호출에는 틀이 할 일이 없음 | ㉠ 장부 |

### 1.4 장부·재현성

| 항목 | 되는가 | 근거 |
|---|---|---|
| httpx client/transport 주입 | ○ `AsyncOpenAI(http_client=httpx2.AsyncClient(transport=…), max_retries=0)` → `VLLMProvider(openai_client=…)`. 전송 계층에서 원요청 바이트·원응답 JSON 을 그대로 잡음 | ㉠ 실험 (b) |
| 기록·캐시 재생(record/replay) | ○ 전송 계층에서 `call_key` 로 캐시 조회 → 있으면 기록된 원응답을 돌려줌. 두 단위 첫 실행 보냄 2 → 재생 실행 보냄 0·재생 2·같은 출력. 시스템 프롬프트 한 글자를 바꾸면 캐시 없음으로 실패(올바름) | ㉠ 실험 (b) |
| `call_key` 계산 | ○ 단, **열쇠를 HTTP 본문에서 계산**해야 함(우리 지금 열쇠는 `{model, messages, tools, tool_choice, response_format, sampling, seed, extra_body}` 꼴의 `req` 에서 셈 — `gencore.call_key`/`http_body` ㉠). 내장 모델 꼴이면 본문이 우리와 달라 지난 장부와 열쇠가 안 맞음(§2.4) | ㉠ |
| 차례마다 다른 시드(설계 §G4.2) | 내장 꼴은 `model_settings.seed` 하나를 모든 차례에 같게 보냄 ㉠(실험 (a) 세 차례 모두 1767379431). 모델 감싸개(`WrapperModel.request`)에서 차례마다 바꿔야 함 ㉠ | △ 어댑터 몫 |
| 메시지 기록 직렬화 | ○ `ModelMessagesTypeAdapter.dump_json` → 5,741바이트, 되읽어 다시 쓰면 바이트 같음 ㉠. 1.x 기록은 2.x 에서 읽힘 ㉡. 단 **새 부품 추가는 약속 밖**(§1.1) — 우리 정본 장부는 원요청·원응답이므로 이 직렬화에 기대지 않는 것이 맞음 | ㉠ (a) · ㉡ |
| `seed`·`temperature`·`top_p`·`presence_penalty` | ○ 최상위로 보냄. 단 `max_tokens` → **`max_completion_tokens`**(프로필 `openai_chat_supports_max_completion_tokens=False` 로 되돌림) ㉠ | ㉠ |
| `top_k`·`chat_template_kwargs`·`reasoning_effort`(extra_body) | ○ `model_settings["extra_body"]` 가 본문 최상위로 합쳐짐 ㉠. gpt-oss 에 `reasoning_effort: medium` 을 extra_body 로 주면 그대로 나감, `temperature 0`·`top_p 1` 도 지워지지 않음 ㉠(프로필이 추론 모델로 보면 샘플링 값을 지우는 규칙이 있으나 `openai/gpt-oss-120b` 에는 발동 안 함) | ㉠ (a)(d) |
| reasoning 별도 필드 | ○ 응답의 `reasoning`(vLLM 새 이름)·`reasoning_content` 를 `ThinkingPart(id='reasoning', provider_name='vllm')` 로 받음 ㉠. 우리 파일럿 원응답도 `reasoning` 칸 ㉠. **그러나 다음 요청에 되돌려 보냄**(`openai_chat_send_back_thinking_parts='auto'` 기본) ㉠ — 프로필 `False` 로 끔 | ㉠ (a) |
| 원응답의 vLLM 고유 칸 | `ModelResponse.provider_details` 에는 `finish_reason`·`timestamp` 만 ㉠ — `kv_transfer_params`·`prompt_token_ids` 등은 버림. 원응답 보존은 전송 계층 기록이 해야 함 | ㉠ |
| usage 집계 | ○ `RunUsage(input_tokens, output_tokens, requests, details={'reasoning_tokens'})` ㉠. 「추론 칸이 찼는데 reasoning_tokens=0」(앞선 검토 §1.4 #6)은 그대로 우리 어림 규칙이 필요 | ㉠ |
| 동시성·처리량 | asyncio(anyio) — 단위마다 `agent.run` 을 우리 `run_units`(세마포어)로 돌리면 됨[추론]. 처리량은 끝점이 정함 | ㉡ |
| 요청 머리 | `user-agent: pydantic-ai/2.68.0` + `x-stainless-*`(OS·런타임 판) ㉠ — 장부에는 본문만 남기므로 무해. 끝점 쪽 로그에는 남음 | ㉠ |
| SDK 재시도 | `max_retries=0` 으로 꺼야 우리 전송 재요청 규칙(2·4·8초, 인증 실패 구분)과 겹치지 않음 ㉠ | ㉠ |

### 1.5 오프라인 시험 — TestModel·FunctionModel 로 FakeEngine 을 대신할 수 있나

- `TestModel` 은 「모든 도구를 한 번씩 부르고 스키마에서 지은 값을 낸다」(문서 문자열 「How useful this model is will vary significantly」) ㉡ — 우리 시험이 흉내 내는 **도메인 응답**(거절·빈 양식·길이 잘림·생각 샘·인용 불일치·판정 망침 등 FakeKnobs 손잡이 — `gencore.FakeEngine` 476줄 ㉠)을 내지 못함. **대체 불가.**
- `FunctionModel` 은 응답을 우리 함수가 짓는 공개 확장점 ㉡ — 실험에서 **어댑터 자체**로 썼다(§2.5). 시험 대역으로는 지금 `FakeEngine` 이 **HTTP 응답 JSON 수준**에서 흉내 내는 것이 더 낫다: 반복 구현(자체·Pydantic AI·deepagents)과 무관하게 같은 시험 597개(rephrase 319 + qagen 278 ㉠)를 그대로 돌릴 수 있기 때문. 틀을 직접 import 하는 시험은 `test_engine.py` 하나(비공개 `_FS_TOOL_ORDER`)와 `harness.version == "deepagents-0.7.32"` 를 보는 두 줄뿐 ㉠.
- `models.ALLOW_MODEL_REQUESTS = False`(시험 중 실제 호출 막기) 같은 안전장치는 쓸 만한 착상 — 우리 엔진에는 이미 `PMODEL_<도구>_ENGINE=fake` 가 있음 ㉡설계 §G5.1.

### 1.6 평가 도구 `pydantic_evals`

- 구성 ㉠: `Dataset`·`Case`·평가자(`evaluators/common.py`·`llm_as_a_judge.py`)·보고(`reporting`)·OTel span. 의존 23꾸러미(`rich` 포함) ㉠.
- 우리 쓰임과 대조: ① **두 감사자 라벨 일치(카파 등)·짝 부트스트랩 차이**가 없음(꾸러미 전체에서 `kappa`·`bootstrap`·`agreement` 검색 0건 ㉠) — 우리 `compare`(짝 부트스트랩)·감사 시트가 이미 함 ㉡설계 §G15.7 ② LLM 판정 평가자의 기본 지시문이 영어[추론 — 모듈 이름에서, 본문 미확인] ③ span 속성은 판 정책상 마이너에서 바뀜 ㉡. → **쓰지 않음.** 「Case·Evaluator」라는 이름 짓기 정도만 빌릴 거리.

### 1.7 관측 — logfire·OpenTelemetry 를 끄고 오프라인으로

- 계측 기본값 꺼짐: `Agent._instrument_default = False` ㉠(코드). slim 의존의 `logfire-api` 는 **실행체 없는 빈 API**(logfire 본체 미설치 시 아무것도 안 함)[추론 — 꾸러미 이름·크기에서], `logfire` 는 선택 extra ㉠.
- 가격 표 갱신(`genai-prices` 가 GitHub 원시 파일을 받음)은 **`update_in_background()` 를 불러야만** 돎 ㉠(코드).
- 첫 실행 **배너**를 **stderr** 에 찍음(「observability: off … Pydantic Logfire …」) ㉠ — `PYDANTIC_AI_NO_BANNER=1` 로 끔 ㉠. 우리 도구 로그를 더럽히지 않게 엔진 시작 때 끄고 precheck 로 확인해야 함(지금 `env.no_tracing` 과 같은 꼴).
- 네트워크 없는 이름공간(`unshare -rn`)에서 실험 (b) 가 그대로 돎 ㉠ → 외부 전송 없이 쓸 수 있다.

### 1.8 앞선 검토(2026-11-14 아키텍처) 판단의 재검증

| 앞선 판단 | 이번 결과 | 판정 |
|---|---|---|
| 「Pydantic AI 는 기능(출력 꼴·검증 재시도·요청 상한)은 가장 잘 맞음」 | 출력 꼴 셋·검증 재시도·상한 모두 확인 ㉠. 다만 검증 재시도는 대화 이어 붙이기라 우리 attempt 뜻과 다름(§1.3) | 맞음(조건부) |
| 「재시도가 틀 안에서 일어나 장부에 차례마다 열쇠를 남기려면 모델 어댑터가 또 필요」 | 맞음. 그러나 어댑터는 약 60줄이고 4,756차례 100% 재현 ㉠ | 비용을 크게 봄 |
| 「90일 47판으로 판 변화가 잦음」 | 90일 48판(2.x 43) ㉠ — 셈 기준 차이(앞선 검토 ㉢ — 같은 PyPI JSON 을 직접 확인). 최근 일곱 마이너 모두 호환성 주의 ㉡ | 맞음 |
| 「출력 지시·재질문 문구가 영어」[추론] | ModelRetry 되먹임은 우리 한국어 그대로 ㉠ / 인수 검증 오류는 영어 JSON ㉠ / Native·Prompted 는 영어 지시 덧붙임 ㉠ | 반쯤 맞음 → 실측으로 정정 |
| 「의존 28꾸러미」 | `[openai]` 꼴 28 ㉠ 같음. 어댑터 꼴이면 19 ㉠ | 맞음 + 더 가벼운 꼴 있음 |
| 언급 없음 | gpt-oss 에 `tool_choice:auto`, 생각 되돌려 보냄, `max_completion_tokens`, `stream:false`, 차례마다 같은 시드 ㉠ | **새 위험** |
| 「도구 반복 칸이 많아지는 다음 주기에 다시 볼 후보」 | 그대로 유지 — 이번 주기 생성기 다섯은 도구 반복이 필요 없다(§3.10) | 유지 |

---

## 2. 실험(원격 모델 호출 없음)

모든 코드·결과는 실험 폴더에 있다. 파이썬은 `-I`, 작업 디렉터리는 `/tmp`. 파일럿 장부는 읽기만 했다.

| 파일 | 하는 일 |
|---|---|
| `fakesrv.py` | 가짜 끝점(`Script` — 원요청 바이트·JSON·머리 기록) · `LedgerTransport`(`httpx2.AsyncBaseTransport` — 원요청·원응답 기록, HTTP 본문에서 `call_key`, 캐시 재생, 재생 전용 모드) |
| `exp_a_retry.py` | (a) 구조 출력 + `output_validator` 재시도 2회, (c) extra_body·reasoning 필드 — 결과 `log_a_*.txt`·`out_a_*.json` |
| `exp_bd.py` | (b) 기록 → 재생, (d) 판정 구조 출력 세 꼴 × 두 모델 이름 — `log_bd.txt` |
| `exp_e_argerr.py` | (e) 최종 답 인수가 스키마 밖일 때 되돌리는 글 — `log_e_argerr.txt` |
| `exp_parity.py`(+`exp_parity_lib.py`·`exp_parity_diff.py`) | 내장 OpenAI 모델 꼴로 파일럿 사슬 재생 → 요청 본문 차이 집계 — `log_parity_gen.txt`·`out_parity_gen_*.json` |
| `exp_funcmodel.py` | **어댑터 꼴**(FunctionModel 안에서 우리가 본문을 지음)으로 파일럿 사슬 재생 → `call_key` 대조 — `log_parity_full.txt`·`log_funcmodel*.txt` |
| `exp_ownloop.py` | **자체 반복 36줄**로 같은 재생·대조 — `log_parity_full.txt`·`log_ownloop.txt` |
| `chains.py` | 호출 장부 줄을 「한 에이전트 실행」 사슬로 묶음(n-best 후보 셋이 같은 `unit_key`·attempt 를 나눠 써서, 차례 k 요청이 차례 k-1 요청 + 그 응답의 도구 호출 id 를 이어받는지로 가름) |
| `inspect_*.py` | 장부 요청 꼴·최종 답 도구 정의·사슬 겹침 조사 |

### 2.1 (a) 구조 출력 + 검사기 재시도 2회 ㉠

- 설정: Qwen 서빙 이름, `ToolOutput(RephraseOut)`, `retries={'output': 2}`, 검사기가 「12조」 없으면 `ModelRetry("[숫자] 원문의 「12조」가 빠졌습니다…")`.
- `pass`(세 번째에 통과): 모델 호출 3 · 검사기 호출 `(retry,max)` = (0,2)(1,2)(2,2) · 결과 통과.
- `fail`(계속 탈락): 호출 3 뒤 `UnexpectedModelBehavior: Exceeded maximum output retries (2)`.
- `accept_last`(마지막에는 받아서 코드가 판단): 호출 3, 마지막 초안 `초안2` 를 돌려받음 — 「마지막 시도 강제 수락」은 검사기 안 한 줄로 됨.
- 둘째·셋째 요청의 대화: `assistant`(앞 초안 도구 호출 + **`"reasoning": "(생각 0)"`**) → `tool`(`{"error":"[숫자] 원문의 「12조」가 빠졌습니다(초안: 초안0)."}`) 가 쌓임. 영어 꼬리말 없음(2.0 에서 삭제 ㉡과 일치).
- 같은 시드가 세 차례 모두에 감(차례별 시드 규약과 다름). `max_completion_tokens`·`stream:false`·`strict:true` 가 붙음.
- `all_messages()` 직렬화 5,741바이트, 왕복 바이트 같음. 생각 부품 3개(`id='reasoning'`, `provider_name='vllm'`). 배너는 stderr.

### 2.2 (b) 원요청·원응답 기록 → 캐시 재생 ㉠

- 전송 계층 `LedgerTransport` 가 요청 바이트를 읽어 `call_key` 를 셈(지금 `normalize_request` 와 같은 도구 호출 id 정규화) → 캐시 조회 → 없으면 가짜 끝점으로 보내고 `{call_key, request_body_sha256, request, response.raw, http.status, cached}` 기록.
- 두 단위 첫 실행: 보냄 2. 재생 전용 실행(끝점 없음): 보냄 0 · 재생 2 · 출력 같음 `True`. 시스템 프롬프트 한 글자 바뀐 재생 → 「재생 전용인데 캐시에 없음」으로 실패.
- 결론: 기록·재생 자체는 전송 계층에서 깔끔히 된다. 문제는 **본문 꼴**(§2.4) — 내장 모델 꼴로는 지난 장부와 열쇠가 맞지 않는다.

### 2.3 (c)(d) extra_body·reasoning·판정 구조 출력 ㉠

| 서빙 이름 | 꼴 | `tool_choice` | `response_format` | 시스템 프롬프트 | `reasoning_effort` | temperature·top_p |
|---|---|---|---|---|---|---|
| `openai/gpt-oss-120b` | ToolOutput | **`auto`** | 없음 | 우리 글 그대로 | `medium`(extra_body 에서) | 0·1 유지 |
| 같음 | NativeOutput | 없음 | `json_schema` strict | 우리 글 + **영어 지시 + 스키마 전문** | medium | 유지 |
| 같음 | PromptedOutput | 없음 | `json_object` | 우리 글 + 영어 지시 + 스키마 | medium | 유지 |
| `Qwen/Qwen3.5-122B-A10B-FP8` | ToolOutput | `required` | 없음 | 그대로 | (이 실험은 같은 설정) | 유지 |
| 같음 | NativeOutput | 없음 | `json_schema` | 덧붙임(중첩 스키마에 `title: Item` 남음) | | |
| 같음 | PromptedOutput | 없음 | `json_object` | 덧붙임 | | |

- 세 꼴 모두 점검표·verdict·인용 구조 출력을 바르게 해석했다(가짜 응답 기준).
- (e) 최종 답 인수 칸 이름이 틀리면 되돌리는 도구 결과: `{"error":[{"type":"missing","loc":["text"],"msg":"Field required",…},{"type":"extra_forbidden",…,"msg":"Extra inputs are not permitted",…}]}` — **영어**, 한 번 더 호출해 고침.

### 2.4 내장 OpenAI 모델 꼴로 파일럿 사슬 재생 — 본문이 얼마나 같은가 ㉠

대상: 다르게쓰기 생성 칸 사슬 40개(차례 90). 응답은 기록된 원응답, 도구 결과는 기록된 다음 요청의 `tool` 메시지(오라클 — 우리 도구 코드는 돌리지 않음).

| 설정 | 차례 수 일치 | 본문 같음(도구 호출 id 정규화 뒤) | 남은 차이(차례 수) |
|---|---|---|---|
| 기본 | 40/40 | **0/90** | `max_tokens`↔`max_completion_tokens` 90 · `stream:false` 90 · 도구 `strict:true`(칸 504) · 최종 답 도구 설명이 두 번 이어 붙음 · 스키마 `title` |
| 프로필 손잡이 셋(`openai_chat_supports_max_completion_tokens=False`·`openai_supports_strict_tool_definition=False`·`openai_chat_send_back_thinking_parts=False`) | 40/40 | 0/90 | `stream:false` 90 · 최종 답 도구 스키마(`title`·`description` 위치) · 강제 차례에 도구 셋을 다 보냄 |
| + 모델 감싸개(`WrapperModel`)로 최종 답 도구 정의를 장부 꼴로 덮고, 강제 차례에 다른 도구를 뺌 | 40/40 | 0/90 — **`stream:false` 만 다른 차례 40/90** | 강제 차례가 이름 지정 대신 `"required"`(도구 하나뿐이라 뜻은 같음) 20 · 스키마 `title` 이 다시 붙는 차례 50 |

- 읽는 법: 내장 모델은 **SDK 가 본문을 짓기 때문에** 손잡이를 아무리 돌려도 바이트·열쇠가 같아지지 않는다. 같게 하려면 결국 전송 계층에서 본문을 다시 고치거나, 아래처럼 본문을 우리가 지어야 한다.

### 2.5 어댑터 꼴 vs 자체 반복 — 지난 장부 전 사슬 재현 ㉠

- **어댑터 꼴**: Pydantic AI 의 `Agent` + `Tool.from_schema`(도구) + `ToolOutput(StructuredDict(...))`(최종 답) — 단, 모델 자리에 `FunctionModel(model_fn)` 을 두고, `model_fn` 안에서 **우리 꼴로 요청 본문을 지음**(메시지 변환 `to_openai` 26줄 — 지금 `gencore.lc_to_openai` 와 같은 규칙: 도구 인수는 `canonical`(키 정렬·공백 없음) · 응답 변환 `from_raw` 14줄). 호출은 `CallLedger.call` 자리(여기서는 장부 재생).
- **자체 반복**: `run_tools_loop` **36줄**(모델 호출 → 도구 실행 → … → 최종 답 도구, 마지막 차례 최종 답 강제, 글로만 답하면 한 번 강제).
- 둘 다 같은 사슬 묶기·오라클·대조 함수로 잼.

| 장부 | 칸 | 사슬 | 차례 | 자체 반복: `call_key` 같음 · 차례 수 일치 | Pydantic AI 어댑터: `call_key` 같음 · 차례 수 일치 |
|---|---|---:|---:|---|---|
| 다르게쓰기 `rephrase-pilot-units…/e948c598febc`(판 2.12, Qwen 생성 · gpt-oss 판정, `deepagents-0.7.32`) | 생성 | 1,101 | 2,170 | 2,170 · 1,101 | 2,170 · 1,101 |
| | 판정 | 366 | 883 | 883 · 366 | 883 · 366 |
| | 망침 표본(도구 사슬) | 64 | 144 | 144 · 64 | 144 · 64 |
| 문답 `qagen-pilot-units…/01063fcbe53a`(판 3.3) | 생성 | 753 | 816 | 816 · 753 | 816 · 753 |
| | 판정 | 394 | 642 | 642 · 394 | 642 · 394 |
| | 망침 표본 | 64 | 101 | 101 · 64 | 101 · 64 |
| **합** | | **2,742** | **4,756** | **100% · 100%** | **100% · 100%** |

- 대조에서 빠진 것: 도구 없는 단일 호출(다르게쓰기 탐침 6, 문답 탐침 6·왕복 448) — 이 칸은 지금도 `run_single` 이 우리 꼴로 본문을 지으므로 틀과 무관.
- 첫 시도에서 어긋났던 것과 원인(모두 어댑터 쪽 실수, 틀 탓 아님): ① 도구 인수 직렬화(원문 `{"which": "prev"}` vs 장부 `{"which":"prev"}` — LangChain 경로에서 우리 `canonical` 로 다시 씀) ② **`StructuredDict` 가 넘긴 스키마 dict 를 제자리에서 고쳐 `title` 을 넣음**(넘길 때 깊은 복사 필요 — 틀의 부작용) ③ 한 차례에 도구를 둘 부른 경우의 오라클 짝짓기.
- 한계: 이 대조는 「같은 응답·같은 도구 결과가 오면 같은 요청을 낸다」까지다. 실제 이행 때의 동등성(우리 도구 함수가 같은 결과를 내는지, 산출 바이트가 같은지)은 §4.2 단계 1 의 `reuse` 재생 시험(GN-04 꼴)이 본다.

### 2.6 실험이 남긴 것 — 이행 시험 틀

`chains.py`(사슬 묶기) + 오라클 도구 + 본문 대조는 그대로 **이행 동등성 시험의 기준 자료**가 된다(에이전트 산출이 파이프라인 입력이 아니라 도구 검증 기준이라는 원칙 — D2-0021). 엔진 이행 회차에서 구현자가 시험 코드로 옮길 대상이다.

---

## 3. 확장 가능한 생성 도구 구조 — 공통은 코드(엔진), 개별 역할은 skill 묶음과 도구

### 3.1 원칙

1. **생성기마다 다르지 않은 것은 모두 엔진 코드**: 끝점·모델 설정, 칸 실행 순서(생성 → 결정 검사 → 고쳐 쓰기 → 판정 → 검증기), 재시도 정책, 장부·캐시·재생, 측정·manifest, 레코드 쓰기 틀, 시험 대역.
2. **생성기 하나 = 「생성기 묶음」(폴더 하나)**: skill 본문·출력 스키마·꼴 목록·판정 점검표·검사 선택·설정 기본값·레코드 꼴을 **자료(파일)** 로 담는다. 새 생성기는 묶음을 더해 만들고, 코드는 정말 새로운 결정 규칙이 있을 때만 플러그인으로 더한다.
3. **「도구」는 두 갈래**: (가) 엔진이 부르는 **코드 플러그인**(단위 나누기·정답 구간·결정 검사·검증기·배정·레코드 짓기) (나) 모델이 필요할 때 부르는 **LLM 도구**(이웃 조각·법령 이름·인용 확인). 둘 다 이름으로 등록하고 묶음의 설정에서 이름으로 고른다.
4. **흐름은 코드가 고정, 모델은 흐름을 고르지 않음**(설계 §G3 그대로). 묶음은 「어느 칸을 켜고 몇 번까지」만 선언한다.
5. **열쇠·재현성 규약은 바꾸지 않음**: `call_key`(호출) · `unit_key`(단위 시도) · 실행 열쇠(소스 digest 포함). 묶음의 모든 파일 digest 가 `unit_key` 에 들어간다(지금 skill 의 `sha256` 처럼).

### 3.2 엔진의 범위 — `packages/pmodel-gen/`(정본) 모듈 경계

| 모듈 | 책임 | 지금 어디서 오나(함수 수준) | 의존 |
|---|---|---|---|
| `endpoint` | 끝점 표 읽기(`pmodel.toml`), 서빙 모델 확인(`/v1/models`), `extra_body` 짓기(Qwen `chat_template_kwargs`, gpt-oss `reasoning_effort`), 교차 판정 짝 | `gencore.EndpointInfo`·`endpoint_from_env`·`extra_body_of`·`paired_choice` · 두 `checks.py` 의 `endpoint_findings`·`_endpoint_one`·`_get_models`(사본 아닌데 같은 일) | httpx |
| `transport` | 세마포어·시간 초과·전송 재요청(2·4·8초)·인증 실패 구분 | `gencore.HttpEngine` | httpx |
| `ledger` | `call_key`·차례별 시드·캐시(부분·`reuse`)·원응답 기록·동시 같은 열쇠 한 번만 | `gencore.normalize_request`·`call_key`·`seed_for`·`CallLedger`·`http_body` | zstandard |
| `cells` | 칸 실행기: `generate`(단일 호출, `json_schema` strict, n-best) · `rewrite`(지난 글 + 피드백으로 새 요청) · `judge`(점검표 구조 출력 + 코드 인용 재대조) · `solve`(눈가림·왕복 답) · `tool_loop`(선택 — §3.8 의 어댑터 자리) | `run_single`·`run_agent`·`check_judge`·`snap_judge_quotes`·`verify_quotes` · 두 `units.py` 의 `gen_attempt`·`judge_text`/`judge_candidate`·`roundtrip`·`gen_nbest` | — |
| `flow` | 단위 상태 기계 — 묶음의 `flow:` 선언(§3.5)을 읽어 칸 순서·재시도 정책을 고정 | `run_state_machine`·`run_units` · 두 `units.py` 의 `process_unit`·`process_slot` 중 공통부 | — |
| `checks_common` | 정리 `clean-gen-1`·거절·빈 양식·생각 샘·길이 잘림 · 검사 결과 꼴 `{passed, failed[{check, detail, span}]}` · 쉬운 말 피드백 짓기 틀 | `clean_generated`·`is_refusal`·`is_empty_form`·`think_leak`·`_emitted_chars` · `feedback_of`·`explain_failures` 의 틀 부분 | — |
| `probes` | 판정 감도 망침 표본 실행(망침 함수는 플러그인) | 두 `units.py` 의 `run_probes`·`probe_order` | — |
| `skillpack` | 묶음 읽기·검사(머리·판·sha256)·skill 이어 붙이기·프롬프트 틀 채우기 | `load_skill`·`compose_system_prompt` · `prompt_template`·`prompts_sha256` | pyyaml |
| `registry` | 코드 플러그인·LLM 도구 등록표(§3.4) | `PurposeSpec`·`register_purpose`(씨앗) | — |
| `measures` | 칸별 호출·토큰·지연·손실 장부, 비밀 검사, 확정 | `gen_measures`·`commit_outcomes`·`secrets_problems`·`quantiles` | — |
| `frame`·`cli` | spine 실행 규약 protocol 1·공통 precheck/postcheck·샤드 입출력, 생성 명령 틀(`generate`·`sheet`·`compare`), `tool.toml` 생성기 | `_frame.py`(사본) · `toolspec.py`(사본) · 두 `cli.py` 의 같은 64% · 두 `checks.py` 의 같은 49~55% · `params.py` 공통 칸 | — |
| `compare` | 파일럿 비교표(짝 부트스트랩) | rephrase `compare.py`(정본, 707줄) | — |
| `testing` | 가짜 끝점(HTTP JSON 수준, 손잡이) · **장부 재생 엔진**(지난 `calls/*.zst` 를 끝점처럼) · 사슬 묶기·본문 대조 | `FakeEngine`·`FakeKnobs`(476+29줄) · qagen `fakeqa.py` · 이번 실험의 `chains.py` | — |

- 엔진 바깥으로 빠지는 것: `factcheck.py`(사실 보존 검사 2,702줄 — 다르게쓰기·문답이 같이 쓰는 **검사 플러그인 묶음**이지 엔진이 아님 — §3.4), `qakit.py`(정답 구간·오답·참거짓 — 문답 계열 플러그인), 검증기(§3.6).

### 3.3 생성기 묶음(skill pack)의 꼴

폴더 하나(정본은 그 생성기 도구 폴더 안 — 예: `tools/qagen/pack/`):

```
pack/
  pack.yaml            # 묶음 선언: id·판·용도·산출 타입·칸 조합(flow)·플러그인 이름·LLM 도구·레코드 꼴
  defaults.yaml        # 설정 기본값(사람이 바꿀 값은 recipes/police/config/<도구>.yaml 이 덮음 — 같은 키는 한 곳)
  skills/              # SKILL.md (YAML 머리 name·description·metadata.version — 지금 꼴 그대로)
    gen/base/SKILL.md      gen/src/<층>/SKILL.md      gen/form/<꼴>/SKILL.md (또는 gen/style/<문체>/)
    judge/base/SKILL.md    judge/src/<층>/SKILL.md    judge/form/<꼴>/SKILL.md
  prompts/             # 사용자 메시지 틀(지금 prompts/<id>/user.txt·system.txt)
    gen.txt  rewrite.txt  judge.txt  solve.txt
  schemas/             # 출력 스키마 = JSON Schema 파일(요청의 response_format·최종 답 도구에 그대로 실림)
    <꼴>.schema.json  judge.schema.json  solve.schema.json
  forms.yaml           # 꼴 목록: id · schema · 쓰는 skill 축 · 켜는 검사 · 판정 점검표 · 레코드 매핑
  checklists/          # 판정 점검표(자료): judge.yaml — 항목 id·질문(쉬운 한국어)·해당 꼴·어기면 fail 여부
  checks.yaml          # 결정 검사 선택: 레지스트리 이름 · 모드(fail | record) · 매개값
  record.yaml          # 레코드 꼴: kind(cpt_text | cpt_qa | sft_chat | rl_task | bench_item) + 칸 매핑
```

`pack.yaml` 예(문답 — 값은 지금 계약에서 옮긴 것, 실제 값의 정본은 config·계약):

```yaml
id: cpt-qa
version: 3.4                      # 묶음 판 — skill·스키마·점검표가 바뀌면 올림(unit_key 에 digest 가 들어가므로 판은 사람용 이름)
purpose: cpt                      # cpt | sft | rl | bench — 엔진의 용도 닫힌 목록(PURPOSES_OPEN)과 대조
output_type: synthetic_jsonl      # types.toml 의 타입
units: {plugin: qa.slots}         # (가) 코드 플러그인 이름 — 단위 나누기·정답 구간
assign: {plugin: qa.forms_by_slot}
flow:                             # 칸 조합 — 순서는 엔진이 고정, 묶음은 켬/끔·횟수만
  generate:  {schema_by_form: true, n: 1}
  check:     {bundle: checks.yaml}
  rewrite:   {max: 1, on: [c1]}
  solve:     {modes: [closed_book, with_source], verifier: exact-span-1}
  judge:     {checklist: checklists/judge.yaml, cross_model: true, quote_recheck: true}
  probes:    {breakers: [qa.swap_answer_value], n: 64}
llm_tools: []                     # (나) 기본 끔 — §3.4
record: record.yaml
plugins: [pmodel_qagen.plugins]   # 이 묶음이 쓰는 코드 플러그인 모듈(명시 목록 — §3.4 등록 방식)
```

- **출력 스키마는 JSON Schema 파일을 정본으로**(추천 — 사람 추가 지시의 「pydantic 모델」 안과 다름, 이유): ① 요청 본문에 그대로 실리므로 `call_key` 가 파일 바이트에만 기대고 pydantic 판에 기대지 않음(실험에서 `StructuredDict` 가 스키마에 `title` 을 끼워 넣는 것을 봄 ㉠ — 스키마를 코드가 짓게 하면 꾸러미 판이 열쇠를 흔듦) ② vLLM strict 가 꼴을 강제하므로 응답 쪽 검사는 엔진의 작은 검사기(객체·필수·열거·문자열·배열 — 약 60줄[추론])로 충분 ③ 코드 없이 새 꼴을 더할 수 있음. pydantic 모델은 플러그인이 쓰고 싶을 때 선택(`schema_model: 모듈:이름`, 시험에서 JSON Schema 와 같은지 대조).
- 판정 점검표를 자료로: 지금 `gencore.py` 안의 `RJ_CHECKLIST_V1·V2`·`QJ_CHECKLIST_V1` ㉠ 을 각 묶음의 `checklists/judge.yaml` 로 옮기면 공용 모듈에서 생성기 고유 자료가 빠진다.
- skill 이어 붙이기 규칙을 자료로: 지금은 코드(`gen_skill_names`·`judge_skill_names`)가 「base + 층 + 문체/꼴」을 짓는다 ㉠. 묶음에 `compose: [base, "src/{stratum}", "form/{form}"]` 한 줄로 적으면 엔진이 지음.

**지금 skill 을 묶음 꼴로 옮기는 지도** ㉠(폴더 이름은 그대로 두고 자리만 바꿔도 됨 — 판·sha256 은 이어짐):

| 지금 | 묶음 자리 |
|---|---|
| rephrase `skills/rp-base` | `tools/rephrase/pack/skills/gen/base` |
| `rp-src-{admrule,kci,law,manual,precedent,textbook}` | `gen/src/<층>` |
| `rp-style-{explanatory,plain-language,structured-summary}` | `gen/style/<문체>` |
| `rp-law-quoted-explain` | `gen/form/law_quoted_explain`(법령·행정규칙 고정 꼴) |
| `rj-base` · `rj-src-{kci,precedent}` · `rj-law-verbatim` | `judge/base` · `judge/src/<층>` · `judge/form/law_verbatim` |
| `prompts/rp-6/user.txt` · `rj-8/user.txt` | `prompts/gen.txt` · `prompts/judge.txt` (프롬프트 id 는 `pack.yaml` 의 판으로) |
| `gencore.RJ_CHECKLIST_V2` | `checklists/judge.yaml` |
| qagen `skills/qg-base` · `qg-src-*`(6) · `qg-form-*`(7: application·list-question·mcq4·reverse-question·span-question·truefalse·value-question) | `tools/qagen/pack/skills/gen/{base, src/<층>, form/<꼴>}` |
| `qj-base` · `qj-src-*`(6) · `qj-form-*`(7) | `judge/{base, src/<층>, form/<꼴>}` |
| `prompts/qg-7` · `qj-7` · `qx-7`(system·user) | `prompts/gen.txt` · `judge.txt` · `solve.txt`(+`solve.system.txt`) |
| `gencore.QJ_CHECKLIST_V1` | `checklists/judge.yaml` |
| 꼴별 출력 칸(질문·진술·보기 등 — 지금 `units.py` 안 스키마) | `schemas/<꼴>.schema.json` + `forms.yaml` |

### 3.4 「도구」 두 갈래와 등록 방식

**(가) 엔진이 부르는 코드 플러그인** — 종류(kind)별 이름 등록표:

| kind | 하는 일 | 지금 함수(예) |
|---|---|---|
| `units` | 입력(조각·문서)을 단위로 나누고 생성 전 제외 이유를 붙임 | rephrase `Unit`·`take_spread` · qagen `make_chunk`·`plan_slots`·`chunk_status` |
| `span` | 정답 구간·오답·참거짓 값 고르기(코드가 답을 고정) | `qakit` 전체(`verify_item` 등) |
| `assign` | 상황 값 배정(문체·독자·꼴) — `sha256("assign:…")` 순 | rephrase `assign`·`styles_for` · qagen `forms_of` |
| `check` | 결정 검사(이름마다 하나) | `factcheck`(숫자·양태·조건·표 줄·한정어·법령 문언…) · `rpcheck`·`sentcheck`·`textcheck` · qagen `text_checks`·`key_named_check`·`reccheck` |
| `select` | n-best 고르기 | rephrase `gen_nbest` 의 「C1 통과·가장 다양한 것」 · `diversity` |
| `context` | 사용자 메시지에 코드가 미리 넣는 맥락(보존 목록·앞뒤 조각·법령 정식 이름) | `checklist_block`·`neighbor_index`·`law_name_table` |
| `verify` | 풀이 답 ↔ 코드 정답 → 맞음/틀림·점수 | qagen 왕복 일치 규칙 · (앞으로) RL `set_f1`·`exact_match`(config `rl.rlvr_rewards` ㉡) |
| `breaker` | 판정 감도 망침 | rephrase `pick_break_kind`(숫자·경계·양태·부정·단서) · qagen `break_candidate` |
| `record` | 채택 결과 → 산출 레코드 | rephrase `build_cpt_piece` · qagen `build_cpt_record` |

등록 방식 비교:

| 방식 | 장점 | 단점(우리 조건) | 판단 |
|---|---|---|---|
| ① **명시 모듈 목록 + 이름 등록표**(`pack.yaml` 의 `plugins: [모듈]`, 모듈 안 `@register("check", "rp.numbers")`) | 무엇이 실리는지가 **파일에** 적힘 · 설치 상태와 무관 · 사본(`_vendor`)과 함께 써도 됨 · 실행 열쇠에 이름·소스 digest 를 남기기 쉬움 | 모듈을 import 해야 등록됨(묶음이 목록을 가져야 함) | **추천** |
| ② Python entry point(`[project.entry-points."pmodel.gen.check"]`) | 남이 만든 꾸러미를 설치만으로 꽂음 | **설치된 꾸러미 메타데이터(환경 상태)가 플러그인 집합을 정함** — 「설정은 모두 파일에」·재현성과 어긋남, 바이트 사본 방식과 안 맞음 | 지금은 안 씀(외부 배포 플러그인이 생기면 다시 봄) |
| ③ 설정에 `module:function` 경로를 직접 적기 | 유연 | 설계 §6.6 의 「`_target_` 금지」(D2-0042~0047 ㉡)와 같은 위험 — 설정이 임의 코드를 부름 | 안 씀 |

- 설정(`config/<도구>.yaml`·`pack.yaml`)은 **이름만** 고른다(예: `fact_checks: [numbers, modality, …]` 가 이미 그 꼴 ㉡config). 엔진은 모르는 이름을 시작 전에 거부(지금 `params.implemented` 와 같은 꼴).
- 같은 검사 플러그인을 여러 묶음이 씀: `factcheck` 는 「사실 보존 검사 꾸러미」로 정본 한 곳(§3.7 의 배포 방식) — 다르게쓰기·문답·SFT·평가가 이름으로 골라 씀.

**(나) 모델이 부르는 LLM 도구** — 같은 등록표의 kind `llm_tool`: `{name, description, parameters(JSON Schema), fn(args, unit_ctx) → JSON}` · 결정적·읽기 전용·단위 범위(지금 `ToolSpec` 그대로 ㉠). 묶음은 칸마다 `llm_tools: [이름]` 으로 켬.

측정(앞선 검토 §1.2 ㉢ — `docs/research/2026-11-14_generation-framework-architecture.md` §1.2 를 직접 확인)과 이번 장부 셈 ㉠: 다르게쓰기 생성 칸 도구 = 자기 점검·앞뒤 조각·법령 이름, 문답은 거의 안 씀, 판정 칸 도구는 거의 전부 인용 확인(코드가 어차피 다시 대조). 생성기별 기본값 제안:

| LLM 도구 | 다르게쓰기 | CPT 문답 | SFT 문답 | RL 문답 | 최종 평가 문답 | 이유 |
|---|---|---|---|---|---|---|
| 자기 점검(`check_draft`·`check_question`) | **끔** → 코드 `check` + `rewrite` 칸으로 | 끔 | 끔 | 끔 | 끔 | 같은 함수를 코드가 언제나 돌리는 편이 모델 재량보다 나음(앞선 검토 §0 ②) |
| 앞뒤 조각 읽기 | **끔** → `context` 플러그인이 필요할 때 미리 넣음 | 끔 | 끔 | 끔 | 끔(근거 찾기는 pbench 색인) | 결정적 규칙으로 넣을 수 있음 |
| 법령 정식 이름 | **끔** → `context` 로 미리 | 끔 | 끔 | 끔 | 끔 | 같음 |
| 인용 확인(판정) | 끔 → 단일 호출 판정 + 코드 재대조(+ 못 찾은 인용만 알려 주는 고침 1회 선택) | 끔 | 끔 | 끔 | 끔 | 코드가 최종 재대조 |
| (앞으로) 여러 문서를 엮는 근거 찾기 | — | — | — | — | **선택 켬 후보**(사례형 문항이 들어올 때, 비교 갈래로 근거를 만든 뒤) | 다음 주기 |

- 끔이 기본이어도 **도구 반복 칸은 엔진에 남긴다**(36줄 + 도구 실행) — 다음 주기 도구 사용 생성기·사례형 평가 문항을 위해. 지금 「판정 칸은 언제나 에이전트」는 사람 지시(D2-0443 ⓑ)이므로 판정 칸을 끄는 것은 사람 결정(앞선 검토의 사람이 정할 것 [2] 와 같은 안건 — 새로 등록하지 않음).

### 3.5 칸 조합을 YAML 로 선언하는 방식

- 엔진의 칸 순서는 하나로 고정: `units → assign → context → generate(n) → clean → check → [rewrite ≤ max → clean → check] → select → solve → verify → judge → [rewrite(c2) ≤ 1 → … → judge] → record`. 묶음은 칸마다 **켬/끔·횟수·이름**만 적는다(위 `flow:`). 모델이 순서를 고르지 않는다.
- 재시도 정책도 선언: `rewrite: {max: 1, on: [c1]}`(지금 다르게쓰기 `retry: c1_once+c2_once` ㉠, 문답 `c1_once` ㉠) — 엔진은 「C1 탈락 → 고쳐 쓰기」「판정 탈락 → 고쳐 쓰기(c2)」 두 갈래만 앎. 단위당 생성 상한도 엔진이 지킴.
- 선언은 `unit_key` 의 `harness`(지금 `{kind, version}` ㉠) 자리에 `flow` 의 canonical 해시로 들어감 → 칸 구성을 바꾸면 열쇠가 바뀌고, 캐시는 `call_key` 로 이어짐(본문이 같으면 재사용).

### 3.6 같은 검증기의 정본 위치

- 쓰는 곳 셋: ① 생성 검사(문답 왕복 일치 · RL 과제 생성 때 정답률 거름 · 평가 문항 변별) ② RL 보상(`rl.rlvr_rewards: [set_f1, exact_match]` ㉡config, 타입 `verifier` = 「Gym 호환 resource server — rl 보상 = eval 채점」 ㉡`types.toml`·`architecture.md`) ③ 평가 채점(지금 eval 은 보기 문자 우도·정답 BPB 로 **로그 확률 채점** ㉡`scoring.py` — 생성형 채점은 아직 없음).
- 추천: **`packages/pmodel-verify/`(표준 라이브러리만, 이름+판 등록표: `exact-1`·`norm-ko-1`(한국어 정규화 — 숫자 표기 `numnorm-1` 재사용)·`span-1`·`mcq-1`·`set-f1-1`·`number-1`)** 를 정본으로 두고, 생성 엔진·rl 의 verifier 서버·(앞으로) eval 생성형 채점이 **같은 사본**(`_vendor`, §3.7)을 씀. 레코드는 `verifier_ref: "<이름>@<판>"` + 소스 sha256 을 남김(설계의 `meta.reward{verifier_ref, answer}` ㉡). 이유: 생성 엔진 안에 두면 rl·eval 이 생성 엔진을 사본으로 끌어와야 하고, eval 안에 두면 eval 판이 생성 열쇠를 흔듦[추론]. 정본 자리 확정은 조율자(설계 범위)지만 rl·eval 계약과 엮이므로 기록해 둔다.

### 3.7 엔진을 도구에 어떻게 싣나 — 재현성 규약(§G1 ③)과의 관계

| 안 | 내용 | 실행 열쇠 | 장단 |
|---|---|---|---|
| (가) 지금처럼 손 사본 | 도구마다 `gencore.py` 등 바이트 같은 사본 + 동일성 시험 | 도구 `src` digest 에 사본 포함 → 엔진이 바뀌면 그 도구 열쇠도 바뀜 | 생성기 다섯이면 사본 다섯 벌, 고칠 때마다 손으로 맞춤(지금 6,202줄 × 2 ㉠) |
| (나) **정본 패키지 + 기계 사본**(추천) | 정본 `packages/pmodel-gen/src/pmodel_gen/`, 도구에는 `src/<도구>/_vendor/pmodel_gen/` 를 **동기화 명령**이 복사(지금 `toolspec.sync_copies` 와 같은 개발 명령), 동일성 시험(`test_contract_vendor.py` 꼴 — 지금 `manifest.py` 가 이 방식 ㉠) | 그대로(사본이 `src` 안) — 도구가 언제 엔진 판을 받을지 **명시적으로** 정함 | 사본은 남지만 손으로 고치지 않음. 엔진을 고친 회차에 어느 도구를 동기화했는지가 git 에 남음 |
| (다) 패키지 의존 + digest 확장 | 도구가 `pmodel-gen` 을 import, `source_digest` 에 엔진 트리 digest 를 더함 | 엔진이 바뀌면 **모든 생성 도구 열쇠가 한꺼번에** 바뀜(§G1 ③ 이 피하려던 것) | 사본 없음. 하지만 한 도구만 고치려 해도 다른 도구 산출이 STALE 쪽으로 감 |

- 공용 사본 `factcheck.py` 두 벌·`gencore.py` 두 벌을 없애는 방법: (나)에서 정본을 `packages/` 로 옮기고 도구의 사본은 「기계 사본」이 되므로 **손으로 맞추는 두 벌**은 사라진다. `factcheck.py` 는 검사 플러그인 꾸러미(`packages/pmodel-gen/src/pmodel_gen/checks/fact/` 또는 별도 `pmodel-factcheck`)로 정본을 옮김.
- (다)를 고르지 않는 이유는 설계 원칙 「뒤 단계가 앞 단계를 STALE 로 만들지 않음」 정신과도 이어짐 — 엔진 한 줄 고침이 끝난 도구들의 실행 열쇠를 바꾸지 않게.

### 3.8 프레임워크 의존을 한 층에 가두기 — 칸 실행기 어댑터

엔진 안에서 모델과 말하는 자리를 **인터페이스 둘**로 좁힌다(둘 다 우리 것):

```
ModelCall(request_body: dict, ctx: CallCtx, turn: int) -> RawResponse      # 장부·캐시·시드·전송 — 언제나 우리 코드(ledger + transport)
ToolLoopRunner.run(system, user, tools: [ToolSpec], final: SchemaSpec,
                   call_limit, force_final_on_last, call: ModelCall) -> LoopResult   # 도구 반복 — 구현을 바꿔 꽂음
```

- **요청 본문은 언제나 엔진이 짓는다**(메시지 꼴·도구 인수 `canonical`·스키마 파일 바이트·차례별 시드·`extra_body`). 반복 구현은 「다음에 무엇을 보낼지」만 정하고, 본문을 짓는 함수는 엔진 것을 부른다 → 반복 구현을 바꿔도 **같은 응답이면 같은 `call_key`**(§2.5 에서 두 구현으로 확인 ㉠).
- `ToolLoopRunner` 구현: ① `own`(기본 — 36줄 반복 + 도구 실행·인수 검사) ② `pydantic_ai`(선택 — `Agent` + 우리 `Model` 하위 클래스 `LedgerModel.request()` 가 `to_openai`→`ModelCall`→`from_raw`; 프로필 손잡이·배너 끄기·`max_retries=0`·`StructuredDict` 깊은 복사·영어 검증 오류를 한국어로 바꾸는 `args_validator` 를 어댑터가 책임) ③ (지금) `deepagents` — 이행 동안만.
- 단일 호출 칸(생성·고쳐 쓰기·판정·풀이)은 반복이 없으므로 **어떤 틀도 거치지 않고** `ModelCall` 을 바로 부름.
- 틀이 들어오는 자리는 `cells/tool_loop_pydantic_ai.py` 한 파일뿐이고, 그 파일만 생성 환경 잠금에 `pydantic-ai-slim` 을 요구한다(설치 안 됐으면 그 구현을 고른 run 만 시작 전 거부).

### 3.9 Pydantic AI 위에 올렸을 때의 대응 vs 자체 경량

| 우리 개념 | Pydantic AI 위에서 | 자체 경량에서 |
|---|---|---|
| 생성기 묶음(pack) | 칸마다 `Agent` 하나를 묶음에서 지음: `system_prompt` = 이어 붙인 SKILL.md, `output_type` = `ToolOutput(StructuredDict(스키마 파일))`(도구 반복 칸) — 단일 호출 칸은 Agent 를 쓰지 않음 | 엔진이 묶음에서 요청 본문을 직접 지음 |
| 결정 검사 묶음 | 상태 기계의 `check` 칸(C1). `output_validator` 는 「반복 안에서 코드가 언제나 점검하고 대화로 되먹임」 꼴을 고를 때만(새 비교 갈래 후보) | `check` 칸 |
| 고쳐 쓰기 | 새 `agent.run`(새 요청, 피드백은 사용자 메시지) — `ModelRetry` 를 쓰면 대화 이어 붙이기로 뜻이 바뀜 | `rewrite` 칸 |
| 판정 점검표 | 판정 `Agent` 의 출력 스키마(점검표 → verdict → 인용) | 판정 칸 단일 호출 |
| LLM 도구 | `Tool.from_schema(fn, name, description, schema)`, 단위 맥락은 `deps` | `ToolSpec` + 36줄 반복 |
| 코드 플러그인 | 틀과 무관(엔진 등록표) | 같음 |
| 호출 상한·마지막 강제 | `UsageLimits` 예외를 잡음 + `LedgerModel` 이 차례를 세어 강제 | 반복 안 두 줄 |
| 장부·캐시·시드 | `LedgerModel` → 엔진 `ModelCall` | 엔진 `ModelCall` |
| 시험 | HTTP JSON 수준 `FakeEngine` 그대로(틀 무관) | 같음 |

### 3.10 생성기 다섯 — 이 구조로 표현한 예시 카드

**① CPT 다르게쓰기**(지금 판 2.13)
- 묶음 `cpt-rephrase` · 용도 `cpt` · 산출 `synthetic_text_jsonl`(+ 단위 장부 `generation_units`).
- skill: `gen/base` + `gen/src/<층>` + `gen/style/<explanatory|plain_language>` 또는 `gen/form/law_quoted_explain`; 판정 `judge/base` + `judge/src/<층>` + `judge/form/law_verbatim`.
- 코드 플러그인: `units`(조각 × 변종) · `assign`(문체·독자, 층별 허용 문체) · `context`(보존 목록·앞뒤 조각·법령 정식 이름) · `check`(numbers·modality·fluency·conditions·table_rows·hedges·legal_terms + diversity 기록만 — config `rephrase.fact_checks` ㉡) · `select`(C1 통과·가장 다양) · `breaker`(숫자·경계·양태·부정·단서) · `record`(CPT 글 조각).
- 칸: generate(n=3) → check → rewrite(c1 ≤1) → select → judge(교차 모델, 점검표, 인용 재대조) → rewrite(c2 ≤1) → record. 검증기 없음. LLM 도구 끔.

**② CPT 문답**(지금 판 3.4)
- 묶음 `cpt-qa` · 산출 `synthetic_jsonl`.
- skill: `gen/{base, src/<층>, form/<꼴 7>}`, `judge/{…}`, `solve`(왕복 `qx`).
- 플러그인: `units`(조각 → 문항 자리) · `span`(qakit — 정답 구간·오답·거짓 값) · `assign`(꼴) · `check`(text_checks·key_named·주제 이름 기록만 · factcheck 일부) · `verify`(`exact-span-1` — 왕복 답 ↔ 코드 정답) · `breaker`(정답 값 바꾸기) · `record`(CPT 문답 붙임).
- 칸: generate → check → rewrite(c1 ≤1) → solve(눈가림·원문 있이) → verify → judge → record.

**③ SFT 문답**(다음)
- 묶음 `sft-qa` · 용도 `sft` · 산출 = 대화 레코드(`chat_line` 계열 — 타입 이름은 sft 계약에서).
- skill: `gen/base`(사용자 질문 쓰기) · `gen/answer`(근거를 인용하는 응답 쓰기 — 응답 역할) · `gen/src/<층>` · `gen/form/<과제 꼴: 설명·비교·절차·사례 적용>`; 판정 `judge/{근거성, 지시 따르기, 어체}`.
- 플러그인: `units`(조각·문서) · `span`(근거 구간을 코드가 고름) · `check`(대화 꼴·언어·길이 + factcheck 로 응답 속 수치·조문이 근거와 같은지) · `record`(`messages[{role, content}]` + 출처·근거 구간).
- 칸: generate(질문) → check → generate(응답, 근거 포함) → check → rewrite(≤1) → judge → record. 차례 수는 묶음 설정(이번 주기 다턴 도구 사용 학습 없음 — D2-0035 ㉡). LLM 도구 끔.

**④ RL 문답**(다음)
- 묶음 `rl-qa` · 용도 `rl` · 산출 = `rl_tasks`(`{prompt, verifier_ref, answer?, pass_rate?, meta}` ㉡types.toml).
- skill: `gen/base`(문제 문장만 — 답은 코드) · `gen/form/<집합형·정확형·수치형>`; `solve`(정책 후보 모델이 풀기).
- 플러그인: `span`(정답을 원천에서 고정) · `check`(문제에 답이 새지 않음·한 답으로 정해짐) · `verify`(`set-f1-1`·`exact-1` — config `rl.rlvr_rewards` 와 같은 이름 ㉡, **정본 `pmodel-verify`**) · `record`(`rl_task` + `meta.reward{verifier_ref, answer}`).
- 칸: generate → check → rewrite(≤1) → solve(k회, 여러 모델) → verify → 정답률 거름(전부 맞힘·전부 틀림 제외 — 값은 rl 계약) → judge(선택) → record.

**⑤ 최종 평가 문답**(다음)
- 묶음 `bench-qa` · 용도 `bench` · 산출 = pbench 입력 후보(봉인은 pbench 몫).
- skill: `gen/{base, form/<객관식 4지·단답>}`, `judge/{정답 유일성, 근거 충분성, 누설}`, `solve`.
- 플러그인: `span`(근거·정답 코드 고정) · `check`(형식·보기 중복·정답 위치 고르게) · `verify`(`mcq-1`·`exact-1`) · `record`(`bench_item` — 출처·근거·정답·변별 지표).
- 칸: generate → check → rewrite(≤1) → solve(여러 기준 모델) → verify → 변별(정답률 구간) → judge → record → **사람 전수 검토**(D2-0445·0446 ㉡, 엔진 밖) → pbench 봉인. 생성 모델 계열 제약(`synth.bench_generator_family_differs: true` ㉡config)은 묶음이 precheck 로 요구. 근거 찾기·중복 대조는 pbench 결정적 색인 — LLM 도구 끔(사례형이 들어오면 선택 칸 후보).

### 3.11 지금 두 도구의 이행 지도(파일·함수 수준)

| 지금(두 도구) | 갈 곳 | 비고 |
|---|---|---|
| `gencore.py` 엔진·장부·상태 기계·측정·skill 읽기·정리·생각 샘·인용 대조 | `packages/pmodel-gen`: `endpoint`·`transport`·`ledger`·`flow`·`measures`·`skillpack`·`checks_common`·`cells.judge` | 손 사본 두 벌 → 정본 하나 + 기계 사본 |
| `gencore.GenChatModel`·`lc_to_openai`·`raw_to_ai`·`ensure_profile`·`run_agent`(LangChain·deepagents 307줄 ㉢앞선 검토 §1.1 — 직접 확인) | `cells/tool_loop_own.py`(36줄 반복 + 도구 실행) — 메시지 꼴 규칙(`canonical` 인수)은 엔진 본문 짓기로 | deepagents·langchain* 의존 제거 |
| `gencore.FakeEngine`·`FakeKnobs` · qagen `fakeqa.py` | `pmodel_gen.testing`(+ 장부 재생 엔진·사슬 묶기) | 시험 쪽 — 실행 사본에서 뺄 수 있음 |
| `gencore.RJ_CHECKLIST_*`·`QJ_CHECKLIST_V1` | 각 묶음 `checklists/judge.yaml` | 생성기 고유 자료를 공용 코드에서 뺌 |
| `gencore.PurposeSpec`·`register_purpose` | `registry` + `pack.yaml` 의 `purpose` | 씨앗을 키움 |
| `gencore.compare`(두 도구 사본)·rephrase `compare.py` | `pmodel_gen.compare` | |
| `factcheck.py`(2,702줄, 사본 두 벌) | 검사 플러그인 꾸러미(정본 하나) — `check` 이름 등록 | 다르게쓰기·문답·SFT·평가 공용 |
| `_frame.py`·`toolspec.py`(사본) · `cli.py`(64% 같음)·`checks.py`(49~55%)·`params.py`(62~77%)·`errors.py`(91~95%)·`meaning.py` | `pmodel_gen.frame`·`cli`·공통 precheck/postcheck·공통 매개변수 모델 | 도구에는 「묶음 이름 + 도구 고유 매개변수·오류·measure」만 남김 |
| rephrase `units.py`: `assign`·`styles_for`·`Unit`·`take_spread`·`neighbor_index`·`law_name_table`·`run_fact_checks`·`diversity_of`·`c1_of`·`explain_failures`·`feedback_of`·`c2_feedback_of`·`checklist_block`·`pick_break_kind`·`build_cpt_piece`·`recorded_below_floor` | `tools/rephrase/src/pmodel_rephrase/plugins.py`(`units`·`assign`·`context`·`check`·`select`·`breaker`·`record`) | 플러그인으로 남음 |
| rephrase `units.py`: `gen_attempt`·`judge_text`·`gen_nbest`·`process_unit`·`run_probes`·`unit_key_fn`·`RunEnv`·`user_prompt` 의 틀 | 엔진 `cells`·`flow`·`probes`·`ledger`(unit_key 식) | 묶음 선언으로 대신 |
| rephrase `rpcheck.py`·`sentcheck.py`·`textcheck.py`·`diversity.py` | 다르게쓰기 `check`·`select` 플러그인 | |
| qagen `units.py`: `plan_slots`·`make_chunk`·`attach_topics`·`topic_names`·`law_title`·`annex_of`·`forms_of`·`text_checks`·`key_named_check`·`mask_names`·`candidate_text`·`_form_note`·`_key_note`·`application_direction`·`dedup_pass`·`break_candidate`·`build_cpt_record` | `tools/qagen/src/pmodel_qagen/plugins.py` | |
| qagen `units.py`: `gen_attempt`·`roundtrip`·`judge_candidate`·`process_slot`·`run_probes`·`unit_key_fn` | 엔진 `cells`(`solve`·`verify`)·`flow` | 왕복 일치 규칙은 `pmodel-verify` 로 |
| qagen `qakit.py`(3,381줄)·`reccheck.py`·`feedback.py`·`factmeasure.py` | 문답 계열 `span`·`check` 플러그인(derive 사본 예정 그대로 — §G1 ③ 표) | |
| `skills/`·`prompts/` | 각 도구 `pack/`(§3.3 지도) | 판·sha256 이어짐 |

### 3.12 두 구현의 비교(같은 구조, 반복 칸 구현만 다름)

| 기준 | 자체 경량(`own`) | Pydantic AI 기반(`pydantic_ai` 어댑터) | 근거 |
|---|---|---|---|
| 반복 칸 코드 | 36줄 + 도구 실행·인수 검사 약 40줄[추론] | 어댑터 약 60~80줄(메시지 26 + 응답 14 + `Model` 하위 클래스·강제·검증 오류 번역)[추론 — 실험 함수 크기에서] | ㉠ `exp_ownloop.py`·`exp_funcmodel.py` |
| 지난 장부 재현 | 4,756/4,756 | 4,756/4,756 | ㉠ §2.5 |
| 의존 | 13꾸러미(pydantic 포함) | 19(어댑터 꼴) — 내장 꼴이면 28 | ㉠ §1.2 |
| 판 변화 위험 | httpx 고정(2024-12 뒤 정식 판 없음 — 안정이자 정체) | 2.x 90일 43판, 마이너마다 호환성 주의, 3.0 가능 시기. 본문을 우리가 지으므로 **열쇠는 안 흔들림**, 흔들리는 것은 반복 뜻(도구 병렬 실행·`end_strategy`·재시도 부품) | ㉠㉡ §1.1 |
| 이행 비용 | deepagents 걷어내기와 같은 일(재생 동등성 1회) | 같은 일 + 어댑터 유지 + 판 고정 관리 | [추론] |
| 확장성(이번 주기 생성기 다섯) | 단일 호출이 기본 — 충분 | 얻는 것 거의 없음 | §3.10 |
| 확장성(다음 주기 — 도구 사용·MCP·다중 에이전트) | 우리가 더 짜야 함 | MCP·도구 집합·사람 승인·지속 실행 등 이미 있음 ㉡ | |
| 한국어 | 모든 글이 우리 것 | 인수 검증 오류·Native/Prompted 지시가 영어 — 어댑터가 막아야 함 | ㉠ §2.3 |
| 관측·외부 전송 | 없음 | 기본 꺼짐, 배너는 환경 변수로 끔 | ㉠ §1.7 |
| 라이선스 | Apache-2.0(우리) + BSD·MIT | MIT·BSD·Apache·ISC·PSF + MPL-2.0(certifi, 이미 있음) | ㉠ |

---

## 4. 결론

### 4.1 추천

**자체 경량 엔진 + 칸 실행기 어댑터 자리(인터페이스는 우리 것) — 이번 주기의 반복 구현은 `own`, Pydantic AI 는 다음 주기 도구 사용 생성기가 생길 때 같은 자리에 꽂아 이번 실험 틀로 다시 비교한다.** 그리고 사람 추가 지시대로 **공통 엔진 하나(`packages/pmodel-gen` 정본 + 기계 사본) + 생성기 묶음(skill·스키마·꼴·점검표·레코드는 자료, 결정 규칙은 이름 등록 플러그인)** 으로 두 도구를 옮긴다.

근거:
1. 요청 본문을 우리가 지어야 재현성(지난 장부 재사용·열쇠 안정)이 지켜진다 — 내장 꼴은 0%, 어댑터 꼴·자체 반복은 100% ㉠. 그러면 Pydantic AI 가 맡을 수 있는 것은 반복 하나인데, 그것은 36줄이다.
2. Pydantic AI 의 핵심 기능(출력 검증 재시도)은 대화 이어 붙이기라 우리 attempt 규약과 뜻이 다르다 ㉠(§1.3). 쓰려면 규약을 바꾸는 사람 결정이 먼저다.
3. 판 변화(1.8일에 한 판, 마이너마다 호환성 주의, 3.0 가능 시기) ㉠㉡ 대비 이번 주기 이득이 작다.
4. 그러나 어댑터 자리를 남기면 되돌리기·다시 고르기가 싸다 — 이번 실험으로 같은 장부에서 두 구현이 같은 열쇠를 낸다는 것을 확인했다.
5. 진짜 비용은 우리 코드의 중복(6,202줄 사본 × 2 + 사본 아닌 모듈 30~95% 겹침 ㉠)이고, 생성기 셋을 더하기 전에 엔진·묶음으로 나누는 것이 가장 크게 줄인다.

### 4.2 이행 단계와 각 단계의 확인 방법

| 단계 | 할 일 | 원격 호출 | 확인 방법(통과 기준) |
|---|---|---|---|
| 0 | **지금 진행 그대로**: 판 2.13·3.4 새 파일럿 → 새 표본 두 감사자 감사 → D2-0468 ① 기준 판단(D2-0469 끝 순서 ㉡) | 계획대로 | 장부 그대로 |
| 1 | **엔진 뽑기(동작 보존)**: `packages/pmodel-gen` 정본 + 두 도구 기계 사본, 반복 = `own`(deepagents·langchain 제거), 묶음 꼴로 skill·prompt·점검표 자리 옮김(바이트 그대로) | **0** | ① 단계 0 의 마지막 파일럿 장부를 `reuse` 로 넣어 **보낸 호출 0**(`calls.sent = 0`) ② 산출 레코드·단위 상태·이유 바이트 같음(`harness.version` 등 바뀐 칸 목록만 허용 — 미리 적어 둠) ③ 시험 597개 통과(틀을 직접 보는 `test_engine.py` 와 하네스 판 문자열 두 줄만 고침) ④ 이번 실험의 사슬 대조를 시험으로 옮겨 100% |
| 2 | **플러그인·등록표 정리**: 두 `units.py` 를 엔진 `cells/flow` + 도구 `plugins.py` 로 가름, `cli/checks/params` 공통부를 엔진 `frame` 으로 | 0 | 단계 1 과 같은 재생 동등성 + `test_shared_modules_identical` 를 기계 사본 동일성 시험으로 바꿈 |
| 3 | **판정·생성 칸 꼴 비교**(앞선 검토 사람이 정할 것 [2]·[3] — 결정 뒤): 판정 단일 호출 대 지금, 생성 단일 호출 + 고쳐 쓰기 2회 대 지금 | 비교 갈래만(생성은 캐시 재생) | 같은 조각 짝 비교: 유효 채택률·망침 표본 감도·판정 일치율·채택 1건당 토큰, 문답은 감사 결함률(새 표본) |
| 4 | **새 생성기 첫 묶음**(SFT 또는 RL — 계약 판 뒤): 묶음 추가 + 필요한 플러그인만 | 파일럿 | 엔진 코드 변경 줄 수를 measure 로 남김(목표: 엔진 변경 없음 또는 등록표 이름 추가만), 파일럿 → 새 표본 감사 |
| 5 | (선택·다음 주기) **도구 사용 생성기에 `pydantic_ai` 반복 구현 꽂기** | 0 → 비교 | 같은 장부 재생에서 `own` 과 `call_key` 100% 같음(이번 `exp_funcmodel.py` 를 시험으로) → 그 뒤 도구 사용 칸에서만 비교 |

- 단계 1 을 단계 0 앞에 두지 않는 이유: 동작 보존이라도 실행 열쇠가 바뀌어 새 산출이 되고, 재생 동등성 확인이 실패하면 측정 일정이 밀린다(앞선 검토 §4.2 와 같은 판단).

### 4.3 위험과 막는 법

| 위험 | 막는 법 |
|---|---|
| 재생 동등성이 깨짐(도구 결과·메시지 꼴의 미묘한 차이) | 단계 1 은 바뀐 칸 목록을 미리 적고, 깨지면 사슬 대조 도구로 첫 차이 차례를 찾음(이번 실험이 첫 시도에서 세 가지를 그렇게 찾음 — §2.5) |
| 기계 사본이 정본과 갈라짐 | 동일성 시험(지금 `manifest.py` 꼴) + 동기화 명령 하나 |
| 묶음 자료가 커져 「설정이 코드가 됨」 | 묶음은 켬/끔·횟수·이름·글만. 조건 분기는 플러그인 코드로(설정에 식을 쓰지 않음 — `_target_` 금지와 같은 선) |
| 엔진 변경이 생성기 다섯 모두에 번짐 | 기계 사본 — 도구마다 동기화 시점을 정함(§3.7 (나)) |
| (선택 구현) Pydantic AI 판 변화 | 어댑터 꼴만 허용(내장 OpenAI 모델 금지), 잠금 파일·2주 규칙, 판을 올릴 때 장부 재생 대조 100% 를 조건으로 |

---

## 5. 채택하지 않은 것(이유)

- **Pydantic AI 내장 OpenAI 모델 꼴(`OpenAIChatModel` + `VLLMProvider`) 그대로** — 지난 장부와 본문 0% 같음, gpt-oss 최종 답 강제 풀림·생각 되돌림·영어 지시 덧붙임·차례마다 같은 시드 ㉠(§2.3·§2.4).
- **C1 결정 검사를 `output_validator`+`ModelRetry` 로 옮기기** — 대화 이어 붙이기 재시도라 attempt 규약(새 요청·`feedback_sha256`)과 뜻이 다름. 「반복 안에서 코드가 언제나 점검」 꼴을 원하면 비교 갈래 후보로만(앞선 검토가 본 「모델 재량 자기 점검」의 대안이 될 수는 있음).
- **`pydantic_graph` 로 상태 기계** — 80줄 상태 기계로 충분, 2.0 에서 영속화 삭제 ㉡, 안정성 정책 언급 없음 ㉡.
- **`pydantic_evals`** — 두 감사자 일치·짝 부트스트랩 없음 ㉠, span 속성 변동 ㉡, 의존 23 ㉠. 우리 `compare`·감사 시트 유지.
- **`TestModel` 로 시험 대역 대체** — 도메인 손잡이(거절·잘림·생각 샘·인용 불일치)를 못 냄 ㉡. HTTP JSON 수준 `FakeEngine` 유지.
- **플러그인 등록에 entry point** — 설치 상태가 플러그인 집합을 정함(재현성·「설정은 파일에」와 어긋남).
- **엔진을 패키지 의존으로(사본 없이) + digest 확장** — 엔진 한 줄 고침이 모든 생성 도구 열쇠를 바꿈(§G1 ③).
- **출력 스키마 정본을 pydantic 모델로**(사람 추가 지시의 예시) — 스키마 바이트가 pydantic 판에 기대 열쇠가 흔들릴 수 있음(실험에서 `title` 끼워 넣기 ㉠). JSON Schema 파일 정본 + pydantic 은 선택.
- **deepagents 유지** — 앞선 검토 §5 판단 유지(쓰는 기능 = 반복 하나, 이번에 36줄로 같은 열쇠 재현 ㉠).
- **생성기 다섯을 도구 하나(`gen` 명령 + 묶음 인자)로 합치기** — 산출 타입·계약·tool.toml·게이트가 생성기마다 다르고 spine 이 도구 폴더 단위로 돎 ㉡. 도구 폴더는 생성기마다 두되 그 안을 「엔진 사본 + 묶음 + 플러그인」으로 얇게(사람이 정할 것 [3] 에서 후보로 둠).

---

## 6. 사람이 정할 것 (`docs/decisions/open.md` Q2 등록 제안 — 번호는 조율자가 매김, 지금 마지막 = Q2-167)

앞선 검토의 사람이 정할 것 [1](공용 틀)·[2](판정 칸 에이전트 여부)·[3](단순 흐름 고쳐 쓰기 횟수)과 겹치는 부분은 [1] 이 그 [1] 을 보강·대체한다. [2]·[3] 은 앞선 검토 안건 그대로(새로 등록하지 않음).

```
── 사람이 정할 것 [1] ──
  변수      : 「생성기 묶음 공용 엔진에서 도구 반복 칸을 무엇으로 구현할지」(앞선 검토 [1] 을 보강·대체)
  지금 값   : deepagents 0.7.32 기반(D2-0441 ③·D2-0443) — 생성·판정 칸이 에이전트, 생성 환경 60꾸러미
  후보      : (가) 자체 경량 — 36줄 반복 + 도구 실행, 요청 본문·장부는 엔진. 의존 13. 지난 장부 4,756차례 call_key 100% 재현
              (나) 조합 — 엔진 인터페이스·본문·장부는 우리 것, 반복만 Pydantic AI(우리 Model 어댑터 약 60~80줄). 의존 19,
                   판 변화 2.x 90일 43판. 같은 4,756차례 100% 재현. 다음 주기 도구 사용·MCP 기능을 바로 씀
              (다) Pydantic AI 전면(내장 OpenAI 모델 꼴) — 코드는 가장 적으나 지난 장부와 본문 0% 같음,
                   gpt-oss 최종 답 강제 풀림·생각 되돌림·영어 지시 덧붙임
  선행 연구 : 저장소 안 docs/research/2026-11-14_generation-framework-architecture.md(자체 경량 추천),
              2026-11-12_deepagents-generation-harness.md §2.5(「에이전트가 단일 호출보다 낫다는 근거 없음」),
              이 문서 §2.4·§2.5(실험) / 저장소 밖 Pydantic AI 판 정책·업그레이드 안내·GitHub releases(마이너마다 호환성 주의),
              Anthropic「Building effective agents」(잘 정의된 과제는 미리 정한 코드 경로) — 우리 조건에서 틀별 품질 차이를
              잰 선행 연구 없음(본문이 같으면 품질 차이도 없음 — 이번 실험이 보인 것)
  영향      : 생성 환경 의존·잠금, 다음 주기 도구 사용 생성기의 구현 비용, 이행 단계 1 의 내용
  추천      : (가) — 본문을 우리가 지어야 재현성이 지켜지고 그러면 틀이 맡을 몫이 36줄 반복뿐이다. 어댑터 자리를 남겨 (나)로 언제든 옮김
  되돌리기  : 가능 — 반복 구현은 어댑터 자리 한 파일, 같은 장부 재생으로 call_key 같음을 확인하고 바꿈
```

```
── 사람이 정할 것 [2] ──
  변수      : 「공용 생성 엔진을 도구에 어떻게 실을지 — 실행 열쇠(재현성)가 엔진 변경에 어떻게 반응할지」(설계 §G1 ③ 개정)
  지금 값   : 바이트 같은 손 사본(gencore·factcheck·_frame·toolspec — 6,202줄 × 2), 동일성 시험이 지킴
  후보      : (가) 손 사본 유지 — 생성기 다섯이면 다섯 벌을 손으로 맞춤
              (나) 정본 packages/pmodel-gen + 도구 안 기계 사본(_vendor, 동기화 명령 + 동일성 시험 — 지금 manifest.py 방식).
                   엔진을 고쳐도 동기화한 도구만 열쇠가 바뀜
              (다) 패키지 의존 + 도구 소스 digest 에 엔진 트리를 더함 — 사본 없음, 엔진 한 줄 고침에 모든 생성 도구 열쇠가 바뀜
  선행 연구 : 저장소 안 docs/design/generation-common.md §G1 ③(「패키지로 두지 않는 이유」), packages/pmodel-testing/tests/
              test_contract_vendor.py(기계 사본 선례), _frame.py 의 source_digest / 저장소 밖 선행 연구 없음 — 우리가 처음 정하는 값
  영향      : 공용 코드 고치는 절차, 생성기 추가 비용, 실행 열쇠·STALE 규칙
  추천      : (나) — 손으로 맞추는 사본을 없애면서도 「한 도구를 고쳐 다른 도구 산출이 STALE 되지 않음」을 지킨다
  되돌리기  : 가능 — 기계 사본을 손 사본으로 되돌리는 것은 파일 복사뿐
```

```
── 사람이 정할 것 [3] ──
  변수      : 「생성기를 어떤 단위로 둘지 — 공통은 엔진 코드, 개별 역할은 생성기 묶음(skill·스키마·꼴·점검표·레코드 = 자료)과
              이름 등록 플러그인(단위·정답 구간·검사·검증기·레코드 = 코드)」(사람 추가 지시 2026-11-14 의 구조안)
  지금 값   : 도구 두 개가 각자 units·checks·cli 를 가짐(사본 아닌 모듈도 30~95% 겹침), 판정 점검표가 공용 모듈 안
  후보      : (가) 도구 폴더는 생성기마다 두고 그 안을 「엔진 사본 + 묶음(pack/) + plugins.py」로 얇게 — spine·계약·tool.toml 그대로
              (나) 생성 도구 하나(gen) + 묶음 인자 — 도구 폴더가 하나, 산출 타입·tool.toml·게이트를 묶음마다 선언하도록 spine 을 넓혀야 함
              (다) 지금 꼴 유지, 새 생성기마다 도구를 복사해 시작
  선행 연구 : 저장소 안 gencore.PurposeSpec(용도 등록표 — 씨앗), 앞선 검토 §3(칸 목록), docs/research/2026-10-30_datagen-external-solutions.md
              (NeMo Data Designer 의 열(column) 단위 설계 — 착상만) / 저장소 밖 우리 규약(재현성·도구 독립)을 지키는 생성기 묶음 꼴의
              선행 연구 없음 — 우리가 처음 정하는 값
  영향      : SFT·RL·평가 생성기를 여는 비용, 이행 단계 2 의 범위, 계약 문서 꼴(도구 계약 = 묶음 선언 + 플러그인 목록)
  추천      : (가) — 사람 지시의 「공통은 코드, 개별은 skill·도구」를 그대로 이루면서 spine·계약·도구 독립 원칙을 건드리지 않는다
  되돌리기  : 가능 — 묶음은 자리 옮김이고 skill 판·sha256 이 이어짐. (나)로 가려면 그때 spine 을 넓히면 됨
```

```
── 사람이 정할 것 [4] ──
  변수      : 「모델이 스스로 부르는 LLM 도구(자기 점검·앞뒤 조각·법령 이름·인용 확인)의 기본값」
  지금 값   : 생성 칸 자기 점검 켬(self_check_tool: true)·앞뒤 조각·법령 이름 켬, 판정 칸 인용 확인 등 켬(Q2-162 열림)
  후보      : (가) 모두 기본 끔 — 같은 일을 코드 칸(검사 → 고쳐 쓰기, 맥락 미리 넣기, 인용 재대조)이 언제나 함. 도구 반복 칸은 엔진에 남김
              (나) 지금 그대로 켬
              (다) 생성기별로 — 다르게쓰기만 앞뒤 조각 켬, 나머지 끔
  선행 연구 : 저장소 안 앞선 검토 §1.2(자기 점검 탈락 뒤 다시 점검 없이 고쳐 냄 83%, 판정 도구 거의 전부 인용 확인 — 코드가 어차피
              재대조), 11-13 조사 §0 ⑤(효과의 원천은 코드 검사 결과를 넣은 고쳐 쓰기) / 저장소 밖 CRITIC·Tyen 외 2024(그 문서 인용)
  영향      : 호출 수·토큰(다르게쓰기 채택 1건당 토큰), 판정 칸 꼴(앞선 검토 [2] 와 엮임 — 판정 도구 끔은 그 결정을 따름)
  추천      : (가) — 측정상 도구가 하는 일이 코드가 이미 하거나 미리 넣을 수 있는 일이고, 비교 갈래(이행 단계 3)로 근거를 확인한 뒤 확정
  되돌리기  : 가능 — 묶음의 llm_tools 이름 목록 한 줄
```

- 설계 범위 안의 결정(구현자 몫 — 장부에 「설계 범위 안의 결정」으로): 엔진 모듈 경계(§3.2), 묶음 폴더 꼴·`pack.yaml` 칸 이름(§3.3), 출력 스키마 정본 = JSON Schema 파일(§3.3 — 사람 추가 지시 예시와 다르므로 조율자가 사람에게 한 줄로 알림 권함), 플러그인 등록 = 명시 모듈 목록 + 이름 등록표(§3.4), 검증기 정본 자리 `packages/pmodel-verify`(§3.6 — rl·eval 계약과 엮이므로 조율자 확인).

---

## 7. 출처

저장소 안(읽기만):
- `docs/research/2026-11-14_generation-framework-architecture.md`, `2026-11-12_deepagents-generation-harness.md`, `docs/design/generation-common.md`(§G1·G3·G4·G5·G6), `docs/design/architecture.md`(rl·verifier 줄), `docs/plan/rebuild-plan.md` D2-0442·0443·0453·0464·0466~0469, `recipes/police/config/{synth,rephrase,qagen,rl}.yaml`·`types.toml`(verifier·rl_tasks 줄), `docs/decisions/open.md`(Q2-162, 마지막 번호 Q2-167)
- 코드: `tools/{rephrase,qagen}/src/pmodel_*/{gencore,units,checks,cli,params,errors,meaning,_frame,toolspec}.py`, `tools/eval/src/pmodel_eval/scoring.py`, `packages/pmodel-core/pyproject.toml`·`packages/pmodel-testing/tests/test_contract_vendor.py`
- 장부: `output/rephrase/rephrase-pilot-units.qwen3-5-122b-a10b/e948c598febc/calls/*.jsonl.zst`(3,203줄), `output/qagen/qagen-pilot-units.qwen3-5-122b-a10b/01063fcbe53a/calls/*.jsonl.zst`

저장소 밖(2026-11-14 조회):
- PyPI JSON(판·날짜·라이선스·필수 의존 ㉠): [pydantic-ai-slim](https://pypi.org/pypi/pydantic-ai-slim/json) · [pydantic-graph](https://pypi.org/pypi/pydantic-graph/json) · [httpx2](https://pypi.org/pypi/httpx2/json) · [httpx](https://pypi.org/pypi/httpx/json)
- [Pydantic AI Version Policy](https://pydantic.dev/docs/ai/project/version-policy/) — 마이너 무파괴 약속·사용 중단·3개월·V1 보안 6개월·약속 밖 항목 ㉡
- [Pydantic AI Upgrade Guide / Changelog](https://pydantic.dev/docs/ai/project/changelog/) — 2.0 깨는 변경 목록·베타 일정 ㉡
- [pydantic/pydantic-ai GitHub releases](https://github.com/pydantic/pydantic-ai/releases) — 2.62~2.68 호환성 주의 문단 ㉡
- [Pydantic AI Output](https://pydantic.dev/docs/ai/core-concepts/output/) — 출력 꼴 셋·검증기·재시도 예산·`StructuredDict` ㉡
- [HTTPX2 이행 안내](https://pydantic.dev/docs/httpx2/get-started/migration/) — httpx 갈래·같은 공개 API ㉡검색 요약
- 설치된 꾸러미 소스(임시 환경, 읽기): `pydantic_ai/providers/vllm.py`(vLLM 프로필 — gpt-oss `tool_choice`·스키마 지시 덧붙임 주석, vLLM 이슈 #44216·#3490 인용), `models/openai/_chat_model.py`(본문 조립·`max_completion_tokens`), `models/openai/_reasoning.py`, `profiles/openai.py`(`openai_chat_send_back_thinking_parts`), `settings.py`(`tool_choice` 문서), `agent/__init__.py`(`_instrument_default = False`), `prices.py`(`update_in_background`) ㉡
- 실험 코드·결과: `/home/knpu/.claude/jobs/e23e1d7f/tmp/pydai/`(§2 표 — 저장소 밖, 휘발)
