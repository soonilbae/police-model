# police-model 저장소 디렉터리 구성 (2026-10-14, 2026-10-15 갱신)

> **v2.1 갱신(2026-10-14)**: lock 은 도구별이 아니라 **이미지 단위**(`containers/<image>/uv.lock`)이고, 도구별 SemVer·릴리스 workflow·문서 사이트·CITATION·SECURITY 는 배포 전환 시로 미룹니다(D2-0012). 도구 판 숫자는 도구마다 tool.toml 이 정하고, 저장소의 판은 git sha 입니다(재해석 D2-0239 ②). 결정 장부의 정본은 `recipes/police/ledger/decisions.jsonl` 하나이고, 열린 결정은 `docs/decisions/open.md` 입니다.
>
> GitHub 업로드를 전제로, 설계 문서 [`architecture.md`](../design/architecture.md) 의 13개 모듈(D2-0006)을 담을 저장소 구성을 정합니다.
> 사람 요청: **문서는 `docs/` 에 모으고, 모듈별로 디렉터리를 둔다.** 그리고 **필요한 데이터·코드·문서는 모두 프로젝트 디렉터리(`/DATA/police-model`) 안에 둔다. v1(`dsm/`)은 참고용일 뿐 고려 대상이 아니다**(D2-0007).
> 오픈소스 9곳의 실제 트리를 GitHub API 로 확인했습니다(2026-10-14). 출처와 관찰은 부록 A 에 있습니다.

---

## 한 장 요약

1. **프로젝트 디렉터리 `/DATA/police-model` 자체가 저장소 루트입니다.** 코드·문서·레시피는 git 으로 추적합니다. 데이터(`corpus/`)와 산출물(`output/`, D2-0053)·작업 영역(`work/`)도 같은 디렉터리 안에 두되 git 에서는 제외합니다. v1(`dsm/`)은 읽기 전용 참고 자료라 git 에서 제외하고, v2 는 v1 을 수정하거나 v1 에 의존하지 않습니다.
2. **구조는 「uv workspace + 도구별 패키지」입니다.**
   - `packages/` 에 spine(`pmodel-core`)과 계약 테스트 키트를 둡니다.
   - `tools/<모듈>/` 13개를 두고, 각 모듈이 자기 `pyproject.toml`·CLI·판(버전)을 가집니다.
   - `recipes/police/` 에 치안 인스턴스를 둡니다.
   - `containers/` 에 이미지 6개를 둡니다.
   - 이것은 llama_index(core + integrations)와 langchain(core + partners)이 검증한 배치입니다.
3. **의존성은 이미지 단위로 묶습니다.**
   - CPU 도구 6개(data-cpu 이미지: ingest·hwp2md·prep·derive·pbench·mix)만 workspace member 입니다(`[tool.uv.workspace] members = ["packages/*", "tools/ingest", …]`). `required-version`, `environments = ["python_version=='3.12' and sys_platform=='linux'"]` 로 lock 을 줄입니다.
   - GPU 도구(pdf2md, synth, eval, cpt, sft, rl, ckpt)는 workspace 에서 빼고, `containers/<image>/pyproject.toml` 이 **독립 uv 프로젝트**로 `[tool.uv.sources] pmodel-cpt = {path = "../../tools/cpt", editable = true}` 로 연결하며 **자기가 속한 이미지의 lock**(`containers/<image>/uv.lock`)을 씁니다. NeMo-RL 이 Gym 을 member 대신 path 의존으로 둔 이유(member 간 extras 이름 충돌)와 같습니다(D2-0046). lock 정책은 「이미지별 lock」 하나입니다.
   - NeMo-RL 은 단일 lock 이 member 간 버전 강제 통일을 부르는 문제를, Nemotron 은 단일 환경에서 override 가 수십 줄로 늘어나는 문제를 겪고 있습니다(부록 A). 이를 피하려는 것입니다.
4. **문서는 전부 `docs/` 에 모읍니다.**
   - 모듈 설명서도 `docs/tools/<모듈>.md` 에 둡니다. 모듈 디렉터리의 `README.md` 는 설치법과 CLI 만 적고 `docs/` 로 연결합니다.
   - 사이트 도구는 MkDocs Material 입니다(open-instruct, pydantic-ai 와 같고, 가장 가볍습니다).
5. **데이터와 산출물은 git 에 절대 들어가지 않습니다.** 원천(`corpus/`)과 산출물(`output/`, 도구 이름별 하위 디렉터리)·작업 영역(`work/`)은 같은 디렉터리 안에 두되 git 에서 제외하고, 경로는 `pmodel.toml`(`corpus_dir`·`output_dir`·`work_dir`, 환경변수 `PMODEL_CORPUS`·`PMODEL_OUTPUT`·`PMODEL_WORK` 로 덮기 가능)로 주입합니다. 화이트리스트 `.gitignore`, 대용량 파일 차단, 비밀 스캔을 둡니다.
6. **파일과 디렉터리 이름은 ASCII(영문 kebab/snake)로 합니다.** 내용은 한국어입니다. v1 에서 macOS NFD 한글 파일명 때문에 `.gitignore` 와 검증기가 실패했던 사고(931 MB 법령 자료가 스테이징됨)를 반복하지 않습니다.

---

## 1. 다른 오픈소스는 어떻게 하나 — 요약

| 저장소 | 구성 방식 | 우리에게 주는 것 |
|---|---|---|
| NVIDIA Nemotron | 단일 pyproject. `src/nemotron/steps/<분류>/<이름>/{step.toml, step.py, config/default.yaml, config/tiny.yaml, README.md}` + `types.toml` | **모듈 계약 파일 + default/tiny 설정 + 모듈 README** 는 그대로 따릅니다. 다만 스텝이 공용 러너를 import 하고 환경이 하나라 override 가 수십 줄로 늘었습니다. 이 점은 피합니다 |
| NeMo Curator | 단일 패키지 + extras 30여 개, `tests/` 가 패키지 구조를 미러링, Fern 문서 | extras 조합이 폭발하면 설치 시험 CI 가 필수가 됩니다 |
| NeMo RL | 서브모듈 3개 + uv workspace(단일 lock) + `examples/configs/` | 단일 lock 은 member 간 버전 강제 통일과 같습니다. 서브모듈·lock 동기화 CI 를 상시 운영해야 합니다 → **외부 프레임워크는 서브모듈보다 이미지 태그 고정**으로 씁니다 |
| open-instruct · OLMo-core | 단일 패키지, `configs/`·`scripts/` 가 사실상 레시피 | 셸 스크립트에 재현 단위가 흩어지면 추적성이 약해집니다 |
| datatrove | 단일 패키지, executor 와 pipeline step 분리, 보조 CLI 7개 | 실행기를 spine 에 두는 우리 설계와 같습니다 |
| **langchain** | 루트 workspace 없이 `libs/*` 22개 패키지가 각자 lock·버전을 가짐, path 의존, **`standard-tests` 계약 테스트 패키지** | **도구 독립 판 + 공용 계약 테스트 패키지**를 그대로 따릅니다 |
| **llama_index** | core + integrations(pyproject 616개), PEP 420 namespace, 변경된 패키지만 테스트 | 패키지 수가 폭증해 새 패키지 PR 을 자동으로 닫고 있습니다 → **모듈 추가 기준을 문서로 정합니다** |
| pydantic-ai | uv workspace, 단일 lock, **lock-step 판**(태그 하나로 전부 같은 판) | 판이 묶여 「독립 판」 요구와 맞지 않습니다. 디렉터리 관례가 섞인 것(최상위 나열과 `src/`)도 피합니다 |
| lm-evaluation-harness | `tasks/<과제>/{README, *.yaml}` 데이터 주도 레지스트리, 도메인 과제는 외부 include | **eval: 중립 벤치는 패키지 안, 치안 벤치는 레시피 쪽에서 include** |
| verl | `recipe/` 를 별도 저장소로 떼고 `REQUIRED_VERL.txt` 로 판 고정, **저장소 구조를 테스트로 강제** | 인스턴스가 커지거나 접근 통제가 필요해지면 분리하고 판을 고정합니다. 구조 검증 테스트를 둡니다 |

---

## 2. 제안 트리

```
/DATA/police-model/                     # ★ 저장소 루트 (GitHub 저장소 이름은 §7 R-1)
├── README.md                           # 한 쪽 소개 + docs 링크
├── LICENSE  NOTICE  CONTRIBUTING.md       # CITATION.cff·SECURITY.md·CHANGELOG 는 배포 전환 시(D2-0012)
├── pmodel.toml.example                 # 기계별 경로·외부 실행 호스트([hosts.<이름>]) 예시. 실제 pmodel.toml 은 git 제외
├── pyproject.toml                      # 패키지 아님: [tool.uv.workspace] + dev 그룹(ruff, pytest)
├── uv.lock                             # workspace(spine) lock — 도구 실행 환경의 lock 은 이미지 단위(containers/<image>/uv.lock)
├── (mkdocs.yml)                        # 문서 사이트는 배포 전환 시(D2-0012). 지금은 docs/ 의 Markdown
├── .gitignore  .gitattributes  .pre-commit-config.yaml  .env.example
├── .github/
│   ├── CODEOWNERS                      # 경로별 담당자
│   ├── ISSUE_TEMPLATE/  pull_request_template.md
│   └── workflows/                      # lint · structure · tools(변경분) · contract · smoke · docs · secrets · release
│
├── docs/                               # ★ 모든 문서는 여기
│   ├── index.md                        # 프로젝트 개요 (README 의 확장판)
│   ├── overview/                       # 왜 · 무엇을 · 연구 질문 · 용어집
│   ├── design/                         # 아키텍처(3층) · 모듈 경계 · 타입 사전 · manifest · 승격 게이트 · tokenizer_line·chat_line
│   ├── plan/                           # 실행 계획 · 일정 · 위험
│   ├── data/                           # 원천 목록 · 데이터 검토결과 · 평가 보존 규칙 · 라이선스 메모
│   ├── tools/                          # 모듈 설명서 13개 (아래 §3) — 목표 구성. 2026-10-24 아직 없는 것: index·synth·sft·rl(계약을 지을 때 생김), 목록 밖에 spine.md 가 있음
│   │   ├── index.md                    # 모듈 지도 + 흐름도 + 이미지 매핑
│   │   ├── ingest.md  pdf2md.md  hwp2md.md  prep.md  derive.md  synth.md  pbench.md
│   │   └── mix.md  cpt.md  sft.md  rl.md  ckpt.md  eval.md
│   ├── recipes/police.md               # 치안 인스턴스 설명
│   ├── decisions/                      # 결정 기록(ADR) — D2-0001 … 사람이 읽는 판
│   ├── research/                       # NeMo·OLMo 비교 · 오픈소스 구성 조사 · 엔진 비교 결과
│   ├── guides/                         # quickstart · 개발 환경 · 새 모듈 추가 기준 · 릴리스 · 오프라인 번들
│   └── reference/                      # 자동 생성: 타입 레퍼런스(types.toml), CLI, tool.toml 표
│
├── packages/
│   ├── pmodel-core/                       # spine — dist "pmodel-core", import pmodel_core, CLI `pmodel`
│   │   ├── pyproject.toml
│   │   ├── src/pmodel_core/
│   │   │   ├── spec/types.toml         # ★ 산출물 타입 사전(단일 원본)
│   │   │   ├── spec/manifest.schema.json  spec/tool.schema.json
│   │   │   ├── manifest.py  keyindex.py  config.py  spec.py  retire.py …   # 평평한 모듈 — 배치표의 정본 docs/tools/spine.md §5.1
│   │   │   │                           # (P0 회차: recipe·resolver·executor(local·ssh)·registry·gates·sealed·decisions·index·cli 등)
│   │   └── tests/
│   └── pmodel-testing/                    # 계약 테스트 키트 (langchain standard-tests 방식)
│       ├── src/pmodel_testing/            # 「tool.toml 이 맞나 · produces 타입을 지키나 · manifest 가 스키마에 맞나」
│       └── stubs/                         # 시험 전용 stub 도구 둘 + 작은 레시피(제품 도구 아님 — spine.md §5.13)
│
├── tools/                              # ★ 모듈별 디렉터리 13개 — 모두 같은 모양
│   ├── ingest/
│   │   ├── pyproject.toml              # dist "pmodel-ingest". pmodel-core 를 의존하지 않음 — manifest 는 src/pmodel_ingest/_vendor/manifest.py 복사본(설계 §2.3 규칙 1, 동일성은 계약 테스트)
│   │   ├── README.md                   # 설치 · CLI · docs/tools/ingest.md 링크 (설명은 docs 에)
│   │   ├── tool.toml                   # consumes / produces / parameters / measures / image / smoke
│   │   ├── configs/{default.yaml, tiny.yaml}   # 엔진 있는 도구만(§3 표)
│   │   ├── src/pmodel_ingest/
│   │   │   ├── adapters/               # 판례 · 법령 · 행정규칙 · AI Hub · KCI · v1 원천
│   │   │   └── collect/                # 수집기: law · prec · admrul · kci (지금 corpus/ 안의 수집 코드를 옮김)
│   │   └── tests/
│   ├── pdf2md/  hwp2md/  prep/  derive/  synth/  pbench/  mix/   # 같은 모양
│   ├── cpt/  sft/  rl/  ckpt/  eval/                               # 같은 모양 (lock 은 이미지 단위)
│   └── _template/                      # 새 모듈 골격 (lm-eval templates/ 방식)
│
├── recipes/
│   └── police/                         # 치안 인스턴스 — 도구 코드는 이 디렉터리를 import 하지 않음
│       ├── recipe.yaml                 # 흐름 · 모듈별 설정 파일 연결 · 판 고정(REQUIRED: pmodel-core·도구 판)
│       ├── config.yaml                 # 사람이 관리하는 설정값 전체 + 추천값(D2-0049). config.local.yaml(git 제외)이 덮음
│       ├── sources.toml                # 원천 레지스트리 — 위치는 corpus_dir(pmodel.toml) 기준 상대 glob, 어댑터, 행위별 권리(train = poc_only 등, D2-0034·0039)
│       ├── config.local.yaml.example   # 사용자 변경분 예시(모듈별 값 파일은 두지 않음 — 사람이 고르는 값은 config.yaml 한 곳, D2-0049)
│       ├── gates.toml                  # 승격 게이트 — 게이트마다 measure·연산자·기준값의 config 키 참조(값은 config.yaml)·blocking/advisory·frozen(모양 spine.md §5.6)
│       ├── benchmarks/                 # 치안 평가 과제 정의 (eval 이 include) — 문항 본문은 넣지 않음
│       └── ledger/decisions.jsonl      # 인스턴스 결정 장부 (D2-…)
│
├── containers/
│   ├── data-cpu/  extract-gpu/  vllm/  train-hf/  train-megatron/  rl/   # 각 Dockerfile + apptainer.def
│   ├── common/install_*.sh             # 공통 설치 조각 (Curator 방식)
│   └── versions.lock                   # 스택 판(CUDA·torch·vLLM·Megatron) — 디렉터리 이름에 판을 넣지 않음
│
├── deploy/airgap/                      # 오프라인 번들 생성기 (Nemotron airgap 방식)
├── tests/
│   ├── e2e/                            # tiny 사슬: ingest → … → eval (GPU 단계는 stub 엔진)
│   ├── fixtures/                       # 공개 가능한 합성 소형 데이터만
│   └── structure/                      # 저장소 구조 검증 (verl validate_structure 방식)
├── scripts/                            # 개발 보조 (릴리스 · 문서 생성 · 구조 점검) + research/ (분석 스크립트)
├── .claude/agents/ · agent-memory/     # 개발 시점 에이전트 팀(D2-0055, docs/design/agents.md). git 추적. 실행 시점과 무관
│
│   ── 여기부터 git 에서 제외 (같은 디렉터리 안, .gitignore) ──
├── corpus/                             # 원천 데이터 (lawcorpus · policecorpus · …). zip 을 두지 않음
├── output/                             # PMODEL_OUTPUT — 모든 도구의 최종 산출물, 도구 이름별 하위 디렉터리 (D2-0053)
│   ├── ingest/  pdf2md/  hwp2md/  prep/  derive/  synth/  pbench/  mix/  cpt/  sft/  rl/  ckpt/  eval/
│   │   └── <산출물 이름>/<content_id 앞 12자>/   # 불변. manifest.json 을 마지막에 씀. 같은 이름의 새 판은 새 디렉터리
│   │   └── <산출물 이름>/_versions.jsonl · _aliases.json   # 판 번호 장부 · 승격 별칭 포인터(사건 장부에서 다시 만드는 파생물). latest 없음
│   ├── _runs/<단계>/<run id>/                   # 실행 기록(status.json · attempt_NNN/{plan.json, params.json, stdout.log, events.jsonl, rc}) — docs/tools/spine.md §5.4
│   ├── _dev_runs/<도구>.<명령>/                 # 개발용 pmodel tool 의 실행 기록(은퇴 점검의 「지금 쓰는 산출물」에 들지 않음)
│   ├── _partial/<derivation_key>/<단계>/        # 재개용 부분 산출물 + <이름>.receipt.json
│   ├── _index/by-key/<derivation_key>          # 캐시 포인터 → output/<도구>/<이름>/<id>
│   ├── _registry/                              # promotions.jsonl · gate_evals.jsonl · access.jsonl · access/tokens/ · registry.db(파생) — spine.md §5.5·§5.7·§5.10
│   ├── _retired/<도구>/<이름>/<id>/             # 은퇴한 산출물(최종 삭제는 사람)
│   └── _tmp-<uuid>/                            # 쓰기 중(rename 전)
├── work/                               # 작업 영역(git 제외) — research/ · tools/(rhwp 빌드) · venvs/ · cache/ · hf-cache/
└── dsm/                                # v1 — 읽기 전용 참고 (고려 대상 아님)
```

---

## 3. 모듈 디렉터리의 공통 모양

13개 모듈이 모두 같은 모양을 따르게 하고, `tests/structure/` 가 이를 검사합니다.

| 파일 | 내용 | 근거 |
|---|---|---|
| `pyproject.toml` | 배포명 `pmodel-<모듈>`, import `pmodel_<모듈>`, CLI `pmodel-<모듈>`, 판 숫자는 **도구마다**(tool.toml `[tool] version` 과 같은 값 — 도구 안 일치는 계약 시험이 대조), 저장소의 판은 git sha. 도구별 릴리스 절차(SemVer 태그·릴리스 흐름)는 없음(D2-0012, 재해석 D2-0239 ②). `pmodel-core` 에만 범위 의존 | langchain(범위 의존), llama_index(배포명 규칙) |
| `tool.toml` | consumes / produces(타입은 `types.toml` 이름만) / parameters(스키마만, 값 없음) / measures / errors / image / smoke | Nemotron `step.toml` |
| `configs/default.yaml` · `configs/tiny.yaml` | 도메인 중립 기본값. tiny 는 default 를 상속하고 **배선 검증 전용**(품질 주장 금지). **엔진 없는 도구는 생략 가능** — 기본값의 정본은 pydantic 파라미터 모델(설계 §6.6)이고 smoke 는 합성 fixture 로 돎(예: ingest). 엔진 프로파일이 필요한 도구만 둠(2026-10-22 조율자 결정 D2-0141) | Nemotron `tiny.yaml` |
| `src/pmodel_<모듈>/engines/` | 엔진을 갈아 끼우는 자리(예: cpt 의 `hf`·`megatron`·`stub`). 무거운 엔진이 있는 모듈은 `stub` 엔진을 둠. 엔진이 없는 모듈(ingest)은 `engines/` 디렉터리를 두지 않고 tool.toml 의 `[engines.builtin]` 하나로 tiny fixture 를 그대로 돌림(어댑터 레지스트리는 `adapters/`) | v1 stub 엔진 규약 |
| `tests/` | 단위 테스트 + `pmodel-testing` 계약 테스트 | langchain standard-tests |
| `README.md` | 설치, CLI 예시, `docs/tools/<모듈>.md` 링크. 설계 설명은 쓰지 않음 | 사람 요청(docs 집중) |
| `uv.lock` | 도구에 두지 않음. **이미지 단위**로 `containers/<image>/uv.lock`(엔진마다 `[engines.<name>].image`) | NeMo-RL 교훈, 감사 #23 |

**이름 규칙(확정, D2-0008)**: 배포명 `pmodel-<모듈>`, import `pmodel_<모듈>`, CLI `pmodel-<모듈>`. spine 은 `pmodel-core`(import `pmodel_core`, 통합 CLI `pmodel`), 계약 테스트 키트는 `pmodel-testing` 입니다.
- llama_index 식 namespace(`pmodel.ingest`)는 검토했지만 쓰지 않습니다. 누군가 `pmodel/__init__.py` 를 하나 추가하면 다른 패키지가 깨지는 함정이 있어 구조 검증 테스트가 꼭 필요하기 때문입니다.
- 접두사 `pmodel_` 은 사람이 정했습니다(2026-10-14).

**모듈 추가 기준**(`docs/guides/adding-a-module.md`, 예정): 설계 §2.2 의 (a) 환경이 다르다, (b) 산출물을 따로 쓸 가치가 있다, (c) 수명주기가 다르다 중 하나를 만족해야 하고, 결정 기록이 필요합니다. llama_index 가 패키지 폭증으로 새 패키지 PR 을 자동으로 닫고 있는 것을 교훈으로 삼습니다.

---

## 4. 의존성·판·릴리스

| 항목 | 방식 |
|---|---|
| uv workspace | **member**: `packages/*` 와 도구 패키지(코드). **실행 환경 lock 은 이미지 단위**(`containers/<image>/uv.lock`): data-cpu · extract-gpu · vllm · train-hf · (train-megatron) · rl. 같은 이미지를 쓰는 도구는 lock 하나를 공유 |
| 이미지 ↔ 모듈 | 각 `tool.toml` 의 `image =` 가 정본입니다. data-cpu · extract-gpu · vllm · train-hf · train-megatron · rl |
| 외부 프레임워크 | NeMo-RL, Megatron-Bridge 등은 **서브모듈로 넣지 않고** 이미지 태그와 commit 을 `containers/versions.lock` 에 고정합니다 |
| 판 | **도구별 릴리스 절차(SemVer 태그·릴리스 흐름)는 없음. 도구 판 숫자는 도구마다 tool.toml 이 정하고 산출물 정체에 들어가며(resolved_config 의 `tool_version`), 저장소의 판은 git sha**(D2-0012, 재해석 D2-0239 ②). 그래서 도구마다 판이 다를 수 있음(예: measure 셈법을 바꾼 도구만 올림 — D2-0234 ⑦). 산출물 manifest 에 `tool`·`tool_version`·`git_sha`·`image_digest` 를 기록. 모듈별 SemVer·태그(`pmodel-ingest/v0.2.1`)는 배포 전환 시 |
| 인스턴스 판 고정 | `recipes/police/recipe.yaml#requires` 에 pmodel-core 와 각 도구의 판을 고정합니다(verl `REQUIRED_VERL.txt` 방식) |
| 배포 | PoC 단계에서는 PyPI 에 올리지 않습니다. GitHub Release 와 내부 wheel 만 씁니다 |

---

## 5. 데이터와 작업 공간 — 같은 디렉터리 안, git 밖

모든 데이터는 프로젝트 디렉터리 안에 있습니다. git 추적 여부만 다릅니다.

| 경로 | 무엇 | git |
|---|---|---|
| `corpus/` | 원천 데이터. 판례·법령·행정규칙(첨부 포함)·AI Hub·KCI | 제외 |
| `output/` | **모든 도구의 최종 산출물**(도구 이름별 하위 디렉터리, 불변 artifact + manifest), 실행 기록, 부분 산출물, 캐시 포인터, 레지스트리 | 제외 |
| `work/` | 작업 영역: 연구 분석 출력, 빌드한 도구, venv, 모델·HF 캐시 | 제외 |
| `dsm/` | v1 참고 자료 | 제외 |
| `/DATA/raw-data/` | AI Hub 원본 zip. **프로젝트 밖이고 읽기 전용**입니다. 필요한 부분은 corpus 로 가져옵니다(§7 R-7) | – |

- **git 에 들어가면 안 되는 것**: 원천과 산출물, 원천에서 뽑은 발췌·예시·키 파일, 체크포인트, `.env`·비밀 파일, 평가 문항 본문(오염 위험).
- **장치**:
  - 화이트리스트 `.gitignore`: 최상위를 전부 제외(`/*`)한 뒤 `docs/`·`packages/`·`tools/`·`recipes/`·`containers/`·`deploy/`·`tests/`·`scripts/`·표준 파일만 허용합니다. 그러면 `corpus/`·`output/`·`work/`·`dsm/` 가 구조적으로 빠집니다. 혹시 모를 실수에 대비해 `output/`·`work/`·`corpus/` 는 명시 제외 줄도 둡니다.
  - pre-commit: 대용량 파일 차단(예: 1 MB), detect-secrets 또는 trufflehog, 한글 파일명 차단.
  - CI 에서도 같은 검사를 다시 돌립니다.
- **경로 주입**: 코드는 경로를 직접 쓰지 않습니다. `.env`(git 제외)의 `PMODEL_ROOT`·`PMODEL_CORPUS` 로만 받고, 기본값은 저장소 루트 기준 `./work`·`./corpus` 입니다.
- **분석 자료**: 2026-10-14 corpus 분석은 이미 옮겼습니다. 스크립트는 `scripts/research/2026-10-14_corpus_scan/`, 출력은 `work/research/2026-10-14_corpus_scan/` 에 있습니다. split 복원 매핑은 나중에 ingest 가 원본 zip 목록에서 결정적으로 다시 만듭니다.

## 6. 지금 있는 것을 어디로 옮기나

| 현재 | 새 위치 | 상태 |
|---|---|---|
| v2 설계 문서 | `docs/design/architecture.md`(이후 architecture·modules·spec 으로 나누고, NeMo·OLMo 분석은 `docs/research/`) | **옮김(2026-10-14)** |
| v2 실행 계획 | `docs/plan/rebuild-plan.md`(§10 결정 기록은 이후 `docs/decisions/` 와 `recipes/police/ledger/` 로 나눔) | **옮김** |
| 데이터 검토결과 | `docs/data/corpus-review.md` | **옮김** |
| 이 문서 | `docs/guides/repository-layout.md` | **옮김** |
| corpus 분석 스크립트·출력 | `scripts/research/2026-10-14_corpus_scan/` · `work/research/2026-10-14_corpus_scan/` | **옮김** |
| `corpus/lawcorpus/{lawdl,precedentdl,admruldl}.py` | `tools/ingest/src/pmodel_ingest/collect/` | 행정규칙 첨부 다운로드가 끝난 뒤 |
| `corpus/policecorpus/policecorpus/`(KCI 수집기 코드·config·tests) | `tools/ingest/src/pmodel_ingest/collect/kci/` (sqlite·pdf 는 corpus 에 그대로) | 위와 같음 |

**남은 순서**
1. 저장소 골격(트리, `.gitignore`, pre-commit, CI 뼈대)을 만들고 `git init` 후 첫 커밋을 합니다.
2. 수집기 코드를 `tools/ingest/` 로 옮깁니다. corpus 에는 데이터만 남습니다.
3. 원격(GitHub private) 저장소를 연결합니다.

## 7. 사람이 정할 것

| # | 무엇 | 권고 |
|---|---|---|
| R-1 | GitHub 저장소 이름 | **확정**: `police-model`, 로컬 위치 `/DATA/police-model`(D2-0007·D2-0008) |
| R-2 | 공개 범위 | **확정: private**(D2-0008). 공개하려면 PII 와 원천 발췌 점검, 라이선스(AI Hub·KCI 는 PoC 조건) 검토가 먼저입니다 |
| R-3 | import 이름 | **확정: `pmodel_<모듈>`**(D2-0008) |
| R-4 | 치안 인스턴스를 같은 저장소에 둘지 | 같은 저장소의 `recipes/police/` 로 시작합니다. 접근 통제가 필요해지면 verl 처럼 별도 저장소로 떼고 판을 고정합니다 |
| R-5 | 문서 사이트 도구 | MkDocs Material(가볍고 Markdown 그대로). GitHub Pages 는 private 이면 유료 플랜이 필요하므로, 우선 저장소 안 Markdown 으로 읽고 사이트는 나중에 |
| R-7 | `/DATA/raw-data` 에만 있는 AI Hub 원천을 corpus 로 가져올지 | **완료(2026-10-14)**: 중복을 대조한 뒤 라벨에 없는 원천만 가져왔습니다 — 형사법·행정법 원천 CSV, 019 판결서 원본 XML, 138 신뢰성 벤치 후보 응답 CSV(188,873개 파일, 각 데이터셋의 `source/` 와 `source/MANIFEST.tsv`). 016·151·민사법·114·115 원천은 라벨과 내용이 같아 가져오지 않았습니다(`docs/data/corpus-review.md` §2) |
| R-6 | 라이선스 | 코드는 Apache-2.0(NeMo·OLMo 와 같음). 데이터와 가중치는 배포하지 않음(D2-0002). pyproject 와 LICENSE 의 불일치는 CI 로 검사합니다(Nemotron 에 실제 불일치 사례가 있음) |

---

## 공학 관행 (2026-10-15, D2-0046 — NeMo·OLMo 15개 저장소 분석에서)

| 항목 | 규칙 |
|---|---|
| lock | 7개(루트 + 이미지 6) 전부 커밋. PR 잡 `lock-check`(`uv lock --check`, 경로 필터). Dockerfile 은 `uv sync --locked`, 문서 설치는 `uv sync --frozen`. pre-commit `uv-lock`. 월 1회 수동 갱신 PR |
| 판 고정 | `>=하한,<다음 major`(torch·transformers·vllm 처럼 깨지는 것만 상한), `==` 금지. **git 의존은 `rev=` sha 필수, `@main` 금지**. `override-dependencies` 는 항목마다 사유 주석 필수(구조 테스트). wheelhouse 는 `uv export --frozen` 으로 생성(pip 는 override 를 무시) |
| 버전 | `packages/pmodel-core/src/pmodel_core/package_info.py` MAJOR/MINOR/PATCH + `+<sha>`. sha 는 `PMODEL_GIT_SHA` env → `.git_sha` 파일(번들 생성기가 기록) → `git rev-parse` 순. 13개 도구 pyproject `version` 동일(구조 테스트). 운영 모드는 dirty tree 거부, 개발 모드는 `-dirty` 기록 |
| 확장 | **entry point 쓰지 않음.** `tool.toml` 파일 스캔 + `entry = "pmodel_x.cli:main"` 문자열 importlib. 엔진은 도구 안 dict 레지스트리(지연 import). ABC abstract ≤ 3. 스캔 결과로 `docs/reference/tools.md` 자동 생성 |
| 테스트 | ① `tools/<모듈>/tests/unit`(CPU, pytest-socket 로 소켓 차단) ② `packages/pmodel-testing` 계약 테스트(tool.toml 스키마·types·manifest·offset 단위·권리 전파·철회 차단) ③ `tests/e2e` = `pmodel run smoke`(tiny 사슬·합성 fixture·stub 엔진·오프라인 env, ≤ 15분) ④ `gpu` 마커 nightly ⑤ 골든 fixture(`tests/fixtures/` 생성 스크립트 + 기대 출력 `*.jsonl.gz`) ⑥ **재현성**: smoke 두 번 → 산출물 해시·manifest(시간 제외) 동일. `--strict-markers`, 기본 `addopts = -m "not gpu and not network and not slow"`(전체는 `-m "not gpu and not network"` — D2-0161) |
| CI (PR) | lint(ruff check+format, taplo — format 은 spine src·ingest src 를 빼고, ingest src 는 check·머리줄도 알려진 공백, D2-0158) · typecheck(mypy: pmodel-core `disallow_untyped_defs`, 도구 `check_untyped_defs`) · structure(13개 모양·ASCII 파일명·pyproject license == LICENSE·버전 동일·override 주석) · unit(변경 패키지만) · contract · smoke · **pytest 두 잡**(기본 `uv run --offline pytest -q` = `not gpu and not network and not slow`, 전체 `uv run --offline pytest -q -m "not gpu and not network"` — PR 마다 둘 다 통과해야 함, D2-0161) · lock-check · secrets(detect-secrets) · large-files(≥ 1 MB) · license-header · portability(원천 위치 = corpus 상대 경로 · 코드·선언·산출물에 보관소 절대 경로 없음, D2-0154 ④ — `packages/`·`tools/` 안의 README 등 문서 파일도 검사 대상(보관소 경로를 적을 설명은 `docs/` 로), **산출물(output 의 manifest) 검사는 로컬 전체 검사에서만** — 원격 CI 에는 `output/` 이 없어 그 부분은 건너뜀, D2-0159) |
| CI (nightly, self-hosted A100×2) | gpu-smoke(실엔진 1단계씩) · install-test(이미지별 `uv sync --locked` + import) · offline-bundle(DNS 차단 호스트에서 `pmodel setup --offline` → smoke) · pip-licenses(이미지별 의존 라이선스 표를 `docs/data/licenses/` 에, AGPL/GPL 이면 실패) |
| 코드 품질 | ruff `line-length 100, target py312, select E,F,W,I,N,UP,B,SIM,PLC0415,S301,T20`(T20: print 금지 — 출력은 console 함수. S403 은 ruff preview 없이는 효과가 없어 넣지 않음 — D2-0160), `ignore E501`, `**/tests/**` = S101·N812(pyproject 그대로). pre-commit: ruff·ruff-format·taplo·uv-lock·check-added-large-files·detect-private-key·check-case-conflict·ascii-filenames·license-header·portability |
| 로깅·예외 | 표준 `logging` + `RichHandler`(TTY)/평문, spine `prepare_cli_environment()` 하나(logging·excepthook·warnings·seed). structlog/loguru 없음. `PmodelError` ← `UserError`(세 줄 메시지, 종료 2) / `ConfigError` / `EnvironmentError` / `ArtifactError` / `RetryableError`(collect 네트워크만, 표준 라이브러리 백오프) |
| 비밀 | 설정에는 환경변수 이름만, 값은 `.env`(git 제외). 표시·manifest·events 에서 `KEY/TOKEN/SECRET/PASSWORD` 가림. 해석된 비밀이 든 설정은 스냅숏 안 씀 |
| 라이선스 | `license = "Apache-2.0"`(SPDX) + 구조 테스트가 LICENSE 와 대조. `THIRD_PARTY_NOTICES.md`(OLMo-core 양식)에 복사한 코드의 출처 기록 |
| 설계 기록 | `docs/design/` 주제별 설계문, `docs/decisions/` 장부, CONTRIBUTING 에 테스트 티어 표와 「의존성 추가는 별도 PR」 |

## 부록 A. 조사한 저장소 (2026-10-14, GitHub API 로 트리와 원본 파일 확인)

- NVIDIA-NeMo/Nemotron — https://github.com/NVIDIA-NeMo/Nemotron
  - `src/nemotron/steps/*/step.toml` 24개, `types.toml`(is_a·convert_to), `config/tiny.yaml`, 단일 pyproject(override 다수), `deploy/nemotron-customizer/airgap/`.
  - LICENSE(Apache-2.0)와 pyproject(MIT)가 불일치합니다.
- NVIDIA-NeMo/Curator — https://github.com/NVIDIA-NeMo/Curator
  - 단일 pyproject + extras 약 30개, `tests/` 미러링, Sphinx 에서 Fern 으로 이전, `.github/CODEOWNERS`.
- NVIDIA-NeMo/RL — https://github.com/NVIDIA-NeMo/RL
  - `3rdparty/` 서브모듈 3개, workspace member 에 research 프로젝트 포함(단일 lock 공유 사유가 주석에 있음), `lockfile-check`·`_submodule_check` CI.
  - 이슈 #46: 워커별 uv 격리를 시도했다가 단일 venv 로 돌아감.
- allenai/open-instruct — https://github.com/allenai/open-instruct (단일 패키지, MkDocs Material)
- allenai/OLMo-core — https://github.com/allenai/OLMo-core (tests·examples·Dockerfile 까지 `src/` 아래, Sphinx+RTD)
- huggingface/datatrove — https://github.com/huggingface/datatrove (executor/pipeline 분리, 보조 CLI 7개)
- langchain-ai/langchain — https://github.com/langchain-ai/langchain
  - 루트 workspace 없음, `libs/*` 22개 패키지가 각자 lock·독립 판, path 의존, `standard-tests`, `_release.yml`(working-directory 입력), `check_diffs.yml`.
- run-llama/llama_index — https://github.com/run-llama/llama_index
  - pyproject 616개, PEP 420 namespace, `llama-dev test --base-ref`, 새 integration PR 자동 종료 워크플로.
- pydantic/pydantic-ai — https://github.com/pydantic/pydantic-ai (uv workspace member 7개, 단일 lock, git tag 기반 lock-step 판)
- EleutherAI/lm-evaluation-harness — https://github.com/EleutherAI/lm-evaluation-harness (`lm_eval/tasks/<과제>/` 221개, 템플릿 디렉터리, 외부 include)
- verl-project/verl (구 volcengine/verl) — https://github.com/verl-project/verl
  - `recipe/` 를 verl-recipe 저장소 서브모듈로 분리(PR #4283), `REQUIRED_VERL.txt`, `tests/special_sanity/validate_structure.py`.
- dagster-io/dagster — https://github.com/dagster-io/dagster (core + libraries 72개, 릴리스 시 판 주입)
