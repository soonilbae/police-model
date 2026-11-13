# 세로 한 줄 — 공통 계약 (2026-10-23, 게시판 27번 회차 1 · contract-designer)

> 근거: 사람 결정 D2-0175(세로 한 줄 함께 진행), 지시서 `work/team/task-vertical-slice.md`, 설계 [`architecture.md`](architecture.md) §4·§5.1·§6·§8·§10·§11, 계획 [`rebuild-plan.md`](../plan/rebuild-plan.md) §4 P0 「세로 한 줄」·P2·P3·P4a·P6~P8, 원칙 9·10·11([`philosophy.md`](../overview/philosophy.md)). 이 회차의 결정은 장부 **D2-0177**(설계 범위 안), 사람 질문은 **Q2-114**.
>
> **이 문서가 하는 일**: 세로 한 줄(법령·판례·행정규칙 → 보존 ID → 정제 → 평가 후보 → 평가 묶음 → 기준점 평가 → 학습 과제 → 혼합 → tiny CPT → 평가)에 드는 **일곱 도구 공통 규약**과 **한 줄 수용 시험**을 한곳에 둡니다. 도구별 계약은 `docs/tools/{pbench,prep,derive,mix,ckpt,cpt,eval}.md` 이고, 거기서 이 문서의 절 번호(§A1…)를 가리킵니다.
>
> **은퇴(2026-11-13, D2-0459 ④)**: 이 세로 한 줄의 레시피 사슬(holdout_ids v0 · derive_bench · holdout v0 · derive_train · tiny_* · model_smoke_*)은 다시 돌리지 않고 흐름 research 의 uses 에서 뺐다(holdout_ids v0 run 은 `project.vertical_slice = false`). 코드·단계 선언·산출물·승인 별칭은 그대로 — 학습 배선 시험은 단계 5 에서 v0.1 위에 새로 한다. 뺀 목록·이유는 `recipes/police/flows/research.yaml` 머리 주석.
>
> **목적은 배선입니다**: 타입·manifest·계보·승격·봉인·권리 차단·재현성. 품질·규모를 주장하지 않습니다. 각 도구 계약은 「세로 한 줄 몫(판 1)」과 「뒤로」를 갈라 적습니다.
>
> **상태(2026-10-23 계약 되돌림 3회차 뒤)**: 계약 판 1 — **일곱 도구 구현됨**(`tools/<도구>/`, 각 계약 문서 끝의 「구현 절/기록」), 레시피 단계 켜짐(`recipes/police/recipe.yaml`), 합성 fixture 시험은 `tests/vslice/`. **실제 원천 표본 한 줄(파일럿)은 아직 안 돎** — 데이터 다섯 단계는 사본에서 표본으로 돌았고(UX 점검 R1), GPU 다섯 단계는 train-hf 환경 준비(§A2.1) 뒤. 바뀐 결정은 §A12.1(D2-0189)·D2-0191·D2-0194.

## 목차

- [A0. 흐름과 타입 그래프](#a0-흐름과-타입-그래프)
- [A1. 패키지 꼴과 실행 규약](#a1-패키지-꼴과-실행-규약)
- [A2. workspace 와 GPU 의존](#a2-workspace-와-gpu-의존)
- [A3. 표본 실행(`--limit`)](#a3-표본-실행---limit)
- [A4. 손실 장부 공통 꼴](#a4-손실-장부-공통-꼴)
- [A5. 공통 precheck·오류](#a5-공통-precheck오류)
- [A6. 결정성·재현성](#a6-결정성재현성)
- [A7. 단위 열쇠와 묶음](#a7-단위-열쇠와-묶음)
- [A8. 토큰화 규칙(mix·cpt·eval 공용)](#a8-토큰화-규칙mixcpteval-공용)
- [A9. 권리의 흐름](#a9-권리의-흐름)
- [A10. 레시피 배선(주석 블록)](#a10-레시피-배선주석-블록)
- [A11. spine 요구](#a11-spine-요구)
- [A12. 한 줄 수용 시험(VL)](#a12-한-줄-수용-시험vl)
- [A13. 파일럿 순서(원칙 10)](#a13-파일럿-순서원칙-10)
- [A14. 이 회차의 결정·열린 결정·안건](#a14-이-회차의-결정열린-결정안건)

---

## A0. 흐름과 타입 그래프

| # | 레시피 단계 | 도구 명령 | 입력(역할: 타입) | 출력(역할: 타입) |
|---|---|---|---|---|
| 1 | `holdout_ids` | `pbench ids` (설계의 `holdout --ids-only`) | `text`: text_jsonl ×여럿(ingest law·precedent·admrul) | `id_registry`: id_registry(판 v0, purpose wiring) |
| 2 | `clean` | `prep clean` | `text`: text_jsonl, `registry`: id_registry | `clean`: clean_text_jsonl |
| 3 | `derive_bench` | `derive bench` (설계의 `--split bench`) | `clean`: clean_text_jsonl, `registry` | `candidates`: bench_candidates |
| 4 | `holdout` | `pbench holdout` | `candidates`: bench_candidates ×여럿, `registry`, (선택) `external`: qa_jsonl ×여럿 | `suite_easy`·`suite_main`: eval_suite, `blocklist`: blocklist |
| 5 | `tiny_init` | `ckpt import` (판 1 은 무작위 초기화만) | (없음 — config 의 모델 등록부) | `checkpoint`: checkpoint_hf, `tokenizer`: tokenizer_line |
| 6 | `tiny_baseline` | `eval evaluate` | `suite`: eval_suite, `model`: checkpoint_hf | `results`: eval_results |
| 7 | `derive_train` | `derive train` (설계의 `--split train`) | `clean`, `registry` | `training`: training_jsonl |
| 8 | `tiny_mix` | `mix cpt` | `corpus`: clean_text_jsonl ×여럿, `derived`: training_jsonl ×여럿, `registry`, `blocklist`, `tokenizer`: tokenizer_line | `binidx`: binidx |
| 9 | `tiny_cpt` | `cpt train` | `train`: binidx, `init`: checkpoint_hf | `final`: checkpoint_native, `trace`: train_trace |
| 10 | `tiny_track` | `eval evaluate` | `suite`: eval_suite, `model_native`: checkpoint_native | `results`: eval_results |

- **지시서 흐름과 다른 두 곳**(D2-0177 ①): ⓐ 보존 ID 선고정(1)이 정제(2)보다 **먼저** — 설계 §5.1·§8 ① 과 ingest 계약 안건(`docs/tools/ingest.md` §12.10.2 「prep: id_registry v0 를 필수 parent 로」). ⓑ 평가 후보(3)가 평가 묶음(4)보다 먼저 — 규칙 파생 과제를 만드는 집은 derive 하나이고(같은 규칙이 두 곳이 되지 않게), pbench 는 문항을 묶고·나누고·봉인 표시·차단목록만 합니다(설계 §4 pbench 행의 입력에 `bench_candidates` 가 이미 있음).
- **일곱 도구**(D2-0177 ②): 지시서의 다섯(prep·pbench·derive·cpt·eval)에 **ckpt(가져오기 — 판 1 은 무작위 초기화만)** 와 **mix(CPT 용 binidx 만)** 를 더합니다. 설계 타입 그래프에서 cpt 입력은 `binidx`(mix 산출) + `checkpoint_hf`(ckpt 산출)이고, `tokenizer_line` 은 ckpt 가 내고 mix·cpt·eval 이 같은 값을 써야 합니다(설계 §6.4). 이 몫을 cpt 안에 넣으면 ① 차단목록 적용(오염 차단의 마지막 관문)이 학습 도구로 들어가고 ② 나중에 집을 옮기며 계약을 두 번 바꿔야 해서, 「더 작아 보이는 길」이 실제로는 더 큽니다. 두 도구의 판 1 은 각각 한 명령·한 산출 꼴입니다.
- **원천 문서는 막지 않습니다**(사람 결정 D2-0125): 법령·판례·행정규칙 원문은 CPT 에 남고, 막는 것은 평가 문항·그 정답·그 문항에서 파생한 학습 기록입니다. 문서 전체를 학습에서 빼는 것은 **시점 분리 보존분**(config `holdout.recent_precedent_after` 이후 판례와 그 사건 묶음)뿐입니다. 그래서 「보존분이 새지 않음」의 시험은 ① 학습 과제에 보존 **단위**에서 나온 기록이 없음 ② CPT 데이터에 평가 문항의 질문+정답 열쇠가 없음 ③ 시점 분리 문서가 CPT 데이터에 없음 — 셋으로 나뉩니다(A12 VL-03~05).
- **행정규칙**은 판 1 에서 과제 재료가 아니고(보존 단위 없음) 정제(2) → 혼합(8)으로만 갑니다. 행정규칙 과제는 「뒤로」(조문 번호 맞히기 후보는 있음 — `work/research/2026-10-23_vslice_baseline/REPORT.md` §2.3).
- **외부 벤치**(4 의 `external`)는 ingest 어댑터가 생긴 뒤에 붙는 **조건부 갈래**입니다(A14 ③). 규칙 파생 과제만으로 한 줄은 닫힙니다.

## A0.1 이름 표 — 단계 이름 ↔ 뜻 ↔ 도구 명령 ↔ 산출물 ↔ 사용자 시나리오(D2-0194 ②)

같은 일을 부르는 이름이 여럿이라(설계 「holdout --ids-only」·명령 「pbench ids」·시나리오 「ids-only」…) 이 표를 정본으로 둡니다. 화면·명령에 쓰는 것은 **단계 이름** 열입니다.

| 단계 이름 | 뜻(한 줄) | 도구 명령 | 산출물 이름 | 사용자 시나리오의 같은 자리 · 다른 점 |
|---|---|---|---|---|
| `holdout_ids` | 평가에 쓸 단위를 학습보다 먼저 고정(보존 ID 선고정) | `pbench ids`(설계의 `holdout --ids-only`) | `id-registry-v0`(배선 판) | 2 `register` 안의 「pbench(ids-only)」 — 레시피에서는 따로 한 단계(단계 하나 = 도구 하나) |
| `clean` | 정제(괘선 표, 판정 없음 — 개인정보 가림은 하지 않음: 사람 결정 D2-0203 ③) | `prep clean` | `<원천>-clean` | 4 `clean` — 판 1 은 관련성·품질 판정을 안 함(「미판정」) |
| `derive_bench` | 보존 단위에서 규칙 파생 평가 후보 | `derive bench`(설계 `--split bench`) | `<원천>-bench-candidates` | 7 `derive` 의 평가 후보 몫 |
| `holdout` | 평가 묶음 easy·main 과 차단목록 | `pbench holdout` | `suite-easy-v0`·`suite-main-v0`·`blocklist-v0` | 5 `holdout` — 판 1 은 봉인 묶음(판정 시험)을 만들지 않음 |
| `tiny_init` | 무작위 초기화 작은 모델 + 토크나이저 라인(배선용) | `ckpt import` | `tiny-init`·`tiny-tokenizer` | 시나리오에 없음(본 모델 들이기는 6 `baseline`·11 `select` 의 ckpt) |
| `tiny_baseline` | 학습 전 작은 모델 점수(배선용) | `eval evaluate` | `baseline-tiny-main`·`baseline-tiny-easy` | 6 `baseline`(같은 크기 Instruct 닫힌 책 기준점·중단 규칙 등록 — RAG 비교는 D2-0204 로 뺌)과 **다름** |
| `derive_train` | 보존 단위 밖에서 규칙 파생 학습 과제 | `derive train`(설계 `--split train`) | `<원천>-train` | 7 `derive` 의 학습 과제 몫 |
| `tiny_mix` | 작은 학습용 토큰 데이터 조립(차단목록·보존 ID 집행) | `mix cpt` | `cpt-tiny-binidx` | 10 `mix`(비율 실험 포함)와 **다름** |
| `tiny_cpt` | 작은 모델로 짧은 학습(배선용) | `cpt train` | `cpt-tiny`·`cpt-tiny-trace` | 13 `cpt`(본 학습)와 **다름** |
| `tiny_track` | 학습 뒤 작은 모델 점수(배선용) | `eval evaluate` | `track-tiny-main`·`track-tiny-easy` | 설계 §5.2 `track`(중간 체크포인트 평가)의 배선판 |

- 이 문서와 도구 계약에서 「tiny CPT」·「작은 학습」은 `tiny_cpt` 단계, 「학습 뒤 평가」는 `tiny_track` 단계를 뜻합니다.
- 이름을 바꾼 것(D2-0194 ②, 산출물이 아직 없을 때): `derive` → `derive_train`(`derive_bench` 와 짝), `model_init`·`baseline`·`mix`·`cpt`·`track` → `tiny_` 접두. 산출물 이름은 그대로입니다.

## A1. 패키지 꼴과 실행 규약

모든 도구가 같은 꼴입니다(본보기 `tools/ingest`, stub `packages/pmodel-testing/stubs/stub-b`).

```
tools/<도구>/
  pyproject.toml            # name = "pmodel-<도구>", version = tool.toml [tool].version, 의존은 A2
  README.md
  tool.toml                 # 각 계약 문서의 「tool.toml 초안」 — 패키지와 함께 한 번에 만듦
  src/pmodel_<도구>/
    __init__.py  __main__.py  cli.py  params.py  checks.py  errors.py  meaning.py  toolspec.py
    _vendor/manifest.py  _vendor/keyindex.py     # spine.md §3 사본 규약(머리 두 줄)
    _vendor/access.py                            # eval 만(봉인 토큰 확인 — spine.md §5.7)
  tests/
```

- `CONTRACT_VERSION = 1`(모듈 최상위 상수, tool.toml `contract_version` 과 같음 — 계약 시험).
- 모든 `.py` 첫 5줄 안에 `# SPDX-License-Identifier: Apache-2.0`(CI `check_license_header`), 파일 이름 ASCII, ruff 통과(`PLC0415` 은 엔진 지연 import 줄만 noqa — A2).
- `[run] protocol = 1`: spine 이 띄움 — `python -m pmodel_<도구> <명령> --params <attempt>/params.json --out <output_dir> --run-dir <run_dir> [--corpus-dir …] [--precheck-only]`(spine.md §5.4). 도구 단독 실행은 `--params <파일>` 로 같은 꼴.
- `status.json`(표본이면 `status.sample.json`)을 run 디렉터리에 씀: `{state, error_type, exit_code, <역할>: "<도구>/<이름>/<id12>", cached{역할: bool}, seconds, failures?, traceback?}`.
- 산출물 쓰기는 `_vendor/manifest.py` 의 `ArtifactWriter`(tmp → manifest 마지막 → rename), 캐시는 `_vendor/keyindex.py` 의 `lookup`/`record`, resolved_config·run_context 는 같은 모듈 함수.
- `--precheck-only` 실행은 status.json 을 쓰지 않는 대신(spine.md §5.4), 실패하면 `<run_dir>/precheck.json = {error_type, exit_code, failures}` 를 씀(성공이면 쓰지 않음) — spine 이 그 오류 종류로 화면을 분류하고(사전 점검의 environment 실패 → 끝 코드 3. **전체 실행에서 난 환경 범주 실패는 끝 코드 6 유지** — 3 은 사전 점검 실패만, spine.md §5.11.4, D2-0195 ①) status·show 에 오류 이름과 recovery 첫 문장을 남기게(D2-0194 ⑦, UX 점검 R1 [2]). 완료 판정에는 쓰지 않는 파일.
- 개발용 명령 `dev_commands = ["postcheck", "toolspec"]`: `postcheck <산출물 디렉터리>`(기존 산출물 단독 재검사), `toolspec [--check|--write]`([parameters] 생성·대조).
- `[parameters]` 는 pydantic(`extra="forbid"`, `frozen=True`, 중첩도 forbid)에서 생성 — 계약 문서의 파라미터 표가 모델의 문안입니다. 기본값은 모델에만.
- `[errors].<이름>.recovery` 사본은 `errors.py`(대조 시험 — ingest `test_dev_errors_match_declaration` 꼴), `[measures]` 줄 주석 사본은 `meaning.py` → `logs/measures_meaning.json`.
- 도구는 config·sources.toml 을 읽지 않습니다(설계 §2.3 규칙 2). 값은 spine 이 params 로 넘깁니다.

## A2. workspace 와 GPU 의존

- **일곱 도구 모두 uv workspace 멤버**입니다(루트 `pyproject.toml` `[tool.uv.workspace].members` 에 `tools/<도구>` — 계약 시험 `test_tools_are_workspace_members`). 그래서 각 도구 `pyproject.toml` 의 `dependencies` 는 **workspace 환경(파이썬 3.14, torch 없음)에서 설치되는 가벼운 것만** 적습니다: `pydantic>=2.6,<3`, `zstandard>=0.22`, 그리고 mix 만 `tokenizers==0.23.2`(train-hf 이미지와 **같은 판** — A8). torch·transformers·safetensors·accelerate·huggingface-hub 는 **도구 pyproject 에 적지 않습니다**(선택 의존 extras 로도 두지 않음 — `uv lock` 이 extras 까지 풀어 3.14 용 torch 휠을 찾다 오프라인에서 실패하므로).
- **GPU 환경의 정본은 이미지 프로젝트** `containers/train-hf/{pyproject.toml, uv.lock, requirements.lock.txt}`(설계 §11)이고 실제 환경은 `envs/train-hf`. ckpt·cpt·eval 은 그 인터프리터로 돌고(spine 요구 S3), 도구 src 는 spine 이 `PYTHONPATH` 앞에 붙입니다. **구현 몫**: `containers/train-hf` lock 에 `zstandard`(uv 캐시에 0.25.0 — 조율자 확인)를 더함 — 산출물 샤드 `.jsonl.zst` 를 읽으려면 필요.
- **지연 import**: ckpt·cpt·eval 의 `cli`·`checks`·`params`·`toolspec` 모듈은 torch 없이 import 되어야 합니다(계약 시험 `test_declared_entrypoints_importable`·`test_parameters_match_params_model` 이 workspace 환경에서 돎). 무거운 import 는 엔진 모듈(`pmodel_<도구>/engines/hf.py`) **함수 안에서만** 하고 `# noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)` 를 붙입니다. precheck `env.engine_present` 가 `importlib.util.find_spec` 와 판 대조로 「이 인터프리터에 엔진이 없음」을 실행 전에 알립니다(오류 `engine_missing` — recovery: 「train-hf 환경 인터프리터로 돌립니다(pmodel.toml `[images]`, docs/design/vertical-slice.md §A11 S3)」).
- 엔진 판 대조값(torch 2.13.0·transformers 5.19.0·tokenizers 0.23.2·safetensors 0.8.0·accelerate 1.15.0·huggingface-hub 1.33.0)은 도구 상수가 아니라 **이미지 lock 에서 읽은 값**과 대조합니다 — 도구 상수 `ENGINE_PINS` 는 lock 의 사본이고 대조 시험(구현 몫)을 둡니다. manifest `producer.engine_versions` 에 실제 판을 적습니다.

## A2.1 GPU 단계 준비 — train-hf 환경 만드는 법(D2-0194 ①, UX 점검 R1 [1]·[12])

`tiny_init`·`tiny_baseline`·`tiny_cpt`·`tiny_track`(ckpt·cpt·eval)을 돌릴 기계에서 한 번. 순서대로:

1. **파이썬 3.12**(train-hf 이미지의 고정 판 — `containers/train-hf/pyproject.toml` 의 requires-python)를 `envs/_python/` 에 둠.
2. **train-hf 환경 동기화**: `envs/train-hf/` 를 `containers/train-hf/uv.lock` 그대로 만듦(오프라인 — uv 캐시). 1·2 를 한 번에 하는 저장소 스크립트 **`scripts/setup/train_hf_env.sh`**(구현 C 가 만듦 — extract-gpu 의 `scripts/research/2026-10-23_mineru_setup/setup_env.sh` 꼴, 끝에 아래 4 의 확인을 돌림). ★ 지금 lock 에는 zstandard 가 있으나 이 디스크에 파이썬 3.12 용 휠이 없어 **사람 승인(휠 1개 내려받기) 대기**(D2-0188 ③) — 그 전에는 2 가 끝나도 4 가 실패.
3. **pmodel.toml** 에 `[images."pmodel/train-hf"]` 와 `python = "envs/train-hf/bin/python"` 두 줄(예시 `pmodel.toml.example` 의 주석을 풂). 없으면 spine 이 ckpt·cpt·eval 을 torch 없는 인터프리터로 띄워 `engine_missing`.
4. **확인**: `envs/train-hf/bin/python -I -c "import torch, transformers, tokenizers, safetensors, zstandard; print(torch.cuda.is_available())"` 가 `True` → `pmodel run tiny_init --precheck-only` 가 통과.
5. **토크나이저 파일 전제**: `tiny_init` 은 HF 캐시에 이미 있는 스냅숏(config `base_model.models.tiny-wiring.tokenizer` 의 repo·revision)의 토크나이저 파일만 읽음(가중치 아님). 깨끗한 기계에는 그 스냅숏이 없으므로 네트워크 단계에서 받아 두어야 함 — **받는 길(명령·번들)은 아직 정하지 않음**(조율자·researcher 몫, 모델 조달 단계 `fetch_models` 는 아직 없음). 이 기계에는 있음(㉠ 2026-10-23).

`engine_missing` 의 recovery 문안(ckpt·cpt·eval 공통 — 구현 C 가 tool.toml·errors.py 에): 「GPU 단계 환경(train-hf)이 없거나 지금 인터프리터가 그 환경이 아닙니다. docs/design/vertical-slice.md §A2.1 순서대로 — scripts/setup/train_hf_env.sh 를 돌리고, pmodel.toml 에 [images."pmodel/train-hf"] 줄을 켠 뒤, 같은 명령을 --precheck-only 로 다시 돌립니다」.

## A3. 표본 실행(`--limit`)

설계 §2.3 규칙 9·§11 의 「레코드 단위 도구는 `--limit <N>`」. ckpt 를 뺀 여섯 도구가 `limit` 파라미터(정수 ≥ 1 \| null)를 받고 `sample` 은 받지 않습니다(`--sample` → spine `sample_not_supported`). 뜻은 도구마다 아래 하나입니다.

| 도구 | `limit = N` 의 뜻 |
|---|---|
| pbench ids | 입력마다 **단위**(법령 = 법령키, 판례 = 판례정보일련번호 — A7) 를 `sha256("sample:" + 단위 열쇠)` 오름차순 앞 N 개 + **보존 바닥 규칙**(아래) |
| prep | 입력 문서 가운데 parent id_registry 의 표본 단위에 속한 문서 ∪ 단위 열쇠 해시 순 앞 N 단위의 문서(A7 단위로 문서를 묶어 고름) |
| derive | 입력이 표본이면 **전부**(다시 고르지 않음). 입력이 전체면 단위 해시 순 앞 N 단위 |
| pbench holdout | 입력이 표본이면 전부. 전체면 과제마다 문항 묶음 해시 순 앞 N 묶음 |
| mix | 입력이 표본이면 전부. 전체면 입력마다 문서 해시 순 앞 N |
| ckpt import | 입력이 없어 표본의 뜻이 없음 — `limit` 을 받지 않음(표본 사슬의 하류는 ckpt 전체 산출물을 입력으로 씀 — 전체 산출물은 표본 실행의 입력이 될 수 있음) |
| cpt | 최대 옵티마이저 스텝 N(같은 설정의 앞 N 스텝) |
| eval | 문항 id 순 앞 N 문항 |

- **보존 바닥 규칙**(data-engineer 사실표 §5 의 지적 — 표본이 작으면 보존 단위가 0 이 될 수 있음): pbench ids 의 표본에서, 판 1 의 보존 규칙(pbench.md §3)마다 그 규칙에 걸리는 단위가 표본에 하나도 없으면 **전체 입력에서 그 규칙에 걸리는 단위 중 `sha256("sample:"+열쇠)` 가 가장 작은 하나**를 표본에 더합니다. **묶음 닫기 갈래도 바닥에 셈**: 표본에 `group_closure` 단위가 없으면 단위 둘 이상인 묶음을 가진 시점 분리 단위 중 해시가 가장 작은 하나와 그 묶음 전체를 더함(D2-0189 ⑦). 그래서 표본 사슬이 모든 분기(시점 분리·항목 표집·경찰 소관·묶음 닫기)를 한 번씩 지납니다. 더한 수는 `pbench.sample.floor_added` 에 셉니다.
- 표본 산출물은 승격되지 않고 전체 실행의 입력이 되지 않으며(`manifest.is_sample_artifact`, 오류 `input_is_sample`), 표본 실행의 입력은 됩니다. 표본 사슬의 해석은 spine 요구 **S1**(A11).
- ckpt 를 뺀 여섯 도구가 `<도구>.sample`(`{limit, units_in, units_taken, floor_added?}`)·`<도구>.extrapolated_full`·`<도구>.wall_seconds`·`<도구>.peak_rss_mb` 를 냅니다(null = 표본 실행이 아님 — spine.md §4 R7 의 이름 규약).
- **외삽 꼴 하나**(D2-0194 ③, UX 점검 R1 [10] — 도구마다 꼴이 달랐고 메모리를 선형으로 키워 536 GB 같은 값이 나옴): `<도구>.extrapolated_full = {basis: {by: "<표본을 고른 단위의 이름 — 위 표의 단위(법령키·판례정보일련번호·후보 묶음·문서·스텝·문항). 장부 단위와 다를 수 있음>", ratio: <그 단위의 전체 수 ÷ 표본 수>, inherited: <bool>}, wall_seconds, peak_rss_mb, memory_rule: "streaming"|"holds_units", base_rss_mb}`.
  - 시간 = 표본 시간 × ratio(선형 — 시간에만). cpt 는 스스로 고른 비율이면 「고정 몫(기동·적재·저장) + 첫 스텝 + 나머지 스텝 ÷ 측정한 초당 스텝」, 비율을 이어받으면 단순 비례(D2-0195 ⑤).
  - **메모리는 선형으로 키우지 않음**: `streaming`(입력을 흘려 읽는 도구 — prep·derive·mix·cpt·eval) = 표본 peak 그대로. `holds_units`(단위 전부를 메모리에 두는 도구 — pbench ids 의 묶음 그래프·pbench holdout) = `base_rss_mb + (표본 peak − base_rss_mb) × ratio`. `base_rss_mb` = 입력을 읽기 전 프로세스 메모리(파이썬·의존 import 몫). 도구마다 어느 규칙인지는 그 계약의 measures 절이 정함(판 1: pbench 둘 = holds_units, 나머지 = streaming).
  - **하류 단계**(입력이 표본이라 스스로 고른 비율이 1.0): 비율을 상류 표본 산출물의 `<상류 도구>.extrapolated_full.basis.ratio` 에서 이어받고 `inherited = true`(입력이 여럿이면 가장 큰 값). 상류에 그 값이 없으면 `extrapolated_full = null` 이고 `<도구>.sample.no_extrapolation = "<사유>"`.
- **동결 구현의 실제 셈**(판 1 정본 — 감사 R2 I13 대로 문안을 구현에 맞춤, D2-0197 ①; 위 「`by` = 표본을 고른 단위」는 이 표로 읽음). `by` 는 그 도구 **장부 단위**의 이름이고, `ratio` 는 아래 「ratio 의 셈」 칸의 단위로 셈 — 두 칸이 다를 수 있으므로 화면의 「by: 문서 · ratio: 2.5」를 「문서 2.5배」로 읽지 않음(판 2 에서 by 를 ratio 의 단위로 맞춤 — §A14.1 V2-04).

  | 도구 | `basis.by`(장부 단위) | ratio 의 셈 | `sample.units_*` 의 셈 |
  |---|---|---|---|
  | pbench ids | 문서 | 단위(법령키·판례정보일련번호 — 판 1 은 고르지 않는 행정규칙 단위도 셈) | 단위 |
  | pbench holdout | 문항 | 후보 묶음 | 후보 묶음 |
  | prep | 문서 | 문서 | 문서(고른 단위 수는 `select_units_in`·`select_units_taken`) |
  | derive | 후보 항목 | 단위 | 단위 |
  | mix | 문서 | 문서 | 문서 |
  | cpt | 토큰 | 스텝 | 스텝 |
  | eval | 문항 | 문항 | 문항 |
- **외삽 판 2 — 고정 몫 공통 셈**(2026-10-25, D2-0231 — V2-03·V2-04. 판 1 의 「시간 = 표본 시간 × ratio」를 고침. 정본 구현의 처음은 pbench 판 2(pbench.md §10), 각 도구의 값은 `docs/tools/{prep §16, derive §14.2, mix §13.2, eval §13}`; cpt 는 D2-0195 ⑤ 꼴이라 그대로):
  - **꼴**: `<도구>.extrapolated_full = {basis, wall_seconds, peak_rss_mb, memory_rule, base_rss_mb, fixed_seconds?, fixed_rss_mb?}` — 새 키는 이 둘뿐(고정 몫을 잰 도구만 둠, 다른 키를 더하지 않음).
  - **셈**: `wall_seconds = max(표본 시간, fixed_seconds + (표본 시간 − fixed_seconds) × ratio)`. 메모리: `streaming` 은 표본 peak 그대로(`fixed_rss_mb` 는 기록만), `holds_units` 는 `fixed_rss_mb + (표본 peak − fixed_rss_mb) × ratio`(판 1 과 같음 — pbench 둘). 고정 몫을 안 넘기면 판 1 셈 그대로.
  - **`fixed_seconds` 의 시작 시각**: 모든 도구가 `<도구>.wall_seconds` 와 같은 t0 — 도구 `main()` 첫 줄의 단조 시계(`time.monotonic()`). 끝은 도구마다 「표본 크기와 무관한 일의 끝」: ids·holdout = 표본을 고른 직후, prep = 입력 읽기 세 곳(R1·R2·R3) 끝, derive = 입력 읽기 직전(이어받은 실행)·표본 고른 직후, mix = 첫 입력 문서 읽기 직전 + 사후 검사 `mix.retokenize`, eval = `S.score` 직전.
  - **입력 읽기의 자리**: 입력이 **표본이 아니면**(스스로 고르는 실행) 입력 전체를 읽는 일은 고정 몫. 입력이 **표본이면**(`inherited = true`) 입력 읽기는 표본 크기에 비례하므로 고정에서 뺌(통제 입력 — registry·blocklist·모델·토크나이저 — 은 크기가 표본과 무관하므로 어느 쪽이든 고정).
  - **`basis.by` = ratio 가 세는 단위**(V2-04): 스스로 고른 비율이면 그 도구가 고르는 단위(표의 「ratio 의 셈」 칸 — ids `"단위"`, holdout `"후보 묶음"`, prep·mix `"문서"`, derive `"단위"`, eval `"문항"`), **이어받은 비율이면 상류의 `by`**(여럿이면 최대 비율을 낸 입력의 것) — 이어받은 ratio 는 상류 단위의 비율이므로 이름도 같이 옴. 위 동결 구현 표의 `by` 열은 판 2 구현이 들어가면 「스스로 고른 비율」일 때만 맞는 열이 됨.
  - **재기록 금지**: `fixed_seconds`·`fixed_rss_mb` 는 measures 안에만 있고 params·resolved_config·manifest 본문·`derivation_key`·`run_key` 에 들어가지 않음(D2-0229 — 정체성에 측정·시험 값을 넣지 않음).
  - **알려진 한계(이 회차에 고치지 않음)**: ① derive·eval 의 `wall_seconds` 는 사후 검사 앞까지(사후 검사의 다시 짓기·다시 채점이 안 셈 — prep·mix 는 사후 검사 뒤라 포함) ② `streaming` 인 prep·mix 의 실제 메모리가 입력·문서 수에 따라 늘어 외삽 메모리가 작게 나올 수 있음(mix 실측 ㉡ 문서 1,766 → 20,804 → 86,726 개에서 777 → 3,759 → 6,090 MB) ③ V2-02(비율 곱하기)·표본이 너무 작아 기울기를 믿을 수 없는 문제(eval 은 20~31 문항) ④ 전체 규모 사전 점검(`pmodel` 의 외삽 초과 알림)이 읽는 값은 이 새 `wall_seconds` — spine 은 셈하지 않고 도구가 쓴 값을 그대로 읽음(SC-11).
- **`--limit N` 은 입력마다 N 단위**(위 표의 뜻 — 여러 입력을 받는 pbench ids·mix 는 입력 하나하나에서 N, 단위가 아닌 종류의 문서(판 1 의 행정규칙은 pbench ids 에서 `not_a_unit_kind`)는 고르지 않음). spine 의 **알림**이 이 뜻을 도구 선언의 `limit` 설명에서 그대로 보임(`--limit` 도움말은 모든 단계에 같은 일반 뜻 — 도구마다의 뜻은 이 표, D2-0195 ③). 알림이 권하는 `--limit 1` 은 「끝까지 지나가는지」만 보는 최솟값이고, 파일럿 권장값은 §A13 의 50. cpt·eval 은 `<도구>.peak_gpu_mb` 도. 그리고 시험 손잡이 env 를 읽는 도구는 모두(`PMODEL_<도구>_BREAK`·`PMODEL_EVAL_ENGINE`) `<도구>.test_knobs`(§A6) 를 [measures] 에 둠.

## A4. 손실 장부 공통 꼴

`<도구>.ledger = {in, out, dropped{<사유>: n}, by_input{<역할>[<i>]: {in, out, dropped{…}}}}` — 보존식 `in = out + Σ dropped`(입력마다·전체). 검사 이름 `<도구>.ledger_closure`(사유 이름은 도구마다 닫힌 목록 — 각 계약 §「measures」). 일곱 도구 모두(cpt·eval 포함 — D2-0191 ③) 그 산출물 postcheck 에 둠. 단위는 도구마다 다르고, **각 도구의 `<도구>.ledger` 뜻 문구(`logs/measures_meaning.json`·tool.toml `[measures]` 줄 주석)는 「단위 = <말>」로 시작**합니다(D2-0194 ④). 단위: pbench ids = 문서(입력 문서가 보존 단위에 들었나·고르지 않았나·단위가 아닌 종류인가, pbench.md §8 — 보존 단위 수는 `pbench.units` 에 따로), prep = 문서, derive = 후보 항목, pbench holdout = 문항, mix = 문서·토큰 둘 다, cpt = 토큰, eval = 문항, ckpt = 장부 없음(입력이 없음)). 이 장부들이 원천 × 단계 수지의 고리이고, `budget_ledger` 타입(placeholder)은 판 2 이후 이것들을 모읍니다.

## A5. 공통 precheck·오류

각 도구의 `[precheck].items` 는 아래 공통 항목 + 도구 고유 항목입니다(설계 §2.4 ①~⑧ — 입력·간선·권리·철회·환경·출력 자리).

| 항목 | 내용 | 오류 |
|---|---|---|
| `params.outdated` | 없어진·바뀐 키 거부(spine `outdated.toml` 규칙 — 도구 단독 실행에서도) | `param_invalid` |
| `params.schema` | pydantic 검증 | `param_invalid` |
| `params.implemented` | enum 값이 이 판에서 구현된 값(`[parameters].<키>.implemented`) | `param_value_not_implemented` |
| `inputs.manifest` | 입력마다 manifest 가 읽히고 type 이 선언과 같고 content_id 가 파라미터와 같음 | `input_missing` |
| `inputs.not_sample` | 이 실행이 표본이 아니면 표본 입력 거부(spine 공용 판정) | `input_is_sample` |
| `inputs.boundary_recheck` | 입력마다 types 경계 검사(checks ∪ requires) 전수 | `input_invalid` |
| `upstream.revoked` | 입력과 그 조상에 철회 사건 없음(spine 해석 ④ 와 같은 규칙) | `upstream_revoked` |
| `rights.<행위>_allowed` | 그 입력의 `rights[<행위>]` ≠ deny(계약 문서의 [[consumes]].action) | `rights_action_denied` |
| `output.dir_writable` | 출력에 `_tmp-<uuid>` 를 만들 수 있음 | `output_not_writable` |
| `output.by_key` | 같은 derivation_key 의 완성본이 있으면 재사용(재해시 검증 뒤), partial 이 있으면 재개 | `artifact_check_failed` |

공통 오류(문구 = 무엇이/왜/어떻게, 끝 코드 precheck 2·실행 1): `param_invalid`(config)·`param_value_not_implemented`(config)·`input_missing`(input)·`input_is_sample`(input — 문구는 stub-b·ingest §12.4 와 같은 꼴이되, 「표본으로 끝까지 시험하려면 이 명령에도 같은 옵션을」의 옵션 이름은 **그 도구가 받는 표본 옵션**(세로 한 줄 여섯 도구는 `--limit <N>`, `--sample` 이 아님)으로 적음. spine `manifest.py` 의 공용 문구는 바꾸지 않음(바꾸면 도구 사본·ingest 소스 digest 가 바뀜) — 도구 tool.toml·errors.py 의 recovery 와 spine 화면이 고침, D2-0191 ①)·`input_invalid`(input)·`upstream_revoked`(input)·`rights_action_denied`(rights)·`output_not_writable`(environment)·`disk_full`(resource)·`artifact_check_failed`(contract)·`postcheck_failed`(contract, 1)·`internal_error`(bug, 1). GPU 도구는 `engine_missing`(environment)·`gpu_unavailable`(environment)·`gpu_memory_insufficient`(resource)도. 공통 postcheck 셋 `artifact.measures_present`·`artifact.resolved_config`·`artifact.files_listed` 은 모든 산출물에.

**recovery 문구 규약**(D2-0194 ⑤, UX 점검 R1 [14] — 일곱 도구가 같은 꼴):
- `input_is_sample`: 「입력 `<이름>` 은 표본 실행(`--limit`)으로 만든 것이라 전체 실행의 입력이 될 수 없습니다. **앞 단계**를 `--limit` 없이 다시 돌려 전체 산출물을 만든 뒤 이 명령을 다시 돌립니다. 표본으로 끝까지 시험하려면 이 명령에도 `--limit <N>` 을 붙입니다」(「원천 단계」·「그 앞 단계」 같은 갈래 없이 「앞 단계」 하나).
- `param_value_not_implemented`: 「<키> = <값> 은 이 판에서 구현되지 않았습니다(구현된 값: …). 그 값이 온 곳(`logs/run_context.json` 의 origin — config.yaml·config.local.yaml·recipe.yaml 가운데 하나)에서 구현된 값으로 바꿉니다. config.yaml 의 추천값을 바꾸지 말고 config.local.yaml 에 적습니다」.
- 기준값을 바꾸라는 문구(예 cpt `gpu_memory_insufficient`·`oom`)는 언제나 「config.local.yaml 에 `<config 점 경로>: <값>`」 꼴(사용자 시나리오 0단계 규칙 — config.yaml 은 추천값).
- eval `sealed_access_denied`: 「봉인 평가 문항(판정 시험)은 spine 이 판정 단계에서만 엽니다 — 그 단계를 `pmodel run <단계> --open-sealed <결정 번호>` 로 돌리고, 결정 번호는 `pmodel decide` 의 봉인 열기 항목이 만듭니다. 세로 한 줄(판 1)에는 봉인 단계가 없으므로 이 오류가 나면 입력 묶음이 잘못 이어진 것입니다 — `pmodel show <입력>` 으로 tier 를 확인합니다」.
- 환경 문제의 recovery 는 그 환경을 만드는 절을 가리킴(`engine_missing` → §A2.1, 문안은 거기), 목록에 빠진 의존이 없게(ckpt 의 목록에도 zstandard).

## A6. 결정성·재현성

- **정렬**: 모든 레코드 줄 순서 = id 코드포인트 오름차순(types 공통 규약), 샤드 경계 = 순서 + 도구 상수. 집합을 고르거나 섞을 때는 `random` 대신 **`sha256(<용도 접두>:<시드>:<열쇠>)` 오름차순**(접두가 다르면 서로 독립 — 같은 열쇠가 표본·보존·보기 섞기에서 같은 순위로 엮이지 않게). 시드는 파라미터(resolved_config 에 남음).
- **산출물 안에 시각·호스트·절대경로 없음**(`<도구>.no_absolute_paths` 를 각 도구 postcheck 에 — hwp2md 선례). 
- **데이터 도구(pbench·prep·derive·mix·ckpt)**: `determinism = "deterministic"`, `seeded = false`(시드는 명시 파라미터) — 같은 입력·파라미터·소스 → 같은 content_id(재현성 시험 VL-07).
- **GPU 도구(cpt·eval)**: `determinism = "nondeterministic"`, `seeded = true` — 다른 GPU·드라이버·라이브러리 판에서는 비트가 갈릴 수 있으므로 선언은 비결정입니다. 그러나 **같은 기계·같은 이미지에서는 결정 조건을 지켜 content_id 가 같아야** 합니다(수용 시험 VL-07 이 요구). 결정 조건(조율자 실측 — `work/research/2026-10-23_vslice_env/probe_{sdpa,nodet}/compare.json`, 스크립트 `scripts/research/2026-10-23_vslice/env_probe_train.py` 를 직접 확인): ① `CUBLAS_WORKSPACE_CONFIG=:4096:8` 을 **torch import 전에** 프로세스 env 에(도구 `__main__` 첫 줄) ② `torch.use_deterministic_algorithms(True)` ③ `torch.backends.cudnn.deterministic = True`·`benchmark = False` ④ 시드(`torch.manual_seed`·`cuda.manual_seed_all`)와 데이터 순서 고정(A6 정렬 규칙) ⑤ 단일 GPU·고정 배치(분산 감축 순서가 갈리지 않게). 이 조건은 파라미터가 아니라 **도구가 언제나 켜는 고정 규칙**이고, 켰다는 사실을 `<도구>.determinism = {flags…, ok: true}` measure 로 남깁니다(끄는 손잡이를 두지 않음 — 음성 대조는 시험용 env `PMODEL_<도구>_BREAK=nondeterministic` 으로만, stub 선례). 비용은 약 8%(같은 실측).
- ckpt 의 무작위 초기화는 **CPU 에서** 시드로 만들고 safetensors 로 씀(GPU 를 쓰지 않음 — 같은 시드 → 같은 바이트).
- **시험 손잡이**: 음성 대조·시험 전용 env 는 `PMODEL_<도구>_BREAK=<이름>`(stub 선례)과 eval 의 `PMODEL_EVAL_ENGINE=fake`(CPU 가짜 엔진 — 등록 엔진 표의 `fake`, 로짓을 토큰 id 의 sha256 에서 결정적으로 만듦, torch 없이 돎 — EV-02) 둘뿐. 파라미터가 아니라 정체성 밖이지만, 켜진 실행은 measure `<도구>.test_knobs = {<env 이름>: <값>}`(꺼져 있으면 null)를 남기고 spine 이 그 산출물의 승격·하류 해석을 거부(S6). 제품 실행 경로에서 이 env 를 읽는 곳은 손잡이 하나당 한 자리.

## A7. 단위 열쇠와 묶음

data-engineer 사실표(`work/research/2026-10-23_vslice_baseline/REPORT.md` §3 — 수치는 그 표를 직접 확인)가 잰 키를 씁니다.

| 원천 | 단위(표본·문서 묶음) | 문서 id | 묶음 키(config `holdout.regroup_unit` 의 판 1 해석) |
|---|---|---|---|
| 법령 | 법령키(본문·부칙·별표 문서가 같은 법령키) | ingest id | `doc_id` = 법령키 · `context_hash` = ingest `metadata.triage.dup_group`(제목 줄 뺀 본문 해시 — 별표 사본이 서로 다른 법령에 걸침) |
| 판례 | 판례정보일련번호(문서 하나) | ingest id | `doc_id` · `case_key` = **법원명 + 정규화 사건번호**(사건번호만으로는 키가 아님 — 같은 번호 다른 법원) + 원심판결(법원 일치일 때만)·연관판결로 잇는 연결 · `context_hash` = dup_group |
| 행정규칙 | 행정규칙일련번호 | ingest id | (판 1 에 보존 단위 없음 — 정제·혼합만) |

- **항목 열쇠**(`item_key`, 문서 안 위치 — id_registry `kind = item`): 조문 = 헤딩의 조 표기 그대로 정규화한 `제<N>조` / `제<N>조의<M>`(공백 제거), 판시사항 항목 = `판시사항#<k>`(k = 분절 순서, 1 부터 — derive.md §3.2). 항목 열쇠는 문서 id 와 짝(`item:<doc_id>#<item_key>`)으로만 뜻이 있습니다.
- `question_near_dup` 는 QA 입력이 있을 때의 키라 판 1(QA 입력 없음)에서는 해당 없음 — QA 입력을 주면 `param_value_not_implemented`(뒤로).
- 같은 묶음(연결 성분)의 단위는 언제나 같은 쪽(types `group.closed`). 묶음을 잇는 일에 본문 해시·원심 구간을 읽지만, **보존 쪽으로 「고르는」 규칙은 메타데이터와 구조(헤딩)만** 씁니다(설계 §4 pbench 행 「선택은 메타데이터로만」).

## A8. 토큰화 규칙(mix·cpt·eval 공용)

- 토크나이저는 `tokenizer_line` 산출물의 `tokenizer/tokenizer.json` 을 **`tokenizers.Tokenizer.from_file`** 로 읽어 `encode(text, add_special_tokens=False)` 합니다(transformers 의 AutoTokenizer 를 쓰지 않음 — 두 길의 특수 토큰 처리가 달라질 수 있음). 문서 끝에는 `tokenizer-audit.json` 의 **`doc_sep_id`**(문서 구분 토큰 — config 등록부 `tokenizer.doc_sep_token`, Qwen 계열은 `<|endoftext|>`) 를 하나 붙입니다(binidx 요구 `binidx.eos_terminated` 의 「EOS」 = 이 토큰. D2-0189 ⑩ — 대화 끝 토큰 `eos_id`(`<|im_end|>`)는 지시 대화의 턴 끝이라 사전학습 문서 구분에 쓰지 않음; 두 id 를 audit 에 따로 둠).
- 라이브러리 판은 `tokenizers==0.23.2` 로 세 도구가 같아야 하고(mix = workspace, cpt·eval = train-hf), 각 도구 precheck `tokenizer.probes_match` 가 audit 의 probe 문자열을 다시 인코딩해 `ids_sha256` 이 같은지 봅니다 — 판이 갈려도 실행 전에 막힘.
- 입력마다 `tokenizer_line` 이 같아야 함(mix 출력 binidx 의 `blend.json.tokenizer_line` = cpt `init` 의 `tokenizer_line` = eval `model` 의 `tokenizer_line`) — 짝 비교는 **cpt 하나**가 함(precheck `edges.tokenizer_line`: binidx 의 line = init 의 line, 설계 §6.4 「바꾸면 실행 전에 막음」). mix·eval 은 비교할 짝이 없어 입력 산출물 자체의 line 을 재계산해 봄(`tokenizer.line_recomputes`·`checkpoint.tokenizer_line_matches`·`binidx.tokenizer_line` 의 입력 경계 검사 — D2-0191 ④).
- 문자당 토큰 실측(본문 약 0.55~0.58, 별표 약 0.31~0.33)은 사실표 §6 — 외삽(A3)의 바탕으로만 쓰고 도구 상수로 두지 않습니다.

## A9. 권리의 흐름

| 소비 | 행위(`[[consumes]].action`) | carries_rights |
|---|---|---|
| pbench ids ← text | (없음 — ID·열쇠만 씀) | false |
| prep ← text | `store` | true |
| prep·derive·pbench·mix ← registry / mix ← blocklist / mix ← tokenizer | (없음) | false(제어 parent — D2-0039) |
| derive bench ← clean | `evaluate` | true |
| derive train ← clean | `train` | true |
| pbench holdout ← candidates·external | `evaluate` | true |
| mix ← corpus·derived | `train` | true |
| cpt ← train(binidx) | `train` | true |
| cpt ← init | (없음) | true |
| eval ← suite | `evaluate` | true — **설계 §6.2 주석의 「eval_suite 는 제어 parent(false)」와 다름**(D2-0177 ⑪): 그 주석은 학습·혼합 도구가 평가 묶음을 차단 용도로 받을 때의 이야기이고, eval 결과는 렌더한 문항 문자열을 담으므로 문항의 권리(예: 외부 벤치 distribute = deny)가 내려가야 함 — stub-b 선례와 같음 |
| eval ← model·model_native | (없음) | true |

- 무작위 초기화 체크포인트(ckpt 판 1)의 rights 는 **행위 10개 모두 allow** — 담긴 원천 내용이 없고(가중치는 시드 난수), 토크나이저 파일은 Apache-2.0(재배포·수정 허용, 고지 의무 — 도구가 스냅숏의 `LICENSE` 를 `tokenizer/LICENSE` 로 함께 둠). 하류 권리는 데이터 parent 의 최솟값으로 내려갑니다(예: 법령 `release_weights = deny` → cpt 산출물 deny). 사전학습 가중치 가져오기(뒤로)는 모델 원천의 권리 자리가 먼저 필요합니다(ckpt.md §9).
- 「권리 deny 상류 차단」은 두 겹: spine 이 `action` 이 선언된 입력을 실행 전에 보고(spine.md §5.8 `purpose_problems` — deny 면 목적과 무관하게 막음), 도구 precheck `rights.<행위>_allowed` 가 단독 실행에서도 같은 판단(VL-06).

## A10. 레시피 배선(주석 블록)

`recipes/police/recipe.yaml` 끝의 블록 「세로 한 줄」이 배선 계약입니다(처음에는 도구가 없어 주석이었고, 일곱 도구가 생겨 계약 되돌림 1회차에 켬 — D2-0189). 단계 이름은 §A0.1. 값은 config 키만 가리킵니다 — 배선용 tiny 값은 `base_model.models.tiny-wiring`·`cpt.tiny_wiring`(둘 다 「사람 결정 값이 아님」 주석).

- **tiny_init(ckpt)은 표본이 없음**(입력이 없음) — 표본 사슬 전에 전체로 한 번 돌리고 사람이 승인합니다(무작위 초기화라 데이터·권리 판단이 없는 승인). 표본 사슬의 baseline·cpt·track 은 그 승인 판을 씀(S1 ② — 별칭).
- 입력 참조는 `@approved`(사람 승인) — 판 1 에는 이 단계들의 blocking 게이트가 없어 결과가 `pmodel decide` 의 「승인」으로 올라갑니다(설계 §5.3). 게이트(예: 「평가 묶음 문항 ≥ 1」 구조 게이트)는 뒤로.
- ingest 의 `law-text`·`precedent-text`·`admrul-text` 도 아직 승인 사건이 없습니다(`output/_registry/` 없음 ㉠ 2026-10-23) — 전체 사슬의 첫걸음은 사람이 그 셋을 승인하는 것입니다(A13 ①). 표본 사슬은 S1 로 승인 없이 이어집니다.
- **봉인 단계 없음**: 이 블록의 어떤 단계도 `opens_sealed` 를 선언하지 않고, pbench 판 1 은 봉인 tier 를 만들지 않습니다(VL-08).

## A11. spine 요구

지금 spine 코드 줄 5,390 / 상한 6,000(㉠ `scripts/measure_loc.py` 2026-10-23). 넷 다 작고(합 약 80줄), 다섯째는 선택입니다. 구현은 spine-builder, 시험은 test-engineer.

| # | 요구 | 왜 | 대략 |
|---|---|---|---|
| **S1** | **표본 사슬 해석** — 소비 run 이 표본(`--limit`/`--sample`)이면 `art://<도구>/<이름>@<별칭>` 을 ① 그 이름을 내는 레시피 run(`recipe.producer_stage`)의 run 디렉터리에서 **지금 레시피와 같은 base_key 계열의 마지막 완료 표본 attempt**(`status.sample.json` + `executor.attempt_complete`)의 그 역할 산출물로 먼저 풀고 ② 없으면 지금 규칙(승격 별칭). 풀린 쪽을 spine 기록(attempt `plan.json` 의 `sample_inputs`)·`pmodel run --json` 의 `sample_inputs`·화면 줄 「표본 입력: <이름> 의 표본 판」으로 표시(run_context 는 도구가 쓰고 그 origin 이 닫힌 목록이라 spine 이 넣지 않음 — D2-0189 ③) | 표본 산출물은 승격되지 않으므로(R7) 지금은 표본 실행이 표본 상류를 가리킬 길이 없음 — 원칙 10 의 「같은 명령으로 표본을 끝까지」가 둘째 단계에서 끊김 | resolver 20줄 안팎 |
| **S1a** | **승인 받는 run 의 표본은 전체 판 먼저**(D2-0382, 2026-11-06) — 소비 run 의 도구가 `[run].approval_param` 을 선언하고 레시피가 그 파라미터를 싣는 run 이 표본이면, 입력마다 ② 지금 규칙(승격 판)을 먼저 풀고, 풀리지 않을 때(`input_is_sample`·`ref_unresolved`)만 ① 표본 사슬. 상류 base_key 다시 셈(안쪽 호출)에는 쓰지 않음 | 그 도구의 승인 검사가 표본과 전체 실행의 입력 content_id 가 같기를 요구 — 표본 사슬이 상류 표본 판을 잡으면 사람이 `pmodel run <단계> --run <run> --limit N` 만으로 승인할 수 있는 표본을 낼 수 없음(H23 은 우회 스크립트를 썼음 — 사람 지시 「실행은 명령어로만」) | `recipe._input(prefer_full)` · 시험 `test_s1_prefer_full_for_approval_gated_sample` |
| **S2** | **한 역할에 참조 여럿** — `[[consumes]].many = true` 인 역할은 레시피 `consumes.<역할>` 에 참조 목록을 받고, 파라미터는 `[{ref, content_id, path}, …]`(목록 순서 = 레시피 순서), run_key `inputs` 의 키는 `<역할>[<i>]`(**run_key 에만** — manifest parents 에는 도구가 같은 역할 이름을 원소마다 되풀이해 적음, D2-0189 ⑮), tier·권리·철회 검사는 원소마다. `many` 없는 역할에 목록을 주면 레시피 오류 | pbench ids(원천 여럿)·pbench holdout(후보 여럿)·mix(말뭉치 여럿)가 원천을 섞지 않는 산출물 단위 권리(D2-0034)를 지키면서 여러 산출물을 받아야 함. 역할 이름에 번호를 붙이는 우회는 도구 선언에 원천 수를 박음 | spec 5줄 + recipe 15줄 |
| **S3** | **이미지별 인터프리터** — 도구 `[tool].image` 마다 pmodel.toml `[images."<image>"] python = "<경로>"`(상대경로는 pmodel.toml 기준)를 두고, local 실행기는 그 인터프리터로 도구를 띄움(없으면 지금처럼 `sys.executable`). ssh 는 `[hosts.<이름>].images = {"<image>" = "<원격 경로>"}`. 인터프리터가 없으면 실행 전 `executor_unavailable`(설계 §5.3 의 `pmodel check` 는 아직 없는 명령 — 생기면 거기서도 보고) | ckpt·cpt·eval 은 train-hf 환경(파이썬 3.12 + torch)에서만 돎. 학습 장소는 실행기 local·ssh 와 config `compute` 만으로 바뀌어야 함(Q2-110) — 경로는 기계별 값이라 pmodel.toml | config 15줄 + executor 10줄 |
| **S4** | **명령별 consumes** — `[[consumes]].commands = ["<명령>", …]`(그 명령에서만 그 입력을 받음 — 필수 판정·레시피 키 검사가 명령별) 와 `action` 의 명령별 값 `action = {<명령> = "<행위>"}`(한 역할은 consumes 항목 하나 — 역할 중복은 계약 시험이 거부) | pbench(ids 와 holdout 의 입력이 다름 — 지금은 required = false 로 우회)·derive(같은 입력 `clean` 이 bench 에서는 evaluate, train 에서는 train — 지금은 action 을 선언하지 못해 spine 의 실행 전 권리 검사를 못 하고 도구 precheck 만 막음) | spec 10줄 + recipe 5줄 |
| **S1b** | **파일럿 먼저 알림의 짝짓기**(spine.md §5.4 `pilot_missing`) — 표본 attempt 와 전체 run 을 짝지을 때 쓰는 `base_key` 에서 `inputs` 와 파라미터 안 art 참조의 `content_id`·`path` 를 빼고 `ref` 문자열만 남김 | S1 뒤에는 하류 단계의 표본 입력이 언제나 표본 판이라 전체 run 의 입력 content_id 와 같을 수 없음 → 알림이 늘 뜸(구현 손 실측). 「같은 명령·같은 설정으로 표본을 돌렸나」만 보면 됨(D2-0189 ⑥) | runner 5줄 |
| **S6** | **시험 손잡이 표지 거부** — 산출물 measures 에 `<도구>.test_knobs` 가 null 이 아니면(§A6 — 시험용 env 가 켜진 실행) 승격 거부(`config.promotion_problems` 에 한 줄)·하류 해석 거부(`input_is_test_artifact`) | 음성 대조용 env(`PMODEL_<도구>_BREAK`·`PMODEL_EVAL_ENGINE=fake`)로 만든 산출물이 표지 없이 진짜와 섞이지 않게(D2-0189 ⑬) | 10줄 |
| **S7** | **`pmodel next --stage <단계>`**(§A13) — 그 단계까지 사슬의 다음 할 일 하나(막힌 입력의 생산 단계·승인, 아니면 그 단계), 표본 사슬이면 `--limit` 을 이어 붙임 — 「표본 사슬 중」 = 위쪽 단계(그 단계까지의 상류)에 마지막 완료 표본 attempt 가 있음, 이어 붙이는 옵션은 그 attempt 의 옵션(상류끼리 다르면 가장 최근 것, D2-0195 ④). `--precheck-only` 통과 뒤 「다음 명령」도 원래의 `--limit`·`--run` 을 보존(UX 점검 R1 [4]) | 승인 대기가 많은 앞 단계에 묶여 운영자가 단계 이름을 알아야만 세로 한 줄로 들어감(UX 점검 R1 [5]) | cli·runner 30줄 안팎 |
| S5(선택) | `[[consumes]].must_match = ["<역할>", …]` 의 tokenizer_line 같음을 spine 이 실행 전에 봄(설계 §6.2 예시) | 도구 precheck `edges.tokenizer_line` 이 이미 막으므로 선택 — spine 은 화면에 미리 보이는 이득만 | 10줄 |

## A12. 한 줄 수용 시험(VL)

자리: `tests/vslice/test_vslice_*.py`(상류 fixture 와 같은 자리 — 합성 fixture — 네트워크 차단, GPU 시험은 `@pytest.mark.gpu`). 「음성 대조」 = 일부러 깨뜨린 것을 시험이 잡는지 확인하는 짝. 도구별 시험(PB·PR·DV·MX·CK·CP·EV)은 각 계약 문서 끝.

합성 fixture — **상류(가짜 ingest 산출 law·precedent·admrul + 권리 deny 원천 `synth_denied`)는 이미 있음: `tests/vslice/{make_upstream.py, conftest.py, README.md}`**(spine API 로 씀 — 조율자 확인 ㉢, 그 README 를 직접 확인). 아래 요구 꼴 가운데 거기 없는 것을 test-engineer 가 더함: 원천 발췌 없이 만든 법령 3(조문 6~10, 그중 하나는 소관부처 필드 = 경찰청, 하나는 별표 사본이 다른 법령과 같은 본문)·판례 8(그중 2 는 기준일 이후, 하나는 그 원심이 같은 법원으로 이어짐, 하나는 같은 번호 다른 법원, 판시사항 다항목 `가.`/`[1]` 섞임, 한 항목은 정답 낱말이 질문에 섞임)·행정규칙 2(괘선 표 하나 — 정규화 가능한 것·병합 칸 있는 것), PII 꼴 문자열(전화·이메일·주민번호 꼴)과 사건번호·법령 인용(가리지 않을 것), 선고일자가 단기 연호(4290xxxx)인 옛 판례 하나(시점 분리로 잡히면 안 됨). ingest 산출물 꼴(text_jsonl)로 직접 씀.

| # | 시험 | 음성 대조 |
|---|---|---|
| VL-01 | fixture 로 열 단계를 차례로 돌려 모든 산출물이 manifest·postcheck 를 통과하고, parents 사슬이 A0 표와 같음(역할·타입) | 한 단계의 parent 역할을 지운 manifest → 하류 precheck `inputs.manifest`/`lineage` 실패 |
| VL-02 | 타입 그래프 폐포: 각 단계 [[consumes]] 타입 = 앞 단계 [[produces]] 타입(types.toml 이름 그대로), 모든 소비 요구 ⊆ 생산자 postcheck | 생산자 postcheck 에서 소비자 요구 하나를 뺀 tool.toml → 계약 시험 `test_postcheck_covers_type_boundary_checks` 실패 |
| VL-03 | **보존 단위가 학습 과제에 새지 않음**: derive train 의 모든 레코드에 대해 (source_doc_id, unit_key) ∉ id_registry 의 exclude_item 단위, source_doc_id ∉ exclude_doc 단위 | id_registry 에 단위 하나를 지운 사본을 derive train 에 주면 그 단위의 학습 레코드가 생기고, 원래 registry 로 mix 가 거부 — 첫 사유는 `inputs.registry_same`(판이 다름)이고 그것이 정본 동작. `split.no_registered_units` 는 따로: **같은 registry** 로 만든 training 산출물의 레코드 하나를 보존 단위 것으로 바꾼 변조 산출물 → derive postcheck(dev `postcheck`)와 mix 입력 경계 검사가 각각 그 이름으로 거부(D2-0189 ④) |
| VL-04 | **평가 문항 열쇠가 CPT 데이터에 없음**: mix 가 넣은 학습 레코드(평문화한 과제)를 blocklist 파생 층과 다시 대조해 **남은** 적중 `mix.blocklist_residual` = 0 | 평가 문항 하나와 같은 질문+정답의 학습 레코드를 손으로 넣은 training_jsonl → mix 가 그 레코드를 빼고 `mix.blocklist_dropped` = 1·`dropped.blocklist` = 1 로 셈(조용히 넣지 않음), residual 은 여전히 0. blocklist 를 parent 에서 뺀 binidx → cpt precheck `binidx.exclusions_applied` 거부 |
| VL-05 | **시점 분리 문서가 CPT 에 없음**: binidx `docs.jsonl.zst` 의 doc_id ∩ exclude_doc 단위 = ∅. 그 밖의 보존 문서(항목 단위만 보존된 법령)는 **있음**(D2-0125 keep_in_cpt) | exclude_doc 문서를 corpus 에 다시 넣은 clean 사본 → mix 가 빼고 셈, mix 를 우회해 만든 binidx → cpt precheck 거부 |
| VL-06 | **권리 deny 상류 차단**: fixture 원천 하나의 rights.train = deny 로 만든 clean → mix precheck `rights.train_allowed` 거부(끝 코드 2, manifest 없음), spine `plan_stage` 가 실행 전에 같은 사유로 거부. evaluate = deny 인 후보 → pbench holdout 거부 | deny 를 allow 로 되돌리면 통과(같은 입력의 다른 결과로 원인 확인) |
| VL-07 | **재현성**: 데이터 도구 다섯은 같은 입력 두 번 → content_id 같음(다른 출력 루트·다른 명령 줄에서도). cpt·eval 은 같은 기계·같은 이미지에서 두 번 → content_id 같음(`@pytest.mark.gpu`) | 시험용 env `PMODEL_CPT_BREAK=nondeterministic`(결정 조건 끔) → 두 실행의 가중치 sha256 이 달라 시험이 그 차이를 잡음 |
| VL-08 | **봉인 tier 를 열지 않음**: 레시피 블록에 `opens_sealed` 없음, pbench `tiers` 에 final_aux(옛 gate_once, D2-0428 — 시험 이름은 구현 회차가 함께 바꿈)·final_heldout 을 주면 `param_value_not_implemented`, fixture 로 만든 final_aux 묶음을 eval 에 토큰 없이 주면 `sealed_access_denied`(끝 코드 2, manifest 없음) | eval 의 시험용 env `PMODEL_EVAL_BREAK=skip_access` → 시험이 「봉인 확인을 건너뛴 결과물」을 잡음 |
| VL-09 | **표본 산출물 하류 소비·승격 거부**: `--limit` 로 만든 prep 산출물을 전체 derive 실행에 주면 `input_is_sample`, 승격(`pmodel decide` 승인)은 `PromotionRefused` | 표본이 아닌 산출물로 같은 명령 → 통과 |
| VL-10 | **표본 사슬**(S1): `--limit` 로 열 단계를 차례로 돌리면 각 단계가 앞 단계의 표본 산출물을 입력으로 잡고(run_context 표시), 보존 바닥 규칙으로 시점 분리·항목 표집 단위가 각각 ≥ 1 | S1 을 끈 spine(시험용 분기) → 둘째 단계가 `ref_unresolved` |
| VL-11 | 손실 장부: 단계마다 `<도구>.ledger_closure` 통과, 단계 사이 고리는 **같은 단위인 곳만**(D2-0194 ④): prep `out` 문서 = pbench ids `in` 문서(같은 원천) · derive bench `out` 문항 합 = pbench holdout `in` 문항 · pbench holdout 의 묶음별 문항 = eval `in` 문항(그 tier). prep→derive 는 단위가 달라(문서 → 후보 항목) 고리가 아님 | 장부 칸 하나를 바꾼 measures → `<도구>.ledger_closure` 실패 |
| VL-12 | 기준점 대 학습 뒤: baseline 과 track 의 eval_results 가 같은 eval_suite content_id·같은 문항 집합이고, `bundle.json.model_content_id` 가 각각 ckpt·cpt 산출물 — **판 1 은 시험 몫**(두 bundle 필드 대조 — 제품 쪽 짝 비교 도구의 주인은 보고 단계(report) 계약이 정함, D2-0191 ⑥) | 다른 suite 로 돈 결과의 bundle 을 짝지으면 시험이 eval_suite_content_id 불일치를 잡음 |

## A12.1 되돌림 1회차에서 정한 것(D2-0189 — 구현 회차 1 의 계약 질문 §B)

번호는 장부 D2-0189 의 ①~⑳. 문안이 바뀐 절은 각 계약 문서에 반영했고, 여기에는 절을 찾기 쉽게 한 줄씩만 둡니다.

| # | 정한 것 | 반영 |
|---|---|---|
| ① | ckpt 의 tokenizer 산출물 resolved_config 본문 params 는 `model.tokenizer` 만(같은 실행의 두 산출물이 다른 본문) | ckpt.md CK-02 |
| ② | 묶음 이름 = 단위 열쇠 **값**(`group:990001`), 원천 사이 열쇠 겹침은 precheck 거부 | pbench.md §3.3 |
| ③ | S1 의 「표본 입력」 표시는 plan.json·`--json`·화면 줄(run_context 아님) | §A11 S1 |
| ④ | VL-03 음성 대조의 정본 첫 사유 = `inputs.registry_same`, `split.no_registered_units` 는 같은 registry 의 변조 산출물로 따로 | §A12 VL-03 |
| ⑤ | S4 로 명령별 consumes·action 을 선언(derive `action = {bench, train}`, pbench `commands`), 한 역할 = consumes 항목 하나 | derive.md §9, pbench.md §11, §A11 S4 |
| ⑥ | `pilot_missing` 짝짓기의 base_key 에서 입력 content_id 를 뺌(S1b) | §A11 S1b |
| ⑦ | 표본 바닥에 「묶음 닫기」 갈래 · `pii.masking_applied` 의 소비자 재검사는 꼴까지(탐지 재실행은 생산자 postcheck) | §A3, types `clean_text_jsonl` |
| ⑧ | **소거 단서 막기**: 보존 조문 문항의 오답 보기로 쓰인 조는 학습 과제에서도 뺌 | derive.md §3.1 |
| ⑨ | 판시사항 분절 표지 = 열네 글자 열거, 돌지 않은 과제의 measure 는 null(키 없음) | derive.md §3.2·§6 |
| ⑩ | **문서 끝 토큰** = 문서 구분 토큰 `doc_sep_id`(config `tokenizer.doc_sep_token` — `<\|endoftext\|>`), 대화 끝 `eos_id` 와 따로 | §A8, ckpt.md §3, mix.md §3, cpt.md §3, types |
| ⑪ | 외부 문항 갈래는 지문 없는 산출물만 — 지문 있는 문항이 있으면 `input_invalid` | pbench.md §4.1 |
| ⑫ | **괘선 표의 여러 줄 칸은 판 1 에서 바꾸지 않음**(사유 `multiline_cell` — 이음은 판 2), 붙여 쓴 차량 번호는 판 1 의 알려진 한계 | prep.md §3.2·§3.3 |
| ⑬ | 시험 손잡이 env 둘(`PMODEL_<도구>_BREAK`·`PMODEL_EVAL_ENGINE=fake`), 켜지면 `<도구>.test_knobs` 표지 → spine 이 승격·하류 해석 거부(S6) | §A6, §A11 S6, eval.md EV-02 |
| ⑭ | pbench ids 의 장부 단위 = 문서 | §A4 |
| ⑮ | S2 의 `<역할>[i]` 는 run_key 에만, manifest parents 는 역할 이름 되풀이 | §A11 S2 |
| ⑯ | mix golden = Megatron `_IndexWriter` 바이트 꼴을 손으로 짠 것(v1 에 bin/idx 쓰기 없음) | mix.md §3 |
| ⑰ | 도달하지 않는 방어 갈래(mix `registered_unit`·소비자 `group.closed`)는 남기고 변조 fixture 로만 시험 | 이 표 |
| ⑱ | eval 메모리 검사 = 장치 실제 용량(config 값을 받지 않음) | eval.md §5 |
| ⑲ | 모델 최대 길이를 넘는 프롬프트는 자르지 않고 채점에서 빼고 사유를 셈 | eval.md §3, types `eval_results` |
| ⑳ | spine 손이 `spec/cli_ko.toml` 에 넣은 문구 키 둘(`screen.run.sample_input`·`problem.executor_unavailable.interpreter`)을 추인 | — |

## A12.2 되돌림 3회차에서 정한 것(D2-0194)

| # | 정한 것 | 반영 |
|---|---|---|
| ① | GPU 단계 준비 절과 스크립트 이름 `scripts/setup/train_hf_env.sh`, `engine_missing` recovery 문안 | §A2.1 |
| ② | 단계 이름 표, `derive` → `derive_train`, GPU 다섯 단계에 `tiny_` 접두 | §A0.1, recipe.yaml |
| ③ | 외삽 꼴 하나 — 시간만 선형, 메모리는 `streaming`·`holds_units` 규칙, 하류는 상류 비율 이어받기 | §A3 |
| ④ | 장부 뜻 문구는 「단위 = …」로 시작, VL-11 고리는 같은 단위끼리만 | §A4·§A12 VL-11 |
| ⑤ | recovery 문구 규약(앞 단계·값이 온 곳·config.local.yaml·봉인 안내) | §A5 |
| ⑥ | 승인할 산출물 한곳 목록(기준은 사람 몫), `pmodel next --stage`(S7) | §A13·§A11 S7 |
| ⑦ | `--precheck-only` 실패는 `<run_dir>/precheck.json` 에 오류 종류를 남김(spine 이 분류·표시) | §A1 |
| ⑧ | 구현 C 질문 추인: tokenizer 산출물의 다시 만들기 안내 자리는 `logs/run_context.json` 의 `re_run`(resolved_config 머리 줄은 manifest.py 공용 형식이라 바꾸지 않음 — ckpt.md CK-02 문안을 이렇게 읽음) · `edges.doc_sep` 실패의 오류 이름은 `edges_tokenizer_mismatch` 를 같이 씀(같은 「토크나이저 짝이 다름」 갈래 — 메시지가 doc_sep 을 적음) | ckpt.md·cpt.md |
| ⑨ | (D2-0195) 마지막 추인 — spine: 전체 실행 환경 실패 끝 코드 6 유지 · 문구 파일 추가분(문제 `input_is_test_artifact`, 갈래 `sample_not_supported.other`·`input_invalid.precheck`, 화면 줄 `screen.show.sample`·`screen.show.ledger_unit`, 도움말 `next --stage`·`--limit`) · 도움말/알림의 뜻 범위 · S7 의 「표본 사슬 중」. 구현 C: cpt 시간 외삽 식. 구현 A: `basis.by` 는 고르는 단위. 구현 B: prep 표본 measure 의 두 셈 | §A1·§A3·§A11 S7 |

## A13. 파일럿 순서(원칙 10)

① 합성 fixture 로 한 줄(VL-01~12) → **② 앞 점검 두 줄**(D2-0191 ⑦): ⓐ zstandard 휠 승인(D2-0188 ③) 뒤 `uv sync`(containers/train-hf 프로젝트로 `envs/train-hf` 를 lock 에 맞춤 — 지금 lock 에는 있고 환경에는 없음) ⓑ 이 기계 `pmodel.toml` 의 `[images."pmodel/train-hf"] python = "envs/train-hf/bin/python"` 줄을 켬(없으면 ckpt·cpt·eval 이 torch 없는 인터프리터로 떠 `engine_missing`) → ② 실제 원천 표본 한 줄(그 앞에 `pmodel run tiny_init` 을 전체로 한 번 돌려 승인 — A10): `pmodel run holdout_ids --limit 50` 부터 단계마다 같은 `--limit 50`(단위 수 — 사실표 §5 의 50 단위 모의값을 직접 확인; 법령 50 법령키·판례 50 문서. GPU 단계는 tiny 그대로) → 보고(단계별 손실 장부·외삽·보존 단위 수·평가 점수 두 줄) → **멈춤**. ③ 전체 실행은 사람 승인 뒤입니다. ④ 재현성: 표본 한 줄을 두 번 → 단계마다 content_id 동일(GPU 단계는 같은 기계).

**사람 손일 — 승인할 산출물 한곳 목록**(D2-0194 ⑥, UX 점검 R1 [9]). 무엇을 보고 승인할지(기준)는 **사람 몫**이고 이 문서가 정하지 않습니다. 볼 자리는 `pmodel show <도구>/<이름>@<판>`(장부·measures).

| 언제 | 승인할 산출물 | 비고 |
|---|---|---|
| 표본·전체 모두 첫걸음 | `ingest/law-text`·`ingest/precedent-text`·`ingest/admrul-text`(셋) | register 의 승인 대기 26건 가운데 세로 한 줄에 드는 것은 이 셋뿐 |
| GPU 단계 앞(한 번) | `ckpt/tiny-init`·`ckpt/tiny-tokenizer`(`tiny_init` 의 두 산출물) | 무작위 초기화라 데이터·권리 판단이 없는 승인(§A10). 표본이 없어 전체로 한 번 — 정식 경로의 표본 사슬은 이 두 산출물(체크포인트·토크나이저)의 사람 승인 뒤 `tiny_baseline`·`tiny_mix`·`tiny_cpt`·`tiny_track` 으로 이어짐 |
| 전체 사슬에서만 | 단계마다 그 산출물(`id-registry-v0` → `<원천>-clean` → `<원천>-bench-candidates` → `suite-*-v0`·`blocklist-v0` → `<원천>-train` → `cpt-tiny-binidx` → `cpt-tiny`) | 판 1 에는 막는 판정 기준(게이트)이 없어 단계마다 승인. 표본 사슬은 승인 없이 이어짐(S1) |

**세로 한 줄로 들어가는 명령**: `pmodel next` 만 쓰면 레시피 순서의 첫 단계(register — 승인 대기)에 묶여 세로 한 줄에 들어가지 못하므로 대상을 지정합니다: `pmodel next --stage <단계>`(대상 지정 — 그 단계까지의 사슬에서 할 일 하나를 고름: 막힌 입력이 있으면 그 입력을 내는 단계 또는 그 승인, 없으면 그 단계. 표본 사슬 중이면 같은 `--limit` 을 이어 붙임)— spine 요구 **S7**(§A11)로 **구현됨**(spine 3회차). 단계 이름을 직접 주는 길(`pmodel run <단계> --limit 50`)도 그대로 됩니다.

## A14.1 넘김 — 판 2 안건(세로 한 줄 판 1 은 2026-10-23 닫힘, D2-0197 ②)

구현은 3회차로 닫혔으므로 아래는 **판 2 회차의 안건**입니다. 수치는 옮기지 않고 출처만 적습니다. 담당 = 그 판에서 손댈 곳. 사람 몫인 것만 「사람」 칸에 적습니다.

| # | 안건 | 출처 | 담당 | 사람 |
|---|---|---|---|---|
| V2-01 | **시험 손잡이로 만든 산출물이 같은 설정의 진짜 실행에 재사용됨**(손잡이 값이 정체성 밖이라 같은 content_id·캐시 키). 추천: 손잡이 값을 resolved_config 본문의 선택 키(예 `test_knobs`)로 넣어 정체성·캐시 키를 가름 — spine `manifest.py` 의 닫힌 키 목록이 바뀌므로 manifest 규칙 판 올림·도구 사본 전부·ingest 소스 digest 가 함께 바뀜(ingest 다음 src 회차와 묶음 권고) | 감사 R2 I12(`work/team/vslice/audit/R2-audit.md`) | spine + 일곱 도구 | — |
| V2-02 | 외삽 비율을 곱하기: 입력이 표본이면 ratio = 자기 비율 × 상류 비율(언제나), `inherited` = 「상류 몫이 들었음」 | 감사 R2 I14 | 계약 §A3 · A·B·C | — |
| V2-03 | 시간 외삽의 고정비: 원천 전체를 읽는 고정 몫까지 비율로 곱하는지 — 꼴은 `fixed_seconds` 를 따로 재고 나머지만 곱함(cpt 의 D2-0195 ⑤ 와 같은 꼴로 일곱 도구 통일) **→ 계약 확정 2026-10-25(D2-0231, 공통 §A3 판 2 — pbench 는 D2-0224 로 이미, prep·derive·mix·eval 은 각 도구 계약 절; 구현은 H6 앞 구현 회차)** | 실제 원천 파일럿 D2·D3(`work/research/2026-10-23_vslice_pilot/scale_fit.json` 등 — 최종 재실행으로 남는지 확인 중) | 계약 §A3 · A·B | — |
| V2-04 | `basis.by` 를 ratio 의 셈 단위로 맞추고(§A3 동결 구현 표의 두 칸을 하나로), pbench ids 의 비율에서 고르지 않는 단위(판 1 행정규칙)를 뺌 **→ 계약 확정 2026-10-25(D2-0231 — 「이어받으면 상류 `by`」까지, holdout 포함 — pbench.md §10 보강·PB-24)** | 감사 R2 I13 | 계약 §A3 · A·B·C | — |
| V2-05 | 표본 바닥이 **과제 × tier 마다 평가 문항 ≥ 1** 을 보장하게(지금은 보존 규칙 갈래마다 단위 ≥ 1 뿐) | 파일럿 D5 | 계약 §A3 · A | — |
| V2-06 | S7·다음 명령 세부(표본 사슬 중 문제 줄의 다음 명령에도 옵션, 막힌 생산 단계를 거슬러 고르기, 옵션 바꾸기 안내에 `--run` 유지)·사전 점검 실행은 외삽 초과 알림에서 빼기 | 감사 R2 I15·I16 | spine | — |
| V2-07 | 안내 문구 잔여(pbench·derive 의 `param_value_not_implemented` 첫 문장, spine 승격 거부 문구의 `--sample`) | 감사 R2 I19 | A · spine | — |
| V2-08 | ~~**PII 문맥 규칙**: 차량 번호·계좌 꼴이 문맥 없이 걸려 법령 원문의 훈령 번호·날짜·공보 표기를 가림 → prep 규칙 판 2(`pii-2`)에 앞뒤 낱말 문맥 규칙(이식 후보 `scripts/research/2026-10-23_vslice_pilot/pii_context_rule.py`), 붙여 쓴 차량 번호(D2-0189 ⑫)와 같은 회차~~ **취소 — 사람 결정 D2-0203: 개인정보 가리기 안 함, config `clean.pii_mask: []`** | 파일럿 D1(`work/research/2026-10-23_vslice_pilot/pii_l2000.json`) | B(prep) · 계약 prep §3.3 | 과마스킹률 표본 검수는 사람 시간(`pmodel label` — 기준값 아님) |
| V2-09 | **평행 법령 누출**: 보존 조문 문항과 다른 법령의 학습 레코드가 「조문 제목 → 정답 조 번호」가 같음(예: 경찰수사규칙 ↔ 해양경찰수사규칙, 정형 공단법들). 차단목록 `norm-1` 은 법령 이름까지 넣어 해시하므로 못 잡음. 추천(계약 판 2 — 측정 설계, D2-0125 의 「근접 중복」을 막는 일): 파생 층에 법령 이름을 뺀 「정규화 제목 + 정답」 열쇠(kind `title_answer`)를 더하고 mix 가 그 열쇠의 학습 레코드를 뺌, 빠지는 학습 레코드 수를 measure 로 보고. derive train 의 `meta.qa` 에 제목을 따로 둠 **→ 계약 확정 2026-10-25(D2-0230): derive 가 후보 `title`·학습 기록 `meta.qa.title` 을 싣고(derive.md §14.1), mix 가 `title_answer` 줄을 받아 대조·보고(mix.md §13.1), types.toml `blocklist.enums.derived_kind` 와 `bench_candidates.record.title?` 선언. 구현은 H6 앞 구현 회차(순서 제약: pbench.md §4.3.1)** | 파일럿 D7(`work/research/2026-10-23_vslice_pilot/sibling_*.json`, 스크립트 `sibling_leak.py`) | 계약(types blocklist·pbench §4.3·mix §3) · A · B | 아님 — 다만 **Q2-114 와의 관계**: 해양경찰청 소관을 경찰 소관 묶음에 넣을지(Q2-114)는 이 누출을 고치지 못하고 서로 독립 — 넣어도 해양경찰수사규칙의 나머지 조는 학습에 남아 같은 쌍이 생기고, 이 규칙은 소관과 무관하게 모든 법령 쌍에 걸림. Q2-114 의 추천(경찰청만)은 그대로 |
| V2-10 | 학습 과제가 **보존 조를 오답 보기로** 씀(D2-0189 ⑧ 은 반대 방향만 막음). 판단: 정답이 아니라 오답으로만 나오므로 소거 단서는 약하나, 「이 제목의 답이 아님」을 가르쳐 소거를 돕는 방향이라 판 2 에서 derive train 의 오답 후보에서 보존 조를 뺌(비용 작음) | 감사 R2 범위 밖 관찰 | A(derive) | — |
| V2-11 | 파일럿 보고의 N1~N4 | 조율자 전달 목록에 이름만 있음 — 파일럿 보고 원문을 직접 확인해 이 표에 행으로 옮김 | 조율자 | — |
| V2-12 | **CP-02 음성 대조가 시험 fixture 에서 서지 않음**: 결정 조건을 끈 실행의 가중치가 달라야 하는데, zstandard 설치 뒤 조율자 재실행에서 `tools/cpt/tests/test_cpt_te.py::test_cp_02_reproducible` 의 「가중치 sha256 다름」이 False(fixture 가 작아 비결정이 드러나지 않음). 환경 준비 실측에서는 결정 조건을 끄면 달라졌음 | `work/research/2026-10-23_vslice_env/probe_nodet/compare.json`, 조율자 재실행 | 시험(fixture 를 키우거나 대조 방식을 바꿈) | — |

**spine 정리 회차(2026-10-24, D2-0224 — 사람 결정 D2-0220 ③) 반영**: V2-06·V2-07(spine 몫) = [`spine.md`](../tools/spine.md) §5.18.2·§5.18.3 수용 조건 SC-04·05·09·10. V2-02(비율 곱하기)·V2-05(과제 × tier 바닥)는 이 회차 밖(다음 도구 판). V2-03·V2-04 의 pbench 몫 = [`pbench.md`](../tools/pbench.md) §10(고정 몫 `fixed_seconds`·`fixed_rss_mb`, 비율 단위 = 고르는 단위) — 외삽 부풀림은 spine 셈이 아니라 도구 셈(spine.md §5.18.4); prep·derive·mix·eval 몫은 2026-10-25 에 계약 확정(D2-0231 — 위 §A3 판 2). V2-09 의 pbench 몫 = pbench.md §4.3.1(`title_answer` 열쇠 — 추가만, 기존 차단목록·`norm-1` 열쇠 불변); derive 의 `title` 필드·mix 의 차단은 2026-10-25 에 계약 확정(D2-0230 — derive.md §14.1·mix.md §13.1, 순서 제약: mix 가 그 kind 를 받는 판이 먼저 또는 같이). V2-01 은 키 계산에 닿아 바꾸지 않고 영향만 — spine.md §5.18.6(사람 질문은 장부 D2-0224).

## A14. 이 회차의 결정·열린 결정·안건

- **설계 범위 안의 결정(장부 D2-0177)**: ① 흐름 순서(A0 두 곳) ② 일곱 도구 — ckpt·mix 판 1 을 최소 몫으로 둠 ③ 명령 갈래 — `pbench ids|holdout`, `derive bench|train`(설계의 `--ids-only`·`--split` 을 명령으로; 명령별 산출 역할은 `[[produces]].commands`) ④ eval 은 `checkpoint_hf`·`checkpoint_native`(엔진 hf 꼴) 둘 중 하나를 받음 ⑤ 「미판정」 값(relevance_tier `U`·quality_bucket `unjudged`) — 판정 규칙 없는 판 1 이 거짓 등급을 적지 않게 ⑥ GPU 결정 조건을 고정 규칙으로(A6) ⑦ 표본 = 단위 해시 순 + 보존 바닥(A3) ⑧ tiny 모델 = 무작위 초기화 + 이 기계 HF 캐시의 기존 토크나이저 파일만(가중치 내려받기 없음) ⑨ 판 1 과제 = 조문 번호 맞히기·판시사항 극성 둘(cloze·주문 결론·참조조문은 뒤로), 외부 벤치는 조건부 갈래 ⑩ GPU 의존은 도구 pyproject 에 두지 않고 이미지 `containers/train-hf` 가 정본(A2) ⑪ eval 의 평가 묶음 입력은 carries_rights = true(A9 — 설계 §6.2 주석과 다른 까닭) ⑫ config `base_model` 의 「primary·revision null 이면 거부」 규칙에서 `kind = random_init` 항목은 예외(배선 시험만) ⑬ 판례 선고일자의 단기 연호(연도 ≥ 4000)는 서기로 바꾼 뒤 시점 분리 판정(pbench.md §3.2) ⑭ 문항마다 노출 표지(D2-0125 ⑤ — pbench.md §4.2).
- **열린 결정(사람)**: Q2-114(판정용 법령 문항의 경찰 소관 묶음에 해양경찰청을 넣을지 — 추천 경찰청만, 그동안 경찰청만으로 배선).
- **조율자 안건**: ① spine 요구 S1~S4(A11) ② 루트 `pyproject.toml` workspace members 에 일곱 도구 추가(구현 회차, 패키지와 함께) ③ **외부 벤치 갈래**: corpus/eval 의 벤치는 ingest 어댑터가 없음(sources.toml `bench_*` 행 주석). 추천 길 = ingest 에 다지선다 어댑터 하나(`bench_kbl` — KBL 지식 `kbl_legal_concept_qa_v0.1.json`(5지)·`kbl_statute_hallucination_qa_v0.1.json`(4지), 사실표 §4 추천)를 더해 `qa_jsonl`(kind choice, 평가 전용 권리 그대로)로 내고 pbench holdout 의 `external` 로 받음. 다만 ingest src 를 바꾸면 소스 digest 가 바뀌어 기존 ingest 산출물 26개가 캐시를 못 찾고 다시 돎(내용이 같으면 content_id 는 같게 다시 정착 — keyindex 포인터). 그래서 **ingest 동결을 풀 회차를 조율자가 정함**: 풀기 전에는 규칙 파생 과제만으로 한 줄을 닫음. 어댑터 대응표 문안은 [`pbench.md`](../tools/pbench.md) §4.4. (pbench 가 corpus 를 직접 읽는 길은 쓰지 않음 — 원천을 읽는 집이 ingest 하나라는 규칙과 해시·NFC·census 가 두 곳이 됨) ④ `containers/train-hf` lock 에 zstandard 추가(A2).

### H20 S1 보충 — 함께 받는 입력의 부모 맞춤

표본 우선 해석 뒤 파생 입력의 manifest.parents와 다른 입력의 현재 별칭 판을 대조합니다. 부모가 현재 별칭 판만 요구하면 그 판을 함께 선택합니다. 현재 참조로 해석·철회 검사를 통과한 후보만 쓰고 과거 부모를 찾아 붙이지 않습니다. 이미 일치하는 표본 사슬은 유지하며 부모 모순은 도구 경계에서 거부합니다. 전체 실행의 입력 선택은 그대로입니다. 구현 recipe._consume_inputs, 시험 test_sample_parent_coherence.py.
