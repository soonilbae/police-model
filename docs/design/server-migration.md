# 서버 이전 — 경로 감사와 이전 점검표 (D2-0676·D2-0677)

판 2 · 2026-11-25 · contract-designer(판 1 2026-11-24 · 판 2 = §7 그림자 시험 실행 결과와 절차 고침). 결정 근거: 장부 `docs/plan/rebuild-plan.md` D2-0676(이전 시점·장비)·D2-0677(새 서버 정보), 감사 `docs/reviews/2026-11-23_q4b-wiring-audit.md` QW3.
수치 표기: ㉠ 이 문서를 쓰며 직접 잰 것(2026-11-24) · ㉡ 원문에서 읽은 것 · ㉢ 남에게 들은 것(옮기지 않고 확인 자리만 적음).

**한 줄 결론** — 실행 열쇠·내용 해시(content_id)·계보 열쇠(derivation_key)에는 **기계의 절대 경로가 들지 않는다**(§1). 그래서 저장소 루트 아래 배치(`corpus/`·`output/`·`work/`·`envs/` 가 루트 옆)를 그대로 지켜 옮기면 **코드 변경 없이** 낡음 증가 0 으로 옮길 수 있다. 바뀌는 것은 장비 값뿐이고, 끝난 학습 run 이 없는 지금 바꾸면 다시 도는 것은 후보 관문(model_gate) 하나다(§5).

---

## 1. 경로 감사 — 절대 경로가 들어가는 자리 전수

판정 기준: spine 의 낡음 판정은 **실행 열쇠(run_key)** 만 본다(`runner.py` 상태 판정 — 같은 run_key 의 끝난 시도가 있으면 「끝남」, 다르면 「낡음」). run_key 성분은 `recipe.py` `plan_stage` 의 `comp` = 규칙 판·단계·run·도구·도구 판·계약 판·명령·**소스 지문**·**파라미터**(cache_ignore 뺌)·**입력 content_id** ㉠. 기계·호스트·시간은 성분에 없다.

| 자리 | 절대 경로가 있나(㉠ 2026-11-24) | 열쇠·content_id 영향 | 이전 때 할 일 |
|---|---|---|---|
| `pmodel.toml` `corpus_dir`·`output_dir`·`work_dir` | 없음 — 상대 경로 `corpus`·`output`·`work`(pmodel.toml 위치 기준) | 없음(경로는 실행 문맥 기록에만) | 그대로 복사. 환경 변수 `PMODEL_CORPUS`·`PMODEL_OUTPUT`·`PMODEL_WORK`·`PMODEL_CONFIG` 를 두지 않음 |
| `pmodel.toml` `[images.*].python` | 없음 — `envs/<이름>/bin/python` 상대 | 없음(인터프리터 자리는 열쇠 밖) | envs 를 같은 상대 자리에 다시 구축(§4) |
| `pmodel.toml` `[endpoints.*]` | 주소(IP)만 | 없음(끝점 주소는 기계 값 — 열쇠·기록 밖) | 새 서버에서 두 끝점에 닿는지 확인(사람 확인 ⑥) |
| `pmodel.toml` `[hosts]` | 주석만 | — | — |
| `recipes/police/sources.toml` `location` | 없음 — `corpus_dir` 기준 상대 글롭 | `location` → 도구 파라미터 `inputs`(run_key 안) — 상대라 같음 | 고치지 않음 |
| `sources.toml` `basis_note` | 있음 15 곳(원본 보관소 `/raid/…`·`/DATA/raw-data-agent/…` 서술) | 없음 — `basis_note` 는 파라미터로 가지 않음(`config.py` `SOURCE_PASSTHROUGH`·`SOURCE_REVIEW_KEYS` 밖) | **고치지 않음**(반입 당시 사실의 기록) |
| `config.yaml`·`config/*.yaml` 경로 잎 | 없음 — `recipes/police/…`·`corpus/policecorpus/…`·`work/p3-baseline` 등 **저장소 루트 기준 상대**. 절대 경로는 주석 한 곳(`config.yaml` 의 v1 결과 자리 서술) | 값 문자열이 run_key 안 — 상대라 같음 | 고치지 않음. 단 `corpus/…`·`work/…` 로 시작하는 잎은 **저장소 루트 아래에 corpus·work 가 있어야** 읽힘(배치 유지의 이유) |
| `config.local.yaml` | 없음 — 승인 값(`D2-xxxx@<content_id 앞 12>`)과 `work/eval-forms-round1/judgments.tsv`(상대)·sha256 | 값이 run_key 안 — 같은 파일을 복사하면 같음 | 그대로 복사(git 밖 파일) |
| art 참조 파라미터 | `<output>/<도구>/<이름>/<id12>` 자리표시(`resolver.py` `art_param`) | 자리표시라 기계 무관 | — |
| 소스 지문(`tool.toml` `[source].include`) | 저장소 루트 기준 상대 경로 + 크기 + sha256(`manifest.py` `tree_digest`) | run_key 안 — **파일 바이트가 같으면 같음** | 저장소를 git clone 이 아니라 **디렉터리째 복사**(무시 파일·미커밋 변경 포함 그대로). 원격 저장소가 없음 ㉠(`git remote -v` 빈 값) |
| 산출 `manifest.json` | 없음 ㉠(1,425 산출 전수 grep 0) | content_id 밖(최상위 manifest·measures 제외) | — |
| 산출 `resolved_config.yaml` | 없음 ㉠(1,425 전수 0) | content_id 안 · derivation_key 안 — 절대 경로가 없으니 같음 | — |
| 산출 `measures.json` | 없음 ㉠ | content_id 밖 | — |
| 산출 본문 파일(학습·평가·생성 산출 jsonl·json·txt) | 없음 ㉠(eval·respgen·ckpt·mix·trainset·sftgen·casegen·qagen·rephrase·cpt 200MB 미만 파일 전수 0) | — | — |
| 산출 `logs/run_context.json` | **있음** — `paths.<루트>.path` 절대 경로·`host`(규약상 절대 경로 필수, `manifest.py` `write_run_context`) | 없음 — `logs/` 는 content_id·derivation_key 밖 | 옛 서버 경로가 기록으로 남음(정상 — 그 산출을 만든 자리의 사실) |
| `_versions.jsonl`·`_aliases.json` | 없음 ㉠ | 판 번호·별칭(@approved 등) 해석 | 그대로 복사 |
| `_index/by-key/*` | 없음 — `path` 가 `output` 기준 상대(`keyindex.py`) ㉠ | 재사용 색인 | 그대로 복사 |
| `_registry/`(철회 기록) | 없음 ㉠ | 철회 판정 | 그대로 복사 |
| `_runs/<단계>/<run>/` 시도 기록 | `params.json` 에 있음(도구에 넘긴 실행 파라미터 — 자리표시를 절대 경로로 푼 것, 474 파일 ㉠) · 실패 시도 `status.json` 의 예외 글 | **없음** — 낡음 판정은 시도 기록의 `plan.run_key` 와 `components` 만 비교, 산출 자리는 `status.json` 의 끝 세 조각만 읽음(`runner.py` `_outputs`) | 그대로 복사 |
| `_partial/<열쇠>/` 부분 산출 | 호출 기록 본문 안 웹 주소 글자뿐 ㉠ | 열쇠 이름이 run_key 기반 — 경로 무관 | 그대로 복사(중단된 run 을 이어 할 재료) |
| 장부 `recipes/police/ledger/decisions.jsonl` | 없음 ㉠(453 줄) | 승인 사건(content_id 로 가리킴) | git 과 함께 |
| HF 캐시 | `~/.cache/huggingface`(이 서버 `/home/knpu/…`) — 어떤 설정에도 적혀 있지 않음(기본 자리) | 없음 — ckpt 가 가중치를 `output/ckpt/` 로 복사해 둠(191 GiB ㉠), 열쇠·기록에 캐시 경로 없음 | 새 서버 계정의 기본 자리에 복사하거나 `HF_HOME` 으로 가리킴(§4) |
| 파이썬 가상 환경(`.venv`·`envs/*`) | **있음** — `pyvenv.cfg`·실행 스크립트 첫 줄·편집 설치 `.pth` 가 `/DATA/police-model/…`·`/home/knpu/anaconda3` 을 가리킴 | 없음 | **복사하지 않고 다시 구축**(§4) |
| git worktree(`.claude/worktrees/` 144개, 14 GiB ㉠) | 있음 — `.git/worktrees/*/gitdir` 이 절대 경로 | 없음 | 복사하지 않음 → 새 서버에서 `git worktree prune`(사람 확인 ⑧) |
| 에이전트 기억 `~/.claude/projects/-DATA-police-model/` | 디렉터리 이름 자체가 경로 | 없음 | 새 경로 이름으로 옮겨야 기억이 이어짐(§3 ⑨) |
| 운영 규칙 문서(`AGENTS.md`·`.claude/agents/*.md`·`scripts/ci/ci.toml` `archives`) | 원본 보관소 절대 경로(`/DATA/raw-data` 등 — 읽기 전용 규칙) | 없음 | 새 서버의 보관소 경로를 받은 뒤 조율자가 고침(§6 R-M3) |

**결론**: 열쇠·content_id 에 영향을 주는 경로 자리는 **없다**. 영향을 줄 수 있는 것은 경로가 아니라 다음 둘뿐이다 — ① 소스 지문(도구 소스 파일의 바이트) ② 설정의 상대 경로 잎이 가리키는 **배치**(저장소 루트 아래 `corpus/`·`work/`). 둘 다 「저장소 디렉터리를 통째로 같은 배치로 복사」하면 지켜진다. 그래서 「경로를 기계별 설정 한 곳으로 모으는」 코드 변경은 **필요 없다** — 이미 `pmodel.toml` 한 곳(상대 경로)이고, spine 은 처음부터 경로를 열쇠 밖에 두도록 지어졌다(`manifest.py` `derivation_key` 문서: 「제외: 실행기·호스트·시간」).

부수 사항(열쇠 밖, 실행 때만): 엔진 판(`engine_versions` — 파이썬 앞 두 자리·zstandard·pyarrow·torch 등)은 derivation_key(재사용 색인)에는 들지만 run_key 에는 들지 않는다 ㉠. 같은 잠금 파일로 다시 구축하면 판이 같고, 달라져도 낡음은 생기지 않는다(다음 실행의 재사용 지름길만 못 탐).

---

## 2. 옮길 것과 크기

㉠ 2026-11-24 `du -sh`(GiB). D2-0676 의 수치(㉡ 362 GB 등)는 그 뒤 늘어난 것이 있어 아래가 최신이다.

| 무엇 | 크기 ㉠ | 파일 수 ㉠ | 옮기는 방법 | 비고 |
|---|---|---|---|---|
| `output/` | 384 GiB(그중 `_partial` 74 · `_tmp-*` 약 24 · `ckpt` 191) | 442,852 | 복사 | 불변 산출이라 미리 복사 → 동결 뒤 차분만 |
| HF 캐시 `~/.cache/huggingface` | 302 GiB | — | 복사(인증 파일 `token`·`stored_tokens` 빼고) | 아직 반입 안 된 등록 모델(예: Qwen3-14B-Base 의 ckpt 산출 없음 ㉠)의 유일한 오프라인 출처. 등록부 밖 모델(gemma-4-31B-it 59 · Qwen3.8-27B 52 GiB)은 빼도 됨(사람 확인 ⑦) |
| `corpus/` | 330 GiB | 1,974,329 | 복사(권한·하드 링크 유지) | 그중 279 파일 108.9 GB 가 `/DATA/raw-data-agent` 와 **하드 링크로 공유** ㉠ |
| `/DATA/raw-data` | 47 GiB | — | 복사(읽기 전용) | 파이프라인은 1 단계 뒤 읽지 않음 — 보관 사본 |
| `/DATA/raw-data-agent` | 104 GiB | — | corpus 와 **한 번의 rsync -H** 로 | 따로 복사하면 약 109 GB 가 두 번 듦 |
| `/raid/Research/dsm/source` | 107 GiB | — | 선택 | D2-0676 합계에 없음 — 사람 확인 ⑤ |
| `work/` | 66 GiB | — | 복사 | 설정이 가리키는 파일(`work/eval-forms-round1/judgments.tsv`·`work/p3-baseline`·`work/tools/bin/rhwp`) 포함 |
| uv 캐시 `~/.cache/uv` | 17 GiB | — | 복사 | 환경 오프라인 재구축 재료(§4) |
| `envs/_python`(uv 관리 파이썬 3.12) | 0.1 GiB | — | 복사 | 위치를 옮겨도 되는 독립 빌드 |
| `envs/*` 가상 환경·`.venv` | 21 GiB · 0.3 GiB | — | **복사 안 함 — 재구축** | 절대 경로가 박혀 있음(§1) |
| `envs/cache`(컴파일 캐시) | 72 MiB | — | 복사 안 함 | CUDA 판이 바뀌면 다시 만들어짐 |
| `models/mineru` | 3.1 GiB | — | 복사 | PDF 엔진 가중치(남은 단계에서 거의 안 씀) |
| 저장소 나머지(`.git` 0.2 · `dsm/` 0.3 · 코드·레시피·문서 · `pmodel.toml` · `config.local.yaml` · `.env`) | 약 1 GiB | — | 디렉터리째 복사 | `.env` 는 **값을 열지 않고** 파일째 복사·존재만 확인. 원격 저장소 없음 — 이 복사가 유일한 사본 이동 |
| `.claude/worktrees/` | 14 GiB | — | 복사 안 함 | 사람 확인 ⑧ |

**합계**(필수): output 384 + HF 302 + corpus 330 + work 66 + uv 17 + models 3 + 저장소 1 ≈ **1,103 GiB**, 원천 보관 사본(raw-data + raw-data-agent − 공유분) 약 +50 GiB → **약 1.15 TiB(≈ 1.27 TB)**. `/raid` 원천을 더하면 +107 GiB. 새 서버 `/home` 여유 14 TB(㉢ D2-0677 — 새 서버에서 `df -h /home` 로 확인) 대비 약 10%.

---

## 3. 순서

원칙: **불변·큰 것 먼저(동결 전에 미리), 바뀌는 것은 동결 뒤 마지막 차분**. 두 서버에서 동시에 `pmodel run` 하지 않는다 — 판 번호(`_versions.jsonl` 의 v<N>)·별칭이 두 갈래로 갈라져 합칠 수 없다.

| # | 언제 | 할 일 | 확인 |
|---|---|---|---|
| ① | 지금(이 서버, 실행 중에도 됨) | 사람 확인 항목(§8) 답 받기 · 새 서버 계정·설치 자리 정하기(예: `/home/<계정>/police-model`) | `df -h /home`·`nvidia-smi`(§4.3) |
| ② | 지금 | 이 서버 안 그림자 시험(§7) — 경로가 바뀌어도 낡음 0 인지 | S0 = S1 — **완료 2026-11-25, 같음**(§7.1) |
| ③ | 동결 전(미리) | `corpus/` + `/DATA/raw-data-agent` + `/DATA/raw-data` 를 **한 rsync** 로(`rsync -aH --info=progress2 <원천들> 새서버:<자리>/`) — 하드 링크 공유 유지 | 새 서버에서 `find corpus -type f -links +1 | wc -l` = 279 |
| ④ | 동결 전 | HF 캐시(인증 파일 빼고)·uv 캐시·`models/`·`envs/_python` | 크기 대조 |
| ⑤ | 동결 전 | `output/`(`_tmp-*` 빼고) 1차 복사 | — |
| ⑥ | **동결** | 이 서버: 실행 중 run 0(`pmodel status` 에 실행 중 없음) · 미커밋 변경 0(모든 회차 커밋) · 기준 스냅숏 **S0** = `pmodel status --json > work/migration/status_S0.json` | 승인 대기·낡음 수를 S0 에 남김 |
| ⑦ | 동결 뒤 | `output/`·`work/` 차분 rsync(모든 복사는 `rsync -a` — 파일 시각 보존 필수, §7.4), 저장소 디렉터리째(`.venv`·`envs/` 가상 환경·`.claude/worktrees/`·`output`·`corpus`·`work` 빼고) rsync | `git status` 깨끗 · `git log -1` 같음 · `git fsck` |
| ⑧ | 동결 뒤 | 내용 대조: 이 서버에서 `rsync -aH --checksum --dry-run --itemize-changes` 를 다시 돌려 **달라진 파일 0** | 출력 빈 줄 |
| ⑨ | 새 서버 | 에이전트 기억 옮기기: `~/.claude/projects/-DATA-police-model/` → 새 경로 이름(`/` 를 `-` 로 바꾼 것, 예 `-home-<계정>-police-model`) | 새 세션에서 기억 목록이 보임 |
| ⑩ | 새 서버 | 환경 재구축(§4) | §4.3 확인 줄 |
| ⑪ | 새 서버 | 첫 확인(§5.1): `pmodel status --json` → **S2**, S0 와 대조 | 낡음 증가 0 · 끝남 감소 0 |
| ⑫ | 새 서버 | 장비 값 바꾸기(§5.2) — ⑪ 통과 뒤 **따로 한 커밋** | 새 낡음 = 후보 관문 run 만 |
| ⑬ | 새 서버 | 후보 관문 다시 돌림·승인 → 학습 출발 전 점검(preflight 단계들) | 학습 계획대로 |

---

## 4. 환경 재구축 — 가상 환경은 옮기지 않고 잠금 파일로

### 4.1 무엇을 어떻게

| 환경 | 잠금 파일 | 파이썬 | 재구축 |
|---|---|---|---|
| `.venv`(pmodel·데이터 도구 작업 공간) | 루트 `uv.lock` | 3.14(이 서버는 `/home/knpu/anaconda3` 의 3.14.6 ㉠ — 루트 `pyproject.toml` 주석 D2-0289 ①) | `UV_OFFLINE=1 uv sync --frozen`(저장소 루트) |
| `envs/train-hf`(cpt·sft·ckpt·eval 학습 계열) | `containers/train-hf/uv.lock` | 3.12.14(`envs/_python`) | `scripts/setup/train_hf_env.sh`(오프라인 — 캐시에 없는 휠이 있으면 환경을 건드리지 않고 목록과 「사람 승인 필요」를 내고 끝 코드 4) |
| `envs/infer-vllm`(eval 생성 채점·respgen) | `containers/infer-vllm/uv.lock` | 3.12.14 | 같은 방식(`UV_OFFLINE=1 UV_PYTHON_INSTALL_DIR=envs/_python UV_PROJECT_ENVIRONMENT=envs/infer-vllm uv sync --project containers/infer-vllm --frozen --no-install-project`) |
| `envs/gen-engine`(생성 엔진) | 13 핀(`pmodel.toml` 주석 ㉡) | — | 같은 방식 — 남은 생성 단계가 새 서버에 없으면 생략 가능 |
| `envs/extract-gpu`(PDF 엔진) | `containers/extract-gpu/uv.lock` | 3.12 | PDF 변환이 끝나 남은 일이 없으면 생략(사람 확인 없이 설계 범위 — 필요해지면 그때) |

### 4.2 uv 캐시를 옮기기 vs 내려받기

- **추천: uv 캐시(17 GiB)를 옮겨 오프라인 재구축.** 같은 잠금 파일·같은 휠 → 같은 판. 네트워크·사람 승인이 필요 없다.
- 캐시에 없는 휠이 나오면(예: 새 서버의 uv 판이 캐시 형식을 다르게 읽을 때) 스크립트가 목록을 내고 멈춘다 → 사람 승인 뒤 그 목록만 내려받는다(D2 규칙: 네트워크 단계는 사람 승인).
- 파이썬 3.14: 새 서버에 3.14 인터프리터가 없으면 `uv python install 3.14.6` 은 네트워크가 필요하다 → 사람 승인 항목(§8 ④). 3.12.14 는 `envs/_python` 을 옮기면 된다.
- uv 자체 판: 이 서버 0.13.1 ㉠. 새 서버도 같은 판을 권함(`~/.local/bin/uv` 파일 하나를 옮겨도 됨).

### 4.3 CUDA 13.3·장비 확인 방법(새 서버, 사람이나 조율자가 — 에이전트 실행 시점 규칙 안에서 `pmodel` 밖의 읽기 명령)

```
nvidia-smi --query-gpu=name,memory.total,power.limit,driver_version --format=csv   # 이름이 「A100-SXM4-80GB」인지 「A100 80GB PCIe」인지, 장 수 8
nvidia-smi                                                                         # 머리의 「CUDA Version」 = 드라이버가 지원하는 최고 CUDA(13.3 이상이면 cu130 휠 동작)
nvidia-smi topo -m                                                                 # NVLink/NVSwitch 연결(SXM 이면 NV12 전 연결) — FSDP 8 순위 속도에 영향
envs/train-hf/bin/python -c "import torch;print(torch.__version__,torch.version.cuda,torch.cuda.is_available(),torch.cuda.device_count(),torch.cuda.get_device_name(0))"
envs/infer-vllm/bin/python -c "import torch,vllm;print(torch.__version__,torch.version.cuda,vllm.__version__,torch.cuda.device_count())"
```

판정: torch 휠은 CUDA 런타임을 싣고 다니므로(㉡ D2-0677) **드라이버가 13.0 이상을 지원하면** 같은 잠금 파일로 동작한다. 시스템 CUDA 툴킷(nvcc) 판은 컴파일하는 확장(flashinfer 의 JIT 등)에만 닿는다 — 처음 생성 실행 때 컴파일 오류가 나면 그 확장의 캐시(`envs/cache`)를 지우고 다시.

---

## 5. 장비 값 처리(감사 QW3)

### 5.1 지금 사실 ㉠

- 장비 값(`compute.gpus`·`gpu_memory_gb`·`gpu_peak_bf16_tflops`·`train_memory_headroom_share`·`optimizer_memory_saving`)을 `params_from_config` 로 읽는 레시피 run = **64 개**(sft 48 · cpt 15 · ckpt 1 = model_gate, 모델별로 펼쳐짐). 〔R-M1 반영 e51d967〕 cache_ignore 로 열쇠 밖인 것은 `headroom_share`·`gpus`·`gpu_memory_gb`(cpt; sft 는 `gpu_memory_gb`)이고, `num_gpus`(= `compute.gpus`)·`gpu_peak_tflops`(preflight 명령만)와 model_gate 장비 값은 **run_key 안**이다(`tools/cpt/tool.toml`·`tools/sft/tool.toml` 의 `cache_ignore`).
- 그중 **끝난 시도 기록이 있는 것**: `model_gate`(qwen3-4b-base·qwen3-5-9b-base·qwen3-8b-base 셋, 모두 완료)와 `tiny_cpt`(완료이나 `project.vertical_slice: false` 로 꺼져 「꺼짐」 — 낡음으로 세지 않음). **학습(cpt·sft) run 은 하나도 돌지 않았다.**
- 이 서버에서 끝난 비학습 run(eval A0·probe·trainblock·respgen·trainset·mix·ingest~prep 등)은 장비 값을 **설정으로 읽지 않는다** — 평가·생성은 실행 때 장치를 직접 읽고(`docs/tools/eval.md` §5), 레시피에 장비 키를 싣지 않음(전수 대조 ㉠). 그래서 장비 값을 바꿔도 이들은 낡지 않는다.

### 5.2 바꿔도 되나 — 된다(지금이 가장 싸다)

- 바꾸면 낡는 것 = **model_gate 셋뿐**. 이건 결함이 아니라 맞는 동작이다 — 후보 관문은 「이 장비에서 전체 파라미터 학습이 들어가나」를 판정하므로 장비가 바뀌면 다시 판정해야 한다(2장 160 GB 에서 14B 는 안 들어가고 8장 640 GB 에서는 들어감 — 식 정본 `docs/tools/ckpt.md` §13.4 ⑤). model_gate 산출을 입력으로 받는 단계는 없다 ㉠(레시피에 `art://ckpt/model-gate` 참조 0) — 연쇄 낡음 없음.
- 새 값: `config.yaml` compute 절 주석의 「A100 80GB ×8」 줄이 정본(여기 숫자를 옮기지 않음). 장당 최대 연산량은 A100 80GB 의 SXM·PCIe 판이 같은 표기라 판에 상관없이 그 줄 값 그대로다(㉡ config 주석의 데이터시트 출처) — 판(SXM/PCIe)은 기록·속도 예상에만 필요(사람 확인 ①).
- **자리**: 추천 = `config.yaml`(저장소 정본). 이유: 학습은 모두 새 장비에서 하므로(D2-0676) 「이 기계 값」이 곧 과제 값이고, 저장소를 받아 재현하는 사람이 같은 값을 봐야 한다. 대안 = `config.local.yaml`(지금 config 머리 주석의 안내 — 기계별이지만 git 밖이라 재현 기록이 남지 않음). **값 변경은 사람 몫**이다 — 이 문서는 자리·순서만 정한다.
- **순서**: §3 ⑪(경로 이전만으로 낡음 증가 0 확인)을 **먼저**, 장비 값은 ⑫ 에서 **따로 한 커밋**. 둘을 섞으면 「경로 때문에 낡았나 장비 때문에 낡았나」를 가를 수 없다. ⑫ 뒤 기대 = 새 낡음이 model_gate 셋과 정확히 같음(다른 것이 낡으면 멈추고 원인 확인).
- 함께 볼 것(값은 사람·조율자): 14B 학습을 하려면 후보 관문 목록(`base_model.candidates`)에 14B 기본 모델이 있어야 관문 판정이 생긴다 — 지금 목록에는 없다 ㉠. 걸음 크기는 8 장으로 나뉜다 ㉠(cpt `grad_accum` 64 · 탐침 8 · sft 걸음 16 — 모두 8 의 배수) — 분할 조건(`docs/tools/cpt.md` §13.2)은 출발 전 점검이 다시 확인한다.

### 5.3 앞으로의 낡음을 막는 계약(설계 범위 안의 결정)

- `gpus`(장 수 선언 — `num_gpus` 상한 검사에만)·`gpu_memory_gb`(메모리 사전 검사에만)는 **산출 바이트를 바꾸지 않는다** → cpt·sft 에서 `headroom_share` 처럼 **cache_ignore 로 옮긴다**(`docs/tools/cpt.md` §14.2 가 이미 추천 — 그때 막던 이유였던 승인된 tiny 산출은 지금 꺼져 비용 0).
- `num_gpus`(분할 학습 경로·축약 순서를 바꿈)와 `gpu_peak_tflops`(preflight 의 MFU 측정값이 기댐)는 **열쇠 안에 남긴다**.
- ckpt 후보 관문의 `gpus`·`gpu_memory_gb` 는 **열쇠 안에 남긴다**(판정 자체가 장비 값의 함수).
- 효과: 학습 도중 장비 선언 값을 고쳐도(예: 메모리 표기 정정) 끝난 학습이 낡지 않는다. 장 수를 바꾸면(`num_gpus`) 낡는 것은 그대로 — 그건 실제로 다른 학습이다.
- 시점: **첫 학습 run 전**(그 뒤면 학습 run 전부가 낡음). 구현 회차 R-M1(§6).

---

## 6. 필요한 회차

| 회차 | 담당 | 내용 | 시점 | 영향 |
|---|---|---|---|---|
| R-M1 | tool-builder(cpt·sft) → test-engineer | §5.3 — `gpus`·`gpu_memory_gb` 를 cpt `cache_ignore`·sft `cache_ignore` 와 각 도구의 열쇠 제외 목록(본문 params 에서 빼고 `run_context` 의 `params_ignored` 로)에. 시험: 두 값을 바꿔도 `plan_stage` run_key 같음 · `num_gpus` 를 바꾸면 다름 · 오류 문안 사본 일치 | 첫 학습 run 전(장비 값 바꾸기 §3 ⑫ 와 순서 무관 — 끝난 학습 run 이 없음) | 소스 지문이 바뀌어 cpt·sft run 의 열쇠가 모두 바뀜 — 끝난 학습 run 없음. tiny_cpt 넷은 `[compat]` 으로 덮이지 않으나(옛 기록 params 에 장비 값) 꺼져 있어 낡음 0 — 켜면 한 번 다시 돎. **완료 e51d967** |
| R-M2 | test-engineer(선택) | 이전 대조 스크립트 `scripts/migration/compare_plans.py`: 두 저장소 루트에서 모든 단계 `plan_stage` 의 run_key 를 뽑아 대조(상태 JSON 대조는 끝난 run 만 증명 — 아직 안 돈 run 의 열쇠까지 같음을 보이려면 필요). 실행 아님(계획만 셈) | 그림자 시험 전 | 없음(읽기만) |
| R-M3 | 조율자(문서) | 새 서버의 원본 보관소 경로를 받은 뒤 읽기 전용 규칙 문서(`AGENTS.md`·`.claude/agents/*.md`)와 `scripts/ci/ci.toml` `archives` 를 새 경로로 | 이전 뒤 | 없음(열쇠 밖) |

**spine 코드 회차는 필요 없다** — 경로는 이미 열쇠 밖이다(§1).

봉인·끝난 도구의 하드코딩 하나(참고만, 고치지 않음): hwp2md 사후 검사가 산출 안 절대 경로 새어 듦을 `/DATA/` 글자로도 찾는다 — 새 서버에서 hwp2md 를 다시 돌리지 않으므로 영향 없음.

---

## 7. 이 서버 안 시험 이전(그림자 방식)

목적: 실제 이전 전에 「저장소 루트의 절대 경로가 바뀌어도 상태가 같다」를 이 서버에서 증명. 전체 복사(1.1 TiB)는 시간이 들어 **하드 링크 그림자**를 쓴다 — 같은 파일 시스템(`/DATA`, ext4 ㉠) 안이라 공간·시간이 거의 들지 않는다. 심볼릭 링크는 쓰지 않는다(산출물 안 심볼릭 링크는 spine 이 거부하고, `keyindex` 가 실제 경로로 풀어 원래 자리로 새어 나감).

### 7.1 결과(2026-11-25 실행 ㉠) — **S0 = S1**

- 원래 자리 `/DATA/police-model`(S0)와 그림자 `/DATA/pm-shadow/home-sim/police-model`(S1, 경로 깊이 다름)에서 `pmodel status --json` 을 **동시에** 잼: 경로 글자(머리의 `paths` 세 줄 — 정체·출처 6 곳)만 바꿔 놓으면 **두 JSON 이 바이트까지 같음**. 211 단계(끝남 74 · 막힘 61 · 낡음 36 · 결정 대기 30 · 준비됨 5 · 꺼짐 5).
- 실행 열쇠 대조(§7.3 의 훅 스크립트 — R-M2 대용): 계획이 서는 run 341 개(run_key 가 있는 것 322 · 나머지는 건너뜀 계획)의 **run_key·건너뜀 사유가 모두 같음**, 경로 정규화도 필요 없었음(열쇠·사유에 절대 경로 0).
- 새어 듦 0: 측정 동안 원래 쪽 `output`·`corpus`·`envs`·`models` 에 새로 바뀐 파일 0, `work` 에서는 1 — `work/p3-baseline/server_metrics.log`(9 일째 도는 끝점 감시 셸 반복이 2 분마다 덧붙임, pmodel 과 무관). 그림자 쪽 새 파일은 그림자 `.venv` 의 바이트코드 캐시뿐(그림자 고유 파일).
- 지운 뒤 확인: 원래 쪽 파일 수(output 443,205 · corpus 1,974,329 · work 312,997 · envs 170,774 · models 92)·읽기 전용 디렉터리 권한·corpus 의 원천 보관소 공유 하드 링크 279 개가 전과 같음.
- 소요 ㉠: 저장소 본체 rsync 3 초 · 하드 링크(약 290 만 개) **43 초** · 작업 공간 오프라인 재구축 **2 초**(꾸러미 목록이 원래 `.venv` 와 같음) · `pmodel status --json` 약 **27 분**(넷을 동시에 돌린 값 — 상태 둘 + 열쇠 둘) · 삭제 22 초. 합 약 30 분(앞선 어림 2~2.5 시간보다 짧음).

### 7.2 status 가 쓰는 파일이 있나 — 없음(코드로 확인 ㉠)

그림자에서 하드 링크 대신 복사본으로 둘 파일이 있는지 보려고 spine 의 쓰기 자리를 전수 확인했다. `pmodel status` 경로(`cli.cmd_status` → `runner.all_status` → `stage_status` → `plan_stage`·`executor.Executor.detect`·`attempt_complete`)에는 쓰기가 없다. 쓰는 자리는 모두 다른 명령의 것이다 — 결정 장부 덧붙이기(`decide`)·색인 다시 짓기와 `.index.lock`(`index`)·`_versions.jsonl` 잠금과 판 번호·실행 잠금(`run`)·`keyindex.record`(도구의 커밋)·`_aliases.json`(승격). 그래서 status 만 돌리는 그림자는 **전부 하드 링크로 둬도 된다**. 덧붙임: `os.replace` 식(임시 파일 → 바꿔 끼우기) 쓰기는 그림자 쪽 디렉터리 항목만 바꿔 원래 바이트를 건드리지 않지만, 덧붙이기(`open(…, "a")`)·제자리 쓰기는 inode 를 공유해 원래 파일을 바꾼다 — 그림자에서 `run`·`decide`·`index` 를 금지하는 까닭.

### 7.3 절차(실행한 그대로 — 판 1 의 빈틈을 고침)

```
# 0) 조건: 실행 중 run 0 · 진행 중 decide/index 0(`pgrep -af "pmodel (run|decide|index)"` 빈 줄 — decide 하나가 10 분 넘게 걸리고
#    장부에 덧붙임) · 환경 변수 PMODEL_* 없음(env | grep PMODEL 빈 줄) · df -h /DATA 여유(그림자 실사용 약 1 GiB)
#    미커밋 변경: 저장소 본체는 rsync 로 작업 트리째 옮기므로 decide 직후 남은 recipes/police/ledger/decisions.jsonl 수정도 함께 감
# 1) 저장소 본체 복사(큰 것·가상 환경·worktree·.env 빼고) — models/ 도 빼서 하드 링크로(3.1 GiB 복사 피함)
mkdir -p /DATA/pm-shadow/home-sim
rsync -a --delete --exclude=/output --exclude=/corpus --exclude=/work --exclude=/envs --exclude=/models \
      --exclude=/.venv --exclude=/.claude/worktrees --exclude=/.env /DATA/police-model/ /DATA/pm-shadow/home-sim/police-model/
# 2) 그림자 작업 공간 환경 오프라인 재구축(§4 시험 겸함) — 결과: 2 초, 네트워크 없음
cd /DATA/pm-shadow/home-sim/police-model && UV_OFFLINE=1 uv sync --frozen
.venv/bin/python -c "import pmodel_core;print(pmodel_core.__file__)"     # 그림자 경로여야 함(편집 설치가 원래 자리를 가리키면 시험 무효)
diff <(ls /DATA/police-model/.venv/lib/python3.14/site-packages | grep dist-info) <(ls .venv/lib/python3.14/site-packages | grep dist-info)
# 3) 표지 먼저, 그다음 하드 링크(표지를 뒤에 찍으면 복제 중의 쓰기를 놓침)
touch /DATA/pm-shadow/MARK
cp -al /DATA/police-model/output /DATA/police-model/corpus /DATA/police-model/work /DATA/police-model/envs /DATA/police-model/models \
      /DATA/pm-shadow/home-sim/police-model/
#    envs 는 실행하지 않지만 pmodel.toml 의 이미지 인터프리터 자리가 「있음」으로 보이게 함께 링크
# 4) S0·S1 을 **동시에**(한 번 약 27~54 분 — 차례로 재면 그사이 원래 쪽 run 이 끝나 상태가 갈림)
(cd /DATA/police-model && .venv/bin/pmodel status --json > /tmp/pm-mig/S0.json) &
(cd /DATA/pm-shadow/home-sim/police-model && .venv/bin/pmodel status --json > /tmp/pm-mig/S1.json) &
wait
sed 's#/DATA/pm-shadow/home-sim/police-model#/DATA/police-model#g' /tmp/pm-mig/S1.json | cmp - /tmp/pm-mig/S0.json   # 같아야 함
# 5) 새어 듦 확인 — 원래 쪽에서 표지 뒤 바뀐 파일(끝점 감시 로그 work/p3-baseline/server_metrics.log 는 pmodel 밖 — 빼고 봄)
find /DATA/police-model/{output,corpus,work,envs,models} -newer /DATA/pm-shadow/MARK | grep -v server_metrics.log | head   # 빈 줄
# 6) 지우기 — 디렉터리는 그림자 고유 inode(stat -c %i 로 원래와 다름 확인), 파일은 하드 링크라 rm 은 링크만 지움
find /DATA/pm-shadow -type d ! -perm -u+w -exec chmod u+w {} + && rm -rf /DATA/pm-shadow
#    뒤 확인: 원래 쪽 파일 수 전후 같음 · find corpus -type f -links +1 | wc -l = 279(원천 보관소 공유 유지)
```

**run_key 대조**: `pmodel status --json` 의 run 항목에는 run_key 가 없다(단계·run 상태와 사유만) — 상태 JSON 이 같아도 「아직 안 돈 run 의 열쇠까지 같다」는 보이지 못한다. R-M2 스크립트가 없어 이번에는 임시 자리(저장소 밖 `/tmp`)의 읽기 전용 스크립트로 쟀다: 같은 진입점(`recipe.load_bundle(config.load_settings())` → `runner.all_status`)을 부르되 `runner.plan_stage` 에 계획마다 `(단계, run) → run_key·skipped` 를 적는 훅만 얹음 — status 와 같은 계산이라 같은 시간이 들고, 각 루트의 `.venv/bin/python -I` 로 그 루트에서 돌림. 실제 이전(S2)에서도 같은 방법을 쓰거나 R-M2 로 굳힌다.

판정: S0 와 S1 의 **단계별 state·run 별 state·이유 글이 같다**(다른 것은 절대 경로가 든 글자뿐이어야 함) · run_key 전수가 같다. 다르면 그 run 의 시도 기록 `plan.components` 와 지금 계획의 성분을 비교해 어느 성분(소스 지문·파라미터·입력)이 갈렸는지 본다.

### 7.4 그림자 시험이 증명하지 **못하는 것** — 실제 이전에서 따로 지킬 것

- **파일 시각(mtime)**: 상태 판정이 파일 시각에 기댄다 — 완료 판정(`executor.attempt_complete`: `handle.json` 시각 ≤ `status.json` 시각), 재사용 신선도(`runner.py` `status.json` ≥ `handle.json`), 상류 시각 비교. 하드 링크는 inode 를 공유해 시각이 저절로 같으므로 그림자는 이걸 시험하지 못한다. 실제 이전은 **시각을 보존하는 복사**(`rsync -a`, 곧 `-t` 포함)만 쓴다 — `scp -r`·`cp -r`(보존 없이)은 금지. 시각을 초 단위로 자르는 복사는 「앞섬」을 「같음」으로 바꿔 판정이 뒤집힐 수 있으니 새 서버에서 표본 몇 개를 `stat -c %y` 로 나노초까지 대조.
- **절대 심볼릭 링크**: `work/` 안에 `/DATA/police-model/…` 을 가리키는 절대 심볼릭 링크가 약 4,100 개 있다 ㉠(연구·재현 디렉터리 — 대상은 `output/ingest` 등). 그림자에서는 원래 자리를 그대로 가리켜 멀쩡해 보이지만, 새 서버에서 경로가 바뀌면 **끊어진다**. 파이프라인이 읽는 자리(설정이 가리키는 `work/ingest-n/pilot4`·`work/eval-forms-round1/judgments.tsv`·`work/intake/…`)에는 심볼릭 링크가 없어 상태에는 영향이 없다(`work/p3-baseline/pyt/*` 는 시험 도구 링크 — 끊겨도 무관). 오래된 연구 디렉터리를 다시 열 일이 있으면 그때 고친다. 확인 줄: `find work -type l -lname "/DATA/police-model*" | wc -l`. `output/` 안 심볼릭 링크는 0 ㉠.
- **`.env`**: 그림자는 `.env` 를 빼고 만들었고 status 결과가 같았다 — status 는 인증 파일을 읽지 않는다(끝점을 쓸 때만, `config.py` `with_secret`). 실제 이전에서는 값을 열지 않고 파일째 옮긴다(§2).
- **`config.local.yaml`**: git 무시 파일이라 저장소를 「디렉터리째」 옮길 때만 따라간다(§2·§3 ⑦) — 설정값 일부(`work/…` 두 자리 등)가 여기 있다.
- **pmodel 밖의 쓰기 셸**: `work/p3-baseline/server_metrics.log` 에 끝점 감시 반복(curl)이 계속 덧붙인다. 동결 때 이 반복을 멈추지 않으면 §3 ⑧ 의 「달라진 파일 0」이 이 파일 하나로 깨진다 — 동결 전에 멈추거나 대조에서 뺀다.

주의:
- 그림자에서 `pmodel run`·`decide`·`index` 금지 — 하드 링크된 `_versions.jsonl`·장부에 덧붙이면 원래 파일이 바뀐다(5)번 검사가 잡지만 되돌리기 어렵다).
- 그림자 안 파일에 `chmod` 금지(inode 공유 — 원래 파일 권한이 바뀜). 지울 때 읽기 전용 디렉터리(이번 26 개 — `work/repro-p1b/models/mineru` 등)가 걸리면 **디렉터리만** 쓰기 권한을 준다(6)번 줄 — 디렉터리는 하드 링크가 아니라 새로 만든 것).
- 시도 기록에 끝 코드 없이 끊긴 시도가 있으면, 그 프로세스 번호가 우연히 살아 있는 다른 프로세스와 같을 때 「실행 중」으로 보일 수 있다(실행 중 판정이 프로세스 번호와 시작 시각으로 함 — `executor.py`). 새 서버에서도 같다 — S2 에 「실행 중」이 보이면 그 시도 기록을 열어 확인.
- 그림자 `.git` 은 복사본이라 그 안의 worktree 기록은 원래 `.claude/worktrees/` 를 가리킨다 — 그림자에서 `git worktree prune` 등 git 쓰기 명령은 돌리지 않는다(필요 없음).

## 8. 사람 확인 항목

| # | 항목 | 추천과 이유 |
|---|---|---|
| ① | 새 장비가 A100 **SXM4** 80GB 인가 **PCIe** 인가 · NVLink/NVSwitch 연결 | 확인만 — 연산 최대치 값은 같아 설정값은 안 바뀜. 8 장 분할 학습 속도 예상(일정)이 달라짐 |
| ② | 장비 값을 적을 자리 — `config.yaml`(추천) 또는 `config.local.yaml` | `config.yaml` — 학습이 모두 새 장비라 과제 값이고 재현 기록이 git 에 남음 |
| ③ | 두 서버 사이 복사 길(같은 망 대역폭 — 1 GbE / 10 GbE / 더 빠름, 또는 외장 디스크) | 10 GbE 이상이면 망으로. 소요 §9 **답 2026-11-24: 이전 당일 실측해 정함**(사람 결정 — 작은 파일 몇 GB 로 rsync 속도를 재고 미리 복사·동결 시점을 그 값으로 잡음) |
| ④ | 새 서버에 파이썬 3.14 가 없을 때 내려받기 승인(작업 공간 환경용) | 승인 — 공식 독립 빌드 하나, 판 고정(3.14.6) |
| ⑤ | `/raid/Research/dsm/source`(107 GiB)도 옮기나 | 옮김 — 원천 반입 근거(`basis_note`)가 가리키는 원본이라 감사 때 대조 재료. 공간 충분 |
| ⑥ | 새 서버에서 생성·판정 끝점 두 대(`pmodel.toml` `[endpoints]`)에 닿나 | 남은 생성 단계(응답 재작성 등)가 새 서버에서 돌 일이 있으면 필수 | **답 2026-11-24: 닿음**(사람 확인) — 새 서버 첫 확인 때 `pmodel` 끝점 점검으로 실측 |
| ⑦ | HF 캐시의 등록부 밖 큰 모델 둘(gemma-4-31B-it·Qwen3.8-27B, 합 약 111 GiB) | 옮김 — 공간이 충분하고 기준점 후보 제안(주석)에 쓰일 수 있음 |
| ⑧ | 남은 worktree 144 개(14 GiB) 정리 | 옮기지 않고 새 서버에서 `git worktree prune` — 가지(브랜치)는 `.git` 에 남고 worktree 안 미커밋 변경만 사라짐. 버리기 전에 조율자가 미커밋 worktree 유무를 확인 |
| ⑨ | HF 인증(내려받기 스위치가 꺼져 있어 지금은 필요 없음) | 인증 파일은 복사하지 않고 필요할 때 새 서버에서 사람이 로그인 |
| ⑩ | 옛 서버를 언제까지 동결 보존하나 | 새 서버 첫 학습 출발 전 점검이 통과할 때까지는 지우지 않음(되돌리기 자리) |

---

## 9. 소요 시간 어림

가정(명시): 양쪽 디스크가 망보다 빠름 · 큰 파일은 선 속도의 약 80% · 작은 파일이 많은 `corpus`(197만)·`output`(44만)은 파일당 부담으로 더 느림.

| 단계 | 1 GbE(약 110 MB/s 실효) | 10 GbE(약 0.8 GB/s 실효) |
|---|---|---|
| 미리 복사 ③~⑤(약 1.2 TB) | 약 3.5~4.5 시간 | 약 0.6~1 시간 |
| 동결 뒤 차분 ⑦ | 수 분~30 분(그사이 새 산출 크기에 비례) | 수 분 |
| 내용 대조 ⑧(양쪽 전부 읽기) | 약 1~2 시간(디스크 읽기에 묶임) | 같음 |
| 환경 재구축 ⑩ | 약 15~30 분(오프라인) | 같음 |
| 첫 확인 ⑪(status 한 번) | 약 0.5~1 시간(이 서버 ㉠ 27 분 — 넷 동시) | 같음 |
| **합(동결 시간)** | 동결~⑪ 약 3~4 시간 | 약 2.5~3.5 시간 |

동결 시간을 줄이는 법: ③~⑤ 를 동결 전에 끝내 두고, 동결 뒤에는 차분·대조·확인만. 그림자 시험(§7)은 2026-11-25 끝남(약 30 분 ㉠).

---

## 10. 되돌리기

- 옛 서버는 동결 뒤 **아무것도 쓰지 않는다** → 새 서버에서 ⑪ 이 실패하거나 장비 문제가 나오면 옛 서버에서 그대로 이어 간다(잃는 것 없음).
- 새 서버에서 `pmodel run` 을 하나라도 한 뒤에는 되돌릴 때 그 산출을 옛 서버로 가져오지 않는다(판 번호·별칭이 갈림). 새 서버의 산출을 살려야 하면 새 서버를 정본으로 두고 옛 서버를 버린다 — 「어느 쪽이 정본인가」를 장부에 한 줄로 남긴다.
- 장비 값 커밋(⑫)만 되돌리려면 그 커밋을 되돌린다 → model_gate 셋이 다시 옛 열쇠와 같아져 「끝남」으로 돌아온다(산출은 불변이라 남아 있음).

---

**함께 볼 문서**: 에이전트 팀(정의·기억·운영 규칙·진행 상태) 이어받기는 `docs/design/agent-team-handoff.md`(D2-0711).

**명령 묶음**(D2-0713): `scripts/migrate/migrate.sh` — `NEW=<계정>@<새 서버> NEW_HOME=/home/<계정> bash scripts/migrate/migrate.sh speed|precopy|freeze-check|delta|verify-remote`. 저장소 + 원천 보관소를 한 rsync(-aH -R)로(하드 링크 보존), `.venv`·`envs/*`(단 `envs/_python` 은 포함)·`.claude/worktrees` 제외, uv·HF 캐시(인증 파일 제외)·uv 실행 파일·조율자 기억(새 경로 이름 폴더), 동결 전 점검(도는 pmodel 일·미커밋 0·기준 상태 S0 있음 — **서빙 중인 vllm serve 는 건드리지 않음**, 사람 지시 2026-11-27), 새 서버 재구축·`scripts/migrate/compare_status.py` 로 S0 = S1 대조. 기준 상태 S0 = `work/migration/status_S0.json`(2026-11-27 동결 전, 도는 일 0).
