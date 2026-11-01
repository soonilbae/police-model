# pmodel-core

분야와 무관한 파이프라인 뼈대(spine) — 도구(subprocess)를 띄우고, 산출물(manifest)·승격·결정 장부를 지킵니다. 계약 정본은 `docs/tools/spine.md`, 도구 쪽 계약은 `docs/tools/<도구>.md`.

## 진입점

`pmodel`(`[project.scripts]`, = `python -m pmodel_core.cli`) — 사용자 명령은 `run` · `next` · `status` · `show` · `decide` · `index`(+ 개발용 `tool`). 경로는 저장소 루트의 `pmodel.toml` 기준으로 풉니다(코드 위치 기준 아님).

```bash
uv run --offline pmodel status            # 단계마다 상태·이유·다음 명령
uv run --offline pmodel next              # 다음에 할 일을 계획으로 보임(--yes 면 실행)
uv run --offline pmodel run <단계> [--run <이름>] [--sample files:1,rows:2000] [--jobs 2]
uv run --offline pmodel show <단계|도구/이름|도구/이름/<id12>>  [--verify | --approval-lines <단계>]
```

## 설정 파일 나눔

`recipes/<레시피>/config.yaml`(공통) ⊕ `config/*.yaml`(단계별, 이름 순) → `config.local.yaml`(이 기계의 값만, git 제외) 순으로 깊이 합쳐 읽습니다. 같은 키가 두 파일에 있으면 `config_duplicate_key` 로 멈춥니다. 키 경로는 나누기 전과 같아서 `recipe.yaml` 의 `params_from_config`·`config.local.yaml` 은 그대로이고, 값이 같으면 run_key 도 같습니다. 파일을 직접 읽는 스크립트·시험은 `pmodel_core.recipe.read_base_config(<레시피 폴더>)` 를 씁니다. 자세한 꼴은 `docs/tools/spine.md` §5.20.1.

## 동시 실행과 승인 줄

- `pmodel run <단계> --jobs N`: 같은 단계의 run 을 최대 N 개 동시에(기본 1). 다음 run 을 띄우기 전에 남은 메모리(`/proc/meminfo` MemAvailable)가 설정 `compute.jobs_memory_floor_gb`(기본 32) 이상이어야 하고, 한 run 이 실패하면 새 run 은 띄우지 않습니다. 이 기계에서 직접 도는 실행기만 받습니다.
- `pmodel show --approval-lines <단계>`: 사람 승인을 기다리는 run 마다 `<설정 키>: D2-____@<표본 raw id 12자>` 한 줄(결정 번호 칸은 비움 — 장부 번호는 사람이 적음). 파일을 쓰지 않습니다. 표본이 원천 전체를 읽었으면 「승인 근거 안 됨」을 덧붙입니다.
- 「끝남」(단독 실행 산출물·호환) run 은 `pmodel run` 이 다시 띄우지 않고 「이미 끝남」으로 셉니다.

## 입력·출력 양식

run 디렉터리(`_runs/<단계>/<run>/attempt_NNN/` 의 `plan.json`·`params.json`·`events.jsonl`·`rc`, run 바로 아래 `status.json`)·산출물 디렉터리(`manifest.json`·`resolved_config.yaml`·`measures.json`)·결정 장부 한 줄·`pmodel status --json` 틀의 실제 예시는 `docs/tools/spine.md` §5.20.1 에 한 벌로 있습니다(합성 도구의 tiny 레시피 출력).

## 시험

```bash
uv run --offline pytest -q --disable-socket packages/pmodel-core        # 빠른 묶음
uv run --offline pytest -q --disable-socket -m "not gpu and not network" packages/pmodel-core   # slow 포함 전체
python3 scripts/measure_loc.py                                           # 코드 줄·의존 수(상한 7,000줄)
```
