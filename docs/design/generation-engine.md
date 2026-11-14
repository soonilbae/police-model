# 생성 엔진과 생성기 묶음 — 공통은 코드(엔진), 생성기별 역할은 묶음(skill 자료 + 도구) · 설계 정본 판 1

> **상태(2026-11-14)**: 설계 정본 **판 1** 문안. 코드·`tool.toml`·config·레시피·types.toml 은 **바꾸지 않음** — 이 문서의 표·시그니처·선언 꼴을 이행 회차(§E9)가 옮긴다. 이 문서는 사람 확인을 받은 뒤 이행을 시작한다(D2-0470 끝 순서).
>
> **근거 결정**: **D2-0470**(자체 경량 · 공통 엔진 + 생성기 묶음 · 도구 두 갈래 · 검증기 정본 한 곳 · 출력 스키마 = JSON Schema 파일 · 대상 다섯) · D2-0441 ④(바깥 흐름 코드 고정) · D2-0442 ③(자기 판정 위험 보완) · D2-0443(엔진·장부·열쇠 둘·`reuse`) · D2-0453(교차 판정) · D2-0464(CPT 문답 기준) · D2-0466~0469(다양성·규칙 정리·멈출 기준) · D2-0021(실행 시점에 에이전트 없음) · D2-0049(설정값은 config 한 곳).
> **조사(다시 조사하지 않고 인용)**: 「조사 P」 = [`docs/research/2026-11-14_pydantic-ai-generation-architecture.md`](../research/2026-11-14_pydantic-ai-generation-architecture.md)(§2 실험·§3 구조·§3.10 카드·§3.11 지도·§4.2 단계) · 「조사 F」 = [`docs/research/2026-11-14_generation-framework-architecture.md`](../research/2026-11-14_generation-framework-architecture.md)(실측 §1·사람이 정할 것 [2]~[4]).
> **이 문서가 대체하는 곳**: [`generation-common.md`](generation-common.md) 의 §G1 ③ 의 `gencore.py`·`factcheck.py` 행과 「패키지로 두지 않는 이유」, §G4.3 의 「LangChain `wrap_model_call` 미들웨어」 표현, §G5.1 의 `chat_model()`, §G6.1(deepagents 최소 꼴), §G6.2 ①·③ 의 「에이전트를 지음·판정 도구 목록」, §G6.4 의 잠금 내용, §G6.5 의 skill 자리. **그대로 정본으로 남는 곳**: §G0·§G2(조각)·§G3(상태 기계의 뜻·상태 닫힌 목록)·§G4.1·§G4.2·§G4.4(열쇠·시드·재개)·§G5.2~§G5.4(끝점 표·요청 꼴·전송)·§G6.2 의 나머지(작성자 가림·출력 구조·인용 재대조·망침 표본·판정 비용)·§G6.3·§G7~§G16. 거기 적힌 일을 **어느 코드가 하는지**만 이 문서로 옮겨 온다.
> **표기**: ㉠ = 이 문서를 쓰며 내가 잰 값(코드·산출·`sha256sum`·`grep`) · ㉡ = 원문(설계·장부·config)에서 읽은 값 · 조사 P·F 의 수치는 그 문서의 절을 가리키고 옮겨 적지 않는다. 설정 **값**은 config 를 가리키고 이 문서에 복제하지 않는다.

---

## E0. 한눈에

```
                     packages/pmodel-gen/src/pmodel_gen/   (정본 — 생성기마다 다르지 않은 것 전부)
                     endpoint · request · transport · ledger · schema · pack · registry · cells/* · flow
                     cleanup · quotes · measures · output · gencli · compare · errors · plugins/fact · testing/*
                                  │  기계 사본(동기화 명령 — §E7.2), 손으로 고치지 않음
          ┌───────────────────────┼─────────────────────────────┐
tools/rephrase/                tools/qagen/                   tools/<새 생성기>/
  src/pmodel_rephrase/           src/pmodel_qagen/              src/pmodel_<이름>/
    _vendor/pmodel_gen/            _vendor/pmodel_gen/            _vendor/pmodel_gen/
    _vendor/pmodel_verify/(선택)    _vendor/pmodel_verify/         _vendor/pmodel_verify/
    plugins.py  ← 코드 플러그인     plugins.py                      plugins.py
    params.py · cli.py(얇음)        params.py · cli.py              params.py · cli.py
  pack/  ← 생성기 묶음(자료)      pack/                           pack/
    pack.yaml · skills/ · prompts/ · schemas/ · tools/ · forms.yaml · checklists/ · checks.yaml · record.yaml
  tool.toml (도구 계약 — 지금 꼴 그대로)
```

- **엔진** = 칸 순서·재시도·장부·캐시·재생·측정·쓰기 틀·시험 대역. 생성기 고유 자료를 갖지 않는다.
- **생성기 묶음** = skill·프롬프트·출력 스키마·꼴·판정 점검표·검사 선택·레코드 꼴 — **파일**.
- **코드 플러그인** = 단위 나누기·정답 구간·배정·맥락·결정 검사·고르기·검증·거름·망침·레코드 짓기 — 이름으로 등록, 설정·묶음은 이름으로 고름.
- **LLM 도구** = 모델이 부르는 함수 — 엔진 기본 **끔**(D2-0470 ③).
- **도구 폴더는 생성기마다 하나**(조사 P [3] (가) — D2-0470 ②): spine·도구 계약·`tool.toml` 단위는 그대로다.

## E1. 원칙과 범위

1. **자체 경량**(D2-0470 ①): 칸 실행은 우리 코드. deepagents·langchain·langchain-core·langgraph·langchain-openai 를 생성 환경에서 뺀다. 엔진 의존 = 표준 라이브러리 + `httpx`(전송 모듈 안에서만 늦게 import) · `zstandard` · `pyyaml` · `pydantic`(공통 파라미터 모델에서만). JSON Schema 검사 꾸러미는 쓰지 않고 엔진의 작은 검사기(§E2.3 `schema`)로 한다 — `jsonschema` 는 두 환경 어디에도 없다 ㉠.
2. **요청 본문은 엔진이 바이트까지 결정한다**: 메시지 꼴, 도구 인수 `canonical`(키 정렬·공백 없음), 스키마 파일 바이트, 차례별 시드, `extra_body`. 반복 구현(§E3.4)이나 나중에 꽂을 틀은 「다음에 무엇을 보낼지」만 정하고 본문은 엔진 함수로 짓는다. 근거: 본문을 우리가 지으면 반복을 누가 돌리든 지난 장부 호출 열쇠가 같고, 틀이 본문을 지으면 한 차례도 같지 않았다(조사 P §0 ①②·§2.4·§2.5).
3. **재현성 규약은 바꾸지 않는다**: 호출 열쇠 `call_key`(모델 호출 한 번 — 캐시·기록) · 단위 열쇠 `unit_key`(단위 시도의 이름표) · 실행 열쇠(소스 지문 포함)의 뜻은 생성 공통 §G4 그대로. 캐시·재생은 장부 한 곳(§E2 `ledger`), 실행 사이 재사용은 명시 입력 `reuse` 만, `work/` 에 숨은 캐시 없음.
4. **흐름은 코드가 고정**(D2-0441 ④): 칸 순서는 엔진 하나(§E3.1). 묶음은 칸마다 켬/끔·횟수·이름만 적고, 설정에 식·조건 분기·`모듈:함수` 경로를 쓰지 않는다(D2-0042~0047 의 `_target_` 금지와 같은 선). 모델이 흐름을 고르지 않는다.
5. **오프라인**: 네트워크는 `generate` 명령의 끝점 하나(생성 공통 §G5.4). 관측·추적 송신 없음. 시험은 가짜 끝점과 장부 재생으로 원격 호출 0.
6. **설정은 파일**: 사람이 정하는 값 = config(한 곳 — D2-0049) → spine 이 도구 파라미터로 넣음 · 생성기 고유 계약 상수(skill·스키마·점검표·칸 횟수 기본) = 묶음 파일 · 기계 값(끝점 주소·동시성·인증 변수 이름) = `pmodel.toml`.
7. **도구 독립**: 도구끼리 import 하지 않음. 엔진은 `pmodel_core`·도구 모듈을 import 하지 않는다(도구 고유의 틀·manifest 사본은 주입받음 — §E2.4). 엔진 사본은 도구 `src` 안에 있다.
8. **뒤 단계가 앞 단계를 낡게 하지 않음**: 엔진 정본을 고쳐도 **동기화한 도구만** 열쇠가 바뀐다(§E7).

**범위 안**: 모델을 부르는 생성 도구 — 다르게쓰기 `rephrase`, CPT 문답 `qagen`, 앞으로의 SFT 문답·RL 문답·최종 평가 문답 생성기.
**범위 밖**: 조각 `chunk`(모델 없음), `derive`(결정적), `pbench` 봉인, 사람 감사 작업. 그리고 **`_frame.py`·`toolspec.py`** — 이 둘은 생성 전용이 아니라 `chunk`·`derive`·`pbench`·`qagen`·`rephrase` 다섯 도구가 바이트 같은 사본으로 함께 쓰는 실행 틀이다(sha256 다섯 벌 같음 ㉠). 조사 P §3.2·§3.11 의 「`_frame`·`toolspec` → 엔진 `frame`」 은 이 사실과 맞지 않아 **고쳤다**: 엔진은 그 둘을 옮기지 않고, 도구가 가진 사본을 주입받아 쓴다(§E2.4, 열린 질문 Q-E7).

## E2. 엔진 모듈 경계와 공개 인터페이스

### E2.1 자리

- 정본: `packages/pmodel-gen/`(작업 공간 구성원, 배포 이름 `pmodel-gen`, import 이름 `pmodel_gen`). `src/pmodel_gen/` 아래 **모든 모듈은 상대 import 만** 쓴다(사본이 `pmodel_<도구>._vendor.pmodel_gen` 으로 import 되므로).
- 판: `pmodel_gen/__init__.py` 의 `GENCORE_VERSION`(지금 `gencore.py` 의 `"gc-2"` 를 이어 이행 첫 판 `"gc-3"`). 판 올림 규칙 §E7.4.
- 시험: `packages/pmodel-gen/tests/`(엔진 단위 시험·장부 재생 시험), 사본 동일성은 `packages/pmodel-testing`(§E7.1).
- spine 줄 상한(D2-0046)은 spine(`pmodel-core`)의 규칙이고 이 패키지에는 걸리지 않는다. 대신 엔진 크기를 이행 단계마다 measure 로 남긴다(§E9).

### E2.2 모듈 표

| 모듈 | 책임 | 지금 어디서 오나 ㉠ | 외부 의존 |
|---|---|---|---|
| `errors` | 생성 공통 오류 이름·회복 문구 목록, 예외 꼴 | `gencore.GenError`·`TransportFailure`·`AuthFailure` · 두 `errors.py` 의 공통 줄 | — |
| `canon` | `canonical`·`sha_hex`·NFC·정규화 보조 | `gencore.canonical`·`sha_hex`·`norm_cmp` | — |
| `endpoint` | 끝점 표 읽기(env), 등록부 항목 → 모델 명세, `extra_body` 짓기, 교차 판정 짝, 끝점 사실(`/v1/models`·`/version`) 읽기와 precheck 판정 | `gencore.EndpointInfo`·`endpoint_from_env`·`extra_body_of`·`paired_choice`·`RESERVED_REQUEST_FIELDS` · 두 `checks.py` 의 끝점 검사부(사본 아닌데 같은 일) | `httpx`(사실 읽기만) |
| `request` | **요청 본문 짓기**: 장부 꼴 요청, 도우미 차례·도구 차례 꼴, 장부 꼴 → 보낼 본문, 정규화, `call_key` | `gencore.http_body`·`normalize_request`·`call_key` · `lc_to_openai`·`raw_to_ai` 의 메시지 꼴 규칙 | — |
| `transport` | 비동기 전송·끝점별 세마포어·시간 초과·전송 재요청(대기 2·4·8초)·인증 실패 구분 · 가짜 끝점 연결 자리 | `gencore.Engine`·`HttpEngine`·`EngineResult` | `httpx` |
| `ledger` | 시드 넣기·캐시 조회(이 run 부분 산출 → `reuse`)·원응답 기록·같은 열쇠 동시 호출 한 번·연속 실패 중단 | `gencore.CallLedger`·`CallCtx`·`CallResult`·`seed_for` | `zstandard` |
| `schema` | 묶음의 JSON Schema 파일 읽기, `response_format`·최종 답 도구 정의 짓기, 응답 인수 검사(작은 검사기) | 두 `units.py` 안 출력 스키마 dict | — |
| `pack` | 묶음 읽기·선언 검사·지문·skill 머리 검사·skill 이어 붙이기·프롬프트 틀 채우기 | `gencore.Skill`·`load_skill`·`compose_system_prompt` · 두 `units.py` 의 `gen_skill_names`·`judge_skill_names`·`prompt_template`·`prompts_sha256` | `pyyaml` |
| `registry` | 코드 플러그인·LLM 도구·검증기 이름 등록표, 이름 풀기, 기술자(descriptor) | `gencore.PurposeSpec`·`register_purpose`(씨앗) | — |
| `cells/*` | 칸 실행기(§E3) — `generate`·`check`·`rewrite`·`select`·`solve`·`verify`·`filter`·`judge`·`record`·`probe` + `tool_loop`(반복 구현 자리) | `gencore.run_single`·`run_agent`·`check_judge`·`check_judge_snapped`·`snap_judge_quotes` · 두 `units.py` 의 `gen_attempt`·`gen_nbest`·`judge_text`/`judge_candidate`·`roundtrip`·`run_probes`·`probe_order` | — |
| `flow` | 단위 상태 기계 — 묶음 `flow` 를 읽어 칸 순서·재시도 정책·상태·이유를 고정, 단위 병렬 실행 | `gencore.run_state_machine`·`run_units`·`UnitOutcome`·`GenAttempt`·`C1Result`·`JudgeOutcome`·`c2_dict` · 두 `units.py` 의 `process_unit`·`process_slot` 공통부 | — |
| `cleanup` | 정리 `clean-gen-1`·거절·빈 양식·생각 샘·길이 잘림(엔진 내장 C1 항목 `gen.*`) | `gencore.clean_generated`·`is_refusal`·`is_empty_form`·`think_leak`·`_emitted_chars`·`BOILERPLATE_*` | — |
| `quotes` | 인용 찾기·맞춤·재대조(판정 칸과 LLM 도구 `verify_quote` 가 같은 함수) | `gencore.verify_quote`·`verify_quotes`·`snap_quote`·`find_norm`·`norm1` | — |
| `measures` | 칸별 호출·토큰·지연, 상태·손실 장부, 비밀 검사, 분위수 | `gencore.gen_measures`·`commit_outcomes`·`secrets_problems`·`quantiles`·`usage_of`·`pct` | — |
| `output` | 레코드 쓰기 틀: 산출 샤드·단위 장부 샤드·호출 기록 샤드·`units.json` 머리·손실 장부 보존식 | `gencore.commit_outcomes` 의 쓰기부 · 두 `cli.py` 의 같은 쓰기 줄 | `zstandard` |
| `gencli` | 생성 명령 공통 틀(`generate`·`compare`·`sheet`) — 공통 precheck·postcheck 항목 구현, 공통 파라미터 모델(`GenParamsBase`) | 두 `cli.py`(64% 같음 — 조사 P §0 ④)·`checks.py`(49~55%)·`params.py`(62~77%)·`meaning.py` 의 같은 부분 | `pydantic`(파라미터 모델만) |
| `compare` | 파일럿 비교표(짝 부트스트랩) | rephrase `compare.py`(정본) · `gencore` 의 비교 보조 | — |
| `plugins/fact` | 사실 보존 결정 검사 꾸러미(공용 `check` 플러그인 — 엔진 아님, 정본 자리만 여기) | `factcheck.py`(두 도구 바이트 같은 사본 2,702줄 ㉠) | — |
| `testing/*` | 가짜 끝점(`fake` — HTTP JSON 수준 손잡이)·장부 재생 끝점·사슬 묶기·본문 대조 | `gencore.FakeEngine`·`FakeKnobs` · qagen `fakeqa.py` · 조사 P 실험의 `chains.py`·`exp_parity_lib.py` | — |
| `devtools` | 사본 동기화·검사 명령(§E7.2) — **사본에 싣지 않는 유일한 모듈** | `toolspec.sync_copies` 의 착상 | — |

### E2.3 공개 인터페이스(시그니처 수준 — 이름은 구현자가 다듬되 뜻과 인자는 이 표를 지킴)

```python
# errors
class GenError(Exception):          # name ∈ ERRORS, message(한국어), check(precheck/postcheck 항목 id | None)
    def __init__(self, name: str, message: str, check: str | None = None): ...
class TransportFailure(Exception):  # kind ∈ {"transport", "http_4xx"}, status: int | None — 단위 상태 gen_failed{kind}
class AuthFailure(Exception): ...   # 401/403 → run 중단(endpoint_auth_failed)
@dataclass(frozen=True)
class ErrorSpec: name: str; recovery: str            # 회복 문구 정본(Nemotron 식 — 무엇을 고치면 되나)
ERRORS: Mapping[str, ErrorSpec]     # endpoint_* · thinking_not_off · params_undecided · skill_version_not_bumped ·
                                    # pack_invalid · pack_version_not_bumped · plugin_unknown · generator_license_denied · purpose_not_open

# canon
def canonical(obj: Any) -> str                 # sort_keys, separators=(",", ":"), ensure_ascii=False
def sha_hex(data: str | bytes) -> str
def nfc(s: str) -> str

# endpoint
@dataclass(frozen=True)
class EndpointInfo: name: str; url: str; key_env: str; model: str; max_len: int; max_concurrency: int; timeout_s: float
@dataclass(frozen=True)
class ModelSpec:                    # config 등록부 항목(spine each_model 이 넣음) — 파라미터 model·paired_model_specs 에서
    name: str; family: str; repo: str | None; revision: str | None; license: str
    chat_template_kwargs: Mapping[str, Any]; request_fields: Mapping[str, Any] | None; reasoning_channel: str | None
def endpoint_from_env(env: Mapping[str, str], var: str = "PMODEL_ENDPOINT") -> EndpointInfo | None
def paired_choice(model_name: str, paired_models: Mapping[str, str] | None) -> str | None
def extra_body_of(model: ModelSpec) -> dict[str, Any]
async def read_facts(ep: EndpointInfo, key: str) -> EndpointFacts      # served_model, max_model_len, server_version, models_sha256
def endpoint_findings(ep, facts, model: ModelSpec, probes: ProbeAnswers) -> list[Finding]   # precheck endpoint.* 판정

# request — 본문은 언제나 여기서만 짓는다
def build_request(*, model: ModelSpec, served_model: str, messages: Sequence[Mapping], sampling: Mapping[str, Any],
                  max_tokens: int, response_schema: SchemaRef | None = None, schema_name: str | None = None,
                  tools: Sequence[ToolDef] | None = None, tool_choice: str | Mapping | None = None) -> dict[str, Any]
                  # 장부 꼴 요청 {model, messages, tools?, tool_choice?, response_format?, sampling, extra_body} — seed 는 ledger 가 넣음
def system_user(system: str, user: str) -> list[dict[str, Any]]
def assistant_turn(raw_message: Mapping[str, Any]) -> dict[str, Any]   # 도구 인수를 canonical 로 다시 씀, 빈 글은 None
def tool_turn(tool_call_id: str, result: Any) -> dict[str, Any]       # 결과가 dict 면 canonical 문자열
def http_body(req: Mapping[str, Any]) -> dict[str, Any]               # 장부 꼴 → 보낼 본문(sampling·extra_body 펼침)
def normalize_request(req: Mapping[str, Any]) -> dict[str, Any]       # 무작위 id 지우기·키 정렬
def call_key(served_model: str, model_name: str, req: Mapping[str, Any]) -> str

# transport
@dataclass(frozen=True)
class RawResponse: status: int; json: Mapping[str, Any]; tries: int; latency_ms: tuple[int, ...]
class Transport(Protocol):
    async def send(self, body: Mapping[str, Any], *, endpoint: EndpointInfo) -> RawResponse: ...
    async def aclose(self) -> None: ...
class HttpTransport(Transport):     # httpx 는 이 클래스 안에서만 import
    def __init__(self, *, keys: Mapping[str, str], http_retries: int, backoff_s: Sequence[float] = (2, 4, 8)): ...

# ledger — 칸 실행기가 모델에 닿는 유일한 통로
@dataclass(frozen=True)
class CallCtx: tool: str; unit_id: str; unit_key: str; attempt: int; cell: str; assignment: str; base_seed: int
@dataclass(frozen=True)
class CallResult: raw: Mapping[str, Any]; record: Mapping[str, Any]; source: Literal["sent", "partial", "reuse"]; call_key: str
class CallLedger:
    def __init__(self, *, transport: Transport, endpoint: EndpointInfo, model: ModelSpec, served_model: str,
                 partial_dir: Path | None, reuse_dirs: Sequence[Path], abort_after: int): ...
    async def call(self, req: dict[str, Any], ctx: CallCtx, turn: int) -> CallResult   # 정규화→열쇠→시드→캐시→전송→기록
    counts: Mapping[str, int]       # {sent, cached_partial, cached_reuse}
    records: Sequence[Mapping[str, Any]]
ModelCall = Callable[[dict[str, Any], CallCtx, int], Awaitable[CallResult]]   # = CallLedger.call 의 꼴
def seed_for(tool: str, base_seed: int, unit_id: str, assignment: str, attempt: int, cell: str, turn: int) -> int  # §G4.2 식 그대로

# schema
@dataclass(frozen=True)
class SchemaRef: rel: str; sha256: str; obj: Mapping[str, Any]        # 파일 바이트 sha256 — 본문에는 obj 를 그대로 실음
def load_schema(pack: Pack, rel: str) -> SchemaRef
def response_format_of(s: SchemaRef, name: str) -> dict[str, Any]      # {type: json_schema, json_schema: {name, schema, strict: true}}
def final_tool_of(s: SchemaRef, name: str, description: str) -> ToolDef
def validate(value: Any, s: SchemaRef) -> list[str]                    # object·required·enum·string·integer·boolean·array·additionalProperties
                                                                       # 오류 글은 한국어, 모델에 되돌리지 않음(C1 이유 c1.form_parse 로만)

# pack
@dataclass(frozen=True)
class Skill: name: str; version: int; sha256: str; body: str
    def descriptor(self) -> dict[str, Any]     # {name, version, sha256} — 지금 unit_key.skills[] 꼴 그대로
@dataclass(frozen=True)
class Pack: root: Path; decl: Mapping[str, Any]; id: str; version: str; purpose: str
    request_digest: str; check_digest: str; files: Mapping[str, str]  # 상대 경로 → sha256
def load_pack(root: Path, *, engine_version: str) -> Pack               # 선언 꼴 검사(§E4.2) 실패 → GenError("pack_invalid")
def compose(pack: Pack, cell: str, axes: Mapping[str, str]) -> list[Skill]   # compose 규칙 + 배정 축 값
def system_prompt(skills: Sequence[Skill]) -> str                       # 정해진 이음 규칙(지금 compose_system_prompt 와 같은 바이트)
def render(pack: Pack, prompt: str, slots: Mapping[str, str]) -> str     # {자리} 채우기 — 모르는 자리·남은 자리 = 오류
def pack_findings(now: Pack, approved: Pack | None) -> list[Finding]     # skills.version_bumped·pack.version_bumped

# registry
KINDS = ("units", "span", "assign", "context", "check", "select", "verify", "filter", "breaker", "record", "llm_tool")
@dataclass(frozen=True)
class PluginInfo: kind: str; name: str; version: int; fn: Callable[..., Any]; module_file: str; source_sha256: str
    def descriptor(self) -> dict[str, Any]     # {kind, name, version, source_sha256}
class Registry:
    def register(self, kind: str, name: str, *, version: int) -> Callable[[F], F]   # 데코레이터
    def add_verifiers(self, table: Mapping[str, VerifierInfo]) -> None              # pmodel_verify 사본의 표를 받음(§E6)
    def get(self, kind: str, name: str) -> PluginInfo                               # 없으면 GenError("plugin_unknown")
    def resolve(self, pack: Pack, chosen: Mapping[str, Sequence[str]]) -> Resolved  # 묶음 선언 ∪ 설정이 고른 이름 → 실체
    def descriptors(self, kinds: Iterable[str], names: Iterable[str]) -> list[dict[str, Any]]

# flow
@dataclass(frozen=True)
class Runtime:                      # 칸 실행기가 받는 모든 것 — 전역 상태 없음
    tool: ToolContext; pack: Pack; plugins: Resolved; params: GenParamsBase
    gen_call: ModelCall; judge_call: ModelCall; solve_calls: Mapping[str, ModelCall]
    loop_runner: ToolLoopRunner
async def run_unit(rt: Runtime, unit: Unit) -> UnitOutcome          # §E3.1 의 순서 하나
async def run_units(rt: Runtime, units: Sequence[Unit], *, concurrency: int, on_done: Callable[[UnitOutcome], None]) -> list[UnitOutcome]
STATUSES = ("generated", "check_failed", "gen_failed", "skipped")   # 생성 공통 §G3 닫힌 목록 그대로

# output
class OutputWriter:
    def __init__(self, tool: ToolContext, out_dir: Path, *, output_role: str, shard_records: int): ...
    def add(self, outcome: UnitOutcome, records: Sequence[Mapping[str, Any]]) -> None
    def close(self, header: Mapping[str, Any]) -> WriteSummary          # 산출 샤드·units 샤드·calls 샤드·units.json·손실 장부(보존식 검사)

# measures
def gen_measures(prefix: str, outcomes: Sequence[UnitOutcome], records: Sequence[Mapping], *, wall: float,
                 ledger_counts: Mapping[str, int], concurrency: int) -> dict[str, Any]    # 지금 시그니처 그대로(이름 앞머리 = 도구)
def secrets_problems(out_dir: Path, key_values: Sequence[str]) -> list[str]

# gencli — 도구 cli 는 이것을 부르고 자기 몫(플러그인 등록·고유 measure·고유 검사)만 더함
@dataclass(frozen=True)
class ToolContext:                  # 도구가 주입 — 엔진이 도구·spine 모듈을 import 하지 않게
    name: str; version: str; contract_version: int; frame: ModuleType; manifest: ModuleType
    pack_dir: Path; registry: Registry; extra_measures: Callable[..., dict[str, Any]] | None
class GenParamsBase(BaseModel): ...  # 공통 칸 — model·paired_models·paired_model_specs·harness·loop 상한·http_retries·
                                     # abort_after_consecutive_failures·judge_probes·judge_max_tokens·sampling·strata·seed·engine·limit·reuse·scope·training_licenses
def main(tool: ToolContext, argv: Sequence[str]) -> int                 # generate·compare·sheet 명령 틀(spine protocol 1 은 tool.frame 이 함)
COMMON_PRECHECK: Mapping[str, Callable[..., list[Finding]]]             # 항목 id → 판정 함수(endpoint.*·network.endpoint_only·reuse.*·skills.*·pack.*…)
COMMON_POSTCHECK: Mapping[str, Callable[..., list[Finding]]]            # gen.fields·gen.single_model·calls.*·units.*·gen.no_secrets…
```

### E2.4 엔진이 갖지 않는 것

- 생성기 고유 자료(판정 점검표·이유 코드 목록·꼴별 스키마·skill) — 지금 `gencore.py` 안의 `RJ_CHECKLIST_V1·V2`·`QJ_CHECKLIST_V1`·`RJ_REASONS_V1`·`QJ_REASONS_V1` ㉠ 은 각 묶음 `checklists/`·`schemas/` 로 나간다(§E9.4).
- 도구 실행 틀(`_frame.py`)·manifest 사본·`toolspec.py` — 도구가 `ToolContext.frame`·`ToolContext.manifest` 로 **주입**한다. 엔진 정본은 이 둘을 import 할 수 없다(정본 자리에서 상대 import 대상이 없음).
- 검증기 정본(§E6) — 도구가 `Registry.add_verifiers` 로 주입한다.
- 정답 구간·오답 고르기(`qakit.py`) — 문답 계열 `span`·`check` 플러그인, 정본은 qagen 그대로(derive 사본 예정 — 생성 공통 §G1 ③ 표).

## E3. 칸(cell)

### E3.1 고정 순서 — 생성 공통 §G3 상태 기계를 칸으로 쓴 것

```
units ─(생성 전 제외)→ skipped{이유}
  → assign → context
  → generate[steps](n)  → clean → check(C1)
       └ C1 탈락 → rewrite(c1) ≤ R1 → clean → check ── 끝내 탈락 → check_failed{stage: c1}
  → select(n > 1 일 때)
  → solve(켬일 때) → verify → filter(켬일 때) ── 불일치·거름 → check_failed{stage: c2 | filter}
  → judge(C2) ── 탈락 → rewrite(c2) ≤ R2 → clean → check → (solve → verify →) judge ── 끝내 탈락 → check_failed{stage: c2}
  → record → generated
(run 끝) probe — judge 를 통과한 단위 가운데 결정적 순서로 앞 n 개를 망쳐 같은 판정 칸으로 다시 판정(산출에 안 실림)
```

- 전송 결함은 어느 칸에서든 `gen_failed{transport | http_4xx}`(재시도로 세지 않음), 401·403·연속 실패는 run 중단 — 생성 공통 §G3 그대로.
- 재시도 횟수 R1·R2 와 「단위당 생성 바퀴 상한」은 묶음 `flow.rewrite` 와 그것을 덮는 파라미터(§E4.5)가 정하고, 엔진은 그 둘을 넘지 않게 지킨다. 엔진이 아는 재시도 갈래는 「C1 탈락 → 고쳐 쓰기」와 「판정 탈락 → 고쳐 쓰기」 둘뿐이다.
- `stage: filter` 는 새 생성기(RL·평가)에만 생긴다 — `generation_units` 의 `stage` 닫힌 목록에 더하는 **타입 사전 제안**(§E11 ③). 이행하는 두 도구는 쓰지 않는다.
- 호출 기록의 칸 이름(`CallCtx.cell` — 시드 식에 들어감)은 **지금 값을 그대로**: `gen`(generate·rewrite 모두 — attempt 로 가름) · `judge` · `roundtrip`(qagen 의 solve) · `probe`. 새 이름은 `solve.<모델 이름>.<k>` 하나만 더한다(여러 모델·k 회 풀이). 이름을 바꾸면 시드가 바뀌어 지난 장부 재생이 깨진다.

### E3.2 칸 표

| 칸 | 하는 일 | 모델 호출 | 묶음이 정하는 것 | 결과 꼴 | 탈락 이유(닫힌 꼴) |
|---|---|---|---|---|---|
| `generate` | 단위·배정·맥락으로 요청을 짓고 후보 n 개(독립 시드)를 받음. `steps` 가 둘 이상이면 차례로(예: SFT 질문 → 응답), 앞 단계 결과가 뒤 단계 프롬프트 자리로 | 생성 모델 | 단계별 skill 이어 붙이기·프롬프트·출력 스키마·최종 답 도구 이름·n | `Draft{step, text|fields, raw_ref, finish_reason}` | `c1.form_parse`·`c1.length`·`c1.call_limit`(반복 칸) |
| `check` | 정리 뒤 결정 검사 묶음(엔진 내장 `gen.*` + 묶음 `checks.yaml` 이 고른 플러그인) | 없음 | 검사 이름·모드(fail / record)·매개값 | `CheckReport{passed, failed[{check, detail, span}], recorded[…]}` | `c1.<검사 이름>` |
| `rewrite` | 지난 글 + 피드백(검사 실패·판정 점검 항목)을 **새 요청**으로 — 대화 이어 붙이기 아님 | 생성 모델 | 피드백 틀(프롬프트)·R1·R2 | `Draft`(attempt + 1, `feedback_sha256`) | 위와 같음 |
| `select` | n 후보 중 하나(검사 통과 ∧ 플러그인 점수) | 없음 | `select` 플러그인 이름 | 고른 후보 번호 | 후보 전부 탈락이면 C1 탈락 |
| `solve` | 질문을 모델이 풀게 함: 모드(`with_source` 원문 보고 · `closed_book` 원문 없이) × 모델 × k | 판정 모델(교차 판정 짝) 또는 풀이 모델 목록 | 모드·k·풀이 스키마·풀이 skill | `Solution{mode, model, k, answer}` | — (판정은 verify) |
| `verify` | 풀이 답 ↔ 코드 정답 대조 — 검증기 이름@판(§E6) | 없음 | 검증기 이름 | `Verdict{match, score, detail}` | `c2.roundtrip_mismatch`(qagen 이름 그대로) · 새 생성기 `v.<검증기>` |
| `filter` | 풀이 결과 묶음 → 남길지(정답률 구간·변별) | 없음 | `filter` 플러그인 이름(경계 값은 config) | `FilterResult{keep, pass_rate, reason}` | `f.<이유>` |
| `judge` | 점검표 구조 출력 판정 → 코드가 인용을 다시 대조(생성 공통 §G6.2 ④⑤ 그대로) | 판정 모델 | 점검표·판정 스키마·판정 skill·이유 코드 목록·인용 재대조 켬 | `JudgeReport{verdict, items[], reasons[], quotes[], quotes_ok}` | `c2.<이유 코드>`·`c2.quote_missing`·`c2.no_quote`·`c2.parse`·`c2.judge_incomplete` |
| `record` | 채택 결과 → 산출 레코드(플러그인) | 없음 | `record.yaml`·`record` 플러그인 | 레코드 dict 목록 | — |
| `probe` | 판정 감도: 통과분을 `breaker` 플러그인으로 망쳐 같은 판정 칸으로 | 판정 모델 | 망침 플러그인·n | measure `<도구>.judge_probe` | — |
| `tool_loop`(선택) | 위 모델 칸(`generate`·`rewrite`·`judge`·`solve`)의 **실행 방식**: LLM 도구를 붙인 반복. 기본 끔 | 그 칸의 모델 | 칸별 도구 이름·호출 상한 파라미터 이름·반복 구현 이름 | 그 칸의 결과 꼴 | `c1.call_limit`·`c2.judge_incomplete` |

### E3.3 칸 실행기 인터페이스

```python
@dataclass(frozen=True)
class UnitCtx: unit: Unit; assignment: Mapping[str, str]; context: Mapping[str, str]; attempt: int

class Cell(Protocol):
    kind: str                                   # 위 표의 이름
    async def run(self, rt: Runtime, uc: UnitCtx, state: UnitState) -> CellResult: ...

# 모델 칸은 아래 둘 가운데 하나로만 모델에 닿는다(둘 다 ledger 를 지남):
async def single(rt: Runtime, call: ModelCall, req: dict, ctx: CallCtx) -> CallResult        # 단일 호출 — 틀을 거치지 않음
async def looped(rt: Runtime, call: ModelCall, spec: LoopSpec, ctx: CallCtx) -> LoopResult     # rt.loop_runner.run(...)
```

- 칸은 `UnitState`(그 단위의 지난 칸 결과)만 읽고 쓴다. 다른 단위·다른 단계의 상태를 바꾸지 않는다(D2-0048).
- 단일 호출이 기본이다. `looped` 는 묶음이 그 칸에 LLM 도구를 켰을 때만 쓰인다.

### E3.4 도구 반복 칸과 어댑터 자리

```python
@dataclass(frozen=True)
class LoopSpec:
    system: str; user: str
    tools: Sequence[LlmTool]                # 등록표의 llm_tool — 정의(name·description·parameters)는 묶음 tools/<이름>.json 바이트
    final: ToolDef                          # 최종 답 도구 = 묶음 스키마 파일 + 이름(지금 RephraseOut·JudgeOut 등 ㉠)
    call_limit: int                         # 파라미터(Q2-162 의 상한 값) — null 이면 precheck 거부(지금 동작)
    force_final_on_last: bool = True        # 생성 공통 §G6.1 판 2.1 — 마지막 호출은 최종 답 도구만, 글로만 답하면 한 번 강제
    build: Callable[..., dict[str, Any]]    # request.build_request 를 묶은 것 — 반복 구현은 본문을 직접 짓지 않음

@dataclass(frozen=True)
class LoopResult: answer: Mapping[str, Any] | None; status: Literal["ok", "parse", "call_limit", "no_structured"]
                  turns: int; tool_uses: Mapping[str, int]

class ToolLoopRunner(Protocol):
    name: str                               # "own" | (나중) "pydantic_ai"
    version: str                            # unit_key.harness.version 에 듦
    async def run(self, spec: LoopSpec, call: ModelCall, ctx: CallCtx) -> LoopResult: ...
```

- 구현 `own`(기본): 모델 호출 → 도구 실행 → … → 최종 답 도구. 실험의 `run_tools_loop`(조사 P §2.5)를 옮기되 본문은 `spec.build` 로, 도구 결과는 `request.tool_turn` 으로. 도구 인수 검사(스키마 검사기)와 같은 차례 도구 여럿의 실행 순서(나온 순서)를 정한다.
- 반복 구현은 파라미터 `loop_runner`(닫힌 목록, 기본 `own`)로 고르며 이름·판이 `unit_key.harness` 에 든다(§E7.3). 설치되지 않은 구현을 고른 run 은 시작 전 거부.
- 틀이 들어오는 자리는 `cells/tool_loop_<이름>.py` 한 파일뿐이고, 그 파일만 생성 환경 잠금에 그 틀을 요구한다.

### E3.5 다른 틀(예: Pydantic AI)을 꽂는 조건과 동등성 확인

꽂는 **조건**(모두 만족해야 계약 판에 올림):
1. 도구 반복이 품질에 기여함이 **재어진** 생성기가 있다(조사 F §0 ②·⑤ — 지금 생성기 다섯에는 없음). D2-0470 ① 「도구 반복 생성기가 생기면 그 자리에서 다시 비교」.
2. **어댑터 꼴만**: 틀의 「사용자 정의 모델」 자리에 우리 `ModelCall` 을 넣는다. 틀 내장 OpenAI 모델·전송·재시도는 쓰지 않는다(조사 P §2.4 — 본문 0% 같음, 동작이 조용히 바뀜).
3. 틀의 출력 검증 재시도는 끈다(대화 이어 붙이기 재시도는 우리 attempt 규약과 뜻이 다름 — 조사 P §1.3). 쓰려면 attempt 규약을 바꾸는 사람 결정이 먼저.
4. 모델에게 가는 글(검증 오류·출력 지시)이 모두 우리 한국어 글이다 — 틀이 덧붙이는 영어 지시·영어 오류를 어댑터가 막음.
5. 스키마를 틀이 다시 짓지 않는다(깊은 복사로 넘김 — 조사 P §2.5 ②).
6. 잠금 파일·2주 규칙, 틀 판을 올릴 때마다 아래 동등성 확인을 다시 함.

**동등성 확인**(원격 호출 0):
- 자료: 같은 묶음 판·같은 검사기 판으로 만든 지난 파일럿 단위 장부의 호출 기록.
- 도구: `pmodel_gen.testing.chains` — `build_chains(records, cell)`(단위·attempt·칸으로 사슬 묶기) · 응답 신탁(그 차례의 기록된 원응답을 돌려줌) · 도구 신탁(다음 차례 요청의 도구 메시지에서 기록된 도구 결과를 돌려줌) · `compare_chain(runner, chain) → ChainDiff{first_turn, field, ours, recorded}`.
- 통과 기준: 모든 사슬에서 **새 구현이 낸 요청의 `call_key` = 기록의 `call_key`**, 사슬 차례 수 같음, 결과 상태 같음 — `own` 과 새 구현 둘 다 100%. 실패하면 `ChainDiff` 의 첫 차이 차례를 고친다.
- 그 뒤에야 도구 반복 칸에서만 새 구현과 `own` 을 짝 비교(같은 조각, 유효 채택률·감사 결함률·토큰)한다.

## E4. 생성기 묶음(generator pack)

### E4.1 폴더

자리는 그 생성기 도구 폴더의 `pack/`(도구 하나 = 묶음 하나). 도구 `tool.toml [source].include` 에 `tools/<도구>/pack` 을 넣어 묶음을 고치면 실행 열쇠가 바뀌게 한다(지금 `tools/<도구>/skills` 를 넣는 것과 같은 이유 — 생성 공통 §G6.5).

```
tools/<도구>/pack/
  pack.yaml                    # 묶음 선언(§E4.2)
  skills/<skill 이름>/SKILL.md # Agent Skills 꼴 — YAML 머리 name·description·metadata.version(정수), 본문 = 지시
  prompts/<칸>.user.txt        # 사용자 메시지 틀({자리} 채움) · 필요하면 <칸>.system.txt
  schemas/<이름>.schema.json   # 출력 스키마 정본(D2-0470 ⑤) — 요청 본문에 그대로 실림
  tools/<도구 이름>.json        # LLM 도구 정의 {name, description, parameters} — 함수는 코드 플러그인(llm_tool)
  forms.yaml                   # 꼴 목록(문답 계열) — 꼴 → 스키마·skill 축 값·점검표·레코드 매핑
  checklists/<이름>.yaml        # 판정 점검표 — 항목 id·질문(쉬운 한국어)·해당 꼴·어기면 fail 여부 · 이유 코드 닫힌 목록
  checks.yaml                  # 결정 검사 선택 — 이름·모드(fail | record)·매개값·꼴별 켬·옛 이름 별칭
  record.yaml                  # 레코드 꼴 — kind + 칸 매핑
```

- skill 폴더 이름은 **지금 이름 그대로**(`rp-base`·`rp-src-law`·`qj-form-mcq4` …) 둔다. 이름을 바꾸면 `name` 이 든 열쇠가 바뀌므로, 자리만 옮기고 판·sha256 을 잇는다(조사 P §3.3 지도). 이어 붙이기는 이름 틀(`rp-src-{stratum}`)로 적는다.
- 데이터 묶음에 코드는 없다. 조건 분기가 필요하면 플러그인 코드로 간다(§E1 ④).

### E4.2 `pack.yaml` 선언 꼴 `pack-1`

```yaml
schema: pack-1                    # 선언 꼴 판 — 엔진이 아는 판만 읽음(모르면 pack_invalid)
id: cpt-rephrase                  # 묶음 id — 도구 안에서 하나, 레코드·장부에 실림
version: "2.13"                   # 사람이 읽는 묶음 판. 요청 쪽 파일이 바뀌면 올림(§E4.4)
purpose: cpt                      # cpt | sft | rl | bench — 엔진의 닫힌 목록
output: {type: synthetic_text_jsonl, role: pieces}       # types.toml 타입 · tool.toml produces 역할과 같아야 함(precheck pack.output_matches)
engine: {min: gc-3}               # 이 묶음을 읽는 데 필요한 최소 엔진 판
plugins:                          # (가) 코드 플러그인 이름 — kind → 이름 목록. 등록표에 없으면 시작 전 거부(plugin_unknown)
  units: [rp.units]
  assign: [rp.assign]
  context: [rp.preserve_list, rp.neighbors, rp.law_names]
  select: [rp.most_diverse]
  breaker: [rp.break_fact]
  record: [rp.cpt_piece]
  llm_tool: [read_neighbor, check_draft, law_full_name, read_source, verify_quote]   # 등록만 — 켜는 곳은 loop
compose:                          # skill 이어 붙이기 — {축} = assign 플러그인이 낸 값, 끝의 ? = 그 skill 이 없으면 건너뜀
  gen:   [rp-base, "rp-src-{stratum}", "rp-style-{style}"]
  judge: [rj-base, "rj-src-{stratum}?", "rj-law-verbatim?"]
prompts:                          # 칸 → {id(사람이 읽는 판 이름 — 지금 rp-6·rj-8), user, system?}
  gen:   {id: rp-6, user: prompts/gen.user.txt}
  judge: {id: rj-8, user: prompts/judge.user.txt}
flow:                             # 칸 켬/끔·횟수 — 순서는 엔진이 고정(§E3.1). 없는 칸 = 끔
  generate:
    steps: [{name: text, schema: schemas/rephrase.schema.json, final_tool: RephraseOut}]
    n: 1
  check:   {bundle: checks.yaml}
  rewrite: {after_c1: 1, after_c2: 0}
  select:  {plugin: rp.most_diverse}
  judge:   {checklist: checklists/judge.yaml, schema: schemas/judge.schema.json, final_tool: JudgeOut,
            quote_recheck: true, model: judge}            # judge = 교차 판정 짝이 있으면 짝 모델, 없으면 생성 모델(D2-0453)
  probe:   {breaker: rp.break_fact, n: 0}
loop:                             # (나) LLM 도구 반복 — 칸 → 설정. 이 열쇠가 없으면 그 칸은 단일 호출(엔진 기본 = 끔)
  gen:   {tools: [read_neighbor, check_draft, law_full_name], call_limit: agent_max_model_calls}
  judge: {tools: [read_source, read_neighbor, verify_quote], call_limit: judge_max_model_calls}
overrides:                        # 파라미터가 덮을 수 있는 묶음 값(이 표 밖은 못 덮음) — 파라미터 이름 → 묶음 경로
  n_candidates: flow.generate.n
  c2_retry: flow.rewrite.after_c2          # bool → 0|1
  judge_probes: flow.probe.n
  harness: loop.gen                        # "single_call" 이면 loop.gen 을 끔(지금 harness 파라미터의 뜻)
forms: forms.yaml                 # 선택(문답 계열)
record: record.yaml
```

선언 검사(`load_pack` — 실패는 `pack_invalid`, precheck 항목 `pack.valid`):

| 검사 | 내용 |
|---|---|
| 꼴 | `schema` 를 엔진이 앎 · 필수 키(`schema`·`id`·`version`·`purpose`·`output`·`engine`·`plugins`·`compose`·`prompts`·`flow`·`record`) · 모르는 최상위 키 거부 |
| 파일 | 선언이 가리키는 모든 파일이 묶음 안에 있음, 묶음 밖 경로(`..`·절대 경로) 거부, 묶음 안에 선언이 안 가리키는 파일이 있으면 거부(지문에 몰래 드는 파일 없게) |
| skill | 머리 `name` = 폴더 이름, `metadata.version` 정수, `compose` 틀이 나올 수 있는 모든 축 값에서 필수 skill 이 있음(축 값 목록은 `assign` 플러그인이 냄) |
| 스키마 | JSON 으로 읽힘, 엔진 검사기가 아는 키워드만, 최상위 `type: object`·`additionalProperties: false` |
| 칸 | `flow` 칸 이름 ∈ §E3.2, `loop` 의 칸 ∈ 모델 칸, `loop.*.tools` ⊆ `plugins.llm_tool`, `call_limit` 이 가리키는 파라미터가 있음 |
| 덮기 | `overrides` 의 경로가 있고 값 꼴이 맞음, 파라미터가 `GenParamsBase` 또는 도구 파라미터에 있음 |

### E4.3 나머지 묶음 파일의 꼴

- **`forms.yaml`**(문답 계열): `forms: [{id: mcq4, schema: schemas/mcq4.schema.json, final_tool: QuestionOut, axes: {form: mcq4}, checklist_items: [...], record_map: {...}}]`. 꼴 id 는 지금 qagen 꼴 이름(`span_question`·`truefalse`·`mcq4`·`value_question`·`list_question`·`reverse_question`·`application`) 그대로.
- **`checklists/<이름>.yaml`**: `{id, version, reasons: [이유 코드…], items: [{id, ask, forms?: [...], fail_if_false: true}]}` — 지금 `RJ_CHECKLIST_V2`·`QJ_CHECKLIST_V1`·`RJ_REASONS_V1`·`QJ_REASONS_V1` 의 글을 바이트 그대로 옮긴다(판정 사용자 메시지가 같아야 재생이 됨).
- **`checks.yaml`**: `{checks: [{name: fact.numbers, mode: fail, args: {...}, forms?: [...]}], aliases: {numbers: fact.numbers, proviso: rp.conditions, …}, config_key: fact_checks}`. 설정(`rephrase.fact_checks` 등)은 **이름만** 고르고 엔진이 `aliases` 로 등록 이름을 찾는다 — D2-0469 ⑤ 에서 합친 옛 이름(proviso·truncation·joined_words·qualifiers 등)도 별칭으로 받음. 엔진 내장 C1 항목(`gen.refusal`·`gen.empty_form`·`gen.think_leak`·`gen.length`·`gen.form_parse`)은 언제나 켜짐이라 적지 않는다.
- **`record.yaml`**: `{kind: cpt_text | cpt_qa | sft_chat | rl_task | bench_item, plugin: <record 플러그인 이름>, fields: {...}}` — 레코드 꼴의 정본은 types.toml 이고, 이 파일은 그 타입을 어느 플러그인이 짓는지와 칸 매핑만 적는다(타입 꼴을 복제하지 않음).
- **`tools/<이름>.json`**: `{name, description, parameters}`. 이행 때는 지난 장부의 요청에 실린 정의를 그대로 뽑아 만든다(손으로 다시 쓰지 않음 — §E9.5).
- **`schemas/<이름>.schema.json`**: 같은 이유로 이행 때 지난 장부의 요청(`tools[].function.parameters`·`response_format.json_schema.schema`)에서 뽑는다.

### E4.4 판 번호와 지문 — 무엇이 어느 열쇠에 드나

묶음 파일을 둘로 가른다(생성 공통 §G4.1 「검사기 코드·기준은 열쇠에 넣지 않음」을 지키려고):

| 갈래 | 파일 | 지문 | 들어가는 곳 |
|---|---|---|---|
| **요청 쪽** — 모델에 가는 바이트를 바꾸는 것 | `pack.yaml` 의 `schema`·`id`·`purpose`·`compose`·`prompts`·`flow`·`loop`·`overrides` · `skills/` · `prompts/` · `schemas/` · `tools/` · `forms.yaml` · `checklists/` | `request_digest = sha256(canonical({decl: <위 키들>, files: [[상대 경로, sha256], …](경로 순)}))` | `unit_key.pack.request_digest` · 레코드 `gen.pack` · `units.json` 머리 |
| **검사·기록 쪽** | `pack.yaml` 의 `plugins`·`output`·`engine`·`record` · `checks.yaml` · `record.yaml` | `check_digest`(같은 식) | `checker_version`(§E7.3) · `units.json` 머리 |
| 묶음 전체 | `pack/` 폴더 | 도구 소스 지문 | 실행 열쇠(spine run_key — `[source].include`) · 도구 derivation_key `source_digest`(§E7.3) |

- **`version`(사람이 읽는 판)**: 요청 쪽 지문이 직전 승인 산출의 같은 묶음과 다른데 `version` 이 같으면 precheck `pack.version_bumped` 가 거부한다(지금 `skills.version_bumped` 와 같은 규칙을 묶음 단위로 — skill 단위 규칙도 그대로 둠). 검사 쪽만 바뀐 것은 판을 올리지 않아도 된다(검사기 판은 `checker_version` 이 가름).
- 판 이름 꼴: 지금 도구 판 이름(다르게쓰기 `2.13`, 문답 `3.4`)을 묶음 판으로 잇는다. 도구 계약 판(`contract_version`)과는 다른 축이다.
- 지문 계산은 엔진 `pack.load_pack` 한 곳에서만 한다(도구가 따로 셈하지 않음).

### E4.5 설정·파라미터·묶음 값의 관계

| 값의 종류 | 자리 | 예 |
|---|---|---|
| 사람이 정하는 값(기준·상한·비율·모델 목록) | config → spine → 도구 파라미터(`params.py` 가 `tool.toml [parameters]` 를 생성) | 생성 모델·교차 판정 짝·호출 상한·후보 수·켤 검사 이름·다양성 하한 |
| 생성기 계약 상수 | 묶음 파일 | skill·점검표·스키마·칸 기본 횟수 |
| 기계 값 | `pmodel.toml` | 끝점 주소·동시성·시간 초과·인증 변수 이름 |

- 파라미터가 묶음 값을 덮는 길은 `pack.yaml overrides` 표 하나뿐이다. 덮은 값은 요청을 바꾸므로 `unit_key` 에 든다(지금 `n_candidates`·`c2_retry` 를 「기본값이면 옛 열쇠 그대로, 값을 주면 열쇠에」 넣는 규칙을 일반화 — §E7.3).
- 같은 값을 config 와 묶음 두 곳에 두지 않는다. 묶음 파일에 config 키와 같은 이름이 나오면 시험(`test_pack_no_config_keys`)이 막는다.

### E4.6 새 생성기를 만들 때 하는 일(파일 목록)

엔진 코드를 고치지 않는 것이 목표다(이행 단계 4 의 수용 기준 — §E9.2).

| # | 파일 | 할 일 |
|---|---|---|
| 1 | `docs/tools/<도구>.md` | 도구 계약(입출력 타입·precheck·검사·measure·오류) — 이 문서와 생성 공통을 가리키고 묶음 선언을 「계약」 절에 둠 |
| 2 | `packages/pmodel-core/src/pmodel_core/spec/types.toml` | 산출 타입이 없으면 제안 → 계약 회차가 넣음(§E8 카드마다 적음) |
| 3 | `tools/<도구>/pyproject.toml` · `README.md` | 작업 공간 구성원 · 운영자 안내 |
| 4 | `tools/<도구>/src/pmodel_<도구>/__init__.py` | `TOOL`·`TOOL_VERSION`·`CONTRACT_VERSION` |
| 5 | `…/_vendor/pmodel_gen/` · `_vendor/pmodel_verify/`(검증기를 쓰면) · `_vendor/manifest.py`·`keyindex.py` | **동기화 명령으로만** 만듦(§E7.2) |
| 6 | `…/_frame.py` · `toolspec.py` | 지금 다섯 도구와 같은 바이트 사본(§E1 범위 밖 — 그 규칙 그대로) |
| 7 | `…/params.py` | `GenParamsBase` 를 이어 생성기 고유 파라미터만 더함 |
| 8 | `…/plugins.py` | 새 결정 규칙만 `@registry.register(kind, name, version=)` 로 — 공용 플러그인(`fact.*`·검증기)은 이름으로 고르기만 |
| 9 | `…/cli.py` | `ToolContext` 를 짓고 `gencli.main` 을 부름(플러그인 등록·고유 measure·고유 검사 연결만) |
| 10 | `…/errors.py`·`meaning.py` | `toolspec --sync-copies` 사본(지금 규칙 그대로) |
| 11 | `tools/<도구>/pack/` | §E4.1 의 파일 전부 |
| 12 | `tools/<도구>/tool.toml` | 지금 두 생성 도구와 같은 꼴(`image`·`[source].include = [src, pack]`·`[commands.generate] network = true`·`[engines.openai_http]`·`[engines.fake]`) |
| 13 | `tools/<도구>/tests/` | 순수 플러그인 시험 + 가짜 끝점 종단 시험 하나 + 묶음 선언 검사 |
| 14 | 레시피·config·gates(배선 회차) | 단계·`compute.network_stages`·config 실키 — 이 설계 범위 밖, 배선 회차 |

## E5. 「도구」 두 갈래와 등록

### E5.1 (가) 코드 플러그인 — 종류별 프로토콜

```python
# units — 입력 산출을 단위로. 생성 전 제외는 skip_reason 으로(생성 공통 §G3 의 skipped 이유 닫힌 목록)
def units(inputs: InputView, p: GenParamsBase, ctx: PluginCtx) -> Iterable[Unit]
@dataclass(frozen=True)
class Unit: id: str; sha256: str; text: str; stratum: str; meta: Mapping[str, Any]; skip_reason: str | None = None

# span — 코드가 고정하는 값(정답 구간·오답·거짓 값·근거 구간). 결과는 Unit 아래 자리(slot)로
def span(unit: Unit, ctx: PluginCtx) -> list[Slot]

# assign — 배정 축 값(문체·독자·꼴·층). 순서는 sha256("assign:…") 규칙(지금 그대로) — compose·forms 의 {축} 을 채움
def assign(target: Unit | Slot, seed: int, p: GenParamsBase) -> Mapping[str, str]

# context — 사용자 메시지 틀의 자리 값(보존 목록·앞뒤 조각·법령 정식 이름 등)
def context(target: Unit | Slot, assignment: Mapping[str, str], ctx: PluginCtx) -> Mapping[str, str]

# check — 이름 하나 = 검사 하나. mode 는 checks.yaml 이 정함(record 면 탈락시키지 않고 기록)
def check(draft: Draft, target: Unit | Slot, assignment: Mapping[str, str], args: Mapping[str, Any]) -> CheckOne
@dataclass(frozen=True)
class CheckOne: check: str; passed: bool | None; detail: Mapping[str, Any]; span: tuple[int, int] | None = None   # None = 재지 못함(skip)

# select — n 후보에서 하나
def select(cands: Sequence[Candidate], ctx: PluginCtx) -> int | None

# verify — §E6 의 검증기를 등록표가 감싼 것
def verify(answer: str, expected: Expected, args: Mapping[str, Any]) -> VerifyResult    # {match, score, detail}

# filter — 풀이 결과 묶음으로 남길지
def filter(results: Sequence[VerifyResult], args: Mapping[str, Any]) -> FilterResult    # {keep, pass_rate, reason}

# breaker — 판정 감도용 망침(결정적 — rng 대신 열쇠 문자열)
def breaker(cand: Candidate, target: Unit | Slot, key: str) -> Candidate | None

# record — 채택 결과 → 산출 레코드
def record(outcome: UnitOutcome, ctx: PluginCtx) -> list[Mapping[str, Any]]

# llm_tool — (나) 모델이 부르는 함수. 정의 바이트는 묶음 tools/<name>.json
@dataclass(frozen=True)
class LlmTool: name: str; fn: Callable[[Mapping[str, Any], UnitCtx], Mapping[str, Any] | str]; max_uses: int | None
```

- 플러그인은 **결정적**이어야 한다(같은 입력 → 같은 출력, 시각·난수·파일·네트워크 없음). `PluginCtx` 는 이 단위가 볼 수 있는 읽기 전용 자료(같은 문서 조각 색인·법령 이름 표 등)만 준다.
- 플러그인 기술자 `{kind, name, version, source_sha256}` 의 `source_sha256` = 그 함수를 정의한 모듈 파일 바이트의 sha256(모듈 단위 — 넉넉하게 보수적).

### E5.2 등록 방식 — 명시 import + 이름 등록표

- 도구 코드가 자기 플러그인 모듈과 공용 플러그인 모듈을 **보통 import** 하고, 모듈 안 `@registry.register(...)` 가 이름을 올린다(조사 P §3.4 방식 ①). 묶음·설정은 **이름만** 적는다 — 문자열로 모듈을 불러오는 길(entry point·`모듈:함수`)은 두지 않는다(설치 상태나 설정이 실행 코드를 정하지 않게).
- 이름 꼴 `<앞머리>.<이름>`: 엔진 내장 `gen.*` · 공용 사실 검사 `fact.*` · 다르게쓰기 `rp.*` · 문답 계열 `qa.*` · 새 생성기는 자기 앞머리. LLM 도구는 앞머리 없이 모델이 보는 이름 그대로(지금 이름 — `read_neighbor` 등).
- 같은 이름 두 번 등록 = 시작 전 오류. 모르는 이름 = `plugin_unknown`(precheck `plugins.registered`) — 지금 `params.implemented` 처럼 run 시작 전에 막는다.
- 판(`version`)은 플러그인 동작을 바꿀 때 올리는 정수. 다만 열쇠·검사기 판은 `source_sha256` 도 함께 쓰므로 판을 잊어도 지문은 바뀐다(판은 사람이 읽는 이름).

### E5.3 (나) LLM 도구 — 기본 끔, 켜는 조건

- 엔진 기본: 모든 모델 칸이 단일 호출. 칸에 도구를 붙이는 길은 `pack.yaml loop.<칸>` 하나.
- **켜는 조건**(계약 판에 근거를 적어야 함):
  1. 도구가 결정적·읽기 전용·단위 범위(같은 인수 두 번 → 같은 결과, 파일·네트워크 접근 없음 — 시험 `test_llm_tools_pure` 가 정적 검사 + 두 번 부르기로 확인).
  2. 그 칸의 호출 상한 파라미터가 null 이 아님(null 이면 precheck 거부 — 지금 Q2-162 동작).
  3. **같은 일을 코드 칸(결정 검사 → 고쳐 쓰기, 맥락 미리 넣기, 인용 재대조)이 할 수 없음**을 보이거나, 짝 비교(같은 조각, 도구 켬/끔 — 유효 채택률·감사 결함률·채택 1건당 토큰)에서 켬이 낫다는 근거. 조사 F §0 ②③ 의 실측(자기 점검 뒤 다시 점검 없이 답함·판정 도구 대부분이 코드가 다시 하는 인용 확인)이 기본 끔의 근거.
- 이행하는 두 묶음은 **지금 동작 그대로 켬**으로 옮긴다(재생 동등성 — §E9). 끄는 것은 D2-0470 순서의 「판정 방식 비교」 단계에서 정한다(열린 질문 Q-E1).

## E6. 검증기 정본 — 생성 검사·RL 보상·평가 채점이 함께 씀

- **정본 자리**: `packages/pmodel-verify/`(D2-0470 ④). 표준 라이브러리만, 생성 엔진과 따로 판을 둔다(`VERIFY_VERSION`). 생성 엔진 안에 두면 rl·eval 이 생성 엔진을 사본으로 끌어와야 하고, eval 안에 두면 eval 판이 생성 열쇠를 흔들기 때문이다(조사 P §3.6).
- **이름·판 등록표**: 검증기마다 `<이름>-<판>`(정수 판, 동작을 바꾸면 새 이름) — `VerifierInfo{name, version, fn, source_sha256}`, `fn(answer: str, expected: Expected, args) -> VerifyResult{match: bool, score: float, detail}`.
  - 첫 등록: `qa-roundtrip-1` = 지금 qagen 의 왕복 일치 규칙(`qakit.roundtrip_match` ㉠ — 정규화 뒤 같음, 구절 꼴 포함 관계 허용, 객관식 보기 문자) **바이트 동작 그대로** 옮김. qakit 은 그 뒤 사본을 부르는 얇은 함수만 둔다(같은 규칙 정본 두 곳 금지).
  - 이어서(새 생성기 계약 때): `exact-1`·`norm-ko-1`(한국어 정규화 — 숫자 표기 `numnorm-1` 규칙을 이 패키지가 정본으로 가짐)·`mcq-1`·`set-f1-1`·`number-1`.
- **실리는 곳**: 생성 도구는 `_vendor/pmodel_verify/`(기계 사본 — §E7)로, 도구 cli 가 `Registry.add_verifiers(pmodel_verify.REGISTRY)` 로 주입. rl 의 보상 서버·eval 의 생성형 채점(앞으로)도 같은 사본 규칙.
- **레코드에 남는 것**: `verifier_ref = "<이름>-<판>"` + `verifier_sha256`(그 검증기 소스 sha256). RL 과제 레코드는 설계의 `meta.reward{verifier_ref, answer}`(architecture.md §6.9.1 L 행 ㉡)에 이 값을 쓴다.
- **rl·eval 계약과의 관계**(확인이 필요한 곳은 열린 질문):
  - config `rl.rlvr_rewards` 의 이름(`set_f1`·`exact_match` ㉡)과 등록 이름의 대응 → Q-E4.
  - 타입 `verifier`(「Gym 호환 resource server — rl 보상 = eval 채점」, 정의 묶음 P, 생산자 계획 derive ㉡)와 이 패키지의 관계 → Q-E3.
  - eval 은 지금 로그 확률 채점만 있어 당장 쓰는 곳이 없다 — 생성형 채점을 열 때 이 패키지를 쓴다는 것만 eval 계약 다음 판 안건으로 넘긴다.
  - 검증기 판이 바뀌면: 생성 도구는 사본을 동기화한 도구만 `checker_version` 이 바뀜(생성 다시 안 함 — 검사만 다시). rl 은 보상이 바뀌므로 rl 계약이 정할 일.

## E7. 재현성 규약

### E7.1 정본 + 도구 안 기계 사본 + 동일성 시험(D2-0470 ② · 조사 P [2] (나))

- 사본 자리: `tools/<도구>/src/pmodel_<도구>/_vendor/pmodel_gen/`(정본 `src/pmodel_gen/` 의 모든 `.py`, `devtools.py` 하나만 뺌) · `_vendor/pmodel_verify/`(쓰는 도구만).
- 사본 꼴: 지금 `_vendor/manifest.py` 와 같은 **머리 두 줄 + 원본 바이트**(`# vendored from: packages/pmodel-gen/src/pmodel_gen/<상대 경로>` · `# sha256: <원본 sha256>`). 그리고 사본 폴더에 `VENDORED.json = {origin, version, files: {상대 경로: 원본 sha256}, tree_digest}` 한 개(동기화 명령이 씀 — 빠진 파일·남는 파일을 잡으려고).
- **동일성 시험**(`packages/pmodel-testing` — 지금 `pmodel_testing.vendor` 를 패키지 사본까지 넓힘):
  1. 무결성(실패): 사본 파일마다 몸 sha256 = 머리 sha256, 파일 집합 = `VENDORED.json.files`, 사본 안에 손댄 파일·더한 파일 없음.
  2. **같은 판 = 같은 바이트**(실패): 사본의 `version` 이 정본 `GENCORE_VERSION` 과 같으면 사본 파일 집합·바이트가 정본과 같아야 함. 그래서 정본을 고치고 판을 안 올리면 같은 판을 가진 도구 사본 모두에서 시험이 깨져, **정본 수정 = 판 올림**이 강제된다.
  3. 뒤처짐(보고만): 사본 판이 정본보다 낮은 도구 목록을 `devtools vendor status` 와 시험 로그에 보임 — 실패가 아니다. 도구가 엔진 새 판을 언제 받을지는 그 도구 회차가 정한다(§E1 ⑧).
  4. 정적 검사(실패): 정본 안 절대 import `pmodel_gen`·`pmodel_core`·`pmodel_<도구>` 없음, `httpx` 는 `transport`·`endpoint.read_facts` 안에서만.
  5. 생성 도구(폴더에 `pack/` 이 있는 도구)는 `_vendor/pmodel_gen/` 이 있어야 함.

### E7.2 동기화 명령

```
uv run python -m pmodel_gen.devtools vendor sync  --tool <도구> [--verify]   # 정본을 그 도구 _vendor 로 복사(머리 두 줄 + VENDORED.json)
uv run python -m pmodel_gen.devtools vendor check [--tool <도구>]             # §E7.1 1·2·4 — 시험과 같은 함수
uv run python -m pmodel_gen.devtools vendor status                            # 도구별 사본 판·정본과의 차이 파일 수
```

- `pmodel_verify` 도 같은 명령(`--package verify`)으로.
- 개발 명령이지 도구 명령이 아니다 — 도구 `tool.toml` 의 `dev_commands` 에 넣지 않는다(도구가 자기 소스를 바꾸는 길을 두지 않음). `toolspec --write`·`--sync-copies` 는 지금처럼 도구 명령으로 남는다.
- 동기화한 커밋은 그 도구의 소스 지문을 바꾸므로 **그 도구만** 새 실행 열쇠가 된다. 승인 대기·실행 중인 run 이 있을 때 동기화하지 않는다(계약 판 올림과 같은 규칙).

### E7.3 열쇠·지문이 무엇을 담나

| 열쇠·지문 | 식 | 엔진·묶음·플러그인이 들어가는 길 |
|---|---|---|
| `call_key` | `sha256(canonical({served_model, model_name, request_body_normalized}))` — **바꾸지 않음** | 엔진이 지은 본문 바이트로만. 엔진·묶음·플러그인 판은 직접 안 듦(본문이 같으면 같은 호출 — 지난 장부 재사용이 이 덕분) |
| `unit_key` | 이행 단계 1: 지금 식(생성 공통 §G4.1 + 조건부 칸) 그대로, `harness.version` 값만 바뀜(§E9.5). 단계 2 부터 아래 판 2 식 | 판 2 식: `{tool, pack: {id, version, request_digest}, plugins: [요청 쪽 플러그인 기술자 — units·span·assign·context·llm_tool], harness: {kind, runner, version}, model: {name, repo, revision, served_model}, judge_model?, sampling, base_seed, input: {unit_id, chunk_sha256}, assignment, attempt, feedback_sha256?, overrides: {덮은 파라미터: 값}}` — `skills[]`·`tools[]`·`prompt` 는 `request_digest` 에 흡수 |
| `checker_version` | `"ck-" + sha256(canonical({gencore: GENCORE_VERSION, pack_check: check_digest, plugins: [검사 쪽 플러그인 기술자 — check·select·verify·filter·breaker·record], verifiers: [이름-판 · sha256]}))[:16]` | `units.json` 머리·레코드 `gen.checks` 판·`compare.same_setup` 대조. 생성 열쇠에는 안 듦(검사만 바꾼 재실행은 생성을 다시 하지 않음 — §G4.1) |
| 도구 derivation_key | 지금 `_frame.derivation_key`(manifest 규칙) 그대로, 인자만: `source_digest = tree_digest([src, pack])`(지금은 `src` 만 ㉠ — 묶음이 `src` 밖으로 나오므로 더함), `engine_versions` 에 `{gencore: <판>, gencore_tree: <사본 tree_digest>, pack: "<id>@<판>", verify: <판>?}` 를 더하고 `deepagents`·`langchain*` 를 뺌 | 엔진 사본·묶음은 `src`·`pack` 안이므로 소스 지문이 이미 덮음. `engine_versions` 는 사람이 읽는 기록 |
| spine 실행 열쇠(run_key) | spine 이 `[source].include` 로 셈 — `["tools/<도구>/src", "tools/<도구>/pack"]` | 사본 동기화·묶음 수정이 그 도구만 낡게 함 |

- 레코드·단위 장부에 남는 정체(판 2 — 타입 사전 제안 §E11 ①): `gen.pack{id, version, request_digest}`·`gen.harness{kind, runner, version}`·`gen.gencore{version, tree}` — 지금 `gen.harness`·`gen.skills`·`gen.tools`·`gen.prompt` 는 판 2 에서도 그대로 남겨 옛 산출과 나란히 읽히게 함.

### E7.4 엔진 판 올림

- 정본 `src/pmodel_gen/` 의 어느 파일이든 바꾸면 `GENCORE_VERSION` 을 올린다(§E7.1 ② 가 강제). 꼴 `gc-<정수>`.
- 판 올림만으로 어떤 도구의 열쇠도 바뀌지 않는다 — 동기화한 도구만.
- `pack-1` 선언 꼴을 바꾸면 `pack-2` 를 새로 두고 엔진이 둘 다 읽게 한 뒤 묶음을 옮긴다(옛 묶음을 깨지 않음).

## E8. 생성기 다섯 — 카드

각 카드의 칸 횟수·모델·검사 이름의 **값**은 config 와 도구 계약이 정본이다. 카드는 구조만 적는다.

### ① CPT 다르게쓰기 — 도구 `rephrase`, 묶음 `cpt-rephrase`(이행)

| 항목 | 내용 |
|---|---|
| 용도·산출 | `cpt` · `synthetic_text_jsonl`(조각 산출) + `generation_units`(단위 장부) — 타입 그대로 |
| skill | 생성 `rp-base` + `rp-src-<층>` + `rp-style-<문체>`(법령·행정규칙은 `rp-law-quoted-explain`) · 판정 `rj-base` + `rj-src-<층>` + `rj-law-verbatim` |
| 칸 | generate(n = `n_candidates`) → check → rewrite(c1 ≤1) → select → judge(교차 판정 짝, 점검표, 인용 재대조) → rewrite(c2 ≤1, `c2_retry`) → record · probe |
| 코드 플러그인 | `units`(조각 × 변종, 생성 전 제외) · `assign`(문체·독자, 층별 허용 문체) · `context`(보존 목록·법령 정식 이름) · `check`(`fact.*` + `rp.*` — 이름은 config `rephrase.fact_checks`, 다양성은 기록만 — D2-0469 ①) · `select`(C1 통과 ∧ 가장 다양) · `breaker`(숫자·경계·양태·부정·단서) · `record`(CPT 글 조각) |
| 검증기 | 없음 |
| LLM 도구 | 이행 때 생성 칸 `read_neighbor`·`check_draft`·`law_full_name`, 판정 칸 `read_source`·`read_neighbor`·`verify_quote` 켬(지금 동작) — 끔은 Q-E1 |
| 레코드 꼴 | `cpt_text` |

### ② CPT 문답 — 도구 `qagen`, 묶음 `cpt-qa`(이행)

| 항목 | 내용 |
|---|---|
| 용도·산출 | `cpt` · `synthetic_jsonl`(is_a `training_jsonl`) + `generation_units` |
| skill | 생성 `qg-base` + `qg-src-<층>` + `qg-form-<꼴>` · 왕복 풀이(프롬프트 `qx`) · 판정 `qj-base` + `qj-src-<층>` + `qj-form-<꼴>` |
| 칸 | (units → span) → generate → check → rewrite(c1 ≤1) → solve(`with_source`, 판정 모델, k = 1 — 호출 칸 이름 `roundtrip`) → verify → judge → record · probe |
| 코드 플러그인 | `units`(조각 → 문항 자리, 생성 전 제외) · `span`(qakit — 정답 구간·오답·거짓 값, 코드가 답을 고정) · `assign`(꼴) · `context`(주제 이름·법령 이름 키) · `check`(질문 검사·이름 키 검사·주제 이름 기록만 · `fact.*` 일부 — D2-0469 ③⑥) · `breaker`(정답 값 바꾸기) · `record`(CPT 문답) |
| 검증기 | `qa-roundtrip-1`(지금 규칙 그대로 — §E6) |
| LLM 도구 | 이행 때 지금 켠 것 그대로(생성 칸 자기 점검은 config 값을 따름) |
| 레코드 꼴 | `cpt_qa` |

### ③ SFT 문답 — 새 도구(이름은 그 계약 회차), 묶음 `sft-qa`

| 항목 | 내용 |
|---|---|
| 용도·산출 | `sft` · 대화 레코드(`messages[{role, content}]` + 출처·근거 구간) — `training_jsonl` 계열. 타입은 Q-E6 |
| skill | 생성 질문 `gen-q` + 응답 `gen-a`(근거를 인용하는 응답) + `src-<층>` + `form-<과제 꼴: 설명·비교·절차·사례 적용>` · 판정(근거성·지시 따르기·어체) |
| 칸 | generate[steps: 질문 → 응답] (단계마다 check·rewrite ≤1) → judge → record. 이번 주기 다턴·도구 사용 학습 없음(D2-0035 ㉡) |
| 코드 플러그인 | `units`(조각·문서) · `span`(근거 구간을 코드가 고름) · `assign`(과제 꼴) · `check`(대화 꼴·언어·길이 + `fact.*` 로 응답 속 수치·조문이 근거와 같은지) · `record`(대화 레코드) |
| 검증기 | 없음(자유 응답) — 근거 대조는 `check` |
| LLM 도구 | 끔 |
| 레코드 꼴 | `sft_chat` |

### ④ RL 문답 — 새 도구, 묶음 `rl-qa`

| 항목 | 내용 |
|---|---|
| 용도·산출 | `rl` · `rl_tasks`(지금 자리표시 `{prompt, verifier_ref, answer?, pass_rate?, meta}` ㉡ — 채움은 Q-E6) |
| skill | 생성 `gen-base`(문제 문장만 — 답은 코드) + `form-<집합형·정확형·수치형>` · 풀이 skill |
| 칸 | span → generate → check(답 누설 없음·한 답으로 정해짐) → rewrite ≤1 → solve(`closed_book`, 풀이 모델 여럿 × k — 호출 칸 이름 `solve.<모델>.<k>`) → verify → filter(정답률 구간 — 전부 맞힘·전부 틀림 제외, 경계 값은 rl 계약·config) → judge(선택) → record |
| 코드 플러그인 | `span`(정답을 원천에서 고정) · `check` · `filter`(정답률) · `record`(`meta.reward{verifier_ref, answer}`) |
| 검증기 | `set-f1-1`·`exact-1` 등(config `rl.rlvr_rewards` 와 대응 — Q-E4) |
| LLM 도구 | 끔 |
| 레코드 꼴 | `rl_task` |
| spine 안건 | 한 run 안에서 끝점 여럿(풀이 모델 목록) — 지금 spine 은 생성 끝점·짝 끝점 둘만 env 로 넘김 ㉡(`PMODEL_ENDPOINT`·`PMODEL_PAIRED_ENDPOINT`). Q-E8 |

### ⑤ 최종 평가 문답 — 새 도구, 묶음 `bench-qa`

| 항목 | 내용 |
|---|---|
| 용도·산출 | `bench` · pbench 입력 후보(`bench_candidates` 의 생성 문항 선택 키 `gen{…}` ㉡ — 봉인은 pbench `final_gen` 몫, D2-0446) |
| skill | 생성 `gen-base` + `form-<객관식 4지·단답>` · 판정(정답 유일성·근거 충분성·누설) · 풀이 |
| 칸 | span → generate → check(형식·보기 중복·정답 위치 고르게) → rewrite ≤1 → solve(기준 모델 여럿) → verify → filter(변별 — 정답률 구간, 값은 pbench·config) → judge → record → **사람 전수 검토**(엔진 밖, D2-0445·0446) → pbench 봉인 |
| 코드 플러그인 | `span`(근거·정답 코드 고정) · `check` · `filter`(변별) · `record`(문항 — 출처·근거·정답·변별 지표) |
| 검증기 | `mcq-1`·`exact-1` |
| LLM 도구 | 끔(사례형이 들어오면 근거 찾기 도구가 첫 켬 후보 — §E3.5 조건) |
| 레코드 꼴 | `bench_item` |
| 제약 | 생성 모델 계열 제약(config `synth.bench_generator_family_differs` ㉡)은 이 도구 precheck 가 요구 |

## E9. 이행 계획

### E9.1 순서 — D2-0469 끝 순서와 D2-0470 순서를 잇는 법

- D2-0469: 규칙 정리 구현 → 오프라인 재생 → 새 파일럿 → 새 표본 감사. 구현(판 2.13·3.4)은 끝났다 ㉠(커밋 `ec42514`·`ce70cc3`).
- D2-0470: 설계 문서 → 사람 확인 → 이행(지난 장부 재생으로 동등성) → 판정 방식 비교 → 새 표본 감사.
- 잇기(설계 범위 — 조율자 확인 Q-E9): **판 2.13·3.4 의 새 파일럿을 지금 코드(deepagents)로 먼저 한 번** 돌려 그 장부를 이행의 **기준 장부**로 쓴다. 새 표본 감사는 D2-0470 순서대로 판정 방식 비교 뒤 **한 번**(D2-0468 ② 「새 표본으로 한 번」을 지키려면 판정 꼴을 정한 뒤가 맞음).
- 기준 장부의 조건: 이행 직전 코드와 **같은 `checker_version`**. 생성 칸 자기 점검 도구(`check_draft`)의 결과가 검사 코드에서 나오므로, 검사기 판이 다른 장부(예: 판 2.12·3.3 장부)로는 도구 결과가 달라 재생이 중간에 갈린다.

### E9.2 단계 표

| 단계 | 할 일 | 원격 호출 | 확인 방법(통과 기준) |
|---|---|---|---|
| 0 | 판 2.13·3.4 새 파일럿(지금 코드) — 기준 장부 | 계획대로 | 장부·산출 승인. 이것이 단계 1·2 의 비교 기준 |
| 1 | **엔진 뽑기(동작 보존)**: `packages/pmodel-gen` 정본 — `gencore.py` 의 모듈을 §E2.2 로 나누고 LangChain·deepagents 어댑터를 `own` 반복으로 바꿈. 두 도구에 기계 사본, 도구의 `gencore.py` 는 **호환 껍데기**(사본의 이름을 다시 내보냄 — 시험 import 그대로). 생성 환경 잠금에서 deepagents·langchain* 제거(이미지 이름 유지 — §E9.7) | **0** | ① 기준 장부를 `reuse` 로 넣은 두 도구 × 두 모델 갈래 `generate` 가 `calls.sent = 0` ② 산출·단위 장부·호출 기록 바이트가 기준과 같음 — §E9.5 의 미리 적은 차이만 허용(대조 스크립트가 칸별로 셈) ③ 사슬 대조 시험(§E3.5)을 `packages/pmodel-gen/tests` 로 옮겨 기준 장부 전 사슬 100% ④ 도구 시험 기준선 대비 새 실패 0(§E9.6) ⑤ GN-07(끝점 밖 연결 0) |
| 2 | **묶음·플러그인 정리**: `pack/` 만들기(skill·프롬프트 자리 옮김, 점검표·이유 코드를 `checklists/` 로, 스키마·LLM 도구 정의를 기준 장부 요청에서 뽑아 파일로) · 두 `units.py` 를 엔진 `flow`·`cells` + 도구 `plugins.py` 로 가름 · `cli/checks/params` 공통부 → `gencli` · `factcheck.py` → `pmodel_gen/plugins/fact` · 왕복 일치 → `pmodel-verify` · `unit_key` 판 2 식·`checker_version` 식·`[source].include`·derivation_key 인자(§E7.3) · 계약 판 2(§E9.7) | **0** | 단계 1 과 같은 ①~⑤ + ⑥ 묶음 선언 검사·사본 동일성 시험 통과 ⑦ 요청 본문 바이트가 기준 장부와 같음(호출 열쇠 같음 = 스키마·도구 정의·점검표 글을 바이트 그대로 옮겼다는 증거) |
| 3 | **판정·생성 칸 꼴 비교**(D2-0470 순서 「판정 방식 비교」, 조사 F [2]~[4] 의 사람 결정 뒤): 판정 단일 호출 + 인용 재대조 대 지금 반복, 생성 단일 호출 + 고쳐 쓰기 대 지금 | 비교 갈래만(생성은 캐시 재생) | 같은 조각 짝 비교 — 유효 채택률·망침 표본 감도·두 판정 일치율·채택 1건당 토큰, 결과로 Q-E1 을 닫음 |
| 4 | 새 표본 두 감사자 감사 한 번(D2-0468 ①② 기준) | 감사 | D2-0468 ① 멈출 기준 |
| 5 | **새 생성기 첫 묶음**(SFT 또는 RL — 그 계약 판 뒤) | 파일럿 | measure `gen_engine_change{files, lines}`(이 회차 엔진 정본 변경 — 목표 0 또는 등록 이름 추가만) · 파일럿 → 새 표본 감사 |
| 6 | (선택·다음 주기) 도구 사용 생성기에 다른 반복 구현 꽂기 | 0 → 비교 | §E3.5 |

### E9.3 단계 1 파일·함수 지도

| 지금 ㉠ | 갈 곳 | 비고 |
|---|---|---|
| `gencore.canonical`·`sha_hex`·`norm_cmp` | `canon` | |
| `gencore.GenError`·`TransportFailure`·`AuthFailure` | `errors` | |
| `gencore.EndpointInfo`·`endpoint_from_env`·`RESERVED_REQUEST_FIELDS`·`extra_body_of`·`paired_choice` | `endpoint` | |
| `gencore.Engine`·`EngineResult`·`HttpEngine` | `transport`(`Transport`·`HttpTransport`) | |
| `gencore.normalize_request`·`call_key`·`http_body` · `lc_to_openai`·`raw_to_ai` 의 메시지 규칙 | `request` | LangChain 메시지 객체를 거치지 않고 OpenAI 꼴 dict 로 바로 |
| `gencore.CallCtx`·`CallResult`·`CallLedger`·`seed_for` | `ledger` | 기록 줄 꼴 그대로 |
| `gencore.GenChatModel`(`make_chat_model`)·`ModelTrace`·`ensure_profile`·`_lc_tool`·`run_agent`·`DEFAULT_AGENT_TOOLS`·`PROFILE_KEY` | **없앰** → `cells/tool_loop.py`(`own`) | 「마지막 차례 최종 답 강제」·「허용 밖 도구 누수 차단」은 `own` 이 함 |
| `gencore.run_single` | `cells`(단일 호출) | |
| `gencore.ToolSpec`·`AgentRun` | `registry.LlmTool`·`cells.LoopResult` | 도구 정의 바이트는 단계 1 에서는 코드 그대로(단계 2 에 파일로) |
| `gencore.Skill`·`load_skill`·`compose_system_prompt` | `pack` | 단계 1 은 지금 `skills/` 자리 그대로 읽음 |
| `gencore.clean_generated`·`is_refusal`·`is_empty_form`·`think_leak`·`_emitted_chars`·`BOILERPLATE_*` | `cleanup` | |
| `gencore.verify_quote(s)`·`snap_quote`·`snap_judge_quotes`·`find_norm`·`norm1`·`verify_quotes_tool` | `quotes` | |
| `gencore.check_judge`·`check_judge_snapped`·`JudgeResult`·`c1_summary_text` | `cells/judge` | 점검표 상수는 단계 1 에선 사본 안에 남김(단계 2 에 묶음으로) |
| `gencore.run_state_machine`·`run_units`·`GenAttempt`·`C1Result`·`JudgeOutcome`·`UnitOutcome`·`c2_dict` | `flow` | |
| `gencore.gen_measures`·`commit_outcomes`·`secrets_problems`·`quantiles`·`usage_of`·`pct` | `measures`·`output` | |
| `gencore.FakeEngine`·`FakeKnobs` · qagen `fakeqa.py` | `testing/fake` | 엔진 선택 `fake` 는 실행 기능이라 사본에 실림 |
| `gencore.PurposeSpec`·`register_purpose`·`check_purpose`·`PURPOSES_*` | `registry`(단계 2 에 묶음 `purpose` 로) | |
| 조사 P 실험 `chains.py`·`exp_parity_lib.py`·`exp_ownloop.py`(저장소 밖 임시 폴더 — 사라질 수 있음) | `testing/chains`·`testing/replay` + `packages/pmodel-gen/tests/test_replay_chains.py` | 이행 회차 첫 일로 옮김 |
| 도구 `units.harness_version`(`"deepagents-<판>"`) | `own` 반복의 `version` | 값 바뀜 — §E9.5 ① |
| 도구 `cli.engine_versions`(deepagents·langchain* 판) | 그 칸을 뺌, `gencore` 판·사본 지문 더함 | §E9.5 ② |

### E9.4 단계 2 파일·함수 지도

조사 P §3.11 표를 그대로 따르되, 아래만 다르다.
- `_frame.py`·`toolspec.py` 는 **옮기지 않는다**(§E1 범위 밖).
- rephrase `units.py` → `plugins.py`: `assign`·`styles_for`·`Unit`·`take_spread`·`stratum_of`·`neighbor_index`·`law_name_table`·`run_fact_checks`·`diversity_of`·`c1_of`·`explain_failures`·`feedback_of`·`c2_failed_items`·`c2_feedback_of`·`checklist_block`·`speech_level_of`·`pick_break_kind`·`build_cpt_piece`·`recorded_below_floor`·`neighbor_tool`·`check_draft_tool`·`law_name_tool` · `rpcheck.py`·`sentcheck.py`·`textcheck.py`·`diversity.py` 는 `rp.*` 검사·고르기 플러그인 모듈로 자리만.
- rephrase `units.py` → 엔진: `gen_attempt`·`judge_text`·`gen_nbest`·`process_unit`·`run_probes`·`probe_order`·`unit_key_fn`·`RunEnv`·`user_prompt` 의 틀.
- qagen `units.py`(66 정의 ㉠) → `plugins.py`: 자리·주제·이름 키·형식 검사·응용 방향·근접 중복·망침·레코드 / 엔진: `gen_attempt`·`roundtrip`(→ `solve`+`verify`)·`judge_candidate`·`process_slot`·`run_probes`·`unit_key_fn`.
- qagen `qakit.py`·`reccheck.py`·`feedback.py`·`factmeasure.py` → `qa.*` 플러그인 모듈(qakit 정본 자리 그대로 — derive 사본 규칙 유지), `qakit.roundtrip_match` 본체 → `pmodel-verify` `qa-roundtrip-1`.
- `gencore.RJ_*`·`QJ_*` 상수 → 각 묶음 `checklists/judge.yaml`(글 바이트 그대로).
- 출력 스키마·LLM 도구 정의 → 기준 장부의 요청에서 뽑아 `schemas/`·`tools/`(뽑는 스크립트는 `pmodel_gen.devtools pack extract --from <장부> --tool <도구>` — 개발 명령).

### E9.5 재생 동등성 — 미리 적는 차이 목록(deepagents 를 빼면서 바뀌는 것)

**바뀌어도 되는 것**(대조 스크립트가 이 칸만 빼고 바이트 대조):

| # | 칸 | 왜 |
|---|---|---|
| ① | `unit_key` 값 — 레코드 `gen.unit_key`·단위 줄·호출 기록 줄의 `unit_key` | `harness.version` 이 `deepagents-0.7.32` 에서 `own-1` 로(단계 2 에선 식 자체가 판 2 로). 호출 기록은 캐시로 재생해도 맥락 칸(`unit_key` 등)을 이번 실행 값으로 덮으므로 함께 바뀜 ㉠(`CallLedger._finish`) |
| ② | `harness.version`·`engine_versions`(manifest·`units.json`) | deepagents·langchain* 판이 빠지고 `gencore` 판·사본 지문이 들어감 |
| ③ | derivation_key·run_key·content_id·산출 경로 id | 소스가 바뀜(당연) |
| ④ | measure 중 `calls{sent, cached_reuse}`·시간·지연 | 모두 캐시 재생 |
| ⑤ | 단계 2: `checker_version` 꼴(`ck-…`)·`units.json` 머리의 `pack`·`skills[]` 자리 | 식이 바뀜(§E7.3) |

**같아야 하는 것**(하나라도 다르면 실패, 첫 차이 차례를 `ChainDiff` 로 찾음): 모든 호출의 `call_key`, 사슬 차례 수, 단위 상태·탈락 이유, 산출 레코드의 글·필드(①·⑤ 칸 제외), 손실 장부, 판정 결과·인용, 망침 표본 결과.

**바이트를 맞추려고 구현자가 반드시 볼 곳**(LangChain 경로가 하던 일 — 기준 장부에서 확인해 그대로 재현하거나, 재현이 불가능하면 그 차례 수를 세어 차이 목록에 더하고 사람에게 보고):
- 도구 인수 직렬화(장부는 `canonical` — 조사 P §2.5 ①) · 빈 응답 글의 `None`/빈 문자열 · 도우미 차례의 `content` 칸.
- 한 차례에 도구를 둘 이상 부른 경우의 실행·메시지 순서(조사 P §2.5 ③).
- **도구가 예외를 냈거나 인수가 스키마에 안 맞을 때 모델에게 돌려준 글 꼴**(LangChain 이 짓던 글) — 기준 장부에서 그런 차례를 세고, 그 글을 `own` 이 같은 꼴로 짓게 함.
- 최종 답 도구와 다른 도구를 같은 차례에 부른 경우의 처리.
- 마지막 차례 강제·글로만 답한 뒤 강제(판 2.1)의 차례 셈.
- 판정 칸 `verify_quote` 의 결과 글(여럿 인용 한 호출 꼴 — 판 2.4).
- 생각 칸(`reasoning_content`)을 다음 요청에 되돌려 보내지 않음(지금 장부 꼴 — 조사 P §0 ② ②).

**precheck `env.no_tracing`**: LangSmith 를 안 쓰게 되어 뜻이 없어지지만 단계 1 에서는 이름을 남기고 언제나 통과로 둔다(계약 판 2 에서 지움 — §E9.7).

### E9.6 시험 597개를 옮기는 법

지금 두 도구 시험 함수 597개 ㉠(rephrase 319 · qagen 278 — `def test_` 셈). 파일 이름으로 가른 어림(함수 단위 분류는 이행 회차가 다시 셈):

| 갈래 | 파일 ㉠ | 수 ㉠ | 갈 곳 |
|---|---|---:|---|
| 도구 고유 규칙(순수 함수) | rephrase `test_pure`·`test_pass_rate_pure`·`test_success_pure`·`test_fc7`·`test_fc9`·`test_fc10`·`test_diversity`·`test_recheck_style`·`test_v212`·`test_v213` · qagen `test_pure`·`test_case_facts`·`test_cpt_criteria`·`test_target_selection`·`test_tuning`·`test_v31~v34` | 198 + 219 | **도구에 남음**. 단계 1 은 호환 껍데기로 import 그대로. 단계 2 에서 `factcheck` 시험(`test_fc*` 등)은 `packages/pmodel-gen/tests/plugins/` 로 한 벌만 |
| 엔진 동작(장부·판정·교차 판정·출력 상한·비용·비교) | rephrase `test_engine`·`test_cross_judge`·`test_judge_max_tokens`·`test_judge_cost`·`test_compare` · qagen `test_cross_judge`·`test_judge_max_tokens` | 74 + 23 | 두 도구에 겹친 것(`test_cross_judge`·`test_judge_max_tokens`)은 **엔진 시험 한 벌**로 `packages/pmodel-gen/tests/`, 도구에는 그 도구 묶음으로 도는 종단 한 건씩만 |
| 종단(가짜 끝점) | rephrase `test_generate`·`test_pass_rate_gen`·`test_success_gen` · qagen `test_generate` | 47 + 36 | 도구에 남음 |
| 틀 고유 | `test_engine` 의 deepagents 비공개 이름 시험(`_FS_TOOL_ORDER`) · `harness.version == "deepagents-0.7.32"` 단언(qagen `test_generate` 163행 ㉠) | 소수 | 지움·고침 — 목록을 이행 보고에 적음 |

- 절차: 단계마다 시작 전에 두 도구·`packages` 시험 **기준선(통과·실패 목록)을 파일로** 떠 둔다 → 끝에 「옮긴 수 + 남은 수 + 지운 수(목록) = 597」 대사와 「기준선 대비 새 실패 0」을 보고한다.
- 시험 환경: 순수 시험은 메인 `.venv`(파이썬 3.14 — langchain 없음 ㉠)에서 돈다. 엔진 사본은 import 만으로 생성 전용 의존을 요구하지 않아야 함(`httpx` 늦은 import 규칙 — §E7.1 ④).

### E9.7 `tool.toml`·measure·오류 이름 호환

| 무엇 | 단계 1 | 단계 2 |
|---|---|---|
| `contract_version` | 1 그대로(동작 보존) | **2**(precheck 항목·`[source].include`·열쇠 식 변경). 승인 대기·실행 중 run 이 없을 때만 올림(run_key 에 듦) |
| `image` | `pmodel/gen-agent` **이름 유지**, 잠금 내용에서 deepagents·langchain* 제거(잠금 자리 `containers/gen-agent/`) | 같음 |
| `[source].include` | 그대로 | `["tools/<도구>/src", "tools/<도구>/pack"]` |
| `[parameters]` | `harness` 의 `agent` 값은 이름을 두고 뜻만 「LLM 도구 반복 칸(`own`)」으로 — 설명 문구만 바뀜(생성물 재생성) | `loop_runner`(닫힌 목록, 기본 `own`) 더함 |
| measure 이름 | **그대로**(`<도구>.status`·`.c1_pass_first`·`.calls`·`.tokens_by_cell`·`.judge_probe`…) — 엔진은 앞머리를 도구 이름으로 받음 | 같음 + `<도구>.pack`(묶음 id·판·지문) |
| 오류 이름·회복 문구 | 그대로. 공통 오류의 회복 문구 정본 = 엔진 `errors.ERRORS`, `tool.toml [errors]` 와 같은지 시험이 대조 | `pack_invalid`·`pack_version_not_bumped`·`plugin_unknown` 더함 |
| precheck 항목 | 그대로(`env.no_tracing` 은 언제나 통과) | `pack.valid`·`pack.version_bumped`·`pack.output_matches`·`plugins.registered` 더함, `env.no_tracing` 지움 |
| postcheck 항목 | 그대로 | 같음 |
| 산출 타입 | 그대로 | 레코드 `gen.pack`·`gen.gencore` 더함 — types.toml record 문자열 변경 **제안**(§E11 ①) |

## E10. 열린 질문(사람이나 다른 담당이 정할 것)

번호는 이 문서 안 번호다. 사람 결정이 필요한 것은 `docs/decisions/open.md` Q2 등록 **제안**(번호는 조율자가 매김 — 지금 마지막 Q2-167 ㉡).

```
── Q-E1 (사람) 이행한 두 생성기의 LLM 도구·판정 칸을 언제 「기본 끔」으로 바꿀까 ──
  변수     : 다르게쓰기·CPT 문답 생성 칸의 자기 점검·앞뒤 조각·법령 이름 도구, 판정 칸의 원문 보기·인용 확인 도구를 켤지
  지금 값  : 모두 켬(생성 칸 = config 의 자기 점검 켬, 판정 칸은 언제나 도구 반복 — 사람 지시 D2-0443 ⓑ)
  후보     : (가) 이행 단계 1·2 는 켬 그대로(재생 동등성), 단계 3 짝 비교에서 끔이 비열등이면 끔
             (나) 단계 1 부터 끔 — 재생 동등성을 못 봄(새 파일럿 필요), 바뀐 효과와 이행 결함을 가를 수 없음
             (다) 계속 켬 — D2-0470 ③ 「기본 끔」과 어긋남
  선행 연구: 조사 F §0 ②③(자기 점검 뒤 다시 점검 없이 답함·판정 도구 대부분이 코드가 다시 하는 인용 확인), 조사 F 사람이 정할 것 [2]~[4]
             (판정 칸 꼴·고쳐 쓰기 횟수·비열등 기준 — 아직 Q2 미등록, 단계 3 앞에 함께 정해야 함) / 저장소 밖 같은 조건의 비교 연구 없음
  영향     : 판정 비용, 이행 순서, 사람 지시 D2-0443 ⓑ 의 변경
  추천     : (가) — 이행 결함과 꼴 변경 효과를 섞지 않고, D2-0470 순서(이행 → 판정 방식 비교)와 맞음
  되돌리기 : 가능 — 묶음 loop 한 줄
```

```
── Q-E2 (사람 — 확인) 이행 기준 장부를 위해 판 2.13·3.4 새 파일럿을 지금 코드로 먼저 돌릴까 ──
  변수     : 이행 단계 0 의 파일럿을 deepagents 코드로 돌릴지
  지금 값  : D2-0469 순서는 「새 파일럿 → 새 표본 감사」, D2-0470 순서는 「이행 → 판정 방식 비교 → 새 표본 감사」 — 새 파일럿의 자리가 안 정해짐
  후보     : (가) 지금 코드로 새 파일럿 → 그 장부로 이행 동등성 → 판정 비교 → 새 표본 감사 한 번
             (나) 이행 먼저 하고 새 파일럿은 이행된 코드로 — 재생 기준 장부가 없음(판 2.12·3.3 장부는 검사기 판이 달라 도구 결과가 갈림)
  선행 연구: 해당 없음(절차 결정) — 조사 P §4.2 단계 0
  영향     : 원격 생성 한 회차(두 도구 × 두 모델), 이행 검증의 확실성
  추천     : (가) — 원격 호출 0 의 동등성 확인을 하려면 같은 검사기 판의 장부가 꼭 있어야 함
  되돌리기 : 해당 없음(순서)
```

- **Q-E3 (rl·eval 계약 담당 + 조율자)** 타입 `verifier`(정의 묶음 P, 생산자 계획 derive)와 `packages/pmodel-verify` 의 관계. 후보: (가) `verifier` 산출 = 검증기 `이름-판`·sha256 목록과 설정을 담은 작은 묶음, rl 은 자기 사본 sha 와 대조 (나) 산출 없이 레코드의 `verifier_ref` 만 두고 rl 이 사본으로 (다) Gym 호환 서버 실행물을 산출로. **추천 (가)** — 「rl 보상 = eval 채점」을 산출 계보로 확인할 수 있고, 코드는 사본 규칙 하나로 실림. 생산자(derive 또는 생성 도구)는 rl 계약이 정함.
- **Q-E4 (rl 담당)** config `rl.rlvr_rewards` 이름(`set_f1`·`exact_match` ㉡)과 등록 이름(`set-f1-1`·`exact-1`)의 대응. 후보: (가) `pmodel-verify` 별칭표(설정 안 고침) (나) config 를 등록 이름으로 바꿈. **추천 (가)** — 사람 설정을 건드리지 않고, 판 붙은 이름은 레코드에만.
- **Q-E5 (조율자)** 공용 사실 검사 `factcheck` 의 정본 자리. 후보: (가) `pmodel_gen/plugins/fact`(엔진 판과 함께) (나) 별도 `packages/pmodel-factcheck`(자기 판, 사본 하나 더). **추천 (가)** — 규칙 정리 회차마다 엔진 판이 오르는 비용은 동기화 명령 하나이고, 사본 묶음이 하나 줄어듦. 이 문서는 (가)로 썼다.
- **Q-E6 (각 생성기 계약 회차 — 타입 사전)** 새 생성기 산출 타입: SFT 문답(`synthetic_jsonl` 에 `meta.gen.purpose = sft` 를 둘지, `training_jsonl` 아래 새 타입을 둘지 — mix 가 용도를 갈라 읽어야 함), RL(`rl_tasks` 자리표시를 `training_jsonl` 꼴 + `meta.reward` 로 채움 — architecture.md §6.9.1 L 행 ㉡), 평가(`bench_candidates` 의 `gen{…}` 선택 키). **추천**: SFT 는 새 타입(is_a `training_jsonl`) — CPT 문답과 섞여 mix 가 잘못 읽을 위험을 타입으로 막음.
- **Q-E7 (조율자·spine 담당)** 다섯 도구가 공유하는 `_frame.py`·`toolspec.py` 도 정본 패키지 + 기계 사본으로 올릴지. 이 설계 범위 밖(생성 전용 아님). **추천**: 별도 회차 — 지금 동일성 시험이 지키고 있어 급하지 않음.
- **Q-E8 (spine 담당)** 한 run 안에서 끝점 여럿(RL·평가 생성기의 풀이 모델 목록). 지금 env 는 생성·짝 두 끝점 ㉡. 후보: (가) `PMODEL_ENDPOINTS`(이름 → 끝점 JSON) 하나로 넓힘 (나) 모델마다 run 을 나눠 풀이 결과를 뒤 단계가 합침. **추천 (가)** — 풀이 결과 거름(정답률)은 한 단위 안 여러 모델 결과가 한 곳에 있어야 결정적으로 셈. RL 계약 회차 전에 필요.
- **Q-E9 (조율자)** §E9.1 의 잇기(새 표본 감사를 판정 비교 뒤로) — D2-0470 순서를 글자대로 읽은 것이라 장부 해석 확인만.
- **Q-E10 (사람 — 각 계약 회차)** RL 정답률 거름 경계·평가 변별 구간 **값**: 이 설계는 자리(`filter` 플러그인 + config)만 두고 값을 고르지 않는다. 그 계약 회차에서 researcher 제안 꼴로 올림.

## E11. 설계 범위 안의 결정 · 타입 사전 제안 · 영향받는 것

**설계 범위 안의 결정(장부 「설계 범위 안의 결정」 후보 — 조율자가 장부에 올림)**:
1. 엔진 모듈 경계·공개 인터페이스(§E2), 엔진 의존 목록(§E1 ①), 상대 import 규칙.
2. `_frame.py`·`toolspec.py` 는 엔진에 넣지 않고 주입(조사 P §3.2·§3.11 정정 — 다섯 도구 공유 ㉠).
3. 칸 목록·고정 순서·호출 칸 이름(지금 값 유지 + `solve.<모델>.<k>`)(§E3).
4. 반복 구현 자리 `ToolLoopRunner`, 기본 `own`, 다른 틀을 꽂는 조건·동등성 확인(§E3.4·§E3.5).
5. 묶음 꼴 `pack-1`·skill 이름 유지·요청 쪽/검사 쪽 지문 둘·`pack.version_bumped`(§E4).
6. 플러그인 등록 = 명시 import + 이름 등록표, 이름 앞머리 규칙(§E5).
7. 검증기 정본 `packages/pmodel-verify`, 첫 등록 `qa-roundtrip-1`(§E6).
8. 사본 규칙(머리 두 줄 + `VENDORED.json`)·「같은 판 = 같은 바이트」 시험·동기화 명령·`checker_version` 식·derivation_key 인자 변경(§E7).
9. 이행 단계·차이 목록·시험 이전 절차·계약 판 2 내용(§E9).

**타입 사전 제안(이 회차에 쓰지 않음 — 계약 판 2·각 생성기 계약 회차가 반영)**:
1. `synthetic_jsonl`·`synthetic_text_jsonl` 레코드 `meta.gen` 에 `pack{id, version, request_digest}`·`gencore{version, tree}` 더함 — record 문자열은 시험 오라클이 파싱하므로 계약 판 올림과 함께.
2. `generation_units` 의 `units.json` 머리에 `pack{id, version, request_digest, check_digest}` 더함.
3. `generation_units` 의 `stage` 닫힌 목록에 `filter` 더함(새 생성기부터).
4. `rl_tasks` 채움·SFT 생성 타입·`verifier` 묶음 꼴 — Q-E3·Q-E6 뒤.

**영향받는 도구(이행 회차가 구현자에게 통지)**: `rephrase`·`qagen`(단계 1·2 전부) · `derive`(qakit 사본이 `pmodel-verify` 사본을 함께 가져야 함 — 단계 2) · `packages/pmodel-testing`(사본 검사 넓힘) · 생성 환경 잠금 `containers/gen-agent/`(의존 제거) · (앞으로) `rl`·`eval`(검증기 사본).

**영향받는 문서(이행 회차가 고침)**: `docs/tools/rephrase.md`·`docs/tools/qagen.md` 의 하네스·skill 자리 절(이 문서를 가리키게) · `tools/{rephrase,qagen}/README.md`(deepagents 언급) · `docs/design/architecture.md` verifier 줄(Q-E3 뒤).

## E12. 조사 문서와 달라진 곳

| 조사 P 의 문안 | 이 문서 | 이유 |
|---|---|---|
| §3.2·§3.11 「`_frame`·`toolspec` → 엔진 `frame`·`cli`」 | 옮기지 않음, 주입 | 다섯 도구 공유 사본 ㉠ — 옮기면 `chunk`·`derive`·`pbench` 와 갈라짐 |
| §3.3 skill 자리 `gen/base`·`gen/src/<층>` 처럼 축 폴더 | skill 폴더 이름 그대로(`rp-base` …), 축은 이름 틀로 | 이름이 열쇠·레코드에 들어 있어 바꾸면 판 잇기가 끊김 |
| §3.3 `defaults.yaml`(설정 기본값) | 두지 않음 — 묶음 값은 `pack.yaml`, 사람 값은 config, 덮기는 `overrides` 표 | 같은 값을 두 곳에 두지 않음(D2-0049) |
| §3.3 `pack.yaml plugins: [모듈 이름]` | 도구 코드가 보통 import, 묶음은 이름만 | 묶음 파일이 실행 코드를 고르는 길을 없앰(`_target_` 금지와 같은 선) |
| §3.1 ⑤ 「묶음의 모든 파일 digest 가 `unit_key` 에」 | 요청 쪽 지문만 `unit_key`, 검사 쪽은 `checker_version` | §G4.1 「검사기는 열쇠 밖」 유지 |
| §3.6 `exact-span-1` | `qa-roundtrip-1`(지금 규칙 그대로) | 이행이 동작 보존이어야 함 |
| §4.2 단계 0(지금 진행 그대로 → 새 표본 감사 → 이행) | 새 파일럿만 먼저, 새 표본 감사는 판정 비교 뒤 | D2-0470 순서(Q-E2·Q-E9) |
