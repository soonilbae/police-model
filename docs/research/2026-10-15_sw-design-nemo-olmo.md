# NeMo·OLMo 소프트웨어 설계 심층 분석 — pmodel 의 핵심 설계 방향 (2026-10-15)

> 사람 요청: 「소프트웨어 설계를 위해서 nemo/olmo 를 심층 분석해서 핵심 설계 방향을 도출해보자.」
> 10-14 의 [모듈성 분석](2026-10-14_nemo-olmo-modularity.md)이 「무엇을 도구로 나누는가」였다면, 이 문서는 **「그 도구들을 어떻게 짜는가」** — 설정 체계, CLI·실행기, 산출물·계보, 데이터 계약, 평가 결과 형식, 패키징·테스트·CI, 확장·로깅·오류, 오프라인 설치 — 를 다룹니다.
> 방법: 저장소 15개를 얕은 복제(`work/research/2026-10-15_sw_design/repos/`, 851 MB)해 **읽기만** 했습니다(실행·import 없음). 네 갈래(① 설정·레시피, ② CLI·실행, ③ 데이터·산출물 계약, ④ 공학 관행)로 나눠 조사했고, 설계를 좌우하는 주장은 제가 원문에서 다시 확인했습니다. 근거는 `저장소/경로:줄`. [추론] 은 코드에 직접 서술되지 않은 해석.
> 저장소: NVIDIA-NeMo {Nemotron, Run, Megatron-Bridge, Automodel, Curator, RL, Evaluator, Gym} · allenai {OLMo-core, olmes, dolma, open-instruct, olmo-cookbook, decon, datamap-rs}. **15개 전부 Apache-2.0**(각 `LICENSE:1-3`) → 설정·코드 조각 복사 가능(출처 표기).
> **반영 완료(2026-10-15)**: Q2-028~033 모두 채택 → D2-0042~0047. 설계 v2.5(§5.3·§6.1~6.6·§7·§11·§12·§13), 계획 v2.5(P0), 저장소 구성 「공학 관행」, 철학 T-23~25, 시나리오에 반영.

---

## 0. 한 장 요약 — 핵심 설계 방향 12

| # | 방향 | 한 줄 근거 |
|---|---|---|
| SD-01 | **파라미터 정본 = pydantic v2(`extra="forbid"`, 중첩까지), `tool.toml` 은 스키마에서 생성, 제거된 키는 스키마 앞단 게이트가 즉시 거부** | 최근에 새로 쓴 코드(Evaluator v2·NeMo-RL v2·open-instruct MILES)는 전부 이 방향. 느슨한 스키마가 낳은 실제 사고가 RL·Bridge·open-instruct 에 기록됨 |
| SD-02 | **레시피 = 순수 값. 환경변수 치환 금지, 기계별 경로는 `pmodel.toml`, 산출물 참조는 `art://name@alias`(`latest` 금지), 해석 순서 6단계를 문서로 고정, `resolved_config.yaml` 은 write-once + 재실행 명령 헤더** | Nemotron `${art:}` 는 좋은 선례, `:latest` 는 그들도 캐시를 끔. Evaluator 스냅샷이 가장 잘 설계됨 |
| SD-03 | **CLI = typer + rich 얇게. 사용자 명령 7개 평면, 개발용 `pmodel tool <name> key=value` 한 그룹. `next` 는 자체 구현(선례 없음)** | NeMo-Run 식 1,715줄 파서는 spine 상한에 반함. 오타 힌트(difflib)는 Gym·Nemotron 만 있음 |
| SD-04 | **실행기는 「3함수」가 아니라 `submit/status/log_path/cancel + detect` 5개. 도구는 subprocess, 완료 판정은 manifest.json 유무만** | Evaluator 가 분리 실행·재개를 자력 지원하는 최소 집합. Nemotron·Curator 의 1함수는 attached 전용 |
| SD-05 | **run 디렉터리 = 결정적 키(`work/runs/<stage>/<recipe_hash>/`), 같은 명령 재실행 = 재개. `status.json`·`events.jsonl`·attempt 번호. 부분 재개는 append-only JSONL + 첫 줄 meta** | 학습 엔진 4곳이 「같은 출력 디렉터리 = 자동 재개」로 수렴. 데이터 도구는 재실행이 데이터를 망치는 사례가 있음(datamap reshard append) |
| SD-06 | **산출물: Merkle content_id 규칙 확정, `objects/<id>` + `by-key/<derivation_key>` 포인터 + `partial/` receipt. derivation_key 에 `contract_version` 추가** | 어느 저장소도 content_id+derivation_key+승격을 갖추지 않음. 조각은 Nemotron receipt·open-instruct 캐시 키·OLMo-core fingerprint·Automodel `.incomplete` |
| SD-07 | **문서 레코드 = dolma 레코드 + in-band `attributes`(float span) + 범주형 `labels` + `page_spans`. offset 은 코드포인트로 계약 시험. 줄 수·id 불일치는 에러** | dolma 만 속성 형식이 표준. 단 범주형을 담을 수 없고 offset 단위가 구현마다 흔들리며 줄 수 불일치를 경고로만 처리 |
| SD-08 | **`tokenizer_line` 은 OLMo-core `nn/hf/tokenizer.py` 이식(+한글 probe). SFT 템플릿은 `{% generation %}` 필수(Qwen3). `packed_parquet` 은 Megatron-Bridge 스키마 그대로. 믹스는 토큰 예산 비율** | 토크나이저 지문을 기록·검증하는 곳은 OLMo-core 뿐. Automodel 은 Qwen3 think 삭제 템플릿을 명시적으로 거부 |
| SD-09 | **`eval_results` = NeMo Evaluator(nel) `results.jsonl` 상위호환 + olmes logprob + `eval_trace.jsonl`(StepLog). CI 는 bootstrap(시드 고정) + 짝 검정** | nel 이 문항×반복 단위 재개·CI·judge 기록을 갖춘 유일한 형식. logprob 만 없음 |
| SD-10 | **uv workspace 는 data-cpu 6개만, GPU 이미지는 path 의존 독립 프로젝트. lock 7개 커밋 + `uv lock --check` PR 잡. git 의존 `rev=` 필수. 버전 = 정적 + git sha. entry point 비권고(tool.toml 스캔)** | uv workspace 를 쓰는 곳은 RL 하나이고 교훈이 명시돼 있음. 자기 모듈 확장에 entry point 를 쓰는 저장소 없음 |
| SD-11 | **테스트 = unit(CPU, 소켓 차단) / contract / smoke(tiny, ≤15분) / gpu(nightly) + 골든 fixture + 「두 번 돌려 해시 동일」 재현성 시험** | tiny 정의는 Nemotron 이 가장 명확(「배선 검증, 품질 주장 금지」). 재현성 시험은 어디에도 없음 |
| SD-12 | **spine 이 모든 도구 실행에 오프라인 env 를 항상 주입, 네트워크 단계만 레시피로 해제. 번들 설치는 상태파일 재개. spine 절대 상한 6,000줄·의존 ≤10** | 런타임에 오프라인을 강제하는 곳은 Nemotron 에어갭 Dockerfile 하나. spine 성격 패키지 실측: dolma core 3.8k, Nemotron runspec 10.3k, NeMo-Run 26k |

**가장 중요한 교훈 하나**: Nemotron 의 현재 main 은 Claude Code 플러그인이 `step.toml` 의 `[[strategies]] skill=`(18개 파일, 40줄)을 읽어 파이프라인을 짜는 **에이전트 전제 설계**입니다(`Nemotron/README.md:41-52`). 우리 철학(D2-0021, 에이전트 없음)과 정반대이므로 step.toml 의 `consumes/produces/parameters/errors` 와 `types.toml` 의 `is_a/convert_to` 만 가져오고, `strategies/skill` 은 가져오지 않습니다. 또 `types.toml` 은 Nemotron 런타임이 읽지 않고(테스트·문서 전용, `src/` 안 참조 0건) `[[parameters]]` 는 코드와 일치가 검증되지 않는 문서입니다 — 우리는 둘 다 **코드에서 생성하고 CI 로 일치를 검사**해야 합니다.

---

## 1. 생태계가 수렴한 것 · 갈린 것 · 어디에도 없는 것

| 구분 | 항목 | 근거 |
|---|---|---|
| **수렴** | 환경 분할(단일 환경 실패 → 이미지·액터·단계별 venv) | RL 액터별 venv(`docs/design-docs/uv.md`), Nemotron 런타임 venv 4개 + 단계 pyproject 9개, Curator extras 30개, Evaluator `conflicts` |
| 수렴 | 학습 재개 = 「같은 출력 디렉터리에 최신 체크포인트가 있으면 자동」 + tmp→rename + 완료 마커 | RL `tmp_step_N`(`utils/checkpoint.py:343-388`), Automodel `.incomplete`+`LATEST`(`checkpoint/lifecycle.py:299-387`), OLMo-core `.metadata.json` 마지막 기록(`train/checkpoint.py:437-551`), open-instruct `COMPLETED`(`utils.py:790-860`), Bridge 트래커 |
| 수렴 | 대화 형식 `messages(+tools)`; assistant 마스크는 `{% generation %}` 템플릿 | Bridge `conversation_processing.py:838-887`, Automodel `formatting_utils.py:222-232`, open-instruct, RL |
| 수렴 | 표준 `logging` + rich 콘솔, 트래커(wandb 등)는 지연 import 선택 | structlog 0개, loguru 는 Curator·Nemotron 만 |
| 수렴 | lock 커밋 + Dockerfile `--locked` + 문서 `--frozen`; git 의존 sha 고정 | Automodel `pyproject.toml:386-394`(좋은 예), Nemotron `nemo-run @ …@main`(나쁜 예, `:26`) |
| 수렴 | 테스트 L0/L1/L2 + 마커 + CPU 잡 15~40분 상한 | OLMo-core `main.yml:28-31`(15분), MB `CONTRIBUTING.md:363-375` |
| **갈림** | 설정 정본: 파이썬 객체(NeMo-Run fiddle, Bridge dataclass 함수, OLMo-core script-as-config) vs YAML+느슨한 스키마(Nemotron, RL v1, Gym, Curator, Automodel) vs **pydantic+YAML(Evaluator v2, cookbook, RL v2, MILES)** | Bridge 는 NeMo 2 의 `run.Partial` 에서 이주(`docs/nemo2-migration-guide.md:277`), NeMo-Run 도 「YAML/Hydra 추가 예정」(`docs/guides/configuration.md:7`) |
| 갈림 | 오버라이드 문법: `a.b=1`(NVIDIA) / `--a.b val`(Automodel) / `--a.b=val`(AI2) | 새 키는 `+` 로 명시해야 오타 방지와 양립 |
| 갈림 | CLI: typer(Nemotron, Run) / click(Evaluator, cookbook) / 자체 argparse(Gym, Automodel, dolma) / clap(Rust) | NeMo-Run 은 typer 위 1,715줄 자체 파서(`cli/cli_parser.py`) |
| 갈림 | 속성 저장: 사이드카 span(dolma) / in-band 열(Curator) / 디렉터리 분리(datamap-rs) / 외부 리포트(decon) | 제외 사유를 보존하는 모델은 dolma 뿐 |
| 갈림 | 플러그인: 파일 스캔(Nemotron step.toml, Gym config.yaml) / 데코레이터 등록(dolma, Curator) / 문자열→import(OLMo-core, Evaluator) | entry point 를 자기 모듈 확장에 쓰는 곳 없음 |
| **없음** | 「다음 할 일」(`next`) 기능 | 가장 가까운 것은 Evaluator 의 제출 후 안내 문구 |
| 없음 | Merkle content_id + derivation_key(파라미터+코드+부모) + 승격 사건 + 권리 전파 + STALE 를 한 체계로 | 조각만 존재(§3 SD-06) |
| 없음 | 「같은 입력 → 같은 해시」 재현성 테스트, 네트워크 차단 테스트(pytest-socket 류) | 15개 전부 |
| 없음 | 런타임에 HF 오프라인 변수를 강제하는 코드 | Nemotron 에어갭 Dockerfile 1곳(`deploy/nemotron-customizer/airgap/Dockerfile.execution:14-17`) |
| 없음 | 사람 승인·산출물 승격 개념 | NeMo-Run·cookbook 의 실행 전 confirm 뿐 |
| 없음 | chat vector 병합, 토크나이저 지문 검증(OLMo-core 제외) | — |

---

## 2. 생태계가 겪은 실제 사고 (우리 규칙의 근거)

| 사고 | 어디서 | 우리 규칙 |
|---|---|---|
| 제거된 config 키가 조용히 무시되다 첫 체크포인트 저장 때 발화; 검사가 6 알고리즘에 9벌 복제 | NeMo-RL `.claude/skills/removing-outdated-config/SKILL.md`, `utils/outdated_config_checks.py:142` | SD-01 거부 게이트를 스키마 **앞단**에 하나 |
| 해시에 넣었지만 적용되지 않은 `--max_train_samples` → 다른 캐시처럼 보이며 전체 데이터로 학습 | open-instruct `CHANGELOG.md:27` | 「params_hash 의 모든 필드는 코드가 읽는다」 정적 시험 |
| 재현 명령 출력이 해시 입력을 빠뜨림 | open-instruct `CHANGELOG.md:56` | resolved_config 헤더의 re-run 명령은 **파일 자체**를 가리킴 |
| YAML 병합의 모르는 키를 warning 후 skip; 직접 대입이 phantom field | Megatron-Bridge `omegaconf_utils.py:469-474`, `AGENTS.md:72` | pydantic forbid, frozen |
| 캐시 키에 함수 이름만 → 소스 변경을 못 잡아 수동 `DATASET_CACHE_VERSION` | open-instruct `dataset_transformation.py:43,1112` | derivation_key 의 소스 digest + 수동 `contract_version` 둘 다 |
| `:latest` 별칭이 비결정적이라 캐시를 끄고 실험 id 로 분리 | Nemotron `resolvers.py:383-385`, `pipeline.py:341-342` | `art://` 에 `latest` 금지 |
| 레시피가 `${oc.env:PWD}`·cwd 에 종속 | Nemotron `data_prep/default.yaml:15`, Bridge `recipes/common.py:52-55` | 레시피에 env 치환 금지 |
| 재실행이 데이터를 망침: reshard append, `--resume` 없이 덮어쓰기 | datamap-rs `reshard.rs:83,134-135`, Evaluator `orchestrator.py:1148-1150` | run 디렉터리 결정적 키 + 불변 산출물 |
| 속성 사이드카 줄 수 부족을 경고로만 | dolma `src/shard.rs:338-348` | verify 가 에러로 거부 |
| offset 단위 혼용(코드포인트/바이트/토큰) | dolma deduper, datamap-rs, decon | 계약 시험(한글 3바이트 문서 왕복) |
| EOS 미종결 문서가 다음 문서와 병합(97.98% 토큰 관측) | OLMo-core `data/utils.py:193-206` | mix 검사 「모든 문서 EOS 종결」 |
| uv workspace 멤버 간 extras 이름 충돌; 단일 lock 이 numpy 판 강제 | NeMo-RL `pyproject.toml:326-330,375-380` | workspace 는 data-cpu 6개만 |
| pip 는 `override-dependencies` 를 무시 | Evaluator `pyproject.toml:124-128` | wheelhouse 는 `uv export --frozen` 으로 생성 |
| 문서·코드 드리프트(NeMo-Run 「Did you mean」은 문서에만, Automodel 스킬의 `slurm:` 블록) | `Run/docs/guides/cli.md:105-118`, Automodel SKILL vs `docs/launcher/overview.mdx:39` | 도움말·기본값을 스키마에서 생성 |
| 두 `config_hash` 함수의 키 집합이 달라 온도 변경이 재개 무효화를 안 함 | Evaluator `artifacts.py:29-45` vs `step_log.py:48-62` | 해시 입력은 resolved_config 전체, 함수 하나 |
| 버전·라이선스 메타 불일치 | Nemotron `pyproject.toml:6`(MIT) vs `LICENSE`(Apache); dolma pyproject 1.2.1 vs Cargo 1.1.1 | 구조 테스트가 LICENSE·버전 동일성 검사 |
| 공급망: YAML 의 `_target_` 가 임의 import 경로를 실행 → allowlist 패치 필요 | Bridge `instantiate_utils.py:42-118`, Automodel `loader.py:393-400` | 코드 참조는 도구 내부 enum 이름만 |

---

## 3. 핵심 설계 방향 (상세)

### SD-01 설정 체계
- **정본**: 도구마다 pydantic v2 모델(`extra="forbid"`, `frozen=True`, 중첩 모델도 전부 forbid). `tool.toml [parameters]` 는 `model_json_schema()` 에서 생성, CI 가 round-trip 일치 검사(Gym `eval_plan.py:133-134` + `tests/unit_tests/test_eval_plan.py:117` 선례).
- **제거·개명 키**: `pmodel_core/outdated.py` 하나에 모아 스키마 검증 **전**에 거부, 메시지에 이주 방법. 테스트 두 개: shipped 레시피 전부 통과, 모든 도구 entrypoint 가 먼저 호출(RL `test_no_shipped_config_is_outdated` 상당).
- **기본값**: pydantic 필드 하나가 정본. decon 처럼 세 곳에 복제하지 않음(`detection_config.rs:126-292`).
- **코드 참조**: `_target_` 금지. 레시피에는 `engine = "hf"`, `model = "qwen3-8b-base"` 같은 **등록된 이름**만, 도구가 enum→구현. 공급망 위험(경찰관이 내려받아 실행)과 Bridge 의 allowlist 패치(Hydra #2140)가 근거.
- **validator 는 순수 함수**: I/O 부작용 금지(open-instruct `grpo_utils.py:312-317`, Curator `resources.py:23-34` 반면교사).

### SD-02 레시피·해석·스냅샷
- **해석 순서(문서로 고정)**: ① `default.yaml` → ② `extends` 한 단계 deep-merge(dict 재귀, list·스칼라 치환) → ③ CLI dotlist(개발용만) → ④ `${art:<ref>,<field>}` 해석 → ⑤ pydantic 검증 → ⑥ `resolved_config.yaml` 저장. Evaluator 만 순서를 문서화했고(`docs/tutorials/config-composition.mdx:151-160`) 그 순서에서 self-ref 함정이 나왔으므로 해석기는 하나(`art`)만.
- `null`=삭제 의미론 채택 안 함(Evaluator `compose.py:120-127` 의 리스트 안/밖 불일치). 삭제는 `~key`. `_override_` 섹션 치환 불필요(리스트는 치환).
- **환경변수 치환 금지**. 기계별 경로·엔진 프로파일은 `pmodel.toml`(git 밖, Nemotron `env.toml [profile] extends` 모델, `nemo_runspec/env.py:152-156`). 비밀은 설정에 **변수 이름만**(`api_key_env = "GEMINI_API_KEY"`), 표시·manifest·events 에서 `KEY/TOKEN/SECRET/PASSWORD` 가림(Nemotron `display.py:51-69`).
- **산출물 참조**: `art://<name>@<alias>`, alias 는 `v<N>` 또는 승격 별칭(`approved`, `gate_passed`)만, `latest` 금지. `${art:<ref>,<field>}` 로 manifest 필드를 끌어와 간선 제약(§6.4 `seq_len`)을 레시피에서 묶음(Nemotron `stage1_sft/config/default.yaml:20-35` 용법). alias 해석 시점은 「단계 시작」, 결과 content_id 를 resolved_config 에 고정.
- **resolved_config.yaml** = Evaluator 스냅샷(`snapshot.py:70-81,110-112`) + Nemotron job.yaml 의 합: 헤더 주석에 `# re-run: pmodel run <stage> --recipe <this file>`, pmodel-core·도구 버전, argv, dotlist, 레시피 파일 경로+sha256; 본문은 해석 완료 `model_dump(mode="json")`(art 참조는 `{ref, resolved content_id, path}` 셋 다); write-once, resume 시 보존; `params_hash` 는 정규화본(sort_keys, None 제거, 경로·host·time 제외)에서.
- **갈래·sweep**: `variants:` 리스트(이름 + params 패치) × `seeds:` 축. 그리드 sweep 문법은 만들지 않음(어느 저장소도 1급으로 갖지 않음; cookbook `instances` 가 항상 1개인 채 남은 과설계 흔적 `utils/config.py:64-73`). `pmodel next` 가 실행 전 개수·GPU 시간을 보여 주고 확인.
- **레시피 CI**: shipped 레시피 전부 pydantic 통과(RL `tests/unit/test_config_validation.py:104-178`), tool.toml↔스키마 일치, consumes/produces 타입이 types.toml 에 존재·id 유일(Nemotron `tests/steps/test_manifests.py:73-145`), outdated 게이트, tiny smoke.

### SD-03 CLI
- **typer + rich 얇게**: `no_args_is_help`, 그룹별 import 격리(Nemotron `cli/bin/nemotron.py:38-44,91-135`), difflib 「did you mean」(`steps/_resolve.py:25-47`, Gym `cli/main.py:36-50`). NeMo-Run 식 Python 파서(`cli/cli_parser.py` 1,715줄)는 spine 상한에 반함.
- **명령**: `pmodel {next, run, status, decide, show, label, check, setup}` 평면. 개발용 `pmodel tool <name> -c <cfg> key=value…` 한 그룹. 운영 명령 `pmodel run <stage>` 는 레시피 파일만 받음(값 override 는 `--set` 가 아니라 레시피 편집 → 결정 기록). 모든 명령에 `--json`(Nemotron `steps list/show --json`).
- **dotlist**: Hydra 식 `a.b=1`·`~a.b`·`+a.b`(사실상 금지). OmegaConf 의존 없이 `_set_nested`(OLMo-core `config.py:330-362`, 약 30줄) + `yaml.safe_load` 로 값 파싱. Evaluator 자동 캐스팅(`3.10`→`3.1`)·open-instruct `"true"` 문자열 bool 함정 회피.
- **`pmodel next`**(선례 없음, 자체 구현): ① 레시피 단계 순서·consumes 타입 읽기 → ② 색인에서 `@approved` 입력이 모두 해석되고 `status.json` 이 done 이 아닌 첫 단계 → ③ 실행 전 rich tree(입력 산출물·값·실행기·예상 산출물·GPU 시간)와 `typer.confirm`(`--yes`/비TTY 면 skip, NeMo-Run `cli/api.py:1197-1224`) → ④ 실행 후 다음 명령 문구(Evaluator `local_executor.py:133-135` 식). `pmodel status` 의 「막힘 이유」는 types.toml 그래프 질의(Nemotron `steps/index.py:86-96`).

### SD-04 실행기·단계 실행
- **실행기 인터페이스 5개**: `submit(job) -> handle`, `status(handle) -> {state, rc}`, `log_path(handle)`, `cancel(handle)`, 정적 `detect(run_dir)`. Evaluator `executors/__init__.py:36-73` 가 원형. handle 은 run 디렉터리 안 파일(local `pid` + `os.kill(pid,0)`, ssh `remote_dir+pid`; slurm 추가 시 `slurm_job.json` + `squeue→sacct`). NeMo-Run 채택 불가: 의존 12개(`Run/pyproject.toml:21-33`)로 spine 상한 초과, local 상태가 UNKNOWN(`run/experiment.py:900-904`).
- **도구 실행 = subprocess**: `python -m pmodel_<tool> … --out <dir>`; spine 은 `<dir>/manifest.json` 유무·유효성으로만 완료 판정(Nemotron `execute_local` 도 `subprocess.run` 1줄, `nemo_runspec/execution.py:1857-1880`). stdout 파이프로 JSON 을 넘기는 방식(Nemotron `pipeline.py:180-247`)은 ssh·재개에 취약해 채택 안 함. 패키징 없음(같은 기계·ssh 는 경로로 충분).
- **오프라인 env 항상 주입**: `HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1 TRANSFORMERS_OFFLINE=1 UV_OFFLINE=1 WANDB_MODE=offline`. 네트워크 단계(`collect`, 모델 내려받기)만 레시피 플래그로 해제. 모델 조달은 별도 단계(dolma 처럼 태거 생성 시점에 다운로드하는 코드 금지, `core/paths.py:431-460`).

### SD-05 재개·idempotency·상태 파일
1. **run 디렉터리 = 결정적 키** `work/runs/<stage>/<recipe_hash>/`. 로그만 `attempt_NNN/`(NeMo-RL `exp_NNN`, `utils/logger.py:1953-1986`). Nemotron timestamp job dir·NeMo-Run `title_<time_ns>` 는 「재실행 = 새 실행」이라 반대.
2. **완료 판정** = 최종 경로의 manifest.json + `recipe_hash` 일치. 쓰기는 `.tmp-<uuid>` → `os.replace`. `.tmp` 존재를 skip 기준으로 삼지 않음(dolma `src/deduper.rs:156-162` 반면교사).
3. **실패** = `status.json{state, error_type, traceback, attempt}` + 종료코드 ≠0(decon·datamap 처럼 0 으로 삼키지 않음). 재실행 시 failed 는 자동 재시도, `started` 는 pid 생존 검사 후 timeout(Nemotron receipt 의 30분 claim, `receipt.py:57-77`).
4. **부분 재개는 도구 책임, 형식 통일**: append-only JSONL + 첫 줄 `{_type:"meta", derivation_key}` + 매 줄 fsync 옵션(Evaluator `step_log.py:111-293`), 성공/실패 사이드카 + set-difference(Gym `rollout_collection.py:175-235`). cpt/sft/rl 은 엔진 자동 재개(OLMo-core `fit()` 캐스케이드, Automodel `LATEST`)를 run 디렉터리 안 `save_dir` 로.
5. 파일: `work/runs/<stage>/<hash>/{status.json, config.resolved.yaml, attempt_NNN/{stdout.log, events.jsonl}}`. events.jsonl 한 줄 = `{ts, run_id, tool, step, level, event, fields}`; `pmodel status`·보고서는 이것만 읽음. 진행률은 의존성 없는 TTY 인식 표시기(Evaluator `observability/progress.py:55-139`: TTY 면 바, 아니면 60초마다 한 줄).

### SD-06 산출물·계보·캐시
- **content_id**: 산출물 디렉터리의 모든 파일 중 `manifest.json`·`measures.json`·`logs/`·`*.tmp` 제외, `resolved_config.yaml` **포함**(같은 바이트라도 다른 설정이면 다른 정체성 — 감사 우선 [추론]; 대안은 제외하고 derivation_key 로만 구분). 리프 = 상대경로(NFC, `/`, 정렬)별 스트리밍 sha256, 루트 = `sha256("\n".join(f"{path}\0{size}\0{sha256}"))`. 파일별 해시를 `manifest.files[]` 에 보존해 부분 검증·재개에 사용(Nemotron receipt `files{}` 패턴). 메타(mtime/uid)는 넣지 않음(OLMo-core fingerprint 의 basename+size 는 내용 변경을 못 잡음, `numpy_dataset.py:304-305`).
- **derivation_key** = 설계 §6.3 + `contract_version`(의도적 무효화 손잡이, open-instruct `DATASET_CACHE_VERSION` 교훈) + `tokenizer_line`·`chat_line` 해시값 + parents `(role, content_id)` 정렬 + params 정규화 JSON + seed. 제외: 실행기·호스트·시간·`num_workers`(deterministic 도구만). 외부 원천의 판은 `raw_files` 의 고정 해시로 흡수.
- **디렉터리**: `work/artifacts/{objects/<content_id>/, by-key/<derivation_key>(텍스트 포인터, symlink 회피), partial/<derivation_key>/receipts/, .tmp-<uuid>/}`. by-key 적중은 가리키는 objects 의 manifest 가 존재하고 derivation_key 가 일치할 때만. 중복 실행은 `mkdir(exist_ok=False)` 로 감지, 같은 content_id 면 기존 것 반환(불변이므로 안전).
- **쓰기 규약(S4 보강)**: 파일마다 `fdatasync` 후 디렉터리 rename(OLMo-core `train/checkpoint.py:288-332`), NFS 가시성 대기(`:470-523`). Nemotron 의 「빈 vN 노출 창」(`manifest_tracker.py:214-216,282`)이 없음을 P0 시험.
- **수입하지 않을 것**: Nemotron manifest(해시 없음, W&B 검증 off `artifacts.py:184-193`), NeMo-Run 실험 디렉터리(비원자), cookbook `/tmp` 캐시, Curator Writer uuid fallback·덮어쓰기.

### SD-07 문서 데이터 계약
- `clean_text_jsonl` = `{id, text, source, created?, added?, version?, metadata{}, attributes{<name>: [[s,e,score]]}, labels{quality_bucket, relevance_tier, exclude_reason?, page_basis}, page_spans[{page, label?, start, end, page_role}]}`. `attributes` 는 dolma `InputSpecWithMetadataAndAttributes` 와 바이트 호환(`data_types.py:32-33`), 값은 `[int,int,float]`, 이름은 `pmodel__<tool>__<attr>`(`:198-222`). 범주형은 float span 에 못 담으므로 `labels` 로 분리(§6.1 의 `attributes{quality_bucket…}` 표기를 둘로 나눔).
- 중간 산출(태거 결과)은 사이드카 `attributes/<name>/`, 최종 `clean_text_jsonl` 에서만 in-band 병합(dolma mixer 방향, `src/shard.rs:322-365`).
- **offset = 코드포인트**, `types.toml` 에 `offset_unit = "codepoint"`, P0 계약 시험에 한글 문서 span 왕복. dolma deduper(바이트 혼용 `deduper.rs:296-333`)·datamap-rs·decon(토큰) 수입 시 변환기 필수. `page_spans` 도 같은 단위; prep 의 offset map 은 영속화하지 않고 쪽 단위만 남김(§6.7 과 일치 [추론]).
- **verify 가 에러로 거부**: 문서 수 = 속성 수, 줄별 id 동일, 모든 span `0 ≤ s ≤ e ≤ len(text)`.
- **형식**: 텍스트는 `jsonl.zst`(gzip 은 헤더 mtime 으로 바이트 비결정 — open-instruct 가 `mtime=0` 수동 처리 `numpy_dataset_conversion.py:109-125`), 샤드 `documents/shard_{idx:06d}.jsonl.zst`(Nemotron `config.py:308-312`), 사이드카 `attributes/<name>/shard_{idx:06d}.jsonl.zst`(dolma `/documents/`↔`/attributes/` 리터럴 치환 `shard.rs:50-55`). 샤드 배정·문서 순서 결정적(decon 이 파일명+줄번호로 식별하므로 오염 차단의 전제).

### SD-08 학습 데이터·체크포인트 계약
- **`tokenizer_line`** = `sha256(정규화 tokenizer.json semantics ∥ special_token_ids ∥ probe encodings)` — OLMo-core `nn/hf/tokenizer.py`(`PROBES`, `_semantics`, `tokenizer-export-audit.json`)를 이식하고 probe 에 **한글·한자·전각 구두점·이모지** 추가. 유일한 실제 구현 선례.
- **`chat_line`** = `sha256(template ∥ canonical kwargs ∥ render 규칙 버전)`; `plain_render` 는 `render_mode=plain` 으로 별개 라인. **Qwen3 SFT 는 `{% generation %}` 블록이 있는 템플릿만 허용**(Automodel `formatting_utils.py:222-232` 거부 사유, Bridge `conversation_processing.py:838-847` 우선순위). RL 의 증분 렌더 차분(`data/llm_message_utils.py`)은 대안.
- **`packed_parquet`** = Megatron-Bridge 스키마 그대로: `input_ids list<int32>`, `loss_mask list<int8>`, `seq_start_id list<int32>` + 메타 JSON(`packing/parquet.py:66-88`). parquet 바이트는 라이브러리 판에 따라 달라지므로 pyarrow 판·row_group 을 resolved_config 에 기록하고 결정론 등급은 measures 비교.
- **`binidx`** = `MMIDIDX` 헤더 + `blend.json{train/valid/test: [[weight, prefix]]}`(Bridge `data/loaders.py:32-90`); 검증기는 Automodel 벤더링 `_IndexReader`(`indexed_dataset.py:338-437`) 읽기 전용 이식. mix 검사 「모든 문서 EOS 종결」(OLMo-core 병합 함정).
- **믹스** = 토큰 예산 비율(OLMo-core `SourceMixtureConfig{target_ratio, max_repetition_ratio, max_source_fraction}`, `source_mixture.py:30-62`), 파일별 토큰 할당표를 resolved_config 에. `ratio:` 와 `count:` 키 분리(open-instruct `"1"`/`"1.0"` 모호성 `:2718-2726`).
- **`checkpoint_hf`** = HF `config.json`(`use_diff=False` 전체 직렬화, Automodel `addons.py:63-116`) + safetensors + index + generation_config + 토크나이저 일체 + `chat_template.jinja` + `tokenizer-audit.json` + `model_family`(architectures[0]+model_type 둘 다). `ckpt verify` = 가중치 round-trip `allclose(1e-6)`(Bridge `conversion/utils.py:81-110`) + 고정 한국어 프롬프트 N개 로짓 비교(argmax 일치율·cosine ≥ 0.99, `compare.py:1140-1186`) → measures. async save 가 끝나기 전 변환 금지(Nemotron `incomplete_or_async_checkpoint`).

### SD-09 평가 결과 형식
- `results.jsonl` 한 줄 = nel 필수 `problem_idx, reward, repeat` + 우리 `item_id, native_id, prompt(항상), prompt_hash, chat_line, gen_config{temperature, top_p, max_tokens, seed}, condition{closed|fewshot|rag, index_content_id?}, model_output[{continuation, sum_logits, num_tokens, is_greedy}](olmes `eleuther_huggingface.py:717-725`), scoring_details.judge{judge_model(content_id), judge_tokens, latency, swap_score?}(nel `judge.py:139-141`), expected_answer, extracted_answer, metadata.category`. nel `compare/gate/report` 가 그대로 읽음(`docs/result-format.mdx:14-28`).
- 번들 = nel `EvalBundle`(`schemas.py:25-75`)에 `derivation_key, eval_suite_content_id, harness_version, seeds[]` 추가. 해시 입력은 resolved_config 전체(nel 의 두 config_hash 불일치 함정 회피).
- **집계·CI**: 채점 규칙을 eval_suite 가 지정(nel 「한 샘플이 분수면 전체가 mean_reward」 함정 `headline.py:42`), `bootstrap_ci(n=10000, seed 기록)`(`confidence.py:40-60`), 게이트 비교는 `paired_tests.py` McNemar/permutation, CI 가 임계에 걸치면 INDETERMINATE(§7 3값).
- `eval_trace.jsonl` = nel StepLog: 첫 줄 meta, fsync, 손상 줄 skip, `(problem_idx, repeat)` last-write-wins, 큰 trajectory 는 gzip 사이드카. gate_once 의 trace 는 산출물 안에 두되 manifest `access` 로 노출 제한(D2-0030 과 일관).
- **오염 리포트** = decon `reporting.rs:22-142` 필드 수입 + `doc_id` 조인(SD-07 의 결정적 샤드 순서). n-gram 은 tiktoken 대신 UAX#29/음절(decon 의 tiktoken 은 한국어를 조각냄 `tokenizer.rs:10-59`), NFKC·한국어 구두점 정규화는 우리 쪽 선처리. 임계값은 한국어 정답쌍으로 재측정(Q2-006·013).

### SD-10 패키징·버전·확장
- **uv workspace** = 루트 `pyproject.toml`(패키지 아님) + `members = ["packages/*", tools/{ingest,hwp2md,prep,derive,pbench,mix}]`(data-cpu). GPU 도구 7개는 `containers/<image>/pyproject.toml` 독립 프로젝트 + `[tool.uv.sources] pmodel-cpt = {path=…, editable=true}`. `required-version`, `environments = ["python_version=='3.12' and sys_platform=='linux'"]`. 근거: RL 이 Gym 을 멤버 대신 path 의존으로 둔 이유(`pyproject.toml:326-330`), 단일 lock 의 판 강제(`:375-380`).
- **lock**: 7개 커밋, PR 잡 `uv lock --check`(RL `lockfile-check.yml`), Dockerfile `--locked`, 문서 `--frozen`, pre-commit `uv-lock`. 판 고정은 `>=하한,<다음 major`(깨지는 것만 상한), `==` 금지, git 의존 `rev=` 필수, `override-dependencies` 는 사유 주석 필수(Run `:120-137` 양식). wheelhouse 는 `uv export --frozen`(pip 가 override 무시).
- **버전** = `package_info.py` MAJOR/MINOR/PATCH + `+<sha>`(Automodel `:16-43`); sha 는 `PMODEL_GIT_SHA` env → `.git_sha` 파일(번들 생성기 기록) → `git rev-parse` 순(설치본에 git 이 없을 수 있음). 13개 도구 버전 동일(구조 테스트). 운영 모드는 dirty tree 거부(OLMo-core `launch/beaker.py:592-595`), 개발 모드는 `-dirty` 기록(Gym `eval_plan.py:19-30`).
- **확장** = entry point 비권고. `tool.toml` 파일 스캔(Nemotron `steps/index.py:86-166`) + `entry = "pmodel_ingest.cli:main"` 문자열 importlib(OLMo-core `resolve_cls`). 엔진은 도구 안 dict 레지스트리 + 지연 import. ABC abstract ≤ 3. 레지스트리 스캔으로 `docs/reference/tools.md` 자동 생성. 이유: entry point 는 설치 메타가 있어야 보이므로 「이미지 A 에 설치 안 된 도구」를 `pmodel next` 가 못 봄.
- **라이선스** = `license = "Apache-2.0"`(SPDX) + 구조 테스트가 LICENSE 와 대조; `THIRD_PARTY_NOTICES.md`(OLMo-core 양식); nightly `pip-licenses` 로 이미지별 의존 라이선스 표, AGPL/GPL 발견 시 실패(D2-0024 PyMuPDF 교훈).

### SD-11 테스트·CI·품질
- **계층**: ① `tools/<모듈>/tests/unit`(CPU, 소켓 차단 — `pytest-socket`, 선례 없음 [추론]) ② `packages/pmodel-testing` 계약 테스트(tool.toml 스키마·types·manifest·offset 단위·권리 전파·철회 차단) ③ `tests/e2e` = `pmodel run smoke`(tiny 사슬, 합성 fixture, stub 엔진, 오프라인 env) ④ `gpu` 마커 nightly ⑤ 골든 fixture(Evaluator `tests/generate_fixtures.py`: 5표본 커밋·오프라인 실행; dolma `tests/data/expected/`) ⑥ **재현성**: smoke 두 번 → 산출물 해시·manifest(시간 제외) 동일. tiny 규칙은 Nemotron(「배선 검증, 품질 주장 금지」 `steps/README.md:33`) + `tool.toml [smoke] max_seconds`(합 ≤10분).
- **PR 잡**: lint(ruff+format, taplo) · typecheck(mypy: core strict, 도구 `check_untyped_defs`) · structure(13개 모양·ASCII 파일명·license·버전·override 주석) · unit(변경 패키지만, Gym `classify-changes`) · contract · smoke(≤15분) · lock-check · secrets · large-files(≥1 MB) · license-header. nightly: gpu-smoke(self-hosted A100×2) · install-test(이미지별 `uv sync --locked`) · offline-bundle(DNS 차단 호스트 설치 → smoke, D2-0034).
- **설정**: ruff `line-length 100, select E,F,W,I,N,UP,B,SIM,PLC0415,S301,S403,T20`(T20: print 금지 — 출력은 console 함수), mypy core `disallow_untyped_defs`(Nemotron), pre-commit ruff·taplo·uv-lock·large-files·private-key·case-conflict·ascii-filenames·license-header. Curator 식 `ALL` 은 과함.
- **예외** = `PmodelError` ← `UserError`(세 줄 메시지, 종료 2) / `ConfigError` / `EnvironmentError` / `ArtifactError` / `RetryableError`(collect 네트워크만, 표준 라이브러리 백오프). OLMo-core `exceptions.py:1-47` 계층 + dolma `Retryable`(`core/errors.py:13`) + Evaluator `GracefulError/InfraError` 구분. 모든 도구 `tool.toml [determinism] seeded`, spine `seed_all` 호출(OLMo-core `utils.py:209-219`).
- **로깅** = 표준 logging + RichHandler(TTY)/평문, `prepare_cli_environment()` 하나(OLMo-core `utils.py:608-620`), events.jsonl, 트래커 지연 import 기본 off. structlog/loguru 도입 안 함(의존 상한).

### SD-12 오프라인·번들·spine 상한
- `pmodel setup --offline bundle/` = `bundle/{manifest.yaml(sha256), wheelhouse/, models/, rhwp-src+vendored crates/}` + `uv pip install --no-index --find-links`. **`setup-state.yaml` 로 재개**, 번들 해시가 바뀌면 상태파일 삭제 요구(Nemotron 에어갭 러너 `airgap/runner.py:139-272,336-408`). `pmodel check` 는 레시피의 모델 id 가 캐시에 있는지·해시가 번들 manifest 와 맞는지 확인(Nemotron 체크리스트 `docs/steps/airgap.md:107-144` 자동화). sudo 는 어디서도 요구하지 않음(dolma `setup.sh` 반면교사).
- **spine 상한 재설정**: 현 문턱(D2-0041 「도구 평균 이하」)은 도구가 엔진 래퍼라 1~2k 줄이면 spine 을 1.5k 로 몰아 비현실적. 실측: Nemotron runspec 10.3k vs step 중앙값 72줄, Curator spine 10.3k vs 스테이지 평균 7.9k, dolma core 3.8k vs taggers 2.9k, NeMo-Run 26k. 권고: **절대 상한 6,000줄**(`src/pmodel_core/**/*.py`, 테스트·spec 제외) + 「도구 중앙값의 2배 이하」 + 런타임 의존 ≤10(typer, rich, pydantic, pyyaml 정도; Run 12·OLMo-core 13 이 참고 상한). spine 책임 목록(타입·manifest·승격·gate_once·장부·실행기·CLI)을 먼저 고정하고 그 밖은 금지.

---

## 4. 설계 문서에 반영할 변경(제안)

| 설계 문서 위치 | 현재 | 변경 |
|---|---|---|
| §6.1 types.toml | `attributes{quality_bucket, relevance_tier, exclude_reason}` | `attributes`(float span) / `labels`(범주형) 분리, `offset_unit = "codepoint"`, 샤드·사이드카 명명 |
| §6.2 tool.toml | pydantic 스키마에서 생성 | `[source] include`, `[determinism] seeded`, `[smoke] max_seconds`, engine 레지스트리 이름, `[[parameters]]` 를 코드에서 생성·CI 일치 |
| §6.3 manifest | derivation_key 입력 | `contract_version` 추가, `files[]{path,size,sha256}`, content_id 계산 규칙, `resumed_from` |
| §6.4 | tokenizer_line·chat_line | OLMo-core 이식 + 한글 probe, `{% generation %}` 필수, `render_mode` |
| §6.5 eval_results | 필수 필드 | nel 상위호환 스키마 + logprob + 번들 + StepLog trace |
| §6.6 설정 해석 | — | 6단계 순서, env 치환 금지, `pmodel.toml`, `art://` alias 규칙, resolved_config 형식, variants×seeds |
| §5.3 명령 | 여섯 + check | `setup` 추가, 개발용 `pmodel tool` 그룹, `--json`, `next` 동작 |
| §7 | 접근 장부·STALE | run 디렉터리·status.json·events.jsonl, `work/artifacts/{objects,by-key,partial}` |
| §11 실행기 | 「제출·상태·로그 경로 세 함수」 | 5개(`submit/status/log_path/cancel/detect`), 오프라인 env 항상 주입, 번들 상태파일 |
| §12·§13 | spine 상한 | 절대 6,000줄 + 2× 중앙값 + 의존 ≤10; 함정 목록 추가 |
| 저장소 구성 | workspace | data-cpu 6개만 멤버, GPU 이미지 독립 프로젝트, lock 7개, CI 잡 목록, pre-commit |
| 철학 §3 | T-xx | T-23 재현성 시험, T-24 소켓 차단 smoke, T-25 tokenizer_line probe |

---

## 5. 사람이 정할 것

| # | 무엇 | 권고 |
|---|---|---|
| **Q2-028** | 설정 체계: pydantic forbid 정본 + 제거 키 거부 게이트 + `_target_` 금지(등록 이름만) | 채택 |
| **Q2-029** | 실행기 인터페이스 5개로 확장(설계 §11 「세 함수」 수정), 도구 subprocess + manifest 판정 | 채택 |
| **Q2-030** | content_id 에 `resolved_config.yaml` 포함 여부 | 포함(감사 우선). 대안: 제외 + derivation_key 로 구분 |
| **Q2-031** | 문서 레코드의 범주형 `labels` 분리와 코드포인트 offset 계약 | 채택 |
| **Q2-032** | spine 상한을 「도구 평균」에서 「절대 6,000줄 + 중앙값 2배 + 의존 ≤10」으로 | 채택(D2-0041 수정) |
| **Q2-033** | 운영 명령은 레시피 파일만 받고 `--set` 값 override 를 없앨지(시나리오에 `--set lr_peak=3e-5` 가 있음) | 없앰 — 값 변경은 레시피 편집 + 결정 기록. 개발용 `pmodel tool` 에만 dotlist |
| (확인) | Nemotron `strategies/skill` 미수입, NeMo-Run 미채택, entry point 미채택, structlog/loguru 미도입 | 확인 |

---

## 6. 복사 후보(전부 Apache-2.0, 저작권 헤더·`THIRD_PARTY_NOTICES.md` 유지)

| 용도 | 경로 |
|---|---|
| 설정 | `OLMo-core/src/olmo_core/config.py:330-362`(dotlist) · `Evaluator/src/nemo_evaluator/config/{snapshot.py:39-124, compose.py:105-117}` · `Nemotron/src/nemo_runspec/config/loader.py:96-135`(extends 순환) · `RL/nemo_rl/utils/outdated_config_checks.py:142-160` · `RL/tests/unit/test_config_validation.py:54-69,104-118` · `Nemotron/tests/steps/test_manifests.py:73-145` |
| CLI·실행 | `Nemotron/src/nemotron/cli/bin/nemotron.py:38-44,91-135` · `cli/commands/steps/_resolve.py:25-47` · `nemo_runspec/{cli_context.py:67-130, display.py:51-69,150-210}` · `Run/nemo_run/cli/api.py:1197-1224`(confirm) · `Evaluator/src/nemo_evaluator/{executors/__init__.py:29-114, executors/local_executor.py:29-52,124-181, run_store.py:33-158, observability/progress.py:55-200}` · `Nemotron/deploy/nemotron-customizer/airgap/runner.py:336-408` · `Gym/nemo_gym/cli/_venv_setup.py:10-42` |
| 산출물·재개 | `Nemotron/src/nemotron/data_prep/core/{receipt.py:37-148, planning.py:229-301, shard_processor.py:220-249}` · `Curator/nemo_curator/utils/atomic_io.py:81-137` · `OLMo-core/src/olmo_core/{train/checkpoint.py:288-332,437-551, fs_cache.py:30-96}` · `Automodel/nemo_automodel/components/checkpoint/{lifecycle.py:85-145,299-387, utils.py:133-166,264-341}` · `open-instruct/open_instruct/{utils.py:790-860, dataset_transformation.py:87-103,2430-2490}` |
| 데이터 계약 | `dolma/python/dolma/core/{data_types.py:14-39,173-222, registry.py, errors.py}` · `dolma/src/shard.rs:289-320,383-431,773-818` · `OLMo-core/src/olmo_core/{nn/hf/tokenizer.py 전체, data/source_mixture.py:301-470, data/utils.py:354-393,665-748}` · `Megatron-Bridge/src/megatron/bridge/{data/packing/parquet.py:66-88,262-290, models/conversion/utils.py:81-110}` · `Megatron-Bridge/examples/conversion/compare_hf_and_megatron/compare.py:1140-1186` · `Automodel/nemo_automodel/components/{checkpoint/addons.py:63-116, datasets/llm/megatron/indexed_dataset.py:233-437}` |
| 평가 | `Evaluator/src/nemo_evaluator/{engine/step_log.py:111-293, engine/eval_loop.py:196-264, engine/checkpoint.py:57-139, metrics/{headline.py:49-107, confidence.py:40-60, paired_tests.py:92-239}, scoring/judge.py:121-154, schemas.py:25-110}` · `olmes/oe_eval/{utils.py:184-247, components/{instances.py:54-114, requests.py:26-79}}` · `decon/src/detect/reporting.rs:41-127` · `decon/doc/eval-datasets.md:28-61` |
| 공학 | `Automodel/nemo_automodel/package_info.py:16-43` · `RL/.github/workflows/lockfile-check.yml` · `Curator/tests/L0_Unit_Test_CPU.sh` · `OLMo-core/.github/workflows/main.yml:28-100` + `Makefile` · `OLMo-core/src/olmo_core/{exceptions.py, utils.py:209-219,608-620}` · `OLMo-core/THIRD_PARTY_NOTICES.md` · `open-instruct/{Makefile, .pre-commit-config.yaml}` · `Evaluator/tests/{generate_fixtures.py, test_docker_executor_snapshot.py}` · `Gym/pyproject.toml:457-470` · `Run/pyproject.toml:120-137` · `Megatron-Bridge/CONTRIBUTING.md:352-417` · `Nemotron/src/nemotron/steps/{types.toml, index.py, README.md:33-56}` + `steps/*/step.toml` 의 `[step]/[[consumes]]/[[produces]]/[[parameters]]/[[errors]]`(`[[strategies]]` 제외) |
| 읽기용 | `RL/docs/design-docs/{uv,dependency-management,logger,design-and-philosophy}.md` · `Curator/api-design.md` · `RL/.claude/skills/{removing-outdated-config,config-conventions}/SKILL.md` · `Evaluator/docs/tutorials/config-composition.mdx` · `Nemotron/docs/steps/airgap.md` |

---

## 7. 확인하지 못한 것

- 서브모듈이 비어 있음: `Megatron-Bridge/3rdparty/Megatron-LM`, `RL/3rdparty/*` → bin/idx 포맷·`ConfigContainerBase` 는 Automodel 벤더링본·호출부로 확인.
- NeMo Evaluator v1 launcher(`run_eval`, `results.yml`)는 이 체크아웃(nel 0.4/0.5rc0)에 없음 → 설계 §6.5 의 「NeMo Evaluator 호환」은 nel 기준.
- GitHub issue 는 오프라인이라 보지 못함. 「사고」는 CHANGELOG·주석·TODO·`.claude/skills`·docs 에서만.
- 실행하지 않았으므로 올mes `type=bool` 버그, decon 종료코드 0, RL venv 경쟁 조건 등은 [추론].
- `dataclass_extensions.decode`(OLMo-core), `om.structured`(dolma) 의 미지 키 처리, Curator xenna/ray 어댑터의 `validate_input` 호출 여부.
- 실제 CI 소요 시간(타임아웃 값만), NeMo `/ok to test` 게이트 경로(외부 템플릿).
- pytest-socket·재현성 테스트·pip-licenses 스캔은 선례가 없어 우리 설계 [추론].
- 평가 결과 조사의 하위 조사 1건이 Gym 예시 jsonl 1행 키 추출에 `python3 -I` 표준 JSON 파싱을 1회 실행했다고 보고함(저장소 모듈 import 없음). 그 외는 전부 읽기 전용.

---

## 8. 출처

로컬 복제(2026-10-15, depth 1): `work/research/2026-10-15_sw_design/repos/{Nemotron, Run, Megatron-Bridge, Automodel, Curator, RL, Evaluator, Gym, OLMo-core, olmes, dolma, open-instruct, olmo-cookbook, decon, datamap-rs}`. 각 저장소 `LICENSE`(Apache-2.0). 갈래별 원보고는 세션 기록에 있으며 핵심 근거(약 40곳)는 원문에서 재확인했습니다.
