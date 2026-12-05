# spine (`packages/pmodel-core`) — 설계 메모

> 작성 2026-10-15, spine-builder. 범위: §1~§4 = P0 「ingest 구현」의 0단계 전제인 **최소분**(manifest·content_id·derivation_key, 경로 설정, 오프라인 env, 타입 사전 로더, 판 규약)과 규칙 판 7 의 spine 요구.
> **§5(2026-10-22, contract-designer — P0 spine 회차 S1 계약)** = 나머지 P0 몫: 실행기(local·ssh)·run 디렉터리·재개·표본 실행 공통 규약·쓰기 규약, 승격 사건·별칭·철회(네 경로 차단), gate_eval(3값·frozen), 봉인 평가 접근 장부, 권리 행위 검사(판 7 재사용), 결정 장부, `pmodel index`, `${art:}` 해석기, CLI 일곱 명령, outdated 게이트, pydantic → tool.toml 생성 — 모듈 배치표 §5.1·수용 시험 §5.14. **manifest.py·keyindex.py·규칙 판 7·derivation_key 는 그대로**(§5.0). `safe_eval`(식 언어)은 두지 않음(§5.0.1 D9).
> 근거 문서: `docs/design/architecture.md` §2.3·§6.3·§6.6, `docs/guides/repository-layout.md` 「공학 관행」, D2-0031·0043·0044·0046·0048·0053·0059.
> 갱신 2026-10-15(D2-0059 반영, `MANIFEST_RULES_VERSION` 4, 설계 §6.3·§6.6 문구를 따름): resolved_config 머리는 규칙 판·단계·본문의 함수 세 줄뿐·실행 문맥은 `logs/run_context.json`, 본문 닫힌 키 목록, derivation_key 에 `resolved_config_sha256`, 이름 문법 하나로, 장부 이전 판을 장부에 옮겨 적음.
> 갱신 2026-10-16(규칙 판 5, 설계 v2.6 §5.3·§6.3·§6.6): 재실행 머리 `pmodel tool <tool> <command> -c resolved_config.yaml`(stage 인자 없앰), run_context paths origin 꼴 검사, 은퇴 점검 `pmodel_core/retire.py`.
> 갱신 2026-10-16(규칙 판 6, D2-0070·D2-0071 ⑤): resolved_config 본문 필수 키 `parents_in_run`(같은 실행의 parent 를 정체성에), 계보 ⊆ 정체성 교차 검사, 은퇴 = `_retired/` 로 옮기기. ux 점검 m2·m3·m10 문구(색인 조회 이유, 은퇴 점검의 「현재 판」, 다음 행동).
> 갱신 2026-10-16(계약 판 6, D2-0072 ①): R3 에 원천 항목 `origin_model` 추가(있을 때만 옮김, `origin_method = llm_permitted` 와 짝을 로드 때 검사). 은퇴 점검 끝 코드 3 「옮길 것 없음」, 명령 예시 `uv run --offline` 머리.
> 갱신 2026-10-16 밤(ux 재점검, 조율자 결정): 은퇴 점검 끝 코드 **4 「지금 쓰는 산출물」**(status.json 이 가리키면 옮기기 명령 줄 없이 멈춤, `--allow-current` 로만 경고와 함께 통과), `_retired/` 아래 경로 → 끝 코드 3 + 되살리는 명령, 「현재 판」 → 「지금 쓰는 산출물」, `--help` 에 끝 코드 표. R3 `origin_model` 짝 문구(파이썬 `None`·따옴표 제거).
> 갱신 2026-10-19(규칙 판 7, ingest 계약 판 7 — HANDOFF 4b 첫 단계 spine 몸): §4 R4~R9 구현(행위 10개·provenance 9값·`source_inventory`·표본 산출물 판정·`input_is_sample`·`check_run_source`·`run_enable`·`promotion_problems`·`extrapolation_alerts`·`provenance_rule`), types.toml 판 7 선언(§12.1·§12.9). 이름은 §4 표 비고 칸.
> **구현됨 2026-10-23(spine-builder, 게시판 27 세로 한 줄)**: `docs/design/vertical-slice.md` §A11 의 spine 요구 **S1·S2·S3·S4 구현됨**, S5(선택)는 구현 안 함. 자리 — S1 `recipe.sample_upstream`(표시: `attempt_NNN/plan.json`·`pmodel run` 결과의 `sample_inputs`, 화면 줄 「표본 입력: <이름> 의 표본 판」), S2 `spec.ConsumeDecl.many`·`recipe.consume_problems`, S3 `config.Settings.images`·`HostEntry.images`·`executor.Executor.interpreter`, S4 `spec.ConsumeDecl.commands`·`action_for`. 2회차(R4) 구현됨: **S1b**(`recipe._ref_only` — base_key 에서 입력 판·art 참조의 content_id·path 를 뺌, `runner.pilot_alerts` 는 base_key 끼리 짝), **S6**(`config.test_knobs_of`·`promotion_problems`, `resolver.test_knobs_guard` → `input_is_test_artifact`), 「표본 먼저」는 표본 옵션 없는 도구에 내지 않음, 표본 옵션 안내(`recipe.sample_option` — `sample_not_supported` 갈래 `other`, `input_is_sample` 문구의 옵션 이름). UX 점검 R1 몫 구현됨: 도구 오류 범주 environment → 끝 코드 3(`runner._failure`, 사전 점검은 `precheck.json`), status·show 실패 이유에 도구 오류 이름과 recovery 첫 문장(`runner.tool_error`), 사전 점검 통과 뒤 다음 명령이 `--run`·표본 옵션 보존, `show <산출물>` 의 「표본」 표지·status 의 「표본 판 있음」과 표본 사슬 다음 명령(`runner._sample_chain`). 계약 3회차(D2-0194) 몫 구현됨: S7 `pmodel next --stage <단계>`(`runner.stage_target` — 위쪽 단계의 마지막 완료 표본 옵션을 이어 붙임), 사전 점검 실패의 `precheck.json` 분류(환경 범주 → 끝 코드 3 — 전체 실행의 도구 실패는 끝 코드 6 그대로), `--limit` 도움말·「표본 먼저」 알림에 도구 `limit` 설명, `show <산출물>` 의 장부 단위(`cli._ledger_units`). 시험 `packages/pmodel-core/tests/test_vslice_spine.py`.

## 1. v1 에서 가져온 것 / 버린 것 / 이유 (D2-0054, `/port-from-v1`)

읽은 v1 모듈(읽기만 함): `dsm/pipeline/dsm_core/{artifacts,paths,verify,preflight,retry}.py`, `dsm/contracts/retry_policy.yaml`.

### 1.1 가져온 것 (7)

| # | v1 자리 | 가져온 동작 | v2 자리 | 이유 |
|---|---|---|---|---|
| T1 | `artifacts.py:assert_valid` | manifest 를 **쓰는 시점에** 검사하고, 어기면 기록 자체를 남기지 않는다 | `manifest.validate_manifest` 를 `ArtifactWriter.commit` 이 호출 | v1 주석: 「`version: null` 을 심어 두고도 `dsm status` 는 끝까지 정상으로 답했다」. 따로 돌려야 보이는 검사는 아무도 안 돌린다 |
| T2 | `artifacts.py:current_inputs`(「구현도 입력이다」) | 코드가 바뀌면 캐시가 맞지 않아야 한다 | `manifest.tree_digest` → `derivation_key(source_digest=…)` | v1 은 코드가 빠져 있어 run.py 를 고쳐도 「최신」이라 답했다 |
| T3 | `artifacts.py:hash_chain`(기록과 판정의 분리) | 재현에 필요한 사실은 기록하되 판정 근거(키)에는 넣지 않는다 | derivation_key 제외 목록(실행기·호스트·시간·git_sha), manifest 에는 `host`·`created`·`producer.git_sha` 로 기록만 | 동시 실행 상대가 사슬에 들어가 STALE 이 뒤집혔다. 키에 들어가는 것과 기록되는 것을 가른다 |
| T4 | `paths.py:describe` | 지금 **어느 루트를 보고 있는지, 그 값이 어디서 왔는지**(env/설정 파일/기본값)를 보인다 | `config.Settings.origins`, `config.describe()` | 「갈라짐이 위험한 이유는 조용하다는 것」 |
| T5 | `verify.py:compare` | 양쪽에 없는 것은 「같다」가 아니라 「못 쟀다」 | `manifest.verify_dir` 은 manifest 가 없거나 files 가 비면 통과가 아니라 문제로 보고 | 대조 범위가 소리 없이 줄어드는 것을 막는다 |
| T6 | `verify.py` 머리말(exact 와 tolerant 의 분리) | 재현은 허용치 판정과 다른 질문 | deterministic 도구 = content_id 일치(`verify_dir`), 허용 오차 판정은 measures 쪽(이번 범위 밖) | 두 질문을 한 눈금으로 재면 재현이 허용치 안에 숨는다 |
| T7 | `retry.py` 머리말, `retry_policy.yaml` 분류 | 실패 분류(environment·transient·resource·data·fatal)와 「분류 안 되는 실패는 통과시키지 않는다」 | `errors.py` 예외 계층(설계 「공학 관행」: UserError/ConfigError/EnvironmentError/ArtifactError/RetryableError). 이번에는 계층만, 분류기는 실행기와 함께 | 계약이 모르는 실패는 「알려진 공백」이 아니라 「뜻밖의 공백」 |

`preflight.py` 의 동작(「돌기 전에 찾고, 찾은 자리에서 다음 명령을 말한다」, 모르는 kind·키 거부)은 **도구의 precheck**(D2-0048, 도구 안 순수 함수)로 간다. spine 최소분에는 구현하지 않으며 그 원칙 중 「모르는 키 거부」만 `config.py`·`spec.py` 로더에 적용했다.

### 1.2 버린 것 (8)

| # | v1 자리 | 버린 것 | 이유 |
|---|---|---|---|
| D1 | `paths.py` `REPO = Path(__file__).resolve().parents[2]`, `main_worktree()`(git common-dir) | 코드 위치 기준 경로 해석 | worktree 마다 갈라진다. v2 는 **`pmodel.toml` 위치 기준**(+ env 덮기)만 쓴다 |
| D2 | `paths.py` `contracts/paths.yaml`, retention 등급 | 공용 경로 계약 | 공용 계약 금지(설계 §2.3 규칙 2). 기계별 값은 git 밖 `pmodel.toml` 하나 |
| D3 | `artifacts.py` 상태 상수 PENDING…STALE·QUARANTINED·STUB 와 `evaluate()` | manifest 의 `status` 와 상태 전이 | 상태 = 산출물 유무뿐(D2-0048). manifest 에 `status` 필드 없음(§6.3) |
| D4 | `artifacts.py:new_version`/`unique_version`(UTC 초 단위 판 이름) | 시각 기반 디렉터리 이름 | v1 주석(D-0098·D-0489): 같은 시·분·초에 겹쳐 **앞 기록을 덮어썼다**. v2 는 content_id 앞 12자 = 결정적 위치 |
| D5 | `artifacts.py:write_manifest` 의 최종 경로 직접 쓰기 | 비원자적 쓰기 | S4: `_tmp-<uuid>/` 에 쓰고 manifest 를 마지막에, rename. manifest 없는 디렉터리는 없는 것 |
| D6 | `artifacts.py:latest_manifest`·`history` | 「가장 최근」 조회 | `latest` 금지(§6.6). 참조는 `v<N>` 또는 승격 별칭만 |
| D7 | `verify.py:find_policy`(계약을 깊이 3까지 **모양으로** 뒤져 정책 찾기), `axis_values`(잎 이름 일치) | 암묵적 탐색 | 「우연히 같은 이름의 절을 문다」. v2 는 tool.toml `determinism` 선언 하나로 정한다 |
| D8 | `retry.py:degrade`·`backoff_seconds`·`dead`·heartbeat·`concurrency` | 자동 재시도·강등·연쇄 | 루프·자동 재실행 없음(D2-0043·0048). 재시도는 collect 네트워크의 `RetryableError` 만(도구 안), 실행 상태는 실행기 `status` 가 맡는다 |

### 1.3 v1 교훈 (11)

1. `dsm/pipeline/dsm_core/paths.py` 머리말 — 「s04a 가 만든 차단목록을 s02b 가 못 보고, 그것도 조용히 못 본다」 → 경로는 `pmodel.toml` 기준, 출처 표시.
2. `dsm/pipeline/dsm_core/artifacts.py:new_version` 주석(D-0098·D-0489) — 「분 단위라 같은 분에 두 단위를 잇달아 돌리면 뒤 실행의 기록이 앞 실행의 SUCCEEDED 기록을 덮어썼다」 → 시각을 이름에 쓰지 않는다.
3. `artifacts.py:assert_valid` — 「계약 위반은 조용했다」 → 쓰기 시점 검증.
4. `artifacts.py:current_inputs` — 「재현을 약속한 축에 코드가 빠져 있었다」 → 소스 digest.
5. `artifacts.py:hash_chain` — 「3.5주 학습 2주째에 "재실행 필요"라고 답하는 것은 조용한 사고」 → 키 입력은 명시 인자로만.
6. `dsm/.claude/agent-memory/contract-auditor/project_hash_chain_axis.md` — 「`gates.yaml` 주석 한 줄 → 16/17 스테이지가 바뀌었다」, 「선언에 없는 것을 도구가 붙일 수 있다」 → `derivation_key()` 는 **기본값 없는 키워드 인자**만 받는다(빠뜨리면 TypeError).
7. `dsm/pipeline/dsm_core/verify.py:compare` — 「양쪽에 없으면 "같다"가 아니다. 재지 못한 것이다」.
8. `dsm/.claude/agent-memory/stage-builder/feedback-missing-is-not-zero.md` — 「안 잰 0 을 적지 마라」 → 모르는 값은 `null`(알려진 공백), 0 으로 채우지 않는다.
9. `dsm/.claude/agent-memory/contract-auditor/project_preflight_config_axis.md` — 「`needed_by` → `needed_bys` 로 쓰면 조용히 빈 목록」 → `pmodel.toml` 모르는 키 거부, `types.toml` 의 알려진 필드 오타(가까운 이름) 경고.
10. `dsm/pipeline/dsm_core/retry.py` 머리말 — 「분류에 걸리지 않는 실패를 통과시키지 않는다」.
11. `dsm/.claude/agent-memory/stage-builder/feedback-sandbox-not-real-root.md` — 진짜 루트 대신 샌드박스 → 테스트는 `PMODEL_OUTPUT` 를 임시 디렉터리로 돌린다.

fixture: 이번 최소분은 v1 동작(정규화·분할)을 옮기지 않으므로 golden fixture 없음. 결정성은 단위 테스트가 합성 디렉터리로 고정한다.

## 2. 이번 최소분의 구현 설계

| 파일 | 내용 | 의존 |
|---|---|---|
| `src/pmodel_core/manifest.py` | S4 쓰기 규약(`ArtifactWriter`), content_id, files[], params_hash, tree_digest, derivation_key, manifest 검사·읽기·재검증. 머리에 `MANIFEST_RULES_VERSION` | **stdlib 만**(vendored 복사 대상) |
| `src/pmodel_core/config.py` | `pmodel.toml` 탐색·로드, env 덮기, 출처 기록(꼴은 `manifest.check_path_origin`), `offline_env()`. 원천 레지스트리 `load_sources`·`source_entry_params`·`source_review`, 레시피 run 검사 `check_run_outputs`(§4 R1·R3) | stdlib + manifest·spec |
| `src/pmodel_core/spec.py` | `spec/types.toml` 로더(이름·is_a·convert_to·checks·requires, 상속 합집합, 로드 시 참조·순환 검사). `load_tool` — tool.toml 의 `[[produces]]`·`[[consumes]]`·`[adapters]`(선택 산출물·선택 parent, §4 R1·R2) | stdlib |
| `src/pmodel_core/keyindex.py` | 캐시 키 포인터 `output/_index/by-key/<derivation_key hex>` — `record`·`lookup`·`check_pointer`(설계 §6.3·§7) | stdlib + 같은 패키지 manifest(상대 import, vendored 복사 대상) |
| `src/pmodel_core/package_info.py` | MAJOR/MINOR/PATCH + `+<sha>`(`PMODEL_GIT_SHA` → `.git_sha` → `git rev-parse`), dirty 표시 | stdlib |
| `src/pmodel_core/retire.py` | 은퇴 점검(§6.3) — 대상을 parents 로 가리키는 산출물·지금 쓰는 산출물(status.json 이 가리킴) 보고, 옮기거나 지우지 않음(은퇴 = `_retired/` 로 옮기기, 사람). `uv run --offline python -m pmodel_core.retire` | stdlib + manifest·config |
| `src/pmodel_core/errors.py` | 예외 계층 | stdlib |

런타임 의존 1개(상한 10): **pyyaml**(레시피 `recipe.yaml` 판독 — D2-0064 ⑦, 최소 판독기를 복제하면 규칙이 두 곳에 생긴다). 지금 pyyaml 을 쓰는 곳은 계약 시험 `tests/test_repo_recipe.py`(저장소 레시피의 run `outputs` 를 `check_run_outputs` 로 실제 tool.toml·sources.toml 과 맞대어 봄)이고, spine 의 레시피 해석기가 생기면 그것이 쓴다. manifest.py·keyindex.py 는 도구가 복사해 쓰므로 계속 stdlib 만 쓴다. typer·rich·pydantic 은 CLI 가 생길 때 넣는다.
- **오프라인 설치**(`pmodel setup --offline`, wheelhouse)에는 spine 의존인 **pyyaml 휠**(대상 Python·플랫폼에 맞는 것)이 wheelhouse 에 있어야 한다 — 없으면 spine 설치가 네트워크 없이 끝나지 않는다.

### 2.1 설계 범위 안의 결정 (장부 후보)

- **content_id 정확한 바이트 규칙**: 리프 행 = `<NFC 상대경로>\0<size 10진>\0<sha256 hex 소문자>`, 루트 = `sha256("\n".join(행))`, 표기 `merkle:sha256:<hex>`. 정렬은 NFC 경로의 코드포인트 순(= UTF-8 바이트 순). 빈 디렉터리 = `sha256(b"")`. 제외: 최상위 `manifest.json`·`measures.json`·`logs/`, 어디서든 `*.tmp`. 하위 디렉터리의 `manifest.json` 은 내용으로 센다(중첩 산출물을 숨기지 않음). **심볼릭 링크는 거부**(가리키는 곳이 바뀌면 정체성이 조용히 바뀐다). 빈 하위 디렉터리는 정체성에 들어가지 않는다.
- **최종 위치**: `<output_dir>/<tool>/<name>/<content_id hex 앞 12자>/`. 같은 자리에 같은 content_id 의 manifest 가 이미 있으면 새로 쓰지 않고 그것을 돌려준다(멱등). content_id 가 다르면(앞 12자 충돌) 멈춘다. manifest 없는 디렉터리가 그 자리를 막고 있으면 지우지 않고 멈춘다(사람이 본다).
- **version(name:vN)** (되돌림 2회차, `MANIFEST_RULES_VERSION` 3; 4 에서 보강): 이름 디렉터리의 덧붙이기 전용 장부 `<output_dir>/<tool>/<name>/_versions.jsonl`(`{"version", "content_id"}` 한 줄씩)로 매긴다. 번호를 매기기 전에 **장부에 없는 남은 산출물(장부 이전 판·장부 기록 전 중단분)을 장부에 옮겨 적는다**(판 4, D2-0059⑤ — 그래야 옛 판을 은퇴(`_retired/` 로 옮김)하거나 사람이 지워도 번호와 내용의 짝이 남는다; 한 번호가 두 내용에 붙어 있으면 고치지 않고 멈춘다). 같은 content_id 가 장부에 있으면 그 번호(v<N> → 같은 내용), 없으면 장부의 최댓값 + 1 — **지워진 판의 번호를 다른 내용에 다시 주지 않는다**(§6.6 「v<N> 은 불변」). 번호 매기기 ~ rename 은 장부 파일 `flock` 아래에서 한 사람씩 하고, 번호는 manifest 를 쓰기 전에 장부에 먼저 적는다(실패해도 그 번호는 버린다). 깨진 장부 줄은 건너뛰지 않고 멈춘다. version 은 content_id 계산에 들어가지 않는다.
- **규칙 판 5**(ingest 회차 2, 감사 M1·L2·L3, 2026-10-16 반영 — 설계 §5.3·§6.3·§6.6 v2.6): ① 재실행 머리 줄을 `# re-run: pmodel tool <tool> <command> -c resolved_config.yaml`(본문 값)로 바꿨다 — 판 4 의 `pmodel run <stage> --recipe resolved_config.yaml` 은 §5.3 과 모순(`pmodel run` 은 `--recipe` 를 받지 않고, 산출물 하나 다시 만들기는 개발용 `pmodel tool` 의 일). 머리 바이트가 바뀌므로 판을 올렸고, 판 4 산출물은 `read_resolved_config`·`validate_manifest` 가 「규칙 판 4 로 만든 resolved_config」로 따로 보고한다(다시 만들거나 은퇴). ② **`stage` 인자를 없앴다**(`write_resolved_config(dir, *, body)`·`render_resolved_config(*, body)`·`resolved_config_sha256(*, body)`): 머리가 더는 단계 이름을 쓰지 않으므로 남겨 두면 조용히 무시되는 인자가 된다 — 옛 호출(`stage=…`)은 TypeError 로 바로 드러난다(도구의 `_vendor` 재복사 때 호출부도 함께 고친다). `read_resolved_config` 는 `{rules_version, tool, command, body}` 를 돌려준다(`stage` 대신 `command`). ③ 본문 `tool` 은 도구 이름 문법 `[a-z0-9][a-z0-9-]*`, `command` 는 `[a-z0-9][a-z0-9_-]*` — 머리 한 줄의 한 칸에 들어가므로 공백·줄바꿈으로 argv 를 숨겨 넣을 수 없다. 읽을 때 re-run 줄이 본문 tool·command 로 다시 렌더한 줄과 글자까지 같아야 한다(뒤에 `--corpus …`·dotlist 를 덧붙인 줄은 거부).
- **규칙 판 6**(D2-0070, 2026-10-16 — 설계 §6.3·§6.6 문안은 contract-designer 가 반영): **같은 실행의 parents 를 정체성에 넣는다.** 결함: 같은 실행 안의 parent(예: 원천 하나에서 raw → text → qa)가 manifest.parents 에만 있고 정체성(content_id) 밖이라, 같은 내용·다른 parent 인 두 실행이 같은 content_id 에 정착하면 **처음 manifest 가 남아** parents 가 옛 산출물을 가리켰다(감사가 찾은 실제 사례: QA 산출물의 parents.text 가 은퇴 예정 text 를 가리킴). 고침:
  ① resolved_config 본문 **필수** 닫힌 키 `parents_in_run: {<역할>: <content_id>}` — 같은 실행에서 먼저 확정한 parent(역할 → content_id), 없으면 `{}`. 값은 `merkle:sha256:<64 hex>`, 역할은 비지 않은 문자열이고 본문 `role`(자기 역할)과 같으면 거부. 선택 키로 두지 않은 이유: 빠뜨린 도구가 조용히 판 5 의 결함을 되살린다 — 필수면 빠뜨림이 `check_resolved_body` 에서 바로 드러난다. 한 역할에 parent 가 여럿인 경우는 지금 없어(같은 실행의 parent 는 역할마다 하나) 값은 content_id 하나다; 생기면 판을 올려 목록을 받는다.
  ② content_id: resolved_config.yaml 은 산출물 파일이므로 parent 가 다르면 파일 바이트가 달라 content_id 가 갈린다(merkle 바이트 규칙은 그대로). 머리 세 줄 규약도 그대로.
  ③ derivation_key: **본문 digest 경유**(`resolved_config_sha256(body=…)` 가 이미 키에 들어감) — 새 인자를 두지 않는다. 기존 명시 인자 `parents` 도 그대로 둔다(같은 parent 정보가 두 길로 들어가지만 둘 다 결정적이라 해가 없고, `parents` 인자는 resolved_config 를 쓰지 않는 도구의 다른 도구 parent 를 위해 남긴다). 단 parents 가 있는데 `resolved_config_sha256 = None` 이면 `derivation_key` 가 거부한다(parent 가 정체성에 들 자리가 없다).
  ④ **계보 ⊆ 정체성 교차 검사**(`manifest.lineage_problems`, commit·`verify_dir` 가 부르는 `validate_manifest` 안): (a) 본문 `parents_in_run` 의 (역할, content_id) 는 모두 manifest.parents 에 있다 (b) manifest.parents 의 항목은 모두 `parents_in_run[역할]` 이거나 본문 `params` 안 art 참조(§6.6 `{ref, content_id, path}` — `ref` 키와 content_id 를 가진 객체, 깊이 무관)의 content_id 다. 어긋나면 「계보: …」 로 거부하고 산출물을 남기지 않는다. 또 manifest.parents 가 비어 있지 않은데 `resolved_config` 가 null 이면 거부.
  ⑤ 옛 판: 판 5 이하 산출물은 `read_resolved_config`·`validate_manifest` 가 「규칙 판 5 로 만든 resolved_config 다(현재 판 6) — 다시 만들거나 은퇴시킨다」로 따로 보고한다(조사 규칙 그대로). 판 5 키로 적힌 `_index/by-key` 포인터는 판 6 키로 조회될 일이 없다 — derivation_key 에 `manifest_rules_version` 이 들어가 키(=포인터 파일 이름)가 다르고, 같은 내용을 판 6 으로 만들면 머리 첫 줄의 판이 달라 content_id 도 다르다. 그래서 포인터 JSON 에 `rules_version` 을 더하지 않았다(keyindex 포인터 모양 그대로, 시험 `test_rules5_artifact_rejected_and_pointer_not_hit`).
  ⑥ 도구 쪽: vendored `manifest.py` 를 다시 복사하고, 각 역할의 본문에 `parents_in_run` 을 적는다(먼저 확정한 같은 실행 산출물의 역할 → content_id; 첫 산출물은 `{}`). 본문이 바뀌므로 판 5 산출물은 전부 다시 만들어진다(D2-0070 「전량 재생성 뒤 옛 판 은퇴」).
- **paths origin 꼴**(판 5, §6.6): `write_run_context` 는 `paths.<루트>.origin` 을 `check_path_origin` 으로 검사한다 — 닫힌 네 값 `인자`·`env`·`pmodel.toml`·`기본값` 중 하나로 시작하고 뒤는 비거나 공백·`(` 로 시작하는 한 줄(예 `env PMODEL_OUTPUT`·`pmodel.toml (<경로>)`·`기본값(pmodel.toml 옆 output/)`). `paths.<루트>.path` 는 절대경로 문자열. 어기면 run_context 를 쓰지 않고 멈춘다. `config.Settings` 도 생성 시 세 루트의 출처를 같은 함수로 검사한다 — 예전에는 출처 없이 만든 Settings 에서 `describe()` 가 빈 문자열을 냈다(`origins.get(key, "")`), 이제 그 자리에서 ConfigError.
- **은퇴 점검**(§6.3 「판 번호와 은퇴」, 집행 주체 spine): `pmodel_core/retire.py` 의 `retire_check(output_dir, content_id)` 가 `<output>/<도구>/<이름>/<id>/manifest.json` 을 전부 훑어(밑줄 디렉터리 `_tmp-*`·`_partial`·`_index`… 는 건너뜀) 대상 디렉터리·대상을 `parents` 로 가리키는 자식(role)·읽지 못한 manifest 를 돌려준다. **지우지 않는다.** 통과 = 대상이 있고 자식도 읽지 못한 manifest 도 없음 — 읽지 못한 manifest 를 「가리키지 않음」으로 치지 않는다. spine 명령이 생기기 전에는 사람이 옮기기 전에 `uv run --offline python -m pmodel_core.retire <content_id | 산출물 디렉터리> [--output <dir>] [--allow-current]` 로 돌린다. output 루트는 `--output` → 인자가 산출물 디렉터리면 그 세 단계 위(`<output>/<도구>/<이름>/<id>`, pmodel.toml 불필요) → pmodel.toml·`PMODEL_OUTPUT`. 디렉터리는 없고 이름 디렉터리 장부에만 남은 content_id 는 「이미 은퇴됨(장부 vN)」으로 가른다(지운 `<id>` 경로를 주어도 장부에서 앞 12자로 찾음). 끝 코드(`retire.EXIT_CODES`, `--help` 끝에도 같은 표):

  | 끝 코드 | 뜻 |
  |---|---|
  | 0 | 옮겨도 계보가 안 끊김 — 옮기기 명령 줄(`mkdir -p … && mv …`)을 보여 줌, 옮기기는 사람 |
  | 1 | 막힘 — 자식 있음(자식부터; 이미 은퇴한 판을 아직 가리키는 자식 포함)·장부에도 없는 대상·읽지 못한 manifest/장부 |
  | 2 | 입력 오류 — 인자·output 루트를 정할 수 없음(traceback 없이) |
  | 3 | 이미 은퇴됨 — 옮길 것이 없다(장부에만 남은 판, 또는 `<output>/_retired/<도구>/<이름>/<id>` 경로: 「이미 은퇴한 자리다(<경로>) — 옮길 것이 없다. 되살리려면 `mv <경로> <output>/<도구>/<이름>/`」) |
  | 4 | 지금 쓰는 산출물 — 대상을 `_runs/<단계>/<원천>/status.json` 이 가리킴. 「지금 쓰는 산출물이다 — <status.json> 이 가리킴(마지막 실행이 쓰거나 재사용). 옮기지 않는다」, 옮기기 명령 줄 없음. `--allow-current` 를 주면 「경고:」 줄과 함께 0 |

  판정 순서: `_retired/` 경로(3) → 입력 오류(2) → 지금 쓰는 산출물(4, `--allow-current` 가 없을 때) → 통과(0) → 이미 은퇴됨(3) → 막힘(1). 대상이 지금 쓰는 산출물이면서 자식도 있으면 4 가 먼저다 — 「자식부터」를 따르면 지금 쓰는 계보를 통째로 옮기게 되므로(자식 줄은 그대로 보여 준다). `--allow-current` 여도 자식이 있으면 1. ux-manager 재검 [7]·재점검(2026-10-16 밤) 반영. 자식이 있으면 자식부터(잎부터) 은퇴하거나 그대로 둔다. **은퇴 = `<id>/` 를 `<output>/_retired/<도구>/<이름>/` 로 옮기는 것, 최종 삭제는 사람**(설계 §7, D2-0071 ⑤) — `_versions.jsonl` 장부 줄은 이름 디렉터리에 남긴다(번호 보존). 통과 화면은 옮길 명령(`mkdir -p … && mv …`)을 보여 줄 뿐 옮기지 않는다. `_retired/` 는 밑줄 디렉터리라 산출물 훑기(은퇴 점검·`keyindex.lookup`·판 번호 장부 보충)에서 빠진다 — 깊이도 `<output>/_retired/<도구>/<이름>/<id>` 로 한 단계 깊어 `<도구>/<이름>/<id>` 꼴에 맞지 않는다. 옮긴 판은 장부로 「이미 은퇴됨(장부 vN, 옮겨 둔 자리 …)」(끝 코드 3). 대상이 `<output>/_runs/<단계>/<원천>/status.json` 이 가리키는 산출물이면 끝 코드 4(위 표); `--allow-current` 로 통과시킬 때는 대상 아래 「주의: 지금 쓰는 산출물이다 — `_runs/…/status.json` 이 가리킴(마지막 실행이 쓰거나 재사용)」을 남긴다. 자식이 그런 산출물이면 자식 줄 끝에 「(지금 쓰는 산출물 — status.json 이 가리킴)」을 붙인다(ux m3). status.json 의 값 중 끝이 `<도구>/<이름>/<id 12자>` 인 문자열을 끝 세 조각으로 맞추므로 다른 기계의 절대경로여도 같다; 읽지 못한 status.json 은 「참고: status.json 을 읽지 못해 지금 쓰는 산출물인지 모른다」 줄로 알린다(막지 않음). `resumed_from`(부분 산출물)은 parents 가 아니므로 보지 않는다.
- **resolved_config.yaml**(§6.6, D2-0059①, 판 4·5): `write_resolved_config(dir, *, body)`(write-once, `open(…, "x")`) = **고정 머리 세 줄** `# pmodel resolved_config (manifest rules <N>)`·`# re-run: pmodel tool <tool> <command> -c resolved_config.yaml`·`# tool: ["<도구>", "<판>"]`(규칙 판·본문의 함수라 같은 내용이면 같은 바이트) + 키 정렬 JSON 본문(YAML 1.2 의 부분집합, stdlib 만). argv·dotlist·레시피 경로/sha256·pmodel-core 판·호스트·시각은 머리에 쓰지 않는다(판 4 의 stage 인자는 판 5 에서 없앰). 본문 최상위 키는 닫힌 목록(필수 `tool·tool_version·role·command·contract_version·params·params_hash_excludes·parents_in_run`(판 6), 선택 `source_review{source, pending_human_decision, basis}`) — 밖의 키(옛 `re_run_tool`·`origin` 등)는 거부, `params_hash_excludes`(= cache_ignore) 에 적은 키가 `params` 에 남아 있으면 거부(`check_resolved_body`). `read_resolved_config` 는 머리·본문을 다시 읽고 규약 렌더와 바이트가 같은지까지 본다. `validate_manifest` 는 resolved_config 가 null 이 아니면 이것을 부르고, 머리 tool 줄 = producer(tool, tool_version), 본문 contract_version = manifest, `params_hash(본문 params)` = manifest.params_hash 를 교차 확인한다.
- **실행 문맥 = `logs/run_context.json`**(§6.6, D2-0059①): `write_run_context(dir, *, argv, recipe, origin, paths, re_run, dotlist=None, pmodel_core=None, params_ignored=None, started=None, finished=None)`(write-once). 필수 argv(비밀 가림)·`recipe{path, sha256}`|null·`origin`(점 경로 → `tool_default/config/config_local/recipe/dotlist/art/params_file`)·`paths`(`corpus_dir/output_dir/work_dir` → `{path, origin}`)·`re_run`, `host` 는 자동, 선택은 None 이면 적지 않음. `logs/` 는 content_id 밖이라 출력 루트·argv·origin 만 다른 두 실행은 같은 content_id. `이름=값` 꼴에서 이름에 KEY/TOKEN/SECRET/PASSWORD 가 들면 값을 `***` 로 가린다.
- **규칙 판 판별**(auditor A1): `artifact_rules_version(dir)` = resolved_config 머리 첫 줄의 판(판 3 도 같은 첫 줄을 썼다), 머리가 없으면 None(판 1·2). 현재 판과 다르면 `validate_manifest` 가 「규칙 판 N 으로 만든 resolved_config — 현재 규칙으로 판정하지 않는다, 다시 만들거나 은퇴」로 따로 보고한다(규약 위반과 구별). resolved_config 가 null 인 산출물은 판별할 곳이 없다 — manifest 필드(`rules_version`) 추가는 설계 변경이라 보고만 했다.
- **fsync**: 해시를 위해 각 파일을 읽을 때 fsync, manifest 는 `manifest.json.tmp` 에 쓰고 fsync 후 `os.replace`, 디렉터리 fsync 후 rename(D2-0044 「fdatasync 후 rename」).
- **실패 시 `_tmp-<uuid>/` 는 남긴다**: manifest 가 없으니 읽는 쪽에는 없는 것이고, 로그를 사람이 볼 수 있다. 청소는 나중 spine 명령의 몫(자동 삭제 안 함).
- **derivation_key**: canonical JSON(sort_keys, `,`/`:` 구분자, ensure_ascii=False) 의 sha256. 입력 = parents(role, content_id 정렬)·params_hash·**resolved_config_sha256**(판 4)·tool·tool_version·engine·engine_versions·contract_version·source_digest·image_digest·tokenizer_line·chat_line·seed + `MANIFEST_RULES_VERSION`. 전부 **기본값 없는 키워드 인자** — 해당 없음은 `None` 을 명시해야 한다(알려진 공백). 제외: 실행기·호스트·시간·num_workers·git_sha(D2-0031).
- **resolved_config_sha256**(판 4, §6.3 「정체성 입력 ⊆ 캐시 키 입력」, auditor N1): `resolved_config_sha256(body=…)` = 쓸 파일 바이트의 sha256(`sha256:<hex>`). 실행 전(캐시 조회)에 계산되고 쓰인 파일의 sha256 과 같다(시험으로 고정). params 밖 본문 값(예: `source_review.pending_human_decision`)이 바뀌어도 키가 바뀌어 옛 산출을 재사용하지 않는다. cache_ignore 값은 본문에 없으므로(run_context 의 `params_ignored`) 예외가 없다. resolved_config 를 쓰지 않는 도구만 `None`.
- **params_hash**: `None` 값 재귀 제거 후 canonical JSON sha256. 경로·호스트·시간 제외는 호출자(설정 해석기) 몫.
- **tree_digest**(소스 digest): content_id 와 같은 리프 규칙, 단 `__pycache__/`·`*.pyc` 제외, 경로는 기준 디렉터리(호출자가 `pmodel.toml` 위치 등으로 줌) 상대.
- **manifest 검사**: §6.3 필드 전부 필수, 모르는 필드 거부(도구 고유 값은 `measures.json` 으로). rights 키는 설계 §7 권리 레지스트리의 행위 10개(`download·store·train·evaluate·rag_index·serve_output·distribute·serve_passage·cross_border_process·release_weights`)만(2026-10-15 되돌림 1회차로 4→7, `MANIFEST_RULES_VERSION` 2; 판 7 에서 끝 셋을 더해 10 — D2-0102 ⑧·D2-0111 ①), 값은 `deny·poc_only·allow`, 없는 키 = deny 이므로 빠져도 됨. `resolved_config`·`measures` 가 `null` 이 아니면 그 파일이 실제로 있어야 한다. `type` 이 타입 사전에 있는지는 spine(`spec.py`)·계약 테스트가 본다(vendored 파일은 사전을 모름).
- **이름 문법 하나로**(판 4, §6.6, auditor N4): 산출물 이름 = `<name>` 또는 갈래 `<name>.<variant>`(점 하나), 둘 다 `[a-z0-9][a-z0-9-]*` — 슬래시·밑줄·대문자·점 둘 이상 거부(`check_name`). 도구 이름은 갈래 없이 `[a-z0-9][a-z0-9-]*`(`check_tool_name`). 판 3 까지는 `[a-z0-9][a-z0-9._-]*` 조각을 `/` 로 이었다.
- **pmodel.toml**: `PMODEL_CONFIG`(파일 경로) → 현재 디렉터리에서 위로 탐색. 키는 `corpus_dir·output_dir·work_dir·recipe` 만(모르는 키 거부). 상대경로는 **pmodel.toml 이 있는 디렉터리** 기준. `PMODEL_CORPUS/PMODEL_OUTPUT/PMODEL_WORK` 가 있으면 그것이 이긴다. pmodel.toml 이 있고 키가 빠졌으면 그 옆 `corpus/·output/·work/`(출처 「기본값」으로 표시), pmodel.toml 도 env 도 없으면 멈춘다.
- **오프라인 env**: `HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1 TRANSFORMERS_OFFLINE=1 UV_OFFLINE=1 WANDB_MODE=offline`(`.claude/skills/smoke-and-repro` 목록). 바깥 env 값이 `0` 이어도 **덮어쓴다**. 네트워크 단계 해제는 레시피가 할 일(이번 범위 밖).
- **선택 산출물·선택 parent(§4 R1·R2)**: `spec.load_tool(path, registry)` 가 로드 때 세운다 — `optional = true` 와 `when` 은 짝(한쪽만 있으면 문제), `when` 의 키는 `adapter_in` 하나, 그 값은 `[adapters]` 의 목록 키(오타면 가까운 이름), parents 의 키는 `role·from·carries_rights·optional`, `from` 은 같은 도구의 [[produces]]·[[consumes]] 역할. **필수 parent 의 조건 검사**: 산출물 P 가 생기는 어댑터 중 parent 의 역할 R 이 생기지 않는 어댑터가 있으면 문제(P 를 낼 때 parent 가 없게 됨), 언제나 생기는 역할을 `optional` parent 로 두어도 문제(뜻 없는 선택). 판정 대상 파라미터는 `adapter` 하나이고 `[adapters]` 의 어느 목록에도 없는 어댑터는 ValueError(조용히 「생기지 않음」으로 치지 않음). when 목록의 이름이 `[parameters].adapter.enum` 에 없으면 `unregistered` 로 따로 모은다(파라미터 표가 아직 다시 생성되지 않은 알려진 공백일 수 있어 strict 로도 막지 않음 — 2026-10-16 ingest 의 QA 어댑터 이름이 enum 에 없던 공백은 파라미터 표 재생성으로 해소, 지금 `unregistered = {}`). 실행 뒤 `check_produced(params, 생긴 역할)` = 빠진 역할·생기지 않아야 할 역할, `parents_for(role, 역할→content_id)` = manifest parents(선택 parent 는 있으면 적고 없으면 생략, 필수 parent 가 없으면 ValueError). 레시피 해석 때 `config.check_run_outputs(decl, params, outputs, *, recipe, stage, run_id)` = run 의 outputs 키 집합과 생기는 역할 집합의 차이·이름 문법. 위치 셋은 기본값 없이 받아 문구가 「<레시피 파일> stages.<단계> 의 run <id>: …」로 시작하고, 빠진 역할은 「그 run 의 outputs 에 `<역할>: <원천 키의 _→- >-<역할>` 를 적는다」로 꼴까지 적는다(`output_name_hint`, ux m10). 다음 행동 문구(ux m10): `check_produced` 의 어긋남은 사용자가 고칠 값이 아니라 **도구 결함**이라 끝에 `spec.TOOL_DEFECT`(「그 실행의 status.json 과 함께 도구 관리자에게 알린다(저장소 이슈)」), 파라미터 `adapter` 없음은 「sources.toml 의 그 원천 항목에 adapter 를 적는다」, 모르는 어댑터는 등록된 이름을 나열, `pending_human_decision` 없음은 「사람 결정: 권리를 사람이 확정했으면 false, 아니면 true, 근거는 basis 에」.
- **source_entry → 도구 파라미터(§4 R3, 설계 §6.6)**: `config.source_entry_params(reg, key)` = `source`(키)·`adapter`·`inputs`(= location)·`id_fields`(없으면 [])·`rights`(적힌 행위만 — 적히지 않은 행위 = deny 는 읽는 쪽 규칙. 행위 10개(spine `RIGHT_ACTIONS` — 판 7 에서 7개에 serve_passage·cross_border_process·release_weights 를 더함)를 채우지 않는 까닭은 원천 항목의 명시 값과 기본값을 구분해 기록하기 위함이고, resolved_config 의 params.rights 에는 도구 파라미터 모델의 기본값이 deny 를 채워 10개가 모두 보임 — D2-0072 ⑧ 이 D2-0064 ④ 의 옛 근거 「params_hash 를 맞추려고」를 정정) + 있을 때만 같은 이름으로 `attachments·join·origin_method·origin_model·qa_id_fields·out_of_scope_subsets`. origin 은 모두 `recipe`. 돌려주는 값은 사본(레지스트리를 고치지 않음). `load_sources` 는 원천 항목의 닫힌 키 목록(파라미터로 가는 9개 + 행위 10개 + `pending_human_decision·basis` + 기록용 `format·retention·cutoff·license·terms_url·terms_sha256·basis_note`) 밖의 키를 로드 때 문제로 올린다(오타 `qa_id_field` 가 조용히 빠지지 않게). 권리 값 격자 밖·pending_human_decision 빠짐·location 이 비거나 절대경로·`actions` 가 행위 10개(`RIGHT_ACTIONS`)와 다름·`origin_model` 짝 어긋남(`origin_method = llm_permitted` 인데 없음, 그 밖인데 있음, 빈 문자열 — 계약 판 6, D2-0072 ①)도 같은 자리에서.
- **캐시 키 포인터 `_index/by-key`(설계 §6.3·§7)**: 도구 코드가 바뀐 실행(새 derivation_key)이 이미 있는 산출물과 같은 내용을 내면 commit 은 그 자리를 그대로 둔다(manifest 의 derivation_key = 처음 키). manifest 만 훑는 조회는 새 키로 돌 때마다 놓쳐 다시 만든다(회차 2 ux 막힘 (b)). `keyindex.record(output_dir, key, 산출물 디렉터리)` 를 **commit 이 돌려준 자리마다**(이미 있던 같은 내용으로 정착했어도) 부르면 `output/_index/by-key/<key hex>` 에 키 정렬 JSON `{content_id, derivation_key, path}`(path 는 output_dir 기준 상대 `<tool>/<name>/<id12>` — 출력 루트가 달라도 같은 바이트)을 원자적으로(tmp + `os.replace`) 쓴다. `keyindex.lookup(output_dir, key, tool=, name=)` = 포인터 → 못 쓰면 `<tool>/<name>/*/manifest.json` 훑기(찾으면 포인터를 다시 적음). 포인터 적중 조건: 기록된 키 = 묻는 키, 가리키는 자리 = 묻는 도구·이름의 `<content_id 앞 12자>`(이름은 derivation_key 밖이므로 같은 내용이 다른 이름에 있어도 적중 아님), 그 자리에 manifest 가 있고 content_id 가 같음. 어긋나면 예외 없이 무시하고 이유를 돌려준다(은퇴로 디렉터리가 없어진 포인터 포함). `lookup` 의 두 번째 값은 사람 말(ux m2, 도구가 완료 줄에 그대로 찍음): `FOUND_INDEX` 「키 색인(output/_index)에서 찾음」·`FOUND_SCAN` 「산출물 목록을 훑어 찾음 — 색인을 다시 적음(정상)」·`MISS_RETIRED` 「색인이 가리키던 산출물이 은퇴됨 — 새로 만듦」·`MISS_NONE` 「색인·산출물 목록에 없음 — 새로 만듦」, 그 밖의 어긋남은 「색인이 어긋나 무시함(<이유>) — …」. 내용 재해시는 하지 않는다(재사용 전 `verify_dir` 은 호출자, 설계 §2.4 ⑧). `_index` 는 산출물이 아니다 — 지우면 manifest 의 키는 훑기로 되살고, 포인터로만 있던 키는 한 번 다시 만들어 같은 content_id 에 정착한 뒤 다시 적힌다. (이 항목을 들일 때 manifest.py 는 판 5 그대로였다; 판 6 과 m2 문구에서 keyindex.py 가 바뀌었으므로 도구 사본도 다시 복사한다.)
- **types.toml**: 파일이 없거나 비어 있어도 import·로드가 실패하지 않는다(빈 사전 + 문제 목록). `strict=True` 면 문제를 예외로. 타입 표 안의 표(dict) 값은 하위 타입 `<부모>.<자식>` 으로 읽는다(설계 §6.1 `training_jsonl.plain`). checks·requires 는 is_a 사슬을 따라 상속(합집합, 순서 보존). 알려진 필드(`is_a·convert_to·checks·requires`) 이외 키는 `extra` 로 보존하되, 알려진 필드와 가까운 이름(오타 의심)은 문제로 보고한다.

## 3. 도구의 manifest 사용 방식 (조율자 결정, 설계 §2.3 규칙 1)

- 도구는 `packages/pmodel-core/src/pmodel_core/manifest.py` 를 **그대로 복사**해 `tools/<도구>/src/pmodel_<도구>/_vendor/manifest.py` 로 쓴다. **pmodel-core 를 의존성에 넣지 않는다** — 도구는 spine 없이도 실행되어야 하기 때문이다.
- 복사본 머리(파일 첫 줄들, 원본 docstring 위)에 두 줄을 더한다:
  ```
  # vendored from: packages/pmodel-core/src/pmodel_core/manifest.py
  # sha256: <원본 파일 전체의 sha256 hex>
  ```
  나머지 바이트는 원본과 같아야 한다(머리 두 줄을 떼면 원본과 동일).
- 동일성은 **계약 테스트**(packages/pmodel-testing, test-engineer)가 본다: ① 머리의 sha256 = 지금 원본 sha256 ② 머리를 뗀 본문 sha256 = 원본 sha256 ③ 복사본의 `MANIFEST_RULES_VERSION` = 원본 값. 원본을 고치면 모든 복사본을 갱신해야 테스트가 통과한다.
- **사본 두 갈래(적용 — 생성 엔진 이행 단계 2, [`docs/design/generation-engine.md`](../design/generation-engine.md) §E7.1, 감사 GE9)**: 사본의 규칙은 **갈래**마다 다르다.
  1. **파일 사본**(이 절의 `manifest.py`·`keyindex.py`, 다섯 도구의 `_frame.py`·`toolspec.py`): 위 규칙 그대로 — **언제나** 원본(또는 짝 사본)과 같다. 원본을 고치면 모든 복사본을 갱신해야 한다. 시험: `test_contract_vendor.py`·`pmodel_testing.vendor`.
  2. **판 고정 패키지 사본**(`tools/<도구>/src/pmodel_<도구>/_vendor/pmodel_gen/`(생성 엔진 정본 `packages/pmodel-gen`)·`_vendor/pmodel_verify/`(검증기 정본 `packages/pmodel-verify`)): 파일마다 머리 두 줄(`# vendored from:`·`# sha256:`) + 원본 바이트, 사본 폴더에 `VENDORED.json`(`origin`·`version`·`files`·`tree_digest`), 정본 폴더에 **덧붙이기만** 하는 판별 기록 `RELEASES.json`(`{"gc-N": tree_digest}`·`{"vf-N": …}`). 이 갈래는 「언제나 최신 원본과 같음」이 **아니라** 「**자기 판의 `RELEASES.json` 행과 같음**」을 시험한다 — 사본이 정본보다 뒤처져도 실패가 아니고(보고만), 정본을 고치고 판을 안 올리면(또는 행을 안 더하면) 실패한다. 같은 판 이름에 다른 바이트가 있을 수 없다. 시험: `test_contract_gen_vendor.py`·독립 검사기 `pmodel_testing.gen_vendor`. 동기화는 개발 명령 `python -m pmodel_gen.devtools vendor sync --tool <도구> [--package verify]`(소스 작업 명령 — 데이터 산출 단계 실행이 아님).
  도구 독립(도구끼리·도구와 엔진이 서로 import 하지 않음)은 두 갈래 모두 같다. 갈래 1 의 「모든 도구의 사본이 같다」와 갈래 2 의 「그 판 기록과 같다」는 서로 다른 규칙이라 한 문장으로 합치지 않는다.
- `manifest.py` 는 stdlib 만 import 하고 pmodel_core 의 다른 모듈을 import 하지 않는다(복사본이 혼자 돌아야 함). 규칙을 바꾸면 `MANIFEST_RULES_VERSION` 을 올린다 — 이 값은 derivation_key 에 들어가므로 규칙이 바뀌면 캐시가 맞지 않는다.
- **`keyindex.py` 도 같은 방식으로 복사해 쓸 수 있다**(같은 `_vendor/` 에 manifest.py 와 나란히, 머리 두 줄은 `# vendored from: packages/pmodel-core/src/pmodel_core/keyindex.py`). manifest 를 `from .manifest import …` 로 상대 import 하므로 그 자리에서 그대로 돈다. 계약 시험 `pmodel_testing.vendor` 가 `_vendor/keyindex.py` 도 찾아 같은 동일성(①②)과 「옆에 manifest.py 가 있음」을 본다.
- 사용 예:
  ```python
  from pmodel_ingest._vendor import manifest as M
  w = M.ArtifactWriter(output_dir, tool="ingest", name="<산출물 이름>")
  (w.path / "documents").mkdir(); ...            # 내용 쓰기
  rc_sha = M.resolved_config_sha256(body=body)                   # 실행 전(캐시 조회)에 계산
  key = M.derivation_key(..., params_hash=M.params_hash(body["params"]), resolved_config_sha256=rc_sha, ...)
  M.write_resolved_config(w.path, body=body)                      # 머리 세 줄 + 본문(정체성)
  M.write_run_context(w.path, argv=..., recipe=..., origin=..., paths=..., re_run=...,
                      params_ignored={...cache_ignore 값...})      # logs/ (정체성 밖)
  final = w.commit({...§6.3 필드(content_id·files·version·created·host 제외)...})
  # 캐시: 실행 전 `hit, how = K.lookup(output_dir, key, tool="ingest", name=...)`(K = _vendor.keyindex) → 있으면 verify_dir 뒤 재사용,
  # 실행 뒤 `K.record(output_dir, key, final)` — final 이 이미 있던 같은 내용의 자리여도 부른다
  ```

## 4. spine 쪽 요구 — 선언이 먼저 정한 것 (spine-builder 몫, 2026-10-16 구현: R1 `spec.ToolDecl.roles_for`·`check_produced` + `config.check_run_outputs`, R2 `spec.ToolDecl.parents_for`, R3 `config.source_entry_params`)

도구 계약이 spine 의 해석 규칙을 전제한 곳입니다. 선언(tool.toml·recipe.yaml)은 이미 이 모양으로 적혀 있고, spine 이 생길 때 아래대로 해석합니다. 지금은 shim(`pmodel_ingest.cli`)이 같은 규칙을 흉내 냅니다.

| # | 요구 | 근거 선언 | 비고 |
|---|---|---|---|
| R1 | **선택 산출물**: tool.toml `[[produces]]` 의 `optional = true` + `when = { adapter_in = "<[adapters] 의 목록 키>" }` 는 「그 run 의 파라미터 `adapter` 가 그 목록에 들 때만 그 역할의 산출물이 생김」으로 읽습니다. 레시피 해석 때 run 의 `outputs` 키 집합 = 그 run 에서 생기는 역할 집합인지 검사하고(빠지거나 남으면 레시피 오류), `pmodel status` 는 생기지 않는 역할을 「없음(PENDING)」으로 띄우지 않습니다 | `tools/ingest/tool.toml` 의 text·qa `[[produces]]`, `[adapters].produces_text`·`produces_qa`(ingest 계약 판 5, D2-0060·0061) | 데이터가 아니라 어댑터 이름만으로 정해지는 정적 규칙 — 실행 전에 판정 가능 |
| R2 | **선택 parent**: `[[produces]].parents` 항목의 `optional = true` 는 「같은 실행에서 그 역할(`from`)의 산출물이 생겼으면 parent 로 적고, 생기지 않았으면 적지 않음」. 소비자 precheck 는 manifest `parents` 에 그 role 이 있을 때만 그 산출물을 함께 읽어 검사합니다(types.toml `qa.doc_ref_resolves`·`qa.spans_match_doc`·`qa.embedded_context_role` 이 parents 의 role `text` 를 읽음) | qa `[[produces]]` 의 parent `text` | 권리 전파(D2-0039)는 적힌 parent 들의 최솟값 그대로 |
| R3 | **source_entry 의 새 키**: sources.toml 원천 항목의 `origin_method`·`origin_model`(계약 판 6, D2-0072 ① 추가 — `origin_method = llm_permitted` 일 때만, 그때는 필수)·`qa_id_fields`·`out_of_scope_subsets` 를 같은 이름의 도구 파라미터로 옮깁니다(있을 때만). run_context `origin` 은 `recipe`(다른 source_entry 값과 같음) | `recipes/police/recipe.yaml` 머리 주석, sources.toml `aihub_*` 행 | 설계 §6.6 「레시피 단계 배선」에 함께 적음 |

**ingest 계약 판 7 이 정한 spine 요구 — 구현됨(2026-10-19, 4b 첫 단계 spine 몸, manifest 규칙 판 7)**. 문안의 정본은 [`docs/tools/ingest.md`](ingest.md) §12(2026-10-18, 계약 회차 4a). spine·types.toml·sources.toml(머리 `actions`·세 행 `serve_passage`)은 판 7 모양이고, 도구 사본(`_vendor/manifest.py`)·tool.toml·fixture 는 같은 회차의 tool-builder·test-engineer 몫. 단위 시험 `packages/pmodel-core/tests/test_rules7.py`, 저장소 레시피 대조 `test_repo_recipe.py`(R5·R6), 음성 대조 `test_negative_controls.py` 「규칙 판 7」 묶음.

| # | 요구 | 근거(ingest.md) | 비고 |
|---|---|---|---|
| R4 | **권리 행위 10개**: `RIGHT_ACTIONS` 끝에 `serve_passage`·`cross_border_process`·`release_weights`(기본 deny). `MANIFEST_RULES_VERSION` 6 → 7. 옛 manifest(규칙 판 6)는 「규칙 판 판별」(§2)대로 따로 보고 — rights 를 판정하지 않으므로 STALE 판정도 없음, 판 7 전량 재생성으로 은퇴. STALE 정의는 설계 §7 그대로 | §12.7 | **구현됨**: `manifest.RIGHT_ACTIONS`(10)·`MANIFEST_RULES_VERSION = 7`, `config.load_sources` 의 `actions` 대조 문구 「행위 10개」. sources.toml `actions` 10개·`law`·`precedent`·`admrul` 의 `serve_passage = "poc_only"`(D2-0112 ①). 도구 사본(`_vendor/manifest.py` 등)은 tool-builder |
| R5 | **원천 항목 새 키**: `SOURCE_PASSTHROUGH` += `review`·`origin_parts`·`third_party_excerpt`·`register_only_subsets`·`split_index`, 로드 검사(닫힌 목록 값은 types.toml 에서 읽음 — spine 에 원천 이름·분야 말을 두지 않음). `origin_method` ∈ {`llm_permitted`, `llm_assisted`} 인 QA 원천은 `review` 필수, `id_fields`·`qa_id_fields` 의 `field` 에 `[`·`]` 가 있으면 거부하고 점은 겹침 꼴(`<바로 위 부모>.<잎>` 한 번)으로만 받음, `register_only_subsets` 와 `out_of_scope_subsets` 는 겹치지 않음(같은 하위가 둘에 있으면 거부), `split_index.path` 는 그 원천 `location` 의 디렉터리 아래 `_intake/members.tsv` 인지·`sha256` 이 64 hex 인지(바이트 대조는 도구 precheck) — 모두 **레시피 run 이 그 원천을 `source_entry` 로 쓸 때만**(R1 의 어댑터 대조와 같음; run 이 없는 행은 그 어댑터 회차에 채우므로 `test_repo_recipe` 의 strict 로드가 깨지지 않음). `origin_model` 은 앞뒤 공백을 뗀 뒤 비었는지 봄(R3 보강, D2-0075 ⑤), `llm_prohibited` 에는 선택(그 밖은 R3 그대로) | §12.3·§12.6·§12.8 ①⑤ | **구현됨**: `config.SOURCE_PASSTHROUGH`(+5, 닫힌 키 목록 `SOURCE_ENTRY_KEYS` 에 함께), run 단위 검사 `config.check_run_source(decl, reg, key, params, *, recipe, stage, run_id, types=None)` — 닫힌 목록은 `spec.TypeRegistry.enum(<이름>)`(타입들의 `enums` 에서 같은 이름의 목록, 타입마다 다르면 KeyError). 「QA 원천」 = 그 run 이 `review_level` enum 을 가진 타입(또는 그 하위)을 내는 run. `origin_model` 공백·`llm_prohibited` 짝은 로드 때(`config.ORIGIN_MODEL_METHODS`) |
| R5b | **원천 항목 새 키 `meta_index`(ingest 계약 판 8)**: `SOURCE_PASSTHROUGH` += `meta_index`(닫힌 키 목록 `SOURCE_ENTRY_KEYS` 에 함께), 로드 검사는 꼴만 — 표 `{path, sha256, source}` 세 키(그 밖 키 거부), `path` = corpus 상대 POSIX 경로(비지 않은 str, 절대경로·`..` 없음), `sha256` = 64 hex 소문자, `source` = 비지 않은 str. 바이트 대조·`-wal` 검사는 도구 precheck(`meta_index_changed`). 검사 시점은 R5 와 달리 **원천 항목을 읽을 때 모든 행**(run 이 없는 행도 — 지금 이 키를 가진 행은 `kci` 하나). ingest shim 의 사본(`pmodel_ingest.cli.SOURCE_PASSTHROUGH`)·sources.toml 의 `kci.meta_index` 와 **한 커밋**(spine 은 모르는 키를 거부하고, shim 은 사본에 없으면 조용히 빠뜨림) | §13.4 ①·§13.10 | **구현됨(2026-10-27, D2-0236·D2-0237)**: `config.SOURCE_PASSTHROUGH`·`META_INDEX_KEYS`·`_meta_index_problems`(원천 항목 로드 검사 — `path` 의 절대경로·`..` 는 `_relative_path_problem` 으로 거부). 남은 것 없음 |
| R6 | **`enabled_by` 의 실행 값 둘**: `true` = 실행, `"register_only"` = 실행하되 도구 파라미터 `register_only = true` 를 spine 이 넣음(도구 `[parameters]` 에 그 키가 없으면 레시피 오류, 레시피가 그 파라미터를 직접 주면 레시피 오류). 그 밖의 모든 값(`false`·없음·`partial`·`sample` 등) = 건너뜀(지금 규칙 그대로). 직접 지정 실행도 이 값을 넘지 않음. config 의 선별 값 `sample`(prep·mix 몫)을 `cpt_subsample` 로 개명(사람 결정 D2-0112 ④, ingest.md §12.8 ③ — 4b) | §12.8 ③ | **구현됨**: `config.run_enable(decl, value, given, *, enabled_by, recipe, stage, run_id, forced=False) → RunEnable{run, inject, problems, note}`(`value is True` 만 실행 — `1`·`"true"` 는 건너뜀), 도구 파라미터 이름은 `spec.ToolDecl.parameters`. config 개명·설계 §6.6 은 이 회차의 다른 몫 |
| R7 | **표본 산출물 차단**: resolved_config params 에 `sample`(또는 `limit`)이 null 이 아니면 승격 사건을 받지 않고, 소비 도구가 쓸 공용 판정 `is_sample_artifact(manifest, artifact_dir)`(파라미터는 산출물 디렉터리의 resolved_config 본문에서 읽음) 와 공용 오류 `input_is_sample`(class input, exit 2 — 문구는 ingest.md §12.4)를 둠. 외삽 2배 초과 알림(설계 §2.3 규칙 9)은 **공용 이름 규약** `<도구>.extrapolated_full` 과 전체 실행의 `<도구>.wall_seconds`·`<도구>.peak_rss_mb` 를 대조(spine 이 한 도구의 이름에 묶이지 않음). 기준 2배 = 설계 원칙 10(D2-0093), 키 자리는 gates 계약(그 전까지 상수) | §12.4 | **구현됨**: `manifest.is_sample_artifact(manifest, artifact_dir)`(본문 params 를 읽어야 해서 산출물 디렉터리를 함께 받음 — 읽지 못하면 ManifestError, 「표본 아님」으로 치지 않음)·`SAMPLE_PARAM_KEYS`·`INPUT_IS_SAMPLE`(+`_CLASS`·`_EXIT`)·`input_is_sample_message(name)`·`sample_input_problem(manifest, dir, *, consumer_is_sample)`; 승격 거부 `config.promotion_problems(dir)`(승격 사건 모듈이 생기면 그것이 부름), 외삽 대조 `config.extrapolation_alerts(tool, sample_measures, full_measures)`·`EXTRAPOLATION_FACTOR = 2.0`. 표본 실행은 `status.sample.json` — `status.json` 을 덮지 않음(도구 몫) |
| R8 | **resolved_config 본문 선택 키 `source_inventory`** = `{digest, files, bytes, sidecars[{path, sha256}]}` — 원천을 읽는 도구가 셈, spine 은 꼴만 검사. 본문이 derivation_key(resolved_config_sha256)에 들어가므로 키 함수에 인자를 새로 두지 않음(`parents_in_run` 선례) | §12.6 | **구현됨**: `manifest.RESOLVED_OPTIONAL_KEYS` 에 `source_inventory`, 꼴 `SOURCE_INVENTORY_KEYS` — digest = `sha256:<64 hex>`, files·bytes = 0 이상 정수, sidecars[].sha256 = 64 hex(접두 없음, files[] 와 같음)·path 중복 거부(순서는 보지 않음). D2-0075 ③ |
| R9 | **provenance 유도**: `PROVENANCE_CLASSES` += `llm_permitted`·`llm_assisted`·`llm_prohibited`·`unknown`·`machine_noise`·`mixed`. tool.toml `[[produces]]` 의 새 키 `provenance_rule`(`static` 기본 \| `record_origin`)을 `load_tool` 이 받음, `record_origin` 산출물은 manifest 값이 목록 안인지만 봄(옳음은 생산자 postcheck) | §12.2 | **구현됨**: `manifest.PROVENANCE_CLASSES`(9), `spec.PROVENANCE_RULES`·`ProduceDecl.provenance_rule`(모르는 값은 load_tool 문제). pbench 의 K8 거름이 `mixed` 를 기록 단위로 |

## 5. P0 spine 회차 계약 (S1, 2026-10-22 — contract-designer)

> 근거: 계획 P0 표(목표·완료 필수·파일럿 표준 모드), 설계 §2.3·§2.4·§5.3·§6.2·§6.3·§6.6·§7·§8·§9.x·§11, 철학 원칙 4·9·10·11, D2-0030·0031·0034·0039·0041~0048·0053·0093·0127. 이 절은 **구현자(spine-builder)와 시험 작성자(test-engineer)가 동시에 일하는 계약**입니다 — §5.1 모듈 배치표와 §5.14 수용 시험 목록만 보고 따로 일할 수 있게 적습니다. 장부: 설계 범위 결정 D2-0133~0138·D2-0142~0146(S1·S2·S4 되돌림)·D2-0149~0152(2회차 — §5.11.1~§5.11.5), 열린 결정 Q2-101·102·106(잠정 진행 — Q2-103~105 는 연산 예산표에서 나온 것).

### 5.0 불변 조건 — 기존 ingest 산출물을 깨지 않는다

1. **`manifest.py`·`keyindex.py` 는 한 바이트도 바꾸지 않습니다.** ingest 가 `tools/ingest/src/pmodel_ingest/_vendor/` 에 바이트 사본을 들고 있고(`pmodel_testing/vendor.py` 가 동일성 검사), 사본이 바뀌면 ingest 소스 digest 가 바뀌어 `output/ingest/*` 26개가 전부 캐시 미적중이 됩니다. `MANIFEST_RULES_VERSION`(7)·`derivation_key()` 의 인자와 계산·content_id 바이트 규칙·resolved_config 머리·본문 닫힌 키도 그대로입니다. 새 기능은 **모두 새 모듈**에 두고, 기존 모듈은 사본이 없는 것만 고칩니다 — 목록의 정본은 §5.1 「기존 모듈 고침」 하나입니다.
2. 이 계약의 어느 항목도 manifest.py·keyindex.py 를 고칠 필요가 없었습니다 — 새 기록(승격·판정·접근 장부)은 산출물 밖(`output/_registry/`)에, 실행 계획 키(run_key)는 spine 쪽 계산이며 도구의 derivation_key 와 따로입니다(§5.4).
3. 시험 A27(§5.14)이 두 파일의 sha256 을 지금 값으로 고정해 이 조건을 기계로 지킵니다.
4. `tools/ingest/**` 는 고치지 않습니다. ingest 는 이번 회차에 spine 실행 규약(§5.4 「도구 실행 규약」)을 받지 않으며, 지금처럼 도구 단독 명령으로 돕니다 — spine 은 ingest 의 `status.json` 을 읽기만 합니다(자리가 같음, §5.4). ingest 가 규약을 받는 일은 다음 ingest 회차의 몫이고(그때 소스가 바뀌어 26개가 한 번 다시 만들어짐 — 내용은 같은 content_id), §5.17 「영향받는 도구」에 적습니다. **운영자가 알 것**: ingest 처럼 규약 전인 도구의 단계는 `pmodel status` 가 「끝남(도구 단독 실행)」까지만 보이고 **낡았는지(코드·설정·원천이 바뀌었는지)는 판정하지 못합니다** — 그 도구를 다시 돌려 「캐시 미적중」으로 확인합니다.

### 5.0.1 v1 에서 더 읽은 것 (`/port-from-v1`, §1 에 이어) — 가져온 것 5 / 버린 것 5

읽은 v1 모듈(읽기만): `dsm/pipeline/dsm_core/{gates,decisions,retry}.py`(§1 에서 `artifacts·verify·preflight·retry` 머리는 이미 읽음).

| # | v1 자리 | 가져온 동작 | v2 자리 | 이유 |
|---|---|---|---|---|
| T8 | `gates.py` 머리 「규칙의 적용은 자동, 규칙의 변경은 사람」 | 사전 등록된 기준의 적용은 기계, 바꾸려면 결정 기록 | `gates.py`(frozen + `gate_change` 결정) | 사람이 결과를 보고 판정하면 사후 합리화 |
| T9 | `gates.evaluate_gate` 「INDETERMINATE 를 먼저」·`KeyError → 미측정 변수` | 판정 불가 조건을 PASS/FAIL 보다 먼저 보고, 측정값이 없으면 0 이 아니라 INDETERMINATE | `gates.evaluate` 판정 순서(§5.6) | 「안 잰 0」 사고(§1.3 교훈 8) |
| T10 | `gates.safe_eval` 의 M1 주석(미지원 비교 연산자가 조용히 False) | 모르는 연산자·키는 로드 때 거부 | `gates.load_gates` 닫힌 키·연산자 | 「버그가 정당한 게이트 실패로 위장」 |
| T11 | `gates.resolve` 의 평평한 이름(점 표기 중첩 폐기) | 게이트 id 는 평평, 종류(kind)는 선언 | gates.toml `[gates.<id>]` 한 층 | 해석 코드 없는 중첩 표기로 5개 스테이지가 몇 주 판정 불가였음 |
| T12 | `decisions.py` 「쓰기는 자유롭게, 검사는 로드할 때마다」·필수 필드·모르는 필드 거부·supersedes 실재 | 결정 장부는 로드마다 전수 검사 | `decisions.load` | 손으로 쓰자 곧 중복·결번 |

| # | v1 자리 | 버린 것 | 이유 |
|---|---|---|---|
| D9 | `gates.py` 식 언어(`safe_eval`, `indeterminate_when` 식) | 문자열 식 평가 | 게이트 한 개 = measure 하나·연산자 하나·기준 참조 하나로 구조화(§5.6). 식 해석기가 없으면 원격 실행 경로·조용한 False 가 함께 없어짐 |
| D10 | `gates.py` `MeasurementConflict`·`merge_measured`(같은 변수를 여럿이 보고) | 측정값 병합 규약 | v2 는 산출물마다 measures.json 하나 — 병합할 일이 없음 |
| D11 | `gates.py` CHECKLIST·MONITOR 종류 | 사람 확인 목록·감시 종류 | 사람 확인은 `pmodel decide`/`label`, 감시는 advisory 게이트·실행기 알림 |
| D12 | `decisions.next_id`(D-NNNN 순번, 결번 검사) | 순번 결정 번호 | 실행 중 결정은 내용에서 파생한 id `R-<8 hex>`(§5.9) — 여러 기관·여러 기계에서 순번이 갈라지지 않음 |
| D13 | `retry.py` RETRY·DEGRADE_AND_RETRY·QUARANTINE | 자동 재시도·강등 | 루프 없음(D2-0043·0048). 실패 분류는 도구 `[errors].<이름>.class` 를 읽어 보여 줄 뿐(§5.4 「실패 분류」) |

v1 교훈(한 줄씩): `gates.py:evaluate_gate` 「on_fail: NOTIFY 를 평가기가 읽지 않아 알림 규칙이 FAIL 이 됐다 — 계약에 자리는 있으나 읽는 코드가 없는 키」 → gates.toml 의 모든 키는 로더가 읽고, 모르는 키는 거부. `gates.py:_adr_exists` 「결정 기록을 못 읽으면 있다고 하지 않는다」 → frozen 결정 확인 실패 = 판정하지 않음. `decisions.py` 머리 「이 파일은 논문 재현성 부록에 그대로 실린다」 → 장부 줄은 지우지 않음(덧붙이기만).

**선행 사례(원칙 11, 한 단락 — spine 은 연구 기여가 아님)**: 내용 주소 캐시와 실행 캐시는 DVC run-cache·Flyte·Dagster 의 캐시 키와 같은 계열이고, 승격 별칭은 MLflow 가 고정 stage 를 alias 로 바꾼 RFC #10336 의 결론을 따랐습니다(`docs/research/2026-10-14_design-review.md` ③ 교훈 1·3). 실행기 인터페이스 다섯은 NeMo Evaluator 의 실행기 ABC, 도구 선언 스캔은 Nemotron `step.toml` 의 파일 스캔을 따랐습니다(`docs/research/2026-10-15_sw-design-nemo-olmo.md` SD-04·§46). **3값 판정·frozen 임계·결정 장부·봉인 평가 접근 장부·「다음 할 일」(`next`)은 조사한 15개 저장소와 MLflow·Dagster 어디에도 없었습니다**(같은 두 문서) — 그래서 이 부분은 선례 없이 v1 교훈에서 지었습니다.

### 5.1 모듈 배치표 (구현자·시험 작성자 공용)

모두 `packages/pmodel-core/src/pmodel_core/` 아래. 「사본 가능」 = stdlib(+ 같은 패키지의 `manifest`)만 import 하는 모듈 — 도구가 manifest.py 처럼 `_vendor/` 에 바이트 사본으로 둘 수 있고(§3 규약 그대로, 계약 시험 `pmodel_testing.vendor` 가 대상을 넓힘), **이번 회차에는 어느 도구도 사본을 만들지 않습니다**(stub 도구는 시험 fixture 라 `pmodel_core` 를 직접 import — §5.13). 줄 예산은 §5.15 의 상한을 지키기 위한 안내입니다(넘으면 줄이고, 줄일 수 없으면 조율자에게).

| 파일(새) | 공개 함수·클래스(시그니처) | 예외 → 끝 코드 | 의존 | 줄 예산(2026-10-22 S2 실측으로 다시 나눔 — 이 줄 수를 넘기지 않음, §5.15) |
|---|---|---|---|---|
| `outdated.py` | `RULES_FILE = "outdated.toml"`(레시피 디렉터리), `Rule(scope, path, kind, new, old, since, how)` — kind ∈ `removed·renamed·value_renamed`, `load_rules(recipe_dir) -> tuple[Rule, ...]`(파일 모양 검사 — 모르는 키 거부, 파일이 없으면 빈 표), `RULES: tuple[Rule, ...] = ()`(spine 이 직접 갖는 규칙 — 분야 중립 키만, 지금 없음), `check(doc: Mapping, *, scope: str, where: str, rules: tuple[Rule, ...]) -> list[Problem]`, `assert_current(doc, *, scope, where, rules) -> None` | `OutdatedKeyError(ConfigError)` → 2 | stdlib | 96 |
| `recipe.py` | `load_bundle(settings: Settings, *, recipe: str \| None = None) -> RecipeBundle`(outdated → 병합 → 스키마 → 폐포 검사 순), `merge_config(base: Mapping, local: Mapping) -> tuple[dict, dict[str, str]]`(값, 점 경로 → `config`\|`config_local`), `cfg_get(cfg: Mapping, dotted: str) -> Any`, `plan_stage(bundle, stage: str, *, sample: dict \| None, limit: int \| None, run_ids: list[str] \| None, accept_risk: str \| None) -> list[RunPlan]`, `run_key(components: Mapping) -> str`. 자료형 `RecipeBundle{root, recipe_dir, config, config_origin, recipe, sources, gates, types, tools}`, `RunPlan{stage, run_id, tool, command, params, origin, source_review, outputs, inputs, run_key, base_key, components, executor, kind, sealed_tier, alerts}` | `RecipeError(ConfigError)` → 2 | stdlib + pyyaml + config·spec·outdated·resolver·rights·gates | 345 |
| `resolver.py` | `parse_ref(s: str) -> ArtRef`(`art://<도구>/<이름>@<별칭>`), `resolve(output_dir, ref: str, *, consumer_is_sample: bool, accept_risk: Decision \| None, stage: str \| None = None, action: str = "resolve") -> Resolved{ref, content_id, path, manifest}`(action ∈ `resolve·report·serve` — §5.5), `resolve_field(output_dir, expr: str, **kw) -> Any`(`${art:<ref>,<field>}`), `art_param(r: Resolved, output_dir) -> dict`(`{ref, content_id, path}` — path 는 `<output>/…` 꼴) | `RefError(UserError)` → 2(`ref_invalid`) 또는 7(`ref_unresolved`·`input_is_sample`), `UpstreamRevoked(UserError)` → 1 | stdlib + manifest·registry·decisions | 163 |
| `executor.py` | `Job{argv, env, cwd, run_dir, attempt_dir}`, `Handle`, 인터페이스 `Executor`(`submit(job) -> Handle`·`status(h) -> {state, rc}`·`log_path(h) -> Path`·`cancel(h) -> None`·정적 `detect(run_dir) -> Detected`), **완료 판정 함수 하나** `attempt_complete(output_dir, attempt_dir, *, include_retired: bool = False) -> bool`(§5.4 「완료 판정」 — runner·sealed·status 가 모두 이것만 부름; precheck-only attempt 는 False; plan.json·status 파일을 읽지 못하면 `RunRecordUnreadable`(문제 코드 `run_record_invalid`, 끝 코드 2 — 그 파일) — 잡는 예외는 OSError·ValueError 만), 구현 `LocalExecutor`·`SshExecutor(host: HostEntry)`, `choose(bundle, stage) -> Executor`, `new_attempt(run_dir) -> Path`, `run_lock(run_dir) -> ContextManager` | `ExecutorUnavailable(EnvironmentError)` → 3, `AlreadyRunning(PmodelError)` → 4 | stdlib + config | 308 |
| `partial.py` (사본 가능) | `CLAIM_TIMEOUT_S = 1800`, `Partial(output_dir, derivation_key, stage)`: `.claim(name, sig) -> None`·`.done(name, sig, verify=None) -> dict \| None`·`.complete(name, sig, body, files) -> dict`·`.fail(name, sig, error) -> None`, `resumed_from(p: Partial) -> str \| None`, `cleanup(output_dir, derivation_key) -> bool`(§5.4 쓰기 규약 「정리」) | `ClaimedElsewhere(RuntimeError)`(도구가 끝 코드를 정함) | stdlib | 119 |
| `registry.py` | `append(output_dir, ledger: str, record: Mapping) -> str`(event_id), `read(output_dir, ledger) -> list[dict]`, `promote(output_dir, *, artifact_dir, alias, scope, outcome, gate_eval_ids, decision_id, actor, accept_risk=None, recipe_dir=None, gate_versions=None, carries_rights=None, stage=None) -> str`(뒤 넷 = 결정 확인·지금 gate_version 대조·권리 상승 검사의 parent 선별·사건 기록용), `revoke(output_dir, *, content_id, decision_id, reason, actor, recipe_dir=None) -> str`, `alias_target(output_dir, tool, name, alias, scope=None) -> str \| None`, `revoked_ancestors(output_dir, content_id) -> list[Revoked]`, `guard(output_dir, content_ids, *, action: str, accept_risk: Decision \| None, stage: str \| None = None, record: bool = True) -> list[Problem]`(record = accept_risk_used 사건을 남길지 — 사전 검사는 False), `promotion_problems(output_dir, *, artifact_dir, alias, outcome=None, gate_eval_ids=(), actor="decide", accept_risk=None, gate_versions=None, carries_rights=None, stage=None) -> list[str]`(promote 와 같은 거부 사유, 쓰기 없음)(action ∈ `resolve·promote·report·serve`), `write_aliases(output_dir, tool, name) -> None`(파생 `_aliases.json`), `forget_index(output_dir=None) -> None`(프로세스 수명 계보 색인·장부 메모 버림 — 도구를 기다린 직후) | `RegistryError(ArtifactError)` → 2, `PromotionRefused(UserError)` → 1 | stdlib + manifest·config·decisions | 434 |
| `decisions.py` | `LEDGER = "ledger/decisions.jsonl"`, `KINDS`, `load(recipe_dir) -> list[Decision]`(전수 검사), `get(recipe_dir, decision_id) -> Decision`, `record(recipe_dir, *, kind, decision, evidence, approved_by, refs, supersedes=None) -> Decision` | `DecisionError(ConfigError)` → 2 | stdlib | 140 |
| `gates.py` | `PASS·FAIL·INDETERMINATE`, `GATE_RULES_VERSION = 1`, `load_gates(path, *, config, recipe, tools) -> GateSet`(폐포 검사 포함), `active_for(gates, stage, role, *, config) -> list[Gate]`, `gate_version(gate, threshold, n_min) -> str`, `evaluate(gate, measures: Mapping, *, config) -> GateResult{gate_id, outcome, value, threshold, reason, gate_version, blocking}`, `record(output_dir, artifact_dir, result) -> str`(gate_evals 장부), `frozen_problems(gates, *, config, decisions) -> list[Problem]` | `GateSpecError(ConfigError)` → 2, `GateFrozenChanged(UserError)` → 1 | stdlib + registry·decisions | 246 |
| `access.py` (사본 가능 — **D2-0428: 아래 tier 이름은 계약, 지금 코드는 `gate_once` — §5.7 ④ 구현 전**) | `ACCESS_FILE = "access.json"`, `TIERS = ("easy","main","final_aux","final_heldout")`, `SEALED = ("final_aux","final_heldout")`, `TOKEN_ENV = "PMODEL_SEALED_TOKEN"`, `read_tier(artifact_dir) -> str \| None`, `verify(output_dir, token: str \| None, *, tier: str, suite_content_id: str) -> None` | `AccessDenied(RuntimeError)`(도구가 `sealed_access_denied` 로 끝 코드 2) | stdlib | 70 |
| `sealed.py` | `issue(output_dir, recipe_dir, *, tier, suite_content_ids, decision_id, stage, run_key, opens_sealed, gates, config, run_dir, precheck_only=False) -> str \| None`(토큰, 비밀 — 뒤 넷 = 단계 선언·frozen 전제(§5.7 ④)·완료 attempt 확인; precheck_only 면 토큰을 내지 않고 None), `consume_report(output_dir, token_hash) -> dict \| None`, `record_query(output_dir, *, tier, suite_content_id, run_key, stage, run_id) -> str`, `access_summary(output_dir) -> dict`, **「이미 엶」 판정 함수 하나** `spent(output_dir, *, tier, suite_content_ids, run_key, run_dir) -> str | None`(소비 사유 또는 None — ① 다른 run_key 로 낸 토큰 발급 사건 ② 같은 run_key 의 `token_used` 사건 ③ 같은 run_key 로 낸 토큰의 `.used` 파일(사건 없음 포함) ④ 같은 run_key 의 완료 attempt(`attempt_complete(…, include_retired=True)`) 중 하나; `issue` 와 runner 의 status·next 가 같이 씀 — §5.7 ③·「이미 연 봉인은 한 길」) | `SealedRefused(UserError)` → 문제 코드대로(§5.11: 결정 없음 1, 단계 불일치·기준 미고정 2, 이미 엶 8) | stdlib + access·registry·decisions·gates | 138 |
| `rights.py` | `effective(r: Mapping) -> dict[str, str]`(빠진 행위 = deny 로 채움), `meet(parents: Iterable[Mapping]) -> dict`(격자 최솟값), `ceiling_problems(child: Mapping, carrying_parents: list[Mapping]) -> list[str]`, `purpose_problems(r: Mapping, *, action: str \| None, purpose: str, where: str) -> list[Problem]` — 행위 목록·값 격자는 `manifest.RIGHT_ACTIONS`·`RIGHT_LEVELS` 를 import(새 목록 없음) | (문제 목록만 돌려줌) | stdlib + manifest | 68 |
| `index.py` | `DB = "_registry/registry.db"`, `INDEX_RULES_VERSION = 1`, `build(output_dir, recipe_dir) -> Path`(임시 파일 뒤 `os.replace`, 쓰는 주체 하나), `dump(db: Path) -> str`(표마다 정렬한 정규 JSON 줄), `digest(db: Path) -> str` | `IndexBuildError(ArtifactError)` → 2 | stdlib(sqlite3) + manifest·registry·decisions | 140 |
| `toolgen.py` | `parameters_table(schema: Mapping) -> dict`(model_json_schema → tool.toml `[parameters]` 표 — 생성 규칙은 ingest `toolspec.py` 머리말과 같음), `schema_of(root, tool_dir) -> dict`(도구 환경의 하위 프로세스로 `params_model.model_json_schema()`), `diff(tool_dir, root) -> list[str]`, `write(tool_dir, root) -> None`(`[parameters]` 블록만 다시 씀) | `ToolSpecError(ConfigError)` → 2 | stdlib | 157 |
| `lines.py` (사본 가능) | `PROBES: tuple[str, ...]`, `PROBE_CATEGORIES`, `semantics(tokenizer_json: Mapping) -> dict`, `tokenizer_line(*, tokenizer_json, special_token_ids: Mapping[str, int], encode: Callable[[str], list[int]]) -> str`, `chat_line(*, template: str, kwargs: Mapping, render_rules_version: int) -> str`, `probe_report(encode) -> list[dict]` | `ValueError` | stdlib | 64 |
| `runner.py` | `run_stage(bundle, stage, *, sample=None, limit=None, run_ids=None, accept_risk=None, open_sealed=None, precheck_only=False, cancel=False, yes=True) -> StageResult`, `run_tool(bundle, tool, command, params, source_review, *, sample, limit, precheck_only) -> StageResult`(개발용 `pmodel tool` — `-c`·dotlist 는 cli 가 풀어 params 로 넘김), `stage_status(bundle, stage) -> StageStatus`, `all_status(bundle) -> list[StageStatus]`, `next_stage(bundle) -> StageStatus \| None`, `pending_decisions(bundle) -> list[DecideItem]`, `apply_decision(bundle, item_id, choice, *, evidence, approved_by, accept_risk=None, revoke=None, reason=None, preregistration=None) -> Decision` | (아래 모듈 예외를 그대로 올림) | 위 전부 | 533 |
| `cli.py` | stdlib argparse 파서(ingest cli 와 같은 방식 — D2-0142), 명령 `run·tool·next·status·decide·show·index`(전부 `--json`), `EXIT_CODES`(§5.11), `main(argv=None) -> int`; `[project.scripts] pmodel = "pmodel_core.cli:main"` | 모든 `PmodelError` 를 §5.11 의 세 줄 문구 + 끝 코드로 | stdlib(argparse) + runner | 305 |

**기존 모듈 고침**(사본 없음 — 판·키에 영향 없음): `config.py` — pmodel.toml 에 `[hosts.<이름>]` 표 허용(닫힌 키 `ssh`·`root`·`python`·`output_dir`·`corpus_dir`·`work_dir`, §5.4), `EXTRAPOLATION_FACTOR` 상수를 지우고 `extrapolation_alerts(tool, sample_measures, full_measures, *, factor: float | None)` 로 config 값(§5.4 「표본 실행」)을 받음(None = config 키가 없어 알림을 끔; 설정값 한 곳, D2-0049). `check_run_outputs(decl, params, outputs, *, command: str | None = None, recipe, stage, run_id)`(§5.1 아래 「명령별 산출 역할」). 이 고침은 그 상수를 문자열로 고정한 기존 음성 대조(`packages/pmodel-core/tests/test_negative_controls.py` 의 「R7 외삽 배수 대조 없음」 항목 — `elif f > EXTRAPOLATION_FACTOR * e:` 줄)를 함께 깨므로, **같은 회차에 test-engineer 가 그 항목의 대상 문자열을 새 줄로 바꿉니다**(시험 수정은 구현자 몫이 아님). `spec.py` — `load_tool` 이 `[[consumes]].action`(행위 10개 중 하나, 선택)·`[run].protocol`(정수, 선택)을 받고, 산출 역할 이름이 status.json 예약 키(§5.4)와 겹치면 문제로 올림. 그리고 **`ToolDecl` 이 spine 이 쓰는 선언을 노출**합니다(지금은 `name·source·produces·consumes(역할만)·adapters·problems·unregistered·parameters` 뿐): `tool_version`·`contract_version`·`determinism`·`seeded`·`entry`·`params_model`·`commands`·`dev_commands`·`cache_ignore`·`source_include`(`[source].include`)·`run_protocol`·`measures`(`[measures].names`)·`errors`(이름 → `{class, exit, recovery}`)·`consume_decls`(새 자료형 `ConsumeDecl{type, role, required, carries_rights, action}` 의 튜플 — 기존 `consumes`(역할 튜플)는 그대로 둠, 기존 호출부 호환). 실행기·run_key·gates 폐포·실패 분류·권리 검사가 이것을 읽습니다. **명령별 산출 역할**: `[[produces]]` 의 선택 키 `commands = ["<명령>", …]`(그 역할을 내는 `[tool].commands` 의 부분집합 — 모르는 명령·빈 목록은 로드 문제)를 받아 `ProduceDecl.commands: tuple[str, ...] | None` 에 두고, **키가 없으면 「모든 명령」**(지금 ingest tool.toml 은 명령이 하나라 바꿀 것 없음). `roles_for(params, command=None)`·`check_produced(params, produced, command=None)`·`config.check_run_outputs(…, command=None)` 은 키워드 `command` 를 받아 그 명령이 내는 역할만 셈(None = 지금처럼 전체 — 기존 호출부 호환). `recipe.plan_stage` 는 단계의 `command` 를 넘김. 같은 명령에서 생기지 않는 역할을 `[[produces]].parents` 의 `from` 으로 가리키면 로드 문제(같은 실행 안의 parent 는 같은 명령의 산출 역할 또는 consumes 역할만). `errors.py` — 위 표의 새 예외는 각 모듈에 두고 errors.py 계층(UserError·ConfigError·EnvironmentError·ArtifactError)을 상속만. `pyproject.toml` — 런타임 의존을 더하지 않음(CLI 는 stdlib argparse — typer·rich 는 넣지 않음, D2-0142; pydantic 도 spine 의존이 아님 — 도구 파라미터 스키마는 `toolgen.schema_of` 가 도구 환경의 하위 프로세스로 얻음, D2-0144), `[project.scripts]`. `pmodel.toml.example` — `[hosts.<이름>]` 예시(값은 자리표시).

**공통 문제 자료형** `Problem{code, message, where, next}` — `code` 는 §5.11 표의 이름, `message`·`where`·`next` 는 철학 원칙 7 의 세 줄(무엇이 없나·어디를 채우나·다음 명령). CLI 가 그대로 찍고 `--json` 에 그대로 넣습니다.

### 5.2 레시피 묶음 — 읽는 순서·outdated 게이트·config 병합

- **찾기**: 저장소 루트 = `pmodel.toml` 이 있는 디렉터리(`config.find_config`). 레시피 = `<루트>/recipes/<pmodel.toml recipe>/`, 도구 = `<루트>/tools/<도구>/tool.toml`(스캔, entry point 쓰지 않음 — D2-0046). 타입 사전 = 패키지의 `spec/types.toml`.
- **YAML 키는 글자만**: recipe.yaml·config 의 키가 문자열이 아니면(따옴표 없는 `on:` → 참·거짓, 숫자 키) 로드 때 `recipe_invalid`(config 는 `config_invalid`)로 거부 — YAML 이 조용히 바꾼 키가 「모르는 키」로도 잡히지 않는 일을 막음(D2-0144 — config 쪽 코드는 `config_invalid`, D2-0145). **모든 제안 명령은 인자를 다 채운 한 줄**(`<…>` 자리표시·`None` 같은 값 없음 표기를 화면에 남기지 않음 — 화면이 실제 단계·항목 이름·결정 번호를 채움; 이 문서의 `<…>` 는 계약 표기). 위험 감수를 결정한 뒤의 승인도 한 줄로 냄(예 `pmodel decide approve-1a2b3c4d --choose approve --accept-risk R-5e6f7a8b --evidence "…" --by "…"`). 같은 알림은 한 실행의 화면에 한 번만.
- **읽는 순서(고정)**: ① 파일마다 `outdated.check`(config.yaml·config.local.yaml·recipe.yaml·sources.toml·gates.toml) — **스키마 검사보다 먼저**, 걸리면 이주 안내와 함께 끝 코드 2 ② `merge_config(config.yaml, config.local.yaml)`: config.local.yaml 의 키는 config.yaml 에 있어야 함(없으면 가까운 이름 제안 — difflib), dict 재귀·list·스칼라 치환, `~키` 삭제는 받지 않음(값 변경만) ③ 단계마다 도구 `spec.load_tool(strict=True)`(recipe 검사가 도구 선언을 쓰므로 먼저) ④ recipe.yaml 스키마(아래 「새 키」 포함) ⑤ sources.toml `config.load_sources(strict=True)` ⑥ gates.toml `gates.load_gates`(폐포 검사, §5.6). 어느 단계에서 멈춰도 결과(첫 문제)는 같은 파일·키를 가리킴.
- **outdated 게이트의 자리 = spine 진입점**(D2-0042·설계 §6.6 「모든 도구 entrypoint 가 이를 먼저 호출」의 해석 — D2-0137 ①): 도구 파라미터는 언제나 spine(`pmodel run`·`pmodel tool`)을 거쳐 들어오거나, 이미 검증된 resolved_config 에서 오므로, **spine 의 모든 진입점**(`run`·`tool`·`next`·`status`·`decide`·`show config`)이 묶음을 읽을 때 outdated 를 먼저 부릅니다. 도구는 사본을 두지 않습니다 — ingest 계약이 이미 이렇게 정했고(`tools/ingest/tool.toml` `[precheck]` 의 `params.outdated` 주석: 「spine 이 도구 호출 전에 적용, 도구 단독 실행에서는 pydantic forbid 가 같은 키를 거부」), 도구에 사본을 두면 ingest 소스가 바뀌어 §5.0 이 깨집니다. `pmodel tool <도구> <명령> -c <resolved_config.yaml>` 은 본문 params 에 `scope = tool:<도구>` 규칙을 적용합니다(옛 산출물을 다시 만들 때 없어진 키를 이주 안내로 알림).
- **outdated 규칙 표의 자리 = 레시피의 `recipes/<레시피>/outdated.toml`**(D2-0143 — spine 코드에 두면 옛 키 이름의 분야 낱말이 spine 의 분야 중립 검사(`pmodel_testing/static.py`)에 걸림, 그리고 키 목록은 그 레시피의 설정 이력). 묶음 로드 ① 이 이 파일을 다른 파일보다 먼저 읽고(이 파일 자신은 outdated 대상이 아님), spine 의 `RULES`(분야 중립 규칙)와 합쳐 적용. 모양은 그 파일 머리 주석. 지금 든 항목(정본은 그 파일): `config` 범위 `rights_law_precedent_admrul` 삭제(D2-0062 ④ — 「권리의 정본은 sources.toml」), `config` 범위 `sources.use.*` 값 `sample` → `cpt_subsample`(D2-0112 ④ — R6 규칙상 다른 값은 조용히 건너뛰므로 옛 값이 남으면 그 원천이 소리 없이 빠짐). resolved_config 본문의 옛 키(`re_run_tool`·`origin`)는 manifest.py 가 이미 거부하므로 여기 두지 않습니다(두 곳 금지). 앞으로 키를 지우거나 이름을 바꾸는 회차는 그 파일에 한 줄을 더하고 shipped 레시피가 통과하는지 시험(A07)으로 확인합니다. `stop_rule.pilot_fraction`(config 주석 「다음 설정 정리 때 지움」)은 지우는 회차에 그 파일로 옮깁니다.
- **recipe.yaml 새 키**(설계 §6.6 「레시피 단계 배선」에 더함 — 그 절은 이 항목을 가리킴):
  - 단계 수준 `kind: report | serve`(선택, 없으면 보통 단계) — 철회 차단의 report·serve 경로(§5.5)를 정하는 표시.
  - 단계 수준 `opens_sealed: final_aux | final_heldout`(선택 — 옛 이름 `gate_once`, D2-0428) — 봉인 tier 를 열 수 있는 단계(§5.7). 한 레시피에서 tier 하나를 여는 단계는 하나뿐이고, **봉인 tier 둘(`final_aux`·`final_heldout`) 모두 `kind: report` 단계만** 엽니다(설계 §7 「final_heldout 은 report 레시피 + 결정 번호」, D2-0428: final_aux 도 같은 규칙). 어기면 로드 오류.
  - run 수준 `consumes: {<역할>: "art://<도구>/<이름>@<별칭>"}` — 도구 `[[consumes]]` 역할에 산출물 참조를 줌. spine 이 해석해 파라미터 `<역할>` 에 `{ref, content_id, path}` 를 넣습니다(도구 pydantic 모델이 그 이름의 필드를 가짐). 키 집합은 그 도구의 필수 consumes 역할 ⊆ 키 ⊆ 모든 consumes 역할.
  - run 수준 `params_from_art: {<파라미터>: "${art:<참조>,<필드>}"}` — 해석기 `${art:}` 의 유일한 자리(값 참조는 구조로, 문자열 치환 없음).
  - `variants`·`seeds`·`extends` 는 설계 §6.6 그대로이고 이번 회차 smoke 범위 밖(구현은 다음 회차 — run 디렉터리 이름 규칙만 §5.4 에 둠).

### 5.3 산출물 참조·`${art:}` 해석기·resolved_config

- **참조 문법**: `art://<도구>/<이름>@<별칭>` — `<도구>`·`<이름>` 은 설계 §6.3 이름 문법(`manifest.check_tool_name`·`check_name`), `<별칭>` 은 `v<N>`(불변, `_versions.jsonl` 장부) 또는 승격 별칭 `approved`·`gate_passed`, 범위가 있으면 `<별칭>:<범위>`(범위 = `[a-z0-9][a-z0-9-]*`, 예 `approved:paper`). **`latest` 와 그 밖의 별칭은 거부**(설계 §6.6). 설계 §7 의 예 `art://police/clean@approved` 처럼 레시피 이름을 앞에 두지 않는 까닭: 이름은 도구마다 유일하고(`output/<도구>/<이름>/`), 레시피 이름은 산출물 정체성과 무관합니다(D2-0134 ①).
- **해석(`resolver.resolve`, 단계 시작 때 한 번)**: ① `v<N>` → 그 이름 디렉터리 `_versions.jsonl` 의 content_id, 승격 별칭 → 승격 장부의 **그 (도구·이름·별칭·범위)에 대한 마지막 promote 사건**(파일 순서 — 산출물 디렉터리의 「가장 최근」을 보지 않음) ② 그 content_id 의 디렉터리 `<output>/<도구>/<이름>/<id 12자>/manifest.json` 이 있고 content_id 가 같음(은퇴해 없으면 「은퇴한 판 — 다시 만들거나 되살림」으로 실패, 내용 재해시는 하지 않음 — `pmodel show --verify` 의 몫) ③ **표본 산출물 거부**: `manifest.sample_input_problem(manifest, dir, consumer_is_sample=…)`(기존 함수) — 소비 실행이 표본이 아니면 `input_is_sample` ④ **철회 차단**: `registry.guard([content_id], action="resolve")` — 그 산출물과 모든 조상(parents 를 끝까지)에 revoke 사건이 있으면 `upstream_revoked`(예외는 §5.5 accept-risk) ⑤ 결과 `{ref, content_id, path}` 를 파라미터에 고정 — `path` 는 **글자 그대로 `<output>/<도구>/<이름>/<id 12자>`**(앞의 `<output>` 은 자리표시 문자열이고 절대경로가 아님, 설계 §6.6 「path 는 `<output>/…` 꼴」 — 그래서 기계·출력 루트가 달라도 resolved_config 바이트와 content_id 가 같음, 도구는 이 자리표시를 자기 출력 루트로 바꿔 읽음) — 도구가 resolved_config 본문에 그대로 적으므로 content_id 가 정체성에 듭니다(기존 `manifest.lineage_problems` 의 art 참조 규칙 그대로).
- **`${art:<참조>,<필드>}`**: 필드 = `content_id` · `path` · manifest 최상위 필드 이름(`type`·`tokenizer_line`·`chat_line`·`provenance_class`·`version` 등 — 닫힌 manifest 필드 목록 안) · `measures.<이름>`(그 산출물 measures.json 의 값; 없거나 null 이면 해석 실패 — 「안 잰 값」을 넣지 않음). 그 밖은 `RefError`. 해석 결과는 값 자체(문자열·수)이고 참조한 산출물의 content_id 는 run_key 성분에 들어갑니다(아래 §5.4) — 도구 파라미터에는 값만 들어가므로, 그 산출물을 parents 에 적을지는 도구의 [[consumes]] 선언이 정합니다(값만 끌어오는 참조는 parent 아님).
- **resolved_config.yaml 은 도구가 씁니다**(manifest.py `write_resolved_config` — 그대로). spine 의 몫은 해석 ②~⑥ 까지이고, ⑦ pydantic 검증과 ⑧ 쓰기는 도구 안에서 일어납니다(spine 은 도구 코드를 import 하지 않음 — 설계 §2.3 규칙 1). 그래서 ① 도구 기본값은 spine 이 넣지 않고(빠진 키 = 도구 기본값, origin `tool_default` 는 도구가 적음), spine 이 넘기는 꾸러미(§5.4 `params.json`)의 `origin` 은 spine 이 넣은 키만 적습니다.
- **`pmodel tool <도구> <명령> -c <resolved_config.yaml>`**: `manifest.read_resolved_config` 로 읽어 본문 `params`·`source_review` 를 그대로 넘김(해석 ②~⑥ 건너뜀). 머리 tool 줄의 도구·명령이 인자와 다르면 거부. 본문 params 안의 art 참조는 다시 해석하지 않고 그 content_id 의 디렉터리가 있는지만 봄(없으면 실패 — 「그 입력이 은퇴했다」).

### 5.4 실행기 — local·ssh, run 디렉터리, 재개, 쓰기 규약, 표본 실행

**run 디렉터리 = `<output>/_runs/<단계>/<run id>/`** (갈래가 있으면 `<run id>.<갈래>`, 개발용 `pmodel tool` 은 `_runs` 밖 `<output>/_dev_runs/<도구>.<명령>/` — 은퇴 점검 `retire.current_runs` 가 `_runs/*/*/status.json` 을 「지금 쓰는 산출물」로 세므로 개발 실행이 거기 섞이지 않게).

| 파일 | 쓰는 주체 | 뜻 |
|---|---|---|
| `.lock` | spine(flock) | 같은 run 을 두 spine 이 동시에 돌리지 않게. 잡혀 있으면 `already_running`(끝 코드 4) |
| `attempt_NNN/plan.json` | spine(write-once) | `{run_key, base_key, components, stage, run_id, tool, command, executor, sample, limit, resume, resumed_attempt}` |
| `attempt_NNN/params.json` | spine(write-once) | 도구에 넘기는 꾸러미 `{bundle_version: 1, params, source_review?, origin, recipe: {path, sha256}, outputs: {역할: 이름}, stage, run_id}` — ingest 의 `--params` 해석기가 이미 `params`·`source_review` 를 읽는 꼴(호환) |
| `attempt_NNN/handle.json` | spine | local `{kind: local, pid, start_time}`(start_time = `/proc/<pid>/stat` 의 시작 시각 — pid 재사용 구별), ssh `{kind: ssh, host, remote_pid, remote_attempt_dir}` |
| `attempt_NNN/stdout.log` | 도구(표준 출력·오류) | 진행률·사람용 줄 |
| `attempt_NNN/rc` | 감싸개(`sh -c '…; echo $? > rc.tmp && mv rc.tmp rc'`) | 도구 끝 코드. spine 이 죽어도 남음 |
| `attempt_NNN/events.jsonl` | spine(덧붙이기) | 한 줄 = `{ts, run_id, tool, step, level, event, fields}`(설계 §7). event ∈ `plan·submit·token_issued·finished·outputs·gate_eval·promoted·decide_queued·alert·rejudged` |
| `status.json` / `status.sample.json` | **도구** | 도구의 결과(아래 「도구 실행 규약」). 표본 실행은 `status.sample.json` — 전체 실행의 것을 덮지 않음(ingest.md §12.4 와 같음) |

- **자리를 run id 로 둔 이유(D2-0133 ②)**: 설계 §7·D2-0043 의 `<recipe_hash>` 대신 레시피 run id 를 씁니다. ① ingest 가 이미 `_runs/register/<원천>/status.json` 에 쓰고(run id = 원천 키), 은퇴 점검 `retire.current_runs` 가 `_runs/*/*/status.json` 을 「지금 쓰는 산출물」로 읽습니다 — 해시 자리면 설정을 바꿀 때마다 옛 run 디렉터리가 남아 옛 산출물이 계속 「지금 쓰는 것」으로 잡힙니다 ② 「같은 명령 = 재개」의 결정성은 디렉터리 이름이 아니라 `plan.json` 의 **run_key** 로 지킵니다(아래). 설계 §7 「실행 기록」 행과 저장소 구성 문서의 `<recipe_hash>` 는 이 항목을 가리키게 고칩니다.
- **run_key**(spine 쪽 실행 계획 키 — 도구의 derivation_key 와 따로, manifest.py 를 쓰지 않음): `sha256(canonical JSON(components))`, components = `{rules: RUN_RULES_VERSION(=1), stage, run_id, tool, tool_version, contract_version, command, source_digest(= manifest.tree_digest(tool.toml [source].include, 루트)), params(spine 이 넘기는 params 에서 tool.toml cache_ignore 키를 뺀 것), inputs({역할: content_id} + params_from_art 가 참조한 content_id)}`(원천 권리는 source_entry 가 params.rights 로 옮기므로 params 안에 이미 있음). 실행기·호스트·경로·시간·env·accept-risk 번호·토큰·게이트는 넣지 않음 — 게이트가 바뀌면 산출물을 다시 만들 일이 아니라 다시 판정할 일이라 run_key 밖에 두고, 판정이 끝났는지는 gate_evals 장부(그 content_id·gate_id·지금 gate_version 의 줄이 있나)로 봄(`plan.json` 은 write-once 그대로). `base_key` = 같은 계산에서 `sample`·`limit` 을 뺀 키(표본 실행과 전체 실행을 짝짓는 데 씀).
- **같은 명령 두 번**(`runner.run_stage` 가 run 마다): `.lock` 을 잡고 → `Executor.detect(run_dir)` 로 attempt 들을 봄(표본 실행과 전체 실행이 한 run 디렉터리를 쓰므로, 아래 2·3 의 「마지막 attempt」는 **지금 run_key 와 같은 run_key 를 가진 attempt 중 마지막**이고, 1 의 살아 있는 프로세스는 run_key 와 무관하게 모든 attempt 에서 봄):
  1. 살아 있는 프로세스(local: pid 살아 있고 start_time 같음, ssh: 원격 `kill -0`) → `already_running`(4).
  2. 마지막 attempt 의 run_key = 지금 run_key 이고 도구 status 가 `completed` 이며 status.json 의 산출 경로마다 manifest 가 읽힘(재해시 없음) → **하위 프로세스를 띄우지 않고** 「이미 끝남(재사용)」 — 새 attempt 를 만들지 않음. 다만 **판정·승격을 마저 함**: 그 산출물에 그 단계 active 게이트마다 지금 gate_version 의 gate_eval 기록이 없으면(spine 이 도구가 끝난 뒤 판정 전에 죽은 경우, 게이트 기준을 바꾼 경우 — local 에서 도구는 spine 과 따로 살아남음) 있는 산출물로 게이트만 판정해 gate_evals 장부에 새 줄을 남기고, 승격 규칙을 다시 적용(그 attempt 의 events 에 `rejudged` 줄을 덧붙임). **예외 — 원천을 읽는 run(`source_entry` 가 있는 run)은 이 지름길을 쓰지 않고 언제나 도구를 띄웁니다**: run_key 에 원천 파일 내용이 없어(spine 이 원천을 훑지 않음) 원천이 바뀌어도 키가 같기 때문 — 도구가 자기 캐시 키(원천 목록 `source_inventory` 가 든 resolved_config)로 재사용 여부를 정합니다(ingest 의 지금 동작과 같음). 그래서 원천 변화로 인한 「낡음」은 `pmodel status` 가 미리 보이지 못하고, 실행 때 도구의 「캐시 미적중」으로 드러납니다.
  3. 마지막 attempt 의 run_key 가 같고 끝나지 않음(rc 없음·rc ≠ 0·status 없음 또는 failed) → 새 attempt `resume = true`, `resumed_attempt = <앞 번호>`. 도구에는 **같은 params** 가 가므로 도구의 derivation_key 가 같고, 도구는 `_partial/<key>/` 의 completed receipt 를 건너뛰어 이어 씁니다(재개 자체는 도구 몫 — 아래 쓰기 규약). 
  4. 그 밖(처음, 또는 run_key 가 다름) → 새 attempt `resume = false`.
  앞 attempt 의 상태를 읽을 때 `status.json` 이 그 attempt 의 `handle.json` 보다 오래됐으면(이전 실행이 남긴 파일) 그 attempt 의 결과로 치지 않음. **실행 규약 전 도구(지금 ingest)** 는 spine 이 띄우지 않으므로 attempt 가 없고 `status.json` 만 있는 run 이 됨 — `pmodel status` 는 이것을 「끝남(도구 단독 실행)」(도구 status 가 completed 일 때)으로 보임(D2-0144).
  attempt 번호 = 있는 최댓값 + 1, `mkdir(exist_ok=False)` 로 만듦(겹치면 다시 셈). 자동 재시도는 없습니다(D2-0043) — 실패하면 멈추고 status·decide 에 올림.
- **완료 판정 = manifest 유무·유효성(어디서나 같음)**: attempt 가 「끝남(완료)」인 것은 그 attempt 의 도구 status(`status.json`/`status.sample.json`, handle.json 보다 새것)가 `completed` 이고 그 안의 산출 경로마다 manifest 가 읽히고 `validate_manifest` 를 통과할 때뿐입니다 — **끝 코드(rc) 0 만으로는 완료가 아님**. 아래 「같은 명령 두 번」 2·3, 봉인 재발급의 「완료 attempt 없음」(§5.7), `stage_status` 의 「끝남」, `pilot_missing`(§5.4 표본 실행), decide 목록의 승인·다시 적용 항목과 도구 단독 실행 판정(`runner.completed_outputs` — §5.11.5, D2-0152) 모두 이 한 규칙(`executor.attempt_complete`)을 씁니다(D2-0145). **예외 하나**: 봉인 1회 판정(§5.7 ③)에서는 산출물을 은퇴한 판도 「끝남」으로 셈(`include_retired=True`) — 끝난 시험을 은퇴하고 다시 여는 길을 막기 위해. 그 밖의 판정은 은퇴한 판을 끝남으로 세지 않음. plan.json·status 파일(그리고 「이미 엶」 판정의 봉인 토큰 파일)을 읽지 못하면 끝났다고도 안 끝났다고도 치지 않고 `run_record_invalid`(끝 코드 2, 그 파일을 가리킴)로 멈춤(D2-0146).
- **`--precheck-only`**(시작 전 검사만): spine 은 attempt 를 만들되 `plan.json` 에 `precheck_only = true` 를 적고, **봉인 토큰을 내지 않으며**(도구는 이 모드에서 `access.verify` 를 부르지 않고 「봉인 확인은 실제 실행 때」만 알림), easy·main 조회로 세지 않고, 게이트·승격을 하지 않습니다. 도구는 이 모드에서 status.json 을 쓰지 않습니다(ingest 선례). 이런 attempt 는 재개·완료·봉인 1회·`pilot_missing` 판정에서 **없는 것으로 침**(「마지막 attempt」를 셀 때 건너뜀). 끝 코드: 도구 rc 0 → 0(「시작 전 검사 통과 — 같은 명령을 `--precheck-only` 없이」), rc 2 → 2(문제 코드 `input_invalid`, 도구가 낸 실패 항목을 그대로), 그 밖 → 6.
- **도구 실행 규약(protocol 1)** — tool.toml `[run].protocol = 1` 을 선언한 도구만 spine 이 띄웁니다. 선언이 없으면 `tool_protocol_missing`(끝 코드 2, 「이 도구는 아직 spine 실행 규약을 받지 않음 — 도구 단독 명령으로 돌린다」). 지금 ingest 는 선언이 없습니다(§5.0 ④).
  - 명령 줄: `<python> -m <entry 의 최상위 패키지> <명령> --params <attempt>/params.json --out <output_dir> --run-dir <run_dir> [--corpus-dir <corpus_dir>] [--precheck-only]`. `<python>` = local 은 spine 과 같은 인터프리터(`sys.executable`), ssh 는 hosts 항목의 `python`.
  - env: 바깥 env + `config.offline_env()`(config `compute.offline` 이 true 이면 모든 도구 실행에 주입하고, 단계가 `compute.network_stages` 에 있고 **그 명령이 도구 tool.toml 의 `[commands.<명령>] network = true` 를 선언했을 때만**(둘 다 — AND, 선언 없음 = 오프라인) 뺌(§5.22 ③). `compute.offline` 이 false 면 주입하지 않음 — 설계 §11 「항상 주입, 네트워크 단계만 해제」의 설정 키) + `PYTHONPATH` 앞에 `<도구 디렉터리>/src`(설치 안 된 도구도 돌게) + `PMODEL_OUTPUT`·`PMODEL_CORPUS`·`PMODEL_WORK`(찾은 루트) + 봉인 실행이면 `PMODEL_SEALED_TOKEN`(§5.7). env 는 run_key·params 어디에도 들지 않음.
  - 도구가 쓰는 `<run_dir>/status.json`(표본이면 `status.sample.json`): `{state: completed|failed, error_type: <tool.toml [errors] 이름> | "precheck" | null, exit_code, <역할>: <산출물 경로>…, cached: {<역할>: bool}, seconds, failures?: [{item, error, message, recovery}], traceback?}` — **산출물 경로는 최상위 키 `<역할>`**(ingest 의 `raw`·`text`·`qa` 와 같은 꼴, `retire.current_runs` 가 최상위 값만 읽음). 그래서 산출 역할 이름은 예약 키 `state·error_type·exit_code·cached·seconds·failures·traceback·sample·message` 와 겹칠 수 없습니다(`spec.load_tool` 이 검사).
  - **산출물 경로 읽기**: spine 은 status.json 의 경로를 **끝 세 조각 `<도구>/<이름>/<id 12자>` 로만** 읽어 이 기계의 출력 루트 아래에서 찾습니다(`retire.current_runs` 와 같은 규칙) — 도구가 절대경로를 적어도(지금 ingest), 원격 실행기에서 원격 루트 경로가 달라도, 출력 루트를 옮겨도 같은 산출물을 가리킵니다. protocol 1 도구는 출력 루트 기준 상대경로 `<도구>/<이름>/<id 12자>` 를 적습니다.
  - 도구 끝 코드: 0 성공, 1 데이터·계약 실패(postcheck 등), 2 precheck·입력·설정 실패, 그 밖 = 분류 안 됨.
  - 완료 판정은 **manifest 유무·유효성만**(설계 §11): spine 은 status.json 의 경로마다 `manifest.read_manifest` + `validate_manifest` 를 부르고(재해시 없음), 실패면 「도구 결함」(`spec.TOOL_DEFECT`).
- **실패 분류**(v1 `retry.py` 교훈 「분류 안 되는 실패를 통과시키지 않는다」, 자동 재시도는 버림): 도구 status.json 의 `error_type` → tool.toml `[errors].<이름>.class`(ingest 가 쓰는 값: input·config·rights·environment·resource·data·contract·human·bug) 와 `recovery` 를 그대로 보여 줌. status.json 이 없거나 `error_type` 이 [errors] 에 없으면 「분류 안 됨 — 도구 결함」(통과로 치지 않음).
- **실행기 고정값(설계 범위 — 사람 값이 아니라 config 에 두지 않음, D2-0145)**: ssh 명령 하나의 제한 시간 `SSH_TIMEOUT_S = 60`, 도구 스키마 하위 프로세스(`toolgen.schema_of`) 제한 120초, local 대기 폴링 1초 간격, cancel 뒤 강제 종료까지 `CANCEL_GRACE_S = 30`, claim 제한 `CLAIM_TIMEOUT_S = 1800`(D2-0044).
- **local 실행기**: `subprocess.Popen(["sh", "-c", 감싸개, "sh", *argv], cwd=루트, env=…, stdout=stdout.log, stderr=STDOUT, start_new_session=True)` → handle.json. `status` = rc 파일이 있으면 `{finished, rc}`, 없고 pid 살아 있으면 `{running}`, 없고 죽었으면 `{interrupted}`. `cancel` = 프로세스 그룹에 SIGTERM(30초 뒤 SIGKILL). spine 은 local 에서 끝날 때까지 기다리고(1초 간격), spine 이 죽어도 도구는 계속 돌며 다음 `pmodel run` 이 `detect` 로 잡습니다.
- **ssh 실행기**(config `compute.external_gpu` 를 읽음 — D2-0127): `external_gpu.enabled = true` 이고 단계가 `external_gpu.stages` 에 있으면 `executor`(지금 `ssh` 만)·`host` 로 고름. `host` 는 pmodel.toml `[hosts.<host>]` 항목의 이름이고 그 항목에 주소·계정·경로가 있습니다(설정 파일에 두지 않음 — config 주석 그대로): `ssh`(목적지 문자열 `user@addr`, ssh argv 의 한 칸), `root`(원격 저장소 루트 절대경로), `python`(원격 인터프리터 절대경로), `output_dir`(원격에서 본 **같은** 출력 루트), 선택 `corpus_dir`·`work_dir`. 없거나 `host = null` 이면 `executor_unavailable`(끝 코드 3, 「pmodel.toml 에 [hosts.<이름>] 를 적거나 config.local.yaml 에서 compute.external_gpu.enabled 를 false 로」).
  - **출력 루트 공유 전제(Q2-102, 잠정)**: 원격과 이 기계가 **같은 출력 디스크**를 봐야 합니다(공유 마운트). 제출 전에 탐침 — attempt 디렉터리에 무작위 이름 파일을 쓰고 `ssh <목적지> test -f <원격 output_dir>/<같은 상대경로>` 가 성공해야 함. 실패하면 `executor_unavailable`(「원격이 이 기계의 출력 디스크를 보지 못함 — 공유 마운트를 확인」). 복사 방식(rsync 로 가져오기·검증)은 외부 자원이 정해진 뒤(Q2-001)로 미룹니다.
  - 제출: `ssh <목적지> -- cd <root> && env <offline env·PYTHONPATH·PMODEL_*> setsid sh -c '<감싸개>' sh <argv(로컬 output_dir 접두를 원격 output_dir 로 바꾼 것)> > <원격 attempt>/stdout.log 2>&1 & echo $!` → 원격 pid 를 handle 에. rc·stdout·status.json 은 공유 디스크라 이 기계에서 바로 읽힘. `status` = rc 파일 → 없으면 `ssh … kill -0 <pid>`. `cancel` = `ssh … kill -TERM -<pid>`. 시험은 가짜 `ssh`(PATH 앞에 둔 셸 스크립트 — 목적지 인자를 버리고 나머지를 이 기계에서 실행)로 합니다(A21).
- **쓰기 규약**(설계 §6.3 S4·§7 「산출물 저장소」, D2-0044 의 옛 이름 `objects/by-key/partial`): ① 최종 자리 = 기존 `manifest.ArtifactWriter`(`_tmp-<uuid>/` → 파일마다 fsync → manifest 마지막 → 디렉터리 fsync → rename) 그대로 — **manifest 없는 최종 디렉터리가 보이는 순간이 없음** ② 캐시 포인터 = 기존 `keyindex.record`(임시 파일 + `os.replace`) 그대로 ③ 부분 산출물 = 새 `partial.py`: `<output>/_partial/<derivation_key hex>/<단계>/` 에 청크 파일을 `<이름>.tmp` 로 쓰고 fsync 뒤 `os.replace`, **receipt 는 그 뒤에** `<이름>.receipt.json`(`{status: started|completed|failed, sig, claim_owner(pid), started_at, finished_at, files}`)을 임시 파일 + `os.replace` 로. `done()` 은 completed receipt 이고 sig 가 같고 files 가 모두 있을 때만(있으면 선택 `verify` 콜백까지) 돌려줌. `claim()` 은 started receipt 를 쓰되, 다른 살아 있는 pid 의 started receipt 가 `CLAIM_TIMEOUT_S`(1800초 — D2-0044 「30분 claim」, 설계 고정값이라 config 에 두지 않음) 안이면 `ClaimedElsewhere`. `resumed_from(p)` = **이번 실행에서 `done()` 이 돌려준(건너뛴) receipt 이름**을 정렬해 `\n` 으로 이은 문자열의 sha256(`sha256:<hex>`), 건너뛴 것이 없으면 None — ingest `register.py` 의 규칙과 같음. 재개한 실행이면 manifest `resumed_from` 에 적음(정체성 밖, 설계 §6.3). ingest 는 자기 `register.Partial` 을 그대로 씁니다(같은 규칙의 앞선 구현 — 바꾸지 않음). **정리**: 그 derivation_key 의 산출물을 모두 commit(그리고 `keyindex.record`)한 **뒤에** 도구가 `partial.cleanup(output_dir, derivation_key) -> bool` 로 `<output>/_partial/<key hex>/` 를 통째로 지움(자기 실행의 부분 산출물이라 D2-0048 과 부딪히지 않음 — spine 은 지우지 않음). 실패·중단한 실행은 지우지 않음(재개 재료). 지우기 실패는 경고 한 줄(산출물은 이미 완성). ingest 는 이 정리를 하지 않으므로 다음 ingest 회차의 일(§5.17).
- **표본 실행 공통 규약(설계 §2.3 규칙 9·§11, D2-0093)**:
  - `pmodel run <단계> --sample <꼴>`, `--limit <N>`(`pmodel tool` 도 같음). **`--sample` 꼴 다섯**(2026-10-29 고침 — ingest 계약 판 9·10, `docs/tools/ingest.md` §14.4·§15.10): `files:<N>` · `fraction:<p>` · `rows:<M>` · `files:<N>,rows:<M>` · `fraction:<p>,rows:<M>` → 도구 파라미터 `sample = {files: N}` · `{fraction: p}` · `{rows_per_file: M}` · `{files: N, rows_per_file: M}` · `{fraction: p, rows_per_file: M}`. 값 꼴: N·M 은 1 이상 정수(앞 0·부호 없음), **p 는 0 < p ≤ 1**(ingest `params.sample_shape` 와 같게 — 옛 문안 0 < p < 1 을 고침), 그 밖(키 둘이 files·fraction, 같은 키 두 번, 모르는 키, 빈 조각)은 `input_invalid`(끝 코드 2, 고친 예 줄 `--sample files:1`). `limit = N` 은 그대로. origin 은 `dotlist`(명령 줄 층 — ingest 와 같음). **도구 `[parameters]` 에 그 키가 없으면 `sample_not_supported`(끝 코드 2)** — 조용히 무시하지 않음. `rows_per_file` 을 받는지는 도구·어댑터의 일(spine 은 `sample` 키가 있으면 넘기고 도구 precheck 가 `param_not_applicable` 로 거름).
  - **도구에 넘기는 명령 줄**: 실행기·`next` 의 다음 명령·「같은 명령」 줄은 `sample` 값을 **한 줄 `--sample <꼴>`** 로 되돌려 씀(키 순서 files|fraction 먼저, rows 나중 — 예 `--sample files:1,rows:2000`). 키마다 `--sample` 을 따로 붙이지 않음(2026-10-29 고침 — `runner._sample_opt` 가 정규형 한 줄을 냄). 안내 글자 `recipe.sample_option` 은 도구 `sample` 이 `rows_per_file` 을 받을 때만 `--sample files:<N>[,rows:<M>]`, 아니면 `--sample files:<N>`(2026-10-29 고침).
  - **실행 끝 줄(공용 이름 규약)**: 표본 run 이 끝나면 run 줄 아래에 cli_ko.toml `[screen.run]` 의 `sample_rows`(산출물 measures 의 `<도구>.sample` 에 `records_in_sampled_files` 가 있을 때) 또는 `sample_files` 를 냄 — 채움 값은 `<도구>.sample` 의 `files_sampled`·`files_located`·`records_read`·`records_in_sampled_files`(없는 키는 그 문장을 내지 않음)와 명령 줄의 `--sample` 값, 그 run 의 `status.sample.json` 경로. `{shape}` 는 친 글자가 아니라 **정규형**(위 「도구에 넘기는 명령 줄」과 같은 순서 — `rows:7,files:2` → `files:2,rows:7`). 파라미터 `register_only = true` 인 run 은 `register_only` 줄, measure `<도구>.records_language_register_only` 가 null 이 아니면 `language_register_only` 줄(qa 산출물 값, 없거나 null 이면 text — ingest 계약 판 11 §16.5), 표본 실행이면 끝에 `sample_estimate`(도구의 run 상태 파일 `run_estimate` 를 읽을 수 있는 도구만 — ingest 는 실행 규약 회차에). **줄 순서**: `sample_rows`|`sample_files` → `register_only` → `language_register_only` → `sample_estimate`(shim 과 같게 — 2026-10-29 감사 RP17). 도구 이름에 묶이지 않음(R7 의 `<도구>.extrapolated_full` 과 같은 방식).
  - 표본 산출물은 승격하지 않음(기존 `config.promotion_problems`), 전체 실행의 입력으로 해석하지 않음(§5.3 ③), 표본 실행의 입력으로는 됨. 게이트는 평가해 기록하되 `sample: true` 로 적고 승격·decide 판정에 쓰지 않음.
  - **봉인 단계에서는 표본 실행 금지**: `opens_sealed` 단계에 `--sample`/`--limit` 을 주면 `sealed_sample_refused`(끝 코드 2) — 표본 실행도 봉인 문항을 보게 되어 「1회」를 소진하거나 사전 등록 전에 문항을 엿보는 길이 되기 때문(되돌릴 수 없음). 그래서 그 단계에는 아래 「파일럿 먼저 알림」도 내지 않음.
  - **파일럿 먼저 알림**: 전체 실행을 시작할 때(`opens_sealed` 단계 제외 — 위), 같은 run 디렉터리에 `base_key` = 지금 run_key 인 표본 attempt 가 없거나 그 표본 attempt 가 「완료」(위 완료 판정)가 아니면 알림 `pilot_missing`(막지 않음 — 원칙 10, 판정은 사람). 알림은 `pmodel next` 의 **확인 질문보다 먼저** 화면에 냄(보고 고를 수 있게).
  - **외삽 알림**(원칙 10 ⑤ 「예상을 크게 넘으면 멈추고 원인을 본다」 — 멈출지는 운영자, spine 은 알림만, 설계 §2.3 규칙 9): ① **실행 중** — local 실행기가 기다리는 동안 경과 시간이 `factor × 표본의 <도구>.extrapolated_full 에 든 소요 시간 외삽값`을 넘는 순간 알림 `extrapolation_exceeded` 를 화면·events 에 냄(한 번, 막지 않음 — 운영자가 `--cancel` 로 멈춤). ssh 도 같은 시계로 봄 ② **끝난 뒤** — `config.extrapolation_alerts(tool, 표본 measures, 전체 measures, factor=…)`(이름 규약 `<도구>.extrapolated_full`·`<도구>.wall_seconds`·`<도구>.peak_rss_mb` — §4 R7 그대로)로 시간·메모리를 대조해 같은 알림. 실행 중 메모리는 재지 않음(도구 measures 의 최대 메모리로 끝난 뒤에만). **대조 축은 표본의 `<도구>.extrapolated_full` 에 키가 있는 것만**(2026-10-29, ingest 계약 판 12 §17.2 — ingest 는 메모리 외삽을 내지 않음, 사람 결정 D2-0256): 키가 없으면 그 축의 줄을 내지 않고, 키가 있는데 값이 null·수 아님이면 지금처럼 「대조하지 못함」, 표본 외삽 산출(`extrapolated_full`)은 있는데 아는 축(`wall_seconds`·`peak_rss_mb`) 키가 **하나도 없으면** 「대조하지 못함: … 키가 하나도 없음」 한 줄(구현됨 2026-10-29 — `config.extrapolation_alerts`). `factor` 의 집은 config `compute.extrapolation_alert_factor` 한 곳입니다(값은 그 키 — D2-0135 ⑥; §4 R7 의 「키 자리는 gates 계약」은 이 키로 닫음 — 게이트가 아니라 실행기 알림이라 gates.toml 에 두지 않음).

### 5.5 승격 사건·별칭·철회 — 네 경로 차단

- **장부 자리**(설계 §7·§11 `output/_registry/`): `promotions.jsonl`(promote·revoke·accept_risk_used), `gate_evals.jsonl`(§5.6), `access.jsonl`(§5.7). 덧붙이기만, 파일 `flock` 아래 한 줄 쓰고 fsync. **깨진 줄은 건너뛰지 않고 멈춤**(`RegistryError` — 문제 코드 `registry_invalid`, 끝 코드 2). 사건 id = `ev:` + `sha256(canonical JSON(사건 − event_id))` 앞 16자(내용에서 파생 — 순번 없음, ts 가 들어가 겹치지 않음).
- **promote 사건**: `{event: "promote", event_id, tool, name, content_id, alias, scope, outcome, gate_eval_ids, decision_id, actor, ts}`(설계 §7 필드 + tool·name·event). alias ∈ `approved`·`gate_passed`(닫힌 목록, 범위 선택). `gate_passed` = `pmodel run` 이 그 단계의 active blocking 게이트가 모두 PASS 일 때 자동(actor `run`, decision_id null, gate_eval_ids 필수 — 모두 같은 content_id·지금 gate_version·PASS 인지 promote 가 다시 확인). `approved` = `pmodel decide` 의 승인(actor `decide`, decision_id 필수 — 결정 장부의 `approve` 결정이고 refs 에 그 content_id). 
- **승격 거부**(`PromotionRefused`, 끝 코드 1 — decide 로): manifest 가 없거나 검사 실패 · 표본 산출물(`config.promotion_problems`) · 철회된 상류(`guard(action="promote")`) · 권리 상승(§5.8 `ceiling_problems`) · `gate_passed` 인데 PASS 아닌 게이트 기록.
- **승인 항목이 따로 생기는 경우**: 하류 레시피 run 이 그 산출물 이름을 `@approved` 로 찾으면, 그 단계에 blocking 게이트가 있어 `gate_passed` 로 승격돼도 decide 에 「승인」 항목을 함께 띄움(하류가 사람 승인을 요구했으므로). **막힌 승인**은 결정 장부에 `approve` 를 쓰기 **전에** 거부 — 사전 검사는 `promote` 가 거부할 **모든** 사유(manifest 검사·표본·철회 상류(accept-risk 반영)·권리 상승·`gate_passed` 의 게이트 기록)를 같은 함수 `registry.promotion_problems(…)`(promote 가 쓰는 것과 같은 함수, 쓰기 없음)로 봄 — 쓰고 나서 승격이 실패해 장부와 사건이 갈라지는 일을 막음(D2-0144).
- **자동 승격 규칙**(설계 §5.3 「blocking 게이트가 있는 단계만」): 그 단계에 `status = active`·`blocking = true` 게이트가 하나라도 있고 그 산출물(역할)에 걸리는 것이 모두 PASS → `gate_passed`. 하나라도 FAIL·INDETERMINATE → 승격하지 않고 decide 목록(끝 코드 1). blocking 게이트가 없으면 → decide 목록의 「승인」 항목(끝 코드 0 — 실행은 성공). advisory 는 기록·보고만.
- **revoke 사건**: `{event: "revoke", event_id, content_id, reason, decision_id, actor, ts}` — `pmodel decide` 의 「철회」(결정 `revoke`)로만. 철회는 그 content_id 의 영구 표시이고 되돌리지 않습니다(고친 산출물을 새로 만듦 — 산출물 불변). 별칭이 철회된 산출물을 가리키면 그 별칭의 해석이 실패합니다(별칭을 옮기려면 새 산출물을 승격).
- **계보 질의 `revoked_ancestors`**: content_id → 디렉터리 지도는 `<output>/<도구>/<이름>/<id>/manifest.json` 과 `_retired/` 아래를 훑어 만들고(은퇴한 조상도 계보로 봄), parents 를 끝까지 따라감. **프로세스 수명 색인(SP-lineage, D2-0966)**: 이 지도는 output 뿌리마다 프로세스 안에서 한 번만 걷고(디스크에 쓰지 않음) manifest 요약·장부 파싱·결정 장부 검사도 파일 상태(inode·크기·mtime)가 같은 동안 메모한다 — 못 찾음·사라진 후보·`_retired/` 에서만 찾음은 도구·이름 디렉터리 상태(mtime·하위 개수)를 다시 재서 달라졌을 때만 다시 걸어 정하고, 맞는 쪽도 1초에 한 번 같은 재기를 한다. 그래서 낡은 색인으로 「못 찾음」을 내지 않고, 판정·정렬·사건 기록은 옛 구현(매 호출 glob)과 같다. 걸음 메모는 manifest 불변(바뀌면 새 content_id)을 믿는다. 산출물을 쓴 도구 프로세스를 기다린 직후에는 `forget_index()` 로 버린다. 조상 manifest 를 찾지 못하면 「계보를 확인하지 못함」 — 문제 코드 **`lineage_unverified`**(끝 코드 1, `upstream_revoked` 와 따로) — 로 막음, **「철회 없음」으로 치지 않음**(v1 교훈 「못 잰 것은 같다가 아니다」).
- **네 경로 차단**(D2-0031 ②, 설계 §7 — `registry.guard(content_ids, action=…)`, 기본 차단):

  | 경로 | 부르는 자리 | 대상 |
  |---|---|---|
  | 해석 `resolve` | `resolver.resolve`(모든 `consumes`·`params_from_art`) | 해석한 산출물 + 조상 |
  | 승격 `promote` | `registry.promote`(자동·decide 둘 다) | 승격할 산출물 + 조상 |
  | report | `kind: report` 단계의 입력을 해석할 때 `resolver.resolve(action="report")` — 그 단계에서는 해석 차단이 곧 report 차단(문구·accept-risk 범위가 report) | 그 단계의 모든 입력 + 조상 |
  | serve | `kind: serve` 단계의 입력을 해석할 때 `resolver.resolve(action="serve")` | 같음 |

  report·serve 단계는 입력 해석 때 그 경로 이름으로 guard 를 부르므로(위 표), accept-risk 의 `actions = [report]` 는 report 단계만 열고 보통 단계의 `resolve` 는 열지 않습니다 — 경로마다 따로 시험합니다(A10). `pmodel show`·`status`·`index` 는 차단하지 않고 「상류 철회」로 표시만 합니다 — `show <도구>/<이름>@<별칭>` 도 별칭을 장부로만 풀고 guard 를 부르지 않음(철회 상류면 그 사실과 조상 목록을 함께 보임).
- **accept-risk**: `pmodel decide` 의 「철회 상류 무시」 선택이 결정 `accept_risk`(refs `{content_ids: [철회된 id…], actions: [resolve|promote|report|serve…], stage?}`)를 만들고, `pmodel run <단계> --accept-risk <결정 id>` 로만 엽니다. 결정에 적힌 철회 id·경로만 열리고(다른 철회 상류는 그대로 차단), 쓸 때마다 `accept_risk_used` 사건을 남깁니다. **적용 범위는 명시한 명령 하나**: `pmodel run … --accept-risk <R-…>` 는 그 run 의 해석·report·serve 와, 결정의 `actions` 에 `promote` 가 있으면 **그 run 의 자동 승격**에도 씀. `pmodel decide <approve-…> --choose approve` 는 철회 상류가 있으면 `--accept-risk <R-…>` 를 함께 줘야 하고(actions 에 promote), **장부에 남은 옛 accept_risk 결정을 플래그 없이 쓰지 않음**. 그렇게 위험을 감수하고 끝난 run 은 `pmodel status` 에 「끝남(위험 감수 R-…)」으로 보이고, 같은 철회 사유의 decide 항목은 목록에서 빠짐(D2-0145). accept-risk 번호는 run_key·params 에 들지 않음(정체성 밖 — 같은 내용이면 같은 산출물).
- **별칭 포인터 `<output>/<도구>/<이름>/_aliases.json`**: 사건 장부에서 다시 만드는 파생물(`registry.write_aliases` — promote·revoke 뒤와 `pmodel index` 가 씀). 밑줄 파일이라 판 번호 보충·키 색인 훑기·은퇴 점검이 건너뜁니다(디렉터리만 봄 — 기존 코드 확인). 해석기는 이 파일이 아니라 장부를 읽습니다.
- **decide 목록은 저장하지 않습니다** — `runner.pending_decisions` 가 장부·status.json·게이트 기록에서 매번 계산(상태 파일을 하나 더 두지 않음, 설계 §2.4 「상태 모델은 셋뿐」).

### 5.6 gate_eval — 3값 판정·blocking/advisory·frozen

- **gates.toml 모양**(레시피 디렉터리, 정본 = 이 절. 초안 `recipes/police/gates.toml`):
  ```toml
  schema_version = 1
  [gates."<id>"]               # id = `<단계>.<이름>`(점이 있어 따옴표 키), 각 조각 [a-z0-9][a-z0-9_-]*. 평평한 한 층(v1 T11)
  stage = "<recipe 단계>"
  role = "<그 단계 도구의 [[produces]] 역할>"
  measure = "<도구>.<이름>"     # 그 산출물 measures.json 의 키
  op = ">=" | "<=" | ">" | "<" | "=="
  threshold_ref = "<config 점 경로>"   # 기준값의 집 = config.yaml(값을 여기 복제하지 않음, D2-0049)
  # threshold = <값> ; structural = true   # threshold_ref 대신 — 사람 값이 아닌 「구조 규칙」(예: 0 건이어야 함)에만, 둘은 짝
  ci_low = "<도구>.<이름>"  ; ci_high = "<도구>.<이름>"   # 선택, 짝
  n_measure = "<도구>.<이름>" ; n_min_ref = "<config 점 경로>"   # 선택, 짝
  enabled_by = "<config 점 경로>"      # 선택 — 값이 true 일 때만 켜짐
  blocking = true | false
  frozen = false               # true 면 frozen_version·frozen_decision 필수
  status = "active" | "pending_tool"   # pending_tool = 측정할 도구 계약이 아직 없음 — 판정하지 않고 승격 규칙에도 세지 않음
  basis = "<결정 번호들>"
  summary = "<한 줄>"
  ```
  닫힌 키는 위 블록의 것(`stage·role·measure·op·threshold_ref|threshold+structural·ci_low+ci_high·n_measure+n_min_ref·enabled_by·blocking·frozen·frozen_version·frozen_decision·status·basis·summary`)뿐이고, 모르는 키·모르는 연산자·짝이 맞지 않는 키는 로드 오류(`GateSpecError` — v1 T10). `threshold_ref` 와 `threshold` 는 하나만. `threshold` 는 `structural = true` 일 때만(사람 값이 아닌 고정 규칙 — 그 근거 결정을 basis 에).
- **폐포 검사**(`load_gates`, 시험 A13·A15): ① `threshold_ref`·`n_min_ref`·`enabled_by` 는 config.yaml 에 키로 있음(값이 null 이어도 됨) ② `status = active` 면 `stage` 가 recipe 에 있고, `role` 이 그 단계 도구의 [[produces]] 역할이며, `measure`·`ci_*`·`n_measure` 가 그 도구 tool.toml `[measures].names` 에 있음(frozen 게이트가 요구하는 측정값에 생산자가 있나) ③ `pending_tool` 이면 ①만. 도구 계약이 서면 그 회차가 게이트를 `active` 로 바꾸고 measure 이름을 맞춥니다.
- **판정 순서(`evaluate`)** — INDETERMINATE 를 먼저(v1 T9):
  1. `enabled_by` 가 true 가 아니면 판정하지 않음(꺼짐).
  2. 기준값(config)이 null → INDETERMINATE 「기준 미정 — config <키>」.
  3. `n_measure` 가 없거나 null 이거나 `n_min` 미만 → INDETERMINATE 「표본 부족」.
  4. measure 가 measures.json 에 없거나 null → INDETERMINATE 「미측정 — <이름>」(0 으로 치지 않음).
  5. 값이 수가 아님(`==` 의 bool 은 허용) → INDETERMINATE 「모양 오류 — 도구 결함」.
  6. `ci_low`/`ci_high` 가 선언됐으면 둘 다 있어야 함(없으면 4 와 같이) — 구간 전체가 조건을 채우면 PASS, 구간 전체가 어기면 FAIL, 걸치면 INDETERMINATE(설계 §7 「95% CI 가 임계에 걸리면」). 예: `op = ">="` 이면 `ci_low ≥ t` → PASS, `ci_high < t` → FAIL.
  7. 아니면 점 비교로 PASS/FAIL.
- **gate_version** = `sha256:` + sha256(canonical JSON `{rules: GATE_RULES_VERSION, id, stage, role, measure, op, structural, ci_low, ci_high, n_measure, enabled_by, blocking, threshold(해석한 값), n_min(해석한 값)}`) — **판정·승격에 닿는 칸만**(선언에 없는 선택 칸은 null). `status`·`basis`·`summary`·`frozen`·`frozen_version`·`frozen_decision`·`threshold_ref`·`n_min_ref`(참조 키 이름 — 해석한 값이 대신 듦)는 넣지 않음 — 그래서 `pending_tool` → `active` 전환·근거 문구 수정·참조 키 이름 정리는 `gate_frozen_changed` 를 내지 않고, config 의 기준값을 바꾸면 gate_version 이 바뀝니다.
- **frozen**: `frozen = true` 게이트는 `frozen_version`(사전 등록 때 `pmodel show gates` 가 보여 주는 값)과 `frozen_decision`(결정 장부의 `gate_change` 결정 id — refs 는 게이트 하나 `{gate_id, gate_version}` 또는 목록 `{gates: {게이트 id: 판}}`, §5.22 ⑤)을 가짐. 지금 gate_version ≠ frozen_version 이면 `gate_frozen_changed`(끝 코드 1) — **판정하지 않음**. 바꾸려면 결정(`pmodel decide` → `gate_change`)을 남기고 gates.toml 의 두 값을 함께 고침. 결정 장부를 읽지 못하거나 그 결정이 없으면 「있다고 하지 않음」(v1 `_adr_exists`) → 같은 오류. 지금 초안에는 frozen 게이트가 없습니다 — 중단 규칙 쪽 게이트는 1차 사전 등록(config `stop_rule.preregistration` 의 첫 시점)에 frozen 으로 바뀝니다.
- **gate_eval 기록**(설계 §7 필드 — 판정 칸 이름은 `outcome`: 옛 이름 `verdict` 는 「판결」 뜻의 분야 낱말이라 spine 의 분야 중립 검사에 걸려 바꿈, D2-0143): `{event: "gate_eval", event_id, content_id, gate_id, gate_version, measures_ref: {path: "<도구>/<이름>/<id12>/measures.json", sha256}, value, threshold, outcome, reason, blocking, sample, ts}` → `gate_evals.jsonl`. 불변(같은 산출물을 다시 판정하면 새 줄). types.toml 의 `gate_eval` 자리는 「산출물이 아니라 spine 장부 레코드」로 고쳐 적습니다.

### 5.7 봉인 평가 접근 장부 — `final_aux`·`final_heldout` 1회용 토큰, easy·main 조회 횟수

> **D2-0428(사람 결정 2026-11-11 — 이 절의 정본, 계약 문안만 · 코드는 다음 구현 회차)**: ① **tier 이름 `gate_once` → `final_aux`**(최종 보조) — 판정(D2-0420 으로 빠짐)에서 1회 여는 시험이던 옛 뜻을 버리고, **학습을 모두 마친 뒤 최종 평가 때 `final_heldout` 과 함께 한 번만** 여는 봉인 보조 묶음(2022~2025 기출 후보·채점형 2과제 — 구성·보고 규칙은 `docs/tools/pbench.md` §18.13)입니다. ② 그래서 **「판정용 frozen blocking 게이트 요구」(옛 ④)·`sealed_gates_not_frozen`·「사전 등록 번호 = 그 단계 게이트의 `frozen_decision`」이 사라집니다** — 두 봉인 tier 가 같은 열기 규칙을 가지고 `final_aux` 만 「함께 열기」 조건이 더해집니다(아래 「열기 조건」). ③ **이름 바꿈 호환**: 옛 이름 `gate_once` 를 단 산출물·토큰·결정·접근 장부 사건은 이 저장소에 없습니다(㉠ 2026-11-11 `output/`·`recipes/police/ledger/` 전수 grep 0건 — 개발 연습 산출물 `work/vslice/` 는 일회용이라 제외) — 그래서 **별칭·옛 이름 읽기 호환을 두지 않고**, 옛 이름을 만나면 모르는 tier 로 거부합니다(`access.read_tier` 의 기존 거부 그대로). 새 산출물은 옛 이름을 쓰지 않습니다. ④ **구현 전 상태**: 코드(`access.py` 의 `TIERS`/`SEALED`·`sealed.py`·`runner.py`·`recipe.py` 의 `opens_sealed` 검사·`cli_ko.toml` `[name.tier]`·도구 사본 `_vendor/access.py`)와 시험(A11·A28·stub 의 tier 이름)은 아직 옛 이름·옛 열기 조건이고, 위 둘은 **한 커밋으로 함께** 바뀝니다(`cli_ko.toml` 의 이름 표 키는 코드의 닫힌 목록과 같아야 한다는 시험 때문 — 따로 바꾸면 깨짐). 그 전까지 `gate_once` 를 열 수 없는 것은 같습니다(`sealed.py:70-79`). 아래의 「판정·판정 시험·중단 규칙」 서술은 옛 결정(역사 기록)입니다. `final_heldout` 은 열기 규칙이 바뀌지 않습니다(결정 D2-0146 ④ 그대로).

- **tier 표시**: 평가 문항 산출물(eval_suite — pbench 계약이 지을 때)은 최상위 파일 `access.json` = `{"tier": "easy"|"main"|"final_aux"|"final_heldout"}` 를 가집니다(설계 §2.3 규칙 1 의 「eval_suite 산출물 안의 access 필드」를 파일로 정함 — 정체성에 듦). spine 은 단계의 입력마다 `access.read_tier` 로 읽습니다.
- **열기 조건**(`sealed.issue`): 입력에 봉인 tier 가 있으면 ① 그 단계가 recipe 에서 `opens_sealed = <그 tier>` 를 선언(아니면 `sealed_stage_mismatch`) ② `--open-sealed <결정 id>`(결정 장부의 `open_sealed` — refs `{tier, stage, eval_suites: [content_id…], preregistration: "<R-…>"}`, 설계 §7 「결정 번호로」). **`preregistration` = 이 열기가 근거 삼는 앞선 결정 번호**(옛 「그 단계 판정 기준을 고정한 결정 번호」 — D2-0428 로 뜻이 바뀜). `final_heldout`(report)은 **선택** — 장부에 그 단계를 refs 로 가진 결정(분석 계획 고정 등)이 있으면 decide 가 그 번호를 미리 채우고(받으면 장부에 있는지만 대조), 없으면 번호 없이 엶(제자리 반복 없음, D2-0146). `final_aux` 는 **필수 — 같은 레시피 장부에 있는 `open_sealed` 결정 가운데 `refs.tier = final_heldout` 인 것의 번호**(「`final_heldout` 과 함께 연다」를 기계가 보는 방법: 최종 평가의 열기 결정이 먼저 있어야 보조 묶음을 열 결정을 받으므로 개발 중·학습 중에는 열 길이 없음). decide 가 받을 때와 issue 가 열 때 같은 함수 하나로 대조해, 번호가 없거나 장부에 없거나 `open_sealed`·`final_heldout` 이 아니면 `decision_invalid`(아무 문자열을 받지 않음). **메시지 재료**(Nemotron 식 — 무엇이·왜·다음에 무엇을): 「`final_aux`(최종 보조 봉인 시험)는 `final_heldout`(최종 보고용 봉인 시험)을 여는 결정이 **먼저** 있어야 열 수 있습니다 — 보조 묶음은 학습을 모두 마친 뒤 최종 평가 때 최종 보존 묶음과 함께 한 번만 엽니다. 다음: ① 최종 평가 단계를 `pmodel decide` 의 봉인 열기 항목으로 먼저 결정하고(그 결정 번호 `R-…` 가 장부에 남음) ② 그 번호를 `--preregistration` 에 넣어 보조 묶음 단계를 다시 결정합니다. 받은 번호 `<번호>` 는 {장부에 없음 | 봉인 열기 결정이 아님 | `final_heldout` 의 열기 결정이 아님}」. 운영자 순서(결정 두 번): ① 최종 평가의 `final_heldout` `report` 단계를 `pmodel decide` 의 봉인 열기 항목으로 결정(번호 `R-…` 가 장부에 남음) ② `final_aux` `report` 단계를 같은 항목으로 결정 — **decide 화면이 장부에 `final_heldout` 열기 결정이 하나 있으면 그 번호를 `--preregistration` 에 미리 채우고**(여럿이면 가장 나중 것을 채우고 알림, 없으면 위 메시지로 거부) ③ 각 단계 실행. **단계 이름**: 한 단계는 봉인 tier 하나만 열므로(`opens_sealed` 는 단계당 하나) 레시피에 최종 평가 단계가 **둘**(`final_heldout` 용·`final_aux` 용 — 이름은 레시피 구현 회차가 정함) 있어야 하고, 사용자 안내서 `docs/guides/사용자시나리오.md` 의 최종 평가 단계에 이 순서를 적습니다(구현 회차). **기계가 보는 것·보지 않는 것**(감사 FA2): 보는 것 = 그 번호가 장부에 있고 `open_sealed`·`tier = final_heldout` 이며 대체(supersedes)되지 않은 현행 결정임(대체·철회된 번호는 `decision_invalid`). 보지 않는 것 = ㉮ 두 열기가 **같은 모델 집합**인지 — 최종 보고(report 계약)가 두 결과의 모델 `content_id` 를 맞대 같은 모델끼리만 한 문장에 묶음 ㉯ `final_heldout` 이 **실제로 열렸는지**(결정만 있으면 됨 — 순서 강제가 목적이고 실행 보증은 아님) ㉰ 학습이 끝났는지(위). **한계(Q2-151)**: 봉인 1회 단위가 실행 키 하나라 모델이 여럿이면 둘째 모델부터 `sealed_already_opened` 가 되는 기존 구조는 이 회차에서 바꾸지 않았음 — `final_heldout` 도 같은 한계라 최종 평가의 B1−B0 같은 다모델 비교에는 열린 결정이 먼저 필요함(`docs/decisions/open.md` Q2-151). **이 번호 자리를 새 refs 키로 늘리지 않은 이유**: `open_sealed` 의 refs 는 닫힌 목록(`decisions.REFS`)이라 키를 더하면 장부 판이 갈립니다 — 뜻만 「앞선 근거 결정」으로 넓힌 것이 가장 작은 변경이고, 이름 `preregistration` 은 CLI 옵션(`--preregistration`)이 그대로 받습니다. 「열 수 있는 시점 = 학습 완료 뒤」는 사람이 이 결정을 내리는 행위(`pmodel decide` 의 근거 문장에 학습을 모두 마쳤음을 적음)와 위 앞선 결정이 함께 맡음 — 도구가 「학습이 끝났는지」를 따로 알 길은 없음(다른 단계의 상태를 읽어 막지 않음, D2-0048). ③ **1회만**: 같은 tier·같은 eval_suite 에 대해 `token_issued` 사건이 이미 있고 그 run_key 가 지금 run_key 와 다르면 `sealed_already_opened` — 모델·설정이 하나라도 바뀌면 다시 열 수 없음(설계 §5.2 「결과를 보고 바꾼 모델은 같은 gate 로 다시 평가하지 않음」). **같은 run_key 의 재개**는 같은 1회로 보고 토큰을 다시 냅니다(`token_reissued` 사건 — 잠정, Q2-101) — 단 **그 tier·문항에 `token_used` 사건이 없고, 그 run_key 로 낸 어느 토큰의 `.used` 표시 파일도 없고(spine 과 도구가 함께 죽어 사건 없이 `.used` 만 남은 경우 — 소비된 것으로 봄), 그 run_key 의 완료 attempt(도구 status completed)도 없을 때만**(잠정 — 사람 확인 대기 Q2-101). 한 번이라도 토큰이 소비됐거나 실행이 끝났으면(산출물을 은퇴한 뒤라도) 다시 열 수 없음(`sealed_already_opened`) — 끝난 시험을 지우고 다시 돌려 「같은 1회」로 만드는 길을 막음. ④ **판정 기준 고정을 요구하지 않음**(D2-0428 — 옛 ④ 삭제): 두 봉인 tier 모두 그 단계의 blocking 게이트가 있든 없든 frozen 을 요구하지 않고, 게이트가 하나도 없어도 열 수 있음(보조 묶음은 판정이 아니라 보고). 사유 `sealed_gates_not_frozen` 은 쓰이는 곳이 없어져 **삭제**(구현 회차가 오류 목록·`cli_ko.toml`·시험에서 함께 지움). 「결과를 본 뒤 기준을 바꿔 다시 판정」하는 길은 애초에 판정이 없어 막을 대상이 아니고, **다시 열기**는 위 ③ 이 막음. ⑤ **영구 봉인**: 최종 평가에 넣지 않기로 한(분석 계획 고정 때 — Q2-148 ②) 보조 묶음은 이 tier 를 여는 단계를 레시피에 두지 않는 것으로 충분합니다 — 입력으로 이 tier 를 받는 단계는 `opens_sealed` 가 없으면 `sealed_stage_mismatch` 로 막히고(recipe.py 의 기존 검사 — **이 오류의 안내가 봉인 tier 입력일 때는 「recipe.yaml 의 opens_sealed 를 고친 뒤 같은 명령」이 아니라 「레시피를 고치지 말 것 — 봉인 묶음을 여는 일은 사람의 열기 결정 몫(pmodel decide)」이어야 함: 현행 안내(`cli_ko.toml` `sealed_stage_mismatch`)는 따라 하면 영구 봉인이 풀리는 길이라 구현 회차가 봉인 tier 갈래로 문안을 가름**), 개발용(main·tune)으로 옮기는 변경은 이 계약에 없음(옮기려면 사람 결정 + 새 문항 산출물 — 봉인→main 은 되돌릴 수 있으나 본 것은 다시 봉인할 수 없음, D2-0427).
- **토큰 규약**(`access.py` — 도구가 사본으로 쓰는 쪽, `sealed.py` — spine 쪽): spine 이 `secrets.token_hex(32)` 토큰을 만들고 `<output>/_registry/access/tokens/<sha256(token)>.json`(모드 0600, `{tier, suite_content_ids, decision_id, stage, run_key, issued}`)을 쓴 뒤, 그 실행의 env `PMODEL_SEALED_TOKEN` 으로만 넘깁니다(params·resolved_config·run_context 에 들지 않음 — 토큰이 정체성에 들면 같은 평가의 content_id 가 갈림). 도구는 봉인 tier 입력을 받으면 시작 전에 `access.verify(output_dir, env 토큰, tier=…, suite_content_id=…)`: 토큰 파일이 있고 tier·suite 가 맞고, 같은 자리에 `<hash>.<suite content_id 앞 12자>.used` 를 **`O_EXCL` 로 만들 수 있어야**(문항 산출물마다 한 번만 소비 — 한 실행에 봉인 문항 산출물이 여럿이면 각각 하나씩; 「토큰이 쓰였다」 = 그 토큰의 `.used` 가 하나라도 있음) 통과. 하나라도 어긋나면 `AccessDenied` → 도구 오류 `sealed_access_denied`(class `human`, 끝 코드 2, manifest 를 쓰지 않음). 그래서 **spine 을 거치지 않은 직접 호출은 실패**하고(토큰이 없음), 쓴 토큰을 다시 쓰는 것도 실패합니다. 실행이 끝나면 spine 이 `.used` 를 읽어 `token_used` 사건을 남김. 절차적 봉인이며 암호학적 봉인이 아닙니다(D2-0030 — 같은 기계의 운영자는 원리상 정답 파일을 읽을 수 있음).
  - `.used` 표시는 도구가 spine 장부 자리에 쓰는 유일한 파일입니다 — 다른 단계의 상태를 바꾸는 것이 아니라 받은 1회용 권한을 소비하는 표시라 D2-0048 과 부딪히지 않는다고 봅니다(D2-0136 ③).
- **이미 연 봉인은 한 길**: 그 단계의 봉인 tier 가 이미 소비됐고(§5.7 ③) 지금 run_key 로는 다시 열 수 없으면, `pmodel run` 과 `pmodel next` 는 끝 코드 8 `sealed_already_opened`, `pmodel status` 는 그 단계를 「막힘(봉인 시험 이미 엶)」으로 같은 문구·같은 다음 명령(`pmodel show access`)으로 보이고 끝 코드는 0(보고 명령 — §5.11.4, D2-0151 ⑦ 이 D2-0145 ⑦ 의 status 부분을 정정)(D2-0145).
- **easy·main 조회 횟수**: 입력 tier 가 easy·main 이면 spine 이 실행마다(문항 단위 아님) `query` 사건 `{tier, suite_content_id, stage, run_id, run_key, ts}` 를 `access.jsonl` 에 남깁니다. 같은 run 의 「이미 끝남(재사용)」은 조회가 아니므로 세지 않음. `sealed.access_summary` = tier·suite 별 토큰 발급·소비·재발급 수와 조회 수 → `pmodel show access`, report 의 필수 보고 「접근 장부 요약」(config `eval.required_report` 의 `access_ledger`)의 재료. report 도구에 넘기는 길은 report 계약 회차가 정함.

### 5.8 권리 레지스트리 행위 검사 — 이미 된 규칙 판 7 을 다시 쓰는 방식

규칙 판 7(§4 R4·R5)이 이미 세운 것을 **새로 만들지 않고 그대로 import** 합니다:

| 이미 있는 것(바꾸지 않음) | 자리 | 이번 계약에서의 쓰임 |
|---|---|---|
| 행위 10개 `RIGHT_ACTIONS`, 값 격자 `RIGHT_LEVELS`(deny < poc_only < allow) | `manifest.py` | `rights.py` 의 유일한 행위·격자 목록(복제 금지) |
| manifest `rights` 키·값 검사(없는 키 = deny) | `manifest.validate_manifest` | spine 이 산출물을 읽을 때 그대로 |
| sources.toml 머리 `actions` = 행위 10개 대조, 원천 항목 값 격자, 닫힌 키 | `config.load_sources` | 묶음 로드 ④ |
| 원천 항목 → 도구 파라미터 `rights`(적힌 행위만) | `config.source_entry_params` | `plan_stage` 의 source_entry |
| 권리 미결 `pending_human_decision` → resolved_config `source_review` | `config.source_review` | `pmodel status` 의 「권리 미결」 알림(막지 않음) |

새로 더하는 것(`rights.py`, spine 판단 — 도구는 공용 설정을 읽지 않으므로 목적(purpose) 판단은 spine 몫):
- **목적 검사**(`purpose_problems`): config `project.purpose = deploy` 일 때 ① source_entry run 은 그 원천 행위 값 중 하나라도 `poc_only` 면 그 run 을 막음(recipe.yaml 머리 주석이 이미 정한 규칙) ② `[[consumes]].action` 을 선언한 입력은 그 산출물 `rights[action]` 이 `poc_only` 면 막음, `deny` 면 목적과 무관하게 막음(도구 precheck ④ 와 같은 판단을 실행 전에 먼저 — 두 번 보지만 같은 함수 규칙). `action` 선언이 없는 consumes 는 spine 이 보지 않음(도구 precheck 몫).
- **권리 상승 금지**(`ceiling_problems`, D2-0039): 실행 뒤 산출물마다 `rights[a] ≤ meet(carries_rights = true 인 parent 들의 rights)[a]` 인지 — 넘으면 승격 거부 + 「도구 결함」. 제어 parent(`carries_rights = false`)는 meet 에 넣지 않음(그래서 id_registry 를 parent 로 받은 학습 산출물의 train 이 deny 가 되지 않음 — 계획 P0 「그 뒤」 계약 시험 2건을 이 함수의 단위 시험으로 함께 둠, A18).
- **STALE(권리 변경)**: run_key 성분 `params.rights`(source_entry 가 sources.toml 에서 옮긴 값)가 지난 완료 attempt 와 다르면 `pmodel status` 에 「낡음: 권리 변경」(설계 §7 STALE 사유). 기존 manifest 는 그대로(불변).
- `pmodel decide` 의 원천 권리 입력 화면(행위 10개 질문 → sources.toml, T-19)은 이번 회차 밖입니다.

### 5.9 결정 장부(실행 중 결정)

- **자리**: `recipes/<레시피>/ledger/decisions.jsonl`(git 안, 레시피의 일부 — 설계 §7 「결정 장부」). 쓰는 것은 `pmodel decide` 하나, 읽는 것은 spine 전부. 한 줄 = `{id, date, ts, scope: "run", kind, decision, evidence, approved_by, refs, supersedes}`. `kind` ∈ `approve·reject·revoke·accept_risk·open_sealed·gate_change`. **`refs` 의 키**(kind 마다 닫힌 목록): `approve`·`reject`·`revoke` = `{content_id}` · `accept_risk` = `{content_ids, actions}`(+ 선택 `stage`) · `open_sealed` = `{tier, stage, eval_suites, preregistration}`(`preregistration` = 이 열기가 근거 삼는 앞선 결정 번호 — `final_aux` 는 **필수**(함께 여는 `final_heldout` 의 열기 결정 번호), `final_heldout` 은 선택(분석 계획 고정 결정 등) — 없으면 null; §5.7 ②·D2-0428) · `gate_change` = `{gate_id, gate_version}`. 필수 `id·date·ts·scope·kind·decision·evidence·approved_by·refs`, 모르는 필드 거부, `supersedes` 는 있는 id(v1 T12).
- **id = `R-<8 hex>`**(내용 파생: canonical JSON(줄 − id) 의 sha256 앞 8자, 겹치면 멈춤). 설계 장부의 `D2-NNNN`(이 문서들의 결정)과 계열을 나눕니다 — 다른 기관이 같은 프로그램으로 자기 결정을 쌓을 때 순번이 갈라지지 않고, 지금 손으로 쓰는 D2 표와 번호가 부딪히지 않습니다(D2-0134 ④). 설계 장부(rebuild-plan §10)를 이 파일로 옮기는 일은 이번 회차 밖(설계 §7 「docs 판은 생성물」은 옮긴 뒤의 목표).
- 로드할 때마다 전수 검사(`DecisionError` — 장부가 틀리면 아무 결정도 쓰지 않음). 줄은 지우지 않음(정정은 `supersedes` 로 새 줄).

### 5.10 색인 `pmodel index` — `registry.db`

- **자리**: `<output>/_registry/registry.db`(SQLite, 로컬 디스크 — 설계 §7). 파생물이고 **쓰는 주체는 `index.build` 하나**(다른 명령은 장부·manifest 를 직접 읽음 — 색인이 없어도 동작). 임시 파일에 다 만든 뒤 `os.replace`, `_registry/.index.lock` 아래.
- **원천**: `<output>/<도구>/<이름>/<id>/manifest.json`(+ measures.json)·`_versions.jsonl`·`_retired/` 의 manifest(은퇴 표시)·`_registry/{promotions,gate_evals,access}.jsonl`·레시피 `ledger/decisions.jsonl`·`_runs/*/*/status*.json`.
- **표**(정렬 키 고정): `meta(key, value)` — `index_rules_version` 만(**만든 시각·호스트 없음**) · `artifacts(content_id, tool, name, version, id12, type, provenance_class, derivation_key, created, sample, retired, path)` · `parents(child, role, parent)` · `rights(content_id, action, level)`(행위 10개, 빠진 키 deny 로 채움) · `measures(content_id, name, value_json)` · `events(event_id, ledger, event, content_id, ts, json)` · `aliases(tool, name, alias, scope, content_id, event_id)`(해석기와 같은 규칙으로 계산) · `decisions(id, kind, date, json)` · `runs(stage, run_id, file, state, error_type, outputs)`(outputs = 역할 → 끝 세 조각 경로 — status.json 원문·`seconds`·traceback 은 담지 않음, 절대경로가 색인에 들지 않게).
- **「지우고 다시 만들면 같은 결과」**: `index.dump(db)` = 표 이름순, 표마다 정렬 키 순 행을 정규 JSON 줄로 낸 문자열, `index.digest` = 그 sha256. 시험(A17)은 만들기 → digest → db 삭제 → 다시 만들기 → digest 같음, 그리고 다른 출력 루트로 복사해 만들어도 같음(경로는 출력 루트 기준 상대). SQLite 파일 바이트 동일은 약속하지 않습니다(페이지 배치는 엔진 판에 따라 다름 — 비교는 dump 로).

### 5.11 CLI — `run·tool·next·status·decide·show·index`, `--json`

stdlib argparse 로 얇게(설계 §5.3 의 typer + rich 는 이번 P0 에서 넣지 않음 — D2-0142), 오타 명령은 difflib 제안. 운영 명령은 레시피만 받고 값 덮기(`--set`)를 받지 않습니다(D2-0047). `check`·`setup`·`label`·`smoke` 는 이번 회차 밖.

| 명령 | 하는 일 | 주요 선택지 |
|---|---|---|
| `pmodel run <단계>` | 묶음 로드 → `plan_stage` → run 마다 실행(§5.4) → 산출물 검사 → 게이트 → 자동 승격 또는 decide 목록 → 다음 명령 안내. 하위 단계를 이어 돌리지 않음(설계 §2.3 규칙 7) | `--run <id>`(여러 번)·`--sample`·`--limit`·`--precheck-only`·`--accept-risk <R-id>`·`--open-sealed <R-id>`(봉인 열기)·`--cancel` |
| `pmodel tool <도구> <명령>` | 개발용: 도구 하나·명령 하나. `-c <config 파일 또는 resolved_config.yaml>`, dotlist `a.b=1`·`~a.b`·`+a.b=1`(설계 §5.3) | `--params-table [--check\|--write]`(§5.12), `--sample`·`--limit`·`--precheck-only` |
| `pmodel next` | recipe 순서로 **「끝남·꺼짐」이 아닌 첫 단계**를 골라, 그 상태에 따라(아래 「next 의 갈래」) 계획을 보이고 확인을 받아 실행하거나, 실행할 수 없으면 이유와 다음 명령을 보임. 뒤 단계로 건너뛰지 않음(뒤에 봉인을 이미 연 단계가 있어도 앞의 낡은·실행 가능 단계를 먼저 고름) | `--yes`(확인 생략). `--json` 은 `--yes` 없이는 계획만 내고 실행하지 않음 |
| `pmodel status` | 단계별 상태와 이유·다음 명령, 알림 | `--stage <단계>` |
| `pmodel decide` | 사람이 정할 일(게이트 FAIL·INDETERMINATE, 승인 대기, 철회 상류 무시, 봉인 열기, frozen 변경)을 보이고, 고른 것을 결정 장부에 쓰고 효과(승격 등)를 냄. 철회는 항목 없이 직접(아래 「철회는 항목이 아니라 직접 결정」) | 대화형 기본. 비대화형 `pmodel decide <항목 이름> --choose <선택> --evidence "(근거 한 줄)" --by "(결정권자 이름)"` — 항목 이름·선택은 아래 「decide 항목」, 철회 `--revoke <도구>/<이름>/<id12> --reason "(철회 이유)" --evidence … --by …`(한 걸음·되돌릴 수 없음), 봉인 열기 `--preregistration <사전 등록 번호>` |
| `pmodel show <대상>` | `<단계>` · `<도구>/<이름>[@별칭\|/<id12>]`(계보·측정값·게이트 판정·승격 사건) · `config`(추천값과 다른 사용자 값만) · `gates`(게이트별 기준값·지금 gate_version) · `access`(접근 장부 요약) | `--verify`(산출물 재해시 — 기존 `manifest.verify_dir`) |
| `pmodel index` | `registry.db` 다시 만들기 | `--check`(지금 db 의 digest 와 새로 만든 것 비교, 다르면 1) |

- **next 의 갈래**(고른 단계의 상태 → 하는 일, 끝 코드): 실행 가능·낡음 → 계획(들여쓴 나무 꼴 글: 단계 → run → 도구 명령·입력 content_id·출력 이름·실행기·표본 여부)을 보이고 확인 뒤 `run`(끝 코드는 run 의 것) · 실패 → 「같은 명령을 다시 내면 이어서 함」과 실패 분류·회복 문구를 보이고 확인 뒤 같은 `run`(재개) · 결정 대기 → decide 항목을 보이고 실행하지 않음(1) · 막힘 → 이유와 「먼저 할 단계」 명령(끝 코드 = 그 단계 첫 문제의 코드 — 앞 단계가 먼저면 7, 권리·레시피 문제면 2, 봉인 이미 엶이면 8; §5.11.4) · 실행 중 → (4) · 모든 단계가 끝남·꺼짐 → 「모두 끝남」(0). 사람이 확인에서 거절하면 (5). **터미널이 아닐 때**(표준 입력이 TTY 가 아님 — 스크립트·파이프): `next` 는 계획만 찍고 실행 없이 끝 코드 0, `decide` 는 목록만 찍고 결정 없이 0 — 실행하려면 `next --yes`, 결정하려면 비대화형 `decide <항목 이름> --choose …`(도움말·시나리오에 적음). 대화형 질문의 기본값은 대괄호로 보이고(예 `[R-1a2b3c4d]`) **Enter 는 그 값으로 받음**(빈 입력 = 취소는 기본값이 없는 질문만)(D2-0146).
- **decide 항목**(`runner.pending_decisions` — 저장하지 않지만 **id 는 안정적**: `<종류>-` + sha256(종류, 대상 content_id, gate_id 또는 tier) 앞 8자 — 같은 대상·같은 사유면 호출마다 같은 id, 처리되면 목록에서 빠짐):

  | 종류(id 접두) | 언제 생김 | 선택(`--choose`) → 남는 결정·효과 |
  |---|---|---|
  | `approve` | blocking 게이트가 없는 단계의 산출물, 또는 게이트 FAIL·INDETERMINATE | `approve` → 결정 `approve` + 승격 `approved` · `reject` → 결정 `reject`(승격 없음, 목록에서 빠짐) |
  | `revoked` | 입력의 조상이 철회됨, 또는 조상을 확인하지 못함(`lineage_unverified`) — 막힘 | `accept_risk` → 결정 `accept_risk`(그 철회 id·경로) · `keep_blocked` → 결정 없이 목록에 남음 |
  | `sealed` | 봉인 tier 입력이 있는 단계를 열려 함 | `open` → 결정 `open_sealed`(`final_aux` 는 refs 에 `--preregistration <R-…>` 필수 — 함께 여는 `final_heldout` 열기 결정 번호(§5.7 ②), decide 화면이 장부에 그 결정이 있으면 그 값을 미리 채워 보임; `final_heldout` 은 선택(§5.7 ②)) |
  | `frozen` | frozen 게이트의 gate_version 이 바뀜 | `accept_change` → 결정 `gate_change`(새 gate_version 을 refs 에) — gates.toml 의 frozen_version·frozen_decision 은 사람이 고침(화면이 고칠 두 줄을 보여 줌) |
  | `replay` | 같은 content_id 에 대한 `approve` 결정이 결정 장부(git 안)에는 있는데 이 기계의 승격 장부(git 밖)에는 승격이 없음 — 저장소를 새로 받아 같은 결과를 만든 경우 | `apply` → 새 결정 없이 그 결정 번호로 승격만 다시 냄(재현한 사람이 원 기관의 승인을 그대로 씀) · `ignore` |

  **철회는 항목이 아니라 직접 결정**(한 걸음, D2-0155): `pmodel decide --revoke <도구>/<이름>/<id12> --reason <이유> --evidence <근거> --by <결정권자>` 를 내면 그 자리에서 결정 `revoke` + revoke 사건을 남기고 **되돌릴 수 없습니다**(하류는 승격·보고·시연에서 막힘 — §5.5). decide 목록은 저장하지 않으므로(§5.5) 「요청 → 항목 → 선택」 두 걸음은 성립하지 않습니다 — 그래서 결정 항목 종류는 위 다섯이고 선택 `revoke` 는 없습니다. `--reason`·`--evidence`·`--by` 가 빠지면 `input_invalid`(빠진 옵션을 자리로 채운 한 줄을 다음 명령으로).

  결정이 `pmodel run` 을 한 번 더 요구하는 경우(`accept_risk`·`open`)는 decide 가 **결정 번호를 채운 다음 명령**(예: `pmodel run report --accept-risk R-1a2b3c4d`)을 마지막 줄과 `--json` 의 `next` 에 냅니다.
- **단계 상태**(`stage_status`, run 상태를 모은 것 — 나쁜 쪽이 이김): `실행 중 > 실패 > 막힘 > 결정 대기 > 낡음 > 실행 가능 > 끝남 > 꺼짐`. 막힘 = 입력 참조가 해석되지 않음(이유와 「그 산출물을 만드는 단계 — `pmodel run <단계>`」: recipe 의 outputs 에서 그 이름을 내는 단계를 찾아 적음), 결정 대기 = 게이트 FAIL·INDETERMINATE 또는 승인 대기, 낡음 = 지금 run_key ≠ 지난 완료 attempt 의 run_key — 이유는 성분 차이(`source_digest` → 「코드 판 변경」, `tool_version`·`contract_version` → 「도구 판 변경」, `inputs` → 「상류 판 변경」, `params.rights` → 「권리 변경」, 그 밖의 `params` → 「설정 변경」. 바뀐 성분이 여럿이면 모두 상류(입력 → 권리 → 설정 → 코드 판 → 도구 판) 순으로 「; 」로 잇고, 입력 이유에는 어느 입력이 바뀌었는지(`입력 model 752abff3→42dc1e07` 꼴, 셋 초과는 「외 N개」) 적는다. `[compat]` 범위로 용서되는 코드·도구 판 차이는 「코드 판 변경(호환)」 표지를 단다. 입력 산출 참조 param 은 상류 판 변경이 말하므로 「설정 변경」으로 따로 세지 않는다(ux 2026-11-30 · 감사 SM1·SM14 · D2-0845). `reason` 칸은 문자열 하나 그대로. 〔표시 규칙만 — 판정·run_key 불변. 구현 = spine-builder 가지 `spine-stale-reasons` 6b1cef6(2026-11-30 기준 master 병합 D2-0857)〕; 게이트만 바뀐 것은 낡음이 아니라 「다시 판정함」 — `pmodel run` 이 도구를 띄우지 않고 판정만 다시 함). 상류 철회는 막힘으로(차단). 알림(막지 않음): `pilot_missing`·`extrapolation_exceeded`·`rights_pending`·`tool_protocol_missing`. **낡음은 그 단계 자신의 입력에서만 계산**하고 하류로 번지지 않습니다(v1 STALE 전파 금지 — 하류는 자기 입력 참조가 다른 content_id 로 해석될 때만 낡음).
- **`--json` 모양(모든 명령)**: `{"schema": "pmodel.cli/1", "command": "<명령>", "ok": bool, "exit_code": int, "result": {...}, "problems": [Problem…], "alerts": [...], "next": ["pmodel …"]}`. `result` 는 명령별: run = `{stage, runs: [{run_id, state, attempt, resumed, outputs: {역할: {path, content_id, cached}}, alerts}]}` — 게이트 판정·승격 사건은 run 결과에 다시 싣지 않고 장부가 정본이며 `pmodel show <도구>/<이름>/<id12> --json` 의 `gate_evals`·`promotions` 로 봄(D2-0144 — spine 줄 상한), status = `{stages: [{stage, state, state_ko, reasons, runs: [...], next}], paths: [{key, path, origin, exists}]}`, next = `{stage, plan, executed}`, decide = `{items: [...]}` 또는 `{decision}`, show = 대상별 dict, index = `{db, digest}`, tool = run 의 run 하나 꼴.
- **끝 코드(`cli.EXIT_CODES` — 숫자 → 문제 코드 묶음의 정본, `--help` 끝에도 같은 표. 뜻·다음 행동의 글은 문구 파일 `[exit]` — §5.11.3. 명령마다 끝 코드가 무엇을 말하는지는 §5.11.4)**:

  | 코드 | 뜻 | 다음 행동 | 문제 코드 |
  |---|---|---|---|
  | 0 | 성공(실행했거나 이미 끝나 재사용, 승인 대기도 0 — decide 목록은 `next` 에) | `next` 줄대로 | — |
  | 1 | **사람 결정이 필요** | `pmodel decide`(항목 이름이 함께 나옴) — 예외 하나: `index_differs` 는 `pmodel index`(색인 다시 만들기) | `decision_pending`·`index_differs`·`gate_failed`·`gate_indeterminate`·`promotion_refused`·`upstream_revoked`·`lineage_unverified`·`sealed_decision_missing`·`gate_frozen_changed` |
  | 2 | **파일을 고쳐야 함**(실행 전에 멈춤) | 문구의 파일·키를 고치고 같은 명령 | `outdated_key`·`config_unknown_key`·`config_invalid`·`settings_missing`·`artifact_invalid`·`input_invalid`·`sealed_sample_refused`·`recipe_invalid`·`gate_spec_invalid`·`ref_invalid`·`sealed_stage_mismatch`·~~`sealed_gates_not_frozen`~~(삭제 예정, D2-0428)·`sample_not_supported`·`tool_protocol_missing`·`rights_purpose_blocked`·`decision_invalid`·`registry_invalid`·`run_record_invalid`·`params_table_mismatch` |
  | 3 | 환경 오류 | 환경을 고치고 같은 명령 | `executor_unavailable`·`tool_not_found`·`index_failed`·`environment` |
  | 4 | 이미 실행 중 | 기다리거나 `pmodel run <단계> --cancel` | `already_running` |
  | 5 | 사람이 확인에서 취소 | — | `cancelled_by_user` |
  | 6 | **도구 실행 실패** | 실패 분류·회복 문구대로 원인을 고치고 **같은 명령**(이어서 함). 도구 결함이면 실행 기록 폴더(status.json·로그)를 붙여 저장소 이슈로 | `run_failed`·`unclassified_failure` |
  | 7 | **앞 단계가 먼저** | 문구의 `pmodel run <앞 단계>`(또는 그 산출물 승인) | `ref_unresolved`·`input_is_sample` |
  | 8 | **규칙으로 막힘 — 다시 내도 같음**(고칠 파일도, 고를 결정도 없음) | 기록을 확인하고 멈춤(`pmodel show access`) | `sealed_already_opened` |

  은퇴 점검(`pmodel_core.retire`)의 끝 코드(§2)는 따로인 명령의 표입니다 — 같은 숫자가 다른 뜻이므로 `pmodel` CLI 화면은 숫자만 내지 않고 「결과: <뜻> (끝 코드 N) — <다음 행동>」 줄로 뜻을 먼저 냅니다(§5.11.1 ⑤).

- **문제 코드별 세 줄**(아래는 문제가 나를 **값**의 계약 — 「무엇」= 문제의 message, 「어디」= where, 「다음 명령」= next. `<…>` 는 실제 값으로 채움. 화면의 고정 문장(무엇이·왜·다음에 무엇을)의 정본은 문구 파일 `spec/cli_ko.toml` 의 `[problem]` — §5.11.1·§5.11.3):

  | 문제 코드 | 무엇 | 어디를 고치나 | 다음 명령 |
  |---|---|---|---|
  | `outdated_key` | 없어지거나 이름이 바뀐 키 | 그 파일·키(이주 안내 한 줄) | 같은 명령 |
  | `config_unknown_key` | config.local.yaml 에 config.yaml 에 없는 키 | 그 키(가까운 이름 제안) | 같은 명령 |
  | `config_invalid` | config.yaml·config.local.yaml 값의 모양이 틀림(값 꼴·형, 글자가 아닌 키 — 따옴표 없는 `on:` 등) | 그 파일·키 | 같은 명령 |
  | `settings_missing` | pmodel.toml 을 찾지 못함(지금 폴더와 그 위) — 처음 쓰는 사람의 첫 화면(D2-0156). 환경 변수 `PMODEL_CONFIG` 가 없는 파일을 가리키는 경우는 이 코드가 아니라 `config_invalid`(고칠 것이 환경 변수라 「pmodel.toml 이 없습니다」가 틀린 말 — 복사해도 같은 실패) | 찾은 자리(시작 폴더) | `cp pmodel.toml.example pmodel.toml`(todo 첫머리) → 같은 명령 |
  | `input_invalid` | 명령 줄 인자·대상 이름이 틀림(다른 코드에 들지 않는 사용자 입력 — 예외 계층 UserError 의 기본). **단계 이름 오타**는 이 코드 + 가까운 단계 이름 제안(레시피를 고치라고 하지 않음), **`pmodel show <없는 대상>`** 도 이 코드 + 받는 대상 꼴 목록(`<단계>`·`<도구>/<이름>[@별칭\|/<id12>]`·`config`·`gates`·`access`), `decide --revoke` 의 틀린 대상도 이 코드 + 「`<도구>/<이름>/<id12>` 꼴로」, **`decide` 의 없는 항목 이름·그 항목이 받지 않는 선택**도 이 코드(결정 장부 손상 `decision_invalid` 가 아님 — D2-0157) | 명령 줄 | 고친 한 줄(§5.11.1 ⑥ 「고친 한 줄」) |
  | `sealed_sample_refused` | 봉인 시험 단계에 표본 실행을 줌 | 명령 줄의 `--sample`/`--limit` | 열 결정이 있으면 `--open-sealed R-…` 를 채운 한 줄, 없으면 `pmodel decide`(목록 — 봉인 열기 항목이 거기 있음, D2-0157) |
  | `artifact_invalid` | 산출물이 검사를 통과하지 못함(manifest·재해시 — 불변이라 고치지 않음) | — | 은퇴 점검(`python -m pmodel_core.retire <디렉터리>`) 뒤 옮기고 만든 단계를 다시 |
  | `decision_pending` | 사람 결정 대기 항목이 남아 진행하지 않음 | — | `pmodel decide` |
  | `index_differs` | `pmodel index --check` — 지금 색인과 새로 만든 색인이 다름 | — | `pmodel index` |
  | `recipe_invalid`·`gate_spec_invalid` | recipe.yaml·gates.toml 의 모양 오류 | 그 파일·줄 | 같은 명령 |
  | `gate_frozen_changed` | 고정된 기준이 바뀜 | (결정이 먼저) | `pmodel decide <frozen-…>` |
  | `ref_invalid` | 참조 문법 틀림·`latest`·모르는 별칭 | recipe.yaml 그 run 의 `consumes`·`params_from_art` | 같은 명령 |
  | `ref_unresolved` | 참조한 산출물이 아직 없음·승인 안 됨·은퇴함 | — | `pmodel run <만드는 단계>` 또는 `pmodel decide <approve-…>` |
  | `input_is_sample` | 표본 산출물을 전체 실행 입력으로 씀 | — | `pmodel run <만드는 단계>`(표본 없이) |
  | `upstream_revoked` | 입력의 조상이 철회됨 | — | `pmodel decide <revoked-…>` → 결정 뒤 `pmodel run <단계> --accept-risk <R-…>` |
  | `lineage_unverified` | 입력의 조상 산출물을 찾지 못해 철회 여부를 확인할 수 없음(옮겼거나 지움) | `_retired/` 에서 되돌리거나 그 조상을 다시 만듦 | 또는 `pmodel decide <revoked-…>`(accept_risk — 그 조상 id) → `pmodel run <단계> --accept-risk <R-…>` |
  | `registry_invalid` | 사건 장부(`output/_registry/*.jsonl`)에 읽지 못하는 줄 | 그 파일·줄(사람이 확인 — 장부 줄은 지우지 않으므로 손상 원인부터) | 고친 뒤 같은 명령 |
  | `sealed_decision_missing` | 봉인 시험을 열 결정이 없음, 또는 `--open-sealed` 에 준 번호가 그 단계·등급의 열기 결정이 아님(지금 코드 — D2-0159) | 단계 또는 명령 줄(`--open-sealed`) | `pmodel decide <sealed-…>` → `pmodel run <단계> --open-sealed <R-…>` |
  | `sealed_stage_mismatch` | 이 단계는 그 봉인 tier 를 열 수 없음 | recipe.yaml 의 `opens_sealed`·입력 | 같은 명령 |
  | `sealed_already_opened` | 이미 한 번 연 시험(시작된 뒤 끊김·끝남, 또는 모델·설정이 바뀜) | — (다시 열 수 없음 — 설계 §7) | `pmodel show access` |
  | ~~`sealed_gates_not_frozen`~~ | **삭제 예정(D2-0428 — 판정용 frozen 게이트 요구가 없어져 낼 곳이 없음; 구현 회차가 오류 목록·`cli_ko.toml`·시험에서 함께 지움)**. 옛 뜻: 봉인 시험을 열 단계의 판정 기준이 아직 고정(사전 등록)되지 않음 | — | — |
  | `sample_not_supported` | 이 도구는 표본 옵션을 받지 않음 | 명령 줄의 `--sample`/`--limit` | 옵션 없이 같은 명령 |
  | `tool_protocol_missing` | 도구가 spine 실행 규약을 받지 않음 — 같은 단계·같은 도구면 실행 이름을 모아 한 문제 | `docs/tools/<실제 도구 이름>.md` 1절(단독 명령 표) | 도구 단독 명령(칠 수 있는 한 줄은 다음 회차 — §5.17) |
  | `rights_purpose_blocked` | 배포 목적인데 시험용 권리만 있는 입력 | config.local.yaml `project.purpose` 또는 sources.toml 권리(사람 결정) | 같은 명령 |
  | `decision_invalid` | 결정 장부 줄이 틀림, **또는 명령 줄이 준 결정 번호**(`--accept-risk`·`--preregistration`)가 장부에 없거나 종류·대상이 맞지 않음(D2-0157 ② 보충 — 지금 코드·시험 그대로; 문구는 갈래 `decision_invalid.ref` — §5.11.6 ⑨). `--open-sealed` 의 틀린 번호는 `sealed_decision_missing`(1). `decide` 의 없는 **항목 이름**·받지 않는 **선택**은 `input_invalid` | 장부 줄 손상이면 `recipes/<레시피>/ledger/decisions.jsonl` 그 줄, 결정 번호 문제면 **명령 줄**(그 옵션 — 결정 장부를 고칠 곳으로 두지 않음, §5.11.6 ③) | 장부 줄이면 같은 명령, 결정 번호면 `pmodel decide`(목록·결정 번호를 얻는 곳) |
  | `params_table_mismatch` | tool.toml `[parameters]` ≠ 생성물 | 도구 파라미터 모델 | `pmodel tool <도구> --params-table --write` |
  | `gate_failed`·`gate_indeterminate`·`promotion_refused` | 게이트 미달·판단 불가·승격 거부(이유 한 줄) | — | `pmodel decide <approve-…>` |
  | `run_failed` | 도구 실패(분류·회복 문구는 tool.toml `[errors]`) | 회복 문구가 말하는 곳 | 같은 명령(이어서 함) |
  | `unclassified_failure` | 분류 안 된 실패(도구 결함) | 실행 기록 폴더(`output/_runs/<단계>/<run>/` — status.json·attempt 로그) | 저장소 이슈로 알리고, 고친 판으로 같은 명령 |
  | `executor_unavailable` | 실행기를 쓸 수 없음(ssh 항목·공유 디스크) | pmodel.toml `[hosts.<이름>]` 또는 config.local.yaml `compute.external_gpu.enabled` | 같은 명령 |
  | `environment` | 분류되지 않은 환경 오류(디스크·권한 등 — 예외 계층의 EnvironmentError) | 문구가 말하는 자리 | 같은 명령 |
  | `tool_not_found` | `tools/<도구>/tool.toml` 없음 | 레시피의 tool 이름·저장소 | 같은 명령 |
  | `index_failed` | 색인을 만들지 못함 | 출력 디스크 | `pmodel index` |
  | `already_running` | 같은 run 이 돌고 있음 | — | 기다리거나 `pmodel run <단계> --cancel` |
  | `cancelled_by_user` | 확인 질문에서 취소함(거절·빈 입력·입력 끝) | — | 같은 명령을 다시, 또는 `--yes` |
  | `run_record_invalid` | 실행 기록(`plan.json`·`status*.json`) 또는 봉인 토큰 파일(`output/_registry/access/tokens/<hash>.json`)을 읽지 못함 — 끝났는지·소비됐는지 판정할 수 없음 | 그 파일(사람이 확인 — 손상 원인부터) | 고친 뒤 같은 명령 |

  문구는 세 줄(철학 원칙 7): 「무엇이 없나/틀렸나」·「어디를 고치나(파일·키)」·「다음 명령」 — 화면에서는 「무엇이 / 왜 / 다음에 무엇을」 세 줄로 냄(§5.11.1 ⑥). traceback 은 화면에 내지 않고 attempt 의 events·도구 status.json 에. **사람용 출력은 자르지 않음**(긴 문구·목록도 끝까지 — 글자 수 상한 없음). 대화형 확인(`next`·`decide`)에서 기본값 없는 질문의 빈 입력·입력 끝(EOF·Ctrl-D)은 **취소**(끝 코드 5, traceback 없음)(D2-0145; 기본값·터미널 아님은 위 next 의 갈래, D2-0146).

#### 5.11.1 사람용 화면 — `--json` 이 없을 때 (P0 spine 2회차, D2-0149)

독자는 기관 운영자(기계 학습 전문가 아님)입니다. `--json` 출력의 **키·모양은 바꾸지 않습니다**(기존 시험 그대로). 값 가운데 바뀌어도 되는 것은 **§5.11.6 ① 의 닫힌 목록**뿐입니다(문제·알림 글, 결정 항목·실행 이유 글, 새 기록의 게이트 이유 글, 가둔 단계 결과, 문제 코드 값 셋, 다음 명령 값, 출력 역할이 빠진 완료의 단계 state). 문장의 정본은 문구 파일 `packages/pmodel-core/src/pmodel_core/spec/cli_ko.toml`(§5.11.3) — 이 절은 **꼴과 규칙**만 적고 문장을 되풀이하지 않습니다.

① **화면에 내지 않는 것**(→ `--json` 과 `show` 에만): 문제·알림 코드, 단계 상태·실행 결과 상태·도구 프로세스 상태의 키, 판정 3값(PASS 등), 결정 항목·결정의 종류 키, 접근 등급 키, 별칭 키(이 셋은 「한국어(키)」 꼴로만 — §5.11.6 ③), 실행 장소 키(local·ssh), 필드 이름(content_id·run_key·gate_version·error_type 등), 파이썬 표기(`None`·`True`·`False`·repr 따옴표), traceback, JSON 덩이. 화면은 그 자리에 문구 파일 `[name.*]` 의 한국어 이름을 냅니다.

② **글자 그대로 남기는 것 = 사람이 치거나 고치는 글자**: `pmodel …` 명령 줄, 단계·실행(run)·도구 이름, 항목 이름(`approve-1a2b3c4d`)·결정 번호(`R-…`), `--choose` 의 값, 파일 경로, 설정 키(`project.purpose`), 권리 행위·값. 이름 표가 있는 것은 **「한국어(글자)」** 꼴(`승인(approve)`, `학습(train) = 시험용만(poc_only)`) — `[screen].choice`·`right`.

③ **산출물을 부르는 꼴**: content_id 대신 `<도구>/<이름>/<판 12자>`(그대로 `pmodel show` 에 칠 수 있음 — `[screen].artifact`), 디렉터리를 모르고 content_id 만 있으면 「판 <12자>」(`version_id`). 참조 `art://<도구>/<이름>@<별칭>` 은 「<도구>/<이름> 의 <별칭 이름>」(`[screen].ref`, `[name.alias]` — `v<N>` = 「N번째 판」). 이 바꾸기는 **렌더러 한 함수**가 `resolver._REF` 꼴에 맞는 글자만 바꿉니다(자유 글의 낱말을 찾아 바꾸지 않음).

④ **자르지 않음**(§5.11 끝 문단 그대로) — 다음 명령 목록도 전부 냅니다(지금 `_emit` 의 `nxt[:5]` 를 없앰). 같은 줄은 한 번만(지금의 중복 제거 그대로).

⑤ **출력 순서(모든 명령)**: 본문(명령별, ⑧) → 알림(⑦) → 문제 블록(⑥) → 문제가 있으면 `[screen].json_hint` 한 줄 → **맺음 줄** `결과: <끝 코드 이름> (끝 코드 N) — <다음 행동>`(`[exit.N]` 의 name·todo — N ≠ 0 일 때만) → **다음 명령 목록**(`다음 명령` 머리 + 한 줄에 하나). 화면의 마지막 줄은 늘 다음 명령(있으면)입니다.

⑥ **문제 블록 — 「무엇이 / 왜 / 다음에 무엇을」**: 문제 코드 하나에 한 블록(같은 코드가 여럿이면 한 블록, 나온 순서):

```
[문제] <[problem.<코드>].what>
  무엇이: <문제의 message>              ← 문제마다 한 줄(where 가 문제마다 다르면 줄 끝에 「(<at>: <where>)」)
  왜: <[problem.<코드>].why>
  다음에 무엇을: <[problem.<코드>].todo> <at>: <where>   ← where 가 모두 같을 때만 여기에
```

- `at` = `[problem.<코드>].at`(없으면 「고칠 곳」). where 가 비면 그 꼬리를 뺍니다.
- 문제의 `next`: `pmodel ` 으로 시작하면 다음 명령 목록으로, 그 밖의 글이면 「다음에 무엇을」 줄 끝에 붙입니다. 단 **두 낱말은 명령 줄로 바꿉니다** — 정확히 「같은 명령」 = 사용자가 낸 명령 줄(`pmodel` + `--json` 을 뺀 argv), 정확히 「옵션 없이 같은 명령」 = 거기서 `--sample <값>`·`--limit <값>` 도 뺀 줄(막힌 옵션을 다시 내지 않게). 그래서 코드가 내는 「같은 명령」 류 next 는 이 두 꼴로 맞춥니다(지금 `recipe.NXT` 「고친 뒤 같은 명령」·「같은 명령(이어서 함)」 → 「같은 명령」, `sample_not_supported` → 「옵션 없이 같은 명령」; `sealed_sample_refused` 의 결정 없는 갈래는 `pmodel decide` — §5.11.6 ④ — 고치는 내용·이어서 함은 표의 todo 가 말함). §5.11 세 줄 표의 「다음 명령」 칸의 「같은 명령」 류 글은 이 두 꼴의 뜻입니다.
- 문제의 message 는 **구체 값만**(어느 단계·실행·입력·키와 그 값) 담고, 일반 문장은 표가 냅니다 — 지금 message 안의 판정 값·상태 키·`attempt N`·`error_type None` 같은 내부 표기는 이름 표로 바꿔 씁니다(구현 몫, §5.11.3 (h) 가 잡음). `run_failed` 는 도구 tool.toml `[errors]` 의 recovery(고치는 법)를 message 끝에 싣고 next 는 「같은 명령」(도구의 오류 이름은 도구 문서의 표와 맞대 보는 이름이라 남김). 다듬어도 되는 `--json` 값의 범위는 §5.11.6 ① 하나가 정본입니다(실행 이유 글도 기존 시험이 단언하는 낱말을 남기고 다듬음). 「같은 명령」 류 next 의 지금 변형(내가 센 것 아님 — 재감사가 센 것: 「고친 뒤 같은 명령」·「그 파일을 확인한 뒤 같은 명령」·「그 줄을 복구한 뒤 같은 명령」·「고친 판으로 같은 명령」·회복 문구 끝의 「— 같은 명령(이어서 함)」 등)은 모두 두 꼴로 맞추고, 앞의 고치는 말은 표의 todo 가 맡습니다 — 구현은 `grep -n '같은 명령' packages/pmodel-core/src` 로 전수.

⑦ **알림(막지 않음)**: `알림 N건(막지 않음)` 머리 + 줄마다 `- <[alert.<코드>].what> <message> → <next>`(`[screen].alert_next`), next 가 없으면 `- <what> <message> — <[alert.<코드>].todo>`(`[screen].alert`). 알림 코드가 `[alert]` 에 없고 `[problem]` 에 있으면 그 what 을 씁니다. 알림의 message 도 구체 값만(⑥과 같음).

⑧ **명령별 본문**:

| 명령 | 본문 |
|---|---|
| `status` | 머리 `레시피 <이름> — 단계 N개 (<상태> n · …)`(상태 수는 나쁜 쪽부터, 0 인 상태는 뺌) → 단계마다 `<단계>: <상태 이름>`. **막힘은 `막힘(<짧은 이유>)`** — 짧은 이유 = 그 단계 첫 문제 코드의 `[blocked_reason]`, 없으면 그 코드 끝 코드의 `[exit.N].short`(예: 권리 → 「막힘(권리)」). 끝남·꺼짐이 아닌 단계는 아래에 이유(`reasons` 전부, `- ` 줄)와 `→ <다음 명령>`(그 단계 next 전부). **문제가 있고 실행 행이 없는 막힌 단계**(§5.11.4 가두기든 앞 단계 산출물 없음이든 — §5.11.6 ⑥)는 이유 줄 대신 그 단계 문제마다 `무엇이: <message>` 와 `다음에 무엇을: <[problem].todo> <at>: <where>`(where 가 비면 꼬리 없이 — `problem_todo_noat`) 두 줄(「왜」는 `pmodel show <단계>` 에서 — 한 화면에 단계가 많으므로), next 의 「같은 명령」은 `pmodel run <그 단계>` 로 바꿔 `→` 줄에(`[screen.status].problem_what`·`problem_todo`). 끝에 경로 표(`[name.path]` 이름·경로·출처, 없으면 「아직 없음」). |
| `run`·`tool` | 머리 + 실행마다 `<실행>: <실행 결과 이름>(시도 N, 이어서 함)` + 산출 역할마다 `<역할>: <산출물>`(재사용이면 표시). 꺼짐은 그 사유. 게이트 판정·승격은 다시 싣지 않음(D2-0144 ② — 문제·다음 명령이 말함). |
| `next` | §5.11 「next 의 갈래」대로: 모두 끝남 = `[screen.next].all_done` · 실행 가능·낡음·실패 = `다음 단계: <단계>(<상태 이름>)` + 실행 계획(지금의 글자 나무 꼴 — 입력은 `역할 = <산출물>`, 없으면 「없음」, 실행 장소는 `[name.executor]`) + 알림 + 확인 질문, 터미널 아님 = 계획 + `not_tty` 줄, 실행했으면 이어서 `run` 의 본문 · 결정 대기·막힘·실행 중 = 머리 + 문제 블록. |
| `decide` | 목록: `사람이 정할 일 N건`(없으면 `none`) + 항목마다 `n. [<항목 이름>] <종류 이름> — 단계 <단계>` · `대상:`(산출물 꼴 — refs.path 가 있으면 그것, 실행이면 「실행 <run>」, 기준이면 「판정 기준 <gate id>」, content_id 만이면 「판 12자」) · `이유:` · `고를 수 있는 것: 승인(approve) · 거절(reject)` · (승인·다시 적용 항목은) `볼 것: pmodel show <산출물>` · `명령: <decide_line>`(근거·결정권자 자리는 §5.11.6 ⑤). 터미널 아님 = 목록 + `not_tty`. 결정 뒤 = `결정을 장부에 남겼습니다: <R-…> — <결정 종류 이름>`(효과 없는 선택은 `no_effect`) + 다음 명령. |
| `show` | **키를 남기는 명령**(① 의 예외): 한국어 머리 한 줄(`[screen.show]`) + 결과를 들여쓴 `키: 값` 꼴(JSON 괄호·따옴표 없이 YAML 블록 꼴, 키 순서는 `--json` 과 같음, 유니코드 그대로). 문제·알림·다음 명령은 다른 명령과 같은 한국어 꼴. |
| `index` | `built` 또는 `--check` 가 같으면 `same` 한 줄(요약값은 `--json` 에만). 다르면 문제 블록. |

⑨ **명령 줄 해석 오류**(argparse): 영어 문구를 내지 않습니다. `ArgumentParser.error` 를 덮어 `input_invalid` 문제 하나로 — 무엇이 = argparse 문구를 `[argparse]` 표의 부분 문자열로 바꾼 것(맞는 것이 없으면 원문), at = 「고칠 곳」, where = 「명령 줄」, next = `pmodel <하위 명령> --help`(하위 명령을 모르면 `pmodel --help`). 끝 코드 2, 표준 출력, argparse 의 영어 usage 줄은 내지 않음. argv 에 `--json` 이 있으면 `--json` 꼴(command = 알아낸 하위 명령, 모르면 null). 모르는 하위 명령(지금 `main` 의 한 줄 — 끝 코드 2)도 같은 `input_invalid` 블록 + 가까운 명령 제안.

#### 5.11.2 도움말 `--help` (D2-0150)

- 모든 글은 문구 파일 `[help]`. 영어 머리(`usage:`·`positional arguments`·`options`·`show this help message and exit`)를 내지 않음 — `add_help=False` 로 만들고 한국어 `-h/--help`(`[help].help`), 인자 묶음 제목 `positionals`·`options`, 사용법 머리 `usage`, 하위 명령 묶음 제목 `commands`.
- 최상위 `pmodel --help` = `description` + 하위 명령 목록(`cli.COMMANDS` 순서, 명령마다 `[help.<명령>].summary`) + 끝 코드 표. `pmodel <명령> --help` = 그 명령의 `description` + 인자(`[help.<명령>.args]` 의 metavar·text — 켜기 선택지는 metavar 없음) + `--json`(모든 명령에 같은 `[help].json`) + 끝 코드 표.
- 끝 코드 표(epilog) = `[help].epilog_head` + 0~8 을 `epilog_row` 꼴로(`[exit.N]` 의 name·todo). 최상위와 모든 하위 명령 끝에 같은 표.

#### 5.11.3 문구 파일 규칙 (구현 spine-builder · 시험 test-engineer, D2-0149)

- **자리**: `packages/pmodel-core/src/pmodel_core/spec/cli_ko.toml`(타입 사전 `types.toml` 옆, 패키지 데이터 — wheel 에 들어감, 코드 줄 상한 §5.15 에 세지 않음). 형식 TOML, 머리 `schema = "pmodel.cli-text/1"`. 읽기는 `importlib.resources`(spec.py 가 types.toml 을 읽는 방식과 같음), 프로세스에서 한 번 — **로더는 `spec.py` 에 하나**(cli 밖 모듈도 이름 표를 같은 길로 씀, §5.11.6 ③). ingest 소스 digest(`tools/ingest/src`)와 무관 — ingest 산출물 26개에 영향 없음.
- **한 곳**: 사람용 문장은 이 파일에만 둡니다. `cli.py` 에 한국어 문장 상수를 새로 두지 않고, 지금 있는 것(`EXIT_CODES` 의 뜻·다음 행동 글, `ask` 의 질문 글, `main` 의 모르는 명령 글, `_parser` 의 description, `cmd_next`·`cmd_decide` 의 화면 글)을 이 파일로 옮깁니다. `EXIT_CODES` 는 **숫자 → 문제 코드 묶음의 정본**으로 남습니다(글 칸을 지우거나 이 파일에서 채우는 것은 구현 선택). `runner.STATE_KO` 의 값 = `[name.stage_state]`(같은 값이라 `--json` 의 `state_ko` 불변 — runner 가 이 파일을 읽거나 시험이 같음을 확인, 구현 선택).
- **런타임 규칙 — 화면 문구 때문에 명령이 실패하지 않음**: ① 문제 코드가 `[problem]` 에 없으면 what = 그 끝 코드의 `[exit.N].name`, why·todo = `[exit.N].todo` 로 대신하고 코드는 화면에 내지 않음 ② 이름 표에 없는 값은 값 그대로(내부 키가 새는 것은 시험 (h) 가 잡음) ③ 채울 값이 없는 자리표시는 `<?이름>` 으로(KeyError 로 죽지 않음 — 시험 (f) 가 잡음) ④ 파일 자체를 읽지 못하면(패키지 손상) 사람용 출력만 영문 키 그대로의 최소 꼴로 내고 끝 코드는 그대로(`--json` 은 이 파일을 읽지 않음).
- **문구 갈래**: `[problem.<코드>.<갈래>]`·`[alert.<코드>.<갈래>]` — 고르는 규칙은 §5.11.6 ⑨(`Problem.variant`, `--json` 에 싣지 않음).
- **자리표시**: 이름은 이 파일이 정본이고 구현은 문구마다 적힌 이름을 모두 채웁니다. `[problem]`·`[alert]` 문장에는 자리표시가 없습니다. 새 자리표시·새 문구 키는 계약 변경(contract-designer).
- **시험이 확인하는 폐포**(test-engineer — 정적 검사는 빠른 묶음):
  - (a) `[problem]` 키 = `EXIT_CODES` 의 모든 문제 코드(같은 집합), `[exit]` 키 = `EXIT_CODES` 의 숫자.
  - (b) `[alert]` 키 = 코드가 알림으로 내는 코드 집합(`pilot_missing`·`extrapolation_exceeded`·`rights_pending`·`tool_protocol_missing`·`stage_unreadable`) — 빠진 것도, 쓰이지 않는 것도 금지.
  - (c) `[help]` 의 명령 = `cli.COMMANDS`, `[help.<명령>.args]` 키 = `cli.ARGS` 의 인자(꼬리표 `! + ? * :int` 를 뗀 이름).
  - (d) 이름 표의 키 = 코드의 닫힌 목록: `stage_state` = `runner.STATES` · `run_state` = run 결과의 `state` 값 전부(§5.11 `--json` run 결과 — 지금 completed·reused·failed·precheck_ok·precheck_failed·cancelled·skipped·already_done — `already_done` = 「끝남」(단독·호환 포함) run 을 다시 띄우지 않고 셈, 2026-10-31 §5.20 ②) · `executor_state` = `executor.STATES` · `outcome` = 판정 3값 · `decide_kind` = 결정 항목 종류 5(approve·revoked·sealed·frozen·replay) · `choice` = 종류별 선택 전부 8(§5.11 decide 항목 표 — 철회는 항목이 아님, §5.11.6 ⑦) · `decision_kind` = `decisions.KINDS` · `tier` = `access.TIERS` · `alias` = `registry.ALIASES` + `v` · `rights_level`·`rights_action` = `manifest.RIGHT_LEVELS`·`RIGHT_ACTIONS` · `gate_status` = `gates.STATUSES` · `path` = `config.PATH_KEYS` · `executor` = 실행기 `kind` 값(local·ssh).
  - (e) `[blocked_reason]` 키 ⊆ 문제 코드.
  - (f) 아래 (h) 의 시나리오 출력에 `<?` 가 없음(채우지 않은 자리표시).
  - (g) 분야 중립: 이 파일도 `pmodel_testing.static.domain_vocab_hits` 0(spine 소스 전체 검사에 이미 듦 — 확인만).
  - (h) **누출 검사**: 사람용 출력(지금 수용 시험의 상황들 — 실행·실패·막힘·결정 대기·권리 막힘·봉인 이미 엶·명령 줄 오류·모르는 명령 — 을 `--json` 없이 한 번 더)에 없어야 하는 것: 모든 문제·알림 코드(낱말 단위), `[name.stage_state]`·`run_state`·`executor_state`·`outcome` 의 키(낱말 단위, `pmodel …` 명령 줄과 경로 안은 뺌), `content_id`·`run_key`·`gate_version`·`error_type`·`merkle:sha256:`·`None`·`Traceback`, 줄머리 `{`, 그리고 **`[name.tier]` 의 final_aux·final_heldout, `[name.decision_kind]` 의 open_sealed·gate_change, `[name.alias]` 의 gate_passed**(낱말 단위 — 「한국어(키)」 꼴의 괄호 안, 명령 줄, `show` 본문은 뺌; easy·main·approved 처럼 일반 낱말과 겹치는 키는 넣지 않음). 시나리오에 **끊긴 시도**(rc 파일 없는 attempt)·봉인 표본 요청·봉인 결정 없음·권리 막힘·pmodel.toml 없음을 더함(§5.11.6). 금지 집합은 이 파일의 표에서 만듭니다(표가 넓어지면 검사도 넓어짐). `show` 의 본문은 이 검사에서 뺍니다(①의 예외).
  - (h') 실행 장소: `next` 계획 줄의 실행 장소 칸은 `[name.executor]` 의 값(낱말 검사로는 `config.local.yaml` 의 local 과 갈리지 않아 구조로 봄).
  - (l) 「같은 명령」 정규화: 코드가 내는 문제의 next 가운데 「같은 명령」을 품은 것은 정확히 「같은 명령」 또는 「옵션 없이 같은 명령」(코드 grep). 화면 검사는 **문제의 message·next 에서 온 글**에 「같은 명령」 변형이 남지 않음을 봄 — 문구 파일의 todo 문장(「같은 명령을 다시 냅니다」 등)은 빼고 봄(C6).
  - (m) 결정 자리: `decide … --evidence "(근거 한 줄)" --by "(결정권자 이름)"` 그대로 → `input_invalid`·장부 줄 0(음성 대조: 거부를 없애면 장부에 줄이 생겨 실패).
  - (n) 고친 한 줄: 입력 문제 시나리오(§5.11.6 ④ 의 예 전부)에서 다음 명령이 비지 않고 낸 줄과 다름.
  - (o) 철회 한 걸음: `decide --revoke <대상> --reason … --evidence … --by …` 한 번으로 결정 `revoke`·revoke 사건이 생기고 목록에 철회 항목이 없음; 근거 없이 → `input_invalid`·장부 줄 0.
  - (i) `--help`(최상위·7 명령): `usage:`·`options:`·`positional arguments`·`show this help` 없음, 끝 코드 표 0~8 있음, 인자마다 문구 있음.
  - (j) `--json` 출력의 키 집합은 이번 회차 전과 같고, 끝 코드는 §5.11.4 가 바꾼 경우(한 단계에 가둔 문제가 있는 `status`·`next`·`decide` 목록) 밖에서 같음(기존 시험 그대로 통과 — 음성 대조 아님, 회귀). 기존 시험 가운데 바뀌는 끝 코드를 단언하는 것은 test-engineer 가 §5.11.4 에 맞춰 고침(지금 grep 으로 찾은 것 없음 — `run_record_invalid` 의 status 2 는 그대로).
  - (k) 문제 블록은 문제 코드마다 「무엇이」·「왜」·「다음에 무엇을」 세 머리를 모두 가짐, 맺음 줄 `결과:` 는 끝 코드 ≠ 0 일 때만 하나.
- **음성 대조**(같은 시험이 일부러 깨뜨린 판을 잡는지): `[problem]` 항목 하나 지움 → (a), 렌더러가 문제 코드를 화면에 냄 → (h), `ARGS` 에 인자 하나 더하고 도움말을 안 씀 → (c), 이름 표 키 하나 바꿈 → (d), 자리표시 오타 → (f), `add_help` 를 되살림 → (i).

#### 5.11.4 끝 코드 규약 — 명령별, 그리고 `status` 의 막힌 단계 (D2-0151)

끝 코드 숫자의 뜻(§5.11 끝 코드 표)은 그대로이고, **명령마다 끝 코드가 무엇에 대한 답인지**를 정합니다.

| 명령 | 끝 코드가 답하는 것 | 0 | 0 이 아님 |
|---|---|---|---|
| `run`·`tool` | 그 실행의 결과 | 실행했거나 재사용(승인 대기도 0) | 첫 문제의 코드 |
| `next` | 고른 단계에 한 일 | 실행해 성공 · 모두 끝남 · 터미널이 아니어서 계획만 | 실행했으면 `run` 의 것, 못 했으면 그 단계 첫 문제의 코드(결정 대기 1 · 앞 단계 7 · 권리·레시피 2 · 실행 중 4 · 봉인 이미 엶 8), 취소 5 |
| `status` | **보고를 끝까지 냈는가** | 모든 단계(또는 `--stage` 의 단계)의 상태를 냄 — **어느 단계가 막힘·실패·결정 대기여도 0** | 보고 전체를 낼 수 없을 때만: 묶음 로드 실패(`outdated_key`·`config_*`·`settings_missing`·`recipe_invalid`·`gate_spec_invalid` 2, `tool_not_found` 3 — 단계 계산 전) · 가두지 않는 문제(아래) · `--stage` 이름 틀림(`input_invalid` 2) |
| `decide`(목록) | 목록을 냈는가 | 목록(비어도) · 터미널이 아니어서 목록만 | `status` 와 같은 경우만 |
| `decide`(결정 — 철회 `--revoke` 포함) | 결정을 남겼는가 | 남김 · 효과 없는 선택 | 첫 문제의 코드(없는 항목·받지 않는 선택·채우지 않은 자리 = `input_invalid` 2) |
| `show <단계>` | **그 단계의 첫 문제** | 그 단계에 문제가 없음 | 그 문제의 코드 — 스크립트가 막힌 이유를 숫자로 받는 길(`status` 는 0 이므로) |
| `show` 그 밖 | 대상을 보였는가 | 보임 | 없는 대상 `input_invalid` 2 · `<도구>/<이름>@<별칭>` 의 판이 아직 없음 `ref_unresolved` 7(§5.11.6 ① 6) · `--verify` 실패 `artifact_invalid` 2 |
| `index` | 색인 | 만듦 · `--check` 같음 | `index_differs` 1 · `index_failed` 3 |

- **단계에 가두기(`status`)**: 한 단계의 상태를 계산하는 동안(그 단계의 계획 `plan_stage` · 그 단계의 결정 항목 찾기 `pending_decisions(stages=[그 단계])` — 실행 기록 읽기는 넣지 않음, 아래 「가두지 않는 것」) 난 spine 문제(문제 목록을 가진 `PmodelError`)는 **그 단계에 가둡니다** — 그 단계 = 막힘(`reasons` = 문제의 message, `next` = 문제의 next — 정확히 「같은 명령」이면 `pmodel run <그 단계>` 로 바꿔 넣음, `status` 를 다시 내라는 뜻이 아니므로), 나머지 단계는 끝까지 계산합니다. 화면은 `막힘(<짧은 이유>)`(§5.11.1 ⑧ — 권리면 「막힘(권리)」). **같은 문제 코드가 두 시점에 날 수 있음**: `recipe_invalid`·`ref_invalid`·`sealed_stage_mismatch` 는 묶음 로드 때(레시피 모양 검사 — `recipe._recipe_problems`, pmodel.toml·tool.toml 읽기) 나면 `status` 전체가 그 끝 코드로 끝나고(위 표), 한 단계의 계획 때(`plan_stage` — 그 실행의 출력·원천·입력 검사) 나면 그 단계에 가둡니다(「막힘(레시피 오류)」, 끝 코드 0). 가르는 기준은 코드가 아니라 **난 자리**입니다(예: 기존 시험 `test_p0_sealed.py` 의 `opens_sealed` 잘못 = 로드 때 → 2 그대로; 한 실행의 `outputs` 이름 잘못 = 계획 때 → 그 단계만 막힘·0). (2회차 전 결함 — 2회차 구현으로 고침: `stage_status` 는 자기 `_plans` 의 `RecipeError` 는 잡았지만, 그 안에서 부르는 `pending_decisions` 의 `_plans` 는 `UpstreamRevoked`·`RefError` 만 잡아 `rights_purpose_blocked`(`RecipeError`) 가 위로 새고 `status` 전체가 끝 코드 2 로 끝났음 — 2026-10-22 재현, 배포 목적 + 시험용 권리 원천.)
- **가두지 않는 것**: 전역 문제 코드 `registry_invalid`·`decision_invalid`·`environment` — 어느 단계에서 나도 `status` 전체를 그 코드로 끝냅니다(모든 단계가 같은 파일·같은 기계에 걸려, 같은 문구를 단계마다 되풀이하지 않음). **`run_record_invalid` 도 가두지 않습니다** — 실행 기록·봉인 열쇠 파일이 깨지면 끝났는지·열쇠를 썼는지 판정할 수 없어, 손상 원인을 사람이 먼저 보도록 `status` 전체를 끝 코드 2 로 멈춤(D2-0146 ③ 그대로, 기존 시험 `test_runner_impl.py` 의 status 2 그대로). 그리고 `PmodelError` 가 아닌 예외(분류 안 된 실패 — 삼키지 않음, `errors.py` 머리 규칙).
- **`--json` 은 모양 불변**: 가둔 단계의 행은 `state` = `blocked`, `state_ko` = 「막힘」, `reasons`·`next` 에 문제의 message·next. 맨 위 `problems` 는 비고 `ok` = true, `exit_code` = 0. 문제 코드가 필요한 스크립트는 `pmodel show <단계> --json` 의 `problems`.
- **같은 가두기를 쓰는 곳**: `next` — `next_stage` 가 단계마다 가둔 상태를 보고 첫 미완 단계를 고르므로 **다른 단계의 문제로 `next` 가 끝나지 않음**; 고른 단계가 가둔 막힘이면 그 문제의 코드로 끝남(권리면 2). `decide` 목록 — 단계마다 결정 항목 찾기를 가두고, 찾지 못한 단계마다 알림 `stage_unreadable`(message = 「<단계>: <그 문제의 message>」, where = 단계, next = `pmodel status --stage <단계>`) — 끝 코드 0, 다른 단계의 항목은 그대로 나옴. 이미 나온 승인 항목(그 단계의 끝난 산출물)은 계획 문제와 무관하므로 그대로 냅니다.
- **남의 문제를 가두지 않음**: 한 단계의 계획 중 「앞 단계 승인 항목 찾기」(`_plans` 안의 `pending_decisions(stages=[만드는 단계])` — 다음 명령에 승인 항목 이름을 채우려는 조회)에서 그 **앞 단계**의 문제가 나면, 이 단계에 가두지 않고 조회만 포기해 다음 명령을 `pmodel run <만드는 단계>` 로 둡니다(그 문제는 앞 단계 자신의 행에 나옴 — 이 단계가 「막힘(권리)」로 잘못 보이지 않게). 만드는 단계를 찾지 못하면(레시피에 그 이름을 내는 단계가 없음) 조회하지 않습니다(지금처럼 모든 단계를 훑지 않음 — 문제의 next 그대로).

#### 5.11.5 decide 목록의 「끝남」 판정 — 공용 함수로 (D2-0152)

- **남은 자리**(1회차 남은 일): `runner.pending_decisions` 의 승인(`approve`)·다시 적용(`replay`) 항목은 run 디렉터리의 `status.json` 을 `_outputs` 로 직접 읽어 「끝난 산출물」을 정합니다 — `executor.attempt_complete`(D2-0146 ①, 완료 판정 함수 하나)를 거치지 않습니다. `stage_status` 의 「끝남 → 결정 대기(승인)」 갈래(승인 대기 content_id 와 맞대는 줄)도 같은 `_outputs` 입니다. 그래서 status.json 이 옛 완료를 가리키는데 새 attempt 가 끝나지 않은 경우(그 run 은 실패·실행 중), 또는 manifest 가 있지만 검사(`validate_manifest`)를 통과하지 못한 경우에 `status` 와 `decide` 목록이 서로 다른 답을 냅니다.
- **계약**: 「이 run 의 끝난 산출물」을 내는 함수 하나 — `runner.completed_outputs(bundle, stage, run_id) -> dict[역할, Path] | None`:
  1. 마지막 **전체**(표본·precheck-only 아님 — `_kin(…, False)`) attempt 가 `executor.attempt_complete(output_dir, 그 attempt)` 이면 그 status.json 의 역할 → 산출물 디렉터리.
  2. 전체 attempt 가 하나도 없으면(표본 attempt 만 있어도 — 지금 `stage_status` 의 `not full` 과 같음) **도구 단독 실행**(§5.0 ④·D2-0144 ⑤) 규칙: status.json 이 completed 이고 산출 경로마다 manifest 가 **유효**(`attempt_complete` 가 쓰는 같은 검사 — executor 의 manifest 유효 검사를 공유) 할 때만.
  3. 그 밖 None.
  쓰는 곳: `pending_decisions` 의 승인·다시 적용 항목, `stage_status` 의 「끝남」(되돌림 1회차에 넓힘 — §5.11.6 ⑧)·「끝남(도구 단독 실행)」 갈래와 「결정 대기(승인)」 맞대기. 그래서 `status` 의 「끝남」과 `decide` 목록의 승인 항목이 **같은 함수**로 갈립니다(D2-0146 ① 의 완료 판정 단일화를 decide 까지 넓힘 — 은퇴 판을 끝남으로 세는 예외는 봉인 1회 판정만, 그대로).
- **바뀌지 않는 것**: 낡음은 보지 않습니다 — 끝난 산출물이면 낡은 판이어도 승인 항목이 나옵니다(지금 그대로; 낡음은 `status` 가 말하고, 승인 여부는 사람이 정함). 표본 산출물은 승인 항목이 아님(지금 그대로).
- **확인할 것(조율자 smoke)**: 지금 ingest 산출물 26개가 2. 의 「유효」 검사로도 `status` 에서 「끝남(도구 단독 실행)」 그대로인지.

#### 5.11.6 되돌림 1회차 보충 — 구현 검증에서 나온 규칙 (D2-0155~0157)

구현을 돌려 본 감사(C1~C6·G1~G6·A1~A4)·운영자 점검([1]~[15]) 입력(`work/team/p0-spine-2/R1-audit.md`·`R1-ux.md`)을 닫는 규칙입니다. 앞 절과 겹치면 이 절이 이깁니다.

① **`--json` 에서 바뀌어도 되는 값 — 닫힌 목록**(키·모양은 그대로, 이 목록 밖의 값은 회차 전과 같음):
  1. 문제·알림의 `message`·`next` 글(§5.11.1 ⑥·이 절 ③④). 단 **기존 시험이 단언하는 글은 남김** — 지금 단언 중인 것(재감사가 셈, 구현이 `grep` 으로 다시 확인): message 의 「경로를 정할 수 없다」·「PMODEL_CONFIG」·「받는 꼴」·「YAML」·「<도구>/<이름>/<id12>」·단계 이름.
  2. 결정 항목의 `reason` 글(`item_id` 는 이유와 무관하므로 항목 이름은 그대로)과 결정 명령 줄의 근거·결정권자 자리(이 절 ⑤).
  3. 단계 행의 `reasons`·`runs[].reason` 글 — 내부 표기(`attempt N`·`끝 코드 None` 등)를 걷어 냄. 단 **기존 시험이 단언하는 낱말**(「봉인 이미 엶」·「끝남(도구 단독 실행」·「위험 감수」 등 — 구현이 `grep` 으로 확인)은 남깁니다. 끊긴 시도 = 「시도 N 이 끝나지 않음(도구 끝 코드 없음 — 끊김)」 꼴.
  4. 게이트 판정 기록의 `reason` 글 — **새로 쓰는 줄부터**(`None` 은 「값 없음」으로; 이미 쓴 장부 줄은 고치지 않음 — 장부는 덧붙이기만). 판정·`gate_version`·`outcome` 은 무관. 기존 시험이 단언하는 낱말(「충족·미달·전체가·어긴다·걸친다·미측정」 — `test_gates_impl`)은 남김. 실행 이유의 **줄 전체 일치** 단언(「낡음: 코드 판 변경」 — `test_runner_impl`)도 그대로.
  5. §5.11.4 의 가둔 단계 결과(끝 코드·`ok`·맨 위 `problems`·그 행).
  6. 문제 코드 값 셋: 새 코드 `settings_missing`(이 절 ②), `decide` 의 없는 항목·받지 않는 선택 `decision_invalid` → `input_invalid`(③), `show <도구>/<이름>@<별칭>` 에서 그 별칭의 판이 아직 없을 때 `input_invalid` → `ref_unresolved`(끝 코드 7 — 다음 명령은 그 이름의 승인 항목 줄, 없으면 `pmodel decide`).
  7. `next` 값: `status`·`next` 의 결정 대기 단계의 첫 다음 명령 = `pmodel decide`(목록 — 항목 줄은 그 뒤), `show <단계>` 의 다음 명령 = 끝난 실행의 산출물마다 `pmodel show <도구>/<이름>/<12자>`(⑥).
  8. 단계 행의 `state`: 레시피 출력 역할이 status.json 에 빠진 완료 attempt 는 「끝남」이 아니라 「실패」(⑧ — 도구 결함을 끝남으로 세지 않음).
  9. (spine 정리 회차, §5.18.1) 도구 오류의 문제 코드·끝 코드 재배정 — 새 코드 `human_input_needed`(1) 포함, `problems[].next` 가 도구 recovery 글이 됨.
  10. (spine 정리 회차, §5.18.5) 단계 행 `state` 의 새 값 `awaiting_approval`(「사람 승인 대기」).
② **pmodel.toml 없음 = 새 문제 코드 `settings_missing`**(끝 코드 2 — UX[1]·C5). 처음 쓰는 사람의 첫 화면이라 값 모양 오류(`config_invalid`)와 갈라 머리를 「pmodel.toml 이 없습니다」, 다음에 무엇을 첫머리를 `cp pmodel.toml.example pmodel.toml` 로 냅니다(문구 `[problem.settings_missing]`). `PMODEL_CONFIG` 가 없는 파일을 가리키는 갈래는 이 코드가 아님(`config_invalid` 그대로 — 고칠 것이 환경 변수). 판정: 문제 코드는 `--json` 의 **값**이고 키·모양이 그대로라 「키·모양 불변」 안이며, `EXIT_CODES` 의 닫힌 묶음에 하나 더하는 계약 변경으로 ① 6 에 적습니다. 구현: `config.load_settings` 의 그 갈래가 이 코드의 문제(예외 `ConfigError` 의 하위 — 기존 시험이 잡는 message 머리 「경로를 정할 수 없다」는 남김)를 냄, message = 「경로를 정할 수 없다 — pmodel.toml 을 찾지 못함(찾은 곳: <시작 폴더>와 그 위)」 꼴(환경 변수는 「환경 변수 PMODEL_CORPUS 도 없음」처럼 풀어 씀 — `env X` 꼴 금지), where = 시작 폴더, next = 「같은 명령」. `recipe_invalid` 문구는 레시피·도구 선언만 말함(pmodel.toml 을 빼서 정리).
③ **message 를 쓰는 법**(cli 밖 모듈 포함 — G3·UX[4][7][10][15]):
  - 내부 키를 넣지 않음. 이름 표가 있는 값은 **`spec` 의 이름 함수 하나**로 「한국어(키)」 또는 「한국어」로 씁니다 — 문구 파일 로더를 `cli.py` 에서 `spec.py` 로 옮겨 한 곳에 두고(`spec.cli_text()` 류 — 이름은 구현 선택), `cli` 와 `recipe`·`sealed`·`rights`·`runner`·`gates` 가 같은 것을 부름. 사본 가능 모듈(`access`·`partial`·`lines`)은 부르지 않고 message 에 키를 넣지 않음.
  - 등급·결정 종류는 「최종 보조 봉인 시험(최종 평가 때 한 번만)(final_aux)」·「봉인 시험 열기(open_sealed) 결정」 꼴만. 「고칠 곳: ledger/decisions.jsonl」처럼 손으로 고칠 파일로 읽히는 where 를 결정 장부에 두지 않음 — 결정이 없을 때 where = 단계, 명령 줄이 준 결정 번호가 틀렸을 때 where = 명령 줄(그 옵션), next = `pmodel decide`. 장부 파일 **줄 손상**(`decision_invalid` 의 본래 갈래)만 where = 장부 파일·줄.
  - 권리 막힘(UX[4]): 「원천 <원천 이름> · 단계 <단계> · 실행 <실행>: 배포 목적(deploy)인데 학습(train) 권리가 시험용만(poc_only)」 꼴 — 원천 이름을 넣고, 레시피 내부 경로(`stages.X 의 run Y`)를 쓰지 않고, 행위·값은 「한국어(키)」. where = `recipes/<레시피>/config.local.yaml 의 project.purpose · recipes/<레시피>/sources.toml 의 그 원천`. todo 는 「decide 항목이 아니라 파일로 정함」을 밝힘(decide 가 「정할 일 없음」이라 해도 어긋나지 않게).
  - 도구가 돌려준 숫자는 늘 「도구 끝 코드 N」(pmodel 끝 코드와 섞이지 않게), `None` 은 「값 없음」, repr 따옴표 `'x'` 는 「x」, 반말 꼬리(「…다」·「인가?」·「돌린다」)는 쓰지 않고 명사형으로 맺거나 「— 가까운 이름: X」 꼴. 조사가 갈리는 자리는 「없는 대상: nope」처럼 조사를 피함. 「게이트」 대신 「판정 기준」(화면 낱말 하나).
  - 같은 단계·같은 도구·같은 코드의 문제·알림은 실행 이름을 모아 한 줄(「단계 register 의 실행 10개(law, precedent, …) — 도구 ingest」 — UX[9]). `tool_protocol_missing` 의 where = `docs/tools/<실제 도구 이름>.md` 1절 — 알림으로 낼 때는 where 가 화면에 없으므로 그 경로를 message 에 넣음(알림 todo 고정 문장은 「무엇이」에 적힌 문서를 가리킴).
  - `unclassified_failure` 의 where = 그 실행 기록 폴더(`output/_runs/<단계>/<run>/`), stdout.log 경로는 message 에.
④ **다음 명령 = 「고친 한 줄」**(UX[8]·A1): 사용자 입력 문제(`input_invalid`·`sample_not_supported`·`sealed_sample_refused`·명령 줄 해석 오류)의 다음 명령은
  - ⓐ 고친 한 줄을 알 수 있으면 그것 — 가까운 이름·선택지로 바꾼 줄, 빠진 옵션을 자리(⑤)로 채운 줄(예: `decide --revoke` 에 근거·결정권자가 없으면 그 둘을 붙인 줄 — 「--choose … 모두 있어야」 문구를 쓰지 않음), 틀린 값을 받는 꼴의 예로 바꾼 줄(`--sample lines:3` → `--sample files:1`), 두 조각 대상(`decide --revoke stub-a/items-easy`)은 `pmodel show stub-a/items-easy`(판 목록);
  - ⓑ 모르면 `pmodel <하위 명령> --help`(하위 명령을 알면 그 이름 — `<명령>` 글자를 남기지 않음), 하위 명령도 모르면 `pmodel --help`;
  - ⓒ **낸 줄을 그대로 되풀이하지 않고, 비워 두지 않음**. 없는 결정 항목 이름 → `pmodel decide`(목록).
  - 봉인 시험 단계의 표본 요청(C2)은 열 결정이 없으면 next = `pmodel decide` — 「옵션 없이 같은 명령」은 `sample_not_supported` 에만.
  - 위험 감수 결정 뒤 승인 줄을 찾는 조회(`cmd_decide` 의 `pending_decisions(stages=[…])`)도 단계 가두기를 씀(A2 — 결정은 남겼는데 다른 문제로 끝 코드 2 가 되지 않게).
⑤ **결정 명령 줄의 자리**(UX[6]): 근거·결정권자·철회 이유 자리는 `[screen].evidence_slot`·`by_slot`·`reason_slot` — `"(근거 한 줄)"`·`"(결정권자 이름)"`·`"(철회 이유)"`(큰따옴표 포함 — 그대로 붙여도 셸이 글자로 받음, `<`·`>` 가 없어 파일을 만들지 않음; 도움말 metavar 도 같은 꼴). **`decide` 는 근거·결정권자·이유 값이 이 자리 글(따옴표 뺀 것)과 같으면 `input_invalid` 로 거부**(자리를 채우지 않은 결정·철회 사건이 장부에 영구히 남지 않게). `--revoke` 와 `--choose` 를 함께 주면 `--choose revoke` 만 받고(무시 — 기존 시험 도우미가 붙임) 다른 값은 `input_invalid`. 같은 것의 이름은 하나 — 항목 = 「항목 이름」(`approve-1a2b3c4d`), 결정 = 「결정 번호」(`R-…`), `--by` 의 사람 = 「결정권자」(뜻은 사용자 시나리오 머리 상자 「이 문서의 사람」).
⑥ **화면 세부**:
  - `decide` 목록: 승인·다시 적용 항목은 「명령:」 줄 앞에 `볼 것: pmodel show <도구>/<이름>/<12자>`(`[screen.decide].item_look` — 승인 전에 볼 곳, UX[5] 의 이번 회차 몫). 대상 꼴은 `target_run`·`target_gate`·`[screen].version_id`(G1).
  - `status`: 문제 줄(무엇이·다음에 무엇을)을 내는 단계 = **문제가 있고 실행 행이 없는 막힌 단계**(가둔 문제든 앞 단계 산출물 없음이든 — A3). 경로 줄은 `<이름>: <경로> — 출처: <출처>`(겹괄호 없음).
  - `show <단계>`: 상태 줄 + 다음 명령에 끝난 실행의 산출물마다 `pmodel show <산출물>`(① 7). `show config`·`show access` 가 비면 `config_none`·`access_none` 한 줄(`{}` 를 내지 않음).
  - `tool --params-table`: 같으면 `params_same`, `--write` 면 `params_written`, 다르면 문제 블록.
  - 알림 시제(UX[11]): `pilot_missing` 은 **실행 전 화면**(`next` 계획·확인, `run --precheck-only`)에만 — `run`·`tool` 결과 화면은 내지 않음(이미 시작함; `--json` 의 `alerts` 는 그대로). 알림의 다음 명령은 낼 때의 상태에서 유효해야 함(끝난 실행에 `--cancel` 을 권하지 않음), 표본 측정값이 0 이면 외삽 알림을 내지 않음.
  - 맺음 줄 = `결과: <이름> (끝 코드 N) — <다음 행동>`(마침표 겹침 없음). 「고칠 곳」 은 `[problem].at`(코드마다 — 파일이 아닌 자리는 「단계」·「필요한 입력」 등), 없으면 `[screen].at_default`(G2).
  - argparse(⑨ 보충 — G5·UX[15]): `[argparse]` 표는 위에서부터 차례로 부분 문자열 바꾸기(`"argument "` → 빈 글 — 줄머리의 「argument --run:」을 「--run:」으로), 값의 따옴표 `'x'` 는 「x」, **모르는 옵션이 있으면 그것을 먼저 말함**(빠진 위치 인자보다 앞 — `parse_known_args` 로 먼저 봄).
⑦ **철회 한 걸음**(C1·UX[3]): §5.11 decide 항목 표 아래 문단 — 결정 항목 종류 다섯·선택 여덟, 이름 표에서 `decide_kind.revoke`·`choice.revoke` 를 뺌(`decision_kind.revoke` 는 남음 — 장부의 결정 종류).
⑧ **완료 판정 하나 더 좁힘**(A4): `stage_status` 의 「끝남」도 `runner.completed_outputs` 로 판정(그 run 의 레시피 출력 역할이 status.json 에 모두 있어야 함) — 「끝남인데 승인 항목이 없음」이 생기지 않게. 역할이 빠진 완료 attempt 는 「실패」(이유 「산출 역할 <r> 없음 — 도구 결함」).
⑨ **되돌림 2회차 보충(D2-0159)**:
  - **문구 갈래(variant)** — 같은 문제·알림 코드가 뜻이 다른 두 경우를 가질 때, 코드는 그대로 두고 문구만 가릅니다. `errors.Problem` 에 칸 `variant: str = ""` 를 더하고(**`as_dict` 에는 넣지 않음** — `--json` 키 불변), 문구 파일에 `[problem.<코드>.<갈래>]`·`[alert.<코드>.<갈래>]` 아래 표(what·why·todo·at — 빠진 칸은 갈래 없는 표의 것)를 둡니다. 렌더러는 `<코드>.<갈래>` 표가 있으면 그것, 없으면 `<코드>` 표. 같은 코드라도 갈래가 다르면 문제 블록을 따로 냅니다. 지금 갈래 셋:
    - `decision_invalid.ref` — 명령 줄이 준 결정 번호(`--accept-risk`·`--preregistration`)가 장부에 없거나 종류·단계·대상이 맞지 않음(`decisions.py`·`registry.py`·`runner.apply_decision` 의 그 자리, 그리고 `sealed.issue` 의 `--open-sealed` 결정에 든 사전 등록 번호가 맞지 않는 자리(`decision_invalid`)가 `variant="ref"`). 손편집을 권하지 않는 문구. 갈래 없는 `decision_invalid` = 장부 줄 손상.
    - `config_invalid.env` — 환경 변수 `PMODEL_CONFIG` 가 없는 파일을 가리킴(`config.find_config` 그 갈래).
    - `pilot_missing.plan` — 계획만 보일 때(터미널 아님·`--yes` 없음 — 실행하지 않음, `cmd_next` 가 그 알림에 붙임). 갈래 없는 것 = 실행 직전(확인 질문 앞·`--precheck-only`).
  - **`--open-sealed` 의 틀린 번호는 `sealed_decision_missing`**(끝 코드 1 — 지금 코드 `sealed.issue` 그대로; 계약 표의 「`decision_invalid` 」 적음을 고침). where = 명령 줄(`--open-sealed`), 고칠 곳 이름은 `[problem.sealed_decision_missing].at` 「확인할 곳」(단계·명령 줄 둘 다 맞는 이름).
  - **항목 이름 없이 준 `--choose`** — 조용히 무시하지 않고 `input_invalid`(다음 명령 `pmodel decide` — 목록에서 항목 이름을 고름). `--revoke` 와 함께 준 `--choose revoke` 만 예외(⑤).
  - **알림 문구는 「무엇이」를 가리키지 않음** — 알림 꼴(⑦)에는 그 줄이 없으므로 todo 는 「이 줄에 적힌 …」으로 message 를 가리킴. 외삽 알림 message = 「실행 <run>: <잰 것 이름>(wall_seconds) <값>초 — 표본에서 환산한 값 <값>초의 <배수>배를 넘음(배수 키 compute.extrapolation_alert_factor)」 꼴 — 단위는 잰 것의 단위(초·MB), 배수는 단위 없음, 「외삽」 낱말 대신 「표본 결과를 전체 크기로 환산한 값」.
  - **끝 코드 2 맺음 줄은 고칠 파일을 단정하지 않음**(`[exit.2].todo` = 「화면의 「다음에 무엇을」 줄대로」) — `tool_protocol_missing` 처럼 고칠 파일이 없는 2 와 어긋나지 않게.
  - 시험: (p) 코드가 붙이는 갈래 이름 ⊆ 문구 파일의 갈래 표(정적 — `variant=` 리터럴 grep), 갈래 표의 이름 ⊆ 코드가 붙이는 이름(쓰이지 않는 갈래 금지); `--json` 의 `problems[]` 키에 `variant` 가 없음.

### 5.12 pydantic 정본 → tool.toml `[parameters]` 생성·일치 검사

- 규칙은 하나: **`toolgen.parameters_table(schema)`** 가 `model_json_schema()` 를 tool.toml 인라인 표로 바꿉니다(생성 규칙 = ingest `pmodel_ingest/toolspec.py` 머리말의 규칙과 같음: type·required·enum·default·pattern·min_items·minimum·nullable·items·fields·keys/values/missing·`json_schema_extra` 의 doc·implemented·adapters·one_of 그대로). spine 프로세스는 도구 코드를 import 하지 않고, `schema_of` 가 도구 환경의 하위 프로세스(같은 인터프리터, `PYTHONPATH=<도구>/src`, 오프라인 env)로 `params_model` 의 스키마 JSON 만 받아 옵니다.
- **같은 규칙이 두 곳이 되지 않게**: ingest 는 자기 생성기(`toolspec.py`)를 이미 갖고 있고 바꾸지 않습니다. 계약 시험이 ① 기존: 도구 생성기 결과 = 선언(`test_parameters_equal_generated_table`) ② 새: **spine 생성기 결과 = 같은 선언**(ingest 와 stub 둘)을 봅니다(A08) — 두 생성기가 갈라지면 ②가 빨간불. stub 도구는 자기 생성기를 두지 않고 spine 생성기만 씁니다(시험 ①은 생성기가 없는 도구에서 spine 생성기로 대신 — test-engineer 가 시험을 그렇게 넓힘).
- 명령: `pmodel tool <도구> --params-table --check`(다르면 끝 코드 2 `params_table_mismatch`, 차이를 키마다) · `--write`(tool.toml 의 `[parameters]` 블록만 다시 씀 — 블록 밖 주석·순서는 그대로).

### 5.13 stub 도구 둘 — 자리와 모양

- **자리**: `packages/pmodel-testing/stubs/`(제품 도구가 아니라 시험 fixture — `tools/` 밖이라 workspace 멤버·제품 계약 시험의 도구 목록에 들지 않음). `stubs/stub-a/{tool.toml, src/pmodel_stub_a/{__init__,__main__,cli,params,checks}.py}`, `stubs/stub-b/{…같은 꼴…}`, 작은 레시피 `stubs/recipe-tiny/{recipe.yaml, config.yaml, sources.toml, gates.toml}`, 합성 원천 생성기 `stubs/make_corpus.py`(한글·한자·전각 구두점·이모지 줄, 코드포인트 span 이 있는 레코드 — 원천 발췌 없음). 시험 도우미 `pmodel_testing.smoke.make_repo(tmp_path) -> Path` 가 임시 디렉터리에 저장소 꼴(`pmodel.toml`(recipe = "tiny")·`tools/stub-a`·`tools/stub-b`(복사)·`recipes/tiny/`·`corpus/`)을 만듭니다 — 출력·작업 루트도 그 안.
- **stub 도구는 `pmodel_core` 를 직접 import 합니다**(manifest·keyindex·partial·access — 모두 stdlib 모듈). 제품 도구의 「spine import 금지」(설계 §2.3 규칙 1)는 fixture 에 적용하지 않고, 사본 규약은 제품 도구가 처음 사본을 만들 때 그 도구 회차가 확인합니다.
- **새 타입**(types.toml, `status = "smoke"` — stub 전용, 제품 도구는 생산·소비 금지를 계약 시험이 확인): `smoke_items`(jsonl 샤드, 레코드 `{id, text, spans: [{start, end, text}]}` — checks `smoke.lines_nfc`·`smoke.order_by_id`·`smoke.spans_codepoint`), `smoke_results`(checks `smoke.results_shape`), `smoke_bundle`(checks `smoke.bundle_shape`). offset 코드포인트 계약 시험(A19)이 `smoke.spans_codepoint` 를 함께 씁니다.
- **stub-a** — `[tool] name = "stub-a"`, `commands = ["make"]`, `determinism = "deterministic"`, `seeded = false`, `[run] protocol = 1`, `[source] include = ["tools/stub-a/src"]`. 파라미터(pydantic forbid·frozen): `source`·`adapter`·`inputs`(glob)·`id_fields`(source_entry 가 옮기는 값 — R3)·`rights`(행위 10개, 빠진 것 deny)·`score`(float)·`score_ci`(`[low, high]` | null)·`access_tier`(`easy|main|final_aux|final_heldout` | null)·`sample`·`limit`. 원천은 tiny `sources.toml` 의 `source_entry` 로(기존 R3·R5 경로를 지나게). 산출 역할 `items`(type `smoke_items`) 하나, measures `stub-a.items`·`stub-a.score`·`stub-a.score_ci_low`·`stub-a.score_ci_high`·`stub-a.wall_seconds`·`stub-a.peak_rss_mb`·`stub-a.extrapolated_full`. 원천 파일을 청크(파일 1개)마다 `partial.Partial` 로 처리하고, 끝에 `ArtifactWriter` → `keyindex.record`. 시험용 손잡이는 **env 로만**(params 에 넣지 않아 정체성 밖): `PMODEL_STUB_CRASH_AFTER=<k>`(k 청크 뒤 끝 코드 75 로 죽음 — 재개 시험), `PMODEL_STUB_SLEEP=<초>`(실행 중 시험), `PMODEL_STUB_BREAK=<이름>`(음성 대조: `nondeterministic` = 산출물에 시각을 씀, `omit_source_digest` = derivation_key 의 source_digest 를 None 으로, `rights_escalate` = parent 보다 높은 rights, `open_socket` = 네트워크 연결 시도). `access_tier` 가 있으면 산출물에 `access.json` 을 씀.
- **stub-b** — `commands = ["evaluate", "serve"]`, 같은 규약. `[[produces]]` 둘이 명령별 산출 역할 키를 씀: `results` 는 `commands = ["evaluate"]`, `bundle` 은 `commands = ["serve"]`(§5.1 spec.py — 그래서 evaluate run 의 outputs 는 `{results}`, serve run 은 `{bundle}`). 파라미터는 `suite`(art 참조)·`limit`(정수 | null) — **`sample` 은 받지 않음**(A16 의 `sample_not_supported`). `[[consumes]] type = "smoke_items"; role = "suite"; required = true; carries_rights = true; action = "evaluate"`. evaluate: 입력 `access.json` 의 tier 가 봉인이면 `access.verify`(실패 = 오류 `sealed_access_denied`, 끝 코드 2, manifest 없음), 산출 역할 `results`(type `smoke_results`, measures `stub-b.accuracy`·`stub-b.accuracy_ci_low`·`stub-b.accuracy_ci_high` — 결정적 계산). serve: 산출 역할 `bundle`(type `smoke_bundle`). `PMODEL_STUB_BREAK=skip_access` = 봉인 확인을 건너뜀(음성 대조).
- **tiny 레시피 단계**(시험이 쓰는 이름 — 정본은 그 파일): `make`(stub-a make — run `easy`·`main`·`gate`·`final` 이 각 tier 의 문항 산출물, blocking 게이트 `make.items_min` 하나 → 자동 `gate_passed`) · `evaluate`(stub-b evaluate, `consumes.suite = art://stub-a/items-easy@gate_passed`, advisory 게이트 `evaluate.accuracy`) · `pilot`(`opens_sealed = final_aux`, 입력 items-gate — **D2-0428 뒤 구현 회차가 `kind: report` 단계로 바꾸고 frozen blocking 게이트 `pilot.accuracy_min` 을 뺌**: 옛 문안은 이 게이트가 있어야 열린다고 했고 A28 ① 이 그 frozen 을 끈 사본으로 음성 대조했음 — §5.7 ④ 삭제) · `report`(`kind = report`, `opens_sealed = final_heldout`) · `serve`(`kind = serve`, stub-b serve). tiny config.yaml 은 그 기준값만 가짐.
- **네트워크 차단**: 시험 프로세스는 pytest-socket(`--disable-socket`), 하위 프로세스(도구)는 `pmodel_testing/netblock/sitecustomize.py` 를 `PYTHONPATH` 앞에 둔 env(`socket.socket.connect` 를 AF_UNIX 밖에서 거부) — spine 실행기는 바깥 env 의 PYTHONPATH 를 지우지 않고 앞에 도구 src 만 더하므로 그대로 이어짐.

### 5.14 수용 시험 목록 (P0 「완료(필수)」 → 시험, 항목마다 음성 대조)

자리: spine 단위 시험은 `packages/pmodel-core/tests/test_p0_*.py`, 계약·smoke 는 `packages/pmodel-testing/tests/test_p0_*.py`. 「음성 대조」 = 일부러 깨뜨린 것을 시험이 잡는지 확인하는 짝 시험(깨진 쪽에서 판정 도우미가 「실패」를 내야 함). 모든 smoke 는 네트워크 차단(§5.13).

| # | 계획 P0 항목 | 시험 | 음성 대조(깨뜨리면 잡혀야 하는 것) |
|---|---|---|---|
| A01 | stub 도구 둘로 tiny smoke(네트워크 차단) | `make_repo` → `pmodel run make --json` → `run evaluate --json`: 산출물 manifest 유효, `make` 산출물에 `gate_passed` 승격, evaluate 가 그 별칭을 해석 | `PMODEL_STUB_BREAK=open_socket` 이면 smoke 가 실패 · 레시피의 consumes 별칭을 아직 없는 것(`@approved`)으로 → evaluate 가 「막힘」·끝 코드 7·「먼저 승인 — `pmodel decide <approve-…>`」 안내 |
| A02 | 재현성(smoke 두 번 → 해시 동일, T-23) | 서로 다른 절대경로의 두 임시 저장소에서 A01 → (도구·이름·content_id) 집합이 같음. 같은 저장소에서 다시 → 하위 프로세스 0개(「이미 끝남」) | `nondeterministic` 이면 content_id 가 갈려 시험의 비교 도우미가 「다름」 |
| A03 | 실행기 재개(같은 명령 두 번 → 두 번째는 재개) | `PMODEL_STUB_CRASH_AFTER=1` 로 run → attempt_001 실패(rc 75) → 같은 명령 → attempt_002 `resume = true`, 처리한 청크 수 < 전체, manifest `resumed_from` ≠ null, content_id = 끊김 없이 돌린 것과 같음 | 두 번 사이에 tiny config 값 하나를 바꾸면 `resume = false`(run_key 가 다름) — 재개 판정 도우미가 「재개 아님」 |
| A04 | 실행기 5개(local) — submit·status·log_path·cancel·detect | `PMODEL_STUB_SLEEP` 실행 중 두 번째 `pmodel run` → 끝 코드 4, `--cancel` → interrupted, detect 가 각 상태를 맞힘 | handle.json 의 start_time 을 다른 값으로 바꾸면(pid 재사용 흉내) 「실행 중」이 아님 |
| A05 | `objects/by-key/partial` 쓰기 규약(빈 디렉터리 노출 창 없음) | 감시 스레드가 최종 자리·`_index/by-key`·`_partial` 을 훑는 동안 쓰는 하위 프로세스를 무작위 시점에 SIGKILL(여러 번): manifest 없는 최종 디렉터리·내용 없는 포인터·files 가 빠진 completed receipt 를 한 번도 보지 않음 | receipt 를 파일보다 먼저 쓰는 깨진 쓰기 함수(시험 안 대역)로는 감시가 노출을 잡음 |
| A06 | 코드만 바꾼 stub 재실행 = 캐시 미적중 | 임시 저장소의 stub-a 소스에 주석 한 줄 → `pmodel run make`: 「낡음: 코드 판 변경」, 도구 status `cached.items = false`, 새 by-key 포인터, content_id 는 같음 | `omit_source_digest` 이면 캐시 적중 — 시험 도우미가 「적중(틀림)」 |
| A07 | outdated 게이트 + entrypoint 호출 | ① shipped 레시피(`recipes/police`) 전부 `outdated.check` 통과 ② config.local.yaml 에 `rights_law_precedent_admrul: x` → `run`·`tool`·`next`·`status`·`decide`·`show config` 모두 끝 코드 2 `outdated_key`·이주 문구, 도구 하위 프로세스 0개, 첫 문제가 outdated(스키마 문제보다 먼저) ③ `sources.use.<키>: sample` → 같은 오류 | `recipes/police/outdated.toml` 사본에서 그 항목을 빼면 ②가 「알 수 없는 키」(이주 문구 없음)로 바뀌어 시험이 잡음 · spine src 에 분야 낱말이 없는지는 기존 `test_spine_has_no_domain_vocabulary` |
| A08 | pydantic 정본 → tool.toml 생성·일치 CI | spine 생성기(ingest·stub-a·stub-b 스키마) = 각 tool.toml `[parameters]`; `--params-table --check` 끝 코드 0 | stub 의 pydantic 기본값 하나를 바꾸면 `--check` 가 끝 코드 2·그 키 차이 |
| A09 | `${art:}` 해석기·`resolved_config.yaml` | `v<N>`·`@gate_passed`·`@approved:paper`·`${art:…,content_id}`·`${art:…,measures.stub-a.items}` 해석, 결과 content_id 가 도구 resolved_config 본문 params 에 있음, `@latest`·모르는 별칭·`measures` 의 null 값 거부 | 승격 안 된 더 새 판이 있을 때 별칭이 그것으로 풀리면(「가장 최근」 해석) 시험이 잡음 |
| A10 | 철회된 상류로 해석·승격·report·serve 네 가지 모두 실패 | make → evaluate 산출 뒤 make 산출물 철회 → ① `run evaluate`(해석) ② evaluate 산출물 승인(승격) ③ `run report` ④ `run serve` 각각 끝 코드 1·`upstream_revoked`·다음 명령 `pmodel decide <revoked-…>`; accept-risk 결정(actions = [report]) → ③만 열림·`accept_risk_used` 사건 | 철회를 **조부모**에 두고 직계 parent 만 보는 guard(시험 대역)로는 통과해 버림 — 시험이 잡음 |
| A11 | `final_aux` 토큰(옛 `gate_once`) · spine 밖 호출 실패 | ① `run pilot --open-sealed <R-id>`(D2-0428 뒤: `--preregistration` = 먼저 낸 `final_heldout` 열기 결정 번호) 성공·`token_issued`·`token_used` ② 같은 문항 산출물을 stub-b 단독 명령(`python -m pmodel_stub_b evaluate --params …`)으로 → 끝 코드 2 `sealed_access_denied`·manifest 없음 ③ 설정을 바꾼 두 번째 열기 → `sealed_already_opened` ④ 같은 run_key 재개 — 토큰 소비 전(`.used` 없음·완료 attempt 없음)이면 `token_reissued`, 소비 뒤면 `sealed_already_opened`(A28 ③④ 와 같은 조건) ⑤ 쓴 토큰을 env 로 다시 → 거부 ⑥ `final_aux` 열기에 `final_heldout` 열기 결정 번호가 없거나 다른 종류 번호면 `decision_invalid` — 구현 회차가 더하는 시험. ⑦ `final_heldout` 문항을 `opens_sealed` 가 없는 단계의 입력으로 → `sealed_stage_mismatch`, `opens_sealed = final_heldout` 또는 `final_aux` 를 report 아닌 단계에 선언 → 묶음 로드에서 `recipe_invalid` | `skip_access` 면 ②가 산출물을 만듦 — 시험 도우미가 「봉인 뚫림」 |
| A12 | easy·main 조회 횟수 기록 | easy 문항으로 evaluate 를 설정만 바꿔 두 번 → `pmodel show access --json` 의 easy 조회 2, 재사용 실행은 세지 않음 | 재사용도 세는 대역이면 3 이 되어 잡힘 |
| A13 | 합성 fixture 로 PASS·FAIL·INDETERMINATE 각 1건 | `packages/pmodel-testing/tests/fixtures/gates/{pass,fail,indeterminate}/measures.json` + 게이트 하나(CI 짝): PASS(구간 전체 통과)·FAIL(구간 전체 어김)·INDETERMINATE(걸침), 더해 미측정·null 기준값·표본 부족 → INDETERMINATE | 빠진 measure 를 0 으로 치는 대역이면 FAIL 이 나와 잡힘 · 연산자 `=>` 는 로드 오류 |
| A14 | frozen | frozen 게이트의 config 기준값을 바꾸면 `gate_frozen_changed`(판정 없음); `gate_change` 결정 + frozen_version 갱신 뒤 통과 | frozen 을 무시하는 대역이면 판정이 나와 잡힘 · 없는 결정 id 를 frozen_decision 에 → 같은 오류 |
| A15 | 자동 승격은 blocking 게이트가 있는 단계만 | `make`(blocking PASS) → `gate_passed`; advisory 만 있는 `evaluate` → 승격 없음·decide 「승인」 항목·끝 코드 0; blocking FAIL → 승격 없음·끝 코드 1 | `status = pending_tool` blocking 게이트를 세는 대역이면 그 단계가 승격돼 잡힘 |
| A16 | 파일럿 표준 모드(표본 산출물의 하류 소비·승격 거부) | `run make --sample files:1` → `status.sample.json`, 승격 거부(`config.promotion_problems`), 전체 `run evaluate` 가 표본 산출물을 `v<N>` 으로 참조하면 `input_is_sample`, 표본 evaluate 는 받음; 표본 없이 전체 run → `pilot_missing` 알림; 외삽 대비 config 배수를 넘는 전체 측정 → `extrapolation_exceeded`(끝난 뒤), `PMODEL_STUB_SLEEP` 로 실행 중 경과가 넘으면 실행 중 알림; stub-b 는 `limit` 만 받고 `sample` 은 받지 않음 → `run evaluate --sample files:1` 은 `sample_not_supported`, `run evaluate --limit 2` 는 표본 실행 | 승격 전 표본 검사를 건너뛰는 대역이면 표본이 승격돼 잡힘 |
| A17 | `registry.db` 를 지우고 다시 만들면 같은 결과 | A01·A10·A11 뒤 `pmodel index` → digest → db 삭제 → 다시 → 같음; 출력 루트를 복사해 다른 경로에서 → 같음 | 만든 시각을 meta 에 넣는 대역이면 digest 가 갈려 잡힘 |
| A18 | 권리 레지스트리 행위 검사 | `rights_escalate` 산출물 → 승격 거부·「도구 결함」; tiny config `project.purpose = deploy` + poc_only 원천 → 그 run 막힘(`rights_purpose_blocked`); `rights.meet` 단위 2건(계획 P0 「그 뒤」 — 제어 parent 를 받은 학습 산출물 train ≠ deny, poc_only 상류의 시연 묶음 serve_output = poc_only 허용) | carries_rights = false parent 까지 meet 에 넣는 대역이면 첫 단위 시험이 deny 를 내 잡힘 |
| A19 | offset 코드포인트 계약 시험 | 합성 한글·이모지(아스트랄 평면)·한자 레코드: 코드포인트 span 은 기존 검사(`pmodel_testing.qa_oracle` spans·`smoke.spans_codepoint`)를 통과 | 같은 span 을 UTF-8 바이트·UTF-16 단위로 적은 레코드는 검사가 거부(둘 다) |
| A20 | tokenizer_line 한글 probe | `lines.PROBES` 에 범주 넷(한글 음절·한자·전각 구두점·이모지)이 모두 있음; 순수 파이썬 가짜 토크나이저 둘 — ASCII 는 같고 한글만 다르게 자름 → tokenizer_line 다름, 모든 probe 에서 같음 → 같음; special_token_ids 순서만 다르면 같음 | `PROBES` 에서 한글을 뺀 대역이면 두 줄기가 같아져 잡힘 |
| A21 | 실행기 ssh | 가짜 `ssh`(PATH 앞) + pmodel.toml `[hosts.fake]` + tiny config `compute.external_gpu`(enabled, stages = [make]): 명령 줄 꼴·오프라인 env 주입·탐침·status·cancel | hosts 항목 없음 → `executor_unavailable`(3) · 원격 output_dir 을 다른 디렉터리로 → 탐침 실패(3) |
| A22 | `pmodel next`·`status`(설계 §5.3) | tiny 레시피에서 상태 여덟 가지가 각각 나옴, 낡음 이유(코드·도구 판·설정·권리·상류)가 성분대로, 게이트 기준만 바꾸면 도구를 띄우지 않고 다시 판정(`rejudged`), `next --json` 은 실행하지 않음, `run make` 뒤 evaluate 가 저절로 돌지 않음(「실행 가능」으로만) | 하류에 낡음을 번지게 하는 대역이면 make 만 바꿨는데 report 가 낡음이 되어 잡힘 |
| A23 | 결정 장부 | id 중복·모르는 필드·`approved_by` 빠짐·없는 supersedes → `DecisionError`; 결정 id 는 내용 파생(같은 줄 → 같은 id) | 깨진 줄을 건너뛰는 대역이면 잡힘 |
| A24 | `pmodel-core` 줄 수·의존 수 기록 | `scripts/measure_loc.py --root .` 끝 코드 0(§5.15 상한), 결과 줄을 시험 출력과 `docs/overview/status.md` 에 기록 | 상한을 1 줄로 둔 실행(인자 대역)이 끝 코드 1 |
| A25 | `--json` 전 명령·끝 코드 | 일곱 명령의 `--json` 이 §5.11 모양(`schema = pmodel.cli/1`), 끝 코드가 §5.11 표대로 | — (A01~A22 가 각 끝 코드를 함께 확인) |
| A26 | 은퇴 점검과의 맞물림 | spine 이 쓴 `_runs/<단계>/<run id>/status.json` 이 가리키는 산출물을 `pmodel_core.retire` 가 「지금 쓰는 산출물」(끝 코드 4)로 봄 | run 디렉터리를 run_key 이름으로 바꾼 대역이면 옛 산출물도 「지금 쓰는 것」으로 남아 잡힘 |
| A27 | 기존 산출물 불변(§5.0) | `manifest.py`·`keyindex.py` 의 sha256 = 이 회차 시작 때 값(시험에 상수로 고정), `MANIFEST_RULES_VERSION == 7`, 기존 vendor 동일성 시험 통과 | 두 파일 중 하나에 빈 줄 하나를 더하면 실패 |
| A28 | 봉인 1회 — 재발급 조건·기준 고정(감사 M1) | ① ~~`pilot` 단계 blocking 게이트가 frozen 이 아니면 토큰을 내지 않음(`sealed_gates_not_frozen`)~~ **삭제(D2-0428 — frozen 요구가 없어짐; 구현 회차가 이 칸과 음성 대조의 「frozen 검사를 빼는 대역」을 지움)** ② 한 번 끝까지 돈 pilot 의 산출물을 은퇴하고 같은 명령 → `sealed_already_opened`(재발급 없음) ③ 토큰을 소비한 뒤 도구 안에서 죽은 attempt 의 같은 명령 → `sealed_already_opened` ④ 토큰 발급 뒤 도구가 시작하기 전에 죽은 attempt(`.used` 없음·완료 없음) → `token_reissued` ⑤ 도구가 `.used` 를 만든 직후 spine·도구가 함께 죽어 `token_used` 사건이 없는 attempt(시험이 `.used` 만 남김) → `sealed_already_opened` | 재발급 조건에서 「완료 attempt 없음」을 빼는 대역이면 ②가 다시 열려 잡힘 · frozen 검사를 빼는 대역이면 ①이 열려 잡힘 · `.used` 파일 확인을 빼고 사건만 보는 대역이면 ⑤가 다시 열려 잡힘 |
| A29 | 타입(계획 P0 「타입·manifest」 — 기존 `test_contract_types`·`test_manifest` 에 더해) | `status = "smoke"` 타입(`smoke_*`)은 `packages/pmodel-testing/stubs/*/tool.toml` 만 생산·소비하고 `tools/*/tool.toml` 에는 없음(계약 시험이 types.toml 원문의 `status` 를 읽음 — `spec` 로더는 `status` 를 보지 않으므로 시험이 직접 봄); stub tool.toml 둘이 기존 tool.toml 모양 시험(`validate_tool_toml`)·postcheck 덮음 시험을 통과 | 제품 도구 tool.toml 에 `smoke_items` 소비를 넣은 임시 사본이면 실패 |

수: **29개**(A01~A29). 계획 P0 「완료(필수)」 항목과의 대응: tiny smoke A01 · 재현성 A02 · tool.toml 생성 A08 · outdated A07 · 실행기·재개 A03·A04 · 쓰기 규약 A05 · offset A19 · tokenizer_line A20 · 타입·manifest A29(+기존 시험) · 승격 A15 · final_aux 토큰(옛 gate_once) A11·A28 · 철회 차단 A10 · 코드만 바꾼 재실행 A06 · spine 밖 final_aux A11 ② · 줄 수·의존 A24 · PASS/FAIL/INDETERMINATE A13 · registry.db 재생성 A17. 파일럿 표준 모드 행의 「표본 산출물 하류 소비·승격 거부」는 A16. 나머지(A09·A12·A14·A18·A21~A23·A25~A27)는 「완료(그 뒤)」 항목이거나 이 계약의 규약 확인입니다.

### 5.15 줄 수·의존 기록

- **상한**: D2-0046(절대 6,000줄 + 도구 중앙값 2배 이하 + 런타임 의존 ≤ 10)이 D2-0041 의 「도구 평균 이하」를 대체했습니다(장부 D2-0041 끝 ※). **지금 절대 상한은 7,000 코드 줄**입니다(사람 결정 D2-0289 ③ 「공용 명령 코드 줄 수 상한 6,000 → 7,000」, 계약 D2-0290 ⑧·§5.21 11번, 상수 `scripts/measure_loc.py` `SPINE_MAX_LINES`) — 아래 6,000 이 나오는 줄은 그 결정 전 기록입니다. 계획 P0 표의 「줄 수 ≤ 도구 평균」 문구는 같은 뜻의 옛 표기이고 지금 도구가 ingest 하나라 평균 = 중앙값입니다. 잴 때는 **`scripts/measure_loc.py`**(D2-0046 그대로)만 씁니다 — 다른 셈법을 두지 않음.
- **지금 값(2026-10-22, 이 계약을 쓰기 전 — 내가 잰 값)**: spine 8파일 2,667줄(코드 줄 2,243), ingest 30파일 10,236줄 → 상한 min(6,000, 20,472) = 6,000, 의존 1개(pyyaml). §5.1 줄 예산 합 약 2,880줄 + 기존 모듈 고침 약 60줄 → 끝난 뒤 약 5,600줄(여유 약 400). 넘으면 구현자가 줄이고, 줄일 수 없으면 조율자에게(상한은 사람 결정).
- **의존(끝난 뒤 1개)**: pyyaml. argparse·sqlite3·secrets·fcntl 은 stdlib. typer·rich 는 이번 P0 에서 넣지 않음(D2-0142 — 오프라인 캐시에 없어 lock 을 만들 수 없음), pydantic 은 도구 쪽 의존(spine 은 하위 프로세스로만 씀 — D2-0144). 오프라인 설치 번들의 wheelhouse 조건은 §2 pyyaml 메모와 같음.
- **줄 여유(2026-10-22 S2 실측 — 내가 잰 값, 상한 7,000 결정 전 기록)**: spine 24파일 5,987줄 / 그때 상한 6,000(D2-0046 — 2026-10-31 D2-0289 ③ 으로 7,000) → **여유 13줄**. 다음 회차의 기능(`pmodel setup --offline`·`check`·`label`·`smoke`·갈래·시드 펼치기)은 이 여유로 들어가지 않으므로, 그 회차는 **먼저 기존 모듈을 줄이는 정리**(긴 docstring·문구 표를 데이터 파일로, `config.py`·`spec.py`·`runner.py` 의 겹친 검사 묶기)로 자리를 만든 뒤 넣습니다. 정리로도 모자라면 상한을 바꿀지는 사람에게 묻습니다(조율자가 열린 결정으로). **열린 결정 Q2-106**(상한을 전체 줄로 셀지 코드 줄로 셀지) — 결정 전에는 지금 측정(`scripts/measure_loc.py` 의 전체 줄, A24)을 그대로 씁니다.
- **셈법 확정(사람 결정 D2-0147 ④, Q2-106 닫힘)**: 상한(그때 6,000, 지금 7,000 — D2-0289 ③)은 **코드 줄**(빈 줄·주석 줄 제외)로 셉니다. 전체 줄은 기록만. 2026-10-22 코드 줄 5,022 / 전체 5,999 → 여유 978줄. 위 「여유 13줄」·「먼저 정리」 문단은 이 결정 전 기준입니다.
- **기록 자리**: A24 가 measure_loc 출력을 남기고, 조율자가 `docs/overview/status.md` 에 「spine 줄 수·의존 수」 한 줄로 옮깁니다(수치를 이 문서에 두 번 적지 않음 — 위 「지금 값」은 계약 시점의 기준선).

### 5.16 이 회차의 결정(장부)

설계 범위 안의 결정은 장부 **D2-0133~0138·D2-0142~0146**(조율자 결정 — 0138 S1 되돌림, 0142 CLI argparse, 0143·0144 S2 질문, 0145·0146 S4 되돌림)에, 사람이 정할 방향은 **Q2-101·102·106** 에 적었고 — 2026-10-22 사람 결정 D2-0147(외부 GPU 안 씀 — 102 닫힘, 106 코드 줄)·D2-0148(101 추천대로: 시작된 판정 시험은 다시 열지 않음)로 모두 닫혔습니다. D2-0139~0141(연산 예산표·모델 등록부·S3 골격)과 Q2-103~105 는 같은 회차의 다른 손 몫. 이 절은 그 번호만 가리킵니다.

**2회차(2026-10-22, 지시서 `work/team/task-P0-spine-2.md` ①②)**: 설계 범위 결정 **D2-0149**(사람용 화면·이름 표·문구 파일 — §5.11.1·§5.11.3)·**D2-0150**(도움말·명령 줄 해석 오류 한국어 — §5.11.2·§5.11.1 ⑨)·**D2-0151**(끝 코드 규약 명령별·`status` 단계 가두기 — §5.11.4)·**D2-0152**(decide 목록의 끝남 판정 공용 함수 — §5.11.5). 사람에게 올린 것 없음(문구·이름은 설계 범위). **되돌림 1회차(2026-10-23)**: **D2-0155**(철회 한 걸음 — §5.11·§5.11.6 ⑦)·**D2-0156**(pmodel.toml 없음 새 코드·`--json` 에서 바뀌어도 되는 값 닫힌 목록·cli 밖 모듈 이름 표 — §5.11.6 ①②③)·**D2-0157**(고친 한 줄·결정 자리·decide 입력 오류 코드·화면 세부·다음 회차로 넘긴 것 — §5.11.6 ④⑤⑥⑧·§5.17). 사람에게 올린 것 없음.

### 5.17 영향받는 도구·문서

- **ingest**(이번에 고치지 않음): 다음 ingest 회차에 ① tool.toml `[run].protocol = 1`·`--run-dir` 받기(지금 status.json 자리와 같으므로 쓰는 자리는 그대로) ② `--params` 꾸러미의 `origin`·`recipe`·`outputs` 를 run_context 에 반영 ③ 제거 키 이주는 spine 이 이미 하므로 도구 쪽 일 없음. ①②는 소스 변경이라 ingest 26개가 한 번 다시 만들어짐(내용이 같으면 content_id 같음).
- **화면 일(1회차에서 남긴 것 — 2회차에 계약함)**: 사람용 문장·도움말·내부 이름의 운영자 눈높이 한국어는 §5.11.1~§5.11.3(D2-0149·0150)로 계약했습니다 — 구현은 spine-builder(`cli.py`·`runner.py` 의 message·next 다듬기), 시험은 §5.11.3 (a)~(k). 계획 P0 「완료(그 뒤)」의 rich 나무·확인(D2-0142 로 미룸)은 그대로 그 뒤 항목.
- **다음 회차로 넘긴 화면 일(되돌림 1회차 판정, D2-0157)**:
  - 도구 단독 명령의 **칠 수 있는 한 줄**(UX[9]): spine 은 도구마다 단독 명령 꼴을 모름 → 도구 선언(`tool.toml` `[run]` 에 단독 명령 틀 한 줄)이 필요하고 이는 `tools/ingest` 변경이라 다음 ingest 회차(§5.0 ④·위 ingest ①②와 함께). 이번 회차 최소 = 실행 이름을 모아 한 줄 + 도구 문서 1절의 실제 경로.
  - 승인 전 **근거·권고 내용**(UX[5] — 측정값 요약·판정 기준 결과를 decide 항목에 싣기): 새 기능(항목에 실을 측정값 고르기는 도구마다 다름 — measures 의 뜻 사본이 있는 도구부터). 이번 회차 최소 = 항목의 「볼 것: pmodel show <산출물>」·첫 다음 명령 `pmodel decide`.
  - `show <단계>` 가 **산출물 목록을 결과에 싣기**(UX[13]): `--json` 의 새 키라 「키·모양 불변」 밖 — 다음 화면 회차(계획 P0 「완료(그 뒤)」 next 화면과 함께). 이번 회차 최소 = 다음 명령에 `pmodel show <산출물>` 줄들, 사용자 시나리오의 기대 출력을 지금 화면대로.
  - 사용자 문구의 **반말 「…다」 꼬리 27곳**(대부분 레시피·선언 로드 오류 — 개발자·도구 작성자 화면): 기존 시험이 그 글자를 단언해 남음. 시험을 구조 단언(문제 코드·where·자리)으로 바꾼 뒤 명사형으로(목록: `work/team/p0-spine-2/remaining_tails_27.py` — 남긴 것의 KEEP 목록).
  - **외삽 알림을 수치로 받기**: 지금 runner 의 외삽 알림은 `config.extrapolation_alerts` 의 문장을 정규식으로 다시 읽어 만듦(시험이 그 문장을 글자로 단언하고 음성 대조 자리라서) — 수치(잰 것·값·환산값·배수)를 직접 돌려주는 함수로 바꾸고 문장은 문구 파일에서.
  - **시험 속도 여유가 줄면**(D2-0161 ⑥): runner 의 대기 폴링(단계 실행 시간의 대부분 — 수치는 `work/team/p0-spine-2/T4-plan.md`)을 프로세스 종료 대기로 바꿈(spine-builder, 다음 회차).
  - 외삽 알림 message 의 내부 이름 「(wall_seconds)」와, 끝난 실행에 붙는 「(실행 중)」 표기를 걷어 냄.
  - 결정 번호 갈래 화면의 「명령 줄: 명령 줄」 겹침 — `decisions.py:117` 의 where 를 「명령 줄(--accept-risk)」처럼 옵션 이름까지.
  - pyproject `gpu` 마커 설명의 「(nightly)」 — nightly 워크플로가 아직 없음(GPU 시험이 생길 때 도는 곳과 함께 정함).
  - ingest 음성 대조 몇 곳(`test_ingest_v3_negative_product.py:25`, `regen6_te.py:241·386`, `qa_te.py:817`)이 대상 글자가 사라지면 실패하지 않고 건너뜀(skip) — 음성 대조는 대상을 못 찾으면 실패해야 함.
  - 판정 기준을 **처음 고정하는 결정**을 받는 decide 길(1회차 ux [8] — `frozen` 항목은 이미 고정된 기준이 바뀔 때만 생김): 고정된 기준이 아직 없어 지금 막히지 않음 — 중단 규칙(pilot) 계약 회차.
- **사용자 문서**: `docs/guides/사용자시나리오.md` 의 「화면의 「다음 행동」 줄」은 §5.11.1 ⑤ 의 「결과:」 줄·⑥ 의 「다음에 무엇을」 줄을 가리킵니다(2회차에 낱말을 맞춤).
- **중단 규칙(pilot) 계약 회차** [D2-0420: 중단 규칙을 뺌 — 이 회차의 판정표 안건은 소멸, 남은 것은 pilot 단계의 존속·결과 보고 꼴과 `pilot.*` 안전장치 게이트의 지위(gates.toml 주석)]: G1 판정표(GO·중단·판단 불가·악화)는 게이트가 아니라 pilot 단계의 판정 기록이라 gates.toml 의 frozen 규칙(§5.6) 밖입니다 — 판정표의 사전 등록·고정 방식은 그 회차가 정합니다(gates.toml 에는 안전장치 게이트만).
- **ingest(다음 회차, 위에 더해)**: 성공 commit 뒤 `_partial/<key>/` 정리(§5.4 「정리」) — 지금 ingest 는 지우지 않아 부분 산출물이 남음.
- **앞으로의 도구 전부**: `[run].protocol = 1`, status.json 최상위 역할 키, 봉인 tier 입력을 받는 도구(eval)는 `access.py` 사본으로 `verify`, 평가 문항을 내는 도구(pbench)는 `access.json`, 부분 산출물은 `partial.py` 사본, 줄기 해시를 내는 도구(ckpt)는 `lines.py` 사본, 권리 판단이 걸리는 consumes 에 `action`.
- **문서**: 설계 §2.3 규칙 9·§6.6·§7·§11 과 `docs/guides/repository-layout.md` §2(출력 트리)·`docs/guides/사용자시나리오.md`(decide 뒤 run 한 번 더·끝 코드 숫자의 뜻)는 이 절을 가리키게 고쳤습니다(D2-0138).
- **시험(test-engineer, 같은 회차)**: `config.EXTRAPOLATION_FACTOR` 를 지우면 `packages/pmodel-core/tests/test_negative_controls.py` 의 「R7 외삽 배수 대조 없음」 항목이 고정한 줄 문자열이 사라지므로 그 항목의 대상 문자열을 새 코드 줄로 바꿉니다(§5.1 「기존 모듈 고침」).

### 5.18 spine 정리 회차 계약 (2026-10-24, contract-designer — 사람 결정 D2-0220 ③, 설계 범위 결정 D2-0224)

범위 = 게시판 25번 안건 중 화면·다음 명령·실행 전 승인(⑤⑥⑩⑪⑫⑮), 세로 한 줄 판 2 의 spine 몫(V2-06·V2-07), 외삽 표시 부풀림의 원인 판정. 엔진 정체·시험 손잡이(⑦⑧⑨⑰·V2-01)는 **키 계산에 닿으므로 바꾸지 않고** §5.18.6 에 영향만 적습니다. 앞 절과 겹치면 이 절이 이깁니다.

#### 5.18.0 불변 조건 — 이 회차는 키를 바꾸지 않음

- `MANIFEST_RULES_VERSION`(지금 7)·`recipe.RUN_RULES_VERSION`(지금 1)·`derivation_key` 성분·`run_key` 성분·resolved_config 머리와 본문 닫힌 키 목록을 바꾸지 않습니다. 그래서 `manifest.py`·`keyindex.py` 와 그 도구 사본(`tools/*/src/*/_vendor/`)을 고치지 않고, spine 쪽 변경만으로는 output/ 의 기존 산출물 전부의 content_id·캐시 키·「끝남」 상태가 그대로입니다. **예외는 도구 판 올림**: pbench 판 2(pbench.md §4.3.1·§10)는 resolved_config 본문의 `contract_version` 이 바뀌어 pbench 산출물의 content_id 가 한 번 바뀌고 하류가 한 번 낡음이 되며, 공유 사본을 같이 고치는 derive 는 소스 digest 만 바뀌어 한 번 다시 돎(content_id 같음) — spine 키 규칙의 변경이 아니라 도구 자기 판의 비용입니다.
- 판정 시험(SC-00): 지금은 run_key·derivation_key 를 **고정값으로 단언하는 시험이 없습니다**(감사 SR4 — 정규화 동치만 봄). 그래서 **구현 전에** test-engineer 가 고정 fixture 레시피(stub-a·stub-b)의 run_key·derivation_key·content_id 를 골든 값으로 박는 시험을 먼저 만들고(지금 코드로 값을 뜸), 구현 뒤 그 골든이 그대로이며 `git diff --stat` 에 `manifest.py`·`keyindex.py`·`_vendor/` 가 없음을 봅니다. 덧붙여 output/ingest 의 manifest 마다 기록된 성분으로 derivation_key 를 다시 셈해 같음(실제 산출물 쪽 대조). 음성 대조: run_key 성분에 키 하나를 더한 대역 → 골든 값과 달라 잡음.
- `--json` 의 키·모양은 그대로이고, 바뀌는 값은 §5.11.6 ① 의 닫힌 목록 — 이 회차가 그 목록에 **9·10** 을 더합니다(그 절에 적음): 9 = 도구 오류의 문제 코드·끝 코드 재배정(지금 `run_failed`(6) 으로 나던 도구 오류가 §5.18.1 표대로 `input_invalid`(2)·`human_input_needed`(1)·`environment`(3) 이 됨 — 새 코드 `human_input_needed` 포함), 10 = 새 단계 상태 `awaiting_approval`(§5.18.5). `show` 의 measure 뜻 줄·「다시 만드는 명령」 줄은 **사람용 화면에만**(`show --json` 의 키는 `keys.json` 고정 그대로).

#### 5.18.1 도구가 낸 오류를 세 줄 화면에 (25번 ⑤·⑪)

지금(㉠ `runner.py` 의 `_failure`·`tool_error`·`--precheck-only` 갈래): 전체·표본 실행의 도구 오류는 끝 코드 6 하나로 묶이고, 사전 점검 실패는 도구 기록이 이번 attempt 에서 쓴 것으로 읽히지 않으면 「항목: 로그에」만 남으며, 고치는 법은 recovery 의 **첫 문장**만 실립니다. 계약:

- **읽는 곳**: 이번 attempt 이후 도구가 쓴 `status.json`(표본 `status.sample.json`) 또는 `--precheck-only` 의 `precheck.json` 의 `error_type`·`failures[{item, error, message, recovery}]`.
- **「무엇이」** = 실패 항목마다 `<run>: <도구 오류 이름> — <도구가 쓴 message>`(`failures[].error`·`message`, 자르지 않음; 같은 오류 이름이 여럿이면 한 블록 안의 여러 줄 — §5.11.1 ⑥). `failures` 가 비었으면 `<run>: <error_type> — 도구가 자세한 내용을 남기지 않음(로그: <stdout.log 경로>)`.
- **「다음에 무엇을」** = 문구 파일 todo + 그 오류 이름의 tool.toml `[errors].<이름>.recovery` **전문**(첫 문장만이 아님). 자리: 문제의 `next` 를 recovery 글로 둠(§5.11.1 ⑥ 의 「`pmodel ` 으로 시작하지 않는 next 는 「다음에 무엇을」 줄 끝에」 규칙 그대로) — 그래서 `--json` 의 `problems[].message`·`problems[].next` 에도 같은 글이 들어가고 키는 늘지 않음.
- **다음 명령 목록** = 실행 결과의 `next` 에 고친 뒤 낼 한 줄(낸 명령 그대로 — `--run`·`--sample`·`--limit`·`--precheck-only` 유지)을 runner 가 직접 넣음(문제의 next 가 recovery 글이 되었으므로).
- **오류 갈래(class) → 문제 코드·끝 코드**(도구가 [errors] 에 선언한 이름일 때). **판정 기준 = 실패 항목(`failures[].error`)의 오류 이름의 갈래**, 항목이 여럿이고 갈래가 다르면 **첫 항목**(도구가 쓴 순서)의 갈래가 문제 코드·끝 코드를 정하고 나머지 항목도 같은 블록에 줄로 남김. `failures` 가 비면 `error_type` 의 갈래, `error_type = "precheck"` 이고 `failures` 가 비었을 때만 아래 첫 행:

  | class | 문제 코드(문구 갈래) | 끝 코드 |
  |---|---|---|
  | input·config·rights, 그리고 `failures` 없는 `error_type = "precheck"` | `input_invalid`(갈래 `precheck`) | 2 |
  | human | **새 코드 `human_input_needed`**(사람이 정할 값이 비었거나 맞지 않음 — §5.18.5 와 같은 코드) | 1 |
  | environment·resource | `--precheck-only` 이면 `environment`(3), 전체·표본 실행이면 `run_failed`(6) — **D2-0195 ① 그대로**(3 은 사전 점검 실패만) | 3 / 6 |
  | data·contract·bug | `run_failed` | 6 |
  | (이름이 [errors] 에 없음·기록 없음) | `unclassified_failure` — recovery 를 지어내지 않음 | 6 |

  `human_input_needed` 는 `cli.EXIT_CODES` 의 1 묶음에 더하고, 맺음 줄의 다음 행동은 `index_differs` 처럼 예외 — 「화면의 「다음에 무엇을」 줄대로」(무엇을 할지는 도구 recovery 가 말함 — 설정 파일의 승인 값일 수도(hwp2md·pdf2md `full_run_not_approved`), `pmodel decide` 의 봉인 열기일 수도(eval `sealed_access_denied`) 있으므로 맺음 줄이 단정하지 않음; 문구 `[exit.1]` 의 갈래 또는 `[problem.human_input_needed]` 의 todo — 구현 선택). §5.18.5 의 spine 판정이 내는 같은 코드는 todo 가 승인 값의 config 키를 가리킴.
- 이 표는 §5.11 끝 코드 표의 「6 = 도구 실행 실패」를 좁힙니다: 6 은 이제 데이터·계약·결함·실행 중 환경 실패만. 기존 시험이 도구 입력 오류의 끝 코드 6 을 단언하면 구현이 `grep -rn "exit_code.*6\|== 6" packages tools tests` 로 찾아 이 표대로 바꿉니다(시험 수정은 test-engineer).

#### 5.18.2 다음 명령 — 옵션 유지·표본 수·거부될 명령 금지 (25번 ⑥·⑮, V2-06)

- **옵션 유지**: spine 이 내는 다음 명령 가운데 **같은 단계를 다시 도는 줄**(사전 점검 통과 뒤, 실패 뒤 「같은 명령」, 옵션 바꾸기 안내 — `--sample`↔`--limit`, 문제 줄의 「고친 한 줄」)은 사용자가 준 `--run <id>`(여러 개면 전부)와 표본 옵션을 그대로 싣습니다. 「옵션 없이 같은 명령」(§5.11.1 ⑥)은 표본 옵션만 빼고 `--run` 은 남깁니다.
- **표본 사슬 중 문제 줄**(V2-06): 표본 사슬 중(D2-0195 ④ 의 뜻)인 단계에서 나는 `ref_unresolved`·`input_is_sample` 의 다음 명령(`pmodel run <만드는 단계>`)에 사슬의 표본 옵션을 붙입니다. 만드는 단계가 그 자신도 막혀 있으면(입력 없음) **실행할 수 있는 가장 가까운 앞 단계**까지 거슬러 그 단계를 권합니다(레시피 outputs → 만드는 단계 사슬, 고리가 있으면 처음 만난 막힌 단계에서 멈춤).
- **run 별 표본 수**: 레시피 run 항목의 새 선택 키 `sample_from_config: <config 키>` — 값이 정수 N 이면 그 수, 표 목록이면 원소마다의 정수 `count` 의 합. 도구가 `sample` 을 받으면 `--sample files:<N>`, `limit` 을 받으면 `--limit <N>`. 이 키가 있는 run 은 `pilot_missing` 알림·「표본 먼저」 안내·§5.18.5 의 표본 명령이 `files:1`/`--limit 1` 대신 이 수를 씁니다. 키가 없거나 그 config 값이 null 이면 지금처럼 1. 값의 집은 config 하나(D2-0049 — 레시피는 가리키기만). 배선(구현 회차에 레시피에 더함): hwp2md run → `convert.hwp_pilot.strata`(count 합), pdf2md 의 kci → `convert.pdf_pilot.kci`, police_manual → `convert.pdf_pilot.manual`. **교재 두 run 은 배선하지 않음** — `convert.pdf_pilot.textbook`(2)은 두 run 의 합(1 + 1)이라 run 마다 2 를 권하게 됨; run 별 키로 나누는 것은 config 키 구조 제안(값은 그대로 1·1 — 사람 확인)으로 두고 그 전까지 지금처럼 1. 배선할 때 `config.yaml` 의 `pdf_pilot` 주석 「도구가 직접 읽지 않음 — 사람이 파일럿 명령에 옮겨 적음」을 「spine 이 다음 명령에 붙임」으로 고침.
- **표본 전용 단계**: 레시피 단계의 새 선택 키 `sample_only: true`(지금 `pilot_pdf` — 「언제나 표본 실행」이 주석에만 있음). 이 단계는 표본 옵션 없는 `pmodel run` 을 spine 이 띄우지 않고(`sample_not_supported` 갈래 `sample_only`, 끝 코드 2, 다음 명령 = run 별 표본 수를 붙인 줄), 다음 명령·알림 어디에도 표본 없는 명령을 권하지 않으며, §5.18.5 의 승인 판정·「사람 승인 대기」 상태에 들지 않음(그 run 에 `full_run_approval` 이 배선돼 있어도 — 표본 실행은 승인이 필요 없음). 단계의 「끝남」은 완료 표본 attempt 로 판정(승격·하류 입력은 지금처럼 안 됨). 레시피 키라 run_key 성분이 아님.
- **거부될 명령을 권하지 않음**: 전체 실행에 사람 승인이 필요한 run(§5.18.5)에서 승인 값이 null 이면, `run`·`next`·`status`·`show <단계>` 의 다음 명령·알림·`pilot_missing` 어디에도 표본 옵션 없는 `pmodel run <그 단계>` 가 나오지 않습니다. 표본 실행이 끝난 뒤의 화면도 같음(25번 ⑮).
- **사전 점검 실행은 외삽 알림을 내지 않음**(V2-06): `--precheck-only` attempt 는 실행 중·끝난 뒤 모두 `extrapolation_exceeded` 를 내지 않습니다(지금 `_wait` 는 사전 점검에도 한계를 검).
- **`show` 의 measure 뜻**(25번 ⑮): `pmodel show <도구>/<이름>/<id12>` 는 measures 마다 그 산출물의 `logs/measures_meaning.json` 에 있는 뜻 글을 함께 보임(없으면 이름만 — 지어내지 않음).

#### 5.18.3 승격 거부 문구의 옵션 이름 (V2-07 spine 몫)

`config.promotion_problems` 의 표본 산출물 거부 문구는 그 산출물 resolved_config 본문 params 에서 실제로 쓴 옵션(`sample` → `--sample`, `limit` → `--limit`)을 부르고, 「원천 단계를」 대신 「그 단계를 <옵션> 없이 다시 돌려 만든 전체 산출물을 승격함」으로 씁니다(원천 단계가 아닌 단계에도 맞게).

#### 5.18.4 외삽 표시 부풀림 — 원인은 도구 몫

- **판정**: spine 은 외삽값을 셈하지 않습니다. 실행 중 한계는 표본 measures 의 `<도구>.extrapolated_full.wall_seconds` 를 그대로 읽고(㉠ `runner.py:310-311`), 끝난 뒤 대조도 같은 값을 그대로 씁니다(㉠ `config.py:621-641` `extrapolation_alerts`). 부풀림은 도구의 셈입니다 — pbench `_frame.sample_measures`(㉠ `tools/pbench/src/pmodel_pbench/_frame.py:467-497`)가 **표본 크기와 무관한 고정 몫(입력 전체 읽기·묶음 그래프)까지** `wall × ratio` 로 곱하고, 메모리도 `base_rss_mb`(입력을 읽기 전) 위 몫 전체를 ratio 로 곱함.
- **근거 수치**: 정본은 [`pbench.md`](pbench.md) §10 머리(파일럿 measures 와 `scale_fit.json` — 표본 크기를 40배 바꿔도 도구 시간이 거의 같음 = 고정 몫이 거의 전부). 조율자가 전한 「실측 직선 추정 약 70분」은 그 파일에서 확인하지 못했습니다(`scale_fit.json` 의 `fit.ids.full_est_s` 는 다른 값 — 옮기지 않음, 출처를 직접 확인).
- **계약 자리**: 도구 몫 — pbench 는 [`pbench.md`](pbench.md) §10(`fixed_seconds`·`fixed_rss_mb`), 나머지 도구는 공통 §A3 판 2(V2-03 — mix·derive 는 다음 회차). spine 몫은 둘뿐: ① 위 「셈하지 않음」을 시험으로 고정 ② `pmodel show` 가 `extrapolated_full.basis` 와 `fixed_seconds`(있으면)를 보임.

#### 5.18.5 실행 전 사람 승인 장치 (25번 ⑩·⑫·⑭ 의 키 밖 몫)

- **선언**: 도구 tool.toml `[run]` 의 새 선택 키 `approval_param = "<파라미터 이름>"`(지금 hwp2md·pdf2md 의 `full_run_approval`, **ingest 도 같은 이름** — 2026-10-29 ingest 계약 판 11 `docs/tools/ingest.md` §16.2: 레시피가 그 키를 실은 일반 분야 13 run 만 걸림, ingest 가 실행 규약을 받기 전에는 shim 의 precheck 가 같은 판정). **판정 순서(2026-10-29 감사 RP14 뒤 — ingest.md §16.2 정본)**: 승인 판정은 실행 규약(`[run].protocol`) 검사보다 먼저. 그 도구에 `protocol` 이 없으면 아래 「판정」의 next(표본 명령·`pmodel show`)를 `pmodel run …` 으로 내지 않고 `tool_protocol_missing` 과 같은 안내(도구 문서 1절의 단독 명령 자리)를 냄 — §5.18.2 「거부될 명령을 권하지 않음」. 도구 단독 명령으로 만든 표본은 spine attempt 가 아니라 「표본 없음」으로 보이는 한계가 있음(그 도구가 실행 규약을 받으면 풀림). spine 실행 규약 층의 선언(`protocol` 과 같은 층)이라 도구 데이터 계약이 아니며 contract_version 을 올리지 않고, tool.toml 은 소스 digest 범위(`[source].include` = `tools/<도구>/src`) 밖이라 키에 닿지 않습니다. `load_tool` 의 로드 문제: 그 이름이 `[parameters]` 에 없음 · `cache_ignore` 에 없음(승인 값이 run_key·본문에 들지 않음을 선언으로 보장).
- **판정(spine)**: 표본 옵션 없는 실행에서 그 파라미터의 해석 값이 null 이면 spine 은 도구를 띄우지 않고 `human_input_needed`(끝 코드 1) — message = 「단계 <단계> 실행 <run>: 전체 실행 승인 값이 비었음」, where = 레시피 `params_from_config` 가 가리키는 config 키(예 `convert.hwp_full_run_approval`), next = 같은 base_key 의 완료 표본이 없으면 표본 명령(§5.18.2 의 run 별 표본 수), 있으면 `pmodel show <그 표본 산출물>`. 값이 null 이 아니면 spine 은 값의 옳고 그름을 판정하지 않고 도구를 띄움(도구가 판정 — 맞지 않으면 human 갈래 오류 → §5.18.1 표로 같은 코드). **`--precheck-only` 는 spine 이 막지 않고 도구에 넘김**(사전 점검이 승인 값까지 보고 같은 세 줄로 알림 — 「무엇이 빠졌나」를 실행 전에 보는 길).
- **상태**: 새 단계 상태 「사람 승인 대기」(키 `awaiting_approval`, 이름 표 `[name.stage_state]` 에 더함) — 순서 `실행 중 > 실패 > 막힘 > 결정 대기 > 사람 승인 대기 > 낡음 > 실행 가능 > 끝남 > 꺼짐`. 조건: 위 판정이 걸리고 지금 run_key 의 완료 전체 attempt 가 없음. 이유 줄 = 표본 유무와 config 키, 다음 명령 = 위 next. `next` 의 갈래: 완료 표본이 없으면 표본 실행을 계획해 확인 뒤 실행(실행 가능과 같음), 있으면 실행하지 않고 끝 코드 1.
- **기록(정체성 밖)**: 승인 값은 run 기록(`attempt_NNN/plan.json` 의 params — 지금 그대로)과 도구가 쓰는 `logs/run_context.json` 의 `params_ignored`(지금 규약 그대로)에만 남습니다. **resolved_config 재실행 머리에는 싣지 않음** — 머리는 산출물 파일이라 content_id 에 들고 규칙 판·본문의 함수입니다(§2 resolved_config 항목). 대신 `pmodel show <산출물>` 이 「다시 만드는 명령」 줄을 `pmodel tool <도구> <명령> -c <산출물>/resolved_config.yaml +<approval_param>=<run_context 의 값>` 으로 보임(25번 ⑭ 의 키 밖 몫).

#### 5.18.6 키 계산에 닿는 안건 — 바꾸지 않고 영향만 (25번 ⑦⑧⑨⑰, V2-01)

사실(㉠ 코드에서 읽음): `derivation_key` 성분에 `manifest_rules_version` 이 들고(`manifest.py:345-360`), resolved_config 첫 줄에 규칙 판이 적혀 그 파일이 content_id 에 들며, `read_resolved_config` 는 다른 규칙 판의 산출물을 「현재 규칙으로 판정하지 않음」으로 거부합니다(`manifest.py:541-547`). `_vendor/manifest.py` 사본은 열 도구(ckpt·cpt·derive·eval·hwp2md·ingest·mix·pbench·pdf2md·prep)에 있고 사본 일치 시험(`check_vendored`)이 본문 차이를 잡으며, 사본은 각 도구 `[source].include` 안이라 소스 digest 에 듭니다. `derivation_key` 는 이미 `engine`·`engine_versions` 인자를 받습니다 — hwp2md 는 지금 둘 다 None 으로 부르고 엔진 정체는 manifest `producer.engine_versions` 기록과 재사용 직전 대조로만 쓰며, pdf2md 는 이미 둘을 키에 넘깁니다(`tools/pdf2md/src/pmodel_pdf2md/run.py:870-871` — 그래서 아래 E1 의 pdf2md 비용은 넘기는 내용(커밋·탐침 digest)을 늘릴 때만 생김). spine 「같은 명령 두 번」 지름길(`runner.py:268-279`)은 원천을 읽는 run 만 빼고 run_key 일치로 도구를 띄우지 않음.

| 안 | 바꾸는 곳 | 깨지는 캐시·바뀌는 content_id | 키를 덜 건드리는 대안 |
|---|---|---|---|
| ⑦⑰ 엔진 정체를 resolved_config 본문 선택 키로(`source_inventory` 선례) | `manifest.py` 의 선택 키 목록 → 사본 열 곳 | **규칙 판을 올리면**: 모든 산출물의 resolved_config 첫 줄이 바뀌어 content_id 가 전부 바뀌고, 옛 산출물은 새 spine·새 사본이 읽기를 거부 → output/ 전부(ingest·hwp2md·pdf2md·세로 한 줄 — 수는 그때 `find output -name manifest.json` 으로) 다시 만들거나 은퇴. **판을 올리지 않으면**: 키가 없는 본문은 바이트가 같아 기존 content_id 는 그대로지만, 사본 열 곳이 바뀌어 열 도구의 소스 digest 가 바뀜 → 모든 단계 「낡음: 코드 판 변경」·캐시 미적중 → 한 번씩 다시 계산(내용이 같으면 같은 content_id 로 다시 정착, keyindex 포인터만 늘어남). 비용 = ingest 26 재계산 + hwp2md·pdf2md 전체 변환 재실행(시간 단위) | **E1**: 엔진 정체(판·커밋·탐침 digest — D2-0187 ① 의 「행동」)를 이미 있는 `derivation_key(engine_versions=…)` 로 넘김 — manifest.py·사본·규칙 판 무변경, 그 도구만 캐시 미적중(hwp2md 산출물 전부, pdf2md 는 넘기는 내용을 늘릴 때만 — content_id 는 그대로: manifest 는 content_id 밖, 본문 무변경). 재계산을 피하려면 그 도구의 개발 명령으로 기존 산출물에 새 키 포인터를 다시 적는 길(manifest 의 기록된 엔진 정체로 새 키를 셈 — 자기 산출물의 색인만, 다른 단계 상태는 바꾸지 않음) |
| ⑨ 엔진 정체를 run_key 에 | `recipe.py` run_key 성분(spine 만) | run_key 만 바뀜 — 그 키를 [engines] 쪽 도구에만 넣으면 그 도구 단계만 한 번 「낡음」→ 도구를 띄우면 캐시 적중(빠름). spine 이 엔진을 탐침해야 하는 문제(도구 코드를 spine 이 부름)가 생김 | **E2**: 지름길 예외 — `[engines]` 에 `builtin` 이 아닌 엔진을 선언한 도구(지금 hwp2md·pdf2md·cpt·eval·ckpt)는 run_key 가 같아도 도구를 띄워 도구의 재사용 직전 엔진 대조가 돌게 함. 키 무변경, 비용 = 그 단계 실행마다 도구 기동 + 캐시 조회 |
| ⑧ 표본 전용 파라미터(hwp2md `pilot`)가 전체 실행 키에 듦 | 도구 본문 params 또는 spine run_key | 도구가 전체 실행 본문에서 그 값을 null 로 쓰면 hwp2md 전체 산출물의 resolved_config 바이트가 바뀜 → **지금 도는 hwp2md 전체 변환의 산출물 content_id 가 다음 실행에서 바뀜**(다시 변환) | **E3**: run_key 만 — tool.toml `[run]` 에 표본 전용 파라미터 목록을 선언하고 spine 이 표본 없는 run 의 run_key 에서 그 값을 뺌. 그 도구 단계만 한 번 「낡음」→ 띄우면 캐시 적중(본문은 그대로라 derivation_key 동일). 층 값을 바꿔도 전체 실행이 「낡음」으로 뜨지 않음. 남는 것: 층 값을 바꾼 뒤 누가 전체를 다시 돌리면 도구 캐시는 미적중(본문에 값이 있음) — 그때만 재계산 |
| V2-01 시험 손잡이 값을 본문 선택 키 `test_knobs` 로 | `manifest.py` 선택 키 → 사본 열 곳 | ⑦⑰ 의 「판을 올리지 않으면」과 같음(열 도구 한 번 재계산) — ⑦⑰ 과 같은 회차에 묶으면 한 번으로 끝남 | **E4**: 손잡이 env 가 켜진 실행은 도구가 keyindex 를 조회·기록하지 않고, spine 지름길·`completed_outputs` 가 `test_knobs` 표지(`config.test_knobs_of`, 지금 있음)가 있는 산출물을 재사용 대상으로 치지 않음 — 키 무변경. 남는 구멍: 손잡이가 내용을 바꾸지 않는 경우(잠자기·중단 재개) 같은 content_id 디렉터리를 진짜 실행이 만나면 measures 의 표지 때문에 승격이 막힘 → 손잡이 실행은 산출물 이름에 갈래 `.test` 를 붙여 디렉터리를 가름(이름 문법의 갈래 하나 — 규칙 판 4) |

**사람 결정(2026-10-25, D2-0229)**: 엔진 정체·시험 손잡이는 산출물 정체성에 넣지 않는다. 저장 규칙 판·resolved_config 본문·content_id 는 그대로이고, 이미 만든 산출물은 다시 만들지 않는다. 엔진이 바뀌었는데 재사용함·시험 산출물을 재사용함은 E1·E2·E3·E4 로만 막는다. 엔진만 다르고 내용이 같은 두 산출물을 따로 보존해야 하면 그때 규칙 판을 올린다.

**구현(2026-10-25)**: E2 는 `runner` 가 `external_engine` 도구의 지름길을 타지 않음. E3 는 `[run].sample_only_params`(hwp2md `pilot`)를 표본 없는 run 의 run_key 에서만 뺌. E4 는 시험 손잡이 env 가 켜지면 지름길을 타지 않고 산출물 이름에 `.test` 를 붙이며, `completed_outputs` 는 `test_knobs` 표지와 `.test` 이름을 재사용으로 치지 않음. hwp2md 는 손잡이가 켜지면 캐시 조회·포인터를 하지 않음. E1 은 hwp2md 캐시 키의 `engine_versions` 에 행동(판·커밋·탐침)만 넣음 — 바이너리 해시·파이썬 판은 키 밖. 이미 만든 한글 변환 **전체** 산출물에만 그 키의 포인터를 덧붙인다(`reindex_pointers`, 파일은 고치지 않음). 표본에는 붙이지 않는다 — 붙이면 옛 표본이 재사용되고, 그 표본의 기록된 키는 바뀐 도구 코드와 달라 전체 실행 승인이 계속 막힌다. pdf2md 는 이미 엔진 판을 키에 넣고 있어 키에 더 넣지 않음.

#### 5.18.7 수용 시험(SC — 항목마다 음성 대조)

| # | 시험 | 음성 대조 |
|---|---|---|
| SC-00 | §5.18.0 — 키 고정값 단언 그대로, 사본·manifest.py 무변경 | run_key 성분 하나를 더한 대역 → 기존 run_key 단언이 잡음 |
| SC-01 | stub 도구가 사전 점검에서 `failures=[{error: "input_missing", message: "입력 X 없음", …}]` 을 씀 → `pmodel run <단계>` 화면 「무엇이」에 `input_missing` 과 「입력 X 없음」, 「다음에 무엇을」에 tool.toml recovery 전문(둘째 문장 포함), 다음 명령에 낸 줄 그대로(`--run`·`--sample` 포함), 끝 코드 2. `--json` 의 `problems[0].message`·`next` 에 같은 글 | 도구가 [errors] 에 없는 이름을 씀 → `unclassified_failure`(6), recovery 줄이 없음(지어내지 않음) |
| SC-02 | 같은 상황을 `--precheck-only` 로 — SC-01 과 같은 세 줄·끝 코드 2, 다음 명령에 `--precheck-only` 유지 | precheck.json 을 이번 attempt 전 시각으로 둔 대역 → 「도구가 자세한 내용을 남기지 않음」 꼴(옛 기록을 이번 실패로 읽지 않음) |
| SC-03 | class 표: human → `human_input_needed`(1, 맺음 줄이 `pmodel decide` 를 권하지 않음) · environment 사전 점검 → 3, 전체 실행 → 6 · data·contract·bug → 6 | environment 전체 실행 실패를 3 으로 내는 대역 → D2-0195 ① 단언이 잡음 |
| SC-04 | `pmodel run s --run r1 --limit 2 --precheck-only` 통과 뒤 다음 명령 = `pmodel run s --run r1 --limit 2`, 옵션 바꾸기 안내 줄에도 `--run r1` | `--run` 을 빼는 대역 → 단언이 잡음 |
| SC-05 | 표본 사슬 중 하류 단계의 `ref_unresolved` 다음 명령에 사슬의 `--limit N`; 만드는 단계가 막혀 있으면 실행 가능한 앞 단계를 권함 | 막힌 만드는 단계를 그대로 권하는 대역 → 잡음 |
| SC-06 | run 항목 `sample_from_config: x.pilot`(값 `[{count: 3}, {count: 4}]`) → `pilot_missing`·표본 안내가 `--sample files:7`; 정수 값 5 → `files:5` | 첫 원소의 count 만 쓰는 대역 → `files:3` 이 되어 잡음 · `sample_from_config` 를 더해도 그 run 의 run_key 가 같음(같은 레시피에서 키만 더한 두 묶음 대조) |
| SC-07 | `approval_param` 선언 도구, 값 null: 표본 전 → 상태 「사람 승인 대기」, 다음 명령 = 표본 명령(SC-06 의 수); 표본 끝난 뒤 → 다음 명령 = `pmodel show <표본 산출물>`; `run`·`next`·`status`·`show <단계>` 출력 어디에도 표본 옵션 없는 `pmodel run <단계>` 가 없음; 표본 없는 `pmodel run <단계>` → 도구를 띄우지 않고 `human_input_needed`(1) | 값을 채움 → 도구가 뜨고 전체 실행 명령이 다음 명령에 나옴 · `approval_param` 이 `cache_ignore` 에 없는 tool.toml → `load_tool` 로드 문제 |
| SC-07b | `sample_only: true` 단계(승인 배선 있음): 상태가 「사람 승인 대기」가 아님, 다음 명령에 표본 없는 명령이 없음, 표본 없는 `pmodel run` → `sample_not_supported`(갈래 `sample_only`, 2) | 같은 레시피에서 `sample_only` 를 뺌 → 승인 판정이 걸려 상태가 「사람 승인 대기」 |
| SC-08 | 승인 값을 바꿔도 run_key·derivation_key·content_id 가 같음(승인 값만 다른 두 실행) · `pmodel show <산출물>` 의 「다시 만드는 명령」 줄에 `+full_run_approval=<값>` | 승인 값을 run_key 성분에 넣는 대역 → 두 run_key 가 달라 잡음 |
| SC-09 | `--precheck-only` 가 외삽 한계를 넘는 시간(가짜 시계·`PMODEL_STUB_SLEEP`)이어도 `extrapolation_exceeded` 없음 | 같은 시간의 전체 실행 → 알림 있음 |
| SC-10 | `--limit` 로 만든 표본 산출물의 승격 거부 문구에 `--limit` 이 있고 `--sample` 이 없음 | `--sample` 로 만든 산출물 → `--sample` |
| SC-11 | spine 은 외삽값을 다시 셈하지 않음: 표본 measures 의 `extrapolated_full.wall_seconds` 를 바꾸면 실행 중 한계가 정확히 그 값 × 배수 | spine 이 표본 시간 × ratio 를 스스로 곱하는 대역 → 한계가 달라 잡음 |
| SC-12 | `pmodel show <산출물>` 의 measure 줄에 `logs/measures_meaning.json` 의 뜻 글 · `extrapolated_full` 의 `fixed_seconds` | 뜻 파일이 없는 산출물 → 이름만(빈 뜻을 지어내지 않음) |

#### 5.18.8 영향받는 도구·문서

- **spine(구현 spine-builder)**: `runner.py`(`_failure`·`tool_error`·`_wait`·`pilot_alerts`·`stage_status`·`next_stage`·다음 명령 조립), `config.py`(`promotion_problems`), `spec.py`(`[run].approval_param` 로드), `recipe.py`(run 항목 `sample_from_config` 키 허용·해석), `cli.py`(`EXIT_CODES` 1 묶음에 `human_input_needed`, 맺음 줄 예외, `show` 의 뜻·다시 만드는 명령 줄), 문구 파일 `spec/cli_ko.toml`(`[problem.human_input_needed]`·`[name.stage_state].awaiting_approval`·필요한 화면 줄 — §5.11.3 (b) 의 코드↔문구 폐포). 줄 수는 §5.15 상한 안(코드 줄).
- **도구 tool.toml(키 무영향 — 소스 digest 밖)**: hwp2md·pdf2md `[run] approval_param = "full_run_approval"`. 레시피: hwp2md·pdf2md(kci·police_manual) run 항목에 `sample_from_config`, `pilot_pdf` 단계에 `sample_only: true`. config: `pdf_pilot` 주석 갱신(§5.18.2). 둘 다 spine 이 그 키를 받은 **뒤에** 넣음(지금 넣으면 strict 로드가 거부).
- **pbench**: [`pbench.md`](pbench.md) §4.3.1(`title_answer`)·§10(고정 몫 외삽) — 이 회차 pbench 계약 판 2(content_id 한 번 바뀜 — §5.18.0 예외).
- **derive**: pbench 와 바이트 같은 공유 사본 `_frame.py`·`typechecks.py` 를 같은 회차에 같게 고침(행동 무변경 — 고정 몫 인자는 선택, kind 목록은 derive 가 쓰지 않음). 소스 digest 만 바뀌어 derive 단계가 한 번 다시 돎.
- **시험(test-engineer)**: SC-00~12, 끝 코드 6 을 단언하던 도구 입력 오류 시험의 갱신(§5.18.1), D2-0220 ③ 의 `runner._wait` 결함 회귀 시험.
- **사용자 문서(ux-manager 확인)**: `docs/guides/사용자시나리오.md` 의 전체 변환 승인 대목(「사람 승인 대기」 상태와 `pmodel show` 의 다시 만드는 명령), 끝 코드 표(1 에 사람이 적는 승인 값).

### 5.19 흐름 파일·입력 타입 대조 (H4, 2026-10-28 — D2-0225·D2-0244)

범위 = 설계 §5.0.5 ①의 소비자 쪽 아님(ckpt 는 ckpt.md §11) · ⑤⑥⑦⑨. md_docs 공통 꼴·sft/rl 계약은 밖. **키를 바꾸지 않음**(§5.18.0 과 같음 — 흐름 이름은 캐시 키·resolved_config 본문·content_id 에 넣지 않음).

#### 5.19.1 흐름 파일

- **자리**: `recipes/<레시피>/flows/<이름>.yaml`. 이름 = 파일 stem = 본문 `name`. 닫힌 일곱: `eval_only`·`sft_only`·`cpt_then_sft`·`sft_then_rl`·`instruct_then_rl`·`cpt_sft_rl`·`research`.
- **고르기**: config `project.flow`(문자열, 필수). 기본값 `research`(지금 레시피 tiny_* 사슬). 없는 이름·파일 없음 → `recipe_invalid`(끝 코드 2, 어디 = 그 키·경로).
- **최상위 키**(닫힘): `schema_version`(1)·`name`·`description`·`ends`(단계 이름 목록, 1개 이상)·`uses?`·`planned?`·`overrides?`. 그 밖은 로드 오류. `RECIPE_TOP` 에 `flows` 를 넣지 않음.
- **`uses`**: 카탈로그(`recipe.yaml` stages) 이름만. 없으면 `ends` 각각의 상류 폐포(`_upstream`) 합. `enabled_by` 는 흐름이 끄지 않음.
- **`planned`**: 카탈로그에 **없는** 이름만. 로드는 통과. `next`·`status` 는 있는 단계만 걷고, 구현된 `uses` 가 모두 끝났고 `planned` 가 남으면 상태 이유 = 「이 흐름의 다음 단계 <첫 planned> 은 아직 레시피에 없습니다」(실행 단계 아님, 끝 코드 0).
- **`ends`**: 각 원소는 `uses` ∪ `planned`. 구현된 끝 = `ends` ∩ 카탈로그.
- **`overrides`**: 키 = 카탈로그 단계 이름. 값 = `{init|model|model_native: "art://…"}` 만(`MODEL_ROLES`). 그 단계 run 의 그 역할을 덮음. 다른 consumes 역할은 거부. 로드 때 타입 폐포: 참조가 가리키는 생산 타입 ⊆ 그 역할 `[[consumes]].type` 의 `is_a` 사슬(생산자가 아직 없으면 역할 선언 타입만 봄 — 실행 때 §5.19.3 이 다시 봄).
- **`(도구, 산출물 이름)` 한 단계만**: 레시피 전체에서 같은 `(tool, outputs 값)` 을 두 단계가 내면 로드 오류. 지금 카탈로그가 어기면 구현 전에 레시피를 고침(고치는 것은 이 회차 구현의 전제 — 어긴 쌍이 있으면 지시서에 적음).

#### 5.19.2 `next`·`status`

- `next_stage` / `all_status` 의 걷는 집합 = 레시피 파일 순서 ∩ 흐름 `uses`(구현된 것). `pmodel next --stage <끝>` 은 그 끝이 `uses` ∪ `planned` 가 아니면 `input_invalid`.
- 흐름 이름은 화면 한 줄(`[screen.next.flow]` — 「흐름 <이름>」). `--json` 에 `flow`(문자열) 키를 **더함**(닫힌 목록 11).

#### 5.19.3 해석 때 타입 대조

- `resolver.resolve` 뒤, 파라미터로 넘기기 전: 입력 산출물 `manifest.type` 이 그 역할 consumes 타입 또는 그 `is_a` 하위가 아니면 `input_invalid`(어디 = 단계·역할·실제 타입·기대 타입). 도구 precheck 보다 먼저. `is_a` 해석은 이미 `spec.TypeRegistry` 에 있음.

#### 5.19.4 기록(정체성 밖)

- 흐름 이름은 attempt `plan.json`의 `flow`에만 기록합니다(D2-0335). 산출물의 `logs/run_context.json`은 도구가 한 번 쓴 뒤 spine이 덮어쓰지 않습니다. **resolved_config 본문·derivation_key·run_key·manifest 닫힌 필드에 넣지 않음** — 같은 입력·같은 파라미터면 흐름이 달라도 재사용(D2-0047).

#### 5.19.5 구현 예산·모듈

- 새 모듈 `flows.py`: `FLOW_TOP`·`MODEL_ROLES`·`load_flow(path) -> Flow`·`chain(bundle, flow) -> tuple[str, …]`·`apply_overrides(bundle, flow)`. 호출은 `recipe.load` 와 `runner.next_stage`/`all_status`/`resolver` 끝. **코드 줄 순증 ≤ 150**(지금 5833/6000). 넘치면 기존 주석·죽은 가지를 줄임. 상한은 올리지 않음.

#### 5.19.6 수용 시험(FL — 항목마다 음성 대조)

| # | 시험 | 음성 대조 |
|---|---|---|
| FL-01 | `project.flow = research` 로 `next` 가 tiny_* 사슬의 첫 미완만 봄 | `eval_only` 로 바꾸면 `tiny_cpt` 를 고르지 않음 |
| FL-02 | 없는 흐름 이름 → `recipe_invalid` | 파일을 그 이름으로 두면 통과 |
| FL-03 | `overrides` 에 `corpus:` 역할 → 로드 오류 | `init:` 만 있으면 통과 |
| FL-04 | 입력 manifest.type 이 consumes 와 `is_a` 불일치 → `input_invalid`(도구 띄우기 전) | `checkpoint_native` → `checkpoint_hf` 역할은 통과(D2-0244 `is_a`) |
| FL-05 | 같은 `(tool, 산출물 이름)` 두 단계 → 로드 오류 | 이름만 다르면 통과 |
| FL-06 | 구현된 uses 끝 + planned 남음 → 화면 문구, 실행 단계 없음, 끝 코드 0 | planned 를 uses 에 넣으면 로드 오류 |
| FL-07 | 두 흐름이 같은 tiny_init 파라미터로 실행 → content_id 같음(흐름 이름이 키 밖) | 흐름 이름을 resolved_config 본문에 넣는 대역 → content_id 달라 잡음 |

### 5.20 P1 마무리 묶음 코드 회차의 spine 몫(2026-10-31, contract-designer — 사람 결정 D2-0281·D2-0282·D2-0283·D2-0284, 문안 D2-0285 — 구현됨)

> 함께 읽을 곳: `docs/tools/ingest.md` §22(설정 파일 표·로더 규칙·shim·시험 CF·RP·BK·AL·JB). **불변 조건**: run_key 구성요소·`RUN_RULES_VERSION`·manifest 규칙 판·`_vendor/manifest.py` 를 바꾸지 않음(모든 산출물의 정체 불변).

① **설정 로더**(ingest.md §22.1): `config.yaml` ⊕ `config/*.yaml`(이름 순, 깊이 합침, 같은 키 경로가 두 파일이면 새 문제 코드 `config_duplicate_key`) → `config.local.yaml`. `merge_config` 의 origin = `config:<파일>`·`config_local`. 나누기 전후 모든 run 의 params·run_key 가 같음(시험 CF1)이 이 회차의 합격 조건. cli_ko 에 `config_duplicate_key` 세 문장.

② **「끝남」 run 을 다시 띄우지 않음**: `pmodel run <단계>` 는 상태가 `done`(이유 「끝남(도구 단독 실행)」·「끝남(호환)」 포함)인 run 을 기본적으로 띄우지 않고 「이미 끝남」으로 셈. 현행 코드의 산출물이 별도로 필요하면 `pmodel run <단계> --run <실행> --rebuild-compatible` 로 **호환 완료만** 다시 실행할 수 있다. 같은 `run_key` 의 완료 재사용과 단독 실행 완료는 이 옵션으로 우회하지 않는다(단독 산출물 재생성은 기존 `pmodel_core.retire` 경로). 옵션은 `run_key` 에 들지 않으며, 승인 값·실행 스위치·권리·봉인·자원·게이트 검사는 그대로 적용한다. 새 산출물도 기존 승인 절차를 따르고 승인 별칭을 자동 변경하지 않는다. 까닭: 기본 동작은 attempt 없는 shim 산출물의 전량 재등록(수 시간)을 막되, 호환 선언 뒤 현행 코드로 만든 산출물의 검토·승인 경로는 명시적으로 열어 둔다. 시험 RP2 및 호환 재생성 회귀 시험.

③ **`pmodel show --approval-lines <단계>`**(새 선택 — 쓰기 없음): 그 단계에서 「사람 승인 대기」인 run 마다 한 줄 `<설정 키>: D2-____@<가장 최근 완성 표본 raw 산출물 id 앞 12자>`(설정 키 = 그 run 의 `[run].approval_param` 이 가리키는 `params_from_config` 값). 결정 번호 자리는 비워 둠(사람이 장부 번호를 적음 — spine 은 장부 번호를 만들지 않음). 완성 표본이 없으면 `<설정 키>: (표본 없음 — 먼저 <표본 명령>)`. 표본이 「실질 전체 표본」이면 그 줄에 「승인 근거 안 됨」 표시(ingest §17.3 ⑥ 판정을 manifest 의 `ingest.sample` measure 로 — 공용 이름 규약 `<도구>.sample`). 화면 문구 cli_ko `[screen.show].approval_line`·`approval_none`·`approval_not_basis`. 시험 AL1.

④ **`pmodel run <단계> --jobs N`**(동시 실행): 같은 단계의 run 을 최대 N 개 동시에(기본 1 = 지금 동작). 다음 run 을 띄우기 전에 `/proc/meminfo` 의 `MemAvailable` 이 config **`compute.jobs_memory_floor_gb`** 이상인지 보고 아니면 기다림(폴링 — 실행기 고정값 간격). 한 run 이 실패하면 이미 뜬 run 은 끝까지, **새 run 은 띄우지 않음**. **순차(기본 `--jobs 1`)는 다름** — 실패해도 남은 run 을 차례로 띄움(지금 `runner.py` 동작, ㉡ 감사 RP48). 둘을 맞출지는 다음 spine 회차 안건(spine 코드 줄 5,999/6,000 — 줄 줄이기와 함께; 이 회차는 코드를 고치지 않고 동작을 그대로 적음). `--jobs` 와 `--sample`·`--limit` 은 함께 쓸 수 있음. ssh 실행기에는 적용하지 않음(local 만 — 다른 실행기는 거부 `option_not_supported`). 시험 JB1.

⑤ **양식 절**: 이 문서와 새 `packages/pmodel-core/README.md` 에 「입력·출력 양식」(run 디렉터리·status 파일·manifest 예시 한 벌·`pmodel show`·`pmodel status --json` 의 예시) — ingest.md §22.8 의 틀.


#### 5.20.1 입력·출력 양식 (⑤ — 예시는 합성 도구 stub-a 의 tiny 레시피 실제 출력에서, 실제 원천 글 없음)

**① 설정 파일 꼴** — 레시피 폴더(`recipes/<레시피>/`)에 이렇게 둡니다. 읽는 순서: `config.yaml` → `config/*.yaml`(이름 순) → `config.local.yaml`(이 기계의 값만, git 제외).

```
recipes/police/
  config.yaml            # 공통: schema_version · project · compute · sources.use · base_model · people · schedule · fixed
  config/ingest.yaml     # sources 의 use 밖 · screening · qa
  config/convert.yaml    # convert          config/holdout.yaml  # holdout · bench     config/clean.yaml  # clean
  config/mix.yaml  cpt.yaml  synth.yaml  sft.yaml  rl.yaml  eval.yaml  decision.yaml  serve.yaml
  config.local.yaml      # 바꾸고 싶은 키만(합친 설정에 있는 키만 — 오타는 config_unknown_key)
  recipe.yaml  sources.toml  gates.toml  outdated.toml
```

```yaml
# config.yaml (공통)                     # config/convert.yaml (단계별)
compute:                                  convert:
  offline: true                             pdf_engine: mineru
  jobs_memory_floor_gb: 32                  spacing_word_len: {detect: 4.5}
```

같은 키(잎)를 두 파일에 적으면 `config_duplicate_key`(두 파일·키를 보임). 한 매핑(`sources`)이 두 파일에 걸치는 것은 키 집합이 안 겹칠 때만. `config/` 밖의 다른 yaml 은 읽지 않음. 값이 같으면 파일을 옮겨도 run_key 가 같습니다(파일 이름은 `pmodel show` 가 아니라 로더의 origin 표에만).

**② run 디렉터리** — `<출력 루트>/_runs/<단계>/<run 이름>/`:

```
status.json                  # 도구가 마지막에 씀(완료 판정의 보조 — 완료는 manifest 유무)
attempt_001/                 # 시도마다 하나(자동 재시도 없음)
  plan.json  params.json  handle.json  events.jsonl  rc  stdout.log
```

`plan.json`(spine 이 씀 — run_key 구성요소와 실행 문맥. 최상위 키는 이 15개가 전부이고 `components.params` 만 줄여 보임):

```json
{"stage": "make", "run_id": "easy", "tool": "stub-a", "command": "make", "executor": "local",
 "run_key": "sha256:bd8e23…", "base_key": "sha256:e08acd…", "sample": null, "limit": null, "precheck_only": false,
 "resume": false, "resumed_attempt": null, "accept_risk": null, "sample_inputs": {},
 "components": {"rules": 1, "stage": "make", "run_id": "easy", "tool": "stub-a", "tool_version": "0.1.0", "contract_version": 1,
                "command": "make", "source_digest": "sha256:9b09ac…", "inputs": {},
                "params": {"adapter": "tiny", "source": "tiny", "score": 0.8, "rights": {"train": "poc_only", "store": "allow"}}}}
```

`status.json`(도구가 씀 — 표본 실행은 `status.sample.json`):

```json
{"state": "completed", "exit_code": 0, "error_type": null, "seconds": 0.013, "cached": {"items": false}, "items": "stub-a/items-easy/8e74f2d65d12"}
```

**③ 산출물과 manifest** — `<출력 루트>/<도구>/<이름>/<id 12자>/`(불변, manifest 가 마지막에 쓰임): `manifest.json` · `resolved_config.yaml` · `measures.json` · `access.json` · `logs/` · 데이터 샤드. `manifest.json`(요약):

```json
{"type": "smoke_items", "name": "items-easy", "version": 1, "content_id": "merkle:sha256:8e74f2d65d12…",
 "derivation_key": "sha256:1f8193…", "params_hash": "sha256:36a865…", "contract_version": 1, "parents": [],
 "producer": {"tool": "stub-a", "tool_version": "0.1.0"}, "provenance_class": "synthetic",
 "rights": {"train": "poc_only", "store": "allow", "distribute": "deny"},
 "files": [{"path": "items/part-00000.jsonl", "sha256": "5baff8…", "size": 1781}]}
```

**④ 결정 장부 한 줄**(`recipes/<레시피>/ledger/decisions.jsonl`, 덧붙이기만):

```json
{"id": "R-2b29eb77", "kind": "revoke", "decision": "표본 입력으로 만든 시험 판 — 전체 판으로 대체", "evidence": "…", "approved_by": "…", "date": "2026-10-31", "scope": "run", "refs": {"content_id": "merkle:sha256:7278d9…"}, "ts": "2026-10-31T02:13:59+00:00"}
```

**⑤ 검사 명령**: `pmodel status [--stage <단계>] [--json]`(단계마다 상태·이유·다음 명령) · `pmodel show <단계>|<도구>/<이름>[/<id12>] [--verify]`(자세한 내용·내용 지문 재계산) · `pmodel show --approval-lines <단계>`(승인 줄 초안 — `<설정 키>: D2-____@<표본 raw id 12자>`, 쓰기 없음) · `pmodel run <단계> --jobs N`(같은 단계의 run 을 N 개 동시에, 남은 메모리가 `compute.jobs_memory_floor_gb` 이상일 때만 새로 띄움). `--json` 의 틀은 `{"schema": "pmodel.cli/1", "command", "ok", "exit_code", "result", "problems", "alerts", "next"}`.

### 5.21 막힌 곳 고침 회차(재현 검증 뒤, 2026-10-31 — 사람 결정 D2-0288·D2-0289, 문안 D2-0290 — 구현됨, 12 만 미룸)

> **현재 상태(2026-11-01 P1 마감 정리, D2-0305)**: 1~11 구현됨(화면 줄 자르기 `cli.py` `CLIP`·표본 옵션 `recipe.sample_option`·「승인하기」 절·ingest 판 17 의 색인 행 고르기·pdf2md `[compat]`·`show`/`report`·`scripts/research/2026-10-31_*`·상한 7,000). 8 은 사람 결정 D2-0291 ② 로 「옛 판은 물림(retire)」으로 바뀜. 12 의 설치 설정 고정은 D2-0291 ① 로 다음 네트워크 개발 회차에 미룸(Q2-138·Q2-139 닫힘). 아래 「이 절은 문안」·「구현 대기」 문구는 쓴 때의 기록입니다.

> 근거: 재현 보고 `work/repro-p1/compare/report_final.md`(깨끗한 사본에서 P1 표본 재수행 — 소스 지문 넷 같음, 같은 params 인 산출물은 산출 파일 같음, content_id 차이는 계약 판·입력 참조 몫 ㉢ 재현 담당). **불변 조건: 기존 산출물 낡음 금지** — 아래 표의 「출력 바이트」 칸이 「영향 없음」이 아니면 그 줄의 우회를 따름. **지금 본 트리의 판 17 표본 재실행이 끝날 때까지 `tools/*/src`·`packages/pmodel-core/src` 는 고치지 않음**(D2-0289) — 이 절은 문안.

| # | 막힌 곳 | 정함 | 출력 바이트 | 담당 |
|---|---|---|---|---|
| 1 | 공용 명령 화면이 사전 점검 실패 사유를 안 보임 | 도구 표준 출력의 마지막 JSON(precheck 항목·메시지·`recovery`)을 읽어 세 줄 화면(§5.18.1)에 — 항목 이름은 `--json` 에만, 화면은 메시지·회복 문구 | 영향 없음(화면) | spine |
| 2 | 「다음 명령」이 도구가 받지 않는 표본 옵션을 권함 | 도구 `[parameters]` 에 있는 표본 옵션(`--sample files:<N>[,rows:<M>]`·`--limit <N>`)만으로 짓기(`recipe.sample_option` 을 화면 다음 명령에도) | 영향 없음 | spine |
| 3 | 화면 한 줄이 6KB(산출 경로·문제 목록 이어 붙임) | 화면 줄은 가로 300자에서 자르고 「… (전체는 `--json`)」 — `--json` 은 그대로 | 영향 없음 | spine |
| 4 | 문서 결함 — ① 승인하기 절 없음 ② 표본 잇기 규칙(어떤 표본이 어느 단계 입력이 되나 — 표본 사슬 S1)이 여러 곳에 흩어짐 ③ 옛 문구(「수집은 도구 단독」·「convert_pdf 아직 없음」·「설정은 config.yaml 하나」) ④ git 에 없는 참조(`docs/reviews` — 저장소 밖) ⑤ 표본 권장 꼴·소요가 빠진 14원천 ⑥ 한글 문서 파일럿 층 몫 합 ⑦ 폐쇄망 엔진·가중치·rhwp 이진 배치 | ① `docs/guides/사용자시나리오.md` 에 「승인하기」 절 하나(`pmodel show --approval-lines` → config.local.yaml → `pmodel run`) ② 같은 문서의 「표본으로 먼저」 절 한 곳이 정본(표본 사슬 규칙 — 앞 단계의 같은 꼴 표본만 입력, 표본 산출물은 승격 불가), 다른 문서는 그 절을 가리킴 ③ 옛 문구를 지금 사실로(공용 실행 명령 `pmodel run register`, `convert_pdf` 있음, 공통 + 단계별 설정) ④ 저장소 밖 경로는 「작업 기록(저장소 밖)」 표시 또는 저장소 안 문서로 바꿈 ⑤ 권장 꼴·소요 표에 14원천(law·admrul·precedent·aihub_115·aihub_criminal·aihub_admin·aihub_019·aihub_trustbench·aihub_mrc016·aihub_news_mrc·kci·police_manual·police_textbook·police_investigation_textbook) — 소요 = 재현 실측(`work/repro-p1/compare/batch_results*.txt` ㉢ — 예 mrc016 `files:1` 592초·admrul `files:20` 138초; **law 는 재현에서 돌리지 않아 실측 없음 — 구현 회차가 잼**) ⑥ 숫자를 문서에 복제하지 않고 「config `convert.hwp_pilot.strata` 몫의 합(지금 135)」 꼴 ⑦ 설치 꾸러미는 만들지 않고, 다른 기계에서 복사해 오는 자리와 확인 명령만: MinerU 가중치(`containers/extract-gpu/mineru-weights.lock.json` 의 sha256·크기 → precheck `env.engine_weights`), rhwp 이진(`<work_dir>/tools/bin/rhwp` → precheck `env.engine_present`), uv 캐시·휠(`uv sync --offline --frozen` 이 성공하면 됨) | 영향 없음(문서) | 문서 ①②③④⑥⑦ = contract-designer·ux-manager, ⑤ = tool-builder(실측 표) |
| 5 | 행정규칙 표본이 첨부 색인 전체(204,852 행 ㉢)를 등록 — §12.4 「표본 파일의 레코드가 가리키는 색인 행만」과 다름 | 계약 그대로 두고 구현을 계약에 맞춤(표본일 때만 고른 레코드가 가리키는 색인 행) | **표본 산출물만 바뀜** — 전체 실행은 모든 레코드를 고르므로 같은 색인 행 → 전체 산출물 바이트 불변(시험이 증명). 승인된 행정규칙 전체 산출물은 그대로 | tool-builder(ingest) — **이 회차의 ingest 코드 변경은 지금 승인 대기·전체 실행 대기 원천들의 전체 실행이 끝난 뒤**(소스 지문이 바뀌면 그 표본 승인이 다시 필요 — ingest.md §22.3) |
| 6 | 깨끗한 사본에서 실패하는 시험 25건 ㉢ | 외부 자원·고정 경로(corpus·모델·rhwp·GPU·본 트리 산출물)에 기대는 시험 = 자원이 없으면 **이유를 적고 건너뜀**(`pytest.skip("<자원> 없음 — <자리>")`, 조용한 통과 금지); 분야 어휘·라이선스 머리·ruff 결함 = 고침 | 영향 없음 | test-engineer |
| 7 | 변환 엔진이 가중치 폴더에 잠금 파일을 씀(읽기 전용 배치에서 실패) | 잠금 자리를 작업 영역(`<work_dir>/locks/mineru/`)으로 — **먼저 엔진이 받는 환경 변수로**(`containers/extract-gpu/mineru.env` — pdf2md 소스 밖, 정체 밖)로 되면 그것만; 코드가 필요하면 pdf2md 에 `[compat]`(D2-0271 장치 — 도구별 선택)을 같은 커밋에 두어 기존 md 산출물이 「끝남(호환)」 | 영향 없음(가중치·출력 그대로) — 코드 변경 시 낡음은 `[compat]` 로 막음. **명령 제한(D2-0422)**: `[compat]` 에 선택 키 `commands = ["<명령>", …]` — 있으면 호환은 그 명령의 run 에만 적용(`runner._compat_why` 가 옛·새 성분의 `command` 가 목록 안일 때만 호환을 돌려줌), 없으면 도구 전체(지금과 같음). 이름은 `[tool].commands` 안의 비지 않은 목록이 아니면 선언 오류(`spec._compat_from` 과 계약 시험 `toolspec` 이 같은 판정). 한 명령의 출력 규칙만 바뀐 판에서 나머지 명령의 완료 산출이 「낡음」으로 보이는 것(완료 단계가 낡아 보임)과, 바뀐 명령의 옛 산출이 호환으로 재사용되는 것(D2-0418 형 사고)을 함께 막는다. 상태 화면 문구(「끝남(호환)」)는 그대로. 시험 `test_compat_why_commands_*`·`test_compat_commands_*` | tool-builder(pdf2md) |
| 8 | 평가용 목록이 도구 직접 실행으로 만들어져 승인 항목이 안 뜸 | **(2026-10-31 고침 — 옛 문안 「같은 content_id 로 수렴」은 틀림)**: 도구 직접 실행 판은 입력 참조를 `…@v3`(판 번호), spine 실행은 `…@approved`(별칭)로 resolved_config 에 적어 params 가 달라 content_id 가 다름(`760412bba16d` ≠ `001fb62dd3b3` ㉢ 구현자; 담긴 목록 `registry.json` 은 sha256 같음). 그래서 **같은 내용의 새 판을 공용 실행으로 한 번 만들어 사람이 승인하고, 옛 판은 그대로 둠**(지우지 않음 — 불변; 하류는 승인 별칭으로 새 판을 씀) — 사람 확인 open.md Q2-138 → **D2-0291 ② 로 닫힘: 새 판 승인, 옛 판은 물림(retire)** | 영향 없음(담긴 목록 같음 — 새 판은 참조 표기만 다름) | 운영(조율자) — 코드 없음 |
| 9 | PDF 변환 보고·쪽 그림이 `scripts/pilot/` 의 개발 스크립트 | pdf2md `dev_commands` 에 `show`(문서 하나의 쪽 그림·본문 대조 — hwp2md `show` 꼴)·`report`(파일럿 대조표) | 영향 없음(산출물을 만들지 않는 명령) — 소스 변경 낡음은 7 의 `[compat]` 로 | tool-builder(pdf2md) |
| 10 | 결정 근거 스크립트가 git 밖(`work/`) | `work/ingest-ga/excl/build_exclusions.py` → `scripts/research/2026-10-31_kbl_exclusions/`, `work/ingest-v1cmp/` → `scripts/research/2026-10-31_v1_115_reconcile/`(읽기 전용 보관 — 실행 경로 그대로 적음; 2026-10-31 옮겨짐) | 영향 없음 | tool-builder |
| 11 | spine 코드 줄 상한 6,000 → 7,000(사람 결정 D2-0289 ③) | 상수 자리 `scripts/measure_loc.py` `SPINE_MAX_LINES` 와 시험 `packages/pmodel-testing/tests/test_p0_contract.py`(상수 문자열 대조)·설계 문서의 상한 문구 | 영향 없음 | spine-builder |
| 12 | 실행 파이썬 고정 3.14(D2-0289 ① — 기본 작업 공간만, 학습·PDF 엔진 환경은 3.12) | 문서에 적음(README 「환경별 파이썬 판」 표). **`requires-python` 좁히기는 이 기계에서 못 함**(오프라인 lock 재해석에 필요한 pydantic-core 휠이 캐시에 없음 ㉢ 구현자) → **네트워크가 되는 기계에서** data-cpu 도구 일곱(ingest·pdf2md·hwp2md·pbench·prep·derive·mix)과 `packages/*` 만 `">=3.14,<3.15"` 로 좁히고 `uv.lock` 재생성(휠 판이 바뀌지 않음을 lock diff 로 확인); **학습 이미지 3.12 도구(cpt·ckpt·eval)는 제외** — 사람 확인 open.md Q2-139 → **D2-0291 ① 로 닫힘: 지금 하지 않음, 다음 네트워크 개발 회차에** | 영향 없음(지금 3.14 로 돌고 있음 — 열쇠 그대로; lock 의 휠 판이 같아야 함) | spine-builder(루트·packages)·tool-builder(tools) — 네트워크 되는 기계에서 |

**구현 단위**(파일 겹치지 않게): spine-builder = `packages/pmodel-core/src/pmodel_core/{cli.py,runner.py}`·`spec/cli_ko.toml`(1·2·3)·`scripts/measure_loc.py`(11)·루트·packages 의 pyproject(12) · tool-builder = `tools/ingest/**`(5)·`tools/pdf2md/**`·`containers/extract-gpu/mineru.env`(7·9)·`scripts/research/2026-10-31_*`(10)·README 표(4⑤)·tools 의 pyproject(12) · test-engineer = 6 의 시험과 아래 시험 · 문서(4 ①②③④⑥⑦) = contract-designer → ux-manager 검토.

**시험 기준**: UX1 사전 점검 실패 시 화면에 메시지·회복 문구(항목 이름은 `--json` 에만) · UX2 다음 명령이 도구의 표본 옵션만 · UX3 화면 줄 ≤ 300자 + `--json` 은 전체 · AD1 행정규칙 표본 = 고른 레코드가 가리키는 색인 행만, 전체 실행 산출물 바이트가 지금과 같음(회귀) · TS1 깨끗한 사본(자원 없음)에서 실패 0 — 건너뜀마다 이유 글 · PD1 잠금 파일이 가중치 폴더에 생기지 않음(읽기 전용 마운트 흉내) · PD2 `show`·`report` 가 산출물을 만들지 않음, `[compat]` 이 있으면 기존 md 산출물 상태 「끝남(호환)」 · EV1 `pmodel run holdout_ids --run eval` 이 기존과 같은 content_id(실데이터 — 운영 확인) · LOC1 상한 7,000 상수·시험 문자열 일치.

### 5.22 단계 3 spine 몫 (2026-11-06 — 사람 결정 D2-0383·D2-0391 ④·D2-0394·D2-0395 로 구현, 정리 D2-0398 — 감사 IM1·IM3·IM4·IM15)

> 단계 3(모델 반입 사슬·사전 등록)이 spine 에 요구한 것의 **정본**입니다. 이유·사람이 따라 할 순서는 `docs/tools/ckpt.md` §13.1, 설계 요약은 architecture §5.0.5 ⑫. 구현 `eachmodel.py`·`runner._env`·`gates.opening_ok`·`registry._gate_problems`.

① **`each_model`**(레시피 run 키 `each_model: {list: <config 목록 키>, use: candidate | baseline | primary}`) — 로드 때 한 번(`recipe.load_bundle` ②-b) 목록의 모델 이름마다 **정적 run 하나로 펼침**. 이 뒤의 runner·flows·gates 는 펼친 문서만 보며 `each_model` 키를 모름. 펼친 run 의 id·산출물 갈래 이름 = 등록부 이름의 `.` 을 `-` 로 바꾼 것(바꾼 이름이 겹치거나 규칙 `[a-z0-9][a-z0-9-]*` 에 안 맞으면 로드 오류), 파라미터 `model` = `base_model.models.<이름>` 항목 + `name`·`use`(둘이 run_key 에 듦 — 모델 선언이 바뀌면 그 run 만 새 키; 도구 정체성에서 `name`·`use` 를 빼는 것은 도구 몫, ckpt §14.2 8). `each_model` 이 없는 run 은 같은 객체라 run_key·base_key 가 한 글자도 안 바뀜(시험 `test_static_runs_keep_run_key_and_base_key`). `primary` = config 키에 등록부 이름 하나가 적힌 자리(`base_model.primary`)에서 그 항목을 넣는 이름 간접 참조(목록 하나짜리). 한 단계의 여러 목록에 같은 이름이 있으면 run 하나(`use` 는 candidate 가 이김; 배선이 다르면 오류). 펼친 단계가 상류 펼친 단계의 산출을 이름만으로 가리키면 **같은 이름의 갈래**를 읽음.

② **`_model`·`_empty` 내부 표지** — 펼친 run 에 spine 이 `_model: {name, use, list}` 를 붙이고(plan_stage 가 이것을 파라미터 `model` 로 바꿈), 목록이 비어(`null`·`[]` = 미정) 아무 run 도 안 생긴 단계에는 자리표시 run 하나에 `_empty: "<건너뜀 이유>"` 를 둠. **미정은 알려진 공백이라 막지 않고 건너뜀으로 보임**(`pmodel status` 에 이유가 뜸). 두 키는 레시피에 직접 쓰면 `each_model` 이 없는 레시피에서도 거부(`_empty` 로 run 을 조용히 건너뛰는 길을 막음). 목록 키가 config 에 없음·이름이 등록부에 없음(가까운 이름 제안)·모양이 틀림은 로드 오류.

③ **명령별 network** — tool.toml `[commands.<명령>] network = true|false`(없으면 false = 닫힘). 오프라인 env 를 벗는 조건은 **단계가 `compute.network_stages` 에 있고 그 명령이 `network = true` 를 선언했을 때 둘 다**(AND — `runner._env`). 단계만 열려 있고 명령이 선언하지 않았으면 오프라인 유지(예 ckpt: 단계 `fetch_models` 가 network_stages 에 있어도 `import`·`gate` 는 닫힘). 선언 모양이 틀리면(표가 아님·불리언이 아님·`[tool].commands` 에 없는 명령) 로드 오류.

④ **`gates.opening_ok`**(**삭제 예정 — D2-0428 로 봉인 열기가 frozen 게이트 번호를 보지 않음, 대신 `final_aux` 의 「함께 열기」 번호 대조 함수 하나가 같은 자리를 이어받음(§5.7 ②)**) — 옛: 봉인(`gate_once`) 열기에서 사전 등록 번호 조건 **하나**(decide 가 받을 때와 issue 가 열 때 같은 함수): 그 번호가 장부의 `gate_change` 결정이고, 그 단계의 켜진·막는·고정 게이트(비지 않음) 모두의 `frozen_decision` 이 그 번호이며, 그 결정이 게이트마다 고정한 판(`frozen_version`)을 덮음.

⑤ **`gate_change` 결정의 refs** — 게이트 하나 `{gate_id, gate_version}` **또는** 목록 `{gates: {<게이트 id>: <판>}}`(`gates.covers`). 한 사전 등록에 고정 게이트가 둘 이상이면 결정 하나가 목록으로 덮을 수 있고, 한 단계의 고정 게이트에 이미 결정이 있는 것은 새 항목에서 빠짐.

⑥ **등록부 이름에 `.` 가 있음**(`qwen3.5-…` 꼴) — 점 경로 `a.b.c` 는 **표시용 글**일 뿐 다시 쪼개 찾는 열쇠가 아님. 코드는 등록부를 `_dig(config, "base_model.models")[이름]` 으로 표에서 이름으로 찾고, 설정 잎은 `config.leaf_values(...)` 로 **점 경로와 값을 함께** 들고 다님(`pmodel show config` 가 config.local 로 덮은 잎을 그렇게 보임 — 점 경로로 다시 조회하면 KeyError 였음, 감사 S4). 출처(`config` | `config_local`) 판정도 잎 경로 정확 일치(문자열 접두 비교 아님 — 이름 `m` 과 `m.one` 이 같이 있어도 섞이지 않음). 레시피 `params_from_config` 에는 이런 이름을 점 경로로 쓸 수 없음(그 값은 `each_model` 이 넣음).

⑦ **each_model 단계는 흐름이 덮지 못함** — 흐름 파일 `overrides`(§5.19)는 단계의 모든 run 에 같은 입력 참조를 덮는데, 펼친 단계는 모델 이름마다 입력이 다르므로(상류 갈래를 이름으로 읽음) 덮으면 이름 구분이 조용히 사라짐. 그래서 `_model`·`_empty` 가 든 run 이 있는 단계에 값이 있는 override 가 걸리면 `FlowError`(`recipe_invalid`, 「each_model 로 펼친 단계라 입력 참조를 덮을 수 없음」) — 입력은 레시피에서 직접 지정(감사 S5, 시험 `test_override_on_each_model_run_is_refused`).

⑧ **막는 게이트가 있는 단계에서 게이트 없는 산출 역할은 자동 승격 불가** — §5.5 의 자동 승격 「그 산출물에 걸리는 게이트가 모두 PASS」는 걸리는 게이트가 **하나도 없는 역할**에는 공허하게 참이 아님: 단계에 blocking 게이트가 하나라도 있으면 그 단계의 모든 산출 역할이 `gate_passed` 로만 승격하려 하고(`runner._judge`), 판정 기록이 없는 역할은 `promotion_refused`(「판정 기록 없음」)로 거부됨. 그 역할은 사람 승인 항목도 안 뜸(`@approved` 로 찾는 하류가 없으면). 그러므로 막는 게이트가 있는 단계는 **산출 역할마다 그 역할에 걸린 게이트**를 둬야 함(예 ckpt `model_import` 의 `tokenizer` 역할 짝 게이트 `model_import.tokenizer_roundtrip`) — 게이트를 둘 수 없는 역할이면 단계를 나눔.

### 5.23 엔진이 고르는 실행 이미지 (2026-11-23 — 설계 범위 안의 결정, GPU 첫 측정을 막던 결함)

도구 하나가 엔진에 따라 다른 이미지에서 돌아야 할 때(eval: 우도 채점 `hf` = train-hf, 생성 채점 `vllm` = infer-vllm) spine 이 **실행 이미지**를 이렇게 고릅니다. 구현 `spec.ToolDecl.image_for`·`executor.choose_for`.

- **규칙**: 그 run 의 파라미터 `engine`(레시피가 안 주면 `[parameters].engine.default`)이 tool.toml `[engines.<값>].image` 를 갖고 있으면 그 이미지의 인터프리터(pmodel.toml `[images."<이미지>"].python`, 외부 호스트면 `[hosts.<이름>].images`)로 **도구 본체**를 띄웁니다. 엔진 항목이 없거나 `image` 가 없으면 `[tool].image` 그대로(옛 동작).
- **`environment` 가 있는 엔진은 뺍니다** — 그 엔진은 도구 본체가 아니라 **하위 프로세스**가 따로 둔 환경에서 도는 것(pdf2md `mineru` = `environment = "envs/extract-gpu"`)이라 본체는 `[tool].image` 에 남습니다. 이 구별에 새 tool.toml 키를 만들지 않고 이미 있는 `environment` 로 읽습니다.
- **고른 이미지가 `[tool].image` 와 다르면 pmodel.toml 에 반드시 있어야 합니다.** 없으면 spine 인터프리터로 조용히 돌지 않고 attempt 를 만들기 전에 `executor_unavailable`(끝 코드 3)로 멈추며, 메시지·위치에 이미지 이름과 `pmodel.toml [images."<이미지>"] python = …` 를 적습니다. 고른 이미지가 `[tool].image` 와 같으면 옛 동작(등록이 없으면 spine 인터프리터)을 그대로 둡니다 — data-cpu 처럼 spine 환경을 겸하는 이미지를 등록하지 않은 기계가 깨지지 않게.
- **run_key·도구 지문에 새로 들어가는 것이 없습니다.** 이미지 이름은 키 성분이 아니고(`[tool].image` 도 그랬음), 엔진을 가르는 `engine` 값은 이미 파라미터로 run_key 에 들어 있으므로 이미 끝난 산출(우도 채점·감시 묶음 등)은 낡아지지 않습니다. 시험 `test_engine_image_not_in_run_key`.
- **알려진 영향**: `respgen` 의 `engine = fake`(`[engines.fake].image = "pmodel/data-cpu"`, 시험·배선 점검용)는 이제 pmodel.toml 에 `pmodel/data-cpu` 가 있어야 돕니다(없으면 위 오류). 쓰려면 `[images."pmodel/data-cpu"] python = "<spine 의 파이썬>"` 한 줄.
- 시험 `packages/pmodel-core/tests/test_engine_image.py`.

### 5.24 끝점 인증 꼴 — `auth = gcp_service_account` (판 2 — 2026-12-05 VX-auth-fix 회차 · contract-designer · 사람 결정 D2-1243 · 리뷰 081506Z ④ · 감사 VA12 — 계약 문안, 구현 회차 R-vx 진행 중)

정본은 생성 공통 §G5.5(`docs/design/generation-common.md`). spine 몫만 적는다. 판 1 과 달라진 것: 길 고르기 키 `stands_for`·`tools` · gcp url 허용 목록(정규식 아래) · gcp `list_models` 는 false 만 · `PMODEL_ENDPOINT` 에 `endpoint_name` · `env_file` 저장소 안 규칙.

- **`config.py` 끝점 표 파싱**: 닫힌 키에 `auth`(`bearer_env` | `gcp_service_account`, 기본 `bearer_env`) · `credentials_env` · `stands_for` · `tools` · `serves_repo`(비어 있지 않은 문자열) · `list_models`(불리언)를 더함. 필수 키는 `url`·`model`·`max_len` + 꼴별(`bearer_env` = `key_env` · `gcp_service_account` = `credentials_env`·`stands_for`·`tools`). 변수 이름 꼴은 `key_env` 와 같은 정규식. 거부: 두 꼴의 키를 섞음(bearer 에 `credentials_env`·`stands_for`·`tools`, gcp 에 `key_env`) · 모르는 `auth` · `stands_for` 가 표 이름과 같음 · `tools` 가 빈 목록이거나 계약 상수 `GCP_AUTH_TOOLS = ("respgen",)` 밖 이름 · 같은 (`stands_for`, 도구)에 gcp 표 둘 이상 · gcp 에 `list_models = true`(안 적으면 false) · bearer url 에 `{`·`}`.
- **gcp url 허용 목록**(리뷰 081506Z ④ — 작업 트리 `config.py` `_GCP_URL` 과 같은 식, `fullmatch`):
  `https://(?:[a-z0-9-]+-)?aiplatform\.googleapis\.com/v1/projects/\{project_id\}/locations/[a-z0-9-]+/endpoints/openapi(?:/(?!\.\.?(?:/|$))[A-Za-z0-9._~-]+)*/?`
  — 전역·지역 Vertex 호스트와 OpenAI 호환 경로뿐 · 포트·`user@`·질의·조각·`.`/`..` 경로 조각 없음. 어기면 값을 되풀이하지 않고 거부(주소에 계정 식별자가 든 입력일 수 있음). 토큰 주소는 pmodel.toml 에 없음(도구 계약 상수 `TOKEN_URIS` — §G5.5 ③).
- **길 고르기**(`runner._endpoint_env` → `config.endpoint_env(s, 이름, tool=plan.tool, …)`): 등록부 이름 N(파라미터 `model.name`, 그리고 `paired_models` 의 짝)과 도구 T 에 대해 `stands_for = N` 이고 `tools ∋ T` 인 gcp 표가 있으면 그 표, 없으면 지금처럼 `[endpoints."N"]`. gcp 표는 이름으로 직접 잡지 않음. 그래서 같은 등록부 이름 `gpt-oss-120b` 라도 respgen run 은 gcp 표, rephrase·qagen 의 교차 판정 짝·eval 은 기존 bearer 표.
- **`EndpointEntry.public()`**(`PMODEL_ENDPOINT`·`PMODEL_PAIRED_ENDPOINT` 의 JSON): bearer 표는 **지금 바이트 그대로**(적지 않은 새 키는 넣지 않음). gcp 표는 `key_env` 칸 **없이** `endpoint_name`(표 이름)·`url`(자리표 그대로)·`model`·`max_len`·`max_concurrency`·`timeout_s`·`auth`·`credentials_env`·`list_models`(false)(+ 적었으면 `serves_repo`) — `stands_for`·`tools` 는 넣지 않음. 이 꼴을 모르는 사본은 `endpoint_not_declared` 로 시작 전에 멈춤(길 고르기 다음의 둘째 겹 — §G5.5 ②).
- **`endpoint_env`**: gcp 면 `env_file` 에서 `credentials_env` 변수 **하나**만 읽어 넣음(지금 `key_env` 와 같은 길 · `with_secret` 규칙 그대로 — ssh 실행기는 싣지 않음). **자격 증명 파일을 열지 않음**. 값 검사(local 실행기에서, attempt 를 만들기 전): 절대 경로 · pmodel.toml 디렉터리(저장소 루트)·`output_dir`·`work_dir`·`corpus_dir` 밖(심볼릭 링크를 푼 뒤) — 어기면 `ConfigError`(메시지에 경로 값을 쓰지 않고 변수 이름만).
- **`env_file` 위치**(감사 VA12 — 생성 공통 §G5.2 정정): 기본은 pmodel.toml 옆 `.env`(지금 그대로 — git 제외). pmodel.toml 이 `env_file` 을 적었고 그 경로가 저장소 루트 안이면 **파일 이름이 `.env` 일 때만** 허용, 그 밖은 `ConfigError`(경로 값 대신 「저장소 안의 인증 파일은 .env 만」).
- **열쇠**: 새 키 모두 기계 값 — run_key·params·기록 밖(§G5.2 규칙 그대로). 시험 `packages/pmodel-core/tests/test_endpoints.py` 에 §G5.5 ⑥ ⓔ(길 고르기·사본 거부 포함).
- `pmodel.toml.example` 의 끝점 예시에 gcp 꼴 한 벌(주석)을 더함 — 표 이름은 `<등록부 이름>-vertex` 꼴, `stands_for`·`tools = ["respgen"]` 포함(값은 자리표).
- 줄 예산(D2-0046 상한): `config.py` 판 1 어림 +40 에 길 고르기·`env_file` 규칙 약 +20.

### H20 표본 입력 선택 보충

S1은 소비 역할들을 표본 우선으로 함께 해석합니다. 선택된 파생 입력의 manifest.parents가 다른 입력의 현재 별칭 판을 요구하고 선택 표본은 요구하지 않으면, 철회·권리 검사를 통과한 현재 별칭 판으로 맞춥니다. 임의 과거 부모를 탐색하지 않고 이미 맞는 표본 사슬은 유지합니다. 서로 충돌하는 부모 요구는 도구 경계 검사가 거부합니다. 구현은 recipe._consume_inputs, 회귀는 test_sample_parent_coherence.py입니다. 직접 지정 run도 enabled_by가 꺼져 있으면 실행하지 않습니다(R6, H20 A5).
