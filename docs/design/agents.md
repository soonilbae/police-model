# 개발 시점 에이전트 팀 — v1(dsm) 구성의 이식과 과제 맞춤 (2026-10-15, D2-0055·0056)

> 정의 파일은 [`.claude/agents/`](../../.claude/agents/), 이식한 교훈은 `.claude/agent-memory/<이름>/`. v1 원본은 `dsm/agent_plan/design_subagents.md` 와 `dsm/.claude/agents/`(읽기 전용 참고).
> **실행 시점에는 에이전트가 없다**(D2-0021). 이 팀은 설계·구현·검증을 돕는 **개발 시점** 도구이며, 에이전트가 한 일은 도구·레시피·문서로 옮겨져야 한다. 읽기 전용 설명층(`pmodel ask`)은 별도 보류 항목(Q2-034).

## 1. 네 층 — v1 과 같고 이름만 v2 에 맞춤

```
조율   project-manager     배분·대조·되돌림            쓰기 없음 · 다른 일곱을 부른다
설계   contract-designer   선언 — types.toml · recipes/police/* · docs/design · docs/tools 계약 절
구현   spine-builder       packages/pmodel-core (도메인 어휘 0 · 6,000줄 상한)
       tool-builder        tools/<모듈> 하나 (precheck/postcheck · golden fixture · v1 대응 모듈 선독)
검증   test-engineer       시험만 쓴다 — 계약·골든·음성 대조·smoke·재현성·CI   (제품 코드 없음)
       contract-auditor    문서·선언·레시피·장부 정합         쓰기 없음
       data-engineer       데이터 검증 — 산출물 실물·수지 대사·원천 프로파일링·선별 실측   검증 스크립트만 씀
       ux-manager          두 사용자의 눈 · 재현성            쓰기 없음
횡단   researcher          조사 → docs/research 박제 · 사람이 정할 값의 제안(추천 포함)
```

| v1 | v2 | 바뀐 점 |
|---|---|---|
| project-manager | project-manager | 검사 다섯 겹의 대상을 계약 테스트·precheck/postcheck·config.yaml 로 |
| stage-designer | contract-designer | stage.yaml → `types.toml`(checks·requires)·`tool.toml` 계약 절·레시피. config.yaml 의 **값**은 사람 변수라 제안만 |
| tool-builder | spine-builder | 도메인 어휘 0 + 절대 상한(6,000줄·의존 10) + 루프·자동 재실행 금지(D2-0048) |
| stage-builder | tool-builder | 도구 하나. **v1 대응 모듈 선독 의무**(D2-0054), 경계 검사 전수 |
| contract-auditor | contract-auditor | 대조 축을 v2 문서 다섯 층으로. 2026-10-15 자체 점검(59건)이 선례 |
| output-inspector | **data-engineer** | 이름·범위 확장(사람 요청 2026-10-15): 산출물 검증 + 원천 프로파일링 + 선별 규칙 실측. 검증 스크립트는 `scripts/research`·`work/research` 에만 쓰고 제품 코드·산출물·원천은 고치지 않음 |
| researcher | researcher | 박제 경로 `docs/research/`. 제안 모양에 **추천 필수**, 변수는 뜻으로 |
| ux-manager | ux-manager | 사용자 둘(기관 운영자·일선 경찰관), 폐쇄망·무sudo 전제, 재현성 보장 |

## 1-1. 과제 맞춤(D2-0056) — v1 에서 바꾼 셋

| 바꾼 것 | 왜 |
|---|---|
| **`test-engineer` 신설** — 시험만 쓰는 손. 구현자(`spine-builder`·`tool-builder`)와 짝으로 띄우고, 완료 = 음성 대조 통과 | v2 의 완료 조건(계약 테스트·smoke·재현성·골든·구조 점검)이 많고, 구현자가 자기 시험을 쓰면 자기 가정을 그대로 넣는다. v1 교훈 「안 될 때 잡힌다를 보여야 완료」 |
| **`tool-builder` 에 데이터 도구 체크리스트** — v1 사고 8건(NFD·스텁·CDATA·markdown 미생성·채널 60% 소실·메모리 중간 산출·로케일·공식 VL 겹침)을 도구가 잡아야 할 것으로 명시 | P0~P3 의 일은 대부분 데이터 도구이고 v1 사고도 거의 데이터에서 났다 |
| **스킬 3개** `/audit-docs`·`/port-from-v1`·`/smoke-and-repro` — 반복 절차를 고정 | 문서 감사(4갈래 병렬), v1 선독(D2-0054), smoke 두 번+해시 비교(T-23·24)는 매번 프롬프트로 다시 쓰면 흔들린다 |
| `data-engineer` 에 `memory: project` | 데이터 사고 교훈이 쌓이는 자리 |

바꾸지 않은 것: 네 층 구조, 쓰기 없는 검증자, 깊이 3, 되돌림 3회, 모델 등급(검증층 하향 금지). `ux-manager` 는 P0~P3 에서는 시나리오 0~2단계 점검만 맡고 P11 전에 전면 투입.

## 2-0. 협업 트리거 — 「무슨 일이 일어나면 누가 자동으로 붙는가」 (D2-0057, 사람 지시)

Claude Code 에는 에이전트 사이의 자동 이벤트가 없으므로, **자동**은 두 겹으로 만든다: ① 각 정의의 「끝나면 반드시 부른다 / 검사 요청을 적는다」 절, ② `project-manager` 가 아래 표를 완료 조건으로 강제(사슬이 안 돌았으면 완료로 받지 않음). 사람은 표의 마지막 행만 본다.

| 일어난 일 | 자동으로 붙는 사람 (순서) | 무엇을 보나 |
|---|---|---|
| **도구가 산출물을 냄**(예: pdf2md 변환 결과) | `data-engineer` → `contract-auditor` → `ux-manager` | 수지 대사·표본·분포·규약 / 설계 §4·§6 계약과 어긋나는가 / 운영자가 `pmodel show` 로 볼 때 혼란스러운 이름·단위·메시지 |
| 도구·spine **코드**가 바뀜 | `test-engineer` → `/smoke-and-repro` → `data-engineer` | 시험 갱신·음성 대조 / 재현성·상한 / 산출 재검 |
| **실제 원천에 도구를 돌림**(수 시간~수일 걸리는 데이터 작업, 철학 원칙 10 — D2-0093) | 구현자 → `data-engineer`(단계마다) — 순서 고정: **합성 fixture(모든 분기) → 실제 원천 1개 `--sample`(파일럿 표준 모드, 설계 §2.3 규칙 9) → 전체** | 각 단계 postcheck·수지 대사 통과 뒤에만 다음 단계 / 파일럿의 소요·메모리 외삽값 기록, 전체가 예상의 2배를 넘으면 멈추고 원인 조사 / **고침은 묶어서 한 번에** — 결함 하나마다 전량 재실행하지 않고, 모은 고침을 파일럿으로 확인한 뒤 전체를 한 번 / 실패(메모리 부족·시간 초과)도 측정으로 기록, 실행 중 설정 변경 금지 |
| **선언**(types·tool.toml 계약 절·레시피·config 키)이 바뀜 | `contract-auditor` → 영향받는 구현자 통지 → (사용자 문서에 닿으면) `ux-manager` | 정합·폐포 검사 |
| **사용자 문서·CLI 문구·오류 메시지**가 바뀜 | `ux-manager` | 처음 보는 사람이 따라갈 수 있나 |
| 시험·검사 **FAIL** | 그것을 만든 담당자(되돌림 ≤3회) | |
| **사람이 정할 값**이 드러남 | `researcher` → 사람 | 후보·선행 연구·추천 |
| **원천 데이터** 반입 | `data-engineer` | census·스텁·NFC·권리 미기재 |
| **단계 완료** | `/smoke-and-repro` → `ux-manager`(재현성) → `/audit-docs` | 깨끗한 clone 으로 같은 값 |
| 외부 검토·자체 점검 결과 | `contract-auditor` | 반영 여부 전수 |
| 조율자 보고 | **사람** | 통과/남은 것/**사람이 정할 것(추천)**/다음 명령 |

호출 수단: `Task` 가 있는 에이전트(project-manager·contract-designer·tool-builder)는 직접 부르고, 없는 에이전트(spine-builder·test-engineer·data-engineer·contract-auditor·ux-manager·researcher)는 **보고에 「검사 요청」을 적어** 조율자가 띄운다. 깊이 3 상한은 유지한다.

## 2. 협업 규약 — v1 그대로

- **파일이 먼저, 호출은 제한적.** 에이전트도 파이프라인처럼 산출물(문서·manifest·장부)로 협업한다. 각 에이전트는 cold start 라 남기지 않은 것은 없는 것과 같다.
- 호출 깊이 3 이하: `project-manager → tool-builder → data-engineer`, `project-manager → contract-designer → contract-auditor`. 검증자는 사슬의 끝(누구도 부르지 않고, 고치라고 시키지 않는다). `contract-designer` 는 구현자를 부르지 않는다(사람이 선언을 볼 기회).
- 되돌림 회차 상한 3 — 세 번째는 설계·계약 문제로 승격해 사람에게.
- subagent 는 사람에게 물을 수 없다 → 「통과 못 하면 어떻게 보고하는가」가 모든 정의의 마지막이다.
- 계약 수정 금지 3층: 정의의 권한 표 → 검사기(계약 테스트·outdated 게이트) → git diff. 위반 사례가 나오면 hooks 로 4층.
- 모델 등급은 검증층에서 내리지 않는다(검증이 단순하지 않다).
- 검증의 기준은 **철학 원칙 1~10**(`docs/overview/philosophy.md` §1 — 원칙 9 「모델 생성은 검증 가능한 조건 아래에서」 D2-0092, 원칙 10 「자체 검증 → 파일럿 → 전체 → 교차 정합성」 D2-0093)과 설계 §2 조건·규칙, D2 결정이다. 원칙 10 은 도구 구현뿐 아니라 **이 팀의 작업 절차**에도 적용된다(위 트리거 표의 「실제 원천에 도구를 돌림」 행).

## 3. 사람과의 소통 규칙 (2026-10-15 사람 지시)

조율자의 보고와 모든 제안은 **방향·기준 수준**만 사람에게 올린다. 세부 구현·내부 상태는 에이전트가 정하고 장부에 적는다. 변수는 기호가 아니라 뜻으로 부르고, 질문에는 반드시 추천과 이유를 붙인다. 사람이 관리하는 변수의 정본은 `recipes/police/config.yaml` 이다.

## 4. 착수 순서 (P0)

| | 무엇 | 누구 |
|---|---|---|
| 1 | v1 `dsm_core/{gates,artifacts,decisions,retry,verify,preflight}.py` 정독 → 가져올 것/버릴 것 메모 | spine-builder |
| 2 | `types.toml` v1(13개 타입, checks·requires) + `tool.toml` 스키마 + 계약 테스트 골격 선언 | contract-designer → contract-auditor |
| 3 | spine 세로 한 줄 필수분(타입·manifest·승격·봉인(final_aux·final_heldout) 토큰·철회 차단·실행기 local) | spine-builder + test-engineer(계약 테스트·smoke·재현성) |
| 4 | ingest(법령·판례·행정규칙 JSON 어댑터, Markdown 방언 v1) → `pbench holdout --ids-only` | tool-builder ×2 + test-engineer (병렬) → data-engineer |
| 5 | 사용자 시나리오 0~2단계를 운영자 눈으로 | ux-manager |

각 단계 뒤 `contract-auditor`, 4 뒤 `data-engineer`. 이 순서를 굴리는 것이 `project-manager` 의 첫 임무다.

**모든 데이터 도구 회차의 공통 순서**(철학 원칙 10, D2-0093): ① 합성 fixture(모든 분기 경로를 한 번씩 지나게) → ② 실제 원천 1개를 파일럿 표준 모드(`--sample`/`--limit`, 설계 §2.3 규칙 9)로 끝까지 — postcheck·수지 대사 통과, 소요·메모리 외삽 기록 → ③ 전체. ②에서 나온 결함은 **모아서 한 번에** 고치고 ②를 다시 통과한 뒤 ③ 으로 간다(결함마다 전체를 다시 돌리지 않음). 4 의 ingest 도 이 순서를 따른다. 표본 옵션이 아직 없는 도구(지금 전부 — ingest 는 계약 판 7 안건)는 ② 를 「가장 작은 실제 원천 1개 전체 실행」으로 대신하고, 그 소요·메모리를 외삽 근거로 기록한다.

## 5. v1 에서 가져오지 않은 것
- `SP*/PRD.md`·`stage.yaml`·`contracts/*.yaml` 체계(v2 는 types.toml·tool.toml·recipes 로 대체).
- 상태 전이(SUCCESS→STALE)·이월·공용 계약에 기대는 지시(D2-0048 과 충돌).
- `project_*` 메모리(v1 고유 사실). `feedback_*` 교훈만 이식했고 머리에 「v1 에서 이식」 표식을 달았다.
